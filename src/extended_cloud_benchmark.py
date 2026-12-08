#!/usr/bin/env python3
"""Run randomized, blocked ApacheBench experiments on one cloud VM.

Pilot and main experiments must use different new output directories.
Uses only the Python standard library and an installed ApacheBench binary.
"""
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import random
import re
import shutil
import subprocess
import time
import urllib.request


def utc():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def request_json(url, payload=None):
    req = urllib.request.Request(url, data=payload,
                                 headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=15) as response:
        if response.status != 200:
            raise RuntimeError(f'{url}: HTTP {response.status}')
        return json.load(response)


def check_api(ports, payload):
    for workers, port in ports.items():
        base = f'http://127.0.0.1:{port}'
        if request_json(base + '/health').get('status') != 'healthy':
            raise RuntimeError(f'Unhealthy service: {workers} worker(s)')
        response = request_json(base + '/predict', payload)
        if abs(float(response['predicted_treatment_effect']) - 2.552) > 0.0005:
            raise RuntimeError(f'Unexpected model prediction: {response}')
        print(f'Preflight: {workers} worker(s), health OK, prediction 2.552', flush=True)


def count(text, label, default=None):
    m = re.search(r'^' + re.escape(label) + r':\s*(\d+)', text, re.M)
    if m:
        return int(m.group(1))
    if default is not None:
        return default
    raise RuntimeError(f'Missing ApacheBench field: {label}')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--platform', required=True, choices=['yandex', 'openstack'])
    p.add_argument('--runs', required=True, type=int, choices=[1, 50, 100])
    p.add_argument('--output', required=True, type=Path)
    p.add_argument('--seed', type=int, default=20261204)
    args = p.parse_args()
    if not shutil.which('ab'):
        p.error('ApacheBench (ab) is not installed')
    if args.output.exists():
        p.error('Output directory already exists; choose a NEW directory to preserve previous results')
    ports = {1: 8002, 2: 8003}
    payload = b'{"age":48,"sex":"Female"}'
    check_api(ports, payload)
    args.output.mkdir(parents=True, exist_ok=False)
    body = args.output / 'predict_payload.json'
    body.write_bytes(payload)
    configs = [('baseline', endpoint, 1, c) for endpoint in ('health', 'predict') for c in (1, 10)]
    configs += [('worker-comparison', 'predict', w, c) for w in (1, 2) for c in (1, 10)]
    rng = random.Random(args.seed)
    plan = []
    for block in range(1, args.runs + 1):
        order = configs.copy()
        rng.shuffle(order)
        for phase, endpoint, workers, concurrency in order:
            plan.append(dict(block=block, phase=phase, endpoint=endpoint, workers=workers, concurrency=concurrency))
    metadata = dict(platform=args.platform, started_utc=utc(), repetitions=args.runs,
                    requests_per_run=1000, pause_seconds=5, seed=args.seed,
                    ports=ports, payload_sha256=hashlib.sha256(payload).hexdigest(),
                    mode='pilot' if args.runs == 1 else 'extended', plan=plan)
    (args.output / 'manifest.json').write_text(json.dumps(metadata, indent=2)+'\n')
    for i, config in enumerate(plan, 1):
        phase, endpoint, workers, c, block = (config[k] for k in ('phase','endpoint','workers','concurrency','block'))
        target = args.output / phase
        target.mkdir(exist_ok=True)
        name = f'{endpoint}_w{workers}_c{c}_run{block:03d}.txt'
        cmd = ['ab', '-n', '1000', '-c', str(c)]
        if endpoint == 'predict':
            cmd += ['-p', str(body.resolve()), '-T', 'application/json']
        cmd += [f'http://127.0.0.1:{ports[workers]}/{endpoint}']
        started = utc()
        result = subprocess.run(cmd, capture_output=True, text=True)
        (target / name).write_text(result.stdout, encoding='utf-8')
        (target / (name + '.stderr')).write_text(result.stderr, encoding='utf-8')
        event = dict(config, index=i, start_utc=started, end_utc=utc(), file=f'{phase}/{name}', returncode=result.returncode)
        try:
            event.update(completed=count(result.stdout, 'Complete requests'), failed=count(result.stdout, 'Failed requests'), non_2xx=count(result.stdout, 'Non-2xx responses', 0))
            event['valid'] = result.returncode == 0 and event['completed'] == 1000 and event['failed'] == 0 and event['non_2xx'] == 0
        except RuntimeError as exc:
            event.update(valid=False, error=str(exc))
        with (args.output / 'run_events.jsonl').open('a', encoding='utf-8') as f:
            f.write(json.dumps(event)+'\n')
        print(f'[{i}/{len(plan)}] {phase} /{endpoint} W={workers} C={c} block={block}: '+('OK' if event['valid'] else 'FAILED'), flush=True)
        if not event['valid']:
            raise SystemExit('Stopped after invalid run; logs preserved. Do not mix with a fresh experiment.')
        if i < len(plan):
            time.sleep(5)
    print(f'Completed {len(plan)} runs; {len(plan)*1000:,} measured requests; no reported failures/non-2xx.', flush=True)
    print(f'Results: {args.output}', flush=True)


if __name__ == '__main__':
    main()
