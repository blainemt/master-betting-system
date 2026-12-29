# Scout 192 (uses scout191 helpers): line-keyed NB dispersion for NFL yardage floors. Was: read-only. NFL player-prop alt floors: the saved kalshi_alt artifact has no NFL prop dispersion. Fit one NB r per market on 2023-24
# (mu solved from near-close modal line + consensus no-vig p), then score 2025 alt floors (thresholds below the main line) at p>=0.80.
import pandas as pd, numpy as np
from scipy.stats import nbinom
from scipy.optimize import brentq, minimize_scalar
q=pd.read_pickle('data/engine/quotes_nfl.pkl'); q=q[q.modal]
def sf(k,mu,r): return nbinom.sf(np.asarray(k)-1,r,r/(r+np.asarray(mu)))
def solve_mu_v(line,p,r):
    k=np.floor(np.asarray(line,float))+1; p=np.asarray(p,float); lo=np.full(len(k),0.01); hi=np.full(len(k),600.0)
    for _ in range(50):
        m=(lo+hi)/2; up=sf(k,m,r)<p; lo=np.where(up,m,lo); hi=np.where(up,hi,m)
    m=(lo+hi)/2; return np.where(np.abs(sf(k,m,r)-p)<1e-3,m,np.nan)
def tab(x,keys):
    rows=[]
    for k,gr in x.groupby(keys,observed=True):
        gg=gr.groupby('gid').apply(lambda z: pd.Series(dict(e=(z.y-z.pm).sum(),n=len(z))))
        gap=gg.e.sum()/gg.n.sum(); G=len(gg)
        se=np.sqrt(((gg.e-gap*gg.n)**2).sum())/gg.n.sum()*np.sqrt(G/(G-1)) if G>1 else np.nan
        rows.append(dict(key=k,n=len(gr),games=G,players=gr.pid.nunique(),p=round(gr.pm.mean(),4),hit=round(gr.y.mean(),4),gap=round(gap,4),se=round(se,4)))
    return pd.DataFrame(rows).to_string(index=False)

from scipy.stats import gamma as G
edges={'player_reception_yds':[0,30,45,60,80,999],'player_rush_yds':[0,30,45,60,80,999]}
for mk,offs in [('player_reception_yds',range(5,41,5)),('player_rush_yds',range(5,41,5))]:
    d=q[q.market==mk].groupby(['gid','pid']).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean')).reset_index()
    d=d[d.actual.notna()&(d.p>0.02)&(d.p<0.98)&(d.actual>=0)].copy()
    d['b']=pd.cut(d.line,edges[mk],right=False)
    tr=d[d.season<=2024]; te=d[d.season==2025].copy(); R={}
    for b,g in tr.groupby('b',observed=True):
        def nll(lr):
            r=np.exp(lr); mu=solve_mu_v(g.line.values,g.p.values,r); ok=~np.isnan(mu)
            return -nbinom.logpmf(g.actual.values[ok].astype(int),r,r/(r+mu[ok])).mean()
        R[b]=float(np.exp(minimize_scalar(nll,bounds=(np.log(0.2),np.log(500)),method='bounded').x))
    print(f'\n===== {mk}: bucket r (fit 2023-24):',{str(k):round(v,2) for k,v in R.items()},'train n by bucket',tr.b.value_counts(sort=False).to_dict())
    parts=[]
    for b,g in te.groupby('b',observed=True):
        if b not in R: continue
        g=g.copy(); g['r']=R[b]; g['mu']=solve_mu_v(g.line.values,g.p.values,R[b]); parts.append(g[g.mu.notna()])
    te=pd.concat(parts); out=[]
    for off in offs:
        t=te.copy(); t['thr']=np.floor(t.line)+1-off; t=t[t.thr>=1]; t['pm']=sf(t.thr.values,t.mu.values,t.r.values); t['y']=(t.actual>=t.thr).astype(int); t['off']=off; out.append(t)
    a=pd.concat(out); a=a[(a.pm>=0.70)&(a.pm<0.999)].copy(); a['pb']=pd.cut(a.pm,[0.7,0.8,0.85,0.9,0.95,1],right=False)
    print(tab(a,['pb'])); h=a[a.pm>=0.80].copy()
    print('-- p>=0.80 by main-line bucket'); print(tab(h,['b']))
    print('-- p>=0.80 by distance below main'); print(tab(h,['off']))
    print('-- zero-outcome share 2025 by bucket', te.groupby('b',observed=True).actual.apply(lambda s:(s<=0).mean()).round(3).to_dict())
