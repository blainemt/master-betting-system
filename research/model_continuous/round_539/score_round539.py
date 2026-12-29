#!/usr/bin/env python3
"""Round 539: zero-refit real-ask shadow evaluation of engine/shadow_fixes.py on the
RESIDUAL settled 2026-12-25 PT real-Kalshi slice (quote_time_log snapshots +
chalk_capture settlements) that was never scored by rounds 532 or 534.

Cohort: last valid pre-tip quote row per (ticker, side) with game_date_pt == 2026-12-25,
joined to finalized 26DEC25 chalk_capture settlements, excluding every ticker in the
forward_tracker 26DEC25 set (all 741 tickers, covers every r532 leg) and every ticker
in round_534/events_testA.csv + legs_testB.csv (566 tickers).

Read-only inputs. Writes result.json under round_539 and registers 3 looks in
LOOK_LEDGER.jsonl. No real bets/orders.
"""
from __future__ import annotations

import collections
import glob
import json
import pathlib
import sys
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

ROOT = pathlib.Path("/workspace/master-betting")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine import shadow_fixes as sf  # noqa: E402
sys.path.insert(0, str(ROOT / "research" / "model_continuous"))
import look_ledger  # noqa: E402

OUT_PATH = ROOT / "research/model_continuous/round_539/result.json"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
SETTLED_PATH = ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl"
FT_RESULTS = ROOT / "research/forward_tracker/results.jsonl"
NBA_BASE_PATH = ROOT / "research/freebuff_runs/fs_nba_base.parquet"
R534_A = ROOT / "research/model_continuous/round_534/events_testA.csv"
R534_B = ROOT / "research/model_continuous/round_534/legs_testB.csv"

SAMPLE_ID = "shadow_fixes_post_dec25_residual_yes_2026"
DATE_CODE = "26DEC25"
DATE_STR = "2026-12-25"
BOOT_DRAWS = 2000
SEED = 20261222

MARKET_MAP = {
    "prop_points": "player_points",
    "prop_rebounds": "player_rebounds",
    "prop_assists": "player_assists",
    "prop_threes": "player_threes",
    "spread": "spread",
    "total": "total",
    "moneyline": "moneyline",
}
NBA_MARKET_MAP = {
    "player_assists": "ast",
    "player_rebounds": "reb",
    "player_points": "pts",
    "player_threes": "tpm",
}


def brier(y: np.ndarray, p: np.ndarray) -> float:
    return float(np.mean((y - p) ** 2))


def log_loss(y: np.ndarray, p: np.ndarray) -> float:
    pc = np.clip(p, 1e-6, 1.0 - 1e-6)
    return float(-np.mean(y * np.log(pc) + (1.0 - y) * np.log(1.0 - pc)))


def cluster_boot_ci(values_num, values_den, clusters, n_draws=BOOT_DRAWS, seed=SEED):
    n = len(values_num)
    if n < 5:
        return None
    cl_map = collections.defaultdict(list)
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


def cluster_boot_effect(diff, clusters, n_draws=BOOT_DRAWS, seed=SEED):
    """Game-cluster bootstrap 95% CI + normal-approx two-sided p for mean(diff)."""
    d = np.asarray(diff, dtype=float)
    if len(d) < 5:
        return {"effect": float(np.mean(d)) if len(d) else None, "ci": None,
                "boot_sd": None, "p_norm": None, "n_games": len(set(clusters))}
    cl_map = collections.defaultdict(list)
    for idx, c in enumerate(clusters):
        cl_map[str(c)].append(idx)
    keys = list(cl_map.keys())
    k = len(keys)
    if k < 2:
        return {"effect": float(np.mean(d)), "ci": None, "boot_sd": None,
                "p_norm": None, "n_games": k}
    c_sum = np.array([float(np.sum(d[cl_map[g]])) for g in keys], dtype=float)
    c_cnt = np.array([float(len(cl_map[g])) for g in keys], dtype=float)
    rng = np.random.default_rng(seed)
    idx_mat = rng.integers(0, k, size=(n_draws, k))
    boot = c_sum[idx_mat].sum(axis=1) / np.maximum(c_cnt[idx_mat].sum(axis=1), 1e-12)
    est = float(c_sum.sum() / c_cnt.sum())
    sd = float(np.std(boot, ddof=1))
    lo, hi = np.quantile(boot, [0.025, 0.975])
    p_norm = float(2 * sf.__dict__.get("_stats_norm_sf", lambda x: 1.0)(0)) if False else None
    try:
        from scipy.stats import norm
        p_norm = float(2 * norm.sf(abs(est) / sd)) if sd > 0 else 1.0
    except Exception:
        p_norm = None
    return {"effect": est, "ci": [round(float(lo), 6), round(float(hi), 6)],
            "boot_sd": sd, "p_norm": p_norm, "n_games": k}


def roi_metrics(y, ask, games, dates, p_model=None, p_alt=None):
    n = int(len(y))
    n_games = len(set(games))
    n_dates = len(set(dates))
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
        "games": n_games,
        "dates": n_dates,
        "hit": round(float(np.mean(y)), 6),
        "mean_ask": round(float(np.mean(ask)), 6),
        "roi_kalshi_ceil": round(float(np.sum(pnl_ceil) / np.sum(cost_ceil)), 6),
        "roi_kalshi_ceil_game_ci": cluster_boot_ci(pnl_ceil, cost_ceil, games),
        "roi_continuous": round(float(np.sum(pnl_cont) / np.sum(cost_cont)), 6),
        "roi_continuous_game_ci": cluster_boot_ci(pnl_cont, cost_cont, games),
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


def load_residual_slice():
    parts = []
    n_snaps = 0
    for f in sorted(glob.glob(QUOTE_GLOB)):
        n_snaps += 1
        d = pd.read_parquet(
            f,
            columns=["snapshot_ts_utc", "game_date_pt", "ticker", "sport", "market_type",
                     "series", "game_id", "side", "ask", "bid", "ask_valid", "pregame",
                     "minutes_to_tip", "model_p", "player", "team", "line"],
        )
        d = d[d["game_date_pt"].astype(str) == DATE_STR]
        if len(d):
            parts.append(d)
    q = pd.concat(parts, ignore_index=True)
    q["ask"] = pd.to_numeric(q["ask"], errors="coerce")
    q["bid"] = pd.to_numeric(q["bid"], errors="coerce")
    q["model_p"] = pd.to_numeric(q["model_p"], errors="coerce")
    q["side"] = q["side"].astype(str).str.lower()
    q = q[
        (q["pregame"] == True)
        & (q["ask_valid"] == True)
        & (q["minutes_to_tip"] > 0)
        & (q["ask"] > 0) & (q["ask"] < 1)
        & (q["model_p"] > 0) & (q["model_p"] < 1)
        & (q["side"].isin(["yes", "no"]))
    ].copy()
    q = q.sort_values("snapshot_ts_utc")
    q = q.groupby(["ticker", "side"], as_index=False).tail(1)

    results = {}
    for line in open(SETTLED_PATH):
        r = json.loads(line)
        t = r.get("ticker", "")
        if DATE_CODE in t and r.get("result") in ("yes", "no") and r.get("status") == "finalized":
            results[t] = r["result"]
    q = q[q["ticker"].isin(results)].copy()

    # exclusions: every forward_tracker 26DEC25 ticker + every round 534 ticker
    ft_tickers = set()
    for line in open(FT_RESULTS):
        if DATE_CODE in line:
            try:
                r = json.loads(line)
                if r.get("ticker"):
                    ft_tickers.add(str(r["ticker"]))
            except Exception:
                pass
    e = pd.read_csv(R534_A)
    b = pd.read_csv(R534_B)
    r534_tickers = set(e["ticker"].astype(str)) | set(b["ticker"].astype(str))
    n_before = len(q)
    q = q[~q["ticker"].isin(ft_tickers) & ~q["ticker"].isin(r534_tickers)].copy()
    # corrected cohort: keep exactly one canonical side per contract (YES side);
    # both-sides first run was void (see PREREG_CORRECTION.md)
    q = q[q["side"] == "yes"].copy()

    q["sport"] = q["sport"].astype(str).str.lower()
    q["market"] = q["market_type"].map(MARKET_MAP).fillna(q["market_type"].astype(str))
    q["group"] = q["game_id"].astype(str)
    q["date"] = DATE_STR
    q["y"] = [1.0 if results[t] == s else 0.0 for t, s in zip(q["ticker"], q["side"])]
    q["cal_p"] = q["model_p"].astype(float)
    q["ask"] = q["ask"].astype(float)
    q["model_p"] = q["model_p"].astype(float)
    q["threshold"] = q["line"]

    meta = {
        "quote_snapshots_scanned": n_snaps,
        "results_26DEC25_finalized_tickers": len(results),
        "joinable_ticker_sides_before_exclusion": int(n_before),
        "ft_26dec25_tickers_excluded": len(ft_tickers),
        "r534_tickers_excluded": len(r534_tickers),
        "eligible_ticker_sides": int(len(q)),
        "unique_tickers": int(q["ticker"].nunique()),
        "games": int(q["game_id"].nunique()),
        "dates": int(q["date"].nunique()),
        "sport_counts": q["sport"].value_counts().to_dict(),
        "sport_games": q.groupby("sport")["game_id"].nunique().to_dict(),
        "market_counts": q["market"].value_counts().to_dict(),
        "series_counts": q["series"].value_counts().to_dict(),
        "side_counts": q["side"].value_counts().to_dict(),
        "minutes_to_tip_min": round(float(q["minutes_to_tip"].min()), 2),
        "minutes_to_tip_median": round(float(q["minutes_to_tip"].median()), 2),
        "minutes_to_tip_max": round(float(q["minutes_to_tip"].max()), 2),
        "ask_min": round(float(q["ask"].min()), 4),
        "ask_max": round(float(q["ask"].max()), 4),
        "model_p_min": round(float(q["model_p"].min()), 4),
        "model_p_max": round(float(q["model_p"].max()), 4),
        "note": "residual Dec 25 PT slice, YES-only one row per contract: all forward_tracker 26DEC25 tickers and all r534 tickers removed; 0 overlap with r532/r534",
    }
    return q, meta


def fit_gh008_historical():
    base = pd.read_parquet(NBA_BASE_PATH)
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
        "train_source": "research/freebuff_runs/fs_nba_base.parquet (seasons 2023-24..2025-26)",
        "zero_refit_on_dec2026": True,
        "train_rows_total": int(len(panel)),
        "cells_fitted": cell_meta,
    }


def eval_gh008_real_ask(df, gate):
    nba = df[(df["sport"] == "nba") & (df["market"].isin(NBA_MARKET_MAP.keys()))].copy()
    nba["stat"] = nba["market"].map(NBA_MARKET_MAP)
    out = {"by_stat_band": {}, "ast_reb_pooled": {}}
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
        return out, scored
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
                "all": roi_metrics(sub["y"].to_numpy(), sub["ask"].to_numpy(), sub["group"].tolist(), sub["date"].tolist(),
                                   p_model=sub["model_p"].to_numpy(), p_alt=sub["p_va"].to_numpy()),
                "mean_p_low": round(float(sub["p_low"].mean()), 6),
                "gated_ceil": roi_metrics(g_ceil["y"].to_numpy(), g_ceil["ask"].to_numpy(), g_ceil["group"].tolist(), g_ceil["date"].tolist(),
                                          p_model=g_ceil["model_p"].to_numpy(), p_alt=g_ceil["p_va"].to_numpy()),
                "gated_cont": roi_metrics(g_cont["y"].to_numpy(), g_cont["ask"].to_numpy(), g_cont["group"].tolist(), g_cont["date"].tolist(),
                                          p_model=g_cont["model_p"].to_numpy(), p_alt=g_cont["p_va"].to_numpy()),
            }
    ar = scored[scored["stat"].isin(["ast", "reb"])]
    for bname, lo, hi in band_defs:
        sub = ar[(ar["model_p"] >= lo) & (ar["model_p"] < hi)]
        g_ceil = sub[sub["accept_ceil"]]
        g_cont = sub[sub["accept_cont"]]
        out["ast_reb_pooled"][bname] = {
            "all": roi_metrics(sub["y"].to_numpy(), sub["ask"].to_numpy(), sub["group"].tolist(), sub["date"].tolist(),
                               p_model=sub["model_p"].to_numpy(), p_alt=sub["p_va"].to_numpy()),
            "gated_ceil": roi_metrics(g_ceil["y"].to_numpy(), g_ceil["ask"].to_numpy(), g_ceil["group"].tolist(), g_ceil["date"].tolist(),
                                      p_model=g_ceil["model_p"].to_numpy(), p_alt=g_ceil["p_va"].to_numpy()),
            "gated_cont": roi_metrics(g_cont["y"].to_numpy(), g_cont["ask"].to_numpy(), g_cont["group"].tolist(), g_cont["date"].tolist(),
                                      p_model=g_cont["model_p"].to_numpy(), p_alt=g_cont["p_va"].to_numpy()),
        }
    return out, scored


def eval_fbq048_copula(df):
    rng = np.random.default_rng(SEED)
    tail = df[df["model_p"] >= 0.90].copy()
    res = {}
    for K in (5, 10):
        p_ind_list, p_cop_list, y_tkt_list = [], [], []
        n_dates_used = 0
        for dt, grp in tail.groupby("date"):
            by_game = grp.groupby("group").first().reset_index()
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
            ya = np.array(y_tkt_list)
            pi = np.array(p_ind_list)
            pc = np.array(p_cop_list)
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


def eval_fbq190_nba_cores(df):
    nba = df[(df["sport"] == "nba") & (df["market"].isin(["player_points", "player_threes"])) & (df["player"].astype(str) != "")].copy()
    pairs = []
    for (gid, pl, sd), grp in nba.groupby(["group", "player", "side"]):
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


def holm(ps):
    m = len(ps)
    order = np.argsort(ps)
    adj = np.empty(m)
    prev = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, (m - rank) * ps[idx])
        val = max(val, prev)
        adj[idx] = val
        prev = val
    return adj


def main():
    existing = look_ledger.look_count(SAMPLE_ID)
    if existing == 0:
        cap = look_ledger.check_planned_looks({SAMPLE_ID: 3})
        print("look capacity:", json.dumps(cap), flush=True)
    else:
        print(f"looks already registered for {SAMPLE_ID}: {existing} (idempotent rerun)", flush=True)
    df, meta = load_residual_slice()
    print("cohort:", json.dumps(meta), flush=True)
    legs_out = df[["ticker", "side", "sport", "market", "series", "group", "date",
                   "ask", "model_p", "y", "minutes_to_tip"]].copy()
    legs_out.to_csv(OUT_PATH.parent / "legs.csv", index=False)

    gate, gh008_fit_meta = fit_gh008_historical()
    gh008_res, nba_scored = eval_gh008_real_ask(df, gate)

    # --- headline evaluations
    # FBQ-188/202 prior-fit transfer on 0.80-0.99 (pooled)
    band80 = df[(df["model_p"] >= 0.80) & (df["model_p"] <= 0.99)].copy()
    p_pf = np.array([sf.fbq188_fbq202_priorfit_transfer_shadow(pm, sport=s, ask=ak)
                     for pm, s, ak in zip(band80["model_p"], band80["sport"], band80["ask"])], dtype=float)
    d_188 = (band80["y"].to_numpy() - p_pf) ** 2 - (band80["y"].to_numpy() - band80["model_p"].to_numpy()) ** 2
    e_188 = cluster_boot_effect(d_188, band80["group"].tolist())

    # FBQ-029 NBA all
    nba = df[df["sport"] == "nba"].copy()
    p_029 = sf.fbq029_shadow_calibrate(nba["model_p"].to_numpy(float), sport="nba", mode="joint")
    d_029 = (nba["y"].to_numpy() - p_029) ** 2 - (nba["y"].to_numpy() - nba["model_p"].to_numpy()) ** 2
    e_029 = cluster_boot_effect(d_029, nba["group"].tolist())

    # GH-008 ast+reb p>=0.95 band
    ar_hi = nba_scored[(nba_scored["stat"].isin(["ast", "reb"])) & (nba_scored["model_p"] >= 0.95)].copy()
    if len(ar_hi):
        d_gh = (ar_hi["y"].to_numpy() - ar_hi["p_va"].to_numpy()) ** 2 - (ar_hi["y"].to_numpy() - ar_hi["model_p"].to_numpy()) ** 2
        e_gh = cluster_boot_effect(d_gh, ar_hi["group"].tolist())
    else:
        e_gh = {"effect": None, "ci": None, "boot_sd": None, "p_norm": None, "n_games": 0}

    looks_spec = [
        ("fbq188_pooled_p080_099_dBrier_vs_model", e_188, int(len(band80))),
        ("fbq029_nba_all_dBrier_vs_model", e_029, int(len(nba))),
        ("gh008_astreb_p095_100_dBrier_vs_model", e_gh, int(len(ar_hi))),
    ]
    pvals = [e["p_norm"] if e.get("p_norm") is not None else 1.0 for _, e, _ in looks_spec]
    adjs = holm(pvals)
    look_rows = []
    looks_out = {}
    for (name, e, n), q in zip(looks_spec, adjs):
        eff = e.get("effect")
        ci = e.get("ci")
        if eff is None or ci is None:
            row = look_ledger.register_look(SAMPLE_ID, "539", name, None, None, n)
        else:
            row = look_ledger.register_look(SAMPLE_ID, "539", name, float(eff), tuple(ci), n)
        look_rows.append(row)
        looks_out[name] = {
            "n": n, "n_games": e.get("n_games"),
            "delta_brier_vs_model": eff, "delta_brier_ci": ci,
            "boot_sd": e.get("boot_sd"), "p_norm": e.get("p_norm"),
            "holm_p": float(q) if e.get("p_norm") is not None else None,
        }
        print(f"look {name}: n={n} dBrier={eff} CI={ci} p={e.get('p_norm')} Holm={q}", flush=True)

    # --- descriptives (not registered looks)
    overall = roi_metrics(df["y"].to_numpy(), df["ask"].to_numpy(), df["group"].tolist(), df["date"].tolist(),
                          p_model=df["model_p"].to_numpy())
    by_sport = {}
    for sp in sorted(df["sport"].unique()):
        sub = df[df["sport"] == sp]
        by_sport[sp] = roi_metrics(sub["y"].to_numpy(), sub["ask"].to_numpy(), sub["group"].tolist(), sub["date"].tolist(),
                                   p_model=sub["model_p"].to_numpy())
    by_market = {}
    for mk in sorted(df["market"].unique()):
        sub = df[df["market"] == mk]
        by_market[mk] = roi_metrics(sub["y"].to_numpy(), sub["ask"].to_numpy(), sub["group"].tolist(), sub["date"].tolist(),
                                    p_model=sub["model_p"].to_numpy())
    bands = {}
    for lo, hi, label in [(0.0, 0.5, "p_0.00_0.50"), (0.5, 0.8, "p_0.50_0.80"), (0.8, 0.9, "p_0.80_0.90"),
                          (0.9, 0.95, "p_0.90_0.95"), (0.95, 1.0, "p_0.95_1.00")]:
        sub = df[(df["model_p"] > lo) & (df["model_p"] <= hi)]
        if len(sub):
            bands[label] = roi_metrics(sub["y"].to_numpy(), sub["ask"].to_numpy(), sub["group"].tolist(), sub["date"].tolist(),
                                       p_model=sub["model_p"].to_numpy())

    fbq029_res = {}
    for sp in sorted(df["sport"].unique()):
        sub = df[df["sport"] == sp]
        p_cal = sf.fbq029_shadow_calibrate(sub["model_p"].to_numpy(), sport=sp, mode="joint")
        fbq029_res[sp] = roi_metrics(sub["y"].to_numpy(), sub["ask"].to_numpy(), sub["group"].tolist(), sub["date"].tolist(),
                                     p_model=sub["model_p"].to_numpy(), p_alt=p_cal)

    gh010_res = {}
    ncaab = df[df["sport"] == "ncaab"]
    for label, lo in (("p>=0.80", 0.80), ("p>=0.90", 0.90), ("all", 0.0)):
        sub = ncaab[ncaab["model_p"] >= lo]
        if len(sub) == 0:
            gh010_res[label] = {"n": 0}
            continue
        p_gh = np.array([sf.gh010_ncaab_zero_refit_shadow(pm, market=mk, ask=ak)
                         for pm, mk, ak in zip(sub["model_p"], sub["market"], sub["ask"])], dtype=float)
        gh010_res[label] = roi_metrics(sub["y"].to_numpy(), sub["ask"].to_numpy(), sub["group"].tolist(), sub["date"].tolist(),
                                       p_model=sub["model_p"].to_numpy(), p_alt=p_gh)

    fbq188_res = {}
    for sp in ("nba", "nfl", "ncaab", "nhl", "pooled"):
        sub = band80 if sp == "pooled" else band80[band80["sport"] == sp]
        if len(sub) == 0:
            fbq188_res[sp] = {"n": 0}
            continue
        p_pf_sp = np.array([sf.fbq188_fbq202_priorfit_transfer_shadow(pm, sport=s, ask=ak)
                            for pm, s, ak in zip(sub["model_p"], sub["sport"], sub["ask"])], dtype=float)
        fbq188_res[sp] = roi_metrics(sub["y"].to_numpy(), sub["ask"].to_numpy(), sub["group"].tolist(), sub["date"].tolist(),
                                     p_model=sub["model_p"].to_numpy(), p_alt=p_pf_sp)

    fbq191_res = {}
    for sp in ("pooled", "nba", "nfl"):
        sub = df if sp == "pooled" else df[df["sport"] == sp]
        if len(sub) == 0:
            fbq191_res[sp] = {"n_total": 0}
            continue
        v = sf.fbq191_adverse_selection_veto(sub["model_p"].to_numpy(), sub["ask"].to_numpy(), max_positive_gap=0.05)
        kept = sub[v["keep"]]
        vetoed = sub[v["vetoed"]]
        fbq191_res[sp] = {
            "n_total": int(len(sub)), "n_kept": int(len(kept)), "n_vetoed": int(len(vetoed)),
            "veto_rate": round(float(len(vetoed) / max(len(sub), 1)), 4),
            "kept": roi_metrics(kept["y"].to_numpy(), kept["ask"].to_numpy(), kept["group"].tolist(), kept["date"].tolist(),
                                p_model=kept["model_p"].to_numpy()),
            "vetoed": roi_metrics(vetoed["y"].to_numpy(), vetoed["ask"].to_numpy(), vetoed["group"].tolist(), vetoed["date"].tolist(),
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
            "blocker_note": "Cross-book dispersion absent in quote_time_log; Venn-Abers width q80 fallback on NBA p>=0.80.",
            "kept": roi_metrics(kept["y"].to_numpy(), kept["ask"].to_numpy(), kept["group"].tolist(), kept["date"].tolist(),
                                p_model=kept["model_p"].to_numpy(), p_alt=kept["p_va"].to_numpy()),
            "abstained": roi_metrics(abst["y"].to_numpy(), abst["ask"].to_numpy(), abst["group"].tolist(), abst["date"].tolist(),
                                     p_model=abst["model_p"].to_numpy(), p_alt=abst["p_va"].to_numpy()),
        }

    summary = {
        "round": 539,
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "zero_refit_on_dec2026": True,
        "bootstrap_draws": BOOT_DRAWS,
        "seed": SEED,
        "sample_id": SAMPLE_ID,
        "data_meta": meta,
        "gh008_fit_meta": gh008_fit_meta,
        "registered_looks": looks_out,
        "look_rows_registered": look_rows,
        "overall": overall,
        "by_sport": by_sport,
        "by_market": by_market,
        "by_model_p_band": bands,
        "gh008_real_ask": gh008_res,
        "fbq029_real_ask": fbq029_res,
        "fbq048_copula": eval_fbq048_copula(df),
        "gh010_ncaab_real_ask": gh010_res,
        "fbq188_fbq202_real_ask": fbq188_res,
        "fbq190_nba_cores": eval_fbq190_nba_cores(df),
        "fbq191_adverse_selection_veto": fbq191_res,
        "fbq197_va_width_gate": fbq197_res,
        "exposed_n": int(len(df)),
        "prospective_n": 0,
        "held_out_oos": 0,
        "promotions": 0,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(summary, indent=2) + "\n")
    print(f"Wrote {OUT_PATH} ({OUT_PATH.stat().st_size} bytes)", flush=True)


if __name__ == "__main__":
    main()
