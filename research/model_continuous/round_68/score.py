#!/usr/bin/env python3
"""Score only fresh, timed November 29 paper sides from final events."""
import collections, datetime as dt, gzip, hashlib, json, math
from pathlib import Path
import requests

out=Path('research/model_continuous/round_68')
base=Path('data/paper_trial_2026-11-06_to_2026-12-05/days/2026-11-29')
parse=lambda s:dt.datetime.fromisoformat(s.replace('Z','+00:00'))
T0=parse('2026-11-29T08:25:44Z')
with gzip.open(base/'candidates.json.gz','rt') as f: paper=json.load(f)
freeze=parse(paper['frozen_at_pt'])
schedule=json.loads((out/'schedule_check.json').read_text())
finals={x['id']:x for row in schedule['rows'] for x in row.get('started',[]) if x['completed']}
assert all('error' not in row for row in schedule['rows'])
prior={}; source_paths=[]
for rd in range(27,68):
 for path in sorted(Path(f'research/model_continuous/round_{rd}').glob('results*.json')):
  data=json.loads(path.read_text())
  for row in data.get('cohort',[]):
   key=(row['ticker'],row['side'])
   assert key not in prior, (key,path,prior.get(key))
   prior[key]=str(path)
  if data.get('cohort'):source_paths.append(str(path))
selected=[r for r in paper['candidates_included'] if str(r.get('event_id')) in finals and (r['ticker'],r['side']) not in prior]
assert len({(r['ticker'],r['side']) for r in selected})==len(selected)
assert all(r['league']=='nba' and r['market'].startswith('PROP:') for r in selected)
seal=json.loads((base/'forecasts_frozen/SEAL.json').read_text())
entry=next(f for f in seal['files'] if Path(f['dst']).name=='nba_2026-11-29.json')
forecast=(base/'forecasts_frozen/nba_2026-11-29.json').read_bytes()
assert hashlib.sha256(forecast).hexdigest()==entry['sha256']
for c in selected:
 start=parse(finals[c['event_id']]['scheduled_start'])
 assert T0<start and T0<=freeze<start and T0<=parse(c['source_fetched_at'])<start and parse(c['start_utc'])==start
 assert c['side'] in ('yes','no') and float(c['ask'])==float(c[c['side']+'_ask']) and 0<float(c['ask'])<1 and 0<=float(c['model_p'])<=1
markets={}; tickers=sorted({c['ticker'] for c in selected})
for i in range(0,len(tickers),40):
 batch=tickers[i:i+40]
 response=requests.get('https://api.elections.kalshi.com/trade-api/v2/markets',params={'tickers':','.join(batch),'limit':1000},timeout=20)
 response.raise_for_status(); got={m['ticker']:m for m in response.json()['markets']}
 assert set(got)==set(batch), (len(batch),len(got),set(batch)-set(got))
 markets.update(got)
checked=dt.datetime.now(dt.timezone.utc); cohort=[]; excluded=[]
for c in selected:
 m=markets[c['ticker']]; result=m.get('result'); stamp=m.get('settlement_ts')
 if m.get('status')!='finalized' or result not in ('yes','no') or not stamp or not T0<parse(stamp)<=checked:
  excluded.append({'ticker':c['ticker'],'side':c['side'],'event_id':c['event_id'],'status':m.get('status'),'result':result,'settlement_ts':stamp}); continue
 p=float(c['model_p']); ask=float(c['ask']); prod=ask if p>=.95 else .13*p+.87*ask
 cohort.append({'ticker':c['ticker'],'side':c['side'],'event_id':c['event_id'],'game':c['game'],'market_family':c['market_family'],'start_utc':finals[c['event_id']]['scheduled_start'],'model_p_observed_at':freeze.isoformat(),'model_p_observation_basis':'candidate freeze; forecast generated before T0','ask_observed_at':c['source_fetched_at'],'model_p':p,'ask':ask,'r_prod':prod,'result':int(c['side']==result),'market_result':result,'market_status':m['status'],'settlement_ts':stamp})
def avg(x): return sum(x)/len(x)
def brier(p,y): return (p-y)**2
def ll(p,y):
 p=max(.001,min(.999,p));return -(y*math.log(p)+(1-y)*math.log1p(-p))
def stats(rows):
 if not rows:return {'n':0,'games':0,'dates':0}
 return {'n':len(rows),'games':len({r['event_id'] for r in rows}),'dates':1,'hits':sum(r['result'] for r in rows),'mean_p':avg([r['model_p'] for r in rows]),'mean_r_prod':avg([r['r_prod'] for r in rows]),'mean_ask':avg([r['ask'] for r in rows]),**{f'{name}_minus_ask_{metric}':avg([fn(r[name],r['result'])-fn(r['ask'],r['result']) for r in rows]) for name in ('model_p','r_prod') for metric,fn in [('brier',brier),('ll',ll)]}}
result={'checked_at_utc':checked.isoformat(),'T0_utc':T0.isoformat(),'paper_freeze_pt':paper['frozen_at_pt'],'forecast_generated':json.loads(forecast)['generated'],'forecast_seal_sha256':entry['sha256'],'prior_cohort_sources':source_paths,'prior_unique_sides':len(prior),'source_candidate_sides':len(selected),'source_by_game':dict(collections.Counter(c['game'] for c in selected)),'requested_unique_tickers':len(tickers),'returned_unique_tickers':len(markets),'excluded_status_result_counts':[{'status':k[0],'result':k[1], 'sides':v} for k,v in collections.Counter((x['status'],x['result'] or '') for x in excluded).items()],'excluded':excluded,'slices':{'nhl_points_no':stats([]),'nba_props_p_ge_095':stats([r for r in cohort if r['model_p']>=.95]),'nfl_props_080_to_090':stats([]),'other_nba_props':stats([r for r in cohort if r['model_p']<.95])},'cohort':cohort,'notes':'Paper included candidates, recorded native asks not fills; candidate freeze observes computed p after T0, original forecast generated before T0; one date, no date-cluster CI.'}
(out/'results.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({k:v for k,v in result.items() if k not in ('cohort','excluded')},indent=2))
