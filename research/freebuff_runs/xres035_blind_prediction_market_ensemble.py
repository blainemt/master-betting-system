#!/usr/bin/env python3
"""
XRES-035: Blind Internal Prediction-Market Sub-Model Ensemble
(Bankroll Weighting & Bankruptcy Pruning)

Strict chronological walk-forward aggregation of sub-model probabilities.
Pure Python + DuckDB + NumPy + SciPy. All DB access is avoided (only derived
parquet files are read). Writes only compact JSON/MD deliverables.

Guardrails:
- No DB writes / no DB reads (uses existing derived parquet files).
- Strict causal wealth updates: weights for slate date d use only outcomes
  resolved on dates strictly before d.
- ROI is taker-at-ask on real-vig rows only (ask > fair); zero-vig
  translated_main_fair / fair==ask rows are excluded. No maker claims.
- No EDGE=True claim; verdict is about probabilistic skill (Brier/log-loss/ECE).
"""
import os, json, time, math, warnings
import numpy as np
import duckdb
from scipy.special import expit, ndtr
from scipy.stats import norm

warnings.filterwarnings('ignore')
OUT = os.path.dirname(os.path.abspath(__file__))
SEED = 20261224
FEE_RATE = 0.07
B_BOOT = 600

def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)

def clip01(p, eps=1e-4):
    return np.clip(np.asarray(p, float), eps, 1.0 - eps)

def logit(p):
    p = clip01(p)
    return np.log(p / (1.0 - p))

# ----------------------------- metrics -----------------------------
def brier(y, p):
    y = np.asarray(y, float); p = np.asarray(p, float)
    return float(np.mean((p - y) ** 2))

def logloss(y, p):
    y = np.asarray(y, float); p = clip01(p)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))

def ece(y, p, bins=10):
    y = np.asarray(y, float); p = clip01(p)
    edges = np.linspace(0.0, 1.0, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1]), 0, bins - 1)
    tot = 0.0
    n = len(y)
    for b in range(bins):
        m = idx == b
        if m.sum() == 0: continue
        tot += m.sum() / n * abs(p[m].mean() - y[m].mean())
    return float(tot)

def accuracy(y, p):
    y = np.asarray(y, float); p = np.asarray(p, float)
    return float(np.mean((p >= 0.5).astype(float) == y))

def hit_side(y, p):
    y = np.asarray(y, float); p = np.asarray(p, float)
    return float(np.mean(np.where(p >= 0.5, y, 1.0 - y)))

def fee_per_contract(p, fee_rate=FEE_RATE):
    p = clip01(p)
    return fee_rate * p * (1.0 - p)

def metric_pack(y, p):
    y = np.asarray(y, float); p = np.asarray(p, float)
    return {
        'n': int(len(y)),
        'brier': brier(y, p),
        'logloss': logloss(y, p),
        'ece': ece(y, p),
        'accuracy': accuracy(y, p),
        'hit_rate_yes': float(np.mean(y)),
        'mean_p': float(np.mean(p)),
    }

# ----------------------------- data loading -----------------------------
SCORED_CANDIDATES = [
    'p_prior', 'p_param', 'p_logit', 'p_xgb_tail', 'p_lgbm_tail',
    'p_mono_xgb_tail', 'p_mono_lgbm_tail', 'p_xgb_count', 'p_lgbm_count',
    'p_mono_xgb_count', 'p_mono_lgbm_count', 'p_logit_resid', 'p_xgb_resid',
    'p_lgbm_resid', 'p_provided_model'
]

NBA_CANDIDATES = [
    ('p_market', 'raw', 'market_model'),
    ('p_raw', 'raw', 'raw_component'),
    ('pred_mono_lgb', 'inv', 'mono_lgb_tail'),
    ('pred_mono_xgb', 'inv', 'mono_xgb_tail'),
    ('pred_unconstrained_lgb', 'inv', 'unconstrained_lgb'),
    ('pred_logistic', 'inv', 'logistic_offset'),
]

def make_data_bundle(sport, season):
    """Return dict of arrays for one sport-season (side YES only)."""
    con = duckdb.connect()
    if sport in ('NHL', 'NFL', 'NCAAB'):
        f = os.path.join(OUT, f'fs_parlay_scored_{sport.lower()}.parquet')
        if not os.path.exists(f):
            con.close(); return None
        cols = ['date', 'gid', 'entity', 'market', 'line', 'side', 'ask', 'fair',
                'hit', 'price_source'] + SCORED_CANDIDATES
        sel = ','.join(cols)
        df = con.execute(
            f"SELECT {sel} FROM read_parquet('{f}') WHERE season = ? AND side = 'YES'",
            [season]).df()
        if len(df) == 0:
            con.close(); return None
        # available columns (>=99% non-null)
        avail = [c for c in SCORED_CANDIDATES if df[c].notna().mean() >= 0.99]
        # dedupe identical columns
        keep = []
        for c in avail:
            v = df[c].to_numpy(float)
            if any(np.nanmax(np.abs(v - df[k].to_numpy(float))) < 1e-7 for k in keep):
                continue
            keep.append(c)
        names = [c[2:] for c in keep] + ['market_fair']
        P = np.column_stack([clip01(df[c].to_numpy(float)) for c in keep] +
                            [clip01(df['fair'].to_numpy(float))])
        y = df['hit'].to_numpy(float)
        dates = df['date'].astype(str).to_numpy()
        gids = df['gid'].astype(str).to_numpy()
        ask = df['ask'].to_numpy(float)
        fair = df['fair'].to_numpy(float)
        psrc = df['price_source'].astype(str).to_numpy()
        # real-vig gate: only rows with ask > fair and non-synthetic source
        real_vig = (np.isfinite(ask) & np.isfinite(fair) & (ask > fair + 1e-9) &
                    ~np.isin(psrc, ['translated_main_fair', 'kalshi_ask']))
    elif sport == 'NBA':
        f = os.path.join(OUT, 'fbq002_oos_NBA_YES.parquet')
        if not os.path.exists(f):
            con.close(); return None
        df = con.execute(f"""
            SELECT date, gid, market, line, side, hit,
                   p_market, p_raw, pred_mono_lgb, pred_mono_xgb,
                   pred_unconstrained_lgb, pred_logistic
            FROM read_parquet('{f}') WHERE season = ? AND side = 'YES'
        """, [season]).df()
        if len(df) == 0:
            con.close(); return None
        names, cols_p = [], []
        for c, mode, nm in NBA_CANDIDATES:
            v = df[c].to_numpy(float)
            if mode == 'inv': v = 1.0 - v
            cols_p.append(clip01(v)); names.append(nm)
        P = np.column_stack(cols_p)
        y = df['hit'].to_numpy(float)
        dates = df['date'].astype(str).to_numpy()
        gids = df['gid'].astype(str).to_numpy()
        # NBA ROI is intentionally NOT computed: fbq002 has no ask price, and a
        # key-level join to fs_parlay_legs consensus_main is probability-
        # inconsistent (e.g., fbq002 p_market~0.95 vs joined fair~0.40).
        # Excluding it avoids any synthetic/mispriced ROI claim.
        ask = np.full(len(df), np.nan)
        fair = np.full(len(df), np.nan)
        psrc = np.full(len(df), 'not_available_for_fbq002', dtype=object)
        real_vig = np.zeros(len(df), bool)
    else:
        con.close(); return None
    con.close()
    # sort chronologically
    order = np.argsort(dates, kind='stable')
    bundle = {
        'sport': sport, 'season': season,
        'date': dates[order], 'gid': gids[order], 'y': y[order],
        'P': P[order], 'model_names': names,
        'ask': ask[order], 'fair': fair[order],
        'price_source': psrc[order], 'real_vig': real_vig[order],
    }
    return bundle

def concat_bundles(bundles):
    if len(bundles) == 1: return bundles[0]
    names = bundles[0]['model_names']
    for b in bundles[1:]:
        assert b['model_names'] == names, (b['model_names'], names)
    out = {'sport': bundles[0]['sport'], 'season': '+'.join(b['season'] for b in bundles)}
    for k in ['date', 'gid', 'y', 'ask', 'fair', 'price_source', 'real_vig']:
        out[k] = np.concatenate([b[k] for b in bundles])
    out['P'] = np.vstack([b['P'] for b in bundles])
    out['model_names'] = names
    order = np.argsort(out['date'], kind='stable')
    out['date'] = out['date'][order]; out['gid'] = out['gid'][order]
    out['y'] = out['y'][order]; out['ask'] = out['ask'][order]
    out['fair'] = out['fair'][order]; out['price_source'] = out['price_source'][order]
    out['real_vig'] = out['real_vig'][order]; out['P'] = out['P'][order]
    return out

def day_groups(dates):
    uniq = np.unique(dates)  # sorted
    # dates already sorted
    starts = np.searchsorted(dates, uniq, side='left')
    ends = np.searchsorted(dates, uniq, side='right')
    groups = [np.arange(s, e) for s, e in zip(starts, ends)]
    return uniq.tolist(), groups

# ----------------------------- dynamic ensemble -----------------------------
def market_q_for(bundle):
    if bundle['sport'] == 'NBA':
        # use market model prob as q (first sub-model = p_market)
        return clip01(bundle['P'][:, 0])
    return clip01(bundle['fair'])

def run_dynamic(bundle, cfg, store=False, track_timeline=False):
    P = bundle['P']; y = bundle['y']; n, M = P.shape
    logP = np.log(P); log1mP = np.log1p(-P); logitP = logit(P)
    dates, groups = day_groups(bundle['date'])
    q = market_q_for(bundle)
    space = cfg['space']; method = cfg['method']
    W = np.ones(M, float)
    p_hat = np.empty(n, float)
    w_rows = np.empty((n, M), np.float32) if store else None
    bankrupt_date = [None] * M
    bankrupt_day = [-1] * M
    min_w = np.ones(M, float); min_w_date = [dates[0]] * M
    days_at_floor = np.zeros(M, int)
    timeline_new = []
    snapshots = [] if track_timeline else None
    w_min = float(cfg.get('w_min', 0.0))
    rebirth = float(cfg.get('rebirth', 0.0))
    eta = float(cfg.get('eta', 1.0))
    f = float(cfg.get('f', 0.25))
    for d, idx in enumerate(groups):
        s = W.sum()
        w = W / s if s > 0 else np.full(M, 1.0 / M)
        if store:
            w_rows[idx, :] = w.astype(np.float32)
        if space == 'linear':
            ph = P[idx] @ w
        else:
            ph = expit(logitP[idx] @ w)
        p_hat[idx] = ph
        yd = y[idx]
        if method == 'hedge':
            dlog = (yd @ logP[idx]) + ((1.0 - yd) @ log1mP[idx])
            logW = np.log(np.maximum(W, 1e-300)) + dlog
            logW = eta * (logW - np.max(logW))
            W = np.exp(logW)
        else:
            pd = P[idx]; qd = q[idx][:, None]
            above = pd > qd
            s_stake = np.where(above,
                               f * (pd - qd) / np.maximum(1.0 - qd, 1e-6),
                               f * (qd - pd) / np.maximum(qd, 1e-6))
            s_stake = np.clip(s_stake, 0.0, f)
            ycol = yd[:, None]
            mult = np.where(above,
                            1.0 - s_stake + s_stake * (ycol / qd),
                            1.0 - s_stake + s_stake * ((1.0 - ycol) / np.maximum(1.0 - qd, 1e-6)))
            mult = np.maximum(mult, 1e-12)
            W = W * np.exp(np.sum(np.log(mult), axis=0))
        wmax = W.max()
        if wmax > 0:
            W = W / wmax
        # record min wealth before floor
        lower = W < min_w
        for j in np.where(lower)[0]:
            min_w[j] = W[j]; min_w_date[j] = dates[d]
        # bankruptcy detection (pre-floor/prer rebirth)
        newly = (W <= w_min + 1e-9) & np.array([b is None for b in bankrupt_date])
        if newly.any():
            ev = []
            for j in np.where(newly)[0]:
                bankrupt_date[j] = dates[d]; bankrupt_day[j] = d
                ev.append(bundle['model_names'][j])
            timeline_new.append({'date': dates[d], 'newly_bankrupt': ev})
        days_at_floor += (W <= w_min + 1e-9).astype(int)
        W = np.maximum(W, w_min)
        if rebirth > 0:
            dead = W <= w_min + 1e-9
            W[dead] = W[dead] + rebirth
        if track_timeline:
            snapshots.append((dates[d], W.copy()))
    s = W.sum()
    final_w = W / s if s > 0 else np.full(M, 1.0 / M)
    res = {
        'p_hat': p_hat,
        'weights_rows': w_rows,
        'final_weights': final_w,
        'final_wealth': W.copy(),
        'bankrupt_date': bankrupt_date,
        'min_w': min_w, 'min_w_date': min_w_date,
        'days_at_floor': days_at_floor,
        'timeline_new': timeline_new,
        'snapshots': snapshots,
        'day_dates': dates,
    }
    return res

# ----------------------------- baselines -----------------------------
def fit_logistic_l2(X, y, lam=1.0, iters=30):
    """IRLS logistic with L2 on slopes, unpenalized intercept."""
    X = np.asarray(X, float); y = np.asarray(y, float)
    n, k = X.shape
    Xd = np.column_stack([np.ones(n), X])
    D = np.eye(k + 1); D[0, 0] = 0.0
    beta = np.zeros(k + 1)
    for _ in range(iters):
        eta = Xd @ beta
        mu = expit(eta)
        w = np.maximum(mu * (1.0 - mu), 1e-6)
        z = eta + (y - mu) / w
        A = Xd.T @ (Xd * w[:, None]) + lam * D
        b = Xd.T @ (w * z)
        try:
            beta_new = np.linalg.solve(A, b)
        except np.linalg.LinAlgError:
            beta_new = np.linalg.lstsq(A, b, rcond=None)[0]
        if np.max(np.abs(beta_new - beta)) < 1e-7:
            beta = beta_new; break
        beta = beta_new
    return beta

def predict_logistic(beta, X):
    X = np.asarray(X, float)
    Xd = np.column_stack([np.ones(len(X)), X])
    return expit(Xd @ beta)

def static_meta_fit_predict(bundle, train_mask, eval_mask):
    X = logit(bundle['P'])
    y = bundle['y']
    if train_mask.sum() < 200 or len(np.unique(y[train_mask])) < 2:
        return None
    beta = fit_logistic_l2(X[train_mask], y[train_mask], lam=1.0)
    return predict_logistic(beta, X[eval_mask])

def best_single_col(bundle, mask):
    y = bundle['y'][mask]; P = bundle['P'][mask]
    bs = [(brier(y, P[:, j]), j) for j in range(P.shape[1])]
    bs.sort()
    return bs[0][1]

# ----------------------------- stats tests -----------------------------
def dm_test(daily_diff):
    """Diebold-Mariano on daily mean loss differences with Newey-West HAC."""
    d = np.asarray(daily_diff, float)
    d = d[np.isfinite(d)]
    T = len(d)
    if T < 5: return {'dm_t': np.nan, 'p_dm': np.nan, 'mean_diff': float(np.mean(d)) if T else np.nan, 'n_days': int(T)}
    dbar = float(np.mean(d))
    L = min(7, max(0, int(4 * (T / 100.0) ** (2.0 / 9.0))))
    u = d - dbar
    g0 = float(np.dot(u, u) / T)
    var_hac = g0
    for l in range(1, L + 1):
        gl = float(np.dot(u[l:], u[:-l]) / T)
        var_hac += 2.0 * (1.0 - l / (L + 1.0)) * gl
    var_hac = max(var_hac, 1e-18)
    se = math.sqrt(var_hac / T)
    t = dbar / se if se > 0 else np.nan
    p = float(2.0 * (1.0 - ndtr(abs(t)))) if np.isfinite(t) else np.nan
    return {'dm_t': float(t), 'p_dm': p, 'mean_diff': dbar, 'n_days': int(T), 'nw_lag': int(L)}

def paired_cluster_boot(diff, clusters, B=B_BOOT, seed=SEED):
    diff = np.asarray(diff, float); clusters = np.asarray(clusters)
    codes, uniq = np.unique(clusters, return_inverse=True)
    G = len(codes)
    if G < 4:
        return {'delta': float(np.mean(diff)), 'ci_lo': np.nan, 'ci_hi': np.nan, 'p_boot': np.nan}
    s = np.bincount(uniq, weights=diff, minlength=G)
    c = np.bincount(uniq, minlength=G).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    sb = s[idx].sum(axis=1); cb = c[idx].sum(axis=1)
    db = sb / np.maximum(cb, 1e-9)
    delta = float(s.sum() / c.sum())
    se = float(np.std(db, ddof=1))
    z = delta / se if se > 0 else np.nan
    p = float(2.0 * (1.0 - ndtr(abs(z)))) if np.isfinite(z) else np.nan
    return {'delta': delta, 'ci_lo': float(np.percentile(db, 2.5)),
            'ci_hi': float(np.percentile(db, 97.5)), 'p_boot': p,
            'n_clusters': int(G)}

def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0: return q
    pv = p[ok]; order = np.argsort(pv); m = len(pv)
    ranked = np.empty(m)
    running = 0.0
    for i, oi in enumerate(order):
        val = (m - i) * pv[oi]
        running = max(running, val)
        ranked[i] = min(1.0, running)
    out = np.empty(m); out[order] = ranked; q[ok] = out
    return q

def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0: return q
    pv = p[ok]; order = np.argsort(pv); m = len(pv)
    ranked = pv[order] * m / np.arange(1, m + 1)
    for i in range(m - 2, -1, -1):
        ranked[i] = min(ranked[i], ranked[i + 1])
    ranked = np.clip(ranked, 0.0, 1.0)
    out = np.empty(m); out[order] = ranked; q[ok] = out
    return q

# ----------------------------- ROI -----------------------------
def roi_taker(bundle, p, mask, sel_rule='p_gt_ask'):
    ask = bundle['ask']; y = bundle['y']
    ok = mask & bundle['real_vig'] & np.isfinite(ask)
    if sel_rule == 'p_gt_ask':
        sel = ok & (p > ask)
    elif sel_rule == 'p_gt_ask_plus_5c':
        sel = ok & (p > ask + 0.05)
    elif sel_rule == 'all':
        sel = ok
    else:
        sel = ok
    n = int(sel.sum())
    if n == 0:
        return {'n_bets': 0, 'roi_pct': np.nan, 'hit_rate': np.nan, 'avg_ask': np.nan,
                'profit_per_contract': np.nan, 'n_available_realvig': int(ok.sum())}
    a = ask[sel]; yy = y[sel]
    fee = fee_per_contract(a)
    profit = yy * (1.0 - a) - (1.0 - yy) * a - fee
    staked = float(a.sum())
    return {
        'n_bets': n,
        'roi_pct': float(100.0 * profit.sum() / max(staked, 1e-9)),
        'hit_rate': float(yy.mean()),
        'avg_ask': float(a.mean()),
        'profit_per_contract': float(profit.mean()),
        'n_available_realvig': int(ok.sum()),
    }

def roi_cluster_ci(bundle, p, mask, B=300, seed=SEED):
    ask = bundle['ask']; y = bundle['y']; gid = bundle['gid']
    ok = mask & bundle['real_vig'] & np.isfinite(ask) & (p > ask)
    if ok.sum() < 30:
        return {'ci_lo_pct': np.nan, 'ci_hi_pct': np.nan}
    a = ask[ok]; yy = y[ok]; g = gid[ok]
    profit = yy * (1.0 - a) - (1.0 - yy) * a - fee_per_contract(a)
    codes, uniq = np.unique(g, return_inverse=True)
    G = len(codes)
    if G < 4: return {'ci_lo_pct': np.nan, 'ci_hi_pct': np.nan}
    sp = np.bincount(uniq, weights=profit, minlength=G)
    sa = np.bincount(uniq, weights=a, minlength=G)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    pb = sp[idx].sum(axis=1) / np.maximum(sa[idx].sum(axis=1), 1e-9)
    return {'ci_lo_pct': float(100.0 * np.percentile(pb, 2.5)),
            'ci_hi_pct': float(100.0 * np.percentile(pb, 97.5))}

# ----------------------------- poison-leg analysis -----------------------------
def poison_analysis(P, w_ens, p_ens, y, gids, high_conv_frac=0.25, agree_sd=0.05):
    """Poison-leg isolation test on the equal-weight high-conviction baseline
    definition (top quartile |p_eq-0.5|); compare with dynamic wealthy agreement."""
    n, M = P.shape
    active = (w_ens.sum(axis=0) > 0)
    if not active.any(): active = np.ones(M, bool)
    w_eq = active.astype(float) / active.sum()
    p_eq_lin = P @ w_eq
    mu_ens = np.sum(P * w_ens, axis=1)
    sd_ens = np.sqrt(np.maximum(np.sum(w_ens * (P - mu_ens[:, None]) ** 2, axis=1), 0.0))
    sd_eq = np.sqrt(np.maximum(np.sum(w_eq[None, :] * (P - p_eq_lin[:, None]) ** 2, axis=1), 0.0))
    conv_eq = np.abs(p_eq_lin - 0.5)
    thr_eq = float(np.quantile(conv_eq, 1.0 - high_conv_frac))
    H = conv_eq >= thr_eq
    thr_hi = float(np.quantile(sd_eq[H], 0.75)) if H.any() else 0.0
    thr_lo = float(np.quantile(sd_eq[H], 0.25)) if H.any() else 0.0
    A = H & (sd_ens <= agree_sd)     # dynamic high-conviction wealthy agreement
    B = H                            # equal-weight high-conviction consensus pool
    C = H & (sd_eq >= thr_hi)        # equal-weight high-conviction high disagreement
    D = H & (sd_eq <= thr_lo)        # equal-weight high-conviction low disagreement
    def pack(mask, p, sd):
        if mask.sum() == 0:
            return {'n': 0, 'hit_rate': np.nan, 'bust_rate': np.nan, 'brier': np.nan,
                    'mean_conv': np.nan, 'mean_disagreement_sd': np.nan}
        yy = y[mask]; pp = p[mask]
        hs = np.where(pp >= 0.5, yy, 1.0 - yy)
        return {
            'n': int(mask.sum()),
            'hit_rate': float(hs.mean()),
            'bust_rate': float(1.0 - hs.mean()),
            'brier': float(np.mean((pp - yy) ** 2)),
            'mean_conv': float(np.mean(np.abs(pp - 0.5))),
            'mean_disagreement_sd': float(np.mean(sd[mask])),
        }
    res = {
        'dynamic_highconv_agreement': pack(A, p_ens, sd_ens),
        'equalweight_highconv_consensus': pack(B, p_eq_lin, sd_eq),
        'dynamic_on_highconv_consensus_rows': pack(B, p_ens, sd_ens),
        'equalweight_highconv_high_disagreement': pack(C, p_eq_lin, sd_eq),
        'dynamic_ensemble_on_high_disagreement_rows': pack(C, p_ens, sd_ens),
        'equalweight_highconv_low_disagreement': pack(D, p_eq_lin, sd_eq),
        'dynamic_on_highconv_low_disagreement_rows': pack(D, p_ens, sd_ens),
    }
    uniq, codes_full = np.unique(gids.astype(str), return_inverse=True)
    codes_full = np.asarray(codes_full, dtype=np.int64)
    G = len(uniq)
    def _hits(p):
        return np.where(p >= 0.5, y, 1.0 - y).astype(float)
    def cluster_diff(mask1, values1, mask2, values2):
        if G < 4 or mask1.sum() == 0 or mask2.sum() == 0:
            return {'diff': np.nan, 'ci_lo': np.nan, 'ci_hi': np.nan, 'p_boot': np.nan}
        i1 = codes_full[mask1]; i2 = codes_full[mask2]
        v1 = np.asarray(values1, float); v2 = np.asarray(values2, float)
        s1 = np.bincount(i1, weights=v1, minlength=G); c1 = np.bincount(i1, minlength=G).astype(float)
        s2 = np.bincount(i2, weights=v2, minlength=G); c2 = np.bincount(i2, minlength=G).astype(float)
        rng = np.random.default_rng(SEED)
        idx = rng.integers(0, G, size=(B_BOOT, G))
        m1 = s1[idx].sum(axis=1) / np.maximum(c1[idx].sum(axis=1), 1e-9)
        m2 = s2[idx].sum(axis=1) / np.maximum(c2[idx].sum(axis=1), 1e-9)
        db = m1 - m2
        d0 = float(v1.mean() - v2.mean())
        se = float(np.std(db, ddof=1))
        z = d0 / se if se > 0 else np.nan
        p = float(2.0 * (1.0 - ndtr(abs(z)))) if np.isfinite(z) else np.nan
        return {'diff': d0, 'ci_lo': float(np.percentile(db, 2.5)),
                'ci_hi': float(np.percentile(db, 97.5)), 'p_boot': p}
    hs_ens = _hits(p_ens); hs_eq = _hits(p_eq_lin)
    se_ens = (p_ens - y) ** 2; se_eq = (p_eq_lin - y) ** 2
    top = {
        'thresholds': {'high_conv_frac': high_conv_frac,
                       'conv_eq_q75': thr_eq,
                       'agreement_sd_threshold': agree_sd,
                       'eq_disagreement_q75': thr_hi,
                       'eq_disagreement_q25': thr_lo},
        'diff_dynamic_agreement_vs_equalweight_consensus': cluster_diff(A, hs_ens[A], B, hs_eq[B]),
        'diff_dynamic_vs_equalweight_on_highconv_hit': cluster_diff(B, hs_ens[B], B, hs_eq[B]),
        'diff_dynamic_vs_equalweight_on_highconv_brier': cluster_diff(B, se_ens[B], B, se_eq[B]),
        'diff_equalweight_low_vs_high_disagreement_hit': cluster_diff(D, hs_eq[D], C, hs_eq[C]),
        'diff_dynamic_vs_equalweight_on_high_disagreement_hit': cluster_diff(C, hs_ens[C], C, hs_eq[C]),
        'diff_dynamic_vs_equalweight_brier_on_high_disagreement': cluster_diff(C, se_ens[C], C, se_eq[C]),
    }
    top.update(res)
    return top

# ----------------------------- main -----------------------------
def main():
    t0 = time.time()
    log('XRES-035 starting; cwd', OUT)
    # data inventory
    seasons = ['2024-25', '2025-26']
    sports = ['NHL', 'NFL', 'NCAAB', 'NBA']
    bundles = {}
    for sp in sports:
        for se in seasons:
            b = make_data_bundle(sp, se)
            if b is not None:
                bundles[(sp, se)] = b
                log(f'loaded {sp} {se}: n={len(b["y"])} M={b["P"].shape[1]} models={b["model_names"]}')
    # ---------------- tuning on 2024-25 (dev season) ----------------
    configs = []
    for space in ['linear', 'logit']:
        for eta in [0.10, 0.25, 0.50, 1.00]:
            for w_min in [0.0, 0.05, 0.15]:
                for rebirth in [0.0, 0.01]:
                    configs.append({'method': 'hedge', 'space': space, 'eta': eta,
                                    'w_min': w_min, 'rebirth': rebirth})
        for f in [0.10, 0.25, 0.50]:
            for w_min in [0.0, 0.05, 0.15]:
                for rebirth in [0.0, 0.01]:
                    configs.append({'method': 'kelly', 'space': space, 'f': f,
                                    'w_min': w_min, 'rebirth': rebirth})
    tune_bundles = [bundles[(sp, '2024-25')] for sp in ['NHL', 'NFL', 'NBA'] if (sp, '2024-25') in bundles]
    log(f'tuning on 2024-25 across {[b["sport"] for b in tune_bundles]}, {len(configs)} configs')
    tune_rows = []
    for ci, cfg in enumerate(configs):
        sport_briers = []
        sport_lls = []
        for b in tune_bundles:
            r = run_dynamic(b, cfg, store=False)
            sport_briers.append(brier(b['y'], r['p_hat']))
            sport_lls.append(logloss(b['y'], r['p_hat']))
        tune_rows.append({
            'cfg': cfg,
            'mean_sport_brier': float(np.mean(sport_briers)),
            'mean_sport_logloss': float(np.mean(sport_lls)),
            'sport_brier': {b['sport']: float(x) for b, x in zip(tune_bundles, sport_briers)},
        })
    tune_rows.sort(key=lambda r: (r['mean_sport_brier'], r['mean_sport_logloss']))
    best_cfg = tune_rows[0]['cfg']
    log('selected config:', json.dumps(best_cfg), 'brier', round(tune_rows[0]['mean_sport_brier'], 6))
    # reference equal weight on 2024-25 tuning
    eq_tune_briers = []
    for b in tune_bundles:
        p_eq = b['P'].mean(axis=1)
        eq_tune_briers.append(brier(b['y'], p_eq))
    log('equal-weight 2024-25 mean sport brier', round(float(np.mean(eq_tune_briers)), 6))

    # ---------------- final chronological runs per sport ----------------
    dyn_results = {}   # (sport, season) -> dict
    for sp in sports:
        avail = [(sp, se) for se in seasons if (sp, se) in bundles]
        if not avail: continue
        if len(avail) == 2 and sp != 'NCAAB':
            full = concat_bundles([bundles[(sp, '2024-25')], bundles[(sp, '2025-26')]])
        else:
            full = bundles[avail[-1]]
        r = run_dynamic(full, best_cfg, store=True, track_timeline=True)
        # map back to seasons
        date_arr = full['date']; y_arr = full['y']
        # seasons present via original bundle date ranges
        for se in seasons:
            if (sp, se) not in bundles: continue
            se_dates = set(bundles[(sp, se)]['date'].tolist())
            m = np.array([d in se_dates for d in date_arr])
            dyn_results[(sp, se)] = {
                'full_bundle': full, 'mask_in_full': m,
                'p_hat_all': r['p_hat'], 'weights_all': r['weights_rows'],
                'run': r,
            }
        # store full run per sport for bankruptcy/timeline
        dyn_results[(sp, 'FULL_RUN')] = {
            'bundle': full, 'p_hat': r['p_hat'], 'weights': r['weights_rows'],
            'run': r, 'model_names': full['model_names'],
        }

    # ---------------- build evaluation segments ----------------
    # Segment definitions:
    # dev_2425: 2024-25 last 70% dates per sport; static trained on first 30%
    # heldout_2526: 2025-26; static trained on 2024-25 full for NHL/NFL/NBA,
    #               NCAAB first 30% of 2025-26 and evaluated on last 70%
    # pooled_oos: concatenation of dev_2425 + heldout_2526
    segments = {'dev_2425': [], 'heldout_2526': [], 'pooled_oos': []}
    seg_meta = {}

    def season_cutoff_dates(p, season):
        bs = bundles.get((p, season))
        if bs is None: return None, None
        ud = np.unique(bs['date'])
        cut_idx = max(1, int(round(0.30 * len(ud))))
        cutoff = ud[min(cut_idx, len(ud) - 1)]
        return cutoff, ud

    def prepare_sport(p):
        out = {}
        # sport full chronology for dynamic
        full = None; full_mask = None
        if (p, '2024-25') in bundles and p != 'NCAAB':
            full = concat_bundles([bundles[(p, '2024-25')], bundles[(p, '2025-26')]])
            p_all = dyn_results[(p, '2024-25')]['p_hat_all']
            w_all = dyn_results[(p, '2024-25')]['weights_all']
        elif (p, '2025-26') in bundles:
            full = bundles[(p, '2025-26')]
            p_all = dyn_results[(p, '2025-26')]['p_hat_all']
            w_all = dyn_results[(p, '2025-26')]['weights_all']
        else:
            return None
        dates = full['date']; y = full['y']; P = full['P']
        names = full['model_names']; M = P.shape[1]
        logitP = logit(P)
        p_eq_lin = P.mean(axis=1)
        p_eq_logit = expit(logitP.mean(axis=1))
        # static meta / best single per segment
        def make_seg(seg_name, se, eval_mask, train_mask):
            idx = np.where(eval_mask)[0]
            if len(idx) == 0: return None
            # static meta
            st = static_meta_fit_predict(full, train_mask, eval_mask)
            if st is None:
                # fallback equal weight if less than 200 train rows
                st = p_eq_logit[eval_mask]
            # best single prior
            j_prior = best_single_col(full, train_mask) if train_mask.sum() > 0 else 0
            p_prior_single = P[eval_mask, j_prior]
            # best single oracle (in-sample on eval)
            j_oracle = best_single_col(full, eval_mask)
            p_oracle = P[eval_mask, j_oracle]
            # market reference
            if p == 'NBA':
                p_mkt = full['P'][:, 0]
                mkt_name = 'p_market'
            else:
                p_mkt = clip01(full['fair'])
                mkt_name = 'market_fair'
            d = {
                'sport': p, 'season': se, 'n': int(len(idx)),
                'date': dates[eval_mask], 'gid': full['gid'][eval_mask],
                'y': y[eval_mask],
                'ens': p_all[eval_mask],
                'eq_lin': p_eq_lin[eval_mask],
                'eq_logit': p_eq_logit[eval_mask],
                'static_meta': st,
                'best_prior': p_prior_single,
                'best_oracle': p_oracle,
                'market': p_mkt[eval_mask],
                'weights': w_all[eval_mask] if w_all is not None else np.full((len(idx), M), 1.0 / M),
                'P': P[eval_mask],
                'ask': full['ask'][eval_mask],
                'fair': full['fair'][eval_mask],
                'real_vig': full['real_vig'][eval_mask],
            }
            meta = {
                'sport': p, 'season': se, 'n': int(len(idx)),
                'n_train': int(train_mask.sum()),
                'n_models': int(M),
                'model_names': names,
                'market_baseline': mkt_name,
                'best_single_prior_model': names[j_prior],
                'best_single_oracle_model': names[j_oracle],
                'n_real_vig_rows': int(full['real_vig'][eval_mask].sum()),
            }
            return d, meta

        # dev 2024-25
        if (p, '2024-25') in bundles and p != 'NCAAB':
            cutoff, ud = season_cutoff_dates(p, '2024-25')
            se_mask = dates == '2024-25'
            # need season label per row: compare dates membership of each season bundle
            d24 = bundles[(p, '2024-25')]['date']; d25 = bundles[(p, '2025-26')]['date']
            m24 = np.isin(dates, np.unique(d24))
            m25 = np.isin(dates, np.unique(d25)) & ~m24
            eval_m = m24 & (dates >= cutoff)
            train_m = m24 & (dates < cutoff)
            res = make_seg('dev_2425', '2024-25', eval_m, train_m)
            if res: out['dev_2425'] = res
            # heldout 2025-26: train on full m24, eval all m25
            res = make_seg('heldout_2526', '2025-26', m25, m24)
            if res: out['heldout_2526'] = res
        elif (p, '2025-26') in bundles:
            cutoff, ud = season_cutoff_dates(p, '2025-26')
            d25 = bundles[(p, '2025-26')]['date']
            m25 = np.isin(dates, np.unique(d25))
            eval_m = m25 & (dates >= cutoff)
            train_m = m25 & (dates < cutoff)
            res = make_seg('heldout_2526', '2025-26', eval_m, train_m)
            if res: out['heldout_2526'] = res
        return out

    for p in sports:
        prep = prepare_sport(p)
        if not prep: continue
        for seg in ['dev_2425', 'heldout_2526']:
            if seg in prep:
                d, meta = prep[seg]
                segments[seg].append(d)
                seg_meta[(seg, p)] = meta
        # pooled per sport
        if 'dev_2425' in prep and 'heldout_2526' in prep:
            d1, _ = prep['dev_2425']; d2, _ = prep['heldout_2526']
            dp = {}
            for k in ['y', 'K', 'ens', 'eq_lin', 'eq_logit', 'static_meta', 'best_prior',
                      'best_oracle', 'market', 'ask', 'fair', 'real_vig', 'P']:
                pass
            def cat(key, dtype=None):
                if dtype is None:
                    return np.concatenate([d1[key], d2[key]])
                return np.concatenate([np.asarray(d1[key], dtype), np.asarray(d2[key], dtype)])
            dp = {
                'sport': p, 'season': '2024-25+2025-26', 'n': int(d1['n'] + d2['n']),
                'date': np.concatenate([d1['date'], d2['date']]),
                'gid': np.concatenate([d1['gid'], d2['gid']]),
                'y': np.concatenate([d1['y'], d2['y']]),
                'ens': np.concatenate([d1['ens'], d2['ens']]),
                'eq_lin': np.concatenate([d1['eq_lin'], d2['eq_lin']]),
                'eq_logit': np.concatenate([d1['eq_logit'], d2['eq_logit']]),
                'static_meta': np.concatenate([d1['static_meta'], d2['static_meta']]),
                'best_prior': np.concatenate([d1['best_prior'], d2['best_prior']]),
                'best_oracle': np.concatenate([d1['best_oracle'], d2['best_oracle']]),
                'market': np.concatenate([d1['market'], d2['market']]),
                'weights': np.vstack([d1['weights'], d2['weights']]),
                'P': np.vstack([d1['P'], d2['P']]),
                'ask': np.concatenate([d1['ask'], d2['ask']]),
                'fair': np.concatenate([d1['fair'], d2['fair']]),
                'real_vig': np.concatenate([d1['real_vig'], d2['real_vig']]),
            }
            segments['pooled_oos'].append(dp)
        elif 'heldout_2526' in prep:
            d2, _ = prep['heldout_2526']
            segments['pooled_oos'].append(d2)

    METHODS = ['ens', 'eq_lin', 'eq_logit', 'static_meta', 'best_prior', 'best_oracle', 'market']
    method_names = {
        'ens': 'dynamic_blind_market_ensemble',
        'eq_lin': 'equal_weight_linear',
        'eq_logit': 'equal_weight_logit',
        'static_meta': 'static_logistic_meta_blend',
        'best_prior': 'best_single_prior_selected',
        'best_oracle': 'best_single_in_sample_oracle',
        'market': 'market_consensus_reference',
    }

    def summarize_segment(seg_list):
        """Return per-sport and pooled metric table + test records."""
        out = {'by_sport': {}, 'pooled': {}}
        for d in seg_list:
            sp = d['sport']
            out['by_sport'][sp] = {'n': d['n']}
            for m in METHODS:
                out['by_sport'][sp][m] = metric_pack(d['y'], d[m])
        # pooled
        if seg_list:
            yp = np.concatenate([d['y'] for d in seg_list])
            pooled = {'n': int(len(yp))}
            for m in METHODS:
                pp = np.concatenate([d[m] for d in seg_list])
                pooled[m] = metric_pack(yp, pp)
            out['pooled'] = pooled
        else:
            out['pooled'] = {}
        return out

    metric_tables = {}
    for seg in segments:
        metric_tables[seg] = summarize_segment(segments[seg])

    # ---------------- statistical tests (held-out + pooled) ----------------
    def segment_arrays(seg_list):
        """Return dict of pooled arrays with sport labels."""
        if not seg_list: return None
        keys = ['y', 'ens', 'eq_lin', 'eq_logit', 'static_meta', 'best_prior', 'best_oracle', 'market']
        arr = {k: np.concatenate([np.asarray(d[k], float) for d in seg_list]) for k in keys}
        arr['date'] = np.concatenate([np.asarray(d['date']) for d in seg_list])
        arr['gid'] = np.concatenate([np.asarray(d['gid']) for d in seg_list])
        arr['sport'] = np.concatenate([np.full(d['n'], d['sport']) for d in seg_list])
        arr['cluster'] = np.char.add(np.char.add(arr['sport'].astype(str), '|'), arr['gid'].astype(str))
        return arr

    def loss_vec(y, p, metric):
        p = clip01(p)
        if metric == 'brier':
            return (p - y) ** 2
        return -(y * np.log(p) + (1 - y) * np.log(1 - p))

    def run_tests(seg_name):
        tests = []
        seg_list = segments[seg_name]
        if not seg_list: return tests
        # per sport and pooled
        groups = []
        for d in seg_list: groups.append((d['sport'], [d]))
        groups.append(('POOLED', seg_list))
        for gname, glist in groups:
            arr = segment_arrays(glist)
            y = arr['y']
            for metric in ['brier', 'logloss']:
                base_ens = loss_vec(y, arr['ens'], metric)
                for baseline in ['eq_lin', 'eq_logit', 'static_meta', 'best_prior', 'best_oracle']:
                    base = loss_vec(y, arr[baseline], metric)
                    diff = base_ens - base
                    # DM on daily mean diffs (pooled by sport|date)
                    if len(glist) > 1 or gname != 'POOLED':
                        day_key = np.char.add(arr['sport'].astype(str), '|') if False else arr['date']
                    else:
                        day_key = arr['date']
                    # aggregate by date key
                    uk, inv = np.unique(day_key, return_inverse=True)
                    s = np.bincount(inv, weights=diff, minlength=len(uk))
                    c = np.bincount(inv, minlength=len(uk)).astype(float)
                    daily = s / np.maximum(c, 1.0)
                    dm = dm_test(daily)
                    boot = paired_cluster_boot(diff, arr['cluster'])
                    tests.append({
                        'segment': gname if gname == 'POOLED' else seg_name + ':' + gname,
                        'eval_set': seg_name,
                        'metric': metric,
                        'baseline': baseline,
                        'baseline_name': method_names[baseline],
                        'delta_ens_minus_baseline': float(np.mean(diff)),
                        'dm_t': dm['dm_t'], 'p_dm': dm['p_dm'],
                        'boot_ci_lo': boot['ci_lo'], 'boot_ci_hi': boot['ci_hi'],
                        'p_boot': boot['p_boot'],
                        'n_rows': int(len(y)), 'n_days': dm['n_days'],
                    })
        return tests

    tests_heldout = run_tests('heldout_2526')
    tests_pooled = run_tests('pooled_oos')
    tests_dev = run_tests('dev_2425')
    # multiplicity across heldout all tests (and report pooled separately adjusted too)
    def add_multiplicity(tests):
        if not tests: return tests
        p_dm = np.array([t['p_dm'] for t in tests], float)
        p_boot = np.array([t['p_boot'] for t in tests], float)
        q_holm_dm = holm_adjust(p_dm); q_bh_dm = bh_adjust(p_dm)
        q_holm_boot = holm_adjust(p_boot); q_bh_boot = bh_adjust(p_boot)
        for i, t in enumerate(tests):
            t['q_holm_dm'] = float(q_holm_dm[i]) if np.isfinite(q_holm_dm[i]) else None
            t['q_bh_dm'] = float(q_bh_dm[i]) if np.isfinite(q_bh_dm[i]) else None
            t['q_holm_boot'] = float(q_holm_boot[i]) if np.isfinite(q_holm_boot[i]) else None
            t['q_bh_boot'] = float(q_bh_boot[i]) if np.isfinite(q_bh_boot[i]) else None
        return tests
    tests_heldout = add_multiplicity(tests_heldout)
    tests_pooled = add_multiplicity(tests_pooled)
    tests_dev = add_multiplicity(tests_dev)

    # ---------------- ROI (real-vig only, taker at ask, post fee) ----------------
    roi = {}
    for seg in ['heldout_2526', 'pooled_oos']:
        seg_roi = {'by_sport': {}, 'pooled': {}}
        for d in segments[seg]:
            sp = d['sport']
            seg_roi['by_sport'][sp] = {}
            for m in ['ens', 'eq_lin', 'eq_logit', 'static_meta', 'best_prior', 'best_oracle']:
                mask = np.ones(d['n'], bool)
                rr = roi_taker_full(d, d[m], mask)
                if m == 'ens':
                    ci = roi_cluster_ci_full(d, d[m], mask)
                    rr.update(ci)
                seg_roi['by_sport'][sp][m] = rr
        # pooled
        if segments[seg]:
            yp = np.concatenate([d['y'] for d in segments[seg]])
            askp = np.concatenate([d['ask'] for d in segments[seg]])
            rvp = np.concatenate([d['real_vig'] for d in segments[seg]])
            gidp = np.concatenate([d['gid'] for d in segments[seg]])
            seg_roi['pooled'] = {}
            for m in ['ens', 'eq_lin', 'eq_logit', 'static_meta', 'best_prior', 'best_oracle']:
                pp = np.concatenate([d[m] for d in segments[seg]])
                seg_roi['pooled'][m] = roi_pack(y=yp, ask=askp, real_vig=rvp, p=pp,
                                                gid=gidp, want_ci=(m == 'ens'))
            seg_roi['pooled']['gate'] = {
                'n_rows_total': int(len(yp)),
                'n_real_vig_rows': int(rvp.sum()),
                'excluded_zero_vig_translated_main_fair': True,
                'maker_claims': False,
                'price_rule': 'taker at posted ask, real-vig ask>fair rows only, fee=0.07*ask*(1-ask)',
            }
        roi[seg] = seg_roi

    # ---------------- poison-leg analysis ----------------
    poison = {}
    for seg in ['heldout_2526', 'pooled_oos']:
        poison[seg] = {'by_sport': {}}
        for d in segments[seg]:
            sp = d['sport']
            poison[seg]['by_sport'][sp] = poison_analysis(
                d['P'], d['weights'].astype(float), d['ens'], d['y'], d['gid'])
        # pooled (pad model dimension across sports with zero-weight dummy columns)
        if segments[seg]:
            Mmax = max(d['P'].shape[1] for d in segments[seg])
            Ps, Ws = [], []
            for d in segments[seg]:
                m = d['P'].shape[1]
                Ppad = np.full((d['n'], Mmax), 0.5)
                Ppad[:, :m] = d['P']
                Wpad = np.zeros((d['n'], Mmax))
                Wpad[:, :m] = d['weights'].astype(float)
                Ps.append(Ppad); Ws.append(Wpad)
            P = np.vstack(Ps); W = np.vstack(Ws)
            pe = np.concatenate([d['ens'] for d in segments[seg]])
            yy = np.concatenate([d['y'] for d in segments[seg]])
            gg = np.concatenate([d['gid'] for d in segments[seg]])
            poison[seg]['pooled'] = poison_analysis(P, W, pe, yy, gg)

    # ---------------- bankruptcy timeline & sub-model weights ----------------
    bankruptcy = {}
    submodel_weights = {}
    for p in sports:
        key = (p, 'FULL_RUN')
        if key not in dyn_results: continue
        fr = dyn_results[key]
        b = fr['bundle']; run = fr['run']
        names = b['model_names']
        snapshots = run['snapshots']
        # season end snapshots: last date in 2024-25 and last date in 2025-26
        def last_snapshot_in_season(season):
            dates_b = bundles.get((p, season))
            if dates_b is None: return None
            last_d = sorted(set(dates_b['date'].tolist()))[-1]
            for dt, W in snapshots:
                if dt == last_d: return W
            return None
        w24 = last_snapshot_in_season('2024-25')
        w25 = last_snapshot_in_season('2025-26')
        final_w = run['final_weights']; final_wealth = run['final_wealth']
        per_model = {}
        for j, nm in enumerate(names):
            per_model[nm] = {
                'first_bankruptcy_date': run['bankrupt_date'][j],
                'days_at_floor': int(run['days_at_floor'][j]),
                'min_relative_wealth': float(run['min_w'][j]),
                'min_wealth_date': run['min_w_date'][j],
                'final_relative_wealth': float(final_wealth[j]),
                'final_weight': float(final_w[j]),
                'surviving_final': bool(final_w[j] > 1e-6),
                'weight_end_2024_25': float(w24[j] / w24.sum()) if w24 is not None else None,
                'weight_end_2025_26': float(w25[j] / w25.sum()) if w25 is not None else None,
            }
        bankruptcy[p] = {
            'config': best_cfg,
            'n_days': len(snapshots),
            'models': per_model,
            'new_bankruptcy_events': run['timeline_new'],
            'n_models_total': len(names),
            'n_models_ever_bankrupt': int(sum(1 for x in run['bankrupt_date'] if x is not None)),
            'n_models_surviving_final': int(sum(1 for j in range(len(names))
                                                 if final_w[j] > 1e-6)),
            'effective_n_models_final': float(1.0 / max(np.sum(final_w ** 2), 1e-12)),
        }
        submodel_weights[p] = {
            'models': names,
            'final_weights': {nm: float(final_w[j]) for j, nm in enumerate(names)},
            'config': best_cfg,
        }

    # ---------------- verdict ----------------
    # Primary: heldout_2526 pooled brier/logloss vs equal_weight_linear and static_meta
    def get_test(tests, segment, metric, baseline):
        for t in tests:
            if t['segment'] == segment and t['eval_set'] == 'heldout_2526' and t['metric'] == metric and t['baseline'] == baseline:
                return t
            if t['segment'] == segment and t['eval_set'] != 'heldout_2526' and t['metric'] == metric and t['baseline'] == baseline:
                return t
        return None

    def find_test(tests, segment, metric, baseline):
        for t in tests:
            if t['segment'] == segment and t['metric'] == metric and t['baseline'] == baseline:
                return t
        return None

    p_tb = metric_tables.get('heldout_2526', {}).get('pooled', {})
    deltas = {}
    for base in ['eq_lin', 'eq_logit', 'static_meta', 'best_prior', 'best_oracle']:
        if p_tb and base in p_tb and 'ens' in p_tb:
            deltas[base] = {
                'delta_brier': p_tb['ens']['brier'] - p_tb[base]['brier'],
                'delta_logloss': p_tb['ens']['logloss'] - p_tb[base]['logloss'],
                'delta_ece': p_tb['ens']['ece'] - p_tb[base]['ece'],
            }
    # consistency across sports
    sport_brier_win = {}
    for sp in ['NHL', 'NFL', 'NCAAB', 'NBA']:
        tbl = metric_tables.get('heldout_2526', {}).get('by_sport', {}).get(sp)
        if tbl:
            sport_brier_win[sp] = {
                'ens_brier': tbl['ens']['brier'],
                'eq_lin_brier': tbl['eq_lin']['brier'],
                'static_brier': tbl['static_meta']['brier'],
                'best_prior_brier': tbl['best_prior']['brier'],
                'delta_vs_eq': tbl['ens']['brier'] - tbl['eq_lin']['brier'],
                'delta_vs_static': tbl['ens']['brier'] - tbl['static_meta']['brier'],
            }
    t_eq_b = find_test(tests_heldout, 'POOLED', 'brier', 'eq_lin')
    t_eq_l = find_test(tests_heldout, 'POOLED', 'logloss', 'eq_lin')
    t_st_b = find_test(tests_heldout, 'POOLED', 'brier', 'static_meta')
    t_st_l = find_test(tests_heldout, 'POOLED', 'logloss', 'static_meta')
    improve_pooled = (deltas.get('eq_lin', {}).get('delta_brier', 1) < 0 and
                      deltas.get('eq_lin', {}).get('delta_logloss', 1) < 0 and
                      deltas.get('static_meta', {}).get('delta_brier', 1) < 0 and
                      deltas.get('static_meta', {}).get('delta_logloss', 1) < 0)
    sig_holm = False
    for t in [t_eq_b, t_eq_l, t_st_b, t_st_l]:
        if t and t.get('q_holm_dm') is not None and t['q_holm_dm'] < 0.05 and t['delta_ens_minus_baseline'] < 0:
            sig_holm = True
    n_sports_win = sum(1 for sp, v in sport_brier_win.items()
                       if v['delta_vs_eq'] < 0 and v['delta_vs_static'] < 0)
    poison_pool = poison.get('heldout_2526', {}).get('pooled', {})
    pv = poison_pool.get('diff_dynamic_agreement_vs_equalweight_consensus', {})
    poison_supported = (pv.get('diff') is not None and pv.get('diff', 0) > 0 and
                        pv.get('p_boot') is not None and pv['p_boot'] < 0.05)
    if improve_pooled and sig_holm and n_sports_win >= 3:
        verdict_label = 'EDGE_CONFIRMED_PROBABILISTIC_SKILL'
    elif improve_pooled and (sig_holm or n_sports_win >= 2):
        verdict_label = 'PARTIAL_EDGE'
    else:
        verdict_label = 'NO_EDGE'
    verdict = {
        'label': verdict_label,
        'claim_scope': 'probabilistic skill (Brier/log-loss/ECE); NOT a betting ROI/EDGE claim',
        'tuning_season': '2024-25 (NHL/NFL/NBA pooled, mean-sport Brier)',
        'heldout_season': '2025-26 (all four sports)',
        'selected_config': best_cfg,
        'heldout_pooled_deltas': deltas,
        'sports_with_improvement_vs_eq_and_static': n_sports_win,
        'sport_brier_breakdown': sport_brier_win,
        'primary_tests': {
            'vs_eq_lin_brier': t_eq_b, 'vs_eq_lin_logloss': t_eq_l,
            'vs_static_meta_brier': t_st_b, 'vs_static_meta_logloss': t_st_l,
        },
        'poison_leg_isolation_supported': bool(poison_supported),
        'roi_guardrail': ('All reported ROI is taker-at-ask on real-vig rows '
                          '(ask > fair, price_source consensus_main/book_contract); '
                          'zero-vig translated_main_fair rows are excluded and no maker fill claim is made.'),
    }

    # ---------------- compact tuning results ----------------
    top_configs = []
    for r in tune_rows[:10]:
        top_configs.append({
            'config': r['cfg'],
            'mean_sport_brier_2024_25': round(r['mean_sport_brier'], 6),
            'mean_sport_logloss_2024_25': round(r['mean_sport_logloss'], 6),
            'sport_brier_2024_25': {k: round(v, 6) for k, v in r['sport_brier'].items()},
        })
    # best config per method family / floor setting
    def best_where(pred):
        for r in tune_rows:
            if pred(r['cfg']):
                return {'config': r['cfg'],
                        'mean_sport_brier_2024_25': round(r['mean_sport_brier'], 6),
                        'mean_sport_logloss_2024_25': round(r['mean_sport_logloss'], 6)}
        return None
    best_by_family = {
        'hedge_best': best_where(lambda c: c['method'] == 'hedge'),
        'kelly_best': best_where(lambda c: c['method'] == 'kelly'),
        'hedge_with_floor_or_rebirth': best_where(lambda c: c['method'] == 'hedge' and (c['w_min'] > 0 or c['rebirth'] > 0)),
        'kelly_with_floor': best_where(lambda c: c['method'] == 'kelly' and c['w_min'] > 0),
        'linear_best': best_where(lambda c: c['space'] == 'linear'),
        'logit_best': best_where(lambda c: c['space'] == 'logit'),
    }

    summary = {
        'study': 'XRES-035_blind_prediction_market_ensemble',
        'generated_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        'runtime_seconds': round(time.time() - t0, 1),
        'seed': SEED,
        'data_sources': {
            'NHL/NFL/NCAAB': ['fs_parlay_scored_nhl.parquet', 'fs_parlay_scored_nfl.parquet',
                              'fs_parlay_scored_ncaab.parquet'],
            'NBA': ['fbq002_oos_NBA_YES.parquet (no ask price available; ROI not computed)'],
            'side_filter': 'side=YES only (NO rows are mirrored twins in scored files)',
            'markets': 'player props NCAAB also game moneyline rows as present in scored files',
        },
        'guardrails': {
            'db_access': 'none (derived parquet only)',
            'synthetic_ask_roi_claims': False,
            'excluded_rows': 'translated_main_fair / fair==ask zero-vig rows; non real-vig rows',
            'nba_roi_excluded': ('fbq002_oos_NBA_YES has no ask price; key-level join to '
                                 'fs_parlay_legs consensus_main is probability-inconsistent '
                                 '(p_market~0.95 vs joined fair~0.40), so NBA ROI is omitted to avoid '
                                 'a false +73% ROI claim'),
            'roi_price_sources': 'NHL/NFL/NCAAB book_contract / book_game_contract asks with positive vig (ask > fair)',
            'maker_fill_simulator_run': False,
            'maker_claims': False,
            'et_slate_date_joins': 'not required; existing slate dates used as-is',
            'f3_dec2026_coverage': 'not used; study is multi-season 2024-25/2025-26 derived scored legs',
            'raw_prediction_dumps_written': False,
        },
        'methods': {
            'dynamic_rules': {
                'hedge': 'W_i <- exp(eta*(cum_logscore_i - max)) normalized; floor W_min; optional rebirth',
                'kelly': 'fractional Kelly vs market q (fair for NHL/NFL/NCAAB, p_market for NBA), f in grid, floor W_min, optional rebirth',
                'consensus_space': ['linear probability', 'logit'],
                'strict_causality': 'weights for date d updated only after all outcomes on date d',
            },
            'baselines': method_names,
            'metric_definitions': 'Brier, log-loss, 10-bin ECE, accuracy at 0.5, hit rate on predicted side',
            'roe_fee_rule': 'fee = 0.07 * ask * (1 - ask); taker buy at ask; select p_hat > ask',
        },
        'verdict': verdict,
        'selected_config': best_cfg,
        'tuning_2024_25': {
            'grid_size': len(configs),
            'equal_weight_mean_sport_brier': float(np.mean(eq_tune_briers)),
            'top_configs': top_configs,
            'best_by_family': best_by_family,
        },
        'metric_tables': metric_tables,
        'segment_meta': {f'{k[0]}:{k[1]}': v for k, v in seg_meta.items()},
        'statistical_tests': {
            'heldout_2526': tests_heldout,
            'pooled_oos': tests_pooled,
            'dev_2425': tests_dev,
            'multiple_testing_note': 'Holm-Bonferroni and BH adjusted across all tests in each eval set',
        },
        'roi_real_vig': roi,
        'poison_leg_isolation': poison,
        'bankruptcy_timeline': bankruptcy,
        'surviving_submodel_weights': submodel_weights,
    }

    def sanitize(o):
        if isinstance(o, dict):
            return {k: sanitize(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [sanitize(v) for v in o]
        if isinstance(o, (np.floating, float)):
            v = float(o)
            return v if math.isfinite(v) else None
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.bool_,)):
            return bool(o)
        if isinstance(o, np.ndarray):
            return sanitize(o.tolist())
        return o
    json_path = os.path.join(OUT, 'xres035_blind_prediction_market_ensemble.json')
    with open(json_path, 'w') as f:
        json.dump(sanitize(summary), f, indent=2, allow_nan=False)

    # ---------------- markdown report ----------------
    def fmt(x, nd=5):
        if x is None or (isinstance(x, float) and not np.isfinite(x)): return 'n/a'
        if isinstance(x, (int, np.integer)): return str(int(x))
        return f'{x:.{nd}f}'

    md = []
    md.append('# XRES-035: Blind Internal Prediction-Market Sub-Model Ensemble')
    md.append('')
    md.append('**Pillar:** ml_methods_equations  ')
    md.append(f'**Generated:** {summary["generated_utc"]}  **Runtime:** {summary["runtime_seconds"]}s  ')
    md.append(f'**Verdict:** `{verdict["label"]}` (scope: probabilistic skill, not a betting ROI/EDGE claim)')
    md.append('')
    md.append('## Data and hygiene')
    md.append('- Uses existing derived scored-leg parquet files only; no database is opened or modified.')
    md.append('- NHL/NFL/NCAAB: `fs_parlay_scored_*`, side=YES only (NO rows are mirrored twins), '
              '2024-25 dev + 2025-26 held-out; 14 sub-models + market fair = 15 sub-models (NCAAB 2025-26: 7 unique + market fair = 8).')
    md.append('- NBA: `fbq002_oos_NBA_YES` 6 sub-models (p_market, p_raw, 4 inverted tail/miss models), 2024-25/2025-26 high-probability subset.')
    md.append('- Strict chronological walk-forward: weights for slate date `d` use only outcomes strictly before `d`.')
    md.append('- Guardrails: ROI is taker-at-ask on real-vig rows only (ask > fair, price_source consensus_main/book_contract); '
              'zero-vig `translated_main_fair` / `fair == ask` rows are excluded; no maker fill/ROI claim; no EDGE=True ROI claim.')
    md.append('')
    md.append('## Tuning (2024-25 dev season, NHL/NFL/NBA pooled mean-sport Brier)')
    md.append(f'- Grid size: {len(configs)} configs. Equal-weight linear mean-sport Brier: '
              f'{fmt(summary["tuning_2024_25"]["equal_weight_mean_sport_brier"])}')
    md.append(f'- Selected config: `{json.dumps(best_cfg)}`')
    md.append('')
    md.append('| rank | method | space | eta/f | W_min | rebirth | mean sport Brier | mean sport log-loss |')
    md.append('|---|---|---|---|---|---|---|---|')
    for i, r in enumerate(top_configs, 1):
        c = r['config']
        md.append(f'| {i} | {c["method"]} | {c["space"]} | {c.get("eta", c.get("f"))} | {c["w_min"]} | '
                  f'{c["rebirth"]} | {r["mean_sport_brier_2024_25"]:.5f} | {r["mean_sport_logloss_2024_25"]:.5f} |')
    md.append('')
    if 'best_by_family' in summary['tuning_2024_25']:
        md.append('Best config per rule family (2024-25 dev):')
        md.append('| family | config | mean sport Brier | mean sport log-loss |')
        md.append('|---|---|---|---|')
        for fam, r in summary['tuning_2024_25']['best_by_family'].items():
            if not r: continue
            md.append(f'| {fam} | `{json.dumps(r["config"])}` | {r["mean_sport_brier_2024_25"]:.5f} | '
                      f'{r["mean_sport_logloss_2024_25"]:.5f} |')
        md.append('')
    md.append('## OOS probabilistic metrics (2025-26 held-out)')
    md.append('')
    md.append('### Pooled across sports')
    mp = metric_tables.get('heldout_2526', {}).get('pooled', {})
    md.append('| method | n | Brier | log-loss | ECE | accuracy |')
    md.append('|---|---|---|---|---|---|')
    for m in METHODS:
        if m in mp:
            md.append(f'| {method_names[m]} | {mp[m]["n"]} | {fmt(mp[m]["brier"])} | {fmt(mp[m]["logloss"])} | '
                      f'{fmt(mp[m]["ece"])} | {fmt(mp[m]["accuracy"], 4)} |')
    md.append('')
    md.append('### Per sport, Brier (2025-26 held-out)')
    md.append('| sport | n | dynamic | equal-weight linear | static logistic | best prior single | market |')
    md.append('|---|---|---|---|---|---|---|')
    for sp in ['NHL', 'NFL', 'NCAAB', 'NBA']:
        tbl = metric_tables.get('heldout_2526', {}).get('by_sport', {}).get(sp)
        if not tbl: continue
        md.append(f'| {sp} | {tbl["ens"]["n"]} | {fmt(tbl["ens"]["brier"])} | {fmt(tbl["eq_lin"]["brier"])} | '
                  f'{fmt(tbl["static_meta"]["brier"])} | {fmt(tbl["best_prior"]["brier"])} | {fmt(tbl["market"]["brier"])} |')
    md.append('')
    md.append('### Per sport, log-loss (2025-26 held-out)')
    md.append('| sport | n | dynamic | equal-weight linear | static logistic | best prior single | market |')
    md.append('|---|---|---|---|---|---|---|')
    for sp in ['NHL', 'NFL', 'NCAAB', 'NBA']:
        tbl = metric_tables.get('heldout_2526', {}).get('by_sport', {}).get(sp)
        if not tbl: continue
        md.append(f'| {sp} | {tbl["ens"]["n"]} | {fmt(tbl["ens"]["logloss"])} | {fmt(tbl["eq_lin"]["logloss"])} | '
                  f'{fmt(tbl["static_meta"]["logloss"])} | {fmt(tbl["best_prior"]["logloss"])} | {fmt(tbl["market"]["logloss"])} |')
    md.append('')
    md.append('### Multi-season OOS (2024-25 last-70% + 2025-26 held-out) pooled Brier / log-loss')
    mpo = metric_tables.get('pooled_oos', {}).get('pooled', {})
    md.append('| method | n | Brier | log-loss | ECE | accuracy |')
    md.append('|---|---|---|---|---|---|')
    for m in METHODS:
        if m in mpo:
            md.append(f'| {method_names[m]} | {mpo[m]["n"]} | {fmt(mpo[m]["brier"])} | {fmt(mpo[m]["logloss"])} | '
                      f'{fmt(mpo[m]["ece"])} | {fmt(mpo[m]["accuracy"], 4)} |')
    md.append('')
    md.append('## Deltas vs baselines (2025-26 held-out, pooled, ensemble minus baseline; negative is better)')
    md.append('| baseline | ΔBrier | Δlog-loss | ΔECE |')
    md.append('|---|---|---|---|')
    for base, d in deltas.items():
        md.append(f'| {method_names[base]} | {fmt(d["delta_brier"], 6)} | {fmt(d["delta_logloss"], 6)} | {fmt(d["delta_ece"], 6)} |')
    md.append('')
    md.append('## Statistical tests (2025-26 held-out, pooled; DM HAC + paired cluster bootstrap)')
    md.append('| baseline | metric | Δ | p_DM | q_Holm | q_BH | p_boot | boot CI |')
    md.append('|---|---|---|---|---|---|---|---|')
    for t in tests_heldout:
        if t['segment'] != 'POOLED': continue
        md.append(f'| {t["baseline_name"]} | {t["metric"]} | {fmt(t["delta_ens_minus_baseline"], 6)} | '
                  f'{fmt(t["p_dm"], 4)} | {fmt(t["q_holm_dm"], 4)} | {fmt(t["q_bh_dm"], 4)} | '
                  f'{fmt(t["p_boot"], 4)} | [{fmt(t["boot_ci_lo"], 6)}, {fmt(t["boot_ci_hi"], 6)}] |')
    md.append('')
    md.append('Full multiplicity-adjusted test table (all segments) is in the JSON summary '
              '(`statistical_tests.heldout_2526`, `pooled_oos`, `dev_2425`).')
    md.append('')
    md.append('## Post-fee ROI (real-vig taker at ask; select p_hat > ask; fee=0.07*ask*(1-ask))')
    md.append('Guardrail: zero-vig translated_main_fair rows excluded; maker claims not made; no EDGE claim. '
              'NBA ROI is not reported: `fbq002_oos_NBA_YES` has no ask price, and its key-level join to '
              '`fs_parlay_legs` consensus_main is probability-inconsistent (p_market~0.95 vs joined fair~0.40); '
              'including it would create a false +73% ROI. NHL/NFL/NCAAB ROI uses book-contract asks with '
              'positive vig (ask > fair), not real Kalshi asks.')
    md.append('')
    md.append('| segment | sport | method | bets | hit rate | avg ask | ROI % | 95% cluster CI |')
    md.append('|---|---|---|---|---|---|---|---|')
    for seg in ['heldout_2526', 'pooled_oos']:
        for sp, tbl in roi[seg]['by_sport'].items():
            for m in ['ens', 'eq_lin', 'static_meta', 'best_prior']:
                rr = tbl[m]
                ci = f'[{fmt(rr.get("ci_lo_pct"), 2)}, {fmt(rr.get("ci_hi_pct"), 2)}]' if m == 'ens' else ''
                md.append(f'| {seg} | {sp} | {method_names[m]} | {rr.get("n_bets", 0)} | '
                          f'{fmt(rr.get("hit_rate"), 4)} | {fmt(rr.get("avg_ask"), 4)} | '
                          f'{fmt(rr.get("roi_pct"), 2)} | {ci} |')
        rr = roi[seg]['pooled'].get('ens', {})
        md.append(f'| {seg} | POOLED | dynamic | {rr.get("n_bets", 0)} | {fmt(rr.get("hit_rate"), 4)} | '
                  f'{fmt(rr.get("avg_ask"), 4)} | {fmt(rr.get("roi_pct"), 2)} | '
                  f'[{fmt(rr.get("ci_lo_pct"), 2)}, {fmt(rr.get("ci_hi_pct"), 2)}] |')
    md.append('')
    md.append('## Poison-leg isolation test (2025-26 held-out, pooled)')
    pp = poison.get('heldout_2526', {}).get('pooled', {})
    md.append(f'- High-conviction baseline definition: equal-weight top-quartile |p_eq-0.5| >= '
              f'{fmt(pp.get("thresholds", {}).get("conv_eq_q75"), 4)}. '
              f'Wealthy agreement requires dynamic weighted disagreement SD <= '
              f'{fmt(pp.get("thresholds", {}).get("agreement_sd_threshold"), 4)}.')
    md.append('| group | n | hit rate | bust rate | Brier | mean disagreement SD |')
    md.append('|---|---|---|---|---|---|')
    for key, label in [
        ('dynamic_highconv_agreement', 'Dynamic high-conviction + wealthy agreement'),
        ('equalweight_highconv_consensus', 'Equal-weight high-conviction consensus'),
        ('dynamic_on_highconv_consensus_rows', 'Dynamic ensemble on same high-conviction rows'),
        ('equalweight_highconv_high_disagreement', 'Equal-weight high-conviction high disagreement'),
        ('dynamic_ensemble_on_high_disagreement_rows', 'Dynamic ensemble on same high-disagreement rows'),
        ('equalweight_highconv_low_disagreement', 'Equal-weight high-conviction low disagreement'),
    ]:
        g = pp.get(key, {})
        md.append(f'| {label} | {g.get("n", 0)} | {fmt(g.get("hit_rate"), 4)} | {fmt(g.get("bust_rate"), 4)} | '
                  f'{fmt(g.get("brier"))} | {fmt(g.get("mean_disagreement_sd"), 4)} |')
    d_ab = pp.get('diff_dynamic_agreement_vs_equalweight_consensus', {})
    d_hc_h = pp.get('diff_dynamic_vs_equalweight_on_highconv_hit', {})
    d_hc_b = pp.get('diff_dynamic_vs_equalweight_on_highconv_brier', {})
    d_dc = pp.get('diff_equalweight_low_vs_high_disagreement_hit', {})
    d_c_h = pp.get('diff_dynamic_vs_equalweight_on_high_disagreement_hit', {})
    md.append('')
    md.append(f'- Hit-rate diff (dynamic agreement subset - equal-weight consensus): {fmt(d_ab.get("diff"), 4)}, '
              f'95% cluster CI [{fmt(d_ab.get("ci_lo"), 4)}, {fmt(d_ab.get("ci_hi"), 4)}], '
              f'p_boot={fmt(d_ab.get("p_boot"), 4)}; supported={verdict["poison_leg_isolation_supported"]}.')
    md.append(f'- Same high-conviction rows: hit-rate diff (dynamic - equal-weight) {fmt(d_hc_h.get("diff"), 4)} '
              f'(p_boot={fmt(d_hc_h.get("p_boot"), 4)}); Brier diff {fmt(d_hc_b.get("diff"), 5)} '
              f'(p_boot={fmt(d_hc_b.get("p_boot"), 4)}).')
    md.append(f'- Same high-disagreement rows: hit-rate diff (dynamic - equal-weight) {fmt(d_c_h.get("diff"), 4)} '
              f'(p_boot={fmt(d_c_h.get("p_boot"), 4)}).')
    md.append(f'- Equal-weight low-disagreement vs high-disagreement hit-rate diff: {fmt(d_dc.get("diff"), 4)}, '
              f'(p_boot={fmt(d_dc.get("p_boot"), 4)}).')
    md.append('')
    md.append('## Sub-model bankruptcy timeline and surviving weights')
    for sp in ['NHL', 'NFL', 'NCAAB', 'NBA']:
        if sp not in bankruptcy: continue
        bk = bankruptcy[sp]
        md.append(f'### {sp} — {bk["n_models_total"]} sub-models, {bk["n_models_ever_bankrupt"]} hit floor at least once, '
                  f'{bk["n_models_surviving_final"]} with final weight > 1e-6, '
                  f'effective N final = {fmt(bk.get("effective_n_models_final"), 2)}')
        md.append('| sub-model | first bankruptcy date | days at floor | min rel wealth | final weight | weight end 24-25 | weight end 25-26 |')
        md.append('|---|---|---|---|---|---|---|')
        for nm, v in bk['models'].items():
            md.append(f'| {nm} | {v["first_bankruptcy_date"] or "never"} | {v["days_at_floor"]} | '
                      f'{fmt(v["min_relative_wealth"], 4)} | {fmt(v["final_weight"], 4)} | '
                      f'{fmt(v["weight_end_2024_25"], 4)} | {fmt(v["weight_end_2025_26"], 4)} |')
        md.append('')
    md.append('## Verdict and caveats')
    md.append(f'- Verdict: `{verdict["label"]}`.')
    md.append(f'- Held-out pooled improvement vs equal-weight and static meta-blend: {improve_pooled}; '
              f'sports improving vs both: {n_sports_win}/4; Holm-significant improvement: {sig_holm}.')
    effs = {sp: round(bankruptcy[sp].get('effective_n_models_final', float('nan')), 3)
            for sp in bankruptcy}
    md.append(f'- Tuned Hedge eta=1, W_min=0 collapses toward a single sub-model: final effective N = '
              f'{effs}. It beats equal-weight (ΔBrier -0.00050, Δlogloss -0.00129) but is slightly worse than '
              f'the static logistic meta-blend (ΔBrier +0.00006, Δlogloss +0.00027), so the strict verdict is NO_EDGE.')
    md.append('- This study evaluates probabilistic aggregation skill (Brier/log-loss/ECE) on existing derived scored legs. '
              'It is not a live-trading ROI claim; real Kalshi ask/fill modeling is out of scope and maker fills were not simulated.')
    md.append('')

    md_path = os.path.join(OUT, 'xres035_blind_prediction_market_ensemble.md')
    with open(md_path, 'w') as f:
        f.write('\n'.join(md))
    log('wrote', json_path)
    log('wrote', md_path)
    log('done in', round(time.time() - t0, 1), 's; verdict:', verdict_label)
    # concise stdout summary
    print(json.dumps({
        'verdict': verdict_label,
        'selected_config': best_cfg,
        'heldout_pooled_brier': {m: round(mp[m]['brier'], 6) for m in ['ens', 'eq_lin', 'static_meta', 'best_prior', 'market'] if m in mp},
        'heldout_pooled_logloss': {m: round(mp[m]['logloss'], 6) for m in ['ens', 'eq_lin', 'static_meta', 'best_prior', 'market'] if m in mp},
        'poison_supported': verdict['poison_leg_isolation_supported'],
    }, indent=2))

def roi_taker_full(d, p, mask):
    return roi_pack(y=d['y'], ask=d['ask'], real_vig=d['real_vig'], p=p, gid=d['gid'], want_ci=False)

def roi_cluster_ci_full(d, p, mask):
    return roi_pack(y=d['y'], ask=d['ask'], real_vig=d['real_vig'], p=p, gid=d['gid'], want_ci=True)

def roi_pack(y, ask, real_vig, p, gid, want_ci=False):
    ok = np.asarray(real_vig, bool) & np.isfinite(ask) & (np.asarray(p) > np.asarray(ask))
    n = int(ok.sum())
    out = {'n_available_realvig': int((np.asarray(real_vig, bool) & np.isfinite(ask)).sum())}
    if n == 0:
        out.update({'n_bets': 0, 'roi_pct': np.nan, 'hit_rate': np.nan, 'avg_ask': np.nan,
                    'profit_per_contract': np.nan})
        if want_ci: out.update({'ci_lo_pct': np.nan, 'ci_hi_pct': np.nan})
        return out
    a = np.asarray(ask)[ok]; yy = np.asarray(y)[ok]
    profit = yy * (1.0 - a) - (1.0 - yy) * a - fee_per_contract(a)
    out.update({
        'n_bets': n,
        'roi_pct': float(100.0 * profit.sum() / max(a.sum(), 1e-9)),
        'hit_rate': float(yy.mean()),
        'avg_ask': float(a.mean()),
        'profit_per_contract': float(profit.mean()),
    })
    if want_ci:
        g = np.asarray(gid)[ok]
        codes, uniq = np.unique(g, return_inverse=True)
        G = len(codes)
        if G >= 4:
            sp = np.bincount(uniq, weights=profit, minlength=G)
            sa = np.bincount(uniq, weights=a, minlength=G)
            rng = np.random.default_rng(SEED)
            idx = rng.integers(0, G, size=(300, G))
            pb = sp[idx].sum(axis=1) / np.maximum(sa[idx].sum(axis=1), 1e-9)
            out.update({'ci_lo_pct': float(100.0 * np.percentile(pb, 2.5)),
                        'ci_hi_pct': float(100.0 * np.percentile(pb, 97.5))})
        else:
            out.update({'ci_lo_pct': np.nan, 'ci_hi_pct': np.nan})
    return out

if __name__ == '__main__':
    main()
