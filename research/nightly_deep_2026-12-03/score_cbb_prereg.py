"""Paired shadow coverage diagnostics for Dec 1/2 nightly calibration freezes."""
import json,datetime as dt,collections,time,gzip,hashlib
from pathlib import Path
import requests,numpy as np,pandas as pd
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent;pt=dt.timezone(dt.timedelta(hours=-8));parse=lambda x:dt.datetime.fromisoformat(x.replace('Z','+00:00'))
freezes={'2026-12-01':parse('2026-12-01T01:09:00-08:00'),'2026-12-02':parse('2026-12-02T01:30:17-08:00')}; fore={}
for line in (R/'research/cbb_track_2026-11-30/shadow/forecasts.jsonl').open():
 try:
  x=json.loads(line);t=parse(x['observed_at']);s=parse(x['start_utc'])
  if freezes['2026-12-01']<t<s:fore[(x['run_id'],str(x['game_id']))]=x
 except (ValueError,KeyError,TypeError):continue
byset={k:{} for k in freezes};counts=collections.Counter()
for line in (R/'research/cbb_track_2026-11-30/shadow/quotes.jsonl').open():
 try:
  x=json.loads(line); t=parse(x['observed_at']);s=parse(x['start_utc']); f=fore.get((x['run_id'],str(x['game_id'])));date=s.astimezone(pt).date().isoformat()
  if date not in ('2026-12-01','2026-12-02') or x['side']!='yes' or not f or parse(f['observed_at'])>t or f['frozen_model_sha256']!=x['frozen_model_sha256'] or x['model_p'] is None or not 0<x['yes_ask']<1 or not 0<=x['model_p']<=1:continue
  for k,freeze in freezes.items():
   if not freeze<t<s or s<=freeze:continue
   key=(x['ticker'],x['side']);prev=byset[k].get(key)
   if prev is None or t<parse(prev['observed_at']):byset[k][key]=x
 except (ValueError,KeyError,TypeError):counts['invalid']+=1
with gzip.open(R/'research/nightly_deep_2026-12-02/cbb_prereg_receipts.json.gz','rt') as f:found=json.load(f)['native_markets']
if (O/'cbb_prereg_receipts.json.gz').exists():
 with gzip.open(O/'cbb_prereg_receipts.json.gz','rt') as f:found.update(json.load(f)['native_markets'])
ts=sorted({x['ticker'] for rows in byset.values() for x in rows.values()}-set(found)); session=requests.Session();errors=[]
for i in range(0,len(ts),25):
 try:
  z=session.get('https://api.elections.kalshi.com/trade-api/v2/markets',params={'tickers':','.join(ts[i:i+25]),'limit':1000},timeout=20);z.raise_for_status()
  for m in z.json().get('markets',[]):found[m['ticker']]={k:m.get(k) for k in ('ticker','status','result','settlement_ts')}
 except Exception as e:errors.append([i,type(e).__name__])
 time.sleep(.15)
out={};receipts={}
for k,freeze in freezes.items():
 rng=np.random.default_rng(int(k.replace('-','')))
 fit=json.loads((R/f'research/nightly_deep_{k}/frozen_refits.json').read_text())['fits'];graded=[];skip=collections.Counter()
 for x in byset[k].values():
  m=found.get(x['ticker'],{});result=m.get('result');settle=m.get('settlement_ts')
  if m.get('status') not in ('settled','finalized') or result not in ('yes','no'):skip['not_binary_settled']+=1;continue
  if not settle or parse(settle)<=freeze:skip['missing_or_early_settlement']+=1;continue
  a=x['yes_ask'];p=x['model_p'];w=fit['cbb|'+x['family']]['w'];q=a+w*((a if p>=.95 else p)-a)
  graded.append({'ticker':x['ticker'],'game':str(x['game_id']),'date':parse(x['start_utc']).astimezone(pt).date().isoformat(),'family':x['family'],'model':p,'ask':a,'candidate':q,'y':int(result=='yes'),'observed_at':x['observed_at'],'start_utc':x['start_utc'],'settlement_ts':settle,'dry_run':x.get('dry_run')})
 receipts[k]=graded;df=pd.DataFrame(graded);segments={}
 for family,v in df.groupby('family'):
  y=v.y.to_numpy();a=np.clip(v.ask.to_numpy(),.001,.999);p=np.clip(v.candidate.to_numpy(),.001,.999);v=v.assign(b=(p-y)**2-(a-y)**2,l=-y*np.log(p/a)-(1-y)*np.log((1-p)/(1-a)));o={'n':len(v),'games':v.game.nunique(),'dates':v.date.nunique(),'dates_list':sorted(v.date.unique().tolist()),'brier':float(v.b.mean()),'ll':float(v.l.mean())}
  for cl in ('game','date'):
   z=v.groupby(cl).agg(n=('y','size'),b=('b','sum'),l=('l','sum')).to_numpy()
   if len(z)>1:
    b=z[rng.integers(0,len(z),(10000,len(z)))].sum(1);vboot=b[:,1:]/b[:,0,None];o[cl+'_ci95']=np.quantile(vboot,[.025,.975],axis=0).T.tolist()
    if cl=='date':o['date_one_sided_p']=[float(np.mean(vboot[:,j]>=0)) for j in (0,1)]
   else:o[cl+'_ci95']=None
  segments[family]=o
 # Frozen 24-test family; unobserved cells count as p=1. Two-date bootstrap is descriptive only.
 tests={f'{f}|{m}':1.0 for f in ('cbb/spread','cbb/total','cbb/winner','cfb/spread','cfb/total','cfb/winner','nba/SPREAD','nba/TOTAL','nhl/SPREAD','nhl/TOTAL','nba/high_prop','nfl/high_prop') for m in ('brier','ll')}
 for family,v in segments.items():
  for j,metric in enumerate(('brier','ll')): tests['cbb/'+family+'|'+metric]=v.get('date_one_sided_p',[1.,1.])[j]
 adjusted={};running=0.;factor=5 if k=='2026-12-01' else 6
 for rank,(name,pval) in enumerate(sorted(tests.items(),key=lambda z:z[1])):
  running=max(running,(len(tests)-rank)*pval);adjusted[name]={'raw_one_sided_date_bootstrap_p':pval,'holm_within_set':min(1.,running),'after_set_correction':min(1.,factor*running)}
 out[k]={'multiplicity':adjusted,'set_multiplier':factor,'quote_sides':len(byset[k]),'source_quote_games':len({x['game_id'] for x in byset[k].values()}),'skipped':dict(skip),'segments':segments,'operational_candidate_issued_primary':0,'warning':'Candidate evaluated retrospectively on timestamped shadow inputs; candidate itself not independently recorded before start; strict issued candidate gate is not established. Team/market identity custody not independently audited.'}
with gzip.open(O/'cbb_prereg_receipts.json.gz','wt') as f:json.dump({'graded':receipts,'native_markets':found},f,separators=(',',':'))
result={'source_hashes':{str(p.relative_to(R)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [R/'research/cbb_track_2026-11-30/shadow/forecasts.jsonl',R/'research/cbb_track_2026-11-30/shadow/quotes.jsonl']},'new_market_requests':len(ts),'errors':errors,'sets':out};(O/'cbb_prereg_results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n');print(json.dumps(result,indent=2))
