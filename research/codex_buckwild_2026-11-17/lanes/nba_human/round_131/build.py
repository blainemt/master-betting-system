#!/usr/bin/env python3
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1';os.environ['MKL_NUM_THREADS']='1'
from pathlib import Path
from collections import defaultdict,Counter
import hashlib,json,subprocess
import numpy as np,pandas as pd
P=Path(__file__).resolve().parent;ROOT=P.parents[4];src=P.parents[1]/'nba_sims/round_50';r=P/'PREREG.md'
commit=subprocess.check_output(['git','log','-1','--format=%H','--',str(r.relative_to(ROOT))],cwd=ROOT,text=True).strip()
assert subprocess.check_output(['git','show',f'{commit}:{r.relative_to(ROOT)}'],cwd=ROOT)==r.read_bytes()
seasons=['2022-23','2023-24','2024-25','2025-26'];manifest={x['season']:x['sha256'] for x in json.loads((src/'sources.json').read_text())}
pbp=ROOT/'research/quirky_edges/data/nba_games_pbp.parquet';p=pd.read_parquet(pbp,columns=['season','game_id','date','home','away'],filters=[('season','in',[2022,2023,2024,2025])]);p['home']=p['home'].replace({'SAN':'SAS'});p['away']=p['away'].replace({'SAN':'SAS'});p['gid']=p.game_id.map(lambda x:str(int(x)).zfill(10));p=p[p.gid.str.fullmatch(r'002\d{7}')].copy();p['date']=pd.to_datetime(p.date,format='%Y%m%d',errors='coerce').dt.normalize()
rows=[];audit={}
for yr,season in enumerate(seasons,2022):
 path=src/f'game_logs_{season}.parquet'; h=hashlib.sha256(path.read_bytes()).hexdigest();assert h==manifest[season]
 d=pd.read_parquet(path,columns=['game_id','game_date','season','player_id','team','opponent','home','pts','minutes']);d['team']=d['team'].replace({'SAN':'SAS'});d['opponent']=d['opponent'].replace({'SAN':'SAS'});d.game_id=d.game_id.astype('string');d.player_id=d.player_id.astype('string');d['date']=pd.to_datetime(d.game_date,errors='coerce').dt.normalize()
 raw=pd.to_numeric(d.minutes,errors='coerce');whole=np.floor(raw);sec=np.rint((raw-whole)*100);d['elapsed']=whole+sec/60
 bad=(d.duplicated(['game_id','player_id'],keep=False)|d.duplicated(['date','player_id'],keep=False)|d[['game_id','player_id','team','opponent','home','pts','date','minutes']].isna().any(axis=1)|~d.season.eq(season)|~d.game_id.str.fullmatch(r'002\d{7}',na=False)|~d.date.between(f'{yr}-10-01',f'{yr+1}-06-30')|~d.home.isin([0,1,False,True])|(raw<=0)|(sec<0)|(sec>=60)|(d.elapsed>63)|(d.pts<0));badids=set(d.loc[bad,'game_id'].dropna())
 boxes={};c=Counter();c['raw_rows']=len(d)
 for gid,g in d.groupby('game_id',sort=False):
  if not isinstance(gid,str) or not pd.Series([gid]).str.fullmatch(r'002\d{7}').iloc[0]:continue
  ok=gid not in badids and g.date.nunique()==1 and g.team.nunique()==2;sides=[]
  for team,q in g.groupby('team'):
   tm=float(q.elapsed.sum());pts=int(q.pts.sum());
   if len(q)<5 or q.home.nunique()!=1 or q.opponent.nunique()!=1 or not 225<=tm<=270 or not 30<=pts<=200:ok=False
   sides.append(dict(team=team,opp=q.opponent.iloc[0],home=bool(q.home.iloc[0]),pts=pts,concentration=float(q.elapsed.nlargest(5).sum()/tm) if tm else 0,players=q[['player_id','pts','elapsed']].to_dict('records')))
  if len(sides)!=2:ok=False
  elif sides[0]['opp']!=sides[1]['team'] or sides[1]['opp']!=sides[0]['team'] or sides[0]['home']==sides[1]['home'] or sides[0]['pts']==sides[1]['pts']:ok=False
  dates=g.date.dropna().unique();teams=set(g.team.dropna());boxes[gid]=dict(date=pd.Timestamp(dates[0]) if len(dates)==1 else pd.NaT,teams=teams,sides=sides,ok=ok)
 periods={}
 for gid,g in p[p.season.eq(yr)].groupby('gid'):
  if len(g)!=1:
   c['duplicate_period_ids']+=1
   periods[gid]=dict(date=pd.NaT,teams=set(g.home.dropna())|set(g.away.dropna()),ok=False,home=None,away=None);continue
  z=g.iloc[0];periods[gid]=dict(date=z.date,teams={z.home,z.away},ok=pd.notna(z.date) and pd.notna(z.home) and pd.notna(z.away) and z.home!=z.away,home=z.home,away=z.away)
 events=[]
 for gid in set(boxes)|set(periods):
  b=boxes.get(gid);q=periods.get(gid);c['union_games']+=1
  if b is None:c['period_only']+=1
  if q is None:c['box_only']+=1
  ok=bool(b and b['ok']);teams=(b['teams'] if b else set())|(q['teams'] if q else set());dates={x['date'] for x in (b,q) if x and pd.notna(x['date'])}
  if b and q:
   match=q['ok'] and b['date']==q['date'] and b['teams']==q['teams'] and len(b['sides'])==2 and all((s['team']==q['home'])==s['home'] for s in b['sides'])
   if not match:c['mismatches']+=1;ok=False
  if len(dates)!=1 or not teams or any(not isinstance(t,str) for t in teams):
   c['unplaceable_games']+=1
   # Any unplaceable game makes the season unsafe, not merely a local omission.
   raise RuntimeError(f'unplaceable union event {season} {gid}')
  if not ok:c['bad_games']+=1
  events.append(dict(gid=gid,date=next(iter(dates)),teams=teams,sides=b['sides'] if b else [],ok=ok))
 bydate=defaultdict(list)
 for e in events:bydate[e['date']].append(e)
 th=defaultdict(list);ph=defaultdict(list)
 for day in sorted(bydate):
  batch=bydate[day];tc=Counter(t for e in batch for t in e['teams'])
  for e in batch:
   if any(tc[t]>1 for t in e['teams']):e['ok']=False;c['ambiguous_games']+=1
  for e in batch:
   if not e['ok']:continue
   for side in e['sides']:
    hist=th[side['team']]
    if len(hist)<8:c['short_or_gap_team_sides']+=1;continue
    last=hist[-3:]
    for player in side['players']:
     prior=ph[(side['team'],player['player_id'])]
     if len(prior)<3:c['short_or_reset_player_rows']+=1;continue
     prev=prior[-3:];rows.append(dict(gid=e['gid'],date=str(day.date()),season=season,pts=int(player['pts']),prior_pts=np.mean([x['pts'] for x in prev])/20,prior_minutes=np.mean([x['elapsed'] for x in prev])/36,days=min((day-prev[-1]['date']).days,10)/10,home=int(side['home']),margin=np.mean([x['margin'] for x in last])/20,volatility=np.std([x['concentration'] for x in last]),max_win=max(0,max(x['margin'] for x in last))/20,max_loss=max(0,max(-x['margin'] for x in last))/20,concentration=np.mean([x['concentration'] for x in last])))
  for e in batch:
   if not e['ok']:
    for team in e['teams']:
     th[team]=[]
     for key in list(ph):
      if key[0]==team:del ph[key]
    continue
   for side,opp in [(e['sides'][0],e['sides'][1]),(e['sides'][1],e['sides'][0])]:
    th[side['team']].append(dict(margin=side['pts']-opp['pts'],concentration=side['concentration']))
    for player in side['players']:ph[(side['team'],player['player_id'])].append(dict(date=day,pts=player['pts'],elapsed=player['elapsed']))
 audit[season]=dict(c)
f=pd.DataFrame(rows);f.to_csv(P/'features.csv.gz',index=False,compression={'method':'gzip','mtime':0})
(P/'audit.json').write_text(json.dumps({'prereg_commit':commit,'box_hashes':manifest,'period_sha256':hashlib.sha256(pbp.read_bytes()).hexdigest(),'counts':audit,'n':len(f),'team_keyed_player_history':True,'team_alias':{'SAN':'SAS'}},indent=2)+'\n')
print(json.dumps({'counts':audit,'n':len(f)},indent=2))
