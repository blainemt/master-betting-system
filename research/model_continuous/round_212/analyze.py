import collections, hashlib, json, math
from pathlib import Path
import numpy as np
import pandas as pd
R=Path('research/model_continuous/round_212'); S=Path('data/nba_factors/summary_slim'); P=Path('data/nba_factors/player_features.pkl'); IN=Path('research/model_continuous/round_208/rows.jsonl')
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def sec(s):
 try:
  a=str(s).split(':'); return float(a[0])*60+float(a[1]) if len(a)==2 else float(a[0])
 except (TypeError,ValueError):return None
def team(s):return {'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}.get(s,s)
source=[json.loads(x) for x in IN.read_text().splitlines()]; gids={str(h[1]) for r in source for k in ('player_history','opponent_history') for h in r[k]}
panel=pd.read_pickle(P)[['gid','pid','team']];panel['gid']=panel.gid.astype(str);panel=panel[panel.gid.isin(gids)];roster=collections.defaultdict(set)
for a in panel.itertuples():roster[str(a.gid)].add((str(a.pid),team(a.team)))
counts=collections.Counter(); cache={}; used=[]
for gid in sorted(gids):
 path=S/(gid+'.json'); j=json.loads(path.read_text());used.append(path); comp=j.get('competitors',[])
 try:
  mapping={str(c['id']):team(c['abbr']) for c in comp};home=next(team(c['abbr']) for c in comp if c['homeAway']=='home');away=next(team(c['abbr']) for c in comp if c['homeAway']=='away'); plays=j['plays'];assert len(mapping)==2
  last=[0,0];scores=[];prevperiod=0;prevsec=None
  for e in plays:
   period=e['p'];clock=sec(e['c']);v=[int(e['h']),int(e['a'])];d=[v[0]-last[0],v[1]-last[1]]
   assert clock is not None and isinstance(period,int) and (period>prevperiod or (period==prevperiod and (prevsec is None or clock<=prevsec))) and min(d)>=0 and not all(d) and max(d)<=4
   scores.append((home if d[0] else away if d[1] else None,max(d)));last=v;prevperiod=period;prevsec=clock
 except (KeyError,ValueError,TypeError,AssertionError,StopIteration):counts['invalid_game']+=1;continue
 seen=set();bench=set()
 for e in plays:
  ats=[str(i) for i in (e.get('ath') or [])];t=mapping.get(str(e.get('tm')))
  if e.get('p')==1 and e.get('t')=='Substitution' and ats and ats[0] not in seen and (ats[0],t) in roster[gid]:bench.add((ats[0],t))
  seen.update(ats)
 attempts=collections.Counter();makes=collections.Counter()
 for e in plays:
  typ=(e.get('t') or '').lower();txt=(e.get('x') or '').lower();ats=e.get('ath') or [];t=mapping.get(str(e.get('tm')))
  if not ats or (str(ats[0]),t) not in bench or 'free throw' in txt or not any(x in typ for x in ('shot','jumper','layup','dunk','hook')):continue
  made=' makes ' in txt;miss=' misses ' in txt
  if made==miss:continue
  attempts[t]+=1;makes[t]+=int(made)
 runs=collections.Counter(); responses=collections.Counter();runteam=None;runpoints=0;triggered=False;period=None
 for i,(e,(scorer,points)) in enumerate(zip(plays,scores)):
  if e['p']!=period:period=e['p'];runteam=None;runpoints=0;triggered=False
  if not scorer:continue
  if scorer!=runteam:runteam=scorer;runpoints=points;triggered=False
  else:runpoints+=points
  if runpoints<6 or triggered:continue
  triggered=True;conceder=away if scorer==home else home;runs[conceder]+=1;start=sec(e['c'])
  for ee,(nextscorer,_) in zip(plays[i+1:],scores[i+1:]):
   if ee['p']!=period or start-sec(ee['c'])>60 or nextscorer:break
   if ee.get('t')=='Substitution' and mapping.get(str(ee.get('tm')))==conceder:responses[conceder]+=1;break
 cache[gid]={'runs':dict(runs),'responses':dict(responses),'attempts':dict(attempts),'makes':dict(makes)};counts['usable_games']+=1
out=[]
for r in source:
 ah=[str(h[1]) for h in r['player_history'] if str(h[1]) in cache];bh=[str(h[1]) for h in r['opponent_history'] if str(h[1]) in cache]
 if len(ah)<5 or len(bh)<5:counts['insufficient_games']+=1;continue
 n=sum(cache[g]['runs'].get(r['team'],0) for g in ah);u=sum(cache[g]['responses'].get(r['team'],0) for g in ah);a=sum(cache[g]['attempts'].get(r['opponent'],0) for g in bh);m=sum(cache[g]['makes'].get(r['opponent'],0) for g in bh)
 if n<5:counts['insufficient_runs']+=1;continue
 if a<10:counts['insufficient_attempts']+=1;continue
 x=(u/n-.5)*(m/a-.5);sign=1 if r['side']=='yes' else -1;p=r['p'];q={k:r[k] for k in ('ticker','side','game','game_date','team','opponent','p','ask','hit')};q.update(team_history=ah,opponent_history=bh,runs=n,responses=u,attempts=a,makes=m,response_rate=u/n,fg_rate=m/a,x=x,plus=float(np.clip(p+sign*.1*x,.001,.999)),minus=float(np.clip(p-sign*.1*x,.001,.999)));out.append(q)
counts['source_sides']=len(source);counts['included']=len(out)
def scores(rows):
 y=np.array([r['hit'] for r in rows]);res={}
 for k in ('p','ask','plus','minus'):
  p=np.array([r[k] for r in rows]);q=np.clip(p,.001,.999);res[k]={'mean':float(p.mean()),'brier':float(np.mean((p-y)**2)),'logloss':float(np.mean(-y*np.log(q)-(1-y)*np.log1p(-q)))}
 return res
assert out
sc=scores(out); ids=sorted(set(r['game'] for r in out));by={g:[r for r in out if r['game']==g] for g in ids};diff={}
if len(ids)>=10:
 rng=np.random.default_rng(212);boot=collections.defaultdict(list)
 for _ in range(5000):
  s=scores([r for g in rng.choice(ids,size=len(ids),replace=True) for r in by[g]])
  for c,ref in [('p','ask'),('plus','p'),('minus','p'),('plus','ask'),('minus','ask')]:
   for m in ('brier','logloss'):boot[f'{c}-{ref}-{m}'].append(s[c][m]-s[ref][m])
 diff={k:{'estimate':sc[k.split('-')[0]][k.split('-')[2]]-sc[k.split('-')[1]][k.split('-')[2]],'ci95':list(map(float,np.percentile(v,[2.5,97.5])))} for k,v in boot.items()}
summary={'counts':dict(counts),'games':len(ids),'dates':len({r['game_date'] for r in out}),'hits':sum(r['hit'] for r in out),'sides':dict(collections.Counter(r['side'] for r in out)),'ranges':{k:[min(r[k] for r in out),max(r[k] for r in out)] for k in ('runs','responses','attempts','makes','response_rate','fg_rate','x')},'max_adjustment':max(abs(r['plus']-r['p']) for r in out),'scores':sc,'differences':diff,'hashes':{str(p):sha(p) for p in [IN,P,R/'PREREG.md',*used]}}
(R/'game_features.json').write_text(json.dumps(cache,sort_keys=True,indent=2)+'\n');(R/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in out));(R/'results.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n');print(json.dumps({k:v for k,v in summary.items() if k!='hashes'},indent=2))
