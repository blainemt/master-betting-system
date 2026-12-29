#!/usr/bin/env python3
"""Check timestamp boundaries and uniqueness on the retained price artifact."""
from pathlib import Path
import json,pandas as pd
H=Path(__file__).resolve().parent
p=pd.read_parquet(H/'kalshi_pregame_prices.parquet');start=pd.to_datetime(p.scheduled_start_utc,utc=True);end=pd.to_datetime(p.candle_end_utc,utc=True)
assert (end<start).all(), 'post-start candle'
for horizon,hours in [('t24',24),('t6',6)]:
 mask=p.horizon==horizon;assert (end[mask]<start[mask]-pd.Timedelta(hours=hours)).all(),f'{horizon} cutoff'
assert not p.duplicated(['ticker','horizon']).any(), 'duplicate price point'
result={'rows':len(p),'tickers':int(p.ticker.nunique()),'all_full_candles_before_start':True,'t24_t6_before_cutoff':True,'duplicate_ticker_horizons':0,'timestamp_basis':'retrospective ESPN start; no independent historic schedule-change receipt','availability':'quotes not fills; sizes not provided'}
(H/'price_audit.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
