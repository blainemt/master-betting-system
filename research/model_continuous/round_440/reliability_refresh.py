#!/usr/bin/env python3
"""Fixed already-scored November 29 cohort, conservative saturated exclusion."""
import datetime as dt, hashlib, json, math
from collections import defaultdict
from pathlib import Path
D=Path('research/model_continuous/round_440')
ref=json.loads(Path('research/model_continuous/round_291/reliability/results.json').read_text())
t0=dt.datetime.fromisoformat('2026-11-29T08:25:44+00:00')
def time(s):return dt.datetime.fromisoformat(s.replace('Z','+00:00'))
def bucket(p):
 for upper,name in ((.5,'<50'),(.6,'50-60'),(.7,'60-70'),(.8,'70-80'),(.9,'80-90'),(.95,'90-95')):
  if p<upper:return name
 raise ValueError(p)
rows=[];excluded=[];seen=set()
for path,sha in sorted(ref['inputs_sha256'].items()):
 raw=Path(path).read_bytes();assert hashlib.sha256(raw).hexdigest()==sha
 for r in json.loads(raw)['cohort']:
  key=(r['ticker'],r['side'].lower());assert key not in seen;seen.add(key)
  start=time(r.get('start_utc') or r['scheduled_start']);assert start>t0 and t0<=time(r['model_p_observed_at'])<start and t0<=time(r['ask_observed_at'])<start and time(r.get('settlement_ts') or r['settlement_utc'])>t0
  p=float(r['model_p']);a=float(r['ask']);y=int(r['result']);assert math.isfinite(p) and math.isfinite(a) and 0<=p<=1 and 0<=a<=1 and y in (0,1)
  assert r.get('market_result') not in ('yes','no') or y==int(r['market_result']==key[1])
  flags=any(r.get(k) is True for k in ('model_p_saturated','model_p_capped',key[1]+'_model_p_saturated',key[1]+'_model_p_capped'))
  rawp=r.get('model_p_raw');raw_saturated=rawp is not None and (float(rawp)<=.05 or float(rawp)>=.95)
  if p<=.05 or p>=.95 or flags or raw_saturated:excluded.append(key);continue
  game=r.get('event_id') or r.get('game');assert game
  rows.append({'ticker':key[0],'side':key[1],'game':game,'p':p,'ask':a,'y':y,'bucket':bucket(p)})
assert len(seen)==ref['n'] and len(rows)+len(excluded)==len(seen)
def summary(a):
 n=len(a);return {'n':n,'games':len({r['game'] for r in a}),'hits':sum(r['y'] for r in a),'mean_p':sum(r['p'] for r in a)/n if n else None,'mean_ask':sum(r['ask'] for r in a)/n if n else None}
groups=defaultdict(list)
for row in rows:groups[row['bucket']].append(row)
result={'source_rows':len(seen),'excluded_saturated_or_flagged':len(excluded),'source_files':len(ref['inputs_sha256']),'all':summary(rows),'buckets':{k:summary(groups[k]) for k in ('<50','50-60','60-70','70-80','80-90','90-95')}}
(D/'reliability_results.json').write_text(json.dumps(result,indent=2)+'\n')
(D/'reliability_rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows))
print(json.dumps(result,indent=2))
