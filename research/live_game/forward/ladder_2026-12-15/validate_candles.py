#!/usr/bin/env python3
"""Validate public Kalshi 1-min candlesticks (yes_ask/yes_bid close) against the stored in-game ladder batches
(joined_ladder/batches_*.jsonl, from snapshots.db before the restore). Paper only, public read-only endpoints, polite pacing.
Writes kalshi_hist/validation_vs_batches.json and cached candles under kalshi_hist/candles/."""
import json, time, urllib.request, urllib.error, collections
from pathlib import Path
from datetime import datetime, timezone
HERE = Path(__file__).resolve().parent
JL = HERE.parents[1] / 'capture/joined_ladder'
CD = HERE / 'kalshi_hist/candles'; CD.mkdir(parents=True, exist_ok=True)
BASE = 'https://api.elections.kalshi.com/trade-api/v2'
stats = collections.Counter()
def get(url):
    for i in range(5):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'master-betting-paper-research'})
            with urllib.request.urlopen(req, timeout=30) as r:
                stats['ok'] += 1; return json.loads(r.read())
        except urllib.error.HTTPError as e:
            stats[f'http_{e.code}'] += 1
            if e.code == 429: time.sleep(10 * (i + 1)); continue
            if e.code == 404: return None
            time.sleep(3)
        except Exception:
            stats['err'] += 1; time.sleep(3)
    return None
def ts(s): return datetime.fromisoformat(s.replace('Z', '+00:00')).timestamp()
def candles(series, ticker, lo, hi):
    p = CD / f'{ticker}.json'
    if p.exists(): return json.loads(p.read_text())
    d = get(f'{BASE}/series/{series}/markets/{ticker}/candlesticks?start_ts={int(lo)}&end_ts={int(hi)}&period_interval=1')
    time.sleep(0.35)
    cs = (d or {}).get('candlesticks', [])
    p.write_text(json.dumps(cs)); return cs
res = {'games': {}}
diffs_ask, diffs_bid, diffs_prev = [], [], []
for day in ('2026-12-12', '2026-12-13'):
    byb = collections.defaultdict(list)
    for l in open(JL / f'batches_{day}.jsonl'):
        b = json.loads(l)
        if b['league'] == 'nba': byb[b['event_id']].append(b)
    for eid, bs in byb.items():
        g = {'batches': len(bs), 'rungs_compared': 0, 'missing_candle': 0}
        lo = min(ts(b['batch_ts']) for b in bs) - 600; hi = max(ts(b['batch_ts']) for b in bs) + 4 * 3600
        tick_c = {}
        for b in bs:
            series = b['kalshi_event'].split('-')[0]
            bt = ts(b['batch_ts'])
            for r in b['rungs']:
                tk = r['ticker']
                if tk not in tick_c: tick_c[tk] = candles(series, tk, lo, hi)
                cs = tick_c[tk]
                # candle whose end_period_ts is the first minute boundary >= batch time (close at/after batch), and the previous one
                after = [c for c in cs if c['end_period_ts'] >= bt]
                before = [c for c in cs if c['end_period_ts'] < bt]
                if not after:
                    g['missing_candle'] += 1; continue
                c = min(after, key=lambda c: c['end_period_ts'])
                try:
                    ya = float(c['yes_ask']['close_dollars']); yb = float(c['yes_bid']['close_dollars'])
                except Exception:
                    g['missing_candle'] += 1; continue
                diffs_ask.append(abs(ya - r['yes_ask'])); diffs_bid.append(abs(yb - r['yes_bid']))
                if before:
                    cp = max(before, key=lambda c: c['end_period_ts'])
                    try: diffs_prev.append(abs(float(cp['yes_ask']['close_dollars']) - r['yes_ask']))
                    except Exception: pass
                g['rungs_compared'] += 1
        res['games'][eid] = g
def summ(v):
    if not v: return None
    v = sorted(v); n = len(v)
    return {'n': n, 'mean_abs': sum(v) / n, 'median_abs': v[n // 2], 'share_exact': sum(1 for x in v if x < 1e-9) / n,
            'share_le_0.01': sum(1 for x in v if x <= 0.0100001) / n, 'share_le_0.02': sum(1 for x in v if x <= 0.0200001) / n, 'p95': v[int(0.95 * (n - 1))]}
res['yes_ask_candle_close_at_or_after_batch'] = summ(diffs_ask)
res['yes_bid_candle_close_at_or_after_batch'] = summ(diffs_bid)
res['yes_ask_candle_close_before_batch'] = summ(diffs_prev)
res['http'] = dict(stats)
(HERE / 'kalshi_hist/validation_vs_batches.json').write_text(json.dumps(res, indent=1))
print(json.dumps({k: v for k, v in res.items() if k != 'games'}, indent=1)); print(json.dumps(res['games']))
