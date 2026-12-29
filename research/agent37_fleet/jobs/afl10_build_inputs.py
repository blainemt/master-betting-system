#!/usr/bin/env python3
"""AFL-10 staging from safe research exports only."""
import sys,os,re,json,hashlib,collections,csv,time,unicodedata
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np,pandas as pd,pyarrow.parquet as pq
sys.path.insert(0,str(Path(__file__).parent))
import afl8_build_inputs as a
import afl9_quotes as q
from afl7_build_spreads import ALIAS,canon

R=a.ROOT;F=a.F;OUT=F/'jobs/afl10_inputs';OUT.mkdir(exist_ok=True)
MAXD='2026-12-26'
TMP=Path('/tmp/afl10_stage');TMP.mkdir(exist_ok=True)
META_PATH=OUT/'inputs_meta.json'
meta=json.load(open(META_PATH)) if META_PATH.exists() else {'version':'AFL-10','cutoff_inclusive':MAXD}
def log(*x):print(time.strftime('%H:%M:%S'),*x,flush=True)
def savemeta():json.dump(meta,open(META_PATH,'w'),indent=2,default=str)
def ts(s):return pd.to_datetime(s,utc=True,errors='coerce',format='mixed')

def cutoff(d,col='game_date'):
 v=d[col].astype('string').str[:10]
 ok=(v.notna()&v.str.match(r'^\d{4}-\d{2}-\d{2}$',na=False)&(v<=MAXD)).fillna(False).astype(bool)
 return d.loc[ok].copy(),int((~ok).sum())

def tn(s):
 s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower()
 s=re.sub(r'\bst\.?\b','state',s)
 return ' '.join(re.sub('[^a-z0-9 ]',' ',s).split())

def board():
 B=pd.read_parquet(a.safe(F/'jobs/afl8_inputs/fullboard_legs.parquet'),filters=[('game_date','<=',MAXD)])
 dates=pd.read_parquet(a.safe(F/'jobs/afl8_inputs/fullboard_legs.parquet'),columns=['game_date'])
 B,drop=cutoff(B)
 meta['afl8_rows']=len(dates);meta['afl8_dropped_future_or_undated']=int((dates.game_date.astype(str)>MAXD).sum())+drop
 n0=len(B)
 B=B[(B.timing=='pregame')&(B.price_type=='real_kalshi_ask')&(B.minutes_to_tip>0)&B.sport.isin(a.CORE)].copy()
 meta['afl8_confirmed_pregame']=len(B)
 B=B[B.ask.ge(.05-1e-9)&B.ask.lt(1)].copy()
 valid=B.bid.gt(0)&B.bid.le(B.ask+1e-9)&B.hit.isin([0,1])
 meta['afl8_invalid_or_zero_bid_excluded']=int((~valid).sum())
 B=B[valid].copy()
 B['bid_ask_spread']=(B.ask-B.bid).round(6)
 B['mid_prob']=(B.ask+B.bid)/2
 B['opp_ask']=(1-B.bid).round(6)
 B['opp_bid']=(1-B.ask).round(6)
 B['opp_kind']=np.where(B.source.isin(['nfl_pregame_candles','college_pregame_candles']),'kalshi_candle_orderbook','kalshi_binary_complement_of_observed_bid')
 for c in ['ticker','side','source','game_key','leg_key','player_key']:
  B[c]=B[c].astype(object).where(B[c].notna(),None)
 B=B.drop(columns=['player_name','priority','nba_prot_yes','nba_pts_yes','price_type']).reset_index(drop=True)
 B['row_id']=np.arange(len(B))
 B.to_parquet(OUT/'fullboard.parquet',index=False,compression='zstd')
 log('board',len(B))

 D=pd.read_parquet(a.safe(F/'jobs/afl9_inputs/fullboard_features.parquet'),filters=[('game_date','<=',MAXD)])
 D,dr=cutoff(D)
 D=D[(D.timing=='pregame')&(D.price_type=='real_kalshi_ask')&(D.minutes_to_tip>0)&(D.ask>=.80)&D.sport.isin(a.CORE)].copy()
 D['bid_ask_spread']=(D.ask-D.bid).round(6)
 D['mid_prob']=(D.ask+D.bid)/2
 D=D[D.bid.gt(0)&D.bid_ask_spread.ge(-1e-9)].copy()
 assert not any(re.search('star_absent|co_star|ctg_team|CLA-093',c,re.I) for c in D.columns)
 h=D.history_date.notna()
 assert (D.loc[h,'history_date'].astype(str)<D.loc[h,'game_date'].astype(str)).all()
 D=D.drop(columns=['player_name','priority','price_type','injury_status','quote_team'],errors='ignore')
 D.to_parquet(OUT/'favorites.parquet',index=False,compression='zstd')
 rf=pd.read_parquet(a.safe(F/'jobs/afl9_inputs/rfq_fills.parquet'))
 rf,rd=cutoff(rf,'date')
 rf=rf[rf.max_game_date.isna()|(rf.max_game_date.astype(str)<=MAXD)].copy()
 rf.to_parquet(OUT/'rfq_fills.parquet',index=False,compression='zstd')
 meta['liquid_favorites']=int((D.bid_ask_spread<=.020001).sum())
 log('favorites',len(D),'liquid',meta['liquid_favorites'])
 savemeta()

ODDS_COLS=['sport','kind','snapshot_ts','event_id','commence_time','home_team','away_team','bookmaker','market','outcome','point','price']

def read_event(args):
 sp,kind,f=args
 if f.is_symlink():return None,'symlink'
 ct=pd.read_parquet(a.safe(f),columns=['commence_time'])
 if not len(ct):return None,'empty'
 t=pd.to_datetime(ct.commence_time.iloc[0],utc=True,errors='coerce')
 if pd.isna(t):return None,'undated'
 de=t.tz_convert('America/New_York').strftime('%Y-%m-%d')
 if de>MAXD:return None,'future'
 if de<'2026-10-01':return None,'old'
 x=pd.read_parquet(a.safe(f),columns=ODDS_COLS,filters=[('market','in',['h2h','spreads','totals','alternate_spreads','alternate_totals'])])
 if not len(x):return None,'no_game_lines'
 x['sport']=sp.upper();x['kind']=kind
 return x,'ok'

def implied(o):
 o=pd.to_numeric(o,errors='coerce').to_numpy(float)
 with np.errstate(all='ignore'):
  return np.where(o<0,-o/(-o+100),100/(o+100))

def devig(x):
 x=x.copy()
 x['commence']=ts(x.commence_time);x['snap']=ts(x.snapshot_ts)
 x['sb_date']=x.commence.dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
 x=x[x.sb_date.notna()&(x.sb_date<=MAXD)&x.snap.notna()&(x.snap<x.commence)].copy()
 x=x[x.price.notna()&((x.price>=100)|(x.price<=-100))].copy()
 # Exclude prediction markets and exchanges from sportsbook consensus.
 x=x[~x.bookmaker.astype(str).str.lower().isin(['kalshi','polymarket','betfair_ex_eu','betfair_ex_uk','betfair_ex_au','matchbook','smarkets'])].copy()
 fam=x.market.map({'h2h':'ML','spreads':'Spread','alternate_spreads':'Spread','totals':'Total','alternate_totals':'Total'})
 x['family']=fam
 x=x[x.family.notna()].copy()
 pt=pd.to_numeric(x.point,errors='coerce')
 x['point']=pt
 first=np.where(x.family=='Total',x.outcome=='Over',x.outcome==x.home_team)
 second=np.where(x.family=='Total',x.outcome=='Under',x.outcome==x.away_team)
 x=x[first|second].copy()
 first=np.where(x.family=='Total',x.outcome=='Over',x.outcome==x.home_team)
 x['is_first']=first
 x['home_line']=np.where(x.family=='ML',0.,np.where(x.family=='Total',x.point,np.where(x.is_first,x.point,-x.point)))
 x=x[np.isfinite(x.home_line)].copy()
 x['imp']=implied(x.price)
 keys=['sport','event_id','commence','sb_date','home_team','away_team','kind','snap','bookmaker','family','market','home_line']
 g=x.groupby(keys+['is_first'],observed=True,sort=False).imp.median().unstack('is_first')
 if True not in g.columns or False not in g.columns:return pd.DataFrame()
 g=g.dropna(subset=[True,False]).reset_index()
 g['overround']=g[True]+g[False]
 g=g[(g.overround>=.95)&(g.overround<=1.25)].copy()
 g['fair']=g[True]/g.overround
 # One vote per bookmaker; prefer main market over alternate market.
 g['pref']=g.market.astype(str).str.startswith('alternate').astype(int)
 g=g.sort_values('pref').drop_duplicates(['sport','event_id','kind','snap','bookmaker','family','home_line'])
 ck=['sport','event_id','commence','sb_date','home_team','away_team','kind','snap','family','home_line']
 c=g.groupby(ck,observed=True,sort=False).agg(fair_first=('fair','median'),n_books=('bookmaker','nunique'),fair_sd=('fair','std')).reset_index()
 return c

def odds():
 tasks=[]
 for sp in ['nba','nfl','nhl','ncaab']:
  for kind in ['close','close_alts','open']:
   d=R/f'data/odds_api_historical/event_odds/sport={sp}/kind={kind}'
   if d.is_dir():
    tasks += [(sp,kind,f) for f in sorted(d.glob('*.parquet'))]
 counts=collections.Counter();parts=[];buf=[]
 def flush():
  if buf:
   parts.append(devig(pd.concat(buf,ignore_index=True)));buf.clear()
 with ThreadPoolExecutor(max_workers=8) as ex:
  for i,(x,status) in enumerate(ex.map(read_event,tasks,chunksize=32)):
   counts[status]+=1
   if x is not None:buf.append(x)
   if len(buf)>=150:flush()
   if i%2000==0:log('event odds',i,len(tasks),dict(counts))
 flush()
 E=pd.concat(parts,ignore_index=True)
 E['sb_source']='event_odds'
 meta['event_odds_files']=dict(counts)
 E.to_parquet(TMP/'event_consensus.parquet',index=False,compression='zstd')
 log('event consensus',E.shape)
 savemeta()

def read_snap(args):
 sp,f=args
 x=pd.read_parquet(a.safe(f),columns=[c for c in ODDS_COLS if c!='kind'],filters=[('market','in',['h2h','spreads','totals'])])
 if not len(x):return None
 ct=ts(x.commence_time);de=ct.dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
 # Discard future games before retaining any values.
 x=x[de.notna()&(de<=MAXD)&(de>='2026-10-01')].copy()
 if not len(x):return None
 x['sport']=sp.upper();x['kind']='snapshot'
 return x

def snapshots():
 tasks=[]
 for sp in ['nba','nfl','nhl','ncaab']:
  d=R/f'data/odds_api_historical/game_snapshots/sport={sp}'
  for f in sorted(d.glob('snap_2026*.parquet')):
   m=re.search(r'snap_(\d{8})T(\d{4})',f.name)
   if not m or m.group(1)<'20261001' or f.is_symlink():continue
   cap=pd.to_datetime(m.group(1)+m.group(2),format='%Y%m%d%H%M',utc=True).tz_convert('America/Los_Angeles')
   if cap.strftime('%Y-%m-%d')>MAXD:continue
   tasks.append((sp,f))
 parts=[];buf=[]
 with ThreadPoolExecutor(max_workers=8) as ex:
  for i,x in enumerate(ex.map(read_snap,tasks,chunksize=8)):
   if x is not None:buf.append(x)
   if len(buf)>=60:
    parts.append(devig(pd.concat(buf,ignore_index=True)));buf=[]
   if i%300==0:log('snapshots',i,len(tasks))
 if buf:parts.append(devig(pd.concat(buf,ignore_index=True)))
 S=pd.concat(parts,ignore_index=True);S['sb_source']='game_snapshots'
 S.to_parquet(TMP/'snapshot_consensus.parquet',index=False,compression='zstd')
 meta['game_snapshot_files']=len(tasks)
 log('snapshot consensus',S.shape);savemeta()

if __name__=='__main__':
 for step in sys.argv[1:]:globals()[step]()
