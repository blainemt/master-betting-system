import sys, json, numpy as np, pandas as pd
R='/workspace/master-betting'
sys.path.insert(0,f'{R}/research/model_continuous/nba_dud_mixture_2026-12-04'); sys.path.insert(0,R)
from mixlib import nsf, solve, art_r
OFFS={'player_points':range(1,11),'player_rebounds':range(1,6),'player_assists':range(1,6),'player_threes':range(1,3)}
TC=json.load(open(f'{R}/data/engine/kalshi_tail_correction.json'))['bins']
SH={(b['market'],b['min_sd'],b['max_sd']):b['shift'] for b in TC if b['league']=='nba'}
def tail_shift(market,dist):
    s=np.zeros(len(dist))
    for (m,lo,hi),v in SH.items():
        if m==market: s=np.where((dist>=lo)&(dist<hi),v,s)
    return s
def mu_of(line,p,r): return solve(np.asarray(line,float),np.asarray(p,float),np.asarray(r,float),0.0,1.0)
def expand(d,market,offs=None):
    """d: rows with line,p,r,mu + id columns. Returns floor legs."""
    out=[]
    for off in (offs or OFFS[market]):
        t=d.copy(); t['off']=off; t['thr']=np.floor(t.line)+1-off; t=t[t.thr>=1].copy(); out.append(t)
    t=pd.concat(out,ignore_index=True)
    t['p_nb']=nsf(t.thr.values,t.mu.values,t.r.values)
    sd=np.sqrt(t.mu+t.mu**2/t.r); t['dist']=(t.thr-t.line)/sd
    t['p_tc']=t.p_nb+tail_shift(market,t.dist.values)
    t['market']=market
    return t
