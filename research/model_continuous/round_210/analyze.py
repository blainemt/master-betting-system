#!/usr/bin/env python3
import collections, hashlib, json, re, unicodedata
from pathlib import Path
import numpy as np
import pandas as pd
D=Path('research/model_continuous/round_210'); S=Path('data/nba_factors/summary_slim'); A=Path('data/nba_factors/athletes')
SRC=Path('research/model_continuous/round_208/rows.jsonl'); PANEL=Path('data/nba_factors/player_features.pkl'); GAMES=Path('research/ideas/data_dig/clean/nba_espn_games_2026-10-21_2026-11-30.parquet'); INJ=Path('research/ideas/data_dig/clean/nba_official_injury_reports_2026-10-21_2026-11-30.parquet')
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for chunk in iter(lambda:f.read(1048576),b''):h.update(chunk)
 return h.hexdigest()
def norm(v):return re.sub('[^A-Z]','',unicodedata.normalize('NFKD',str(v)).encode('ascii','ignore').decode().upper())
def reportname(v):
 p=str(v).split(',',1)
 return norm(p[1]+' '+p[0]) if len(p)==2 else norm(v)
def team(v):return {'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}.get(v,v)
src=[json.loads(x) for x in SRC.read_text().splitlines()]; gids={str(h[1]) for r in src for h in r['player_history']}; player_panel=pd.read_pickle(PANEL)[['gid','pid','team']];player_panel['gid']=player_panel.gid.astype(str);player_panel['pid']=player_panel.pid.astype(str);player_panel['team']=player_panel.team.map(team)
rosters={g:set(zip(v.pid,v.team)) for g,v in player_panel[player_panel.gid.isin(gids)].groupby('gid')}; hist={};stats=collections.Counter()
for gid in sorted(gids):
 path=S/(gid+'.json'); j=json.loads(path.read_text());ids={str(c['id']):team(c['abbr']) for c in j['competitors']};roster=rosters[gid];attempts=collections.Counter();assists=collections.Counter()
 for e in j['plays']:
  typ=(e.get('t') or '').lower();txt=(e.get('x') or '').lower();t=ids.get(str(e.get('tm')));ath=[str(v) for v in (e.get('ath') or [])]
  if not t or not ath or (ath[0],t) not in roster or 'free throw' in txt or not any(z in typ for z in ('shot','jumper','layup','dunk','hook')):continue
  if not any(z in txt for z in (' makes ',' misses ',' blocks ')):continue
  attempts[(t,ath[0])]+=1
  if ' makes ' in txt and ' assists)' in txt and len(ath)>=2 and (ath[1],t) in roster:assists[(t,ath[1],ath[0])]+=1
 hist[gid]={'attempts':attempts,'assists':assists,'roster':roster}
# Map only uniquely full-named player identities from the exact prior rosters.
pids={pid for h in hist.values() for pid,t in h['roster']};names={};athfiles=[]
for pid in sorted(pids):
 f=A/(pid+'.json')
 if f.exists():
  j=json.loads(f.read_text());n=norm(j.get('displayName',''))
  if n:names[pid]=n
  athfiles.append(f)
games=pd.read_parquet(GAMES,columns=['date_utc','home_abbr','away_abbr','home_name','away_name','game_id']);games['start']=pd.to_datetime(games.date_utc,utc=True,errors='coerce');games['day']=games.start.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
games['home_abbr']=games.home_abbr.map(team);games['away_abbr']=games.away_abbr.map(team)
inj=pd.read_parquet(INJ,columns=['report_date','report_asof_et','matchup','team','player','status','filename']);inj['asof']=pd.to_datetime(inj.report_asof_et.str.replace(' ET','',regex=False),errors='coerce').dt.tz_localize('America/New_York',ambiguous='NaT',nonexistent='NaT').dt.tz_convert('UTC')
rows=[];audit=[]
for r in src:
 game=games[(games.day==r['game_date']) & (((games.home_abbr==r['team'])&(games.away_abbr==r['opponent']))|((games.away_abbr==r['team'])&(games.home_abbr==r['opponent'])))]
 if len(game)!=1:stats['game_match_not_unique']+=1;continue
 g=game.iloc[0];tname=g.home_name if g.home_abbr==r['team'] else g.away_name; match=norm(g.away_abbr)+'@'+norm(g.home_abbr)
 # Match aliases after normalization without conflating swapped home/away teams.
 def matchup(v):
  x=str(v).split('@')
  return team(x[0].strip())+'@'+team(x[1].strip()) if len(x)==2 else ''
 subset=inj[(inj.report_date==g.start.tz_convert('America/New_York').strftime('%Y-%m-%d')) & (inj.team==tname) & (inj['asof']<=g.start-pd.Timedelta(hours=3)) & (inj.matchup.map(matchup)==match)]
 if subset.empty:stats['no_qualifying_report']+=1;continue
 latest=subset['asof'].max(); z=subset[subset['asof']==latest];
 ph=r['player_history'];assert all(h[0]<r['game_date'] for h in ph)
 if len(ph)<5:stats['fewer_than_5_games']+=1;continue
 attempts=collections.Counter(); ass=collections.Counter(); priorroster=set()
 for day,gid,*_ in ph:
  v=hist[str(gid)];t=r['team']; priorroster.update(pid for pid,tm in v['roster'] if tm==t)
  for (tm,pid),n in v['attempts'].items():
   if tm==t:attempts[pid]+=n
  for (tm,assist,scorer),n in v['assists'].items():
   if tm==t and assist==r['player_id']:ass[scorer]+=n
 total=sum(ass.values())
 if total<5:stats['fewer_than_5_assists']+=1;continue
 reverse=collections.defaultdict(list)
 for pid in priorroster:
  if pid in names:reverse[names[pid]].append(pid)
 outnames=sorted(set(str(x) for x in z.loc[z.status.str.lower().str.strip()=='out','player'].dropna()));matched={};amb=[];unmatched=[]
 for name in outnames:
  ids=reverse.get(reportname(name),[])
  if len(ids)==1:matched[name]=ids[0]
  elif len(ids)>1:amb.append(name)
  else:unmatched.append(name)
 qualifying={n:pid for n,pid in matched.items() if attempts[pid]>=10 and pid!=r['player_id']}
 absent=set(qualifying.values()); numerator=sum(ass[x] for x in absent);x=numerator/total;sign=1 if r['side']=='yes' else -1
 row={k:r[k] for k in ['ticker','side','game','game_date','team','opponent','player_id','p','ask','hit']};row.update(start_utc=g.start.isoformat(),report_utc=latest.isoformat(),report_files=sorted(set(z.filename.dropna().astype(str))),prior_games=[str(h[1]) for h in ph],out_names=outnames,matched_out=matched,unmatched_out=unmatched,ambiguous_out=amb,qualifying_out=qualifying,attempts={p:attempts[p] for p in sorted(set(matched.values()))},assists_by_scorer=dict(ass),assists_total=total,assists_to_qualifying=numerator,x=x,plus=float(np.clip(r['p']+sign*.05*x,.001,.999)),minus=float(np.clip(r['p']-sign*.05*x,.001,.999)))
 rows.append(row)
stats['included']=len(rows);stats['source']=len(src);assert stats['source']==sum(v for k,v in stats.items() if k!='source')
keys=['p','ask','plus','minus'];y=np.array([r['hit'] for r in rows]);gameset=sorted({r['game'] for r in rows});losses={};metrics={};paired={}
for k in keys:
 p=np.array([r[k] for r in rows]);q=np.clip(p,.001,.999);losses[k]={'brier':(p-y)**2,'logloss':-y*np.log(q)-(1-y)*np.log1p(-q)};metrics[k]={name:float(arr.mean()) if len(arr) else None for name,arr in [('mean',p),*losses[k].items()]}
for a,b in [('p','ask'),('plus','p'),('minus','p'),('plus','ask'),('minus','ask')]:
 for metric in ('brier','logloss'):
  delta=losses[a][metric]-losses[b][metric];val={'mean':float(delta.mean()) if len(delta) else None}
  if len(gameset)>=10:
   sums=np.array([sum(delta[i] for i,r in enumerate(rows) if r['game']==g) for g in gameset]);ns=np.array([sum(r['game']==g for r in rows) for g in gameset]);rng=np.random.default_rng(210);idx=rng.integers(0,len(gameset),size=(5000,len(gameset)));v=sums[idx].sum(axis=1)/ns[idx].sum(axis=1);val['ci95']=list(map(float,np.percentile(v,[2.5,97.5])))
  paired[f'{a}-{b}-{metric}']=val
inputs=[D/'PREREG.md',SRC,PANEL,GAMES,INJ]+[S/(g+'.json') for g in sorted(gids)]+athfiles
out={'input_sha256':{str(p):sha(p) for p in inputs},'counts':dict(stats),'games':len(gameset),'dates':len({r['game_date'] for r in rows}),'hits':int(sum(y)),'nonzero':sum(r['x']>0 for r in rows),'zero':sum(r['x']==0 for r in rows),'x_range':[min((r['x'] for r in rows),default=None),max((r['x'] for r in rows),default=None)],'max_shift':max((abs(r['plus']-r['p']) for r in rows),default=None),'metrics':metrics,'paired':paired}
(D/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows));(D/'results.json').write_text(json.dumps(out,sort_keys=True,indent=2)+'\n');print(json.dumps({k:v for k,v in out.items() if k!='input_sha256'},indent=2))
