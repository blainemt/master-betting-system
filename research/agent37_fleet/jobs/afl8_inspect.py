
import pandas as pd, numpy as np, json, os, collections
from pathlib import Path
pd.set_option('display.width',240);pd.set_option('display.max_columns',100)
R=Path('/workspace/master-betting')
d=pd.read_parquet(R/'research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet',columns=['ticker','event_ticker','series','tier','scheduled_start_utc','horizon','candle_end_utc','yes_bid','yes_ask','floor_strike','yes_sub_title'])
print(d.head(4).to_string())
print(d.series.value_counts().head(40).to_string())
print(d.horizon.value_counts(dropna=False).to_string())
print(d.scheduled_start_utc.min(),d.scheduled_start_utc.max())

n=pd.read_parquet(R/'research/model_continuous/nightly_2026-12-09/joined.parquet')
print('\nnightly',n.market.value_counts().to_dict())
print(n.groupby('horizon').size())
print('dates',n.date.value_counts().sort_index().to_dict())

f=pd.read_parquet(R/'research/agent37_fleet/jobs/afl4_priced_inputs/track_a/fs_forward.parquet')
print('\nforward',f.hit.value_counts(dropna=False).to_dict(),f.ask.min(),f.ask.max())
print(f[f.sport=='NHL'].drop(columns='hit').head(3).to_string())

e=pd.read_parquet(R/'research/strategy_lab/exp172_nfl_sides.parquet')
print('\nnfl',e.series.value_counts().to_dict(),e.result.value_counts(dropna=False).to_dict())
print('pre', (e.candle_end<e.kick).sum(),len(e),'unique',e.ticker.nunique())

# find all_quotes_count
inv=pd.read_csv(R/'research/agent37_fleet/jobs/afl7_inputs/rfq_inventory.csv')
print(inv.columns.tolist())
