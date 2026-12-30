"""Placed legs (Oct 1 - Dec 27 2026, pre-holdout), distinct (ticker, side): YES-low vs NO-high and miss causes."""
import sys, json, re; sys.path.insert(0,'research/creative/work')
from common import *
rows=json.load(open('research/autopsy/work/legs_enriched.json'))
M={'SEP':'09','OCT':'10','NOV':'11','DEC':'12','JAN':'01'}
def pdate(r):
    if r.get('placed_date'): return r['placed_date']
    m=re.match(r'(\d\d)([A-Z]{3})(\d\d)', r['slate'] or '')
    return f"20{m.group(1)}-{M[m.group(2)]}-{m.group(3)}" if m else None
D={}
for r in rows:
    pd_=pdate(r)
    if not pd_ or pd_>='2026-12-28': continue
    if not r['decided'] or r['price'] is None: continue
    k=(r['market_ticker'], r['side'])
    if k not in D: D[k]=dict(r, pdate=pd_)
P=pd.DataFrame(D.values())
def thr(t):
    s=t.split('-')[-1]
    m=re.match(r'^[A-Z]*(\d+)$', s)
    return float(m.group(1)) if m else np.nan
P['thr']=P.market_ticker.map(thr)
P['win']=P.outcome=='hit'
P['event_id']=P.game_key
P.to_parquet('research/creative/work/placed_distinct.parquet')
print(len(P), P.pdate.min(), P.pdate.max())
# define low/high per sport+market using threshold relative to median threshold of that market among placed legs? Better: per market, YES with thr <= median YES thr = low; NO with thr >= median NO thr = high.
B=P[(P.price>=0.85)&(P.price<=0.95)].copy()
out=[]
for (sp,mt),d in B.groupby(['sport','mtype']):
    y=d[d.side=='yes']; n=d[d.side=='no']
    if len(y)<15 or len(n)<15: continue
    # YES-low: yes legs at or below the median yes threshold; NO-high: no legs at or above median no threshold
    yl=y[y.thr<=y.thr.median()] if y.thr.notna().any() else y
    nh=n[n.thr>=n.thr.median()] if n.thr.notna().any() else n
    sy=cluster_stats(yl); sn=cluster_stats(nh); df=diff_cluster(nh,yl)
    print(f"{sp:4} {mt:12} YES(all) n={len(y):4d} hit={y.win.mean():.3f} p={y.price.mean():.3f} | NO(all) n={len(n):4d} hit={n.win.mean():.3f} p={n.price.mean():.3f} || YES-low n={sy['n']} hit={sy['hit']:.3f} price={sy['price']:.3f} gap={sy['gap']:+.3f} | NO-high n={sn['n']} hit={sn['hit']:.3f} price={sn['price']:.3f} gap={sn['gap']:+.3f} | diff {df['diff']:+.3f} [{df['lo']:+.3f},{df['hi']:+.3f}] p={df['p']:.3f}")
    out.append(dict(sport=sp,mtype=mt,yes_n=len(y),no_n=len(n),yeslow_n=sy['n'],yeslow_hit=sy['hit'],yeslow_price=sy['price'],nohigh_n=sn['n'],nohigh_hit=sn['hit'],nohigh_price=sn['price'],diff=df['diff'],lo=df['lo'],hi=df['hi'],p=df['p']))
pd.DataFrame(out).to_csv('research/creative/work/placed_shape.csv', index=False)
# thresholds distribution quick
print(B.groupby(['sport','mtype','side']).thr.describe()[['count','25%','50%','75%']].to_string())
