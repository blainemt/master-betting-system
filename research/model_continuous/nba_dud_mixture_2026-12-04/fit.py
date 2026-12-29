"""Step 2a: fit (d,c) on 2023-25 train, write fit_params.json (frozen). Also code-check replication of scout #196 (fit 2023-24, test 2025)."""
import json, numpy as np, pandas as pd, os
from mixlib import *
D=os.path.dirname(os.path.abspath(__file__)); out={}; log=[]
def pr(*a): s=' '.join(str(x) for x in a); print(s); log.append(s)
rp=art_r('player_points')
def prep(x,rf):
    x=x[(x.line%1==.5)&x.p.between(.02,.98)].copy(); x['r']=x.line.map(rf); x=x[x.r.notna()]; x['g']=np.where(x.line<15,'role','star'); return x
x=prep(pd.read_pickle(f'{D}/train_pts.pkl'),rp)
pr('train rows',len(x),x.g.value_counts().to_dict(),'seasons',x.season.value_counts().sort_index().to_dict())
for g in ['role','star']:
    z=x[x.g==g]; f=fit(z.line.values,z.p.values,z.r.values,z.actual.values); out[g]=f
    pr('FIT 2023-25',g,{k:round(v,5) if isinstance(v,float) else v for k,v in f.items()})
# diagnostics (not decision inputs)
diag={}
for g in ['role','star']:
    z=x[(x.g==g)&(x['min']>=10)]; f=fit(z.line.values,z.p.values,z.r.values,z.actual.values); diag[g+'_min_ge10']=f
    pr('DIAG refit min>=10 (outcome-conditioned)',g,{k:round(v,5) if isinstance(v,float) else v for k,v in f.items()})
    z=x[(x.g==g)]; pr('zero-point share',g,round((z.actual==0).mean(),4),'of which min<5:',round(((z.actual==0)&(z['min']<5)).mean(),4),'5-15:',round(((z.actual==0)&(z['min']>=5)&(z['min']<15)).mean(),4),'>=15:',round(((z.actual==0)&(z['min']>=15)).mean(),4))
# per-season stability of d (descriptive)
for g in ['role','star']:
    for s in [2023,2024,2025]:
        z=x[(x.g==g)&(x.season==s)]; f=fit(z.line.values,z.p.values,z.r.values,z.actual.values,maxiter=300); diag[f'{g}_{s}']=f
        pr('per-season',g,s,'d=%.4f c=%.3f n=%d'%(f['d'],f['c'],f['n']))
json.dump(dict(params={g:dict(d=out[g]['d'],c=out[g]['c']) for g in out},fit=out,diag=diag),open(f'{D}/fit_params.json','w'),indent=1)
# ---- replication of scout #196 (scout construction: all modal lines, 2023-24 fit, 2025 test, each arm's own leg set)
q=pd.read_pickle('/workspace/master-betting/data/engine/quotes_nba.pkl'); q=q[(q.market=='player_points')&(q.modal)]
d=q.groupby(['gid','pid']).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean')).reset_index()
d=d[d.actual.notna()&(d.p>0.02)&(d.p<0.98)].copy(); d['g']=np.where(d.line<15,'role','star'); d['r']=d.line.map(rp); d=d[d.r.notna()]
W={}
for g in ['role','star']:
    z=d[(d.season<=2024)&(d.g==g)]; f=fit(z.line.values,z.p.values,z.r.values,z.actual.values,starts=([-2.5,-0.7],),maxiter=120); W[g]=(f['d'],f['c']); pr('REPL fit',g,'d=%.3f c=%.3f'%W[g],'nll %.5f vs %.5f'%(f['nll'],f['nll_plain']))
te=d[d.season==2025]
def legs(mp):
    o=[]
    for g,z in te.groupby('g'):
        dd,c=mp[g]; mu=solve(z.line.values,z.p.values,z.r.values,dd,c); z=z.assign(mu=mu)
        for off in range(1,13):
            t=z.copy(); t['thr']=np.floor(t.line)+1-off; t=t[t.thr>=1]; t['pm']=msf(t.thr.values,t.mu.values,t.r.values,dd,c); t['y']=(t.actual>=t.thr).astype(int); o.append(t)
    a=pd.concat(o); return a[(a.pm>0.5)&(a.pm<0.999)]
rep={}
for nm,mp in [('plain',{'role':(0,1),'star':(0,1)}),('mixture',W)]:
    a=legs(mp); h=a[a.pm>=.8]; rep[nm]=dict(brier=float(((a.pm-a.y)**2).mean()),role_gap=float((h[h.g=='role'].y-h[h.g=='role'].pm).mean()),star_gap=float((h[h.g=='star'].y-h[h.g=='star'].pm).mean()))
    pr('REPL 2025',nm,{k:round(v,5) for k,v in rep[nm].items()})
pr('scout reference: plain Brier .14489 role -.0278 star -.0031; mixture .14322 role -.0077 star +.0044')
open(f'{D}/fit_log.txt','w').write('\n'.join(log))
