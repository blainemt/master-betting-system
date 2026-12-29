#!/usr/bin/env python3
import collections,csv,json,math
from pathlib import Path
import numpy as np
from sklearn.linear_model import LogisticRegression
D=Path('research/model_continuous/round_204')
cohort=[json.loads(x) for x in Path('research/model_continuous/round_199/rows.jsonl').open()]
rows=[json.loads(x) for x in (D/'rows.jsonl').open()]; result=json.loads((D/'results.json').read_text())
source=[r for r in cohort if r['ticker'].startswith(('KXNFLRECYDS-','KXNFLREC-'))]
assert len(source)==result['counts']['eligible_cohort'] and len(rows)==result['counts']['included']
key=lambda r:(r['ticket_date_pt'],r['ticker'],r['side'])
assert len({key(r) for r in rows})==len(rows)
orig={key(r):r for r in source}
with Path('data/_guardian_backfill/2026-11-30_allsports/nfl/games.csv').open() as f:games={r['game_id']:r for r in csv.DictReader(f) if r['season']=='2026' and r['game_type']=='REG'}
w=collections.defaultdict(list)
with Path('data/_guardian_backfill/2026-11-30_allsports/nfl/stats_player_week_2026.csv').open() as f:
 for r in csv.DictReader(f):
  if r['season']=='2026' and r['season_type']=='REG' and r['game_id'] in games:w[(r['game_id'],r['team'])].append(r)
expected={}; excluded=collections.Counter()
for a in source:
 assert len(a['prior_games'])==3
 assert all(games[g]['gameday']<a['game_date'] and a['team'] in [games[g]['away_team'],games[g]['home_team']] for g in a['prior_games'])
 blocks=[w[(g,a['team'])] for g in a['prior_games']]
 if not all(blocks):excluded['missing_stats']+=1;continue
 try:
  assert all(math.isfinite(float(t['targets'])) and float(t['targets'])>=0 and t['player_id'] for block in blocks for t in block)
 except (AssertionError,ValueError):excluded['invalid_targets']+=1;continue
 c=collections.Counter()
 for block in blocks:
  for t in block:
   if t['player_id']!=a['player_id']:c[t['player_id']]+=float(t['targets'])
 total=sum(c.values())
 if total<=0:excluded['zero_other_targets']+=1;continue
 expected[key(a)]=sum(x*x for x in c.values())/total**2
assert set(expected)=={key(r) for r in rows}
for k,v in excluded.items():assert v==result['counts'][k]
for r in rows:
 assert abs(r['concentration']-expected[key(r)])<1e-12
 for field in ('p','ask','hit','share','prior_short','current_short','event','game_date','player_id','prior_games','team'):
  assert r[field]==orig[key(r)][field]
assert len({r['event'] for r in rows})==result['scored']['games'] and len({r['game_date'] for r in rows})==result['scored']['dates'] and sum(r['hit'] for r in rows)==result['scored']['hits']
def x(r,extra):
 p=max(.001,min(.999,r['p']));z=[math.log(p/(1-p)),r['share']-.2,r['prior_short'],r['current_short']]
 return z+[r['concentration']] if extra else z
for event in {r['event'] for r in rows}:
 train=[r for r in rows if r['event']!=event]
 for name,extra in [('additive',False),('candidate',True)]:
  mod=LogisticRegression(C=.1,solver='lbfgs',max_iter=2000).fit([x(r,extra) for r in train],[r['hit'] for r in train])
  for r in rows:
   if r['event']==event: assert abs(mod.predict_proba([x(r,extra)])[0,1]-r[name])<1e-12
for name in ['p','ask','additive','candidate']:
 p=np.array([r[name] for r in rows]);y=np.array([r['hit'] for r in rows]);q=np.clip(p,.001,.999)
 assert abs(np.mean((p-y)**2)-result['scores'][name]['brier'])<1e-12
 assert abs(np.mean(-y*np.log(q)-(1-y)*np.log1p(-q))-result['scores'][name]['logloss'])<1e-12
events=sorted({r['event'] for r in rows});rng=np.random.default_rng(204);samples=rng.integers(0,len(events),size=(5000,len(events)))
for comp in ('additive','ask','raw_minus_ask'):
 a='p' if comp=='raw_minus_ask' else 'candidate';b='ask' if comp=='raw_minus_ask' else comp
 for metric in ('brier','logloss'):
  def loss(p,y):
   if metric=='brier':return (p-y)**2
   q=max(.001,min(.999,p));return -y*math.log(q)-(1-y)*math.log1p(-q)
  diff=np.array([loss(r[a],r['hit'])-loss(r[b],r['hit']) for r in rows]);groups=[[i for i,r in enumerate(rows) if r['event']==event] for event in events]
  boots=[np.mean([diff[j] for k in sample for j in groups[k]]) for sample in samples]
  target=result['differences'][comp][metric]
  assert abs(float(np.mean(diff))-target['mean'])<1e-12
  assert np.allclose(np.quantile(boots,[.025,.975]),target['ci95'],atol=1e-12)
out={'cohort':len(source),'included':len(rows),'excluded':dict(excluded),'games':len(events),'dates':len({r['game_date'] for r in rows}),'hits':sum(r['hit'] for r in rows),'checks':'PASS: joins, input preservation, source reconstruction, folds, scores, bootstrap'}
(D/'verification.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');print(json.dumps(out))
