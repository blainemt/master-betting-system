# Scout 193: read-only. Does #188's Dec-Jan alt-floor overconfidence also show in NBA rebounds/assists/threes and NHL shots? Artifact NB, near-close modal lines, legs p>=0.80, seasons 2024+2025, game-clustered.
import json, pandas as pd, numpy as np
from scipy.stats import nbinom
P=json.load(open('models/lab/artifacts/kalshi_alt_dispersion.json'))['parameters']
def sf(k,mu,r): r=np.minimum(np.asarray(r,float),1e7); return nbinom.sf(np.asarray(k)-1,r,r/(r+np.asarray(mu)))
def solve_mu_v(line,p,r):
    k=np.floor(np.asarray(line,float))+1; p=np.asarray(p,float); lo=np.full(len(k),0.01); hi=np.full(len(k),90.0)
    for _ in range(50):
        m=(lo+hi)/2; up=sf(k,m,r)<p; lo=np.where(up,m,lo); hi=np.where(up,hi,m)
    m=(lo+hi)/2; return np.where(np.abs(sf(k,m,r)-p)<1e-3,m,np.nan)
def tab(x,keys):
    rows=[]
    for k,gr in x.groupby(keys,observed=True):
        gg=gr.groupby('gid').apply(lambda z: pd.Series(dict(e=(z.y-z.pm).sum(),n=len(z))))
        gap=gg.e.sum()/gg.n.sum(); G=len(gg)
        se=np.sqrt(((gg.e-gap*gg.n)**2).sum())/gg.n.sum()*np.sqrt(G/(G-1)) if G>1 else np.nan
        rows.append(dict(key=k,n=len(gr),games=G,p=round(gr.pm.mean(),4),hit=round(gr.y.mean(),4),gap=round(gap,4),se=round(se,4)))
    return pd.DataFrame(rows).to_string(index=False)
for lg,mk,offs in [('nba','player_rebounds',range(1,7)),('nba','player_assists',range(1,7)),('nba','player_threes',range(1,3)),('nhl','player_shots_on_goal',range(0,4))]:
    q=pd.read_pickle(f'data/engine/quotes_{lg}.pkl'); q=q[(q.market==mk)&(q.modal)]
    if q.empty: print('no rows',lg,mk); continue
    rr={k.split('|')[-1]:v['dispersion'] for k,v in P.items() if k.startswith(f'{lg}|PROP:{mk}|')}
    d=q.groupby(['gid','pid']).agg(season=('season','first'),date=('date','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean')).reset_index()
    d=d[(d.season.isin([2024,2025]))&d.actual.notna()&(d.p>0.02)&(d.p<0.98)].copy()
    d['r']=d.line.map(lambda l: rr.get(f'{int(l//10*10)}:{int(l//10*10)+10}')); d=d[d.r.notna()]
    d['mu']=solve_mu_v(d.line.values,d.p.values,d.r.values); d=d[d.mu.notna()]
    out=[]
    for off in offs:
        t=d.copy(); t['thr']=np.floor(t.line)+1-off; t=t[t.thr>=1]; t['pm']=sf(t.thr.values,t.mu.values,t.r.values); t['y']=(t.actual>=t.thr).astype(int); out.append(t)
    a=pd.concat(out); a=a[(a.pm>=0.80)&(a.pm<0.999)].copy(); m=pd.to_datetime(a.date).dt.month
    a['phase']=np.select([m.isin([10,11]),m.isin([12,1])],['1_OctNov','2_DecJan'],'3_FebApr')
    print(f'\n===== {lg} {mk} r={ {k:round(v,1) for k,v in rr.items()} }'); print(tab(a,['phase'])); print(tab(a,['season','phase']))
