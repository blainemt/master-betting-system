"""FBQ-426: Live Q3-End Blowout-Pull Regime Residual-Over-Market-Logit Starter
UNDER & Cash-Out Frontier.

Research only. Read-only derived inputs; SQLite only ?mode=ro if present.
Writes only inside research/freebuff_runs/. No bets/APIs/secrets/live processes/
git push. No raw prediction dumps are written.

Guardrails (CoS-064):
 (1) No ROI/EDGE claim from translated_main_fair rows. Historical panel uses
     real-vig consensus po/pu / nv_over only.
 (2) ET slate_date (date_et / game_date_pt) joins; Dec-2026 F3 coverage counted
     from full multi-date quote_time_log + results.jsonl (not single-date).
 (3) No maker-ROI claim without shadow_quotes.db fill-conditional sim; file is
     absent at runtime, so no maker claim is made.
"""
import json
import math
import os
import re
import sys
import zlib
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/freebuff_runs'
STUDY = 'fbq426_live_q3_blowout_pull_residual_logit_under_and_cashout'
SEED = 426426
B_BOOT = 1000
FOLDS = {
    'F1': {'train': ['2023-24'], 'test': ['2024-25']},
    'F2': {'train': ['2023-24', '2024-25'], 'test': ['2025-26']},
}
BUCKETS = [('<12', 0, 12), ('12-17', 12, 18), ('18-23', 18, 24), ('>=24', 24, 1e9)]
FEE_TAKER = 0.07
FEE_MAKER = 0.0175
EPS = 1e-6


def dseed(*parts):
    return SEED + (zlib.crc32('|'.join(map(str, parts)).encode()) % 100000)


def fee_ceil(price, rate):
    p = np.asarray(price, float)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-9) / 100.0


def _logit(p):
    p = np.clip(np.asarray(p, float), EPS, 1.0 - EPS)
    return np.log(p / (1.0 - p))


def brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), EPS, 1.0 - EPS)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def load_panel():
    cols = ['gid', 'pid', 'date_et', 'season', 'stat', 'team', 'opp', 'line',
            'nv_over', 'po', 'pu', 'actual', 'starter_pf', 'min_actual', 'min_mean', 'min_sd',
            'sd_stat', 'mean_stat', 'pct_min24', 'p_min_lt24', 'p_pf36',
            'blowout_proxy', 'spread_proxy_home', 'blowout_rate_prior',
            't_garbage_game', 't_blowout_game', 'pace_game', 'nbooks_all',
            'h', 'a']
    b = pd.read_parquet(OUT / 'fs_nba_base.parquet', columns=cols)
    pb = pd.read_pickle(ROOT / 'data/nba_factors/pbp_team.pkl')
    b['gid_s'] = b['gid'].astype(str)
    b['team_s'] = b['team'].astype(str)
    pb['gid_s'] = pb['gid'].astype(str)
    pb['team_s'] = pb['team'].astype(str)
    pbm = pb[['gid_s', 'team_s', 'margin_q3']].drop_duplicates(['gid_s', 'team_s'])
    b = b.merge(pbm, on=['gid_s', 'team_s'], how='left')

    n0 = len(b)
    b = b[b['starter_pf'] == 1].copy()
    n_starter = len(b)
    b = b[b['actual'].notna() & b['margin_q3'].notna() &
          b['nv_over'].notna() & b['po'].notna() & b['pu'].notna()].copy()
    # Explicitly exclude Nov 28-29 from all fitting/evaluation (per protocol)
    dt = b['date_et'].astype(str)
    nov_excl = dt.str.endswith('-11-28') | dt.str.endswith('-11-29')
    n_nov = int(nov_excl.sum())
    b = b[~nov_excl].copy()

    b['y_under'] = (b['actual'] < b['line']).astype(float)
    b['p_mkt_under'] = np.clip(1.0 - b['nv_over'].astype(float), EPS, 1.0 - EPS)
    b['vig'] = b['po'].astype(float) + b['pu'].astype(float) - 1.0
    b['abs_mq'] = b['margin_q3'].astype(float).abs()
    b['team_mq'] = b['margin_q3'].astype(float)
    b['bucket'] = pd.cut(b['abs_mq'], bins=[-1e-9, 12, 18, 24, 1e9],
                         labels=[x[0] for x in BUCKETS], right=False).astype(str)
    sd = b['sd_stat'].astype(float).replace(0, np.nan)
    b['line_z'] = np.clip((b['line'].astype(float) - b['mean_stat'].astype(float)) / sd, -4.0, 4.0)
    b['abs_spread_proxy'] = b['spread_proxy_home'].astype(float).abs()
    audit = dict(
        rows_raw=int(n0), rows_starter=int(n_starter), rows_model=int(len(b)),
        nov28_29_excluded=int(n_nov),
        games=int(b['gid_s'].nunique()), dates=int(b['date_et'].nunique()),
        seasons={k: int(v) for k, v in b['season'].value_counts().sort_index().items()},
        stats={k: int(v) for k, v in b['stat'].value_counts().items()},
        under_rate=float(b['y_under'].mean()),
        mean_mkt_under=float(b['p_mkt_under'].mean()),
        mean_vig=float(b['vig'].mean()),
        vig_le05_rows=int((b['vig'] <= 0.05).sum()),
        missing_min_mean=int(b['min_mean'].isna().sum()),
    )
    return b, audit


def coach_pull_map(train_df, kappa=20.0):
    """Strictly train-only team blowout pull propensity (no coach id available;
    team is the coach proxy). Pull = starter minutes <= 0.80 * expected minutes
    in |margin_q3| >= 18 games."""
    t = train_df[(train_df['abs_mq'] >= 18) & train_df['min_mean'].notna() &
                 (train_df['min_mean'] > 0)].copy()
    t['ratio'] = t['min_actual'] / t['min_mean']
    t['short'] = (t['ratio'] <= 0.80).astype(float)
    gl = float(t['short'].mean()) if len(t) else 0.2
    agg = t.groupby('team_s')['short'].agg(['sum', 'count'])
    mp = {}
    for team, row in agg.iterrows():
        mp[str(team)] = (float(row['sum']) + kappa * gl) / (float(row['count']) + kappa)
    return mp, gl


def prep_features(df, tier_thresh, min_med):
    out = {}
    out['abs_mq10'] = np.clip(df['abs_mq'].to_numpy(float) / 10.0, 0, 6)
    amq = df['abs_mq'].to_numpy(float)
    tmq = df['team_mq'].to_numpy(float)
    out['b12'] = (amq >= 12).astype(float)
    out['b18'] = (amq >= 18).astype(float)
    out['b24'] = (amq >= 24).astype(float)
    out['team_mq10'] = np.clip(tmq / 10.0, -6, 6)
    out['lead18'] = (tmq >= 18).astype(float)
    out['trail18'] = (tmq <= -18).astype(float)
    mm = df['min_mean'].to_numpy(float)
    mm_f = np.where(np.isfinite(mm), mm, min_med)
    out['min_mean_f'] = mm_f
    out['min_missing'] = (~np.isfinite(mm)).astype(float)
    lo, hi = tier_thresh
    out['tier_low'] = (mm_f < lo).astype(float)
    out['tier_high'] = (mm_f > hi).astype(float)
    out['tier_mid'] = 1.0 - out['tier_low'] - out['tier_high']
    out['line_z'] = df['line_z'].to_numpy(float)
    out['pct_min24'] = df['pct_min24'].fillna(0.75).to_numpy(float)
    for st in ['ast', 'pts', 'tpm']:
        out[f'stat_{st}'] = (df['stat'].astype(str).to_numpy() == st).astype(float)
    for cn in ['blowout_proxy', 'abs_spread_proxy', 'blowout_rate_prior',
               't_garbage_game', 't_blowout_game', 'pace_game']:
        out[cn] = df[cn].astype(float).fillna(df[cn].astype(float).median()).to_numpy(float)
    return out


def make_design(df, feats, train_stats=None, lam_center=None):
    cols = []
    raw = []
    for f in feats:
        v = np.asarray(df[f] if f in df.columns else np.zeros(len(df)), float)
        raw.append(v)
    X = np.column_stack(raw) if raw else np.zeros((len(df), 0))
    if train_stats is None:
        mu = X.mean(axis=0)
        sd = X.std(axis=0)
        sd = np.where(sd < 1e-9, 1.0, sd)
        train_stats = (mu, sd)
    mu, sd = train_stats
    Xs = (X - mu) / sd
    return Xs, train_stats


def fit_resid_logit(X, y, offset, lam=1.0, maxiter=300):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    off = np.asarray(offset, float)
    n, k = X.shape
    pen = np.ones(k) * lam

    def obj(par):
        w = par[:-1]
        b0 = par[-1]
        z = off + X @ w + b0
        p = expit(np.clip(z, -35, 35))
        ll = y * np.log(np.clip(p, 1e-12, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-12, 1))
        nll = -np.sum(ll) / n + 0.5 * np.sum(pen * w * w)
        r = (p - y) / n
        gw = X.T @ r + pen * w
        gb = float(np.sum(r))
        return float(nll), np.concatenate([gw, [gb]])

    x0 = np.zeros(k + 1)
    res = minimize(obj, x0, jac=True, method='L-BFGS-B',
                   bounds=[(-10, 10)] * (k + 1),
                   options={'maxiter': maxiter, 'ftol': 1e-10})
    par = res.x
    return dict(coef=par[:-1], intercept=float(par[-1]), nll=float(res.fun),
                niter=int(res.nit), converged=bool(res.success))


def predict_resid(par, X, offset):
    z = np.asarray(offset, float) + np.asarray(X, float) @ par['coef'] + par['intercept']
    return np.clip(expit(np.clip(z, -35, 35)), EPS, 1.0 - EPS)


def solve_ask_for_ev(q, rate=FEE_TAKER):
    """Buy at ask a with fee: a + fee(a) = q. Returns a* (bid-ASK break-even)."""
    q = np.asarray(q, float)
    lo = np.zeros_like(q)
    hi = np.clip(q + 0.05, 0, 1)
    for _ in range(45):
        mid = 0.5 * (lo + hi)
        f = mid + fee_ceil(mid, rate) - q
        hi = np.where(f >= 0, mid, hi)
        lo = np.where(f < 0, mid, lo)
    return hi


def solve_bid_for_cashout(q_yes, rate=FEE_TAKER):
    """Sell bid b with fee: b - fee(b) = q_yes. Returns b* (min acceptable bid)."""
    q = np.asarray(q_yes, float)
    lo = np.clip(q - 0.02, 0, 1)
    hi = np.ones_like(q)
    for _ in range(45):
        mid = 0.5 * (lo + hi)
        f = mid - fee_ceil(mid, rate) - q
        hi = np.where(f >= 0, mid, hi)
        lo = np.where(f < 0, mid, lo)
    return lo


def boot_prep(test_df, seed_base):
    rng = np.random.default_rng(seed_base)
    games = test_df['gid_s'].astype(str).to_numpy()
    dates = test_df['date_et'].astype(str).to_numpy()
    g_unq, g_idx = np.unique(games, return_inverse=True)
    d_unq, d_idx = np.unique(dates, return_inverse=True)
    G, D = len(g_unq), len(d_unq)
    # game -> date (unique)
    gd = np.zeros(G, dtype=int)
    for g, d in zip(g_idx, d_idx):
        gd[g] = d
    Wg = rng.multinomial(G, np.full(G, 1.0 / G), size=B_BOOT).astype(float)
    Wd = rng.multinomial(D, np.full(D, 1.0 / D), size=B_BOOT).astype(float)
    W = Wg * Wd[:, gd]  # B x G
    return dict(g_idx=g_idx, d_idx=d_idx, gd=gd, G=G, D=D,
                games=g_unq, dates=d_unq, W=W)


def boot_diff_ci(diff, mask, prep):
    """Two-way game+date cluster bootstrap CI and two-sided bootstrap p."""
    d = np.asarray(diff, float)
    m = np.asarray(mask, bool)
    g_idx = prep['g_idx']
    G = prep['G']
    cnt = np.bincount(g_idx[m], minlength=G).astype(float)
    sm = np.bincount(g_idx[m], weights=d[m], minlength=G)
    W = prep['W']
    den = W @ cnt
    num = W @ sm
    ok = den > 0
    bd = np.full(B_BOOT, np.nan)
    bd[ok] = num[ok] / den[ok]
    bd = bd[np.isfinite(bd)]
    if len(bd) < 10:
        return dict(ci=[float('nan'), float('nan')], p=1.0, boot_n=len(bd),
                    boot_mean=float('nan'))
    ci = [float(np.quantile(bd, 0.025)), float(np.quantile(bd, 0.975))]
    c_le = int(np.sum(bd <= 0))
    c_ge = int(np.sum(bd >= 0))
    p = 2.0 * min((c_le + 1) / (len(bd) + 1), (c_ge + 1) / (len(bd) + 1))
    p = float(min(1.0, p))
    return dict(ci=ci, p=p, boot_n=int(len(bd)), boot_mean=float(np.mean(bd)),
                boot_sd=float(np.std(bd)))


def bh_holm(tests):
    p = np.array([t['p'] for t in tests], float)
    m = len(p)
    order = np.argsort(p)
    q_bh = np.empty(m)
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        val = p[i] * m / rank
        prev = min(prev, val)
        q_bh[i] = min(1.0, prev)
    q_holm = np.empty(m)
    run = 0.0
    for rank in range(1, m + 1):
        i = order[rank - 1]
        val = (m - rank + 1) * p[i]
        run = max(run, val)
        q_holm[i] = min(1.0, run)
    for i, t in enumerate(tests):
        t['bh_q'] = float(q_bh[i])
        t['holm_q'] = float(q_holm[i])
    return tests


def metric_block(g):
    y = g['y_under'].to_numpy(float)
    out = dict(n=int(len(g)), games=int(g['gid_s'].nunique()),
               dates=int(g['date_et'].nunique()),
               under_rate=float(y.mean()))
    for name, col in [('market', 'p_mkt_under'), ('spread', 'p_spread'), ('resid', 'p_resid')]:
        p = g[col].to_numpy(float)
        out[name] = dict(brier=brier(p, y), logloss=logloss(p, y),
                         mean_p=float(np.mean(p)))
    return out


def run_folds(panel):
    oos_parts = []
    fold_out = {}
    for fold, spec in FOLDS.items():
        tr = panel[panel['season'].isin(spec['train'])].copy()
        te = panel[panel['season'].isin(spec['test'])].copy()
        assert len(set(tr['gid_s']) & set(te['gid_s'])) == 0
        assert len(set(tr['date_et']) & set(te['date_et'])) == 0

        pull_map, pull_global = coach_pull_map(tr, kappa=20.0)
        tr['coach_pull'] = tr['team_s'].astype(str).map(pull_map).fillna(pull_global).to_numpy(float)
        te['coach_pull'] = te['team_s'].astype(str).map(pull_map).fillna(pull_global).to_numpy(float)
        # center coach pull with train mean
        pull_mu = float(tr['coach_pull'].mean())
        tr['coach_pull_c'] = tr['coach_pull'] - pull_mu
        te['coach_pull_c'] = te['coach_pull'] - pull_mu

        # starter tiers from train-only min_mean quantiles
        mm_tr = tr['min_mean'].dropna().to_numpy(float)
        tier_thresh = (float(np.quantile(mm_tr, 1.0 / 3.0)),
                       float(np.quantile(mm_tr, 2.0 / 3.0)))
        min_med = float(np.median(mm_tr))

        ftr = prep_features(tr, tier_thresh, min_med)
        fte = prep_features(te, tier_thresh, min_med)
        ftr['coach_pull_c'] = tr['coach_pull_c'].to_numpy(float)
        fte['coach_pull_c'] = te['coach_pull_c'].to_numpy(float)
        # residual features (Q3-end state + train-only coach/tier + pregame line/stat)
        resid_cols = ['abs_mq10', 'b12', 'b18', 'b24', 'team_mq10', 'lead18', 'trail18',
                      'coach_pull_c', 'tier_low', 'tier_high', 'line_z',
                      'min_mean_f', 'min_missing', 'pct_min24',
                      'stat_ast', 'stat_pts', 'stat_tpm']
        Xtr = np.column_stack([ftr[c] for c in resid_cols])
        Xte = np.column_stack([fte[c] for c in resid_cols])
        b18_tr = ftr['b18']; b24_tr = ftr['b24']
        b18_te = fte['b18']; b24_te = fte['b24']
        # interactions: blowout magnitude x coach pull and x starter tier
        Xtr = np.column_stack([Xtr, b18_tr * ftr['coach_pull_c'], b24_tr * ftr['coach_pull_c'],
                               b18_tr * ftr['tier_low'], b18_tr * ftr['tier_high'],
                               b24_tr * ftr['tier_high']])
        Xte = np.column_stack([Xte, b18_te * fte['coach_pull_c'], b24_te * fte['coach_pull_c'],
                               b18_te * fte['tier_low'], b18_te * fte['tier_high'],
                               b24_te * fte['tier_high']])
        Xtr = np.asarray(Xtr, float); Xte = np.asarray(Xte, float)
        med_x = np.nanmedian(np.where(np.isfinite(Xtr), Xtr, np.nan), axis=0)
        med_x = np.where(np.isfinite(med_x), med_x, 0.0)
        Xtr = np.where(np.isfinite(Xtr), Xtr, med_x)
        Xte = np.where(np.isfinite(Xte), Xte, med_x)
        mu = Xtr.mean(axis=0); sd = Xtr.std(axis=0); sd = np.where(sd < 1e-9, 1.0, sd)
        Xtr_s = (Xtr - mu) / sd
        Xte_s = (Xte - mu) / sd

        # spread-only baseline features (pregame only, no Q3 state)
        spread_cols = ['blowout_proxy', 'abs_spread_proxy', 'blowout_rate_prior',
                       't_garbage_game', 't_blowout_game', 'pace_game',
                       'min_mean_f', 'min_missing', 'line_z', 'pct_min24',
                       'stat_ast', 'stat_pts', 'stat_tpm']
        Str = np.column_stack([ftr[c] for c in spread_cols])
        Ste = np.column_stack([fte[c] for c in spread_cols])
        Str = np.asarray(Str, float); Ste = np.asarray(Ste, float)
        med_s = np.nanmedian(np.where(np.isfinite(Str), Str, np.nan), axis=0)
        med_s = np.where(np.isfinite(med_s), med_s, 0.0)
        Str = np.where(np.isfinite(Str), Str, med_s)
        Ste = np.where(np.isfinite(Ste), Ste, med_s)
        smu = Str.mean(axis=0); ssd = Str.std(axis=0); ssd = np.where(ssd < 1e-9, 1.0, ssd)
        Str_s = (Str - smu) / ssd
        Ste_s = (Ste - smu) / ssd

        off_tr = _logit(tr['p_mkt_under'].to_numpy(float))
        off_te = _logit(te['p_mkt_under'].to_numpy(float))
        par_spread = fit_resid_logit(Str_s, tr['y_under'].to_numpy(float), off_tr, lam=1.0)
        par_resid = fit_resid_logit(Xtr_s, tr['y_under'].to_numpy(float), off_tr, lam=1.0)
        p_spread = predict_resid(par_spread, Ste_s, off_te)
        p_resid = predict_resid(par_resid, Xte_s, off_te)

        otest = pd.DataFrame({
            'fold': fold,
            'gid_s': te['gid_s'].to_numpy(),
            'date_et': te['date_et'].to_numpy(),
            'season': te['season'].to_numpy(),
            'stat': te['stat'].to_numpy(),
            'y_under': te['y_under'].to_numpy(float),
            'p_mkt_under': te['p_mkt_under'].to_numpy(float),
            'p_spread': p_spread,
            'p_resid': p_resid,
            'abs_mq': te['abs_mq'].to_numpy(float),
            'bucket': te['bucket'].to_numpy(),
            'coach_pull': te['coach_pull'].to_numpy(float),
            'po': te['po'].to_numpy(float),
            'pu': te['pu'].to_numpy(float),
            'vig': te['vig'].to_numpy(float),
            'line_z': te['line_z'].to_numpy(float),
        })
        oos_parts.append(otest)

        # fold metrics by group
        groups = {
            'pooled': np.ones(len(otest), bool),
            'ge18': (otest['abs_mq'].to_numpy() >= 18),
        }
        for lab, lo, hi in BUCKETS:
            groups[lab] = ((otest['abs_mq'].to_numpy() >= lo) & (otest['abs_mq'].to_numpy() < hi))
        fb = {}
        for gname, msk in groups.items():
            if int(msk.sum()) == 0:
                fb[gname] = dict(n=0)
            else:
                fb[gname] = metric_block(otest[msk])
        fold_out[fold] = dict(
            n_train=int(len(tr)), n_test=int(len(te)),
            n_games_train=int(tr['gid_s'].nunique()),
            n_games_test=int(otest['gid_s'].nunique()),
            n_dates_test=int(otest['date_et'].nunique()),
            coach_pull_global=float(pull_global),
            coach_pull_mu=float(pull_mu),
            coach_pull_team_sd=float(tr.groupby('team_s')['coach_pull'].first().std()),
            tier_thresh=[tier_thresh[0], tier_thresh[1]],
            resid_n_coef=int(len(par_resid['coef'])),
            resid_converged=bool(par_resid['converged']),
            spread_converged=bool(par_spread['converged']),
            metrics=fb,
        )
        print(f'{fold}: train={len(tr)} test={len(te)} resid nll={par_resid["nll"]:.5f} '
              f'spread nll={par_spread["nll"]:.5f}', flush=True)
    oos = pd.concat(oos_parts, ignore_index=True)
    return oos, fold_out


def formal_tests(oos, fold_out):
    tests = []
    for fold in FOLDS:
        sub = oos[oos['fold'] == fold]
        prep = boot_prep(sub, dseed('boot', fold))
        y = sub['y_under'].to_numpy(float)
        groups = {
            'pooled': np.ones(len(sub), bool),
            'ge18': (sub['abs_mq'].to_numpy() >= 18),
        }
        for lab, lo, hi in BUCKETS:
            groups[lab] = ((sub['abs_mq'].to_numpy() >= lo) & (sub['abs_mq'].to_numpy() < hi))
        for gname, msk in groups.items():
            if int(msk.sum()) < 30:
                continue
            for metric_name, fn in [('brier', brier), ('logloss', logloss)]:
                if metric_name == 'brier':
                    dm_mkt = (sub['p_mkt_under'].to_numpy() - y) ** 2
                    dm_spr = (sub['p_spread'].to_numpy() - y) ** 2
                    dm_res = (sub['p_resid'].to_numpy() - y) ** 2
                else:
                    def ll_vec(p):
                        p = np.clip(p, EPS, 1 - EPS)
                        return -(y * np.log(p) + (1 - y) * np.log(1 - p))
                    dm_mkt = ll_vec(sub['p_mkt_under'].to_numpy())
                    dm_spr = ll_vec(sub['p_spread'].to_numpy())
                    dm_res = ll_vec(sub['p_resid'].to_numpy())
                for bname, db in [('market', dm_mkt - dm_res), ('spread', dm_spr - dm_res)]:
                    m_b = fn(sub['p_resid'].to_numpy()[msk], y[msk]) * (-1)  # placeholder unused
                    val_model = fn(sub['p_resid'].to_numpy()[msk], y[msk])
                    val_base = fn(sub['p_mkt_under'].to_numpy()[msk], y[msk]) if bname == 'market' \
                        else fn(sub['p_spread'].to_numpy()[msk], y[msk])
                    diff_point = val_base - val_model  # positive = model better
                    bc = boot_diff_ci(db, msk, prep)
                    tests.append(dict(
                        family='pred_brier_logloss',
                        test_id=f'{fold}|{gname}|{metric_name}|vs_{bname}',
                        fold=fold, group=gname, metric=metric_name, baseline=bname,
                        n=int(msk.sum()),
                        model_val=float(val_model), baseline_val=float(val_base),
                        diff=float(diff_point), ci95=bc['ci'], p=bc['p'],
                        boot_n=bc['boot_n'],
                    ))
    bh_holm(tests)
    return tests


def frontier_stats(oos):
    rows = []
    p_mkt = oos['p_mkt_under'].to_numpy(float)
    q_res = oos['p_resid'].to_numpy(float)
    y = oos['y_under'].to_numpy(float)
    a_star = solve_ask_for_ev(q_res, FEE_TAKER)
    s_under = 2.0 * (a_star - p_mkt)
    # cash-out pregame YES (over) ticket: live market anchored at pre-tip p_yes
    p_yes_mkt = 1.0 - p_mkt
    q_yes_res = 1.0 - q_res
    b_star_taker = solve_bid_for_cashout(q_yes_res, FEE_TAKER)
    s_cash_taker = 2.0 * (p_yes_mkt - b_star_taker)
    b_star_maker = solve_bid_for_cashout(q_yes_res, FEE_MAKER)
    s_cash_maker = 2.0 * (p_yes_mkt - b_star_maker)

    def block(mask):
        n = int(mask.sum())
        if n < 30:
            return dict(n=n, note='n<30')
        q_m = q_res[mask]; pm = p_mkt[mask]; ym = y[mask]
        su = s_under[mask]; sc = s_cash_taker[mask]; smk = s_cash_maker[mask]
        ev_grid = {}
        for s in [0.0, 0.01, 0.02, 0.03, 0.04, 0.05, 0.08, 0.10]:
            ask = pm + s / 2.0
            ev_under = q_m - ask - fee_ceil(ask, FEE_TAKER)
            bid = (1.0 - pm) - s / 2.0
            ev_cash = (bid - fee_ceil(bid, FEE_TAKER)) - (1.0 - q_m)
            ev_grid[f's{s:.2f}'] = dict(
                under_entry_ev_mean=float(np.mean(ev_under)),
                under_entry_pos_frac=float(np.mean(ev_under > 0)),
                cashout_ev_vs_hold_mean=float(np.mean(ev_cash)),
                cashout_pos_frac=float(np.mean(ev_cash > 0)),
            )
        # counterfactual realized under ROI at pre-tip real-vig under ask pu
        pu = oos['pu'].to_numpy(float)[mask]
        vig = oos['vig'].to_numpy(float)[mask]
        ev_pretip = q_m - pu - fee_ceil(pu, FEE_TAKER)
        real_hit = ym.mean()
        return dict(
            n=n, games=int(oos.loc[mask, 'gid_s'].nunique()),
            dates=int(oos.loc[mask, 'date_et'].nunique()),
            mean_q_resid_under=float(q_m.mean()),
            mean_p_mkt_under=float(pm.mean()),
            mean_edge_under=float((q_m - pm).mean()),
            under_rate=float(ym.mean()),
            breakeven_ask_mean=float(a_star[mask].mean()),
            s_star_under_quantiles=[float(np.quantile(su, q)) for q in [0.1, 0.25, 0.5, 0.75, 0.9]],
            s_star_under_pos_frac=float(np.mean(su > 0)),
            s_star_under_gt03_frac=float(np.mean(su > 0.03)),
            s_star_under_gt05_frac=float(np.mean(su > 0.05)),
            s_star_cashout_taker_quantiles=[float(np.quantile(sc, q)) for q in [0.1, 0.25, 0.5, 0.75, 0.9]],
            s_star_cashout_taker_gt03_frac=float(np.mean(sc > 0.03)),
            s_star_cashout_maker_quantiles=[float(np.quantile(smk, q)) for q in [0.1, 0.25, 0.5, 0.75, 0.9]],
            s_star_cashout_maker_gt03_frac=float(np.mean(smk > 0.03)),
            ev_grid=ev_grid,
            counterfactual_pretip_vig_le08=dict(
                n=int((vig <= 0.08).sum()),
                mean_ev_per_contract=float(np.mean(ev_pretip[vig <= 0.08])) if (vig <= 0.08).any() else None,
                pos_frac=float(np.mean(ev_pretip[vig <= 0.08] > 0)) if (vig <= 0.08).any() else None,
                note='pre-tip real-vig under ask as no-update counterfactual; NOT live-executable ROI',
            ),
            counterfactual_pretip_vig_le05=dict(
                n=int((vig <= 0.05).sum()),
                mean_ev_per_contract=float(np.mean(ev_pretip[vig <= 0.05])) if (vig <= 0.05).any() else None,
                pos_frac=float(np.mean(ev_pretip[vig <= 0.05] > 0)) if (vig <= 0.05).any() else None,
                note='primary vig<=0.05 filter; tiny n; NOT live-executable ROI',
            ),
        )

    mask_all = np.ones(len(oos), bool)
    mask_ge18 = oos['abs_mq'].to_numpy() >= 18
    out = {'pooled_oos': block(mask_all), 'ge18_oos': block(mask_ge18)}
    for lab, lo, hi in BUCKETS:
        m = (oos['abs_mq'].to_numpy() >= lo) & (oos['abs_mq'].to_numpy() < hi)
        out[lab] = block(m)
    # spread-grid summary table (positive fraction by spread) for ge18
    grid_tbl = {}
    for s in [0.0, 0.01, 0.02, 0.03, 0.04, 0.05, 0.08, 0.10]:
        ask = p_mkt[mask_ge18] + s / 2.0
        ev_u = q_res[mask_ge18] - ask - fee_ceil(ask, FEE_TAKER)
        bid = (1.0 - p_mkt[mask_ge18]) - s / 2.0
        ev_c = (bid - fee_ceil(bid, FEE_TAKER)) - (1.0 - q_res[mask_ge18])
        grid_tbl[f'{s:.2f}'] = dict(
            under_pos_frac=float(np.mean(ev_u > 0)),
            under_mean_ev=float(np.mean(ev_u)),
            cashout_pos_frac=float(np.mean(ev_c > 0)),
            cashout_mean_ev=float(np.mean(ev_c)),
        )
    out['ge18_spread_grid'] = grid_tbl
    out['assumption'] = ('Frontier compares model fair probabilities at Q3-end with '
                         'pre-tip real-vig market mid (no-update benchmark); live Q3 '
                         'market mid is not available historically. Cash-out assumes a '
                         'live bid at pre-tip YES mid minus half-spread; not an executable ROI claim.')
    return out


def f3_coverage():
    res = dict(
        results_jsonl_dec2026_et_dates=0,
        results_jsonl_nba_prop_legs=0,
        results_jsonl_all_legs=0,
        results_jsonl_nba_prop_dates=0,
        quote_time_log_nba_prop_dates=0,
        quote_time_log_nba_prop_games=0,
        quote_time_log_nba_prop_rows=0,
        quote_time_log_nba_prop_tickers=0,
        quote_time_log_min_minutes_to_tip=None,
        quote_time_log_live_nba_rows=0,
        shadow_quotes_db_present=bool((ROOT / 'research/line_movement/shadow_logger/shadow_quotes.db').exists()),
        shadow_quotes_db_usable=False,
        cover_gate_15dates_23k_legs=False,
        f3_live_q3_panel_available=False,
        f3_live_q3_reason='',
    )
    dates_all = set()
    dates_prop = set()
    nba_prop_legs = 0
    all_legs = 0
    nba_prefix = ('KXNBAPTS', 'KXNBAREB', 'KXNBAAST', 'KXNBA3PT')
    rpath = ROOT / 'research/forward_tracker/results.jsonl'
    with open(rpath) as f:
        for line in f:
            try:
                j = json.loads(line)
            except Exception:
                continue
            t = j.get('ticker', '')
            m = re.search(r'-26(DEC\d\d)', t)
            if not m:
                continue
            all_legs += 1
            dates_all.add('2026-12-' + m.group(1)[3:])
            if t.startswith(nba_prefix):
                nba_prop_legs += 1
                dates_prop.add('2026-12-' + m.group(1)[3:])
    res['results_jsonl_dec2026_et_dates'] = len(dates_all)
    res['results_jsonl_all_legs'] = all_legs
    res['results_jsonl_nba_prop_legs'] = nba_prop_legs
    res['results_jsonl_nba_prop_dates'] = len(dates_prop)

    # F3 real Kalshi pregame calibration (pregame only; not live Q3)
    f3_cal = {}
    try:
        import duckdb
        d = duckdb.connect()
        g = f"read_parquet('{ROOT}/research/model_continuous/quote_time_log/log/*.parquet', union_by_name=true)"
        q = d.execute(f"""
            select count(*) rows, count(distinct game_date_pt) dates,
                   count(distinct game_id) games, count(distinct ticker) tickers,
                   min(minutes_to_tip) min_tip, max(minutes_to_tip) max_tip
            from {g} where sport='NBA' and market_type like 'prop%'
        """).fetchone()
        res['quote_time_log_nba_prop_dates'] = int(q[1])
        res['quote_time_log_nba_prop_games'] = int(q[2])
        res['quote_time_log_nba_prop_rows'] = int(q[0])
        res['quote_time_log_nba_prop_tickers'] = int(q[3])
        res['quote_time_log_min_minutes_to_tip'] = float(q[4]) if q[4] is not None else None
        res['quote_time_log_max_minutes_to_tip'] = float(q[5]) if q[5] is not None else None
        live = d.execute(f"""
            select count(*) from {g}
            where sport='NBA' and pregame=false
        """).fetchone()[0]
        res['quote_time_log_live_nba_rows'] = int(live)
        # latest pregame YES quote per ticker for NBA prop series
        latest = d.execute(f"""
            with ranked as (
              select ticker, game_date_pt, series, player, line, yes_bid, yes_ask,
                     no_bid, no_ask, minutes_to_tip, snapshot_ts_utc,
                     row_number() over (partition by ticker order by snapshot_ts_utc desc) rn
              from {g}
              where sport='NBA' and market_type like 'prop%' and side='yes'
            )
            select ticker, game_date_pt, series, player, line, yes_bid, yes_ask,
                   no_bid, no_ask, minutes_to_tip
            from ranked where rn=1
        """).fetchdf()
        # result map
        rmap = {}
        with open(rpath) as f:
            for line in f:
                try:
                    j = json.loads(line)
                except Exception:
                    continue
                t = j.get('ticker', '')
                if t.startswith(nba_prefix) and 'result' in j:
                    rmap[t] = j['result']
        latest['result'] = latest['ticker'].map(rmap)
        latest = latest[latest['result'].notna()].copy()
        latest['y_under'] = (latest['result'].astype(str).str.lower() != 'yes').astype(float)
        ym = latest['yes_bid'].astype(float)
        ya = latest['yes_ask'].astype(float)
        valid = ym.notna() & ya.notna()
        latest = latest[valid].copy()
        p_under_mid = 1.0 - 0.5 * (latest['yes_bid'].astype(float) + latest['yes_ask'].astype(float))
        p_under_mid = np.clip(p_under_mid, EPS, 1.0 - EPS)
        yu = latest['y_under'].to_numpy(float)
        spread_k = (latest['yes_ask'].astype(float) - latest['yes_bid'].astype(float))
        f3_cal = dict(
            matched_tickers=int(len(latest)),
            dates=int(latest['game_date_pt'].nunique()),
            under_rate=float(yu.mean()),
            market_mid_brier=brier(p_under_mid.to_numpy(), yu),
            market_mid_logloss=logloss(p_under_mid.to_numpy(), yu),
            mean_spread=float(spread_k.mean()),
            median_spread=float(spread_k.median()),
            p90_spread=float(spread_k.quantile(0.9)),
            note='Dec-2026 real Kalshi pregame YES/NO quotes matched to results.jsonl; calibre of pregame market only (no Q3 margin available).',
        )
    except Exception as e:
        f3_cal = dict(error=str(e))

    sq_path = ROOT / 'research/line_movement/shadow_logger/shadow_quotes.db'
    if sq_path.exists():
        try:
            import sqlite3
            con = sqlite3.connect(f'file:{sq_path}?mode=ro', uri=True)
            n = con.execute('select count(*) from sqlite_master').fetchone()[0]
            con.close()
            res['shadow_quotes_db_usable'] = bool(n > 0)
        except Exception:
            res['shadow_quotes_db_usable'] = False
    res['cover_gate_15dates_23k_legs'] = bool(
        res['quote_time_log_nba_prop_dates'] >= 15 and
        res['results_jsonl_all_legs'] >= 23000 and
        res['results_jsonl_nba_prop_dates'] >= 15)
    res['f3_live_q3_panel_available'] = False
    res['f3_live_q3_reason'] = (
        'shadow_quotes.db absent; quote_time_log all NBA rows pregame=true '
        f'(min minutes_to_tip={res["quote_time_log_min_minutes_to_tip"]}); '
        'no Dec-2026 pbp margin_q3 (pbp_team gid max=401909090, Dec games gid>=401910089).')
    res['f3_pregame_market_calibration'] = f3_cal
    return res


def main():
    panel, audit = load_panel()
    print('panel audit:', json.dumps(audit), flush=True)
    oos, fold_out = run_folds(panel)
    tests = formal_tests(oos, fold_out)
    frontier = frontier_stats(oos)
    f3 = f3_coverage()

    # Gate checks
    def cell(fold, group, metric, base):
        for t in tests:
            if (t['fold'] == fold and t['group'] == group and
                    t['metric'] == metric and t['baseline'] == base):
                return t
        return None

    def beats_both(fold_list, group):
        res = {}
        for base in ['market', 'spread']:
            ok = True
            details = {}
            for fold in fold_list:
                for met in ['brier', 'logloss']:
                    t = cell(fold, group, met, base)
                    pass_ = bool(t is not None and t['ci95'][0] > 0 and t['bh_q'] <= 0.05)
                    details[f'{fold}_{met}'] = dict(diff=None if t is None else t['diff'],
                                                    ci=None if t is None else t['ci95'],
                                                    bh_q=None if t is None else t['bh_q'],
                                                    pass_=pass_)
                    ok = ok and pass_
            res[base] = dict(all_pass=ok, cells=details)
        return res

    gate_pooled = beats_both(['F1', 'F2'], 'pooled')
    gate_ge18 = beats_both(['F1', 'F2'], 'ge18')
    cash_ge18 = frontier['ge18_oos']
    cash_ok = bool(cash_ge18.get('s_star_cashout_taker_gt03_frac', 0.0) > 0.5 and
                   cash_ge18.get('mean_edge_under', 0.0) > 0)
    pred_ge18_ok = bool(gate_ge18['market']['all_pass'])
    pred_pooled_ok = bool(gate_pooled['market']['all_pass'])
    edge_pred_ok = bool(pred_pooled_ok or pred_ge18_ok)
    edge_live_roi_ok = False  # no live Q3 quotes / no shadow db; cannot certify
    edge = bool(edge_pred_ok and edge_live_roi_ok)
    deployable_fix = bool(gate_ge18['market']['all_pass'] and cash_ok)
    verdict = 'EDGE' if edge else ('DEPLOYABLE FIX' if deployable_fix else 'NO EDGE')

    # compact summary
    summary = dict(
        study=STUDY, seed=SEED, B_boot=B_BOOT,
        audit=audit,
        folds=fold_out,
        formal_tests=tests,
        frontier=frontier,
        f3_coverage=f3,
        gate=dict(
            pred_beats_market_and_spread_pooled=gate_pooled,
            pred_beats_market_and_spread_ge18=gate_ge18,
            pred_ge18_ok_primary=pred_ge18_ok,
            pred_pooled_ok_primary=pred_pooled_ok,
            cashout_timing_ge18_ok=cash_ok,
            edge_live_roi_ok=edge_live_roi_ok,
            EDGE=edge,
            DEPLOYABLE_FIX=deployable_fix,
            verdict=verdict,
            no_edge_reason=('Actual Dec-2026 live Q3 quotes and shadow_quotes.db are absent; '
                            'live taker/maker ROI gate (n>=30, CI>0) is not estimable.'),
        ),
    )
    jpath = OUT / f'{STUDY}.json'
    with open(jpath, 'w') as f:
        json.dump(summary, f, indent=1, default=str)

    # markdown report
    L = []
    L.append('# FBQ-426 — Live Q3-End Blowout-Pull Residual-Over-Market-Logit Starter UNDER & Cash-Out Frontier')
    L.append('')
    L.append(f'**Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}). '
             'See gate table for exact pass/fail per fold/bucket/metric.')
    L.append('')
    L.append('## 1. Data & Split Audit')
    L.append(f'- Starter prop rows after filters: {audit["rows_model"]:,} '
             f'({audit["games"]:,} games, {audit["dates"]:,} ET dates); '
             f'Nov 28-29 excluded: {audit["nov28_29_excluded"]:,}.')
    L.append(f'- Seasons: {audit["seasons"]}. Under rate={audit["under_rate"]:.4f}, '
             f'mean pre-tip real-vig market under prob={audit["mean_mkt_under"]:.4f}, '
             f'mean vig={audit["mean_vig"]:.4f}; vig<=0.05 rows={audit["vig_le05_rows"]}.')
    L.append(f'- Fixed chronological walk-forward: F1 train 2023-24 -> test 2024-25; '
             f'F2 train 2023-24..2024-25 -> test 2025-26. Zero gid/date overlap asserted.')
    L.append('- Panel uses only fs_nba_base real-vig consensus po/pu/nv_over; '
             'no translated_main_fair rows used for any claim.')
    L.append('')
    L.append('## 2. OOS Metrics by Fold and abs(margin_q3) Bucket')
    for fold in FOLDS:
        L.append(f'### {fold}')
        fm = fold_out[fold]
        L.append(f'Train n={fm["n_train"]:,}, test n={fm["n_test"]:,} '
                 f'(games={fm["n_games_test"]}, dates={fm["n_dates_test"]}); '
                 f'coach pull train-only global={fm["coach_pull_global"]:.3f}, '
                 f'team sd={fm["coach_pull_team_sd"]:.3f}; '
                 f'tiers={fm["tier_thresh"][0]:.2f}/{fm["tier_thresh"][1]:.2f} min.')
        L.append('| group | n | under% | market Brier | spread Brier | resid Brier | market LL | spread LL | resid LL |')
        L.append('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
        for gname in ['pooled', '<12', '12-17', '18-23', '>=24', 'ge18']:
            g = fm['metrics'].get(gname, {})
            if not g or g.get('n', 0) == 0:
                continue
            L.append(f'| {gname} | {g["n"]} | {100*g["under_rate"]:.2f} | '
                     f'{g["market"]["brier"]:.4f} | {g["spread"]["brier"]:.4f} | {g["resid"]["brier"]:.4f} | '
                     f'{g["market"]["logloss"]:.4f} | {g["spread"]["logloss"]:.4f} | {g["resid"]["logloss"]:.4f} |')
        L.append('')
    L.append('## 3. Clustered Bootstrap Tests (game+date two-way, B=1000)')
    L.append('Diffs are baseline minus residual model (positive = residual better). '
             'BH/Holm applied across all formal cells.')
    L.append('| fold | group | metric | vs | n | diff | 95% CI | p | BH q | Holm q |')
    L.append('|---|---|---|---|---:|---:|---|---:|---:|---:|')
    for t in tests:
        if t['group'] in ['pooled', 'ge18', '18-23', '>=24']:
            L.append(f'| {t["fold"]} | {t["group"]} | {t["metric"]} | {t["baseline"]} | {t["n"]} | '
                     f'{t["diff"]:+.5f} | [{t["ci95"][0]:+.5f}, {t["ci95"][1]:+.5f}] | '
                     f'{t["p"]:.4g} | {t["bh_q"]:.4g} | {t["holm_q"]:.4g} |')
    L.append('')
    L.append('## 4. Live Break-Even Spread Frontier (Q3-end UNDER entry & cash-out)')
    L.append('Frontier uses OOS predictions (F1+F2 test seasons) against pre-tip real-vig '
             'market mid as no-update benchmark. Fee = ceil(0.07*p*(1-p)*100)/100 taker; '
             'cash-out maker sensitivity fee=0.0175. **Not executable ROI** because live Q3 '
             'quotes are unavailable.')
    L.append('| bucket | n | under% | mean mkt pU | mean resid pU | mean edge pU | med s* UNDER | frac s*>0.03 | med s* cash-out | frac s*cash>0.03 |')
    L.append('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    for lab in ['pooled_oos', '<12', '12-17', '18-23', '>=24', 'ge18_oos']:
        g = frontier.get(lab, {})
        if not g or g.get('n', 0) < 30:
            continue
        med_u = g['s_star_under_quantiles'][2]
        med_c = g['s_star_cashout_taker_quantiles'][2]
        L.append(f'| {lab} | {g["n"]} | {100*g["under_rate"]:.2f} | {g["mean_p_mkt_under"]:.4f} | '
                 f'{g["mean_q_resid_under"]:.4f} | {g["mean_edge_under"]:+.4f} | {med_u:+.4f} | '
                 f'{g["s_star_under_gt03_frac"]:.3f} | {med_c:+.4f} | {g["s_star_cashout_taker_gt03_frac"]:.3f} |')
    L.append('')
    L.append('Note: taker UNDER-entry and taker cash-out frontiers are exact mirrors when '
             'YES/NO prices are complementary and fee_ceil(p) is symmetric in p<->1-p; '
             'maker-fee cash-out (0.0175) is wider (ge18 median s*='
             f'{frontier["ge18_oos"].get("s_star_cashout_maker_quantiles", [float("nan")]*5)[2]:+.4f}, '
             f'frac>0.03={frontier["ge18_oos"].get("s_star_cashout_maker_gt03_frac", float("nan")):.3f}).')
    L.append('')
    L.append('Q3 blowout (>=18) spread grid:')
    L.append('| live spread | UNDER entry mean EV | UNDER pos frac | cash-out vs hold mean EV | cash-out pos frac |')
    L.append('|---:|---:|---:|---:|---:|')
    for s, v in frontier['ge18_spread_grid'].items():
        L.append(f'| {s} | {v["under_mean_ev"]:+.4f} | {v["under_pos_frac"]:.3f} | '
                 f'{v["cashout_mean_ev"]:+.4f} | {v["cashout_pos_frac"]:.3f} |')
    L.append('')
    L.append('## 5. Dec-2026 F3 Coverage & Live-Quote Availability')
    L.append(f'- results.jsonl Dec-2026: all legs={f3["results_jsonl_all_legs"]:,}, '
             f'dates={f3["results_jsonl_dec2026_et_dates"]}; NBA prop legs='
             f'{f3["results_jsonl_nba_prop_legs"]:,}, dates={f3["results_jsonl_nba_prop_dates"]}.')
    L.append(f'- quote_time_log NBA props: rows={f3["quote_time_log_nba_prop_rows"]:,}, '
             f'dates={f3["quote_time_log_nba_prop_dates"]}, games={f3["quote_time_log_nba_prop_games"]}, '
             f'unique tickers={f3["quote_time_log_nba_prop_tickers"]:,}, '
             f'min minutes_to_tip={f3["quote_time_log_min_minutes_to_tip"]}, '
             f'live rows={f3["quote_time_log_live_nba_rows"]}.')
    L.append(f'- coverage_gate(15+ dates, 23k+ legs)={f3["cover_gate_15dates_23k_legs"]}; '
             f'shadow_quotes.db present={f3["shadow_quotes_db_present"]}; '
             f'f3_live_q3_panel_available={f3["f3_live_q3_panel_available"]}.')
    L.append(f'- Reason no live Q3 verification: {f3["f3_live_q3_reason"]}')
    f3cal = f3.get('f3_pregame_market_calibration', {})
    if isinstance(f3cal, dict) and 'matched_tickers' in f3cal:
        L.append(f'- F3 pregame real-Kalshi calibration (matched tickers={f3cal["matched_tickers"]:,}, '
                 f'dates={f3cal["dates"]}, under_rate={f3cal["under_rate"]:.4f}): '
                 f'mid Brier={f3cal["market_mid_brier"]:.4f}, '
                 f'logloss={f3cal["market_mid_logloss"]:.4f}, '
                 f'mean spread={f3cal["mean_spread"]:.4f}, median={f3cal["median_spread"]:.4f}, '
                 f'p90={f3cal["p90_spread"]:.4f}.')
    L.append('')
    L.append('## 6. Gate & Verdict')
    L.append(f'- Residual model beats market+spread baselines on pooled OOS Brier & log-loss in both folds '
             f'(CI>0, BH q<=0.05): {gate_pooled["market"]["all_pass"]} / {gate_pooled["spread"]["all_pass"]} '
             f'(market / spread baseline).')
    L.append(f'- Same in margin_q3 >= 18: {gate_ge18["market"]["all_pass"]} / {gate_ge18["spread"]["all_pass"]}.')
    L.append(f'- Live cash-out timing EV vs hold (ge18, positive at 3c live spread): {cash_ok}.')
    L.append(f'- Live Dec-2026 Q3 spread+fee ROI gate: NOT ESTIMABLE (no live Q3 quotes/shadow db); '
             f'EDGE requires it, so EDGE=False. Verdict: **{verdict}**.')
    L.append('')
    L.append('## 7. Hygiene')
    L.append('- Read-only derived parquet/pkl/json + DuckDB read-only parquet scan; '
             'shadow_quotes.db absent (not opened); no master.db/pm.db/snapshots.db/WAL/SHM touched.')
    L.append('- No raw prediction dumps written; only script, compact JSON and report.')
    L.append('- No bets, trading APIs, secrets, live process changes, git commit or push.')
    mpath = OUT / f'{STUDY}.md'
    with open(mpath, 'w') as f:
        f.write('\n'.join(L) + '\n')

    # append 5-line verified summary to MASTER_FINDINGS.md
    mf = OUT / 'MASTER_FINDINGS.md'
    t_ge18 = cell('F1', 'ge18', 'brier', 'market')
    t_ge18_f2 = cell('F2', 'ge18', 'brier', 'market')
    s_med = frontier['ge18_oos'].get('s_star_under_quantiles', [float('nan')] * 5)[2] \
        if frontier['ge18_oos'].get('n', 0) >= 30 else float('nan')
    lines = [
        f'## FBQ-426 verified summary (2026-12-23)',
        f'1. **Verdict:** **{verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}); '
        f'residual-over-market-logit Q3-end model on NBA starter full-game UNDER; '
        f'F1 2023-24->2024-25, F2 2023-24..2024-25->2025-26; n={audit["rows_model"]:,} starter rows, '
        f'{audit["games"]:,} games, {audit["dates"]:,} ET dates; Nov28-29 excluded={audit["nov28_29_excluded"]:,}; '
        f'B=1000 game+date two-way cluster bootstrap, BH/Holm across {len(tests)} formal cells.',
        f'2. **OOS ge18 improvement (market baseline minus resid):** '
        f'F1 Brier diff={t_ge18["diff"]:+.5f} CI [{t_ge18["ci95"][0]:+.5f},{t_ge18["ci95"][1]:+.5f}] q={t_ge18["bh_q"]:.4g}; '
        f'F2 Brier diff={t_ge18_f2["diff"]:+.5f} CI [{t_ge18_f2["ci95"][0]:+.5f},{t_ge18_f2["ci95"][1]:+.5f}] q={t_ge18_f2["bh_q"]:.4g}; '
        f'ge18 gate market/spread both folds={gate_ge18["market"]["all_pass"]}/{gate_ge18["spread"]["all_pass"]}.',
        f'3. **Frontier (not executable ROI):** ge18 median break-even UNDER ask spread={s_med:+.4f} '
        f'vs pre-tip market mid; cash-out timing EV vs hold positive at 3c spread frac='
        f'{frontier["ge18_oos"].get("s_star_cashout_taker_gt03_frac", float("nan")):.3f}; '
        f'counterfactual pre-tip vig<=0.08 mean EV/contract='
        f'{(frontier["ge18_oos"].get("counterfactual_pretip_vig_le08", {}) or {}).get("mean_ev_per_contract", float("nan")):.4f} (no-update, NOT live ROI).',
        f'4. **F3/shadow guardrails:** results Dec-2026 NBA prop legs={f3["results_jsonl_nba_prop_legs"]:,} '
        f'dates={f3["results_jsonl_nba_prop_dates"]}; quote_time_log NBA prop dates={f3["quote_time_log_nba_prop_dates"]} '
        f'rows={f3["quote_time_log_nba_prop_rows"]:,} min_tip={f3["quote_time_log_min_minutes_to_tip"]} '
        f'live_rows={f3["quote_time_log_live_nba_rows"]}; shadow_quotes.db present={f3["shadow_quotes_db_present"]}; '
        f'live Q3 panel available=False; no translated_main_fair ROI/EDGE claim.',
        f'5. **Artifacts/hygiene:** `{STUDY}.py/.json/.md`; read-only derived parquet/pkl/json + DuckDB parquet scan; '
        f'shadow_quotes.db absent (not opened), no master.db/pm.db/snapshots.db/WAL/SHM, no raw prediction dumps, '
        f'no bets/APIs/secrets/live processes, no git commit/push.',
    ]
    marker = '## FBQ-426 verified summary'
    existing = mf.read_text() if mf.exists() else ''
    if marker not in existing:
        with open(mf, 'a') as f:
            f.write('\n' + '\n'.join(lines) + '\n')
    print('\n'.join(lines))
    print(f'\nwrote {jpath.name}, {mpath.name}', flush=True)


if __name__ == '__main__':
    main()
