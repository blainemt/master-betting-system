#!/usr/bin/env python3
"""AFL-8 staging from safe research exports only."""
import os, sys, json, re, hashlib, shutil, collections, unicodedata, math
from pathlib import Path
import numpy as np, pandas as pd, pyarrow.parquet as pq

ROOT=Path('/workspace/master-betting')
F=ROOT/'research/agent37_fleet'
OUT=F/'jobs/afl8_inputs'
OUT.mkdir(exist_ok=True)
MAXD='2026-12-26'
CORE=['NBA','NFL','NHL','NCAAB','NCAAF','MLB']
MON={m:i+1 for i,m in enumerate(['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'])}
meta={'version':'AFL-8','cutoff_inclusive':MAXD,'sources':{},'dropped_future_or_undated':{}}

def safe(p):
 p=Path(p)
 if not p.is_absolute():p=ROOT/p
 low=str(p).lower()
 assert p.suffix.lower() in ['.parquet','.jsonl','.json','.csv'],p
 assert not any(x in p.name.lower() for x in ['.db','.sqlite','-wal','-shm','api_key',':8787']),p
 assert not p.is_symlink(),p
 return p

def code_date(s):
 if not isinstance(s,str):return None
 m=re.search(r'(?:^|-)(\d\d)([A-Z]{3})(\d\d)',s)
 if not m or m.group(2) not in MON:return None
 return f'20{m.group(1)}-{MON[m.group(2)]:02d}-{int(m.group(3)):02d}'

def sport_of(t):
 s=str(t or '').upper()
 for pre,sp in [('KXNBA','NBA'),('KXNHL','NHL'),('KXNFL','NFL'),('KXNCAAMB','NCAAB'),('KXNCAAB','NCAAB'),('KXNCAAF','NCAAF'),('KXMLB','MLB')]:
  if s.startswith(pre):return sp
 return None

def norm(s):
 s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower()
 return re.sub('[^a-z0-9]','',s)

def family_code(sp,s):
 s=str(s or '').upper()
 for pre in ['KXNCAAMB','KXNCAAB','KXNCAAF','KXNBA','KXNFL','KXNHL','KXMLB']:
  if s.startswith(pre):s=s[len(pre):];break
 s=s.replace('PROT','')
 if 'SPREAD' in s:return 'Spread'
 if s.endswith('GAME') or s in ('1H','1Q','ML','MONEYLINE'):return 'ML'
 if 'TOTAL' in s:return 'Total'
 if 'SOG' in s or 'SHOT' in s:return 'SOG'
 if 'GOAL' in s:return 'Goals'
 if sp=='NFL':
  if 'PASS' in s:return 'Passing'
  if 'RSH' in s or 'RUSH' in s:return 'Rushing'
  if 'REC' in s:return 'Receiving'
 if s in ('PTS','POINTS'):return 'NHL Points' if sp=='NHL' else 'PTS'
 if s in ('REB','REBOUNDS'):return 'REB'
 if s in ('AST','ASSISTS'):return 'AST'
 if s=='PRA':return 'PRA'
 if s in ('3PT','3PM','THREES'):return '3PM'
 if s in ('BLK','BLOCKS'):return 'Blocks'
 if s in ('STL','STEALS'):return 'Steals'
 return 'Other'

def cutoff(d,col,name):
 v=d[col].astype('string')
 ok=v.notna() & v.str.match(r'^\d{4}-\d{2}-\d{2}$',na=False) & (v<=MAXD)
 ok=ok.fillna(False).astype(bool)
 meta['dropped_future_or_undated'][name]=int(meta['dropped_future_or_undated'].get(name,0)+(~ok).sum())
 return d.loc[ok].copy()

def read_cut(p,col,cols=None,coded=False):
 p=safe(p)
 schema=pq.ParquetFile(p).schema_arrow.names
 cols=list(dict.fromkeys(([col] if cols is None else cols)+[col]))
 # Read date column first, then use predicate pushdown so later outcomes are not loaded.
 dates=pd.read_parquet(p,columns=[col])[col]
 if coded:
  mp={x:code_date(x) for x in dates.dropna().unique()}
  ds=dates.map(mp)
 else:ds=dates.astype('string').str[:10]
 ok=ds.notna()&(ds<=MAXD)
 ok=ok.fillna(False).astype(bool)
 name=str(p.relative_to(ROOT))
 meta['dropped_future_or_undated'][name]=int((~ok).sum())
 allowed=dates[ok].drop_duplicates().tolist()
 if not allowed:return pd.DataFrame(columns=cols)
 d=pd.read_parquet(p,columns=cols,filters=[(col,'in',allowed)])
 return d

def ts(s):
 return pd.to_datetime(s,utc=True,errors='coerce',format='mixed')

def ticker_frame(d,source,priority):
 d=d.copy()
 d=d[d.ticker.notna()].copy()
 d['ticker']=d.ticker.astype(str)
 parts=d.ticker.str.split('-')
 d['series']=parts.str[0]
 d['game']=parts.str[1]
 d['sport']=d.ticker.map(sport_of)
 d['game_date']=d.ticker.map(code_date)
 d=cutoff(d,'game_date',source+':ticker')
 d=d[d.sport.isin(CORE)&d.game.notna()].copy()
 parts=d.ticker.str.split('-')
 d['side']=d.side.astype(str).str.lower()
 d=d[d.side.isin(['yes','no'])].copy()
 parts=d.ticker.str.split('-')
 d['family']=[family_code(a,b) for a,b in zip(d.sport,d.series)]
 is_game=d.family.isin(['ML','Spread','Total'])
 third=parts.str[2]
 d['player_key']=np.where(~is_game & third.notna(),d.sport+':'+third.fillna(''),None)
 d['nba_prot_yes']=(d.sport=='NBA')&d.series.str.contains('PROT')&(d.side=='yes')
 d['nba_pts_yes']=(d.sport=='NBA')&d.series.str.startswith('KXNBAPTS')&(d.side=='yes')
 d['game_key']=d.sport+':'+d.game
 d['leg_key']=d.ticker+'|'+d.side
 d['source']=source
 d['priority']=priority
 d['price_type']='real_kalshi_ask'
 for c in ['bid','minutes_to_tip','player_name']:
  if c not in d:d[c]=np.nan if c!='player_name' else None
 return d

COLS=['game_date','sport','game_key','leg_key','ticker','side','family','player_key','player_name','line','ask','bid','hit','nba_prot_yes','nba_pts_yes','timing','source','priority','price_type','minutes_to_tip']

def finish(d,source):
 d=d.copy()
 d['ask']=pd.to_numeric(d.ask,errors='coerce').astype(float)
 d['bid']=pd.to_numeric(d.bid,errors='coerce').astype(float)
 d['hit']=pd.to_numeric(d.hit,errors='coerce')
 n0=len(d)
 d=d[d.ask.gt(0)&d.ask.lt(1)&d.hit.isin([0,1])].copy()
 d['hit']=d.hit.astype(int)
 if 'line' not in d:d['line']=np.nan
 d['line']=pd.to_numeric(d.line,errors='coerce').astype(float)
 d=d[COLS]
 meta['sources'][source]={'rows_before_valid_filter':int(n0),'valid_rows':int(len(d)),
   'by_sport':{str(k):int(v) for k,v in d.sport.value_counts().items()},
   'min_date':str(d.game_date.min()) if len(d) else None,'max_date':str(d.game_date.max()) if len(d) else None}
 print(source,meta['sources'][source],flush=True)
 return d

def expand_yes_no(d,result):
 a=d.copy();a['side']='yes';a['ask']=a.yes_ask;a['bid']=a.yes_bid
 b=d.copy();b['side']='no'
 b['ask']=1-pd.to_numeric(b.yes_bid,errors='coerce')
 b['bid']=1-pd.to_numeric(b.yes_ask,errors='coerce')
 a['hit']=np.where(a[result]=='yes',1,np.where(a[result]=='no',0,np.nan))
 b['hit']=np.where(b[result]=='no',1,np.where(b[result]=='yes',0,np.nan))
 return pd.concat([a,b],ignore_index=True)

def choose_snapshot(d):
 # Fixed choice nearest 60 minutes before start; independent of price and outcome.
 d=d[d.minutes_to_tip>0].copy()
 d['_dist']=(d.minutes_to_tip-60).abs()
 d=d.sort_values(['_dist','minutes_to_tip'],ascending=[True,False],kind='stable')
 return d.drop_duplicates(['ticker','side']).drop(columns='_dist')

def build_board():
 parts=[]
 # Settlements: skip future tickers before using their result.
 results={};conflicts=set()
 fut=0
 with safe('research/forward_tracker/results.jsonl').open() as f:
  for line in f:
   m=re.search(r'"ticker"\s*:\s*"([^"]+)"',line)
   if not m:continue
   t=m.group(1);dt=code_date(t)
   if not dt or dt>MAXD:
    fut+=1;continue
   r=json.loads(line)
   res=r.get('result')
   if res in ('yes','no'):
    if t in results and results[t]!=res:conflicts.add(t)
    results[t]=res
 for t in conflicts:results.pop(t,None)
 meta['dropped_future_or_undated']['research/forward_tracker/results.jsonl']=fut
 meta['conflicting_settlements_excluded']=len(conflicts)

 # Raw safe quote-time exports, including Dec 26.
 qdir=ROOT/'research/model_continuous/quote_time_log/log'
 raw=[]
 qcols=['sport','ticker','game_start_utc','snapshot_ts_utc','minutes_to_tip','pregame','side','bid','ask','ask_valid','model_source','line','player']
 nfiles=0
 for p in sorted(qdir.glob('*.parquet')):
  # Skip snapshots captured on Dec 27 PT or later.
  m=re.search(r'snap_(\d{8})T(\d{4})Z',p.name)
  if m:
   cap=pd.to_datetime(m.group(1)+m.group(2),format='%Y%m%d%H%M',utc=True).tz_convert('America/Los_Angeles')
   if cap.strftime('%Y-%m-%d')>MAXD:continue
  p=safe(p);nfiles+=1
  names=pq.ParquetFile(p).schema_arrow.names
  d=pd.read_parquet(p,columns=[c for c in qcols if c in names])
  for c in qcols:
   if c not in d:d[c]=None
  d=d[d.ticker.notna()].copy()
  tick=d.ticker.astype(str)
  uniq=pd.Series(tick.unique())
  dm={t:code_date(t) for t in uniq}
  dt=tick.map(dm)
  bad=dt.isna()|(dt>MAXD)
  meta['dropped_future_or_undated']['quote_time_log']=int(meta['dropped_future_or_undated'].get('quote_time_log',0)+bad.sum())
  d=d[~bad].copy()
  d=d[d.ticker.isin(results.keys())]
  if not len(d):continue
  d['minutes_to_tip']=pd.to_numeric(d.minutes_to_tip,errors='coerce')
  start=ts(d.game_start_utc);snap=ts(d.snapshot_ts_utc)
  d=d[d.pregame.fillna(False).astype(bool)&(d.minutes_to_tip>0)&(snap<start)]
  d=d[~d.model_source.astype(str).str.lower().str.contains('translated')]
  d=d[d.ask_valid.fillna(True).astype(bool)]
  d['ask']=pd.to_numeric(d.ask,errors='coerce');d['bid']=pd.to_numeric(d.bid,errors='coerce')
  d=d[d.ask.gt(0)&d.ask.lt(1)&d.bid.gt(0)&(d.ask>=d.bid)]
  if not len(d):continue
  d=choose_snapshot(d)
  d=d[['ticker','side','ask','bid','minutes_to_tip','line','player']].copy()
  raw.append(d)
 print('raw quote files',nfiles,flush=True)
 meta['raw_quote_files_read']=nfiles
 if raw:
  d=pd.concat(raw,ignore_index=True)
  d=choose_snapshot(d)
  d['hit']=[int(results[t]==s) for t,s in zip(d.ticker,d.side)]
  d['player_name']=d.player
  d['timing']='pregame'
  parts.append(finish(ticker_frame(d,'quote_time_log',0),'quote_time_log'))
 del raw

 # Previously settled panel fills any gaps.
 p='research/freebuff_runs/xres037_work/panel_settled.parquet'
 d=read_cut(p,'slate_et',['ticker','side','slate_et','minutes_to_tip','ts','bid','ask','model_source','hit'])
 d=d[~d.model_source.astype(str).str.lower().str.contains('translated')]
 d=choose_snapshot(d);d['timing']='pregame'
 parts.append(finish(ticker_frame(d,'xres037_panel_settled',1),'xres037_panel_settled'))

 # Earlier NBA/NHL game lines.
 p='research/model_continuous/nightly_2026-12-09/joined.parquet'
 d=read_cut(p,'date',['ticker','side','date','line','ask','bid','y','fetched_at','start_utc'])
 start=ts(d.start_utc);snap=ts(d.fetched_at)
 d['minutes_to_tip']=(start-snap).dt.total_seconds()/60
 d=d[d.minutes_to_tip>0].copy()
 d=choose_snapshot(d)
 d['hit']=d.y;d['timing']='pregame'
 parts.append(finish(ticker_frame(d,'nightly_game_lines',2),'nightly_game_lines'))

 # NFL props candles.
 p='research/strategy_lab/exp172_nfl_sides.parquet'
 d=read_cut(p,'date',['ticker','date','kick','candle_end','yes_bid','yes_ask','result'],coded=True)
 d['minutes_to_tip']=(d.kick-d.candle_end)/60
 d=d[d.minutes_to_tip>0].copy()
 d=expand_yes_no(d,'result');d['timing']='pregame'
 parts.append(finish(ticker_frame(d,'nfl_pregame_candles',2),'nfl_pregame_candles'))

 # College pregame candles, current season only.
 p='research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet'
 pp=safe(p)
 base=pd.read_parquet(pp,columns=['ticker'])
 uniq=base.ticker.dropna().unique()
 dm={t:code_date(t) for t in uniq}
 allowed=[t for t,v in dm.items() if v and '2026-08-01'<=v<=MAXD]
 meta['dropped_future_or_undated'][p]=int(base.ticker.map(dm).fillna('9999').gt(MAXD).sum())
 d=pd.read_parquet(pp,columns=['ticker','scheduled_start_utc','result','floor_strike','horizon','candle_end_utc','yes_bid','yes_ask'],filters=[('ticker','in',allowed)])
 start=ts(d.scheduled_start_utc);snap=ts(d.candle_end_utc)
 d['minutes_to_tip']=(start-snap).dt.total_seconds()/60
 d=d[(d.minutes_to_tip>0)&d.horizon.isin(['last','t6'])].copy()
 d['line']=d.floor_strike
 d=expand_yes_no(d,'result')
 d['ask']=pd.to_numeric(d.ask,errors='coerce');d['bid']=pd.to_numeric(d.bid,errors='coerce')
 d=d[d.ask.gt(0)&d.ask.lt(1)&d.bid.gt(0)&(d.ask>=d.bid)]
 d=choose_snapshot(d);d['timing']='pregame'
 parts.append(finish(ticker_frame(d,'college_pregame_candles',3),'college_pregame_candles'))

 # Forward Kalshi export has no per-row timing; retain as lower-priority unknown timing,
 # consistent with AFL-7, and provide confirmed-pregame sensitivity.
 p='research/agent37_fleet/jobs/afl4_priced_inputs/track_a/fs_forward.parquet'
 d=read_cut(p,'date',['sport','date','gid','entity','player_key','market','side','line','ask','hit','price_source'])
 d=d[(d.price_source=='kalshi_ask')&d.sport.isin(CORE)].copy()
 f=pd.DataFrame({
  'game_date':d.date.astype(str),'sport':d.sport,'game_key':d.sport+':'+d.gid.astype(str),
  'ticker':None,'side':d.side.str.lower(),'family':[family_code(a,b) for a,b in zip(d.sport,d.market)],
  'player_name':d.entity,'line':d.line,'ask':d.ask,'bid':np.nan,'hit':d.hit,
  'timing':'unknown','source':'fs_forward','priority':4,'price_type':'real_kalshi_ask','minutes_to_tip':np.nan})
 f['leg_key']='FS|'+f.game_key+'|'+d.entity.fillna('').astype(str)+'|'+d.market.astype(str)+'|'+d.line.astype(str)+'|'+f.side
 f['player_key']=np.where(~f.family.isin(['ML','Spread','Total']),f.sport+':name:'+d.player_key.fillna(d.entity).fillna('').map(norm),None)
 f['nba_prot_yes']=False
 f['nba_pts_yes']=(f.sport=='NBA')&(f.family=='PTS')&(f.side=='yes')
 parts.append(finish(f,'fs_forward'))

 B=pd.concat(parts,ignore_index=True)
 B=B.sort_values('priority',kind='stable')
 # Cross-source outcome consistency audit.
 dup=B[B.duplicated(['leg_key','game_date'],keep=False)]
 if len(dup):
  g=dup.groupby(['source','leg_key']).size()
  cons=dup.groupby(['leg_key','game_date']).hit.nunique()
  meta['cross_source_outcome_conflicts']=int((cons>1).sum())
  badkeys=set(cons[cons>1].index)
  B=B[[ (a,b) not in badkeys for a,b in zip(B.leg_key,B.game_date) ]] if badkeys else B
 B=B.drop_duplicates(['leg_key','game_date'],keep='first').copy()

 # Remove fs_forward duplicates of ticker-based contracts using player names.
 # NFL/NHL fs player names are sometimes codes.
 primary=B[B.source!='fs_forward']
 fs=B[B.source=='fs_forward'].copy()
 def pnorm(v):
  return norm(v) if isinstance(v,str) and v else ''
 def linekey(v):
  if pd.isna(v):return ''
  return f'{math.ceil(float(v)-1e-6):d}'
 keys=set()
 for r in primary.itertuples():
  if r.family in ('ML','Spread','Total'):
   keys.add((r.game_key,r.family,r.side,linekey(r.line)))
  else:
   pn=pnorm(r.player_name)
   if pn:keys.add((r.game_key,r.family,r.side,linekey(r.line),pn))
   if isinstance(r.player_key,str):
    keys.add((r.game_key,r.family,r.side,linekey(r.line),norm(r.player_key.split(':',1)[1])))
 keep=[]
 for r in fs.itertuples():
  if r.family in ('ML','Spread','Total'):
   k=(r.game_key,r.family,r.side,linekey(r.line))
  else:k=(r.game_key,r.family,r.side,linekey(r.line),pnorm(r.player_name))
  keep.append(k not in keys)
 meta['fs_forward_duplicates_removed']=int(len(keep)-sum(keep))
 B=pd.concat([primary,fs[np.array(keep,bool)]],ignore_index=True)

 # Canonicalize player identities for fs rows where possible is unnecessary across games;
 # within a game only one leg is allowed anyway.
 B=B.sort_values(['game_date','sport','leg_key'],kind='stable').reset_index(drop=True)
 for c in ['ticker','player_key','player_name']:
  B[c]=B[c].astype('string')
 B['game_date']=B.game_date.astype(str)
 return B


def build_selected():
 sys.path.insert(0,str(F/'jobs'))
 import afl7_worker as w
 p=safe(F/'jobs/afl7_inputs/ticket_legs.parquet')
 T=pd.read_parquet(p)
 for c in ['game_date','slate_date_ticket']:
  if c=='slate_date_ticket':
   bad=T[c].notna()&(T[c].astype(str)>MAXD)
   meta['dropped_future_or_undated']['ticket_legs:'+c]=int(bad.sum())
   T=T[~bad]
  else:T=cutoff(T,c,'ticket_legs:'+c)
 T=T[T.sport.isin(CORE)].copy()
 T.to_parquet(OUT/'ticket_legs.parquet',index=False)
 os.environ['AFL8_SELECTED']=str(OUT/'ticket_legs.parquet')
 w.find=lambda name: OUT/name
 L=w.load()
 D=w.pregame(L)
 S=pd.DataFrame({
  'game_date':D.game_date.astype(str),'sport':D.sport,'game_key':D.game_key,'leg_key':D.leg_key,
  'ticker':D.market_ticker,'side':D.side.str.lower(),
  'family':[w.family(r) for r in D.itertuples()],
  'player_key':D.player_key,'player_name':None,'line':D.line,'ask':D.ask,'bid':np.nan,'hit':D.hit,
  'nba_prot_yes':D.nba_prot_yes,'nba_pts_yes':D.nba_pts_yes,'timing':D.timing,
  'source':'afl7_ticket_legs','priority':0,'price_type':'real_kalshi_ask','minutes_to_tip':np.nan})
 # Preserve AFL-7 row order for identical tie behavior; worker sorts by leg_key as AFL-7 daily_tickets
 # uses stable sort. AFL-7 pick_anchor itself is stable on original order.
 S=S.reset_index(drop=True)
 for c in ['ticker','player_key','player_name']:S[c]=S[c].astype('string')
 return T,S

def build_rfq(T):
 sys.path.insert(0,str(F/'jobs'))
 import afl7_build_inputs as a
 A=pd.read_parquet(safe(F/'jobs/afl7_inputs/rfq_fills.parquet'))
 Q=pd.read_parquet(safe(F/'jobs/afl7_inputs/rfq_quotes.parquet'))
 A['combo']=A.key;A['overlaps_fill']=False
 R=pd.concat([A,Q],ignore_index=True,sort=False)
 for c in ['date','max_game_date']:
  bad=R[c].notna()&(R[c].astype(str)>MAXD)
  meta['dropped_future_or_undated']['rfq:'+c]=int(bad.sum())
  R=R[~bad].copy()
 R=R.reset_index(drop=True)
 ids=set(R.key.dropna().astype(str))|set(R.combo.dropna().astype(str))
 files=sorted(set(R.source.dropna())|{'data/real_kalshi_combos.jsonl','data/real_kalshi_combos_backfill.jsonl'})
 found=collections.defaultdict(list)

 def priority(d):
  e=d.get('event')
  if e=='correction':return -1
  if e in ('combo_fill','accept_fill','combo_placed'):return 0
  if e=='accept_fill_reconstructed':return 1
  if d.get('row_type')=='leg_grades':return 3
  if e in ('settlement','close','missed_legs_final_regrade'):return 4
  return 2

 def leginfo(legs):
  if not isinstance(legs,list) or len(legs)<2:return None
  asks=[];games=[];sports=[]
  for l in legs:
   if not isinstance(l,dict):return None
   t=l.get('market_ticker') or l.get('ticker') or l.get('event_ticker')
   sp=sport_of(t)
   if not sp:
    v=a.sport_of(l);sp=v if v in CORE else None
   g=None
   if isinstance(t,str) and '-' in t:
    pp=t.split('-')
    if len(pp)>1:g=f'{sp}:{pp[1]}'
   if g is None:
    v=l.get('game_key') or l.get('game')
    if isinstance(v,str) and v:g=f'{sp}:{v}'
   games.append(g);sports.append(sp)
   x,_=a.first(l,['side_ask','ask_at_place','ask','ask_at_build'])
   asks.append(x if np.isfinite(x) and 0<x<=1 else np.nan)
  return dict(n=len(legs),asks=asks,games=games,sports=sports)

 def qcount(d):
  for k in ['all_quotes_count','n_quotes','quotes_seen','n_quotes_seen']:
   v=a.num(d.get(k))
   if np.isfinite(v) and v>=0:return v,k
  for k in ['all_quotes','quotes','yes_quotes']:
   if isinstance(d.get(k),list):return float(len(d[k])),k
  return np.nan,None

 for p in files:
  path=ROOT/p
  if not path.exists() or path.suffix not in ['.json','.jsonl','.csv','.parquet']:continue
  path=safe(path)
  for top in a.load(path):
   for d,ctx in a.walk(top):
    cid=a.combo_id(d)
    rid=d.get('rfq_id') or (d.get('rfq') if isinstance(d.get('rfq'),str) else None)
    keys=[str(k) for k in [rid,cid] if k and str(k) in ids]
    if not keys:continue
    legs=d.get('legs') if isinstance(d.get('legs'),list) and d.get('legs') and isinstance(d['legs'][0],dict) else None
    dates=[a.pdate(d.get(k)) for k in ['slate_date','game_date','date']]
    if legs:dates += [code_date(l.get('market_ticker') or l.get('ticker') or l.get('event_ticker')) for l in legs]
    if any(x and x>MAXD for x in dates):continue
    info=leginfo(legs) if legs else None
    qc,qs=qcount(d)
    if info is None and not np.isfinite(qc):continue
    rec=dict(priority=priority(d),info=info,qc=qc,qs=qs,source=p)
    for k in keys:found[k].append(rec)

 ticketmap={}
 for c,g in T.sort_values('leg_idx').groupby('combo',sort=False):
  ticketmap[c]=dict(n=len(g),asks=g.ask.astype(float).tolist(),
    games=[f'{s}:{gg}' if isinstance(gg,str) else None for s,gg in zip(g.sport,g.game)],
    sports=g.sport.tolist())

 rows=[]
 for r in R.itertuples():
  recs=[]
  for k in dict.fromkeys([str(r.key),str(r.combo)]):
   recs += found.get(k,[])
  recs=sorted(recs,key=lambda x:(0 if x['source']==r.source else 1,x['priority']))
  candidates=[]
  combo=r.combo if isinstance(r.combo,str) else None
  if combo in ticketmap:candidates.append(('afl7_ticket_legs',ticketmap[combo]))
  candidates += [(x['source'],x['info']) for x in recs if x['info'] is not None]
  # Prefer a leg list matching recorded leg count and complete asks.
  def score(item):
   info=item[1]
   match=int(info['n']==int(r.n_legs))
   complete=sum(np.isfinite(x) for x in info['asks'])/max(info['n'],1)
   return (match,complete,info['n'])
  chosen=max(candidates,key=score) if candidates else None
  o=dict(min_ask=np.nan,std_ask=np.nan,mean_ask=np.nan,same_game=np.nan,n_games=np.nan,
         game_keys='',all_quotes_count=np.nan,quote_count_source=None,feature_source=None)
  if chosen:
   src,info=chosen
   asks=np.array(info['asks'],float);asks=asks[np.isfinite(asks)]
   if len(asks)>=2 and len(asks)==info['n']:
    o.update(min_ask=float(asks.min()),std_ask=float(asks.std()),mean_ask=float(asks.mean()))
   games=info['games']
   if all(isinstance(g,str) and g for g in games):
    ug=sorted(set(games))
    o.update(same_game=float(len(ug)<len(games)),n_games=len(ug),game_keys='|'.join(ug))
   o['feature_source']=src
  qcs=[x for x in recs if np.isfinite(x['qc'])]
  qcs=sorted(qcs,key=lambda x:(0 if x['qs']=='all_quotes_count' else 1,0 if x['source']==r.source else 1,x['priority']))
  if qcs:o.update(all_quotes_count=qcs[0]['qc'],quote_count_source=qcs[0]['qs'])
  rows.append(o)
 R=pd.concat([R,pd.DataFrame(rows)],axis=1)
 # Slate volume: number of distinct games observed on the broader board is added later.
 return R

def main():
 T,S=build_selected()
 B=build_board()

 # Tag overlap with any real-ticket leg, including in-game ticket occurrences.
 selected_keys=set(zip(T.game_date.astype(str),T.market_ticker.astype(str)+'|'+T.side.astype(str).str.lower()))
 selected_games=set(zip(T.game_date.astype(str),T.sport+':'+T.game.fillna('').astype(str)))
 B['on_real_ticket']=[(d,k) in selected_keys for d,k in zip(B.game_date,B.leg_key)]
 # Approximate overlap for forward rows lacking tickers.
 approx=set()
 for r in T.itertuples():
  fam=family_code(r.sport,r.base_series or r.series)
  approx.add((str(r.game_date),r.sport+':'+str(r.game),fam,str(r.side).lower(),round(float(r.ask),2) if pd.notna(r.ask) else -1))
 mask=B.source.eq('fs_forward')
 for i in B.index[mask]:
  r=B.loc[i]
  if (r.game_date,r.game_key,r.family,r.side,round(float(r.ask),2)) in approx:
   B.at[i,'on_real_ticket']=True
 B['game_on_real_ticket']=[(d,g) in selected_games for d,g in zip(B.game_date,B.game_key)]

 S.to_parquet(OUT/'selected_legs.parquet',index=False,compression='zstd')
 B.to_parquet(OUT/'fullboard_legs.parquet',index=False,compression='zstd')

 # Keep a separately tagged proxy inventory; proxies are never mixed into primary results.
 p='research/agent37_fleet/jobs/afl4_priced_inputs/track_a/fs_legs.parquet'
 P=read_cut(p,'date',['sport','date','gid','market','side','ask','hit','price_source'])
 P=P[P.sport.isin(CORE)]
 proxy=P.groupby(['sport','price_source']).agg(rows=('date','size'),dates=('date','nunique'),min_date=('date','min'),max_date=('date','max')).reset_index()
 proxy['price_type']='sportsbook_or_proxy_excluded'
 proxy.to_csv(OUT/'proxy_inventory.csv',index=False)
 meta['proxy_inventory']=proxy.to_dict('records')

 R=build_rfq(T)
 vol=B.groupby('game_date').game_key.nunique()
 tv=T.groupby('game_date').apply(lambda g:(g.sport+':'+g.game.fillna('')).nunique(),include_groups=False)
 R['slate_volume']=R.date.map(vol).astype(float)
 R['slate_volume_source']=np.where(R.slate_volume.notna(),'fullboard_games','ticket_games')
 R['slate_volume']=R.slate_volume.fillna(R.date.map(tv)).astype(float)
 R['slate_volume']=R.slate_volume.fillna(R.groupby('date').key.transform('size')).astype(float)
 R['day_of_week']=pd.to_datetime(R.date).dt.dayofweek
 R.to_parquet(OUT/'rfq_features.parquet',index=False,compression='zstd')
 for n in ['rfq_fills.parquet','rfq_quotes.parquet']:
  shutil.copy2(safe(F/'jobs/afl7_inputs'/n),OUT/n)

 verification={}
 for p in sorted(OUT.iterdir()):
  if p.suffix=='.parquet':
   d=pd.read_parquet(p)
   checks={}
   for c in ['game_date','slate_date_ticket','date','max_game_date']:
    if c in d:
     v=d[c].dropna().astype(str)
     assert int((v>='2026-12-27').sum())==0,(p,c)
     checks[c]={'max':str(v.max()) if len(v) else None,'rows_ge_2026_12_27':int((v>='2026-12-27').sum())}
   if 'sport' in d:assert set(d.sport.dropna())<=set(CORE)
   verification[p.name]={'rows':len(d),'bytes':p.stat().st_size,'dates':checks,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
 meta['verification']=verification
 meta['coverage']={}
 for name,D in [('selected',S),('fullboard',B)]:
  cov={}
  for sp,g in D.groupby('sport'):
   h=g[g.ask>=.85]
   cov[sp]=dict(legs=len(g),dates=int(g.game_date.nunique()),games=int(g.game_key.nunique()),
      highprob_legs=len(h),highprob_dates=int(h.game_date.nunique()),highprob_games=int(h.game_key.nunique()),
      min_date=str(g.game_date.min()),max_date=str(g.game_date.max()))
  meta['coverage'][name]=cov
 meta['fullboard_overlap']={'legs':int(B.on_real_ticket.sum()),'total':len(B)}
 meta['rfq_feature_coverage']={c:{str(k):int(v) for k,v in R.groupby('kind')[c].count().items()} for c in ['min_ask','std_ask','same_game','all_quotes_count','slate_volume']}
 json.dump(meta,open(OUT/'inputs_meta.json','w'),indent=2,default=str)
 print(json.dumps({k:meta[k] for k in ['verification','coverage','fullboard_overlap','rfq_feature_coverage']},indent=2,default=str))

if __name__=='__main__':main()
