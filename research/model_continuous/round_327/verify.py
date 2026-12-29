#!/usr/bin/env python3
import collections,datetime,hashlib,json,math
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
D=Path('research/model_continuous/round_327');src=[json.loads(s) for s in Path('research/model_continuous/round_321/rows.jsonl').open()];rows=[json.loads(s) for s in (D/'rows.jsonl').open()];res=json.loads((D/'results.json').read_text());assert len(src)==len(rows)==res['scored']
for p,h in res['inputs_sha256'].items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h
aliases={'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}
def clock(v):
 a=str(v).split(':');return float(a[0]) if len(a)==1 else 60*int(a[0])+float(a[1])
def team(a):return aliases.get(a,a)
def is_shot(e):
 kind=str(e.get('t','')).lower();description=str(e.get('x','')).lower()
 return 'free throw' not in kind and any(v in kind for v in ['shot','jumper','layup','dunk','hook','tip shot']) and any(v in description for v in [' makes ',' misses '])
cache={}
def calc(gid,target,expected):
 key=(gid,target)
 if key in cache:return cache[key]
 j=json.loads((Path('data/nba_factors/summary_slim')/(gid+'.json')).read_text());assert str(j['id'])==gid
 actual=datetime.datetime.fromisoformat(j['date'].replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat();assert actual==expected
 tids={str(c['id']):team(c['abbr']) for c in j['competitors']};assert len(tids)==2 and target in tids.values() and len(set(tids.values()))==2
 events=collections.defaultdict(list)
 for e in j['plays']:
  t=clock(e['c']);period=e['p'];assert isinstance(period,int) and period>0 and 0<=t<=(720 if period<=4 else 300);events[period].append((t,e))
 for ev in events.values():assert all(a[0]>=b[0] for a,b in zip(ev,ev[1:]))
 reb=den=num=0
 for ev in events.values():
  for i,(t,e) in enumerate(ev):
   if 'defensive rebound' not in str(e.get('x','')).lower() or tids.get(str(e.get('tm')))!=target:continue
   reb+=1
   ends=[(u,f) for u,f in ev[i+1:] if is_shot(f) or any(k in str(f.get('t','')).lower() for k in ('turnover','rebound','foul','timeout'))]
   if not ends:continue
   u,f=ends[0];kind=str(f.get('t','')).lower()
   if (is_shot(f) or 'turnover' in kind) and tids.get(str(f.get('tm')))==target:
    den+=1;num+=int(9<=t-u<=24)
 cache[key]=(reb,den,num);return cache[key]
for a,b in zip(src,rows):
 for k in ('ticker','side','game','game_date','team','opponent','player_id','p','ask','hit','z','znum','zden'):assert a[k]==b[k]
 assert len(b['history'])>=5 and len({x['game_id'] for x in b['history']})==len(b['history'])
 for h in b['history']:
  assert h['date']<b['game_date'];reb,den,num=calc(h['game_id'],team(b['team']),h['date']);assert (reb,den,num)==(h['rebounds'],h['eligible'],h['delayed'])
 assert b['xden']==sum(h['eligible'] for h in b['history'])>=20 and b['xnum']==sum(h['delayed'] for h in b['history'])
 assert abs(b['x']-b['xnum']/b['xden'])<1e-12 and abs(b['z']-b['znum']/b['zden'])<1e-12
 sign=1 if b['side']=='yes' else -1;v=math.log(b['p']/(1-b['p']))+sign*.2*(b['x']+b['z'])
 for k,w in [('control',0),('plus',1),('minus',-1)]:assert abs(b[k]-1/(1+math.exp(-v-w*sign*.4*b['x']*b['z'])))<1e-12
assert len({r['game'] for r in rows})==res['games'] and len({r['game_date'] for r in rows})==res['dates'] and sum(r['hit'] for r in rows)==res['hits']
loss={}
for k in ['p','ask','control','plus','minus']:
 arr=[]
 for r in rows:
  p=r[k];y=r['hit'];q=max(.001,min(.999,p));arr.append(((p-y)**2,-y*math.log(q)-(1-y)*math.log(1-q)))
 loss[k]=np.array(arr)
 assert np.allclose(loss[k].mean(axis=0),[res['metrics'][k]['brier'],res['metrics'][k]['logloss']],rtol=0,atol=1e-12)
 assert abs(sum(r[k] for r in rows)/len(rows)-res['metrics'][k]['mean'])<1e-12
games=sorted(set(r['game'] for r in rows));ix={g:np.array([i for i,r in enumerate(rows) if r['game']==g]) for g in games};rng=np.random.default_rng(327);draws=[np.concatenate([ix[games[i]] for i in rng.integers(0,len(games),len(games))]) for _ in range(5000)]
for a,b in [('p','ask'),('plus','control'),('minus','control')]:
 d=loss[a]-loss[b];v=res['paired'][a+'-'+b];ci=np.quantile([d[i].mean(axis=0) for i in draws],[.025,.975],axis=0)
 assert np.allclose(d.mean(axis=0),[v['brier'],v['logloss']],atol=1e-12,rtol=0) and np.allclose(ci[:,0],v['brier_ci'],atol=1e-12,rtol=0) and np.allclose(ci[:,1],v['logloss_ci'],atol=1e-12,rtol=0)
summary={'verified_rows':len(rows),'unique_game_team_histories':len(cache),'hashes':len(res['inputs_sha256']),'scoring_and_intervals':'pass','limits':'opponent z upstream extraction, price timing, outcomes, and feed custody not independently authenticated'}
(D/'verification.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))
