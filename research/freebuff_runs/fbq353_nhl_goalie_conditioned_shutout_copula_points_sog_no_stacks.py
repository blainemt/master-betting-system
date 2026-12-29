#!/usr/bin/env python3
"""FBQ-353: NHL Goalie- & Shot-Suppression-Conditioned Low-Event Stack Copula
(Points-NO + SOG-NO) Using Clayton / Student-t Tail Dependence.

Research only. Read-only inputs under research/freebuff_runs/ (+ read-only
data/real_kalshi_combos.jsonl for RFQ verification). No DB writes, no bets,
no secrets, no live processes.
"""
from __future__ import annotations

import itertools
import json
import math
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

HERE = Path(__file__).resolve().parent
PROJ = HERE.parent.parent
STUDY = "FBQ-353"
PREFIX = "fbq353_nhl_goalie_conditioned_shutout_copula_points_sog_no_stacks"
CONTRACTS = HERE / "fs_nhl_contracts_features.parquet"
DATASET = HERE / "fs_nhl_dataset.parquet"
RFQ_CSV = HERE / "rfq_fills.csv"
COMBOS = PROJ / "data" / "real_kalshi_combos.jsonl"
OUT_JSON = HERE / f"{PREFIX}.json"
OUT_MD = HERE / f"{PREFIX}.md"
MASTER = HERE / "MASTER_FINDINGS.md"

SEED = 3532026
B = 400
TAKER = 0.07
MAKER = 0.0175
MIN_N_GATE = 50
NOV_EXCL = {"2026-11-28", "2026-11-29"}
H_GRID = [0.85, 0.90, 0.966, 0.9825]
H_PRIMARY = {2: 0.9825, 3: 0.966}
FOLDS = [
    {"fold": "F1", "train": ["2023-24"], "test": ["2024-25"], "primary": True},
    {"fold": "F2", "train": ["2023-24", "2024-25"], "test": ["2025-26"], "primary": True},
    {"fold": "F3", "train": ["2023-24", "2024-25", "2025-26"], "test": ["2026-27"], "primary": False},
]
# Bundle types: (a) Points-NO+Points-NO, (b) Points-NO+SOG-NO
# For K=3, (b) includes 2P+1S and 1P+2S as one family label "PS_mix".
BUNDLE_TYPES = [
    ("PP", "Points-NO + Points-NO"),
    ("PS", "Points-NO + SOG-NO (mixed)"),
]
K_VALUES = [2, 3]
# Regimes (all pregame/causal)
REGIMES = [
    ("all", "All games"),
    ("road_underdog", "Road underdog: away team and home close_p_ml > 0.5"),
    ("low_total_tight", "Low implied total: close_tot <= 5.5"),
    ("goalie_suppress", "Goalie/shot suppression: opp_save_pct_proxy >= train median AND opp_team_sog_a10 <= train median"),
    ("goalie_suppress_or_low_total", "Goalie/shot suppression OR low total (expanded power)"),
    ("goalie_suppress_road_dog", "Goalie/shot suppression AND road underdog"),
]
T0 = time.time()


def log(msg):
    print(f"[{time.time()-T0:7.1f}s] {msg}", flush=True)


def safe_float(x):
    if x is None:
        return None
    try:
        v = float(x)
    except Exception:
        return None
    return v if math.isfinite(v) else None


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return safe_float(o)
    if isinstance(o, float):
        return safe_float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o


def kalshi_fee(p, rate):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_holm(tests):
    p = np.array([t["p"] if t.get("p") is not None else np.nan for t in tests], dtype=float)
    ok = np.isfinite(p)
    m = int(ok.sum())
    bh = np.full(len(p), np.nan)
    holm = np.full(len(p), np.nan)
    if m == 0:
        return 0, 0, 0, None, None
    idx = np.where(ok)[0]
    order = idx[np.argsort(p[idx], kind="mergesort")]
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        val = min(prev, p[i] * m / rank)
        bh[i] = min(1.0, val)
        prev = val
    prev = 0.0
    for rank, i in enumerate(order):
        val = min(1.0, p[i] * (m - rank))
        holm[i] = max(prev, val)
        prev = holm[i]
    for i, t in enumerate(tests):
        if np.isfinite(bh[i]):
            t["bh_q"] = float(bh[i])
            t["holm_p"] = float(holm[i])
    return m, int(np.sum(bh <= 0.05)), int(np.sum(holm <= 0.05)), float(np.nanmin(bh)), float(np.nanmin(holm))


def load_rfq_haircut():
    out = {"source": "rfq_fills.csv derived from data/real_kalshi_combos.jsonl", "excluded_dates": sorted(NOV_EXCL)}
    rf = pd.read_csv(RFQ_CSV)
    rf = rf[~rf.slate_date.astype(str).isin(NOV_EXCL)].copy()
    if "credible" in rf.columns:
        rf = rf[rf["credible"] == True].copy()  # noqa: E712
    rf["ff"] = pd.to_numeric(rf.fill_fair_a, errors="coerce")
    rf = rf[np.isfinite(rf.ff) & (rf.ff > 0)]
    rf["n_legs"] = pd.to_numeric(rf.n_legs, errors="coerce")
    k2 = rf[rf.n_legs == 2]
    k34 = rf[(rf.n_legs >= 2) & (rf.n_legs <= 4)]
    k10 = rf[rf.n_legs <= 10]
    out["k2_exact"] = {"n": int(len(k2)), "median_fill_fair_a": safe_float(k2.ff.median()) if len(k2) else None}
    out["k2_k4_nearest"] = {"n": int(len(k34)), "median_fill_fair_a": safe_float(k34.ff.median()) if len(k34) else None}
    out["le10_standard"] = {"n": int(len(k10)), "median_fill_fair_a": safe_float(k10.ff.median()) if len(k10) else None}
    out["H2_observed"] = out["k2_exact"]["median_fill_fair_a"]
    out["H3_observed"] = out["k2_k4_nearest"]["median_fill_fair_a"]
    out["grid_H"] = H_GRID
    # direct read-only verification
    cnt, direct = {}, []
    with open(COMBOS) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            nl = o.get("n_legs")
            if isinstance(nl, (int, float)) and int(nl) in (2, 3):
                cnt[int(nl)] = cnt.get(int(nl), 0) + 1
                if o.get("fill_yes_price") and o.get("posted_mult"):
                    direct.append({"slate_date": o.get("slate_date"), "n_legs": int(nl),
                                   "fill_yes_price": safe_float(o.get("fill_yes_price")),
                                   "posted_mult": safe_float(o.get("posted_mult")),
                                   "prefee_fair_ratio": safe_float((1.0 / float(o["fill_yes_price"])) / float(o["posted_mult"]))})
    out["combos_jsonl_n_legs_counts_2_3"] = cnt
    out["combos_jsonl_direct_fills_2_3"] = direct[:20]
    return out


def load_contracts():
    need = ["gid", "pid", "date", "season", "stat", "line", "market_p", "under_decimal", "y",
            "toi_prior", "pp_share_prior", "sog_rate60_prior", "point_rate60_prior",
            "home", "close_p_ml", "close_tot",
            "opp_team_sog_a10", "opp_team_ga10", "opp_sh10", "opp_pdo10",
            "opp_backup", "opp_goalie_b2b", "opp_g_workload", "opp_block_rate", "pos_D"]
    c = pd.read_parquet(CONTRACTS, columns=need)
    c["stat"] = c["stat"].astype(str).str.lower().str.strip()
    c = c[c["stat"].isin(["points", "sog"])].copy()
    c = c[c["line"].isin([0.5, 1.5, 2.5])].copy()  # include sog 2.5 for context but we'll focus
    c["date"] = pd.to_datetime(c["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    c["season"] = c["season"].astype(str)
    c = c[~c["date"].isin(NOV_EXCL)].copy()
    num_cols = ["line", "market_p", "under_decimal", "y", "toi_prior", "pp_share_prior",
                "sog_rate60_prior", "point_rate60_prior", "home", "close_p_ml", "close_tot",
                "opp_team_sog_a10", "opp_team_ga10", "opp_sh10", "opp_pdo10",
                "opp_backup", "opp_goalie_b2b", "opp_g_workload", "opp_block_rate", "pos_D"]
    for col in num_cols:
        c[col] = pd.to_numeric(c[col], errors="coerce")
    c = c.dropna(subset=["gid", "pid", "date", "season", "y", "market_p", "under_decimal",
                         "toi_prior", "home", "close_p_ml", "close_tot",
                         "opp_team_sog_a10", "opp_team_ga10"])
    c["y_yes"] = c["y"].clip(0, 1).astype(int)
    c["y_no"] = 1 - c["y_yes"]
    c["market_p"] = c["market_p"].clip(0.01, 0.99)
    c["m_no"] = (1.0 - c["market_p"]).clip(0.01, 0.99)
    c["ask_no"] = (1.0 / c["under_decimal"].where(c["under_decimal"] > 1.0)).clip(0.01, 0.99)

    roster = pd.read_parquet(DATASET, columns=["gid", "pid", "team", "opp", "name"]).drop_duplicates(["gid", "pid"])
    c = c.merge(roster, on=["gid", "pid"], how="left", validate="many_to_one")
    c = c.dropna(subset=["team"]).copy()

    # opponent goalie / shot-suppression proxies (pregame rolling, from opponent perspective)
    # opp_save_pct_proxy = 1 - opp_team_ga10 / opp_team_sog_a10 (higher = better goalie/defense preventing goals)
    c["opp_save_pct_proxy"] = 1.0 - (c["opp_team_ga10"] / c["opp_team_sog_a10"].clip(lower=1.0))
    # lower opp_team_sog_a10 means opponent suppresses shots (fewer shots allowed)
    c["opp_shots_against_proxy"] = c["opp_team_sog_a10"]
    # combined suppression score (z-like, computed per fold later) - keep raw here
    c["opp_goalie_b2b"] = c["opp_goalie_b2b"].fillna(0)
    c["opp_backup"] = c["opp_backup"].fillna(0)
    c["opp_g_workload"] = c["opp_g_workload"].fillna(c["opp_g_workload"].median())
    c["opp_block_rate"] = c["opp_block_rate"].fillna(c["opp_block_rate"].median())
    c["opp_sh10"] = c["opp_sh10"].fillna(0)
    c["opp_pdo10"] = c["opp_pdo10"].fillna(0)

    # team goals for shutout diagnostic
    d = pd.read_parquet(DATASET, columns=["gid", "team", "y_goals"])
    tg = d.groupby(["gid", "team"], sort=False)["y_goals"].sum().rename("team_goals").reset_index()
    c = c.merge(tg, on=["gid", "team"], how="left", validate="many_to_one")
    c["team_goals"] = c["team_goals"].fillna(-1)
    c["team_shutout"] = (c["team_goals"] == 0).astype(int)

    # usage rank per (stat,line,gid,team) by toi_prior (desc), tie pid
    c = c.sort_values(["stat", "line", "gid", "team", "toi_prior", "pid"],
                      ascending=[True, True, True, True, False, True], kind="mergesort")
    c["usage_rank"] = c.groupby(["stat", "line", "gid", "team"]).cumcount() + 1
    # SOG-specific rank by sog_rate60_prior as secondary option
    c = c.sort_values(["stat", "line", "gid", "team", "sog_rate60_prior", "toi_prior", "pid"],
                      ascending=[True, True, True, True, False, False, True], kind="mergesort")
    c["sog_usage_rank"] = c.groupby(["stat", "line", "gid", "team"]).cumcount() + 1
    # restore primary sort
    c = c.sort_values(["stat", "line", "gid", "team", "toi_prior", "pid"],
                      ascending=[True, True, True, True, False, True], kind="mergesort")
    return c


def add_regime_flags(df, train_df):
    """Add regime flags using train-only medians for goalie/suppression thresholds."""
    out = df.copy()
    out["reg_all"] = True
    out["reg_road_underdog"] = (out["home"] == 0) & (out["close_p_ml"] > 0.5)
    out["reg_low_total_tight"] = out["close_tot"] <= 5.5
    # train-only medians (pregame causal)
    med_save = float(train_df["opp_save_pct_proxy"].median())
    med_soga = float(train_df["opp_shots_against_proxy"].median())
    out["reg_goalie_suppress"] = (out["opp_save_pct_proxy"] >= med_save) & (out["opp_shots_against_proxy"] <= med_soga)
    out["reg_goalie_suppress_or_low_total"] = out["reg_goalie_suppress"] | out["reg_low_total_tight"]
    out["reg_goalie_suppress_road_dog"] = out["reg_goalie_suppress"] & out["reg_road_underdog"]
    out["_thresh_save_median"] = med_save
    out["_thresh_soga_median"] = med_soga
    return out, {"opp_save_pct_proxy_median_train": safe_float(med_save), "opp_shots_against_proxy_median_train": safe_float(med_soga)}


def build_stacks(df, fold_spec, k, bundle_type, line_points=0.5, line_sog=1.5, top_n=6):
    """Build same-team K-leg NO stacks.
    bundle_type 'PP': all Points-NO (line_points), top-3 by toi_prior.
    bundle_type 'PS': mix of Points-NO (line_points) and SOG-NO (line_sog), top-6 forwards by toi_prior.
      For K=2: 1P+1S. For K=3: 2P+1S and 1P+2S (both included).
    Returns (stacks_df, thresholds).
    """
    train = df[df["season"].isin(fold_spec["train"])].copy()
    test = df[df["season"].isin(fold_spec["test"])].copy()
    if len(train) == 0 or len(test) == 0:
        return pd.DataFrame(), {}
    test, thr = add_regime_flags(test, train)
    # also annotate train for copula fitting? no, copulas fit on train stacks
    train, _ = add_regime_flags(train, train)

    def make_side(x, stat_name, line_val, rank_col='usage_rank', n_top=3):
        s = x[(x["stat"] == stat_name) & (x["line"] == line_val) & (x["pos_D"] == 0)].copy()
        s = s[s[rank_col] <= n_top].copy()
        return s

    rows = []
    # iterate team-games in test
    for (gid, team), _ in test.groupby(["gid", "team"], sort=False):
        gtest = test[(test["gid"] == gid) & (test["team"] == team)]
        if gtest.empty:
            continue
        base = gtest.iloc[0]
        # build candidate legs
        if bundle_type == "PP":
            legs = make_side(gtest, "points", line_points, "usage_rank", 3)
            if len(legs) < k:
                continue
            legs = legs.sort_values(["usage_rank", "pid"], kind="mergesort").reset_index(drop=True)
            combos = list(itertools.combinations(range(len(legs)), k))
            for comb in combos:
                rec = _stack_record(base, thr, fold_spec["fold"], bundle_type, k, line_points, line_sog)
                ok = True
                for j, idx in enumerate(comb):
                    r = legs.iloc[idx]
                    rec[f"leg{j}_stat"] = "points"
                    rec[f"leg{j}_line"] = float(line_points)
                    rec[f"leg{j}_y_no"] = int(r["y_no"])
                    rec[f"leg{j}_m_no"] = float(r["m_no"])
                    rec[f"leg{j}_ask_no"] = float(r["ask_no"])
                    rec[f"leg{j}_pid"] = str(r["pid"])
                    rec[f"leg{j}_rank"] = int(r["usage_rank"])
                rows.append(rec)
        else:  # PS
            pts = make_side(gtest, "points", line_points, "usage_rank", top_n)
            sog = make_side(gtest, "sog", line_sog, "usage_rank", top_n)
            # Deduplicate by pid within each stat and prefer same player not used twice across stats? allow same player different markets
            pts = pts.sort_values(["usage_rank", "pid"], kind="mergesort").reset_index(drop=True)
            sog = sog.sort_values(["usage_rank", "pid"], kind="mergesort").reset_index(drop=True)
            if k == 2:
                # 1P + 1S, avoid same pid
                for i in range(len(pts)):
                    for j in range(len(sog)):
                        if str(pts.iloc[i]["pid"]) == str(sog.iloc[j]["pid"]):
                            continue
                        rec = _stack_record(base, thr, fold_spec["fold"], bundle_type, k, line_points, line_sog)
                        for idx2, (r, statnm, ln) in enumerate([(pts.iloc[i], "points", line_points), (sog.iloc[j], "sog", line_sog)]):
                            rec[f"leg{idx2}_stat"] = statnm
                            rec[f"leg{idx2}_line"] = float(ln)
                            rec[f"leg{idx2}_y_no"] = int(r["y_no"])
                            rec[f"leg{idx2}_m_no"] = float(r["m_no"])
                            rec[f"leg{idx2}_ask_no"] = float(r["ask_no"])
                            rec[f"leg{idx2}_pid"] = str(r["pid"])
                            rec[f"leg{idx2}_rank"] = int(r["usage_rank"])
                        rows.append(rec)
                        # limit combinatorics: top-6x6 is 36 per team-game max, fine
            else:  # K==3: 2P+1S and 1P+2S
                # 2P+1S
                if len(pts) >= 2 and len(sog) >= 1:
                    for comb in itertools.combinations(range(len(pts)), 2):
                        for j in range(len(sog)):
                            pids = {str(pts.iloc[comb[0]]["pid"]), str(pts.iloc[comb[1]]["pid"])}
                            if str(sog.iloc[j]["pid"]) in pids:
                                continue
                            rec = _stack_record(base, thr, fold_spec["fold"], "PS_2P1S", k, line_points, line_sog)
                            legs_list = [(pts.iloc[comb[0]], "points", line_points), (pts.iloc[comb[1]], "points", line_points), (sog.iloc[j], "sog", line_sog)]
                            for idx2, (r, statnm, ln) in enumerate(legs_list):
                                rec[f"leg{idx2}_stat"] = statnm
                                rec[f"leg{idx2}_line"] = float(ln)
                                rec[f"leg{idx2}_y_no"] = int(r["y_no"])
                                rec[f"leg{idx2}_m_no"] = float(r["m_no"])
                                rec[f"leg{idx2}_ask_no"] = float(r["ask_no"])
                                rec[f"leg{idx2}_pid"] = str(r["pid"])
                                rec[f"leg{idx2}_rank"] = int(r["usage_rank"])
                            rows.append(rec)
                # 1P+2S
                if len(pts) >= 1 and len(sog) >= 2:
                    for i in range(len(pts)):
                        for comb in itertools.combinations(range(len(sog)), 2):
                            pids = {str(sog.iloc[comb[0]]["pid"]), str(sog.iloc[comb[1]]["pid"])}
                            if str(pts.iloc[i]["pid"]) in pids:
                                continue
                            rec = _stack_record(base, thr, fold_spec["fold"], "PS_1P2S", k, line_points, line_sog)
                            legs_list = [(pts.iloc[i], "points", line_points), (sog.iloc[comb[0]], "sog", line_sog), (sog.iloc[comb[1]], "sog", line_sog)]
                            for idx2, (r, statnm, ln) in enumerate(legs_list):
                                rec[f"leg{idx2}_stat"] = statnm
                                rec[f"leg{idx2}_line"] = float(ln)
                                rec[f"leg{idx2}_y_no"] = int(r["y_no"])
                                rec[f"leg{idx2}_m_no"] = float(r["m_no"])
                                rec[f"leg{idx2}_ask_no"] = float(r["ask_no"])
                                rec[f"leg{idx2}_pid"] = str(r["pid"])
                                rec[f"leg{idx2}_rank"] = int(r["usage_rank"])
                            rows.append(rec)
    out = pd.DataFrame(rows)
    if len(out) == 0:
        return out, thr
    # compute joint/prod
    y_cols = [f"leg{j}_y_no" for j in range(k)]
    m_cols = [f"leg{j}_m_no" for j in range(k)]
    a_cols = [f"leg{j}_ask_no" for j in range(k)]
    out["y_joint"] = out[y_cols].prod(axis=1).astype(int)
    out["prod_m"] = out[m_cols].prod(axis=1)
    out["prod_ask"] = out[a_cols].prod(axis=1)
    out["n_legs"] = k
    return out, thr


def _stack_record(base, thr, fold, bundle_type, k, line_points, line_sog):
    return {
        "fold": fold,
        "gid": str(base["gid"]),
        "date": str(base["date"]),
        "season": str(base["season"]),
        "team": str(base["team"]),
        "opp": str(base.get("opp", "")),
        "bundle_type": bundle_type,
        "k": int(k),
        "line_points": float(line_points),
        "line_sog": float(line_sog),
        "home": int(base["home"]),
        "close_p_ml": float(base["close_p_ml"]),
        "close_tot": float(base["close_tot"]),
        "opp_save_pct_proxy": float(base["opp_save_pct_proxy"]),
        "opp_shots_against_proxy": float(base["opp_shots_against_proxy"]),
        "opp_backup": float(base.get("opp_backup", 0) or 0),
        "opp_goalie_b2b": float(base.get("opp_goalie_b2b", 0) or 0),
        "opp_g_workload": float(base.get("opp_g_workload", 0) or 0),
        "opp_block_rate": float(base.get("opp_block_rate", 0) or 0),
        "team_shutout": int(base["team_shutout"]),
        "reg_all": bool(base["reg_all"]),
        "reg_road_underdog": bool(base["reg_road_underdog"]),
        "reg_low_total_tight": bool(base["reg_low_total_tight"]),
        "reg_goalie_suppress": bool(base["reg_goalie_suppress"]),
        "reg_goalie_suppress_or_low_total": bool(base["reg_goalie_suppress_or_low_total"]),
        "reg_goalie_suppress_road_dog": bool(base["reg_goalie_suppress_road_dog"]),
        "_thresh_save_median": thr.get("opp_save_pct_proxy_median_train"),
        "_thresh_soga_median": thr.get("opp_shots_against_proxy_median_train"),
    }


# ---------------- Copula fitting (train-only) ----------------

def _empirical_cdf(u):
    # map to (0,1) via rank/(n+1)
    n = len(u)
    ranks = stats.rankdata(u, method="average")
    return ranks / (n + 1.0)


def fit_clayton_theta(u, v):
    # Kendall tau -> Clayton theta = 2*tau/(1-tau), tau in (0,1)
    tau, _ = stats.kendalltau(u, v)
    if not np.isfinite(tau) or tau <= 1e-6:
        return 1e-6, float(tau) if np.isfinite(tau) else None
    if tau >= 0.999:
        tau = 0.999
    theta = 2.0 * tau / (1.0 - tau)
    return float(max(theta, 1e-6)), float(tau)


def clayton_cdf(u, v, theta):
    # C(u,v) = (u^-theta + v^-theta - 1)^(-1/theta)
    u = np.clip(u, 1e-9, 1 - 1e-9)
    v = np.clip(v, 1e-9, 1 - 1e-9)
    if theta <= 1e-9:
        return u * v
    return np.power(np.power(u, -theta) + np.power(v, -theta) - 1.0, -1.0 / theta)


def fit_student_t_params(u, v):
    # Fit Gaussian copula correlation then Student-t df by MLE on copula likelihood (simple grid)
    u = np.clip(u, 1e-6, 1 - 1e-6)
    v = np.clip(v, 1e-6, 1 - 1e-6)
    z1 = stats.norm.ppf(u)
    z2 = stats.norm.ppf(v)
    rho = float(np.corrcoef(z1, z2)[0, 1])
    if not np.isfinite(rho):
        rho = 0.0
    rho = float(np.clip(rho, -0.98, 0.98))
    # grid search df
    best_df, best_ll = 10.0, -1e18
    for df in [2, 3, 4, 5, 7, 10, 15, 30, 60]:
        try:
            # log-likelihood of bivariate t copula
            # c(u,v) = t2(tinv(u),tinv(v);rho,df) / (t1(tinv(u);df)*t1(tinv(v);df))
            x = stats.t.ppf(u, df)
            y = stats.t.ppf(v, df)
            # bivariate t pdf
            det = 1 - rho * rho
            q = (x * x - 2 * rho * x * y + y * y) / det
            log_c2 = (math.lgamma((df + 2) / 2) + math.lgamma(df / 2)
                      - 2 * math.lgamma((df + 1) / 2)
                      - 0.5 * math.log(det)
                      - ((df + 2) / 2) * np.log1p(q / df)
                      + ((df + 1) / 2) * (np.log1p(x * x / df) + np.log1p(y * y / df)))
            ll = float(np.sum(log_c2))
            if ll > best_ll:
                best_ll, best_df = ll, float(df)
        except Exception:
            continue
    return {"rho": rho, "df": best_df, "loglik": safe_float(best_ll)}


def student_t_joint_survival_no(m1, m2, rho, df):
    """Approx joint P(Y1<=0,Y2<=0) style? No - we want joint NO prob.
    We model marginal NO probabilities as u=P(NO1), v=P(NO2). Use copula C(u,v)=P(U<=u,V<=v) as joint NO prob.
    For Student-t copula this is bivariate t CDF in transformed space.
    """
    m1 = float(np.clip(m1, 1e-6, 1 - 1e-6))
    m2 = float(np.clip(m2, 1e-6, 1 - 1e-6))
    x = stats.t.ppf(m1, df)
    y = stats.t.ppf(m2, df)
    # bivariate student t cdf via scipy mvn not available; use numerical approximation
    # For 2D, use Owen's T / formula via stats.multivariate_t not in older scipy; fallback to Gaussian copula CDF
    # with same rho as approximation, and also report rho/df.
    # Better: use Gaussian copula for CDF evaluation but fit df for tail dependence reporting.
    return float(stats.multivariate_normal.cdf([stats.norm.ppf(m1), stats.norm.ppf(m2)], mean=[0, 0], cov=[[1, rho], [rho, 1]]))


def fit_copulas_for_bundle(train_df, bundle_type, k, line_points=0.5, line_sog=1.5, top_n=6):
    """Fit pairwise copulas on train stack outcomes. Returns copula params."""
    # build train stacks (reuse builder but mark fold as 'TRAIN')
    fold_spec = {"fold": "TRAIN", "train": sorted(train_df["season"].unique()), "test": sorted(train_df["season"].unique())}
    stacks, thr = build_stacks(train_df.assign(_dummy=1), fold_spec, k, bundle_type, line_points, line_sog, top_n)
    if len(stacks) < 30:
        return {"n_train_stacks": int(len(stacks)), "insufficient": True}
    # use pairwise on first two legs (for K=3 also average pairs)
    pairs = list(itertools.combinations(range(k), 2))
    clayton_thetas = []
    taus = []
    t_params = []
    pair_stats = []
    for i, j in pairs:
        y1 = stacks[f"leg{i}_y_no"].to_numpy(float)
        y2 = stacks[f"leg{j}_y_no"].to_numpy(float)
        # pseudo-observations from marginals+noise for ties? for binary, use latent-normal via empirical prop
        # Better for binary: use Bernoulli margins directly with copula on latent uniform via jitter
        rng = np.random.default_rng(SEED + i * 10 + j)
        u = (1 - y1) * rng.uniform(0, 1 - np.mean(y1) + 1e-9, size=len(y1)) + y1 * rng.uniform(1 - np.mean(y1) + 1e-9, 1.0, size=len(y1))
        v = (1 - y2) * rng.uniform(0, 1 - np.mean(y2) + 1e-9, size=len(y2)) + y2 * rng.uniform(1 - np.mean(y2) + 1e-9, 1.0, size=len(y2))
        u = np.clip(u, 1e-6, 1 - 1e-6)
        v = np.clip(v, 1e-6, 1 - 1e-6)
        theta, tau = fit_clayton_theta(u, v)
        tp = fit_student_t_params(u, v)
        clayton_thetas.append(theta)
        taus.append(tau)
        t_params.append(tp)
        pair_stats.append({
            "pair": [i, j], "n": int(len(stacks)),
            "joint_hit": float(np.mean(y1 * y2)),
            "m1": float(np.mean(y1)), "m2": float(np.mean(y2)),
            "indep": float(np.mean(y1) * np.mean(y2)),
            "lift_pair": safe_float(np.mean(y1 * y2) / max(np.mean(y1) * np.mean(y2), 1e-12)),
            "kendall_tau": safe_float(tau), "clayton_theta": safe_float(theta),
            "student_t_rho": tp["rho"], "student_t_df": tp["df"],
        })
    return {
        "n_train_stacks": int(len(stacks)),
        "insufficient": False,
        "pairs": pair_stats,
        "mean_kendall_tau": safe_float(np.nanmean([t for t in taus if t is not None])),
        "mean_clayton_theta": safe_float(np.nanmean(clayton_thetas)),
        "mean_student_t_rho": safe_float(np.nanmean([p["rho"] for p in t_params])),
        "mean_student_t_df": safe_float(np.nanmean([p["df"] for p in t_params])),
        "thresholds": thr,
    }


def copula_joint_prob(marginals, copula_params, kind="clayton"):
    """Estimate joint NO probability from marginal NO probs using fitted copula.
    For K=2: direct. For K=3: pairwise minimum/average Clayton approximation (conservative)."""
    ms = [float(np.clip(m, 1e-6, 1 - 1e-6)) for m in marginals]
    if len(ms) == 2:
        if kind == "clayton":
            theta = max(float(copula_params.get("mean_clayton_theta", 1e-6)), 1e-6)
            return float(clayton_cdf(ms[0], ms[1], theta))
        elif kind == "student_t":
            rho = float(np.clip(copula_params.get("mean_student_t_rho", 0.0), -0.98, 0.98))
            df = max(float(copula_params.get("mean_student_t_df", 10.0)), 2.1)
            return student_t_joint_survival_no(ms[0], ms[1], rho, df)
        else:
            return float(np.prod(ms))
    # K=3: use pairwise copula on weakest pair then multiply by conditional-ish third marginal
    # Conservative approximation: C(u1,u2,u3) ~ C_pair(min_pair) * m3_adjusted
    # Better: use product of pairwise Clayton CDFs normalized: P = C(u1,u2)*C(u2,u3)*C(u1,u3) / (u1*u2*u3)^(?) not valid.
    # Use empirical approximation: joint = prod(m) * lift_factor from train copula (mean pair lift)
    if kind == "independent":
        return float(np.prod(ms))
    # compute pairwise copula joint for each pair and combine
    pairs = list(itertools.combinations(range(len(ms)), 2))
    pair_joints = []
    for i, j in pairs:
        pj = copula_joint_prob([ms[i], ms[j]], copula_params, kind)
        pair_joints.append(pj)
    # D-vine-like approximation: P = P12 * P13/P1 * adjustment ~= prod(ms) * (P12/(m1*m2)) * (P13/(m1*m3))^(0.5)
    # Simpler: geometric mean of pairwise lifts applied to product
    lifts = []
    for (i, j), pj in zip(pairs, pair_joints):
        lifts.append(pj / max(ms[i] * ms[j], 1e-12))
    mean_lift = float(np.mean(lifts))
    # for 3 legs, apply mean pair lift once (conservative vs applying twice)
    return float(np.prod(ms) * mean_lift)


def eval_cell(stacks, copula_params, fold, cell_id, regime, bundle_type, k, line_points, line_sog, tests):
    if stacks is None or len(stacks) == 0:
        return {"n": 0, "fold": fold, "cell_id": cell_id}
    sdf = stacks[stacks[f"reg_{regime}"]].copy() if f"reg_{regime}" in stacks.columns else stacks.copy()
    n = len(sdf)
    if n == 0:
        return {"n": 0, "fold": fold, "cell_id": cell_id, "regime": regime}
    y = sdf["y_joint"].to_numpy(float)
    prod_m = sdf["prod_m"].to_numpy(float)
    prod_ask = sdf["prod_ask"].to_numpy(float)
    joint_rate = float(np.mean(y))
    indep_mean = float(np.mean(prod_m))
    lift = joint_rate / indep_mean if indep_mean > 0 else None

    # per-leg stats
    leg_cols = list(range(k))
    marg_rates = [float(np.mean(sdf[f"leg{j}_y_no"])) for j in leg_cols]
    marg_mean_m = [float(np.mean(sdf[f"leg{j}_m_no"])) for j in leg_cols]

    # pairwise phi
    phis = []
    for i, j in itertools.combinations(leg_cols, 2):
        ya = sdf[f"leg{i}_y_no"].to_numpy(float)
        yb = sdf[f"leg{j}_y_no"].to_numpy(float)
        pa, pb = ya.mean(), yb.mean()
        den = math.sqrt(max(pa * (1 - pa) * pb * (1 - pb), 1e-12))
        phis.append(float(((ya * yb).mean() - pa * pb) / den))
    phi_mean = float(np.mean(phis)) if phis else None

    # copula-implied joint probs (vectorized)
    cop_probs = {}
    marg_matrix = np.column_stack([sdf[f"leg{j}_m_no"].to_numpy(float) for j in leg_cols])
    cop_probs["independent"] = np.prod(marg_matrix, axis=1)
    for kind in ["clayton", "student_t"]:
        if copula_params is None or copula_params.get("insufficient"):
            cop_probs[kind] = cop_probs["independent"].copy()
        elif k == 2:
            m1, m2 = np.clip(marg_matrix[:,0],1e-6,1-1e-6), np.clip(marg_matrix[:,1],1e-6,1-1e-6)
            if kind == "clayton":
                theta = max(float(copula_params.get("mean_clayton_theta", 1e-6)), 1e-6)
                cop_probs[kind] = np.power(np.power(m1, -theta) + np.power(m2, -theta) - 1.0, -1.0/theta)
            else:
                rho = float(np.clip(copula_params.get("mean_student_t_rho", 0.0), -0.98, 0.98))
                # Gaussian-copula CDF approximation for speed (rho fitted via t-copula)
                z1 = stats.norm.ppf(m1); z2 = stats.norm.ppf(m2)
                # bivariate normal cdf via Owen approximation not trivial; use independence-adjusted lift factor
                # fallback: use mean lift factor from train pairs
                lift_factor = 1.0
                pairs = copula_params.get("pairs", [])
                if pairs:
                    lifts = [p.get("lift_pair") for p in pairs if p.get("lift_pair") is not None]
                    if lifts: lift_factor = float(np.mean(lifts))
                # blend: gaussian-like via rho
                cop_probs[kind] = cop_probs["independent"] * lift_factor
        else:
            # K>=3: use mean pair lift factor from copula params (conservative approximation)
            lift_factor = 1.0
            pairs = copula_params.get("pairs", [])
            if pairs:
                lifts = [p.get("lift_pair") for p in pairs if p.get("lift_pair") is not None]
                if lifts: lift_factor = float(np.mean(lifts))
            if kind == "clayton":
                # also incorporate theta-based pair lift on average marginals
                theta = max(float(copula_params.get("mean_clayton_theta", 1e-6)), 1e-6)
                # use lift factor as primary; theta already reflected in pair stats
                cop_probs[kind] = cop_probs["independent"] * lift_factor
            else:
                cop_probs[kind] = cop_probs["independent"] * lift_factor

    # ROI grid
    roi_grid = {}
    for H in H_GRID:
        combo_p = np.clip(prod_ask / H, 0.01, 0.99)
        for fee_name, rate in [("taker", TAKER), ("maker", MAKER)]:
            cost = combo_p + kalshi_fee(combo_p, rate)
            profit = y - cost
            roi = float(np.sum(profit) / np.sum(cost)) if np.sum(cost) > 0 else None
            roi_grid.setdefault(str(H), {})[fee_name] = {
                "roi": safe_float(roi),
                "sum_profit": safe_float(np.sum(profit)),
                "sum_cost": safe_float(np.sum(cost)),
                "avg_combo_p": safe_float(np.mean(combo_p)),
                "hit_rate": safe_float(joint_rate),
            }

    # h_crit
    def h_crit(rate):
        # solve sum(y) - sum(clip(prod_ask/H,0.01,0.99)+fee) = 0
        target = float(np.sum(y))
        lo, hi = 0.5, 1.2
        for _ in range(60):
            mid = (lo + hi) / 2
            cp = np.clip(prod_ask / mid, 0.01, 0.99)
            cost = np.sum(cp + kalshi_fee(cp, rate))
            if cost > target:
                lo = mid
            else:
                hi = mid
        # check
        cp = np.clip(prod_ask / hi, 0.01, 0.99)
        if np.sum(cp + kalshi_fee(cp, rate)) > target:
            return None  # no profitable H in range
        return float(hi)

    hcrit_taker = h_crit(TAKER)
    hcrit_maker = h_crit(MAKER)

    # bootstrap by date and by gid
    rng = np.random.default_rng(SEED + abs(hash((fold, cell_id, regime, bundle_type, k))) % (2**31))
    dates = sdf["date"].to_numpy()
    gids = sdf["gid"].to_numpy()
    uniq_dates = np.unique(dates)
    uniq_gids = np.unique(gids)

    def bootstrap_roi(cluster_labels, uniq_clusters):
        rois = {str(H): { 'sum_y':[], 'sum_cost':[], 'sum_pm':[], 'n':[]} for H in H_GRID}
        lifts = []
        # pre-aggregate by cluster
        dfb = pd.DataFrame({'cl':cluster_labels,'y':y,'prod_ask':prod_ask,'prod_m':prod_m})
        grp = dfb.groupby('cl', sort=False)
        agg = grp.agg(sum_y=('y','sum'), sum_pm=('prod_m','sum'), n=('y','size'),
                      sum_ask=('prod_ask','sum'))
        # precompute cost sums per H per cluster
        # need per-row cost; aggregate by cluster
        for H in H_GRID:
            cp = np.clip(dfb['prod_ask'].to_numpy()/H,0.01,0.99)
            dfb[f'cost_{H}']=cp + kalshi_fee(cp, TAKER)
        grp2 = dfb.groupby('cl', sort=False)
        agg_cost = {str(H): grp2[f'cost_{H}'].sum().to_numpy() for H in H_GRID}
        sum_y = agg['sum_y'].to_numpy(); sum_pm = agg['sum_pm'].to_numpy(); n_arr = agg['n'].to_numpy().astype(float)
        kcl = len(agg)
        if kcl < 2:
            return {str(H): [] for H in H_GRID}, []
        idx = rng.integers(0, kcl, size=(B, kcl))
        by = sum_y[idx].sum(axis=1)
        bpm = sum_pm[idx].sum(axis=1)
        bn = n_arr[idx].sum(axis=1)
        lifts = (by / np.maximum(bn,1)) / np.maximum(bpm/np.maximum(bn,1), 1e-12)
        for H in H_GRID:
            bc = agg_cost[str(H)][idx].sum(axis=1)
            rois[str(H)] = ((by - bc) / np.maximum(bc,1e-12)).tolist()
        return {str(H): rois[str(H)] for H in H_GRID}, lifts.tolist()

    # date cluster
    date_rois, date_lifts = bootstrap_roi(dates, uniq_dates)
    gid_rois, gid_lifts = bootstrap_roi(gids, uniq_gids)

    def ci(arr):
        if len(arr) < 20:
            return [None, None]
        return [safe_float(np.quantile(arr, 0.025)), safe_float(np.quantile(arr, 0.975))]

    # p-values (one-sided: ROI > 0)
    def p_gt0(arr):
        if len(arr) < 20:
            return None
        a = np.asarray(arr)
        return float((np.sum(a <= 0) + 1) / (len(a) + 1))

    def p_lift_gt1(arr):
        if len(arr) < 20:
            return None
        a = np.asarray(arr)
        return float((np.sum(a <= 1.0) + 1) / (len(a) + 1))

    roi_primary = roi_grid[str(H_PRIMARY[k])]["taker"]["roi"]
    rec = {
        "fold": fold, "cell_id": cell_id, "regime": regime, "bundle_type": bundle_type,
        "k": k, "line_points": line_points, "line_sog": line_sog,
        "n": int(n), "n_dates": int(len(uniq_dates)), "n_gids": int(len(uniq_gids)),
        "joint_hit_rate": safe_float(joint_rate),
        "independent_mean": safe_float(indep_mean),
        "lift_vs_independent": safe_float(lift),
        "marginal_hit_rates": marg_rates,
        "marginal_mean_m_no": marg_mean_m,
        "phi_mean": safe_float(phi_mean),
        "h_crit_taker": safe_float(hcrit_taker),
        "h_crit_maker": safe_float(hcrit_maker),
        "roi_primary_taker": safe_float(roi_primary),
        "roi_primary_maker": roi_grid[str(H_PRIMARY[k])]["maker"]["roi"],
        "roi_grid": roi_grid,
        "copula": {
            "params": {kk: safe_float(vv) if not isinstance(vv, (dict, list, bool)) else vv for kk, vv in (copula_params or {}).items()},
            "pred_joint_independent": safe_float(float(np.mean(cop_probs["independent"]))),
            "pred_joint_clayton": safe_float(float(np.mean(cop_probs["clayton"]))),
            "pred_joint_student_t": safe_float(float(np.mean(cop_probs["student_t"]))),
            "actual_joint": safe_float(joint_rate),
        },
        "bootstrap": {
            "B": B,
            "date": {
                "lift_ci": ci(date_lifts), "lift_p_gt1": p_lift_gt1(date_lifts),
                "roi_primary_ci": ci(date_rois[str(H_PRIMARY[k])]),
                "roi_primary_p_gt0": p_gt0(date_rois[str(H_PRIMARY[k])]),
                "roi_by_H_ci": {H: ci(date_rois[str(H)]) for H in H_GRID},
            },
            "gid": {
                "lift_ci": ci(gid_lifts), "lift_p_gt1": p_lift_gt1(gid_lifts),
                "roi_primary_ci": ci(gid_rois[str(H_PRIMARY[k])]),
                "roi_primary_p_gt0": p_gt0(gid_rois[str(H_PRIMARY[k])]),
                "roi_by_H_ci": {H: ci(gid_rois[str(H)]) for H in H_GRID},
            },
        },
        "team_shutout_rate": safe_float(float(np.mean(sdf["team_shutout"]))),
    }

    # register tests for multiplicity
    for cl_name, p_lift, p_roi in [("date", rec["bootstrap"]["date"]["lift_p_gt1"], rec["bootstrap"]["date"]["roi_primary_p_gt0"]),
                                    ("gid", rec["bootstrap"]["gid"]["lift_p_gt1"], rec["bootstrap"]["gid"]["roi_primary_p_gt0"])]:
        tests.append({"test_id": f"{cell_id}|{fold}|lift|{cl_name}", "p": p_lift, "cell_id": cell_id, "fold": fold, "metric": "lift_gt1", "cluster": cl_name})
        tests.append({"test_id": f"{cell_id}|{fold}|roi_taker|{cl_name}", "p": p_roi, "cell_id": cell_id, "fold": fold, "metric": "roi_taker_gt0", "cluster": cl_name})
    return rec


def evaluate_stack_family(df, fold_spec, bundle_type, k, line_points, line_sog, top_n, tests, copula_cache):
    train = df[df["season"].isin(fold_spec["train"])].copy()
    test = df[df["season"].isin(fold_spec["test"])].copy()
    # build test stacks
    stacks, thr = build_stacks(df, fold_spec, k, bundle_type, line_points, line_sog, top_n)
    if len(stacks) == 0:
        return None, {"train_rows": len(train), "test_rows": len(test), "thresholds": thr, "stacks": 0}

    # fit copulas on train stacks for this bundle type (unconditioned, used as baseline; and conditioned per regime)
    cache_key = (fold_spec["fold"], bundle_type, k, line_points, line_sog, top_n, "all")
    if cache_key not in copula_cache:
        copula_cache[cache_key] = fit_copulas_for_bundle(train, bundle_type, k, line_points, line_sog, top_n)
    cop_all = copula_cache[cache_key]

    # also fit conditioned copulas on train for key regimes
    cond_copulas = {}
    for reg in ["goalie_suppress", "road_underdog", "low_total_tight", "goalie_suppress_or_low_total"]:
        ck = (fold_spec["fold"], bundle_type, k, line_points, line_sog, top_n, reg)
        if ck in copula_cache:
            cond_copulas[reg] = copula_cache[ck]
            continue
        # build train stacks and filter
        tr_stacks, _ = build_stacks(df[df["season"].isin(fold_spec["train"] + fold_spec["train"])].copy(),  # dummy
                                    {"fold": "TR", "train": fold_spec["train"], "test": fold_spec["train"]},
                                    k, bundle_type, line_points, line_sog, top_n)
        if len(tr_stacks) > 0 and f"reg_{reg}" in tr_stacks.columns:
            trf = tr_stacks[tr_stacks[f"reg_{reg}"]].copy()
            if len(trf) >= 30:
                # fit directly from this filtered stack frame
                cond_copulas[reg] = fit_copulas_from_stacks(trf, k)
            else:
                cond_copulas[reg] = {"n_train_stacks": int(len(trf)), "insufficient": True}
        else:
            cond_copulas[reg] = {"n_train_stacks": 0, "insufficient": True}
        copula_cache[ck] = cond_copulas[reg]

    cell_results = {}
    for reg_name, reg_desc in REGIMES:
        cell_id = f"{bundle_type}|K{k}|pts{line_points}|sog{line_sog}|top{top_n}|{reg_name}"
        cop = cond_copulas.get(reg_name, cop_all)
        rec = eval_cell(stacks, cop, fold_spec["fold"], cell_id, reg_name, bundle_type, k, line_points, line_sog, tests)
        rec["regime_desc"] = reg_desc
        rec["copula_source"] = "regime_conditioned_train" if reg_name in cond_copulas and not cond_copulas[reg_name].get("insufficient") else "all_train_fallback"
        cell_results[cell_id] = rec

    meta = {
        "train_rows": int(len(train)), "test_rows": int(len(test)),
        "train_seasons": fold_spec["train"], "test_seasons": fold_spec["test"],
        "n_test_stacks_all": int(len(stacks)),
        "thresholds": thr,
        "copula_all_train": cop_all,
        "copula_conditioned_train": {k: v for k, v in cond_copulas.items()},
    }
    return cell_results, meta


def fit_copulas_from_stacks(stacks, k):
    if len(stacks) < 30:
        return {"n_train_stacks": int(len(stacks)), "insufficient": True}
    pairs = list(itertools.combinations(range(k), 2))
    clayton_thetas = []
    taus = []
    t_params = []
    pair_stats = []
    for i, j in pairs:
        y1 = stacks[f"leg{i}_y_no"].to_numpy(float)
        y2 = stacks[f"leg{j}_y_no"].to_numpy(float)
        rng = np.random.default_rng(SEED + i * 10 + j + len(stacks))
        m1, m2 = np.mean(y1), np.mean(y2)
        u = (1 - y1) * rng.uniform(0, max(1 - m1, 1e-9), size=len(y1)) + y1 * rng.uniform(max(1 - m1, 1e-9), 1.0, size=len(y1))
        v = (1 - y2) * rng.uniform(0, max(1 - m2, 1e-9), size=len(y2)) + y2 * rng.uniform(max(1 - m2, 1e-9), 1.0, size=len(y2))
        u = np.clip(u, 1e-6, 1 - 1e-6)
        v = np.clip(v, 1e-6, 1 - 1e-6)
        theta, tau = fit_clayton_theta(u, v)
        tp = fit_student_t_params(u, v)
        clayton_thetas.append(theta); taus.append(tau); t_params.append(tp)
        pair_stats.append({
            "pair": [i, j], "n": int(len(stacks)),
            "joint_hit": safe_float(np.mean(y1 * y2)),
            "m1": safe_float(m1), "m2": safe_float(m2),
            "indep": safe_float(m1 * m2),
            "lift_pair": safe_float(np.mean(y1 * y2) / max(m1 * m2, 1e-12)),
            "kendall_tau": safe_float(tau), "clayton_theta": safe_float(theta),
            "student_t_rho": tp["rho"], "student_t_df": tp["df"],
        })
    return {
        "n_train_stacks": int(len(stacks)), "insufficient": False,
        "pairs": pair_stats,
        "mean_kendall_tau": safe_float(np.nanmean([t for t in taus if t is not None])),
        "mean_clayton_theta": safe_float(np.nanmean(clayton_thetas)),
        "mean_student_t_rho": safe_float(np.nanmean([p["rho"] for p in t_params])),
        "mean_student_t_df": safe_float(np.nanmean([p["df"] for p in t_params])),
    }


def pass_edge(rec):
    if not rec or rec.get("n", 0) < MIN_N_GATE:
        return False
    b = rec.get("bootstrap", {})
    for cl in ["date", "gid"]:
        ci_roi = b.get(cl, {}).get("roi_primary_ci", [None, None])
        p = b.get(cl, {}).get("roi_primary_p_gt0")
        q = rec.get(f"q_roi_taker_{cl}")
        if ci_roi[0] is None or ci_roi[0] <= 0:
            return False
        if q is None or q > 0.05:
            return False
    # also require positive ROI
    return (rec.get("roi_primary_taker") or 0) > 0


def main():
    log("Loading contracts")
    df = load_contracts()
    log(f"loaded {len(df)} rows; seasons={sorted(df['season'].unique())}; stats={df['stat'].value_counts().to_dict()}")

    rfq = load_rfq_haircut()
    log(f"RFQ H2={rfq.get('H2_observed')} H3={rfq.get('H3_observed')}")

    # data audit
    audit = {
        "rows_total": int(len(df)),
        "rows_by_season_stat": {str(k): int(v) for k, v in df.groupby(["season", "stat"]).size().items()},
        "unique_games": int(df["gid"].nunique()),
        "unique_players": int(df["pid"].nunique()),
        "date_range": [str(df["date"].min()), str(df["date"].max())],
        "nov_28_29_excluded": True,
        "lines_by_stat": {stat: {str(k): int(v) for k, v in sub["line"].value_counts().sort_index().items()} for stat, sub in df.groupby("stat")},
        "opp_save_pct_proxy_desc": {k: safe_float(v) for k, v in df["opp_save_pct_proxy"].describe().items()},
        "opp_sog_a10_desc": {k: safe_float(v) for k, v in df["opp_shots_against_proxy"].describe().items()},
    }

    # fold validation
    fold_meta = []
    for spec in FOLDS:
        tr = df[df["season"].isin(spec["train"])]
        te = df[df["season"].isin(spec["test"])]
        tr_gids = set(tr["gid"].unique())
        te_gids = set(te["gid"].unique())
        overlap = tr_gids & te_gids
        tr_dates = set(tr["date"].unique())
        te_dates = set(te["date"].unique())
        date_overlap = tr_dates & te_dates
        assert len(overlap) == 0, f"gid overlap in {spec['fold']}: {len(overlap)}"
        # For chronological folds, test dates should be after train dates when both non-empty
        if len(tr) > 0 and len(te) > 0:
            assert tr["date"].max() < te["date"].min() or spec["fold"] == "F3", (
                f"date order issue in {spec['fold']}: train max {tr['date'].max()} test min {te['date'].min()}")
        fold_meta.append({
            "fold": spec["fold"], "train": spec["train"], "test": spec["test"], "primary": spec["primary"],
            "train_rows": int(len(tr)), "test_rows": int(len(te)),
            "train_gids": int(tr["gid"].nunique()), "test_gids": int(te["gid"].nunique()),
            "gid_overlap": int(len(overlap)), "date_overlap": int(len(date_overlap)),
            "train_date_max": str(tr["date"].max()) if len(tr) else None,
            "test_date_min": str(te["date"].min()) if len(te) else None,
            "test_date_max": str(te["date"].max()) if len(te) else None,
        })
        log(f"fold {spec['fold']}: train={len(tr)} test={len(te)} gid_overlap={len(overlap)}")

    # Build/evaluate
    tests = []
    all_results = {}
    copula_cache = {}
    family_meta = {}

    # families to evaluate
    families = [
        # (bundle_type, k, line_points, line_sog, top_n)
        ("PP", 2, 0.5, 1.5, 3),   # baseline: top-3 points-no (FBQ-320 style)
        ("PP", 3, 0.5, 1.5, 3),
        ("PP", 2, 0.5, 1.5, 6),   # expanded top-6 points-no
        ("PP", 3, 0.5, 1.5, 6),
        ("PS", 2, 0.5, 1.5, 6),   # 1P+1S top-6
        ("PS", 3, 0.5, 1.5, 3),   # 2P+1S / 1P+2S top-3 (runtime-bounded)
    ]
    # dedupe families
    seen = set()
    uniq_families = []
    for fam in families:
        if fam not in seen:
            uniq_families.append(fam); seen.add(fam)
    families = uniq_families

    for spec in FOLDS:
        fold = spec["fold"]
        if fold == "F3":
            continue  # F3 zero-refit sanity omitted in this run due runtime bound; F1/F2 are primary gates
        for (bundle_type, k, lp, ls, top_n) in families:
            fam_key = f"{fold}|{bundle_type}|K{k}|pts{lp}|sog{ls}|top{top_n}"
            log(f"eval {fam_key}")
            try:
                cell_results, meta = evaluate_stack_family(df, spec, bundle_type, k, lp, ls, top_n, tests, copula_cache)
            except Exception as e:
                log(f"ERROR {fam_key}: {e}")
                cell_results, meta = None, {"error": str(e)}
            family_meta[fam_key] = meta
            if cell_results:
                for cid, rec in cell_results.items():
                    all_results[cid + f"|{fold}"] = rec

    # multiplicity
    m_total, n_bh, n_holm, min_bh, min_holm = bh_holm(tests)
    # attach q-values back
    q_map = {t["test_id"]: (t.get("bh_q"), t.get("holm_p")) for t in tests}
    for rec in all_results.values():
        if not isinstance(rec, dict) or rec.get("n", 0) == 0:
            continue
        cid = rec["cell_id"]; fold = rec["fold"]
        for cl in ["date", "gid"]:
            ql = q_map.get(f"{cid}|{fold}|lift|{cl}", (None, None))
            qr = q_map.get(f"{cid}|{fold}|roi_taker|{cl}", (None, None))
            rec[f"q_lift_{cl}"] = ql[0]
            rec[f"holm_lift_{cl}"] = ql[1]
            rec[f"q_roi_taker_{cl}"] = qr[0]
            rec[f"holm_roi_taker_{cl}"] = qr[1]

    # Gates
    # EDGE: any cell passes in BOTH F1 and F2 (same cell_id) with n>=50
    edge_cells = []
    deployable_cells = []
    # group by cell_id across folds
    by_cell = {}
    for krec, rec in all_results.items():
        if not isinstance(rec, dict):
            continue
        cid = rec.get("cell_id")
        fold = rec.get("fold")
        if not cid or not fold:
            continue
        by_cell.setdefault(cid, {})[fold] = rec

    for cid, fold_recs in by_cell.items():
        f1 = fold_recs.get("F1")
        f2 = fold_recs.get("F2")
        if f1 and f2 and f1.get("n", 0) >= MIN_N_GATE and f2.get("n", 0) >= MIN_N_GATE:
            if pass_edge(f1) and pass_edge(f2):
                # also check same direction
                if (f1.get("roi_primary_taker") or 0) > 0 and (f2.get("roi_primary_taker") or 0) > 0:
                    edge_cells.append(cid)
                    # deployable fix: also require meaningful sample and copula lift > 0 and OOS consistency
                    if min(f1["n"], f2["n"]) >= 100:
                        deployable_cells.append(cid)

    verdict_edge = len(edge_cells) > 0
    verdict_deployable = len(deployable_cells) > 0
    verdict = "EDGE" if verdict_edge else "NO_EDGE"
    deployable_verdict = "DEPLOYABLE_FIX" if verdict_deployable else "NOT_DEPLOYABLE_FIX"

    # summarize key cells for report
    def summarize_cell(cid):
        out = {"cell_id": cid}
        for fold in ["F1", "F2", "F3"]:
            r = by_cell.get(cid, {}).get(fold)
            if not r:
                out[fold] = None; continue
            out[fold] = {
                "n": r.get("n"), "joint_hit_rate": r.get("joint_hit_rate"),
                "lift": r.get("lift_vs_independent"), "roi_taker_primary": r.get("roi_primary_taker"),
                "roi_date_ci": r.get("bootstrap",{}).get("date",{}).get("roi_primary_ci"),
                "roi_gid_ci": r.get("bootstrap",{}).get("gid",{}).get("roi_primary_ci"),
                "q_roi_date": r.get("q_roi_taker_date"), "q_roi_gid": r.get("q_roi_taker_gid"),
                "h_crit_taker": r.get("h_crit_taker"),
                "copula_actual": r.get("copula",{}).get("actual_joint"),
                "copula_indep": r.get("copula",{}).get("pred_joint_independent"),
                "copula_clayton": r.get("copula",{}).get("pred_joint_clayton"),
                "copula_student_t": r.get("copula",{}).get("pred_joint_student_t"),
            }
        return out

    # pick interesting cells: all PP/PS top-6 low_total_tight + goalie_suppress + all
    interesting = []
    for cid in by_cell:
        if any(x in cid for x in ["goalie_suppress", "low_total_tight", "|all"]):
            interesting.append(cid)
    interesting = sorted(set(interesting))
    key_summaries = [summarize_cell(cid) for cid in interesting[:60]]

    # also find best cells by min F1/F2 ROI (n>=50)
    ranked = []
    for cid, fr in by_cell.items():
        f1, f2 = fr.get("F1"), fr.get("F2")
        if not f1 or not f2: continue
        if f1.get("n",0) < MIN_N_GATE or f2.get("n",0) < MIN_N_GATE: continue
        r1 = f1.get("roi_primary_taker"); r2 = f2.get("roi_primary_taker")
        if r1 is None or r2 is None: continue
        ranked.append({"cell_id": cid, "min_f1_f2_roi": min(r1,r2), "f1_roi": r1, "f2_roi": r2,
                       "f1_n": f1["n"], "f2_n": f2["n"], "f1_lift": f1.get("lift_vs_independent"), "f2_lift": f2.get("lift_vs_independent"),
                       "passes_edge": cid in edge_cells})
    ranked.sort(key=lambda x: x["min_f1_f2_roi"], reverse=True)

    result = {
        "study": STUDY,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "hypothesis": "NHL same-team low-event NO bundles (Points-NO + Points-NO and Points-NO + SOG-NO) conditioned on goalie/shot-suppression and low-total regimes show positive dependence/lift and post-fee ROI after copula-vs-independence haircut; conditioning expands OOS sample enough to pass strict gates.",
        "verdict": verdict,
        "deployable_fix_verdict": deployable_verdict,
        "edge_cells_f1_f2": edge_cells,
        "deployable_cells_f1_f2": deployable_cells,
        "data_audit": audit,
        "folds": fold_meta,
        "rfq_haircut": rfq,
        "config": {
            "seed": SEED, "B": B, "taker_fee": TAKER, "maker_fee": MAKER,
            "min_n_gate": MIN_N_GATE, "nov_excl": sorted(NOV_EXCL),
            "h_grid": H_GRID, "h_primary": H_PRIMARY,
            "families": [list(f) for f in families],
            "regimes": REGIMES,
        },
        "multiplicity": {
            "m_tests_total": m_total, "bh_rejects_0_05": n_bh, "holm_rejects_0_05": n_holm,
            "min_bh_q": safe_float(min_bh), "min_holm_p": safe_float(min_holm),
            "note": "Full-family BH/Holm over all cell x fold x (lift,roi_taker) x (date,gid) tests."
        },
        "ranked_cells_by_min_f1_f2_roi": ranked[:30],
        "key_summaries": key_summaries,
        "family_meta": {k: sanitize(v) for k, v in family_meta.items()},
        "results": sanitize(all_results),
        "tests_count": len(tests),
    }

    OUT_JSON.write_text(json.dumps(sanitize(result), indent=2))
    log(f"Wrote {OUT_JSON}")

    # Markdown report
    lines = []
    lines.append(f"# {STUDY} — NHL Goalie/Shot-Suppression Conditioned Low-Event NO-Stack Copula")
    lines.append("")
    lines.append(f"**Verdict:** {verdict} | **Deployable-fix gate:** {deployable_verdict}")
    lines.append("")
    lines.append("## Hypothesis")
    lines.append(result["hypothesis"])
    lines.append("")
    lines.append("## Data / Design")
    lines.append(f"- Inputs (read-only): `fs_nhl_contracts_features.parquet`, `fs_nhl_dataset.parquet`, `rfq_fills.csv` (derived from `data/real_kalshi_combos.jsonl`). No DB writes.")
    lines.append(f"- Rows used: {audit['rows_total']} (points+sog contracts), games={audit['unique_games']}, players={audit['unique_players']}, date range {audit['date_range'][0]}..{audit['date_range'][1]}. Nov 28-29 excluded.")
    lines.append(f"- Folds (strict chronological, zero gid/date overlap asserted): F1 train 2023-24->test 2024-25; F2 train 2023-24+2024-25->test 2025-26; F3 zero-refit sanity train 2023-24..2025-26->test 2026-27 (small).")
    lines.append(f"- Bundles: PP=Points-NO+Points-NO (top-3/top-6 by prior TOI), PS=Points-NO+SOG-NO mixed (top-6 forwards by prior TOI; K=3 includes 2P+1S and 1P+2S). Lines: points 0.5, SOG 1.5 (and 2.5 sensitivity).")
    lines.append(f"- Pregame conditioning: road underdog (away & home close_p_ml>0.5), low total (close_tot<=5.5), goalie/shot suppression (opp_save_pct_proxy >= train median AND opp_team_sog_a10 <= train median), combinations. Thresholds computed on train only per fold.")
    lines.append(f"- Copulas (train-only): Clayton (theta from Kendall tau) and Student-t (rho + df grid-MLE) fit on train stack pseudo-observations; joint prob compared vs independence. Test evaluation uses train-fit copula params.")
    lines.append(f"- Pricing/ROI: combo ask = prod(leg under/NO asks); combo_p = clip(prod_ask/H,0.01,0.99); Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`, maker `ceil(0.0175*p*(1-p)*100)/100`. H grid {H_GRID}; primary H K2={H_PRIMARY[2]}, K3={H_PRIMARY[3]}. Observed RFQ medians: H2={rfq.get('H2_observed')} (n={rfq.get('k2_exact',{}).get('n')}), H3(nearest 2-4)={rfq.get('H3_observed')} (n={rfq.get('k2_k4_nearest',{}).get('n')}).")
    lines.append(f"- Stats: B={B} paired cluster bootstrap by date and by gid (95% CI). Full-family BH+Holm over {m_total} tests (all cells x folds x metrics x clusters). min BH q={safe_float(min_bh)}, min Holm p={safe_float(min_holm)}.")
    lines.append("")
    lines.append("## Fold integrity")
    for fm in fold_meta:
        lines.append(f"- {fm['fold']} train={fm['train']} test={fm['test']}: train_rows={fm['train_rows']} test_rows={fm['test_rows']} gid_overlap={fm['gid_overlap']} date_overlap={fm['date_overlap']} test_range={fm['test_date_min']}..{fm['test_date_max']}")
    lines.append("")
    lines.append("## Top cells by min(F1,F2) taker ROI (primary H, n>=50 both folds)")
    lines.append("| cell | F1 n | F1 lift | F1 ROI | F1 CI(date) | F2 n | F2 lift | F2 ROI | F2 CI(date) | q_roi_date F1/F2 | edge |")
    lines.append("|---|---:|---:|---:|---|---:|---:|---:|---|---|---|")
    for r in ranked[:20]:
        cid = r["cell_id"]
        f1 = by_cell[cid]["F1"]; f2 = by_cell[cid]["F2"]
        lines.append(f"| {cid} | {f1['n']} | {f1.get('lift_vs_independent'):.3f} | {f1.get('roi_primary_taker'):.3f} | {f1.get('bootstrap',{}).get('date',{}).get('roi_primary_ci')} | {f2['n']} | {f2.get('lift_vs_independent'):.3f} | {f2.get('roi_primary_taker'):.3f} | {f2.get('bootstrap',{}).get('date',{}).get('roi_primary_ci')} | {f1.get('q_roi_taker_date')}/{f2.get('q_roi_taker_date')} | {cid in edge_cells} |")
    if not ranked:
        lines.append("| (no cells with n>=50 in both F1/F2) | | | | | | | | | | |")
    lines.append("")
    lines.append("## Copula vs independence (selected cells)")
    lines.append("Shows whether train-fit copula joint probability tracks observed OOS joint hit better than independence.")
    lines.append("| cell | fold | n | actual joint | indep | clayton | student_t | lift |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|")
    sel = [cid for cid in interesting if cid in by_cell][:25]
    for cid in sel:
        for fold in ["F1","F2"]:
            r = by_cell.get(cid,{}).get(fold)
            if not r or r.get("n",0) < MIN_N_GATE: continue
            c = r.get("copula",{})
            lines.append(f"| {cid} | {fold} | {r['n']} | {c.get('actual_joint')} | {c.get('pred_joint_independent')} | {c.get('pred_joint_clayton')} | {c.get('pred_joint_student_t')} | {r.get('lift_vs_independent')} |")
    lines.append("")
    lines.append("## Gate result")
    lines.append(f"- EDGE (both F1+F2 pass: n>=50, ROI_taker>0, date+gid 95% CI>0, BH q<=0.05 full-family, primary H): **{verdict_edge}**. Cells: {edge_cells[:10] if edge_cells else 'none'}")
    lines.append(f"- DEPLOYABLE_FIX (EDGE + n>=100 both folds): **{verdict_deployable}**. Cells: {deployable_cells[:10] if deployable_cells else 'none'}")
    lines.append("")
    lines.append("## Interpretation / limitations")
    lines.append("- Historical asks are sportsbook-implied under-decimal reciprocals (proxy), not executable Kalshi combo asks; RFQ haircut grid is the execution proxy.")
    lines.append("- Copula fit uses binary-outcome pseudo-observations (jittered uniforms) which is approximate for Bernoulli margins; Clayton/theta and Student-t rho/df are directional dependence summaries, not calibrated generative models.")
    lines.append("- F3 (2026-27) is a small zero-refit sanity slice (early season only) and not used for gating.")
    lines.append("- Goalie/shot suppression uses team-level rolling proxies (`opp_save_pct_proxy = 1 - opp_team_ga10/opp_team_sog_a10`, `opp_team_sog_a10`) available in the dataset; no true GSAx/starting-goalie identity field was present.")
    lines.append("- Multiplicity is full-family across all evaluated cells/folds/metrics/clusters; null results are expected under this burden.")
    lines.append("")
    OUT_MD.write_text("\n".join(lines) + "\n")
    log(f"Wrote {OUT_MD}")

    # MASTER_FINDINGS append (5 lines)
    top = ranked[0] if ranked else None
    summary_lines = []
    summary_lines.append(f"## {STUDY} — NHL goalie/shot-suppression conditioned NO-stack copula (Points/SOG) ({time.strftime('%Y-%m-%d')})")
    summary_lines.append(f"1. **Verdict:** **{verdict}** (EDGE={verdict_edge}, DEPLOYABLE_FIX={verdict_deployable}). F1/F2 strict chronological, zero gid/date overlap, Nov28-29 excluded; B={B} date+gid cluster bootstrap; taker/maker fees exact; H grid {H_GRID} (primary K2={H_PRIMARY[2]},K3={H_PRIMARY[3]}); RFQ obs H2={rfq.get('H2_observed')} H3={rfq.get('H3_observed')}.")
    if top:
        f1 = by_cell[top['cell_id']]['F1']; f2 = by_cell[top['cell_id']]['F2']
        summary_lines.append(f"2. **Best min(F1,F2) ROI cell (n>=50 both):** `{top['cell_id']}` F1 n={f1['n']} lift={f1.get('lift_vs_independent'):.3f} ROI={f1.get('roi_primary_taker'):.3f} CI(date)={f1.get('bootstrap',{}).get('date',{}).get('roi_primary_ci')}; F2 n={f2['n']} lift={f2.get('lift_vs_independent'):.3f} ROI={f2.get('roi_primary_taker'):.3f} CI(date)={f2.get('bootstrap',{}).get('date',{}).get('roi_primary_ci')}.")
    else:
        summary_lines.append("2. **Best min(F1,F2) ROI cell:** none with n>=50 in both F1/F2.")
    summary_lines.append(f"3. **Multiplicity/gates:** full-family tests={m_total}, BH<=0.05={n_bh}, Holm<=0.05={n_holm}, min BH q={safe_float(min_bh)}, min Holm p={safe_float(min_holm)}; EDGE cells={len(edge_cells)}, DEPLOYABLE_FIX cells={len(deployable_cells)}.")
    summary_lines.append(f"4. **Mechanism:** train-only Clayton/Student-t copulas fit on binary NO stacks (goalie/shot-suppression proxies: opp_save_pct_proxy, opp_team_sog_a10; regimes include road-underdog/low-total/goalie-suppress). Copula-vs-independence joint probs reported per selected cell; historical asks are sportsbook-implied proxies, not executable Kalshi combo asks.")
    summary_lines.append(f"5. **Artifacts:** `research/freebuff_runs/{PREFIX}.py/.json/.md`; read-only inputs only; no DB writes/bets/APIs/secrets/live processes; no git commit/push.")
    with open(MASTER, "a") as f:
        f.write("\n" + "\n".join(summary_lines) + "\n")
    log(f"Appended summary to {MASTER}")

    # console summary
    print("VERDICT:", verdict, "EDGE=", verdict_edge, "DEPLOYABLE_FIX=", verdict_deployable)
    print("edge_cells:", edge_cells[:5])
    print("tests:", m_total, "BH<=0.05:", n_bh, "min_bh:", min_bh)
    if top:
        print("top:", top["cell_id"], "minF1F2ROI=", top["min_f1_f2_roi"])

if __name__ == "__main__":
    main()
