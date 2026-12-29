#!/usr/bin/env python3
import collections, datetime, hashlib, json, math, re
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
D=Path('research/model_continuous/round_322');out=json.loads((D/'results.json').read_text());rows=[json.loads(x) for x in (D/'rows.jsonl').read_text().splitlines()];src=[json.loads(x) for x in Path('research/model_continuous/round_208/rows.jsonl').read_text().splitlines()];assert len(rows)==len(src)==out['scored']==out['source'];assert len({(r['ticker'],r['side']) for r in rows})==len(rows)
for p,h in out['inputs_sha256'].items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
alias={'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}
def norm(x):return alias.get(x,x)
def sec(s):
 parts=str(s).split(':');return float(parts[0]) if len(parts)==1 else int(parts[0])*60+float(parts[1])
cache={}
def recalc(gid):
 if gid in cache:return cache[gid]
 j=json.loads((Path('data/nba_factors/summary_slim')/(gid+'.json')).read_text());assert j['id']==gid
 teams={str(c['id']):norm(c['abbr']) for c in j['competitors']}; assert len(teams)==2 and len(set(teams.values()))==2
 day=datetime.datetime.fromisoformat(j['date'].replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
 accum={t: {'def_rebounds':0,'subs':0,'off_rebounds':0,'shooters':collections.Counter(),'unknown_shots':0} for t in teams.values()}
 plays=j['plays']; prev={}
 for e in plays:
  per=e['p'];now=sec(e['c']);assert 0<=now<=(720 if per<=4 else 300) and now<=prev.get(per,10000);prev[per]=now
 for i,e in enumerate(plays):
  if 'offensive rebound' not in str(e.get('x','')).lower():continue
  offense=teams.get(str(e.get('tm')))
  if offense is None:continue
  defense=next(t for t in teams.values() if t!=offense);accum[defense]['def_rebounds']+=1;accum[offense]['off_rebounds']+=1;sub=False
  for f in plays[i+1:]:
   if f.get('p')!=e.get('p') or sec(e['c'])-sec(f['c'])>14:break
   typ=str(f.get('t','')).lower();desc=str(f.get('x',''));who=teams.get(str(f.get('tm')))
   if 'substitution' in typ and who==defense:sub=True
   isshot=any(s in typ for s in ['shot','jumper','layup','dunk','hook','tip shot']) and 'free throw' not in typ and (' makes ' in desc.lower() or ' misses ' in desc.lower())
   if isshot:
    match=re.match(r'^\s*(.+?)\s+(?:makes|misses)\s+',desc,re.I)
    if who==offense and match:accum[offense]['shooters'][' '.join(match.group(1).casefold().split())]+=1
    else:accum[offense]['unknown_shots']+=1
    break
   if any(s in typ for s in ['turnover','foul','rebound','end period','end of']):break
  accum[defense]['subs']+=int(sub)
 cache[gid]=(day,accum);return cache[gid]
for r,s in zip(rows,src):
 for key in ('ticker','side','game','game_date','team','opponent','player_id','p','ask','hit'):assert r[key]==s[key],(key,r['ticker'])
 for history,key,tm in [('player_history','player_history',r['team']),('opponent_history','opponent_history',r['opponent'])]:
  assert len(r[history])>=5 and len(r[history])==len(s[key]);seen=set()
  for h,orig in zip(r[history],s[key]):
   assert h['date']==orig[0] and h['game_id']==str(orig[1]) and h['date']<r['game_date'] and h['game_id'] not in seen;seen.add(h['game_id'])
   day,stats=recalc(h['game_id']);assert day==h['date'] and stats[norm(tm)]==h['value'],(h['game_id'],tm)
 a=r['player_history'];b=r['opponent_history'];assert r['xnum']==sum(h['value']['subs'] for h in a) and r['xden']==sum(h['value']['def_rebounds'] for h in a)
 shots=collections.Counter()
 for h in b:shots.update(h['value']['shooters'])
 assert shots==r['shooters'] and sum(shots.values())==r['shot_n'] and r['off_rebounds']==sum(h['value']['off_rebounds'] for h in b) and r['unknown_shots']==sum(h['value']['unknown_shots'] for h in b)
 assert r['xden']>=20 and r['off_rebounds']>=20 and r['shot_n']>=20
 x=r['xnum']/r['xden'];z=sum((v/r['shot_n'])**2 for v in shots.values());assert abs(x-r['x'])<1e-14 and abs(z-r['z'])<1e-14
 sign=1 if r['side']=='yes' else -1;base=math.log(r['p']/(1-r['p']))+sign*(.2*x+.2*z)
 for key,inc in [('control',0),('plus',sign*.4*x*z),('minus',-sign*.4*x*z)]:assert abs(r[key]-1/(1+math.exp(-(base+inc))))<1e-14
assert len(cache)==len(out['inputs_sha256'])-2
assert len({r['game'] for r in rows})==out['games'] and len({r['game_date'] for r in rows})==out['dates'] and sum(r['hit'] for r in rows)==out['hits'] and sum(r['x']*r['z']>0 for r in rows)==out['nonzero_interaction']
for k in out['ranges']:assert [min(r[k] for r in rows),max(r[k] for r in rows)]==out['ranges'][k]
y=np.array([r['hit'] for r in rows]);loss={}
for k in ['p','ask','control','plus','minus']:
 p=np.array([r[k] for r in rows]);q=np.clip(p,.001,.999);loss[k]=np.stack([(p-y)**2,-y*np.log(q)-(1-y)*np.log1p(-q)],axis=1)
 for name,v in [('mean',p.mean()),('brier',loss[k][:,0].mean()),('logloss',loss[k][:,1].mean())]:assert abs(out['metrics'][k][name]-v)<1e-14
games=sorted({r['game'] for r in rows});groups=[np.where(np.array([r['game'] for r in rows])==g)[0] for g in games];rng=np.random.default_rng(322);draws=[np.concatenate([groups[i] for i in rng.integers(0,len(games),len(games))]) for _ in range(5000)]
for pair,val in out['paired'].items():
 a,b=pair.split('-');d=loss[a]-loss[b];ci=np.quantile([d[i].mean(axis=0) for i in draws],[.025,.975],axis=0)
 for j,k in enumerate(['brier','logloss']):assert abs(d[:,j].mean()-val[k])<1e-14 and np.allclose(ci[:,j],val[k+'_ci'],atol=1e-14,rtol=0)
result={'verified_sides':len(rows),'distinct_historical_games_reconstructed':len(cache),'source_hashes_checked':len(out['inputs_sha256']),'history_references_checked':sum(len(r['player_history'])+len(r['opponent_history']) for r in rows),'bootstrap_draws':len(draws),'result':'pass'}
(D/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
