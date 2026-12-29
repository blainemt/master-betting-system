# Scout 185: read-only. #183/#184 method for NHL: saved kalshi_alt dispersion artifact (fit 2023-24) on 2025 near-close lines (quotes_nhl.pkl).
import json, pandas as pd, numpy as np
from scipy.stats import nbinom, poisson
from scipy.optimize import brentq
q=pd.read_pickle('data/engine/quotes_nhl.pkl'); q=q[q.modal] if 'modal' in q.columns else q
P=json.load(open('models/lab/artifacts/kalshi_alt_dispersion.json'))['parameters']
print('nhl artifact keys',{k:round(v['dispersion'],2) for k,v in P.items() if k.startswith('nhl')})
print('markets',q.market.value_counts().to_dict(),'seasons',q.season.value_counts().sort_index().to_dict())
def sf(k,mu,r):
    r=np.minimum(np.asarray(r,float),1e7); return nbinom.sf(np.asarray(k)-1,r,r/(r+np.asarray(mu)))
def solve_mu(line,p,r):
    k=int(np.floor(line))+1
    try: return brentq(lambda m: sf(k,m,r)-p,0.01,40)
    except ValueError: return np.nan
for mk in sorted(q.market.unique()):
    rr={k.split('|')[-1]:v['dispersion'] for k,v in P.items() if k.startswith('nhl|PROP:'+mk+'|')}
    d=q[q.market==mk].groupby(['gid','pid']).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean')).reset_index()
    d=d[(d.season>=2025)&d.actual.notna()&(d.p>0.02)&(d.p<0.98)].copy()
    if not rr: print('\n==',mk,'no artifact; using Poisson'); d['r']=1e9
    else: d['r']=d.line.map(lambda l: rr.get(f'{int(l//10*10)}:{int(l//10*10)+10}'))
    d=d[d.r.notna()]; d['mu']=[solve_mu(l,p,r) for l,p,r in zip(d.line,d.p,d.r)]; d=d[d.mu.notna()]
    out=[]
    for off in range(0,4):
        t=d.copy(); t['thr']=np.floor(t.line)+1-off; t=t[t.thr>=1]; t['pm']=sf(t.thr.values,t.mu.values,t.r.values); t['y']=(t.actual>=t.thr).astype(int); t['off']=off; out.append(t[t.pm>=0.70])
    a=pd.concat(out)
    if a.empty: print('\n==',mk,'no high-p legs'); continue
    a['pb']=pd.cut(a.pm,[0.7,0.8,0.85,0.9,0.95,1.0],right=False); a['lineb']=a.line.astype(str)
    f=lambda g: g.agg(n=('y','size'),games=('gid','nunique'),players=('pid','nunique'),p=('pm','mean'),hit=('y','mean')).assign(gap=lambda x:(x.hit-x.p).round(4)).round(4).to_string()
    for ss in (2025,2026):
        aa=a[a.season==ss]; print(f'  -- season {ss}'); print(f(aa.groupby('pb',observed=True)))
    print(f'\n== {mk} seasons 2025+2026 player-games {len(d)} r {rr}'); print(f(a.groupby('pb',observed=True))); print(f(a[a.pm>=0.8].groupby('lineb',observed=True)))
    # also the UNDER side at high p (1 - P(X>=line+1)) for main line, NB vs realized
    d['pu']=1-sf(np.floor(d.line)+1,d.mu,d.r); u=d[d.pu>=0.8]
    if len(u): print(' main-line unders p>=0.80: n',len(u),'p',round(u.pu.mean(),4),'hit',round((d.loc[u.index,'actual']<np.floor(u.line)+1).mean(),4))
