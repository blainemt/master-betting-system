#!/usr/bin/env python3
"""Logistic state win-probability and spread-cover models for GB200-021-R3.
All features are causal at state time; pregame context is pre-tip market data.
"""
import numpy as np
import pandas as pd


def leader_preg(df, horizon):
    if horizon == 'h1':
        ph = df['preg_1h_home_prob']
        pgm = df['preg_1h_home_margin']
        ph = ph.where(ph.notna(), df['preg_home_prob'])
        pgm = pgm.where(pgm.notna(), df['preg_home_margin'])
    else:
        ph = df['preg_home_prob']
        pgm = df['preg_home_margin']
    is_home = df['home_leader'].fillna(-1).astype(float) == 1.0
    lp = np.where(is_home, ph.astype(float), 1.0 - ph.astype(float))
    lm = np.where(is_home, pgm.astype(float), -pgm.astype(float))
    return pd.Series(lp, index=df.index), pd.Series(lm, index=df.index)


def feature_frame(df, mode):
    fg = mode in ('fg_win', 'fg_cover')
    hz = 'fg' if fg else 'h1'
    t = (df['sec_remaining'] if fg else df['rem_period']).astype(float)
    m = df['abs_margin'].astype(float)
    lp, lm = leader_preg(df, hz)
    mvp = m - lm
    pace = df['pace_delta'].astype(float) if fg else pd.Series(np.nan, index=df.index)
    p = df['period'].astype(int)
    out = pd.DataFrame(index=df.index)
    out['m'] = m
    out['m2'] = np.minimum(m, 40) ** 2 / 10.0
    out['t'] = t / 2400.0 if fg else t / 1200.0
    out['logt'] = np.log1p(t / 30.0)
    out['m_per_min'] = m / np.maximum(1.0, t / 60.0)
    out['m_x_logt'] = m * np.log1p(t / 30.0) / 10.0
    out['lead_age'] = np.minimum(df['lead_age_s'].fillna(0), 900) / 60.0
    out['shrank'] = df['lead_shrank'].fillna(0)
    out['wire'] = df['wire_to_wire'].fillna(0)
    out['trail120'] = df['trail_scored_120'].fillna(0)
    out['trail300'] = df['trail_scored_300'].fillna(0)
    out['peakratio'] = df['lead_peak_ratio'].fillna(0.5)
    out['traildry'] = np.minimum(df['trail_drought_s'].fillna(0), 900) / 60.0
    out['leadshare'] = df['lead_time_share'].fillna(0.5)
    out['maxdef'] = np.minimum(df['maxdef_leader'].fillna(0), 30)
    out['lead_changes'] = np.minimum(df['lead_changes'].fillna(0), 12)
    out['home'] = df['home_leader'].fillna(0)
    out['pregp'] = lp.fillna(0.5)
    out['pregm'] = lm.fillna(0) / 10.0
    out['mvp'] = mvp.fillna(0) / 10.0
    out['pdelta'] = pace.fillna(0) / 10.0 if fg else 0.0
    out['miss_preg'] = lp.isna().astype(float)
    out['miss_pace'] = (pace.isna().astype(float) if fg
                        else df['preg_total'].isna().astype(float))
    out['trailpts300'] = (df['trail_pts_300'].fillna(0) if fg
                          else pd.Series(0.0, index=df.index)) / 10.0
    out['total'] = df['total_points'].fillna(0) / 100.0
    out['is_p1'] = (p == 1).astype(float)
    out['is_p2'] = (p == 2).astype(float) if fg else 0.0
    out['is_ot'] = (p >= 3).astype(float) if fg else 0.0
    if 'cover' in mode:
        c = (m - df['floor_strike'].astype(float)).clip(-30, 40)
        out['cushion'] = c.fillna(0)
        out['cushion_per_min'] = (c / np.maximum(1.0, t / 60.0)).fillna(0)
        out['cushion_time'] = (c / (1.0 + t / 120.0)).fillna(0)
        out['floor'] = df['floor_strike'].astype(float).clip(-30, 40).fillna(0)
        out['cushion_wire'] = (c * df['wire_to_wire'].fillna(0)).fillna(0)
    return out


def fit_logit(df, mode, ycol, C=1.0):
    from sklearn.linear_model import LogisticRegression
    ff = feature_frame(df, mode)
    cols = list(ff.columns)
    X = ff[cols].to_numpy(float)
    y = df[ycol].to_numpy(float)
    mu = np.nanmean(X, axis=0)
    sd = np.nanstd(X, axis=0)
    mu[~np.isfinite(mu)] = 0.0
    sd[~np.isfinite(sd) | (sd < 1e-9)] = 1.0
    Xs = np.nan_to_num((X - mu) / sd, nan=0.0, posinf=0.0, neginf=0.0)
    clf = LogisticRegression(C=C, max_iter=500, solver='lbfgs')
    clf.fit(Xs, y)
    return dict(mode=mode, cols=cols, mean=mu.tolist(), std=sd.tolist(),
                coef=clf.coef_[0].tolist(), intercept=float(clf.intercept_[0]),
                n=int(len(y)), base_rate=float(y.mean()))


def predict_logit(df, model):
    ff = feature_frame(df, model['mode'])
    cols = model['cols']
    for c in cols:
        if c not in ff.columns:
            ff[c] = 0.0
    X = ff[cols].to_numpy(float)
    mu = np.asarray(model['mean'], dtype=float)
    sd = np.asarray(model['std'], dtype=float)
    Xs = np.nan_to_num((X - mu) / sd, nan=0.0, posinf=0.0, neginf=0.0)
    z = Xs @ np.asarray(model['coef'], dtype=float) + float(model['intercept'])
    z = np.clip(z, -30, 30)
    return 1.0 / (1.0 + np.exp(-z))


def oof_state_probs(states, fold_of_fn, mode, ycol):
    """Out-of-fold state probs by chronological fold; returns Series aligned to states."""
    out = pd.Series(np.nan, index=states.index, dtype=float)
    folds = states['et_date'].map(fold_of_fn)
    for fn in ['F1', 'F2', 'F3', 'F4']:
        te_idx = states.index[folds == fn]
        tr = states[folds != fn]
        if len(te_idx) == 0 or len(tr) == 0:
            continue
        mdl = fit_logit(tr, mode, ycol)
        out.loc[te_idx] = predict_logit(states.loc[te_idx], mdl)
    return out


def oof_quote_probs(qsub, fold_of_fn, mode, ycol):
    out = pd.Series(np.nan, index=qsub.index, dtype=float)
    folds = qsub['et_date'].map(fold_of_fn)
    for fn in ['F1', 'F2', 'F3', 'F4']:
        te_idx = qsub.index[folds == fn]
        tr = qsub[folds != fn]
        if len(te_idx) == 0 or len(tr) == 0:
            continue
        mdl = fit_logit(tr, mode, ycol)
        out.loc[te_idx] = predict_logit(qsub.loc[te_idx], mdl)
    return out
