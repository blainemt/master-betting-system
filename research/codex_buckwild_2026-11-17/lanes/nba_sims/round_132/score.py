#!/usr/bin/env python3
import os
for v in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[v]='1'
from pathlib import Path
import json,re,unicodedata,hashlib,datetime,difflib
import numpy as np,pandas as pd
P=Path(__file__).resolve().parent
sel=json.loads((P/'selection.json').read_text()); src=P.parent/'round_50'
teamnames={'LAL':'Lakers','GSW':'Warriors','MIL':'Bucks','IND':'Pacers','CHA':'Hornets','NOP':'Pelicans','UTA':'Jazz','MIA':'Heat','TOR':'Raptors','POR':'Trail Blazers','BOS':'Celtics','HOU':'Rockets','LAC':'Clippers','MEM':'Grizzlies','ORL':'Magic','MIN':'Timberwolves','DET':'Pistons','DEN':'Nuggets','WAS':'Wizards','SAS':'Spurs','SAC':'Kings','PHX':'Suns'}
def norm(s):
 s=unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower()
 s=re.sub(r'\b(jr|sr|ii|iii|iv)\b','',s);return re.sub(r'[^a-z]','',s)
def secs(x):
 m,s=map(int,x.split(':'));return 60*m+s
boxes={}
for f in sorted(P.glob('web_boxes_*.txt')):
 for block in re.split(r'-{40,}',f.read_text()):
  match=re.search(r'Source: open\(\{"ref_id":"([^"]+)',block)
  if match:boxes[match.group(1)]=block
rows=[];audits=[]
for item in sel:
 doc=boxes.get(item['url'],''); info=dict(item);info['pdf_sha256']=None;info['web_extract_sha256']=hashlib.sha256(doc.encode()).hexdigest() if doc else None
 expected=datetime.datetime.strptime(item['date'],'%Y%m%d').strftime('%B %-d, %Y')
 if 'FINAL BOX' not in doc or expected not in doc or not re.search(r'VISITOR:.*'+re.escape(teamnames[item['away']]),doc,re.I) or not re.search(r'HOME:.*'+re.escape(teamnames[item['home']]),doc,re.I):
  info['status']='unavailable or date/matchup mismatch';audits.append(info);continue
 chunks=re.split(r'L\d+@P\d+:\s*(?:VISITOR|HOME):',doc)
 if len(chunks)<3:info['status']='unparseable sides';audits.append(info);continue
 full=pd.read_parquet(src/f"game_logs_{item['season']}.parquet",columns=['game_id','team','home','player_name','minutes']);full=full[full.game_id.astype(str)==item['game_id']]
 teamrows=[]
 for j,side in enumerate(('away','home')):
  chunk=chunks[j+1]; chunk=chunk.split('SCORE BY PERIOD')[0]
  player=[]
  for l in chunk.splitlines():
   m=re.search(r'L\d+@P\d+:\s*\d+\s+(.+?)\s+(?:[FGC]\s+)?(\d{1,2}:\d{2})\s+\d+\s+\d+',l)
   if m and secs(m.group(2))>0: player.append((m.group(1),secs(m.group(2))))
  totalmatch=re.search(r'L\d+@P\d+:\s*(\d{3}:\d{2})\s+\d+',chunk)
  if not totalmatch:break
  total=secs(totalmatch.group(1)); official_sum=sum(s for _,s in player)
  if total<14400 or abs(total-official_sum)>5 or len(player)<5:break
  h=full[full.home.eq(j)]; byname={}
  for z in h.itertuples():byname.setdefault(norm(z.player_name),[]).append(z)
  missing=[];unresolved=[];matched=[]
  for name,s in player:
   k=norm(name);candidates=byname.get(k,[])
   if len(candidates)==1:matched.append(dict(official=name,seconds=s,historical=candidates[0].player_name,raw_minutes=float(candidates[0].minutes)))
   else:
    same=[x.player_name for x in h.itertuples() if difflib.SequenceMatcher(None,k,norm(x.player_name)).ratio()>=.8 or norm(name.split()[-1])==norm(x.player_name.split()[-1])]
    (unresolved if same or len(candidates)>1 else missing).append(dict(official=name,seconds=s,possible_matches=same))
  vals=h.minutes.astype(float).to_numpy(); mm=np.floor(vals)*60+np.rint((vals-np.floor(vals))*100); invalid=int(np.sum(np.rint((vals-np.floor(vals))*100)>=60))
  teamrows.append(dict(game_id=item['game_id'],season=item['season'],side=side,team=item[side],official_total_seconds=total,official_players=len(player),source_rows=len(h),missing=missing,unresolved=unresolved,matched=matched,source_mmss_total_seconds=float(mm.sum()),source_whole_total_seconds=float(np.floor(vals).sum()*60),invalid_mmss=invalid))
 if len(teamrows)!=2 or teamrows[0]['official_total_seconds']!=teamrows[1]['official_total_seconds']:
  info['status']='team clock or parser failure';audits.append(info);continue
 info['status']='scorable';rows.extend(teamrows);audits.append(info)
# Both tests compare validation minus discovery; game-level stratified bootstrap and game label permutation.
games=[]
for game in sorted({r['game_id'] for r in rows}):
 a=[r for r in rows if r['game_id']==game];assert len(a)==2
 games.append(dict(id=game,period=int(a[0]['season'] in ('2024-25','2025-26')),missing=sum(len(x['missing']) for x in a),unresolved=sum(len(x['unresolved']) for x in a),players=sum(x['official_players'] for x in a),clock=sum(x['source_mmss_total_seconds']-x['official_total_seconds'] for x in a)/2))
def stat(g,period,metric):
 a=[x for x,l in zip(g,period) if l==0];b=[x for x,l in zip(g,period) if l==1]
 if not a or not b:return float('nan')
 if metric=='missing':return sum(x['missing'] for x in b)/sum(x['players'] for x in b)-sum(x['missing'] for x in a)/sum(x['players'] for x in a)
 return np.mean([x['clock'] for x in b])-np.mean([x['clock'] for x in a])
labels=np.array([x['period'] for x in games]); rng=np.random.default_rng(13201); boot={m:[] for m in ('missing','clock')}
for _ in range(5000):
 indices=np.r_[rng.choice(np.where(labels==0)[0],sum(labels==0),replace=True),rng.choice(np.where(labels==1)[0],sum(labels==1),replace=True)] if 0<sum(labels)<len(labels) else []
 if len(indices):
  gs=[games[i] for i in indices];ls=labels[indices]
  for m in boot:boot[m].append(stat(gs,ls,m))
rng=np.random.default_rng(13202); perm={m:0 for m in boot}; obs={m:stat(games,labels,m) for m in boot}
for _ in range(10000):
 ls=rng.permutation(labels)
 for m in perm:
  if np.isfinite(obs[m]) and abs(stat(games,ls,m))>=abs(obs[m])-1e-12:perm[m]+=1
out=[]
for m in boot:
 p=(perm[m]+1)/10001 if len(boot[m]) else 1.;out.append(dict(metric=m,difference=obs[m] if np.isfinite(obs[m]) else None,ci=list(map(float,np.quantile(boot[m],[.025,.975]))) if boot[m] else None,p=p))
order=sorted(range(2),key=lambda i:out[i]['p']);bh=1.;by=1.
for rank in (2,1):
 i=order[rank-1];bh=min(bh,out[i]['p']*2/rank);by=min(by,out[i]['p']*3/rank);out[i].update(bh=bh,by=by)
result=dict(note='web cached text, original PDF bytes unavailable; not authenticated as reproducible PDF hash',games=games,tests=out,audits=audits,teams=rows)
(P/'results.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(dict(statuses=[(a['game_id'],a['status']) for a in audits],tests=out,season={s:dict(teams=len(q:=[x for x in rows if x['season']==s]),players=sum(x['official_players'] for x in q),missing=sum(len(x['missing']) for x in q),unresolved=sum(len(x['unresolved']) for x in q),clock_error_mmss=sum(x['source_mmss_total_seconds']-x['official_total_seconds'] for x in q)/len(q) if q else None,clock_error_floor=sum(x['source_whole_total_seconds']-x['official_total_seconds'] for x in q)/len(q) if q else None,invalid_mmss=sum(x['invalid_mmss'] for x in q)) for s in ('2022-23','2023-24','2024-25','2025-26')}),indent=2))
