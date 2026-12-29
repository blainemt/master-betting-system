#!/usr/bin/env python3
import collections,datetime,hashlib,json,math
from pathlib import Path
D=Path('research/model_continuous/round_311'); S=Path('data/nba_factors/summary_slim')
res=json.loads((D/'results.json').read_text()); saved=[json.loads(s) for s in (D/'rows.jsonl').read_text().splitlines()];source=[json.loads(s) for s in Path('research/model_continuous/round_208/rows.jsonl').read_text().splitlines()]
for file,expected in res['inputs_sha256'].items(): assert hashlib.sha256(Path(file).read_bytes()).hexdigest()==expected
aliases={'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}
def normalize(s):return aliases.get(s,s)
def seconds(s):
 try:
  z=str(s).split(':')
  if len(z)==1:v=float(z[0])
  elif len(z)==2 and 0<=float(z[1])<60:v=60*float(z[0])+float(z[1])
  else:return None
  return v if 0<=v<=720 else None
 except (ValueError,TypeError):return None
cache={}
def windows(gid):
 if gid in cache:return cache[gid]
 try:
  d=json.loads((S/(gid+'.json')).read_text());mapping={str(x['id']):normalize(x['abbr']) for x in d['competitors']};day=datetime.datetime.fromisoformat(d['date'].replace('Z','+00:00')).date();plays=d['plays']
  assert d['id']==gid and len(mapping)==2 and len(set(mapping.values()))==2
 except (FileNotFoundError,KeyError,ValueError,AssertionError,TypeError):cache[gid]=None;return None
 result={};selected=set()
 for idx,event in enumerate(plays):
  period=event.get('p');c=seconds(event.get('c'));t=mapping.get(str(event.get('tm')))
  if event.get('t')!='Ejection' or not isinstance(period,int) or period not in (1,2,3,4) or c is None or c<120 or not t:continue
  key=(period,c,t)
  if key in selected:continue
  selected.add(key); segment=[];prev=c;valid=True
  for subsequent in plays[idx+1:]:
   if subsequent.get('p')!=period:break
   sec=seconds(subsequent.get('c'))
   if sec is None or sec>prev:valid=False;break
   prev=sec
   if c-sec>120:break
   typ=str(subsequent.get('t','')).lower();desc=str(subsequent.get('x','')).lower()
   is_shot='free throw' not in typ and any(w in typ for w in ('shot','jumper','layup','dunk','hook','tip')) and any(w in desc for w in (' makes ',' misses '))
   is_sub='substitution' in typ
   if (is_shot or is_sub) and str(subsequent.get('tm')) not in mapping:valid=False;break
   if is_sub or is_shot:segment.append((is_sub,is_shot,mapping.get(str(subsequent.get('tm')))))
  if valid:result[key]=(sum(is_sub and tm==t for is_sub,is_shot,tm in segment),sum(is_shot for is_sub,is_shot,tm in segment))
 cache[gid]=(day,set(mapping.values()),result);return cache[gid]
ind=[];ex=collections.Counter()
for r in source:
 if r['game_date']>='2026-11-29':ex['date']+=1;continue
 if not (isinstance(r['p'],(int,float)) and 0<r['p']<1 and isinstance(r['ask'],(int,float)) and 0<r['ask']<1 and r['hit'] in (0,1)):ex['invalid_side']+=1;continue
 sets=[]
 for hkey,tm,own in [('player_history',r['team'],True),('opponent_history',r['opponent'],False)]:
  found=[];visited=set();tm=normalize(tm)
  for day,gid,*_ in r[hkey]:
   gid=str(gid);day=str(day)
   if day>=r['game_date'] or gid in visited:continue
   visited.add(gid);v=windows(gid)
   if v is None or tm not in v[1] or abs((v[0]-datetime.date.fromisoformat(day)).days)>1:continue
   found.extend((gid,k,*vals) for k,vals in v[2].items() if (k[2]==tm)==own)
  sets.append(found)
 own,opp=sets
 if not own:ex['no_own_ejection_window']+=1;continue
 if not opp:ex['no_opponent_ejection_window']+=1;continue
 ind.append((r,own,opp))
assert dict(ex)==res['excluded'] and len(ind)==len(saved)==res['scored']
for (r,own,opp),row in zip(ind,saved):
 for k in ('ticker','side','game','game_date','team','opponent','player_id','p','ask','hit'):assert r[k]==row[k]
 assert [(w['gid'],(w['period'],w['clock'],w['ejected_team']),w['subs'],w['shots']) for w in row['own']]==own
 assert [(w['gid'],(w['period'],w['clock'],w['ejected_team']),w['subs'],w['shots']) for w in row['opp']]==opp
 a=sum(w[-2] for w in own)/(10*len(own));b=sum(w[-1] for w in opp)/(10*len(opp));assert abs(a-row['a'])<1e-12 and abs(b-row['b'])<1e-12 and abs(a*b-row['x'])<1e-12
 for key,dx in [('plus',a*b),('minus',-a*b),('plus_main',a),('minus_main',-a)]:
  odds=r['p']/(1-r['p'])*math.exp(.05*dx);assert abs(row[key]-odds/(1+odds))<1e-12
assert len({r['game'] for r in saved})==res['games'] and len({r['game_date'] for r in saved})==res['dates'] and sum(r['hit'] for r in saved)==res['hits']
for key,metrics in res['metrics'].items():
 if not saved:continue
 brier=sum((r[key]-r['hit'])**2 for r in saved)/len(saved)
 ll=sum(-r['hit']*math.log(max(.001,min(.999,r[key])))-(1-r['hit'])*math.log1p(-max(.001,min(.999,r[key]))) for r in saved)/len(saved)
 assert abs(metrics['brier']-brier)<1e-12 and abs(metrics['logloss']-ll)<1e-12
for key,vals in res['paired'].items():
 a,b=key.split('-');assert abs(vals['brier']-(res['metrics'][a]['brier']-res['metrics'][b]['brier']))<1e-12;assert abs(vals['logloss']-(res['metrics'][a]['logloss']-res['metrics'][b]['logloss']))<1e-12
out={'source':len(source),'reconstructed_rows':len(ind),'excluded':dict(ex),'hashes_checked':len(res['inputs_sha256']),'selected_windows_checked':sum(len(o)+len(p) for _,o,p in ind),'scores_checked':len(res['metrics']),'paired_checked':len(res['paired']),'status':'pass'}
(D/'verification.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');print(json.dumps(out,indent=2))
