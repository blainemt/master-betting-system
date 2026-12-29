#!/usr/bin/env python3
"""Step 3 (prereg section 3, 'Candle validation before scoring'): on the stored live observations (stored_live_obs.jsonl.gz, extracted
read-only from research/ncaab/capture/quotes.jsonl), compare the yes_ask close of the last candle with end_period_ts <= observed_at to the
stored ya. Decision statistic: median absolute difference over all compared rows; if > 0.01, score.py refuses to run.
Also reports yes_bid, and the subset where that candle is <= 180 s old (descriptive). Writes candle_validation.json. Paper only."""
import json, gzip, bisect, collections
from datetime import datetime
from pathlib import Path
HERE = Path(__file__).resolve().parent; H = HERE / 'kalshi_hist'
def ts(s): return datetime.fromisoformat(s.replace('Z', '+00:00')).timestamp()
C = {}
def candles(ek):
    if ek not in C:
        p = H / 'candles' / f'{ek}.json.gz'
        C[ek] = {k: sorted(v) for k, v in json.load(gzip.open(p, 'rt')).items()} if p.exists() else None
    return C[ek]
da, db, da_f = [], [], []; cnt = collections.Counter(); per_series = collections.defaultdict(list)
for l in gzip.open(HERE / 'stored_live_obs.jsonl.gz', 'rt'):
    r = json.loads(l)
    if r['ya'] is None or r['yb'] is None: cnt['stored_missing_quote'] += 1; continue
    ek = r['ticker'].rsplit('-', 1)[0]
    cs = candles(ek)
    if cs is None: cnt['no_candle_file'] += 1; continue
    v = cs.get(r['ticker'])
    if not v: cnt['ticker_has_no_candles'] += 1; continue
    t = ts(r['observed_at']); ends = [c[0] for c in v]
    i = bisect.bisect_right(ends, t) - 1
    if i < 0: cnt['no_candle_at_or_before'] += 1; continue
    c = v[i]
    if c[2] is None or c[1] is None: cnt['candle_null_quote'] += 1; continue
    a = abs(c[2] - r['ya']); b = abs(c[1] - r['yb'])
    da.append(a); db.append(b); per_series[r['series']].append(a); cnt['compared'] += 1
    if t - c[0] <= 180: da_f.append(a)
def summ(v):
    if not v: return None
    v = sorted(v); n = len(v)
    return {'n': n, 'median_abs': v[(n - 1) // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2, 'mean_abs': sum(v) / n,
            'share_exact': sum(1 for x in v if x < 1e-9) / n, 'share_within_0.01': sum(1 for x in v if x <= 0.0100001) / n, 'p95': v[int(0.95 * (n - 1))]}
out = {'counts': dict(cnt), 'yes_ask_all': summ(da), 'yes_bid_all': summ(db), 'yes_ask_candle_age_le_180s': summ(da_f),
       'yes_ask_by_series': {k: summ(v) for k, v in sorted(per_series.items())}}
out['decision'] = 'PASS (median abs diff <= 0.01)' if out['yes_ask_all'] and out['yes_ask_all']['median_abs'] <= 0.01 else 'FAIL: stop, do not score'
(HERE / 'candle_validation.json').write_text(json.dumps(out, indent=1) + '\n')
print(json.dumps(out, indent=1))
