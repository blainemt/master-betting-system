import collections,datetime,hashlib,json,math
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
D=Path('research/model_continuous/round_307');R=json.loads((D/'results.json').read_text()); rows=[json.loads(x) for x in (D/'rows.jsonl').read_text().splitlines()]; source={(x['ticker'],x['side']):x for x in map(json.loads,Path('research/model_continuous/round_208/rows.jsonl').read_text().splitlines())}
def tm(x):return {'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}.get(x,x)
def sec(t):
 try:
  v=str(t).split(':')
  if len(v)==2 and 0<=float(v[1])<60:z=int(v[0])*60+float(v[1])
  elif len(v)==1:z=float(v[0])
  else:return None
  return z if 0<=z<=720 else None
 except (TypeError,ValueError):return None
def isshot(e):
 typ=str(e.get('t','')).lower();txt=str(e.get('x','')).lower()
 return 'free throw' not in typ and any(x in typ for x in ('shot','jumper','layup','dunk','hook','tip')) and any(x in txt for x in (' makes ',' misses '))
for p,h in R['inputs_sha256'].items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h
cache={};diffdates=collections.Counter()
for r in rows:
 orig=source[r['ticker'],r['side']]
 for k in ('ticker','side','game','game_date','team','opponent','player_id','p','ask','hit'):assert r[k]==orig[k]
 for col in ('team_history','opp_history'):
  label='player_history' if col=='team_history' else 'opponent_history';original={(str(a),str(b)) for a,b,*_ in orig[label]}
  assert len(r[col])>=5 and len({z[1] for z in r[col]})==len(r[col])
  for day,gid in r[col]:
   assert (day,gid) in original and day<r['game_date']
   if gid not in cache:
    j=json.loads((Path('data/nba_factors/summary_slim')/(gid+'.json')).read_text());cmap={str(c['id']):tm(c['abbr']) for c in j['competitors']};assert len(cmap)==2 and len(set(cmap.values()))==2
    gday=datetime.datetime.fromisoformat(j['date'].replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat();cache[gid]=(j,cmap,gday)
   j,cmap,gday=cache[gid];diffdates[(day,gday)]+=int(day!=gday)
# Recount per team from the original events, independently of analysis.py.
def calc(gid,team_name,role):
 j,cmap,_=cache[gid];our=next(k for k,v in cmap.items() if v==tm(team_name));n=cnt=0;plays=j['plays']
 for i,e in enumerate(plays):
  if not isshot(e) or ' makes ' not in str(e.get('x','')).lower():continue
  s=str(e.get('tm')); start=sec(e.get('c')); period=e.get('p')
  if s not in cmap or start is None or not isinstance(period,int):continue
  scorer=(s==our)
  if scorer != (role=='force'):continue
  conceded=next(k for k in cmap if k!=s); prev=start;counted=False;valid=True
  for f in plays[i+1:]:
   if f.get('p')!=period:break
   t=sec(f.get('c'))
   if t is None or t>prev:valid=False;break
   prev=t
   if start-t>12:break
   typ=str(f.get('t','')).lower()
   if 'turnover' in typ:
    ft=str(f.get('tm'))
    if ft not in cmap:valid=False
    else:counted=(ft==conceded)
    break
   if isshot(f) or any(k in typ for k in ('foul','rebound','end period','end of')):break
  if valid:n+=1;cnt+=counted
 return n,cnt
counts={}
for r in rows:
 vals=[]
 for hist,team_name,role in [('team_history',r['team'],'commit'),('opp_history',r['opponent'],'force')]:
  n=c=0
  for _,gid in r[hist]:
   key=(gid,team_name,role)
   if key not in counts:counts[key]=calc(*key)
   a,b=counts[key];n+=a;c+=b
  vals.extend((n,c))
 assert tuple(vals)==(r['conceded'],r['committed'],r['scored'],r['forced'])
 x=vals[1]/vals[0]*vals[3]/vals[2];assert abs(x-r['x'])<1e-12
 sign=1 if r['side']=='yes' else -1
 for col,v in [('plus',r['p']+sign*.05*x),('minus',r['p']-sign*.05*x)]:assert abs(r[col]-min(.999,max(.001,v)))<1e-12
assert len(rows)==R['scored'] and sum(r['hit'] for r in rows)==R['hits'];labels=sorted({r['game'] for r in rows});assert len(labels)==R['games'];assert len({r['game_date'] for r in rows})==R['dates']
loss={}
for k in ('p','ask','plus','minus'):
 loss[k]=[]
 for r in rows:
  p=r[k];y=r['hit'];q=min(.999,max(.001,p));loss[k].append(((p-y)**2,-y*math.log(q)-(1-y)*math.log1p(-q)))
 for j,key in enumerate(('brier','logloss')):assert abs(sum(x[j] for x in loss[k])/len(rows)-R['metrics'][k][key])<1e-12
loss={k:np.array(v) for k,v in loss.items()};rng=np.random.default_rng(307);idx={g:np.array([i for i,r in enumerate(rows) if r['game']==g]) for g in labels};draws=[np.concatenate([idx[labels[z]] for z in rng.integers(0,len(labels),len(labels))]) for _ in range(5000)] if len(labels)>=10 else []
for pair,ref in R['paired'].items():
 a,b=pair.split('-');delta=loss[a]-loss[b];ci=np.quantile([np.mean(delta[z],axis=0) for z in draws],[.025,.975],axis=0) if draws else None
 for j,k in enumerate(('brier','logloss')):
  assert abs(np.mean(delta[:,j])-ref[k])<1e-12
  if ci is not None:assert np.allclose(ci[:,j],ref[k+'_ci'],rtol=0,atol=1e-12)
out={'source_unique_rows':len(source),'checked_rows':len(rows),'history_files':len(cache),'history_team_role_counts':len(counts),'hashes_checked':len(R['inputs_sha256']),'pacific_date_mismatches':sum(diffdates.values()),'games':len(labels),'dates':len({r['game_date'] for r in rows}),'hits':sum(r['hit'] for r in rows),'all_features_scores_and_bootstrap_verified':True};(D/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
