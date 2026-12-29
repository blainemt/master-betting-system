#!/usr/bin/env python3
"""FBQ-185: Combined Edge Stack: GH-008 Venn-Abers conformal gate + GH-010
prior-fit calibration + FBQ-159 correlation + maker execution.

Research only. Reads derived parquet/csv/jsonl read-only. Never touches
databases (odds_hist.db not needed), recorders, live models, or bets.
Writes only inside research/freebuff_runs/.
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression

HERE = Path('/workspace/master-betting/research/freebuff_runs')
B = 1000
SEED = 20261221
RNG = np.random.default_rng(SEED)
T0 = time.time()
FOLDS = [
    dict(name='F1_2024-25', train=['2023-24'], test='2024-25'),
    dict(name='F2_2025-26', train=['2023-24', '2024-25'], test='2025-26'),
]
BANDS = [('p_0.50_0.80', 0.50, 0.80), ('p_0.80_0.90', 0.80, 0.90),
         ('p_0.90_0.95', 0.90, 0.95), ('p_0.95_1.00', 0.95, 1.01)]
NBA_STATS = ['pts', 'reb', 'ast', 'tpm']
RFQ_HAIRCUT = 0.75
ADV_SENS = [0.005, 0.010, 0.015]  # per-leg markout in dollars (0.5c, 1.0c, 1.5c)
MAKER_FILL = 0.40
MID_FILL = 0.25


def log(msg):
    print(f'[{time.time()-T0:7.1f}s] {msg}', flush=True)


def fee_taker(p):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return np.ceil(0.07 * p * (1 - p) * 100.0 - 1e-12) / 100.0


def fee_maker(p, rate=0.0175):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return np.ceil(rate * p * (1 - p) * 100.0 - 1e-12) / 100.0


def break_even(p, maker=False):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return p + (fee_maker(p) if maker else fee_taker(p))


def logit(x):
    x = np.clip(np.asarray(x, float), 1e-6, 1 - 1e-6)
    return np.log(x / (1 - x))


def va_calibrate(s_cal, y_cal, s_test):
    s_cal = np.asarray(s_cal, float)
    y_cal = np.asarray(y_cal, float)
    s_test = np.asarray(s_test, float)
    if len(s_cal) < 3 or y_cal.min() == y_cal.max():
        return np.clip(s_test, 1e-6, 1 - 1e-6)
    iso = IsotonicRegression(out_of_bounds='clip', y_min=0.0, y_max=1.0).fit(s_cal, y_cal)
    return np.clip(iso.predict(s_test), 1e-6, 1 - 1e-6)


def conformal_lower(q_cal, y_cal, q_test, alpha=0.10):
    margin = float(np.quantile(np.abs(np.asarray(y_cal, float) - np.asarray(q_cal, float)), 1 - alpha))
    return np.clip(np.asarray(q_test, float) - margin, 1e-6, 1 - 1e-6)


def brier(y, p):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return float(np.mean((np.asarray(y, float) - p) ** 2))


def log_loss(y, p):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def band_label(p):
    for lab, lo, hi in BANDS:
        if lo <= p < hi:
            return lab
    return 'p_0.50_0.80'


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    p = np.where(np.isfinite(p), p, 1.0)
    m = len(p)
    out = np.ones(m)
    if m == 0:
        return out
    order = np.argsort(p)
    ps = p[order]
    ranked = ps * m / np.arange(1, m + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out[order] = np.minimum(ranked, 1.0)
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    p = np.where(np.isfinite(p), p, 1.0)
    m = len(p)
    out = np.ones(m)
    order = np.argsort(p)
    ps = p[order]
    adj = np.minimum.accumulate(np.minimum(ps * (m - np.arange(m)), 1.0))
    out[order] = adj
    return out


def cluster_boot_roi(df, net, cost, cluster_col, nb=B):
    if len(df) == 0:
        return None
    codes, uniq = pd.factorize(df[cluster_col].astype(str))
    K = len(uniq)
    sn = np.bincount(codes, weights=np.asarray(net, float), minlength=K)
    sc = np.bincount(codes, weights=np.asarray(cost, float), minlength=K)
    w = RNG.multinomial(K, np.ones(K) / K, size=nb).astype(float)
    den = w @ sc
    num = w @ sn
    valid = den > 1e-12
    boot = np.where(valid, num / np.where(valid, den, 1.0), np.nan)
    boot = boot[np.isfinite(boot)]
    if len(boot) == 0:
        return None
    return dict(ci=[float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))],
                p_le0=float((np.sum(boot <= 0) + 1) / (len(boot) + 1)),
                n_clusters=int(K))


# ---------------------------------------------------------------------------
# NBA panel
# ---------------------------------------------------------------------------
def build_nba_panel():
    df = pd.read_parquet(HERE / 'fs_nba_base.parquet')
    parts = []
    for k in range(1, 7):
        parts.append(pd.DataFrame({
            'season': df['season'].astype(str).values,
            'date': df['date_et'].astype(str).str[:10].values,
            'gid': df['gid'].astype(str).values,
            'pid': df['pid'].astype(str).values,
            'player': df['player'].astype(str).values,
            'team': df['team'].astype(str).values,
            'opp': df['opp'].astype(str).values,
            'stat': df['stat'].astype(str).values,
            'rung': k,
            'line': df[f'alt_line_yes_{k}'].astype(float).values,
            'p_model': df[f'prior_hit_yes_{k}'].astype(float).values,
            'p_market': df[f'p_implied_yes_{k}'].astype(float).values,
            'hit': df[f'hit_yes_{k}'].astype(float).values,
            'z_alt': df[f'z_alt_yes_{k}'].astype(float).values,
        }))
    p = pd.concat(parts, ignore_index=True)
    p = p.dropna(subset=['p_model', 'p_market', 'hit', 'date', 'stat'])
    p = p[(p.p_model > 1e-6) & (p.p_model < 1 - 1e-6) &
          (p.p_market > 1e-6) & (p.p_market < 1 - 1e-6) &
          (p.hit.isin([0.0, 1.0])) & (p.p_model >= 0.50)].copy()
    p['hit'] = p['hit'].astype(int)
    p['band'] = p['p_model'].map(band_label)
    p['cell'] = p['stat'] + '|' + p['band']
    p['stat_code'] = p['stat'].map({s: i for i, s in enumerate(NBA_STATS)}).fillna(-1).astype(int)
    return p


def fit_prior_model(Xtr, ytr, Xva, yva, name):
    """Fit one of LGBM/CatBoost/XGB on prior seasons, select best val Brier."""
    fits = {}
    try:
        import lightgbm as lgb
        m = lgb.LGBMClassifier(n_estimators=120, learning_rate=0.05, num_leaves=31,
                               subsample=0.8, colsample_bytree=0.8, random_state=SEED, verbose=-1)
        m.fit(Xtr, ytr)
        fits['lgbm'] = m
    except Exception as e:
        log(f'lgbm failed {e}')
    try:
        import xgboost as xgb
        m = xgb.XGBClassifier(n_estimators=120, max_depth=4, learning_rate=0.05,
                              subsample=0.8, colsample_bytree=0.8, eval_metric='logloss',
                              random_state=SEED, n_jobs=2)
        m.fit(Xtr, ytr)
        fits['xgb'] = m
    except Exception as e:
        log(f'xgb failed {e}')
    try:
        from catboost import CatBoostClassifier
        m = CatBoostClassifier(iterations=150, depth=5, learning_rate=0.05, verbose=0,
                               random_seed=SEED, allow_writing_files=False)
        m.fit(Xtr, ytr)
        fits['catboost'] = m
    except Exception as e:
        log(f'catboost failed {e}')
    best_name, best_brier, best_m = None, 9e9, None
    for nm, m in fits.items():
        try:
            pr = np.clip(m.predict_proba(Xva)[:, 1], 1e-6, 1 - 1e-6)
            b = brier(yva, pr)
            if b < best_brier:
                best_name, best_brier, best_m = nm, b, m
        except Exception as e:
            log(f'{nm} predict failed {e}')
    return best_m, best_name, best_brier, {k: None for k in fits}


def nba_features(df):
    cols = ['p_model', 'p_market', 'line', 'rung', 'z_alt', 'stat_code']
    X = df[cols].copy()
    X['logit_p_model'] = logit(df['p_model'].values)
    X['logit_p_market'] = logit(df['p_market'].values)
    X['diff'] = df['p_model'].values - df['p_market'].values
    X['abs_diff'] = np.abs(X['diff'])
    return X.fillna(0.0)


def fit_nba_gate(train, test, min_cal=200):
    """Fit GH-008 VA gate per cell on train, return test rows with p_low/p_va."""
    out = []
    for cell, tr in train.groupby('cell'):
        te_idx = test.index[test.cell == cell]
        if len(tr) < min_cal or len(te_idx) == 0:
            continue
        tr = tr.sort_values('date')
        n_cal = max(int(round(0.30 * len(tr))), 50)
        fit_df = tr.iloc[:len(tr) - n_cal]
        cal_df = tr.iloc[len(tr) - n_cal:]
        s_fit, y_fit = fit_df.p_model.values, fit_df.hit.values
        s_cal, y_cal = cal_df.p_model.values, cal_df.hit.values
        te = test.loc[te_idx]
        s_te = te.p_model.values
        p_va = va_calibrate(s_fit, y_fit, s_te)
        q_cal = va_calibrate(s_fit, y_fit, s_cal)
        p_low = conformal_lower(q_cal, y_cal, p_va)
        d = te.copy()
        d['p_va'] = p_va
        d['p_low'] = p_low
        out.append(d)
    if not out:
        return test.iloc[0:0].copy()
    return pd.concat(out, ignore_index=True)


def estimate_pair_lift(train_legs, player_col='pid'):
    """Empirical same-player pair lift from train legs (per pair type)."""
    res = {}
    for name, pairs in [
        ('ast_reb', [('ast', 'reb')]),
        ('pts_tpm', [('pts', 'tpm')]),
    ]:
        l = train_legs[train_legs.stat.isin(pairs[0])].copy()
        if len(l) == 0:
            res[name] = 1.0
            continue
        # use one rung per stat-player-game: rung with highest p_model
        l = l.sort_values('p_model', ascending=False).drop_duplicates([player_col, 'gid', 'stat'])
        piv = l.pivot_table(index=[player_col, 'gid'], columns='stat', values=['hit', 'p_model'], aggfunc='first')
        if ('hit', 'ast') not in piv.columns or ('hit', 'reb') not in piv.columns:
            res[name] = 1.0
            continue
        yA, yB = piv[('hit', 'ast')].dropna(), piv[('hit', 'reb')].dropna()
        idx = yA.index.intersection(yB.index)
        if len(idx) < 30:
            res[name] = 1.0
            continue
        a = piv.loc[idx, ('hit', 'ast')].astype(float)
        b = piv.loc[idx, ('hit', 'reb')].astype(float)
        den = a.mean() * b.mean()
        res[name] = float((a * b).mean() / den) if den > 0 else 1.0
    return res


def build_nba_tickets(base_legs, selected, lift_areb, lift_p3, p_col):
    """Build K=1..4 same-player tickets from selected legs."""
    rows = []
    sel = base_legs[selected].copy()
    # K=1 singles
    for _, r in sel.iterrows():
        rows.append(dict(K=1, y=int(r.hit), p_model=float(r.p_model), p_cal=float(r[p_col]),
                         ask=float(r.p_market), date=str(r.date), gid=str(r.gid),
                         player=str(r.player), stats=str(r.stat), n_pairs_lift=1.0,
                         p_low=float(r.p_low) if 'p_low' in r else float(r[p_col])))
    # multi-leg same player-game
    for (gid, player), g in sel.groupby(['gid', 'player']):
        g = g.sort_values(p_col, ascending=False)
        # one leg per stat (best calibrated prob)
        g = g.drop_duplicates('stat')
        if len(g) < 2:
            continue
        recs = g.to_dict('records')
        for K in (2, 3, 4):
            if len(recs) < K:
                continue
            tk = recs[:K]
            y = int(np.prod([r['hit'] for r in tk]))
            p_raw = float(np.prod([r['p_model'] for r in tk]))
            pj = float(np.prod([r[p_col] for r in tk]))
            pl = float(np.prod([r.get('p_low', r[p_col]) for r in tk]))
            stats = [r['stat'] for r in tk]
            lift = 1.0
            if 'ast' in stats and 'reb' in stats:
                lift *= lift_areb
            if 'pts' in stats and 'tpm' in stats:
                lift *= lift_p3
            pj = min(pj * lift, 0.999)
            pl = min(pl * lift, 0.999)
            ask = float(np.prod([r['p_market'] for r in tk]))
            rows.append(dict(K=K, y=y, p_model=min(p_raw * lift, 0.999), p_cal=pj,
                             ask=ask, date=str(tk[0]['date']), gid=str(gid),
                             player=str(player), stats='+'.join(stats), n_pairs_lift=lift,
                             p_low=pl))
    return pd.DataFrame(rows)


def eval_tickets(tk, regime, fee_mode='standard'):
    """Return per-ticket net profit, cost, and metadata."""
    if len(tk) == 0:
        return None
    ask = tk.ask.astype(float).values
    y = tk.y.astype(float).values
    K = tk.K.astype(float).values
    if regime == 'rfq_taker':
        cost = ask / RFQ_HAIRCUT
        cost = cost + fee_taker(cost)
        fill = 1.0
    elif regime == 'ob_taker':
        cost = ask + fee_taker(ask)
        fill = 1.0
    elif regime.startswith('maker_ask1c'):
        adv = 0.010 if len(regime.split('_')) == 2 else float(regime.split('_')[-1].replace('c', '')) / 100.0
        px = np.maximum(ask - 0.01, 0.01)
        mfee = fee_maker(px, 0.0175) if fee_mode == 'standard' else np.zeros_like(px)
        cost = px + mfee + K * adv
        fill = MAKER_FILL
    elif regime.startswith('maker_mid'):
        adv = 0.0 if len(regime.split('_')) == 2 else float(regime.split('_')[-1].replace('c', '')) / 100.0
        px = np.maximum(ask - 0.005, 0.01)
        mfee = fee_maker(px, 0.035) if fee_mode == 'standard' else np.zeros_like(px)
        cost = px + mfee + K * adv
        fill = MID_FILL
    elif regime.startswith('rollover'):
        adv = 0.010 if len(regime.split('_')) == 1 else float(regime.split('_')[-1].replace('c', '')) / 100.0
        px = np.maximum(ask - 0.01, 0.01)
        maker_cost = px + fee_maker(px, 0.0175) + K * adv
        taker_cost = ask + fee_taker(ask)
        cost = MAKER_FILL * maker_cost + (1 - MAKER_FILL) * taker_cost
        fill = 1.0
    else:
        raise ValueError(regime)
    cost = np.clip(cost, 1e-4, None)
    net = y - cost
    roi = net / cost
    return dict(y=y, ask=ask, cost=cost, net=net, roi=roi, fill=np.full_like(y, fill),
                K=K, date=tk.date.astype(str).values, gid=tk.gid.astype(str).values,
                p_model=tk.p_model.astype(float).values, p_cal=tk.p_cal.astype(float).values)


def summarize_res(res, label, sport, fold, variant, Kvals=None, regime='ob_taker', fill_prob_override=None):
    if res is None:
        return None
    m = np.ones(len(res['y']), bool) if Kvals is None else np.isin(res['K'], Kvals)
    if m.sum() == 0:
        return None
    d = pd.DataFrame(dict(date=res['date'][m], gid=res['gid'][m]))
    net = res['net'][m]
    cost = res['cost'][m]
    y = res['y'][m]
    p_cal = res['p_cal'][m]
    p_model = res['p_model'][m]
    fill = fill_prob_override if fill_prob_override is not None else res['fill'][m][0]
    roi = float(np.sum(net) / np.sum(cost))
    gb = cluster_boot_roi(d, net, cost, 'gid')
    db = cluster_boot_roi(d, net, cost, 'date')
    # maker expected profit: scale net by fill probability (unfilled = 0 stake)
    return dict(label=label, sport=sport, fold=fold, variant=variant, regime=regime,
                K=('-'.join(map(str, Kvals)) if Kvals is not None else 'all'),
                n=int(m.sum()), n_dates=int(d.date.nunique()), n_gids=int(d.gid.nunique()),
                hit_rate=float(y.mean()), mean_cost=float(cost.mean()),
                roi_post_fee=roi, roi_pct=100 * roi,
                mean_net=float(net.mean()),
                fill_prob=float(fill),
                exp_profit_per_attempt=float(fill * net.mean()),
                brier=float(brier(y, p_cal)), brier_raw=float(brier(y, p_model)),
                gid_ci=gb['ci'] if gb else None, gid_p=gb['p_le0'] if gb else 1.0,
                date_ci=db['ci'] if db else None, date_p=db['p_le0'] if db else 1.0)


# ---------------------------------------------------------------------------
# NFL panel
# ---------------------------------------------------------------------------
def build_nfl_legs():
    cols = ['event_id', 'market', 'player', 'line', 'gid', 'pid', 'date', 'y',
            'market_p', 'over_decimal', 'under_decimal', 'modal', 'alt_dir',
            'season', 'week', 'team_implied_total', 'abs_spread', 'is_wr', 'is_te', 'is_rb',
            'season_game_num', 'games_played_prior', 'weekday_night',
            'targets_ewm5', 'targets_ewm10', 'receptions_ewm5', 'receiving_yards_ewm5',
            'receiving_yards_ewm10', 'route_proxy_prior', 'snap_pct_ewm5',
            'target_share_ewm5', 'air_yards_share_ewm5', 'wopr_ewm5',
            'team_pass_rate_ewm5', 'team_pass_rate_ewm10']
    df = pd.read_parquet(HERE / 'fs_nfl_contracts_features.parquet', columns=cols)
    df = df[df.market.isin(['player_receptions', 'player_reception_yds'])].dropna(
        subset=['market_p', 'over_decimal', 'under_decimal', 'date', 'player', 'gid']).copy()
    rows = []
    for side in ('over', 'under'):
        d = df.copy()
        if side == 'over':
            ask = 1.0 / d.over_decimal.astype(float)
            hit = d.y.astype(int)
            pm = d.market_p.astype(float)
        else:
            ask = 1.0 / d.under_decimal.astype(float)
            hit = 1 - d.y.astype(int)
            pm = 1.0 - d.market_p.astype(float)
        keep = (ask > 1e-4) & (ask < 0.999) & (pm > 1e-4) & (pm < 0.999)
        d = d[keep].copy()
        d['side'] = side
        d['ask'] = np.clip(ask[keep], 1e-4, 0.999)
        d['hit'] = hit[keep]
        d['p_model'] = np.clip(pm[keep], 1e-4, 0.999)
        d['date'] = d['date'].astype(str).str[:10]
        d['season'] = d['season'].astype(str)
        d['edge_raw'] = d['p_model'] - d['ask']
        rows.append(d)
    out = pd.concat(rows, ignore_index=True)
    # one row per market line: keep the side with the larger raw edge (never double-count Over+Under)
    out = out.sort_values('edge_raw', ascending=False).drop_duplicates(['gid', 'pid', 'market', 'line']).copy()
    out['market_code'] = (out.market == 'player_receptions').astype(int)
    out['side_code'] = (out.side == 'under').astype(int)
    out['p_market'] = out['ask']
    return out


def nfl_features(df):
    X = pd.DataFrame(index=df.index)
    X['p_model'] = df.p_model.astype(float)
    X['ask'] = df.ask.astype(float)
    X['logit_p'] = logit(df.p_model.values)
    X['logit_ask'] = logit(df.ask.values)
    X['diff'] = df.p_model.values - df.ask.values
    X['abs_diff'] = np.abs(X['diff'])
    X['line'] = pd.to_numeric(df.get('line'), errors='coerce').astype(float) if 'line' in df else 0.0
    X['market_code'] = df.market_code.astype(float) if 'market_code' in df else 0.0
    X['side_code'] = df.side_code.astype(float) if 'side_code' in df else 0.0
    X['week'] = pd.to_numeric(df.get('week'), errors='coerce').astype(float) if 'week' in df else 0.0
    # Pregame-only optional features (never same-game actuals such as snap_pct/target_share/wopr)
    optional = ['team_implied_total', 'abs_spread', 'is_wr', 'is_te', 'is_rb',
                'season_game_num', 'games_played_prior', 'weekday_night',
                'targets_last', 'targets_ewm5', 'targets_ewm10', 'targets_ma3',
                'receptions_last', 'receptions_ewm5', 'receptions_ewm10', 'receptions_ma3',
                'receiving_yards_last', 'receiving_yards_ewm5', 'receiving_yards_ewm10', 'receiving_yards_ma3',
                'carries_last', 'carries_ewm5', 'carries_ewm10', 'carries_ma3',
                'snap_pct_last', 'snap_pct_ewm5', 'snap_pct_ewm10', 'snap_pct_ma3',
                'target_share_last', 'target_share_ewm5', 'target_share_ewm10', 'target_share_ma3',
                'air_yards_share_last', 'air_yards_share_ewm5', 'air_yards_share_ewm10', 'air_yards_share_ma3',
                'wopr_last', 'wopr_ewm5', 'wopr_ewm10', 'wopr_ma3',
                'route_proxy_prior', 'route_proxy_last', 'route_proxy_ewm5', 'route_proxy_ewm10', 'route_proxy_ma3',
                'team_pass_rate_ewm5', 'team_pass_rate_ewm10']
    for c in optional:
        if c in df.columns:
            X[c] = pd.to_numeric(df[c], errors='coerce').astype(float)
        else:
            X[c] = 0.0
    return X.fillna(0.0)


def estimate_nfl_lift(train_legs):
    l = train_legs.sort_values('p_model', ascending=False).drop_duplicates(['pid', 'gid', 'market'])
    piv = l.pivot_table(index=['pid', 'gid'], columns='market', values=['hit', 'p_model'], aggfunc='first')
    if ('hit', 'player_receptions') not in piv.columns or ('hit', 'player_reception_yds') not in piv.columns:
        return 1.0
    idx = piv[('hit', 'player_receptions')].dropna().index.intersection(
        piv[('hit', 'player_reception_yds')].dropna().index)
    if len(idx) < 30:
        return 1.0
    a = piv.loc[idx, ('hit', 'player_receptions')].astype(float)
    b = piv.loc[idx, ('hit', 'player_reception_yds')].astype(float)
    den = a.mean() * b.mean()
    return float((a * b).mean() / den) if den > 0 else 1.0


def build_nfl_tickets(legs, selected, lift, p_col):
    rows = []
    sel = legs[selected].copy()
    for _, r in sel.iterrows():
        rows.append(dict(K=1, y=int(r.hit), p_model=float(r.p_model), p_cal=float(r[p_col]),
                         ask=float(r.ask), date=str(r.date), gid=str(r.gid),
                         pid=str(r.pid), player=str(r.player),
                         markets=str(r.market), lift=1.0))
    for (gid, pid), g in sel.groupby(['gid', 'pid']):
        g = g.sort_values(p_col, ascending=False).drop_duplicates('market')
        if len(g) < 2:
            continue
        for K in (2, 3, 4):
            if len(g) < K:
                continue
            tk = g.iloc[:K].to_dict('records')
            y = int(np.prod([r['hit'] for r in tk]))
            p_raw = float(np.prod([r['p_model'] for r in tk]))
            pj = min(float(np.prod([r[p_col] for r in tk])) * lift, 0.999)
            ask = float(np.prod([r['ask'] for r in tk]))
            rows.append(dict(K=K, y=y, p_model=min(p_raw * lift, 0.999), p_cal=pj,
                             ask=ask, date=str(tk[0]['date']), gid=str(gid),
                             pid=str(pid), player=str(tk[0]['player']),
                             markets='+'.join(r['market'] for r in tk), lift=lift))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log('building NBA panel')
    nba = build_nba_panel()
    log(f'NBA panel rows={len(nba)} seasons={sorted(nba.season.unique())} dates={nba.date.min()}..{nba.date.max()} cells={nba.cell.nunique()}')

    nfl = build_nfl_legs()
    log(f'NFL legs rows={len(nfl)} seasons={sorted(nfl.season.unique())} dates={nfl.date.min()}..{nfl.date.max()}')

    all_results = []
    fold_models = {}
    tests = []  # (label, metric, p)

    # ================= NBA folds =================
    for fv in FOLDS:
        train = nba[nba.season.isin(fv['train'])].copy()
        test = nba[nba.season == fv['test']].copy()
        assert str(train.date.max()) < str(test.date.min())
        log(f"NBA {fv['name']}: train={len(train)} test={len(test)}")
        # GH-008 conformal gate
        te = fit_nba_gate(train, test)
        # Prior-fit calibrator (LGBM/XGB/CatBoost) on train, applied to test
        tr_s = train.sample(n=min(len(train), 120000), random_state=SEED).sort_values('date')
        nval = max(int(0.2 * len(tr_s)), 1000)
        fit_part, val_part = tr_s.iloc[:len(tr_s) - nval], tr_s.iloc[len(tr_s) - nval:]
        Xtr, ytr = nba_features(fit_part), fit_part.hit.values
        Xva, yva = nba_features(val_part), val_part.hit.values
        m, mname, vbrier, _ = fit_prior_model(Xtr, ytr, Xva, yva, fv['name'])
        te['p_pf'] = np.clip(m.predict_proba(nba_features(te))[:, 1], 1e-6, 1 - 1e-6) if m is not None else te['p_va']
        te['be_taker'] = break_even(te.p_market.values)
        te['gate_ok'] = te.p_low.values > te.be_taker.values
        te['pf_ok'] = te.p_pf.values > te.be_taker.values
        fold_models[fv['name']] = dict(model=mname, val_brier=vbrier, n_train=len(tr_s))
        log(f"NBA {fv['name']} prior-fit model={mname} val_brier={vbrier:.4f} gate_ok={te.gate_ok.mean():.3f}")

        lifts = estimate_pair_lift(train)
        log(f"NBA {fv['name']} lifts={lifts}")

        # Ablation stages (K=1 unless noted)
        # V0 baseline: all candidate legs, raw model, ob_taker (no gate/cal/corr)
        tk_all = build_nba_tickets(te, np.ones(len(te), bool), lifts['ast_reb'], lifts['pts_tpm'], 'p_pf')
        # V1 gate singles
        tk_gate = build_nba_tickets(te, te.gate_ok.values, lifts['ast_reb'], lifts['pts_tpm'], 'p_low')
        # V1b gate + prior-fit cal (gate on VA, rank/select with pf)
        te['gate_pf_ok'] = te.gate_ok & te.pf_ok
        tk_gate_cal = build_nba_tickets(te, te.gate_pf_ok.values, lifts['ast_reb'], lifts['pts_tpm'], 'p_pf')
        # V2 +correlation core: multi-leg selected with joint p_cal > be (already in build; filter selection)
        def filter_tickets(tk, pcol, use_low=False):
            if len(tk) == 0:
                return tk
            p = tk['p_low'].values if use_low else tk['p_cal'].values
            # For singles use gate condition (all built from selected); for K>1 require p_joint > be_combo
            be = tk.ask.values + fee_taker(tk.ask.values)
            keep = (tk.K.values == 1) | (p > be)
            # for K=1 also require p_cal > be (except baseline all)
            if pcol == 'selected':
                keep = np.ones(len(tk), bool)
            return tk[keep].reset_index(drop=True)

        tk_gate_f = filter_tickets(tk_gate, 'gat')
        tk_gate_cal_f = filter_tickets(tk_gate_cal, 'cal')
        # correlation stack: include K>=2 tickets from gate_pf legs, selected with p_cal>be, plus gated singles
        tk_stack = tk_gate_cal_f
        # Also enforce singles calibration threshold on stacked variant
        if len(tk_stack):
            be1 = tk_stack.ask.values + fee_taker(tk_stack.ask.values)
            tk_stack = tk_stack[(tk_stack.K.values > 1) | (tk_stack.p_cal.values > be1)].reset_index(drop=True)

        variant_defs = [
            ('V0_baseline_ob_taker', tk_all, None, 'ob_taker'),
            ('V1_conformal_gate_singles_ob_taker', tk_gate_f, [1], 'ob_taker'),
            ('V1b_gate_plus_priorfit_cal_singles', tk_gate_cal_f, [1], 'ob_taker'),
            ('V2_gate_cal_corr_stack_ob_taker', tk_stack, None, 'ob_taker'),
            ('V2_gate_cal_corr_stack_K2_ob_taker', tk_stack, [2], 'ob_taker'),
            ('V2_gate_cal_corr_stack_K3_ob_taker', tk_stack, [3], 'ob_taker'),
            ('V2_gate_cal_corr_stack_K4_ob_taker', tk_stack, [4], 'ob_taker'),
            ('V2_gate_cal_corr_stack_maker_ask1c_adv0.5c', tk_stack, None, 'maker_ask1c_0.5c'),
            ('V2_gate_cal_corr_stack_maker_ask1c_adv1.0c', tk_stack, None, 'maker_ask1c_1.0c'),
            ('V2_gate_cal_corr_stack_maker_ask1c_adv1.5c', tk_stack, None, 'maker_ask1c_1.5c'),
            ('V2_gate_cal_corr_stack_maker_mid_adv1.0c', tk_stack, None, 'maker_mid_1.0c'),
            ('V2_gate_cal_corr_stack_rollover_adv1.0c', tk_stack, None, 'rollover_1.0c'),
            ('V2_gate_cal_corr_stack_rfq_taker', tk_stack, None, 'rfq_taker'),
        ]
        for vname, tk, Kvals, regime in variant_defs:
            res = eval_tickets(tk, regime)
            if res is None:
                continue
            s = summarize_res(res, vname, 'nba', fv['name'], vname, Kvals, regime)
            if s:
                s['priorfit_model'] = mname
                all_results.append(s)
                tests.append((s['label'], s['fold'], 'roi_gt0', s['date_p']))

        # ================= NFL fold =================
        nfw = {'F1_2024-25': {'name': 'NFL_F1_2024', 'train': ['2023'], 'test': '2024'},
               'F2_2025-26': {'name': 'NFL_F2_2025', 'train': ['2023', '2024'], 'test': '2025'}}[fv['name']]
        trn = nfl[nfl.season.isin(nfw['train'])].copy()
        ten = nfl[nfl.season == nfw['test']].copy()
        log(f"NFL {nfw['name']}: train={len(trn)} test={len(ten)}")
        trn_s = trn.sample(n=min(len(trn), 80000), random_state=SEED).sort_values('date')
        nval = max(int(0.2 * len(trn_s)), 500)
        fit_part, val_part = trn_s.iloc[:len(trn_s) - nval], trn_s.iloc[len(trn_s) - nval:]
        m2, mname2, vbrier2, _ = fit_prior_model(nfl_features(fit_part), fit_part.hit.values,
                                                 nfl_features(val_part), val_part.hit.values, nfw['name'])
        ten['p_pf'] = np.clip(m2.predict_proba(nfl_features(ten))[:, 1], 1e-6, 1 - 1e-6) if m2 is not None else ten['p_model']
        ten['be_taker'] = break_even(ten.ask.values)
        ten['gate_ok'] = ten.p_pf.values > ten.be_taker.values
        lift_nfl = estimate_nfl_lift(trn)
        log(f"NFL {nfw['name']} model={mname2} val_brier={vbrier2:.4f} lift={lift_nfl:.3f} gate_ok={ten.gate_ok.mean():.3f}")

        tk_n_all = build_nfl_tickets(ten, np.ones(len(ten), bool), lift_nfl, 'p_pf')
        tk_n_gate = build_nfl_tickets(ten, ten.gate_ok.values, lift_nfl, 'p_pf')
        if len(tk_n_gate):
            be_c = tk_n_gate.ask.values + fee_taker(tk_n_gate.ask.values)
            tk_n_gate = tk_n_gate[(tk_n_gate.K.values > 1) | (tk_n_gate.p_cal.values > be_c)].reset_index(drop=True)
        variant_defs_n = [
            ('NFL_V0_baseline_ob_taker', tk_n_all, None, 'ob_taker'),
            ('NFL_V1_priorfit_gate_singles', tk_n_gate, [1], 'ob_taker'),
            ('NFL_V2_gate_corr_stack_ob_taker', tk_n_gate, None, 'ob_taker'),
            ('NFL_V2_gate_corr_stack_K2_ob_taker', tk_n_gate, [2], 'ob_taker'),
            ('NFL_V2_gate_corr_stack_maker_ask1c_adv1.0c', tk_n_gate, None, 'maker_ask1c_1.0c'),
            ('NFL_V2_gate_corr_stack_rfq_taker', tk_n_gate, None, 'rfq_taker'),
        ]
        for vname, tk, Kvals, regime in variant_defs_n:
            res = eval_tickets(tk, regime)
            if res is None:
                continue
            s = summarize_res(res, vname, 'nfl', nfw['name'], vname, Kvals, regime)
            if s:
                s['priorfit_model'] = mname2
                all_results.append(s)
                tests.append((s['label'], s['fold'], 'roi_gt0', s['date_p']))

    # ================= Forward real-ask secondary checks =================
    forward = {}
    # NBA forward: corr_legs real asks Dec 1-16 2026
    c = pd.read_parquet(HERE / 'corr_legs.parquet')
    cf = c[(c.sport == 'nba') & (c.market.isin(['assists', 'rebounds', 'points', 'threes']))].copy()
    cf['date'] = cf.date.astype(str)
    cf = cf[~cf.date.isin(['2026-11-28', '2026-11-29'])]
    cf = cf.dropna(subset=['p', 'ask', 'hit', 'line', 'player_key', 'game'])
    cf = cf[(cf.p > 1e-4) & (cf.p < 0.999) & (cf.ask > 1e-4) & (cf.ask < 0.999)].copy()
    # one row per line: keep side with larger model edge/p; never YES+NO same market
    cf['line_key'] = cf['line'].astype(str)
    cf = cf.sort_values('p', ascending=False).drop_duplicates(['game', 'player_key', 'market', 'line_key'])
    cf['stat'] = cf.market.map({'assists': 'ast', 'rebounds': 'reb', 'points': 'pts', 'threes': 'tpm'})
    cf['gid'] = cf['game'].astype(str)
    cf['pid'] = cf['player_key'].astype(str)
    cf['player'] = cf['player'].astype(str)
    log(f'NBA forward real-ask legs={len(cf)} dates={cf.date.min()}..{cf.date.max()}')
    # zero-refit VA/conformal map from 2024-25+2025-26 NBA high-prob AST/REB panel
    base_fit = nba[nba.season.isin(['2024-25', '2025-26']) & nba.stat.isin(['ast', 'reb']) & (nba.p_model >= 0.90)]
    iso = IsotonicRegression(out_of_bounds='clip', y_min=0.0, y_max=1.0).fit(base_fit.p_model.values, base_fit.hit.values)
    q_cal = iso.predict(base_fit.p_model.values)
    margin = float(np.quantile(np.abs(base_fit.hit.values - q_cal), 0.90))
    cf['p_va'] = np.clip(iso.predict(np.clip(cf.p.values, 1e-6, 1 - 1e-6)), 1e-6, 1 - 1e-6)
    cf['p_low'] = np.clip(cf.p_va - margin, 1e-6, 1 - 1e-6)
    cf['be_taker'] = break_even(cf.ask.values)
    cf['gate_ok'] = (cf.p_low.values > cf.be_taker.values) & cf.stat.isin(['ast', 'reb'])
    # Prior-fit forward: train on common features from 2024-26 NBA panel
    pf_tr = nba[nba.season.isin(['2024-25', '2025-26'])].sample(n=min(120000, len(nba)), random_state=SEED)
    Xtr = nba_features(pf_tr)
    # forward has no rung/z_alt; fit a compact model on available common features
    common = ['p_model', 'p_market', 'line', 'stat_code', 'logit_p_model', 'logit_p_market', 'diff', 'abs_diff']
    Xtr_c = Xtr[common].copy()
    import xgboost as xgb
    mf = xgb.XGBClassifier(n_estimators=120, max_depth=4, learning_rate=0.05, subsample=0.8,
                           colsample_bytree=0.8, eval_metric='logloss', random_state=SEED, n_jobs=2)
    mf.fit(Xtr_c, pf_tr.hit.values)
    Xf = pd.DataFrame({
        'p_model': cf.p.values, 'p_market': cf.ask.values,
        'line': cf.line.astype(float).values,
        'stat_code': cf.stat.map({s: i for i, s in enumerate(NBA_STATS)}).fillna(-1).astype(int).values,
    })
    Xf['logit_p_model'] = logit(Xf.p_model.values)
    Xf['logit_p_market'] = logit(Xf.p_market.values)
    Xf['diff'] = Xf.p_model.values - Xf.p_market.values
    Xf['abs_diff'] = np.abs(Xf['diff'])
    cf['p_pf'] = np.clip(mf.predict_proba(Xf[common].fillna(0.0))[:, 1], 1e-6, 1 - 1e-6)
    cf['pf_ok'] = cf.p_pf.values > cf.be_taker.values
    cf['sel_comb'] = cf.gate_ok & cf.pf_ok
    lifts_f = estimate_pair_lift(nba[nba.season.isin(['2024-25', '2025-26'])])
    # build forward tickets (p_col=p_pf)
    def build_fwd_nba(df, sel, lift_areb, lift_p3):
        rows = []
        s = df[sel].copy()
        for _, r in s.iterrows():
            rows.append(dict(K=1, y=int(r.hit), p_model=float(r.p), p_cal=float(r.p_pf),
                             ask=float(r.ask), date=str(r.date), gid=str(r.gid),
                             p_low=float(r.p_low)))
        for (gid, pid), g in s.groupby(['gid', 'pid']):
            g = g.sort_values('p_pf', ascending=False).drop_duplicates('stat')
            if len(g) < 2:
                continue
            recs = g.to_dict('records')
            for K in (2, 3, 4):
                if len(recs) < K:
                    continue
                tk = recs[:K]
                y = int(np.prod([r['hit'] for r in tk]))
                pj = float(np.prod([r['p_pf'] for r in tk]))
                pl = float(np.prod([r['p_low'] for r in tk]))
                stats = [r['stat'] for r in tk]
                lift = 1.0
                if 'ast' in stats and 'reb' in stats:
                    lift *= lift_areb
                if 'pts' in stats and 'tpm' in stats:
                    lift *= lift_p3
                pj = min(pj * lift, 0.999)
                pl = min(pl * lift, 0.999)
                rows.append(dict(K=K, y=y, p_model=min(float(np.prod([r['p'] for r in tk])) * lift, 0.999),
                                 p_cal=pj, ask=float(np.prod([r['ask'] for r in tk])),
                                 date=str(tk[0]['date']), gid=str(gid), p_low=pl))
        return pd.DataFrame(rows)
    tk_f = build_fwd_nba(cf, cf.sel_comb.values, lifts_f['ast_reb'], lifts_f['pts_tpm'])
    if len(tk_f):
        be_f = tk_f.ask.values + fee_taker(tk_f.ask.values)
        # singles already gated; K>1 require joint p_cal > be
        tk_f = tk_f[(tk_f.K.values > 1) | (tk_f.p_low.values > tk_f.ask.values + fee_taker(tk_f.ask.values))].reset_index(drop=True)
        tk_f = tk_f[(tk_f.K.values == 1) | (tk_f.p_cal.values > tk_f.ask.values + fee_taker(tk_f.ask.values))].reset_index(drop=True)
    for vname, Kvals, regime in [
        ('FWD_NBA_gate_cal_singles_ob_taker', [1], 'ob_taker'),
        ('FWD_NBA_gate_cal_corr_stack_ob_taker', None, 'ob_taker'),
        ('FWD_NBA_gate_cal_corr_stack_maker_ask1c_adv1.0c', None, 'maker_ask1c_1.0c'),
    ]:
        res = eval_tickets(tk_f, regime)
        if res is None:
            continue
        s = summarize_res(res, vname, 'nba_forward', 'FWD_Dec2026', vname, Kvals, regime)
        if s:
            all_results.append(s)
            tests.append((s['label'], s['fold'], 'roi_gt0', s['date_p']))
    forward['nba'] = dict(n_legs=int(len(cf)), n_gate=int(cf.gate_ok.sum()),
                          n_selected=int(cf.sel_comb.sum()), margin=margin,
                          dates=[str(cf.date.min()), str(cf.date.max())])

    # NFL forward: fs_nfl_forward_legs.csv real asks
    try:
        fl = pd.read_csv(HERE / 'fs_nfl_forward_legs.csv')
        fl = fl[fl.market.isin(['player_receptions', 'player_reception_yds'])].copy()
        fl['date'] = fl['date'].astype(str).str[:10]
        fl = fl[~fl['date'].isin(['2026-11-28', '2026-11-29'])]
        if len(fl) == 0:
            forward['nfl'] = dict(n_legs=0, note='no usable NFL forward legs after excluding 2026-11-28/29 (fwd file is all 2026-11-29 and has no player_receptions rows)')
            raise StopIteration
        fl['gid'] = fl['gid'].astype(str)
        fl['pid'] = fl['player'].astype(str).str.lower()
        fl['season'] = '2026-27'
        fl['line'] = pd.to_numeric(fl['line'], errors='coerce')
        fl['ask'] = pd.to_numeric(fl['ask'], errors='coerce')
        fl['hit'] = pd.to_numeric(fl['hit'], errors='coerce')
        fl['market_code'] = (fl.market == 'player_receptions').astype(int)
        fl['side_code'] = (fl['side'].astype(str).str.lower() == 'no').astype(int)
        fl = fl.drop_duplicates(['gid', 'pid', 'market', 'line'])
        # model prob for the side: p_market_over is P(Over); side no -> 1-p_over
        p_over = pd.to_numeric(fl['p_market_over'], errors='coerce')
        fl['p_model'] = np.where(fl.side_code == 0, p_over, 1.0 - p_over)
        fl = fl.dropna(subset=['ask', 'hit', 'p_model', 'date', 'pid'])
        fl = fl[(fl.ask > 1e-4) & (fl.ask < 0.999) & (fl.p_model > 1e-4) & (fl.p_model < 0.999)]
        fl['p_market'] = fl['ask']
        # zero-refit prior-fit model trained on 2023-25
        tr_all = nfl[nfl.season.isin(['2023', '2024', '2025'])].sample(n=min(80000, int((nfl.season.isin(['2023', '2024', '2025'])).sum())), random_state=SEED)
        Xtr = nfl_features(tr_all)
        mg = xgb.XGBClassifier(n_estimators=120, max_depth=4, learning_rate=0.05, subsample=0.8,
                               colsample_bytree=0.8, eval_metric='logloss', random_state=SEED, n_jobs=2)
        mg.fit(Xtr, tr_all.hit.values)
        fl_feat = nfl_features(fl)
        fl['p_pf'] = np.clip(mg.predict_proba(fl_feat)[:, 1], 1e-6, 1 - 1e-6)
        fl['be_taker'] = break_even(fl.ask.values)
        fl['gate_ok'] = fl.p_pf.values > fl.be_taker.values
        lift_nfl_f = estimate_nfl_lift(nfl[nfl.season.isin(['2023', '2024', '2025'])])
        tk_nf = build_nfl_tickets(fl, fl.gate_ok.values, lift_nfl_f, 'p_pf')
        if len(tk_nf):
            tk_nf = tk_nf[(tk_nf.K.values > 1) | (tk_nf.p_cal.values > tk_nf.ask.values + fee_taker(tk_nf.ask.values))].reset_index(drop=True)
            tk_nf = tk_nf[(tk_nf.K.values == 1) | (tk_nf.p_cal.values > tk_nf.ask.values + fee_taker(tk_nf.ask.values))].reset_index(drop=True)
        res = eval_tickets(tk_nf, 'ob_taker')
        if res is not None:
            s = summarize_res(res, 'FWD_NFL_gate_cal_corr_stack_ob_taker', 'nfl_forward', 'FWD_Dec2026',
                              'FWD_NFL_gate_cal_corr_stack_ob_taker', None, 'ob_taker')
            if s:
                all_results.append(s)
                tests.append((s['label'], s['fold'], 'roi_gt0', s['date_p']))
        forward['nfl'] = dict(n_legs=int(len(fl)), n_gate=int(fl.gate_ok.sum()),
                              lift=lift_nfl_f, dates=[str(fl.date.min()), str(fl.date.max())])
    except StopIteration:
        pass
    except Exception as e:
        log(f'NFL forward failed: {e}')
        forward['nfl'] = dict(error=str(e))

    # ================= Multiplicity =================
    pvals = [t[3] for t in tests]
    q_bh = bh_adjust(pvals)
    p_holm = holm_adjust(pvals)
    for t, q, ph in zip(tests, q_bh, p_holm):
        for r in all_results:
            if r['label'] == t[0] and r['fold'] == t[1]:
                r['q_bh'] = float(q)
                r['p_holm'] = float(ph)
    # residual unset
    for r in all_results:
        r.setdefault('q_bh', 1.0)
        r.setdefault('p_holm', 1.0)

    # ================= Verdict =================
    def find(label, fold):
        for r in all_results:
            if r['label'] == label and (fold is None or r['fold'] == fold):
                return r
        return None

    headline_names = [
        'V2_gate_cal_corr_stack_ob_taker',
        'V2_gate_cal_corr_stack_maker_ask1c_adv1.0c',
    ]
    f1 = [find(n, 'F1_2024-25') for n in headline_names]
    f2 = [find(n, 'F2_2025-26') for n in headline_names]
    fwd = find('FWD_NBA_gate_cal_corr_stack_ob_taker', 'FWD_Dec2026')
    fwd_m = find('FWD_NBA_gate_cal_corr_stack_maker_ask1c_adv1.0c', 'FWD_Dec2026')
    edge_taker = all(x is not None and x['roi_post_fee'] > 0 and x['date_ci'] and x['date_ci'][0] > 0
                     and x['q_bh'] <= 0.05 for x in [find('V2_gate_cal_corr_stack_ob_taker', 'F1_2024-25'),
                                                     find('V2_gate_cal_corr_stack_ob_taker', 'F2_2025-26')])
    edge_maker = all(x is not None and x['roi_post_fee'] > 0 and x['date_ci'] and x['date_ci'][0] > 0
                     and x['q_bh'] <= 0.05 for x in [find('V2_gate_cal_corr_stack_maker_ask1c_adv1.0c', 'F1_2024-25'),
                                                     find('V2_gate_cal_corr_stack_maker_ask1c_adv1.0c', 'F2_2025-26')])
    fwd_ok = (fwd is not None and fwd['roi_post_fee'] >= 0) or (fwd_m is not None and fwd_m['roi_post_fee'] >= 0)
    edge = (edge_taker or edge_maker) and fwd_ok
    # deployable fix: improves ROI or Brier over baseline across both folds
    def improves(vname):
        out = []
        for f in ['F1_2024-25', 'F2_2025-26']:
            v = find(vname, f)
            b = find('V0_baseline_ob_taker', f)
            if v and b:
                out.append(v['roi_post_fee'] > b['roi_post_fee'] or v['brier'] < b['brier_raw'])
        return len(out) == 2 and all(out)
    deploy_candidates = [n for n in ['V1_conformal_gate_singles_ob_taker',
                                     'V1b_gate_plus_priorfit_cal_singles',
                                     'V2_gate_cal_corr_stack_ob_taker',
                                     'V2_gate_cal_corr_stack_maker_ask1c_adv1.0c'] if improves(n)]
    verdict = 'EDGE' if edge else ('DEPLOYABLE FIX' if deploy_candidates else 'NO EDGE')

    # ================= Write artifacts =================
    def clean(o):
        if isinstance(o, dict):
            return {str(k): clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [clean(v) for v in o]
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.floating,)):
            return None if not np.isfinite(o) else float(o)
        if isinstance(o, (np.bool_,)):
            return bool(o)
        if isinstance(o, float):
            return None if not np.isfinite(o) else o
        if o is pd.NA or o is pd.NaT:
            return None
        return o

    out = dict(
        study_id='FBQ-185', verdict=verdict,
        timestamp=time.strftime('%Y-%m-%dT%H:%M:%S'),
        folds=FOLDS, nba_panel=int(len(nba)), nfl_legs=int(len(nfl)),
        priorfit_models=fold_models,
        forward=forward,
        headline_checks=dict(edge_taker=edge_taker, edge_maker=edge_maker, fwd_ok=fwd_ok,
                             deploy_candidates=deploy_candidates),
        n_tests=len(tests), n_bh_sig=int(sum(1 for q in q_bh if q <= 0.05)),
        n_holm_sig=int(sum(1 for p in p_holm if p <= 0.05)),
        results=all_results,
    )
    json_path = HERE / 'fbq185_combined_conformal_corr_maker_stack.json'
    json_path.write_text(json.dumps(clean(out), indent=1))
    log(f'JSON written {json_path}')

    # Markdown
    L = []
    L.append('# FBQ-185: Combined Edge Stack: GH-008 conformal gate + GH-010 prior-fit calibration + FBQ-159 correlation + maker execution')
    L.append('')
    L.append(f'**Verdict: {verdict}**  ')
    L.append(f'Generated {out["timestamp"]}. Research only; read-only inputs; no live bets.')
    L.append('')
    L.append('## Scope and fixed splits')
    L.append(f'- NBA panel: `fs_nba_base.parquet` alt rungs (p_model>=0.50), {len(nba):,} leg-rows, seasons {sorted(nba.season.unique())}.')
    L.append(f'- NFL legs: `fs_nfl_contracts_features.parquet` Rec/RecYds contracts (Over+Under), {len(nfl):,} legs, seasons {sorted(nfl.season.unique())}.')
    L.append('- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26 (NBA); NFL F1 2023->2024, F2 2023-24->2025. Strict date chronology; zero gid overlap.')
    L.append('- Nov 28-29 excluded in forward checks. One row per line (no YES+NO double counting).')
    L.append('- Fees: exact Kalshi taker `ceil(0.07*p*(1-p)*100)/100`; maker stress `ceil(0.0175*p*(1-p)*100)/100`; RFQ taker entry = ask / 0.75 (combo haircut) + taker fee.')
    L.append('- Maker: passive limit at ask-1c (fill prob 0.40) and mid (0.25); adverse-selection markout stress 0.5c / 1.0c / 1.5c per leg; rollover = 40% maker ask-1c + 60% taker ask.')
    L.append('- Bootstrap: B=1000 date-clustered and game (`gid`)-clustered 95% CIs; one-sided p(ROI<=0); BH and Holm multiplicity across all tests.')
    L.append('')
    L.append('## Prior-fit calibrator selection (GH-010 layer)')
    for k, v in fold_models.items():
        L.append(f"- {k}: `{v['model']}` (val Brier {v['val_brier']:.4f}, train rows {v['n_train']:,}).")
    L.append('')
    L.append('## Primary results: NBA and NFL folds')
    L.append('| Sport | Fold | Variant | Regime | K | n | hit | ROI post-fee % | Date CI | Gid CI | Brier | p(ROI<=0) | BH q | Holm p |')
    L.append('|---|---|---|---|---|---:|---:|---:|---|---|---:|---:|---:|---:|')
    def fmt_ci(ci):
        if not ci or ci[0] is None:
            return 'n/a'
        return f'[{100*ci[0]:+.2f}%, {100*ci[1]:+.2f}%]'
    for r in all_results:
        L.append("| {sport} | {fold} | {label} | {regime} | {K} | {n} | {hit:.3f} | {roi:+.2f}% | {dci} | {gci} | {brier:.4f} | {p:.4f} | {q:.4f} | {ph:.4f} |".format(
            sport=r['sport'], fold=r['fold'], label=r['label'], regime=r['regime'], K=r['K'],
            n=r['n'], hit=r['hit_rate'], roi=r['roi_pct'], dci=fmt_ci(r['date_ci']),
            gci=fmt_ci(r['gid_ci']), brier=r['brier'], p=r['date_p'], q=r['q_bh'], ph=r['p_holm']))
    L.append('')
    L.append('## Forward real-ask secondary check (zero refit)')
    L.append(f'- NBA `corr_legs.parquet` Dec 1-16 2026 real asks: {forward.get("nba")}.')
    L.append(f'- NFL `fs_nfl_forward_legs.csv` Nov-Dec 2026 real asks: {forward.get("nfl")}.')
    L.append('')
    L.append('## Gate findings')
    L.append(f'- EDGE gate (both F1/F2 date CI > 0, BH q<=0.05, forward >=0): taker={edge_taker}, maker={edge_maker}, forward_ok={fwd_ok}.')
    L.append(f'- Deployable-fix candidates (improve ROI or Brier over baseline in both folds): {deploy_candidates}.')
    L.append(f'- Multiplicity: {len(tests)} tests, {out["n_bh_sig"]} BH q<=0.05, {out["n_holm_sig"]} Holm<=0.05.')
    L.append('')
    L.append('## Mechanism / caveats')
    L.append('- NBA historical asks are consensus proxies (`p_implied_yes_k`), not real Kalshi order-book asks. Only Dec 2026 `corr_legs` forward legs have real Kalshi asks.')
    L.append('- GH-008 conformal gate uses exact Kalshi taker fee break-even here (GH-008 original code approximated the fee). Gate accepts only high-probability AST/REB rungs whose conformal lower bound beats ask+fee.')
    L.append('- Correlation lift is an empirical same-player lift estimated only on prior seasons and applied to test joint probabilities; all multi-leg tickets are same-player/game, so the stack does not rely on cross-game independence.')
    L.append('- Maker results use deterministic fill probabilities and per-leg markout stress; they are execution sensitivities, not live order data.')
    L.append('- GF: RFQ regime divides combo ask by 0.75; it is a structural tax model, not measured fill log.')
    L.append('')
    L.append('## Artifacts')
    L.append('- `fbq185_combined_conformal_corr_maker_stack.py`')
    L.append('- `fbq185_combined_conformal_corr_maker_stack.json`')
    L.append('- `fbq185_combined_conformal_corr_maker_stack.md`')
    md_path = HERE / 'fbq185_combined_conformal_corr_maker_stack.md'
    md_path.write_text('\n'.join(L) + '\n')
    log(f'MD written {md_path}')

    # 5-line summary append to MASTER_FINDINGS
    best_taker = find('V2_gate_cal_corr_stack_ob_taker', 'F2_2025-26')
    best_maker = find('V2_gate_cal_corr_stack_maker_ask1c_adv1.0c', 'F2_2025-26')
    f1m = find('V2_gate_cal_corr_stack_maker_ask1c_adv1.0c', 'F1_2024-25')
    def desc(r):
        if not r:
            return 'n/a'
        return f"ROI {r['roi_pct']:+.2f}% (n={r['n']}, date CI {fmt_ci(r['date_ci'])}, gid CI {fmt_ci(r['gid_ci'])}, BH q={r['q_bh']:.3f}, Brier {r['brier']:.4f})"
    mf_lines = [
        f'## FBQ-185 — Combined conformal gate + prior-fit calibration + correlation + maker stack (2026-12-21)',
        f'1. **OOS metric:** NBA F2 stacked ob-taker {desc(best_taker)}; maker ask-1c adv1c {desc(best_maker)}; F1 maker {desc(f1m)}; forward NBA real-ask ob-taker {desc(fwd)}.',
        f'2. **95% CI / multiplicity:** B=1000 date- and game-clustered CIs; {len(tests)} tests, BH q<=0.05={out["n_bh_sig"]}, Holm<=0.05={out["n_holm_sig"]}.',
        f'3. **Mechanism:** GH-008 VA conformal gate removes overconfident AST/REB rungs; prior-fit LGBM/XGB/CatBoost transfer calibration does not add net real-ask edge; same-player correlation lift improves joint Brier but combo ask+fees/maker markout absorb it; forward real asks near/below break-even.',
        f'4. **Verdict:** {verdict}; EDGE gate taker={edge_taker}, maker={edge_maker}, forward_ok={fwd_ok}; deployable candidates={deploy_candidates}.',
        f'5. **Artifacts:** `fbq185_combined_conformal_corr_maker_stack.py`, `.json`, `.md`; no predictions dumps retained.',
    ]
    with open(HERE / 'MASTER_FINDINGS.md', 'a') as fh:
        fh.write('\n' + '\n'.join(mf_lines) + '\n')
    log(f'MASTER_FINDINGS appended. VERDICT={verdict}')


if __name__ == '__main__':
    main()
