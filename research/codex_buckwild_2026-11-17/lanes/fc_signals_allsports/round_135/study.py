#!/usr/bin/env python3
"""NHL total capture, fixed discovery-only protocols; no order or network access."""
from pathlib import Path
from collections import Counter, defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo
import csv, hashlib, json, math
import numpy as np
R=Path('/workspace/master-betting')
O=R/'research/codex_buckwild_2026-11-17/lanes/fc_signals_allsports/round_135'
Q=R/'research/codex_nov3_nhl/capture_20261103/markets_KXNHLTOTAL.json'
S=R/'research/codex_nov3_nhl/context_20261103/nhl_schedule.json'
E=R/'research/codex_nov4_kalshi/capture/schedule_nhl.json'
D=R/'research/catchup_recovery_2026_11_03/grading_v1/kalshi'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dt(x):
 try:
  t=datetime.fromisoformat(x.replace('Z','+00:00'))
  return t if t.tzinfo is not None and t.utcoffset() is not None else None
 except (TypeError,ValueError,AttributeError):return None
def num(x):
 try:
  v=float(x);return v if math.isfinite(v) else None
 except (TypeError,ValueError):return None
quotes=json.loads(Q.read_text()); sch=json.loads(S.read_text()); eps=json.loads(E.read_text())['payload']['events']
idx=defaultdict(list)
for d in sch['gameWeek']:
 if d.get('date')!='2026-11-03':continue
 for g in d.get('games',[]):
  try:
   t=dt(g.get('startTimeUTC')); away=g['awayTeam']['abbrev'];home=g['homeTeam']['abbrev']
   if t is not None and t.astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()=='2026-11-03':idx[away+home].append(t)
  except (KeyError,TypeError):continue
espn_nov3=sum(1 for e in eps if (dt(e.get('date')) is not None and dt(e.get('date')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()=='2026-11-03'))
res={'input_hashes':{str(p.relative_to(R)):sha(p) for p in (Q,S,E)},'schedule_nov3_keys':len(idx),'nov4_schedule_nov3_events':espn_nov3,'protocols':{},'settlement_hashes':{}}
allrows=[]
for protocol,floor,status in [('original',5.0,'open'),('amended',5.5,'active')]:
 counts=Counter();picked=[]
 for q in quotes:
  counts['capture_rows']+=1
  if num(q.get('floor_strike'))!=floor or q.get('strike_type')!='greater':continue
  counts['matching_floor']+=1
  if q.get('status')!=status:counts['excluded_status']+=1;continue
  counts['matching_status']+=1
  ticker=q.get('ticker',''); event=q.get('event_ticker',''); stamp=dt(q.get('_capture_utc')); occurrence=dt(q.get('occurrence_datetime'))
  if not ticker.startswith(event+'-') or not event.startswith('KXNHLTOTAL-26NOV03') or not stamp or not occurrence or not stamp<occurrence:
   counts['excluded_identity_or_capture']+=1;continue
  key=event.removeprefix('KXNHLTOTAL-26NOV03'); starts=idx.get(key,[])
  if len(starts)!=1 or not stamp<starts[0]:counts['excluded_schedule']+=1;continue
  counts['pregame_schedule_matched']+=1
  a=num(q.get('yes_ask_dollars'));b=num(q.get('yes_bid_dollars'));na=num(q.get('no_ask_dollars'));az=num(q.get('yes_ask_size_fp'));bz=num(q.get('yes_bid_size_fp'))
  if any(v is None for v in (a,b,na,az,bz)) or not(0<b<=a<1 and az>0 and bz>0 and abs(na-(1-b))<=1e-6):counts['excluded_quote']+=1;continue
  counts['sized_both_sides']+=1;picked.append((q,a,b,stamp,starts[0]))
 dup=Counter(q['event_ticker'] for q,*_ in picked)
 for q,a,b,stamp,start in picked:
  if dup[q['event_ticker']]!=1:counts['excluded_duplicate_event']+=1;continue
  counts['unique_events']+=1
  p=D/(q['ticker']+'.json')
  if not p.is_file():counts['excluded_no_settlement_file']+=1;continue
  res['settlement_hashes'][p.name]=sha(p)
  try:z=json.loads(p.read_text())['market']
  except (KeyError,ValueError,TypeError):counts['excluded_bad_settlement_file']+=1;continue
  st=dt(z.get('settlement_ts'));y=z.get('result')
  if z.get('ticker')!=q['ticker'] or z.get('event_ticker')!=q['event_ticker'] or num(z.get('floor_strike'))!=floor or z.get('strike_type')!=q.get('strike_type') or z.get('rules_primary')!=q.get('rules_primary') or y not in ('yes','no') or st is None or st<=stamp:
   counts['excluded_unverified_settlement']+=1;continue
  counts['settled_events']+=1
  allrows.append({'protocol':protocol,'ticker':q['ticker'],'game':q['event_ticker'],'capture':stamp.isoformat(),'start':start.isoformat(),'result':y,'yes_ask':a,'no_ask':1-b,'yes_size':num(q['yes_ask_size_fp']),'no_size':num(q['yes_bid_size_fp'])})
 res['protocols'][protocol]={'counts':dict(counts)}
# Bootstrap at game level. One event per game by guard.
rng=np.random.default_rng(135135)
for protocol in ('original','amended'):
 rows=[x for x in allrows if x['protocol']==protocol];stats={}
 for side in ('yes','no'):
  if not rows: stats[side]={'n':0,'reason':'no matching pregame sized quotes with verified settlement','p':1.0,'bh_q':1.0,'by_q':1.0};continue
  p=np.array([r[side+'_ask'] for r in rows]);y=np.array([int(r['result']==side) for r in rows]);fee=.07*p*(1-p);cost=p+fee;profit=y-cost
  stressed=p+.01;valid=stressed<1;sc=stressed[valid]+.07*stressed[valid]*(1-stressed[valid]);sp=y[valid]-sc
  n=len(rows); inds=rng.integers(n,size=(5000,n));drawp=profit[inds].mean(axis=1);drawroi=profit[inds].sum(axis=1)/cost[inds].sum(axis=1)
  stats[side]={'n':n,'dates':1,'hit':float(y.mean()),'ask':float(p.mean()),'calibration':float((p-y).mean()),'brier':float(((p-y)**2).mean()),'logloss':float((-y*np.log(p)-(1-y)*np.log1p(-p)).mean()),'profit_per_contract':float(profit.mean()),'roi':float(profit.sum()/cost.sum()),'profit_game_ci':np.quantile(drawp,[.025,.975]).tolist(),'roi_game_ci':np.quantile(drawroi,[.025,.975]).tolist(),'stress_n':int(valid.sum()),'stress_roi':float(sp.sum()/sc.sum()) if len(sc) else None,'p':1.0,'bh_q':1.0,'by_q':1.0,'date_inference':'unavailable: only one date'}
 res['protocols'][protocol]['sides']=stats
(O/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n')
with (O/'scored.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=['protocol','ticker','game','capture','start','result','yes_ask','no_ask','yes_size','no_size']);w.writeheader();w.writerows(allrows)
print(json.dumps(res,indent=2,sort_keys=True))
