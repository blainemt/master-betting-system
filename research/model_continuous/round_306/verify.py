#!/usr/bin/env python3
import collections, datetime, hashlib, json, math
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
D=Path('research/model_continuous/round_306');result=json.loads((D/'results.json').read_text());rows=[json.loads(x) for x in (D/'rows.jsonl').open()];src=[json.loads(x) for x in Path('research/model_continuous/round_208/rows.jsonl').open()];frame=pd.read_pickle('data/nba_factors/team_games.pkl')[['gid','team','date','travel_miles']];frame['gid']=frame.gid.astype(str)
alias={'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'};frame['team']=frame.team.map(lambda x:alias.get(x,x)); groups={k:g for k,g in frame.groupby(['gid','team'])}
def clock(s):
 try:
  a=str(s).split(':')
  if len(a)==1:v=float(a[0])
  elif len(a)==2 and 0<=float(a[1])<60:v=60*int(a[0])+float(a[1])
  else:return None
  return v if 0<=v<=720 else None
 except (ValueError,TypeError):return None
cache={}
def reconstruct(gid,tm):
 k=(gid,tm)
 if k in cache:return cache[k]
 j=json.loads(Path(f'data/nba_factors/summary_slim/{gid}.json').read_text());ids={str(c['id']):alias.get(c['abbr'],c['abbr']) for c in j['competitors']};home=next(alias.get(c['abbr'],c['abbr']) for c in j['competitors'] if c['homeAway']=='home');target=0 if home==tm else 1
 state=None;run_owner=None;run_points=0;fired=False; out=[];pl=j['plays']
 for i,e in enumerate(pl):
  try:
   period=int(e['p']);seconds=clock(e['c']);score=(int(e['h']),int(e['a']))
   if seconds is None:raise ValueError()
  except (ValueError,KeyError,TypeError):state=None;run_owner=None;run_points=0;fired=False;continue
  if state is None or period!=state[0]:state=(period,seconds,score);run_owner=None;run_points=0;fired=False;continue
  _,prior_seconds,prior_score=state;state=(period,seconds,score);change=(score[0]-prior_score[0],score[1]-prior_score[1])
  if seconds>prior_seconds or min(change)<0 or all(z>0 for z in change):run_owner=None;run_points=0;fired=False;continue
  if change==(0,0):continue
  owner=0 if change[0] else 1
  if owner!=run_owner:run_points=0;fired=False;run_owner=owner
  run_points+=sum(change)
  if owner==target or fired or run_points<6:continue
  fired=True;ok=True;response=0;last=seconds
  for e2 in pl[i+1:]:
   try:
    p2=int(e2['p']);c2=clock(e2['c']);s2=(int(e2['h']),int(e2['a']))
   except (KeyError,ValueError,TypeError):ok=False;break
   if p2!=period:break
   if c2 is None or c2>last or s2[0]<score[0] or s2[1]<score[1] or (s2[0]>score[0] and s2[1]>score[1]):ok=False;break
   if seconds-c2>60 or s2!=score:break
   if 'timeout' in str(e2.get('t','')).lower():
    who=ids.get(str(e2.get('tm')))
    if who is None:ok=False;break
    if who==tm:response=1;break
   last=c2
  if ok:out.append([i,period,seconds,response])
 cache[k]=out;return out
for p,h in result['inputs_sha256'].items():
 dig=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):dig.update(b)
 assert dig.hexdigest()==h,p
lookup={(r['ticker'],r['side']):r for r in src};assert len(lookup)==len(src)==len(rows)==result['source_n']==result['scored_n']
for r in rows:
 original=lookup[(r['ticker'],r['side'])]
 for key in ('game','game_date','team','opponent','p','ask','hit','player_id'):assert original[key]==r[key],(r['ticker'],key)
 ids={str(h[1]):str(h[0]) for h in original['player_history']};hi=[];lo=[]
 for h in r['history']:
  gid=h['gid'];tm=alias.get(r['team'],r['team']);assert ids[gid]==h['day']<r['game_date']; g=groups[(gid,tm)];assert len(g)==1 and str(g.iloc[0].date)[:10]==h['day'];assert math.isclose(float(g.iloc[0].travel_miles),h['travel']);j=json.loads(Path(f'data/nba_factors/summary_slim/{gid}.json').read_text()); assert datetime.datetime.fromisoformat(j['date'].replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()==h['day']
  ev=reconstruct(gid,tm);assert ev==h['opportunities'],(gid,tm);(hi if h['travel']>=500 else lo).extend(ev)
 assert len(hi)==r['high_n']>=5 and len(lo)==r['low_n']>=5 and sum(z[3] for z in hi)==r['high_responses'] and sum(z[3] for z in lo)==r['low_responses'];x=sum(z[3] for z in hi)/len(hi)-sum(z[3] for z in lo)/len(lo);assert abs(x-r['x'])<1e-12
 sign=1 if r['side']=='yes' else -1
 for n,v in [('plus',r['p']+sign*.05*x),('minus',r['p']-sign*.05*x)]:assert abs(r[n]-min(.999,max(.001,v)))<1e-12
assert len({r['game'] for r in rows})==result['games'] and len({r['game_date'] for r in rows})==result['dates'] and sum(r['hit'] for r in rows)==result['hits'] and sum(r['x']!=0 for r in rows)==result['nonzero_x']
loss={};y=np.array([r['hit'] for r in rows]);games=sorted({r['game'] for r in rows})
for k in ('p','ask','plus','minus'):
 p=np.array([r[k] for r in rows]);q=np.clip(p,.001,.999);loss[k]=np.column_stack(((p-y)**2,-y*np.log(q)-(1-y)*np.log1p(-q)))
 for i,n in enumerate(('brier','logloss')):assert abs(loss[k][:,i].mean()-result['metrics'][k][n])<1e-12
rng=np.random.default_rng(306);bygame={g:np.array([i for i,r in enumerate(rows) if r['game']==g]) for g in games};draws=[np.concatenate([bygame[games[i]] for i in rng.integers(len(games),size=len(games))]) for _ in range(5000)]
for name,m in result['paired'].items():
 a,b=name.split('-');d=loss[a]-loss[b];ci=np.quantile([d[ix].mean(axis=0) for ix in draws],[.025,.975],axis=0)
 for i,k in enumerate(('brier','logloss')):assert abs(m[k]-d[:,i].mean())<1e-12 and np.allclose(m[k+'_ci'],ci[:,i],atol=1e-12)
output={'status':'passed','sides':len(rows),'games':len(games),'unique_game_team_feature_reconstructions':len(cache),'source_hashes_checked':len(result['inputs_sha256']),'all_history_dates_and_travel_rechecked':True,'paired_bootstrap_checked':True}
(D/'verification.json').write_text(json.dumps(output,indent=2)+'\n');print(json.dumps(output,indent=2))
