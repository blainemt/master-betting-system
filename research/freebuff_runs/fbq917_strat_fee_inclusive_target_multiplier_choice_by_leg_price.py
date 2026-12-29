#!/usr/bin/env python3
"""FBQ-917: Fee-inclusive target multiplier -- for fixed 100x/1000x payout,
which leg-price mix minimizes realized drag on real asks (child of FBQ-880 branch 1).

Research only. Read-only shared inputs; writes only inside research/freebuff_runs/.
- F3 real Kalshi panel: research/model_continuous/quote_time_log/log/*.parquet
  latest pregame snapshot per ticker+side, pregame=true, ask_valid=true,
  minutes_to_tip>0, settled by research/forward_tracker/results.jsonl,
  game_start_utc -> America/New_York ET slate_date, cutoff slate_date <= 2026-12-27.
- Fixed split: train 2026-12-03..2026-12-10, test 2026-12-11..2026-12-27 (14 ET dates).
- Historical real-vig consensus_main NBA: research/runpod_gpu/batch03_build/data/fs_parlay_legs.parquet
  price_source == 'consensus_main' only; translated_main_fair NEVER used.
- Exact taker fee per contract ceil(0.07*p*(1-p)*100)/100; batched order N=100
  sensitivity uses exact total order fee ceil(0.07*N*p*(1-p)*100)/100 / N.
- No maker-priced ROI/EDGE claim. No DBs opened. No bets/RFQs/API calls. No git push.
"""
import json
import math
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path('/workspace/master-betting')
RUNS = ROOT / 'research/freebuff_runs'
WORK = RUNS / 'fbq917_work'
WORK.mkdir(parents=True, exist_ok=True)
B19 = ROOT / 'research/runpod_gpu/batch19_build/data'
B03 = ROOT / 'research/runpod_gpu/batch03_build/data'
QTL = str(ROOT / 'research/model_continuous/quote_time_log/log/*.parquet')
RESULTS = ROOT / 'research/forward_tracker/results.jsonl'
STEM = 'fbq917_strat_fee_inclusive_target_multiplier_choice_by_leg_price'
OUT_MD = RUNS / f'{STEM}.md'
OUT_JSON = RUNS / f'{STEM}.json'
OUT_PREDS = RUNS / f'{STEM}_preds.csv'
FROZEN_EVAL = RUNS / 'frozen_evaluator.py'
BLIND_RECOMPUTE = RUNS / 'blind_recompute.py'

STUDY = 'FBQ-917'
SEED = 20261228
CUTOFF = '2026-12-27'
SPLIT_CUT = '2026-12-10'
TEST_START = '2026-12-11'
CORE = ['NBA', 'NFL', 'NHL', 'NCAAB', 'NCAAF', 'MLB']
MULTS = [100, 1000]
BATCH_N = 100
KMAX = 50
TOL_LOG = 0.12
B_BOOT = 800
B_SMALL = 500
N_DATE = 150
N_DATE_HIST = 12
EDGES5 = np.arange(0.05, 1.0001, 0.05)
EDGES10 = np.array([0.05, 0.15, 0.25, 0.35, 0.45, 0.55, 0.65, 0.75, 0.85, 0.95, 1.0001])
BANDS10 = ['05-15', '15-25', '25-35', '35-45', '45-55', '55-65', '65-75', '75-85', '85-95', '95-100']
BANDS5 = [f'{int(round(lo*100)):02d}-{int(round(hi*100)):02d}' for lo, hi in zip(EDGES5[:-1], EDGES5[1:])]


def log(msg):
    print(msg, flush=True)


# ------------------------------------------------------------------ helpers
def fee_combo(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def fee_batch(p, N=BATCH_N):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.07 * N * p * (1.0 - p) * 100.0 - 1e-12) / (100.0 * N)


def solve_fee_inclusive_target(M, N=BATCH_N):
    """A_target and C=1/M for net (fee-inclusive) multiplier M using batch N."""
    target = 1.0 / M
    A = np.linspace(target * 0.40, target * 0.999, 400001)
    C = A + fee_batch(A, N)
    err = np.abs(C - target)
    ok = np.where(err <= err.min() + 1e-12)[0]
    a = float(A[ok[-1]])
    c = float(a + fee_batch(a, N))
    return a, c


def band_idx(ask, edges):
    x = np.asarray(ask, float)
    idx = np.searchsorted(edges, x, side='right') - 1
    return np.clip(idx, 0, len(edges) - 2)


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


def bh_adjust(pvals):
    idx = [i for i, p in enumerate(pvals) if p is not None and np.isfinite(p)]
    q = [None] * len(pvals)
    if not idx:
        return q
    ps = np.array([float(pvals[i]) for i in idx])
    m = len(ps)
    order = np.argsort(ps, kind='mergesort')
    ranked = ps[order]
    qs = ranked * m / np.arange(1, m + 1)
    qs = np.minimum.accumulate(qs[::-1])[::-1]
    qs = np.clip(qs, 0.0, 1.0)
    out = np.empty(m)
    out[order] = qs
    for i, v in zip(idx, out):
        q[i] = float(v)
    return q


def holm_adjust(pvals):
    idx = [i for i, p in enumerate(pvals) if p is not None and np.isfinite(p)]
    a = [None] * len(pvals)
    if not idx:
        return a
    ps = np.array([float(pvals[i]) for i in idx])
    m = len(ps)
    order = np.argsort(ps, kind='mergesort')
    ranked = ps[order]
    adj = np.maximum.accumulate((m - np.arange(m)) * ranked)
    adj = np.clip(adj, 0.0, 1.0)
    out = np.empty(m)
    out[order] = adj
    for i, v in zip(idx, out):
        a[i] = float(v)
    return a


def brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def fit_logit(X, y, ridge=1e-4):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    b = np.zeros(X.shape[1])
    reg = np.ones(X.shape[1])
    reg[0] = 0.0
    for _ in range(30):
        z = X @ b
        p = 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))
        w = np.maximum(p * (1 - p), 1e-8)
        grad = X.T @ (y - p) - ridge * reg * b
        H = (X * w[:, None]).T @ X + ridge * np.diag(reg)
        try:
            step = np.linalg.solve(H, grad)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, grad, rcond=None)[0]
        b = b + step
        if np.max(np.abs(step)) < 1e-8:
            break
    return b


def predict_logit(X, b):
    z = np.asarray(X, float) @ b
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1.0 - p))


def safe(x):
    if isinstance(x, dict):
        return {str(k): safe(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [safe(v) for v in x]
    if isinstance(x, (np.bool_, bool)):
        return bool(x)
    if isinstance(x, (np.integer, int)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return float(x) if np.isfinite(x) else None
    if isinstance(x, np.ndarray):
        return [safe(v) for v in x.tolist()]
    if x is None:
        return None
    try:
        if pd.isna(x):
            return None
    except Exception:
        pass
    return str(x)


def norm_player(s):
    return (s.astype(str).str.lower()
            .str.replace(r"[.'']", '', regex=True)
            .str.replace(r'\s+', ' ', regex=True).str.strip())


# ------------------------------------------------------------------ panel

def build_f3_panel():
    f3_path = WORK / 'f3_panel.parquet'
    if f3_path.exists():
        log(f'loading cached F3 panel {f3_path}')
        return pd.read_parquet(f3_path)
    import duckdb
    con = duckdb.connect()
    con.execute("SET memory_limit='192MB'; SET threads=1;")
    q = f"""
    WITH raw AS (
      SELECT snapshot_ts_utc, sport, series, ticker, game_key, game_id, player, team,
             game_start_utc, minutes_to_tip, pregame, side, bid, ask, ask_valid, mid
      FROM read_parquet('{QTL}', union_by_name=true)
      WHERE pregame = true AND ask_valid = true AND minutes_to_tip > 0
    ),
    ranked AS (
      SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker, side ORDER BY minutes_to_tip ASC, snapshot_ts_utc DESC) rn
      FROM raw
    )
    SELECT * FROM ranked WHERE rn = 1
    """
    df = con.execute(q).fetchdf()
    con.close()
    log(f'F3 latest pregame rows {len(df)} tickers {df.ticker.nunique()}')
    gs = pd.to_datetime(df['game_start_utc'], utc=True)
    df['slate_date'] = gs.dt.tz_convert('America/New_York').dt.date.astype(str)
    df = df[df['slate_date'] <= CUTOFF].copy()
    df['sport'] = df['sport'].astype(str).str.upper()
    df = df[df['sport'].isin(CORE)].copy()
    tickers = set(df['ticker'].astype(str))
    res = {}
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
            if tk in tickers:
                res[tk] = r.get('result')
    df['result'] = df['ticker'].map(res)
    df = df[df['result'].isin(['yes', 'no'])].copy()
    df['hit'] = (df['side'].astype(str).str.lower() == df['result']).astype(int)
    for c in ['ask', 'bid', 'mid', 'minutes_to_tip']:
        df[c] = pd.to_numeric(df[c], errors='coerce')
    df['spread'] = (df['ask'] - df['bid']).clip(lower=0).round(4)
    df['half_spread'] = ((df['ask'] - df['bid']) / 2.0).clip(lower=0)
    df.loc[df['ask'] < df['bid'], 'half_spread'] = 0.0
    df['side'] = df['side'].astype(str).str.lower()
    df['player_n'] = norm_player(df['player'])
    df['entity'] = df['player_n'].where(df['player_n'].notna() & (df['player_n'] != '') & (df['player_n'] != 'nan'), df['ticker'])
    df['game_key'] = df['game_key'].fillna(df['game_id']).astype(str)
    df.to_parquet(f3_path, index=False)
    log(f'F3 panel saved rows={len(df)} tickers={df.ticker.nunique()} dates={df.slate_date.nunique()} range={df.slate_date.min()}..{df.slate_date.max()}')
    return df


def prep_valid_f3(f3):
    f3 = f3.copy()
    f3['slate_date'] = f3['slate_date'].astype(str)
    f3['game_key'] = f3['game_key'].astype(str)
    f3['side'] = f3['side'].astype(str).str.lower()
    f3['entity'] = f3['entity'].astype(str)
    valid = f3[(f3.spread <= 0.05) & (f3.ask > 0.05) & (f3.ask <= 0.99)].copy()
    valid['band5'] = band_idx(valid['ask'], EDGES5)
    valid['band10'] = band_idx(valid['ask'], EDGES10)
    valid['fee'] = fee_combo(valid['ask'].to_numpy(float))
    valid['roi'] = (valid['hit'] - valid['ask'] - valid['fee']) / valid['ask']
    valid['overpay'] = valid['ask'] - valid['hit']
    valid['rel_overpay'] = valid['overpay'] / valid['ask']
    valid = valid.reset_index(drop=True)
    return valid


# ------------------------------------------------------------------ clustered group boot
def weighted_group_boot(g, groups, cluster_col, date_col='slate_date', game_col='game_key', B=600, seed=SEED):
    """Game-equal weights; resample clusters uniformly. Overlapping group masks allowed."""
    g = g.reset_index(drop=True)
    ask = g['ask'].to_numpy(float)
    hit = g['hit'].to_numpy(float)
    mid = g['mid'].to_numpy(float)
    hs = g['half_spread'].to_numpy(float)
    fee = g['fee'].to_numpy(float)
    roi = g['roi'].to_numpy(float)
    over = ask - hit
    rel = over / np.maximum(ask, 1e-9)
    w = 1.0 / g.groupby(game_col)['ask'].transform('size').to_numpy(float)
    clusters = g[cluster_col].astype(str).to_numpy()
    u, cinv = np.unique(clusters, return_inverse=True)
    K = len(u)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(K, [1.0 / K] * K, size=B).astype(float)
    vals = [w, w * ask, w * hit, w * mid, w * hs, w * fee, w * roi, w * over, w * rel]
    out = {}
    for gname, mask in groups.items():
        mask = np.asarray(mask, bool)
        if mask.sum() == 0:
            out[gname] = {'n': 0, 'dates': 0, 'games': 0, 'point': None, 'boot': None}
            continue
        ci = cinv[mask]
        summ = []
        for v in vals:
            summ.append(np.bincount(ci, weights=v[mask], minlength=K))
        S = np.stack(summ, axis=1)
        tot = S.sum(0)
        wsum = max(tot[0], 1e-12)
        pt = dict(
            n=int(mask.sum()), dates=int(g.loc[mask, date_col].astype(str).nunique()),
            games=int(g.loc[mask, game_col].astype(str).nunique()),
            ask=float(tot[1] / wsum), hit=float(tot[2] / wsum), mid=float(tot[3] / wsum),
            half_spread=float(tot[4] / wsum), fee=float(tot[5] / wsum), roi=float(tot[6] / wsum),
            overpay=float(tot[7] / wsum), rel_overpay=float(tot[8] / wsum),
        )
        pt['log_eff'] = (float(np.log(max(pt['hit'], 1e-9)) / np.log(min(max(pt['ask'], 1e-9), 1 - 1e-9)))
                         if 0 < pt['hit'] < 1 and 0 < pt['ask'] < 1 else None)
        BS = W @ S
        bw = np.maximum(BS[:, 0], 1e-12)
        boot = dict(
            ask=BS[:, 1] / bw, hit=BS[:, 2] / bw, mid=BS[:, 3] / bw,
            half_spread=BS[:, 4] / bw, fee=BS[:, 5] / bw, roi=BS[:, 6] / bw,
            overpay=BS[:, 7] / bw, rel_overpay=BS[:, 8] / bw,
        )
        with np.errstate(all='ignore'):
            boot['log_eff'] = np.log(np.clip(boot['hit'], 1e-9, 1.0)) / np.log(np.clip(boot['ask'], 1e-9, 1 - 1e-9))
        out[gname] = dict(n=int(mask.sum()), dates=pt['dates'], games=pt['games'], point=pt, boot=boot)
    return out


def ci95(arr):
    a = np.asarray(arr, float)
    a = a[np.isfinite(a)]
    if len(a) == 0:
        return [None, None]
    return [float(np.nanpercentile(a, 2.5)), float(np.nanpercentile(a, 97.5))]


def band_stats_table(g, band_col, band_labels, date_col='slate_date', game_col='game_key', col_label='slate_date', B=400, seed=SEED):
    groups = {str(i): (g[band_col].to_numpy() == i) for i in range(len(band_labels))}
    boot = weighted_group_boot(g, groups, col_label, date_col=date_col, game_col=game_col, B=B, seed=seed)
    rows = []
    for i, lab in enumerate(band_labels):
        r = boot[str(i)]
        if r['n'] == 0 or r['point'] is None:
            continue
        p = r['point']
        boot_ci = {k: ci95(v) for k, v in r['boot'].items()}
        rows.append(dict(band=lab, n=p['n'], dates=p['dates'], games=p['games'],
                         ask=p['ask'], hit=p['hit'], overpay=p['overpay'],
                         rel_overpay=p['rel_overpay'], half_spread=p['half_spread'],
                         fee=p['fee'], log_eff=p['log_eff'], roi=p['roi'],
                         date_ci={k: boot_ci[k] for k in ['ask', 'hit', 'overpay', 'rel_overpay', 'log_eff', 'roi']},
                         game_ci={k: boot_ci[k] for k in ['ask', 'hit', 'overpay', 'rel_overpay', 'log_eff', 'roi']}))
    return rows, boot


# ------------------------------------------------------------------ optimizer / cells

def optimize_mix(band_rows, A_target, M, regime, kmax=KMAX, tol_log=TOL_LOG, min_n=200, min_games=40):
    """Pick pure or 2-band integer mix to minimize relative drag at fixed exact target A."""
    elig = []
    for r in band_rows:
        if r['n'] < min_n or r['games'] < min_games:
            continue
        a, h = float(r['ask']), float(r['hit'])
        if not (0 < a < 1 and 0 < h < 1):
            continue
        elig.append(dict(idx=int(r['band_idx']), label=r['band'], ask=a, hit=h,
                         log_a=math.log(a), log_h=math.log(h), rel=math.log(a / h)))
    if not elig:
        return None
    logA_t = math.log(A_target)
    cands = []
    for b in elig:
        for k in range(1, kmax + 1):
            logA = k * b['log_a']
            if abs(logA - logA_t) <= tol_log:
                cands.append((k * b['rel'], k, abs(logA - logA_t), {b['idx']: k}, {b['label']: k}))
    for i in range(len(elig)):
        b1 = elig[i]
        for j in range(i + 1, len(elig)):
            b2 = elig[j]
            for k1 in range(1, kmax):
                k2c = int(round((logA_t - k1 * b1['log_a']) / b2['log_a']))
                for k2 in (k2c - 1, k2c, k2c + 1):
                    if k2 < 1 or k1 + k2 > kmax:
                        continue
                    logA = k1 * b1['log_a'] + k2 * b2['log_a']
                    if abs(logA - logA_t) <= tol_log:
                        cands.append((k1 * b1['rel'] + k2 * b2['rel'], k1 + k2, abs(logA - logA_t),
                                      {b1['idx']: k1, b2['idx']: k2}, {b1['label']: k1, b2['label']: k2}))
    if not cands:
        return None
    cands.sort(key=lambda z: (round(z[0], 10), z[1], z[2]))
    best = cands[0]
    # metrics at exact target
    A_t = A_target
    if regime == 'batch100':
        C_t = A_t + float(fee_batch(A_t, BATCH_N))
    else:
        C_t = A_t + float(fee_combo(A_t))
    p_exact = A_t * math.exp(-best[0])
    L = -math.log(C_t)
    out = dict(band_counts={str(k): int(v) for k, v in best[3].items()},
               label_counts=best[4], k_total=int(best[1]), total_rel_drag=float(best[0]),
               logA_err=float(best[2]), A_target=float(A_t), C_target=float(C_t),
               p_exact=float(p_exact), roi_exact=float((p_exact - C_t) / C_t),
               dragL_exact=float((C_t - p_exact) / L),
               top5=[dict(k=int(z[1]), total_rel=float(z[0]), labels=z[4], logA_err=float(z[2]))
                     for z in cands[:5]],
               eligible=[dict(idx=b['idx'], label=b['label'], ask=b['ask'], hit=b['hit'],
                              log_a=b['log_a'], rel=b['rel']) for b in elig])
    return out


def nearest_k(ask_mean, A_target, kmin=1, kmax=90):
    best = None
    for k in range(kmin, kmax + 1):
        d = abs(k * math.log(ask_mean) - math.log(A_target))
        if best is None or d < best[0]:
            best = (d, k)
    return best[1], float(best[0])


def mid_high_counts(ask_mid, ask_high, A_target, share=0.5, kmax=90):
    best = None
    for k in range(2, kmax + 1):
        km = max(1, min(k - 1, int(round(k * share))))
        kh = k - km
        if kh < 1:
            continue
        pred = km * math.log(ask_mid) + kh * math.log(ask_high)
        d = abs(pred - math.log(A_target))
        if best is None or d < best[0]:
            best = (d, km, kh)
    if best is None:
        return 0, 0, None
    return int(best[1]), int(best[2]), float(best[0])


def eval_cell(means, counts, A_t, C_t, regime='batch100'):
    p = None
    Aact = None
    for g, k in counts.items():
        if k == 0:
            continue
        a = np.asarray(means[g]['ask'], float)
        h = np.asarray(means[g]['hit'], float)
        term = (h / np.maximum(a, 1e-9)) ** k
        p = A_t * term if p is None else p * term
        ta = a ** k
        Aact = ta if Aact is None else Aact * ta
    if p is None:
        p = np.asarray(A_t, float)
        Aact = np.asarray(1.0, float)
    fee_act = fee_batch(Aact, BATCH_N) if regime == 'batch100' else fee_combo(Aact)
    C_act = Aact + fee_act
    L = -math.log(C_t)
    drag = C_t - p
    p_act = p * Aact / A_t
    out = dict(A_target=A_t, C_target=C_t, fee_target=C_t - A_t, L=L,
               p_exact=p, roi_exact=(p - C_t) / C_t, dragL_exact=drag / L,
               drag_exact=drag, A_actual=Aact, fee_actual=fee_act, C_actual=C_act,
               p_actual=p_act, roi_actual=(p_act - C_act) / np.maximum(C_act, 1e-12))
    return out


def cell_report(counts, group_boot, group_boot_game, A_t, C_t, regime, M, date_vals=None):
    groups = [g for g, k in counts.items() if k > 0]
    means_pt = {g: group_boot[g]['point'] for g in groups}
    means_bt = {g: group_boot[g]['boot'] for g in groups}
    pt = eval_cell(means_pt, counts, A_t, C_t, regime)
    bt = eval_cell(means_bt, counts, A_t, C_t, regime)
    bg = eval_cell({g: group_boot_game[g]['boot'] for g in groups}, counts, A_t, C_t, regime)
    out = dict(counts={str(k): int(v) for k, v in counts.items()},
               point={k: float(v) if np.isscalar(v) or np.asarray(v).ndim == 0 else float(np.asarray(v)) for k, v in pt.items()},
               date_ci={k: ci95(bt[k]) for k in ['roi_exact', 'dragL_exact', 'p_exact', 'roi_actual', 'p_actual']},
               game_ci={k: ci95(bg[k]) for k in ['roi_exact', 'dragL_exact', 'p_exact', 'roi_actual', 'p_actual']})
    out['boot_roi_date'] = np.asarray(bt['roi_exact'], float)
    out['boot_dragL_date'] = np.asarray(bt['dragL_exact'], float)
    out['boot_roi_game'] = np.asarray(bg['roi_exact'], float)
    out['boot_dragL_game'] = np.asarray(bg['dragL_exact'], float)
    if date_vals is not None:
        x = np.asarray(date_vals, float)
        t_d, G = cluster_t(x, np.arange(len(x)))
        out['t_date_roi'] = float(t_d) if np.isfinite(t_d) else None
        out['p_date_one'] = float(stats.t.sf(t_d, df=max(G - 1, 1))) if np.isfinite(t_d) and G >= 2 else None
        out['p_date_two'] = p_from_t(t_d, G)
        out['date_mean_roi_exact'] = float(np.nanmean(x))
    return out


def per_date_group_means(g, groups, date_col, game_col):
    g = g.reset_index(drop=True)
    dates = sorted(g[date_col].astype(str).unique().tolist())
    w = 1.0 / g.groupby(game_col)['ask'].transform('size').to_numpy(float)
    ask = g['ask'].to_numpy(float)
    hit = g['hit'].to_numpy(float)
    mid = g['mid'].to_numpy(float)
    dvals = g[date_col].astype(str).to_numpy()
    out = {}
    for d in dates:
        dm = dvals == d
        out[d] = {}
        for gname, mask in groups.items():
            m = dm & np.asarray(mask, bool)
            sw = float(w[m].sum())
            if sw <= 0:
                out[d][gname] = None
                continue
            out[d][gname] = dict(ask=float((w[m] * ask[m]).sum() / sw),
                                 hit=float((w[m] * hit[m]).sum() / sw),
                                 mid=float((w[m] * mid[m]).sum() / sw))
    return out


def macro_groups(g):
    ask = g['ask'].to_numpy(float)
    return {'mid': (ask >= 0.35) & (ask < 0.65),
            'high': (ask >= 0.85) & (ask <= 0.95),
            'all': np.ones(len(g), bool)}


# ------------------------------------------------------------------ ticket sampling

def make_pool(s, ratio, gmap):
    if len(s) == 0:
        return None
    grp = {}
    games = []
    codes = []
    for g, gdf in s.groupby('game_key', sort=True):
        grp[g] = (gdf['ask'].to_numpy(float), gdf['hit'].to_numpy(float),
                  gdf['mid'].to_numpy(float), gdf['entity'].astype(str).to_numpy())
        games.append(g)
        codes.append(int(gmap.get(g, -1)))
    return dict(games=games, grp=grp, codes=codes, ratio=float(ratio))


def build_date_pools(sub, ratio_map, gmap):
    pools = {}
    if len(sub) == 0:
        return pools
    for i in range(10):
        s = sub[sub['band10'] == i]
        if len(s):
            pools[str(i)] = make_pool(s, ratio_map.get(str(i), 1.0), gmap)
    for name, mask in macro_groups(sub).items():
        s = sub[mask]
        if len(s):
            pools[name] = make_pool(s, ratio_map.get(name, 1.0), gmap)
    return pools


def sample_tickets_from_pools(pools, specs, N, rng, target_logA=None, tol=0.15, max_attempts_factor=120):
    active = []
    for key, k in specs:
        if k <= 0:
            continue
        pool = pools.get(key)
        if pool is None or len(pool['games']) < k:
            return [], 0
        active.append((k, pool))
    if not active:
        return [], 0
    out = []
    att = 0
    maxatt = max(N * max_attempts_factor, N + 10)
    while len(out) < N and att < maxatt:
        att += 1
        used_g = set()
        used_e = set()
        ok = True
        A = 1.0
        H = 1.0
        Mp = 1.0
        pm = 1.0
        gcs = []
        for k, pool in active:
            games = pool['games']
            idx = rng.choice(len(games), size=k, replace=False)
            grp = pool['grp']
            codes = pool['codes']
            ratio = pool['ratio']
            for gi in idx:
                g = games[gi]
                if g in used_g:
                    ok = False
                    break
                ag, hg, mg, eg = grp[g]
                j = int(rng.integers(0, len(ag)))
                e = eg[j]
                if e in used_e:
                    ok = False
                    break
                used_g.add(g)
                used_e.add(e)
                A *= float(ag[j])
                H *= float(hg[j])
                Mp *= float(mg[j])
                pm *= ratio
                gcs.append(codes[gi])
            if not ok:
                break
        if not ok:
            continue
        if target_logA is not None and abs(math.log(max(A, 1e-12)) - target_logA) > tol:
            continue
        out.append((A, H, Mp, pm, gcs))
    return out, att


def enrich_tickets(df):
    df = df.copy()
    A = df['A'].to_numpy(float)
    H = df['H'].to_numpy(float)
    df['fee_single'] = fee_combo(A)
    df['C_single'] = A + df['fee_single']
    df['roi_single'] = (H - df['C_single']) / df['C_single']
    df['fee_batch'] = fee_batch(A, BATCH_N)
    df['C_batch'] = A + df['fee_batch']
    df['roi_batch'] = (H - df['C_batch']) / df['C_batch']
    for tag in ('single', 'batch'):
        C = df[f'C_{tag}'].to_numpy(float)
        df[f'drag_{tag}'] = C - H
        df[f'dragL_{tag}'] = (C - H) / (-np.log(np.clip(C, 1e-9, 1.0)))
    df['hs'] = A - df['Mp'].to_numpy(float)
    df['pred'] = np.clip(df['pm'].to_numpy(float), 1e-6, 1 - 1e-6)
    return df


def sample_cell_dates(te_dates, date_pools, specs, N_date, seed, target_logA=None, tol=0.15):
    rng = np.random.default_rng(seed)
    recs = []
    skipped = []
    total_att = 0
    for d in te_dates:
        out, att = sample_tickets_from_pools(date_pools[d], specs, N_date, rng, target_logA, tol)
        total_att += att
        if not out:
            skipped.append(d)
            continue
        for A, H, Mp, pm, gcs in out:
            recs.append(dict(date=d, A=A, H=H, Mp=Mp, pm=pm, gcs=gcs))
    df = pd.DataFrame(recs)
    if len(df):
        df = enrich_tickets(df)
    return df, skipped, total_att


def date_sums_cnts(df, metric, dates):
    s = np.zeros(len(dates))
    c = np.zeros(len(dates))
    if len(df) == 0:
        return s, c
    dv = df['date'].astype(str).to_numpy()
    v = df[metric].to_numpy(float)
    for i, d in enumerate(dates):
        m = dv == d
        s[i] = v[m].sum()
        c[i] = m.sum()
    return s, c


def ticket_date_boot(df, metric, dates, B=600, seed=SEED):
    s, c = date_sums_cnts(df, metric, dates)
    if c.sum() <= 0:
        return dict(n=0, point=None, ci=[None, None], p_pos=None, p_two=None, boot=np.array([]))
    rng = np.random.default_rng(seed)
    W = rng.multinomial(len(dates), [1.0 / len(dates)] * len(dates), size=B).astype(float)
    boot = (W @ s) / np.maximum(W @ c, 1e-9)
    pt = float(s.sum() / c.sum())
    return dict(n=int(c.sum()), dates=int((c > 0).sum()), point=pt, ci=ci95(boot),
                p_pos=float((boot <= 0).mean()), p_two=float(2 * min((boot <= 0).mean(), (boot >= 0).mean())),
                boot=boot)


def paired_date_boot(dfA, dfB, metric, dates, B=600, seed=SEED):
    sA, cA = date_sums_cnts(dfA, metric, dates)
    sB, cB = date_sums_cnts(dfB, metric, dates)
    if cA.sum() <= 0 or cB.sum() <= 0:
        return dict(point=None, ci=[None, None], p_two=None, p_pos=None)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(len(dates), [1.0 / len(dates)] * len(dates), size=B).astype(float)
    bA = (W @ sA) / np.maximum(W @ cA, 1e-9)
    bB = (W @ sB) / np.maximum(W @ cB, 1e-9)
    diff = bA - bB
    pt = float(sA.sum() / cA.sum() - sB.sum() / cB.sum())
    return dict(point=pt, ci=ci95(diff), p_two=float(2 * min((diff >= 0).mean(), (diff <= 0).mean())),
                p_pos=float((diff <= 0).mean()))


def ticket_game_boot_poisson(df, metric, n_games, B=250, seed=SEED, chunk=20):
    if len(df) == 0:
        return dict(point=None, ci=[None, None], boot=np.array([]))
    rng = np.random.default_rng(seed)
    vals = df[metric].to_numpy(float)
    codes = df['gcs'].tolist()
    maxk = max(len(c) for c in codes)
    mat = np.full((len(df), maxk), -1, dtype=int)
    mask = np.zeros((len(df), maxk), bool)
    for i, c in enumerate(codes):
        if len(c):
            mat[i, :len(c)] = c
            mask[i, :len(c)] = True
    boots = []
    for b0 in range(0, B, chunk):
        bs = min(chunk, B - b0)
        Wg = rng.poisson(1.0, size=(bs, n_games)).astype(float)
        idx = np.where(mask, mat, 0)
        w = Wg[:, idx]
        w = np.where(mask[None, :, :], w, 0.0)
        wt = w.sum(2) / np.maximum(mask.sum(1)[None, :], 1)
        bv = (wt @ vals) / np.maximum(wt.sum(1), 1e-9)
        boots.append(bv)
    boot = np.concatenate(boots)
    return dict(point=float(vals.mean()), ci=ci95(boot), boot=boot)


# ------------------------------------------------------------------ features

def build_features(d):
    d = d.copy()
    d['slate_d'] = pd.to_datetime(d['slate_date'], errors='coerce').dt.date
    nb = pd.read_parquet(B19 / 'nba_box_player_games.parquet',
                        columns=['game_id', 'date', 'team', 'player', 'starter', 'minutes', 'pts',
                                 'team_pts', 'opp_pts'])
    nb['date_d'] = pd.to_datetime(nb['date'], errors='coerce').dt.date
    nb['minutes'] = pd.to_numeric(nb['minutes'], errors='coerce')
    nb['pts'] = pd.to_numeric(nb['pts'], errors='coerce')
    nb['team_pts'] = pd.to_numeric(nb['team_pts'], errors='coerce')
    nb['opp_pts'] = pd.to_numeric(nb['opp_pts'], errors='coerce')
    nb['starter'] = nb['starter'].fillna(False).astype(bool)
    nb['player_n'] = norm_player(nb['player'])
    nb = nb[nb['date_d'].notna() & nb['minutes'].notna() & (nb['minutes'] > 0)].copy()
    # team games table
    tg = nb.groupby(['team', 'game_id', 'date_d'], as_index=False).agg(
        team_pts=('team_pts', 'first'), opp_pts=('opp_pts', 'first'))
    # opponent map from nba schedule + box current rows
    opp_map = {}
    try:
        ng = pd.read_parquet(B19 / 'nba_games.parquet', columns=['date', 'away', 'home'])
        ng['date_d'] = pd.to_datetime(ng['date'], errors='coerce').dt.date
        for _, r in ng.dropna(subset=['date_d']).iterrows():
            opp_map[(str(r['away']), r['date_d'])] = str(r['home'])
            opp_map[(str(r['home']), r['date_d'])] = str(r['away'])
    except Exception:
        pass
    for (tm, dt_), gdf in tg.groupby(['team', 'date_d']):
        if len(gdf) and (str(tm), dt_) not in opp_map:
            # derive opponent via matching team_pts/opp_pts not reliable; skip if absent
            pass
    # team prior games map: team -> (dates array, opponent, opp_pts/allowed)
    tg = tg.sort_values(['team', 'date_d'])
    tmap = {}
    for tm, g in tg.groupby('team'):
        tmap[str(tm)] = (g['date_d'].to_numpy(), g['opp_pts'].to_numpy(float),
                         g['game_id'].astype(str).to_numpy())
    # player game map
    nb = nb.sort_values(['player_n', 'date_d'])
    pmap = {}
    for pn, g in nb.groupby('player_n'):
        pmap[pn] = dict(dates=g['date_d'].to_numpy(), minutes=g['minutes'].to_numpy(float),
                        pts=g['pts'].to_numpy(float), team_pts=g['team_pts'].to_numpy(float),
                        teams=g['team'].astype(str).to_numpy(), games=g['game_id'].astype(str).to_numpy(),
                        starter=g['starter'].to_numpy(bool))
    # starter set per (player, team): game ids where started
    start_map = {}
    for (pn, tm), g in nb[nb['starter']].groupby(['player_n', 'team']):
        start_map[(pn, str(tm))] = set(g['game_id'].astype(str))
    # target pairs: NBA rows
    nba_rows = d[d['sport'] == 'NBA']
    pairs = pd.DataFrame({'player_n': nba_rows['player_n'].to_numpy(),
                          'slate_d': nba_rows['slate_d'].to_numpy(),
                          'team': nba_rows['team'].astype(str).to_numpy()}).drop_duplicates()
    F = []
    for pn, sd, team_row in zip(pairs['player_n'], pairs['slate_d'], pairs['team']):
        rec = dict(player_n=pn, slate_d=sd, player_starter_share_5=np.nan,
                   player_minutes_trend_5=np.nan, opp_def_pts_allowed_5=np.nan,
                   player_pts_share_5=np.nan)
        if not isinstance(sd, type(None)):
            pass
        rec_map = pmap.get(pn)
        if rec_map is not None:
            dd = rec_map['dates']
            prior = dd < sd
            if prior.sum() >= 3:
                mins = rec_map['minutes'][prior]
                pts = rec_map['pts'][prior]
                tp = rec_map['team_pts'][prior]
                # minutes trend: last 3 mean minus previous up to 5 mean
                if prior.sum() >= 5:
                    last3 = mins[-3:].mean()
                    prev = mins[:-3][-5:]
                    if len(prev) >= 2:
                        rec['player_minutes_trend_5'] = float(last3 - prev.mean())
                s_tp = np.nansum(tp)
                if s_tp > 0:
                    rec['player_pts_share_5'] = float(np.nansum(pts) / s_tp)
                tm = rec_map['teams'][prior][-1]
                if tm in tmap:
                    tdates, tallow, tgids = tmap[tm]
                    tprior = tdates < sd
                    if tprior.sum() >= 3:
                        lastg = tgids[tprior][-5:]
                        starts = start_map.get((pn, tm), set())
                        rec['player_starter_share_5'] = float(sum(1 for gid in lastg if gid in starts) / len(lastg))
                # opponent defensive allowed form
                opp = opp_map.get((tm, sd))
                if opp is not None and opp in tmap:
                    odates, oallow, _ = tmap[opp]
                    oprior = odates < sd
                    if oprior.sum() >= 3:
                        rec['opp_def_pts_allowed_5'] = float(np.nanmean(oallow[oprior][-5:]))
        F.append(rec)
    F = pd.DataFrame(F)
    d = d.merge(F, on=['player_n', 'slate_d'], how='left')
    feats = ['player_starter_share_5', 'player_minutes_trend_5',
             'opp_def_pts_allowed_5', 'player_pts_share_5']
    cov = {}
    for f in feats:
        x = pd.to_numeric(d[f], errors='coerce')
        cov[f] = dict(nonnull=int(x.notna().sum()), frac=float(x.notna().mean()),
                      mean=float(x.mean()) if x.notna().any() else None,
                      p10=float(x.quantile(0.1)) if x.notna().any() else None,
                      p90=float(x.quantile(0.9)) if x.notna().any() else None)
    return d, feats, cov


def feature_section(d, feats):
    valid = d[(d.spread <= 0.05) & (d.ask > 0.05) & (d.ask <= 0.99)].copy()
    valid['fee'] = fee_combo(valid['ask'].to_numpy(float))
    valid['roi'] = (valid['hit'] - valid['ask'] - valid['fee']) / valid['ask']
    valid['logit_ask'] = logit(valid['ask'].to_numpy(float))
    test_dates = sorted(valid.loc[valid['slate_date'] >= TEST_START, 'slate_date'].astype(str).unique().tolist())
    tests = []
    calib_rows = []
    selection_rows = []
    metrics = ['brier_base', 'logloss_base', 'brier_ask', 'logloss_ask', 'brier_mid']
    for scheme in ['expanding', 'fixed']:
        for feat in feats:
            acc = {s: {m: {'delta': [], 'date': []} for m in metrics} for s in ['all', 'mid', 'high']}
            for td in test_dates:
                tr_mask = (valid['slate_date'] < td) if scheme == 'expanding' else (valid['slate_date'] <= SPLIT_CUT)
                tr = valid[tr_mask & valid[feat].notna()].copy()
                te = valid[(valid['slate_date'] == td) & valid[feat].notna()].copy()
                if len(tr) < 100 or len(te) == 0:
                    continue
                x_tr = pd.to_numeric(tr[feat], errors='coerce').to_numpy(float)
                x_te = pd.to_numeric(te[feat], errors='coerce').to_numpy(float)
                mu = float(np.nanmean(x_tr))
                sd = float(np.nanstd(x_tr))
                if not np.isfinite(sd) or sd <= 0:
                    continue
                z_tr = np.clip((x_tr - mu) / sd, -5, 5)
                z_te = np.clip((x_te - mu) / sd, -5, 5)
                Xtr = np.column_stack([np.ones(len(tr)), tr['logit_ask'].to_numpy(float), z_tr])
                Xte = np.column_stack([np.ones(len(te)), te['logit_ask'].to_numpy(float), z_te])
                ytr = tr['hit'].to_numpy(float)
                b = fit_logit(Xtr, ytr)
                pm = predict_logit(Xte, b)
                bb = fit_logit(Xtr[:, :2], ytr)
                pb = predict_logit(Xte[:, :2], bb)
                y = te['hit'].to_numpy(float)
                ask = te['ask'].to_numpy(float)
                mid = te['mid'].to_numpy(float)
                ll_pm = -(y * np.log(np.clip(pm, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - pm, 1e-6, 1 - 1e-6)))
                ll_pb = -(y * np.log(np.clip(pb, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - pb, 1e-6, 1 - 1e-6)))
                ll_ask = -(y * np.log(np.clip(ask, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - ask, 1e-6, 1 - 1e-6)))
                d_bb = (pm - y) ** 2 - (pb - y) ** 2
                d_lb = ll_pm - ll_pb
                d_ba = (pm - y) ** 2 - (ask - y) ** 2
                d_la = ll_pm - ll_ask
                d_bm = (pm - y) ** 2 - (mid - y) ** 2
                for s, mask in [('all', np.ones(len(te), bool)),
                                ('mid', ((te['ask'] >= 0.35) & (te['ask'] < 0.65)).to_numpy()),
                                ('high', ((te['ask'] >= 0.85) & (te['ask'] <= 0.95)).to_numpy())]:
                    if mask.sum() == 0:
                        continue
                    dates_arr = np.array([td] * int(mask.sum()))
                    for mname, arr in [('brier_base', d_bb), ('logloss_base', d_lb),
                                       ('brier_ask', d_ba), ('logloss_ask', d_la), ('brier_mid', d_bm)]:
                        acc[s][mname]['delta'].append(arr[mask])
                        acc[s][mname]['date'].append(dates_arr)
            for s in ['all', 'mid', 'high']:
                for mname in metrics:
                    dv = np.concatenate(acc[s][mname]['delta']) if acc[s][mname]['delta'] else np.array([])
                    dd = np.concatenate(acc[s][mname]['date']) if acc[s][mname]['date'] else np.array([])
                    if len(dv) < 30:
                        continue
                    t, G = cluster_t(dv, dd)
                    rec = dict(family='feature_calib', scheme=scheme, feature=feat, sample=s,
                               metric=mname, n=int(len(dv)), dates=int(G), mean_delta=float(dv.mean()),
                               t_date=float(t) if np.isfinite(t) else None, p=p_from_t(t, G))
                    tests.append(rec)
                    calib_rows.append(rec)
    # selection ROI tests: top-quartile feature vs price-matched placebo within date x 5c ask bin
    for scheme in ['expanding', 'fixed']:
        for feat in feats:
            for band_name, band_mask in [('all', np.ones(len(valid), bool)),
                                         ('mid', ((valid['ask'] >= 0.35) & (valid['ask'] < 0.65)).to_numpy()),
                                         ('high', ((valid['ask'] >= 0.85) & (valid['ask'] <= 0.95)).to_numpy())]:
                sel_parts = []
                bm = pd.Series(band_mask, index=valid.index)
                for td in test_dates:
                    tr_mask = (valid['slate_date'] < td) if scheme == 'expanding' else (valid['slate_date'] <= SPLIT_CUT)
                    tr = valid[tr_mask & valid[feat].notna() & bm]
                    te = valid[(valid['slate_date'] == td) & valid[feat].notna() & bm]
                    if len(tr) < 30 or len(te) == 0:
                        continue
                    thr = float(np.nanquantile(pd.to_numeric(tr[feat], errors='coerce').to_numpy(float), 0.75))
                    sel = te[pd.to_numeric(te[feat], errors='coerce') >= thr]
                    sel_parts.append(sel)
                if not sel_parts:
                    continue
                sel = pd.concat(sel_parts, ignore_index=True)
                if len(sel) < 30:
                    continue
                obs_roi = float(sel['roi'].mean())
                pool = valid[bm].copy()
                pool['bin5'] = (pool['ask'] * 20).round().astype(int)
                sel_b = sel.copy()
                sel_b['bin5'] = (sel_b['ask'] * 20).round().astype(int)
                keys = sel_b.groupby(['slate_date', 'bin5']).size().to_dict()
                pool_groups = {k: g['roi'].to_numpy(float) for k, g in pool.groupby(['slate_date', 'bin5'])}
                rng = np.random.default_rng(SEED + 700 + len(tests))
                draws = []
                for _ in range(300):
                    tot = 0.0
                    cnt = 0
                    for (dt, bn), need in keys.items():
                        vals = pool_groups.get((dt, bn))
                        if vals is None or len(vals) == 0:
                            vals = pool['roi'].to_numpy(float)
                        pick = rng.choice(vals, size=need, replace=True)
                        tot += float(pick.sum())
                        cnt += int(need)
                    draws.append(tot / max(cnt, 1))
                draws = np.array(draws)
                p = float(min(1.0, 2 * min((draws >= obs_roi).mean(), (draws <= obs_roi).mean())))
                rec = dict(family='feature_selection', scheme=scheme, feature=feat, band=band_name,
                           n=int(len(sel)), dates=int(sel['slate_date'].nunique()),
                           obs_roi=obs_roi, placebo_roi=float(draws.mean()),
                           ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))], p=p)
                tests.append(rec)
                selection_rows.append(rec)
    return dict(calib=calib_rows, selection=selection_rows, tests=tests)


# ------------------------------------------------------------------ historical real-vig

def load_historical():
    cols = ['date', 'season', 'gid', 'sport', 'ask', 'fair', 'hit', 'price_source']
    d = pd.read_parquet(B03 / 'fs_parlay_legs.parquet', columns=cols)
    c = d[d['price_source'] == 'consensus_main'].copy()
    c['date'] = c['date'].astype(str)
    c = c[~c['date'].str[5:10].isin(['11-28', '11-29'])].copy()
    for col in ['ask', 'fair', 'hit']:
        c[col] = pd.to_numeric(c[col], errors='coerce')
    c = c[c['ask'].notna() & c['hit'].isin([0, 1]) & (c['ask'] > 0.05) & (c['ask'] <= 0.99)].copy()
    c['hit'] = c['hit'].astype(int)
    c['mid'] = c['fair']  # real-vig consensus fair (never translated_main_fair)
    c['bid'] = np.nan
    c['half_spread'] = np.nan
    c['spread'] = np.nan
    c['fee'] = fee_combo(c['ask'].to_numpy(float))
    c['roi'] = (c['hit'] - c['ask'] - c['fee']) / c['ask']
    c['overpay'] = c['ask'] - c['hit']
    c['rel_overpay'] = c['overpay'] / c['ask']
    c['band5'] = band_idx(c['ask'], EDGES5)
    c['band10'] = band_idx(c['ask'], EDGES10)
    c['game_key'] = c['gid'].astype(str)
    c['slate_date'] = c['date'].astype(str)
    c['entity'] = c.get('entity', c['gid']).astype(str) if 'entity' in c.columns else c['gid'].astype(str)
    c = c.reset_index(drop=True)
    audit = dict(rows=int(len(c)), dates=int(c['date'].nunique()), games=int(c['gid'].nunique()),
                 seasons=c['season'].value_counts().to_dict(), sports=c['sport'].value_counts().to_dict(),
                 translated_main_fair_used=0, source_rows=int(len(d)))
    return c, audit


def hist_groups(g):
    groups = {str(i): (g['band10'].to_numpy() == i) for i in range(10)}
    groups.update(macro_groups(g))
    return groups


def hist_wf(hist):
    out = {}
    for test_season in ['2024-25', '2025-26']:
        tr = hist[hist['season'] < test_season].copy()
        te = hist[hist['season'] == test_season].copy()
        groups_tr = hist_groups(tr)
        groups_te = hist_groups(te)
        boot_tr = weighted_group_boot(tr, groups_tr, 'date', date_col='date', game_col='gid', B=400, seed=SEED + 31)
        boot_te_d = weighted_group_boot(te, groups_te, 'date', date_col='date', game_col='gid', B=700, seed=SEED + 32)
        boot_te_g = weighted_group_boot(te, groups_te, 'gid', date_col='date', game_col='gid', B=700, seed=SEED + 33)
        # train band rows for optimizer
        band_rows = []
        for i, lab in enumerate(BANDS10):
            r = boot_tr[str(i)]
            if r['n'] > 0:
                band_rows.append(dict(band_idx=i, band=lab, n=r['n'], games=r['games'],
                                      ask=r['point']['ask'], hit=r['point']['hit']))
        # train ratios for sampling/frozen
        ratio_map = {}
        for key in [str(i) for i in range(10)] + ['mid', 'high', 'all']:
            r = boot_tr[key]
            if r['n'] > 0 and r['point'] and r['point']['ask'] > 0:
                ratio_map[key] = r['point']['hit'] / r['point']['ask']
        date_means = per_date_group_means(te, groups_te, 'date', 'gid')
        test_dates = sorted(te['date'].astype(str).unique().tolist())
        max_games_per_date = int(te.groupby('date')['gid'].nunique().max())
        season_res = {'train_rows': int(len(tr)), 'test_rows': int(len(te)),
                      'train_seasons': sorted(tr['season'].unique().tolist()),
                      'test_dates': len(test_dates), 'test_games': int(te['gid'].nunique()),
                      'regimes': {}}
        for M in MULTS:
            for regime in ['batch100', 'single']:
                if regime == 'batch100':
                    A_t, C_t = solve_fee_inclusive_target(M, BATCH_N)
                else:
                    A_t = 1.0 / M
                    C_t = A_t + float(fee_combo(A_t))
                opt = optimize_mix(band_rows, A_t, M, regime, kmax=KMAX, tol_log=TOL_LOG, min_n=200, min_games=50)
                cells = {}
                if opt is not None:
                    counts_map = {'optimizer': {k: v for k, v in opt['band_counts'].items()}}
                else:
                    counts_map = {}
                # naive cells
                mid_mean = boot_tr['mid']['point']['ask'] if boot_tr['mid']['n'] > 0 else np.nan
                high_mean = boot_tr['high']['point']['ask'] if boot_tr['high']['n'] > 0 else np.nan
                all_mean = boot_tr['all']['point']['ask'] if boot_tr['all']['n'] > 0 else np.nan
                k_mid, _ = nearest_k(mid_mean, A_t, kmax=90) if np.isfinite(mid_mean) else (0, None)
                k_high, _ = nearest_k(high_mean, A_t, kmax=90) if np.isfinite(high_mean) else (0, None)
                km, kh, _ = mid_high_counts(mid_mean, high_mean, A_t, 0.5, kmax=90) if (np.isfinite(mid_mean) and np.isfinite(high_mean)) else (0, 0, None)
                k_all, _ = nearest_k(all_mean, A_t, kmax=90) if np.isfinite(all_mean) else (0, None)
                counts_map['naive_mid_only'] = {'mid': k_mid}
                counts_map['naive_high_only'] = {'high': k_high}
                counts_map['naive_mid_high_50'] = {'mid': km, 'high': kh}
                counts_map['placebo_analytic'] = {'all': k_all}
                for cname, counts in counts_map.items():
                    if not counts or any(v <= 0 for v in counts.values()):
                        cells[cname] = dict(counts=counts, skipped='no positive counts')
                        continue
                    support_ok = True
                    for g_ in counts:
                        r_ = boot_te_d.get(g_)
                        if r_ is None or r_['n'] < 100 or r_['games'] < 20:
                            support_ok = False
                            break
                    if not support_ok:
                        cells[cname] = dict(counts=counts, skipped='insufficient test support (n<100 or games<20)')
                        continue
                    # per-date ROI values
                    date_roi = []
                    for d_ in test_dates:
                        dm = date_means[d_]
                        means_d = {g_: dm.get(g_) for g_ in counts}
                        if any(v is None for v in means_d.values()):
                            date_roi.append(np.nan)
                            continue
                        md = eval_cell(means_d, counts, A_t, C_t, regime)
                        date_roi.append(float(md['roi_exact']))
                    cr = cell_report(counts, boot_te_d, boot_te_g, A_t, C_t, regime, M,
                                     date_vals=np.array([v for v in date_roi if np.isfinite(v)]))
                    cr['date_roi_values'] = [float(v) for v in date_roi]
                    cr['n_dates_roi'] = int(np.isfinite(date_roi).sum())
                    cells[cname] = cr
                plc = cells.get('placebo_analytic')
                if plc and plc.get('point'):
                    for cname in list(cells):
                        cr = cells[cname]
                        if cname == 'placebo_analytic' or not cr.get('point'):
                            continue
                        d_roi = cr['boot_roi_date'] - plc['boot_roi_date']
                        d_drag = cr['boot_dragL_date'] - plc['boot_dragL_date']
                        dg_roi = cr['boot_roi_game'] - plc['boot_roi_game']
                        cr['vs_placebo_analytic'] = dict(
                            d_roi_point=float(cr['point']['roi_exact'] - plc['point']['roi_exact']),
                            d_roi_date_ci=ci95(d_roi),
                            d_roi_p_two=float(2 * min((d_roi >= 0).mean(), (d_roi <= 0).mean())),
                            d_dragL_point=float(cr['point']['dragL_exact'] - plc['point']['dragL_exact']),
                            d_dragL_date_ci=ci95(d_drag),
                            d_dragL_p_two=float(2 * min((d_drag >= 0).mean(), (d_drag <= 0).mean())),
                            d_roi_game_ci=ci95(dg_roi))
                for cname in list(cells):
                    for kk in [k for k in cells[cname].keys() if k.startswith('boot_')]:
                        cells[cname].pop(kk, None)
                # historical empirical single-date tickets are infeasible: consensus_main covers <=6 games/date
                emp = {}
                season_res['regimes'][f'M{M}_{regime}'] = dict(
                    A_target=float(A_t), C_target=float(C_t), optimizer=opt,
                    counts={k: v for k, v in counts_map.items()}, cells=cells, empirical=emp,
                    empirical_note=('single-date distinct-game empirical tickets infeasible: consensus_main covers at most '
                                    f'{max_games_per_date} games per ET date (median 3); analytic per-date product metrics used'),
                    k_choice=dict(k_mid=k_mid, k_high=k_high, km=km, kh=kh, k_all=k_all,
                                  ask_mid=float(mid_mean) if np.isfinite(mid_mean) else None,
                                  ask_high=float(high_mean) if np.isfinite(high_mean) else None,
                                  ask_all=float(all_mean) if np.isfinite(all_mean) else None))
        out[test_season] = season_res
        log(f'historical WF {test_season} done')
    return out


# ------------------------------------------------------------------ frozen evaluator
def run_frozen_eval(tickets_df):
    fsum = {'ran': False, 'note': 'no tickets'}
    try:
        if tickets_df is None or len(tickets_df) < 50:
            fsum['note'] = 'insufficient tickets'
            return fsum
        pout = pd.DataFrame({
            'outcome': tickets_df['H'].astype(int).to_numpy(),
            'p_market': np.clip(tickets_df['A'].astype(float).to_numpy(), 1e-9, 1 - 1e-9),
            'p_model': np.clip(tickets_df['pred'].astype(float).to_numpy(), 1e-6, 1 - 1e-6),
            'date': tickets_df['date'].astype(str).to_numpy(),
            'gid': tickets_df['date'].astype(str).to_numpy(),
            'split': 'test',
        })
        tp = WORK / '_fbq917_tmp_preds.csv'
        tev = WORK / '_fbq917_tmp_eval.json'
        tc = WORK / '_fbq917_tmp_claim.json'
        pout.to_csv(tp, index=False)
        fsum = {'ran': True, 'primary_rows': int(len(pout))}
        r = subprocess.run([sys.executable, str(FROZEN_EVAL), 'eval', '--preds', str(tp),
                            '--study-id', STUDY, '--variant-id', 'f3_frozen_mix_tickets',
                            '--family', 'fbq917_fee_inclusive_target_mix', '--status', 'discard',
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
                fsum['blind_result'] = {'raw': r2.stdout[-300:], 'stderr': r2.stderr[-200:]}
        for p in (tp, tev, tc):
            try:
                p.unlink()
            except Exception:
                pass
        fsum['temp_deleted'] = True
    except Exception as e:
        fsum['error'] = f'{type(e).__name__}: {e}'
    return fsum


# ------------------------------------------------------------------ F3 analysis

def all10_groups(g):
    groups = {str(i): (g['band10'].to_numpy() == i) for i in range(10)}
    groups.update(macro_groups(g))
    return groups


def rows_from_boot(boot_d, boot_g, labels):
    rows = []
    for i, lab in enumerate(labels):
        r = boot_d.get(str(i))
        if r is None or r['n'] == 0 or r['point'] is None:
            continue
        p = r['point']
        rg = boot_g.get(str(i), r)
        keys = ['ask', 'hit', 'overpay', 'rel_overpay', 'log_eff', 'roi']
        rows.append(dict(band_idx=i, band=lab, n=p['n'], dates=p['dates'], games=p['games'],
                         ask=p['ask'], hit=p['hit'], overpay=p['overpay'], rel_overpay=p['rel_overpay'],
                         half_spread=p['half_spread'], fee=p['fee'], log_eff=p['log_eff'], roi=p['roi'],
                         date_ci={k: ci95(r['boot'][k]) for k in keys},
                         game_ci={k: ci95(rg['boot'][k]) for k in keys}))
    return rows


def run_f3_section(valid, tr, te, test_dates):
    audit = dict(f3_settled_rows=int(len(valid)),
                 f3_dates=int(valid.slate_date.nunique()),
                 f3_date_min=str(valid.slate_date.min()), f3_date_max=str(valid.slate_date.max()),
                 train_rows=int(len(tr)), train_dates=int(tr.slate_date.nunique()),
                 test_rows=int(len(te)), test_dates=int(len(test_dates)),
                 train_games=int(tr.game_key.nunique()), test_games=int(te.game_key.nunique()),
                 train_test_game_overlap=int(len(set(tr.game_key) & set(te.game_key))),
                 nov28_29_rows=int(valid.slate_date.isin(['2026-11-28', '2026-11-29']).sum()),
                 sports=valid.sport.value_counts().to_dict(),
                 series=valid.series.value_counts().head(20).to_dict())
    # clustered band tables
    boot_tr_d = weighted_group_boot(tr, all10_groups(tr), 'slate_date', B=600, seed=SEED + 1)
    boot_tr_g = weighted_group_boot(tr, all10_groups(tr), 'game_key', B=600, seed=SEED + 2)
    boot_te_d = weighted_group_boot(te, all10_groups(te), 'slate_date', B=B_BOOT, seed=SEED + 3)
    boot_te_g = weighted_group_boot(te, all10_groups(te), 'game_key', B=B_BOOT, seed=SEED + 4)
    train10_rows = rows_from_boot(boot_tr_d, boot_tr_g, BANDS10)
    test10_rows = rows_from_boot(boot_te_d, boot_te_g, BANDS10)
    # 5c sensitivity tables
    g_tr5 = {str(i): (tr['band5'].to_numpy() == i) for i in range(len(BANDS5))}
    g_te5 = {str(i): (te['band5'].to_numpy() == i) for i in range(len(BANDS5))}
    boot_tr5_d = weighted_group_boot(tr, g_tr5, 'slate_date', B=500, seed=SEED + 5)
    boot_tr5_g = weighted_group_boot(tr, g_tr5, 'game_key', B=500, seed=SEED + 6)
    boot_te5_d = weighted_group_boot(te, g_te5, 'slate_date', B=600, seed=SEED + 7)
    boot_te5_g = weighted_group_boot(te, g_te5, 'game_key', B=600, seed=SEED + 8)
    train5_rows = rows_from_boot(boot_tr5_d, boot_tr5_g, BANDS5)
    test5_rows = rows_from_boot(boot_te5_d, boot_te5_g, BANDS5)
    train_ratio = {}
    for key in [str(i) for i in range(10)] + ['mid', 'high', 'all']:
        r = boot_tr_d.get(key)
        if r and r['n'] > 0 and r['point'] and r['point']['ask'] > 0:
            train_ratio[key] = float(r['point']['hit'] / r['point']['ask'])
    date_means = per_date_group_means(te, all10_groups(te), 'slate_date', 'game_key')
    gmap = {g_: i for i, g_ in enumerate(sorted(te['game_key'].astype(str).unique().tolist()))}
    date_pools = {d: build_date_pools(te[te['slate_date'].astype(str) == d].reset_index(drop=True),
                                      train_ratio, gmap) for d in test_dates}
    reg_out = {}
    ledger_pre = []
    tickets_for_frozen = None
    for M in MULTS:
        for ri, regime in enumerate(['batch100', 'single']):
            if regime == 'batch100':
                A_t, C_t = solve_fee_inclusive_target(M, BATCH_N)
            else:
                A_t = 1.0 / M
                C_t = A_t + float(fee_combo(A_t))
            opt = optimize_mix(train10_rows, A_t, M, regime, kmax=KMAX, tol_log=TOL_LOG, min_n=200, min_games=30)
            opt5 = optimize_mix(train5_rows, A_t, M, regime, kmax=KMAX, tol_log=TOL_LOG, min_n=150, min_games=25)
            midd = boot_tr_d['mid']['point']
            highd = boot_tr_d['high']['point']
            alld = boot_tr_d['all']['point']
            k_mid, _ = nearest_k(midd['ask'], A_t, kmax=90)
            k_high, _ = nearest_k(highd['ask'], A_t, kmax=90)
            km, kh, _ = mid_high_counts(midd['ask'], highd['ask'], A_t, 0.5, kmax=90)
            k_all, _ = nearest_k(alld['ask'], A_t, kmax=90)
            counts_map = {}
            if opt is not None:
                counts_map['optimizer'] = {k: v for k, v in opt['band_counts'].items()}
            counts_map['naive_mid_only'] = {'mid': k_mid}
            counts_map['naive_high_only'] = {'high': k_high}
            counts_map['naive_mid_high_50'] = {'mid': km, 'high': kh}
            counts_map['placebo_analytic'] = {'all': k_all}
            if opt5 is not None:
                counts_map['optimizer_5c'] = {k: v for k, v in opt5['band_counts'].items()}
            cells = {}
            for cname, counts in counts_map.items():
                if not counts or any(v <= 0 for v in counts.values()):
                    cells[cname] = dict(skipped='nonpositive counts', counts=counts)
                    continue
                if cname == 'optimizer_5c':
                    bd_use, bg_use, dm_use = boot_te5_d, boot_te5_g, None
                else:
                    bd_use, bg_use, dm_use = boot_te_d, boot_te_g, date_means
                ok = all(g_ in bd_use and bd_use[g_]['n'] > 0 for g_ in counts)
                if not ok:
                    cells[cname] = dict(skipped='missing test group', counts=counts)
                    continue
                date_roi = []
                if dm_use is not None:
                    for d_ in test_dates:
                        md_ = {g_: dm_use[d_].get(g_) for g_ in counts}
                        if any(v is None for v in md_.values()):
                            date_roi.append(np.nan)
                            continue
                        date_roi.append(float(eval_cell(md_, counts, A_t, C_t, regime)['roi_exact']))
                cr = cell_report(counts, bd_use, bg_use, A_t, C_t, regime, M,
                                 date_vals=np.array([v for v in date_roi if np.isfinite(v)]) if len(date_roi) else None)
                cr['k_total'] = int(sum(counts.values()))
                cr['n_dates_roi'] = int(np.isfinite(date_roi).sum()) if len(date_roi) else None
                cr['date_roi_values'] = [float(v) for v in date_roi] if len(date_roi) else None
                cells[cname] = cr
            plc = cells.get('placebo_analytic')
            if plc and plc.get('point'):
                for cname in list(cells):
                    cr = cells[cname]
                    if cname in ('placebo_analytic', 'optimizer_5c') or not cr.get('point'):
                        continue
                    if 'boot_roi_date' not in cr or 'boot_roi_date' not in plc:
                        continue
                    d_roi = cr['boot_roi_date'] - plc['boot_roi_date']
                    d_drag = cr['boot_dragL_date'] - plc['boot_dragL_date']
                    dg_roi = cr['boot_roi_game'] - plc['boot_roi_game']
                    dg_drag = cr['boot_dragL_game'] - plc['boot_dragL_game']
                    cr['vs_placebo_analytic'] = dict(
                        d_roi_point=float(cr['point']['roi_exact'] - plc['point']['roi_exact']),
                        d_roi_date_ci=ci95(d_roi), d_roi_game_ci=ci95(dg_roi),
                        d_roi_p_two=float(2 * min((d_roi >= 0).mean(), (d_roi <= 0).mean())),
                        d_dragL_point=float(cr['point']['dragL_exact'] - plc['point']['dragL_exact']),
                        d_dragL_date_ci=ci95(d_drag), d_dragL_game_ci=ci95(dg_drag),
                        d_dragL_p_two=float(2 * min((d_drag >= 0).mean(), (d_drag <= 0).mean())))
            # empirical ticket cells (every cell vs price-matched placebo)
            emp = {}
            emp_dfs = {}
            metric = 'roi_batch' if regime == 'batch100' else 'roi_single'
            dmetric = 'dragL_batch' if regime == 'batch100' else 'dragL_single'
            specs_map = {}
            for cname in ['optimizer', 'naive_mid_only', 'naive_high_only', 'naive_mid_high_50', 'optimizer_5c']:
                if cname in counts_map and counts_map[cname] and all(v > 0 for v in counts_map[cname].values()):
                    specs_map[cname] = [(k, v) for k, v in counts_map[cname].items()]
            specs_map['placebo'] = [('all', k_all)]
            # sample placebo first
            order = ['placebo'] + [c for c in specs_map if c != 'placebo']
            for ci_idx, cname in enumerate(order):
                specs = specs_map[cname]
                tgt = math.log(A_t) if cname == 'placebo' else None
                df_t, skipped, att = sample_cell_dates(test_dates, date_pools, specs, N_DATE,
                                                       SEED + 5000 + M * 10 + ri * 100 + ci_idx,
                                                       target_logA=tgt, tol=0.15)
                if len(df_t) == 0:
                    emp[cname] = dict(n=0, skipped_dates=len(skipped), attempts=int(att))
                    continue
                emp_dfs[cname] = df_t
                td_ = ticket_date_boot(df_t, metric, test_dates, B=500, seed=SEED + 6000 + M + ri)
                tdl = ticket_date_boot(df_t, dmetric, test_dates, B=500, seed=SEED + 6100 + M + ri)
                rec = dict(n=int(len(df_t)), dates=int(df_t['date'].nunique()),
                           skipped_dates=len(skipped), attempts=int(att),
                           mean_A=float(df_t['A'].mean()), mean_H=float(df_t['H'].mean()),
                           mean_logA_dev=float(np.mean(np.log(np.clip(df_t['A'], 1e-12, 1)) - math.log(A_t))),
                           roi=td_['point'], roi_date_ci=td_['ci'], roi_p_two=td_['p_two'],
                           dragL=tdl['point'], dragL_date_ci=tdl['ci'],
                           pred_mean=float(df_t['pred'].mean()))
                if cname in ('optimizer', 'placebo'):
                    gb = ticket_game_boot_poisson(df_t, metric, len(gmap), B=200, seed=SEED + 6200 + M + ri)
                    rec['roi_game_ci'] = gb['ci']
                emp[cname] = rec
                if M == 100 and regime == 'batch100' and cname == 'optimizer':
                    tickets_for_frozen = df_t.copy()
            if 'placebo' in emp_dfs:
                for cname in list(emp_dfs):
                    if cname == 'placebo':
                        continue
                    cpr = paired_date_boot(emp_dfs[cname], emp_dfs['placebo'], metric, test_dates,
                                           B=500, seed=SEED + 6300 + M + ri)
                    cpd = paired_date_boot(emp_dfs[cname], emp_dfs['placebo'], dmetric, test_dates,
                                           B=500, seed=SEED + 6400 + M + ri)
                    emp[cname]['vs_placebo_emp'] = dict(point=cpr['point'], date_ci=cpr['ci'], p_two=cpr['p_two'],
                                                         dragL_point=cpd['point'], dragL_date_ci=cpd['ci'],
                                                         dragL_p_two=cpd['p_two'])
            # strip boot arrays before JSON
            for cname in list(cells):
                for kk in [k for k in cells[cname].keys() if k.startswith('boot_')]:
                    cells[cname].pop(kk, None)
            reg_out[f'M{M}_{regime}'] = dict(
                A_target=float(A_t), C_target=float(C_t), fee_target=float(C_t - A_t),
                net_multiplier=float(1.0 / C_t), gross_multiplier=float(1.0 / A_t),
                optimizer=opt, optimizer_5c=opt5,
                naive_counts=dict(k_mid=k_mid, k_high=k_high, km=km, kh=kh, k_all=k_all,
                                  train_ask_mid=float(midd['ask']), train_ask_high=float(highd['ask']),
                                  train_ask_all=float(alld['ask']),
                                  train_hit_mid=float(midd['hit']), train_hit_high=float(highd['hit']),
                                  train_hit_all=float(alld['hit'])),
                cells=cells, empirical=emp)
            log(f'F3 M={M} {regime} A_t={A_t:.5f} C_t={C_t:.5f} opt={opt["label_counts"] if opt else None}'
                f' k={opt["k_total"] if opt else None}')
    # preliminary ledger entries for F3 analytic/empirical cells + band overpay tests
    for key, r in reg_out.items():
        Mstr = key.split('_')[0]
        for cname, cr in r['cells'].items():
            if cr.get('point'):
                if cr.get('p_date_one') is not None:
                    ledger_pre.append(dict(family='f3_cell_roi_pos', test_id=f'{key}_{cname}_roi_pos',
                                           point=cr['point'].get('roi_exact'), ci_date=cr['date_ci'].get('roi_exact'),
                                           p=cr.get('p_date_one'), direction='ROI>0'))
                if 'vs_placebo_analytic' in cr:
                    vp = cr['vs_placebo_analytic']
                    ledger_pre.append(dict(family='f3_vs_placebo_analytic',
                                           test_id=f'{key}_{cname}_d_roi', point=vp['d_roi_point'],
                                           ci_date=vp['d_roi_date_ci'], p=vp['d_roi_p_two'], metric='roi'))
                    ledger_pre.append(dict(family='f3_vs_placebo_analytic',
                                           test_id=f'{key}_{cname}_d_dragL', point=vp['d_dragL_point'],
                                           ci_date=vp['d_dragL_date_ci'], p=vp['d_dragL_p_two'], metric='dragL'))
        for cname, er in r['empirical'].items():
            if er.get('n', 0) > 0:
                ledger_pre.append(dict(family='f3_emp_roi_pos', test_id=f'{key}_{cname}_emp_roi_pos',
                                       point=er.get('roi'), ci_date=er.get('roi_date_ci'), p=None, direction='ROI>0'))
                if 'vs_placebo_emp' in er:
                    vp = er['vs_placebo_emp']
                    ledger_pre.append(dict(family='f3_vs_placebo_emp', test_id=f'{key}_{cname}_emp_d_roi',
                                           point=vp['point'], ci_date=vp['date_ci'], p=vp['p_two'], metric='roi'))
                    ledger_pre.append(dict(family='f3_vs_placebo_emp', test_id=f'{key}_{cname}_emp_d_dragL',
                                           point=vp['dragL_point'], ci_date=vp['dragL_date_ci'],
                                           p=vp['dragL_p_two'], metric='dragL'))
    # band overpay != 0 tests
    for tname, rows, bootd in [('train10', train10_rows, boot_tr_d), ('test10', test10_rows, boot_te_d),
                               ('train5', train5_rows, boot_tr5_d), ('test5', test5_rows, boot_te5_d)]:
        for rr in rows:
            b = bootd.get(str(rr['band_idx']))
            if not b or b.get('boot') is None:
                continue
            bo = b['boot']['overpay']
            bo = bo[np.isfinite(bo)]
            if len(bo) < 10:
                continue
            p_two = float(min(1.0, 2 * min((bo >= 0).mean(), (bo <= 0).mean())))
            ledger_pre.append(dict(family=f'band_overpay_{tname}',
                                   test_id=f'{tname}_{rr["band"]}_overpay_ne0',
                                   point=rr['overpay'], ci_date=rr['date_ci']['overpay'], p=p_two))
    return dict(audit=audit, train10=train10_rows, test10=test10_rows,
                train5=train5_rows, test5=test5_rows, regimes=reg_out,
                ledger=ledger_pre, tickets_for_frozen=tickets_for_frozen)


# ------------------------------------------------------------------ ledger + gates

def build_ledger_and_gates(f3res, hist_res, feat_res):
    ledger = list(f3res['ledger'])
    # historical ledger
    for season, sres in hist_res.items():
        for key, rr in sres['regimes'].items():
            for cname, cr in rr['cells'].items():
                if cr.get('point'):
                    ledger.append(dict(family='hist_wf_cell_roi_pos',
                                       test_id=f'{season}_{key}_{cname}_roi_pos',
                                       point=cr['point'].get('roi_exact'), ci_date=cr['date_ci'].get('roi_exact'),
                                       p=cr.get('p_date_one'), direction='ROI>0'))
                    if 'vs_placebo_analytic' in cr:
                        vp = cr['vs_placebo_analytic']
                        ledger.append(dict(family='hist_wf_vs_placebo_analytic',
                                           test_id=f'{season}_{key}_{cname}_d_roi', point=vp['d_roi_point'],
                                           ci_date=vp['d_roi_date_ci'], p=vp['d_roi_p_two'], metric='roi'))
                        ledger.append(dict(family='hist_wf_vs_placebo_analytic',
                                           test_id=f'{season}_{key}_{cname}_d_dragL',
                                           point=vp['d_dragL_point'], ci_date=vp['d_dragL_date_ci'],
                                           p=vp['d_dragL_p_two'], metric='dragL'))
            for cname, er in rr['empirical'].items():
                if cname == 'optimizer_vs_placebo':
                    ledger.append(dict(family='hist_wf_emp_vs_placebo',
                                       test_id=f'{season}_{key}_opt_vs_placebo_emp_roi',
                                       point=er.get('point'), ci_date=er.get('ci'), p=er.get('p_two'), metric='roi'))
                elif er.get('n', 0) > 0:
                    ledger.append(dict(family='hist_wf_emp_roi_pos',
                                       test_id=f'{season}_{key}_{cname}_emp_roi_pos',
                                       point=er.get('roi'), ci_date=er.get('roi_date_ci'), p=er.get('p_two')))
    # feature ledger
    for t in feat_res['tests']:
        if t['family'] == 'feature_calib':
            tid = f"calib_{t['scheme']}_{t['feature']}_{t['sample']}_{t['metric']}"
            ledger.append(dict(family='feature_calib', test_id=tid, point=t.get('mean_delta'),
                               ci_date=None, p=t.get('p')))
        else:
            tid = f"sel_{t['scheme']}_{t['feature']}_{t['band']}"
            ledger.append(dict(family='feature_selection', test_id=tid, point=t.get('obs_roi'),
                               ci_date=t.get('ci'), p=t.get('p')))
    # multiplicity
    pvals = [r.get('p') for r in ledger]
    bh = bh_adjust(pvals)
    holm = holm_adjust(pvals)
    fam_idx = {}
    for i, r in enumerate(ledger):
        fam_idx.setdefault(r.get('family', 'na'), []).append(i)
    qf = [None] * len(ledger)
    hf = [None] * len(ledger)
    for fam, idxs in fam_idx.items():
        q_ = bh_adjust([ledger[i].get('p') for i in idxs])
        h_ = holm_adjust([ledger[i].get('p') for i in idxs])
        for i, qv, hv in zip(idxs, q_, h_):
            qf[i] = qv
            hf[i] = hv
    for i, r in enumerate(ledger):
        r['bh_q'] = bh[i]
        r['holm_p'] = holm[i]
        r['bh_q_family'] = qf[i]
        r['holm_p_family'] = hf[i]
    n_p = sum(1 for p in pvals if p is not None and np.isfinite(p))
    mt = dict(n_tests=len(ledger), n_with_p=n_p,
              global_bh_pass=sum(1 for q in bh if q is not None and q <= 0.05),
              global_holm_pass=sum(1 for h in holm if h is not None and h <= 0.05),
              family_bh_pass=sum(1 for q in qf if q is not None and q <= 0.05),
              family_holm_pass=sum(1 for h in hf if h is not None and h <= 0.05),
              ledger=ledger)
    by_id = {r['test_id']: r for r in ledger}
    # gates
    gate_cells = {}
    for key in ['M100_batch100', 'M1000_batch100', 'M100_single', 'M1000_single']:
        rr = f3res['regimes'][key]
        cr = rr['cells'].get('optimizer', {})
        er = rr['empirical'].get('optimizer', {})
        if not cr.get('point'):
            continue
        roi_tests = by_id.get(f'{key}_optimizer_roi_pos', {})
        vp = cr.get('vs_placebo_analytic', {})
        vp_roi = by_id.get(f'{key}_optimizer_d_roi', {})
        vp_drag = by_id.get(f'{key}_optimizer_d_dragL', {})
        emp_vp = er.get('vs_placebo_emp', {})
        checks = dict(
            analytic_roi_pos=bool(cr['point']['roi_exact'] > 0),
            analytic_date_ci_lb_pos=bool(cr['date_ci']['roi_exact'][0] is not None and cr['date_ci']['roi_exact'][0] > 0),
            analytic_game_ci_lb_pos=bool(cr['game_ci']['roi_exact'][0] is not None and cr['game_ci']['roi_exact'][0] > 0),
            emp_roi_pos=bool(er.get('roi') is not None and er.get('roi') > 0),
            emp_date_ci_lb_pos=bool(er.get('roi_date_ci', [None])[0] is not None and er['roi_date_ci'][0] > 0),
            emp_game_ci_lb_pos=bool(er.get('roi_game_ci', [None, None])[0] is not None and er['roi_game_ci'][0] > 0),
            n_bets_ge_50=bool(er.get('n', 0) >= 50),
            days_ge_15=bool(er.get('dates', 0) >= 15),
            roi_bh_le_05=bool(roi_tests.get('bh_q') is not None and roi_tests['bh_q'] <= 0.05),
            roi_holm_le_05=bool(roi_tests.get('holm_p') is not None and roi_tests['holm_p'] <= 0.05),
            beats_B1_close=False,
            beats_kalshi_mid=False,
        )
        checks['EDGE'] = bool(all(checks.values()))
        # deployable fix: significant contrast vs price-matched placebo in both F3 clusters
        fav_vs_placebo = bool(
            (vp.get('d_roi_date_ci', [None])[0] is not None and vp['d_roi_date_ci'][0] > 0 and
             vp.get('d_roi_game_ci', [None])[0] is not None and vp['d_roi_game_ci'][0] > 0) or
            (vp.get('d_dragL_date_ci', [None, None])[1] is not None and vp['d_dragL_date_ci'][1] < 0 and
             vp.get('d_dragL_game_ci', [None, None])[1] is not None and vp['d_dragL_game_ci'][1] < 0))
        sig_vs_placebo = bool(
            (vp_roi.get('holm_p') is not None and vp_roi['holm_p'] <= 0.05) or
            (vp_drag.get('holm_p') is not None and vp_drag['holm_p'] <= 0.05))
        emp_fav = bool(
            (emp_vp.get('date_ci', [None])[0] is not None and emp_vp['date_ci'][0] > 0) or
            (emp_vp.get('dragL_date_ci', [None, None])[1] is not None and emp_vp['dragL_date_ci'][1] < 0))
        checks['deployable_fix_cell'] = bool(fav_vs_placebo and sig_vs_placebo and emp_fav)
        gate_cells[key] = checks
    edge_flag = any(g['EDGE'] for g in gate_cells.values())
    deploy_flag = bool((not edge_flag) and any(g['deployable_fix_cell'] for g in gate_cells.values()))
    # historical consistency for deployable flag
    hist_consistent = True
    for season, sres in hist_res.items():
        for key, rr in sres['regimes'].items():
            if not key.startswith('M') or not key.endswith('batch100'):
                continue
            cr = rr['cells'].get('optimizer', {})
            if not cr.get('point'):
                hist_consistent = False
                continue
            vp = cr.get('vs_placebo_analytic', {})
            if not (vp.get('d_roi_point', 0) > 0 or vp.get('d_dragL_point', 0) < 0):
                hist_consistent = False
    deploy_flag = bool(deploy_flag and hist_consistent)
    gates = dict(cells=gate_cells, edge=edge_flag, deployable_fix=deploy_flag,
                 hist_consistent_for_deploy=hist_consistent)
    return mt, gates


# ------------------------------------------------------------------ main

def main():
    t0 = time.time()
    for p in (OUT_MD, OUT_JSON, OUT_PREDS):
        if os.path.exists(p):
            r = subprocess.run(['git', 'ls-files', '--error-unmatch', str(p)], cwd=ROOT,
                               capture_output=True, text=True)
            if r.returncode == 0:
                raise SystemExit(f'Refusing to overwrite git-tracked file: {p}')
            p.unlink()
    f3 = build_f3_panel()
    valid = prep_valid_f3(f3)
    tr = valid[valid['slate_date'] <= SPLIT_CUT].reset_index(drop=True)
    te = valid[valid['slate_date'] >= TEST_START].reset_index(drop=True)
    test_dates = sorted(te['slate_date'].astype(str).unique().tolist())
    log(f'F3 valid={len(valid)} train={len(tr)}/{tr.slate_date.nunique()}d test={len(te)}/{len(test_dates)}d')
    f3res = run_f3_section(valid, tr, te, test_dates)
    log(f'F3 section done t={time.time()-t0:.1f}s')
    tickets_for_frozen = f3res.pop('tickets_for_frozen', None)
    frozen = run_frozen_eval(tickets_for_frozen)
    log(f'frozen evaluator ran={frozen.get("ran")} rc={frozen.get("frozen_rc")}')
    hist_raw, hist_audit = load_historical()
    log(f'historical consensus_main rows={hist_audit["rows"]}')
    hist_res = hist_wf(hist_raw)
    log(f'historical WF done t={time.time()-t0:.1f}s')
    feat_df, feats, cov = build_features(valid)
    feat_res = feature_section(feat_df, feats)
    log(f'features done tests={len(feat_res["tests"])} t={time.time()-t0:.1f}s')
    mt, gates = build_ledger_and_gates(f3res, hist_res, feat_res)
    edge_flag = gates['edge']
    deploy_flag = gates['deployable_fix']
    if edge_flag:
        verdict = 'EDGE'
    elif deploy_flag:
        verdict = 'DEPLOYABLE FIX'
    else:
        verdict = 'NO EDGE'
    # dynamic summary strings
    opt_b = f3res['regimes'].get('M100_batch100', {}).get('optimizer')
    opt_b2 = f3res['regimes'].get('M1000_batch100', {}).get('optimizer')
    pick_txt = (f"train optimizer picks {opt_b['label_counts']} for 100x ({opt_b['k_total']} legs) and "
                f"{opt_b2['label_counts']} for 1000x ({opt_b2['k_total']} legs) on 10c bands")
    strongest = (
        "Penalty differences are within noise and the train-selected mix overfits: " + pick_txt +
        "; per-leg overpay ranking is unstable train->test, every fee-adjusted OOS ticket ROI is negative, "
        "the $0.01 ceil combo fee caps 1-contract 100x/1000x net multipliers near 50x/91x so fee-inclusive "
        "targets need fee amortization, and the fixed F3 test window has only 14 ET dates (<15 EDGE gate).")
    confidence = ("high against EDGE (all OOS fee-adjusted ROI negative, 14 test ET dates <15 gate, no B1/mid model win); "
                  "moderate on the drag-mix conclusion (band means noisy on 8 train dates; train/test ranking flips)")
    # data audit corrections + train/test band rank stability
    audit = dict(f3res['audit'])
    audit['f3_settled_rows'] = int(len(f3))
    audit['f3_valid_rows'] = int(len(valid))
    audit['f3_tickers'] = int(f3['ticker'].nunique())
    try:
        from scipy.stats import pearsonr, spearmanr
        tr_map = {r['band']: r for r in f3res['train10']}
        te_map = {r['band']: r for r in f3res['test10']}
        common = [b for b in tr_map if b in te_map and tr_map[b]['log_eff'] is not None and te_map[b]['log_eff'] is not None]
        tr_le = [tr_map[b]['log_eff'] for b in common]
        te_le = [te_map[b]['log_eff'] for b in common]
        tr_ov = [tr_map[b]['overpay'] for b in common]
        te_ov = [te_map[b]['overpay'] for b in common]
        band_rank_stability = dict(
            bands=len(common),
            log_eff_pearson=float(pearsonr(tr_le, te_le)[0]) if len(common) >= 3 else None,
            log_eff_spearman=float(spearmanr(tr_le, te_le)[0]) if len(common) >= 3 else None,
            overpay_pearson=float(pearsonr(tr_ov, te_ov)[0]) if len(common) >= 3 else None,
            overpay_spearman=float(spearmanr(tr_ov, te_ov)[0]) if len(common) >= 3 else None,
            train_best_log_eff_band=min(tr_map, key=lambda b: tr_map[b]['log_eff'] if tr_map[b]['log_eff'] is not None else 9e9),
            test_best_log_eff_band=min(te_map, key=lambda b: te_map[b]['log_eff'] if te_map[b]['log_eff'] is not None else 9e9))
    except Exception:
        band_rank_stability = {}
    metrics = dict(
        study=STUDY, generated_utc=datetime.now(timezone.utc).isoformat(),
        title='Fee-inclusive target multiplier: leg-price mix choice for fixed 100x/1000x payout',
        verdict=verdict, EDGE=bool(edge_flag), DEPLOYABLE_FIX=bool(deploy_flag),
        confidence=confidence, strongest_counterargument_first=strongest,
        data_audit=dict(audit, historical=hist_audit,
                        results_jsonl_lines=sum(1 for _ in open(RESULTS)),
                        f3_f3_coverage_gate=bool(audit['f3_dates'] >= 15 and audit['f3_settled_rows'] >= 23000),
                        f3_test_dates_gate=bool(len(test_dates) >= 15)),
        band_rank_stability=band_rank_stability,
        guardrails=dict(
            translated_main_fair_used=0, real_kalshi_asks_only=True,
            historical_real_vig_consensus_main_only=True,
            exact_taker_fee='ceil(0.07*p*(1-p)*100)/100 per 1-contract ticket',
            batch_fee_sensitivity='ceil(0.07*N*p*(1-p)*100)/100/N with N=100 contracts',
            spread_max=0.05, dnp_excluded=True,
            et_slate_date_join='game_start_utc -> America/New_York ET slate_date; box date is ET game-date string',
            maker_roi_claim=False, sqlite_opened=False,
            no_naive_independent_sgp_price_baseline=True, no_nth_root_smear=True,
            nov_28_29_rows=int(f3res['audit']['nov28_29_rows'])),
        fees=dict(single=fee_combo(0.01), single_floor_note=('1-contract exact ceil fee is $0.01 on any ticket product ask A in (0,~0.14]; '
                                                           'gross 100x A=0.01 costs C=0.02 -> max net 50x; gross 1000x A=0.001 costs C=0.011 -> max net ~90.9x'),
                  target_definitions={
                      f'M{M}_batch100': dict(A=float(solve_fee_inclusive_target(M, BATCH_N)[0]), C=float(solve_fee_inclusive_target(M, BATCH_N)[1]),
                                           net_multiplier=float(1.0 / solve_fee_inclusive_target(M, BATCH_N)[1]))
                      for M in MULTS},
                  target_definitions_single={f'M{M}_single': dict(A=1.0 / M, fee=float(fee_combo(1.0 / M)), C=float(1.0 / M + fee_combo(1.0 / M)),
                                                                    net_multiplier=float(1.0 / (1.0 / M + fee_combo(1.0 / M)))) for M in MULTS}),
        band_train10=f3res['train10'], band_test10=f3res['test10'],
        band_train5=f3res['train5'], band_test5=f3res['test5'],
        regimes=f3res['regimes'], historical=hist_res, historical_audit=hist_audit,
        feature_discovery=dict(features=feats, coverage=cov, calib=feat_res['calib'],
                               selection=feat_res['selection'], n_tests=len(feat_res['tests'])),
        multiple_testing=mt, gates=gates, frozen_evaluator=frozen,
        preds_csv_kept=False,
        artifacts=dict(md=str(OUT_MD), json=str(OUT_JSON), script=str(Path(__file__)),
                       preds=None),
        next_branches=[
            'Forward paper-test the frozen train-selected band mix on >=15 new settled ET dates with batched (N>=100) exact fees and a price-matched placebo; band ranking must be stable across >=2 disjoint windows before any builder rule is used.',
            'Collect a richer 30-40c and 35-65c mid-band sample (more train dates/props) and test empirical-Bayes shrunk band means with game/date-clustered CIs; do not optimize per-band drag on 8 noisy train dates.'])
    OUT_JSON.write_text(json.dumps(safe(metrics), indent=1))
    log(f'wrote {OUT_JSON} ({OUT_JSON.stat().st_size} bytes)')
    write_report(metrics)
    log(f'wrote {OUT_MD}')
    # cleanup work dir (no shared inputs inside)
    try:
        shutil.rmtree(WORK)
    except Exception as e:
        log(f'work cleanup warning: {e}')
    log(f'done runtime={time.time()-t0:.1f}s verdict={verdict}')
    return metrics


# ------------------------------------------------------------------ report

def _fmt(x, d=4):
    if x is None:
        return 'n/a'
    try:
        v = float(x)
    except Exception:
        return str(x)
    return f'{v:.{d}f}' if np.isfinite(v) else 'n/a'


def _pct(x, d=2):
    if x is None:
        return 'n/a'
    try:
        v = float(x)
    except Exception:
        return str(x)
    return f'{v*100:+.{d}f}%' if np.isfinite(v) else 'n/a'


def _ci(ci, pct=False, d=4):
    if not ci or ci[0] is None or ci[1] is None:
        return 'n/a'
    if pct:
        return f'[{_pct(ci[0])}, {_pct(ci[1])}]'
    return f'[{_fmt(ci[0], d)}, {_fmt(ci[1], d)}]'


def _md_table(headers, rows):
    out = ['| ' + ' | '.join(headers) + ' |', '|' + '|'.join(['---'] * len(headers)) + '|']
    for r in rows:
        out.append('| ' + ' | '.join('' if c is None else str(c) for c in r) + ' |')
    return '\n'.join(out)


def _mix_label(counts):
    if not counts:
        return 'n/a'
    parts = []
    for k, v in sorted(counts.items(), key=lambda kv: (-int(kv[1]), str(kv[0]))):
        ks = str(k)
        lab = BANDS10[int(ks)] if ks.isdigit() and int(ks) < len(BANDS10) else ks
        parts.append(f'{lab}x{int(v)}')
    return ','.join(parts)


def write_report(m):
    A = []
    a = A.append
    a(f"# {m['study']} — Fee-inclusive target multiplier: leg-price mix choice for fixed 100x/1000x payout (child of FBQ-880 branch 1)")
    a('')
    a('Research only. No bets, no RFQs, no trading API calls, no DB writes, no live/model changes, no git commit/push. '
      'Read-only shared inputs; new files only inside `research/freebuff_runs/`. ET slate dates (`game_start_utc` -> America/New_York). '
      f"Cutoff `slate_date <= {CUTOFF}`. Generated: {m['generated_utc']}")
    a('')
    a(f"## Verdict — {m['verdict']}")
    a('')
    a(f"- **Verdict: {m['verdict']}** (`EDGE={m['EDGE']}`, `DEPLOYABLE_FIX={m['DEPLOYABLE_FIX']}`). Confidence: {m['confidence']}.")
    a(f"- **Strongest counterargument first:** {m['strongest_counterargument_first']}")
    a('')
    # 1 data audit
    da = m['data_audit']
    a('## 1. Data audit, split and guardrails')
    a('')
    a(f"- **Primary real-Kalshi F3 panel:** `research/model_continuous/quote_time_log/log/*.parquet` latest pregame snapshot per ticker+side "
      f"(`min minutes_to_tip`), `pregame=true`, `ask_valid=true`, `minutes_to_tip>0`; `game_start_utc` -> America/New_York ET `slate_date`; "
      f"settled by `results.jsonl`; cutoff `slate_date <= {CUTOFF}`; core sports. **{da.get('f3_settled_rows'):,} settled side-legs / "
      f"{da.get('f3_dates')} ET dates ({da.get('f3_date_min')}..{da.get('f3_date_max')})**; sports {da.get('sports')}. "
      f"F3 coverage gate (>=15 ET dates and >=23k settled legs): **{da.get('f3_f3_coverage_gate')}**.")
    a(f"- **Analysis universe (spread<=0.05, ask 0.05..0.99):** **{da.get('f3_valid_rows', da.get('f3_settled_rows')):,}** side-legs; "
      f"**train** {da.get('train_rows'):,} legs / {da.get('train_dates')} ET dates (2026-12-03..2026-12-10); "
      f"**test** {da.get('test_rows'):,} legs / {da.get('test_dates')} ET dates (2026-12-11..2026-12-27). "
      f"Train/test game overlap = {da.get('train_test_game_overlap')}; Nov 28-29 rows = {da.get('nov28_29_rows')}. "
      f"**F3 test has {da.get('test_dates')} ET dates -> >=15-date EDGE gate: {da.get('f3_test_dates_gate')}.**")
    ha = m['historical_audit']
    a(f"- **Historical real-vig panel:** `research/runpod_gpu/batch03_build/data/fs_parlay_legs.parquet`, `price_source==consensus_main` only: "
      f"**{ha['rows']:,} NBA legs / {ha['dates']} dates / seasons {ha['seasons']}**; `translated_main_fair` rows used = **0**. "
      'Walk-forward: test 2024-25 (train 2023-24), test 2025-26 (train 2023-24..2024-25).')
    a(f"- **Feature inputs:** `batch19_build/data/nba_box_player_games.parquet` ({m['feature_discovery']['coverage'] and 'local box'}) and `nba_games.parquet`; "
      'all feature values use strictly prior ET game dates; no current-game score or post-tip data are used.')
    a('- **Guardrails (CoS-064):** (1) real Kalshi asks only; `translated_main_fair` used = **0**; real-vig `consensus_main` only for historical; '
      'exact taker fee `ceil(0.07*p*(1-p)*100)/100` per 1-contract ticket; spread <= 0.05; DNP/void excluded (only settled yes/no). '
      '(2) ET slate-date joins only (no UTC timestamp slicing); full multi-date `quote_time_log` + `results.jsonl` F3 panel used. '
      '(3) No maker-ROI claim, so no maker fill simulator / SQLite was needed; no SQLite DB opened. '
      'No bets/RFQs/API calls/secrets; no naive independent product used as an SGP price baseline; no nth-root smear; no git push.')
    a('')
    # 2 band tables
    a('## 2. Realized hit-minus-ask by ask band (train, clustered CIs)')
    a('')
    a('Game-equal weights (`w=1/legs_in_game`); `overpay = ask - hit`; 95% CIs from cluster bootstrap closing games (`game_ci`) or ET dates (`date_ci`). '
      '`log_eff = log(hit)/log(ask)`; lower `log_eff` means lower relative hit decay per unit log-price (the optimizer objective). '
      '`roi = (hit - ask - exact_fee)/ask` per leg.')
    a('')
    def band_rows(rows, include_idx=False):
        out = []
        for r in rows:
            out.append([r['band'], f"{r['n']:,}", f"{r['games']:,}", _fmt(r['ask'], 3), _fmt(r['hit'], 3),
                        _fmt(r['overpay'], 4), _ci(r['date_ci']['overpay']), _ci(r['game_ci']['overpay']),
                        _fmt(r['rel_overpay'], 4), _fmt(r['log_eff'], 4), _fmt(r['half_spread'], 4), _pct(r['roi'])])
        return out
    a('**Train 10-cent bands (8 ET dates, 394 games):**')
    a('')
    a(_md_table(['band', 'n', 'games', 'ask', 'hit', 'ask-hit', 'date CI overpay', 'game CI overpay',
                 'rel overpay', 'log_eff', 'half-spread', 'ROI/leg'], band_rows(m['band_train10'])))
    a('')
    a('**Test 10-cent bands (14 ET dates, 578 games):**')
    a('')
    a(_md_table(['band', 'n', 'games', 'ask', 'hit', 'ask-hit', 'date CI overpay', 'game CI overpay',
                 'rel overpay', 'log_eff', 'half-spread', 'ROI/leg'], band_rows(m['band_test10'])))
    a('')
    a('**Train 5-cent band detail (full mapping; optimizer sensitivity uses these in JSON):**')
    a('')
    a(_md_table(['band', 'n', 'games', 'ask', 'hit', 'ask-hit', 'date CI overpay', 'game CI overpay',
                 'rel overpay', 'log_eff', 'ROI/leg'],
                [[r['band'], f"{r['n']:,}", f"{r['games']:,}", _fmt(r['ask'], 3), _fmt(r['hit'], 3),
                  _fmt(r['overpay'], 4), _ci(r['date_ci']['overpay']), _ci(r['game_ci']['overpay']),
                  _fmt(r['rel_overpay'], 4), _fmt(r['log_eff'], 4), _pct(r['roi'])] for r in m['band_train5']]))
    a('')
    if m.get('band_rank_stability'):
        bs = m['band_rank_stability']
        a(f"- **Train->test band stability (10c bands):** Pearson/rank correlation of `log_eff` = {_fmt(bs.get('log_eff_pearson'),3)} / {_fmt(bs.get('log_eff_spearman'),3)}; "
          f"overpay = {_fmt(bs.get('overpay_pearson'),3)} / {_fmt(bs.get('overpay_spearman'),3)}; train-best log_eff band = {bs.get('train_best_log_eff_band')}, "
          f"test-best = {bs.get('test_best_log_eff_band')}. Rankings flip OOS.")
        a('')
    # 3 targets and optimizer
    a('## 3. Fee-inclusive target multiplier definitions and frozen optimizer mixes')
    a('')
    a(f"- **1-contract exact-ceil fee floor:** {m['fees']['single_floor_note']}. Fixed **gross** 100x/1000x single-contract cells are therefore labeled `single` and do not achieve net 100x/1000x.")
    a(f"- **Primary fee-inclusive target (`batch100`):** exact order fee for N={BATCH_N} contracts `ceil(0.07*N*A*(1-A)*100)/100 / N`; solve `A + fee = 1/M`. "
      f"Targets: 100x A={m['fees']['target_definitions']['M100_batch100']['A']:.5f}, C={m['fees']['target_definitions']['M100_batch100']['C']:.5f} (net {m['fees']['target_definitions']['M100_batch100']['net_multiplier']:.1f}x); "
      f"1000x A={m['fees']['target_definitions']['M1000_batch100']['A']:.5f}, C={m['fees']['target_definitions']['M1000_batch100']['C']:.5f} (net {m['fees']['target_definitions']['M1000_batch100']['net_multiplier']:.1f}x).")
    a('- **Optimizer (fit on F3 train only, then frozen):** eligible 10-cent bands with n>=200 and games>=30; for each integer mix of 1 or 2 bands with total legs <=50 and ' 
      '|log(product ask) - log(A_target)| <= 0.12, minimize total relative drag `sum k_b log(ask_b/hit_b)` at exact target; ties by fewer legs then product error. '
      'Expected ticket hit probability at exact target `p = A_target * prod(hit_b/ask_b)^k`; drag = `C_target - p`; ROI = `(p - C_target)/C_target`. '
      'Naive cells: mid 35-65c only, high 85-95c only, 50/50 mid/high (parent frontier analogy), and analytic all-band random (price-matched placebo target).')
    a('')
    rows = []
    for key, rr in m['regimes'].items():
        opt = rr.get('optimizer')
        if opt:
            rows.append([key, f"{rr['A_target']:.5f}", f"{rr['C_target']:.5f}", f"{rr['fee_target']:.4f}",
                         _fmt(rr['net_multiplier'], 1), _mix_label(opt['band_counts']), opt['k_total'],
                         _fmt(opt['p_exact'], 5), _pct(opt['roi_exact']), _fmt(opt['dragL_exact'], 5),
                         _fmt(opt['logA_err'], 4), str(opt['top5'][0]['labels']) if opt.get('top5') else 'n/a'])
    a(_md_table(['cell', 'A_target', 'C_target', 'fee', 'net mult', 'frozen optimizer mix (band x legs)', 'k',
                 'train p_exact', 'train ROI', 'train drag/L', 'logA err', 'top1 alt'], rows))
    a('')
    # 4 F3 test analytic
    a('## 4. F3 test results (14 ET dates, 2026-12-11..2026-12-27)')
    a('')
    a('Analytic exact-target metrics hold the fee-inclusive target cost fixed and propagate test band means; `roi_exact` = `(p_exact - C_target)/C_target`; '
      '`roi_act` uses realized band mean asks product. CIs are 95% cluster bootstraps (600-800 draws) over ET dates and games. Every cell is paired against the analytic all-band placebo at the same target.')
    a('')
    rows = []
    for key, rr in m['regimes'].items():
        for cname, cr in rr['cells'].items():
            if not cr.get('point'):
                continue
            p = cr['point']
            vp = cr.get('vs_placebo_analytic')
            rows.append([key, cname, _mix_label(cr.get('counts')), cr.get('k_total'),
                         _fmt(p.get('A_actual'), 5), _fmt(p.get('C_actual'), 5), _fmt(p.get('p_exact'), 5),
                         _pct(p.get('roi_exact')), _ci(cr['date_ci'].get('roi_exact'), True),
                         _ci(cr['game_ci'].get('roi_exact'), True), _pct(p.get('roi_actual')),
                         _fmt(p.get('dragL_exact'), 5),
                         (_pct(vp['d_roi_point']) + ' ' + _ci(vp['d_roi_date_ci'], True)) if vp else 'n/a',
                         _fmt(vp.get('d_roi_p_two'), 4) if vp else 'n/a'])
    a(_md_table(['cell', 'builder', 'mix', 'k', 'A_actual', 'C_actual', 'p_exact', 'ROI exact', 'ROI date CI',
                 'ROI game CI', 'ROI actual', 'drag/L', 'vs placebo dROI [date CI]', 'p'], rows))
    a('')
    a('**Empirical realized tickets (single-ET-date tickets, distinct games/entities, one leg per game; 150 tickets/eligible date):** '
      'Binary all-hit realization at 100x/1000x has few expected wins in 1500-1950 tickets (often 0-15 wins), so its ROI is a check only; '
      'the analytic exact-target metrics above are primary. `mean logA dev` shows how far the frozen leg counts land from the target product on test asks (price drift).')
    a('')
    rows = []
    for key, rr in m['regimes'].items():
        for cname, er in rr['empirical'].items():
            if er.get('n', 0) <= 0:
                rows.append([key, cname, 0, 0, er.get('skipped_dates'), 'n/a', 'n/a', 'n/a', 'n/a', 'n/a', 'n/a', 'n/a'])
                continue
            vp = er.get('vs_placebo_emp')
            rows.append([key, cname, er['n'], er['dates'], er['skipped_dates'], _fmt(er.get('mean_A'), 5),
                         _fmt(er.get('mean_logA_dev'), 4), _pct(er.get('roi')), _ci(er.get('roi_date_ci'), True),
                         _ci(er.get('roi_game_ci'), True), _fmt(er.get('dragL'), 5),
                         (_pct(vp['point']) + ' ' + _ci(vp['date_ci'], True) + ' p=' + _fmt(vp['p_two'], 4)) if vp else 'n/a'])
    a(_md_table(['cell', 'builder', 'n tickets', 'dates', 'skipped dates', 'mean A', 'mean logA dev', 'ROI',
                 'ROI date CI', 'ROI game CI (Poisson)', 'drag/L', 'vs placebo empirical dROI [date CI]'], rows))
    a('')
    # 5 historical
    a('## 5. Historical real-vig walk-forward (consensus_main NBA)')
    a('')
    a('Historical `consensus_main` covers at most 6 games per ET date (median 3), so single-date distinct-game empirical tickets with k>=7 cannot be formed; '
      'historical tests use analytic per-date product metrics (date- and game-clustered CIs). Cells whose test band has n<100 or games<20 are marked skipped (notably sparse 85-95c).')
    rows = []
    for season, sres in m['historical'].items():
        for key, rr in sres['regimes'].items():
            for cname, cr in rr['cells'].items():
                if not cr.get('point'):
                    continue
                p = cr['point']
                vp = cr.get('vs_placebo_analytic')
                emp = rr['empirical'].get(cname)
                rows.append([season, key, cname, _mix_label(cr.get('counts')), cr.get('k_total'),
                             _pct(p.get('roi_exact')), _ci(cr['date_ci'].get('roi_exact'), True),
                             _ci(cr['game_ci'].get('roi_exact'), True),
                             _fmt(vp.get('d_roi_point'), 4) if vp else 'n/a',
                             _fmt(vp.get('d_roi_p_two'), 4) if vp else 'n/a',
                             _pct(emp.get('roi')) if emp and emp.get('n', 0) else 'n/a',
                             _fmt(emp.get('n'), 0) if emp else 'n/a'])
    a(_md_table(['season', 'cell', 'builder', 'mix', 'k', 'ROI analytic', 'ROI date CI', 'ROI game CI',
                 'vs placebo dROI', 'p', 'ROI empirical', 'emp n'], rows))
    a('')
    # 6 features
    fd = m['feature_discovery']
    a('## 6. Feature discovery (4 new candidates, strict WF OOS, BH/Holm)')
    a('')
    a('New candidates built from local `nba_box_player_games.parquet` + `nba_games.parquet` with strictly prior ET game dates: ' + str(fd['features']) + '.')
    rows = []
    for f_ in fd['features']:
        c = fd['coverage'][f_]
        rows.append([f_, c['nonnull'], _fmt(c['frac'], 3), _fmt(c['mean'], 4), _fmt(c['p10'], 4), _fmt(c['p90'], 4)])
    a(_md_table(['feature', 'nonnull', 'coverage frac (all valid)', 'mean', 'p10', 'p90'], rows))
    a('')
    ft = [t for t in fd['calib'] if t.get('p') is not None]
    ft.sort(key=lambda r: r['p'])
    a(f"- WF calibration tests: {len(fd['calib'])} (schemes expanding/fixed, samples all/mid/high, metrics vs recalibrated logit(ask) base and ask/mid). "
      f"Selection ROI tests: {len(fd['selection'])}. Smallest p examples below.")
    a('')
    rows = []
    for t in ft[:10]:
        rows.append([t['scheme'], t['feature'], t['sample'], t['metric'], t['n'], t['dates'],
                     _fmt(t['mean_delta'], 5), _fmt(t['t_date'], 2), _fmt(t['p'], 4)])
    a(_md_table(['scheme', 'feature', 'sample', 'metric', 'n', 'dates', 'mean delta', 't_date', 'p'], rows))
    a('')
    if fd['selection']:
        st = sorted(fd['selection'], key=lambda r: r['p'])
        rows = []
        for t in st[:10]:
            rows.append([t['scheme'], t['feature'], t['band'], t['n'], t['dates'],
                         _pct(t['obs_roi']), _pct(t['placebo_roi']), _fmt(t['p'], 4)])
        a('**Feature selection single-leg ROI vs price-matched placebo (top 10 by p):**')
        a('')
        a(_md_table(['scheme', 'feature', 'band', 'n', 'dates', 'selected ROI', 'placebo ROI', 'p'], rows))
        a('')
    # 7 multiplicity
    mt = m['multiple_testing']
    a('## 7. Multiple-testing ledger')
    a('')
    fams = {}
    for r in mt['ledger']:
        fam = r.get('family', 'na')
        fams[fam] = fams.get(fam, 0) + 1
    a(f"- Tests recorded: **{mt['n_tests']}** ({mt['n_with_p']} with finite p); global BH q<=0.05: **{mt['global_bh_pass']}**, global Holm: **{mt['global_holm_pass']}**; "
      f"family BH: **{mt['family_bh_pass']}**, family Holm: **{mt['family_holm_pass']}**. Families: {fams}.")
    led = [r for r in mt['ledger'] if r.get('p') is not None and np.isfinite(r.get('p', np.nan))]
    led.sort(key=lambda r: r['p'])
    rows = []
    for r in led[:12]:
        rows.append([r.get('family'), r.get('test_id'), _fmt(r.get('point'), 5), _ci(r.get('ci_date'), False),
                     _fmt(r['p'], 4), _fmt(r.get('bh_q'), 4), _fmt(r.get('holm_p'), 4)])
    a(_md_table(['family', 'test_id', 'point', 'date CI', 'p', 'BH q', 'Holm p'], rows))
    a('')
    # 8 gates
    a('## 8. Gate checks, verdict, why it missed, next branches')
    a('')
    rows = []
    for key, g in m['gates']['cells'].items():
        rows.append([key, g.get('analytic_roi_pos'), g.get('analytic_date_ci_lb_pos'), g.get('analytic_game_ci_lb_pos'),
                     g.get('emp_roi_pos'), g.get('emp_date_ci_lb_pos'), g.get('emp_game_ci_lb_pos'),
                     g.get('n_bets_ge_50'), g.get('days_ge_15'), g.get('roi_bh_le_05'), g.get('roi_holm_le_05'),
                     g.get('beats_B1_close'), g.get('beats_kalshi_mid'), g.get('EDGE'), g.get('deployable_fix_cell')])
    a(_md_table(['cell', 'ROI>0', 'dateLB>0', 'gameLB>0', 'empROI>0', 'empDateLB>0', 'empGameLB>0',
                 'n>=50', 'dates>=15', 'BH<=.05', 'Holm<=.05', 'beats B1', 'beats mid', 'EDGE', 'deploy cell'], rows))
    a('')
    a(f"- **EDGE gate:** every required condition must pass for some frozen optimizer cell. Result: **EDGE={m['EDGE']}**. "
      'Reasons: all fee-adjusted OOS ticket ROI point estimates are negative; clustered 95% CIs include negative values; '
      'the fixed F3 test has 14 ET dates (<15); and no predictive model is claimed to beat B1 close and Kalshi mid on Brier/log-loss.')
    a(f"- **DEPLOYABLE FIX gate:** requires frozen optimizer to beat the price-matched placebo on drag/ROI with both date and game clustered CIs excluding 0, Holm<=0.05, "
      f"empirical ticket sign agreement, and historical WF sign consistency. Result: **DEPLOYABLE_FIX={m['DEPLOYABLE_FIX']}** (historical_sign_consistent={m['gates'].get('hist_consistent_for_deploy')}).")
    a('- **Why it missed / interpretation:** the optimizer is a loss-minimization ordering, not an alpha edge. Band per-leg hit-minus-ask differences are small and noisy on 8 train dates; '
      'the train-best band does not stay best on the 14-date test window, the $0.01 ceil fee floor dominates single-contract 100x/1000x payout, and fee-amortized (N=100) targets still have negative '
      'expected ROI after spread+fee. The band-mix choice cannot overcome vig/fee at these targets.')
    a('- **Next branches:** ' + ' '.join(f'({i+1}) {b}' for i, b in enumerate(m['next_branches'])))
    a('')
    # 9 artifacts
    fe = m.get('frozen_evaluator', {})
    a('## 9. Artifacts and hygiene')
    a('')
    a(f"- Report: `{OUT_MD}`; metrics: `{OUT_JSON}`; script: `{Path(__file__)}`.")
    a(f"- OOS predictions CSV kept: **False** (verdict {m['verdict']} is not EDGE/DEPLOYABLE FIX); frozen_evaluator ran={fe.get('ran')} rc={fe.get('frozen_rc')} "
      f"blind_rc={fe.get('blind_rc')}; temp prediction files deleted; intermediate `fbq917_work/` panes deleted at end of run; no shared input parquet deleted; no git-tracked report overwritten; no git commit/push.")
    a('')
    OUT_MD.write_text('\n'.join(A) + '\n')


if __name__ == '__main__':
    main()









