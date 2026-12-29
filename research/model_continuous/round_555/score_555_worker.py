#!/usr/bin/env python3
"""Round 555 Agent37 worker: zero-refit real-ask shadow evaluation of
engine/shadow_fixes.py on the fresh never-scored settled quote-log residual
slice (Dec 18/19/21/22/23, 2026 PT NCAAB + NFL game lines; all prior scored
ticker sets excluded, YES side only, settled from cbb scoreboards + nfl_games).

Reads legs_dec18_19_21_22_23_qtl_ncaab_nfl_residual.csv from AGENT37_INPUT_DIR
(cwd), imports shadow_fixes.py from the same directory, writes result JSON to
AGENT37_OUTPUT_DIR. Runs off-box (CoS-108). No network.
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
SAMPLE_ID = "shadow_fixes_post_dec18_qtl_ncaab_nfl_residual_yes_2026"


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
            out["dLL_game_ci"] = cluster_boot_ci(dll, None, games)
    return out


def eval_nfl_game_lines(df):
    nfl = df[df["sport"] == "nfl"].copy()
    if len(nfl) == 0:
        return {"n": 0}
    out = {}
    for mk, sub in nfl.groupby("market"):
        y = sub["y"].to_numpy(float)
        ask = sub["ask"].to_numpy(float)
        pm = sub["model_p"].to_numpy(float)
        m = roi_metrics(y, ask, sub["game_id"].tolist(), sub["date"].tolist(), p_model=pm, p_alt=None)
        m["brier_ask"] = round(brier(y, ask), 6)
        m["ll_ask"] = round(log_loss(y, ask), 6)
        m["dBrier_model_minus_ask"] = round(brier(y, pm) - brier(y, ask), 6)
        m["dLL_model_minus_ask"] = round(log_loss(y, pm) - log_loss(y, ask), 6)
        m["_dBrier_p"] = cluster_boot_p((y - pm) ** 2 - (y - ask) ** 2, sub["game_id"].tolist())
        out[mk] = m
    return out


def main():
    raw_df = pd.read_csv(IN_DIR / "legs_dec18_19_21_22_23_qtl_ncaab_nfl_residual.csv")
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

    # GH-010 NCAAB zero-refit shadow (frozen prior-fit params, ask supplied)
    ncaab = df[df["sport"] == "ncaab"].copy()
    gh010_res = {}
    if len(ncaab):
        p_gh010 = np.array([sf.gh010_ncaab_zero_refit_shadow(pm, market=mk, ask=ak)
                            for pm, mk, ak in zip(ncaab["model_p"], ncaab["market"], ncaab["ask"])], float)
        ncaab["p_gh010"] = p_gh010
        gh010_res["all"] = roi_metrics(ncaab["y"].to_numpy(), ncaab["ask"].to_numpy(),
                                       ncaab["game_id"].tolist(), ncaab["date"].tolist(),
                                       p_model=ncaab["model_p"].to_numpy(), p_alt=p_gh010)
        gh010_res["all"]["_dBrier_p"] = cluster_boot_p(
            (ncaab["y"].to_numpy() - p_gh010) ** 2 - (ncaab["y"].to_numpy() - ncaab["model_p"].to_numpy()) ** 2,
            ncaab["game_id"].tolist())
        for label, lo in (("p>=0.80", 0.80), ("p>=0.90", 0.90), ("p<=0.50", 0.0)):
            if label == "p<=0.50":
                sub = ncaab[ncaab["model_p"] <= 0.50]
            else:
                sub = ncaab[ncaab["model_p"] >= lo]
            if len(sub):
                gh010_res[label] = roi_metrics(sub["y"].to_numpy(), sub["ask"].to_numpy(),
                                               sub["game_id"].tolist(), sub["date"].tolist(),
                                               p_model=sub["model_p"].to_numpy(), p_alt=sub["p_gh010"].to_numpy())
        for mk, sub in ncaab.groupby("market"):
            gh010_res[mk] = roi_metrics(sub["y"].to_numpy(), sub["ask"].to_numpy(),
                                        sub["game_id"].tolist(), sub["date"].tolist(),
                                        p_model=sub["model_p"].to_numpy(), p_alt=sub["p_gh010"].to_numpy())

    # FBQ-029 static per-sport shadow calibration
    fbq029_res = {}
    for sp in ("ncaab", "nfl"):
        sub = df[df["sport"] == sp]
        if len(sub) == 0:
            continue
        p_cal = sf.fbq029_shadow_calibrate(sub["model_p"].to_numpy(), sport=sp, mode="joint")
        fbq029_res[sp] = roi_metrics(sub["y"].to_numpy(), sub["ask"].to_numpy(),
                                     sub["game_id"].tolist(), sub["date"].tolist(),
                                     p_model=sub["model_p"].to_numpy(), p_alt=p_cal)
        fbq029_res[sp]["_dBrier_p"] = cluster_boot_p(
            (sub["y"].to_numpy() - p_cal) ** 2 - (sub["y"].to_numpy() - sub["model_p"].to_numpy()) ** 2,
            sub["game_id"].tolist())

    # FBQ-188/202 prior-fit transfer 80-99% band
    fbq188_res = {}
    band80 = df[(df["model_p"] >= 0.80) & (df["model_p"] <= 0.99)]
    for sp in ("ncaab", "nfl", "pooled"):
        sub = band80 if sp == "pooled" else band80[band80["sport"] == sp]
        if len(sub) == 0:
            continue
        p_pf = np.array([sf.fbq188_fbq202_priorfit_transfer_shadow(pm, sport=s, ask=ak)
                         for pm, s, ak in zip(sub["model_p"], sub["sport"], sub["ask"])], float)
        m = roi_metrics(sub["y"].to_numpy(), sub["ask"].to_numpy(),
                        sub["game_id"].tolist(), sub["date"].tolist(),
                        p_model=sub["model_p"].to_numpy(), p_alt=p_pf)
        m["_dBrier_p"] = cluster_boot_p(
            (sub["y"].to_numpy() - p_pf) ** 2 - (sub["y"].to_numpy() - sub["model_p"].to_numpy()) ** 2,
            sub["game_id"].tolist())
        fbq188_res[sp] = m

    # FBQ-191 descriptive
    fbq191_res = {}
    for sp in ("pooled", "ncaab", "nfl"):
        sub = df if sp == "pooled" else df[df["sport"] == sp]
        if len(sub) == 0:
            continue
        v = sf.fbq191_adverse_selection_veto(sub["model_p"].to_numpy(), sub["ask"].to_numpy(), max_positive_gap=0.05)
        kept = sub[v["keep"]]
        vetoed = sub[v["vetoed"]]
        fbq191_res[sp] = {
            "n_total": int(len(sub)), "n_kept": int(len(kept)), "n_vetoed": int(len(vetoed)),
            "veto_rate": round(float(len(vetoed) / max(len(sub), 1)), 4),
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
    lk = []
    m1 = gh010_res.get("all")
    lk.append({"look": look_names[0], "n": int(m1["n"]) if m1 else 0,
               "effect": m1.get("dBrier_vs_model") if m1 else None,
               "ci": m1.get("dBrier_game_ci") if m1 else None,
               "raw_p": m1.get("_dBrier_p") if m1 else None})
    m2 = fbq029_res.get("ncaab")
    lk.append({"look": look_names[1], "n": int(m2["n"]) if m2 else 0,
               "effect": m2.get("dBrier_vs_model") if m2 else None,
               "ci": m2.get("dBrier_game_ci") if m2 else None,
               "raw_p": m2.get("_dBrier_p") if m2 else None})
    m3 = fbq188_res.get("pooled")
    lk.append({"look": look_names[2], "n": int(m3["n"]) if m3 else 0,
               "effect": m3.get("dBrier_vs_model") if m3 else None,
               "ci": m3.get("dBrier_game_ci") if m3 else None,
               "raw_p": m3.get("_dBrier_p") if m3 else None})
    adj, rej = holm([x["raw_p"] for x in lk])
    for x, a in zip(lk, adj):
        x["holm_p"] = round(float(a), 6)

    # Descriptive
    desc = {}
    for sp in ("ncaab", "nfl", "pooled"):
        sub = df if sp == "pooled" else df[df["sport"] == sp]
        if len(sub):
            desc[sp] = roi_metrics(sub["y"].to_numpy(), sub["ask"].to_numpy(),
                                   sub["game_id"].tolist(), sub["date"].tolist(),
                                   p_model=sub["model_p"].to_numpy())
            desc[sp]["brier_ask"] = round(brier(sub["y"].to_numpy(), sub["ask"].to_numpy()), 6)
            desc[sp]["ll_ask"] = round(log_loss(sub["y"].to_numpy(), sub["ask"].to_numpy()), 6)
            desc[sp]["dBrier_model_minus_ask"] = round(
                brier(sub["y"].to_numpy(), sub["model_p"].to_numpy()) - brier(sub["y"].to_numpy(), sub["ask"].to_numpy()), 6)
            desc[sp]["dLL_model_minus_ask"] = round(
                log_loss(sub["y"].to_numpy(), sub["model_p"].to_numpy()) - log_loss(sub["y"].to_numpy(), sub["ask"].to_numpy()), 6)
    bands = {}
    for label, lo, hi in [("p<=0.50", 0.0, 0.50), ("0.50<p<=0.80", 0.50, 0.80),
                          ("0.80<p<=0.90", 0.80, 0.90), ("p>0.90", 0.90, 1.01)]:
        sub = df[(df["model_p"] > lo) & (df["model_p"] <= hi)]
        bands[label] = roi_metrics(sub["y"].to_numpy(), sub["ask"].to_numpy(),
                                   sub["game_id"].tolist(), sub["date"].tolist(),
                                   p_model=sub["model_p"].to_numpy())
    by_sm = {}
    for (sp, mk), sub in df.groupby(["sport", "market"]):
        by_sm[f"{sp}|{mk}"] = roi_metrics(sub["y"].to_numpy(), sub["ask"].to_numpy(),
                                          sub["game_id"].tolist(), sub["date"].tolist(),
                                          p_model=sub["model_p"].to_numpy())
    by_date = {}
    for dt, sub in df.groupby("date"):
        by_date[dt] = roi_metrics(sub["y"].to_numpy(), sub["ask"].to_numpy(),
                                  sub["game_id"].tolist(), sub["date"].tolist(),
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
            "games_by_sport": {sp: int(df[df["sport"] == sp]["game_id"].nunique()) for sp in sorted(df["sport"].unique())},
            "dates": sorted(df["date"].unique().tolist()),
            "sport_counts": df["sport"].value_counts().to_dict(),
            "sport_market_counts": {f"{k[0]}|{k[1]}": int(v) for k, v in df.groupby(["sport", "market"]).size().items()},
            "side_counts": df["side"].value_counts().to_dict(),
            "ask_min": round(float(df["ask"].min()), 4), "ask_max": round(float(df["ask"].max()), 4),
            "model_p_min": round(float(df["model_p"].min()), 6),
            "model_p_max": round(float(df["model_p"].max()), 6),
        },
        "registered_looks": lk,
        "overall": desc,
        "by_model_p_band": bands,
        "by_sport_market": by_sm,
        "by_date": by_date,
        "gh010_ncaab_real_ask": gh010_res,
        "fbq029_real_ask": fbq029_res,
        "fbq188_fbq202_real_ask": fbq188_res,
        "fbq191_adverse_selection_veto": fbq191_res,
        "nfl_game_lines_descriptive": eval_nfl_game_lines(df),
        "non_joinable_blockers": {
            "GH-008": "0 NBA rows in this cohort (NCAAB + NFL game lines only).",
            "GH-010": "first real-ask NCAAB score of the frozen GH-010 zero-refit shadow.",
            "FBQ-048": "not evaluated (requires >=K high-p legs on one date; NCAAB p>=0.90 n=5 total).",
            "FBQ-190": "0 NBA player-prop pairs in this cohort.",
            "FBQ-197": "0 NBA player-prop rows in this cohort.",
            "FBQ-092_FBQ-106_FBQ-107": "forward_tracker/log.jsonl lacks prior-5 TOI regime, time-in-regime, rest/b2b, and teammate-availability covariates.",
        },
        "registry_ids": sorted(sf.SHADOW_FIX_REGISTRY.keys()),
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / "result.json"
    out_path.write_text(json.dumps(summary, indent=2) + "\n")
    print(f"Wrote {out_path} ({out_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
