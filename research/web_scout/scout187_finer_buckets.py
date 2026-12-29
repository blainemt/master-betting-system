# Scout 187: read-only. Does refitting NB dispersion with finer main-line buckets (fit 2023-24, kalshi_alt-style conditional MLE) fix #183/#186 on 2025?
import json, pandas as pd, numpy as np
from scipy.optimize import minimize_scalar
exec(open('research/web_scout/scout183_real_mainline_alt.py').read().split("tr=d[")[0])
P=json.load(open('models/lab/artifacts/kalshi_alt_dispersion.json'))['parameters']
art={k.split('|')[-1]:v['dispersion'] for k,v in P.items() if k.startswith('nba|PROP:player_points|')}
def fitr(sub):
    sub=sub.sample(min(3000,len(sub)),random_state=0)
    def nll(r):
        mu=np.array([solve_mu(l,p,r) for l,p in zip(sub.line,sub.p)]); ok=~np.isnan(mu)
        return -np.mean(nbinom.logpmf(sub.actual.values[ok].astype(int),r,r/(r+mu[ok])))
    return minimize_scalar(nll,bounds=(0.5,200),method='bounded').x
tr=d[d.season<=2024]; te=d[d.season==2025].copy()
edges=[0,7.5,10,12.5,15,17.5,20,25,99]
fine={}
for lo,hi in zip(edges[:-1],edges[1:]):
    s=tr[(tr.line>=lo)&(tr.line<hi)]
    if len(s)>=300: fine[(lo,hi)]=fitr(s)
print('fine r (fit 2023-24):',{f'{a}-{b}':round(v,2) for (a,b),v in fine.items()},'| artifact',{k:round(v,2) for k,v in art.items()})
def rfine(l):
    for (a,b),v in fine.items():
        if a<=l<b: return v
def rart(l): lo=int(l//10*10); return art.get(f'{lo}:{lo+10}')
res={}
for name,fn in [('artifact10',rart),('fine',rfine)]:
    t0=te.copy(); t0['r']=t0.line.map(fn); t0=t0[t0.r.notna()]; t0['mu']=[solve_mu(l,p,r) for l,p,r in zip(t0.line,t0.p,t0.r)]; t0=t0[t0.mu.notna()]
    out=[]
    for off in range(1,13):
        t=t0.copy(); t['thr']=np.floor(t.line)+1-off; t=t[t.thr>=1]; t['pm']=sf(t.thr.values,t.mu.values,t.r.values); t['y']=(t.actual>=t.thr).astype(int); out.append(t)
    a=pd.concat(out); res[name]=a
    h=a[a.pm>=0.80].copy(); h['lb']=pd.cut(h.line,[0,10,15,20,99],right=False)
    print(f'\n== {name}: all alts Brier {((a.pm-a.y)**2).mean():.5f} logloss {-np.mean(a.y*np.log(np.clip(a.pm,1e-6,1))+(1-a.y)*np.log(np.clip(1-a.pm,1e-6,1))):.5f} | p>=0.80 legs n {len(h)} gap {h.y.mean()-h.pm.mean():+.4f}')
    print(h.groupby('lb',observed=True).agg(n=('y','size'),players=('pid','nunique'),p=('pm','mean'),hit=('y','mean')).assign(gap=lambda x:(x.hit-x.p).round(4)).round(4).to_string())
