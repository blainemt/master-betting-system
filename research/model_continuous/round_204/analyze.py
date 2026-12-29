#!/usr/bin/env python3
import collections, csv, hashlib, json, math
from pathlib import Path
import numpy as np
from sklearn.linear_model import LogisticRegression
R=Path('research/model_continuous/round_204')
paths={'cohort':Path('research/model_continuous/round_199/rows.jsonl'),'stats':Path('data/_guardian_backfill/2026-11-30_allsports/nfl/stats_player_week_2026.csv'),'games':Path('data/_guardian_backfill/2026-11-30_allsports/nfl/games.csv'),'prereg':R/'PREREG.md'}
def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''): h.update(b)
 return h.hexdigest()
with paths['games'].open() as f: games={x['game_id']:x for x in csv.DictReader(f) if x['season']=='2026' and x['game_type']=='REG'}
stats=collections.defaultdict(list)
with paths['stats'].open() as f:
 for x in csv.DictReader(f):
  if x['season']=='2026' and x['season_type']=='REG' and x['game_id'] in games: stats[(x['game_id'],x['team'])].append(x)
counts=collections.Counter(); rows=[]
for line in paths['cohort'].open():
 r=json.loads(line)
 if not r['ticker'].startswith(('KXNFLRECYDS-','KXNFLREC-')):continue
 counts['eligible_cohort']+=1
 assert '26NOV29' not in r['ticker'] and r['hit'] in (0,1) and 0<=r['p']<=1 and 0<r['ask']<1
 assert len(r['prior_games'])==3 and len(set(r['prior_games']))==3
 assert all(games[g]['gameday']<r['game_date'] and r['team'] in (games[g]['away_team'],games[g]['home_team']) for g in r['prior_games'])
 prior=[stats[(g,r['team'])] for g in r['prior_games']]
 if any(not game for game in prior):counts['missing_stats']+=1;continue
 totals=collections.Counter();invalid=False
 for g in prior:
  for x in g:
   try:v=float(x['targets'])
   except ValueError:invalid=True;break
   if not math.isfinite(v) or v<0 or not x['player_id']:invalid=True;break
   if x['player_id']!=r['player_id']:totals[x['player_id']]+=v
  if invalid:break
 if invalid:counts['invalid_targets']+=1;continue
 den=sum(totals.values())
 if den<=0:counts['zero_other_targets']+=1;continue
 r={k:v for k,v in r.items() if k not in ('additive','candidate','interaction')}
 r['teammate_targets']={k:v for k,v in sorted(totals.items()) if v>0}
 r['other_targets']=den
 r['concentration']=sum((v/den)**2 for v in totals.values())
 rows.append(r);counts['included']+=1
assert counts['eligible_cohort']==sum(counts[k] for k in ('included','missing_stats','invalid_targets','zero_other_targets'))
def features(r):
 p=np.clip(r['p'],.001,.999)
 return [math.log(p/(1-p)),r['share']-.2,r['prior_short'],r['current_short']]
reasons=collections.Counter();scored=[]
for event in sorted({r['event'] for r in rows}):
 tr=[r for r in rows if r['event']!=event];te=[r for r in rows if r['event']==event]
 reason=None
 if len({r['event'] for r in tr})<5 or len(tr)<20:reason='insufficient_training'
 elif len({r['hit'] for r in tr})<2:reason='one_class'
 elif len({r['concentration'] for r in tr})<2:reason='constant_concentration'
 if reason:reasons[reason]+=len(te);continue
 for name,extra in [('additive',False),('candidate',True)]:
  X=np.array([features(r)+([r['concentration']] if extra else []) for r in tr]);Xt=np.array([features(r)+([r['concentration']] if extra else []) for r in te])
  m=LogisticRegression(C=.1,solver='lbfgs',max_iter=2000).fit(X,[r['hit'] for r in tr])
  for r,p in zip(te,m.predict_proba(Xt)[:,1]):r[name]=float(p)
 scored.extend(te)
def loss(ps,ys):
 p=np.asarray(ps);y=np.asarray(ys);q=np.clip(p,.001,.999)
 return (p-y)**2,-y*np.log(q)-(1-y)*np.log1p(-q)
out={'hashes':{k:digest(v) for k,v in paths.items()},'counts':dict(counts),'unscored_folds':dict(reasons),'scored':{'sides':len(scored),'games':len({r['event'] for r in scored}),'dates':len({r['game_date'] for r in scored}),'hits':sum(r['hit'] for r in scored)}}
if scored:
 out['concentration']={'min':min(r['concentration'] for r in scored),'max':max(r['concentration'] for r in scored)}
 scores={name:loss([r[name] for r in scored],[r['hit'] for r in scored]) for name in ('p','ask','additive','candidate')}
 out['scores']={name:{'mean_p':float(np.mean([r[name] for r in scored])),'brier':float(b.mean()),'logloss':float(l.mean())} for name,(b,l) in scores.items()}
 events=sorted({r['event'] for r in scored});groups=[np.array([i for i,r in enumerate(scored) if r['event']==e]) for e in events]
 if len(events)>=10:
  samples=np.random.default_rng(204).integers(0,len(events),size=(5000,len(events)))
  out['differences']={}
  for comp in ('additive','ask','raw_minus_ask'):
   out['differences'][comp]={}
   for j,metric in enumerate(('brier','logloss')):
    d=(scores['p'][j]-scores['ask'][j]) if comp=='raw_minus_ask' else (scores['candidate'][j]-scores[comp][j])
    boot=[float(np.mean(d[np.concatenate([groups[i] for i in sample])])) for sample in samples]
    out['differences'][comp][metric]={'mean':float(d.mean()),'ci95':[float(x) for x in np.quantile(boot,[.025,.975])]}
(R/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows))
(R/'results.json').write_text(json.dumps(out,sort_keys=True,indent=2)+'\n')
print(json.dumps(out,indent=2))
