#!/usr/bin/env python3
"""AFL-9 safe staging. All player features use strictly earlier dates within the same season."""
import sys,os,re,json,hashlib,shutil,collections,unicodedata,math
from pathlib import Path
import numpy as np,pandas as pd
sys.path.insert(0,str(Path(__file__).parent))
import afl8_build_inputs as a
from afl7_build_spreads import ALIAS,canon

R=a.ROOT;F=a.F;OUT=F/'jobs/afl9_inputs';MAXD='2026-12-26'
C=F/'jobs/afl4_priced_inputs/track_c'
meta={'version':'AFL-9','cutoff_inclusive':MAXD,'sources':{},'dropped':{}}

def words(s):
 if not isinstance(s,str):return []
 s=unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower()
 s=re.sub(r'[^a-z ]',' ',s)
 return [w for w in s.split() if w not in ('jr','sr','ii','iii','iv')]
def full(s):return ''.join(words(s))
def short(s):
 w=words(s)
 return w[0][0]+''.join(w[1:]) if len(w)>=2 else ''.join(w)
def tn(s):
 s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower()
 s=re.sub(r'\bst\.?\b','state',s)
 return ' '.join(re.sub('[^a-z0-9 ]',' ',s).split())

def cut(d,col,name):
 d=d.copy()
 v=d[col].astype('string').str[:10]
 ok=(v.notna()&v.str.match(r'^\d{4}-\d{2}-\d{2}$',na=False)&(v<=MAXD)).fillna(False).astype(bool)
 meta['dropped'][name]=int((~ok).sum())
 d=d.loc[ok].copy();d[col]=v[ok].astype(str)
 return d

def pqread(p,col,cols):
 d=a.read_cut(p,col,cols)
 meta['dropped'][str(Path(p).relative_to(R))]=a.meta['dropped_future_or_undated'].get(str(Path(p).relative_to(R)),0)
 return cut(d,col,str(Path(p).relative_to(R)))

def csvread(rel,cols):
 # Read schedule first elsewhere; generic CSV reader filters rows before retaining values.
 p=a.safe(R/rel)
 import csv
 rows=[];drop=0
 with open(p,newline='') as f:
  for r in csv.DictReader(f):
   dt=r.get('gameday') or NFL_DATES.get(r.get('game_id'))
   if not dt or dt>MAXD:
    drop+=1;continue
   if str(r.get('season'))!='2026':continue
   rows.append({c:r.get(c) for c in cols}|{'_date':dt})
 meta['dropped'][rel]=drop
 return pd.DataFrame(rows)

NFL_DATES={}

def load_hist():
 global NFL_DATES
 H={}
 b=pqread(C/'box_pg.parquet','date_et',['gid','pid','date_et','season_label','team','opp','name','pts','min','fga','tpa','fta','tov','tpm','reb','ast','starter'])
 b=b[b.season_label=='2026-27'].copy()
 b['usage']=b.fga+.44*b.fta+b.tov
 tu=b.groupby(['gid','team']).usage.transform('sum')
 b['usage']=b.usage/tu.replace(0,np.nan)
 b['pra']=b.pts+b.reb+b.ast
 H['NBA']=pd.DataFrame(dict(pid=b.pid.astype(str),date=b.date_et,team=b.team.map(lambda x:canon('NBA',x)),opp=b.opp.map(lambda x:canon('NBA',x)),
   name=b.name,mins=b['min'],starter=b.starter.astype(float),usage=b.usage,score=b.pts,
   PTS=b.pts,REB=b.reb,AST=b.ast,threes=b.tpm,PRA=b.pra))

 n=pqread(C/'fs_nhl_dataset.parquet','date',['gid','pid','name','team','opp','date','season','cur_toi','y_goals','y_assists','y_points','y_sog','pp_toi_prior'])
 names=n[n.name.fillna('').ne('')].sort_values('date').drop_duplicates('pid',keep='last').set_index('pid').name
 extra=pqread(C/'nhl_pid_names.parquet','date',['pid','player','date'])
 extra=extra[extra.player.fillna('').ne('')].drop_duplicates('pid',keep='last').set_index('pid').player
 n['name']=n.name.where(n.name.fillna('').ne(''),n.pid.map(names))
 n['name']=n.name.where(n.name.fillna('').ne(''),n.pid.map(extra))
 # Identity-only mapping: use full names as aliases for the same player id.
 n=n[n.season=='2026-27'].copy()
 goals=n.groupby(['gid','team']).y_goals.transform('sum')
 H['NHL']=pd.DataFrame(dict(pid=n.pid.astype(str),date=n.date,team=n.team.map(lambda x:canon('NHL',x)),opp=n.opp.map(lambda x:canon('NHL',x)),
   name=n.name,mins=n.cur_toi,starter=np.nan,usage=n.y_sog,score=goals,
   Goals=n.y_goals,AST=n.y_assists,NHLPoints=n.y_points,SOG=n.y_sog,pp_toi_prior=n.pp_toi_prior))

 g=csvread('data/raw/nfl_games.csv',['game_id','season','game_type','week','gameday','away_team','home_team','spread_line','total_line'])
 NFL_DATES=dict(zip(g.game_id,g.gameday))
 w=csvread('data/raw/nfl_week_2026.csv',['player_id','player_display_name','season','week','game_id','team','opponent_team','attempts','passing_yards','carries','rushing_yards','receptions','targets','receiving_yards'])
 sn=csvread('data/raw/nfl_v2/snap_counts_2026.csv',['game_id','season','week','player','team','opponent','offense_snaps','offense_pct'])
 for d,cols in [(w,['attempts','passing_yards','carries','rushing_yards','receptions','targets','receiving_yards']),(sn,['offense_snaps','offense_pct'])]:
  for c in cols:d[c]=pd.to_numeric(d[c],errors='coerce')
 w['team']=w.team.map(lambda x:canon('NFL',x));sn['team']=sn.team.map(lambda x:canon('NFL',x))
 w['nk']=w.player_display_name.map(full);sn['nk']=sn.player.map(full)
 sn=sn.drop_duplicates(['game_id','team','nk'])
 w=w.merge(sn[['game_id','team','nk','offense_snaps','offense_pct']],on=['game_id','team','nk'],how='left')
 H['NFL']=pd.DataFrame(dict(pid=w.player_id.astype(str),date=w._date,team=w.team,opp=w.opponent_team.map(lambda x:canon('NFL',x)),
   name=w.player_display_name,mins=w.offense_snaps,starter=np.where(w.offense_pct.notna(),(w.offense_pct>=.5).astype(float),np.nan),
   usage=w.targets+w.carries+w.attempts,score=np.nan,
   Passing=w.passing_yards,Rushing=w.rushing_yards,Receiving=w.receiving_yards,Receptions=w.receptions,targets=w.targets,attempts=w.attempts,carries=w.carries))
 for sp,h in H.items():
  h=h[h.date<=MAXD].copy()
  h=h.sort_values(['date','pid'],kind='stable').drop_duplicates(['pid','date'],keep='last')
  H[sp]=h.reset_index(drop=True)
  meta['sources'][sp+'_history']={'rows':len(h),'min_date':str(h.date.min()),'max_date':str(h.date.max()),'season':'2026-27' if sp!='NFL' else '2026'}
 return H,g

def closing(B,g):
 mp=json.load(open(a.safe(F/'jobs/afl7_inputs/team_mapping.json')))
 TM=mp['afl4_team_map']
 cl=pqread(F/'jobs/afl7_inputs/closing_games.parquet','date_et',['sport','event_id','date_et','home_team','away_team','home_spread','total_line','kind'])
 college=collections.defaultdict(set)
 ct=B.loc[B.sport.isin(['NCAAF','NCAAB']),'ticker'].dropna().unique().tolist()
 cd=pd.read_parquet(a.safe(R/'research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet'),columns=['ticker','yes_sub_title'],filters=[('ticker','in',ct)]).drop_duplicates('ticker')
 for r in cd.itertuples():
  sp=a.sport_of(r.ticker);pp=r.ticker.split('-')
  if len(pp)<3 or not isinstance(r.yes_sub_title,str):continue
  if 'SPREAD' in pp[0] or pp[0].endswith('GAME'):
   code=re.sub(r'\d+(\.\d+)?$','',pp[2])
   name=r.yes_sub_title.split(' wins by')[0].strip()
   if code and name:college[(sp,tn(name))].add(code)
 old=pqread(F/'jobs/afl7_inputs/game_context.parquet','game_date',['sport','game_key','game_date','event_id','close_date','home_code','away_code','home_team','away_team','home_spread','total_line','close_kind'])
 old=old[old.event_id.notna() & old.close_date.notna() & (old.close_date<=MAXD)]
 oldmap=old.drop_duplicates('game_key').set_index('game_key').to_dict('index')

 cache={}
 def codes(sp,name):
  key=(sp,name)
  if key in cache:return cache[key]
  if sp in TM:
   c=TM[sp].get(name)
   if c is None:out=set()
   else:
    cc=canon(sp,c);out={c,cc}|{k for k,v in ALIAS.get(sp,{}).items() if v==cc}
  else:
   nn=tn(name);out=set(college.get((sp,nn),set()))
   if not out:
    opts=[(len(k),v) for (s,k),v in college.items() if s==sp and len(k)>=4 and nn.startswith(k+' ')]
    if opts:
     mx=max(x[0] for x in opts)
     for l,v in opts:
      if l==mx:out|=v
  cache[key]=out;return out

 idx=collections.defaultdict(list)
 for r in cl.to_dict('records'):idx[(r['sport'],r['date_et'])].append(r)
 # NFL schedule supplies fallback closing lines and week identifiers.
 nflidx={}
 for r in g.itertuples():
  h=canon('NFL',r.home_team);aw=canon('NFL',r.away_team)
  nflidx[(r.gameday,h,aw)]=r

 out={}
 games=B[['sport','game_key','game_date']].drop_duplicates()
 for r in games.itertuples():
  sp=r.sport;dt=r.game_date;game=r.game_key.split(':',1)[1]
  ts=re.sub(r'^\d\d[A-Z]{3}\d\d','',game);ts=re.sub(r'^\d{4}','',ts)
  found=None
  if r.game_key in oldmap:
   o=oldmap[r.game_key]
   found=dict(home_code=o['home_code'],away_code=o['away_code'],home_spread=o['home_spread'],closing_total=o['total_line'],close_source='afl7_game_context',close_date=o['close_date'])
  if found is None:
   for off in [0,-1,1]:
    dd=(pd.Timestamp(dt)+pd.Timedelta(days=off)).strftime('%Y-%m-%d')
    if dd>MAXD:continue
    cand=[]
    for c in idx.get((sp,dd),[]):
     hs=codes(sp,c['home_team']);aws=codes(sp,c['away_team'])
     pair=None
     for h in sorted(hs,key=len,reverse=True):
      for aw in sorted(aws,key=len,reverse=True):
       if ts==aw+h:pair=(h,aw);break
      if pair:break
     if pair:cand.append((c,pair))
    if len(cand)==1:
     c,(h,aw)=cand[0]
     found=dict(home_code=h,away_code=aw,home_spread=c['home_spread'],closing_total=c['total_line'],close_source='afl7_closing_games',close_date=dd)
     break
  if found is None and sp=='NFL':
   for (dd,h,aw),x in nflidx.items():
    if dd==dt:
     hs={h}|{k for k,v in ALIAS['NFL'].items() if v==h};aws={aw}|{k for k,v in ALIAS['NFL'].items() if v==aw}
     if any(ts==u+v for u in aws for v in hs):
      found=dict(home_code=h,away_code=aw,home_spread=-float(x.spread_line) if x.spread_line not in ('',None) else np.nan,
        closing_total=float(x.total_line) if x.total_line not in ('',None) else np.nan,close_source='nfl_schedule',close_date=dd)
      break
  if found is None:
   found=dict(home_code=None,away_code=None,home_spread=np.nan,closing_total=np.nan,close_source=None,close_date=None)
  for k in ['home_code','away_code']:
   v=found[k]
   found[k]=canon(sp,v) if isinstance(v,str) and v else None
  out[r.game_key]=found
 return out

def nanmean(x):
 x=np.asarray(x,float);x=x[np.isfinite(x)]
 return float(x.mean()) if len(x) else np.nan

def build():
 OUT.mkdir(exist_ok=True)
 B=pd.read_parquet(OUT/'quote_stage.parquet')
 B=cut(B,'game_date','quote_stage')
 B=B[(B.timing=='pregame')&(B.ask>=.8)&B.sport.isin(a.CORE)&(B.price_type=='real_kalshi_ask')].copy().reset_index(drop=True)
 H,g=load_hist()
 G=closing(B,g)
 print('closing games',sum(pd.notna(v['home_spread']) for v in G.values()),len(G),flush=True)

 team=pqread(C/'box_team.parquet','date_et',['gid','team','date_et','team_pace_prior10','def_fg_pct_allowed_prior10','def_foul_rate_allowed_prior10'])
 team=team[team.date_et>='2026-08-01'].copy()
 team['team']=team.team.map(lambda x:canon('NBA',x))
 team=team.sort_values('date_et')
 teamhist={t:d for t,d in team.groupby('team')}

 # Team schedules and aggregate scoring from player histories.
 teams={}
 for sp,h in H.items():
  if sp in ('NBA','NHL'):
   t=h.groupby(['team','date'],as_index=False).agg(score=('score','first'),opp=('opp','first'))
  else:
   rows=[]
   for r in g.itertuples():
    rows += [dict(team=canon('NFL',r.home_team),date=r.gameday,score=np.nan,opp=canon('NFL',r.away_team)),
             dict(team=canon('NFL',r.away_team),date=r.gameday,score=np.nan,opp=canon('NFL',r.home_team))]
   t=pd.DataFrame(rows)
  t=t.sort_values('date')
  for tm,d in t.groupby('team'):teams[(sp,tm)]=d.reset_index(drop=True)

 inj=pd.read_parquet(a.safe(C/'nfl_injuries_2026.parquet'))
 inj=inj[(inj.season==2026)&(inj.week<=16)].copy()
 inj['team']=inj.team.map(lambda x:canon('NFL',x))
 nflweek={}
 for r in g.itertuples():
  for tm in [r.home_team,r.away_team]:nflweek[(r.gameday,canon('NFL',tm))]=int(r.week)
 injmap={};injteam=collections.defaultdict(lambda:[0,0])
 for r in inj.itertuples():
  injmap[(int(r.week),r.team,full(r.full_name))]=r
  if r.report_status in ('Out','Doubtful'):injteam[(int(r.week),r.team)][0]+=1
  if r.report_status=='Questionable':injteam[(int(r.week),r.team)][1]+=1

 # Player identity indexes.
 indexes={};players={}
 for sp,h in H.items():
  idx=collections.defaultdict(set)
  for pid,name,tm in h[['pid','name','team']].drop_duplicates().itertuples(index=False):
   if not isinstance(name,str) or not name:continue
   idx[(tm,'full',full(name))].add(pid)
   idx[(tm,'short',short(name))].add(pid)
  players[sp]={pid:d.reset_index(drop=True) for pid,d in h.groupby('pid')}
  indexes[sp]=idx
 nhl_alias=collections.defaultdict(set)
 ex=pqread(C/'nhl_pid_names.parquet','date',['pid','player','date'])
 for pid,name in ex[['pid','player']].drop_duplicates().itertuples(index=False):
  pid=str(pid)
  if pid in players['NHL']:nhl_alias[pid].add(name)
 for pid,ns in nhl_alias.items():
  for tm in players['NHL'][pid].team.unique():
   for name in ns:
    indexes['NHL'][(tm,'full',full(name))].add(pid)
    indexes['NHL'][(tm,'short',short(name))].add(pid)

 # Add NFL injury identities for players with no prior weekly stats.
 nflinjnames=collections.defaultdict(list)
 for r in inj.itertuples():
  nflinjnames[(int(r.week),r.team)].append(r)

 def split_game(sp,gk):
  game=gk.split(':',1)[1]
  ts=re.sub(r'^\d\d[A-Z]{3}\d\d','',game);ts=re.sub(r'^\d{4}','',ts)
  c=G[gk]
  if c['home_code'] and c['away_code']:return c['away_code'],c['home_code']
  known=[tm for s,tm in teams if s==sp]
  variants={}
  for tm in known:
   variants[tm]=tm
   for k,v in ALIAS.get(sp,{}).items():
    if v==tm:variants[k]=tm
  for i in range(2,len(ts)-1):
   if ts[:i] in variants and ts[i:] in variants:return variants[ts[:i]],variants[ts[i:]]
  return None,None

 split={gk:split_game(sp,gk) for sp,gk in B[['sport','game_key']].drop_duplicates().itertuples(index=False)}
 cache={}
 def player_context(sp,gk,dt,code,pname):
  key=(sp,gk,dt,code,pname)
  if key in cache:return cache[key]
  aw,ho=split[gk]
  candidates=[]
  for tm in [aw,ho]:
   if not tm:continue
   variants={tm}|{k for k,v in ALIAS.get(sp,{}).items() if v==tm}
   for v in variants:
    if code.startswith(v):candidates.append((len(v),tm,code[len(v):]))
  candidates.sort(reverse=True)
  result={'team':candidates[0][1] if candidates else None}
  pid=None
  for _,tm,rest in candidates:
   codekey=re.sub(r'\d+$','',rest).lower()
   for kind,val in [('full',full(pname)),('short',short(pname)),('short',codekey)]:
    if not val:continue
    ids=indexes[sp].get((tm,kind,val),set())
    # Only identities with prior history can be used.
    valid=[]
    for q in ids:
     p=players[sp][q]
     j=np.searchsorted(p.date.values,dt,side='left')
     if j>0 and p.team.iloc[j-1]==tm:valid.append(q)
    if len(valid)==1:
     pid=valid[0];result['team']=tm;break
   if pid is not None:break
  result['pid']=pid
  if pid is not None:
   p=players[sp][pid];j=int(np.searchsorted(p.date.values,dt,side='left'))
   pr=p.iloc[max(0,j-10):j]
   assert len(pr)>0 and str(pr.date.max())<dt
   mins=pr.mins.to_numpy(float)
   result.update(n_prior=j,min_mean10=nanmean(mins),min_std10=float(np.nanstd(mins)) if np.isfinite(mins).any() else np.nan,
      min_min5=float(np.nanmin(mins[-5:])) if np.isfinite(mins[-5:]).any() else np.nan,
      min_trend=nanmean(mins[-3:])-nanmean(mins),starter_rate10=nanmean(pr.starter),
      usage_mean10=nanmean(pr.usage),usage_trend=nanmean(pr.usage.to_numpy(float)[-3:])-nanmean(pr.usage),
      history_date=str(pr.date.max()),hist_name=str(pr.name.iloc[-1]))
   rest=(pd.Timestamp(dt)-pd.Timestamp(pr.date.iloc[-1])).days
   result['rest_days']=float(rest);result['is_b2b']=float(rest==1)
   tm=result['team'];tt=teams.get((sp,tm))
   if tt is not None:
    first=str(p.date.iloc[0])
    td=tt[(tt.date<dt)&(tt.date>=first)].date.tail(10).tolist()
    played=set(p.date.iloc[:j])
    result['dnp_rate10']=float(np.mean([d not in played for d in td])) if td else np.nan
   result['_prior']=pr
  cache[key]=result
  return result

 teamcache={}
 def team_context(sp,tm,dt):
  key=(sp,tm,dt)
  if key in teamcache:return teamcache[key]
  out={}
  tt=teams.get((sp,tm))
  if tt is not None:
   j=int(np.searchsorted(tt.date.values,dt,side='left'))
   if j:
    pr=tt.iloc[max(0,j-10):j]
    rest=(pd.Timestamp(dt)-pd.Timestamp(pr.date.iloc[-1])).days
    out=dict(team_rest=float(rest),team_score10=nanmean(pr.score))
  if sp=='NBA' and tm in teamhist:
   d=teamhist[tm];j=int(np.searchsorted(d.date_et.values,dt,side='left'))
   # Use a previous game's recorded context, never the current game row.
   if j:
    r=d.iloc[j-1]
    out.update(team_pace=float(r.team_pace_prior10),team_def=float(r.def_fg_pct_allowed_prior10),team_fouls=float(r.def_foul_rate_allowed_prior10))
  teamcache[key]=out;return out

 rows=[]
 for r in B.itertuples(index=False):
  sp=r.sport;dt=r.game_date;gk=r.game_key
  c=G[gk];aw,ho=split[gk]
  pp=str(r.ticker).split('-')
  suf=pp[2] if len(pp)>2 else ''
  f={}
  tm=None
  isprop=r.family not in ('ML','Spread','Total')
  if isprop and sp in H:
   pc=player_context(sp,gk,dt,suf,r.player_name if isinstance(r.player_name,str) else '')
   tm=pc.get('team')
   f.update({k:v for k,v in pc.items() if not k.startswith('_') and k not in ('team','pid','hist_name')})
   pr=pc.get('_prior')
   stat=r.family
   if sp=='NBA' and stat=='3PM':stat='threes'
   if sp=='NHL' and stat=='NHL Points':stat='NHLPoints'
   if sp=='NFL' and pp[0]=='KXNFLREC':stat='Receptions'
   line=r.line
   if sp=='NFL' and len(pp)>3:
    try:line=float(pp[3])-.5
    except ValueError:pass
   f['prop_line']=line if pd.notna(line) else np.nan
   if pr is not None and stat in pr and pd.notna(line):
    vals=pr[stat].to_numpy(float);vals=vals[np.isfinite(vals)]
    if len(vals):
     mu=float(vals.mean());sd=float(vals.std())
     diff=float(line)-mu
     f.update(player_stat_mean10=mu,line_vs_player_mean10=diff,line_z_score=diff/max(sd,.5))
     sign=1 if r.side=='yes' else -1
     f['side_cushion']=-sign*diff/max(sd,.5)
     f['prior_side_rate10']=float(np.mean(vals>line)) if r.side=='yes' else float(np.mean(vals<=line))
     f['stat_trend']=float(np.mean(vals[-3:])-mu)/max(sd,.5)
   if sp=='NFL':
    for _,t,_ in [(0,tm,0)]:
     pass
    if tm is not None:
     wk=nflweek.get((dt,tm))
     if wk is None:
      for off in [-1,1]:
       dd=(pd.Timestamp(dt)+pd.Timedelta(days=off)).strftime('%Y-%m-%d')
       if dd<=MAXD and (dd,tm) in nflweek:wk=nflweek[(dd,tm)];break
     if wk is not None:
      codekey=re.sub(r'\d+$','',suf).lower()
      matches=[]
      for ir in nflinjnames.get((wk,tm),[]):
       hn=pc.get('hist_name','')
       if (hn and full(ir.full_name)==full(hn)) or any(codekey==v.lower()+short(ir.full_name) for v in ({tm}|{k for k,v0 in ALIAS['NFL'].items() if v0==tm})):
        matches.append(ir)
      f.update(injury_known=1.,injury_questionable=0.,injury_doubtful=0.,injury_out=0.,injury_limited=0.)
      if len(matches)==1:
       ir=matches[0]
       f['injury_questionable']=float(ir.report_status=='Questionable')
       f['injury_doubtful']=float(ir.report_status=='Doubtful')
       f['injury_out']=float(ir.report_status=='Out')
       f['injury_limited']=float(ir.practice_status in ('Limited Participation in Practice','Did Not Participate In Practice'))
      f['team_inj_out']=float(injteam[(wk,tm)][0]);f['team_inj_questionable']=float(injteam[(wk,tm)][1])
   if isinstance(r.injury_status,str) and r.injury_status not in ('None','nan',''):
    st=r.injury_status.lower()
    f.update(injury_known=1.,injury_questionable=float(st in ('questionable','day-to-day')),injury_doubtful=float(st=='doubtful'),injury_out=float(st=='out'))
  elif r.family in ('ML','Spread'):
   code=re.sub(r'\d+(\.\d+)?$','',suf)
   for t in [aw,ho]:
    if t and canon(sp,code)==t:tm=t
   if tm is None and isinstance(r.quote_team,str):tm=canon(sp,r.quote_team)

  hs=c['home_spread'];tot=c['closing_total']
  f['abs_closing_spread']=abs(float(hs)) if pd.notna(hs) else np.nan
  f['closing_total']=float(tot) if pd.notna(tot) else np.nan
  if tm is not None and tm in (aw,ho):
   home=tm==ho;f['is_home']=float(home)
   if pd.notna(hs):
    spread=float(hs) if home else -float(hs)
    f['team_closing_spread']=spread
    f['is_favorite']=float(spread<0);f['is_underdog']=float(spread>0)
    if not isprop and r.family in ('ML','Spread'):
     f['backed_team_spread']=spread if r.side=='yes' else -spread
   tc=team_context(sp,tm,dt);f.update(tc)
   if 'rest_days' not in f and 'team_rest' in tc:
    f['rest_days']=tc['team_rest'];f['is_b2b']=float(tc['team_rest']==1)
   opp=ho if tm==aw else aw
   oc=team_context(sp,opp,dt)
   if 'team_def' in oc:f['opp_def']=oc['team_def']
  else:
   x=team_context(sp,aw,dt) if aw else {};y=team_context(sp,ho,dt) if ho else {}
   for k in ['team_pace','team_score10','team_rest','team_def']:
    vals=[z[k] for z in (x,y) if k in z and pd.notna(z[k])]
    if vals:f[k]=float(np.mean(vals))
   if 'team_rest' in f:
    f['rest_days']=f['team_rest'];f['is_b2b']=float(any(z.get('team_rest')==1 for z in (x,y)))
  if r.family=='Total' and pd.notna(r.line) and pd.notna(tot):
   f['total_line_vs_close']=(float(r.line)-float(tot))*(1 if r.side=='no' else -1)
  rows.append(f)

 X=pd.DataFrame(rows)
 B=pd.concat([B,X],axis=1)
 B['bid_ask_spread']=B.ask-B.bid
 B['is_yes']=(B.side=='yes').astype(int)
 B['bust']=1-B.hit.astype(int)
 B['opp_hit']=1-B.hit.astype(int)
 B['roundtrip_vig']=B.ask+B.opp_ask-1
 B['quote_ts']=B.quote_ts.astype(str)
 # Normalize player identity across sources; within a game one leg per game is already required.
 for c in B.columns:
  if B[c].dtype==object or str(B[c].dtype)=='string':
   if c not in ['game_date','sport','game_key','leg_key','ticker','side','family','player_key','player_name','timing','source','price_type','opp_kind','injury_status','quote_team','quote_ts','history_date']:
    B[c]=pd.to_numeric(B[c],errors='coerce')
 for c in B.select_dtypes(include=['float64']).columns:
  if c not in ['ask','bid','opp_ask','line']:B[c]=B[c].astype('float32')
 B.to_parquet(OUT/'fullboard_features.parquet',index=False,compression='zstd')
 rf=pqread(F/'jobs/afl8_inputs/rfq_fills.parquet','date',list(pd.read_parquet(F/'jobs/afl8_inputs/rfq_fills.parquet',columns=None).columns))
 rf=rf[rf.max_game_date.isna()|(rf.max_game_date.astype(str)<=MAXD)]
 rf.to_parquet(OUT/'rfq_fills.parquet',index=False,compression='zstd')
 # Keep only compact final inputs.
 (OUT/'quote_stage.parquet').unlink()

 coverage={}
 for sp,d in B.groupby('sport'):
  coverage[sp]={'rows':len(d),'games':int(d.game_key.nunique()),'dates':int(d.game_date.nunique()),
   'props':int((~d.family.isin(['ML','Spread','Total'])).sum()),
   'player_history':int(d.min_mean10.notna().sum()),'closing_spread':int(d.abs_closing_spread.notna().sum()),
   'closing_total':int(d.closing_total.notna().sum()),'injury_known':int(d.injury_known.notna().sum()),
   'opposite_ask':int(d.opp_ask.notna().sum())}
 meta['coverage']=coverage
 verify={}
 for p in sorted(OUT.iterdir()):
  assert p.suffix in ['.parquet','.json','.csv','.jsonl'] and not p.is_symlink(),p
  if p.suffix=='.parquet':
   d=pd.read_parquet(p);checks={}
   for c in ['game_date','date','max_game_date','history_date']:
    if c in d:
     v=d[c].dropna().astype(str)
     bad=int((v>='2026-12-27').sum());assert bad==0
     checks[c]={'max':str(v.max()) if len(v) else None,'rows_ge_2026_12_27':bad}
   verify[p.name]={'rows':len(d),'bytes':p.stat().st_size,'dates':checks,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
 meta['verification']=verify
 meta['protected_databases_staged']=0
 json.dump(meta,open(OUT/'inputs_meta.json','w'),indent=2,default=str)
 print(json.dumps(meta,indent=2,default=str))

if __name__=='__main__':build()
