#!/usr/bin/env python3
"""AFL-11: compact quote sequences and Dabble matching."""
import sys,json,re,csv,math,collections,shutil,hashlib
from pathlib import Path
import numpy as np,pandas as pd
sys.path.insert(0,str(Path(__file__).parent))
import afl8_build_inputs as a
from afl11_build_pockets import full,short,teamcode,matchgame,ts,imp
from afl7_build_spreads import canon
R=a.ROOT;F=a.F;MAXD=a.MAXD;OUT=F/'jobs/afl11_inputs';TMP=Path('/tmp/afl11_stage')
meta=json.load(open(OUT/'inputs_meta.json'))

def save(d,n):
 if 'game_date' in d:
  d=d[d.game_date.notna()&(d.game_date.astype(str)<=MAXD)].copy()
  assert (d.game_date.astype(str)<=MAXD).all()
 d.to_parquet(OUT/n,index=False,compression='zstd')
 print(n,len(d),(OUT/n).stat().st_size,flush=True)
 return d

def quotes():
 Q=pd.read_parquet(TMP/'quotes_combined.parquet')
 Q=Q[Q.game_date<=MAXD].copy()
 # Use exact recorded times; staged tipoffs were rounded to the nearest minute.
 # Drop any quote within 30 seconds of the rounded tipoff to remain strictly pregame.
 near=(Q.tip-Q.t)<=30
 meta['quotes_within_30s_of_tipoff_excluded']=int(near.sum())
 Q=Q[~near].copy()
 T=pd.read_parquet(TMP/'trades_raw.parquet')
 T['yes_price']=np.where(T.side.astype(str)=='yes',T.p_maker,T.p_taker)
 T=T[(T.yes_price>0)&(T.yes_price<1)].copy()
 base=Q[['ticker','side','tip','hit','game_date','sport','game_key']].drop_duplicates(['ticker','side'])
 tr=[]
 for side in ['yes','no']:
  x=T[['ticker','t','yes_price']].copy();x['side']=side
  x['trade_low']=x.yes_price if side=='yes' else 1-x.yes_price
  tr.append(x.drop(columns='yes_price'))
 tr=pd.concat(tr).groupby(['ticker','side','t'],as_index=False).trade_low.min()
 tr=tr.merge(base,on=['ticker','side'],how='inner')
 tr['bid']=np.nan;tr['ask']=np.nan;tr['source']='ess001_trades';tr['trade_last']=np.nan
 tr=tr[tr.t<tr.tip-30]
 Q['side']=Q.side.astype(str)
 Q=pd.concat([Q,tr[Q.columns]],ignore_index=True)
 Q=Q.sort_values(['ticker','side','t'],kind='stable').reset_index(drop=True)
 Q['leg_key']=Q.ticker+'|'+Q.side
 C=Q[['leg_key','ticker','side','tip','hit','game_date','sport','game_key']].drop_duplicates('leg_key').reset_index(drop=True)
 C['cid']=np.arange(len(C),dtype=np.int32)
 C['family']=[a.family_code(sp,t.split('-')[0]) for sp,t in zip(C.sport,C.ticker)]
 # Fixed chronological warm-up per sport.
 fw={}
 for sp,z in C.groupby('sport'):
  ds=sorted(z.game_date.unique());i=max(5,int(math.ceil(len(ds)*.25)))
  fw[sp]=ds[i] if i<len(ds) else '9999-12-31'
 C['is_forward']=[d>=fw[s] for s,d in zip(C.sport,C.game_date)]
 Q['cid']=Q.leg_key.map(C.set_index('leg_key').cid).astype(np.int32)
 sources=sorted(Q.source.unique())
 Q['src']=Q.source.map({s:i for i,s in enumerate(sources)}).astype(np.int8)
 # Preserve college last-trade prices only as separate touch evidence.
 Q['college_last']=Q.trade_last.astype('float32')
 E=Q[['cid','t','bid','ask','trade_low','college_last','src']].copy()
 for c in ['bid','ask','trade_low','college_last']:
  E[c]=np.round(E[c].astype(float)*10000).fillna(-1).astype(np.int16)
 E=E.sort_values(['cid','t'],kind='stable').reset_index(drop=True)
 save(C,'contracts.parquet');save(E,'quote_events.parquet')
 meta['quote_source_codes']={str(i):s for i,s in enumerate(sources)}
 meta['forward_start']=fw
 meta['quotes_final']=dict(events=len(E),contracts=len(C),games=int(C.game_key.nunique()),
   min_date=str(C.game_date.min()),max_date=str(C.game_date.max()),
   by_sport=C.groupby('sport').size().to_dict(),trade_events=len(tr),
   multi_observation_contracts=int((E.groupby('cid').size()>1).sum()))

FAM={'points':'PTS','rebounds':'REB','assists':'AST','threes':'3PM','three_pointers':'3PM',
 'shots_on_goal':'SOG','goals':'Goals','pass_yds':'Passing','passing_yards':'Passing',
 'rush_yds':'Rushing','rushing_yards':'Rushing','receiving_yards':'Receiving','reception_yds':'Receiving',
 'points_rebounds_assists':'PRA'}

def dabble():
 C=pd.read_parquet(OUT/'contracts.parquet');E=pd.read_parquet(OUT/'quote_events.parquet')
 M=pd.read_parquet(TMP/'quote_metadata.parquet')
 B=pd.read_parquet(a.safe(F/'jobs/afl8_inputs/fullboard_legs.parquet'),columns=['game_date','ticker','player_name','line'],filters=[('game_date','<=',MAXD)])
 B=B[B.ticker.notna()].drop_duplicates('ticker')
 names=dict(zip(M.ticker,M.player))
 lines=dict(zip(M.ticker,pd.to_numeric(M.line,errors='coerce')))
 for r in B.itertuples():
  if not isinstance(names.get(r.ticker),str) and isinstance(r.player_name,str):names[r.ticker]=r.player_name
  if (r.ticker not in lines or pd.isna(lines[r.ticker])) and pd.notna(r.line):lines[r.ticker]=r.line

 # Historical player names allow matching early Kalshi tickers without quote metadata.
 histnames=collections.defaultdict(set)
 n=pd.read_parquet(a.safe(F/'jobs/afl2_inputs/track_b_nhl/fs_nhl_dataset.parquet'),columns=['date','name'],filters=[('date','<=',MAXD)])
 histnames['NHL'].update(n.name.dropna().unique())
 fs=pd.read_parquet(a.safe(F/'jobs/afl1_inputs/fs_legs.parquet'),columns=['date','sport','entity'],filters=[('date','<=',MAXD)])
 for sp,z in fs.groupby('sport'):histnames[sp].update(z.entity.dropna().unique())

 rows=[];dropped=collections.Counter()
 def add(sport,start,observed,player,market,side,line,origin,slip=None,mult=None,sb=None,game=None,team=None):
  sp={'cfb':'NCAAF','cbb':'NCAAB'}.get(str(sport).lower(),str(sport).upper())
  if sp not in a.CORE:dropped['noncore']+=1;return
  try:
   st=pd.Timestamp(start);ob=pd.Timestamp(observed)
   if st.tzinfo is None or ob.tzinfo is None:raise ValueError()
  except Exception:dropped['bad_time']+=1;return
  if pd.isna(st) or pd.isna(ob):dropped['bad_time']+=1;return
  dt=st.tz_convert('America/New_York').strftime('%Y-%m-%d')
  if dt>MAXD or ob.tz_convert('America/Los_Angeles').strftime('%Y-%m-%d')>MAXD:
   dropped['future']+=1;return
  if not ob<st:dropped['not_pregame']+=1;return
  fam=FAM.get(str(market))
  if sp=='NHL' and market=='points':fam='NHL Points'
  if not fam:dropped['unsupported_market']+=1;return
  sd={'more':'yes','over':'yes','yes':'yes','less':'no','under':'no','no':'no'}.get(str(side).lower())
  if not sd:dropped['bad_side']+=1;return
  try:line=float(line)
  except:return
  def fnum(v):
   try:
    v=float(v);return v if np.isfinite(v) else np.nan
   except:return np.nan
  rows.append(dict(game_date=dt,sport=sp,player=str(player),family=fam,side=sd,line=line,origin=origin,
    slip_id=str(slip) if slip is not None else '',observed=ob.timestamp(),tip=st.timestamp(),
    dabble_leg_multiplier=fnum(mult),logged_sb=fnum(sb),dabble_game=str(game or ''),team=str(team or '')))

 for p in sorted((R/'data/dabble_board').glob('board_*.json')):
  m=re.search(r'board_(\d{4}-\d{2}-\d{2})',p.name)
  if not m or m.group(1)>MAXD:continue
  j=json.load(open(a.safe(p)))
  for r in j.get('rows',[]):
   for side,flag,price,other in [('more','over','over_price','under_price'),('less','under','under_price','over_price')]:
    if r.get(flag):
     add(r.get('league'),r.get('start_utc'),j['fetched_at'],r.get('player'),r.get('stat'),side,r.get('line'),'dabble_public_board',game=r.get('game'))

 with a.safe(R/'research/dabble_tracking/picks_log.jsonl').open() as f:
  for l in f:
   m=re.search(r'"start_utc"\s*:\s*"([^"]+)"',l)
   if not m:continue
   try:
    if pd.Timestamp(m.group(1)).tz_convert('America/New_York').strftime('%Y-%m-%d')>MAXD:
     dropped['future']+=1;continue
   except Exception:continue
   r=json.loads(l)
   if r.get('superseded') or r.get('not_adopted') or r.get('replaced'):
    dropped['superseded_pick']+=1;continue
   add(r.get('sport'),r.get('start_utc'),r.get('frozen_at'),r.get('player'),r.get('market'),r.get('side'),r.get('line'),
       'dabble_frozen_picks',slip=r.get('slip_id'),mult=r.get('multiplier'),sb=r.get('market_novig_p'),game=r.get('game'),team=r.get('team'))

 p=R/'research/dabble_tracking/dabble_offered_pool_2026-12-08.json'
 j=json.load(open(a.safe(p)))
 for r in j.get('entries',[]):
  # Only screenshot-verified multipliers are treated as observed per-leg multipliers.
  mult=r.get('est_multiplier') if r.get('confidence')=='screenshot_verified' else None
  add(r.get('league'),r.get('start_utc'),j['built_pt'],r.get('player'),r.get('stat'),r.get('side'),r.get('line'),
      'dabble_offered_pool',mult=mult,game=r.get('game'))

 for p in sorted((R/'research/dabble_tracking/slips').glob('*.json')):
  m=re.search(r'(20\d\d-\d\d-\d\d)',p.name)
  if not m or m.group(1)>MAXD:continue
  j=json.load(open(a.safe(p)))
  if not isinstance(j,dict):continue
  observed=next((j.get(k) for k in ['delivered_at','built_at','created_at','built_at_pt','board_fetched_at'] if isinstance(j.get(k),str)),None)
  if not observed:continue
  for l in j.get('legs',[]) or []:
   if not isinstance(l,dict):continue
   if l.get('period') not in (None,'full_game','full','game'):continue
   market=l.get('stat') or l.get('market') or ''
   market=str(market).replace('PROP:','').replace('player_','')
   if market not in FAM:
    alt=str(l.get('market') or '').replace('PROP:','').replace('player_','')
    market=alt
   mult=l.get('app_multiplier')
   if isinstance(mult,str):
    try:mult=float(mult.lower().replace('x','').strip())
    except:mult=None
   sb=l.get('books_fair_p')
   if sb is None:sb=l.get('pinnacle_fair_p')
   add(l.get('league') or j.get('sport'),l.get('start_utc'),observed,l.get('player'),market,l.get('side') or l.get('selection'),
       l.get('line'),'dabble_saved_slips',slip=j.get('slip_id') or p.stem,mult=mult,sb=sb,game=l.get('game'),team=l.get('team'))

 D=pd.DataFrame(rows)
 D=D.sort_values('observed').drop_duplicates(['origin','slip_id','game_date','sport','player','family','side','line'],keep='first')
 print('dabble offers',D.groupby('origin').size().to_dict(),flush=True)

 # Index Kalshi contracts by date, sport, family, line, side.
 idx=collections.defaultdict(list)
 for r in C.itertuples():
  if r.family in ['ML','Spread','Total']:continue
  pp=r.ticker.split('-')
  if len(pp)<4:continue
  line=lines.get(r.ticker,np.nan)
  if pd.isna(line):
   try:line=float(pp[-1])-.5
   except:continue
  idx[(r.game_date,r.sport,r.family,round(float(line),3),r.side)].append(r.cid)
 Cr={int(r['cid']):r for r in C[['cid','ticker','tip','game_key','hit']].to_dict('records')}
 from types import SimpleNamespace
 Cr={k:SimpleNamespace(**v) for k,v in Cr.items()}
 # Quote-only events grouped for lookup.
 EQ=E[E.bid>=0].copy()
 groups={int(k):v for k,v in EQ[EQ.cid.isin(set(c for key in [] for c in []))].groupby('cid')} if False else None
 matched=[]
 candidates=[]
 for i,r in enumerate(D.itertuples()):
  cs=idx.get((r.game_date,r.sport,r.family,round(r.line,3),r.side),[])
  good=[]
  for cid in cs:
   c=Cr[cid]
   nm=names.get(c.ticker)
   if isinstance(nm,str) and nm:
    ok=full(nm)==full(r.player)
   else:
    code=re.sub(r'\d+$','',c.ticker.split('-')[2]).lower()
    sh=short(r.player)
    ok=bool(sh and code.endswith(sh) and len(code)-len(sh) in (2,3,4))
   if ok:good.append(cid)
  # Prefer non-protected exact market; avoid ambiguous duplicates.
  if len(good)>1:
   plain=[cid for cid in good if 'PROT' not in Cr[cid].ticker.split('-')[0]]
   good=plain if plain else good
  if len(good)==1:candidates.append((i,good[0]))
 need=set(cid for _,cid in candidates)
 groups={int(k):v for k,v in EQ[EQ.cid.isin(need)].groupby('cid')}
 for i,cid in candidates:
  r=D.iloc[i].to_dict();c=Cr[cid];q=groups.get(cid)
  if q is None:continue
  tip=min(float(r['tip']),float(c.tip))
  # First Kalshi observation at or after the Dabble observation, within 60 minutes.
  # This is a simultaneous-availability decision time; no earlier stale Kalshi price is used.
  z=q[(q.t>=r['observed'])&(q.t<=r['observed']+3600)&(q.t<tip)&(q.bid>0)&(q.ask<10000)]
  timing='kalshi_at_or_after_dabble'
  if not len(z):
   # Otherwise use the latest Kalshi quote no more than 60 minutes before the Dabble observation.
   z=q[(q.t<r['observed'])&(q.t>=r['observed']-3600)&(q.t<tip)&(q.bid>0)&(q.ask<10000)].tail(1)
   timing='kalshi_before_dabble'
  if not len(z):continue
  z=z.iloc[0]
  r.update(cid=cid,ticker=c.ticker,game_key=c.game_key,hit=int(c.hit),bid=z.bid/10000,ask=z.ask/10000,
    quote_t=float(z.t),decision_t=max(float(z.t),float(r['observed'])),tip=tip,match_timing=timing)
  matched.append(r)
 X=pd.DataFrame(matched)
 X['mid_prob']=(X.bid+X.ask)/2
 assert (X.decision_t<X.tip).all() and (X.quote_t<X.tip).all()

 # Sportsbook props: pair Over/Under within bookmaker and snapshot, then median across books.
 S=pd.read_parquet(a.safe(R/'research/runpod_gpu/batch12_build/data/sharp_event_odds.parquet'),
   filters=[('market','in',['player_points','player_rebounds','player_assists','player_threes','player_shots_on_goal','player_goals','player_pass_yds','player_rush_yds','player_reception_yds','player_points_alternate','player_rebounds_alternate','player_assists_alternate','player_threes_alternate','player_pass_yds_alternate','player_rush_yds_alternate','player_reception_yds_alternate'])])
 print('matched before sportsbook',len(X),flush=True)
 S['ct']=ts(S.commence_time);S['st']=ts(S.snapshot_ts)
 S['game_date']=S.ct.dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
 S=S[S.game_date.notna()&(S.game_date<=MAXD)&(S.st<S.ct)&S.market.astype(str).str.startswith('player_')].copy()
 smap={'player_points':'PTS','player_rebounds':'REB','player_assists':'AST','player_threes':'3PM',
 'player_shots_on_goal':'SOG','player_goals':'Goals','player_pass_yds':'Passing','player_rush_yds':'Rushing','player_reception_yds':'Receiving'}
 S['sport']=S.sport.str.upper()
 S['family']=S.market.astype(str).str.replace('_alternate','',regex=False).map(smap)
 S.loc[(S.sport=='NHL')&(S.family=='PTS'),'family']='NHL Points'
 S=S[S.family.notna()&S.outcome.isin(['Over','Under'])].copy()
 S=S[~S.bookmaker.astype(str).str.lower().isin(['kalshi','polymarket','betfair_ex_eu','betfair_ex_uk','matchbook','smarkets'])]
 S['imp']=imp(S.price);S['pn']=S.player.map(full)
 keys=['sport','game_date','family','pn','point','event_id','kind','st','bookmaker']
 pv=S.pivot_table(index=keys,columns='outcome',values='imp',aggfunc='median').dropna().reset_index()
 pv=pv[(pv.Over+pv.Under).between(.95,1.25)]
 pv['fair_yes']=pv.Over/(pv.Over+pv.Under)
 cons=pv.groupby(['sport','game_date','family','pn','point','st'],as_index=False).agg(fair_yes=('fair_yes','median'),n_books=('bookmaker','nunique'))
 si={k:v.sort_values('st') for k,v in cons.groupby(['sport','game_date','family','pn','point'])}
 close=[];avail=[];nb=[]
 for r in X.itertuples():
  z=si.get((r.sport,r.game_date,r.family,full(r.player),r.line))
  if z is None:
   close.append(np.nan);avail.append(np.nan);nb.append(0);continue
  z=z[z.st.map(lambda x:x.timestamp())<r.tip]
  if not len(z):
   close.append(np.nan);avail.append(np.nan);nb.append(0);continue
  last=z.iloc[-1];v=float(last.fair_yes)
  close.append(v if r.side=='yes' else 1-v);nb.append(int(last.n_books))
  zz=z[z.st.map(lambda x:x.timestamp())<=r.decision_t]
  if len(zz):
   v=float(zz.iloc[-1].fair_yes);avail.append(v if r.side=='yes' else 1-v)
  else:avail.append(np.nan)
 X['sb_close']=close;X['sb_available']=avail;X['sb_books']=nb
 save(X,'dabble_matched.parquet')

 # Actual settled Dabble results, excluding noncore or unknown sports.
 L=[]
 with a.safe(R/'data/real_bets/dabble_ledger.csv').open() as f:
  for r in csv.DictReader(f):
   if r['date']<=MAXD and r['event_date'] and r['event_date']<=MAXD and r['league'].upper() in a.CORE:
    L.append(dict(game_date=r['event_date'],sport=r['league'].upper(),slip_id=r['slip_id'],leg_number=r['leg_number'],
      player=r['player'],market=r['market'],line=r['line'],side=r['side'],result=r['result']))
 save(pd.DataFrame(L),'dabble_actual_ledger.parquet')
 res=pd.read_csv(a.safe(R/'research/dabble_tracking/results_ledger.csv'))
 res=res[res.date.astype(str)<=MAXD].copy().rename(columns={'date':'game_date'})
 save(res,'dabble_actual_results.parquet')

 rf=pd.read_parquet(a.safe(F/'jobs/afl10_inputs/rfq_fills.parquet'))
 rf=rf[(rf.date<=MAXD)&(rf.max_game_date.isna()|(rf.max_game_date.astype(str)<=MAXD))].copy()
 rf=rf[rf.sports.astype(str).map(lambda s:set(s.split('+'))<=set(a.CORE))].copy()
 rf['game_date']=rf.date.astype(str)
 save(rf[['game_date','posted_mult','filled_mult','n_legs','sports','ratio']],'rfq_fills.parquet')
 shutil.copy2(a.safe(R/'data/dabble_payouts.json'),OUT/'dabble_payouts.json')

 # Sportsbook consensus for game-line sequences, used as a benchmark in steam analysis.
 CX=pd.read_parquet(a.safe(F/'jobs/afl10_inputs/crossbook.parquet'),filters=[('game_date','<=',MAXD)])
 CX=CX[CX.benchmark.isin(['event_close','snapshot_last_pregame','event_available_pregame','snapshot_available_pregame'])].copy()
 CX=CX[['game_date','sport','game_key','ticker','side','benchmark','sb_ts','sb_date','sb_source','sb_fair','n_books','commence']].drop_duplicates()
 CX=CX[ts(CX.sb_ts)<ts(CX.commence)]
 save(CX,'sportsbook_sequences.parquet')

 inv=[]
 for l in open('/tmp/afl11_files.txt'):
  size,p=l.strip().split(' ',1)
  if 'dabble' in p.lower():
   dates=re.findall(r'20\d\d-\d\d-\d\d',p)
   if any(d>MAXD for d in dates):continue
   if Path(p).suffix in ['.json','.jsonl','.csv','.parquet']:
    inv.append(dict(path=p,bytes=int(size)))
 pd.DataFrame(inv).to_csv(OUT/'dabble_inventory.csv',index=False)
 meta['dabble']=dict(inventory_files=len(inv),offer_rows=D.groupby('origin').size().to_dict(),
   matched_rows=X.groupby('origin').size().to_dict(),matched_unique_contracts=int(X.cid.nunique()),
   matched_sportsbook_close=int(X.sb_close.notna().sum()),matched_sportsbook_available=int(X.sb_available.notna().sum()),
   dropped=dict(dropped))
 json.dump(meta,open(OUT/'inputs_meta.json','w'),indent=2,default=str)
 print(json.dumps(meta['dabble'],indent=2))

if __name__=='__main__':
 if 'dabble' not in sys.argv[1:]:quotes()
 dabble()
