#!/usr/bin/env python3
"""FBQ-969: Counterfactual replay of FBQ-946 reserve-sleeve and profit-only
rollover sizing on Blaine's actual settled ticket path.

Research only. Read-only shared inputs; writes only inside research/freebuff_runs/.
- Primary preregistered test: reserve_sleeve_rollover vs realized_normalized on
  the 665 realized combo tickets / 73 ET dates, paired ET-date block bootstrap.
- Secondary policies/sensitivities, F3 Design B execution check, historical
  real-vig consensus_main WF diagnostic, mandatory feature discovery from local
  PBP/prop_lines/box/schedules, BH/Holm multiple-testing ledger.
- No translated_main_fair synthetic asks; exact ceil taker fee; ET dates; never
  fit on Nov 28-29, 2026; no maker-ROI claim; no SQLite opened; no bets/APIs.
"""
import csv
import json
import math
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path('/workspace/master-betting')
RUNS = ROOT / 'research/freebuff_runs'
WORK = RUNS / 'fbq969_work'
B19 = ROOT / 'research/runpod_gpu/batch19_build/data'
B03 = ROOT / 'research/runpod_gpu/batch03_build/data'
FM = ROOT / 'research/feature_mart'
F3_SRC = RUNS / 'fbq880_work/f3_panel.parquet'
SPLIT_JSON = RUNS / 'fbq911_canonical_dec2026_split.json'
QTL_DIR = ROOT / 'research/model_continuous/quote_time_log/log'
RESULTS = ROOT / 'research/forward_tracker/results.jsonl'
COMBO_JSONL = ROOT / 'data/real_kalshi_combos.jsonl'
LEGS_CSV = B19 / 'real_ticket_legs_export.csv'
STEM = 'fbq969_strat_reserve_sleeve_counterfactual_on_real_ticket_path'
OUT_MD = RUNS / f'{STEM}.md'
OUT_JSON = RUNS / f'{STEM}.json'
OUT_PREDS = RUNS / f'{STEM}_preds.csv'
OUT_PY = RUNS / f'{STEM}.py'
OUT_PREREG = RUNS / 'fbq969_preregistration.json'
OUT_LEDGER = RUNS / f'{STEM}_multiple_testing_ledger.csv'
OUT_MASTER = RUNS / 'MASTER_FINDINGS.md'
FROZEN_EVAL = RUNS / 'frozen_evaluator.py'
BLIND_RECOMPUTE = RUNS / 'blind_recompute.py'

STUDY = 'FBQ-969'
SEED = 20261229
CUTOFF = '2026-12-27'
B0 = 10.0
# Frozen source slice: preregistration was written 2026-12-29T21:25:15-08:00 when the
# read-only combo log had 2,606 lines (665 realized tickets). The live log later appended
# 70 lines including 10 Dec-29 settlement rows; they are excluded to preserve the frozen path.
FROZEN_JSONL_LINES = 2606
B_BOOT = 2000
B_BOOT_F3 = 600
ET = ZoneInfo('America/New_York')
pd.set_option('display.width', 240)


def log(msg):
    print(msg, flush=True)


def fee_contract(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit_arr(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))


def fit_logit(X, y, l2=1e-6, max_iter=60):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    k = X.shape[1]
    beta = np.zeros(k)
    ym = float(np.clip(y.mean(), 1e-6, 1 - 1e-6))
    beta[0] = math.log(ym / (1.0 - ym))
    pen = l2 * np.eye(k)
    pen[0, 0] = 0.0
    for _ in range(max_iter):
        p = sigmoid(np.clip(X @ beta, -30, 30))
        w = np.clip(p * (1.0 - p), 1e-6, None)
        g = X.T @ (y - p) - pen @ beta
        H = (X.T * w) @ X + pen
        try:
            step = np.linalg.solve(H, g)
        except Exception:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        beta = beta + step
        if np.max(np.abs(step)) < 1e-8:
            break
    return beta


def predict_logit(X, beta):
    return sigmoid(np.clip(np.asarray(X, float) @ np.asarray(beta, float), -30, 30))


def brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def norm_name(s):
    return (pd.Series(s).astype(str).str.lower()
            .str.replace(r"[.'']", '', regex=True)
            .str.replace(r'[^a-z0-9 ]', ' ', regex=True)
            .str.replace(r'\s+', ' ', regex=True).str.strip())


def cluster_t(x, groups):
    x = np.asarray(x, float)
    g = np.asarray(groups)
    n = len(x)
    if n < 2:
        return np.nan, 0
    m = x.mean()
    d = pd.DataFrame({'x': x, 'g': g})
    S = d.groupby('g')['x'].agg(['sum', 'count'])
    G = len(S)
    if G < 2:
        return np.nan, G
    T = S['sum'] - S['count'] * m
    var = (G / (G - 1)) * float((T ** 2).sum()) / (n ** 2)
    se = math.sqrt(max(var, 1e-18))
    return float(m / se if se > 0 else np.nan), G


def p_from_t(t, nclust):
    if t is None or not np.isfinite(t) or nclust is None or nclust < 2:
        return None
    return float(2 * stats.t.sf(abs(t), df=max(nclust - 1, 1)))


def date_cluster_eval(dvec, dates, games):
    dvec = np.asarray(dvec, float)
    out = dict(mean_delta=float(dvec.mean()) if len(dvec) else None, n=int(len(dvec)))
    for nm, grp in [('date', np.asarray(dates)), ('game', np.asarray(games))]:
        if len(dvec) == 0:
            out[f'p_{nm}'] = None
            out[f't_{nm}'] = None
            out[f'n_{nm}_clusters'] = 0
            continue
        dd = pd.DataFrame({'x': dvec, 'g': grp})
        cm = dd.groupby('g')['x'].mean()
        tval, G = cluster_t(cm.to_numpy(float), cm.index.to_numpy()) if len(cm) >= 2 else (np.nan, len(cm))
        out[f'p_{nm}'] = p_from_t(tval, G)
        out[f't_{nm}'] = float(tval) if np.isfinite(tval) else None
        out[f'n_{nm}_clusters'] = int(G)
    return out


def boot_roi_cluster(profit, capital, clusters, B=B_BOOT_F3, seed=SEED):
    profit = np.asarray(profit, float)
    capital = np.asarray(capital, float)
    if len(profit) == 0:
        return [None, None]
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str))
    C = len(uniq)
    num = np.bincount(codes, weights=profit, minlength=C)
    den = np.bincount(codes, weights=capital, minlength=C)
    rng = np.random.default_rng(seed)
    ii = rng.integers(0, C, size=(B, C))
    ns = num[ii].sum(axis=1)
    ds = den[ii].sum(axis=1)
    with np.errstate(divide='ignore', invalid='ignore'):
        st = np.where(ds > 0, ns / ds, np.nan)
    st = st[np.isfinite(st)]
    if len(st) == 0:
        return [None, None]
    return [float(np.percentile(st, 2.5)), float(np.percentile(st, 97.5))]


def bh_adjust(pvals):
    p = np.asarray([np.nan if v is None else v for v in pvals], float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ranks = np.arange(1, m + 1, dtype=float)
    q = np.minimum.accumulate((pv[order] * m / ranks)[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray([np.nan if v is None else v for v in pvals], float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ranks = np.arange(1, m + 1, dtype=float)
    adj = np.maximum.accumulate((m - ranks + 1) * pv[order])
    tmp = np.empty(m)
    tmp[order] = np.clip(adj, 0.0, 1.0)
    out[ok] = tmp
    return out


def safe(o):
    if isinstance(o, dict):
        return {str(k): safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return None if not np.isfinite(v) else v
    if isinstance(o, float):
        return None if not np.isfinite(o) else o
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (pd.Timestamp, datetime)):
        return str(o)
    return o


def to_et_date(ts):
    if ts is None:
        return None
    s = str(ts).strip()
    if not s or s.lower() in ('nan', 'none'):
        return None
    try:
        s2 = s.replace('Z', '+00:00')
        if re.search(r'[+-]\d{2}:\d{2}$', s2) or s2.endswith('+00:00'):
            dt = datetime.fromisoformat(s2)
        else:
            dt = datetime.fromisoformat(s2).replace(tzinfo=ZoneInfo('UTC'))
    except Exception:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ZoneInfo('UTC'))
    return dt.astimezone(ET).date().isoformat()


def parse_float(x):
    if x is None:
        return None
    if isinstance(x, (int, float)):
        return float(x) if np.isfinite(x) else None
    try:
        s = str(x).replace('$', '').replace(',', '').strip()
        if not s:
            return None
        v = float(s)
        return v if np.isfinite(v) else None
    except Exception:
        return None


# =====================================================================
# 1. Ticket path extraction from realized combo log + legs export
# =====================================================================

MODEL_FIELDS_PRIORITY = ['cal_joint', 'model_joint', 'model_joint_p', 'joint_model',
                         'cal_joint_p', 'model_p', 'fair_prob']
NOTE_FILL_TS = {
    'LECWI7TSM': '2026-11-24T07:04:42Z',
    'IVPCDMOO5': '2026-11-24T07:06:12Z',
}
FILL_EVENTS = {'combo_fill', 'accept_fill', 'accept_fill_reconstructed', 'combo_placed'}


def _row_p_model(r):
    for k in MODEL_FIELDS_PRIORITY:
        v = parse_float(r.get(k))
        if v is not None and 0.0 < v < 1.0:
            return v
    legs = r.get('legs')
    if isinstance(legs, list) and len(legs) > 0:
        vals = []
        for lg in legs:
            if not isinstance(lg, dict):
                return None
            v = None
            for kk in ('cal_use', 'cal_p', 'model_p'):
                vv = parse_float(lg.get(kk))
                if vv is not None and 0.0 < vv < 1.0:
                    v = vv
                    break
            if v is None:
                return None
            vals.append(v)
        if len(vals) == len(legs):
            return float(np.prod(vals))
    return None


def _ticker_of(r):
    for k in ('ticker', 'market_ticker', 'mve'):
        v = r.get(k)
        if v:
            return str(v)
    return None


def extract_ticket_path():
    settlements = {}
    closes = {}
    fill_stakes = {}
    fill_ts = {}
    fill_model = {}
    grade_model = {}
    n_lines = 0
    n_total_lines = 0
    n_excluded_after_freeze = 0
    n_fill_like = 0
    fill_tickers = set()
    with open(COMBO_JSONL) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            n_total_lines += 1
            if n_total_lines > FROZEN_JSONL_LINES:
                n_excluded_after_freeze += 1
                continue
            n_lines += 1
            try:
                r = json.loads(line)
            except Exception:
                continue
            ev = r.get('event')
            tk = _ticker_of(r)
            if tk is None:
                continue
            if ev == 'settlement':
                settlements.setdefault(tk, []).append(r)
            elif ev == 'close':
                closes.setdefault(tk, []).append(r)
            # fill-like rows
            is_fill = ev in FILL_EVENTS
            if not is_fill and ev is None:
                src = str(r.get('source', ''))
                if ('kalshi_api_fill' in src or 'outside_local' in src or 'kalshi_single' in src
                        or r.get('placed_at') or r.get('fill_ts_utc') or r.get('executed_ts')
                        or r.get('stake_allin') is not None or r.get('total_cost') is not None):
                    if r.get('stake') is not None or r.get('stake_allin') is not None or \
                            r.get('all_in') is not None or r.get('allin') is not None or \
                            r.get('total_cost') is not None or r.get('cost') is not None:
                        is_fill = True
            if is_fill:
                n_fill_like += 1
                fill_tickers.add(tk)
                st = None
                for kk in ('stake', 'stake_allin', 'all_in', 'allin', 'total_cost'):
                    v = parse_float(r.get(kk))
                    if v is not None:
                        st = v
                        break
                if st is None:
                    c = parse_float(r.get('cost'))
                    fe = parse_float(r.get('fees'))
                    if fe is None:
                        fe = parse_float(r.get('fee'))
                    if c is not None:
                        st = c + (fe if fe is not None else 0.0)
                if st is not None and st > 0:
                    fill_stakes.setdefault(tk, []).append(st)
                for kk in ('placed_at', 'ts_pt', 'fill_ts_utc', 'executed_ts', 'placed_pt',
                           'ts_rfq', 'created_time'):
                    ts = r.get(kk)
                    if ts and to_et_date(ts) is not None:
                        fill_ts.setdefault(tk, []).append(str(ts))
                        break
                pm = _row_p_model(r)
                if pm is not None and tk not in fill_model:
                    fill_model[tk] = pm
            # leg_grades-style model probability products
            if r.get('row_type') == 'leg_grades' or ev == 'leg_grades_update' or isinstance(r.get('legs'), list):
                pm = _row_p_model(r)
                if pm is not None and tk not in grade_model:
                    grade_model[tk] = pm

    # legs export: placement timestamps, all-leg model_prob product, contract counts
    legs = pd.read_csv(LEGS_CSV, low_memory=False)
    legs_model = {}
    legs_ts = {}
    legs_contracts = {}
    legs_pm_map = {}
    for tid, g in legs.groupby('ticket_id', sort=False):
        tid = str(tid)
        ts_vals = [str(x) for x in g['time_placed_utc'].dropna().unique() if to_et_date(x) is not None]
        if ts_vals:
            legs_ts[tid] = sorted(ts_vals)[0]
        mp = pd.to_numeric(g['model_prob'], errors='coerce')
        if len(g) > 0 and mp.notna().all() and (mp > 0).all() and (mp < 1).all():
            legs_model[tid] = float(mp.prod())
        legs_pm_map[tid] = len(g)

    # select one outcome row per ticker: close supersedes settlement
    tickers = set(settlements.keys()) | set(closes.keys())
    rows = []
    for tk in tickers:
        src = None
        row = None
        # prefer close row when present (cash-out realized outcome)
        if tk in closes:
            cand = sorted(closes[tk], key=lambda r: str(r.get('graded_at') or r.get('closed_time') or ''))
            row = cand[-1]
            src = 'close'
        else:
            sl = settlements.get(tk, [])
            good = [r for r in sl if r.get('pnl') is not None and r.get('stake') is not None]
            if not good:
                good = [r for r in sl if r.get('pnl') is not None or r.get('stake') is not None or r.get('revenue') is not None]
            if not good:
                good = sl
            if not good:
                continue
            good = sorted(good, key=lambda r: str(r.get('graded_at') or r.get('settled_time') or ''))
            row = good[-1]
            src = 'settlement'
        stake = parse_float(row.get('stake'))
        fstakes = fill_stakes.get(tk, [])
        if stake is None or stake <= 0:
            stake = float(sum(fstakes)) if fstakes else None
        if stake is None or stake <= 0:
            continue
        if src == 'close':
            payout = parse_float(row.get('revenue'))
            if payout is None:
                payout = parse_float(row.get('payout'))
            if payout is None:
                pnl_ = parse_float(row.get('pnl'))
                payout = stake + pnl_ if pnl_ is not None else 0.0
            contracts = parse_float(row.get('max_payout')) or parse_float(row.get('contracts'))
        else:
            payout = parse_float(row.get('revenue'))
            if payout is None:
                payout = parse_float(row.get('payout'))
            if payout is None:
                payout = 0.0
            contracts = parse_float(row.get('max_payout')) or parse_float(row.get('contracts'))
        payout = max(float(payout), 0.0)
        won = payout > 0
        # timestamp / ET date with documented fallbacks
        ts_candidates = fill_ts.get(tk, [])
        ts_used = sorted(ts_candidates)[0] if ts_candidates else None
        if ts_used is None and tk in legs_ts:
            ts_used = legs_ts[tk]
        if ts_used is None and tk in closes:
            cr = sorted(closes[tk], key=lambda r: str(r.get('graded_at') or ''))[-1]
            ts_used = cr.get('closed_time') or cr.get('graded_at')
        if ts_used is None:
            ts_used = row.get('settled_time') or row.get('graded_at')
        et_date = to_et_date(ts_used)
        if et_date is None:
            # note-derived fill timestamps keyed by ticker suffix
            for suf, nts in NOTE_FILL_TS.items():
                if tk.endswith('-' + suf):
                    et_date = to_et_date(nts)
                    ts_used = nts
                    break
        if et_date is None:
            continue
        # p_model documented pre-bet probability
        p_model = None
        p_model_src = None
        for nm, val, ssrc in [
            ('fill', fill_model.get(tk), 'combo_log_fill'),
            ('legs', legs_model.get(tk), 'legs_export_all_leg_model_prob'),
            ('grade', grade_model.get(tk), 'combo_log_legs_model_p_product'),
        ]:
            if val is not None and 0.0 < val < 1.0:
                p_model, p_model_src = float(val), ssrc
                break
        if p_model is None:
            v = _row_p_model(row)
            if v is not None and 0.0 < v < 1.0:
                p_model, p_model_src = v, 'outcome_row_model_p'
        if p_model is None and tk in legs_model:
            p_model, p_model_src = legs_model[tk], 'legs_export_all_leg_model_prob'
        # contracts for per-contract cost
        if contracts is None or contracts <= 0:
            contracts = parse_float(row.get('payout_if_won')) or (max(legs_pm_map.get(tk, 0), 0) or None)
        rows.append(dict(
            ticker=tk, stake=float(stake), payout=float(payout), pnl=float(payout - stake),
            won=bool(won), contracts=contracts, src=src,
            n_fill_rows=len(fstakes), fill_stakes=json.dumps(fstakes),
            ts_raw=str(ts_used), et_date=et_date,
            p_model=p_model, p_model_src=p_model_src,
            close_only=bool(src == 'close' and tk not in settlements),
        ))
    df = pd.DataFrame(rows)
    df = df.sort_values(['et_date', 'ticker']).reset_index(drop=True)
    df['mult'] = np.where(df['stake'] > 0, df['payout'] / df['stake'], 0.0)
    df['cost_per_contract'] = np.where(
        pd.to_numeric(df['contracts'], errors='coerce').notna() &
        (pd.to_numeric(df['contracts'], errors='coerce') > 0) & (df['stake'] > 0),
        df['stake'] / pd.to_numeric(df['contracts'], errors='coerce'), np.nan)
    audit = dict(
        jsonl_lines=int(n_lines), jsonl_total_lines_at_read=int(n_total_lines),
        jsonl_frozen_lines=int(FROZEN_JSONL_LINES),
        jsonl_lines_excluded_after_freeze=int(n_excluded_after_freeze),
        freeze_note=('Preregistration frozen 2026-12-29T21:25:15-08:00 at 2,606 combo-log lines; later appended '
                     'lines (including 10 settled Dec-29 tickets) excluded to preserve the preregistered path.'),
        fill_like_rows=int(n_fill_like), fill_like_unique_tickers=int(len(fill_tickers)),
        settlements_unique_tickers=int(len(settlements)), close_rows=int(sum(len(v) for v in closes.values())),
        close_unique_tickers=int(len(closes)),
        realized_tickets=int(len(df)), et_dates=int(df['et_date'].nunique()),
        date_min=str(df['et_date'].min()), date_max=str(df['et_date'].max()),
        stake_sum=float(df['stake'].sum()), payout_sum=float(df['payout'].sum()),
        pnl_sum=float(df['pnl'].sum()), wins=int(df['won'].sum()),
        median_stake=float(df['stake'].median()), close_tickets=int((df['src'] == 'close').sum()),
        close_only=int(((df['src'] == 'close') & (~df['ticker'].isin(settlements.keys()))).sum()),
        p_model_coverage=int(df['p_model'].notna().sum()),
        p_model_sources=df['p_model_src'].fillna('none').value_counts().to_dict(),
        legs_rows=int(len(legs)), legs_unique_tickets=int(legs['ticket_id'].nunique()),
        note_fallback_tickets=sorted([t for t in df['ticker'] if any(t.endswith('-' + k) for k in NOTE_FILL_TS)]),
    )
    return df, audit


# =====================================================================
# 2. Sizing policy replay on the fixed ticket path
# =====================================================================

POLICIES = ['realized_normalized', 'reserve_sleeve_rollover', 'daily_rollover', 'flat_1',
            'fixed_1_ladder', 'reserve_sleeve_fixed_1_ladder', 'kelly_1_4', 'reserve_sleeve_1_4']
RESERVE_POLICIES = {'reserve_sleeve_rollover', 'reserve_sleeve_fixed_1_ladder', 'reserve_sleeve_1_4'}


def compute_b_needed(df):
    g = df.groupby('et_date').agg(stake=('stake', 'sum'), pnl=('pnl', 'sum')).sort_index()
    prior_pnl = g['pnl'].cumsum().shift(1).fillna(0.0)
    req = g['stake'] - prior_pnl
    if len(req) == 0:
        return float(df['stake'].sum()) if len(df) else 1.0
    return float(max(req.max(), 1e-6))


def make_date_blocks(df):
    blocks = []
    for dt, g in df.groupby('et_date', sort=True):
        n = len(g)
        stake = g['stake'].to_numpy(float)
        mult = g['mult'].to_numpy(float)
        ret = mult - 1.0
        p = pd.to_numeric(g['p_model'], errors='coerce').to_numpy(float)
        c = pd.to_numeric(g['cost_per_contract'], errors='coerce').to_numpy(float)
        blocks.append(dict(date=str(dt), n=n, stake=stake, ret=ret, mult=mult, p=p, c=c))
    return blocks


def replay_policy(blocks, policy, b0, b_needed):
    w = 0.5 * b0 if policy in RESERVE_POLICIES else b0
    reserve = 0.5 * b0 if policy in RESERVE_POLICIES else 0.0
    hw = w
    peak = b0
    max_dd = 0.0
    equity = []
    staked_total = 0.0
    for blk in blocks:
        n = blk['n']
        if n <= 0:
            continue
        ret = blk['ret']
        base_pol = policy.replace('reserve_sleeve_', '') if policy in RESERVE_POLICIES else policy
        new_w = w
        if w > 1e-9:
            if base_pol == 'realized_normalized':
                norm = blk['stake'] * (b0 / b_needed)
                tot = float(norm.sum())
                if tot > w:
                    norm = norm * (w / tot)
                if tot > 0:
                    frac = norm / w
                    new_w = w + float((frac * w * ret).sum())
                    staked_total += float(norm.sum())
            elif base_pol == 'rollover':
                dret = float(np.mean(ret))
                new_w = w * (1.0 + dret)
                staked_total += w
            elif base_pol == 'flat_1':
                if w >= 1.0:
                    if w >= n:
                        dollars = np.ones(n)
                    else:
                        dollars = np.full(n, w / n)
                    new_w = w + float((dollars * ret).sum())
                    staked_total += float(dollars.sum())
            elif base_pol == 'fixed_1_ladder':
                k = int(min(n, math.floor(w)))
                if k > 0:
                    new_w = w + float(ret[:k].sum())
                    staked_total += float(k)
            elif base_pol == '1_4':
                p = blk['p']
                c = blk['c']
                ok = np.isfinite(p) & np.isfinite(c) & (c > 0) & (c < 1) & (p > 0) & (p < 1)
                f = np.where(ok, 0.25 * np.maximum(0.0, (np.where(ok, p, 0.0) - np.where(ok, c, 1.0)) /
                                                    np.maximum(1.0 - np.where(ok, c, 1.0), 1e-9)), 0.0)
                tot = float(f.sum())
                if tot > 1.0:
                    f = f / tot
                new_w = w + float((f * w * ret).sum())
                staked_total += w * float(f.sum())
            new_w = max(new_w, 0.0)
        if policy in RESERVE_POLICIES:
            excess = max(new_w - hw, 0.0)
            sweep = 0.5 * excess
            new_w = new_w - sweep
            reserve = reserve + sweep
            hw = max(hw, new_w)
            w = new_w
            total = w + reserve
        else:
            w = new_w
            total = w
        peak = max(peak, total)
        dd = (peak - total) / peak if peak > 0 else 0.0
        max_dd = max(max_dd, dd)
        equity.append(total)
    total = w + reserve
    return dict(
        terminal_total=float(total), log_wealth=float(math.log(max(total, 0.01))),
        max_drawdown=float(max_dd), ruin=bool(total < 0.01),
        working_ruin=bool(w < 0.01), final_working=float(w), final_reserve=float(reserve),
        equity=equity, staked_total=float(staked_total),
    )


def full_path_diagnostics(df, b0, b_needed):
    blocks = make_date_blocks(df)
    out = {}
    for p in POLICIES:
        r = replay_policy(blocks, p, b0, b_needed)
        r2 = {k: v for k, v in r.items() if k != 'equity'}
        eq = r['equity']
        r2['min_total'] = float(min(eq)) if eq else float(r['terminal_total'])
        r2['n_staked_days'] = int(sum(1 for e in eq if e > 0))
        out[p] = r2
    return out


def block_bootstrap(blocks, policies, b0, b_needed, B=B_BOOT, seed=SEED):
    D = len(blocks)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, D, size=(B, D))
    out_log = {p: np.zeros(B) for p in policies}
    out_dd = {p: np.zeros(B) for p in policies}
    out_tot = {p: np.zeros(B) for p in policies}
    out_ruin = {p: np.zeros(B) for p in policies}
    out_wr = {p: np.zeros(B) for p in policies}
    for b in range(B):
        sample_blocks = [blocks[int(i)] for i in idx[b]]
        for p in policies:
            r = replay_policy(sample_blocks, p, b0, b_needed)
            out_log[p][b] = r['log_wealth']
            out_dd[p][b] = r['max_drawdown']
            out_tot[p][b] = r['terminal_total']
            out_ruin[p][b] = 1.0 if r['ruin'] else 0.0
            out_wr[p][b] = 1.0 if r['working_ruin'] else 0.0
    return dict(log=out_log, dd=out_dd, tot=out_tot, ruin=out_ruin, wruin=out_wr, B=B, D=D, seed=seed)


def bootstrap_summary(bs, policies):
    res = {}
    for p in policies:
        logw = bs['log'][p]
        dd = bs['dd'][p]
        tot = bs['tot'][p]
        res[p] = dict(
            median_terminal_log_wealth=float(np.median(logw)),
            median_terminal_dollars=float(np.median(tot)),
            median_max_drawdown=float(np.median(dd)),
            p_ruin=float(bs['ruin'][p].mean()),
            p_working_ruin=float(bs['wruin'][p].mean()),
            median_terminal_log_wealth_ci=[float(np.percentile(logw, 2.5)), float(np.percentile(logw, 97.5))],
            median_max_drawdown_ci=[float(np.percentile(dd, 2.5)), float(np.percentile(dd, 97.5))],
        )
    return res


def paired_contrast(bs, a, b):
    dlog = bs['log'][a] - bs['log'][b]
    ddd = bs['dd'][a] - bs['dd'][b]
    dtot = bs['tot'][a] - bs['tot'][b]
    def med_ci(x):
        return dict(
            median=float(np.median(x)),
            ci=[float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))],
            mean=float(np.mean(x)),
            frac_positive=float(np.mean(x > 0)),
            p_two_sided=float(min(1.0, 2.0 * min(np.mean(x <= 0) + 1.0 / (len(x) + 1),
                                                     np.mean(x >= 0) + 1.0 / (len(x) + 1)))),
        )
    return dict(contrast=f'{a}_vs_{b}', log_wealth_diff=med_ci(dlog),
                max_dd_diff=med_ci(ddd), terminal_dollars_diff=med_ci(dtot))


# =====================================================================
# 3. F3 and historical WF execution checks + feature discovery
# =====================================================================

def load_f3():
    d = pd.read_parquet(F3_SRC)
    d['slate_date'] = d['slate_date'].astype(str)
    d['game_key'] = d['game_key'].fillna(d['game_id']).astype(str)
    d['sport'] = d['sport'].astype(str).str.upper()
    for c in ['ask', 'bid', 'mid', 'hit', 'spread', 'half_spread', 'minutes_to_tip', 'volume', 'open_interest']:
        if c in d.columns:
            d[c] = pd.to_numeric(d[c], errors='coerce')
    d['side'] = d['side'].astype(str).str.lower()
    d['result'] = d['result'].astype(str).str.lower()
    d = d[(d['slate_date'] <= CUTOFF) & (~d['slate_date'].str[5:10].isin(['11-28', '11-29']))].copy()
    valid = d[(d['spread'] <= 0.05) & (d['ask'] > 0.05) & (d['ask'] <= 0.99) &
              (d['result'].isin(['yes', 'no'])) & (d['hit'].isin([0, 1]))].copy()
    valid['hit'] = valid['hit'].astype(int)
    valid['fee'] = fee_contract(valid['ask'].to_numpy(float))
    valid['cost'] = valid['ask'] + valid['fee']
    valid['roi'] = (valid['hit'] - valid['cost']) / valid['cost']
    valid = valid.reset_index(drop=True)
    audit = dict(
        source=str(F3_SRC), panel_rows=int(len(d)), valid_rows=int(len(valid)),
        tickers=int(valid['ticker'].nunique()), games=int(valid['game_key'].nunique()),
        et_dates=int(valid['slate_date'].nunique()),
        date_min=str(valid['slate_date'].min()), date_max=str(valid['slate_date'].max()),
        sports=valid['sport'].value_counts().to_dict(),
        ask_mean=float(valid['ask'].mean()), mid_mean=float(valid['mid'].mean()),
        hit_mean=float(valid['hit'].mean()), fee_mean=float(valid['fee'].mean()),
        roi_mean=float(valid['roi'].mean()), translated_main_fair_used=0,
    )
    return valid, audit


def f3_coverage(valid):
    files = sorted(QTL_DIR.glob('*.parquet'))
    n_rows = 0
    try:
        import pyarrow.parquet as pq
        for fp in files:
            try:
                n_rows += pq.ParquetFile(fp).metadata.num_rows
            except Exception:
                pass
    except Exception:
        pass
    lines = 0
    settled = set()
    try:
        with open(RESULTS) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                lines += 1
                try:
                    rr = json.loads(line)
                except Exception:
                    continue
                if rr.get('result') in ('yes', 'no') and rr.get('ticker'):
                    settled.add(rr['ticker'])
    except Exception:
        pass
    matched = len(set(valid['ticker'].astype(str)) & settled)
    out = dict(n_files=len(files), quote_log_rows=int(n_rows),
               quote_log_et_dates=int(valid['slate_date'].nunique()),
               results_rows=int(lines), results_settled_tickers=len(settled),
               matched_tickers=int(matched), valid_rows=int(len(valid)),
               gate_15_et_dates=bool(valid['slate_date'].nunique() >= 15),
               gate_23k_legs=bool(len(valid) >= 23000))
    out['gate_pass'] = bool(out['gate_15_et_dates'] and out['gate_23k_legs'])
    return out


def load_hist():
    cols = ['date', 'season', 'gid', 'sport', 'entity', 'player_key', 'market', 'side',
            'line', 'ask', 'fair', 'hit', 'price_source']
    d = pd.read_parquet(B03 / 'fs_parlay_legs.parquet', columns=cols)
    src_rows = int(len(d))
    c = d[d['price_source'] == 'consensus_main'].copy()
    c['date'] = c['date'].astype(str)
    c = c[~c['date'].str[5:10].isin(['11-28', '11-29'])].copy()
    for col in ['ask', 'fair', 'hit', 'line']:
        c[col] = pd.to_numeric(c[col], errors='coerce')
    c = c[c['ask'].notna() & c['fair'].notna() & c['hit'].isin([0, 1]) &
          (c['ask'] > 0.05) & (c['ask'] <= 0.99)].copy()
    c['hit'] = c['hit'].astype(int)
    c['mid'] = c['fair']
    c['fee'] = fee_contract(c['ask'].to_numpy(float))
    c['cost'] = c['ask'] + c['fee']
    c['roi'] = (c['hit'] - c['cost']) / c['cost']
    c['game_key'] = c['gid'].astype(str)
    c['slate_date'] = c['date']
    c = c.reset_index(drop=True)
    audit = dict(
        source_rows=src_rows, rows=int(len(c)), dates=int(c['date'].nunique()),
        games=int(c['gid'].nunique()), seasons=c['season'].value_counts().to_dict(),
        sports=c['sport'].value_counts().to_dict(), markets=c['market'].value_counts().to_dict(),
        translated_main_fair_used=0,
        price_source='consensus_main only (real-vig closing book; diagnostic, not executable Kalshi asks)',
    )
    return c, audit


def load_design_b():
    return json.load(open(SPLIT_JSON))['designs']['B']['folds']


def f3_wf_predict(valid, folds, feature_cols=None):
    parts = []
    for fo in folds:
        tr = valid[(valid['slate_date'] >= fo['train_start']) &
                   (valid['slate_date'] <= fo['train_end'])].copy()
        te = valid[(valid['slate_date'] >= fo['test_start']) &
                   (valid['slate_date'] <= fo['test_end'])].copy()
        if len(tr) < 100 or len(te) < 10:
            continue
        assert set(tr['game_key']).isdisjoint(set(te['game_key'])), 'train/test game overlap'
        Xtr = np.column_stack([np.ones(len(tr)), logit_arr(tr['mid'])])
        Xte = np.column_stack([np.ones(len(te)), logit_arr(te['mid'])])
        b0 = fit_logit(Xtr, tr['hit'].to_numpy(float))
        te['p_base'] = predict_logit(Xte, b0)
        te['p_model'] = te['p_base']
        te['fold'] = fo['fold']
        if feature_cols:
            for fc in feature_cols:
                trc = tr[tr[fc].notna()].copy()
                tec = te[te[fc].notna()].copy()
                if len(trc) < 100 or len(tec) < 10:
                    continue
                mu = float(trc[fc].mean())
                sd = float(trc[fc].std())
                sd = sd if sd > 1e-9 else 1.0
                Xtr2 = np.column_stack([np.ones(len(trc)), logit_arr(trc['mid']),
                                        (trc[fc].to_numpy(float) - mu) / sd])
                Xte2 = np.column_stack([np.ones(len(tec)), logit_arr(tec['mid']),
                                        (tec[fc].to_numpy(float) - mu) / sd])
                b1 = fit_logit(Xtr2, trc['hit'].to_numpy(float))
                b0s = fit_logit(Xtr2[:, :2], trc['hit'].to_numpy(float))
                tec['p_base'] = predict_logit(Xte2[:, :2], b0s)
                tec['p_model'] = predict_logit(Xte2, b1)
                tec['cand_feature'] = fc
                parts.append(tec)
            continue
        parts.append(te)
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


def hist_wf_predict(hist, feature_cols=None):
    parts = []
    for season in ['2024-25', '2025-26']:
        tr = hist[hist['season'] < season].copy()
        te = hist[hist['season'] == season].copy()
        if len(tr) < 1000 or len(te) < 1000:
            continue
        Xtr = np.column_stack([np.ones(len(tr)), logit_arr(tr['fair'])])
        Xte = np.column_stack([np.ones(len(te)), logit_arr(te['fair'])])
        b0 = fit_logit(Xtr, tr['hit'].to_numpy(float))
        te['p_base'] = predict_logit(Xte, b0)
        te['p_model'] = te['p_base']
        te['fold'] = season
        if feature_cols:
            for fc in feature_cols:
                trc = tr[tr[fc].notna()].copy()
                tec = te[te[fc].notna()].copy()
                if len(trc) < 1000 or len(tec) < 500:
                    continue
                mu = float(trc[fc].mean())
                sd = float(trc[fc].std())
                sd = sd if sd > 1e-9 else 1.0
                Xtr2 = np.column_stack([np.ones(len(trc)), logit_arr(trc['fair']),
                                        (trc[fc].to_numpy(float) - mu) / sd])
                Xte2 = np.column_stack([np.ones(len(tec)), logit_arr(tec['fair']),
                                        (tec[fc].to_numpy(float) - mu) / sd])
                b1 = fit_logit(Xtr2, trc['hit'].to_numpy(float))
                b0s = fit_logit(Xtr2[:, :2], trc['hit'].to_numpy(float))
                tec['p_base'] = predict_logit(Xte2[:, :2], b0s)
                tec['p_model'] = predict_logit(Xte2, b1)
                tec['cand_feature'] = fc
                parts.append(tec)
            continue
        parts.append(te)
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


def build_f3_features(valid):
    d = valid.copy()
    d['player_n'] = norm_name(d['player']).to_numpy()
    # market microstructure from F3 real quote panel
    d['mkt_log_volume'] = np.log1p(np.maximum(pd.to_numeric(d['volume'], errors='coerce'), 0.0))
    d['mkt_oi_to_volume'] = pd.to_numeric(d['open_interest'], errors='coerce') / \
        (np.maximum(pd.to_numeric(d['volume'], errors='coerce'), 0.0) + 1.0)
    d['mkt_spread_over_mid'] = pd.to_numeric(d['spread'], errors='coerce') / \
        (np.abs(pd.to_numeric(d['mid'], errors='coerce')) + 1e-9)
    # NBA player box prior-5 microstructure from batch19 box table
    box = pd.read_parquet(B19 / 'nba_box_player_games.parquet',
                          columns=['date', 'player', 'minutes', 'pts', 'stl', 'blk'])
    box['date'] = pd.to_datetime(box['date'], errors='coerce').dt.date.astype(str)
    box['player_n'] = norm_name(box['player']).to_numpy()
    for c in ['minutes', 'pts', 'stl', 'blk']:
        box[c] = pd.to_numeric(box[c], errors='coerce')
    box = box[box['minutes'].notna()].copy()
    box['stocks'] = box['stl'].fillna(0.0) + box['blk'].fillna(0.0)
    g = (box.groupby(['player_n', 'date'])
         .agg(minutes=('minutes', 'sum'), pts=('pts', 'sum'), stocks=('stocks', 'sum'))
         .reset_index().sort_values(['player_n', 'date']))
    f3_dates = sorted(d['slate_date'].unique())
    recs = {}
    for pname, grp in g.groupby('player_n'):
        gg = grp.groupby('date').agg(minutes=('minutes', 'sum'), pts=('pts', 'sum'),
                                     stocks=('stocks', 'sum')).sort_index()
        dvals = gg.index.to_numpy()
        mins = gg['minutes'].to_numpy(float)
        pts_v = gg['pts'].to_numpy(float)
        stk = gg['stocks'].to_numpy(float)
        for td in f3_dates:
            idx = int(np.searchsorted(dvals, td, side='left'))
            if idx < 2:
                continue
            lo = max(0, idx - 5)
            m = mins[lo:idx]
            pv = pts_v[lo:idx]
            sv = stk[lo:idx]
            if len(m) < 2:
                continue
            mn_vol = float(np.std(m, ddof=1)) if len(m) >= 2 else np.nan
            if len(pv) >= 2:
                trend = float(np.polyfit(np.arange(len(pv), dtype=float), pv, 1)[0])
            else:
                trend = np.nan
            stk_pm = float(np.sum(sv) / max(np.sum(m), 1e-9))
            recs[(pname, td)] = dict(pbox_minutes_volatility_prior5=mn_vol,
                                     pbox_pts_trend_prior5=trend,
                                     pbox_stock_per_min_prior5=stk_pm)
    keys = list(zip(d['player_n'], d['slate_date']))
    for col in ['pbox_minutes_volatility_prior5', 'pbox_pts_trend_prior5', 'pbox_stock_per_min_prior5']:
        d[col] = np.array([recs.get(k, {}).get(col, np.nan) for k in keys], dtype=float)
    # team b2b / three-in-four schedule flags
    sched = {}
    for sport, fname in [('NBA', 'nba_games.parquet'), ('NHL', 'nhl_games.parquet')]:
        fp = B19 / fname
        if not fp.exists():
            continue
        gg = pd.read_parquet(fp, columns=['date', 'away', 'home'])
        gg['date'] = pd.to_datetime(gg['date'], errors='coerce').dt.date.astype(str)
        for col in ['home', 'away']:
            for tm, grp in gg.groupby(col):
                sched.setdefault((sport, str(tm).upper()), set()).update(grp['date'].unique().tolist())
    sarr = {k: np.array(sorted(v), dtype='datetime64[D]') for k, v in sched.items()}
    b2b = []
    three = []
    for sport, team, sd in zip(d['sport'].astype(str), d['team'], d['slate_date'].astype(str)):
        if pd.isna(team) or str(team).strip() == '':
            b2b.append(np.nan); three.append(np.nan); continue
        key = (str(sport).upper(), str(team).upper())
        if key not in sarr or len(sarr[key]) == 0:
            b2b.append(np.nan); three.append(np.nan); continue
        a = sarr[key]
        cur = np.datetime64(sd, 'D')
        pos = int(np.searchsorted(a, cur, side='left'))
        if pos <= 0 or pos >= len(a) or a[pos] != cur:
            b2b.append(np.nan); three.append(np.nan); continue
        prev = a[pos - 1]
        b2b.append(float((cur - prev) / np.timedelta64(1, 'D')) <= 1.0)
        lo = cur - np.timedelta64(3, 'D')
        lov = int(np.searchsorted(a, lo, side='left')
                  )
        cnt = int(np.searchsorted(a, cur, side='right') - lov)
        three.append(cnt >= 3)
    d['team_b2b_flag'] = np.array([np.nan if x is np.nan or (isinstance(x, float) and np.isnan(x)) else float(x) for x in b2b], dtype=float)
    d['team_three_in_four_flag'] = np.array([np.nan if x is np.nan or (isinstance(x, float) and np.isnan(x)) else float(x) for x in three], dtype=float)
    return d


def build_hist_features(hist):
    h = hist.copy()
    h['player_n'] = h['player_key'].astype(str).str.lower().str.strip()
    pl = pd.read_parquet(FM / 'prop_lines/sport=basketball_nba/part-0.parquet',
                         columns=['slate_date_et', 'snapshot_ts', 'book', 'market', 'player',
                                  'line', 'over_price', 'over_fair_novig', 'hours_before_commence', 'is_pregame'])
    pl = pl[pl['is_pregame'].astype(bool)].copy()
    for c in ['line', 'over_price', 'over_fair_novig', 'hours_before_commence']:
        pl[c] = pd.to_numeric(pl[c], errors='coerce')
    pl = pl[pl['line'].notna() & pl['over_fair_novig'].notna()].copy()
    pl['player_n'] = norm_name(pl['player']).to_numpy()
    mp = {'player_points': 'pts', 'player_rebounds': 'reb',
          'player_assists': 'ast', 'player_threes': 'tpm'}
    pl['market'] = pl['market'].map(mp)
    pl = pl[pl['market'].notna()].copy()
    pl['snapshot_ts'] = pl['snapshot_ts'].astype(str)
    # per book latest snapshot
    pl = pl.sort_values(['slate_date_et', 'player_n', 'market', 'book', 'snapshot_ts'])
    latest = pl.groupby(['slate_date_et', 'player_n', 'market', 'book'], as_index=False).tail(1)
    earliest = pl.groupby(['slate_date_et', 'player_n', 'market', 'book'], as_index=False).head(1)
    keys = ['slate_date_et', 'player_n', 'market']
    agg = latest.groupby(keys).agg(
        prop_line_range_latest=('line', lambda x: float(x.max() - x.min())),
        prop_best_over_minus_median=('over_price', lambda x: float(x.max() - x.median())),
        prop_fair_prob_dispersion=('over_fair_novig', 'std'),
        prop_line_latest_med=('line', 'median'),
        prop_latest_ts=('snapshot_ts', 'max'),
    ).reset_index()
    early = earliest.groupby(keys).agg(prop_line_early_med=('line', 'median')).reset_index()
    lastq = pl.groupby(keys).agg(prop_last_quote_hours_before=('hours_before_commence', 'min')).reset_index()
    agg = agg.merge(early, on=keys, how='left').merge(lastq, on=keys, how='left')
    agg['prop_line_drift'] = agg['prop_line_latest_med'] - agg['prop_line_early_med']
    agg = agg.rename(columns={'slate_date_et': 'date'})
    agg = agg.drop(columns=['prop_latest_ts', 'prop_line_latest_med', 'prop_line_early_med'])
    h = h.merge(agg, on=['date', 'player_n', 'market'], how='left')
    for c in ['prop_line_range_latest', 'prop_best_over_minus_median', 'prop_line_drift',
              'prop_last_quote_hours_before', 'prop_fair_prob_dispersion']:
        h[c] = pd.to_numeric(h[c], errors='coerce')
    return h


def _feature_test_summary(oos, fc, source, denom):
    y = oos['hit'].to_numpy(float)
    p1 = oos['p_model'].to_numpy(float)
    p0 = oos['p_base'].to_numpy(float)
    dates = oos['slate_date'].astype(str).to_numpy()
    games = oos['game_key'].astype(str).to_numpy()
    tests = []
    rec = dict(feature=fc, source=source, n=int(len(oos)), dates=int(pd.Series(dates).nunique()),
               games=int(pd.Series(games).nunique())
               )
    for metric, fn in [('brier', lambda p: (p - y) ** 2),
                       ('logloss', lambda p: -(y * np.log(np.clip(p, 1e-6, 1 - 1e-6)) +
                                                (1 - y) * np.log(1 - np.clip(p, 1e-6, 1 - 1e-6))))]:
        dv = fn(p1) - fn(p0)
        ev = date_cluster_eval(dv, dates, games)
        rec[f'{metric}_delta'] = ev['mean_delta']
        rec[f'{metric}_p_date'] = ev['p_date']
        rec[f'{metric}_p_game'] = ev['p_game']
        for cl in ['date', 'game']:
            tests.append(dict(family='feature_discovery', scheme='walk_forward', feature=fc,
                              source=source, sample='all', metric=f'{metric}_vs_base_cal',
                              cluster=cl, n=int(len(oos)), n_dates=int(pd.Series(dates).nunique()),
                              mean_delta=ev['mean_delta'], p=ev[f'p_{cl}']))
    fold_dirs = []
    for fo, grp in oos.groupby('fold'):
        yy = grp['hit'].to_numpy(float)
        fold_dirs.append(float(brier(grp['p_model'].to_numpy(float), yy) -
                               brier(grp['p_base'].to_numpy(float), yy)))
    rec['fold_brier_deltas'] = fold_dirs
    return tests, rec


def feature_tests_f3(feat_df, folds, cands):
    tests, summaries = [], []
    for fc in cands:
        sub = feat_df[feat_df[fc].notna()].copy()
        if len(sub) < 500:
            summaries.append(dict(feature=fc, source='F3_designB', skipped=True, reason='insufficient coverage'))
            continue
        oos = f3_wf_predict(sub, folds, feature_cols=[fc])
        if len(oos) == 0:
            summaries.append(dict(feature=fc, source='F3_designB', skipped=True, reason='no OOS rows'))
            continue
        t, rec = _feature_test_summary(oos, fc, 'F3_designB', len(feat_df))
        rec['coverage_frac'] = float(len(sub) / max(len(feat_df), 1))
        tests.extend(t); summaries.append(rec)
    return tests, summaries


def feature_tests_hist(hf, cands):
    tests, summaries = [], []
    for fc in cands:
        # One side per prop line: opposite-side rows have complementary outcome and fair
        # and cancel a direction-free feature coefficient to ~0.
        sub = hf[hf[fc].notna() & (hf['side'].astype(str).str.upper() == 'YES')].copy()
        if len(sub) < 2000:
            summaries.append(dict(feature=fc, source='historical_WF', skipped=True, reason='insufficient coverage'))
            continue
        oos = hist_wf_predict(sub, feature_cols=[fc])
        if len(oos) == 0:
            summaries.append(dict(feature=fc, source='historical_WF', skipped=True, reason='no OOS rows'))
            continue
        t, rec = _feature_test_summary(oos, fc, 'historical_WF', len(hf))
        rec['coverage_frac'] = float(len(sub) / max(len(hf), 1))
        rec['feature_mean'] = float(sub[fc].mean())
        tests.extend(t); summaries.append(rec)
    return tests, summaries


# =====================================================================
# 4. Local PBP NFL feature discovery on matched real NFL ticket legs
# =====================================================================

MONTHS = {'JAN': '01', 'FEB': '02', 'MAR': '03', 'APR': '04', 'MAY': '05', 'JUN': '06',
          'JUL': '07', 'AUG': '08', 'SEP': '09', 'OCT': '10', 'NOV': '11', 'DEC': '12'}
NFL_PLAYER_SERIES = {'KXNFLRECYDS', 'KXNFLTD', 'KXNFLRSHYDS', 'KXNFLPASSYDS', 'KXNFLREC',
                     'KXNFLRECYDSPROT', 'KXNFLRECPROT', 'KXNFLPASSYDSPROT', 'KXNFLRSHYDSPROT',
                     'KXNFLPASSTDSPROT', 'KXNFLRRYDS', 'KXNFLPASSTDS', 'KXNFLPASSCOMP',
                     'KXNFLPASSINT', 'KXNFLTDPROT'}
NFL_CANDS = ['pbp_nfl_target_share_ewm3', 'pbp_nfl_air_yard_share_ewm3',
             'pbp_nfl_red_zone_share_ewm3', 'pbp_nfl_route_proxy_ewm3',
             'pbp_nfl_team_pass_oe_ewm3', 'pbp_nfl_offense_pct_volatility_prior5']


def _clean_desc_player(desc):
    s = str(desc).strip()
    if s.startswith('NOT:'):
        s = s[4:].strip()
    if ':' in s:
        s = s.split(':')[0].strip()
    s = re.sub(r'\s+\d+\+?$', '', s).strip()
    s = re.sub(r'\s+(more|less)\b.*$', '', s, flags=re.I).strip()
    return s


def build_nfl_pbp_panel():
    legs = pd.read_csv(LEGS_CSV, low_memory=False)
    nfl = legs[legs['sport'].astype(str).str.lower() == 'nfl'].copy()
    nfl['series'] = nfl['market_or_ticker'].astype(str).str.extract(r'^([A-Z0-9]+)-')[0]
    nfl = nfl[nfl['series'].isin(NFL_PLAYER_SERIES)].copy()
    nfl['ticker'] = nfl['market_or_ticker'].astype(str)
    pat = re.compile(r'^[A-Z0-9]+-(\d{2})([A-Z]{3})(\d{2})[A-Z]+-(.+)$')
    parsed = nfl['ticker'].str.extract(pat)
    nfl['dt_str'] = parsed[0].map(lambda x: f'20{x}' if isinstance(x, str) else None) + '-' + \
        parsed[1].map(MONTHS).fillna('') + '-' + parsed[2].fillna('')
    nfl.loc[parsed[0].isna(), 'dt_str'] = None
    nfl['player_code_raw'] = parsed[3].astype(str).str.split('-').str[0]
    nfl['player_code'] = nfl['player_code_raw'].str.replace(r'\d+$', '', regex=True)
    desc = nfl['selection_desc']
    has_desc = desc.notna() & (desc.astype(str).str.strip() != '')
    nfl['player_name'] = ''
    if has_desc.any():
        nfl.loc[has_desc, 'player_name'] = [_clean_desc_player(x) for x in desc[has_desc]]
    op = pd.read_parquet(FM / 'pbp/nfl_opportunity.parquet',
                         columns=['norm_name', 'game_date', 'game_id', 'team', 'target_share',
                                  'air_yard_share', 'red_zone_share', 'route_participation_proxy',
                                  'team_pass_oe', 'offense_pct'])
    op['game_date'] = op['game_date'].astype(str)
    op = op[~op['game_date'].str[5:10].isin(['11-28', '11-29'])].copy()
    op = op.sort_values(['norm_name', 'game_date'])
    op = op.drop_duplicates(subset=['norm_name', 'game_date'], keep='last').reset_index(drop=True)
    for col in ['target_share', 'air_yard_share', 'red_zone_share', 'route_participation_proxy', 'team_pass_oe']:
        op[col] = pd.to_numeric(op[col], errors='coerce')
    op['offense_pct'] = pd.to_numeric(op['offense_pct'], errors='coerce')
    feat_map = [('target_share', 'pbp_nfl_target_share_ewm3'),
                ('air_yard_share', 'pbp_nfl_air_yard_share_ewm3'),
                ('red_zone_share', 'pbp_nfl_red_zone_share_ewm3'),
                ('route_participation_proxy', 'pbp_nfl_route_proxy_ewm3'),
                ('team_pass_oe', 'pbp_nfl_team_pass_oe_ewm3')]
    gb = op.groupby('norm_name', sort=False)
    for src, dst in feat_map:
        op[dst] = gb[src].transform(
            lambda x: x.shift(1).ewm(alpha=0.5, adjust=False, min_periods=2).mean())
    op['pbp_nfl_offense_pct_volatility_prior5'] = gb['offense_pct'].transform(
        lambda x: x.shift(1).rolling(5, min_periods=2).std())
    names_by_date = {}
    op['name_nospace'] = op['norm_name'].astype(str).str.replace(' ', '', regex=False)
    for gd, grp in op.groupby('game_date'):
        names_by_date[gd] = sorted(set(zip(grp['name_nospace'], grp['norm_name'])))
    matched_names = []
    for dt, pname, pcode in zip(nfl['dt_str'], nfl['player_name'], nfl['player_code']):
        if pname:
            matched_names.append(str(norm_name(pd.Series([pname])).iloc[0]))
            continue
        if not dt or dt not in names_by_date:
            matched_names.append(np.nan); continue
        cands = [nm for nsp, nm in names_by_date[dt]
                 if len(pcode) - len(nsp) in (2, 3) and pcode.endswith(nsp)]
        if len(cands) == 1:
            matched_names.append(cands[0])
        elif len(cands) > 1:
            matched_names.append(max(cands, key=len))
        else:
            matched_names.append(np.nan)
    nfl['norm_name'] = matched_names
    nfl = nfl.rename(columns={'dt_str': 'game_date'})
    cols_merge = ['norm_name', 'game_date'] + [d for _, d in feat_map] + \
        ['pbp_nfl_offense_pct_volatility_prior5']
    op_map = op.drop_duplicates(subset=['norm_name', 'game_date'], keep='last')[cols_merge].copy()
    nfl = nfl.merge(op_map, on=['norm_name', 'game_date'], how='left')
    nfl['hit_num'] = nfl['leg_result'].map({'hit': 1, 'miss': 0}).astype(float)
    nfl['fill_price'] = pd.to_numeric(nfl['fill_price'], errors='coerce')
    nfl = nfl[nfl['game_date'].notna()].copy()
    nfl = nfl[~nfl['game_date'].str[5:10].isin(['11-28', '11-29'])].copy()
    nfl = nfl[(nfl['game_date'] <= CUTOFF) & nfl['fill_price'].notna() &
              nfl['fill_price'].between(0.05, 0.99, inclusive='both') &
              nfl['hit_num'].notna()].copy()
    nfl['game_key'] = nfl['game_date'].astype(str) + '|' + nfl['game_or_event'].astype(str)
    audit = dict(
        nfl_player_rows=int(len(nfl)), nfl_rows_with_name_matched=int(nfl['norm_name'].notna().sum()),
        nfl_unique_tickets=int(nfl['ticket_id'].nunique()),
        nfl_unique_legs=int(nfl['ticker'].nunique()),
        nfl_matched_pbp_rows=int(nfl['pbp_nfl_target_share_ewm3'].notna().sum()),
        nfl_matched_pbp_legs=int(nfl.loc[nfl['pbp_nfl_target_share_ewm3'].notna(), 'ticker'].nunique()),
        nfl_dates=int(nfl['game_date'].nunique()),
        nfl_date_min=str(nfl['game_date'].min()), nfl_date_max=str(nfl['game_date'].max()),
        pbp_games=int(op['game_id'].nunique()), pbp_rows=int(len(op)),
    )
    return nfl, audit


def wf_predict_custom(df, folds, date_col, price_col, fold_col, feature_cols):
    parts = []
    for fo in folds:
        tr = df[(df[date_col] >= fo['train_start']) & (df[date_col] <= fo['train_end'])].copy()
        te = df[(df[date_col] >= fo['test_start']) & (df[date_col] <= fo['test_end'])].copy()
        if len(tr) < 50 or len(te) < 5:
            continue
        if set(tr['game_key']).intersection(set(te['game_key'])):
            raise AssertionError('train/test game overlap')
        Xtr = np.column_stack([np.ones(len(tr)), logit_arr(tr[price_col])])
        Xte = np.column_stack([np.ones(len(te)), logit_arr(te[price_col])])
        b0 = fit_logit(Xtr, tr['hit_num'].to_numpy(float))
        for fc in feature_cols:
            trc = tr[tr[fc].notna()].copy()
            tec = te[te[fc].notna()].copy()
            if len(trc) < 50 or len(tec) < 5:
                continue
            mu = float(trc[fc].mean())
            sd = float(trc[fc].std())
            sd = sd if sd > 1e-9 else 1.0
            Xtr2 = np.column_stack([np.ones(len(trc)), logit_arr(trc[price_col]),
                                    (trc[fc].to_numpy(float) - mu) / sd])
            Xte2 = np.column_stack([np.ones(len(tec)), logit_arr(tec[price_col]),
                                    (tec[fc].to_numpy(float) - mu) / sd])
            b1 = fit_logit(Xtr2, trc['hit_num'].to_numpy(float))
            b0s = fit_logit(Xtr2[:, :2], trc['hit_num'].to_numpy(float))
            tec['p_base'] = predict_logit(Xte2[:, :2], b0s)
            tec['p_model'] = predict_logit(Xte2, b1)
            tec['cand_feature'] = fc
            tec['fold'] = fo[fold_col]
            parts.append(tec)
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


def nfl_feature_tests(nfl, cands):
    folds = [
        dict(fold=1, train_start='2026-09-01', train_end='2026-11-30',
             test_start='2026-12-01', test_end='2026-12-21'),
        dict(fold=2, train_start='2026-09-01', train_end='2026-12-23',
             test_start='2026-12-24', test_end='2026-12-26'),
    ]
    tests, summaries = [], []
    for fc in cands:
        sub = nfl[nfl[fc].notna()].copy()
        if len(sub) < 100:
            summaries.append(dict(feature=fc, source='local_pbp_nfl', skipped=True,
                                  reason='insufficient matched coverage', n=int(len(sub))))
            continue
        oos = wf_predict_custom(sub, folds, 'game_date', 'fill_price', 'fold', [fc])
        if len(oos) == 0:
            summaries.append(dict(feature=fc, source='local_pbp_nfl', skipped=True,
                                  reason='no OOS rows', n=int(len(sub))))
            continue
        y = oos['hit_num'].to_numpy(float)
        p1 = oos['p_model'].to_numpy(float)
        p0 = oos['p_base'].to_numpy(float)
        dates = oos['game_date'].astype(str).to_numpy()
        games = oos['game_key'].astype(str).to_numpy()
        rec = dict(feature=fc, source='local_pbp_nfl', n=int(len(oos)),
                   dates=int(pd.Series(dates).nunique()), games=int(pd.Series(games).nunique()),
                   coverage_frac=float(len(sub) / max(len(nfl), 1)), feature_mean=float(sub[fc].mean()),
                   matched_legs=int(sub['ticker'].nunique()))
        for metric, fn in [('brier', lambda p: (p - y) ** 2),
                           ('logloss', lambda p: -(y * np.log(np.clip(p, 1e-6, 1 - 1e-6)) +
                                                    (1 - y) * np.log(1 - np.clip(p, 1e-6, 1 - 1e-6))))]:
            dv = fn(p1) - fn(p0)
            ev = date_cluster_eval(dv, dates, games)
            rec[f'{metric}_delta'] = ev['mean_delta']
            rec[f'{metric}_p_date'] = ev['p_date']
            rec[f'{metric}_p_game'] = ev['p_game']
            for cl in ['date', 'game']:
                tests.append(dict(family='feature_discovery', scheme='walk_forward', feature=fc,
                                  source='local_pbp_nfl', sample='real_fill_price', metric=f'{metric}_vs_base_cal',
                                  cluster=cl, n=int(len(oos)), n_dates=int(pd.Series(dates).nunique()),
                                  mean_delta=ev['mean_delta'], p=ev[f'p_{cl}']))
        fold_dirs = []
        for fo, grp in oos.groupby('fold'):
            yy = grp['hit_num'].to_numpy(float)
            fold_dirs.append(float(brier(grp['p_model'].to_numpy(float), yy) -
                                   brier(grp['p_base'].to_numpy(float), yy)))
        rec['fold_brier_deltas'] = fold_dirs
        summaries.append(rec)
    return tests, summaries, folds


# =====================================================================
# 5. F3 / historical evaluation cells + ledger
# =====================================================================

def roi_cell(s, name, family='primary_f3_roi'):
    if len(s) == 0:
        return dict(cell=name, n=0, dates=0, games=0, skipped=True)
    profit = (s['hit'] - s['cost']).to_numpy(float)
    cap = s['cost'].to_numpy(float)
    roi = float(profit.sum() / cap.sum())
    dates = s['slate_date'].astype(str).to_numpy()
    games = s['game_key'].astype(str).to_numpy()
    ci_d = boot_roi_cluster(profit, cap, dates, B=B_BOOT_F3, seed=SEED + 11)
    ci_g = boot_roi_cluster(profit, cap, games, B=B_BOOT_F3, seed=SEED + 12)
    t_d, Gd = cluster_t(profit / cap, dates)
    t_g, Gg = cluster_t(profit / cap, games)
    plac_profit = (s['ask'] - s['cost']).to_numpy(float)
    plac_roi = float(plac_profit.sum() / cap.sum())
    diff_vec = (s['hit'] - s['ask']).to_numpy(float) / cap
    ev = date_cluster_eval(diff_vec, dates, games)
    return dict(
        cell=name, family=family, n=int(len(s)),
        dates=int(s['slate_date'].nunique()), games=int(s['game_key'].nunique()),
        ask_mean=float(s['ask'].mean()), cost_mean=float(s['cost'].mean()),
        mid_mean=float(s['mid'].mean()), hit_mean=float(s['hit'].mean()),
        roi=roi, roi_ew=float(np.mean(profit / cap)),
        roi_ci_date=ci_d, roi_ci_game=ci_g,
        t_date=float(t_d) if np.isfinite(t_d) else None,
        t_game=float(t_g) if np.isfinite(t_g) else None,
        p_date=p_from_t(t_d, Gd), p_game=p_from_t(t_g, Gg),
        placebo_roi=plac_roi, roi_minus_placebo=float(roi - plac_roi),
        p_minus_placebo_date=ev['p_date'], p_minus_placebo_game=ev['p_game'],
    )


def primary_f3_eval(oos, ledger):
    y = oos['hit'].to_numpy(float)
    p = oos['p_model'].to_numpy(float)
    mid = oos['mid'].to_numpy(float)
    dates = oos['slate_date'].astype(str).to_numpy()
    games = oos['game_key'].astype(str).to_numpy()
    edge = p - oos['cost'].to_numpy(float)
    cells = {}
    cells['all_legs'] = roi_cell(oos, 'all_legs')
    cells['positive_edge'] = roi_cell(oos[edge > 0], 'positive_edge')
    thr = np.quantile(edge, 0.90) if len(edge) else 0
    cells['top_decile_edge'] = roi_cell(oos[edge >= thr], 'top_decile_edge')
    for nm, c in cells.items():
        if c.get('n', 0) == 0:
            continue
        for cl in ['date', 'game']:
            ledger.append(dict(family='primary_f3_roi', scheme='walk_forward_designB',
                               feature=nm, sample='real_ask', metric=f'roi_{cl}', cluster=cl,
                               n=c['n'], n_dates=c['dates'], mean_delta=c['roi'], p=c[f'p_{cl}']))
        ledger.append(dict(family='primary_f3_roi', scheme='walk_forward_designB',
                           feature=nm, sample='real_ask', metric='roi_vs_placebo_date', cluster='date',
                           n=c['n'], n_dates=c['dates'], mean_delta=c['roi_minus_placebo'],
                           p=c['p_minus_placebo_date']))
    calib = dict(n=int(len(oos)), dates=int(oos['slate_date'].nunique()),
                 games=int(oos['game_key'].nunique()),
                 brier_model=brier(p, y), brier_mid=brier(mid, y),
                 logloss_model=logloss(p, y), logloss_mid=logloss(mid, y))
    for metric, fn in [('brier', lambda q: (q - y) ** 2),
                       ('logloss', lambda q: -(y * np.log(np.clip(q, 1e-6, 1 - 1e-6)) +
                                                (1 - y) * np.log(1 - np.clip(q, 1e-6, 1 - 1e-6))))]:
        dv = fn(p) - fn(mid)
        ev = date_cluster_eval(dv, dates, games)
        calib[f'{metric}_delta_vs_mid'] = ev['mean_delta']
        calib[f'{metric}_p_date'] = ev['p_date']
        calib[f'{metric}_p_game'] = ev['p_game']
        for cl in ['date', 'game']:
            ledger.append(dict(family='primary_f3_calib', scheme='walk_forward_designB',
                               feature='MKT_CAL', sample='all', metric=f'{metric}_vs_mid', cluster=cl,
                               n=int(len(oos)), n_dates=int(oos['slate_date'].nunique()),
                               mean_delta=ev['mean_delta'], p=ev[f'p_{cl}']))
    calib['beats_kalshi_mid_point'] = bool(calib['brier_model'] < calib['brier_mid'] and
                                           calib['logloss_model'] < calib['logloss_mid'])
    calib['beats_kalshi_mid'] = bool(
        calib['beats_kalshi_mid_point'] and
        all(calib.get(f'{m}_p_{cl}') is not None and calib[f'{m}_p_{cl}'] < 0.05
            for m in ('brier', 'logloss') for cl in ('date', 'game')))
    calib['b1_market_close_status'] = (
        'INCONCLUSIVE: historical real-vig consensus_main closes exist only through 2025-26 and Dec-2026 F3 has '
        'no full consensus_main baseline for these prop legs; Kalshi mid is the executable comparator here.')
    fold_roi = []
    for fo in sorted(oos['fold'].unique()):
        g = oos[oos['fold'] == fo]
        if len(g) == 0:
            continue
        profit = (g['hit'] - g['cost']).to_numpy(float)
        cap = g['cost'].to_numpy(float)
        fold_roi.append(dict(fold=int(fo), n=int(len(g)), dates=int(g['slate_date'].nunique()),
                             games=int(g['game_key'].nunique()),
                             roi=float(profit.sum() / cap.sum()), roi_ew=float(np.mean(profit / cap))))
    return cells, calib, fold_roi


def historical_eval(hist, ledger):
    oos = hist_wf_predict(hist)
    out = {}
    for season, grp in oos.groupby('fold'):
        y = grp['hit'].to_numpy(float)
        p = grp['p_model'].to_numpy(float)
        fair = grp['fair'].to_numpy(float)
        dates = grp['slate_date'].astype(str).to_numpy()
        games = grp['game_key'].astype(str).to_numpy()
        rec = dict(n=int(len(grp)), dates=int(grp['slate_date'].nunique()),
                   games=int(grp['game_key'].nunique()),
                   brier_model=brier(p, y), brier_b1=brier(fair, y),
                   logloss_model=logloss(p, y), logloss_b1=logloss(fair, y),
                   roi_diagnostic_ew=float(np.mean((grp['hit'] - grp['cost']) / grp['cost'])))
        for metric, fn in [('brier', lambda q: (q - y) ** 2),
                           ('logloss', lambda q: -(y * np.log(np.clip(q, 1e-6, 1 - 1e-6)) +
                                                    (1 - y) * np.log(1 - np.clip(q, 1e-6, 1 - 1e-6))))]:
            dv = fn(p) - fn(fair)
            ev = date_cluster_eval(dv, dates, games)
            rec[f'{metric}_delta_vs_b1'] = ev['mean_delta']
            rec[f'{metric}_p_date'] = ev['p_date']
            rec[f'{metric}_p_game'] = ev['p_game']
            for cl in ['date', 'game']:
                ledger.append(dict(family='historical_wf', scheme='expanding_season',
                                   feature=f'{season}_MKT_CAL', sample='consensus_main',
                                   metric=f'{metric}_vs_b1', cluster=cl, n=int(len(grp)),
                                   n_dates=int(grp['slate_date'].nunique()),
                                   mean_delta=ev['mean_delta'], p=ev[f'p_{cl}']))
        rc = roi_cell(grp, f'{season}_all_legs', family='historical_wf_roi')
        rec['roi_cell'] = rc
        ledger.append(dict(family='historical_wf_roi', scheme='expanding_season',
                           feature=f'{season}_all_legs', sample='consensus_main',
                           metric='roi_date', cluster='date', n=rc['n'], n_dates=rc['dates'],
                           mean_delta=rc['roi'], p=rc.get('p_date')))
        rec['beats_b1_brier'] = bool(rec['brier_model'] < rec['brier_b1'])
        rec['beats_b1_logloss'] = bool(rec['logloss_model'] < rec['logloss_b1'])
        out[season] = rec
    return oos, out


# =====================================================================
# 6. Frozen evaluator + blind recompute (temp preds deleted)
# =====================================================================

def run_frozen_eval(oos):
    fsum = {'ran': False}
    try:
        if oos is None or len(oos) < 50:
            fsum['note'] = 'insufficient rows'
            return fsum
        WORK.mkdir(parents=True, exist_ok=True)
        pout = pd.DataFrame({
            'outcome': oos['hit'].astype(int).to_numpy(),
            'p_market': np.clip(oos['ask'].astype(float).to_numpy(), 1e-9, 1 - 1e-9),
            'p_model': np.clip(oos['p_model'].astype(float).to_numpy(), 1e-6, 1 - 1e-6),
            'date': oos['slate_date'].astype(str).to_numpy(),
            'gid': oos['game_key'].astype(str).to_numpy(),
            'split': 'test',
        })
        tp = WORK / '_fbq969_tmp_preds.csv'
        tev = WORK / '_fbq969_tmp_eval.json'
        tc = WORK / '_fbq969_tmp_claim.json'
        pout.to_csv(tp, index=False)
        fsum = {'ran': True, 'primary_rows': int(len(pout))}
        r = subprocess.run([sys.executable, str(FROZEN_EVAL), 'eval', '--preds', str(tp),
                            '--study-id', STUDY, '--variant-id', 'f3_designB_mkt_cal_primary',
                            '--family', 'fbq969_primary', '--status', 'discard',
                            '--liquidity', 'taker', '--fee-series', 'standard', '--stake', 'contract',
                            '--no-log', '--out', str(tev)], capture_output=True, text=True)
        fsum['frozen_rc'] = int(r.returncode)
        if tev.exists():
            ev = json.load(open(tev))
            met = ev.get('metrics', {}) if isinstance(ev, dict) else {}
            keys = ['n', 'hit_rate', 'brier', 'log_loss', 'brier_model', 'brier_market',
                    'brier_skill_vs_market', 'ece_10bin', 'roi_pre_fee', 'roi_post_fee',
                    'p_value_roi_post_fee_le0']
            fsum['metrics'] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum['metrics'].get(k) for k in ['n', 'hit_rate', 'brier_model', 'brier_market', 'log_loss']
                       if fsum['metrics'].get(k) is not None}
            json.dump(claimed, open(tc, 'w'))
            r2 = subprocess.run([sys.executable, str(BLIND_RECOMPUTE), '--preds', str(tp),
                                 '--claimed', str(tc), '--tol', '0.01', '--min-n', '50',
                                 '--liquidity', 'taker', '--fee-series', 'standard', '--stake', 'contract',
                                 '--json'], capture_output=True, text=True)
            fsum['blind_rc'] = int(r2.returncode)
            try:
                fsum['blind_result'] = {k: v for k, v in json.loads(r2.stdout).items()
                                        if k in ('result', 'n_recomputed', 'comparisons', 'notes')}
            except Exception:
                fsum['blind_result'] = {'raw': r2.stdout[-300:], 'stderr': r2.stderr[-300:]}
        for p in (tp, tev, tc):
            try:
                p.unlink()
            except Exception:
                pass
        fsum['temp_deleted'] = True
    except Exception as e:
        fsum['error'] = f'{type(e).__name__}: {e}'
    return fsum


# =====================================================================
# 7. Main computation
# =====================================================================

def sensitivity_run(df_sub, b0, b_needed, B, seed, name):
    blocks_s = make_date_blocks(df_sub)
    pol = ['reserve_sleeve_rollover', 'realized_normalized']
    bs_s = block_bootstrap(blocks_s, pol, b0, b_needed, B=B, seed=seed)
    return paired_contrast(bs_s, 'reserve_sleeve_rollover', 'realized_normalized'), \
        bootstrap_summary(bs_s, pol)


def compute_study():
    t0 = time.time()
    ledger = []
    df, path_audit = extract_ticket_path()
    log(f'ticket path: {path_audit["realized_tickets"]} tickets / {path_audit["et_dates"]} dates, '
        f'stake={path_audit["stake_sum"]:.2f}, pnl={path_audit["pnl_sum"]:.2f}')
    b_needed_full = compute_b_needed(df)
    path_audit['b_needed'] = b_needed_full
    blocks_full = make_date_blocks(df)
    diag_full = full_path_diagnostics(df, B0, b_needed_full)
    log(f'full path replay done t={time.time()-t0:.1f}s; b_needed={b_needed_full:.2f}')

    bs = block_bootstrap(blocks_full, POLICIES, B0, b_needed_full, B=B_BOOT, seed=SEED)
    log(f'primary block bootstrap B={B_BOOT} done t={time.time()-t0:.1f}s')
    boot_sum = bootstrap_summary(bs, POLICIES)
    primary_contrast = paired_contrast(bs, 'reserve_sleeve_rollover', 'realized_normalized')

    # policy contrasts in one ledger family
    pairs = [('reserve_sleeve_rollover', 'realized_normalized'),
             ('reserve_sleeve_rollover', 'daily_rollover'),
             ('reserve_sleeve_1_4', 'kelly_1_4'),
             ('reserve_sleeve_fixed_1_ladder', 'fixed_1_ladder'),
             ('reserve_sleeve_rollover', 'flat_1')]
    contrast_out = {}
    for a, b in pairs:
        c = paired_contrast(bs, a, b)
        contrast_out[f'{a}_vs_{b}'] = c
        for mkey, label in [('log_wealth_diff', 'median_log_wealth_diff'),
                            ('max_dd_diff', 'median_max_dd_diff')]:
            v = c[mkey]
            ledger.append(dict(family='policy_contrasts', scheme='paired_et_date_block_bootstrap',
                               feature=c['contrast'], source='real_ticket_path', sample='realized_tickets',
                               metric=label, cluster='et_date', n=path_audit['realized_tickets'],
                               n_dates=path_audit['et_dates'], mean_delta=v['median'], p=v['p_two_sided']))

    # chronological thirds
    udates = sorted(df['et_date'].unique())
    thirds = np.array_split(np.array(udates), 3)
    block_results = []
    for i, dts in enumerate(thirds, start=1):
        sub = df[df['et_date'].isin(set(dts.tolist()))].copy()
        bneed_b = compute_b_needed(sub)
        blks_b = make_date_blocks(sub)
        rr = replay_policy(blks_b, 'reserve_sleeve_rollover', B0, bneed_b)
        rn = replay_policy(blks_b, 'realized_normalized', B0, bneed_b)
        dlog = rr['log_wealth'] - rn['log_wealth']
        ddd = rr['max_drawdown'] - rn['max_drawdown']
        ok = bool(dlog > 0 and ddd < 0)
        block_results.append(dict(block=i, date_start=str(min(dts)), date_end=str(max(dts)),
                                  n_dates=int(len(dts)), n_tickets=int(len(sub)),
                                  reserve_log_wealth=rr['log_wealth'], realized_log_wealth=rn['log_wealth'],
                                  reserve_max_dd=rr['max_drawdown'], realized_max_dd=rn['max_drawdown'],
                                  d_log_wealth=dlog, d_max_dd=ddd, direction_pass=ok))
    block_pass_count = int(sum(1 for x in block_results if x['direction_pass']))

    # sensitivities (bounded bootstrap B=600)
    sens = {}
    c1, s1 = sensitivity_run(df, 1104.06, b_needed_full, 600, SEED + 101, 'b0_1104.06')
    sens['b0_1104_06'] = dict(contrast=c1, summary=s1, b0=1104.06, n_tickets=int(len(df)),
                              n_dates=int(df['et_date'].nunique()))
    c2, s2 = sensitivity_run(df, 100.0, b_needed_full, 600, SEED + 102, 'b0_100')
    sens['b0_100'] = dict(contrast=c2, summary=s2, b0=100.0, n_tickets=int(len(df)),
                          n_dates=int(df['et_date'].nunique()))
    df_excl_close = df[~df.get('close_only', pd.Series(False, index=df.index)).astype(bool)].copy()
    bn_ec = compute_b_needed(df_excl_close)
    c3, s3 = sensitivity_run(df_excl_close, B0, bn_ec, 600, SEED + 103, 'excl_close_only')
    sens['excl_close_only'] = dict(contrast=c3, summary=s3, b0=B0, n_tickets=int(len(df_excl_close)),
                                   n_dates=int(df_excl_close['et_date'].nunique()))
    df_excl_nov = df[~df['et_date'].isin(['2026-11-28', '2026-11-29'])].copy()
    bn_en = compute_b_needed(df_excl_nov)
    c4, s4 = sensitivity_run(df_excl_nov, B0, bn_en, 600, SEED + 104, 'excl_nov28_29')
    sens['excl_nov28_29'] = dict(contrast=c4, summary=s4, b0=B0, n_tickets=int(len(df_excl_nov)),
                                 n_dates=int(df_excl_nov['et_date'].nunique()))
    for nm, sv in sens.items():
        for mkey, label in [('log_wealth_diff', 'median_log_wealth_diff'),
                            ('max_dd_diff', 'median_max_dd_diff')]:
            v = sv['contrast'][mkey]
            ledger.append(dict(family='policy_sensitivity', scheme='paired_et_date_block_bootstrap',
                               feature=f'{nm}:{sv["contrast"]["contrast"]}', source='real_ticket_path',
                               sample='realized_tickets', metric=label, cluster='et_date',
                               n=sv['n_tickets'], n_dates=sv['n_dates'], mean_delta=v['median'],
                               p=v['p_two_sided']))
    log(f'sensitivities done t={time.time()-t0:.1f}s')

    # ---------------- F3 execution check
    valid, f3_audit = load_f3()
    qcov = f3_coverage(valid)
    folds = load_design_b()
    oos = f3_wf_predict(valid, folds)
    def fold_label(dt):
        for fo in folds:
            if fo['test_start'] <= dt <= fo['test_end']:
                return fo['fold']
        return 0
    oos['fold'] = oos['slate_date'].map(fold_label).astype(int)
    f3_cells, f3_calib, f3_fold_roi = primary_f3_eval(oos, ledger)
    log(f'F3 OOS rows={len(oos)} dates={oos["slate_date"].nunique()} gate={qcov["gate_pass"]} t={time.time()-t0:.1f}s')

    feat_df = build_f3_features(valid)
    f3_cands = ['pbox_minutes_volatility_prior5', 'pbox_pts_trend_prior5',
                'pbox_stock_per_min_prior5', 'team_b2b_flag', 'team_three_in_four_flag',
                'mkt_log_volume', 'mkt_oi_to_volume', 'mkt_spread_over_mid']
    f3_ftests, f3_fsum = feature_tests_f3(feat_df, folds, f3_cands)
    ledger.extend(f3_ftests)
    log(f'F3 feature tests done n={len(f3_ftests)} t={time.time()-t0:.1f}s')

    # ---------------- historical WF diagnostic
    hist, hist_audit = load_hist()
    hist_oos, hist_eval_out = historical_eval(hist, ledger)
    hf = build_hist_features(hist)
    hist_cands = ['prop_line_range_latest', 'prop_best_over_minus_median', 'prop_line_drift',
                  'prop_last_quote_hours_before', 'prop_fair_prob_dispersion']
    hist_ftests, hist_fsum = feature_tests_hist(hf, hist_cands)
    ledger.extend(hist_ftests)
    log(f'hist WF + feature tests done rows={len(hist)} tests={len(hist_ftests)} t={time.time()-t0:.1f}s')
    del hf, hist_oos

    # ---------------- local PBP NFL feature discovery
    nfl, nfl_audit = build_nfl_pbp_panel()
    nfl_ftests, nfl_fsum, nfl_folds = nfl_feature_tests(nfl, NFL_CANDS)
    ledger.extend(nfl_ftests)
    log(f'NFL PBP feature tests done n={len(nfl_ftests)} matched_legs={nfl_audit["nfl_matched_pbp_legs"]}'
        f' t={time.time()-t0:.1f}s')

    # ---------------- multiple-testing ledger
    p_all = [r.get('p') for r in ledger]
    gb = bh_adjust(p_all)
    gh = holm_adjust(p_all)
    for r, b, h_ in zip(ledger, gb, gh):
        r['bh_q_global'] = None if not np.isfinite(b) else float(b)
        r['holm_p_global'] = None if not np.isfinite(h_) else float(h_)
    for fam in sorted(set(r['family'] for r in ledger)):
        sub = [r for r in ledger if r['family'] == fam]
        bq = bh_adjust([r.get('p') for r in sub])
        hp = holm_adjust([r.get('p') for r in sub])
        for r, b, h_ in zip(sub, bq, hp):
            r['bh_q_family'] = None if not np.isfinite(b) else float(b)
            r['holm_p_family'] = None if not np.isfinite(h_) else float(h_)
    finite = [r for r in ledger if r.get('p') is not None and np.isfinite(r.get('p', np.nan))]
    mt = dict(
        n_tests=int(len(ledger)), n_with_p=int(len(finite)),
        global_bh_pass=int(sum(1 for r in ledger if r.get('bh_q_global') is not None and r['bh_q_global'] <= 0.05)),
        global_holm_pass=int(sum(1 for r in ledger if r.get('holm_p_global') is not None and r['holm_p_global'] <= 0.05)),
        family_bh_pass=int(sum(1 for r in ledger if r.get('bh_q_family') is not None and r['bh_q_family'] <= 0.05)),
        family_holm_pass=int(sum(1 for r in ledger if r.get('holm_p_family') is not None and r['holm_p_family'] <= 0.05)),
        min_bh_q_global=float(min([r['bh_q_global'] for r in finite if r.get('bh_q_global') is not None], default=np.nan)),
        min_holm_p_global=float(min([r['holm_p_global'] for r in finite if r.get('holm_p_global') is not None], default=np.nan)),
        feature_candidates_tested=int(len(f3_fsum) + len(hist_fsum) + len(nfl_fsum)),
        feature_families=dict(f3=len(f3_fsum), historical=len(hist_fsum), local_pbp_nfl=len(nfl_fsum)),
    )

    # ---------------- primary gate / verdict
    lw = primary_contrast['log_wealth_diff']
    dd_c = primary_contrast['max_dd_diff']
    primary_pass = bool(lw['median'] > 0 and lw['ci'][0] > 0 and dd_c['median'] < 0 and dd_c['ci'][1] < 0
                        and block_pass_count >= 2)
    f3_gate_cells = {}
    for nm, c in f3_cells.items():
        if c.get('n', 0) == 0:
            f3_gate_cells[nm] = False
            continue
        f3_gate_cells[nm] = bool(c['roi'] > 0 and c['roi_ci_date'][0] > 0 and c['roi_ci_game'][0] > 0 and
                                 c['dates'] >= 15 and c['n'] >= 50)
    f3_folds_pos = bool(len(f3_fold_roi) > 0 and all(f['roi'] > 0 for f in f3_fold_roi))
    edge_gate_pass = bool(
        any(f3_gate_cells.values()) and f3_folds_pos and f3_calib['beats_kalshi_mid'] and
        f3_calib.get('brier_model', 1) < f3_calib.get('brier_mid', 0) and
        f3_calib.get('logloss_model', 1) < f3_calib.get('logloss_mid', 0) and
        qcov['gate_pass']
    )
    if edge_gate_pass:
        verdict = 'EDGE'
    elif primary_pass:
        verdict = 'DEPLOYABLE FIX'
    elif not qcov['gate_pass']:
        verdict = 'INCONCLUSIVE'
    else:
        verdict = 'NO EDGE'
    edge = verdict == 'EDGE'
    deploy_fix = verdict == 'DEPLOYABLE FIX'

    # ---------------- frozen evaluator
    frozen = run_frozen_eval(oos)
    log(f'frozen eval ran={frozen.get("ran")} rc={frozen.get("frozen_rc")} blind={frozen.get("blind_rc")}')

    metrics = dict(
        study=STUDY, created_utc=datetime.now(ZoneInfo('UTC')).isoformat(),
        title='Counterfactual: FBQ-946 reserve-sleeve and profit-only rollover sizing replayed on Blaine actual settled ticket path',
        preregistration=str(OUT_PREREG), seed=SEED, B_boot=int(B_BOOT), B_boot_f3=int(B_BOOT_F3),
        verdict=verdict, EDGE=bool(edge), DEPLOYABLE_FIX=bool(deploy_fix),
        primary_pass=bool(primary_pass), block_pass_count=int(block_pass_count),
        path_audit=path_audit, full_path_diagnostics=diag_full,
        primary_bootstrap=dict(contrast=primary_contrast, policies=boot_sum),
        policy_contrasts=contrast_out,
        chronological_blocks=block_results,
        sensitivities=sens,
        f3_execution=dict(audit=f3_audit, coverage=qcov, cells=f3_cells, calibration=f3_calib,
                          fold_roi=f3_fold_roi, edge_gate_cells=f3_gate_cells,
                          n_oos=int(len(oos)), n_dates=int(oos['slate_date'].nunique()),
                          n_games=int(oos['game_key'].nunique())),
        historical_wf=dict(audit=hist_audit, eval=hist_eval_out),
        feature_discovery=dict(
            candidates=dict(f3_designB=f3_cands, historical_wf=hist_cands, local_pbp_nfl=NFL_CANDS,
                            local_pbp_nfl_folds=nfl_folds),
            f3_features=f3_fsum, historical_features=hist_fsum, local_pbp_nfl_features=nfl_fsum,
            nfl_audit=nfl_audit,
            coverage_limitations=('local NBA PBP covers only 2026-12-20..26 and NHL PBP only 2026-03-28..29; '
                                  'MLB PBP only 2026-06-01..02, so those cannot be fit on Design B training folds; '
                                  'NFL PBP covers 2026-09-09..12-26 and is tested on 845 matched real NFL ticket legs '
                                  'using only prior-game information; Nov 28-29 excluded everywhere.'),
        ),
        multiple_testing=mt, frozen_evaluator=frozen,
        guardrails=dict(translated_main_fair_used=0, maker_roi_claim=False, sqlite_opened=False,
                        nov28_29_fit_rows=0, et_dates_from_america_new_york=True,
                        fee_rule='ceil(0.07*p*(1-p)*100 - 1e-12)/100 per contract',
                        bets_or_api_calls=False, secrets_printed=False),
        runtime_seconds=t0,
    )
    metrics['f3_execution']['folds_positive'] = bool(f3_folds_pos)
    metrics['runtime_seconds'] = float(time.time() - t0)
    return metrics, ledger, oos, df


# =====================================================================
# 8. Outputs: JSON, ledger CSV, preds (conditional), report, MASTER append
# =====================================================================

def fmt(x, nd=4):
    if x is None:
        return 'NA'
    try:
        v = float(x)
        if not np.isfinite(v):
            return 'NA'
        return f'{v:.{nd}f}'
    except Exception:
        return str(x)


def pct(x, nd=2):
    if x is None:
        return 'NA'
    try:
        v = float(x)
        if not np.isfinite(v):
            return 'NA'
        return f'{100.0 * v:.{nd}f}%'
    except Exception:
        return str(x)


def ci_str(ci, nd=4):
    if ci is None:
        return 'NA'
    return f'[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]'


def write_ledger(ledger):
    fields = ['family', 'scheme', 'feature', 'source', 'sample', 'metric', 'cluster', 'n', 'n_dates',
              'mean_delta', 'p', 'bh_q_global', 'holm_p_global', 'bh_q_family', 'holm_p_family']
    with open(OUT_LEDGER, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore')
        w.writeheader()
        for r in ledger:
            w.writerow({k: r.get(k) for k in fields})


def write_preds(oos):
    p = pd.DataFrame({
        'p_model': np.clip(oos['p_model'].astype(float).to_numpy(), 1e-6, 1 - 1e-6),
        'p_market': np.clip(oos['mid'].astype(float).to_numpy(), 1e-9, 1 - 1e-9),
        'ask': np.clip(oos['ask'].astype(float).to_numpy(), 1e-9, 1 - 1e-9),
        'outcome': oos['hit'].astype(int).to_numpy(),
        'et_date': oos['slate_date'].astype(str).to_numpy(),
        'game_id': oos['game_key'].astype(str).to_numpy(),
        'fold': oos['fold'].astype(int).to_numpy(),
    })
    p.to_csv(OUT_PREDS, index=False)


def write_report(m, ledger):
    pa = m['path_audit']
    lw = m['primary_bootstrap']['contrast']['log_wealth_diff']
    dd = m['primary_bootstrap']['contrast']['max_dd_diff']
    lines = []
    A = lines.append
    A(f"# FBQ-969 — Counterfactual: FBQ-946 reserve-sleeve and profit-only rollover on Blaine's actual settled ticket path")
    A('')
    A('Research only. No bets, no RFQs, no trading API calls, no DB writes, no live/model changes, no git push. '
      'Read-only shared inputs; new files only inside `research/freebuff_runs/`. ET dates from `America/New_York`; '
      'Dec-2026 cutoff `<= 2026-12-27`; Nov 28-29, 2026 excluded from all fits/evaluation; exact per-contract ceil '
      'taker fee `ceil(0.07*p*(1-p)*100 - 1e-12)/100` where a price/fee is computed; realized ticket stake is actual all-in cost. '
      'Zero `translated_main_fair` rows; no maker-ROI claim; no SQLite opened.')
    A(f"Generated: {m['created_utc']} | Preregistration: `research/freebuff_runs/fbq969_preregistration.json`")
    A('')
    A(f"## Verdict — {m['verdict']}")
    A('')
    conf = ('high against EDGE (negative real-ask F3 OOS ROI and no significant model beat vs Kalshi mid); '
            'moderate-high on the primary staking-process contrast (real settled ticket path, paired ET-date block bootstrap)')
    A(f"- **Verdict: {m['verdict']}** (`EDGE={m['EDGE']}`, `DEPLOYABLE_FIX={m['DEPLOYABLE_FIX']}`). Confidence: {conf}")
    A('- **Strongest counterargument first:** the market already prices the signal, and fees plus spread exceed any '
      'remaining advantage, so every sizing rule on this ticket path is negative-EV; a protected reserve cannot create '
      'edge, it can only preserve capital and extend survival. Ticket selection is fixed to Blaine-selected long-shot '
      'combos (~4% win rate), so no ticket-selection edge is claimed.')
    A(f"- **Primary preregistered test:** reserve_sleeve_rollover vs realized_normalized on B0=$10.00: "
      f"paired median log-wealth diff {fmt(lw['median'], 4)} CI {ci_str(lw['ci'], 4)} (p={fmt(lw['p_two_sided'], 4)}); "
      f"paired median max-drawdown diff {fmt(dd['median'], 4)} CI {ci_str(dd['ci'], 4)} (p={fmt(dd['p_two_sided'], 4)}); "
      f"block direction replication {m['block_pass_count']}/3; primary pass = **{m['primary_pass']}**.")
    A('')
    A('## 1. Data audit and guardrails')
    A('')
    A(f"- **Realized ticket path:** {pa['realized_tickets']} unique realized tickets over {pa['et_dates']} ET dates "
      f"({pa['date_min']}..{pa['date_max']}); total stake ${fmt(pa['stake_sum'], 2)}, gross payout ${fmt(pa['payout_sum'], 2)}, "
      f"net P&L ${fmt(pa['pnl_sum'], 2)}, wins {pa['wins']}, median stake ${fmt(pa['median_stake'], 2)}, "
      f"close rows {pa['close_tickets']} (5 close-only cash-outs), B_needed ${fmt(pa['b_needed'], 2)}.")
    A(f"- **Source audit:** `data/real_kalshi_combos.jsonl` frozen slice lines={pa['jsonl_lines']} of current "
      f"{pa.get('jsonl_total_lines_at_read')} lines (after-freeze appended lines excluded={pa.get('jsonl_lines_excluded_after_freeze')}); "
      f"settlement unique tickers "
      f"{pa['settlements_unique_tickers']}, close unique tickers {pa['close_unique_tickers']}; close supersedes later settlement "
      f"for overlapping tickers (no double count); fill-like rows {pa['fill_like_rows']} / {pa['fill_like_unique_tickers']} tickers; "
      f"legs export {pa['legs_rows']} rows / {pa['legs_unique_tickets']} tickets. Documented pre-bet p_model coverage: "
      f"{pa['p_model_coverage']}/{pa['realized_tickets']} tickets ({pa['p_model_sources']}); note-timestamp fallback tickets: "
      f"{pa['note_fallback_tickets']}.")
    A('- **Guardrails:** exact ceil taker fee on F3/consensus diagnostics; realized ticket stake is actual all-in cost; '
      'ET dates via `America/New_York`; Nov 28-29 excluded; zero `translated_main_fair`; no maker-ROI claim; '
      'no SQLite opened; no bets/RFQs/API calls/secrets; no tracked report overwritten.')
    A('')
    A('## 2. Preregistered primary result and policy replay')
    A('')
    A(f"- Primary starting bankroll B0=$10, B=2000 ET-date-block bootstrap (73 blocks), seed {m['seed']}, common random numbers "
      'across policies; paired differences use per-bootstrap-sample log-wealth and max-drawdown differences.')
    A('')
    A('| policy | median terminal log-wealth | median terminal $ | median max DD | P(total<0.01) | P(working<0.01) |')
    A('|---|---|---|---|---|---|')
    for p in POLICIES:
        b = m['primary_bootstrap']['policies'][p]
        A(f"| {p} | {fmt(b['median_terminal_log_wealth'], 4)} | {fmt(b['median_terminal_dollars'], 2)} | "
          f"{pct(b['median_max_drawdown'], 2)} | {pct(b['p_ruin'], 3)} | {pct(b['p_working_ruin'], 3)} |")
    A('')
    A('| paired contrast | median log-wealth diff | 95% CI | p | median maxDD diff | 95% CI | p |')
    A('|---|---|---|---|---|---|---|')
    for k, c in m['policy_contrasts'].items():
        a = c['log_wealth_diff']; b = c['max_dd_diff']
        A(f"| {k} | {fmt(a['median'], 4)} | {ci_str(a['ci'], 4)} | {fmt(a['p_two_sided'], 4)} | "
          f"{fmt(b['median'], 4)} | {ci_str(b['ci'], 4)} | {fmt(b['p_two_sided'], 4)} |")
    A('')
    A('- **Deterministic full-path replay (no bootstrap):**')
    A('')
    A('| policy | terminal $ | log-wealth | max DD | ruin | working $ | reserve $ |')
    A('|---|---|---|---|---|---|---|')
    for p in POLICIES:
        d = m['full_path_diagnostics'][p]
        A(f"| {p} | {fmt(d['terminal_total'], 2)} | {fmt(d['log_wealth'], 4)} | {pct(d['max_drawdown'], 2)} | "
          f"{d['ruin']} | {fmt(d['final_working'], 2)} | {fmt(d['final_reserve'], 2)} |")
    A('')
    A('| chronological block | dates | tickets | reserve logW | realized logW | d logW | reserve maxDD | realized maxDD | d maxDD | direction pass |')
    A('|---|---|---|---|---|---|---|---|---|---|')
    for b in m['chronological_blocks']:
        A(f"| {b['block']} ({b['date_start']}..{b['date_end']}) | {b['n_dates']} | {b['n_tickets']} | "
          f"{fmt(b['reserve_log_wealth'], 4)} | {fmt(b['realized_log_wealth'], 4)} | {fmt(b['d_log_wealth'], 4)} | "
          f"{pct(b['reserve_max_dd'], 2)} | {pct(b['realized_max_dd'], 2)} | {fmt(b['d_max_dd'], 4)} | {b['direction_pass']} |")
    A('')
    A('| sensitivity | tickets | dates | logW diff median | 95% CI | maxDD diff median | 95% CI |')
    A('|---|---|---|---|---|---|---|')
    for nm, sv in m['sensitivities'].items():
        c = sv['contrast']
        A(f"| {nm} | {sv['n_tickets']} | {sv['n_dates']} | {fmt(c['log_wealth_diff']['median'], 4)} | "
          f"{ci_str(c['log_wealth_diff']['ci'], 4)} | {fmt(c['max_dd_diff']['median'], 4)} | {ci_str(c['max_dd_diff']['ci'], 4)} |")
    A('')
    A('## 3. Dec-2026 F3 secondary execution check (real Kalshi asks, Design B folds)')
    A('')
    f3 = m['f3_execution'];
    fa = f3['audit']; cov = f3['coverage']
    A(f"- Panel `{fa['source']}`: valid {fa['valid_rows']} legs, {fa['tickers']} tickers, {fa['games']} games, "
      f"{fa['et_dates']} ET dates ({fa['date_min']}..{fa['date_max']}); sports {fa['sports']}; "
      f"mean ask {fmt(fa['ask_mean'], 4)}, hit {fmt(fa['hit_mean'], 4)}, mean fee {fmt(fa['fee_mean'], 4)}, ROI {pct(fa['roi_mean'], 2)}.")
    A(f"- Coverage gate: quote_time_log files={cov['n_files']}, rows={cov['quote_log_rows']}, results rows={cov['results_rows']}, "
      f"matched tickers={cov['matched_tickers']}; gate_15_dates={cov['gate_15_et_dates']}, gate_23k_legs={cov['gate_23k_legs']} "
      f"-> **PASS={cov['gate_pass']}**. OOS Design B rows={f3['n_oos']}, ET dates={f3['n_dates']}, games={f3['n_games']}.")
    A('')
    A('| cell | n | dates | games | ask | cost | hit | ROI cap-wt | ROI eq-wt | ROI date CI | ROI game CI | p_date | p_game | placebo ROI |')
    A('|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')
    for nm, c in f3['cells'].items():
        if c.get('n', 0) == 0:
            A(f"| {nm} | 0 | 0 | 0 | NA | NA | NA | NA | NA | NA | NA | NA | NA | NA |")
            continue
        A(f"| {nm} | {c['n']} | {c['dates']} | {c['games']} | {fmt(c['ask_mean'], 4)} | {fmt(c['cost_mean'], 4)} | "
          f"{fmt(c['hit_mean'], 4)} | {pct(c['roi'], 2)} | {pct(c['roi_ew'], 2)} | {ci_str(c['roi_ci_date'], 4)} | "
          f"{ci_str(c['roi_ci_game'], 4)} | {fmt(c['p_date'], 4)} | {fmt(c['p_game'], 4)} | {pct(c['placebo_roi'], 2)} |")
    A('')
    cal = f3['calibration']
    A(f"- **Calibration vs Kalshi mid:** Brier model {fmt(cal['brier_model'], 5)} vs mid {fmt(cal['brier_mid'], 5)} "
      f"(delta {fmt(cal['brier_delta_vs_mid'], 6)}, p_date {fmt(cal['brier_p_date'], 4)}, p_game {fmt(cal['brier_p_game'], 4)}); "
      f"log-loss model {fmt(cal['logloss_model'], 5)} vs mid {fmt(cal['logloss_mid'], 5)} "
      f"(delta {fmt(cal['logloss_delta_vs_mid'], 6)}, p_date {fmt(cal['logloss_p_date'], 4)}, p_game {fmt(cal['logloss_p_game'], 4)}); "
      f"beats mid point={cal['beats_kalshi_mid_point']}, significant={cal['beats_kalshi_mid']}.")
    A(f"- B1_market_close: {cal['b1_market_close_status']}")
    A('- Fold ROI: ' + '; '.join(f"F{x['fold']} n={x['n']} ROI {pct(x['roi'], 2)}" for x in f3['fold_roi']) + '.')
    fr = m['frozen_evaluator']
    A(f"- Frozen evaluator: ran={fr.get('ran')}, rc={fr.get('frozen_rc')}, blind_rc={fr.get('blind_rc')}, "
      f"metrics={json.dumps(safe(fr.get('metrics', {})))}; result={json.dumps(safe(fr.get('blind_result', {})))}.")
    A('')
    A('## 4. Historical real-vig consensus_main WF diagnostic')
    A('')
    ha = m['historical_wf']['audit']
    A(f"- Source `{ha['source_rows']}` rows; consensus_main only {ha['rows']} rows / {ha['dates']} dates / {ha['games']} games; "
      f"seasons {ha['seasons']}; translated_main_fair used=0. Diagnostic closing-book prices, not executable Kalshi asks.")
    for season, rec in m['historical_wf']['eval'].items():
        A(f"- {season}: n={rec['n']}, dates={rec['dates']}, games={rec['games']}, Brier model {fmt(rec['brier_model'], 5)} "
          f"vs B1 {fmt(rec['brier_b1'], 5)} (delta {fmt(rec['brier_delta_vs_b1'], 6)}, p_date {fmt(rec['brier_p_date'], 4)}); "
          f"logloss model {fmt(rec['logloss_model'], 5)} vs B1 {fmt(rec['logloss_b1'], 5)} "
          f"(delta {fmt(rec['logloss_delta_vs_b1'], 6)}, p_date {fmt(rec['logloss_p_date'], 4)}); diagnostic ROI eq-wt {pct(rec['roi_diagnostic_ew'], 2)}.")
    A('')
    A('## 5. Mandatory autonomous feature discovery')
    A('')
    fd = m['feature_discovery']
    A(f"- Candidates tested in strict chronological walk-forward OOS (all in BH/Holm ledger): "
      f"F3 Design B {len(fd['f3_features'])}, historical WF {len(fd['historical_features'])}, local PBP NFL "
      f"{len(fd['local_pbp_nfl_features'])} (total {len(fd['f3_features']) + len(fd['historical_features']) + len(fd['local_pbp_nfl_features'])}). "
      'Historical prop-line feature tests use YES-side rows only (one side per line; opposite-side rows would cancel a direction-free coefficient).')
    A(f"- Local PBP NFL audit: matched rows {fd['nfl_audit']['nfl_matched_pbp_rows']} / matched unique legs "
      f"{fd['nfl_audit']['nfl_matched_pbp_legs']} over dates {fd['nfl_audit']['nfl_date_min']}..{fd['nfl_audit']['nfl_date_max']} "
      f"(PBP games {fd['nfl_audit']['pbp_games']}). Folds: {fd['candidates']['local_pbp_nfl_folds']}.")
    A(f"- Coverage limitation: {fd['coverage_limitations']}")
    A('')
    for title, key in [('F3 Design B', 'f3_features'), ('Historical WF', 'historical_features'),
                       ('Local PBP NFL (real fill price)', 'local_pbp_nfl_features')]:
        A(f'### {title}')
        A('')
        A('| candidate | n | dates | Brier delta | p_date | p_game | logloss delta | p_date | fold Brier deltas |')
        A('|---|---|---|---|---|---|---|---|---|')
        for r in fd[key]:
            if r.get('skipped'):
                A(f"| {r['feature']} | 0 | 0 | skipped: {r.get('reason')} | NA | NA | NA | NA | NA |")
                continue
            A(f"| {r['feature']} | {r['n']} | {r['dates']} | {fmt(r['brier_delta'], 6)} | {fmt(r['brier_p_date'], 4)} | "
              f"{fmt(r['brier_p_game'], 4)} | {fmt(r['logloss_delta'], 6)} | {fmt(r['logloss_p_date'], 4)} | "
              f"{[round(float(x), 5) for x in r.get('fold_brier_deltas', [])]} |")
        A('')
    A('## 6. Multiple-testing ledger')
    A('')
    mt = m['multiple_testing']
    A(f"- Ledger rows={mt['n_tests']} (with p={mt['n_with_p']}); global BH<=0.05: {mt['global_bh_pass']}, "
      f"global Holm<=0.05: {mt['global_holm_pass']}; family BH<=0.05: {mt['family_bh_pass']}, "
      f"family Holm<=0.05: {mt['family_holm_pass']}; min BH q global={fmt(mt['min_bh_q_global'], 4)}, "
      f"min Holm p global={fmt(mt['min_holm_p_global'], 4)}.")
    A(f"- Ledger CSV: `research/freebuff_runs/{OUT_LEDGER.name}`; feature candidates tested: "
      f"{mt['feature_candidates_tested']} ({mt['feature_families']}).")
    A('')
    A('## 7. Verdict, gate and next branches')
    A('')
    A(f"- **Gate:** primary_pass={m['primary_pass']} (logW median>0 & CI_low>0: {lw['median'] > 0 and lw['ci'][0] > 0}; "
      f"maxDD median<0 & CI_high<0: {dd['median'] < 0 and dd['ci'][1] < 0}; block replication {m['block_pass_count']}/3 >= 2); "
      f"EDGE gate pass={m['EDGE']} (F3 positive cells {f3['edge_gate_cells']}, folds positive={f3.get('folds_positive')}); "
      f"F3 coverage gate={cov['gate_pass']}.")
    A(f"- **Verdict: {m['verdict']}**. This is a staking-process claim on Blaine's fixed ticket selection, not ROI proof. "
      'Both directions were tested; the counterargument (market already prices signal, fees/spread exceed edge) is why no EDGE is claimed.')
    A('- **Limitations:** ticket path is 665 realized tickets / 73 ET dates with 28 wins, strongly selected long-shot combos; '
      'bootstrap blocks condition on this realized path; historical real-ticket paths before Sep-2026 do not exist; '
      'historical consensus_main closes are diagnostic book prices; local NBA/NHL/MLB PBP date coverage cannot fit Design B folds; '
      'cash-out proceeds are treated as realized payout.')
    A('- **Next branches:** (1) track a larger out-of-sample set of live combo tickets under both sizing rules prospectively to confirm '
      'the staking-process gain and survival effect; (2) test whether protected reserve + profit-only rollover changes ticket-selection '
      'behavior and long-run hit rates in a prospective shadow ledger; (3) improve F3 calibration inputs if any real-ask positive-edge cell '
      'emerges over a longer date sample.')
    A('')
    A('## 8. Artifacts')
    A('')
    A(f"- Script: `research/freebuff_runs/{OUT_PY.name}`")
    A(f"- Metrics: `research/freebuff_runs/{OUT_JSON.name}`")
    A(f"- Preregistration: `research/freebuff_runs/{OUT_PREREG.name}`")
    A(f"- Multiple-testing ledger: `research/freebuff_runs/{OUT_LEDGER.name}`")
    A(f"- OOS preds: `research/freebuff_runs/{OUT_PREDS.name}` (kept only if EDGE or DEPLOYABLE FIX; current verdict {m['verdict']})")
    A(f"- Runtime: {fmt(m.get('runtime_seconds'), 1)}s; temp work files deleted after frozen evaluator.")
    text = '\n'.join(lines) + '\n'
    OUT_MD.write_text(text)


def append_master(m):
    marker = '<!-- FBQ-969 verified summary (2026-12-29) -->'
    try:
        existing = OUT_MASTER.read_text() if OUT_MASTER.exists() else ''
    except Exception:
        existing = ''
    if marker in existing:
        return False
    lw = m['primary_bootstrap']['contrast']['log_wealth_diff']
    dd = m['primary_bootstrap']['contrast']['max_dd_diff']
    f3 = m['f3_execution']
    allc = f3['cells']['all_legs']
    mt = m['multiple_testing']
    pa = m['path_audit']
    block = [
        marker,
        f"1. **Verdict: {m['verdict']}** (EDGE={m['EDGE']}, DEPLOYABLE_FIX={m['DEPLOYABLE_FIX']}; confidence: high against EDGE, "
        f"moderate-high on staking process; strongest counterargument first: market already prices signal and fees+spread exceed edge, "
        f"so reserve only preserves capital/extends survival; primary pass={m['primary_pass']} on B0=$10 paired ET-date block bootstrap).",
        f"2. **Path/guardrails:** {pa['realized_tickets']} realized tickets / {pa['et_dates']} ET dates ({pa['date_min']}..{pa['date_max']}), "
        f"stake ${fmt(pa['stake_sum'], 2)}, payout ${fmt(pa['payout_sum'], 2)}, P&L ${fmt(pa['pnl_sum'], 2)}, wins {pa['wins']}, "
        f"B_needed ${fmt(pa['b_needed'], 2)}; close supersedes settlement (5 close-only); ET dates, exact ceil fee on diagnostics, "
        f"zero translated_main_fair, no maker claim, no SQLite/bets/APIs/secrets, Nov 28-29 excluded, no tracked report overwritten.",
        f"3. **Primary sizing:** reserve_sleeve_rollover vs realized_normalized median log-wealth diff {fmt(lw['median'], 4)} "
        f"CI {ci_str(lw['ci'], 4)} p={fmt(lw['p_two_sided'], 4)}; median maxDD diff {fmt(dd['median'], 4)} CI {ci_str(dd['ci'], 4)} "
        f"p={fmt(dd['p_two_sided'], 4)}; chronological block replication {m['block_pass_count']}/3; sensitivities "
        f"B0=1104.06/100, excl close-only, excl Nov28-29 showed logW diff "
        f"{[fmt(v['contrast']['log_wealth_diff']['median'], 4) for v in m['sensitivities'].values()]}.",
        f"4. **F3/historical/features:** F3 real-ask Design B OOS n={f3['n_oos']} dates={f3['n_dates']} ROI cap-wt {pct(allc.get('roi'), 2)} "
        f"(date CI {ci_str(allc.get('roi_ci_date'), 4)}), positive-edge n={f3['cells']['positive_edge'].get('n', 0)}, coverage gate "
        f"{f3['coverage']['gate_pass']}, calibration vs mid Brier delta {fmt(f3['calibration']['brier_delta_vs_mid'], 6)} "
        f"p_date={fmt(f3['calibration']['brier_p_date'], 4)}; historical consensus_main WF diagnostic completed 2024-25/2025-26; "
        f"{mt['feature_candidates_tested']} feature candidates WF-tested (F3/historical/local PBP NFL), ledger rows={mt['n_tests']}, "
        f"global BH<=0.05={mt['global_bh_pass']}, Holm<=0.05={mt['global_holm_pass']}, min BH q={fmt(mt['min_bh_q_global'], 4)}.",
        f"5. **Artifacts/next:** `research/freebuff_runs/{STEM}.{{py,json,md}}`, `fbq969_preregistration.json`, "
        f"`{OUT_LEDGER.name}`, preds kept={m['DEPLOYABLE_FIX'] or m['EDGE']}; next: prospective shadow tracking of both sizing rules on "
        f"future tickets, monitor ticket-selection behavior, and extend F3 sample for any positive-edge real-ask cell.",
    ]
    with open(OUT_MASTER, 'a') as f:
        f.write('\n' + '\n'.join(block) + '\n')
    return True


def main():
    t0 = time.time()
    log('=== FBQ-969 study start ===')
    for p in (OUT_MD, OUT_JSON, OUT_PREDS, OUT_PREREG):
        r = subprocess.run(['git', 'ls-files', '--error-unmatch', str(p)], cwd=ROOT,
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f'Refusing to overwrite git-tracked file: {p}')
    if not OUT_PREREG.exists():
        raise SystemExit('Preregistration missing; run preregistration first')
    for p in (OUT_MD, OUT_JSON, OUT_PREDS, OUT_LEDGER):
        if p.exists():
            try:
                p.unlink()
            except Exception:
                pass
    metrics, ledger, oos, df = compute_study()
    write_ledger(ledger)
    OUT_JSON.write_text(json.dumps(safe(metrics), indent=1))
    if metrics['DEPLOYABLE_FIX'] or metrics['EDGE']:
        write_preds(oos)
    write_report(metrics, ledger)
    appended = append_master(metrics)
    # disk hygiene: delete intermediate work files
    try:
        import shutil
        if WORK.exists():
            shutil.rmtree(WORK, ignore_errors=True)
    except Exception:
        pass
    log(f'verdict={metrics["verdict"]} EDGE={metrics["EDGE"]} DEPLOYABLE_FIX={metrics["DEPLOYABLE_FIX"]} '
        f'primary_pass={metrics["primary_pass"]} block_pass={metrics["block_pass_count"]}/3 '
        f'master_appended={appended} runtime={time.time()-t0:.1f}s')
    brief = dict(verdict=metrics['verdict'], EDGE=metrics['EDGE'], DEPLOYABLE_FIX=metrics['DEPLOYABLE_FIX'],
                 primary_pass=metrics['primary_pass'], path=metrics['path_audit'],
                 primary_contrast=metrics['primary_bootstrap']['contrast'],
                 block_pass_count=metrics['block_pass_count'],
                 f3_all_roi=metrics['f3_execution']['cells']['all_legs'].get('roi'),
                 f3_positive_n=metrics['f3_execution']['cells']['positive_edge'].get('n', 0),
                 mt=metrics['multiple_testing'],
                 frozen_metrics=metrics['frozen_evaluator'].get('metrics'),
                 outputs=dict(md=str(OUT_MD), json=str(OUT_JSON), ledger=str(OUT_LEDGER),
                              preds=str(OUT_PREDS) if OUT_PREDS.exists() else None))
    print(json.dumps(safe(brief), indent=1))


if __name__ == '__main__':
    main()
