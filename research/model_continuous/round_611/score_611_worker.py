#!/usr/bin/env python3
"""Round 611 Agent37 worker: zero-refit real-ask shadow evaluation of
engine/shadow_fixes.py on the fresh never-scored 2026-12-27 PT late-graded
real-Kalshi slice (NHL 401893008-011 player points + NFL 401873154 JAX@DAL
game lines; YES side only; settled from completed ESPN finals).

Reads legs_dec27_qtl_late_games_yes.csv and shadow_fixes.py from AGENT37_INPUT_DIR
(cwd), writes result JSON + ledger rows to AGENT37_OUTPUT_DIR. Runs off-box
(CoS-108). No network.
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
IN_DIR = Path(os.environ.get("AGENT37_INPUT_DIR", str(HERE)))
OUT_DIR = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(HERE)))
sys.path.insert(0, str(IN_DIR))
sys.path.insert(0, str(HERE))
import shadow_fixes as sf  # noqa: E402

BOOT_DRAWS = 2000
SEED = 20261309
NBA_MARKET_MAP = {
    "player_assists": "ast",
    "player_rebounds": "reb",
    "player_points": "pts",
    "player_threes": "tpm",
}
SAMPLE_ID = "shadow_fixes_post_dec27_qtl_residual_late_games_yes_2026"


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
            out["dLL_game_ci"] = cluster_boot_ci(dll, None, games)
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


def main():
    raw = pd.read_csv(IN_DIR / "legs_dec27_qtl_late_games_yes.csv")
    n_raw = int(len(raw))
    df = raw.dropna(subset=["y", "ask", "model_p", "cal_p"]).copy()
    for c in ("ask", "model_p", "y", "line", "stat_value", "cal_p"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["ask", "model_p", "y", "cal_p"]).copy()
    df["game_id"] = df["game_id"].astype(str)
    df["date"] = df["date"].astype(str)
    df["side"] = df["side"].astype(str).str.lower()
    df["sport"] = df["sport"].astype(str).str.lower()
    df["market"] = df["market"].astype(str).str.lower()
    df["player"] = df["player"].fillna("").astype(str)
    df["y"] = df["y"].astype(int)
    df = df.sort_values("ticker").reset_index(drop=True)

    y_all = df["y"].to_numpy(float)
    ask_all = df["ask"].to_numpy(float)
    pm_all = df["model_p"].to_numpy(float)
    gid_all = df["game_id"].tolist()
    date_all = df["date"].tolist()

    # FBQ-029 per sport (mode=joint static Platt shadow)
    fbq029_res = {}
    for sp in ("nba", "nfl", "nhl"):
        sub = df[df["sport"] == sp]
        if len(sub) == 0:
            continue
        p_cal = sf.fbq029_shadow_calibrate(sub["model_p"].to_numpy(float), sport=sp, mode="joint")
        m = roi_metrics(sub["y"].to_numpy(float), sub["ask"].to_numpy(float),
                        sub["game_id"].tolist(), sub["date"].tolist(),
                        p_model=sub["model_p"].to_numpy(float), p_alt=p_cal)
        m["_dBrier_p"] = cluster_boot_p(
            (sub["y"].to_numpy(float) - p_cal) ** 2 - (sub["y"].to_numpy(float) - sub["model_p"].to_numpy(float)) ** 2,
            sub["game_id"].tolist())
        fbq029_res[sp] = m

    # FBQ-188 / 202 prior-fit transfer (pooled + per sport + 80-90 band)
    fbq188_res = {}
    band80 = df[(df["model_p"] >= 0.80) & (df["model_p"] <= 0.99)]
    for sp in ("nba", "nfl", "nhl", "pooled"):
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
        fbq188_res[sp] = m

    # FBQ-191 adverse-selection veto
    fbq191_res = {}
    for sp in ("pooled", "nba", "nfl", "nhl"):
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
        "fbq188_pooled_p080_099_dBrier_vs_model",
        "fbq029_nhl_all_dBrier_vs_model",
        "fbq029_nfl_all_dBrier_vs_model",
    ]
    lk = []
    m188 = fbq188_res.get("pooled")
    lk.append({"look": look_names[0], "n": int(m188["n"]) if m188 else 0,
               "effect": m188.get("dBrier_vs_model") if m188 else None,
               "ci": m188.get("dBrier_game_ci") if m188 else None,
               "raw_p": m188.get("_dBrier_p") if m188 else None})
    m029nhl = fbq029_res.get("nhl")
    lk.append({"look": look_names[1], "n": int(m029nhl["n"]) if m029nhl else 0,
               "effect": m029nhl.get("dBrier_vs_model") if m029nhl else None,
               "ci": m029nhl.get("dBrier_game_ci") if m029nhl else None,
               "raw_p": m029nhl.get("_dBrier_p") if m029nhl else None})
    m029nfl = fbq029_res.get("nfl")
    lk.append({"look": look_names[2], "n": int(m029nfl["n"]) if m029nfl else 0,
               "effect": m029nfl.get("dBrier_vs_model") if m029nfl else None,
               "ci": m029nfl.get("dBrier_game_ci") if m029nfl else None,
               "raw_p": m029nfl.get("_dBrier_p") if m029nfl else None})
    adj, rej = holm([x["raw_p"] for x in lk])
    for x, a in zip(lk, adj):
        x["holm_p"] = round(float(a), 6)
        ci = x.get("ci")
        shape = (x.get("effect") is not None and x["effect"] < 0 and ci is not None
                 and ci[1] < 0 and float(a) < 0.05)
        x["confirmed_shadow_fix_winner"] = bool(shape)

    # Descriptive
    desc = {}
    for sp in ("nba", "nfl", "nhl", "pooled"):
        sub = df if sp == "pooled" else df[df["sport"] == sp]
        if len(sub):
            m = roi_metrics(sub["y"].to_numpy(float), sub["ask"].to_numpy(float),
                            sub["game_id"].tolist(), sub["date"].tolist(),
                            p_model=sub["model_p"].to_numpy(float))
            m["brier_ask"] = round(brier(sub["y"].to_numpy(float), sub["ask"].to_numpy(float)), 6)
            m["ll_ask"] = round(log_loss(sub["y"].to_numpy(float), sub["ask"].to_numpy(float)), 6)
            m["dBrier_model_minus_ask"] = round(m["brier_model"] - m["brier_ask"], 6)
            m["dLL_model_minus_ask"] = round(m["ll_model"] - m["ll_ask"], 6)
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
        by_sm[f"{sp}|{mk}"] = roi_metrics(sub["y"].to_numpy(float), sub["ask"].to_numpy(float),
                                          sub["game_id"].tolist(), sub["date"].tolist(),
                                          p_model=sub["model_p"].to_numpy(float))
    by_tracker = {}
    for label, mask in (("in_tracker", df["in_tracker"] == True), ("not_tracker", df["in_tracker"] != True)):
        sub = df[mask]
        if len(sub):
            by_tracker[label] = roi_metrics(sub["y"].to_numpy(float), sub["ask"].to_numpy(float),
                                            sub["game_id"].tolist(), sub["date"].tolist(),
                                            p_model=sub["model_p"].to_numpy(float))

    ledger_rows = []
    for x in lk:
        ledger_rows.append({
            "sample_id": SAMPLE_ID,
            "round": "611",
            "variant": x["look"],
            "effect": x["effect"],
            "ci": x["ci"],
            "n": x["n"],
        })

    summary = {
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sample_id": SAMPLE_ID,
        "zero_refit_on_dec2026": True,
        "bootstrap_draws": BOOT_DRAWS,
        "bootstrap_seed": SEED,
        "exposed_n": int(len(df)),
        "prospective_n": 0,
        "held_out_oos": 0,
        "clock_snapshots": 0,
        "promotions": 0,
        "data_meta": {
            "dedup_candidates": n_raw,
            "settled_binary_legs": int(len(df)),
            "games": int(df["game_id"].nunique()),
            "dates": sorted(df["date"].unique().tolist()),
            "sport_counts": df["sport"].value_counts().to_dict(),
            "sport_market_counts": {f"{k[0]}|{k[1]}": int(v) for k, v in df.groupby(["sport", "market"]).size().items()},
            "side_counts": df["side"].value_counts().to_dict(),
            "y_ones": int(df["y"].sum()),
            "y_mean": round(float(df["y"].mean()), 6),
            "ask_min": round(float(df["ask"].min()), 4), "ask_max": round(float(df["ask"].max()), 4),
            "model_p_min": round(float(df["model_p"].min()), 4), "model_p_max": round(float(df["model_p"].max()), 4),
            "in_tracker": int((df["in_tracker"] == True).sum()),
            "not_tracker": int((df["in_tracker"] != True).sum()),
        },
        "registered_looks": lk,
        "overall": desc,
        "by_model_p_band": bands,
        "by_sport_market": by_sm,
        "by_tracker": by_tracker,
        "fbq029_dec2026_real_ask": fbq029_res,
        "fbq188_fbq202_dec2026_real_ask": fbq188_res,
        "fbq191_dec2026_adverse_selection_veto": fbq191_res,
        "fbq048_dec2026_copula": eval_fbq048_copula(df),
        "fbq190_dec2026_nba_cores": eval_fbq190_nba_cores(df),
        "gh010_dec2026_ncaab_real_ask": {"n": 0, "note": "0 NCAAB rows in this cohort"},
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
    (OUT_DIR / "ledger_rows_611.json").write_text(json.dumps(ledger_rows, indent=2) + "\n")
    print(f"Wrote result.json {len(json.dumps(summary))} bytes; looks={[(x['look'], x['n'], x['effect'], x['ci'], x['raw_p'], x['holm_p']) for x in lk]}")


if __name__ == "__main__":
    main()
