#!/usr/bin/env python3
"""Independent recomputation from saved rows, candidate file, and prior cohorts."""
import collections, datetime as dt, gzip, json, math
from pathlib import Path
p=Path('research/model_continuous/round_68')
d=json.loads((p/'results.json').read_text()); rows=d['cohort']
with gzip.open('data/paper_trial_2026-11-06_to_2026-12-05/days/2026-11-29/candidates.json.gz','rt') as f: paper=json.load(f)
source={(r['ticker'],r['side']):r for r in paper['candidates_included']}
prior=set()
for path in d['prior_cohort_sources']:
 for x in json.loads(Path(path).read_text())['cohort']:
  k=(x['ticker'],x['side']);assert k not in prior;prior.add(k)
parse=lambda x:dt.datetime.fromisoformat(x.replace('Z','+00:00'))
t0=parse(d['T0_utc']); checked=parse(d['checked_at_utc'])
keys=set(); scores=collections.defaultdict(list)
for r in rows:
 k=(r['ticker'],r['side']);assert k not in keys and k not in prior;keys.add(k); c=source[k]
 assert r['event_id']==c['event_id'] and r['model_p']==c['model_p'] and r['ask']==c['ask']==c[c['side']+'_ask']
 assert r['ask_observed_at']==c['source_fetched_at'] and parse(r['model_p_observed_at'])==parse(paper['frozen_at_pt'])
 assert t0<=parse(r['ask_observed_at'])<parse(r['start_utc']) and t0<=parse(r['model_p_observed_at'])<parse(r['start_utc'])<parse(r['settlement_ts'])<=checked
 assert r['market_status']=='finalized' and r['result']==int(r['side']==r['market_result']) and r['market_result'] in ('yes','no')
 assert abs(r['r_prod']-(r['ask'] if r['model_p']>=.95 else .13*r['model_p']+.87*r['ask']))<1e-15
 scores['ge095' if r['model_p']>=.95 else 'other'].append(r)
def score(rr):
 if not rr:return {'n':0}
 def b(p,y):return (p-y)**2
 def l(p,y):
  p=min(.999,max(.001,p));return -math.log(p if y else 1-p)
 n=len(rr)
 return {'n':n,'games':len({r['event_id'] for r in rr}),'hits':sum(r['result'] for r in rr),'mean_p':math.fsum(r['model_p'] for r in rr)/n,'mean_r_prod':math.fsum(r['r_prod'] for r in rr)/n,'mean_ask':math.fsum(r['ask'] for r in rr)/n,**{f'{field}_minus_ask_{name}':math.fsum(fn(r[field],r['result'])-fn(r['ask'],r['result']) for r in rr)/n for field in ('model_p','r_prod') for name,fn in [('brier',b),('ll',l)]}}
for sk,dk in [('ge095','nba_props_p_ge_095'),('other','other_nba_props')]:
 computed=score(scores[sk]); existing=d['slices'][dk]
 for k,v in computed.items(): assert abs(v-existing[k])<1e-12,(k,v,existing[k])
result={'verified_at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'prior_unique_sides':len(prior),'new_unique_sides':len(keys),'by_game':{g:score([r for r in rows if r['game']==g]) for g in sorted({r['game'] for r in rows})},'total':score(rows),'ask_time_min':min((r['ask_observed_at'] for r in rows), default=None),'ask_time_max':max((r['ask_observed_at'] for r in rows), default=None),'settlement_time_min':min((r['settlement_ts'] for r in rows), default=None),'settlement_time_max':max((r['settlement_ts'] for r in rows), default=None),'checks':'Matched candidates, same-side asks, no prior overlap, timing, finalized binary settlement, frozen mapping, independent arithmetic.'}
(p/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
