from pathlib import Path
import hashlib, json
import numpy as np
import pandas as pd
from scipy.stats import t
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

root = Path(__file__).resolve().parent
out = root / 'figures'
out.mkdir(exist_ok=True)
cols = ['loocv_ms','training_ms','inference_ms']
labels = ['LOOCV (22 folds)','Final model fit','Inference (5 inputs)']
envs = ['local','datasphere']
names = ['Local laptop','DataSphere c1.4']
data = {}
meta = {}
rows = []
for env in envs:
    data[env] = pd.read_csv(root / f'timing_{env}.csv')
    meta[env] = json.loads((root / f'timing_metadata_{env}.json').read_text())
    d = data[env]
    assert d.run.tolist() == list(range(1,31)) and d.environment.eq(env).all()
    assert np.isfinite(d[cols]).all().all() and (d[cols] > 0).all().all()
    for col in cols:
        s = d[col]; n = len(s); mean = s.mean(); sd = s.std(); margin = t.ppf(.975,n-1)*sd/np.sqrt(n)
        rows.append(dict(environment=env,operation=col,n=n,mean_ms=mean,median_ms=s.median(),sd_ms=sd,min_ms=s.min(),max_ms=s.max(),cv_percent=100*sd/mean,nominal_ci95_low_ms=mean-margin,nominal_ci95_high_ms=mean+margin,first10_mean_ms=s.iloc[:10].mean(),last20_mean_ms=s.iloc[10:].mean()))
assert meta['local']['dataset_sha256'] == meta['datasphere']['dataset_sha256']
assert all(m['repetitions']==30 and m['numerical_library_thread_limit']==1 for m in meta.values())
summary = pd.DataFrame(rows)
summary.to_csv(root/'comparison_statistics.csv',index=False)
plt.rcParams.update({'font.size':11,'axes.spines.top':False,'axes.spines.right':False,'figure.dpi':160})
for col,label in zip(cols,labels):
    fig,ax=plt.subplots(figsize=(8,4.4))
    for env,name in zip(envs,names):
        d=data[env];ax.plot(d.run,d[col],marker='o',ms=3,label=name,lw=1.5)
    ax.set(title=f'{label}: execution time by repetition',xlabel='Measured run',ylabel='Time (ms)',ylim=(0,None));ax.grid(alpha=.22);ax.legend();fig.tight_layout();fig.savefig(out/f'{col}_sequence.png');plt.close(fig)
    fig,ax=plt.subplots(figsize=(6,4.4))
    ax.boxplot([data[e][col] for e in envs],showmeans=True)
    ax.set_xticks([1,2],names);ax.set(title=f'{label}: timing distribution',ylabel='Time (ms)');ax.grid(axis='y',alpha=.22);fig.tight_layout();fig.savefig(out/f'{col}_distribution.png');plt.close(fig)
fig,ax=plt.subplots(figsize=(8,4.4));x=np.arange(3);w=.34
for i,(env,name) in enumerate(zip(envs,names)):
    s=summary[summary.environment==env]; ax.bar(x+(i-.5)*w,s.cv_percent,width=w,label=name)
ax.set_xticks(x,labels);ax.set(ylabel='Coefficient of variation (%)',title='Relative timing variability (30 runs per environment)');ax.legend();ax.grid(axis='y',alpha=.22);fig.tight_layout();fig.savefig(out/'timing_variability.png');plt.close(fig)
print(summary.to_string(index=False))
