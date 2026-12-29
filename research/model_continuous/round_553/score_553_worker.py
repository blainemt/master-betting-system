#!/usr/bin/env python3
"""Round 553 Agent37 worker: zero-refit real-ask shadow evaluation of
engine/shadow_fixes.py plus the frozen round-552 NBA over-bias logit shift
on the fresh never-scored settled quote-log residual slice (Dec 23, 2026 PT
NBA props + Dec 24, 2026 PT NFL game lines; all prior scored ticker sets
excluded, YES side only, settled from ESPN finals).

Reads legs_dec23_24_qtl_espn_residual.csv and fs_nba_base.parquet from
AGENT37_INPUT_DIR (cwd), imports shadow_fixes.py from the same directory,
writes result JSON to AGENT37_OUTPUT_DIR.  Runs off-box (CoS-108).  No
network, no writes outside the output dir.
"""
from __future__ import annotations

import collections
import json
import math
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import shadow_fixes as sf  # noqa: E402

IN_DIR = Path(os.environ.get("AGENT37_INPUT_DIR", str(HERE)))
OUT_DIR = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(HERE)))

BOOT_DRAWS = 2000
SEED = 20261222
NBA_MARKET_MAP = {
    "player_assists": "ast",
    "player_rebounds": "reb",
    "player_points": "pts",
    "player_threes": "tpm",
}
SAMPLE_ID = "shadow_and_obshift_post_dec23_qtl_espn_residual_yes_2026"
SHIFT_DELTA_NBA = -0.0750


def brier(y: np.ndarray, p: np.ndarray) -> float:
    return float(np.mean((y - p) ** 2))


def log_loss(y: np.ndarray, p: np.ndarray) -> float:
    pc = np.clip(p, 1e-6, 1.0 - 1e-6)
    return float(-np.mean(y * np.log(pc) + (1.0 - y) * np.log(1.0 - pc)))


def cluster_boot_ci(
    values_num: np.ndarray,
    values_den: Optional[np.ndarray],
    clusters: Sequence[str],
    n_draws: int = BOOT_DRAWS,
    seed: int = SEED,
) -> Optional[List[float]]:
    n = len(values_num)
    if n < 5:
        return None
    cl_map: Dict[str, List[int]] = collections.defaultdict(list)
    for idx, c in enumerate(clusters):
        cl_map[str(c)].append(idx)
    keys = list(cl_map.keys())
    k = len(keys)
    if k < 5:
        return None
    c_num = np.array([float(np.sum(values_num[cl_map[g]])) for g in keys], dtype=float)
    if values_den is not None:
        c_den = np.array([float(np.sum(values_den[cl_map[g]])) for g in keys], dtype=float)
    else:
        c_den = np.array([float(len(cl_map[g])) for g in keys], dtype=float)
    rng = np.random.default_rng(seed)
    idx_mat = rng.integers(0, k, size=(n_draws, k))
    boot_num = c_num[idx_mat].sum(axis=1)
    boot_den = c_den[idx_mat].sum(axis=1)
    valid = boot_den > 1e-12
    if not np.any(valid):
        return None
    stats = boot_num[valid] / boot_den[valid]
    lo, hi = np.quantile(stats, [0.025, 0.975])
    return [round(float(lo), 6), round(float(hi), 6)]


def cluster_boot_p(
    values_num: np.ndarray,
    clusters: Sequence[str],
    n_draws: int = BOOT_DRAWS,
    seed: int = SEED,
) -> Optional[float]:
    """Two-sided normal-approximation p from game-cluster bootstrap SD (as round 532)."""
    n = len(values_num)
    if n < 5:
        return None
    cl_map: Dict[str, List[int]] = collections.defaultdict(list)
    for idx, c in enumerate(clusters):
        cl_map[str(c)].append(idx)
    keys = list(cl_map.keys())
    k = len(keys)
    if k < 5:
        return None
    c_sum = np.array([float(np.sum(values_num[cl_map[g]])) for g in keys], dtype=float)
    c_n = np.array([float(len(cl_map[g])) for g in keys], dtype=float)
    rng = np.random.default_rng(seed)
    idx_mat = rng.integers(0, k, size=(n_draws, k))
    boot = c_sum[idx_mat].sum(axis=1) / c_n[idx_mat].sum(axis=1)
    effect = float(np.mean(values_num))
    sd = float(np.std(boot, ddof=1))
    if sd == 0.0:
        return 0.0 if effect != 0.0 else 1.0
    return float(math.erfc(abs(effect) / sd / math.sqrt(2.0)))


def holm(pvals: List[Optional[float]], alpha: float = 0.05):
    ps = [1.0 if p is None else float(p) for p in pvals]
    m = len(ps)
    order = sorted(range(m), key=lambda i: ps[i])
    adj = [1.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        val = min(1.0, (m - rank) * ps[i])
        running = max(running, val)
        adj[i] = running
    return adj, [a <= alpha for a in adj]


def roi_metrics(
    y: np.ndarray,
    ask: np.ndarray,
    games: Sequence[str],
    dates: Sequence[str],
    p_model: Optional[np.ndarray] = None,
    p_alt: Optional[np.ndarray] = None,
) -> Dict[str, Any]:
    n = int(len(y))
    if n == 0:
        return {"n": 0, "games": 0, "dates": 0}
    fee_ceil = sf.kalshi_taker_fee_ceil(ask)
    fee_cont = sf.kalshi_taker_fee_continuous(ask)
    pnl_ceil = y - ask - fee_ceil
    cost_ceil = ask + fee_ceil
    pnl_cont = y - ask - fee_cont
    cost_cont = ask + fee_cont
    out: Dict[str, Any] = {
        "n": n,
        "games": len(set(games)),
        "dates": len(set(dates)),
        "hit": round(float(np.mean(y)), 6),
        "mean_ask": round(float(np.mean(ask)), 6),
        "roi_kalshi_ceil": round(float(np.sum(pnl_ceil) / np.sum(cost_ceil)), 6),
        "roi_kalshi_ceil_game_ci": cluster_boot_ci(pnl_ceil, cost_ceil, games),
        "roi_continuous": round(float(np.sum(pnl_cont) / np.sum(cost_cont)), 6),
        "mean_pnl_ceil": round(float(np.mean(pnl_ceil)), 6),
        "mean_pnl_cont": round(float(np.mean(pnl_cont)), 6),
    }
    if p_model is not None:
        out["mean_p_model"] = round(float(np.mean(p_model)), 6)
        out["brier_model"] = round(brier(y, p_model), 6)
        out["ll_model"] = round(log_loss(y, p_model), 6)
    if p_alt is not None:
        out["mean_p_shadow"] = round(float(np.mean(p_alt)), 6)
        out["brier_shadow"] = round(brier(y, p_alt), 6)
        out["ll_shadow"] = round(log_loss(y, p_alt), 6)
        if p_model is not None:
            db = (y - p_alt) ** 2 - (y - p_model) ** 2
            out["dBrier_vs_model"] = round(float(np.mean(db)), 6)
            out["dBrier_game_ci"] = cluster_boot_ci(db, None, games)
            pc1 = np.clip(p_alt, 1e-6, 1.0 - 1e-6)
            pc0 = np.clip(p_model, 1e-6, 1.0 - 1e-6)
            dll = -(y * np.log(pc1) + (1.0 - y) * np.log(1.0 - pc1)) + (y * np.log(pc0) + (1.0 - y) * np.log(1.0 - pc0))
            out["dLL_vs_model"] = round(float(np.mean(dll)), 6)
            out["dLL_game_ci"] = cluster_boot_ci(dll, None, games)
    return out


def fit_gh008_historical():
    base = pd.read_parquet(IN_DIR / "fs_nba_base.parquet",
                           columns=["date_et", "stat", "prior_hit_yes_1", "prior_hit_yes_2",
                                    "prior_hit_yes_3", "prior_hit_yes_4", "prior_hit_yes_5",
                                    "prior_hit_yes_6", "hit_yes_1", "hit_yes_2", "hit_yes_3",
                                    "hit_yes_4", "hit_yes_5", "hit_yes_6"])
    parts = []
    for k in range(1, 7):
        parts.append(pd.DataFrame({
            "date": base["date_et"].astype(str).str[:10].values,
            "stat": base["stat"].astype(str).values,
            "p_model": base[f"prior_hit_yes_{k}"].astype(float).values,
            "hit": base[f"hit_yes_{k}"].astype(float).values,
        }))
    panel = pd.concat(parts, ignore_index=True)
    panel = panel.dropna(subset=["p_model", "hit", "date", "stat"])
    panel = panel[(panel["p_model"] > 1e-6) & (panel["p_model"] < 1 - 1e-6) & (panel["hit"].isin([0.0, 1.0]))].copy()
    panel = panel.sort_values("date")
    gate = sf.GH008ShadowGate(alpha=0.10, min_cal=100)
    cell_meta = {}
    for stat in ("ast", "reb", "pts", "tpm"):
        sub_s = panel[panel["stat"] == stat]
        for bname, lo, hi in sf.GH008ShadowGate.BANDS:
            sub = sub_s[(sub_s["p_model"] >= lo) & (sub_s["p_model"] < hi)]
            if len(sub) >= 100:
                gate.fit_cell(stat, bname, sub["p_model"].to_numpy(float), sub["hit"].to_numpy(float))
                c = gate.cells[(stat, bname)]
                cell_meta[f"{stat}|{bname}"] = {"n_train": c.n_cal, "conformal_margin": round(c.margin, 6)}
    return gate, {
        "train_source": "fs_nba_base.parquet (seasons 2023-24..2025-26)",
        "zero_refit_on_dec2026": True,
        "train_rows_total": int(len(panel)),
        "cells_fitted": cell_meta,
    }


def eval_gh008_real_ask(df: pd.DataFrame, gate):
    nba = df[(df["sport"] == "nba") & (df["market"].isin(NBA_MARKET_MAP.keys()))].copy()
    nba["stat"] = nba["market"].map(NBA_MARKET_MAP)
    out: Dict[str, Any] = {"by_stat_band": {}, "ast_reb_pooled": {}}
    scored_parts = []
    for stat in ("ast", "reb", "pts", "tpm"):
        sub = nba[nba["stat"] == stat].copy()
        if len(sub) == 0:
            continue
        sc_ceil = gate.score(stat, sub["model_p"].to_numpy(float), sub["ask"].to_numpy(float), fee_mode="kalshi_ceil")
        sc_cont = gate.score(stat, sub["model_p"].to_numpy(float), sub["ask"].to_numpy(float), fee_mode="continuous")
        sub["p_va"] = sc_ceil["p_va"]
        sub["p_low"] = sc_ceil["p_low"]
        sub["va_width"] = sc_ceil["va_width"]
        sub["accept_ceil"] = sc_ceil["accept"]
        sub["accept_cont"] = sc_cont["accept"]
        scored_parts.append(sub)
    scored = pd.concat(scored_parts, ignore_index=True) if scored_parts else pd.DataFrame()
    if len(scored) == 0:
        return {"error": "no joinable NBA player prop rows"}, scored
    band_defs = [("p_0.95_1.00", 0.95, 1.01), ("p_0.90_0.95", 0.90, 0.95), ("overall", 0.0, 1.01)]
    for stat in ("ast", "reb", "pts", "tpm"):
        for bname, lo, hi in band_defs:
            sub = scored[(scored["stat"] == stat) & (scored["model_p"] >= lo) & (scored["model_p"] < hi)]
            key = f"{stat}|{bname}"
            if len(sub) == 0:
                out["by_stat_band"][key] = {"all": {"n": 0}, "gated_ceil": {"n": 0}, "gated_cont": {"n": 0}}
                continue
            g_ceil = sub[sub["accept_ceil"]]
            g_cont = sub[sub["accept_cont"]]
            out["by_stat_band"][key] = {
                "all": roi_metrics(sub["y"].to_numpy(), sub["ask"].to_numpy(), sub["game_id"].tolist(), sub["date"].tolist(),
                                   p_model=sub["model_p"].to_numpy(), p_alt=sub["p_va"].to_numpy()),
                "mean_p_low": round(float(sub["p_low"].mean()), 6),
                "gated_ceil": roi_metrics(g_ceil["y"].to_numpy(), g_ceil["ask"].to_numpy(), g_ceil["game_id"].tolist(), g_ceil["date"].tolist(),
                                          p_model=g_ceil["model_p"].to_numpy(), p_alt=g_ceil["p_va"].to_numpy()),
                "gated_cont": roi_metrics(g_cont["y"].to_numpy(), g_cont["ask"].to_numpy(), g_cont["game_id"].tolist(), g_cont["date"].tolist(),
                                          p_model=g_cont["model_p"].to_numpy(), p_alt=g_cont["p_va"].to_numpy()),
            }
    ar = scored[scored["stat"].isin(["ast", "reb"])]
    for bname, lo, hi in band_defs:
        sub = ar[(ar["model_p"] >= lo) & (ar["model_p"] < hi)]
        g_ceil = sub[sub["accept_ceil"]]
        g_cont = sub[sub["accept_cont"]]
        out["ast_reb_pooled"][bname] = {
            "all": roi_metrics(sub["y"].to_numpy(), sub["ask"].to_numpy(), sub["game_id"].tolist(), sub["date"].tolist(),
                               p_model=sub["model_p"].to_numpy(), p_alt=sub["p_va"].to_numpy()),
            "gated_ceil": roi_metrics(g_ceil["y"].to_numpy(), g_ceil["ask"].to_numpy(), g_ceil["game_id"].tolist(), g_ceil["date"].tolist(),
                                      p_model=g_ceil["model_p"].to_numpy(), p_alt=g_ceil["p_va"].to_numpy()),
            "gated_cont": roi_metrics(g_cont["y"].to_numpy(), g_cont["ask"].to_numpy(), g_cont["game_id"].tolist(), g_cont["date"].tolist(),
                                      p_model=g_cont["model_p"].to_numpy(), p_alt=g_cont["p_va"].to_numpy()),
        }
    return out, scored


def eval_fbq048_copula(df: pd.DataFrame):
    rng = np.random.default_rng(SEED)
    tail = df[df["model_p"] >= 0.90].copy()
    res = {}
    for K in (5, 10):
        p_ind_list, p_cop_list, y_tkt_list = [], [], []
        n_dates_used = 0
        for dt, grp in tail.groupby("date"):
            by_game = grp.groupby("game_id").first().reset_index()
            if len(by_game) < K:
                continue
            n_dates_used += 1
            n_sample = min(40, len(by_game) * 2)
            probs = by_game["cal_p"].to_numpy(float)
            ys = by_game["y"].to_numpy(float)
            for _ in range(n_sample):
                idx = rng.choice(len(by_game), size=K, replace=False)
                ps = probs[idx]
                hit = 1.0 if np.all(ys[idx] == 1.0) else 0.0
                p_ind_list.append(sf.fbq048_independence_joint(ps))
                p_cop_list.append(sf.fbq048_date_latent_copula_joint(ps, rho=sf.FBQ048_DEFAULT_RHO["pooled"]))
                y_tkt_list.append(hit)
        if y_tkt_list:
            ya = np.array(y_tkt_list); pi = np.array(p_ind_list); pc = np.array(p_cop_list)
            res[f"K={K}"] = {
                "n_pseudo_tickets": len(ya), "n_dates": n_dates_used,
                "realized_hit": round(float(ya.mean()), 6),
                "mean_p_ind": round(float(pi.mean()), 6),
                "mean_p_copula": round(float(pc.mean()), 6),
                "brier_ind": round(brier(ya, pi), 6),
                "brier_copula": round(brier(ya, pc), 6),
                "dBrier_cop_minus_ind": round(brier(ya, pc) - brier(ya, pi), 6),
                "ll_ind": round(log_loss(ya, pi), 6),
                "ll_copula": round(log_loss(ya, pc), 6),
                "dLL_cop_minus_ind": round(log_loss(ya, pc) - log_loss(ya, pi), 6),
            }
        else:
            res[f"K={K}"] = {"n_pseudo_tickets": 0}
    return res


def eval_fbq190_nba_cores(df: pd.DataFrame):
    nba = df[(df["sport"] == "nba") & (df["market"].isin(["player_points", "player_threes"])) & (df["player"] != "")].copy()
    pairs = []
    for (gid, pl, sd), grp in nba.groupby(["game_id", "player", "side"]):
        pts = grp[grp["market"] == "player_points"]
        tpm = grp[grp["market"] == "player_threes"]
        if len(pts) == 0 or len(tpm) == 0:
            continue
        r_pts = pts.iloc[(pts["ask"] - 0.5).abs().argmin()]
        r_tpm = tpm.iloc[(tpm["ask"] - 0.5).abs().argmin()]
        pat = "nba_pts_tpm_OO" if sd == "yes" else "nba_pts_tpm_UU"
        joint_info = sf.fbq190_correlated_core_joint([r_pts["ask"], r_tpm["ask"]], pattern=pat)
        pairs.append({
            "pattern": pat, "game_id": gid, "date": r_pts["date"],
            "y_joint": 1.0 if (r_pts["y"] == 1.0 and r_tpm["y"] == 1.0) else 0.0,
            "p_ind_ask": float(r_pts["ask"] * r_tpm["ask"]),
            "p_joint_fbq190": float(joint_info["p_joint"]),
        })
    if not pairs:
        return {"n_pairs": 0, "note": "No matched NBA same-player pts+tpm pairs found"}
    pdf = pd.DataFrame(pairs)
    out = {}
    for pat, grp in pdf.groupby("pattern"):
        emp_hit = float(grp["y_joint"].mean())
        ind_p = float(grp["p_ind_ask"].mean())
        out[pat] = {
            "n_pairs": int(len(grp)), "games": int(grp["game_id"].nunique()), "dates": int(grp["date"].nunique()),
            "empirical_joint_hit": round(emp_hit, 6),
            "mean_ind_ask_prod": round(ind_p, 6),
            "empirical_lift_vs_ind": round(emp_hit / max(ind_p, 1e-9), 4),
            "mean_fbq190_p_joint": round(float(grp["p_joint_fbq190"].mean()), 6),
            "brier_ind": round(brier(grp["y_joint"].to_numpy(), grp["p_ind_ask"].to_numpy()), 6),
            "brier_fbq190": round(brier(grp["y_joint"].to_numpy(), grp["p_joint_fbq190"].to_numpy()), 6),
        }
    return out


def eval_nfl_game_lines(df: pd.DataFrame):
    nfl = df[df["sport"] == "nfl"].copy()
    if len(nfl) == 0:
        return {"n": 0}
    out = {}
    for mk, sub in nfl.groupby("market"):
        y = sub["y"].to_numpy(float)
        ask = sub["ask"].to_numpy(float)
        pm = sub["model_p"].to_numpy(float)
        m = roi_metrics(y, ask, sub["game_id"].tolist(), sub["date"].tolist(),
                        p_model=pm, p_alt=None)
        m["brier_ask"] = round(brier(y, ask), 6)
        m["ll_ask"] = round(log_loss(y, ask), 6)
        m["dBrier_model_minus_ask"] = round(brier(y, pm) - brier(y, ask), 6)
        m["dLL_model_minus_ask"] = round(log_loss(y, pm) - log_loss(y, ask), 6)
        m["_dBrier_p"] = cluster_boot_p(
            (y - pm) ** 2 - (y - ask) ** 2, sub["game_id"].tolist())
        out[mk] = m
    return out


def evaluate_round552_shift(df: pd.DataFrame, delta: float = SHIFT_DELTA_NBA):
    """Frozen round-552 NBA over-bias logit shift p_shift = sigmoid(logit(model_p)+delta)."""
    nba = df[df["sport"] == "nba"].copy()
    if len(nba) == 0:
        return {"n": 0, "delta": delta}
    p_raw = nba["model_p"].to_numpy(float)
    p_shift = sf._sigmoid(sf._logit(p_raw) + delta)
    nba["p_shift"] = p_shift

    def pack(sub: pd.DataFrame):
        y = sub["y"].to_numpy(float)
        ask = sub["ask"].to_numpy(float)
        pr = sub["model_p"].to_numpy(float)
        ps = sub["p_shift"].to_numpy(float)
        m = roi_metrics(y, ask, sub["game_id"].tolist(), sub["date"].tolist(), p_model=pr, p_alt=ps)
        m["brier_ask"] = round(brier(y, ask), 6)
        m["ll_ask"] = round(log_loss(y, ask), 6)
        m["dBrier_shift_minus_ask"] = round(brier(y, ps) - brier(y, ask), 6)
        m["dLL_shift_minus_ask"] = round(log_loss(y, ps) - log_loss(y, ask), 6)
        m["dBrier_model_minus_ask"] = round(brier(y, pr) - brier(y, ask), 6)
        m["dLL_model_minus_ask"] = round(log_loss(y, pr) - log_loss(y, ask), 6)
        db = (y - ps) ** 2 - (y - pr) ** 2
        m["_dBrier_p"] = cluster_boot_p(db, sub["game_id"].tolist())
        return m

    out = {"n": int(len(nba)), "games": int(nba["game_id"].nunique()), "delta": delta,
           "p_shift_min": round(float(p_shift.min()), 6), "p_shift_max": round(float(p_shift.max()), 6),
           "mean_p_model": round(float(np.mean(p_raw)), 6),
           "mean_p_shift": round(float(np.mean(p_shift)), 6),
           "realized_hit": round(float(nba["y"].mean()), 6),
           "overall": pack(nba), "by_market": {}, "by_band": {}}
    for mk, sub in nba.groupby("market"):
        out["by_market"][mk] = pack(sub)
    for label, lo, hi in [("p<=0.50", 0.0, 0.50), ("0.50<p<=0.80", 0.50, 0.80),
                          ("0.80<p<=0.90", 0.80, 0.90), ("p>0.90", 0.90, 1.01)]:
        sub = nba[(nba["model_p"] > lo) & (nba["model_p"] <= hi)]
        if len(sub):
            out["by_band"][label] = pack(sub)
    return out


def main():
    raw_df = pd.read_csv(IN_DIR / "legs_dec23_24_qtl_espn_residual.csv")
    n_raw = int(len(raw_df))
    df = raw_df[raw_df["matched"] == 1].copy()
    for c in ("ask", "model_p", "y", "threshold", "stat_value", "cal_p"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["ask", "model_p", "y", "cal_p"]).copy()
    df["game_id"] = df["game_id"].astype(str)
    df["date"] = df["date"].astype(str)
    df["side"] = df["side"].astype(str).str.lower()
    df["sport"] = df["sport"].astype(str).str.lower()
    df["market"] = df["market"].astype(str).str.lower()
    df["player"] = df["player"].fillna("").astype(str)

    gate, gh008_fit_meta = fit_gh008_historical()
    gh008_res, nba_scored = eval_gh008_real_ask(df, gate)

    fbq029_res = {}
    for sp in ("nba", "ncaab", "nhl", "nfl"):
        sub = df[df["sport"] == sp]
        if len(sub) == 0:
            continue
        p_cal = sf.fbq029_shadow_calibrate(sub["model_p"].to_numpy(), sport=sp, mode="joint")
        fbq029_res[sp] = roi_metrics(sub["y"].to_numpy(), sub["ask"].to_numpy(), sub["game_id"].tolist(), sub["date"].tolist(),
                                     p_model=sub["model_p"].to_numpy(), p_alt=p_cal)
        fbq029_res[sp]["_dBrier_p"] = cluster_boot_p(
            (sub["y"].to_numpy() - p_cal) ** 2 - (sub["y"].to_numpy() - sub["model_p"].to_numpy()) ** 2,
            sub["game_id"].tolist(),
        )

    ncaab = df[df["sport"] == "ncaab"].copy()
    gh010_res = {}
    for label, lo in (("p>=0.80", 0.80), ("p>=0.90", 0.90), ("all", 0.0)):
        sub = ncaab[ncaab["model_p"] >= lo]
        if len(sub) == 0:
            continue
        p_gh010 = np.array([sf.gh010_ncaab_zero_refit_shadow(pm, market=mk, ask=ak)
                            for pm, mk, ak in zip(sub["model_p"], sub["market"], sub["ask"])], dtype=float)
        gh010_res[label] = roi_metrics(sub["y"].to_numpy(), sub["ask"].to_numpy(), sub["game_id"].tolist(), sub["date"].tolist(),
                                       p_model=sub["model_p"].to_numpy(), p_alt=p_gh010)

    fbq188_res = {}
    band80 = df[(df["model_p"] >= 0.80) & (df["model_p"] <= 0.99)]
    for sp in ("nba", "nhl", "nfl", "ncaab", "pooled"):
        sub = band80 if sp == "pooled" else band80[band80["sport"] == sp]
        if len(sub) == 0:
            continue
        p_pf = np.array([sf.fbq188_fbq202_priorfit_transfer_shadow(pm, sport=s, ask=ak)
                         for pm, s, ak in zip(sub["model_p"], sub["sport"], sub["ask"])], dtype=float)
        m = roi_metrics(sub["y"].to_numpy(), sub["ask"].to_numpy(), sub["game_id"].tolist(), sub["date"].tolist(),
                        p_model=sub["model_p"].to_numpy(), p_alt=p_pf)
        m["_dBrier_p"] = cluster_boot_p(
            (sub["y"].to_numpy() - p_pf) ** 2 - (sub["y"].to_numpy() - sub["model_p"].to_numpy()) ** 2,
            sub["game_id"].tolist(),
        )
        fbq188_res[sp] = m

    fbq191_res = {}
    for sp in ("pooled", "ncaab", "nba", "nhl", "nfl"):
        sub = df if sp == "pooled" else df[df["sport"] == sp]
        if len(sub) == 0:
            continue
        v = sf.fbq191_adverse_selection_veto(sub["model_p"].to_numpy(), sub["ask"].to_numpy(), max_positive_gap=0.05)
        kept = sub[v["keep"]]
        vetoed = sub[v["vetoed"]]
        fbq191_res[sp] = {
            "n_total": int(len(sub)), "n_kept": int(len(kept)), "n_vetoed": int(len(vetoed)),
            "veto_rate": round(float(len(vetoed) / max(len(sub), 1)), 4),
            "kept": roi_metrics(kept["y"].to_numpy(), kept["ask"].to_numpy(), kept["game_id"].tolist(), kept["date"].tolist(),
                                p_model=kept["model_p"].to_numpy()),
            "vetoed": roi_metrics(vetoed["y"].to_numpy(), vetoed["ask"].to_numpy(), vetoed["game_id"].tolist(), vetoed["date"].tolist(),
                                  p_model=vetoed["model_p"].to_numpy()),
        }

    fbq197_res = {}
    nba_80 = nba_scored[nba_scored["model_p"] >= 0.80].copy()
    if len(nba_80):
        g80 = sf.fbq197_dispersion_va_gate(nba_80["va_width"].to_numpy(), book_dispersion=None, quantile=0.80)
        kept = nba_80[g80["keep"]]
        abst = nba_80[g80["abstain"]]
        fbq197_res = {
            "variant": g80["variant"], "dispersion_available": g80["dispersion_available"],
            "width_q80_threshold": round(float(g80["width_threshold"]), 6),
            "blocker_note": "Cross-book dispersion absent in forward_tracker/log.jsonl; evaluated Venn-Abers width q80 fallback on NBA p>=0.80.",
            "kept": roi_metrics(kept["y"].to_numpy(), kept["ask"].to_numpy(), kept["game_id"].tolist(), kept["date"].tolist(),
                                p_model=kept["model_p"].to_numpy(), p_alt=kept["p_va"].to_numpy()),
            "abstained": roi_metrics(abst["y"].to_numpy(), abst["ask"].to_numpy(), abst["game_id"].tolist(), abst["date"].tolist(),
                                     p_model=abst["model_p"].to_numpy(), p_alt=abst["p_va"].to_numpy()),
        }

    # Registered looks + Holm
    shift_res = evaluate_round552_shift(df)
    look_names = [
        "fbq188_pooled_p080_099_dBrier_vs_model",
        "fbq029_nba_all_dBrier_vs_model",
        "round552_nba_delta075_dBrier_vs_model",
    ]
    lk = []
    m188 = fbq188_res.get("pooled")
    lk.append({"look": look_names[0], "n": int(m188["n"]) if m188 else 0,
               "effect": m188.get("dBrier_vs_model") if m188 else None,
               "ci": m188.get("dBrier_game_ci") if m188 else None,
               "raw_p": m188.get("_dBrier_p") if m188 else None})
    m029nba = fbq029_res.get("nba")
    lk.append({"look": look_names[1], "n": int(m029nba["n"]) if m029nba else 0,
               "effect": m029nba.get("dBrier_vs_model") if m029nba else None,
               "ci": m029nba.get("dBrier_game_ci") if m029nba else None,
               "raw_p": m029nba.get("_dBrier_p") if m029nba else None})
    mshift = shift_res.get("overall")
    lk.append({"look": look_names[2], "n": int(shift_res.get("n", 0)),
               "effect": mshift.get("dBrier_vs_model") if mshift else None,
               "ci": mshift.get("dBrier_game_ci") if mshift else None,
               "raw_p": mshift.get("_dBrier_p") if mshift else None})
    adj, rej = holm([x["raw_p"] for x in lk])
    for x, a in zip(lk, adj):
        x["holm_p"] = round(float(a), 6)

    # Descriptive by sport and model-p band
    desc = {}
    for sp in ("nba", "nhl", "nfl", "pooled"):
        sub = df if sp == "pooled" else df[df["sport"] == sp]
        if len(sub):
            desc[sp] = roi_metrics(sub["y"].to_numpy(), sub["ask"].to_numpy(), sub["game_id"].tolist(), sub["date"].tolist(),
                                   p_model=sub["model_p"].to_numpy())
    bands = {}
    for label, lo, hi in [("p<=0.50", 0.0, 0.50), ("0.50<p<=0.80", 0.50, 0.80), ("0.80<p<=0.90", 0.80, 0.90),
                          ("p>0.90", 0.90, 1.01)]:
        sub = df[(df["model_p"] > lo) & (df["model_p"] <= hi)]
        bands[label] = roi_metrics(sub["y"].to_numpy(), sub["ask"].to_numpy(), sub["game_id"].tolist(), sub["date"].tolist(),
                                   p_model=sub["model_p"].to_numpy())
    by_sm = {}
    for (sp, mk), sub in df.groupby(["sport", "market"]):
        by_sm[f"{sp}|{mk}"] = roi_metrics(sub["y"].to_numpy(), sub["ask"].to_numpy(), sub["game_id"].tolist(), sub["date"].tolist(),
                                          p_model=sub["model_p"].to_numpy())

    summary = {
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sample_id": SAMPLE_ID,
        "zero_refit_on_dec2026": True,
        "bootstrap_draws": BOOT_DRAWS,
        "bootstrap_seed": SEED,
        "data_meta": {
            "dedup_legs": n_raw,
            "settled_binary_legs": int(len(df)),
            "games": int(df["game_id"].nunique()),
            "dates": sorted(df["date"].unique().tolist()),
            "sport_counts": df["sport"].value_counts().to_dict(),
            "sport_market_counts": {f"{k[0]}|{k[1]}": int(v) for k, v in df.groupby(["sport", "market"]).size().items()},
            "side_counts": df["side"].value_counts().to_dict(),
            "ask_min": round(float(df["ask"].min()), 4), "ask_max": round(float(df["ask"].max()), 4),
        },
        "registered_looks": lk,
        "overall": desc,
        "by_model_p_band": bands,
        "by_sport_market": by_sm,
        "gh008_fit_meta": gh008_fit_meta,
        "gh008_dec2026_real_ask": gh008_res,
        "fbq029_dec2026_real_ask": fbq029_res,
        "fbq188_fbq202_dec2026_real_ask": fbq188_res,
        "fbq191_dec2026_adverse_selection_veto": fbq191_res,
        "fbq048_dec2026_copula": eval_fbq048_copula(df),
        "fbq190_dec2026_nba_cores": eval_fbq190_nba_cores(df),
        "fbq197_dec2026_va_width_gate": fbq197_res,
        "gh010_dec2026_ncaab_real_ask": gh010_res,
        "round552_shift_dec2026_real_ask": shift_res,
        "nfl_game_lines_descriptive": eval_nfl_game_lines(df),
        "non_joinable_blockers": {
            "FBQ-092_FBQ-106_FBQ-107": "forward_tracker/log.jsonl lacks prior-5 TOI regime, time-in-regime, rest/b2b, and teammate-availability covariates.",
            "FBQ-112_FBQ-134": "forward_tracker/log.jsonl lacks NPMLE meta-label credibility features (nbooks, line-move, hazard survival).",
            "FBQ-128": "forward log lacks player-game starter_pf/pct_min24 history.",
            "FBQ-159": "0 NFL player-prop rows in forward_tracker/log.jsonl.",
            "FBQ-196": "forward_tracker/log.jsonl is pregame-only (0 live in-game score/clock states).",
        },
        "registry_ids": sorted(sf.SHADOW_FIX_REGISTRY.keys()),
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / "result.json"
    out_path.write_text(json.dumps(summary, indent=2) + "\n")
    print(f"Wrote {out_path} ({out_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
