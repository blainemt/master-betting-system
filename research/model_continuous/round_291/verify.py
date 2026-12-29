import collections,datetime,hashlib,json,math
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
D=Path('research/model_continuous/round_291'); R=json.loads((D/'results.json').read_text()); rows=[json.loads(x) for x in (D/'rows.jsonl').read_text().splitlines()];source={(x['ticker'],x['side']):x for x in map(json.loads,Path('research/model_continuous/round_208/rows.jsonl').read_text().splitlines())}
def tm(x):return {'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}.get(x,x)
def sec(t):
 p=str(t).split(':');return float(p[-1])+60*int(p[0]) if len(p)==2 else float(p[0])
for p,h in R['inputs_sha256'].items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h
cache={};diffdates=collections.Counter()
for r in rows:
 orig=source[r['ticker'],r['side']]
 for k in ('ticker','side','game','game_date','team','opponent','player_id','p','ask','hit'):assert r[k]==orig[k]
 for col in ('team_history','opp_history'):
  label='player_history' if col=='team_history' else 'opponent_history'; original={(str(a),str(b)) for a,b,*_ in orig[label]}
  assert len(r[col])>=5 and len({z[1] for z in r[col]})==len(r[col])
  for day,gid in r[col]:
   assert (day,gid) in original and day<r['game_date']
   if gid not in cache:
    path=Path('data/nba_factors/summary_slim')/(gid+'.json');j=json.loads(path.read_text()); cmap={str(c['id']):tm(c['abbr']) for c in j['competitors']}; assert len(cmap)==2 and len(set(cmap.values()))==2
    gday=datetime.datetime.fromisoformat(j['date'].replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat();cache[gid]=(j,cmap,gday)
   j,cmap,gday=cache[gid];diffdates[(day,gday)]+=int(day!=gday)
assert sum(diffdates.values())==0
# Independent reconstruction scans rebound sequences afresh and stops at the first terminal event.
def calc(gid,team_name,which):
 j,cmap,_=cache[gid]; ids={v:k for k,v in cmap.items()}; counts=collections.Counter();plays=j['plays'];our_id=ids[tm(team_name)]
 for i,e in enumerate(plays):
  if str(e.get('t','')).lower()!='offensive rebound':continue
  own=str(e.get('tm'))==our_id
  if own!=(which=='off'):continue
  rebound_clock=sec(e['c']);changed=False;made=False
  for z in plays[i+1:]:
   if z.get('p')!=e.get('p'):break
   c=sec(z['c']);assert c<=rebound_clock
   if rebound_clock-c>14:break
   typ=str(z.get('t','')).lower();text=str(z.get('x','')).lower();zt=str(z.get('tm'))
   if 'substitution' in typ and zt==our_id:changed=True
   shot=any(x in typ for x in ('shot','jumper','layup','dunk','hook')) and 'free throw' not in text and any(x in text for x in (' makes ',' misses ',' blocks '))
   if shot:
    made=own and zt==our_id and ' makes ' in text;break
   if any(x in typ for x in ('turnover','foul','rebound','end period','end of')):break
  counts['n']+=1;counts['response']+=changed;counts['made']+=made
 return counts
for r in rows:
 d=collections.Counter();o=collections.Counter()
 for _,gid in r['team_history']:d.update(calc(gid,r['team'],'def'))
 for _,gid in r['opp_history']:o.update(calc(gid,r['opponent'],'off'))
 assert (d['n'],d['response'],o['n'],o['made'])==(r['def_opportunities'],r['substitutions'],r['opp_rebounds'],r['opp_makes'])
 x=d['response']/d['n']*o['made']/o['n'];assert abs(x-r['x'])<1e-12
 sign=1 if r['side']=='yes' else -1
 for col,v in [('plus',r['p']+sign*.05*x),('minus',r['p']-sign*.05*x)]:assert abs(r[col]-min(.999,max(.001,v)))<1e-12
assert len(rows)==R['scored']==84 and sum(r['hit'] for r in rows)==R['hits']
labels=sorted({r['game'] for r in rows}); assert len(labels)==R['games']; assert len({r['game_date'] for r in rows})==R['dates']
loss={}
for k in ('p','ask','plus','minus'):
 loss[k]=[]
 for r in rows:
  p=r[k];y=r['hit'];q=min(.999,max(.001,p));loss[k].append(((p-y)**2,-y*math.log(q)-(1-y)*math.log1p(-q)))
 for j,key in enumerate(('brier','logloss')):assert abs(sum(x[j] for x in loss[k])/len(rows)-R['metrics'][k][key])<1e-12
loss={k:np.array(v) for k,v in loss.items()};rng=np.random.default_rng(291);idx={g:np.array([i for i,r in enumerate(rows) if r['game']==g]) for g in labels};draws=[np.concatenate([idx[labels[z]] for z in rng.integers(0,len(labels),len(labels))]) for _ in range(5000)]
for pair,ref in R['paired'].items():
 a,b=pair.split('-');delta=loss[a]-loss[b];ci=np.quantile([np.mean(delta[z],axis=0) for z in draws],[.025,.975],axis=0)
 for j,k in enumerate(('brier','logloss')):
  assert abs(np.mean(delta[:,j])-ref[k])<1e-12;assert np.allclose(ci[:,j],ref[k+'_ci'],rtol=0,atol=1e-12)
out={'source_rows':len(source),'checked_rows':len(rows),'history_files':len(cache),'hashes_checked':len(R['inputs_sha256']),'calendar_date_mismatches':sum(diffdates.values()),'games':len(labels),'dates':len({r['game_date'] for r in rows}),'hits':sum(r['hit'] for r in rows),'all_features_scores_and_bootstrap_verified':True};(D/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
