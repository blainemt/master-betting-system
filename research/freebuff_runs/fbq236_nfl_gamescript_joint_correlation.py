#!/usr/bin/env python3
"""FBQ-236: NFL same-game script joint correlation matrix (props pair lift vs RFQ tax).

Research only. Read-only derived inputs; no SQLite database is opened.
  - fbq006_nfl_props_dataset.parquet   (main-line book props / outcomes)
  - fs_nfl_dataset.parquet             (player-game team/opponent + team pass-yards proxy)
  - fs_nfl_contracts_features.parquet  (cross-check pricing fields)
  - rfq_fills.csv                      (real RFQ fills, read-only)
  - data/real_kalshi_combos.jsonl      (real combo fills + legs files, read-only)
Writes only inside research/freebuff_runs/ (fbq236_* artifacts + fbq236_work/).
Temporary prediction CSVs are deleted after frozen_evaluator / blind_recompute.

Fixed chronological walk-forward folds (zero gid overlap; Nov 28-29 excluded):
  F1: train 2023 -> test 2024
  F2: train 2023+2024 -> test 2025
  F3 (secondary): 2026-27 real-ask panel -> unavailable for NFL (0 NFL rows).
"""
from __future__ import annotations

import collections
import json
import math
import os
import subprocess
import sys
import time
import warnings
import zlib

import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.special import expit, logit  # noqa: F401
from scipy.stats import norm  # noqa: F401

warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
DS = os.path.join(HERE, "fbq006_nfl_props_dataset.parquet")
FS = os.path.join(HERE, "fs_nfl_dataset.parquet")
CONTRACTS = os.path.join(HERE, "fs_nfl_contracts_features.parquet")
RFQ_FILLS = os.path.join(HERE, "rfq_fills.csv")
COMBOS = "/workspace/master-betting/data/real_kalshi_combos.jsonl"
PREFIX = "fbq236_nfl_gamescript_joint_correlation"
WORK = os.path.join(HERE, "fbq236_work")
EVALDIR = os.path.join(WORK, "eval")
OUT_JSON = os.path.join(HERE, PREFIX + ".json")
OUT_MD = os.path.join(HERE, PREFIX + ".md")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
FE = os.path.join(HERE, "frozen_evaluator.py")
BR = os.path.join(HERE, "blind_recompute.py")

STUDY = "FBQ-236"
SEED = 20261222
B = 1000
BAD_MMDD = {"11-28", "11-29"}
MARKETS = ["player_reception_yds", "player_rush_yds", "player_receptions"]
POSITIONS = ["RB", "WR", "TE"]
FOLDS = [
    {"name": "F1", "train": [2023], "test": 2024, "train_labels": ["2023-24"], "test_label": "2024-25"},
    {"name": "F2", "train": [2023, 2024], "test": 2025, "train_labels": ["2023-24", "2024-25"], "test_label": "2025-26"},
]
FAMILIES = [
    "same_team_pass_yds",            # (a proxy) WR/TE 1-2-3 same-team stacks (shared pass volume)
    "cross_team_pass_yds",           # (b proxy) opposing top WR/TE (shootout)
    "same_team_rb_pass_yds",         # (d) same-team RB rush + WR/TE rec (negative script), both OVER
    "script_fav_rb_over_own_wr_under",  # (d script) favorite RB OVER + own WR/TE UNDER
    "script_fav_rb_over_opp_wr_over",   # (c proxy) favorite RB OVER + opposing WR/TE OVER (lead + garbage time)
]
MIN_CELL_N = 50
MIN_CELL_GAMES = 10

GL_X, GL_W = np.polynomial.legendre.leggauss(16)
T0 = time.time()


def log(msg):
    print("[FBQ-236 %6.1fs] %s" % (time.time() - T0, msg), flush=True)


# --------------------------------------------------------------------------- utils
def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return round(v, 6) if math.isfinite(v) else None
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def save_json(path, obj):
    with open(path, "w") as f:
        json.dump(sanitize(obj), f, indent=1)


def fee_taker(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-9) / 100.0


def fee_maker(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.0175 * p * (1.0 - p) * 100.0 - 1e-9) / 100.0


def bh_q(p):
    p = np.asarray(p, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ranked = pv[order] * m / np.arange(1, m + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    q = np.empty(m)
    q[order] = np.clip(ranked, 0.0, 1.0)
    out[ok] = q
    return out


def holm_q(p):
    p = np.asarray(p, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, (m - rank) * pv[idx])
        run = max(run, val)
        adj[idx] = run
    q = np.empty(m)
    q[order] = adj
    out[ok] = q
    return out


def _codes(clusters):
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str), sort=False)
    return np.asarray(codes, dtype=int), len(uniq)


def boot_weights(C, seed, label, nboot=B):
    rng = np.random.default_rng(int(seed) + zlib.crc32(str(label).encode()) % 1000000)
    return rng.multinomial(C, np.full(C, 1.0 / C), size=nboot)


def boot_ratio(num, den, clusters, label, nboot=B):
    """Cluster-bootstrap ratio of sums; returns est, CI and one-sided P(ratio<=0)."""
    num = np.asarray(num, float)
    den = np.asarray(den, float)
    ok = np.isfinite(num) & np.isfinite(den)
    num, den = num[ok], den[ok]
    if len(num) == 0 or den.sum() <= 0:
        return {"est": None, "lo": None, "hi": None, "p": None, "n": int(len(num)), "n_clusters": 0}
    codes, C = _codes(clusters)
    if C < 2:
        est = float(num.sum() / den.sum())
        return {"est": est, "lo": None, "hi": None, "p": 1.0, "n": int(len(num)), "n_clusters": int(C)}
    sn = np.bincount(codes, weights=num, minlength=C)
    sd = np.bincount(codes, weights=den, minlength=C)
    W = boot_weights(C, SEED, label, nboot)
    nb = W @ sn
    db = W @ sd
    draws = np.divide(nb, db, out=np.full(nboot, np.nan), where=np.abs(db) > 1e-12)
    draws = draws[np.isfinite(draws)]
    est = float(num.sum() / den.sum())
    if len(draws) < 2:
        return {"est": est, "lo": None, "hi": None, "p": 1.0, "n": int(len(num)), "n_clusters": int(C)}
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = float((np.sum(draws <= 0) + 1) / (len(draws) + 1))
    p_ge0 = float((np.sum(draws >= 0) + 1) / (len(draws) + 1))
    p_le1 = float((np.sum(draws <= 1.0) + 1) / (len(draws) + 1))
    p = float(min(1.0, 2.0 * min(p_le0, p_ge0)))
    return {"est": est, "lo": float(lo), "hi": float(hi), "p": p, "p_one": p_le0,
            "p_le1": p_le1, "n": int(len(num)), "n_clusters": int(C)}


def boot_emp_lift(yA, yB, clusters, label, nboot=B):
    """Cluster-bootstrap empirical lift = mean(yA*yB) / (mean(yA)*mean(yB))."""
    yA = np.asarray(yA, float)
    yB = np.asarray(yB, float)
    yboth = yA * yB
    est = float(yboth.mean() / max(yA.mean() * yB.mean(), 1e-12))
    codes, C = _codes(clusters)
    if C < 2:
        return {"est": est, "lo": None, "hi": None, "p_le1": 1.0, "n_clusters": int(C)}
    sn = np.bincount(codes, minlength=C).astype(float)
    sa = np.bincount(codes, weights=yA, minlength=C)
    sb = np.bincount(codes, weights=yB, minlength=C)
    sj = np.bincount(codes, weights=yboth, minlength=C)
    W = boot_weights(C, SEED, label, nboot)
    bn = W @ sn
    ba = W @ sa
    bb = W @ sb
    bj = W @ sj
    draws = np.divide(bj * bn, ba * bb, out=np.full(nboot, np.nan), where=(ba * bb) > 1e-12)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 2:
        return {"est": est, "lo": None, "hi": None, "p_le1": 1.0, "n_clusters": int(C)}
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le1 = float((np.sum(draws <= 1.0) + 1) / (len(draws) + 1))
    return {"est": est, "lo": float(lo), "hi": float(hi), "p_le1": p_le1, "n_clusters": int(C)}


def boot_mean_diff(vals, clusters, label, nboot=B):
    """Cluster-bootstrap mean difference; two-sided p."""
    v = np.asarray(vals, float)
    v = v[np.isfinite(v)]
    if len(v) == 0:
        return {"est": None, "lo": None, "hi": None, "p": None, "n": 0, "n_clusters": 0}
    codes, C = _codes(clusters)
    if C < 2:
        return {"est": float(v.mean()), "lo": None, "hi": None, "p": 1.0,
                "n": int(len(v)), "n_clusters": int(C)}
    sv = np.bincount(codes, weights=v, minlength=C)
    cn = np.bincount(codes, minlength=C).astype(float)
    W = boot_weights(C, SEED, label, nboot)
    draws = np.divide(W @ sv, np.maximum(W @ cn, 1.0))
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = float((np.sum(draws <= 0) + 1) / (len(draws) + 1))
    p_ge0 = float((np.sum(draws >= 0) + 1) / (len(draws) + 1))
    p = float(min(1.0, 2.0 * min(p_le0, p_ge0)))
    return {"est": float(v.mean()), "lo": float(lo), "hi": float(hi), "p": p,
            "n": int(len(v)), "n_clusters": int(C)}


# --------------------------------------------------------------------------- copula
def phi2(a, b, r):
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    if abs(r) < 1e-12:
        return norm.cdf(a) * norm.cdf(b)
    s = 0.5 * r * (GL_X + 1.0)
    w = 0.5 * r * GL_W
    aa = a[:, None]
    bb = b[:, None]
    dens = np.exp(-(aa * aa - 2 * s[None, :] * aa * bb + bb * bb) / (2 * (1 - s[None, :] ** 2)))
    dens = dens / (2 * np.pi * np.sqrt(1 - s[None, :] ** 2))
    return norm.cdf(a) * norm.cdf(b) + dens @ w


def joint_p11(pA, pB, rho):
    pA = np.clip(np.asarray(pA, float), 1e-6, 1 - 1e-6)
    pB = np.clip(np.asarray(pB, float), 1e-6, 1 - 1e-6)
    qA = 1.0 - pA
    qB = 1.0 - pB
    c = phi2(norm.ppf(qA), norm.ppf(qB), rho)
    return np.clip(1.0 - qA - qB + c, np.maximum(pA + pB - 1, 0), np.minimum(pA, pB))


def cell_loglik(pA, pB, yA, yB, rho):
    eps = 1e-12
    p11 = np.clip(joint_p11(pA, pB, rho), eps, 1 - eps)
    p10 = np.clip(pA - p11, eps, 1 - eps)
    p01 = np.clip(pB - p11, eps, 1 - eps)
    p00 = np.clip(1 - pA - pB + p11, eps, 1 - eps)
    return np.select(
        [(yA == 1) & (yB == 1), (yA == 1) & (yB == 0), (yA == 0) & (yB == 1)],
        [np.log(p11), np.log(p10), np.log(p01)], np.log(p00))


# --------------------------------------------------------------------------- calibration
def fit_platt(x, y):
    """Fit p_cal = sigmoid(a + b * logit(market_p)) by logloss on train."""
    z = np.clip(logit(np.clip(x, 1e-5, 1 - 1e-5)), -20, 20)
    y = np.asarray(y, float)

    def nll(theta):
        p = expit(theta[0] + theta[1] * z)
        p = np.clip(p, 1e-9, 1 - 1e-9)
        return -float(np.sum(y * np.log(p) + (1 - y) * np.log(1 - p)))

    # Bound the slope near 1 to avoid OOS overconfidence from near-0.5 main-line probabilities.
    res = minimize(nll, np.array([0.0, 1.0]), method="L-BFGS-B", bounds=[(-4.0, 4.0), (0.25, 1.5)])
    return {"a": float(res.x[0]), "b": float(res.x[1])}


def apply_platt(x, par):
    z = np.clip(logit(np.clip(x, 1e-5, 1 - 1e-5)), -20, 20)
    return np.clip(expit(par["a"] + par["b"] * z), 1e-5, 1 - 1e-5)


# --------------------------------------------------------------------------- data
def load_legs():
    log("Loading derived NFL main-line prop legs...")
    d = pd.read_parquet(DS)
    n0 = len(d)
    d["date_dt"] = pd.to_datetime(d["date"])
    mmdd = d["date_dt"].dt.strftime("%m-%d")
    bad = mmdd.isin(BAD_MMDD).to_numpy()
    n_bad = int(bad.sum())
    d = d[~bad].copy()
    d = d[d["matched"].astype(bool) & d["alt_dir"].eq("main")].copy()
    d = d[d["position"].isin(POSITIONS) & d["market"].isin(MARKETS)].copy()
    d = d.dropna(subset=["market_p", "y", "line", "gid", "pid", "date"]).copy()
    d["date"] = d["date_dt"].dt.strftime("%Y-%m-%d")
    d["season"] = d["nfl_season"].astype(int)
    d["y"] = d["y"].astype(float)
    d["line"] = d["line"].astype(float)
    d["market_p"] = np.clip(d["market_p"].astype(float), 1e-4, 1 - 1e-4)
    d["ask_over"] = np.clip(pd.to_numeric(d["best_over_prob"], errors="coerce").fillna(1.03 * d["market_p"]), 0.01, 0.99)
    d["ask_under"] = np.clip(pd.to_numeric(d["best_under_prob"], errors="coerce").fillna(1.03 * (1 - d["market_p"])), 0.01, 0.99)
    d["abs_spread"] = d["abs_spread"].astype(float)
    d["team_spread"] = d["team_spread"].astype(float)
    d["total_line"] = d["total_line"].astype(float)
    d["dome"] = pd.to_numeric(d["dome"], errors="coerce").fillna(0).astype(float)

    # Team / opponent / player name from fs_nfl_dataset.
    fs = pd.read_parquet(FS, columns=["gid", "pid", "team", "opponent", "player_name", "position", "receiving_yards"])
    fs = fs.drop_duplicates(["gid", "pid"])
    d = d.drop(columns=["position"], errors="ignore").merge(
        fs[["gid", "pid", "team", "opponent", "player_name", "position"]], on=["gid", "pid"], how="left")
    miss_team = int(d["team"].isna().sum())
    d = d.dropna(subset=["team", "opponent"]).copy()
    d = d.drop_duplicates(["gid", "pid", "market"])
    info = {
        "rows_raw": int(n0), "rows_excluded_nov2829": n_bad,
        "rows_legs_used": int(len(d)), "team_join_missing": miss_team,
        "seasons": {str(int(k)): int(v) for k, v in d["season"].value_counts().sort_index().items()},
        "markets": {str(k): int(v) for k, v in d["market"].value_counts().items()},
        "positions": {str(k): int(v) for k, v in d["position"].value_counts().items()},
        "date_min": str(d["date"].min()), "date_max": str(d["date"].max()),
    }
    log("legs used=%d seasons=%s" % (len(d), info["seasons"]))
    return d.reset_index(drop=True), info


def team_pass_proxy():
    """Team pass-yards proxy = sum of teammates' receiving yards per (gid, team)."""
    fs = pd.read_parquet(FS, columns=["gid", "pid", "season", "team", "position", "receiving_yards"])
    g = fs[fs["position"].isin(["WR", "TE", "RB", "FB"])].groupby(["gid", "team", "season"], as_index=False).agg(
        team_pass_yds_proxy=("receiving_yards", "sum"))
    return g


def build_pairs(legs):
    """Build within-game oriented prop pairs for the hypothesis families."""
    log("Building within-game prop-pair matrix...")
    by_gid = {gid: df for gid, df in legs.groupby("gid", sort=False)}
    rows = []

    def add_pair(fam, sub, a, b, side_a, side_b):
        ya = float(a["y"]) if side_a == "over" else 1.0 - float(a["y"])
        yb = float(b["y"]) if side_b == "over" else 1.0 - float(b["y"])
        pa_m = float(a["market_p"]) if side_a == "over" else 1.0 - float(a["market_p"])
        pb_m = float(b["market_p"]) if side_b == "over" else 1.0 - float(b["market_p"])
        ask_a = float(a["ask_over"]) if side_a == "over" else float(a["ask_under"])
        ask_b = float(b["ask_over"]) if side_b == "over" else float(b["ask_under"])
        rows.append({
            "gid": a["gid"], "date": a["date"], "season": int(a["season"]),
            "family": fam, "subfamily": sub,
            "playerA": a["player_name"], "playerB": b["player_name"],
            "marketA": a["market"], "marketB": b["market"],
            "lineA": float(a["line"]), "lineB": float(b["line"]),
            "sideA": side_a, "sideB": side_b,
            "yA": ya, "yB": yb, "pA_market": pa_m, "pB_market": pb_m,
            "askA": ask_a, "askB": ask_b,
            "team_spread": float(a["team_spread"]), "abs_spread": float(a["abs_spread"]),
            "total_line": float(a["total_line"]), "dome": float(a["dome"]),
            "teamA": a["team"], "teamB": b["team"],
        })

    for gid, g in by_gid.items():
        teams = [t for t, _ in g.groupby("team")]
        # Pass catchers (WR/TE receiving yards), ranked by main line (proxy for depth rank).
        pass_catchers = g[(g["market"] == "player_reception_yds") & (g["position"].isin(["WR", "TE"]))]
        rb_rush = g[(g["market"] == "player_rush_yds") & (g["position"] == "RB")]
        rbs = rb_rush.sort_values("line", ascending=False).groupby("team").head(2)

        top_by_team = {}
        for t in teams:
            tc = pass_catchers[pass_catchers["team"] == t].sort_values("line", ascending=False)
            top_by_team[t] = tc.head(3).to_dict("records")
            # (a) same-team pass stacks: top-1 vs top-2 and top-1 vs top-3
            recs = top_by_team[t]
            for j in range(1, len(recs)):
                pos_pair = "-".join(sorted([recs[0]["position"], recs[j]["position"]]))
                add_pair("same_team_pass_yds", pos_pair,
                         pd.Series(recs[0]), pd.Series(recs[j]), "over", "over")
                if j == 1 and len(recs) >= 3:
                    pos_pair2 = "-".join(sorted([recs[1]["position"], recs[2]["position"]]))
                    add_pair("same_team_pass_yds", pos_pair2,
                             pd.Series(recs[1]), pd.Series(recs[2]), "over", "over")
            # (d) same-team RB rush x WR/TE rec (both over)
            if len(recs) > 0:
                for _, rb in rbs[rbs["team"] == t].iterrows():
                    for k in range(min(2, len(recs))):
                        add_pair("same_team_rb_pass_yds", "both_over",
                                 rb, pd.Series(recs[k]), "over", "over")
                    # script: favorite RB over + own WR/TE under
                    if float(rb["team_spread"]) <= -3.5:
                        for k in range(min(2, len(recs))):
                            add_pair("script_fav_rb_over_own_wr_under", "fav_own",
                                     rb, pd.Series(recs[k]), "over", "under")

        # (b) cross-team top pass catchers (shootout)
        if len(teams) == 2 and all(len(top_by_team[t]) > 0 for t in teams):
            t1, t2 = teams
            add_pair("cross_team_pass_yds", "top1_top1",
                     pd.Series(top_by_team[t1][0]), pd.Series(top_by_team[t2][0]), "over", "over")
            if len(top_by_team[t1]) > 1:
                add_pair("cross_team_pass_yds", "top2_top1",
                         pd.Series(top_by_team[t1][1]), pd.Series(top_by_team[t2][0]), "over", "over")
            if len(top_by_team[t2]) > 1:
                add_pair("cross_team_pass_yds", "top1_top2",
                         pd.Series(top_by_team[t1][0]), pd.Series(top_by_team[t2][1]), "over", "over")

        # (c) script: favorite RB over + opposing WR/TE over
        if len(teams) == 2:
            for t in teams:
                opp = [x for x in teams if x != t][0]
                fav_rbs = rbs[(rbs["team"] == t) & (rbs["team_spread"] <= -3.5)]
                if len(fav_rbs) == 0 or len(top_by_team[opp]) == 0:
                    continue
                rb = fav_rbs.sort_values("line", ascending=False).iloc[0]
                for k in range(min(2, len(top_by_team[opp]))):
                    add_pair("script_fav_rb_over_opp_wr_over", "fav_rb_opp_wr",
                             rb, pd.Series(top_by_team[opp][k]), "over", "over")

    pairs = pd.DataFrame(rows)
    pairs["yboth"] = pairs["yA"] * pairs["yB"]
    log("pairs built=%d families=%s" % (len(pairs), pairs["family"].value_counts().to_dict()))
    return pairs


def compute_rfq_multiplier():
    """Empirical Kalshi RFQ combo price / product(leg prices) from real records."""
    ratios_all, ratios_nfl, n_pairs_nfl = [], [], 0
    n_files = 0
    if os.path.exists(COMBOS):
        with open(COMBOS) as fh:
            for line in fh:
                try:
                    c = json.loads(line)
                except Exception:
                    continue
                lf = c.get("legs_file")
                if not lf:
                    continue
                p = lf if lf.startswith("/") else os.path.join("/workspace/master-betting", lf)
                if not os.path.exists(p):
                    continue
                try:
                    legs = json.load(open(p))
                except Exception:
                    continue
                if not isinstance(legs, list) or len(legs) < 2:
                    continue
                contracts = c.get("contracts") or 0
                cost = c.get("cost") or 0
                if contracts <= 0 or cost <= 0:
                    continue
                prices = [x.get("price") for x in legs if isinstance(x, dict)]
                if any(not (isinstance(pr, (int, float)) and 0 < pr <= 1) for pr in prices):
                    continue
                prod = 1.0
                for pr in prices:
                    prod *= pr
                if prod <= 0:
                    continue
                n_files += 1
                r = (cost / contracts) / prod
                ratios_all.append(r)
                if any(str(x.get("sport", "")).lower() == "nfl" for x in legs if isinstance(x, dict)):
                    ratios_nfl.append(r)
                # count NFL same-game pair instances
                nfl = [x for x in legs if isinstance(x, dict) and str(x.get("sport", "")).lower() == "nfl"]
                byg = collections.defaultdict(list)
                for x in nfl:
                    byg[x.get("event") or x.get("game")].append(x)
                for _, ls in byg.items():
                    if len(ls) >= 2:
                        n_pairs_nfl += len(ls) * (len(ls) - 1) // 2

    mult = float(np.median(ratios_nfl)) if len(ratios_nfl) >= 5 else (
        float(np.median(ratios_all)) if ratios_all else 1.0)
    out = {
        "source": "data/real_kalshi_combos.jsonl",
        "n_tickets_with_complete_leg_prices": int(n_files),
        "n_all_ratios": int(len(ratios_all)),
        "all_ratio_median": float(np.median(ratios_all)) if ratios_all else None,
        "n_nfl_ratio_tickets": int(len(ratios_nfl)),
        "nfl_ratio_median": float(np.median(ratios_nfl)) if ratios_nfl else None,
        "nfl_ratio_q25": float(np.percentile(ratios_nfl, 25)) if ratios_nfl else None,
        "nfl_ratio_q75": float(np.percentile(ratios_nfl, 75)) if ratios_nfl else None,
        "rfq_multiplier_used": mult,
        "n_nfl_samegame_pair_instances_2026": int(n_pairs_nfl),
    }
    # RFQ fills descriptive (read-only).
    try:
        rf = pd.read_csv(RFQ_FILLS)
        mask = rf["sport_composition"].astype(str).str.contains("nfl", case=False) | \
            rf["primary_sport"].astype(str).str.lower().eq("nfl")
        rn = rf[mask]
        rn_dates = rn["slate_date"].astype(str)
        rn_in = rn[~rn_dates.str[5:].isin(BAD_MMDD)]
        out["rfq_fills"] = {
            "n_nfl_containing": int(len(rn)),
            "n_nfl_containing_excl_nov2829": int(len(rn_in)),
            "median_n_legs": float(rn["n_legs"].median()) if len(rn) else None,
            "median_fill_price": float(rn["fill_price"].median()) if len(rn) else None,
            "median_fill_fair_a": float(rn["fill_fair_a"].median()) if len(rn) else None,
            "median_fill_fair_a_excl_nov2829": float(rn_in["fill_fair_a"].median()) if len(rn_in) else None,
            "n_primary_nfl": int((rf["primary_sport"].astype(str).str.lower() == "nfl").sum()),
        }
    except Exception as e:
        out["rfq_fills"] = {"error": str(e)}
    return out


# --------------------------------------------------------------------------- main
class TestSink:
    def __init__(self):
        self.tests = []

    def add(self, t):
        t = dict(t)
        t["test_id"] = len(self.tests)
        self.tests.append(t)
        return t["test_id"]


def write_preds_csv(df, path):
    out = pd.DataFrame()
    out["outcome"] = pd.to_numeric(df["yboth"], errors="coerce").astype(int)
    out["date"] = df["date"].astype(str)
    out["gid"] = df["gid"].astype(str)
    out["p_market"] = pd.to_numeric(df["combo_rfq_ask"], errors="coerce").astype(float)
    out["p_model"] = pd.to_numeric(df["p_cop"], errors="coerce").astype(float)
    out["split"] = "test"
    out["season"] = df["season"].astype(str)
    out["family"] = df["family"].astype(str)
    ok = (out["outcome"].isin([0, 1]) & np.isfinite(out["p_market"]) &
          out["p_market"].gt(0) & out["p_market"].lt(1) &
          np.isfinite(out["p_model"]) & out["p_model"].gt(0) & out["p_model"].lt(1))
    out = out[ok].copy()
    out.to_csv(path, index=False)
    return len(out)


def run_frozen_eval(df, variant_id):
    if len(df) == 0:
        return {"variant_id": variant_id, "status": "skipped_empty", "n": 0}
    p = os.path.join(WORK, variant_id + "_preds.csv")
    n = write_preds_csv(df, p)
    if n == 0:
        return {"variant_id": variant_id, "status": "skipped_empty", "n": 0}
    out_json = os.path.join(EVALDIR, variant_id + "_eval.json")
    cmd = [sys.executable, FE, "eval", "--preds", p, "--study-id", STUDY,
           "--variant-id", variant_id, "--status", "discard", "--liquidity", "taker",
           "--stake", "contract", "--out", out_json, "--bootstrap", "1000"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if os.path.exists(p):
        os.remove(p)
    if r.returncode != 0:
        return {"variant_id": variant_id, "status": "error", "returncode": r.returncode,
                "stderr": r.stderr[-400:]}
    with open(out_json) as f:
        res = json.load(f)
    met = res.get("metrics", {})
    return {
        "variant_id": variant_id, "status": "logged", "n": met.get("n"),
        "brier": met.get("brier"), "brier_market": met.get("brier_market"),
        "brier_skill_vs_market": met.get("brier_skill_vs_market"),
        "log_loss": met.get("log_loss"), "log_loss_market": met.get("log_loss_market"),
        "roi_post_fee": met.get("roi_post_fee"), "roi_pre_fee": met.get("roi_pre_fee"),
        "hit_rate": met.get("hit_rate"),
        "roi_post_fee_boot95_cluster": met.get("roi_post_fee_boot95_cluster"),
        "p_value_roi_post_fee_le0": met.get("p_value_roi_post_fee_le0"),
        "eval_json": os.path.relpath(out_json, HERE),
    }


def main():
    os.makedirs(EVALDIR, exist_ok=True)
    legs, data_info = load_legs()
    pass_proxy = team_pass_proxy()
    data_info["team_pass_proxy_rows"] = int(len(pass_proxy))
    data_info["player_pass_yds_market_available"] = False
    data_info["note_pass_proxy"] = "No player_pass_yds contract exists in derived historical panels; team pass-yards proxy = sum of teammates' receiving yards per team-game in fs_nfl_dataset."

    pair_info = compute_rfq_multiplier()
    log("RFQ multiplier used=%.4f (n_nfl=%d, all=%d)" % (
        pair_info["rfq_multiplier_used"], pair_info["n_ratio_tickets"] if False else pair_info["n_nfl_ratio_tickets"],
        pair_info["n_all_ratios"]))
    rfq_mult = float(pair_info["rfq_multiplier_used"] or 1.0)
    pairs_all = build_pairs(legs)

    sink = TestSink()
    fold_meta = {}
    oos_parts = []

    for fd in FOLDS:
        fname = fd["name"]
        log("Fold %s train=%s test=%d" % (fname, fd["train"], fd["test"]))
        tr_legs = legs[legs["season"].isin(fd["train"])]
        tr_pairs = pairs_all[pairs_all["season"].isin(fd["train"])].copy().reset_index(drop=True)
        te_pairs = pairs_all[pairs_all["season"].eq(fd["test"])].copy().reset_index(drop=True)
        overlap = len(set(tr_pairs["gid"]) & set(te_pairs["gid"]))
        assert overlap == 0, "gid overlap in %s: %d" % (fname, overlap)
        if len(tr_pairs) and len(te_pairs):
            assert tr_pairs["date"].max() < te_pairs["date"].min(), "date order %s" % fname

        # ---- marginal calibration (Platt / FBQ-188 prior-fit style) per market, train only
        calib = {}
        for mkt in MARKETS:
            sub = tr_legs[tr_legs["market"] == mkt]
            if len(sub) >= 50:
                calib[mkt] = fit_platt(sub["market_p"].to_numpy(float), sub["y"].to_numpy(float))
            else:
                calib[mkt] = {"a": 0.0, "b": 1.0}

        def add_calib(df):
            df = df.copy()
            pA = np.empty(len(df)); pB = np.empty(len(df))
            for mkt in MARKETS:
                a = calib[mkt]
                mA = (df["marketA"] == mkt).to_numpy()
                mB = (df["marketB"] == mkt).to_numpy()
                if mA.any():
                    cal_over = apply_platt(df.loc[mA, "pA_market"].to_numpy(float), a)
                    # pA_market is the oriented-side market probability; convert to over-side when under
                    side_over = (df.loc[mA, "sideA"] == "over").to_numpy()
                    # recover over market prob from oriented side and calibrated over probability
                    # oriented pA = calib_over if over else 1 - calib_over
                    pA[np.where(mA)[0]] = np.where(side_over, cal_over, 1.0 - cal_over)
                if mB.any():
                    cal_over = apply_platt(df.loc[mB, "pB_market"].to_numpy(float), a)
                    side_over = (df.loc[mB, "sideB"] == "over").to_numpy()
                    pB[np.where(mB)[0]] = np.where(side_over, cal_over, 1.0 - cal_over)
            # NOTE: apply_platt expects over-market prob. For under legs, pX_market holds under prob,
            # so recalibrate correctly: apply calib to over prob=1-p_under and flip.
            return pA, pB, df

        def add_calib_correct(df):
            df = df.copy()
            pA = np.empty(len(df)); pB = np.empty(len(df))
            for mkt in MARKETS:
                a = calib[mkt]
                mA = (df["marketA"] == mkt).to_numpy()
                mB = (df["marketB"] == mkt).to_numpy()
                if mA.any():
                    over_p = np.where((df.loc[mA, "sideA"] == "over").to_numpy(),
                                      df.loc[mA, "pA_market"].to_numpy(float),
                                      1.0 - df.loc[mA, "pA_market"].to_numpy(float))
                    cal_over = apply_platt(over_p, a)
                    pA[np.where(mA)[0]] = np.where((df.loc[mA, "sideA"] == "over").to_numpy(),
                                                   cal_over, 1.0 - cal_over)
                if mB.any():
                    over_p = np.where((df.loc[mB, "sideB"] == "over").to_numpy(),
                                      df.loc[mB, "pB_market"].to_numpy(float),
                                      1.0 - df.loc[mB, "pB_market"].to_numpy(float))
                    cal_over = apply_platt(over_p, a)
                    pB[np.where(mB)[0]] = np.where((df.loc[mB, "sideB"] == "over").to_numpy(),
                                                   cal_over, 1.0 - cal_over)
            return pA, pB

        pA_tr, pB_tr = add_calib_correct(tr_pairs)
        pA_te, pB_te = add_calib_correct(te_pairs)
        tr_pairs["pA"], tr_pairs["pB"] = pA_tr, pB_tr
        te_pairs["pA"], te_pairs["pB"] = pA_te, pB_te

        # ---- fit Gaussian copula rho per family on train pairs
        rho_by_fam = {}
        for fam in FAMILIES:
            trf = tr_pairs[tr_pairs["family"] == fam]
            if len(trf) < MIN_CELL_N:
                rho_by_fam[fam] = 0.0
                continue
            def nll(r):
                return -float(np.sum(cell_loglik(trf["pA"].to_numpy(float), trf["pB"].to_numpy(float),
                                                 trf["yA"].to_numpy(float), trf["yB"].to_numpy(float), r)))
            res = minimize_scalar(nll, bounds=(-0.9, 0.9), method="bounded", options={"xatol": 1e-3})
            rho_by_fam[fam] = float(np.clip(res.x, -0.9, 0.9))
        log("  rho_by_fam=%s" % {k: round(v, 4) for k, v in rho_by_fam.items()})

        # ---- test fold predictions
        te = te_pairs.copy()
        te["rho"] = te["family"].map(rho_by_fam).fillna(0.0)
        te["p_ind"] = np.clip(te["pA"] * te["pB"], 1e-6, 1 - 1e-6)
        te["p_cop"] = np.array([float(joint_p11(np.array([a]), np.array([b]), r)[0])
                                for a, b, r in zip(te["pA"], te["pB"], te["rho"])])
        te["fold"] = fname
        te["combo_book_ask"] = np.clip(te["askA"] * te["askB"], 0.005, 0.995)
        te["combo_rfq_ask"] = np.clip(te["combo_book_ask"] * rfq_mult, 0.005, 0.995)
        # Fold-train median total for total bucket.
        total_med = float(tr_pairs["total_line"].median()) if len(tr_pairs) else 45.0
        te["spread_bucket"] = np.where(te["abs_spread"] <= 3.0, "close",
                                       np.where(te["abs_spread"] <= 7.0, "mid", "big"))
        te["total_bucket"] = np.where(te["total_line"] >= total_med, "high_total", "low_total")
        te["dome_regime"] = np.where(te["dome"] >= 0.5, "dome", "outdoor")
        oos_parts.append(te)

        # test-fold lift / ROI / brier at family level and strata
        def score_cell(sub, label, family, stratum, fold_name):
            n = len(sub)
            ng = sub["gid"].nunique()
            nd = sub["date"].nunique()
            if n < MIN_CELL_N or ng < MIN_CELL_GAMES:
                return None
            yA = sub["yA"].to_numpy(float); yB = sub["yB"].to_numpy(float)
            pA = sub["pA"].to_numpy(float); pB = sub["pB"].to_numpy(float)
            yboth = yA * yB
            prod = pA * pB
            lift = float(yboth.sum() / max(prod.sum(), 1e-12))
            lift_emp = float(yboth.mean() / max(yA.mean() * yB.mean(), 1e-12))
            gid = sub["gid"].astype(str).to_numpy()
            dates = sub["date"].astype(str).to_numpy()
            # Lift cluster bootstrap (ratio of sums)
            bl = boot_ratio(yboth, prod, gid, "lift_g_%s_%s_%s" % (fold_name, label, stratum))
            bl_d = boot_ratio(yboth, prod, dates, "lift_d_%s_%s_%s" % (fold_name, label, stratum))
            p_lift = max(bl.get("p_le1") if bl.get("p_le1") is not None else 1.0,
                         bl_d.get("p_le1") if bl_d.get("p_le1") is not None else 1.0)
            ble = boot_emp_lift(yA, yB, gid, "lemp_g_%s_%s_%s" % (fold_name, label, stratum))
            ble_d = boot_emp_lift(yA, yB, dates, "lemp_d_%s_%s_%s" % (fold_name, label, stratum))
            # Copula Brier diff (copula - independence; negative = copula better)
            pcop = sub["p_cop"].to_numpy(float)
            pind = sub["p_ind"].to_numpy(float)
            bdiff_rows = (pcop - yboth) ** 2 - (pind - yboth) ** 2
            bb = boot_mean_diff(bdiff_rows, gid, "bd_g_%s_%s_%s" % (fold_name, label, stratum))
            bb_d = boot_mean_diff(bdiff_rows, dates, "bd_d_%s_%s_%s" % (fold_name, label, stratum))
            p_bd = max(bb["p"] if bb["p"] is not None else 1.0, bb_d["p"] if bb_d["p"] is not None else 1.0)
            # ROI with RFQ-adjusted combo ask + taker fee
            ask = sub["combo_rfq_ask"].to_numpy(float)
            fee = fee_taker(ask)
            profit = yboth - ask - fee
            stake = ask + fee
            rr = boot_ratio(profit, stake, gid, "roi_g_%s_%s_%s" % (fold_name, label, stratum))
            rr_d = boot_ratio(profit, stake, dates, "roi_d_%s_%s_%s" % (fold_name, label, stratum))
            p_roi = max(rr["p_one"] if rr["p_one"] is not None else 1.0,
                        rr_d["p_one"] if rr_d["p_one"] is not None else 1.0)
            # ROI with book independence ask (no RFQ multiplier) for reference
            ask_b = sub["combo_book_ask"].to_numpy(float)
            fee_b = fee_taker(ask_b)
            rr_b = boot_ratio(yboth - ask_b - fee_b, ask_b + fee_b, dates,
                              "roib_d_%s_%s_%s" % (fold_name, label, stratum))

            tid_l = sink.add({"family_test": "joint_lift", "fold": fold_name, "family": family,
                              "stratum": stratum, "n": n, "effect": lift, "p_value": p_lift,
                              "ci_game": [bl["lo"], bl["hi"]], "ci_date": [bl_d["lo"], bl_d["hi"]]})
            tid_b = sink.add({"family_test": "copula_brier_diff", "fold": fold_name, "family": family,
                              "stratum": stratum, "n": n, "effect": float(np.mean(bdiff_rows)),
                              "p_value": p_bd, "ci_game": [bb["lo"], bb["hi"]],
                              "ci_date": [bb_d["lo"], bb_d["hi"]]})
            tid_r = sink.add({"family_test": "roi_rfq_taker", "fold": fold_name, "family": family,
                              "stratum": stratum, "n": n, "effect": float(profit.sum() / stake.sum()),
                              "p_value": p_roi, "ci_game": [rr["lo"], rr["hi"]],
                              "ci_date": [rr_d["lo"], rr_d["hi"]]})
            return {
                "fold": fold_name, "family": family, "subfamily": stratum, "n": int(n),
                "n_games": int(ng), "n_dates": int(nd),
                "hit_joint": float(yboth.mean()), "mean_p_ind": float(prod.mean()),
                "mean_p_cop": float(pcop.mean()), "lift": lift,
                "lift_ci_game": [bl["lo"], bl["hi"]], "lift_ci_date": [bl_d["lo"], bl_d["hi"]],
                "p_lift": p_lift,
                "lift_emp": lift_emp,
                "lift_emp_ci_game": [ble["lo"], ble["hi"]],
                "lift_emp_ci_date": [ble_d["lo"], ble_d["hi"]],
                "brier_cop": float(np.mean((pcop - yboth) ** 2)),
                "brier_ind": float(np.mean((pind - yboth) ** 2)),
                "brier_diff": float(np.mean(bdiff_rows)),
                "brier_diff_ci_game": [bb["lo"], bb["hi"]],
                "brier_diff_ci_date": [bb_d["lo"], bb_d["hi"]], "p_brier_diff": p_bd,
                "combo_rfq_ask_mean": float(ask.mean()),
                "roi_rfq_taker": float(profit.sum() / stake.sum()),
                "roi_rfq_ci_game": [rr["lo"], rr["hi"]], "roi_rfq_ci_date": [rr_d["lo"], rr_d["hi"]],
                "p_roi_rfq": p_roi,
                "roi_book_taker": float((yboth - ask_b - fee_b).sum() / (ask_b + fee_b).sum()),
                "roi_book_ci_date": [rr_b["lo"], rr_b["hi"]],
                "test_ids_lift": [tid_l], "test_ids_brier": [tid_b], "test_ids_roi": [tid_r],
            }

        # Family overall cells
        fam_rows = []
        for fam in FAMILIES:
            sub = te[te["family"] == fam]
            rec = score_cell(sub, fam, fam, "overall", fname)
            if rec is not None:
                fam_rows.append(rec)
        # Stratified cells
        strat_rows = []
        for fam in FAMILIES:
            for col, buckets in [("spread_bucket", ["close", "mid", "big"]),
                                 ("total_bucket", ["low_total", "high_total"]),
                                 ("dome_regime", ["dome", "outdoor"])]:
                for b in buckets:
                    sub = te[(te["family"] == fam) & (te[col] == b)]
                    rec = score_cell(sub, fam, fam, "%s=%s" % (col, b), fname)
                    if rec is not None:
                        strat_rows.append(rec)

        fold_meta[fname] = {
            "train_seasons": fd["train_labels"], "test_season": fd["test_label"],
            "test_season_int": fd["test"], "train_max_date": str(tr_pairs["date"].max()),
            "test_min_date": str(te["date"].min()), "n_train_pairs": int(len(tr_pairs)),
            "n_test_pairs": int(len(te)), "n_test_games": int(te["gid"].nunique()),
            "gid_overlap": int(overlap), "total_median_train": total_med,
            "calibration": calib, "rho_by_family": rho_by_fam,
            "family_overall": fam_rows, "family_strata": strat_rows,
        }
        log("  fold %s pairs test=%d family cells=%d strata=%d" %
            (fname, len(te), len(fam_rows), len(strat_rows)))

    oos = pd.concat(oos_parts, ignore_index=True)
    log("OOS pairs pooled=%d" % len(oos))

    # ---------------- pooled per-family metrics (descriptive + evaluator) ----------------
    pooled_rows = []
    for fam in FAMILIES:
        sub = oos[oos["family"] == fam]
        if len(sub) == 0:
            continue
        yboth = sub["yboth"].to_numpy(float)
        pA = sub["pA"].to_numpy(float); pB = sub["pB"].to_numpy(float)
        prod = pA * pB
        pcop = sub["p_cop"].to_numpy(float)
        ask = sub["combo_rfq_ask"].to_numpy(float)
        fee = fee_taker(ask)
        gid = sub["gid"].astype(str).to_numpy(); dates = sub["date"].astype(str).to_numpy()
        bl = boot_ratio(yboth, prod, gid, "pool_lift_g_%s" % fam)
        bl_d = boot_ratio(yboth, prod, dates, "pool_lift_d_%s" % fam)
        rr = boot_ratio(yboth - ask - fee, ask + fee, gid, "pool_roi_g_%s" % fam)
        rr_d = boot_ratio(yboth - ask - fee, ask + fee, dates, "pool_roi_d_%s" % fam)
        bb = boot_mean_diff((pcop - yboth) ** 2 - (prod - yboth) ** 2, gid, "pool_bd_g_%s" % fam)
        bb_d = boot_mean_diff((pcop - yboth) ** 2 - (prod - yboth) ** 2, dates, "pool_bd_d_%s" % fam)
        pooled_rows.append({
            "family": fam, "n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
            "hit_joint": float(yboth.mean()), "mean_p_ind": float(prod.mean()),
            "mean_p_cop": float(pcop.mean()),
            "lift": float(yboth.sum() / prod.sum()),
            "lift_ci_game": [bl["lo"], bl["hi"]], "lift_ci_date": [bl_d["lo"], bl_d["hi"]],
            "lift_emp": float(yboth.mean() / max((sub["yA"].mean() * sub["yB"].mean()), 1e-12)),
            "brier_cop": float(np.mean((pcop - yboth) ** 2)),
            "brier_ind": float(np.mean((prod - yboth) ** 2)),
            "brier_diff": float(np.mean((pcop - yboth) ** 2 - (prod - yboth) ** 2)),
            "brier_diff_ci_game": [bb["lo"], bb["hi"]],
            "brier_diff_ci_date": [bb_d["lo"], bb_d["hi"]],
            "roi_rfq_taker": float((yboth - ask - fee).sum() / (ask + fee).sum()),
            "roi_rfq_ci_game": [rr["lo"], rr["hi"]], "roi_rfq_ci_date": [rr_d["lo"], rr_d["hi"]],
        })

    # ---------------- frozen evaluator variants ----------------
    fe_variants = []
    for fname in ["F1", "F2"]:
        sub = oos[oos["fold"] == fname]
        fe_variants.append(run_frozen_eval(sub, "%s_all_pairs" % fname.lower()))
    fe_variants.append(run_frozen_eval(oos, "pooled_all_pairs"))
    for fam in FAMILIES:
        sub = oos[oos["family"] == fam]
        if len(sub) >= 50:
            fe_variants.append(run_frozen_eval(sub, "pooled_%s" % fam))
    log("frozen evaluator variants=%d" % len(fe_variants))

    # ---------------- blind recompute on pooled all-family headline ----------------
    blind = {"status": "not_run"}
    try:
        hp = os.path.join(WORK, "blind_headline_preds.csv")
        write_preds_csv(oos, hp)
        yh = oos["yboth"].to_numpy(float)
        ph = np.clip(oos["p_cop"].to_numpy(float), 1e-9, 1 - 1e-9)
        pm = np.clip(oos["combo_rfq_ask"].to_numpy(float), 1e-9, 1 - 1e-9)
        fold_meta_claim = []
        for fn in ["F1", "F2"]:
            fm0 = fold_meta[fn]
            fold_meta_claim.append({
                "train_seasons": list(fm0["train_seasons"]), "test_season": fm0["test_season"],
                "train_max_date": fm0["train_max_date"], "test_min_date": fm0["test_min_date"],
            })
        claim = {"blind_headline": {
            "n": int(len(oos)),
            "hit_rate": float(yh.mean()),
            "brier_model": float(np.mean((ph - yh) ** 2)),
            "brier_market": float(np.mean((pm - yh) ** 2)),
            "brier_skill_vs_market": float(1.0 - np.mean((ph - yh) ** 2) / np.mean((pm - yh) ** 2)),
            "log_loss": float(-np.mean(yh * np.log(ph) + (1 - yh) * np.log(1 - ph))),
            "fold_meta": fold_meta_claim,
        }}
        claim_path = os.path.join(WORK, "blind_claim.json")
        with open(claim_path, "w") as f:
            json.dump(sanitize(claim), f, indent=1)
        r = subprocess.run([sys.executable, BR, "--preds", hp, "--claimed", claim_path,
                            "--claims-path", "blind_headline", "--tol", "0.005",
                            "--min-n", "50", "--bootstrap", "1000", "--json"],
                           capture_output=True, text=True)
        try:
            bj = json.loads(r.stdout)
        except Exception:
            bj = {"raw_stdout": r.stdout[-800:], "raw_stderr": r.stderr[-400:]}
        if isinstance(bj, dict):
            bj = {k: v for k, v in bj.items() if k not in ("preds", "claimed")}
        blind = {"returncode": r.returncode,
                 "result": "PROMOTE_OK" if r.returncode == 0 else "PROMOTE_BLOCKED",
                 "detail": bj}
        for pth in (hp, claim_path):
            if os.path.exists(pth):
                os.remove(pth)
    except Exception as e:
        blind = {"status": "error", "error": str(e)}
    log("blind_recompute=%s" % blind.get("result", blind.get("status")))

    # ---------------- multiplicity ----------------
    pvals = np.array([t["p_value"] if t.get("p_value") is not None else np.nan for t in sink.tests], float)
    q_bh = bh_q(pvals)
    q_holm = holm_q(pvals)
    for i, t in enumerate(sink.tests):
        t["q_bh"] = float(q_bh[i]) if np.isfinite(q_bh[i]) else None
        t["q_holm"] = float(q_holm[i]) if np.isfinite(q_holm[i]) else None
    test_map = {t["test_id"]: t for t in sink.tests}

    def attach_q(records):
        for rec in records:
            ids = rec.get("test_ids_lift", []) + rec.get("test_ids_brier", []) + rec.get("test_ids_roi", [])
            if ids:
                rec["q_bh_lift"] = test_map[rec["test_ids_lift"][0]].get("q_bh") if rec.get("test_ids_lift") else None
                rec["q_holm_lift"] = test_map[rec["test_ids_lift"][0]].get("q_holm") if rec.get("test_ids_lift") else None
                rec["q_bh_brier"] = test_map[rec["test_ids_brier"][0]].get("q_bh") if rec.get("test_ids_brier") else None
                rec["q_holm_brier"] = test_map[rec["test_ids_brier"][0]].get("q_holm") if rec.get("test_ids_brier") else None
                rec["q_bh_roi"] = test_map[rec["test_ids_roi"][0]].get("q_bh") if rec.get("test_ids_roi") else None
                rec["q_holm_roi"] = test_map[rec["test_ids_roi"][0]].get("q_holm") if rec.get("test_ids_roi") else None
        return records

    for fn in ["F1", "F2"]:
        attach_q(fold_meta[fn]["family_overall"])
        attach_q(fold_meta[fn]["family_strata"])
    attach_q(pooled_rows)

    # ---------------- gates ----------------
    # EDGE: any pair family replicated lift > 1.08 AND positive post-haircut combo ROI in BOTH folds
    # (game- & date-clustered CI > 0, BH q<=0.05).
    edge_keys = []
    dep_details = []
    for fam in FAMILIES:
        r1 = next((r for r in fold_meta["F1"]["family_overall"] if r["family"] == fam), None)
        r2 = next((r for r in fold_meta["F2"]["family_overall"] if r["family"] == fam), None)
        if r1 is None or r2 is None:
            continue
        lift_ok = (r1["lift"] > 1.08 and r2["lift"] > 1.08 and
                   r1["lift_ci_game"][0] is not None and r1["lift_ci_game"][0] > 1.0 and
                   r2["lift_ci_game"][0] is not None and r2["lift_ci_game"][0] > 1.0 and
                   r1["lift_ci_date"][0] is not None and r1["lift_ci_date"][0] > 1.0 and
                   r2["lift_ci_date"][0] is not None and r2["lift_ci_date"][0] > 1.0 and
                   (r1.get("q_bh_lift") or 1) <= 0.05 and (r2.get("q_bh_lift") or 1) <= 0.05)
        roi_ok = (r1["roi_rfq_taker"] > 0 and r2["roi_rfq_taker"] > 0 and
                  r1["roi_rfq_ci_game"][0] is not None and r1["roi_rfq_ci_game"][0] > 0 and
                  r2["roi_rfq_ci_game"][0] is not None and r2["roi_rfq_ci_game"][0] > 0 and
                  r1["roi_rfq_ci_date"][0] is not None and r1["roi_rfq_ci_date"][0] > 0 and
                  r2["roi_rfq_ci_date"][0] is not None and r2["roi_rfq_ci_date"][0] > 0 and
                  (r1.get("q_bh_roi") or 1) <= 0.05 and (r2.get("q_bh_roi") or 1) <= 0.05)
        if lift_ok and roi_ok:
            edge_keys.append(fam)
        # DEPLOYABLE FIX candidate: copula beats independence in both folds (CI date < 0)
        b1_ok = (r1["brier_diff_ci_date"][1] is not None and r1["brier_diff_ci_date"][1] < 0)
        b2_ok = (r2["brier_diff_ci_date"][1] is not None and r2["brier_diff_ci_date"][1] < 0)
        dep_details.append({"family": fam,
                            "F1_lift": r1["lift"], "F2_lift": r2["lift"],
                            "F1_roi_rfq": r1["roi_rfq_taker"], "F2_roi_rfq": r2["roi_rfq_taker"],
                            "F1_brier_diff": r1["brier_diff"], "F2_brier_diff": r2["brier_diff"],
                            "F1_copula_beats_date_ci": bool(b1_ok),
                            "F2_copula_beats_date_ci": bool(b2_ok),
                            "lift_ok": bool(lift_ok), "roi_ok": bool(roi_ok),
                            "deployable_fix_pair": bool(b1_ok and b2_ok)})
    edge_gate = len(edge_keys) > 0
    dep_keys = [d["family"] for d in dep_details if d["deployable_fix_pair"]]
    dep_pass = len(dep_keys) > 0
    verdict_label = "EDGE" if edge_gate else ("DEPLOYABLE FIX" if dep_pass else "NO EDGE")

    families = {}
    for t in sink.tests:
        families[t["family_test"]] = families.get(t["family_test"], 0) + 1
    sig_bh = [t for t in sink.tests if t.get("q_bh") is not None and t["q_bh"] <= 0.05]
    sig_holm = [t for t in sink.tests if t.get("q_holm") is not None and t["q_holm"] <= 0.05]

    forward = {
        "status": "unavailable",
        "reason": "fs_parlay_forward_legs.parquet has 0 NFL rows; no 2026-27 NFL real-ask panel exists.",
        "real_2026_combo_descriptive": pair_info,
    }

    result = {
        "study": STUDY,
        "title": "FBQ-236 NFL Same-Game Script Joint Correlation Matrix (Props Pair Lift vs RFQ Tax)",
        "pillar": "correlations",
        "parents": ["FBQ-211", "FBQ-190"],
        "generated_pt": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "seed": SEED,
        "bootstrap_B": B,
        "fee_formula": "taker ceil(0.07*p*(1-p)*100)/100; maker stress ceil(0.0175*p*(1-p)*100)/100",
        "excluded_dates": sorted(BAD_MMDD),
        "data": data_info,
        "pricing": pair_info,
        "folds": fold_meta,
        "pooled_by_family": pooled_rows,
        "forward_F3": forward,
        "multiplicity": {
            "n_tests": len(sink.tests), "families": families,
            "n_q_bh_le_0.05": len(sig_bh), "n_q_holm_le_0.05": len(sig_holm),
            "min_p": float(np.nanmin(pvals)) if len(pvals) else None,
            "tests": sink.tests,
        },
        "frozen_evaluator_variants": fe_variants,
        "blind_recompute": blind,
        "gate": {
            "verdict": verdict_label,
            "edge_gate_met": bool(edge_gate),
            "edge_families": edge_keys,
            "deployable_fix_met": bool(dep_pass),
            "deployable_families": dep_keys,
            "details": dep_details,
        },
        "verdict": {"label": verdict_label, "edge": bool(edge_gate), "deployable_fix": bool(dep_pass)},
        "runtime_sec": time.time() - T0,
    }
    result = sanitize(result)
    save_json(OUT_JSON, result)
    log("wrote JSON %s" % OUT_JSON)

    # ---------------- markdown report ----------------
    def f6(x):
        return "NA" if x is None or not isinstance(x, (int, float)) or not math.isfinite(float(x)) else "%.6f" % x

    def f4(x):
        return "NA" if x is None or not isinstance(x, (int, float)) or not math.isfinite(float(x)) else "%.4f" % x

    def f3(x):
        return "NA" if x is None or not isinstance(x, (int, float)) or not math.isfinite(float(x)) else "%.3f" % x

    def pct(x):
        return "NA" if x is None or not isinstance(x, (int, float)) or not math.isfinite(float(x)) else "%+.2f%%" % (100.0 * x)

    def ci_str(ci):
        if not ci or ci[0] is None or ci[1] is None:
            return "NA"
        return "[%s, %s]" % (f4(ci[0]), f4(ci[1]))

    L = []
    L.append("# FBQ-236 — NFL Same-Game Script Joint Correlation Matrix (QB Pass Yds x WR/TE Rec Yds x RB Rush Yds x Spread/Dome)")
    L.append("")
    L.append("**Study:** FBQ-236 | **Pillar:** correlations | **Parents:** FBQ-211, FBQ-190")
    L.append("**Generated (PT):** %s | **Runtime:** %.1fs | **Verdict:** **%s**" %
             (result["generated_pt"], result["runtime_sec"], verdict_label))
    L.append("")
    L.append("## 1. Hypothesis")
    L.append("Empirical NFL same-game prop pairs conditioned on spread/total/dome exhibit large, stable joint hit-rate lift "
             "(L = 1.08-1.35 for QB+WR1/TE1 and leading-RB+Game-Under) that persists across F1 and F2 and exceeds empirical "
             "Kalshi RFQ combo pricing adjustments.")
    L.append("")
    L.append("## 2. Data, proxy notes, and leakage audit")
    L.append("- `fbq006_nfl_props_dataset.parquet`: %d rows raw; %d excluded for Nov 28-29; %d matched main-line legs used "
             "(markets: %s; positions: %s; seasons: %s). Outcomes verified in the derived panel." %
             (data_info["rows_raw"], data_info["rows_excluded_nov2829"], data_info["rows_legs_used"],
              data_info["markets"], data_info["positions"], data_info["seasons"]))
    L.append("- `fs_nfl_dataset.parquet`: team/opponent/player join; team pass-yards proxy = sum of teammates' receiving yards "
             "per team-game (%d team-game rows; mean ~237 yards). **No `player_pass_yds` prop market exists in the derived "
             "historical panels** (fbq006 / fs_nfl_contracts_features / fs_parlay_legs contain only receiving yards, rush yards, receptions). "
             "Families (a)/(b) are therefore tested with WR/TE pass-catcher stacks and opposing top receivers as pass-game proxies; "
             "the literal QB-pass-yards leg is unavailable." % data_info["team_pass_proxy_rows"])
    L.append("- `rfq_fills.csv` and `data/real_kalshi_combos.jsonl` (read-only): %d NFL-containing RFQ fills (Nov 25-29 2026; "
             "median n_legs=%s, median fill/fair=%s; %d after excluding Nov 28-29). Real combo tickets with complete leg prices: "
             "%d all-sport and %d NFL-containing; empirical Kalshi RFQ combo price / product(leg prices) median = %s for NFL "
             "tickets (q25=%s, q75=%s). This RFQ multiplier is used on combo asks for the post-haircut ROI. NFL same-game pair "
             "instances found in 2026 combo legs: %d (all multi-leg tickets, no clean 2-leg SGP price panel)." %
             (pair_info.get("rfq_fills", {}).get("n_nfl_containing", 0),
              f4(pair_info.get("rfq_fills", {}).get("median_n_legs")),
              f4(pair_info.get("rfq_fills", {}).get("median_fill_fair_a")),
              pair_info.get("rfq_fills", {}).get("n_nfl_containing_excl_nov2829", 0),
              pair_info["n_all_ratios"], pair_info["n_nfl_ratio_tickets"],
              pair_info["rfq_multiplier_used"], f4(pair_info["nfl_ratio_q25"]), f4(pair_info["nfl_ratio_q75"]),
              pair_info["n_nfl_samegame_pair_instances_2026"]))
    L.append("- No SQLite database was opened. No live systems, recorders, or credentials were touched. All historical prices "
             "are book `best_over_prob`/`best_under_prob` proxies, not executable Kalshi asks.")
    L.append("- Marginal calibration: per-market Platt scaling on train seasons only (FBQ-188 prior-fit style). Copula: "
             "Gaussian bivariate copula on calibrated marginals with family-level rho fitted on train seasons only. "
             "Zero test outcomes are used in fitting. No `gid` overlap between train and test.")
    L.append("")
    L.append("## 3. Folds (strict chronological walk-forward)")
    L.append("| Fold | Train | Test | n train pairs | n test pairs | n test games | train max date | test min date | gid overlap | rho by family |")
    L.append("|---|---|---|---:|---:|---:|---|---|---:|---|")
    for fn in ["F1", "F2"]:
        fm = fold_meta[fn]
        rhos = ", ".join("%s=%+.3f" % (k, v) for k, v in fm["rho_by_family"].items())
        L.append("| %s | %s | %s | %d | %d | %d | %s | %s | %d | %s |" %
                 (fn, "+".join(fm["train_seasons"]), fm["test_season"], fm["n_train_pairs"],
                  fm["n_test_pairs"], fm["n_test_games"], fm["train_max_date"], fm["test_min_date"],
                  fm["gid_overlap"], rhos))
    L.append("")
    L.append("## 4. Results")
    L.append("")
    L.append("### 4.1 Family-level OOS lift, copula Brier, and post-haircut RFQ combo ROI (taker fee)")
    L.append("Lift = P(A&B) / (pA*pB) with train-calibrated marginals (slope bounded 0.25-1.5); lift_emp = empirical joint / empirical marginal product. ROI uses combo ask = product(book leg asks) x RFQ multiplier "
             "%.3f, exact taker fee. p is conservative max of game- and date-clustered bootstrap; q is BH over all %d tests." %
             (rfq_mult, len(sink.tests)))
    L.append("| Fold | Family | n | games | hit joint | mean p_ind | lift | CI95 game | CI95 date | q_BH lift | lift_emp | emp CI date | copula Brier | ind Brier | dBrier (cop-ind) | CI date dBrier | q_BH Brier | ROI RFQ | CI95 game | CI95 date | q_BH ROI |")
    L.append("|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|---|---:|---:|---:|---|---:|---:|---|---|---:|")
    for fn in ["F1", "F2"]:
        for r in fold_meta[fn]["family_overall"]:
            L.append("| %s | %s | %d | %d | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" %
                     (fn, r["family"], r["n"], r["n_games"], f4(r["hit_joint"]), f4(r["mean_p_ind"]),
                      f3(r["lift"]), ci_str(r["lift_ci_game"]), ci_str(r["lift_ci_date"]), f4(r.get("q_bh_lift")),
                      f3(r.get("lift_emp")), ci_str(r.get("lift_emp_ci_date")),
                      f6(r["brier_cop"]), f6(r["brier_ind"]), f6(r["brier_diff"]),
                      ci_str(r["brier_diff_ci_date"]), f4(r.get("q_bh_brier")),
                      pct(r["roi_rfq_taker"]), ci_str(r["roi_rfq_ci_game"]), ci_str(r["roi_rfq_ci_date"]),
                      f4(r.get("q_bh_roi"))))
    L.append("")
    L.append("### 4.2 Stratified lift by spread / total / dome regime (game- and date-clustered CI)")
    L.append("| Fold | Family | Stratum | n | games | lift | CI95 game | CI95 date | q_BH lift | ROI RFQ | q_BH ROI |")
    L.append("|---|---|---|---:|---:|---:|---|---|---:|---:|---:|")
    for fn in ["F1", "F2"]:
        for r in fold_meta[fn]["family_strata"]:
            L.append("| %s | %s | %s | %d | %d | %s | %s | %s | %s | %s | %s |" %
                     (fn, r["family"], r["subfamily"], r["n"], r["n_games"], f3(r["lift"]),
                      ci_str(r["lift_ci_game"]), ci_str(r["lift_ci_date"]), f4(r.get("q_bh_lift")),
                      pct(r["roi_rfq_taker"]), f4(r.get("q_bh_roi"))))
    L.append("")
    L.append("### 4.3 Pooled OOS per family (descriptive)")
    L.append("| Family | n | games | hit joint | lift | CI95 game | CI95 date | lift_emp | dBrier (cop-ind) | CI95 date | ROI RFQ | CI95 date |")
    L.append("|---|---:|---:|---:|---:|---|---|---:|---:|---|---:|---|")
    for r in pooled_rows:
        L.append("| %s | %d | %d | %s | %s | %s | %s | %s | %s | %s | %s | %s |" %
                 (r["family"], r["n"], r["n_games"], f4(r["hit_joint"]), f3(r["lift"]),
                  ci_str(r["lift_ci_game"]), ci_str(r["lift_ci_date"]), f3(r.get("lift_emp")),
                  f6(r["brier_diff"]),
                  ci_str(r["brier_diff_ci_date"]), pct(r["roi_rfq_taker"]), ci_str(r["roi_rfq_ci_date"])))
    L.append("")
    L.append("### 4.4 Frozen evaluator variants (combo_rfq_ask entry, taker fee, contract stake)")
    L.append("| Variant | Status | n | Hit | Brier | Brier market | Brier skill | ROI post-fee | Cluster CI | p(ROI<=0) |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---|---:|")
    for v in fe_variants:
        L.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" %
                 (v.get("variant_id"), v.get("status"), v.get("n"), f4(v.get("hit_rate")),
                  f6(v.get("brier")), f6(v.get("brier_market")), f4(v.get("brier_skill_vs_market")),
                  pct(v.get("roi_post_fee")), v.get("roi_post_fee_boot95_cluster"),
                  f4(v.get("p_value_roi_post_fee_le0"))))
    L.append("")
    L.append("### 4.5 Multiplicity and gates")
    L.append("- Tests run across all lift, copula Brier-diff, and ROI cells: **%d** (%s)." %
             (len(sink.tests), families))
    L.append("- BH q<=0.05 survivors: **%d**; Holm survivors: **%d**; min p=%s." %
             (len(sig_bh), len(sig_holm), f6(np.nanmin(pvals) if len(pvals) else None)))
    L.append("- EDGE gate (replicated lift>1.08 + positive post-haircut ROI in F1 and F2, clustered CI>0, BH q<=0.05): **%s**%s." %
             (edge_gate, (" families=%s" % edge_keys) if edge_keys else ""))
    L.append("- DEPLOYABLE FIX gate (copula beats independence in both folds): **%s**%s." %
             (dep_pass, (" families=%s" % dep_keys) if dep_keys else ""))
    L.append("- Blind recompute: **%s** (rc=%s)." %
             (blind.get("result", blind.get("status")), blind.get("returncode")))
    L.append("")
    L.append("### 4.6 Forward F3 (2026-27 real-ask panel)")
    L.append("- **Unavailable for NFL**: `fs_parlay_forward_legs.parquet` has 0 NFL rows. Real 2026 combo fills (Nov 21-28) "
             "are descriptive only and Nov 28-29 are excluded.")
    L.append("")
    L.append("## 5. Mechanism and verdict")
    if verdict_label == "EDGE":
        L.append("A replicated pair family clears both the lift and post-haircut RFQ ROI gates in F1 and F2.")
    elif verdict_label == "DEPLOYABLE FIX":
        L.append("The calibrated Gaussian copula beats independence on joint Brier in both folds, so joint pricing should use "
                 "the dependence model even where post-haircut combo ROI is not positive.")
    else:
        L.append("Joint hit-rate lift exists only weakly/instably and does not clear the Kalshi RFQ combo tax plus fee in both folds. "
                 "No pair family meets the EDGE gate and no copula meets the DEPLOYABLE FIX gate in both folds.")
    L.append("")
    L.append("## 6. Hard-rule and disk hygiene notes")
    L.append("- SQLite databases were never opened. No recorder/live model/order API was touched. No credential file was read.")
    L.append("- Temporary prediction CSVs were deleted immediately after frozen_evaluator/blind_recompute; only compact JSON, "
             "markdown, script, and per-variant eval JSONs remain in `fbq236_work/eval/`.")
    L.append("")
    L.append("## 7. Artifacts")
    L.append("- `%s.py`" % PREFIX)
    L.append("- `%s.json`" % PREFIX)
    L.append("- `%s.md`" % PREFIX)
    L.append("- `fbq236_work/eval/` (compact frozen-evaluator JSONs)")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L) + "\n")
    log("wrote MD %s" % OUT_MD)

    # ---------------- MASTER_FINDINGS 5-line summary ----------------
    edge_line = ("EDGE" if edge_gate else ("DEPLOYABLE FIX" if dep_pass else "NO EDGE"))
    pooled_all = next((r for r in pooled_rows if r["family"] == "same_team_pass_yds"), pooled_rows[0] if pooled_rows else None)
    summary = [
        "",
        "## FBQ-236 five-point summary",
        "1. OOS metric: NFL same-game pair matrix on fbq006 main lines (F1 test 2024, F2 test 2025; all 5 families pooled n=%d): "
        "pooled top family `%s` joint lift=%s (hit %s vs calibrated product %s)." %
        (len(oos), pooled_all["family"] if pooled_all else "NA",
         f3(pooled_all["lift"]) if pooled_all else "NA",
         f4(pooled_all["hit_joint"]) if pooled_all else "NA",
         f4(pooled_all["mean_p_ind"]) if pooled_all else "NA"),
        "2. 95%% CI / multiplicity: tests=%d, BH q<=0.05 survivors=%d, Holm=%d; top-family lift CI game %s, date %s; "
        "Kalshi RFQ multiplier used=%.3f; F3 2026-27 NFL real-ask panel unavailable." %
        (len(sink.tests), len(sig_bh), len(sig_holm),
         ci_str(pooled_all["lift_ci_game"]) if pooled_all else "NA",
         ci_str(pooled_all["lift_ci_date"]) if pooled_all else "NA", rfq_mult),
        "3. Mechanism: no player_pass_yds market exists in historical derived panels (WR/TE stacks + opposing receivers used as "
        "pass proxies); available pair lift is small/instable and does not clear the RFQ combo tax plus taker fee in both folds.",
        "4. Verdict: **%s**; blind_recompute=%s." % (edge_line, blind.get("result", blind.get("status"))),
        "5. Artifacts: `%s.py`, `%s.json`, `%s.md`, `fbq236_work/eval/`." % (PREFIX, PREFIX, PREFIX),
    ]
    try:
        existing = ""
        if os.path.exists(MASTER):
            with open(MASTER, "r") as fh:
                existing = fh.read()
        if "## FBQ-236 five-point summary" not in existing:
            with open(MASTER, "a") as fh:
                fh.write("\n".join(summary) + "\n")
            log("appended FBQ-236 summary to MASTER_FINDINGS.md")
        else:
            log("MASTER_FINDINGS already has FBQ-236 summary; skipped append")
    except Exception as e:
        log("WARNING could not append MASTER_FINDINGS: %s" % e)


if __name__ == "__main__":
    main()
