#!/usr/bin/env python3
"""Validate two 50-block ApacheBench archives or extracted directories and generate run-level summaries.
Run from repository root. Requires matplotlib; no live cloud connections.
95% intervals are nominal Student-t intervals (df=49), conditional on independent blocks.
"""
import argparse
import csv
from contextlib import contextmanager
import hashlib
import json
import math
import re
import statistics as st
import tarfile
from collections import Counter
from datetime import datetime
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

PLATFORMS = ('openstack', 'yandex')
KEYS = ('phase','endpoint','workers','concurrency')
CONFIGS = [('baseline', e, 1, c) for e in ('health','predict') for c in (1,10)] + [('worker-comparison','predict',w,c) for w in (1,2) for c in (1,10)]
METRICS = ('throughput_rps','mean_latency_ms','p50_ms','p95_ms','p99_ms','max_ms','duration_s')
TCRIT = 2.009575234489209 # two-sided 95%, df=49
COLORS = ('#506a8c','#14836b')
LABELS = {'openstack':'OpenStack','yandex':'Yandex Cloud'}

def require(ok, message):
    if not ok: raise ValueError(message)

def parse(pattern, text, cast=float):
    m = re.search(pattern,text,re.M)
    require(m is not None, 'Missing field: '+pattern)
    return cast(m.group(1))

@contextmanager
def source(path):
    prefix='sleep-cloud-extended-50/'
    if path.is_file():
        with tarfile.open(path,'r:gz') as t:
            names=[m.name for m in t.getmembers() if m.isfile()]
            require(len(names)==len(set(names)), 'Duplicate archive members')
            yield names, lambda name: t.extractfile(prefix+name).read()
    else:
        base=path.parent/'sleep-cloud-extended-50'
        require(base.is_dir(),f'Missing archive and extracted directory: {path}')
        names=[prefix+x.relative_to(base).as_posix() for x in base.rglob('*') if x.is_file()]
        yield names, lambda name: (base/name).read_bytes()

def load(path, platform):
    prefix='sleep-cloud-extended-50/'
    with source(path) as (names,read):
        manifest=json.loads(read('manifest.json'))
        events=[json.loads(x) for x in read('run_events.jsonl').splitlines() if x.strip()]
        payload=read('predict_payload.json')
        require(json.loads(payload)=={'age':48,'sex':'Female'}, 'Payload mismatch')
        require(hashlib.sha256(payload).hexdigest()==manifest['payload_sha256'], 'Payload digest mismatch')
        require(manifest['platform']==platform and manifest['repetitions']==50 and manifest['requests_per_run']==1000 and manifest['pause_seconds']==5 and manifest['seed']==20261204 and manifest['mode']=='extended', 'Manifest mismatch')
        require(manifest['ports']=={'1':8002,'2':8003}, 'Port mapping mismatch')
        plan=manifest['plan']; require(len(plan)==len(events)==400,'Expected 400 planned and recorded runs')
        require(Counter((a['block'],*(a[k] for k in KEYS)) for a in plan)==Counter((b,*c) for b in range(1,51) for c in CONFIGS),'Unexpected block/configuration matrix')
        require([a['block'] for a in plan]==[b for b in range(1,51) for _ in CONFIGS], 'Block order mismatch')
        rows=[]; previous_end=None
        for i,(a,e) in enumerate(zip(plan,events),1):
            require(all(e[k]==v for k,v in a.items()) and e['index']==i,'Plan/event mismatch')
            phase,endpoint,w,c=(a[k] for k in KEYS); b=a['block']
            name=f'{phase}/{endpoint}_w{w}_c{c}_run{b:03d}.txt'
            require(e['file']==name,'Unexpected filename')
            require(e['valid'] is True and e['returncode']==0 and e['completed']==1000 and e['failed']==e['non_2xx']==0,'Event failure')
            start,end=map(datetime.fromisoformat,(e['start_utc'],e['end_utc']))
            require(end>=start and (previous_end is None or start>=previous_end),'Overlapping runs or invalid times'); previous_end=end
            text=read(name).decode('utf-8'); stderr=read(name+'.stderr').decode('utf-8')
            require(all(re.fullmatch(r'(?:Completed|Finished) \d+ requests',line) for line in stderr.splitlines() if line.strip()),'Unexpected stderr message: '+name)
            require(parse(r'^Complete requests:\s*(\d+)',text,int)==1000 and parse(r'^Failed requests:\s*(\d+)',text,int)==0,'Raw count mismatch')
            non=re.search(r'^Non-2xx responses:\s*(\d+)',text,re.M)
            require(non is None or int(non[1])==0,'Non-2xx response')
            require(parse(r'^Concurrency Level:\s*(\d+)',text,int)==c and parse(r'^Server Port:\s*(\d+)',text,int)==manifest['ports'][str(w)] and parse(r'^Document Path:\s*(/\S+)',text,str)=='/'+endpoint,'Raw configuration mismatch')
            require(parse(r'^Server Hostname:\s*(\S+)',text,str)=='127.0.0.1','Not loopback')
            r=dict(platform=platform,**a,index=i,start_utc=e['start_utc'],end_utc=e['end_utc'],file=name,completed=1000,failed=0,non_2xx=0,stderr_bytes=len(stderr.encode('utf-8')))
            r.update(throughput_rps=parse(r'^Requests per second:\s*([\d.]+)',text),mean_latency_ms=parse(r'^Time per request:\s*([\d.]+)\s*\[ms\]\s*\(mean\)',text),duration_s=parse(r'^Time taken for tests:\s*([\d.]+)',text))
            for q,key in [(50,'p50_ms'),(95,'p95_ms'),(99,'p99_ms'),(100,'max_ms')]: r[key]=parse(r'^\s*'+str(q)+r'%\s+(\d+)',text)
            require(0<r['throughput_rps'] and 0<r['mean_latency_ms'] and 0<r['duration_s'] and 0<=r['p50_ms']<=r['p95_ms']<=r['p99_ms']<=r['max_ms'],'Invalid metrics')
            require(abs(r['throughput_rps']*r['duration_s']-1000)<2 and abs(r['mean_latency_ms']-c*r['duration_s'])<.02,'Inconsistent timing fields')
            rows.append(r)
        require(set(n for n in names if n.endswith('.txt'))=={prefix+r['file'] for r in rows},'Missing or extra benchmark logs')
        require(set(n for n in names if n.endswith('.stderr'))=={prefix+r['file']+'.stderr' for r in rows},'Missing or extra stderr logs')
    return rows,manifest

def stats(x):
    require(len(x)==50,'Expected n=50'); mean=st.mean(x); sd=st.stdev(x); h=TCRIT*sd/math.sqrt(len(x))
    return dict(mean=mean,sd=sd,ci95_low=mean-h,ci95_high=mean+h,median=st.median(x),min=min(x),max=max(x),cv_pct=100*sd/abs(mean) if mean else None,lag1_r=st.correlation(x[:-1],x[1:]) if len(set(x[:-1]))>1 and len(set(x[1:]))>1 else None)

def write(path,rows):
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--root',type=Path,default=Path('results/cloud/extended')); p.add_argument('--output',type=Path); args=p.parse_args()
    out=args.output or args.root/'analysis'; out.mkdir(parents=True,exist_ok=True); figures=out/'figures'; figures.mkdir(exist_ok=True)
    rows=[]; manifests={}; audit={}
    for platform in PLATFORMS:
        path=args.root/platform/f'{platform}-extended-50.tar.gz'; r,m=load(path,platform); rows+=r; manifests[platform]=m
        audit[platform]={'sha256':hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None,'runs':len(r),'requests':sum(x['completed'] for x in r),'failed':sum(x['failed'] for x in r),'non_2xx':sum(x['non_2xx'] for x in r),'start_utc':r[0]['start_utc'],'end_utc':r[-1]['end_utc'],'stderr_nonempty':sum(x['stderr_bytes']>0 for x in r)}
    require(manifests['openstack']['plan']==manifests['yandex']['plan'],'Schedules differ')
    require(manifests['openstack']['payload_sha256']==manifests['yandex']['payload_sha256'],'Payloads differ')
    groups={(p,*c):sorted([r for r in rows if r['platform']==p and tuple(r[k] for k in KEYS)==c],key=lambda r:r['block']) for p in PLATFORMS for c in CONFIGS}
    summaries=[]; lookup={}
    for key,rs in groups.items():
        for metric in METRICS:
            s=dict(zip(('platform',*KEYS),key),metric=metric,n=len(rs),**stats([r[metric] for r in rs])); summaries.append(s); lookup[(*key,metric)]=s
    scaling=[]; comparison=[]
    for p in PLATFORMS:
        for c in (1,10):
            a=groups[p,'worker-comparison','predict',1,c]; b=groups[p,'worker-comparison','predict',2,c]
            for metric in METRICS[:6]:
                x=[r[metric] for r in a]; y=[r[metric] for r in b]; u,v=st.mean(x),st.mean(y)
                scaling.append(dict(platform=p,concurrency=c,metric=metric,n_pairs=50,one_worker=u,two_workers=v,change_pct=100*(v/u-1),**{'paired_diff_'+k:val for k,val in stats([j-i for i,j in zip(x,y)]).items()}))
    for config in CONFIGS:
        for metric in METRICS:
            a,b=[lookup[(p,*config,metric)]['mean'] for p in PLATFORMS]
            comparison.append(dict(zip(KEYS,config),metric=metric,openstack=a,yandex=b,yandex_vs_openstack_pct=100*(b/a-1),ratio=b/a))
    write(out/'extended_runs.csv',rows);write(out/'extended_summary.csv',summaries);write(out/'extended_worker_scaling.csv',scaling);write(out/'extended_cloud_comparison.csv',comparison)
    (out/'validation.json').write_text(json.dumps({'platforms':audit,'identical_schedule':True,'identical_payload':True,'total_runs':800,'total_requests':800000,'ci_note':'Nominal t intervals across 50 runs; independence is not established. P95 is per-run P95, not pooled.'},indent=2)+'\n')
    plt.rcParams.update({'font.size':11,'axes.spines.top':False,'axes.spines.right':False,'figure.dpi':160})
    def save(fig,name): fig.tight_layout(rect=(0,.06,1,1)); fig.savefig(figures/name,bbox_inches='tight');plt.close(fig)
    for phase in ('baseline','worker-comparison'):
        configs=[c for c in CONFIGS if c[0]==phase]
        if phase=='worker-comparison': configs.sort(key=lambda c:(c[3],c[2]))
        labels=[f'/{e}\nC={c}' if phase=='baseline' else f'{w} worker'+('s' if w>1 else '')+f'\nC={c}' for _,e,w,c in configs]
        for metric,title,unit in [('throughput_rps','Throughput','Requests/s'),('mean_latency_ms','Mean latency','Milliseconds'),('p95_ms','Mean of per-run P95 latency','Milliseconds')]:
            fig,ax=plt.subplots(figsize=(9,5));
            for i,p in enumerate(PLATFORMS):
                ss=[lookup[(p,*c,metric)] for c in configs]; x=[j+(i-.5)*.36 for j in range(len(configs))]; y=[s['mean'] for s in ss]; err=[s['ci95_high']-s['mean'] for s in ss]
                bars=ax.bar(x,y,.36,yerr=err,capsize=4,color=COLORS[i],label=LABELS[p]);ax.bar_label(bars,labels=[f'{v:.2f}' for v in y],padding=6,fontsize=9)
            ax.set_xticks(range(len(labels)),labels);ax.set_ylabel(unit);ax.set_title(('Baseline: ' if phase=='baseline' else 'Worker comparison: ')+title);ax.legend(loc='upper left',ncols=2,frameon=False);ax.set_ylim(0,ax.get_ylim()[1]*1.23);ax.grid(axis='y',alpha=.2);ax.set_axisbelow(True)
            fig.text(.5,.015,'50 runs per configuration; bars = means; whiskers = nominal 95% t intervals.',ha='center',fontsize=9)
            save(fig,f'{phase}_{metric}.png')
    for metric,title,unit in [('throughput_rps','Prediction throughput','Requests/s'),('p95_ms','Per-run P95 latency','Milliseconds')]:
        fig,ax=plt.subplots(figsize=(9,5)); data=[];labels=[]
        for p in PLATFORMS:
            for w in (1,2): data.append([r[metric] for r in groups[p,'worker-comparison','predict',w,10]]);labels.append(f'{LABELS[p]}\n{w} worker'+('s' if w>1 else ''))
        bp=ax.boxplot(data,tick_labels=labels,patch_artist=True,showmeans=True)
        for i,b in enumerate(bp['boxes']):b.set_facecolor(COLORS[i//2]);b.set_alpha(.75)
        ax.set_title(title+' distribution (C=10)');ax.set_ylabel(unit);ax.grid(axis='y',alpha=.2);fig.text(.5,.015,'Each box contains 50 run-level observations. Outliers retained.',ha='center',fontsize=9);save(fig,f'worker_{metric}_boxplot.png')
    fig,ax=plt.subplots(figsize=(10,5))
    for i,p in enumerate(PLATFORMS):
        for w in (1,2):
            rs=groups[p,'worker-comparison','predict',w,10];ax.plot([r['block'] for r in rs],[r['throughput_rps'] for r in rs],label=f'{LABELS[p]} / {w}W',color=COLORS[i],linestyle='-' if w==1 else '--',marker='.',markersize=3)
    ax.set(title='Prediction throughput across randomized blocks (C=10)',xlabel='Block',ylabel='Requests/s');ax.grid(alpha=.2);ax.legend(ncols=2,frameon=False,loc='center',bbox_to_anchor=(.5,.36));fig.text(.5,.015,'Block order is chronological within each cloud; cloud sessions occurred on different dates.',ha='center',fontsize=9);save(fig,'worker_throughput_sequence.png')
    print('Validated 800 runs and 800,000 requests directly against raw ApacheBench logs, manifests and events.')
    for p,v in audit.items():print(p,v)
    print('Saved four CSVs, validation JSON and nine figures to',out)
if __name__=='__main__':main()
