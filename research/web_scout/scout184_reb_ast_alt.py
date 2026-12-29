# Scout 184: read-only. #183 method for rebounds, assists, threes: saved kalshi_alt dispersion artifact (fit 2023-24) on 2025 near-close lines (quotes_nba.pkl).
import json, pandas as pd, numpy as np
from scipy.stats import nbinom
from scipy.optimize import brentq
q=pd.read_pickle('data/engine/quotes_nba.pkl'); q=q[q.modal]
P=json.load(open('models/lab/artifacts/kalshi_alt_dispersion.json'))['parameters']
def sf(k,mu,r): return nbinom.sf(k-1,r,r/(r+mu))
def solve_mu(line,p,r):
    k=int(np.floor(line))+1
    try: return brentq(lambda m: sf(k,m,r)-p,0.02,60)
    except ValueError: return np.nan
print('markets',q.market.value_counts().to_dict())
for mk,offs,cuts in [('player_rebounds',range(1,6),[0,4,6,8,10,99]),('player_assists',range(1,6),[0,3,4.5,6,8,99]),('player_threes',range(1,3),[0,1,2,3,99])]:
    rr={k.split('|')[-1]:v['dispersion'] for k,v in P.items() if k.startswith('nba|PROP:'+mk+'|')}
    if not rr: print(mk,'no artifact'); continue
    d=q[q.market==mk].groupby(['gid','pid']).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean')).reset_index()
    d=d[(d.season==2025)&d.actual.notna()&(d.p>0.02)&(d.p<0.98)].copy()
    d['r']=d.line.map(lambda l: rr.get(f'{int(l//10*10)}:{int(l//10*10)+10}'))
    d=d[d.r.notna()]; d['mu']=[solve_mu(l,p,r) for l,p,r in zip(d.line,d.p,d.r)]; d=d[d.mu.notna()]
    out=[]
    for off in offs:
        t=d.copy(); t['thr']=np.floor(t.line)+1-off; t=t[t.thr>=1]; t['pm']=sf(t.thr.values,t.mu.values,t.r.values); t['y']=(t.actual>=t.thr).astype(int); out.append(t[t.pm>=0.80])
    a=pd.concat(out); a['lineb']=pd.cut(a.line,cuts,right=False); a['pb']=pd.cut(a.pm,[0.8,0.85,0.9,0.95,1.0],right=False)
    print(f'\n== {mk} 2025 player-games {len(d)} artifact r {dict((k,round(v,2)) for k,v in rr.items())}')
    f=lambda g: g.agg(n=('y','size'),games=('gid','nunique'),players=('pid','nunique'),p=('pm','mean'),hit=('y','mean')).assign(gap=lambda x:(x.hit-x.p).round(4)).round(4).to_string()
    print(f(a.groupby('lineb',observed=True))); print(f(a.groupby('pb',observed=True)))
