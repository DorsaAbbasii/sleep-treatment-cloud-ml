"""Compare saved OpenStack and Yandex Cloud measurements (no new requests).
Run from repository root: python src/compare_clouds.py
Requires matplotlib. Input CSVs are never modified.
"""
from pathlib import Path
import argparse
import csv
import math
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

PLATFORMS = ('openstack', 'yandex')
LABELS = {'openstack': 'OpenStack', 'yandex': 'Yandex Cloud'}
COLORS = {'openstack': '#526D91', 'yandex': '#16856B'}
ENDPOINTS = [(e, 1, c) for e in ('/health', '/predict') for c in (1, 10)]
WORKERS = [('/predict', w, c) for c in (1, 10) for w in (1, 2)]
RESOURCES = ['matched_w1', 'matched_w2']
REMOTE = ['/health', '/predict']


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(path, key, expected):
    with path.open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    result = {}
    for r in rows:
        k = key(r)
        require(k not in result, f'{path}: duplicate key {k}')
        result[k] = r
    require(set(result) == set(expected), f'{path}: unexpected or missing rows: {set(result) ^ set(expected)}')
    return result


def num(row, field):
    v = float(row[field])
    require(math.isfinite(v) and v >= 0, f'Invalid {field}: {v}')
    return v


def check(row, **expected):
    for k, v in expected.items():
        require(num(row, k) == v, f'Unexpected {k}: expected {v}, got {row[k]}')


def read_platform(root, platform):
    base = root / platform
    def k(r): return (r['endpoint'], int(r['workers']), int(r['concurrency']))
    endpoint = load(base/'analysis/endpoint_summary.csv', k, ENDPOINTS)
    worker = load(base/'analysis/worker_summary.csv', k, WORKERS)
    resource = load(base/'analysis/resource_summary.csv', lambda r:r['experiment'], ['initial_w1', *RESOURCES])
    remote = load(base/'remote_latency/remote_endpoint_summary.csv', lambda r:r['endpoint'], REMOTE)
    for rows in (endpoint, worker):
        for r in rows.values():
            check(r, runs=3, completed=3000, failed=0, non_2xx=0)
    for name,r in resource.items():
        check(r, run=1, concurrency=10, completed=1000 if name=='initial_w1' else 3000,
              workers=2 if name=='matched_w2' else 1, failed=0, non_2xx=0)
        require(r['endpoint']=='/predict' and num(r,'samples') > 0, 'Invalid resource experiment')
    for r in remote.values():
        check(r, runs=3, requests=300, successful=300, failed=0, non_2xx=0, transport_errors=0)
    return {'endpoint':endpoint, 'worker':worker, 'resource':resource, 'remote':remote}


def write_csv(path, rows):
    require(bool(rows), f'No data for {path}')
    with path.open('w', encoding='utf-8', newline='') as f:
        writer=csv.DictWriter(f, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)


def describe(key):
    if isinstance(key, tuple):
        e,w,c=key
        return {'endpoint':e,'workers':w,'concurrency':c}
    return {'experiment_or_endpoint':key}


def compare_table(data, section, keys, fields, out):
    rows=[]
    for k in keys:
        for field in fields:
            a,b=(num(data[p][section][k],field) for p in PLATFORMS)
            rows.append({**describe(k), 'metric':field,'openstack':a,'yandex':b,
                         'yandex_vs_openstack_pct':round(100*(b-a)/a,6) if a else '',
                         'yandex_over_openstack_ratio':round(b/a,6) if a else ''})
    write_csv(out/f'{section}_comparison.csv',rows)


def scaling_table(data,out):
    rows=[]
    for p in PLATFORMS:
        for c in (1,10):
            for field in ('throughput_rps_mean','mean_latency_ms_mean','p95_ms_mean'):
                a,b=(num(data[p]['worker'][('/predict',w,c)],field) for w in (1,2))
                rows.append({'platform':p,'concurrency':c,'metric':field,'one_worker':a,'two_workers':b,
                             'change_pct':round(100*(b-a)/a,6) if a else ''})
    write_csv(out/'worker_scaling.csv',rows)


def bar_chart(data, section, keys, names, field, ylabel, title, path, sd=None, note=None):
    fig,ax=plt.subplots(figsize=(9,5.1))
    width=.34
    maximum=0
    for i,p in enumerate(PLATFORMS):
        vals=[num(data[p][section][k],field) for k in keys]
        errs=[num(data[p][section][k],sd) for k in keys] if sd else None
        maximum=max(maximum,max(v+(errs[j] if errs else 0) for j,v in enumerate(vals)))
        bars=ax.bar([j+(i-.5)*width for j in range(len(keys))],vals,width,label=LABELS[p],
                    color=COLORS[p],yerr=errs,capsize=4 if sd else 0)
        # Put values above uncertainty bars, avoiding overlap.
        for j,(b,v) in enumerate(zip(bars,vals)):
            ax.annotate(f'{v:,.2f}',(b.get_x()+b.get_width()/2,v+(errs[j] if errs else 0)),
                        xytext=(0,4),textcoords='offset points',ha='center',va='bottom',fontsize=8)
    ax.set_xticks(range(len(keys)),names)
    ax.set_ylabel(ylabel); ax.set_title(title,pad=14); ax.set_ylim(0,maximum*1.25 if maximum else 1)
    ax.grid(axis='y',alpha=.2); ax.set_axisbelow(True); ax.legend(loc='upper left',frameon=False)
    ax.spines[['top','right']].set_visible(False)
    if note: fig.text(.5,.015,note,ha='center',fontsize=9,color='#444444')
    fig.tight_layout(rect=(0,.06 if note else 0,1,1)); fig.savefig(path,dpi=180,bbox_inches='tight'); plt.close(fig)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path('results/cloud'))
    parser.add_argument('--output',type=Path,default=None)
    args=parser.parse_args(); out=args.output or args.root/'comparison'
    data={p:read_platform(args.root,p) for p in PLATFORMS}
    out.mkdir(parents=True,exist_ok=True)
    figures=out/'figures'; figures.mkdir(exist_ok=True)
    metrics=[('throughput_rps_mean','throughput_rps_sd','Requests / second','Throughput','throughput'),
             ('mean_latency_ms_mean','mean_latency_ms_sd','Milliseconds','Mean latency','mean_latency'),
             ('p95_ms_mean','p95_ms_sd','Milliseconds','P95 latency','p95')]
    for section,keys in [('endpoint',ENDPOINTS),('worker',WORKERS)]:
        compare_table(data,section,keys,[f for m in metrics for f in m[:2]],out)
        names=[f'{e}\nC={c}' if section=='endpoint' else f'{w} worker'+('s' if w==2 else '')+f'\nC={c}' for e,w,c in keys]
        for field,sd,yl,tl,slug in metrics:
            note='Mean of 3 runs; error bars = sample SD across runs.'
            if slug=='p95': note='Mean of per-run P95 values (not pooled); error bars = sample SD.'
            bar_chart(data,section,keys,names,field,yl,('Baseline: ' if section=='endpoint' else 'Worker comparison: ')+tl,
                      figures/f'{section}_{slug}.png',sd,note)
    resource_fields=['peak_cpu_pct','peak_ram_mib','peak_memory_pct','throughput_rps','mean_latency_ms','p95_ms','duration_s','samples']
    compare_table(data,'resource',RESOURCES,resource_fields,out)
    for field,yl,tl,slug in [('peak_cpu_pct','Docker CPU (%)','Peak observed CPU','cpu'),('peak_ram_mib','MiB','Peak observed RAM','ram')]:
        bar_chart(data,'resource',RESOURCES,['1 worker','2 workers'],field,yl,tl,figures/f'resource_{slug}.png',
                  note='One 3,000-request run per setting, C=10; sampled peaks, not true maxima.')
    remote_fields=['throughput_rps','mean_ms','sd_ms','p50_ms','p95_ms','p99_ms','max_ms']
    compare_table(data,'remote',REMOTE,remote_fields,out)
    for field,tl,slug in [('mean_ms','Mean','mean'),('p95_ms','P95','p95'),('max_ms','Maximum','max')]:
        bar_chart(data,'remote',REMOTE,REMOTE,field,'Milliseconds',f'Remote latency: {tl}',figures/f'remote_{slug}.png',
                  note='300 measured requests per endpoint per cloud; different network paths.')
    scaling_table(data,out)
    print('Validated summaries: 31,600 measured requests per cloud; 63,200 total.')
    print('Reported failures and non-2xx responses: 0 in supplied summaries.')
    print('Saved 5 comparative CSV files and 11 PNG figures to',out)
    print('Caution: CSV-level validation, not a new raw-log audit. Hardware and network paths differ.')

if __name__=='__main__':
    main()
