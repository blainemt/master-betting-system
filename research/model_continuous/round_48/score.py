#!/usr/bin/env python3
"""Score frozen paper candidates for the first post-T0 final game; public GET only."""
import collections, datetime as dt, gzip, hashlib, json, math
from pathlib import Path
import requests

base=Path('data/paper_trial_2026-11-06_to_2026-12-05/days/2026-11-29')
out=Path('research/model_continuous/round_48')
T0=dt.datetime.fromisoformat('2026-11-29T08:25:44+00:00')
parse=lambda s:dt.datetime.fromisoformat(s.replace('Z','+00:00'))
with gzip.open(base/'candidates.json.gz','rt') as f: paper=json.load(f)
freeze=parse(paper['frozen_at_pt'])
schedule=json.loads((out/'schedule_check.json').read_text())
events=[e for row in schedule['rows'] for e in row.get('started',[]) if e['id']=='401892823']
assert len(events)==1 and events[0]['completed']
event=events[0]; start=parse(event['scheduled_start'])
assert T0 <= freeze < start and T0 < start
source=[r for r in paper['candidates_included'] if r.get('event_id')==event['id']]
assert source and len({(r['ticker'],r['side']) for r in source})==len(source)
seal=json.loads((base/'forecasts_frozen/SEAL.json').read_text())
entry=next(f for f in seal['files'] if Path(f['dst']).name=='nhl_2026-11-29.json')
forecast=(base/'forecasts_frozen/nhl_2026-11-29.json').read_bytes()
assert hashlib.sha256(forecast).hexdigest()==entry['sha256']
tickers=sorted({r['ticker'] for r in source})
r=requests.get('https://api.elections.kalshi.com/trade-api/v2/markets',params={'tickers':','.join(tickers),'limit':1000},timeout=20)
r.raise_for_status()
markets={m['ticker']:m for m in r.json()['markets']}
assert set(markets)==set(tickers)
cohort=[]; excluded=[]
for c in source:
 m=markets[c['ticker']]
 assert parse(c['start_utc'])==start
 assert T0 <= parse(c['source_fetched_at']) < start
 assert c['market_family']=='player_points' and c['league']=='nhl'
 if m.get('status')!='finalized' or m.get('result') not in ('yes','no') or not m.get('settlement_ts') or parse(m['settlement_ts']) <= T0:
  excluded.append({'ticker':c['ticker'],'side':c['side'],'status':m.get('status'),'result':m.get('result'),'settlement_ts':m.get('settlement_ts')});continue
 p=float(c['model_p']); ask=float(c['ask'])
 assert 0<=p<=1 and 0<ask<1 and c['side'] in ('yes','no')
 result=int(c['side']==m['result'])
 prod=p if c['side']=='no' else (ask if p>=0.95 else .35*p+.65*ask)
 cohort.append({'ticker':c['ticker'],'side':c['side'],'event_id':event['id'],'game':c['game'], 'market_family':c['market_family'], 'start_utc':event['scheduled_start'], 'model_p_observed_at':freeze.isoformat(),'model_p_observation_basis':'candidate freeze; forecast generated before T0','ask_observed_at':c['source_fetched_at'],'model_p':p,'ask':ask,'r_prod':prod,'result':result,'market_result':m['result'],'market_status':m['status'],'settlement_ts':m['settlement_ts']})

def avg(xs):return sum(xs)/len(xs)
def brier(p,y):return (p-y)**2
def ll(p,y):
 p=max(.001,min(.999,p));return -(y*math.log(p)+(1-y)*math.log1p(-p))
def stats(rows):
 if not rows:return {'n':0}
 return {'n':len(rows),'games':len({x['event_id'] for x in rows}),'dates':1,'hits':sum(x['result'] for x in rows),'mean_p':avg([x['model_p'] for x in rows]),'mean_r_prod':avg([x['r_prod'] for x in rows]),'mean_ask':avg([x['ask'] for x in rows]),**{f'{name}_minus_ask_{metric}':avg([fn(x[name],x['result'])-fn(x['ask'],x['result']) for x in rows]) for name in ('model_p','r_prod') for metric,fn in [('brier',brier),('ll',ll)]}}
results={'checked_at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'game':event,'candidate_freeze_pt':paper['frozen_at_pt'],'forecast_generated':json.loads(forecast)['generated'],'forecast_seal':entry,'forecast_sealed_at_pt':seal['frozen_at_pt'],'requested_unique_tickers':len(tickers),'returned_unique_tickers':len(markets),'candidate_sides':len(source),'excluded':excluded,'voids_identified':0,'notes':'Paper included candidates; native recorded asks, not fills. Candidate freeze is observation of computed p after T0, not its original issuance; forecast generated before T0. Binary finalized market results only. Date-cluster CI unavailable on one date. NHL points NO uses recorded p; YES uses frozen NHL prop mapping.','slices':{'nhl_player_points_no':stats([x for x in cohort if x['side']=='no']),'other_nhl_props':stats([x for x in cohort if x['side']!='no'])},'cohort':cohort}
(out/'results.json').write_text(json.dumps(results,indent=2)+'\n')
print(json.dumps({k:v for k,v in results.items() if k not in ('cohort','forecast_seal')},indent=2))
