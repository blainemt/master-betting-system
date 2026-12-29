#!/usr/bin/env python3
"""SLQ-086: Empirical multi-leg Kalshi RFQ haircut curve from real fills and
break-even haircut frontier for FBQ-836 RT2/RT3/RT4 cross-game combos.

Research only. Read-only inputs. No bets, no live APIs, no SQLite, no git.
Writes ONLY under research/freebuff_runs/.
"""
import os, json, math, itertools, datetime, time
from collections import defaultdict, Counter

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pyarrow.compute as pc

ROOT = '/workspace/master-betting'
FR = os.path.join(ROOT, 'research/freebuff_runs')
COMBOS = os.path.join(ROOT, 'data/real_kalshi_combos.jsonl')
QUOTE_LOG_DIR = os.path.join(ROOT, 'research/model_continuous/quote_time_log/log')
RESULTS_JSONL = os.path.join(ROOT, 'research/forward_tracker/results.jsonl')
PANEL = os.path.join(FR, 'fbq825_work/panel.parquet')
FBQ836_JSON = os.path.join(FR, 'fbq836_rt_parlay_right_tail_breakout_yes_legs_ticket_architecture_rfq_haircut.json')
FBQ706_JSON = os.path.join(FR, 'fbq706_slq074_c1_pair_type_copula_sgpx_vs_exact_rfq_haircut_curve.json')
FBQ778_JSON = os.path.join(FR, 'fbq778_strat_model_optimism_ratio_guard.json')

OUT_BASE = os.path.join(FR, 'slq086_empirical_multileg_rfq_haircut_curve_2_to_8_legs_breakeven_frontier')
OUT_JSON = OUT_BASE + '.json'
OUT_MD = OUT_BASE + '.md'

SEED = 86086
B_BOOT = 5000
K0_SHRINK = 10.0  # a-priori pseudo-count shrinkage toward monotone isotonic curve
MAX_AGE_PRIMARY = 10.0
AGE_SENS = [2.0, 5.0, 10.0, 30.0, 60.0]
LAG_PLACEBO = [30.0, 60.0]
H_GRID = np.round(np.arange(0.0, 0.30001, 0.01), 6)
SLATE_EXCLUDE = {'2026-11-28', '2026-11-29', '2024-11-28', '2024-11-29', '2025-11-28', '2025-11-29'}

K_BUCKETS = ['2', '3', '4', '5', '6', '7', '8', '9-12', '13-17', '18-28', '29+']


def taker_fee(p):
    """Exact Kalshi taker fee ceil(0.07*p*(1-p)*100)/100 for $1 contract."""
    p = float(p)
    if not (0.0 < p < 1.0):
        return 0.0
    return math.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def parse_ts_any(v):
    if v is None or v == '':
        return None
    if isinstance(v, (int, float)):
        try:
            return pd.Timestamp(float(v), unit='s', tz='UTC')
        except Exception:
            return None
    s = str(v).strip()
    if not s:
        return None
    # epoch-like string
    if s.replace('.', '', 1).isdigit():
        try:
            x = float(s)
            if x > 1e11:
                x = x / 1000.0
            return pd.Timestamp(x, unit='s', tz='UTC')
        except Exception:
            pass
    s2 = s.replace(' PDT', '-07:00').replace(' PST', '-08:00').replace(' PT', '-08:00')
    try:
        t = pd.Timestamp(s2)
        if t.tzinfo is None:
            t = t.tz_localize('UTC')
        return t.tz_convert('UTC')
    except Exception:
        return None


def k_bucket(n):
    if n <= 8:
        return str(int(n))
    if n <= 12:
        return '9-12'
    if n <= 17:
        return '13-17'
    if n <= 28:
        return '18-28'
    return '29+'


def price_band(p):
    if p < 0.01:
        return '<1c'
    if p < 0.05:
        return '1-5c'
    if p < 0.20:
        return '5-20c'
    if p < 0.50:
        return '20-50c'
    return '>=50c'


def extract_legs(r):
    legs = r.get('legs')
    out = []
    if not isinstance(legs, list):
        return out
    for l in legs:
        tck = None
        side = 'yes'
        e_ask = None
        e_mid = None
        bad = False
        if isinstance(l, dict):
            tck = l.get('ticker') or l.get('market_ticker')
            side = str(l.get('side') or 'yes').lower()
            for k in ('side_ask', 'ask', 'live_ask'):
                if l.get(k) is not None:
                    try:
                        e_ask = float(l[k]); break
                    except Exception:
                        pass
            if l.get('mid') is not None:
                try:
                    e_mid = float(l['mid'])
                except Exception:
                    pass
            if e_mid is None and l.get('bid') is not None and e_ask is not None:
                try:
                    e_mid = 0.5 * (float(l['bid']) + e_ask)
                except Exception:
                    pass
            for k in ('status', 'injury_status', 'off_status', 'espn_status'):
                sv = str(l.get(k) or '').strip().lower()
                if sv in ('out', 'o', 'dnp', 'void', 'scalar', 'doubtful') and sv:
                    if sv in ('out', 'dnp', 'void', 'scalar'):
                        bad = True
        elif isinstance(l, (list, tuple)) and len(l) >= 1 and isinstance(l[0], str):
            tck = l[0]
            if len(l) >= 2 and isinstance(l[1], str):
                side = l[1].lower()
            if len(l) >= 3:
                try:
                    e_ask = float(l[2])
                except Exception:
                    pass
            if len(l) >= 4:
                try:
                    e_mid = float(l[3])
                except Exception:
                    pass
        if tck:
            out.append({'ticker': str(tck), 'side': 'no' if side.startswith('no') else 'yes',
                        'embedded_ask': e_ask, 'embedded_mid': e_mid, 'bad_status': bad})
    return out


def extract_fill_from_row(r):
    """Return (price, ts_utc, weight, source) if row is a fill-like row, else None."""
    ev = str(r.get('event') or '').lower()
    if ev in ('settlement', 'close', 'correction', 'missed_legs_final_regrade',
              'leg_grades_update', 'ev_correction', 'combo_group', 'combo_placed',
              'ticket_dead_unsettled'):
        return None
    fills = r.get('fills')
    ps, ws, tss = [], [], []
    if isinstance(fills, list) and fills:
        for f in fills:
            if not isinstance(f, dict):
                continue
            p = None
            if f.get('yes_price_dollars') not in (None, ''):
                try: p = float(f['yes_price_dollars'])
                except Exception: p = None
            elif f.get('no_price_dollars') not in (None, ''):
                try: p = 1.0 - float(f['no_price_dollars'])
                except Exception: p = None
            elif f.get('yes_price') is not None:
                try: p = float(f['yes_price'])
                except Exception: p = None
            if p is not None and 0.0 < p < 1.0:
                try: w = float(f.get('count_fp') or f.get('contracts') or 1.0)
                except Exception: w = 1.0
                if not math.isfinite(w) or w <= 0: w = 1.0
                ps.append(p); ws.append(w)
            for k in ('created_time', 'ts'):
                tv = parse_ts_any(f.get(k))
                if tv is not None:
                    tss.append(tv); break
    if not ps:
        for k in ('yes_price', 'fill_yes_price'):
            if r.get(k) is not None:
                try:
                    p = float(r[k])
                    if 0.0 < p < 1.0:
                        ps.append(p); ws.append(1.0)
                        break
                except Exception:
                    pass
    if not ps:
        return None
    if not tss:
        for k in ('fill_ts_utc', 'executed_ts', 'accept_ts_utc', 'ts_pt', 'placed_pt', 'placed_at', 'fill_pt'):
            tv = parse_ts_any(r.get(k))
            if tv is not None:
                tss.append(tv); break
    if not tss:
        return None
    price = float(np.average(ps, weights=ws)) if len(ps) else None
    ts = min(tss)  # earliest fill in the ticket; strict pre-fill snapshot matching
    return price, ts, float(sum(ws)), ('fills' if isinstance(fills, list) and fills else 'receipt')


def extract_fills():
    rows = []
    with open(COMBOS, 'r') as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    groups = {}
    coord_stats = Counter()
    for i, r in enumerate(rows):
        tck = r.get('ticker') or r.get('market_ticker')
        if not tck:
            mv = r.get('market')
            if isinstance(mv, str) and '-' in mv:
                tck = mv
        key = str(tck) if tck else 'ROW_%d' % i
        g = groups.setdefault(key, {
            'ticket': key, 'legs': [], 'fills': [], 'slate_dates': set(), 'tags': set(),
            'events': set(), 'n_legs_fields': set(), 'source_rows': 0,
        })
        g['source_rows'] += 1
        if r.get('slate_date'):
            g['slate_dates'].add(str(r['slate_date']))
        if r.get('tag'):
            g['tags'].add(str(r['tag']))
        if r.get('event'):
            g['events'].add(str(r['event']))
        if r.get('n_legs') is not None:
            try: g['n_legs_fields'].add(int(r['n_legs']))
            except Exception: pass
        legs = extract_legs(r)
        if len(legs) > len(g['legs']):
            g['legs'] = legs
        fr = extract_fill_from_row(r)
        if fr is not None:
            g['fills'].append(fr)
    fills = []
    drop = Counter()
    for key, g in groups.items():
        if not g['fills']:
            continue
        if not g['legs']:
            drop['no_legs'] += 1
            continue
        # aggregate partial fills of same ticket (contract-weighted price, earliest ts)
        ps = [x[0] for x in g['fills']]
        ws = [x[2] for x in g['fills']]
        ts = min(x[1] for x in g['fills'])
        price = float(np.average(ps, weights=ws)) if sum(ws) > 0 else float(np.mean(ps))
        if not (0.0 < price < 1.0):
            drop['bad_price_range'] += 1
            continue
        if any(l.get('bad_status') for l in g['legs']):
            drop['out_dnp_void_scalar_leg'] += 1
            continue
        fill_date_et = ts.tz_convert('America/New_York').strftime('%Y-%m-%d')
        slate_vals = set(g['slate_dates'])
        if fill_date_et in SLATE_EXCLUDE or any(s in SLATE_EXCLUDE for s in slate_vals):
            drop['nov2829_excluded'] += 1
            continue
        fills.append({
            'ticket': key,
            'n_legs': len(g['legs']),
            'legs': g['legs'],
            'p_fill': price,
            'fill_ts_utc': ts,
            'fill_ts_utc_str': ts.strftime('%Y-%m-%dT%H:%M:%S.%fZ'),
            'fill_date_et': fill_date_et,
            'slate_date_row': sorted(slate_vals)[0] if slate_vals else None,
            'tags': sorted(g['tags']),
            'events': sorted(g['events']),
            'n_fill_rows': len(g['fills']),
            'source_rows': g['source_rows'],
            'pow_contracts': float(sum(ws)),
        })
    # fill-level duplicate removal: if same ticket duplicate impossible (grouped); also drop exact dup ts+price+legs
    seen = set()
    uniq = []
    for f in fills:
        sig = (f['ticket'], f['fill_ts_utc_str'], round(f['p_fill'], 8))
        if sig in seen:
            drop['duplicate_ticket'] += 1
            continue
        seen.add(sig); uniq.append(f)
    uniq.sort(key=lambda x: x['fill_ts_utc'])
    return uniq, rows, drop, dict(coord_stats)


def cluster_boot_mean(vals, clusters, B=B_BOOT, seed=SEED):
    vals = np.asarray(vals, float)
    clusters = np.asarray(clusters)
    if len(vals) == 0:
        return None, None, None, None
    df = pd.DataFrame({'v': vals, 'c': clusters})
    agg = df.groupby('c')['v'].agg(['sum', 'count']).reset_index()
    sums = agg['sum'].values.astype(float)
    cnts = agg['count'].values.astype(float)
    G = len(sums)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    bsum = sums[idx].sum(axis=1)
    bcnt = cnts[idx].sum(axis=1)
    bm = bsum / np.maximum(bcnt, 1e-12)
    lo, hi = np.quantile(bm, [0.025, 0.975])
    return float(vals.mean()), float(lo), float(hi), bm


def pava_increasing(vals, weights):
    """Weighted isotonic (non-decreasing) PAVA."""
    vals = [float(v) for v in vals]
    weights = [float(w) for w in weights]
    blocks = []
    for v, w in zip(vals, weights):
        blocks.append([v, w, [v]])
        while len(blocks) >= 2:
            v1, w1, _ = blocks[-2]
            v2, w2, _ = blocks[-1]
            if w2 <= 0 or w1 <= 0:
                break
            if v1 > v2:
                nv = (v1 * w1 + v2 * w2) / (w1 + w2)
                blocks[-2] = [nv, w1 + w2, blocks[-2][2] + blocks[-1][2]]
                blocks.pop()
            else:
                break
    out = []
    for v, w, members in blocks:
        out.extend([v] * len(members))
    return out


def bh_holm(pvals):
    """pvals: list of (key,p) or None. Returns dict key -> (q_bh, q_holm)."""
    items = [(k, p) for k, p in pvals if p is not None and np.isfinite(p)]
    m = len(items)
    res = {}
    if m == 0:
        return res, 0, 0
    # BH
    order = sorted(range(len(items)), key=lambda i: items[i][1])
    q_bh = [1.0] * m
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        q = min(prev, items[i][1] * m / rank)
        prev = q
        q_bh[i] = q
    # Holm
    q_holm = [1.0] * m
    prev = 0.0
    for rank, i in enumerate(order, start=1):
        p_adj = min(1.0, items[i][1] * (m - rank + 1))
        prev = max(prev, p_adj)
        q_holm[i] = prev
    for idx, (k, p) in enumerate(items):
        res[k] = (float(q_bh[idx]), float(q_holm[idx]))
    return res, sum(q <= 0.05 for q in q_bh), sum(q <= 0.05 for q in q_holm)


def scan_quote_log(target_ranges, results_tickers):
    """Single pass over quote_time_log: coverage + rows around target fills."""
    files = sorted(f for f in os.listdir(QUOTE_LOG_DIR) if f.endswith('.parquet'))
    target_list = list(target_ranges.keys())
    target_arr = pa.array(target_list)
    min_map = {k: v[0] for k, v in target_ranges.items()}
    max_map = {k: v[1] for k, v in target_ranges.items()}
    cols = ['ticker', 'game_start_utc', 'snapshot_ts_utc', 'snapshot_ts_pt', 'side', 'ask', 'mid',
            'bid', 'yes_bid', 'yes_ask', 'no_bid', 'no_ask', 'event_ticker', 'game_key', 'sport',
            'minutes_to_tip', 'pregame', 'market_status', 'ask_valid']
    all_tickers = set()
    et_dates = set()
    result_matched = set()
    n_rows_total = 0
    kept_chunks = []
    t0 = time.time()
    for fi, fn in enumerate(files):
        p = os.path.join(QUOTE_LOG_DIR, fn)
        t = pq.read_table(p, columns=cols)
        n_rows_total += t.num_rows
        # coverage: unique tickers and game ET dates
        tk = t.column('ticker').to_pylist()
        ut = set(x for x in tk if x)
        all_tickers.update(ut)
        result_matched.update(ut & results_tickers)
        gs = t.column('game_start_utc').to_pylist()
        gs_u = sorted(set(x for x in gs if x))
        for x in gs_u:
            try:
                dt = pd.Timestamp(x)
                if dt.tzinfo is None:
                    dt = dt.tz_localize('UTC')
                et_dates.add(dt.tz_convert('America/New_York').strftime('%Y-%m-%d'))
            except Exception:
                pass
        if target_list:
            mask = pc.is_in(t.column('ticker'), value_set=target_arr)
            ft = t.filter(mask)
            if ft.num_rows > 0:
                sub = ft.to_pandas()
                sub['snap_dt'] = pd.to_datetime(sub['snapshot_ts_utc'], utc=True, errors='coerce')
                sub = sub[sub['snap_dt'].notna()].copy()
                sub['snap_epoch'] = sub['snap_dt'].map(lambda x: x.timestamp())
                mn = sub['ticker'].map(min_map).astype(float)
                mx = sub['ticker'].map(max_map).astype(float)
                pre = (sub['snap_epoch'] >= mn - 7200.0) & (sub['snap_epoch'] <= mx + 1.0)
                sub = sub[pre]
                if len(sub):
                    kept_chunks.append(sub[['ticker', 'snap_dt', 'side', 'ask', 'mid', 'bid',
                                            'yes_bid', 'yes_ask', 'no_bid', 'no_ask',
                                            'event_ticker', 'game_key', 'sport', 'game_start_utc',
                                            'minutes_to_tip', 'pregame', 'market_status', 'ask_valid']])
        if (fi + 1) % 100 == 0:
            print('quote scan', fi + 1, '/', len(files), 'elapsed %.1fs' % (time.time() - t0), flush=True)
    qdf = pd.concat(kept_chunks, ignore_index=True) if kept_chunks else pd.DataFrame(columns=cols)
    coverage = {
        'n_files': len(files),
        'n_rows': int(n_rows_total),
        'unique_tickers': int(len(all_tickers)),
        'et_dates': sorted(et_dates),
        'n_et_dates': int(len(et_dates)),
        'results_unique_tickers': int(len(results_tickers)),
        'quote_results_matched_tickers': int(len(result_matched)),
        'gate_15_et_dates': bool(len(et_dates) >= 15),
        'gate_23k_legs': bool(len(all_tickers) >= 23000),
        'gate_pass': bool(len(et_dates) >= 15 and len(all_tickers) >= 23000),
        'scan_seconds': round(time.time() - t0, 1),
    }
    return qdf, coverage


def valid_quote_rows(sub):
    if len(sub) == 0:
        return sub
    d = sub.copy()
    d['pregame_b'] = d['pregame'].fillna(False).astype(bool)
    d['ask_valid_b'] = d['ask_valid'].fillna(False).astype(bool)
    d['mtt'] = pd.to_numeric(d['minutes_to_tip'], errors='coerce')
    d['ask_f'] = pd.to_numeric(d['ask'], errors='coerce')
    d['mid_f'] = pd.to_numeric(d['mid'], errors='coerce')
    d['ms'] = d['market_status'].fillna('').astype(str).str.lower()
    m = (d['pregame_b'] & d['ask_valid_b'] & (d['mtt'] > 0) &
         (d['ask_f'] > 0) & (d['ask_f'] < 1) & (d['mid_f'] > 0) & (d['mid_f'] < 1) &
         (d['ms'] == 'active'))
    return d[m]


def best_leg_snapshot(leg, fill_ts, qgroups, lag_min=0.0, max_age_min=None):
    tck = leg['ticker']; side = leg['side']
    sub = qgroups.get((tck, side))
    if sub is None or len(sub) == 0:
        return None, 'no_quote_rows_after_2026-12-03T06:18Z' if fill_ts <= pd.Timestamp('2026-12-03T06:18:05Z') else 'leg_ticker_missing_in_quote_log'
    cutoff = fill_ts - pd.Timedelta(minutes=lag_min)
    before = sub[sub['snap_dt'] <= cutoff]
    if len(before) == 0:
        return None, 'no_snapshot_before_fill_or_lag'
    valid = valid_quote_rows(before)
    if len(valid) == 0:
        return None, 'snapshot_invalid_or_pregame_filter'
    row = valid.sort_values('snap_dt').iloc[-1]
    age = (fill_ts - row['snap_dt']).total_seconds() / 60.0
    if max_age_min is not None and age > max_age_min:
        return None, 'stale_snapshot_gt_%gmin' % max_age_min
    return {
        'ticker': tck, 'side': side, 'snap_dt': row['snap_dt'], 'age_min': age,
        'ask': float(row['ask_f']), 'mid': float(row['mid_f']),
        'event_ticker': row.get('event_ticker'), 'game_key': row.get('game_key'),
        'sport': row.get('sport'), 'game_start_utc': row.get('game_start_utc'),
        'yes_ask': float(row['yes_ask']) if pd.notna(row.get('yes_ask')) else None,
        'no_ask': float(row['no_ask']) if pd.notna(row.get('no_ask')) else None,
        'yes_bid': float(row['yes_bid']) if pd.notna(row.get('yes_bid')) else None,
    }, None


def evaluate_fill_matching(fill, qgroups):
    """Compute leg snapshots once for lag=0,30,60 and derive threshold matches."""
    fill_ts = fill['fill_ts_utc']
    legs = fill['legs']
    out = {
        'ticket': fill['ticket'], 'n_legs': fill['n_legs'],
        'fill_ts_utc': fill['fill_ts_utc_str'], 'fill_date_et': fill['fill_date_et'],
        'slate_date_row': fill['slate_date_row'], 'p_fill': fill['p_fill'],
        'price_band': price_band(fill['p_fill']),
        'legs_count': len(legs),
        'source_events': fill['events'], 'tags': fill['tags'],
    }
    # embedded receipt price diagnostic
    e_asks = [l.get('embedded_ask') for l in legs]
    e_mids = [l.get('embedded_mid') for l in legs]
    if all(x is not None for x in e_asks) and len(e_asks) == len(legs):
        pa_e = float(np.prod([float(x) for x in e_asks]))
        out['embedded_prod_ask'] = pa_e
        out['h_embedded_ask'] = 1.0 - pa_e / fill['p_fill']
    if all(x is not None for x in e_mids) and len(e_mids) == len(legs):
        pm_e = float(np.prod([float(x) for x in e_mids]))
        out['embedded_prod_mid'] = pm_e
        out['h_embedded_mid'] = 1.0 - pm_e / fill['p_fill']
    # lag 0 (primary and all age thresholds), plus placebo lags
    snaps = {}
    for lag in [0.0] + LAG_PLACEBO:
        leg_snaps = []
        fails = []
        for leg in legs:
            sn, reason = best_leg_snapshot(leg, fill_ts, qgroups, lag_min=lag, max_age_min=None)
            if sn is None:
                fails.append({'ticker': leg['ticker'], 'side': leg['side'], 'reason': reason})
            else:
                leg_snaps.append(sn)
        if not fails and len(leg_snaps) == len(legs):
            asks = [s['ask'] for s in leg_snaps]
            mids = [s['mid'] for s in leg_snaps]
            ages = [s['age_min'] for s in leg_snaps]
            snaps[lag] = {
                'ok': True,
                'prod_ask': float(np.prod(asks)),
                'prod_mid': float(np.prod(mids)),
                'max_age_min': float(max(ages)),
                'min_age_min': float(min(ages)),
                'h_ask': 1.0 - float(np.prod(asks)) / fill['p_fill'],
                'h_mid': 1.0 - float(np.prod(mids)) / fill['p_fill'],
                'sports': sorted(set(str(s['sport']) for s in leg_snaps)),
                'game_keys': sorted(set(str(s['game_key']) for s in leg_snaps)),
                'event_tickers': sorted(set(str(s['event_ticker']) for s in leg_snaps)),
                'game_slate_dates_et': sorted(set(
                    pd.Timestamp(s['game_start_utc']).tz_convert('America/New_York').strftime('%Y-%m-%d')
                    for s in leg_snaps if s.get('game_start_utc'))),
                'leg_snaps': leg_snaps,
            }
        else:
            snaps[lag] = {
                'ok': False,
                'fail_count': len(fails),
                'fails': fails[:20],
                'max_age_min': float(max(s['age_min'] for s in leg_snaps)) if leg_snaps else None,
            }
    out['lag_snaps'] = snaps
    # threshold matches from lag 0
    s0 = snaps.get(0.0, {})
    out['matched_by_age'] = {}
    if s0.get('ok'):
        max_age = s0['max_age_min']
        for thr in AGE_SENS:
            ok = max_age <= thr
            out['matched_by_age'][str(int(thr))] = bool(ok)
        out['max_snapshot_age_min'] = max_age
        out['prod_ask_0'] = s0['prod_ask']
        out['prod_mid_0'] = s0['prod_mid']
        out['h_ask_0'] = s0['h_ask']
        out['h_mid_0'] = s0['h_mid']
        out['sports'] = s0['sports']
        out['sport_mix'] = s0['sports'][0] if len(s0['sports']) == 1 else 'mixed'
        out['same_game'] = bool(len(s0['game_keys']) == 1)
        out['n_unique_games'] = len(s0['game_keys'])
        out['game_slate_dates_et'] = s0['game_slate_dates_et']
    else:
        out['max_snapshot_age_min'] = None
        for thr in AGE_SENS:
            out['matched_by_age'][str(int(thr))] = False
        out['match_fail_reasons'] = Counter(x['reason'] for x in s0.get('fails', [])).most_common()
    # placebo lags
    for lag in LAG_PLACEBO:
        sl = snaps.get(lag, {})
        out['lag%dm' % int(lag)] = {
            'ok': bool(sl.get('ok')),
            'h_ask': sl.get('h_ask') if sl.get('ok') else None,
            'h_mid': sl.get('h_mid') if sl.get('ok') else None,
            'max_age_min': sl.get('max_age_min'),
            'prod_ask': sl.get('prod_ask'),
        }
    return out


def summarize_bucket_cells(fills_eval, threshold, use_mid=False):
    """Build per-K bucket haircut cells using fills matched at threshold."""
    cells = {}
    for b in K_BUCKETS:
        sub = []
        for f in fills_eval:
            if k_bucket(f['n_legs']) != b:
                continue
            if not f['matched_by_age'].get(str(int(threshold)), False):
                continue
            if use_mid:
                hv = f.get('h_mid_0')
            else:
                hv = f.get('h_ask_0')
            if hv is None or not np.isfinite(hv):
                continue
            sub.append((f, float(hv)))
        n = len(sub)
        if n == 0:
            cells[b] = {
                'K_bucket': b, 'n': 0, 'n_days': 0, 'date_min': None, 'date_max': None,
                'h_mean': None, 'h_median': None,
                'ci_date': [None, None], 'ci_ticket': [None, None],
                'p_value_h_gt_0': None,
                'too_short_n_days_lt_14': True,
                'status': 'TOO SHORT (n=0)',
            }
            continue
        vals = np.array([x[1] for x in sub], float)
        dates = [x[0]['fill_date_et'] for x in sub]
        tix = [x[0]['ticket'] for x in sub]
        n_days = len(set(dates))
        point_d, lo_d, hi_d, _ = cluster_boot_mean(vals, dates, seed=SEED + 11)
        point_t, lo_t, hi_t, _ = cluster_boot_mean(vals, tix, seed=SEED + 12)
        pval = None
        if n >= 2 and vals.std(ddof=1) > 0:
            try:
                from scipy import stats as sps
                tstat = vals.mean() / (vals.std(ddof=1) / math.sqrt(n))
                pval = float(sps.t.sf(tstat, df=n - 1))  # one-sided H0: mean h <= 0
            except Exception:
                tstat = vals.mean() / (vals.std(ddof=1) / math.sqrt(n))
                pval = float(0.5 * math.erfc(tstat / math.sqrt(2.0)))
        elif n >= 2 and vals.std(ddof=1) == 0:
            pval = 0.0 if vals.mean() > 0 else 1.0
        cells[b] = {
            'K_bucket': b,
            'n': int(n),
            'n_days': int(n_days),
            'date_min': min(dates), 'date_max': max(dates),
            'h_mean': float(vals.mean()),
            'h_median': float(np.median(vals)),
            'h_min': float(vals.min()), 'h_max': float(vals.max()),
            'ci_date': [lo_d, hi_d],
            'ci_ticket': [lo_t, hi_t],
            'p_value_h_gt_0': pval,
            'too_short_n_days_lt_14': bool(n_days < 14),
            'status': 'TOO SHORT' if n_days < 14 else 'OK',
            'tickets': [x[0]['ticket'] for x in sub],
        }
    return cells


def fit_isotonic_shrink(cells):
    """Weighted isotonic over non-empty K buckets + a-priori pseudo-count shrinkage."""
    nonempty = [(b, cells[b]['h_mean'], cells[b]['n']) for b in K_BUCKETS if cells[b]['n'] > 0]
    if not nonempty:
        return {b: None for b in K_BUCKETS}, {}
    iso_raw = pava_increasing([x[1] for x in nonempty], [x[2] for x in nonempty])
    iso_map = {b: float(v) for (b, _, _), v in zip(nonempty, iso_raw)}
    # fill empty buckets by carrying the last iso value (non-decreasing step) or linear midpoint
    filled = {}
    last = None
    for b in K_BUCKETS:
        if b in iso_map:
            last = iso_map[b]
            filled[b] = last
        else:
            # find next nonempty iso to interpolate cautiously; use last if exists else first
            filled[b] = last if last is not None else iso_map[nonempty[0][0]]
    # if leading empty before first nonempty, set to first nonempty iso
    first_val = iso_map[nonempty[0][0]]
    for b in K_BUCKETS:
        if b not in iso_map and cells[b]['n'] == 0:
            # check if before first nonempty
            idx_b = K_BUCKETS.index(b); idx_f = K_BUCKETS.index(nonempty[0][0])
            if idx_b < idx_f:
                filled[b] = first_val
    shrunk = {}
    for b in K_BUCKETS:
        raw = cells[b]['h_mean']
        n = cells[b]['n']
        iso_v = filled[b]
        if raw is None:
            shrunk[b] = iso_v
        else:
            shrunk[b] = (n * raw + K0_SHRINK * iso_v) / (n + K0_SHRINK)
    return shrunk, {'iso_nonempty': iso_map, 'iso_filled': filled, 'k0_shrink': K0_SHRINK}


def lodo_stability(cells, fills_eval, threshold):
    """Leave-one-fill-date-out max abs change of cell mean (only meaningful n_days>=2)."""
    out = {}
    for b in K_BUCKETS:
        rows_b = []
        for f in fills_eval:
            if k_bucket(f['n_legs']) != b: continue
            if not f['matched_by_age'].get(str(int(threshold)), False): continue
            hv = f.get('h_ask_0')
            if hv is None: continue
            rows_b.append((f['fill_date_et'], float(hv)))
        if len(rows_b) < 2:
            out[b] = {'available': False, 'max_abs_change': None, 'n_dates': len(set(x[0] for x in rows_b))}
            continue
        dates = sorted(set(x[0] for x in rows_b))
        base = np.mean([x[1] for x in rows_b])
        deltas = []
        for d in dates:
            rem = [x[1] for x in rows_b if x[0] != d]
            if len(rem) == 0: continue
            deltas.append(abs(float(np.mean(rem)) - base))
        out[b] = {'available': True, 'max_abs_change': float(max(deltas)) if deltas else None,
                  'n_dates': len(dates)}
    return out


def make_combos(legs_df, n_legs, max_combos=3000, seed=836):
    rng = np.random.default_rng(seed)
    out = []
    for (fold, slate), g in legs_df.groupby(['fold', 'slate_date']):
        g = g.reset_index(drop=True)
        if len(g) < n_legs:
            continue
        idxs = list(range(len(g)))
        possible = math.comb(len(g), n_legs) if len(g) >= n_legs else 0
        if possible <= 200:
            combos_iter = itertools.combinations(idxs, n_legs)
        else:
            combos_iter = []
            seen = set()
            attempts = 0
            while len(combos_iter) < min(max_combos, 200) and attempts < min(max_combos, 200) * 20:
                attempts += 1
                pick = tuple(sorted(rng.choice(idxs, size=n_legs, replace=False).tolist()))
                if pick in seen:
                    continue
                seen.add(pick); combos_iter.append(pick)
        for comb in combos_iter:
            rows = g.iloc[list(comb)]
            gids = rows['gid'].astype(str).tolist()
            players = rows['entity'].astype(str).tolist()
            if len(set(gids)) != n_legs:
                continue
            if len(set(players)) != n_legs:
                continue
            asks = rows['ask'].astype(float).values
            mps = rows['market_p'].astype(float).values
            ys = rows['y'].astype(float).values
            out.append({
                'fold': fold, 'slate_date': str(slate), 'n_legs': n_legs,
                'gid_anchor': gids[0],
                'prod_ask': float(np.prod(asks)), 'prod_market_p': float(np.prod(mps)),
                'hit': int(np.all(ys == 1.0)),
            })
            if len(out) >= max_combos:
                return pd.DataFrame(out)
    return pd.DataFrame(out)


def cluster_resample_stats(df, cluster_col, B=B_BOOT, seed=SEED):
    """Return (mean_a, mean_hit, boot_mean_a, boot_mean_hit) using cluster resampling."""
    a = (df['hit'].values - df['prod_ask'].values - df['fee'].values).astype(float)
    h = df['hit'].values.astype(float)
    tmp = pd.DataFrame({'a': a, 'h': h, 'c': df[cluster_col].values})
    agg = tmp.groupby('c').agg(sa=('a', 'sum'), sh=('h', 'sum'), n=('a', 'size')).reset_index()
    sa = agg['sa'].values; sh = agg['sh'].values; cnt = agg['n'].values.astype(float)
    G = len(agg)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    bsa = sa[idx].sum(axis=1); bsh = sh[idx].sum(axis=1); bcnt = cnt[idx].sum(axis=1)
    return float(a.mean()), float(h.mean()), bsa / bcnt, bsh / bcnt


def block_resample_stats(df, date_col='slate_date', block=5, B=B_BOOT, seed=SEED):
    """5-day circular block bootstrap on daily sums, chronological date order."""
    a = (df['hit'].values - df['prod_ask'].values - df['fee'].values).astype(float)
    h = df['hit'].values.astype(float)
    tmp = pd.DataFrame({'a': a, 'h': h, 'd': df[date_col].astype(str).values})
    agg = tmp.groupby('d').agg(sa=('a', 'sum'), sh=('h', 'sum'), n=('a', 'size')).sort_index()
    sa = agg['sa'].values; sh = agg['sh'].values; cnt = agg['n'].values.astype(float)
    D = len(agg)
    nblocks = int(math.ceil(D / float(block)))
    # precompute circular block sums for each start
    bsa_blocks = np.zeros((D, 3))
    for s in range(D):
        ix = [(s + j) % D for j in range(block)]
        bsa_blocks[s, 0] = sa[ix].sum()
        bsa_blocks[s, 1] = sh[ix].sum()
        bsa_blocks[s, 2] = cnt[ix].sum()
    rng = np.random.default_rng(seed)
    starts = rng.integers(0, D, size=(B, nblocks))
    vals = bsa_blocks[starts]  # (B, nblocks, 3)
    tot = vals.sum(axis=1)
    bma = tot[:, 0] / np.maximum(tot[:, 2], 1e-12)
    bmh = tot[:, 1] / np.maximum(tot[:, 2], 1e-12)
    return float(a.mean()), float(h.mean()), bma, bmh


def frontier_for_k(df, K, seed):
    """Compute ROI grid + clustered CIs + h* for one combo set."""
    df = df.copy()
    df['fee'] = df['prod_ask'].apply(taker_fee)
    # ensure ET slate dates are from panel slate_date (already ET from FBQ-825)
    df['slate_date'] = df['slate_date'].astype(str)
    # three resampling schemes
    ma_s, mh_s, bma_s, bmh_s = cluster_resample_stats(df, 'slate_date', seed=seed)
    ma_g, mh_g, bma_g, bmh_g = cluster_resample_stats(df, 'gid_anchor', seed=seed + 1)
    ma_b, mh_b, bma_b, bmh_b = block_resample_stats(df, 'slate_date', block=5, seed=seed + 2)
    point_roi = ma_s - mh_s * H_GRID
    def boot_roi(bma, bmh):
        return bma[:, None] - bmh[:, None] * H_GRID[None, :]
    roi_b_s = boot_roi(bma_s, bmh_s)
    roi_b_g = boot_roi(bma_g, bmh_g)
    roi_b_b = boot_roi(bma_b, bmh_b)
    lo_s = np.quantile(roi_b_s, 0.025, axis=0)
    hi_s = np.quantile(roi_b_s, 0.975, axis=0)
    lo_g = np.quantile(roi_b_g, 0.025, axis=0)
    hi_g = np.quantile(roi_b_g, 0.975, axis=0)
    lo_b = np.quantile(roi_b_b, 0.025, axis=0)
    hi_b = np.quantile(roi_b_b, 0.975, axis=0)

    def crossing(x, y):
        # find first grid index where y goes from >0 to <=0; linear interp
        if y[0] <= 0:
            return 0.0
        for i in range(1, len(x)):
            if y[i] <= 0 and y[i - 1] > 0:
                return float(x[i - 1] + (0.0 - y[i - 1]) * (x[i] - x[i - 1]) / (y[i] - y[i - 1]))
        return None

    h_star_point = crossing(H_GRID, point_roi) if ma_s > 0 else None
    h_star_point_formula = (ma_s / mh_s) if mh_s > 0 else None
    h_star_lo_s = crossing(H_GRID, lo_s) if lo_s[0] > 0 else None
    h_star_lo_g = crossing(H_GRID, lo_g) if lo_g[0] > 0 else None
    h_star_lo_b = crossing(H_GRID, lo_b) if lo_b[0] > 0 else None
    # one-sided bootstrap p for ROI(h)>0 for each grid h
    p_grid = ((roi_b_s <= 0).sum(axis=0) + 1.0) / (B_BOOT + 1.0)
    grid_rows = []
    for i, hv in enumerate(H_GRID):
        grid_rows.append({
            'h': float(hv),
            'roi_point': float(point_roi[i]),
            'ci95_slate': [float(lo_s[i]), float(hi_s[i])],
            'ci95_anchor_game': [float(lo_g[i]), float(hi_g[i])],
            'ci95_block5': [float(lo_b[i]), float(hi_b[i])],
            'p_one_sided_roi_gt_0': float(p_grid[i]),
        })
    return {
        'K': int(K),
        'n': int(len(df)),
        'n_dates': int(df['slate_date'].nunique()),
        'n_anchor_games': int(df['gid_anchor'].nunique()),
        'date_min': str(df['slate_date'].min()),
        'date_max': str(df['slate_date'].max()),
        'hit_rate': float(df['hit'].mean()),
        'avg_prod_ask': float(df['prod_ask'].mean()),
        'avg_prod_market_p': float(df['prod_market_p'].mean()),
        'mean_fee': float(df['fee'].mean()),
        'roi_no_haircut': float(ma_s),
        'h_star_point': h_star_point,
        'h_star_point_formula': h_star_point_formula,
        'h_star_point_beyond_grid': bool(h_star_point is None and h_star_point_formula is not None and h_star_point_formula > H_GRID[-1]),
        'h_star_ci95_lower_slate': h_star_lo_s,
        'h_star_ci95_lower_anchor_game': h_star_lo_g,
        'h_star_ci95_lower_block5': h_star_lo_b,
        'ci95_lower_at_h0_slate': float(lo_s[0]),
        'ci95_lower_at_h0_anchor_game': float(lo_g[0]),
        'ci95_lower_at_h0_block5': float(lo_b[0]),
        'ci95_lower_positive_at_h0_any_cluster': bool(lo_s[0] > 0 or lo_g[0] > 0 or lo_b[0] > 0),
        'ci95_lower_note': 'None means the 95% CI lower bound is already <=0 at h=0 and decreases with h; no h>=0 satisfies lower bound >0.',
        'grid': grid_rows,
        'p_grid_raw': [(float(hv), float(pv)) for hv, pv in zip(H_GRID, p_grid)],
    }


def main():
    t_start = time.time()
    print('SLQ-086 study start', flush=True)
    # ---------------- fills extraction ----------------
    fills, raw_rows, drop, _ = extract_fills()
    print('fills extracted:', len(fills), 'drops:', dict(drop), flush=True)
    small_fills = [f for f in fills if f['n_legs'] <= 8]
    print('small (2-8 leg) fills:', len(small_fills), [(f['ticket'][-9:], f['n_legs'], f['fill_date_et']) for f in small_fills], flush=True)
    # target quote tickers and ranges
    target_ranges = {}
    for f in fills:
        ts_epoch = f['fill_ts_utc'].timestamp()
        for l in f['legs']:
            t = l['ticker']
            if t in target_ranges:
                mn, mx = target_ranges[t]
                target_ranges[t] = (min(mn, ts_epoch), max(mx, ts_epoch))
            else:
                target_ranges[t] = (ts_epoch, ts_epoch)
    results_tickers = set()
    with open(RESULTS_JSONL) as fh:
        for line in fh:
            line = line.strip()
            if not line: continue
            try:
                r = json.loads(line)
                if r.get('ticker'): results_tickers.add(r['ticker'])
            except Exception:
                pass
    print('target leg tickers:', len(target_ranges), 'results tickers:', len(results_tickers), flush=True)
    qdf, coverage = scan_quote_log(target_ranges, results_tickers)
    print('quote log coverage:', {k: coverage[k] for k in ('n_files', 'n_rows', 'unique_tickers', 'n_et_dates', 'quote_results_matched_tickers', 'gate_pass')}, flush=True)
    print('kept target quote rows:', len(qdf), flush=True)
    # evaluate matching for all fills
    qgroups = {}
    if len(qdf):
        for (tck, side), subg in qdf.groupby(['ticker', 'side'], sort=False):
            qgroups[(tck, side)] = subg.sort_values('snap_dt')
    fills_eval = []
    for f in fills:
        ev = evaluate_fill_matching(f, qgroups)
        # add row-level info not copied
        ev['n_fill_rows'] = f['n_fill_rows']
        fills_eval.append(ev)
    # fill match summary by threshold
    match_summary = {}
    for thr in AGE_SENS:
        key = str(int(thr))
        all_ok = [f for f in fills_eval if f['matched_by_age'].get(key)]
        small_ok = [f for f in all_ok if f['n_legs'] <= 8]
        match_summary[key] = {
            'max_snapshot_age_min': thr,
            'n_all_fills_with_legs': int(len(fills_eval)),
            'n_matched_all_legs': int(len(all_ok)),
            'match_rate_all': round(len(all_ok) / len(fills_eval), 4) if fills_eval else None,
            'n_small_2_8_fills': int(len([f for f in fills_eval if f['n_legs'] <= 8])),
            'n_matched_small_2_8': int(len(small_ok)),
            'small_matched_tickets': [f['ticket'] for f in small_ok],
            'n_days_matched_all': int(len(set(f['fill_date_et'] for f in all_ok))),
            'date_min_matched': min((f['fill_date_et'] for f in all_ok), default=None),
            'date_max_matched': max((f['fill_date_et'] for f in all_ok), default=None),
        }
    # drop reasons for all fills not matched at primary 10min
    primary_drop = Counter()
    for f in fills_eval:
        if f['matched_by_age'].get('10'):
            continue
        if f.get('max_snapshot_age_min') is not None:
            if f['max_snapshot_age_min'] > 10:
                primary_drop['stale_snapshot_gt_10min'] += 1
            else:
                primary_drop['other'] += 1
        else:
            reasons = f.get('match_fail_reasons', [])
            if reasons:
                primary_drop[reasons[0][0]] += 1
            else:
                primary_drop['unknown'] += 1
    match_summary['primary_10min_drop_reasons'] = dict(primary_drop)
    # ---------------- haircut curves ----------------
    cells_10 = summarize_bucket_cells(fills_eval, 10.0, use_mid=False)
    cells_30 = summarize_bucket_cells(fills_eval, 30.0, use_mid=False)
    cells_60 = summarize_bucket_cells(fills_eval, 60.0, use_mid=False)
    cells_10_mid = summarize_bucket_cells(fills_eval, 10.0, use_mid=True)
    cells_30_mid = summarize_bucket_cells(fills_eval, 30.0, use_mid=True)
    cells_60_mid = summarize_bucket_cells(fills_eval, 60.0, use_mid=True)
    shrunk_10, iso_10 = fit_isotonic_shrink(cells_10)
    shrunk_30, iso_30 = fit_isotonic_shrink(cells_30)
    shrunk_60, iso_60 = fit_isotonic_shrink(cells_60)
    lodo_10 = lodo_stability(cells_10, fills_eval, 10.0)
    lodo_30 = lodo_stability(cells_30, fills_eval, 30.0)
    lodo_60 = lodo_stability(cells_60, fills_eval, 60.0)
    # attach shrunk to cells for reporting
    for cells, sh in [(cells_10, shrunk_10), (cells_30, shrunk_30), (cells_60, shrunk_60)]:
        for b in K_BUCKETS:
            cells[b]['h_shrunk'] = sh.get(b)
    # ---------------- stale timestamp placebo ----------------
    placebo = {}
    for b in K_BUCKETS:
        rows0 = [f for f in fills_eval if k_bucket(f['n_legs']) == b and f.get('h_ask_0') is not None
                 and f['matched_by_age'].get('60')]
        if not rows0:
            placebo[b] = {'n': 0, 'available': False}
            continue
        h0 = np.array([f['h_ask_0'] for f in rows0], float)
        h30 = np.array([f['lag30m']['h_ask'] for f in rows0 if f['lag30m']['ok']], float)
        h60 = np.array([f['lag60m']['h_ask'] for f in rows0 if f['lag60m']['ok']], float)
        dates = [f['fill_date_et'] for f in rows0]
        if len(h0) >= 2:
            _, lo, hi, _ = cluster_boot_mean(h0, dates, seed=SEED + 30)
            half = (hi - lo) / 2.0 if lo is not None else None
        else:
            half = None
        d30 = float(np.mean(h30) - np.mean(h0)) if len(h30) == len(h0) and len(h0) else None
        d60 = float(np.mean(h60) - np.mean(h0)) if len(h60) == len(h0) and len(h0) else None
        flag = None
        if half is not None and d30 is not None and abs(d30) > half:
            flag = 'TIMING_CONTAMINATION_FLAGGED_lag30'
        elif half is not None and d60 is not None and abs(d60) > half:
            flag = 'TIMING_CONTAMINATION_FLAGGED_lag60'
        elif half is None and ((d30 is not None and abs(d30) > 0.05) or (d60 is not None and abs(d60) > 0.05)):
            flag = 'n1_large_move_gt_5pp'
        elif half is None:
            flag = 'CI_unavailable_n1'
        placebo[b] = {
            'n': int(len(rows0)), 'available': True,
            'h_lag0_mean': float(np.mean(h0)),
            'h_lag30_mean': float(np.mean(h30)) if len(h30) == len(h0) else None,
            'h_lag60_mean': float(np.mean(h60)) if len(h60) == len(h0) else None,
            'delta_lag30': d30, 'delta_lag60': d60,
            'ci95_half_width_lag0_n': half,
            'flag': flag,
        }
    # ---------------- break-even frontier for FBQ-836 RT2/3/4 ----------------
    panel = pd.read_parquet(PANEL)
    panel['fold'] = panel['nfl_season'].map({2024: 'F1', 2025: 'F2'})
    panel['real_vig'] = (panel['market_p'] - panel['ask']).abs() > 1e-9
    panel['spread'] = panel['ask'] - panel['market_p']
    base = panel[panel['real_vig'] & (panel['spread'] <= 0.06) & panel['ask'].between(0.01, 0.99) & panel['y'].isin([0, 1])]
    base = base[~base['slate_date'].astype(str).isin(SLATE_EXCLUDE)]
    primary = base[base['fold'].isin(['F1', 'F2'])].copy()
    primary['entity'] = primary['player']
    rt = primary[(primary['alt_dir'] == 'high') & (
        (primary.get('FAM_HIGH_ALT', 0) == 1) | (primary.get('FAM_EXT_ALT', 0) == 1) |
        (primary.get('FAM_LONGSHOT', 0) == 1) | (primary.get('FAM_MOD_ALT', 0) == 1))].copy()
    frontier = {}
    combo_dfs = {}
    for n in [2, 3, 4]:
        cdf = make_combos(rt, n, max_combos=3000, seed=836 + n)
        combo_dfs[n] = cdf
        fr = frontier_for_k(cdf, n, seed=SEED + 100 * n)
        frontier['rt_only_%dleg' % n] = fr
        print('frontier RT%d n=%d h*point=%s h*lo_slate=%s' % (n, len(cdf), fr['h_star_point'], fr['h_star_ci95_lower_slate']), flush=True)
    # stored FBQ-836 reference
    fbq836_ref = {}
    try:
        d836 = json.load(open(FBQ836_JSON))
        for k, v in d836.get('combo_results', {}).items():
            if k.startswith('rt_only_'):
                fbq836_ref[k] = {
                    'n': v.get('n'), 'roi_no_haircut': v.get('roi_no_haircut'),
                    'haircut_assumed': v.get('haircut'),
                    'roi_haircut': v.get('roi_haircut'),
                    'hit_rate': v.get('hit_rate'), 'avg_prod_ask': v.get('avg_prod_ask'),
                    'implied_break_even_h_point': (v.get('roi_no_haircut') / v.get('hit_rate')) if v.get('hit_rate') else None,
                }
    except Exception as e:
        fbq836_ref = {'error': str(e)}
    # cross-check FBQ-706 exact 2-leg curve
    fbq706_ref = {}
    try:
        d706 = json.load(open(FBQ706_JSON))
        ra = d706.get('rfq_audit', {})
        allp = ra.get('by_subset', {}).get('all_pregame', {})
        h2m = allp.get('h2_median')
        fbq706_ref = {
            'direct_2leg_pregame_rows': ra.get('direct_2leg_pregame_rows'),
            'all_pregame_n': allp.get('n'),
            'all_pregame_h2_median_price_over_prod_asks': h2m,
            'all_pregame_h2_ci95': allp.get('h2_ci95'),
            'h_equiv_from_h2_median': (1.0 - 1.0 / h2m) if h2m else None,
            'note': 'FBQ-706 h2 = fill_price / prod(leg asks); SLQ-086 h = 1 - prod_ask/p_fill = 1 - 1/h2',
        }
    except Exception as e:
        fbq706_ref = {'error': str(e)}
    fbq778_ref = {}
    try:
        d778 = json.load(open(FBQ778_JSON))
        ts = d778.get('tickets_summary', {})
        fbq778_ref = {
            'haircut_posted_over_prodinvask_median': ts.get('haircut_posted_over_prodinvask_median'),
            'max_abs_dev_from_1': ts.get('haircut_posted_over_prodinvask_max_abs_dev_from_1'),
            'note': 'posted_mult equals leg-ask product exactly (no haircut embedded).',
        }
    except Exception as e:
        fbq778_ref = {'error': str(e)}
    # ---------------- replacement haircut table ----------------
    replacement = []
    for b in K_BUCKETS:
        c10 = cells_10[b]; c30 = cells_30[b]; c60 = cells_60[b]
        # prefer primary 10min measured if exists; else 30min; else 60min; flag source
        chosen_cell = None
        if c10['n'] > 0:
            src = 'primary_10min'; chosen_cell = c10
        elif c30['n'] > 0:
            src = 'sensitivity_30min'; chosen_cell = c30
        elif c60['n'] > 0:
            src = 'sensitivity_60min'; chosen_cell = c60
        else:
            src = 'no_measured_fill'; chosen_cell = None
        if chosen_cell is not None:
            chosen_h = chosen_cell['h_shrunk']
            chosen_raw = chosen_cell['h_mean']
            chosen_ci = chosen_cell['ci_date']
            chosen_n = chosen_cell['n']; chosen_days = chosen_cell['n_days']
            dmin = chosen_cell['date_min']; dmax = chosen_cell['date_max']
            raw_status = chosen_cell['status']
        else:
            chosen_h = None; chosen_raw = None; chosen_ci = [None, None]
            chosen_n = 0; chosen_days = 0; dmin = None; dmax = None
            raw_status = 'TOO SHORT (n=0)'
        repl_status = 'TOO SHORT' if (chosen_days < 14) else 'USABLE'
        replacement.append({
            'K_bucket': b,
            'h_replacement': chosen_h,
            'h_raw': chosen_raw,
            'ci95_date': chosen_ci,
            'n': int(chosen_n),
            'n_days': int(chosen_days),
            'date_min': dmin, 'date_max': dmax,
            'source': src,
            'status': repl_status,
            'recommended_for_use': bool(repl_status == 'USABLE'),
            'raw_source_status': raw_status,
            'note': 'TOO SHORT cells cannot support EDGE; h_replacement is model-imputed isotonic-shrunk and h_raw is raw measured; not certified for use.' if chosen_days < 14 else 'n_days>=14',
        })
    # ---------------- multiplicity over full tested grid ----------------
    p_items = []
    for b in K_BUCKETS:
        p_items.append(('haircut_cell_' + b + '_h_gt_0', cells_10[b].get('p_value_h_gt_0')))
    for n, fr in [(2, frontier['rt_only_2leg']), (3, frontier['rt_only_3leg']), (4, frontier['rt_only_4leg'])]:
        for hv, pv in fr['p_grid_raw']:
            p_items.append(('frontier_rt%d_roi_gt_0_h%.2f' % (n, hv), pv))
    qmap, n_bh, n_holm = bh_holm(p_items)
    for b in K_BUCKETS:
        k = 'haircut_cell_' + b + '_h_gt_0'
        if k in qmap:
            cells_10[b]['q_bh'], cells_10[b]['q_holm'] = qmap[k]
    for ncon in [2, 3, 4]:
        key = 'rt_only_%dleg' % ncon
        for row in frontier[key]['grid']:
            k = 'frontier_rt%d_roi_gt_0_h%.2f' % (ncon, row['h'])
            if k in qmap:
                row['q_bh'], row['q_holm'] = qmap[k]
    # check any EDGE-passing cell
    edge_pass_cells = []
    for b in K_BUCKETS:
        c = cells_10[b]
        if c['n'] > 0 and c['n_days'] >= 14 and c.get('ci_date')[0] is not None:
            if c['ci_date'][0] > 0 and c['ci_ticket'][0] > 0 and c.get('q_holm', 1) < 0.05:
                edge_pass_cells.append(b)
    for ncon in [2, 3, 4]:
        key = 'rt_only_%dleg' % ncon
        fr = frontier[key]
        if fr['n_dates'] >= 14 and fr['h_star_ci95_lower_slate'] is not None and fr['h_star_ci95_lower_slate'] > 0:
            # need CI lower >0 at h=0 and holm q<0.05 at h=0
            g0 = fr['grid'][0]
            if g0['ci95_slate'][0] > 0 and g0['ci95_anchor_game'][0] > 0 and g0.get('q_holm', 1) < 0.05:
                edge_pass_cells.append(key)
    # ---------------- verdict ----------------
    small_matched_10 = [f for f in fills_eval if f['n_legs'] <= 8 and f['matched_by_age'].get('10')]
    small_matched_30 = [f for f in fills_eval if f['n_legs'] <= 8 and f['matched_by_age'].get('30')]
    small_matched_60 = [f for f in fills_eval if f['n_legs'] <= 8 and f['matched_by_age'].get('60')]
    if len(small_matched_10) == 0:
        verdict_label = 'TOO SHORT'
        confidence = 'high'
        verdict_reasons = [
            'No 2-8 leg fill matches the primary <=10-minute quote snapshot gate (n=0 across all K=2..8).',
            'Of 24 total 2-8 leg fills, only 4 fall inside the quote_time_log era (Dec 3 K=2, Dec 9 K=7, Dec 25 K=5 and K=8); the 3 that match have nearest pre-fill snapshots 14.3-18.7 minutes stale (30-min sensitivity only), and the Dec 25 K=8 fill has 4 PROT leg tickers missing from quote_time_log. Pre-Dec-3 fills have zero quote history.',
            '2-8 leg cells have n_days<=3 (<14) at every sensitivity gate -> TOO SHORT; no EDGE claim possible.',
            'No EDGE or DEPLOYABLE_FIX claim; break-even frontier shows FBQ-836 RT2/RT3/RT4 need h above the point break-even to be negative; no cell passes dual-cluster CI>0 + Holm q<0.05 + n_days>=14.',
        ]
    else:
        verdict_label = 'INCONCLUSIVE'
        confidence = 'low'
        verdict_reasons = ['2-8 leg cells remain n_days<14 under primary gate.']
    result = {
        'study': 'SLQ-086',
        'title': 'Empirical 2-8 leg Kalshi RFQ haircut curve from real fills and break-even haircut frontier for FBQ-836 RT2/RT3/RT4 cross-game combos',
        'generated_utc': datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ'),
        'seed': SEED,
        'B_boot': B_BOOT,
        'verdict': {
            'label': verdict_label,
            'EDGE': False,
            'DEPLOYABLE_FIX': False,
            'confidence': confidence,
            'edge_pass_cells': edge_pass_cells,
            'reasons': verdict_reasons,
        },
        'counterargument_first': {
            'a_selection_bias': 'Blaine accepts only good quotes; measured fill haircut is a LOWER BOUND on the quote haircut. Small 2-8 leg sample is selected receipts (mostly forced attempts), so h is not a random RFQ quote.',
            'b_stale_timestamps': 'quote_time_log snapshots are ~20-30 min apart; the 3 quote-matched 2-8 leg fills have pre-fill snapshot ages 14.3-18.7 min, so the primary <=10 min gate drops all of them; the Dec 25 K=8 fill has 4 PROT leg tickers missing from quote_time_log. Stale prices can bias h (see stale_timestamp_placebo).',
            'c_small_n': 'n per 2-8 leg K bucket is 0 under the primary gate and 1 per K under 30-minute sensitivity (K=2,5,7) / 60-minute (K=2,5,7,8), across <=3 fill dates. The curve is indistinguishable from a constant and is flagged TOO SHORT.',
        },
        'data_sources': {
            'fills': 'data/real_kalshi_combos.jsonl (read-only; mixed schemas parsed/merged by ticket)',
            'quotes': 'research/model_continuous/quote_time_log/log/*.parquet (read-only; 544 parquet files)',
            'results': 'research/forward_tracker/results.jsonl (read-only; 31,540 rows)',
            'panel': 'research/freebuff_runs/fbq825_work/panel.parquet (real-vig F1/F2 NFL RB panel used by FBQ-836)',
            'parent_refs': ['fbq836_...json', 'fbq706_...json', 'fbq778_...json'],
            'sqlite_opened': False,
            'fs_parlay_legs_used_for_roi': False,
        },
        'guardrails': {
            'read_only_inputs': True,
            'translated_main_fair_used': 0,
            'synthetic_ask_roi_banned': True,
            'real_vig_only_for_frontier': True,
            'et_slate_date_used': True,
            'raw_utc_date_slice_used': False,
            'nov2829_excluded': True,
            'nov2829_excluded_fills': int(drop.get('nov2829_excluded', 0)),
            'out_dnp_void_scalar_excluded_fills': int(drop.get('out_dnp_void_scalar_leg', 0)),
            'maker_roi_claimed': False,
            'maker_fill_simulator_invoked': False,
            'maker_fill_simulator_reason': 'No maker-priced ROI or EDGE claim is made; all fills are realized taker prints and all frontier pricing is taker fee + haircut.',
            'taker_fee_formula': 'ceil(0.07*p*(1-p)*100)/100',
            'cos093a_rfq_exit_fee': 'not applicable (hold-to-settlement measurement; no exits modeled)',
            'h29_1_0854x_cut': 'not double-applied: fill prices are realized RFQ executions; frontier uses explicit h grid.',
            'walk_forward_note': 'Haircut curve is an accounting identity from realized fills (no predictive model fit). Isotonic/shrinkage smoothing is descriptive; leave-one-date-out stability is reported. No OOS strategy ROI claim is made.',
            'raw_prediction_dumps_written': False,
            'disk_hygiene': 'No intermediate raw prediction CSV/parquet dumps created; only compact JSON/MD/script written.',
        },
        'fills_extraction': {
            'n_fill_tickets': int(len(fills)),
            'n_small_2_8_fill_tickets': int(len(small_fills)),
            'drop_counts': dict(drop),
            'date_min_fill_et': min((f['fill_date_et'] for f in fills), default=None),
            'date_max_fill_et': max((f['fill_date_et'] for f in fills), default=None),
            'n_days_fills': int(len(set(f['fill_date_et'] for f in fills))),
        },
        'quote_log_coverage': coverage,
        'match_summary': match_summary,
        'small_leg_fills_detail': [
            {
                'ticket': f['ticket'], 'n_legs': f['n_legs'],
                'fill_ts_utc': f['fill_ts_utc'], 'fill_date_et': f['fill_date_et'],
                'slate_date_row': f.get('slate_date_row'),
                'p_fill': round(f['p_fill'], 6), 'price_band': f.get('price_band'),
                'matched_by_age': f.get('matched_by_age'),
                'max_snapshot_age_min': f.get('max_snapshot_age_min'),
                'prod_ask_0': f.get('prod_ask_0'), 'prod_mid_0': f.get('prod_mid_0'),
                'h_ask_0': f.get('h_ask_0'), 'h_mid_0': f.get('h_mid_0'),
                'h_embedded_ask': f.get('h_embedded_ask'),
                'h_embedded_mid': f.get('h_embedded_mid'),
                'lag30m': f.get('lag30m'), 'lag60m': f.get('lag60m'),
                'sport_mix': f.get('sport_mix'),
                'same_game': f.get('same_game'),
                'match_fail_reasons': f.get('match_fail_reasons'),
                'tags': f.get('tags'),
            } for f in fills_eval if f['n_legs'] <= 8
        ],
        'haircut_curve': {
            'primary_10min_ask': cells_10,
            'primary_10min_mid': cells_10_mid,
            'sensitivity_30min_ask': cells_30,
            'sensitivity_30min_mid': cells_30_mid,
            'sensitivity_60min_ask': cells_60,
            'sensitivity_60min_mid': cells_60_mid,
            'fit_10min': iso_10,
            'fit_30min': iso_30,
            'fit_60min': iso_60,
            'lodo_10min': lodo_10,
            'lodo_30min': lodo_30,
            'lodo_60min': lodo_60,
        },
        'stale_timestamp_placebo': placebo,
        'breakeven_frontier': {
            'panel_coverage': {
                'panel_rows': int(len(panel)),
                'panel_f1f2_valid_rows': int(len(primary)),
                'rt_candidate_rows': int(len(rt)),
                'rt_slates': int(rt['slate_date'].nunique()),
                'rt_games': int(rt['gid'].nunique()),
                'nov2829_excluded': True,
            },
            'cells': frontier,
            'fbq836_stored_reference': fbq836_ref,
            'fbq706_2leg_reference': fbq706_ref,
            'fbq778_posted_mult_reference': fbq778_ref,
        },
        'replacement_haircut_table': replacement,
        'multiplicity': {
            'n_tests_full_grid': len(p_items),
            'n_bh_q_le_0_05': int(n_bh),
            'n_holm_q_le_0_05': int(n_holm),
            'note': 'BH and Holm across all 11 K-bucket h>0 tests plus 3 frontier K x 31 h-grid ROI>0 tests; n=1/0 haircut cells have no p-value.',
        },
        'artifacts': {
            'script': os.path.basename(__file__),
            'json': os.path.basename(OUT_JSON),
            'md': os.path.basename(OUT_MD),
        },
        'runtime_sec': round(time.time() - t_start, 1),
    }
    # ---------------- write JSON ----------------
    # convert numpy types via default
    def _json_default(o):
        if isinstance(o, (np.integer,)): return int(o)
        if isinstance(o, (np.floating,)): return float(o)
        if isinstance(o, (np.bool_,)): return bool(o)
        if isinstance(o, (pd.Timestamp,)): return str(o)
        return str(o)
    with open(OUT_JSON, 'w') as fh:
        json.dump(result, fh, indent=1, default=_json_default)
    print('wrote', OUT_JSON, 'size_kb', round(os.path.getsize(OUT_JSON) / 1024, 1), flush=True)

    # ---------------- write MD ----------------
    def fmt(x, nd=4):
        if x is None: return 'n/a'
        if isinstance(x, float):
            return ('%.' + str(nd) + 'f') % x
        return str(x)

    def ci_str(ci):
        if not ci or ci[0] is None or ci[1] is None: return 'n/a'
        return '[%s, %s]' % (fmt(ci[0]), fmt(ci[1]))

    L = []
    A = L.append
    A('# SLQ-086 — Empirical 2-8 leg Kalshi RFQ haircut curve and break-even frontier')
    A('')
    A('**Verdict: %s** (EDGE=False, DEPLOYABLE_FIX=False; confidence=%s).' % (verdict_label, confidence))
    A('')
    A('> Lead with the strongest counterargument: the 2-8 leg curve is **TOO SHORT**.')
    A('> (a) Fill rows are Blaine-selected tickets (mostly forced attempts), so any measured haircut is a **lower bound** on the quote haircut. (b) `quote_time_log` snapshots are ~20-30 min apart; the 3 quote-matched 2-8 leg fills have pre-fill snapshots 14.3-18.7 min stale, so the primary <=10 min gate matches **0** 2-8 leg fills; the Dec 25 K=8 fill has 4 PROT tickers missing from quote_time_log. (c) n per K bucket is 0 (primary) or 1 (30-min sensitivity, K=2,5,7) across 3 fill dates; the curve is indistinguishable from a constant and every 2-8 cell is TOO SHORT (n_days < 14).')
    A('')
    A('## 1. Data coverage and guardrails')
    A('- Fills parsed from `data/real_kalshi_combos.jsonl` (read-only): %d unique fill tickets with price+timestamp+legs; %d with 2-8 legs; fill ET date range %s to %s, n_days=%d.' % (
        result['fills_extraction']['n_fill_tickets'], result['fills_extraction']['n_small_2_8_fill_tickets'],
        fmt(result['fills_extraction']['date_min_fill_et']), fmt(result['fills_extraction']['date_max_fill_et']),
        result['fills_extraction']['n_days_fills']))
    A('- Fill extraction drops: `%s`.' % json.dumps(drop))
    A('- Quote-time-log coverage: %d files, %d rows, %d unique tickers, %d ET dates (from `game_start_utc` -> America/New_York); quote∩results.jsonl settled tickers=%d. F3 gate (>=15 ET dates, >=23k legs): **%s**.' % (
        coverage['n_files'], coverage['n_rows'], coverage['unique_tickers'], coverage['n_et_dates'],
        coverage['quote_results_matched_tickers'], 'PASS' if coverage['gate_pass'] else 'FAIL'))
    A('- Guardrails: `translated_main_fair_used=0`; no synthetic ask/zero-vig rows; real-vig only for frontier; ET slate_date via `game_start_utc`; Nov 28-29 excluded; no SQLite opened; no maker ROI/EDGE claim (maker_fill_simulator not invoked because no maker claim); exact taker fee `ceil(0.07*p*(1-p)*100)/100`; no raw prediction dumps written.')
    A('')
    A('## 2. Match rate and drop reasons')
    A('| max snapshot age | all fills matched (of 450) | 2-8 fills matched (of 24) | n_days matched | date_min | date_max |')
    A('|---|---|---|---|---|---|')
    for thr in AGE_SENS:
        m = match_summary[str(int(thr))]
        A('| <=%g min | %d (%.1f%%) | %d (%d) | %d | %s | %s |' % (
            thr, m['n_matched_all_legs'], 100 * m['match_rate_all'], m['n_matched_small_2_8'],
            m['n_small_2_8_fills'], m['n_days_matched_all'], fmt(m['date_min_matched']), fmt(m['date_max_matched'])))
    A('')
    A('Primary (<=10 min) drop reasons: `%s`.' % json.dumps(match_summary['primary_10min_drop_reasons']))
    A('')
    A('### All 2-8 leg fills (quote-covered, embedded and pre-log)')
    A('| ticket | K | fill_ts_utc | fill ET date | p_fill | band | max age min | matched 10/30/60 | h_ask(0) | h_mid(0) | h_emb_ask | lag30 h | lag60 h | sport | same_game | note |')
    A('|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')
    for f in result['small_leg_fills_detail']:
        mb = f.get('matched_by_age') or {}
        matched = '%s/%s/%s' % ('Y' if mb.get('10') else 'N', 'Y' if mb.get('30') else 'N', 'Y' if mb.get('60') else 'N')
        note = ''
        if not mb.get('10') and f.get('max_snapshot_age_min') is None:
            rsn = f.get('match_fail_reasons') or []
            rtxt = '; '.join('%s x%s' % (r[0], r[1]) for r in rsn) if rsn else ''
            if f['fill_date_et'] < '2026-12-03':
                note = 'no quote history (pre-2026-12-03)'
            else:
                note = 'missing quote tickers: ' + rtxt
        elif not mb.get('10'):
            note = 'stale snapshot'
        A('| %s | %d | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |' % (
            f['ticket'][-9:], f['n_legs'], f['fill_ts_utc'], f['fill_date_et'], fmt(f['p_fill'], 4),
            fmt(f.get('price_band')), fmt(f.get('max_snapshot_age_min'), 2), matched,
            fmt(f.get('h_ask_0')), fmt(f.get('h_mid_0')), fmt(f.get('h_embedded_ask')),
            fmt((f.get('lag30m') or {}).get('h_ask')), fmt((f.get('lag60m') or {}).get('h_ask')),
            fmt(f.get('sport_mix')), fmt(f.get('same_game')), note))
    A('')
    A('## 3. Haircut curve h(K) = 1 - prod(ask_i)/p_fill (primary <=10 min gate)')
    A('| K bucket | n | n_days | date_min | date_max | h_ask mean | h_ask median | CI95 date-cluster | CI95 ticket-cluster | h_shrunk (k0=10) | status |')
    A('|---|---|---|---|---|---|---|---|---|---|---|')
    for b in K_BUCKETS:
        c = cells_10[b]
        A('| %s | %d | %d | %s | %s | %s | %s | %s | %s | %s | %s |' % (
            b, c['n'], c['n_days'], fmt(c['date_min']), fmt(c['date_max']),
            fmt(c['h_mean']), fmt(c['h_median']), ci_str(c['ci_date']), ci_str(c['ci_ticket']),
            fmt(c.get('h_shrunk')), c['status']))
    A('')
    A('Isotonic monotone fit (10 min) + a-priori pseudo-count shrinkage k0=%g; empty buckets carry the nearest non-empty isotonic level. See JSON for 30/60 min sensitivity and mid-price tables.' % K0_SHRINK)
    A('')
    A('### Sensitivity 30 min and 60 min (raw cells with n>0)')
    A('| K | 30min n | 30min n_days | 30min h mean | 30min CI date | 30min h_mid | 60min n | 60min n_days | 60min h mean | 60min CI date | 60min h_mid |')
    A('|---|---|---|---|---|---|---|---|---|---|---|')
    for b in K_BUCKETS:
        c30 = cells_30[b]; c60 = cells_60[b]; c30m = cells_30_mid[b]; c60m = cells_60_mid[b]
        if c30['n'] == 0 and c60['n'] == 0:
            continue
        A('| %s | %d | %d | %s | %s | %s | %d | %d | %s | %s | %s |' % (
            b, c30['n'], c30['n_days'], fmt(c30['h_mean']), ci_str(c30['ci_date']), fmt(c30m['h_mean']),
            c60['n'], c60['n_days'], fmt(c60['h_mean']), ci_str(c60['ci_date']), fmt(c60m['h_mean'])))
    A('')
    A('## 4. Stale-timestamp placebo (lag 30/60 min)')
    A('| K bucket | n | h lag0 | h lag30 | h lag60 | delta30 | delta60 | CI half-width (lag0) | flag |')
    A('|---|---|---|---|---|---|---|---|---|')
    for b in K_BUCKETS:
        p = placebo[b]
        if not p.get('available'):
            A('| %s | 0 | n/a | n/a | n/a | n/a | n/a | n/a | no matched fills |' % b)
            continue
        A('| %s | %d | %s | %s | %s | %s | %s | %s | %s |' % (
            b, p['n'], fmt(p.get('h_lag0_mean')), fmt(p.get('h_lag30_mean')), fmt(p.get('h_lag60_mean')),
            fmt(p.get('delta_lag30')), fmt(p.get('delta_lag60')), fmt(p.get('ci95_half_width_lag0_n')),
            fmt(p.get('flag'))))
    A('')
    A('## 5. Break-even haircut frontier — FBQ-836 RT2/RT3/RT4 regenerated from panel.parquet')
    A('Regenerated panel pools: panel rows %d; F1/F2 real-vig valid %d; RT candidate legs %d across %d slates / %d games. Stored FBQ-836 reference: `%s`.' % (
        result['breakeven_frontier']['panel_coverage']['panel_rows'],
        result['breakeven_frontier']['panel_coverage']['panel_f1f2_valid_rows'],
        result['breakeven_frontier']['panel_coverage']['rt_candidate_rows'],
        result['breakeven_frontier']['panel_coverage']['rt_slates'],
        result['breakeven_frontier']['panel_coverage']['rt_games'],
        json.dumps(fbq836_ref.get('rt_only_2leg'))))
    A('')
    A('| combo | n | n_days | date_min | date_max | hit_rate | avg prod ask | mean fee | ROI(h=0) | h* point ROI=0 | h* CI-lower=0 (slate) | h* CI-lower=0 (anchor game) | h* CI-lower=0 (5-day block) | stored FBQ-836 h* point |')
    A('|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')
    for key in ['rt_only_2leg', 'rt_only_3leg', 'rt_only_4leg']:
        fr = frontier[key]
        stored = fbq836_ref.get(key, {})
        A('| %s | %d | %d | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |' % (
            key, fr['n'], fr['n_dates'], fr['date_min'], fr['date_max'], fmt(fr['hit_rate']),
            fmt(fr['avg_prod_ask']), fmt(fr['mean_fee']), fmt(fr['roi_no_haircut']),
            (fmt(fr['h_star_point']) if fr['h_star_point'] is not None else ('>%.2f (%s)' % (H_GRID[-1], fmt(fr.get('h_star_point_formula'))))),
            (fmt(fr['h_star_ci95_lower_slate']) if fr['h_star_ci95_lower_slate'] is not None else ('none (lowerCI@h0=%s)' % fmt(fr.get('ci95_lower_at_h0_slate')))),
            (fmt(fr['h_star_ci95_lower_anchor_game']) if fr['h_star_ci95_lower_anchor_game'] is not None else ('none (%s)' % fmt(fr.get('ci95_lower_at_h0_anchor_game')))),
            (fmt(fr['h_star_ci95_lower_block5']) if fr['h_star_ci95_lower_block5'] is not None else ('none (%s)' % fmt(fr.get('ci95_lower_at_h0_block5')))),
            fmt(stored.get('implied_break_even_h_point'))))
    A('')
    A('- CI-lower break-even h*: **none** for RT2/RT3/RT4 under any clustering (slate-date, anchor-game, 5-day block): the 95% CI lower bound is already <0 at h=0 and falls as h rises, so no non-negative haircut gives a positive lower bound. Even at zero haircut, no RT combo has a positive clustered CI lower bound.')
    A('- Stored FBQ-836 point break-even h* (roi_no_haircut/hit_rate) = RT2 %s, RT3 %s, RT4 %s; regenerated panel gives RT2 %s, RT3 %s, RT4 %s (formula %s). Directionally identical: the required h* for RT2 is ~2-3%%, far above the measured 2-leg haircut (~-0.1%% to -2.5%% under stale snapshots); RT3/RT4 require much larger h (~15-33%%).' % (
        fmt((fbq836_ref.get('rt_only_2leg') or {}).get('implied_break_even_h_point')),
        fmt((fbq836_ref.get('rt_only_3leg') or {}).get('implied_break_even_h_point')),
        fmt((fbq836_ref.get('rt_only_4leg') or {}).get('implied_break_even_h_point')),
        fmt(frontier['rt_only_2leg'].get('h_star_point_formula')), fmt(frontier['rt_only_3leg'].get('h_star_point_formula')),
        fmt(frontier['rt_only_4leg'].get('h_star_point_formula')), fmt(frontier['rt_only_4leg'].get('h_star_point_formula'))))
    A('')
    A('ROI grid (mean $ PnL per $1 nominal ticket, FBQ-836 convention; h=0..0.30):')
    A('')
    A('| h | RT2 ROI [CI95 slate] | RT3 ROI [CI95 slate] | RT4 ROI [CI95 slate] |')
    A('|---|---|---|---|')
    for i in range(len(H_GRID)):
        if i % 2 == 0 or i in (5, 10, 25, 30):
            row = []
            for key in ['rt_only_2leg', 'rt_only_3leg', 'rt_only_4leg']:
                g = frontier[key]['grid'][i]
                row.append('%s %s' % (fmt(g['roi_point']), ci_str(g['ci95_slate'])))
            A('| %s | %s | %s | %s |' % (fmt(H_GRID[i], 2), row[0], row[1], row[2]))
    A('')
    A('Comparison to measured h(K) with CI:')
    A('- 2-8 leg measured h is absent under the primary <=10 min gate (TOO SHORT). Under 30/60 min sensitivity, K=2 has n=1 (h_ask=%s, ticket %s), K=5 n=1, K=7 n=1; K=8 remains unmatched (4 PROT tickers missing). All have n_days=1 and no CI.' % (
        fmt(next((x.get('h_ask_0') for x in result['small_leg_fills_detail'] if x['n_legs'] == 2 and (x.get('matched_by_age') or {}).get('30')), None)),
        ', '.join(x['ticket'][-9:] for x in result['small_leg_fills_detail'] if x['n_legs'] == 2 and (x.get('matched_by_age') or {}).get('30')) or 'n/a'))
    A('- FBQ-706 2-leg exact curve reference: n=%s pregame, direct 2-leg rows=%s, h2=price/prod_asks median=%s (CI %s) -> h_equiv=%s.' % (
        fmt(fbq706_ref.get('all_pregame_n')), fmt(fbq706_ref.get('direct_2leg_pregame_rows')),
        fmt(fbq706_ref.get('all_pregame_h2_median_price_over_prod_asks')),
        fmt(fbq706_ref.get('all_pregame_h2_ci95')), fmt(fbq706_ref.get('h_equiv_from_h2_median'))))
    A('- FBQ-778 reference: posted_mult / leg-ask product median=%s (max abs dev %s): posted_mult embeds no haircut.' % (
        fmt(fbq778_ref.get('haircut_posted_over_prodinvask_median')), fmt(fbq778_ref.get('max_abs_dev_from_1'))))
    A('')
    A('## 6. Replacement haircut table (for later studies)')
    A('| K bucket | h_replacement (shrunk) | h_raw | CI95 date-cluster | n | n_days | date_min | date_max | source | status | recommended_for_use |')
    A('|---|---|---|---|---|---|---|---|---|---|---|')
    for r in replacement:
        A('| %s | %s | %s | %s | %d | %d | %s | %s | %s | %s | %s |' % (
            r['K_bucket'], fmt(r['h_replacement']), fmt(r.get('h_raw')), ci_str(r['ci95_date']), r['n'], r['n_days'],
            fmt(r['date_min']), fmt(r['date_max']), r['source'], r['status'], fmt(r.get('recommended_for_use'))))
    A('')
    A('Cells with n_days < 14 are flagged **TOO SHORT** and can never be EDGE. Do not consume the 2-8 leg row as a measured haircut: n=0 under primary gate and n=1 under sensitivity; use as a lower-bound/selection-biased diagnostic only.')
    A('')
    A('## 7. Multiplicity, verdict and confidence')
    A('- Full tested grid: %d tests (11 K-bucket h>0 cells + 3 frontier K x 31 h-grid ROI>0). BH q<=0.05: %d; Holm q<=0.05: %d. n=0/n=1 haircut cells have no p-value.' % (
        result['multiplicity']['n_tests_full_grid'], result['multiplicity']['n_bh_q_le_0_05'],
        result['multiplicity']['n_holm_q_le_0_05']))
    A('- EDGE-pass cells: `%s`.' % json.dumps(edge_pass_cells))
    A('- Verdict: **%s**; confidence **%s**. EDGE=False, DEPLOYABLE_FIX=False.' % (verdict_label, confidence))
    for i, rsn in enumerate(verdict_reasons, 1):
        A('  %d. %s' % (i, rsn))
    A('')
    A('## 8. Artifacts and hygiene')
    A('- Script / JSON / MD: `%s`, `%s`, `%s`.' % (
        os.path.basename(__file__), os.path.basename(OUT_JSON), os.path.basename(OUT_MD)))
    A('- No existing git-tracked study report overwritten. No raw prediction dumps written or left behind. No bets, live APIs, SQLite writes, credential reads, recorder/live-process touches, or git commit/push.')
    A('- Runtime %.1fs.' % result['runtime_sec'])
    with open(OUT_MD, 'w') as fh:
        fh.write('\n'.join(L) + '\n')
    print('wrote', OUT_MD, 'size_kb', round(os.path.getsize(OUT_MD) / 1024, 1), flush=True)
    print('done runtime %.1fs' % (time.time() - t_start), flush=True)


if __name__ == '__main__':
    main()
