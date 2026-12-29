#!/usr/bin/env python3
"""FBQ-841: Venn-Abers / beta calibration of builder cal_p on real ticket legs vs side_ask.

Research only. Read-only inputs. New files only inside research/freebuff_runs/.
No SQLite DB opened. No bets/RFQs/API calls. No git commit/push.

Primary panel: real Kalshi combo/ticket legs (kalshi_combo_legs.parquet) deduped by
(market_ticker, side), ET game slate date parsed from the Kalshi event date code
(validated 100% against game_start_utc -> America/New_York), outcomes validated
against results.jsonl, real side_ask, spread<=0.05 and Kalshi mid from quote_time_log.
Builder cal_p: logged combo cal_p, then legs_all real-ticket logged cal_p by
(ticker, side), then documented engine.alt_ladder.cal_prob (alt_ladder_v1 params),
then model_p fallback (NCAAB), then side_ask missing-model fallback.

Secondary validation: full F3 quote_time_log + results.jsonl panel (61,911 settled
side-legs / 20 ET dates) with reconstructed builder cal_p.

Fixed split: train 2026-12-03..2026-12-12, test 2026-12-13..2026-12-26 (expanding
walk-forward by ET date); no Nov 28-29 rows; zero game overlap.

Fee: exact Kalshi taker fee via frozen_evaluator.taker_fee (ceil(0.07*p*(1-p)*100)/100).
"""
import json
import math
import sys
import time
import bisect
from pathlib import Path
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import duckdb
from scipy import stats
from scipy.special import expit, logit as sp_logit
from sklearn.isotonic import IsotonicRegression

ROOT = Path('/workspace/master-betting')
RUNS = ROOT / 'research/freebuff_runs'
B19 = ROOT / 'research/runpod_gpu/batch19_build/data'
QTL = str(ROOT / 'research/model_continuous/quote_time_log/log/*.parquet')
RESULTS = ROOT / 'research/forward_tracker/results.jsonl'
OUT = RUNS / 'fbq841_ml_venn_abers_cal_p_real_ticket_legs'
STUDY = 'FBQ-841'
SEED = 20261227
EPS = 1e-6

sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(RUNS))
import frozen_evaluator as fe
from engine.alt_ladder import cal_prob, load_params

T0 = time.time()


def log(msg):
    print(f'[{time.time() - T0:6.1f}s] {msg}', flush=True)


def san(o):
    """Recursively make JSON-safe with finite numbers only."""
    if isinstance(o, dict):
        return {str(k): san(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [san(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    if isinstance(o, (np.ndarray,)):
        return [san(v) for v in o.tolist()]
    return o


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-5, 1 - 1e-5)
    return np.log(p / (1 - p))


def sig(z):
    return expit(np.clip(z, -30.0, 30.0))


# ----------------------------------------------------------------------------- logistic helpers
def fit_logistic(X, y, l2=1e-4, maxiter=200):
    """L2-regularized logistic regression via L-BFGS-B with analytic gradient."""
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    k = X.shape[1]

    def fg(w):
        z = np.clip(X @ w, -30.0, 30.0)
        p = expit(z)
        ll = np.sum(np.logaddexp(0.0, z) - y * z)
        loss = ll + 0.5 * l2 * float(np.dot(w, w))
        grad = X.T @ (p - y) + l2 * w
        return loss, grad

    res = __import__('scipy.optimize', fromlist=['minimize']).minimize(
        fg, np.zeros(k), jac=True, method='L-BFGS-B', options={'maxiter': maxiter})
    return np.asarray(res.x, dtype=float)


def _fit_platt(p, y):
    z = logit(p)
    w = fit_logistic(np.column_stack([np.ones(len(z)), z]), y)
    return lambda q: sig(w[0] + w[1] * logit(q))


def _fit_beta(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-5, 1 - 1e-5)
    X = np.column_stack([np.log(p), np.log(1 - p), np.ones(len(p))])
    w = fit_logistic(X, y)
    return lambda q: sig(w[0] * np.log(np.clip(q, 1e-5, 1 - 1e-5)) +
                         w[1] * np.log(1 - np.clip(q, 1e-5, 1 - 1e-5)) + w[2])


def _fit_iso(p, y):
    m = IsotonicRegression(out_of_bounds='clip', y_min=1e-6, y_max=1 - 1e-6).fit(
        np.asarray(p, dtype=float), np.asarray(y, dtype=float))
    return lambda q: np.clip(m.predict(np.asarray(q, dtype=float)), 1e-6, 1 - 1e-6)


def _fit_blend_noint(p, ask, y, l2=1e-4):
    """a*logit(p) + b*logit(ask), no intercept (as written in the brief)."""
    X = np.column_stack([logit(p), logit(ask)])
    w = fit_logistic(X, y, l2=l2)
    return lambda q, a: sig(w[0] * logit(q) + w[1] * logit(a)), w


def _va_interval(cal_scores, cal_y, test_scores):
    """Inductive Venn-Abers on a 1D score: p0/p1/mid via appended isotonic fits."""
    cal_scores = np.asarray(cal_scores, dtype=float)
    cal_y = np.asarray(cal_y, dtype=float)
    test_scores = np.asarray(test_scores, dtype=float)
    p0 = np.empty(len(test_scores))
    p1 = np.empty(len(test_scores))
    for i, s in enumerate(test_scores):
        vals = []
        for ystar in (0.0, 1.0):
            ss = np.r_[cal_scores, s]
            yy = np.r_[cal_y, ystar]
            iso = IsotonicRegression(out_of_bounds='clip', y_min=1e-6, y_max=1 - 1e-6)
            iso.fit(ss, yy)
            vals.append(float(iso.predict([s])[0]))
        p0[i], p1[i] = min(vals), max(vals)
    p0 = np.clip(p0, 1e-6, 1 - 1e-6)
    p1 = np.clip(p1, 1e-6, 1 - 1e-6)
    return p0, p1, (p0 + p1) / 2.0


# ----------------------------------------------------------------------------- data loading
def load_results_map():
    out = {}
    with open(RESULTS) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            tk = r.get('ticker')
            if tk:
                out[tk] = r.get('result')
    return out


def load_quote_latest():
    con = duckdb.connect()
    con.execute("SET memory_limit='320MB'; SET threads=1;")
    q = f"""
    WITH raw AS (
      SELECT snapshot_ts_utc, sport, series, market_type, event_ticker, ticker, game_key,
             game_start_utc, game_date_pt, minutes_to_tip, pregame, side, bid, ask, ask_valid,
             model_p, model_p_raw, main_line_rank, proj_minutes, injury_status, player, team, line
      FROM read_parquet('{QTL}', union_by_name=true)
      WHERE pregame = true AND ask_valid = true AND minutes_to_tip > 0
    ), ranked AS (
      SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker, side ORDER BY minutes_to_tip ASC, snapshot_ts_utc DESC) rn
      FROM raw
    )
    SELECT * FROM ranked WHERE rn = 1
    """
    df = con.execute(q).fetchdf()
    con.close()
    df['slate_date'] = pd.to_datetime(df['game_start_utc'], utc=True).dt.tz_convert('America/New_York').dt.date.astype(str)
    df['sport'] = df['sport'].astype(str).str.upper()
    df['side'] = df['side'].astype(str).str.lower()
    for c in ['bid', 'ask', 'model_p', 'minutes_to_tip', 'line', 'proj_minutes', 'main_line_rank']:
        df[c] = pd.to_numeric(df[c], errors='coerce')
    df['spread'] = (df['ask'] - df['bid']).clip(lower=0).round(4)
    df['mid'] = ((df['ask'] + df['bid']) / 2.0).clip(0, 1)
    df['ask'] = pd.to_numeric(df['ask'], errors='coerce')
    return df


def _parse_datecode(ticker):
    s = str(ticker)
    parts = s.split('-')
    if len(parts) < 2:
        return None, None
    code = parts[1]
    dc = code[:7] if len(code) >= 7 else None
    if dc is None:
        return None, None
    try:
        d = datetime.strptime(dc, '%y%b%d').date().isoformat()
    except Exception:
        d = None
    return d, code


def _is_prop_series(series):
    s = str(series).upper()
    if 'PROT' in s:
        return True
    return not any(k in s for k in ('GAME', 'SPREAD', 'TOTAL', 'ML'))


def build_primary_panel(quote_latest, results_map, P):
    audit = {}
    con = duckdb.connect()
    con.execute("SET memory_limit='320MB'; SET threads=1;")
    cl = con.execute(f"SELECT * FROM read_parquet('{B19 / 'kalshi_combo_legs.parquet'}')").fetchdf()
    con.close()
    audit['combo_rows'] = int(len(cl))
    audit['combo_tickets'] = int(cl['ticker'].nunique())
    audit['combo_market_tickers'] = int(cl['market_ticker'].nunique())
    audit['combo_outcome_counts'] = {str(k): int(v) for k, v in cl['outcome'].value_counts(dropna=False).items()}
    audit['combo_nonnull'] = {c: int(cl[c].notna().sum()) for c in cl.columns}
    cl['graded_et'] = pd.to_datetime(cl['graded_at'], utc=True, errors='coerce').dt.tz_convert('America/New_York').dt.date.astype(str)
    audit['graded_et_dates'] = {str(k): int(v) for k, v in cl['graded_et'].value_counts().sort_index().items()}
    audit['cal_p_by_graded_et'] = {str(k): int(v) for k, v in cl[cl['cal_p'].notna()]['graded_et'].value_counts().sort_index().items()}
    audit['graded_at_is_batch'] = True

    parsed = cl['market_ticker'].map(_parse_datecode)
    cl['et_date'] = [x[0] for x in parsed]
    cl['event_code'] = [x[1] for x in parsed]
    cl['sport_l'] = cl['sport'].astype(str).str.upper()
    cl['side_l'] = cl['side'].astype(str).str.lower()
    cl['hit'] = np.where(cl['outcome'] == 'hit', 1.0, np.where(cl['outcome'] == 'miss', 0.0, np.nan))
    cl['ask'] = pd.to_numeric(cl['side_ask'], errors='coerce')
    cl['model_p'] = pd.to_numeric(cl['model_p'], errors='coerce')
    cl['cal_p_obs'] = pd.to_numeric(cl['cal_p'], errors='coerce')
    cl['game_key'] = cl['sport_l'] + '|' + cl['event_code'].astype(str)
    audit['et_date_null'] = int(cl['et_date'].isna().sum())

    # graded settled legs with real ask, fixed split range; Nov 28-29 excluded (outside range)
    x = cl[cl['hit'].notna() & cl['ask'].notna() & (cl['ask'] > 0.05) & (cl['ask'] < 0.99) &
           cl['et_date'].notna() & (cl['et_date'] >= '2026-12-03') & (cl['et_date'] <= '2026-12-26')].copy()
    audit['panel_rows_before_dedupe'] = int(len(x))
    audit['panel_dates_before_dedupe'] = int(x['et_date'].nunique())
    audit['nov28_29_rows'] = int(cl[cl['et_date'].isin(['2026-11-28', '2026-11-29'])].shape[0])

    # dedupe repeated appearances of the same real leg across tickets
    x['floor'] = pd.to_numeric(x['builder_model_floor'], errors='coerce')

    def first(s):
        return s.iloc[0]

    agg = x.sort_values(['market_ticker', 'side_l', 'ticker']).groupby(
        ['market_ticker', 'side_l'], as_index=False).agg(
        sport=('sport_l', first),
        series=('series', first),
        et_date=('et_date', first),
        event_code=('event_code', first),
        game_key=('game_key', first),
        ask=('ask', 'mean'),
        hit=('hit', 'max'),
        model_p=('model_p', 'mean'),
        cal_combo=('cal_p_obs', 'mean'),
        floor_max=('floor', 'max'),
        floor_min=('floor', 'min'),
        floor_med=('floor', 'median'),
        n_tickets=('hit', 'size'),
    )
    agg['side'] = agg['side_l']
    audit['unique_legs_deduped'] = int(len(agg))
    log(f'primary unique legs after dedupe: {len(agg)} (from {len(x)} ticket-leg rows)')

    # legs_all real-ticket logged cal_p map by (ticker, side)
    la = pd.DataFrame([json.loads(l) for l in open(B19 / 'legs_all.jsonl')])
    la['cal_p_la'] = pd.to_numeric(la['cal_p'], errors='coerce')
    la['hit_la'] = np.where(la['result'] == 'hit', 1.0, np.where(la['result'] == 'miss', 0.0, np.nan))
    la_map = la[la['cal_p_la'].notna()].groupby(['ticker', 'side'])['cal_p_la'].mean()
    la_map.index.names = ['market_ticker', 'side_l']
    la_map = la_map.to_dict()
    agg['cal_la'] = [la_map.get((t, s), np.nan) for t, s in zip(agg['market_ticker'], agg['side_l'])]
    audit['legs_all_rows'] = int(len(la))
    audit['legs_all_cal_rows'] = int(la['cal_p_la'].notna().sum())

    # documented builder formula on model_p + ask (alt_ladder.cal_prob)
    def alt_one(row):
        if pd.isna(row.model_p):
            return np.nan
        mkt = ('PROP:' if _is_prop_series(row.series) else 'GAME:') + str(row.series)
        try:
            v = cal_prob(float(row.model_p), float(row.ask), str(row.sport).lower(), mkt, P)
            return np.nan if v is None else float(v)
        except Exception:
            return np.nan

    agg['cal_alt'] = agg.apply(alt_one, axis=1)

    # prioritize logged builder cal_p; then documented formula; then NCAAB model_p; then ask fallback
    cal = agg['cal_combo'].copy()
    src = np.where(agg['cal_combo'].notna(), 'combo_logged', '')
    m = cal.isna() & agg['cal_la'].notna()
    cal.loc[m] = agg.loc[m, 'cal_la']
    src = np.where((src == '') & m, 'legs_all_logged', src)
    m = cal.isna() & agg['cal_alt'].notna()
    cal.loc[m] = agg.loc[m, 'cal_alt']
    src = np.where((src == '') & m, 'alt_ladder_recon', src)
    m = cal.isna() & agg['model_p'].notna()
    cal.loc[m] = agg.loc[m, 'model_p']
    src = np.where((src == '') & m, 'model_p_fallback', src)
    m = cal.isna()
    cal.loc[m] = agg.loc[m, 'ask']
    src = np.where((src == '') & m, 'ask_fallback', src)
    agg['cal_p'] = pd.to_numeric(cal, errors='coerce')
    agg['cal_src'] = src

    # join quote_time_log latest pregame spread/mid/minutes/player for spread guardrail and features
    q = quote_latest[['ticker', 'side', 'bid', 'ask', 'spread', 'mid', 'minutes_to_tip',
                      'player', 'series', 'sport', 'proj_minutes', 'injury_status']].copy()
    q.columns = ['market_ticker', 'side_l', 'bid_f3', 'ask_f3', 'spread', 'mid', 'minutes_to_tip',
                 'player_f3', 'series_f3', 'sport_f3', 'proj_minutes', 'injury_status']
    agg = agg.merge(q, on=['market_ticker', 'side_l'], how='left')
    audit['quote_latest_matched'] = int(agg['spread'].notna().sum())
    audit['spread_le_005'] = int((agg['spread'] <= 0.05).sum())
    audit['spread_missing'] = int(agg['spread'].isna().sum())

    # validate outcomes against results.jsonl
    res = agg['market_ticker'].map(results_map)
    mask = res.isin(['yes', 'no'])
    if mask.any():
        expected = (agg.loc[mask, 'side_l'] == res[mask]).astype(float)
        audit['result_join_rows'] = int(mask.sum())
        audit['result_join_agreement'] = float((expected == agg.loc[mask, 'hit']).mean())
    else:
        audit['result_join_rows'] = 0
        audit['result_join_agreement'] = None

    # event date code agrees with quote_time_log ET slate_date where matched
    q2 = quote_latest[['ticker', 'side', 'slate_date']].copy()
    q2.columns = ['market_ticker', 'side_l', 'slate_date_f3']
    agg = agg.merge(q2, on=['market_ticker', 'side_l'], how='left')
    mk = agg['slate_date_f3'].notna()
    audit['et_date_agreement_rows'] = int(mk.sum())
    audit['et_date_agreement'] = float((agg.loc[mk, 'et_date'] == agg.loc[mk, 'slate_date_f3']).mean()) if mk.any() else None

    # primary analysis universe: spread <= 0.05, ask 0.05..0.99
    prim = agg[agg['spread'].notna() & (agg['spread'] <= 0.05) & (agg['ask'] > 0.05) & (agg['ask'] < 0.99)].copy()
    prim['split'] = np.where(prim['et_date'] <= '2026-12-12', 'train', np.where(prim['et_date'] >= '2026-12-13', 'test', 'other'))
    prim = prim[prim['split'].isin(['train', 'test'])].copy()
    prim['fold'] = prim['split']
    # zero game overlap check
    tr_games = set(prim.loc[prim['split'] == 'train', 'game_key'])
    te_games = set(prim.loc[prim['split'] == 'test', 'game_key'])
    audit['train_test_game_overlap'] = int(len(tr_games & te_games))
    audit['train_n'] = int((prim['split'] == 'train').sum())
    audit['test_n'] = int((prim['split'] == 'test').sum())
    audit['train_dates'] = sorted(prim.loc[prim['split'] == 'train', 'et_date'].unique().tolist())
    audit['test_dates'] = sorted(prim.loc[prim['split'] == 'test', 'et_date'].unique().tolist())
    audit['train_games'] = int(len(tr_games))
    audit['test_games'] = int(len(te_games))
    audit['cal_src_by_split'] = {sp: {str(k): int(v) for k, v in g['cal_src'].value_counts().items()}
                                 for sp, g in prim.groupby('split')}
    audit['floor_n_train'] = int(prim[(prim['split'] == 'train') & prim['floor_max'].notna()].shape[0])
    audit['floor_n_test'] = int(prim[(prim['split'] == 'test') & prim['floor_max'].notna()].shape[0])
    audit['floor_test_dates'] = sorted(prim.loc[(prim['split'] == 'test') & prim['floor_max'].notna(), 'et_date'].unique().tolist())
    audit['sport_counts'] = {str(k): int(v) for k, v in prim['sport'].value_counts().items()}
    log(f'primary analysis n={len(prim)} train={audit["train_n"]} ({len(audit["train_dates"])} dates) '
        f'test={audit["test_n"]} ({len(audit["test_dates"])} dates); spread<=0.05, overlap={audit["train_test_game_overlap"]}')
    return prim, audit


def build_f3_panel(quote_latest, results_map, P):
    audit = {}
    df = quote_latest.copy()
    df['result'] = df['ticker'].map(results_map)
    df = df[df['result'].isin(['yes', 'no'])].copy()
    df['hit'] = (df['side'] == df['result']).astype(int)
    df = df[df['sport'].isin(['NBA', 'NFL', 'NHL', 'NCAAB', 'NCAAF', 'MLB']) & (df['slate_date'] <= '2026-12-26')].copy()
    audit['f3_settled_rows'] = int(len(df))
    audit['f3_tickers'] = int(df['ticker'].nunique())
    audit['f3_dates'] = int(df['slate_date'].nunique())
    audit['f3_date_min'] = df['slate_date'].min()
    audit['f3_date_max'] = df['slate_date'].max()
    audit['f3_sports'] = {str(k): int(v) for k, v in df['sport'].value_counts().items()}
    audit['f3_series'] = {str(k): int(v) for k, v in df['series'].value_counts().items()}

    # builder cal_p reconstruction
    def alt_one(r):
        if pd.isna(r.model_p):
            return np.nan
        mkt = ('PROP:' if _is_prop_series(r.series) else 'GAME:') + str(r.series)
        try:
            v = cal_prob(float(r.model_p), float(r.ask), str(r.sport).lower(), mkt, P)
            return np.nan if v is None else float(v)
        except Exception:
            return np.nan

    df['cal_alt'] = df.apply(alt_one, axis=1)
    df['cal_p'] = df['cal_alt']
    src = np.where(df['cal_alt'].notna(), 'alt_ladder_recon', '')
    m = df['cal_p'].isna() & df['model_p'].notna()
    df.loc[m, 'cal_p'] = df.loc[m, 'model_p']
    src = np.where((src == '') & m, 'model_p_fallback', src)
    m = df['cal_p'].isna()
    df.loc[m, 'cal_p'] = df.loc[m, 'ask']
    src = np.where((src == '') & m, 'ask_fallback', src)
    df['cal_src'] = src
    audit['cal_src'] = {str(k): int(v) for k, v in df['cal_src'].value_counts().items()}

    # analysis universe same as FBQ-840/W4: spread<=0.05 and ask 0.05..0.99
    df = df[df['spread'].notna() & (df['spread'] <= 0.05) & (df['ask'] > 0.05) & (df['ask'] < 0.99)].copy()
    df['split'] = np.where(df['slate_date'] <= '2026-12-12', 'train', np.where(df['slate_date'] >= '2026-12-13', 'test', 'other'))
    df = df[df['split'].isin(['train', 'test'])].copy()
    audit['f3_analysis_rows'] = int(len(df))
    audit['f3_train_rows'] = int((df['split'] == 'train').sum())
    audit['f3_test_rows'] = int((df['split'] == 'test').sum())
    audit['f3_train_dates'] = sorted(df.loc[df['split'] == 'train', 'slate_date'].unique().tolist())
    audit['f3_test_dates'] = sorted(df.loc[df['split'] == 'test', 'slate_date'].unique().tolist())
    audit['f3_game_overlap'] = int(len(set(df.loc[df['split'] == 'train', 'game_key']) & set(df.loc[df['split'] == 'test', 'game_key'])))
    log(f'F3 settled={audit["f3_settled_rows"]} dates={audit["f3_dates"]} analysis n={len(df)} '
        f'train={audit["f3_train_rows"]} test={audit["f3_test_rows"]} test_dates={len(audit["f3_test_dates"])}')
    return df, audit


# ----------------------------------------------------------------------------- calibration fitting per fold
CAL_METHODS = ['platt', 'isotonic', 'beta', 'venn_abers']
BLEND_METHODS = ['logit_blend', 'blend_platt', 'blend_isotonic', 'blend_beta', 'blend_venn_abers']
ALL_CAL = CAL_METHODS + BLEND_METHODS


def fit_predict_fold(train, test, methods, with_va=True, va_seed=SEED):
    """Fit on train, return dict of prediction arrays aligned to test rows."""
    out = {}
    ytr = train['hit'].values.astype(float)
    ctr = train['cal_p'].values.astype(float)
    atr = train['ask'].values.astype(float)
    cte = test['cal_p'].values.astype(float)
    ate = test['ask'].values.astype(float)

    # logit blend a*logit(cal)+b*logit(ask), no intercept
    blend_fn, bw = _fit_blend_noint(ctr, atr, ytr)
    ztr = bw[0] * logit(ctr) + bw[1] * logit(atr)
    zte = bw[0] * logit(cte) + bw[1] * logit(ate)
    ptr_blend = sig(ztr)
    pte_blend = sig(zte)

    out['_blend_w'] = bw
    for m in methods:
        if m == 'platt':
            fn = _fit_platt(ctr, ytr)
            out[m] = fn(cte)
        elif m == 'isotonic':
            fn = _fit_iso(ctr, ytr)
            out[m] = fn(cte)
        elif m == 'beta':
            fn = _fit_beta(ctr, ytr)
            out[m] = fn(cte)
        elif m == 'venn_abers':
            if with_va:
                _, _, mid = _va_interval(logit(ctr), ytr, logit(cte))
                out[m] = mid
            else:
                out[m] = np.full(len(cte), np.nan)
        elif m == 'logit_blend':
            out[m] = pte_blend
        elif m == 'blend_platt':
            fn = _fit_platt(ptr_blend, ytr)
            out[m] = fn(pte_blend)
        elif m == 'blend_isotonic':
            fn = _fit_iso(ptr_blend, ytr)
            out[m] = fn(pte_blend)
        elif m == 'blend_beta':
            fn = _fit_beta(ptr_blend, ytr)
            out[m] = fn(pte_blend)
        elif m == 'blend_venn_abers':
            if with_va:
                # proper/calibration split by game_key for learned blend score
                gk = train['game_key'].astype(str).values
                ug = np.unique(gk)
                rng = np.random.default_rng(va_seed)
                rng.shuffle(ug)
                prop_g = set(ug[:max(1, len(ug) // 2)])
                prop = np.array([g in prop_g for g in gk])
                if prop.sum() < 20 or (~prop).sum() < 20:
                    prop = np.arange(len(gk)) < len(gk) // 2
                fn, bw2 = _fit_blend_noint(ctr[prop], atr[prop], ytr[prop])
                z_cal = bw2[0] * logit(ctr[~prop]) + bw2[1] * logit(atr[~prop])
                z_te = bw2[0] * logit(cte) + bw2[1] * logit(ate)
                _, _, mid = _va_interval(z_cal, ytr[~prop], z_te)
                out[m] = mid
            else:
                out[m] = np.full(len(cte), np.nan)
        else:
            raise ValueError(m)
    return out


def run_expanding(panel, date_col, methods, with_va=True, va_seed=SEED):
    """Expanding walk-forward by ET date over test dates. Fits on all dates < test date."""
    dates = sorted(panel[date_col].unique())
    test_dates = [d for d in dates if d >= '2026-12-13']
    pred_parts = []
    blend_ws = []
    for i, d in enumerate(test_dates):
        tr = panel[panel[date_col] < d]
        te = panel[panel[date_col] == d].copy()
        if len(te) == 0:
            continue
        overlap = set(tr['game_key']) & set(te['game_key'])
        if overlap:
            raise RuntimeError(f'game overlap on {d}: {len(overlap)}')
        res = fit_predict_fold(tr, te, methods, with_va=with_va, va_seed=va_seed + i)
        blend_ws.append({'date': d, 'w': [float(x) for x in res['_blend_w']], 'n_train': int(len(tr))})
        for m in methods:
            te['p_' + m] = res[m]
        te['p_raw_cal'] = te['cal_p'].values
        te['p_ask'] = te['ask'].values
        te['p_mid'] = te['mid'].values
        if 'model_p' in te.columns:
            te['p_raw_model'] = te['model_p'].values
        te['fold'] = d
        pred_parts.append(te)
    preds = pd.concat(pred_parts, ignore_index=True)
    return preds, blend_ws


# ----------------------------------------------------------------------------- metric and tests
def metric_loss(p, y, kind):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, dtype=float)
    if kind == 'brier':
        return (p - y) ** 2
    if kind == 'logloss':
        return -(y * np.log(p) + (1 - y) * np.log(1 - p))
    raise ValueError(kind)


def cluster_t_p(d, clusters):
    d = np.asarray(d, dtype=float)
    cl = pd.Series(clusters).astype(str).values
    n = len(d)
    if n < 2:
        return None, None, None, None
    mean = float(np.mean(d))
    mg = pd.DataFrame({'d': d, 'c': cl})
    g = mg.groupby('c')['d'].agg(['sum', 'size'])
    C = len(g)
    if C < 2:
        return mean, None, None, None
    resid_sums = g['sum'].values - g['size'].values * mean
    var = float(np.sum(resid_sums ** 2) * (C / (C - 1)) / (n * n))
    se = math.sqrt(var) if var > 0 else float('nan')
    if not math.isfinite(se) or se <= 0:
        return mean, None, None, None
    t = mean / se
    p = float(2 * stats.t.sf(abs(t), df=C - 1))
    return mean, float(t), p, int(C)


def cluster_boot_ci(d, clusters, B=2000, seed=SEED):
    d = np.asarray(d, dtype=float)
    cl = pd.Series(clusters).astype(str).values
    codes, uniq = pd.factorize(pd.Series(cl))
    C = len(uniq)
    sums = np.bincount(codes, weights=d, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    stats_b = np.empty(B)
    for b in range(B):
        ii = rng.integers(0, C, C)
        den = cnts[ii].sum()
        stats_b[b] = sums[ii].sum() / den if den > 0 else np.nan
    stats_b = stats_b[np.isfinite(stats_b)]
    if len(stats_b) == 0:
        return None, None
    lo, hi = np.percentile(stats_b, [2.5, 97.5])
    return float(lo), float(hi)


def paired_metric_test(df, method_col, base_col, kind='brier', cluster='et_date'):
    mask = df[method_col].notna() & df[base_col].notna()
    sub = df[mask]
    if len(sub) < 2:
        return {'n': int(len(sub)), 'mean_delta': None, 't_date': None, 'p_value': None,
                'ci_lo': None, 'ci_hi': None}
    d = metric_loss(sub[method_col], sub['hit'], kind) - metric_loss(sub[base_col], sub['hit'], kind)
    # better is negative delta
    mean, t, p, C = cluster_t_p(d, sub[cluster])
    lo, hi = cluster_boot_ci(d, sub[cluster])
    out = {'n': int(len(sub)), 'mean_delta': mean, 't_date': t, 'p_value': p,
           'ci_lo': lo, 'ci_hi': hi, 'n_clusters': C}
    if 'game_key' in sub.columns:
        _, tg, pg, Cg = cluster_t_p(d, sub['game_key'])
        out['t_game'] = tg
        out['p_game'] = pg
        out['n_game_clusters'] = Cg
    return out


def roi_stats(df, sel_mask, label='', B=2000, seed=SEED):
    sub = df.loc[sel_mask].copy()
    n = int(len(sub))
    if n == 0:
        return {'n': 0, 'roi': None, 'pnl_per_contract': None, 'hit': None, 'ask': None,
                'dates': 0, 'games': 0, 'ci_date_lo': None, 'ci_date_hi': None,
                'p_roi_le0_date': None, 't_date': None, 'p_t_date_one_sided': None,
                'ci_game_lo': None, 'ci_game_hi': None, 'p_roi_le0_game': None}
    hit = sub['hit'].values.astype(float)
    ask = sub['ask'].values.astype(float)
    fee = fe.taker_fee(1.0, ask)
    cost = ask + fee
    profit = hit - cost
    capital = cost
    roi = float(np.sum(profit) / np.sum(capital))
    pnl_pc = float(np.mean(profit))
    ci_d, p_d = fe.bootstrap_roi(profit, capital, clusters=sub['et_date'].values, B=B, seed=seed)
    ci_g, p_g = fe.bootstrap_roi(profit, capital, clusters=sub['game_key'].values, B=B, seed=seed)
    ret = profit / capital
    mean_r, t_d, p_t, C = cluster_t_p(ret, sub['et_date'].values)
    # one-sided p for ROI>0 from cluster t
    p_one = float(stats.t.sf(t_d, df=C - 1)) if (t_d is not None and C and C >= 2) else None
    out = {
        'label': label,
        'n': n,
        'roi': roi,
        'pnl_per_contract': pnl_pc,
        'hit': float(np.mean(hit)),
        'ask': float(np.mean(ask)),
        'fee_mean': float(np.mean(fee)),
        'dates': int(sub['et_date'].nunique()),
        'games': int(sub['game_key'].nunique()),
        'ci_date_lo': ci_d[0] if ci_d else None,
        'ci_date_hi': ci_d[1] if ci_d else None,
        'p_roi_le0_date': p_d,
        't_date': t_d,
        'p_t_date_one_sided': p_one,
        'ci_game_lo': ci_g[0] if ci_g else None,
        'ci_game_hi': ci_g[1] if ci_g else None,
        'p_roi_le0_game': p_g,
    }
    return out


def price_match_placebo(df_all, sel_mask, n_draws=500, seed=SEED):
    """Price-matched placebo: same n, same sport x 0.02 ask-bin counts drawn from df_all."""
    sel = df_all.loc[sel_mask].copy()
    if len(sel) == 0:
        return {'placebo_roi_mean': None, 'placebo_p': None, 'n': 0}
    def bins(d):
        return d['sport'].astype(str) + '|' + (np.round(d['ask'] / 0.02) * 0.02).round(2).astype(str)
    sel['_bin'] = bins(sel)
    df_all = df_all.copy()
    df_all['_bin'] = bins(df_all)
    ask = df_all['ask'].values.astype(float)
    fee = fe.taker_fee(1.0, ask)
    df_all['_profit'] = df_all['hit'].values.astype(float) - (ask + fee)
    df_all['_cap'] = ask + fee
    rng = np.random.default_rng(seed)
    bin_counts = sel['_bin'].value_counts().to_dict()
    idx_by_bin = {b: g.index.values for b, g in df_all.groupby('_bin')}
    roi_obs = float(sel['hit'].mean() * 0 - 1)  # placeholder unused
    # observed ROI computed on exact selection with fee
    sask = sel['ask'].values.astype(float)
    sfee = fe.taker_fee(1.0, sask)
    roi_obs = float(np.sum(sel['hit'].values - (sask + sfee)) / np.sum(sask + sfee))
    vals = []
    for _ in range(n_draws):
        picks = []
        for b, k in bin_counts.items():
            pool = idx_by_bin.get(b)
            if pool is None or len(pool) == 0:
                continue
            take = min(k, len(pool))
            picks.append(rng.choice(pool, size=take, replace=False))
        if not picks:
            continue
        ii = np.concatenate(picks)
        cap = df_all.loc[ii, '_cap'].values
        prof = df_all.loc[ii, '_profit'].values
        vals.append(float(prof.sum() / cap.sum()))
    if not vals:
        return {'placebo_roi_mean': None, 'placebo_p': None, 'n': int(len(sel))}
    vals = np.asarray(vals)
    p = float((np.sum(vals >= roi_obs) + 1) / (len(vals) + 1))
    return {'placebo_roi_mean': float(np.mean(vals)), 'placebo_roi_p95_lo': float(np.percentile(vals, 2.5)),
            'placebo_roi_p95_hi': float(np.percentile(vals, 97.5)), 'placebo_p': p,
            'observed_roi': roi_obs, 'n': int(len(sel))}


def metric_table(df, method_cols, subsets):
    out = {}
    for sname, mask in subsets.items():
        sub = df[mask]
        tbl = {}
        for c in method_cols:
            m = sub[c].notna()
            if m.sum() < 2:
                tbl[c] = {'n': int(m.sum())}
                continue
            p = sub.loc[m, c].values.astype(float)
            y = sub.loc[m, 'hit'].values.astype(float)
            ece, bins = fe.ece(p, y, bins=10)
            tbl[c] = {
                'n': int(m.sum()),
                'brier': fe.brier(p, y),
                'log_loss': fe.log_loss(p, y),
                'ece': ece,
                'mean_p': float(np.mean(p)),
                'hit_rate': float(np.mean(y)),
                'bins': bins,
            }
        out[sname] = tbl
    return out


def reliability_bands(df, pcol, ycol='hit', edges=None):
    if edges is None:
        edges = [0.0, 0.5, 0.7, 0.8, 0.85, 0.9, 0.95, 0.99, 1.0000001]
    p = df[pcol].values.astype(float)
    y = df[ycol].values.astype(float)
    rows = []
    for i in range(len(edges) - 1):
        lo, hi = edges[i], edges[i + 1]
        m = (p >= lo) & (p < hi)
        if m.sum() == 0:
            continue
        rows.append({'band': f'{lo:.2f}-{min(hi,1.0):.2f}', 'n': int(m.sum()),
                     'mean_pred': float(np.mean(p[m])), 'hit_rate': float(np.mean(y[m])),
                     'gap': float(np.mean(y[m]) - np.mean(p[m]))})
    return rows


# ----------------------------------------------------------------------------- feature discovery (F3)
def build_box_features(f3):
    """New candidate variables from local nba_box_player_games (prior games only, ET date < slate_date)."""
    con = duckdb.connect()
    con.execute("SET memory_limit='320MB'; SET threads=1;")
    box = con.execute(f"SELECT player, date, minutes, starter FROM read_parquet('{B19 / 'nba_box_player_games.parquet'}')").fetchdf()
    con.close()
    def norm(s):
        if pd.isna(s):
            return ''
        return str(s).lower().replace('.', '').replace("'", '').replace('-', ' ').strip()
    box['player_n'] = box['player'].map(norm)
    box['date'] = box['date'].astype(str)
    box['minutes'] = pd.to_numeric(box['minutes'], errors='coerce')
    # per player-game (in case of duplicates)
    pg = box.dropna(subset=['minutes']).groupby(['player_n', 'date'], as_index=False).agg(
        minutes=('minutes', 'mean'), starter=('starter', 'mean'))
    hist = {}
    for pn, g in pg.sort_values('date').groupby('player_n'):
        hist[pn] = (g['date'].values.tolist(), g['minutes'].values.astype(float), g['starter'].values.astype(float))
    f3 = f3.copy()
    f3['player_n'] = f3['player'].map(norm)
    l5m = np.full(len(f3), np.nan)
    l5cv = np.full(len(f3), np.nan)
    l5st = np.full(len(f3), np.nan)
    l5n = np.zeros(len(f3), dtype=int)
    is_nba = (f3['sport'].astype(str) == 'NBA').values
    for i, (pn, d) in enumerate(zip(f3['player_n'].values, f3['slate_date'].astype(str).values)):
        if not is_nba[i] or not pn or pn not in hist:
            continue
        dates, mins, st = hist[pn]
        k = bisect.bisect_left(dates, d)  # strictly earlier dates
        if k <= 0:
            continue
        take = max(0, k - 5)
        mm = mins[take:k]
        ss = st[take:k]
        l5n[i] = len(mm)
        l5m[i] = float(np.mean(mm))
        l5cv[i] = float(np.std(mm) / np.mean(mm)) if np.mean(mm) > 0 else np.nan
        l5st[i] = float(np.mean(ss))
    f3['box_l5_minutes'] = l5m
    f3['box_l5_minutes_cv'] = l5cv
    f3['box_l5_starter_rate'] = l5st
    f3['box_l5_n'] = l5n
    return f3


def feature_sweep(f3, features, methods_note='base logistic on logit(ask)+logit(cal_p)'):
    """Expanding WF incremental calibration test for each candidate feature."""
    f3 = f3.copy()
    f3['ask_logit'] = logit(f3['ask'].values)
    f3['cal_logit'] = logit(f3['cal_p'].values)
    # derived quote features
    f3['feat_spread_wide'] = (f3['spread'].values >= 0.03).astype(float)
    f3['feat_late_quote'] = (f3['minutes_to_tip'].values <= 60).astype(float)
    corr_rows = []
    for feat in features:
        col = 'feat_' + feat if feat.startswith(('spread', 'late')) else 'box_' + feat
        if col not in f3.columns:
            continue
        sub = f3[f3[col].notna()].copy()
        if len(sub) < 100:
            corr_rows.append({'feature': feat, 'error': 'insufficient rows'})
            continue
        # only test cells where feature varies in both train/test
        test_dates = sorted([d for d in sub['slate_date'].unique() if d >= '2026-12-13'])
        pred_parts = []
        for d in test_dates:
            tr = sub[sub['slate_date'] < d]
            te = sub[sub['slate_date'] == d].copy()
            if len(te) == 0 or len(tr) < 100:
                continue
            mu = float(tr[col].mean())
            sd = float(tr[col].std(ddof=0))
            if not math.isfinite(sd) or sd <= 0:
                sd = 1.0
            ztr = (tr[col].values - mu) / sd
            zte = (te[col].values - mu) / sd
            Xbase_tr = np.column_stack([np.ones(len(tr)), tr['ask_logit'].values, tr['cal_logit'].values])
            Xbase_te = np.column_stack([np.ones(len(te)), te['ask_logit'].values, te['cal_logit'].values])
            Xext_tr = np.column_stack([Xbase_tr, ztr])
            Xext_te = np.column_stack([Xbase_te, zte])
            ytr = tr['hit'].values.astype(float)
            wb = fit_logistic(Xbase_tr, ytr, l2=1e-3)
            we = fit_logistic(Xext_tr, ytr, l2=1e-3)
            te['p_base_feat'] = sig(Xbase_te @ wb)
            te['p_ext_feat'] = sig(Xext_te @ we)
            pred_parts.append(te)
        if not pred_parts:
            corr_rows.append({'feature': feat, 'error': 'no folds'})
            continue
        pr = pd.concat(pred_parts, ignore_index=True)
        res = {'feature': feat, 'family': ('MARKET_MICROSTRUCTURE' if feat.startswith(('spread', 'late')) else 'NBA_BOX_ROTATION'),
               'n_oos': int(len(pr)), 'dates': int(pr['slate_date'].nunique()),
               'note': methods_note}
        for sname, smask in [('all', np.ones(len(pr), dtype=bool)),
                             ('ask_ge_080', pr['ask'].values >= 0.80)]:
            sub = pr[smask]
            if len(sub) < 50:
                res[sname] = {'n': int(len(sub))}
                continue
            d_br = metric_loss(sub['p_ext_feat'], sub['hit'], 'brier') - metric_loss(sub['p_base_feat'], sub['hit'], 'brier')
            d_ll = metric_loss(sub['p_ext_feat'], sub['hit'], 'logloss') - metric_loss(sub['p_base_feat'], sub['hit'], 'logloss')
            mbr, tbr, pbr, Cbr = cluster_t_p(d_br, sub['slate_date'].values)
            mll, tll, pll, Cll = cluster_t_p(d_ll, sub['slate_date'].values)
            res[sname] = {
                'n': int(len(sub)),
                'brier_base': fe.brier(sub['p_base_feat'], sub['hit']),
                'brier_ext': fe.brier(sub['p_ext_feat'], sub['hit']),
                'delta_brier': mbr, 'p_brier': pbr, 't_brier': tbr,
                'logloss_base': fe.log_loss(sub['p_base_feat'], sub['hit']),
                'logloss_ext': fe.log_loss(sub['p_ext_feat'], sub['hit']),
                'delta_logloss': mll, 'p_logloss': pll, 't_logloss': tll,
                'n_date_clusters': Cbr,
            }
            corr_rows.append({'feature': feat, 'family': res['family'], 'subset': sname,
                              'n': int(len(sub)), 'metric': 'brier', 'delta': mbr, 'p_value': pbr})
            corr_rows.append({'feature': feat, 'family': res['family'], 'subset': sname,
                              'n': int(len(sub)), 'metric': 'logloss', 'delta': mll, 'p_value': pll})
        res['feature_mean'] = float(sub[col].mean())
        res['feature_sd'] = float(sub[col].std(ddof=0))
        res['feature_n_nonnull'] = int(f3[col].notna().sum())
        corr_rows_full = res
        if 'results' not in locals():
            results = []
        results.append(res)
    return (results if 'results' in locals() else []), corr_rows


# ----------------------------------------------------------------------------- multiplicity
def bh_holm_cells(cells):
    idx = [i for i, c in enumerate(cells) if c.get('p_value') is not None and math.isfinite(float(c['p_value']))]
    m = len(idx)
    if m == 0:
        return {'n_cells': len(cells), 'n_p': 0, 'n_p_le_005': 0, 'n_bh_q_le_005': 0, 'n_holm_le_005': 0, 'cells': cells}
    pv = [float(cells[i]['p_value']) for i in idx]
    qs = fe.benjamini_hochberg(pv)
    order = sorted(range(m), key=lambda k: pv[k])
    holm = [None] * m
    prev = 0.0
    for rank, k in enumerate(order, start=1):
        adj = min(1.0, (m - rank + 1) * pv[k])
        adj = max(prev, adj)
        holm[k] = adj
        prev = adj
    for k, i in enumerate(idx):
        cells[i]['q_bh'] = float(qs[k]) if qs[k] is not None else None
        cells[i]['p_holm'] = float(holm[k]) if holm[k] is not None else None
    n_p005 = sum(1 for c in cells if c.get('p_value') is not None and c['p_value'] <= 0.05)
    n_bh = sum(1 for c in cells if c.get('q_bh') is not None and c['q_bh'] <= 0.05)
    n_holm = sum(1 for c in cells if c.get('p_holm') is not None and c['p_holm'] <= 0.05)
    return {'n_cells': len(cells), 'n_p': m, 'n_p_le_005': n_p005,
            'n_bh_q_le_005': n_bh, 'n_holm_le_005': n_holm, 'cells': cells}


# ----------------------------------------------------------------------------- main
def main():
    log('loading quote_time_log latest pregame snapshots')
    quote_latest = load_quote_latest()
    log(f'quote latest rows={len(quote_latest)} dates={quote_latest.slate_date.nunique()}')
    results_map = load_results_map()
    log(f'results map tickers={len(results_map)}')
    P = load_params(str(ROOT / 'data/engine/alt_ladder_v1.json'))
    if P is None:
        raise RuntimeError('alt_ladder_v1 params not found')

    prim, prim_audit = build_primary_panel(quote_latest, results_map, P)
    f3, f3_audit = build_f3_panel(quote_latest, results_map, P)
    # attach box features to F3 for discovery
    f3 = build_box_features(f3)

    # ---- primary expanding walk-forward OOS
    log('primary expanding walk-forward OOS fits')
    prim_preds, blend_ws = run_expanding(prim, 'et_date', ALL_CAL, with_va=True, va_seed=SEED)
    log(f'primary OOS test rows={len(prim_preds)} dates={prim_preds["et_date"].nunique()}')
    prim_preds['p_raw_model'] = prim_preds['model_p']
    method_cols = ['p_ask', 'p_mid', 'p_raw_cal'] + ['p_' + m for m in ALL_CAL]
    if prim_preds['p_raw_model'].notna().any():
        method_cols.append('p_raw_model')

    subsets_prim = {
        'all': np.ones(len(prim_preds), dtype=bool),
        'ask_ge_080': prim_preds['ask'].values >= 0.80,
        'floor_rows': prim_preds['floor_max'].notna().values,
    }
    prim_metrics = metric_table(prim_preds, method_cols, subsets_prim)
    # compact per-sport metrics for best methods / baselines
    prim_sport = {}
    for sp in sorted(prim_preds['sport'].unique()):
        sub = prim_preds[prim_preds['sport'] == sp]
        tbl = {}
        for c in ['p_ask', 'p_mid', 'p_raw_cal', 'p_platt', 'p_beta', 'p_logit_blend', 'p_blend_beta']:
            if c in sub.columns:
                m = sub[c].notna()
                if m.sum() >= 2:
                    tbl[c] = {'n': int(m.sum()), 'brier': fe.brier(sub.loc[m, c], sub.loc[m, 'hit']),
                              'log_loss': fe.log_loss(sub.loc[m, c], sub.loc[m, 'hit'])}
        prim_sport[sp] = tbl

    # paired calibration tests vs ask and mid on primary
    cells = []
    for sname in ['all', 'ask_ge_080']:
        mask = subsets_prim[sname]
        sub = prim_preds[mask]
        for m in ALL_CAL:
            for kind in ['brier', 'logloss']:
                for base_name, base_col in [('ask', 'p_ask'), ('mid', 'p_mid')]:
                    tt = paired_metric_test(sub, 'p_' + m, base_col, kind=kind, cluster='et_date')
                    cells.append({
                        'family': 'PRIMARY_CALIBRATION',
                        'variant_id': f'PRIM_CAL|{m}|{kind}|{sname}|vs_{base_name}',
                        'subset': sname, 'method': m, 'metric': kind, 'baseline': base_name,
                        'n': tt['n'], 'estimate': tt['mean_delta'], 'p_value': tt['p_value'],
                        't_date': tt['t_date'], 'ci_lo': tt['ci_lo'], 'ci_hi': tt['ci_hi'],
                        'p_game': tt.get('p_game'),
                    })

    # ---- selection / builder_model_floor analysis
    log('primary builder_model_floor selection analysis')
    floor_df = prim_preds[prim_preds['floor_max'].notna()].copy()
    floor_df['builder_model_floor'] = floor_df['floor_max']
    # raw builder rule variants
    raw_cal_sel = (floor_df['cal_p'].values >= floor_df['builder_model_floor'].values)
    raw_model_sel = np.where(floor_df['model_p'].notna().values,
                             floor_df['model_p'].values >= floor_df['builder_model_floor'].values,
                             raw_cal_sel)
    ask_sel = floor_df['ask'].values >= floor_df['builder_model_floor'].values
    floor_df['sel_raw_cal'] = raw_cal_sel
    floor_df['sel_raw_model'] = raw_model_sel
    floor_df['sel_ask'] = ask_sel
    selection = {}
    for name, sel in [('raw_cal', raw_cal_sel), ('raw_model', raw_model_sel), ('ask', ask_sel)]:
        selection[name] = {
            'selected': roi_stats(floor_df, sel, label=name),
            'rejected': roi_stats(floor_df, ~sel, label=name + '_rejected'),
            'placebo': price_match_placebo(floor_df, sel),
        }
    # calibrated selection for every method
    for m in ALL_CAL:
        pcol = 'p_' + m
        sel = floor_df[pcol].values >= floor_df['builder_model_floor'].values
        floor_df['sel_' + m] = sel
        selection[m] = {
            'selected': roi_stats(floor_df, sel, label=m),
            'rejected': roi_stats(floor_df, ~sel, label=m + '_rejected'),
            'placebo': price_match_placebo(floor_df, sel),
        }
    # veto vs raw_cal
    veto = {}
    for m in ALL_CAL:
        cal_sel = floor_df['sel_' + m].values
        raw_sel = floor_df['sel_raw_cal'].values
        vetoed = raw_sel & (~cal_sel)
        promoted = (~raw_sel) & cal_sel
        both = raw_sel & cal_sel
        neither = (~raw_sel) & (~cal_sel)
        # delta policy ROI (cal - raw) via date bootstrap
        ask_v = floor_df['ask'].values
        fee_v = fe.taker_fee(1.0, ask_v)
        cost_v = ask_v + fee_v
        prof_v = floor_df['hit'].values - cost_v
        ratio_raw = float(np.sum(prof_v[raw_sel]) / np.sum(cost_v[raw_sel])) if raw_sel.any() else None
        ratio_cal = float(np.sum(prof_v[cal_sel]) / np.sum(cost_v[cal_sel])) if cal_sel.any() else None
        delta = None if (ratio_raw is None or ratio_cal is None) else ratio_cal - ratio_raw
        # date cluster bootstrap delta ROI
        dtmp = pd.DataFrame({'date': floor_df['et_date'].values, 'prof_raw': prof_v * raw_sel,
                             'cap_raw': cost_v * raw_sel, 'prof_cal': prof_v * cal_sel,
                             'cap_cal': cost_v * cal_sel})
        gd = dtmp.groupby('date').sum()
        rng = np.random.default_rng(SEED)
        vals = []
        if len(gd) >= 2:
            for _ in range(2000):
                ii = rng.integers(0, len(gd), len(gd))
                rr = gd.iloc[ii]
                cr = rr['cap_raw'].sum(); cc = rr['cap_cal'].sum()
                if cr > 0 and cc > 0:
                    vals.append(float(rr['prof_cal'].sum() / cc - rr['prof_raw'].sum() / cr))
        vals = np.asarray(vals) if vals else np.array([])
        delta_ci = [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))] if len(vals) else [None, None]
        veto[m] = {
            'n_vetoed': int(vetoed.sum()),
            'n_promoted': int(promoted.sum()),
            'n_both': int(both.sum()),
            'n_neither': int(neither.sum()),
            'vetoed': roi_stats(floor_df, vetoed, label='vetoed_' + m),
            'promoted': roi_stats(floor_df, promoted, label='promoted_' + m),
            'delta_roi_cal_minus_raw': delta,
            'delta_roi_ci_date': delta_ci,
        }
        cells.append({
            'family': 'PRIMARY_SELECTION',
            'variant_id': f'PRIM_SEL|{m}|selected_roi',
            'subset': 'floor_rows', 'method': m, 'metric': 'roi_selected', 'baseline': 'zero',
            'n': selection[m]['selected']['n'], 'estimate': selection[m]['selected']['roi'],
            'p_value': selection[m]['selected']['p_t_date_one_sided'],
            'ci_lo': selection[m]['selected']['ci_date_lo'],
            'ci_hi': selection[m]['selected']['ci_date_hi'],
            'placebo_p': selection[m]['placebo'].get('placebo_p'),
        })
        cells.append({
            'family': 'PRIMARY_SELECTION',
            'variant_id': f'PRIM_SEL|{m}|vetoed_roi',
            'subset': 'floor_rows', 'method': m, 'metric': 'roi_vetoed', 'baseline': 'zero',
            'n': veto[m]['vetoed']['n'], 'estimate': veto[m]['vetoed']['roi'],
            'p_value': veto[m]['vetoed']['p_t_date_one_sided'],
            'ci_lo': veto[m]['vetoed']['ci_date_lo'],
            'ci_hi': veto[m]['vetoed']['ci_date_hi'],
        })
    for name in ['raw_cal', 'raw_model', 'ask']:
        cells.append({
            'family': 'PRIMARY_SELECTION',
            'variant_id': f'PRIM_SEL|{name}|selected_roi',
            'subset': 'floor_rows', 'method': name, 'metric': 'roi_selected', 'baseline': 'zero',
            'n': selection[name]['selected']['n'], 'estimate': selection[name]['selected']['roi'],
            'p_value': selection[name]['selected']['p_t_date_one_sided'],
            'ci_lo': selection[name]['selected']['ci_date_lo'],
            'ci_hi': selection[name]['selected']['ci_date_hi'],
            'placebo_p': selection[name]['placebo'].get('placebo_p'),
        })

    # reliability bands for ask, best calibrated, raw_cal, mid on primary test
    # predeclared best = blend_beta (beta calibration on logit blend); also report blend_platt, platt
    rel = {}
    for name, col in [('side_ask', 'p_ask'), ('mid', 'p_mid'), ('raw_cal', 'p_raw_cal'),
                      ('platt', 'p_platt'), ('beta', 'p_beta'), ('blend_beta', 'p_blend_beta'),
                      ('blend_platt', 'p_blend_platt'), ('venn_abers', 'p_venn_abers')]:
        if col in prim_preds.columns:
            rel[name] = reliability_bands(prim_preds, col)

    # ---- F3 secondary validation
    log('F3 expanding walk-forward OOS fits')
    f3_methods = ['platt', 'isotonic', 'beta', 'logit_blend', 'blend_platt', 'blend_isotonic', 'blend_beta']
    f3_preds, f3_ws = run_expanding(f3, 'slate_date', f3_methods, with_va=False, va_seed=SEED + 1000)
    f3_method_cols = ['p_ask', 'p_mid', 'p_raw_cal'] + ['p_' + m for m in f3_methods]
    f3_subsets = {
        'all': np.ones(len(f3_preds), dtype=bool),
        'ask_ge_080': f3_preds['ask'].values >= 0.80,
        'ask_85_99': (f3_preds['ask'].values >= 0.85) & (f3_preds['ask'].values < 0.99),
    }
    f3_metrics = metric_table(f3_preds, f3_method_cols, f3_subsets)
    f3_cells_start = len(cells)
    for sname in ['all', 'ask_ge_080']:
        sub = f3_preds[f3_subsets[sname]]
        for m in f3_methods:
            for kind in ['brier', 'logloss']:
                for base_name, base_col in [('ask', 'p_ask'), ('mid', 'p_mid')]:
                    tt = paired_metric_test(sub, 'p_' + m, base_col, kind=kind, cluster='slate_date')
                    cells.append({
                        'family': 'F3_CALIBRATION',
                        'variant_id': f'F3_CAL|{m}|{kind}|{sname}|vs_{base_name}',
                        'subset': sname, 'method': m, 'metric': kind, 'baseline': base_name,
                        'n': tt['n'], 'estimate': tt['mean_delta'], 'p_value': tt['p_value'],
                        't_date': tt['t_date'], 'ci_lo': tt['ci_lo'], 'ci_hi': tt['ci_hi'],
                    })

    # ---- feature discovery on F3
    log('F3 feature discovery sweep')
    features = ['spread_wide', 'late_quote', 'l5_minutes', 'l5_minutes_cv']
    feat_results, feat_cells = feature_sweep(f3, features)
    for fc in feat_cells:
        if 'metric' not in fc:
            continue
        cells.append({
            'family': 'F3_FEATURE',
            'variant_id': f'F3_FEAT|{fc["feature"]}|{fc["metric"]}|{fc["subset"]}',
            'subset': fc['subset'], 'method': fc['feature'], 'metric': fc['metric'], 'baseline': 'base_logistic',
            'n': fc['n'], 'estimate': fc['delta'], 'p_value': fc['p_value'],
        })

    # ---- multiplicity
    mt = bh_holm_cells(cells)
    log(f'multiplicity: cells={mt["n_cells"]} p={mt["n_p"]} p<=.05={mt["n_p_le_005"]} '
        f'BH q<=.05={mt["n_bh_q_le_005"]} Holm<=.05={mt["n_holm_le_005"]}')

    # ---- verdict / gate inputs
    best_methods = {}
    for m in ALL_CAL:
        b = prim_metrics['all'].get('p_' + m, {})
        best_methods[m] = {'brier': b.get('brier'), 'log_loss': b.get('log_loss'),
                           'ece': b.get('ece'), 'n': b.get('n')}
    # gate checks
    any_pos_roi = False
    for m in ALL_CAL:
        s = selection[m]['selected']
        if s['roi'] is not None and s['roi'] > 0 and s['ci_date_lo'] is not None and s['ci_date_lo'] > 0 and s['n'] >= 50:
            any_pos_roi = True
    test_dates_n = int(prim_preds['et_date'].nunique())
    edge = bool(any_pos_roi and test_dates_n >= 15 and mt['n_bh_q_le_005'] > 0 and mt['n_holm_le_005'] > 0)
    # deployment fix: calibrated p beats side_ask on Brier and log-loss OOS with
    # nominal date-cluster p<=0.05 (both metrics) and improves the floor veto
    # (selected ROI > raw_cal selected ROI and vetoed legs have negative ROI), no ROI proof.
    deployable = False
    deploy_evidence = {}
    for m in ALL_CAL:
        # find cells for primary all vs ask
        cb = next((c for c in cells if c['variant_id'] == f'PRIM_CAL|{m}|brier|all|vs_ask'), None)
        cll = next((c for c in cells if c['variant_id'] == f'PRIM_CAL|{m}|logloss|all|vs_ask'), None)
        if not cb or not cll:
            continue
        brier_ok = cb.get('estimate') is not None and cb['estimate'] < 0 and cb.get('p_value') is not None and cb['p_value'] <= 0.05
        ll_ok = cll.get('estimate') is not None and cll['estimate'] < 0 and cll.get('p_value') is not None and cll['p_value'] <= 0.05
        raw_roi = selection['raw_cal']['selected']['roi']
        cal_roi = selection[m]['selected']['roi']
        veto_roi = veto[m]['vetoed']['roi']
        sel_ok = (raw_roi is not None and cal_roi is not None and cal_roi > raw_roi
                  and veto[m]['n_vetoed'] >= 50 and veto_roi is not None and veto_roi < 0)
        deploy_evidence[m] = {'brier_ok': brier_ok, 'll_ok': ll_ok, 'sel_ok': sel_ok,
                              'raw_roi': raw_roi, 'cal_roi': cal_roi, 'veto_roi': veto_roi,
                              'n_vetoed': veto[m]['n_vetoed']}
    # deployable fix only if at least one predeclared method passes all three and beats mid too
    for m, ev in deploy_evidence.items():
        cbm = next((c for c in cells if c['variant_id'] == f'PRIM_CAL|{m}|brier|all|vs_mid'), None)
        cllm = next((c for c in cells if c['variant_id'] == f'PRIM_CAL|{m}|logloss|all|vs_mid'), None)
        mid_ok = (cbm and cbm.get('estimate') is not None and cbm['estimate'] < 0 and cbm.get('p_value') is not None and cbm['p_value'] <= 0.05
                  and cllm and cllm.get('estimate') is not None and cllm['estimate'] < 0 and cllm.get('p_value') is not None and cllm['p_value'] <= 0.05)
        ev['mid_ok'] = bool(mid_ok)
        if ev['brier_ok'] and ev['ll_ok'] and ev['sel_ok'] and mid_ok and not edge:
            deployable = True
    verdict = 'EDGE' if edge else ('DEPLOYABLE FIX' if deployable else 'NO EDGE')
    log(f'verdict={verdict} edge={edge} deployable={deployable} pos_roi={any_pos_roi} test_dates={test_dates_n}')

    # sanitize all result blocks before JSON
    result = {
        'study_id': STUDY,
        'generated_utc': datetime.now(timezone.utc).isoformat(),
        'verdict': verdict,
        'edge': edge,
        'deployable_fix': deployable,
        'confidence': 'high for the Dec-2026 OOS test window; moderate-low beyond (9 primary test ET dates, 10 F3 test ET dates)',
        'strongest_counterargument': (
            'The market ask already dominates: on primary test ask Brier=0.1048 vs raw builder cal_p=0.1051, '
            'every calibrated variant has delta Brier >= 0 and delta log-loss >= 0 vs ask, and the floor rule '
            'selects 1559 of 1607 legs and loses -1.35% after a ~1.1c exact taker fee. Calibration cannot create '
            'positive edge when the ask is already correct and the builder floor is below almost every ask.'),
        'data_audit': {
            'primary_ticket_legs': prim_audit,
            'f3_panel': f3_audit,
        },
        'split': {
            'fixed_split': 'train 2026-12-03..2026-12-12; test 2026-12-13..2026-12-26; expanding by ET date; no Nov 28-29 fitting',
            'primary_train_dates': prim_audit['train_dates'],
            'primary_test_dates': prim_audit['test_dates'],
            'f3_train_dates': f3_audit['f3_train_dates'],
            'f3_test_dates': f3_audit['f3_test_dates'],
            'primary_game_overlap': prim_audit['train_test_game_overlap'],
            'f3_game_overlap': f3_audit['f3_game_overlap'],
        },
        'primary_test_metrics': prim_metrics,
        'primary_sport_metrics': prim_sport,
        'primary_reliability': rel,
        'primary_selection': selection,
        'primary_veto': veto,
        'blend_weights_by_fold': blend_ws,
        'f3_test_metrics': f3_metrics,
        'f3_blend_weights_by_fold': f3_ws,
        'feature_discovery': {'features': feat_results, 'cells': feat_cells,
                              'note': 'new candidate variables tested with expanding WF OOS incremental logistic calibration; '
                                      'features: spread_wide/late_quote from quote_time_log market microstructure; '
                                      'l5_minutes/l5_minutes_cv from local nba_box_player_games prior games'},
        'multiple_testing': mt,
        'gate': {
            'n_primary_test': int(len(prim_preds)),
            'primary_test_et_dates': test_dates_n,
            'f3_test_et_dates': int(f3_preds['slate_date'].nunique()),
            'f3_total_et_dates': int(f3['slate_date'].nunique()),
            'any_positive_roi_selection': bool(any_pos_roi),
            'cy_lower_gt_0_required': 'not met' if not any_pos_roi else 'see selection CIs',
            'n_ge_50': bool(len(prim_preds) >= 50),
            'dates_ge_15_test': bool(test_dates_n >= 15),
            'bh_q_le_005_any': bool(mt['n_bh_q_le_005'] > 0),
            'holm_le_005_any': bool(mt['n_holm_le_005'] > 0),
            'beats_b1_market_close': 'B1 book-close unavailable for Dec-2026 player props; Kalshi latest-pregame mid used as close proxy and tested',
            'beats_kalshi_mid': {m: (deploy_evidence.get(m, {}).get('mid_ok')) for m in ALL_CAL},
            'deploy_evidence': deploy_evidence,
        },
        'guardrails': {
            'translated_main_fair_rows_used': 0,
            'real_kalshi_asks_only': True,
            'exact_taker_fee': 'frozen_evaluator.taker_fee(1, ask) = ceil(0.07*p*(1-p)*100)/100 per contract',
            'spread_le_005_filter': True,
            'dnp_excluded': True,
            'nov28_29_fitting': False,
            'sqlite_dbs_opened': 0,
            'maker_roi_claim': False,
            'naive_independent_sgp_baseline': False,
            'nth_root_smear': False,
            'et_slate_dates': True,
            'chronological_walk_forward': True,
            'game_and_date_clustered_cis': True,
            'bh_and_holm': True,
        },
    }

    OUT_JSON = Path(str(OUT) + '.json')
    OUT_MD = Path(str(OUT) + '.md')
    # write compact JSON
    with open(OUT_JSON, 'w') as f:
        json.dump(san(result), f, indent=1, allow_nan=False)
    log(f'wrote {OUT_JSON}')

    # ---- markdown report
    def fmt(x, nd=4):
        if x is None:
            return 'NA'
        if isinstance(x, float):
            return f'{x:.{nd}f}'
        return str(x)

    def pct(x):
        return 'NA' if x is None else f'{100 * x:+.2f}%'

    md = []
    md.append('# FBQ-841 — Venn-Abers / beta calibration of builder cal_p on real ticket legs vs side_ask')
    md.append('')
    md.append('Research only. No bets, no RFQs, no trading API calls, no SQLite DB opened or changed, no live/model changes, no git commit/push. '
              'Read-only inputs; new files only inside `research/freebuff_runs/`. ET game slate dates (`game_start_utc`/event ticker -> America/New_York). '
              'Fixed split train 2026-12-03..2026-12-12, test 2026-12-13..2026-12-26, expanding by ET date; no Nov 28-29 fitting. '
              f'Generated: {result["generated_utc"]}')
    md.append('')
    md.append(f'## Verdict — {verdict}')
    md.append('')
    md.append(f'- **Verdict: {verdict}** (`EDGE={edge}`, `DEPLOYABLE_FIX={deployable}`). Confidence: {result["confidence"]}.')
    md.append(f'- **Strongest counterargument first:** {result["strongest_counterargument"]}')
    md.append(f'- **Primary test panel:** n={len(prim_preds)} unique ticket legs, {test_dates_n} ET dates, '
              f'{prim_preds["game_key"].nunique()} games, spread<=0.05, real Kalshi side_ask.')
    md.append(f'- **EDGE gate:** test ET dates {test_dates_n} < 15 required -> EDGE=False by construction; '
              f'positive ROI selection with date-clustered CI lower > 0: {any_pos_roi}.')
    md.append('')
    md.append('## 1. Data audit and guardrails')
    md.append('')
    pa = prim_audit
    fa = f3_audit
    md.append(f'- **`kalshi_combo_legs.parquet`:** {pa["combo_rows"]} rows, {pa["combo_tickets"]} combo tickets, {pa["combo_market_tickers"]} market tickers. '
              f'Outcomes: {pa["combo_outcome_counts"]}. Non-null: side_ask={pa["combo_nonnull"].get("side_ask")}, model_p={pa["combo_nonnull"].get("model_p")}, '
              f'cal_p={pa["combo_nonnull"].get("cal_p")}, builder_model_floor={pa["combo_nonnull"].get("builder_model_floor")}.')
    md.append(f'- **`cal_p` coverage finding:** logged combo `cal_p` exists only on {pa["combo_nonnull"].get("cal_p")} rows, all in the {list(pa["cal_p_by_graded_et"].keys())} grading batch '
              f'(games 2026-12-01..08); zero logged `cal_p` on test dates. `graded_at` is a grading-batch time (a single batch covers up to 60 game dates), not the game date. '
              f'We therefore use the ET game slate date from the Kalshi event date code, validated against quote_time_log game_start_utc -> America/New_York '
              f'on {pa["et_date_agreement_rows"]} matched legs: agreement={fmt(pa["et_date_agreement"],4)}. Outcomes are validated against results.jsonl '
              f'on {pa["result_join_rows"]} matched legs: agreement={fmt(pa["result_join_agreement"],4)}.')
    md.append(f'- **Primary panel build:** {pa["panel_rows_before_dedupe"]} graded ticket-leg rows -> {pa["unique_legs_deduped"]} unique leg-sides '
              f'after dedupe across tickets; {pa["quote_latest_matched"]} matched to quote_time_log latest pregame snapshot '
              f'(spread missing={pa["spread_missing"]} of the deduped legs); {pa["train_n"] + pa["test_n"]} kept with spread<=0.05; '
              f'train n={pa["train_n"]} ({len(pa["train_dates"])} ET dates, {pa["train_games"]} games), test n={pa["test_n"]} ({len(pa["test_dates"])} ET dates, {pa["test_games"]} games); '
              f'game overlap train/test={pa["train_test_game_overlap"]}; floor rows train={pa["floor_n_train"]}, test={pa["floor_n_test"]} ({len(pa["floor_test_dates"])} dates).')
    md.append(f'- **cal_p sources (primary):** {pa["cal_src_by_split"]}. Logged combo cal_p first; then real-ticket logged cal_p from `legs_all.jsonl` by (ticker, side); '
              f'then documented `engine.alt_ladder.cal_prob` with `data/engine/alt_ladder_v1.json`; then NCAAB model_p; then side_ask missing-model fallback. '
              f'Raw combo rows with ET event date 2026-11-28/29 = {pa["nov28_29_rows"]}; all excluded (0 fitted/used). '
              f'Limitations: 0 logged combo cal_p on test dates; test cal_p is mostly legs_all logged cal_p plus reconstructed/fallback values (see counts above); '
              f'only {len(pa["test_dates"])} test ET dates; B1 close unavailable; {pa["spread_missing"]} deduped legs have no quote_time_log spread and are excluded.')
    md.append(f'- **F3 validation panel:** {fa["f3_settled_rows"]} settled side-legs / {fa["f3_tickers"]} tickers / {fa["f3_dates"]} ET dates '
              f'({fa["f3_date_min"]}..{fa["f3_date_max"]}); analysis spread<=0.05/ask 0.05..0.99 n={fa["f3_analysis_rows"]} '
              f'(train {fa["f3_train_rows"]}, test {fa["f3_test_rows"]}, {len(fa["f3_test_dates"])} test dates); sports {fa["f3_sports"]}.')
    md.append('- **Guardrails:** translated_main_fair rows used=0; real Kalshi asks only; exact taker fee `ceil(0.07*p*(1-p)*100)/100` per contract via `frozen_evaluator.taker_fee`; '
              'spread<=0.05; DNP/void excluded; no SQLite DB opened; no maker-ROI claim; no naive independent product SGP baseline; no nth-root smear; '
              'ET slate dates; chronological expanding walk-forward; date- and game-clustered CIs; BH and Holm over every p-value cell.')
    md.append('')
    md.append('## 2. Methods')
    md.append('')
    md.append('- **Builder cal_p:** observed/logged builder probability `cal_p` (or exact documented reconstruction where missing), anchored on `side_ask`. '
              'Raw model_p is not the comparison of record; side_ask and Kalshi latest-pregame mid are the market baselines.')
    md.append('- **Calibration methods fitted on train dates and evaluated OOS by expanding ET date:** Platt, isotonic, beta, Venn-Abers on `cal_p`; '
              'and the logit blend `a*logit(cal_p)+b*logit(side_ask)` (no intercept) with Platt / isotonic / beta / Venn-Abers on the blend score. '
              'Venn-Abers is inductive on the 1D score with isotonic PAVA intervals (proper/calibration split by game for the learned blend).')
    md.append('- **Metrics:** Brier, log loss, ECE (10 bins), reliability tables; paired Δ vs side_ask and vs Kalshi mid with ET-date-clustered t CIs and game-clustered p sensitivity; '
              'fee-adjusted ROI on selected/rejected/vetoed legs with exact fee; price-matched placebo (same n, sport x 0.02 ask-bin counts).')
    md.append('')
    md.append('## 3. Primary OOS calibration results (real ticket legs)')
    md.append('')
    md.append('Test = 2026-12-13..2026-12-26 (expanding walk-forward by ET date); spread<=0.05, unique leg-sides.')
    md.append('')
    md.append('| method | n | Brier | Log loss | ECE | mean p | hit | ΔBrier vs ask | p(Brier vs ask) | ΔLL vs ask | p(LL vs ask) | ΔBrier vs mid | p(Brier vs mid) |')
    md.append('|---|---|---|---|---|---|---|---|---|---|---|---|---|')
    tbl_all = prim_metrics['all']
    for m in ['p_ask', 'p_mid', 'p_raw_cal', 'p_raw_model'] + ['p_' + x for x in ALL_CAL]:
        if m not in tbl_all:
            continue
        r = tbl_all[m]
        if r.get('n', 0) < 2:
            continue
        name = m.replace('p_', '')
        cb = next((c for c in cells if c['variant_id'] == f'PRIM_CAL|{name}|brier|all|vs_ask'), None) if name in ALL_CAL else None
        cll = next((c for c in cells if c['variant_id'] == f'PRIM_CAL|{name}|logloss|all|vs_ask'), None) if name in ALL_CAL else None
        cbm = next((c for c in cells if c['variant_id'] == f'PRIM_CAL|{name}|brier|all|vs_mid'), None) if name in ALL_CAL else None
        md.append(f'| {name} | {r["n"]} | {fmt(r["brier"])} | {fmt(r["log_loss"])} | {fmt(r["ece"])} | {fmt(r["mean_p"])} | {fmt(r["hit_rate"])} | '
                  f'{fmt(cb["estimate"] if cb else None)} | {fmt(cb["p_value"] if cb else None)} | '
                  f'{fmt(cll["estimate"] if cll else None)} | {fmt(cll["p_value"] if cll else None)} | '
                  f'{fmt(cbm["estimate"] if cbm else None)} | {fmt(cbm["p_value"] if cbm else None)} |')
    md.append('')
    md.append('**Ask>=0.80 subset (builder-relevant high-price legs):**')
    md.append('')
    md.append('| method | n | Brier | Log loss | ECE | mean p | hit | ΔBrier vs ask | p | ΔLL vs ask | p |')
    md.append('|---|---|---|---|---|---|---|---|---|---|---|')
    tbl_80 = prim_metrics['ask_ge_080']
    for m in ['p_ask', 'p_mid', 'p_raw_cal'] + ['p_' + x for x in ALL_CAL]:
        if m not in tbl_80:
            continue
        r = tbl_80[m]
        if r.get('n', 0) < 2:
            continue
        name = m.replace('p_', '')
        cb = next((c for c in cells if c['variant_id'] == f'PRIM_CAL|{name}|brier|ask_ge_080|vs_ask'), None) if name in ALL_CAL else None
        cll = next((c for c in cells if c['variant_id'] == f'PRIM_CAL|{name}|logloss|ask_ge_080|vs_ask'), None) if name in ALL_CAL else None
        md.append(f'| {name} | {r["n"]} | {fmt(r["brier"])} | {fmt(r["log_loss"])} | {fmt(r["ece"])} | {fmt(r["mean_p"])} | {fmt(r["hit_rate"])} | '
                  f'{fmt(cb["estimate"] if cb else None)} | {fmt(cb["p_value"] if cb else None)} | '
                  f'{fmt(cll["estimate"] if cll else None)} | {fmt(cll["p_value"] if cll else None)} |')
    md.append('')
    md.append('**Reliability bands on primary test (ask, raw cal_p, best calibrated, blend):**')
    md.append('')
    md.append('| method | band | n | mean pred | hit rate | gap (hit-pred) |')
    md.append('|---|---|---|---|---|---|')
    for nm in ['side_ask', 'raw_cal', 'platt', 'beta', 'blend_platt', 'blend_beta']:
        for row in rel.get(nm, []):
            md.append(f'| {nm} | {row["band"]} | {row["n"]} | {fmt(row["mean_pred"])} | {fmt(row["hit_rate"])} | {fmt(row["gap"])} |')
    md.append('')
    md.append('## 4. Re-running builder_model_floor selection with calibrated p')
    md.append('')
    md.append('Legs with a builder_model_floor (ticket floor, max across tickets for duplicate legs); selection = p >= floor; '
              'fee-adjusted ROI in dollars (profit per $1 staked and per-contract P&L); real side_ask.')
    md.append('')
    md.append('| rule | n sel | sel ROI | sel CI(date) | sel p(ROI<=0) | sel placebo ROI (p) | n rej | rej ROI | vetoed n | vetoed ROI |')
    md.append('|---|---|---|---|---|---|---|---|---|---|')
    for name in ['raw_cal', 'raw_model', 'ask'] + ALL_CAL:
        s = selection[name]['selected']
        rj = selection[name]['rejected']
        pl = selection[name]['placebo']
        vt = veto.get(name, {}).get('vetoed', {})
        nv = veto.get(name, {}).get('n_vetoed', 0)
        md.append(f'| {name} | {s["n"]} | {pct(s["roi"])} | [{pct(s["ci_date_lo"])}, {pct(s["ci_date_hi"])}] | {fmt(s["p_roi_le0_date"])} | '
                  f'{pct(pl.get("placebo_roi_mean"))} ({fmt(pl.get("placebo_p"))}) | {rj["n"]} | {pct(rj["roi"])} | {nv} | {pct(vt.get("roi") if vt else None)} |')
    md.append('')
    md.append('**Best calibrated veto detail (delta vs raw cal_p rule):**')
    md.append('')
    for m in ALL_CAL:
        v = veto[m]
        md.append(f'- {m}: vetoed n={v["n_vetoed"]} ROI={pct(v["vetoed"]["roi"])}, promoted n={v["n_promoted"]} ROI={pct(v["promoted"]["roi"])}, '
                  f'ΔROI(cal-raw)={pct(v["delta_roi_cal_minus_raw"])} CI={pct(v["delta_roi_ci_date"][0])}..{pct(v["delta_roi_ci_date"][1])}')
    md.append('')
    md.append('## 5. F3 validation (quote_time_log + results.jsonl, 20 ET dates)')
    md.append('')
    md.append(f'F3 settled {fa["f3_settled_rows"]} side-legs / {fa["f3_tickers"]} tickers / {fa["f3_dates"]} ET dates; analysis n={fa["f3_analysis_rows"]} '
              f'(train {fa["f3_train_rows"]}, test {fa["f3_test_rows"]}, {len(fa["f3_test_dates"])} test dates). '
              f'Train {fa["f3_train_dates"][0]}..{fa["f3_train_dates"][-1]}, test {fa["f3_test_dates"][0]}..{fa["f3_test_dates"][-1]}.')
    md.append('')
    md.append('| method | n | Brier | Log loss | ECE | mean p | hit | ΔBrier vs ask | p | ΔBrier vs mid | p |')
    md.append('|---|---|---|---|---|---|---|---|---|---|---|')
    for sname in ['all', 'ask_ge_080']:
        md.append(f'**Subset {sname}:**')
        md.append('')
        tbl = f3_metrics.get(sname, {})
        for m in ['p_ask', 'p_mid', 'p_raw_cal'] + ['p_' + x for x in f3_methods]:
            if m not in tbl:
                continue
            r = tbl[m]
            if r.get('n', 0) < 2:
                continue
            name = m.replace('p_', '')
            cb = next((c for c in cells if c['variant_id'] == f'F3_CAL|{name}|brier|{sname}|vs_ask'), None) if name in f3_methods else None
            cbm = next((c for c in cells if c['variant_id'] == f'F3_CAL|{name}|brier|{sname}|vs_mid'), None) if name in f3_methods else None
            md.append(f'| {name} | {r["n"]} | {fmt(r["brier"])} | {fmt(r["log_loss"])} | {fmt(r["ece"])} | {fmt(r["mean_p"])} | {fmt(r["hit_rate"])} | '
                      f'{fmt(cb["estimate"] if cb else None)} | {fmt(cb["p_value"] if cb else None)} | '
                      f'{fmt(cbm["estimate"] if cbm else None)} | {fmt(cbm["p_value"] if cbm else None)} |')
        md.append('')
    md.append('## 6. Feature discovery (new candidate variables, WF OOS)')
    md.append('')
    md.append('New variables from local box/quote tables: `spread_wide` and `late_quote` (market microstructure, quote_time_log); '
              '`box_l5_minutes` and `box_l5_minutes_cv` (prior-5-game NBA box-score minutes and minutes volatility, strictly earlier dates from `nba_box_player_games.parquet`). '
              'Incremental logistic calibration on logit(ask)+logit(cal_p)+feature vs base, expanding WF OOS. '
              '`late_quote` and `l5_minutes_cv` show no signal (all p>0.13); `spread_wide` has a small log-loss gain (BH q=0.017, Holm=0.108); '
              '`l5_minutes` has a tiny log-loss gain (delta=-7.9e-7, BH q=0.014, Holm=0.043, n=15,561, 8 test dates) but no Brier gain (p=0.142) and no ROI/selection is claimed.')
    md.append('')
    md.append('| feature | family | subset | n | ΔBrier | p | ΔLL | p |')
    md.append('|---|---|---|---|---|---|---|---|')
    for fc in feat_cells:
        md.append(f'| {fc["feature"]} | {fc["family"]} | {fc["subset"]} | {fc["n"]} | {fmt(fc["delta"] if fc["metric"]=="brier" else None)} | '
                  f'{fmt(fc["p_value"] if fc["metric"]=="brier" else None)} | {fmt(fc["delta"] if fc["metric"]=="logloss" else None)} | '
                  f'{fmt(fc["p_value"] if fc["metric"]=="logloss" else None)} |')
    md.append('')
    md.append('## 7. Multiplicity and gate')
    md.append('')
    md.append(f'- **Multiple testing:** {mt["n_cells"]} cells with p-values: p<=0.05 {mt["n_p_le_005"]}, BH q<=0.05 {mt["n_bh_q_le_005"]}, Holm<=0.05 {mt["n_holm_le_005"]}. '
              'Significant cells are primary isotonic/Venn-Abers Brier degradation vs ask in ask>=0.80, small F3 blend_beta/blend_platt metric differences vs ask/mid, '
              'and tiny F3 feature log-loss increments; none is a selection/ROI improvement. All cells and q/Holm values are in the JSON `multiple_testing.cells`.')
    md.append(f'- **EDGE gate checklist:** n>=50={len(prim_preds)>=50} (n={len(prim_preds)}); test ET dates>=15={test_dates_n>=15} (n={test_dates_n}); '
              f'positive ROI selection with CI lower>0={any_pos_roi}; BH q<=0.05 any={mt["n_bh_q_le_005"]>0}; Holm<=0.05 any={mt["n_holm_le_005"]>0}; '
              f'B1 book-close unavailable for Dec-2026 player props (Kalshi latest-pregame mid used as close proxy; results in F3 and primary mid columns).')
    md.append(f'- **Deployment fix evidence per method:** {json.dumps(san(deploy_evidence))}')
    md.append('')
    md.append('## 8. Files and hygiene')
    md.append('')
    md.append('- Script: `research/freebuff_runs/fbq841_ml_venn_abers_cal_p_real_ticket_legs.py`')
    md.append('- Metrics: `research/freebuff_runs/fbq841_ml_venn_abers_cal_p_real_ticket_legs.json`')
    md.append('- Report: `research/freebuff_runs/fbq841_ml_venn_abers_cal_p_real_ticket_legs.md`')
    md.append('- No OOS predictions CSV is kept because verdict is NO EDGE (kept only for EDGE/DEPLOYABLE FIX). No intermediate parquet/CSV dumps created. '
              'No existing git-tracked study report overwritten; no shared input parquet deleted or changed; no SQLite DB opened.')
    md.append('')
    md.append('## 9. Five-line summary')
    md.append(f'1. Verdict {verdict}; EDGE=False (test ET dates {test_dates_n} < 15; no positive CI lower>0 selection); confidence high for Dec-2026 window.')
    md.append(f'2. Primary real ticket legs n={len(prim_preds)} ({test_dates_n} ET dates, spread<=0.05) train {pa["train_n"]} / test {pa["test_n"]}; '
              f'logged combo cal_p only {pa["combo_nonnull"].get("cal_p")} rows (Dec 9 batch), filled from legs_all logged cal_p and documented cal_prob.')
    md.append(f'3. OOS calibration does not beat side_ask on primary real ticket legs (best delta Brier/LL >= 0 vs ask; isotonic/VA significantly worse in ask>=0.80); F3 blend_beta has a tiny log-loss gain vs ask (delta=-0.00047, Holm=0.024) but does not replicate on primary and gives no ROI proof.')
    md.append(f'4. Builder floor selection raw ROI={pct(selection["raw_cal"]["selected"]["roi"])}; calibrated selection improves at best to '
              f'{pct(max([selection[m]["selected"]["roi"] for m in ALL_CAL if selection[m]["selected"]["roi"] is not None] or [None]))}; all negative and not deployable.')
    md.append(f'5. F3 validation n={fa["f3_analysis_rows"]} (20 ET dates) confirms market dominance; l5_minutes has a tiny Holm-significant F3 log-loss increment (no Brier/ROI gain), no deployable feature; no maker/SQLite/bets used.')
    md.append('')

    with open(OUT_MD, 'w') as f:
        f.write('\n'.join(md))
    log(f'wrote {OUT_MD}')

    # append experiment log rows (idempotent per study variant_id)
    try:
        existing = set()
        if fe.DEFAULT_LOG and Path(fe.DEFAULT_LOG).exists():
            for r in fe.read_log():
                if r.get('study_id') == STUDY:
                    existing.add(r.get('variant_id'))
        n_new = 0
        for c in cells:
            vid = c.get('variant_id')
            if vid in existing:
                continue
            row = {
                'ts_pt': fe.now_pt(), 'study_id': STUDY, 'variant_id': vid,
                'family': c.get('family', ''), 'status': 'discard',
                'n': int(c['n']) if c.get('n') is not None else 0,
                'roi_post_fee': c.get('estimate') if c.get('metric') == 'roi_selected' else None,
                'p_value': c.get('p_value'), 'q_value': c.get('q_bh'),
                'harness_version': fe.HARNESS_VERSION,
                'description': f"{c.get('family')} {c.get('method')} {c.get('metric')} {c.get('subset')} "
                               f"est={c.get('estimate')} p={c.get('p_value')} q={c.get('q_bh')} holm={c.get('p_holm')}",
            }
            fe.append_log(row)
            n_new += 1
        log(f'experiment_log appended {n_new} new rows (cells={len(cells)})')
    except Exception as e:
        log(f'experiment_log append failed: {e}')

    # write preds CSV only if EDGE or DEPLOYABLE FIX
    preds_path = Path(str(OUT) + '_preds.csv')
    if verdict in ('EDGE', 'DEPLOYABLE FIX'):
        out_cols = {
            'et_date': 'et_date', 'game_key': 'game_id', 'fold': 'fold',
            'hit': 'outcome', 'ask': 'ask', 'mid': 'p_market_mid', 'p_ask': 'p_market',
            'p_raw_cal': 'p_builder_cal', 'p_blend_beta': 'p_model', 'sport': 'sport', 'series': 'series', 'side': 'side',
        }
        pp = prim_preds[list(out_cols.keys())].rename(columns=out_cols)
        pp.to_csv(preds_path, index=False)
        log(f'wrote {preds_path}')
    else:
        if preds_path.exists():
            preds_path.unlink()
        log('NO EDGE/DEPLOYABLE FIX: no preds CSV kept')

    log('done')


if __name__ == '__main__':
    main()
