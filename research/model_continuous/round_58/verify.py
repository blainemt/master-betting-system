#!/usr/bin/env python3
"""Independently verify saved holdout rows, exclusions, timing and score arithmetic."""
import collections, datetime as dt, gzip, json, math
from pathlib import Path
base=Path('research/model_continuous/round_58')
parse=lambda v:dt.datetime.fromisoformat(v.replace('Z','+00:00'))
t0=parse('2026-11-29T08:25:44Z')
with gzip.open('data/paper_trial_2026-11-06_to_2026-12-05/days/2026-11-29/candidates.json.gz','rt') as f: paper=json.load(f)
source={(r['ticker'],r['side']):r for r in paper['candidates_included']}
assert len(source)==len(paper['candidates_included'])
old=set()
for n in (48,53,56,57):
 j=json.loads(Path(f'research/model_continuous/round_{n}/results.json').read_text())
 old.update((r['ticker'],r['side']) for r in j['cohort'])
rows=[]
for name in ('results.json','results_lakers.json'):
 j=json.loads((base/name).read_text()); part=j['cohort']
 assert len(part)+len(j['excluded'])==j['candidate_sides']
 for r in part:
  key=(r['ticker'],r['side']); assert key not in old; old.add(key)
  c=source[key]; start=parse(r['start_utc'])
  assert t0 < start and t0 <= parse(r['model_p_observed_at']) < start and t0 <= parse(r['ask_observed_at']) < start
  assert parse(r['model_p_observed_at'])==parse(paper['frozen_at_pt']) and parse(r['ask_observed_at'])==parse(c['source_fetched_at'])
  assert parse(r['settlement_ts'])>t0 and r['market_status']=='finalized' and r['market_result'] in ('yes','no')
  assert r['model_p']==float(c['model_p']) and r['ask']==float(c['ask']) and r['result']==int(r['side']==r['market_result'])
  assert abs(r['r_prod']-(r['ask'] if r['model_p']>=.95 else .13*r['model_p']+.87*r['ask']))<1e-12
 rows.extend(part)

def calc(group):
 n=len(group)
 def avg(values): return sum(values)/n
 def ll(p,y):
  p=min(.999,max(.001,p)); return -y*math.log(p)-(1-y)*math.log1p(-p)
 return dict(n=n,games=len({x['event_id'] for x in group}),hits=sum(x['result'] for x in group),mean_p=avg(x['model_p'] for x in group),mean_prod=avg(x['r_prod'] for x in group),mean_ask=avg(x['ask'] for x in group),**{name+'_'+metric:avg((x[name]-x['result'])**2-(x['ask']-x['result'])**2 if metric=='brier' else ll(x[name],x['result'])-ll(x['ask'],x['result']) for x in group) for name in ('model_p','r_prod') for metric in ('brier','ll')})
assert all(r['model_p']<.95 for r in rows)
result={'verification':'passed','all':calc(rows),'by_game':{g:calc([r for r in rows if r['game']==g]) for g in sorted({r['game'] for r in rows})},'markets':len({r['ticker'] for r in rows}), 'ask_times':[min(r['ask_observed_at'] for r in rows),max(r['ask_observed_at'] for r in rows)],'settlement_times':[min(r['settlement_ts'] for r in rows),max(r['settlement_ts'] for r in rows)]}
(base/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
