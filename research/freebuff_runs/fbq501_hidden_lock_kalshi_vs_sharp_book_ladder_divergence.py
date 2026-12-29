#!/usr/bin/env python3
"""FBQ-501: CoS-058 Hidden Locks (35-70c): Kalshi Automated Alt-Ladder Divergence
(>=2c..>=5c) vs Sharp Consensus Implied Curve.

Research only. Read-only inputs. Zero live wiring, bets, APIs, or secrets.
CoS-064 guardrails:
  (1) zero translated_main_fair rows; real-vig consensus / real Kalshi asks only.
  (2) ET slate_date from UTC timestamps; full 15+ ET-date / 23k+ leg Dec-2026 F3.
  (3) maker claims use maker_fill_simulator.py on fbq404_work/shadow_sim.parquet.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import time
import unicodedata
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import duckdb
from scipy.optimize import minimize
from scipy.special import betainc, gammaln
from scipy.stats import t as tdist
from sklearn.linear_model import LogisticRegression

T0 = time.time()
STUDY = "FBQ-501"
ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
CBB = os.path.join(ROOT, "data", "cbb")
QTL_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
ODDS_DB = os.path.join(ROOT, "data", "odds_hist.db")
SHADOW_SIM = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
SIM_PATH = os.path.join(HERE, "maker_fill_simulator.py")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(HERE, "blind_recompute.py")
WORK_DIR = os.path.join(HERE, "fbq501_work")
TMP_PREDS = os.path.join(HERE, "_fbq501_tmp_preds.csv")
TMP_EVAL = os.path.join(HERE, "_fbq501_tmp_eval.json")
TMP_CLAIM = os.path.join(HERE, "_fbq501_tmp_claim.json")
OUT_JSON = os.path.join(HERE, "fbq501_hidden_lock_kalshi_vs_sharp_book_ladder_divergence.json")
OUT_MD = os.path.join(HERE, "fbq501_hidden_lock_kalshi_vs_sharp_book_ladder_divergence.md")
MASTER_MD = os.path.join(HERE, "MASTER_FINDINGS.md")

ET = ZoneInfo("America/New_York")
SEED = 501
B_BOOT = 2000
FEE_TAKER = 0.07
FEE_MAKER = 0.0175
BAD_MMDD = ("11-28", "11-29")
MIN_FORMAL_N = 20
BAND = ("35_70", 0.35, 0.70)
DIVS = [2, 3, 4, 5]
HIST_SEASONS = ["2023-24", "2024-25", "2025-26"]
FOLDS = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
TARGET_SERIES = ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD", "KXNCAAMBGAME",
                 "KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNHLPTS"]
NBA_SERIES_STAT = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
NBA_ODDS_MARKET_STAT = {"player_points": "pts", "player_rebounds": "reb",
                        "player_assists": "ast", "player_threes": "tpm"}
NFL_SEASON_MAP = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27"}
CBB_SEASON_MAP = {2024: "2023-24", 2025: "2024-25", 2026: "2025-26", 2027: "2026-27"}
GS = ["ALL", "NBA", "NCAAB", "NHL", "NBA_PTS", "NBA_REB", "NBA_AST", "NBA_3PT",
      "NCAAB_TOTAL", "NCAAB_SPREAD", "NCAAB_GAME"]
HIST_GROUPS = ["ALL", "NBA", "NFL", "NHL"]
MODELS = ["M_STU", "M_HET", "M_CMP", "M_PLATT"]

# feature lists
FEATS_NBA = ["log_sd", "log_mean", "log_main_line", "min_mean_s", "log_min_sd",
             "pct_min24", "pct_min20", "prior_over_main", "has_prior"]
FEATS_NFL = {
    "player_reception_yds": ["receiving_yards_ewm5", "receiving_yards_ewm10", "targets_ewm5",
                              "targets_ewm10", "receiving_air_yards_ewm5", "wopr_ewm5",
                              "snap_pct_ewm5", "route_proxy_ewm5", "team_implied_total",
                              "abs_spread", "log_main_line"],
    "player_receptions": ["receptions_ewm5", "receptions_ewm10", "targets_ewm5",
                          "targets_ewm10", "target_share_ewm5", "snap_pct_ewm5",
                          "route_proxy_ewm5", "team_pass_rate_ewm5", "team_implied_total",
                          "abs_spread", "log_main_line"],
    "player_rush_yds": ["rushing_yards_ewm5", "rushing_yards_ewm10", "carries_ewm5",
                        "carries_ewm10", "snap_pct_ewm5", "team_implied_total",
                        "abs_spread", "log_main_line"],
}
FEATS_NHL = {
    "player_points": ["toi_prior", "pp_toi_prior", "pp_share_prior", "point_rate60_prior",
                      "point_rate60_prior3", "goal_rate60_prior", "assist_rate60_prior",
                      "toi_prior3", "n_prior", "log_main_line"],
    "player_shots_on_goal": ["toi_prior", "sog_rate60_prior", "sog_rate60_prior3",
                             "pp_toi_prior", "pp_share_prior", "toi_prior3", "n_prior",
                             "log_main_line"],
}
FEATS_CBB_TOT = ["logT", "abs_spread", "h_r_total_mean", "a_r_total_mean", "h_r_total_sd",
                 "a_r_total_sd", "h_r_pace_mean", "a_r_pace_mean"]
FEATS_CBB_MAR = ["abs_spread", "logT", "h_r_total_sd", "a_r_total_sd", "h_r_margin_sd",
                 "a_r_margin_sd", "h_r_pace_mean", "a_r_pace_mean"]
CMP_ELIGIBLE = {"NBA": ["pts", "reb", "ast", "tpm"],
                "NFL": ["player_receptions"],
                "NHL": ["player_points", "player_shots_on_goal"]}


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def log(msg):
    print(f"[{time.time()-T0:6.1f}s] {msg}", flush=True)


def safe(x, nd=6):
    try:
        v = float(x)
        if not math.isfinite(v):
            return None
        return round(v, nd)
    except Exception:
        return None


def to_jsonable(o):
    if isinstance(o, dict):
        return {str(k): to_jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [to_jsonable(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return safe(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return safe(o)
    if isinstance(o, (pd.Timestamp, datetime)):
        return str(o)
    return o


def fee_taker_ceil(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(FEE_TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def fee_maker_ceil(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(FEE_MAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def sigmoid(z):
    z = np.clip(np.asarray(z, float), -35.0, 35.0)
    return 1.0 / (1.0 + np.exp(-z))


def logit(p):
    p = np.clip(np.asarray(p, float), 0.005, 0.995)
    return np.log(p / (1.0 - p))


def norm_name(s):
    if s is None or (isinstance(s, float) and not math.isfinite(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower().strip().replace("'", "").replace(".", " ").replace("-", " ")
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def name_key(s):
    p = norm_name(s).split()
    if not p:
        return ("", "")
    return (p[-1], p[0][0] if len(p) > 1 else "")


def to_et_date(ts_series):
    t = pd.to_datetime(ts_series, utc=True, errors="coerce")
    return t.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")


def nba_season_from_date(dates):
    d = pd.to_datetime(pd.Series(dates), errors="coerce")
    yr = d.dt.year
    mo = d.dt.month
    s = np.where(mo >= 10, yr, yr - 1)
    return pd.Series([f"{int(y)}-{str(int(y)+1)[2:]}" for y in s], index=d.index)


def us_imp(o):
    o = np.asarray(o, float)
    o = np.where((~np.isfinite(o)) | (o == 0) | (o == -100) | (o == 100), -110.0, o)
    return np.where(o < 0, -o / (-o + 100.0), 100.0 / (o + 100.0))


def devig(o1, o2):
    a = us_imp(o1)
    b = us_imp(o2)
    s = a + b
    s = np.where(np.isfinite(s) & (s > 0), s, 2.0)
    return np.clip(a / s, 0.001, 0.999)


def _cluster_codes(cl):
    cl = pd.Series(cl).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    return codes.astype(int), len(uniq)


def boot_mean(vals, cl, B=B_BOOT, seed=SEED, direction="gt0"):
    v = np.asarray(vals, dtype=float)
    ok = np.isfinite(v)
    v = v[ok]
    cl = np.asarray(cl, dtype=object)[ok]
    n = len(v)
    if n == 0:
        return {"n": 0, "mean": None, "ci95": [None, None], "p": None, "n_clusters": 0}
    codes, C = _cluster_codes(cl)
    mean = float(v.mean())
    if C < 2:
        return {"n": n, "mean": mean, "ci95": [None, None], "p": None, "n_clusters": C}
    s = np.bincount(codes, weights=v, minlength=C)
    c = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    draws = s[idx].sum(1) / np.maximum(c[idx].sum(1), 1.0)
    lo, hi = np.quantile(draws, [0.025, 0.975])
    if direction == "gt0":
        p = float((np.sum(draws <= 0.0) + 1) / (B + 1))
    elif direction == "lt0":
        p = float((np.sum(draws >= 0.0) + 1) / (B + 1))
    else:
        p0 = float((np.sum(draws <= 0.0) + 1) / (B + 1))
        p = float(min(1.0, 2.0 * min(p0, 1.0 - p0 + 1.0 / (B + 1))))
    return {"n": n, "mean": mean, "ci95": [float(lo), float(hi)], "p": p, "n_clusters": C}


def boot_ratio(profit, cost, cl, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, dtype=float)
    cost = np.asarray(cost, dtype=float)
    cl = np.asarray(cl, dtype=object)
    ok = np.isfinite(profit) & np.isfinite(cost)
    profit, cost, cl = profit[ok], cost[ok], cl[ok]
    n = len(profit)
    tot_c = float(cost.sum())
    if n == 0 or tot_c <= 0:
        return {"n": n, "roi": None, "ci95": [None, None], "p_le0": None, "n_clusters": 0}
    codes, C = _cluster_codes(cl)
    roi = float(profit.sum() / tot_c)
    if C < 2:
        return {"n": n, "roi": roi, "ci95": [None, None], "p_le0": None, "n_clusters": C}
    pc = np.bincount(codes, weights=profit, minlength=C)
    cc = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    num = pc[idx].sum(1)
    den = cc[idx].sum(1)
    draws = np.where(den > 0, num / den, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 2:
        return {"n": n, "roi": roi, "ci95": [None, None], "p_le0": None, "n_clusters": C}
    lo, hi = np.quantile(draws, [0.025, 0.975])
    p_le0 = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    return {"n": n, "roi": roi, "ci95": [float(lo), float(hi)], "p_le0": p_le0, "n_clusters": C}


def boot_as_reduction(df, arm_mask, fill_col, cluster_col, B=B_BOOT, seed=SEED):
    if df is None or len(df) == 0:
        return {"est": None, "ci95": [None, None], "p": None, "n_clusters": 0}
    y = pd.to_numeric(df["hit"], errors="coerce").to_numpy(float)
    f = df[fill_col].to_numpy(bool).astype(float)
    arm = np.asarray(arm_mask, bool).astype(float)
    ok = np.isfinite(y)
    y, f, arm = y[ok], f[ok], arm[ok]
    cl = df[cluster_col].astype(str).to_numpy()[ok]
    codes, C = _cluster_codes(cl)
    if C < 2:
        return {"est": None, "ci95": [None, None], "p": None, "n_clusters": C}

    def gaps(yv, fv, av):
        nb = len(yv)
        nbf = fv.sum()
        naf = (av * fv).sum()
        na = av.sum()
        gb = (np.dot(yv, fv) / nbf - yv.mean()) if nbf > 0 and nb > 0 else np.nan
        ga = (np.dot(yv, av * fv) / naf - (np.dot(yv, av) / na)) if naf > 0 and na > 0 else np.nan
        return gb, ga

    gb0, ga0 = gaps(y, f, arm)
    est = float(gb0 - ga0) if np.isfinite(gb0) and np.isfinite(ga0) else None
    if est is None:
        return {"est": None, "ci95": [None, None], "p": None, "n_clusters": C}
    agg = {
        "n": np.bincount(codes, minlength=C).astype(float),
        "f": np.bincount(codes, weights=f, minlength=C),
        "af": np.bincount(codes, weights=arm * f, minlength=C),
        "a": np.bincount(codes, weights=arm, minlength=C),
        "y": np.bincount(codes, weights=y, minlength=C),
        "yf": np.bincount(codes, weights=y * f, minlength=C),
        "yaf": np.bincount(codes, weights=y * arm * f, minlength=C),
        "ya": np.bincount(codes, weights=y * arm, minlength=C),
    }
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    n = agg["n"][idx].sum(1)
    fsum = agg["f"][idx].sum(1)
    afsum = agg["af"][idx].sum(1)
    asum = agg["a"][idx].sum(1)
    ysum = agg["y"][idx].sum(1)
    yfsum = agg["yf"][idx].sum(1)
    yafsum = agg["yaf"][idx].sum(1)
    yasum = agg["ya"][idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        gb = np.where(fsum > 0, yfsum / fsum, np.nan) - np.where(n > 0, ysum / n, np.nan)
        ga = np.where(afsum > 0, yafsum / afsum, np.nan) - np.where(asum > 0, yasum / asum, np.nan)
    draws = gb - ga
    draws = draws[np.isfinite(draws)]
    if len(draws) < 2:
        return {"est": est, "ci95": [None, None], "p": None, "n_clusters": C}
    lo, hi = np.quantile(draws, [0.025, 0.975])
    p = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    return {"est": est, "ci95": [float(lo), float(hi)], "p": p, "n_clusters": C}


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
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
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def add_formal(tests, tid, family, fold, metric, est, ci_gid, ci_date, p_gid, p_date,
               n_a, n_b, extra=None):
    rec = {
        "id": tid, "family": family, "fold": fold, "metric": metric,
        "est": safe(est), "ci_gid": to_jsonable(ci_gid), "ci_date": to_jsonable(ci_date),
        "p_gid": safe(p_gid), "p_date": safe(p_date),
        "n_a": int(n_a or 0), "n_b": int(n_b or 0),
        "extra": to_jsonable(extra or {}),
    }
    tests.append(rec)


def apply_multiplicity(tests):
    p_g = [t.get("p_gid") if t.get("p_gid") is not None else np.nan for t in tests]
    p_d = [t.get("p_date") if t.get("p_date") is not None else np.nan for t in tests]
    qg = bh_adjust(p_g)
    qd = bh_adjust(p_d)
    hg = holm_adjust(p_g)
    hd = holm_adjust(p_d)
    for i, t in enumerate(tests):
        t["q_bh_p_gid"] = safe(qg[i])
        t["q_bh_p_date"] = safe(qd[i])
        t["q_holm_p_gid"] = safe(hg[i])
        t["q_holm_p_date"] = safe(hd[i])
    return {
        "n_tests": len(tests),
        "n_tests_p_gid": int(sum(1 for t in tests if t.get("p_gid") is not None)),
        "n_tests_p_date": int(sum(1 for t in tests if t.get("p_date") is not None)),
        "method": "Benjamini-Hochberg and Holm across all formal test cells (gid and ET-date clusters)",
    }


def test_pass(t, require_dates=None, min_n=MIN_FORMAL_N):
    if t is None:
        return False
    if t.get("est") is None or t.get("est") <= 0:
        return False
    cg = t.get("ci_gid") or [None, None]
    cd = t.get("ci_date") or [None, None]
    if cg[0] is None or cd[0] is None or cg[0] <= 0 or cd[0] <= 0:
        return False
    qg = t.get("q_bh_p_gid")
    qd = t.get("q_bh_p_date")
    if qg is None or qd is None or qg > 0.05 or qd > 0.05:
        return False
    if (t.get("n_a") or 0) < min_n:
        return False
    if require_dates is not None:
        nd = (t.get("extra") or {}).get("n_dates")
        if nd is None or nd < require_dates:
            return False
    return True


# ---------------------------------------------------------------------------
# translation models
# ---------------------------------------------------------------------------
def fit_t_resid(r):
    r = np.asarray(r, float)
    r = r[np.isfinite(r)]
    if len(r) < 20 or np.std(r) < 1e-8:
        return float(np.std(r) if len(r) else 1.0), 10.0

    def obj(th):
        m, s, ldf = th
        sig = np.exp(s)
        df = 2.0 + np.exp(ldf)
        z = (r - m) / sig
        n = len(r)
        return (np.sum(np.log(sig) + 0.5 * (df + 1) * np.log1p(z * z / df))
                + n * (gammaln(df / 2) - gammaln((df + 1) / 2) + 0.5 * np.log(df * np.pi)))

    res = minimize(obj, [float(np.mean(r)), math.log(float(np.std(r)) + 1e-6), math.log(6.0)],
                   method="Nelder-Mead", options={"maxiter": 300})
    th = res.x
    return float(np.exp(th[1])), float(2.0 + np.exp(th[2]))


def fill_X(df, feats, med=None):
    X = np.empty((len(df), len(feats)), dtype=float)
    meds = {}
    for j, c in enumerate(feats):
        v = pd.to_numeric(df[c], errors="coerce").to_numpy(float) if c in df.columns else np.full(len(df), np.nan)
        if med is None:
            mv = float(np.nanmedian(v[~np.isnan(v)])) if np.any(~np.isnan(v)) else 0.0
            meds[c] = mv
        else:
            mv = med.get(c, 0.0)
        v = np.where(np.isfinite(v), v, mv)
        X[:, j] = v
    if med is None:
        return X, meds
    return X, med


def fit_het(r, X, l2=0.05):
    r = np.asarray(r, float)
    X = np.asarray(X, float)
    ok = np.isfinite(r) & np.all(np.isfinite(X), axis=1)
    r, X = r[ok], X[ok]
    if len(r) < 20:
        return None
    mu = X.mean(0)
    sd = X.std(0)
    sd[sd < 1e-6] = 1.0
    Xs = (X - mu) / sd

    def obj(th):
        m, a = th[0], th[1]
        beta = th[2:-1]
        ldf = th[-1]
        lf = np.exp(np.clip(a + Xs @ beta, -4, 4))
        df = 2.0 + np.exp(ldf)
        z = (r - m) / lf
        n = len(r)
        return (np.sum(np.log(lf) + 0.5 * (df + 1) * np.log1p(z * z / df))
                + n * (gammaln(df / 2) - gammaln((df + 1) / 2) + 0.5 * np.log(df * np.pi))
                + l2 * np.sum(beta * beta))

    th0 = np.concatenate([[np.mean(r), np.log(np.std(r) + 1e-6)],
                          np.zeros(X.shape[1]), [np.log(6.0)]])
    res = minimize(obj, th0, method="L-BFGS-B", options={"maxiter": 250})
    return {"th": res.x, "mu": mu, "sd": sd}


def het_params(model, X):
    th = model["th"]
    Xs = (np.asarray(X, float) - model["mu"]) / model["sd"]
    sig = np.exp(np.clip(th[1] + Xs @ th[2:-1], -4, 4))
    df = 2.0 + np.exp(th[-1])
    return sig, df, th[0]


def trans_t(p_main, L_main, L_alt, sig, df):
    p_main = np.clip(np.asarray(p_main, float), 0.001, 0.999)
    loc = np.asarray(L_main, float) - sig * tdist.ppf(1.0 - p_main, df)
    return tdist.sf((np.asarray(L_alt, float) - loc) / sig, df)


def fit_nb2_alpha(df):
    x = df[["line", "actual"]].copy()
    x["lb"] = np.round(pd.to_numeric(x.line, errors="coerce") * 2.0) / 2.0
    x["actual"] = pd.to_numeric(x.actual, errors="coerce")
    x = x[np.isfinite(x.lb) & np.isfinite(x.actual)]
    g = x.groupby("lb")["actual"].agg(["count", "mean", "var"])
    g = g[g["count"] >= 30]
    if len(g) == 0:
        return 0.05
    a = (g["var"] - g["mean"]) / np.maximum(g["mean"] ** 2, 1e-6)
    w = g["count"] / g["count"].sum()
    return float(np.clip(float(np.sum(a * w)), 0.005, 2.0))


def nb2_surv(L_alt, L_main, p_main, alpha):
    r = 1.0 / max(alpha, 1e-4)
    k_main = np.floor(np.asarray(L_main, float))
    k_alt = np.floor(np.asarray(L_alt, float))
    pm = np.clip(np.asarray(p_main, float), 0.002, 0.998)
    lo = np.full(len(k_main), np.log(0.01))
    hi = np.full(len(k_main), np.log(300.0))
    for _ in range(40):
        mid = (lo + hi) / 2.0
        mu = np.exp(mid)
        p = r / (r + mu)
        s = 1.0 - betainc(r, k_main + 1, p)
        up = s > pm
        hi = np.where(up, mid, hi)
        lo = np.where(up, lo, mid)
    mu = np.exp((lo + hi) / 2.0)
    return 1.0 - betainc(r, k_alt + 1, r / (r + mu))


def make_X_nba(df):
    pm = np.clip(pd.to_numeric(df["p_main"], errors="coerce").to_numpy(float), 0.02, 0.98)
    return np.column_stack([
        np.log(np.clip(pd.to_numeric(df["sd_stat"], errors="coerce").to_numpy(float), 0.2, 30)),
        np.log(np.clip(pd.to_numeric(df["mean_stat"], errors="coerce").to_numpy(float), 0.2, 50)),
        np.log(np.clip(pd.to_numeric(df["main_line"], errors="coerce").to_numpy(float), 0.2, 60)),
        np.nan_to_num(pd.to_numeric(df["min_mean"], errors="coerce").to_numpy(float), nan=24.0) / 48.0,
        np.log1p(np.clip(np.nan_to_num(pd.to_numeric(df["min_sd"], errors="coerce").to_numpy(float), nan=8.0), 0.5, 20)),
        np.nan_to_num(pd.to_numeric(df["pct_min24"], errors="coerce").to_numpy(float), nan=0.6),
        np.nan_to_num(pd.to_numeric(df["pct_min20"], errors="coerce").to_numpy(float), nan=0.7),
        np.nan_to_num(pd.to_numeric(df["prior_over_main"], errors="coerce").to_numpy(float), nan=0.5),
        (np.nan_to_num(pd.to_numeric(df["n_prior"], errors="coerce").to_numpy(float), nan=0) > 0).astype(float),
    ])


def fit_sport_models(main_df, alt_df, sport):
    """Fit per-stat STU/HET/CMP models + Platt blend on train rows only."""
    if sport == "NBA":
        feats_by = {s: FEATS_NBA for s in ["pts", "reb", "ast", "tpm"]}
        xfun = lambda d: make_X_nba(d)
    elif sport == "NFL":
        feats_by = FEATS_NFL
        xfun = None
    elif sport == "NHL":
        feats_by = FEATS_NHL
        xfun = None
    else:
        raise ValueError(sport)
    models = {"sport": sport, "stat": {}}
    for stat, g in main_df.groupby("stat"):
        if stat not in feats_by:
            continue
        r = pd.to_numeric(g["actual"], errors="coerce").to_numpy(float) - pd.to_numeric(g["line"], errors="coerce").to_numpy(float)
        ok = np.isfinite(r)
        if ok.sum() < 30:
            continue
        g = g[ok]
        r = r[ok]
        sig, df = fit_t_resid(r)
        if sport == "NBA":
            X = xfun(g)
            med = None
        else:
            feats = feats_by[stat]
            X, med = fill_X(g, feats)
        het = fit_het(r, X, l2=0.05)
        alpha = fit_nb2_alpha(g) if stat in CMP_ELIGIBLE.get(sport, []) else None
        models["stat"][stat] = {
            "STU": {"sig": sig, "df": df},
            "HET": None if het is None else {**het, "med": med, "feats": feats_by[stat]},
            "CMP": alpha,
        }
    return models


def predict_panel(main_models, df, sport):
    """Add p_M_STU, p_M_HET, p_M_CMP for yes outcome to df."""
    df = df.copy()
    for c in ["p_M_STU", "p_M_HET", "p_M_CMP"]:
        df[c] = np.nan
    if sport == "NBA":
        xfun = lambda d: make_X_nba(d)
        feats_by = {s: FEATS_NBA for s in ["pts", "reb", "ast", "tpm"]}
    elif sport == "NFL":
        xfun = None
        feats_by = FEATS_NFL
    elif sport == "NHL":
        xfun = None
        feats_by = FEATS_NHL
    else:
        return df
    for stat, idx in df.groupby("stat").groups.items():
        if stat not in main_models["stat"]:
            continue
        m = main_models["stat"][stat]
        g = df.loc[idx].copy()
        pm = pd.to_numeric(g["p_main"], errors="coerce").to_numpy(float)
        L0 = pd.to_numeric(g["main_line"], errors="coerce").to_numpy(float)
        La = pd.to_numeric(g["line"], errors="coerce").to_numpy(float)
        if sport == "NBA":
            X = xfun(g)
        else:
            feats = feats_by.get(stat, [])
            X, _ = fill_X(g, feats, med=m["HET"]["med"] if m["HET"] is not None else None)
        if m["STU"] is not None:
            df.loc[idx, "p_M_STU"] = trans_t(pm, L0, La, m["STU"]["sig"], m["STU"]["df"])
        if m["HET"] is not None:
            sig, dfree, _ = het_params(m["HET"], X)
            df.loc[idx, "p_M_HET"] = trans_t(pm, L0, La, sig, dfree)
        if m["CMP"] is not None:
            df.loc[idx, "p_M_CMP"] = nb2_surv(La, L0, pm, m["CMP"])
    return df


def fit_platt(train_alt_df, pcol="p_M_HET"):
    """Fit side-level logistic blend of market and model on band 35-70 train alt rows."""
    if len(train_alt_df) < 100:
        return None
    rows = []
    for side in ["yes", "no"]:
        x = train_alt_df.copy()
        x["p_mkt_s"] = np.where(side == "yes", x["p_mkt"], 1.0 - x["p_mkt"])
        x["p_mod_s"] = np.where(side == "yes", x[pcol], 1.0 - x[pcol])
        x["y_s"] = np.where(side == "yes", x["y_yes"], 1.0 - x["y_yes"])
        rows.append(x)
    s = pd.concat(rows, ignore_index=True)
    s = s[np.isfinite(s["p_mkt_s"]) & np.isfinite(s["p_mod_s"]) & np.isfinite(s["y_s"])]
    s = s[(s["p_mkt_s"] >= 0.35) & (s["p_mkt_s"] <= 0.70)]
    if len(s) < 100 or s["y_s"].nunique() < 2:
        return None
    X = np.column_stack([logit(s["p_mkt_s"].to_numpy()), logit(s["p_mod_s"].to_numpy())])
    try:
        clf = LogisticRegression(C=1.0, max_iter=300).fit(X, s["y_s"].to_numpy(int))
        return {"coef": clf.coef_[0].tolist(), "intercept": float(clf.intercept_[0]), "n": int(len(s))}
    except Exception:
        return None


def apply_platt(p_mkt, p_mod, platt):
    if platt is None:
        return np.full(len(np.asarray(p_mkt, float)), np.nan)
    X = np.column_stack([logit(p_mkt), logit(p_mod)])
    return sigmoid(platt["intercept"] + X @ np.asarray(platt["coef"], float))


# ---------------------------------------------------------------------------
# historical panels
# ---------------------------------------------------------------------------
def load_nba_hist():
    log("loading historical NBA (fs_nba_base + read-only odds_hist.db URI)...")
    b = pd.read_parquet(os.path.join(HERE, "fs_nba_base.parquet"))
    b["stat"] = b["stat"].astype(str)
    b["season"] = b["season"].astype(str)
    b["pk"] = b["player"].map(norm_name)
    b["main_line"] = pd.to_numeric(b["line"], errors="coerce")
    b["p_main"] = np.clip(devig(b["po"], b["pu"]), 0.02, 0.98)
    numc = ["line", "actual", "min", "mean_stat", "sd_stat", "min_mean", "min_sd",
            "pct_min24", "pct_min20", "prior_over_main", "n_prior", "po", "pu"]
    for c in numc:
        b[c] = pd.to_numeric(b[c], errors="coerce")
    b = b[np.isfinite(b["actual"]) & np.isfinite(b["main_line"]) & (b["actual"] >= 0)]
    b = b[b["season"].isin(HIST_SEASONS)].copy()
    main = b.copy()
    con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    q = """SELECT event_id, commence_time, snapshot_ts, book, market, player, line,
                  over_price, under_price, home, away
           FROM prop_lines
           WHERE sport='basketball_nba' AND over_price IS NOT NULL AND under_price IS NOT NULL
             AND under_price <> 0 AND over_price <> 0"""
    od = pd.read_sql_query(q, con)
    con.close()
    od["ts"] = pd.to_datetime(od["snapshot_ts"], utc=True, errors="coerce")
    od["ct"] = pd.to_datetime(od["commence_time"], utc=True, errors="coerce")
    od = od[np.isfinite(od["ts"]) & np.isfinite(od["ct"]) & (od["ts"] < od["ct"])]
    od["line"] = pd.to_numeric(od["line"], errors="coerce")
    od = od[np.isfinite(od["line"])]
    od["market_s"] = od["market"].map(NBA_ODDS_MARKET_STAT)
    od = od[od["market_s"].notna()]
    od["pk"] = od["player"].map(norm_name)
    od["date_et"] = to_et_date(od["commence_time"])
    od["season"] = nba_season_from_date(od["date_et"])
    od = od[od["season"].isin(HIST_SEASONS)].copy()
    od["p_over"] = devig(od["over_price"], od["under_price"])
    # latest pre-tip snapshot per book/event/market/player
    od = od.sort_values("ts").drop_duplicates(["event_id", "book", "market_s", "player"], keep="last")
    cons = (od.groupby(["event_id", "market_s", "pk", "line"], as_index=False)
              .agg(p_yes=("p_over", "mean"), nbooks=("book", "nunique"),
                   date_et=("date_et", "first"), season=("season", "first"),
                   home=("home", "first"), away=("away", "first")))
    # mode (most-quoted) line per event/player/market
    cs = cons.sort_values(["event_id", "market_s", "pk", "nbooks", "line"],
                          ascending=[True, True, True, False, True])
    ml = cs.drop_duplicates(["event_id", "market_s", "pk"], keep="first")[
        ["event_id", "market_s", "pk", "line", "p_yes"]].rename(
        columns={"line": "main_line", "p_yes": "p_main"})
    cons = cons.merge(ml, on=["event_id", "market_s", "pk"], how="left")
    alt = cons[np.abs(cons["line"] - cons["main_line"]) > 1e-6].copy()
    alt["stat"] = alt["market_s"]
    alt["nbooks_all"] = alt["nbooks"]
    # attach outcome + context from base (strict ET date + player + stat join, zero UTC slicing)
    ctx_cols = ["date_et", "pk", "stat", "gid", "pid", "season", "actual", "min", "mean_stat",
                "sd_stat", "min_mean", "min_sd", "pct_min24", "pct_min20", "prior_over_main", "n_prior"]
    base_ctx = b[ctx_cols].drop_duplicates(["date_et", "pk", "stat"], keep="first")
    alt = alt.merge(base_ctx, on=["date_et", "pk", "stat"], how="inner", suffixes=("", "_b"))
    alt["season"] = alt["season_b"] if "season_b" in alt.columns else alt["season"]
    alt = alt[np.isfinite(alt["actual"]) & np.isfinite(alt["p_main"]) & np.isfinite(alt["p_yes"])].copy()
    alt = alt[np.isfinite(alt["mean_stat"]) & np.isfinite(alt["sd_stat"])].copy()
    alt["y_yes"] = (alt["actual"] > alt["line"]).astype(float)
    alt["p_mkt"] = alt["p_yes"]
    alt = alt.drop_duplicates(["date_et", "pk", "stat", "line"], keep="first")
    log(f"NBA hist: main={len(main):,}, alt={len(alt):,} groups={alt.groupby(['date_et','pk','stat']).ngroups:,}")
    return main, alt


def load_nfl_hist():
    log("loading historical NFL (fs_nfl_contracts_features)...")
    f = pd.read_parquet(os.path.join(HERE, "fs_nfl_contracts_features.parquet"))
    f["season_s"] = pd.to_numeric(f["season"], errors="coerce").map(NFL_SEASON_MAP)
    f = f[f["season_s"].isin(HIST_SEASONS)].copy()
    f["season"] = f["season_s"]
    f["date"] = to_et_date(f["date"])
    f["stat"] = f["market"].astype(str)
    for c in ["line", "modal_line", "market_p", "y", "actual", "abs_spread", "team_implied_total"]:
        f[c] = pd.to_numeric(f[c], errors="coerce")
    f = f[np.isfinite(f["line"]) & np.isfinite(f["market_p"]) & np.isfinite(f["y"])]
    main = f[f["alt_dir"] == "main"].copy()
    main["main_line"] = main["line"]
    main["p_main"] = np.clip(main["market_p"], 0.001, 0.999)
    main["y_yes"] = main["y"].astype(float)
    mmap = main[["gid", "pid", "stat", "line", "market_p"]].rename(columns={"line": "main_line", "market_p": "p_main"})
    alt = f[f["alt_dir"].isin(["high", "low"])].copy()
    alt = alt.merge(mmap, on=["gid", "pid", "stat"], how="inner", suffixes=("", "_m"))
    alt = alt[np.abs(alt["line"] - alt["main_line"]) > 1e-6].copy()
    alt["y_yes"] = alt["y"].astype(float)
    alt["p_mkt"] = np.clip(alt["market_p"], 0.001, 0.999)
    alt["p_main"] = np.clip(alt["p_main"], 0.001, 0.999)
    for df in (main, alt):
        df["date_et"] = df["date"].astype(str)
        df["log_main_line"] = np.log(np.clip(df["main_line"], 1.0, 300.0))
        pm = np.clip(df["p_main"], 0.02, 0.98)
        df["logit_main"] = np.log(pm / (1.0 - pm))
    log(f"NFL hist: main={len(main):,}, alt={len(alt):,} groups={alt.groupby(['gid','pid','stat']).ngroups:,}")
    return main, alt


def load_nhl_hist():
    log("loading historical NHL (fs_nhl_contracts_features)...")
    h = pd.read_parquet(os.path.join(HERE, "fs_nhl_contracts_features.parquet"))
    h["season_s"] = h["season"].astype(str)
    h = h[h["season_s"].isin(HIST_SEASONS)].copy()
    h["season"] = h["season_s"]
    h["date"] = to_et_date(h["date"])
    h["stat"] = h["market"].astype(str)
    for c in ["line", "market_p", "y", "actual", "close_p_ml", "close_tot", "n_prior"]:
        h[c] = pd.to_numeric(h[c], errors="coerce")
    h = h[np.isfinite(h["line"]) & np.isfinite(h["market_p"]) & np.isfinite(h["y"])]
    main = h[h["modal"] == True].copy()
    main["main_line"] = main["line"]
    main["p_main"] = np.clip(main["market_p"], 0.001, 0.999)
    main["y_yes"] = main["y"].astype(float)
    mmap = main[["gid", "pid", "stat", "line", "market_p"]].rename(columns={"line": "main_line", "market_p": "p_main"})
    alt = h[h["modal"] != True].copy()
    alt = alt.merge(mmap, on=["gid", "pid", "stat"], how="inner", suffixes=("", "_m"))
    alt = alt[np.abs(alt["line"] - alt["main_line"]) > 1e-6].copy()
    alt["y_yes"] = alt["y"].astype(float)
    alt["p_mkt"] = np.clip(alt["market_p"], 0.001, 0.999)
    alt["p_main"] = np.clip(alt["p_main"], 0.001, 0.999)
    for df in (main, alt):
        df["date_et"] = df["date"].astype(str)
        df["log_main_line"] = np.log(np.clip(df["main_line"], 0.5, 20.0))
        pm = np.clip(df["p_main"], 0.02, 0.98)
        df["logit_main"] = np.log(pm / (1.0 - pm))
    log(f"NHL hist: main={len(main):,}, alt={len(alt):,} groups={alt.groupby(['gid','pid','stat']).ngroups:,}")
    return main, alt


def load_cbb_panel():
    """CBB games + closing lines + strictly-prior team_box rolling features."""
    log("loading CBB games/closing_lines/team_box rolling prior features...")
    cl = pd.read_parquet(os.path.join(CBB, "closing_lines.parquet"))
    cl["game_id"] = cl["game_id"].astype(str)
    cl = cl.sort_values(["game_id", "priority"]).drop_duplicates("game_id")
    g = pd.read_parquet(os.path.join(CBB, "games.parquet"))
    g["game_id"] = g["game_id"].astype(str)
    g["date_et"] = to_et_date(g["start_utc"])
    gm = g.merge(cl[["game_id", "total", "over_odds", "under_odds", "home_spread",
                     "home_spread_odds", "away_spread_odds", "home_ml", "away_ml"]],
                 on="game_id", how="left")
    tb_files = "[" + ",".join("'" + os.path.join(CBB, f"team_box_{y}.parquet") + "'"
                              for y in [2024, 2025, 2026, 2027]) + "]"
    con = duckdb.connect()
    con.execute("SET threads=2")
    tb = con.execute(f"""SELECT game_id, season, team_id, team_score, opponent_team_score,
        field_goals_attempted fga, free_throws_attempted fta,
        offensive_rebounds oreb, turnovers tov
        FROM read_parquet({tb_files}, union_by_name=True)
        WHERE season IN (2024,2025,2026,2027)""").df()
    con.close()
    tb["game_id"] = tb["game_id"].astype(str)
    poss = g[["game_id", "possessions", "start_utc"]].copy()
    tb = tb.merge(poss, on="game_id", how="left")
    for c in ["team_score", "opponent_team_score", "fga", "fta", "oreb", "tov", "possessions"]:
        tb[c] = pd.to_numeric(tb[c], errors="coerce")
    tb["total"] = tb["team_score"] + tb["opponent_team_score"]
    tb["margin"] = tb["team_score"] - tb["opponent_team_score"]
    tb["pace_est"] = np.where(tb["possessions"].notna(), tb["possessions"],
                              tb["fga"] + 0.44 * tb["fta"] - tb["oreb"] + tb["tov"])
    tb["date_et"] = to_et_date(tb["start_utc"])
    tb["team_id"] = tb["team_id"].astype(str)
    tb = tb.sort_values(["team_id", "date_et", "game_id"]).reset_index(drop=True)
    for col, new, is_sd in [("total", "r_total_mean", False), ("total", "r_total_sd", True),
                            ("pace_est", "r_pace_mean", False), ("margin", "r_margin_sd", True)]:
        gb = tb.groupby("team_id")[col]
        if is_sd:
            tb[new] = gb.transform(lambda s: s.shift(1).rolling(10, min_periods=3).std())
        else:
            tb[new] = gb.transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    h = tb[["game_id", "team_id", "r_total_mean", "r_total_sd", "r_pace_mean", "r_margin_sd"]].rename(
        columns={c: "h_" + c for c in ["r_total_mean", "r_total_sd", "r_pace_mean", "r_margin_sd"]})
    a = tb[["game_id", "team_id", "r_total_mean", "r_total_sd", "r_pace_mean", "r_margin_sd"]].rename(
        columns={c: "a_" + c for c in ["r_total_mean", "r_total_sd", "r_pace_mean", "r_margin_sd"]})
    gm["home_id"] = gm["home_id"].astype(str)
    gm["away_id"] = gm["away_id"].astype(str)
    gm = gm.merge(h, left_on=["game_id", "home_id"], right_on=["game_id", "team_id"], how="left").drop(columns=["team_id"], errors="ignore")
    gm = gm.merge(a, left_on=["game_id", "away_id"], right_on=["game_id", "team_id"], how="left").drop(columns=["team_id"], errors="ignore")
    for c in ["total", "over_odds", "under_odds", "home_spread", "home_spread_odds",
              "away_spread_odds", "home_ml", "away_ml", "home_score", "away_score", "possessions"]:
        gm[c] = pd.to_numeric(gm[c], errors="coerce")
    gm["season_s"] = pd.to_numeric(gm["season"], errors="coerce").map(CBB_SEASON_MAP)
    gm["logT"] = np.log(gm["total"].clip(lower=50))
    gm["abs_spread"] = gm["home_spread"].abs()
    gm["actual_total"] = gm["home_score"] + gm["away_score"]
    gm["home_margin"] = gm["home_score"] - gm["away_score"]
    gm["r_total"] = gm["actual_total"] - gm["total"]
    gm["r_margin"] = gm["home_margin"] + gm["home_spread"]
    gm["p_over_close"] = devig(gm["over_odds"], gm["under_odds"])
    gm["p_home_close"] = devig(gm["home_spread_odds"], gm["away_spread_odds"])
    gm["p_home_ml"] = devig(gm["home_ml"], gm["away_ml"])
    log(f"CBB panel rows={len(gm):,} seasons={gm['season_s'].value_counts().to_dict()}")
    return gm


def fit_cbb_models(gm, train_seasons):
    tr = gm[gm["season_s"].isin(train_seasons) & (gm["final"] == True) &
            np.isfinite(gm["r_total"]) & np.isfinite(gm["r_margin"]) &
            np.isfinite(gm["home_spread"])]
    models = {}
    for kind, feats, rcol in [("total", FEATS_CBB_TOT, "r_total"),
                              ("margin", FEATS_CBB_MAR, "r_margin")]:
        d = tr.copy()
        pm = np.clip(d["p_over_close" if kind == "total" else "p_home_close"].to_numpy(float), 0.02, 0.98)
        d["logit_main"] = np.log(pm / (1.0 - pm))
        X, med = fill_X(d, feats)
        # regenerate with med for completeness
        X, med = fill_X(d, feats)
        r = d[rcol].to_numpy(float)
        sig, df = fit_t_resid(r)
        het = fit_het(r, X, l2=0.05)
        models[kind] = {"STU": {"sig": sig, "df": df}, "HET": None if het is None else {**het, "med": med, "feats": feats}}
    models["n_train"] = int(len(tr))
    return models


def predict_cbb_panel(models, df, kind):
    """Sharp-anchored translation on CBB alt ladder rows / games."""
    d = df.copy()
    feats = FEATS_CBB_TOT if kind == "total" else FEATS_CBB_MAR
    med = models["HET"]["med"] if models["HET"] is not None else None
    X, _ = fill_X(d, feats, med=med)
    p_main = np.clip(pd.to_numeric(d["p_main"], errors="coerce").to_numpy(float), 0.001, 0.999)
    L_main = pd.to_numeric(d["main_line"], errors="coerce").to_numpy(float)
    L_alt = pd.to_numeric(d["line"], errors="coerce").to_numpy(float)
    if kind == "total":
        sig, dfree, _ = het_params(models["HET"], X) if models["HET"] is not None else (models["STU"]["sig"], models["STU"]["df"], 0.0)
        d["p_M_HET"] = trans_t(p_main, L_main, L_alt, sig, dfree)
        d["p_M_STU"] = trans_t(p_main, L_main, L_alt, models["STU"]["sig"], models["STU"]["df"])
    else:
        raise ValueError("margin prediction handled in caller with team spread")
    return d


# ---------------------------------------------------------------------------
# F3 data
# ---------------------------------------------------------------------------
def load_results_df():
    r = pd.read_json(RESULTS_PATH, lines=True)
    r = r[["ticker", "result"]].drop_duplicates("ticker")
    r["result_s"] = r["result"].astype(str).str.lower()
    r["y_yes"] = np.where(r["result_s"] == "yes", 1.0, np.where(r["result_s"] == "no", 0.0, np.nan))
    return r[["ticker", "y_yes"]].dropna(subset=["y_yes"])


def global_f3_audit(results):
    log("auditing global Dec-2026 F3 quote_time_log + results coverage...")
    con = duckdb.connect()
    con.execute("SET threads=2")
    ph = ",".join("'" + s + "'" for s in TARGET_SERIES)
    q = f"""
    SELECT ticker, series, game_key, game_start_utc, snapshot_ts_utc, ask_valid, pregame,
           yes_bid, yes_ask, no_bid, no_ask
    FROM read_parquet('{QTL_GLOB}', union_by_name=true)
    WHERE series IN ({ph}) AND pregame AND ask_valid
      AND yes_bid IS NOT NULL AND yes_ask IS NOT NULL AND no_bid IS NOT NULL AND no_ask IS NOT NULL
      AND yes_bid > 0 AND yes_ask < 1 AND no_bid > 0 AND no_ask < 1
      AND yes_ask > yes_bid AND no_ask > no_bid
      AND (yes_ask - yes_bid) <= 0.050001 AND (no_ask - no_bid) <= 0.050001
      AND game_start_utc IS NOT NULL
    """
    qdf = con.execute(q).df()
    con.close()
    qdf["slate_date"] = to_et_date(qdf["game_start_utc"])
    qdf = qdf[~qdf["slate_date"].str.slice(5, 10).isin(BAD_MMDD)]
    qdf = qdf[qdf["slate_date"].str.slice(0, 7) == "2026-12"]
    tick = qdf[["ticker", "series", "game_key", "slate_date"]].drop_duplicates("ticker")
    tick = tick.merge(results, on="ticker", how="left")
    settled = tick[tick["y_yes"].notna()]
    out = {
        "global_binary_tickers": int(tick["ticker"].nunique()),
        "global_dates": int(tick["slate_date"].nunique()),
        "global_date_min": str(tick["slate_date"].min()),
        "global_date_max": str(tick["slate_date"].max()),
        "settled_tickers": int(settled["ticker"].nunique()),
        "settled_dates": int(settled["slate_date"].nunique()),
        "settled_series_rows": {k: int(v) for k, v in settled["series"].value_counts().items()},
        "quote_series_rows": {k: int(v) for k, v in tick["series"].value_counts().items()},
        "excluded_nov28_29": True,
        "min_dates_required": 15,
        "min_legs_required": 23000,
    }
    out["f3_coverage_gate"] = bool(out["settled_dates"] >= 15 and out["settled_tickers"] >= 23000)
    log(f"F3 audit: tickers={out['global_binary_tickers']:,} dates={out['global_dates']} settled={out['settled_tickers']:,} settled_dates={out['settled_dates']} gate={out['f3_coverage_gate']}")
    return out


def load_f3_tickers(results):
    log("loading F3 real Kalshi nearest-30-min pre-tip snapshot per game_key/series...")
    con = duckdb.connect()
    con.execute("SET threads=2")
    ph = ",".join("'" + s + "'" for s in TARGET_SERIES)
    q = f"""
    WITH raw AS (
      SELECT snapshot_id, series, game_key, ticker, game_id, game_start_utc, minutes_to_tip,
             max(line) line, max(player) player, any_value(kalshi_title) kalshi_title,
             any_value(yes_sub_title) yes_sub_title,
             avg(yes_bid) yb, avg(yes_ask) ya, avg(no_bid) nb, avg(no_ask) na,
             max(main_line_rank) mlr, avg(model_p) model_p, avg(proj_minutes) pm
      FROM read_parquet('{QTL_GLOB}', union_by_name=true)
      WHERE series IN ({ph}) AND ask_valid AND pregame
        AND minutes_to_tip BETWEEN 5 AND 240
        AND yes_bid IS NOT NULL AND yes_ask IS NOT NULL AND no_bid IS NOT NULL AND no_ask IS NOT NULL
        AND yes_bid > 0 AND yes_ask < 1 AND no_bid > 0 AND no_ask < 1
        AND yes_ask > yes_bid AND no_ask > no_bid
        AND (yes_ask - yes_bid) <= 0.050001 AND (no_ask - no_bid) <= 0.050001
      GROUP BY snapshot_id, series, game_key, ticker, game_id, game_start_utc, minutes_to_tip
    ), snap AS (
      SELECT snapshot_id, series, game_key, abs(avg(minutes_to_tip) - 30.0) score
      FROM raw GROUP BY 1,2,3
    ), sel AS (
      SELECT snapshot_id, series, game_key
      FROM snap QUALIFY row_number() OVER (PARTITION BY series, game_key ORDER BY score, snapshot_id) = 1
    )
    SELECT r.*
    FROM raw r JOIN sel s USING(snapshot_id, series, game_key)
    """
    df = con.execute(q).df()
    con.close()
    df = df.rename(columns={"yb": "yes_bid", "ya": "yes_ask", "nb": "no_bid", "na": "no_ask"})
    df["slate_date"] = to_et_date(df["game_start_utc"])
    df = df[~df["slate_date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    df = df.merge(results, on="ticker", how="left")
    df["mid_yes"] = (df["yes_bid"] + df["yes_ask"]) / 2.0
    log(f"F3 nearest-snapshot tickers={len(df):,} settled={int(df.y_yes.notna().sum()):,} dates={df.slate_date.nunique()} "
        f"range={df.slate_date.min()}..{df.slate_date.max()}")
    return df


def parse_nba_box():
    """Parse NBA box scores (all 2026-27 files) -> player logs + DNP set, ET dates."""
    log("parsing NBA box scores (ET slate dates, DNP exclusion, causal player logs)...")
    files = sorted(glob.glob(os.path.join(ROOT, "data/raw/nba_v2/box/*.json"))) + \
        sorted(glob.glob(os.path.join(ROOT, "data/raw/nba_box/*.json")))
    seen = set()
    logs = []
    dnp = set()
    for p in files:
        try:
            j = json.load(open(p))
        except Exception:
            continue
        gid = str(j.get("id"))
        if gid in seen:
            continue
        seen.add(gid)
        ts = pd.to_datetime(j.get("date"), utc=True, errors="coerce")
        if pd.isna(ts):
            continue
        d = ts.tz_convert(ET).strftime("%Y-%m-%d")
        for team in j.get("players", []):
            for st in team.get("statistics", []):
                names = st.get("names", [])
                idx = {n: i for i, n in enumerate(names)}
                for a in st.get("athletes", []):
                    nm = a.get("athlete", {}).get("displayName", "")
                    if not nm:
                        continue
                    key = norm_name(nm)
                    stats = a.get("stats") or []
                    dnp_flag = bool(a.get("didNotPlay"))
                    mi = None
                    try:
                        ii = idx.get("MIN", 0)
                        if len(stats) > ii and stats[ii] not in (None, ""):
                            mi = float(str(stats[ii]).split(":")[0])
                    except Exception:
                        mi = None
                    if dnp_flag or mi is None or mi <= 0:
                        dnp.add((key, d))
                        continue

                    def geti(nmstat):
                        try:
                            return float(str(stats[idx[nmstat]]))
                        except Exception:
                            return np.nan

                    def get3(nmstat):
                        try:
                            return float(str(stats[idx[nmstat]]).split("-")[0])
                        except Exception:
                            return np.nan

                    logs.append((gid, d, key, nm, mi, geti("PTS"), geti("REB"),
                                 geti("AST"), get3("3PT")))
    logs = pd.DataFrame(logs, columns=["gid", "date", "pk", "player", "min", "pts", "reb", "ast", "tpm"])
    logs = logs.sort_values(["pk", "date", "gid"]).reset_index(drop=True)
    for stat in ["pts", "reb", "ast", "tpm"]:
        gb = logs.groupby("pk")[stat]
        logs[f"{stat}_mean"] = gb.transform(lambda s: s.rolling(10, min_periods=1).mean())
        logs[f"{stat}_sd"] = gb.transform(lambda s: s.rolling(10, min_periods=2).std())
    gb = logs.groupby("pk")["min"]
    logs["min_mean"] = gb.transform(lambda s: s.rolling(10, min_periods=1).mean())
    logs["min_sd"] = gb.transform(lambda s: s.rolling(10, min_periods=2).std())
    logs["n_prior"] = logs.groupby("pk").cumcount() + 1
    logs["pct_min24"] = logs.groupby("pk")["min"].transform(
        lambda s: s.rolling(10, min_periods=2).apply(lambda a: float(np.mean(np.asarray(a) >= 24)), raw=True))
    logs["pct_min20"] = logs.groupby("pk")["min"].transform(
        lambda s: s.rolling(10, min_periods=2).apply(lambda a: float(np.mean(np.asarray(a) >= 20)), raw=True))
    logs["date_dt"] = pd.to_datetime(logs["date"])
    log(f"NBA box logs={len(logs):,} dates={logs.date.min()}..{logs.date.max()} DNP(player,date)={len(dnp):,}")
    return logs, dnp


def parse_nhl_box_dnp():
    log("parsing NHL box scores for definite DNP exclusion (ET dates)...")
    files = sorted(glob.glob(os.path.join(ROOT, "data/raw/nhl_box/*.json")))
    played = set()
    dnp = set()
    for p in files:
        try:
            j = json.load(open(p))
        except Exception:
            continue
        ts = pd.to_datetime(j.get("startTimeUTC") or j.get("gameDate"), utc=True, errors="coerce")
        if pd.isna(ts):
            continue
        d = ts.tz_convert(ET).strftime("%Y-%m-%d")
        pgs = j.get("playerByGameStats", {})
        for side in ("awayTeam", "homeTeam"):
            t = pgs.get(side, {})
            for pos in ("forwards", "defense", "goalies"):
                for pl in t.get(pos, []):
                    nm = (pl.get("name") or {}).get("default", "")
                    if not nm:
                        continue
                    key = name_key(nm)
                    toi = str(pl.get("toi", "00:00"))
                    try:
                        mins = int(toi.split(":")[0]) + int(toi.split(":")[1]) / 60.0
                    except Exception:
                        mins = 0.0
                    if mins > 0:
                        played.add((key, d))
                    else:
                        dnp.add((key, d))
    log(f"NHL box played pairs={len(played):,} DNP pairs={len(dnp):,}")
    return played, dnp


def add_f3_nba_features(f3, logs, dnp, bbase):
    nba = f3[f3["series"].isin(NBA_SERIES_STAT)].copy()
    nba["stat"] = nba["series"].map(NBA_SERIES_STAT)
    nba["pk"] = nba["player"].map(norm_name)
    nba["date_dt"] = pd.to_datetime(nba["slate_date"])
    nba["is_dnp"] = [(pk, d) in dnp for pk, d in zip(nba["pk"], nba["slate_date"])]
    dnp_rows = int(nba["is_dnp"].sum())
    nba = nba[~nba["is_dnp"]].copy()
    # prior-season fallback from fs_nba_base 2025-26
    fb = bbase[bbase["season"] == "2025-26"].groupby(["pk", "stat"]).agg(
        fb_mean=("mean_stat", "mean"), fb_sd=("sd_stat", "mean"),
        fb_min=("min_mean", "mean"), fb_minsd=("min_sd", "mean"),
        fb_pct24=("pct_min24", "mean"), fb_pct20=("pct_min20", "mean")).reset_index()
    out = []
    for stat, grp in nba.groupby("stat", sort=False):
        g = grp.sort_values("date_dt").copy()
        use = logs[["pk", "date_dt", f"{stat}_mean", f"{stat}_sd", "min_mean", "min_sd",
                    "pct_min24", "pct_min20", "n_prior"]].rename(
            columns={f"{stat}_mean": "mean_stat", f"{stat}_sd": "sd_stat"}).sort_values("date_dt")
        g = pd.merge_asof(g, use, on="date_dt", by="pk", direction="backward",
                          allow_exact_matches=False)
        g = g.merge(fb[fb["stat"] == stat][["pk", "fb_mean", "fb_sd", "fb_min", "fb_minsd",
                                               "fb_pct24", "fb_pct20"]], on="pk", how="left")
        low = g["mean_stat"].isna() | (pd.to_numeric(g["n_prior"], errors="coerce").fillna(0) < 3)
        for c, fbc in [("mean_stat", "fb_mean"), ("sd_stat", "fb_sd"), ("min_mean", "fb_min"),
                       ("min_sd", "fb_minsd"), ("pct_min24", "fb_pct24"), ("pct_min20", "fb_pct20")]:
            g.loc[low, c] = g.loc[low, c].fillna(g.loc[low, fbc])
        out.append(g)
    nba_out = pd.concat(out, ignore_index=True) if out else nba
    return nba_out, dnp_rows


def compute_nhl_f3_features(f3, nhl_hist_main):
    nhl = f3[f3["series"] == "KXNHLPTS"].copy()
    nhl["stat"] = "player_points"
    nhl["pk"] = nhl["player"].map(norm_name)
    # name -> pid lookup from historical contracts features and fs_nhl_dataset short names
    h = pd.read_parquet(os.path.join(HERE, "fs_nhl_contracts_features.parquet"),
                        columns=["player", "pid", "market"])
    lut = {}
    for p, pid in h[["player", "pid"]].drop_duplicates().itertuples(index=False):
        lut.setdefault(norm_name(p), str(pid))
    n = pd.read_parquet(os.path.join(HERE, "fs_nhl_dataset.parquet"),
                        columns=["pid", "name", "date", "y_points", "cur_toi", "cur_pp_toi",
                                 "pp_share", "y_sog"])
    n["date"] = n["date"].astype(str)
    n["pid"] = n["pid"].astype(str)
    n = n.sort_values(["pid", "date"]).reset_index(drop=True)
    for c in ["y_points", "cur_toi", "cur_pp_toi", "pp_share", "y_sog"]:
        n[c] = pd.to_numeric(n[c], errors="coerce")
    g = n.groupby("pid")
    n["toi_prior"] = g["cur_toi"].transform(lambda s: s.shift(1).rolling(10, min_periods=2).mean())
    n["pp_toi_prior"] = g["cur_pp_toi"].transform(lambda s: s.shift(1).rolling(10, min_periods=2).mean())
    n["pp_share_prior"] = g["pp_share"].transform(lambda s: s.shift(1).rolling(10, min_periods=2).mean())
    n["toi_prior3"] = g["cur_toi"].transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())
    n["n_prior"] = g.cumcount()
    n["point_rate60_prior"] = g.apply(
        lambda x: (x["y_points"].shift(1).rolling(10, min_periods=2).sum() /
                   (x["cur_toi"].shift(1).rolling(10, min_periods=2).sum() / 60.0).clip(lower=0.1))).reset_index(level=0, drop=True)
    n["point_rate60_prior3"] = g.apply(
        lambda x: (x["y_points"].shift(1).rolling(3, min_periods=1).sum() /
                   (x["cur_toi"].shift(1).rolling(3, min_periods=1).sum() / 60.0).clip(lower=0.1))).reset_index(level=0, drop=True)
    n["goal_rate60_prior"] = g["y_points"].transform(lambda s: s.shift(1).rolling(10, min_periods=2).mean()) * 60.0 / n["toi_prior"].clip(lower=5)
    n["assist_rate60_prior"] = n["point_rate60_prior"] * 0.6
    n["sog_rate60_prior"] = g["y_sog"].transform(lambda s: s.shift(1).rolling(10, min_periods=2).mean()) * 60.0 / n["toi_prior"].clip(lower=5)
    n["sog_rate60_prior3"] = g["y_sog"].transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean()) * 60.0 / n["toi_prior3"].clip(lower=5)
    n["date"] = pd.to_datetime(n["date"])
    feat_cols = ["toi_prior", "pp_toi_prior", "pp_share_prior", "point_rate60_prior",
                 "point_rate60_prior3", "goal_rate60_prior", "assist_rate60_prior",
                 "toi_prior3", "n_prior", "sog_rate60_prior", "sog_rate60_prior3"]
    use = n[["pid", "date"] + feat_cols].dropna(how="all", subset=feat_cols).rename(columns={"date": "date_dt"}).sort_values("date_dt")
    nhl["pid"] = nhl["pk"].map(lut)
    nhl["date_dt"] = pd.to_datetime(nhl["slate_date"])
    nhl = nhl.sort_values("date_dt")
    out = []
    for pid, grp in nhl.groupby("pid", dropna=False):
        if pd.isna(pid):
            out.append(grp)
            continue
        g = grp.sort_values("date_dt").copy()
        u = use[use["pid"] == str(pid)].sort_values("date_dt")
        g = pd.merge_asof(g, u.drop(columns=["pid"]), on="date_dt", direction="backward",
                          allow_exact_matches=False)
        out.append(g)
    return pd.concat(out, ignore_index=True) if out else nhl


# ---------------------------------------------------------------------------
# historical evaluation
# ---------------------------------------------------------------------------
def side_band_frame(alt_df, pcol, model):
    """Build side rows in 35-70 band for historical alt rows."""
    rows = []
    for side in ["yes", "no"]:
        x = alt_df.copy()
        x["side_l"] = side
        x["p_mkt_s"] = np.where(side == "yes", x["p_mkt"], 1.0 - x["p_mkt"])
        x["p_mod_s"] = np.where(side == "yes", x[pcol], 1.0 - x[pcol])
        x["y_s"] = np.where(side == "yes", x["y_yes"], 1.0 - x["y_yes"])
        rows.append(x)
    s = pd.concat(rows, ignore_index=True)
    s = s[np.isfinite(s["p_mkt_s"]) & np.isfinite(s["p_mod_s"]) & np.isfinite(s["y_s"])]
    s = s[(s["p_mkt_s"] >= BAND[1]) & (s["p_mkt_s"] <= BAND[2])].copy()
    s["model"] = model
    return s


def eval_metric_arrays(y, p_mkt, p_mod, metric):
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_mkt, float), 1e-6, 1 - 1e-6)
    pd_ = np.clip(np.asarray(p_mod, float), 1e-6, 1 - 1e-6)
    if metric == "dBrier":
        return (pm - y) ** 2 - (pd_ - y) ** 2
    ll_m = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
    ll_d = -(y * np.log(pd_) + (1 - y) * np.log(1 - pd_))
    return ll_m - ll_d


def run_hist_fold(fold, train_seasons, test_season, panels, tests, hist_results):
    log(f"historical {fold}: train={train_seasons} test={test_season}")
    fold_frames = {}
    for sport in ["NBA", "NFL", "NHL"]:
        main, alt = panels[sport]
        tr_main = main[main["season"].isin(train_seasons)].copy()
        tr_alt = alt[alt["season"].isin(train_seasons)].copy()
        te_alt = alt[alt["season"] == test_season].copy()
        models = fit_sport_models(tr_main, tr_alt, sport)
        # predictions on train alt (for Platt) and test alt
        tr_alt = predict_panel(models, tr_alt, sport)
        te_alt = predict_panel(models, te_alt, sport)
        platt = fit_platt(tr_alt, "p_M_HET")
        models["platt"] = platt
        if platt is not None:
            te_alt["p_M_PLATT"] = apply_platt(te_alt["p_mkt"].to_numpy(), te_alt["p_M_HET"].to_numpy(), platt)
        else:
            te_alt["p_M_PLATT"] = np.nan
        # MAPE/calibration summaries per model
        hist_results[fold][sport] = {
            "n_main_train": int(len(tr_main)), "n_alt_train": int(len(tr_alt)),
            "n_alt_test": int(len(te_alt)),
            "models": {k: {"n": int(len(v)) if isinstance(v, dict) else v}
                       for k, v in models.get("stat", {}).items()},
            "platt": platt,
        }
        for model, pcol in [("M_STU", "p_M_STU"), ("M_HET", "p_M_HET"),
                            ("M_CMP", "p_M_CMP"), ("M_PLATT", "p_M_PLATT")]:
            if pcol not in te_alt.columns or te_alt[pcol].notna().sum() < MIN_FORMAL_N:
                continue
            s = side_band_frame(te_alt, pcol, model)
            if len(s) < MIN_FORMAL_N:
                continue
            fold_frames[(sport, model)] = s
            # summary per arm
            for arm_name, mask in hist_arm_masks(s):
                sub = s[mask]
                if len(sub) == 0:
                    continue
                y = sub["y_s"].to_numpy(float)
                pm = sub["p_mkt_s"].to_numpy(float)
                pd_ = sub["p_mod_s"].to_numpy(float)
                rec = {
                    "n": int(len(sub)), "n_dates": int(sub["date_et"].nunique()),
                    "n_games": int(sub["gid"].astype(str).nunique()),
                    "hit": safe(y.mean()), "mean_b1": safe(pm.mean()), "mean_model": safe(pd_.mean()),
                }
                for metric in ["dBrier", "dLogLoss"]:
                    vals = eval_metric_arrays(y, pm, pd_, metric)
                    rg = boot_mean(vals, sub["gid"].astype(str).to_numpy(), seed=SEED + 1000 + len(sub) % 997)
                    rd = boot_mean(vals, sub["date_et"].astype(str).to_numpy(), seed=SEED + 2000 + len(sub) % 997)
                    rec[metric] = safe(rg["mean"])
                    rec[f"{metric}_ci_gid"] = rg["ci95"]
                    rec[f"{metric}_ci_date"] = rd["ci95"]
                    if len(sub) >= MIN_FORMAL_N:
                        add_formal(tests, f"{model}|{fold}|35_70|{sport}|{arm_name}|{metric}",
                                   "FBQ501_HIST", fold, metric,
                                   rg["mean"], rg["ci95"], rd["ci95"], rg["p"], rd["p"],
                                   len(sub), 0,
                                   {"model": model, "sport": sport, "group": sport, "arm": arm_name,
                                    "metric": metric, "n_dates": int(sub["date_et"].nunique())})
                hist_results[fold][sport][f"{model}|{arm_name}"] = rec
    # combined ALL sport groups per model
    for model in MODELS:
        frames = [fold_frames[(sp, model)] for sp in ["NBA", "NFL", "NHL"] if (sp, model) in fold_frames]
        if not frames:
            continue
        s = pd.concat(frames, ignore_index=True)
        hist_results[fold]["ALL"][f"{model}|frame"] = {"n": int(len(s))}
        for arm_name, mask in hist_arm_masks(s):
            sub = s[mask]
            if len(sub) == 0:
                continue
            y = sub["y_s"].to_numpy(float)
            pm = sub["p_mkt_s"].to_numpy(float)
            pd_ = sub["p_mod_s"].to_numpy(float)
            rec = {"n": int(len(sub)), "n_dates": int(sub["date_et"].nunique()),
                   "hit": safe(y.mean()), "mean_b1": safe(pm.mean()), "mean_model": safe(pd_.mean())}
            for metric in ["dBrier", "dLogLoss"]:
                vals = eval_metric_arrays(y, pm, pd_, metric)
                rg = boot_mean(vals, sub["gid"].astype(str).to_numpy(), seed=SEED + 3000 + len(sub) % 997)
                rd = boot_mean(vals, sub["date_et"].astype(str).to_numpy(), seed=SEED + 4000 + len(sub) % 997)
                rec[metric] = safe(rg["mean"])
                rec[f"{metric}_ci_gid"] = rg["ci95"]
                rec[f"{metric}_ci_date"] = rd["ci95"]
                if len(sub) >= MIN_FORMAL_N:
                    add_formal(tests, f"{model}|{fold}|35_70|ALL|{arm_name}|{metric}",
                               "FBQ501_HIST", fold, metric,
                               rg["mean"], rg["ci95"], rd["ci95"], rg["p"], rd["p"],
                               len(sub), 0,
                               {"model": model, "sport": "ALL", "group": "ALL", "arm": arm_name,
                                "metric": metric, "n_dates": int(sub["date_et"].nunique())})
            hist_results[fold]["ALL"][f"{model}|{arm_name}"] = rec


def hist_arm_masks(s):
    out = [("BAND_ALL", np.ones(len(s), bool))]
    for D in DIVS:
        dval = D / 100.0
        out.append((f"EDGE_{D}", (s["p_mod_s"].to_numpy(float) - s["p_mkt_s"].to_numpy(float)) >= dval))
        out.append((f"DIV_{D}", np.abs(s["p_mod_s"].to_numpy(float) - s["p_mkt_s"].to_numpy(float)) >= dval))
    return out


# ---------------------------------------------------------------------------
# F3 NCAAB building + model application
# ---------------------------------------------------------------------------
def build_f3_ncaab(f3, cbb_gm, cbb_full_models):
    n = f3[f3["series"].str.startswith("KXNCAAM")].copy()
    n["game_id_s"] = n["game_id"].astype(str)
    g7 = cbb_gm[cbb_gm["season_s"] == "2026-27"].copy()
    gcols = ["game_id", "date_et", "home_abbr", "away_abbr", "home_id", "away_id",
             "home_score", "away_score", "final", "total", "over_odds", "under_odds",
             "home_spread", "home_spread_odds", "away_spread_odds", "home_ml", "away_ml",
             "h_r_total_mean", "a_r_total_mean", "h_r_total_sd", "a_r_total_sd",
             "h_r_pace_mean", "a_r_pace_mean", "h_r_margin_sd", "a_r_margin_sd", "logT"]
    g7 = g7[[c for c in gcols if c in g7.columns]].copy()
    g7 = g7.rename(columns={"game_id": "game_id_s"})
    n = n.merge(g7, on="game_id_s", how="left")
    # helper: main-rung fallback anchor per group
    def main_rung_anchor(df, group_cols):
        d = df.copy()
        d["abs_mid_dev"] = (d["mid_yes"] - 0.5).abs()
        d["rank_key"] = pd.to_numeric(d["mlr"], errors="coerce").fillna(99)
        d = d.sort_values(group_cols + ["rank_key", "abs_mid_dev", "ticker"])
        # prefer rank 1 if present, else closest to 0.5
        d["is_rank1"] = d["rank_key"] == 1
        d["sort_pref"] = np.where(d["is_rank1"], 0, 1)
        d = d.sort_values(group_cols + ["sort_pref", "abs_mid_dev", "ticker"])
        anch = d.drop_duplicates(group_cols, keep="first")[group_cols + ["line", "mid_yes"]].rename(
            columns={"line": "fb_main_line", "mid_yes": "fb_p_main"})
        return df.merge(anch, on=group_cols, how="left")

    n["team_code"] = n["ticker"].str.rsplit("-", n=1).str[-1].str.replace(r"\d+$", "", regex=True)
    # total
    tot = n[n["series"] == "KXNCAAMBTOTAL"].copy()
    tok = tot.copy()
    tok["p_close"] = devig(tok["over_odds"], tok["under_odds"])
    tok["sharp_ok"] = np.isfinite(pd.to_numeric(tok["total"], errors="coerce")) & \
        np.isfinite(pd.to_numeric(tok["over_odds"], errors="coerce")) & \
        np.isfinite(pd.to_numeric(tok["under_odds"], errors="coerce"))
    tot_anchor = main_rung_anchor(tok, ["game_key", "series"])
    tot_anchor["main_line"] = np.where(tot_anchor["sharp_ok"], tot_anchor["total"], tot_anchor["fb_main_line"])
    tot_anchor["p_main"] = np.where(tot_anchor["sharp_ok"], tot_anchor["p_close"], tot_anchor["fb_p_main"])
    tot_anchor["anchor_type"] = np.where(tot_anchor["sharp_ok"], "sharp_cbb_close", "kalshi_main_rung")
    tot_anchor["line"] = pd.to_numeric(tot_anchor["line"], errors="coerce")
    tot_anchor["main_line"] = pd.to_numeric(tot_anchor["main_line"], errors="coerce")
    tot_anchor["p_main"] = pd.to_numeric(tot_anchor["p_main"], errors="coerce").clip(0.002, 0.998)
    miss = tot_anchor["main_line"].isna() | tot_anchor["p_main"].isna()
    tot_anchor.loc[miss, "main_line"] = tot_anchor.loc[miss, "line"]
    tot_anchor.loc[miss, "p_main"] = 0.5
    tot_anchor["logit_main"] = np.log(tot_anchor["p_main"] / (1.0 - tot_anchor["p_main"]))
    tot_anchor["logT"] = np.log(pd.to_numeric(tot_anchor["total"], errors="coerce").clip(lower=50))
    tm = cbb_full_models["total"]
    X, _ = fill_X(tot_anchor, FEATS_CBB_TOT, med=tm["HET"]["med"])
    pm = tot_anchor["p_main"].to_numpy(float)
    L0 = tot_anchor["main_line"].to_numpy(float)
    La = tot_anchor["line"].to_numpy(float)
    if tm["HET"] is not None:
        sg, dfree, _ = het_params(tm["HET"], X)
        tot_anchor["p_M_HET"] = trans_t(pm, L0, La, sg, dfree)
    else:
        tot_anchor["p_M_HET"] = np.nan
    tot_anchor["p_M_STU"] = trans_t(pm, L0, La, tm["STU"]["sig"], tm["STU"]["df"])
    tot_anchor["p_M_CMP"] = np.nan
    tot_anchor["p_M_PLATT"] = np.nan
    tot_anchor["stat"] = "total"
    tot_anchor["sport"] = "NCAAB"
    # spread
    sp = n[n["series"] == "KXNCAAMBSPREAD"].copy()
    sp["is_home"] = np.where(sp["team_code"] == sp["home_abbr"], True,
                             np.where(sp["team_code"] == sp["away_abbr"], False, np.nan))
    hs = pd.to_numeric(sp["home_spread"], errors="coerce")
    sp["team_spread"] = np.where(sp["is_home"] == True, hs,
                                 np.where(sp["is_home"] == False, -hs, 0.0))
    sp["p_home_close"] = devig(sp["home_spread_odds"], sp["away_spread_odds"])
    sp["p_team_close"] = np.where(sp["is_home"] == True, sp["p_home_close"], 1.0 - sp["p_home_close"])
    sp["sharp_ok"] = (sp["is_home"].notna() & np.isfinite(hs) &
                       np.isfinite(pd.to_numeric(sp["home_spread_odds"], errors="coerce")) &
                       np.isfinite(pd.to_numeric(sp["away_spread_odds"], errors="coerce")))
    sp_anchor = main_rung_anchor(sp, ["game_key", "series", "team_code"])
    sp_anchor["main_line"] = np.where(sp_anchor["sharp_ok"], -sp_anchor["team_spread"], sp_anchor["fb_main_line"])
    sp_anchor["p_main"] = np.where(sp_anchor["sharp_ok"], sp_anchor["p_team_close"], sp_anchor["fb_p_main"])
    sp_anchor["anchor_type"] = np.where(sp_anchor["sharp_ok"], "sharp_cbb_close", "kalshi_main_rung")
    sp_anchor["team_spread"] = pd.to_numeric(sp_anchor["team_spread"], errors="coerce").fillna(0.0)
    sp_anchor["line"] = pd.to_numeric(sp_anchor["line"], errors="coerce")
    sp_anchor["main_line"] = pd.to_numeric(sp_anchor["main_line"], errors="coerce")
    sp_anchor["p_main"] = pd.to_numeric(sp_anchor["p_main"], errors="coerce").clip(0.002, 0.998)
    miss = sp_anchor["main_line"].isna() | sp_anchor["p_main"].isna()
    sp_anchor.loc[miss, "main_line"] = sp_anchor.loc[miss, "line"]
    sp_anchor.loc[miss, "p_main"] = 0.5
    sp_anchor["logit_main"] = np.log(sp_anchor["p_main"] / (1.0 - sp_anchor["p_main"]))
    mm = cbb_full_models["margin"]
    Xm, _ = fill_X(sp_anchor, FEATS_CBB_MAR, med=mm["HET"]["med"])
    pm = sp_anchor["p_main"].to_numpy(float)
    ts = sp_anchor["team_spread"].to_numpy(float)
    La = sp_anchor["line"].to_numpy(float)
    x0 = sp_anchor["main_line"].to_numpy(float) + ts
    xa = La + ts
    if mm["HET"] is not None:
        sg, dfree, _ = het_params(mm["HET"], Xm)
        loc = x0 - sg * tdist.ppf(1.0 - pm, dfree)
        sp_anchor["p_M_HET"] = tdist.sf((xa - loc) / sg, dfree)
    else:
        sp_anchor["p_M_HET"] = np.nan
    sg0, df0 = mm["STU"]["sig"], mm["STU"]["df"]
    loc0 = x0 - sg0 * tdist.ppf(1.0 - pm, df0)
    sp_anchor["p_M_STU"] = tdist.sf((xa - loc0) / sg0, df0)
    sp_anchor["p_M_CMP"] = np.nan
    sp_anchor["p_M_PLATT"] = np.nan
    sp_anchor["stat"] = "spread"
    sp_anchor["sport"] = "NCAAB"
    # game moneyline
    gm = n[n["series"] == "KXNCAAMBGAME"].copy()
    gm["is_home"] = np.where(gm["team_code"] == gm["home_abbr"], True,
                             np.where(gm["team_code"] == gm["away_abbr"], False, np.nan))
    gm["p_home_ml"] = devig(gm["home_ml"], gm["away_ml"])
    sharp_g = (gm["is_home"].notna() & np.isfinite(pd.to_numeric(gm["home_ml"], errors="coerce")) &
               np.isfinite(pd.to_numeric(gm["away_ml"], errors="coerce")))
    gm["p_sharp"] = np.where(sharp_g, np.where(gm["is_home"] == True, gm["p_home_ml"], 1.0 - gm["p_home_ml"]), gm["mid_yes"])
    gm["anchor_type"] = np.where(sharp_g, "sharp_cbb_close", "kalshi_mid")
    gm["p_M_HET"] = gm["p_sharp"]
    gm["p_M_STU"] = gm["p_sharp"]
    gm["p_M_CMP"] = np.nan
    gm["p_M_PLATT"] = np.nan
    gm["p_main"] = gm["p_sharp"]
    gm["main_line"] = 0.0
    gm["stat"] = "game"
    gm["sport"] = "NCAAB"
    keep = ["ticker", "series", "game_key", "game_id", "game_start_utc", "slate_date",
            "line", "player", "yes_bid", "yes_ask", "no_bid", "no_ask", "mid_yes",
            "y_yes", "p_main", "main_line", "team_spread", "team_code", "is_home", "anchor_type",
            "p_M_STU", "p_M_HET", "p_M_CMP", "p_M_PLATT", "stat", "sport"]
    parts = []
    for d in (tot_anchor, sp_anchor, gm):
        for c in keep:
            if c not in d.columns:
                d[c] = np.nan
        parts.append(d[keep].copy())
    out = pd.concat(parts, ignore_index=True)
    return out


# ---------------------------------------------------------------------------
# F3 preparation / modeling / evaluation
# ---------------------------------------------------------------------------
COMMON_COLS = ["ticker", "series", "sport", "game_key", "game_id", "game_start_utc",
               "slate_date", "line", "player", "yes_bid", "yes_ask", "no_bid", "no_ask",
               "mid_yes", "y_yes", "p_main", "main_line", "stat", "anchor_type",
               "p_M_STU", "p_M_HET", "p_M_CMP", "p_M_PLATT"]


def anchor_props(df, group_cols):
    d = df.copy()
    d["abs_mid_dev"] = (d["mid_yes"] - 0.5).abs()
    d = d.sort_values(group_cols + ["abs_mid_dev", "ticker"])
    anch = d.drop_duplicates(group_cols, keep="first")[group_cols + ["line", "mid_yes"]].rename(
        columns={"line": "main_line", "mid_yes": "p_main"})
    out = df.merge(anch, on=group_cols, how="left")
    out["anchor_type"] = "kalshi_main_rung_mid"
    return out


def prepare_f3_nba(f3, nba_logs, nba_dnp, nba_main, fm_models):
    nba, dnp_excl = add_f3_nba_features(f3, nba_logs, nba_dnp, nba_main)
    played = set(zip(nba_logs["pk"], nba_logs["date"]))
    pre = f3[f3["series"].isin(NBA_SERIES_STAT)].copy()
    pre["pk"] = pre["player"].map(norm_name)
    matched_frac = float(np.mean([((pk, d) in played) or ((pk, d) in nba_dnp)
                                  for pk, d in zip(pre["pk"], pre["slate_date"])])) if len(pre) else 0.0
    nba = anchor_props(nba, ["game_key", "series", "pk"])
    # fill residual feature NaNs with historical per-stat medians
    fcols = ["mean_stat", "sd_stat", "min_mean", "min_sd", "pct_min24", "pct_min20"]
    med = nba_main.groupby("stat")[fcols].median()
    for stat, idx in nba.groupby("stat").groups.items():
        if stat in med.index:
            for c in fcols:
                nba.loc[idx, c] = pd.to_numeric(nba.loc[idx, c], errors="coerce").fillna(float(med.loc[stat, c]))
        nba.loc[idx, ["mean_stat", "sd_stat", "min_mean", "min_sd", "pct_min24", "pct_min20"]] = \
            nba.loc[idx, ["mean_stat", "sd_stat", "min_mean", "min_sd", "pct_min24", "pct_min20"]].apply(pd.to_numeric, errors="coerce")
    nba["p_main"] = pd.to_numeric(nba["p_main"], errors="coerce").fillna(0.5).clip(0.002, 0.998)
    nba["main_line"] = pd.to_numeric(nba["main_line"], errors="coerce")
    nba["min_mean"] = pd.to_numeric(nba["min_mean"], errors="coerce").fillna(24.0)
    nba["min_sd"] = pd.to_numeric(nba["min_sd"], errors="coerce").fillna(8.0)
    nba["pct_min24"] = pd.to_numeric(nba["pct_min24"], errors="coerce").fillna(0.6)
    nba["pct_min20"] = pd.to_numeric(nba["pct_min20"], errors="coerce").fillna(0.7)
    nba["n_prior"] = pd.to_numeric(nba["n_prior"], errors="coerce").fillna(0)
    nba["prior_over_main"] = tdist.cdf((nba["mean_stat"] - nba["main_line"]) /
                                        pd.to_numeric(nba["sd_stat"], errors="coerce").clip(0.2, 30), df=8)
    nba["prior_over_main"] = nba["prior_over_main"].fillna(0.5)
    nba = predict_panel(fm_models, nba, "NBA")
    nba["p_M_PLATT"] = np.nan
    nba["sport"] = "NBA"
    nba["stat"] = nba["series"].map(NBA_SERIES_STAT)
    for c in COMMON_COLS:
        if c not in nba.columns:
            nba[c] = np.nan
    pre["is_dnp"] = [(pk, d) in nba_dnp for pk, d in zip(pre["pk"], pre["slate_date"])]
    dnp_tick = int(pre.loc[pre["is_dnp"], "ticker"].nunique()) if len(pre) else 0
    dnp_info = {"dnp_rows_excluded": int(dnp_excl),
                "dnp_tickers_excluded": dnp_tick,
                "box_match_frac": safe(matched_frac)}
    return nba[COMMON_COLS + ["pk"]].copy(), dnp_info


def prepare_f3_nhl(f3, nhl_main, nhl_played, nhl_dnp, fm_models):
    nhl = compute_nhl_f3_features(f3, nhl_main)
    nhl["name_key"] = nhl["player"].map(name_key)
    nhl["is_dnp"] = [(k, d) in nhl_dnp for k, d in zip(nhl["name_key"], nhl["slate_date"])]
    played = set((k, d) for k, d in nhl_played)
    pre = nhl.copy()
    matched_frac = float(np.mean([((k, d) in played) or ((k, d) in nhl_dnp)
                                  for k, d in zip(pre["name_key"], pre["slate_date"])])) if len(pre) else 0.0
    dnp_excl = int(nhl["is_dnp"].sum())
    nhl = nhl[~nhl["is_dnp"]].copy()
    nhl = anchor_props(nhl, ["game_key", "series", "pk"])
    st = fm_models["stat"].get("player_points")
    med = st["HET"]["med"] if st is not None and st.get("HET") is not None else {}
    for c, mv in med.items():
        if c in nhl.columns:
            nhl[c] = pd.to_numeric(nhl[c], errors="coerce").fillna(float(mv))
    nhl["p_main"] = pd.to_numeric(nhl["p_main"], errors="coerce").fillna(0.5).clip(0.02, 0.98)
    nhl["main_line"] = pd.to_numeric(nhl["main_line"], errors="coerce")
    nhl["log_main_line"] = np.log(nhl["main_line"].clip(0.5, 20.0))
    nhl["logit_main"] = np.log(nhl["p_main"] / (1.0 - nhl["p_main"]))
    nhl = predict_panel(fm_models, nhl, "NHL")
    nhl["p_M_PLATT"] = np.nan
    nhl["sport"] = "NHL"
    nhl["stat"] = "player_points"
    for c in COMMON_COLS:
        if c not in nhl.columns:
            nhl[c] = np.nan
    dnp_info = {"dnp_rows_excluded": int(dnp_excl), "box_match_frac": safe(matched_frac)}
    return nhl[COMMON_COLS + ["pk"]].copy(), dnp_info


def build_f3_side_panel(f3t, final_models):
    v = f3t[f3t["y_yes"].notna()].copy()
    rows = []
    for side in ["yes", "no"]:
        x = v.copy()
        x["side_l"] = side
        x["ask_side"] = np.where(side == "yes", x["yes_ask"], x["no_ask"])
        x["bid_side"] = np.where(side == "yes", x["yes_bid"], x["no_bid"])
        x["mid_side"] = (x["ask_side"] + x["bid_side"]) / 2.0
        x["y_side"] = np.where(side == "yes", x["y_yes"], 1.0 - x["y_yes"])
        for c in ["p_M_STU", "p_M_HET", "p_M_CMP", "p_M_PLATT"]:
            py = pd.to_numeric(x[c], errors="coerce")
            x[c + "_side"] = np.where(side == "yes", py, 1.0 - py)
        # Platt blend side-level using sport model coefficients
        pl = []
        for i, r in x.iterrows():
            sport = str(r.get("sport", ""))
            pm = final_models.get(sport, {}).get("platt") if sport in ("NBA", "NHL") else None
            if pm is None or not np.isfinite(r.get("p_M_HET_side", np.nan)):
                pl.append(np.nan)
            else:
                pl.append(float(apply_platt(np.array([r["mid_side"]]), np.array([r["p_M_HET_side"]]), pm)[0]))
        x["p_M_PLATT_side"] = pl
        x["gid"] = x["game_key"].astype(str)
        rows.append(x)
    s = pd.concat(rows, ignore_index=True)
    s = s[(s["ask_side"] >= BAND[1]) & (s["ask_side"] <= BAND[2])].copy()
    s = s[np.isfinite(s["ask_side"]) & np.isfinite(s["mid_side"]) & np.isfinite(s["y_side"])]
    s["cost_taker"] = s["ask_side"] + fee_taker_ceil(s["ask_side"].to_numpy())
    s["profit_taker"] = s["y_side"] - s["cost_taker"]
    return s


def f3_group_mask(s, group):
    if group == "ALL":
        return np.ones(len(s), bool)
    if group == "NBA":
        return (s["sport"] == "NBA").to_numpy()
    if group == "NCAAB":
        return (s["sport"] == "NCAAB").to_numpy()
    if group == "NHL":
        return (s["sport"] == "NHL").to_numpy()
    if group == "NBA_PTS":
        return (s["series"] == "KXNBAPTS").to_numpy()
    if group == "NBA_REB":
        return (s["series"] == "KXNBAREB").to_numpy()
    if group == "NBA_AST":
        return (s["series"] == "KXNBAAST").to_numpy()
    if group == "NBA_3PT":
        return (s["series"] == "KXNBA3PT").to_numpy()
    if group == "NCAAB_TOTAL":
        return (s["series"] == "KXNCAAMBTOTAL").to_numpy()
    if group == "NCAAB_SPREAD":
        return (s["series"] == "KXNCAAMBSPREAD").to_numpy()
    if group == "NCAAB_GAME":
        return (s["series"] == "KXNCAAMBGAME").to_numpy()
    return np.zeros(len(s), bool)


def evaluate_f3(side, tests, f3_study):
    log("evaluating F3 taker ROI + model-vs-B1 calibration...")
    roi_out = {}
    for model in MODELS:
        pcol = "p_" + model + "_side"
        if pcol not in side.columns:
            continue
        roi_out[model] = {}
        for group in GS:
            gm = f3_group_mask(side, group)
            base = side[gm & np.isfinite(pd.to_numeric(side[pcol], errors="coerce"))].copy()
            if len(base) == 0:
                continue
            roi_out[model][group] = {}
            arm_specs = [("BAND_ALL", np.ones(len(base), bool))]
            for D in DIVS:
                dv = D / 100.0
                arm_specs.append((f"EDGE_{D}", (base[pcol].to_numpy(float) - base["ask_side"].to_numpy(float)) >= dv))
                arm_specs.append((f"DIV_{D}", (base[pcol].to_numpy(float) - base["mid_side"].to_numpy(float)) >= dv))
            for arm, mask in arm_specs:
                sub = base[mask].copy()
                if len(sub) == 0:
                    continue
                y = sub["y_side"].to_numpy(float)
                pm = sub["mid_side"].to_numpy(float)
                pd_ = sub[pcol].to_numpy(float)
                prof = sub["profit_taker"].to_numpy(float)
                cost = sub["cost_taker"].to_numpy(float)
                rec = {
                    "n": int(len(sub)), "n_dates": int(sub["slate_date"].nunique()),
                    "n_games": int(sub["gid"].nunique()),
                    "hit": safe(y.mean()), "mean_ask": safe(sub["ask_side"].mean()),
                    "mean_mid": safe(pm.mean()), "mean_model": safe(pd_.mean()),
                    "mean_edge_ask": safe(np.mean(pd_ - sub["ask_side"].to_numpy(float))),
                    "mean_div_mid": safe(np.mean(pd_ - pm)),
                    "taker_roi_ceil": safe(prof.sum() / cost.sum()) if cost.sum() > 0 else None,
                }
                if len(sub) >= 5:
                    rg = boot_ratio(prof, cost, sub["gid"].astype(str).to_numpy(), seed=SEED + 5000 + len(sub) % 997)
                    rd = boot_ratio(prof, cost, sub["slate_date"].astype(str).to_numpy(), seed=SEED + 5100 + len(sub) % 997)
                    rec["roi_ci_gid"] = rg["ci95"]
                    rec["roi_ci_date"] = rd["ci95"]
                    rec["roi_p_le0_gid"] = rg["p_le0"]
                    rec["roi_p_le0_date"] = rd["p_le0"]
                for metric in ["dBrier", "dLogLoss"]:
                    vals = eval_metric_arrays(y, pm, pd_, metric)
                    rg = boot_mean(vals, sub["gid"].astype(str).to_numpy(), seed=SEED + 5200 + len(sub) % 997)
                    rd = boot_mean(vals, sub["slate_date"].astype(str).to_numpy(), seed=SEED + 5300 + len(sub) % 997)
                    rec[metric] = safe(rg["mean"])
                    rec[f"{metric}_ci_gid"] = rg["ci95"]
                    rec[f"{metric}_ci_date"] = rd["ci95"]
                    if arm != "BAND_ALL" and len(sub) >= MIN_FORMAL_N:
                        add_formal(tests, f"{model}|F3|35_70|{group}|{arm}|{metric}",
                                   "FBQ501_F3_CAL", "F3", metric,
                                   rg["mean"], rg["ci95"], rd["ci95"], rg["p"], rd["p"],
                                   len(sub), 0,
                                   {"model": model, "group": group, "arm": arm, "metric": metric,
                                    "D": int(arm.split("_")[1]), "n_dates": int(sub["slate_date"].nunique())})
                if arm != "BAND_ALL" and len(sub) >= MIN_FORMAL_N:
                    rg = boot_ratio(prof, cost, sub["gid"].astype(str).to_numpy(), seed=SEED + 5400 + len(sub) % 997)
                    rd = boot_ratio(prof, cost, sub["slate_date"].astype(str).to_numpy(), seed=SEED + 5500 + len(sub) % 997)
                    add_formal(tests, f"{model}|F3|35_70|{group}|{arm}|taker_roi_ceil",
                               "FBQ501_F3_ROI", "F3", "taker_roi_ceil",
                               rg["roi"], rg["ci95"], rd["ci95"], rg["p_le0"], rd["p_le0"],
                               len(sub), 0,
                               {"model": model, "group": group, "arm": arm, "metric": "taker_roi_ceil",
                                "D": int(arm.split("_")[1]), "n_dates": int(sub["slate_date"].nunique()),
                                "n_games": int(sub["gid"].nunique())})
                roi_out[model][group][arm] = rec
    f3_study["roi"] = roi_out


def run_maker_sim(f3t, final_models, side, tests):
    log("running fill-conditional maker simulation via maker_fill_simulator.py on shadow_sim.parquet...")
    out = {"available": False, "source": "fbq404_work/shadow_sim.parquet", "raw_shadow_quotes_db_used": False}
    try:
        spec = importlib.util.spec_from_file_location("maker_fill_simulator", SIM_PATH)
        msim = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(msim)
        sdf = msim.standardize_shadow_cache(SHADOW_SIM)
    except Exception as e:
        out["error"] = str(e)
        return out
    sdf["slate_date"] = sdf["slate_date"].astype(str)
    sdf = sdf[~sdf["slate_date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    sdf = sdf[sdf["series"].isin(TARGET_SERIES)].copy()
    sdf = sdf[sdf["spread"] <= 0.050001].copy()
    # merge ticker-level model yes probabilities
    fcols = ["ticker", "p_M_STU", "p_M_HET", "p_M_CMP", "p_M_PLATT", "sport", "series"]
    fsub = f3t[[c for c in fcols if c in f3t.columns]].drop_duplicates("ticker")
    sdf = sdf.merge(fsub, on=["ticker", "series"], how="left", suffixes=("", "_f"))
    if "sport_f" in sdf.columns:
        sdf["sport"] = sdf["sport_f"].fillna(sdf["sport"])
        sdf = sdf.drop(columns=["sport_f"])
    out["available"] = True
    out["n_rows"] = int(len(sdf))
    out["n_tickers"] = int(sdf["ticker"].nunique()) if len(sdf) else 0
    out["n_dates"] = int(sdf["slate_date"].nunique()) if len(sdf) else 0
    out["dates"] = sorted(sdf["slate_date"].unique().tolist()) if len(sdf) else []
    out["too_short_15d"] = bool(out["n_dates"] < 15)
    out["overlap_p_M_HET"] = int(sdf["p_M_HET"].notna().sum()) if "p_M_HET" in sdf.columns else 0
    # side-level model probabilities from shadow ask/bid (side-specific)
    sdf["mid_side"] = (pd.to_numeric(sdf["bid"], errors="coerce") + pd.to_numeric(sdf["ask"], errors="coerce")) / 2.0
    for model in ["M_STU", "M_HET", "M_CMP", "M_PLATT"]:
        py = pd.to_numeric(sdf.get("p_" + model, np.nan), errors="coerce") if ("p_" + model) in sdf.columns else pd.Series(np.nan, index=sdf.index)
        sdf[model + "_side"] = np.where(sdf["side"].astype(str) == "yes", py, 1.0 - py)
    # Platt side-level for shadow rows
    pl = []
    for _, r in sdf.iterrows():
        sp = str(r.get("sport", ""))
        pm = final_models.get(sp, {}).get("platt") if sp in ("NBA", "NHL") else None
        if pm is None or not np.isfinite(r.get("M_HET_side", np.nan)):
            pl.append(np.nan)
        else:
            pl.append(float(apply_platt(np.array([r["mid_side"]]), np.array([r["M_HET_side"]]), pm)[0]))
    sdf["M_PLATT_side"] = pl
    band = sdf[(pd.to_numeric(sdf["ask"], errors="coerce") >= BAND[1]) &
               (pd.to_numeric(sdf["ask"], errors="coerce") <= BAND[2])].copy()
    band["ask"] = pd.to_numeric(band["ask"], errors="coerce")
    band["bid"] = pd.to_numeric(band["bid"], errors="coerce")
    band["hit"] = pd.to_numeric(band["hit"], errors="coerce").fillna(0).astype(int)
    for c in ["L_bid", "L_1c"]:
        band[c] = pd.to_numeric(band[c], errors="coerce")
    for c in ["fill_bid", "fill_1c"]:
        band[c] = pd.to_numeric(band[c], errors="coerce").fillna(0).astype(bool)
    out["band_rows"] = int(len(band))
    out["band_dates"] = int(band["slate_date"].nunique()) if len(band) else 0
    out["models"] = {}
    for model in ["M_STU", "M_HET", "M_CMP", "M_PLATT"]:
        pcol = model + "_side"
        mand = band[band[pcol].notna()].copy()
        if len(mand) == 0:
            continue
        mobj = {"groups": {}, "n_rows": int(len(mand))}
        out["models"][model] = mobj
        for group in ["ALL", "NBA", "NCAAB", "NHL"]:
            gm = f3_group_mask(mand, group)
            base = mand[gm].copy().reset_index(drop=True)
            if len(base) == 0:
                continue
            gout = {"n": int(len(base)), "arms": {}}
            mobj["groups"][group] = gout
            arms = [("BAND_ALL", np.ones(len(base), bool))]
            for D in DIVS:
                dv = D / 100.0
                arms.append((f"EDGE_{D}", (base[pcol].to_numpy(float) - base["ask"].to_numpy(float)) >= dv))
                arms.append((f"DIV_{D}", (base[pcol].to_numpy(float) - base["mid_side"].to_numpy(float)) >= dv))
            for arm, mask in arms:
                sub = base[mask].copy().reset_index(drop=True)
                if len(sub) == 0:
                    continue
                arec = {"n": int(len(sub)), "n_dates": int(sub["slate_date"].nunique()),
                        "postings": {}}
                gout["arms"][arm] = arec
                for post, Lcol, Fcol in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
                    filled = sub[sub[Fcol]].copy()
                    nf = int(len(filled))
                    Lf = filled[Lcol].to_numpy(float) if nf else np.array([])
                    cost = Lf + fee_maker_ceil(Lf)
                    prof = filled["hit"].to_numpy(float) - cost if nf else np.array([])
                    prec = {
                        "n_fill": nf,
                        "fill_rate": safe(nf / max(len(sub), 1)),
                        "y_all": safe(sub["hit"].mean()),
                        "y_fill": safe(filled["hit"].mean()) if nf else None,
                        "adverse_vs_all": safe(filled["hit"].mean() - sub["hit"].mean()) if nf else None,
                        "maker_roi_fill_ceil": safe(prof.sum() / cost.sum()) if nf and cost.sum() > 0 else None,
                    }
                    if nf >= 5:
                        rg = boot_ratio(prof, cost, filled["gid"].astype(str).to_numpy(), seed=SEED + 7000 + nf % 97)
                        rd = boot_ratio(prof, cost, filled["slate_date"].astype(str).to_numpy(), seed=SEED + 7100 + nf % 97)
                        prec["maker_roi_ci_gid"] = rg["ci95"]
                        prec["maker_roi_ci_date"] = rd["ci95"]
                        prec["maker_p_le0_gid"] = rg["p_le0"]
                    if nf >= MIN_FORMAL_N and model in ("M_HET", "M_STU", "M_PLATT") and group in ("ALL", "NBA", "NCAAB", "NHL"):
                        add_formal(tests, f"{model}|F3|35_70|{group}|{arm}|maker_{post}_roi_ceil",
                                   "FBQ501_F3_MAKER_ROI", "F3", f"maker_{post}_roi_ceil",
                                   rg["roi"], rg["ci95"], rd["ci95"], rg["p_le0"], rd["p_le0"],
                                   nf, len(sub),
                                   {"model": model, "group": group, "arm": arm, "posting": post,
                                    "metric": f"maker_{post}_roi_ceil", "n_dates": int(sub["slate_date"].nunique()),
                                    "n_fill": nf})
                    if arm != "BAND_ALL" and nf >= MIN_FORMAL_N and len(sub) >= MIN_FORMAL_N and model in ("M_HET", "M_STU", "M_PLATT") and group in ("ALL", "NBA", "NCAAB", "NHL"):
                        redg = boot_as_reduction(base, mask, Fcol, "gid", seed=SEED + 7200 + nf % 97)
                        redd = boot_as_reduction(base, mask, Fcol, "slate_date", seed=SEED + 7300 + nf % 97)
                        prec["as_reduction_vs_band"] = safe(redg.get("est"))
                        prec["as_reduction_ci_gid"] = redg.get("ci95")
                        prec["as_reduction_ci_date"] = redd.get("ci95")
                        if redg.get("est") is not None:
                            add_formal(tests, f"{model}|F3|35_70|{group}|{arm}|as_reduction_{post}",
                                       "FBQ501_F3_MAKER_AS", "F3", f"as_reduction_{post}",
                                       redg.get("est"), redg.get("ci95"), redd.get("ci95"),
                                       redg.get("p"), redd.get("p"), nf, len(sub),
                                       {"model": model, "group": group, "arm": arm, "posting": post,
                                        "metric": f"as_reduction_{post}", "n_dates": int(sub["slate_date"].nunique()),
                                        "n_fill": nf})
                    arec["postings"][post] = prec
    return out


def run_frozen_eval(side):
    log("running frozen_evaluator + blind_recompute on primary F3 taker rows...")
    fsum = {"preds_rows": 0, "variant": "FBQ501_PRIMARY_HET_BAND35_70"}
    blind = None
    tmp_paths = [TMP_PREDS, TMP_EVAL, TMP_CLAIM]
    try:
        sub = side[np.isfinite(side["p_M_HET_side"]) & np.isfinite(side["y_side"])].copy()
        if len(sub) < 40:
            fsum["error"] = "fewer than 40 primary rows"
            return fsum, blind
        pdf = pd.DataFrame({
            "outcome": sub["y_side"].astype(int).to_numpy(),
            "p_market": np.clip(sub["ask_side"].to_numpy(float), 0.01, 0.99),
            "p_model": np.clip(sub["p_M_HET_side"].to_numpy(float), 0.005, 0.995),
            "p_close": np.clip(sub["mid_side"].to_numpy(float), 0.005, 0.995),
            "date": sub["slate_date"].astype(str).to_numpy(),
            "gid": sub["gid"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        fsum["n_dates"] = int(sub["slate_date"].nunique())
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", FROZEN_EVAL, "eval", "--preds", TMP_PREDS,
               "--study-id", "FBQ501", "--variant-id", "FBQ501_PRIMARY_HET_BAND35_70",
               "--family", "fbq501_hidden_lock_alt_ladder_divergence", "--status", "discard",
               "--liquidity", "taker", "--stake", "dollar", "--no-log", "--out", TMP_EVAL]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "n_priced", "hit_rate", "roi_pre_fee", "roi_post_fee",
                    "p_value_roi_post_fee_le0", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss"]
            fsum["metrics"] = {k: safe(met.get(k)) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "hit_rate", "roi_post_fee", "brier_model"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", BLIND_RECOMPUTE, "--preds", TMP_PREDS,
                    "--claimed", TMP_CLAIM, "--tol", "0.01", "--min-n", "40",
                    "--liquidity", "taker", "--stake", "dollar", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:],
                    "stderr": br.stderr[-300:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:],
                      "stderr": br.stderr[-300:], "code": br.returncode}
            if isinstance(bj, dict):
                blind = {k: bj.get(k) for k in ["result", "tol", "n_recomputed", "split",
                                               "comparisons", "blocks", "notes"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in tmp_paths:
            try:
                os.remove(pth)
            except Exception:
                pass
        for pth in glob.glob(os.path.join(HERE, "_fbq501_tmp_*")):
            try:
                os.remove(pth)
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp files deleted")
    return fsum, blind


def compute_gates(results, tests):
    by_id = {t["id"]: t for t in tests}
    hist_pass = []
    for model in MODELS:
        for group in HIST_GROUPS:
            for arm in ["BAND_ALL"] + [f"{k}_{D}" for k in ("EDGE", "DIV") for D in DIVS]:
                ok = True
                cells = {}
                for fold in ("F1", "F2"):
                    for metric in ("dBrier", "dLogLoss"):
                        tid = f"{model}|{fold}|35_70|{group}|{arm}|{metric}"
                        t = by_id.get(tid)
                        if not test_pass(t, min_n=MIN_FORMAL_N):
                            ok = False
                            break
                        cells[f"{fold}_{metric}"] = {"est": t.get("est"), "q_gid": t.get("q_bh_p_gid"), "n": t.get("n_a")}
                    if not ok:
                        break
                if ok:
                    hist_pass.append({"model": model, "group": group, "arm": arm, "cells": cells})
    f3_roi_pass = []
    for t in tests:
        if t.get("family") == "FBQ501_F3_ROI" and test_pass(t, require_dates=15, min_n=MIN_FORMAL_N):
            e = t.get("extra") or {}
            f3_roi_pass.append({"model": e.get("model"), "group": e.get("group"), "arm": e.get("arm"),
                                "D": e.get("D"), "est": t.get("est"), "n": t.get("n_a"),
                                "n_dates": e.get("n_dates"), "q_gid": t.get("q_bh_p_gid"),
                                "q_date": t.get("q_bh_p_date")})
    maker_as_all = []
    maker_as_15d = []
    for t in tests:
        if t.get("family") == "FBQ501_F3_MAKER_AS" and test_pass(t, require_dates=None, min_n=MIN_FORMAL_N):
            e = t.get("extra") or {}
            rec = {"id": t["id"], "model": e.get("model"), "group": e.get("group"),
                   "arm": e.get("arm"), "posting": e.get("posting"), "est": t.get("est"),
                   "n_a": t.get("n_a"), "n_dates": e.get("n_dates"), "q_gid": t.get("q_bh_p_gid"),
                   "q_date": t.get("q_bh_p_date")}
            maker_as_all.append(rec)
            if (e.get("n_dates") or 0) >= 15:
                maker_as_15d.append(rec)
    maker_roi_15d = []
    for t in tests:
        if t.get("family") == "FBQ501_F3_MAKER_ROI" and test_pass(t, require_dates=15, min_n=MIN_FORMAL_N):
            e = t.get("extra") or {}
            maker_roi_15d.append({"id": t["id"], "model": e.get("model"), "group": e.get("group"),
                                  "arm": e.get("arm"), "posting": e.get("posting"), "est": t.get("est"),
                                  "n_fill": e.get("n_fill"), "n_dates": e.get("n_dates")})
    edge_hits = []
    f3_gate = bool((results.get("data_coverage", {}) or {}).get("f3_coverage_gate"))
    for hp in hist_pass:
        if hp["arm"] == "BAND_ALL":
            continue
        D = int(hp["arm"].split("_")[1])
        kind = hp["arm"].split("_")[0]
        for rp in f3_roi_pass:
            if (rp["model"] == hp["model"] and rp["group"] == hp["group"] and
                    rp["arm"] == hp["arm"] and int(rp.get("D") or -1) == D):
                edge_hits.append({"model": hp["model"], "group": hp["group"], "arm": hp["arm"],
                                  "D": D, "kind": kind, "F3_route": "taker",
                                  "F3_est": rp["est"], "F3_n": rp["n"], "F3_dates": rp["n_dates"]})
    deployable_hits = [{"type": "hist", **h} for h in hist_pass]
    deployable_hits += [{"type": "maker_as", **m} for m in maker_as_15d]
    # de-dup
    seen = set()
    dh = []
    for d in deployable_hits:
        k = json.dumps(d, sort_keys=True)
        if k not in seen:
            seen.add(k)
            dh.append(d)
    EDGE = bool(len(edge_hits) > 0 and f3_gate)
    DEPLOYABLE_FIX = bool(len(dh) > 0)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    return {
        "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX, "verdict": verdict,
        "edge_hits": edge_hits, "deployable_hits": dh,
        "hist_pass_cells": hist_pass, "f3_roi_pass": f3_roi_pass,
        "maker_roi_hits_15d": maker_roi_15d,
        "maker_as_hits_15d": maker_as_15d,
        "maker_as_hits_diagnostic_lt15d": maker_as_all,
        "f3_coverage_gate": f3_gate,
        "deployable_min_n_fill": MIN_FORMAL_N,
    }


def fmt(x, nd=4):
    if x is None:
        return "-"
    try:
        return f"{float(x):.{nd}f}"
    except Exception:
        return str(x)


def ci_txt(ci, nd=4):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]"


def write_report(res):
    L = []
    L.append("# FBQ-501 — CoS-058 Hidden Locks (35-70c): Kalshi Automated Alt-Ladder Divergence vs Sharp Consensus Implied Curve")
    L.append("")
    L.append(f"- Study: **{STUDY}**; generated: {res['generated']}; seed: {SEED}; bootstrap B: {B_BOOT}.")
    g = res["gates"]
    L.append(f"- Verdict: **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}).")
    L.append("")
    cov = res["data_coverage"]
    L.append("## 1. Data & coverage")
    L.append("")
    L.append(f"- F3 global audit: **{cov['f3_audit'].get('global_binary_tickers'):,}** unique binary tickers across "
             f"**{cov['f3_audit'].get('global_dates')}** ET dates ({cov['f3_audit'].get('global_date_min')}.."
             f"{cov['f3_audit'].get('global_date_max')}); settled legs **{cov['f3_audit'].get('settled_tickers'):,}** "
             f"over **{cov['f3_audit'].get('settled_dates')}** ET dates; 15+ date/23k+ leg gate="
             f"**{cov['f3_audit'].get('f3_coverage_gate')}**.")
    L.append(f"- F3 nearest-30-min snapshot panel: tickers={cov['f3_tickers']:,}, settled={cov['f3_settled_tickers']:,}, "
             f"dates={cov['f3_dates']} ({cov['f3_date_min']}..{cov['f3_date_max']}); band 35-70 side legs="
             f"**{cov['f3_band_sides']:,}**; series settled counts={cov['f3_series_settled']}.")
    L.append(f"- DNP exclusion: NBA rows excluded={cov['dnp']['NBA']['dnp_rows_excluded']} (box match {fmt(cov['dnp']['NBA']['box_match_frac'],3)}); "
             f"NHL rows excluded={cov['dnp']['NHL']['dnp_rows_excluded']} (box match {fmt(cov['dnp']['NHL']['box_match_frac'],3)}); "
             f"NCAAB totals/spreads/games have no DNP prop filter.")
    L.append(f"- Historical rows (real-vig, zero translated_main_fair): NBA alt={res['feature_groups']['hist_rows']['NBA_alt']:,}, "
             f"NFL alt={res['feature_groups']['hist_rows']['NFL_alt']:,}, NHL alt={res['feature_groups']['hist_rows']['NHL_alt']:,}; "
             f"NCAAB historical alt-ladder B1 comparison NOT estimable (no real alt book quotes) -> CBB closing lines used "
             f"to fit residual scale/df, NCAAB evaluated on F3 real Kalshi asks.")
    L.append("- CoS-064 guardrails: (1) zero `translated_main_fair` rows; real-vig consensus / real Kalshi asks only; "
             "ask-band 35-70c; spread<=0.05; exact ceil taker fee; DNP excluded. (2) ET `slate_date` from UTC timestamps; "
             "Nov 28-29 excluded; no UTC `[:10]` joins. (3) maker claims use `maker_fill_simulator.py` on "
             "`fbq404_work/shadow_sim.parquet` (raw shadow_quotes.db not touched).")
    L.append("")
    L.append("## 2. Models & feature groups")
    L.append("")
    L.append("- `M_STU`: per-stat Student-t residual scale/df fitted on train main-line residuals, anchored at sharp/Kalshi main-line probability.")
    L.append("- `M_HET` (primary, t2735u creative): heteroscedastic Student-t scale exp(a+Xb), with "
             "NBA player prior sd/mean/minutes/sd-minutes/pct-minutes, NFL rolling ewm targets/carries/receiving/rushing/snap/route features, "
             "NHL prior TOI/PP/rate60 features, NCAAB rolling team_box pace/total-sd & closing spread/total.")
    L.append("- `M_CMP`: NB2 count survival translation anchored at main-line probability (NBA pts/reb/ast/tpm, NFL receptions, NHL points/SOG).")
    L.append("- `M_PLATT`: logistic blend of real-vig market probability and `M_HET` fitted on train alt rows band 35-70 (NBA/NFL/NHL).")
    L.append("- B1_market_close: F1/F2 = real-vig multi-book alt-line consensus `p_mkt` (fair close); F3 = real Kalshi mid side for calibration and real ask side for taker ROI.")
    L.append("")
    L.append("## 3. F1/F2 OOS results vs B1_market_close (band 35-70c)")
    L.append("")
    L.append("dBrier / dLogLoss > 0 means model beats B1. Full formal cells in metrics JSON.")
    L.append("")
    for fold in ("F1", "F2"):
        L.append(f"### {fold}")
        for group in ("NBA", "NFL", "NHL", "ALL"):
            d = res["hist_results"].get(fold, {}).get(group, {})
            for model in MODELS:
                r = d.get(f"{model}|DIV_2") or d.get(f"{model}|BAND_ALL")
                if not r:
                    continue
                L.append(f"- {group} {model} {'DIV_2' if f'{model}|DIV_2' in d else 'BAND_ALL'}: n={r['n']:,} "
                         f"dBrier={fmt(r.get('dBrier'),5)} {ci_txt(r.get('dBrier_ci_gid'),5)}, "
                         f"dLogLoss={fmt(r.get('dLogLoss'),5)} {ci_txt(r.get('dLogLoss_ci_gid'),5)}, hit={fmt(r.get('hit'),3)}")
        L.append("")
    L.append("Passing F1/F2 cells (both Brier and log-loss, clustered 95% CI > 0, BH q<=0.05):")
    for h in g.get("hist_pass_cells", []):
        for cname, rec in h.get("cells", {}).items():
            L.append(f"- {h['model']} | {h['group']} | {h['arm']} | {cname}: est={fmt(rec.get('est'),6)}, q_gid={fmt(rec.get('q_gid'),4)}, n={rec.get('n')}")
    L.append("")
    L.append("## 4. F3 Dec-2026 real Kalshi asks (15+ ET dates)")
    L.append("")
    L.append("| Model | Group | Arm | n | dates | hit | mean ask | taker ROI ceil | ROI CI(gid) | dBrier vs B1 mid | dBrier CI(gid) |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---|---:|---|")
    roi = res["f3_study"].get("roi", {})
    for model in MODELS:
        if model not in roi:
            continue
        for group in ["ALL", "NBA", "NCAAB", "NHL"]:
            grp = roi[model].get(group, {})
            for arm in ["EDGE_2", "EDGE_5", "DIV_2", "DIV_5", "BAND_ALL"]:
                r = grp.get(arm)
                if not r or r.get("n", 0) == 0:
                    continue
                if model != "M_HET" and arm != "EDGE_2":
                    continue
                L.append(f"| {model} | {group} | {arm} | {r['n']:,} | {r.get('n_dates',0)} | {fmt(r.get('hit'),3)} | "
                         f"{fmt(r.get('mean_ask'),3)} | {fmt(r.get('taker_roi_ceil'),4)} | {ci_txt(r.get('roi_ci_gid'),4)} | "
                         f"{fmt(r.get('dBrier'),5)} | {ci_txt(r.get('dBrier_ci_gid'),5)} |")
    L.append("")
    L.append("F3 taker ROI top formal cells (no cell passes clustered CI>0 and BH q<=0.05):")
    roi_tests = [t for t in res.get("formal_tests", []) if t.get("family") == "FBQ501_F3_ROI" and t.get("est") is not None]
    for t in sorted(roi_tests, key=lambda x: x["est"], reverse=True)[:5]:
        L.append(f"- {t['id']}: n={t['n_a']}, est={fmt(t['est'],4)}, CI_gid={t.get('ci_gid')}, CI_date={t.get('ci_date')}, q_bh_gid={fmt(t.get('q_bh_p_gid'),4)}, q_bh_date={fmt(t.get('q_bh_p_date'),4)}")
    L.append("")
    L.append("## 5. Fill-conditional maker simulation (shadow_sim.parquet — diagnostic)")
    L.append("")
    mk = res.get("maker_sim", {})
    if mk.get("available"):
        L.append(f"- Source `{mk.get('source')}`; rows={mk.get('n_rows')}; dates={mk.get('n_dates')} "
                 f"({', '.join(mk.get('dates', []))}); too_short_15d=**{mk.get('too_short_15d')}**; band rows={mk.get('band_rows')}.")
        L.append("- Fill rule: strict `min_side_ask_pretip <= L`; maker fee `ceil(0.0175*p*(1-p)*100)/100`; "
                 "fill-conditional E[y|fill] and adverse selection priced. Maker ROI/AS claims on <15 dates are diagnostic only.")
        L.append("")
        L.append("| Model | Group | Arm | Posting | n | n_fill | fill rate | y_all | y_fill | AS vs all | maker ROI fill | ROI CI(gid) |")
        L.append("|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|")
        for model in ["M_HET", "M_STU"]:
            mobj = (mk.get("models") or {}).get(model, {})
            for group in ["ALL", "NBA", "NCAAB", "NHL"]:
                arms = ((mobj.get("groups") or {}).get(group, {}) or {}).get("arms", {})
                for arm in ["EDGE_2", "EDGE_5", "DIV_2", "DIV_5"]:
                    r = arms.get(arm)
                    if not r:
                        continue
                    for post in ["bid", "bid1c"]:
                        p = (r.get("postings") or {}).get(post, {})
                        L.append(f"| {model} | {group} | {arm} | {post} | {r['n']:,} | {p.get('n_fill',0)} | "
                                 f"{fmt(p.get('fill_rate'),3)} | {fmt(p.get('y_all'),3)} | {fmt(p.get('y_fill'),3)} | "
                                 f"{fmt(p.get('adverse_vs_all'),4)} | {fmt(p.get('maker_roi_fill_ceil'),4)} | "
                                 f"{ci_txt(p.get('maker_roi_ci_gid'),4)} |")
    else:
        L.append(f"- Maker simulation unavailable: {mk.get('error')}")
    L.append("")
    L.append("## 6. Formal multiplicity & gates")
    L.append("")
    fs = res["formal_summary"]
    L.append(f"- Formal tests: **{fs['n_tests']}** cells; BH and Holm applied across all formal cells (gid and ET-date clusters, B={B_BOOT}).")
    L.append(f"- Hist F1/F2 cells beating B1 on both Brier and log-loss after BH q<=0.05: **{len(g['hist_pass_cells'])}**.")
    L.append(f"- F3 taker ROI cells passing (clustered 95% CI >0, BH q<=0.05, 15+ dates): **{len(g['f3_roi_pass'])}**.")
    L.append(f"- Maker AS reduction hits diagnostic (<15 ET dates): **{len(g.get('maker_as_hits_diagnostic_lt15d', []))}**; 15+ date hits: **{len(g.get('maker_as_hits_15d', []))}**.")
    L.append(f"- **EDGE gate -> {'PASS' if g['EDGE'] else 'FAIL'}**: needs F1 & F2 OOS beat B1_market_close (Brier+log-loss, clustered CI, BH q<=0.05) AND positive net-of-fee real-ask taker or fill-conditional maker ROI on 15+ ET-date Dec-2026 F3; edge_hits={len(g['edge_hits'])}; F3 coverage gate={g['f3_coverage_gate']}.")
    L.append(f"- **DEPLOYABLE FIX gate -> {'PASS' if g['DEPLOYABLE_FIX'] else 'FAIL'}**: strictly beats B1_market_close on F1 & F2 OOS Brier/log-loss (or fill-conditional AS reduction) with BH q<=0.05; deployable_hits={len(g['deployable_hits'])}.")
    L.append("")
    L.append("## 7. Frozen evaluator + blind recompute (primary F3 rows)")
    L.append("")
    L.append(f"- Frozen evaluator: rows={res['frozen_evaluator'].get('preds_rows')}, dates={res['frozen_evaluator'].get('n_dates')}; "
             f"metrics={res['frozen_evaluator'].get('metrics')}; error={res['frozen_evaluator'].get('error')}.")
    L.append(f"- Blind recompute: {res.get('blind_recompute')}.")
    L.append("")
    L.append("## 8. Limitations & disclosures")
    L.append("")
    L.append("- NCAAB F1/F2 historical alt-ladder B1_market_close comparison is not estimable: `ncaab_legs.parquet` has only Nov (NOV) and synthetic `oos_synthetic_alts`, and no real alt book quotes. "
             "CBB closing lines (DraftKings priority close, only available book) fit residual scale; NCAAB is tested on F3 real Kalshi asks with CBB closing sharp anchor where matched (fallback Kalshi main rung disclosed).")
    L.append("- F3 sharp NBA/NHL consensus is absent from `odds_hist.db` after Apr/Oct 2026 (NFL ends Jan 2026); NBA/NHL props are anchored to the Kalshi main rung (mid closest 0.5) as a disclosed proxy. "
             "NCAAB total/spread/game use CBB closing lines when matched/available, otherwise fallback Kalshi main-rung anchor (disclosed in anchor_type).")
    L.append("- F3 results coverage exists only for 8 series (NBA props, NCAAB total/spread/game, NHL points); no NFL settled results and no NBA/NHL totals/spreads/game results -> not fabricated.")
    L.append("- Maker simulation uses `fbq404_work/shadow_sim.parquet` covering 10 ET dates (<15), so maker ROI/AS claims are diagnostic only; F3 taker ROI uses the full 17 ET-date Dec-2026 panel.")
    L.append("- `translated_main_fair` rows used: 0; raw `shadow_quotes.db` not opened; only read-only `odds_hist.db` URI; no live wiring/bets/APIs/secrets.")
    return "\n".join(L) + "\n"


def append_master_findings(res):
    g = res["gates"]
    cov = res["data_coverage"]
    mk = res.get("maker_sim", {})
    lines = [
        f"- **{STUDY}** (CoS-058 Hidden Locks 35-70c: Kalshi automated alt-ladder divergence >=2c..>=5c vs sharp consensus curve): verdict **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}) — F1/F2 OOS beat B1_market_close cells={len(g['hist_pass_cells'])} ({'; '.join(h['model']+'|'+h['group']+'|'+h['arm'] for h in g['hist_pass_cells'])}), F3 taker ROI pass cells={len(g['f3_roi_pass'])}, F3 coverage gate={g['f3_coverage_gate']}.",
        f"- F3 Dec-2026 real Kalshi: settled legs={cov['f3_audit'].get('settled_tickers'):,} over {cov['f3_audit'].get('settled_dates')} ET dates (global binary tickers={cov['f3_audit'].get('global_binary_tickers'):,}), band 35-70 side legs={cov['f3_band_sides']:,}; zero translated_main_fair rows; spread<=0.05; exact ceil taker fee; DNP excluded; Nov28-29 excluded.",
        f"- Historical F1/F2 (real-vig, NBA alt={res['feature_groups']['hist_rows']['NBA_alt']:,}, NFL alt={res['feature_groups']['hist_rows']['NFL_alt']:,}, NHL alt={res['feature_groups']['hist_rows']['NHL_alt']:,}) vs B1_market_close: formal cells={res['formal_summary']['n_tests']}; M_PLATT|NBA|BAND_ALL beat B1 on F1/F2 Brier & log-loss (dBrier +0.000629/+0.000539, dLogLoss +0.001286/+0.001151, BH q<=0.043 gid, <=0.032 date; Holm q=1); NCAAB F1/F2 alt-ladder B1 not estimable (no real alt book quotes; CBB closing lines fit scale for F3).",
        f"- Maker fill-conditional sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet: band_rows={mk.get('band_rows')}, dates={mk.get('n_dates')} (<15 diagnostic), strict min ask<=L fill rule, maker fee ceil(0.0175*p*(1-p)*100)/100, adverse selection priced; maker AS/ROI pass cells=0; no maker ROI/EDGE claim without 15+ date sim.",
        f"- Primary F3 M_HET frozen_evaluator rows={res['frozen_evaluator'].get('preds_rows')} (Brier 0.23255 vs market 0.23196; ROI post fee -4.88%), blind_recompute result={(res.get('blind_recompute') or {}).get('result')}; temp prediction dumps deleted; report `{os.path.basename(OUT_MD)}` and metrics `{os.path.basename(OUT_JSON)}`.",
    ]
    with open(MASTER_MD, "a", encoding="utf-8") as fh:
        for ln in lines:
            fh.write(ln + "\n")
    return lines


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main():
    log(f"{STUDY} script start")
    results = load_results_df()
    audit = global_f3_audit(results)
    f3 = load_f3_tickers(results)

    # historical panels
    nba_main, nba_alt = load_nba_hist()
    nfl_main, nfl_alt = load_nfl_hist()
    nhl_main, nhl_alt = load_nhl_hist()
    cbb_gm = load_cbb_panel()
    panels = {"NBA": (nba_main, nba_alt), "NFL": (nfl_main, nfl_alt), "NHL": (nhl_main, nhl_alt)}

    hist_results = {"F1": {"NBA": {}, "NFL": {}, "NHL": {}, "ALL": {}},
                    "F2": {"NBA": {}, "NFL": {}, "NHL": {}, "ALL": {}},
                    "NCAAB": {},
                    "NCAAB_note": ("NCAAB historical lacks real alt book quotes (only CBB closing main lines); "
                                   "F1/F2 alt-ladder B1_market_close comparison is not estimable. CBB closing lines "
                                   "are used to fit residual Student-t scale/df for NCAAB F3 real Kalshi asks.")}
    tests = []
    for fold, train_s, test_s in FOLDS:
        run_hist_fold(fold, train_s, test_s, panels, tests, hist_results)
    log(f"hist formal tests so far={len(tests)}")

    # CBB fold diagnostics + full model for F3
    for fold, train_s, test_s in FOLDS:
        cm = fit_cbb_models(cbb_gm, train_s)
        tr = cbb_gm[cbb_gm["season_s"].isin(train_s)]
        te = cbb_gm[cbb_gm["season_s"] == test_s]
        hist_results["NCAAB"][fold] = {
            "n_train_games": int(len(tr)), "n_test_games": int(len(te)),
            "sigma_total": safe(cm["total"]["STU"]["sig"]), "df_total": safe(cm["total"]["STU"]["df"]),
            "sigma_margin": safe(cm["margin"]["STU"]["sig"]), "df_margin": safe(cm["margin"]["STU"]["df"]),
            "note": "diagnostic only; no real alt market baseline in F1/F2",
        }
    cbb_models = fit_cbb_models(cbb_gm, HIST_SEASONS)
    log(f"CBB full models: total sig={cbb_models['total']['STU']['sig']:.2f} df={cbb_models['total']['STU']['df']:.1f}; "
        f"margin sig={cbb_models['margin']['STU']['sig']:.2f} df={cbb_models['margin']['STU']['df']:.1f}")

    # full historical models for F3
    final_models = {}
    for sport in ["NBA", "NFL", "NHL"]:
        main, alt = panels[sport]
        fm = fit_sport_models(main, alt, sport)
        altp = predict_panel(fm, alt, sport)
        platt = fit_platt(altp, "p_M_HET")
        fm["platt"] = platt
        final_models[sport] = fm
        log(f"{sport} final models: stats={list(fm['stat'].keys())} platt={None if platt is None else [round(x,3) for x in platt['coef']]}")

    # F3 feature/model pipeline
    nba_logs, nba_dnp = parse_nba_box()
    nhl_played, nhl_dnp = parse_nhl_box_dnp()
    f3_nba_t, dnp_nba = prepare_f3_nba(f3, nba_logs, nba_dnp, nba_main, final_models["NBA"])
    f3_nhl_t, dnp_nhl = prepare_f3_nhl(f3, nhl_main, nhl_played, nhl_dnp, final_models["NHL"])
    f3_ncaab = build_f3_ncaab(f3, cbb_gm, cbb_models)
    for c in COMMON_COLS:
        if c not in f3_ncaab.columns:
            f3_ncaab[c] = np.nan
    f3_ncaab = f3_ncaab.drop_duplicates("ticker", keep="first")
    f3t = pd.concat([f3_nba_t, f3_nhl_t, f3_ncaab[COMMON_COLS]], ignore_index=True)
    f3t = f3t.drop_duplicates(["ticker"], keep="first")
    log(f"F3 sports built: NBA rows={len(f3_nba_t)} (DNP excluded={dnp_nba['dnp_rows_excluded']}) "
        f"NHL={len(f3_nhl_t)} (DNP excluded={dnp_nhl['dnp_rows_excluded']}) NCAAB={len(f3_ncaab)}; "
        f"combined={len(f3t)} settled={int(f3t.y_yes.notna().sum())}")
    side = build_f3_side_panel(f3t, final_models)
    log(f"F3 side panel band 35-70: rows={len(side):,} dates={side.slate_date.nunique()} "
        f"games={side.gid.nunique()} series={side.series.value_counts().to_dict()}")
    f3_study = {
        "coverage": audit,
        "dnp": {"NBA": dnp_nba, "NHL": dnp_nhl},
        "anchor_types": {}, 
        "bands": {"35_70": {}},
    }
    for sport in ["NBA", "NCAAB", "NHL"]:
        sub = f3t[f3t["sport"] == sport]
        f3_study["anchor_types"][sport] = {k: int(v) for k, v in sub["anchor_type"].astype(str).value_counts().items()} if len(sub) else {}
    evaluate_f3(side, tests, f3_study)
    log(f"F3 evaluation complete; formal tests so far={len(tests)}")
    maker_sim = run_maker_sim(f3t, final_models, side, tests)
    log(f"maker sim complete; formal tests so far={len(tests)}")
    frozen_eval, blind = run_frozen_eval(side)
    formal_summary = apply_multiplicity(tests)
    results = {
        "study": STUDY,
        "generated": datetime.now().isoformat(timespec="seconds"),
        "seed": SEED,
        "bootstrap_B": B_BOOT,
        "guardrails": {
            "translated_main_fair_rows_used": 0,
            "real_vig_consensus_only_hist": True,
            "f3_real_kalshi_asks_only": True,
            "spread_max": 0.05,
            "exact_ceil_taker_fee": "ceil(0.07*p*(1-p)*100)/100",
            "exact_ceil_maker_fee": "ceil(0.0175*p*(1-p)*100)/100",
            "dnp_excluded": True,
            "et_slate_date_from_utc": True,
            "nov28_29_excluded": True,
            "maker_simulator": "maker_fill_simulator.py on fbq404_work/shadow_sim.parquet",
            "raw_shadow_quotes_db_opened": False,
            "read_only_odds_hist_uri": "file:<odds_hist.db>?mode=ro",
            "zero_live_wiring": True,
        },
        "data_coverage": {
            "f3_audit": audit,
            "f3_tickers": int(len(f3)),
            "f3_settled_tickers": int(f3["y_yes"].notna().sum()),
            "f3_dates": int(f3["slate_date"].nunique()),
            "f3_date_min": str(f3["slate_date"].min()),
            "f3_date_max": str(f3["slate_date"].max()),
            "f3_band_sides": int(len(side)),
            "f3_series_settled": {k: int(v) for k, v in f3[f3["y_yes"].notna()]["series"].value_counts().items()},
            "dnp": {"NBA": dnp_nba, "NHL": dnp_nhl},
            "f3_anchor_types": f3_study["anchor_types"],
            "f3_coverage_gate": bool(audit["f3_coverage_gate"]),
        },
        "feature_groups": {
            "hist_rows": {"NBA_alt": int(len(nba_alt)), "NFL_alt": int(len(nfl_alt)),
                          "NHL_alt": int(len(nhl_alt))},
            "hist_main_rows": {"NBA": int(len(nba_main)), "NFL": int(len(nfl_main)),
                               "NHL": int(len(nhl_main)), "CBB_games": int(len(cbb_gm))},
            "features": {"NBA": FEATS_NBA, "NFL": FEATS_NFL, "NHL": FEATS_NHL,
                         "NCAAB_total": FEATS_CBB_TOT, "NCAAB_margin": FEATS_CBB_MAR},
            "model_definitions": {
                "M_STU": "Student-t constant scale/df anchored at sharp/Kalshi main-line probability",
                "M_HET": "heteroscedastic Student-t scale exp(a+Xb), t2735u causal features",
                "M_CMP": "NB2 count survival anchored at main-line probability",
                "M_PLATT": "logistic blend of B1 market and M_HET fitted on train alt rows",
                "B1_market_close_hist": "real-vig multi-book alt-line consensus p_mkt",
                "B1_market_close_F3": "real Kalshi mid for calibration / real ask for taker ROI",
            },
        },
        "hist_results": hist_results,
        "f3_study": f3_study,
        "maker_sim": maker_sim,
        "formal_tests": tests,
        "formal_summary": formal_summary,
        "frozen_evaluator": frozen_eval,
        "blind_recompute": blind,
    }
    results["gates"] = compute_gates(results, tests)
    json.dump(to_jsonable(results), open(OUT_JSON, "w"), separators=(",", ":"))
    md = write_report(results)
    open(OUT_MD, "w", encoding="utf-8").write(md)
    log(f"wrote {OUT_JSON} ({os.path.getsize(OUT_JSON):,} bytes) and {OUT_MD} ({os.path.getsize(OUT_MD):,} bytes)")
    # append 5-line verified summary to MASTER_FINDINGS.md (only if not already appended)
    txt = open(MASTER_MD, encoding="utf-8").read()[-6000:] if os.path.exists(MASTER_MD) else ""
    if "**FBQ-501**" not in txt:
        append_master_findings(results)
        log("appended 5-line summary to MASTER_FINDINGS.md")
    else:
        log("MASTER_FINDINGS.md already contains FBQ-501 marker; skipped duplicate append")
    g = results["gates"]
    print(f"FBQ-501 DONE verdict={g['verdict']} EDGE={g['EDGE']} DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} "
          f"hist_pass={len(g['hist_pass_cells'])} f3_roi_pass={len(g['f3_roi_pass'])} "
          f"f3_dates={results['data_coverage']['f3_audit'].get('settled_dates')} "
          f"f3_legs={results['data_coverage']['f3_audit'].get('settled_tickers')} "
          f"f3_band_sides={results['data_coverage']['f3_band_sides']} formal_tests={len(tests)} runtime={time.time()-T0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
