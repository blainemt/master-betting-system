"""Exp 193: scout-184 test. Read-only. Part A: 2025-26 season (artifact fit 2023-24 => OOS) NB-before-tailcal by market, game-clustered bootstrap.
Part B: 2026-27 k_legs (served p = full chain incl. tailcal), yes legs, model_p>=.80, by family, game-clustered."""
import json, numpy as np, pandas as pd
from scipy.stats import nbinom
from scipy.optimize import brentq
rng=np.random.default_rng(184)
def boot(g,y,p,B=2000):
    # cluster bootstrap of mean(y-p) by group
    df=pd.DataFrame({'g':g,'d':y-p}); s=df.groupby('g').d.agg(['sum','count']); S=s['sum'].values; C=s['count'].values; n=len(S)
    idx=rng.integers(0,n,(B,n)); r=S[idx].sum(1)/C[idx].sum(1); return np.percentile(r,[2.5,97.5])
def summ(a,gcol='gid'):
    gap=(a.y-a.pm).mean(); lo,hi=boot(a[gcol].values,a.y.values,a.pm.values)
    return dict(n=len(a),games=a[gcol].nunique(),p=round(a.pm.mean(),4),hit=round(a.y.mean(),4),gap_pp=round(gap*100,2),ci=[round(lo*100,2),round(hi*100,2)])
def sf(k,mu,r): return nbinom.sf(k-1,r,r/(r+mu))
def solve_mu(line,p,r):
    k=int(np.floor(line))+1
    try: return brentq(lambda m: sf(k,m,r)-p,0.02,60)
    except ValueError: return np.nan
q=pd.read_pickle('data/engine/quotes_nba.pkl'); q=q[q.modal]
P=json.load(open('models/lab/artifacts/kalshi_alt_dispersion.json'))['parameters']
res={'A':{}, 'B':{}}; A={}
for mk,offs in [('player_rebounds',range(1,6)),('player_assists',range(1,6)),('player_threes',range(1,3))]:
    rr={k.split('|')[-1]:v['dispersion'] for k,v in P.items() if k.startswith('nba|PROP:'+mk+'|')}
    d=q[q.market==mk].groupby(['gid','pid']).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean')).reset_index()
    d=d[(d.season==2025)&d.actual.notna()&(d.p>0.02)&(d.p<0.98)].copy()
    d['r']=d.line.map(lambda l: rr.get(f'{int(l//10*10)}:{int(l//10*10)+10}')); d=d[d.r.notna()]
    d['mu']=[solve_mu(l,p,r) for l,p,r in zip(d.line,d.p,d.r)]; d=d[d.mu.notna()]
    out=[]
    for off in offs:
        t=d.copy(); t['thr']=np.floor(t.line)+1-off; t=t[t.thr>=1]; t['pm']=sf(t.thr.values,t.mu.values,t.r.values); t['y']=(t.actual>=t.thr).astype(int); out.append(t[t.pm>=0.80])
    a=pd.concat(out); A[mk]=a; res['A'][mk]=summ(a)
# pairwise differences (market gap diff, game clustered, games shared across markets via gid)
def diff(a,b):
    ga=a.groupby('gid').apply(lambda x:pd.Series({'s':(x.y-x.pm).sum(),'c':len(x)})); gb=b.groupby('gid').apply(lambda x:pd.Series({'s':(x.y-x.pm).sum(),'c':len(x)}))
    gs=sorted(set(ga.index)|set(gb.index)); ga=ga.reindex(gs,fill_value=0); gb=gb.reindex(gs,fill_value=0); n=len(gs); idx=rng.integers(0,n,(2000,n))
    d=ga.s.values[idx].sum(1)/ga.c.values[idx].sum(1)-gb.s.values[idx].sum(1)/gb.c.values[idx].sum(1)
    pt=ga.s.sum()/ga.c.sum()-gb.s.sum()/gb.c.sum(); return round(pt*100,2),[round(x*100,2) for x in np.percentile(d,[2.5,97.5])]
res['A_diff']={'assists_minus_rebounds':diff(A['player_assists'],A['player_rebounds']),'assists_minus_threes':diff(A['player_assists'],A['player_threes']),'rebounds_minus_threes':diff(A['player_rebounds'],A['player_threes'])}
K=pd.read_parquet('research/mass_search/data/k_legs.parquet'); K=K[(K.league=='nba')&(K.side=='yes')&(K.model_p>=0.80)&K.family.isin(['player_rebounds','player_assists','player_threes','player_points'])].copy()
K=K.rename(columns={'model_p':'pm'}); K['gid']=K.game
res['B']['days']=[K.day.min(),K.day.max(),int(K.day.nunique())]
B={}
for f,g in K.groupby('family'):
    B[f]=g; res['B'][f]=summ(g)
    if f!='player_points':
        res['B'][f+'_alt_only']=summ(g[g.mtype=='alt']) if (g.mtype=='alt').sum()>20 else 'n<20'
res['B']['mtypes']=K.mtype.value_counts().to_dict()
res['B_diff']={'assists_minus_rebounds':diff(B['player_assists'],B['player_rebounds']),'assists_minus_threes':diff(B['player_assists'],B['player_threes']),'rebounds_minus_threes':diff(B['player_rebounds'],B['player_threes'])}
Bp=pd.concat([B[f] for f in ['player_rebounds','player_assists','player_threes']]); 
res['B']['by_day_games_assists']=int(B['player_assists'].gid.nunique())
print(json.dumps(res,indent=1,default=str)); json.dump(res,open('exp193_scout184_results.json','w'),indent=1,default=str)
