#!/usr/bin/env python3
"""Convert completed, matched hourly price selections to a portable parquet."""
import json
from pathlib import Path
from collections import Counter
import pandas as pd
HERE=Path(__file__).resolve().parent
def main():
 meta=pd.read_parquet(HERE/'eligible_markets.parquet').set_index('ticker');cache={};errors=Counter()
 for f in HERE.glob('candle_results_*.jsonl'):
  with f.open() as data:
   for line in data:
    try:r=json.loads(line)
    except json.JSONDecodeError:continue
    if r.get('error'):errors[r['error']]+=1;continue
    cache[r['ticker']]=r
 rows=[]
 for ticker,r in cache.items():
  if ticker not in meta.index:continue
  m=meta.loc[ticker].to_dict()
  for name,p in (r.get('prices') or {}).items():
   if p is None:continue
   if p['end_period_ts']>=int(pd.Timestamp(m['start_utc']).timestamp()):raise ValueError('candle not pregame')
   rows.append({'ticker':ticker,'event_ticker':r['event_ticker'],'series':m['series'],'tier':r['tier'],'game_id':m['game_id'],'scheduled_start_utc':m['start_utc'],'market_open_utc':m['open_utc'],'result':m['result'],'floor_strike':m['floor_strike'],'yes_sub_title':m['yes_sub_title'],'horizon':name,'candle_end_utc':pd.Timestamp(p['end_period_ts'],unit='s',tz='UTC').isoformat(),**{k:p.get(k) for k in ['yes_bid','yes_ask','last','previous_trade_price','volume']}})
 df=pd.DataFrame(rows);df.to_parquet(HERE/'kalshi_pregame_prices.parquet',index=False)
 info={'completed_tickers':len(cache),'price_rows':len(df),'distinct_priced_tickers':int(df.ticker.nunique()) if len(df) else 0,'errors':dict(errors),'by_series_horizon':df.groupby(['series','horizon']).agg(rows=('ticker','size'),games=('game_id','nunique')).reset_index().to_dict('records') if len(df) else []}
 (HERE/'candle_coverage.json').write_text(json.dumps(info,indent=2)+'\n');print(json.dumps(info,indent=2))
if __name__=='__main__':main()
