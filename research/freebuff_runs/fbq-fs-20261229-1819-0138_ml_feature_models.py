#!/usr/bin/env python3
"""FBQ-FS-20261229-1819-0138 v4 refill bench stage (run on Agent37 Tier 2).
Tests NEW stage-7 features (usage share, calendar workload, peer rank, efficiency regression)
on market-anchored logistic models,
walk-forward, all sports, with near-miss lines and inverse (no/under) side.
Reads AGENT37_INPUT_DIR, writes AGENT37_OUTPUT_DIR.
"""
from __future__ import annotations

import json
import math
import os
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 2026122910
STUDY = "FBQ-FS-20261229-1819-0138"
B_BOOT = 250
CUTOFF = "2026-12-26"
IN = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "."))
OUT.mkdir(parents=True, exist_ok=True)


def find_file(name):
    for base in [IN, Path("."), Path("/workspace/master-betting/research/freebuff_runs/fbq_fs_20261229_1819_0138_v3_work/input")]:
        if not base.exists():
            continue
        for p in base.rglob(name):
            return p
    raise FileNotFoundError(name)


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    z = np.asarray(z, dtype=float)
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35.0, 35.0)))


def fee_taker(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(np.round(7.0 * p * (1.0 - p), 8) - 1e-9) / 100.0


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return round(v, 8) if math.isfinite(v) else None
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def bh(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranked = pv[order]
    qv = ranked * m / np.arange(1, m + 1)
    qv = np.minimum.accumulate(qv[::-1])[::-1]
    qv = np.clip(qv, 0, 1)
    res = np.empty(m)
    res[order] = qv
    out[ok] = res
    return out


def holm(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranked = pv[order]
    adj = np.maximum.accumulate(np.minimum(ranked * (m - np.arange(m)), 1.0))
    res = np.empty(m)
    res[order] = adj
    out[ok] = res
    return out


def cluster_stats(gids, vals, B=None, seed=0):
    if B is None:
        B = B_BOOT
    if len(vals) == 0:
        return (None, None, None, 0)
    df = pd.DataFrame({"g": pd.Series(gids).astype(str).values, "v": np.asarray(vals, float)})
    agg = df.groupby("g")["v"].agg(["sum", "count"])
    G = len(agg)
    if G < 2:
        return (None, None, None, G)
    s = agg["sum"].to_numpy(float)
    n = agg["count"].to_numpy(float)
    tot = max(n.sum(), 1.0)
    mean = s.sum() / tot
    se = math.sqrt(float(np.sum((s - mean * n) ** 2)) / (tot * tot)) * math.sqrt(G / max(G - 1, 1))
    pv = float(math.erfc(abs(mean / se) / math.sqrt(2.0))) if se > 0 and math.isfinite(se) else None
    rng = np.random.default_rng(SEED + 17 + seed)
    idx = rng.integers(0, G, size=(B, G))
    draws = s[idx].sum(axis=1) / np.maximum(n[idx].sum(axis=1), 1.0)
    lo, hi = float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))
    return (lo, hi, pv, G)


def boot_p_le0(gids, vals, B=None, seed=0):
    if B is None:
        B = B_BOOT
    if len(vals) == 0:
        return None
    df = pd.DataFrame({"g": pd.Series(gids).astype(str).values, "v": np.asarray(vals, float)})
    agg = df.groupby("g")["v"].agg(["sum", "count"])
    G = len(agg)
    if G < 2:
        return None
    s = agg["sum"].to_numpy(float)
    n = agg["count"].to_numpy(float)
    rng = np.random.default_rng(SEED + 29 + seed)
    idx = rng.integers(0, G, size=(B, G))
    draws = s[idx].sum(axis=1) / np.maximum(n[idx].sum(axis=1), 1.0)
    return float((1 + np.sum(draws <= 0)) / (B + 1))


def norm_key(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def hockey_key(s):
    p = norm_key(s).split()
    return "" if not p else p[-1] + "|" + (p[0][0] if p[0] else "")


def fit_logistic(X, y, l2=1.0, max_iter=40):
    """IRLS logistic with L2 on non-intercept. X already standardized/imputed."""
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    n, k = X.shape
    Xd = np.column_stack([np.ones(n), X])
    w = np.zeros(k + 1)
    p0 = float(np.clip(y.mean(), 1e-4, 1 - 1e-4))
    w[0] = math.log(p0 / (1 - p0))
    I = np.eye(k + 1)
    I[0, 0] = 0.0
    for it in range(max_iter):
        eta = np.clip(Xd @ w, -30, 30)
        p = 1.0 / (1.0 + np.exp(-eta))
        W = np.maximum(p * (1 - p), 1e-6)
        grad = Xd.T @ (y - p) - l2 * (I @ w)
        H = (Xd.T * W) @ Xd + l2 * I + 1e-8 * np.eye(k + 1)
        try:
            step = np.linalg.solve(H, grad)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, grad, rcond=None)[0]
        w_new = w + step
        if np.max(np.abs(w_new - w)) < 1e-6:
            w = w_new
            break
        w = w_new
    return w


def apply_logistic(w, X):
    X = np.asarray(X, dtype=float)
    Xd = np.column_stack([np.ones(len(X)), X])
    return sigmoid(Xd @ w)


def prep_fit_apply(train, test, base_cols, feat_cols, y_col="y_yes", l2=2.0):
    tr = train.copy()
    te = test.copy()
    cols = list(dict.fromkeys(base_cols + feat_cols))
    Xtr = tr[cols].astype(float).to_numpy()
    Xte = te[cols].astype(float).to_numpy()
    med = np.nanmedian(Xtr, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xtr = np.where(np.isfinite(Xtr), Xtr, med[None, :])
    Xte = np.where(np.isfinite(Xte), Xte, med[None, :])
    mu = Xtr.mean(axis=0)
    sd = Xtr.std(axis=0)
    sd = np.where(sd > 1e-8, sd, 1.0)
    Xtr = (Xtr - mu) / sd
    Xte = (Xte - mu) / sd
    w = fit_logistic(Xtr, tr[y_col].astype(float).to_numpy(), l2=l2)
    return apply_logistic(w, Xtr), apply_logistic(w, Xte)


# ---------------------------------------------------------------------------
# feature builders
# ---------------------------------------------------------------------------
def _prior_seq_feats(vals):
    """Vectorized causal prior-only sequence features (same semantics as loop version)."""
    v = pd.Series(np.asarray(vals, dtype=float))
    prev = v.shift(1)
    slow = prev.ewm(alpha=0.12, adjust=False, min_periods=1).mean()
    fast = prev.ewm(alpha=0.45, adjust=False, min_periods=1).mean()
    vol = prev.rolling(8, min_periods=3).std(ddof=1)
    m3 = prev.rolling(3, min_periods=1).mean()
    m10 = prev.rolling(10, min_periods=1).mean()
    innov = ((prev - slow.shift(1)) / vol.shift(1)).clip(-5, 5)
    return dict(slow=slow.to_numpy(), fast=fast.to_numpy(), vol=vol.to_numpy(),
                innov=innov.to_numpy(), m3=m3.to_numpy(), m10=m10.to_numpy())



def _kalman_seq_feats(vals, q_level=0.05, q_trend=0.002, r_var=0.5):
    """Causal local-linear-trend Kalman filter; row i uses only values < i."""
    v = np.asarray(vals, dtype=float)
    n = len(v)
    level = np.full(n, np.nan); trend = np.full(n, np.nan)
    sd = np.full(n, np.nan); innov = np.full(n, np.nan)
    if n == 0:
        return dict(level=level, trend=trend, sd=sd, innov=innov)
    mu = None; P = None; last_z = 0.0
    F = np.array([[1.0, 1.0], [0.0, 1.0]])
    Q = np.diag([q_level, q_trend])
    for i in range(n):
        if i == 0:
            if np.isfinite(v[0]):
                mu = np.array([v[0], 0.0]); P = np.diag([r_var, 4.0])
            else:
                mu = np.array([0.0, 0.0]); P = np.diag([10.0, 4.0])
            continue
        mu_p = F @ mu
        P_p = F @ P @ F.T + Q
        level[i] = mu_p[0]; trend[i] = mu_p[1]
        sd[i] = float(np.sqrt(max(P_p[0, 0], 1e-9)))
        innov[i] = last_z
        if np.isfinite(v[i]):
            S = float(P_p[0, 0] + r_var)
            S = max(S, 1e-9)
            last_z = float(np.clip((v[i] - mu_p[0]) / np.sqrt(S), -5.0, 5.0))
            K = P_p[:, 0] / S
            mu = mu_p + K * (v[i] - mu_p[0])
            P = P_p - np.outer(K, P_p[0, :])
            P = 0.5 * (P + P.T)
        else:
            mu = mu_p; P = P_p
    return dict(level=level, trend=trend, sd=sd, innov=innov)


def _min_accel_feats(vals):
    """Causal minutes acceleration/regime features; strictly prior values."""
    v = pd.Series(np.asarray(vals, dtype=float))
    prev = v.shift(1)
    m3 = prev.rolling(3, min_periods=1).mean()
    m10 = prev.rolling(10, min_periods=1).mean()
    vol8 = prev.rolling(8, min_periods=3).std(ddof=1)
    drift = m3 - m10
    accel = drift - drift.shift(1)
    base_vol = prev.expanding(min_periods=2).std(ddof=1)
    scale = vol8.fillna(base_vol).fillna(1.0) + 0.5
    shock = (prev - m3) / scale
    vol3 = prev.rolling(3, min_periods=2).std(ddof=1)
    volratio = vol3 / scale
    return dict(
        accel=np.clip((accel / scale).to_numpy(), -5, 5),
        ratio=np.clip(((m3 + 0.5) / (m10 + 0.5) - 1.0).to_numpy(), -2, 2),
        shock=np.clip(shock.to_numpy(), -5, 5),
        volratio=np.clip(volratio.fillna(0.0).to_numpy(), 0, 5),
    )

def box_features(box, id_col, date_col, order_col, stat_cols, has_played=True, has_starter=True, min_col="min"):
    """Causal prior-only features from a per-game box-score table."""
    box = box.copy()
    box[date_col] = box[date_col].astype(str)
    box = box.sort_values([id_col, date_col, order_col]).reset_index(drop=True)
    feat_rows = []
    for pid, g in box.groupby(id_col, sort=False):
        g = g.sort_values([date_col, order_col])
        n = len(g)
        res = pd.DataFrame(index=g.index)
        res["_id"] = pid
        res["_date"] = g[date_col].values
        res["md_gp_prior"] = np.arange(n, dtype=float)
        played = g["played"].astype(float).to_numpy() if has_played and "played" in g.columns else np.ones(n)
        starter = g["starter"].astype(float).to_numpy() if has_starter and "starter" in g.columns else np.zeros(n)
        for nm, vals in [("played", played), ("starter", starter)]:
            f = _prior_seq_feats(vals)
            res[f"ss_{nm}_rate"] = f["slow"]
        mf = _prior_seq_feats(g[min_col].astype(float).to_numpy())
        res["ss_min_level"] = mf["slow"]
        res["ss_min_trend"] = mf["fast"] - mf["slow"]
        res["ss_min_vol"] = mf["vol"]
        res["md_min_3v10"] = mf["m3"] - mf["m10"]
        sf = _prior_seq_feats(starter)
        res["md_starter_3v10"] = sf["m3"] - sf["m10"]
        res["md_late_x_drift"] = res["md_min_3v10"] * (res["md_gp_prior"] >= 40).astype(float)
        ma = _min_accel_feats(g[min_col].astype(float).to_numpy())
        res["kf_min_accel"] = ma["accel"]
        res["kf_min_ratio"] = ma["ratio"]
        res["kf_min_shock"] = ma["shock"]
        res["kf_min_volratio"] = ma["volratio"]
        for sc in stat_cols:
            f = _prior_seq_feats(g[sc].astype(float).to_numpy())
            res[f"ss_{sc}_level"] = f["slow"]
            res[f"ss_{sc}_track"] = f["fast"] - f["slow"]
            res[f"ss_{sc}_vol"] = f["vol"]
            res[f"ss_{sc}_innov"] = f["innov"]
            kf = _kalman_seq_feats(g[sc].astype(float).to_numpy())
            res[f"kf_{sc}_level"] = kf["level"]
            res[f"kf_{sc}_trend"] = kf["trend"]
            res[f"kf_{sc}_sd"] = kf["sd"]
            res[f"kf_{sc}_innov"] = kf["innov"]
        feat_rows.append(res)
    out = pd.concat(feat_rows, ignore_index=True)
    return out


def stat_state_contracts(df, id_col, market_col, actual_col, line_col, date_col, order_col):
    """Causal prior actua1-sequence state for contract panels without box history (NHL hist)."""
    # public helper kept for clarity; used inline below
    raise NotImplementedError


def add_f3_line_roles(df):
    """Define main and adjacent near-miss rungs from pregame mid (yes side closest to 0.5)."""
    df = df.copy()
    df["_group"] = ""
    for s in df["series"].unique():
        m = df["series"] == s
        tk = df.loc[m, "ticker"].astype(str)
        if s == "KXNCAAMBSPREAD":
            gk = tk.str.replace(r"\d+$", "", regex=True)
        elif s in ("KXNBA3PT", "KXNBAAST", "KXNBAPTS", "KXNBAREB", "KXNHLPTS", "KXNCAAMBTOTAL"):
            gk = tk.str.replace(r"-\d+$", "", regex=True)
        else:
            gk = tk
        df.loc[m, "_group"] = gk.values
    df["_line_ok"] = df["line"].notna()
    # choose main row per group with line: min |mid_yes-0.5|, tie lower line
    x = df[df["_line_ok"]].copy()
    x["_dist"] = (x["mid_yes"].astype(float) - 0.5).abs()
    x = x.sort_values(["_group", "_dist", "line", "ticker"])
    main_idx = x.groupby("_group", sort=False).head(1)["ticker"]
    df["_main_ticker"] = df["ticker"].where(df["ticker"].isin(set(main_idx)), None)
    # map group -> main line and rank lines within group
    grp = df[df["_line_ok"]].groupby("_group")["line"]
    df["_line_rank"] = np.nan
    df.loc[df["_line_ok"], "_line_rank"] = grp.rank(method="dense").values
    ml = df[df["ticker"].isin(set(main_idx))][["_group", "line"]].drop_duplicates("_group").set_index("_group")["line"]
    df["_main_line"] = df["_group"].map(ml)
    is_main = df["_line_ok"] & df["ticker"].isin(set(main_idx))
    is_near = df["_line_ok"] & (~is_main) & (df["line"].sub(df["_main_line"]).abs() > 0)
    # adjacent rung: rank difference 1 from main rank
    df["_main_rank"] = np.nan
    if len(ml):
        # rank of main line within each group
        mr = df[is_main][["_group", "_line_rank"]].drop_duplicates("_group").set_index("_group")["_line_rank"]
        df["_main_rank"] = df["_group"].map(mr)
    is_near = is_near & ((df["_line_rank"] - df["_main_rank"]).abs() == 1)
    df["line_role"] = np.where(df["_line_ok"], np.where(is_main, "main", np.where(is_near, "near_miss", "far_alt")), "main")
    return df, main_idx


def add_eb_bias(df, entity_cols, series_col, date_col="date", y_col="y_yes", p_col="mid_yes",
                main_mask_col="is_main", k=10.0):
    df = df.copy()
    df["_resid"] = df[y_col].astype(float) - df[p_col].astype(float)
    mm = df[main_mask_col].fillna(False).astype(bool) if main_mask_col in df.columns else pd.Series(True, index=df.index)
    g = df[mm].copy()
    # entity-level prior date residual
    agg = g.groupby(entity_cols + [date_col])["_resid"].agg(["mean", "count"]).reset_index()
    agg = agg.sort_values(entity_cols + [date_col])
    grp = agg.groupby(entity_cols, sort=False)
    agg["prior_sum"] = grp["mean"].cumsum() - agg["mean"]
    agg["prior_n"] = grp["count"].cumsum() - agg["count"]
    # cumsum minus current only works if one row per entity-date (guaranteed by groupby)
    agg["prior_mean"] = np.where(agg["prior_n"] > 0, agg["prior_sum"] / agg["prior_n"], 0.0)
    agg["eb_entity_resid"] = agg["prior_mean"] * (agg["prior_n"] / (agg["prior_n"] + k))
    agg["eb_entity_n"] = np.log1p(agg["prior_n"].clip(lower=0))
    df = df.merge(agg[entity_cols + [date_col, "eb_entity_resid", "eb_entity_n"]],
                  on=entity_cols + [date_col], how="left")
    # series-level prior date residual
    agg2 = g.groupby([series_col, date_col])["_resid"].agg(["mean", "count"]).reset_index()
    agg2 = agg2.sort_values([series_col, date_col])
    grp2 = agg2.groupby(series_col, sort=False)
    agg2["prior_sum"] = grp2["mean"].cumsum() - agg2["mean"]
    agg2["prior_n"] = grp2["count"].cumsum() - agg2["count"]
    agg2["prior_mean"] = np.where(agg2["prior_n"] > 0, agg2["prior_sum"] / agg2["prior_n"], 0.0)
    agg2["eb_series_resid"] = agg2["prior_mean"] * (agg2["prior_n"] / (agg2["prior_n"] + k))
    agg2["eb_series_n"] = np.log1p(agg2["prior_n"].clip(lower=0))
    df = df.merge(agg2[[series_col, date_col, "eb_series_resid", "eb_series_n"]],
                  on=[series_col, date_col], how="left")
    df["eb_entity_resid"] = df["eb_entity_resid"].fillna(0.0)
    df["eb_entity_n"] = df["eb_entity_n"].fillna(0.0)
    df["eb_series_resid"] = df["eb_series_resid"].fillna(0.0)
    df["eb_series_n"] = df["eb_series_n"].fillna(0.0)
    return df


def add_eb_hierarchy(df, player_col, k_player=20.0, recent_n=5):
    """Causal hierarchical EB: player-level prior residual across markets/rungs (parent of entity bias)."""
    df = df.copy()
    if "_resid" not in df.columns:
        df["_resid"] = pd.to_numeric(df["y_yes"], errors="coerce") - pd.to_numeric(df["mid_yes"], errors="coerce")
    mm = df["is_main"].fillna(False).astype(bool) if "is_main" in df.columns else pd.Series(True, index=df.index)
    g = df[mm].dropna(subset=["_resid"]).copy()
    if player_col not in g.columns or len(g) == 0 or g[player_col].astype(str).isin(["", "nan", "None"]).all():
        for c in ["ebh_player_resid", "ebh_player_n", "ebh_player_recent", "ebh_gap", "ebh_series_gap"]:
            df[c] = 0.0
        return df
    g[player_col] = g[player_col].astype(str)
    g = g[~g[player_col].isin(["", "nan", "None"])]
    agg = g.groupby([player_col, "date"])["_resid"].agg(["mean", "count"]).reset_index().sort_values([player_col, "date"])
    agg["_sum"] = agg["mean"] * agg["count"]
    grp = agg.groupby(player_col, sort=False)
    cum_n = grp["count"].cumsum() - agg["count"]
    cum_sum = grp["_sum"].cumsum() - agg["_sum"]
    agg["prior_n"] = cum_n
    agg["prior_mean"] = np.where(cum_n > 0, cum_sum / cum_n, 0.0)
    agg["ebh_player_resid"] = agg["prior_mean"] * (agg["prior_n"] / (agg["prior_n"] + k_player))
    agg["ebh_player_n"] = np.log1p(agg["prior_n"].clip(lower=0))
    prev_vals = agg.groupby(player_col, sort=False)["mean"].shift(1)
    rec_mean = prev_vals.groupby(agg[player_col]).transform(lambda s: s.rolling(recent_n, min_periods=1).mean())
    rec_cnt = prev_vals.groupby(agg[player_col]).transform(lambda s: s.expanding(min_periods=1).count())
    rec_cnt = np.minimum(rec_cnt, recent_n)
    agg["ebh_player_recent"] = rec_mean.fillna(0.0) * (rec_cnt / (rec_cnt + 5.0))
    mcols = [player_col, "date", "ebh_player_resid", "ebh_player_n", "ebh_player_recent"]
    df = df.merge(agg[mcols], on=[player_col, "date"], how="left")
    df["ebh_player_resid"] = df["ebh_player_resid"].fillna(0.0)
    df["ebh_player_n"] = df["ebh_player_n"].fillna(0.0)
    df["ebh_player_recent"] = df["ebh_player_recent"].fillna(0.0)
    er = pd.to_numeric(df.get("eb_entity_resid", 0.0), errors="coerce").fillna(0.0)
    sr = pd.to_numeric(df.get("eb_series_resid", 0.0), errors="coerce").fillna(0.0)
    df["ebh_gap"] = er - df["ebh_player_resid"]
    df["ebh_series_gap"] = sr - df["ebh_player_resid"]
    return df


def add_line_features(df):
    df = df.copy()
    line = pd.to_numeric(df["line"], errors="coerce")
    lvl = pd.to_numeric(df["ss_stat_level"], errors="coerce")
    vol = pd.to_numeric(df["ss_stat_vol"], errors="coerce")
    trend = pd.to_numeric(df["ss_stat_track"], errors="coerce")
    denom = vol + 0.5 * np.sqrt(np.maximum(lvl.fillna(0), 0.0) + 1.0) + 0.5
    df["ss_stat_rel_line"] = np.where(line.notna(), np.clip((lvl - line) / denom, -5, 5), np.nan)
    df["ss_stat_trend_z"] = np.where(line.notna(), np.clip(trend / denom, -5, 5), np.nan)
    return df


# ---------------------------------------------------------------------------
# evaluation
# ---------------------------------------------------------------------------
def paired_delta(p_cand, p_base, y, gid, date, metric, seed=0):
    p_cand = np.clip(np.asarray(p_cand, float), 1e-5, 1 - 1e-5)
    p_base = np.clip(np.asarray(p_base, float), 1e-5, 1 - 1e-5)
    y = np.asarray(y, float)
    if metric == "brier":
        d = (p_cand - y) ** 2 - (p_base - y) ** 2
    else:
        ll_c = -(y * np.log(p_cand) + (1 - y) * np.log(1 - p_cand))
        ll_b = -(y * np.log(p_base) + (1 - y) * np.log(1 - p_base))
        d = ll_c - ll_b
    lo_g, hi_g, pg, Gg = cluster_stats(gid, d, seed=seed + 1)
    lo_d, hi_d, pdv, Gd = cluster_stats(date, d, seed=seed + 2)
    pv = max([x for x in [pg, pdv] if x is not None], default=None)
    return {
        "estimate": float(np.mean(d)), "ci_game_lo": lo_g, "ci_game_hi": hi_g,
        "ci_date_lo": lo_d, "ci_date_hi": hi_d, "p_value": pv,
        "p_game": pg, "p_date": pdv, "n": int(len(d)), "n_games": int(Gg), "n_dates": int(Gd),
    }


def roi_cell(y, ask, p_side, gid, date, label, B=None, seed=0):
    B = B if B is not None else B_BOOT
    y = np.asarray(y, float)
    ask = np.clip(np.asarray(ask, float), 1e-4, 1 - 1e-4)
    p_side = np.asarray(p_side, float)
    fee = fee_taker(ask)
    sel = p_side > ask + fee
    n_sel = int(sel.sum())
    if n_sel < 5:
        return None
    ys, asks, fs, gs, ds = y[sel], ask[sel], fee[sel], np.asarray(gid)[sel], np.asarray(date)[sel]
    cost = asks + fs
    profit = ys - asks - fs
    roi_pct = profit / cost * 100.0
    lo_g, hi_g, pg, Gg = cluster_stats(gs, roi_pct, B=B, seed=seed + 1)
    lo_d, hi_d, pdv, Gd = cluster_stats(ds, roi_pct, B=B, seed=seed + 2)
    p_le0_g = boot_p_le0(gs, roi_pct, B=B, seed=seed + 3)
    p_le0_d = boot_p_le0(ds, roi_pct, B=B, seed=seed + 4)
    p_le0 = max([x for x in [p_le0_g, p_le0_d] if x is not None], default=None)
    # price-matched placebo within ask 5-cent bands among all eligible rows
    band = np.floor(ask * 20).astype(int)
    sel_band = band[sel]
    pool_roi = profit_all = None
    fee_all = fee_taker(ask)
    pool_roi = (y - ask - fee_all) / (ask + fee_all) * 100.0
    rng = np.random.default_rng(SEED + 37 + seed)
    vals_all = []
    for _ in range(B):
        vals = []
        for b in np.unique(sel_band):
            kk = int(np.sum(sel_band == b))
            cand = pool_roi[band == b]
            if len(cand) == 0:
                cand = pool_roi
            vals.append(rng.choice(cand, size=kk, replace=True))
        if vals:
            vals_all.append(float(np.mean(np.concatenate(vals))))
    vals_all = np.asarray(vals_all)
    obs_mean = float(np.mean(roi_pct))
    placebo_p = float((1 + np.sum(vals_all >= obs_mean)) / (len(vals_all) + 1)) if len(vals_all) else None
    return {
        "label": label, "n_bets": n_sel, "dates": int(pd.Series(ds).nunique()),
        "games": int(pd.Series(gs).nunique()), "mean_ask": float(np.mean(asks)),
        "hit_rate": float(np.mean(ys)), "mean_p": float(np.mean(p_side[sel])),
        "mean_fee": float(np.mean(fs)), "net_cents_per_contract": float(np.mean(profit) * 100.0),
        "roi_pct": obs_mean, "roi_pre_fee_pct": float(np.mean((ys - asks) / asks * 100.0)),
        "roi_ci_game_lo": lo_g, "roi_ci_game_hi": hi_g, "roi_ci_date_lo": lo_d, "roi_ci_date_hi": hi_d,
        "p_roi_game": pg, "p_roi_date": pdv, "p_roi_le0_game": p_le0_g, "p_roi_le0_date": p_le0_d,
        "p_value": p_le0, "placebo_mean_roi_pct": float(np.mean(vals_all)) if len(vals_all) else None,
        "placebo_p": placebo_p,
    }


def ece_bins(p, y, n_bins=10):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    bins = []
    ece = 0.0
    edges = np.linspace(0, 1, n_bins + 1)
    for i in range(n_bins):
        lo, hi = edges[i], edges[i + 1]
        m = (p >= lo) & (p < hi) if i < n_bins - 1 else (p >= lo) & (p <= hi)
        if m.sum() == 0:
            continue
        mp = float(p[m].mean()); hr = float(y[m].mean())
        ece += float(m.sum()) / len(p) * abs(mp - hr)
        bins.append({"bin": f"[{lo:.1f},{hi:.1f})", "n": int(m.sum()), "mean_pred": mp, "hit_rate": hr})
    return float(ece), bins


# ---------------------------------------------------------------------------
# dataset builders
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# variant feature builders (inherited from 0138 v1; v2 adds stage-5 products in add_interaction_features)
# ---------------------------------------------------------------------------
def extra_box_features(box, id_col, date_col, order_col, stat_cols, phys_cols=None,
                       min_col="min", has_played=True, has_starter=True):
    """Causal cross-stat prior features + physicality + availability from box scores."""
    box = box.copy()
    box[date_col] = box[date_col].astype(str)
    box = box.sort_values([id_col, date_col, order_col]).reset_index(drop=True)
    feat_rows = []
    for pid, g in box.groupby(id_col, sort=False):
        g = g.sort_values([date_col, order_col])
        n = len(g)
        res = pd.DataFrame(index=g.index)
        res[id_col] = pid
        res[date_col] = g[date_col].values
        if "gid" in g.columns:
            res["gid"] = g["gid"].values
        mins = pd.to_numeric(g[min_col], errors="coerce").astype(float).to_numpy()
        for sc in stat_cols:
            if sc not in g.columns:
                continue
            vals = pd.to_numeric(g[sc], errors="coerce").astype(float).to_numpy()
            f = _prior_seq_feats(vals)
            res[f"xs_{sc}_level"] = f["slow"]
            res[f"xs_{sc}_track"] = f["fast"] - f["slow"]
            res[f"xs_{sc}_vol"] = f["vol"]
            with np.errstate(divide="ignore", invalid="ignore"):
                pm = np.where(np.isfinite(mins) & (mins > 0), vals / mins, np.nan)
            pf = _prior_seq_feats(pm)
            res[f"xs_{sc}_rate"] = pf["slow"]
        if phys_cols:
            psum = np.zeros(n, dtype=float)
            anyp = np.zeros(n, dtype=bool)
            for pc in phys_cols:
                if pc not in g.columns:
                    continue
                pv = pd.to_numeric(g[pc], errors="coerce").astype(float).to_numpy()
                pf = _prior_seq_feats(pv)
                res[f"xs_phys_{pc}"] = pf["slow"]
                psum = psum + np.where(np.isfinite(pv), pv, 0.0)
                anyp = anyp | np.isfinite(pv)
            if anyp.any():
                with np.errstate(divide="ignore", invalid="ignore"):
                    pidx = np.where(np.isfinite(mins) & (mins > 0), psum / mins, np.nan)
                pf = _prior_seq_feats(pidx)
                res["xs_phys_index"] = pf["slow"]
        played = pd.to_numeric(g["played"], errors="coerce").astype(float).to_numpy() if (has_played and "played" in g.columns) else np.ones(n)
        dnp = 1.0 - played
        fd = _prior_seq_feats(dnp)
        res["av_dnp_rate"] = fd["slow"]
        ps = pd.Series(played)
        res["av_last3_played"] = ps.shift(1).rolling(3, min_periods=1).mean().values
        res["av_last10_played"] = ps.shift(1).rolling(10, min_periods=1).mean().values
        feat_rows.append(res)
    if not feat_rows:
        return pd.DataFrame(columns=[id_col, date_col])
    return pd.concat(feat_rows, ignore_index=True)


def add_hist_nhl_cross(c):
    """Cross-market prior stat sequence from historical NHL modal contract actuals."""
    g = c[c["is_main"].astype(bool)].drop_duplicates(["gid", "pid", "market"]).copy()
    if len(g) == 0:
        return c
    p = g.pivot_table(index=["pid", "gid", "date"], columns="market", values="actual", aggfunc="mean").reset_index()
    mkts = [("player_points", "pts"), ("player_shots_on_goal", "sog")]
    for mkt, st in mkts:
        if mkt not in p.columns:
            p[mkt] = np.nan
    out = []
    for pid, grp in p.groupby("pid", sort=False):
        grp = grp.sort_values(["date", "gid"])
        d = grp[["pid", "gid"]].copy()
        for mkt, st in mkts:
            vals = pd.to_numeric(grp[mkt], errors="coerce").astype(float).to_numpy()
            f = _prior_seq_feats(vals)
            d[f"xs_{st}_level"] = f["slow"]
            d[f"xs_{st}_track"] = f["fast"] - f["slow"]
            d[f"xs_{st}_vol"] = f["vol"]
        out.append(d)
    x = pd.concat(out, ignore_index=True)
    return c.merge(x, on=["pid", "gid"], how="left")


def add_alt_curve_features(df, group_cols):
    """Alt-rung curve geometry from pregame mid only (no outcomes)."""
    df = df.copy()
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    df["mid_yes"] = pd.to_numeric(df["mid_yes"], errors="coerce")
    if "_line_rank" not in df.columns:
        df["_line_rank"] = df.groupby(group_cols)["line"].rank(method="dense")
    if "is_main" not in df.columns:
        df["is_main"] = df.get("line_role", pd.Series("", index=df.index)).astype(str).eq("main")
    df["is_main"] = df["is_main"].fillna(False).astype(bool)
    if "_main_rank" not in df.columns:
        mr = df[df["is_main"]].groupby(group_cols)["_line_rank"].first()
        df["_main_rank"] = df.set_index(group_cols).index.map(mr)
        df["_main_rank"] = pd.to_numeric(df["_main_rank"], errors="coerce")
    if "_main_line" not in df.columns:
        ml = df[df["is_main"]].groupby(group_cols)["line"].first()
        df["_main_line"] = df.set_index(group_cols).index.map(ml)
        df["_main_line"] = pd.to_numeric(df["_main_line"], errors="coerce")
    mm = df[df["is_main"]].groupby(group_cols)["mid_yes"].first()
    df["_main_mid"] = pd.to_numeric(df.set_index(group_cols).index.map(mm), errors="coerce")
    df["ac_rung_offset"] = df["_line_rank"] - df["_main_rank"]
    df["ac_abs_offset"] = df["ac_rung_offset"].abs()
    df["ac_line_dist"] = df["line"] - df["_main_line"]
    df["ac_abs_line_dist"] = df["ac_line_dist"].abs()
    df["ac_is_main"] = df["is_main"].astype(float)
    df["ac_group_n"] = df.groupby(group_cols)["line"].transform("nunique")
    df["ac_mid_vs_main"] = df["mid_yes"] - df["_main_mid"]
    df = df.sort_values(group_cols + ["line"], kind="mergesort").reset_index(drop=True)
    gb = df.groupby(group_cols, sort=False)
    prev_mid = gb["mid_yes"].shift(1)
    next_mid = gb["mid_yes"].shift(-1)
    prev_line = gb["line"].shift(1)
    next_line = gb["line"].shift(-1)
    mid = df["mid_yes"]
    line = df["line"]
    df["ac_step_prev"] = line - prev_line
    df["ac_step_next"] = next_line - line
    df["ac_prev_mid"] = prev_mid
    df["ac_next_mid"] = next_mid
    both = prev_mid.notna() & next_mid.notna() & (next_line > prev_line)
    slope = pd.Series(np.nan, index=df.index)
    slope[both] = ((next_mid - prev_mid) / (next_line - prev_line))[both]
    only_next = (~both) & next_mid.notna() & (next_line > line)
    slope[only_next] = ((next_mid - mid) / (next_line - line))[only_next]
    only_prev = (~both) & (~only_next) & prev_mid.notna() & (line > prev_line)
    slope[only_prev] = ((mid - prev_mid) / (line - prev_line))[only_prev]
    df["ac_slope"] = slope
    lg = logit(mid)
    lprev = np.log(np.clip(prev_mid, 1e-6, 1 - 1e-6) / (1 - np.clip(prev_mid, 1e-6, 1 - 1e-6)))
    lnext = np.log(np.clip(next_mid, 1e-6, 1 - 1e-6) / (1 - np.clip(next_mid, 1e-6, 1 - 1e-6)))
    lslope = pd.Series(np.nan, index=df.index)
    lslope[both] = ((lnext - lprev) / (next_line - prev_line))[both]
    lslope[only_next] = ((lnext - lg) / (next_line - line))[only_next]
    lslope[only_prev] = ((lg - lprev) / (line - prev_line))[only_prev]
    df["ac_logit_slope"] = lslope.replace([np.inf, -np.inf], np.nan).clip(-50, 50)
    df["ac_local_density"] = df["ac_slope"]
    curv = pd.Series(np.nan, index=df.index)
    curv[both] = (((next_mid - mid) / (next_line - line)) - ((mid - prev_mid) / (line - prev_line)))[both] / ((next_line - prev_line) / 2)[both]
    df["ac_curvature"] = curv.replace([np.inf, -np.inf], np.nan).clip(-50, 50)
    # v3: alt-rung asymmetry/skew and side-specific curvature (pregame mid only)
    up_slope = pd.Series(np.nan, index=df.index)
    mask_up = next_mid.notna() & (next_line > line)
    up_slope[mask_up] = ((next_mid - mid) / (next_line - line))[mask_up]
    dn_slope = pd.Series(np.nan, index=df.index)
    mask_dn = prev_mid.notna() & (line > prev_line)
    dn_slope[mask_dn] = ((mid - prev_mid) / (line - prev_line))[mask_dn]
    df["iv3_alt_skew"] = (up_slope - dn_slope).replace([np.inf, -np.inf], np.nan).clip(-50, 50)
    tot = up_slope.abs() + dn_slope.abs() + 1e-3
    df["iv3_alt_skew_rel"] = ((up_slope - dn_slope) / tot).replace([np.inf, -np.inf], np.nan).clip(-2, 2)
    prev2_mid = gb["mid_yes"].shift(2); next2_mid = gb["mid_yes"].shift(-2)
    prev2_line = gb["line"].shift(2); next2_line = gb["line"].shift(-2)
    up_curv = pd.Series(np.nan, index=df.index)
    m2u = next2_mid.notna() & next_mid.notna() & (next_line > line) & (next2_line > next_line)
    up_curv[m2u] = (((next2_mid - next_mid) / (next2_line - next_line)) - ((next_mid - mid) / (next_line - line)))[m2u] / np.maximum((next2_line - line) / 2.0, 1e-3)[m2u]
    dn_curv = pd.Series(np.nan, index=df.index)
    m2d = prev2_mid.notna() & prev_mid.notna() & (line > prev_line) & (prev_line > prev2_line)
    dn_curv[m2d] = (((mid - prev_mid) / (line - prev_line)) - ((prev_mid - prev2_mid) / (prev_line - prev2_line)))[m2d] / np.maximum((line - prev2_line) / 2.0, 1e-3)[m2d]
    df["iv3_alt_up_curv"] = up_curv.replace([np.inf, -np.inf], np.nan).clip(-50, 50)
    df["iv3_alt_dn_curv"] = dn_curv.replace([np.inf, -np.inf], np.nan).clip(-50, 50)
    return df


def add_model_ask_features(df):
    """Signed served-model vs market/ask shrinkage features (F3 only; NaN elsewhere)."""
    df = df.copy()
    if "model_p_yes" in df.columns and pd.to_numeric(df["model_p_yes"], errors="coerce").notna().any():
        mp = pd.to_numeric(df["model_p_yes"], errors="coerce")
        mid = pd.to_numeric(df["mid_yes"], errors="coerce")
        ask = pd.to_numeric(df["ask_yes"], errors="coerce")
        gap = mp - mid
        df["ma_gap"] = gap
        df["ma_abs_gap"] = gap.abs()
        df["ma_gap_sq"] = gap * gap
        df["ma_sign"] = np.sign(gap)
        df["ma_gap_x_mid"] = gap * (mid - 0.5)
        df["ma_model_minus_ask"] = mp - ask
        df["ma_model_minus_ask_abs"] = (mp - ask).abs()
        df["ma_spread"] = pd.to_numeric(df.get("spread_yes", np.nan), errors="coerce")
    else:
        for c in ["ma_gap", "ma_abs_gap", "ma_gap_sq", "ma_sign", "ma_gap_x_mid",
                  "ma_model_minus_ask", "ma_model_minus_ask_abs", "ma_spread"]:
            df[c] = np.nan
    return df


def add_f3_availability(df):
    df = df.copy()
    if "proj_minutes" in df.columns:
        df["av_proj_minutes"] = pd.to_numeric(df["proj_minutes"], errors="coerce")
    else:
        df["av_proj_minutes"] = np.nan
    if "injury_status" in df.columns:
        st = df["injury_status"].astype(str).str.strip().str.lower()
        df["av_injury_flag"] = np.where(st.isin(["day-to-day", "questionable", "doubtful", "out", "probable"]), 1.0,
                                        np.where(st.isin(["not listed", "", "nan", "none"]), 0.0, np.nan))
    else:
        df["av_injury_flag"] = np.nan
    return df


def usage_share_features(box, id_col, date_col, game_col, team_col, stat_cols, min_col="min"):
    """Causal prior-only player share of team stat/minutes (strictly prior games)."""
    box = box.copy()
    if team_col not in box.columns or id_col not in box.columns:
        return pd.DataFrame(columns=[id_col, date_col])
    box[date_col] = box[date_col].astype(str)
    box[game_col] = box[game_col].astype(str)
    for sc in stat_cols:
        if sc not in box.columns:
            box[sc] = np.nan
        box[sc] = pd.to_numeric(box[sc], errors="coerce")
    box[min_col] = pd.to_numeric(box[min_col], errors="coerce")
    agg_cols = [c for c in stat_cols + [min_col] if c in box.columns]
    tg = box.groupby([game_col, team_col], sort=False)[agg_cols].sum(min_count=1).reset_index()
    box = box.merge(tg, on=[game_col, team_col], how="left", suffixes=("", "_team"))
    box = box.sort_values([id_col, date_col, game_col]).reset_index(drop=True)
    out = []
    for pid, g in box.groupby(id_col, sort=False):
        g = g.sort_values([date_col, game_col])
        res = pd.DataFrame({id_col: pid, date_col: g[date_col].values})
        res[game_col] = g[game_col].values
        for sc in stat_cols:
            tcol = sc + "_team"
            if sc in g.columns and tcol in g.columns:
                den = pd.to_numeric(g[tcol], errors="coerce").astype(float).to_numpy()
                numv = pd.to_numeric(g[sc], errors="coerce").astype(float).to_numpy()
                with np.errstate(divide="ignore", invalid="ignore"):
                    share = np.where(den > 0, numv / den, np.nan)
            else:
                share = np.full(len(g), np.nan)
            f = _prior_seq_feats(share)
            res[f"us_{sc}_share_level"] = f["slow"]
            res[f"us_{sc}_share_track"] = f["fast"] - f["slow"]
            res[f"us_{sc}_share_innov"] = f["innov"]
        mtcol = min_col + "_team"
        if min_col in g.columns and mtcol in g.columns:
            den = pd.to_numeric(g[mtcol], errors="coerce").astype(float).to_numpy()
            numv = pd.to_numeric(g[min_col], errors="coerce").astype(float).to_numpy()
            with np.errstate(divide="ignore", invalid="ignore"):
                mshare = np.where(den > 0, numv / den, np.nan)
        else:
            mshare = np.full(len(g), np.nan)
        mf = _prior_seq_feats(mshare)
        res["us_min_share_level"] = mf["slow"]
        res["us_min_share_track"] = mf["fast"] - mf["slow"]
        out.append(res)
    if not out:
        return pd.DataFrame(columns=[id_col, date_col])
    return pd.concat(out, ignore_index=True)


def workload_features(box, id_col, date_col, game_col, min_col="min"):
    """Causal prior-only calendar-window workload (minutes summed in prior 3/7 days)."""
    box = box.copy()
    if id_col not in box.columns or min_col not in box.columns:
        return pd.DataFrame(columns=[id_col, date_col])
    box[date_col] = box[date_col].astype(str)
    box[game_col] = box[game_col].astype(str)
    box[min_col] = pd.to_numeric(box[min_col], errors="coerce")
    box = box.sort_values([id_col, date_col, game_col]).reset_index(drop=True)
    out = []
    for pid, g in box.drop_duplicates([id_col, date_col]).groupby(id_col, sort=False):
        g = g.sort_values([date_col])
        d = pd.to_datetime(g[date_col], errors="coerce")
        days = (d - pd.Timestamp("2020-01-01")).dt.days.astype(float).to_numpy()
        mv = g[min_col].astype(float).to_numpy()
        n = len(g)
        load3 = np.full(n, np.nan); load7 = np.full(n, np.nan)
        lr = np.full(n, np.nan); volmin = np.full(n, np.nan)
        for i in range(n):
            if i == 0:
                continue
            prior = np.arange(i)
            delta = days[i] - days[prior]
            m3 = prior[(delta > 0) & (delta <= 3.5)]
            m7 = prior[(delta > 0) & (delta <= 7.5)]
            if len(m3):
                load3[i] = np.nansum(mv[m3]) / 3.0
            if len(m7):
                load7[i] = np.nansum(mv[m7]) / 7.0
            lr[i] = np.nanmean(mv[prior])
            if i >= 3:
                volmin[i] = np.nanstd(mv[prior][-8:], ddof=1)
        ratio3 = load3 / (lr + 0.5)
        res = pd.DataFrame({id_col: pid, date_col: g[date_col].values})
        res[game_col] = g[game_col].values
        res["wl_load3"] = load3
        res["wl_load7"] = load7
        res["wl_ratio3"] = ratio3
        res["wl_ratio3_x_vol"] = ratio3 * volmin
        out.append(res)
    if not out:
        return pd.DataFrame(columns=[id_col, date_col])
    return pd.concat(out, ignore_index=True)


def eff_features(box, id_col, date_col, game_col, min_col="min"):
    """Causal prior-only shooting-efficiency regression features (NBA box only)."""
    box = box.copy()
    need = ["fgm", "fga", "tpm", "tpa", "fta", "ftm", "pts", min_col]
    if not all(c in box.columns for c in need):
        return pd.DataFrame(columns=[id_col, date_col])
    box[date_col] = box[date_col].astype(str)
    box[game_col] = box[game_col].astype(str)
    for c in need:
        box[c] = pd.to_numeric(box[c], errors="coerce")
    box = box.sort_values([id_col, date_col, game_col]).reset_index(drop=True)
    out = []
    for pid, g in box.drop_duplicates([id_col, date_col]).groupby(id_col, sort=False):
        g = g.sort_values([date_col])
        fgm = g["fgm"].astype(float).to_numpy(); fga = g["fga"].astype(float).to_numpy()
        tpm = g["tpm"].astype(float).to_numpy(); tpa = g["tpa"].astype(float).to_numpy()
        fta = g["fta"].astype(float).to_numpy(); pts = g["pts"].astype(float).to_numpy()
        mins = g[min_col].astype(float).to_numpy()
        n = len(g)
        fgh = np.full(n, np.nan); tph = np.full(n, np.nan)
        tsh = np.full(n, np.nan); srh = np.full(n, np.nan)
        for i in range(n):
            if i == 0:
                continue
            prior = slice(0, i); rec = slice(max(0, i - 5), i)
            def _ratio(num, den, sl):
                ds = np.nansum(den[sl])
                return float(np.nansum(num[sl]) / ds) if ds > 0 else np.nan
            fg_l = _ratio(fgm, fga, prior); fg_r = _ratio(fgm, fga, rec)
            tp_l = _ratio(tpm, tpa, prior); tp_r = _ratio(tpm, tpa, rec)
            tden = fga + 0.44 * fta
            td_l = np.nansum(tden[prior]); td_r = np.nansum(tden[rec])
            ts_l = float(np.nansum(pts[prior]) / (2.0 * td_l)) if td_l > 0 else np.nan
            ts_r = float(np.nansum(pts[rec]) / (2.0 * td_r)) if td_r > 0 else np.nan
            m_l = np.nansum(mins[prior]); m_r = np.nansum(mins[rec])
            sr_l = float(td_l / m_l) if m_l > 0 else np.nan
            sr_r = float(td_r / m_r) if m_r > 0 else np.nan
            if np.isfinite(fg_r) and np.isfinite(fg_l): fgh[i] = fg_r - fg_l
            if np.isfinite(tp_r) and np.isfinite(tp_l): tph[i] = tp_r - tp_l
            if np.isfinite(ts_r) and np.isfinite(ts_l): tsh[i] = ts_r - ts_l
            if np.isfinite(sr_r) and np.isfinite(sr_l): srh[i] = sr_r - sr_l
        res = pd.DataFrame({id_col: pid, date_col: g[date_col].values})
        res[game_col] = g[game_col].values
        res["ef_fg_hot"] = fgh; res["ef_3p_hot"] = tph
        res["ef_ts_hot"] = tsh; res["ef_shot_rate_track"] = srh
        out.append(res)
    if not out:
        return pd.DataFrame(columns=[id_col, date_col])
    return pd.concat(out, ignore_index=True)


IV_COLS = [
    "iv4_share_level", "iv4_share_track", "iv4_share_innov", "iv4_min_share_level",
    "iv4_load3", "iv4_load7", "iv4_load_ratio3", "iv4_load_ratio3_x_vol",
    "iv4_peer_stat_line", "iv4_peer_min_trend", "iv4_peer_stat_track", "iv4_peer_stat_vol",
    "iv4_fg_hot", "iv4_3p_hot", "iv4_ts_hot", "iv4_shot_rate_track",
]
VARIANT_FEATS = {
    "USAGE_SHARE": ["iv4_share_level", "iv4_share_track", "iv4_share_innov", "iv4_min_share_level"],
    "WORKLOAD": ["iv4_load3", "iv4_load7", "iv4_load_ratio3", "iv4_load_ratio3_x_vol"],
    "PEER_RANK": ["iv4_peer_stat_line", "iv4_peer_min_trend", "iv4_peer_stat_track", "iv4_peer_stat_vol"],
    "EFF_REGRESSION": ["iv4_fg_hot", "iv4_3p_hot", "iv4_ts_hot", "iv4_shot_rate_track"],
}
ALL_VARIANT_COLS = IV_COLS
TEAM_COLS = ["tc_total_prior", "tc_team_pts_prior", "tc_opp_pts_prior", "tc_win_rate_prior",
             "tc_abs_margin_prior", "tc_blowout_rate_prior", "tc_close_rate_prior",
             "tc_games_prior", "tc_opp_def_prior"]


def ensure_variant_cols(df):
    for c in ALL_VARIANT_COLS:
        if c not in df.columns:
            df[c] = np.nan
    return df


def add_interaction_features(c):
    """Stage-5 (v2 refill) interaction features (products of strictly prior-only inputs)."""
    c = c.copy()

    def num(col):
        if col in c.columns:
            return pd.to_numeric(c[col], errors="coerce")
        return None

    def prod(col_a, col_b, out):
        a = num(col_a)
        b = num(col_b)
        if a is not None and b is not None:
            c[out] = a * b

    # --- v2 stage-5 interactions (all inputs strictly prior/pregame) ---
    prod("eb_entity_resid", "ac_slope", "iv2_eb_slope")
    prod("eb_entity_resid", "ac_abs_line_dist", "iv2_eb_absdist")
    prod("eb_entity_resid", "ac_rung_offset", "iv2_eb_offset")
    prod("ss_stat_track", "pc_logit_sq", "iv2_track_logit_sq")
    prod("ss_stat_innov", "pc_mid_sq", "iv2_innov_mid_sq")
    prod("ss_stat_innov", "pc_ask_asym", "iv2_innov_ask_asym")
    prod("sr_b2b", "ac_slope", "iv2_b2b_slope")
    prod("sr_rest_days", "ac_abs_line_dist", "iv2_rest_absdist")
    prod("tc_close_rate_prior", "ac_slope", "iv2_close_slope")
    prod("ma_gap", "xs_pts_vol", "iv2_gap_ptsvol")
    prod("ma_gap", "ss_min_vol", "iv2_gap_minvol")
    prod("ma_abs_gap", "xs_pts_vol", "iv2_absgap_ptsvol")
    return c


def add_v3_variant_features(c):
    """Map raw prior-state/box/alt/hierarchy columns to v3 variant features."""
    c = c.copy()

    def num(col):
        return pd.to_numeric(c[col], errors="coerce") if col in c.columns else pd.Series(np.nan, index=c.index)

    line = num("line")
    lvl = num("kf_stat_level"); trend = num("kf_stat_trend")
    sd = num("kf_stat_sd"); innov = num("kf_stat_innov")
    denom = sd.fillna(0.0) + 0.25 * np.sqrt(np.maximum(lvl.fillna(0.0), 0.0) + 1.0) + 0.5
    c["iv3_kal_rel_line"] = np.where(line.notna(), np.clip((lvl - line) / denom, -5, 5), np.nan)
    c["iv3_kal_trend_z"] = np.where(line.notna(), np.clip(trend / denom, -5, 5), np.nan)
    c["iv3_kal_innov"] = innov.clip(-5, 5)
    c["iv3_kal_sd"] = sd.clip(0, 50)
    for srccol, dst in [("kf_min_accel", "iv3_min_accel"), ("kf_min_ratio", "iv3_min_ratio"),
                        ("kf_min_shock", "iv3_min_shock"), ("kf_min_volratio", "iv3_min_volratio")]:
        c[dst] = num(srccol)
    for col in ["iv3_alt_skew", "iv3_alt_skew_rel", "iv3_alt_up_curv", "iv3_alt_dn_curv"]:
        c[col] = num(col)
    for srccol, dst in [("ebh_player_resid", "iv3_ebh_player_resid"), ("ebh_gap", "iv3_ebh_gap"),
                        ("ebh_series_gap", "iv3_ebh_series_gap"), ("ebh_player_recent", "iv3_ebh_player_recent")]:
        c[dst] = num(srccol)
    return c


STAT_BY_SERIES = {
    "player_points": "pts", "player_rebounds": "reb", "player_assists": "ast",
    "player_threes": "tpm", "player_shots_on_goal": "sog",
    "KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm",
    "KXNHLPTS": "pts", "KXNCAAMBTOTAL": "pts", "KXNCAAMBSPREAD": "pts", "KXNCAAMBGAME": "pts",
}


def add_v4_variant_features(c):
    """Map raw prior-only share/workload/efficiency columns and peer ranks to stage-7 variant features."""
    c = c.copy()

    def num(col):
        return pd.to_numeric(c[col], errors="coerce") if col in c.columns else pd.Series(np.nan, index=c.index)

    ser = c["series"].astype(str) if "series" in c.columns else pd.Series("", index=c.index)
    for suf, outn in [("share_level", "iv4_share_level"), ("share_track", "iv4_share_track"),
                      ("share_innov", "iv4_share_innov")]:
        c[outn] = np.nan
        for s, st in STAT_BY_SERIES.items():
            col = f"us_{st}_{suf}"
            if col in c.columns:
                mask = (ser == s).to_numpy()
                if mask.any():
                    c.loc[mask, outn] = pd.to_numeric(c.loc[mask, col], errors="coerce").to_numpy()
    c["iv4_min_share_level"] = num("us_min_share_level")
    c["iv4_load3"] = num("wl_load3")
    c["iv4_load7"] = num("wl_load7")
    c["iv4_load_ratio3"] = num("wl_ratio3")
    c["iv4_load_ratio3_x_vol"] = num("wl_ratio3_x_vol")
    for src, dst in [("ef_fg_hot", "iv4_fg_hot"), ("ef_3p_hot", "iv4_3p_hot"),
                     ("ef_ts_hot", "iv4_ts_hot"), ("ef_shot_rate_track", "iv4_shot_rate_track")]:
        c[dst] = num(src)
    for src, dst in [("ss_stat_rel_line", "iv4_peer_stat_line"), ("ss_min_trend", "iv4_peer_min_trend"),
                     ("ss_stat_track", "iv4_peer_stat_track"), ("ss_stat_vol", "iv4_peer_stat_vol")]:
        v = num(src)
        if v.notna().any() and "date" in c.columns and "series" in c.columns:
            c[dst] = v.groupby([c["date"].astype(str), ser]).rank(pct=True)
        else:
            c[dst] = np.nan
    return c


def _rest_table(entities, dates, prefix):
    """Causal prior-schedule features per entity from dated game rows (strictly prior dates)."""
    u = pd.DataFrame({"_ent": pd.Series(entities).astype(str).values,
                      "_d": pd.to_datetime(pd.Series(dates), errors="coerce").values})
    u = u[~u["_ent"].isin(["", "nan", "NaN", "None", "NaT"])].dropna(subset=["_d"])
    u = u.drop_duplicates(["_ent", "_d"]).sort_values(["_ent", "_d"])
    out = []
    for ent, g in u.groupby("_ent", sort=False):
        ds = np.sort(g["_d"].values)
        days = (ds - ds[0]).astype("timedelta64[D]").astype(float)
        n = len(ds)
        rest = np.full(n, np.nan)
        if n > 1:
            rest[1:] = np.diff(days)
        b2b = np.where(np.isfinite(rest), (rest <= 1).astype(float), np.nan)
        g3 = np.full(n, np.nan); g4 = np.full(n, np.nan)
        g7 = np.full(n, np.nan); g14 = np.full(n, np.nan)
        for i in range(n):
            if i == 0:
                continue
            prior = days[:i]
            g3[i] = float(np.sum((days[i] - prior) <= 3.5))
            g4[i] = float(np.sum((days[i] - prior) <= 5.5))
            g7[i] = float(np.sum((days[i] - prior) <= 7.5))
            g14[i] = float(np.sum((days[i] - prior) <= 14.5))
        res = pd.DataFrame({"_ent": ent,
                            "_date": pd.to_datetime(ds).strftime("%Y-%m-%d")})
        res[prefix + "rest_days"] = rest
        res[prefix + "b2b"] = b2b
        res[prefix + "g3in4_prior"] = g3
        res[prefix + "g4in6_prior"] = g4
        res[prefix + "games_7d_prior"] = g7
        res[prefix + "games_14d_prior"] = g14
        out.append(res)
    if not out:
        return pd.DataFrame(columns=["_ent", "_date"])
    return pd.concat(out, ignore_index=True)


def attach_rest_features(c, entity_col, prefix):
    c = c.copy()
    if entity_col not in c.columns:
        for suf in ["rest_days", "b2b", "g3in4_prior", "g4in6_prior", "games_7d_prior", "games_14d_prior"]:
            c[prefix + suf] = np.nan
        return c
    d = pd.to_datetime(c["date"].astype(str), errors="coerce")
    tab = _rest_table(c[entity_col].values, d.values, prefix)
    if len(tab) == 0:
        for suf in ["rest_days", "b2b", "g3in4_prior", "g4in6_prior", "games_7d_prior", "games_14d_prior"]:
            c[prefix + suf] = np.nan
        return c
    c["_ent"] = c[entity_col].astype(str)
    c["_date"] = c["date"].astype(str)
    c = c.merge(tab, on=["_ent", "_date"], how="left")
    c = c.drop(columns=["_ent", "_date"])
    return c


def team_context_table(log, thr_blow=15.0, thr_close=5.0):
    """Causal prior team game-log context, keyed by team and date (strictly prior games)."""
    x = log.copy()
    x["date"] = x["date"].astype(str)
    x["team"] = x["team"].astype(str)
    x["team_pts"] = pd.to_numeric(x["team_pts"], errors="coerce")
    x["opp_pts"] = pd.to_numeric(x["opp_pts"], errors="coerce")
    x = x.dropna(subset=["team_pts", "opp_pts"])
    x = x[x["team"].str.len() > 0].drop_duplicates(["team", "date"]).sort_values(["team", "date"])
    x["total"] = x["team_pts"] + x["opp_pts"]
    x["margin"] = x["team_pts"] - x["opp_pts"]
    x["abs_margin"] = x["margin"].abs()
    x["win"] = (x["margin"] > 0).astype(float)
    x["blowout"] = (x["abs_margin"] >= thr_blow).astype(float)
    x["close"] = (x["abs_margin"] <= thr_close).astype(float)
    metrics = [("total", "tc_total_prior"), ("team_pts", "tc_team_pts_prior"),
               ("opp_pts", "tc_opp_pts_prior"), ("win", "tc_win_rate_prior"),
               ("abs_margin", "tc_abs_margin_prior"), ("blowout", "tc_blowout_rate_prior"),
               ("close", "tc_close_rate_prior")]
    for m, outn in metrics:
        x[outn] = x.groupby("team")[m].transform(
            lambda s: s.shift(1).expanding(min_periods=1).mean())
    x["tc_games_prior"] = x.groupby("team").cumcount().astype(float)
    keep = ["team", "date"] + [c for c in TEAM_COLS if c in x.columns and c != "tc_opp_def_prior"]
    return x[keep].copy()


def attach_team_context(c, ctx, team_col="team_key", opp_col="opp_key"):
    c = c.copy()
    ctx_cols = [c for c in TEAM_COLS if c in ctx.columns and c != "tc_opp_def_prior"]
    if len(ctx) > 0 and team_col in c.columns:
        m = ctx[["team", "date"] + ctx_cols].rename(columns={"team": team_col})
        c = c.merge(m, on=[team_col, "date"], how="left")
    else:
        for col in ctx_cols:
            c[col] = np.nan
    if len(ctx) > 0 and opp_col in c.columns:
        om = ctx[["team", "date", "tc_opp_pts_prior"]].rename(
            columns={"team": opp_col, "tc_opp_pts_prior": "tc_opp_def_prior"})
        c = c.merge(om, on=[opp_col, "date"], how="left")
    else:
        c["tc_opp_def_prior"] = np.nan
    return c


def add_schedule_features(c, player_col="player_key", team_col="team_key"):
    c = attach_rest_features(c, player_col, "sr_")
    c = attach_rest_features(c, team_col, "sr_team_")
    min_vol = pd.to_numeric(c.get("ss_min_vol", pd.Series(np.nan, index=c.index)), errors="coerce")
    if "sr_b2b" in c.columns:
        c["sr_min_vol_x_b2b"] = min_vol * pd.to_numeric(c["sr_b2b"], errors="coerce")
    else:
        c["sr_min_vol_x_b2b"] = np.nan
    c["sr_min_vol_x_blowout"] = min_vol * pd.to_numeric(c.get("tc_blowout_rate_prior", pd.Series(np.nan, index=c.index)), errors="coerce")
    c["sr_min_vol_x_close"] = min_vol * pd.to_numeric(c.get("tc_close_rate_prior", pd.Series(np.nan, index=c.index)), errors="coerce")
    return c


def add_price_curvature_features(c):
    c = c.copy()
    mid = pd.to_numeric(c.get("mid_yes", pd.Series(np.nan, index=c.index)), errors="coerce").clip(1e-4, 1 - 1e-4)
    ask = pd.to_numeric(c.get("ask_yes", pd.Series(np.nan, index=c.index)), errors="coerce")
    bid = pd.to_numeric(c.get("bid_yes", pd.Series(np.nan, index=c.index)), errors="coerce")
    lg = logit(mid)
    c["pc_mid_sq"] = mid ** 2
    c["pc_mid_cube"] = mid ** 3
    c["pc_logit_sq"] = lg ** 2
    c["pc_ask_minus_mid"] = ask - mid
    c["pc_mid_minus_bid"] = mid - bid
    c["pc_half_spread"] = ask - bid
    c["pc_half_spread_x_mid"] = (ask - bid) * mid
    # signed buy/sell asymmetry: ask-mid when available, else ask-mid from consensus vig
    c["pc_ask_asym"] = np.where(np.isfinite(ask - mid), ask - mid, np.nan)
    c["pc_ask_asym_x_mid"] = c["pc_ask_asym"] * mid
    return c


def add_liquidity_structure_features(c, is_f3=False):
    c = c.copy()
    mid = pd.to_numeric(c.get("mid_yes", pd.Series(np.nan, index=c.index)), errors="coerce").clip(1e-4, 1 - 1e-4)
    ask = pd.to_numeric(c.get("ask_yes", pd.Series(np.nan, index=c.index)), errors="coerce")
    bid = pd.to_numeric(c.get("bid_yes", pd.Series(np.nan, index=c.index)), errors="coerce")
    if "spread_yes" in c.columns:
        sp = pd.to_numeric(c["spread_yes"], errors="coerce")
    else:
        sp = (ask - bid).where(np.isfinite(ask - bid))
    c["ml_spread"] = sp
    c["ml_spread_over_mid"] = sp / mid
    c["ml_spread_x_mid"] = sp * mid
    c["ml_spread_sq"] = sp ** 2
    for src, dst in [("volume", "ml_log_volume"), ("open_interest", "ml_log_oi")]:
        if src in c.columns:
            c[dst] = np.log1p(pd.to_numeric(c[src], errors="coerce").clip(lower=0))
        else:
            c[dst] = np.nan
    if "minutes_to_tip" in c.columns:
        tte = pd.to_numeric(c["minutes_to_tip"], errors="coerce")
    else:
        tte = pd.Series(np.nan, index=c.index)
    c["ml_tte"] = tte
    c["ml_log1p_tte"] = np.log1p(tte.clip(lower=0))
    c["ml_tte_x_spread"] = tte * sp
    if "books" in c.columns:
        c["ml_books"] = np.log1p(pd.to_numeric(c["books"], errors="coerce").clip(lower=0))
    else:
        c["ml_books"] = np.nan
    if "overround" in c.columns:
        ov = pd.to_numeric(c["overround"], errors="coerce")
    else:
        ov = pd.Series(np.nan, index=c.index)
    c["ml_overround"] = ov
    c["ml_overround_dev"] = ov - 1.0
    c["ml_overround_x_mid"] = (ov - 1.0) * mid
    return c



def build_hist_nba():
    c = pd.read_parquet(find_file("hist_nba_contracts.parquet"))
    box = pd.read_parquet(find_file("hist_nba_box.parquet"))
    c["gid"] = c["gid"].astype(str); c["pid"] = c["pid"].astype(str)
    c["date"] = c["date"].astype(str); c["season_label"] = c["season_label"].astype(str)
    # line roles within (gid,pid,market)
    key = ["gid", "pid", "market"]
    c["_line_rank"] = c.groupby(key)["line"].rank(method="dense")
    rmain = c[c["modal"].astype(bool)].groupby(key)["_line_rank"].first()
    idx = pd.MultiIndex.from_frame(c[key])
    c["_main_rank"] = rmain.reindex(idx).values
    is_main = c["modal"].astype(bool)
    is_near = (~is_main) & ((c["_line_rank"] - c["_main_rank"]).abs() == 1)
    c["line_role"] = np.where(is_main, "main", np.where(is_near, "near_miss", "far_alt"))
    c["is_main"] = is_main
    # contract fields for over side
    c["mid_yes"] = pd.to_numeric(c["market_p"], errors="coerce")
    c["ask_yes"] = 1.0 / pd.to_numeric(c["over_decimal"], errors="coerce")
    c["ask_no"] = 1.0 / pd.to_numeric(c["under_decimal"], errors="coerce")
    c["y_yes"] = pd.to_numeric(c["y"], errors="coerce")
    c["model_p_yes"] = np.nan
    c = c[(c["mid_yes"] > 0.02) & (c["mid_yes"] < 0.98) &
          (c["ask_yes"] > 0.02) & (c["ask_yes"] < 0.98) &
          (c["ask_no"] > 0.02) & (c["ask_no"] < 0.98)].copy()
    # box prior-state features
    box["gid"] = box["gid"].astype(str); box["pid"] = box["pid"].astype(str)
    box = box.drop_duplicates(["gid", "pid"]).copy()
    # team game log for causal team-context features (NBA thresholds: blowout>=15, close<=5)
    team_rows = box.drop_duplicates(["gid", "team"])[["gid", "team", "opp", "date_et"]].copy()
    tpts = box.groupby(["gid", "team"], as_index=False)["pts"].sum().rename(columns={"pts": "team_pts"})
    team_rows = team_rows.merge(tpts, on=["gid", "team"], how="left")
    opp_pts = team_rows[["gid", "team", "team_pts"]].rename(columns={"team": "opp", "team_pts": "opp_pts"})
    team_rows = team_rows.merge(opp_pts, on=["gid", "opp"], how="left").rename(columns={"date_et": "date"})
    ctx_nba = team_context_table(team_rows, thr_blow=15.0, thr_close=5.0)
    bf = box_features(box, "pid", "date_et", "gid", ["pts", "reb", "ast", "tpm"],
                      has_played=True, has_starter=True, min_col="min")
    bf = bf.drop(columns=["_id", "_date"])
    # attach by pid + date_et; box row current-game state computed from prior games
    box_join = box[["gid", "pid", "date_et"]].reset_index(drop=True)
    bf = pd.concat([box_join, bf], axis=1)
    bf = bf.rename(columns={"date_et": "date"})
    c = c.merge(bf, on=["gid", "pid", "date"], how="left")
    xf = extra_box_features(box, "pid", "date_et", "gid", ["pts", "reb", "ast", "tpm"],
                            ["fga", "fta", "tov", "pf", "stl", "blk"], min_col="min",
                            has_played=True, has_starter=True)
    xf = xf.rename(columns={"date_et": "date"})
    c = c.merge(xf, on=["gid", "pid", "date"], how="left")
    us = usage_share_features(box, "pid", "date_et", "gid", "team", ["pts", "reb", "ast", "tpm"], min_col="min")
    us = us.rename(columns={"date_et": "date"})
    c = c.merge(us, on=["gid", "pid", "date"], how="left")
    wl = workload_features(box, "pid", "date_et", "gid", min_col="min")
    wl = wl.rename(columns={"date_et": "date"})
    c = c.merge(wl, on=["gid", "pid", "date"], how="left")
    ef = eff_features(box, "pid", "date_et", "gid", min_col="min")
    ef = ef.rename(columns={"date_et": "date"})
    c = c.merge(ef, on=["gid", "pid", "date"], how="left")
    tmap = box[["gid", "pid", "team", "opp"]].drop_duplicates(["gid", "pid"]).rename(columns={"team": "team_key", "opp": "opp_key"})
    c = c.merge(tmap, on=["gid", "pid"], how="left")
    c = attach_team_context(c, ctx_nba, "team_key", "opp_key")
    c = add_schedule_features(c, player_col="pid", team_col="team_key")
    c = add_price_curvature_features(c)
    c = add_liquidity_structure_features(c, is_f3=False)
    c = add_alt_curve_features(c, ["gid", "pid", "market"])
    c = add_model_ask_features(c)
    c = ensure_variant_cols(c)
    stat_map = {"player_assists": "ast", "player_points": "pts", "player_rebounds": "reb", "player_threes": "tpm"}
    for outn, src in [("ss_stat_level", "level"), ("ss_stat_track", "track"),
                      ("ss_stat_vol", "vol"), ("ss_stat_innov", "innov")]:
        c[outn] = np.nan
    for mkt, st in stat_map.items():
        mm = c["market"] == mkt
        for outn, src in [("ss_stat_level", "level"), ("ss_stat_track", "track"),
                          ("ss_stat_vol", "vol"), ("ss_stat_innov", "innov")]:
            col = f"ss_{st}_{src}"
            c.loc[mm, outn] = c.loc[mm, col] if col in c.columns else np.nan
    kf_map = [("kf_stat_level", "level"), ("kf_stat_trend", "trend"), ("kf_stat_sd", "sd"), ("kf_stat_innov", "innov")]
    for outn, src in kf_map:
        c[outn] = np.nan
    for mkt, st in stat_map.items():
        mm = c["market"] == mkt
        for outn, src in kf_map:
            col = f"kf_{st}_{src}"
            c.loc[mm, outn] = c.loc[mm, col] if col in c.columns else np.nan
    c = add_line_features(c)
    c["market"] = c["market"].astype(str)
    c["series"] = c["market"]
    c["eb_entity"] = c["market"].astype(str) + "|" + c["pid"].astype(str)
    c = add_eb_bias(c, ["eb_entity"], "market", date_col="date", y_col="y_yes", p_col="mid_yes",
                    main_mask_col="is_main", k=10.0)
    c = add_eb_hierarchy(c, "pid")
    c["logit_mid"] = logit(c["mid_yes"])
    c["md_proj_minus_box_min"] = np.nan
    c["_dataset"] = "hist_nba"
    c["_partial"] = False
    return c


def build_hist_nhl():
    c = pd.read_parquet(find_file("hist_nhl_contracts.parquet"))
    c["gid"] = c["gid"].astype(str); c["pid"] = c["pid"].astype(str)
    c["date"] = c["date"].astype(str); c["season_label"] = c["season_label"].astype(str)
    c["market"] = c["market"].astype(str)
    key = ["gid", "pid", "market"]
    c["_line_rank"] = c.groupby(key)["line"].rank(method="dense")
    rmain = c[c["modal"].astype(bool)].groupby(key)["_line_rank"].first()
    idx = pd.MultiIndex.from_frame(c[key])
    c["_main_rank"] = rmain.reindex(idx).values
    is_main = c["modal"].astype(bool)
    is_near = (~is_main) & ((c["_line_rank"] - c["_main_rank"]).abs() == 1)
    c["line_role"] = np.where(is_main, "main", np.where(is_near, "near_miss", "far_alt"))
    c["is_main"] = is_main
    c["mid_yes"] = pd.to_numeric(c["market_p"], errors="coerce")
    c["ask_yes"] = 1.0 / pd.to_numeric(c["over_decimal"], errors="coerce")
    c["ask_no"] = 1.0 / pd.to_numeric(c["under_decimal"], errors="coerce")
    c["y_yes"] = pd.to_numeric(c["y"], errors="coerce")
    c["model_p_yes"] = np.nan
    c = c[(c["mid_yes"] > 0.02) & (c["mid_yes"] < 0.98) &
          (c["ask_yes"] > 0.02) & (c["ask_yes"] < 0.98) &
          (c["ask_no"] > 0.02) & (c["ask_no"] < 0.98)].copy()
    # causal prior actual-sequence state from modal rows (deduped per game/player/market)
    g = c[c["modal"].astype(bool)].drop_duplicates(["gid", "pid", "market"]).copy()
    g["gid"] = g["gid"].astype(str)
    feats = []
    for (pid, mkt), grp in g.groupby(["pid", "market"], sort=False):
        grp = grp.sort_values(["date", "gid"])
        f = _prior_seq_feats(grp["actual"].astype(float).to_numpy())
        kf = _kalman_seq_feats(grp["actual"].astype(float).to_numpy())
        t = pd.DataFrame({
            "gid": grp["gid"].values, "pid": pid, "market": mkt,
            "ss_stat_level": f["slow"], "ss_stat_track": f["fast"] - f["slow"],
            "ss_stat_vol": f["vol"], "ss_stat_innov": f["innov"],
            "kf_stat_level": kf["level"], "kf_stat_trend": kf["trend"],
            "kf_stat_sd": kf["sd"], "kf_stat_innov": kf["innov"],
        })
        feats.append(t)
    fs = pd.concat(feats, ignore_index=True)
    c = c.merge(fs, on=["gid", "pid", "market"], how="left")
    c = add_hist_nhl_cross(c)
    c = add_line_features(c)
    c = add_alt_curve_features(c, ["gid", "pid", "market"])
    c = add_model_ask_features(c)
    c["team_key"] = np.nan; c["opp_key"] = np.nan
    c = attach_team_context(c, pd.DataFrame(columns=["team", "date"]), "team_key", "opp_key")
    c = add_schedule_features(c, player_col="pid", team_col="team_key")
    c = add_price_curvature_features(c)
    c = add_liquidity_structure_features(c, is_f3=False)
    c = ensure_variant_cols(c)
    # no minutes/box history for historical NHL -> these stay NaN
    for col in ["ss_min_level", "ss_min_trend", "ss_min_vol", "ss_played_rate", "ss_starter_rate",
                "md_min_3v10", "md_starter_3v10", "md_gp_prior", "md_late_x_drift", "md_proj_minus_box_min"]:
        c[col] = np.nan
    c["series"] = c["market"]
    c["eb_entity"] = c["market"] + "|" + c["pid"]
    c = add_eb_bias(c, ["eb_entity"], "market", date_col="date", y_col="y_yes", p_col="mid_yes",
                    main_mask_col="is_main", k=10.0)
    c = add_eb_hierarchy(c, "pid")
    c["logit_mid"] = logit(c["mid_yes"])
    c["_dataset"] = "hist_nhl"
    return c


def build_f3():
    f3 = pd.read_parquet(find_file("f3_compact.parquet"))
    f3["side_l"] = f3["side"].astype(str).str.lower()
    yes = f3[f3["side_l"].isin(["yes", "over"])].copy()
    no = f3[f3["side_l"].isin(["no", "under"])].copy()
    yes = yes.drop_duplicates("ticker").set_index("ticker")
    no = no.drop_duplicates("ticker").set_index("ticker")
    common = sorted(set(yes.index) & set(no.index))
    yes = yes.loc[common]; no = no.loc[common]
    c = pd.DataFrame(index=common)
    for col in ["sport", "series", "market_type", "game_key", "game_id", "player", "player_n",
                "team", "line", "strike_type", "slate_date", "game_start_utc", "snapshot_ts_utc",
                "minutes_to_tip", "main_line_rank", "proj_minutes", "injury_status", "volume",
                "open_interest", "result"]:
        if col in yes.columns:
            c[col] = yes[col]
    c["ticker"] = common
    c["bid_yes"] = pd.to_numeric(yes["bid"], errors="coerce").values
    c["ask_yes"] = pd.to_numeric(yes["ask"], errors="coerce").values
    c["mid_yes"] = pd.to_numeric(yes["mid"], errors="coerce").values
    c["spread_yes"] = pd.to_numeric(yes["spread"], errors="coerce").values
    c["model_p_yes"] = pd.to_numeric(yes["model_p"], errors="coerce").values
    c["bid_no"] = pd.to_numeric(no["bid"], errors="coerce").values
    c["ask_no"] = pd.to_numeric(no["ask"], errors="coerce").values
    c["mid_no"] = pd.to_numeric(no["mid"], errors="coerce").values
    c["spread_no"] = pd.to_numeric(no["spread"], errors="coerce").values
    c["model_p_no"] = pd.to_numeric(no["model_p"], errors="coerce").values
    c["y_yes"] = np.where(c["result"].astype(str).str.lower() == "yes", 1.0, 0.0)
    # filter real asks/spread per guardrail
    c = c.dropna(subset=["bid_yes", "ask_yes", "mid_yes", "bid_no", "ask_no", "mid_no", "line", "slate_date"], how="any").copy()
    c = c[(c["spread_yes"] <= 0.05) & (c["spread_no"] <= 0.05) &
          (c["ask_yes"] >= 0.05) & (c["ask_yes"] <= 0.97) &
          (c["ask_no"] >= 0.05) & (c["ask_no"] <= 0.97) &
          (c["mid_yes"] > 0.01) & (c["mid_yes"] < 0.99)].copy()
    # ET date verification from game_start_utc
    et = pd.to_datetime(c["game_start_utc"], utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    c["et_check"] = (et == c["slate_date"].astype(str))
    c["slate_date"] = c["slate_date"].astype(str)
    c["date"] = c["slate_date"]
    c["gid"] = c["game_key"].astype(str)
    c["player_key"] = np.where(
        c["sport"] == "NBA", c["player"].map(lambda x: norm_key(x) if pd.notna(x) else ""),
        np.where(c["sport"] == "NHL", c["player"].map(lambda x: hockey_key(x) if pd.notna(x) else ""), ""))
    c, main_tickers = add_f3_line_roles(c)
    c["is_main"] = (c["line_role"] == "main")

    # ---- F3 box-state features ----
    box_cols = ["ss_stat_level", "ss_stat_track", "ss_stat_vol", "ss_stat_innov",
                "ss_min_level", "ss_min_trend", "ss_min_vol", "ss_played_rate", "ss_starter_rate",
                "md_min_3v10", "md_starter_3v10", "md_gp_prior", "md_late_x_drift"]
    kf_raw_cols = [f"kf_{st}_{a}" for st in ["pts", "reb", "ast", "tpm", "sog"]
                   for a in ["level", "trend", "sd", "innov"]] + [
                   "kf_min_accel", "kf_min_ratio", "kf_min_shock", "kf_min_volratio"]
    box_cols = box_cols + kf_raw_cols
    for col in box_cols:
        c[col] = np.nan
    c["md_proj_minus_box_min"] = np.nan
    # NBA box
    bnb = pd.read_parquet(find_file("f3_box_nba.parquet"))
    bnb["date"] = bnb["date"].astype(str)
    bnb["played"] = (~bnb["dnp"].fillna(False).astype(bool)).astype(float)
    bnb["starter"] = bnb["starter"].fillna(False).astype(float)
    bnb = bnb.drop_duplicates(["key", "date"]).copy()
    bf = box_features(bnb, "key", "date", "game_id", ["pts", "reb", "ast", "tpm"],
                      has_played=True, has_starter=True, min_col="minutes")
    bf = bf.drop(columns=["_id", "_date"])
    bf = pd.concat([bnb[["key", "date"]].reset_index(drop=True), bf], axis=1)
    bf = bf.rename(columns={"key": "player_key"})
    nb_mask = c["sport"] == "NBA"
    c_nb = c[nb_mask].drop(columns=[x for x in box_cols + ["md_proj_minus_box_min"] if x in c.columns]).merge(bf, on=["player_key", "date"], how="left", suffixes=("", "_box"))
    xf_nb = extra_box_features(bnb, "key", "date", "game_id", ["pts", "reb", "ast", "tpm"],
                               ["stl", "blk"], min_col="minutes", has_played=True, has_starter=True)
    xf_nb = xf_nb.rename(columns={"key": "player_key"})
    c_nb = c_nb.merge(xf_nb, on=["player_key", "date"], how="left")
    us_nb = usage_share_features(bnb, "key", "date", "game_id", "team", ["pts", "reb", "ast", "tpm"], min_col="minutes")
    us_nb = us_nb.drop(columns=["game_id"], errors="ignore").rename(columns={"key": "player_key"})
    c_nb = c_nb.merge(us_nb, on=["player_key", "date"], how="left")
    wl_nb = workload_features(bnb, "key", "date", "game_id", min_col="minutes")
    wl_nb = wl_nb.drop(columns=["game_id"], errors="ignore").rename(columns={"key": "player_key"})
    c_nb = c_nb.merge(wl_nb, on=["player_key", "date"], how="left")
    for col in box_cols + ["md_proj_minus_box_min"]:
        if col not in c_nb.columns:
            c_nb[col] = np.nan
    stat_map = {"KXNBAAST": "ast", "KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBA3PT": "tpm"}
    for outn, src in [("ss_stat_level", "level"), ("ss_stat_track", "track"),
                      ("ss_stat_vol", "vol"), ("ss_stat_innov", "innov")]:
        c_nb[outn] = np.nan
    for ser, st in stat_map.items():
        mm = c_nb["series"] == ser
        for outn, src in [("ss_stat_level", "level"), ("ss_stat_track", "track"),
                          ("ss_stat_vol", "vol"), ("ss_stat_innov", "innov")]:
            col = f"ss_{st}_{src}"
            if col in c_nb.columns:
                c_nb.loc[mm, outn] = c_nb.loc[mm, col]
    kf_map = [("kf_stat_level", "level"), ("kf_stat_trend", "trend"), ("kf_stat_sd", "sd"), ("kf_stat_innov", "innov")]
    for outn, src in kf_map:
        c_nb[outn] = np.nan
    for ser, st in stat_map.items():
        mm = c_nb["series"] == ser
        for outn, src in kf_map:
            col = f"kf_{st}_{src}"
            if col in c_nb.columns:
                c_nb.loc[mm, outn] = c_nb.loc[mm, col]
    # rename min/md columns if suffixed duplicates don't exist (merge should add unsuffixed when not already in c)
    c_nb["md_proj_minus_box_min"] = pd.to_numeric(c_nb.get("proj_minutes", np.nan), errors="coerce") - pd.to_numeric(c_nb.get("ss_min_level", np.nan), errors="coerce")
    team_rows_nb = bnb.drop_duplicates(["game_id", "team"])[["game_id", "team", "opp", "date", "team_pts", "opp_pts"]].copy()
    ctx_nb = team_context_table(team_rows_nb, thr_blow=15.0, thr_close=5.0)
    oppmap_nb = bnb.drop_duplicates(["game_id", "team"])[["game_id", "team", "opp"]].rename(columns={"team": "team_key", "opp": "opp_key"})
    c_nb["team_key"] = c_nb["team"].astype(str)
    c_nb = c_nb.merge(oppmap_nb, on=["game_id", "team_key"], how="left")
    c_nb = attach_team_context(c_nb, ctx_nb, "team_key", "opp_key")
    c_other = c[~nb_mask].copy()
    c = pd.concat([c_nb, c_other], ignore_index=True, sort=False)
    # NHL box
    bnh = pd.read_parquet(find_file("f3_box_nhl.parquet"))
    bnh["date"] = bnh["date"].astype(str)
    bnh["played"] = 1.0
    bnh["starter"] = np.nan
    bnh = bnh.drop_duplicates(["key", "date"]).copy()
    bf2 = box_features(bnh, "key", "date", "game_id", ["pts", "sog"],
                       has_played=False, has_starter=False, min_col="minutes")
    bf2 = bf2.drop(columns=["_id", "_date"])
    bf2 = pd.concat([bnh[["key", "date"]].reset_index(drop=True), bf2], axis=1)
    bf2 = bf2.rename(columns={"key": "player_key"})
    nh_mask = c["sport"] == "NHL"
    c_nh = c[nh_mask].drop(columns=[x for x in box_cols + ["md_proj_minus_box_min"] if x in c.columns]).merge(bf2, on=["player_key", "date"], how="left", suffixes=("", "_box"))
    xf_nh = extra_box_features(bnh, "key", "date", "game_id", ["goals", "ast", "pts", "sog"],
                               None, min_col="minutes", has_played=False, has_starter=False)
    xf_nh = xf_nh.rename(columns={"key": "player_key"})
    c_nh = c_nh.merge(xf_nh, on=["player_key", "date"], how="left")
    us_nh = usage_share_features(bnh, "key", "date", "game_id", "team", ["goals", "ast", "pts", "sog"], min_col="minutes")
    us_nh = us_nh.drop(columns=["game_id"], errors="ignore").rename(columns={"key": "player_key"})
    c_nh = c_nh.merge(us_nh, on=["player_key", "date"], how="left")
    wl_nh = workload_features(bnh, "key", "date", "game_id", min_col="minutes")
    wl_nh = wl_nh.drop(columns=["game_id"], errors="ignore").rename(columns={"key": "player_key"})
    c_nh = c_nh.merge(wl_nh, on=["player_key", "date"], how="left")
    for col in box_cols + ["md_proj_minus_box_min"]:
        if col not in c_nh.columns:
            c_nh[col] = np.nan
    for outn, src in [("ss_stat_level", "level"), ("ss_stat_track", "track"),
                      ("ss_stat_vol", "vol"), ("ss_stat_innov", "innov")]:
        c_nh[outn] = np.nan
    for ser, st in [("KXNHLPTS", "pts")]:
        mm = c_nh["series"] == ser
        for outn, src in [("ss_stat_level", "level"), ("ss_stat_track", "track"),
                          ("ss_stat_vol", "vol"), ("ss_stat_innov", "innov")]:
            col = f"ss_{st}_{src}"
            if col in c_nh.columns:
                c_nh.loc[mm, outn] = c_nh.loc[mm, col]
    for outn, src in kf_map:
        c_nh[outn] = np.nan
    for ser, st in [("KXNHLPTS", "pts")]:
        mm = c_nh["series"] == ser
        for outn, src in kf_map:
            col = f"kf_{st}_{src}"
            if col in c_nh.columns:
                c_nh.loc[mm, outn] = c_nh.loc[mm, col]
    c_nh["md_proj_minus_box_min"] = pd.to_numeric(c_nh.get("proj_minutes", np.nan), errors="coerce") - pd.to_numeric(c_nh.get("ss_min_level", np.nan), errors="coerce")
    team_rows_nh = bnh.drop_duplicates(["game_id", "team"])[["game_id", "team", "date", "team_score", "opp_score"]].copy()
    team_rows_nh = team_rows_nh.rename(columns={"team_score": "team_pts", "opp_score": "opp_pts"})
    opp_pairs = []
    for gid, ts in team_rows_nh.groupby("game_id")["team"].apply(list).items():
        for t in ts:
            others = [u for u in ts if u != t]
            if others:
                opp_pairs.append((gid, t, others[0]))
    oppmap_nh = pd.DataFrame(opp_pairs, columns=["game_id", "team_key", "opp_key"])
    ctx_nh = team_context_table(team_rows_nh, thr_blow=3.0, thr_close=1.0)
    c_nh["team_key"] = c_nh["team"].astype(str)
    c_nh = c_nh.merge(oppmap_nh, on=["game_id", "team_key"], how="left")
    c_nh = attach_team_context(c_nh, ctx_nh, "team_key", "opp_key")
    c = pd.concat([c[c["sport"] != "NHL"].copy(), c_nh], ignore_index=True, sort=False)
    c = add_line_features(c)
    c = add_schedule_features(c, player_col="player_key", team_col="team_key")
    c = add_price_curvature_features(c)
    c = add_liquidity_structure_features(c, is_f3=True)

    # ---- EB bias features (player x series; series fallback) ----
    c["eb_entity"] = np.where(c["player_key"].astype(str).str.len() > 0,
                              c["series"].astype(str) + "|" + c["player_key"].astype(str),
                              c["series"].astype(str) + "|__series__")
    c["ebh_player"] = np.where(c["player_key"].astype(str).str.len() > 0,
                               c["player_key"].astype(str),
                               "__series__|" + c["series"].astype(str))
    c = add_eb_bias(c, ["eb_entity"], "series", date_col="date", y_col="y_yes", p_col="mid_yes",
                    main_mask_col="is_main", k=10.0)
    c = add_eb_hierarchy(c, "ebh_player")
    c["logit_mid"] = logit(c["mid_yes"])
    c["has_model"] = c["model_p_yes"].notna().astype(float)
    c["logit_model"] = logit(c["model_p_yes"].fillna(c["mid_yes"]))
    c = add_alt_curve_features(c, ["_group"])
    c = add_model_ask_features(c)
    c = add_f3_availability(c)
    c = ensure_variant_cols(c)
    c["_dataset"] = "f3"
    return c


# ---------------------------------------------------------------------------
# walk-forward runner
# ---------------------------------------------------------------------------
BASE_F3 = ["logit_mid", "logit_model", "has_model"]
BASE_HIST = ["logit_mid"]
SS_COLS = ["ss_stat_rel_line", "ss_stat_trend_z", "ss_stat_innov", "ss_min_level", "ss_min_trend",
           "ss_min_vol", "ss_played_rate", "ss_starter_rate"]
EB_COLS = ["eb_entity_resid", "eb_entity_n", "eb_series_resid", "eb_series_n"]
MD_COLS = ["md_min_3v10", "md_starter_3v10", "md_gp_prior", "md_late_x_drift", "md_proj_minus_box_min"]
VARIANT_FEATS = {
    "USAGE_SHARE": ["iv4_share_level", "iv4_share_track", "iv4_share_innov", "iv4_min_share_level"],
    "WORKLOAD": ["iv4_load3", "iv4_load7", "iv4_load_ratio3", "iv4_load_ratio3_x_vol"],
    "PEER_RANK": ["iv4_peer_stat_line", "iv4_peer_min_trend", "iv4_peer_stat_track", "iv4_peer_stat_vol"],
    "EFF_REGRESSION": ["iv4_fg_hot", "iv4_3p_hot", "iv4_ts_hot", "iv4_shot_rate_track"],
}


def feature_applicable(train, test, cols, min_frac=0.05):
    tr = train[cols].apply(pd.to_numeric, errors="coerce")
    te = test[cols].apply(pd.to_numeric, errors="coerce")
    tr_cov = float((tr.notna().any(axis=1)).mean())
    te_cov = float((te.notna().any(axis=1)).mean())
    return (tr_cov >= min_frac and te_cov >= min_frac), tr_cov, te_cov


def run_wf_hist(df, dataset_name):
    out_parts = []
    audits = []
    markets = sorted(df["market"].astype(str).unique())
    for mkt in markets:
        m = df[df["market"] == mkt].copy()
        seasons = sorted(m["season_label"].unique())
        # test full seasons 2024-25, 2025-26; 2026-27 partial for NHL if present
        test_seasons = [s for s in ["2024-25", "2025-26", "2026-27"] if s in seasons]
        for ts in test_seasons:
            tr = m[m["season_label"] < ts].copy()
            te = m[m["season_label"] == ts].copy()
            if len(tr) < 200 or len(te) < 50:
                continue
            partial = (ts == "2026-27")
            overlap = len(set(tr["gid"].astype(str)) & set(te["gid"].astype(str)))
            audits.append({"dataset": dataset_name, "market": mkt, "test_season": ts,
                           "n_train": int(len(tr)), "n_test": int(len(te)),
                           "train_dates": [str(tr["date"].min()), str(tr["date"].max())],
                           "test_dates": [str(te["date"].min()), str(te["date"].max())],
                           "game_overlap": int(overlap), "partial": bool(partial)})
            # base model
            _, pbase = prep_fit_apply(tr, te, BASE_HIST, [], y_col="y_yes", l2=2.0)
            te_out = te[["date", "gid", "market", "series", "line_role", "line", "y_yes",
                         "mid_yes", "ask_yes", "ask_no", "model_p_yes", "season_label"]].copy()
            te_out["p_base"] = pbase
            te_out["fold"] = ts
            te_out["partial"] = partial
            for vname, feats in VARIANT_FEATS.items():
                
                ok, trc, tec = feature_applicable(tr, te, feats)
                if not ok:
                    continue
                feats = [f for f in feats if float(tr[f].notna().mean()) >= 0.02 and float(te[f].notna().mean()) >= 0.02]
                if not feats:
                    continue
                _, pv = prep_fit_apply(tr, te, BASE_HIST, feats, y_col="y_yes", l2=2.0)
                te_out[f"p_{vname}"] = pv
            out_parts.append(te_out)
    return (pd.concat(out_parts, ignore_index=True) if out_parts else pd.DataFrame()), audits


def run_wf_f3(df):
    # pre-registered canonical Design B folds, capped to <= 2026-12-26
    folds = [
        (1, "2026-12-03", "2026-12-06", "2026-12-07", "2026-12-13"),
        (2, "2026-12-03", "2026-12-13", "2026-12-14", "2026-12-19"),
        (3, "2026-12-03", "2026-12-19", "2026-12-21", "2026-12-26"),
    ]
    out_parts = []
    audits = []
    series_all = sorted(df["series"].astype(str).unique())
    for ser in series_all:
        m = df[df["series"] == ser].copy()
        if len(m) < 300:
            continue
        for fold, tr_start, tr_end, te_start, te_end in folds:
            tr = m[(m["date"] >= tr_start) & (m["date"] <= tr_end)].copy()
            te = m[(m["date"] >= te_start) & (m["date"] <= te_end)].copy()
            if len(tr) < 100 or len(te) < 50:
                continue
            overlap = len(set(tr["gid"].astype(str)) & set(te["gid"].astype(str)))
            audits.append({"dataset": "f3", "series": ser, "fold": fold,
                           "train_range": [str(tr["date"].min()), str(tr["date"].max())],
                           "test_range": [str(te["date"].min()), str(te["date"].max())],
                           "n_train": int(len(tr)), "n_test": int(len(te)),
                           "game_overlap": int(overlap),
                           "train_games": int(tr["gid"].nunique()), "test_games": int(te["gid"].nunique())})
            _, pbase = prep_fit_apply(tr, te, BASE_F3, [], y_col="y_yes", l2=2.0)
            te_out = te[["date", "gid", "sport", "series", "ticker", "line_role", "line", "y_yes",
                         "mid_yes", "ask_yes", "ask_no", "model_p_yes", "has_model", "fold" if False else "series"]].copy()
            te_out = te_out.drop(columns=["series"])
            te_out["series"] = ser
            te_out["p_base"] = pbase
            te_out["fold"] = fold
            for vname, feats in VARIANT_FEATS.items():
                
                ok, trc, tec = feature_applicable(tr, te, feats)
                if not ok:
                    continue
                feats = [f for f in feats if float(tr[f].notna().mean()) >= 0.02 and float(te[f].notna().mean()) >= 0.02]
                if not feats:
                    continue
                _, pv = prep_fit_apply(tr, te, BASE_F3, feats, y_col="y_yes", l2=2.0)
                te_out[f"p_{vname}"] = pv
            out_parts.append(te_out)
    return (pd.concat(out_parts, ignore_index=True) if out_parts else pd.DataFrame()), audits


# ---------------------------------------------------------------------------
# evaluate all cells
# ---------------------------------------------------------------------------
SUBSETS = [("all_yes", "all", "yes"), ("main_yes", "main", "yes"), ("main_no", "main", "no"),
           ("near_miss_yes", "near_miss", "yes"), ("near_miss_no", "near_miss", "no")]


def evaluate_dataset(name, oof, is_f3=False, extra_groups=None):
    cells = []
    roi_cells = []
    cal_summary = []
    variants = [c[2:] for c in oof.columns if c.startswith("p_") and c != "p_base"]
    rowsets = [("ALL", oof)]
    if extra_groups:
        for g in extra_groups:
            rowsets.append((g, oof[oof["series"] == g].copy()))
    seed_counter = 0
    for gname, sub_all in rowsets:
        if len(sub_all) < 50:
            continue
        for vname in variants:
            pcol = f"p_{vname}"
            for subset_name, role, side in SUBSETS:
                if role == "all":
                    sub = sub_all
                else:
                    sub = sub_all[sub_all["line_role"] == role]
                if len(sub) < 50:
                    continue
                y = sub["y_yes"].to_numpy(float)
                mid = sub["mid_yes"].to_numpy(float)
                p_c = sub[pcol].to_numpy(float)
                p_b = sub["p_base"].to_numpy(float)
                p_s = sub["model_p_yes"].to_numpy(float) if "model_p_yes" in sub.columns else np.full(len(sub), np.nan)
                ask_yes = sub["ask_yes"].to_numpy(float)
                ask_no = sub["ask_no"].to_numpy(float)
                if side == "no":
                    y = 1.0 - y; mid = 1.0 - mid; p_c = 1.0 - p_c; p_b = 1.0 - p_b
                    p_s = 1.0 - p_s; ask = ask_no
                else:
                    ask = ask_yes
                ok = np.isfinite(y) & np.isfinite(p_c) & np.isfinite(p_b) & np.isfinite(mid) & np.isfinite(ask)
                if ok.sum() < 50:
                    continue
                yy = y[ok]; pc = p_c[ok]; pb = p_b[ok]; pm = mid[ok]; ps = p_s[ok]; a = ask[ok]
                gid = sub["gid"].astype(str).to_numpy()[ok]
                date = sub["date"].astype(str).to_numpy()[ok]
                for metric in ["brier", "logloss"]:
                    seed_counter += 1
                    # primary candidate vs fitted base calibration
                    r = paired_delta(pc, pb, yy, gid, date, metric, seed=seed_counter * 10)
                    cells.append({"study": "FBQ-FS-20261229-1819-0138", "family": "ml_feature_models",
                                  "group": gname, "variant": vname, "subset": subset_name,
                                  "metric": metric, "baseline": "base_fit", **r})
                    seed_counter += 1
                    r2 = paired_delta(pc, pm, yy, gid, date, metric, seed=seed_counter * 10)
                    cells.append({"study": "FBQ-FS-20261229-1819-0138", "family": "ml_feature_models",
                                  "group": gname, "variant": vname, "subset": subset_name,
                                  "metric": metric, "baseline": "market_raw", **r2})
                    if is_f3 and np.isfinite(ps).sum() >= 50:
                        okm = np.isfinite(ps)
                        if okm.sum() >= 50:
                            seed_counter += 1
                            r3 = paired_delta(pc[okm], ps[okm], yy[okm], gid[okm], date[okm], metric, seed=seed_counter * 10)
                            cells.append({"study": "FBQ-FS-20261229-1819-0138", "family": "ml_feature_models",
                                          "group": gname, "variant": vname, "subset": subset_name,
                                          "metric": metric, "baseline": "served_model", **r3})
                # calibration summary (main_yes and near_miss_yes only)
                if subset_name in ("all_yes", "main_yes", "near_miss_yes"):
                    pcc = np.clip(pc, 1e-6, 1 - 1e-6)
                    pbb = np.clip(pb, 1e-6, 1 - 1e-6)
                    pmm = np.clip(pm, 1e-6, 1 - 1e-6)
                    ece, bins = ece_bins(pcc, yy)
                    brier_c = float(np.mean((pcc - yy) ** 2))
                    ll_c = float(-np.mean(yy * np.log(pcc) + (1 - yy) * np.log(1 - pcc)))
                    brier_b = float(np.mean((pbb - yy) ** 2))
                    ll_b = float(-np.mean(yy * np.log(pbb) + (1 - yy) * np.log(1 - pbb)))
                    brier_m = float(np.mean((pmm - yy) ** 2))
                    ll_m = float(-np.mean(yy * np.log(pmm) + (1 - yy) * np.log(1 - pmm)))
                    cal_summary.append({
                        "dataset": name, "group": gname, "variant": vname, "subset": subset_name,
                        "n": int(len(yy)), "dates": int(pd.Series(date).nunique()), "games": int(pd.Series(gid).nunique()),
                        "variant_brier": brier_c, "variant_logloss": ll_c,
                        "base_brier": brier_b, "base_logloss": ll_b,
                        "market_brier": brier_m, "market_logloss": ll_m,
                        "variant_ece_10bin": ece, "calibration_bins": bins,
                    })
                # ROI cells (bet side if p_side > ask + fee); 4 subsets excluding all_yes? include all too
                if subset_name in ("main_yes", "main_no", "near_miss_yes", "near_miss_no"):
                    seed_counter += 1
                    rc = roi_cell(yy, a, pc, gid, date,
                                  label=f"{name}|{gname}|{vname}|{subset_name}",
                                  seed=seed_counter * 10)
                    if rc is not None:
                        roi_cells.append({
                            "study": "FBQ-FS-20261229-1819-0138", "family": "ml_feature_models",
                            "group": gname, "variant": vname, "subset": subset_name,
                            "metric": "roi_pct", **rc,
                        })
    return cells, roi_cells, cal_summary


def main():
    print("[bench] loading inputs", flush=True)
    d_nba = build_hist_nba()
    print("hist_nba rows", len(d_nba), "markets", d_nba.market.value_counts().to_dict(), flush=True)
    d_nhl = build_hist_nhl()
    print("hist_nhl rows", len(d_nhl), "markets", d_nhl.market.value_counts().to_dict(), flush=True)
    d_f3 = build_f3()
    print("f3 contracts", len(d_f3), "series", d_f3.series.value_counts().to_dict(),
          "dates", d_f3.date.nunique(), "line_roles", d_f3.line_role.value_counts().to_dict(), flush=True)
    d_nba = add_v3_variant_features(d_nba)
    d_nhl = add_v3_variant_features(d_nhl)
    d_f3 = add_v3_variant_features(d_f3)
    d_nba = add_v4_variant_features(d_nba)
    d_nhl = add_v4_variant_features(d_nhl)
    d_f3 = add_v4_variant_features(d_f3)

    # feature coverage audits
    feat_cov = {}
    for nm, d in [("hist_nba", d_nba), ("hist_nhl", d_nhl), ("f3", d_f3)]:
        cols = ALL_VARIANT_COLS
        feat_cov[nm] = {c: float(pd.to_numeric(d[c], errors="coerce").notna().mean()) for c in cols if c in d.columns}
    et_check = float(d_f3["et_check"].mean()) if "et_check" in d_f3.columns else None

    # walk-forward
    print("[bench] hist_nba WF", flush=True)
    oof_nba, audit_nba = run_wf_hist(d_nba, "hist_nba")
    print("  oof", oof_nba.shape, flush=True)
    print("[bench] hist_nhl WF", flush=True)
    oof_nhl, audit_nhl = run_wf_hist(d_nhl, "hist_nhl")
    print("  oof", oof_nhl.shape, flush=True)
    print("[bench] f3 WF", flush=True)
    oof_f3, audit_f3 = run_wf_f3(d_f3)
    print("  oof", oof_f3.shape, "dates", oof_f3.date.nunique() if len(oof_f3) else 0, flush=True)

    # add date/group helper columns already present; save OOS predictions for frozen evaluator
    for nm, oof in [("hist_nba", oof_nba), ("hist_nhl", oof_nhl), ("f3", oof_f3)]:
        if len(oof):
            oof.to_parquet(OUT / f"oof_{nm}.parquet", index=False)
            print("  saved oof", nm, oof.shape, flush=True)

    # lineage / leakage audits
    leakage = {
        "cutoff": CUTOFF,
        "max_date_hist_nba": str(d_nba["date"].max()), "max_date_hist_nhl": str(d_nhl["date"].max()),
        "max_date_f3": str(d_f3["date"].max()),
        "f3_et_date_match_from_game_start_utc": round(et_check, 6) if et_check is not None else None,
        "f3_dates": sorted(d_f3["date"].unique().tolist()),
        "f3_panel_legs_side": int(len(pd.read_parquet(find_file("f3_compact.parquet")))),
        "f3_contracts": int(len(d_f3)),
        "split_game_overlap_hist_nba": [a["game_overlap"] for a in audit_nba],
        "split_game_overlap_hist_nhl": [a["game_overlap"] for a in audit_nhl],
        "split_game_overlap_f3": [a["game_overlap"] for a in audit_f3],
        "feature_construction": "stage-7 (v4) features use strictly prior-only inputs, namely: player share of team primary stat and team minutes computed from prior box games (slow level, fast-slow track, prior standardized innovation); calendar-window workload (prior minutes summed over prior 3/7 days divided by window, ratio to long-run minutes level, ratio x prior minutes volatility); cross-sectional peer percentile ranks within (date, series) of prior-only stat-vs-line, minutes-trend, stat-track and stat-vol features (no outcomes used); shooting-efficiency regression-to-mean (recent-5 minus long-run FG%, 3P% and true-shooting%, plus prior shot-rate track) from strictly prior NBA box games; all sequences shifted to exclude current game; no same-game/current outcome used",
    }

    print("[bench] evaluating cells", flush=True)
    # evaluate pooled and per series/market groups
    c1, r1, cal1 = evaluate_dataset("hist_nba", oof_nba, is_f3=False,
                                    extra_groups=sorted(oof_nba["market"].unique().tolist()) if len(oof_nba) else [])
    c2, r2, cal2 = evaluate_dataset("hist_nhl", oof_nhl, is_f3=False,
                                    extra_groups=sorted(oof_nhl["market"].unique().tolist()) if len(oof_nhl) else [])
    c3, r3, cal3 = evaluate_dataset("f3", oof_f3, is_f3=True,
                                    extra_groups=sorted(oof_f3["series"].unique().tolist()) if len(oof_f3) else [])
    cells = c1 + c2 + c3
    roi_cells = r1 + r2 + r3
    cal_summary = cal1 + cal2 + cal3

    # multiple testing across all formal cells (calibration p + ROI p)
    pv = [c.get("p_value") for c in cells] + [r.get("p_value") for r in roi_cells]
    q_bh = bh(pv); q_holm = holm(pv)
    k = 0
    for c in cells:
        c["q_bh_global"] = float(q_bh[k]) if np.isfinite(q_bh[k]) else None
        c["p_holm_global"] = float(q_holm[k]) if np.isfinite(q_holm[k]) else None
        k += 1
    for r in roi_cells:
        r["q_bh_global"] = float(q_bh[k]) if np.isfinite(q_bh[k]) else None
        r["p_holm_global"] = float(q_holm[k]) if np.isfinite(q_holm[k]) else None
        k += 1

    # survivor counts (beneficial calibration: estimate<0, CI uppers<0 both, BH & Holm <=.05)
    def cal_survivor(c):
        return (c.get("estimate") is not None and c["estimate"] < 0 and
                c.get("ci_game_hi") is not None and c["ci_game_hi"] < 0 and
                c.get("ci_date_hi") is not None and c["ci_date_hi"] < 0 and
                c.get("q_bh_global") is not None and c["q_bh_global"] <= 0.05 and
                c.get("p_holm_global") is not None and c["p_holm_global"] <= 0.05)
    def roi_survivor(r):
        return (r.get("roi_pct") is not None and r["roi_pct"] > 0 and
                r.get("roi_ci_game_lo") is not None and r["roi_ci_game_lo"] > 0 and
                r.get("roi_ci_date_lo") is not None and r["roi_ci_date_lo"] > 0 and
                r.get("q_bh_global") is not None and r["q_bh_global"] <= 0.05 and
                r.get("p_holm_global") is not None and r["p_holm_global"] <= 0.05)
    n_cal_sig = sum(1 for c in cells if cal_survivor(c))
    n_roi_sig = sum(1 for r in roi_cells if roi_survivor(r))
    min_q = min([x for x in pv if x is not None and np.isfinite(x)], default=None)

    result = {
        "study": "FBQ-FS-20261229-1819-0138", "family": "ml_feature_models",
        "generated_utc": pd.Timestamp.utcnow().isoformat(),
        "n_cells": len(cells), "n_roi_cells": len(roi_cells),
        "n_bh_holm_cal_survivors": int(n_cal_sig), "n_bh_holm_roi_survivors": int(n_roi_sig),
        "min_q_bh_global": sanitize(min_q),
        "feature_coverage": feat_cov,
        "leakage_checks": leakage,
        "split_audits": {"hist_nba": audit_nba, "hist_nhl": audit_nhl, "f3": audit_f3},
        "calibration_summary": cal_summary,
        "cells": cells,
        "roi_cells": roi_cells,
        "notes": {
            "variants": list(VARIANT_FEATS.keys()), "run": "v4_refill_stage7",
            "subsets": [s[0] for s in SUBSETS],
            "roi_rule": "bet side if p_model > ask + exact taker fee; flat 1-contract mean ROI; historical asks are real-vig consensus asks (Kalshi fee sensitivity), F3 asks are real Kalshi asks",
            "bootstrap_B": B_BOOT,
            "seed": SEED,
        },
    }
    (OUT / "bench_results.json").write_text(json.dumps(sanitize(result), indent=2, allow_nan=False))
    # compact ledgers CSV
    pd.DataFrame(cells).to_csv(OUT / "multiple_testing_ledger_calibration.csv", index=False)
    pd.DataFrame(roi_cells).to_csv(OUT / "multiple_testing_ledger_roi.csv", index=False)
    pd.DataFrame(cal_summary).drop(columns=["calibration_bins"]).to_csv(OUT / "calibration_summary.csv", index=False)
    print("[bench] done cells", len(cells), "roi", len(roi_cells),
          "cal_survivors", n_cal_sig, "roi_survivors", n_roi_sig, flush=True)


if __name__ == "__main__":
    main()
