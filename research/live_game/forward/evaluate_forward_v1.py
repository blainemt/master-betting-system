#!/usr/bin/env python3
"""Read-only, frozen v1 forward evaluation, paired on identical contracts."""
import sys, json, sqlite3, collections, gzip, random
from pathlib import Path
from statistics import mean
sys.path.insert(0,'/workspace/master-betting/research/live_game')
import clock_model as cm
OUT=Path('/workspace/master-betting/research/live_game/forward/2026-12-08')
train=json.loads(Path('/workspace/master-betting/research/live_game/results/clock_emp_v1_train.json').read_text())
c=sqlite3.connect('file:/workspace/master-betting/data/master.db?mode=ro',uri=True);c.execute('pragma query_only=on');c.row_factory=sqlite3.Row
cut=cm.parse_iso('2026-12-01T05:55:00Z')
events=[dict(x) for x in c.execute("SELECT * FROM events WHERE league='nba' AND completed=1 AND start_utc IS NOT NULL") if cm.parse_iso(x['start_utc'])>cut]
rows=[]; skips=collections.Counter(); events_seen=[]
def key(q): return (q['market'],q['selection'],q['line'])
def opp(q):
 s={'home':'away','away':'home','over':'under','under':'over'}.get((q['selection'] or '').lower())
 if not s: return None
 line=-q['line'] if q['market']=='SPREAD' and q['line'] is not None else q['line']
 return q['market'],s,line
for e in sorted(events,key=lambda x:x['start_utc']):
 eid=e['event_id']; s=cm.load_summary(eid)
 if not s: skips['missing_summary']+=1; continue
 try:
  if not s['header']['competitions'][0]['status']['type']['completed']: skips['summary_not_final']+=1; continue
 except (KeyError,IndexError): skips['summary_no_final_status']+=1;continue
 plays=list(cm.iter_plays(s)); scores=cm.final_scores(s,plays)
 if not plays or not scores: skips['missing_plays_or_score']+=1;continue
 if scores!=(e['home_score'],e['away_score']): skips['final_disagreement']+=1;continue
 # Frozen nearest_play stops on the first future wallclock; ESPN's source order
 # is not guaranteed chronological. Stable sort to meet the rule's as-of join.
 plays.sort(key=lambda play:cm.parse_iso(play['wallclock']))
 qs=[dict(q) for q in c.execute("SELECT market,selection,line,price,ask,fetched_at,pregame FROM quotes WHERE event_id=? AND league='nba' AND book='Kalshi' AND market IN ('SPREAD','TOTAL','ML')",(eid,))]
 before={}; after=[]; start=cm.parse_iso(e['start_utc'])
 for q in qs:
  try:t=cm.parse_iso(q['fetched_at'])
  except (ValueError,TypeError): skips['bad_timestamp']+=1;continue
  p=cm.yes_ask(q['price'],q['ask'])
  if p is None:continue
  if t<start:
   k=key(q)
   if k not in before or t>before[k][0]:before[k]=(t,p)
  else:after.append(q)
 # Paired asks at identical timestamp imply a bid = 1 - opposite ask.
 bytime=collections.defaultdict(dict)
 for q in after:
  ask=cm.yes_ask(None,q['ask']); k=key(q)
  if k in bytime[q['fetched_at']]: skips['duplicate_timestamp_contract']+=1
  bytime[q['fetched_at']][k]=ask
 before_n=len(rows)
 for q in after:
  p=cm.yes_ask(q['price'],q['ask']); pl=cm.nearest_play(plays,q['fetched_at'])
  if pl is None:skips['no_aligned_play']+=1;continue
  y=cm.grade_quote(q['selection'],q['market'],q['line'],*scores)
  v=cm.predict(train,pl['sec_rem'],pl['in_ot'],pl['margin'],pl['total'],q['market'],q['selection'],q['line'])
  if y is None or v is None:skips['ungradable_or_unmodeled']+=1;continue
  opposite=bytime[q['fetched_at']].get(opp(q)); mid=None
  actual_ask=cm.yes_ask(None,q['ask'])
  if actual_ask is not None and opposite is not None and actual_ask+opposite>=1-1e-9: mid=(actual_ask+1-opposite)/2
  pre=before.get(key(q)); baseline=pre[1] if pre else None
  rows.append(dict(event_id=eid,timestamp=q['fetched_at'],market=q['market'],selection=q['selection'],line=q['line'],period=pl['period'],sec_rem=pl['sec_rem'],in_ot=pl['in_ot'],play_wallclock=pl['wallclock'],result=y,model=v,pregame=baseline,market_mid=mid,ask=p))
 events_seen.append({'event_id':eid,'start':e['start_utc'],'after_quotes':len(after),'graded_contract_rows':len(rows)-before_n})
c.close()
def met(rs, comparator=None):
 if comparator:rs=[r for r in rs if r[comparator] is not None]
 if not rs:return {'games':0,'quote_times':0,'contract_rows':0}
 def loss(f):return {'logloss':mean(cm.logloss(r[f],r['result']) for r in rs),'brier':mean(cm.brier(r[f],r['result']) for r in rs)}
 d={'games':len({r['event_id'] for r in rs}),'quote_times':len({(r['event_id'],r['timestamp']) for r in rs}),'contract_rows':len(rs),'v1':loss('model')}
 if comparator:d[comparator]=loss(comparator)
 return d
slices={'all':rows}
for p in range(1,5):slices[f'Q{p}']=[r for r in rows if r['period']==p]
slices['last_5_min_regulation']=[r for r in rows if r['period']==4 and r['sec_rem']<=300]
slices['OT']=[r for r in rows if r['in_ot']]
slices.update({market:[r for r in rows if r['market']==market] for market in ('ML','SPREAD','TOTAL')})
slices['ask_ge_075']=[r for r in rows if r['ask']>=.75]
for _,_,tb in cm.TIME_BINS:
 slices['frozen_time_'+tb]=[r for r in rows if cm.time_bin(r['sec_rem'],r['in_ot'])==tb]
metrics={k:{'all':met(v),'vs_pregame':met(v,'pregame'),'vs_mid':met(v,'market_mid'),'vs_ask':met(v,'ask')} for k,v in slices.items()}
def play_age(r):return (cm.parse_iso(r['timestamp'])-cm.parse_iso(r['play_wallclock'])).total_seconds()
metrics['sensitivity_nonanticipating']={'vs_pregame':met([r for r in rows if play_age(r)>=0],'pregame'),'vs_mid':met([r for r in rows if play_age(r)>=0],'market_mid')}
metrics['sensitivity_fresh_120s']={'vs_pregame':met([r for r in rows if 0<=play_age(r)<=120],'pregame'),'vs_mid':met([r for r in rows if 0<=play_age(r)<=120],'market_mid')}
def bootstrap(rs,field):
 by=collections.defaultdict(list)
 for r in rs:
  if r[field] is not None:by[r['event_id']].append(r)
 if len(by)<2:return None
 games=sorted(by); rng=random.Random(20261203); diffs={'logloss':[],'brier':[]}
 for _ in range(2000):
  picked=[rng.choice(games) for _ in games]
  sample=[r for g in picked for r in by[g]]
  for name,fn in [('logloss',cm.logloss),('brier',cm.brier)]:
   diffs[name].append(mean(fn(r['model'],r['result'])-fn(r[field],r['result']) for r in sample))
 return {name:{'p05':sorted(vals)[99],'p95':sorted(vals)[1899]} for name,vals in diffs.items()}
metrics['all']['vs_ask']['game_clustered_90_percent_interval_v1_minus_ask']=bootstrap(rows,'ask')
with gzip.open(OUT/'v1_forward_rows.jsonl.gz','wt') as f:
 for row in rows:f.write(json.dumps(row)+'\n')
(OUT/'v1_forward_metrics.json').write_text(json.dumps({'definition':'one row per quoted contract; timestamps count unique game and fetch time','events':events_seen,'skip':dict(skips),'state_alignment':{'before_first_play_contract_rows':sum(play_age(r)<0 for r in rows),'state_older_than_120_seconds_contract_rows':sum(play_age(r)>120 for r in rows)},'metrics':metrics},indent=2)+'\n')
print(json.dumps({'events':events_seen,'skip':dict(skips),'metrics':metrics},indent=2))
