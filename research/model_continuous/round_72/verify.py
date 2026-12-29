#!/usr/bin/env python3
"""Independently verify unscored side coverage and current Kalshi status."""
import collections, datetime as dt, gzip, json, time
from pathlib import Path
import requests
root=Path('research/model_continuous'); out=root/'round_72'
data=json.loads((out/'results.json').read_text()); sched=json.loads((out/'schedule_check.json').read_text())
with gzip.open('data/paper_trial_2026-11-06_to_2026-12-05/days/2026-11-29/candidates.json.gz','rt') as f: candidates=json.load(f)['candidates_included']
prior=set()
for rd in range(27,72):
 for p in (root/f'round_{rd}').glob('results*.json'):
  for x in json.loads(p.read_text()).get('cohort',[]):
   k=(x['ticker'],x['side']); assert k not in prior; prior.add(k)
finals={str(e['id']) for league in sched['rows'] for e in league.get('started',[]) if e['completed']}
assert all('error' not in r for r in sched['rows'])
new={(x['ticker'],x['side']) for x in candidates if str(x['event_id']) in finals}-prior
excluded={(x['ticker'],x['side']) for x in data['excluded']}
assert new==excluded and len(new)==len(data['excluded']) and not data['cohort']
tickers=sorted({x[0] for x in new}); got={}
for i in range(0,len(tickers),40):
 b=tickers[i:i+40]; r=requests.get('https://api.elections.kalshi.com/trade-api/v2/markets',params={'tickers':','.join(b),'limit':1000},timeout=20); r.raise_for_status(); got.update({m['ticker']:m for m in r.json()['markets']}); time.sleep(.3)
assert set(got)==set(tickers)
counts=collections.Counter((got[t]['status'],got[t].get('result') or '') for t,side in new)
verification={'checked_at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'candidate_sides':len(new),'distinct_tickers':len(tickers),'returned_tickers':len(got),'status_result_side_counts':[{'status':s,'result':r,'sides':n} for (s,r),n in sorted(counts.items())],'prior_unique_sides':len(prior),'new_scored_sides':len(data['cohort']),'scope':'included paper candidates in returned final-game schedules; independent re-request of every previously unscored ticker'}
(out/'verification.json').write_text(json.dumps(verification,indent=2)+'\n'); print(json.dumps(verification,indent=2))
