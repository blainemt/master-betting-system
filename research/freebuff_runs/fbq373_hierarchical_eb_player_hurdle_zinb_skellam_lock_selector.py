#!/usr/bin/env python3
"""FBQ-373: Hierarchical Empirical-Bayes Player-Level Hurdle-ZINB & Skellam
Distributional Prop Engine with Venn-Abers Lock Selector (35-75c).

Research only. Read-only parquet inputs; no SQLite opened; no bets/trading APIs;
no secrets/env inspection; no live processes touched. All outputs under
research/freebuff_runs/. No raw prediction dumps retained.
"""
from __future__ import annotations

import json
import math
import os
import time
import warnings
from datetime import datetime

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import betaln, digamma, expit, gammaln, logit
from scipy.stats import beta as beta_dist
from scipy.stats import nbinom
from sklearn.model_selection import GroupKFold

warnings.filterwarnings("ignore")

HERE = "/workspace/master-betting/research/freebuff_runs"
OUT_JSON = os.path.join(
    HERE, "fbq373_hierarchical_eb_player_hurdle_zinb_skellam_lock_selector.json")
OUT_MD = os.path.join(
    HERE, "fbq373_hierarchical_eb_player_hurdle_zinb_skellam_lock_selector.md")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
SEED = 3732026
B_BOOT = 1000
VA_ROUND = 4
BAND = (0.35, 0.75)
BAD_MD = {"11-28", "11-29"}
PLOW_TS = [0.65, 0.75, 0.80]
MIN_TEST_N = 10
SPREAD_MAX = 0.05
SPREAD_SENS = 0.06
SPORTS = ["NBA", "NHL"]
REGIMES = ["all", "zero_infl"]
HIST_MKTS = {"NBA": ["pts", "reb", "ast", "tpm"],
             "NHL": ["player_points", "player_shots_on_goal"]}
FWD_MKT = {"NBA": {"points": "pts", "rebounds": "reb", "assists": "ast",
                   "threes": "tpm"},
           "NHL": {"points": "player_points"}}
FOLD_DEFS = {
    "NBA": [("F1", ["2023-24"], "2024-25"),
            ("F2", ["2023-24", "2024-25"], "2025-26")],
    "NHL": [("F1", ["2023-24"], "2024-25"),
            ("F2", ["2023-24", "2024-25"], "2025-26")],
}
NBA_TOTAL = 224.0
NHL_TOTAL = 6.1

T0 = time.time()


def log(*a):
    print("[%7.1fs]" % (time.time() - T0), *a, flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def write_json(obj, path):
    with open(path, "w") as fh:
        json.dump(clean(obj), fh, indent=1, allow_nan=False)


# ---------------------------------------------------------------------------
# Venn-Abers IVAP (same PAV construction as FBQ-344 / FBQ-348 / FBQ-350)
# ---------------------------------------------------------------------------
def pava_blocks(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    order = np.argsort(p, kind="mergesort")
    p, y = p[order], y[order]
    ux, inv = np.unique(p, return_inverse=True)
    cnt = np.bincount(inv, minlength=len(ux)).astype(float)
    sm = np.bincount(inv, weights=y, minlength=len(ux))
    lo, hi, csum, ccnt = [], [], [], []
    for i in range(len(ux)):
        sy, ct = sm[i], cnt[i]
        while csum and csum[-1] / ccnt[-1] > sy / ct + 1e-15:
            lo.pop(); hi.pop()
            sy += csum.pop(); ct += ccnt.pop()
        lo.append(i); hi.append(i); csum.append(sy); ccnt.append(ct)
    lo = np.asarray(lo, int); hi = np.asarray(hi, int)
    csum = np.asarray(csum, float); ccnt = np.asarray(ccnt, float)
    return {"ux": ux, "lo": lo, "hi": hi, "csum": csum, "ccnt": ccnt,
            "mins": ux[lo], "maxs": ux[hi], "means": csum / ccnt}


def venn_predict_one(blocks, xv, y_new):
    mins, maxs = blocks["mins"], blocks["maxs"]
    csum, ccnt, means = blocks["csum"], blocks["ccnt"], blocks["means"]
    nb = len(means)
    b = int(np.searchsorted(maxs, xv, side="left"))
    if b < nb and xv >= mins[b]:
        sy = csum[b] + y_new
        ct = ccnt[b] + 1.0
        left, right = b - 1, b + 1
    else:
        sy = float(y_new)
        ct = 1.0
        left, right = b - 1, b
    while True:
        m = sy / ct
        if left >= 0 and means[left] > m + 1e-14:
            sy += csum[left]; ct += ccnt[left]; left -= 1
            continue
        if right < nb and m > means[right] - 1e-14:
            sy += csum[right]; ct += ccnt[right]; right += 1
            continue
        break
    return sy / ct


def venn_interval(blocks, x):
    xr = np.round(np.clip(np.asarray(x, float), 1e-6, 1.0 - 1e-6), VA_ROUND)
    ux, idx = np.unique(xr, return_inverse=True)
    p0u = np.array([venn_predict_one(blocks, v, 0.0) for v in ux])
    p1u = np.array([venn_predict_one(blocks, v, 1.0) for v in ux])
    p0 = p0u[idx]
    p1 = p1u[idx]
    pv = np.clip(p1 / np.maximum(1.0 - p0 + p1, 1e-12), 1e-6, 1.0 - 1e-6)
    return p0, p1, pv


def fit_va(cal_raw, y_cal):
    return pava_blocks(np.round(np.asarray(cal_raw, float), VA_ROUND), y_cal)


# ---------------------------------------------------------------------------
# Beta calibration (3-param logistic on log p / log(1-p))
# ---------------------------------------------------------------------------
def fit_beta_cal(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    X = np.column_stack([np.ones(len(p)), np.log(p), np.log(1.0 - p)])

    def nll(th):
        eta = X @ th
        return float(np.sum(np.logaddexp(0.0, eta) - y * eta))

    def jac(th):
        return X.T @ (expit(X @ th) - y)

    th0 = np.array([0.0, 1.0, -1.0])
    r = minimize(nll, th0, jac=jac, method="L-BFGS-B",
                 bounds=[(-10, 10), (-10, 10), (-10, 10)])
    return r.x if r.success else th0


def beta_apply(th, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    eta = th[0] + th[1] * np.log(p) + th[2] * np.log(1.0 - p)
    return np.clip(expit(eta), 1e-6, 1.0 - 1e-6)


# ---------------------------------------------------------------------------
# Fees / metrics / bootstrap
# ---------------------------------------------------------------------------
def fee_vec(ask, rate):
    ask = np.asarray(ask, float)
    return np.ceil(rate * ask * (1.0 - ask) * 100.0) / 100.0


def cp_ci(k, n, alpha=0.05):
    if n <= 0:
        return [None, None]
    lo = 0.0 if k <= 0 else float(beta_dist.ppf(alpha / 2, k, n - k + 1))
    hi = 1.0 if k >= n else float(beta_dist.ppf(1 - alpha / 2, k + 1, n - k))
    return [lo, hi]


def logloss(y, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def cluster_boot(d, cluster_col, B=B_BOOT, seed=SEED):
    if len(d) < 2 or d[cluster_col].nunique() < 2:
        return {}
    c = d[cluster_col].astype(str).values
    codes, uniq = pd.factorize(c)
    G = len(uniq)
    n = np.bincount(codes, minlength=G).astype(float)
    hitv = np.bincount(codes, weights=d["outcome"].values, minlength=G)
    askv = np.bincount(codes, weights=d["ask"].values, minlength=G)
    modv = np.bincount(codes, weights=d["model_p"].values, minlength=G)
    pt = np.bincount(codes, weights=d["profit_t"].values, minlength=G)
    ct = np.bincount(codes, weights=d["cap_t"].values, minlength=G)
    pm = np.bincount(codes, weights=d["profit_m"].values, minlength=G)
    cm = np.bincount(codes, weights=d["cap_m"].values, minlength=G)
    bd = np.bincount(codes, weights=d["brier_delta"].values, minlength=G)
    ld = np.bincount(codes, weights=d["logloss_delta"].values, minlength=G)
    agg = {"n": n, "hit": hitv, "ask": askv, "model": modv,
           "profit_t": pt, "cap_t": ct, "profit_m": pm, "cap_m": cm,
           "brier_delta": bd, "logloss_delta": ld}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))

    def s(key):
        return agg[key][idx].sum(axis=1)

    nn = s("n")
    hit = s("hit") / nn
    ask = s("ask") / nn
    mp = s("model") / nn
    roi_t = s("profit_t") / np.maximum(s("cap_t"), 1e-9)
    roi_m = s("profit_m") / np.maximum(s("cap_m"), 1e-9)
    out = {}
    for nm, arr in [("hit", hit), ("edge_ask", hit - ask),
                    ("edge_model", hit - mp), ("roi_taker", roi_t),
                    ("roi_maker", roi_m),
                    ("brier_delta", s("brier_delta") / nn),
                    ("logloss_delta", s("logloss_delta") / nn)]:
        lo, hi = np.percentile(arr, [2.5, 97.5])
        p_gt0 = (1.0 + float(np.sum(arr <= 0.0))) / (B + 1.0)
        p_lt0 = (1.0 + float(np.sum(arr >= 0.0))) / (B + 1.0)
        out[nm] = {"lo": float(lo), "hi": float(hi),
                   "p_gt0": float(p_gt0), "p_lt0": float(p_lt0)}
    return out


def boot_mean_ci(d, val_col, cluster_col, B=B_BOOT, seed=SEED):
    if len(d) < 2 or d[cluster_col].nunique() < 2:
        return {}
    c = d[cluster_col].astype(str).values
    codes, uniq = pd.factorize(c)
    G = len(uniq)
    n = np.bincount(codes, minlength=G).astype(float)
    s = np.bincount(codes, weights=d[val_col].values, minlength=G)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    nn = n[idx].sum(axis=1)
    arr = s[idx].sum(axis=1) / np.maximum(nn, 1e-9)
    lo, hi = np.percentile(arr, [2.5, 97.5])
    return {"lo": float(lo), "hi": float(hi),
            "p_gt0": float((1.0 + np.sum(arr <= 0.0)) / (B + 1.0)),
            "p_lt0": float((1.0 + np.sum(arr >= 0.0)) / (B + 1.0))}


def add_fees(d):
    d = d.copy()
    d["fee_t"] = fee_vec(d["ask"].values, 0.07)
    d["fee_m"] = fee_vec(d["ask"].values, 0.0175)
    d["profit_t"] = d["outcome"].values - d["ask"].values - d["fee_t"].values
    d["cap_t"] = d["ask"].values + d["fee_t"].values
    d["profit_m"] = d["outcome"].values - d["ask"].values - d["fee_m"].values
    d["cap_m"] = d["ask"].values + d["fee_m"].values
    d["brier_delta"] = (d["outcome"].values - d["model_p"].values) ** 2 - \
        (d["outcome"].values - d["fair_side"].values) ** 2
    d["logloss_delta"] = logloss(d["outcome"].values, d["model_p"].values) - \
        logloss(d["outcome"].values, d["fair_side"].values)
    return d


def eval_cell(d, name, meta=None, do_boot=True):
    n = int(len(d))
    rec = {"cell": name, **(meta or {})}
    if n == 0:
        rec.update({"n": 0})
        return rec
    hit = d["outcome"].values.astype(float)
    ask = d["ask"].values.astype(float)
    mp = d["model_p"].values.astype(float)
    fair = d["fair_side"].values.astype(float)
    pl = d["p_low"].values.astype(float)
    k = int(round(hit.sum()))
    dates = pd.to_datetime(d["date"]).dt.normalize()
    weeks = max((dates.max() - dates.min()).days / 7.0, 1.0 / 7.0)
    brier_m = (hit - mp) ** 2
    brier_f = (hit - fair) ** 2
    ll_m = logloss(hit, mp)
    ll_f = logloss(hit, fair)
    rec.update({
        "n": n, "n_dates": int(dates.nunique()),
        "n_games": int(d["gid"].astype(str).nunique()),
        "weeks": round(float(weeks), 3),
        "mean_ask": float(ask.mean()), "mean_model_p": float(mp.mean()),
        "mean_p_low": float(np.nanmean(pl)) if np.isfinite(pl).any() else None,
        "mean_fair": float(fair.mean()),
        "realized_hit_rate": float(hit.mean()),
        "realized_minus_ask_pp": float(100.0 * (hit - ask).mean()),
        "realized_minus_model_pp": float(100.0 * (hit - mp).mean()),
        "cp95_hit": cp_ci(k, n),
        "roi_taker_pct": float(100.0 * d["profit_t"].sum() /
                               max(d["cap_t"].sum(), 1e-9)),
        "roi_maker_pct": float(100.0 * d["profit_m"].sum() /
                               max(d["cap_m"].sum(), 1e-9)),
        "mean_fee_taker": float(d["fee_t"].mean()),
        "mean_fee_maker": float(d["fee_m"].mean()),
        "brier_model": float(brier_m.mean()),
        "brier_market_fair": float(brier_f.mean()),
        "brier_delta_model_minus_market": float((brier_m - brier_f).mean()),
        "logloss_model": float(ll_m.mean()),
        "logloss_market_fair": float(ll_f.mean()),
        "logloss_delta_model_minus_market": float((ll_m - ll_f).mean()),
    })
    if do_boot and n >= 5:
        bd = cluster_boot(d, "date")
        bg = cluster_boot(d, "gid")
        rec["date_ci"] = bd
        rec["game_ci"] = bg
        if "roi_taker" in bd:
            rec["roi_taker_date_ci"] = [100.0 * bd["roi_taker"]["lo"],
                                        100.0 * bd["roi_taker"]["hi"]]
            rec["roi_taker_p_gt0"] = bd["roi_taker"]["p_gt0"]
        if "edge_ask" in bd:
            rec["edge_ask_date_ci_pp"] = [100.0 * bd["edge_ask"]["lo"],
                                          100.0 * bd["edge_ask"]["hi"]]
            rec["edge_ask_p_gt0"] = bd["edge_ask"]["p_gt0"]
        if "brier_delta" in bd:
            rec["brier_delta_date_ci"] = [bd["brier_delta"]["lo"],
                                          bd["brier_delta"]["hi"]]
            rec["brier_delta_p_lt0"] = bd["brier_delta"]["p_lt0"]
        if "logloss_delta" in bd:
            rec["logloss_delta_date_ci"] = [bd["logloss_delta"]["lo"],
                                            bd["logloss_delta"]["hi"]]
            rec["logloss_delta_p_lt0"] = bd["logloss_delta"]["p_lt0"]
        if "roi_taker" in bg:
            rec["roi_taker_gid_ci"] = [100.0 * bg["roi_taker"]["lo"],
                                       100.0 * bg["roi_taker"]["hi"]]
        if "brier_delta" in bg:
            rec["brier_delta_gid_ci"] = [bg["brier_delta"]["lo"],
                                         bg["brier_delta"]["hi"]]
        if "logloss_delta" in bg:
            rec["logloss_delta_gid_ci"] = [bg["logloss_delta"]["lo"],
                                           bg["logloss_delta"]["hi"]]
    return rec


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    holm = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q, holm
    pv = p[ok]
    n = len(pv)
    order = np.argsort(pv)
    ranked = pv[order] * n / np.arange(1, n + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    ranked = np.minimum(ranked, 1.0)
    out = np.empty(n); out[order] = ranked
    q[ok] = out
    vals = pv[order] * (n - np.arange(n))
    vals = np.maximum.accumulate(vals)
    vals = np.minimum(vals, 1.0)
    ho = np.empty(n); ho[order] = vals
    holm[ok] = ho
    return q, holm


# ---------------------------------------------------------------------------
# Data loading (read-only parquet) + game context joins
# ---------------------------------------------------------------------------
def resolve_nhl_teams(nhl_legs, home_t, away_t):
    res = {}
    for pk, g in nhl_legs.groupby("player_key", sort=False):
        teams = None
        for gid in g["gid"].values:
            ht, at = home_t.get(gid, None), away_t.get(gid, None)
            if ht is None or at is None:
                continue
            s = {ht, at}
            teams = s if teams is None else (teams & s)
        if teams is not None and len(teams) == 1:
            res[pk] = next(iter(teams))
    return res


def load_data():
    cols = ["leg_id", "sport", "season", "date", "gid", "player_key", "market",
            "side", "line", "ask", "fair", "hit", "actual", "f_b2b",
            "f_three_in_four", "f_pct_min24", "f_pace", "f_close_ml",
            "f_close_tot"]
    legs = pd.read_parquet(os.path.join(HERE, "fs_parlay_legs.parquet"),
                           columns=cols)
    legs = legs[legs["sport"].isin(SPORTS)].copy()
    legs["date"] = pd.to_datetime(legs["date"]).dt.normalize()
    n_all = len(legs)
    legs = legs[~legs["date"].dt.strftime("%m-%d").isin(BAD_MD)].copy()
    n_bad = n_all - len(legs)
    legs = legs[legs["actual"].notna()].copy()
    legs = legs[legs["actual"] != legs["line"]].copy()
    legs["season"] = legs["season"].astype(str)
    legs["b2b"] = pd.to_numeric(legs["f_b2b"], errors="coerce").fillna(0.0)
    legs["three_in_four"] = pd.to_numeric(
        legs["f_three_in_four"], errors="coerce").fillna(0.0)
    legs["pct_min24"] = pd.to_numeric(legs["f_pct_min24"], errors="coerce")
    legs["pace"] = pd.to_numeric(legs["f_pace"], errors="coerce")

    # NBA game context: team, home flag, expected home margin (spread proxy)
    nb = pd.read_parquet(os.path.join(HERE, "fs_nba_base.parquet"),
                         columns=["gid", "player", "team", "h",
                                  "spread_proxy_home"])
    nb["pk"] = nb["player"].astype(str).str.lower().str.strip()
    assert nb.groupby("gid")["spread_proxy_home"].nunique().max() == 1
    gs = nb.drop_duplicates("gid")[["gid", "spread_proxy_home"]]
    pt = nb.drop_duplicates(["gid", "pk"])[["gid", "pk", "team", "h"]]
    pt = pt.rename(columns={"pk": "player_key"})
    nba = legs[legs["sport"] == "NBA"].merge(gs, on="gid", how="left")
    nba = nba.merge(pt, on=["gid", "player_key"], how="left")
    assert nba["spread_proxy_home"].notna().all() and nba["team"].notna().all()
    nba["is_home"] = (nba["team"] == nba["h"]).astype(float)
    nba["m_team"] = np.where(nba["is_home"] == 1.0, nba["spread_proxy_home"],
                             -nba["spread_proxy_home"])
    nba["T_game"] = NBA_TOTAL
    nba["blowout"] = np.abs(nba["m_team"]) >= 10.5
    nba["team_resolved"] = 1.0

    # NHL game context: home moneyline, total, player-team resolution
    nh = pd.read_parquet(os.path.join(HERE, "fs_nhl_dataset.parquet"),
                         columns=["gid", "team", "home"])
    home_t = nh[nh["home"] == 1].groupby("gid")["team"].first().to_dict()
    away_t = nh[nh["home"] == 0].groupby("gid")["team"].first().to_dict()
    nhl = legs[legs["sport"] == "NHL"].copy()
    res_map = resolve_nhl_teams(nhl, home_t, away_t)
    nhl["tm"] = nhl["player_key"].map(res_map)
    nhl["ht"] = nhl["gid"].map(home_t)
    nhl["team_resolved"] = nhl["tm"].notna().astype(float)
    nhl["is_home"] = np.where(nhl["tm"].isna(), np.nan,
                              (nhl["tm"] == nhl["ht"]).astype(float))
    p_ml = pd.to_numeric(nhl["f_close_ml"], errors="coerce").clip(0.05, 0.95)
    m_home = 1.5 * np.log(p_ml / (1.0 - p_ml))
    nhl["m_team"] = np.where(nhl["is_home"].isna(), 0.0,
                             np.where(nhl["is_home"] == 1.0, m_home, -m_home))
    nhl["T_game"] = pd.to_numeric(nhl["f_close_tot"],
                                  errors="coerce").fillna(NHL_TOTAL).clip(4.0, 9.0)
    nhl["blowout"] = (pd.to_numeric(nhl["f_close_ml"],
                                    errors="coerce") - 0.5).abs() >= 0.15
    nhl = nhl.drop(columns=["tm", "ht"])

    legs = pd.concat([nba, nhl], ignore_index=True)
    legs = legs.drop(columns=["f_b2b", "f_three_in_four", "f_pct_min24",
                              "f_pace", "f_close_ml", "f_close_tot",
                              "team", "h", "spread_proxy_home"],
                     errors="ignore")
    log("legs rows", len(legs), "nov28-29 excluded", n_bad,
        "sports", legs.sport.value_counts().to_dict(),
        "team_resolved", round(float(legs["team_resolved"].mean()), 3))

    gp = legs.drop_duplicates(["sport", "player_key", "gid", "market"])[
        ["sport", "season", "date", "gid", "player_key", "market", "actual",
         "m_team", "T_game", "blowout", "is_home", "team_resolved",
         "b2b", "three_in_four", "pct_min24", "pace"]].copy()
    gp["_z"] = (gp["actual"] == 0).astype(float)
    gp["_sq"] = gp["actual"].astype(float) ** 2
    log("game panel rows", len(gp),
        "by sport", gp.sport.value_counts().to_dict())

    # strictly leak-free expanding player histories (shift >= 1 game)
    gp = gp.sort_values(["sport", "market", "player_key", "date", "gid"],
                        kind="mergesort").reset_index(drop=True)
    grp = gp.groupby(["sport", "market", "player_key"], sort=False)
    gp["n_prev"] = grp.cumcount().astype(float)
    gp["prev_sum"] = grp["actual"].transform(lambda s: s.cumsum() - s)
    gp["prev_zero"] = grp["_z"].transform(lambda s: s.cumsum() - s)
    gp["prev_sq"] = grp["_sq"].transform(lambda s: s.cumsum() - s)
    n = gp["n_prev"].values
    gp["prior_mean"] = np.where(n >= 1, gp["prev_sum"].values /
                                np.maximum(n, 1), np.nan)
    gp["prior_zero"] = np.where(n >= 1, gp["prev_zero"].values /
                                np.maximum(n, 1), np.nan)
    gp["prior_var"] = np.where(
        n >= 2, (gp["prev_sq"].values - gp["prev_sum"].values ** 2 /
                 np.maximum(n, 1)) / np.maximum(n - 1, 1), np.nan)
    prior_cols = ["n_prev", "prev_sum", "prev_zero", "prev_sq", "prior_mean",
                  "prior_zero", "prior_var"]
    legs = legs.merge(gp[["sport", "player_key", "gid", "market"] + prior_cols],
                      on=["sport", "player_key", "gid", "market"], how="left")
    assert legs[["n_prev", "prev_sum", "prev_zero", "prev_sq"]].notna().all().all()
    log("priors merged; median n_prev", float(legs["n_prev"].median()))
    return legs, gp


# ---------------------------------------------------------------------------
# Hierarchical empirical-Bayes shrinkage (player -> usage tier -> league)
# ---------------------------------------------------------------------------
KAPPA_GRID = np.logspace(np.log10(0.5), np.log10(1000.0), 60)


def fit_eb(train_gp):
    players = train_gp.groupby("player_key").agg(
        n=("actual", "size"), S=("actual", "sum"), Z=("_z", "sum"),
        M=("actual", "mean"))
    try:
        players["tier"] = pd.qcut(players["M"], 3, labels=[0, 1, 2]).astype(int)
    except Exception:
        players["tier"] = 0
    tier_of = players["tier"].to_dict()
    tr = train_gp.copy()
    tr["tier"] = tr["player_key"].map(tier_of).fillna(-1).astype(int)
    z_t = {int(k): float(v) for k, v in tr.groupby("tier")["_z"].mean().items()}
    m_t = {int(k): float(v)
           for k, v in tr.groupby("tier")["actual"].mean().items()}
    z_L = float(tr["_z"].mean())
    m_L = float(tr["actual"].mean())
    for k in range(3):
        z_t.setdefault(k, z_L)
        m_t.setdefault(k, m_L)
    pv = players[players["n"] >= 3]
    kappa_z, kappa_m = 10.0, 10.0
    if len(pv) >= 20:
        nn = pv["n"].values.astype(float)
        ss = pv["Z"].values.astype(float)
        bb = pv["S"].values.astype(float)
        zc = min(max(z_L, 0.01), 0.99)
        best = -np.inf
        for k in KAPPA_GRID:
            a, b = k * zc, k * (1.0 - zc)
            ll = float(np.sum(betaln(ss + a, nn - ss + b) - betaln(a, b)))
            if ll > best:
                best, kappa_z = ll, float(k)
        mt = max(m_L, 1e-3)
        best = -np.inf
        for k in KAPPA_GRID:
            ll = float(np.sum(gammaln(k + bb) - gammaln(k) +
                              k * np.log(k / mt) -
                              (k + bb) * np.log(k / mt + nn)))
            if ll > best:
                best, kappa_m = ll, float(k)
    return {"tier_of": tier_of, "z_t": z_t, "m_t": m_t, "z_L": z_L, "m_L": m_L,
            "kappa_z": kappa_z, "kappa_m": kappa_m}


def eb_offsets(df, eb):
    tier = df["player_key"].map(eb["tier_of"])
    z_t = tier.map(eb["z_t"]).fillna(eb["z_L"]).astype(float).values
    m_t = tier.map(eb["m_t"]).fillna(eb["m_L"]).astype(float).values
    n = df["n_prev"].values.astype(float)
    s_z = df["prev_zero"].values.astype(float)
    s_s = df["prev_sum"].values.astype(float)
    z_sh = (s_z + eb["kappa_z"] * z_t) / (n + eb["kappa_z"])
    mu_sh = (s_s + eb["kappa_m"] * m_t) / (n + eb["kappa_m"])
    return np.clip(z_sh, 0.002, 0.998), np.clip(mu_sh, 0.02, 300.0)


# ---------------------------------------------------------------------------
# NB2 mean regression with EB offset + Skellam margin-integrated tilt
# ---------------------------------------------------------------------------
def skellam_AB(df):
    T = df["T_game"].values.astype(float)
    m = df["m_team"].values.astype(float)
    A = np.clip((T + m) / 2.0, 0.05, None)
    B = np.clip((T - m) / 2.0, 0.05, None)
    return A, B


def fit_nb2(y, offset, X, A, B, sport):
    y = np.asarray(y, float)
    g0 = float(np.clip(np.log(max(y.mean(), 0.1) /
                              max(np.exp(offset).mean(), 0.1)), -2.0, 2.0))
    p = X.shape[1]
    th0 = np.concatenate([[g0], np.zeros(p), [0.0, np.log(0.5)]])
    th_max = 0.05 if sport == "NBA" else 0.4
    bounds = [(-3.0, 3.0)] + [(-5.0, 5.0)] * p + \
             [(-th_max, th_max), (np.log(0.02), np.log(30.0))]

    def fg(th):
        g0v, g, thm, la = th[0], th[1:1 + p], th[1 + p], th[-1]
        rr = np.exp(-la)
        et, em = np.exp(thm), np.exp(-thm)
        lt = A * (et - 1.0) + B * (em - 1.0)
        mu = np.exp(offset + g0v + X @ g + lt)
        rmu = rr + mu
        ll = (gammaln(y + rr) - gammaln(rr) - gammaln(y + 1.0) +
              rr * (np.log(rr) - np.log(rmu)) + y * (np.log(mu) - np.log(rmu)))
        base = rr * (y - mu) / rmu
        grad_g0 = float(base.sum())
        grad_g = base @ X
        grad_thm = float(np.sum(base * (A * et - B * em)))
        dll_dr = (digamma(y + rr) - digamma(rr) + np.log(rr) + 1.0 -
                  np.log(rmu) - (rr + y) / rmu)
        grad_la = float(np.sum(dll_dr) * (-rr))
        g_all = np.concatenate([[grad_g0], grad_g, [grad_thm, grad_la]])
        return -float(ll.sum()), -g_all

    r = minimize(fg, th0, jac=True, method="L-BFGS-B", bounds=bounds,
                 options={"maxiter": 500, "maxfun": 8000})
    if not r.success:
        log("nb2 fit not converged", sport, r.message, "nit", r.nit)
    th = r.x if r.success else th0
    return {"g0": float(th[0]), "g": th[1:1 + p].copy(),
            "theta": float(th[1 + p]), "alpha": float(np.exp(th[-1])),
            "ok": bool(r.success), "nit": int(getattr(r, "nit", 0))}


def fit_logit_offset(X, y, off, ridge=2.0, iters=60):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    off = np.asarray(off, float)
    pen = np.ones(X.shape[1])
    pen[0] = 0.0

    def fg(b):
        eta = np.clip(off + X @ b, -30.0, 30.0)
        ll = float(np.sum(y * eta - np.logaddexp(0.0, eta)) -
                   0.5 * ridge * np.sum(pen * b * b))
        g = X.T @ (y - expit(eta)) - ridge * pen * b
        return -ll, -g

    b0 = np.zeros(X.shape[1])
    b0[0] = float(np.clip(logit(np.clip(y.mean(), 1e-3, 1 - 1e-3)) -
                          off.mean(), -4, 4))
    r = minimize(fg, b0, jac=True, method="L-BFGS-B",
                 bounds=[(-8.0, 8.0)] * X.shape[1],
                 options={"maxiter": 500})
    b = r.x if np.all(np.isfinite(r.x)) else b0
    if not r.success:
        log("hurdle fit not converged", r.message)
    return b


def mean_features(df, sport, pipe):
    cols = [np.ones(len(df))]
    cols.append(df["b2b"].fillna(0.0).values.astype(float))
    if sport == "NBA":
        cols.append(df["three_in_four"].fillna(0.0).values.astype(float))
        pace = (df["pace"].values.astype(float) - pipe["pace_mu"]) / pipe["pace_sd"]
        cols.append(np.nan_to_num(pace, nan=0.0, posinf=0.0, neginf=0.0))
    return np.column_stack(cols)


def hurdle_features(df, sport, pipe):
    cols = [np.ones(len(df))]
    cols.append(df["b2b"].fillna(0.0).values.astype(float))
    cols.append(df["blowout"].astype(float).values)
    scale = 10.0 if sport == "NBA" else 1.0
    cols.append(df["m_team"].values.astype(float) / scale)
    if sport == "NBA":
        cols.append(df["pct_min24"].fillna(pipe["pct_fill"]).values.astype(float))
    return np.column_stack(cols)


def fit_pipeline(train_gp, sport, market):
    eb = fit_eb(train_gp)
    z_sh, mu_sh = eb_offsets(train_gp, eb)
    pace = pd.to_numeric(train_gp["pace"], errors="coerce")
    pace_sd = float(pace.std()) if pace.notna().any() else 1.0
    if not np.isfinite(pace_sd) or pace_sd <= 0:
        pace_sd = 1.0
    pipe = {"eb": eb, "sport": sport, "market": market,
            "pace_mu": float(pace.mean()) if pace.notna().any() else 0.0,
            "pace_sd": pace_sd,
            "pct_fill": (float(pd.to_numeric(train_gp["pct_min24"],
                                             errors="coerce").median())
                         if sport == "NBA" else 0.0)}
    if not np.isfinite(pipe["pct_fill"]):
        pipe["pct_fill"] = 0.0
    X = mean_features(train_gp, sport, pipe)
    A, B = skellam_AB(train_gp)
    pipe["nb"] = fit_nb2(train_gp["actual"].values.astype(float),
                         np.log(mu_sh), X, A, B, sport)
    Xh = hurdle_features(train_gp, sport, pipe)
    pipe["hb"] = fit_logit_offset(Xh, train_gp["_z"].values.astype(float),
                                  logit(z_sh))
    return pipe


def predict_p_over(pipe, df):
    sport = pipe["sport"]
    z_sh, mu_sh = eb_offsets(df, pipe["eb"])
    X = mean_features(df, sport, pipe)
    nb = pipe["nb"]
    A, B = skellam_AB(df)
    th = nb["theta"]
    lt = A * (np.exp(th) - 1.0) + B * (np.exp(-th) - 1.0)
    mu = np.exp(np.log(mu_sh) + nb["g0"] + X @ nb["g"] + lt)
    rr = 1.0 / nb["alpha"]
    kk = np.maximum(np.floor(df["line"].values.astype(float)).astype(int), 0)
    sf = nbinom.sf(kk, rr, rr / (rr + mu))
    Xh = hurdle_features(df, sport, pipe)
    pi0 = expit(logit(z_sh) + Xh @ pipe["hb"])
    return np.clip((1.0 - pi0) * sf, 1e-6, 1.0 - 1e-6)


# ---------------------------------------------------------------------------
# Coarse FBQ-350 hurdle-ZINB comparator (keys: market, blowout)
# ---------------------------------------------------------------------------
def fit_coarse(train_gp):
    params = {}
    for k, g in train_gp.groupby(["market", "blowout"]):
        yv = g["actual"].values.astype(float)
        if len(yv) < 10:
            p0 = float(np.mean(yv == 0)) if len(yv) else 0.1
            mu, r = 1.5, 5.0
        else:
            p0 = float(np.mean(yv == 0))
            pos = yv[yv > 0]
            if len(pos) >= 5 and pos.mean() > 0:
                mu = float(pos.mean())
                var = float(pos.var(ddof=1)) if len(pos) > 1 else mu
                r = float(mu * mu / (var - mu)) if var > mu * 1.0001 else 100.0
                r = float(np.clip(r, 0.2, 200.0))
            else:
                mu, r = 1.5, 5.0
        params[k] = (p0, mu, r)
    return params


def predict_coarse(params, df):
    out = np.full(len(df), np.nan)
    keys = list(zip(df["market"].astype(str).values,
                    df["blowout"].astype(bool).values))
    default = np.mean([v[0] for v in params.values()]) if params else 0.15
    kk = np.maximum(np.floor(df["line"].values.astype(float)).astype(int), 0)
    cache = {k: params.get(k, (default, 1.5, 5.0)) for k in set(keys)}
    for i, k in enumerate(keys):
        p0, mu, r = cache[k]
        out[i] = (1.0 - p0) * nbinom.sf(kk[i], r, r / (r + mu))
    return np.clip(out, 1e-6, 1.0 - 1e-6)


# ---------------------------------------------------------------------------
# Zero-inflation regime map (train-only, FBQ-350 definition)
# ---------------------------------------------------------------------------
def zero_rate_map(train_legs):
    tmp = train_legs[["market", "line", "actual"]].copy()
    tmp["_z"] = (tmp["actual"] == 0).astype(float)
    g = tmp.groupby(["market", "line"], as_index=False)["_z"].mean()
    m = dict(zip(zip(g["market"].astype(str), g["line"].astype(float)), g["_z"]))
    gm = tmp.groupby("market", as_index=False)["_z"].mean()
    mf = dict(zip(gm["market"].astype(str), gm["_z"]))
    return m, mf


def apply_zero_infl(df, zmap, zfallback):
    mk = df["market"].astype(str).values
    ln = df["line"].values.astype(float)
    vals = np.array([zmap.get((a, b), zfallback.get(a, 0.1))
                     for a, b in zip(mk, ln)])
    return vals >= 0.20


# ---------------------------------------------------------------------------
# Side assembly + band filter
# ---------------------------------------------------------------------------
def side_frame(te_legs, p_over, p0, p1, pv, p_beta_over, p_coarse_over,
               sport, fold, variant):
    d = te_legs
    is_yes = (d["side"].astype(str) == "YES").values
    if variant == "player":
        model_p = np.where(is_yes, pv, 1.0 - pv)
        p_low = np.where(is_yes, p0, 1.0 - p1)
    elif variant == "beta":
        model_p = np.where(is_yes, p_beta_over, 1.0 - p_beta_over)
        p_low = np.full(len(d), np.nan)
    else:
        model_p = np.where(is_yes, p_coarse_over, 1.0 - p_coarse_over)
        p_low = np.full(len(d), np.nan)
    return pd.DataFrame({
        "leg_id": d["leg_id"].values, "sport": sport, "fold": fold,
        "variant": variant, "side": d["side"].values,
        "gid": d["gid"].values, "date": d["date"].values,
        "market": d["market"].values, "line": d["line"].values,
        "ask": d["ask"].values.astype(float),
        "fair_side": d["fair"].values.astype(float),
        "model_p": model_p, "p_low": p_low,
        "outcome": d["hit"].values.astype(float),
        "blowout": d["blowout"].values, "zero_infl": d["zero_infl"].values,
        "p_over": p_over})


def band_filter(d):
    n_band = len(d)
    d = d[(d["ask"] >= BAND[0]) & (d["ask"] <= BAND[1])].copy()
    d["spread"] = d["ask"] - d["fair_side"]
    n_sp05 = int((d["spread"] <= SPREAD_MAX).sum())
    n_sp06 = int((d["spread"] <= SPREAD_SENS).sum())
    d = d[d["spread"] <= SPREAD_MAX].copy()
    d = d[np.isfinite(d["model_p"]) & np.isfinite(d["fair_side"])].copy()
    return d, n_band, n_sp05, n_sp06


# ---------------------------------------------------------------------------
# OOF raw p_over on train YES-side legs (GroupKFold by gid, refit pipeline)
# ---------------------------------------------------------------------------
def oof_yes_p(trg, yes_df, sport, market, seed=SEED):
    n = len(yes_df)
    oof = np.full(n, np.nan)
    gids = yes_df["gid"].astype(str).values
    n_splits = 3 if pd.Series(gids).nunique() >= 6 else 2
    gkf = GroupKFold(n_splits=n_splits)
    all_gids = set(trg["gid"].astype(str))
    for tri, vai in gkf.split(np.arange(n), groups=gids):
        val_g = set(gids[vai])
        sub = trg[~trg["gid"].astype(str).isin(val_g)]
        if len(sub) < 50:
            continue
        try:
            pipe = fit_pipeline(sub, sport, market)
            oof[vai] = predict_p_over(pipe, yes_df.iloc[vai])
        except Exception as e:
            log("OOF failure", sport, market, type(e).__name__, str(e)[:100])
    return oof


def oof_coarse_yes(trg, yes_df):
    n = len(yes_df)
    oof = np.full(n, np.nan)
    gids = yes_df["gid"].astype(str).values
    gkf = GroupKFold(n_splits=3 if pd.Series(gids).nunique() >= 6 else 2)
    for tri, vai in gkf.split(np.arange(n), groups=gids):
        val_g = set(gids[vai])
        sub = trg[~trg["gid"].astype(str).isin(val_g)]
        if len(sub) < 50:
            continue
        oof[vai] = predict_coarse(fit_coarse(sub), yes_df.iloc[vai])
    return oof


# ---------------------------------------------------------------------------
# Forward Dec-2026 real-ask panel (zero-refit; frozen F3-frozen pipelines)
# ---------------------------------------------------------------------------
def build_forward(gp_hist, pipes, blocks, betas, zmap, zfallback):
    f = pd.read_parquet(os.path.join(HERE, "fs_parlay_forward_legs.parquet"))
    f["date"] = pd.to_datetime(f["date"]).dt.normalize()
    f = f[(f["date"] >= "2026-12-01") & (f["date"] <= "2026-12-23")].copy()
    f = f[f["sport"].isin(SPORTS)].copy()
    f = f[~f["date"].dt.strftime("%m-%d").isin(BAD_MD)].copy()
    f = f[f["hit"].notna()].copy()
    f["market_hist"] = [FWD_MKT.get(sp, {}).get(str(mk), None)
                        for sp, mk in zip(f["sport"].values,
                                          f["market"].astype(str).values)]
    f = f[f["market_hist"].notna()].copy()
    f["market"] = f["market_hist"]
    f = f[(f["ask"] >= BAND[0]) & (f["ask"] <= BAND[1])].copy()
    f["spread"] = f["ask"].astype(float) - f["fair"].astype(float)
    n_band = len(f)
    n_sp05 = int((f["spread"] <= SPREAD_MAX).sum())
    f = f[f["spread"] <= SPREAD_MAX].copy()
    f = f.reset_index(drop=True)
    f["leg_id"] = np.arange(len(f), dtype=np.int64)
    # frozen context: regime features unavailable forward -> neutral
    f["b2b"] = 0.0
    f["three_in_four"] = 0.0
    f["pct_min24"] = np.nan
    f["pace"] = np.nan
    f["m_team"] = 0.0
    f["T_game"] = np.where(f["sport"].values == "NBA", NBA_TOTAL, NHL_TOTAL)
    f["blowout"] = False
    f["is_home"] = 0.0
    f["team_resolved"] = 0.0
    f["zero_infl"] = apply_zero_infl(f, zmap, zfallback)
    # frozen player priors: last pre-forward history state per (sport,player,mkt)
    last = gp_hist.sort_values("date").groupby(
        ["sport", "player_key", "market"]).tail(1)
    last = last[["sport", "player_key", "market", "n_prev", "prev_sum",
                 "prev_zero", "prev_sq"]]
    f = f.merge(last, on=["sport", "player_key", "market"], how="left")
    unseen = f["n_prev"].isna()
    if unseen.any():
        f.loc[unseen, ["n_prev", "prev_sum", "prev_zero", "prev_sq"]] = 0.0
    for c in ["n_prev", "prev_sum", "prev_zero", "prev_sq"]:
        f[c] = f[c].astype(float)

    frames = []
    for (sp, mk), g in f.groupby(["sport", "market"], sort=False):
        if (sp, mk) not in pipes:
            log("forward missing pipeline", sp, mk)
            continue
        pipe = pipes[(sp, mk)]
        p_over = predict_p_over(pipe, g)
        blk = blocks.get((sp, mk))
        if blk is None:
            blk = blocks.get((sp, "_pool"))
        if blk is None:
            blk = blocks.get(("_pool", "_pool"))
        p0, p1, pv = venn_interval(blk, p_over)
        bth = betas.get((sp, mk))
        if bth is None:
            bth = betas.get((sp, "_pool"))
        if bth is None:
            bth = betas.get(("_pool", "_pool"))
        p_beta = beta_apply(bth, p_over) if bth is not None else p_over
        cp = np.full(len(g), 0.5)
        frames.append(side_frame(g, p_over, p0, p1, pv, p_beta, cp,
                                 sp, "FWD", "player"))
    fwd = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    meta = {"n_band": int(n_band), "n_sp05": int(n_sp05),
            "n_final": int(len(fwd)),
            "by_sport": fwd["sport"].value_counts().to_dict() if len(fwd) else {},
            "date_min": str(f["date"].min().date()) if len(f) else None,
            "date_max": str(f["date"].max().date()) if len(f) else None}
    return fwd, meta


# ---------------------------------------------------------------------------
# Delta stats: player-level Hurdle-ZINB vs market fair / vs coarse FBQ-350
# ---------------------------------------------------------------------------
def delta_block(pf, cf, scope_sport, fold):
    a = pf[["leg_id", "sport", "date", "gid", "outcome", "ask", "fair_side",
            "model_p"]].copy()
    b = cf[["leg_id", "model_p"]].rename(columns={"model_p": "p_coarse"})
    m = a.merge(b, on="leg_id", how="inner")
    if scope_sport != "POOLED":
        m = m[m["sport"] == scope_sport].copy()
    if len(m) == 0:
        return None
    y = m["outcome"].values.astype(float)
    pp = m["model_p"].values.astype(float)
    pc = m["p_coarse"].values.astype(float)
    fa = m["fair_side"].values.astype(float)
    out = {"scope": scope_sport, "fold": fold, "n": int(len(m)),
           "n_dates": int(pd.to_datetime(m["date"]).nunique()),
           "brier_player": float(np.mean((y - pp) ** 2)),
           "brier_fair": float(np.mean((y - fa) ** 2)),
           "brier_coarse": float(np.mean((y - pc) ** 2)),
           "logloss_player": float(np.mean(logloss(y, pp))),
           "logloss_fair": float(np.mean(logloss(y, fa))),
           "logloss_coarse": float(np.mean(logloss(y, pc)))}
    m["d_brier_fair"] = (y - pp) ** 2 - (y - fa) ** 2
    m["d_brier_coarse"] = (y - pp) ** 2 - (y - pc) ** 2
    m["d_ll_fair"] = logloss(y, pp) - logloss(y, fa)
    m["d_ll_coarse"] = logloss(y, pp) - logloss(y, pc)
    for key, col in [("d_brier_fair", "d_brier_fair"),
                     ("d_brier_coarse", "d_brier_coarse"),
                     ("d_ll_fair", "d_ll_fair"),
                     ("d_ll_coarse", "d_ll_coarse")]:
        out[key] = {"point": float(m[col].mean()),
                    "date_ci": boot_mean_ci(m, col, "date"),
                    "gid_ci": boot_mean_ci(m, col, "gid")}
    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    res = {"study": "FBQ-373",
           "title": "Hierarchical Empirical-Bayes Player-Level Hurdle-ZINB & "
                    "Skellam Distributional Prop Engine with Venn-Abers Lock "
                    "Selector (35-75c)",
           "generated_at": datetime.now().isoformat(timespec="seconds"),
           "band": list(BAND), "seed": SEED, "B_boot": B_BOOT,
           "p_low_thresholds": PLOW_TS, "min_test_n": MIN_TEST_N,
           "spread_max": SPREAD_MAX, "spread_sensitivity": SPREAD_SENS,
           "notes": []}
    legs, gp = load_data()

    pre_registered = []
    for sp in ["NBA", "NHL", "POOLED"]:
        for fn in ["F1", "F2"]:
            for rg in REGIMES:
                for th in PLOW_TS:
                    pre_registered.append(
                        f"{sp}_{fn}_player_eb_zinb_{rg}_plow>={th}")
    res["pre_registered_family"] = {
        "n_planned": len(pre_registered), "cells": pre_registered,
        "note": "Primary multiplicity family: player-level Hierarchical-EB "
                "Hurdle-ZINB Venn-Abers p_low selector cells in the 35-75c "
                "band (spread<=0.05); cells with n>=MIN_TEST_N enter BH/Holm; "
                "regimes {all, zero_infl}; thresholds {0.65,0.75,0.80}; "
                "sports {NBA,NHL,POOLED}; folds {F1,F2}."}

    panel_summary = {}
    fold_diag = []
    model_card = []
    logodds_diag = []
    delta_recs = []
    fold_player = {}     # (sport, fold) -> player-variant band frame
    fold_coarse = {}     # (sport, fold) -> coarse-variant band frame
    fold_beta = {}       # (sport, fold) -> beta-variant band frame

    for sport in SPORTS:
        log(f"=== {sport} ===")
        sub = legs[legs["sport"] == sport]
        gsub = gp[gp["sport"] == sport]
        panel_summary[sport] = {
            "leg_rows": int(len(sub)), "game_rows": int(len(gsub)),
            "seasons": sub["season"].value_counts().to_dict(),
            "markets": sub["market"].value_counts().to_dict(),
            "n_players": int(sub["player_key"].nunique()),
            "date_min": str(sub["date"].min().date()),
            "date_max": str(sub["date"].max().date()),
        }
        for fname, tr_se, te_se in FOLD_DEFS[sport]:
            log(f"{sport} {fname}: train {tr_se} -> test {te_se}")
            tr_gp = gsub[gsub["season"].isin(tr_se)].copy()
            te_gp = gsub[gsub["season"] == te_se].copy()
            tr_legs = sub[sub["season"].isin(tr_se)].copy()
            te_legs = sub[sub["season"] == te_se].copy()
            gid_overlap = set(tr_gp["gid"].astype(str)) & \
                set(te_gp["gid"].astype(str))
            date_overlap = set(tr_gp["date"].dt.strftime("%Y-%m-%d")) & \
                set(te_gp["date"].dt.strftime("%Y-%m-%d"))
            assert len(gid_overlap) == 0, "gid overlap train/test"
            assert len(date_overlap) == 0, "date overlap train/test"
            assert tr_gp["date"].max() < te_gp["date"].min(), "not chronological"
            assert not tr_gp["date"].dt.strftime("%m-%d").isin(BAD_MD).any()
            assert not te_legs["date"].dt.strftime("%m-%d").isin(BAD_MD).any()
            assert len(te_gp) > 0
            zmap, zfallback = zero_rate_map(tr_legs)
            tr_legs["zero_infl"] = apply_zero_infl(tr_legs, zmap, zfallback)
            te_legs["zero_infl"] = apply_zero_infl(te_legs, zmap, zfallback)

            coarse = fit_coarse(tr_gp)
            frames_p, frames_c, frames_b = [], [], []
            n_band = n_sp05 = n_sp06 = 0
            n_zero = n_blow = 0
            for market in HIST_MKTS[sport]:
                trg = tr_gp[tr_gp["market"] == market].copy()
                tel = te_legs[te_legs["market"] == market].copy()
                trl = tr_legs[tr_legs["market"] == market].copy()
                if len(trg) < 100 or len(tel) == 0:
                    log("skip small cell", sport, fname, market,
                        len(trg), len(tel))
                    continue
                pipe = fit_pipeline(trg, sport, market)
                yes = trl[trl["side"].astype(str) == "YES"].reset_index(drop=True)
                oof = oof_yes_p(trg, yes, sport, market)
                y_ov = yes["hit"].values.astype(float)
                use = np.isfinite(oof)
                if use.sum() >= 50 and use.mean() > 0.9:
                    blocks = fit_va(oof[use], y_ov[use])
                    bth = fit_beta_cal(oof[use], y_ov[use])
                    va_mode = "oof_gid_kfold"
                else:
                    p_in = predict_p_over(pipe, yes)
                    blocks = fit_va(p_in, y_ov)
                    bth = fit_beta_cal(p_in, y_ov)
                    va_mode = "insample_fallback"
                    res["notes"].append(
                        f"in-sample VA fallback {sport}/{fname}/{market}")
                p_te = predict_p_over(pipe, tel)
                p0, p1, pv = venn_interval(blocks, p_te)
                p_beta = beta_apply(bth, p_te)
                c_te = predict_coarse(coarse, tel)
                fp = side_frame(tel, p_te, p0, p1, pv, p_beta, c_te,
                                sport, fname, "player")
                fc = side_frame(tel, p_te, p0, p1, pv, p_beta, c_te,
                                sport, fname, "coarse")
                fb = side_frame(tel, p_te, p0, p1, pv, p_beta, c_te,
                                sport, fname, "beta")
                fp_b, nb_, ns5, ns6 = band_filter(fp)
                fc_b = band_filter(fc)[0]
                fb_b = band_filter(fb)[0]
                n_band += nb_; n_sp05 += ns5; n_sp06 += ns6
                n_zero += int(fp_b["zero_infl"].sum()) if len(fp_b) else 0
                n_blow += int(fp_b["blowout"].sum()) if len(fp_b) else 0
                frames_p.append(fp_b); frames_c.append(fc_b); frames_b.append(fb_b)

                yv = tel["hit"].values.astype(float)
                fv = tel["fair"].values.astype(float)
                is_y = (tel["side"].astype(str) == "YES").values
                p_side = np.where(is_y, p_te, 1.0 - p_te)
                pv_side = np.where(is_y, pv, 1.0 - pv)
                resid = logit(np.clip(pv_side, 1e-6, 1 - 1e-6)) - \
                    logit(np.clip(fv, 1e-6, 1 - 1e-6))
                logodds_diag.append({
                    "sport": sport, "fold": fname, "market": market,
                    "n_test_legs": int(len(tel)),
                    "resid_mean": float(np.mean(resid)),
                    "resid_sd": float(np.std(resid)),
                    "corr_resid_vs_outcome_minus_fair": (
                        float(np.corrcoef(resid, yv - fv)[0, 1])
                        if len(tel) > 5 else None),
                    "raw_p_brier": float(np.mean((yv - p_side) ** 2)),
                    "va_p_brier": float(np.mean((yv - pv_side) ** 2)),
                    "fair_brier": float(np.mean((yv - fv) ** 2))})
                model_card.append({
                    "sport": sport, "fold": fname, "market": market,
                    "va_mode": va_mode,
                    "n_train_game_rows": int(len(trg)),
                    "n_test_leg_rows": int(len(tel)),
                    "kappa_z": pipe["eb"]["kappa_z"],
                    "kappa_m": pipe["eb"]["kappa_m"],
                    "z_tier": pipe["eb"]["z_t"], "m_tier": pipe["eb"]["m_t"],
                    "z_league": pipe["eb"]["z_L"], "m_league": pipe["eb"]["m_L"],
                    "nb_alpha": pipe["nb"]["alpha"],
                    "nb_theta_skellam": pipe["nb"]["theta"],
                    "nb_g0": pipe["nb"]["g0"],
                    "nb_gamma": [round(float(v), 5) for v in pipe["nb"]["g"]],
                    "nb_converged": pipe["nb"]["ok"],
                    "hurdle_beta": [round(float(v), 5) for v in pipe["hb"]],
                    "oof_va_rows": int(use.sum()) if use.sum() >= 50 else int(len(yes))})
                log(f"  {sport} {fname} {market}: train_g={len(trg)} "
                    f"test_legs={len(tel)} band={len(fp_b)} "
                    f"alpha={pipe['nb']['alpha']:.3f} "
                    f"theta={pipe['nb']['theta']:.4f} "
                    f"kz={pipe['eb']['kappa_z']:.1f} "
                    f"km={pipe['eb']['kappa_m']:.1f} va={va_mode}")

            fp_all = pd.concat(frames_p, ignore_index=True) if frames_p \
                else pd.DataFrame()
            fc_all = pd.concat(frames_c, ignore_index=True) if frames_c \
                else pd.DataFrame()
            fb_all = pd.concat(frames_b, ignore_index=True) if frames_b \
                else pd.DataFrame()
            fold_player[(sport, fname)] = fp_all
            fold_coarse[(sport, fname)] = fc_all
            fold_beta[(sport, fname)] = fb_all
            fold_diag.append({
                "sport": sport, "fold": fname, "train_seasons": tr_se,
                "test_season": te_se,
                "train_game_rows": int(len(tr_gp)),
                "test_game_rows": int(len(te_gp)),
                "train_leg_rows": int(len(tr_legs)),
                "test_leg_rows": int(len(te_legs)),
                "gid_overlap": int(len(gid_overlap)),
                "date_overlap": int(len(date_overlap)),
                "band_side_rows": int(n_band), "sp05_rows": int(n_sp05),
                "sp06_rows": int(n_sp06), "final_rows": int(len(fp_all)),
                "zero_infl_rate": float(fp_all["zero_infl"].mean())
                if len(fp_all) else None,
                "blowout_rate": float(fp_all["blowout"].mean())
                if len(fp_all) else None,
                "train_nov2829": 0, "test_nov2829": 0})
            log(f"  {sport} {fname} band={n_band} sp05={n_sp05} "
                f"final={len(fp_all)}")

    # ---------------- baselines / comparators / deploy deltas ----------------
    res["baseline"] = []
    res["comparators"] = []
    for fn in ["F1", "F2"]:
        for sp_label in ["NBA", "NHL", "POOLED"]:
            if sp_label == "POOLED":
                parts_p = [fold_player[(s, fn)] for s in SPORTS
                           if len(fold_player.get((s, fn), []))]
                parts_c = [fold_coarse[(s, fn)] for s in SPORTS
                           if len(fold_coarse.get((s, fn), []))]
                parts_b = [fold_beta[(s, fn)] for s in SPORTS
                           if len(fold_beta.get((s, fn), []))]
            else:
                parts_p = [fold_player.get((sp_label, fn), pd.DataFrame())]
                parts_c = [fold_coarse.get((sp_label, fn), pd.DataFrame())]
                parts_b = [fold_beta.get((sp_label, fn), pd.DataFrame())]
            dp = pd.concat([p for p in parts_p if len(p)], ignore_index=True) \
                if any(len(p) for p in parts_p) else pd.DataFrame()
            dc = pd.concat([p for p in parts_c if len(p)], ignore_index=True) \
                if any(len(p) for p in parts_c) else pd.DataFrame()
            db = pd.concat([p for p in parts_b if len(p)], ignore_index=True) \
                if any(len(p) for p in parts_b) else pd.DataFrame()
            if len(dp):
                res["baseline"].append(eval_cell(
                    add_fees(dp), f"{sp_label}_{fn}_all_band",
                    {"sport": sp_label, "fold": fn, "variant": "player_eb_zinb",
                     "regime": "all", "threshold": None, "kind": "baseline"}))
            if len(dc):
                res["comparators"].append(eval_cell(
                    add_fees(dc), f"{sp_label}_{fn}_coarse_zinb_band",
                    {"sport": sp_label, "fold": fn, "variant": "coarse_zinb",
                     "regime": "all", "threshold": None,
                     "kind": "comparator"}))
            if len(db):
                res["comparators"].append(eval_cell(
                    add_fees(db), f"{sp_label}_{fn}_beta_cal_band",
                    {"sport": sp_label, "fold": fn, "variant": "beta_cal",
                     "regime": "all", "threshold": None,
                     "kind": "comparator"}))
            if len(dp) and len(dc):
                dblk = delta_block(add_fees(dp), add_fees(dc), sp_label, fn)
                if dblk:
                    delta_recs.append(dblk)

    res["deploy_deltas"] = delta_recs
    log("delta blocks", len(delta_recs))

    # ---------------- selector cells (pre-registered family) ----------------
    res["selector_cells"] = []
    lookup = {}
    for sp_label in ["NBA", "NHL", "POOLED"]:
        for fn in ["F1", "F2"]:
            if sp_label == "POOLED":
                parts = [fold_player[(s, fn)] for s in SPORTS
                         if len(fold_player.get((s, fn), []))]
                d_all = pd.concat([p for p in parts if len(p)],
                                  ignore_index=True) if parts else pd.DataFrame()
            else:
                d_all = fold_player.get((sp_label, fn), pd.DataFrame())
            if not len(d_all):
                continue
            for rg in REGIMES:
                dr = d_all if rg == "all" else d_all[d_all[rg]]
                for th in PLOW_TS:
                    sub = dr[dr["p_low"] >= th]
                    name = f"{sp_label}_{fn}_player_eb_zinb_{rg}_plow>={th}"
                    rec = eval_cell(
                        add_fees(sub), name,
                        {"sport": sp_label, "fold": fn,
                         "variant": "player_eb_zinb", "regime": rg,
                         "threshold": th, "kind": "selector"})
                    res["selector_cells"].append(rec)
                    lookup[name] = rec

    fam = [c for c in res["selector_cells"]
           if c.get("n", 0) >= MIN_TEST_N and c.get("roi_taker_p_gt0") is not None]
    p_roi = np.array([c["roi_taker_p_gt0"] for c in fam], float)
    q_roi, h_roi = bh_holm(p_roi)
    p_edge = np.array([c.get("edge_ask_p_gt0", np.nan) for c in fam], float)
    q_edge, h_edge = bh_holm(p_edge)
    for i, c in enumerate(fam):
        c["roi_taker_bh_q"] = float(q_roi[i])
        c["roi_taker_holm_p"] = float(h_roi[i])
        if np.isfinite(q_edge[i]):
            c["edge_ask_bh_q"] = float(q_edge[i])
            c["edge_ask_holm_p"] = float(h_edge[i])
    res["multiplicity"] = {
        "family_planned": len(pre_registered),
        "family_tested_n_ge_min": len(fam),
        "min_bh_q_roi": float(np.nanmin(q_roi)) if len(q_roi) else None,
        "min_holm_p_roi": float(np.nanmin(h_roi)) if len(h_roi) else None,
        "bh_q_le_0.05_roi": int(np.sum(q_roi <= 0.05)) if len(q_roi) else 0,
        "holm_le_0.05_roi": int(np.sum(h_roi <= 0.05)) if len(h_roi) else 0,
        "min_bh_q_edge_ask": float(np.nanmin(q_edge)) if len(q_edge) else None,
        "bh_q_le_0.05_edge_ask": int(np.sum(q_edge <= 0.05))
        if len(q_edge) else 0}
    log("selector family tested", len(fam),
        "min q", res["multiplicity"]["min_bh_q_roi"])

    # ---------------- F3 Dec-2026 forward (zero-refit) ----------------
    log("fitting F3-frozen pipelines on all historical seasons...")
    f3_pipes, f3_blocks, f3_betas = {}, {}, {}
    for sport in SPORTS:
        for market in HIST_MKTS[sport]:
            trg = gp[(gp["sport"] == sport) & (gp["market"] == market)].copy()
            if len(trg) < 100:
                continue
            pipe = fit_pipeline(trg, sport, market)
            trl = legs[(legs["sport"] == sport) &
                       (legs["market"] == market)].copy()
            yes = trl[trl["side"].astype(str) == "YES"].reset_index(drop=True)
            oof = oof_yes_p(trg, yes, sport, market)
            y_ov = yes["hit"].values.astype(float)
            use = np.isfinite(oof)
            if use.sum() >= 50 and use.mean() > 0.9:
                f3_blocks[(sport, market)] = fit_va(oof[use], y_ov[use])
                f3_betas[(sport, market)] = fit_beta_cal(oof[use], y_ov[use])
            else:
                p_in = predict_p_over(pipe, yes)
                f3_blocks[(sport, market)] = fit_va(p_in, y_ov)
                f3_betas[(sport, market)] = fit_beta_cal(p_in, y_ov)
                res["notes"].append(f"in-sample VA fallback F3 {sport}/{market}")
            f3_pipes[(sport, market)] = pipe
            model_card.append({
                "sport": sport, "fold": "F3_frozen", "market": market,
                "va_mode": "oof_gid_kfold" if use.sum() >= 50 else "insample",
                "n_train_game_rows": int(len(trg)),
                "kappa_z": pipe["eb"]["kappa_z"],
                "kappa_m": pipe["eb"]["kappa_m"],
                "z_tier": pipe["eb"]["z_t"], "m_tier": pipe["eb"]["m_t"],
                "z_league": pipe["eb"]["z_L"], "m_league": pipe["eb"]["m_L"],
                "nb_alpha": pipe["nb"]["alpha"],
                "nb_theta_skellam": pipe["nb"]["theta"],
                "nb_g0": pipe["nb"]["g0"],
                "nb_gamma": [round(float(v), 5) for v in pipe["nb"]["g"]],
                "nb_converged": pipe["nb"]["ok"],
                "hurdle_beta": [round(float(v), 5) for v in pipe["hb"]],
                "oof_va_rows": int(use.sum())})
            log(f"  F3 {sport} {market}: g={len(trg)} "
                f"alpha={pipe['nb']['alpha']:.3f} "
                f"theta={pipe['nb']['theta']:.4f}")

    zf_map, zf_fb = zero_rate_map(legs)
    fwd, fwd_meta = build_forward(gp, f3_pipes, f3_blocks, f3_betas,
                                  zf_map, zf_fb)
    fwd_cells = []
    if len(fwd):
        fwd = add_fees(fwd)
        fwd_cells.append(eval_cell(
            fwd, "FWD_Dec2026_all_band",
            {"sport": "POOLED", "fold": "FWD_Dec2026",
             "variant": "player_eb_zinb", "regime": "all",
             "threshold": None, "kind": "forward_baseline"}))
        for sp, g in list(fwd.groupby("sport")) + [("POOLED", fwd)]:
            for rg in REGIMES:
                gr = g if rg == "all" else g[g[rg]]
                for th in PLOW_TS:
                    sub = gr[gr["p_low"] >= th]
                    rec = eval_cell(
                        add_fees(sub), f"FWD_{sp}_{rg}_plow>={th}",
                        {"sport": sp, "fold": "FWD_Dec2026",
                         "variant": "player_eb_zinb", "regime": rg,
                         "threshold": th, "kind": "forward_selector"})
                    fwd_cells.append(rec)
    res["forward"] = {"meta": fwd_meta, "cells": fwd_cells,
                      "note": "Zero-refit Dec 1-23 2026 real Kalshi asks. "
                              "Pipelines/VA/beta frozen on all pre-forward "
                              "histories; player priors frozen at last "
                              "pre-forward game; regime features (b2b/spread/"
                              "pace) unavailable forward -> neutral 0. "
                              "Mapped markets: NBA points/rebounds/assists/"
                              "threes, NHL points."}
    log("forward rows", fwd_meta.get("n_final"),
        "cells", len(fwd_cells))

    # ---------------- gates ----------------
    def delta_hi_neg(scope, fold, key):
        for d in delta_recs:
            if d["scope"] == scope and d["fold"] == fold:
                ci = d[key].get("date_ci") or {}
                return bool(ci.get("hi") is not None and ci["hi"] < 0)
        return False

    deploy_checks = {}
    deployable = True
    for fold in ["F1", "F2"]:
        for key in ["d_brier_fair", "d_brier_coarse", "d_ll_fair",
                    "d_ll_coarse"]:
            ok = delta_hi_neg("POOLED", fold, key)
            deploy_checks[f"{fold}:{key}"] = ok
            deployable = deployable and ok
    res["deploy_checks"] = deploy_checks

    fwd_lookup = {c["cell"]: c for c in fwd_cells}
    edge_candidates = []
    for sp_label in ["NBA", "NHL", "POOLED"]:
        for rg in REGIMES:
            for th in PLOW_TS:
                c1 = lookup.get(f"{sp_label}_F1_player_eb_zinb_{rg}_plow>={th}")
                c2 = lookup.get(f"{sp_label}_F2_player_eb_zinb_{rg}_plow>={th}")
                if not c1 or not c2:
                    continue
                if c1.get("n", 0) < MIN_TEST_N or c2.get("n", 0) < MIN_TEST_N:
                    continue
                ok1 = (c1.get("realized_hit_rate", 0) >= 0.80 and
                       c1.get("roi_taker_pct", -1) > 0 and
                       c1.get("roi_taker_bh_q", 1) <= 0.05)
                ok2 = (c2.get("realized_hit_rate", 0) >= 0.80 and
                       c2.get("roi_taker_pct", -1) > 0 and
                       c2.get("roi_taker_bh_q", 1) <= 0.05)
                if not (ok1 and ok2):
                    continue
                fcell = fwd_lookup.get(f"FWD_{sp_label}_{rg}_plow>={th}")
                if fcell is None:
                    fcell = fwd_lookup.get(f"FWD_POOLED_{rg}_plow>={th}")
                fwd_ok = bool(fcell and fcell.get("n", 0) > 0 and
                              fcell.get("roi_taker_pct") is not None and
                              fcell["roi_taker_pct"] >= 0)
                edge_candidates.append({
                    "sport": sp_label, "regime": rg, "threshold": th,
                    "F1_cell": c1["cell"], "F2_cell": c2["cell"],
                    "F1_n": c1["n"], "F2_n": c2["n"],
                    "F1_hit": c1.get("realized_hit_rate"),
                    "F2_hit": c2.get("realized_hit_rate"),
                    "F1_roi_pct": c1.get("roi_taker_pct"),
                    "F2_roi_pct": c2.get("roi_taker_pct"),
                    "F1_bh_q": c1.get("roi_taker_bh_q"),
                    "F2_bh_q": c2.get("roi_taker_bh_q"),
                    "forward_cell": fcell["cell"] if fcell else None,
                    "forward_n": fcell.get("n") if fcell else 0,
                    "forward_roi_pct": fcell.get("roi_taker_pct")
                    if fcell else None,
                    "forward_nonneg": fwd_ok})
    edge = bool(any(e["forward_nonneg"] for e in edge_candidates))
    if edge:
        verdict = "EDGE"
    elif deployable:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    res["deploy_candidates"] = [{
        "scope": d["scope"], "fold": d["fold"], "n": d["n"],
        "brier_player": d["brier_player"], "brier_fair": d["brier_fair"],
        "brier_coarse": d["brier_coarse"],
        "d_brier_fair": d["d_brier_fair"],
        "d_brier_coarse": d["d_brier_coarse"],
        "d_ll_fair": d["d_ll_fair"], "d_ll_coarse": d["d_ll_coarse"],
        "logloss_player": d["logloss_player"],
        "logloss_fair": d["logloss_fair"],
        "logloss_coarse": d["logloss_coarse"]}
        for d in delta_recs]
    res["edge_candidates"] = edge_candidates
    res["panel_summary"] = panel_summary
    res["fold_diag"] = fold_diag
    res["model_card"] = model_card
    res["logodds_residual_diag"] = logodds_diag
    res["gate"] = {
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deployable,
        "n_edge_candidates_F1F2_replicated": len(edge_candidates),
        "n_edge_candidates_with_forward_nonneg": int(
            sum(e["forward_nonneg"] for e in edge_candidates)),
        "edge_rule": "player-level Hurdle-ZINB p_low selector in 35-75c: "
                     "realized hit>=80% AND post-fee taker ROI>0 AND BH "
                     "q<=0.05 replicated in BOTH F1 and F2, plus non-negative "
                     "Dec-2026 forward taker ROI for the matched cell",
        "deploy_rule": "pooled NBA+NHL: player-level Hurdle-ZINB beats BOTH "
                       "market fair AND coarse FBQ-350 hurdle-ZINB on OOS "
                       "Brier AND log-loss in BOTH F1 and F2 with paired "
                       "date-clustered 95% CI hi<0 (8/8 checks)"}
    res["limitations"] = [
        "Historical asks in fs_parlay_legs are sportsbook-implied probability "
        "proxies (price_source translated_main_fair / consensus_main / "
        "book_contract), not executable Kalshi asks; only the Dec 2026 "
        "forward panel has real Kalshi asks (price_source=kalshi_ask).",
        "Liquidity filter replicates FBQ-350: one-sided ask-fair<=0.05 "
        "(sensitivity <=0.06 in fold_diag); forward file has fair==ask so "
        "spread is ~0.",
        "Role tier: position/minutes columns are absent from fs_parlay_legs; "
        "hierarchy player -> usage tercile (train-period mean stat) -> league "
        "is used instead; NBA minutes-risk enters the hurdle via prior "
        "pct_min24 feature.",
        "NHL player team/home is not directly joinable (fs_nhl_dataset names "
        "mostly empty); teams resolved by gid-intersection for 73.3% of "
        "rows; unresolved rows get neutral margin 0. NHL margin in goals = "
        "+/-1.5*logit(home ML) (scale absorbed by fitted Skellam theta).",
        "NBA game totals are unavailable in allowed files; Skellam uses "
        "league-constant T=224 with signed team margin from "
        "spread_proxy_home (= expected home margin, positive=home favored, "
        "verified corr 0.93 vs home net-rating diff).",
        "Nov 28-29 excluded from all fitting/evaluation; strict seasonal "
        "walk-forward with asserted zero gid and date overlap.",
        "Forward panel has no b2b/spread/pace/minutes features; those enter "
        "as neutral 0 and only player-prior offsets + frozen coefficients "
        "drive Dec-2026 predictions (documented zero-refit limitation).",
        "Venn-Abers blocks are cross-fitted by gid GroupKFold on train "
        "legs (same convention as FBQ-350); OOF features are causal "
        "expanding histories, but fold assignment is not chronological."]

    write_json(res, OUT_JSON)
    log("wrote", OUT_JSON, "verdict", verdict)
    write_report(res)
    append_master(res)
    log("done")


# ---------------------------------------------------------------------------
# Markdown report + MASTER_FINDINGS append
# ---------------------------------------------------------------------------
def _fmt(v, nd=4):
    if v is None:
        return "n/a"
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(_fmt(x, nd) for x in v) + "]"
    if isinstance(v, dict):
        return str({k: _fmt(x, nd) for k, x in v.items()})
    if isinstance(v, float):
        if not np.isfinite(v):
            return "n/a"
        return f"{v:.{nd}f}"
    return str(v)


def _cell_rows(res, kinds):
    rows = [c for c in res.get("selector_cells", []) + res.get("comparators", [])
            + res.get("baseline", []) if c.get("kind") in kinds]
    return rows


def write_report(res):
    L = []
    A = L.append
    A(f"# {res['study']} {res['title']}")
    A("")
    A(f"Generated: {res['generated_at']}  |  Band: {res['band']}c  |  "
      f"seed={res['seed']} B={res['B_boot']}  |  p_low thresholds: "
      f"{res['p_low_thresholds']}  |  spread<= {res['spread_max']} "
      f"(sensitivity {res['spread_sensitivity']})")
    A("")
    g = res["gate"]
    A(f"## Verdict: {g['verdict']}")
    A("")
    A(f"- EDGE = {g['EDGE']} (candidates passing F1+F2 replicated gate: "
      f"{g['n_edge_candidates_F1F2_replicated']}, of which with non-negative "
      f"Dec-2026 forward taker ROI: "
      f"{g['n_edge_candidates_with_forward_nonneg']})")
    A(f"- DEPLOYABLE_FIX = {g['DEPLOYABLE_FIX']} "
      f"(checks: {res.get('deploy_checks')})")
    A(f"- EDGE rule: {g['edge_rule']}")
    A(f"- DEPLOY rule: {g['deploy_rule']}")
    A("")
    A("## 1. Design (pre-registered)")
    A("")
    A("Player-level Hurdle-ZINB distributional prop engine: empirical-Bayes "
      "shrunk zero-rate and count-mean priors (player -> usage-tercile -> "
      "league; kappa_z beta-binomial, kappa_m gamma-Poisson marginal ML), "
      "NB2 count core with analytic-skellam margin tilt theta "
      "(A=(T+m)/2, B=(T-m)/2), IRLS-logistic hurdle with logit(z_shrunk) "
      "offset, Venn-Abers OOF p_low selector over the 35-75c band "
      "(one-sided ask-fair<=0.05). Coarse comparator replicates the FBQ-350 "
      "(market,line)-keyed hurdle-ZINB. Folds: F1 2023-24->2024-25, F2 "
      "2023-24+2024-25->2025-26, both sports, asserted zero gid/date overlap "
      "and strict chronology; Nov 28-29 excluded throughout; exact Kalshi "
      "ceil fees (taker 7%, maker 1.75%); B=1000 date- and gid-clustered "
      "bootstrap; BH+Holm over the pre-registered family.")
    A("")
    pr = res["pre_registered_family"]
    A(f"Pre-registered family: n_planned={pr['n_planned']} "
      f"(sport x fold x regime x threshold). {pr['note']}")
    A("")
    A("## 2. Panels and fold diagnostics")
    A("")
    A("| sport | leg rows | game rows | players | seasons | date range |")
    A("|---|---|---|---|---|---|")
    for sp, s in res.get("panel_summary", {}).items():
        A(f"| {sp} | {s['leg_rows']} | {s['game_rows']} | {s['n_players']} | "
          f"{s['seasons']} | {s['date_min']}..{s['date_max']} |")
    A("")
    A("| sport | fold | train/test legs | band | sp<=0.05 | final | "
      "zero_infl | blowout | gid/date overlap |")
    A("|---|---|---|---|---|---|---|---|---|")
    for d in res.get("fold_diag", []):
        A(f"| {d['sport']} | {d['fold']} | {d['train_leg_rows']}/"
          f"{d['test_leg_rows']} | {d['band_side_rows']} | {d['sp05_rows']} | "
          f"{d['final_rows']} | {_fmt(d['zero_infl_rate'])} | "
          f"{_fmt(d['blowout_rate'])} | {d['gid_overlap']}/"
          f"{d['date_overlap']} |")
    A("")
    A("## 3. OOS calibration diagnostics (raw p_over vs fair)")
    A("")
    A("| sport | fold | market | n | raw Brier | VA Brier | fair Brier | resid mean/sd | corr(resid, y-fair) |")
    A("|---|---|---|---|---|---|---|---|---|")
    for d in res.get("logodds_residual_diag", []):
        A(f"| {d['sport']} | {d['fold']} | {d['market']} | "
          f"{d['n_test_legs']} | {_fmt(d['raw_p_brier'])} | "
          f"{_fmt(d.get('va_p_brier'))} | {_fmt(d['fair_brier'])} | "
          f"{_fmt(d['resid_mean'])}/{_fmt(d['resid_sd'])} | "
          f"{_fmt(d['corr_resid_vs_outcome_minus_fair'])} |")
    A("")
    A("## 4. Baselines and comparators (band, all rows)")
    A("")
    A("| cell | kind | n | hit | Brier model/fair | LL model/fair | taker ROI% | "
      "BH q (ROI) |")
    A("|---|---|---|---|---|---|---|---|")
    for c in res.get("baseline", []) + res.get("comparators", []):
        A(f"| {c['cell']} | {c.get('kind')} | {c.get('n')} | "
          f"{_fmt(c.get('realized_hit_rate'))} | "
          f"{_fmt(c.get('brier_model'))}/{_fmt(c.get('brier_market_fair'))} | "
          f"{_fmt(c.get('logloss_model'))}/{_fmt(c.get('logloss_market_fair'))} | "
          f"{_fmt(c.get('roi_taker_pct'), 2)} | "
          f"{_fmt(c.get('roi_taker_bh_q'))} |")
    A("")
    A("## 5. Deploy deltas: player EB-ZINB vs fair vs coarse (paired, "
      "date-clustered CI primary)")
    A("")
    A("| scope | fold | n | Brier p/f/c | d vs fair [CI] | d vs coarse [CI] | "
      "LL p/f/c | dLL vs fair [CI] | dLL vs coarse [CI] |")
    A("|---|---|---|---|---|---|---|---|---|")
    for d in res.get("deploy_deltas", []):
        bf = d["d_brier_fair"]; bc = d["d_brier_coarse"]
        lf = d["d_ll_fair"]; lc = d["d_ll_coarse"]
        A(f"| {d['scope']} | {d['fold']} | {d['n']} | "
          f"{_fmt(d['brier_player'])}/{_fmt(d['brier_fair'])}/"
          f"{_fmt(d['brier_coarse'])} | {_fmt(bf['point'])} "
          f"[{_fmt((bf.get('date_ci') or {}).get('lo'))}, "
          f"{_fmt((bf.get('date_ci') or {}).get('hi'))}] | "
          f"{_fmt(bc['point'])} "
          f"[{_fmt((bc.get('date_ci') or {}).get('lo'))}, "
          f"{_fmt((bc.get('date_ci') or {}).get('hi'))}] | "
          f"{_fmt(d['logloss_player'])}/{_fmt(d['logloss_fair'])}/"
          f"{_fmt(d['logloss_coarse'])} | {_fmt(lf['point'])} "
          f"[{_fmt((lf.get('date_ci') or {}).get('lo'))}, "
          f"{_fmt((lf.get('date_ci') or {}).get('hi'))}] | "
          f"{_fmt(lc['point'])} "
          f"[{_fmt((lc.get('date_ci') or {}).get('lo'))}, "
          f"{_fmt((lc.get('date_ci') or {}).get('hi'))}] |")
    A("")
    A("## 6. Pre-registered selector cells (player EB-ZINB, 35-75c, spread<=0.05)")
    A("")
    A("| cell | n | hit | ask | model p | taker ROI% | p>0 | BH q | "
      "Holm p | edge>p0 |")
    A("|---|---|---|---|---|---|---|---|---|---|")
    for c in res.get("selector_cells", []):
        A(f"| {c['cell']} | {c.get('n')} | {_fmt(c.get('realized_hit_rate'))} | "
          f"{_fmt(c.get('mean_ask'))} | {_fmt(c.get('mean_model_p'))} | "
          f"{_fmt(c.get('roi_taker_pct'), 2)} | "
          f"{_fmt(c.get('roi_taker_p_gt0'))} | "
          f"{_fmt(c.get('roi_taker_bh_q'))} | "
          f"{_fmt(c.get('roi_taker_holm_p'))} | "
          f"{_fmt(c.get('edge_ask_p_gt0'))} |")
    A("")
    m = res["multiplicity"]
    A(f"Multiplicity: family_planned={m['family_planned']}, tested n>="
      f"{res['min_test_n']}={m['family_tested_n_ge_min']}; min BH q (ROI)="
      f"{_fmt(m['min_bh_q_roi'])}, BH q<=0.05 count="
      f"{m['bh_q_le_0.05_roi']}, min Holm p={_fmt(m['min_holm_p_roi'])}, "
      f"Holm<=0.05 count={m['holm_le_0.05_roi']}; min BH q (edge>p0)="
      f"{_fmt(m['min_bh_q_edge_ask'])}, BH q<=0.05 count="
      f"{m['bh_q_le_0.05_edge_ask']}.")
    A("")
    A("## 7. F3 Dec-2026 forward real-ask sanity check (zero-refit)")
    A("")
    fm = res["forward"]["meta"]
    A(f"Window {fm.get('date_min')}..{fm.get('date_max')}; band rows="
      f"{fm.get('n_band')}, spread<=0.05 rows={fm.get('n_sp05')}, "
      f"final side rows={fm.get('n_final')}, by sport="
      f"{fm.get('by_sport')}. {res['forward']['note']}")
    A("")
    A("| cell | n | hit | ask | taker ROI% | p>0 | Brier model/fair |")
    A("|---|---|---|---|---|---|---|")
    for c in res["forward"]["cells"]:
        A(f"| {c['cell']} | {c.get('n')} | {_fmt(c.get('realized_hit_rate'))} | "
          f"{_fmt(c.get('mean_ask'))} | {_fmt(c.get('roi_taker_pct'), 2)} | "
          f"{_fmt(c.get('roi_taker_p_gt0'))} | "
          f"{_fmt(c.get('brier_model'))}/{_fmt(c.get('brier_market_fair'))} |")
    A("")
    if res.get("edge_candidates"):
        A("### Edge candidates (F1+F2 replicated gate)")
        A("")
        for e in res["edge_candidates"]:
            A(f"- {e['sport']}/{e['regime']}/plow>={e['threshold']}: "
              f"F1 n={e['F1_n']} hit={_fmt(e['F1_hit'])} ROI="
              f"{_fmt(e['F1_roi_pct'], 2)}% q={_fmt(e['F1_bh_q'])}; "
              f"F2 n={e['F2_n']} hit={_fmt(e['F2_hit'])} ROI="
              f"{_fmt(e['F2_roi_pct'], 2)}% q={_fmt(e['F2_bh_q'])}; "
              f"forward {e['forward_cell']} n={e['forward_n']} ROI="
              f"{_fmt(e['forward_roi_pct'], 2)}% nonneg="
              f"{e['forward_nonneg']}")
        A("")
    A("## 8. Model card (fit diagnostics)")
    A("")
    A("| sport | fold | market | train_g | kz | km | alpha | theta | "
      "hurdle beta | VA mode |")
    A("|---|---|---|---|---|---|---|---|---|---|")
    for c in res.get("model_card", []):
        A(f"| {c['sport']} | {c['fold']} | {c['market']} | "
          f"{c['n_train_game_rows']} | {_fmt(c['kappa_z'], 1)} | "
          f"{_fmt(c['kappa_m'], 1)} | {_fmt(c['nb_alpha'])} | "
          f"{_fmt(c['nb_theta_skellam'])} | {c['hurdle_beta']} | "
          f"{c['va_mode']} |")
    A("")
    A("## 9. Limitations")
    A("")
    for s in res.get("limitations", []):
        A(f"- {s}")
    for s in res.get("notes", []):
        A(f"- NOTE: {s}")
    A("")
    A("## 10. Artifacts")
    A("")
    A("- `fbq373_hierarchical_eb_player_hurdle_zinb_skellam_lock_selector.py` "
      "- this script (read-only parquet inputs only; no SQLite opened; no "
      "bets/APIs/secrets/live processes; no raw prediction dumps retained).")
    A("- `fbq373_hierarchical_eb_player_hurdle_zinb_skellam_lock_selector.json` "
      "- full machine-readable results.")
    A("- `fbq373_hierarchical_eb_player_hurdle_zinb_skellam_lock_selector.md` "
      "- this report.")
    A("")
    txt = "\n".join(L) + "\n"
    with open(OUT_MD, "w") as f:
        f.write(txt)
    log("wrote", OUT_MD)


def append_master(res):
    g = res["gate"]
    m = res["multiplicity"]
    pr = res["pre_registered_family"]
    fwd_best = None
    for c in res["forward"]["cells"]:
        if c.get("n", 0) >= 10 and c.get("kind") == "forward_selector":
            if fwd_best is None or (c.get("roi_taker_pct") or -9e9) > \
                    (fwd_best.get("roi_taker_pct") or -9e9):
                fwd_best = c
    lines = [
        f"## FBQ-373 verified summary (2026-12-23)",
        f"1. **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, "
        f"DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); player-level Hurdle-ZINB "
        f"(EB priors player->usage-tercile->league, NB2 + Skellam margin "
        f"tilt, logistic hurdle) with Venn-Abers p_low lock selector in "
        f"35-75c (spread<=0.05), F1/F2 strict walk-forward both sports, "
        f"Nov 28-29 excluded, B=1000 date+gid clustered bootstrap, exact "
        f"Kalshi ceil fees, read-only parquets only.",
        f"2. **Pre-registered family:** planned={pr['n_planned']}, tested "
        f"(n>=10)={m['family_tested_n_ge_min']}, BH q<=0.05 ROI="
        f"{m['bh_q_le_0.05_roi']}, Holm<=0.05={m['holm_le_0.05_roi']}, min "
        f"BH q={_fmt(m['min_bh_q_roi'], 4)}, min BH q edge>p0="
        f"{_fmt(m['min_bh_q_edge_ask'], 4)}; deploy checks="
        f"{res.get('deploy_checks')}.",
        f"3. **Deploy deltas (POOLED, player EB-ZINB vs fair vs coarse "
        f"FBQ-350):** " + "; ".join(
            f"{d['fold']} n={d['n']} dBrier fair="
            f"{_fmt(d['d_brier_fair']['point'], 5)} CI="
            f"{_fmt((d['d_brier_fair'].get('date_ci') or {}).get('lo'), 5)}"
            f"..{_fmt((d['d_brier_fair'].get('date_ci') or {}).get('hi'), 5)}"
            f" coarse={_fmt(d['d_brier_coarse']['point'], 5)} CI="
            f"{_fmt((d['d_brier_coarse'].get('date_ci') or {}).get('lo'), 5)}"
            f"..{_fmt((d['d_brier_coarse'].get('date_ci') or {}).get('hi'), 5)}"
            for d in res.get("deploy_deltas", [])
            if d.get("scope") == "POOLED") + ".",
        f"4. **F3 Dec-2026 real Kalshi asks (zero-refit):** band rows="
        f"{res['forward']['meta'].get('n_band')}, final="
        f"{res['forward']['meta'].get('n_final')}; best forward selector "
        f"cell n>=10: " + (
            f"{fwd_best['cell']} n={fwd_best['n']} hit="
            f"{_fmt(fwd_best.get('realized_hit_rate'))} taker ROI="
            f"{_fmt(fwd_best.get('roi_taker_pct'), 2)}%" if fwd_best
            else "none with n>=10") + "; edge candidates passing F1+F2 "
        f"replicated gate={g['n_edge_candidates_F1F2_replicated']} "
        f"(forward nonneg={g['n_edge_candidates_with_forward_nonneg']}).",
        f"5. **Artifacts:** `fbq373_hierarchical_eb_player_hurdle_zinb_"
        f"skellam_lock_selector.py/.json/.md`; read-only parquet inputs "
        f"only, no SQLite opened, no raw prediction dumps retained, no "
        f"bets/APIs/secrets/live processes, no git push.",
    ]
    with open(MASTER, "a") as f:
        f.write("\n" + "\n".join(lines) + "\n")
    log("appended", MASTER)


if __name__ == "__main__":
    main()
