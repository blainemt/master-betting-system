# Scout 194 (scout191/192 helpers): NFL receptions floors by kickoff slot; was 192: line-keyed NB dispersion for NFL yardage floors. Was: read-only. NFL player-prop alt floors: the saved kalshi_alt artifact has no NFL prop dispersion. Fit one NB r per market on 2023-24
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


q['ko']=pd.to_datetime(q.commence,utc=True).dt.tz_convert('America/New_York')
q['slot']=np.select([(q.ko.dt.dayofweek==6)&(q.ko.dt.hour<16),(q.ko.dt.dayofweek==6)&(q.ko.dt.hour<19)],['sun_early','sun_late'],'standalone')
for mk,offs in [('player_receptions',range(1,5))]:
    d=q[q.market==mk].groupby(['gid','pid']).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean'),slot=('slot','first')).reset_index()
    d=d[d.actual.notna()&(d.p>0.02)&(d.p<0.98)&(d.actual>=0)]
    tr=d[d.season<=2024]
    def nll(lr):
        r=np.exp(lr); mu=solve_mu_v(tr.line.values,tr.p.values,r); ok=~np.isnan(mu)
        return -nbinom.logpmf(tr.actual.values[ok].astype(int),r,r/(r+mu[ok])).mean()
    r=float(np.exp(minimize_scalar(nll,bounds=(np.log(0.3),np.log(500)),method='bounded').x))
    t0=d.copy(); t0['mu']=solve_mu_v(t0.line.values,t0.p.values,r); t0=t0[t0.mu.notna()]; out=[]
    for off in offs:
        t=t0.copy(); t['thr']=np.floor(t.line)+1-off; t=t[t.thr>=1]; t['pm']=sf(t.thr.values,t.mu.values,r); t['y']=(t.actual>=t.thr).astype(int); out.append(t)
    a=pd.concat(out); a=a[(a.pm>=0.80)&(a.pm<0.999)].copy()
    print(f'receptions r={r:.2f}; slot share',d.slot.value_counts().to_dict())
    print('== all seasons by slot (2023-24 in-sample r, 2025 out)'); print(tab(a,['slot']))
    print('== season x slot'); print(tab(a,['season','slot']))
