#!/usr/bin/env python3
import collections, hashlib, json, math
from pathlib import Path
import numpy as np
D=Path('research/model_continuous/round_317'); R=json.loads((D/'results.json').read_text()); rows=[json.loads(s) for s in (D/'rows.jsonl').read_text().splitlines()]; source=[json.loads(s) for s in (D.parent/'round_208/rows.jsonl').read_text().splitlines()]; root=Path('data/nba_factors/summary_slim')
for p,h in R['inputs_sha256'].items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h
lookup={(r['ticker'],r['side']):r for r in source}; assert len(rows)==len(source)==len(lookup)==R['source']==R['scored'];assert not R['exclusions']; files={}
def load(gid):
 if gid not in files:files[gid]=json.loads((root/(gid+'.json')).read_text())
 return files[gid]
def sec(s):
 a=str(s).split(':'); return float(a[0]) if len(a)==1 else 60*int(a[0])+float(a[1])
def norm(s):return {'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}.get(s,s)
def quick(p,a,team_id):
 t=str(a.get('t','')).lower();x=str(a.get('x','')).lower()
 return str(p.get('t','')).lower()=='defensive rebound' and str(p.get('tm'))==team_id and str(a.get('tm'))==team_id and 0<=sec(p['c'])-sec(a['c'])<=8 and any(w in t for w in ('shot','jumper','layup','dunk','hook','tip shot')) and 'free throw' not in t and (' makes ' in x or ' misses ' in x)
def teams(j,team):
 d={norm(c['abbr']):str(c['id']) for c in j['competitors']};assert len(d)==2 and team in d;return d

def opponent_total(gid,team):
 j=load(gid);d=teams(j,team); per=collections.defaultdict(list)
 for e in j['plays']:per[e['p']].append(e)
 return sum(sum(quick(a,b,d[team]) for a,b in zip(ev,ev[1:])) for ev in per.values())
def player_total(gid,team,pid):
 j=load(gid);d=teams(j,team); opponent=next(x for x in d if x!=team);per=collections.defaultdict(list)
 for e in j['plays']:per[e['p']].append(e)
 minutes=0.;shots=0;good=0
 for period,ev in per.items():
  relevant=[];bad=False
  for i,e in enumerate(ev):
   ids=list(map(str,e.get('ath') or []))
   if pid not in ids:continue
   if e.get('t','').lower()=='substitution':
    if len(ids)!=2 or ids[0]==ids[1] or ' enters the game for ' not in e.get('x','').lower() or str(e.get('tm'))!=d[team]:bad=True;break
    act='in' if ids[0]==pid else 'out'
   else:act='event'
   relevant.append((i,act))
  if bad or not relevant:continue
  initial=relevant[0][1]!='in'; state=initial
  for _,act in relevant:
   if act=='in':
    if state:bad=True;break
    state=True
   elif act=='out':
    if not state:bad=True;break
    state=False
   elif not state:bad=True;break
  if bad:continue
  transitions={i:a for i,a in relevant if a!='event'}; state=initial;start=720 if period<=4 else 300; t=float(start); duration=0.;count=0
  for i,e in enumerate(ev):
   now=sec(e['c']);assert 0<=now<=t
   if state:duration+=t-now
   t=now
   if i in transitions:state=transitions[i]=='in'
   if state and i and quick(ev[i-1],e,d[opponent]):count+=1
  if state:duration+=t
  minutes+=duration/60; shots+=count;good+=1
 return minutes,shots,good
for r in rows:
 s=lookup[(r['ticker'],r['side'])]
 for k in ('ticker','side','game','game_date','team','opponent','player_id','p','ask','hit'): assert s[k]==r[k]
 for field in ('player_history','opponent_history'):
  assert len(r[field])>=5
  original={(str(h[0]),str(h[1])) for h in s[field]};assert len({(a['date'],a['game_id']) for a in r[field]})==len(r[field])
  for a in r[field]:assert (a['date'],a['game_id']) in original and a['date']<r['game_date']
 for a in r['player_history']:
  mins,n,periods=player_total(a['game_id'],norm(r['team']),str(r['player_id']));v=a['value'];assert abs(mins-v['minutes'])<1e-8 and n==v['shots'] and periods==v['periods'] and mins>=5
 for a in r['opponent_history']:assert opponent_total(a['game_id'],norm(r['opponent']))==a['value']
 mins=sum(a['value']['minutes'] for a in r['player_history']);n=sum(a['value']['shots'] for a in r['player_history']);o=sum(a['value'] for a in r['opponent_history']);x=n/mins;z=o/len(r['opponent_history']);assert abs(x-r['x'])<1e-12 and abs(z-r['z'])<1e-12
 sign=1 if r['side']=='yes' else -1; p=r['p'];base=math.log(p/(1-p))+sign*(.05*x+.005*z)
 for k,term in [('control',0),('plus',sign*.05*x*z),('minus',-sign*.05*x*z)]:assert abs(r[k]-1/(1+math.exp(-base-term)))<1e-12
assert len({r['game'] for r in rows})==R['games'];assert len({r['game_date'] for r in rows})==R['dates'];assert sum(r['hit'] for r in rows)==R['hits']
loss={}
for k in ('p','ask','control','plus','minus'):
 vals=np.array([r[k] for r in rows]); y=np.array([r['hit'] for r in rows]); q=np.clip(vals,.001,.999); loss[k]=np.array([(vals-y)**2, -y*np.log(q)-(1-y)*np.log(1-q)]).T
 assert abs(vals.mean()-R['metrics'][k]['mean'])<1e-12 and abs(loss[k][:,0].mean()-R['metrics'][k]['brier'])<1e-12 and abs(loss[k][:,1].mean()-R['metrics'][k]['logloss'])<1e-12
games=sorted({r['game'] for r in rows}); index={g:np.array([i for i,r in enumerate(rows) if r['game']==g]) for g in games};rng=np.random.default_rng(317); draws=[np.concatenate([index[games[i]] for i in rng.integers(0,len(games),len(games))]) for _ in range(5000)]
for label,out in R['paired'].items():
 a,b=label.split('-');d=loss[a]-loss[b];c=np.quantile([d[i].mean(axis=0) for i in draws],[.025,.975],axis=0); assert np.allclose(d.mean(axis=0),[out['brier'],out['logloss']],atol=1e-12) and np.allclose(c[:,0],out['brier_ci'],atol=1e-12) and np.allclose(c[:,1],out['logloss_ci'],atol=1e-12)
result={'status':'passed','rows':len(rows),'independently_read_game_files':len(files),'hashes_checked':len(R['inputs_sha256']),'game_clusters':len(games),'bootstrap_draws':5000,'limits':'Reconstructed periods and event semantics follow preregistration; source identity, pregame custody, fills and historical play-by-play completeness remain unverified.'}
(D/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
