#!/usr/bin/env python3
import csv,json,math,re
from collections import Counter
from datetime import datetime,timezone
from pathlib import Path
p=Path('research/model_continuous/freeze_2026-12-02')
e=json.loads((p/'evidence.json').read_text()); rows=list(csv.DictReader((p/'freeze.csv').open())); cutoff=datetime.fromisoformat(e['cutoff_utc'])
def dt(s):return datetime.fromisoformat(s.replace('Z','+00:00'))
def norm(s):return re.sub('[^a-z0-9]','',str(s).lower())
assert len(rows)==len(e['evidence'])==len({r['game_id'] for r in rows})
counts=Counter(); ages=[]; mappings=[]
for r in rows:
 z=e['evidence'][r['game_id']]; sched=z['schedule']; start=dt(sched['date']); f=z['forecast']; q=z['mapping']; a=z['ask']
 assert r['game_id']==sched['id'] and r['home']==sched['home'] and r['away']==sched['away'] and dt(r['tip_pt'])==start
 assert r['status']=='INCLUDED' and sched['status']=='STATUS_SCHEDULED' and start>cutoff
 assert f is not None and str(f['game_id'])==r['game_id'] and dt(f['start_utc'])==start and dt(f['observed_at'])<start and dt(f['observed_at'])<=cutoff
 assert f['price_free'] and f['frozen_model_sha256']==e['model_sha256'] and float(r['model_p'])==f['p_home_win']
 v=float(r['model_p']); assert r['bucket']==('<70' if v<.7 else '70-90' if v<=.9 else '>90')
 if q:
  assert len(z['matching_tickers'])==1 and q['ticker']==r['ticker'] and str(q['game_id'])==r['game_id'] and q['run_id']==f['run_id']
  assert q['side']=='yes' and q['series']=='KXNCAAMBGAME' and q['family']=='winner' and q['market_status']=='active' and abs(q['model_p']-v)<1e-12
  assert dt(q['observed_at'])<=cutoff and dt(q['observed_at'])<start
  h=norm(f['home']); ha=norm(f['home_abbr']); aw=norm(f['away']); aa=norm(f['away_abbr']); t=norm(q['yes_sub_title']); assert t and (t==h or t==ha or t in h or h in t) and not (t==aw or t==aa or t in aw or aw in t)
 if a:
  assert q and a['ticker']==q['ticker'] and a['status']=='active' and float(r['ask'])==a['ya'] and 0<float(r['ask'])<1
  assert dt(a['observed_at'])<=cutoff and dt(a['observed_at'])<start and r['ask_observed_at']==a['observed_at']
  counts['priced']+=1;counts['priced_'+r['bucket']]+=1; ages.append((cutoff-dt(a['observed_at'])).total_seconds()/3600)
 else:
  assert r['ask']=='';counts['unpriced']+=1
 counts['included']+=1
 assert r['side']=='YES'
 assert r['model_observed_at']==f['observed_at']
 if q:counts['mapped']+=1
print(json.dumps({'verified':True,'counts':dict(counts),'min_ask_age_hours':min(ages) if ages else None,'max_ask_age_hours':max(ages) if ages else None,'earliest_start_utc':min(dt(r['tip_pt']) for r in rows).astimezone(timezone.utc).isoformat(),'schedule_model_team_identity_independently_verified':False},indent=2))
