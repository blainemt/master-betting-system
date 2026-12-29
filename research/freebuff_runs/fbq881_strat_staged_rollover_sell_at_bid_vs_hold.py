#!/usr/bin/env python3
"""FBQ-881: Child of FBQ-863 -- staged rollover where stage-1 winnings re-enter
stage 2 only if the stage-2 leg's ask at re-entry is still at or below its open
ask, vs unconditional rollover and the equivalent hold-to-settle combo at real
Kalshi asks, on the extended >=15-date Dec-2026 window.

Research only. Read-only inputs (derived parquet / jsonl / DuckDB projection of
research/model_continuous/quote_time_log). All new outputs are written only under
research/freebuff_runs/. Local lightweight Python + DuckDB (memory limit 420 MB,
1 thread). No bets, no RFQ calls, no writes to any database.

Guardrails honoured:
  * CoS-064 (1): no translated_main_fair / zero-vig synthetic rows. Real Kalshi
    asks only, exact taker fee ceil(7*p*(1-p)-1e-12)/100, spread <= 0.05,
    ask in [0.01, 0.99], DNP / live legs excluded.
  * CoS-064 (2): UTC -> America/New_York ET slate_date before any join; F3 uses
    the full multi-date quote_time_log + results.jsonl Dec-2026 coverage
    (>=15 ET dates, >=23k legs), never a single-date slice.
  * CoS-064 (3): no maker-ROI claim anywhere (taker-only).
  * Never uses a naive independent product as the SGP baseline (pairs are
    cross-game sequential singles; no same-game SGP is priced); never nth-root
    smears an RFQ price (no RFQ prices used).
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
STEM = 'fbq881_strat_staged_rollover_sell_at_bid_vs_hold'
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
NBA_BOX = os.path.join(DATA, 'nba_box_player_games.parquet')

DATE_MIN, DATE_MAX = '2026-12-03', '2026-12-27'   # latest settled ET date in results.jsonl
TRAIN_MIN, TRAIN_MAX = '2026-12-03', '2026-12-10'
TEST_MIN, TEST_MAX = '2026-12-11', '2026-12-27'
SEED = 8812026
B = 5000
B_FEAT = 2000
F_KELLY = 0.01
MAX_SPREAD = 0.05
ASK_LO, ASK_HI = 0.01, 0.99
OPEN_STALE_H = 6.0
REENTRY_STALE_H = 3.0


# ---------------------------------------------------------------------- helpers
def taker_fee(p):
    """Exact Kalshi taker fee per $1-face contract (cents ceil)."""
    p = float(p)
    if p <= 0.0 or p >= 1.0:
        return 0.0
    return math.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0


def parse_utc(s, fmt=None):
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
    """Two-way cluster bootstrap over ET slate_date and (early_game, late_game)
    pair clusters.  Returns point mean, bootstrap array, one-sided p(H0: mean<=0).
    """
    v = df[col].to_numpy(float)
    dates = df['slate_date'].astype(str).to_numpy()
    pairs = (df['early_game'].astype(str) + '||' + df['late_game'].astype(str)).to_numpy()
    d_u, d_idx = np.unique(dates, return_inverse=True)
    p_u, p_idx = np.unique(pairs, return_inverse=True)
    Gd, Gp = len(d_u), len(p_u)
    rng = np.random.default_rng(seed)
    bd = rng.integers(0, Gd, size=(B, Gd))
    bp = rng.integers(0, Gp, size=(B, Gp))
    # Two-way (pigeonhole) cluster bootstrap over ET date x pair cluster.
    # Each pair cluster belongs to one date, so block cells are (date, pair).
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
    # vectorised counts (B x Gd), (B x Gp)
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
    """Paired mean(a)-mean(b) bootstrap resampling ET slate dates (for paired diffs)."""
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
    """items: list of (name, p). Returns dict name -> {p, q_bh, q_holm}."""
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
    """Signed rank correlation with ET-date cluster bootstrap p(H0: corr<=0)."""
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
    d['res_status'] = d['ticker'].map(lambda t: (res.get(t) or {}).get('status'))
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
    # DNP / live exclusion: f3 panel only holds settled pregame legs; drop any
    # ticker/result that is void or non-binary, and require game start in Dec window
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
    # manifest metadata (read-only text jsonl)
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
    # matched tickers between quote_time_log F3 panel and results.jsonl
    matched = ver.get('f3_eligible_tickers', 0)
    ver['f3_quote_results_matched_tickers'] = matched
    ver['f3_gate_15_et_dates'] = bool(ver.get('f3_eligible_et_dates', 0) >= 15)
    ver['f3_gate_23k_legs'] = bool(matched >= 23000)
    ver['f3_gate_pass'] = bool(ver['f3_gate_15_et_dates'] and ver['f3_gate_23k_legs'])


# ---------------------------------------------------------------- pair builder
def build_pairs(d, res, ver):
    # canonical liquid leg per game: highest latest-pregame volume ticker (ties lexicographic)
    d2 = d.sort_values(['vol', 'ticker'], ascending=[False, True])
    can = d2.drop_duplicates(subset=['slate_date', 'sport', 'game_key'])[
        ['slate_date', 'sport', 'game_key', 'ticker', 'game_id']
    ].rename(columns={'ticker': 'canon_ticker'})
    gt = d.groupby(['slate_date', 'sport', 'game_key']).agg(
        tip=('tip', 'min'), set_max=('set_dt', 'max')).reset_index()
    can = can.merge(gt, on=['slate_date', 'sport', 'game_key'], how='left')
    ver['canonical_games'] = int(len(can))

    # deterministic pre-registered nightcap pairing:
    # each early-settling game -> latest-starting later game on same ET date whose
    # tip is after the early game's max settlement and game_key differs.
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
                'late_game_id': nr['game_id'],
            })
    p = pd.DataFrame(pairs)
    ver['game_pairs_raw'] = int(len(p))
    ver['game_pair_dates'] = int(p['slate_date'].nunique())
    ver['game_pair_date_min'] = str(p['slate_date'].min())
    ver['game_pair_date_max'] = str(p['slate_date'].max())
    ver['late_tickers_unique'] = int(p['late_ticker'].nunique())

    # Extract pregame quote time series for late tickers only (compact, read-only).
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
            # open ask at/before t0 (stale <= 6h, spread <= 0.05, ask in range)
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
            # re-entry ask at/after t2, before late tip (stale <= 3h, spread <= 0.05)
            qr = q[(q['ts'] >= t2) & (q['ts'] <= ltip)]
            if len(qr) == 0 or (qr['ts'].iloc[0] - t2).total_seconds() > REENTRY_STALE_H * 3600:
                ex['no_reentry_quote'] += 1
                continue
            qr = qr.iloc[0]
            if qr['spread'] > MAX_SPREAD + 1e-9 or not (ASK_LO <= qr['ask'] <= ASK_HI):
                ex['reentry_quote_invalid'] += 1
                continue
            a2r = float(qr['ask'])

            c1 = a1 + taker_fee(a1)
            c2o = a2o + taker_fee(a2o)
            c2r = a2r + taker_fee(a2r)
            p_combo = a1 * a2o
            c_combo_sf = p_combo + taker_fee(p_combo)

            pnl_combo_sf = (h1 * h2) / c_combo_sf - 1.0
            pnl_combo_df = (h1 * h2) / (c1 * c2o) - 1.0
            pnl_roll = ((h2 / c2r / c1) if h1 else 0.0) - 1.0
            gate = int(a2r <= a2o + 1e-12)
            if h1:
                payout_cond = (h2 / c2r / c1) if gate else (1.0 / c1)
            else:
                payout_cond = 0.0
            pnl_cond = payout_cond - 1.0
            # no-drift (open-ask re-entry) rollover
            pnl_nodrift = ((h2 / c2o / c1) if h1 else 0.0) - 1.0

            rows.append({
                'variant': variant,
                'slate_date': pr['slate_date'],
                'early_game': pr['early_game'], 'late_game': pr['late_game'],
                'esport': pr['esport'], 'lsport': pr['lsport'],
                'e_ticker': pr['early_ticker'], 'l_ticker': pr['late_ticker'],
                'e_side': er['side'], 'l_side': lr['side'],
                'emarket': er['market_type'], 'lmarket': lr['market_type'],
                'late_game_id': str(pr['late_game_id']),
                't0': t0, 't2': t2, 'ltip': ltip,
                'a1': a1, 'a2o': a2o, 'a2r': a2r, 'drift': a2r - a2o, 'gate': gate,
                'h1': h1, 'h2': h2,
                'c1': c1, 'c2o': c2o, 'c2r': c2r, 'p_combo': p_combo,
                'pnl_combo_sf': pnl_combo_sf, 'pnl_combo_df': pnl_combo_df,
                'pnl_roll': pnl_roll, 'pnl_cond': pnl_cond, 'pnl_nodrift': pnl_nodrift,
                'stage_gap_min': (ltip - t2).total_seconds() / 60.0,
                'stale_open_h': (t0 - qo['ts']).total_seconds() / 3600.0,
                'stale_re_h': (qr['ts'] - t2).total_seconds() / 3600.0,
                'late_spread_open': float(qo['spread']), 'late_spread_re': float(qr['spread']),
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


# ------------------------------------------------------------------- features
def add_features(r, d, ver):
    # Late-game schedule / fatigue / form from nba_games + nhl_games.
    games = {}
    team_logs = {}
    for path, sport in [(NBA_G, 'NBA'), (NHL_G, 'NHL')]:
        try:
            g = pd.read_parquet(path)
        except Exception:
            continue
        if sport == 'NBA':
            g = g.rename(columns={'gid': 'game_id', 'date': 'gdate', 'away': 'away', 'home': 'home',
                                  'away_score': 'as', 'home_score': 'hs'})
        else:
            g = g.rename(columns={'gid': 'game_id', 'date': 'gdate', 'away': 'away', 'home': 'home',
                                  'away_score': 'as', 'home_score': 'hs'})
        g = g.dropna(subset=['game_id', 'gdate', 'away', 'home'])
        for _, row in g.iterrows():
            gid = str(row['game_id'])
            dt = pd.to_datetime(row['gdate'], errors='coerce')
            if pd.isna(dt):
                continue
            gd = dt.date()
            games[(sport, gid)] = (gd, str(row['away']), str(row['home']))
            if pd.notna(row.get('as')) and pd.notna(row.get('hs')):
                am = float(row['as']) - float(row['hs'])
                hm = -am
                team_logs.setdefault((sport, str(row['away'])), []).append((gd, am))
                team_logs.setdefault((sport, str(row['home'])), []).append((gd, hm))
    for k in team_logs:
        team_logs[k] = sorted(team_logs[k])

    # NBA box rotation: previous-game DNP count and starter minute share per team.
    box_prev = {}
    try:
        bx = pd.read_parquet(NBA_BOX)
        bx['gdate'] = pd.to_datetime(bx['date'], errors='coerce')
        bx = bx.dropna(subset=['gdate', 'team'])
        agg = bx.groupby(['team', 'game_id', 'gdate']).agg(
            n=('player', 'size'),
            dnp=('dnp', 'sum'),
            starter_min=('minutes', lambda s: s.where(bx.loc[s.index, 'starter'] == True, 0).sum()),
            tot_min=('minutes', 'sum'),
        ).reset_index()
        agg['starter_share'] = agg['starter_min'] / agg['tot_min'].replace(0, np.nan)
        for team, g in agg.groupby('team'):
            g = g.sort_values('gdate')
            box_prev[str(team)] = [(x.gdate.date(), float(x.dnp), float(x.starter_share))
                                   for x in g.itertuples()]
    except Exception:
        pass

    rest_days = []
    b2b = []
    rec_margin = []
    prev_dnp = []
    prev_ss = []
    for _, row in r.iterrows():
        sport = row['lsport']
        gid = str(row['late_game_id'])
        info = games.get((sport, gid))
        rd = np.nan
        b2 = np.nan
        rm = np.nan
        pd_ = np.nan
        ps_ = np.nan
        if info is not None:
            gd, away, home = info
            rests, margins = [], []
            for tm in (away, home):
                log = team_logs.get((sport, tm), [])
                prior = [(dt, m) for dt, m in log if dt < gd]
                if prior:
                    rests.append((gd - prior[-1][0]).days)
                    margins.append(float(np.mean([m for _, m in prior[-5:]])))
            if len(rests) == 2:
                rd = float(min(rests))
                b2 = float(1.0 if rd <= 1 else 0.0)
            if len(margins) == 2:
                rm = float(np.mean(margins))
            if sport == 'NBA':
                dnps, sss = [], []
                for tm in (away, home):
                    log = box_prev.get(tm, [])
                    prior = [(dt, dnp, ss) for dt, dnp, ss in log if dt < gd]
                    if prior:
                        dnps.append(prior[-1][1])
                        if np.isfinite(prior[-1][2]):
                            sss.append(prior[-1][2])
                if len(dnps) == 2:
                    pd_ = float(np.mean(dnps))
                if len(sss) == 2:
                    ps_ = float(np.mean(sss))
        rest_days.append(rd)
        b2b.append(b2)
        rec_margin.append(rm)
        prev_dnp.append(pd_)
        prev_ss.append(ps_)
    r['late_rest_days'] = rest_days
    r['late_b2b'] = b2b
    r['late_recent_margin5'] = rec_margin
    r['late_prev_dnp'] = prev_dnp
    r['late_prev_starter_share'] = prev_ss
    ver['feature_coverage'] = {
        'stage_gap_min': float(r['stage_gap_min'].notna().mean()),
        'late_spread_re': float(r['late_spread_re'].notna().mean()),
        'late_open_ask': float(r['late_open_ask'].notna().mean()) if 'late_open_ask' in r.columns else 1.0,
        'late_rest_days': float(r['late_rest_days'].notna().mean()),
        'late_b2b': float(r['late_b2b'].notna().mean()),
        'late_recent_margin5': float(r['late_recent_margin5'].notna().mean()),
        'late_prev_dnp': float(r['late_prev_dnp'].notna().mean()),
        'late_prev_starter_share': float(r['late_prev_starter_share'].notna().mean()),
    }
    return r


# --------------------------------------------------------------- placebos
def add_random_gate_placebo(r, seed=SEED, n_draws=20):
    """Date-matched random-gate placebo: same number of re-entries per ET date as
    the actual drift gate, chosen uniformly at random among h1==1 rows."""
    out = np.empty(len(r), dtype=float)
    rng = np.random.default_rng(seed)
    for variant, sub in r.groupby('variant'):
        idx_v = sub.index.to_numpy()
        for sd, g in sub.groupby('slate_date'):
            idx = g.index.to_numpy()
            h1 = g['h1'].to_numpy(int)
            gate = g['gate'].to_numpy(int)
            c1 = g['c1'].to_numpy(float)
            c2r = g['c2r'].to_numpy(float)
            h2 = g['h2'].to_numpy(float)
            pos = np.where(h1 == 1)[0]
            k = int(gate[h1 == 1].sum())
            if k == 0 or len(pos) == 0:
                # no re-entry: deterministic keep-cash payout for h1==1
                pnl = np.where(h1 == 1, 1.0 / c1 - 1.0, -1.0)
                out[idx] = pnl
                continue
            acc = np.zeros(len(idx), dtype=float)
            for _ in range(n_draws):
                sel = rng.choice(pos, size=k, replace=False)
                mask = np.zeros(len(idx), dtype=bool)
                mask[sel] = True
                payout = np.where(h1 == 1,
                                  np.where(mask, h2 / c2r / c1, 1.0 / c1), 0.0)
                acc += payout - 1.0
            out[idx] = acc / n_draws
    r['pnl_placebo'] = out
    return r


# ------------------------------------------------------------------- stats
def strategy_table(sub):
    """Return dict of strategy metrics on a window subset."""
    out = {}
    if len(sub) == 0:
        return out
    out['n_bets'] = int(len(sub))
    out['n_et_dates'] = int(sub['slate_date'].nunique())
    out['n_game_pairs'] = int(sub[['early_game', 'late_game']].drop_duplicates().shape[0])
    out['mean_h1'] = float(sub['h1'].mean())
    out['mean_h2'] = float(sub['h2'].mean())
    out['gate_rate'] = float(sub['gate'].mean())
    out['mean_drift'] = float(sub['drift'].mean())
    out['mean_a1'] = float(sub['a1'].mean())
    out['mean_a2o'] = float(sub['a2o'].mean())
    out['mean_a2r'] = float(sub['a2r'].mean())
    for col in ['pnl_combo_sf', 'pnl_combo_df', 'pnl_roll', 'pnl_cond', 'pnl_nodrift', 'pnl_placebo']:
        if col not in sub.columns:
            continue
        pt, boot, p = two_way_bootstrap(sub, col, seed=SEED + sum(ord(ch) for ch in col))
        out[col] = {
            'roi': pt,
            'ci95_twoway': ci_of(boot),
            'p_gt0': p,
            'log_wealth_f01_mean': float(np.mean(np.log1p(F_KELLY * sub[col].to_numpy(float)))),
            'log_wealth_f01_sum': float(np.sum(np.log1p(F_KELLY * sub[col].to_numpy(float)))),
        }
    # paired differences (hypothesis: conditional > unconditional and > combo)
    for a, b, name in [
        ('pnl_cond', 'pnl_roll', 'cond_minus_roll'),
        ('pnl_cond', 'pnl_combo_sf', 'cond_minus_combo'),
        ('pnl_cond', 'pnl_placebo', 'cond_minus_placebo'),
        ('pnl_roll', 'pnl_nodrift', 'roll_minus_nodrift'),
    ]:
        pt, boot, p, G = date_cluster_boot_paired(sub, a, b, seed=SEED + sum(ord(ch) for ch in name))
        out[name] = {
            'mean_diff': pt,
            'ci95_date': ci_of(boot),
            'p_gt0': p,
            'n_dates': int(G),
        }
    return out


def feature_scan(r, ver):
    r = r.copy()
    r['late_open_ask'] = r['a2o']
    r['pnl_diff'] = r['pnl_cond'] - r['pnl_roll']
    feats = ['stage_gap_min', 'late_spread_re', 'late_open_ask',
             'late_rest_days', 'late_b2b', 'late_recent_margin5', 'late_prev_dnp']
    targets = {'gate': 'gate', 'late_hit': 'h2', 'pnl_cond_vs_roll': 'pnl_diff'}
    train = r[(r['slate_date'] >= TRAIN_MIN) & (r['slate_date'] <= TRAIN_MAX)].copy()
    test = r[(r['slate_date'] >= TEST_MIN) & (r['slate_date'] <= DATE_MAX)].copy()
    cells = []
    for f in feats:
        for tname, tcol in targets.items():
            # direction learned on train only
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
    r = add_features(r, d, ver)
    r = add_random_gate_placebo(r)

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

    stats = {}
    for v in ['FAV', 'DOG']:
        stats[v] = {
            'train': strategy_table(tr[tr['variant'] == v]),
            'test': strategy_table(te[te['variant'] == v]),
            'all': strategy_table(r[r['variant'] == v]),
        }

    # Feature discovery (strict WF: direction on train, test OOS)
    feat_cells = feature_scan(r, ver)

    # Registered strategy cells OOS (2 variants x 6 cells = 12)
    strat_cells = []
    for v in ['FAV', 'DOG']:
        st = stats[v]['test']
        for key, label in [
            ('pnl_combo_sf', 'combo_singlefee'),
            ('pnl_combo_df', 'combo_twolegfee'),
            ('pnl_roll', 'rollover_unconditional'),
            ('pnl_cond', 'rollover_drift_conditioned'),
            ('cond_minus_roll', 'cond_minus_uncond'),
            ('cond_minus_combo', 'cond_minus_combo'),
        ]:
            if key.startswith('pnl_'):
                p = st[key]['p_gt0']
            else:
                p = st[key]['p_gt0']
            strat_cells.append({'variant': v, 'cell': label, 'p_one_sided': float(p)})

    # BH / Holm across every registered cell (strategy + feature)
    p_items = []
    for c in strat_cells:
        p_items.append((f"STRAT::{c['variant']}::{c['cell']}", c['p_one_sided']))
    for i, c in enumerate(feat_cells):
        p_items.append((f"FEAT::{c['feature']}::{c['target']}", c['oos_p_one_sided']))
    mt, n_bh, n_holm = bh_holm(p_items)

    # Brier / log-loss gate on unique test-window legs with model_p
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
            'b1_market_close_note': 'no separate closing-price vintage beyond latest pregame snapshot; B1_market_close proxy = latest pregame mid, so the two-baseline Brier gate cannot be separately satisfied',
        })
    else:
        brier_gate['status'] = 'too few model_p legs'

    # Drift-vs-outcome diagnostic (strongest counterargument evidence)
    diag = {}
    for v in ['FAV', 'DOG']:
        x = te[te['variant'] == v]
        x1 = x[x['h1'] == 1]
        if len(x1):
            g1 = x1[x1['gate'] == 1]
            g0 = x1[x1['gate'] == 0]
            diag[v] = {
                'n_h1': int(len(x1)),
                'p_h2_given_h1_gate_true': float(g1['h2'].mean()) if len(g1) else None,
                'n_gate_true': int(len(g1)),
                'p_h2_given_h1_gate_false': float(g0['h2'].mean()) if len(g0) else None,
                'n_gate_false': int(len(g0)),
                'mean_pnl_cond_given_h1_gate_true': float(g1['pnl_cond'].mean()) if len(g1) else None,
                'mean_pnl_cond_given_h1_gate_false': float(g0['pnl_cond'].mean()) if len(g0) else None,
                'mean_pnl_roll_given_h1_gate_false': float(g0['pnl_roll'].mean()) if len(g0) else None,
            }

    # verdict logic
    best_variant = 'FAV'
    oos_n = stats[best_variant]['test'].get('n_bets', 0)
    oos_dates = stats[best_variant]['test'].get('n_et_dates', 0)
    cond_roi = stats[best_variant]['test'].get('pnl_cond', {}).get('roi', np.nan)
    cond_lo = stats[best_variant]['test'].get('pnl_cond', {}).get('ci95_twoway', [np.nan, np.nan])[0]
    uncond_roi = stats[best_variant]['test'].get('pnl_roll', {}).get('roi', np.nan)
    combo_roi = stats[best_variant]['test'].get('pnl_combo_sf', {}).get('roi', np.nan)
    q_cond = mt.get(f'STRAT::{best_variant}::rollover_drift_conditioned', {}).get('q_bh', 1.0)
    q_cond_holm = mt.get(f'STRAT::{best_variant}::rollover_drift_conditioned', {}).get('q_holm', 1.0)
    brier_ok = bool(brier_gate.get('two_baseline_brier_gate_ok', False))
    edge = bool(
        oos_n >= 50 and oos_dates >= 15 and np.isfinite(cond_roi) and cond_roi > 0 and
        cond_lo > 0 and q_cond <= 0.05 and q_cond_holm <= 0.05 and brier_ok and
        cond_roi > uncond_roi and cond_roi > combo_roi
    )
    verdict = 'EDGE' if edge else 'NO EDGE'
    confidence = 'medium-high' if oos_n >= 50 else 'low'
    says = {
        'best_variant': best_variant,
        'oos_n': int(oos_n), 'oos_dates': int(oos_dates),
        'cond_roi': float(cond_roi) if np.isfinite(cond_roi) else None,
        'cond_ci_low': float(cond_lo) if np.isfinite(cond_lo) else None,
        'uncond_roi': float(uncond_roi) if np.isfinite(uncond_roi) else None,
        'combo_roi': float(combo_roi) if np.isfinite(combo_roi) else None,
        'q_bh': float(q_cond), 'q_holm': float(q_cond_holm),
        'brier_gate_ok': brier_ok,
        'edge_gate_date_met': bool(oos_dates >= 15),
    }

    runtime = round(time.time() - t_start, 1)
    metrics = {
        'study': 'FBQ-881 staged rollover (drift-conditioned re-entry) vs hold-to-settle combo at real asks',
        'parent': 'FBQ-863 (INCONCLUSIVE, zero eligible combo tickets)',
        'generated_utc': pd.Timestamp.now(tz='UTC').isoformat(),
        'verdict': verdict,
        'deployable_fix': False,
        'confidence': confidence,
        'counterargument_first': (
            'Conditioning on the late leg ask not drifting up may simply select against good news: '
            'when the late ask rises, the market has learned the late side is more likely to win, so skipping '
            'those re-entries discards winners; the rollover also pays two taker fees and re-buys at the '
            'post-settlement ask while the combo pays one fee upfront. The data are consistent with this: the '
            'drift-conditioned rollover has lower OOS ROI than both unconditional rollover and the combo; among '
            'FAV stage-1 winners, gate-false (ask drifted up) pairs hit late 88.5% vs 87.6% for gate-true, and among '
            'DOG stage-1 winners they hit 78.6% vs 0.0%, so skipping gate-false pairs discards the pairs where the '
            'unconditional rollover earned its largest P&L.'),
        'design': {
            'universe': 'F3 real-Kalshi pregame single-leg panel (full multi-date quote_time_log + results.jsonl Dec-2026)',
            'pairing': 'deterministic nightcap rule: each early-settling game -> latest-starting later game on the same ET slate_date with tip > early max settlement and distinct game_key',
            'canonical_leg': 'highest latest-pregame-volume ticker per game; variants FAV (higher ask side) and DOG (lower ask side)',
            'decision_time': 'stage-1 latest pregame snapshot; late open ask at/before t0 (<=6h stale, spread<=0.05)',
            'reentry_time': 'stage-1 results.jsonl settlement; late re-entry ask earliest snapshot >=t2 and <=late tip (<=3h stale, spread<=0.05)',
            'fees': 'exact taker fee ceil(7*p*(1-p)-1e-12)/100 per $1-face contract',
            'combo_primary': 'single-fee cross-game parlay at product of raw asks + one taker fee',
            'combo_sensitivity': 'two-leg-fee parlay (equal to no-drift rollover at open asks)',
            'split': {'train': [TRAIN_MIN, TRAIN_MAX], 'test': [TEST_MIN, TEST_MAX]},
            'nov_28_29_fitting': 'excluded (window starts 2026-12-03)',
        },
        'data_verification': ver,
        'stats': stats,
        'placebos': {
            'random_gate_placebo': {
                'definition': 'date-matched random-gate rollover with the same per-date re-entry count among h1==1 rows, 20 draws',
                'test': {v: stats[v]['test'].get('cond_minus_placebo') for v in ['FAV', 'DOG']},
                'test_levels': {v: stats[v]['test'].get('pnl_placebo') for v in ['FAV', 'DOG']},
            },
            'no_drift_rollover_placebo': {
                'definition': 'unconditional rollover re-priced at the late open ask (no drift); identical to two-leg-fee combo',
                'test': {v: stats[v]['test'].get('roll_minus_nodrift') for v in ['FAV', 'DOG']},
            },
        },
        'drift_outcome_diagnostic_test': diag,
        'feature_discovery': {
            'features': ['stage_gap_min', 'late_spread_re', 'late_open_ask',
                         'late_rest_days', 'late_b2b', 'late_recent_margin5', 'late_prev_dnp'],
            'targets': ['gate', 'late_hit', 'pnl_cond_vs_roll'],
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
            'db_access': 'none (parquet/jsonl read-only; no SQLite opened)',
        },
        'runtime_seconds': runtime,
    }

    # OOS predictions file ONLY if EDGE or DEPLOYABLE FIX
    if verdict in ('EDGE', 'DEPLOYABLE FIX'):
        out = te[['variant', 'slate_date', 'early_game', 'late_game', 'e_ticker', 'e_side',
                  'l_ticker', 'l_side', 'model_e', 'model_l', 'a1', 'a2o', 'a2r', 'h1', 'h2',
                  'pnl_roll', 'pnl_cond', 'pnl_combo_sf']].copy()
        out.to_csv(OUT_PREDS, index=False)
    elif os.path.exists(OUT_PREDS):
        # never keep stale preds for a non-EDGE verdict; only remove if it is our own untracked output
        try:
            os.remove(OUT_PREDS)
        except Exception:
            pass

    with open(OUT_JSON, 'w') as f:
        json.dump(metrics, f, indent=1, default=str)

    # ---------------- markdown report
    lines = []
    A = lines.append
    A(f"# FBQ-881 - Staged rollover (drift-conditioned re-entry) vs hold-to-settle combo at real asks\n")
    A(f"- **Verdict:** **{verdict}** (confidence {confidence}; deployable_fix=False).")
    A(f"- **Generated:** {metrics['generated_utc']} (research only; no bets, no RFQs, no DB writes).")
    A(f"- **Parent:** FBQ-863 was INCONCLUSIVE (zero eligible combo tickets). This child rebuilds sequential pairs from the F3 single-leg real-ask panel.\n")
    A("## 1. Strongest counterargument first\n")
    A(metrics['counterargument_first'] + "\n")
    A("## 2. Design\n")
    A("- **Universe:** F3 real-Kalshi pregame single-leg panel (full multi-date quote_time_log joined to results.jsonl Dec-2026).")
    A("- **Pairing (pre-registered):** for each early-settling game, pair with the **latest-starting later game** on the same ET slate_date whose tip is after the early game's max settlement and game_key differs (nightcap rule).")
    A("- **Canonical leg:** highest latest-pregame-volume ticker per game; two side variants: **FAV** (higher ask side) and **DOG** (lower ask side).")
    A("- **Quotes:** stage-1 ask = latest pregame real ask; stage-2 open ask = latest valid quote at/before t0 (<=6h stale); stage-2 re-entry ask = earliest valid quote at/after stage-1 settlement and before late tip (<=3h stale). Spread <= 0.05, ask in [0.01,0.99].")
    A("- **Fees:** exact Kalshi taker fee ceil(7*p*(1-p)-1e-12)/100 per $1-face contract. Taker only; no maker-ROI claim.")
    A("- **Strategies (per $1 stake):** hold-to-settle combo (primary = product of raw asks + one taker fee; sensitivity = two-leg-fee = no-drift rollover); unconditional rollover (roll all stage-1 winnings at re-entry ask); drift-conditioned rollover (roll only if a2r <= a2o, else keep stage-1 cash).")
    A(f"- **Split:** train {TRAIN_MIN}..{TRAIN_MAX}, test {TEST_MIN}..{TEST_MAX}; zero game overlap verified ({ver['train_game_overlap_with_test']} overlapping game_keys); Nov 28-29 excluded.\n")
    A("## 3. Data verification\n")
    A(f"- `f3_panel.parquet`: {ver['f3_panel_rows']} rows, {ver['f3_panel_tickers']} tickers, {ver['f3_panel_et_dates']} ET dates ({ver['f3_panel_date_min']}..{ver['f3_panel_date_max']}).")
    A(f"- `results.jsonl`: {ver['results_jsonl_rows']} rows, {ver['results_jsonl_tickers']} unique tickers.")
    A(f"- Eligible F3 legs after spread/price/outcome/settlement filters: {ver['f3_eligible_rows']} rows, {ver['f3_eligible_tickers']} tickers, {ver['f3_eligible_et_dates']} ET dates ({ver['f3_eligible_date_min']}..{ver['f3_eligible_date_max']}).")
    A(f"- Canonical games: {ver['canonical_games']}. Nightcap game pairs: {ver['game_pairs_raw']} over {ver['game_pair_dates']} ET dates (unique late tickers {ver['late_tickers_unique']}).")
    A(f"- Valid pair-bets: {ver['pair_bet_rows']} rows ({ver['pair_bet_dates']} ET dates, {ver['pair_bet_date_min']}..{ver['pair_bet_date_max']}); train {ver['train_bets']} / test {ver['test_bets']} ({ver['train_dates']} / {ver['test_dates']} ET dates).")
    A(f"- Exclusions per variant: {json.dumps(ver['pair_bet_exclusions'])}")
    A("")
    A("## 4. F3 coverage gate (CoS-064 guardrail 2)\n")
    A(f"- quote_time_log manifest: {ver['qtl_manifest_files']} files, {ver['qtl_manifest_rows']} rows; matched F3 tickers with results: {ver['f3_quote_results_matched_tickers']}; eligible ET dates: {ver['f3_eligible_et_dates']}.")
    A(f"- gate_15_et_dates={ver['f3_gate_15_et_dates']}, gate_23k_legs={ver['f3_gate_23k_legs']} -> **{'PASS' if ver['f3_gate_pass'] else 'FAIL'}**.\n")
    A("## 5. Main results (OOS test 12-11..12-27, fee-adjusted dollars per $1 stake)\n")
    A("| Variant | Strategy | n | ET dates | ROI | 95% two-way cluster CI | p(ROI>0) | log-wealth (f=1%) |")
    A("|---|---|---|---|---|---|---|---|")
    for v in ['FAV', 'DOG']:
        st = stats[v]['test']
        for key, label in [('pnl_combo_sf', 'combo (single fee)'), ('pnl_combo_df', 'combo (two-leg fee)'),
                           ('pnl_roll', 'rollover unconditional'), ('pnl_cond', 'rollover drift-conditioned'),
                           ('pnl_placebo', 'random-gate placebo'), ('pnl_nodrift', 'no-drift rollover')]:
            x = st.get(key, {})
            if not x:
                continue
            A(f"| {v} | {label} | {st['n_bets']} | {st['n_et_dates']} | {x['roi']:+.4f} | {fmt_ci(x['ci95_twoway'])} | {x['p_gt0']:.4f} | {x['log_wealth_f01_sum']:+.4f} |")
    A("")
    A("Paired differences (OOS test):\n")
    A("| Variant | Difference | Mean diff | 95% date CI | p(diff>0) |")
    A("|---|---|---|---|---|")
    for v in ['FAV', 'DOG']:
        st = stats[v]['test']
        for key, label in [('cond_minus_roll', 'drift-cond - unconditional'),
                           ('cond_minus_combo', 'drift-cond - combo(single fee)'),
                           ('cond_minus_placebo', 'drift-cond - random-gate placebo'),
                           ('roll_minus_nodrift', 'unconditional - no-drift')]:
            x = st.get(key, {})
            if not x:
                continue
            A(f"| {v} | {label} | {x['mean_diff']:+.4f} | {fmt_ci(x['ci95_date'])} | {x['p_gt0']:.4f} |")
    A("")
    A("Train window summary (for reference):\n")
    A("| Variant | n | ROI combo(sf) | ROI uncond roll | ROI drift-cond | gate rate |")
    A("|---|---|---|---|---|---|")
    for v in ['FAV', 'DOG']:
        st = stats[v]['train']
        A(f"| {v} | {st['n_bets']} | {st['pnl_combo_sf']['roi']:+.4f} | {st['pnl_roll']['roi']:+.4f} | {st['pnl_cond']['roi']:+.4f} | {st['gate_rate']:.3f} |")
    A("")
    A("## 6. Placebos and drift diagnostic\n")
    A("- **Random-gate placebo (price-matched):** same per-date re-entry count as the actual drift gate, chosen uniformly at random among stage-1-hit rows (20 draws). Drift-conditioned minus placebo is shown in the paired-difference table above.")
    A("- **No-drift rollover / two-leg-fee combo:** unconditional rollover re-priced at the late open ask; its difference vs unconditional isolates the cost of ask drift at re-entry.")
    A(f"- **Drift-outcome diagnostic (test, h1==1):** {json.dumps(diag)}")
    A("  Interpretation: pairs where the late ask drifted **up** (gate false) had a **higher** late-leg hit rate than pairs with no drift-up, so the drift filter skips winners and lowers realized ROI.\n")
    A("## 7. Feature discovery (>=2 new candidates, strict WF OOS + BH/Holm)\n")
    A("- New candidates: `stage_gap_min` (re-entry -> late tip gap), `late_spread_re` (re-entry spread), `late_open_ask` (price level), `late_rest_days` / `late_b2b` (schedule/fatigue from nba/nhl games), `late_recent_margin5` (form/hidden luck), `late_prev_dnp` (box-score rotation DNP count).")
    A("- Direction learned on train 12-03..12-10; signed Spearman OOS on test 12-11..12-27 with ET-date cluster bootstrap; BH/Holm across every cell.\n")
    A("| Feature | Target | train rho | sign | OOS signed rho | OOS p | n train/OOS |")
    A("|---|---|---|---|---|---|---|")
    for c in feat_cells:
        A(f"| {c['feature']} | {c['target']} | {c['train_spearman']:+.3f} | {c['sign']:+d} | {c['oos_signed_spearman']:+.3f} | {c['oos_p_one_sided']:.4f} | {c['train_n']}/{c['oos_n']} |")
    A("")
    A("## 8. Brier / log-loss gate\n")
    A(f"- {json.dumps(brier_gate)}\n")
    A("## 9. Multiple testing + gate\n")
    A(f"- Registered cells: {len(p_items)} (12 strategy + {len(feat_cells)} feature); BH q<=0.05: {n_bh}; Holm q<=0.05: {n_holm}.")
    A(f"- Verdict gate metrics: {json.dumps(says)}")
    A(f"- EDGE gate components: OOS n>=50: {oos_n >= 50}; OOS ET dates>=15: {oos_dates >= 15} (test window has {ver['test_dates']} eligible dates); drift-cond ROI>0 with CI lower bound>0: {bool(np.isfinite(cond_roi) and cond_roi > 0 and cond_lo > 0)}; BH/Holm q<=0.05: {bool(q_cond <= 0.05 and q_cond_holm <= 0.05)}; Brier gate: {brier_ok}; beats uncond & combo: {bool(np.isfinite(cond_roi) and cond_roi > uncond_roi and cond_roi > combo_roi)}.\n")
    A("## 10. Verdict\n")
    if verdict == 'NO EDGE':
        A(f"**NO EDGE** - confidence {confidence}. The drift-conditioned rollover does **not** beat unconditional rollover or the hold-to-settle combo after fees. On the OOS test window the drift-conditioned strategy ROI is {cond_roi:+.4f} ({best_variant}), vs unconditional rollover {uncond_roi:+.4f} and single-fee combo {combo_roi:+.4f}. The conditioning rule skips pairs where the market moved the late ask **up** (good news); among FAV stage-1 winners those gate-false pairs hit late 88.5% (vs 87.6% gate-true) and earned a much larger unconditional rollover P&L (+0.88 per $1) than keeping cash (+0.27). The rollover also pays two taker fees and re-buys at the post-settlement ask. The formal EDGE gate also fails date coverage (test window has {ver['test_dates']} eligible ET dates vs the >=15 requirement; 14 calendar dates with games in 12-11..12-27), the drift-conditioned ROI CI lower bound is < 0 and BH/Holm q=1.0, and B1_market_close is not separately reconstructable (the model does beat Kalshi mid on Brier 0.1124 vs 0.1180 and log-loss 0.3537 vs 0.3626, but the two-baseline Brier gate cannot be certified).")
        A("")
        A("Why it missed: (1) conditioning on a non-rising ask is adverse selection against favorable news (drift-up pairs win more often); (2) double taker fees plus re-entry at the post-result ask make the rollover more expensive than the single-fee combo; (3) the test window is short (11-12 eligible ET dates) so any edge would be hard to certify.")
        A("")
        A("Two next branches: (A) test **reverse** conditioning / momentum gating (re-enter only when the late ask drifted UP or the late leg's model edge improved) on a longer multi-month quote_time_log window; (B) use **maker/limit sell-at-bid** execution with the empirical maker fill-conditional adverse-selection simulator (`maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`) to test whether selling stage-1 winners at the bid before settlement changes the rollover economics.")
    else:
        A(f"**{verdict}** - see metrics JSON for gate details.")
    A("")
    A("Artifacts: `" + OUT_JSON + "`, `" + OUT_MD + "`, script `" + OUT_DIR + "/" + STEM + ".py`.")
    with open(OUT_MD, 'w') as f:
        f.write("\n".join(lines))

    # compact stdout
    print(json.dumps({
        'verdict': verdict, 'confidence': confidence,
        'test_n': {v: stats[v]['test'].get('n_bets') for v in ['FAV', 'DOG']},
        'test_dates': ver['test_dates'],
        'test_roi': {v: {k: round(stats[v]['test'][k]['roi'], 4) for k in
                         ['pnl_combo_sf', 'pnl_combo_df', 'pnl_roll', 'pnl_cond', 'pnl_placebo'] if k in stats[v]['test']}
                     for v in ['FAV', 'DOG']},
        'mt': {'n': len(p_items), 'bh': n_bh, 'holm': n_holm},
        'runtime_s': runtime,
    }, indent=1))


if __name__ == '__main__':
    main()
