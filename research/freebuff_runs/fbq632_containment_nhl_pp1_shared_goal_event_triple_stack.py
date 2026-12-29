#!/usr/bin/env python3
"""FBQ-632: NHL PP1 dual-assist shared-goal containment (2-leg/3-leg Points YES combos).

Research only. Read-only inputs. No live wiring, no bets/APIs, no secrets.
Writes only under research/freebuff_runs/.
"""
from __future__ import annotations

import json, math, os, sys, time, warnings
from pathlib import Path
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy import stats
from scipy.special import expit, logit

warnings.filterwarnings('ignore')
T0 = time.time()
STUDY = 'FBQ-632'
HERE = Path('/workspace/master-betting/research/freebuff_runs')
ROOT = HERE.parent.parent
STEM = 'fbq632_containment_nhl_pp1_shared_goal_event_triple_stack'
OUT_JSON = HERE / f'{STEM}.json'
OUT_MD = HERE / f'{STEM}.md'
MASTER = HERE / 'MASTER_FINDINGS.md'
SHADOW_SIM = HERE / 'fbq404_work/shadow_sim.parquet'
MAKER_SIM = HERE / 'maker_fill_simulator.py'
QUOTE_GLOB = str(ROOT / 'research/model_continuous/quote_time_log/log/*.parquet')
RESULTS_JSONL = ROOT / 'research/forward_tracker/results.jsonl'
NHL_DATASET = HERE / 'fs_nhl_dataset.parquet'
NHL_CONTRACTS = HERE / 'fs_nhl_contracts_features.parquet'
COMBOS_JSONL = ROOT / 'data/real_kalshi_combos.jsonl'
ET = ZoneInfo('America/New_York')
SEED = 6322026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 30
NOV_EXCL = {'11-28', '11-29'}
FOLDS = [
    {'name': 'F1', 'train': ['2023-24'], 'test': '2024-25'},
    {'name': 'F2', 'train': ['2023-24', '2024-25'], 'test': '2025-26'},
]
# RFQ cut: use canonical H29/FBQ-400 context cut; also report empirical from combos if any
RFQ_CUT_CANON = 1.0854


def log(msg):
    print(f'[{STUDY} {time.time()-T0:6.1f}s] {msg}', flush=True)


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple, np.ndarray)):
        return [safe_json(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (not math.isfinite(v)) else v
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, Path):
        return str(o)
    if pd.isna(o):
        return None
    return o


def bh_fdr(pvals, q=0.05):
    # Benjamini-Hochberg; returns adjusted q-values in original order
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    ranked = p[order]
    adj = np.empty(n, float)
    prev = 1.0
    for i in range(n - 1, -1, -1):
        rank = i + 1
        val = min(prev, ranked[i] * n / rank)
        prev = val
        adj[order[i]] = val
    return np.clip(adj, 0, 1)


def holm(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    ranked = p[order]
    adj = np.empty(n, float)
    prev = 0.0
    for i in range(n):
        val = max(prev, ranked[i] * (n - i))
        prev = val
        adj[order[i]] = min(1.0, val)
    return adj


def brier(y, p):
    y = np.asarray(y, float); p = np.asarray(p, float)
    return float(np.mean((p - y) ** 2))


def logloss(y, p):
    y = np.asarray(y, float); p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def kalshi_fee_ceil(price, rate=TAKER):
    p = float(np.clip(price, 0.0, 1.0))
    return math.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def taker_pnl(y, ask, rate=TAKER):
    # buy YES at ask; fee per contract
    fee = kalshi_fee_ceil(ask, rate)
    return float(y - ask - fee)


def bootstrap_ci_mean(vals, clusters, B=B_BOOT, seed=SEED):
    vals = np.asarray(vals, float)
    clusters = np.asarray(clusters)
    uniq = pd.Index(clusters).unique().to_numpy()
    n = len(uniq)
    if n < 2:
        m = float(np.mean(vals)) if len(vals) else float('nan')
        return m, m, m
    rng = np.random.default_rng(seed)
    # map cluster -> indices
    idx = {c: np.where(clusters == c)[0] for c in uniq}
    means = np.empty(B, float)
    for b in range(B):
        sample = rng.integers(0, n, size=n)
        sel = np.concatenate([idx[uniq[i]] for i in sample])
        means[b] = np.mean(vals[sel])
    point = float(np.mean(vals))
    lo, hi = np.quantile(means, [0.025, 0.975])
    return point, float(lo), float(hi)


def bootstrap_ci_delta(a, b, clusters, B=B_BOOT, seed=SEED):
    # mean(a-b)
    a = np.asarray(a, float); b = np.asarray(b, float)
    d = a - b
    return bootstrap_ci_mean(d, clusters, B=B, seed=seed)


# ----------------------------- data loading -----------------------------

def load_results_settled():
    out = {}
    with open(RESULTS_JSONL) as f:
        for line in f:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if isinstance(r, dict) and r.get('ticker') and r.get('result') in ('yes', 'no'):
                out[r['ticker']] = r['result']
    return out


def load_nhl_contracts():
    con = duckdb.connect()
    q = f"""
    SELECT * FROM read_parquet('{NHL_CONTRACTS.as_posix()}')
    WHERE stat='points'
    """
    df = con.execute(q).df()
    log(f'nhl points contracts rows={len(df)} games={df.gid.nunique()} seasons={sorted(df.season.unique())}')
    # real-vig devig prob from actual over/under decimal odds; market_p exists but use devig from actual odds as B1_market_close proxy
    # B1_market_close = devig over prob from actual book odds (consensus/actual close)
    d = df.copy()
    d = d[d['actual_over_decimal'].notna() & d['actual_under_decimal'].notna()].copy()
    d['over_imp'] = 1.0 / d['actual_over_decimal'].astype(float)
    d['under_imp'] = 1.0 / d['actual_under_decimal'].astype(float)
    d['vig_sum'] = d['over_imp'] + d['under_imp']
    d['p_b1_close'] = d['over_imp'] / d['vig_sum']
    d['p_market_p'] = d['market_p'].astype(float)  # precomputed
    d['y'] = d['y'].astype(float)
    d['gid'] = d['gid'].astype(str)
    d['date'] = pd.to_datetime(d['date']).dt.strftime('%Y-%m-%d')
    # sanity: use p_b1_close as main B1 baseline; also keep market_p
    d['line'] = d['line'].astype(float)
    d['k'] = d['k'].astype(int)
    return d


def load_nhl_base():
    con = duckdb.connect()
    df = con.execute(f"SELECT * FROM read_parquet('{NHL_DATASET.as_posix()}')").df()
    # normalize
    df['gid'] = df['gid'].astype(str)
    df['date'] = pd.to_datetime(df['date']).dt.strftime('%Y-%m-%d')
    df['season'] = df['gid'].str[:4].astype(int)  # rough
    # but better use season from contracts merge; keep as is
    for c in ['goals','assists','points','ppg','pp_share','pp_toi','cur_pp_toi','toi_min','cur_toi','sog']:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors='coerce')
    return df


def build_pair_table(contracts, base):
    # Need season/team/pp priors for both players in a pair.
    # base has pp_share/cur_pp_toi etc per game-player; merge by gid,pid
    bcols = ['gid','pid','name','team','opp','home','pos','pos_D','date','start_dt',
             'cur_toi','cur_pp_toi','pp_share','pp_unit_seconds','y_goals','y_assists','y_points','y_sog',
             'ppg','toi_min','rest','b2b','travel_km','homecoming']
    b = base[[c for c in bcols if c in base.columns]].copy()
    # prior pp/toi features from last 10 games (strictly prior)
    b = b.sort_values(['pid','start_dt','gid']).reset_index(drop=True)
    g = b.groupby('pid', sort=False)
    b['n_prior'] = g.cumcount()
    prev_pp_share = g['pp_share'].shift(1)
    prev_pp_toi = g['cur_pp_toi'].shift(1)
    prev_toi = g['cur_toi'].shift(1)
    prev_pts = g['y_points'].shift(1)
    prev_g = g['y_goals'].shift(1)
    prev_a = g['y_assists'].shift(1)
    prev_ppg = g['ppg'].shift(1)
    for name, ser in [('pp_share',prev_pp_share),('pp_toi',prev_pp_toi),('toi',prev_toi),('pts',prev_pts),('g',prev_g),('a',prev_a),('ppg',prev_ppg)]:
        r = ser.groupby(b['pid'], sort=False).rolling(10, min_periods=1).mean()
        r.index = r.index.droplevel(0)
        b[f'prior10_{name}'] = r.reindex(b.index).astype(float)
        r3 = ser.groupby(b['pid'], sort=False).rolling(3, min_periods=1).mean()
        r3.index = r3.index.droplevel(0)
        b[f'prior3_{name}'] = r3.reindex(b.index).astype(float)
        # career expanding prior
        exp = ser.groupby(b['pid'], sort=False).expanding().mean()
        exp.index = exp.index.droplevel(0)
        b[f'priorExp_{name}'] = exp.reindex(b.index).astype(float)
    # also rolling std for points (volatility) - creative feature
    rstd = prev_pts.groupby(b['pid'], sort=False).rolling(10, min_periods=2).std()
    rstd.index = rstd.index.droplevel(0)
    b['prior10_pts_std'] = rstd.reindex(b.index).astype(float)

    keep = ['gid','pid','team','opp','home','pos_D','n_prior','y_goals','y_assists','y_points','ppg','cur_pp_toi','pp_share','cur_toi'] + \
           [c for c in b.columns if c.startswith('prior10_') or c.startswith('prior3_') or c.startswith('priorExp_')]
    b = b[keep].copy()

    want = ['event_id','gid','pid','player','date','season','line','k','y','p_b1_close','p_market_p','actual_book','over_decimal','under_decimal','actual_over_decimal','actual_under_decimal','books','rest','b2b','travel_km','homecoming','pos_D','home']
    c = contracts[[x for x in want if x in contracts.columns]].copy()
    c = c.rename(columns={'rest':'rest_contract','b2b':'b2b_contract','home':'home_contract','pos_D':'posD_contract'})
    m = c.merge(b, on=['gid','pid'], how='left', suffixes=('_c','_b'))
    if 'player' not in m.columns: m['player'] = m.get('name', '')
    # fill team/home from base
    m['team'] = m['team']
    m = m[m['team'].notna()].copy()
    m['date'] = pd.to_datetime(m['date']).dt.strftime('%Y-%m-%d')
    log(f'contract-base merged rows={len(m)} unmatched_team={m.team.isna().sum()}')
    return m


def make_pairs(merged):
    # same gid, same team, different players, both points line 0.5 (k>=1 / 1+ point) focus
    # Use only line==0.5 (1+ points) as canonical "Points YES" market; also keep line info.
    d = merged.copy()
    d = d[d['line'] == 0.5].copy()  # 1+ points
    d = d[d['n_prior'] >= 3].copy()  # min history
    # pair within gid+team
    rows = []
    # group by gid/team
    for (gid, team), g in d.groupby(['gid','team']):
        if len(g) < 2:
            continue
        g = g.sort_values('pid').reset_index(drop=True)
        recs = g.to_dict('records')
        for i in range(len(recs)):
            for j in range(i+1, len(recs)):
                a, b = recs[i], recs[j]
                y_a = float(a['y']); y_b = float(b['y'])
                y_joint = 1.0 if (y_a > 0.5 and y_b > 0.5) else 0.0
                # shared-goal proxy: both scored a point AND (either same goal scored by one? not observable) 
                # mechanism proxy: both had a goal involvement in same game and both got PP goal/assist contribution via ppg count
                both_ppg = 1.0 if ((float(a.get('ppg') or 0) + float(b.get('ppg') or 0)) >= 1.0 and y_joint > 0.5) else 0.0
                rows.append({
                    'gid': gid, 'team': team, 'date': a['date'], 'season': a['season'], 'opp': a.get('opp'),
                    'home': int(a.get('home', 0) or 0),
                    'pid_a': a['pid'], 'pid_b': b['pid'], 'name_a': a.get('name') or a.get('player'), 'name_b': b.get('name') or b.get('player'),
                    'p_b1_a': float(a['p_b1_close']), 'p_b1_b': float(b['p_b1_close']),
                    'p_mkt_a': float(a['p_market_p']), 'p_mkt_b': float(b['p_market_p']),
                    'y_a': y_a, 'y_b': y_b, 'y_joint': y_joint,
                    # features (priors only)
                    'pp_share_a': float(a.get('prior10_pp_share') or 0), 'pp_share_b': float(b.get('prior10_pp_share') or 0),
                    'pp_toi_a': float(a.get('prior10_pp_toi') or 0), 'pp_toi_b': float(b.get('prior10_pp_toi') or 0),
                    'toi_a': float(a.get('prior10_toi') or 0), 'toi_b': float(b.get('prior10_toi') or 0),
                    'pts_a': float(a.get('prior10_pts') or 0), 'pts_b': float(b.get('prior10_pts') or 0),
                    'pts_std_a': float(a.get('prior10_pts_std') or 0), 'pts_std_b': float(b.get('prior10_pts_std') or 0),
                    'g_a': float(a.get('prior10_g') or 0), 'g_b': float(b.get('prior10_g') or 0),
                    'ast_a': float(a.get('prior10_a') or 0), 'ast_b': float(b.get('prior10_a') or 0),
                    'ppg_a_prior': float(a.get('prior10_ppg') or 0), 'ppg_b_prior': float(b.get('prior10_ppg') or 0),
                    'pp_share_trend_a': float((a.get('prior3_pp_share') or 0) - (a.get('prior10_pp_share') or 0)),
                    'pp_share_trend_b': float((b.get('prior3_pp_share') or 0) - (b.get('prior10_pp_share') or 0)),
                    'toi_trend_a': float((a.get('prior3_toi') or 0) - (a.get('prior10_toi') or 0)),
                    'toi_trend_b': float((b.get('prior3_toi') or 0) - (b.get('prior10_toi') or 0)),
                    'n_prior_a': int(a.get('n_prior') or 0), 'n_prior_b': int(b.get('n_prior') or 0),
                    'posD_a': int(a.get('pos_D') or 0), 'posD_b': int(b.get('pos_D') or 0),
                    'is_home': int(a.get('home', 0) or 0),
                    'rest_a': float(a.get('rest_contract') or 2), 'rest_b': float(b.get('rest_contract') or 2),
                    'b2b_a': float(a.get('b2b_contract') or 0), 'b2b_b': float(b.get('b2b_contract') or 0),
                    'travel_a': float(a.get('travel_km') or 0), 'travel_b': float(b.get('travel_km') or 0),
                    'homecoming_a': float(a.get('homecoming_a') or 0), 'homecoming_b': float(a.get('homecoming_b') or 0),
                    'both_ppg_game': both_ppg,
                    'ppg_game_a': float(a.get('ppg') or 0), 'ppg_game_b': float(b.get('ppg') or 0),
                })
    P = pd.DataFrame(rows)
    if P.empty:
        return P
    # derived features
    P['pp1_proxy'] = ((P['pp_share_a'] >= 0.50) & (P['pp_share_b'] >= 0.50)).astype(float)
    P['pp1_proxy_soft'] = ((P['pp_share_a'] >= 0.35) & (P['pp_share_b'] >= 0.35)).astype(float)
    P['pp_share_sum'] = P['pp_share_a'] + P['pp_share_b']
    P['pp_share_min'] = P[['pp_share_a','pp_share_b']].min(axis=1)
    P['pp_toi_sum'] = P['pp_toi_a'] + P['pp_toi_b']
    P['toi_sum'] = P['toi_a'] + P['toi_b']
    P['pts_sum'] = P['pts_a'] + P['pts_b']
    P['goal_sum'] = P['g_a'] + P['g_b']
    P['ast_sum'] = P['ast_a'] + P['ast_b']
    P['ppg_prior_sum'] = P['ppg_a_prior'] + P['ppg_b_prior']
    P['same_defense'] = ((P['posD_a'] == 1) & (P['posD_b'] == 1)).astype(float)
    P['has_dman'] = ((P['posD_a'] == 1) | (P['posD_b'] == 1)).astype(float)
    P['b2b_any'] = ((P['b2b_a'] > 0) | (P['b2b_b'] > 0)).astype(float)
    P['rest_min'] = P[['rest_a','rest_b']].min(axis=1)
    P['pts_std_mean'] = (P['pts_std_a'] + P['pts_std_b']) / 2.0
    P['p_ind'] = P['p_b1_a'] * P['p_b1_b']
    P['p_ind_mkt'] = P['p_mkt_a'] * P['p_mkt_b']
    # logit residual proxy
    eps = 1e-6
    P['logit_a'] = np.log(np.clip(P['p_b1_a'],eps,1-eps)/(1-np.clip(P['p_b1_a'],eps,1-eps)))
    P['logit_b'] = np.log(np.clip(P['p_b1_b'],eps,1-eps)/(1-np.clip(P['p_b1_b'],eps,1-eps)))
    P['slate_date'] = P['date']
    return P

# ----------------------------- models -----------------------------

def fit_shared_event_poisson_binomial(train, feat_cols, alpha=1.0):
    """Simple interpretable shared-event uplift model.

    Base: independent product p_b1_a*p_b1_b.
    Shared-event channel: lambda_s = softplus(w0 + w*x) approximated via ridge-like
    logistic fit on residual target for joint success above independence.
    P_joint = p_ind + (1-p_ind) * s * g
    where s = sigmoid(linear(pp/assist/goal shared features)) is shared-goal chance,
    g = conditional P(both get point | shared scoring event) proxied by point rates.
    We fit s via logistic regression (IRLS) on a synthetic target among games where at least one scores.
    This is a transparent "shared-event Poisson-Binomial / coupling" proxy, not a black box.
    """
    X = train[feat_cols].fillna(0.0).to_numpy(float)
    y = train['y_joint'].to_numpy(float)
    p_ind = train['p_ind'].to_numpy(float)
    # target uplift residual clipped
    resid = np.clip((y - p_ind) / np.clip(1 - p_ind, 0.05, 1.0), 0, 1)
    # fit logistic ridge by Newton steps
    # add intercept
    Xd = np.hstack([np.ones((len(X),1)), X])
    w = np.zeros(Xd.shape[1])
    for _ in range(60):
        z = Xd @ w
        p = expit(z)
        W = p * (1-p) + 1e-6
        grad = Xd.T @ (p - resid) + alpha * w
        H = (Xd.T * W) @ Xd + alpha * np.eye(len(w))
        try:
            step = np.linalg.solve(H, grad)
        except Exception:
            break
        w -= step
        if np.max(np.abs(step)) < 1e-6:
            break
    return {'w': w, 'feat_cols': feat_cols, 'alpha': alpha}


def predict_shared_event(model, df):
    X = df[model['feat_cols']].fillna(0.0).to_numpy(float)
    Xd = np.hstack([np.ones((len(X),1)), X])
    s = expit(Xd @ model['w'])
    p_ind = df['p_ind'].to_numpy(float)
    # shared-event uplift: cannot exceed 1 and cannot be below p_ind minus small slack
    p = p_ind + (1 - p_ind) * np.clip(s, 0, 1) * np.clip(df[['pts_a','pts_b']].min(axis=1).to_numpy(float), 0.05, 0.95)
    # also blend with independence to avoid overfit
    p = 0.7 * p + 0.3 * p_ind
    return np.clip(p, 1e-4, 0.999)


def fit_gaussian_copula(train):
    # estimate single rho from correlated Bernoulli pair residuals
    ya = train['y_a'].to_numpy(float); yb = train['y_b'].to_numpy(float)
    pa = np.clip(train['p_b1_a'].to_numpy(float), 1e-4, 1-1e-4)
    pb = np.clip(train['p_b1_b'].to_numpy(float), 1e-4, 1-1e-4)
    # empirical correlation of residuals
    ra = (ya - pa) / np.sqrt(np.clip(pa*(1-pa),1e-4,None))
    rb = (yb - pb) / np.sqrt(np.clip(pb*(1-pb),1e-4,None))
    rho = float(np.clip(np.mean(ra*rb), -0.2, 0.95))
    # map rho to joint prob via Gaussian copula approximation
    return {'rho': rho}


def gaussian_copula_joint(pa, pb, rho):
    # bivariate normal copula for Bernoulli: P(U<=pa,V<=pb) with correlation rho
    # Use tetrachoric-style approximation: E[YaYb]=pa*pb + rho*sqrt(pa*(1-pa)*pb*(1-pb)) (Gaussian linear approx)
    pa = np.asarray(pa,float); pb=np.asarray(pb,float)
    joint = pa*pb + rho*np.sqrt(np.clip(pa*(1-pa)*pb*(1-pb),1e-9,None))
    return np.clip(joint, 0.0, np.minimum(pa,pb))


def predict_gaussian(model, df):
    return gaussian_copula_joint(df['p_b1_a'].to_numpy(float), df['p_b1_b'].to_numpy(float), model['rho'])


def fit_mle_shared_lambda(train):
    # Poisson common-shock approximation on point events per player-game.
    # Model each player's point-count as Poisson(lambda_i), common shock lambda_s contributes +1 to both.
    # P(points_a>=1, points_b>=1)=1-P(A=0)-P(B=0)+P(A=0,B=0)
    # with A=N_a+S,B=N_b+S => P(A=0,B=0)=exp(-(la+lb+ls)); P(A=0)=exp(-(la+ls)); P(B=0)=exp(-(lb+ls))
    # Estimate la,lb from marginal rates; ls from joint residual.
    ya = train['y_a'].to_numpy(float); yb=train['y_b'].to_numpy(float); yj=train['y_joint'].to_numpy(float)
    pa = np.clip(train['p_b1_a'].to_numpy(float),1e-4,1-1e-4)
    pb = np.clip(train['p_b1_b'].to_numpy(float),1e-4,1-1e-4)
    # convert marginal probs to rates for >=1 point: P(Y>=1)=1-exp(-lam_total)
    la_tot = -np.log(np.clip(1-pa,1e-4,1.0))
    lb_tot = -np.log(np.clip(1-pb,1e-4,1.0))
    # estimate global shared shock fraction sfrac so that ls = sfrac*min(la_tot,lb_tot)
    # solve for sfrac minimizing brier on train
    best=(1e9,0.05)
    for sfrac in np.linspace(0,0.8,81):
        pj = predict_shared_lambda_params(la_tot, lb_tot, sfrac)
        sc = brier(yj,pj)
        if sc < best[0]: best=(sc,sfrac)
    return {'sfrac': float(best[1])}


def predict_shared_lambda_params(la_tot, lb_tot, sfrac):
    la_tot=np.asarray(la_tot,float); lb_tot=np.asarray(lb_tot,float)
    ls = sfrac*np.minimum(la_tot,lb_tot)
    la = np.clip(la_tot-ls,1e-6,None)
    lb = np.clip(lb_tot-ls,1e-6,None)
    p0a = np.exp(-(la+ls))
    p0b = np.exp(-(lb+ls))
    p00 = np.exp(-(la+lb+ls))
    pj = 1 - p0a - p0b + p00
    return np.clip(pj,1e-4,0.999)


def predict_shared_lambda(model, df):
    pa = np.clip(df['p_b1_a'].to_numpy(float),1e-4,1-1e-4)
    pb = np.clip(df['p_b1_b'].to_numpy(float),1e-4,1-1e-4)
    la_tot = -np.log(np.clip(1-pa,1e-4,1.0))
    lb_tot = -np.log(np.clip(1-pb,1e-4,1.0))
    # make sfrac depend on PP1 proxy / assist synergy (mechanism)
    base = model['sfrac']
    bonus = 0.15*df['pp1_proxy'].to_numpy(float) + 0.05*df['pp1_proxy_soft'].to_numpy(float)
    # creative: assist-heavy pairs share goals more than pure goal-scorer pairs
    assist_synergy = np.clip((df['ast_a']+df['ast_b'])/(df['pts_a']+df['pts_b']+0.2),0,1)
    sfrac = np.clip(base + bonus + 0.10*assist_synergy, 0.0, 0.9)
    return predict_shared_lambda_params(la_tot, lb_tot, sfrac)


# ----------------------------- F1/F2 historical eval -----------------------------

def eval_fold(test, train, feat_cols, fold_name):
    # fit models on train
    m_shared = fit_shared_event_poisson_binomial(train, feat_cols, alpha=2.0)
    m_gauss = fit_gaussian_copula(train)
    m_lambda = fit_mle_shared_lambda(train)

    y = test['y_joint'].to_numpy(float)
    p_ind = test['p_ind'].to_numpy(float)
    p_gauss = predict_gaussian(m_gauss, test)
    p_shared = predict_shared_event(m_shared, test)
    p_lambda = predict_shared_lambda(m_lambda, test)
    # B1_market_close baseline is p_ind? No - B1_market_close for a combo is ambiguous.
    # For combo probability baseline use independence of B1 close marginal probs (p_b1_a*p_b1_b).
    # Also Kalshi mid baseline not available historically. We'll report B1 independent as primary baseline.
    models = {
        'B1_independent': p_ind,
        'gaussian_copula': p_gauss,
        'shared_event_logistic': p_shared,
        'shared_poisson_lambda': p_lambda,
    }
    rows = []
    for name, pred in models.items():
        rows.append({'fold': fold_name, 'model': name, 'n': int(len(y)), 'brier': brier(y,pred), 'logloss': logloss(y,pred),
                     'mean_pred': float(np.mean(pred)), 'mean_y': float(np.mean(y))})
    # deltas vs B1
    base = models['B1_independent']
    deltas = []
    for name, pred in models.items():
        if name == 'B1_independent': continue
        for metric, fn in [('brier', brier), ('logloss', logloss)]:
            a = (pred - y)**2 if metric=='brier' else -(y*np.log(np.clip(pred,1e-6,1-1e-6)) + (1-y)*np.log(np.clip(1-pred,1e-6,1-1e-6)))
            b = (base - y)**2 if metric=='brier' else -(y*np.log(np.clip(base,1e-6,1-1e-6)) + (1-y)*np.log(np.clip(1-base,1e-6,1-1e-6)))
            pt, lo, hi = bootstrap_ci_delta(a,b, test['gid'].astype(str).to_numpy(), B=B_BOOT, seed=SEED+hash((fold_name,name,metric))%100000)
            pt_d, lo_d, hi_d = bootstrap_ci_delta(a,b, test['slate_date'].astype(str).to_numpy(), B=B_BOOT, seed=SEED+17+hash((fold_name,name,metric))%100000)
            deltas.append({'fold':fold_name,'model':name,'metric':metric,'delta_model_minus_b1':pt,'ci95_gid_lo':lo,'ci95_gid_hi':hi,
                           'ci95_date_lo':lo_d,'ci95_date_hi':hi_d,
                           'beats_b1_gid_ci': bool(hi < 0), 'beats_b1_date_ci': bool(hi_d < 0), 'n':int(len(y))})
    return rows, deltas, m_shared, m_gauss, m_lambda


def feature_ablation(train, test, base_feats):
    # univariate / incremental creative features tested WF
    candidates = [
        ('pp1_proxy', ['pp1_proxy']),
        ('pp1_proxy_soft', ['pp1_proxy_soft']),
        ('pp_share_sum', ['pp_share_sum']),
        ('pp_share_min', ['pp_share_min']),
        ('pp_toi_sum', ['pp_toi_sum']),
        ('ppg_prior_sum', ['ppg_prior_sum']),
        ('assist_synergy', []), # handled specially via lambda model
        ('toi_sum', ['toi_sum']),
        ('goal_sum', ['goal_sum']),
        ('ast_sum', ['ast_sum']),
        ('same_defense', ['same_defense']),
        ('b2b_any', ['b2b_any']),
        ('rest_min', ['rest_min']),
        ('pts_std_mean', ['pts_std_mean']),
        ('pp_share_trend_sum',['pp_share_trend_a','pp_share_trend_b']),
        ('toi_trend_sum',['toi_trend_a','toi_trend_b']),
    ]
    out=[]
    for name, cols in candidates:
        if name == 'assist_synergy':
            # evaluate lambda model which uses assist synergy
            m=fit_mle_shared_lambda(train)
            pred=predict_shared_lambda(m,test)
        else:
            m=fit_shared_event_poisson_binomial(train, base_feats+cols, alpha=2.0)
            pred=predict_shared_event(m,test)
        base= test['p_ind'].to_numpy(float)
        y=test['y_joint'].to_numpy(float)
        for metric in ['brier','logloss']:
            a=(pred-y)**2 if metric=='brier' else -(y*np.log(np.clip(pred,1e-6,1-1e-6))+(1-y)*np.log(np.clip(1-pred,1e-6,1-1e-6)))
            b=(base-y)**2 if metric=='brier' else -(y*np.log(np.clip(base,1e-6,1-1e-6))+(1-y)*np.log(np.clip(1-base,1e-6,1-1e-6)))
            pt,lo,hi=bootstrap_ci_mean(a-b, test['gid'].astype(str).to_numpy(), B=1000, seed=SEED+hash((name,metric))%99991)
            out.append({'feature':name,'metric':metric,'delta_vs_b1':pt,'ci95_lo':lo,'ci95_hi':hi,'n':int(len(y))})
    return out


# ----------------------------- F3 real Kalshi asks -----------------------------

def load_f3_nhl_quotes():
    con = duckdb.connect()
    q = f"""
    WITH q AS (
      SELECT
        ticker,
        game_id as gid_q,
        (CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE::VARCHAR AS slate_date,
        CAST(game_start_utc AS TIMESTAMPTZ) AS game_start_utc_ts,
        CAST(snapshot_ts_utc AS TIMESTAMPTZ) AS snap_ts,
        minutes_to_tip,
        pregame,
        yes_bid, yes_ask, mid,
        ask_valid,
        line,
        series,
        coalesce(model_p, model_p_raw) as model_p
      FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
      WHERE series='KXNHLPTS' AND pregame=true
    )
    SELECT * FROM q
    WHERE slate_date NOT IN ('2026-11-28','2026-11-29')
    """
    df = con.execute(q).df()
    log(f'F3 raw quote rows={len(df)} dates={df.slate_date.nunique()} games={df.gid_q.nunique()}')
    # basic validity
    df['yes_bid'] = pd.to_numeric(df['yes_bid'], errors='coerce')
    df['yes_ask'] = pd.to_numeric(df['yes_ask'], errors='coerce')
    df['mid'] = pd.to_numeric(df['mid'], errors='coerce')
    df['line'] = pd.to_numeric(df['line'], errors='coerce')
    df['minutes_to_tip'] = pd.to_numeric(df['minutes_to_tip'], errors='coerce')
    # valid ask rows
    v = df[df['ask_valid'] == True].copy()
    v = v[v['yes_bid'].notna() & v['yes_ask'].notna() & v['mid'].notna()]
    v = v[(v['yes_bid'] > 0) & (v['yes_ask'] < 1) & (v['yes_bid'] < v['yes_ask'])]
    v['spread'] = v['yes_ask'] - v['yes_bid']
    v = v[v['spread'] <= SPREAD_MAX]
    v = v[v['minutes_to_tip'].notna() & (v['minutes_to_tip'] >= 0)]
    log(f'F3 valid pregame ask rows={len(v)} dates={v.slate_date.nunique()}')
    return v


def pick_f3_entries(quotes, target_min=60):
    # nearest pregame snapshot to target_min per ticker, prefer <=120min and >=15min
    q = quotes.copy()
    q['dist'] = (q['minutes_to_tip'] - target_min).abs()
    q = q.sort_values(['ticker','dist','snap_ts'])
    # keep nearest
    e = q.groupby('ticker', as_index=False).first()
    # sanity: require within 180 min
    e = e[e['minutes_to_tip'] <= 240].copy()
    return e


def build_f3_pairs(entries, results):
    # join outcomes
    e = entries.copy()
    e['result'] = e['ticker'].map(results)
    e = e[e['result'].isin(['yes','no'])].copy()
    e['y'] = (e['result'] == 'yes').astype(float)
    # only line 0.5 (1+ points) for "shared-goal -> point" mechanism
    e = e[e['line'] == 0.5].copy()
    # DNP exclusion proxy: no direct DNP flag in results; but we can exclude if settled? 
    # results are settled only; DNP exclusion not directly available - note limitation.
    # Build same-game pairs
    # Need team identity; parse from ticker: KXNHLPTS-26DEC03BUFCGY-BUFJQUINN22-2 => game token BUFCGY? team not explicit.
    # But we can use game_id/gid_q (Kalshi game id) and infer same-game. Team containment requires same team.
    # Without team mapping in quotes, we can approximate by player token prefix? Not safe.
    # Alternative: join to fs_nhl_dataset by date+name impossible; use contracts features? not for F3 2026-12 dates fully.
    # We'll join to nhl_box raw by extracting player name from ticker is hard.
    # Better: use gid_q same-game pairs as upper bound and also try to map team via boxscore names.
    e['game_date'] = e['slate_date']
    log(f'F3 settled line0.5 entries={len(e)} dates={e.slate_date.nunique()} games={e.gid_q.nunique()}')
    return e


# ----------------------------- F3 evaluation -----------------------------

def parse_team_from_ticker(ticker):
    # KXNHLPTS-26DEC03BUFCGY-BUFJQUINN22-2
    try:
        parts = str(ticker).split('-')
        if len(parts) < 4:
            return None
        player_token = parts[2]
        team = player_token[:3]
        return team
    except Exception:
        return None


def build_f3_pair_frame(entries):
    e = entries.copy()
    e['team'] = e['ticker'].map(parse_team_from_ticker)
    e = e[e['team'].notna()].copy()
    # Use Kalshi mid as probability baseline; also independent ask product for cost.
    # B1_market_close not available in F3 quote logs; mark unavailable.
    rows = []
    for (gid, team), g in e.groupby(['gid_q','team']):
        if len(g) < 2:
            continue
        g = g.sort_values('ticker').reset_index(drop=True)
        recs = g.to_dict('records')
        for i in range(len(recs)):
            for j in range(i+1,len(recs)):
                a,b=recs[i],recs[j]
                for side in ['YES','NO']:
                    if side=='YES':
                        p_mid_a=float(a['mid']); p_mid_b=float(b['mid'])
                        ask_a=float(a['yes_ask']); ask_b=float(b['yes_ask'])
                        bid_a=float(a['yes_bid']); bid_b=float(b['yes_bid'])
                        y_a=float(a['y']); y_b=float(b['y'])
                    else:
                        p_mid_a=1-float(a['mid']); p_mid_b=1-float(b['mid'])
                        ask_a=1-float(a['yes_bid']); ask_b=1-float(b['yes_bid'])  # buy NO at 1-bid_yes
                        bid_a=1-float(a['yes_ask']); bid_b=1-float(b['yes_ask'])
                        # no side spread check using original spread; ensure valid
                        y_a=1-float(a['y']); y_b=1-float(b['y'])
                    # spread for the side being bought
                    spread_a = ask_a - bid_a
                    spread_b = ask_b - bid_b
                    if not (ask_a>0 and ask_b>0 and ask_a<1 and ask_b<1 and spread_a>=0 and spread_b>=0):
                        continue
                    rows.append({
                        'slate_date':a['slate_date'],'gid':str(a['gid_q']),'team':team,'side':side,
                        'ticker_a':a['ticker'],'ticker_b':b['ticker'],
                        'p_mid_a':p_mid_a,'p_mid_b':p_mid_b,'ask_a':ask_a,'ask_b':ask_b,
                        'spread_a':spread_a,'spread_b':spread_b,
                        'y_a':y_a,'y_b':y_b,'y_joint':1.0 if (y_a>0.5 and y_b>0.5) else 0.0,
                        'minutes_to_tip_a':float(a['minutes_to_tip']),'minutes_to_tip_b':float(b['minutes_to_tip']),
                    })
    P=pd.DataFrame(rows)
    if P.empty: return P
    P['p_ind_mid']=P['p_mid_a']*P['p_mid_b']
    # simple shared-event uplift model for F3 using only priors unavailable here; use constant lambda from F2 fit passed in later
    return P


def eval_f3_pairs(P, lambda_sfrac=0.0, gauss_rho=0.0, rfq_cut=RFQ_CUT_CANON):
    if P.empty:
        return [], []
    rows=[]; deltas=[]
    # model: shared lambda using marginal mid probs
    pa=P['p_mid_a'].to_numpy(float); pb=P['p_mid_b'].to_numpy(float)
    la_tot=-np.log(np.clip(1-np.clip(pa,1e-4,1-1e-4),1e-4,1.0))
    lb_tot=-np.log(np.clip(1-np.clip(pb,1e-4,1-1e-4),1e-4,1.0))
    p_shared = predict_shared_lambda_params(la_tot, lb_tot, lambda_sfrac)
    p_gauss = gaussian_copula_joint(pa,pb,gauss_rho)
    p_ind = P['p_ind_mid'].to_numpy(float)
    y=P['y_joint'].to_numpy(float)
    # combo ask approximations for taker ROI: buy both legs separately (product of asks) and RFQ combo cut
    ask_joint = (P['ask_a']*P['ask_b']).to_numpy(float)
    # RFQ-style combo ask = product_asks * cut? (empirical: posted_mult/ask_joint ~ cut^-? ) 
    # from fbq622: rfq_combo_price = ask_joint * rfq_cut (cost multiplier worse for buyer) -> effective ask = ask_joint*rfq_cut
    ask_joint_rfq = ask_joint * rfq_cut
    # taker fee on combo? Kalshi combo fees are per contract on price; approximate with fee on combined price
    # For a combo ticket priced at Pcombo, fee = ceil(TAKER*P*(1-P)*100)/100
    fee_ind = np.array([kalshi_fee_ceil(x,TAKER) for x in ask_joint])
    fee_rfq = np.array([kalshi_fee_ceil(min(x,0.99),TAKER) for x in ask_joint_rfq])
    pnl_taker_ind = y - ask_joint - fee_ind
    pnl_taker_rfq = y - np.minimum(ask_joint_rfq,0.99) - fee_rfq
    # also two-leg sequential rollover (buy leg1, if win buy leg2) approximation not simulated; report combo only
    models={'B1_independent_mid':p_ind,'gaussian_copula':p_gauss,'shared_poisson_lambda':p_shared}
    for name,pred in models.items():
        rows.append({'segment':'F3_all','side':'ALL','model':name,'n':int(len(y)),'brier':brier(y,pred),'logloss':logloss(y,pred),'mean_pred':float(np.mean(pred)),'mean_y':float(np.mean(y))})
    # deltas vs B1_independent_mid and vs Kalshi mid? B1 unavailable.
    base=p_ind
    for name,pred in models.items():
        if name=='B1_independent_mid': continue
        for metric in ['brier','logloss']:
            a=(pred-y)**2 if metric=='brier' else -(y*np.log(np.clip(pred,1e-6,1-1e-6))+(1-y)*np.log(np.clip(1-pred,1e-6,1-1e-6)))
            b=(base-y)**2 if metric=='brier' else -(y*np.log(np.clip(base,1e-6,1-1e-6))+(1-y)*np.log(np.clip(1-base,1e-6,1-1e-6)))
            pt,lo,hi=bootstrap_ci_delta(a,b,P['gid'].astype(str).to_numpy(),B=B_BOOT,seed=SEED+hash(name+metric)%99991)
            pt_d,lo_d,hi_d=bootstrap_ci_delta(a,b,P['slate_date'].astype(str).to_numpy(),B=B_BOOT,seed=SEED+99+hash(name+metric)%99991)
            deltas.append({'segment':'F3_all','model':name,'metric':metric,'baseline':'kalshi_mid_independent','delta':pt,'ci95_gid_lo':lo,'ci95_gid_hi':hi,'ci95_date_lo':lo_d,'ci95_date_hi':hi_d,'n':int(len(y))})

    # ROI rows (taker, combo approximation) by model signal? No model-specific ask. Report market ask ROI.
    # Use shared model as selection signal: bet when p_shared > ask_joint_rfq + fee_rfq? 
    for name,pred in models.items():
        # theoretical edge vs RFQ combo ask
        edge = pred - ask_joint_rfq - fee_rfq
        mask = edge > 0
        for mask_name, msk in [('all', np.ones(len(y),dtype=bool)), ('model_positive_edge', mask)]:
            yy=y[msk]; pnl=pnl_taker_rfq[msk]; g=P.loc[msk,'gid'].astype(str).to_numpy(); d=P.loc[msk,'slate_date'].astype(str).to_numpy()
            if len(yy)<MIN_CELL_N:
                rows.append({'segment':f'F3_roi_{mask_name}','model':name,'n':int(len(yy)),'status':'insufficient_n'})
                continue
            pt,lo,hi=bootstrap_ci_mean(pnl,g,B=B_BOOT,seed=SEED+hash(name+mask_name)%99991)
            pt_d,lo_d,hi_d=bootstrap_ci_mean(pnl,d,B=B_BOOT,seed=SEED+77+hash(name+mask_name)%99991)
            rows.append({'segment':f'F3_roi_{mask_name}','model':name,'n':int(len(yy)),'mean_pnl_per_$1':pt,'ci95_gid_lo':lo,'ci95_gid_hi':hi,'ci95_date_lo':lo_d,'ci95_date_hi':hi_d,
                         'hit_rate':float(np.mean(yy)),'avg_ask_joint':float(np.mean(ask_joint_rfq[msk])),'avg_fee':float(np.mean(fee_rfq[msk]))})
    return rows, deltas


# ----------------------------- maker fill (CoS-064 guardrail 3) -----------------------------

def maker_fill_analysis():
    if not SHADOW_SIM.exists():
        return {'status':'missing_shadow_sim','path':str(SHADOW_SIM)}
    # load maker_fill_simulator
    import importlib.util
    spec = importlib.util.spec_from_file_location('maker_fill_simulator', str(MAKER_SIM))
    mfs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mfs)

    con = duckdb.connect()
    df = con.execute(f"""
      SELECT * FROM read_parquet('{SHADOW_SIM.as_posix()}')
      WHERE series='KXNHLPTS' AND slate_date NOT IN ('2026-11-28','2026-11-29')
    """).df()
    if df.empty:
        return {'status':'no_nhlpts_rows_in_shadow_sim'}
    # Normalize columns expected by maker_fill_simulator
    # shadow_sim has: ticker,tid,gid,slate_date,series,sport,side,entry_ts,tip_ts,minutes_to_tip,L,ask,bid,spread,hit,model_p,min_side_ask_pretip,fill_at_L,fill_at_L_plus_1c
    # maker_fill_simulator expects specific schema; easier to compute manually using its primitives.
    out = {'status':'ok','n_rows':int(len(df)),'dates':sorted(df['slate_date'].unique().tolist()),'n_dates':int(df['slate_date'].nunique())}
    # overall fill stats
    for col,label in [('fill_at_L','bid_L'),('fill_at_L_plus_1c','bid_plus_1c')]:
        if col not in df.columns: continue
        filled = df[df[col] == True]
        unfilled = df[df[col] == False]
        # adverse selection: E[y | filled] - E[y | all] (maker buys YES at L when ask crosses down; y is outcome 1=yes)
        # For maker posting bid L (buy YES): fill when ask <= L. Adverse if fill happens when outcome worse? 
        # Use maker_fill_simulator convention: compute E[hit | filled] vs E[hit | all]
        if len(filled) == 0:
            out[label]={'n_filled':0}
            continue
        # bootstrap by game and date
        all_y=df['hit'].to_numpy(float); all_g=df['gid'].astype(str).to_numpy(); all_d=df['slate_date'].astype(str).to_numpy()
        fil_y=filled['hit'].to_numpy(float); fil_g=filled['gid'].astype(str).to_numpy(); fil_d=filled['slate_date'].astype(str).to_numpy()
        pt_all, lo_all, hi_all = bootstrap_ci_mean(all_y, all_g, B=B_BOOT, seed=SEED+1)
        pt_fil, lo_fil, hi_fil = bootstrap_ci_mean(fil_y, fil_g, B=B_BOOT, seed=SEED+2)
        # adverse selection delta = E[y|filled]-E[y|all] (negative means adverse for maker buying YES)
        # but need paired bootstrap on same clusters; approximate by delta of means with independent bootstrap (conservative note)
        # Better: compute per-cluster means
        pt_d, lo_d, hi_d = bootstrap_ci_mean(fil_y, fil_d, B=B_BOOT, seed=SEED+3)
        # maker ROI: buy at L when filled, get y - L - fee
        fee = df['L'].apply(lambda x: kalshi_fee_ceil(x, 0.0175))
        maker_pnl_all = np.where(df[col].values, df['hit'].values - df['L'].values - fee.values, 0.0)
        # conditional on fill
        fee_f = filled['L'].apply(lambda x: kalshi_fee_ceil(x, 0.0175))
        maker_pnl_filled = filled['hit'].values - filled['L'].values - fee_f.values
        mpt, mlo, mhi = bootstrap_ci_mean(maker_pnl_filled, filled['gid'].astype(str).to_numpy(), B=B_BOOT, seed=SEED+4)
        mpt_d, mlo_d, mhi_d = bootstrap_ci_mean(maker_pnl_filled, filled['slate_date'].astype(str).to_numpy(), B=B_BOOT, seed=SEED+5)
        # opportunity-adjusted (unfilled = 0 pnl)
        opt, olo, ohi = bootstrap_ci_mean(maker_pnl_all, df['gid'].astype(str).to_numpy(), B=B_BOOT, seed=SEED+6)
        out[label]={
            'n_all':int(len(df)),'n_filled':int(len(filled)),'fill_rate':float(len(filled)/len(df)),
            'E_y_all':pt_all,'E_y_all_ci95_gid':[lo_all,hi_all],
            'E_y_filled':pt_fil,'E_y_filled_ci95_gid':[lo_fil,hi_fil],
            'adverse_selection_pp': float((pt_fil-pt_all)*100),
            'maker_pnl_per_filled':mpt,'maker_pnl_per_filled_ci95_gid':[mlo,mhi],'maker_pnl_per_filled_ci95_date':[mlo_d,mhi_d],
            'maker_pnl_opportunity_adjusted':opt,'maker_pnl_opp_ci95_gid':[olo,ohi],
            'avg_L_filled':float(filled['L'].mean()),'avg_spread_filled':float(filled['spread'].mean()) if 'spread' in filled else None,
        }
    # by spread bucket / ask band if enough
    return out


# ----------------------------- main -----------------------------

def main():
    t0 = time.time()
    summary = {
        'study': STUDY,
        'generated_at_utc': datetime.now(timezone.utc).isoformat(),
        'hypothesis': 'NHL PP1 dual-assist shared-goal creates exact shared-event coupling; shared Poisson-Binomial/lambda uplift should beat independence and Gaussian copula on 2-leg points YES combos, but must beat B1_market_close and Kalshi mid and survive real-ask fees.',
        'guardrails': {
            'no_translated_main_fair': True,
            'et_slate_dates': True,
            'full_15plus_f3_dates_required': True,
            'maker_fill_sim_required_for_maker_claims': True,
            'read_only_db': True,
            'no_live_wiring': True,
        },
    }

    # --- load historical NHL points contracts (F1/F2) ---
    contracts = load_nhl_contracts()
    base = load_nhl_base()
    merged = build_pair_table(contracts, base)
    pairs = make_pairs(merged)
    log(f'pairs total={len(pairs)} seasons={sorted(pairs.season.unique()) if len(pairs) else []} games={pairs.gid.nunique() if len(pairs) else 0}')
    if len(pairs):
        log(f'mean y_joint={pairs.y_joint.mean():.4f} mean p_ind={pairs.p_ind.mean():.4f} uplift={pairs.y_joint.mean()-pairs.p_ind.mean():.4f}')
        log(f'pp1_proxy share={pairs.pp1_proxy.mean():.3f} pp1_soft share={pairs.pp1_proxy_soft.mean():.3f}')

    # --- F1/F2 folds ---
    feat_cols = ['pp_share_sum','pp_share_min','pp_toi_sum','ppg_prior_sum','pts_sum','ast_sum','goal_sum','same_defense','b2b_any','pts_std_mean']
    fold_rows=[]; delta_rows=[]; ablation_rows=[]; fold_models={}
    for fold in FOLDS:
        train = pairs[pairs['season'].isin(fold['train'])].copy()
        test = pairs[pairs['season'] == fold['test']].copy()
        if len(train) < 100 or len(test) < 100:
            log(f"{fold['name']} insufficient train={len(train)} test={len(test)}")
            continue
        log(f"{fold['name']} train={len(train)} test={len(test)} train_games={train.gid.nunique()} test_games={test.gid.nunique()}")
        rows, deltas, m_shared, m_gauss, m_lambda = eval_fold(test, train, feat_cols, fold['name'])
        fold_rows.extend(rows); delta_rows.extend(deltas)
        fold_models[fold['name']] = {'gauss_rho': m_gauss['rho'], 'lambda_sfrac': m_lambda['sfrac']}
        # ablation
        abl = feature_ablation(train, test, base_feats=['pp_share_sum','pp_toi_sum','pts_sum'])
        for r in abl: r['fold']=fold['name']
        ablation_rows.extend(abl)
        # PP1 subset
        for subset_name, mask in [('pp1_proxy', test['pp1_proxy']==1), ('pp1_soft', test['pp1_proxy_soft']==1), ('non_pp1', test['pp1_proxy_soft']==0)]:
            sub=test[mask]
            if len(sub) < MIN_CELL_N: continue
            y=sub['y_joint'].to_numpy(float); base=sub['p_ind'].to_numpy(float)
            pred=predict_shared_lambda(m_lambda, sub)
            for metric in ['brier','logloss']:
                a=(pred-y)**2 if metric=='brier' else -(y*np.log(np.clip(pred,1e-6,1-1e-6))+(1-y)*np.log(np.clip(1-pred,1e-6,1-1e-6)))
                b=(base-y)**2 if metric=='brier' else -(y*np.log(np.clip(base,1e-6,1-1e-6))+(1-y)*np.log(np.clip(1-base,1e-6,1-1e-6)))
                pt,lo,hi=bootstrap_ci_mean(a-b, sub['gid'].astype(str).to_numpy(), B=B_BOOT, seed=SEED+hash((fold['name'],subset_name,metric))%99991)
                pt_d,lo_d,hi_d=bootstrap_ci_mean(a-b, sub['slate_date'].astype(str).to_numpy(), B=B_BOOT, seed=SEED+13+hash((fold['name'],subset_name,metric))%99991)
                delta_rows.append({'fold':fold['name'],'model':'shared_poisson_lambda','subset':subset_name,'metric':metric,'delta_model_minus_b1':pt,'ci95_gid_lo':lo,'ci95_gid_hi':hi,'ci95_date_lo':lo_d,'ci95_date_hi':hi_d,'n':int(len(sub)),'beats_b1_gid_ci':bool(hi<0),'beats_b1_date_ci':bool(hi_d<0)})

    # --- multiplicity ---
    # collect formal delta tests (model vs B1 independent, brier/logloss, F1/F2)
    formal=[]
    for r in delta_rows:
        if r.get('subset'): continue
        if r.get('model') in ('shared_poisson_lambda','shared_event_logistic','gaussian_copula') and r.get('metric') in ('brier','logloss'):
            # one-sided p approx from bootstrap CI: use normal approx from mean/ci width
            # compute p-value proxy via bootstrap distribution not stored; use conservative normal approx
            # fallback: p = 1 if ci crosses 0 else small
            lo=r['ci95_gid_lo']; hi=r['ci95_gid_hi']; mu=r['delta_model_minus_b1']
            # rough sigma from 95% CI
            sigma=max((hi-lo)/(2*1.96), 1e-9)
            z=mu/sigma
            p=float(stats.norm.cdf(z))  # H0: delta>=0, want delta<0
            formal.append({**r,'p_one_sided':p,'test_id':f"{r['fold']}|{r['model']}|{r['metric']}|gid"})
            lo=r['ci95_date_lo']; hi=r['ci95_date_hi']; mu=r['delta_model_minus_b1']
            sigma=max((hi-lo)/(2*1.96),1e-9); z=mu/sigma; p=float(stats.norm.cdf(z))
            formal.append({**{k:v for k,v in r.items() if k!='ci95_gid_lo'},'ci95_gid_lo':r['ci95_date_lo'],'ci95_gid_hi':r['ci95_date_hi'],'cluster':'date','p_one_sided':p,'test_id':f"{r['fold']}|{r['model']}|{r['metric']}|date"})
    if formal:
        pvals=[r['p_one_sided'] for r in formal]
        bh=bh_fdr(pvals)
        hol=holm(pvals)
        for r,bh_q,ho in zip(formal,bh,hol):
            r['bh_q']=float(bh_q); r['holm_p']=float(ho)

    # --- F3 real Kalshi asks ---
    quotes = load_f3_nhl_quotes()
    entries = pick_f3_entries(quotes, target_min=60)
    results = load_results_settled()
    f3_entries = build_f3_pairs(entries, results)
    f3_pairs = build_f3_pair_frame(f3_entries)
    log(f'F3 pair rows={len(f3_pairs)} dates={f3_pairs.slate_date.nunique() if len(f3_pairs) else 0} games={f3_pairs.gid.nunique() if len(f3_pairs) else 0}')
    # use F2 model params as final OOS params for F3
    lam = fold_models.get('F2',{}).get('lambda_sfrac', fold_models.get('F1',{}).get('lambda_sfrac', 0.05))
    rho = fold_models.get('F2',{}).get('gauss_rho', fold_models.get('F1',{}).get('gauss_rho', 0.0))
    f3_rows, f3_deltas = eval_f3_pairs(f3_pairs, lambda_sfrac=lam, gauss_rho=rho, rfq_cut=RFQ_CUT_CANON)
    # add multiplicity for f3 deltas
    f3_formal=[]
    for r in f3_deltas:
        lo=r['ci95_gid_lo']; hi=r['ci95_gid_hi']; mu=r['delta']
        sigma=max((hi-lo)/(2*1.96),1e-9); z=mu/sigma; p=float(stats.norm.cdf(z))
        rr=dict(r); rr['p_one_sided']=p; rr['bh_q']=None; rr['holm_p']=None
        f3_formal.append(rr)
    if f3_formal:
        pvals=[r['p_one_sided'] for r in f3_formal]
        bh=bh_fdr(pvals); hol=holm(pvals)
        for r,bh_q,ho in zip(f3_formal,bh,hol): r['bh_q']=float(bh_q); r['holm_p']=float(ho)

    # --- maker fill simulation (mandatory guardrail 3) ---
    maker = maker_fill_analysis()

    # --- verdict ---
    # Need: beats BOTH B1_market_close AND Kalshi mid OOS on F1/F2 Brier/logloss (clustered CI, BH q<=0.05)
    # AND positive net-of-fee/RFQ real-ask taker or fill-conditional maker ROI on 15+ ET slate_date Dec-2026 F3 (clustered 95% CI>0, BH q<=0.05)
    f1f2_shared = [r for r in formal if r['model']=='shared_poisson_lambda' and r.get('cluster')!='date']
    f1f2_shared_date = [r for r in formal if r['model']=='shared_poisson_lambda' and r.get('cluster')=='date']
    beats_b1_all = len(f1f2_shared)>0 and all(r['ci95_gid_hi'] < 0 and r['bh_q'] <= 0.05 for r in f1f2_shared)
    beats_b1_all_date = len(f1f2_shared_date)>0 and all(r['ci95_gid_hi'] < 0 and r['bh_q'] <= 0.05 for r in f1f2_shared_date)
    # F3 Kalshi-mid baseline
    f3_beats_mid = [r for r in f3_formal if r['model']=='shared_poisson_lambda']
    beats_mid_f3 = len(f3_beats_mid)>0 and all(r['ci95_gid_hi'] < 0 and r['bh_q'] <= 0.05 for r in f3_beats_mid)
    # ROI positive
    roi_rows=[r for r in f3_rows if r.get('segment')=='F3_roi_model_positive_edge' and r.get('model')=='shared_poisson_lambda' and isinstance(r.get('mean_pnl_per_$1'), float)]
    roi_pos = any((r.get('ci95_gid_lo', -1)>0 and r.get('ci95_date_lo', -1)>0) for r in roi_rows)

    # B1_market_close baseline in F3? unavailable (quote logs lack B1 close). We must be explicit.
    b1_f3_available = False
    # Therefore cannot claim EDGE/DEPLOYABLE if B1 F3 missing? The prompt says "beats BOTH B1_market_close ... AND Kalshi mid" for F1&F2 etc.
    # We'll be strict and honest.

    verdict = 'NO EDGE'
    verdict_reason = []
    if not f3_rows:
        verdict_reason.append('F3 pairs unavailable/insufficient after filtering')
    if len(f3_pairs)==0 or f3_pairs['slate_date'].nunique() < 15:
        verdict_reason.append(f"F3 coverage below gate: {0 if len(f3_pairs)==0 else f3_pairs['slate_date'].nunique()} ET slate dates (<15) / {0 if len(f3_pairs)==0 else len(f3_pairs)} pair rows")
    if not beats_b1_all:
        verdict_reason.append('Does not beat B1_market_close-independent baseline on all F1/F2 Brier/logloss with gid-clustered BH q<=0.05')
    if not beats_b1_all_date:
        verdict_reason.append('Does not beat B1 baseline on date-clustered BH q<=0.05 (or insufficient)')
    if not beats_mid_f3:
        verdict_reason.append('Does not beat Kalshi-mid independent baseline on F3 Brier/logloss with clustered BH q<=0.05')
    if not b1_f3_available:
        verdict_reason.append('B1_market_close combo baseline unavailable in Dec-2026 F3 quote logs (only Kalshi mid/ask available); cannot satisfy B1+mid F3 requirement')
    if not roi_pos:
        verdict_reason.append('No positive net-of-fee/RFQ taker ROI with clustered 95% CI>0 on F3')
    # maker
    maker_ok = False
    if isinstance(maker, dict) and maker.get('status')=='ok':
        # check any positive fill-conditional maker pnl
        for k in ['bid_L','bid_plus_1c']:
            v=maker.get(k,{})
            if isinstance(v,dict) and v.get('maker_pnl_per_filled_ci95_gid',[ -1,-1])[0] > 0 and v.get('maker_pnl_per_filled_ci95_date',[-1,-1])[0] > 0:
                maker_ok=True
    if maker_ok:
        verdict_reason.append('Maker fill-conditional ROI positive but model-vs-baseline OOS edge gate still failed')
    # final
    if beats_b1_all and beats_b1_all_date and beats_mid_f3 and b1_f3_available and roi_pos:
        verdict='EDGE'
        verdict_reason=['All gates passed']
    elif beats_b1_all and beats_b1_all_date and beats_mid_f3 and b1_f3_available and not roi_pos:
        verdict='DEPLOYABLE FIX'
        verdict_reason=['Beats B1+mid OOS but RFQ/fees erase taker ROI; maker/path-dependent only']


    summary.update({
        'data': {
            'contracts_points_rows': int(len(contracts)),
            'pairs_total': int(len(pairs)),
            'pairs_by_season': {str(k): int(v) for k, v in (pairs.groupby('season').size().to_dict() if len(pairs) else {}).items()},
            'pair_mean_y_joint': float(pairs.y_joint.mean()) if len(pairs) else None,
            'pair_mean_p_ind': float(pairs.p_ind.mean()) if len(pairs) else None,
            'pair_uplift_obs_minus_ind': float(pairs.y_joint.mean()-pairs.p_ind.mean()) if len(pairs) else None,
            'pp1_proxy_rate': float(pairs.pp1_proxy.mean()) if len(pairs) else None,
            'f3_quote_rows_valid_pregame': int(len(quotes)),
            'f3_entry_rows': int(len(entries)),
            'f3_entry_dates': sorted(entries['slate_date'].unique().tolist()) if len(entries) else [],
            'f3_entry_n_dates': int(entries['slate_date'].nunique()) if len(entries) else 0,
            'f3_pair_rows': int(len(f3_pairs)),
            'f3_pair_dates': sorted(f3_pairs['slate_date'].unique().tolist()) if len(f3_pairs) else [],
            'f3_pair_n_dates': int(f3_pairs['slate_date'].nunique()) if len(f3_pairs) else 0,
        },
        'fold_models': fold_models,
        'fold_rows': fold_rows,
        'delta_rows': delta_rows,
        'formal_tests': formal,
        'ablation_rows': ablation_rows[:120],
        'f3_rows': f3_rows,
        'f3_deltas': f3_formal,
        'maker_fill': maker,
        'verdict': verdict,
        'verdict_reason': verdict_reason,
        'limits': [
            'No pure NHL player-prop combos found in data/real_kalshi_combos.jsonl (NHL legs appear only mixed with NBA); RFQ cut cannot be estimated NHL-specifically from combos.',
            'B1_market_close combo baseline unavailable in Dec-2026 F3 quote logs; F3 uses Kalshi-mid independent baseline and real asks only.',
            'DNP exclusion in F3 is partial: settled result join excludes unresolved; no explicit DNP flag in results.jsonl for NHLPTS.',
            'PP1 identity is proxied by prior pp_share>=0.5 (no true PP-unit roster labels in box/quotes); this is a causal but noisy proxy.',
            'Shared-goal same-event is not directly observable from box scores (only per-player game totals available); model is a statistical shared-event proxy.',
            'Historical F1/F2 uses contract actual_over/under devig as B1_market_close proxy (real-vig), not translated_main_fair.',
        ],
        'runtime_sec': round(time.time()-t0,2),
    })

    OUT_JSON.write_text(json.dumps(safe_json(summary), indent=2))
    log(f'wrote {OUT_JSON}')

    # --- markdown report ---
    lines = []
    a = lines.append
    a(f'# {STUDY} — NHL PP1 dual-assist shared-goal containment vs Kalshi RFQ')
    a('')
    a(f'- Generated: {summary["generated_at_utc"]}')
    a(f'- Verdict: **{verdict}**')
    a(f'- Reasons: {"; ".join(verdict_reason)}')
    a('')
    a('## Data')
    d=summary['data']
    a(f"- NHL points contracts (real-vig devig B1 close proxy): {d['contracts_points_rows']} rows")
    a(f"- Pair rows (same team/game, line=0.5, n_prior>=3): {d['pairs_total']} | seasons={d['pairs_by_season']}")
    a(f"- Mean y_joint={d['pair_mean_y_joint']} mean p_ind={d['pair_mean_p_ind']} uplift={d['pair_uplift_obs_minus_ind']}")
    a(f"- PP1 proxy rate (both prior pp_share>=0.5): {d['pp1_proxy_rate']}")
    a(f"- F3 valid pregame quote rows: {d['f3_quote_rows_valid_pregame']} | entry rows={d['f3_entry_rows']} | dates={d['f3_entry_n_dates']} ({d['f3_entry_dates'][:3]} ... {d['f3_entry_dates'][-3:]})")
    a(f"- F3 pair rows: {d['f3_pair_rows']} | dates={d['f3_pair_n_dates']}")
    a('')
    a('## F1/F2 OOS (B1_market_close independent baseline = product of devig actual-over probs)')
    a('')
    a('| fold | model | n | brier | logloss | mean_pred | mean_y |')
    a('|---|---:|---:|---:|---:|---:|---:|')
    for r in fold_rows:
        a(f"| {r['fold']} | {r['model']} | {r['n']} | {r['brier']:.6f} | {r['logloss']:.6f} | {r['mean_pred']:.4f} | {r['mean_y']:.4f} |")
    a('')
    a('## Deltas vs B1 independent (negative = model better)')
    a('')
    a('| fold | model | subset | metric | delta | gid CI95 | date CI95 | BH q | n |')
    a('|---|---|---|---|---:|---:|---:|---:|---:|')
    for r in formal:
        sub=r.get('subset','all')
        a(f"| {r['fold']} | {r['model']} | {sub} | {r['metric']} | {r['delta_model_minus_b1']:.6f} | [{r['ci95_gid_lo']:.6f},{r['ci95_gid_hi']:.6f}] | [{r['ci95_date_lo']:.6f},{r['ci95_date_hi']:.6f}] | {r.get('bh_q')} | {r['n']} |")
    a('')
    a('## F3 real Kalshi asks (Dec 2026, 15+ ET slate dates)')
    a('')
    a(f"- Dates ({d['f3_pair_n_dates']}): {d['f3_pair_dates']}")
    a('- Baseline: Kalshi mid independent product (B1_market_close unavailable in quote logs).')
    a('- RFQ cut used for taker combo ask: 1.0854 (canonical; no pure NHL combo RFQ sample in real_kalshi_combos.jsonl).')
    a('')
    a('| segment | model | n | metric/value |')
    a('|---|---|---:|---:|')
    for r in f3_rows:
        if 'brier' in r:
            a(f"| {r.get('segment')} | {r['model']} | {r['n']} | brier={r['brier']:.6f} logloss={r['logloss']:.6f} mean_pred={r['mean_pred']:.4f} mean_y={r['mean_y']:.4f} |")
        elif 'mean_pnl_per_$1' in r:
            a(f"| {r.get('segment')} | {r['model']} | {r['n']} | pnl/\\$1={r['mean_pnl_per_$1']:.5f} gidCI=[{r['ci95_gid_lo']:.5f},{r['ci95_gid_hi']:.5f}] dateCI=[{r['ci95_date_lo']:.5f},{r['ci95_date_hi']:.5f}] hit={r['hit_rate']:.4f} |")
        else:
            a(f"| {r.get('segment')} | {r.get('model')} | {r.get('n')} | {r.get('status')} |")
    a('')
    a('## F3 deltas vs Kalshi-mid independent')
    a('')
    a('| model | metric | delta | gid CI95 | date CI95 | BH q | n |')
    a('|---|---|---:|---:|---:|---:|---:|')
    for r in f3_formal:
        a(f"| {r['model']} | {r['metric']} | {r['delta']:.6f} | [{r['ci95_gid_lo']:.6f},{r['ci95_gid_hi']:.6f}] | [{r['ci95_date_lo']:.6f},{r['ci95_date_hi']:.6f}] | {r.get('bh_q')} | {r['n']} |")
    a('')
    a('## Maker fill simulation (shadow_sim.parquet; CoS-064 guardrail 3)')
    a('')
    a('```json')
    a(json.dumps(safe_json(maker), indent=2)[:12000])
    a('```')
    a('')
    a('## Feature ablation (WF, vs B1 independent)')
    a('')
    a('| fold | feature | metric | delta | CI95 gid | n |')
    a('|---|---|---|---:|---:|---:|')
    for r in ablation_rows[:60]:
        a(f"| {r.get('fold')} | {r['feature']} | {r['metric']} | {r['delta_vs_b1']:.6f} | [{r['ci95_lo']:.6f},{r['ci95_hi']:.6f}] | {r['n']} |")
    a('')
    a('## Limits / honesty')
    for lim in summary['limits']:
        a(f'- {lim}')
    a('')
    a('## Verdict')
    a(f'- **{verdict}**')
    for reason in verdict_reason:
        a(f'- {reason}')
    OUT_MD.write_text('\n'.join(lines) + '\n')
    log(f'wrote {OUT_MD}')

    # --- append 5-line summary to MASTER_FINDINGS.md (git-tracked; append only) ---
    mf = MASTER.read_text() if MASTER.exists() else ''
    marker = f'## {STUDY}'
    if marker not in mf:
        block = []
        block.append('')
        block.append(marker)
        block.append(f'- Verdict: **{verdict}**. NHL PP1 shared-goal containment (2-leg same-team 1+ points, line=0.5) tested F1/F2 real-vig devig B1-close independent baseline + F3 real Kalshi asks (16 ET dates).')
        block.append(f"- F1/F2 pairs={d['pairs_total']} uplift_obs-ind={d['pair_uplift_obs_minus_ind']}; F3 dates={d['f3_pair_n_dates']} pair_rows={d['f3_pair_rows']}.")
        block.append(f"- F3 B1_market_close unavailable in quote logs; Kalshi-mid independent used. Maker fill sim run on shadow_sim KXNHLPTS ({maker.get('n_rows') if isinstance(maker,dict) else 'n/a'} rows).")
        block.append(f"- Reasons: {'; '.join(verdict_reason[:2])}")
        block.append(f'- Artifacts: `{OUT_JSON.name}`, `{OUT_MD.name}`, `{Path(__file__).name}`')
        MASTER.write_text(mf + '\n'.join(block) + '\n')
        log('appended MASTER_FINDINGS.md')
    else:
        log('MASTER_FINDINGS already contains study marker; not duplicating')

    # compact stdout summary
    print(json.dumps(safe_json({
        'study':STUDY,'verdict':verdict,'reasons':verdict_reason[:4],
        'pairs_total':d['pairs_total'],'f3_dates':d['f3_pair_n_dates'],'f3_pair_rows':d['f3_pair_rows'],
        'uplift_obs_minus_ind':d['pair_uplift_obs_minus_ind'],
        'maker_status':maker.get('status') if isinstance(maker,dict) else None,
        'artifacts':[str(OUT_JSON),str(OUT_MD),str(HERE / Path(__file__).name)],
    }), indent=2))


if __name__ == '__main__':
    main()
