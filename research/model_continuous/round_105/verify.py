#!/usr/bin/env python3
"""Recheck inclusion, public settlements, and scores independently."""
import collections, datetime as dt, gzip, hashlib, json, math, time
from pathlib import Path
import requests
root=Path('research/model_continuous'); out=root/'round_105'
base=Path('data/paper_trial_2026-11-06_to_2026-12-05/days/2026-11-29')
d=json.loads((out/'results.json').read_text()); rows=d['cohort']
with gzip.open(base/'candidates.json.gz','rt') as f: paper=json.load(f)
source={(r['ticker'],r['side']):r for r in paper['candidates_included']}
prior=set()
for rd in range(27,105):
 for path in (root/f'round_{rd}').glob('results*.json'):
  for x in json.loads(path.read_text()).get('cohort',[]):
   k=(x['ticker'],x['side']); assert k not in prior; prior.add(k)
parse=lambda s:dt.datetime.fromisoformat(s.replace('Z','+00:00'))
t0=parse(d['T0_utc']); checked=parse(d['checked_at_utc']); keys=set()
schedule=json.loads((out/'schedule_check.json').read_text())
finals={str(x['id']):x for r in schedule['rows'] for x in r.get('started',[]) if x['completed']}
assert all('error' not in r for r in schedule['rows'])
for r in rows:
 k=(r['ticker'],r['side']); assert k not in prior and k not in keys; keys.add(k); c=source[k]
 assert r['league']==c['league'] and r['event_id']==c['event_id'] and r['market']==c['market']
 assert r['model_p']==c['model_p'] and r['ask']==c['ask']==c[c['side']+'_ask']
 assert abs(r['r_prod']-(r['model_p'] if r['league']=='nhl' and r['side']=='no' else r['ask'] if r['league']=='nfl' or r['model_p']>=.95 else .35*r['model_p']+.65*r['ask'] if r['league']=='nhl' else .13*r['model_p']+.87*r['ask']))<1e-15
 assert parse(r['model_p_observed_at'])==parse(paper['frozen_at_pt']) and r['ask_observed_at']==c['source_fetched_at']
 start=parse(r['start_utc']); assert r['event_id'] in finals and start==parse(finals[r['event_id']]['scheduled_start'])==parse(c['start_utc'])
 assert t0<start and t0<=parse(r['model_p_observed_at'])<start and t0<=parse(r['ask_observed_at'])<start<parse(r['settlement_ts'])<=checked
 assert r['market_status']=='finalized' and r['market_result'] in ('yes','no') and r['result']==int(r['side']==r['market_result'])
tickers=sorted({r['ticker'] for r in rows} | {r['ticker'] for r in d['excluded']}); markets={}
for i in range(0,len(tickers),40):
 batch=tickers[i:i+40]; response=requests.get('https://api.elections.kalshi.com/trade-api/v2/markets',params={'tickers':','.join(batch),'limit':1000},timeout=20); response.raise_for_status(); markets.update({x['ticker']:x for x in response.json()['markets']}); time.sleep(.3)
assert set(markets)==set(tickers)
for r in rows:
 m=markets[r['ticker']]; assert m['status']=='finalized' and m['result']==r['market_result'] and parse(m['settlement_ts'])==parse(r['settlement_ts'])
changes=[]
for r in d['excluded']:
 m=markets[r['ticker']]
 if (m['status'],m['result'],m.get('settlement_ts')) != (r['status'],r['result'],r['settlement_ts']):
  changes.append({'ticker':r['ticker'],'side':r['side'],'old_status':r['status'],'old_result':r['result'],'new_status':m['status'],'new_result':m['result'],'new_settlement_ts':m.get('settlement_ts')})
def stats(rr):
 if not rr:return {'n':0,'games':0}
 def logloss(p,y):
  p=min(.999,max(.001,p)); return -math.log(p if y else 1-p)
 n=len(rr)
 return {'n':n,'games':len({x['event_id'] for x in rr}),'dates':1,'hits':sum(x['result'] for x in rr),'mean_p':math.fsum(x['model_p'] for x in rr)/n,'mean_r_prod':math.fsum(x['r_prod'] for x in rr)/n,'mean_ask':math.fsum(x['ask'] for x in rr)/n,'model_p_minus_ask_brier':math.fsum((x['model_p']-x['result'])**2-(x['ask']-x['result'])**2 for x in rr)/n,'model_p_minus_ask_ll':math.fsum(logloss(x['model_p'],x['result'])-logloss(x['ask'],x['result']) for x in rr)/n,'r_prod_minus_ask_brier':math.fsum((x['r_prod']-x['result'])**2-(x['ask']-x['result'])**2 for x in rr)/n,'r_prod_minus_ask_ll':math.fsum(logloss(x['r_prod'],x['result'])-logloss(x['ask'],x['result']) for x in rr)/n}
props=[r for r in rows if r['league']=='nfl' and r['market'].startswith('PROP:')]; games=[r for r in rows if r['league']=='nfl' and not r['market'].startswith('PROP:')]; nba=[r for r in rows if r['league']=='nba']; nhl=[r for r in rows if r['league']=='nhl']
groups={'nhl_player_points_no':[r for r in nhl if r['side']=='no'],'other_nhl_props':[r for r in nhl if r['side']!='no'],'nba_props_p_ge_095':[r for r in nba if r['model_p']>=.95],'other_nba_props':[r for r in nba if r['model_p']<.95],'nfl_props_080_to_090':[r for r in props if .8<=r['model_p']<=.9],'other_nfl_props':[r for r in props if not .8<=r['model_p']<=.9],'nfl_game':games,'all':rows}
computed={k:stats(v) for k,v in groups.items()}
for k,score in computed.items():
 for field,value in score.items(): assert abs(value-d['slices'][k][field])<1e-12,(k,field)
assert len(source)==len(paper['candidates_included'])
current={(c['ticker'],c['side']) for c in paper['candidates_included'] if str(c['event_id']) in finals}-prior
assert current==keys|{(x['ticker'],x['side']) for x in d['excluded']}
assert not (keys & {(x['ticker'],x['side']) for x in d['excluded']})
verification={'verified_at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'prior_unique_sides':len(prior),'new_candidate_sides':len(current),'scored_sides':len(keys),'unscored_sides':len(d['excluded']),'independently_rechecked_tickers':len(tickers), 'independently_rechecked_excluded_sides':len(d['excluded']),'both_side_tickers':sum(v==2 for v in collections.Counter(r['ticker'] for r in rows).values()),'excluded_sides_changed_after_initial_check':changes,'slices':computed,'checks':'Re-requested all scored and excluded ticker statuses, results and settlement timestamps; changes in excluded statuses are recorded for the next round; confirmed no prior overlap and complete partition of candidate sides. Scored-side timing, rule and arithmetic checks run if the scored cohort is nonempty.'}
(out/'verification.json').write_text(json.dumps(verification,indent=2)+'\n'); print(json.dumps(verification,indent=2))
