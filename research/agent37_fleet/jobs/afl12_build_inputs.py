#!/usr/bin/env python3
"""AFL-12 safe input staging. Research only."""
import os,sys,json,re,csv,shutil,hashlib,collections,math
from pathlib import Path
import numpy as np,pandas as pd,pyarrow.parquet as pq
R=Path(os.environ.get('AFL12_ROOT','/workspace/master-betting'));F=R/'research/agent37_fleet';J=F/'jobs'
A=J/'afl4_priced_inputs';B=J/'afl11_inputs';OUT=Path(os.environ.get('AFL12_OUT',str(J/'afl12_inputs')))
OUT.mkdir(exist_ok=True)
MAX='2026-12-26';CORE=['NBA','NFL','NHL','NCAAB','NCAAF','MLB']
META=OUT/'inputs_meta.json'
meta=json.load(open(META)) if META.exists() else {'version':'AFL-12','cutoff_inclusive':MAX}

def safe(p):
 p=Path(p);q=p.resolve()
 for z in [p,q]:
  s=str(z).lower()
  assert not any(x in s for x in ['.db','.sqlite','-wal','-shm','api_key',':8787']),z
 assert q.suffix in ['.parquet','.jsonl','.json','.csv'],q
 return q

def ts(s):return pd.to_datetime(s,utc=True,errors='coerce',format='mixed')
def epoch(s):
 x=ts(s)
 return (x-pd.Timestamp('1970-01-01',tz='UTC')).dt.total_seconds() if isinstance(x,pd.Series) else (x.timestamp() if pd.notna(x) else np.nan)
def num(x):
 try:
  if isinstance(x,str):x=x.strip().lower().replace('x','').replace(',','')
  v=float(x)
  return v if np.isfinite(v) else np.nan
 except:return np.nan
def sport(x):
 s=str(x).upper()
 return {'CFB':'NCAAF','CBB':'NCAAB','NCAAM':'NCAAB'}.get(s,s)
def cut(d,col='game_date'):
 d=d.copy()
 d[col]=d[col].astype('string').str[:10]
 ok=d[col].notna()&d[col].str.match(r'^20\d\d-\d\d-\d\d$',na=False)&(d[col]<=MAX)
 return d.loc[ok].copy()
def season(d,sp):
 d=str(d);y=int(d[:4]);m=int(d[5:7])
 if sp=='MLB':return str(y)
 if sp in ['NFL','NCAAF']:return str(y if m>=3 else y-1)
 return str(y if m>=8 else y-1)+'-'+str((y if m>=8 else y-1)+1)[2:]
def save(d,n):
 if 'game_date' in d:
  d=cut(d)
  assert (d.game_date>='2026-12-27').sum()==0
 if 'sport' in d:
  d=d[d.sport.isin(CORE)].copy()
 bad=[c for c in d.columns if any(b in c.lower() for b in ['star_absent','co_star','cla-093','ctg_team'])]
 assert not bad,bad
 d=d.reset_index(drop=True)
 d.to_parquet(OUT/n,index=False,compression='zstd')
 print(n,len(d),(OUT/n).stat().st_size,flush=True)
 return d
def jl(p,datekeys):
 rows=[]
 with open(safe(p)) as f:
  for l in f:
   try:x=json.loads(l)
   except:continue
   dt=None
   for k in datekeys:
    if x.get(k) is not None:dt=str(x[k])[:10];break
   if dt and re.match(r'20\d\d-\d\d-\d\d',dt) and dt<=MAX:rows.append(x)
 return rows
def flush():json.dump(meta,open(META,'w'),indent=2,default=str)

def quotes():
 C=pd.read_parquet(safe(B/'contracts.parquet'),filters=[('game_date','<=',MAX)])
 E=pd.read_parquet(safe(B/'quote_events.parquet'))
 assert (C.cid.to_numpy()==np.arange(len(C))).all()
 assert (C.game_date<=MAX).all() and C.sport.isin(CORE).all()
 save(C,'contracts.parquet');save(E,'quote_events.parquet')
 X=pd.read_parquet(safe(B/'sportsbook_sequences.parquet'),filters=[('game_date','<=',MAX)])
 save(X,'sportsbook_sequences.parquet')

 CX=pd.read_parquet(safe(J/'afl10_inputs/crossbook.parquet'),filters=[('game_date','<=',MAX)])
 parts=[]
 for p in ['/tmp/afl10_stage/event_consensus.parquet','/tmp/afl10_stage/snapshot_consensus.parquet']:
  d=pd.read_parquet(safe(p),filters=[('sb_date','<=',MAX)])
  parts.append(d)
 S=pd.concat(parts,ignore_index=True)
 S['snap']=ts(S.snap);S['commence']=ts(S.commence)
 S=S[(S.snap<S.commence)&S.sport.isin(CORE)].copy()

 # Recover exact side orientation by comparing the previously matched sportsbook values.
 CX['sb_ts']=ts(CX.sb_ts)
 K=['sport','event_id','family','home_line']
 U=CX[['game_date','sport','game_key','ticker','side','family','event_id','home_line','sb_ts','sb_fair','sb_source']].drop_duplicates()
 M=U.merge(S[K+['snap','fair_first','sb_source']],left_on=K+['sb_ts','sb_source'],right_on=K+['snap','sb_source'],how='inner')
 same=np.isclose(M.sb_fair,M.fair_first,atol=1e-8)
 opp=np.isclose(M.sb_fair,1-M.fair_first,atol=1e-8)
 M['orientation']=np.where(same&~opp,1,np.where(opp&~same,0,-1))
 O=M[M.orientation>=0].groupby(['ticker','side']).orientation.agg(['min','max'])
 O=O[O['min']==O['max']]['min'].rename('orientation').reset_index()
 base=CX.sort_values('quote_ts').drop_duplicates(['ticker','side'])
 base=base[['game_date','sport','game_key','ticker','side','family','event_id','home_line','commence']].merge(O,on=['ticker','side'],how='inner')
 base=base.merge(C[['cid','ticker','side','sport','game_key','game_date','tip']].rename(columns={'sport':'c_sport','game_key':'c_game','game_date':'c_date'}),on=['ticker','side'],how='inner')
 base=base[(base.sport==base.c_sport)&(base.game_key==base.c_game)&(base.game_date==base.c_date)].copy()
 base=base.drop(columns=['c_sport','c_game','c_date'])
 E2=base.merge(S[K+['snap','fair_first','n_books','sb_source','kind','sb_date']],on=K,how='inner')
 E2['sb_fair']=np.where(E2.orientation==1,E2.fair_first,1-E2.fair_first)
 E2['sb_t']=epoch(E2.snap)
 E2['tip']=np.minimum(E2.tip.to_numpy(float),epoch(E2.commence).to_numpy(float))
 E2=E2[(E2.sb_t<E2.tip)&E2.sb_fair.between(0,1)].copy()
 E2=E2.rename(columns={'family':'market','home_line':'line'})
 E2=E2[['cid','game_date','sport','game_key','ticker','side','market','line','event_id','sb_t','sb_date','sb_fair','n_books','sb_source','kind','tip']]
 E2=E2.sort_values(['cid','sb_source','sb_t','n_books']).drop_duplicates(['cid','sb_source','sb_t'],keep='last')
 save(E2,'sportsbook_expanded.parquet')
 meta['sportsbook']=dict(afl11_rows=len(X),crossbook_contracts=int(CX[['ticker','side']].drop_duplicates().shape[0]),
   orientation_resolved_contracts=len(O),expanded_contracts=int(E2.cid.nunique()),expanded_rows=len(E2),
   note='Expanded supplemental series uses the full underlying safe consensus exports and exact AFL-10 contract mapping.')
 flush()


def amer(o):
 o=num(o)
 if not np.isfinite(o) or abs(o)<100:return np.nan
 return -o/(-o+100) if o<0 else 100/(o+100)

def historical():
 TM=json.load(open(safe(J/'afl7_inputs/team_mapping.json')))['afl4_team_map']
 AL={
 'NBA':{'GS':'GSW','NO':'NOP','NY':'NYK','SA':'SAS','UTAH':'UTA','WSH':'WAS','PHO':'PHX','BRK':'BKN'},
 'NFL':{'LA':'LAR','JAC':'JAX','WSH':'WAS','LVR':'LV','OAK':'LV','SD':'LAC','STL':'LAR'},
 'NHL':{'LAK':'LA','SJS':'SJ','TBL':'TB','NJD':'NJ','WAS':'WSH','UTAH':'UTA','MON':'MTL','ARI':'UTA'}}
 def cn(sp,c):
  c=str(c);return AL.get(sp,{}).get(c,c)
 parts=[];audit={}
 FC=[f'x{i}' for i in range(1,7)]

 def add(d):
  d=pd.DataFrame(d).copy()
  if not len(d):return
  for c in FC:
   if c not in d:d[c]=np.nan
  if 'season' not in d:d['season']=None
  miss=d.season.isna()
  if miss.any():d.loc[miss,'season']=[season(a,b) for a,b in zip(d.loc[miss,'game_date'],d.loc[miss,'sport'])]
  d['game_key']=d.sport.astype(str)+':'+d.gid.astype(str)
  if 'pay' not in d:d['pay']=d['hit']
  cols=['sport','season','game_date','game_key','dataset','market','side','line','price','fair','hit','pay','price_source','price_type','model_p']+FC
  for c in cols:
   if c not in d:d[c]=np.nan
  z=d[cols].copy()
  for c in FC+['price','fair','line','model_p','pay','hit']:z[c]=pd.to_numeric(z[c],errors='coerce').astype('float32')
  for c in ['sport','season','game_date','game_key','dataset','market','side','price_source','price_type']:z[c]=z[c].astype(str).astype('category')
  parts.append(z)

 # Player props and college game contracts.
 feat=['f_z','f_prior_over','f_min_mean','f_rest_days','f_dvp','f_pace','f_ewm5_stat','f_ewm5_usage','f_snap','f_implied','f_rest','f_target_share',
       'f_rate_prior','f_rate_prior3','f_toi','f_pp_toi','f_team_gf10','f_p_model','f_early','f_tempo','f_neutral','f_home_games','f_away_games']
 cols=['sport','season','date','gid','market','side','line','ask','fair','hit','price_source']+feat
 d=pd.read_parquet(safe(A/'track_a/fs_legs.parquet'),columns=cols,filters=[('date','<=',MAX)])
 d=cut(d,'date').rename(columns={'date':'game_date','ask':'price'})
 audit['fs_legs']=dict(rows=len(d),sources={f'{a}|{b}':int(n) for (a,b),n in d.groupby(['sport','price_source']).size().items()})
 mapping={
 'NBA':['f_z','f_prior_over','f_min_mean','f_rest_days','f_dvp','f_pace'],
 'NFL':['f_ewm5_stat','f_ewm5_usage','f_snap','f_implied','f_rest','f_target_share'],
 'NHL':['f_rate_prior','f_rate_prior3','f_toi','f_pp_toi','f_rest','f_team_gf10'],
 'NCAAB':['f_p_model','f_early','f_tempo','f_neutral','f_home_games','f_away_games']}
 for sp,z in d.groupby('sport'):
  z=z.copy()
  for i,c in enumerate(mapping[sp],1):z[f'x{i}']=pd.to_numeric(z[c],errors='coerce')
  if sp=='NFL':z['x1']=z['x1']-z['line']
  if sp=='NBA':z['x2']=z['x2']-.5
  sign=np.where(z.side.astype(str).str.upper().isin(['NO','UNDER']),-1.,1.)
  for c in ['x1','x2']:
   if sp!='NCAAB':z[c]=z[c]*sign
  z['model_p']=z.f_p_model
  z['dataset']='fs_legs'
  z['price_type']=np.where(z.price_source.isin(['consensus_main','book_contract','book_game_contract']),'real_sportsbook',
                    np.where(z.price_source.eq('kalshi_ask'),'kalshi','translated_proxy'))
  z['pay']=z.hit
  add(z)
 del d

 # Forward Kalshi is retained only as a separate non-sportsbook category.
 fw=pd.read_parquet(safe(A/'track_a/fs_forward.parquet'),filters=[('date','<=',MAX)]).rename(columns={'date':'game_date','ask':'price'})
 fw=cut(fw)
 fw['dataset']='fs_forward';fw['price_type']='kalshi';fw['model_p']=fw.f_p_model;fw['x1']=fw.f_p_model-fw.price
 fw['season']=[season(a,b) for a,b in zip(fw.game_date,fw.sport)]
 fw['pay']=fw.hit
 add(fw)

 # Build game histories.
 games=[]
 def game(sp,gid,dt,h,a,hs,aws,src):
  hs=num(hs);aws=num(aws)
  if not dt or str(dt)[:10]>MAX or not np.isfinite(hs) or not np.isfinite(aws):return
  games.append(dict(sport=sp,gid=str(gid),game_date=str(dt)[:10],home=cn(sp,h),away=cn(sp,a),hs=hs,aws=aws,src=src))

 nfl=[]
 with open(safe(R/'data/raw/nfl_games.csv'),newline='') as f:
  for r in csv.DictReader(f):
   if not r['gameday'] or r['gameday']>MAX:continue
   if r['home_score'] in ('','NA') or r['away_score'] in ('','NA'):continue
   nfl.append(r);game('NFL',r['game_id'],r['gameday'],r['home_team'],r['away_team'],r['home_score'],r['away_score'],'nfl')

 bx=pd.read_parquet(safe(A/'track_b_nba/box_pg.parquet'),columns=['gid','date_et','team','pts'],filters=[('date_et','<=',MAX)])
 bx=cut(bx,'date_et')
 bt=bx.groupby(['gid','date_et','team'],as_index=False).pts.sum()
 nba_scores={}
 for (gid,dt),z in bt.groupby(['gid','date_et'],sort=False):
  if len(z)==2:
   nba_scores[str(gid)]=(str(dt),{cn('NBA',r.team):float(r.pts) for r in z.itertuples()})
 nf=jl(A/'track_b_nba/nba_feat.jsonl',['d'])
 nba_home={}
 for r in nf:
  nba_home[str(r['id'])]=(cn('NBA',r['h']),cn('NBA',r['a']))
  game('NBA',r['id'],r['d'],r['h'],r['a'],r.get('hs'),r.get('as'),'nba')
 for gid,(dt,sc) in nba_scores.items():
  if gid not in nba_home:
   (h,hs),(a,aws)=sorted(sc.items())
   game('NBA',gid,dt,h,a,hs,aws,'nba_unknown_home')

 nhl={}
 for fn in ['feat.jsonl','g_2026.jsonl']:
  for r in jl(A/'track_b_nhl'/fn,['d']):
   nhl[str(r['gid'])]=r
 for gid,r in nhl.items():game('NHL',gid,r['d'],r['h'],r['a'],r.get('hg'),r.get('ag'),'nhl')

 mlb=pd.read_parquet(safe(R/'research/freebuff_runs/fbq530_work/games_panel.parquet'),filters=[('official_date','<=',MAX)])
 mlb=cut(mlb,'official_date')
 for r in mlb.itertuples():
  game('MLB',r.game_pk,r.official_date,r.home_abbr,r.away_abbr,r.home_score,r.away_score,'mlb')

 cfb=jl(R/'data/raw/cfb/games.jsonl',['date'])
 cfb_by={}
 for r in cfb:
  if not r.get('completed'):continue
  ts_=r.get('teams') or []
  hh=[t for t in ts_ if t.get('home')];aa=[t for t in ts_ if not t.get('home')]
  if len(hh)==1 and len(aa)==1:
   h,a=hh[0],aa[0]
   game('NCAAF',r['event'],r['date'],h['abbr'],a['abbr'],h.get('score'),a.get('score'),'cfb')
   cfb_by[str(r['event'])]=(r,h,a)

 G=pd.DataFrame(games).drop_duplicates(['sport','gid']).sort_values(['game_date','sport','gid']).reset_index(drop=True)

 # Strictly prior-date team ratings.
 def ratings(G):
  state=collections.defaultdict(lambda:dict(elo=1500.,margin=0.,total=np.nan,last=None))
  rows=[]
  for dt,day in G.groupby('game_date',sort=True):
   updates=[]
   for r in day.itertuples():
    H=state[(r.sport,r.home)];W=state[(r.sport,r.away)]
    def rest(s):
     return min(14.,(pd.Timestamp(dt)-pd.Timestamp(s['last'])).days) if s['last'] else np.nan
    home_adv=0 if r.src=='nba_unknown_home' else 55
    ed=H['elo']-W['elo']+home_adv
    rows.append((r.sport,r.gid,ed,H['margin']-W['margin'],np.nanmean([H['total'],W['total']]) if np.isfinite(H['total']) or np.isfinite(W['total']) else np.nan,rest(H)-rest(W)))
    margin=r.hs-r.aws
    updates.append((r,margin,ed))
   for r,margin,ed in updates:
    H=state[(r.sport,r.home)];W=state[(r.sport,r.away)]
    actual=1. if margin>0 else .5 if margin==0 else 0.
    exp=1/(1+10**(-ed/400))
    delta=20*(actual-exp)
    H['elo']+=delta;W['elo']-=delta
    scale={'NBA':12.,'NFL':14.,'NHL':2.,'MLB':4.,'NCAAF':17.,'NCAAB':12.}[r.sport]
    H['margin']=.85*H['margin']+.15*margin/scale
    W['margin']=.85*W['margin']-.15*margin/scale
    tot=r.hs+r.aws
    H['total']=tot if not np.isfinite(H['total']) else .85*H['total']+.15*tot
    W['total']=tot if not np.isfinite(W['total']) else .85*W['total']+.15*tot
    H['last']=dt;W['last']=dt
  return pd.DataFrame(rows,columns=['sport','gid','elo','form','form_total','rest'])
 RT=ratings(G)
 G=G.merge(RT,on=['sport','gid'],how='left',validate='one_to_one')
 GI={(r.sport,r.gid):r for r in G.itertuples(index=False)}

 rows=[]
 def pair(sp,gid,market,line,p1,p2,source,dataset,ptype='real_sportsbook',fair1=None):
  g=GI.get((sp,str(gid)))
  if g is None:return
  p1=num(p1);p2=num(p2)
  if not (0<p1<1 and 0<p2<1):return
  if ptype=='real_sportsbook' and not .95<=p1+p2<=1.25:return
  line=num(line)
  if not np.isfinite(line):return
  if market=='ML':v=g.hs-g.aws
  elif market=='Spread':v=g.hs-g.aws+line
  elif market=='Total':v=g.hs+g.aws-line
  else:raise ValueError(market)
  f1=p1/(p1+p2) if fair1 is None else fair1
  scale={'NBA':20.,'NFL':14.,'NHL':2.,'MLB':4.,'NCAAF':17.,'NCAAB':17.}[sp]
  for side,p,f,sgn in [('first',p1,f1,1),('second',p2,1-f1,-1)]:
   push=abs(v)<1e-9
   hit=int(v*sgn>0)
   pay=p if push else float(hit)
   if market=='Total':
    x1=sgn*(g.form_total-line)/scale if np.isfinite(g.form_total) else np.nan
    x2=abs(g.elo)/400;x3=line/scale;x4=0.;x5=g.rest;x6=0.
    sd='OVER' if sgn==1 else 'UNDER'
   else:
    x1=sgn*g.elo/400;x2=sgn*g.form;x3=sgn*line/scale
    x4=sgn*(0 if g.src=='nba_unknown_home' else 1);x5=sgn*g.rest;x6=0.
    sd='HOME' if sgn==1 else 'AWAY'
   rows.append(dict(sport=sp,gid=str(gid),game_date=g.game_date,dataset=dataset,market=market,side=sd,line=line,
      price=p,fair=f,hit=hit,pay=pay,price_source=source,price_type=ptype,model_p=np.nan,
      x1=x1,x2=x2,x3=x3,x4=x4,x5=x5,x6=x6))

 for r in nfl:
  gid=r['game_id']
  pair('NFL',gid,'ML',0,amer(r['home_moneyline']),amer(r['away_moneyline']),'nfl_closing_moneyline','nfl_games')
  pair('NFL',gid,'Spread',-num(r['spread_line']),amer(r['home_spread_odds']),amer(r['away_spread_odds']),'nfl_closing_spread','nfl_games')
  pair('NFL',gid,'Total',r['total_line'],amer(r['over_odds']),amer(r['under_odds']),'nfl_closing_total','nfl_games')

 for gid,(r,h,a) in cfb_by.items():
  odds=[o for o in r.get('odds',[]) if (o.get('provider') or {}).get('name')=='DraftKings']
  if not odds:continue
  o=odds[0];ho=o.get('homeTeamOdds') or {};ao=o.get('awayTeamOdds') or {}
  def nested(x,*ks):
   for k in ks:
    if not isinstance(x,dict):return np.nan
    x=x.get(k)
   return num(x)
  for phase in ['open','close']:
   ds='ncaaf_draftkings_'+phase
   hp=ho.get(phase) or {};ap=ao.get(phase) or {}
   pair('NCAAF',gid,'ML',0,amer(nested(hp,'moneyLine','american')),amer(nested(ap,'moneyLine','american')),'draftkings_'+phase,ds)
   hl=nested(hp,'pointSpread','american');al=nested(ap,'pointSpread','american')
   if np.isfinite(hl) and np.isfinite(al) and abs(hl+al)<1e-8:
    pair('NCAAF',gid,'Spread',hl,amer(nested(hp,'spread','american')),amer(nested(ap,'spread','american')),'draftkings_'+phase,ds)
  op=o.get('open') or {};cl=o.get('close') or {}
  for phase,z in [('open',op),('close',cl)]:
   line=nested(z,'total','american')
   if not np.isfinite(line):line=nested(z,'total','alternateDisplayValue')
   pair('NCAAF',gid,'Total',line,amer(nested(z,'over','american')),amer(nested(z,'under','american')),'draftkings_'+phase,'ncaaf_draftkings_'+phase)

 # MLB: choose the most frequently quoted line across books; median actual decimal odds at that exact line.
 books=['betmgm','fanduel','caesars','bet365','draftkings','bet_rivers_ny']
 for r in mlb.to_dict('records'):
  qs=collections.defaultdict(list)
  for b in books:
   ln,ov,un=num(r.get(b+'_total')),num(r.get(b+'_over')),num(r.get(b+'_under'))
   if np.isfinite(ln) and ov>1 and un>1:qs[ln].append((1/ov,1/un))
  if not qs:continue
  ln=sorted(qs,key=lambda k:(-len(qs[k]),abs(np.median([a/(a+b) for a,b in qs[k]])-.5),k))[0]
  q=np.asarray(qs[ln])
  pair('MLB',str(r['game_pk']),'Total',ln,np.median(q[:,0]),np.median(q[:,1]),'sbr_mlb_book_total','mlb_sbr')

 # Older multi-season archive, kept as a separate dataset.
 sbr=pd.read_parquet(safe(R/'research/freebuff_runs/gh003_work/gh003_sbr_odds_store.parquet'),filters=[('game_date','<=',20261226)])
 sbr['game_date']=pd.to_datetime(sbr.game_date.astype(str),format='%Y%m%d').dt.strftime('%Y-%m-%d')
 sbr=cut(sbr);sbr['sport']=sbr.sport.str.upper()
 SG=pd.DataFrame(dict(sport=sbr.sport,gid=sbr.game_id.astype(str),game_date=sbr.game_date,home=sbr.home_team,away=sbr.away_team,
                      hs=sbr.away_score*0+sbr.home_score,aws=sbr.away_score,src='sbr'))
 SG=SG.sort_values(['game_date','sport','gid']).drop_duplicates(['sport','gid']).reset_index(drop=True)
 SR=ratings(SG);SG=SG.merge(SR,on=['sport','gid'],validate='one_to_one')
 saved=GI.copy()
 GI.update({(r.sport,r.gid):r for r in SG.itertuples(index=False)})
 for r in sbr.itertuples():
  gid=str(r.game_id)
  pair(r.sport,gid,'ML',0,amer(r.home_close_ml),amer(r.away_close_ml),'sbr_closing_moneyline','sbr_2011_2021')
  real=r.price_source=='sbr_source_two_way_close_total'
  pair(r.sport,gid,'Total',r.close_total_line,amer(r.over_price_close),amer(r.under_price_close),r.price_source,'sbr_2011_2021',
       'real_sportsbook' if real else 'translated_proxy')
 GI.clear();GI.update(saved)

 # Odds API game lines: retain one main line per event, market, and opening/closing phase.
 p=R/'research/runpod_gpu/batch12_build/data/sharp_event_odds.parquet'
 O=pd.read_parquet(safe(p),filters=[('market','in',['alternate_totals','alternate_spreads','totals','spreads','h2h'])])
 O['commence']=ts(O.commence_time);O['snap']=ts(O.snapshot_ts)
 O['game_date']=O.commence.dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
 O=cut(O);O=O[O.snap<O.commence].copy()
 O['sport']=O.sport.map(sport)
 O=O[~O.bookmaker.astype(str).str.lower().isin(['kalshi','polymarket','betfair_ex_eu','betfair_ex_uk','betfair_ex_au','matchbook','smarkets'])].copy()
 price=pd.to_numeric(O.price,errors='coerce').to_numpy(float)
 with np.errstate(all='ignore'):
  O['imp']=np.where(price<=-100,-price/(-price+100),np.where(price>=100,100/(price+100),np.nan))
 O['family']=O.market.map({'alternate_totals':'Total','totals':'Total','alternate_spreads':'Spread','spreads':'Spread','h2h':'ML'})
 first=np.where(O.family=='Total',O.outcome=='Over',O.outcome==O.home_team)
 second=np.where(O.family=='Total',O.outcome=='Under',O.outcome==O.away_team)
 O['first']=first
 O=O[(first|second)&O.imp.notna()].copy()
 pt=pd.to_numeric(O.point,errors='coerce')
 O['line']=np.where(O.family=='ML',0.,np.where(O.family=='Total',pt,np.where(O['first'],pt,-pt)))
 O=O[np.isfinite(O.line)].copy()
 O['phase']=np.where(O.kind.astype(str).eq('open'),'open','close')
 # Latest snapshot within each phase; opening phase uses earliest snapshot.
 O=O.sort_values('snap')
 sk=['sport','event_id','family','phase']
 chosen=O.groupby(sk,observed=True).snap.agg(['min','max']).reset_index()
 chosen['chosen']=np.where(chosen.phase=='open',chosen['min'],chosen['max'])
 O=O.merge(chosen[sk+['chosen']],on=sk,how='inner')
 O=O[O.snap==O.chosen]
 keys=['sport','event_id','game_date','home_team','away_team','family','phase','bookmaker','line']
 pv=O.pivot_table(index=keys,columns='first',values='imp',aggfunc='median').reset_index()
 if True in pv and False in pv:
  pv=pv.dropna(subset=[True,False])
  pv=pv[(pv[True]+pv[False]).between(.95,1.25)]
  pv['fair']=pv[True]/(pv[True]+pv[False])
  ck=['sport','event_id','game_date','home_team','away_team','family','phase','line']
  Q=pv.groupby(ck,as_index=False).agg(p1=(True,'median'),p2=(False,'median'),fair=('fair','median'),n=('bookmaker','nunique'))
  Q['dist']=(Q.fair-.5).abs()
  Q=Q.sort_values(['dist','n','line'],ascending=[True,False,True]).drop_duplicates(['sport','event_id','family','phase'])

  idx=collections.defaultdict(list)
  for g in G.itertuples(index=False):
   idx[(g.sport,g.game_date,frozenset([g.home,g.away]))].append(g)
  matched=collections.Counter();unmatched=collections.Counter()
  for r in Q.itertuples():
   sp=r.sport
   if sp not in TM:unmatched[sp]+=1;continue
   h=TM[sp].get(r.home_team);a=TM[sp].get(r.away_team)
   if h is None or a is None:unmatched[sp]+=1;continue
   h=cn(sp,h);a=cn(sp,a)
   cand=[]
   for off in [0,-1]:
    dt=(pd.Timestamp(r.game_date)+pd.Timedelta(days=off)).strftime('%Y-%m-%d')
    cand=idx.get((sp,dt,frozenset([h,a])),[])
    if cand:break
   if len(cand)!=1:unmatched[sp]+=1;continue
   g=cand[0]
   # Reorient NBA box-score games using the sportsbook's home team.
   key=(sp,g.gid);orig=GI[key]
   if g.home!=h:
    hs=g.aws;aws=g.hs
    GI[key]=orig._replace(home=h,away=a,hs=hs,aws=aws,elo=-orig.elo,form=-orig.form,rest=-orig.rest,src='nba')
   elif g.src=='nba_unknown_home':
    GI[key]=orig._replace(src='nba')
   pair(sp,g.gid,r.family,r.line,r.p1,r.p2,'odds_api_'+r.phase,'odds_api_'+r.phase)
   GI[key]=orig
   matched[sp]+=1
  audit['odds_api_game_lines']=dict(matched=dict(matched),unmatched=dict(unmatched))
 del O

 # MLB fair-only probabilities are explicitly proxies, never real-price evidence.
 for r in jl(A/'track_b_mlb/mlb_feat.jsonl',['d']):
  gid=str(r['pk'])
  if ('MLB',gid) not in GI:continue
  for market,line,p1 in [('ML',0,num(r.get('mlc'))),('Spread',num(r.get('rl')),num(r.get('rlp')))]:
   if 0<p1<1:
    pair('MLB',gid,market,line,p1,1-p1,'mlb_devigged_fair_only','mlb_fair_only','translated_proxy',fair1=p1)

 add(pd.DataFrame(rows))
 H=pd.concat(parts,ignore_index=True)
 H=cut(H)
 H=H[H.sport.isin(CORE)&H.price.gt(0)&H.price.lt(1)&H.hit.isin([0,1])].copy()
 # Canonicalize games that appear under different dates by assigning the earliest date.
 firstdate=H.groupby('game_key').game_date.transform('min')
 audit['rows_with_conflicting_game_dates']=int((firstdate!=H.game_date).sum())
 H=H[H.game_date==firstdate].copy()
 for c in FC+['price','fair','line','model_p','pay','hit']:H[c]=pd.to_numeric(H[c],errors='coerce').astype('float32')
 for c in ['sport','season','dataset','market','side','price_source','price_type']:H[c]=H[c].astype('category')
 H=save(H,'historical.parquet')

 # Preserve the requested walk-forward model exports for calibration auditing.
 W=[]
 def wf(sp,name,gid,dt,market,y,p0,p1):
  W.append(pd.DataFrame(dict(sport=sp,dataset=name,gid=pd.Series(gid).astype(str).to_numpy(),game_date=list(dt),
     market=pd.Series(market).astype(str).to_numpy(),hit=pd.to_numeric(pd.Series(y),errors='coerce').to_numpy(),
     p0=pd.to_numeric(pd.Series(p0),errors='coerce').to_numpy(),p1=pd.to_numeric(pd.Series(p1),errors='coerce').to_numpy())))
 for sp,rel in [('NFL','track_b_nfl/nfl_wf_legs.jsonl'),('MLB','track_a/mlb_wf_legs.parquet'),
                ('NBA','track_b_nba/nba_wf_legs.jsonl'),('NCAAB','track_b_ncaab/ncaab_wf_legs.jsonl'),
                ('NHL','track_b_nhl/wf_lr.jsonl')]:
  p=A/rel
  if p.suffix=='.parquet':d=pd.read_parquet(safe(p))
  else:d=pd.read_json(safe(p),lines=True,dtype=False,convert_dates=False)
  raw=len(d)
  if sp=='NFL':
   mp={g.gid:g.game_date for g in G[G.sport=='NFL'].itertuples()}
   d['dt']=d.g.astype(str).map(mp);gid='g';mk='c'
  elif sp=='MLB':
   d['dt']=d.g.astype(str).str[:10];gid='g';mk='c'
  elif sp=='NHL':
   d=d[d.kind=='r'].copy();d['dt']=d.d;gid='gid';d['market']='nhl_wf';mk='market';d['p0']=d['base'];d['p1']=d['p']
  else:
   mp={g.gid:g.game_date for g in G[G.sport==sp].itertuples()}
   # Fold is the walk-forward decision date; use it only when the game date is unavailable.
   d['dt']=[mp.get(str(i),str(f)[:10]) for i,f in zip(d.id,d.fold)]
   # Exclude rows if either the game or its fold is after the cutoff.
   d=d[d.fold.astype(str).str[:10]<=MAX]
   gid='id';mk='fam'
  d=d[d.dt.notna()&(d.dt.astype(str).str[:10]<=MAX)].reset_index(drop=True)
  wf(sp,p.name,d[gid],d.dt.astype(str).str[:10],d[mk],d.y,d.p0,d.p1)
  audit[p.name]=dict(raw_rows=raw,staged_rows=len(d),pricing='no executable sportsbook price stored in walk-forward export')
 n=pd.read_parquet(safe(A/'track_a/ncaaf_oof.parquet'),filters=[('sd','<=',MAX)]).reset_index(drop=True)
 wf('NCAAF','ncaaf_oof.parquet',n.e,n.sd.astype(str).str[:10],n.mk,n.y,n.p0,n.p1)
 audit['ncaaf_oof.parquet']=dict(staged_rows=len(n),pricing='no executable sportsbook price stored')
 W=pd.concat(W,ignore_index=True)
 W['game_key']=W.sport+':'+W.gid
 W=W[W.hit.isin([0,1])&W.p0.between(0,1)&W.p1.between(0,1)]
 W=save(W.drop(columns='gid'),'historical_wf_unpriced.parquet')
 meta['historical']=audit
 meta['historical']['staged']=[dict(sport=str(a),dataset=str(b),price_type=str(c),rows=int(len(z)),games=int(z.game_key.nunique()),
   seasons=sorted(map(str,z.season.unique())),min_date=str(z.game_date.min()),max_date=str(z.game_date.max()))
   for (a,b,c),z in H.groupby(['sport','dataset','price_type'],observed=True)]
 flush()

if __name__=='__main__':
 for arg in sys.argv[1:]:globals()[arg]()
