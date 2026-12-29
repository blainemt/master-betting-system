#!/usr/bin/env python3
"""
Exp 334 — IDEA-2026-12-25-402 + V-402a + V-402b:
Structural Positive-Correlation SGP Pairs vs Real Kalshi RFQ Quotes
(CoS-085C MC Opponent-Brick Rebound Coupling, Cannibalization NO-NO &
Starter/Bench Blowout Inversion).

Paper / offline research only. Strictly read-only inputs. Zero live calls.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sqlite3
import time
import zlib
from collections import Counter
from pathlib import Path
from typing import Dict, List, Tuple

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import multivariate_normal, norm

T0 = time.time()
ROOT = Path("/workspace/master-betting")
SL = ROOT / "research" / "strategy_lab"
SPEC_PATH = SL / "exp334_idea402_spec.json"
OUT_JSON = SL / "exp334_idea402_results.json"

QUOTE_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
RESULTS_JSONL = ROOT / "research" / "forward_tracker" / "results.jsonl"
COMBOS_JSONL = ROOT / "data" / "real_kalshi_combos.jsonl"
SLR_JSONL = ROOT / "research" / "bankroll_scaling" / "safe_leg_requote_log.jsonl"
COS085C_JSON = ROOT / "research" / "model_researcher" / "cos085c_joint_gamescript_mc_2026-12-25" / "results.json"
EXP327_JSON = SL / "exp327_slq049_nba_2leg_rfq_audit_results.json"
FS_PARLAY_PQ = ROOT / "research" / "freebuff_runs" / "fs_parlay_legs.parquet"
NFL_PBP26_PQ = ROOT / "research" / "ideas" / "data_dig" / "clean" / "nfl_play_by_play_2026.parquet"
FS_NFL_PQ = ROOT / "research" / "freebuff_runs" / "fs_nfl_dataset.parquet"
SNAP_DB = ROOT / "data" / "snapshots.db"

B_BOOT = 2000
SEED = 334402
NOV_EXCL = {"2026-11-28", "2026-11-29"}


def log(msg: str) -> None:
    print(f"[{time.time() - T0:5.1f}s] {msg}", flush=True)


def crc_seed(*parts) -> int:
    return zlib.crc32("|".join(str(p) for p in parts).encode("utf-8")) & 0xFFFFFFFF


def taker_fee_vec(p: np.ndarray) -> np.ndarray:
    p = np.asarray(p, dtype=float)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_holm(pvals: List[float | None]) -> Tuple[List[float | None], List[float | None]]:
    idx = [i for i, p in enumerate(pvals) if p is not None and math.isfinite(p)]
    m = len(idx)
    q_bh = [None] * len(pvals)
    p_holm = [None] * len(pvals)
    if m == 0:
        return q_bh, p_holm
    order = sorted(idx, key=lambda i: pvals[i])
    bh_vals = [0.0] * m
    prev = 1.0
    for r in range(m - 1, -1, -1):
        i = order[r]
        val = min(prev, pvals[i] * m / (r + 1))
        bh_vals[r] = val
        prev = val
    for r, i in enumerate(order):
        q_bh[i] = float(min(1.0, bh_vals[r]))
    prev_h = 0.0
    for r, i in enumerate(order):
        val = max(prev_h, min(1.0, pvals[i] * (m - r)))
        p_holm[i] = float(val)
        prev_h = val
    return q_bh, p_holm


def cluster_boot_ratio(num: np.ndarray, den: np.ndarray, clusters: np.ndarray,
                       B: int = B_BOOT, seed: int = SEED) -> dict:
    num = np.asarray(num, dtype=float)
    den = np.asarray(den, dtype=float)
    mask = np.isfinite(num) & np.isfinite(den) & (den > 0)
    num, den, cl = num[mask], den[mask], np.asarray(clusters)[mask]
    if len(num) == 0 or den.sum() <= 0:
        return {"val": None, "ci": [None, None], "p": None, "n_clusters": 0}
    obs = float(num.sum() / den.sum())
    uniq, inv = np.unique(cl, return_inverse=True)
    K = len(uniq)
    if K < 2:
        return {"val": obs, "ci": [obs, obs], "p": None, "n_clusters": int(K)}
    c_num = np.bincount(inv, weights=num, minlength=K)
    c_den = np.bincount(inv, weights=den, minlength=K)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, K, size=(B, K))
    b_num = c_num[idx].sum(axis=1)
    b_den = c_den[idx].sum(axis=1)
    valid = b_den > 0
    boots = b_num[valid] / b_den[valid]
    ci = [float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))]
    p_lo = float((np.sum(boots <= 0.0) + 1) / (len(boots) + 1))
    p_hi = float((np.sum(boots >= 0.0) + 1) / (len(boots) + 1))
    p_two = float(min(1.0, 2.0 * min(p_lo, p_hi)))
    return {"val": obs, "ci": ci, "p": p_two, "n_clusters": int(K)}


def cluster_boot_mean(vals: np.ndarray, clusters: np.ndarray,
                      B: int = B_BOOT, seed: int = SEED) -> dict:
    v = np.asarray(vals, dtype=float)
    ones = np.ones_like(v)
    return cluster_boot_ratio(v, ones, clusters, B=B, seed=seed)


def lodo_pct_pos(num: np.ndarray, den: np.ndarray, dates: np.ndarray) -> float | None:
    df = pd.DataFrame({"num": num, "den": den, "d": dates})
    g = df.groupby("d")[["num", "den"]].sum()
    if len(g) < 2:
        return None
    tot_n = g["num"].sum()
    tot_d = g["den"].sum()
    pos = 0
    for d in g.index:
        rn = tot_n - g.loc[d, "num"]
        rd = tot_d - g.loc[d, "den"]
        if rd > 0 and (rn / rd) > 0:
            pos += 1
    return float(pos / len(g))


def bvn_joint_prob(p1: np.ndarray, p2: np.ndarray, rho: float) -> np.ndarray:
    """Gaussian copula joint hit probability P(Z1 <= Phi^-1(p1), Z2 <= Phi^-1(p2); rho)."""
    p1 = np.clip(np.asarray(p1, dtype=float), 1e-5, 1.0 - 1e-5)
    p2 = np.clip(np.asarray(p2, dtype=float), 1e-5, 1.0 - 1e-5)
    if abs(rho) < 1e-9:
        return p1 * p2
    z1 = norm.ppf(p1)
    z2 = norm.ppf(p2)
    out = np.empty_like(p1)
    cov = np.array([[1.0, rho], [rho, 1.0]])
    rv = multivariate_normal(mean=[0.0, 0.0], cov=cov)
    # Vectorized call on Nx2
    pts = np.column_stack([z1, z2])
    out = rv.cdf(pts)
    return np.clip(out, 0.0, 1.0)


def load_nba_f3_panel() -> Tuple[pd.DataFrame, Dict[str, float]]:
    log("Loading NBA F3 quote_time_log + results.jsonl...")
    con = duckdb.connect()
    df = con.execute(f"""
        SELECT ticker, series, event_ticker, game_key, game_id, game_start_utc,
               snapshot_ts_utc, player, team, proj_minutes, line, side,
               yes_bid, yes_ask, no_bid, no_ask, model_p
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
        WHERE pregame = true
          AND series IN ('KXNBAPTS','KXNBAREB','KXNBA3PT','KXNBAAST')
    """).fetch_df()

    # Implied game spread from KXNBASPREAD (nearest 50c mid)
    sp = con.execute(f"""
        SELECT game_key, line, yes_ask, yes_bid, snapshot_ts_utc
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
        WHERE pregame = true AND series = 'KXNBASPREAD'
          AND yes_ask IS NOT NULL AND yes_bid IS NOT NULL
    """).fetch_df()
    con.close()

    spread_map: Dict[str, float] = {}
    if len(sp):
        sp["ts"] = pd.to_datetime(sp["snapshot_ts_utc"], utc=True, errors="coerce")
        sp["mid"] = 0.5 * (sp["yes_ask"] + sp["yes_bid"])
        sp["dist50"] = (sp["mid"] - 0.50).abs()
        sp = sp.sort_values(["game_key", "dist50", "ts"], ascending=[True, True, False])
        best_sp = sp.groupby("game_key", as_index=False).first()
        for _, r in best_sp.iterrows():
            if pd.notna(r["line"]):
                spread_map[str(r["game_key"])] = float(abs(r["line"]))

    df["ts"] = pd.to_datetime(df["snapshot_ts_utc"], utc=True, errors="coerce")
    df = df.dropna(subset=["ts"]).sort_values(["ticker", "ts"], kind="mergesort")
    last = df.groupby("ticker", as_index=False).tail(1).copy()

    start_et = pd.to_datetime(last["game_start_utc"], utc=True, errors="coerce").dt.tz_convert("America/New_York")
    last["et_date"] = start_et.dt.date.astype(str)
    last = last[~last["et_date"].isin(NOV_EXCL)].copy()
    last["spread"] = last["yes_ask"] - last["yes_bid"]
    last["side_hp"] = np.where(last["yes_ask"] >= 0.80, "yes",
                               np.where(last["no_ask"] >= 0.80, "no", None))
    last["ask"] = np.where(last["side_hp"] == "yes", last["yes_ask"],
                           np.where(last["side_hp"] == "no", last["no_ask"], np.nan))
    last["mid"] = np.where(last["side_hp"] == "yes",
                           0.5 * (last["yes_ask"] + last["yes_bid"]),
                           np.where(last["side_hp"] == "no",
                                    0.5 * (last["no_ask"] + last["no_bid"]), np.nan))

    hp = last[(last["side_hp"].notna()) & (last["spread"] >= 0) & (last["spread"] <= 0.05)
              & (last["ask"] >= 0.80) & (last["ask"] <= 0.995)].copy()

    with open(RESULTS_JSONL, "r", encoding="utf-8") as fh:
        res_rows = [json.loads(l) for l in fh if l.strip()]
    res = pd.DataFrame([{k: r.get(k) for k in ("ticker", "result", "status")} for r in res_rows])
    res = res[res["status"] == "finalized"][["ticker", "result"]].drop_duplicates("ticker")
    res["result"] = res["result"].astype(str).str.lower()
    hp = hp.merge(res, on="ticker", how="inner")
    hp = hp[hp["result"].isin(["yes", "no"])].copy()
    hp["side_hp"] = hp["side_hp"].astype(str).str.lower()
    hp["hit"] = (hp["side_hp"] == hp["result"]).astype(int)
    hp["stat"] = hp["series"].map({"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBA3PT": "tpm", "KXNBAAST": "ast"})
    hp["abs_spread"] = hp["game_key"].map(spread_map)

    # Identify top rebounders per (game_key, team) strictly from pregame REB lines
    reb_max = (hp[hp["stat"] == "reb"]
               .groupby(["game_key", "team", "player"], as_index=False)["line"].max()
               .rename(columns={"line": "player_max_reb_line"}))
    reb_max["reb_rank"] = reb_max.groupby(["game_key", "team"])["player_max_reb_line"].rank(method="dense", ascending=False)
    hp = hp.merge(reb_max[["game_key", "team", "player", "player_max_reb_line", "reb_rank"]],
                  on=["game_key", "team", "player"], how="left")
    hp["is_big"] = (hp["reb_rank"] <= 2) | (hp["player_max_reb_line"] >= 5.5)
    hp["is_star"] = hp["proj_minutes"] >= 30.0
    hp["is_starter"] = hp["proj_minutes"] >= 28.0
    hp["is_bench"] = hp["proj_minutes"] < 26.0

    # Ensure model_p corresponds to side_hp
    mp = pd.to_numeric(hp["model_p"], errors="coerce")
    hp["p_model_hp"] = np.where(hp["side"].astype(str).str.lower() == hp["side_hp"], mp, 1.0 - mp)
    hp["p_model_hp"] = np.clip(hp["p_model_hp"].fillna(hp["mid"]), 0.01, 0.99)

    log(f"Loaded NBA F3 panel: n={len(hp)}, games={hp['game_key'].nunique()}, dates={hp['et_date'].nunique()} ({hp['et_date'].min()}..{hp['et_date'].max()})")
    return hp, spread_map


def build_template_pairs(hp: pd.DataFrame) -> Dict[str, pd.DataFrame]:
    """Construct all IDEA-402 NBA templates strictly on settled F3 STD>=0.80 legs."""
    pairs_out: Dict[str, pd.DataFrame] = {}

    # T1: Opponent-Brick Rebound Pair (Team A Star PTS/3PT NO + Opp Team B Big REB YES)
    t1_leg1 = hp[(hp["is_star"]) & (hp["stat"].isin(["pts", "tpm"])) & (hp["side_hp"] == "no")].copy()
    t1_leg2 = hp[(hp["is_big"]) & (hp["stat"] == "reb") & (hp["side_hp"] == "yes")].copy()
    t1 = t1_leg1.merge(t1_leg2, on=["game_key", "et_date"], suffixes=("_1", "_2"))
    t1 = t1[t1["team_1"] != t1["team_2"]].copy()
    pairs_out["T1_ALL"] = t1
    pairs_out["T1_PTS_REB"] = t1[t1["stat_1"] == "pts"].copy()
    pairs_out["T1_3PT_REB"] = t1[t1["stat_1"] == "tpm"].copy()

    # T2: Same-Team Cannibalization NO-NO (Distinct teammates, same stat, both NO)
    t2_parts = {}
    for st in ["pts", "reb", "ast"]:
        sub = hp[(hp["stat"] == st) & (hp["side_hp"] == "no")].copy()
        m = sub.merge(sub, on=["game_key", "et_date", "team", "stat"], suffixes=("_1", "_2"))
        m = m[m["player_1"] < m["player_2"]].copy()
        m["stat_1"] = st
        m["stat_2"] = st
        t2_parts[st] = m
    pairs_out["T2_PTS_NO_NO"] = t2_parts["pts"]
    pairs_out["T2_REB_NO_NO"] = t2_parts["reb"]
    pairs_out["T2_AST_NO_NO"] = t2_parts["ast"]
    pairs_out["T2_ALL_NO_NO"] = pd.concat(list(t2_parts.values()), ignore_index=True)

    # T3: Blowout Starter-vs-Bench Inversion (Same-Team Starter PTS NO + Bench PTS/REB YES)
    t3_leg1 = hp[(hp["is_starter"]) & (hp["stat"] == "pts") & (hp["side_hp"] == "no")].copy()
    t3_leg2 = hp[(hp["is_bench"]) & (hp["stat"].isin(["pts", "reb"])) & (hp["side_hp"] == "yes")].copy()
    t3 = t3_leg1.merge(t3_leg2, on=["game_key", "et_date", "team"], suffixes=("_1", "_2"))
    t3 = t3[t3["player_1"] != t3["player_2"]].copy()
    pairs_out["T3_ALL"] = t3
    pairs_out["T3_BLOWOUT"] = t3[t3["abs_spread_1"].fillna(0) >= 7.5].copy()

    for k, v in pairs_out.items():
        log(f"  Template {k}: n_pairs={len(v)}, games={v['game_key'].nunique() if len(v) else 0}, dates={v['et_date'].nunique() if len(v) else 0}")
    return pairs_out


def build_matched_cross_game_baseline(sg_df: pd.DataFrame, hp: pd.DataFrame, seed_tag: str) -> pd.DataFrame:
    """V-402b: For each same-game pair, match Leg 1 with a cross-game Leg 2 on the SAME et_date
    with same stat, same side, and |ask2_cg - ask2_sg| <= 0.01."""
    if len(sg_df) == 0:
        return pd.DataFrame()
    rng = np.random.default_rng(crc_seed("V402b", seed_tag))
    # Index candidate Leg 2 pool by (et_date, stat, side_hp)
    pool = {}
    for (dt, st, sd), g in hp.groupby(["et_date", "stat", "side_hp"]):
        pool[(dt, st, sd)] = {
            "game_key": g["game_key"].to_numpy(),
            "ask": g["ask"].to_numpy(float),
            "hit": g["hit"].to_numpy(int),
            "p_model": g["p_model_hp"].to_numpy(float),
            "ticker": g["ticker"].to_numpy(),
        }

    rows = []
    for r in sg_df.itertuples(index=False):
        key = (r.et_date, r.stat_2, r.side_hp_2)
        cand = pool.get(key)
        if cand is None:
            continue
        mask = (cand["game_key"] != r.game_key) & (np.abs(cand["ask"] - r.ask_2) <= 0.0101)
        idx = np.where(mask)[0]
        if len(idx) == 0:
            continue
        j = int(idx[rng.integers(0, len(idx))])
        rows.append({
            "et_date": r.et_date,
            "game_key": r.game_key,
            "sg_y_joint": int(r.hit_1 * r.hit_2),
            "cg_y_joint": int(r.hit_1 * cand["hit"][j]),
            "sg_q_real": float(r.ask_1 * r.ask_2),
            "cg_q_real": float(r.ask_1 * cand["ask"][j]),
            "ask_1": float(r.ask_1),
            "ask_2_sg": float(r.ask_2),
            "ask_2_cg": float(cand["ask"][j]),
        })
    return pd.DataFrame(rows)


def compute_breakeven_cut(q: np.ndarray, yj: np.ndarray) -> float | None:
    if len(q) == 0:
        return None
    def roi_at(c: float) -> float:
        pr = np.clip(q * c, 0.01, 0.99)
        cost = pr + taker_fee_vec(pr)
        return float((yj - cost).sum() / cost.sum())
    if roi_at(0.50) <= 0:
        return 0.50
    lo, hi = 0.50, 1.50
    if roi_at(hi) > 0:
        return hi
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        if roi_at(mid) > 0:
            lo = mid
        else:
            hi = mid
    return float(0.5 * (lo + hi))


def evaluate_nba_template(name: str, df: pd.DataFrame, rho_mc: float, rfq_ge1_cuts: np.ndarray) -> dict:
    n = len(df)
    if n == 0:
        return {"cell": name, "n_pairs": 0, "n_games": 0, "n_dates": 0, "status": "EMPTY"}

    y1 = df["hit_1"].to_numpy(int)
    y2 = df["hit_2"].to_numpy(int)
    yj = y1 * y2
    a1 = df["ask_1"].to_numpy(float)
    a2 = df["ask_2"].to_numpy(float)
    q_real = a1 * a2
    m1 = df["p_model_hp_1"].to_numpy(float)
    m2 = df["p_model_hp_2"].to_numpy(float)
    dates = df["et_date"].to_numpy()
    games = df["game_key"].to_numpy()

    p_emp = float(yj.mean())
    p_marg1 = float(y1.mean())
    p_marg2 = float(y2.mean())
    p_indep_marg = p_marg1 * p_marg2
    p_ask_prod = float(q_real.mean())
    p_model_indep = float((m1 * m2).mean())

    # CoS-085C theoretical joint prob via Gaussian copula with rho_mc
    p_mc_vec = bvn_joint_prob(m1, m2, rho_mc)
    p_mc_mean = float(p_mc_vec.mean())
    lift_mc = float(p_mc_mean / p_model_indep) if p_model_indep > 0 else None

    # Empirical correlation lift: P_emp - P_indep_marg (and ratio P_emp / P_indep_marg)
    lift_emp_ratio = float(p_emp / p_indep_marg) if p_indep_marg > 0 else None
    diff_emp_vs_indep = yj - p_indep_marg
    b_lift_d = cluster_boot_mean(diff_emp_vs_indep, dates, B=B_BOOT, seed=crc_seed(name, "lift_d"))
    b_lift_g = cluster_boot_mean(diff_emp_vs_indep, games, B=B_BOOT, seed=crc_seed(name, "lift_g"))

    # Pricing regimes
    regimes = {}
    for rname, cut_val in [("cut_1_00", 1.00), ("cut_1_05", 1.05), ("cut_1_0854", 1.0854)]:
        pr = np.clip(q_real * cut_val, 0.01, 0.99)
        cost = pr + taker_fee_vec(pr)
        prof = yj - cost
        bd = cluster_boot_ratio(prof, cost, dates, B=B_BOOT, seed=crc_seed(name, rname, "d"))
        bg = cluster_boot_ratio(prof, cost, games, B=B_BOOT, seed=crc_seed(name, rname, "g"))
        lodo = lodo_pct_pos(prof, cost, dates)
        # Expected EV using CoS-085C MC prob vs quoted cost
        ev_mc = float((p_mc_vec - cost).sum() / cost.sum())
        regimes[rname] = {
            "cut": cut_val,
            "mean_cost": float(cost.mean()),
            "ev_mc_theory": ev_mc,
            "roi_realized": bd["val"],
            "ci_date": bd["ci"],
            "ci_game": bg["ci"],
            "p_date": bd["p"],
            "p_game": bg["p"],
            "lodo_pos": lodo,
        }

    # Empirical Exp 327 cut >= 1.00 distribution (median 1.6806, n=192)
    med_ge1 = float(np.median(rfq_ge1_cuts))
    pr_m = np.clip(q_real * med_ge1, 0.01, 0.99)
    cost_m = pr_m + taker_fee_vec(pr_m)
    prof_m = yj - cost_m
    bd_m = cluster_boot_ratio(prof_m, cost_m, dates, B=B_BOOT, seed=crc_seed(name, "med_ge1", "d"))
    regimes["cut_ge1_median"] = {
        "cut": med_ge1,
        "mean_cost": float(cost_m.mean()),
        "roi_realized": bd_m["val"],
        "ci_date": bd_m["ci"],
        "p_date": bd_m["p"],
        "lodo_pos": lodo_pct_pos(prof_m, cost_m, dates),
    }

    # Singles baseline (buy leg 1 & leg 2 separately with ceil taker fee)
    c1 = a1 + taker_fee_vec(a1)
    c2 = a2 + taker_fee_vec(a2)
    prof_s = (y1 - c1) + (y2 - c2)
    cost_s = c1 + c2
    bd_s = cluster_boot_ratio(prof_s, cost_s, dates, B=B_BOOT, seed=crc_seed(name, "singles", "d"))

    be_cut = compute_breakeven_cut(q_real, yj)
    n_dates = int(df["et_date"].nunique())
    n_games = int(df["game_key"].nunique())

    # Primary hypothesis test for BH/Holm: cut_1_00 (zero RFQ haircut ceiling) AND cut_1_05 (realistic 2-leg haircut)
    return {
        "cell": name,
        "n_pairs": int(n),
        "n_games": n_games,
        "n_dates": n_dates,
        "date_min": str(df["et_date"].min()),
        "date_max": str(df["et_date"].max()),
        "p_marg1": p_marg1,
        "p_marg2": p_marg2,
        "p_emp": p_emp,
        "p_indep_marg": p_indep_marg,
        "p_ask_prod": p_ask_prod,
        "p_model_indep": p_model_indep,
        "rho_mc_implied": rho_mc,
        "p_mc_mean": p_mc_mean,
        "lift_mc_ratio": lift_mc,
        "lift_emp_ratio": lift_emp_ratio,
        "lift_emp_pp": float((p_emp - p_indep_marg) * 100.0),
        "lift_emp_ci_date_pp": [x * 100.0 if x is not None else None for x in b_lift_d["ci"]],
        "lift_emp_ci_game_pp": [x * 100.0 if x is not None else None for x in b_lift_g["ci"]],
        "lift_emp_p_date": b_lift_d["p"],
        "breakeven_cut": be_cut,
        "singles_roi": bd_s["val"],
        "singles_ci_date": bd_s["ci"],
        "regimes": regimes,
        "primary_roi_cut100": regimes["cut_1_00"]["roi_realized"],
        "primary_p_cut100": regimes["cut_1_00"]["p_date"],
        "primary_roi_cut105": regimes["cut_1_05"]["roi_realized"],
        "primary_p_cut105": regimes["cut_1_05"]["p_date"],
    }


def evaluate_v402b(name: str, mdf: pd.DataFrame) -> dict:
    n = len(mdf)
    if n == 0:
        return {"cell": name, "n_pairs": 0, "status": "EMPTY"}
    dates = mdf["et_date"].to_numpy()
    games = mdf["game_key"].to_numpy()
    y_sg = mdf["sg_y_joint"].to_numpy(float)
    y_cg = mdf["cg_y_joint"].to_numpy(float)
    q_sg = mdf["sg_q_real"].to_numpy(float)
    q_cg = mdf["cg_q_real"].to_numpy(float)

    dhit = y_sg - y_cg
    bd_hit = cluster_boot_mean(dhit, dates, B=B_BOOT, seed=crc_seed(name, "hit_d"))
    bg_hit = cluster_boot_mean(dhit, games, B=B_BOOT, seed=crc_seed(name, "hit_g"))

    c_sg = q_sg + taker_fee_vec(q_sg)
    c_cg = q_cg + taker_fee_vec(q_cg)
    # Pair-level ROI difference at cut=1.00
    r_sg = (y_sg - c_sg) / c_sg
    r_cg = (y_cg - c_cg) / c_cg
    droi = r_sg - r_cg
    bd_roi = cluster_boot_mean(droi, dates, B=B_BOOT, seed=crc_seed(name, "roi_d"))
    bg_roi = cluster_boot_mean(droi, games, B=B_BOOT, seed=crc_seed(name, "roi_g"))

    return {
        "cell": name,
        "n_pairs": int(n),
        "n_games": int(mdf["game_key"].nunique()),
        "n_dates": int(mdf["et_date"].nunique()),
        "p_emp_sg": float(y_sg.mean()),
        "p_emp_cg": float(y_cg.mean()),
        "delta_hit_pp": float((y_sg.mean() - y_cg.mean()) * 100.0),
        "delta_hit_ci_date_pp": [x * 100.0 if x is not None else None for x in bd_hit["ci"]],
        "delta_hit_ci_game_pp": [x * 100.0 if x is not None else None for x in bg_hit["ci"]],
        "delta_hit_p_date": bd_hit["p"],
        "roi_sg_cut100": float((y_sg - c_sg).sum() / c_sg.sum()),
        "roi_cg_cut100": float((y_cg - c_cg).sum() / c_cg.sum()),
        "delta_roi_cut100": bd_roi["val"],
        "delta_roi_ci_date": bd_roi["ci"],
        "delta_roi_ci_game": bg_roi["ci"],
        "delta_roi_p_date": bd_roi["p"],
        "primary_roi_cut100": bd_roi["val"],
        "primary_p_cut100": bd_roi["p"],
        "primary_roi_cut105": bd_roi["val"],
        "primary_p_cut105": bd_roi["p"],
    }


def run_nba_2025_26_physics_replication() -> dict:
    """Secondary replication on full 2025-26 OOS season (fs_parlay_legs.parquet) to verify
    structural correlation lift P_emp / P_indep at large sample size."""
    log("Running secondary 2025-26 NBA OOS physics replication...")
    con = duckdb.connect()
    df = con.execute(f"""
        SELECT gid, date, entity, player_key, market, side, ask, hit, f_min_mean
        FROM read_parquet('{FS_PARLAY_PQ}')
        WHERE sport = 'NBA' AND season = '2025-26'
          AND market IN ('pts', 'reb', 'ast', 'tpm')
          AND ask >= 0.80 AND ask <= 0.995
          AND hit IN (0, 1)
    """).fetch_df()
    con.close()
    df["side"] = df["side"].astype(str).str.lower()
    # We don't have team column directly in fs_parlay_legs, so test same-game cross-player pairs:
    # 1) PTS/TPM NO + REB YES (different players, same game)
    # 2) Same-stat NO + NO (different players, same game)
    rng = np.random.default_rng(SEED + 2026)
    res = {}
    for label, m1_list, s1, m2_list, s2 in [
        ("NBA25_26_PTS_TPM_NO_x_REB_YES", ["pts", "tpm"], "no", ["reb"], "yes"),
        ("NBA25_26_PTS_NO_x_PTS_NO", ["pts"], "no", ["pts"], "no"),
        ("NBA25_26_REB_NO_x_REB_NO", ["reb"], "no", ["reb"], "no"),
    ]:
        l1 = df[df["market"].isin(m1_list) & (df["side"] == s1)]
        l2 = df[df["market"].isin(m2_list) & (df["side"] == s2)]
        # Sample up to 50 pairs per game for speed
        g1 = {k: g for k, g in l1.groupby("gid")}
        g2 = {k: g for k, g in l2.groupby("gid")}
        common = sorted(set(g1.keys()) & set(g2.keys()))
        y1_all, y2_all, dt_all = [], [], []
        for gid in common:
            a = g1[gid]
            b = g2[gid]
            p1 = a["player_key"].to_numpy()
            p2 = b["player_key"].to_numpy()
            h1 = a["hit"].to_numpy(int)
            h2 = b["hit"].to_numpy(int)
            dt = str(a["date"].iloc[0])
            # cartesian indices with p1 != p2
            ii, jj = np.where(p1[:, None] != p2[None, :])
            if s1 == s2 and m1_list == m2_list:
                keep = p1[ii] < p2[jj]
                ii, jj = ii[keep], jj[keep]
            if len(ii) == 0:
                continue
            if len(ii) > 60:
                sel = rng.choice(len(ii), size=60, replace=False)
                ii, jj = ii[sel], jj[sel]
            y1_all.append(h1[ii])
            y2_all.append(h2[jj])
            dt_all.extend([dt] * len(ii))
        if not y1_all:
            continue
        Y1 = np.concatenate(y1_all)
        Y2 = np.concatenate(y2_all)
        YJ = Y1 * Y2
        p_emp = float(YJ.mean())
        p_ind = float(Y1.mean() * Y2.mean())
        bd = cluster_boot_mean(YJ - p_ind, np.array(dt_all), B=1000, seed=crc_seed(label))
        res[label] = {
            "n_pairs": int(len(YJ)),
            "n_games": int(len(common)),
            "n_dates": int(len(set(dt_all))),
            "p_emp": p_emp,
            "p_indep": p_ind,
            "lift_ratio": float(p_emp / p_ind) if p_ind > 0 else None,
            "lift_pp": float((p_emp - p_ind) * 100.0),
            "lift_ci_date_pp": [x * 100.0 if x is not None else None for x in bd["ci"]],
            "p_date": bd["p"],
        }
    return res


def run_v402a_nfl() -> dict:
    """V-402a: NFL script-aligned cross-team pair (Team A QB Passing Yards NO + Team B RB1 Rushing Yards YES).
    1) Real-Ask Kalshi audit (snapshots.db + results.jsonl).
    2) Empirical 2026 NFL physics check on nfl_play_by_play_2026.parquet (178 settled games)."""
    log("Running V-402a NFL audit + 2026 physics test...")
    # 1. Real-ask Kalshi audit
    conn = sqlite3.connect(f"file:{SNAP_DB}?mode=ro", uri=True)
    cur = conn.cursor()
    cur.execute("""
        SELECT series, count(DISTINCT ticker), count(DISTINCT kalshi_event), min(start_utc), max(start_utc)
        FROM kalshi_ladder_snapshot
        WHERE series IN ('KXNFLPASSYDS', 'KXNFLRSHYDS')
        GROUP BY 1
    """)
    snap_info = {r[0]: {"n_tickers": r[1], "n_events": r[2], "min_start_utc": r[3], "max_start_utc": r[4]} for r in cur.fetchall()}
    conn.close()

    n_settled_nfl_pass = 0
    n_settled_nfl_rush = 0
    with open(RESULTS_JSONL, "r", encoding="utf-8") as fh:
        for line in fh:
            if "KXNFLPASSYDS" in line:
                n_settled_nfl_pass += 1
            elif "KXNFLRSHYDS" in line:
                n_settled_nfl_rush += 1

    real_ask_audit = {
        "snapshots_db": snap_info,
        "results_jsonl_settled_pass": n_settled_nfl_pass,
        "results_jsonl_settled_rush": n_settled_nfl_rush,
        "status": "DATA_BLOCKED_REAL_ASK (0 settled KXNFLPASSYDS/KXNFLRSHYDS legs; snapshots.db capture began 2026-12-25)",
    }

    # 2. Empirical 2026 NFL physics on nfl_play_by_play_2026.parquet
    con = duckdb.connect()
    qb_df = con.execute(f"""
        SELECT game_id, game_date, posteam as team, defteam as opp,
               passer_player_name as qb,
               SUM(CASE WHEN complete_pass = 1 THEN passing_yards ELSE 0 END) as pass_yds,
               MAX(ABS(spread_line)) as abs_spread
        FROM read_parquet('{NFL_PBP26_PQ}')
        WHERE passer_player_name IS NOT NULL AND season_type = 'REG'
        GROUP BY 1,2,3,4,5
    """).fetch_df()
    # Primary QB per (game_id, team) = most passing yards / attempts
    qb_df = qb_df.sort_values(["game_id", "team", "pass_yds"], ascending=[True, True, False]).groupby(["game_id", "team"], as_index=False).first()

    rb_df = con.execute(f"""
        SELECT game_id, game_date, posteam as team,
               rusher_player_name as rb,
               SUM(rushing_yards) as rush_yds,
               COUNT(*) as carries
        FROM read_parquet('{NFL_PBP26_PQ}')
        WHERE rusher_player_name IS NOT NULL AND rush_attempt = 1 AND season_type = 'REG'
        GROUP BY 1,2,3,4
    """).fetch_df()
    con.close()
    # Primary RB1 per (game_id, team) = most carries
    rb_df = rb_df.sort_values(["game_id", "team", "carries", "rush_yds"], ascending=[True, True, False, False]).groupby(["game_id", "team"], as_index=False).first()

    # Cross-team join: Team A QB + Opponent (Team B) RB1
    m = qb_df.merge(rb_df, left_on=["game_id", "game_date", "opp"], right_on=["game_id", "game_date", "team"], suffixes=("_qb", "_rb"))
    # Construct ~80% hit-rate thresholds: QB Pass Yds <= 80th pct (NO), Opp RB1 Rush Yds >= 20th pct (YES)
    q80_pass = float(np.quantile(m["pass_yds"], 0.80))
    q20_rush = float(np.quantile(m["rush_yds"], 0.20))
    m["qb_no_hit"] = (m["pass_yds"] <= q80_pass).astype(int)
    m["rb_yes_hit"] = (m["rush_yds"] >= q20_rush).astype(int)
    m["y_joint"] = m["qb_no_hit"] * m["rb_yes_hit"]

    def summarize_nfl(sub: pd.DataFrame, tag: str) -> dict:
        if len(sub) == 0:
            return {"n": 0}
        yj = sub["y_joint"].to_numpy(float)
        p_emp = float(yj.mean())
        p_ind = float(sub["qb_no_hit"].mean() * sub["rb_yes_hit"].mean())
        corr_raw = float(np.corrcoef(sub["pass_yds"], sub["rush_yds"])[0, 1]) if len(sub) > 2 else None
        bd = cluster_boot_mean(yj - p_ind, sub["game_date"].to_numpy(), B=B_BOOT, seed=crc_seed("V402a", tag))
        return {
            "n_team_games": int(len(sub)),
            "n_games": int(sub["game_id"].nunique()),
            "n_dates": int(sub["game_date"].nunique()),
            "raw_corr_pass_vs_opp_rush": corr_raw,
            "p_qb_no": float(sub["qb_no_hit"].mean()),
            "p_rb_yes": float(sub["rb_yes_hit"].mean()),
            "p_emp": p_emp,
            "p_indep": p_ind,
            "lift_ratio": float(p_emp / p_ind) if p_ind > 0 else None,
            "lift_pp": float((p_emp - p_ind) * 100.0),
            "lift_ci_date_pp": [x * 100.0 if x is not None else None for x in bd["ci"]],
            "p_date": bd["p"],
        }

    all_s = summarize_nfl(m, "all")
    lop_s = summarize_nfl(m[m["abs_spread"].fillna(0) >= 7.0], "lopsided_ge7")

    return {
        "cell": "V402a_NFL_2026_PHYS",
        "real_ask_audit": real_ask_audit,
        "thresholds": {"qb_pass_yds_80pct": q80_pass, "opp_rb1_rush_yds_20pct": q20_rush},
        "all_games_2026": all_s,
        "lopsided_spread_ge7_2026": lop_s,
        "primary_roi_cut100": (all_s["lift_pp"] / 100.0) if all_s.get("lift_pp") is not None else None,
        "primary_p_cut100": all_s.get("p_date"),
        "primary_roi_cut105": (lop_s["lift_pp"] / 100.0) if lop_s.get("lift_pp") is not None else None,
        "primary_p_cut105": lop_s.get("p_date"),
    }


def main() -> None:
    spec_sha = hashlib.sha256(SPEC_PATH.read_bytes()).hexdigest()
    log(f"Spec SHA256: {spec_sha}")

    with open(COS085C_JSON, "r", encoding="utf-8") as fh:
        cos_params = json.load(fh)["train_params"]
    with open(EXP327_JSON, "r", encoding="utf-8") as fh:
        e327 = json.load(fh)
    rfq_forensics = e327["rfq_cut_forensics"]
    # Reconstruct empirical cut>=1.00 quantiles summary
    rfq_ge1_cuts = np.array([
        rfq_forensics["ge1_quantiles"]["0.05"],
        rfq_forensics["ge1_quantiles"]["0.25"],
        rfq_forensics["ge1_quantiles"]["0.5"],
        rfq_forensics["ge1_quantiles"]["0.75"],
        rfq_forensics["ge1_quantiles"]["0.95"],
    ])

    hp, _ = load_nba_f3_panel()
    templates = build_template_pairs(hp)

    # Implied Gaussian copula rho from CoS-085C fitted physics:
    # 1) T1 Opponent-Brick (Star PTS/3PT NO + Opp Big REB YES):
    #    beta_reb_eopp = -0.6329 -> when Team A efficiency drops (star bricks -> NO hits),
    #    Team B rebound expectation rises (REB YES hits) => positive coupling on (NO, YES).
    #    Approximate latent correlation ~ +0.10 to +0.15 (conservative +0.12).
    # 2) T2 Cannibalization NO-NO: tm_corr pts_pts=-0.1041, reb_reb=-0.0395, ast_ast=-0.0410.
    #    Wait: negative stat correlation (rho_stat < 0) means when player 1 goes UNDER (NO),
    #    player 2 tends to go OVER (YES), so P(NO, NO) has NEGATIVE latent correlation rho_stat < 0!
    #    That's a CRITICAL physics check on IDEA-402's premise!
    # 3) T3 Blowout Starter PTS NO + Bench PTS/REB YES:
    #    blowout_mult 0.8536 (starter) vs 1.166 (bench) => positive coupling on (Starter NO, Bench YES) ~ +0.12.
    rho_map = {
        "T1_ALL": 0.12,
        "T1_PTS_REB": 0.12,
        "T1_3PT_REB": 0.12,
        "T2_ALL_NO_NO": float(np.mean([cos_params["tm_corr"]["pts_pts"], cos_params["tm_corr"]["reb_reb"], cos_params["tm_corr"]["ast_ast"]])),
        "T2_PTS_NO_NO": float(cos_params["tm_corr"]["pts_pts"]),
        "T2_REB_NO_NO": float(cos_params["tm_corr"]["reb_reb"]),
        "T2_AST_NO_NO": float(cos_params["tm_corr"]["ast_ast"]),
        "T3_ALL": 0.08,
        "T3_BLOWOUT": 0.15,
    }

    cells: List[dict] = []
    for tname in ["T1_ALL", "T1_PTS_REB", "T1_3PT_REB",
                  "T2_ALL_NO_NO", "T2_PTS_NO_NO", "T2_REB_NO_NO", "T2_AST_NO_NO",
                  "T3_ALL", "T3_BLOWOUT"]:
        cells.append(evaluate_nba_template(tname, templates[tname], rho_map[tname], rfq_ge1_cuts))

    # V-402b matched-ask cross-game baseline
    log("Building V-402b matched-ask cross-game baselines...")
    v402b_t1_df = build_matched_cross_game_baseline(templates["T1_ALL"], hp, "T1")
    v402b_t2_df = build_matched_cross_game_baseline(templates["T2_ALL_NO_NO"], hp, "T2")
    cells.append(evaluate_v402b("V402b_T1_SG_vs_CG", v402b_t1_df))
    cells.append(evaluate_v402b("V402b_T2_SG_vs_CG", v402b_t2_df))

    # V-402a NFL
    v402a_res = run_v402a_nfl()
    cells.append(v402a_res)

    # Multiplicity across all 12 pre-registered cells (for cut=1.00 ceiling and cut=1.05 realistic)
    p100 = [c.get("primary_p_cut100") for c in cells]
    q100, h100 = bh_holm(p100)
    p105 = [c.get("primary_p_cut105") for c in cells]
    q105, h105 = bh_holm(p105)
    for i, c in enumerate(cells):
        c["bh_q_cut100"] = q100[i]
        c["holm_p_cut100"] = h100[i]
        c["bh_q_cut105"] = q105[i]
        c["holm_p_cut105"] = h105[i]

    # Secondary 2025-26 NBA OOS physics replication
    rep_25_26 = run_nba_2025_26_physics_replication()

    # Check promotion gate across all 12 cells
    n_pass_cut100 = 0
    n_pass_cut105 = 0
    for c in cells:
        if "regimes" in c:
            r100 = c["regimes"]["cut_1_00"]
            if (c["n_dates"] >= 14 and c["n_pairs"] >= 30
                and r100["ci_date"][0] is not None and r100["ci_date"][0] > 0
                and c["bh_q_cut100"] is not None and c["bh_q_cut100"] < 0.05
                and (r100["lodo_pos"] or 0) >= 0.80):
                n_pass_cut100 += 1
            r105 = c["regimes"]["cut_1_05"]
            if (c["n_dates"] >= 14 and c["n_pairs"] >= 30
                and r105["ci_date"][0] is not None and r105["ci_date"][0] > 0
                and c["bh_q_cut105"] is not None and c["bh_q_cut105"] < 0.05
                and (r105["lodo_pos"] or 0) >= 0.80):
                n_pass_cut105 += 1

    out = {
        "experiment": 334,
        "idea_id": "IDEA-2026-12-25-402",
        "spec_sha256": spec_sha,
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "elapsed_sec": round(time.time() - T0, 2),
        "n_cells": len(cells),
        "f3_panel": {
            "n_legs": int(len(hp)),
            "n_games": int(hp["game_key"].nunique()),
            "n_dates": int(hp["et_date"].nunique()),
            "date_min": str(hp["et_date"].min()),
            "date_max": str(hp["et_date"].max()),
        },
        "rfq_cut_reference": {
            "exp327_ge1_n": rfq_forensics["ge1_n"],
            "exp327_ge1_median": rfq_forensics["ge1_quantiles"]["0.5"],
            "exp327_ge1_p05": rfq_forensics["ge1_quantiles"]["0.05"],
            "exp327_sub25x_median": rfq_forensics["sub25x_quantiles"]["0.5"],
            "exp327_2leg_n": rfq_forensics["two_leg_n"],
            "exp327_2leg_cut": rfq_forensics["two_leg_cuts"][0] if rfq_forensics["two_leg_cuts"] else None,
        },
        "cos085c_physics_note": {
            "beta_reb_eopp": cos_params["elasticities"]["beta_reb_eopp"],
            "tm_corr_pts_pts": cos_params["tm_corr"]["pts_pts"],
            "tm_corr_reb_reb": cos_params["tm_corr"]["reb_reb"],
            "tm_corr_ast_ast": cos_params["tm_corr"]["ast_ast"],
            "blowout_mult_starter_lead": cos_params["blowout_mult"]["30_plus_s1_l1"],
            "blowout_mult_bench_trail": cos_params["blowout_mult"]["30_plus_s0_l0"],
            "sign_check_t2": "Cannibalization (negative stat correlation rho<0) makes NO-NO NEGATIVELY correlated (P(NO,NO) < P(NO)*P(NO)), NOT positively correlated; positive coupling for cannibalization is YES-NO or NO-YES!"
        },
        "gate_summary": {
            "n_pass_cut100_ceiling": n_pass_cut100,
            "n_pass_cut105_realistic": n_pass_cut105,
        },
        "cells": cells,
        "nba_2025_26_physics_replication": rep_25_26,
    }

    OUT_JSON.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    log(f"Wrote {OUT_JSON} (n_cells={len(cells)}, pass_cut100={n_pass_cut100}, pass_cut105={n_pass_cut105})")

    # Print crisp summary table
    print("\n=== EXP 334 SUMMARY TABLE ===")
    for c in cells:
        nm = c["cell"]
        if "regimes" in c:
            r0 = c["regimes"]["cut_1_00"]
            r5 = c["regimes"]["cut_1_05"]
            print(f"{nm:16s} | n={c['n_pairs']:5d} g={c['n_games']:3d} d={c['n_dates']:2d} | "
                  f"P_emp={c['p_emp']:.4f} vs Ind={c['p_indep_marg']:.4f} (lift={c['lift_emp_pp']:+5.2f}pp, ratio={c['lift_emp_ratio']:.4f}) | "
                  f"cut1.00 ROI={r0['roi_realized']*100:+6.2f}% [{r0['ci_date'][0]*100:+6.2f},{r0['ci_date'][1]*100:+6.2f}] q={c['bh_q_cut100']:.3f} | "
                  f"cut1.05 ROI={r5['roi_realized']*100:+6.2f}% | BE_cut={c['breakeven_cut']:.4f} | Singles={c['singles_roi']*100:+5.2f}%")
        elif "delta_hit_pp" in c:
            print(f"{nm:16s} | n={c['n_pairs']:5d} g={c['n_games']:3d} d={c['n_dates']:2d} | "
                  f"SG={c['p_emp_sg']:.4f} vs CG={c['p_emp_cg']:.4f} (dHit={c['delta_hit_pp']:+5.2f}pp [{c['delta_hit_ci_date_pp'][0]:+5.2f},{c['delta_hit_ci_date_pp'][1]:+5.2f}]) | "
                  f"dROI={c['delta_roi_cut100']*100:+5.2f}% p={c['delta_roi_p_date']:.3f} q={c['bh_q_cut100']:.3f}")
        else:
            a = c["all_games_2026"]
            lp = c["lopsided_spread_ge7_2026"]
            print(f"{nm:16s} | RealAsk=0 (BLOCKED) | 2026 NFL ALL n={a['n_team_games']} ({a['n_games']}g): P_emp={a['p_emp']:.4f} vs Ind={a['p_indep']:.4f} (lift={a['lift_pp']:+5.2f}pp, r={a['raw_corr_pass_vs_opp_rush']:+.3f}, p={a['p_date']:.3f}) | "
                  f"|spr|>=7 n={lp['n_team_games']}: lift={lp['lift_pp']:+5.2f}pp")

    print("\n=== 2025-26 NBA OOS PHYSICS REPLICATION ===")
    for k, v in rep_25_26.items():
        print(f"{k:30s} | n={v['n_pairs']:6d} g={v['n_games']:4d} d={v['n_dates']:3d} | P_emp={v['p_emp']:.4f} vs Ind={v['p_indep']:.4f} | lift={v['lift_pp']:+5.2f}pp [{v['lift_ci_date_pp'][0]:+5.2f},{v['lift_ci_date_pp'][1]:+5.2f}] ratio={v['lift_ratio']:.4f} p={v['p_date']:.4f}")


if __name__ == "__main__":
    main()
