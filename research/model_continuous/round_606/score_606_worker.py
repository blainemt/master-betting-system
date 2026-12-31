#!/usr/bin/env python3
"""Round 606 Agent37 worker: zero-refit real-ask shadow evaluation of
engine/shadow_fixes.py on the fresh never-scored settled 2026-12-29 PT
NCAAB forward-tracker-log-only game-line slice (side yes/no;
settled from cbb scoreboard 20261229 completed events).

Reads legs_dec29_trackeronly_ncaab_gamelines.csv from AGENT37_INPUT_DIR
(cwd), imports shadow_fixes.py from the same directory, writes result JSON
to AGENT37_OUTPUT_DIR. Runs off-box (CoS-108). No network.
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
sys.path.insert(0, str(HERE))
import shadow_fixes as sf  # noqa: E402

IN_DIR = Path(os.environ.get("AGENT37_INPUT_DIR", str(HERE)))
OUT_DIR = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(HERE)))

BOOT_DRAWS = 2000
SEED = 20261308
SAMPLE_ID = "shadow_fixes_post_dec29_trackeronly_ncaab_gamelines_yes_2026"


def brier(y, p):
    return float(np.mean((y - p) ** 2))


def log_loss(y, p):
    pc = np.clip(p, 1e-6, 1.0 - 1e-6)
    return float(-np.mean(y * np.log(pc) + (1.0 - y) * np.log(1.0 - pc)))


def _clusters(clusters):
    cl_map = collections.defaultdict(list)
    for idx, c in enumerate(clusters):
        cl_map[str(c)].append(idx)
    return list(cl_map.keys()), cl_map


def cluster_boot_ci(values_num, values_den, clusters, n_draws=BOOT_DRAWS, seed=SEED):
    n = len(values_num)
    if n < 5:
        return None
    keys, cl_map = _clusters(clusters)
    k = len(keys)
    if k < 5:
        return None
    c_num = np.array([float(np.sum(values_num[cl_map[g]])) for g in keys])
    c_den = np.array([float(np.sum(values_den[cl_map[g]])) for g in keys]) if values_den is not None \
        else np.array([float(len(cl_map[g])) for g in keys])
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
    keys, cl_map = _clusters(clusters)
    k = len(keys)
    if k < 5:
        return None
    c_sum = np.array([float(np.sum(values_num[cl_map[g]])) for g in keys])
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
            out["dLL_games_ci"] = cluster_boot_ci(dll, None, games)
    return out


def main():
    raw_df = pd.read_csv(IN_DIR / "legs_dec29_trackeronly_ncaab_gamelines.csv")
    n_raw = int(len(raw_df))
    df = raw_df[raw_df["matched"] == 1].copy()
    for c in ("ask", "model_p", "y", "line", "stat_value", "cal_p"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["ask", "model_p", "y", "cal_p"]).copy()
    df["game_id"] = df["game_id"].astype(str)
    df["date"] = df["date"].astype(str)
    df["side"] = df["side"].astype(str).str.lower()
    df["sport"] = df["sport"].astype(str).str.lower()
    df["market"] = df["market"].astype(str).str.lower()
    if "source" in df.columns:
        df["source"] = df["source"].astype(str).str.lower()
    df = df.sort_values("ticker").reset_index(drop=True)

    y_all = df["y"].to_numpy(float)
    ask_all = df["ask"].to_numpy(float)
    pm_all = df["model_p"].to_numpy(float)
    gid_all = df["game_id"].tolist()
    date_all = df["date"].tolist()

    # Look 1: GH-010 NCAAB zero-refit shadow (frozen prior-fit params, ask supplied)
    p_gh010 = np.array([sf.gh010_ncaab_zero_refit_shadow(pm, market=mk, ask=ak)
                        for pm, mk, ak in zip(pm_all, df["market"], ask_all)], float)
    df["p_gh010"] = p_gh010
    gh010_all = roi_metrics(y_all, ask_all, gid_all, date_all, p_model=pm_all, p_alt=p_gh010)
    gh010_all["_dBrier_p"] = cluster_boot_p((y_all - p_gh010) ** 2 - (y_all - pm_all) ** 2, gid_all)
    gh010_all["brier_ask"] = round(brier(y_all, ask_all), 6)
    gh010_all["ll_ask"] = round(log_loss(y_all, ask_all), 6)
    gh010_res = {"all": gh010_all}
    for label, mask in (
        ("p<=0.50", df["model_p"] <= 0.50),
        ("p>=0.80", df["model_p"] >= 0.80),
        ("p>=0.90", df["model_p"] >= 0.90),
    ):
        sub = df[mask]
        if len(sub):
            gh010_res[label] = roi_metrics(sub["y"].to_numpy(), sub["ask"].to_numpy(),
                                           sub["game_id"].tolist(), sub["date"].tolist(),
                                           p_model=sub["model_p"].to_numpy(), p_alt=sub["p_gh010"].to_numpy())
            gh010_res[label]["_dBrier_p"] = cluster_boot_p(
                (sub["y"].to_numpy() - sub["p_gh010"].to_numpy()) ** 2
                - (sub["y"].to_numpy() - sub["model_p"].to_numpy()) ** 2, sub["game_id"].tolist())
    for mk, sub in df.groupby("market"):
        gh010_res[mk] = roi_metrics(sub["y"].to_numpy(), sub["ask"].to_numpy(),
                                    sub["game_id"].tolist(), sub["date"].tolist(),
                                    p_model=sub["model_p"].to_numpy(), p_alt=sub["p_gh010"].to_numpy())
        gh010_res[mk]["_dBrier_p"] = cluster_boot_p(
            (sub["y"].to_numpy() - sub["p_gh010"].to_numpy()) ** 2
            - (sub["y"].to_numpy() - sub["model_p"].to_numpy()) ** 2, sub["game_id"].tolist())
    for sv, sub in df.groupby("source"):
        gh010_res[f"source|{sv}"] = roi_metrics(
            sub["y"].to_numpy(), sub["ask"].to_numpy(),
            sub["game_id"].tolist(), sub["date"].tolist(),
            p_model=sub["model_p"].to_numpy(), p_alt=sub["p_gh010"].to_numpy())
        gh010_res[f"source|{sv}"]["_dBrier_p"] = cluster_boot_p(
            (sub["y"].to_numpy() - sub["p_gh010"].to_numpy()) ** 2
            - (sub["y"].to_numpy() - sub["model_p"].to_numpy()) ** 2, sub["game_id"].tolist())

    # Look 2: FBQ-029 NCAAB static per-sport shadow calibration
    p_029 = sf.fbq029_shadow_calibrate(pm_all, sport="ncaab", mode="joint")
    df["p_029"] = p_029
    fbq029_res = {"ncaab": roi_metrics(y_all, ask_all, gid_all, date_all, p_model=pm_all, p_alt=p_029)}
    fbq029_res["ncaab"]["_dBrier_p"] = cluster_boot_p((y_all - p_029) ** 2 - (y_all - pm_all) ** 2, gid_all)
    fbq029_res["ncaab"]["brier_ask"] = round(brier(y_all, ask_all), 6)
    fbq029_res["ncaab"]["ll_ask"] = round(log_loss(y_all, ask_all), 6)
    for sv, sub in df.groupby("source"):
        fbq029_res[f"source|{sv}"] = roi_metrics(
            sub["y"].to_numpy(), sub["ask"].to_numpy(),
            sub["game_id"].tolist(), sub["date"].tolist(),
            p_model=sub["model_p"].to_numpy(), p_alt=sub["p_029"].to_numpy())

    # Look 3: FBQ-188/202 prior-fit transfer 80-99% band
    band80 = df[(df["model_p"] >= 0.80) & (df["model_p"] <= 0.99)].copy()
    fbq188_res = {}
    if len(band80):
        p_pf = np.array([sf.fbq188_fbq202_priorfit_transfer_shadow(pm, sport="ncaab", ask=ak)
                         for pm, ak in zip(band80["model_p"], band80["ask"])], float)
        band80["p_pf"] = p_pf
        m = roi_metrics(band80["y"].to_numpy(), band80["ask"].to_numpy(),
                        band80["game_id"].tolist(), band80["date"].tolist(),
                        p_model=band80["model_p"].to_numpy(), p_alt=p_pf)
        m["_dBrier_p"] = cluster_boot_p(
            (band80["y"].to_numpy() - p_pf) ** 2 - (band80["y"].to_numpy() - band80["model_p"].to_numpy()) ** 2,
            band80["game_id"].tolist())
        fbq188_res["pooled"] = m
        for mk, sub in band80.groupby("market"):
            fbq188_res[mk] = roi_metrics(sub["y"].to_numpy(), sub["ask"].to_numpy(),
                                         sub["game_id"].tolist(), sub["date"].tolist(),
                                         p_model=sub["model_p"].to_numpy(), p_alt=sub["p_pf"].to_numpy())
        for sv, sub in band80.groupby("source"):
            fbq188_res[f"source|{sv}"] = roi_metrics(
                sub["y"].to_numpy(), sub["ask"].to_numpy(),
                sub["game_id"].tolist(), sub["date"].tolist(),
                p_model=sub["model_p"].to_numpy(), p_alt=sub["p_pf"].to_numpy())

    # FBQ-191 descriptive
    v = sf.fbq191_adverse_selection_veto(pm_all, ask_all, max_positive_gap=0.05)
    kept = df[v["keep"]]
    vetoed = df[v["vetoed"]]
    fbq191_res = {
        "n_total": int(len(df)), "n_kept": int(len(kept)), "n_vetoed": int(len(vetoed)),
        "veto_rate": round(float(len(vetoed) / max(len(df), 1)), 4),
        "kept": roi_metrics(kept["y"].to_numpy(), kept["ask"].to_numpy(),
                            kept["game_id"].tolist(), kept["date"].tolist(),
                            p_model=kept["model_p"].to_numpy()),
        "vetoed": roi_metrics(vetoed["y"].to_numpy(), vetoed["ask"].to_numpy(),
                              vetoed["game_id"].tolist(), vetoed["date"].tolist(),
                              p_model=vetoed["model_p"].to_numpy()),
    }

    # Registered looks + Holm
    look_names = [
        "gh010_ncaab_all_dBrier_vs_model",
        "fbq029_ncaab_all_dBrier_vs_model",
        "fbq188_pooled_p080_099_dBrier_vs_model",
    ]
    lk = [
        {"look": look_names[0], "n": int(gh010_res["all"]["n"]),
         "effect": gh010_res["all"].get("dBrier_vs_model"),
         "ci": gh010_res["all"].get("dBrier_game_ci"),
         "raw_p": gh010_res["all"].get("_dBrier_p")},
        {"look": look_names[1], "n": int(fbq029_res["ncaab"]["n"]),
         "effect": fbq029_res["ncaab"].get("dBrier_vs_model"),
         "ci": fbq029_res["ncaab"].get("dBrier_game_ci"),
         "raw_p": fbq029_res["ncaab"].get("_dBrier_p")},
        {"look": look_names[2], "n": int(fbq188_res["pooled"]["n"]) if "pooled" in fbq188_res else 0,
         "effect": fbq188_res["pooled"].get("dBrier_vs_model") if "pooled" in fbq188_res else None,
         "ci": fbq188_res["pooled"].get("dBrier_game_ci") if "pooled" in fbq188_res else None,
         "raw_p": fbq188_res["pooled"].get("_dBrier_p") if "pooled" in fbq188_res else None},
    ]
    adj, rej = holm([x["raw_p"] for x in lk])
    for x, a in zip(lk, adj):
        x["holm_p"] = round(float(a), 6)
        x["confirmed_shadow_fix_winner"] = bool(
            x["effect"] is not None and x["ci"] is not None
            and x["effect"] < 0 and x["ci"][1] < 0 and a < 0.05
        )

    desc = {}
    for sp in ("ncaab", "pooled"):
        sub = df
        desc[sp] = roi_metrics(sub["y"].to_numpy(), sub["ask"].to_numpy(),
                               sub["game_id"].tolist(), sub["date"].tolist(),
                               p_model=sub["model_p"].to_numpy())
        desc[sp]["brier_ask"] = round(brier(sub["y"].to_numpy(), sub["ask"].to_numpy()), 6)
        desc[sp]["ll_ask"] = round(log_loss(sub["y"].to_numpy(), sub["ask"].to_numpy()), 6)
        desc[sp]["dBrier_model_minus_ask"] = round(
            brier(sub["y"].to_numpy(), sub["model_p"].to_numpy()) - brier(sub["y"].to_numpy(), sub["ask"].to_numpy()), 6)
        desc[sp]["dLL_model_minus_ask"] = round(
            log_loss(sub["y"].to_numpy(), sub["model_p"].to_numpy()) - log_loss(sub["y"].to_numpy(), sub["ask"].to_numpy()), 6)
        desc[sp]["dBrier_model_minus_ask_game_ci"] = cluster_boot_ci(
            (sub["y"].to_numpy() - sub["model_p"].to_numpy()) ** 2 - (sub["y"].to_numpy() - sub["ask"].to_numpy()) ** 2,
            None, sub["game_id"].tolist())
        desc[sp]["dBrier_model_minus_ask_raw_p"] = cluster_boot_p(
            (sub["y"].to_numpy() - sub["model_p"].to_numpy()) ** 2 - (sub["y"].to_numpy() - sub["ask"].to_numpy()) ** 2,
            sub["game_id"].tolist())
    bands = {}
    for label, lo, hi in [("p<=0.50", 0.0, 0.50), ("0.50<p<=0.80", 0.50, 0.80),
                          ("0.80<p<=0.90", 0.80, 0.90), ("p>0.90", 0.90, 1.01)]:
        sub = df[(df["model_p"] > lo) & (df["model_p"] <= hi)]
        bands[label] = roi_metrics(sub["y"].to_numpy(), sub["ask"].to_numpy(),
                                   sub["game_id"].tolist(), sub["date"].tolist(),
                                   p_model=sub["model_p"].to_numpy())
    by_market = {}
    for mk, sub in df.groupby("market"):
        by_market[f"ncaab|{mk}"] = roi_metrics(sub["y"].to_numpy(), sub["ask"].to_numpy(),
                                               sub["game_id"].tolist(), sub["date"].tolist(),
                                               p_model=sub["model_p"].to_numpy())
        by_market[f"ncaab|{mk}"]["brier_ask"] = round(brier(sub["y"].to_numpy(), sub["ask"].to_numpy()), 6)
        by_market[f"ncaab|{mk}"]["dBrier_model_minus_ask"] = round(
            brier(sub["y"].to_numpy(), sub["model_p"].to_numpy()) - brier(sub["y"].to_numpy(), sub["ask"].to_numpy()), 6)
    by_date = {}
    for dt, sub in df.groupby("date"):
        by_date[dt] = roi_metrics(sub["y"].to_numpy(), sub["ask"].to_numpy(),
                                  sub["game_id"].tolist(), sub["date"].tolist(),
                                  p_model=sub["model_p"].to_numpy())
    by_source = {}
    if "source" in df.columns:
        for sv, sub in df.groupby("source"):
            m = roi_metrics(sub["y"].to_numpy(), sub["ask"].to_numpy(),
                            sub["game_id"].tolist(), sub["date"].tolist(),
                            p_model=sub["model_p"].to_numpy())
            m["brier_ask"] = round(brier(sub["y"].to_numpy(), sub["ask"].to_numpy()), 6)
            m["dBrier_model_minus_ask"] = round(
                brier(sub["y"].to_numpy(), sub["model_p"].to_numpy())
                - brier(sub["y"].to_numpy(), sub["ask"].to_numpy()), 6)
            by_source[str(sv)] = m

    summary = {
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sample_id": SAMPLE_ID,
        "zero_refit_on_dec2026": True,
        "source_kind": "tracker_log_only",
        "bootstrap_draws": BOOT_DRAWS,
        "bootstrap_seed": SEED,
        "data_meta": {
            "dedup_legs": n_raw,
            "settled_binary_legs": int(len(df)),
            "games": int(df["game_id"].nunique()),
            "games_by_sport": {"ncaab": int(df["game_id"].nunique())},
            "dates": sorted(df["date"].unique().tolist()),
            "sport_counts": df["sport"].value_counts().to_dict(),
            "sport_market_counts": {f"{k[0]}|{k[1]}": int(v) for k, v in df.groupby(["sport", "market"]).size().items()},
            "source_counts": df["source"].value_counts().to_dict() if "source" in df.columns else {},
            "side_counts": df["side"].value_counts().to_dict(),
            "ask_min": round(float(df["ask"].min()), 4), "ask_max": round(float(df["ask"].max()), 4),
            "model_p_min": round(float(df["model_p"].min()), 6),
            "model_p_max": round(float(df["model_p"].max()), 6),
            "y_ones": int(df["y"].sum()),
            "y_mean": round(float(df["y"].mean()), 6),
        },
        "registered_looks": lk,
        "overall": desc,
        "by_model_p_band": bands,
        "by_sport_market": by_market,
        "by_date": by_date,
        "by_source": by_source,
        "gh010_ncaab_real_ask": gh010_res,
        "fbq029_real_ask": fbq029_res,
        "fbq188_fbq202_real_ask": fbq188_res,
        "fbq191_adverse_selection_veto": fbq191_res,
        "non_joinable_blockers": {
            "GH-008": "0 NBA rows in this cohort (NCAAB game lines only).",
            "FBQ-048": "not evaluated (requires >=K high-p legs on one date); NCAAB p>=0.90 n small.",
            "FBQ-190": "0 NBA player-prop pairs in this cohort.",
            "FBQ-197": "0 NBA player-prop rows in this cohort.",
            "FBQ-092_FBQ-106_FBQ-107": "no TOI/rest/teammate-availability covariates.",
        },
        "registry_ids": sorted(sf.SHADOW_FIX_REGISTRY.keys()),
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / "result.json"
    out_path.write_text(json.dumps(summary, indent=2) + "\n")
    print(f"Wrote {out_path} ({out_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
