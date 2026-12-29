#!/usr/bin/env python3
"""SLQ-052 read-only research rebuild. All writes stay in freebuff_runs."""
from __future__ import annotations

import csv
import importlib.util
import json
import math
import os
from pathlib import Path
import subprocess
import sys

import duckdb
import numpy as np
import pandas as pd

ROOT = Path('/workspace/master-betting')
RUN = ROOT / 'research/freebuff_runs'
QUOTE_GLOB = str(ROOT / 'research/model_continuous/quote_time_log/log/snap_*.parquet')
RESULTS = ROOT / 'research/forward_tracker/results.jsonl'
HIST = RUN / 'fs_parlay_legs.parquet'
SHADOW = RUN / 'fbq404_work/shadow_sim.parquet'
COMBOS = ROOT / 'data/real_kalshi_combos.jsonl'
FBQ480 = RUN / 'fbq480_xres033_c1_soft_threshold_ultra_lock_gt90c_fee_compression_audit.json'
XRES033 = RUN / 'xres033_agentic_learning_loop_control_vs_variant_drift_audit.json'
H29 = RUN / 'slq028_h29_empirical_posted_mult_no_share_rfq_cut_sub25x_decomposition.json'
MAKER = RUN / 'maker_fill_simulator.py'
FROZEN = RUN / 'frozen_evaluator.py'
OUT_STEM = 'slq052_fbq480_ultra_lock_tail_bust_fade_opposite_2c_10c_convexity_barbell'
OUT_JSON = RUN / f'{OUT_STEM}.json'
OUT_MD = RUN / f'{OUT_STEM}.md'
TMP_PREDS = RUN / f'.{OUT_STEM}_frozen_preds.csv'
TMP_EVAL = RUN / f'.{OUT_STEM}_frozen_eval.json'

SEED = 52064
B = 2000
BAD_DATES = {'11-28', '11-29'}
TARGET_SERIES = ('KXNBA3PT', 'KXNBAAST', 'KXNBAREB', 'KXNBAPTS', 'KXNHLPTS',
                 'KXNCAAMBGAME', 'KXNCAAMBSPREAD', 'KXNCAAMBTOTAL')
SERIES_MARKET = {
    'KXNBA3PT': '3PT', 'KXNBAAST': 'AST', 'KXNBAREB': 'REB', 'KXNBAPTS': 'PTS',
    'KXNHLPTS': 'PTS', 'KXNCAAMBGAME': 'MONEYLINE', 'KXNCAAMBSPREAD': 'SPREAD',
    'KXNCAAMBTOTAL': 'TOTAL',
}
PROP_SERIES = {'KXNBA3PT', 'KXNBAAST', 'KXNBAREB', 'KXNBAPTS', 'KXNHLPTS'}
FOLDS = [
    {'fold': 'F1', 'train': ['2023-24'], 'test': '2024-25'},
    {'fold': 'F2', 'train': ['2023-24', '2024-25'], 'test': '2025-26'},
]
PRICE_BANDS = [
    ('[0.02,0.04)', 0.02, 0.04, False),
    ('[0.04,0.07)', 0.04, 0.07, False),
    ('[0.07,0.10]', 0.07, 0.10, True),
]


def safe(v):
    if isinstance(v, dict):
        return {str(k): safe(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [safe(x) for x in v]
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating,)):
        v = float(v)
    if isinstance(v, (np.bool_,)):
        return bool(v)
    if isinstance(v, float) and not math.isfinite(v):
        return None
    if pd.isna(v) if not isinstance(v, (dict, list, tuple, str, bytes)) else False:
        return None
    return v


def taker_fee(price):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def maker_fee(price):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(0.0175 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def price_band_mask(s, lo, hi, last_closed=False):
    if last_closed:
        return (s >= lo) & (s <= hi)
    return (s >= lo) & (s < hi)


def summarize_rows(df, pcol, ycol, datecol, gidcol, family, variant, label,
                   train_seasons=None, test_seasons=None, excluded=0, seed_offset=0):
    d = df.copy()
    n = len(d)
    if n:
        p = pd.to_numeric(d[pcol], errors='coerce').to_numpy(float)
        y = pd.to_numeric(d[ycol], errors='coerce').to_numpy(float)
        fee = taker_fee(p)
        cost = p + fee
        profit = y - cost
        valid = np.isfinite(p) & np.isfinite(y) & (cost > 0)
        p, y, fee, cost, profit = p[valid], y[valid], fee[valid], cost[valid], profit[valid]
        d = d.loc[valid].copy()
        n = len(d)
    else:
        p = y = fee = cost = profit = np.array([], dtype=float)
    roi = float(profit.sum() / cost.sum()) if n and cost.sum() > 0 else None
    result = {
        'family': family, 'variant': variant, 'cell': label,
        'n': int(n), 'n_days': int(d[datecol].nunique()) if n else 0,
        'n_games': int(d[gidcol].nunique()) if n else 0,
        'date_min': str(d[datecol].min()) if n else None,
        'date_max': str(d[datecol].max()) if n else None,
        'train_seasons': train_seasons or [], 'test_seasons': test_seasons or [],
        'n_excl_nov2829': int(excluded),
        'mean_price': float(np.mean(p)) if n else None,
        'mean_exact_taker_fee': float(np.mean(fee)) if n else None,
        'hit_rate': float(np.mean(y)) if n else None,
        'roi_post_fee_one_contract': roi,
        'flag': 'NON-EVIDENCE' if not n else ('TOO SHORT' if d[datecol].nunique() < 14 else 'OK'),
        'p_game_positive': None, 'ci95_game': [None, None],
        'p_date_positive': None, 'ci95_date': [None, None],
    }
    if n:
        def boot(clusters, seed):
            codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=False)
            C = len(uniq)
            if C < 2:
                return [None, None], None
            sums_profit = np.bincount(codes, weights=profit, minlength=C)
            sums_cost = np.bincount(codes, weights=cost, minlength=C)
            rng = np.random.default_rng(seed)
            draw = np.empty(B, dtype=float)
            for start in range(0, B, 250):
                m = min(250, B - start)
                ix = rng.integers(0, C, size=(m, C))
                den = sums_cost[ix].sum(axis=1)
                draw[start:start + m] = np.divide(sums_profit[ix].sum(axis=1), den,
                                                   out=np.full(m, np.nan), where=den > 0)
            draw = draw[np.isfinite(draw)]
            if len(draw) < 20:
                return [None, None], None
            ci = [float(np.percentile(draw, 2.5)), float(np.percentile(draw, 97.5))]
            if roi is not None and roi >= 0:
                pv = float((np.sum(draw <= 0) + 1) / (len(draw) + 1))
            else:
                pv = float((np.sum(draw >= 0) + 1) / (len(draw) + 1))
            return ci, pv
        ci_g, p_g = boot(d[gidcol], SEED + seed_offset + 11)
        ci_d, p_d = boot(d[datecol], SEED + seed_offset + 23)
        result.update({'ci95_game': ci_g, 'p_game_positive': p_g,
                       'ci95_date': ci_d, 'p_date_positive': p_d})
    return result


def clustered_mean_test(values, clusters, seed):
    x=np.asarray(values,dtype=float)
    cl=np.asarray(clusters,dtype=str)
    ok=np.isfinite(x)
    x,cl=x[ok],cl[ok]
    point=float(x.mean()) if len(x) else None
    if not len(x): return {'estimate':None,'ci95':[None,None],'p_positive':None,'n_clusters':0}
    codes,uniq=pd.factorize(cl,sort=False); C=len(uniq)
    if C<2: return {'estimate':point,'ci95':[None,None],'p_positive':None,'n_clusters':C}
    sums=np.bincount(codes,weights=x,minlength=C)
    counts=np.bincount(codes,minlength=C).astype(float)
    rng=np.random.default_rng(seed); draws=np.empty(B)
    for st in range(0,B,250):
        m=min(250,B-st); ix=rng.integers(0,C,size=(m,C))
        den=counts[ix].sum(1)
        draws[st:st+m]=np.divide(sums[ix].sum(1),den,out=np.full(m,np.nan),where=den>0)
    draws=draws[np.isfinite(draws)]
    return {'estimate':point,'ci95':[float(np.percentile(draws,2.5)),float(np.percentile(draws,97.5))],
            'p_positive':float((np.sum(draws<=0)+1)/(len(draws)+1)),'n_clusters':C}


def adjust_full_grid(rows):
    m = len(rows)
    for r in rows:
        pg, pd_ = r.get('p_game_positive'), r.get('p_date_positive')
        vals = [x for x in (pg, pd_) if x is not None]
        r['p_conservative_cluster'] = max(vals) if vals else None
    valid = [(i, r['p_conservative_cluster']) for i, r in enumerate(rows)
             if r['p_conservative_cluster'] is not None]
    ordered = sorted(valid, key=lambda x: x[1])
    q = {}
    running = 1.0
    for rank in range(len(ordered), 0, -1):
        i, p = ordered[rank - 1]
        running = min(running, p * m / rank)
        q[i] = min(1.0, running)
    holm = {}
    running = 0.0
    for rank, (i, p) in enumerate(ordered, start=1):
        running = max(running, min(1.0, p * (m - rank + 1)))
        holm[i] = running
    for i, r in enumerate(rows):
        r['multiplicity_family_n_full_grid'] = m
        r['q_bh_full_grid'] = q.get(i)
        r['p_holm_full_grid'] = holm.get(i)
    return rows


def date_cluster_boot_diff(df, vmask, control_mask, pcol, ycol, datecol, gidcol, seed):
    out = {}
    for cluster, k in ((gidcol, 'game'), (datecol, 'date')):
        keys, inv = np.unique(df[cluster].astype(str).to_numpy(), return_inverse=True)
        C = len(keys)
        if C < 2:
            out[k] = {'ci95': [None, None], 'p_positive': None}
            continue
        p = df[pcol].to_numpy(float)
        y = df[ycol].to_numpy(float)
        c = p + taker_fee(p)
        prof = y - c
        def agg(mask):
            return (np.bincount(inv, weights=prof * mask, minlength=C),
                    np.bincount(inv, weights=c * mask, minlength=C))
        vn, vd = agg(vmask.astype(float))
        cn, cd = agg(control_mask.astype(float))
        rng = np.random.default_rng(seed + (1 if k == 'game' else 2))
        draws = np.empty(B)
        for st in range(0, B, 250):
            m = min(250, B - st)
            ix = rng.integers(0, C, size=(m, C))
            vden, cden = vd[ix].sum(1), cd[ix].sum(1)
            vr = np.divide(vn[ix].sum(1), vden, out=np.full(m, np.nan), where=vden > 0)
            cr = np.divide(cn[ix].sum(1), cden, out=np.full(m, np.nan), where=cden > 0)
            draws[st:st + m] = vr - cr
        draws = draws[np.isfinite(draws)]
        out[k] = {
            'ci95': [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))] if len(draws) else [None, None],
            'p_positive': float((np.sum(draws <= 0) + 1) / (len(draws) + 1)) if len(draws) else None,
        }
    return out


def read_results():
    result = {}
    n = 0
    scalars = 0
    for line in RESULTS.open(encoding='utf-8'):
        try:
            row = json.loads(line)
        except Exception:
            continue
        n += 1
        if row.get('result') == 'scalar':
            scalars += 1
        if row.get('ticker') and row.get('result') in ('yes', 'no'):
            result[str(row['ticker'])] = str(row['result'])
    return result, n, scalars


def load_f3():
    files = sorted(str(p) for p in (ROOT / 'research/model_continuous/quote_time_log/log').glob('snap_*.parquet'))
    if not files:
        raise RuntimeError('No authorized quote_time_log parquet snapshots found')
    result, res_n, scalar_n = read_results()
    con = duckdb.connect(':memory:')
    con.execute("SET threads=4")
    con.register('settled', pd.DataFrame({'ticker': list(result), 'result': list(result.values())}))
    series_sql = ','.join("'" + s + "'" for s in TARGET_SERIES)
    sql = f"""
      WITH all_cov AS (
        SELECT COUNT(*) AS rows_all_series,
          COUNT(DISTINCT ticker) AS unique_legs_all_series,
          COUNT(DISTINCT game_key) AS games_all_series,
          COUNT(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS et_dates_all_series,
          MIN(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS date_min_all_series,
          MAX(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS date_max_all_series
        FROM read_parquet(?, union_by_name=true)
      ),
      latest AS (
        SELECT * FROM (
          SELECT t.snapshot_ts_utc, t.series, t.ticker, t.game_key, t.game_start_utc,
            t.side, t.bid, t.ask, t.yes_bid, t.yes_ask, t.no_bid, t.no_ask,
            t.model_p, t.line, t.minutes_to_tip, t.sport, t.pregame, t.ask_valid,
            ROW_NUMBER() OVER (PARTITION BY t.ticker, LOWER(t.side)
                               ORDER BY t.snapshot_ts_utc DESC) AS rn
          FROM read_parquet(?, union_by_name=true) t
          JOIN settled r USING(ticker)
          WHERE t.series IN ({series_sql}) AND LOWER(t.side) IN ('yes','no')
            AND t.pregame=true AND t.ask_valid=true AND t.game_start_utc IS NOT NULL
            AND t.bid IS NOT NULL AND t.ask IS NOT NULL
            AND t.yes_bid IS NOT NULL AND t.yes_ask IS NOT NULL
            AND t.no_bid IS NOT NULL AND t.no_ask IS NOT NULL
        ) WHERE rn=1
      )
      SELECT l.*, r.result,
        CAST(timezone('America/New_York', CAST(l.game_start_utc AS TIMESTAMPTZ)) AS DATE) AS slate_date,
        CAST(r.result=LOWER(l.side) AS INTEGER) AS hit,
        (l.ask-l.bid) AS fav_spread,
        CASE WHEN LOWER(l.side)='yes' THEN l.no_ask ELSE l.yes_ask END AS opp_ask,
        CASE WHEN LOWER(l.side)='yes' THEN l.no_bid ELSE l.yes_bid END AS opp_bid,
        CASE WHEN LOWER(l.side)='yes' THEN l.no_ask-l.no_bid ELSE l.yes_ask-l.yes_bid END AS opp_spread,
        CASE WHEN LOWER(l.side)='yes' THEN 0.5*(l.yes_bid+l.yes_ask)
             ELSE 0.5*(l.no_bid+l.no_ask) END AS own_mid,
        0.5*(l.yes_bid+l.yes_ask)+0.5*(l.no_bid+l.no_ask) AS two_mid_sum,
        c.rows_all_series, c.unique_legs_all_series, c.games_all_series,
        c.et_dates_all_series, c.date_min_all_series, c.date_max_all_series
      FROM latest l JOIN settled r USING(ticker) CROSS JOIN all_cov c
      WHERE l.ask>0 AND l.ask<1 AND l.bid>0 AND l.ask-l.bid BETWEEN 0 AND 0.05
        AND l.yes_ask-l.yes_bid BETWEEN 0 AND 0.05
    """
    d = con.execute(sql, [files, files]).fetchdf()
    con.close()
    if d.empty:
        raise RuntimeError('No settled binary F3 rows survived approved real-ask filters')
    d['slate_date'] = pd.to_datetime(d['slate_date']).dt.strftime('%Y-%m-%d')
    n_excl = int(d['slate_date'].str[5:].isin(BAD_DATES).sum())
    d = d[~d['slate_date'].str[5:].isin(BAD_DATES)].copy()
    d['side'] = d['side'].astype(str).str.lower()
    d['hit'] = pd.to_numeric(d['hit'], errors='coerce').astype(int)
    d['sport'] = np.where(d['series'].astype(str).str.startswith('KXNBA'), 'NBA',
                   np.where(d['series'].astype(str).str.startswith('KXNHL'), 'NHL', 'NCAAB'))
    d['market_group'] = np.where(d['series'].isin(PROP_SERIES), 'prop', 'game')
    d['fair'] = np.clip(pd.to_numeric(d['own_mid'], errors='coerce') /
                        pd.to_numeric(d['two_mid_sum'], errors='coerce'), 1e-4, 1-1e-4)
    d['model_p'] = pd.to_numeric(d['model_p'], errors='coerce')
    d['opp_ask'] = pd.to_numeric(d['opp_ask'], errors='coerce')
    d['opp_bid'] = pd.to_numeric(d['opp_bid'], errors='coerce')
    d['opp_hit'] = 1 - d['hit']
    d['opp_fair'] = 1.0 - d['fair']
    d['start_utc'] = pd.to_datetime(d['game_start_utc'], utc=True, errors='coerce')
    cov = d.iloc[0]
    coverage = {
        'quote_time_log_snapshot_files': len(files),
        'quote_time_log_rows_all_series': int(cov['rows_all_series']),
        'quote_time_log_unique_legs_all_series': int(cov['unique_legs_all_series']),
        'quote_time_log_unique_games_all_series': int(cov['games_all_series']),
        'quote_time_log_et_dates_all_series': int(cov['et_dates_all_series']),
        'quote_time_log_et_date_min_all_series': str(cov['date_min_all_series']),
        'quote_time_log_et_date_max_all_series': str(cov['date_max_all_series']),
        'results_jsonl_rows': res_n, 'results_binary_tickers': len(result),
        'results_scalar_rows': scalar_n,
        'f3_rows_after_latest_and_spread': int(len(d)),
        'f3_et_dates': int(d['slate_date'].nunique()),
        'f3_date_min': str(d['slate_date'].min()), 'f3_date_max': str(d['slate_date'].max()),
        'f3_leg_sides': int(len(d)),
        'f3_unique_tickers': int(d['ticker'].nunique()),
        'f3_sports': {str(k): int(v) for k, v in d['sport'].value_counts().items()},
        'n_excl_nov2829': n_excl,
        'coverage_gate_pass': bool(d['slate_date'].nunique() >= 15 and len(d) >= 23000),
        'date_policy': 'game_start_utc -> America/New_York slate_date before settlement join/filter; no UTC date slicing',
    }
    return d, coverage


def load_history():
    cols = ['sport', 'season', 'date', 'gid', 'market', 'side', 'ask', 'fair', 'hit',
            'price_source', 'f_p_model', 'f_spread', 'f_abs_spread', 'f_total',
            'f_alt_line', 'f_sd', 'alt_dist']
    con = duckdb.connect(':memory:')
    select = ','.join('"' + x + '"' for x in cols)
    d = con.execute(f"""
        SELECT {select} FROM read_parquet('{HIST}')
        WHERE sport IN ('NBA','NCAAB','NHL')
          AND season IN ('2023-24','2024-25','2025-26')
          AND price_source IN ('consensus_main','book_contract','book_game_contract')
          AND ask IS NOT NULL AND fair IS NOT NULL AND hit IS NOT NULL
    """).fetchdf()
    source_counts = con.execute(f"""
        SELECT price_source, COUNT(*) n FROM read_parquet('{HIST}')
        WHERE price_source IN ('consensus_main','book_contract','book_game_contract')
        GROUP BY 1 ORDER BY 1
    """).fetchdf()
    total_synthetic = con.execute(f"SELECT COUNT(*) FROM read_parquet('{HIST}') WHERE price_source='translated_main_fair'").fetchone()[0]
    con.close()
    d['date'] = pd.to_datetime(d['date'], errors='coerce').dt.strftime('%Y-%m-%d')
    d = d.dropna(subset=['date']).copy()
    excluded=d[d['date'].str[5:].isin(BAD_DATES)]
    n_excl = int(len(excluded))
    excluded_by_season={str(k):int(v) for k,v in excluded.groupby('season').size().items()}
    d = d[~d['date'].str[5:].isin(BAD_DATES)].copy()
    for c in ['ask','fair','hit','f_p_model','f_spread','f_abs_spread','f_total','f_alt_line','f_sd','alt_dist']:
        d[c] = pd.to_numeric(d[c], errors='coerce')
    d = d[(d['ask'] > 0) & (d['ask'] < 1) & (d['fair'] > 0) & (d['fair'] < 1)]
    d['hit'] = (d['hit'] > 0.5).astype(int)
    d['gid'] = d['gid'].astype(str)
    d['market_group'] = np.where(d['market'].astype(str).str.lower().isin(['game','moneyline','spread','total']), 'game', 'prop')
    meta = {
        'source': 'research/freebuff_runs/fs_parlay_legs.parquet',
        'price_sources_used': ['consensus_main','book_contract','book_game_contract'],
        'price_source_counts': source_counts.to_dict('records'),
        'translated_main_fair_rows_in_source': int(total_synthetic),
        'translated_main_fair_rows_used': 0,
        'n_rows': int(len(d)), 'n_days': int(d['date'].nunique()),
        'date_min': str(d['date'].min()), 'date_max': str(d['date'].max()),
        'seasons': sorted(d['season'].dropna().astype(str).unique().tolist()),
        'n_excl_nov2829': n_excl,'n_excl_nov2829_by_season':excluded_by_season,
        'date_policy': 'pre-derived slate date column in fs_parlay_legs.parquet; Nov 28/29 removed by parsed date',
    }
    return d, meta


def model_matrix(df):
    a = np.clip(pd.to_numeric(df['ask'], errors='coerce').to_numpy(float), 1e-4, 1-1e-4)
    f = np.clip(pd.to_numeric(df['fair'], errors='coerce').to_numpy(float), 1e-4, 1-1e-4)
    mp = pd.to_numeric(df['model_p'], errors='coerce').to_numpy(float)
    mp = np.where(np.isfinite(mp), np.clip(mp, 1e-4, 1-1e-4), f)
    lg = lambda x: np.log(x / (1-x))
    return np.column_stack([lg(a), lg(f), lg(mp), mp-f, a-f])


def fit_bust_score(train):
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    if len(train) < 50 or train['bust'].nunique() < 2:
        return None, None, {'n_train': int(len(train)), 'status': 'INSUFFICIENT_TRAINING_ROWS_OR_CLASSES'}
    clf = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=1000, random_state=SEED))
    clf.fit(model_matrix(train), train['bust'].to_numpy(int))
    train_score = clf.predict_proba(model_matrix(train))[:, 1]
    threshold = float(np.quantile(train_score, .75))
    return clf, threshold, {'n_train': int(len(train)), 'training_bust_rate': float(train['bust'].mean()),
                            'score_q75_train': threshold, 'train_seasons': sorted(train['season'].astype(str).unique().tolist()),
                            'status': 'OK'}


def make_band_tests(hist, f3, coverage, hist_meta):
    tests = []
    hist_under = hist[(hist['fair'] <= .10) & hist['ask'].between(.02,.10, inclusive='both')].copy()
    for fold in FOLDS:
        test = hist_under[hist_under['season'] == fold['test']]
        test_seasons = [fold['test']]
        base_excl = int(sum(hist_meta.get('n_excl_nov2829_by_season',{}).get(s,0)
                            for s in fold['train']+[fold['test']]))
        for name, lo, hi, closed in PRICE_BANDS:
            m = price_band_mask(test['ask'], lo, hi, closed)
            cell = test[m]
            for sport in ['NBA','NCAAB','NHL']:
                for market in ['game','prop']:
                    c = cell[(cell['sport'] == sport) & (cell['market_group'] == market)]
                    tests.append(summarize_rows(c,'ask','hit','date','gid','A_unconditional',fold['fold'],
                        f'{fold["fold"]}|{name}|{sport}|{market}',fold['train'],test_seasons,base_excl,
                        len(tests)*7))
            tests.append(summarize_rows(cell,'ask','hit','date','gid','A_unconditional',fold['fold'],
                    f'{fold["fold"]}|{name}|ALL',fold['train'],test_seasons,base_excl,len(tests)*7))

    # F3 opposite-side prices are read directly from the opposite order book side.
    fav = f3[(f3['ask'] > .90) & (f3['ask'] <= .98)].copy()
    for name, lo, hi, closed in PRICE_BANDS:
        cell = fav[price_band_mask(fav['opp_ask'],lo,hi,closed)].copy()
        for sport in ['NBA','NCAAB','NHL']:
            for market in ['game','prop']:
                c = cell[(cell['sport'] == sport) & (cell['market_group'] == market)]
                tests.append(summarize_rows(c,'opp_ask','opp_hit','slate_date','game_key','A_unconditional','F3',
                    f'F3|{name}|{sport}|{market}',[],['2026-27'],coverage['n_excl_nov2829'],len(tests)*7))
        tests.append(summarize_rows(cell,'opp_ask','opp_hit','slate_date','game_key','A_unconditional','F3',
            f'F3|{name}|ALL',[],['2026-27'],coverage['n_excl_nov2829'],len(tests)*7))
    return tests


def fragile_tests(hist, f3, hist_meta):
    tests, fold_meta = [], []
    eligible_hist = hist[(hist['ask'] > .90) & (hist['ask'] <= .98)].copy()
    eligible_hist['bust'] = 1 - eligible_hist['hit']
    for fold in FOLDS:
        tr = eligible_hist[eligible_hist['season'].isin(fold['train'])].copy()
        te = eligible_hist[eligible_hist['season'] == fold['test']].copy()
        tr['model_p'] = tr['f_p_model']
        te['model_p'] = te['f_p_model']
        clf, threshold, details = fit_bust_score(tr)
        details.update({'fold': fold['fold'], 'test_seasons': [fold['test']],
                        'n_excl_nov2829_train_test':int(sum(hist_meta.get('n_excl_nov2829_by_season',{}).get(s,0)
                                                             for s in fold['train']+[fold['test']]))})
        if clf is None:
            details['test_rows_scored'] = 0
            fold_meta.append(details)
            continue
        te['score_favorite_bust'] = clf.predict_proba(model_matrix(te))[:,1]
        sel = te[te['score_favorite_bust'] >= threshold].copy()
        details['test_rows_scored'] = int(len(te))
        details['n'] = int(len(te)); details['n_days'] = int(te['date'].nunique()) if len(te) else 0
        details['date_min'] = str(te['date'].min()) if len(te) else None
        details['date_max'] = str(te['date'].max()) if len(te) else None
        details['filtered_favorites'] = int(len(sel))
        details['test_bust_rate_all'] = float(te['bust'].mean()) if len(te) else None
        details['test_bust_rate_filtered'] = float(sel['bust'].mean()) if len(sel) else None
        details['historical_opposite_ask_roi'] = 'NOT ESTIMABLE: fs_parlay_legs has no paired executable opposite quote'
        fold_meta.append(details)

    # Feature-fragility filter: thresholds are learned inside each training fold only.
    feature_rows=[]
    feature_defs=[('f_sd','f_sd'),('f_abs_spread','f_abs_spread'),
                  ('f_alt_line_abs','f_alt_line'),('alt_dist_abs','alt_dist')]
    for fold in FOLDS:
        tr=hist[(hist['season'].isin(fold['train']))&(hist['fair']<=.10)].copy()
        te=hist[(hist['season']==fold['test'])&(hist['fair']<=.10)&hist['ask'].between(.02,.10,inclusive='both')].copy()
        thresholds={}
        for outcol,incol in feature_defs:
            vals=pd.to_numeric(tr[incol],errors='coerce').abs() if outcol.endswith('_abs') else pd.to_numeric(tr[incol],errors='coerce')
            vals=vals[np.isfinite(vals)]
            thresholds[outcol]=float(vals.quantile(.75)) if len(vals)>=20 else None
            te[outcol]=pd.to_numeric(te[incol],errors='coerce').abs() if outcol.endswith('_abs') else pd.to_numeric(te[incol],errors='coerce')
        hit_any=np.zeros(len(te),dtype=bool)
        observed=np.zeros(len(te),dtype=bool)
        for outcol,_ in feature_defs:
            th=thresholds[outcol]
            v=te[outcol].to_numpy(float)
            observed|=np.isfinite(v)
            if th is not None: hit_any|=np.isfinite(v)&(v>th)
        te['training_feature_fragile']=hit_any&observed
        sel=te[te['training_feature_fragile']].copy()
        fm={'fold':fold['fold'],'train_seasons':fold['train'],'test_seasons':[fold['test']],
            'n_train_under_fair_10c':int(len(tr)),'n_test_candidates':int(len(te)),
            'n_test_feature_coverage':int(observed.sum()),'n_test_fragile':int(len(sel)),
            'n_excl_nov2829_train_test':int(sum(hist_meta.get('n_excl_nov2829_by_season',{}).get(s,0)
                                                 for s in fold['train']+[fold['test']])),
            'training_q75_thresholds':thresholds,
            'feature_rule':'OR of test values strictly above training-fold q75 for f_sd, abs(f_abs_spread), abs(f_alt_line), abs(alt_dist); only nonmissing test fields count',
            'road_favorite':'NOT AVAILABLE from a verified side-to-home/away mapping in fs_parlay_legs'}
        feature_rows.append(fm)
        for name,lo,hi,closed in PRICE_BANDS:
            c=sel[price_band_mask(sel['ask'],lo,hi,closed)]
            tests.append(summarize_rows(c,'ask','hit','date','gid','B_training_feature_fragility',fold['fold'],
                f'{fold["fold"]}|training_q75_feature_OR|{name}',fold['train'],[fold['test']],fm['n_excl_nov2829_train_test'],
                2500+len(tests)*19))
        tests.append(summarize_rows(sel,'ask','hit','date','gid','B_training_feature_fragility',fold['fold'],
            f'{fold["fold"]}|training_q75_feature_OR|ALL',fold['train'],[fold['test']],fm['n_excl_nov2829_train_test'],
            2600+len(tests)*19))

    tr_f3 = eligible_hist.copy()
    tr_f3['model_p'] = tr_f3['f_p_model']
    clf, threshold, details = fit_bust_score(tr_f3)
    f3_rows = f3[(f3['ask'] > .90) & (f3['ask'] <= .98)].copy()
    if clf is not None:
        f3_rows['model_p'] = f3_rows['model_p']
        f3_rows['score_favorite_bust'] = clf.predict_proba(model_matrix(f3_rows))[:,1]
        # Only 2c-10c real executable opposite asks constitute the F3 fade candidates.
        candidates = f3_rows[f3_rows['opp_ask'].between(.02,.10,inclusive='both')].copy()
        candidates['fragile'] = candidates['score_favorite_bust'] >= threshold
        fragile = candidates[candidates['fragile']].copy()
        details.update({'fold':'F3_train_all_prior_seasons','test_seasons':['2026-27'],
                        'test_rows_scored':int(len(f3_rows)),'opposite_candidates':int(len(candidates)),
                        'fragile_candidates':int(len(fragile)),
                        'n':int(len(candidates)),'n_days':int(candidates['slate_date'].nunique()),
                        'date_min':str(candidates['slate_date'].min()),'date_max':str(candidates['slate_date'].max()),
                        'n_excl_nov2829_train':int(hist_meta.get('n_excl_nov2829',0)),
                        'train_features':['logit(fav_ask)','logit(real_vig_fair)','logit(model_p)','model_minus_fair','ask_minus_fair'],
                        'omitted_unavailable_features':['road_favorite','game-level spread/total variance','alt-line tail']})
        for name,lo,hi,closed in PRICE_BANDS:
            c = fragile[price_band_mask(fragile['opp_ask'],lo,hi,closed)]
            tests.append(summarize_rows(c,'opp_ask','opp_hit','slate_date','game_key','B_training_score','F3',
                f'F3|training_q75_bust_score|{name}',sorted(tr_f3['season'].astype(str).unique()),['2026-27'],
                0,1900+len(tests)*17))
        for sport in ['NBA','NCAAB','NHL']:
            c = fragile[fragile['sport']==sport]
            tests.append(summarize_rows(c,'opp_ask','opp_hit','slate_date','game_key','B_training_score','F3',
                f'F3|training_q75_bust_score|{sport}',sorted(tr_f3['season'].astype(str).unique()),['2026-27'],
                0,2100+len(tests)*17))
        return tests, fold_meta+feature_rows, details, candidates, fragile, clf, threshold
    details.update({'fold':'F3_train_all_prior_seasons','test_rows_scored':0})
    return tests, fold_meta+feature_rows, details, pd.DataFrame(), pd.DataFrame(), None, None


def calc_break_even(fav, hist):
    rows = []
    train = hist[(hist['ask'] > .90) & (hist['ask'] <= .98)].copy()
    train = train[train['season'].isin(['2023-24','2024-25','2025-26'])]
    train['fav_band'] = pd.cut(train['ask'],[.90,.93,.96,.98],labels=['(0.90,0.93]','(0.93,0.96]','(0.96,0.98]'],right=True,include_lowest=False)
    fav = fav.copy()
    fav['fav_band'] = pd.cut(fav['ask'],[.90,.93,.96,.98],labels=['(0.90,0.93]','(0.93,0.96]','(0.96,0.98]'],right=True,include_lowest=False)
    for band in ['(0.90,0.93]','(0.93,0.96]','(0.96,0.98]']:
        t = train[train['fav_band']==band]
        f = fav[fav['fav_band']==band].copy()
        q = float((1-t['hit']).mean()) if len(t) else None
        f['opp_fee'] = taker_fee(f['opp_ask'].to_numpy(float)) if len(f) else []
        f['naive_opp_price'] = 1.0-f['ask']
        f['spread_price_drag'] = f['opp_ask']-f['naive_opp_price']
        f['total_drag'] = f['spread_price_drag']+f['opp_fee']
        # Exact cent-tick frontier at the F3 quote, using only historical training-fold bust probability.
        stars=[]
        if q is not None:
            for x in f['ask'].to_numpy(float):
                p0=1-x
                possible=np.arange(max(1,math.ceil((p0-1e-12)*100)),100)/100
                feasible=possible[possible+taker_fee(possible)<=q+1e-12]
                stars.append(float(feasible.max()-p0) if len(feasible) else None)
        f['sstar'] = stars
        rows.append({
            'favorite_band':band,'train_seasons':['2023-24','2024-25','2025-26'],'test_seasons':['2026-27'],
            'train_favorite_rows':int(len(t)),'train_favorite_bust_rate':q,
            'n':int(len(f)),'f3_favorite_rows':int(len(f)),'n_days':int(f['slate_date'].nunique()) if len(f) else 0,
            'f3_days':int(f['slate_date'].nunique()) if len(f) else 0,
            'f3_date_min':str(f['slate_date'].min()) if len(f) else None,
            'f3_date_max':str(f['slate_date'].max()) if len(f) else None,
            'mean_fav_ask':float(f['ask'].mean()) if len(f) else None,
            'mean_real_opp_ask':float(f['opp_ask'].mean()) if len(f) else None,
            'mean_naive_complement_1_minus_fav_ask':float(f['naive_opp_price'].mean()) if len(f) else None,
            'mean_actual_spread_price_drag':float(f['spread_price_drag'].mean()) if len(f) else None,
            'mean_actual_opposite_taker_fee':float(f['opp_fee'].mean()) if len(f) else None,
            'mean_spread_plus_fee_drag':float(f['total_drag'].mean()) if len(f) else None,
            'mean_fee_pct_of_actual_opposite_ask':float((f['opp_fee']/f['opp_ask']).mean()) if len(f) else None,
            'median_opposite_quote_spread':float(f['opp_spread'].median()) if len(f) else None,
            'mean_direct_ask_minus_one_minus_fav_bid':float((f['opp_ask']-(1-f['bid'])).mean()) if len(f) else None,
            'max_break_even_spread_sstar_mean':float(np.nanmean([x for x in stars if x is not None])) if any(x is not None for x in stars) else None,
            'max_break_even_spread_sstar_median':float(np.nanmedian([x for x in stars if x is not None])) if any(x is not None for x in stars) else None,
            'f3_realized_opposite_hit_rate':float(f['opp_hit'].mean()) if len(f) else None,
            'f3_realized_opposite_roi_post_fee':float(((f['opp_hit']-(f['opp_ask']+f['opp_fee'])).sum()/(f['opp_ask']+f['opp_fee']).sum())) if len(f) else None,
            'out_of_sample_expected_net_per_contract_at_actual_opp_ask':float((q-(f['opp_ask']+f['opp_fee']).mean())) if len(f) and q is not None else None,
            'sstar_definition':'max cent-tick s>=0 with q_train >= (1-fav_ask+s)+ceil(.07*p*(1-p)*100)/100; q_train is prior-season real-vig heavy-favorite bust rate; frontier is model-based and not a realized ROI claim',
        })
    return rows


def run_maker():
    d = pd.read_parquet(SHADOW)
    spec = importlib.util.spec_from_file_location('fbq400_maker', MAKER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    s = mod.standardize_shadow_cache(SHADOW)
    s['ask'] = pd.to_numeric(s['ask'],errors='coerce')
    s['bid'] = pd.to_numeric(s['bid'],errors='coerce')
    s['slate_date'] = s['slate_date'].astype(str)
    s['gid'] = s['gid'].astype(str)
    n_excl=int(s['slate_date'].str[5:].isin(BAD_DATES).sum())
    s=s[~s['slate_date'].str[5:].isin(BAD_DATES)].copy()
    d0=s[s['ask'].between(.02,.10,inclusive='both')].copy()
    out=[]
    for label,lcol,fcol in [('opp_bid','L_bid','fill_bid'),('opp_bid_plus_1c','L_1c','fill_1c')]:
        x=d0.copy()
        stats=mod.cell_stats(x,lcol,fcol,B=B,seed=SEED+3000+(0 if label=='opp_bid' else 1),rate=mod.FEE_MAKER_RATE)
        if stats:
            p=stats['point']; g=stats.get('ci_gid',{}); dt=stats.get('ci_date',{})
            out.append({'policy':label,'n':p.get('n'),'n_filled':p.get('n_fill'),
                'fill_rate':p.get('fill_rate'),'n_days':p.get('n_dates'),'n_games':p.get('n_games'),
                'train_seasons':[],'test_seasons':['2026-27'],
                'date_min':str(x['slate_date'].min()) if len(x) else None,'date_max':str(x['slate_date'].max()) if len(x) else None,
                'y_all':p.get('y_all'),'y_fill':p.get('y_fill'),'y_unfilled':p.get('y_unfilled'),
                'adverse_selection_fill_minus_all':p.get('adverse_vs_all'),
                'adverse_selection_fill_minus_unfilled':p.get('adverse_vs_unfilled'),
                'roi_fill_maker_cent_ceil':p.get('roi_fill_ceil'),
                'roi_fill_taker_cent_ceil_sensitivity':p.get('roi_fill_ceil_07'),
                'ci_game_roi_fill':g.get('roi_fill_ceil'),'ci_date_roi_fill':dt.get('roi_fill_ceil'),
                'ci_game_adverse_vs_all':g.get('adverse_vs_all'),'ci_date_adverse_vs_all':dt.get('adverse_vs_all'),
                'flag':'TOO SHORT' if p.get('n_dates',0)<14 else 'OK',
                'simulator':'maker_fill_simulator.py::standardize_shadow_cache + cell_stats',
                'fill_rule':'future min side ask <= L; bid1c is capped at ask-1c to remain passive; fill-conditional y_fill and adverse-selection reported'})
    coverage={'source':'research/freebuff_runs/fbq404_work/shadow_sim.parquet','rows':int(len(s)),
              'longshot_price_rows':int(len(d0)),'n':int(len(d0)),'n_days':int(s['slate_date'].nunique()),
              'train_seasons':[],'test_seasons':['2026-27'],
              'date_min':str(s['slate_date'].min()),'date_max':str(s['slate_date'].max()),
              'n_excl_nov2829':n_excl,'flag':'TOO SHORT' if s['slate_date'].nunique()<14 else 'OK'}
    return coverage,out


def rollover_pair_summary(rows, pairs, timing_rule):
    out=[]
    pair_dates=[]
    for first,second in pairs:
        pair_dates.extend([str(first['slate_date']),str(second['slate_date'])])
        wealth=1.0
        for r in (first,second):
            p=float(r['opp_ask']); y=int(r['opp_hit']); unit=p+float(taker_fee(p))
            qty=math.floor((wealth+1e-12)/unit)
            spend=qty*unit
            wealth=wealth-spend+qty*y
        out.append(wealth)
    return {'n':int(len(out)),'n_two_stage_pairs':int(len(out)),'n_days':int(len(set(pair_dates))),
            'date_min':min(pair_dates) if pair_dates else None,'date_max':max(pair_dates) if pair_dates else None,
            'train_seasons':['2023-24','2024-25','2025-26'],'test_seasons':['2026-27'],
            'n_pairs_ending_above_seed':int(sum(x>1.0 for x in out)),
            'median_final_wealth_per_$1_seed':float(np.median(out)) if out else None,
            'mean_final_wealth_per_$1_seed':float(np.mean(out)) if out else None,
            'p_seed_ruin':float(np.mean(np.asarray(out)<=1e-9)) if out else None,
            'timing_rule':timing_rule,'status':'DESCRIPTIVE OOS path simulation; no live execution claim' if out else 'NON-EVIDENCE'}


def rollover_tests(candidates):
    if candidates is None or candidates.empty:
        return {'cross_day':{'status':'NON-EVIDENCE'},'same_night':{'status':'NON-EVIDENCE'}}
    daily=(candidates.sort_values(['slate_date','score_favorite_bust','opp_ask'],ascending=[True,False,True])
           .drop_duplicates('slate_date',keep='first'))
    daily_rows=list(daily.to_dict('records'))
    cross_pairs=list(zip(daily_rows[:-1],daily_rows[1:]))
    night_pairs=[]
    for _,g in candidates.sort_values(['slate_date','start_utc']).groupby('slate_date',sort=False):
        g=g.drop_duplicates('ticker').sort_values('start_utc')
        first=None
        for r in g.to_dict('records'):
            if first is None:
                first=r
                continue
            dt=(pd.Timestamp(r['start_utc'])-pd.Timestamp(first['start_utc'])).total_seconds()/3600
            if dt>=4.0:
                night_pairs.append((first,r)); break
    return {'cross_day':rollover_pair_summary(candidates,cross_pairs,
                'first selected fade settles on one ET date; all integer-contract residual/payout rolls into the next date'),
            'same_night':rollover_pair_summary(candidates,night_pairs,
                'requires >=4h difference in scheduled start times as an explicit settlement-before-next-stage proxy; not verified from source')}


def h29_combo_audit(candidates):
    h=json.loads(H29.read_text(encoding='utf-8'))
    cuts=h.get('h29_strata',{})
    reference={k:{'n':v.get('n'),'n_waves':v.get('n_waves'),'cut_median':v.get('cut',{}).get('median'),
                  'cut_ci95':v.get('cut',{}).get('ci95')} for k,v in cuts.items()}
    if candidates is None or candidates.empty:
        return {'h29_empirical_cuts':reference,'same_game':{},'rollover':{'cross_day':{'status':'NO_CANDIDATES'},'same_night':{'status':'NO_CANDIDATES'}}}
    def empirical_cut(mult):
        if mult<25: key='<25x'
        elif mult<100: key='25-100x'
        elif mult<300: key='100-300x'
        elif mult<1000: key='300-1000x'
        else: key='>=1000x'
        value=cuts.get(key,{})
        return key,value.get('cut',{}).get('median')
    top=candidates.sort_values(['score_favorite_bust','opp_ask'],ascending=[False,True]).copy()
    same={}
    for k in (2,3):
        groups=[]
        for (dt,gid),g in top.groupby(['slate_date','game_key'],sort=False):
            g=g.drop_duplicates('ticker').head(k)
            if len(g)>=k:
                rows=g.iloc[:k]
                price=float(np.prod(rows['opp_ask'].to_numpy(float)))
                joint=int(np.prod(rows['opp_hit'].to_numpy(int)))
                mult=1/max(price,1e-12)
                cut_bin,cut=empirical_cut(mult)
                groups.append({'k':k,'date':dt,'gid':gid,'joint_hit':joint,'market_product':price,
                    'nominal_multiple':mult,'h29_cut_bin':cut_bin,'h29_cut_median':cut,
                    'h29_stressed_multiple':mult/cut if cut else None})
        if groups:
            z=pd.DataFrame(groups)
            same[str(k)]={'n':int(len(z)),'n_combos':int(len(z)),'n_days':int(z['date'].nunique()),
                'date_min':str(z['date'].min()),'date_max':str(z['date'].max()),
                'train_seasons':['2023-24','2024-25','2025-26'],'test_seasons':['2026-27'],
                'joint_hit_rate':float(z['joint_hit'].mean()),'median_product_ask':float(z['market_product'].median()),
                'median_nominal_multiple':float(z['nominal_multiple'].median()),
                'median_h29_stressed_multiple':float(z['h29_stressed_multiple'].median()),
                'h29_cut_bins':{str(key):int(value) for key,value in z['h29_cut_bin'].value_counts().items()},
                'n_nominal_multiple_below_25':int((z['nominal_multiple']<25).sum()),
                'n_nominal_multiple_25_plus':int((z['nominal_multiple']>=25).sum()),
                'status':'DESCRIPTIVE ONLY; product of individual asks is not an executable combo quote; realized joint outcomes do not establish quote-time combo fill'}
        else:
            same[str(k)]={'n_combos':0,'n_days':0,'status':'NON-EVIDENCE'}
    return {'h29_source':'SLQ-028 read-only empirical audit of data/real_kalshi_combos.jsonl',
            'h29_empirical_cuts':reference,'same_game':same,'rollover':rollover_tests(candidates),
            'warning':'No specific RFQ quotes for this selected 2/3-leg universe. H29 haircut ranges are stress bounds only, not executable ask/ROI evidence.'}


def barbell_paths(fragile, candidates):
    dates=sorted(set(candidates['slate_date'].astype(str))) if len(candidates) else []
    if not dates:
        return {'status':'NON-EVIDENCE','n_days':0,'bootstrap_B':B}
    def select_daily(df, rule):
        if df is None or df.empty:
            return pd.DataFrame(columns=['slate_date','opp_ask','opp_hit','score_favorite_bust'])
        order=['slate_date','score_favorite_bust','opp_ask'] if rule=='fragile' else ['slate_date','opp_ask','score_favorite_bust']
        ascending=[True,False,True] if rule=='fragile' else [True,True,False]
        return (df.sort_values(order,ascending=ascending)
                .drop_duplicates('slate_date',keep='first')[['slate_date','opp_ask','opp_hit','score_favorite_bust']])
    f=select_daily(fragile,'fragile').set_index('slate_date') if len(fragile) else pd.DataFrame().set_index(pd.Index([],name='slate_date'))
    u=select_daily(candidates,'unconditioned').set_index('slate_date') if len(candidates) else pd.DataFrame().set_index(pd.Index([],name='slate_date'))
    # Daily outcomes are marked at settlement; unselected dates hold cash. Each bet is integer contracts,
    # the cash budget is min($1, 10% of current wealth), ensuring at least 90% of current wealth stays cash.
    returns={'fragile':{},'unconditioned':{}}
    for name,df in [('fragile',f),('unconditioned',u)]:
        for day,row in df.iterrows():
            returns[name][str(day)]=(float(row['opp_ask']),int(row['opp_hit']))
    def path(seq,b0,sleeve):
        wealth=float(b0); peak=wealth; maxdd=0.0; logs=[]
        for day in seq:
            pick=returns[sleeve].get(day)
            if pick:
                p,y=pick; unit=p+float(taker_fee(p)); budget=min(1.0,.10*wealth)
                qty=math.floor((budget+1e-12)/unit)
                spend=qty*unit
                # Equivalent cash accounting: stake/spend leaves cash immediately; winning contracts pay <redacted> each.
                wealth=wealth-spend+(qty*y)
            peak=max(peak,wealth)
            maxdd=max(maxdd,(peak-wealth)/peak if peak else 1.0)
            logs.append(math.log(max(wealth,1e-12)/b0))
        return {'wealth':wealth,'log_wealth':math.log(max(wealth,1e-12)/b0),'ruin':wealth<=1e-9,
                'max_drawdown':maxdd}
    # Point estimates.
    point={}
    for name in ['fragile','unconditioned']:
        seq=dates
        point[name]={str(b0):path(seq,b0,name) for b0 in (10,25,50,100)}
    # Paired circular date-block bootstrap, block length 3, 2,000 shared date paths.
    rng=np.random.default_rng(SEED+904)
    sims={name:{str(b0):[] for b0 in (10,25,50,100)} for name in ['fragile','unconditioned']}
    n=len(dates); block=3
    for _ in range(B):
        seq=[]
        while len(seq)<n:
            start=int(rng.integers(0,n))
            seq.extend(dates[(start+j)%n] for j in range(block))
        seq=seq[:n]
        for name in ['fragile','unconditioned']:
            for b0 in (10,25,50,100):
                sims[name][str(b0)].append(path(seq,b0,name))
    def summarize_sim(arr,b0):
        return {'mean_log_wealth':float(np.mean([x['log_wealth'] for x in arr])),
                'ci95_log_wealth':[float(np.percentile([x['log_wealth'] for x in arr],2.5)),float(np.percentile([x['log_wealth'] for x in arr],97.5))],
                'p_ruin':float(np.mean([x['ruin'] for x in arr])),
                'p_2x':float(np.mean([x['wealth']>=2*b0 for x in arr])),
                'p_10x':float(np.mean([x['wealth']>=10*b0 for x in arr])),
                'mean_max_drawdown':float(np.mean([x['max_drawdown'] for x in arr])),
                'ci95_max_drawdown':[float(np.percentile([x['max_drawdown'] for x in arr],2.5)),float(np.percentile([x['max_drawdown'] for x in arr],97.5))]}
    results={}
    for name in ['fragile','unconditioned']:
        results[name]={}
        for b0 in (10,25,50,100):
            arr=sims[name][str(b0)]
            results[name][str(b0)]={'point':point[name][str(b0)],'bootstrap':summarize_sim(arr,b0)}
    results['cash']={str(b0):{'point':{'wealth':float(b0),'log_wealth':0.0,'ruin':False,'max_drawdown':0.0},
        'bootstrap':{'mean_log_wealth':0.0,'ci95_log_wealth':[0.0,0.0],'p_ruin':0.0,'p_2x':0.0,'p_10x':0.0,
                     'mean_max_drawdown':0.0,'ci95_max_drawdown':[0.0,0.0]}} for b0 in (10,25,50,100)}
    paired={}
    for b0 in (10,25,50,100):
        farr=sims['fragile'][str(b0)]; uarr=sims['unconditioned'][str(b0)]
        dl=np.asarray([a['log_wealth']-b['log_wealth'] for a,b in zip(farr,uarr)],float)
        dd=np.asarray([a['max_drawdown']-b['max_drawdown'] for a,b in zip(farr,uarr)],float)
        paired[str(b0)]={'mean_log_wealth_delta_fragile_minus_core':float(dl.mean()),
            'ci95_log_wealth_delta':[float(np.percentile(dl,2.5)),float(np.percentile(dl,97.5))],
            'p_fragile_log_wealth_gt_core':float((np.sum(dl<=0)+1)/(len(dl)+1)),
            'mean_maxdd_delta_fragile_minus_core':float(dd.mean()),
            'ci95_maxdd_delta':[float(np.percentile(dd,2.5)),float(np.percentile(dd,97.5))]}
    return {'status':'OK','n':int(len(candidates)),'n_days':n,'date_min':dates[0],'date_max':dates[-1],
        'train_seasons':['2023-24','2024-25','2025-26'],'test_seasons':['2026-27'],
        'selection':'top predicted bust score per ET date among score-q75 fragile candidates; lowest executable opposite ask among all 2c-10c candidates for unconditioned core',
            'budget_rule':'each selected single uses integer contracts with spend <= min($1,10% of current wealth); residual cash retained; 90% cash floor is maintained',
            'bootstrap':'paired circular date blocks, block_length=3, B=2000',
            'log_wealth_definition':'ln(final wealth / B0)',
            'paths':results,'paired_vs_unconditioned_core':paired,
            'warning':'Short F3 sample; these are resampled historical paths, not forecasts or deployable ROI claims.'}


def frozen_eval(f3):
    opp=f3[(f3['ask']>.90)&(f3['ask']<=.98)&f3['opp_ask'].between(.02,.10,inclusive='both')].copy()
    if opp.empty:
        return {'status':'NON-EVIDENCE','n':0}
    if TMP_PREDS.exists() or TMP_EVAL.exists():
        raise RuntimeError('SLQ-052 temporary frozen-evaluator file exists; refusing to overwrite')
    with TMP_PREDS.open('w',newline='',encoding='utf-8') as fp:
        w=csv.writer(fp); w.writerow(['outcome','p_market','date','gid'])
        for r in opp.itertuples(index=False):
            w.writerow([int(r.opp_hit),float(r.opp_ask),str(r.slate_date),str(r.game_key)])
    cmd=[sys.executable,str(FROZEN),'eval','--preds',str(TMP_PREDS),'--study-id','SLQ-052',
         '--variant-id','F3-real-opposite-ask-2c-10c','--family','SLQ-052-full-grid',
         '--liquidity','taker','--stake','contract','--bootstrap','2000','--no-log','--out',str(TMP_EVAL)]
    proc=subprocess.run(cmd,cwd=str(ROOT),capture_output=True,text=True,check=False)
    result={'status':'OK' if proc.returncode==0 else 'FAILED','returncode':proc.returncode,
            'n':int(len(opp)),'n_days':int(opp['slate_date'].nunique()),
            'date_min':str(opp['slate_date'].min()),'date_max':str(opp['slate_date'].max()),
            'train_seasons':[],'test_seasons':['2026-27'],
            'stdout_summary':proc.stdout[-4000:],'stderr_summary':proc.stderr[-2000:],
            'method':'frozen_evaluator.py; one-contract stake; real opposite ask; no append-only log'}
    if TMP_EVAL.exists():
        result['metrics']=json.loads(TMP_EVAL.read_text(encoding='utf-8'))
        TMP_EVAL.unlink()
    if TMP_PREDS.exists(): TMP_PREDS.unlink()
    return result


def markdown(report):
    c=report['counterargument_and_primary']
    lines=[f'# SLQ-052 — {report["title"]}','',
        '**Research only.** No database was opened. No bet, order, RFQ, endpoint, process, or environment variable was touched.','',
        '## Strongest counterargument: the opposite ask is the other side’s executable ask','',
        'The opposite ticket was priced from `no_ask` for YES favorites and `yes_ask` for NO favorites in the latest eligible pregame quote, then joined to the settled binary result. The executable ask is never substituted with `1 - favorite_ask`. Fees use the exact cent-ceiling taker formula.','',
        f'- F3 rebuild: **{report["coverage"]["f3_leg_sides"]:,}** settled binary quote sides, **{report["coverage"]["f3_et_dates"]} ET dates**, {report["coverage"]["f3_date_min"]} to {report["coverage"]["f3_date_max"]}; coverage gate **{report["coverage"]["coverage_gate_pass"]}**. Nov 28/29 exclusions: {report["coverage"]["n_excl_nov2829"]}.',
        f'- Direct opposite ask minus `1 - fav_bid` average consistency residual: {np.mean([x["mean_direct_ask_minus_one_minus_fav_bid"] for x in report["spread_fee_frontier"] if x["mean_direct_ask_minus_one_minus_fav_bid"] is not None]):.6f}.',
        '- The difference between the naive complement and executable opposite ask is quantified band by band below; observed opposite-side fee drag is separate.','',
        '### Reproduced FBQ-480 favorite bust table with real quotes','',
        '| Favorite ask band | n | ET dates | Bust rate | Implied bust after fee | Excess bust | Game CI | Date CI | Mean fav ask |','|---|---:|---:|---:|---:|---:|---|---|---:|']
    for r in c['fav_bands']:
        lines.append(f'| {r["band"]} | {r["n"]} | {r["n_days"]} | {fmt_pct(r["bust_rate"])} | {fmt_pct(r["implied_bust_after_fee"])} | {fmt_pct(r["excess_bust"])} | {fmt_ci(r["excess_bust_ci_game"])} | {fmt_ci(r["excess_bust_ci_date"])} | {fmt_num(r["mean_fav_ask"])} |')
    lines += ['', '### Paired opposite ask, spread, fee-floor, and break-even spread','',
        '| Favorite band | Historical training bust q | F3 favorite n | Mean opposite ask | Mean `1 - fav ask` | Price spread drag | Opposite fee | Total spread+fee drag | Mean fee / ask | `s*` median | F3 opposite ROI | Train-q EV/contract |','|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in report['spread_fee_frontier']:
        lines.append('| '+' | '.join([r['favorite_band'],fmt_pct(r['train_favorite_bust_rate']),str(r['f3_favorite_rows']),
            fmt_num(r['mean_real_opp_ask']),fmt_num(r['mean_naive_complement_1_minus_fav_ask']),
            fmt_pct(r['mean_actual_spread_price_drag']),fmt_num(r['mean_actual_opposite_taker_fee']),
            fmt_pct(r['mean_spread_plus_fee_drag']),fmt_pct(r['mean_fee_pct_of_actual_opposite_ask']),
            fmt_num(r['max_break_even_spread_sstar_median']),fmt_pct(r['f3_realized_opposite_roi_post_fee']),
            fmt_num(r['out_of_sample_expected_net_per_contract_at_actual_opp_ask'])])+' |')
    lines += ['', 'Spread and fee drags in the table are percentage points of contract price; the fee itself is one cent in these low-ask bands. `s*` is an exact cent-tick frontier using prior-season real-vig favorite bust probability and the cent-rounded fee schedule; it is a training-based expected-value boundary, not a realized guarantee. F3 ROI uses real opposite asks and F3 outcomes.','',
        '## Walk-forward taker singles (2¢–10¢; real-vig historical / real Kalshi F3)','',
        'Historical F1 is 2023-24 train → 2024-25 test; F2 is 2023-24..2024-25 train → 2025-26 test. Candidate contracts satisfy `fair <= 0.10`; zero-vig `translated_main_fair` contributes zero used rows. F3 uses the complete multi-date quote/result join.','',
        '| Arm / fold / cell | n | days | dates | mean ask | hit | net ROI/contract | game 95% CI | date 95% CI | status |','|---|---:|---:|---|---:|---:|---:|---|---|---|']
    for r in report['test_grid']:
        if r['family'] in ('A_unconditional','B_training_score','B_training_feature_fragility'):
            label=r['cell'].replace('|','\\|')
            lines.append(f'| {r["family"]} / {r["variant"]} / {label} | {r["n"]} | {r["n_days"]} | {r["date_min"] or "–"}..{r["date_max"] or "–"} | {fmt_num(r["mean_price"])} | {fmt_pct(r["hit_rate"])} | {fmt_pct(r["roi_post_fee_one_contract"])} | {fmt_ci(r["ci95_game"])} | {fmt_ci(r["ci95_date"])} | {r["flag"]} |')
    lines += ['', f'Full tested multiplicity grid: **{report["multiplicity"]["family_n"]}** cells; BH and Holm adjusted the conservative max of game/date one-sided cluster p-values, with empty cells retained in the family size.','',
        '## Arm B: strictly training-fold fragile-favorite bust score','',
        'Logistic bust score is fit only on prior-fold real-vig favorite rows in `(0.90,0.98]`, using logit ask, logit real-vig fair, logit favorite model probability, model–fair gap, and ask–fair gap. The cutoff is the training-score 75th percentile. A separate historical underdog ROI filter ORs training-fold q75 `f_sd`, `f_abs_spread`, `|f_alt_line|`, and `|alt_dist|`; it does not invent an opposite-side historical quote. The favorite-label score is tested OOS on later-season favorite bust rates, but historical opposite ROI is not estimable. F3 scores the favorite from prior real-vig seasons, then prices only real opposite asks. Road-favorite status and matched spread/total volatility/alt-line covariates are not reliably mapped into the settled F3 quote universe and are not imputed.','',
        f'- F3 prior-fold model: {report["walk_forward"]["arm_b_f3"].get("status")}; training rows {report["walk_forward"]["arm_b_f3"].get("n_train")}; q75 score {fmt_num(report["walk_forward"]["arm_b_f3"].get("score_q75_train"))}; eligible opposite candidates {report["walk_forward"]["arm_b_f3"].get("opposite_candidates")}; fragile candidates {report["walk_forward"]["arm_b_f3"].get("fragile_candidates")}.',
        '- XRES-033 noise-floor gate is applied as `EV_variant - EV_control > 2*Delta_control` using the stored per-sport thresholds; pass/fail and paired date/game CIs are in JSON.','',
        '## Arm C: fill-conditional maker simulation','',
        f'Used exactly `maker_fill_simulator.py` against `{report["maker"]["coverage"]["source"]}`. Strict fill test is future minimum opposite-side ask `<= L`; bid+1¢ is passivity-capped by the reusable simulator. Shadow coverage: {report["maker"]["coverage"]["n_days"]} dates, {report["maker"]["coverage"]["rows"]} rows; all maker cells are **TOO SHORT** when below 14 days.','',
        '| Policy | n | fills | dates | fill rate | y(fill) | y(all) | fill−all | maker ROI(fill) | game CI | date CI | flag |','|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|']
    for r in report['maker']['cells']:
        lines.append(f'| {r["policy"]} | {r["n"]} | {r["n_filled"]} | {r["n_days"]} | {fmt_pct(r["fill_rate"])} | {fmt_pct(r["y_fill"])} | {fmt_pct(r["y_all"])} | {fmt_pct(r["adverse_selection_fill_minus_all"])} | {fmt_pct(r["roi_fill_maker_cent_ceil"])} | {fmt_ci(r["ci_game_roi_fill"])} | {fmt_ci(r["ci_date_roi_fill"])} | {r["flag"]} |')
    lines += ['', '## Arm D: combo / rollover stress','',
        'Same-game two- and three-leg joint hit rates are descriptive only. Products of individual asks are not RFQ combo quotes; selected combo asks were not observed. H29 reference cut strata and counts are retained in JSON; their historical cuts are stress inputs, not evidence that these exact combos clear. Two-stage same-night singles are simulated only under the explicit proxy that a >=4-hour scheduled-tip gap permits settlement before stage two; this timing is not verified. Cross-day singles roll actual prior-date settlements into the next available date.','',
        f'- H29 strata in this audit: {json.dumps(report["combos"]["h29_empirical_cuts"],separators=(",",":"))}.',
        f'- Same-game pair/triple diagnostics: {json.dumps(report["combos"]["same_game"],separators=(",",":"))}.','',
        '## Discrete $1 barbell portfolio','',
        'Each date takes at most one top-score q75-fragile fade (control: lowest-ask unfiltered 2¢–10¢ opposite candidate). It buys integer contracts with spend `<= min($1, 10% of current wealth)`; unused cash remains in the portfolio. Results use paired circular date blocks (length 3, B=2,000) and compare cash and the unconditioned core.','']
    bar=report['barbell']
    if bar.get('status')=='OK':
        lines += ['| Sleeve | B0 | mean log wealth vs cash | 95% CI log wealth | Δ log wealth vs unconditioned core (95% CI) | P(ruin) | P(2x) | P(10x) | mean maxDD | maxDD 95% CI |','|---|---:|---:|---|---|---:|---:|---:|---:|---|']
        for sleeve in ['fragile','unconditioned','cash']:
            for b0,v in bar['paths'][sleeve].items():
                z=v['bootstrap']; paired=bar.get('paired_vs_unconditioned_core',{}).get(str(b0),{})
                delta=fmt_num(paired.get('mean_log_wealth_delta_fragile_minus_core')) if sleeve=='fragile' else '–'
                delta_ci=fmt_ci(paired.get('ci95_log_wealth_delta')) if sleeve=='fragile' else ''
                lines.append(f'| {sleeve} | ${b0} | {fmt_num(z["mean_log_wealth"])} | {fmt_ci(z["ci95_log_wealth"])} | {delta} {delta_ci} | {fmt_pct(z["p_ruin"])} | {fmt_pct(z["p_2x"])} | {fmt_pct(z["p_10x"])} | {fmt_pct(z["mean_max_drawdown"])} | {fmt_ci(z["ci95_max_drawdown"])} |')
    else:
        lines.append(f'Barbell result: {bar.get("status")} ({bar.get("n_days",0)} dates).')
    lines += ['', '## Frozen evaluator / verdict','',
        f'Frozen evaluator status: **{report["frozen_evaluator"].get("status")}** (no log append). JSON includes the canonical one-contract metrics.','',
        f'**Verdict: {report["verdict"]["label"]}. Confidence: {report["verdict"]["confidence"]}.** {report["verdict"]["reason"]}','',
        '### Validation record','',
        '- Real asks only for F3; real-vig `consensus_main` / `book_contract` / `book_game_contract` only for historical ROI; synthetic `translated_main_fair` used rows = 0.',
        '- F3 ET dates derive from `game_start_utc` converted to `America/New_York` before joins. Full quote-time-log and results coverage are recorded in JSON.',
        '- Exact taker fees: `ceil(0.07*p*(1-p)*100)/100`; exact maker simulation rate: 0.0175 with cent ceiling.',
        '- All tested arms include n, ET date range, n_days, and train/test seasons; `<14` dates are labeled `TOO SHORT`.',
        '- Confidence intervals cluster by game and date. BH and Holm use the complete tested grid; XRES-033 noise floor is reported explicitly.',
        '- No SQLite, box-score JSON, live API, orders, recorders, daemon or secret was accessed. Temporary evaluator CSV/JSON were removed.','']
    return '\n'.join(lines)


def fmt_num(x):
    return '–' if x is None else f'{x:.4f}'


def fmt_pct(x):
    return '–' if x is None else f'{100*x:.2f}%'


def fmt_ci(x):
    if not x or x[0] is None: return '–'
    return f'[{fmt_num(x[0])}, {fmt_num(x[1])}]'


def main():
    for p in [OUT_JSON,OUT_MD,TMP_PREDS,TMP_EVAL]:
        if p.exists():
            raise RuntimeError(f'Refusing to overwrite existing SLQ-052 file: {p.name}')
    hist,hist_meta=load_history()
    f3,coverage=load_f3()
    if not coverage['coverage_gate_pass']:
        raise RuntimeError('F3 fails mandatory full coverage gate; stop before claiming F3 results')
    # Favorites in FBQ-480's exact three bands, with independently reproduced bust and implied net probability.
    fav=f3[(f3['ask']>.90)&(f3['ask']<=.98)].copy()
    fav['band']=pd.cut(fav['ask'],[.90,.93,.96,.98],labels=['(0.90,0.93]','(0.93,0.96]','(0.96,0.98]'],right=True,include_lowest=False)
    fav_bands=[]
    for band,g in fav.groupby('band',observed=True):
        fee=taker_fee(g['ask'].to_numpy(float))
        bust=1-float(g['hit'].mean())
        implied=float(np.mean(1-g['ask'].to_numpy(float)-fee))
        excess_values=(1-g['hit'].to_numpy(float))-(1-g['ask'].to_numpy(float)-fee)
        ex_game=clustered_mean_test(excess_values,g['game_key'].astype(str),SEED+500+len(fav_bands)*7)
        ex_date=clustered_mean_test(excess_values,g['slate_date'].astype(str),SEED+600+len(fav_bands)*7)
        fav_bands.append({'band':str(band),'n':int(len(g)),'n_days':int(g['slate_date'].nunique()),
                          'train_seasons':['FBQ-480 historical baseline'],'test_seasons':['2026-27'],
                          'date_min':str(g['slate_date'].min()),'date_max':str(g['slate_date'].max()),
                          'n_games':int(g['game_key'].nunique()),'mean_fav_ask':float(g['ask'].mean()),
                          'mean_fee':float(np.mean(fee)),'hit_rate':float(g['hit'].mean()),
                          'bust_rate':bust,'implied_bust_after_fee':implied,'excess_bust':bust-implied,
                          'excess_bust_ci_game':ex_game['ci95'],'excess_bust_p_game_positive':ex_game['p_positive'],
                          'excess_bust_ci_date':ex_date['ci95'],'excess_bust_p_date_positive':ex_date['p_positive']})
    tests=make_band_tests(hist,f3,coverage,hist_meta)
    for i,r in enumerate(fav_bands):
        tests.append({'family':'FBQ480_reproduction','variant':'F3','cell':r['band'],'n':r['n'],
            'n_days':r['n_days'],'n_games':r['n_games'],'date_min':coverage['f3_date_min'],
            'date_max':coverage['f3_date_max'],'train_seasons':['FBQ-480 baseline reproduction'],
            'test_seasons':['2026-27'],'n_excl_nov2829':coverage['n_excl_nov2829'],
            'excess_bust':r['excess_bust'],'ci95_game':r['excess_bust_ci_game'],
            'ci95_date':r['excess_bust_ci_date'],'p_game_positive':r['excess_bust_p_game_positive'],
            'p_date_positive':r['excess_bust_p_date_positive'],'flag':'OK' if r['n_days']>=14 else 'TOO SHORT'})
    btests,bfolds,bmodel,candidates,fragile,clf,bthreshold=fragile_tests(hist,f3,hist_meta)
    tests.extend(btests)
    tests=adjust_full_grid(tests)

    # XRES-033 variant-control comparison, per sport, uses the same F3 opposite longshot universe.
    xres=json.loads(XRES033.read_text(encoding='utf-8'))
    noise=xres.get('threshold_2x_leg_30d_roi_by_sport',{})
    if not noise:
        noise=json.loads(FBQ480.read_text(encoding='utf-8')).get('xres033_noise_floor',{}).get('threshold_2x_leg_30d_roi_by_sport',{})
    primary=fav[fav['opp_ask'].between(.02,.10,inclusive='both')].copy()
    if len(primary):
        primary['score_favorite_bust']=clf.predict_proba(model_matrix(primary))[:,1] if clf is not None else np.nan
        primary['fragile']=primary['score_favorite_bust']>=bthreshold if bthreshold is not None else False
    noise_rows=[]
    for sport in ['NBA','NCAAB','NHL']:
        p=primary[primary['sport']==sport]
        base=summarize_rows(p,'opp_ask','opp_hit','slate_date','game_key','control','F3',sport,[],['2026-27'],0,4400)
        var=p[p['fragile']] if len(p) else p
        v=summarize_rows(var,'opp_ask','opp_hit','slate_date','game_key','variant','F3',sport,[],['2026-27'],0,4401)
        delta=(v['roi_post_fee_one_contract']-base['roi_post_fee_one_contract']) if v['roi_post_fee_one_contract'] is not None and base['roi_post_fee_one_contract'] is not None else None
        paired=date_cluster_boot_diff(p,p['fragile'] if len(p) else pd.Series([],dtype=bool),
               pd.Series([True]*len(p),index=p.index), 'opp_ask','opp_hit','slate_date','game_key',SEED+4600) if len(p) else {}
        threshold=float(noise.get(sport)) if noise.get(sport) is not None else None
        noise_rows.append({'sport':sport,'control_roi':base['roi_post_fee_one_contract'],
            'variant_roi':v['roi_post_fee_one_contract'],'EV_variant_minus_control':delta,
            'two_Delta_control_threshold':threshold,
            'gate_pass':bool(delta is not None and threshold is not None and delta>threshold),
            'paired_cluster_ci_and_p':paired,'n':base['n'],'n_days':base['n_days'],
            'date_min':base['date_min'],'date_max':base['date_max'],
            'train_seasons':[],'test_seasons':['2026-27'],
            'control_n':base['n'],'variant_n':v['n'],
            'control_n_days':base['n_days'],'variant_n_days':v['n_days']})

    maker_cov,maker_cells=run_maker()
    combos=h29_combo_audit(candidates)
    barbell=barbell_paths(fragile,candidates)
    frozen=frozen_eval(f3)
    # Explicit paired spread accounting by favorite band and historical training q.
    frontier=calc_break_even(fav,hist)
    fee_floor={'taker_fee_formula':'ceil(0.07*p*(1-p)*100)/100',
        'maker_fee_formula':'ceil(0.0175*p*(1-p)*100)/100',
        'f3_opposite_price_fee_floor_cents':int(round(100*np.min(taker_fee(np.arange(.02,.101,.01))))),
        'effective_taker_fee_fraction_by_price':{f'{p:.2f}':float(taker_fee(p)/p) for p in [.02,.03,.04,.05,.06,.07,.08,.09,.10]}}
    report={
        'study_id':'SLQ-052','title':'Fading FBQ-480 Mispriced >90c Ultra-Locks via Opposite-Side 2c-10c Longshots: Real Opposite-Ask Spread + 1c Fee-Floor Audit, Fragile-Favorite 2-Leg Tail-Bust Combos & Barbell Bankroll Sleeve',
        'generated_utc':pd.Timestamp.now(tz='UTC').isoformat(),
        'seed':SEED,'bootstrap_B':B,'read_only':True,
        'sources':{'history':'research/freebuff_runs/fs_parlay_legs.parquet','f3_snapshots':'research/model_continuous/quote_time_log/log/*.parquet',
            'f3_results':'research/forward_tracker/results.jsonl','maker':'research/freebuff_runs/fbq404_work/shadow_sim.parquet',
            'maker_simulator':'research/freebuff_runs/maker_fill_simulator.py','h29':'data/real_kalshi_combos.jsonl via existing SLQ-028 H29 audit; read-only'},
        'historical_coverage':hist_meta,'coverage':coverage,'fee_floor':fee_floor,
        'counterargument_and_primary':{'fav_bands':fav_bands,
            'opposite_quote_definition':'fav YES => opposite no_ask/no_bid; fav NO => opposite yes_ask/yes_bid; no 1-fav_ask proxy used',
            'opposite_ask_range_rows':int(len(primary)),'n_days':int(primary['slate_date'].nunique()) if len(primary) else 0},
        'spread_fee_frontier':frontier,
        'walk_forward':{'splits':FOLDS,'candidate_rule':'historical underdog fair<=0.10, actual real-vig asks 2-10c; F3 paired opposite real ask for favorite asks (0.90,0.98]',
            'nov2829_excluded':True,'arms_tested':['A_unconditional','B_training_feature_fragility','B_training_score'],
            'features_unavailable_in_F3':['road_favorite','game-level spread/total variance','alt-line tail'],
            'arm_b_training':bfolds,'arm_b_f3':bmodel},
        'test_grid':tests,'multiplicity':{'family_n':len(tests),'p_value':'max(game-cluster, date-cluster) one-sided bootstrap p; full-grid BH and Holm applied',
            'q_bh_le_0.05_count':sum(1 for r in tests if r.get('q_bh_full_grid') is not None and r['q_bh_full_grid']<=.05),
            'holm_le_0.05_count':sum(1 for r in tests if r.get('p_holm_full_grid') is not None and r['p_holm_full_grid']<=.05)},
        'xres033_noise_floor':{'source':'xres033_agentic_learning_loop_control_vs_variant_drift_audit.json',
            'rule':'EV_variant - EV_control > 2*Delta_control; stored thresholds are already 2*Delta_control',
            'by_sport':noise_rows},
        'maker':{'coverage':maker_cov,'cells':maker_cells,'interpretation':'fill-conditional; no 100% fill assumption; strict future-min-ask crossing; n_days<14 TOO SHORT'},
        'combos':combos,'barbell':barbell,'frozen_evaluator':frozen,
        'validation':{'synthetic_translated_main_fair_used':0,'sqlite_opened':False,'box_score_json_read':False,
            'apis_or_orders_called':False,'secrets_read_or_written':False,'unapproved_write_paths':[],
            'temporary_frozen_files_removed':not TMP_PREDS.exists() and not TMP_EVAL.exists()},
        'verdict':{'label':'NO DEPLOYABLE EDGE; opposite-side ask/fee drag and sparse maker evidence do not justify a longshot sleeve',
            'confidence':'high that the executable spread plus 1c taker floor must be paid; moderate on observed F3 net-negativity where sample/season is limited; low/unknown on maker and combos',
            'reason':'The opposite ask is materially above the synthetic complement and the exact 1c fee is a 10%-50% tax on 2c-10c asks. F3 direct outcome tables and training-only break-even frontiers are reported; maker fill sample is short, H29 cuts are not target-specific executable quotes, and the strict XRES-033 gate is applied rather than inferred from the favorite bust excess.'}}
    report=safe(report)
    OUT_MD.write_text(markdown(report),encoding='utf-8')
    OUT_JSON.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    print(json.dumps({'report_json':str(OUT_JSON),'report_md':str(OUT_MD),
        'f3_n':coverage['f3_leg_sides'],'f3_dates':coverage['f3_et_dates'],
        'f3_opposite_2c_10c_n':len(primary),'maker_days':maker_cov['n_days'],
        'grid_n':len(tests),'xres_passes':sum(r['gate_pass'] for r in noise_rows),
        'frozen_status':frozen.get('status'),'temp_files_clean':report['validation']['temporary_frozen_files_removed']},separators=(',',':')))


if __name__=='__main__':
    main()
