import csv, gzip, hashlib, json, math
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlparse, parse_qs, unquote
import pandas as pd

root=Path('/workspace/master-betting'); out=root/'research/model_continuous/round_170'; raw=root/'data/raw/college_pregame'
rows=list(csv.DictReader((out/'cohort.csv').open())); results=json.loads((out/'results.json').read_text()); meta=pd.read_parquet(root/'research/college_pregame_2026-11-28/eligible_markets.parquet').set_index('ticker')
assert len(rows)==len({r['game_id'] for r in rows})==results['counts']['games']
wanted={r['ticker'] for r in rows}; found=defaultdict(lambda:defaultdict(set))
def read(t, candles):
 if t not in wanted: return
 for c in candles:
  try:
   ts=int(c['end_period_ts']); b=c['yes_bid']; a=c['yes_ask']; b=float(b.get('close_dollars',b.get('close'))); a=float(a.get('close_dollars',a.get('close')))
   if 0<b<=a<1: found[t][ts].add((b,a))
  except (KeyError,TypeError,ValueError): pass
for line in (out/'response_manifest.txt').read_text().splitlines():
 name,digest=line.split(); rec=json.loads((raw/'urls'/name).read_text()); assert rec['sha256']==digest
 u=urlparse(rec['url']); q=parse_qs(u.query)
 if u.path.endswith('/markets/candlesticks') and not (set(q.get('market_tickers',[''])[0].split(',')) & wanted): continue
 if '/historical/markets/' in u.path and unquote(u.path.split('/markets/')[1].split('/')[0]) not in wanted: continue
 body=gzip.decompress((raw/'objects'/f'{digest}.gz').read_bytes()); assert hashlib.sha256(body).hexdigest()==digest; obj=json.loads(body)
 if u.path.endswith('/markets/candlesticks'):
  for a in obj.get('markets',[]): read(a.get('market_ticker'),a.get('candlesticks',[]))
 elif '/events/' in u.path:
  for t,cs in zip(obj.get('market_tickers',[]),obj.get('market_candlesticks',[])): read(t,cs)
 else: read(unquote(u.path.split('/markets/')[1].split('/')[0]),obj.get('candlesticks',[]))

beta=results['fit']['coefficient']; gradient=0.; sums=defaultdict(float); n=0
for r in rows:
 t=r['ticker']; z=meta.loc[t]; start=int(r['start']); e=int(r['early_ts']); l=int(r['late_ts']); y=int(r['y'])
 assert z.game_id==r['game_id'] and z.event_ticker==r['event_ticker'] and int(pd.Timestamp(z.start_utc).timestamp())==start
 assert y==int(z.result=='yes') and abs(float(z.floor_strike)-float(r['strike']))<1e-10
 valid=found[t]; early=[k for k in valid if start-7200<=k<=start-3600]; late=[k for k in valid if start-3600<k<start]
 assert e==max(early) and l==max(late) and len(valid[e])==len(valid[l])==1
 assert valid[e]=={(float(r['early_bid']),float(r['early_ask']))} and valid[l]=={(float(r['yes_bid']),float(r['yes_ask']))}
 mid=(float(r['yes_bid'])+float(r['yes_ask']))/2; emid=(float(r['early_bid'])+float(r['early_ask']))/2; x=mid-emid
 assert abs(mid-float(r['mid']))<1e-12 and abs(x-float(r['movement']))<1e-12
 p=1/(1+math.exp(-(math.log(mid/(1-mid))+beta*x))); assert abs(p-float(r['p']))<1e-12
 date=pd.Timestamp(start,unit='s',tz='UTC').tz_convert('America/Los_Angeles').strftime('%Y-%m-%d'); assert date==r['date_pt']
 if r['split']=='train': gradient+=(p-y)*x; assert date<='2026-11-20'; continue
 assert date>='2026-11-21'; n+=1
 for label,q in [('ask',float(r['yes_ask'])),('mid',mid)]:
  pp=min(.999,max(.001,p)); qq=min(.999,max(.001,q)); sums[label+'_b']+=(p-y)**2-(q-y)**2; sums[label+'_ll']+=(-y*math.log(pp)-(1-y)*math.log1p(-pp))-(-y*math.log(qq)-(1-y)*math.log1p(-qq))
assert n==results['exposed_n'] and abs(gradient/len([r for r in rows if r['split']=='train']))<1e-8
test=[r for r in rows if r['split']=='test']; train=[r for r in rows if r['split']=='train']
assert len(train)==results['counts']['train_games'] and len(test)==results['counts']['test_games']
assert len({r['date_pt'] for r in train})==results['fit']['train_dates'] and sum(int(r['y']) for r in train)==results['fit']['train_hits']
assert len({r['date_pt'] for r in test})==results['test_vs_ask']['dates'] and sum(int(r['y']) for r in test)==results['test_vs_ask']['hits']
assert sum(abs(float(r['movement']))<1e-12 for r in test)==results['test_zero_movement']
for label in ['ask','mid']:
 assert abs(sums[label+'_b']/n-results['test_vs_'+label]['brier_diff'])<1e-12
 assert abs(sums[label+'_ll']/n-results['test_vs_'+label]['ll_diff'])<1e-12
res={'selected_rows_checked':len(rows),'test_rows_checked':n,'training_gradient_mean':gradient/len([r for r in rows if r['split']=='train']),'verified':['raw source checksums','selected latest quote endpoints','recorded outcomes and game identifiers','train-only fitted gradient','paired test losses'],'note':'Does not reconstruct the excluded cohort, verify historical executions, or establish original timestamp custody.'}
(out/'verification.json').write_text(json.dumps(res,indent=2)+'\n'); print(json.dumps(res,indent=2))
