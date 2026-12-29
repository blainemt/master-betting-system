#!/usr/bin/env python3
"""Round 532: zero-refit real-ask shadow evaluation on the Dec 25, 2026 PT settled slice (fresh post-Dec-23 increment).

Exact copy of scripts/score_shadow_fixes_real_ask.py (MR-60) and round_510/score_shadow_post_dec18.py with the date filter set to exactly tip PT date 2026-12-25. Same frozen rules, same metrics, zero refit on Dec 2026.

STRICTLY READ-ONLY on forward_tracker logs/results and fs_nba_base.parquet.
Writes compact JSON summary to:
  research/model_continuous/round_532/shadow_fixes_post_dec25_result.json
"""
from __future__ import annotations

import collections
import json
import math
import pathlib
import sys
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

ROOT = pathlib.Path("/workspace/master-betting")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine import shadow_fixes as sf

LOG_PATH = ROOT / "research/forward_tracker/log.jsonl"
RES_PATH = ROOT / "research/forward_tracker/results.jsonl"
NBA_BASE_PATH = ROOT / "research/freebuff_runs/fs_nba_base.parquet"
OUT_PATH = ROOT / "research/model_continuous/round_532/shadow_fixes_post_dec25_result.json"
MIN_DATE = "2026-12-25"
MAX_DATE = "2026-12-25"

BOOT_DRAWS = 2000
SEED = 20261222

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


def cluster_boot_ci(
    values_num: np.ndarray,
    values_den: Optional[np.ndarray],
    clusters: Sequence[str],
    n_draws: int = BOOT_DRAWS,
    seed: int = SEED,
) -> Optional[List[float]]:
    """2000-draw clustered bootstrap 95% CI for ratio sum(num)/sum(den) or mean(num)."""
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


def roi_metrics(
    y: np.ndarray,
    ask: np.ndarray,
    games: Sequence[str],
    dates: Sequence[str],
    p_model: Optional[np.ndarray] = None,
    p_alt: Optional[np.ndarray] = None,
) -> Dict[str, Any]:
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

    roi_ceil = float(np.sum(pnl_ceil) / np.sum(cost_ceil))
    roi_cont = float(np.sum(pnl_cont) / np.sum(cost_cont))
    hit_minus_ask_fee_cont = float(np.mean(pnl_cont))
    hit_minus_ask_fee_ceil = float(np.mean(pnl_ceil))

    out: Dict[str, Any] = {
        "n": n,
        "games": n_games,
        "dates": n_dates,
        "hit": round(float(np.mean(y)), 6),
        "mean_ask": round(float(np.mean(ask)), 6),
        "roi_kalshi_ceil": round(roi_ceil, 6),
        "roi_kalshi_ceil_game_ci": cluster_boot_ci(pnl_ceil, cost_ceil, games),
        "roi_kalshi_ceil_date_ci": cluster_boot_ci(pnl_ceil, cost_ceil, dates),
        "roi_continuous": round(roi_cont, 6),
        "roi_continuous_game_ci": cluster_boot_ci(pnl_cont, cost_cont, games),
        "roi_continuous_date_ci": cluster_boot_ci(pnl_cont, cost_cont, dates),
        "mean_pnl_ceil": round(hit_minus_ask_fee_ceil, 6),
        "mean_pnl_cont": round(hit_minus_ask_fee_cont, 6),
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
            out["dBrier_date_ci"] = cluster_boot_ci(db, None, dates)
            pc1 = np.clip(p_alt, 1e-6, 1.0 - 1e-6)
            pc0 = np.clip(p_model, 1e-6, 1.0 - 1e-6)
            dll = -(y * np.log(pc1) + (1.0 - y) * np.log(1.0 - pc1)) + (y * np.log(pc0) + (1.0 - y) * np.log(1.0 - pc0))
            out["dLL_vs_model"] = round(float(np.mean(dll)), 6)
            out["dLL_game_ci"] = cluster_boot_ci(dll, None, games)
            out["dLL_date_ci"] = cluster_boot_ci(dll, None, dates)
    return out


def load_dec2026_real_asks() -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Load forward_tracker log + results READ-ONLY, skipping corrupt lines cleanly."""
    results: Dict[str, str] = {}
    res_bad = 0
    with RES_PATH.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                res_bad += 1
                continue
            if r.get("result") in ("yes", "no") and r.get("ticker"):
                results[r["ticker"]] = r["result"]

    # Last pre-tip snapshot per (ticker, side), excluding Dec 2 seed imports
    latest: Dict[Tuple[str, str], Dict[str, Any]] = {}
    log_bad = 0
    log_total = 0
    skipped_seed = 0
    skipped_posttip = 0

    with LOG_PATH.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                log_bad += 1
                continue
            log_total += 1
            src = str(r.get("src") or "")
            if src.startswith("import"):
                skipped_seed += 1
                continue
            t = r.get("ticker")
            if not t or t not in results:
                continue
            side = str(r.get("side") or "").lower()
            if side not in ("yes", "no"):
                continue
            ask = r.get("ask")
            mp = r.get("model_p")
            if ask is None or mp is None:
                continue
            try:
                ask_f = float(ask)
                mp_f = float(mp)
            except Exception:
                continue
            if not (0.0 < ask_f < 1.0 and 0.0 < mp_f < 1.0):
                continue

            logged_at = str(r.get("logged_at") or "")
            tip = str(r.get("tip") or "")
            if tip and logged_at and logged_at > tip:
                skipped_posttip += 1
                continue

            key = (t, side)
            prev = latest.get(key)
            if prev is None or logged_at >= str(prev.get("logged_at") or ""):
                latest[key] = r

    rows = []
    for (t, side), r in latest.items():
        res_val = results[t]
        y = 1.0 if res_val == side else 0.0
        cal_p = r.get("cal_p")
        cal_p_f = float(cal_p) if cal_p is not None and 0.0 < float(cal_p) < 1.0 else float(r["model_p"])
        date_str = str(r.get("tip") or r.get("logged_at") or "")[:10]
        if not (MIN_DATE <= date_str <= MAX_DATE):
            continue
        rows.append(
            {
                "ticker": t,
                "side": side,
                "sport": str(r.get("sport") or "").lower(),
                "market": str(r.get("market") or "").lower(),
                "player": str(r.get("player") or ""),
                "team": str(r.get("team") or ""),
                "game_id": str(r.get("game_id") or r.get("event") or t),
                "date": date_str,
                "threshold": r.get("threshold"),
                "ask": float(r["ask"]),
                "bid": float(r["bid"]) if r.get("bid") is not None else np.nan,
                "model_p": float(r["model_p"]),
                "cal_p": cal_p_f,
                "y": y,
                "logged_at": str(r.get("logged_at") or ""),
            }
        )

    df = pd.DataFrame(rows)
    meta = {
        "results_valid_yes_no": len(results),
        "results_bad_lines_skipped": res_bad,
        "log_total_lines": log_total,
        "log_bad_lines_skipped": log_bad,
        "skipped_seed_import_rows": skipped_seed,
        "skipped_posttip_rows": skipped_posttip,
        "unique_dedup_pretip_legs": int(len(df)),
        "date_min": str(df["date"].min()) if len(df) else None,
        "date_max": str(df["date"].max()) if len(df) else None,
        "sport_counts": df["sport"].value_counts().to_dict() if len(df) else {},
        "min_date_filter": MIN_DATE,
        "max_date_filter": MAX_DATE,
        "note": "post-Dec-23 slice: tip PT date == 2026-12-25; zero overlap with MR-60 Dec 3-18 panel, round 510 Dec 19-22 panel and round 521 Dec 23 panel",
    }
    return df, meta


def fit_gh008_historical() -> Tuple[sf.GH008ShadowGate, Dict[str, Any]]:
    """Fit GH-008 strictly on pre-2026-27 fs_nba_base.parquet (2023-24..2025-26). Zero Dec 2026 refit."""
    base = pd.read_parquet(NBA_BASE_PATH)
    parts = []
    for k in range(1, 7):
        parts.append(
            pd.DataFrame(
                {
                    "date": base["date_et"].astype(str).str[:10].values,
                    "stat": base["stat"].astype(str).values,
                    "p_model": base[f"prior_hit_yes_{k}"].astype(float).values,
                    "hit": base[f"hit_yes_{k}"].astype(float).values,
                }
            )
        )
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


def eval_gh008_real_ask(df: pd.DataFrame, gate: sf.GH008ShadowGate) -> Dict[str, Any]:
    nba = df[(df["sport"] == "nba") & (df["market"].isin(NBA_MARKET_MAP.keys()))].copy()
    nba["stat"] = nba["market"].map(NBA_MARKET_MAP)

    out: Dict[str, Any] = {"by_stat_band": {}, "ast_reb_pooled": {}}

    # Score each stat with zero-refit GH-008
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
        return {"error": "no joinable NBA player prop rows"}

    band_defs = [
        ("p_0.95_1.00", 0.95, 1.01),
        ("p_0.90_0.95", 0.90, 0.95),
        ("overall", 0.0, 1.01),
    ]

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
                "all": roi_metrics(
                    sub["y"].to_numpy(), sub["ask"].to_numpy(),
                    sub["game_id"].tolist(), sub["date"].tolist(),
                    p_model=sub["model_p"].to_numpy(), p_alt=sub["p_va"].to_numpy(),
                ),
                "mean_p_low": round(float(sub["p_low"].mean()), 6),
                "gated_ceil": roi_metrics(
                    g_ceil["y"].to_numpy(), g_ceil["ask"].to_numpy(),
                    g_ceil["game_id"].tolist(), g_ceil["date"].tolist(),
                    p_model=g_ceil["model_p"].to_numpy(), p_alt=g_ceil["p_va"].to_numpy(),
                ),
                "gated_cont": roi_metrics(
                    g_cont["y"].to_numpy(), g_cont["ask"].to_numpy(),
                    g_cont["game_id"].tolist(), g_cont["date"].tolist(),
                    p_model=g_cont["model_p"].to_numpy(), p_alt=g_cont["p_va"].to_numpy(),
                ),
            }

    # Pooled ast+reb headline
    ar = scored[scored["stat"].isin(["ast", "reb"])]
    for bname, lo, hi in band_defs:
        sub = ar[(ar["model_p"] >= lo) & (ar["model_p"] < hi)]
        g_ceil = sub[sub["accept_ceil"]]
        g_cont = sub[sub["accept_cont"]]
        out["ast_reb_pooled"][bname] = {
            "all": roi_metrics(
                sub["y"].to_numpy(), sub["ask"].to_numpy(),
                sub["game_id"].tolist(), sub["date"].tolist(),
                p_model=sub["model_p"].to_numpy(), p_alt=sub["p_va"].to_numpy(),
            ),
            "gated_ceil": roi_metrics(
                g_ceil["y"].to_numpy(), g_ceil["ask"].to_numpy(),
                g_ceil["game_id"].tolist(), g_ceil["date"].tolist(),
                p_model=g_ceil["model_p"].to_numpy(), p_alt=g_ceil["p_va"].to_numpy(),
            ),
            "gated_cont": roi_metrics(
                g_cont["y"].to_numpy(), g_cont["ask"].to_numpy(),
                g_cont["game_id"].tolist(), g_cont["date"].tolist(),
                p_model=g_cont["model_p"].to_numpy(), p_alt=g_cont["p_va"].to_numpy(),
            ),
        }

    # Also store va_width for FBQ-197
    return out, scored


def eval_fbq048_copula(df: pd.DataFrame) -> Dict[str, Any]:
    """Evaluate FBQ-048 date-latent copula vs independence on Dec 2026 same-date multi-game 90%+ pseudo-tickets."""
    rng = np.random.default_rng(SEED)
    tail = df[df["model_p"] >= 0.90].copy()
    res = {}
    for K in (5, 10):
        p_ind_list, p_cop_list, y_tkt_list = [], [], []
        n_dates_used = 0
        for dt, grp in tail.groupby("date"):
            # Pick at most one leg per game_id for cross-game tickets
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
            ya = np.array(y_tkt_list)
            pi = np.array(p_ind_list)
            pc = np.array(p_cop_list)
            res[f"K={K}"] = {
                "n_pseudo_tickets": len(ya),
                "n_dates": n_dates_used,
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


def eval_fbq190_nba_cores(df: pd.DataFrame) -> Dict[str, Any]:
    """Evaluate FBQ-190 NBA same-player pts+tpm OO/UU correlated cores on Dec 2026 real asks."""
    nba = df[(df["sport"] == "nba") & (df["market"].isin(["player_points", "player_threes"])) & (df["player"] != "")].copy()
    # Match same (game_id, player, side) with closest-to-50/50 main line per market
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
        pairs.append(
            {
                "pattern": pat,
                "game_id": gid,
                "date": r_pts["date"],
                "y_joint": 1.0 if (r_pts["y"] == 1.0 and r_tpm["y"] == 1.0) else 0.0,
                "p_ind_ask": float(r_pts["ask"] * r_tpm["ask"]),
                "p_joint_fbq190": float(joint_info["p_joint"]),
            }
        )
    if not pairs:
        return {"n_pairs": 0, "note": "No matched NBA same-player pts+tpm pairs found"}
    pdf = pd.DataFrame(pairs)
    out = {}
    for pat, grp in pdf.groupby("pattern"):
        emp_hit = float(grp["y_joint"].mean())
        ind_p = float(grp["p_ind_ask"].mean())
        out[pat] = {
            "n_pairs": int(len(grp)),
            "games": int(grp["game_id"].nunique()),
            "dates": int(grp["date"].nunique()),
            "empirical_joint_hit": round(emp_hit, 6),
            "mean_ind_ask_prod": round(ind_p, 6),
            "empirical_lift_vs_ind": round(emp_hit / max(ind_p, 1e-9), 4),
            "mean_fbq190_p_joint": round(float(grp["p_joint_fbq190"].mean()), 6),
            "brier_ind": round(brier(grp["y_joint"].to_numpy(), grp["p_ind_ask"].to_numpy()), 6),
            "brier_fbq190": round(brier(grp["y_joint"].to_numpy(), grp["p_joint_fbq190"].to_numpy()), 6),
        }
    out["nfl_blocker"] = "0 NFL player-prop rows in research/forward_tracker/log.jsonl"
    return out


def main() -> None:
    df, meta = load_dec2026_real_asks()
    gate, gh008_fit_meta = fit_gh008_historical()
    gh008_res, nba_scored = eval_gh008_real_ask(df, gate)

    # FBQ-029 per-sport shadow calibration
    fbq029_res: Dict[str, Any] = {}
    for sp in ("nba", "ncaab", "nhl"):
        sub = df[df["sport"] == sp]
        if len(sub) == 0:
            continue
        p_cal = sf.fbq029_shadow_calibrate(sub["model_p"].to_numpy(), sport=sp, mode="joint")
        fbq029_res[sp] = roi_metrics(
            sub["y"].to_numpy(), sub["ask"].to_numpy(),
            sub["game_id"].tolist(), sub["date"].tolist(),
            p_model=sub["model_p"].to_numpy(), p_alt=p_cal,
        )

    # GH-010 NCAAB 80%+ / 90%+ zero-refit calibration transfer
    ncaab = df[df["sport"] == "ncaab"].copy()
    gh010_res: Dict[str, Any] = {}
    for label, lo in (("p>=0.80", 0.80), ("p>=0.90", 0.90), ("all", 0.0)):
        sub = ncaab[ncaab["model_p"] >= lo]
        if len(sub) == 0:
            continue
        p_gh010 = np.array(
            [sf.gh010_ncaab_zero_refit_shadow(pm, market=mk, ask=ak) for pm, mk, ak in zip(sub["model_p"], sub["market"], sub["ask"])],
            dtype=float,
        )
        gh010_res[label] = roi_metrics(
            sub["y"].to_numpy(), sub["ask"].to_numpy(),
            sub["game_id"].tolist(), sub["date"].tolist(),
            p_model=sub["model_p"].to_numpy(), p_alt=p_gh010,
        )

    # FBQ-188 / FBQ-202 frozen prior-fit zero-refit transfer on 80%-99% legs
    fbq188_res: Dict[str, Any] = {}
    band80 = df[(df["model_p"] >= 0.80) & (df["model_p"] <= 0.99)]
    for sp in ("nba", "nhl", "ncaab", "pooled"):
        sub = band80 if sp == "pooled" else band80[band80["sport"] == sp]
        if len(sub) == 0:
            continue
        p_pf = np.array(
            [sf.fbq188_fbq202_priorfit_transfer_shadow(pm, sport=s, ask=ak) for pm, s, ak in zip(sub["model_p"], sub["sport"], sub["ask"])],
            dtype=float,
        )
        fbq188_res[sp] = roi_metrics(
            sub["y"].to_numpy(), sub["ask"].to_numpy(),
            sub["game_id"].tolist(), sub["date"].tolist(),
            p_model=sub["model_p"].to_numpy(), p_alt=p_pf,
        )

    # FBQ-191 +5pp inverse adverse-selection veto
    fbq191_res: Dict[str, Any] = {}
    for sp in ("pooled", "ncaab", "nba", "nhl"):
        sub = df if sp == "pooled" else df[df["sport"] == sp]
        if len(sub) == 0:
            continue
        v = sf.fbq191_adverse_selection_veto(sub["model_p"].to_numpy(), sub["ask"].to_numpy(), max_positive_gap=0.05)
        kept = sub[v["keep"]]
        vetoed = sub[v["vetoed"]]
        fbq191_res[sp] = {
            "n_total": int(len(sub)),
            "n_kept": int(len(kept)),
            "n_vetoed": int(len(vetoed)),
            "veto_rate": round(float(len(vetoed) / max(len(sub), 1)), 4),
            "kept": roi_metrics(
                kept["y"].to_numpy(), kept["ask"].to_numpy(),
                kept["game_id"].tolist(), kept["date"].tolist(),
                p_model=kept["model_p"].to_numpy(),
            ),
            "vetoed": roi_metrics(
                vetoed["y"].to_numpy(), vetoed["ask"].to_numpy(),
                vetoed["game_id"].tolist(), vetoed["date"].tolist(),
                p_model=vetoed["model_p"].to_numpy(),
            ),
        }

    # FBQ-197 V_BOTH_Q80 (V_WIDTH_Q80_FALLBACK since cross-book dispersion absent in forward_tracker)
    fbq197_res: Dict[str, Any] = {}
    nba_80 = nba_scored[nba_scored["model_p"] >= 0.80].copy()
    if len(nba_80):
        g80 = sf.fbq197_dispersion_va_gate(nba_80["va_width"].to_numpy(), book_dispersion=None, quantile=0.80)
        kept = nba_80[g80["keep"]]
        abst = nba_80[g80["abstain"]]
        fbq197_res = {
            "variant": g80["variant"],
            "dispersion_available": g80["dispersion_available"],
            "width_q80_threshold": round(float(g80["width_threshold"]), 6),
            "blocker_note": "Cross-book dispersion absent in forward_tracker/log.jsonl; evaluated Venn-Abers width q80 fallback on NBA p>=0.80.",
            "kept": roi_metrics(
                kept["y"].to_numpy(), kept["ask"].to_numpy(),
                kept["game_id"].tolist(), kept["date"].tolist(),
                p_model=kept["model_p"].to_numpy(), p_alt=kept["p_va"].to_numpy(),
            ),
            "abstained": roi_metrics(
                abst["y"].to_numpy(), abst["ask"].to_numpy(),
                abst["game_id"].tolist(), abst["date"].tolist(),
                p_model=abst["model_p"].to_numpy(), p_alt=abst["p_va"].to_numpy(),
            ),
        }

    summary = {
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "zero_refit_on_dec2026": True,
        "bootstrap_draws": BOOT_DRAWS,
        "data_meta": meta,
        "gh008_fit_meta": gh008_fit_meta,
        "gh008_dec2026_real_ask": gh008_res,
        "fbq029_dec2026_real_ask": fbq029_res,
        "fbq048_dec2026_copula": eval_fbq048_copula(df),
        "gh010_dec2026_ncaab_real_ask": gh010_res,
        "fbq188_fbq202_dec2026_real_ask": fbq188_res,
        "fbq190_dec2026_nba_cores": eval_fbq190_nba_cores(df),
        "fbq191_dec2026_adverse_selection_veto": fbq191_res,
        "fbq197_dec2026_va_width_gate": fbq197_res,
        "non_joinable_blockers": {
            "FBQ-092_FBQ-106_FBQ-107": "forward_tracker/log.jsonl lacks prior-5 TOI regime, time-in-regime, rest/b2b, and teammate-availability covariates.",
            "FBQ-112_FBQ-134": "forward_tracker/log.jsonl lacks NPMLE meta-label credibility features (nbooks, line-move, hazard survival).",
            "FBQ-128": "Resolved Coach PROMOTE_BLOCKED: final fbq128_starter_pf_same_game_leak_audit.json confirms blind_recompute=PROMOTE_OK (rc=0, n=11,697, split=CLEAN) and frozen_evaluator=PASS. Forward log lacks player-game starter_pf/pct_min24 history.",
            "FBQ-159": "0 NFL player-prop rows in forward_tracker/log.jsonl; BH q=1.0 correlation-only (not EDGE).",
            "FBQ-196": "forward_tracker/log.jsonl is pregame-only (0 live in-game score/clock states).",
        },
        "registry_ids": sorted(sf.SHADOW_FIX_REGISTRY.keys()),
    }

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(summary, indent=2) + "\n")
    print(f"Wrote {OUT_PATH} ({OUT_PATH.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
