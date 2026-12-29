#!/usr/bin/env python3
"""Score newly eligible NBA and NFL paper sides, with recorded same-side asks."""
import collections, datetime as dt, gzip, hashlib, json, math, time
from pathlib import Path
import requests

out=Path('research/model_continuous/round_118')
base=Path('data/paper_trial_2026-11-06_to_2026-12-05/days/2026-11-29')
parse=lambda x:dt.datetime.fromisoformat(x.replace('Z','+00:00'))
t0=parse('2026-11-29T08:25:44Z')
with gzip.open(base/'candidates.json.gz','rt') as f: paper=json.load(f)
freeze=parse(paper['frozen_at_pt'])
schedule=json.loads((out/'schedule_check.json').read_text())
assert all('error' not in r for r in schedule['rows'])
finals={str(e['id']):e for r in schedule['rows'] for e in r.get('started',[]) if e['completed']}
prior={}
for rd in range(27,118):
 for path in sorted(Path(f'research/model_continuous/round_{rd}').glob('results*.json')):
  for row in json.loads(path.read_text()).get('cohort',[]):
   key=(row['ticker'],row['side']); assert key not in prior; prior[key]=str(path)
selected=[c for c in paper['candidates_included'] if str(c['event_id']) in finals and (c['ticker'],c['side']) not in prior]
assert len({(c['ticker'],c['side']) for c in selected})==len(selected)
assert all((c['league']=='nfl' and (c['market'].startswith('PROP:') or c['market'] in ('SPREAD','TOTAL'))) or (c['league']=='nba' and c['market'].startswith('PROP:')) or (c['league']=='nhl' and c['market_family']=='player_points') for c in selected)
seal=json.loads((base/'forecasts_frozen/SEAL.json').read_text())
for name in ('nfl_2026-11-29_v4.json','games_2026-11-29.json','nba_2026-11-29.json','nhl_2026-11-29.json'):
 entry=next(x for x in seal['files'] if Path(x['dst']).name==name)
 assert hashlib.sha256((base/'forecasts_frozen'/name).read_bytes()).hexdigest()==entry['sha256']
for c in selected:
 start=parse(finals[str(c['event_id'])]['scheduled_start'])
 assert t0<start and t0<=freeze<start and t0<=parse(c['source_fetched_at'])<start and parse(c['start_utc'])==start
 assert c['side'] in ('yes','no') and float(c['ask'])==float(c[c['side']+'_ask']) and 0<float(c['ask'])<1 and 0<=float(c['model_p'])<=1
markets={}; failures=[]; tickers=sorted({c['ticker'] for c in selected})
for i in range(0,len(tickers),40):
 batch=tickers[i:i+40]
 for attempt in range(4):
  try:
   response=requests.get('https://api.elections.kalshi.com/trade-api/v2/markets',params={'tickers':','.join(batch),'limit':1000},timeout=20)
   response.raise_for_status(); got={m['ticker']:m for m in response.json()['markets']}
   markets.update(got)
   failures.extend(sorted(set(batch)-set(got)))
   break
  except requests.RequestException:
   if attempt==3: failures.extend(batch)
   else: time.sleep(2*(attempt+1))
 time.sleep(.3)
checked=dt.datetime.now(dt.timezone.utc); cohort=[]; excluded=[]
for c in selected:
 m=markets.get(c['ticker'],{}); result=m.get('result'); stamp=m.get('settlement_ts')
 if m.get('status')!='finalized' or result not in ('yes','no') or not stamp or not parse(finals[str(c['event_id'])]['scheduled_start'])<parse(stamp)<=checked:
  excluded.append({'ticker':c['ticker'],'side':c['side'],'event_id':c['event_id'],'status':m.get('status'),'result':result,'settlement_ts':stamp}); continue
 p=float(c['model_p']); ask=float(c['ask'])
 cohort.append({'ticker':c['ticker'],'side':c['side'],'event_id':c['event_id'],'game':c['game'],'market':c['market'],'league':c['league'],'start_utc':finals[str(c['event_id'])]['scheduled_start'],'model_p_observed_at':freeze.isoformat(),'model_p_observation_basis':'paper candidate freeze','ask_observed_at':c['source_fetched_at'],'model_p':p,'ask':ask,'r_prod':(p if c['league']=='nhl' and c['side']=='no' else ask if c['league']=='nfl' or p>=.95 else .35*p+.65*ask if c['league']=='nhl' else .13*p+.87*ask),'result':int(c['side']==result),'market_result':result,'market_status':m['status'],'settlement_ts':stamp})
def stats(rows):
 if not rows:return {'n':0,'games':0}
 def ll(p,y):
  p=max(.001,min(.999,p)); return -math.log(p if y else 1-p)
 n=len(rows)
 return {'n':n,'games':len({r['event_id'] for r in rows}),'dates':1,'hits':sum(r['result'] for r in rows),'mean_p':sum(r['model_p'] for r in rows)/n,'mean_r_prod':sum(r['r_prod'] for r in rows)/n,'mean_ask':sum(r['ask'] for r in rows)/n,'model_p_minus_ask_brier':sum((r['model_p']-r['result'])**2-(r['ask']-r['result'])**2 for r in rows)/n,'model_p_minus_ask_ll':sum(ll(r['model_p'],r['result'])-ll(r['ask'],r['result']) for r in rows)/n,'r_prod_minus_ask_brier':sum((r['r_prod']-r['result'])**2-(r['ask']-r['result'])**2 for r in rows)/n,'r_prod_minus_ask_ll':sum(ll(r['r_prod'],r['result'])-ll(r['ask'],r['result']) for r in rows)/n}
props=[r for r in cohort if r['league']=='nfl' and r['market'].startswith('PROP:')]
games=[r for r in cohort if r['league']=='nfl' and not r['market'].startswith('PROP:')]
nba=[r for r in cohort if r['league']=='nba']
nhl=[r for r in cohort if r['league']=='nhl']
result={'checked_at_utc':checked.isoformat(),'T0_utc':t0.isoformat(),'paper_freeze_pt':paper['frozen_at_pt'],'prior_unique_sides':len(prior),'source_candidate_sides':len(selected),'source_by_market':dict(collections.Counter(c['market'].split(':')[0] for c in selected)),'requested_unique_tickers':len(tickers),'returned_unique_tickers':len(markets),'missing_tickers':failures,'excluded_status_result_counts':[{'status':k[0],'result':k[1],'sides':v} for k,v in collections.Counter((x['status'],x['result'] or '') for x in excluded).items()],'excluded':excluded,'slices':{'nhl_player_points_no':stats([r for r in nhl if r['side']=='no']),'other_nhl_props':stats([r for r in nhl if r['side']!='no']),'nba_props_p_ge_095':stats([r for r in nba if r['model_p']>=.95]),'other_nba_props':stats([r for r in nba if r['model_p']<.95]),'nfl_props_080_to_090':stats([r for r in props if .8<=r['model_p']<=.9]),'other_nfl_props':stats([r for r in props if not .8<=r['model_p']<=.9]),'nfl_game':stats(games),'all':stats(cohort)},'cohort':cohort,'notes':'Paper included candidates; native recorded ask, not fill; candidate freeze observes p after T0; one date, no date-cluster CI; NFL production probability equals ask.'}
(out/'results.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({k:v for k,v in result.items() if k not in ('cohort','excluded')},indent=2))
