"""FORWARD SHADOW (paper, no orders): NBA game-line NO when YES ask in [0.80,0.97].
Frozen Nov 24 2026 ~6 PM PT. Games on/after 2026-11-25 PT only. Decision = last Kalshi ladder snapshot 15-480 min pre-tip.
Entry = no_ask at that snapshot, fee ceil(0.07p(1-p)) per contract. Settles via Kalshi public read-only GET /markets.
Usage: python3 shadow_gameline_no.py   (idempotent; rewrites shadow_gameline_no.csv + prints running summary)"""
import pandas as pd, numpy as np, sqlite3, requests, time, json
from scipy import stats
R='/workspace/master-betting/data/'
s=sqlite3.connect(f'file:{R}snapshots.db?mode=ro',uri=True,timeout=60)
MIN_ID=3655261-200000   # snapshots shortly before freeze; NBA games >= Nov 25 only appear after this
d=pd.read_sql(f"""select ticker,kalshi_event,series,floor_strike,yes_ask,no_ask,yes_bid,fetched_at from kalshi_ladder_snapshot
 where id>{MIN_ID} and league='nba' and series in ('KXNBASPREAD','KXNBATOTAL')""",s)
m=sqlite3.connect(f'file:{R}master.db?mode=ro',uri=True)
ev=pd.read_sql("select event_id,start_utc,home_abbr,away_abbr from events where league='nba' and start_utc>='2026-11-25T08:00'",m)
E2K={'GS':'GSW','NO':'NOP','NY':'NYK','SA':'SAS','UTAH':'UTA','WSH':'WAS'}
ev['start']=pd.to_datetime(ev.start_utc,utc=True,format='ISO8601')
ev['code']=(ev.start-pd.Timedelta(hours=5)).dt.strftime('%y%b%d').str.upper()+ev.away_abbr.map(lambda x:E2K.get(x,x))+ev.home_abbr.map(lambda x:E2K.get(x,x))
d['code']=d.kalshi_event.str.split('-').str[1]; d=d.merge(ev[['code','event_id','start']],on='code')
d['f']=pd.to_datetime(d.fetched_at,utc=True,format='ISO8601'); d['mb']=(d.start-d.f).dt.total_seconds()/60
d=d[(d.mb>=15)&(d.mb<=480)].sort_values('f').groupby('ticker').tail(1)
d=d[(d.yes_ask>=.80)&(d.yes_ask<=.97)&(d.no_ask>0)&(d.start<pd.Timestamp.now(tz='UTC')-pd.Timedelta(hours=4))]
res={}
tk=list(d.ticker)
for i in range(0,len(tk),100):
    r=requests.get('https://api.elections.kalshi.com/trade-api/v2/markets',params={'tickers':','.join(tk[i:i+100]),'limit':1000},timeout=60); r.raise_for_status()
    for mk in r.json().get('markets',[]): res[mk['ticker']]=mk.get('result') if mk.get('status') in ('finalized','settled') else None
    time.sleep(0.3)
d['result']=d.ticker.map(res); d=d[d.result.isin(['yes','no'])]
fee=np.ceil(0.07*d.no_ask*(1-d.no_ask)*100-1e-9)/100; d['cost']=d.no_ask+fee; d['pnl']=np.where(d.result=='no',1-d.cost,-d.cost)
d[['event_id','ticker','series','floor_strike','yes_ask','no_ask','cost','result','pnl','fetched_at']].to_csv('shadow_gameline_no.csv',index=False)
g=d.groupby('event_id')[['pnl','cost']].sum(); G=len(g)
if G>1:
    roi=g.pnl.sum()/g.cost.sum(); r_=g.pnl-roi*g.cost; se=np.sqrt((r_**2).sum()*G/(G-1))/g.cost.sum(); p=1-stats.t.cdf(roi/se,G-1)
else: roi=p=float('nan')
print(json.dumps(dict(bets=len(d),games=G,hit_no=float((d.result=='no').mean()) if len(d) else None,roi=float(roi),p_one_sided=float(p),
  pass_rule='>=30 games AND ROI>0 AND one-sided game-cluster p<0.05 (then still only eligible for the existing OOS promotion rule)'),indent=1))
