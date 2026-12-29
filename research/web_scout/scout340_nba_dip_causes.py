"""scout-2026-12-11-340: follow-up to #339. Split NBA previous-game minutes dips by cause: blowout (|margin|>=20), foul trouble (pf>=5), early exit (<12 min, possible injury), other.
Which dips persist (next-game minutes vs pre-dip EWM), and where do books (y - no-vig p) and our cache mu miss? Read-only, exploratory."""
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
d=pd.read_pickle('data/nba_factors/player_features.pkl')
d=d[d.dnp==0].sort_values(['pid','date']).copy(); g=d.groupby(['pid','season'])
d['min_e2']=g['min'].transform(lambda x:x.shift(2).ewm(halflife=8,min_periods=8).mean())
d['pts_e2']=g['pts'].transform(lambda x:x.shift(2).ewm(halflife=8,min_periods=8).mean())
d['pmin']=g['min'].shift(); d['pmargin']=g['margin'].shift(); d['ppf']=g['pf'].shift(); d['pdate']=g['date'].shift()
d['gap']=(pd.to_datetime(d.date)-pd.to_datetime(d.pdate)).dt.days
s=d[(d.min_e2>=24)&d.pmin.notna()&(d.gap<=4)&d.season.isin([2023,2024,2025])].copy()
s['dip']=s.pmin-s.min_e2
dip=s.dip<=-6
s['grp']=np.select([~dip, dip&(s.pmin<12), dip&(s.pmargin.abs()>=20), dip&(s.ppf>=5)],['normal','early_exit','blowout','foul_trouble'],'other_dip')
G=['normal','blowout','foul_trouble','early_exit','other_dip']
P('A. next game vs pre-dip EWM (min, pts); starters EWM min>=24, gap<=4, 2023-25')
for k in G:
    q=s[s.grp==k]; P(f"  {k:12s} n {len(q):6d} prev dip {q.dip.mean():+.1f} | next min {(q['min']-q.min_e2).mean():+.2f} pts {(q.pts-q.pts_e2).mean():+.2f}")
key=s[['gid','pid','grp']].copy(); key['gid']=key.gid.astype(str); key['pid']=key.pid.astype(str)
x=pd.read_pickle('data/projection_cache/nba_points_scored.pkl'); x['gid']=x.gid.astype(str); x['pid']=x.pid.astype(str)
x=x.merge(key,on=['gid','pid'],how='inner'); x['rm']=x.y-x.market_p
P('B. points props: over y-mkt (game se), cache mu-actual, line-actual')
for k in G:
    q=x[x.grp==k]
    if len(q)<30: P(f"  {k}: n {len(q)}"); continue
    gg=q.groupby('gid').rm.sum(); se=float(np.sqrt(len(gg)*gg.var(ddof=0))/len(q))
    P(f"  {k:12s} n {len(q):6d} y-mkt {q.rm.mean():+.4f} (se {se:.4f}) mu-act {(q.mu-q.actual).mean():+.2f} line-act {(q.line-q.actual).mean():+.2f} mu-line {(q.mu-q.line).mean():+.2f}")
open('research/web_scout/scout340_nba_dip_causes.out.txt','w').write('\n'.join(out)+'\n')
