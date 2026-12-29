"""What should replace blended_prob=0.5 on Kalshi NFL SPREAD/TOTAL legs? Read-only check.
Uses /tmp/nfl_graded.pkl (research/nfl_specialist/extract_nfl_graded.py, master.db mode=ro) and
nfl_factors/alt_dist.prob anchored on the nflverse game line (closing-ish: indicative only)."""
import sys; from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]; sys.path.insert(0,str(ROOT))
import numpy as np, pandas as pd
from nfl_factors import alt_dist
df=pd.read_pickle('/tmp/nfl_graded.pkl')
df['start']=pd.to_datetime(df.start_utc,utc=True,errors='coerce',format='mixed'); df['shown']=pd.to_datetime(df.shown_at,utc=True,errors='coerce',format='mixed')
k=df[(df.venue=='Kalshi')&df.market.isin(['SPREAD','TOTAL'])&(df.shown<df.start)].sort_values('shown')
k=k.drop_duplicates(['event_id','market','selection','line'],keep='first').copy()
g=pd.read_csv(ROOT/'data/raw/nfl_games.csv'); g=g[g.espn.notna()]; g['espn']=g.espn.astype(int).astype(str)
k=k.merge(g[['espn','gameday','spread_line','total_line']],left_on=k.event_id.astype(str),right_on='espn',how='inner')
k['y']=(k.result=='win').astype(int)
def p(r):
    try:
        if r.market=='SPREAD': return alt_dist.prob('SPREAD',r.selection,r.line,r.spread_line,r.gameday)
        return alt_dist.prob('TOTAL',r.selection,r.line,r.total_line,r.gameday)
    except Exception as e: return np.nan
k['p_alt']=k.apply(p,axis=1); k=k[k.p_alt.notna()&k.venue_price.between(0.01,0.99)]
B=lambda p,y: float(np.mean((p-y)**2))
for mk,x in k.groupby('market'):
    print(f"{mk}: n={len(x)} games={x.event_id.nunique()} Brier placeholder0.5={B(np.full(len(x),.5),x.y):.4f} kalshi_price={B(x.venue_price,x.y):.4f} alt_dist={B(x.p_alt,x.y):.4f}")
    x=x.copy(); x['b']=pd.cut(x.p_alt,[0,.2,.5,.8,.9,.95,1],include_lowest=True)
    print(x.groupby('b',observed=True).agg(n=('y','size'),hit=('y','mean'),p_alt=('p_alt','mean'),kalshi=('venue_price','mean')).round(3).to_string())
