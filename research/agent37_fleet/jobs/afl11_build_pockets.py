#!/usr/bin/env python3
"""AFL-11 Track 2 staging."""
import sys,json,re,csv,math,collections,unicodedata
from pathlib import Path
import numpy as np,pandas as pd
sys.path.insert(0,str(Path(__file__).parent))
import afl8_build_inputs as a
from afl7_build_spreads import ALIAS,canon
R=a.ROOT;F=a.F;MAXD=a.MAXD;OUT=F/'jobs/afl11_inputs';TMP=Path('/tmp/afl11_stage')
meta=json.load(open(OUT/'inputs_meta.json'))
TM=json.load(open(a.safe(F/'jobs/afl7_inputs/team_mapping.json')))['afl4_team_map']

def words(s):
 if not isinstance(s,str):return []
 s=unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower()
 return [w for w in re.sub('[^a-z ]',' ',s).split() if w not in ('jr','sr','ii','iii','iv')]
def full(s):return ''.join(words(s))
def short(s):
 w=words(s)
 if len(w)<2:return ''.join(w)
 return w[0][0]+w[-1]
def ts(s):return pd.to_datetime(s,utc=True,errors='coerce',format='mixed')
def imp(o):
 o=pd.to_numeric(o,errors='coerce').to_numpy(float)
 with np.errstate(all='ignore'):return np.where(o<0,-o/(-o+100),100/(o+100))
def aliases(sp,c):
 c=canon(sp,c)
 return {c}|{k for k,v in ALIAS.get(sp,{}).items() if v==c}
def teamcode(sp,name):
 c=TM.get(sp,{}).get(name)
 return canon(sp,c) if c else None
def matchgame(sp,game,h,aw):
 z=game[7:]
 z=re.sub(r'^\d{4}(?=[A-Z])','',z)
 return any(z==x+y for x in aliases(sp,aw) for y in aliases(sp,h))
def save(d,name):
 if 'game_date' in d:
  d=d[d.game_date.notna()&(d.game_date.astype(str)<=MAXD)].copy()
  assert (d.game_date.astype(str)<=MAXD).all()
 d.to_parquet(OUT/name,index=False,compression='zstd')
 print(name,d.shape,flush=True)

def num(d,cols):
 for c in cols:d[c]=pd.to_numeric(d[c],errors='coerce')
 return d

def main():
 # NFL schedules and weekly player results.
 G=[]
 with a.safe(R/'data/raw/nfl_games.csv').open() as f:
  for r in csv.DictReader(f):
   if not r['gameday'] or r['gameday']>MAXD:continue
   G.append({k:r[k] for k in ['game_id','season','game_type','week','gameday','away_team','home_team','away_score','home_score','away_moneyline','home_moneyline','spread_line','total_line','roof']})
 G=pd.DataFrame(G)
 G=num(G,['season','week','away_score','home_score','away_moneyline','home_moneyline','spread_line','total_line'])
 G['home_team']=G.home_team.map(lambda x:canon('NFL',x));G['away_team']=G.away_team.map(lambda x:canon('NFL',x))
 gd=G.set_index('game_id').to_dict('index')
 W=[]
 for y in range(2020,2027):
  with a.safe(R/f'data/raw/nfl_week_{y}.csv').open() as f:
   for r in csv.DictReader(f):
    g=gd.get(r['game_id'])
    if not g:continue
    if r.get('position')!='QB':continue
    W.append(dict(pid=r['player_id'],name=r['player_display_name'],season=y,game_id=r['game_id'],game_date=g['gameday'],
      team=canon('NFL',r['team']),opp=canon('NFL',r['opponent_team']),attempts=r['attempts'],passing_yards=r['passing_yards']))
 H=num(pd.DataFrame(W),['attempts','passing_yards'])
 H=H[H.passing_yards.notna()].sort_values(['game_date','pid']).drop_duplicates(['pid','game_id']).reset_index(drop=True)
 # Prior-only features within the same season.
 hist=collections.defaultdict(list);teamhist=collections.defaultdict(list)
 rows=[]
 for dt,day in H.groupby('game_date',sort=True):
  for r in day.to_dict('records'):
   k=(r['season'],r['pid']);prev=hist[k][-10:]
   r['n_prior']=len(prev)
   r['prior_mean']=float(np.mean([x[0] for x in prev])) if prev else np.nan
   r['prior_sd']=float(np.std([x[0] for x in prev],ddof=1)) if len(prev)>1 else np.nan
   r['prior_attempts']=float(np.mean([x[1] for x in prev])) if prev else np.nan
   r['history_date']=prev[-1][2] if prev else None
   tp=teamhist[(r['season'],r['team'])]
   r['pregame_primary_qb']=bool(tp and tp[-1]==r['pid'])
   g=gd[r['game_id']]
   home=r['team']==g['home_team']
   r['team_spread']=(-g['spread_line'] if home else g['spread_line'])
   r['total_line']=g['total_line']
   r['team_implied']=g['total_line']/2-r['team_spread']/2
   r['is_home']=int(home)
   rows.append(r)
  # Update only after the whole date.
  for r in day.to_dict('records'):
   hist[(r['season'],r['pid'])].append((r['passing_yards'],r['attempts'] if pd.notna(r['attempts']) else 0,dt))
  for (season,team),z in day.groupby(['season','team']):
   z=z.sort_values('attempts',ascending=False)
   teamhist[(season,team)].append(z.iloc[0].pid)
 H=pd.DataFrame(rows);H['sport']='NFL'
 assert (H.loc[H.history_date.notna(),'history_date']<H.loc[H.history_date.notna(),'game_date']).all()
 save(H,'hist_nfl_passing.parquet')

 # NFL game-level historical sportsbook context.
 GG=G[(G.season>=2010)&G.home_score.notna()].copy()
 GG['game_date']=GG.gameday;GG['sport']='NFL'
 ph=imp(GG.home_moneyline);pa=imp(GG.away_moneyline)
 GG['home_ml_fair']=ph/(ph+pa)
 save(GG,'hist_nfl_games.parquet')

 # NHL games and moneyline consensus.
 N={}
 for fn in ['feat.jsonl','g_hist.jsonl','g_2026.jsonl']:
  with a.safe(F/'jobs/afl2_inputs/track_b_nhl'/fn).open() as f:
   for l in f:
    m=re.search(r'"d"\s*:\s*"(\d{4}-\d{2}-\d{2})"',l)
    if not m or m.group(1)>MAXD:continue
    r=json.loads(l)
    if r.get('hg') is None or r.get('ag') is None:continue
    N[str(r['gid'])]=dict(gid=str(r['gid']),game_date=m.group(1),season=int(r['s']),home=canon('NHL',r['h']),away=canon('NHL',r['a']),hg=float(r['hg']),ag=float(r['ag']))
 N=pd.DataFrame(N.values())
 X=pd.read_parquet(a.safe(R/'research/freebuff_runs/ext007_work/nhl_feat.parquet'),columns=['gid','date_et','team','home','close_p_ml','opp_close_p_ml','close_tot'],filters=[('date_et','<=',MAXD)])
 X['gid']=X.gid.astype(str)
 print('NHL close sample',X.drop_duplicates(['gid','team']).head(6).to_dict('records'))
 X=X.groupby(['gid','team'],as_index=False)[['close_p_ml','opp_close_p_ml','close_tot']].median()
 rows=[]
 xm={(r.gid,canon('NHL',r.team)):r for r in X.itertuples()}
 for r in N.itertuples():
  for team,opp,gf,ga,home in [(r.home,r.away,r.hg,r.ag,1),(r.away,r.home,r.ag,r.hg,0)]:
   x=xm.get((r.gid,team))
   rows.append(dict(gid=r.gid,game_key='NHL:'+r.gid,game_date=r.game_date,season=r.season,sport='NHL',team=team,opp=opp,
    margin=gf-ga,is_home=home,close_p_ml=float(x.close_p_ml) if x is not None else np.nan,
    opp_close_p_ml=float(x.opp_close_p_ml) if x is not None else np.nan,close_tot=float(x.close_tot) if x is not None else np.nan))
 NH=pd.DataFrame(rows)
 # The source stores the home team's closing moneyline probability on both rows.
 NH['close_p_ml']=np.where(NH.is_home==1,NH.close_p_ml,1-NH.close_p_ml)
 NH['opp_close_p_ml']=1-NH.close_p_ml
 save(NH,'hist_nhl_spreads.parquet')

 # Exact AFL-10 pockets.
 D=pd.read_parquet(a.safe(F/'jobs/afl10_inputs/favorites.parquet'),filters=[('game_date','<=',MAXD)])
 fw={}
 for sp in ['NFL','NHL']:
  ds=sorted(D.loc[D.sport==sp,'game_date'].unique())
  initial=max(5,int(math.ceil(len(ds)*.25)))
  fw[sp]=ds[initial] if initial<len(ds) else '9999'
 W=D[(((D.sport=='NFL')&(D.family=='Passing')&(D.side=='yes'))|((D.sport=='NHL')&(D.family=='Spread')&(D.side=='no')))&(D.ask>=.85-1e-9)&(D.ask<.90-1e-9)].copy()
 W['liquid']=W.bid_ask_spread<=.020001
 W['is_forward']=[d>=fw[s] for s,d in zip(W.sport,W.game_date)]
 W['afl10_primary']=[bool(l and f and (s=='NFL' or m<=90)) for l,f,s,m in zip(W.liquid,W.is_forward,W.sport,W.minutes_to_tip)]
 print('primary',W.groupby('sport').afl10_primary.sum().to_dict(),fw)

 C=pd.read_parquet(a.safe(F/'jobs/afl10_inputs/crossbook.parquet'),filters=[('game_date','<=',MAXD)])
 C=C[C.ticker.isin(W.ticker)&C.side.eq('no')].copy()

 # NFL passing sportsbook prices.
 P=pd.read_parquet(a.safe(R/'research/runpod_gpu/batch12_build/data/sharp_event_odds.parquet'),
   filters=[('sport','=','nfl'),('market','in',['player_pass_yds','player_pass_yds_alternate'])])
 P['ct']=ts(P.commence_time);P['st']=ts(P.snapshot_ts)
 P['game_date']=P.ct.dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
 P=P[P.game_date.notna()&(P.game_date<=MAXD)&(P.st<P.ct)].copy()
 P=P[~P.bookmaker.astype(str).str.lower().isin(['kalshi','polymarket','betfair_ex_eu','betfair_ex_uk','matchbook','smarkets'])]
 P['imp']=imp(P.price)
 P=P[np.isfinite(P.imp)&(P.imp>0)&(P.imp<1)]
 pk=['event_id','kind','ct','st','game_date','home_team','away_team','bookmaker','market','player','point']
 pv=P.pivot_table(index=pk,columns='outcome',values='imp',aggfunc='median').reset_index()
 if 'Under' not in pv:pv['Under']=np.nan
 pv['fair']=np.where(pv.Under.notna(),pv.Over/(pv.Over+pv.Under),np.nan)
 pv['home']=pv.home_team.map(lambda x:teamcode('NFL',x));pv['away']=pv.away_team.map(lambda x:teamcode('NFL',x))
 pv['sport']='NFL'
 save(pv.drop(columns=['ct']).assign(commence=pv.ct.astype(str),snapshot=pv.st.astype(str)).drop(columns='st'),'nfl_passing_sportsbook.parquet')

 # Additional Dabble board observations for NFL passing, used only as a separate benchmark.
 db=[]
 for p in sorted((R/'data/dabble_board').glob('board_*.json')):
  m=re.search(r'board_(\d{4}-\d{2}-\d{2})',p.name)
  if not m or m.group(1)>MAXD:continue
  j=json.load(open(a.safe(p)));ft=pd.Timestamp(j['fetched_at'])
  for r in j.get('rows',[]):
   if r.get('league')!='nfl' or 'pass' not in str(r.get('stat')):continue
   st=pd.Timestamp(r['start_utc']);dt=st.tz_convert('America/New_York').strftime('%Y-%m-%d')
   if dt<=MAXD and ft<st:db.append(r|{'fetched_at':j['fetched_at'],'game_date':dt})
 print('dabble nfl passing rows',len(db),collections.Counter(r['stat'] for r in db))

 # NHL sportsbook moneyline context.
 SB=[]
 for p in [TMP.parent/'afl10_stage/event_consensus.parquet',TMP.parent/'afl10_stage/snapshot_consensus.parquet']:
  if p.exists():
   x=pd.read_parquet(p)
   x=x[(x.sb_date<=MAXD)&(x.snap<x.commence)]
   SB.append(x)
 SB=pd.concat(SB,ignore_index=True) if SB else pd.DataFrame()

 out=[]
 for r in W.to_dict('records'):
  sp=r['sport'];t=r['ticker'];pp=t.split('-');game=pp[1];suf=pp[2]
  qt=pd.Timestamp(r['quote_ts']) if pd.notna(r['quote_ts']) else pd.NaT
  if qt is not pd.NaT and qt.tzinfo is None:qt=qt.tz_localize('UTC')
  rec={k:r[k] for k in ['game_date','sport','game_key','ticker','side','family','ask','bid','mid_prob','bid_ask_spread','hit','source','minutes_to_tip','quote_ts','row_id','liquid','is_forward','afl10_primary']}
  rec.update(threshold=np.nan,entity=None,team=None,opp=None,is_home=np.nan,prior_mean=np.nan,prior_sd=np.nan,prior_z=np.nan,
    prior_n=np.nan,history_date=None,prior_hit_rate=np.nan,team_spread=np.nan,total_line=np.nan,team_implied=np.nan,
    sb_close=np.nan,sb_available=np.nan,sb_close_books=0,sb_available_books=0,sb_close_ts=None,sb_available_ts=None,
    sb_onesided_implied=np.nan,sb_main_line=np.nan,sb_main_fair=np.nan,sb_interpolated=np.nan,
    actual=np.nan,actual_agrees=np.nan,sb_ml_backed=np.nan)
  if sp=='NFL':
   th=float(pp[-1]);rec['threshold']=th
   code=re.sub(r'\d+$','',suf)
   gs=[(gid,g) for gid,g in gd.items() if g['gameday']==r['game_date'] and matchgame('NFL',game,g['home_team'],g['away_team'])]
   if len(gs)==1:
    gid,g=gs[0]
    teams=sorted([g['home_team'],g['away_team']],key=len,reverse=True)
    team=None
    for tm in teams:
     for al in sorted(aliases('NFL',tm),key=len,reverse=True):
      if code.startswith(al):team=tm;break
     if team:break
    if team:
     opp=g['away_team'] if team==g['home_team'] else g['home_team']
     rec.update(team=team,opp=opp,is_home=int(team==g['home_team']))
     spread=-g['spread_line'] if team==g['home_team'] else g['spread_line']
     rec.update(team_spread=spread,total_line=g['total_line'],team_implied=g['total_line']/2-spread/2)
     pc=code[len(next(al for al in sorted(aliases('NFL',team),key=len,reverse=True) if code.startswith(al))):].lower()
     cand=H[(H.season==2026)&(H.team==team)&(H.game_date<=r['game_date'])]
     matches=cand[cand.name.map(short)==pc]
     if not len(matches):
      matches=H[(H.season==2026)&(H.game_date<=r['game_date'])]
      matches=matches[matches.name.map(short)==pc]
     if len(matches):
      pid=matches.sort_values('game_date').iloc[-1].pid
      ph=H[(H.pid==pid)&(H.season==2026)]
      rec['entity']=ph.iloc[0]['name']
      prev=ph[ph.game_date<r['game_date']].tail(10)
      if len(prev):
       rec.update(prior_mean=float(prev.passing_yards.mean()),prior_sd=float(prev.passing_yards.std()) if len(prev)>1 else np.nan,
         prior_n=len(prev),history_date=str(prev.game_date.max()),prior_hit_rate=float((prev.passing_yards>=th).mean()))
       if len(prev)>1 and prev.passing_yards.std()>0:rec['prior_z']=(rec['prior_mean']-(th-.5))/prev.passing_yards.std()
      cur=ph[ph.game_id==gid]
      if len(cur):
       rec['actual']=float(cur.iloc[0].passing_yards);rec['actual_agrees']=int(int(rec['actual']>=th)==int(r['hit']))
     if rec['entity']:
      z=pv[(pv.game_date==r['game_date'])&(pv.player.map(full)==full(rec['entity']))].copy()
      if len(z):
       ex=z[(z.point-(th-.5)).abs()<1e-6]
       for label,zz in [('close',ex),('available',ex[ex.st<=qt] if pd.notna(qt) else ex.iloc[:0])]:
        if len(zz):
         latest=zz.st.max();zz=zz[zz.st==latest]
         fair=zz.fair.dropna()
         if len(fair):
          rec['sb_'+label]=float(fair.median());rec['sb_'+label+'_books']=int(zz.loc[fair.index,'bookmaker'].nunique())
          rec['sb_'+label+'_ts']=str(latest)
         if label=='close':rec['sb_onesided_implied']=float(zz.Over.median())
       # Main two-sided line, latest closing snapshot.
       main=z[(z.market=='player_pass_yds')&z.fair.notna()]
       if len(main):
        main=main[main.st==main.st.max()]
        rec['sb_main_line']=float(main.point.median());rec['sb_main_fair']=float(main.fair.median())
        # Approximate distributional benchmark from the main line; explicitly separate from exact de-vig.
        from scipy.stats import norm
        sd=rec['prior_sd'] if pd.notna(rec['prior_sd']) and rec['prior_sd']>20 else 70.
        sd=float(np.clip(sd,45,100))
        mu=rec['sb_main_line']+sd*norm.ppf(np.clip(rec['sb_main_fair'],.01,.99))
        rec['sb_interpolated']=float(1-norm.cdf((th-.5-mu)/sd))
  else:
   m=re.match(r'^([A-Z]+?)(\d+)$',suf)
   team=canon('NHL',m.group(1));th=float(m.group(2))-.5
   rec.update(threshold=th,team=team,entity=team)
   z=game[7:]
   for al in sorted(aliases('NHL',team),key=len,reverse=True):
    if z.startswith(al):rec.update(opp=canon('NHL',z[len(al):]),is_home=0);break
    if z.endswith(al):rec.update(opp=canon('NHL',z[:-len(al)]),is_home=1);break
   rec['entity']=f"{rec['opp']} +{th:g}"
   nh=NH[(NH.game_date==r['game_date'])&(NH.team==team)]
   if len(nh)==1:
    rec['actual']=float(nh.iloc[0].margin)
    rec['actual_agrees']=int(int(nh.iloc[0].margin<=th)==int(r['hit']))
    opp=NH[(NH.gid==nh.iloc[0].gid)&(NH.team==rec['opp'])]
    if len(opp):rec['sb_ml_backed']=float(opp.iloc[0].close_p_ml)
   prev=NH[(NH.team==rec['opp'])&(NH.game_date<r['game_date'])&(NH.season==2026)].sort_values('game_date').tail(10)
   if len(prev):
    rec.update(prior_mean=float(prev.margin.mean()),prior_sd=float(prev.margin.std()),prior_n=len(prev),
      history_date=str(prev.game_date.max()),prior_hit_rate=float((prev.margin>-th).mean()))
   c=C[(C.ticker==t)&(C.side=='no')]
   for label,bench in [('close','event_close'),('available','event_available_pregame')]:
    cc=c[c.benchmark==bench].copy()
    if label=='available' and len(cc):cc=cc[ts(cc.sb_ts)<=qt]
    if len(cc):
     # Prefer the snapshot matching AFL-10's selected Kalshi quote.
     cc['_d']=(cc.minutes_to_tip-r['minutes_to_tip']).abs()
     q=cc.sort_values('_d').iloc[0]
     rec['sb_'+label]=float(q.sb_fair);rec['sb_'+label+'_books']=int(q.n_books);rec['sb_'+label+'_ts']=str(q.sb_ts)
  out.append(rec)
 O=pd.DataFrame(out)
 for c in O:
  if O[c].dtype==object:O[c]=O[c].where(O[c].notna(),None)
  if c in ['entity','team','opp','history_date','sb_close_ts','sb_available_ts','quote_ts']:
   O[c]=O[c].astype('string')
 save(O,'pockets.parquet')
 print(O.groupby('sport')[['entity','prior_mean','sb_close','sb_available','sb_onesided_implied','sb_interpolated','actual','sb_ml_backed']].count().to_string())
 print('agreement',O.groupby('sport').actual_agrees.agg(['count','sum']).to_string())

 # fs_legs audit: retain related markets only, documenting that exact markets are absent.
 fs=pd.read_parquet(a.safe(F/'jobs/afl1_inputs/fs_legs.parquet'),columns=['sport','season','date','gid','entity','market','side','line','ask','fair','hit','price_source'],
   filters=[('date','<=',MAXD),('sport','in',['NFL','NHL'])])
 fs=fs.rename(columns={'date':'game_date','gid':'game_key'})
 fs['game_key']=fs.sport+':'+fs.game_key.astype(str)
 fs['season']=fs.season.astype(str)
 save(fs,'hist_fs_legs.parquet')
 meta['track2']={'forward_start':fw,'pocket_rows':len(O),'primary':W.groupby('sport').afl10_primary.sum().astype(int).to_dict(),
   'fs_legs_markets':sorted((fs.sport+':'+fs.market).unique().tolist()),
   'nfl_passing_sportsbook_date_range':[str(pv.game_date.min()),str(pv.game_date.max())] if len(pv) else None}
 json.dump(meta,open(OUT/'inputs_meta.json','w'),indent=2,default=str)

if __name__=='__main__':main()
