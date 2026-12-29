#!/usr/bin/env python3
import collections, csv, datetime as dt, hashlib, json, math, re, unicodedata
from pathlib import Path
import numpy as np
from sklearn.linear_model import LogisticRegression

ROOT=Path('research/model_continuous/round_199')
PATHS={'legs':Path('research/model_continuous/round_194/legs.jsonl'),
       'stats':Path('data/_guardian_backfill/2026-11-30_allsports/nfl/stats_player_week_2026.csv'),
       'games':Path('data/_guardian_backfill/2026-11-30_allsports/nfl/games.csv'),
       'prereg':ROOT/'PREREG.md'}
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def norm(s): return re.sub('[^A-Z]','',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().upper())
def kal(team): return {'JAX':'JAC','LA':'LAR','WAS':'WAS'}.get(team,team)
def parse_date(s): return dt.datetime.strptime(s,'%y%b%d').date()
def finite(x):
 try: return math.isfinite(float(x))
 except (TypeError,ValueError): return False

with PATHS['games'].open() as f:
 games=[g for g in csv.DictReader(f) if g['season']=='2026' and g['game_type']=='REG']
byid={g['game_id']:g for g in games}; index=collections.defaultdict(list)
for g in games:
 date=dt.date.fromisoformat(g['gameday'])
 index[(date,kal(g['away_team'])+kal(g['home_team']))].append(g)
stats=collections.defaultdict(list)
with PATHS['stats'].open() as f:
 for r in csv.DictReader(f):
  if r['season']=='2026' and r['season_type']=='REG' and r['game_id'] in byid:
   stats[(r['game_id'],r['team'])].append(r)
raw=[]
for line in PATHS['legs'].open():
 r=json.loads(line)
 if r.get('sport')!='NFL' or not r.get('ticker','').startswith(('KXNFLRECYDS-','KXNFLRSHYDS-','KXNFLREC-')): continue
 if r.get('status')!='graded' or r.get('side') not in ('yes','no') or not r.get('game'):continue
 if not(finite(r.get('p')) and finite(r.get('ask')) and 0<=float(r['p'])<=1 and 0<float(r['ask'])<1):continue
 if '-26NOV29' in r['ticker']: raise AssertionError('prohibited date')
 raw.append(r)
raw.sort(key=lambda r:(r['ticket'],r['leg_index']))
uniq={}
for r in raw: uniq.setdefault((r['ticket_date_pt'],r['ticker'],r['side']),r)
counts=collections.Counter(); rows=[]
for r in uniq.values():
 t=r['ticker']; parts=t.split('-'); match=re.fullmatch(r'(\d{2}[A-Z]{3}\d{2})([A-Z]+)',parts[1]) if len(parts)>=4 else None
 if not match: counts['bad_ticker_event']+=1;continue
 try: day=parse_date(match[1])
 except ValueError: counts['bad_event_date']+=1;continue
 found=index.get((day,match[2]),[])
 if len(found)!=1:counts['game_not_unique']+=1;continue
 g=found[0]; target=[]
 for tm in (g['home_team'],g['away_team']):
  kt=kal(tm)
  if parts[2].startswith(kt): target.append((tm,parts[2][len(kt):]))
 if len(target)!=1:counts['team_not_unique']+=1;continue
 team,label=target[0]; label=re.sub(r'\d+$','',label)
 if not re.fullmatch('[A-Z]+',label):counts['bad_player_label']+=1;continue
 prior=sorted((h for h in games if team in (h['home_team'],h['away_team']) and h['gameday']<g['gameday']),key=lambda h:h['gameday'])[-3:]
 if len(prior)!=3:counts['insufficient_prior_games']+=1;continue
 rest=[]; histories=[]
 for h in prior:
  rv=h['home_rest'] if h['home_team']==team else h['away_rest']
  if not finite(rv):break
  rest.append(float(rv)); histories.extend(stats.get((h['game_id'],team),[]))
 if len(rest)!=3:counts['missing_prior_rest']+=1;continue
 if any(not stats.get((h['game_id'],team)) for h in prior):counts['missing_team_stats']+=1;continue
 possibilities={}
 for x in histories:
  names=x['player_display_name'].split()
  if len(names)>=2 and norm(names[0])[:1]+norm(''.join(names[1:]))==label:
   possibilities[x['player_id']]=x['player_display_name']
 if len(possibilities)!=1:counts['player_not_unique']+=1;continue
 pid,name=next(iter(possibilities.items()))
 column='carries' if t.startswith('KXNFLRSHYDS-') else 'targets'
 if any(not finite(x[column]) for x in histories): counts['invalid_usage']+=1;continue
 denom=sum(float(x[column]) for x in histories); own=sum(float(x[column]) for x in histories if x['player_id']==pid)
 if denom<=0:counts['zero_team_usage']+=1;continue
 current_rest=g['home_rest'] if g['home_team']==team else g['away_rest']
 if not finite(current_rest):counts['missing_current_rest']+=1;continue
 share=own/denom; short=sum(v<=5 for v in rest)/3
 rows.append({'ticker':t,'side':r['side'],'ticket':r['ticket'],'ticket_date_pt':r['ticket_date_pt'],
  'event':g['game_id'],'game_date':g['gameday'],'team':team,'player_id':pid,'player':name,
  'prior_games':[h['game_id'] for h in prior],'prior_rest':rest,'usage':own,'team_usage':denom,
  'share':share,'prior_short':short,'current_short':int(float(current_rest)<=5),
  'p':float(r['p']),'ask':float(r['ask']),'hit':r['hit']})
 counts['included']+=1
assert len(uniq)==sum(counts.values())
def features(r):
 p=np.clip(r['p'],.001,.999); return [math.log(p/(1-p)),r['share']-.2,r['prior_short'],r['current_short']]
for r in rows:r['interaction']=(r['share']-.2)*r['prior_short']
scored=[]; reasons=collections.Counter()
for event in sorted({r['event'] for r in rows}):
 train=[r for r in rows if r['event']!=event]; test=[r for r in rows if r['event']==event]
 if len({r['event'] for r in train})<5 or len(train)<20: reasons['insufficient_training']+=len(test);continue
 if len({r['hit'] for r in train})<2:reasons['one_training_class']+=len(test);continue
 if len({round(r['interaction'],12) for r in train})<2:reasons['constant_interaction']+=len(test);continue
 X=np.asarray([features(r) for r in train]); y=np.asarray([r['hit'] for r in train]); Xt=np.asarray([features(r) for r in test])
 for inter,key in ((False,'additive'),(True,'candidate')):
  m=LogisticRegression(C=.1,solver='lbfgs',max_iter=2000)
  xx=np.column_stack((X,[r['interaction'] for r in train])) if inter else X
  xt=np.column_stack((Xt,[r['interaction'] for r in test])) if inter else Xt
  m.fit(xx,y); pred=m.predict_proba(xt)[:,1]
  for r,p in zip(test,pred):r[key]=float(p)
 scored.extend(test)
def loss(p,y):
 p=np.array(p,dtype=float);y=np.array(y,dtype=float); q=np.clip(p,.001,.999)
 return (p-y)**2, -y*np.log(q)-(1-y)*np.log1p(-q)
out={'hashes':{k:sha(v) for k,v in PATHS.items()},'raw_paired_occurrences':len(raw),
     'deduplicated':len(uniq),'inclusion':dict(counts),'features':{'sides':len(rows),'games':len({r['event'] for r in rows}),
     'game_dates':len({r['game_date'] for r in rows}),'prior_short_counts':dict(collections.Counter(str(r['prior_short']) for r in rows))},
     'unscored_folds':dict(reasons),'scored':{'sides':len(scored),'games':len({r['event'] for r in scored}),
     'game_dates':len({r['game_date'] for r in scored}),'hits':sum(r['hit'] for r in scored)}}
if scored:
 scores={name:loss([r[name] for r in scored],[r['hit'] for r in scored]) for name in ('p','ask','additive','candidate')}
 out['scores']={name:{'brier':float(b.mean()),'logloss':float(l.mean())} for name,(b,l) in scores.items()}
 events=sorted({r['event'] for r in scored})
 if len(events)>=10:
  groups=[np.array([i for i,r in enumerate(scored) if r['event']==e]) for e in events]
  rng=np.random.default_rng(199); samples=rng.integers(0,len(events),size=(5000,len(events)))
  ci={}
  for j,key in enumerate(('brier','logloss')):
   d=scores['candidate'][j]-scores['additive'][j]; boot=[float(np.mean(d[np.concatenate([groups[i] for i in sample])])) for sample in samples]
   ci[key]=[float(x) for x in np.quantile(boot,[.025,.975])]
  out['candidate_minus_additive_game_bootstrap_95']=ci
(ROOT/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows))
(ROOT/'results.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
print(json.dumps(out,indent=2,sort_keys=True))
