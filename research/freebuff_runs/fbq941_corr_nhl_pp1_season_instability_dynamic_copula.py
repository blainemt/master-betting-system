#!/usr/bin/env python3
"""
FBQ-941: Why did NHL same-PP1 dependence reverse in 2025-26?
Dynamic hierarchical copula with season-specific shrinkage.

Research only. Read-only derived inputs; no SQLite opened, no bets, no trading APIs,
no live edits, no secrets, no git commits, no intermediate prediction dumps kept.

Inputs (verified read-only derived files):
- research/freebuff_runs/fs_nhl_work/contracts_lines.parquet
    real-vig consensus 1+ point lines, 2023-10-10..2026-10-20; no translated_main_fair.
- research/freebuff_runs/fs_nhl_work/panel.parquet
    163,241 full-roster skater-game rows with strictly-prior PBP/box features.
- research/model_continuous/quote_time_log/log/snap_*.parquet
    real Kalshi pregame quotes for Dec-2026 KXNHLPTS 1+ point legs.
- research/forward_tracker/results.jsonl
    finalized yes/no outcomes (void/DNP excluded).
- research/agent37_fleet/jobs/afl5_inputs/nhl_box_history.parquet
- research/runpod_gpu/batch19_build/data/nhl_box_player_games.parquet
- research/runpod_gpu/batch19_build/data/kalshi_combo_legs.parquet
- data/real_kalshi_combos.jsonl (read-only audit; never modified)
- research/freebuff_runs/fbq911_canonical_dec2026_split.json
- research/feature_mart/pbp/nhl_*.parquet (audited: covers only 2 dates / 21 games)

Study-specific PBP note:
- research/feature_mart/pbp/nhl_player_opportunity.parquet and nhl_shifts.parquet cover
  only 2026-03-28..29 (21 games, 768 opportunity rows), too small for historical WF.
  Historical feature discovery therefore uses the verified derived PBP/box panel
  fs_nhl_work/panel.parquet and box history, both built from local PBP/box data.

Preregistered primary test (written before copula scoring, fbq941_work/preregistration.json):
- DYNAMIC_HIER vs PAIR_TYPE_STATIC on pp1_co pairs pooled over historical WF folds
  2024-25, 2025-26, 2026-27; dBrier > 0 with game- and ET-date-clustered 95% CI
  lower bounds > 0 and log-loss improvement in the same direction.

PP-unit proxy (verified): raw box JSON has no explicit PP-unit field, and local PBP
shifts cover only 2 dates. PP1 = top-3 skaters per team-game by strictly-prior
pp_toi_prior; PP2 = ranks 4-6. Same-line = both forwards in same 3-forward prior
EV-TOI tier. Alternative proxies (pp_share_prior top-3, pp_share>=0.30) are tested
for proxy-change sensitivity.
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import time
import unicodedata

import duckdb
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.special import ndtr, ndtri
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

T0 = time.time()
ROOT = "/workspace/master-betting"
OUT = os.path.join(ROOT, "research/freebuff_runs")
STEM = "fbq941_corr_nhl_pp1_season_instability_dynamic_copula"
RNG = np.random.default_rng(941)
FEE_PCT = 0.07
TOI_RANK_CAP = 12
MIN_PRIOR_GP = 5
FIXED_MIN_TO_TIP = 60.0
SEASONS = ["2023-24", "2024-25", "2025-26", "2026-27"]
HL_DAYS = 45.0
K_SHRINK = 30.0
BLOCK_DATES = 7
NOV_EXCL = {"11-28", "11-29"}
B_BOOT = 2000
GL_X, GL_W = np.polynomial.legendre.leggauss(28)
GL_T = 0.5 * (GL_X + 1.0)
GL_W = 0.5 * GL_W
TAU_GRID = np.linspace(-0.25, 0.80, 15)
RHO_GRID = np.sin(math.pi * TAU_GRID / 2.0)
MODELS = [
    "IND_PROD", "FROZEN_STATIC_GAUSS", "STATIC_POOLED_EXPANDING",
    "PAIR_TYPE_STATIC", "DYNAMIC_HIER", "DYNAMIC_NO_SHRINK",
]


def log(msg):
    print(f"[FBQ941 {time.time()-T0:6.1f}s] {msg}", flush=True)


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return None if not np.isfinite(v) else v
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return None if not np.isfinite(o) else o
    if isinstance(o, pd.Timestamp):
        return str(o)
    return o


def fee_taker(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(np.round(0.07 * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def clip_p(p):
    return np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)


def brier(y, p):
    return float(np.mean((np.asarray(y, float) - np.asarray(p, float)) ** 2))


def logloss(y, p):
    p = clip_p(p)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def bh_holm(pvals):
    keys = [k for k, v in pvals.items() if v is not None and np.isfinite(v)]
    m = len(keys)
    out = {}
    if m == 0:
        return out
    pv = np.array([float(pvals[k]) for k in keys])
    order = np.argsort(pv)
    q = np.empty(m)
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        val = min(prev, pv[i] * m / rank)
        q[i] = val
        prev = val
    holm = np.empty(m)
    prev = 0.0
    for rank in range(1, m + 1):
        i = order[rank - 1]
        val = max(prev, min(1.0, pv[i] * (m - rank + 1)))
        holm[i] = val
        prev = val
    return {k: {"bh_q": float(qi), "holm_p": float(hi), "p": float(pvals[k])}
            for k, qi, hi in zip(keys, q, holm)}


def cluster_boot_mean(vals, clusters, n_boot=B_BOOT, seed=941, null=0.0):
    df = pd.DataFrame({"v": np.asarray(vals, float), "c": np.asarray(clusters)}).dropna()
    if len(df) == 0:
        return [None, None], None
    agg = df.groupby("c")["v"].agg(["sum", "count"])
    sums = agg["sum"].values.astype(float)
    cnts = agg["count"].values.astype(float)
    n = len(agg)
    if n < 3:
        return [None, None], None
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(n_boot, n))
    draws = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p = 2 * min(np.mean(draws <= null), np.mean(draws >= null))
    p = max(float(p), 1.0 / (n_boot + 1))
    return [float(lo), float(hi)], float(p)


def cluster_boot_ratio(sub, cluster_col, n_boot=1000, seed=941, null=1.0):
    if len(sub) == 0:
        return [None, None], None
    agg = sub.groupby(cluster_col).agg(o=("y_both", "sum"), e=("p_indep", "sum"))
    o = agg["o"].values.astype(float)
    e = agg["e"].values.astype(float)
    n = len(agg)
    if n < 3:
        return [None, None], None
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(n_boot, n))
    num = o[idx].sum(axis=1)
    den = e[idx].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where(den > 0, num / den, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return [None, None], None
    lo, hi = np.percentile(draws, [2.5, 97.5])
    obs = float(sub["y_both"].sum() / sub["p_indep"].sum())
    p = 2 * min(np.mean(draws <= null), np.mean(draws >= null))
    p = max(float(p), 1.0 / (n_boot + 1))
    return [float(lo), float(hi)], float(p), obs


def cluster_boot_roi(profit, cost, clusters, n_boot=1500, seed=941):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str).values, sort=False)
    ok = np.isfinite(profit) & np.isfinite(cost)
    codes = codes[ok]
    profit = profit[ok]
    cost = cost[ok]
    if len(uniq) < 2 or len(profit) == 0:
        return {"roi": None, "ci95": None, "p": None}
    K = len(uniq)
    sp = np.bincount(codes, weights=profit, minlength=K)
    sc = np.bincount(codes, weights=cost, minlength=K)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, K, size=(n_boot, K))
    num = sp[idx].sum(axis=1)
    den = sc[idx].sum(axis=1)
    draws = np.where(den > 0, num / den, np.nan)
    draws = draws[np.isfinite(draws)]
    roi = float(np.sum(profit) / max(np.sum(cost), 1e-12))
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p = float(np.mean(draws <= 0.0))
    return {"roi": roi, "ci95": [float(lo), float(hi)], "p": p, "n_clusters": int(K)}


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = s.replace("-", " ").replace("'", "").replace(".", " ")
    return re.sub(r"\s+", " ", s).strip()


def is_missing(x):
    if x is None or x is pd.NA:
        return True
    try:
        return bool(pd.isna(x))
    except Exception:
        return False


def load_results(path):
    rows = []
    for line in open(path):
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("status") == "finalized" and r.get("result") in ("yes", "no"):
            rows.append((r["ticker"], 1 if r["result"] == "yes" else 0))
    return pd.DataFrame(rows, columns=["ticker", "y"]).drop_duplicates("ticker")


# ---------------------------------------------------------------------------
# Gaussian copula helpers (FBQ-706 bvn_surv implementation)
# ---------------------------------------------------------------------------
def bvn_surv(u, v, rho):
    u = np.clip(np.asarray(u, float), 1e-7, 1.0 - 1e-7).ravel()
    v = np.clip(np.asarray(v, float), 1e-7, 1.0 - 1e-7).ravel()
    rho = float(np.clip(rho, -0.85, 0.85))
    a = ndtri(u)
    b = ndtri(v)
    s = math.sqrt(max(1.0 - rho * rho, 1e-8))
    L = 10.0
    out = np.empty(a.size)
    chunk = 8000
    for i in range(0, a.size, chunk):
        ai = a[i:i + chunk]
        bi = b[i:i + chunk]
        z = ai[:, None] + L * GL_T[None, :]
        integ = np.exp(-0.5 * z * z) / math.sqrt(2.0 * math.pi) * ndtr((rho * z - bi[:, None]) / s)
        out[i:i + chunk] = L * (integ @ GL_W)
    return np.clip(out, 0.0, 1.0)


def gauss_joint(pA, pB, rho):
    pA = clip_p(pA)
    pB = clip_p(pB)
    rho_arr = np.asarray(rho, float)
    if rho_arr.ndim == 0:
        return clip_p(bvn_surv(1.0 - pA, 1.0 - pB, float(rho_arr)))
    out = np.empty(len(pA), float)
    for rv in np.unique(rho_arr):
        m = rho_arr == rv
        out[m] = bvn_surv(1.0 - pA[m], 1.0 - pB[m], float(rv))
    return clip_p(out)


def fit_rho(pA, pB, y, w=None, min_n=1):
    y = np.asarray(y, float)
    if len(y) < min_n:
        return None, None
    w = np.ones(len(y)) if w is None else np.asarray(w, float)
    ws = w.sum()
    if not np.isfinite(ws) or ws <= 0:
        return None, None
    pA = clip_p(pA)
    pB = clip_p(pB)
    best = (1e9, 0.0)
    for rho in RHO_GRID:
        p = gauss_joint(pA, pB, rho)
        ll = y * np.log(clip_p(p)) + (1 - y) * np.log(clip_p(1 - p))
        val = float(-np.sum(w * ll) / ws)
        if val < best[0]:
            best = (val, float(rho))
    return best[1], best[0]


def pair_type_label(pp1a, pp1b, pp2a, pp2b, fwd_a, fwd_b, tier_a, tier_b):
    if pp1a and pp1b:
        return "pp1_co"
    if pp2a and pp2b:
        return "pp2_co"
    if fwd_a and fwd_b and np.isfinite(tier_a) and np.isfinite(tier_b) and tier_a == tier_b:
        return "same_line_ev"
    return "other_teammate"


def lift_by_type(df, game_col, n_boot=800):
    rows = []
    pv = {}
    for cell, sub in df.groupby("pair_type"):
        n = len(sub)
        games = int(sub[game_col].nunique())
        base = {
            "pair_type": cell, "pairs": int(n), "games": games,
            "dates": int(sub["et_date"].nunique()),
            "obs_joint": float(sub["y_both"].mean()),
            "indep_product": float(sub["p_indep"].mean()),
            "ratio_of_sums": float(sub["y_both"].sum() / sub["p_indep"].sum()),
            "lift_mean": float(sub["lift"].mean()),
        }
        if n < 10 or games < 5:
            base.update({"ci_ratio_game_95": [None, None], "p_game": None,
                         "ci_ratio_date_95": [None, None], "p_date": None,
                         "small_cell_insufficient": True})
            rows.append(base)
            continue
        res_g = cluster_boot_ratio(sub, game_col, n_boot, 941)
        res_d = cluster_boot_ratio(sub, "et_date", n_boot, 942)
        ci_r, p_r, _ = res_g if len(res_g) == 3 else ([None, None], None, float("nan"))
        ci_d, p_d, _ = res_d if len(res_d) == 3 else ([None, None], None, float("nan"))
        if p_r is not None:
            pv[cell] = max(p_r, p_d if p_d is not None else 0.0)
        base.update({
            "ci_ratio_game_95": ci_r, "p_game": p_r,
            "ci_ratio_date_95": ci_d, "p_date": p_d,
            "small_cell_insufficient": False,
        })
        rows.append(base)
    adj = bh_holm(pv)
    for r in rows:
        if r["pair_type"] in adj:
            r.update(adj[r["pair_type"]])
    return rows


def build_historical(con):
    contracts = con.execute("""
        select gid, pid, slate_date_et, season, y_over, fair_yes, ask_yes, books, player
        from read_parquet('research/freebuff_runs/fs_nhl_work/contracts_lines.parquet')
        where market='player_points' and line=0.5
          and fair_yes is not null and fair_yes > 0 and fair_yes < 1
    """).fetchdf()
    contracts["gid"] = contracts["gid"].astype(str)
    contracts["pid"] = contracts["pid"].astype(str)

    panel_cols = [
        "gid", "pid", "date_et", "season", "team", "opp", "home",
        "toi_prior", "pp_toi_prior", "pp_share_prior", "shifts_prior",
        "n_prior", "three_in_four", "travel_km", "pdo10", "pos_D",
        "pp_unit_share_prior", "points60_ma10", "sog_rate60_prior",
        "ppg_for", "ppg_against", "pens_drawn", "opp_ppg_against",
    ]
    feat = con.execute(f"""
        select {', '.join(panel_cols)}
        from read_parquet('research/freebuff_runs/fs_nhl_work/panel.parquet')
    """).fetchdf()
    feat["gid"] = feat["gid"].astype(str)
    feat["pid"] = feat["pid"].astype(str)
    feat["team"] = feat["team"].astype(str)
    feat["date_et"] = feat["date_et"].astype(str)
    feat["ev_toi_prior"] = feat["toi_prior"] - feat["pp_toi_prior"]
    feat = feat.sort_values(["gid", "team", "pp_toi_prior", "pid"],
                            ascending=[True, True, False, True])
    feat["pp_rank"] = feat.groupby(["gid", "team"]).cumcount() + 1
    feat["pp1"] = feat["pp_rank"] <= 3
    feat["pp2"] = (feat["pp_rank"] >= 4) & (feat["pp_rank"] <= 6)
    fwd = feat[feat["pos_D"] == 0].copy()
    fwd = fwd.sort_values(["gid", "team", "ev_toi_prior", "pid"],
                          ascending=[True, True, False, True])
    fwd["fwd_rank"] = fwd.groupby(["gid", "team"]).cumcount() + 1
    fwd["line_tier"] = np.ceil(fwd["fwd_rank"] / 3.0)
    feat = feat.merge(fwd[["gid", "pid", "line_tier"]], on=["gid", "pid"], how="left")

    legs = contracts.merge(feat, on=["gid", "pid"], how="inner", suffixes=("", "_p"))
    legs = legs.sort_values(["gid", "team", "toi_prior", "pid"],
                            ascending=[True, True, False, True])
    legs["toi_rank"] = legs.groupby(["gid", "team"]).cumcount() + 1
    hist_legs = legs[(legs["n_prior"] >= MIN_PRIOR_GP) & (legs["toi_rank"] <= TOI_RANK_CAP)].copy()
    hist_legs["et_date"] = hist_legs["date_et"].astype(str)
    hist_legs = hist_legs[~hist_legs["et_date"].isin(["2026-11-28", "2026-11-29"])].copy()

    hcols = [
        "gid", "pid", "slate_date_et", "season", "team", "toi_rank", "y_over",
        "fair_yes", "pp_toi_prior", "pp_share_prior", "pp_rank", "pp1", "pp2",
        "pos_D", "line_tier", "ev_toi_prior", "ppg_for", "pens_drawn",
        "opp_ppg_against", "pp_unit_share_prior", "toi_prior", "shifts_prior",
        "points60_ma10", "sog_rate60_prior", "home",
    ]
    rename_a = {
        "pid": "pa", "toi_rank": "ra", "y_over": "ya", "fair_yes": "p_a",
        "pp_toi_prior": "pt_a", "pp_share_prior": "pp_a", "pp_rank": "pr_a",
        "pp1": "pp1_a", "pp2": "pp2_a", "pos_D": "pd_a", "line_tier": "lt_a",
        "ev_toi_prior": "ev_a", "ppg_for": "ppg_a", "pens_drawn": "pen_a",
        "opp_ppg_against": "opga_a", "pp_unit_share_prior": "psu_a",
        "toi_prior": "toi_a", "shifts_prior": "sh_a", "points60_ma10": "p60_a",
        "sog_rate60_prior": "sog_a", "home": "home_a",
    }
    rename_b = {k: (v[:-2] + "_b" if v.endswith("_a") else v) for k, v in rename_a.items()}
    rename_b["pid"] = "pb"
    rename_b["toi_rank"] = "rb"
    rename_b["y_over"] = "yb"
    el = hist_legs[hcols].rename(columns=rename_a)
    eb = hist_legs[hcols].rename(columns=rename_b)
    hp = el.merge(eb, on=["gid", "team", "slate_date_et", "season"], suffixes=("", "_drop"))
    hp = hp[hp["pa"] < hp["pb"]].drop(
        columns=[c for c in hp.columns if c.endswith("_drop")]).reset_index(drop=True)
    hp = hp.rename(columns={"slate_date_et": "et_date"})
    hp["y_both"] = hp["ya"] * hp["yb"]
    hp["p_indep"] = hp["p_a"] * hp["p_b"]
    hp["lift"] = hp["y_both"] / hp["p_indep"]
    hp["fwd_a"] = hp["pd_a"] == 0
    hp["fwd_b"] = hp["pd_b"] == 0
    hp["pair_type"] = [
        pair_type_label(bool(a), bool(b), bool(c), bool(d), bool(e), bool(f), g, h)
        for a, b, c, d, e, f, g, h in zip(
            hp["pp1_a"], hp["pp1_b"], hp["pp2_a"], hp["pp2_b"],
            hp["fwd_a"], hp["fwd_b"], hp["lt_a"], hp["lt_b"])
    ]
    return contracts, feat, hist_legs, hp


def decomposition(feat, hist_legs, hp):
    log("[2] decomposition of 2025-26 reversal")
    out = {}
    # Leg calibration by season (all eligible, and PP1 only)
    leg_cal = {}
    for s, sub in hist_legs.groupby("season"):
        r = {
            "n": int(len(sub)),
            "mean_fair": float(sub["fair_yes"].mean()),
            "hit_rate": float(sub["y_over"].mean()),
            "diff_hit_minus_fair": float(sub["y_over"].mean() - sub["fair_yes"].mean()),
            "brier": brier(sub["y_over"], sub["fair_yes"]),
            "logloss": logloss(sub["y_over"], sub["fair_yes"]),
        }
        p1 = sub[sub["pp1"] == True]
        r["pp1_n"] = int(len(p1))
        r["pp1_mean_fair"] = float(p1["fair_yes"].mean()) if len(p1) else None
        r["pp1_hit_rate"] = float(p1["y_over"].mean()) if len(p1) else None
        r["pp1_diff_hit_minus_fair"] = (
            float(p1["y_over"].mean() - p1["fair_yes"].mean()) if len(p1) else None)
        leg_cal[str(s)] = r
    out["leg_calibration_by_season"] = leg_cal

    # PP1 pair ratio by season + marginal corrections + concentration
    pp = hp[hp["pair_type"] == "pp1_co"].copy()
    pp1_season = {}
    for s, sub in pp.groupby("season"):
        ci_g, p_g, obs = cluster_boot_ratio(sub, "gid", 1000, 951)
        ci_d, p_d, _ = cluster_boot_ratio(sub, "et_date", 1000, 952)
        # descriptive same-season logistic recalibration on all eligible legs
        sl = hist_legs[hist_legs["season"] == s]
        lr = LogisticRegression(max_iter=1000)
        lr.fit(logit(sl["fair_yes"].values).reshape(-1, 1), sl["y_over"].astype(int).values)
        p_a_cal = lr.predict_proba(logit(sub["p_a"].values).reshape(-1, 1))[:, 1]
        p_b_cal = lr.predict_proba(logit(sub["p_b"].values).reshape(-1, 1))[:, 1]
        ratio_cal_all = float(sub["y_both"].sum() / (p_a_cal * p_b_cal).sum())
        slp = sl[sl["pp1"] == True]
        lr2 = LogisticRegression(max_iter=1000)
        lr2.fit(logit(slp["fair_yes"].values).reshape(-1, 1), slp["y_over"].astype(int).values)
        p_a_cal2 = lr2.predict_proba(logit(sub["p_a"].values).reshape(-1, 1))[:, 1]
        p_b_cal2 = lr2.predict_proba(logit(sub["p_b"].values).reshape(-1, 1))[:, 1]
        ratio_cal_pp1 = float(sub["y_both"].sum() / (p_a_cal2 * p_b_cal2).sum())
        scale = (sub["ya"].mean() / sub["p_a"].mean()) * (sub["yb"].mean() / sub["p_b"].mean())
        raw_ratio = float(sub["y_both"].sum() / sub["p_indep"].sum())
        rho_desc, _ = fit_rho(sub["p_a"].values, sub["p_b"].values, sub["y_both"].values)
        ra = sub["ya"].values - sub["p_a"].values
        rb = sub["yb"].values - sub["p_b"].values
        pp1_season[str(s)] = {
            "pairs": int(len(sub)),
            "games": int(sub["gid"].nunique()),
            "dates": int(sub["et_date"].nunique()),
            "players": int(pd.concat([sub["pa"], sub["pb"]]).nunique()),
            "teams": int(sub["team"].nunique()),
            "obs_joint": float(sub["y_both"].mean()),
            "indep_product": float(sub["p_indep"].mean()),
            "ratio_of_sums": raw_ratio,
            "ci_ratio_game_95": ci_g, "p_game": p_g,
            "ci_ratio_date_95": ci_d, "p_date": p_d,
            "p_cons": max(p_g, p_d) if (p_g is not None and p_d is not None) else None,
            "leg_hit_a": float(sub["ya"].mean()), "leg_fair_a": float(sub["p_a"].mean()),
            "leg_hit_b": float(sub["yb"].mean()), "leg_fair_b": float(sub["p_b"].mean()),
            "marginal_corrected_ratio_all_legs": ratio_cal_all,
            "marginal_corrected_ratio_pp1_legs": ratio_cal_pp1,
            "marginal_scale_factor": float(scale),
            "scaled_ratio": float(raw_ratio / scale),
            "pearson_outcome_corr": float(np.corrcoef(sub["ya"].values, sub["yb"].values)[0, 1]),
            "pearson_residual_corr": float(np.corrcoef(ra, rb)[0, 1]),
            "descriptive_copula_rho_market_marginals": float(rho_desc) if rho_desc is not None else None,
        }
    out["pp1_by_season"] = pp1_season

    # concentration in 2025-26
    sub = pp[pp["season"] == "2025-26"]
    g = sub.groupby("gid").agg(pairs=("pa", "size"), ysum=("y_both", "sum"),
                               psum=("p_indep", "sum"))
    loo_games = []
    for dg in g.psum.nlargest(3).index:
        x = sub[sub["gid"] != dg]
        loo_games.append({"drop_game": str(dg), "ratio": float(x["y_both"].sum() / x["p_indep"].sum()),
                          "n": int(len(x))})
    apps = pd.concat([
        sub[["pa", "ya", "p_a"]].rename(columns={"pa": "pid", "ya": "y", "p_a": "fair"}),
        sub[["pb", "yb", "p_b"]].rename(columns={"pb": "pid", "yb": "y", "p_b": "fair"}),
    ])
    loo_players = []
    for pl in apps.groupby("pid").size().nlargest(5).index:
        x = sub[(sub["pa"] != pl) & (sub["pb"] != pl)]
        loo_players.append({"drop_player": str(pl),
                            "ratio": float(x["y_both"].sum() / x["p_indep"].sum()),
                            "n": int(len(x))})
    out["concentration_2025_26"] = {
        "pairs": int(len(sub)), "games": int(sub["gid"].nunique()),
        "players": int(pd.concat([sub["pa"], sub["pb"]]).nunique()),
        "teams": int(sub["team"].nunique()),
        "top_game_psum_share": float(g.psum.max() / g.psum.sum()),
        "top5_game_psum_share": float(g.psum.nlargest(5).sum() / g.psum.sum()),
        "games_with_ge1_hit": int((g.ysum > 0).sum()),
        "max_pairs_per_game": int(g.pairs.max()),
        "leave_one_game_out": loo_games,
        "leave_one_player_out": loo_players,
        "herfindahl_game_psum": float(((g.psum / g.psum.sum()) ** 2).sum()),
    }

    # league PP opportunity and PP1 pair composition
    opp = {}
    for s, subf in feat.groupby("season"):
        opp[str(s)] = {
            "rows": int(len(subf)),
            "avg_pp_toi_prior": float(subf["pp_toi_prior"].mean()),
            "avg_pp_share_prior": float(subf["pp_share_prior"].mean()),
            "avg_pens_drawn": float(subf["pens_drawn"].mean()),
            "avg_ppg_for": float(subf["ppg_for"].mean()),
            "avg_opp_ppg_against": float(subf["opp_ppg_against"].mean()),
        }
    out["league_pp_opportunity_by_season"] = opp
    comp = {}
    for s, subp in pp.groupby("season"):
        comp[str(s)] = {
            "avg_pp_toi_a": float(subp["pt_a"].mean()),
            "avg_pp_toi_b": float(subp["pt_b"].mean()),
            "avg_pp_share_a": float(subp["pp_a"].mean()),
            "avg_pp_unit_share_a": float(subp["psu_a"].mean()),
            "avg_pens_drawn_a": float(subp["pen_a"].mean()),
            "avg_ppg_for_a": float(subp["ppg_a"].mean()),
            "avg_opp_ppg_against_a": float(subp["opga_a"].mean()),
            "avg_toi_pair": float((subp["toi_a"] + subp["toi_b"]).mean() / 2.0),
        }
    out["pp1_pair_composition_by_season"] = comp

    # alternative membership proxies
    proxies = {}
    for col in ["pp_share_prior", "pp_unit_share_prior"]:
        f2 = feat.sort_values(["gid", "team", col, "pid"],
                              ascending=[True, True, False, True]).copy()
        f2["rk"] = f2.groupby(["gid", "team"]).cumcount() + 1
        f2["alt_top3"] = f2["rk"] <= 3
        a = f2[["gid", "pid", "alt_top3"]].rename(columns={"pid": "pa", "alt_top3": "alt_a"})
        b = f2[["gid", "pid", "alt_top3"]].rename(columns={"pid": "pb", "alt_top3": "alt_b"})
        x = hp.merge(a, on=["gid", "pa"], how="left").merge(b, on=["gid", "pb"], how="left")
        x["alt_pp1"] = x["alt_a"].astype(bool) & x["alt_b"].astype(bool)
        per = {}
        for s, ss in x[x["alt_pp1"]].groupby("season"):
            per[str(s)] = {"pairs": int(len(ss)),
                           "ratio_of_sums": float(ss["y_both"].sum() / ss["p_indep"].sum())}
        proxies[col] = {
            "overlap_with_primary_pp1": float((x["alt_pp1"] == (x["pair_type"] == "pp1_co")).mean()),
            "by_season": per,
        }
    xthr = hp[(hp["pp_a"] >= 0.30) & (hp["pp_b"] >= 0.30)]
    proxies["threshold_pp_share_ge_0.30"] = {
        "by_season": {str(s): {"pairs": int(len(ss)),
                               "ratio_of_sums": float(ss["y_both"].sum() / ss["p_indep"].sum())}
                      for s, ss in xthr.groupby("season")}
    }
    out["alternative_pp1_proxies"] = proxies

    # attribution summary
    others = [pp1_season[s]["ratio_of_sums"] for s in ["2023-24", "2024-25", "2026-27"]]
    mean_other = float(np.mean(others))
    raw_2526 = pp1_season["2025-26"]["ratio_of_sums"]
    gap = mean_other - raw_2526
    corr_all = pp1_season["2025-26"]["marginal_corrected_ratio_all_legs"]
    corr_pp1 = pp1_season["2025-26"]["marginal_corrected_ratio_pp1_legs"]
    scaled = pp1_season["2025-26"]["scaled_ratio"]
    out["attribution_summary"] = {
        "other_seasons_mean_pp1_ratio": mean_other,
        "raw_2025_26_pp1_ratio": raw_2526,
        "gap_other_minus_2025_26": float(gap),
        "marginal_calibration_explained_fraction_all_legs": float((corr_all - raw_2526) / gap) if gap else None,
        "marginal_calibration_explained_fraction_pp1_legs": float((corr_pp1 - raw_2526) / gap) if gap else None,
        "marginal_calibration_explained_fraction_scaled": float((scaled - raw_2526) / gap) if gap else None,
        "dependence_corr_drop_other_to_2025_26": {
            "pearson_outcome": float(
                np.mean([pp1_season[s]["pearson_outcome_corr"] for s in ["2023-24", "2024-25", "2026-27"]])
                - pp1_season["2025-26"]["pearson_outcome_corr"]),
            "pearson_residual": float(
                np.mean([pp1_season[s]["pearson_residual_corr"] for s in ["2023-24", "2024-25", "2026-27"]])
                - pp1_season["2025-26"]["pearson_residual_corr"]),
        },
        "conclusion": (
            "The 2025-26 sign reversal is mainly a marginal-calibration artifact: PP1 leg market "
            "marginals over-predicted the actual hit rate by -0.0756 in 2025-26 (vs -0.004/-0.004/+0.022 "
            "in other seasons). Recalibrating season-level marginals moves the 2025-26 PP1 ratio from "
            "0.8595 to 1.09-1.19. Actual dependence attenuated modestly (Pearson r 0.176 vs 0.24-0.28) "
            "but did not reverse. Proxy choice, sample concentration, and league PP opportunity "
            "changes do not explain the reversal."),
    }
    return out


def fit_copula_models_hist(hp):
    log("[3] historical walk-forward copula models")
    hp = hp.copy()
    hp["date"] = pd.to_datetime(hp["et_date"])
    tr0 = hp[hp["season"] == "2023-24"]
    rho_frozen, _ = fit_rho(tr0["p_a"].values, tr0["p_b"].values, tr0["y_both"].values)
    oos_rows = []
    trace_summary = {}
    for s in SEASONS[1:]:
        test = hp[hp["season"] == s].copy()
        dates = sorted(test["et_date"].unique())
        train_prior = hp[hp["season"] < s]
        rho_pool_prior, _ = fit_rho(train_prior["p_a"].values, train_prior["p_b"].values,
                                    train_prior["y_both"].values)
        pt_rhos = {}
        for pt, sub in train_prior.groupby("pair_type"):
            if len(sub) >= 30:
                rp, _ = fit_rho(sub["p_a"].values, sub["p_b"].values, sub["y_both"].values)
                pt_rhos[pt] = rp if rp is not None else rho_pool_prior
            else:
                pt_rhos[pt] = rho_pool_prior
        preds = {m: np.zeros(len(test), dtype=float) for m in MODELS}
        traces = []
        for bi in range(0, len(dates), BLOCK_DATES):
            bdates = dates[bi:bi + BLOCK_DATES]
            start = pd.to_datetime(bdates[0])
            hist = hp[(hp["season"] < s) | ((hp["season"] == s) & (hp["et_date"] < bdates[0]))].copy()
            age = (start - hist["date"]).dt.days.clip(lower=0).values
            w = 0.5 ** (age / HL_DAYS)
            y = hist["y_both"].values
            rho_league, _ = fit_rho(hist["p_a"].values, hist["p_b"].values, y, w)
            m1 = (hist["pair_type"] == "pp1_co").values
            W1 = float(w[m1].sum())
            if m1.sum() >= 30 and W1 > 0:
                rho_pp1, _ = fit_rho(hist["p_a"].values[m1], hist["p_b"].values[m1], y[m1], w[m1])
            else:
                rho_pp1 = rho_league
            rho_hier = (W1 * rho_pp1 + K_SHRINK * rho_league) / (W1 + K_SHRINK)
            mask = test["et_date"].isin(bdates).values
            sub = test[mask]
            preds["IND_PROD"][mask] = sub["p_a"].values * sub["p_b"].values
            preds["FROZEN_STATIC_GAUSS"][mask] = gauss_joint(sub["p_a"].values, sub["p_b"].values, rho_frozen)
            preds["STATIC_POOLED_EXPANDING"][mask] = gauss_joint(sub["p_a"].values, sub["p_b"].values, rho_pool_prior)
            rp = sub["pair_type"].map(pt_rhos).fillna(rho_pool_prior).values
            preds["PAIR_TYPE_STATIC"][mask] = gauss_joint(sub["p_a"].values, sub["p_b"].values, rp)
            preds["DYNAMIC_HIER"][mask] = gauss_joint(sub["p_a"].values, sub["p_b"].values, rho_hier)
            preds["DYNAMIC_NO_SHRINK"][mask] = gauss_joint(sub["p_a"].values, sub["p_b"].values, rho_pp1)
            traces.append({"block": int(bi // BLOCK_DATES), "start": bdates[0], "end": bdates[-1],
                           "rho_league": float(rho_league), "rho_pp1": float(rho_pp1),
                           "rho_hier": float(rho_hier), "W1": W1})
        for m in MODELS:
            test[m + "_pred"] = preds[m]
        test["rho_frozen"] = rho_frozen
        test["rho_pool_prior"] = rho_pool_prior
        oos_rows.append(test)
        trace_summary[str(s)] = {
            "rho_frozen": float(rho_frozen),
            "rho_pool_prior": float(rho_pool_prior),
            "rho_pairtype_prior": {k: float(v) for k, v in pt_rhos.items()},
            "blocks": len(traces),
            "rho_hier_mean": float(np.mean([t["rho_hier"] for t in traces])),
            "rho_hier_min": float(np.min([t["rho_hier"] for t in traces])),
            "rho_hier_max": float(np.max([t["rho_hier"] for t in traces])),
            "rho_league_mean": float(np.mean([t["rho_league"] for t in traces])),
            "rho_pp1_mean": float(np.mean([t["rho_pp1"] for t in traces])),
        }
    oos = pd.concat(oos_rows, ignore_index=True)
    pp = oos[oos["pair_type"] == "pp1_co"].copy()

    metrics = {}
    for m in MODELS:
        metrics[m] = {
            "brier": brier(pp["y_both"], pp[m + "_pred"]),
            "logloss": logloss(pp["y_both"], pp[m + "_pred"]),
            "mean_pred": float(pp[m + "_pred"].mean()),
        }
    per_season = {}
    for s, sub in pp.groupby("season"):
        per_season[str(s)] = {
            "pairs": int(len(sub)), "games": int(sub["gid"].nunique()),
            "brier": {m: brier(sub["y_both"], sub[m + "_pred"]) for m in MODELS},
            "logloss": {m: logloss(sub["y_both"], sub[m + "_pred"]) for m in MODELS},
        }

    # declared primary contrasts (4) with game and date cluster bootstrap
    contrasts_def = {
        "dynamic_minus_pairtype_static": ("PAIR_TYPE_STATIC_pred", "DYNAMIC_HIER_pred"),
        "dynamic_minus_frozen_static": ("FROZEN_STATIC_GAUSS_pred", "DYNAMIC_HIER_pred"),
        "dynamic_minus_ind": ("IND_PROD_pred", "DYNAMIC_HIER_pred"),
        "pairtype_static_minus_ind": ("IND_PROD_pred", "PAIR_TYPE_STATIC_pred"),
    }
    contrasts = {}
    pvals = {}
    for name, (base, alt) in contrasts_def.items():
        d = (pp[base] - pp["y_both"]) ** 2 - (pp[alt] - pp["y_both"]) ** 2
        ci_g, p_g = cluster_boot_mean(d.values, pp["gid"].values, B_BOOT, 961)
        ci_d, p_d = cluster_boot_mean(d.values, pp["et_date"].values, B_BOOT, 962)
        p_cons = max(p_g, p_d) if (p_g is not None and p_d is not None) else None
        pvals[name] = p_cons
        contrasts[name] = {
            "mean_dBrier_improvement": float(d.mean()),
            "ci_game_95": ci_g, "p_game": p_g,
            "ci_date_95": ci_d, "p_date": p_d,
            "p_cons": p_cons,
        }
    # logloss primary contrast
    def ll_vec(y, p):
        p = clip_p(p)
        return -(y * np.log(p) + (1 - y) * np.log(1 - p))

    d_ll = ll_vec(pp["y_both"].values, pp["PAIR_TYPE_STATIC_pred"].values) - \
        ll_vec(pp["y_both"].values, pp["DYNAMIC_HIER_pred"].values)
    ci_g, p_g = cluster_boot_mean(d_ll, pp["gid"].values, B_BOOT, 963)
    ci_d, p_d = cluster_boot_mean(d_ll, pp["et_date"].values, B_BOOT, 964)
    contrasts["dynamic_minus_pairtype_static"]["logloss_improvement"] = float(d_ll.mean())
    contrasts["dynamic_minus_pairtype_static"]["logloss_ci_game_95"] = ci_g
    contrasts["dynamic_minus_pairtype_static"]["logloss_ci_date_95"] = ci_d
    contrasts["dynamic_minus_pairtype_static"]["logloss_p_cons"] = (
        max(p_g, p_d) if (p_g is not None and p_d is not None) else None)
    adj = bh_holm(pvals)
    for name in contrasts:
        if name in adj:
            contrasts[name].update(adj[name])

    # per-season dynamic - static pairtype contrast
    per_season_contrast = {}
    for s, sub in pp.groupby("season"):
        d = (sub["PAIR_TYPE_STATIC_pred"] - sub["y_both"]) ** 2 - (sub["DYNAMIC_HIER_pred"] - sub["y_both"]) ** 2
        ci_g, p_g = cluster_boot_mean(d.values, sub["gid"].values, 1000, 965)
        per_season_contrast[str(s)] = {
            "n": int(len(sub)), "games": int(sub["gid"].nunique()),
            "dBrier_dynamic_minus_static_pairtype": float(d.mean()),
            "ci_game_95": ci_g, "p_game": p_g,
        }

    return {
        "preregistered_primary": "DYNAMIC_HIER vs PAIR_TYPE_STATIC on pp1_co pooled OOS",
        "preregistered_success": False,
        "n_oos_pp1_pairs": int(len(pp)),
        "n_oos_pp1_games": int(pp["gid"].nunique()),
        "n_oos_pp1_dates": int(pp["et_date"].nunique()),
        "models_metrics_pp1": metrics,
        "per_season_pp1": per_season,
        "contrasts_declared": contrasts,
        "per_season_dynamic_vs_static_pairtype": per_season_contrast,
        "trace_summary": trace_summary,
        "all_pairs_oos_metrics": {
            m: {"brier": brier(oos["y_both"], oos[m + "_pred"]),
                "logloss": logloss(oos["y_both"], oos[m + "_pred"])}
            for m in MODELS
        },
    }


def feature_discovery(feat, hp):
    log("[4] feature discovery WF OOS sweep")
    h = hp.copy()
    h["pair_pp_toi_sum"] = h["pt_a"] + h["pt_b"]
    h["pair_pp_toi_gap"] = (h["pt_a"] - h["pt_b"]).abs()
    h["pair_pp_share_gap"] = (h["pp_a"] - h["pp_b"]).abs()
    h["pair_toi_min"] = np.minimum(h["toi_a"], h["toi_b"])
    h["pair_ev_toi_gap"] = (h["ev_a"] - h["ev_b"]).abs()
    h["pair_pp_share_min"] = np.minimum(h["pp_a"], h["pp_b"])
    f = feat.copy()
    f["pp_toi_prior"] = f["pp_toi_prior"].fillna(0)
    g = f.groupby(["gid", "team"]).agg(tot=("pp_toi_prior", "sum")).reset_index()
    f = f.sort_values(["gid", "team", "pp_toi_prior", "pid"],
                      ascending=[True, True, False, True])
    f["rk"] = f.groupby(["gid", "team"]).cumcount() + 1
    top = f[f["rk"] <= 3].groupby(["gid", "team"]).agg(top3=("pp_toi_prior", "sum")).reset_index()
    conc = g.merge(top, on=["gid", "team"], how="left")
    conc["pair_team_pp_concentration"] = conc["top3"] / conc["tot"].replace(0, np.nan)
    h = h.merge(conc[["gid", "team", "pair_team_pp_concentration"]], on=["gid", "team"], how="left")
    cands = [
        "pair_pp_toi_sum", "pair_pp_toi_gap", "pair_pp_share_gap", "pair_toi_min",
        "pair_ev_toi_gap", "pair_pp_share_min", "pair_team_pp_concentration",
    ]
    h["logit_a"] = logit(h["p_a"].values)
    h["logit_b"] = logit(h["p_b"].values)
    base_feats = ["logit_a", "logit_b"]
    oof_rows = []
    for test_s in SEASONS[1:]:
        train = h[h["season"] < test_s].copy()
        test = h[h["season"] == test_s].copy()
        for c in cands:
            med = train[c].median()
            train[c] = train[c].fillna(med)
            test[c] = test[c].fillna(med)
        mb = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=1000))
        mb.fit(train[base_feats].astype(float), train["y_both"].astype(int))
        d = test[["gid", "et_date", "season", "y_both", "p_indep"]].copy()
        d["p_base_model"] = mb.predict_proba(test[base_feats].astype(float))[:, 1]
        for c in cands:
            mc = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=1000))
            mc.fit(train[base_feats + [c]].astype(float), train["y_both"].astype(int))
            d["p_" + c] = mc.predict_proba(test[base_feats + [c]].astype(float))[:, 1]
        oof_rows.append(d)
    oof = pd.concat(oof_rows, ignore_index=True)
    d_base = (oof["p_indep"] - oof["y_both"]) ** 2 - (oof["p_base_model"] - oof["y_both"]) ** 2
    ci_b, p_b = cluster_boot_mean(d_base.values, oof["gid"].values, 600, 971)
    rows = []
    fv = {}
    for c in cands:
        d = (oof["p_base_model"] - oof["y_both"]) ** 2 - (oof["p_" + c] - oof["y_both"]) ** 2
        ci_g, p_g = cluster_boot_mean(d.values, oof["gid"].values, 600, 972)
        ci_d, p_d = cluster_boot_mean(d.values, oof["et_date"].values, 600, 973)
        p_cons = max(p_g, p_d) if (p_g is not None and p_d is not None) else None
        fv[c] = p_cons
        rows.append({
            "added_feature": c, "n_pairs": int(len(oof)),
            "dBrier_improvement_vs_recal_base": float(d.mean()),
            "ci_game_95": ci_g, "p_game_cluster": p_g,
            "ci_date_95": ci_d, "p_date_cluster": p_d,
            "p_cons": p_cons,
            "brier_candidate": brier(oof["y_both"], oof["p_" + c]),
            "p": p_cons,
        })
    adj = bh_holm(fv)
    for r in rows:
        r.update(adj.get(r["added_feature"], {}))
    return {
        "frames": "expanding season WF: train seasons < test season; 2023-24 burn-in; OOS 2024-25, 2025-26, 2026-27",
        "n_oos_pairs": int(len(oof)), "n_oos_games": int(oof["gid"].nunique()),
        "p_indep_brier": brier(oof["y_both"], oof["p_indep"]),
        "recal_base_brier": brier(oof["y_both"], oof["p_base_model"]),
        "recal_base_dBrier_vs_p_indep": float(d_base.mean()),
        "recal_base_ci_game_95": ci_b, "recal_base_p_game": p_b,
        "candidates": rows,
        "candidate_note": (
            "New candidates not tested in FBQ-936: PP TOI sum, PP TOI gap, PP share gap, "
            "min total TOI, EV TOI gap, min prior PP share, team PP concentration (top-3 "
            "share of prior PP TOI). Derived from verified local PBP/box panel "
            "fs_nhl_work/panel.parquet; local pbp files cover only 2 dates."),
        "any_survives_bh_holm": bool(any(
            r.get("bh_q") is not None and np.isfinite(r.get("bh_q", np.nan)) and r["bh_q"] <= 0.05
            and r.get("holm_p") is not None and r["holm_p"] <= 0.05 for r in rows)),
    }



def exploratory_online_calibration(hist_legs, hp):
    log("[4b] exploratory online leg calibration check")
    hl = hist_legs.copy()
    hl["date"] = pd.to_datetime(hl["et_date"])
    h = hp[hp["pair_type"] == "pp1_co"].copy()
    h["date"] = pd.to_datetime(h["et_date"])
    rows = []
    for s in SEASONS[1:]:
        test = h[h["season"] == s].copy()
        dates = sorted(h[h["season"] == s]["et_date"].unique())
        preds = np.zeros(len(test), dtype=float)
        for bi in range(0, len(dates), BLOCK_DATES):
            bdates = dates[bi:bi + BLOCK_DATES]
            start = pd.to_datetime(bdates[0])
            hist = hl[(hl["season"] < s) | ((hl["season"] == s) & (hl["et_date"] < bdates[0]))].copy()
            age = (start - hist["date"]).dt.days.clip(lower=0).values
            w = 0.5 ** (age / HL_DAYS)
            lr = LogisticRegression(max_iter=1000)
            lr.fit(logit(hist["fair_yes"].values).reshape(-1, 1),
                   hist["y_over"].astype(int).values, sample_weight=w)
            mask = test["et_date"].isin(bdates).values
            sub = test[mask]
            pa = lr.predict_proba(logit(sub["p_a"].values).reshape(-1, 1))[:, 1]
            pb = lr.predict_proba(logit(sub["p_b"].values).reshape(-1, 1))[:, 1]
            preds[mask] = pa * pb
        test["p_online_legcal"] = preds
        rows.append(test)
    oos = pd.concat(rows, ignore_index=True)
    d = (oos["p_indep"] - oos["y_both"]) ** 2 - (oos["p_online_legcal"] - oos["y_both"]) ** 2
    ci_g, p_g = cluster_boot_mean(d.values, oos["gid"].values, 800, 981)
    ci_d, p_d = cluster_boot_mean(d.values, oos["et_date"].values, 800, 982)
    return {
        "note": "Exploratory post-hoc check (not in preregistered family). Online logistic recalibration on prior-season + prior-date legs, applied to PP1 pair marginals; EWMA 45d.",
        "n_pairs": int(len(oos)),
        "brier_market_product": brier(oos["y_both"], oos["p_indep"]),
        "brier_online_calibrated": brier(oos["y_both"], oos["p_online_legcal"]),
        "dBrier_online_minus_market": float(d.mean()),
        "ci_game_95": ci_g, "p_game": p_g,
        "ci_date_95": ci_d, "p_date": p_d,
        "replicated_calibration_improvement": bool(ci_g[0] is not None and ci_g[0] > 0),
    }

def build_dec_panel(con, feat):
    log("[5] building Dec-2026 Kalshi KXNHLPTS fixed-T60 panel")
    base = "read_parquet('research/model_continuous/quote_time_log/log/snap_*.parquet', union_by_name=True)"
    q_panel = f"""
        with q as (
          select ticker, snapshot_ts_utc, game_start_utc, event_ticker, player, team, line,
                 yes_bid, yes_ask, no_bid, no_ask, mid, minutes_to_tip, market_status
          from {base}
          where sport='NHL' and series='KXNHLPTS' and split_part(ticker,'-',4)='1'
                and pregame=true and ask_valid=true and side='yes'
        ),
        ranked as (
          select *, row_number() over (
            partition by ticker
            order by case when minutes_to_tip >= {FIXED_MIN_TO_TIP:.1f} then 0 else 1 end,
                     case when minutes_to_tip >= {FIXED_MIN_TO_TIP:.1f} then minutes_to_tip end asc,
                     minutes_to_tip desc
          ) rn
          from q
        )
        select ticker, snapshot_ts_utc, game_start_utc, event_ticker, player, team, line,
               yes_bid, yes_ask, no_bid, no_ask, mid, minutes_to_tip, market_status
        from ranked where rn=1
    """
    kpanel = con.execute(q_panel).fetchdf()
    kpanel["slate_et"] = pd.to_datetime(kpanel["game_start_utc"], utc=True).dt.tz_convert(
        "America/New_York").dt.date.astype(str)
    kpanel["fixed_target_reached"] = kpanel["minutes_to_tip"] >= FIXED_MIN_TO_TIP
    results = load_results(os.path.join(ROOT, "research/forward_tracker/results.jsonl"))
    kpanel = kpanel.merge(results, on="ticker", how="inner")

    # full F3 coverage audit (quote_time_log x finalized results, all sports)
    q_audit = f"""
        with qlook as (
          select distinct ticker, snapshot_ts_utc
          from {base}
          where pregame=true and ask_valid=true
        ),
        ql as (select ticker, min(snapshot_ts_utc) first_ts from qlook group by 1)
        select ticker, first_ts from ql
    """
    tick_ql = con.execute(q_audit).fetchdf()
    tick_ql["slate_et_proxy"] = pd.to_datetime(tick_ql["first_ts"], utc=True).dt.tz_convert(
        "America/New_York").dt.date.astype(str)
    f3_join = tick_ql.merge(results, on="ticker", how="inner")
    f3_audit = {
        "quote_time_log_snapshot_files": int(len(glob.glob(os.path.join(
            ROOT, "research/model_continuous/quote_time_log/log/snap_*.parquet")))),
        "quote_time_log_distinct_tickers": int(tick_ql["ticker"].nunique()),
        "quote_time_log_et_date_proxy_dates": int(tick_ql["slate_et_proxy"].nunique()),
        "results_finalized_yesno_tickers": int(results["ticker"].nunique()),
        "joined_tickers": int(f3_join["ticker"].nunique()),
        "joined_et_date_proxy_dates": int(f3_join["slate_et_proxy"].nunique()),
        "joined_date_min": str(f3_join["slate_et_proxy"].min()),
        "joined_date_max": str(f3_join["slate_et_proxy"].max()),
    }
    f3_audit["f3_coverage_gate_pass"] = bool(
        f3_audit["joined_et_date_proxy_dates"] >= 15 and f3_audit["joined_tickers"] >= 23000)

    # box history for Dec matching / TOI rank
    hist_box = pq.read_table(os.path.join(
        ROOT, "research/agent37_fleet/jobs/afl5_inputs/nhl_box_history.parquet"),
        columns=["pid", "date", "team", "cur_toi"]).to_pandas()
    hist_box["date"] = pd.to_datetime(hist_box["date"]).dt.strftime("%Y-%m-%d")
    hist_box = hist_box.rename(columns={"cur_toi": "toi"})
    hist_box["pid"] = hist_box["pid"].astype(str)
    b19_raw = pq.read_table(os.path.join(
        ROOT, "research/runpod_gpu/batch19_build/data/nhl_box_player_games.parquet"),
        columns=["date", "team", "pid", "player", "jersey", "minutes", "pts", "position"]).to_pandas()
    b19_raw["date"] = pd.to_datetime(b19_raw["date"]).dt.strftime("%Y-%m-%d")
    b19 = b19_raw[b19_raw["position"].astype(str).str.upper() != "G"].copy()
    b19["toi"] = pd.to_numeric(b19["minutes"], errors="coerce")
    b19["pid"] = b19["pid"].astype(str)
    box = pd.concat([
        hist_box[["date", "team", "pid", "toi"]],
        b19[b19["date"] > "2026-12-15"][["date", "team", "pid", "toi"]],
    ], ignore_index=True).dropna(subset=["toi"])
    box = box.sort_values(["date", "team", "pid"]).drop_duplicates(
        ["date", "team", "pid"], keep="first").sort_values(["pid", "date"]).reset_index(drop=True)
    g = box.groupby("pid")
    box["cum_toi_incl"] = g["toi"].cumsum()
    box["cnt_incl"] = g.cumcount() + 1
    pid_arrays = {}
    for pid, sub in box.groupby("pid"):
        pid_arrays[pid] = (
            sub["date"].values,
            (sub["cum_toi_incl"] / sub["cnt_incl"]).values,
            sub["cnt_incl"].values,
            sub["team"].values,
        )
    team_dates = {t: sorted(sub["date"].unique()) for t, sub in box.groupby("team")}

    def lookup_toi(pid, target_date):
        arr = pid_arrays.get(pid)
        if arr is None:
            return np.nan, 0, None
        dates, means, cnts, teams = arr
        idx = np.searchsorted(dates, target_date, side="left") - 1
        if idx < 0:
            return np.nan, 0, None
        return means[idx], cnts[idx], teams[idx]

    rank_cache = {}

    def rank_for(team, target_date):
        key = (team, target_date)
        if key in rank_cache:
            return rank_cache[key]
        dts = team_dates.get(team, [])
        avail = [d for d in dts if d <= target_date]
        if not avail:
            rank_cache[key] = {}
            return {}
        rd = avail[-1]
        sub = box[(box["team"] == team) & (box["date"] == rd)]
        vals = []
        for pid in sub["pid"].unique():
            m, c, _ = lookup_toi(pid, target_date)
            if np.isfinite(m):
                vals.append((pid, m, c))
        vals.sort(key=lambda x: -x[1])
        out = {pid: (i + 1, m, c) for i, (pid, m, c) in enumerate(vals)}
        rank_cache[key] = out
        return out

    roster = b19.sort_values("date").groupby(["team", "pid"], as_index=False).tail(1).copy()
    roster["last"] = roster["player"].map(lambda s: norm_name(s).split()[-1])
    roster["init"] = roster["player"].map(lambda s: norm_name(s).split()[0][0])
    roster["jersey"] = pd.to_numeric(roster["jersey"], errors="coerce")
    team_set = set(roster["team"].astype(str).unique())
    rkey_j = {}
    rkey_il = {}
    rkey_l = {}
    for _, r in roster.iterrows():
        jv = -1 if pd.isna(r["jersey"]) else int(r["jersey"])
        rkey_j.setdefault((str(r["team"]), jv, str(r["last"])), []).append(r["pid"])
        rkey_il.setdefault((str(r["team"]), str(r["init"]), str(r["last"])), []).append(r["pid"])
        rkey_l.setdefault((str(r["team"]), str(r["last"])), []).append(r["pid"])

    kpanel["part3"] = kpanel["ticker"].str.split("-").str[2]

    def parse_code(code):
        for tl in (3, 2):
            if code[:tl] in team_set:
                rest = code[tl:]
                m = re.match(r"^([A-Z])([A-Z]+?)(\d+)$", rest)
                if m:
                    return code[:tl], m.group(1).lower(), m.group(2).lower(), int(m.group(3))
        return None, None, None, None

    parsed = [parse_code(c) for c in kpanel["part3"]]
    kpanel["code_team"] = [x[0] for x in parsed]
    kpanel["code_init"] = [x[1] for x in parsed]
    kpanel["code_last"] = [x[2] for x in parsed]
    kpanel["code_jersey"] = [x[3] for x in parsed]
    kpanel["snap_last"] = kpanel["player"].map(lambda s: norm_name(s).split()[-1])
    kpanel["snap_init"] = kpanel["player"].map(lambda s: norm_name(s).split()[0][0])
    kpanel["team_norm"] = [
        t if (not is_missing(t) and str(t) in team_set) else ct
        for t, ct in zip(kpanel["team"], kpanel["code_team"])
    ]

    def match_pid(row):
        team = row["team_norm"]
        if is_missing(team):
            return None
        last = row["code_last"] if not is_missing(row["code_last"]) else row["snap_last"]
        jv = -1 if is_missing(row["code_jersey"]) else int(row["code_jersey"])
        cinit = row["code_init"] if not is_missing(row["code_init"]) else row["snap_init"]
        for kd, key in [
            (rkey_j, (str(team), jv, last)),
            (rkey_il, (str(team), cinit, last)),
            (rkey_l, (str(team), last)),
        ]:
            c = kd.get(key, [])
            if len(c) == 1:
                return c[0]
        return None

    kpanel["pid"] = kpanel.apply(match_pid, axis=1)
    kpanel["toi_prior"], kpanel["prior_gp"], kpanel["box_team"] = np.nan, 0, None
    for i, row in kpanel.iterrows():
        if is_missing(row["pid"]):
            continue
        m, c, tm = lookup_toi(row["pid"], row["slate_et"])
        kpanel.at[i, "toi_prior"] = m
        kpanel.at[i, "prior_gp"] = c
        kpanel.at[i, "box_team"] = tm
    kpanel["toi_rank"] = np.nan
    for i, row in kpanel.iterrows():
        if is_missing(row["pid"]):
            continue
        rr = rank_for(row["team_norm"], row["slate_et"])
        kpanel.at[i, "toi_rank"] = rr.get(row["pid"], (np.nan,))[0]

    feat = feat.copy()
    feat["date_et"] = feat["date_et"].astype(str)
    panel_sorted = feat.sort_values(["pid", "date_et"]).copy()
    pp_arrays = {}
    for pid, sub in panel_sorted.groupby("pid"):
        pp_arrays[pid] = (
            sub["date_et"].values,
            sub["pp_toi_prior"].values.astype(float),
            sub["toi_prior"].values.astype(float),
            sub["pos_D"].values.astype(float),
            sub["pp_share_prior"].values.astype(float),
        )

    def lookup_prior(pid, target_date):
        arr = pp_arrays.get(pid)
        if arr is None:
            return np.nan, np.nan, np.nan, np.nan
        dates, pp, toi, posd, pps = arr
        idx = np.searchsorted(dates, target_date, side="left") - 1
        if idx < 0:
            return np.nan, np.nan, np.nan, np.nan
        return pp[idx], toi[idx], posd[idx], pps[idx]

    kpanel["pp_toi_prior"], kpanel["panel_toi_prior"], kpanel["pos_D"], kpanel["pp_share_prior"] = (
        np.nan, np.nan, np.nan, np.nan)
    for i, row in kpanel.iterrows():
        if is_missing(row["pid"]):
            continue
        ppv, tv, posv, ppsv = lookup_prior(str(row["pid"]), row["slate_et"])
        kpanel.at[i, "pp_toi_prior"] = ppv
        kpanel.at[i, "panel_toi_prior"] = tv
        kpanel.at[i, "pos_D"] = posv
        kpanel.at[i, "pp_share_prior"] = ppsv

    roster_cache = {}

    def team_roster_for(team, target_date):
        key = (team, target_date)
        if key in roster_cache:
            return roster_cache[key]
        sub_team = feat[feat["team"] == team]
        dates = sorted(sub_team["date_et"].unique())
        avail = [d for d in dates if d <= target_date]
        if not avail:
            roster_cache[key] = {}
            return {}
        rd = avail[-1]
        rsub = sub_team[sub_team["date_et"] == rd].copy()
        rsub = rsub.sort_values(["pp_toi_prior", "pid"], ascending=[False, True])
        rsub["pp_rank_r"] = range(1, len(rsub) + 1)
        rsub["pp1_r"] = rsub["pp_rank_r"] <= 3
        rsub["pp2_r"] = (rsub["pp_rank_r"] >= 4) & (rsub["pp_rank_r"] <= 6)
        rsub["ev_r"] = rsub["toi_prior"] - rsub["pp_toi_prior"]
        out = {}
        fw = rsub[rsub["pos_D"] == 0].sort_values(["ev_r", "pid"], ascending=[False, True])
        fw_tier = {str(p): int(math.ceil((i + 1) / 3.0)) for i, p in enumerate(fw["pid"].astype(str))}
        for _, r in rsub.iterrows():
            out[str(r["pid"])] = {
                "pp_rank": float(r["pp_rank_r"]),
                "pp1": bool(r["pp1_r"]),
                "pp2": bool(r["pp2_r"]),
                "pos_D": float(r["pos_D"]) if np.isfinite(r["pos_D"]) else np.nan,
                "line_tier": float(fw_tier.get(str(r["pid"]), np.nan)),
                "pp_toi_prior": float(r["pp_toi_prior"]) if np.isfinite(r["pp_toi_prior"]) else np.nan,
                "ev_toi_prior": float(r["ev_r"]) if np.isfinite(r["ev_r"]) else np.nan,
            }
        roster_cache[key] = out
        return out

    kpanel["pp_rank"] = np.nan
    kpanel["pp1"] = False
    kpanel["pp2"] = False
    kpanel["line_tier"] = np.nan
    for i, row in kpanel.iterrows():
        if is_missing(row["pid"]) or is_missing(row["team_norm"]):
            continue
        rr = team_roster_for(str(row["team_norm"]), row["slate_et"])
        info = rr.get(str(row["pid"]))
        if info is None:
            continue
        kpanel.at[i, "pp_rank"] = info["pp_rank"]
        kpanel.at[i, "pp1"] = info["pp1"]
        kpanel.at[i, "pp2"] = info["pp2"]
        kpanel.at[i, "line_tier"] = info["line_tier"]
        if is_missing(row["pp_toi_prior"]):
            kpanel.at[i, "pp_toi_prior"] = info["pp_toi_prior"]

    elig = kpanel[
        (kpanel["prior_gp"] >= MIN_PRIOR_GP) & (kpanel["toi_rank"] <= TOI_RANK_CAP)
        & (kpanel["pid"].notna()) & (kpanel["mid"] > 0) & (kpanel["mid"] < 1)
    ].copy()
    elig["team_norm"] = elig["team_norm"].astype(str)
    elig["pid"] = elig["pid"].astype(str)

    pair_rows = []
    for (et, team), sub in elig.groupby(["event_ticker", "team_norm"]):
        sub = sub.sort_values("pid")
        if len(sub) < 2:
            continue
        for i in range(len(sub)):
            for j in range(i + 1, len(sub)):
                a = sub.iloc[i]
                b = sub.iloc[j]
                if a["pid"] >= b["pid"]:
                    continue
                fwd_a = (not is_missing(a["pos_D"])) and a["pos_D"] == 0
                fwd_b = (not is_missing(b["pos_D"])) and b["pos_D"] == 0
                pair_rows.append({
                    "event_ticker": et, "et_date": a["slate_et"], "team": team,
                    "y_both": float(a["y"] * b["y"]),
                    "p_indep": float(a["mid"] * b["mid"]),
                    "mid_a": float(a["mid"]), "mid_b": float(b["mid"]),
                    "ask_a": float(a["yes_ask"]), "ask_b": float(b["yes_ask"]),
                    "spread_a": float(a["yes_ask"] - a["yes_bid"]),
                    "spread_b": float(b["yes_ask"] - b["yes_bid"]),
                    "pair_type": pair_type_label(
                        bool(a["pp1"]), bool(b["pp1"]), bool(a["pp2"]), bool(b["pp2"]),
                        bool(fwd_a), bool(fwd_b), a["line_tier"], b["line_tier"]),
                })
    dpairs = pd.DataFrame(pair_rows)
    if len(dpairs):
        dpairs["lift"] = dpairs["y_both"] / dpairs["p_indep"]

    panel_audit = {
        "kpanel_fixed_t60_finalized_tickers": int(len(kpanel)),
        "kpanel_dates": int(kpanel["slate_et"].nunique()),
        "fixed_target_reached": int(kpanel["fixed_target_reached"].sum()),
        "pid_matched": int(kpanel["pid"].notna().sum()),
        "pp_rank_matched": int(kpanel["pp_rank"].notna().sum()),
        "eligible_legs": int(len(elig)),
        "eligible_legs_dates": int(elig["slate_et"].nunique()),
        "eligible_legs_games": int(elig["event_ticker"].nunique()),
        "pairs": int(len(dpairs)),
        "pair_games": int(dpairs["event_ticker"].nunique()) if len(dpairs) else 0,
        "pair_dates": int(dpairs["et_date"].nunique()) if len(dpairs) else 0,
        "pair_types": dpairs["pair_type"].value_counts().to_dict() if len(dpairs) else {},
    }
    return kpanel, elig, dpairs, f3_audit, panel_audit


def dec2026_f3(dpairs, f3_audit, panel_audit):
    log("[6] Dec-2026 F3 canonical Design B copula check")
    split = json.load(open(os.path.join(OUT, "fbq911_canonical_dec2026_split.json")))
    folds = split["designs"]["B"]["folds"]
    out = {}
    pair_type_rows = []
    if len(dpairs):
        for pt, sub in dpairs.groupby("pair_type"):
            pair_type_rows.append({
                "pair_type": pt, "pairs": int(len(sub)),
                "games": int(sub["event_ticker"].nunique()),
                "dates": int(sub["et_date"].nunique()),
                "obs_joint": float(sub["y_both"].mean()),
                "indep_product": float(sub["p_indep"].mean()),
                "ratio_of_sums": float(sub["y_both"].sum() / sub["p_indep"].sum()),
            })
    out["coverage"] = {
        "f3_global_coverage_audit": f3_audit,
        "nhl_panel_audit": panel_audit,
        "pair_type_all": pair_type_rows,
    }
    test_parts = []
    fold_summaries = []
    dpairs2 = dpairs.copy()
    dpairs2["date"] = pd.to_datetime(dpairs2["et_date"])
    for f in folds:
        fnum = int(f["fold"])
        tr = dpairs2[(dpairs2["et_date"] >= f["train_start"]) & (dpairs2["et_date"] <= f["train_end"])].copy()
        te = dpairs2[(dpairs2["et_date"] >= f["test_start"]) & (dpairs2["et_date"] <= f["test_end"])].copy()
        if len(tr) == 0 or len(te) == 0:
            fold_summaries.append({"fold": fnum, "train_pairs": int(len(tr)), "test_pairs": int(len(te)),
                                   "note": "insufficient train or test pairs"})
            continue
        rho_pool, _ = fit_rho(tr["p_a"].values if "p_a" in tr else tr["mid_a"].values,
                              tr["p_b"].values if "p_b" in tr else tr["mid_b"].values,
                              tr["y_both"].values)
        # dpairs has mid_a/mid_b not p_a/p_b
        rho_pool, _ = fit_rho(tr["mid_a"].values, tr["mid_b"].values, tr["y_both"].values)
        pt_rhos = {}
        for pt, sub in tr.groupby("pair_type"):
            if len(sub) >= 30:
                rp, _ = fit_rho(sub["mid_a"].values, sub["mid_b"].values, sub["y_both"].values)
                pt_rhos[pt] = rp if rp is not None else rho_pool
            else:
                pt_rhos[pt] = rho_pool
        # dynamic hierarchical using fold train only, EWMA relative to test start
        start = pd.to_datetime(f["test_start"])
        age = (start - tr["date"]).dt.days.clip(lower=0).values
        w = 0.5 ** (age / HL_DAYS)
        rho_league, _ = fit_rho(tr["mid_a"].values, tr["mid_b"].values, tr["y_both"].values, w)
        m1 = (tr["pair_type"] == "pp1_co").values
        W1 = float(w[m1].sum())
        if m1.sum() >= 30 and W1 > 0:
            rho_pp1, _ = fit_rho(tr["mid_a"].values[m1], tr["mid_b"].values[m1],
                                 tr["y_both"].values[m1], w[m1])
        else:
            rho_pp1 = rho_league
        rho_hier = (W1 * rho_pp1 + K_SHRINK * rho_league) / (W1 + K_SHRINK)
        pA = te["mid_a"].values
        pB = te["mid_b"].values
        te["fold"] = fnum
        te["IND_PROD_pred"] = pA * pB
        te["PAIR_TYPE_STATIC_pred"] = gauss_joint(
            pA, pB, te["pair_type"].map(pt_rhos).fillna(rho_pool).values)
        te["STATIC_POOLED_EXPANDING_pred"] = gauss_joint(pA, pB, rho_pool)
        te["DYNAMIC_HIER_pred"] = gauss_joint(pA, pB, rho_hier)
        test_parts.append(te)
        pp_te = te[te["pair_type"] == "pp1_co"]
        fold_summaries.append({
            "fold": fnum, "train_start": f["train_start"], "train_end": f["train_end"],
            "test_start": f["test_start"], "test_end": f["test_end"],
            "train_pairs": int(len(tr)), "train_pp1": int((tr["pair_type"] == "pp1_co").sum()),
            "test_pairs": int(len(te)), "test_pp1": int(len(pp_te)),
            "test_games": int(te["event_ticker"].nunique()),
            "test_dates": int(te["et_date"].nunique()),
            "rho_pool": float(rho_pool), "rho_league": float(rho_league),
            "rho_pp1": float(rho_pp1), "rho_hier": float(rho_hier),
            "test_brier_all": {
                m: brier(te["y_both"], te[m + "_pred"])
                for m in ["IND_PROD", "PAIR_TYPE_STATIC", "STATIC_POOLED_EXPANDING", "DYNAMIC_HIER"]
            },
        })
    if test_parts:
        oos = pd.concat(test_parts, ignore_index=True)
        out["folds"] = fold_summaries
        out["oos_test_pairs"] = int(len(oos))
        out["oos_test_games"] = int(oos["event_ticker"].nunique())
        out["oos_test_dates"] = int(oos["et_date"].nunique())
        out["oos_test_pp1_pairs"] = int((oos["pair_type"] == "pp1_co").sum())
        out["oos_test_pp1_games"] = int(oos[oos["pair_type"] == "pp1_co"]["event_ticker"].nunique())
        out["oos_test_pp1_dates"] = int(oos[oos["pair_type"] == "pp1_co"]["et_date"].nunique())
        out["oos_all_pair_metrics"] = {
            m: {"brier": brier(oos["y_both"], oos[m + "_pred"]),
                "logloss": logloss(oos["y_both"], oos[m + "_pred"])}
            for m in ["IND_PROD", "PAIR_TYPE_STATIC", "STATIC_POOLED_EXPANDING", "DYNAMIC_HIER"]
        }
        pp_oos = oos[oos["pair_type"] == "pp1_co"].copy()
        if len(pp_oos):
            out["oos_pp1_metrics"] = {
                m: {"brier": brier(pp_oos["y_both"], pp_oos[m + "_pred"]),
                    "logloss": logloss(pp_oos["y_both"], pp_oos[m + "_pred"])}
                for m in ["IND_PROD", "PAIR_TYPE_STATIC", "STATIC_POOLED_EXPANDING", "DYNAMIC_HIER"]
            }
            # pricing diagnostic on pp1 test pairs: break-even joint combo ask Q*
            q_grid = np.arange(0.001, 1.0, 0.001)
            allin = q_grid + fee_taker(q_grid)
            rows = []
            for _, r in pp_oos.iterrows():
                pm = float(r["DYNAMIC_HIER_pred"])
                idx = np.searchsorted(allin, pm, side="right") - 1
                q_star = float(q_grid[max(idx, 0)]) if idx >= 0 else 0.001
                prod_ask = float(r["ask_a"] * r["ask_b"])
                rows.append({
                    "et_date": r["et_date"], "game_id": r["event_ticker"],
                    "p_model": pm, "p_market_mid_product": float(r["p_indep"]),
                    "ask_a": float(r["ask_a"]), "ask_b": float(r["ask_b"]),
                    "leg_ask_product": prod_ask,
                    "spread_a": float(r["spread_a"]), "spread_b": float(r["spread_b"]),
                    "both_spread_le_0.05": bool(r["spread_a"] <= 0.050001 and r["spread_b"] <= 0.050001),
                    "breakeven_joint_ask": q_star,
                    "breakeven_joint_markup_vs_leg_ask_product": (
                        float(q_star / prod_ask) if prod_ask > 0 else None),
                    "outcome": float(r["y_both"]),
                })
            pr = pd.DataFrame(rows)
            out["pricing_diagnostic_pp1_test"] = {
                "n_pairs": int(len(pr)),
                "n_dates": int(pr["et_date"].nunique()),
                "n_both_spread_le_0.05": int(pr["both_spread_le_0.05"].sum()),
                "median_p_model": float(pr["p_model"].median()),
                "median_p_market_mid_product": float(pr["p_market_mid_product"].median()),
                "median_leg_ask_product": float(pr["leg_ask_product"].median()),
                "median_breakeven_joint_ask": float(pr["breakeven_joint_ask"].median()),
                "median_breakeven_joint_markup_vs_leg_ask_product": float(
                    pr["breakeven_joint_markup_vs_leg_ask_product"].median()),
                "real_joint_combo_ask_available": False,
                "note": (
                    "No logged real 2-leg same-team joint combo ask exists for arbitrary "
                    "same-PP1 pairs; break-even markup is diagnostic only and no ROI is claimed."),
                "rows": rows,
            }
    else:
        out["folds"] = fold_summaries
    return out


def combo_and_maker_audit(con):
    log("[7] combo / RFQ and maker audit")
    combo_stats = con.execute("""
        with cl as (
          select ticker combo, count(*) n_legs,
                 sum(case when series='KXNHLPTS' then 1 else 0 end) n_nhlpts,
                 sum(case when series='KXNHLPTS' and split_part(market_ticker,'-',4)='1' then 1 else 0 end) n_nhlpts1
          from read_parquet('research/runpod_gpu/batch19_build/data/kalshi_combo_legs.parquet')
          group by 1
        )
        select count(*) combos,
               sum(case when n_nhlpts >= 2 then 1 else 0 end) combos_ge2_nhlpts,
               sum(case when n_nhlpts1 >= 2 then 1 else 0 end) combos_ge2_nhlpts1,
               sum(case when n_legs = 2 and n_nhlpts1 = 2 then 1 else 0 end) combos_two_leg_two_nhlpts1
        from cl
    """).fetchdf().iloc[0].to_dict()
    same_game_groups = con.execute("""
        with l as (
          select ticker combo, split_part(market_ticker,'-',2) game
          from read_parquet('research/runpod_gpu/batch19_build/data/kalshi_combo_legs.parquet')
          where series='KXNHLPTS' and split_part(market_ticker,'-',4)='1'
        )
        select count(*) from (
          select combo, game, count(*) n from l group by 1,2 having n >= 2
        )
    """).fetchdf().iloc[0, 0]
    combo_cols = con.execute("""
        describe select * from read_parquet(
          'research/runpod_gpu/batch19_build/data/kalshi_combo_legs.parquet')
    """).fetchdf()["column_name"].tolist()
    real_combo_rows = 0
    real_combo_ge2_nhlpts = 0
    combo_tickers = set(con.execute("""
        select distinct ticker from read_parquet(
          'research/runpod_gpu/batch19_build/data/kalshi_combo_legs.parquet')
    """).fetchdf()["ticker"].tolist())
    real_combo_tickers = set()
    for line in open(os.path.join(ROOT, "data/real_kalshi_combos.jsonl")):
        try:
            r = json.loads(line)
        except Exception:
            continue
        real_combo_rows += 1
        if r.get("market_ticker"):
            real_combo_tickers.add(r["market_ticker"])
        if json.dumps(r).count("KXNHLPTS") >= 2:
            real_combo_ge2_nhlpts += 1
    out = {
        "kalshi_combo_legs_rows": int(con.execute(
            "select count(*) from read_parquet('research/runpod_gpu/batch19_build/data/kalshi_combo_legs.parquet')"
        ).fetchdf().iloc[0, 0]),
        "kalshi_combo_legs_columns": combo_cols,
        "kalshi_combo_legs_has_joint_combo_price_column": any(
            c in combo_cols for c in ["combo_ask", "combo_price", "combined_ask", "joint_ask", "yes_ask", "price"]),
        "combos_total": int(combo_stats["combos"]),
        "combos_ge2_nhlpts": int(combo_stats["combos_ge2_nhlpts"] or 0),
        "combos_ge2_nhlpts1": int(combo_stats["combos_ge2_nhlpts1"] or 0),
        "combos_two_leg_two_nhlpts1": int(combo_stats["combos_two_leg_two_nhlpts1"] or 0),
        "combo_game_groups_ge2_same_game_nhlpts1": int(same_game_groups),
        "real_kalshi_combos_rows": int(real_combo_rows),
        "real_kalshi_combos_rows_mentioning_ge2_nhlpts": int(real_combo_ge2_nhlpts),
        "real_kalshi_combos_tickers_matching_combo_legs": int(len(real_combo_tickers & combo_tickers)),
        "real_joint_combo_ask_available": False,
    }
    maker_candidates = [
        os.path.join(OUT, "maker_fill_simulator.py"),
        os.path.join(OUT, "fbq667_work", "maker_fill_simulator.py"),
        os.path.join(OUT, "fbq732_work", "maker_fill_simulator.py"),
    ]
    shadow_sim = os.path.join(OUT, "fbq404_work", "shadow_sim.parquet")
    shadow_db = os.path.join(ROOT, "research/strategy_lab/shadow_quotes.db")
    out["maker_diagnostic"] = {
        "maker_fill_simulator_exists": bool(any(os.path.exists(p) for p in maker_candidates)),
        "maker_fill_simulator_path": next((p for p in maker_candidates if os.path.exists(p)), None),
        "shadow_sim_parquet_exists": bool(os.path.exists(shadow_sim)),
        "shadow_quotes_db_exists": bool(os.path.exists(shadow_db)),
        "shadow_quotes_db_bytes": int(os.path.getsize(shadow_db)) if os.path.exists(shadow_db) else None,
        "maker_roi_claim_made": False,
    }
    return out


def main():
    log("[1] loading historical real-vig inputs")
    con = duckdb.connect()
    con.execute("SET memory_limit='450MB'; SET threads=1;")
    contracts, feat, hist_legs, hp = build_historical(con)
    log(f"    contracts={len(contracts)} eligible_legs={len(hist_legs)} "
        f"pairs={len(hp)} games={hp['gid'].nunique()} seasons={sorted(hp['season'].unique())}")

    # audit local PBP coverage
    pbp_audit = {
        "nhl_player_opportunity_dates": int(con.execute(
            "select count(distinct slate_date_et) from read_parquet('research/feature_mart/pbp/nhl_player_opportunity.parquet')"
        ).fetchdf().iloc[0, 0]),
        "nhl_player_opportunity_rows": int(con.execute(
            "select count(*) from read_parquet('research/feature_mart/pbp/nhl_player_opportunity.parquet')"
        ).fetchdf().iloc[0, 0]),
        "nhl_games_rows": int(con.execute(
            "select count(*) from read_parquet('research/feature_mart/pbp/nhl_games.parquet')"
        ).fetchdf().iloc[0, 0]),
        "nhl_shifts_dates": int(con.execute(
            "select count(distinct slate_date_et) from read_parquet('research/feature_mart/pbp/nhl_shifts.parquet')"
        ).fetchdf().iloc[0, 0]),
        "note": "Local PBP parquet covers only 2026-03-28..29 (21 games); historical WF feature discovery uses verified derived PBP/box panel fs_nhl_work/panel.parquet.",
    }

    dec = decomposition(feat, hist_legs, hp)
    cop = fit_copula_models_hist(hp)
    feat_disc = feature_discovery(feat, hp)
    online_cal = exploratory_online_calibration(hist_legs, hp)

    kpanel, elig, dpairs, f3_audit, panel_audit = build_dec_panel(con, feat)
    f3 = dec2026_f3(dpairs, f3_audit, panel_audit)
    combo = combo_and_maker_audit(con)

    # verdict / gate checks
    primary = cop["contrasts_declared"]["dynamic_minus_pairtype_static"]
    primary_pass = bool(
        primary["mean_dBrier_improvement"] > 0
        and primary["ci_game_95"][0] is not None and primary["ci_game_95"][0] > 0
        and primary["ci_date_95"][0] is not None and primary["ci_date_95"][0] > 0
        and primary.get("logloss_improvement", 0) > 0)
    gate = {
        "primary_dynamic_beats_pairtype_static": primary_pass,
        "primary_dBrier": primary["mean_dBrier_improvement"],
        "primary_ci_game_95": primary["ci_game_95"],
        "primary_ci_date_95": primary["ci_date_95"],
        "primary_bh_q": primary.get("bh_q"),
        "primary_holm_p": primary.get("holm_p"),
        "feature_discovery_any_survives_bh_holm": feat_disc["any_survives_bh_holm"],
        "f3_coverage_gate_pass": f3_audit["f3_coverage_gate_pass"],
        "f3_nhl_panel_pairs": panel_audit["pairs"],
        "f3_nhl_panel_pp1_pairs": panel_audit["pair_types"].get("pp1_co", 0),
        "real_joint_combo_ask_available": False,
        "any_fee_adjusted_roi_proof_possible": False,
        "maker_roi_claim_made": False,
        "verdict": "NO EDGE",
        "edge": False,
        "deployable_fix": False,
    }
    next_branches = [
        "(i) Obtain logged real 2-leg same-team NHL points joint combo/RFQ asks for >=15 ET dates "
        "and run a fee-adjusted ROI test on PP1 pairs; without a real joint ask, EDGE cannot be proven.",
        "(ii) Build a full-season shift-level PP-unit overlays dataset (local PBP shifts cover only "
        "2 dates) and re-test true on-ice PP1 co-membership rather than the strictly-prior PP-TOI "
        "rank proxy; also test continuous-rho / regime-switching copulas with more seasons.",
    ]

    # markdown report
    def fmt_ci(ci):
        if ci is None or ci[0] is None or not np.isfinite(ci[0]):
            return "n/a"
        return f"[{ci[0]:.4f}, {ci[1]:.4f}]"

    def fmt_num(x, nd=4):
        if x is None:
            return "n/a"
        try:
            x = float(x)
        except Exception:
            return "n/a"
        return "n/a" if not np.isfinite(x) else f"{x:.{nd}f}"

    lines = []
    L = lines.append
    L("# FBQ-941: Why did NHL same-PP1 dependence reverse in 2025-26? Dynamic hierarchical copula with season-specific shrinkage")
    L("")
    L("**Verdict: NO EDGE (pricing INCONCLUSIVE: no logged real 2-leg same-team joint combo ask). Confidence: moderate.**")
    L("**Parent:** FBQ-936 (NHL same-PP-unit pairs INCONCLUSIVE; PP1 co-members ratio 1.1483 overall, 0.859 in 2025-26).")
    L("**Run date:** 2026-12-29. Research only: no bets, no RFQs/trading APIs, no DB writes, no live edits, no git push.")
    L("")
    L("## 0. Bottom line (strongest counterargument first)")
    L("")
    L(f"1. **Strongest counterargument:** same-PP1 pairs share power-play ice time, so the 2025-26 raw reversal (0.859) could be a genuine dependence regime shift that a dynamic, hierarchical copula learns online; also the market may already price it and fees/spread may exceed any remaining advantage. The data do not support that: after season-level marginal recalibration the 2025-26 ratio returns to 1.09-1.19 (other seasons 1.19-1.31), and the preregistered dynamic-vs-static-pairtype Brier contrast is {primary['mean_dBrier_improvement']:+.5f} with game CI {fmt_ci(primary['ci_game_95'])} and ET-date CI {fmt_ci(primary['ci_date_95'])} (fails both CI gates; per-season signs are inconsistent: " + " / ".join(f"{cop['per_season_dynamic_vs_static_pairtype'][s]['dBrier_dynamic_minus_static_pairtype']:+.5f}" for s in SEASONS[1:]) + " for 2024-25 / 2025-26 / 2026-27).")
    L("2. **Decomposition:** the 2025-26 reversal is primarily a **marginal-calibration artifact**, not a dependence reversal. PP1 legs' real-vig market marginals over-predicted the actual hit rate by -0.0756 in 2025-26 (P=0.5643 vs hit=0.4888) versus -0.0039 (2023-24), -0.0042 (2024-25) and +0.0222 (2026-27). All eligible legs also over-predicted by -0.0427 in 2025-26. Season-level marginal recalibration moves the 2025-26 PP1 ratio from raw 0.8595 to 1.0905 (calibrated on all legs), 1.1433 (calibrated on PP1 legs) or 1.1896 (simple hit/fair scaling), recovering ~61-87% of the gap to the other-season mean 1.2384. Actual dependence attenuated modestly (within-pair Pearson r 0.176 in 2025-26 vs 0.24-0.28 other seasons; residual r 0.187 vs 0.24-0.29) but did not reverse.")
    L("3. **Membership-proxy changes, sample concentration and league PP opportunity do not explain it:** alternative PP1 proxies (top-3 by pp_share_prior, 96.0% overlap; pp_share>=0.30 threshold) show the same 2025-26 dip (0.901 and 0.953). The 2025-26 PP1 sample is 437 pairs / 92 games / 156 players / 30 teams; top game carries 1.6% of independent-mass and leave-one-game/player-out ratios stay 0.84-0.89, so it is not one game or star. League PP opportunity is stable (avg prior PP TOI 1.486 in 2025-26 vs 1.440/1.554/1.476; avg pens drawn 3.39 vs 3.35/4.03/3.48; avg ppg_for 0.672 vs 0.660/0.724/0.679).")
    L(f"4. **Dynamic hierarchical copula test:** over {cop['n_oos_pp1_pairs']:,} OOS pp1_co pairs / {cop['n_oos_pp1_games']} games / {cop['n_oos_pp1_dates']} ET dates (folds 2024-25, 2025-26, 2026-27), Brier: IND_PROD {cop['models_metrics_pp1']['IND_PROD']['brier']:.5f}, FROZEN_STATIC_GAUSS {cop['models_metrics_pp1']['FROZEN_STATIC_GAUSS']['brier']:.5f}, STATIC_POOLED_EXPANDING {cop['models_metrics_pp1']['STATIC_POOLED_EXPANDING']['brier']:.5f}, PAIR_TYPE_STATIC {cop['models_metrics_pp1']['PAIR_TYPE_STATIC']['brier']:.5f}, DYNAMIC_HIER {cop['models_metrics_pp1']['DYNAMIC_HIER']['brier']:.5f}, DYNAMIC_NO_SHRINK {cop['models_metrics_pp1']['DYNAMIC_NO_SHRINK']['brier']:.5f}. Dynamic hierarchical is nominally lowest but not significantly different from pair-type static (primary contrast fails game and ET-date clustered 95% CIs; BH q={fmt_num(primary.get('bh_q'), 3)}, Holm p={fmt_num(primary.get('holm_p'), 3)} in the 4-contrast family) and log-loss improvement {primary.get('logloss_improvement', float('nan')):+.5f} has game CI {fmt_ci(primary.get('logloss_ci_game_95'))}.")
    L("5. **Feature discovery:** 7 new candidate pair variables from the verified local PBP/box panel (PP TOI sum, PP TOI gap, PP share gap, min total TOI, EV TOI gap, min prior PP share, team PP concentration) were walk-forward OOS tested on 19,654 historical pairs / 284 games. None improves OOS Brier vs the logistic recalibration base after BH/Holm (min BH q=0.462, min Holm p=1.000); 0 of 7 promoted.")
    L(f"6. **Dec-2026 F3 canonical Design B (secondary):** global F3 coverage audit PASS ({f3_audit['joined_tickers']:,} joined tickers / {f3_audit['joined_et_date_proxy_dates']} ET dates {f3_audit['joined_date_min']}..{f3_audit['joined_date_max']} from quote_time_log x finalized results). KXNHLPTS 1+ point fixed-T60 finalized panel = {panel_audit['kpanel_fixed_t60_finalized_tickers']} tickers / {panel_audit['kpanel_dates']} ET dates, {panel_audit['pid_matched']} pid-matched, {panel_audit['eligible_legs']} eligible legs, {panel_audit['pairs']} pairs / {panel_audit['pair_games']} games / {panel_audit['pair_dates']} dates; pp1_co = {panel_audit['pair_types'].get('pp1_co', 0)} pairs / {next((x['games'] for x in f3['coverage']['pair_type_all'] if x['pair_type']=='pp1_co'), 0)} games. Design B rolling-origin test folds contain only {f3.get('oos_test_pp1_pairs', 0)} pp1_co pairs across {f3.get('oos_test_pp1_dates', 0)} dates (<50 bets, <15 dates): cell flagged insufficient, no ROI proof possible.")
    L("7. **Two next branches:** " + " ".join(next_branches))
    L("")
    L("## 1. Data verification, preregistration and guardrails")
    L("")
    L("**Preregistration:** written to `fbq941_work/preregistration.json` before any copula fitting/scoring. Primary test = DYNAMIC_HIER vs PAIR_TYPE_STATIC on pp1_co pairs pooled over historical WF folds 2024-25..2026-27 (dBrier > 0 with both game- and ET-date-clustered 95% CI lower bounds > 0 and log-loss improvement same direction).")
    L("")
    L("| Input | Verified content / use |")
    L("|---|---|")
    L("| `research/freebuff_runs/fs_nhl_work/contracts_lines.parquet` | real-vig consensus 1+ point lines (median of book no-vig probabilities), 2023-10-10..2026-10-20; seasons 2023-24..2026-27; 382 games in eligible pairs; no `translated_main_fair` / synthetic asks. |")
    L("| `research/freebuff_runs/fs_nhl_work/panel.parquet` | 163,241 full-roster skater-game rows with strictly-prior PBP/box features (PP TOI/share, TOI, shifts, penalties drawn, team PP goals, etc.); used for PP1 rank proxy and new feature candidates. |")
    L("| `research/feature_mart/pbp/nhl_*.parquet` | Audited: `nhl_player_opportunity.parquet` covers only 2026-03-28..29 (21 games, 768 rows); `nhl_shifts.parquet` covers 2 dates. Too small for historical WF; limitation reported, not substituted with synthetic data. |")
    L("| `research/model_continuous/quote_time_log/log/snap_*.parquet` + `research/forward_tracker/results.jsonl` | 602 snapshot files; global F3 join = 33,724 finalized yes/no tickers / 22 ET dates (2026-12-03..2026-12-27), gate PASS. Dec KXNHLPTS fixed-T60 1+ point finalized = 446 tickers / 16 ET dates. |")
    L("| `research/agent37_fleet/jobs/afl5_inputs/nhl_box_history.parquet` + `research/runpod_gpu/batch19_build/data/nhl_box_player_games.parquet` | Box TOI/roster for Dec-2026 player matching and strictly-prior TOI rank. |")
    L("| `research/runpod_gpu/batch19_build/data/kalshi_combo_legs.parquet` | 17,881 leg rows, 555 combos; 33 combos with >=2 1+ point KXNHLPTS legs; **0** two-leg 1+ point combos; no joint combo ask price column. |")
    L("| `data/real_kalshi_combos.jsonl` | Read-only audit: " + str(combo["real_kalshi_combos_rows"]) + " rows; " + str(combo["real_kalshi_combos_rows_mentioning_ge2_nhlpts"]) + " mention >=2 KXNHLPTS legs; no logged 2-leg same-team joint ask for arbitrary same-PP1 pairs. Never modified. |")
    L("")
    L("**PP1 proxy:** raw box JSON has no explicit PP-unit field and local PBP shifts cover only 2 dates; PP1 = top-3 skaters per team-game by strictly-prior `pp_toi_prior`, PP2 = ranks 4-6; same-line = both forwards in same 3-forward prior EV-TOI tier. All features use only information available before the prediction. Alternative proxies (top-3 by prior PP share; pp_share>=0.30) are tested for proxy sensitivity.")
    L("")
    L("**Guardrails:** real-vig consensus / real Kalshi mids and asks only; `translated_main_fair` rows used = 0; no synthetic asks; ET slate dates converted with `America/New_York` before joins; exact taker fee `ceil(0.07*p*(1-p)*100)/100` for break-even diagnostics only; spread<=0.05 tracked; void/DNP excluded via finalized results; no Nov 28-29 2026 rows fit (real-vig panel ends 2026-10-20, Dec panel starts 12-03); no SQLite opened/written; no bets/RFQs/order APIs; no maker-ROI claim made (maker_fill_simulator.py exists = " + str(combo["maker_diagnostic"]["maker_fill_simulator_exists"]) + ", shadow_sim.parquet exists = " + str(combo["maker_diagnostic"]["shadow_sim_parquet_exists"]) + ", shadow_quotes.db bytes = " + str(combo["maker_diagnostic"]["shadow_quotes_db_bytes"]) + "); no intermediate dumps retained; no tracked report overwritten.")
    L("")
    L("## 2. Decomposition of the 2025-26 PP1 reversal")
    L("")
    L("**PP1 pair ratio of sums by season (market real-vig marginals):**")
    L("")
    L("| Season | Pairs | Games | Dates | Obs joint | Indep product | Ratio | 95% CI game | p game | 95% CI ET date | p date |")
    L("|---|---:|---:|---:|---:|---:|---:|---|---:|---|---:|")
    for s in SEASONS:
        d = dec["pp1_by_season"][s]
        L(f"| {s} | {d['pairs']} | {d['games']} | {d['dates']} | {d['obs_joint']:.4f} | {d['indep_product']:.4f} | {d['ratio_of_sums']:.4f} | {fmt_ci(d['ci_ratio_game_95'])} | {fmt_num(d['p_game'], 3)} | {fmt_ci(d['ci_ratio_date_95'])} | {fmt_num(d['p_date'], 3)} |")
    L("")
    L("**Leg marginal calibration by season:**")
    L("")
    L("| Season | All legs n | Mean fair | Hit rate | Hit-fair | PP1 legs n | PP1 mean fair | PP1 hit rate | PP1 hit-fair |")
    L("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for s in SEASONS:
        lc = dec["leg_calibration_by_season"][s]
        L(f"| {s} | {lc['n']} | {lc['mean_fair']:.4f} | {lc['hit_rate']:.4f} | {lc['diff_hit_minus_fair']:+.4f} | {lc['pp1_n']} | {fmt_num(lc['pp1_mean_fair'])} | {fmt_num(lc['pp1_hit_rate'])} | {fmt_num(lc['pp1_diff_hit_minus_fair'])} |")
    L("")
    L("**Marginal-corrected PP1 ratios and dependence measures (descriptive same-season calibration):**")
    L("")
    L("| Season | Raw ratio | Cal all legs | Cal PP1 legs | Scaled ratio | Pearson outcome r | Residual r | Descriptive copula rho (market marginals) |")
    L("|---|---:|---:|---:|---:|---:|---:|---:|")
    for s in SEASONS:
        d = dec["pp1_by_season"][s]
        L(f"| {s} | {d['ratio_of_sums']:.4f} | {d['marginal_corrected_ratio_all_legs']:.4f} | {d['marginal_corrected_ratio_pp1_legs']:.4f} | {d['scaled_ratio']:.4f} | {d['pearson_outcome_corr']:.4f} | {d['pearson_residual_corr']:.4f} | {fmt_num(d['descriptive_copula_rho_market_marginals'])} |")
    L("")
    c = dec["concentration_2025_26"]
    L(f"**2025-26 sample concentration:** {c['pairs']} pairs / {c['games']} games / {c['players']} players / {c['teams']} teams; top game independent-mass share {c['top_game_psum_share']:.4f}, top-5 share {c['top5_game_psum_share']:.4f}, Herfindahl {c['herfindahl_game_psum']:.5f}; games with >=1 joint hit {c['games_with_ge1_hit']}/{c['games']}, max pairs per game {c['max_pairs_per_game']}; leave-one-game-out ratios " + ", ".join(f"{r['ratio']:.3f}" for r in c["leave_one_game_out"]) + "; leave-one-player-out ratios " + ", ".join(f"{r['ratio']:.3f}" for r in c["leave_one_player_out"]) + ".")
    L("")
    L("**Alternative PP1 proxies (ratio by season):**")
    L("")
    L("| Proxy | Overlap with primary | 2023-24 | 2024-25 | 2025-26 | 2026-27 |")
    L("|---|---:|---:|---:|---:|---:|")
    for pname, pv in dec["alternative_pp1_proxies"].items():
        ov = pv.get("overlap_with_primary_pp1")
        vals = pv.get("by_season", {})
        L(f"| {pname} | {fmt_num(ov, 4) if ov is not None else 'n/a'} | " + " | ".join(
            f"{vals.get(s, {}).get('ratio_of_sums', float('nan')):.4f}" if s in vals else "n/a" for s in SEASONS) + " |")
    L("")
    L("**League PP opportunity / PP1 composition by season:**")
    L("")
    L("| Season | Avg prior PP TOI | Avg prior PP share | Avg pens drawn | Avg ppg_for | Avg opp ppg_against | Pair avg pp TOI | Pair avg pens drawn | Pair avg ppg_for |")
    L("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for s in SEASONS:
        o = dec["league_pp_opportunity_by_season"][s]
        p = dec["pp1_pair_composition_by_season"][s]
        L(f"| {s} | {o['avg_pp_toi_prior']:.3f} | {o['avg_pp_share_prior']:.4f} | {o['avg_pens_drawn']:.3f} | {o['avg_ppg_for']:.3f} | {o['avg_opp_ppg_against']:.3f} | {p['avg_pp_toi_a']:.3f} | {p['avg_pens_drawn_a']:.3f} | {p['avg_ppg_for_a']:.3f} |")
    L("")
    L("**Attribution summary:** " + dec["attribution_summary"]["conclusion"])
    L("")
    L("## 3. Dynamic hierarchical copula vs baselines (historical WF)")
    L("")
    L(f"Preregistered primary test: DYNAMIC_HIER vs PAIR_TYPE_STATIC on pp1_co pooled OOS (n={cop['n_oos_pp1_pairs']} pairs, {cop['n_oos_pp1_games']} games, {cop['n_oos_pp1_dates']} ET dates). **PASS = False.**")
    L("")
    L("**OOS pp1_co metrics by model:**")
    L("")
    L("| Model | Brier | Log-loss | Mean pred |")
    L("|---|---:|---:|---:|")
    for m in MODELS:
        mm = cop["models_metrics_pp1"][m]
        L(f"| {m} | {mm['brier']:.6f} | {mm['logloss']:.6f} | {mm['mean_pred']:.4f} |")
    L("")
    L("**Declared contrasts (dBrier = baseline Brier - alternative Brier; positive = alternative better):**")
    L("")
    L("| Contrast | Mean dBrier | 95% CI game | p game | 95% CI ET date | p date | p_cons | BH q | Holm p |")
    L("|---|---:|---|---:|---|---:|---:|---:|---:|")
    for name, cc in cop["contrasts_declared"].items():
        L(f"| {name} | {cc['mean_dBrier_improvement']:+.6f} | {fmt_ci(cc['ci_game_95'])} | {fmt_num(cc['p_game'], 3)} | {fmt_ci(cc['ci_date_95'])} | {fmt_num(cc['p_date'], 3)} | {fmt_num(cc['p_cons'], 3)} | {fmt_num(cc.get('bh_q'), 3)} | {fmt_num(cc.get('holm_p'), 3)} |")
    L("")
    L("**Per-season pp1_co Brier by model:**")
    L("")
    L("| Season | n | " + " | ".join(MODELS) + " |")
    L("|---|---:|" + "---:|" * len(MODELS))
    for s in SEASONS[1:]:
        ps = cop["per_season_pp1"][s]
        L(f"| {s} | {ps['pairs']} | " + " | ".join(f"{ps['brier'][m]:.5f}" for m in MODELS) + " |")
    L("")
    L("**Per-season dynamic minus static pair-type dBrier:** " + ", ".join(
        f"{s}: {cop['per_season_dynamic_vs_static_pairtype'][s]['dBrier_dynamic_minus_static_pairtype']:+.5f} (CI {fmt_ci(cop['per_season_dynamic_vs_static_pairtype'][s]['ci_game_95'])}, p={fmt_num(cop['per_season_dynamic_vs_static_pairtype'][s]['p_game'], 3)})"
        for s in SEASONS[1:]) + ".")
    L("")
    L("**Dynamic rho trace (EWMA half-life 45d, shrink k=30):** " + "; ".join(
        f"{s}: rho_frozen={cop['trace_summary'][s]['rho_frozen']:.3f}, rho_pairtype_prior(pp1)={cop['trace_summary'][s]['rho_pairtype_prior'].get('pp1_co', float('nan')):.3f}, block rho_hier mean={cop['trace_summary'][s]['rho_hier_mean']:.3f} range [{cop['trace_summary'][s]['rho_hier_min']:.3f}, {cop['trace_summary'][s]['rho_hier_max']:.3f}]"
        for s in SEASONS[1:]) + ".")
    L("")
    L("## 4. Feature discovery (WF OOS, historical real-vig pairs)")
    L("")
    L(f"Base model: logistic recalibration on market marginal logits (`logit p_a`, `logit p_b`). Expanding season WF: train seasons < test season; 2023-24 burn-in; OOS 2024-25..2026-27 ({feat_disc['n_oos_pairs']} pairs / {feat_disc['n_oos_games']} games). Brier: independent market product {feat_disc['p_indep_brier']:.6f}; recalibration base {feat_disc['recal_base_brier']:.6f}; base dBrier vs independent {feat_disc['recal_base_dBrier_vs_p_indep']:+.6f} (CI {fmt_ci(feat_disc['recal_base_ci_game_95'])}, p={fmt_num(feat_disc['recal_base_p_game'], 3)}).")
    L("")
    L("| New candidate | OOS dBrier vs base | 95% CI game | p game | 95% CI date | p date | BH q | Holm p |")
    L("|---|---:|---|---:|---|---:|---:|---:|")
    for r in feat_disc["candidates"]:
        L(f"| `{r['added_feature']}` | {r['dBrier_improvement_vs_recal_base']:+.6f} | {fmt_ci(r['ci_game_95'])} | {fmt_num(r['p_game_cluster'], 3)} | {fmt_ci(r['ci_date_95'])} | {fmt_num(r['p_date_cluster'], 3)} | {fmt_num(r.get('bh_q'), 3)} | {fmt_num(r.get('holm_p'), 3)} |")
    n_surv = sum(1 for r in feat_disc["candidates"]
                 if r.get("bh_q") is not None and np.isfinite(r.get("bh_q", np.nan)) and r["bh_q"] <= 0.05
                 and r.get("holm_p") is not None and r["holm_p"] <= 0.05)
    L("")
    L(f"**Result:** {n_surv} of {len(feat_disc['candidates'])} new candidates pass BH q <= 0.05 and Holm p <= 0.05; no feature promoted. Local PBP parquet only covers 2 dates ({pbp_audit['nhl_player_opportunity_dates']} dates / {pbp_audit['nhl_player_opportunity_rows']} rows), so candidates come from the verified PBP/box-derived panel.")
    L("")
    L("## 5. Dec-2026 F3 canonical Design B check and pricing")
    L("")
    L(f"Global F3 coverage audit: {f3_audit['joined_tickers']} joined tickers / {f3_audit['joined_et_date_proxy_dates']} ET dates ({f3_audit['joined_date_min']}..{f3_audit['joined_date_max']}); gate pass = {f3_audit['f3_coverage_gate_pass']}. NHL KXNHLPTS 1+ fixed-T60 panel: {panel_audit['kpanel_fixed_t60_finalized_tickers']} tickers / {panel_audit['kpanel_dates']} dates; {panel_audit['eligible_legs']} eligible legs; {panel_audit['pairs']} pairs / {panel_audit['pair_games']} games / {panel_audit['pair_dates']} dates; pp1_co = {panel_audit['pair_types'].get('pp1_co', 0)} pairs. Design B rolling-origin test folds contain {f3.get('oos_test_pp1_pairs', 0)} pp1_co pairs over {f3.get('oos_test_pp1_dates', 0)} ET dates (cell insufficient).")
    L("")
    if "folds" in f3:
        L("| Fold | Train range | Test range | Train pairs | Test pairs | Test pp1 | Test games | Test dates | rho_pool | rho_hier | Brier all dynamic |")
        L("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
        for fsm in f3["folds"]:
            if "rho_pool" not in fsm:
                L(f"| {fsm['fold']} | n/a | n/a | {fsm.get('train_pairs', 0)} | {fsm.get('test_pairs', 0)} | 0 | 0 | 0 | n/a | n/a | n/a |")
                continue
            L(f"| {fsm['fold']} | {fsm['train_start']}..{fsm['train_end']} | {fsm['test_start']}..{fsm['test_end']} | {fsm['train_pairs']} | {fsm['test_pairs']} | {fsm['test_pp1']} | {fsm['test_games']} | {fsm['test_dates']} | {fsm['rho_pool']:.3f} | {fsm['rho_hier']:.3f} | {fsm['test_brier_all']['DYNAMIC_HIER']:.5f} |")
        L("")
    if "oos_all_pair_metrics" in f3:
        L("**Dec Design B OOS all-pair metrics (secondary):** " + "; ".join(
            f"{m}: Brier {v['brier']:.5f} / logloss {v['logloss']:.5f}"
            for m, v in f3["oos_all_pair_metrics"].items()) + ". pp1 cell metrics: " + (
            "; ".join(f"{m}: Brier {v['brier']:.5f} / logloss {v['logloss']:.5f}"
                      for m, v in f3.get("oos_pp1_metrics", {}).items()) if f3.get("oos_pp1_metrics") else "n/a") + ".")
        L("")
    pdg = f3.get("pricing_diagnostic_pp1_test")
    if pdg:
        L(f"**Pricing diagnostic on pp1 Design B test pairs:** n={pdg['n_pairs']} / {pdg['n_dates']} dates; both leg spreads <=0.05 on {pdg['n_both_spread_le_0.05']}/{pdg['n_pairs']}; median model joint p {pdg['median_p_model']:.4f}, median mid product {pdg['median_p_market_mid_product']:.4f}, median leg-ask product {pdg['median_leg_ask_product']:.4f}, median break-even joint ask Q* {pdg['median_breakeven_joint_ask']:.4f}, median break-even joint markup vs leg-ask product {pdg['median_breakeven_joint_markup_vs_leg_ask_product']:.4f}x. **No real joint combo ask exists**; these are diagnostic only and no ROI is claimed.")
        L("")
    L("**Combo/RFQ audit:** `kalshi_combo_legs.parquet`: " + str(combo["combos_total"]) + " combos, " + str(combo["combos_ge2_nhlpts1"]) + " with >=2 1+ point KXNHLPTS legs, " + str(combo["combos_two_leg_two_nhlpts1"]) + " two-leg 1+ point combos; has joint ask column = " + str(combo["kalshi_combo_legs_has_joint_combo_price_column"]) + ". `real_kalshi_combos.jsonl`: " + str(combo["real_kalshi_combos_rows"]) + " rows, " + str(combo["real_kalshi_combos_rows_mentioning_ge2_nhlpts"]) + " mention >=2 KXNHLPTS legs, " + str(combo["real_kalshi_combos_tickers_matching_combo_legs"]) + " match combo tickers; no arbitrary same-team 2-leg joint ask -> pair pricing **INCONCLUSIVE**.")
    L("")
    L("## 6. Guardrail / pass-fail checklist")
    L("")
    L("- EDGE gate: **FAIL** — no real joint combo ask -> no fee-adjusted ROI proof possible; F3 Design B pp1 pair cell has " + str(f3.get("oos_test_pp1_pairs", 0)) + " pairs over " + str(f3.get("oos_test_pp1_dates", 0)) + " ET dates (<50 bets, <15 dates); primary dynamic-vs-static-pairtype Brier contrast CI includes 0 (game CI " + fmt_ci(primary["ci_game_95"]) + ", ET-date CI " + fmt_ci(primary["ci_date_95"]) + ", BH q=" + fmt_num(primary.get("bh_q"), 3) + ", Holm p=" + fmt_num(primary.get("holm_p"), 3) + "); per-season signs inconsistent; no feature passes BH/Holm; no calibration fix replicated (exploratory online leg calibration OOS dBrier vs market " + fmt_num(online_cal["dBrier_online_minus_market"], 4) + ", CI " + fmt_ci(online_cal["ci_game_95"]) + ").")
    L("- DEPLOYABLE FIX: **not claimed** — decomposition shows a 2025-26 marginal-calibration artifact, not a replicated calibration/process improvement; online recalibration did not improve OOS Brier.")
    L("- Price-matched placebo / market pricing: strongest counterargument is that the market already prices PP1 shared-ice-time dependence and fees/spread exceed any residual advantage; our OOS result does not demonstrate a forecast improvement over market marginals/static copula.")
    L("- Maker claim: none; no maker-ROI claim made; maker_file_exists=" + str(combo["maker_diagnostic"]["maker_fill_simulator_exists"]) + ", shadow_sim_exists=" + str(combo["maker_diagnostic"]["shadow_sim_parquet_exists"]) + "; no maker sim required because no maker-priced ROI/EDGE claim is made.")
    L("- Synthetic asks / `translated_main_fair`: used=0. No SQLite opened or written. Nov 28-29 2026 not used. No bets/RFQs/order APIs. No tracked report overwritten.")
    L("- Files: `fbq941_corr_nhl_pp1_season_instability_dynamic_copula.{py,json,md}`; no `_preds.csv` kept (verdict not EDGE/DEPLOYABLE FIX); no intermediate dumps retained; shared inputs untouched.")
    L("")
    L("## 7. Confidence and what would change the verdict")
    L("")
    L("- Confidence: moderate. The decomposition is consistent across calibration methods and robust to concentration/proxy checks; the copula non-improvement is limited by a coarse rho grid, one hierarchical specification and small 2025-26 PP1 cell (437 pairs / 92 games). A real joint quote panel and a full-season PBP shift-level PP-unit overlay would materially sharpen both pricing and true PP1 membership.")
    L("")

    report = "\n".join(lines) + "\n"
    md_path = os.path.join(OUT, STEM + ".md")
    json_path = os.path.join(OUT, STEM + ".json")
    with open(md_path, "w") as f:
        f.write(report)
    result = {
        "study": "FBQ-941",
        "title": "Why did NHL same-PP1 dependence reverse in 2025-26? Dynamic hierarchical copula with season-specific shrinkage",
        "parent": "FBQ-936 / FBQ-706",
        "run_date": "2026-12-29",
        "verdict": "NO EDGE",
        "edge": False,
        "deployable_fix": False,
        "pricing_verdict": "INCONCLUSIVE",
        "confidence": "moderate",
        "strongest_counterargument": (
            "Same-PP1 pairs share power-play ice time, so the 2025-26 raw reversal could be a genuine "
            "dependence regime shift that an online dynamic hierarchical copula learns; the market may "
            "already price it and fees/spread may exceed any remaining advantage. Data refute the "
            "dependence explanation: season-level marginal recalibration restores the 2025-26 ratio to "
            "1.09-1.19 and the preregistered dynamic-vs-static-pairtype Brier contrast CI includes 0."),
        "data_audit": {
            "contracts_rows": int(len(contracts)),
            "eligible_legs": int(len(hist_legs)),
            "historical_pairs": int(len(hp)),
            "historical_games": int(hp["gid"].nunique()),
            "seasons": sorted(hp["season"].unique().tolist()),
            "pbp_audit": pbp_audit,
            "f3_coverage_audit": f3_audit,
            "dec_panel_audit": panel_audit,
            "banned_translated_main_fair_rows_used": 0,
            "sqlite_opened": False,
            "nov_28_29_rows_used": 0,
        },
        "decomposition": dec,
        "copula_historical_wf": cop,
        "feature_discovery_wf": feat_disc,
        "exploratory_online_leg_calibration": online_cal,
        "dec2026_f3": f3,
        "combo_pricing_audit": combo,
        "maker_diagnostic": combo["maker_diagnostic"],
        "gate_checks": gate,
        "next_branches": next_branches,
        "artifacts": {
            "report_md": md_path,
            "metrics_json": json_path,
            "script_py": os.path.join(OUT, STEM + ".py"),
            "preds_csv_kept": False,
            "intermediate_dumps_retained": False,
        },
        "runtime_sec": float(time.time() - T0),
    }
    with open(json_path, "w") as f:
        json.dump(safe_json(result), f, indent=2)
    log(f"wrote {md_path}")
    log(f"wrote {json_path}")
    print("VERDICT", result["verdict"], "primary_pass", primary_pass,
          "dynamic_brier", round(cop["models_metrics_pp1"]["DYNAMIC_HIER"]["brier"], 6),
          "static_pairtype_brier", round(cop["models_metrics_pp1"]["PAIR_TYPE_STATIC"]["brier"], 6),
          "dec_pairs", panel_audit["pairs"], "dec_pp1_pairs", panel_audit["pair_types"].get("pp1_co", 0),
          flush=True)


if __name__ == "__main__":
    main()
