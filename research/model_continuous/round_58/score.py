#!/usr/bin/env python3
"""Score the frozen Miami-Cleveland candidates only if individually finalized; public GETs."""
import collections, datetime as dt, gzip, hashlib, json, math
from pathlib import Path
import requests

base=Path('data/paper_trial_2026-11-06_to_2026-12-05/days/2026-11-29')
out=Path('research/model_continuous/round_58')
parse=lambda s:dt.datetime.fromisoformat(s.replace('Z','+00:00'))
T0=parse('2026-11-29T08:25:44Z')
with gzip.open(base/'candidates.json.gz','rt') as f: paper=json.load(f)
freeze=parse(paper['frozen_at_pt'])
schedule=json.loads((out/'schedule_check.json').read_text())
events=[e for row in schedule['rows'] for e in row.get('started',[]) if e['id']=='401910054']
assert len(events)==1 and events[0]['completed']
event=events[0]; start=parse(event['scheduled_start'])
assert T0 <= freeze < start and T0 < start
previous=json.loads(Path('research/model_continuous/round_53/results.json').read_text())
already={(r['ticker'],r['side']) for r in previous['cohort']}
prior56=json.loads(Path('research/model_continuous/round_56/results.json').read_text())
prior56keys={(r['ticker'],r['side']) for r in prior56['cohort']}
assert len(already)==80 and len(prior56keys)==101 and not (already & prior56keys)
already |= prior56keys
prior57=json.loads(Path('research/model_continuous/round_57/results.json').read_text())
prior57keys={(r['ticker'],r['side']) for r in prior57['cohort']}
assert len(prior57keys)==68 and not (already & prior57keys)
already |= prior57keys
source=[r for r in paper['candidates_included'] if r.get('event_id')==event['id'] and (r['ticker'],r['side']) not in already]
assert len(already)==249 and len(source)==241
assert source and len({(r['ticker'],r['side']) for r in source})==len(source)
seal=json.loads((base/'forecasts_frozen/SEAL.json').read_text())
entry=next(f for f in seal['files'] if Path(f['dst']).name=='nba_2026-11-29.json')
forecast=(base/'forecasts_frozen/nba_2026-11-29.json').read_bytes()
assert hashlib.sha256(forecast).hexdigest()==entry['sha256']
tickers=sorted({r['ticker'] for r in source}); markets={}
for i in range(0,len(tickers),40):
 batch=tickers[i:i+40]
 r=requests.get('https://api.elections.kalshi.com/trade-api/v2/markets',params={'tickers':','.join(batch),'limit':1000},timeout=20)
 r.raise_for_status()
 got={m['ticker']:m for m in r.json()['markets']}
 assert set(got)==set(batch), (len(batch),len(got),set(batch)-set(got))
 markets.update(got)
cohort=[]; excluded=[]
for c in source:
 m=markets[c['ticker']]
 assert parse(c['start_utc'])==start and T0 <= parse(c['source_fetched_at']) < start
 assert c['league']=='nba' and c['market'].startswith('PROP:')
 if m.get('status')!='finalized' or m.get('result') not in ('yes','no') or not m.get('settlement_ts') or parse(m['settlement_ts'])<=T0 or parse(m['settlement_ts'])>dt.datetime.now(dt.timezone.utc):
  excluded.append({'ticker':c['ticker'],'side':c['side'],'status':m.get('status'),'result':m.get('result'),'settlement_ts':m.get('settlement_ts')});continue
 p=float(c['model_p']); ask=float(c['ask'])
 assert 0<=p<=1 and 0<ask<1 and c['side'] in ('yes','no')
 y=int(c['side']==m['result']); prod=ask if p>=.95 else .13*p+.87*ask
 cohort.append({'ticker':c['ticker'],'side':c['side'],'event_id':event['id'],'game':c['game'],'market_family':c['market_family'],'start_utc':event['scheduled_start'],'model_p_observed_at':freeze.isoformat(),'model_p_observation_basis':'candidate freeze; forecast generated before T0','ask_observed_at':c['source_fetched_at'],'model_p':p,'ask':ask,'r_prod':prod,'result':y,'market_result':m['result'],'market_status':m['status'],'settlement_ts':m['settlement_ts']})
def avg(xs): return sum(xs)/len(xs)
def brier(p,y): return (p-y)**2
def ll(p,y):
 p=max(.001,min(.999,p)); return -(y*math.log(p)+(1-y)*math.log1p(-p))
def stats(rows):
 if not rows:return {'n':0}
 return {'n':len(rows),'games':len({x['event_id'] for x in rows}),'dates':1,'hits':sum(x['result'] for x in rows),'mean_p':avg([x['model_p'] for x in rows]),'mean_r_prod':avg([x['r_prod'] for x in rows]),'mean_ask':avg([x['ask'] for x in rows]),**{f'{name}_minus_ask_{metric}':avg([fn(x[name],x['result'])-fn(x['ask'],x['result']) for x in rows]) for name in ('model_p','r_prod') for metric,fn in [('brier',brier),('ll',ll)]}}
results={'checked_at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'game':event,'candidate_freeze_pt':paper['frozen_at_pt'],'forecast_generated':json.loads(forecast)['generated'],'forecast_seal':entry,'forecast_sealed_at_pt':seal['frozen_at_pt'],'requested_unique_tickers':len(tickers),'returned_unique_tickers':len(markets),'candidate_sides':len(source),'prior_scored_sides_excluded':len(already), 'round_56_source':'research/model_continuous/round_56/results.json','round_57_source':'research/model_continuous/round_57/results.json','excluded':excluded,'excluded_status_result_counts':[{'status':k[0], 'result':k[1], 'sides':v} for k,v in collections.Counter((x['status'],x['result'] or '') for x in excluded).items()],'notes':'Paper included candidates; recorded native asks, not fills. Candidate freeze is observation of computed p after T0, not original forecast issuance. One date, so no date-cluster CI.','slices':{'nba_props_p_ge_095':stats([x for x in cohort if x['model_p']>=.95]),'other_nba_props':stats([x for x in cohort if x['model_p']<.95])},'cohort':cohort}
(out/'results.json').write_text(json.dumps(results,indent=2)+'\n')
print(json.dumps({k:v for k,v in results.items() if k not in ('cohort','forecast_seal','excluded')},indent=2))
