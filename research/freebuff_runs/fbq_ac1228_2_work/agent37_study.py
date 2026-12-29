#!/usr/bin/env python3
"""FBQ-AC1228-2: Opponent top-2 rebounder OUT/limited REB tail shock (research only).

Offloaded to Agent37 Tier 2. Strictly read-only compact parquet inputs from
AGENT37_INPUT_DIR; writes JSON/CSV summaries to AGENT37_OUTPUT_DIR.

Design
------
* Strictly pre-quote causal features (shift(1) + rolling prior games).
* Opponent top-2 rebounders ranked by prior-10 REB average strictly before game.
* Injury status must have report_ts < quote_ts (F3) or < tip-60m (F1/F2), 48h fresh.
* Multi-season walk-forward F1 (train 23-24 -> test 24-25), F2 (train 23-25 -> test 25-26),
  zero-refit F3 (real Kalshi Dec-2026 asks, ET slate dates, 15+ dates, 23k+ all-stat legs).
* No translated_main_fair ROI; F1/F2 use real-vig consensus_main only.
* Exact Kalshi taker ceil fee ceil(7*p*(1-p))/100.
* Models: NB2 count MLE + LightGBM / XGBoost / CatBoost, vs dual baseline B1
  (pregame model without injury features) and Kalshi/consensus mid.
* Game/date-clustered B=2000 bootstrap 95% CI, BH adjustment across all looks.
"""
import bisect
import json
import math
import os
import time
from datetime import datetime

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import gammaln
from scipy.stats import norm

import lightgbm as lgb
import xgboost as xgb
from catboost import CatBoostClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score

T0 = time.time()
IN = os.environ.get("AGENT37_INPUT_DIR", "/workspace/master-betting/research/freebuff_runs/fbq_ac1228_2_work/inputs")
IN = IN if os.path.exists(os.path.join(IN, "box_et.parquet")) else os.path.join(IN, "inputs")
OUT = os.environ.get("AGENT37_OUTPUT_DIR", "/workspace/master-betting/research/freebuff_runs/fbq_ac1228_2_work/outputs")
SEED = 12282026
B = 2000
ET_STRONG = {"Out", "Doubtful"}
ET_LIMITED = {"Out", "Doubtful", "Questionable", "Day-To-Day", "Probable"}
FEE_RATE = 0.07
RUNG_BINS = [(-1.0, 5.5, "LOW<=5.5"), (5.5, 9.5, "MID7.5-9.5"), (9.5, 99.0, "HIGH>=11.5")]
PRICE_BINS = [(0.0, 0.10, "<10c"), (0.10, 0.25, "10-24c"), (0.25, 0.50, "25-49c"),
              (0.50, 0.75, "50-74c"), (0.75, 0.90, "75-89c"), (0.90, 1.01, ">=90c")]


def log(m):
    print(f"[{time.time()-T0:6.1f}s] {m}", flush=True)


def fee_ceil(p, rate=FEE_RATE):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank, idx in enumerate(order[::-1]):
        k = n - rank
        prev = min(prev, p[idx] * n / k)
        q[idx] = prev
    return np.clip(q, 0.0, 1.0)


def boot_stats(y, ask, cost, mask, clusters, B=B, seed=SEED):
    """Cluster bootstrap for hit rate, mean ask and fee-adjusted ROI (returns point + 95% CI + p)."""
    y = np.asarray(y, dtype=float)[mask]
    ask = np.asarray(ask, dtype=float)[mask]
    cost = np.asarray(cost, dtype=float)[mask]
    cl = np.asarray(clusters)[mask]
    n = len(y)
    if n == 0:
        return dict(n=0, hit_rate=None, mean_ask=None, roi=None, ci_hit=[None, None],
                    ci_roi=[None, None], p_roi=None, p_hitdiff=None, n_dates=None)
    uniq, inv = np.unique(cl, return_inverse=True)
    nc = len(uniq)
    cnt = np.bincount(inv, minlength=nc)
    sum_y = np.bincount(inv, weights=y, minlength=nc)
    sum_ask = np.bincount(inv, weights=ask, minlength=nc)
    sum_cost = np.bincount(inv, weights=cost, minlength=nc)
    rng = np.random.default_rng(seed)
    hits = np.empty(B)
    rois = np.empty(B)
    for b in range(B):
        pick = rng.integers(0, nc, size=nc)
        nn = cnt[pick].sum()
        if nn == 0:
            hits[b] = np.nan
            rois[b] = np.nan
            continue
        sy = sum_y[pick].sum()
        sa = sum_ask[pick].sum()
        sc = sum_cost[pick].sum()
        hits[b] = sy / nn
        rois[b] = (sy - sc) / sa if sa > 0 else np.nan
    hits = hits[np.isfinite(hits)]
    rois = rois[np.isfinite(rois)]
    point_hit = float(y.mean())
    point_ask = float(ask.mean())
    point_roi = float((y - cost).sum() / ask.sum())
    ci_hit = [float(np.quantile(hits, 0.025)), float(np.quantile(hits, 0.975))] if len(hits) > 10 else [None, None]
    ci_roi = [float(np.quantile(rois, 0.025)), float(np.quantile(rois, 0.975))] if len(rois) > 10 else [None, None]
    p_roi = float(2.0 * min((rois <= 0).mean(), (rois >= 0).mean())) if len(rois) > 10 else None
    return dict(n=n, n_dates=int(pd.Series(cl).nunique()), hit_rate=point_hit, mean_ask=point_ask,
                roi=point_roi, ci_hit=ci_hit, ci_roi=ci_roi, p_roi=p_roi)


def boot_diff(y, ask, cost, m1, m0, clusters, B=B, seed=SEED):
    """Cluster bootstrap difference in hit rate and ROI between two masks."""
    y = np.asarray(y, dtype=float)
    ask = np.asarray(ask, dtype=float)
    cost = np.asarray(cost, dtype=float)
    cl = np.asarray(clusters)
    m1 = np.asarray(m1, dtype=bool)
    m0 = np.asarray(m0, dtype=bool)
    if m1.sum() < 5 or m0.sum() < 5:
        return dict(diff_hit=None, ci_hit=[None, None], p_hit=None,
                    diff_roi=None, ci_roi=[None, None], p_roi=None)
    def agg(mask, pick, uniq, inv):
        mm = mask[pick] if False else mask
        # cluster sampling on subset
        return None

    def prep(mask):
        yy, aa, cc, ll = y[mask], ask[mask], cost[mask], cl[mask]
        u, iv = np.unique(ll, return_inverse=True)
        nc = len(u)
        return (np.bincount(iv, minlength=nc), np.bincount(iv, weights=yy, minlength=nc),
                np.bincount(iv, weights=aa, minlength=nc), np.bincount(iv, weights=cc, minlength=nc), nc)
    c1, sy1, sa1, sc1, n1 = prep(m1)
    c0, sy0, sa0, sc0, n0 = prep(m0)
    rng = np.random.default_rng(seed)
    dh = np.empty(B)
    dr = np.empty(B)
    for b in range(B):
        p1 = rng.integers(0, n1, size=n1)
        p0 = rng.integers(0, n0, size=n0)
        n_1, n_0 = c1[p1].sum(), c0[p0].sum()
        if n_1 == 0 or n_0 == 0:
            dh[b] = np.nan
            dr[b] = np.nan
            continue
        r1 = (sy1[p1].sum() - sc1[p1].sum()) / max(sa1[p1].sum(), 1e-9)
        r0 = (sy0[p0].sum() - sc0[p0].sum()) / max(sa0[p0].sum(), 1e-9)
        dh[b] = sy1[p1].sum() / n_1 - sy0[p0].sum() / n_0
        dr[b] = r1 - r0
    dh = dh[np.isfinite(dh)]
    dr = dr[np.isfinite(dr)]
    d_hit = float(y[m1].mean() - y[m0].mean())
    r1p = float((y[m1] - cost[m1]).sum() / ask[m1].sum())
    r0p = float((y[m0] - cost[m0]).sum() / ask[m0].sum())
    return dict(
        diff_hit=d_hit, ci_hit=[float(np.quantile(dh, 0.025)), float(np.quantile(dh, 0.975))] if len(dh) > 10 else [None, None],
        p_hit=float(2.0 * min((dh <= 0).mean(), (dh >= 0).mean())) if len(dh) > 10 else None,
        diff_roi=r1p - r0p,
        ci_roi=[float(np.quantile(dr, 0.025)), float(np.quantile(dr, 0.975))] if len(dr) > 10 else [None, None],
        p_roi=float(2.0 * min((dr <= 0).mean(), (dr >= 0).mean())) if len(dr) > 10 else None,
    )


def ece(p, y, bins=10):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    if len(p) == 0:
        return None
    edges = np.linspace(0, 1, bins + 1)
    out = 0.0
    for i in range(bins):
        m = (p >= edges[i]) & (p <= edges[i+1] if i == bins - 1 else p < edges[i+1])
        if m.any():
            out += m.mean() * abs(y[m].mean() - p[m].mean())
    return float(out)


# ----------------------------------------------------------------- causal box
def build_causal_box():
    b = pd.read_parquet(os.path.join(IN, "box_et.parquet"))
    b["date_num"] = pd.to_datetime(b["date_et"]).map(pd.Timestamp.toordinal)
    b = b.sort_values(["pid", "date_num", "gid"]).reset_index(drop=True)
    g = b.groupby("pid", sort=False)
    for c in ["reb", "min", "pts", "fga", "fta", "oreb", "dreb", "pf", "ast", "tov"]:
        s = g[c].shift(1)
        b["pr_" + c + "_10"] = s.groupby(b["pid"], sort=False).transform(lambda x: x.rolling(10, min_periods=3).mean())
        b["pr_" + c + "_5"] = s.groupby(b["pid"], sort=False).transform(lambda x: x.rolling(5, min_periods=2).mean())
    b["pr_reb_sd_10"] = g["reb"].shift(1).groupby(b["pid"], sort=False).transform(lambda x: x.rolling(10, min_periods=3).std())
    b["pr_min_sd_10"] = g["min"].shift(1).groupby(b["pid"], sort=False).transform(lambda x: x.rolling(10, min_periods=3).std())
    b["pr_games"] = g.cumcount()
    b["rest_days"] = b["date_num"] - g["date_num"].shift(1)
    b["pr_reb_10"] = b["pr_reb_10"].fillna(0.0)
    b["pr_reb_5"] = b["pr_reb_5"].fillna(0.0)
    b["pr_min_10"] = b["pr_min_10"].fillna(0.0)
    b["pr_fga_10"] = b["pr_fga_10"].fillna(0.0)
    b["pr_oreb_10"] = b["pr_oreb_10"].fillna(0.0)
    b["pr_dreb_10"] = b["pr_dreb_10"].fillna(0.0)
    b["pr_pf_10"] = b["pr_pf_10"].fillna(0.0)
    b["pr_pts_10"] = b["pr_pts_10"].fillna(0.0)
    b["pr_reb_sd_10"] = b["pr_reb_sd_10"].fillna(0.0)
    b["pr_min_sd_10"] = b["pr_min_sd_10"].fillna(0.0)
    b["rest_days"] = b["rest_days"].fillna(7.0).clip(0, 14)

    # Team-level prior expected REB (strictly prior games)
    tp = b[b["pr_games"] >= 3].groupby(["date_et", "team"], sort=False)["pr_reb_10"].sum().to_dict()
    b["team_reb_prior"] = [tp.get((d, t), 0.0) for d, t in zip(b["date_et"], b["team"])]

    # Opponent top-2 rebounders by prior-10 REB average, strictly pregame
    elig = b[(b["pr_games"] >= 3) & (b["pr_reb_10"] > 0)]
    top2 = {}
    for (d, t), sub in elig.groupby(["date_et", "team"], sort=False):
        sub = sub.sort_values(["pr_reb_10", "pr_reb_5", "pid"], ascending=[False, False, True])
        recs = [(str(r.pid), float(r.pr_reb_10), str(r.nk), str(r.posg)) for r in sub.head(2).itertuples(index=False)]
        top2[(d, t)] = recs
    log(f"causal box {b.shape}, top2 team-games={len(top2)}")
    return b, top2


# ---------------------------------------------------------- injury lookup
class InjuryLookup:
    def __init__(self):
        d = pd.read_parquet(os.path.join(IN, "injuries_et.parquet"))
        d["ts"] = pd.to_datetime(d["report_ts"], utc=True)
        d = d.sort_values("ts")
        self.map = {}
        for r in d.itertuples(index=False):
            k = (str(r.game_date), str(r.team), str(r.pid))
            self.map.setdefault(k, []).append((r.ts.toordinal() * 86400 + r.ts.hour * 3600 + r.ts.minute * 60 + r.ts.second + r.ts.microsecond / 1e6,
                                               str(r.status)))
        log(f"injury lookup keys={len(self.map)}")

    @staticmethod
    def to_sec(ts):
        x = pd.Timestamp(ts)
        if x.tzinfo is None:
            x = x.tz_localize("UTC")
        return x.toordinal() * 86400 + x.hour * 3600 + x.minute * 60 + x.second + x.microsecond / 1e6

    def latest(self, gdate, team, pid, quote_sec, fresh_sec=48 * 3600):
        arr = self.map.get((str(gdate), str(team), str(pid)))
        if not arr:
            return None
        i = bisect.bisect_left(arr, (quote_sec, "zzzz")) - 1
        if i < 0:
            return None
        ts, st = arr[i]
        if ts < quote_sec - fresh_sec:
            return None
        return st


def attach_injury_features(df, inj, top2, quote_ts_col, gdate_col, team_col, opp_col, pid_col):
    """Strict pre-quote injury features for opponent top-2 rebounders + own status."""
    qsec = [InjuryLookup.to_sec(x) for x in df[quote_ts_col]]
    n_out = np.zeros(len(df), dtype=int)
    n_lim = np.zeros(len(df), dtype=int)
    vac_out = np.zeros(len(df), dtype=float)
    vac_lim = np.zeros(len(df), dtype=float)
    top2_sum = np.zeros(len(df), dtype=float)
    own_out = np.zeros(len(df), dtype=int)
    own_lim = np.zeros(len(df), dtype=int)
    t2_rank = np.full(len(df), -1, dtype=int)
    stale_cnt = 0
    report_min = []
    for i, (gd, tm, op, pid, qs) in enumerate(zip(df[gdate_col], df[team_col], df[opp_col], df[pid_col], qsec)):
        recs = top2.get((str(gd), str(op)), [])
        ssum = sum(r[1] for r in recs)
        top2_sum[i] = ssum
        for rank, (opid, reb10, onn, opos) in enumerate(recs):
            st = inj.latest(gd, op, opid, qs)
            if st is not None:
                report_min.append(qs - InjuryLookup.to_sec(pd.Timestamp(gd + "T00:00:00+00:00")))
                if st in ET_STRONG:
                    n_out[i] += 1
                    vac_out[i] += reb10
                if st in ET_LIMITED:
                    n_lim[i] += 1
                    vac_lim[i] += reb10
                if pid == opid:
                    t2_rank[i] = rank + 1
        st_own = inj.latest(gd, tm, pid, qs)
        if st_own is not None:
            own_out[i] = int(st_own in ET_STRONG)
            own_lim[i] = int(st_own in ET_LIMITED)
    df = df.copy()
    df["opp_top2_n_out"] = n_out
    df["opp_top2_n_lim"] = n_lim
    df["opp_vac_reb_out"] = vac_out
    df["opp_vac_reb_lim"] = vac_lim
    df["opp_top2_reb_sum"] = top2_sum
    df["opp_vac_share_out"] = vac_out / np.maximum(top2_sum, 1e-6)
    df["own_out"] = own_out
    df["own_lim"] = own_lim
    df["is_opp_top2"] = (t2_rank > 0).astype(int)
    df["T1_out"] = (n_out >= 1).astype(int)
    df["T2_lim"] = (n_lim >= 1).astype(int)
    df["T3_two_out"] = (n_out == 2).astype(int)
    return df


def build_feature_frame(legs, box, inj, top2, quote_ts_col, gdate_col, team_col, opp_col, pid_col):
    cols = ["pr_reb_10", "pr_reb_5", "pr_reb_sd_10", "pr_min_10", "pr_min_sd_10",
            "pr_fga_10", "pr_oreb_10", "pr_dreb_10", "pr_pf_10", "pr_pts_10",
            "pr_games", "rest_days", "starter", "team_reb_prior"]
    bmap = box.set_index(["date_et", "nk"], drop=False)
    recs = []
    for r in legs.itertuples(index=False):
        key = (str(getattr(r, gdate_col)), str(getattr(r, "pn", "")))
        if key in bmap.index:
            br = bmap.loc[key]
            if isinstance(br, pd.DataFrame):
                br = br.iloc[0]
            recs.append((float(br.pr_reb_10), float(br.pr_reb_5), float(br.pr_reb_sd_10),
                         float(br.pr_min_10), float(br.pr_min_sd_10), float(br.pr_fga_10),
                         float(br.pr_oreb_10), float(br.pr_dreb_10), float(br.pr_pf_10),
                         float(br.pr_pts_10), float(br.pr_games), float(br.rest_days),
                         float(br.starter), float(br.team_reb_prior), str(br.team), str(br.opp), str(br.pid)))
        else:
            recs.append((0.0,) * 14 + ("", "", ""))
    bx = pd.DataFrame(recs, columns=cols + ["_team", "_opp", "_pid"])
    out = pd.concat([legs.reset_index(drop=True), bx], axis=1)
    # use box-verified team/opp/pid when available; quote team as fallback
    for c, bc in [("team", "_team"), ("opp", "_opp"), ("pid", "_pid")]:
        base = out[c].astype(str) if c in out.columns else pd.Series("", index=out.index)
        out[c] = np.where(out[bc].astype(str) != "", out[bc], base)
    out["line_vs_pr"] = out["line"].astype(float) - out["pr_reb_10"]
    out["pr_reb_per_min"] = out["pr_reb_10"] / np.maximum(out["pr_min_10"], 1.0)
    out = attach_injury_features(out, inj, top2, quote_ts_col, gdate_col, "team", "opp", "pid")
    return out


def nb2_nll(params, X, y, offset=None):
    beta = params[:-1]
    log_alpha = params[-1]
    alpha = math.exp(np.clip(log_alpha, -8.0, 2.0))
    eta = X @ beta + (offset if offset is not None else 0.0)
    mu = np.exp(np.clip(eta, -4.0, 4.5))
    n = 1.0 / alpha
    p = n / (n + mu)
    ll = gammaln(y + n) - gammaln(n) - gammaln(y + 1.0) + n * np.log(p) + y * np.log(1.0 - p)
    return -float(ll.mean())


def fit_nb2(X, y):
    Xd = np.column_stack([np.ones(len(X)), X])
    p0 = np.zeros(Xd.shape[1])
    p0[0] = math.log(max(float(np.mean(y)), 0.5))
    p0[-1] = math.log(0.25)
    res = minimize(nb2_nll, p0, args=(Xd, y), method="L-BFGS-B",
                   options=dict(maxiter=250, ftol=1e-8))
    return res.x


def pred_nb2(params, X, line):
    beta = params[:-1]
    alpha = math.exp(np.clip(params[-1], -8.0, 2.0))
    Xd = np.column_stack([np.ones(len(X)), X])
    mu = np.exp(np.clip(Xd @ beta, -4.0, 4.5))
    n = 1.0 / alpha
    p = n / (n + mu)
    k = np.floor(np.asarray(line, dtype=float)).astype(int)
    from scipy.stats import nbinom
    return 1.0 - nbinom.cdf(k, n, p)


FEATS_ALL = ["line", "pr_reb_10", "pr_reb_5", "pr_reb_sd_10", "pr_min_10", "pr_min_sd_10",
             "pr_fga_10", "pr_oreb_10", "pr_dreb_10", "pr_pf_10", "pr_pts_10", "pr_games",
             "rest_days", "starter", "team_reb_prior", "line_vs_pr", "pr_reb_per_min",
             "opp_top2_reb_sum", "opp_top2_n_out", "opp_top2_n_lim", "opp_vac_reb_out",
             "opp_vac_reb_lim", "opp_vac_share_out", "own_out", "own_lim", "is_opp_top2"]
FEATS_B1 = ["line", "pr_reb_10", "pr_reb_5", "pr_reb_sd_10", "pr_min_10", "pr_min_sd_10",
            "pr_fga_10", "pr_oreb_10", "pr_dreb_10", "pr_pf_10", "pr_pts_10", "pr_games",
            "rest_days", "starter", "team_reb_prior", "line_vs_pr", "pr_reb_per_min",
            "opp_top2_reb_sum"]
FEATS_NB = ["pr_reb_10", "pr_min_10", "pr_reb_sd_10", "pr_fga_10", "pr_pf_10",
            "opp_vac_reb_out", "own_out", "opp_top2_n_out"]


def clean_X(df, cols):
    X = df[cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
    med = X.median()
    return X.fillna(med).fillna(0.0).to_numpy(float)


def fit_models(tr, te, ycol="y_over"):
    Xt = clean_X(tr, FEATS_ALL)
    Xe = clean_X(te, FEATS_ALL)
    ytr = tr[ycol].to_numpy(int)
    B1tr = clean_X(tr, FEATS_B1)
    B1e = clean_X(te, FEATS_B1)
    sc = LogisticRegression(C=0.5, max_iter=400)
    sc.fit(B1tr, ytr)
    p_b1 = sc.predict_proba(B1e)[:, 1]
    p_mkt = np.clip(te["mid"].to_numpy(float), 0.01, 0.99)

    # Platt-calibrated market baseline (B2-cal)
    z_tr = np.log(np.clip(tr["mid"].to_numpy(float), 0.01, 0.99) / (1 - np.clip(tr["mid"].to_numpy(float), 0.01, 0.99))).reshape(-1, 1)
    z_te = np.log(np.clip(te["mid"].to_numpy(float), 0.01, 0.99) / (1 - np.clip(te["mid"].to_numpy(float), 0.01, 0.99))).reshape(-1, 1)
    platt = LogisticRegression(C=10.0, max_iter=200).fit(z_tr, ytr)
    p_mkt_cal = platt.predict_proba(z_te)[:, 1]

    params = fit_nb2(clean_X(tr, FEATS_NB), tr["actual"].to_numpy(float))
    p_nb = np.clip(pred_nb2(params, clean_X(te, FEATS_NB), te["line"].to_numpy(float)), 0.005, 0.995)

    models = {
        "B1_pregame_no_injury": p_b1,
        "B2_market_mid": p_mkt,
        "B2_market_mid_platt": p_mkt_cal,
        "NB2_count": p_nb,
    }
    try:
        m = lgb.LGBMClassifier(n_estimators=260, learning_rate=0.03, num_leaves=15,
                               min_child_samples=60, subsample=0.85, colsample_bytree=0.8,
                               reg_lambda=3.0, random_state=SEED, n_jobs=4, verbose=-1)
        m.fit(Xt, ytr)
        models["LGBM"] = m.predict_proba(Xe)[:, 1]
    except Exception as e:
        log(f"LGBM fail: {e}")
    try:
        m = xgb.XGBClassifier(n_estimators=260, max_depth=4, learning_rate=0.03,
                              subsample=0.85, colsample_bytree=0.8, reg_lambda=3.0,
                              min_child_weight=20, random_state=SEED, n_jobs=4,
                              eval_metric="logloss", verbosity=0)
        m.fit(Xt, ytr)
        models["XGB"] = m.predict_proba(Xe)[:, 1]
    except Exception as e:
        log(f"XGB fail: {e}")
    try:
        m = CatBoostClassifier(iterations=300, depth=4, learning_rate=0.03, l2_leaf_reg=5.0,
                               random_seed=SEED, thread_count=4, verbose=False)
        m.fit(Xt, ytr)
        models["CatBoost"] = m.predict_proba(Xe)[:, 1]
    except Exception as e:
        log(f"CatBoost fail: {e}")
    if len(models) > 4:
        models["GBDT_ens"] = np.mean([models[k] for k in ("LGBM", "XGB", "CatBoost") if k in models], axis=0)
    return models, params


def eval_probs(y, models):
    y = np.asarray(y, int)
    out = {}
    for k, p in models.items():
        p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
        out[k] = dict(auc=float(roc_auc_score(y, p)) if len(np.unique(y)) > 1 else None,
                      brier=float(brier_score_loss(y, p)),
                      logloss=float(log_loss(y, p)), ece=ece(p, y))
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    box, top2 = build_causal_box()
    inj = InjuryLookup()
    tips = pd.read_parquet(os.path.join(IN, "tips.parquet"))
    tips_map = dict(zip(tips["game_date"].astype(str), tips["tip_utc"].astype(str)))
    f3 = pd.read_parquet(os.path.join(IN, "f3_reb_quotes.parquet"))
    game_start_map = dict(zip(f3["slate_date"].astype(str) + "|" + f3["game_key"].astype(str), f3["game_start_utc"].astype(str)))
    hist = pd.read_parquet(os.path.join(IN, "hist_reb_legs.parquet"))
    with open(os.path.join(IN, "f3_coverage.json")) as fh:
        coverage = json.load(fh)

    # --------------------------------------------------- F1/F2 historical panel
    h = hist.copy()
    h["date"] = h["date"].astype(str)
    h["pn"] = h["pn"].astype(str)
    h["side_u"] = h["side"].astype(str).str.upper()
    tip_proxy = []
    for d, gk in zip(h["date"], h["gid"].astype(str)):
        t = tips_map.get(d)
        if t is None:
            t = game_start_map.get(f"{d}|{gk}")
        if t is None:
            t = d + "T23:30:00+00:00"
        ts = pd.Timestamp(t)
        tip_proxy.append((ts - pd.Timedelta(minutes=60)).strftime("%Y-%m-%dT%H:%M:%S+00:00"))
    h["quote_proxy_utc"] = tip_proxy
    h = build_feature_frame(h, box, inj, top2, "quote_proxy_utc", "date", "team", "opp", "pid")
    h["mid"] = h["fair"].astype(float)
    h["y_over"] = h["hit"].astype(int)
    h["y"] = h["hit"].astype(int)
    h["cost"] = h["ask"].astype(float) + fee_ceil(h["ask"].astype(float))
    h["cl_gid"] = h["date"].astype(str) + "|" + h["gid"].astype(str)
    h["cl_date"] = h["date"].astype(str)
    h = h[h["pr_games"] >= 3].copy()
    log(f"historical panel: {h.shape}, treated T1={h['T1_out'].mean():.4f}, T2={h['T2_lim'].mean():.4f}")

    # --------------------------------------------------- F3 real Kalshi panel
    f = f3.copy()
    f["pn"] = f["pn"].astype(str)
    f = build_feature_frame(f, box, inj, top2, "quote_ts_utc", "slate_date", "team", "opp", "pid")
    f["y_over"] = np.where(f["side"] == "yes", f["y"], 1 - f["y"])
    f["is_yes"] = (f["side"] == "yes").astype(int)
    f["cost"] = f["ask"].astype(float) + fee_ceil(f["ask"].astype(float))
    f["cl_gid"] = f["slate_date"].astype(str) + "|" + f["game_key"].astype(str)
    f["cl_date"] = f["slate_date"].astype(str)
    f3p = f[f["pr_games"] >= 3].copy()
    log(f"F3 REB panel: {f3p.shape} / dates={f3p.cl_date.nunique()}, T1={f3p['T1_out'].mean():.4f}, "
        f"T2={f3p['T2_lim'].mean():.4f}, own_out={f3p['own_out'].mean():.4f}")

    # --------------------------------------------------- timestamp leakage check
    qsec = np.array([InjuryLookup.to_sec(x) for x in f3p["quote_ts_utc"]])
    stamped = 0
    for gd, op, nout in zip(f3p["slate_date"], f3p["opp"], f3p["opp_top2_n_out"]):
        if nout > 0:
            stamped += 1
    ts_check = dict(f3_treated_legs=int(stamped), quote_ts_min=str(f3p["quote_ts_utc"].min()),
                    quote_ts_max=str(f3p["quote_ts_utc"].max()), rule="report_ts < quote_ts_utc, 48h fresh")

    # --------------------------------------------------- empirical rung analysis
    looks = {}

    def add_look(name, frame, mask, label):
        d = boot_stats(frame["y"].to_numpy(), frame["ask"].to_numpy(), frame["cost"].to_numpy(),
                       mask.to_numpy() if hasattr(mask, "to_numpy") else np.asarray(mask),
                       frame["cl_gid"].to_numpy(), seed=SEED + len(looks) * 13)
        d["label"] = label
        d["look"] = name
        looks[name] = d
        return d

    def rung_of(s):
        for lo, hi, lb in RUNG_BINS:
            if lo < s <= hi:
                return lb
        return "OTHER"

    def price_of(s):
        for lo, hi, lb in PRICE_BINS:
            if lo <= s < hi:
                return lb
        return "OTHER"

    h["rung"] = h["line"].map(rung_of)
    h["price_band"] = h["ask"].map(price_of)
    f3p["rung"] = f3p["line"].map(rung_of)
    f3p["price_band"] = f3p["ask"].map(price_of)

    emp = {"F3_real_asks": {}, "F1F2_consensus_main": {}, "contrasts": {}}
    for split_name, frame in [("F3", f3p), ("F1F2", h)]:
        for trt_col in ["T1_out", "T2_lim", "T3_two_out"]:
            for side in (["YES", "NO"] if split_name == "F1F2" else ["yes", "no"]):
                sm = frame[frame["side_u" if split_name == "F1F2" else "side"] == side] if split_name == "F1F2" else frame[frame["side"] == side]
                for rung in [x[2] for x in RUNG_BINS]:
                    base = sm[sm["rung"] == rung]
                    t1 = base[base[trt_col] == 1]
                    t0 = base[base[trt_col] == 0]
                    if len(t1) >= 10 and len(t0) >= 10:
                        nm = f"{split_name}_{trt_col}_{side}_{rung}_TRT"
                        add_look(nm, base, base[trt_col] == 1, nm)
                        d = boot_diff(base["y"].to_numpy(), base["ask"].to_numpy(), base["cost"].to_numpy(),
                                      (base[trt_col] == 1).to_numpy(), (base[trt_col] == 0).to_numpy(),
                                      base["cl_gid"].to_numpy(), seed=SEED + len(looks) * 17)
                        d["n_trt"] = int(len(t1))
                        d["n_ctl"] = int(len(t0))
                        d["hit_trt"] = float(t1["y"].mean())
                        d["hit_ctl"] = float(t0["y"].mean())
                        d["ask_trt"] = float(t1["ask"].mean())
                        d["ask_ctl"] = float(t0["ask"].mean())
                        emp["contrasts"][nm] = d
        for pb in [x[2] for x in PRICE_BINS]:
            for side in (["yes", "no"]):
                sm = frame[frame["side"] == side] if split_name == "F3" else frame[frame["side_u"] == side.upper()]
                base = sm[sm["price_band"] == pb]
                if (base["T1_out"] == 1).sum() >= 10 and (base["T1_out"] == 0).sum() >= 10:
                    nm = f"{split_name}_T1_out_{side}_{pb}_TRT"
                    add_look(nm, base, base["T1_out"] == 1, nm)
                    d = boot_diff(base["y"].to_numpy(), base["ask"].to_numpy(), base["cost"].to_numpy(),
                                  (base["T1_out"] == 1).to_numpy(), (base["T1_out"] == 0).to_numpy(),
                                  base["cl_gid"].to_numpy(), seed=SEED + len(looks) * 19)
                    d["n_trt"] = int((base["T1_out"] == 1).sum())
                    d["n_ctl"] = int((base["T1_out"] == 0).sum())
                    d["hit_trt"] = float(base.loc[base["T1_out"] == 1, "y"].mean())
                    d["hit_ctl"] = float(base.loc[base["T1_out"] == 0, "y"].mean())
                    d["ask_trt"] = float(base.loc[base["T1_out"] == 1, "ask"].mean())
                    d["ask_ctl"] = float(base.loc[base["T1_out"] == 0, "ask"].mean())
                    emp["contrasts"][nm] = d

    # ---- Claxton-style extreme REB NO block test (primary registered looks)
    block_defs = {
        "EXTREME_NO_line9.5p_ask75p": (f3p["side"] == "no") & (f3p["line"] >= 9.5) & (f3p["ask"] >= 0.75),
        "EXTREME_NO_line9.5p_ask80p": (f3p["side"] == "no") & (f3p["line"] >= 9.5) & (f3p["ask"] >= 0.80),
        "EXTREME_NO_line11.5p_ask80p": (f3p["side"] == "no") & (f3p["line"] >= 11.5) & (f3p["ask"] >= 0.80),
        "EXTREME_NO_ask85p_all_lines": (f3p["side"] == "no") & (f3p["ask"] >= 0.85),
    }
    block = {}
    for bname, bmask in block_defs.items():
        sub = f3p[bmask]
        trt = sub[sub["T1_out"] == 1]
        ctl = sub[sub["T1_out"] == 0]
        entry = dict(n_total=int(len(sub)), n_trt=int(len(trt)), n_ctl=int(len(ctl)))
        if len(trt) >= 5 and len(ctl) >= 5:
            entry["trt"] = boot_stats(sub["y"].to_numpy(), sub["ask"].to_numpy(), sub["cost"].to_numpy(),
                                      (sub["T1_out"] == 1).to_numpy(), sub["cl_gid"].to_numpy(),
                                      seed=SEED + len(looks) * 23)
            entry["ctl"] = boot_stats(sub["y"].to_numpy(), sub["ask"].to_numpy(), sub["cost"].to_numpy(),
                                      (sub["T1_out"] == 0).to_numpy(), sub["cl_gid"].to_numpy(),
                                      seed=SEED + len(looks) * 23 + 7)
            entry["diff"] = boot_diff(sub["y"].to_numpy(), sub["ask"].to_numpy(), sub["cost"].to_numpy(),
                                      (sub["T1_out"] == 1).to_numpy(), (sub["T1_out"] == 0).to_numpy(),
                                      sub["cl_gid"].to_numpy(), seed=SEED + len(looks) * 29)
            add_look(bname + "_TRT_ROI", sub, sub["T1_out"] == 1, bname + " TRT")
            add_look(bname + "_CTL_ROI", sub, sub["T1_out"] == 0, bname + " CTL")
        else:
            entry["trt"] = boot_stats(sub["y"].to_numpy(), sub["ask"].to_numpy(), sub["cost"].to_numpy(),
                                      (sub["T1_out"] == 1).to_numpy(), sub["cl_gid"].to_numpy()) if len(trt) else dict(n=0)
            entry["ctl"] = boot_stats(sub["y"].to_numpy(), sub["ask"].to_numpy(), sub["cost"].to_numpy(),
                                      (sub["T1_out"] == 0).to_numpy(), sub["cl_gid"].to_numpy()) if len(ctl) else dict(n=0)
            entry["diff"] = {}
        # F1F2 parallel (consensus_main, NO side)
        hb = h[(h["side_u"] == "NO") & (h["line"] >= 9.5)]
        entry["hist_NO_line9.5p"] = dict(
            n_trt=int((hb["T1_out"] == 1).sum()), n_ctl=int((hb["T1_out"] == 0).sum()),
            hit_trt=float(hb.loc[hb["T1_out"] == 1, "y"].mean()) if (hb["T1_out"] == 1).any() else None,
            hit_ctl=float(hb.loc[hb["T1_out"] == 0, "y"].mean()) if (hb["T1_out"] == 0).any() else None,
            ask_trt=float(hb.loc[hb["T1_out"] == 1, "ask"].mean()) if (hb["T1_out"] == 1).any() else None,
            ask_ctl=float(hb.loc[hb["T1_out"] == 0, "ask"].mean()) if (hb["T1_out"] == 0).any() else None)
        block[bname] = entry

    # --------------------------------------------------- walk-forward models
    folds = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    mf = {}
    for fname, tr_seasons, te_season in folds:
        tr = h[h["season"].isin(tr_seasons) & (h["side_u"] == "YES")].copy()
        te = h[(h["season"] == te_season) & (h["side_u"] == "YES")].copy()
        models, nbpar = fit_models(tr, te)
        ev = eval_probs(te["y_over"].to_numpy(), models)
        mf[fname] = dict(train_seasons=tr_seasons, test_season=te_season,
                         n_train=int(len(tr)), n_test=int(len(te)), models=ev,
                         nb2_params=[float(x) for x in nbpar],
                         treated_share=float(te["T1_out"].mean()),
                         treated_hit=float(te.loc[te["T1_out"] == 1, "y_over"].mean()),
                         control_hit=float(te.loc[te["T1_out"] == 0, "y_over"].mean()),
                         treated_mean_ask=float(te.loc[te["T1_out"] == 1, "ask"].mean()),
                         control_mean_ask=float(te.loc[te["T1_out"] == 0, "ask"].mean()))
        log(f"{fname} models done: {list(ev.keys())}, B1 Brier={ev['B1_pregame_no_injury']['brier']:.5f}, "
            f"mkt Brier={ev['B2_market_mid']['brier']:.5f}")
    # Zero-refit F3 (train on all 3 historical seasons)
    tr_all = h[h["side_u"] == "YES"].copy()
    te3 = f3p[f3p["is_yes"] == 1].copy()
    models3, nbpar3 = fit_models(tr_all, te3)
    ev3 = eval_probs(te3["y_over"].to_numpy(), models3)
    mf["F3_zero_refit"] = dict(train_seasons=["2023-24", "2024-25", "2025-26"],
                               n_train=int(len(tr_all)), n_test=int(len(te3)), models=ev3,
                               nb2_params=[float(x) for x in nbpar3],
                               treated_share=float(te3["T1_out"].mean()),
                               treated_hit=float(te3.loc[te3["T1_out"] == 1, "y_over"].mean()),
                               control_hit=float(te3.loc[te3["T1_out"] == 0, "y_over"].mean()))
    log(f"F3 zero-refit models done: {list(ev3.keys())}")

    # Model-based ROI on F3 (real asks, exact fee) by treatment and edge threshold
    model_roi = {}
    for mname in ["B1_pregame_no_injury", "B2_market_mid", "NB2_count", "LGBM", "XGB", "CatBoost", "GBDT_ens"]:
        if mname not in models3:
            continue
        p = np.clip(models3[mname], 0.005, 0.995)
        for th in [0.00, 0.03]:
            sel = (p - te3["ask"].to_numpy(float) - fee_ceil(te3["ask"].to_numpy(float))) > th
            sub = te3[sel]
            d = boot_stats(sub["y_over"].to_numpy(), sub["ask"].to_numpy(),
                           sub["ask"].to_numpy() + fee_ceil(sub["ask"].to_numpy()),
                           np.ones(len(sub), bool), sub["cl_gid"].to_numpy(),
                           seed=SEED + len(looks) * 31)
            add_look(f"F3_ROI_{mname}_th{th}", sub, np.ones(len(sub), bool), f"{mname} edge>{th}")
            model_roi[f"{mname}_th{th}"] = d

    # BH over all formal looks
    keys = list(looks.keys())
    pvals = [looks[k]["p_roi"] if looks[k].get("p_roi") is not None else 1.0 for k in keys]
    qvals = bh_adjust(pvals)
    for k, q in zip(keys, qvals):
        looks[k]["q_roi_bh"] = float(q)
    cp_keys = list(emp["contrasts"].keys())
    cp_p = [emp["contrasts"][k].get("p_roi") if emp["contrasts"][k].get("p_roi") is not None else 1.0 for k in cp_keys]
    cp_q = bh_adjust(cp_p)
    for k, q in zip(cp_keys, cp_q):
        emp["contrasts"][k]["q_roi_bh"] = float(q)

    result = dict(
        study="FBQ-AC1228-2", coverage=coverage, ts_check=ts_check,
        treatment_rates=dict(
            historical_T1=float(h["T1_out"].mean()), historical_T2=float(h["T2_lim"].mean()),
            F3_T1=float(f3p["T1_out"].mean()), F3_T2=float(f3p["T2_lim"].mean()),
            F3_T3=float(f3p["T3_two_out"].mean()),
            F3_T1_by_date=f3p.groupby("cl_date")["T1_out"].mean().round(4).to_dict(),
            F3_top2_identified=float((f3p["opp_top2_reb_sum"] > 0).mean())),
        empirical=emp, block_tests=block, walk_forward_models=mf, model_roi_F3=model_roi,
        looks=looks, n_looks=len(looks),
        n_bh_q05_looks=int(sum(q <= 0.05 for q in qvals)),
        n_bh_q05_contrasts=int(sum(q <= 0.05 for q in cp_q)),
        guardrails=dict(translated_main_fair_rows_used=0,
                        F1F2_price_source="consensus_main (real-vig)",
                        F3_price_source="real Kalshi asks (quote_time_log)",
                        fee="ceil(7*p*(1-p))/100",
                        bootstrap=f"game/date-clustered B={B}",
                        multiplicity="BH across all registered looks"),
    )
    with open(os.path.join(OUT, "results.json"), "w") as fh:
        json.dump(result, fh, indent=2, default=str)
    # compact CSVs for report assembly
    pd.DataFrame([dict(look=k, **v) for k, v in looks.items()]).to_csv(os.path.join(OUT, "looks.csv"), index=False)
    pd.DataFrame([dict(contrast=k, **v) for k, v in emp["contrasts"].items()]).to_csv(os.path.join(OUT, "contrasts.csv"), index=False)
    log(f"DONE: looks={len(looks)}, BH q<=0.05={result['n_bh_q05_looks']}, contrasts={len(cp_keys)}, "
        f"BH q<=0.05={result['n_bh_q05_contrasts']}")


if __name__ == "__main__":
    main()
