#!/usr/bin/env python3
"""AFL-11 staging: pregame quote sequences from safe exports only."""
import sys,os,re,json,gc,time,hashlib,collections
from pathlib import Path
import numpy as np,pandas as pd,pyarrow.parquet as pq
sys.path.insert(0,str(Path(__file__).parent))
import afl8_build_inputs as a

R=a.ROOT;F=a.F;MAXD=a.MAXD
OUT=F/'jobs/afl11_inputs';OUT.mkdir(exist_ok=True)
TMP=Path('/tmp/afl11_stage');TMP.mkdir(exist_ok=True)
META=OUT/'inputs_meta.json'
meta=json.load(open(META)) if META.exists() else {'version':'AFL-11','cutoff_inclusive':MAXD,'sources':{}}
def log(*x):print(time.strftime('%H:%M:%S'),*x,flush=True)
def savemeta():json.dump(meta,open(META,'w'),indent=2,default=str)
def ts(s):return pd.to_datetime(s,utc=True,errors='coerce',format='mixed')
def epoch(s):
 t=ts(s)
 v=t.astype('int64').to_numpy()
 unit=str(t.dt.unit) if hasattr(t,'dt') else 'ns'
 div={'ns':1e9,'us':1e6,'ms':1e3,'s':1}[unit]
 return np.where(t.isna(),np.nan,v/div)
DM={};SM={}
def dates(tick):
 tick=tick.astype(str)
 for t in pd.unique(tick):
  if t not in DM:DM[t]=a.code_date(t)
 return tick.map(DM)
def sports(tick):
 tick=tick.astype(str)
 for t in pd.unique(tick):
  if t not in SM:SM[t]=a.sport_of(t)
 return tick.map(SM)

def allowed_tickers(p,col='ticker'):
 base=pd.read_parquet(a.safe(p),columns=[col])[col].dropna().astype(str)
 u=pd.Series(pd.unique(base))
 d=dates(u);s=sports(u)
 ok=d.notna()&(d<=MAXD)&s.isin(a.CORE)
 return u[ok].tolist(),int(base.isin(set(u[d.isna()|(d>MAXD)])).sum())

def expand(d):
 out=[]
 for side in ['yes','no']:
  x=d.copy();x['side']=side
  yb=pd.to_numeric(d.yes_bid,errors='coerce');ya=pd.to_numeric(d.yes_ask,errors='coerce')
  x['bid']=yb if side=='yes' else 1-ya
  x['ask']=ya if side=='yes' else 1-yb
  if 'result' in d:
   x['hit']=np.where(d.result==side,1.,np.where(d.result.isin(['yes','no']),0.,np.nan))
  out.append(x)
 return pd.concat(out,ignore_index=True)

PARTS=[]
def add(d,source,dropped=0,raw=None):
 info=dict(raw_rows=int(len(d) if raw is None else raw),future_or_undated_rows_excluded=int(dropped))
 d=d.copy()
 d=d[d.ticker.notna()].copy()
 d['ticker']=d.ticker.astype(str)
 dt=dates(d.ticker);sp=sports(d.ticker)
 bad=dt.isna()|(dt>MAXD)
 info['future_or_undated_rows_excluded']+=int(bad.sum())
 d=d[~bad&sp.isin(a.CORE)].copy()
 d['side']=d.side.astype(str).str.lower()
 d=d[d.side.isin(['yes','no'])].copy()
 for c in ['bid','ask','t','tip']:
  d[c]=pd.to_numeric(d[c],errors='coerce')
 pre=d.t.notna()&d.tip.notna()&(d.t<d.tip)
 info['post_tipoff_or_missing_time_excluded']=int((~pre).sum())
 d=d[pre].copy()
 # Capture timestamps must also be on or before Dec 26 PT.
 cutoff=pd.Timestamp('2026-12-27',tz='America/Los_Angeles').timestamp()
 d=d[d.t<cutoff].copy()
 # Keep one-sided subsequent books: a zero bid is informative for maker fills.
 valid=d.ask.gt(0)&d.ask.le(1)&d.bid.ge(0)&d.bid.lt(1)&d.bid.le(d.ask+1e-8)
 info['invalid_quotes_excluded']=int((~valid).sum())
 d=d[valid].copy()
 if 'hit' not in d:d['hit']=np.nan
 if 'trade_low' not in d:d['trade_low']=np.nan
 if 'trade_last' not in d:d['trade_last']=np.nan
 d['source']=source
 cols=['ticker','side','t','tip','bid','ask','hit','trade_low','trade_last','source']
 d=d[cols].copy()
 for c in ['ticker','side','source']:d[c]=d[c].astype('category')
 for c in ['bid','ask','hit','trade_low','trade_last']:d[c]=pd.to_numeric(d[c],errors='coerce').astype('float32')
 info['pregame_rows']=len(d)
 info['tickers']=int(d.ticker.nunique())
 info['trade_low_rows']=int(d.trade_low.notna().sum())
 meta['sources'][source]=info
 PARTS.append(d)
 log(source,info)
 savemeta()

def build():
 # Settled panel.
 p='research/freebuff_runs/xres037_work/panel_settled.parquet'
 al,dr=allowed_tickers(p)
 d=pd.read_parquet(a.safe(p),columns=['ticker','side','slate_et','minutes_to_tip','ts','bid','ask','model_source','hit'],filters=[('ticker','in',al)])
 d=d[d.slate_et.astype(str).str[:10]<=MAXD]
 d=d[~d.model_source.astype(str).str.lower().str.contains('translated')].copy()
 d['t']=epoch(d.ts)
 d['tip']=d.t+pd.to_numeric(d.minutes_to_tip,errors='coerce')*60
 add(d,'xres037_panel_settled',dr)

 # Raw quote-time log, including Dec 26.
 results={};conflicts=set()
 with a.safe('research/forward_tracker/results.jsonl').open() as f:
  for line in f:
   m=re.search(r'"ticker"\s*:\s*"([^"]+)"',line)
   if not m:continue
   t=m.group(1);dt=a.code_date(t)
   if not dt or dt>MAXD:continue
   r=json.loads(line);res=r.get('result')
   if res in ('yes','no'):
    if t in results and results[t]!=res:conflicts.add(t)
    results[t]=res
 for t in conflicts:results.pop(t,None)
 qdir=R/'research/model_continuous/quote_time_log/log'
 cols=['ticker','game_start_utc','snapshot_ts_utc','minutes_to_tip','pregame','side','bid','ask','ask_valid','model_source','line','player','team','yes_sub_title','strike_type']
 raw=[];md=[];dr=0;nf=0;post=0
 for p in sorted(qdir.glob('snap_*.parquet')):
  m=re.search(r'snap_(\d{8})T(\d{4})Z',p.name)
  if not m:continue
  cap=pd.to_datetime(m.group(1)+m.group(2),format='%Y%m%d%H%M',utc=True).tz_convert('America/Los_Angeles')
  if cap.strftime('%Y-%m-%d')>MAXD:continue
  p=a.safe(p);nf+=1
  al,x=allowed_tickers(p);dr+=x
  if not al:continue
  names=pq.ParquetFile(p).schema_arrow.names
  d=pd.read_parquet(p,columns=[c for c in cols if c in names],filters=[('ticker','in',al)])
  for c in cols:
   if c not in d:d[c]=np.nan
  d['t']=epoch(d.snapshot_ts_utc);d['tip']=epoch(d.game_start_utc)
  ok=d.pregame.fillna(False).astype(bool)&(pd.to_numeric(d.minutes_to_tip,errors='coerce')>0)&(d.t<d.tip)
  post+=int((~ok).sum());d=d[ok].copy()
  d=d[~d.model_source.astype(str).str.lower().str.contains('translated')&d.ask_valid.fillna(True).astype(bool)]
  if not len(d):continue
  mm=d[['ticker','line','player','team','yes_sub_title','strike_type','tip']].drop_duplicates('ticker')
  md.append(mm)
  z=d[['ticker','side','t','tip','bid','ask']].copy()
  for c in ['ticker','side']:z[c]=z[c].astype('category')
  for c in ['bid','ask']:z[c]=pd.to_numeric(z[c],errors='coerce').astype('float32')
  raw.append(z)
 d=pd.concat(raw,ignore_index=True);del raw
 d['ticker']=d.ticker.astype(str);d['side']=d.side.astype(str).str.lower()
 res=d.ticker.map(results)
 d['hit']=np.where(res.notna(),(res==d.side).astype(float),np.nan)
 add(d,'quote_time_log',dr);del d
 meta['sources']['quote_time_log'].update(files=nf,raw_not_pregame_excluded=post)
 M=pd.concat(md,ignore_index=True).drop_duplicates('ticker',keep='last');del md
 M['game_date']=dates(M.ticker)
 M.to_parquet(TMP/'quote_metadata.parquet',index=False)
 gc.collect()

 p='research/model_continuous/nightly_2026-12-09/joined.parquet'
 al,dr=allowed_tickers(p)
 d=pd.read_parquet(a.safe(p),columns=['ticker','side','date','line','ask','bid','y','fetched_at','start_utc','team','selection'],filters=[('ticker','in',al)])
 d=d[d.date.astype(str).str[:10]<=MAXD].copy()
 d['t']=epoch(d.fetched_at);d['tip']=epoch(d.start_utc);d['hit']=pd.to_numeric(d.y,errors='coerce')
 nm=d[['ticker','line','team','selection','tip']].drop_duplicates('ticker').copy()
 nm['game_date']=dates(nm.ticker);nm.to_parquet(TMP/'nightly_metadata.parquet',index=False)
 add(d,'nightly_game_lines',dr);del d

 p='research/strategy_lab/exp172_nfl_sides.parquet'
 al,dr=allowed_tickers(p)
 d=pd.read_parquet(a.safe(p),columns=['ticker','kick','candle_end','yes_bid','yes_ask','result'],filters=[('ticker','in',al)])
 d['t']=d.candle_end;d['tip']=d.kick
 add(expand(d),'nfl_pregame_candles',dr);del d

 p='research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet'
 al,dr=allowed_tickers(p)
 d=pd.read_parquet(a.safe(p),columns=['ticker','scheduled_start_utc','result','candle_end_utc','yes_bid','yes_ask','last','volume'],filters=[('ticker','in',al)])
 d['t']=epoch(d.candle_end_utc);d['tip']=epoch(d.scheduled_start_utc)
 x=expand(d)
 last=pd.to_numeric(x['last'],errors='coerce')
 x['trade_last']=np.where(x.side=='yes',last,1-last)
 add(x,'college_pregame_candles',dr);del d,x
 gc.collect()

 # Outcomes from prior safe board.
 B=pd.read_parquet(a.safe(F/'jobs/afl8_inputs/fullboard_legs.parquet'),columns=['game_date','ticker','side','hit','timing'],filters=[('game_date','<=',MAXD)])
 B=B[B.ticker.notna()&B.hit.isin([0,1])].copy()
 B['ticker']=B.ticker.astype(str);B['side']=B.side.astype(str).str.lower()
 B['yes_hit']=np.where(B.side=='yes',B.hit,1-B.hit)

 Q=pd.concat(PARTS,ignore_index=True);PARTS.clear();gc.collect()
 for c in ['ticker','side','source']:Q[c]=Q[c].astype(str).astype('category')
 Q['ticker']=Q.ticker.astype(str)
 yes=np.where(Q.side.astype(str)=='yes',Q.hit,1-Q.hit)
 lab=pd.DataFrame({'ticker':Q.ticker[np.isfinite(yes)],'yes_hit':yes[np.isfinite(yes)]}).drop_duplicates()
 lab=pd.concat([lab,B[['ticker','yes_hit']]],ignore_index=True).drop_duplicates()
 nu=lab.groupby('ticker').yes_hit.nunique()
 bad=set(nu[nu>1].index)
 meta['conflicting_settlement_tickers_excluded']=len(bad)
 lab=lab[~lab.ticker.isin(bad)].drop_duplicates('ticker')
 Q=Q[~Q.ticker.isin(bad)].copy()
 Q['yes_hit']=Q.ticker.map(lab.set_index('ticker').yes_hit)
 meta['unsettled_quote_rows_excluded']=int(Q.yes_hit.isna().sum())
 Q=Q[Q.yes_hit.notna()].copy()
 Q['hit']=np.where(Q.side.astype(str)=='yes',Q.yes_hit,1-Q.yes_hit).astype('int8')
 Q=Q.drop(columns='yes_hit')

 # Earliest recorded scheduled start across sources is the conservative tipoff.
 # Round panel-derived starts to nearest minute to remove floating noise.
 Q['tip']=np.round(Q.tip/60)*60
 # Preserve exact earliest start only if rounding did not move a quote across tipoff.
 tips=Q.groupby('ticker').tip.transform('min')
 Q['tip']=tips
 Q=Q[Q.t<Q.tip].copy()

 # Add actual trade prices only for tickers with known tipoff.
 tp='research/freebuff_runs/ess001_trades.parquet'
 tipmap=Q[['ticker','tip']].drop_duplicates('ticker').set_index('ticker').tip
 al,dr=allowed_tickers(tp)
 al=[t for t in al if t in tipmap.index]
 T=pd.read_parquet(a.safe(tp),columns=['ticker','trade_ts','side','p_maker','p_taker','count'],filters=[('ticker','in',al)])
 T['ticker']=T.ticker.astype(str);T['t']=epoch(T.trade_ts)
 T['tip']=T.ticker.map(tipmap)
 T=T[(T.t<T.tip)&T.t.notna()].copy()
 # Derive YES price: maker and taker are opposite sides. Inspect both below.
 T.to_parquet(TMP/'trades_raw.parquet',index=False)
 meta['trade_source_pregame_rows']=len(T)
 log('trades',len(T),T.head(3).to_dict('records'))
 del T

 Q['source']=Q.source.astype(str)
 pri={'quote_time_log':0,'xres037_panel_settled':1,'nightly_game_lines':2,'nfl_pregame_candles':3,'college_pregame_candles':4}
 Q['pri']=Q.source.map(pri).astype('int8')
 Q=Q.sort_values(['ticker','side','t','pri'],kind='stable').drop_duplicates(['ticker','side','t'])
 Q=Q.drop(columns='pri')
 Q['game_date']=dates(Q.ticker)
 Q['sport']=sports(Q.ticker)
 Q['game_key']=Q.sport+':'+Q.ticker.str.split('-').str[1]
 Q=Q[Q.game_date.notna()&(Q.game_date<=MAXD)].copy()
 assert (Q.t<Q.tip).all()
 Q.to_parquet(TMP/'quotes_combined.parquet',index=False,compression='zstd')
 log('combined',Q.shape)
 savemeta()

if __name__=='__main__':build()
