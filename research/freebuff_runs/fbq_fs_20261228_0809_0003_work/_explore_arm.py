import duckdb, pandas as pd, numpy as np, json, re, math, importlib.util
from difflib import SequenceMatcher
con = duckdb.connect(); con.execute("PRAGMA memory_limit='1200MB'")
qglob = 'research/model_continuous/quote_time_log/log/*.parquet'
mspec = importlib.util.spec_from_file_location('ms', 'research/freebuff_runs/fbq_ac1228_4_work/inputs/maker_fill_simulator.py')
ms = importlib.util.module_from_spec(mspec); mspec.loader.exec_module(ms)

# load settled results
res = {}
with open('research/forward_tracker/results.jsonl') as f:
    for line in f:
        try: o = json.loads(line)
        except Exception: continue
        if o.get('status') == 'finalized' and o.get('result') in ('yes', 'no'):
            res[str(o['ticker'])] = o['result']

# shadow sim check
sh = ms.standardize_shadow_cache('research/freebuff_runs/fbq404_work/shadow_sim.parquet')
print('shadow cols', list(sh.columns))
shs = sh[sh['series'] == 'KXNCAAMBSPREAD'].copy()
print('shadow spread rows', len(shs), 'tickers', shs['ticker'].nunique(), 'dates', sorted(shs['slate_date'].unique()))
print(shs[['ticker','side','slate_date','minutes_to_tip','bid','ask','hit','future_min_ask','fill_at_L','fill_at_L_plus_1c']].head().to_string())

# Get quote rows for shadow tickers to compare
tks = sorted(shs['ticker'].unique())[:3]
print('sample shadow tickers', tks)
qq = con.execute(f"""
SELECT ticker, side, minutes_to_tip, yes_bid, yes_ask, no_bid, no_ask, bid, ask, game_key, line, yes_sub_title
FROM read_parquet('{qglob}', union_by_name=True)
WHERE series='KXNCAAMBSPREAD' AND ticker IN ({','.join("'"+t+"'" for t in tks)})
ORDER BY ticker, side, minutes_to_tip LIMIT 10
""").df()
print(qq.to_string())
