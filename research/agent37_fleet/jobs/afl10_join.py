#!/usr/bin/env python3
import sys,os,re,json,hashlib,collections,csv,time
from pathlib import Path
import numpy as np,pandas as pd,pyarrow.parquet as pq
sys.path.insert(0,str(Path(__file__).parent))
from afl10_build_inputs import *

SPORTS4=['NBA','NFL','NHL','NCAAB']
SERIES=r'^KX(NBA|NFL|NHL|NCAAMB|NCAAB)(GAME|SPREAD|TOTAL)-'

def parse_ticker(t,family):
 pp=str(t).split('-')
 if len(pp)<3:return None,np.nan
 suf=pp[2]
 if family=='ML':return suf,0.
 if family=='Total':
  try:return None,float(suf)-.5
  except:return None,np.nan
 m=re.match(r'^([A-Z]+?)(\d+(?:\.\d+)?)$',suf)
 if not m:return None,np.nan
 return m.group(1),float(m.group(2))-.5

def collect_quotes():
 B=pd.read_parquet(OUT/'fullboard.parquet')
 G=B[B.sport.isin(SPORTS4)&B.family.isin(['ML','Spread','Total'])&B.ticker.astype(str).str.match(SERIES)].copy()
 G=G[(G.ask<=.95+1e-9)&(G.bid_ask_spread<=.020001)].copy()
 del B
 log('liquid game-line board',len(G))
 tickers=set(G.ticker.astype(str))
 parts=[];raw=[]
 qdir=R/'research/model_continuous/quote_time_log/log'
 cols=['ticker','game_start_utc','snapshot_ts_utc','minutes_to_tip','pregame','side','bid','ask','ask_valid','model_source','line','strike_type']
 for p in sorted(qdir.glob('*.parquet')):
  m=re.search(r'snap_(\d{8})T(\d{4})Z',p.name)
  if m:
   cap=pd.to_datetime(m.group(1)+m.group(2),format='%Y%m%d%H%M',utc=True).tz_convert('America/Los_Angeles')
   if cap.strftime('%Y-%m-%d')>MAXD:continue
  p=a.safe(p)
  base=pd.read_parquet(p,columns=['ticker']).ticker.dropna().astype(str)
  allowed=[t for t in base.unique() if re.match(SERIES,t) and (a.code_date(t) or '9999')<=MAXD]
  if not allowed:continue
  names=pq.ParquetFile(p).schema_arrow.names
  d=pd.read_parquet(p,columns=[c for c in cols if c in names],filters=[('ticker','in',allowed)])
  for c in cols:
   if c not in d:d[c]=np.nan
  d['minutes_to_tip']=pd.to_numeric(d.minutes_to_tip,errors='coerce')
  start=ts(d.game_start_utc);snap=ts(d.snapshot_ts_utc)
  d=d[d.pregame.fillna(False).astype(bool)&(d.minutes_to_tip>0)&(snap<start)].copy()
  d=d[~d.model_source.astype(str).str.lower().str.contains('translated')&d.ask_valid.fillna(True).astype(bool)]
  d['ask']=pd.to_numeric(d.ask,errors='coerce');d['bid']=pd.to_numeric(d.bid,errors='coerce')
  d=d[d.ask.between(.05,.95)&d.bid.gt(0)&d.ask.ge(d.bid)&((d.ask-d.bid)<=.020001)].copy()
  if not len(d):continue
  d['ts']=ts(d.snapshot_ts_utc)
  d['ticker']=d.ticker.astype(str);d['side']=d.side.astype(str).str.lower()
  x=d[d.ticker.isin(tickers)][['ticker','side','ts','ask','bid','minutes_to_tip']].copy()
  x['source']='quote_time_log';parts.append(x)
  d['horizon']=np.where(d.minutes_to_tip<=90,'near',np.where(d.minutes_to_tip>180,'early','middle'))
  d['dist']=np.where(d.horizon=='near',(d.minutes_to_tip-30).abs(),np.where(d.horizon=='early',(d.minutes_to_tip-360).abs(),(d.minutes_to_tip-120).abs()))
  d=d.sort_values(['dist','ts']).drop_duplicates(['ticker','side','horizon'])
  d['quote_ts']=d.ts
  raw.append(d[['ticker','side','bid','ask','minutes_to_tip','quote_ts','line','strike_type','horizon','dist']].copy())
  if len(raw)>=40:
   z=pd.concat(raw,ignore_index=True).sort_values(['dist','quote_ts']).drop_duplicates(['ticker','side','horizon'])
   raw=[z]

 d=a.read_cut('research/model_continuous/nightly_2026-12-09/joined.parquet','date',['ticker','side','date','line','ask','bid','fetched_at','start_utc'])
 d=d[d.ticker.isin(tickers)].copy()
 d['ts']=ts(d.fetched_at);d['minutes_to_tip']=(ts(d.start_utc)-d.ts).dt.total_seconds()/60
 d['source']='nightly_game_lines'
 parts.append(d[['ticker','side','ts','ask','bid','minutes_to_tip','source']])

 ct=[t for t in tickers if t.startswith(('KXNCAAF','KXNCAAB','KXNCAAMB'))]
 d=pd.read_parquet(a.safe(R/'research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet'),columns=['ticker','scheduled_start_utc','horizon','candle_end_utc','yes_bid','yes_ask'],filters=[('ticker','in',ct)])
 d=d[d.horizon.isin(['last','t6'])].copy()
 d['ts']=ts(d.candle_end_utc);d['minutes_to_tip']=(ts(d.scheduled_start_utc)-d.ts).dt.total_seconds()/60
 for side in ['yes','no']:
  x=d[['ticker','ts','minutes_to_tip']].copy();x['side']=side
  x['ask']=pd.to_numeric(d.yes_ask if side=='yes' else 1-d.yes_bid,errors='coerce')
  x['bid']=pd.to_numeric(d.yes_bid if side=='yes' else 1-d.yes_ask,errors='coerce')
  x['source']='college_pregame_candles';parts.append(x)

 Q=pd.concat(parts,ignore_index=True);del parts
 for d in [G,Q]:
  d['_mt']=pd.to_numeric(d.minutes_to_tip,errors='coerce').round(5)
  for c in ['source','ticker','side']:d[c]=d[c].astype(str)
 keys=['source','ticker','side','_mt']
 M=G[['row_id','ask','bid']+keys].merge(Q[keys+['ts','ask','bid']],on=keys,how='inner',suffixes=('','_q'))
 M=M[((M.ask-M.ask_q).abs()<1e-6)&((M.bid-M.bid_q).abs()<1e-6)]
 M=M.sort_values(['row_id','ts']).drop_duplicates('row_id')
 G['quote_ts']=ts(G.row_id.map(M.set_index('row_id').ts))
 G=G.drop(columns='_mt')
 log('timestamp coverage',G.groupby('source').quote_ts.agg(['size','count']).to_dict())
 A=pd.concat(raw,ignore_index=True).sort_values(['dist','quote_ts']).drop_duplicates(['ticker','side','horizon'])
 A=A[A.side.isin(['yes','no'])].copy()
 log('additional liquid snapshots',len(A))
 A.to_parquet(TMP/'additional_quotes.parquet',index=False)
 G.to_parquet(TMP/'game_board.parquet',index=False)

def mapper(E,games):
 mp=json.load(open(a.safe(F/'jobs/afl7_inputs/team_mapping.json')))
 TM=mp['afl4_team_map']
 college=collections.defaultdict(set)
 ct=sorted(set(games.loc[games.sport=='NCAAB','ticker'].astype(str)))
 # Use all eligible college tickers to recover team aliases.
 cp=a.safe(R/'research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet')
 base=pd.read_parquet(cp,columns=['ticker']).ticker.dropna().astype(str)
 allowed=[t for t in base.unique() if t.startswith(('KXNCAAMB','KXNCAAB')) and (a.code_date(t) or '9999')<=MAXD]
 cd=pd.read_parquet(cp,columns=['ticker','yes_sub_title'],filters=[('ticker','in',allowed)]).drop_duplicates('ticker')
 for r in cd.itertuples():
  pp=r.ticker.split('-')
  if len(pp)<3 or not isinstance(r.yes_sub_title,str):continue
  if pp[0].endswith('SPREAD') or pp[0].endswith('GAME'):
   code=re.sub(r'\d+(\.\d+)?$','',pp[2])
   name=r.yes_sub_title.split(' wins by')[0].strip()
   if code and name:college[tn(name)].add(code)
 cache={}
 def codes(sp,name):
  key=(sp,name)
  if key in cache:return cache[key]
  if sp in TM:
   c=TM[sp].get(name)
   if c is None:
    for k,v in TM[sp].items():
     if tn(k)==tn(name):c=v;break
   if c is None:out=set()
   else:
    cc=canon(sp,c);out={c,cc}|{k for k,v in ALIAS.get(sp,{}).items() if v==cc}
  else:
   nn=tn(name);out=set(college.get(nn,set()))
   if not out:
    opts=[(len(k),v) for k,v in college.items() if len(k)>=3 and nn.startswith(k+' ')]
    if opts:
     mx=max(l for l,v in opts)
     for l,v in opts:
      if l==mx:out|=v
  cache[key]=out;return out
 idx=collections.defaultdict(list)
 for r in E[['sport','event_id','sb_date','home_team','away_team','commence']].drop_duplicates(['sport','event_id']).to_dict('records'):
  idx[(r['sport'],r['sb_date'])].append(r)
 out={}
 for r in games[['sport','game_key','game_date']].drop_duplicates('game_key').itertuples():
  game=r.game_key.split(':',1)[1]
  teams=re.sub(r'^\d\d[A-Z]{3}\d\d','',game)
  teams=re.sub(r'^\d{4}','',teams)
  for off in [0,-1,1]:
   dd=(pd.Timestamp(r.game_date)+pd.Timedelta(days=off)).strftime('%Y-%m-%d')
   if dd>MAXD:continue
   cand=[]
   for c in idx.get((r.sport,dd),[]):
    pair=None
    for h in sorted(codes(r.sport,c['home_team']),key=len,reverse=True):
     for aw in sorted(codes(r.sport,c['away_team']),key=len,reverse=True):
      if teams==aw+h:pair=(h,aw);break
     if pair:break
    if pair:cand.append((c,pair))
   if len(cand)==1:
    c,(h,aw)=cand[0]
    out[r.game_key]=dict(event_id=c['event_id'],home_code=h,away_code=aw,home_team=c['home_team'],away_team=c['away_team'],commence=c['commence'],sb_date=c['sb_date'])
    break
   if len(cand)>1:break
 return out

def scores():
 """Final scores used only to settle supplemental contracts, never as features."""
 out=collections.defaultdict(list)
 C=F/'jobs/afl4_priced_inputs/track_c'
 b=a.read_cut(C/'box_pg.parquet','date_et',['gid','date_et','season_label','team','opp','pts'])
 b=b[b.season_label=='2026-27']
 for (gid,dt),d in b.groupby(['gid','date_et']):
  s=d.groupby('team').pts.sum()
  if len(s)==2:
   (t1,v1),(t2,v2)=list(s.items())
   out[('NBA',str(dt)[:10])].append(({canon('NBA',t1):float(v1),canon('NBA',t2):float(v2)},'nba_box_final_score'))
 h=a.read_cut(C/'fs_nhl_dataset.parquet','date',['gid','date','team','opp','y_goals'])
 for (gid,dt),d in h.groupby(['gid','date']):
  s=d.groupby('team').y_goals.sum()
  if len(s)==2:
   (t1,v1),(t2,v2)=list(s.items())
   out[('NHL',str(dt)[:10])].append(({canon('NHL',t1):float(v1),canon('NHL',t2):float(v2)},'nhl_player_goals'))
 with open(a.safe(R/'data/raw/nfl_games.csv'),newline='') as f:
  for r in csv.DictReader(f):
   dt=r['gameday']
   if not dt or dt>MAXD or dt<'2026-08-01':continue
   if r['home_score'] in ('','NA') or r['away_score'] in ('','NA'):continue
   out[('NFL',dt)].append(({canon('NFL',r['home_team']):float(r['home_score']),canon('NFL',r['away_team']):float(r['away_score'])},'nfl_final_score'))
 return out

def settle(score,sp,family,team,line,home,away):
 if home not in score or away not in score:return None
 if family=='Total':
  v=score[home]+score[away]-line
 else:
  if team not in (home,away):return None
  other=away if team==home else home
  v=score[team]-score[other]-(line if family=='Spread' else 0)
 if abs(v)<1e-9:return None
 return int(v>0)

def build():
 G=pd.read_parquet(TMP/'game_board.parquet')
 A=pd.read_parquet(TMP/'additional_quotes.parquet')
 E=pd.read_parquet(TMP/'event_consensus.parquet')
 S=pd.read_parquet(TMP/'snapshot_consensus.parquet')
 B=pd.read_parquet(OUT/'fullboard.parquet')

 # Construct supplemental quote rows.
 A=A.copy()
 A['sport']=A.ticker.map(a.sport_of)
 A['game_date']=A.ticker.map(a.code_date)
 A['game_key']=A.sport+':'+A.ticker.str.split('-').str[1]
 A['family']=[a.family_code(sp,t.split('-')[0]) for sp,t in zip(A.sport,A.ticker)]
 A['leg_key']=A.ticker+'|'+A.side
 allgames=pd.concat([G[['sport','game_key','game_date','ticker']],A[['sport','game_key','game_date','ticker']]],ignore_index=True)
 events=pd.concat([E,S],ignore_index=True)
 M=mapper(events,allgames)
 log('mapped games',len(M),'of',allgames.game_key.nunique())

 SC=scores()
 def game_score(sp,gk,dt):
  m=M.get(gk)
  if not m:return None,None
  h=canon(sp,m['home_code']);aw=canon(sp,m['away_code'])
  found=[]
  for dd in dict.fromkeys([dt,m['sb_date']]):
   for sc,src in SC.get((sp,dd),[]):
    if set(sc)=={h,aw}:found.append((sc,src))
   if found:break
  if len(found)==1:return found[0]
  return None,None

 # Audit derived scores against existing settled Kalshi contracts.
 audit=collections.defaultdict(lambda:[0,0])
 score_cache={}
 for r in B[B.sport.isin(['NBA','NHL'])&B.family.isin(['Spread','Total'])&(B.side=='yes')].itertuples():
  if r.game_key not in score_cache:score_cache[r.game_key]=game_score(r.sport,r.game_key,r.game_date)
  sc,src=score_cache[r.game_key]
  if sc is None:continue
  team,line=parse_ticker(r.ticker,r.family);m=M[r.game_key]
  y=settle(sc,r.sport,r.family,canon(r.sport,team),line,canon(r.sport,m['home_code']),canon(r.sport,m['away_code']))
  if y is not None:
   audit[r.sport+'|'+r.family][0]+=1
   audit[r.sport+'|'+r.family][1]+=int(y==int(r.hit))
 meta['derived_score_audit']={k:{'compared':v[0],'agree':v[1]} for k,v in audit.items()}
 log('score audit',meta['derived_score_audit'])

 # Existing Kalshi settlements take priority.
 known={}
 for r in B[['ticker','side','hit']].itertuples(index=False):
  known[str(r.ticker)]=int(r.hit) if r.side=='yes' else 1-int(r.hit)

 # Infer moneyline winners from settled spread contracts when available.
 winners={}
 for r in B[B.sport.isin(['NBA','NHL'])&(B.family=='Spread')&(B.side=='yes')&(B.hit==1)].itertuples():
  team,_=parse_ticker(r.ticker,'Spread')
  if team:winners.setdefault(r.game_key,set()).add(canon(r.sport,team))

 outcomes={};sources={}
 for r in A.drop_duplicates('ticker').itertuples():
  t=r.ticker
  if t in known:
   outcomes[t]=known[t];sources[t]='kalshi_settlement';continue
  m=M.get(r.game_key)
  if not m:continue
  team,line=parse_ticker(t,r.family)
  h=canon(r.sport,m['home_code']);aw=canon(r.sport,m['away_code']);team=canon(r.sport,team)
  y=None;src=None
  if r.family=='ML' and len(winners.get(r.game_key,set()))==1:
   w=next(iter(winners[r.game_key]))
   if team in (h,aw) and w in (h,aw):
    y=int(team==w);src='inferred_from_settled_kalshi_spread'
  if y is None:
   if r.game_key not in score_cache:score_cache[r.game_key]=game_score(r.sport,r.game_key,r.game_date)
   sc,src=score_cache[r.game_key]
   if sc is not None:
    # NHL player goals omit shootout winner; only use unequal goal totals for NHL moneyline.
    y=settle(sc,r.sport,r.family,team,line,h,aw)
  if y is not None:outcomes[t]=y;sources[t]=src

 A['yes_hit']=A.ticker.map(outcomes)
 A=A[A.yes_hit.notna()].copy()
 A['hit']=np.where(A.side=='yes',A.yes_hit,1-A.yes_hit).astype(int)
 A['settlement_source']=A.ticker.map(sources)
 A['source']='supplemental_quote_time_log'
 A['timing']='pregame'
 A['bid_ask_spread']=(A.ask-A.bid).round(6)
 A['mid_prob']=(A.ask+A.bid)/2
 A['opp_ask']=(1-A.bid).round(6)
 A=A.drop(columns=['yes_hit','dist','strike_type'])

 G=G[G.bid_ask_spread<=.020001].copy()
 G['settlement_source']='kalshi_settlement'
 G['horizon']='primary'
 # Primary supplemental snapshot nearest 60 minutes for contracts absent from AFL-8.
 existing=set(B.leg_key.astype(str))
 sup=A[~A.leg_key.isin(existing)].copy()
 sup['_d']=(sup.minutes_to_tip-60).abs()
 sup=sup.sort_values(['_d','quote_ts']).drop_duplicates('leg_key').drop(columns='_d')
 sup['horizon']='primary'
 A['horizon']='alternate_'+A.horizon.astype(str)
 # Keep alternate snapshots only when they differ from the primary quote.
 K=pd.concat([G,sup,A],ignore_index=True)
 K=K.drop_duplicates(['leg_key','quote_ts'],keep='first').reset_index(drop=True)
 K,drop=cutoff(K)
 log('kalshi crossbook candidates',len(K),K.groupby(['sport','horizon']).size().to_dict())

 # Build exact contract keys.
 rows=[]
 for i,r in enumerate(K.itertuples()):
  m=M.get(r.game_key)
  if not m:continue
  team,line=parse_ticker(r.ticker,r.family)
  if not np.isfinite(line):continue
  # Require the stored Kalshi line to agree with the ticker-derived line.
  if r.family in ('Spread','Total') and pd.notna(r.line):
   stored=float(r.line)
   if r.family=='Total' and abs(stored-line)>1e-6:continue
   if r.family=='Spread' and abs(abs(stored)-line)>1e-6:continue
  if r.family=='Total':
   hl=line;yes_first=True
  else:
   tc=canon(r.sport,team);hc=canon(r.sport,m['home_code']);ac=canon(r.sport,m['away_code'])
   if tc==hc:yes_first=True;hl=-line if r.family=='Spread' else 0.
   elif tc==ac:yes_first=False;hl=line if r.family=='Spread' else 0.
   else:continue
  side_first=yes_first if r.side=='yes' else not yes_first
  rows.append((i,m['event_id'],float(hl),bool(side_first),m['commence'],m['sb_date']))
 X=pd.DataFrame(rows,columns=['i','event_id','home_line','side_first','commence','sb_date'])
 K=K.loc[X.i].reset_index(drop=True)
 for c in X.columns[1:]:K[c]=X[c].to_numpy()
 K['commence']=ts(K.commence);K['quote_ts']=ts(K.quote_ts)
 K=K[K.quote_ts.notna()&(K.quote_ts<K.commence)].reset_index(drop=True)
 K['kid']=np.arange(len(K))
 log('contract keys',len(K))

 events=events.copy()
 events['home_line']=events.home_line.astype(float)
 J=K[['kid','sport','event_id','family','home_line','quote_ts','commence']].merge(
   events[['sport','event_id','family','home_line','kind','snap','fair_first','n_books','fair_sd','sb_source']],
   on=['sport','event_id','family','home_line'],how='inner')
 J=J[J.snap<J.commence].copy()
 J['delta_min']=(J.snap-J.quote_ts).dt.total_seconds()/60
 J['abs_delta']=J.delta_min.abs()
 selections=[]
 def take(d,name,sort):
  if not len(d):return
  d=d.sort_values(sort,kind='stable').drop_duplicates('kid').copy()
  d['benchmark']=name
  selections.append(d[['kid','benchmark','kind','snap','fair_first','n_books','fair_sd','sb_source','delta_min']])
 close=J[(J.sb_source=='event_odds')&J.kind.isin(['close','close_alts'])].copy()
 close['pref']=close.kind.map({'close':0,'close_alts':1})
 take(close,'event_close',['kid','pref'])
 take(J[(J.sb_source=='event_odds')&(J.delta_min<=0)],'event_available_pregame',['kid','delta_min']) 
 # Latest available event odds: sort delta descending.
 selections_fix=selections[-1] if selections and selections[-1].benchmark.iloc[0]=='event_available_pregame' else None
 if selections_fix is not None:selections.pop()
 d=J[(J.sb_source=='event_odds')&(J.delta_min<=0)].sort_values(['kid','delta_min'],ascending=[True,False]).drop_duplicates('kid').copy()
 d['benchmark']='event_available_pregame'
 selections.append(d[['kid','benchmark','kind','snap','fair_first','n_books','fair_sd','sb_source','delta_min']])
 d=J[(J.sb_source=='game_snapshots')&(J.delta_min<=0)&(J.delta_min>=-120)].sort_values(['kid','delta_min'],ascending=[True,False]).drop_duplicates('kid').copy()
 d['benchmark']='snapshot_available_pregame'
 selections.append(d[['kid','benchmark','kind','snap','fair_first','n_books','fair_sd','sb_source','delta_min']])
 d=J[(J.sb_source=='game_snapshots')].sort_values(['kid','snap'],ascending=[True,False]).drop_duplicates('kid').copy()
 d['benchmark']='snapshot_last_pregame'
 selections.append(d[['kid','benchmark','kind','snap','fair_first','n_books','fair_sd','sb_source','delta_min']])
 Z=pd.concat(selections,ignore_index=True)
 D=Z.merge(K,on='kid',how='left',validate='many_to_one')
 D['sb_fair']=np.where(D.side_first,D.fair_first,1-D.fair_first)
 D['dislocation']=D.sb_fair-D.ask
 D=D.rename(columns={'snap':'sb_ts','kind':'sb_kind'})
 keep=['game_date','sport','game_key','leg_key','ticker','side','family','ask','bid','mid_prob','bid_ask_spread','hit','timing','source','minutes_to_tip','quote_ts','horizon','settlement_source','event_id','home_line','commence','sb_date','benchmark','sb_kind','sb_ts','sb_source','sb_fair','n_books','fair_sd','delta_min','dislocation']
 D=D[keep].copy()
 for c in ['quote_ts','commence','sb_ts']:D[c]=ts(D[c]).astype(str)
 D=D.sort_values(['benchmark','game_date','sport','leg_key','quote_ts']).reset_index(drop=True)
 D.to_parquet(OUT/'crossbook.parquet',index=False,compression='zstd')
 meta['crossbook_coverage']={
  'kalshi_primary_candidates':{f'{sp}|{fa}':int(n) for (sp,fa),n in K[K.horizon=='primary'].groupby(['sport','family']).size().items()},
  'joined':{f'{b}|{sp}|{fa}|{h}':int(n) for (b,sp,fa,h),n in D.groupby(['benchmark','sport','family','horizon']).size().items()},
  'mapped_games':len(M),'candidate_games':int(allgames.game_key.nunique())}
 log(pd.crosstab([D.benchmark,D.sport],D.family).to_string())
 savemeta()

if __name__=='__main__':
 for step in sys.argv[1:]:globals()[step]()
