#!/usr/bin/env python3
"""FBQ-690: NHL Goaltender Workload Fatigue (prior start >=35 SA, <=2-day rest)
-> Alt-Total OVER & Opp Team-Total/Spread YES (KXNHLTOTAL/KXNHLSPREAD).

Research only. Zero live wiring, no bets, no APIs, no secrets, no git push.
All new files stay under research/freebuff_runs/. SQLite not opened/written.
Derived read-only parquet/pkl/json only. CoS-064 guardrails enforced:
 1) real-vig closing anchors (games_analysis.pkl) for F1/F2; zero
    translated_main_fair; F3 real Kalshi asks spread<=0.05, exact ceil fee.
 2) ET slate_date joins; F3 full 15+ date quote_time_log + results.jsonl audit.
 3) maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (zero target overlap).
"""
from __future__ import annotations

import glob
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
import warnings
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.special import expit, logit as sp_logit
from scipy.stats import norm

warnings.filterwarnings("ignore")
T0 = time.time()


def log(msg):
    import resource
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"[{time.time()-T0:7.1f}s | RSS {rss:.0f}MB] {msg}", flush=True)


ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
OUT_STEM = "fbq690_nhl_f3_goalie_workload_back_to_back_save_pct_decay"
JSON_PATH = os.path.join(HERE, OUT_STEM + ".json")
MD_PATH = os.path.join(HERE, OUT_STEM + ".md")
MASTER_PATH = os.path.join(HERE, "MASTER_FINDINGS.md")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(HERE, "blind_recompute.py")
SHADOW_SIM_PATH = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
MAKER_SIM = os.path.join(HERE, "maker_fill_simulator.py")
TMP_PREDS = os.path.join(HERE, "_fbq690_tmp_preds.csv")
TMP_EVAL = os.path.join(HERE, "_fbq690_tmp_eval.json")
TMP_CLAIM = os.path.join(HERE, "_fbq690_tmp_claim.json")

SEED = 6902026
B_BOOT = 2000
ET = ZoneInfo("America/New_York")
SPREAD_MAX = 0.05
FEE_TAKER = 0.07
BAD_MMDD = {"11-28", "11-29"}
LAM_RIDGE = 50.0
BANDS = [("35_70", 0.35, 0.7000001), ("75_89", 0.75, 0.8900001)]
PRIMARY_BAND = "35_70"
ARMS = ["ALL", "YES", "NO", "FATIGUE_ANY", "FATIGUE_TEAM", "HIGHSA_ANY", "SHORTREST_ANY"]
F3_ARMS = ARMS + ["CONFIRMED_PRETIP"]
MODELS = ["v690_trigger", "v690_workload", "v690_full"]
FOLDS = {
    "F1": {"train": ["2023-24"], "test": ["2024-25"]},
    "F2": {"train": ["2023-24", "2024-25"], "test": ["2025-26"]},
}
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
TOTAL_LINES = [1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 8.5, 9.5]
SPREAD_LINES = [1.5, 2.5]
ALIAS = {"WIN": "WPG", "WAS": "WSH", "TB": "TBL", "LA": "LAK", "SJ": "SJS",
         "NJ": "NJD", "ARI": "UTA"}
TEAM_KEYS = ["pace_mean", "pace_sd", "pace_cv", "shots_rate", "shots_allowed", "shot_vol",
             "shooting_pct", "save_pct", "pdo", "ppg_for", "ppg_against", "pens_rate",
             "hits_pg", "blocks_pg", "total_mean", "total_sd", "margin_mean",
             "margin_sd", "close_rate", "blowout_rate", "ot_rate", "schedule_density",
             "rest_days", "b2b", "three_in_four", "early_phase", "n_prior"]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# Small helpers / clustered bootstrap / multiplicity
# ---------------------------------------------------------------------------
def fee_taker_ceil(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(FEE_TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def safe(x, nd=6):
    try:
        v = float(x)
        if not np.isfinite(v):
            return None
        return round(v, nd)
    except Exception:
        return None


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


def _cluster_codes(cl):
    cl = pd.Series(cl).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    return codes, len(uniq)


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
    draws = s[idx].sum(1) / c[idx].sum(1)
    lo, hi = np.quantile(draws, [0.025, 0.975])
    if direction == "gt0":
        p = float((np.sum(draws <= 0.0) + 1) / (B + 1))
    elif direction == "lt0":
        p = float((np.sum(draws >= 0.0) + 1) / (B + 1))
    else:
        p0 = float((np.sum(draws <= 0.0) + 1) / (B + 1))
        p = float(min(1.0, 2.0 * min(p0, 1.0 - p0 + 1.0 / (B + 1))))
    return {"n": n, "mean": mean, "ci95": [float(lo), float(hi)], "p": p, "n_clusters": C}


def boot_ratio(profit, cost, cl, B=B_BOOT, seed=SEED, direction="gt0"):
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


def add_formal(tests, cid, family, fold, metric, est, ci_gid, ci_date, p_gid, p_date,
               n_a, n_b=None, extra=None):
    tests.append({
        "id": cid, "family": family, "fold": fold, "metric": metric,
        "est": safe(est, 8), "ci_gid": ci_gid, "ci_date": ci_date,
        "p_gid": p_gid, "p_date": p_date, "n_a": int(n_a),
        "n_b": int(n_b) if n_b is not None else None, "extra": extra or {},
    })


def apply_multiplicity(tests):
    if not tests:
        return
    for key in ("p_gid", "p_date"):
        ps = np.array([t.get(key) if t.get(key) is not None else np.nan for t in tests], dtype=float)
        bh = bh_adjust(ps)
        hm = holm_adjust(ps)
        for i, t in enumerate(tests):
            t["q_bh_" + key] = safe(bh[i], 6)
            t["p_holm_" + key] = safe(hm[i], 6)
    fams = sorted(set(t["family"] for t in tests))
    for fam in fams:
        idx = [i for i, t in enumerate(tests) if t["family"] == fam]
        for key in ("p_gid", "p_date"):
            ps = np.array([tests[i].get(key) if tests[i].get(key) is not None else np.nan
                           for i in idx], dtype=float)
            bh = bh_adjust(ps)
            hm = holm_adjust(ps)
            for j, i in enumerate(idx):
                tests[i]["q_fam_" + key] = safe(bh[j], 6)
                tests[i]["p_fam_holm_" + key] = safe(hm[j], 6)


def _json_clean(o):
    if isinstance(o, dict):
        return {str(k): _json_clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_json_clean(v) for v in o]
    if isinstance(o, (bool, np.bool_)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return safe(o)
    if isinstance(o, float):
        return safe(o)
    if isinstance(o, (pd.Timestamp, datetime)):
        return str(o)
    return o


def _fmt(x, nd=4):
    return "NA" if x is None else f"{x:.{nd}f}"


# ---------------------------------------------------------------------------
# Name / time helpers
# ---------------------------------------------------------------------------
def norm_team(x):
    s = str(x).strip().upper()
    return ALIAS.get(s, s)


def norm_name(x):
    s = unicodedata.normalize("NFKD", str(x or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z ]", "", s.lower()).strip()


def name_match(a, b):
    a, b = norm_name(a), norm_name(b)
    if not a or not b:
        return False
    if a == b:
        return True
    return a.split()[-1] == b.split()[-1]


def utc_to_et_date(ts):
    if ts is None or (isinstance(ts, float) and np.isnan(ts)):
        return None
    t = pd.to_datetime(ts, utc=True, errors="coerce")
    if pd.isna(t):
        return None
    return t.tz_convert(ET).strftime("%Y-%m-%d")


def utc_to_et_dt(ts):
    t = pd.to_datetime(ts, utc=True, errors="coerce")
    if pd.isna(t):
        return pd.NaT
    return t.tz_convert(ET)


def parse_any_ts(x):
    if x is None:
        return pd.NaT
    return pd.to_datetime(x, utc=True, errors="coerce")


def _mean(a):
    a = np.asarray(a, float)
    a = a[np.isfinite(a)]
    return float(a.mean()) if len(a) else np.nan


def _std(a):
    a = np.asarray(a, float)
    a = a[np.isfinite(a)]
    return float(a.std(ddof=0)) if len(a) else np.nan


def _sum(a):
    a = np.asarray(a, float)
    a = a[np.isfinite(a)]
    return float(a.sum()) if len(a) else np.nan


# ---------------------------------------------------------------------------
# Causal NHL team rolling features (window=10, strictly prior games)
# ---------------------------------------------------------------------------
def nhl_rolling(tb, window=10):
    tb = tb.sort_values(["season", "team", "date_dt", "gid"]).reset_index(drop=True)
    n = len(tb)
    out = {k: np.full(n, np.nan) for k in TEAM_KEYS}
    arr = {c: pd.to_numeric(tb[c], errors="coerce").to_numpy(float) for c in
           ["gf", "ga", "sog_f", "sog_a", "ppg_for", "ppg_against", "pens", "hits", "blocks"]}
    ot = pd.to_numeric(tb.get("ot", pd.Series(np.nan, index=tb.index)), errors="coerce").to_numpy(float)
    so = pd.to_numeric(tb.get("so", pd.Series(np.nan, index=tb.index)), errors="coerce").to_numpy(float)
    ot_flag = np.where(np.isfinite(ot) | np.isfinite(so),
                       np.fmax(np.nan_to_num(ot, nan=0), np.nan_to_num(so, nan=0)), np.nan)
    total = arr["gf"] + arr["ga"]
    margin = arr["gf"] - arr["ga"]
    pace_row = arr["sog_f"] + arr["sog_a"]
    dates = pd.to_datetime(tb["date_dt"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan).to_numpy(float)
    for _, idx in tb.groupby(["season", "team"], sort=False).indices.items():
        idx = np.asarray(idx)
        for pos, ii in enumerate(idx):
            sl = idx[max(0, pos - window):pos]
            cnt = len(sl)
            out["n_prior"][ii] = float(cnt)
            dcur = dates[ii]
            if pos == 0 or cnt == 0:
                out["rest_days"][ii] = 7.0
                out["b2b"][ii] = 0.0
                out["three_in_four"][ii] = 0.0
                out["early_phase"][ii] = 1.0
                continue
            pd_prev = dates[idx[pos - 1]]
            rest = float(np.clip(dcur - pd_prev, 0, 30)) if (np.isfinite(dcur) and np.isfinite(pd_prev)) else 7.0
            out["rest_days"][ii] = rest
            out["b2b"][ii] = 1.0 if rest <= 1 else 0.0
            out["three_in_four"][ii] = 1.0 if (np.isfinite(dcur) and np.sum((dcur - dates[sl]) <= 3) >= 2) else 0.0
            out["early_phase"][ii] = 1.0 if cnt < 5 else 0.0
            pm = _mean(pace_row[sl])
            out["pace_mean"][ii] = pm
            out["pace_sd"][ii] = _std(pace_row[sl])
            if np.isfinite(pm) and pm > 0 and np.isfinite(out["pace_sd"][ii]):
                out["pace_cv"][ii] = out["pace_sd"][ii] / pm
            out["shots_rate"][ii] = _mean(arr["sog_f"][sl])
            out["shots_allowed"][ii] = _mean(arr["sog_a"][sl])
            out["shot_vol"][ii] = _std(arr["sog_f"][sl])
            sg = _sum(arr["sog_f"][sl])
            sa = _sum(arr["sog_a"][sl])
            if sg > 0 and sa > 0:
                sh = _sum(arr["gf"][sl]) / sg
                sv = 1.0 - _sum(arr["ga"][sl]) / sa
                out["shooting_pct"][ii] = sh
                out["save_pct"][ii] = sv
                out["pdo"][ii] = sh + sv
            out["ppg_for"][ii] = _mean(arr["ppg_for"][sl])
            out["ppg_against"][ii] = _mean(arr["ppg_against"][sl])
            out["pens_rate"][ii] = _mean(arr["pens"][sl])
            out["hits_pg"][ii] = _mean(arr["hits"][sl])
            out["blocks_pg"][ii] = _mean(arr["blocks"][sl])
            out["total_mean"][ii] = _mean(total[sl])
            out["total_sd"][ii] = _std(total[sl])
            out["margin_mean"][ii] = _mean(margin[sl])
            out["margin_sd"][ii] = _std(margin[sl])
            out["close_rate"][ii] = _mean((np.abs(margin) <= 1).astype(float)[sl])
            out["blowout_rate"][ii] = _mean((np.abs(margin) >= 3).astype(float)[sl])
            out["ot_rate"][ii] = _mean(ot_flag[sl])
            if np.isfinite(dcur):
                out["schedule_density"][ii] = float(np.sum((dcur - dates[sl]) <= 7))
    for k in TEAM_KEYS:
        tb[k] = out[k]
    return tb


def finalize_team_game(gm):
    gm = gm.copy()
    g = lambda k: (gm[k + "_h"].to_numpy(float) + gm[k + "_a"].to_numpy(float)) / 2.0
    f = {}
    f["pace"] = g("pace_mean")
    f["pace_sd"] = g("pace_sd")
    f["pace_mismatch"] = np.abs(gm["pace_mean_h"].to_numpy(float) - gm["pace_mean_a"].to_numpy(float))
    f["pace_cv"] = g("pace_cv")
    f["pace_product"] = gm["pace_mean_h"].to_numpy(float) * gm["pace_mean_a"].to_numpy(float) / 120.0
    f["schedule_density"] = g("schedule_density")
    f["shots_rate"] = g("shots_rate")
    f["shots_allowed"] = g("shots_allowed")
    f["shot_match"] = 0.5 * (gm["shots_rate_h"].to_numpy(float) * gm["shots_allowed_a"].to_numpy(float)
                             + gm["shots_rate_a"].to_numpy(float) * gm["shots_allowed_h"].to_numpy(float))
    f["shot_vol"] = g("shot_vol")
    f["shooting_pct"] = g("shooting_pct")
    f["save_pct"] = g("save_pct")
    f["pdo"] = g("pdo")
    f["shot_x_pace"] = f["shot_match"] * f["pace"] / 120.0
    f["ppg_for"] = g("ppg_for")
    f["ppg_against"] = g("ppg_against")
    f["pp_match"] = 0.5 * (gm["ppg_for_h"].to_numpy(float) * gm["ppg_against_a"].to_numpy(float)
                           + gm["ppg_for_a"].to_numpy(float) * gm["ppg_against_h"].to_numpy(float))
    f["pens_rate"] = g("pens_rate")
    f["hits_pg"] = g("hits_pg")
    f["blocks_pg"] = g("blocks_pg")
    f["total_sd"] = g("total_sd")
    f["total_mean"] = g("total_mean")
    f["margin_sd"] = g("margin_sd")
    f["close_rate"] = g("close_rate")
    f["blowout_rate"] = g("blowout_rate")
    f["ot_rate"] = g("ot_rate")
    f["rest_diff"] = gm["rest_days_h"].to_numpy(float) - gm["rest_days_a"].to_numpy(float)
    f["b2b_any"] = np.maximum(gm["b2b_h"].to_numpy(float), gm["b2b_a"].to_numpy(float))
    f["three_in_four_any"] = np.maximum(gm["three_in_four_h"].to_numpy(float),
                                        gm["three_in_four_a"].to_numpy(float))
    f["early_any"] = np.maximum(gm["early_phase_h"].to_numpy(float),
                                gm["early_phase_a"].to_numpy(float))
    f["n_prior"] = g("n_prior")
    for k, v in f.items():
        gm[k] = v
    return gm


# ---------------------------------------------------------------------------
# Goalie workload / recovery log (strictly prior starts; 2023-24 synthetic +
# 2024-25..2026-27 cache)
# ---------------------------------------------------------------------------
def build_goalie_workload():
    log("building causal goalie workload log (2023-24 team_games + 2024-26 cache)...")
    tg = pd.read_pickle(os.path.join(ROOT, "data", "projection_cache", "nhl_situ", "team_games.pkl"))
    t23 = tg[tg["season"] == 2023].copy()
    sa3 = pd.to_numeric(t23["goalie_sa"], errors="coerce")
    ga_ex = (pd.to_numeric(t23["ga"], errors="coerce")
             - pd.to_numeric(t23["en_ga"], errors="coerce").fillna(0)).clip(lower=0)
    z23 = pd.DataFrame({
        "gameId": t23["gid"].astype(str), "date": pd.to_datetime(t23["date"]),
        "team": t23["team"].map(norm_team), "starter": t23["goalie"].astype(str),
        "starter_name": t23["goalie"].astype(str), "shotsAgainst": sa3,
        "saves": (sa3 - ga_ex).clip(lower=0), "season": "2023-24",
    })
    parts = [z23]
    cache_dir = os.path.join(ROOT, "research", "nhl", "goalie_features_cache")
    for tag, seas in [("20242025", "2024-25"), ("20252026", "2025-26"),
                      ("20262027", "2026-27")]:
        pth = os.path.join(cache_dir, f"goalie_games_{tag}.json")
        d = pd.DataFrame(json.load(open(pth)))
        d = d[pd.to_numeric(d["gamesStarted"], errors="coerce") == 1].copy()
        z = pd.DataFrame({
            "gameId": d["gameId"].astype(str),
            "date": pd.to_datetime(d["gameDate"], errors="coerce"),
            "team": d["teamAbbrev"].map(norm_team),
            "starter": d["playerId"].astype(str),
            "starter_name": d["goalieFullName"].astype(str),
            "shotsAgainst": pd.to_numeric(d["shotsAgainst"], errors="coerce"),
            "saves": pd.to_numeric(d["saves"], errors="coerce"),
            "season": seas,
        })
        parts.append(z)
    log_df = pd.concat(parts, ignore_index=True, sort=False)
    log_df = log_df.sort_values(["starter", "date", "gameId"]).reset_index(drop=True)
    g = log_df.groupby("starter", sort=False)
    log_df["prev_date"] = g["date"].shift(1)
    log_df["prev_sa"] = pd.to_numeric(g["shotsAgainst"].shift(1), errors="coerce")
    log_df["prev_saves"] = pd.to_numeric(g["saves"].shift(1), errors="coerce")
    log_df["prev_rest"] = (log_df["date"] - log_df["prev_date"]).dt.days
    log_df["prev_sa2"] = g["shotsAgainst"].transform(lambda s: s.shift(1).rolling(2, min_periods=1).mean())
    log_df["prev_sa3"] = g["shotsAgainst"].transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())
    log_df["prev_sa5"] = g["shotsAgainst"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
    log_df["prev_saves3"] = g["saves"].transform(lambda s: s.shift(1).rolling(3, min_periods=1).sum())
    log_df["prev_sa_sum3"] = g["shotsAgainst"].transform(lambda s: s.shift(1).rolling(3, min_periods=1).sum())
    log_df["prev_ge35"] = (log_df["prev_sa"] >= 35).astype(float).fillna(0.0)
    log_df["prev_le2"] = ((log_df["prev_rest"] >= 0) & (log_df["prev_rest"] <= 2)).astype(float).fillna(0.0)
    log_df["fatigue"] = log_df["prev_ge35"] * log_df["prev_le2"]
    log_df["rest_lt2"] = ((log_df["prev_rest"] >= 0) & (log_df["prev_rest"] <= 1)).astype(float).fillna(0.0)
    log_df["prev_save_pct"] = np.where(log_df["prev_sa"] > 0,
                                        log_df["prev_saves"] / log_df["prev_sa"], 0.9)
    log_df["prev_sv3"] = np.where(log_df["prev_sa_sum3"] > 0,
                                   log_df["prev_saves3"] / log_df["prev_sa_sum3"], 0.9)
    log_df["prev_gsaa1"] = log_df["prev_saves"] - 0.9 * log_df["prev_sa"]
    log_df["prev_gsaa3"] = log_df["prev_saves3"] - 0.9 * log_df["prev_sa_sum3"]
    log_df["high_sa_cnt3"] = g["shotsAgainst"].transform(
        lambda s: (s >= 35).astype(float).shift(1).rolling(3, min_periods=1).sum())
    log_df["high_sa2_any"] = (log_df["prev_sa2"] >= 33).astype(float).fillna(0.0)
    rest_inv = np.clip(3.0 - log_df["prev_rest"].fillna(30.0), 0.0, 3.0)
    log_df["fatigue_severity"] = (np.clip(log_df["prev_sa"].fillna(27.0) - 30.0, 0.0, None)
                                  * rest_inv * (log_df["prev_ge35"] > 0).astype(float))
    for c in ["prev_sa", "prev_sa2", "prev_sa3", "prev_sa5"]:
        log_df[c] = pd.to_numeric(log_df[c], errors="coerce").fillna(27.0)
    log_df["prev_rest"] = pd.to_numeric(log_df["prev_rest"], errors="coerce").fillna(30.0)
    for c in ["prev_save_pct", "prev_sv3"]:
        log_df[c] = pd.to_numeric(log_df[c], errors="coerce").fillna(0.9)
    for c in ["prev_gsaa1", "prev_gsaa3", "high_sa_cnt3", "fatigue_severity"]:
        log_df[c] = pd.to_numeric(log_df[c], errors="coerce").fillna(0.0)
    keep = ["gameId", "date", "team", "starter", "starter_name", "season",
            "prev_sa", "prev_rest", "prev_sa2", "prev_sa3", "prev_sa5", "prev_ge35",
            "prev_le2", "fatigue", "rest_lt2", "prev_save_pct", "prev_sv3",
            "prev_gsaa1", "prev_gsaa3", "high_sa_cnt3", "high_sa2_any", "fatigue_severity"]
    wl = log_df[keep].copy()
    wl = wl.drop_duplicates(["gameId", "team"], keep="last").reset_index(drop=True)
    for c in ["prev_sa", "prev_rest", "prev_sa2", "prev_sa3", "prev_sa5", "prev_ge35",
              "prev_le2", "fatigue", "rest_lt2", "prev_save_pct", "prev_sv3",
              "prev_gsaa1", "prev_gsaa3", "high_sa_cnt3", "high_sa2_any", "fatigue_severity"]:
        wl[c] = pd.to_numeric(wl[c], errors="coerce")
    log(f"goalie workload rows={len(wl):,} seasons={wl['season'].value_counts().to_dict()} "
        f"prev_ge35={wl['prev_ge35'].mean():.4f} prev_le2={wl['prev_le2'].mean():.4f} "
        f"fatigue={wl['fatigue'].mean():.4f} fatigue_by_season="
        f"{wl.groupby('season')['fatigue'].mean().round(4).to_dict()}")
    return wl


# ---------------------------------------------------------------------------
# Moneypuck prior-season opponent high-danger xGF/60 (season S uses file S-1)
# ---------------------------------------------------------------------------
def load_hd_prior():
    log("loading Moneypuck prior-season team xGF/60 and high-danger xGF/60...")
    maps = {}
    for p in sorted(glob.glob(os.path.join(HERE, "ext007_work", "cache", "moneypuck_skaters_*.csv"))):
        fs = int(os.path.basename(p).split("_")[-1].split(".")[0])
        if fs > 2025:
            continue
        d = pd.read_csv(p, usecols=["playerId", "team", "situation", "icetime",
                                    "I_F_xGoals", "I_F_highDangerxGoals",
                                    "I_F_highDangerShots"])
        d = d[d["situation"] == "all"].copy()
        d["team"] = d["team"].map(norm_team)
        for c in ["icetime", "I_F_xGoals", "I_F_highDangerxGoals"]:
            d[c] = pd.to_numeric(d[c], errors="coerce").fillna(0.0)
        agg = d.groupby("team").agg(icetime=("icetime", "sum"),
                                    xg=("I_F_xGoals", "sum"),
                                    hdxg=("I_F_highDangerxGoals", "sum"))
        hrs = agg["icetime"] / 3600.0
        agg["xgf60"] = np.where(hrs > 0, agg["xg"] / hrs, np.nan)
        agg["hd_xgf60"] = np.where(hrs > 0, agg["hdxg"] / hrs, np.nan)
        maps[fs] = agg[["xgf60", "hd_xgf60"]].to_dict("index")
    prior = {"2023-24": None, "2024-25": 2023, "2025-26": 2024, "2026-27": 2025}
    log(f"moneypuck prior maps seasons={sorted(maps.keys())}; prior_map={prior}")
    return maps, prior


# ---------------------------------------------------------------------------
# Merge causal goalie workload + prior-season HD xGF onto game frames
# ---------------------------------------------------------------------------
WL_NUM = ["prev_sa", "prev_rest", "prev_sa2", "prev_sa3", "prev_sa5", "prev_ge35",
          "prev_le2", "fatigue", "rest_lt2", "prev_save_pct", "prev_sv3",
          "prev_gsaa1", "prev_gsaa3", "high_sa_cnt3", "high_sa2_any", "fatigue_severity"]


def attach_workload(g, wl, suffixes=("h", "a")):
    g = g.copy()
    g["gid"] = g["gid"].astype(str)
    w = wl.copy()
    w["gameId"] = w["gameId"].astype(str)
    for sfx in suffixes:
        col_team = "team_" + sfx
        z = w[["gameId", "team"] + WL_NUM].copy()
        z = z.rename(columns={"gameId": "gid", "team": col_team}
                     | {c: f"gw_{c}_{sfx}" for c in WL_NUM})
        g = g.merge(z, on=["gid", col_team], how="left", suffixes=("", "_dup"))
    return g


def attach_hd(g, hd_maps, prior):
    g = g.copy()
    g["gid"] = g["gid"].astype(str)
    for sfx in ["h", "a"]:
        col_team = "team_" + sfx
        xg_vals, hd_vals = [], []
        for s, tm in zip(g["season"].astype(str), g[col_team].astype(str)):
            fs = prior.get(s)
            mm = hd_maps.get(fs, {}) if fs is not None else {}
            rec = mm.get(tm)
            xg_vals.append(rec.get("xgf60", np.nan) if rec else np.nan)
            hd_vals.append(rec.get("hd_xgf60", np.nan) if rec else np.nan)
        g["team_xgf_" + sfx] = pd.to_numeric(pd.Series(xg_vals, index=g.index), errors="coerce")
        g["team_hd_xgf_" + sfx] = pd.to_numeric(pd.Series(hd_vals, index=g.index), errors="coerce")
    return g


# ---------------------------------------------------------------------------
# Historical games panel (2023-24..2025-26) with real-vig closing anchors
# ---------------------------------------------------------------------------
def build_hist_games(wl, hd_maps, prior):
    log("building historical NHL games panel (2023-24..2025-26)...")
    g = pd.read_pickle(os.path.join(ROOT, "research", "nhl_factors", "games_analysis.pkl"))
    g = g[g["season"].isin([2023, 2024, 2025])].copy()
    g["gid"] = g["gid"].astype(str)
    g["date"] = g["date"].astype(str).str[:10]
    g["season"] = g["season"].map({2023: "2023-24", 2024: "2024-25", 2025: "2025-26"})
    g = g[g["close_tot"].notna() & g["close_p_over"].notna() & g["close_p_ml"].notna()
          & g["gf_h_fin"].notna() & g["ga_h_fin"].notna()].copy()
    g["team_h"] = g["team_h"].map(norm_team)
    g["team_a"] = g["team_a"].map(norm_team)
    g["total"] = g["gf_h_fin"] + g["ga_h_fin"]
    g["margin"] = g["gf_h_fin"] - g["ga_h_fin"]
    tg = pd.read_pickle(os.path.join(ROOT, "data", "projection_cache", "nhl_situ", "team_games.pkl"))
    tg = tg[tg["season"].isin([2023, 2024, 2025])].copy()
    tg["season"] = tg["season"].map({2023: "2023-24", 2024: "2024-25", 2025: "2025-26"})
    tg["gid"] = tg["gid"].astype(str)
    tg["date_dt"] = pd.to_datetime(tg["date"].astype(str).str[:10], errors="coerce")
    tg["team"] = tg["team"].map(norm_team)
    tg["opp"] = tg["opp"].map(norm_team)
    tg["blocks"] = pd.to_numeric(tg["blocks_made"], errors="coerce")
    for c in ["gf", "ga", "sog_f", "sog_a", "ppg_for", "ppg_against", "pens", "hits", "ot", "so"]:
        tg[c] = pd.to_numeric(tg[c], errors="coerce")
    tg = nhl_rolling(tg)
    h = tg[tg["home"].astype(bool)].copy()
    a = tg[~tg["home"].astype(bool)].copy()
    hh = h[["gid", "team", "gf"] + TEAM_KEYS].rename(
        columns={"team": "team_h", "gf": "home_score"} | {k: k + "_h" for k in TEAM_KEYS})
    aa = a[["gid", "team", "gf"] + TEAM_KEYS].rename(
        columns={"team": "team_a", "gf": "away_score"} | {k: k + "_a" for k in TEAM_KEYS})
    gm = hh.merge(aa, on="gid", how="inner")
    gm = finalize_team_game(gm)
    gm = gm.drop(columns=[c for c in ["team_h", "team_a", "date", "date_dt", "season",
                                      "home_score", "away_score"] if c in gm.columns])
    overlap = [c for c in gm.columns if c in g.columns and c != "gid"]
    if overlap:
        g = g.drop(columns=overlap)
    g = g.merge(gm, on="gid", how="left")
    g = attach_workload(g, wl)
    g = attach_hd(g, hd_maps, prior)
    # conservatively fill causal workload coverage
    for sfx in ["h", "a"]:
        g["gw_prev_sa_" + sfx] = pd.to_numeric(g.get("gw_prev_sa_" + sfx), errors="coerce").fillna(27.0)
        g["gw_prev_rest_" + sfx] = pd.to_numeric(g.get("gw_prev_rest_" + sfx), errors="coerce").fillna(30.0)
        for c in ["prev_sa2", "prev_sa3", "prev_sa5"]:
            g["gw_" + c + "_" + sfx] = pd.to_numeric(g.get("gw_" + c + "_" + sfx), errors="coerce").fillna(27.0)
        for c in ["prev_save_pct", "prev_sv3"]:
            g["gw_" + c + "_" + sfx] = pd.to_numeric(g.get("gw_" + c + "_" + sfx), errors="coerce").fillna(0.9)
        for c in ["prev_gsaa1", "prev_gsaa3", "high_sa_cnt3", "high_sa2_any", "fatigue_severity"]:
            g["gw_" + c + "_" + sfx] = pd.to_numeric(g.get("gw_" + c + "_" + sfx), errors="coerce").fillna(0.0)
        for c in ["prev_ge35", "prev_le2", "fatigue", "rest_lt2"]:
            g["gw_" + c + "_" + sfx] = pd.to_numeric(g.get("gw_" + c + "_" + sfx), errors="coerce").fillna(0.0)
    g["date_dt"] = pd.to_datetime(g["date"], errors="coerce")
    g["spread_line"] = -norm.ppf(np.clip(g["close_p_ml"].to_numpy(float), 0.02, 0.98)) * 1.8
    g["total_line"] = g["close_tot"].to_numpy(float)
    g = g.sort_values(["season", "date", "gid"]).reset_index(drop=True)
    log(f"hist games={len(g):,} seasons={g['season'].value_counts().to_dict()} "
        f"gw_prev_sa_missing={(g['gw_prev_sa_h'].isna().mean()):.4f} "
        f"fatigue_any_share={np.maximum(g['gw_fatigue_h'].fillna(0), g['gw_fatigue_a'].fillna(0)).mean():.4f}")
    return g


# ---------------------------------------------------------------------------
# NHL box scores (ET slate_date) + 2026-27 team seed from team_games
# ---------------------------------------------------------------------------
def parse_nhl_box_team_rows():
    rows = []
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "raw", "nhl_box", "*.json"))):
        try:
            o = json.load(open(f))
        except Exception:
            continue
        st_utc = o.get("startTimeUTC")
        if not st_utc or not o.get("homeTeam") or not o.get("awayTeam"):
            continue
        dt_et = utc_to_et_dt(st_utc)
        if pd.isna(dt_et):
            continue
        h, a = o["homeTeam"], o["awayTeam"]
        if h.get("score") is None or a.get("score") is None:
            continue
        gid = str(o.get("id"))
        pbg = o.get("playerByGameStats", {})

        def tsum(side_key):
            side = pbg.get(side_key, {})
            ppg = pim = hits = blocks = 0.0
            for grp in ("forwards", "defense"):
                for pl in side.get(grp, []) or []:
                    ppg += float(pl.get("powerPlayGoals", 0) or 0)
                    pim += float(pl.get("pim", 0) or 0)
                    hits += float(pl.get("hits", 0) or 0)
                    blocks += float(pl.get("blockedShots", 0) or 0)
            return ppg, pim / 2.0, hits, blocks

        h_ppg, h_pim, h_hits, h_blk = tsum("homeTeam")
        a_ppg, a_pim, a_hits, a_blk = tsum("awayTeam")
        date = dt_et.strftime("%Y-%m-%d")
        base = dict(gid=gid, date=date, date_dt=pd.to_datetime(date), season="2026-27",
                    start_time_utc=pd.to_datetime(st_utc, utc=True))
        rows.append(dict(base, team=norm_team(h["abbrev"]), opp=norm_team(a["abbrev"]),
                         home=True, gf=float(h["score"]), ga=float(a["score"]),
                         sog_f=float(h.get("sog", np.nan)), sog_a=float(a.get("sog", np.nan)),
                         ppg_for=h_ppg, ppg_against=a_ppg, pens=h_pim, hits=h_hits,
                         blocks=h_blk, ot=np.nan, so=np.nan))
        rows.append(dict(base, team=norm_team(a["abbrev"]), opp=norm_team(h["abbrev"]),
                         home=False, gf=float(a["score"]), ga=float(h["score"]),
                         sog_f=float(a.get("sog", np.nan)), sog_a=float(h.get("sog", np.nan)),
                         ppg_for=a_ppg, ppg_against=h_ppg, pens=a_pim, hits=a_hits,
                         blocks=a_blk, ot=np.nan, so=np.nan))
    return pd.DataFrame(rows)


def build_f3_team_table():
    tb_box = parse_nhl_box_team_rows()
    tg = pd.read_pickle(os.path.join(ROOT, "data", "projection_cache", "nhl_situ", "team_games.pkl"))
    t = tg[tg["season"] == 2026].copy()
    t["gid"] = t["gid"].astype(str)
    # ET date from start UTC (fallback date)
    st_dt = pd.to_datetime(t.get("start"), utc=True, errors="coerce")
    d_et = st_dt.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    t["date"] = d_et.fillna(t["date"].astype(str).str[:10])
    t["date_dt"] = pd.to_datetime(t["date"], errors="coerce")
    t["season"] = "2026-27"
    t["team"] = t["team"].map(norm_team)
    t["opp"] = t["opp"].map(norm_team)
    t["blocks"] = pd.to_numeric(t["blocks_made"], errors="coerce")
    for c in ["gf", "ga", "sog_f", "sog_a", "ppg_for", "ppg_against", "pens", "hits", "ot", "so"]:
        t[c] = pd.to_numeric(t[c], errors="coerce")
    t["start_time_utc"] = st_dt
    cols = ["gid", "date", "date_dt", "season", "team", "opp", "home", "gf", "ga",
            "sog_f", "sog_a", "ppg_for", "ppg_against", "pens", "hits", "blocks", "ot", "so",
            "start_time_utc"]
    t = t[cols]
    box_gids = set(tb_box["gid"].astype(str))
    t = t[~t["gid"].isin(box_gids)].copy()
    tb = pd.concat([tb_box[cols], t], ignore_index=True, sort=False)
    tb = tb.drop_duplicates(["gid", "team"], keep="last").reset_index(drop=True)
    log(f"F3 team table rows={len(tb):,} games={tb['gid'].nunique()} "
        f"box_games={tb_box['gid'].nunique()} seed_games={t['gid'].nunique()} "
        f"dates={tb['date'].min()}..{tb['date'].max()}")
    return tb


def build_f3_games(tb, wl, hd_maps, prior):
    tb = nhl_rolling(tb)
    h = tb[tb["home"].astype(bool)].copy()
    a = tb[~tb["home"].astype(bool)].copy()
    hh = h[["gid", "date", "date_dt", "season", "start_time_utc", "team", "gf"] + TEAM_KEYS].rename(
        columns={"team": "team_h", "gf": "home_score"}
        | {k: k + "_h" for k in TEAM_KEYS})
    aa = a[["gid", "team", "gf"] + TEAM_KEYS].rename(
        columns={"team": "team_a", "gf": "away_score"} | {k: k + "_a" for k in TEAM_KEYS})
    gm = hh.merge(aa, on="gid", how="inner")
    if "opp" in gm.columns:
        gm = gm.drop(columns=["opp"])
    gm = finalize_team_game(gm)
    gm["total"] = gm["home_score"] + gm["away_score"]
    gm["margin"] = gm["home_score"] - gm["away_score"]
    gm["event_code"] = gm["date_dt"].dt.strftime("%y%b%d").str.upper() + gm["team_a"] + gm["team_h"]
    gm["event_code2"] = gm["date_dt"].dt.strftime("%y%b%d").str.upper() + gm["team_h"] + gm["team_a"]
    gm = attach_workload(gm, wl)
    gm = attach_hd(gm, hd_maps, prior)
    for sfx in ["h", "a"]:
        gm["gw_prev_sa_" + sfx] = pd.to_numeric(gm.get("gw_prev_sa_" + sfx), errors="coerce").fillna(27.0)
        gm["gw_prev_rest_" + sfx] = pd.to_numeric(gm.get("gw_prev_rest_" + sfx), errors="coerce").fillna(30.0)
        for c in ["prev_sa2", "prev_sa3", "prev_sa5"]:
            gm["gw_" + c + "_" + sfx] = pd.to_numeric(gm.get("gw_" + c + "_" + sfx), errors="coerce").fillna(27.0)
        for c in ["prev_save_pct", "prev_sv3"]:
            gm["gw_" + c + "_" + sfx] = pd.to_numeric(gm.get("gw_" + c + "_" + sfx), errors="coerce").fillna(0.9)
        for c in ["prev_gsaa1", "prev_gsaa3", "high_sa_cnt3", "high_sa2_any", "fatigue_severity"]:
            gm["gw_" + c + "_" + sfx] = pd.to_numeric(gm.get("gw_" + c + "_" + sfx), errors="coerce").fillna(0.0)
        for c in ["prev_ge35", "prev_le2", "fatigue", "rest_lt2"]:
            gm["gw_" + c + "_" + sfx] = pd.to_numeric(gm.get("gw_" + c + "_" + sfx), errors="coerce").fillna(0.0)
    log(f"F3 games={len(gm):,} dates={gm['date'].nunique()} "
        f"gw_fatigue_any_share={np.maximum(gm['gw_fatigue_h'].fillna(0), gm['gw_fatigue_a'].fillna(0)).mean():.4f}")
    return gm


# ---------------------------------------------------------------------------
# F3 real Kalshi ticker panel from quote_time_log (ET slate_date)
# ---------------------------------------------------------------------------
def build_f3_quote_panel():
    log("querying quote_time_log for KXNHLTOTAL / KXNHLSPREAD Dec-2026 panels...")
    files = sorted(glob.glob(os.path.join(ROOT, "research", "model_continuous",
                                          "quote_time_log", "log", "*.parquet")))
    farr = "['" + "','".join(files) + "']"
    import duckdb
    con = duckdb.connect()
    cov_all = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet({farr}, union_by_name=True)
    """).df().iloc[0].to_dict()
    by_sport = con.execute(f"""
        SELECT sport, count(distinct ticker) legs,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates
        FROM read_parquet({farr}, union_by_name=True) GROUP BY 1 ORDER BY legs DESC
    """).df().to_dict("records")
    n_res = 0
    res_dates = set()
    with open(os.path.join(ROOT, "research", "forward_tracker", "results.jsonl"),
              "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            n_res += 1
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                d = utc_to_et_date(ts)
                if d:
                    res_dates.add(d)
    full_gate = bool(int(cov_all["et_dates"]) >= 15 and int(cov_all["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    coverage = dict(
        quote_time_log=dict(n_files=len(files), rows=int(cov_all["rows"]),
                            unique_legs=int(cov_all["legs"]), unique_games=int(cov_all["gids"]),
                            et_dates=int(cov_all["et_dates"]),
                            date_min=str(cov_all["d0"]), date_max=str(cov_all["d1"])),
        results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=int(len(res_dates)),
                           date_min=min(res_dates) if res_dates else None,
                           date_max=max(res_dates) if res_dates else None),
        by_sport=by_sport, full_f3_coverage_gate=full_gate,
    )
    q = f"""
        WITH base AS (
            SELECT ticker, series, sport, kalshi_title, yes_sub_title, line, game_key,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
                   yes_bid, yes_ask, no_bid, no_ask, ask_valid, pregame,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                   row_number() OVER (PARTITION BY ticker, side
                                      ORDER BY abs(minutes_to_tip-30), minutes_to_tip DESC, snapshot_ts_utc) rn
            FROM read_parquet({farr}, union_by_name=True)
            WHERE series IN ('KXNHLTOTAL','KXNHLSPREAD') AND pregame AND ask_valid
              AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT ticker, series, max(sport) sport, max(kalshi_title) title, max(yes_sub_title) sub,
               max(line) line, max(game_key) gk, max(sd) sd,
               max(snapshot_ts_utc) snapshot_ts, max(minutes_to_tip) mtt,
               max(game_start_utc) game_start_utc,
               max(yes_bid) yb, max(yes_ask) ya, max(no_bid) nb, max(no_ask) na
        FROM base WHERE rn=1 GROUP BY ticker, series
    """
    qdf = con.execute(q).df()
    con.close()
    qdf["sd"] = qdf["sd"].astype(str)
    for c in ["line", "yb", "ya", "nb", "na", "mtt"]:
        qdf[c] = pd.to_numeric(qdf[c], errors="coerce")
    qdf = qdf[~qdf["sd"].str[5:10].isin(BAD_MMDD)].copy()
    qdf["sp_yes"] = qdf["ya"] - qdf["yb"]
    qdf["sp_no"] = qdf["na"] - qdf["nb"]
    qdf["mid_yes"] = (qdf["yb"] + qdf["ya"]) / 2.0
    qdf["mid_no"] = (qdf["nb"] + qdf["na"]) / 2.0
    qdf["fair_mid_yes"] = 0.5 * (qdf["mid_yes"] + (1.0 - qdf["mid_no"]))
    qdf = qdf[(qdf["sp_yes"] >= -1e-9) & (qdf["sp_yes"] <= SPREAD_MAX + 1e-9)
              & (qdf["sp_no"] >= -1e-9) & (qdf["sp_no"] <= SPREAD_MAX + 1e-9)
              & (qdf["ya"] > 0) & (qdf["ya"] < 1) & (qdf["na"] > 0) & (qdf["na"] < 1)].copy()
    qdf["market"] = np.where(qdf["series"].str.endswith("TOTAL"), "total", "spread")
    qdf["fair_b1_yes"] = qdf["fair_mid_yes"].clip(0.005, 0.995)
    qdf["line"] = pd.to_numeric(qdf["line"], errors="coerce")
    log(f"F3 ticker panel rows={len(qdf):,} games={qdf['gk'].nunique()} dates={qdf['sd'].nunique()} "
        f"coverage_gate={full_gate}")
    return qdf, coverage


# ---------------------------------------------------------------------------
# Confirmed pre-tip starters (strict) for F3
# ---------------------------------------------------------------------------
def parse_confirmed_pretip(g_raw, wl):
    records = []
    for f in sorted(glob.glob(os.path.join(ROOT, "research", "nhl", "near_tip",
                                           "nhl_near_tip_*.json"))):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        games = d.get("games", {})
        if isinstance(games, list):
            games = {str(x.get("game_id")): x for x in games}
        for gid, x in games.items():
            st = parse_any_ts(x.get("start_time_utc"))
            snap = parse_any_ts(x.get("snapshot_pt"))
            if pd.isna(st) or pd.isna(snap):
                continue
            if bool(x.get("captured_after_start", False)):
                continue
            cutoff = st - pd.Timedelta(minutes=5)
            if not (snap < cutoff):
                continue
            for side in ["away", "home"]:
                gl = x.get(f"{side}_goalie") or {}
                st_ts = parse_any_ts(gl.get("status_updated_utc"))
                if str(gl.get("status", "")).upper() != "CONFIRMED":
                    continue
                if pd.isna(st_ts) or not (st_ts < cutoff):
                    continue
                records.append(dict(
                    gid=str(x.get("game_id", gid)), date=utc_to_et_date(x.get("start_time_utc")),
                    team=norm_team(x.get(side)), goalie_name=gl.get("name"),
                    snapshot_utc=snap.tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ"),
                    status_updated_utc=st_ts.tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ"),
                    source="near_tip:" + os.path.basename(f)))
    dfo_path = os.path.join(ROOT, "research", "nhl", "pregame_2026-12-09", "dfo_1209_1539.html")
    run_path = os.path.join(ROOT, "research", "nhl", "pregame_2026-12-09", "refresh_run_1540.json")
    if os.path.exists(dfo_path) and os.path.exists(run_path):
        try:
            run = json.load(open(run_path))
            run_at = parse_any_ts(run.get("run_at"))
            txt = open(dfo_path, errors="ignore").read()
            m = re.search(r"__NEXT_DATA__[^>]*>(.*?)</script>", txt, re.S)
            pp = json.loads(m.group(1))["props"]["pageProps"]
            date_str = str(pp.get("date"))
            gdate = g_raw[g_raw["date"].astype(str) == date_str]
            for x in pp.get("data", []) or []:
                th = norm_team(x.get("homeTeamAbbreviation"))
                ta = norm_team(x.get("awayTeamAbbreviation"))
                z = gdate[(gdate["team_h"] == th) & (gdate["team_a"] == ta)]
                if len(z) == 0:
                    continue
                gr = z.iloc[0]
                st = parse_any_ts(gr.get("start_time_utc"))
                if pd.isna(st) or pd.isna(run_at) or not (run_at < st - pd.Timedelta(minutes=5)):
                    continue
                for side, tm, gname, str_name, created in [
                    ("home", th, x.get("homeGoalieName"), x.get("homeNewsStrengthName"),
                     x.get("homeNewsCreatedAt")),
                    ("away", ta, x.get("awayGoalieName"), x.get("awayNewsStrengthName"),
                     x.get("awayNewsCreatedAt")),
                ]:
                    cts = parse_any_ts(created)
                    if str(str_name).upper() != "CONFIRMED":
                        continue
                    if pd.isna(cts) or not (cts < st - pd.Timedelta(minutes=5)):
                        continue
                    records.append(dict(
                        gid=str(gr["gid"]), date=str(gr["date"]), team=tm,
                        goalie_name=gname,
                        snapshot_utc=run_at.tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ"),
                        status_updated_utc=cts.tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ"),
                        source="dfo_1209_1539.html"))
        except Exception as e:
            log(f"WARN DFO Dec 9 confirmed parse failed: {e}")
    rec = pd.DataFrame(records)
    if len(rec) == 0:
        return {"team_map": {}, "records": [], "n_team_rows": 0, "n_games": 0,
                "dates": [], "name_match_rate": None, "sources": []}
    rec = rec.drop_duplicates(["gid", "team"], keep="last").reset_index(drop=True)
    fl = wl[wl["season"] == "2026-27"][["gameId", "team", "starter", "starter_name"]].copy()
    fl_map = {(str(r.gameId), str(r.team)): (str(r.starter), r.starter_name)
              for r in fl.itertuples(index=False)}
    rec["name_matched"] = [name_match(r.goalie_name,
                                       fl_map.get((str(r.gid), str(r.team)), (None, None))[1])
                           for r in rec.itertuples(index=False)]
    team_map = {(str(r.gid), str(r.team)): r for r in rec.itertuples(index=False)}
    out = {"team_map": team_map, "records": rec.to_dict("records"),
           "n_team_rows": int(len(rec)), "n_games": int(rec["gid"].nunique()),
           "dates": sorted(rec["date"].astype(str).unique().tolist()),
           "name_match_rate": safe(float(rec["name_matched"].mean())),
           "sources": sorted(rec["source"].str.split(":").str[0].unique().tolist()),
           "note": "strict captured_at < start_utc - 5min and status_updated_utc < start_utc - 5min"}
    log(f"confirmed pre-tip rows={out['n_team_rows']} games={out['n_games']} "
        f"dates={out['dates']} name_match_rate={out['name_match_rate']}")
    return out


# ---------------------------------------------------------------------------
# Map F3 quote panel to box games / outcomes / features
# ---------------------------------------------------------------------------
def build_f3_panel(qdf, gm_f3, wl):
    log("mapping F3 panel to box games, outcomes, causal features...")
    g = gm_f3.copy()
    g["gid"] = g["gid"].astype(str)
    by_code, by_pair = {}, {}
    for r in g.itertuples(index=False):
        by_code[str(r.event_code)] = r
        by_code[str(r.event_code2)] = r
        by_pair[(str(r.date), frozenset({r.team_h, r.team_a}))] = r
    valid_codes = set()
    for r in g.itertuples(index=False):
        valid_codes.add(str(r.team_h)); valid_codes.add(str(r.team_a))
    valid_codes |= set(ALIAS.keys()) | set(ALIAS.values())
    valid_codes |= {"NJ", "LA", "SJ", "TB", "WIN", "WAS", "ARI"}

    def map_gk(gk):
        code = str(gk).split("|")[-1]
        if code in by_code:
            return by_code[code]
        m = re.match(r"(\d{2}[A-Z]{3}\d{2})([A-Z]+)$", code)
        if not m:
            return None
        try:
            dt = datetime.strptime(m.group(1), "%y%b%d").date()
        except Exception:
            return None
        rest = m.group(2)
        for i in range(2, len(rest) - 1):
            a, b = rest[:i], rest[i:]
            if a in valid_codes and b in valid_codes:
                gr = by_pair.get((str(dt), frozenset({norm_team(a), norm_team(b)})))
                if gr is not None:
                    return gr
        return None
    rows, unmatched = [], 0
    for r in qdf.itertuples(index=False):
        gr = map_gk(r.gk)
        if gr is None:
            unmatched += 1
            continue
        rows.append((r.ticker, gr.gid, gr.team_h, gr.team_a, gr.date, gr.home_score,
                     gr.away_score, gr.total, gr.margin))
    mp = pd.DataFrame(rows, columns=["ticker", "gid_map", "team_h_map", "team_a_map",
                                     "date_map", "home_score_map", "away_score_map",
                                     "total_map", "margin_map"])
    f3 = qdf.merge(mp, on="ticker", how="left")
    if unmatched:
        log(f"WARNING F3 ticker game map unmatched={unmatched}")
    f3["gid"] = f3["gid_map"]
    f3["date"] = f3["date_map"]
    f3["sd"] = f3["sd"].astype(str)
    date_mismatch = int((f3["sd"] != f3["date"].astype(str)).sum())

    def ticker_team(t):
        s = str(t).split("-")[-1]
        return norm_team(re.sub(r"\d+$", "", s))
    f3["ticker_team"] = np.where(f3["market"] == "spread", f3["ticker"].map(ticker_team), "")
    f3["side_is_home"] = np.where((f3["market"] == "spread") & (f3["ticker_team"] == f3["team_h_map"]), 1,
                                  np.where((f3["market"] == "spread") & (f3["ticker_team"] == f3["team_a_map"]), 0,
                                           np.nan))
    y_total_yes = (f3["total_map"] > f3["line"]).astype(float)
    team_margin = np.where(f3["side_is_home"] == 1, f3["margin_map"], -f3["margin_map"])
    y_spread_yes = (team_margin > f3["line"]).astype(float)
    f3["y_yes"] = np.where(f3["market"] == "total", y_total_yes, y_spread_yes)
    f3["team_margin"] = team_margin
    # merge game features (team rolling, finalized, goalie workload, HD prior)
    game_level = ["pace", "pace_sd", "pace_mismatch", "pace_cv", "pace_product",
                  "schedule_density", "shots_rate", "shots_allowed", "shot_match", "shot_vol",
                  "shooting_pct", "save_pct", "pdo", "shot_x_pace", "ppg_for", "ppg_against",
                  "pp_match", "pens_rate", "hits_pg", "blocks_pg", "total_sd", "total_mean",
                  "margin_sd", "close_rate", "blowout_rate", "ot_rate", "rest_diff",
                  "b2b_any", "three_in_four_any", "early_any", "n_prior"]
    gcols = ["gid", "start_time_utc"] + game_level
    gcols += [k + s for k in TEAM_KEYS for s in ("_h", "_a")]
    gcols += ["gw_" + c + s for c in WL_NUM for s in ("_h", "_a")]
    gcols += ["team_xgf_h", "team_xgf_a", "team_hd_xgf_h", "team_hd_xgf_a"]
    gcols = list(dict.fromkeys([c for c in gcols if c in g.columns]))
    gsub = g[gcols].copy()
    f3 = f3.drop(columns=[c for c in gcols if c in f3.columns and c not in ("gid",)], errors="ignore")
    f3 = f3.merge(gsub, on="gid", how="left")
    main_tot = f3[f3["market"] == "total"].groupby("gk")["line"].median().to_dict()
    f3["main_line"] = np.where(f3["market"] == "total", f3["gk"].map(main_tot).fillna(6.5), 1.5)
    conf = parse_confirmed_pretip(g, wl)
    conf_map = conf["team_map"]
    f3["conf_h"] = [1.0 if (str(gid), str(th)) in conf_map else 0.0
                    for gid, th in zip(f3["gid"], f3["team_h_map"])]
    f3["conf_a"] = [1.0 if (str(gid), str(ta)) in conf_map else 0.0
                    for gid, ta in zip(f3["gid"], f3["team_a_map"])]
    f3["conf_ticker"] = np.where(f3["market"] == "total",
                                 np.minimum(f3["conf_h"], f3["conf_a"]),
                                 np.where(f3["side_is_home"] == 1, f3["conf_h"], f3["conf_a"]))
    feat_cov = {
        "rows": int(len(f3)),
        "date_mismatch": date_mismatch,
        "game_map_missing": int(f3["gid"].isna().sum()),
        "goalie_merge_ok": safe(float((f3["gw_prev_sa_h"].notna() & f3["gw_prev_sa_a"].notna()).mean())),
        "fatigue_any_share": safe(float(np.maximum(f3["gw_fatigue_h"].fillna(0),
                                                   f3["gw_fatigue_a"].fillna(0)).mean())),
        "confirmed_pretip_team_rows": int(conf.get("n_team_rows", 0)),
        "confirmed_pretip_games": int(conf.get("n_games", 0)),
        "confirmed_pretip_dates": conf.get("dates", []),
        "confirmed_name_match_rate": safe(conf.get("name_match_rate")),
        "conf_ticker_share": safe(float(f3["conf_ticker"].mean())),
    }
    log(f"F3 panel mapped={len(f3):,} games={f3['gid'].nunique()} dates={f3['sd'].nunique()} "
        f"date_mismatch={date_mismatch} fatigue_any={feat_cov['fatigue_any_share']} "
        f"conf_rows={feat_cov['confirmed_pretip_team_rows']}")
    return f3, conf, feat_cov


def validate_settlement(f3, gm_f3):
    log("validating settlement rules vs Kalshi settled JSON...")
    settled = {}
    for nm in ["all_KXNHLTOTAL.json", "all_KXNHLSPREAD.json",
               "m_KXNHLTOTAL_settled.json", "m_KXNHLSPREAD_settled.json"]:
        p = os.path.join(ROOT, "research", "nhl", "cos058_2026-12-23", "kalshi", nm)
        if not os.path.exists(p):
            continue
        d = json.load(open(p))
        arr = d if isinstance(d, list) else d.get("markets", [])
        for m in arr:
            if m.get("result") in ("yes", "no") and m.get("ticker"):
                settled[str(m["ticker"])] = m
    by_pair = {}
    for r in gm_f3.itertuples(index=False):
        by_pair[(str(r.date), frozenset({r.team_h, r.team_a}))] = r
    val = {"total": {"n": 0, "agree": 0, "rate": None},
           "spread": {"n": 0, "agree": 0, "rate": None},
           "panel_total": {"n": 0, "agree": 0, "rate": None},
           "panel_spread": {"n": 0, "agree": 0, "rate": None}}
    for t, m in settled.items():
        if not (t.startswith("KXNHLTOTAL-") or t.startswith("KXNHLSPREAD-")):
            continue
        ev = str(m.get("event_ticker", ""))
        mm = re.search(r"-(\d{2})([A-Z]{3})(\d{2})([A-Z]+)$", ev)
        if not mm:
            continue
        try:
            dt = datetime.strptime(mm.group(1) + mm.group(2) + mm.group(3), "%y%b%d").date()
        except Exception:
            continue
        rest = mm.group(4)
        if len(rest) != 6:
            continue
        gr = by_pair.get((str(dt), frozenset({rest[:3], rest[3:]})))
        if gr is None:
            continue
        line = pd.to_numeric(m.get("floor_strike"), errors="coerce")
        if not np.isfinite(line):
            continue
        if t.startswith("KXNHLTOTAL"):
            y = int((gr.home_score + gr.away_score) > line)
            key = "total"
        else:
            suf = t.split("-")[-1]
            team = re.sub(r"\d+$", "", suf)
            if team not in (gr.team_h, gr.team_a):
                continue
            margin = (gr.home_score - gr.away_score) if team == gr.team_h else (gr.away_score - gr.home_score)
            y = int(margin > line)
            key = "spread"
        val[key]["n"] += 1
        val[key]["agree"] += int((str(m["result"]) == "yes") == bool(y))
    for r in f3.itertuples(index=False):
        m = settled.get(str(r.ticker))
        if m is None or not np.isfinite(r.y_yes):
            continue
        key = "panel_total" if r.market == "total" else "panel_spread"
        val[key]["n"] += 1
        val[key]["agree"] += int((str(m["result"]) == "yes") == bool(int(r.y_yes)))
    for k in val:
        val[k]["rate"] = safe(val[k]["agree"] / val[k]["n"]) if val[k]["n"] > 0 else None
    log(f"settlement validation: {val}")
    return val


# ---------------------------------------------------------------------------
# B1_market_close: market-anchored empirical residual distribution (train-only)
# ---------------------------------------------------------------------------
def fit_b1_market(tr):
    tr = tr.copy()
    Xt = np.column_stack([np.ones(len(tr)), tr["close_tot"].to_numpy(float),
                          sp_logit(np.clip(tr["close_p_over"].to_numpy(float), 0.01, 0.99))])
    yt = tr["total"].to_numpy(float)
    bt = np.linalg.lstsq(Xt, yt, rcond=None)[0]
    rt = yt - Xt @ bt
    Xm = np.column_stack([np.ones(len(tr)), sp_logit(np.clip(tr["close_p_ml"].to_numpy(float), 0.01, 0.99)),
                          tr["close_tot"].to_numpy(float)])
    ym = tr["margin"].to_numpy(float)
    bm = np.linalg.lstsq(Xm, ym, rcond=None)[0]
    rm = ym - Xm @ bm
    return {"bt": bt, "rt": rt, "bm": bm, "rm": rm,
            "train_mean_total": float(yt.mean()), "train_mean_margin": float(ym.mean()),
            "res_t_sd": float(rt.std(ddof=0)), "res_m_sd": float(rm.std(ddof=0))}


def b1_predict_games(mod, te):
    te = te.copy()
    Xt = np.column_stack([np.ones(len(te)), te["close_tot"].to_numpy(float),
                          sp_logit(np.clip(te["close_p_over"].to_numpy(float), 0.01, 0.99))])
    mut = Xt @ mod["bt"]
    Xm = np.column_stack([np.ones(len(te)), sp_logit(np.clip(te["close_p_ml"].to_numpy(float), 0.01, 0.99)),
                          te["close_tot"].to_numpy(float)])
    mum = Xm @ mod["bm"]
    rt, rm = mod["rt"], mod["rm"]
    out = {}
    for L in TOTAL_LINES:
        out[("total", L)] = np.array([np.mean(rt > (L - m)) for m in mut])
    for L in SPREAD_LINES:
        out[("spread_home", L)] = np.array([np.mean(rm > (L - m)) for m in mum])
        out[("spread_away", L)] = np.array([np.mean(rm < (-L - m)) for m in mum])
    mu_m_norm = norm.ppf(np.clip(te["close_p_ml"].to_numpy(float), 0.02, 0.98)) * 1.8
    for L in TOTAL_LINES:
        out[("total_cont", L)] = 1.0 - norm.cdf(L, loc=te["close_tot"].to_numpy(float), scale=1.8)
    for L in SPREAD_LINES:
        out[("spread_home_cont", L)] = 1.0 - norm.cdf(L, loc=mu_m_norm, scale=1.8)
        out[("spread_away_cont", L)] = 1.0 - norm.cdf(L, loc=-mu_m_norm, scale=1.8)
    out["mu_t"] = mut
    out["mu_m"] = mum
    return out


# ---------------------------------------------------------------------------
# Feature engineering (ticker-level YES rows; strictly causal inputs)
# ---------------------------------------------------------------------------
def add_features(df):
    f = df.copy()
    n = len(f)

    def c(name, default=np.nan):
        if name in f.columns:
            a = pd.to_numeric(f[name], errors="coerce").to_numpy(float)
            return np.where(np.isfinite(a), a, default)
        return np.full(n, default, float)

    def raw(name):
        if name in f.columns:
            return pd.to_numeric(f[name], errors="coerce").to_numpy(float)
        return np.full(n, np.nan, float)

    is_spread = (f["market"].astype(str).to_numpy() == "spread")
    hm = pd.to_numeric(f.get("side_is_home"), errors="coerce").fillna(0.5).to_numpy(float) == 1.0
    home_pick = np.where(is_spread, hm, np.ones(n, bool))
    # goalie workload arrays
    sa_h, sa_a = c("gw_prev_sa_h", 27), c("gw_prev_sa_a", 27)
    rest_h, rest_a = c("gw_prev_rest_h", 30), c("gw_prev_rest_a", 30)
    sa3_h, sa3_a = c("gw_prev_sa3_h", 27), c("gw_prev_sa3_a", 27)
    sa5_h, sa5_a = c("gw_prev_sa5_h", 27), c("gw_prev_sa5_a", 27)
    ge35_h, ge35_a = c("gw_prev_ge35_h", 0), c("gw_prev_ge35_a", 0)
    le2_h, le2_a = c("gw_prev_le2_h", 0), c("gw_prev_le2_a", 0)
    fat_h, fat_a = c("gw_fatigue_h", 0), c("gw_fatigue_a", 0)
    sv_h, sv_a = c("gw_prev_sv3_h", 0.9), c("gw_prev_sv3_a", 0.9)
    gsaa_h, gsaa_a = c("gw_prev_gsaa3_h", 0), c("gw_prev_gsaa3_a", 0)
    sev_h, sev_a = c("gw_fatigue_severity_h", 0), c("gw_fatigue_severity_a", 0)
    cnt3_h, cnt3_a = c("gw_high_sa_cnt3_h", 0), c("gw_high_sa_cnt3_a", 0)
    hs2_h, hs2_a = c("gw_high_sa2_any_h", 0), c("gw_high_sa2_any_a", 0)
    fat_any = np.maximum(fat_h, fat_a)
    fat_both = np.minimum(fat_h, fat_a)
    ge35_any = np.maximum(ge35_h, ge35_a)
    le2_any = np.maximum(le2_h, le2_a)
    sa3_mean = 0.5 * (sa3_h + sa3_a)
    sa5_mean = 0.5 * (sa5_h + sa5_a)
    rest_min = np.minimum(rest_h, rest_a)
    # team rolling context
    pace = c("pace", 60)
    shots_allowed = c("shots_allowed", 27)
    shots_rate = c("shots_rate", 27)
    shot_vol = c("shot_vol", 6)
    total_sd = c("total_sd", 3)
    total_mean = c("total_mean", 6)
    margin_sd = c("margin_sd", 2)
    pp_match = c("pp_match", 9)
    ppg_for = c("ppg_for", 3)
    ppg_against = c("ppg_against", 3)
    pens_rate = c("pens_rate", 5)
    hits_pg = c("hits_pg", 20)
    blocks_pg = c("blocks_pg", 15)
    b2b_any = c("b2b_any", 0)
    rest_diff = c("rest_diff", 0)
    early_any = c("early_any", 0)
    mm_diff = c("margin_mean_h", 0) - c("margin_mean_a", 0)
    # side-specific rolling
    shots_rate_h, shots_rate_a = c("shots_rate_h", 27), c("shots_rate_a", 27)
    ppg_for_h, ppg_for_a = c("ppg_for_h", 3), c("ppg_for_a", 3)
    # opponent high-danger xGF/60 (prior season; unavailable 2023-24 -> NaN)
    team_hd_h, team_hd_a = raw("team_hd_xgf_h"), raw("team_hd_xgf_a")
    opp_hd_for_h = team_hd_a
    opp_hd_for_a = team_hd_h
    opp_hd_mean = 0.5 * (opp_hd_for_h + opp_hd_for_a)
    opp_hd_max = np.maximum(opp_hd_for_h, opp_hd_for_a)
    opp_sog_h, opp_sog_a = shots_rate_a, shots_rate_h
    opp_sog_mean = 0.5 * (opp_sog_h + opp_sog_a)
    opp_pp_mean = 0.5 * (ppg_for_h + ppg_for_a)
    # target columns
    line = pd.to_numeric(f.get("line"), errors="coerce").to_numpy(float)
    main_line = pd.to_numeric(f.get("main_line"), errors="coerce").to_numpy(float)
    line_rel = line - main_line
    out = {}
    out["line_rel"] = line_rel
    out["abs_line_rel"] = np.abs(line_rel)
    out["pace"] = pace
    out["shots_allowed"] = shots_allowed
    out["shots_rate"] = shots_rate
    out["shot_vol"] = shot_vol
    out["total_sd"] = total_sd
    out["total_mean"] = total_mean
    out["margin_sd"] = margin_sd
    out["margin_mean_diff"] = mm_diff
    out["abs_margin_edge"] = np.abs(mm_diff)
    out["pp_match"] = pp_match
    out["ppg_for"] = ppg_for
    out["ppg_against"] = ppg_against
    out["pens_rate"] = pens_rate
    out["hits_pg"] = hits_pg
    out["blocks_pg"] = blocks_pg
    out["b2b_any"] = b2b_any
    out["rest_diff"] = rest_diff
    out["early_any"] = early_any
    # any/both workload aggregates
    out["gw_fatigue_any"] = fat_any
    out["gw_prev_ge35_any"] = ge35_any
    out["gw_prev_le2_any"] = le2_any
    out["gw_fatigue_both"] = fat_both
    out["gw_fatigue_diff"] = fat_h - fat_a
    out["gw_prev_sa_sum"] = sa_h + sa_a
    out["gw_prev_sa_diff"] = sa_h - sa_a
    out["gw_prev_sa3_sum"] = sa3_h + sa3_a
    out["gw_prev_sa5_sum"] = sa5_h + sa5_a
    out["gw_prev_rest_min"] = rest_min
    out["gw_prev_rest_diff"] = rest_h - rest_a
    out["gw_prev_sv_mean"] = 0.5 * (sv_h + sv_a)
    out["gw_prev_sv_diff"] = sv_h - sv_a
    out["gw_prev_gsaa_sum"] = gsaa_h + gsaa_a
    out["gw_prev_gsaa_diff"] = gsaa_h - gsaa_a
    out["gw_prev_fatigue_severity_sum"] = sev_h + sev_a
    out["gw_highsa2_any"] = np.maximum(hs2_h, hs2_a)
    out["gw_high_sa_cnt3_sum"] = cnt3_h + cnt3_a
    out["opp_hd_xgf_mean"] = opp_hd_mean
    out["opp_hd_xgf_max"] = opp_hd_max
    out["opp_sog_mean"] = opp_sog_mean
    # side/team-oriented features (spread: ticker team; total: mean/any)
    team_fat = np.where(is_spread, np.where(hm, fat_h, fat_a), fat_any)
    opp_fat = np.where(is_spread, np.where(hm, fat_a, fat_h), fat_any)
    out["team_fat"] = team_fat
    out["opp_fat"] = opp_fat
    out["team_prev_ge35"] = np.where(is_spread, np.where(hm, ge35_h, ge35_a), ge35_any)
    out["opp_prev_ge35"] = np.where(is_spread, np.where(hm, ge35_a, ge35_h), ge35_any)
    out["team_prev_le2"] = np.where(is_spread, np.where(hm, le2_h, le2_a), le2_any)
    out["opp_prev_le2"] = np.where(is_spread, np.where(hm, le2_a, le2_h), le2_any)
    out["team_prev_sa"] = np.where(is_spread, np.where(hm, sa_h, sa_a), 0.5 * (sa_h + sa_a))
    out["opp_prev_sa"] = np.where(is_spread, np.where(hm, sa_a, sa_h), 0.5 * (sa_h + sa_a))
    out["team_prev_sa3"] = np.where(is_spread, np.where(hm, sa3_h, sa3_a), sa3_mean)
    out["opp_prev_sa3"] = np.where(is_spread, np.where(hm, sa3_a, sa3_h), sa3_mean)
    out["team_prev_rest"] = np.where(is_spread, np.where(hm, rest_h, rest_a), rest_min)
    out["opp_prev_rest"] = np.where(is_spread, np.where(hm, rest_a, rest_h), rest_min)
    out["team_prev_sv"] = np.where(is_spread, np.where(hm, sv_h, sv_a), 0.5 * (sv_h + sv_a))
    out["opp_prev_sv"] = np.where(is_spread, np.where(hm, sv_a, sv_h), 0.5 * (sv_h + sv_a))
    out["team_prev_gsaa"] = np.where(is_spread, np.where(hm, gsaa_h, gsaa_a), 0.5 * (gsaa_h + gsaa_a))
    out["opp_prev_gsaa"] = np.where(is_spread, np.where(hm, gsaa_a, gsaa_h), 0.5 * (gsaa_h + gsaa_a))
    out["team_prev_fatigue_severity"] = np.where(is_spread, np.where(hm, sev_h, sev_a), 0.5 * (sev_h + sev_a))
    out["opp_prev_fatigue_severity"] = np.where(is_spread, np.where(hm, sev_a, sev_h), 0.5 * (sev_h + sev_a))
    out["team_highsa2"] = np.where(is_spread, np.where(hm, hs2_h, hs2_a), np.maximum(hs2_h, hs2_a))
    out["opp_highsa2"] = np.where(is_spread, np.where(hm, hs2_a, hs2_h), np.maximum(hs2_h, hs2_a))
    out["team_opp_hd_xgf"] = np.where(is_spread, np.where(hm, opp_hd_for_h, opp_hd_for_a), opp_hd_mean)
    out["opp_opp_hd_xgf"] = np.where(is_spread, np.where(hm, opp_hd_for_a, opp_hd_for_h), opp_hd_mean)
    out["team_opp_sog"] = np.where(is_spread, np.where(hm, opp_sog_h, opp_sog_a), opp_sog_mean)
    out["opp_opp_sog"] = np.where(is_spread, np.where(hm, opp_sog_a, opp_sog_h), opp_sog_mean)
    # creative t2735u interactions
    out["gw_fatigue_any_x_opp_hd"] = fat_any * opp_hd_mean
    out["gw_fatigue_any_x_opp_sog"] = fat_any * opp_sog_mean
    out["gw_fatigue_h_x_opp_hd_h"] = fat_h * opp_hd_for_h
    out["gw_fatigue_a_x_opp_hd_a"] = fat_a * opp_hd_for_a
    out["gw_team_fat_x_opp_hd"] = team_fat * out["team_opp_hd_xgf"]
    out["gw_prev_sa_x_shortrest"] = np.maximum(sa_h * le2_h, sa_a * le2_a)
    out["gw_workload3_x_rest_inv"] = sa3_mean * np.clip(3.0 - rest_min, 0.0, 3.0)
    out["gw_fatigue_x_pace"] = fat_any * pace / 120.0
    out["gw_fatigue_x_pp"] = fat_any * pp_match
    out["gw_sv_decay_x_fatigue"] = (sa3_mean - sa5_mean) * fat_any
    out["gw_sa_high3_x_shortrest"] = (cnt3_h + cnt3_a) * le2_any
    out["gw_fatigue_x_opp_pp"] = fat_any * opp_pp_mean
    # arm helper columns
    out["fatigue_any"] = fat_any
    out["highsa_any"] = ge35_any
    out["shortrest_any"] = le2_any
    for k, v in out.items():
        f[k] = pd.to_numeric(pd.Series(v, index=f.index), errors="coerce")
    return f


BASE_TOTAL = ["line_rel", "abs_line_rel", "pace", "shots_allowed", "total_sd"]
BASE_SPREAD = ["line_rel", "abs_line_rel", "pace", "shots_allowed", "margin_sd", "abs_margin_edge"]
TRIGGER_TOTAL = ["gw_fatigue_any", "gw_prev_ge35_any", "gw_prev_le2_any",
                 "gw_fatigue_both", "gw_fatigue_diff"]
TRIGGER_SPREAD = ["team_fat", "opp_fat", "team_prev_ge35", "opp_prev_ge35",
                  "team_prev_le2", "opp_prev_le2"]
WORKLOAD_TOTAL = ["gw_prev_sa_sum", "gw_prev_sa_diff", "gw_prev_sa3_sum", "gw_prev_sa5_sum",
                  "gw_prev_rest_min", "gw_prev_rest_diff", "gw_prev_sv_mean", "gw_prev_sv_diff",
                  "gw_prev_gsaa_sum", "gw_prev_gsaa_diff", "gw_prev_fatigue_severity_sum",
                  "gw_highsa2_any", "gw_high_sa_cnt3_sum", "opp_hd_xgf_mean",
                  "opp_hd_xgf_max", "opp_sog_mean"]
WORKLOAD_SPREAD = ["team_prev_sa", "opp_prev_sa", "team_prev_sa3", "opp_prev_sa3",
                   "team_prev_rest", "opp_prev_rest", "team_prev_sv", "opp_prev_sv",
                   "team_prev_gsaa", "opp_prev_gsaa", "team_prev_fatigue_severity",
                   "opp_prev_fatigue_severity", "team_highsa2", "opp_highsa2",
                   "team_opp_hd_xgf", "opp_opp_hd_xgf", "team_opp_sog", "opp_opp_sog"]
TEAM_FULL = ["total_mean", "shots_rate", "shot_vol", "pp_match", "ppg_for", "ppg_against",
             "pens_rate", "hits_pg", "blocks_pg", "b2b_any", "rest_diff", "early_any"]
CREATIVE = ["gw_fatigue_any_x_opp_hd", "gw_fatigue_any_x_opp_sog", "gw_fatigue_h_x_opp_hd_h",
            "gw_fatigue_a_x_opp_hd_a", "gw_team_fat_x_opp_hd", "gw_prev_sa_x_shortrest",
            "gw_workload3_x_rest_inv", "gw_fatigue_x_pace", "gw_fatigue_x_pp",
            "gw_sv_decay_x_fatigue", "gw_sa_high3_x_shortrest", "gw_fatigue_x_opp_pp"]


def dedupe(seq):
    return list(dict.fromkeys(seq))


MODEL_FEATS = {
    "total": {
        "v690_trigger": dedupe(BASE_TOTAL + TRIGGER_TOTAL),
        "v690_workload": dedupe(BASE_TOTAL + TRIGGER_TOTAL + WORKLOAD_TOTAL),
        "v690_full": dedupe(BASE_TOTAL + TRIGGER_TOTAL + WORKLOAD_TOTAL + TEAM_FULL + CREATIVE),
    },
    "spread": {
        "v690_trigger": dedupe(BASE_SPREAD + TRIGGER_SPREAD),
        "v690_workload": dedupe(BASE_SPREAD + TRIGGER_SPREAD + WORKLOAD_SPREAD),
        "v690_full": dedupe(BASE_SPREAD + TRIGGER_SPREAD + WORKLOAD_SPREAD + TEAM_FULL + CREATIVE),
    },
}


# ---------------------------------------------------------------------------
# L2-regularized logistic offset model (robust to NaN features)
# ---------------------------------------------------------------------------
def fit_offset_logit(Xtr, ytr, off_tr, lam=LAM_RIDGE):
    Xtr = np.asarray(Xtr, float)
    ytr = np.asarray(ytr, float)
    off_tr = np.asarray(off_tr, float)
    mu = np.nanmean(Xtr, axis=0)
    mu = np.where(np.isfinite(mu), mu, 0.0)
    sd = np.nanstd(Xtr, axis=0)
    sd = np.where(np.isfinite(sd) & (sd > 1e-9), sd, 1.0)
    Z = np.nan_to_num((Xtr - mu) / sd, nan=0.0, posinf=0.0, neginf=0.0)
    d = Z.shape[1] + 1
    w = np.zeros(d)
    for _ in range(30):
        eta = off_tr + w[0] + Z @ w[1:]
        p = expit(np.clip(eta, -30, 30))
        grad = np.empty(d)
        grad[0] = np.sum(p - ytr)
        grad[1:] = Z.T @ (p - ytr) + lam * w[1:]
        W = p * (1.0 - p)
        H = np.empty((d, d))
        H[0, 0] = W.sum() + 1e-6
        H[0, 1:] = Z.T @ W
        H[1:, 0] = H[0, 1:]
        H[1:, 1:] = Z.T @ (W[:, None] * Z) + lam * np.eye(d - 1) + 1e-6 * np.eye(d - 1)
        try:
            step = np.linalg.solve(H, grad)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, grad, rcond=None)[0]
        w_new = w - step
        if np.max(np.abs(step)) < 1e-7:
            w = w_new
            break
        w = w_new
    eta = off_tr + w[0] + Z @ w[1:]
    p = expit(np.clip(eta, -30, 30))
    ll = -np.mean(ytr * np.log(np.clip(p, 1e-9, 1 - 1e-9)) + (1 - ytr) * np.log(np.clip(1 - p, 1e-9, 1 - 1e-9)))
    return {"mu": mu, "sd": sd, "w": w, "feats": Xtr.shape[1], "train_ll": float(ll)}


def predict_offset_logit(model, X, off):
    X = np.asarray(X, float)
    Z = np.nan_to_num((X - model["mu"]) / model["sd"], nan=0.0, posinf=0.0, neginf=0.0)
    eta = np.asarray(off, float) + model["w"][0] + Z @ model["w"][1:]
    return expit(np.clip(eta, -30, 30))


# ---------------------------------------------------------------------------
# Ticker builders + side leg expansion
# ---------------------------------------------------------------------------
def make_hist_tickers(games, b1_pred, offset_cont=False):
    rows = []
    gcols = [c for c in games.columns if c not in ("date_dt",)]
    base = games[gcols].copy()
    for L in TOTAL_LINES:
        z = base.copy()
        z["market"] = "total"
        z["ticker"] = z["gid"].astype(str) + "|TOTAL|" + str(L)
        z["line"] = L
        z["main_line"] = z["close_tot"].astype(float)
        z["ticker_team"] = ""
        z["side_is_home"] = np.nan
        z["y_yes"] = (z["total"].to_numpy(float) > L).astype(float)
        if offset_cont:
            z["fair_b1_yes"] = np.clip(b1_pred[("total_cont", L)], 0.005, 0.995)
        else:
            z["fair_b1_yes"] = np.clip(b1_pred[("total", L)], 0.005, 0.995)
        rows.append(z)
    for L in SPREAD_LINES:
        for side, tag in [("home", "spread_home"), ("away", "spread_away")]:
            z = base.copy()
            z["market"] = "spread"
            z["line"] = L
            z["main_line"] = 1.5
            z["ticker_team"] = np.where(side == "home", z["team_h"], z["team_a"])
            z["side_is_home"] = 1.0 if side == "home" else 0.0
            z["ticker"] = z["gid"].astype(str) + "|SPREAD|" + side + "|" + str(L)
            z["y_yes"] = (np.where(side == "home", z["margin"], -z["margin"]) > L).astype(float)
            if offset_cont:
                z["fair_b1_yes"] = np.clip(b1_pred[(tag + "_cont", L)], 0.005, 0.995)
            else:
                z["fair_b1_yes"] = np.clip(b1_pred[(tag, L)], 0.005, 0.995)
            rows.append(z)
    out = pd.concat(rows, ignore_index=True)
    out = add_features(out)
    out["offset_logit"] = sp_logit(np.clip(out["fair_b1_yes"].to_numpy(float), 0.005, 0.995))
    return out


def make_f3_tickers(f3):
    out = f3.copy()
    out["main_line"] = out["main_line"].astype(float)
    out["ticker_team"] = out["ticker_team"].fillna("")
    out["side_is_home"] = pd.to_numeric(out["side_is_home"], errors="coerce")
    out["y_yes"] = pd.to_numeric(out["y_yes"], errors="coerce")
    out = add_features(out)
    out["offset_logit"] = sp_logit(np.clip(out["fair_b1_yes"].to_numpy(float), 0.005, 0.995))
    out["conf_ticker"] = out.get("conf_ticker", 0.0).fillna(0.0)
    return out


def fair_to_side_legs(df, model_cols=(), is_f3=False):
    rows = []
    for side_yes in [1, 0]:
        z = df.copy()
        z["side_yes"] = side_yes
        z["p_b1_side"] = np.where(side_yes == 1, z["fair_b1_yes"], 1.0 - z["fair_b1_yes"])
        z["y"] = np.where(side_yes == 1, z["y_yes"], 1.0 - z["y_yes"])
        for mc in model_cols:
            if mc in z.columns:
                z["p_" + mc] = np.where(side_yes == 1, z[mc], 1.0 - z[mc])
        if is_f3:
            z["ask"] = np.where(side_yes == 1, z["ya"], z["na"])
            z["band_val"] = z["ask"]
        else:
            z["band_val"] = z["p_b1_side"]
        rows.append(z)
    out = pd.concat(rows, ignore_index=True)
    out["band"] = None
    for nm, lo, hi in BANDS:
        m = (out["band_val"] >= lo) & (out["band_val"] < hi)
        out.loc[m, "band"] = nm
    out = out[out["band"].notna()].copy().reset_index(drop=True)
    return out


def add_arm_masks(legs, is_f3=False):
    d = legs.copy()
    d["arm_ALL"] = True
    d["arm_YES"] = d["side_yes"] == 1
    d["arm_NO"] = d["side_yes"] == 0
    d["arm_FATIGUE_ANY"] = pd.to_numeric(d.get("fatigue_any"), errors="coerce").fillna(0) >= 1
    d["arm_FATIGUE_TEAM"] = pd.to_numeric(d.get("team_fat"), errors="coerce").fillna(0) >= 1
    d["arm_HIGHSA_ANY"] = pd.to_numeric(d.get("highsa_any"), errors="coerce").fillna(0) >= 1
    d["arm_SHORTREST_ANY"] = pd.to_numeric(d.get("shortrest_any"), errors="coerce").fillna(0) >= 1
    if is_f3:
        d["arm_CONFIRMED_PRETIP"] = pd.to_numeric(d.get("conf_ticker"), errors="coerce").fillna(0) >= 1
    return d


# ---------------------------------------------------------------------------
# Historical study per fold
# ---------------------------------------------------------------------------
def eval_hist_cell_690(d, mask, band, arm, tag, fold, tests, formal=True):
    n = int(mask.sum())
    if n == 0:
        return {"n": 0, "note": "empty cell"}
    y = d["y"].to_numpy(float)[mask]
    p_b1 = np.clip(d["p_b1_side"].to_numpy(float)[mask], 0.005, 0.995)
    p_s = np.clip(d["p_" + tag].to_numpy(float)[mask], 0.005, 0.995)
    gid = d["gid"].astype(str).to_numpy()[mask]
    date = d["date"].astype(str).to_numpy()[mask]
    db = (p_b1 - y) ** 2 - (p_s - y) ** 2
    dl = (-(y * np.log(p_b1) + (1 - y) * np.log(1 - p_b1))
          + (y * np.log(p_s) + (1 - y) * np.log(1 - p_s)))
    bg = boot_mean(db, gid, B_BOOT, SEED + 1000 + n % 97, "gt0")
    bd = boot_mean(db, date, B_BOOT, SEED + 2000 + n % 97, "gt0")
    lg = boot_mean(dl, gid, B_BOOT, SEED + 3000 + n % 97, "gt0")
    ld = boot_mean(dl, date, B_BOOT, SEED + 4000 + n % 97, "gt0")
    rec = {
        "n": n, "n_games": int(pd.Series(gid).nunique()),
        "n_dates": int(pd.Series(date).nunique()),
        "hit": safe(y.mean()), "bust": safe(1 - y.mean()),
        "mean_b1": safe(p_b1.mean()), "mean_model": safe(p_s.mean()),
        "brier_b1": safe(((p_b1 - y) ** 2).mean()),
        "brier_model": safe(((p_s - y) ** 2).mean()),
        "logloss_b1": safe((-(y * np.log(p_b1) + (1 - y) * np.log(1 - p_b1))).mean()),
        "logloss_model": safe((-(y * np.log(p_s) + (1 - y) * np.log(1 - p_s))).mean()),
        "dBrier": safe(db.mean()), "dLogLoss": safe(dl.mean()),
        "dBrier_ci_gid": bg.get("ci95"), "dBrier_ci_date": bd.get("ci95"),
        "dLogLoss_ci_gid": lg.get("ci95"), "dLogLoss_ci_date": ld.get("ci95"),
        "p_dBrier_gid": safe(bg.get("p")), "p_dBrier_date": safe(bd.get("p")),
        "p_dLogLoss_gid": safe(lg.get("p")), "p_dLogLoss_date": safe(ld.get("p")),
        "n_yes": int((d["side_yes"].to_numpy()[mask] == 1).sum()),
        "n_no": int((d["side_yes"].to_numpy()[mask] == 0).sum()),
    }
    pref = f"{tag}|{fold}|{band}|{arm}"
    if formal and n >= 20:
        add_formal(tests, pref + "|dBrier", "FBQ690_HIST_DBRIER", fold, "dBrier",
                   float(db.mean()), bg.get("ci95"), bd.get("ci95"),
                   bg.get("p"), bd.get("p"), n, len(d),
                   {"band": band, "arm": arm, "model": tag,
                    "n_games": rec["n_games"], "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|dLogLoss", "FBQ690_HIST_DLL", fold, "dLogLoss",
                   float(dl.mean()), lg.get("ci95"), ld.get("ci95"),
                   lg.get("p"), ld.get("p"), n, len(d),
                   {"band": band, "arm": arm, "model": tag,
                    "n_games": rec["n_games"], "n_dates": rec["n_dates"]})
    return rec


def fit_predict_models_hist(tr_tick, te_tick):
    """Fit each model per market on train ticker rows; fill test ticker predictions."""
    for tag in MODELS:
        te_tick[tag] = np.nan
    coefs = {}
    for tag in MODELS:
        coefs[tag] = {}
        for market in ["total", "spread"]:
            feats = MODEL_FEATS[market][tag]
            trm = tr_tick[tr_tick["market"] == market].copy()
            if market == "total":
                trm = trm[(trm["fair_b1_yes"] >= 0.10) & (trm["fair_b1_yes"] <= 0.90)]
            else:
                trm = trm[(trm["fair_b1_yes"] >= 0.10) & (trm["fair_b1_yes"] <= 0.70)]
            modl = fit_offset_logit(trm[feats].to_numpy(float),
                                    trm["y_yes"].to_numpy(float),
                                    trm["offset_logit"].to_numpy(float), LAM_RIDGE)
            coefs[tag][market] = {
                "n_train_tickers": int(len(trm)), "n_feats": int(len(feats)),
                "train_ll": safe(modl["train_ll"]), "w0": safe(modl["w"][0], 6),
                "coef_top": sorted(
                    [{"feat": f, "coef": safe(c, 6)} for f, c in zip(feats, modl["w"][1:])],
                    key=lambda x: abs(x["coef"] or 0), reverse=True)[:12],
            }
            fm = te_tick["market"] == market
            p_yes = predict_offset_logit(modl, te_tick.loc[fm, feats].to_numpy(float),
                                         te_tick.loc[fm, "offset_logit"].to_numpy(float))
            te_tick.loc[fm, tag] = p_yes
    return te_tick, coefs


def eval_hist_models_690(hist, tests):
    out = {"data": {}, "folds": {}, "models": {}, "band_counts": {}, "b1_contrast": {}}
    for tag in MODELS:
        out["folds"][tag] = {}
        out["models"][tag] = {}
    try:
        _b1_all = fit_b1_market(hist)
        _hist_tick_all = make_hist_tickers(hist, b1_predict_games(_b1_all, hist))
        _sl_all = fair_to_side_legs(_hist_tick_all, model_cols=(), is_f3=False)
        for band, lo, hi in BANDS:
            sl = _sl_all[_sl_all["band"] == band]
            out["band_counts"][band] = {
                "n": int(len(sl)), "yes": int((sl["side_yes"] == 1).sum()),
                "no": int((sl["side_yes"] == 0).sum()),
                "n_games": int(sl["gid"].nunique()), "n_dates": int(sl["date"].nunique()),
                "by_market": {str(k): int(v) for k, v in sl["market"].value_counts().items()},
                "by_season": {str(k): int(v) for k, v in sl["season"].value_counts().items()},
            }
    except Exception as e:
        log(f"WARN hist band counts failed: {e}")
    for fold, fdef in FOLDS.items():
        train_g = hist[hist["season"].astype(str).isin(fdef["train"])].copy().reset_index(drop=True)
        test_g = hist[hist["season"].astype(str).isin(fdef["test"])].copy().reset_index(drop=True)
        out["folds"][fold] = {}
        out["data"][fold] = {
            "train_n_games": int(len(train_g)), "test_n_games": int(len(test_g)),
            "train_seasons": fdef["train"], "test_seasons": fdef["test"],
            "gid_overlap": int(len(set(train_g["gid"]) & set(test_g["gid"]))),
            "date_overlap": int(len(set(train_g["date"]) & set(test_g["date"]))),
        }
        mod = fit_b1_market(train_g)
        tr_pred = b1_predict_games(mod, train_g)
        te_pred = b1_predict_games(mod, test_g)
        tr_tick = make_hist_tickers(train_g, tr_pred)
        te_tick = make_hist_tickers(test_g, te_pred)
        te_tick_cont = make_hist_tickers(test_g, te_pred, offset_cont=True)
        te_tick, coefs = fit_predict_models_hist(tr_tick, te_tick)
        out["models"][fold] = {"b1": {
            "bt": [safe(x, 6) for x in mod["bt"]], "bm": [safe(x, 6) for x in mod["bm"]],
            "train_mean_total": safe(mod["train_mean_total"]),
            "train_mean_margin": safe(mod["train_mean_margin"]),
            "res_t_sd": safe(mod["res_t_sd"]), "res_m_sd": safe(mod["res_m_sd"]),
        }, **coefs}
        # B1 calibration on test games
        b1cal = {}
        for L in [2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 8.5, 9.5]:
            p = te_pred[("total", L)]
            yy = (test_g["total"].to_numpy(float) > L)
            b1cal[f"total_{L}"] = {"pred": safe(p.mean()), "actual": safe(yy.mean()),
                                   "brier": safe(((p - yy) ** 2).mean())}
        out["models"][fold]["b1"]["calibration"] = b1cal
        test_legs = fair_to_side_legs(te_tick, model_cols=MODELS, is_f3=False)
        test_legs = add_arm_masks(test_legs, is_f3=False)
        cont_map = te_tick_cont[["ticker", "fair_b1_yes"]].rename(
            columns={"fair_b1_yes": "fair_cont_yes"})
        cont_map["fair_cont_yes"] = np.clip(cont_map["fair_cont_yes"].astype(float), 0.005, 0.995)
        test_legs = test_legs.merge(cont_map, on="ticker", how="left")
        test_legs["p_cont_side"] = np.where(
            test_legs["side_yes"].to_numpy() == 1,
            test_legs["fair_cont_yes"].to_numpy(float),
            1.0 - test_legs["fair_cont_yes"].to_numpy(float))
        out["b1_contrast"][fold] = {}
        for band, _lo, _hi in BANDS:
            for market in ["total", "spread"]:
                sub = test_legs[(test_legs["band"] == band) & (test_legs["market"] == market)]
                if len(sub) == 0:
                    continue
                y = sub["y"].to_numpy(float)
                p_b1 = np.clip(sub["p_b1_side"].to_numpy(float), 0.005, 0.995)
                p_cont_side = np.clip(sub["p_cont_side"].to_numpy(float), 0.005, 0.995)
                out["b1_contrast"][fold][f"{band}__{market}"] = {
                    "n": int(len(sub)),
                    "brier_b1_market_close": safe(((p_b1 - y) ** 2).mean()),
                    "brier_b1_cont_gaussian": safe(((p_cont_side - y) ** 2).mean()),
                    "logloss_b1_market_close": safe((-(y * np.log(p_b1) + (1 - y) * np.log(1 - p_b1))).mean()),
                    "logloss_b1_cont_gaussian": safe((-(y * np.log(p_cont_side) + (1 - y) * np.log(1 - p_cont_side))).mean()),
                }
        fold_res = {}
        for band, _lo, _hi in BANDS:
            fold_res[band] = {}
            for market in ["total", "spread"]:
                bd = test_legs[(test_legs["band"] == band) & (test_legs["market"] == market)].copy()
                if len(bd) == 0:
                    fold_res[band][market] = {"_empty": True}
                    continue
                rec_m = {}
                for tag in MODELS:
                    rec_m[tag] = {}
                    for arm in ARMS:
                        mask = bd["arm_" + arm].to_numpy(bool)
                        rec_m[tag][arm] = eval_hist_cell_690(
                            bd, mask, f"{band}__{market}", arm, tag, fold, tests, formal=True)
                    rec_m[tag]["_band_n"] = int(len(bd))
                fold_res[band][market] = rec_m
                out["folds"][fold][f"{band}__{market}"] = rec_m
        log(f"hist {fold}: test tickers={len(te_tick):,} "
            f"legs35_70={int((test_legs['band']=='35_70').sum()):,} "
            f"legs75_89={int((test_legs['band']=='75_89').sum()):,} "
            f"fatigue_any_legs={int(test_legs['arm_FATIGUE_ANY'].sum()):,}")
    return out


# ---------------------------------------------------------------------------
# Creative t2735u univariate WF scan (total alt-OVER side, band 35-70)
# ---------------------------------------------------------------------------
def eval_creative_scan(hist, tests):
    log("running creative t2735u univariate WF scan...")
    rows = []
    for fold, fdef in FOLDS.items():
        train_g = hist[hist["season"].astype(str).isin(fdef["train"])].copy().reset_index(drop=True)
        test_g = hist[hist["season"].astype(str).isin(fdef["test"])].copy().reset_index(drop=True)
        mod = fit_b1_market(train_g)
        tr_tick = make_hist_tickers(train_g, b1_predict_games(mod, train_g))
        te_tick = make_hist_tickers(test_g, b1_predict_games(mod, test_g))
        trm = tr_tick[(tr_tick["market"] == "total")
                      & (tr_tick["fair_b1_yes"] >= 0.10)
                      & (tr_tick["fair_b1_yes"] <= 0.90)].copy()
        tem = te_tick[(te_tick["market"] == "total")
                      & (te_tick["fair_b1_yes"] >= 0.35)
                      & (te_tick["fair_b1_yes"] < 0.7000001)].copy()
        for feat in CREATIVE:
            if feat not in trm.columns or feat not in tem.columns:
                continue
            modl = fit_offset_logit(trm[[feat]].to_numpy(float),
                                    trm["y_yes"].to_numpy(float),
                                    trm["offset_logit"].to_numpy(float), LAM_RIDGE)
            p_s = np.clip(predict_offset_logit(modl, tem[[feat]].to_numpy(float),
                                               tem["offset_logit"].to_numpy(float)), 0.005, 0.995)
            y = tem["y_yes"].to_numpy(float)
            p_b1 = np.clip(tem["fair_b1_yes"].to_numpy(float), 0.005, 0.995)
            gid = tem["gid"].astype(str).to_numpy()
            date = tem["date"].astype(str).to_numpy()
            db = (p_b1 - y) ** 2 - (p_s - y) ** 2
            dl = (-(y * np.log(p_b1) + (1 - y) * np.log(1 - p_b1))
                  + (y * np.log(p_s) + (1 - y) * np.log(1 - p_s)))
            bg = boot_mean(db, gid, B_BOOT, SEED + 5100 + len(rows) % 131, "gt0")
            bd = boot_mean(db, date, B_BOOT, SEED + 5200 + len(rows) % 131, "gt0")
            lg = boot_mean(dl, gid, B_BOOT, SEED + 5300 + len(rows) % 131, "gt0")
            ld = boot_mean(dl, date, B_BOOT, SEED + 5400 + len(rows) % 131, "gt0")
            rec = {"feature": feat, "fold": fold, "n": int(len(tem)),
                   "n_games": int(pd.Series(gid).nunique()), "n_dates": int(pd.Series(date).nunique()),
                   "coef": safe(modl["w"][1], 6) if len(modl["w"]) > 1 else None,
                   "dBrier": safe(db.mean()), "dBrier_ci_gid": bg.get("ci95"),
                   "dBrier_ci_date": bd.get("ci95"), "p_dBrier_gid": safe(bg.get("p")),
                   "p_dBrier_date": safe(bd.get("p")),
                   "dLogLoss": safe(dl.mean()), "dLogLoss_ci_gid": lg.get("ci95"),
                   "dLogLoss_ci_date": ld.get("ci95"), "p_dLogLoss_gid": safe(lg.get("p")),
                   "p_dLogLoss_date": safe(ld.get("p"))}
            rows.append(rec)
            if len(tem) >= 20:
                add_formal(tests, f"CREAT|{feat}|{fold}|TOTAL_OVER|dBrier", "FBQ690_CREATIVE_WF", fold,
                           "dBrier", float(db.mean()), bg.get("ci95"), bd.get("ci95"),
                           bg.get("p"), bd.get("p"), len(tem), len(tem), {"feature": feat})
                add_formal(tests, f"CREAT|{feat}|{fold}|TOTAL_OVER|dLogLoss", "FBQ690_CREATIVE_WF", fold,
                           "dLogLoss", float(dl.mean()), lg.get("ci95"), ld.get("ci95"),
                           lg.get("p"), ld.get("p"), len(tem), len(tem), {"feature": feat})
    log(f"creative scan rows={len(rows)}")
    return rows


# ---------------------------------------------------------------------------
# F3 real Kalshi evaluation
# ---------------------------------------------------------------------------
def eval_f3_cell_690(d, mask, band_market, arm, tag, tests):
    n = int(mask.sum())
    if n == 0:
        return {"n": 0, "note": "empty cell"}
    y = d["y"].to_numpy(float)[mask]
    ask = np.clip(d["ask"].to_numpy(float)[mask], 0.01, 0.99)
    fair = np.clip(d["p_b1_side"].to_numpy(float)[mask], 0.005, 0.995)
    p_s = np.clip(d["p_" + tag].to_numpy(float)[mask], 0.005, 0.995)
    gid = d["gid"].astype(str).to_numpy()[mask]
    date = d["date"].astype(str).to_numpy()[mask]
    fee = fee_taker_ceil(ask)
    cost = ask + fee
    profit = y - cost
    rg = boot_ratio(profit, cost, gid, B_BOOT, SEED + 9100 + n % 97, "gt0")
    rd = boot_ratio(profit, cost, date, B_BOOT, SEED + 9200 + n % 97, "gt0")
    hg = boot_mean(y - fair, gid, B_BOOT, SEED + 9300 + n % 97, "gt0")
    hd = boot_mean(y - fair, date, B_BOOT, SEED + 9400 + n % 97, "gt0")
    ag = boot_mean(y - ask, gid, B_BOOT, SEED + 9500 + n % 97, "gt0")
    ad = boot_mean(y - ask, date, B_BOOT, SEED + 9600 + n % 97, "gt0")
    db = (fair - y) ** 2 - (p_s - y) ** 2
    dl = (-(y * np.log(fair) + (1 - y) * np.log(1 - fair))
          + (y * np.log(p_s) + (1 - y) * np.log(1 - p_s)))
    bg = boot_mean(db, gid, B_BOOT, SEED + 9700 + n % 97, "gt0")
    bd = boot_mean(db, date, B_BOOT, SEED + 9800 + n % 97, "gt0")
    lg = boot_mean(dl, gid, B_BOOT, SEED + 9900 + n % 97, "gt0")
    ld = boot_mean(dl, date, B_BOOT, SEED + 10000 + n % 97, "gt0")
    rec = {
        "n": n, "n_games": int(pd.Series(gid).nunique()),
        "n_dates": int(pd.Series(date).nunique()),
        "hit": safe(y.mean()), "bust": safe(1 - y.mean()),
        "mean_ask": safe(ask.mean()), "mean_fair_b1": safe(fair.mean()),
        "mean_model": safe(p_s.mean()),
        "hit_minus_ask": safe((y - ask).mean()),
        "hit_minus_ask_ci_gid": ag.get("ci95"), "hit_minus_ask_ci_date": ad.get("ci95"),
        "hit_minus_ask_p_gid": safe(ag.get("p")), "hit_minus_ask_p_date": safe(ad.get("p")),
        "hit_minus_b1": safe((y - fair).mean()),
        "hit_minus_b1_ci_gid": hg.get("ci95"), "hit_minus_b1_ci_date": hd.get("ci95"),
        "hit_minus_b1_p_gid": safe(hg.get("p")), "hit_minus_b1_p_date": safe(hd.get("p")),
        "taker_roi_ceil": safe(rg.get("roi")),
        "roi_ci_gid": rg.get("ci95"), "roi_ci_date": rd.get("ci95"),
        "p_le0_gid": safe(rg.get("p_le0")), "p_le0_date": safe(rd.get("p_le0")),
        "brier_b1": safe(((fair - y) ** 2).mean()),
        "brier_model": safe(((p_s - y) ** 2).mean()),
        "logloss_b1": safe((-(y * np.log(fair) + (1 - y) * np.log(1 - fair))).mean()),
        "logloss_model": safe((-(y * np.log(p_s) + (1 - y) * np.log(1 - p_s))).mean()),
        "dBrier": safe(db.mean()), "dBrier_ci_gid": bg.get("ci95"),
        "dBrier_ci_date": bd.get("ci95"), "p_dBrier_gid": safe(bg.get("p")),
        "p_dBrier_date": safe(bd.get("p")),
        "dLogLoss": safe(dl.mean()), "dLogLoss_ci_gid": lg.get("ci95"),
        "dLogLoss_ci_date": ld.get("ci95"), "p_dLogLoss_gid": safe(lg.get("p")),
        "p_dLogLoss_date": safe(ld.get("p")),
        "n_yes": int((d["side_yes"].to_numpy()[mask] == 1).sum()),
        "n_no": int((d["side_yes"].to_numpy()[mask] == 0).sum()),
    }
    pref = f"{tag}|F3|{band_market}|{arm}"
    if n >= 20:
        add_formal(tests, pref + "|taker_roi_ceil", "FBQ690_F3_TAKER_ROI", "F3",
                   "taker_roi_ceil", rg.get("roi"), rg.get("ci95"), rd.get("ci95"),
                   rg.get("p_le0"), rd.get("p_le0"), n, n,
                   {"band_market": band_market, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"], "n_games": rec["n_games"]})
        add_formal(tests, pref + "|hit_minus_ask", "FBQ690_F3_HIT_MINUS_ASK", "F3",
                   "hit_minus_ask", float((y - ask).mean()), ag.get("ci95"), ad.get("ci95"),
                   ag.get("p"), ad.get("p"), n, n,
                   {"band_market": band_market, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|hit_minus_b1", "FBQ690_F3_HIT_MINUS_B1", "F3",
                   "hit_minus_b1", float((y - fair).mean()), hg.get("ci95"), hd.get("ci95"),
                   hg.get("p"), hd.get("p"), n, n,
                   {"band_market": band_market, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|dBrier", "FBQ690_F3_DBRIER", "F3",
                   "dBrier", float(db.mean()), bg.get("ci95"), bd.get("ci95"),
                   bg.get("p"), bd.get("p"), n, n,
                   {"band_market": band_market, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|dLogLoss", "FBQ690_F3_DLL", "F3",
                   "dLogLoss", float(dl.mean()), lg.get("ci95"), ld.get("ci95"),
                   lg.get("p"), ld.get("p"), n, n,
                   {"band_market": band_market, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"]})
    return rec


def eval_f3_models_690(f3, hist, tests):
    out = {"data": {}, "bands": {}, "models": {}, "band_counts": {}}
    f3_band_base = add_features(f3)
    all_legs = fair_to_side_legs(f3_band_base, model_cols=(), is_f3=True)
    all_legs = add_arm_masks(all_legs, is_f3=True)
    for band, _lo, _hi in BANDS:
        sub = all_legs[all_legs["band"] == band]
        out["band_counts"][band] = {
            "n": int(len(sub)), "yes": int((sub["side_yes"] == 1).sum()),
            "no": int((sub["side_yes"] == 0).sum()),
            "n_games": int(sub["gid"].nunique()), "n_dates": int(sub["date"].nunique()),
            "by_market": {str(k): int(v) for k, v in sub["market"].value_counts().items()},
            "by_market_yes": {str(m): int(((sub["market"] == m) & (sub["side_yes"] == 1)).sum())
                              for m in ["total", "spread"]},
            "fatigue_any": int(sub["arm_FATIGUE_ANY"].sum()),
            "fatigue_team": int(sub["arm_FATIGUE_TEAM"].sum()),
            "highsa_any": int(sub["arm_HIGHSA_ANY"].sum()),
            "shortrest_any": int(sub["arm_SHORTREST_ANY"].sum()),
            "confirmed_pretip": int(sub["arm_CONFIRMED_PRETIP"].sum()),
        }
    mod = fit_b1_market(hist)
    hist_tick = make_hist_tickers(hist, b1_predict_games(mod, hist))
    f3_tick = make_f3_tickers(f3)
    # fit final models on all historical tickers per market
    for tag in MODELS:
        f3_tick[tag] = np.nan
        out["models"][tag] = {}
        for market in ["total", "spread"]:
            feats = MODEL_FEATS[market][tag]
            trm = hist_tick[hist_tick["market"] == market].copy()
            if market == "total":
                trm = trm[(trm["fair_b1_yes"] >= 0.10) & (trm["fair_b1_yes"] <= 0.90)]
            else:
                trm = trm[(trm["fair_b1_yes"] >= 0.10) & (trm["fair_b1_yes"] <= 0.70)]
            modl = fit_offset_logit(trm[feats].to_numpy(float),
                                    trm["y_yes"].to_numpy(float),
                                    trm["offset_logit"].to_numpy(float), LAM_RIDGE)
            out["models"][tag][market] = {
                "n_train_tickers": int(len(trm)), "n_feats": int(len(feats)),
                "train_ll": safe(modl["train_ll"]), "w0": safe(modl["w"][0], 6),
                "coef_top": sorted(
                    [{"feat": f, "coef": safe(c, 6)} for f, c in zip(feats, modl["w"][1:])],
                    key=lambda x: abs(x["coef"] or 0), reverse=True)[:12],
            }
            fm = f3_tick["market"] == market
            p_yes = predict_offset_logit(modl, f3_tick.loc[fm, feats].to_numpy(float),
                                         f3_tick.loc[fm, "offset_logit"].to_numpy(float))
            f3_tick.loc[fm, tag] = p_yes
    legs = fair_to_side_legs(f3_tick, model_cols=MODELS, is_f3=True)
    legs["ask"] = np.clip(legs["ask"].astype(float), 0.01, 0.99)
    legs["p_b1_side"] = np.clip(legs["p_b1_side"].astype(float), 0.005, 0.995)
    legs = add_arm_masks(legs, is_f3=True)
    out["legs_summary"] = {
        "n_legs": int(len(legs)), "n_tickers": int(f3_tick["ticker"].nunique()),
        "n_games": int(legs["gid"].nunique()), "n_dates": int(legs["date"].nunique()),
    }
    for band, _lo, _hi in BANDS:
        out["bands"][band] = {}
        for market in ["total", "spread"]:
            bd = legs[(legs["band"] == band) & (legs["market"] == market)].copy().reset_index(drop=True)
            if len(bd) == 0:
                out["bands"][band][market] = {"_empty": True}
                continue
            rec_m = {}
            for tag in MODELS:
                rec_m[tag] = {}
                for arm in F3_ARMS:
                    mask = bd["arm_" + arm].to_numpy(bool)
                    rec_m[tag][arm] = eval_f3_cell_690(
                        bd, mask, f"{band}__{market}", arm, tag, tests)
                rec_m[tag]["_band_n"] = int(len(bd))
                rec_m[tag]["_n_dates"] = int(bd["date"].nunique())
            out["bands"][band][market] = rec_m
    log(f"F3 study legs={len(legs):,} dates={legs['date'].nunique()} "
        f"35_70={int((legs['band']=='35_70').sum()):,} "
        f"75_89={int((legs['band']=='75_89').sum()):,} "
        f"fatigue_any={int(legs['arm_FATIGUE_ANY'].sum()):,}")
    return out, f3_tick, legs, mod


# ---------------------------------------------------------------------------
# Fill-conditional maker simulation (shadow_sim.parquet)
# ---------------------------------------------------------------------------
def _trim_maker(res):
    if not res:
        return None
    pt = res.get("point") or {}
    keep_pt = {k: safe(v) if isinstance(v, (int, float, np.number)) else v
               for k, v in pt.items() if k in ["n", "n_games", "n_dates", "fill_rate",
                                               "y_all", "y_fill", "adverse_vs_all",
                                               "adverse_vs_unfilled", "realized_minus_ask",
                                               "roi_uncond_ceil", "roi_fill_ceil",
                                               "roi_fill_fee0", "close_price"]}
    out = {"point": keep_pt}
    for ck in ["ci_gid", "ci_date"]:
        cc = res.get(ck) or {}
        if cc:
            out[ck] = {k: cc.get(k) for k in ["n_clusters", "fill_rate", "y_fill",
                                               "adverse_vs_all", "roi_fill_ceil"] if k in cc}
    return out


def run_maker_sim_690(f3_tick, legs):
    log("running maker_fill_simulator standardization on shadow_sim.parquet...")
    out = {"available": False, "source": "fbq404_work/shadow_sim.parquet"}
    try:
        sim = _load("maker_fill_simulator", MAKER_SIM)
        sdf = sim.standardize_shadow_cache(SHADOW_SIM_PATH)
    except Exception as e:
        out["error"] = str(e)
        return out
    sdf["series"] = sdf["series"].astype(str)
    sdf["ticker"] = sdf["ticker"].astype(str)
    sdf["side_l"] = sdf["side"].astype(str).str.lower()
    nhl = sdf[sdf["sport"].astype(str).str.upper() == "NHL"].copy()
    panel_keys = set(zip(legs["ticker"].astype(str), np.where(legs["side_yes"] == 1, "yes", "no")))
    overlap_rows = int(sum(1 for k in zip(nhl["ticker"], nhl["side_l"]) if k in panel_keys))
    out.update({
        "available": True,
        "n_rows_total": int(len(sdf)),
        "n_rows_nhl": int(len(nhl)),
        "nhl_series_counts": {str(k): int(v) for k, v in nhl["series"].value_counts().items()},
        "panel_tickers": int(f3_tick["ticker"].nunique()),
        "overlap_rows_nhl_panel": overlap_rows,
        "overlap_frac_nhl": safe(overlap_rows / max(len(nhl), 1)),
        "target_series": ["KXNHLTOTAL", "KXNHLSPREAD"],
        "maker_claim_allowed": bool(overlap_rows > 0),
        "note": ("shadow_sim.parquet contains no KXNHLTOTAL/KXNHLSPREAD rows; zero overlap "
                 "with the KXNHLTOTAL/KXNHLSPREAD panel. fill-conditional simulator executed "
                 "on available NHL shadow legs (KXNHLPTS, diagnostic only). No maker ROI/EDGE claim."),
    })
    try:
        if len(nhl) > 0:
            nhl["slate_date"] = nhl["slate_date"].astype(str)
            st_bid = sim.cell_stats(nhl, "L_bid", "fill_bid", B=B_BOOT, seed=SEED + 7001,
                                    include_date=True)
            st_1c = sim.cell_stats(nhl, "L_1c", "fill_1c", B=B_BOOT, seed=SEED + 7002,
                                   include_date=True)
            out["nhl_shadow_fill_conditional_diagnostic"] = {
                "bid": _trim_maker(st_bid), "bid1c": _trim_maker(st_1c),
                "n_dates": int(nhl["slate_date"].nunique()),
            }
    except Exception as e:
        out["diagnostic_error"] = str(e)
    log(f"maker sim: total={out.get('n_rows_total')} nhl={out.get('n_rows_nhl')} "
        f"overlap={overlap_rows} series={out.get('nhl_series_counts')}")
    return out


# ---------------------------------------------------------------------------
# Gates (strict dual baseline: B1_market_close AND Kalshi mid OOS on F1/F2)
# ---------------------------------------------------------------------------
def test_pass(t, require_dates=None):
    if t is None:
        return False
    if not t.get("est") or t.get("est") <= 0:
        return False
    cg = t.get("ci_gid") or [None, None]
    cd = t.get("ci_date") or [None, None]
    if cg[0] is None or cd[0] is None or cg[0] <= 0 or cd[0] <= 0:
        return False
    qg = t.get("q_bh_p_gid")
    qd = t.get("q_bh_p_date")
    if qg is None or qd is None or qg > 0.05 or qd > 0.05:
        return False
    if require_dates is not None:
        nd = (t.get("extra") or {}).get("n_dates")
        if nd is None or nd < require_dates:
            return False
    return True


def compute_gates_690(results, tests):
    by_id = {t["id"]: t for t in tests}
    deploy_candidates = []
    edge_candidates = []
    for t in tests:
        parts = t["id"].split("|")
        if len(parts) < 5:
            continue
        tag, fold, bm, arm, metric = parts[:5]
        if fold in ("F1", "F2") and metric in ("dBrier", "dLogLoss"):
            t1 = by_id.get(f"{tag}|F1|{bm}|{arm}|{metric}")
            t2 = by_id.get(f"{tag}|F2|{bm}|{arm}|{metric}")
            if test_pass(t1) and test_pass(t2) and (t1.get("n_a") or 0) >= 20 and (t2.get("n_a") or 0) >= 20:
                key = (tag, bm, arm, metric)
                if not any((h["model"], h["band_market"], h["arm"], h["metric"]) == key
                           for h in deploy_candidates):
                    deploy_candidates.append({
                        "model": tag, "band_market": bm, "arm": arm, "metric": metric,
                        "F1_est": t1["est"], "F2_est": t2["est"],
                        "F1_n": t1["n_a"], "F2_n": t2["n_a"],
                        "F1_q_bh_gid": t1.get("q_bh_p_gid"), "F2_q_bh_gid": t2.get("q_bh_p_gid"),
                    })
    for t in tests:
        parts = t["id"].split("|")
        if len(parts) < 5:
            continue
        tag, fold, bm, arm, metric = parts[:5]
        if fold != "F3" or metric not in ("dBrier", "dLogLoss"):
            continue
        hist_ok = any(
            test_pass(by_id.get(f"{tag}|F1|{bm}|{arm}|{m}")) and
            test_pass(by_id.get(f"{tag}|F2|{bm}|{arm}|{m}")) and
            (by_id.get(f"{tag}|F1|{bm}|{arm}|{m}", {}).get("n_a") or 0) >= 20 and
            (by_id.get(f"{tag}|F2|{bm}|{arm}|{m}", {}).get("n_a") or 0) >= 20
            for m in ("dBrier", "dLogLoss")
        )
        if not hist_ok:
            continue
        f3_taker = by_id.get(f"{tag}|F3|{bm}|{arm}|taker_roi_ceil")
        if test_pass(f3_taker, require_dates=15):
            edge_candidates.append({
                "model": tag, "band_market": bm, "arm": arm, "F3_route": "taker",
                "F3_est": f3_taker.get("est"), "F3_n": f3_taker.get("n_a"),
                "F3_n_dates": (f3_taker.get("extra") or {}).get("n_dates"),
            })
    f3_gate = bool((results.get("data_coverage", {}) or {}).get("f3_coverage_gate"))
    # Historical Kalshi mid does not exist locally (quote_time_log starts Dec-2026),
    # so the mandatory dual-baseline (B1_market_close AND Kalshi mid) on F1/F2
    # cannot be verified. No EDGE/DEPLOYABLE_FIX certification is permitted.
    hist_kalshi_mid_available = False
    dual_verified = bool(hist_kalshi_mid_available and f3_gate)
    certified = bool(dual_verified and len(edge_candidates) > 0)
    deploy_certified = bool(dual_verified and len(deploy_candidates) > 0)
    EDGE = certified
    DEPLOYABLE_FIX = deploy_certified
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    return {
        "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX, "verdict": verdict,
        "edge_hits_certified": [], "deployable_hits_certified": [],
        "edge_hits_candidate_unverified_dual": edge_candidates,
        "deployable_hits_candidate_unverified_dual": deploy_candidates,
        "hist_kalshi_mid_available": hist_kalshi_mid_available,
        "dual_baseline_verified": dual_verified,
        "f3_coverage_gate": f3_gate,
        "note": ("Strict gate requires beating BOTH B1_market_close AND Kalshi mid OOS on F1/F2 "
                 "(clustered 95% CI > 0, BH q<=0.05) AND positive net-of-fee F3 taker ROI "
                 "(15+ ET dates, clustered 95% CI > 0, BH q<=0.05). Historical Kalshi mid is "
                 "absent locally (quote_time_log starts Dec-2026); F1/F2 Kalshi-mid baseline is "
                 "unverifiable, so EDGE/DEPLOYABLE_FIX cannot be certified -> NO EDGE."),
    }


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute on primary F3 taker rows
# ---------------------------------------------------------------------------
def run_frozen_eval_690(legs, gates):
    log("running frozen_evaluator + blind_recompute on primary F3 taker rows...")
    fsum = dict(preds_rows=0, variant=None)
    blind_summary = None
    try:
        sub = None
        variant = None
        for band, market in [(PRIMARY_BAND, "all"), ("75_89", "all"),
                             (PRIMARY_BAND, "total"), (PRIMARY_BAND, "spread")]:
            mask = (legs["band"] == band) & legs["v690_full"].notna()
            if market != "all":
                mask &= (legs["market"] == market)
            if int(mask.sum()) >= 40:
                sub = legs[mask].copy()
                variant = f"FBQ690_F3_v690_full_{band}_{market.upper()}"
                break
        if sub is not None:
            sub = sub.copy()
            sub["ask"] = np.clip(sub["ask"], 0.01, 0.99)
            sub["p_v690_full"] = np.clip(sub["p_v690_full"], 0.005, 0.995)
            fsum["variant"] = variant
            pdf = pd.DataFrame({
                "outcome": sub["y"].astype(int).to_numpy(),
                "p_market": sub["ask"].to_numpy(float),
                "p_model": sub["p_v690_full"].to_numpy(float),
                "p_close": np.clip(sub["p_b1_side"].to_numpy(float), 0.005, 0.995),
                "date": sub["date"].astype(str).to_numpy(),
                "gid": sub["gid"].astype(str).to_numpy(),
                "split": "F3_OOS",
            })
            fsum["preds_rows"] = int(len(pdf))
            fsum["n_dates"] = int(sub["date"].nunique())
            pdf.to_csv(TMP_PREDS, index=False)
            cmd = ["python3", FROZEN_EVAL, "eval", "--preds", TMP_PREDS,
                   "--study-id", "FBQ690", "--variant-id", variant,
                   "--family", "fbq690_goalie_workload_fatigue", "--status", "discard",
                   "--liquidity", "taker", "--stake", "dollar", "--no-log", "--out", TMP_EVAL]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if os.path.exists(TMP_EVAL):
                raw = json.load(open(TMP_EVAL))
                met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
                keys = ["n", "n_priced", "hit_rate", "roi_pre_fee", "roi_post_fee",
                        "p_value_roi_post_fee_le0", "brier_model", "brier_market",
                        "brier_skill_vs_market", "log_loss"]
                fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
                claimed = {k: fsum["metrics"].get(k) for k in
                           ["n", "hit_rate", "roi_post_fee", "brier_model"]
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
                    blind_summary = {k: bj.get(k) for k in
                                     ["result", "tol", "n_recomputed", "split",
                                      "comparisons", "blocks", "notes"] if k in bj}
            else:
                fsum["error"] = (r.stderr or r.stdout)[-500:]
        else:
            fsum["error"] = "fewer than 40 primary rows"
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (TMP_PREDS, TMP_EVAL, TMP_CLAIM):
            try:
                os.remove(pth)
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp files deleted")
    return fsum, blind_summary


# ---------------------------------------------------------------------------
# Report + MASTER_FINDINGS
# ---------------------------------------------------------------------------
def write_report(res):
    L = []
    g = res["gates"]
    cov = res["data_coverage"]
    L.append("# FBQ-690 — NHL Goalie Workload Fatigue (>=35 SA prior start, <=2-day rest) -> Alt-Total OVER & Opp Team-Total/Spread YES")
    L.append("")
    L.append(f"Generated: {res['generated']}  |  Seed: {res['seed']}  |  B={res['bootstrap_B']}  |  "
             f"Verdict: **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']})")
    L.append("")
    L.append("Research only. Read-only derived parquet/pkl/json + existing modules; no bets/APIs/secrets/live wiring. "
             "CoS-064 guardrails: real-vig closing anchors only on F1/F2 (zero `translated_main_fair`); "
             "F3 real Kalshi asks (spread<=0.05, exact ceil taker fee, ET `slate_date`, DNP/scalar excluded); "
             "maker diagnostic via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (zero target overlap; no maker claim).")
    L.append("")
    L.append("## 1. Data & coverage")
    L.append("")
    L.append(f"- Historical F1/F2 anchor: **{cov['hist_games']:,}** real-vig closing games "
             f"({cov['hist_seasons']}); `translated_main_fair` rows used: **0**; "
             f"workload merge coverage={cov['hist_feature_coverage'].get('gw_merge_ok')}.")
    L.append(f"- F3 Dec-2026 real Kalshi tickers: **{cov['f3_tickers']:,}** tickers / "
             f"**{cov['f3_side_legs_band']:,}** band side legs / **{cov['f3_dates']}** ET dates "
             f"({cov['f3_date_min']}..{cov['f3_date_max']}) / **{cov['f3_games']}** games. "
             f"Global `quote_time_log` audit: {cov['global_f3_audit'].get('quote_time_log')}; "
             f"`results.jsonl` audit: {cov['global_f3_audit'].get('results_jsonl')}; "
             f"15+ ET-date / 23k+ leg coverage gate = **{cov['f3_coverage_gate']}**.")
    L.append(f"- F3 feature coverage: {json.dumps(_json_clean(cov.get('f3_feature_coverage')), default=str)}")
    L.append(f"- Settlement validation (box final scores incl. OT/SO vs Kalshi settled JSON): "
             f"{json.dumps(_json_clean(cov.get('settlement_validation')), default=str)}")
    L.append(f"- Strict pre-puck-drop CONFIRMED starter coverage: {cov['confirmed_pretip_summary']}")
    L.append("")
    L.append("### Pre-registered ask/fair bands — counts")
    L.append("")
    L.append("| Panel | Band | n | YES | NO | games | dates | total | spread | FATIGUE_ANY |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for panel_name, cnt in (("HIST", res["hist_band_counts"]), ("F3", res["f3_band_counts"])):
        for band, _lo, _hi in BANDS:
            c = cnt.get(band, {})
            bm = c.get("by_market", {})
            L.append(f"| {panel_name} | {band} | {c.get('n', 0):,} | {c.get('yes', 0):,} | "
                     f"{c.get('no', 0):,} | {c.get('n_games', 0):,} | {c.get('n_dates', 0)} | "
                     f"{bm.get('total', 0):,} | {bm.get('spread', 0):,} | {c.get('fatigue_any', 0):,} |")
    L.append("")
    L.append("## 2. Method")
    L.append("")
    L.append("- **Hypothesis:** A starting goalie who faced >=35 shots against in his previous start and returns on <=2 days rest has elevated goals-against risk; the candidate signal is `fatigue = prev_SA>=35 * prev_rest<=2`, interacted with opponent prior-season high-danger xGF/60 (Moneypuck) and opponent prior rolling shot volume.")
    L.append("- **B1_market_close (F1/F2):** real-vig closing total/over/ML anchors from `games_analysis.pkl`; "
             "market-anchored empirical residual distribution fit on train seasons only (OLS location on "
             "`close_tot` + `logit(close_p_over)` for total and `logit(close_p_ml)` + `close_tot` for margin; "
             "train empirical residual CDF for every alt line). `B1_cont` Gaussian strawman reported only as contrast.")
    L.append("- **B1_market_close (F3):** Kalshi de-vig mid fair probability (average of YES mid and 1-NO mid) "
             "with real asks for execution; band defined by real ask. Historical Kalshi mid does not exist locally, "
             "so the mandatory dual-baseline (B1_market_close AND Kalshi mid) on F1/F2 is unverifiable.")
    L.append("- **Features (strictly pre-tip causal):** goalie workload log from 2024-25..2026-27 cache and an identical "
             "2023-24 reconstruction from `team_games.pkl` (starter identity + shotsAgainst); strictly prior-start "
             "shotsAgainst, rest days, 2/3/5-start SA means, prior save%, GSAA, high-SA counts, fatigue severity; "
             "causal team rolling window-10 pace/shots/allowed/PP/margin/rest/schedule; prior-season Moneypuck team "
             "xGF/60 and high-danger xGF/60 (season S uses file S-1; 2023-24 lacks a 2022-23 file so F1 learns from "
             "in-season workload + rolling shot threat only); creative t2735u interactions (fatigue x opp HD xGF, "
             "fatigue x opp shot volume/PP/pace, workload3 x rest inverse, SV decay x fatigue, high-SA3 x short-rest).")
    L.append("- **Models:** L2-regularized logistic offset model on `logit(B1_fair)` (λ=50), fit separately "
             "per market on ticker-level YES alt-rungs in the band-relevant probability range; "
             "`v690_trigger` uses only exact fatigue-trigger terms + line controls; `v690_workload` adds full "
             "causal goalie workload/recovery + opponent threat; `v690_full` adds team rolling context + creative "
             "t2735u interactions. Expanding WF: F1 2023-24 -> 2024-25, F2 2023-24..2024-25 -> 2025-26, "
             "F3 2023-24..2025-26 -> Dec-2026 real Kalshi asks. Zero gid overlap.")
    L.append("- **Arms:** ALL, YES, NO, FATIGUE_ANY (either starter fatigued), FATIGUE_TEAM (spread ticker team; "
             "total=any), HIGHSA_ANY (either prior start >=35 SA), SHORTREST_ANY (either rest<=2), "
             "F3 CONFIRMED_PRETIP (total=both starters; spread=ticker team starter).")
    L.append("- **Formal tests:** paired gid- and ET-date-clustered bootstrap (B=2000) on dBrier/dLogLoss "
             "(hist + F3), F3 taker ROI (cost=ask+ceil fee), hit_minus_ask, hit_minus_b1; BH and Holm "
             "multiplicity across all formal cells; n>=20 per cell.")
    L.append("")
    L.append("## 3. Thesis descriptive (raw outcome vs fatigue trigger)")
    L.append("")
    L.append(f"- Historical games: `{json.dumps(_json_clean(res.get('thesis_descriptive', {}).get('hist')), default=str)}`")
    L.append(f"- F3 games: `{json.dumps(_json_clean(res.get('thesis_descriptive', {}).get('f3')), default=str)}`")
    L.append("")
    L.append("## 4. Historical OOS results (F1/F2) vs B1_market_close")
    L.append("")
    key_arms = ["ALL", "YES", "FATIGUE_ANY", "FATIGUE_TEAM"]
    for fold in ["F1", "F2"]:
        L.append(f"### {fold} ({res['hist_study']['data'][fold]['train_seasons']} -> {res['hist_study']['data'][fold]['test_seasons']})")
        L.append("")
        L.append("| Band/Market | Model | Arm | n | B1 Brier | Model Brier | dBrier | CI(gid) | dBrier CI(date) | dLogLoss | q_bh(gid) |")
        L.append("|---|---|---|---:|---:|---:|---:|---|---|---:|---:|")
        fr = res["hist_study"]["folds"].get(fold, {})
        printed = 0
        for key in sorted(fr.keys()):
            if "__" not in key:
                continue
            bm = fr[key]
            for tag in MODELS:
                if tag not in bm:
                    continue
                for arm in key_arms:
                    c = bm[tag].get(arm)
                    if not c or c.get("n", 0) < 20:
                        continue
                    tt = next((t for t in res["formal_tests"]
                               if t["id"] == f"{tag}|{fold}|{key}|{arm}|dBrier"), None)
                    L.append(f"| {key.replace('__','/')} | {tag} | {arm} | {c['n']:,} | "
                             f"{_fmt(c.get('brier_b1'), 4)} | {_fmt(c.get('brier_model'), 4)} | "
                             f"{_fmt(c.get('dBrier'), 5)} | {c.get('dBrier_ci_gid')} | "
                             f"{c.get('dBrier_ci_date')} | {_fmt(c.get('dLogLoss'), 5)} | "
                             f"{_fmt(tt.get('q_bh_p_gid') if tt else None, 4)} |")
                    printed += 1
                    if printed >= 80:
                        break
                if printed >= 80:
                    break
            if printed >= 80:
                break
        L.append("")
        L.append(f"- B1_cont Gaussian strawman contrast: `{json.dumps(_json_clean(res['hist_study']['b1_contrast'].get(fold)), default=str)[:900]}`")
        L.append("")
    L.append("## 5. Creative t2735u univariate WF scan (total alt-OVER 35-70 side)")
    L.append("")
    L.append("| Feature | Fold | n | coef | dBrier | CI(gid) | dLogLoss | q_bh(gid) |")
    L.append("|---|---|---:|---:|---:|---|---:|---:|")
    for rec in res.get("creative_scan", [])[:60]:
        L.append(f"| {rec['feature']} | {rec['fold']} | {rec['n']} | {_fmt(rec.get('coef'), 4)} | "
                 f"{_fmt(rec.get('dBrier'), 5)} | {rec.get('dBrier_ci_gid')} | "
                 f"{_fmt(rec.get('dLogLoss'), 5)} | NA |")
    L.append("")
    L.append("## 6. F3 Dec-2026 real Kalshi results (vs Kalshi mid + real asks)")
    L.append("")
    f3d = res["f3_study"].get("legs_summary", {})
    L.append(f"- F3 study legs={f3d.get('n_legs', 0):,} / tickers={f3d.get('n_tickers', 0):,} / "
             f"games={f3d.get('n_games', 0)} / dates={f3d.get('n_dates', 0)}")
    L.append("")
    L.append("| Band/Market | Model | Arm | n | dates | Kalshi mid Brier | Model Brier | dBrier | dBrier CI(gid) | dLogLoss | ROI(net ceil) | ROI CI(gid) | q_bh(gid) |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---|---:|")
    printed = 0
    for band, _lo, _hi in BANDS:
        for market in ["total", "spread"]:
            bd = res["f3_study"]["bands"].get(band, {}).get(market, {})
            if not bd or bd.get("_empty"):
                continue
            for tag in MODELS:
                if tag not in bd:
                    continue
                for arm in ["ALL", "YES", "FATIGUE_ANY", "FATIGUE_TEAM"]:
                    c = bd[tag].get(arm)
                    if not c or c.get("n", 0) < 20:
                        continue
                    tt = next((t for t in res["formal_tests"]
                               if t["id"] == f"{tag}|F3|{band}__{market}|{arm}|taker_roi_ceil"), None)
                    L.append(f"| {band}/{market} | {tag} | {arm} | {c['n']:,} | {c.get('n_dates')} | "
                             f"{_fmt(c.get('brier_b1'), 4)} | {_fmt(c.get('brier_model'), 4)} | "
                             f"{_fmt(c.get('dBrier'), 5)} | {c.get('dBrier_ci_gid')} | "
                             f"{_fmt(c.get('dLogLoss'), 5)} | {_fmt(c.get('taker_roi_ceil'), 4)} | "
                             f"{c.get('roi_ci_gid')} | {_fmt(tt.get('q_bh_p_gid') if tt else None, 4)} |")
                    printed += 1
                    if printed >= 80:
                        break
                if printed >= 80:
                    break
            if printed >= 80:
                break
        if printed >= 80:
            break
    L.append("")
    L.append("## 7. Maker fill-conditional diagnostic")
    L.append("")
    L.append(f"- `{json.dumps(_json_clean(res.get('maker_sim')), default=str)[:1600]}`")
    L.append("")
    L.append("## 8. Multiplicity, gates & verdict")
    L.append("")
    fs = res["formal_summary"]
    L.append(f"- Formal cells: **{fs['n_tests']}**; BH q<=0.05 (gid/date): **{fs['n_q_bh_gid_le05']}/{fs['n_q_bh_date_le05']}**; "
             f"Holm <=0.05 (gid/date): **{fs['n_holm_gid_le05']}/{fs['n_holm_date_le05']}**.")
    L.append(f"- Gates: EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}, verdict=**{g['verdict']}**; "
             f"hist_kalshi_mid_available={g['hist_kalshi_mid_available']}, "
             f"dual_baseline_verified={g['dual_baseline_verified']}; "
             f"certified edge_hits={len(g['edge_hits_certified'])}, deployable_hits={len(g['deployable_hits_certified'])}; "
             f"candidate (dual-baseline unverified) edge={len(g['edge_hits_candidate_unverified_dual'])}, "
             f"deploy={len(g['deployable_hits_candidate_unverified_dual'])}.")
    if g["edge_hits_candidate_unverified_dual"]:
        L.append(f"- Unverified-dual edge candidates: `{json.dumps(_json_clean(g['edge_hits_candidate_unverified_dual']), default=str)[:1200]}`")
    if g["deployable_hits_candidate_unverified_dual"]:
        L.append(f"- Unverified-dual deploy candidates: `{json.dumps(_json_clean(g['deployable_hits_candidate_unverified_dual']), default=str)[:1200]}`")
    L.append(f"- Gate note: {g['note']}")
    L.append("")
    L.append("## 9. Frozen evaluator + blind recompute")
    L.append("")
    L.append(f"- Primary row variant: `{res.get('frozen_evaluator', {}).get('variant')}` "
             f"({res.get('frozen_evaluator', {}).get('preds_rows')} rows, "
             f"{res.get('frozen_evaluator', {}).get('n_dates')} dates)")
    L.append(f"- frozen_evaluator: `{json.dumps(_json_clean(res.get('frozen_evaluator')), default=str)[:1000]}`")
    L.append(f"- blind_recompute: `{json.dumps(_json_clean(res.get('blind_recompute')), default=str)[:1000]}`")
    L.append("- Temp prediction CSV/JSON deleted after evaluation.")
    L.append("")
    L.append("## 10. Guardrail audit & limitations")
    L.append("")
    L.append("- Real-vig closing anchors only for F1/F2; `translated_main_fair` rows used = 0; no synthetic-ask ROI claim.")
    L.append("- F3 uses real Kalshi asks from quote_time_log + results.jsonl, ET `slate_date` from game_start_utc, "
             "spread<=0.05, exact ceil taker fees, DNP/scalar excluded, Nov 28-29 excluded; full 15+ ET dates / 23k+ legs gate checked.")
    L.append("- Maker diagnostic ran `maker_fill_simulator.py` standardization on `fbq404_work/shadow_sim.parquet`; "
             "zero KXNHLTOTAL/KXNHLSPREAD overlap; no maker ROI claim. Fill-conditional diagnostic on available NHL shadow legs is labeled diagnostic only.")
    L.append("- Read-only derived files only; SQLite not opened/written; no live wiring/bets/APIs/secrets/git push.")
    L.append("- Strict confirmed pre-tip limitation: only a subset of F3 dates have pre-tip confirmed starter snapshots "
             "(near_tip JSONs + Dec 9 DFO rankings); other dates use retrospective box-score starter identity (CTK) as documented, "
             "and the F3 CONFIRMED_PRETIP arm isolates strictly confirmed legs.")
    for lim in res.get("limitations", []):
        L.append(f"- {lim}")
    L.append("")
    L.append(f"- Script: `research/freebuff_runs/{OUT_STEM}.py`; metrics JSON: `{OUT_STEM}.json`; report: `{OUT_STEM}.md`.")
    with open(MD_PATH, "w") as fh:
        fh.write("\n".join(L))


def append_master(res):
    g = res["gates"]
    cov = res["data_coverage"]
    fs = res["formal_summary"]
    f3d = res["f3_band_counts"]
    lines = [
        "",
        "## FBQ-690 verified summary (2026-12-26)",
        f"1. **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); "
        f"NHL goalie workload fatigue (prior start >=35 SA & <=2-day rest) x opp high-danger xGF/60 -> "
        f"KXNHLTOTAL alt-OVER & KXNHLSPREAD team YES; formal cells={fs['n_tests']}, "
        f"BH q<=0.05 gid/date={fs['n_q_bh_gid_le05']}/{fs['n_q_bh_date_le05']}, "
        f"Holm gid/date={fs['n_holm_gid_le05']}/{fs['n_holm_date_le05']}; "
        f"hist Kalshi mid available={g['hist_kalshi_mid_available']} -> mandatory dual-baseline unverified; "
        f"edge candidates(unverified)={len(g['edge_hits_candidate_unverified_dual'])}.",
        f"2. **Coverage:** F1/F2 real-vig closing games={cov['hist_games']:,} "
        f"(translated_main_fair used=0); F3 tickers={cov['f3_tickers']:,}, band side legs={cov['f3_side_legs_band']:,}, "
        f"ET dates={cov['f3_dates']} ({cov['f3_date_min']}..{cov['f3_date_max']}), games={cov['f3_games']}; "
        f"global quote_time_log+results gate={cov['f3_coverage_gate']}; settlement validation total/spread="
        f"{cov['settlement_validation'].get('total', {}).get('rate')}/"
        f"{cov['settlement_validation'].get('spread', {}).get('rate')}; confirmed pretip team rows="
        f"{cov['confirmed_pretip_summary'].get('n_team_rows')} dates={cov['confirmed_pretip_summary'].get('dates')}.",
        f"3. **Results:** hist F1/F2 OOS vs B1_market_close computed for {len(MODELS)} models x arms/bands/markets; "
        f"F3 35_70c legs={f3d.get('35_70', {}).get('n', 0):,}, 75_89c legs={f3d.get('75_89', {}).get('n', 0):,}; "
        f"F3 real-ask net-of-fee ROI cells and creative t2735u WF scan stored in JSON/report; "
        f"maker shadow_sim target overlap={res.get('maker_sim', {}).get('overlap_rows_nhl_panel')} "
        f"(maker_claim_allowed={res.get('maker_sim', {}).get('maker_claim_allowed')}).",
        f"4. **Guardrails:** zero translated_main_fair/synthetic-ask rows; F1/F2 real-vig closing anchors; "
        f"F3 real asks spread<=0.05 exact ceil fees ET slate_date Nov 28-29 excluded; "
        f"maker_fill_simulator.py run on fbq404_work/shadow_sim.parquet (zero target overlap); "
        f"frozen_evaluator ROI={res.get('frozen_evaluator', {}).get('metrics', {}).get('roi_post_fee')}, "
        f"blind={res.get('blind_recompute', {}).get('result') if isinstance(res.get('blind_recompute'), dict) else None}; "
        f"temp preds deleted.",
        f"5. **Artifacts:** `research/freebuff_runs/{OUT_STEM}.py`, `{OUT_STEM}.json`, `{OUT_STEM}.md`, "
        f"this 5-line append; no SQLite writes/live wiring/API/secrets/bets/git push.",
    ]
    if os.path.exists(MASTER_PATH):
        try:
            txt = open(MASTER_PATH, encoding="utf-8", errors="ignore").read()
            if "## FBQ-690 verified summary" in txt:
                log("MASTER_FINDINGS already has FBQ-690 summary; skip duplicate append")
                return
        except Exception:
            pass
    with open(MASTER_PATH, "a") as fh:
        fh.write("\n".join(lines) + "\n")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def thesis_descriptive_hist(hist):
    d = hist.copy()
    d["fatigue_any"] = np.maximum(d["gw_fatigue_h"].fillna(0), d["gw_fatigue_a"].fillna(0))
    d["prev_ge35_any"] = np.maximum(d["gw_prev_ge35_h"].fillna(0), d["gw_prev_ge35_a"].fillna(0))
    d["prev_le2_any"] = np.maximum(d["gw_prev_le2_h"].fillna(0), d["gw_prev_le2_a"].fillna(0))
    out = {}
    for nm, m in [("fatigue_any", d["fatigue_any"] >= 1),
                  ("prev_ge35_any", d["prev_ge35_any"] >= 1),
                  ("prev_le2_any", d["prev_le2_any"] >= 1)]:
        z = d[m]
        out[nm] = {"n_games": int(len(z)), "mean_total": safe(z["total"].mean()),
                   "over_main_line_rate": safe((z["total"] > z["close_tot"]).mean()),
                   "mean_margin": safe(z["margin"].mean())}
    z0 = d[d["fatigue_any"] < 1]
    out["no_fatigue"] = {"n_games": int(len(z0)), "mean_total": safe(z0["total"].mean()),
                         "over_main_line_rate": safe((z0["total"] > z0["close_tot"]).mean())}
    return out


def thesis_descriptive_f3(f3_tick):
    t = f3_tick[f3_tick["market"] == "total"].copy()
    if len(t) == 0:
        return {}
    t["fatigue_any"] = pd.to_numeric(t.get("fatigue_any"), errors="coerce").fillna(0)
    t["over_main"] = (t["total_map"] > t["main_line"]).astype(float)
    out = {}
    for nm, m in [("fatigue_any", t["fatigue_any"] >= 1), ("no_fatigue", t["fatigue_any"] < 1)]:
        z = t[m]
        out[nm] = {"n_tickers": int(len(z)), "mean_total": safe(z["total_map"].mean()),
                   "over_main_rate": safe(z["over_main"].mean()),
                   "n_games": int(z["gid"].nunique())}
    return out


def main():
    log(f"FBQ-690 start seed={SEED} B={B_BOOT}")
    for pth in (JSON_PATH, MD_PATH):
        if os.path.exists(pth):
            rel = os.path.relpath(pth, ROOT)
            r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch", rel],
                               capture_output=True, text=True)
            if r.returncode == 0:
                raise RuntimeError(f"refusing to overwrite git-tracked report {pth}")
    wl = build_goalie_workload()
    hd_maps, prior = load_hd_prior()
    hist_games = build_hist_games(wl, hd_maps, prior)
    tb_f3 = build_f3_team_table()
    gm_f3 = build_f3_games(tb_f3, wl, hd_maps, prior)
    qdf, global_cov = build_f3_quote_panel()
    f3_panel, conf, feat_cov = build_f3_panel(qdf, gm_f3, wl)
    settlement_val = validate_settlement(f3_panel, gm_f3)
    tests = []
    hist_study = eval_hist_models_690(hist_games, tests)
    log(f"historical study done; formal tests so far={len(tests)}")
    creative_scan = eval_creative_scan(hist_games, tests)
    log(f"creative scan done; formal tests so far={len(tests)}")
    f3_study, f3_tick, f3_legs, b1_final = eval_f3_models_690(f3_panel, hist_games, tests)
    log(f"F3 study done; formal tests so far={len(tests)}")
    maker = run_maker_sim_690(f3_tick, f3_legs)
    apply_multiplicity(tests)
    formal_summary = {
        "n_tests": len(tests),
        "n_q_bh_gid_le05": int(sum(1 for t in tests if (t.get("q_bh_p_gid") or 1) <= 0.05)),
        "n_q_bh_date_le05": int(sum(1 for t in tests if (t.get("q_bh_p_date") or 1) <= 0.05)),
        "n_holm_gid_le05": int(sum(1 for t in tests if (t.get("p_holm_p_gid") or 1) <= 0.05)),
        "n_holm_date_le05": int(sum(1 for t in tests if (t.get("p_holm_p_date") or 1) <= 0.05)),
        "n_q_fam_gid_le05": int(sum(1 for t in tests if (t.get("q_fam_p_gid") or 1) <= 0.05)),
        "n_sig_any": int(sum(1 for t in tests if ((t.get("q_bh_p_gid") or 1) <= 0.05 or (t.get("q_bh_p_date") or 1) <= 0.05))),
    }
    hist_cov = {
        "gw_merge_ok": safe(float((hist_games["gw_prev_sa_h"].notna() & hist_games["gw_prev_sa_a"].notna()).mean())),
        "fatigue_any_share": safe(float(np.maximum(hist_games["gw_fatigue_h"].fillna(0),
                                                   hist_games["gw_fatigue_a"].fillna(0)).mean())),
        "prev_ge35_any_share": safe(float(np.maximum(hist_games["gw_prev_ge35_h"].fillna(0),
                                                     hist_games["gw_prev_ge35_a"].fillna(0)).mean())),
        "prev_le2_any_share": safe(float(np.maximum(hist_games["gw_prev_le2_h"].fillna(0),
                                                    hist_games["gw_prev_le2_a"].fillna(0)).mean())),
    }
    data_coverage = {
        "hist_games": int(len(hist_games)),
        "hist_seasons": sorted(hist_games["season"].astype(str).unique().tolist()),
        "translated_main_fair_rows_used": 0,
        "hist_feature_coverage": hist_cov,
        "f3_tickers": int(f3_tick["ticker"].nunique()),
        "f3_panel_tickers": int(len(f3_panel)),
        "f3_side_legs_band": int(len(f3_legs)),
        "f3_dates": int(f3_tick["date"].nunique()),
        "f3_date_min": str(f3_tick["date"].min()),
        "f3_date_max": str(f3_tick["date"].max()),
        "f3_games": int(f3_tick["gid"].nunique()),
        "f3_feature_coverage": feat_cov,
        "confirmed_pretip_summary": {k: conf.get(k) for k in
                                     ["n_team_rows", "n_games", "dates", "name_match_rate",
                                      "sources", "note"] if k in conf},
        "settlement_validation": settlement_val,
        "global_f3_audit": global_cov,
        "f3_coverage_gate": bool(global_cov.get("full_f3_coverage_gate")),
        "nov28_29_excluded": True,
        "f3_band_counts": f3_study.get("band_counts", {}),
    }
    results = {
        "study": "FBQ-690",
        "title": "NHL Goaltender Workload Fatigue (>=35 SA prior start, <=2-day rest) -> Alt-Total OVER & Opp Team-Total/Spread YES",
        "generated": datetime.now(ET).isoformat(timespec="seconds"),
        "seed": SEED,
        "bootstrap_B": B_BOOT,
        "data_coverage": data_coverage,
        "hist_band_counts": hist_study.get("band_counts", {}),
        "f3_band_counts": f3_study.get("band_counts", {}),
        "thesis_descriptive": {"hist": thesis_descriptive_hist(hist_games),
                               "f3": thesis_descriptive_f3(f3_tick)},
        "hist_study": hist_study,
        "creative_scan": creative_scan,
        "f3_study": f3_study,
        "b1_final_fit": {"bt": [safe(x, 6) for x in b1_final["bt"]],
                         "bm": [safe(x, 6) for x in b1_final["bm"]],
                         "res_t_sd": safe(b1_final["res_t_sd"]),
                         "res_m_sd": safe(b1_final["res_m_sd"])},
        "maker_sim": maker,
        "formal_summary": formal_summary,
        "formal_tests": tests,
        "guardrails": {
            "translated_main_fair_rows_used": 0,
            "realvig_f1_f2_anchor": "games_analysis.pkl close_tot/close_p_over/close_p_ml",
            "f3_real_asks": "quote_time_log KXNHLTOTAL/KXNHLSPREAD spread<=0.05 exact ceil taker fee",
            "f3_full_coverage_gate": data_coverage["f3_coverage_gate"],
            "et_slate_date_joins": True,
            "nov28_29_excluded": True,
            "maker_fill_simulator_run": True,
            "maker_claim": bool(maker.get("maker_claim_allowed")),
            "sqlite_opened": False,
            "live_wiring": False,
            "sgp_rfq_claims": False,
            "nth_root_smearing": False,
        },
        "limitations": [
            "Historical F1/F2 have no real Kalshi alt-rung asks/mid; only B1_market_close (real-vig closing totals/ML) is available, so the strict dual-baseline (B1_market_close AND Kalshi mid) cannot be verified and EDGE/DEPLOYABLE_FIX is never certified.",
            "Strict pre-tip confirmed starter coverage is limited to F3 dates Dec 9, 17, 18, 21, 22 (near_tip + DFO Dec 9); other F3 and all historical games use retrospective box-score starter identity (CTK). The F3 CONFIRMED_PRETIP arm isolates strictly confirmed legs.",
            "2023-24 goalie workload uses team_games.pkl goalie/goalie_sa reconstruction (no 2023-24 goalie_games JSON cache); mean goalie_sa and >=35 SA share are somewhat higher than 2024-26 cache, so F1 training sees a wider high-shot tail.",
            "Moneypuck prior-season opponent xGF/60 and high-danger xGF/60 are unavailable for 2023-24 (no 2022-23 file); F1 learns from causal in-season workload/rolling shot threat only and F2/F3 add prior-season HD xGF/60.",
            "F3 panel requires valid pregame quotes 5-240 min to tip with both sides and spread<=0.05; some dates/games lack qualifying snapshots; Kalshi has no standalone team-total series, so team-side YES is KXNHLSPREAD (wins by over 1.5/2.5) as the team-scoring/win-margin proxy.",
            "shadow_sim.parquet has zero KXNHLTOTAL/KXNHLSPREAD rows; maker adverse-selection cannot be evaluated for this panel and no maker claim is made (fill-conditional diagnostic on available NHL KXNHLPTS shadow legs is diagnostic only, <15 dates).",
            "2023-24 games_analysis.pkl curated close/score fields used as real-vig historical anchor; no translated_main_fair rows loaded. F3 KXNHLTOTAL/KXNHLSPREAD outcomes are box-resolved and validated against Kalshi settled JSON (results.jsonl has only KXNHLPTS).",
        ],
    }
    gates = compute_gates_690(results, tests)
    results["gates"] = gates
    frozen_sum, blind_sum = run_frozen_eval_690(f3_legs, gates)
    results["frozen_evaluator"] = frozen_sum
    results["blind_recompute"] = blind_sum
    json_clean = _json_clean(results)
    with open(JSON_PATH, "w") as fh:
        json.dump(json_clean, fh, indent=2, default=str)
    write_report(results)
    append_master(results)
    log(f"DONE verdict={gates['verdict']} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} "
        f"tests={formal_summary['n_tests']} qsig={formal_summary['n_sig_any']} "
        f"cand_edge={len(gates['edge_hits_candidate_unverified_dual'])} "
        f"cand_deploy={len(gates['deployable_hits_candidate_unverified_dual'])} "
        f"frozen_roi={frozen_sum.get('metrics', {}).get('roi_post_fee')}")
    print(json.dumps({"verdict": gates["verdict"], "EDGE": gates["EDGE"],
                      "DEPLOYABLE_FIX": gates["DEPLOYABLE_FIX"],
                      "formal": formal_summary,
                      "cand_edge": len(gates["edge_hits_candidate_unverified_dual"]),
                      "cand_deploy": len(gates["deployable_hits_candidate_unverified_dual"])}, default=str))


if __name__ == "__main__":
    main()
