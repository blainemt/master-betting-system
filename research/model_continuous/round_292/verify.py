import collections,datetime,hashlib,json,math
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
D=Path('research/model_continuous/round_292'); R=json.loads((D/'results.json').read_text()); rows=[json.loads(x) for x in (D/'rows.jsonl').read_text().splitlines()];source={(x['ticker'],x['side']):x for x in map(json.loads,Path('research/model_continuous/round_208/rows.jsonl').read_text().splitlines())}
def tm(x):return {'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}.get(x,x)
def sec(t):
 try:
  p=str(t).split(':')
  if len(p)==1:
   n=float(p[0]); return n if 0<=n<60 else None
  if len(p)!=2:return None
  n=float(p[1])+60*int(p[0]);return n if 0<=n<=720 and 0<=float(p[1])<60 else None
 except (TypeError,ValueError):return None
for p,h in R['inputs_sha256'].items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h
cache={}
for r in rows:
 orig=source[r['ticker'],r['side']]
 for k in ('ticker','side','game','game_date','team','opponent','player_id','p','ask','hit'):assert r[k]==orig[k]
 for col in ('team_history','opp_history'):
  label='player_history' if col=='team_history' else 'opponent_history'; original={(str(a),str(b)) for a,b,*_ in orig[label]}
  assert len(r[col])>=5 and len({z[1] for z in r[col]})==len(r[col])
  for day,gid in r[col]:
   assert (day,gid) in original and day<r['game_date']
   if gid not in cache:
    j=json.loads((Path('data/nba_factors/summary_slim')/(gid+'.json')).read_text());cmap={str(c['id']):tm(c['abbr']) for c in j['competitors']};assert len(cmap)==2 and len(set(cmap.values()))==2
    gday=datetime.datetime.fromisoformat(j['date'].replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat();cache[gid]=(j,cmap,gday)
   assert cache[gid][2]==day
# Scan each game's timeout sequences independently for the relevant team and side.
def calc(gid,team_name,which):
 j,cmap,_=cache[gid];our_id={v:k for k,v in cmap.items()}[tm(team_name)];ret=collections.Counter();plays=j['plays']
 for i,e in enumerate(plays):
  if e.get('p')!=4 or 'timeout' not in str(e.get('t','')).lower():continue
  c0=sec(e.get('c'));oid=str(e.get('tm'))
  if c0 is None or c0>120 or oid not in cmap:continue
  own=oid==our_id
  if own!=(which=='off'):continue
  defense=next(k for k in cmap if k!=oid);foul=made=False;valid=True
  for f in plays[i+1:]:
   if f.get('p')!=4:break
   c=sec(f.get('c'))
   if c is None or c>c0:valid=False;break
   if c0-c>24:break
   typ=str(f.get('t','')).lower();txt=str(f.get('x','')).lower();tid=str(f.get('tm'))
   if any(s in typ for s in ('timeout','turnover','end period','end of')):break
   if 'foul' in typ:
    if tid not in cmap:valid=False;break
    if tid==defense:foul=True
   shot=any(s in typ for s in ('shot','jumper','layup','dunk','hook')) and 'free throw' not in txt and any(s in txt for s in (' makes ',' misses ',' blocks '))
   if shot:
    if tid not in cmap:valid=False;break
    made=tid==oid and ' makes ' in txt;break
  if valid:ret['n']+=1;ret['foul']+=foul;ret['made']+=made
 return ret
for r in rows:
 d=collections.Counter();o=collections.Counter()
 for _,gid in r['team_history']:d.update(calc(gid,r['team'],'def'))
 for _,gid in r['opp_history']:o.update(calc(gid,r['opponent'],'off'))
 assert (d['n'],d['foul'],o['n'],o['made'])==(r['def_timeouts'],r['fouls'],r['opp_timeouts'],r['opp_makes'])
 x=d['foul']/d['n']*o['made']/o['n'];assert abs(x-r['x'])<1e-12
 sign=1 if r['side']=='yes' else -1
 for col,v in [('plus',r['p']+sign*.05*x),('minus',r['p']-sign*.05*x)]:assert abs(r[col]-min(.999,max(.001,v)))<1e-12
assert len(source)==R['source']==len(rows)+sum(R['excluded'].values());assert len(rows)==R['scored'] and sum(r['hit'] for r in rows)==R['hits'];assert sum(r['x']>0 for r in rows)==R['nonzero']
labels=sorted({r['game'] for r in rows});assert len(labels)==R['games'] and len({r['game_date'] for r in rows})==R['dates']
loss={}
for k in ('p','ask','plus','minus'):
 loss[k]=[]
 for r in rows:
  p=r[k];y=r['hit'];q=min(.999,max(.001,p));loss[k].append(((p-y)**2,-y*math.log(q)-(1-y)*math.log1p(-q)))
 for j,key in enumerate(('brier','logloss')):assert abs(sum(x[j] for x in loss[k])/len(rows)-R['metrics'][k][key])<1e-12
loss={k:np.array(v) for k,v in loss.items()};rng=np.random.default_rng(292);idx={g:np.array([i for i,r in enumerate(rows) if r['game']==g]) for g in labels};draws=[np.concatenate([idx[labels[z]] for z in rng.integers(0,len(labels),len(labels))]) for _ in range(5000)]
for pair,ref in R['paired'].items():
 a,b=pair.split('-');delta=loss[a]-loss[b];ci=np.quantile([np.mean(delta[z],axis=0) for z in draws],[.025,.975],axis=0)
 for j,k in enumerate(('brier','logloss')):assert abs(np.mean(delta[:,j])-ref[k])<1e-12 and np.allclose(ci[:,j],ref[k+'_ci'],rtol=0,atol=1e-12)
out={'source_rows':len(source),'checked_rows':len(rows),'history_files':len(cache),'hashes_checked':len(R['inputs_sha256']),'games':len(labels),'dates':len({r['game_date'] for r in rows}),'hits':sum(r['hit'] for r in rows),'all_features_scores_and_bootstrap_verified':True};(D/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
