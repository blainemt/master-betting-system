import os, time, threading, glob
import pandas as pd, numpy as np
from concurrent.futures import ThreadPoolExecutor

OUT = '/workspace/master-betting/research/freebuff_runs/fbq529_work'
PARTS = f'{OUT}/candles_parts'
os.makedirs(PARTS, exist_ok=True)
B = 'https://api.elections.kalshi.com/trade-api/v2'
meta = pd.read_parquet(f'{OUT}/kalshi_k_meta_mapped.parquet')
meta = meta[meta.game_pk.notna()].copy().reset_index(drop=True)
print('markets to fetch', len(meta), flush=True)

tsess = {}
def get_sess():
    tid = threading.get_ident()
    if tid not in tsess:
        s = __import__('requests').Session()
        s.headers['User-Agent'] = 'research; fbq529'
        tsess[tid] = s
    return tsess[tid]

def job(row):
    t = row.ticker
    try:
        ct = int(pd.Timestamp(row.close_time).timestamp())
        ot = int(pd.Timestamp(row.open_time).timestamp())
        start = max(ot - 3600, ct - 48 * 3600)
        s = get_sess()
        u = f'{B}/historical/markets/{t}/candlesticks'
        r = None
        for i in range(4):
            try:
                r = s.get(u, params={'start_ts': start, 'end_ts': ct, 'period_interval': 60}, timeout=20)
                if r.status_code == 200:
                    break
                if r.status_code == 404:
                    return (t, None, None, None, None, None, None, None, 0, None)
                time.sleep(1.0 * (i + 1))
            except Exception:
                time.sleep(1.0 * (i + 1))
        if r is None or r.status_code != 200:
            return (t, None, None, None, None, None, None, None, 0, None)
        cs = r.json().get('candlesticks', [])
        tip = row.tip_ts if row.tip_ts is not None else ct - 3 * 3600
        pre = []
        for x in cs:
            ts = int(x['end_period_ts'])
            if ts <= tip - 60:
                yb = (x.get('yes_bid') or {}).get('close')
                ya = (x.get('yes_ask') or {}).get('close')
                pre.append((ts,
                            float(yb) if yb not in (None, '') else np.nan,
                            float(ya) if ya not in (None, '') else np.nan))
        if not pre:
            return (t, None, None, None, None, None, None, None, 0, None)
        pre.sort()
        ts_last, yb, ya = pre[-1]
        ya_vals = [p[2] for p in pre if np.isfinite(p[2])]
        yb_vals = [p[1] for p in pre if np.isfinite(p[1])]
        def snap(delta):
            c = [p for p in pre if p[0] <= tip - delta]
            return (c[-1][1], c[-1][2]) if c else (np.nan, np.nan)
        b60, a60 = snap(3600)
        b6, a6 = snap(6 * 3600)
        return (t, ts_last, yb, ya,
                min(ya_vals) if ya_vals else np.nan,
                min(yb_vals) if yb_vals else np.nan,
                a60, a6, len(pre), b6)
    except Exception:
        return (t, None, None, None, None, None, None, None, 0, None)

COLS = ['ticker', 'quote_ts', 'yes_bid_pre', 'yes_ask_pre', 'min_yes_ask_pre',
        'min_yes_bid_pre', 'yes_ask_60m', 'yes_ask_6h', 'n_pre_candles', 'yes_bid_6h']
todo = list(meta.itertuples())
done_files = sorted(glob.glob(f'{PARTS}/part_*.parquet'))
done_tickers = set()
for f in done_files:
    try:
        done_tickers |= set(pd.read_parquet(f, columns=['ticker']).ticker)
    except Exception:
        pass
todo = [r for r in todo if r.ticker not in done_tickers]
print('remaining after parts', len(todo), flush=True)

t0 = time.time()
CH = 1500
with ThreadPoolExecutor(28) as ex:
    for start in range(0, len(todo), CH):
        chunk = todo[start:start + CH]
        rows = []
        for n, res in enumerate(ex.map(job, chunk), 1):
            rows.append(res)
            if n % 500 == 0:
                print('part', start // CH, 'done', n, 'overall', start + n, '/', len(todo),
                      round(time.time() - t0), 's', flush=True)
        q = pd.DataFrame(rows, columns=COLS)
        q.to_parquet(f'{PARTS}/part_{start // CH:04d}.parquet', compression='zstd', index=False)
        print('saved part', start // CH, 'rows', len(q), 'with_ask', int(q.yes_ask_pre.notna().sum()),
              'sec', round(time.time() - t0), flush=True)

parts = [pd.read_parquet(f) for f in sorted(glob.glob(f'{PARTS}/part_*.parquet'))]
q = pd.concat(parts, ignore_index=True).drop_duplicates('ticker')
out = meta.merge(q, on='ticker', how='left')
out.to_parquet(f'{OUT}/kalshi_k_quotes.parquet', compression='zstd', index=False)
print('DONE markets', len(out), 'with_ask', int(out.yes_ask_pre.notna().sum()),
      'spread<=.05', int(((out.yes_ask_pre - out.yes_bid_pre) <= 0.05 + 1e-9).sum()),
      'sec', round(time.time() - t0), flush=True)
