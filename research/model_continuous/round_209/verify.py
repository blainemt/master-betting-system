#!/usr/bin/env python3
import collections, hashlib, json, math
from pathlib import Path
import numpy as np
import pandas as pd
D=Path('research/model_continuous/round_209');SRC=Path('research/model_continuous/round_208/rows.jsonl');S=Path('data/nba_factors/summary_slim');P=Path('data/nba_factors/player_features.pkl')
out=json.loads((D/'results.json').read_text());rows=[json.loads(x) for x in (D/'rows.jsonl').read_text().splitlines()];src=[json.loads(x) for x in SRC.read_text().splitlines()];ref={(r['ticker'],r['side']):r for r in src};assert len(ref)==len(src)
for path,digest in out['input_sha256'].items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest
panel=pd.read_pickle(P)[['gid','pid','team']];panel=panel.astype(str);panel['team']=panel.team.replace({'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'});cache={}
def game(gid):
 if gid in cache:return cache[gid]
 j=json.loads((S/(gid+'.json')).read_text());teams={str(x['id']):x['abbr'] for x in j['competitors']};teams={k:{'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}.get(v,v) for k,v in teams.items()}
 p=panel[panel.gid==gid];roster={(r.pid,r.team) for r in p.itertuples()};shots=collections.defaultdict(list);blocks=collections.Counter()
 for ev in j['plays']:
  typ=(ev.get('t') or '').lower();desc=(ev.get('x') or '').lower();participants=ev.get('ath') or [];tm=teams.get(str(ev.get('tm')))
  if not participants or (str(participants[0]),tm) not in roster or not any(x in typ for x in ('shot','jumper','layup','dunk','hook')) or 'free throw' in desc:continue
  blocked=' blocks ' in desc
  if blocked:
   others=set(teams.values())-{tm}
   if len(participants)<2 or len(others)!=1 or (str(participants[1]),next(iter(others))) not in roster:continue
   blocks[next(iter(others))]+=1
  elif not (' makes ' in desc or ' misses ' in desc):continue
  shots[str(participants[0])].append((any(w in typ+' '+desc for w in ('three point','three-point','3pt')),blocked))
 cache[gid]=(shots,blocks);return cache[gid]
for r in rows:
 q=ref[(r['ticker'],r['side'])]
 for k in ('ticker','side','game','game_date','team','opponent','player_id','p','ask','hit'):assert r[k]==q[k]
 assert r['player_history']==[h[1] for h in q['player_history']] and r['opponent_history']==[h[1] for h in q['opponent_history']]
 assert all(h[0]<r['game_date'] for k in ('player_history','opponent_history') for h in q[k]);a=t=pa=pt=0
 for gid in r['player_history']:
  seq=game(gid)[0].get(r['player_id'],[])
  a+=len(seq);t+=sum(v[0] for v in seq);subs=[seq[i+1][0] for i in range(len(seq)-1) if seq[i][1]];pa+=len(subs);pt+=sum(subs)
 b=sum(game(gid)[1][r['opponent']] for gid in r['opponent_history']);assert (a,t,pa,pt,b)==tuple(r[k] for k in ('attempts','threes','post_attempts','post_threes','opponent_blocks'))
 x=(pt/pa-t/a)*b/len(r['opponent_history']);assert math.isclose(r['x'],x,abs_tol=1e-12)
 for name,sign in [('plus',1),('minus',-1)]:
  expected=max(.001,min(.999,r['p']+sign*(1 if r['side']=='yes' else -1)*.02*x));assert math.isclose(r[name],expected,abs_tol=1e-12)
assert len(rows)==out['counts']['included']==len(src) and len({r['game'] for r in rows})==out['games'] and len({r['game_date'] for r in rows})==out['dates'] and sum(r['hit'] for r in rows)==out['hits']
def losses(r,k):
 p=r[k];y=r['hit'];q=max(.001,min(.999,p));return (p-y)**2,-y*math.log(q)-(1-y)*math.log1p(-q)
for k in ('p','ask','plus','minus'):
 for i,m in enumerate(('brier','logloss')):assert math.isclose(sum(losses(r,k)[i] for r in rows)/len(rows),out['metrics'][k][m],abs_tol=1e-12)
games=sorted({r['game'] for r in rows});rng=np.random.default_rng(209);ix=rng.integers(0,len(games),size=(5000,len(games)));ns=np.array([sum(r['game']==g for r in rows) for g in games])
for a,b in [('p','ask'),('plus','p'),('minus','p'),('plus','ask'),('minus','ask')]:
 for i,m in enumerate(('brier','logloss')):
  ds=[losses(r,a)[i]-losses(r,b)[i] for r in rows];s=np.array([sum(d for d,r in zip(ds,rows) if r['game']==g) for g in games]);point=sum(ds)/len(ds);ci=np.percentile(s[ix].sum(axis=1)/ns[ix].sum(axis=1),[2.5,97.5]);o=out['paired'][f'{a}-{b}-{m}'];assert math.isclose(point,o['mean'],abs_tol=1e-12) and np.allclose(ci,o['ci95'],atol=1e-12,rtol=0)
raw_block_events=sum(sum(1 for e in json.loads((S/(gid+'.json')).read_text())['plays'] if (e.get('t') or '').lower()=='block shot') for gid in cache)
assert raw_block_events==0 and out['archive'].get('original_adjacencies',0)==0
res={'original_block_event_records':raw_block_events,'verified_rows':len(rows),'verified_games':len(games),'reconstructed_archive_games':len(cache),'source_hashes_checked':len(out['input_sha256']),'outcome_and_price_origin':'round 208; not independently authenticated','limit':'does not independently check round 208 game/team/player matching or historical receipt times'}
(D/'verification.json').write_text(json.dumps(res,indent=2)+'\n');print(json.dumps(res,indent=2))
