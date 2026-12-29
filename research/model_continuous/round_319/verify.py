#!/usr/bin/env python3
"""Independently rebuild player exposure by scanning forward from each substitution block."""
import collections,datetime,hashlib,json,math
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
D=Path('research/model_continuous/round_319'); ROOT=Path('data/nba_factors/summary_slim')
res=json.loads((D/'results.json').read_text());rows=[json.loads(x) for x in (D/'rows.jsonl').open()]
src={(r['ticker'],r['side']):r for r in map(json.loads,Path('research/model_continuous/round_208/rows.jsonl').open())}
old={(r['ticker'],r['side']):r for r in map(json.loads,Path('research/model_continuous/round_318/rows.jsonl').open())}
def alias(v):return {'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}.get(v,v)
def sec(v):
 parts=str(v).split(':');return float(parts[0]) if len(parts)==1 else 60*int(parts[0])+float(parts[1])
def shot(e):
 typ=str(e.get('t','')).lower();msg=str(e.get('x','')).lower();return any(k in typ for k in ('shot','jumper','layup','dunk','hook','tip shot')) and 'free throw' not in typ and (' makes ' in msg or ' misses ' in msg)
cache={}
def rebuild(gid,team,pid):
 key=gid,team,pid
 if key in cache:return cache[key]
 obj=json.loads((ROOT/(gid+'.json')).read_text()); tm={str(x['id']):alias(x['abbr']) for x in obj['competitors']};by=collections.defaultdict(list)
 for e in obj['plays']:by[e['p']].append(e)
 total=collections.Counter();minute=0
 for period,ev in by.items():
  actions=[];bad=False
  for i,e in enumerate(ev):
   a=list(map(str,e.get('ath') or []))
   if pid not in a:continue
   if str(e.get('t','')).lower()=='substitution':
    if len(a)!=2 or a[0]==a[1] or ' enters the game for ' not in str(e.get('x','')).lower() or tm.get(str(e.get('tm')))!=team:bad=True;break
    actions.append((i,'in' if a[0]==pid else 'out'))
   else:actions.append((i,'event'))
  if bad or not actions:continue
  state=actions[0][1]!='in';onstart=720 if period<=4 else 300;states=[];minutes=0;changes=dict(actions)
  for i,e in enumerate(ev):
   now=sec(e['c'])
   if state:minutes+=(onstart-now)/60
   onstart=now; action=changes.get(i)
   if action=='in':
    if state:bad=True;break
    state=True
   if action=='out':
    if not state:bad=True;break
    state=False
   if action=='event' and not state:bad=True;break
   states.append(state)
  if bad:continue
  if state:minutes+=onstart/60
  minute+=minutes;total['valid_periods']+=1
  for i,e in enumerate(ev):
   typ=str(e.get('t','')).lower();name=tm.get(str(e.get('tm')))
   if typ!='substitution' or name!=team:continue
   # Only the last substitution of the same-team block creates an opportunity.
   if i+1<len(ev) and str(ev[i+1].get('t','')).lower()=='substitution' and sec(ev[i+1]['c'])==sec(e['c']) and tm.get(str(ev[i+1].get('tm')))==team:continue
   if not states[i]:continue
   total['opportunities']+=1
   for f in ev[i+1:]:
    ft=str(f.get('t','')).lower()
    if sec(e['c'])-sec(f['c'])>12 or ft=='substitution' or 'end period' in ft or 'end of' in ft:break
    if shot(f):
     total['shots']+=int(tm.get(str(f.get('tm'))) != team);break
 cache[key]={'minutes':minute,'shots':total['shots'],'opportunities':total['opportunities'],'valid_periods':total['valid_periods']};return cache[key]
for path,h in res['inputs_sha256'].items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
for r in rows:
 key=r['ticker'],r['side'];s=src[key]
 for k in ['game','game_date','team','opponent','player_id','p','ask','hit']:assert r[k]==s[k],(key,k)
 a=old[key];assert [(h['date'],h['game_id']) for h in r['opponent_history']]==[(h['date'],h['game_id']) for h in a['opponent_history']]
 assert (r['znum'],r['zden'])==(a['znum'],a['zden'])
 for h in r['player_history']:
  assert h['date']<r['game_date'];q=rebuild(h['game_id'],alias(r['team']),str(r['player_id']))
  for k in ('shots','opportunities','valid_periods'):assert q[k]==h['value'][k],(key,h['game_id'],k,q,h['value'])
  assert abs(q['minutes']-h['value']['minutes'])<1e-8
 assert sum(h['value']['shots'] for h in r['player_history'])==r['xnum']
 assert sum(h['value']['opportunities'] for h in r['player_history'])==r['xden']
 assert abs(r['x']-r['xnum']/r['xden'])<1e-14 and abs(r['z']-r['znum']/r['zden'])<1e-14
 sign=1 if r['side']=='yes' else -1;base=math.log(r['p']/(1-r['p']))+sign*(.2*r['x']+.2*r['z'])
 for k,b in [('control',0),('plus',sign*.4*r['x']*r['z']),('minus',-sign*.4*r['x']*r['z'])]:assert abs(r[k]-1/(1+math.exp(-base-b)))<1e-14
assert len(rows)==res['source']==res['scored']==84 and len({r['game'] for r in rows})==res['games'] and sum(r['hit'] for r in rows)==res['hits']
y=np.array([r['hit'] for r in rows]);loss={}
for k in ['p','ask','control','plus','minus']:
 p=np.array([r[k] for r in rows]);q=np.clip(p,.001,.999);loss[k]=np.column_stack(((p-y)**2,-y*np.log(q)-(1-y)*np.log1p(-q)))
 assert abs(p.mean()-res['metrics'][k]['mean'])<1e-13
 for n,col in [('brier',0),('logloss',1)]:assert abs(loss[k][:,col].mean()-res['metrics'][k][n])<1e-13
games=sorted({r['game'] for r in rows});ix={g:np.array([i for i,r in enumerate(rows) if r['game']==g]) for g in games};rng=np.random.default_rng(319);boot=[np.concatenate([ix[games[i]] for i in rng.integers(len(games),size=len(games))]) for _ in range(5000)]
for name,v in res['paired'].items():
 a,b=name.split('-');d=loss[a]-loss[b];ci=np.quantile([d[i].mean(axis=0) for i in boot],[.025,.975],axis=0)
 for field,col in [('brier',0),('logloss',1)]:assert abs(v[field]-d[:,col].mean())<1e-13 and np.allclose(v[field+'_ci'],ci[:,col],rtol=0,atol=1e-13)
out={'verified_rows':len(rows),'independent_player_games':len(cache),'input_hashes':len(res['inputs_sha256']),'opponent_method':'compared per-history and aggregate with round 318 separately implemented algorithm','checked':['source joins','all inferred player states and event counts','fixed probabilities','all metrics and bootstrap intervals'],'limitations':'No independent authentication of archived feed, original quote times, model custody, settlement or fills.'};(D/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
