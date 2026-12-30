import importlib.util, json, sys, time
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path('/workspace/master-betting')
HERE = ROOT/'research/freebuff_runs'
WORK = HERE/'fbq_ac1229_2_work'
T0=time.time()
def log(m): print(f'[{time.time()-T0:6.1f}s] {m}', flush=True)

spec = importlib.util.spec_from_file_location('fbq902', str(HERE/'fbq902_env_early_listing_first_hour_vs_close.py'))
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
(WORK/'b1cache').mkdir(exist_ok=True)
m.WORK = WORK/'b1cache'

legs = pd.read_parquet(WORK/'kalshi_legs.parquet')
y = legs[legs.side=='yes'].drop_duplicates('ticker').copy()
y['market_group'] = y['market_type']
y['is_prop'] = y['market_type'].str.startswith('prop')
es = y['event_ticker'].astype(str).str.split('-').str[1]
y['pair'] = es.str[7:]
y['line'] = pd.to_numeric(y['e_line'], errors='coerce')
y['player'] = y['e_player'].fillna('').astype(str)
p = y[['ticker','sport','et_date','market_group','is_prop','series','line','player','pair']].copy()
log(f'calling build_b1_close on {len(p):,} tickers')
g = m.build_games_master()
log(f'games master {len(g):,}')
p2, audit = m.build_b1_close(p, g, None)
log(f'B1 returned {len(p2):,}; audit={audit}')
b1 = p2[['ticker','b1_p','b1_books']].drop_duplicates('ticker')
b1.to_parquet(WORK/'b1_ticker.parquet', index=False)
(WORK/'b1_audit.json').write_text(json.dumps({'audit': audit, 'tickers': int(len(b1)), 'matched': int(b1.b1_p.notna().sum())}, indent=2))
print(b1.head().to_string())
