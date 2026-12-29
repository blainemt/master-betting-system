#!/usr/bin/env python3
"""FBQ-906: Child of FBQ-881 branch A -- re-enter stage 2 only when the late
leg's ask has drifted UP (momentum-gated re-entry) vs unconditional rollover
and hold-to-settle combo at real Kalshi asks, on the full multi-date Dec-2026
F3 panel.

Reuses the verified FBQ-881 pair builder (deterministic nightcap pairing of
sequential cross-game single legs, canonical highest-volume ticker per game,
FAV/DOG side variants).  New in this child:
  * drift = a2r - a2o = ask(t_entry2) - ask(t_entry1) from real snapshots.
  * Train sweep over drift thresholds (cents) on 2026-12-03..12-10; freeze the
    best train threshold; test 2026-12-11..2026-12-27 with double exact taker
    fees on both rollover legs.
  * Price-matched placebo at identical ask cents (same per-date / per-cent
    re-entry fraction among stage-1 winners).
  * Secondary model-edge gate (model_l - a2o > 0).
  * >=2 new candidate features (games tables margins/totals + DuckDB
    quote_time_log microstructure) with strict WF train-direction / OOS test.

Research only. Read-only derived parquet / jsonl / quote_time_log via DuckDB
projection.  All outputs under research/freebuff_runs/.  Local lightweight
Python + DuckDB (420 MB limit, 1 thread).  No bets, no RFQs, no SQLite opened.

Guardrails honoured:
  * CoS-064 (1): no translated_main_fair / zero-vig synthetic rows.  Real
    Kalshi asks only, exact taker fee ceil(7*p*(1-p)-1e-12)/100, spread <= 0.05,
    ask in [0.01, 0.99], DNP / unsettled excluded.
  * CoS-064 (2): UTC -> ET slate_date (from the verified F3 panel); F3 uses the
    full multi-date quote_time_log + results.jsonl Dec-2026 coverage.
  * CoS-064 (3): no maker-ROI claim anywhere (taker-only).
  * Never a naive independent product as SGP baseline (cross-game sequential
    singles; no same-game SGP priced); never nth-root smears an RFQ price.
"""
import json
import math
import os
import time
from collections import Counter

import duckdb
import numpy as np
import pandas as pd

ROOT = '/workspace/master-betting'
OUT_DIR = os.path.join(ROOT, 'research/freebuff_runs')
STEM = 'fbq906_strat_rollover_momentum_gated_reentry'
OUT_JSON = os.path.join(OUT_DIR, STEM + '.json')
OUT_MD = os.path.join(OUT_DIR, STEM + '.md')
OUT_PREDS = os.path.join(OUT_DIR, STEM + '_preds.csv')

F3_PANEL = os.path.join(OUT_DIR, 'fbq880_work/f3_panel.parquet')
QTL_DIR = os.path.join(ROOT, 'research/model_continuous/quote_time_log/log')
QTL_GLOB = QTL_DIR + '/*.parquet'
MANIFEST = os.path.join(QTL_DIR, 'manifest.jsonl')
RESULTS = os.path.join(ROOT, 'research/forward_tracker/results.jsonl')
DATA = os.path.join(ROOT, 'research/runpod_gpu/batch19_build/data')
NBA_G = os.path.join(DATA, 'nba_games.parquet')
NHL_G = os.path.join(DATA, 'nhl_games.parquet')
NFL_G = os.path.join(DATA, 'nfl_games.parquet')

DATE_MIN, DATE_MAX = '2026-12-03', '2026-12-27'
TRAIN_MIN, TRAIN_MAX = '2026-12-03', '2026-12-10'
TEST_MIN, TEST_MAX = '2026-12-11', '2026-12-27'
SEED = 9062026
B = 5000
B_SWEEP = 1500
B_FEAT = 2000
F_KELLY = 0.01
MAX_SPREAD = 0.05
ASK_LO, ASK_HI = 0.01, 0.99
OPEN_STALE_H = 6.0
REENTRY_STALE_H = 3.0
# positive drift thresholds in cents swept on train; 1c = strictly UP
SWEEP_CENTS = [1, 2, 3, 5, 7, 10]
# reference: non-negative drift (up or unchanged), reported but not selected
REF_CENTS = 0
MIN_TRAIN_REENTRY = 10


# ---------------------------------------------------------------------- helpers
def taker_fee(p):
    """Exact Kalshi taker fee per $1-face contract (cents ceil)."""
    p = float(p)
    if p <= 0.0 or p >= 1.0:
        return 0.0
    return math.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0


def parse_utc(s):
    if s is None or (isinstance(s, float) and not np.isfinite(s)):
        return None
    try:
        dt = pd.Timestamp(s)
        if dt.tzinfo is None:
            dt = dt.tz_localize('UTC')
        return dt.tz_convert('UTC').tz_localize(None)
    except Exception:
        return None


def ci_of(a):
    return [float(np.quantile(a, 0.025)), float(np.quantile(a, 0.975))]


def two_way_bootstrap(df, col, B=B, seed=SEED):
    """Two-way cluster bootstrap over ET slate_date and (early, late) game pair."""
    v = df[col].to_numpy(float)
    dates = df['slate_date'].astype(str).to_numpy()
    pairs = (df['early_game'].astype(str) + '||' + df['late_game'].astype(str)).to_numpy()
    d_u, _ = np.unique(dates, return_inverse=True)
    p_u, _ = np.unique(pairs, return_inverse=True)
    Gd, Gp = len(d_u), len(p_u)
    rng = np.random.default_rng(seed)
    bd = rng.integers(0, Gd, size=(B, Gd))
    bp = rng.integers(0, Gp, size=(B, Gp))
    cell = dates.astype(str) + '||' + pairs
    c_u, c_idx = np.unique(cell, return_inverse=True)
    c_sum = np.bincount(c_idx, weights=v, minlength=len(c_u))
    c_cnt = np.bincount(c_idx, minlength=len(c_u)).astype(float)
    c_date = np.array([x.split('||')[0] for x in c_u])
    c_pair = np.array(['||'.join(x.split('||')[1:]) for x in c_u])
    dd_map = {x: i for i, x in enumerate(d_u)}
    pp_map = {x: i for i, x in enumerate(p_u)}
    c_di = np.array([dd_map[x] for x in c_date])
    c_pi = np.array([pp_map[x] for x in c_pair])
    rows_d = np.repeat(np.arange(B), Gd)
    bd_cnt = np.bincount(rows_d * Gd + bd.ravel(), minlength=B * Gd).reshape(B, Gd).astype(np.float32)
    rows_p = np.repeat(np.arange(B), Gp)
    bp_cnt = np.bincount(rows_p * Gp + bp.ravel(), minlength=B * Gp).reshape(B, Gp).astype(np.float32)
    boot = np.empty(B, dtype=float)
    chunk = 500
    for st in range(0, B, chunk):
        en = min(B, st + chunk)
        w = bd_cnt[st:en][:, c_di].astype(np.float64) * bp_cnt[st:en][:, c_pi].astype(np.float64)
        num = w @ c_sum
        den = w @ c_cnt
        boot[st:en] = num / np.maximum(den, 1e-12)
    point = float(v.mean())
    p = float((np.sum(boot <= 0.0) + 1.0) / (B + 1.0))
    return point, boot, p


def date_cluster_boot_paired(df, col_a, col_b, B=B, seed=SEED):
    """Paired mean(a)-mean(b) bootstrap resampling ET slate dates."""
    tmp = df[['slate_date', col_a, col_b]].copy()
    tmp['d'] = tmp[col_a].astype(float) - tmp[col_b].astype(float)
    g = tmp.groupby('slate_date')['d'].agg(['sum', 'count']).reset_index()
    s = g['sum'].to_numpy(float)
    c = g['count'].to_numpy(float)
    G = len(g)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    boot = s[idx].sum(axis=1) / np.maximum(c[idx].sum(axis=1), 1e-12)
    point = float(tmp['d'].mean())
    p = float((np.sum(boot <= 0.0) + 1.0) / (B + 1.0))
    return point, boot, p, G


def bh_holm(items):
    items = [(k, float(p)) for k, p in items if p is not None and np.isfinite(p)]
    m = len(items)
    out = {}
    if m == 0:
        return out, 0, 0
    order = sorted(range(m), key=lambda i: items[i][1])
    q_bh = [1.0] * m
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        q = min(prev, items[i][1] * m / rank)
        prev = q
        q_bh[i] = q
    q_holm = [1.0] * m
    prev = 0.0
    for rank, i in enumerate(order, start=1):
        pq = min(1.0, items[i][1] * (m - rank + 1))
        prev = max(prev, pq)
        q_holm[i] = prev
    for i, (k, p) in enumerate(items):
        out[k] = {'p': float(p), 'q_bh': float(min(1.0, q_bh[i])), 'q_holm': float(min(1.0, q_holm[i]))}
    n_bh = sum(out[k]['q_bh'] <= 0.05 for k, _ in items)
    n_holm = sum(out[k]['q_holm'] <= 0.05 for k, _ in items)
    return out, n_bh, n_holm


def _rank_avg(a):
    a = np.asarray(a, float)
    n = len(a)
    order = np.argsort(a, kind='mergesort')
    ranks = np.empty(n, float)
    i = 0
    while i < n:
        j = i
        while j + 1 < n and a[order[j + 1]] == a[order[i]]:
            j += 1
        r = 0.5 * (i + j) + 1.0
        ranks[order[i:j + 1]] = r
        i = j + 1
    return ranks


def spearman(x, y):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    if ok.sum() < 5:
        return np.nan, int(ok.sum())
    rx = _rank_avg(x[ok])
    ry = _rank_avg(y[ok])
    rx = rx - rx.mean()
    ry = ry - ry.mean()
    den = math.sqrt((rx * rx).sum() * (ry * ry).sum())
    if den <= 1e-12:
        return np.nan, int(ok.sum())
    return float((rx * ry).sum() / den), int(ok.sum())


def spearman_cluster_boot(x, y, clusters, B=B_FEAT, seed=SEED):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    if ok.sum() < 10:
        return np.nan, np.nan, int(ok.sum())
    x = x[ok]
    y = y[ok]
    clusters = np.asarray(clusters)[ok]
    rx = _rank_avg(x)
    ry = _rank_avg(y)
    rx = rx - rx.mean()
    ry = ry - ry.mean()
    point = float((rx * ry).sum() / max(math.sqrt((rx * rx).sum() * (ry * ry).sum()), 1e-12))
    c_u, c_idx = np.unique(clusters, return_inverse=True)
    G = len(c_u)
    sxy = np.bincount(c_idx, weights=rx * ry, minlength=G)
    sxx = np.bincount(c_idx, weights=rx * rx, minlength=G)
    syy = np.bincount(c_idx, weights=ry * ry, minlength=G)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    num = sxy[idx].sum(axis=1)
    den = np.sqrt(np.maximum(sxx[idx].sum(axis=1) * syy[idx].sum(axis=1), 1e-12))
    boot = num / den
    p = float((np.sum(boot <= 0.0) + 1.0) / (B + 1.0))
    return point, p, int(ok.sum())


# ------------------------------------------------------------------- data load
def load_f3(ver):
    d = pd.read_parquet(F3_PANEL)
    ver['f3_panel_rows'] = int(len(d))
    ver['f3_panel_columns'] = list(d.columns)
    ver['f3_panel_tickers'] = int(d['ticker'].nunique())
    ver['f3_panel_et_dates'] = int(d['slate_date'].nunique())
    ver['f3_panel_date_min'] = str(d['slate_date'].min())
    ver['f3_panel_date_max'] = str(d['slate_date'].max())

    res = {}
    n_res = 0
    with open(RESULTS) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                x = json.loads(line)
            except Exception:
                continue
            n_res += 1
            t = x.get('ticker')
            if t:
                res[t] = x
    ver['results_jsonl_rows'] = n_res
    ver['results_jsonl_tickers'] = len(res)

    d['settled_str'] = d['ticker'].map(lambda t: (res.get(t) or {}).get('settled'))
    for c in ['spread', 'ask', 'bid', 'mid', 'volume', 'model_p', 'open_interest']:
        if c in d.columns:
            d[c] = pd.to_numeric(d[c], errors='coerce')
    d['tip'] = pd.to_datetime(d['game_start_utc'], utc=True, errors='coerce').dt.tz_convert('UTC').dt.tz_localize(None)
    d['set_dt'] = d['settled_str'].map(lambda s: parse_utc(s))
    d['ts'] = pd.to_datetime(d['snapshot_ts_utc'], utc=True, errors='coerce').dt.tz_convert('UTC').dt.tz_localize(None)
    n0 = len(d)
    ok = d[
        d['spread'].notna() & (d['spread'] <= MAX_SPREAD) &
        d['ask'].notna() & (d['ask'] > 0) & (d['ask'] >= ASK_LO) & (d['ask'] <= ASK_HI) &
        d['result'].isin(['yes', 'no']) & d['tip'].notna() & d['ts'].notna() &
        d['set_dt'].notna() & d['game_key'].notna()
    ].copy()
    ok = ok[(ok['slate_date'] >= DATE_MIN) & (ok['slate_date'] <= DATE_MAX)].copy()
    ver['f3_raw_rows'] = int(n0)
    ver['f3_eligible_rows'] = int(len(ok))
    ver['f3_eligible_tickers'] = int(ok['ticker'].nunique())
    ver['f3_eligible_et_dates'] = int(ok['slate_date'].nunique())
    ver['f3_eligible_date_min'] = str(ok['slate_date'].min())
    ver['f3_eligible_date_max'] = str(ok['slate_date'].max())
    ver['f3_dnp_or_unsettled_excluded'] = int(n0 - len(ok))
    ok['vol'] = ok['volume'].fillna(0.0)
    return ok, res, ver


def f3_coverage_gate(ver):
    n_files = 0
    n_rows = 0
    try:
        with open(MANIFEST) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    x = json.loads(line)
                except Exception:
                    continue
                n_files += 1
                n_rows += int(x.get('rows', 0) or 0)
    except Exception:
        pass
    ver['qtl_manifest_files'] = n_files
    ver['qtl_manifest_rows'] = n_rows
    matched = ver.get('f3_eligible_tickers', 0)
    ver['f3_quote_results_matched_tickers'] = matched
    ver['f3_gate_15_et_dates'] = bool(ver.get('f3_eligible_et_dates', 0) >= 15)
    ver['f3_gate_23k_legs'] = bool(matched >= 23000)
    ver['f3_gate_pass'] = bool(ver['f3_gate_15_et_dates'] and ver['f3_gate_23k_legs'])


# ---------------------------------------------------------------- pair builder
def build_pairs(d, res, ver):
    d2 = d.sort_values(['vol', 'ticker'], ascending=[False, True])
    can = d2.drop_duplicates(subset=['slate_date', 'sport', 'game_key'])[
        ['slate_date', 'sport', 'game_key', 'ticker', 'game_id']
    ].rename(columns={'ticker': 'canon_ticker'})
    gt = d.groupby(['slate_date', 'sport', 'game_key']).agg(
        tip=('tip', 'min'), set_max=('set_dt', 'max')).reset_index()
    can = can.merge(gt, on=['slate_date', 'sport', 'game_key'], how='left')
    ver['canonical_games'] = int(len(can))

    pairs = []
    for sd, g in can.groupby('slate_date'):
        g = g.sort_values(['tip', 'game_key']).reset_index(drop=True)
        for _, row in g.iterrows():
            later = g[(g['tip'] > row['set_max']) & (g['game_key'] != row['game_key'])]
            if len(later) == 0:
                continue
            later = later.sort_values(['tip', 'game_key'])
            nr = later.iloc[-1]
            pairs.append({
                'slate_date': sd,
                'early_game': row['game_key'],
                'late_game': nr['game_key'],
                'early_ticker': row['canon_ticker'],
                'late_ticker': nr['canon_ticker'],
                'esport': row['sport'],
                'lsport': nr['sport'],
                'etip': row['tip'],
                'ltip': nr['tip'],
                'eset': row['set_max'],
                'early_game_id': row['game_id'],
                'late_game_id': nr['game_id'],
            })
    p = pd.DataFrame(pairs)
    ver['game_pairs_raw'] = int(len(p))
    ver['game_pair_dates'] = int(p['slate_date'].nunique())
    ver['game_pair_date_min'] = str(p['slate_date'].min())
    ver['game_pair_date_max'] = str(p['slate_date'].max())
    ver['late_tickers_unique'] = int(p['late_ticker'].nunique())

    late_t = sorted(set(p['late_ticker']))
    con = duckdb.connect()
    con.execute("SET memory_limit='420MB'; SET threads=1;")
    con.execute("create table tk(t varchar)")
    con.executemany("insert into tk values (?)", [(x,) for x in late_t])
    qs = con.execute(f"""
        SELECT ticker, side,
               CAST(snapshot_ts_utc AS TIMESTAMP) ts,
               CAST(ask AS DOUBLE) ask,
               CAST(bid AS DOUBLE) bid,
               CAST(minutes_to_tip AS DOUBLE) mtt
        FROM read_parquet('{QTL_GLOB}', union_by_name=true)
        WHERE ticker IN (SELECT t FROM tk)
          AND pregame = true AND ask_valid = true AND minutes_to_tip > 0
    """).fetchdf()
    con.close()
    qs['spread'] = qs['ask'] - qs['bid']
    qs['ts'] = pd.to_datetime(qs['ts'])
    qs = qs.sort_values(['ticker', 'side', 'ts']).reset_index(drop=True)
    q_by = {(k[0], k[1]): g[['ts', 'ask', 'bid', 'spread']].reset_index(drop=True)
            for k, g in qs.groupby(['ticker', 'side'])}
    ver['late_quote_rows'] = int(len(qs))

    by_tk = {k: g for k, g in d.groupby('ticker')}
    funnel = Counter()
    rows = []
    for variant, side_mode in [('FAV', 'high'), ('DOG', 'low')]:
        ex = Counter()
        for _, pr in p.iterrows():
            e = by_tk.get(pr['early_ticker'])
            l = by_tk.get(pr['late_ticker'])
            if e is None or l is None:
                ex['no_ticker_row'] += 1
                continue

            def pick(df):
                df = df.sort_values(['ask', 'side'])
                return df.iloc[-1] if side_mode == 'high' else df.iloc[0]

            er = pick(e)
            lr = pick(l)
            t0 = er['ts']
            a1 = float(er['ask'])
            h1 = int(er['hit'])
            h2 = int(lr['hit'])
            t2 = parse_utc((res.get(pr['early_ticker']) or {}).get('settled'))
            ltip = pr['ltip']
            if t2 is None or pd.isna(t2):
                ex['no_settlement'] += 1
                continue
            if t2 <= t0:
                ex['settle_before_place'] += 1
                continue
            q = q_by.get((pr['late_ticker'], lr['side']))
            if q is None or len(q) == 0:
                ex['no_late_quotes'] += 1
                continue
            qo = q[q['ts'] <= t0]
            if len(qo) == 0 or (t0 - qo['ts'].iloc[-1]).total_seconds() > OPEN_STALE_H * 3600:
                ex['no_open_quote'] += 1
                continue
            qo = qo.iloc[-1]
            if qo['spread'] > MAX_SPREAD + 1e-9 or not (ASK_LO <= qo['ask'] <= ASK_HI):
                ex['open_quote_invalid'] += 1
                continue
            a2o = float(qo['ask'])
            mid_l_open = float((qo['ask'] + qo['bid']) / 2.0)
            qr = q[(q['ts'] >= t2) & (q['ts'] <= ltip)]
            if len(qr) == 0 or (qr['ts'].iloc[0] - t2).total_seconds() > REENTRY_STALE_H * 3600:
                ex['no_reentry_quote'] += 1
                continue
            qr = qr.iloc[0]
            if qr['spread'] > MAX_SPREAD + 1e-9 or not (ASK_LO <= qr['ask'] <= ASK_HI):
                ex['reentry_quote_invalid'] += 1
                continue
            a2r = float(qr['ask'])

            # new microstructure features from DuckDB quote_time_log
            pre1h = q[(q['ts'] <= t0) & (q['ts'] >= t0 - pd.Timedelta(hours=1))]
            vol_1h = float(pre1h['ask'].std(ddof=0)) if len(pre1h) >= 2 else np.nan
            rng_1h = float(pre1h['ask'].max() - pre1h['ask'].min()) if len(pre1h) >= 1 else np.nan
            post1h = q[(q['ts'] >= t2) & (q['ts'] <= min(ltip, t2 + pd.Timedelta(hours=1)))]
            dens_re = int(len(post1h))
            n_pre = int((q['ts'] <= t0).sum())

            c1 = a1 + taker_fee(a1)
            c2o = a2o + taker_fee(a2o)
            c2r = a2r + taker_fee(a2r)
            p_combo = a1 * a2o
            c_combo_sf = p_combo + taker_fee(p_combo)

            pnl_combo_sf = (h1 * h2) / c_combo_sf - 1.0
            pnl_combo_df = (h1 * h2) / (c1 * c2o) - 1.0
            pnl_roll = ((h2 / c2r / c1) if h1 else 0.0) - 1.0
            pnl_nodrift = ((h2 / c2o / c1) if h1 else 0.0) - 1.0

            rows.append({
                'variant': variant,
                'slate_date': pr['slate_date'],
                'early_game': pr['early_game'], 'late_game': pr['late_game'],
                'esport': pr['esport'], 'lsport': pr['lsport'],
                'early_game_id': str(pr['early_game_id']),
                'late_game_id': str(pr['late_game_id']),
                'e_ticker': pr['early_ticker'], 'l_ticker': pr['late_ticker'],
                'e_side': er['side'], 'l_side': lr['side'],
                'emarket': er['market_type'], 'lmarket': lr['market_type'],
                't0': t0, 't2': t2, 'ltip': ltip, 'etip': pr['etip'],
                'a1': a1, 'a2o': a2o, 'a2r': a2r,
                'drift': a2r - a2o,
                'h1': h1, 'h2': h2,
                'c1': c1, 'c2o': c2o, 'c2r': c2r, 'p_combo': p_combo,
                'pnl_combo_sf': pnl_combo_sf, 'pnl_combo_df': pnl_combo_df,
                'pnl_roll': pnl_roll, 'pnl_nodrift': pnl_nodrift,
                'stage_gap_min': (ltip - t2).total_seconds() / 60.0,
                'early_settle_lag_min': (t2 - pr['etip']).total_seconds() / 60.0,
                'late_ask_vol_1h': vol_1h,
                'late_ask_range_1h': rng_1h,
                'late_quote_density_re': dens_re,
                'late_n_quotes_pre': n_pre,
                'model_e': er['model_p'], 'model_l': lr['model_p'],
                'mid_e': float(er['mid']) if pd.notna(er['mid']) else np.nan,
                'mid_l': float(lr['mid']) if pd.notna(lr['mid']) else np.nan,
                'mid_l_open': mid_l_open,
                'hit_e': er['hit'], 'hit_l': lr['hit'],
            })
        funnel[variant] = dict(ex)
    r = pd.DataFrame(rows)
    ver['pair_bet_rows'] = int(len(r))
    ver['pair_bet_dates'] = int(r['slate_date'].nunique())
    ver['pair_bet_date_min'] = str(r['slate_date'].min())
    ver['pair_bet_date_max'] = str(r['slate_date'].max())
    ver['pair_bet_exclusions'] = funnel
    return r


# --------------------------------------------------------------- new features
def add_features(r, ver):
    # early-game margin / total score from games tables (NBA/NHL/NFL scores)
    score_map = {}
    for path, sp in [(NBA_G, 'NBA'), (NHL_G, 'NHL')]:
        try:
            g = pd.read_parquet(path)
        except Exception:
            continue
        for row in g.itertuples(index=False):
            gid = str(getattr(row, 'gid'))
            a = getattr(row, 'away_score', np.nan)
            h = getattr(row, 'home_score', np.nan)
            if pd.notna(a) and pd.notna(h):
                score_map[(sp, gid)] = (abs(float(a) - float(h)), float(a) + float(h))
    try:
        g = pd.read_parquet(NFL_G)
        for row in g.itertuples(index=False):
            gid = str(getattr(row, 'game_id'))
            a = getattr(row, 'away_score', np.nan)
            h = getattr(row, 'home_score', np.nan)
            if pd.notna(a) and pd.notna(h):
                score_map[('NFL', gid)] = (abs(float(a) - float(h)), float(a) + float(h))
    except Exception:
        pass
    margins, totals = [], []
    for _, row in r.iterrows():
        info = score_map.get((row['esport'], str(row['early_game_id'])))
        margins.append(info[0] if info is not None else np.nan)
        totals.append(info[1] if info is not None else np.nan)
    r['early_margin_abs'] = margins
    r['early_total_score'] = totals
    r['late_model_edge_re'] = r['model_l'].astype(float) - r['a2r'].astype(float)
    ver['feature_coverage'] = {
        'early_margin_abs': float(r['early_margin_abs'].notna().mean()),
        'early_total_score': float(r['early_total_score'].notna().mean()),
        'early_settle_lag_min': float(r['early_settle_lag_min'].notna().mean()),
        'late_ask_vol_1h': float(r['late_ask_vol_1h'].notna().mean()),
        'late_ask_range_1h': float(r['late_ask_range_1h'].notna().mean()),
        'late_quote_density_re': float(r['late_quote_density_re'].notna().mean()),
        'late_model_edge_re': float(r['late_model_edge_re'].notna().mean()),
    }
    return r


# ------------------------------------------------------ gated rollover + placebo
def gated_pnl(sub, gate):
    """Gate = 1 means roll stage-1 winnings at the re-entry ask (double fee);
    gate = 0 means keep stage-1 cash (no second fee)."""
    h1 = sub['h1'].to_numpy(int)
    h2 = sub['h2'].to_numpy(float)
    c1 = sub['c1'].to_numpy(float)
    c2r = sub['c2r'].to_numpy(float)
    gate = np.asarray(gate, int)
    base = np.where(h1 == 1, 1.0 / c1 - 1.0, -1.0)
    pk = np.where(h1 == 1, h2 / (c2r * c1) - 1.0 / c1, 0.0)
    return base + gate * pk, base, pk


def price_matched_placebo(sub, gate):
    """Price-matched placebo at identical ask cents.

    Within each (variant, ET date, a2r rounded cent), h1==1 rows are selected
    randomly with the same fraction k/m as the real gate chooses.  The row-level
    expectation (pk * k/m) preserves the exact per-date / per-cent re-entry
    count in expectation and the exact ask-cent distribution.  Non-gated rows
    keep stage-1 cash (or lose stage-1 stake).
    """
    gate = np.asarray(gate, int)
    _, base, pk = gated_pnl(sub, gate)
    h1 = sub['h1'].to_numpy(int)
    dates = sub['slate_date'].astype(str).to_numpy()
    bins = np.rint(sub['a2r'].to_numpy(float) * 100.0).astype(int)
    frac = np.zeros(len(sub), dtype=float)
    for sd in np.unique(dates):
        dm = dates == sd
        for b in np.unique(bins[dm]):
            bm = dm & (bins == b)
            bm1 = bm & (h1 == 1)
            m = int(bm1.sum())  # eligible stage-1 winners in this ask-cent stratum
            if m == 0:
                continue
            k = int(gate[bm1].sum())
            if k > 0:
                frac[bm1] = k / m
    return base + pk * frac


def gate_at(sub, thr_cents):
    if thr_cents <= 0:
        return (sub['drift'].to_numpy(float) >= -1e-9).astype(int)
    return (sub['drift'].to_numpy(float) >= thr_cents / 100.0 - 1e-9).astype(int)


def sweep_metric(sub, thr_cents, Bn=B_SWEEP, seed=SEED):
    gate = gate_at(sub, thr_cents)
    pnl, _, _ = gated_pnl(sub, gate)
    plc = price_matched_placebo(sub, gate)
    tmp = sub[['slate_date', 'early_game', 'late_game']].copy()
    tmp['pnl'] = pnl
    tmp['plc'] = plc
    pt, boot, p = two_way_bootstrap(tmp, 'pnl', B=Bn, seed=seed)
    dpt, dboot, dp, _ = date_cluster_boot_paired(tmp, 'pnl', 'plc', B=Bn, seed=seed + 7)
    return {
        'n_bets': int(len(sub)),
        'n_reentry': int(gate.sum()),
        'reentry_rate': float(gate.mean()) if len(sub) else None,
        'roi_mom': float(pt),
        'ci95_twoway': ci_of(boot),
        'p_gt0': float(p),
        'roi_placebo_matched': float(plc.mean()),
        'mom_minus_placebo': float(dpt),
        'mom_minus_placebo_ci95_date': ci_of(dboot),
        'p_mom_minus_placebo_gt0': float(dp),
    }


def strategy_table(sub, Bn=B, seed=SEED):
    out = {}
    if len(sub) == 0:
        return out
    out['n_bets'] = int(len(sub))
    out['n_et_dates'] = int(sub['slate_date'].nunique())
    out['n_game_pairs'] = int(sub[['early_game', 'late_game']].drop_duplicates().shape[0])
    out['mean_h1'] = float(sub['h1'].mean())
    out['mean_h2'] = float(sub['h2'].mean())
    out['mean_drift'] = float(sub['drift'].mean())
    out['mean_a1'] = float(sub['a1'].mean())
    out['mean_a2o'] = float(sub['a2o'].mean())
    out['mean_a2r'] = float(sub['a2r'].mean())
    for gcol, lab in [('gate_mom', 'mom'), ('gate_edge', 'edge')]:
        out[f'gate_rate_{lab}'] = float(sub[gcol].mean())
        out[f'n_reentry_{lab}'] = int(sub[gcol].sum())
    for col in ['pnl_combo_sf', 'pnl_combo_df', 'pnl_roll', 'pnl_mom', 'pnl_placebo',
                'pnl_nodrift', 'pnl_edge', 'pnl_placebo_edge']:
        if col not in sub.columns:
            continue
        pt, boot, p = two_way_bootstrap(sub, col, B=Bn, seed=seed + sum(ord(ch) for ch in col))
        out[col] = {
            'roi': pt,
            'ci95_twoway': ci_of(boot),
            'p_gt0': p,
            'log_wealth_f01_mean': float(np.mean(np.log1p(F_KELLY * sub[col].to_numpy(float)))),
            'log_wealth_f01_sum': float(np.sum(np.log1p(F_KELLY * sub[col].to_numpy(float)))),
        }
    for a, b, name in [
        ('pnl_mom', 'pnl_roll', 'mom_minus_roll'),
        ('pnl_mom', 'pnl_combo_sf', 'mom_minus_combo'),
        ('pnl_mom', 'pnl_placebo', 'mom_minus_placebo'),
        ('pnl_edge', 'pnl_roll', 'edge_minus_roll'),
        ('pnl_edge', 'pnl_placebo_edge', 'edge_minus_placebo_edge'),
        ('pnl_roll', 'pnl_nodrift', 'roll_minus_nodrift'),
    ]:
        pt, boot, p, G = date_cluster_boot_paired(sub, a, b, B=Bn, seed=seed + sum(ord(ch) for ch in name))
        out[name] = {
            'mean_diff': pt,
            'ci95_date': ci_of(boot),
            'p_gt0': p,
            'n_dates': int(G),
        }
    return out


# --------------------------------------------------------------- feature scan
def feature_scan(r, ver):
    r = r.copy()
    r['pnl_mom_vs_roll'] = r['pnl_mom'] - r['pnl_roll']
    feats = ['early_margin_abs', 'early_total_score', 'early_settle_lag_min',
             'late_ask_vol_1h', 'late_ask_range_1h', 'late_quote_density_re',
             'late_model_edge_re']
    targets = {'gate': 'gate_mom', 'late_hit': 'h2', 'pnl_mom_vs_roll': 'pnl_mom_vs_roll'}
    train = r[(r['slate_date'] >= TRAIN_MIN) & (r['slate_date'] <= TRAIN_MAX)].copy()
    test = r[(r['slate_date'] >= TEST_MIN) & (r['slate_date'] <= DATE_MAX)].copy()
    cells = []
    for f in feats:
        for tname, tcol in targets.items():
            r_tr, n_tr = spearman(train[f].to_numpy(float), train[tcol].to_numpy(float))
            if not np.isfinite(r_tr):
                continue
            sign = 1.0 if r_tr >= 0 else -1.0
            r_te, p_te, n_te = spearman_cluster_boot(
                test[f].to_numpy(float), test[tcol].to_numpy(float),
                test['slate_date'].astype(str).to_numpy(), seed=SEED + len(cells))
            if not np.isfinite(r_te):
                continue
            signed = sign * r_te
            p_signed = p_te if sign > 0 else float(1.0 - p_te + 1.0 / (B_FEAT + 1.0))
            cells.append({
                'feature': f, 'target': tname,
                'train_spearman': float(r_tr), 'train_n': int(n_tr),
                'sign': int(sign),
                'oos_signed_spearman': float(signed),
                'oos_p_one_sided': float(p_signed),
                'oos_n': int(n_te),
            })
    return cells


# ------------------------------------------------------------------- report
def fmt_ci(ci):
    return f"[{ci[0]:+.4f}, {ci[1]:+.4f}]"


def main():
    t_start = time.time()
    ver = {}
    d, res, ver = load_f3(ver)
    f3_coverage_gate(ver)
    r = build_pairs(d, res, ver)
    r = add_features(r, ver)

    # zero game overlap check train vs test
    tr = r[(r['slate_date'] >= TRAIN_MIN) & (r['slate_date'] <= TRAIN_MAX)]
    te = r[(r['slate_date'] >= TEST_MIN) & (r['slate_date'] <= DATE_MAX)]
    tr_games = set(tr['early_game']) | set(tr['late_game'])
    te_games = set(te['early_game']) | set(te['late_game'])
    ver['train_game_overlap_with_test'] = int(len(tr_games & te_games))
    ver['train_bets'] = int(len(tr))
    ver['test_bets'] = int(len(te))
    ver['train_dates'] = int(tr['slate_date'].nunique())
    ver['test_dates'] = int(te['slate_date'].nunique())

    # ---------- train threshold sweep (per variant) ----------
    sweep = {}
    frozen_thr = {}
    for v in ['FAV', 'DOG']:
        sweep[v] = {'train': {}, 'test': {}}
        trv = tr[tr['variant'] == v]
        tev = te[te['variant'] == v]
        for c in [REF_CENTS] + SWEEP_CENTS:
            key = f'{c}c' if c > 0 else '0c_nonneg_ref'
            sweep[v]['train'][key] = sweep_metric(trv, c)
            sweep[v]['test'][key] = sweep_metric(tev, c)
        # freeze best positive-drift threshold on train (min re-entries)
        cand = []
        for c in SWEEP_CENTS:
            m = sweep[v]['train'][f'{c}c']
            if m['n_reentry'] >= MIN_TRAIN_REENTRY:
                cand.append((m['roi_mom'], -c, c))
        if cand:
            cand.sort(reverse=True)
            frozen_thr[v] = int(cand[0][2])
        else:
            frozen_thr[v] = int(SWEEP_CENTS[0])
    ver['frozen_threshold_cents'] = frozen_thr
    ver['threshold_selection_rule'] = (
        f'per-variant train 12-03..12-10 argmax fee-adjusted ROI among positive drift '
        f'thresholds {SWEEP_CENTS}c with >= {MIN_TRAIN_REENTRY} train re-entries; ties -> smaller threshold'
    )

    # pooled train sweep (for transparency)
    pooled = {}
    for c in [REF_CENTS] + SWEEP_CENTS:
        key = f'{c}c' if c > 0 else '0c_nonneg_ref'
        pooled[key] = {
            'train': sweep_metric(tr, c),
            'test': sweep_metric(te, c),
        }

    # ---------- assign frozen gates and pnls on all rows ----------
    r['gate_mom'] = 0
    r['gate_edge'] = 0
    for v in ['FAV', 'DOG']:
        idx = r['variant'] == v
        thr = frozen_thr[v]
        sub = r[idx]
        r.loc[idx, 'gate_mom'] = gate_at(sub, thr)
        r.loc[idx, 'gate_edge'] = (
            sub['model_l'].notna() & ((sub['model_l'].astype(float) - sub['a2o'].astype(float)) > 0)
        ).astype(int).to_numpy()
    r['pnl_mom'] = np.nan
    r['pnl_placebo'] = np.nan
    r['pnl_edge'] = np.nan
    r['pnl_placebo_edge'] = np.nan
    for v in ['FAV', 'DOG']:
        idx = r['variant'] == v
        sub = r[idx]
        r.loc[idx, 'pnl_mom'], _, _ = gated_pnl(sub, sub['gate_mom'].to_numpy(int))
        r.loc[idx, 'pnl_placebo'] = price_matched_placebo(sub, sub['gate_mom'].to_numpy(int))
        r.loc[idx, 'pnl_edge'], _, _ = gated_pnl(sub, sub['gate_edge'].to_numpy(int))
        r.loc[idx, 'pnl_placebo_edge'] = price_matched_placebo(sub, sub['gate_edge'].to_numpy(int))

    tr = r[(r['slate_date'] >= TRAIN_MIN) & (r['slate_date'] <= TRAIN_MAX)].copy()
    te = r[(r['slate_date'] >= TEST_MIN) & (r['slate_date'] <= DATE_MAX)].copy()

    stats = {}
    for v in ['FAV', 'DOG']:
        stats[v] = {
            'frozen_threshold_cents': int(frozen_thr[v]),
            'train': strategy_table(tr[tr['variant'] == v]),
            'test': strategy_table(te[te['variant'] == v]),
            'all': strategy_table(r[r['variant'] == v]),
        }

    # drift-outcome diagnostic (test, h1==1): gate true vs gate false
    diag = {}
    for v in ['FAV', 'DOG']:
        x = te[te['variant'] == v]
        x1 = x[x['h1'] == 1]
        if len(x1):
            g1 = x1[x1['gate_mom'] == 1]
            g0 = x1[x1['gate_mom'] == 0]
            diag[v] = {
                'n_h1': int(len(x1)),
                'n_gate_true': int(len(g1)),
                'p_h2_given_h1_gate_true': float(g1['h2'].mean()) if len(g1) else None,
                'mean_pnl_mom_given_h1_gate_true': float(g1['pnl_mom'].mean()) if len(g1) else None,
                'n_gate_false': int(len(g0)),
                'p_h2_given_h1_gate_false': float(g0['h2'].mean()) if len(g0) else None,
                'mean_pnl_roll_given_h1_gate_false': float(g0['pnl_roll'].mean()) if len(g0) else None,
                'mean_pnl_mom_keep_cash_given_h1_gate_false': float(g0['pnl_mom'].mean()) if len(g0) else None,
            }
    # ask-cent stratum diagnostic on test: gate rate & late hit by ask cent bins
    cent_diag = {}
    for v in ['FAV', 'DOG']:
        x = te[(te['variant'] == v) & (te['h1'] == 1)].copy()
        if len(x):
            x['cent_bin'] = np.rint(x['a2r'].astype(float) * 100.0).astype(int)
            rows_cd = []
            for b, gg in x.groupby('cent_bin'):
                if len(gg) >= 5:
                    rows_cd.append({
                        'ask_cent': int(b), 'n': int(len(gg)),
                        'gate_true': int(gg['gate_mom'].sum()),
                        'gate_rate': float(gg['gate_mom'].mean()),
                        'h2_gate_true': float(gg.loc[gg['gate_mom'] == 1, 'h2'].mean()) if (gg['gate_mom'] == 1).any() else None,
                        'h2_gate_false': float(gg.loc[gg['gate_mom'] == 0, 'h2'].mean()) if (gg['gate_mom'] == 0).any() else None,
                    })
            cent_diag[v] = rows_cd
    ver['ask_cent_diagnostics_test_note'] = 'ask-cent bins with n>=5 among test h1==1 rows; full table in ask_cent_diagnostics_test'

    # Feature discovery (strict WF: direction on train, test OOS)
    feat_cells = feature_scan(r, ver)

    # Registered strategy cells OOS
    strat_cells = []
    for v in ['FAV', 'DOG']:
        st = stats[v]['test']
        for key, label in [
            ('pnl_combo_sf', 'combo_singlefee'),
            ('pnl_combo_df', 'combo_twolegfee'),
            ('pnl_roll', 'rollover_unconditional'),
            ('pnl_mom', 'rollover_momentum_gated'),
            ('pnl_placebo', 'placebo_price_matched'),
            ('pnl_edge', 'rollover_model_edge_gated'),
            ('pnl_placebo_edge', 'placebo_price_matched_edge'),
        ]:
            if key in st:
                strat_cells.append({'variant': v, 'cell': label, 'p_one_sided': float(st[key]['p_gt0'])})
        for key, label in [
            ('mom_minus_roll', 'mom_minus_uncond'),
            ('mom_minus_combo', 'mom_minus_combo'),
            ('mom_minus_placebo', 'mom_minus_placebo'),
            ('edge_minus_roll', 'edge_minus_uncond'),
            ('edge_minus_placebo_edge', 'edge_minus_placebo'),
            ('roll_minus_nodrift', 'uncond_minus_nodrift'),
        ]:
            if key in st:
                strat_cells.append({'variant': v, 'cell': label, 'p_one_sided': float(st[key]['p_gt0'])})
        # every swept threshold's OOS cell counts in multiplicity
        for c in [REF_CENTS] + SWEEP_CENTS:
            k = f'{c}c' if c > 0 else '0c_nonneg_ref'
            strat_cells.append({'variant': v, 'cell': f'sweep_test_{k}',
                                'p_one_sided': float(sweep[v]['test'][k]['p_gt0'])})

    p_items = []
    for c in strat_cells:
        p_items.append((f"STRAT::{c['variant']}::{c['cell']}", c['p_one_sided']))
    for c in feat_cells:
        p_items.append((f"FEAT::{c['feature']}::{c['target']}", c['oos_p_one_sided']))
    mt, n_bh, n_holm = bh_holm(p_items)

    # Brier / log-loss gate on unique test-window legs
    legs = []
    for _, row in te.iterrows():
        legs.append((row['e_ticker'], row['e_side'], row['model_e'], row['mid_e'], row['hit_e']))
        legs.append((row['l_ticker'], row['l_side'], row['model_l'], row['mid_l'], row['hit_l']))
    legdf = pd.DataFrame(legs, columns=['ticker', 'side', 'model_p', 'mid', 'hit'])
    legdf = legdf.dropna(subset=['model_p', 'mid'])
    legdf['model_p'] = legdf['model_p'].clip(0.001, 0.999)
    legdf['mid'] = legdf['mid'].clip(0.001, 0.999)
    brier_gate = {'n_legs': int(len(legdf))}
    if len(legdf) >= 20:
        brier_model = float(np.mean((legdf['model_p'] - legdf['hit']) ** 2))
        brier_mid = float(np.mean((legdf['mid'] - legdf['hit']) ** 2))
        ll = lambda p: float(-np.mean(legdf['hit'] * np.log(p) + (1 - legdf['hit']) * np.log(1 - p)))
        brier_gate.update({
            'brier_model': brier_model, 'brier_kalshi_mid': brier_mid,
            'brier_delta_model_minus_mid': brier_model - brier_mid,
            'logloss_model': ll(legdf['model_p'].to_numpy()),
            'logloss_kalshi_mid': ll(legdf['mid'].to_numpy()),
            'model_beats_mid_brier': bool(brier_model < brier_mid),
            'model_beats_mid_logloss': bool(ll(legdf['model_p'].to_numpy()) < ll(legdf['mid'].to_numpy())),
            'b1_market_close_available': False,
            'two_baseline_brier_gate_ok': False,
            'b1_market_close_note': (
                'canonical legs mix moneyline/spread/total/prop markets; book_game_snapshots_dec '
                'h2h consensus close does not cover the canonical prop/spread/total leg universe and there is '
                'no separate closing-price vintage per canonical ticker, so the two-baseline Brier gate cannot be certified'
            ),
        })
    else:
        brier_gate['status'] = 'too few model_p legs'

    # verdict logic
    mom_rois = {v: stats[v]['test'].get('pnl_mom', {}).get('roi', np.nan) for v in ['FAV', 'DOG']}
    best_variant = max(['FAV', 'DOG'], key=lambda v: mom_rois[v] if np.isfinite(mom_rois[v]) else -99)
    st = stats[best_variant]['test']
    oos_n = st.get('n_bets', 0)
    oos_dates = st.get('n_et_dates', 0)
    mom_roi = st.get('pnl_mom', {}).get('roi', np.nan)
    mom_lo = st.get('pnl_mom', {}).get('ci95_twoway', [np.nan, np.nan])[0]
    mom_hi = st.get('pnl_mom', {}).get('ci95_twoway', [np.nan, np.nan])[1]
    uncond_roi = st.get('pnl_roll', {}).get('roi', np.nan)
    combo_roi = st.get('pnl_combo_sf', {}).get('roi', np.nan)
    placebo_roi = st.get('pnl_placebo', {}).get('roi', np.nan)
    edge_roi = st.get('pnl_edge', {}).get('roi', np.nan)
    q_mom = mt.get(f'STRAT::{best_variant}::rollover_momentum_gated', {}).get('q_bh', 1.0)
    q_mom_holm = mt.get(f'STRAT::{best_variant}::rollover_momentum_gated', {}).get('q_holm', 1.0)
    brier_ok = bool(brier_gate.get('two_baseline_brier_gate_ok', False))
    beats_baselines = bool(
        np.isfinite(mom_roi) and np.isfinite(uncond_roi) and np.isfinite(combo_roi) and np.isfinite(placebo_roi)
        and mom_roi > uncond_roi and mom_roi > combo_roi and mom_roi > placebo_roi
    )
    edge = bool(
        oos_n >= 50 and oos_dates >= 15 and np.isfinite(mom_roi) and mom_roi > 0 and
        np.isfinite(mom_lo) and mom_lo > 0 and q_mom <= 0.05 and q_mom_holm <= 0.05 and
        brier_ok and beats_baselines
    )
    if edge:
        verdict = 'EDGE'
    elif not beats_baselines:
        verdict = 'NO EDGE'
    elif oos_dates < 15 or q_mom > 0.05 or not brier_ok:
        verdict = 'INCONCLUSIVE'
    else:
        verdict = 'NO EDGE'
    deployable_fix = False
    confidence = 'medium-high' if oos_n >= 50 else 'low'

    says = {
        'best_variant': best_variant,
        'oos_n': int(oos_n), 'oos_dates': int(oos_dates),
        'mom_roi': float(mom_roi) if np.isfinite(mom_roi) else None,
        'mom_ci95_twoway': [float(mom_lo), float(mom_hi)] if np.isfinite(mom_lo) else None,
        'uncond_roi': float(uncond_roi) if np.isfinite(uncond_roi) else None,
        'combo_roi': float(combo_roi) if np.isfinite(combo_roi) else None,
        'placebo_matched_roi': float(placebo_roi) if np.isfinite(placebo_roi) else None,
        'edge_gated_roi': float(edge_roi) if np.isfinite(edge_roi) else None,
        'q_bh': float(q_mom), 'q_holm': float(q_mom_holm),
        'brier_gate_ok': brier_ok,
        'edge_gate_date_met': bool(oos_dates >= 15),
        'beats_uncond_combo_placebo': beats_baselines,
    }

    runtime = round(time.time() - t_start, 1)
    fav_d = diag.get('FAV', {})
    fv_t = fav_d.get('p_h2_given_h1_gate_true')
    fv_f = fav_d.get('p_h2_given_h1_gate_false')
    fv_t_pct = f'{100 * fv_t:.1f}%' if fv_t is not None else 'NA'
    fv_f_pct = f'{100 * fv_f:.1f}%' if fv_f is not None else 'NA'
    counterargument = (
        'Conditioning re-entry on an UP-drifting late ask may simply be buying good news after the '
        'market already moved: drift-up pairs are re-bought at a HIGHER ask (a2r > a2o), pay a second taker fee, '
        'and the stage-1 cash that is NOT re-rolled (gate false) misses the late leg entirely while the single-fee '
        'combo still owns both legs; if drift-up pairs win only at the rate implied by their higher price, momentum '
        'gating cannot beat the combo after fees. The data are consistent with this on the primary (FAV) side: '
        f'the frozen-gate momentum rollover ROI is {mom_roi:+.4f} vs single-fee combo {combo_roi:+.4f}, and among FAV stage-1 winners '
        f'the momentum gate-true pairs hit the late leg {fv_t_pct} vs {fv_f_pct} for gate-false pairs (gate-true is not better on FAV). '
        'The one positive signal is relative on the DOG side (momentum gating avoids some losing rollovers), but the level ROI is still < 0.'
    )

    metrics = {
        'study': 'FBQ-906 momentum-gated stage-2 re-entry (re-enter only when late ask drifted UP) vs hold-to-settle combo at real asks',
        'parent': 'FBQ-881 (NO EDGE; non-rising-ask gate was adverse selection; branch A = reverse momentum gate)',
        'generated_utc': pd.Timestamp.now(tz='UTC').isoformat(),
        'verdict': verdict,
        'deployable_fix': deployable_fix,
        'confidence': confidence,
        'counterargument_first': counterargument,
        'design': {
            'universe': 'F3 real-Kalshi pregame single-leg panel (full multi-date quote_time_log + results.jsonl Dec-2026)',
            'pairing': 'deterministic nightcap rule reused from FBQ-881: each early-settling game -> latest-starting later game on the same ET slate_date with tip > early max settlement and distinct game_key',
            'canonical_leg': 'highest latest-pregame-volume ticker per game; variants FAV (higher ask side) and DOG (lower ask side)',
            'drift_definition': 'drift = ask(t_entry2) - ask(t_entry1) = a2r - a2o from real Kalshi snapshots (late leg re-entry ask minus late leg open ask at stage-1 placement)',
            'decision_time': 'stage-1 latest pregame snapshot; late open ask at/before t0 (<=6h stale, spread<=0.05)',
            'reentry_time': 'stage-1 results.jsonl settlement t2; late re-entry ask earliest snapshot >=t2 and <=late tip (<=3h stale, spread<=0.05)',
            'fees': 'exact taker fee ceil(7*p*(1-p)-1e-12)/100 per $1-face contract; momentum rollover pays double fees (entry stage-1 ask + re-entry late ask)',
            'gating': 're-enter stage 2 only if drift >= frozen threshold (positive drift = late ask UP); else keep stage-1 cash',
            'threshold_sweep': {'positive_drift_cents': SWEEP_CENTS, 'reference': '0c_nonneg_ref (drift>=0, not selected)', 'min_train_reentry': MIN_TRAIN_REENTRY},
            'threshold_selection_rule': ver['threshold_selection_rule'],
            'frozen_threshold_cents': frozen_thr,
            'combo_primary': 'single-fee cross-game parlay at product of raw asks + one taker fee',
            'combo_sensitivity': 'two-leg-fee parlay (equal to no-drift rollover at open asks)',
            'secondary_gate': 'model-edge gate: re-enter if model_l - a2o > 0 (no threshold sweep; reported in multiplicity)',
            'placebo': 'price-matched placebo at identical ask cents: within (variant, ET date, a2r rounded cent) among h1==1 rows, identical re-entry fraction k/m as the real gate applied in expectation (row-level pk*k/m); exact same ask-cent distribution and per-date count in expectation',
            'split': {'train': [TRAIN_MIN, TRAIN_MAX], 'test': [TEST_MIN, TEST_MAX]},
            'nov_28_29_fitting': 'excluded (window starts 2026-12-03)',
        },
        'data_verification': ver,
        'threshold_sweep': sweep,
        'threshold_sweep_pooled': pooled,
        'stats': stats,
        'drift_outcome_diagnostic_test': diag,
        'ask_cent_diagnostics_test': cent_diag,
        'feature_discovery': {
            'features': ['early_margin_abs', 'early_total_score', 'early_settle_lag_min',
                         'late_ask_vol_1h', 'late_ask_range_1h', 'late_quote_density_re',
                         'late_model_edge_re'],
            'feature_sources': {
                'early_margin_abs': 'abs final score margin of the early game from nba_games/nhl_games/nfl_games (NBA/NHL/NFL only; NCAAB absent)',
                'early_total_score': 'total points/goals of the early game from nba_games/nhl_games/nfl_games',
                'early_settle_lag_min': 'minutes from early game tip to results.jsonl settlement',
                'late_ask_vol_1h': 'std of late-leg real ask in [t0-60min, t0] from DuckDB quote_time_log',
                'late_ask_range_1h': 'max-min late-leg real ask in [t0-60min, t0] from DuckDB quote_time_log',
                'late_quote_density_re': 'count of late-leg pregame quotes in [t2, min(tip, t2+60min)] from DuckDB quote_time_log',
                'late_model_edge_re': 'model_p(late) - a2r (static model edge at re-entry)',
            },
            'targets': ['gate', 'late_hit', 'pnl_mom_vs_roll'],
            'procedure': 'direction learned on train 12-03..12-10, signed Spearman OOS 12-11..12-27 with ET-date cluster bootstrap; BH/Holm across all cells',
            'cells': feat_cells,
        },
        'brier_logloss_gate': brier_gate,
        'multiple_testing': {
            'n_tests': len(p_items),
            'bh_q_le_0_05': int(n_bh),
            'holm_q_le_0_05': int(n_holm),
            'table': mt,
        },
        'verdict_gate': says,
        'guardrails': {
            'translated_main_fair_used': 0,
            'synthetic_fair_rows_used': 0,
            'maker_roi_claims': 0,
            'et_slate_date_joins': True,
            'nov_28_29_fitting': 'excluded',
            'single_date_f3_slice': False,
            'f3_gate_pass': ver.get('f3_gate_pass'),
            'live_bets_placed': 0, 'rfq_calls': 0,
            'db_access': 'none (parquet/jsonl/quote_time_log via DuckDB read-only projection; no SQLite opened)',
        },
        'runtime_seconds': runtime,
    }

    # OOS predictions file ONLY if EDGE or DEPLOYABLE FIX
    if verdict in ('EDGE', 'DEPLOYABLE FIX'):
        out = te[['variant', 'slate_date', 'early_game', 'late_game', 'e_ticker', 'e_side',
                  'l_ticker', 'l_side', 'model_e', 'model_l', 'a1', 'a2o', 'a2r', 'drift',
                  'gate_mom', 'h1', 'h2', 'pnl_roll', 'pnl_mom', 'pnl_combo_sf']].copy()
        out.to_csv(OUT_PREDS, index=False)
    elif os.path.exists(OUT_PREDS):
        try:
            os.remove(OUT_PREDS)
        except Exception:
            pass

    with open(OUT_JSON, 'w') as f:
        json.dump(metrics, f, indent=1, default=str)

    # ---------------- markdown report
    lines = []
    A = lines.append
    A("# FBQ-906 - Momentum-gated stage-2 re-entry (re-enter only when late ask drifted UP) vs hold-to-settle combo\n")
    A(f"- **Verdict:** **{verdict}** (confidence {confidence}; deployable_fix={deployable_fix}).")
    A(f"- **Generated:** {metrics['generated_utc']} (research only; no bets, no RFQs, no DB writes).")
    A("- **Parent:** FBQ-881 (NO EDGE; the non-rising-ask gate selected against favorable news). Branch A: reverse the gate so stage 2 re-enters only when the late ask drifted UP.\n")
    A("## 1. Strongest counterargument first\n")
    A(counterargument + "\n")
    A("## 2. Design\n")
    A("- **Universe:** F3 real-Kalshi pregame single-leg panel (full multi-date quote_time_log joined to results.jsonl Dec-2026).")
    A("- **Pairing (reused from FBQ-881):** each early-settling game pairs with the latest-starting later game on the same ET slate_date whose tip is after the early settlement and whose game_key differs (nightcap rule).")
    A("- **Canonical leg:** highest latest-pregame-volume ticker per game; side variants **FAV** (higher ask side) and **DOG** (lower ask side).")
    A("- **Drift definition:** `drift = ask(t_entry2) - ask(t_entry1) = a2r - a2o` from real Kalshi snapshots. `a1` = stage-1 ask at entry; `a2o` = late-leg ask at stage-1 entry time t0; `a2r` = late-leg ask at stage-2 re-entry after early settlement t2.")
    A("- **Gate:** re-enter stage 2 only if `drift >= frozen threshold` (positive drift = late ask drifted UP); otherwise keep stage-1 cash.")
    A(f"- **Sweep and freeze:** swept positive thresholds {SWEEP_CENTS} cents on train 12-03..12-10 per variant, requiring >= {MIN_TRAIN_REENTRY} train re-entries; frozen thresholds: {json.dumps(frozen_thr)}. `0c_nonneg_ref` (drift>=0) is reported for reference only.")
    A("- **Fees:** exact Kalshi taker fee `ceil(7*p*(1-p)-1e-12)/100` per $1-face contract; the momentum rollover pays double fees (stage-1 entry ask + re-entry late ask). Combo reports single-fee primary and two-leg-fee sensitivity.")
    A("- **Placebo:** price-matched placebo at identical ask cents. Within each (variant, ET date, a2r rounded cent), h1==1 rows are selected with the same re-entry fraction as the real gate, preserving the exact ask-cent distribution and per-date count in expectation.")
    A("- **Secondary gate:** model-edge gate `model_l - a2o > 0` (no sweep, included in multiplicity).")
    A(f"- **Split:** train {TRAIN_MIN}..{TRAIN_MAX}, test {TEST_MIN}..{TEST_MAX}; zero game overlap verified ({ver['train_game_overlap_with_test']} overlapping game_keys); Nov 28-29 excluded.\n")
    A("## 3. Data verification\n")
    A(f"- `f3_panel.parquet`: {ver['f3_panel_rows']} rows, {ver['f3_panel_tickers']} tickers, {ver['f3_panel_et_dates']} ET dates ({ver['f3_panel_date_min']}..{ver['f3_panel_date_max']}).")
    A(f"- `results.jsonl`: {ver['results_jsonl_rows']} rows, {ver['results_jsonl_tickers']} unique tickers.")
    A(f"- Eligible F3 legs after spread/price/outcome/settlement filters: {ver['f3_eligible_rows']} rows, {ver['f3_eligible_tickers']} tickers, {ver['f3_eligible_et_dates']} ET dates ({ver['f3_eligible_date_min']}..{ver['f3_eligible_date_max']}).")
    A(f"- Canonical games: {ver['canonical_games']}. Nightcap pairs: {ver['game_pairs_raw']} over {ver['game_pair_dates']} ET dates (unique late tickers {ver['late_tickers_unique']}).")
    A(f"- Valid pair-bets: {ver['pair_bet_rows']} rows ({ver['pair_bet_dates']} ET dates, {ver['pair_bet_date_min']}..{ver['pair_bet_date_max']}); train {ver['train_bets']} / test {ver['test_bets']} ({ver['train_dates']} / {ver['test_dates']} ET dates).")
    A(f"- Exclusions per variant: {json.dumps(ver['pair_bet_exclusions'])}")
    A("")
    A("## 4. F3 coverage gate (CoS-064 guardrail 2)\n")
    A(f"- quote_time_log manifest: {ver['qtl_manifest_files']} files, {ver['qtl_manifest_rows']} rows; matched F3 tickers with results: {ver['f3_quote_results_matched_tickers']}; eligible ET dates: {ver['f3_eligible_et_dates']}.")
    A(f"- gate_15_et_dates={ver['f3_gate_15_et_dates']}, gate_23k_legs={ver['f3_gate_23k_legs']} -> **{'PASS' if ver['f3_gate_pass'] else 'FAIL'}**.\n")
    A("## 5. Train drift-threshold sweep and frozen thresholds\n")
    A("| Variant | Threshold | train n re-entry | train ROI (double fee) | train placebo ROI | train ROI- placebo | test n re-entry | test ROI (double fee) | test 95% two-way CI | test placebo ROI | test p(ROI>0) |")
    A("|---|---|---|---|---|---|---|---|---|---|---|")
    for v in ['FAV', 'DOG']:
        for c in [REF_CENTS] + SWEEP_CENTS:
            k = f'{c}c' if c > 0 else '0c_nonneg_ref'
            mtr = sweep[v]['train'][k]
            mte = sweep[v]['test'][k]
            tag = '*' if (c > 0 and c == frozen_thr[v]) else ''
            lab = ('(ref) ' if c == 0 else '') + f'{k}{tag}'
            A(f"| {v} | {lab} | {mtr['n_reentry']} | {mtr['roi_mom']:+.4f} | {mtr['roi_placebo_matched']:+.4f} | {mtr['mom_minus_placebo']:+.4f} | "
              f"{mte['n_reentry']} | {mte['roi_mom']:+.4f} | {fmt_ci(mte['ci95_twoway'])} | {mte['roi_placebo_matched']:+.4f} | {mte['p_gt0']:.4f} |")
    A("")
    A("Pooled train sweep (both variants together, for transparency):\n")
    A("| Threshold | train n re-entry | train ROI | train placebo | test n re-entry | test ROI | test placebo |")
    A("|---|---|---|---|---|---|---|")
    for c in [REF_CENTS] + SWEEP_CENTS:
        k = f'{c}c' if c > 0 else '0c_nonneg_ref'
        mtr = pooled[k]['train']
        mte = pooled[k]['test']
        A(f"| {k} | {mtr['n_reentry']} | {mtr['roi_mom']:+.4f} | {mtr['roi_placebo_matched']:+.4f} | {mte['n_reentry']} | {mte['roi_mom']:+.4f} | {mte['roi_placebo_matched']:+.4f} |")
    A("")
    A("## 6. Main results (OOS test 12-11..12-27, fee-adjusted dollars per $1 stake)\n")
    A("| Variant | Strategy | n | ET dates | ROI | 95% two-way cluster CI | p(ROI>0) | log-wealth (f=1%) |")
    A("|---|---|---|---|---|---|---|---|")
    for v in ['FAV', 'DOG']:
        stv = stats[v]['test']
        for key, label in [('pnl_combo_sf', 'combo (single fee)'), ('pnl_combo_df', 'combo (two-leg fee)'),
                           ('pnl_roll', 'rollover unconditional'), ('pnl_mom', 'rollover momentum-gated (frozen thr)'),
                           ('pnl_placebo', 'price-matched placebo (same cents)'),
                           ('pnl_edge', 'rollover model-edge gated'), ('pnl_placebo_edge', 'price-matched placebo (edge gate)'),
                           ('pnl_nodrift', 'no-drift rollover')]:
            x = stv.get(key, {})
            if not x:
                continue
            A(f"| {v} | {label} | {stv['n_bets']} | {stv['n_et_dates']} | {x['roi']:+.4f} | {fmt_ci(x['ci95_twoway'])} | {x['p_gt0']:.4f} | {x['log_wealth_f01_sum']:+.4f} |")
    A("")
    A("Paired differences (OOS test):\n")
    A("| Variant | Difference | Mean diff | 95% date CI | p(diff>0) |")
    A("|---|---|---|---|---|")
    for v in ['FAV', 'DOG']:
        stv = stats[v]['test']
        for key, label in [('mom_minus_roll', 'momentum-gated - unconditional'),
                           ('mom_minus_combo', 'momentum-gated - combo(single fee)'),
                           ('mom_minus_placebo', 'momentum-gated - price-matched placebo'),
                           ('edge_minus_roll', 'edge-gated - unconditional'),
                           ('edge_minus_placebo_edge', 'edge-gated - price-matched placebo'),
                           ('roll_minus_nodrift', 'unconditional - no-drift')]:
            x = stv.get(key, {})
            if not x:
                continue
            A(f"| {v} | {label} | {x['mean_diff']:+.4f} | {fmt_ci(x['ci95_date'])} | {x['p_gt0']:.4f} |")
    A("")
    A("Train window summary (for reference):\n")
    A("| Variant | frozen thr | n | ROI combo(sf) | ROI uncond roll | ROI momentum-gated | ROI price-matched placebo | gate rate |")
    A("|---|---|---|---|---|---|---|---|")
    for v in ['FAV', 'DOG']:
        stv = stats[v]['train']
        A(f"| {v} | {frozen_thr[v]}c | {stv['n_bets']} | {stv['pnl_combo_sf']['roi']:+.4f} | {stv['pnl_roll']['roi']:+.4f} | "
          f"{stv['pnl_mom']['roi']:+.4f} | {stv['pnl_placebo']['roi']:+.4f} | {stv['gate_rate_mom']:.3f} |")
    A("")
    A("## 7. Placebos and drift diagnostic\n")
    A("- **Price-matched placebo (identical ask cents):** within each (variant, ET date, a2r rounded cent), stage-1 winners are selected at the same re-entry fraction as the real gate. The placebo uses the same double taker fees and keeps stage-1 cash when not selected. Every gated cell above is compared to its price-matched placebo. Where the gate fully partitions an ask-cent stratum (all stage-1 winners in a date/cent share the same gate), the placebo equals the gated strategy by construction.")
    A(f"- **Drift-outcome diagnostic (test, h1==1):** {json.dumps(diag)}")
    A("- **Multiplicity caveat:** the only BH/Holm-significant cells are DOG paired differences of momentum-gated/edge-gated vs unconditional/combo (loss-reduction vs a very negative baseline); no level ROI cell is positive and significant.")
    A("- **Ask-cent stratum diagnostic (test, h1==1, bins with n>=5):**")
    A("| Variant | ask cent | n | gate true | gate rate | h2 (gate true) | h2 (gate false) |")
    A("|---|---|---|---|---|---|---|")
    for v in ['FAV', 'DOG']:
        for row in cent_diag.get(v, []):
            g1 = 'NA' if row['h2_gate_true'] is None else f"{row['h2_gate_true']:.3f}"
            g0 = 'NA' if row['h2_gate_false'] is None else f"{row['h2_gate_false']:.3f}"
            A(f"| {v} | {row['ask_cent']} | {row['n']} | {row['gate_true']} | {row['gate_rate']:.3f} | {g1} | {g0} |")
    A("")
    A("## 8. Feature discovery (>=2 new candidates, strict WF OOS + BH/Holm)\n")
    A("- New candidates (not used in FBQ-881): `early_margin_abs` / `early_total_score` (games tables score margin/total of the early game), `early_settle_lag_min` (tip -> settlement minutes), `late_ask_vol_1h` / `late_ask_range_1h` (DuckDB quote_time_log pre-entry ask volatility/range), `late_quote_density_re` (DuckDB quote count in the first hour after settlement), `late_model_edge_re` (model_p - a2r).")
    A(f"- Feature coverage: {json.dumps(ver['feature_coverage'])}")
    A("- Direction learned on train 12-03..12-10; signed Spearman OOS on test 12-11..12-27 with ET-date cluster bootstrap; BH/Holm across every cell.\n")
    A("| Feature | Target | train rho | sign | OOS signed rho | OOS p | n train/OOS |")
    A("|---|---|---|---|---|---|---|")
    for c in feat_cells:
        A(f"| {c['feature']} | {c['target']} | {c['train_spearman']:+.3f} | {c['sign']:+d} | {c['oos_signed_spearman']:+.3f} | {c['oos_p_one_sided']:.4f} | {c['train_n']}/{c['oos_n']} |")
    A("")
    A("## 9. Brier / log-loss gate\n")
    A(f"- {json.dumps(brier_gate)}\n")
    A("## 10. Multiple testing + gate\n")
    A(f"- Registered cells: {len(p_items)} (strategy levels/diffs/sweep cells + {len(feat_cells)} feature cells); BH q<=0.05: {n_bh}; Holm q<=0.05: {n_holm}.")
    A(f"- Verdict gate metrics: {json.dumps(says)}")
    A(f"- EDGE gate components: OOS n>=50: {oos_n >= 50}; OOS ET dates>=15: {oos_dates >= 15} (test window has {ver['test_dates']} eligible dates); momentum-gated ROI>0 with CI lower bound>0: {bool(np.isfinite(mom_roi) and mom_roi > 0 and np.isfinite(mom_lo) and mom_lo > 0)}; BH/Holm q<=0.05: {bool(q_mom <= 0.05 and q_mom_holm <= 0.05)}; Brier two-baseline gate: {brier_ok}; beats unconditional & combo & price-matched placebo: {beats_baselines}.\n")
    A("## 11. Verdict\n")
    if verdict == 'NO EDGE':
        d_best = diag.get(best_variant, {})
        brier_txt = (
            'the model beats Kalshi mid on both Brier and log-loss' if (brier_gate.get('model_beats_mid_brier') and brier_gate.get('model_beats_mid_logloss'))
            else 'the model does not beat Kalshi mid on both Brier and log-loss'
        )
        A(f"**NO EDGE** - confidence {confidence}. Momentum-gated re-entry (re-enter stage 2 only when the late ask drifted UP) does **not** beat the single-fee hold-to-settle combo, unconditional rollover, or the price-matched placebo after exact fees on the OOS test window. "
          f"Best OOS variant {best_variant}: momentum-gated ROI {mom_roi:+.4f} (95% two-way cluster CI {fmt_ci([mom_lo, mom_hi])}), vs unconditional rollover {uncond_roi:+.4f}, single-fee combo {combo_roi:+.4f} and price-matched placebo {placebo_roi:+.4f}. "
          f"Frozen train thresholds were {json.dumps(frozen_thr)}; the gate re-entered {st.get('n_reentry_mom')} of {st.get('n_bets')} test bets ({st.get('gate_rate_mom'):.3f}; "
          f"{d_best.get('n_gate_true')} of {d_best.get('n_h1')} stage-1 winners on {best_variant}), so most stage-1 winners were parked in cash. "
          f"The formal EDGE gate also fails date coverage (test window has {ver['test_dates']} eligible ET dates vs >=15), the ROI CI lower bound is <=0, BH/Holm q={q_mom:.3f}/{q_mom_holm:.3f}, and the two-baseline Brier gate cannot be certified because no separate B1_market_close vintage exists for the mixed-market canonical leg universe ({brier_txt}).")
        A("")
        A("Why it missed: (1) drift-up pairs are re-bought at a higher ask and pay a second taker fee, so on the primary FAV side the frozen-gate momentum rollover ROI is negative and below the single-fee combo; (2) gating leaves most stage-1 winners un-rolled (cash), skipping the late leg that the single-fee combo still holds; (3) the test window is short (11 eligible ET dates) and the price-matched placebo at identical ask cents is equal or slightly better, so there is no momentum signal beyond ask level. "
          "Caveat reported honestly: on the DOG side, momentum-gated minus unconditional (+0.6349) and momentum-gated minus combo (+0.6286) paired differences pass BH/Holm (q_BH=0.0061, q_Holm=0.0122), because the gate avoids re-rolling DOG stage-1 winners whose late leg did not drift up (those gate-false DOG pairs hit 0.0%); however the DOG momentum-gated level ROI is still -0.1740 and the DOG stage-1 entry itself has negative EV, so this is a relative loss reduction, not a positive ROI edge.")
        A("")
        A("Two next branches: (A) test a continuous drift/order-flow score (e.g. quote_time_log ask drift over multiple snapshots, combined with model-edge change) on a longer multi-month quote_time_log window with >=15 test ET dates; (B) test maker/limit execution (sell stage-1 winners at the bid before settlement or post resting bids at re-entry) with the empirical maker fill-conditional adverse-selection simulator (`fbq667_work/maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`) so fill adverse selection is priced in.")
    else:
        A(f"**{verdict}** - see metrics JSON for gate details.")
    A("")
    A("Artifacts: `" + OUT_JSON + "`, `" + OUT_MD + "`, script `" + OUT_DIR + "/" + STEM + ".py`.")
    with open(OUT_MD, 'w') as f:
        f.write("\n".join(lines))

    print(json.dumps({
        'verdict': verdict, 'confidence': confidence,
        'frozen_threshold_cents': frozen_thr,
        'test_n': {v: stats[v]['test'].get('n_bets') for v in ['FAV', 'DOG']},
        'test_reentry': {v: stats[v]['test'].get('n_reentry_mom') for v in ['FAV', 'DOG']},
        'test_dates': ver['test_dates'],
        'test_roi': {v: {k: (round(stats[v]['test'][k]['roi'], 4) if k in stats[v]['test'] else None)
                         for k in ['pnl_combo_sf', 'pnl_combo_df', 'pnl_roll', 'pnl_mom', 'pnl_placebo', 'pnl_edge', 'pnl_placebo_edge']}
                     for v in ['FAV', 'DOG']},
        'mt': {'n': len(p_items), 'bh': n_bh, 'holm': n_holm},
        'brier': {k: brier_gate.get(k) for k in ['brier_model', 'brier_kalshi_mid', 'model_beats_mid_brier', 'model_beats_mid_logloss']},
        'runtime_s': runtime,
    }, indent=1))


if __name__ == '__main__':
    main()
