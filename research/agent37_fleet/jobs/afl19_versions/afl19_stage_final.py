#!/usr/bin/env python3
"""AFL-19 cloud staging: strictly lagged player features. Research only."""
import os,json,re,csv,gzip,collections,unicodedata,math,warnings,gc,hashlib
from pathlib import Path
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
import numpy as np,pandas as pd,pyarrow.parquet as pq
warnings.filterwarnings('ignore')
IN=Path(os.environ.get('AGENT37_INPUT_DIR','.'));OUT=Path(os.environ.get('AGENT37_OUTPUT_DIR','.'))
OUT.mkdir(parents=True,exist_ok=True)
MAX='2026-12-26';CORE=['NBA','NFL','NHL','NCAAB','NCAAF','MLB']
CUT=datetime(2026,12,27,tzinfo=ZoneInfo('America/Los_Angeles')).timestamp()
AUDIT={'dropped':{},'checks':{}}
def find(n):
 h=sorted(IN.rglob(n))
 if not h:raise FileNotFoundError(n)
 return h[0]
def words(s):
 if not isinstance(s,str):return []
 s=unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower()
 s=s.replace("'",'').replace('’','')
 return [w for w in re.sub('[^a-z ]',' ',s).split() if w not in ('jr','sr','ii','iii','iv')]
def full(s):return ''.join(words(s))
def shorts(s):
 w=words(s)
 if len(w)<2:return [''.join(w)] if w else []
 return list(dict.fromkeys([w[0][0]+''.join(w[1:]),w[0][0]+w[-1]]))
ALIAS={
 'NBA':{'GS':'GSW','NO':'NOP','NY':'NYK','SA':'SAS','UTAH':'UTA','WSH':'WAS','PHO':'PHX','BRK':'BKN'},
 'NFL':{'LA':'LAR','JAC':'JAX','WSH':'WAS','LVR':'LV'},
 'NHL':{'LAK':'LA','SJS':'SJ','TBL':'TB','NJD':'NJ','WAS':'WSH','UTAH':'UTA','MON':'MTL'}}
def canon(sp,c):
 if c is None or (not isinstance(c,str) and pd.isna(c)):return ''
 c=str(c).upper()
 return ALIAS.get(sp,{}).get(c,c)
def variants(sp,c):
 c=canon(sp,c)
 return sorted({c}|{k for k,v in ALIAS.get(sp,{}).items() if v==c},key=lambda x:(-len(x),x))
def filt(d,col,name):
 v=d[col].astype('string').str[:10]
 ok=(v.notna()&v.str.match(r'^\d{4}-\d{2}-\d{2}$',na=False)&(v<=MAX)).fillna(False).astype(bool)
 AUDIT['dropped'][name]=int((~ok).sum())
 d=d.loc[ok].copy();d[col]=v[ok].astype(str)
 return d
def read(n,col,cols=None):
 p=find(n)
 if cols is not None:
  have=pq.ParquetFile(p).schema_arrow.names
  cols=[c for c in cols if c in have]
 d=pd.read_parquet(p,columns=cols)
 return filt(d,col,n)
def num(s):return pd.to_numeric(s,errors='coerce')
def fv(x):
 try:
  v=float(x);return v if np.isfinite(v) else np.nan
 except:return np.nan
def ts(v):
 if v is None:return np.nan
 if isinstance(v,(int,float,np.integer,np.floating)):
  v=float(v)
  return v/1000 if v>1e12 else v
 if not isinstance(v,str) or not v:return np.nan
 try:
  v=v.strip()
  if v.endswith(' PT'):return datetime.strptime(v[:-3],'%Y-%m-%d %H:%M:%S').replace(tzinfo=ZoneInfo('America/Los_Angeles')).timestamp()
  d=datetime.fromisoformat(v.replace('Z','+00:00'))
  if d.tzinfo is None:d=d.replace(tzinfo=ZoneInfo('America/Los_Angeles'))
  return d.timestamp()
 except Exception:return np.nan
def mean(a):
 a=np.asarray(a,float);a=a[np.isfinite(a)]
 return float(a.mean()) if len(a) else np.nan

STATS=['PTS','REB','AST','3PM','PRA','Goals','NHL Points','SOG','Passing','Rushing','Receiving','Receptions','PassTD','RushRec','STL','BLK','TD']
def frame(sp,pid,date,team,name,**kw):
 d=pd.DataFrame(dict(sport=sp,pid=pd.Series(pid).astype(str).to_numpy(),date=pd.Series(date).astype(str).str[:10].to_numpy(),
   team=[canon(sp,x) for x in team],name=pd.Series(name).to_numpy()))
 for k,v in kw.items():
  d[k]=pd.to_numeric(pd.Series(v).reset_index(drop=True),errors='coerce').astype(float).to_numpy()
 return d

def load_history():
 H={}
 b=read('box_pg.parquet','date_et',['gid','pid','date_et','season_label','team','name','pts','min','fga','fta','tov','tpm','reb','ast','starter'])
 b=b[b.date_et>='2025-10-01'].reset_index(drop=True)
 nba=frame('NBA',b.pid,b.date_et,b.team,b.name,mins=b['min'],starter=b.starter,PTS=b.pts,REB=b.reb,AST=b.ast,
   **{'3PM':b.tpm},usage=b.fga+.44*b.fta+b.tov)
 nba['priority']=1
 del b
 p=read('nba_pid_names.parquet','date',['gid','pid','team','date','starter','min','pts','reb','ast','blk','stl','tov','pf','fga','tpm','fta','player_name','is_pretip'])
 p=p[p.date>='2025-10-01'].reset_index(drop=True)
 AUDIT['nba_pid_names_is_pretip']={str(k):int(v) for k,v in p.is_pretip.value_counts(dropna=False).items()}
 # This file contains both pregame and actual records only if is_pretip varies.
 # Use it solely as historical prior-date data; exclude rows explicitly marked pregame if both kinds exist.
 if set(p.is_pretip.dropna().unique())>={0,1}:
  p=p[p.is_pretip==0].reset_index(drop=True)
 p2=frame('NBA',p.pid,p.date,p.team,p.player_name,mins=p['min'],starter=p.starter,pf=p.pf,PTS=p.pts,REB=p.reb,AST=p.ast,
   **{'3PM':p.tpm},STL=p.stl,BLK=p.blk,usage=p.fga+.44*p.fta+p.tov)
 p2['priority']=2
 del p
 raw=[]
 with gzip.open(find('afl19_raw_boxes.jsonl.gz'),'rt') as f:
  for line in f:
   z=json.loads(line)
   assert z['date']<=MAX
   raw.append(z)
 raw=pd.DataFrame(raw)
 r=raw[raw.sport=='NBA'].reset_index(drop=True)
 nba3=frame('NBA',r.pid,r.date,r.team,r.name,mins=r.mins,starter=r.starter,pf=r.pf,PTS=r.PTS,REB=r.REB,AST=r.AST,
   **{'3PM':r.threes},STL=r.STL,BLK=r.BLK,usage=num(r.fga)+.44*num(r.fta)+num(r.tov))
 nba3['priority']=3
 nba=pd.concat([nba,p2,nba3],ignore_index=True)
 nba['key']=nba.name.map(full)
 nba=nba[nba.key.ne('')].copy()
 nba['PRA']=nba.PTS+nba.REB+nba.AST

 n=read('fs_nhl_dataset.parquet','date',['gid','pid','name','team','date','season','cur_toi','y_goals','y_assists','y_points','y_sog','pos'])
 n=n[n.date>='2025-10-01'].reset_index(drop=True)
 nhl=frame('NHL',n.pid,n.date,n.team,n.name,mins=n.cur_toi,Goals=n.y_goals,AST=n.y_assists,**{'NHL Points':n.y_points},SOG=n.y_sog)
 nhl['priority']=1
 del n
 ex=read('nhl_pid_names.parquet','date',['pid','player','date'])
 ex=ex[ex.player.fillna('').ne('')].drop_duplicates(['pid','player'])
 nhl_names=collections.defaultdict(set)
 for pid,name in ex[['pid','player']].itertuples(index=False):nhl_names[str(pid)].add(name)
 del ex
 r=raw[raw.sport=='NHL'].reset_index(drop=True)
 nhl2=frame('NHL',r.pid,r.date,r.team,r.name,mins=r.mins,Goals=r.Goals,AST=r.AST,**{'NHL Points':r.NHLPoints},SOG=r.SOG)
 nhl2['priority']=3
 nhl=pd.concat([nhl,nhl2],ignore_index=True)
 nhl['key']=nhl.pid.astype(str)

 games={}
 with open(find('nfl_games.csv'),newline='') as f:
  for g in csv.DictReader(f):
   dt=g.get('gameday','')
   if dt and '2026-08-01'<=dt<=MAX and g.get('season')=='2026':
    games[g['game_id']]=dict(date=dt,home=canon('NFL',g['home_team']),away=canon('NFL',g['away_team']))
 w=[]
 with open(find('nfl_week_2026.csv'),newline='') as f:
  for a in csv.DictReader(f):
   g=games.get(a.get('game_id'))
   if not g:continue
   w.append(dict(pid=a['player_id'],date=g['date'],team=canon('NFL',a['team']),name=a['player_display_name'],gid=a['game_id'],
    Passing=fv(a['passing_yards']),Rushing=fv(a['rushing_yards']),Receiving=fv(a['receiving_yards']),Receptions=fv(a['receptions']),
    PassTD=fv(a['passing_tds']),TD=sum(0 if not np.isfinite(fv(a[k])) else fv(a[k]) for k in ['rushing_tds','receiving_tds']),
    usage=sum(0 if not np.isfinite(fv(a[k])) else fv(a[k]) for k in ['targets','carries','attempts'])))
 w=pd.DataFrame(w);w['key']=w.name.map(full)
 sn=[]
 with open(find('snap_counts_2026.csv'),newline='') as f:
  for a in csv.DictReader(f):
   g=games.get(a.get('game_id'))
   if not g:continue
   sn.append(dict(gid=a['game_id'],date=g['date'],team=canon('NFL',a['team']),name=a['player'],key=full(a['player']),
      snaps=fv(a['offense_snaps']),snap_pct=fv(a['offense_pct'])))
 sn=pd.DataFrame(sn).drop_duplicates(['gid','team','key'])
 nfl=w.drop_duplicates(['gid','key']).merge(sn.drop(columns=['date','name']),on=['gid','team','key'],how='outer',suffixes=('','_s'))
 # Outer merge can leave snap-only players without dates/names; restore from snap table.
 miss=nfl.date.isna()
 if miss.any():
  sm=sn.set_index(['gid','team','key'])
  for i in nfl.index[miss]:
   a=sm.loc[(nfl.at[i,'gid'],nfl.at[i,'team'],nfl.at[i,'key'])]
   nfl.at[i,'date']=a['date'];nfl.at[i,'name']=a['name']
 nfl=nfl[nfl.date.notna()&nfl.key.fillna('').ne('')].copy()
 nfl=nfl[nfl.pid.notna()|(nfl.snaps.fillna(0)>0)].copy()
 nfl['sport']='NFL'
 nfl['mins']=nfl.snap_pct*100
 nfl['starter']=np.where(nfl.snap_pct.notna(),(nfl.snap_pct>=.5).astype(float),np.nan)
 nfl['RushRec']=nfl.Rushing.fillna(0)+nfl.Receiving.fillna(0)
 nfl.loc[nfl.pid.isna(),['RushRec']]=np.nan
 nfl['priority']=1
 H={'NBA':nba,'NHL':nhl,'NFL':nfl}

 teams=collections.defaultdict(set)
 for sp,h in H.items():
  h=h[h.date<=MAX].copy()
  h=h.sort_values(['key','date','priority'],kind='stable')
  # Combine duplicate records for the same player/date, preferring higher-priority nonmissing values.
  dup=h.duplicated(['key','date'],keep=False)
  if dup.any():
   base=h[~dup]
   dd=h[dup].copy()
   # Reverse order so the highest-priority non-null value is selected.
   dd=dd.iloc[::-1]
   merged=dd.groupby(['key','date'],sort=False,as_index=False).first()
   h=pd.concat([base,merged],ignore_index=True)
  h=h.sort_values(['date','key'],kind='stable').reset_index(drop=True)
  for c in STATS+['mins','starter','pf','usage']:
   if c not in h:h[c]=np.nan
   h[c]=pd.to_numeric(h[c],errors='coerce')
  H[sp]=h
  for tm,dt in h[['team','date']].drop_duplicates().itertuples(index=False):
   if sp!='NFL' and tm:teams[(sp,tm)].add(dt)
 for g in games.values():
  teams[('NFL',g['home'])].add(g['date']);teams[('NFL',g['away'])].add(g['date'])
 bt=read('box_team.parquet','date_et',['team','date_et'])
 for tm,dt in bt[['team','date_et']].itertuples(index=False):
  if dt>='2025-10-01':teams[('NBA',canon('NBA',tm))].add(dt)
 return H,{k:np.array(sorted(v),dtype=object) for k,v in teams.items()},nhl_names

def season(sp,d):
 y=int(d[:4]);m=int(d[5:7])
 return y if m>=8 else y-1

def build_index(H,nhl_names):
 P={};idx={}
 for sp,h in H.items():
  P[sp]={};idx[sp]=collections.defaultdict(set)
  for key,g in h.groupby('key',sort=False):
   g=g.sort_values('date',kind='stable')
   played=g.mins.fillna(0).to_numpy(float)>0
   if sp=='NFL':
    played=played|(g.mins.isna().to_numpy()&g.pid.notna().to_numpy())
   gp=g.loc[played].reset_index(drop=True)
   if not len(gp):continue
   arr={'date':gp.date.to_numpy(str),'team':gp.team.to_numpy(str)}
   for c in STATS+['mins','starter','pf','usage']:arr[c]=gp[c].to_numpy(float)
   names=set(x for x in g.name.dropna().unique() if isinstance(x,str))
   if sp=='NHL':names|=nhl_names.get(str(key),set())
   arr['names']=sorted(names)
   P[sp][key]=arr
   for tm in set(arr['team']):
    for nm in names:
     idx[sp][(tm,'full',full(nm))].add(key)
     for s in shorts(nm):idx[sp][(tm,'short',s)].add(key)
 return P,idx

def family_of(r):
 if r['leg_type'] not in ('player_yes','player_no'):return str(r['family'])
 sp=str(r['sport']);s=str(r['ticker']).split('-')[0].upper()
 if s.startswith('KX'):s=s[2:]
 if s.startswith(sp):s=s[len(sp):]
 s=s.replace('PROT','')
 m={'3PT':'3PM','PTS':'PTS','REB':'REB','AST':'AST','SOG':'SOG','GOAL':'Goals','GOALS':'Goals','PASSYDS':'Passing',
 'RSHYDS':'Rushing','RUSHYDS':'Rushing','RECYDS':'Receiving','PRA':'PRA','REC':'Receptions','RECS':'Receptions',
 'PASSTDS':'PassTD','PASSTD':'PassTD','RRYDS':'RushRec','STL':'STL','BLK':'BLK','TD':'TD','ANYTD':'TD'}
 if s in m:
  if sp=='NHL' and s=='PTS':return 'NHL Points'
  return m[s]
 return str(r['family'])

def main():
 B=read('board16.parquet','game_date');L=read('ticket_legs16.parquet','game_date')
 T=read('tickets16.parquet','date_max');W=read('forward_tickets.parquet','game_date')
 O=read('ticket_legs_original.parquet','game_date')
 assert len(T)==574 and len(W)==265
 H,teams,nhl_names=load_history()
 print('history loaded',{sp:len(h) for sp,h in H.items()},flush=True)
 P,idx=build_index(H,nhl_names)
 AUDIT['history']={sp:dict(rows=len(h),players=len(P[sp]),min_date=str(h.date.min()),max_date=str(h.date.max()),
   fouls_rows=int(h.pf.notna().sum())) for sp,h in H.items()}
 del H;gc.collect()

 # Receipt metadata captured at placement.
 receipts=collections.defaultdict(list)
 with gzip.open(find('afl19_receipts.jsonl.gz'),'rt') as f:
  for line in f:
   z=json.loads(line);assert z['game_date']<=MAX
   for cid in z['ids']:receipts[(cid,z['ticker'],z['side'])].append(z)

 L['combo']=L.combo.astype(str);T['combo']=T.combo.astype(str)
 O['combo']=O.combo.astype(str)
 O=O.drop_duplicates(['combo','market_ticker','side'])
 om={(r.combo,str(r.market_ticker),str(r.side).lower()):r for r in O.itertuples()}

 # Causal supplemental quotes for ticket bid/ask spreads.
 quotes=collections.defaultdict(list)
 def addquotes(d,tc,name):
  if d is None or not len(d):return
  tt=pd.to_datetime(d[tc],utc=True,errors='coerce',format='mixed') if not pd.api.types.is_numeric_dtype(d[tc]) else None
  tv=((tt-pd.Timestamp('1970-01-01',tz='UTC')).dt.total_seconds().to_numpy(float) if tt is not None else pd.to_numeric(d[tc],errors='coerce').to_numpy(float))
  for tk,sd,t,a,b in zip(d.ticker,d.side,tv,d.ask,d.bid):
   a=fv(a);b=fv(b)
   if np.isfinite(t) and t<CUT and np.isfinite(a) and np.isfinite(b) and 0<=b<=a<=1:
    quotes[(str(tk),str(sd).lower())].append((float(t),a,b,name))
 C=read('contracts.parquet','game_date')
 Q=pd.read_parquet(find('quote_events.parquet'),columns=['cid','t','bid','ask','src'])
 Q=Q[Q.src.isin([0,2,3,4,5])].copy()
 wanted=set(L.ticker.astype(str))
 def unprot(t):
  p=str(t).split('-');p[0]=p[0].replace('PROT','');return '-'.join(p)
 wanted|= {unprot(t) for t in wanted}
 C=C[C.ticker.astype(str).isin(wanted)]
 Q=Q.merge(C[['cid','ticker','side']].drop_duplicates('cid'),on='cid',how='inner')
 Q['ask']=Q['ask']/10000.;Q['bid']=Q['bid']/10000.
 addquotes(Q,'t','quote_events');del Q,C;gc.collect()
 PF=read('player_features.parquet','game_date')
 addquotes(PF,'quote_ts','player_features')
 addquotes(B,'t','board')
 for k in quotes:quotes[k].sort(key=lambda x:x[0])

 injmap=collections.defaultdict(list)
 for r in PF[PF.injury_status.notna()].itertuples():
  t=ts(str(r.quote_ts))
  if np.isfinite(t):
   parts=str(r.ticker).split('-')
   if len(parts)>=3:injmap[(str(r.sport),str(r.game_key),parts[2])].append((t,str(r.injury_status)))
 for k in injmap:injmap[k].sort()

 team_sets={sp:sorted({tm for s,tm in teams if s==sp}) for sp in P.keys()}
 split_cache={}
 def split(sp,gk):
  key=(sp,gk)
  if key in split_cache:return split_cache[key]
  game=str(gk).split(':',1)[-1]
  x=re.sub(r'^\d\d[A-Z]{3}\d\d','',game);x=re.sub(r'^\d{4}','',x)
  vs={}
  for tm in team_sets.get(sp,[]):
   for v in variants(sp,tm):vs[v]=tm
  out=(None,None)
  for i in range(2,len(x)-1):
   if x[:i] in vs and x[i:] in vs:out=(vs[x[:i]],vs[x[i:]]);break
  split_cache[key]=out
  return out

 def daynum(d):return datetime.strptime(d,'%Y-%m-%d').toordinal()
 pcache={}
 def player_features(sp,gk,dt,code,pname=''):
  key=(sp,gk,dt,code,pname)
  if key in pcache:return pcache[key]
  out={}
  if sp not in P:return out
  aw,ho=split(sp,gk)
  cand=[]
  for tm in [aw,ho]:
   if tm:
    for v in variants(sp,tm):
     if code.startswith(v):cand.append((len(v),tm,code[len(v):]))
  cand.sort(reverse=True)
  chosen=None;team=None
  for _,tm,rest in cand:
   if team is None:team=tm
   ck=re.sub(r'\d+$','',rest).lower()
   opts=[]
   if pname:opts += [('full',full(pname))]+[('short',s) for s in shorts(pname)]
   opts += [('short',ck),('full',ck)]
   for kind,val in opts:
    if not val:continue
    valid=[]
    for q in idx[sp].get((tm,kind,val),set()):
     p=P[sp][q];j=int(np.searchsorted(p['date'],dt,side='left'))
     if j>0 and p['team'][j-1]==tm:valid.append((q,j))
    if len(valid)==1:
     chosen=valid[0];team=tm;break
   if chosen:break
  if team:
   td=teams.get((sp,team),np.array([],dtype=object))
   k=int(np.searchsorted(td,dt,side='left'))
   prev=[daynum(dt)-daynum(str(x)) for x in td[max(0,k-8):k]]
   # Scheduled team games: current game plus prior games in the rolling window.
   out.update(player_team=team,is_away=float(team==aw),
     back_to_back=float(1 in prev),
     three_in_four=float(1+sum(1 for x in prev if 1<=x<=3)>=3),
     four_in_six=float(1+sum(1 for x in prev if 1<=x<=5)>=4))
   out['away_b2b']=float(out['back_to_back']==1 and team==aw)
  if chosen:
   q,j=chosen;p=P[sp][q]
   # Restrict to current season when at least three current-season games exist.
   ss=season(sp,dt)
   first=j
   while first>0 and season(sp,str(p['date'][first-1]))==ss:first-=1
   start=first if j-first>=3 else max(0,j-20)
   if j-first<3 and first>0:
    # Do not bridge more than one previous season.
    start=max(start,0)
   a=max(start,j-20)
   hist=slice(max(start,j-10),j)
   m20=p['mins'][a:j];m10=p['mins'][hist];m5=p['mins'][max(start,j-5):j]
   hd=str(p['date'][j-1]);assert hd<dt
   mu=mean(m10)
   finite=m10[np.isfinite(m10)]
   low={'NBA':20.,'NHL':12.,'NFL':40.}[sp]
   out.update(history_date=hd,hist_player=p['names'][0] if p['names'] else q,n_prior=float(j-start),
    min_minutes_last_5=float(np.nanmin(m5)) if np.isfinite(m5).any() else np.nan,
    minutes_mean_last_10=mu,
    minutes_cv_last_10=float(np.std(finite)/mu) if len(finite)>1 and mu>0 else np.nan,
    minutes_delta_5_vs_20=mean(m5)-mean(m20),
    starter_rate_last_10=mean(p['starter'][hist]),
    low_minute_games_last_10=float(np.sum(finite<low)) if len(finite) else np.nan,
    history_staleness_days=float(daynum(dt)-daynum(hd)))
   if sp=='NHL':
    # NHL has no starter field; use prior-10 average TOI >=14 minutes as a regular-role proxy.
    out['starter_rate_last_10']=float(np.mean(finite>=14)) if len(finite) else np.nan
   pf=p['pf'][hist];mm=p['mins'][hist];ok=np.isfinite(pf)&np.isfinite(mm)
   out['pf_per_36_last_10']=float(36*pf[ok].sum()/mm[ok].sum()) if ok.any() and mm[ok].sum()>0 else np.nan
   us=p['usage'][a:j]
   out['usage_delta_5_vs_20']=mean(us[-5:])-mean(us)
   # Missed-game proxy: team played a prior game absent from this player's played history.
   td=teams.get((sp,team),np.array([],dtype=object))
   k=int(np.searchsorted(td,dt,side='left'))
   played=set(map(str,p['date'][:j]))
   firstdate=str(p['date'][first]) if first<j else str(p['date'][0])
   seq=[str(x) for x in td[:k] if str(x)>=firstdate and season(sp,str(x))==ss]
   # Count appearances since the most recent missed team game.
   count=0;found=False
   for x in reversed(seq[-40:]):
    if x not in played:
     found=True;break
    count+=1
   if found:out['games_since_missed_game']=float(count+1)
   else:out['games_since_missed_game']=99.
   last10=seq[-10:]
   out['missed_team_games_last_10']=float(sum(x not in played for x in last10)) if last10 else np.nan
   out['_p']=(sp,q,max(start,j-10),j)
  pcache[key]=out
  return out

 def injury_flag(s):
  if not isinstance(s,str) or not s:return np.nan
  sl=s.lower().replace('not listed','')
  return float(any(re.search(r'\b'+b+r'\b',sl) for b in ['questionable','doubtful','out','gtd','game time decision','day-to-day','injured','injury']))

 def enrich(D,board):
  rows=[]
  for r in D.to_dict('records'):
   sp=str(r['sport']);tk=str(r['ticker']);sd=str(r['side']).lower();dt=str(r['game_date'])
   t=fv(r.get('t'));tip=fv(r.get('tipoff'))
   o={};pname=''
   if board:
    bid=fv(r.get('bid'));ask=fv(r.get('ask'))
    o['bid_ask_spread']=ask-bid if np.isfinite(bid) and np.isfinite(ask) else np.nan
    o['spread_source']='board' if np.isfinite(o['bid_ask_spread']) else 'missing'
    o['in_game']=False;o['timing_unknown']=False
   else:
    c=str(r['combo']);orig=om.get((c,tk,sd))
    ingame=False
    if np.isfinite(t) and np.isfinite(tip) and t>=tip:ingame=True
    if orig is not None:
     if str(orig.timing)=='in_game':ingame=True
     for fld in ['placed_in_game','leg_live_placement']:
      v=getattr(orig,fld,None)
      if v is not None and not pd.isna(v) and bool(v):ingame=True
    rec=receipts.get((c,tk,sd),[])
    spread=np.nan;source='missing'
    for z in rec:
     if z.get('player') and isinstance(z['player'],str):pname=z['player']
     elif z.get('name') and isinstance(z['name'],str) and not pname:pname=z['name']
     if z.get('live') is True or z.get('is_live') is True:ingame=True
     qt=ts(z.get('quote_ts') or z.get('ts_quote'))
     if np.isfinite(qt) and (qt>=CUT or (np.isfinite(t) and qt>t+1)):continue
     a=fv(z.get('side_ask'));a=a if np.isfinite(a) else fv(z.get('ask'))
     b=fv(z.get('side_bid'))
     if not np.isfinite(b):
      # Generic bid is usable only when the paired generic ask matches the side ask.
      ga=fv(z.get('ask'))
      if np.isfinite(ga) and np.isfinite(a) and abs(ga-a)<1e-6:b=fv(z.get('bid'))
     ss=fv(z.get('side_spread'))
     if np.isfinite(a) and np.isfinite(b) and 0<=b<=a<=1:
      spread=a-b;source='receipt'
     elif np.isfinite(ss) and 0<=ss<=1:
      spread=ss;source='receipt'
     elif not np.isfinite(spread):
      ya=fv(z.get('yes_ask_at_place'));yb=fv(z.get('yes_bid_at_place'))
      if np.isfinite(ya) and np.isfinite(yb) and 0<=yb<=ya<=1:spread=ya-yb;source='receipt'
     inj=next((z.get(k) for k in ['injury_status','injury_at_entry','espn_status','injury'] if isinstance(z.get(k),str)),None)
     if inj is not None:o['injury_listed']=injury_flag(inj)
     if spread==spread and source=='receipt':break
    if not np.isfinite(spread) and np.isfinite(t):
     for key,src in [((tk,sd),'prior_quote'),((unprot(tk),sd),'prior_quote_unprotected_equivalent')]:
      qs=quotes.get(key,[])
      if not qs:continue
      arr=[q[0] for q in qs]
      j=int(np.searchsorted(arr,t,side='right')-1)
      if j>=0:
       q=qs[j]
       # Avoid very stale fallback quotes.
       if t-q[0]<=24*3600:
        spread=q[1]-q[2];source=src;break
    o.update(bid_ask_spread=spread,spread_source=source,in_game=bool(ingame),
      timing_unknown=bool(not ingame and not bool(r.get('pregame'))))
   isprop=r['leg_type'] in ('player_yes','player_no')
   fam=family_of(r);o['stat_family']=fam
   if isprop:
    parts=tk.split('-');code=parts[2] if len(parts)>=3 else str(r.get('player') or '')
    # For a ticket placed on an earlier calendar day, use only history before the placement day.
    fdt=dt
    if np.isfinite(t):
     pd_et=datetime.fromtimestamp(t,ZoneInfo('America/New_York')).strftime('%Y-%m-%d')
     if pd_et<dt:fdt=pd_et
    pf=dict(player_features(sp,str(r['game_key']),fdt,code,pname))
    ref=pf.pop('_p',None);o.update(pf)
    line=np.nan
    if len(parts)>=4:
     line=fv(parts[-1])
    o['prop_threshold']=line
    if ref is not None and fam in STATS and np.isfinite(line):
     s0,q,a,j=ref
     vals=P[s0][q][fam][a:j];vals=vals[np.isfinite(vals)]
     if len(vals):
      p10=float(np.quantile(vals,.10));p90=float(np.quantile(vals,.90))
      # Kalshi suffix is the integer threshold: YES wins at stat >= threshold.
      hits=(vals>=line-1e-9) if sd=='yes' else (vals<line-1e-9)
      rate=float(hits.mean())
      o.update(player_p10_last_10g=p10,player_p90_last_10g=p90,
       stat_threshold_vs_p10_floor=float(line/p10) if p10>0 else (float(line/.5) if line>0 else 0.),
       p10_zero=float(p10<=0),prior_10g_hit_rate=rate,prior_10g_misses=float((~hits).sum()),
       prior_stat_games=float(len(vals)),floor_gap=fv(r.get('ask'))-rate,
       stat_mean_last_10=float(vals.mean()))
    if 'injury_listed' not in o and np.isfinite(t):
     arr=injmap.get((sp,str(r['game_key']),code),[])
     prior=[x for x in arr if x[0]<t]
     if prior:o['injury_listed']=injury_flag(prior[-1][1])
   rows.append(o)
  E=pd.DataFrame(rows)
  D=D.reset_index(drop=True)
  overlap=[c for c in E.columns if c in D.columns]
  if overlap:D=D.drop(columns=overlap)
  Z=pd.concat([D,E],axis=1)
  ok=Z.history_date.notna()
  assert (Z.loc[ok,'history_date'].astype(str)<Z.loc[ok,'game_date'].astype(str)).all()
  return Z

 B['pregame']=True
 B=enrich(B,True);print('board enriched',len(B),flush=True)
 L=enrich(L,False);print('tickets enriched',len(L),flush=True)

 # Drop unused columns to keep uploads compact.
 drop=['price','clv','result']
 B=B.drop(columns=[c for c in drop if c in B]);L=L.drop(columns=[c for c in drop if c in L])
 def save(d,n):
  d=d.copy()
  for c in ['game_date','date_min','date_max','history_date','slate_date_ticket']:
   if c in d:
    v=d[c].dropna().astype(str).str[:10]
    bad=int((v>='2026-12-27').sum());assert bad==0,(n,c,bad)
    AUDIT['checks'][n+':'+c]=dict(rows=len(d),max=str(v.max()) if len(v) else None,rows_ge_2026_12_27=bad)
  if 'sport' in d:assert set(d.sport.dropna())<=set(CORE),(n,set(d.sport.dropna()))
  for c in d:
   if d[c].dtype==object:
    nn=d[c].dropna()
    if len(nn) and len(set(type(x).__name__ for x in nn))>1:
     d[c]=d[c].map(lambda x:None if pd.isna(x) else str(x))
  d.to_parquet(OUT/n,index=False,compression='zstd')
  print('saved',n,len(d),(OUT/n).stat().st_size,flush=True)
 save(B,'board19.parquet');save(L,'ticket_legs19.parquet');save(T,'tickets19.parquet');save(W,'forward_tickets.parquet')
 cov={}
 for name,D in [('board',B),('tickets',L),('dec26',L[L.game_date==MAX])]:
  pp=D[D.leg_type.isin(['player_yes','player_no'])&(D.ask>=.8-1e-12)]
  cov[name]={sp:dict(legs=len(g),history=int(g.history_date.notna().sum()),stats=int(g.prior_10g_hit_rate.notna().sum()),
    fouls=int(g.pf_per_36_last_10.notna().sum()),bid_ask=int(g.bid_ask_spread.notna().sum())) for sp,g in pp.groupby('sport')}
 AUDIT['coverage']=cov
 AUDIT['ticket_spread_sources']={str(k):int(v) for k,v in L.spread_source.value_counts().items()}
 (OUT/'stage_audit.json').write_text(json.dumps(AUDIT,indent=2,default=str))
 print(json.dumps(cov),flush=True)

if __name__=='__main__':main()
