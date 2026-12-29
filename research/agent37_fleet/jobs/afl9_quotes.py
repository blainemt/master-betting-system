#!/usr/bin/env python3
import sys,os,re,json,time,collections
from pathlib import Path
import numpy as np,pandas as pd,pyarrow.parquet as pq
sys.path.insert(0,str(Path(__file__).parent))
import afl8_build_inputs as a

R=a.ROOT;F=a.F;MAXD=a.MAXD

def timestamp(s):
 return pd.to_datetime(s,utc=True,errors='coerce',format='mixed')

def prep(d):
 d=d.copy()
 d['ticker']=d.ticker.astype(str)
 d['side']=d.side.astype(str).str.lower()
 for c in ['ask','bid','minutes_to_tip','opp_ask','ask_size','volume','open_interest']:
  if c not in d:d[c]=np.nan
  d[c]=pd.to_numeric(d[c],errors='coerce')
 d['ts']=timestamp(d['ts'])
 return d

def side_join(d):
 # Exact ticker + exact timestamp + complementary side. Never use a different snapshot.
 d=d[d.side.isin(['yes','no'])&d.ts.notna()].copy()
 d=d[d.ask.gt(0)&d.ask.lt(1)].copy()
 o=d[['ticker','side','ts','ask','ask_size']].copy()
 o['side']=o.side.map({'yes':'no','no':'yes'})
 # Drop ambiguous conflicting opposite quotes.
 k=['ticker','side','ts']
 nu=o.groupby(k,dropna=False).ask.transform('nunique')
 o=o[nu<=1].drop_duplicates(k)
 o=o.rename(columns={'ask':'opp_direct','ask_size':'opp_size'})
 d=d.merge(o,on=k,how='left',validate='many_to_one')
 if 'opp_explicit' in d:
  e=pd.to_numeric(d.opp_explicit,errors='coerce')
  d['opp_ask']=d.opp_direct.where(d.opp_direct.notna(),e)
 else:d['opp_ask']=d.opp_direct
 d['opp_ask']=pd.to_numeric(d.opp_ask,errors='coerce')
 d.loc[~d.opp_ask.gt(0)|~d.opp_ask.lt(1),'opp_ask']=np.nan
 d['opp_kind']=np.where(d.opp_ask.notna(),'direct_opposite_ask','missing')
 return d

def collect(B):
 parts=[]
 tickers=set(B.ticker.dropna().astype(str))
 qdir=R/'research/model_continuous/quote_time_log/log'
 qcols=['ticker','game_start_utc','snapshot_ts_utc','minutes_to_tip','pregame','side','bid','ask','ask_valid','model_source','yes_ask','no_ask','yes_ask_size','volume','open_interest','injury_status','team']
 raw=[]
 for p in sorted(qdir.glob('*.parquet')):
  m=re.search(r'snap_(\d{8})T(\d{4})Z',p.name)
  if m:
   cap=pd.to_datetime(m.group(1)+m.group(2),format='%Y%m%d%H%M',utc=True).tz_convert('America/Los_Angeles')
   if cap.strftime('%Y-%m-%d')>MAXD:continue
  p=a.safe(p)
  names=pq.ParquetFile(p).schema_arrow.names
  # Filter future ticker dates before loading quote contents.
  base=pd.read_parquet(p,columns=['ticker']).ticker.astype(str)
  allowed=[t for t in base.unique() if t in tickers]
  if not allowed:continue
  d=pd.read_parquet(p,columns=[c for c in qcols if c in names],filters=[('ticker','in',allowed)])
  for c in qcols:
   if c not in d:d[c]=np.nan
  d['minutes_to_tip']=pd.to_numeric(d.minutes_to_tip,errors='coerce')
  start=timestamp(d.game_start_utc);snap=timestamp(d.snapshot_ts_utc)
  d=d[d.pregame.fillna(False).astype(bool)&(d.minutes_to_tip>0)&(snap<start)].copy()
  d=d[~d.model_source.astype(str).str.lower().str.contains('translated')]
  d=d[d.ask_valid.fillna(True).astype(bool)].copy()
  if not len(d):continue
  d['ts']=d.snapshot_ts_utc
  d['opp_explicit']=np.where(d.side.astype(str).str.lower()=='yes',pd.to_numeric(d.no_ask,errors='coerce'),pd.to_numeric(d.yes_ask,errors='coerce'))
  d['ask_size']=np.where(d.side.astype(str).str.lower()=='yes',pd.to_numeric(d.yes_ask_size,errors='coerce'),np.nan)
  d['source']='quote_time_log'
  raw.append(prep(d)[['ticker','side','ts','ask','bid','minutes_to_tip','opp_explicit','ask_size','volume','open_interest','injury_status','team','source']])
 Q=side_join(pd.concat(raw,ignore_index=True));del raw
 parts.append(Q);print('quotes raw',len(Q),flush=True)

 p='research/freebuff_runs/xres037_work/panel_settled.parquet'
 d=a.read_cut(p,'slate_et',['ticker','side','slate_et','minutes_to_tip','ts','bid','ask','model_source','ask_size'])
 d=d[d.ticker.isin(tickers)&~d.model_source.astype(str).str.lower().str.contains('translated')]
 d=prep(d);d=d[d.minutes_to_tip>0].copy();d['source']='xres037_panel_settled'
 parts.append(side_join(d));print('panel',len(d),flush=True);del d

 p='research/model_continuous/nightly_2026-12-09/joined.parquet'
 d=a.read_cut(p,'date',['ticker','side','date','ask','bid','ask_size','fetched_at','start_utc','team'])
 start=timestamp(d.start_utc);snap=timestamp(d.fetched_at)
 d['minutes_to_tip']=(start-snap).dt.total_seconds()/60
 d=d[(d.minutes_to_tip>0)&d.ticker.isin(tickers)].copy()
 d['ts']=d.fetched_at;d['source']='nightly_game_lines'
 parts.append(side_join(prep(d)));print('nightly',len(d),flush=True);del d

 p='research/strategy_lab/exp172_nfl_sides.parquet'
 d=a.read_cut(p,'date',['ticker','date','kick','candle_end','yes_bid','yes_ask'],coded=True)
 d=d[d.ticker.isin(tickers)].copy()
 d['minutes_to_tip']=(d.kick-d.candle_end)/60
 d['ts']=pd.to_datetime(d.candle_end,unit='s',utc=True)
 parts.append(candles(d,'nfl_pregame_candles'))

 p='research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet'
 ct=[t for t in tickers if t.startswith(('KXNCAAF','KXNCAAB','KXNCAAMB'))]
 d=pd.read_parquet(a.safe(p),columns=['ticker','scheduled_start_utc','horizon','candle_end_utc','yes_bid','yes_ask','volume'],filters=[('ticker','in',ct)])
 d=d[d.horizon.isin(['last','t6'])].copy()
 d['ts']=timestamp(d.candle_end_utc)
 d['minutes_to_tip']=(timestamp(d.scheduled_start_utc)-d.ts).dt.total_seconds()/60
 parts.append(candles(d,'college_pregame_candles'))

 cols=['ticker','side','ts','ask','bid','minutes_to_tip','opp_ask','opp_kind','ask_size','opp_size','volume','open_interest','injury_status','team','source']
 Q=pd.concat([p.reindex(columns=cols) for p in parts],ignore_index=True)
 Q['game_date']=Q.ticker.map({t:a.code_date(t) for t in Q.ticker.unique()})
 Q=Q[Q.game_date.notna()&(Q.game_date<=MAXD)&(Q.minutes_to_tip>0)].copy()
 Q=Q[Q.ask.gt(0)&Q.ask.lt(1)].copy()
 Q['opp_ask']=pd.to_numeric(Q.opp_ask,errors='coerce')
 Q.loc[~Q.opp_ask.gt(0)|~Q.opp_ask.lt(1),'opp_ask']=np.nan
 return Q

def candles(d,source):
 d=d[d.minutes_to_tip>0].copy()
 out=[]
 yb=pd.to_numeric(d.yes_bid,errors='coerce');ya=pd.to_numeric(d.yes_ask,errors='coerce')
 for side in ['yes','no']:
  x=d.copy();x['side']=side
  if side=='yes':
   x['ask']=ya;x['bid']=yb;x['opp_ask']=1-yb
  else:
   x['ask']=1-yb;x['bid']=1-ya;x['opp_ask']=ya
  x['opp_kind']='kalshi_candle_orderbook'
  x['source']=source
  out.append(prep(x))
 return pd.concat(out,ignore_index=True)

def attach(B,Q):
 # Match the exact AFL-8 selected snapshot: same source, ticker, side, ask, and time-to-start.
 B=B.copy()
 B['_mt']=B.minutes_to_tip.round(5)
 Q=Q.copy();Q['_mt']=Q.minutes_to_tip.round(5)
 keys=['source','ticker','side','_mt']
 B['ticker']=B.ticker.astype(object);Q['ticker']=Q.ticker.astype(object)
 B['source']=B.source.astype(object);Q['source']=Q.source.astype(object)
 B['side']=B.side.astype(object);Q['side']=Q.side.astype(object)
 M=B[['row_id','ask','bid']+keys].merge(Q[keys+['ts','ask','bid','opp_ask','opp_kind','ask_size','opp_size','volume','open_interest','injury_status','team']],on=keys,how='inner',suffixes=('','_q'))
 M=M[(M.ask-M.ask_q).abs()<1e-6].copy()
 M['_bidbad']=np.where(M.bid.notna()&M.bid_q.notna(),(M.bid-M.bid_q).abs(),0)
 M=M[M._bidbad<1e-6]
 # If ambiguous timestamps disagree on opposite price, do not choose one.
 amb=M.groupby('row_id').opp_ask.nunique()
 bad=set(amb[amb>1].index)
 M=M.sort_values(['row_id','ts'],kind='stable').drop_duplicates('row_id')
 M.loc[M.row_id.isin(bad),'opp_ask']=np.nan
 M.loc[M.row_id.isin(bad),'opp_kind']='ambiguous'
 keep=['row_id','ts','opp_ask','opp_kind','ask_size','opp_size','volume','open_interest','injury_status','team']
 M=M[keep].rename(columns={'ts':'quote_ts','team':'quote_team'})
 B=B.merge(M,on='row_id',how='left',validate='one_to_one').drop(columns='_mt')
 B['opp_kind']=B.opp_kind.fillna('missing')
 return B

if __name__=='__main__':
 B=pd.read_parquet(F/'jobs/afl8_inputs/fullboard_legs.parquet')
 B=B[(B.game_date<=MAXD)&(B.timing=='pregame')&(B.ask>=.80)&B.sport.isin(a.CORE)&(B.price_type=='real_kalshi_ask')].copy().reset_index(drop=True)
 B['row_id']=np.arange(len(B))
 Q=collect(B)
 B=attach(B,Q)
 out=F/'jobs/afl9_inputs';out.mkdir(exist_ok=True)
 B.to_parquet(out/'quote_stage.parquet',index=False)
 print(B.groupby('source').agg(n=('row_id','size'),ts=('quote_ts','count'),opp=('opp_ask','count')))
 print(pd.crosstab(B.source,B.opp_kind))
 print(B.injury_status.value_counts(dropna=False))
