import numpy as np, pandas as pd, math, sys
sys.path.insert(0,'/workspace/master-betting/research/quirky_edges')
from common import TOTAL_RANGE, profit, bh
HT='/workspace/master-betting/research/historical_trends/data'
SPORTS=['nfl','nba','nhl','mlb','cfb','cbb']
def load(s):
    d=pd.read_parquet(f'{HT}/games_{s}.parquet').copy(); d['sport']=s
    d['date']=pd.to_datetime(d['date']); d=d.sort_values('date').reset_index(drop=True)
    for c in ['hs','as_','total','spread','total_open','spread_open','aml','hml','aml_open','hml_open','over_odds','under_odds']:
        if c in d: d[c]=pd.to_numeric(d[c],errors='coerce')
    lo,hi=TOTAL_RANGE[s]
    d.loc[(d.total<lo)|(d.total>hi),'total']=np.nan
    if 'total_open' in d: d.loc[(d.total_open<lo)|(d.total_open>hi),'total_open']=np.nan
    lim=6 if s in('nhl','mlb') else 60
    d.loc[d.spread.abs()>lim,'spread']=np.nan
    if 'spread_open' in d: d.loc[d.spread_open.abs()>lim,'spread_open']=np.nan
    for c in ['aml','hml','aml_open','hml_open']:
        if c in d: d.loc[(d[c].abs()<100)|(d[c].abs()>5000),c]=np.nan
    d['margin']=d.hs-d.as_; d['pts']=d.hs+d.as_
    return d
def imp(o): o=np.asarray(o,float); return np.where(o<0,-o/(-o+100),100/(o+100))
def era(s):
    if s<=2014: return 'CONTEXT'
    if s<=2020: return 'MIDDLE'
    if s<=2024: return 'PRIMARY'
    if s==2025: return 'OOS'
    return 'HOLDOUT'
def summ(w,p):
    w=np.asarray(w,float); p=np.asarray(p,float); m=~np.isnan(w); n=int(m.sum())
    if n==0: return dict(n=0)
    wr=w[m].mean(); r=p[m].mean(); se=p[m].std(ddof=1)/math.sqrt(n) if n>1 else np.nan
    z=r/se if se and se>0 else 0; pv=math.erfc(abs(z)/math.sqrt(2))
    return dict(n=n,rate=round(wr,4),roi=round(r,4),z=round(z,2),p=pv)
