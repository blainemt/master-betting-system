#!/usr/bin/env python3
import hashlib,json,re
from pathlib import Path
import numpy as np
import pandas as pd

ROOT=Path('/workspace/master-betting')
base=ROOT/'research/college_pregame_2026-11-28'
out=ROOT/'research/model_continuous/round_167'
files=[base/'kalshi_pregame_prices.parquet',base/'eligible_markets.parquet']
def sha(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
prices=pd.read_parquet(files[0]); counts={'source_rows':len(prices)}
prices=prices[(prices.series=='KXNCAAMBTOTAL') & (prices.horizon=='last')].copy(); counts['last_total_rows']=len(prices)
start=pd.to_datetime(prices.scheduled_start_utc,utc=True,errors='coerce'); end=pd.to_datetime(prices.candle_end_utc,utc=True,errors='coerce')
prices=prices[(start>=pd.Timestamp('2026-11-01',tz='UTC'))&(start<=pd.Timestamp('2026-11-28 19:00',tz='UTC'))&(end<start)].copy(); counts['in_window_timed']=len(prices)
meta=pd.read_parquet(files[1],columns=['ticker','strike_type']); meta=meta.drop_duplicates(); assert not meta.ticker.duplicated().any()
prices=prices.merge(meta,on='ticker',how='left',validate='many_to_one')
prices=prices[~prices.ticker.duplicated(keep=False)].copy(); counts['unique_ticker']=len(prices)
number=prices.yes_sub_title.str.extract(r'^Over\s+([0-9]+(?:\.[0-9]+)?)\s+points$',flags=re.I,expand=False); number=pd.to_numeric(number,errors='coerce')
strike=prices.floor_strike
valid=(prices.strike_type.eq('greater') & number.notna() & np.isfinite(strike) & (abs(number-strike)<1e-9) & (abs((strike%1)-.5)<1e-9) & prices.result.isin(['yes','no']) & np.isfinite(prices.yes_bid) & np.isfinite(prices.yes_ask) & (prices.yes_bid>0)&(prices.yes_bid<=prices.yes_ask)&(prices.yes_ask<1) & prices.game_id.notna() & prices.event_ticker.notna())
prices=prices[valid].copy(); counts['valid_contract_rows']=len(prices)
events=prices.groupby('game_id').event_ticker.nunique(); bad=set(events[events>1].index); counts['games_multiple_events_excluded']=len(bad);prices=prices[~prices.game_id.isin(bad)]
dup=prices.duplicated(['event_ticker','floor_strike'],keep=False);counts['duplicate_strike_rows_excluded']=int(dup.sum());prices=prices[~dup]
selected=[]
for game,g in prices.groupby('game_id',sort=True):
 g=g.sort_values(['floor_strike','ticker']); rows=list(g.itertuples(index=False)); triples=[]
 for a,b,c in zip(rows,rows[1:],rows[2:]):
  L,K,H=a.floor_strike,b.floor_strike,c.floor_strike
  if not (0<K-L<=15 and 0<H-K<=15 and a.candle_end_utc==b.candle_end_utc==c.candle_end_utc):continue
  p=((H-K)*(a.yes_bid+a.yes_ask)/2+(K-L)*(c.yes_bid+c.yes_ask)/2)/(H-L)
  triples.append((abs(b.yes_ask-.5),K,b.ticker,p,a,b,c))
 if not triples:continue
 _,_,_,p,a,b,c=min(triples,key=lambda x:x[:3]); selected.append({'game_id':str(game),'event_ticker':b.event_ticker,'ticker':b.ticker,'date_pt':pd.Timestamp(b.scheduled_start_utc).tz_convert('America/Los_Angeles').date().isoformat(),'start':b.scheduled_start_utc,'candle_end':b.candle_end_utc,'lo_ticker':a.ticker,'hi_ticker':c.ticker,'L':a.floor_strike,'K':b.floor_strike,'H':c.floor_strike,'lo_mid':(a.yes_bid+a.yes_ask)/2,'hi_mid':(c.yes_bid+c.yes_ask)/2,'p':p,'ask':b.yes_ask,'y':int(b.result=='yes')})
d=pd.DataFrame(selected);counts['selected_games']=len(d)

def stats(frame):
 n=len(frame)
 if not n:return {'n':0,'games':0,'dates':0}
 p=frame.p.to_numpy();q=frame.ask.to_numpy();y=frame.y.to_numpy(); pc=np.clip(p,.001,.999);qc=np.clip(q,.001,.999)
 b=(p-y)**2-(q-y)**2;ll=(-y*np.log(pc)-(1-y)*np.log1p(-pc))-(-y*np.log(qc)-(1-y)*np.log1p(-qc))
 ans={'n':n,'games':int(frame.game_id.nunique()),'dates':int(frame.date_pt.nunique()),'hits':int(y.sum()),'mean_p':float(p.mean()),'mean_ask':float(q.mean()),'brier_model':float(np.mean((p-y)**2)),'brier_ask':float(np.mean((q-y)**2)),'brier_diff':float(b.mean()),'ll_model':float(np.mean(-y*np.log(pc)-(1-y)*np.log1p(-pc))),'ll_ask':float(np.mean(-y*np.log(qc)-(1-y)*np.log1p(-qc))),'ll_diff':float(ll.mean())}
 if ans['dates']>=10:
  tmp=pd.DataFrame({'date':frame.date_pt.to_numpy(),'b':b,'ll':ll}); by=tmp.groupby('date').agg({'b':['sum','size'],'ll':'sum'}); bs=by[('b','sum')].to_numpy();ns=by[('b','size')].to_numpy();ls=by[('ll','sum')].to_numpy(); rng=np.random.default_rng(167);ix=rng.integers(0,len(ns),size=(10000,len(ns)));ans['brier_diff_ci95']=np.quantile(bs[ix].sum(axis=1)/ns[ix].sum(axis=1),[.025,.975]).tolist();ans['ll_diff_ci95']=np.quantile(ls[ix].sum(axis=1)/ns[ix].sum(axis=1),[.025,.975]).tolist()
 return ans
result={'source_sha256':{str(f.relative_to(ROOT)):sha(f) for f in files},'counts':counts,'all':stats(d),'screen':stats(d[d.p-d.ask>=.05]) if len(d) else stats(d),'holdout_n':0,'promotion_n':0}
(out/'cohort.csv').write_text(d.to_csv(index=False));(out/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n');print(json.dumps(result,indent=2))
