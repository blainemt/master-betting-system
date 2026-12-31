#!/usr/bin/env python3
"""Round 607 Agent37 worker: zero-refit real-ask shadow evaluation of
engine/shadow_fixes.py on the fresh never-scored settled 2026-12-29 PT
leftover-settled slice (NBA game 401910219 player props + NCAAB SDSUUCLA /
AFAUTAH game lines; YES side only; settled from completed ESPN finals and
cbb scoreboard 20261229 completed events).

Reads legs_dec29_qtl_residual_games_yes.csv and shadow_fixes.py from
AGENT37_INPUT_DIR (cwd), writes result JSON to AGENT37_OUTPUT_DIR.
Runs off-box (CoS-108). No network.
"""
from __future__ import annotations

import collections
import json
import math
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
IN_DIR = Path(os.environ.get("AGENT37_INPUT_DIR", str(HERE)))
OUT_DIR = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(HERE)))
sys.path.insert(0, str(IN_DIR))
sys.path.insert(0, str(HERE))
import shadow_fixes as sf  # noqa: E402

BOOT_DRAWS = 2000
SEED = 20261308
SAMPLE_ID = "shadow_fixes_post_dec29_qtl_residual_games_yes_2026"


def brier(y, p):
    return float(np.mean((np.asarray(y, float) - np.asarray(p, float)) ** 2))


def log_loss(y, p):
    pc = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(pc) + (1.0 - y) * np.log(1.0 - pc)))


def cluster_map(clusters):
    m = collections.defaultdict(list)
    for idx, c in enumerate(clusters):
        m[str(c)].append(idx)
    return list(m.keys()), m


def cluster_boot_ci(values_num, values_den, clusters, n_draws=BOOT_DRAWS, seed=SEED):
    n = len(values_num)
    if n < 5:
        return None
    keys, cl_map = cluster_map(clusters)
    k = len(keys)
    if k < 5:
        return None
    c_num = np.array([float(np.sum(np.asarray(values_num)[cl_map[g]])) for g in keys])
    if values_den is not None:
        c_den = np.array([float(np.sum(np.asarray(values_den)[cl_map[g]])) for g in keys])
    else:
        c_den = np.array([float(len(cl_map[g])) for g in keys])
    rng = np.random.default_rng(seed)
    idx_mat = rng.integers(0, k, size=(n_draws, k))
    bn = c_num[idx_mat].sum(axis=1)
    bd = c_den[idx_mat].sum(axis=1)
    valid = bd > 1e-12
    if not np.any(valid):
        return None
    stats = bn[valid] / bd[valid]
    lo, hi = np.quantile(stats, [0.025, 0.975])
    return [round(float(lo), 6), round(float(hi), 6)]


def cluster_boot_p(values_num, clusters, n_draws=BOOT_DRAWS, seed=SEED):
    n = len(values_num)
    if n < 5:
        return None
    keys, cl_map = cluster_map(clusters)
    k = len(keys)
    if k < 5:
        return None
    c_sum = np.array([float(np.sum(np.asarray(values_num)[cl_map[g]])) for g in keys])
    c_n = np.array([float(len(cl_map[g])) for g in keys])
    rng = np.random.default_rng(seed)
    idx_mat = rng.integers(0, k, size=(n_draws, k))
    boot = c_sum[idx_mat].sum(axis=1) / c_n[idx_mat].sum(axis=1)
    effect = float(np.mean(values_num))
    sd = float(np.std(boot, ddof=1))
    if sd == 0.0:
        return 0.0 if effect != 0.0 else 1.0
    return float(math.erfc(abs(effect) / sd / math.sqrt(2.0)))


def holm(pvals, alpha=0.05):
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


def roi_metrics(y, ask, games, dates, p_model=None, p_alt=None):
    y = np.asarray(y, float)
    ask = np.asarray(ask, float)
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
        "games": len(set(map(str, games))),
        "dates": len(set(map(str, dates))),
        "hit": round(float(np.mean(y)), 6),
        "mean_ask": round(float(np.mean(ask)), 6),
        "roi_kalshi_ceil": round(float(np.sum(pnl_ceil) / np.sum(cost_ceil)), 6),
        "roi_kalshi_ceil_game_ci": cluster_boot_ci(pnl_ceil, cost_ceil, games),
        "roi_continuous": round(float(np.sum(pnl_cont) / np.sum(cost_cont)), 6),
        "mean_pnl_ceil": round(float(np.mean(pnl_ceil)), 6),
        "mean_pnl_cont": round(float(np.mean(pnl_cont)), 6),
    }
    if p_model is not None:
        p_model = np.asarray(p_model, float)
        out["mean_p_model"] = round(float(np.mean(p_model)), 6)
        out["brier_model"] = round(brier(y, p_model), 6)
        out["ll_model"] = round(log_loss(y, p_model), 6)
    if p_alt is not None:
        p_alt = np.asarray(p_alt, float)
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
            out["dLL_games_ci"] = cluster_boot_ci(dll, None, games)
    return out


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
            }
        else:
            res[f"K={K}"] = {"n_pseudo_tickets": 0}
    return res


def eval_fbq190_nba_cores(df: pd.DataFrame):
    nba = df[(df["sport"] == "nba") & (df["market"].isin(["player_points", "player_threes"]))
             & (df["player"] != "")].copy()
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


def main():
    raw = pd.read_csv(IN_DIR / "legs_dec29_qtl_residual_games_yes.csv")
    n_raw = int(len(raw))
    df = raw[raw["y"].notna()].copy()
    for c in ("ask", "model_p", "y", "line", "stat_value", "cal_p"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["ask", "model_p", "y", "cal_p"]).copy()
    df["game_id"] = df["game_id"].astype(str)
    df["date"] = df["date"].astype(str)
    df["side"] = df["side"].astype(str).str.lower()
    df["sport"] = df["sport"].astype(str).str.lower()
    df["market"] = df["market"].astype(str).str.lower()
    df["player"] = df["player"].fillna("").astype(str)
    df["source"] = df["model_source"].fillna("").astype(str).str.lower()
    df["y"] = df["y"].astype(int)
    df = df.sort_values("ticker").reset_index(drop=True)

    y_all = df["y"].to_numpy(float)
    ask_all = df["ask"].to_numpy(float)
    pm_all = df["model_p"].to_numpy(float)
    gid_all = df["game_id"].tolist()
    date_all = df["date"].tolist()

    # Look 1: GH-010 NCAAB zero-refit shadow (frozen prior-fit params, ask supplied)
    nca_mask = (df["sport"] == "ncaab").to_numpy()
    p_gh010 = np.full(len(df), np.nan)
    if nca_mask.any():
        p_gh010[nca_mask] = np.array([
            sf.gh010_ncaab_zero_refit_shadow(pm, market=mk, ask=ak)
            for pm, mk, ak in zip(df.loc[nca_mask, "model_p"], df.loc[nca_mask, "market"], df.loc[nca_mask, "ask"])
        ], float)
    df["p_gh010"] = p_gh010
    gh010_all = roi_metrics(
        df.loc[nca_mask, "y"].to_numpy(float), df.loc[nca_mask, "ask"].to_numpy(float),
        df.loc[nca_mask, "game_id"].tolist(), df.loc[nca_mask, "date"].tolist(),
        p_model=df.loc[nca_mask, "model_p"].to_numpy(float),
        p_alt=df.loc[nca_mask, "p_gh010"].to_numpy(float))
    gh010_all["_dBrier_p"] = cluster_boot_p(
        (df.loc[nca_mask, "y"].to_numpy(float) - df.loc[nca_mask, "p_gh010"].to_numpy(float)) ** 2
        - (df.loc[nca_mask, "y"].to_numpy(float) - df.loc[nca_mask, "model_p"].to_numpy(float)) ** 2,
        df.loc[nca_mask, "game_id"].tolist())
    gh010_all["brier_ask"] = round(brier(df.loc[nca_mask, "y"].to_numpy(float), df.loc[nca_mask, "ask"].to_numpy(float)), 6)
    gh010_all["ll_ask"] = round(log_loss(df.loc[nca_mask, "y"].to_numpy(float), df.loc[nca_mask, "ask"].to_numpy(float)), 6)
    gh010_res = {"all": gh010_all}
    nca_df = df[df["sport"] == "ncaab"]
    for mk, sub in nca_df.groupby("market"):
        gh010_res[f"market|{mk}"] = roi_metrics(
            sub["y"].to_numpy(float), sub["ask"].to_numpy(float),
            sub["game_id"].tolist(), sub["date"].tolist(),
            p_model=sub["model_p"].to_numpy(float), p_alt=sub["p_gh010"].to_numpy(float))

    # Look 2: FBQ-029 NBA static per-sport shadow calibration
    nba_mask = (df["sport"] == "nba").to_numpy()
    p_029 = np.full(len(df), np.nan)
    if nba_mask.any():
        p_029[nba_mask] = sf.fbq029_shadow_calibrate(
            df.loc[nba_mask, "model_p"].to_numpy(float), sport="nba", mode="joint")
    df["p_029"] = p_029
    fbq029_res = {}
    if nba_mask.any():
        m = roi_metrics(
            df.loc[nba_mask, "y"].to_numpy(float), df.loc[nba_mask, "ask"].to_numpy(float),
            df.loc[nba_mask, "game_id"].tolist(), df.loc[nba_mask, "date"].tolist(),
            p_model=df.loc[nba_mask, "model_p"].to_numpy(float),
            p_alt=df.loc[nba_mask, "p_029"].to_numpy(float))
        m["_dBrier_p"] = cluster_boot_p(
            (df.loc[nba_mask, "y"].to_numpy(float) - df.loc[nba_mask, "p_029"].to_numpy(float)) ** 2
            - (df.loc[nba_mask, "y"].to_numpy(float) - df.loc[nba_mask, "model_p"].to_numpy(float)) ** 2,
            df.loc[nba_mask, "game_id"].tolist())
        m["brier_ask"] = round(brier(df.loc[nba_mask, "y"].to_numpy(float), df.loc[nba_mask, "ask"].to_numpy(float)), 6)
        m["ll_ask"] = round(log_loss(df.loc[nba_mask, "y"].to_numpy(float), df.loc[nba_mask, "ask"].to_numpy(float)), 6)
        fbq029_res["nba"] = m
    for mk, sub in df[nba_mask].groupby("market"):
        fbq029_res[f"market|{mk}"] = roi_metrics(
            sub["y"].to_numpy(float), sub["ask"].to_numpy(float),
            sub["game_id"].tolist(), sub["date"].tolist(),
            p_model=sub["model_p"].to_numpy(float), p_alt=sub["p_029"].to_numpy(float))

    # Look 3: FBQ-188/202 prior-fit transfer 80-99% band (pooled + per sport)
    band80 = df[(df["model_p"] >= 0.80) & (df["model_p"] <= 0.99)].copy()
    fbq188_res = {}
    for sp in ("ncaab", "nba", "pooled"):
        sub = band80 if sp == "pooled" else band80[band80["sport"] == sp]
        if len(sub) == 0:
            continue
        p_pf = np.array([sf.fbq188_fbq202_priorfit_transfer_shadow(pm, sport=s, ask=ak)
                         for pm, s, ak in zip(sub["model_p"], sub["sport"], sub["ask"])], dtype=float)
        m = roi_metrics(sub["y"].to_numpy(float), sub["ask"].to_numpy(float),
                        sub["game_id"].tolist(), sub["date"].tolist(),
                        p_model=sub["model_p"].to_numpy(float), p_alt=p_pf)
        m["_dBrier_p"] = cluster_boot_p(
            (sub["y"].to_numpy(float) - p_pf) ** 2 - (sub["y"].to_numpy(float) - sub["model_p"].to_numpy(float)) ** 2,
            sub["game_id"].tolist())
        m["brier_ask"] = round(brier(sub["y"].to_numpy(float), sub["ask"].to_numpy(float)), 6)
        fbq188_res[sp] = m

    # FBQ-191 adverse-selection veto (pooled + per sport)
    fbq191_res = {}
    for sp in ("pooled", "ncaab", "nba"):
        sub = df if sp == "pooled" else df[df["sport"] == sp]
        if len(sub) == 0:
            continue
        v = sf.fbq191_adverse_selection_veto(sub["model_p"].to_numpy(float), sub["ask"].to_numpy(float), max_positive_gap=0.05)
        kept = sub[v["keep"]]
        vetoed = sub[v["vetoed"]]
        fbq191_res[sp] = {
            "n_total": int(len(sub)), "n_kept": int(len(kept)), "n_vetoed": int(len(vetoed)),
            "veto_rate": round(float(len(vetoed) / max(len(sub), 1)), 4),
            "kept": roi_metrics(kept["y"].to_numpy(float), kept["ask"].to_numpy(float),
                                kept["game_id"].tolist(), kept["date"].tolist(),
                                p_model=kept["model_p"].to_numpy(float)),
            "vetoed": roi_metrics(vetoed["y"].to_numpy(float), vetoed["ask"].to_numpy(float),
                                  vetoed["game_id"].tolist(), vetoed["date"].tolist(),
                                  p_model=vetoed["model_p"].to_numpy(float)),
        }

    # Registered looks + Holm
    look_names = [
        "gh010_ncaab_all_dBrier_vs_model",
        "fbq029_nba_all_dBrier_vs_model",
        "fbq188_pooled_p080_099_dBrier_vs_model",
    ]
    lk = [
        {"look": look_names[0], "n": int(gh010_res["all"]["n"]),
         "effect": gh010_res["all"].get("dBrier_vs_model"),
         "ci": gh010_res["all"].get("dBrier_game_ci"),
         "raw_p": gh010_res["all"].get("_dBrier_p")},
        {"look": look_names[1],
         "n": int(fbq029_res["nba"]["n"]) if "nba" in fbq029_res else 0,
         "effect": fbq029_res.get("nba", {}).get("dBrier_vs_model"),
         "ci": fbq029_res.get("nba", {}).get("dBrier_game_ci"),
         "raw_p": fbq029_res.get("nba", {}).get("_dBrier_p")},
        {"look": look_names[2],
         "n": int(fbq188_res["pooled"]["n"]) if "pooled" in fbq188_res else 0,
         "effect": fbq188_res.get("pooled", {}).get("dBrier_vs_model"),
         "ci": fbq188_res.get("pooled", {}).get("dBrier_game_ci"),
         "raw_p": fbq188_res.get("pooled", {}).get("_dBrier_p")},
    ]
    adj, rej = holm([x["raw_p"] for x in lk])
    for x, a in zip(lk, adj):
        x["holm_p"] = round(float(a), 6)
        x["confirmed_shadow_fix_winner"] = bool(
            x["effect"] is not None and x["ci"] is not None
            and x["effect"] < 0 and x["ci"][1] < 0 and a < 0.05
        )

    # Descriptive overall
    desc = {}
    for sp in ("ncaab", "nba", "pooled"):
        sub = df if sp == "pooled" else df[df["sport"] == sp]
        if len(sub):
            m = roi_metrics(sub["y"].to_numpy(float), sub["ask"].to_numpy(float),
                            sub["game_id"].tolist(), sub["date"].tolist(),
                            p_model=sub["model_p"].to_numpy(float))
            m["brier_ask"] = round(brier(sub["y"].to_numpy(float), sub["ask"].to_numpy(float)), 6)
            m["ll_ask"] = round(log_loss(sub["y"].to_numpy(float), sub["ask"].to_numpy(float)), 6)
            m["dBrier_model_minus_ask"] = round(m["brier_model"] - m["brier_ask"], 6)
            m["dLL_model_minus_ask"] = round(m["ll_model"] - m["ll_ask"], 6)
            m["dBrier_model_minus_ask_game_ci"] = cluster_boot_ci(
                (sub["y"].to_numpy(float) - sub["model_p"].to_numpy(float)) ** 2
                - (sub["y"].to_numpy(float) - sub["ask"].to_numpy(float)) ** 2,
                None, sub["game_id"].tolist())
            m["dBrier_model_minus_ask_raw_p"] = cluster_boot_p(
                (sub["y"].to_numpy(float) - sub["model_p"].to_numpy(float)) ** 2
                - (sub["y"].to_numpy(float) - sub["ask"].to_numpy(float)) ** 2,
                sub["game_id"].tolist())
            desc[sp] = m
    bands = {}
    for label, lo, hi in [("p<=0.50", 0.0, 0.50), ("0.50<p<=0.80", 0.50, 0.80),
                          ("0.80<p<=0.90", 0.80, 0.90), ("p>0.90", 0.90, 1.01)]:
        sub = df[(df["model_p"] > lo) & (df["model_p"] <= hi)]
        bands[label] = roi_metrics(sub["y"].to_numpy(float), sub["ask"].to_numpy(float),
                                   sub["game_id"].tolist(), sub["date"].tolist(),
                                   p_model=sub["model_p"].to_numpy(float))
    by_sm = {}
    for (sp, mk), sub in df.groupby(["sport", "market"]):
        m = roi_metrics(sub["y"].to_numpy(float), sub["ask"].to_numpy(float),
                        sub["game_id"].tolist(), sub["date"].tolist(),
                        p_model=sub["model_p"].to_numpy(float))
        m["brier_ask"] = round(brier(sub["y"].to_numpy(float), sub["ask"].to_numpy(float)), 6)
        m["dBrier_model_minus_ask"] = round(m["brier_model"] - m["brier_ask"], 6)
        by_sm[f"{sp}|{mk}"] = m
    by_tracker = {}
    for label, mask in (("in_tracker", df["in_tracker"] == True), ("not_tracker", df["in_tracker"] != True)):
        sub = df[mask]
        if len(sub):
            by_tracker[label] = roi_metrics(sub["y"].to_numpy(float), sub["ask"].to_numpy(float),
                                            sub["game_id"].tolist(), sub["date"].tolist(),
                                            p_model=sub["model_p"].to_numpy(float))

    summary = {
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sample_id": SAMPLE_ID,
        "zero_refit_on_dec2026": True,
        "bootstrap_draws": BOOT_DRAWS,
        "bootstrap_seed": SEED,
        "data_meta": {
            "dedup_candidates": n_raw,
            "settled_binary_legs": int(len(df)),
            "games": int(df["game_id"].nunique()),
            "games_by_sport": {sp: int(sub["game_id"].nunique()) for sp, sub in df.groupby("sport")},
            "dates": sorted(df["date"].unique().tolist()),
            "sport_counts": df["sport"].value_counts().to_dict(),
            "sport_market_counts": {f"{k[0]}|{k[1]}": int(v) for k, v in df.groupby(["sport", "market"]).size().items()},
            "source_counts": df["source"].value_counts().to_dict(),
            "side_counts": df["side"].value_counts().to_dict(),
            "ask_min": round(float(df["ask"].min()), 4), "ask_max": round(float(df["ask"].max()), 4),
            "model_p_min": round(float(df["model_p"].min()), 6),
            "model_p_max": round(float(df["model_p"].max()), 6),
            "y_ones": int(df["y"].sum()),
            "y_mean": round(float(df["y"].mean()), 6),
            "in_tracker": int((df["in_tracker"] == True).sum()),
            "not_tracker": int((df["in_tracker"] != True).sum()),
        },
        "registered_looks": lk,
        "overall": desc,
        "by_model_p_band": bands,
        "by_sport_market": by_sm,
        "by_tracker": by_tracker,
        "gh010_ncaab_real_ask": gh010_res,
        "fbq029_dec2026_real_ask": fbq029_res,
        "fbq188_fbq202_dec2026_real_ask": fbq188_res,
        "fbq191_dec2026_adverse_selection_veto": fbq191_res,
        "fbq048_dec2026_copula": eval_fbq048_copula(df),
        "fbq190_dec2026_nba_cores": eval_fbq190_nba_cores(df),
        "blocked": {
            "GH-008": "historical fit input fs_nba_base.parquet absent on disk (broken symlinks); no refit on current slice",
            "FBQ-197": "requires GH-008 va_width; blocked same as GH-008",
            "FBQ-092_FBQ-106_FBQ-107": "no prior-5 TOI/rest covariates in quote-log rows",
            "FBQ-112_FBQ-134": "no NPMLE meta-label features",
            "FBQ-128": "no player-game starter_pf/pct_min24 history",
            "FBQ-159": "0 NFL player-prop rows",
            "FBQ-196": "pregame-only quotes",
        },
        "registry_ids": sorted(sf.SHADOW_FIX_REGISTRY.keys()),
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "result.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"Wrote result.json {len(json.dumps(summary))} bytes; looks={[(x['look'], x['n'], x['effect'], x['ci'], x['raw_p'], x['holm_p']) for x in lk]}")


if __name__ == "__main__":
    main()
