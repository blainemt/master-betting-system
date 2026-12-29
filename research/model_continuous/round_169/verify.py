import json, math, hashlib
from pathlib import Path
import pandas as pd
from scipy.special import expit,logit
R=Path('/workspace/master-betting'); O=R/'research/model_continuous/round_169'; j=json.loads((O/'results.json').read_text()); c=pd.read_csv(O/'cohort.csv',dtype={'game_id':str}); d=pd.read_parquet(R/'research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet'); d=d[(d.series=='KXNCAAMBTOTAL')&d.horizon.isin(['t6','last'])].set_index(['ticker','horizon'])
assert len(c)==1165 and c.game_id.nunique()==len(c) and c.ticker.nunique()==len(c)
for r in c.itertuples(index=False):
 a=d.loc[(r.ticker,'last')]; b=d.loc[(r.ticker,'t6')]; start=pd.Timestamp(r.scheduled_start_utc); early=pd.Timestamp(r.candle_end_utc_early); end=pd.Timestamp(r.candle_end_utc)
 assert early<=start-pd.Timedelta(hours=6) and early<end<start
 assert a.game_id==b.game_id==r.game_id and a.event_ticker==b.event_ticker==r.event_ticker
 assert int(a.result=='yes')==r.y and a.result in ('yes','no')
 for x,y in [(a.yes_bid,r.yes_bid),(a.yes_ask,r.yes_ask),(b.yes_bid,r.yes_bid_early),(b.yes_ask,r.yes_ask_early)]: assert math.isclose(x,y,abs_tol=1e-12)
 assert math.isclose(r.p,expit(logit(r.mid)+j['fit']['beta']*(r.mid-r.early_mid)),abs_tol=1e-12)
train=c[c.split=='train']; t=c[c.split=='test']; beta=j['fit']['beta']; grad=sum((expit(logit(r.mid)+beta*r.movement)-r.y)*r.movement for r in train.itertuples())/len(train); assert abs(grad)<1e-8
assert len(train)==j['counts']['train_games'] and len(t)==j['counts']['test_games'] and t.date_pt.nunique()==j['test_vs_ask']['dates'] and t.y.sum()==j['test_vs_ask']['hits']
for reference,key in [('yes_ask','test_vs_ask'),('mid','test_vs_mid')]:
 n=len(t); total_b=total_l=0
 for r in t.itertuples():
  p=r.p; q=getattr(r,reference); y=r.y; total_b+=(p-y)**2-(q-y)**2; p=min(.999,max(.001,p));q=min(.999,max(.001,q));total_l+=(-y*math.log(p)-(1-y)*math.log1p(-p))-(-y*math.log(q)-(1-y)*math.log1p(-q))
 assert abs(total_b/n-j[key]['brier_diff'])<1e-12 and abs(total_l/n-j[key]['ll_diff'])<1e-12
for name,expected in j['source_sha256'].items(): assert hashlib.sha256((R/name).read_bytes()).hexdigest()==expected
out={'status':'passed','verified_rows':len(c),'train_rows':len(train),'test_rows':len(t),'training_gradient':grad,'checks':'source hashes, native rows and outcomes, strict timing, one game/ticker, fixed coefficient, independent test scoring'}
(O/'verification.json').write_text(json.dumps(out,indent=2)+'\n'); print(json.dumps(out,indent=2))
