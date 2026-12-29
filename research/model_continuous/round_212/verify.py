import collections, hashlib, json, math
from pathlib import Path
import numpy as np
import pandas as pd
R=Path('research/model_continuous/round_212');S=Path('data/nba_factors/summary_slim');P=Path('data/nba_factors/player_features.pkl')
results=json.loads((R/'results.json').read_text());saved=json.loads((R/'game_features.json').read_text());rows=[json.loads(s) for s in (R/'rows.jsonl').read_text().splitlines()];original={r['ticker']+'|'+r['side']:r for r in map(json.loads,Path('research/model_continuous/round_208/rows.jsonl').read_text().splitlines())}
for p,h in results['hashes'].items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
fix={'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}
panel=pd.read_pickle(P)[['gid','pid','team']];panel['gid']=panel.gid.astype(str);panel=panel[panel.gid.isin(saved)];roster=collections.defaultdict(set)
for z in panel.itertuples():roster[z.gid].add((str(z.pid),fix.get(z.team,z.team)))
def clock(v):
 t=str(v).split(':');return float(t[0])*60+float(t[1]) if len(t)==2 else float(t[0])
for gid,expected in saved.items():
 j=json.loads((S/(gid+'.json')).read_text());teams={str(c['id']):fix.get(c['abbr'],c['abbr']) for c in j['competitors']};home=next(teams[str(c['id'])] for c in j['competitors'] if c['homeAway']=='home');away=next(teams[str(c['id'])] for c in j['competitors'] if c['homeAway']=='away');events=j['plays'];first={};r=collections.Counter();u=collections.Counter();a=collections.Counter();m=collections.Counter()
 for i,e in enumerate(events):
  for pid in e.get('ath') or []:first.setdefault(str(pid),i)
 bench=set()
 for pid,i in first.items():
  e=events[i];t=teams.get(str(e.get('tm')));ath=e.get('ath') or []
  if e.get('p')==1 and e.get('t')=='Substitution' and ath and str(ath[0])==pid and (pid,t) in roster[gid]:bench.add((pid,t))
 for e in events:
  t=teams.get(str(e.get('tm')));ath=e.get('ath') or [];typ=(e.get('t') or '').lower();txt=(e.get('x') or '').lower()
  if not ath or (str(ath[0]),t) not in bench or 'free throw' in txt or not any(w in typ for w in ('shot','jumper','layup','dunk','hook')):continue
  if (' makes ' in txt) != (' misses ' in txt):a[t]+=1;m[t]+=int(' makes ' in txt)
 # Build scoring-only blocks. A block ends on period or scorer change.
 blocks=[];old=(0,0)
 for i,e in enumerate(events):
  new=(int(e['h']),int(e['a']));d=(new[0]-old[0],new[1]-old[1]);old=new
  if not any(d):continue
  who=home if d[0] else away;pts=max(d);per=e['p']
  if not blocks or blocks[-1]['period']!=per or blocks[-1]['who']!=who:blocks.append({'period':per,'who':who,'items':[]})
  blocks[-1]['items'].append((i,pts))
 for block in blocks:
  total=0;trigger=None
  for i,pts in block['items']:
   total+=pts
   if total>=6:trigger=i;break
  if trigger is None:continue
  conceder=away if block['who']==home else home;r[conceder]+=1;t0=clock(events[trigger]['c'])
  for k in range(trigger+1,len(events)):
   e=events[k]
   if e['p']!=block['period'] or t0-clock(e['c'])>60 or int(e['h'])!=int(events[trigger]['h']) or int(e['a'])!=int(events[trigger]['a']):break
   if e.get('t')=='Substitution' and teams.get(str(e.get('tm')))==conceder:u[conceder]+=1;break
 assert {'runs':dict(r),'responses':dict(u),'attempts':dict(a),'makes':dict(m)}==expected,gid
for row in rows:
 src=original[row['ticker']+'|'+row['side']]
 for k in ('p','ask','hit','game','team','opponent','side','game_date'):assert row[k]==src[k]
 for name in ('runs','responses'):
  assert row[name]==sum(saved[g][name].get(row['team'],0) for g in row['team_history'])
 for name in ('attempts','makes'):
  assert row[name]==sum(saved[g][name].get(row['opponent'],0) for g in row['opponent_history'])
 x=(row['responses']/row['runs']-.5)*(row['makes']/row['attempts']-.5);sgn=1 if row['side']=='yes' else -1
 assert abs(row['x']-x)<1e-14 and abs(row['plus']-max(.001,min(.999,row['p']+sgn*.1*x)))<1e-14 and abs(row['minus']-max(.001,min(.999,row['p']-sgn*.1*x)))<1e-14
assert len(rows)==results['counts']['included'] and len(set(x['game'] for x in rows))==results['games'] and len(set(x['game_date'] for x in rows))==results['dates'] and sum(x['hit'] for x in rows)==results['hits']
def score(sub,k,metric):
 if metric=='brier':return sum((r[k]-r['hit'])**2 for r in sub)/len(sub)
 return sum(-r['hit']*math.log(max(.001,min(.999,r[k])))-(1-r['hit'])*math.log1p(-max(.001,min(.999,r[k]))) for r in sub)/len(sub)
for k in ('p','ask','plus','minus'):
 for met in ('brier','logloss'):assert abs(score(rows,k,met)-results['scores'][k][met])<1e-12
ids=sorted({r['game'] for r in rows});by={g:[r for r in rows if r['game']==g] for g in ids};rng=np.random.default_rng(212);boot=collections.defaultdict(list)
for _ in range(5000):
 sub=[r for g in rng.choice(ids,size=len(ids),replace=True) for r in by[g]]
 for key in results['differences']:
  c,ref,met=key.split('-');boot[key].append(score(sub,c,met)-score(sub,ref,met))
for key,vals in boot.items():
 assert np.allclose(np.percentile(vals,[2.5,97.5]),results['differences'][key]['ci95'],atol=1e-12)
(R/'verification.json').write_text(json.dumps({'verified_games':len(saved),'verified_rows':len(rows),'verified_input_hashes':len(results['hashes']),'bootstrap_draws':5000,'status':'pass','limits':'Does not authenticate original asks, player mapping, outcomes, historical receipt times, roster continuity, lineup changes or clock semantics.'},indent=2)+'\n');print((R/'verification.json').read_text())
