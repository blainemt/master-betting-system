#!/usr/bin/env python3
import collections,csv,gzip,json,math
from pathlib import Path
p=Path(__file__).resolve().parent
src=p.parent/'round_4/nhl_2021_2025_slice.csv.gz'
with gzip.open(src,'rt',newline='') as f: rows=list(csv.DictReader(f))
bygame=collections.defaultdict(list)
for r in rows:
 if int(r['season']) not in range(2021,2026): raise ValueError('season outside authorized slice')
 try:
  if int(r['neutral_site_verified'])!=0 or not all(r[k] for k in ('gid','team','arena','venue','game_date')): continue
  a=float(r['sog']);b=float(r['missed'])
  if a<0 or b<0 or a+b<=0:continue
 except ValueError:continue
 r['y']=a;r['n']=a+b;bygame[r['gid']].append(r)
away=[]
for g in bygame.values():
 if len(g)!=2 or sorted(q['side'] for q in g)!=['away','home']:continue
 if any(len({q[k] for q in g})!=1 for k in ('arena','venue','season','game_date')) or len({q['team'] for q in g})!=2:continue
 away.extend(q for q in g if q['side']=='away')
res=[]
for season in (2024,2025):
 tr=[q for q in away if int(q['season'])==season-1];ev=[q for q in away if int(q['season'])==season]
 L=sum(q['y'] for q in tr)/sum(q['n'] for q in tr)
 teams=collections.defaultdict(list);arenas=collections.defaultdict(list)
 for q in tr:teams[q['team']].append(q);arenas[q['arena']].append(q)
 allgame=[]
 for q in ev:
  team=teams[q['team']];arena=arenas[q['arena']]
  if len(team)<10:continue
  fit=[]
  for j in arena:
   other=[z for z in teams[j['team']] if z['arena']!=j['arena']]
   if len(other)<10:continue
   t=(sum(z['y'] for z in other)+100*L)/(sum(z['n'] for z in other)+100)
   fit.append((j,j['y']-j['n']*t))
  if len(fit)<20:continue
  counts=collections.Counter(z['venue'] for z in arena);modal=sorted(counts,key=lambda z:(-counts[z],z))[0]
  if q['venue']!=modal:continue
  base=(sum(z['y'] for z in team)+100*L)/(sum(z['n'] for z in team)+100)
  shift=sum(v for _,v in fit)/(sum(z['n'] for z,_ in fit)+500)
  allgame.append((q,base,shift))
 for sign,label in ((1,'persistence'),(-1,'reversal')):
  n=sum(q['n'] for q,_,_ in allgame)
  def logloss(y,n,v):return -y*math.log(v)-(n-y)*math.log1p(-v)
  base_ll=sum(logloss(q['y'],q['n'],b) for q,b,s in allgame)/n
  adj_ll=sum(logloss(q['y'],q['n'],max(.005,min(.995,b+sign*s))) for q,b,s in allgame)/n
  res.append(dict(season=season,direction=label,games=len(allgame),attempts=int(n),baseline_ll=base_ll,adjusted_ll=adj_ll))
actual=json.loads((p/'results.json').read_text())['results']
for a,b in zip(res,actual):
 assert a['season']==b['season'] and a['direction']==b['direction'] and a['games']==b['games'] and a['attempts']==b['attempts']
 assert abs(a['baseline_ll']-b['baseline_ll'])<1e-10 and abs(a['adjusted_ll']-b['adjusted_ll'])<1e-10
(p/'verification.json').write_text(json.dumps({'verified':'independent standard-library reconstruction of game selection and point estimates; intervals and source provenance not independently verified','results':res},indent=2)+'\n')
print('verified all four counts and point estimates')
