#!/usr/bin/env python3
"""DISC-006: Frozen base-rate prior shift vs isotonic and Platt for real-ask
90%+ leg calibration (NCAAB and NBA).

Research only.  All outputs stay under research/freebuff_runs/:
  - disc006_base_rate_prior_shift_vs_isotonic_90pct_.json
  - the companion markdown report (written separately)

Inputs (derived files preferred; SQLite only read-only if opened):
  Historical fit seasons 2024-25 and 2025-26:
    research/freebuff_runs/fs_parlay_legs.parquet
    * NCAAB: price_source == 'book_game_contract' (vig-inclusive real book ask)
    * NBA:   price_source == 'translated_main_fair' (zero-vig market-anchored
             proxy; used ONLY to fit calibration maps, never for ROI/EDGE
             claims).  Real-vig NBA consensus_main is reported separately as a
             sensitivity.
  Dec 1-16 2026 real Kalshi asks:
    research/freebuff_runs/fs_parlay_forward_legs.parquet
    * price_source == 'kalshi_ask', sport in {NCAAB, NBA}, ask >= 0.90
  Coverage audit:
    research/freebuff_runs/ncaab_legs.parquet
    research/freebuff_runs/_fbq711_work/f3_panel.parquet
  Read-only SQLite coverage probe:
    data/odds_hist.db?mode=ro (prop_lines)

No raw prediction CSV/parquet dumps are written.  No live process, model,
recorder, API, git action or credential file is touched.  No bets.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from sklearn.isotonic import IsotonicRegression

ROOT = Path('/workspace/master-betting')
HERE = ROOT / 'research/freebuff_runs'
OUT_JSON = HERE / 'disc006_base_rate_prior_shift_vs_isotonic_90pct_.json'
HIST = HERE / 'fs_parlay_legs.parquet'
FWD = HERE / 'fs_parlay_forward_legs.parquet'
NCAAB_PANEL = HERE / 'ncaab_legs.parquet'
F3_PANEL = HERE / '_fbq711_work/f3_panel.parquet'
ODDS_DB = ROOT / 'data/odds_hist.db'

SEED = 20261226
B_BOOT = 5000
ASK_MIN = 0.90
CLIP_LO, CLIP_HI = 0.01, 0.99
SEASONS = ['2024-25', '2025-26']
FEE_TAKER_RATE = 0.07
RFQ_HAIRCUT_H = 0.95
DEC_LO, DEC_HI = '2026-12-01', '2026-12-16'
BAD_MD = {'2026-11-28', '2026-11-29'}
MODELS = ['raw_ask', 'prior_shift', 'isotonic', 'platt']
CALIBRATORS = ['prior_shift', 'isotonic', 'platt']
SPORTS = ['NBA', 'NCAAB']
BUNDLE_KS = [10, 20, 30, 40]

MARKET_MAP = {
    'pts': 'points', 'points': 'points',
    'reb': 'rebounds', 'rebounds': 'rebounds',
    'ast': 'assists', 'assists': 'assists',
    'tpm': 'threes', 'threes': 'threes',
    'steals': 'steals', 'blocks': 'blocks',
    'steals_blocks': 'steals_blocks',
    'moneyline': 'moneyline', 'game': 'moneyline',
    'spread': 'spread', 'total': 'total',
}


# ---------------------------------------------------------------------------
# math helpers
# ---------------------------------------------------------------------------
def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35.0, 35.0)))


def clip_p(p):
    return np.clip(np.asarray(p, dtype=float), CLIP_LO, CLIP_HI)


def logloss_vec(y, p):
    p = clip_p(p)
    y = np.asarray(y, dtype=float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def brier_vec(y, p):
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    return (y - p) ** 2


def logloss(y, p):
    return float(np.mean(logloss_vec(y, p)))


def brier(y, p):
    return float(np.mean(brier_vec(y, p)))


def fit_platt(q, y):
    """logit(p) = a + b * logit(q), fitted by log-loss."""
    z = logit(q)
    y = np.asarray(y, dtype=float)

    def nll(theta):
        a, b = theta
        p = sigmoid(a + b * z)
        return float(np.mean(logloss_vec(y, p)))

    res = minimize(nll, x0=np.array([0.0, 1.0]), method='Nelder-Mead',
                   options={'xatol': 1e-9, 'fatol': 1e-12, 'maxiter': 5000})
    return {'a': float(res.x[0]), 'b': float(res.x[1])}


def apply_platt(q, params):
    return clip_p(sigmoid(params['a'] + params['b'] * logit(q)))


def fit_isotonic(q, y):
    # Fit on the 1-cent ask grid so isotonic does not split into tiny unique
    # continuous asks (which creates a boundary artifact at exact 0.90 test asks).
    qr = np.round(clip_p(q), 2)
    iso = IsotonicRegression(y_min=CLIP_LO, y_max=CLIP_HI, out_of_bounds='clip')
    iso.fit(qr, np.asarray(y, dtype=float))
    return iso


def apply_prior_shift(q, w, delta):
    """Zajac-Dyrek-style prior shift: move forecast logits toward the
    historical base-rate logit.  delta = logit(base_rate) - mean_train_logit;
    w is a frozen scalar weight fitted on training seasons only (w=1 is the
    paper's pure shift; w=0 is the raw ask)."""
    q = clip_p(q)
    delta = np.asarray(delta, dtype=float)
    return clip_p(sigmoid(logit(q) + w * delta))


def fit_prior_weight(q, y, delta_rows, metric='logloss'):
    q = clip_p(q)
    y = np.asarray(y, dtype=float)
    delta_rows = np.asarray(delta_rows, dtype=float)

    def obj(w):
        p = apply_prior_shift(q, w, delta_rows)
        return logloss(y, p) if metric == 'logloss' else brier(y, p)

    res = minimize_scalar(obj, bounds=(-2.0, 3.0), method='bounded')
    return float(res.x), float(res.fun)


def ece_bins():
    # fine top-tail bins plus lower overflow bins for calibrated outputs
    return np.array([0.0, 0.50, 0.80, 0.85, 0.90, 0.92, 0.94, 0.96, 0.98, 1.0000001])


def ece(y, p, edges=None):
    """Expected calibration error with fixed bins; top tail split finely."""
    if edges is None:
        edges = ece_bins()
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    idx = np.digitize(p, edges[1:-1], right=False)
    n = len(y)
    total = 0.0
    for b in np.unique(idx):
        m = idx == b
        if m.sum() == 0:
            continue
        total += (m.sum() / n) * abs(float(p[m].mean() - y[m].mean()))
    return float(total)


def bin_stats_by_cluster(y, p, clusters, edges):
    """Return per-cluster per-bin arrays: n, sum_p, sum_y, plus cluster totals."""
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    codes, uniq = pd.factorize(np.asarray(clusters), sort=True)
    G = len(uniq)
    idx = np.digitize(p, edges[1:-1], right=False)
    nb = len(edges) - 1
    cn = np.zeros((G, nb))
    cp = np.zeros((G, nb))
    cy = np.zeros((G, nb))
    for g in range(G):
        m = codes == g
        for b in np.unique(idx[m]):
            mb = m & (idx == b)
            cn[g, b] = mb.sum()
            cp[g, b] = p[mb].sum()
            cy[g, b] = y[mb].sum()
    return cn, cp, cy, uniq


def ece_boot_diff(y, p_raw, p_cand, clusters, B=B_BOOT, seed=SEED):
    """Date-clustered bootstrap for ECE(raw) - ECE(cand). Positive = cand better."""
    edges = ece_bins()
    codes, uniq = pd.factorize(np.asarray(clusters), sort=True)
    G = len(uniq)
    cn_r, cp_r, cy_r, _ = bin_stats_by_cluster(y, p_raw, clusters, edges)
    cn_c, cp_c, cy_c, _ = bin_stats_by_cluster(y, p_cand, clusters, edges)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    # multiplicity matrix (B,G)
    M = np.zeros((B, G))
    for b in range(B):
        M[b] = np.bincount(idx[b], minlength=G)

    def ece_reps(cn, cp, cy):
        n_tot = M @ cn.sum(axis=1)
        n_b = M @ cn  # (B,nb)
        p_b = M @ cp
        y_b = M @ cy
        with np.errstate(divide='ignore', invalid='ignore'):
            gaps = np.where(n_b > 0, np.abs(p_b - y_b) / np.maximum(n_b, 1), 0.0)
            val = (n_b * gaps).sum(axis=1) / np.maximum(n_tot, 1)
        return val

    e_raw = ece_reps(cn_r, cp_r, cy_r)
    e_cand = ece_reps(cn_c, cp_c, cy_c)
    diff = e_raw - e_cand
    point = ece(y, p_raw, edges) - ece(y, p_cand, edges)
    lo, hi = np.percentile(diff, [2.5, 97.5])
    p_one = (1.0 + np.sum(diff <= 0.0)) / (B + 1.0)
    p_two = min(1.0, 2.0 * min(p_one, 1.0 - p_one))
    return {
        'point': float(point), 'ci95': [float(lo), float(hi)],
        'p_two_sided': float(p_two), 'n': int(len(y)), 'n_clusters': int(G),
    }


def cluster_boot_improvement(diff_rows, clusters, B=B_BOOT, seed=SEED):
    """Cluster bootstrap on mean per-row improvement (base - candidate)."""
    diff_rows = np.asarray(diff_rows, dtype=float)
    codes, uniq = pd.factorize(np.asarray(clusters), sort=True)
    G = len(uniq)
    csum = np.bincount(codes, weights=diff_rows, minlength=G)
    cnum = np.bincount(codes, minlength=G).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    vals = csum[idx].sum(axis=1) / np.maximum(cnum[idx].sum(axis=1), 1e-12)
    lo, hi = np.percentile(vals, [2.5, 97.5])
    p_one = (1.0 + np.sum(vals <= 0.0)) / (B + 1.0)
    p_two = min(1.0, 2.0 * min(p_one, 1.0 - p_one))
    return {
        'point': float(diff_rows.mean()), 'ci95': [float(lo), float(hi)],
        'p_one_sided': float(p_one), 'p_two_sided': float(p_two),
        'n': int(len(diff_rows)), 'n_clusters': int(G),
    }


def bh_holm(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    order = np.argsort(p)
    ranked = p[order]
    q_sorted = np.empty(m)
    prev = 1.0
    for i in range(m - 1, -1, -1):
        prev = min(prev, ranked[i] * m / (i + 1))
        q_sorted[i] = prev
    q = np.empty(m)
    q[order] = q_sorted
    holm_sorted = np.empty(m)
    running = 0.0
    for i in range(m):
        running = max(running, min(1.0, ranked[i] * (m - i)))
        holm_sorted[i] = running
    holm = np.empty(m)
    holm[order] = holm_sorted
    return q, holm


def taker_fee_ceil(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(FEE_TAKER_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def canon_market(m):
    return MARKET_MAP.get(str(m).lower(), str(m).lower())


# ---------------------------------------------------------------------------
# data loading
# ---------------------------------------------------------------------------
def load_historical(sport, source):
    d = pd.read_parquet(HIST, columns=[
        'sport', 'season', 'date', 'gid', 'market', 'side',
        'ask', 'fair', 'hit', 'price_source',
    ])
    x = d[(d['sport'] == sport) & (d['season'].isin(SEASONS)) &
          (d['price_source'] == source)].copy()
    x['ask'] = pd.to_numeric(x['ask'], errors='coerce')
    x['hit'] = pd.to_numeric(x['hit'], errors='coerce')
    x = x.dropna(subset=['ask', 'hit'])
    x = x[(x['ask'] > 0) & (x['ask'] < 1) & (x['hit'].isin([0, 1]))].copy()
    x['date'] = pd.to_datetime(x['date']).dt.strftime('%Y-%m-%d')
    x['gid'] = x['gid'].astype(str)
    x['mkt'] = x['market'].map(canon_market)
    x['side_c'] = x['side'].astype(str).str.upper()
    return x.reset_index(drop=True)


def load_forward_dec():
    f = pd.read_parquet(FWD)
    f = f[f['price_source'] == 'kalshi_ask'].copy()
    f['date'] = pd.to_datetime(f['date']).dt.strftime('%Y-%m-%d')
    f = f[(f['date'] >= DEC_LO) & (f['date'] <= DEC_HI)].copy()
    f = f[~f['date'].isin(BAD_MD)].copy()
    f['ask'] = pd.to_numeric(f['ask'], errors='coerce')
    f['hit'] = pd.to_numeric(f['hit'], errors='coerce')
    f = f.dropna(subset=['ask', 'hit'])
    f = f[(f['ask'] > 0) & (f['ask'] < 1) & (f['hit'].isin([0, 1]))].copy()
    f['gid'] = f['gid'].astype(str)
    f['mkt'] = f['market'].map(canon_market)
    f['side_c'] = f['side'].astype(str).str.upper()
    f['leg_key'] = (f['gid'].astype(str) + '|' + f['entity'].astype(str) + '|' +
                    f['market'].astype(str) + '|' + f['side'].astype(str) + '|' +
                    f['line'].astype(str))
    return f.reset_index(drop=True)


def audit_db_readonly():
    """Lightweight read-only SQLite probe (no writes, no writes to DB)."""
    try:
        con = sqlite3.connect(f'file:{ODDS_DB}?mode=ro', uri=True)
        row = con.execute(
            "SELECT count(*), min(commence_time), max(commence_time) FROM prop_lines"
        ).fetchone()
        by = con.execute(
            "SELECT sport, count(*) FROM prop_lines GROUP BY sport ORDER BY sport"
        ).fetchall()
        con.close()
        return {'db': 'data/odds_hist.db?mode=ro', 'table': 'prop_lines',
                'rows': int(row[0]), 'min_commence': str(row[1]),
                'max_commence': str(row[2]), 'by_sport': {str(k): int(v) for k, v in by},
                'note': 'read-only coverage probe only; main panels use derived parquet files.'}
    except Exception as e:
        return {'db': 'data/odds_hist.db?mode=ro', 'error': str(e)}


def coverage_audit(hist_ncaab, hist_nba_proxy, hist_nba_realvig, test_all):
    n = pd.read_parquet(NCAAB_PANEL)
    n_fwd = n[n.split == 'FWD'].copy()
    n_fwd['date'] = pd.to_datetime(n_fwd['date']).dt.strftime('%Y-%m-%d')
    n_fwd = n_fwd[n_fwd['a'] >= ASK_MIN]
    f3 = pd.read_parquet(F3_PANEL)
    f3['date'] = pd.to_datetime(f3['date']).dt.strftime('%Y-%m-%d')
    f3_dec = f3[(f3['date'] >= DEC_LO) & (f3['date'] <= DEC_HI) & (f3['ask'] >= ASK_MIN)]

    def cov(df, ask_col='ask', hit_col='hit', date_col='date'):
        return {
            'rows': int(len(df)),
            'games': int(df['gid'].nunique()) if 'gid' in df.columns else int(df['game_id'].nunique()),
            'dates': int(df[date_col].nunique()),
            'dmin': str(df[date_col].min()), 'dmax': str(df[date_col].max()),
            'mean_ask': float(df[ask_col].mean()),
            'mean_hit': float(df[hit_col].mean()),
            'ask_minus_hit_pp': float(100 * (df[ask_col].mean() - df[hit_col].mean())),
        }

    fwd = pd.read_parquet(FWD)
    fwd = fwd[fwd['price_source'] == 'kalshi_ask'].copy()
    fwd['date'] = pd.to_datetime(fwd['date']).dt.strftime('%Y-%m-%d')
    fwd_dec = fwd[(fwd['date'] >= DEC_LO) & (fwd['date'] <= DEC_HI) & (fwd['ask'] >= ASK_MIN)]
    excluded_ask_one = {
        sp: {'rows_ask_eq_1': int((g['ask'] >= 0.999999).sum())}
        for sp, g in fwd_dec.groupby('sport')
    }
    return {
        'excluded_invalid_ask_eq_1_rows': excluded_ask_one,
        'historical_train_ncaab_book': cov(hist_ncaab[hist_ncaab.ask >= ASK_MIN]),
        'historical_train_nba_translated_proxy': cov(hist_nba_proxy[hist_nba_proxy.ask >= ASK_MIN]),
        'historical_train_nba_realvig_consensus_all': {
            'rows': int(len(hist_nba_realvig)),
            'rows_ask_ge_080': int((hist_nba_realvig.ask >= 0.80).sum()),
            'rows_ask_ge_090': int((hist_nba_realvig.ask >= ASK_MIN).sum()),
            'dates': int(hist_nba_realvig.date.nunique()),
            'mean_ask': float(hist_nba_realvig.ask.mean()),
            'mean_hit': float(hist_nba_realvig.hit.mean()),
        },
        'test_dec1_16_real_kalshi_all': {
            sp: cov(g) for sp, g in test_all.groupby('sport')
        },
        'test_dec1_16_real_kalshi_ask_ge_090': {
            sp: cov(g[g.ask >= ASK_MIN]) for sp, g in test_all.groupby('sport')
        },
        'coverage_reconciliation_ncaab_fwd_ncaab_legs': {
            'rows': int(len(n_fwd)), 'dates': int(n_fwd.date.nunique()),
            'games': int(n_fwd.game_id.nunique()),
            'mean_ask': float(n_fwd.a.mean()), 'mean_hit': float(n_fwd.y.mean()),
        },
        'coverage_reconciliation_f3_panel_dec1_16_ask_ge_090': {
            sp: {'rows': int(len(g)), 'dates': int(g.date.nunique()),
                 'games': int(g.game_key.nunique()),
                 'mean_ask': float(g.ask.mean()), 'mean_hit': float(g.hit.mean())}
            for sp, g in f3_dec[f3_dec.sport.isin(['NBA', 'NCAAB'])].groupby('sport')
        },
        'note': ('F3 window dates are ET slate dates.  forward_legs Dec 1-16: NCAAB 16 dates, '
                 'NBA 15 window dates (13 with ask>=0.90).  ncaab_legs and f3_panel give '
                 'slightly different counts because of source/filter differences.  Nov 28-29 '
                 'are absent from the Dec 1-16 window.'),
    }


# ---------------------------------------------------------------------------
# joint products (10-40 legs)
# ---------------------------------------------------------------------------
def build_joint_bundles(df, pred_cols, ks=BUNDLE_KS, seed=SEED):
    """Deterministic disjoint bundles of k high-ask legs per (sport,date).

    Returns per-bundle table with sport,date,k, realized all-hit, and product
    probabilities for each model.  Leg order is deterministic by leg_key.
    """
    rows = []
    for (sport, date), g in df.groupby(['sport', 'date'], sort=True):
        g = g.sort_values('leg_key').reset_index(drop=True)
        for k in ks:
            nb = len(g) // k
            for b in range(nb):
                chunk = g.iloc[b * k:(b + 1) * k]
                rec = {'sport': sport, 'date': date, 'k': k,
                       'hit_joint': int(chunk['hit'].astype(int).prod())}
                for m in pred_cols:
                    rec['p_' + m] = float(np.prod(chunk[m].to_numpy(dtype=float)))
                rows.append(rec)
    return pd.DataFrame(rows)


def joint_metrics(df, pred_cols):
    out = {}
    for m in pred_cols:
        p = df['p_' + m].to_numpy(dtype=float)
        y = df['hit_joint'].to_numpy(dtype=float)
        out[m] = {
            'n_bundles': int(len(df)),
            'mean_pred_joint': float(p.mean()),
            'empirical_all_hit': float(y.mean()),
            'joint_brier': float(np.mean((y - p) ** 2)),
            'joint_mae': float(np.mean(np.abs(y - p))),
        }
    # per k
    by_k = {}
    for k, g in df.groupby('k'):
        by_k[str(k)] = {}
        for m in pred_cols:
            p = g['p_' + m].to_numpy(dtype=float)
            y = g['hit_joint'].to_numpy(dtype=float)
            by_k[str(k)][m] = {
                'n_bundles': int(len(g)),
                'mean_pred_joint': float(p.mean()),
                'empirical_all_hit': float(y.mean()),
                'joint_brier': float(np.mean((y - p) ** 2)),
                'joint_mae': float(np.mean(np.abs(y - p))),
            }
    return out, by_k


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main():
    result = {
        'study_id': 'DISC-006',
        'study': 'Frozen base-rate prior shift vs isotonic and Platt for real-ask 90%+ leg calibration (NCAAB and NBA)',
        'generated': '2026-12-26',
        'pre_registered': {
            'fit_seasons': SEASONS,
            'test_window': f'{DEC_LO} to {DEC_HI} (ET slate date), real Kalshi ask >= {ASK_MIN}',
            'models': MODELS,
            'prior_shift_rule': 'p = sigmoid(logit(ask) + w*delta), delta = logit(base_rate) - mean_train_logit(ask), frozen per sport; base_rate = training 90%+ hit rate by sport x stat with fallback to sport; w fit by log-loss on training 90%+ (Zajac and Dyrek shift, w=1 pure shift, w=0 raw ask)',
            'platt': 'logit(p) = a + b*logit(ask), fit by log-loss on training 90%+ panel',
            'isotonic': 'IsotonicRegression(y ~ ask, out_of_bounds=clip) on training 90%+ panel',
            'fit_objective': 'log-loss',
            'bootstrap': f'date-clustered, B={B_BOOT}, seed={SEED}',
            'multiplicity': 'BH q and Holm p over 3 calibrators x 2 sports per metric',
            'n_days_gate': '>= 14 dates in scored window',
            'pass_rule': ('prior shift has lower Brier and ECE than raw ask, isotonic and Platt in both sports, '
                          'with date-clustered 95% CI excluding zero vs raw ask, BH/Holm q<=0.05, n_days>=14'),
            'guardrail_note': ('NBA historical real-vig consensus_main has only 13 rows with ask>=0.90; primary NBA '
                               'calibration fit uses translated_main_fair 90%+ market-anchored probability proxy '
                               '(zero-vig) for calibration shape only, and NO ROI/EDGE claim is made from it. '
                               'Real-vig consensus_main sensitivity is reported separately.'),
        },
    }

    result['sqlite_readonly_probe'] = audit_db_readonly()

    # ---------------- load panels ----------------
    hist_ncaab = load_historical('NCAAB', 'book_game_contract')
    hist_nba_proxy = load_historical('NBA', 'translated_main_fair')
    hist_nba_realvig = load_historical('NBA', 'consensus_main')
    test_all = load_forward_dec()
    result['coverage'] = coverage_audit(hist_ncaab, hist_nba_proxy, hist_nba_realvig, test_all)

    hist_by_sport = {
        'NCAAB': hist_ncaab[hist_ncaab.ask >= ASK_MIN].reset_index(drop=True),
        'NBA': hist_nba_proxy[hist_nba_proxy.ask >= ASK_MIN].reset_index(drop=True),
    }
    test_by_sport = {
        sp: test_all[(test_all.sport == sp) & (test_all.ask >= ASK_MIN)].reset_index(drop=True)
        for sp in SPORTS
    }

    # ---------------- base rates and calibration fits ----------------
    fits = {}
    for sp in SPORTS:
        tr = hist_by_sport[sp]
        q_tr = clip_p(tr['ask'].to_numpy())
        y_tr = tr['hit'].to_numpy(dtype=float)

        # base rate hierarchy: sport x stat -> sport; with mean train logit
        sport_b = float(y_tr.mean())
        sport_mu = float(logit(q_tr).mean())
        sport_delta = float(logit(sport_b) - sport_mu)
        base = {
            'sport': sport_b, 'sport_mean_logit': sport_mu, 'sport_delta': sport_delta,
            'by_stat': {},
        }
        for mkt, g in tr.groupby('mkt'):
            gq = clip_p(g['ask'].to_numpy())
            b_m = float(g['hit'].mean())
            mu_m = float(logit(gq).mean())
            base['by_stat'][mkt] = {
                'base_rate': b_m, 'n': int(len(g)), 'mean_logit': mu_m,
                'delta': float(logit(b_m) - mu_m),
            }

        def delta_for_row(row):
            b = base['by_stat']
            if row['mkt'] in b and b[row['mkt']]['n'] >= 100:
                return b[row['mkt']]['delta'], 'stat'
            return sport_delta, 'sport'

        delta_tr = np.array([delta_for_row(r)[0] for _, r in tr.iterrows()], dtype=float)
        w, fit_obj = fit_prior_weight(q_tr, y_tr, delta_tr, 'logloss')
        w_brier, fit_obj_brier = fit_prior_weight(q_tr, y_tr, delta_tr, 'brier')
        platt = fit_platt(q_tr, y_tr)
        iso = fit_isotonic(q_tr, y_tr)
        fits[sp] = {
            'n_train': int(len(tr)),
            'dates_train': int(tr['date'].nunique()),
            'games_train': int(tr['gid'].nunique()),
            'raw_mean_ask': float(q_tr.mean()),
            'raw_mean_hit': float(y_tr.mean()),
            'base_rate': base,
            'prior_shift_w': w,
            'prior_shift_fit_logloss': fit_obj,
            'prior_shift_w_brier_sensitivity': w_brier,
            'prior_shift_fit_brier_sensitivity': fit_obj_brier,
            'platt': platt,
            'isotonic_knots': {
                'n_unique_x': int(len(np.unique(q_tr))),
                'n_thresholds': int(len(iso.X_thresholds_)),
                'x_min': float(np.min(iso.X_thresholds_)) if len(iso.X_thresholds_) else None,
                'x_max': float(np.max(iso.X_thresholds_)) if len(iso.X_thresholds_) else None,
            },
        }
        fits[sp]['_iso'] = iso

    def base_rate_for(sp, row):
        b = fits[sp]['base_rate']
        if row['mkt'] in b['by_stat'] and b['by_stat'][row['mkt']]['n'] >= 100:
            return b['by_stat'][row['mkt']]['base_rate'], b['by_stat'][row['mkt']]['delta'], 'stat'
        return b['sport'], b['sport_delta'], 'sport'

    # ---------------- score test panel ----------------
    model_results = {}
    tests = []
    seed_counter = 0
    pooled_frames = []
    for sp in SPORTS:
        te = test_by_sport[sp].copy()
        q = clip_p(te['ask'].to_numpy())
        y = te['hit'].to_numpy(dtype=float)
        te['raw_ask'] = q
        br = []
        dlt = []
        sources = []
        for _, row in te.iterrows():
            b, d, src = base_rate_for(sp, row)
            br.append(b)
            dlt.append(d)
            sources.append(src)
        te['base_rate'] = np.asarray(br, dtype=float)
        te['delta'] = np.asarray(dlt, dtype=float)
        te['base_rate_source'] = sources
        te['prior_shift'] = apply_prior_shift(q, fits[sp]['prior_shift_w'], te['delta'].to_numpy())
        te['isotonic'] = clip_p(fits[sp]['_iso'].predict(q))
        te['platt'] = apply_platt(q, fits[sp]['platt'])
        te['prior_shift_brier_fit'] = apply_prior_shift(
            q, fits[sp]['prior_shift_w_brier_sensitivity'], te['delta'].to_numpy())

        models = {}
        for m in MODELS:
            p = te[m].to_numpy(dtype=float)
            models[m] = {
                'brier': brier(y, p), 'logloss': logloss(y, p),
                'ece': ece(y, p), 'mean_p': float(p.mean()),
                'mean_hit': float(y.mean()),
                'gap_mean_p_minus_hit_pp': float(100 * (p.mean() - y.mean())),
            }
        # improvements vs raw
        p_raw = te['raw_ask'].to_numpy(dtype=float)
        for m in CALIBRATORS:
            p_c = te[m].to_numpy(dtype=float)
            seed_counter += 1
            imp_br = cluster_boot_improvement(
                brier_vec(y, p_raw) - brier_vec(y, p_c),
                te['date'].to_numpy(), seed=SEED + seed_counter)
            seed_counter += 1
            imp_ll = cluster_boot_improvement(
                logloss_vec(y, p_raw) - logloss_vec(y, p_c),
                te['date'].to_numpy(), seed=SEED + seed_counter)
            seed_counter += 1
            imp_ece = ece_boot_diff(
                y, p_raw, p_c, te['date'].to_numpy(), seed=SEED + seed_counter)
            models[m]['vs_raw_brier'] = imp_br
            models[m]['vs_raw_logloss'] = imp_ll
            models[m]['vs_raw_ece'] = imp_ece
            for metric, imp in [('brier', imp_br), ('logloss', imp_ll), ('ece', imp_ece)]:
                tests.append({
                    'id': f'{sp}|{m}|vs_raw|{metric}',
                    'sport': sp, 'calibrator': m, 'metric': metric,
                    'improvement': imp['point'], 'ci95': imp['ci95'],
                    'p_two_sided': imp['p_two_sided'],
                    'n': imp['n'], 'n_dates': imp['n_clusters'],
                })

        # production baseline caps
        caps = {}
        for cap_name, cap in [('cap94', 0.94), ('cap95', 0.95)]:
            p_cap = np.minimum(q, cap)
            seed_counter += 1
            rr = cluster_boot_improvement(
                brier_vec(y, p_raw) - brier_vec(y, p_cap),
                te['date'].to_numpy(), seed=SEED + seed_counter)
            seed_counter += 1
            re = ece_boot_diff(y, p_raw, p_cap, te['date'].to_numpy(), seed=SEED + seed_counter)
            caps[cap_name] = {
                'brier': brier(y, p_cap), 'logloss': logloss(y, p_cap),
                'ece': ece(y, p_cap), 'mean_p': float(p_cap.mean()),
                'vs_raw_brier': rr, 'vs_raw_ece': re,
            }

        # joint bundles 10-40 legs
        jdf = build_joint_bundles(te, MODELS, ks=BUNDLE_KS)
        jm, jm_k = joint_metrics(jdf, MODELS)
        joint_tests = {}
        for m in CALIBRATORS:
            diff_br = ((jdf['hit_joint'] - jdf['p_raw_ask']) ** 2 -
                       (jdf['hit_joint'] - jdf['p_' + m]) ** 2)
            diff_mae = (np.abs(jdf['hit_joint'] - jdf['p_raw_ask']) -
                        np.abs(jdf['hit_joint'] - jdf['p_' + m]))
            seed_counter += 1
            imp_br = cluster_boot_improvement(diff_br, jdf['date'].to_numpy(), seed=SEED + seed_counter)
            seed_counter += 1
            imp_mae = cluster_boot_improvement(diff_mae, jdf['date'].to_numpy(), seed=SEED + seed_counter)
            joint_tests[m] = {'vs_raw_joint_brier': imp_br, 'vs_raw_joint_mae': imp_mae}
            for metric, imp in [('joint_brier', imp_br), ('joint_mae', imp_mae)]:
                tests.append({
                    'id': f'{sp}|{m}|vs_raw|{metric}',
                    'sport': sp, 'calibrator': m, 'metric': metric,
                    'improvement': imp['point'], 'ci95': imp['ci95'],
                    'p_two_sided': imp['p_two_sided'],
                    'n': imp['n'], 'n_dates': imp['n_clusters'],
                })

        # fee / RFQ survival (diagnostic only, no ROI claim)
        fee_tab = {}
        ask = q
        fee = taker_fee_ceil(ask)
        for m in MODELS:
            p = te[m].to_numpy(dtype=float)
            gross = p - ask
            after_fee = p - ask - fee
            after_rfq = p - (ask + fee) / RFQ_HAIRCUT_H
            fee_tab[m] = {
                'mean_p': float(p.mean()),
                'mean_edge_gross_pp': float(100 * gross.mean()),
                'mean_edge_after_taker_fee_pp': float(100 * after_fee.mean()),
                'mean_edge_after_fee_and_5pct_rfq_haircut_pp': float(100 * after_rfq.mean()),
                'frac_positive_after_fee': float((after_fee > 0).mean()),
                'frac_positive_after_fee_rfq': float((after_rfq > 0).mean()),
            }
        hit_edge = y - ask
        fee_tab['realized_hit_minus_ask_pp'] = float(100 * hit_edge.mean())
        fee_tab['realized_hit_minus_ask_minus_fee_pp'] = float(100 * (hit_edge - fee).mean())

        model_results[sp] = {
            'n': int(len(te)), 'games': int(te['gid'].nunique()),
            'dates': int(te['date'].nunique()),
            'date_min': str(te['date'].min()), 'date_max': str(te['date'].max()),
            'models': models,
            'production_caps': caps,
            'joint_products': {'pooled': jm, 'by_k': jm_k, 'tests': joint_tests,
                               'n_bundles': int(len(jdf)), 'bundle_ks': BUNDLE_KS},
            'fee_rfq_survival': fee_tab,
            'sensitivity_prior_shift_brier_fit': {
                'w': fits[sp]['prior_shift_w_brier_sensitivity'],
                'brier': brier(y, te['prior_shift_brier_fit'].to_numpy()),
                'ece': ece(y, te['prior_shift_brier_fit'].to_numpy()),
                'logloss': logloss(y, te['prior_shift_brier_fit'].to_numpy()),
                'mean_p': float(te['prior_shift_brier_fit'].mean()),
                'vs_raw_brier': cluster_boot_improvement(
                    brier_vec(y, p_raw) - brier_vec(y, te['prior_shift_brier_fit'].to_numpy()),
                    te['date'].to_numpy(), seed=SEED + 700),
                'vs_raw_ece': ece_boot_diff(
                    y, p_raw, te['prior_shift_brier_fit'].to_numpy(), te['date'].to_numpy(),
                    seed=SEED + 701),
            },
            'mean_base_rate': float(te['base_rate'].mean()),
            'base_rate_sources': {k: int(v) for k, v in te['base_rate_source'].value_counts().items()},
        }
        pooled_frames.append(te[['sport', 'date', 'gid', 'leg_key', 'hit', 'raw_ask', 'prior_shift', 'isotonic', 'platt', 'base_rate']])

        # reliability by ask bin for this sport
        te['ask_bin'] = pd.cut(te['ask'], bins=[0.90, 0.94, 0.96, 0.98, 0.99, 1.001], right=False)
        model_results[sp]['reliability_by_ask_bin'] = {
            str(b): {
                'n': int(len(g)), 'mean_ask': float(g['ask'].mean()),
                'mean_hit': float(g['hit'].mean()),
                'mean_prior_shift': float(g['prior_shift'].mean()),
                'mean_isotonic': float(g['isotonic'].mean()),
                'mean_platt': float(g['platt'].mean()),
            }
            for b, g in te.groupby('ask_bin', observed=True)
        }

    result['fits'] = {}
    for sp in SPORTS:
        f = {k: v for k, v in fits[sp].items() if k != '_iso'}
        result['fits'][sp] = f
    result['model_results'] = model_results

    # ---------------- pooled across sports ----------------
    pooled = pd.concat(pooled_frames, ignore_index=True)
    y_p = pooled['hit'].to_numpy(dtype=float)
    p_raw_p = pooled['raw_ask'].to_numpy(dtype=float)
    pooled_models = {}
    for m in MODELS:
        p = pooled[m].to_numpy(dtype=float)
        pooled_models[m] = {
            'brier': brier(y_p, p), 'logloss': logloss(y_p, p),
            'ece': ece(y_p, p), 'mean_p': float(p.mean()),
            'mean_hit': float(y_p.mean()),
        }
    for m in CALIBRATORS:
        p_c = pooled[m].to_numpy(dtype=float)
        seed_counter += 1
        imp_br = cluster_boot_improvement(
            brier_vec(y_p, p_raw_p) - brier_vec(y_p, p_c),
            pooled['date'].to_numpy(), seed=SEED + seed_counter)
        seed_counter += 1
        imp_ll = cluster_boot_improvement(
            logloss_vec(y_p, p_raw_p) - logloss_vec(y_p, p_c),
            pooled['date'].to_numpy(), seed=SEED + seed_counter)
        seed_counter += 1
        imp_ece = ece_boot_diff(
            y_p, p_raw_p, p_c, pooled['date'].to_numpy(), seed=SEED + seed_counter)
        pooled_models[m]['vs_raw_brier'] = imp_br
        pooled_models[m]['vs_raw_logloss'] = imp_ll
        pooled_models[m]['vs_raw_ece'] = imp_ece
        for metric, imp in [('brier', imp_br), ('logloss', imp_ll), ('ece', imp_ece)]:
            tests.append({
                'id': f'POOLED|{m}|vs_raw|{metric}',
                'sport': 'POOLED', 'calibrator': m, 'metric': metric,
                'improvement': imp['point'], 'ci95': imp['ci95'],
                'p_two_sided': imp['p_two_sided'],
                'n': imp['n'], 'n_dates': imp['n_clusters'],
            })

    # joint pooled
    jdf_p = build_joint_bundles(pooled, MODELS, ks=BUNDLE_KS)
    jm_p, jm_pk = joint_metrics(jdf_p, MODELS)
    pooled_models['joint_products'] = {'pooled': jm_p, 'by_k': jm_pk,
                                       'n_bundles': int(len(jdf_p))}
    for m in CALIBRATORS:
        diff_br = ((jdf_p['hit_joint'] - jdf_p['p_raw_ask']) ** 2 -
                   (jdf_p['hit_joint'] - jdf_p['p_' + m]) ** 2)
        diff_mae = (np.abs(jdf_p['hit_joint'] - jdf_p['p_raw_ask']) -
                    np.abs(jdf_p['hit_joint'] - jdf_p['p_' + m]))
        seed_counter += 1
        imp_br = cluster_boot_improvement(diff_br, jdf_p['date'].to_numpy(), seed=SEED + seed_counter)
        seed_counter += 1
        imp_mae = cluster_boot_improvement(diff_mae, jdf_p['date'].to_numpy(), seed=SEED + seed_counter)
        pooled_models[m]['vs_raw_joint_brier'] = imp_br
        pooled_models[m]['vs_raw_joint_mae'] = imp_mae
        for metric, imp in [('joint_brier', imp_br), ('joint_mae', imp_mae)]:
            tests.append({
                'id': f'POOLED|{m}|vs_raw|{metric}',
                'sport': 'POOLED', 'calibrator': m, 'metric': metric,
                'improvement': imp['point'], 'ci95': imp['ci95'],
                'p_two_sided': imp['p_two_sided'],
                'n': imp['n'], 'n_dates': imp['n_clusters'],
            })
    result['pooled'] = {
        'n': int(len(pooled)), 'games': int(pooled['gid'].nunique()),
        'dates': int(pooled['date'].nunique()),
        'models': pooled_models,
    }

    # ---------------- multiplicity: BH/Holm per metric over 3 calibrators x 2 sports (6) ----------------
    for metric in ['brier', 'logloss', 'ece', 'joint_brier', 'joint_mae']:
        idx = [i for i, t in enumerate(tests)
               if t['metric'] == metric and t['sport'] in SPORTS]
        if idx:
            q, h = bh_holm([tests[i]['p_two_sided'] for i in idx])
            for j, i in enumerate(idx):
                tests[i]['bh_q'] = float(q[j])
                tests[i]['holm_p'] = float(h[j])
        idxp = [i for i, t in enumerate(tests)
                if t['metric'] == metric and t['sport'] == 'POOLED']
        if idxp:
            q, h = bh_holm([tests[i]['p_two_sided'] for i in idxp])
            for j, i in enumerate(idxp):
                tests[i]['bh_q'] = float(q[j])
                tests[i]['holm_p'] = float(h[j])
    result['tests'] = tests
    result['multiplicity'] = {
        'family_per_metric': '3 calibrators x 2 sports = 6 tests (BH q, Holm p)',
        'pooled_family_per_metric': '3 calibrators = 3 tests (BH q, Holm p)',
    }

    # ---------------- real-vig NBA consensus_main sensitivity ----------------
    # Fit Platt / isotonic / prior shift on all real-vig NBA consensus_main rows
    # (ask in 0..1, no ask>=0.9 restriction; too few 90%+ real-vig rows).
    rv = hist_nba_realvig.copy()
    q_rv = clip_p(rv['ask'].to_numpy())
    y_rv = rv['hit'].to_numpy(dtype=float)
    b_rv = float(y_rv.mean())
    delta_rv = float(logit(b_rv) - logit(q_rv).mean())
    w_rv, _ = fit_prior_weight(q_rv, y_rv, np.full(len(rv), delta_rv))
    platt_rv = fit_platt(q_rv, y_rv)
    iso_rv = fit_isotonic(q_rv, y_rv)
    rv_sens = {}
    for sp in ['NBA']:
        te = test_by_sport[sp].copy()
        q = clip_p(te['ask'].to_numpy())
        y = te['hit'].to_numpy(dtype=float)
        preds_rv = {
            'raw': q,
            'prior_shift': apply_prior_shift(q, w_rv, delta_rv),
            'isotonic': clip_p(iso_rv.predict(q)),
            'platt': apply_platt(q, platt_rv),
        }
        rv_sens[sp] = {
            'train_n': int(len(rv)), 'train_dates': int(rv['date'].nunique()),
            'train_mean_ask': float(q_rv.mean()), 'train_mean_hit': float(y_rv.mean()),
            'prior_shift_w': float(w_rv), 'platt': platt_rv,
            'models': {
                k: {'brier': brier(y, p), 'logloss': logloss(y, p),
                    'ece': ece(y, p), 'mean_p': float(np.mean(p))}
                for k, p in preds_rv.items()
            },
        }
        for k in ['prior_shift', 'isotonic', 'platt']:
            rv_sens[sp]['models'][k]['vs_raw_brier'] = cluster_boot_improvement(
                brier_vec(y, q) - brier_vec(y, preds_rv[k]), te['date'].to_numpy(),
                seed=SEED + 900 + len(k))
    result['real_vig_nba_consensus_sensitivity'] = {
        'note': ('NBA historical real-vig consensus_main has only 13 rows >=0.90, so calibrators '
                 'are fit on all 98,462 real-vig NBA rows (mean ask 0.534, hit 0.500) and applied '
                 'to the Dec 2026 90%+ real Kalshi panel. Reported separately per guardrail.'),
        'by_sport': rv_sens,
    }

    # ---------------- extended-window robustness (f3_panel Dec 3-25) -------------
    f3 = pd.read_parquet(F3_PANEL)
    f3['date'] = pd.to_datetime(f3['date']).dt.strftime('%Y-%m-%d')
    f3['mkt'] = f3['market_type'].map({
        'prop_points': 'points', 'prop_rebounds': 'rebounds',
        'prop_assists': 'assists', 'prop_threes': 'threes',
        'moneyline': 'moneyline', 'spread': 'spread', 'total': 'total',
    })
    f3 = f3[(f3['date'] >= '2026-12-03') & (f3['date'] <= '2026-12-25') &
            (f3['ask'] >= ASK_MIN) & (f3['ask'] < 1) & f3['hit'].isin([0, 1])]
    ext = {}
    for sp in SPORTS:
        g = f3[f3['sport'] == sp].reset_index(drop=True)
        if len(g) == 0:
            continue
        q = clip_p(g['ask'].to_numpy())
        y = g['hit'].to_numpy(dtype=float)
        br = []
        dl = []
        for _, row in g.iterrows():
            b, d, src = base_rate_for(sp, row)
            br.append(b); dl.append(d)
        g = g.copy()
        g['raw_ask'] = q
        g['prior_shift'] = apply_prior_shift(q, fits[sp]['prior_shift_w'], np.asarray(dl, dtype=float))
        g['isotonic'] = clip_p(fits[sp]['_iso'].predict(q))
        g['platt'] = apply_platt(q, fits[sp]['platt'])
        p_raw = g['raw_ask'].to_numpy(dtype=float)
        ext_models = {}
        for m in MODELS:
            p = g[m].to_numpy(dtype=float)
            ext_models[m] = {'brier': brier(y, p), 'logloss': logloss(y, p),
                             'ece': ece(y, p), 'mean_p': float(p.mean())}
            if m in CALIBRATORS:
                ext_models[m]['vs_raw_brier'] = cluster_boot_improvement(
                    brier_vec(y, p_raw) - brier_vec(y, p), g['date'].to_numpy(), seed=SEED + 800)
                ext_models[m]['vs_raw_ece'] = ece_boot_diff(
                    y, p_raw, p, g['date'].to_numpy(), seed=SEED + 801)
        ext[sp] = {
            'n': int(len(g)), 'games': int(g['game_key'].nunique()),
            'dates': int(g['date'].nunique()),
            'date_min': str(g['date'].min()), 'date_max': str(g['date'].max()),
            'models': ext_models,
            'note': 'post-window (Dec 17-25) robustness; calibrators frozen from 2024-25/2025-26 only.',
        }
    result['extended_f3_panel_dec03_25_sensitivity'] = ext

    # ---------------- fee / RFQ pooled ----------------
    fee_pooled = {}
    for m in MODELS:
        p = pooled[m].to_numpy(dtype=float)
        ask = p_raw_p
        fee = taker_fee_ceil(ask)
        gross = p - ask
        after_fee = p - ask - fee
        after_rfq = p - (ask + fee) / RFQ_HAIRCUT_H
        fee_pooled[m] = {
            'mean_p': float(p.mean()),
            'mean_edge_gross_pp': float(100 * gross.mean()),
            'mean_edge_after_taker_fee_pp': float(100 * after_fee.mean()),
            'mean_edge_after_fee_and_5pct_rfq_haircut_pp': float(100 * after_rfq.mean()),
        }
    fee_pooled['realized_hit_minus_ask_pp'] = float(100 * (y_p - p_raw_p).mean())
    result['fee_rfq_survival_pooled'] = fee_pooled

    # ---------------- pass gate & verdict ----------------
    def get_test(sp, cal, metric):
        for t in tests:
            if t['sport'] == sp and t['calibrator'] == cal and t['metric'] == metric:
                return t
        return None

    sport_pass = {}
    for sp in SPORTS:
        md = model_results[sp]['models']
        prior = md['prior_shift']
        checks = {
            'brier_lt_raw': bool(prior['brier'] < md['raw_ask']['brier']),
            'ece_lt_raw': bool(prior['ece'] < md['raw_ask']['ece']),
            'brier_lt_isotonic': bool(prior['brier'] < md['isotonic']['brier']),
            'brier_lt_platt': bool(prior['brier'] < md['platt']['brier']),
            'ece_lt_isotonic': bool(prior['ece'] < md['isotonic']['ece']),
            'ece_lt_platt': bool(prior['ece'] < md['platt']['ece']),
            'brier_ci_excludes_zero': bool(prior['vs_raw_brier']['ci95'][0] > 0),
            'ece_ci_excludes_zero': bool(prior['vs_raw_ece']['ci95'][0] > 0),
            'bh_holm_brier': None,
            'bh_holm_ece': None,
            'n_days_ge_14': bool(model_results[sp]['dates'] >= 14),
        }
        tb = get_test(sp, 'prior_shift', 'brier')
        te = get_test(sp, 'prior_shift', 'ece')
        checks['bh_holm_brier'] = bool(tb['bh_q'] <= 0.05 and tb['holm_p'] <= 0.05)
        checks['bh_holm_ece'] = bool(te['bh_q'] <= 0.05 and te['holm_p'] <= 0.05)
        sport_pass[sp] = checks

    calib_pass = all(all(v for v in sport_pass[sp].values()) for sp in SPORTS)
    print_calib = {sp: sport_pass[sp] for sp in SPORTS}

    # fee/RFQ survival is negative for all models; no EDGE claim
    fee_survives = any(
        result['fee_rfq_survival_pooled'][m]['mean_edge_after_fee_and_5pct_rfq_haircut_pp'] > 0
        for m in MODELS
    )

    result['sport_pass_checks'] = print_calib
    result['fee_rfq_survives_pooled'] = bool(fee_survives)
    result['guardrails'] = {
        'synthetic_ask_roi_claims': ('none; no ROI/EDGE claim; NBA primary fit uses translated_main_fair 90%+ '
                                     'zero-vig proxy for calibration shape only; real-vig consensus_main sensitivity '
                                     'reported separately; Dec 2026 test uses real Kalshi asks (price_source kalshi_ask).'),
        'maker_adverse_selection_sim': ('not triggered: no maker-priced ROI/EDGE claim; fee/RFQ is probability '
                                        'diagnostic only'),
        'et_slate_date_joins': ('test panel dates are ET slate dates from forward_legs/f3_panel; no UTC [:10] '
                                'slicing of box-score JSON'),
        'full_f3_coverage': ('multi-date Dec-2026 panels: forward_legs Dec 1-16 NCAAB 16 dates / NBA 15 dates, '
                             'f3_panel and ncaab_legs cross-check included; not single-date real_kalshi_combos alone'),
        'nov28_29_excluded': ('Dec 1-16 window excludes 2026-11-28/29; training seasons 2024-25/2025-26 predate '
                              'the blackout'),
        'databases_read_only': 'only data/odds_hist.db opened with file:...?mode=ro for a coverage probe; no writes',
        'raw_prediction_dumps_written': False,
        'disk_hygiene': 'no raw prediction CSV/parquet dumps created; only script, compact JSON and report remain',
        'live_systems': 'no recorder/refresh loop/watchdog/port 8787/live model/process touched; no bets; no git action',
    }

    if calib_pass and fee_survives:
        verdict = 'DEPLOYABLE FIX'
        detail = 'Prior shift passes Brier/ECE gate in both sports with CI excluding zero and survives fee/RFQ.'
    elif calib_pass and not fee_survives:
        verdict = 'DEPLOYABLE FIX'
        detail = ('Prior shift is the best calibrator in both sports (lower Brier and ECE than raw ask, '
                  'isotonic and Platt, date-clustered 95% CI excludes zero vs raw ask, BH/Holm pass); '
                  'it is a probability-calibration fix only. No fee/RFQ survival, so no EDGE and no ROI claim.')
    else:
        # distinguish NO EDGE vs INCONCLUSIVE
        any_prior_better_brier = any(
            model_results[sp]['models']['prior_shift']['brier'] <
            model_results[sp]['models']['raw_ask']['brier'] for sp in SPORTS)
        any_ci_excludes = any(
            model_results[sp]['models']['prior_shift']['vs_raw_brier']['ci95'][0] > 0 for sp in SPORTS)
        if any_prior_better_brier and any_ci_excludes:
            verdict = 'INCONCLUSIVE'
            detail = ('Prior shift improves at least one sport with CI excluding zero, but fails the strict '
                      'both-sport Brier+ECE+CI+multiplicity gate; no fee/RFQ survival.')
        else:
            verdict = 'NO EDGE'
            detail = ('Prior shift fails the two-sport Brier/ECE/CI/multiplicity gate '
                      '(or no CI excludes zero vs raw ask); no fee/RFQ survival.')
    result['verdict'] = verdict
    result['verdict_detail'] = detail

    with open(OUT_JSON, 'w') as fh:
        json.dump(result, fh, indent=1, default=float)

    # concise stdout summary
    print('wrote', OUT_JSON)
    print('coverage test ask>=.90:',
          {sp: (result['coverage']['test_dec1_16_real_kalshi_ask_ge_090'][sp]['rows'],
                result['coverage']['test_dec1_16_real_kalshi_ask_ge_090'][sp]['dates'])
           for sp in SPORTS})
    for sp in SPORTS:
        print('\n', sp, 'fits: w=%.4f platt=%s base=%.4f' % (
            result['fits'][sp]['prior_shift_w'],
            {k: round(v, 4) for k, v in result['fits'][sp]['platt'].items()},
            result['fits'][sp]['base_rate']['sport']))
        for m in MODELS:
            md = model_results[sp]['models'][m]
            line = '  %-12s Brier=%.6f ECE=%.6f LL=%.6f meanp=%.4f' % (
                m, md['brier'], md['ece'], md['logloss'], md['mean_p'])
            if m in CALIBRATORS:
                line += '  dBrier=%+.6f CI[%+.6f,%+.6f] p2=%.4f | dECE=%+.6f CI[%+.6f,%+.6f] p2=%.4f' % (
                    md['vs_raw_brier']['point'], *md['vs_raw_brier']['ci95'],
                    md['vs_raw_brier']['p_two_sided'],
                    md['vs_raw_ece']['point'], *md['vs_raw_ece']['ci95'],
                    md['vs_raw_ece']['p_two_sided'])
            print(line)
        jp = model_results[sp]['joint_products']['pooled']
        print('  joint pooled:', {m: {'pred': round(jp[m]['mean_pred_joint'], 4),
                                      'hit': round(jp[m]['empirical_all_hit'], 4),
                                      'brier': round(jp[m]['joint_brier'], 5)}
                                  for m in MODELS})
    print('\npooled:')
    for m in MODELS:
        md = result['pooled']['models'][m]
        print('  %-12s Brier=%.6f ECE=%.6f LL=%.6f' % (m, md['brier'], md['ece'], md['logloss']))
    print('verdict', verdict)
    print('detail', detail)
    print('pass checks', json.dumps(print_calib, default=bool))


if __name__ == '__main__':
    main()
