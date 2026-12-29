"""Strictly Out-of-Sample Evaluation for Joint NBA Game-Script MC Simulator.

Evaluates frozen 2023-24 TRAIN parameters on:
  - Test Panel A: Full-Season 2025-26 NBA Walk-Forward (1,231 games)
  - Test Panel B: Real Kalshi F3 Settled NBA Prop Panel (Dec 3 - Dec 25, 2026 ET)

All uncertainty intervals use clustered bootstrap B=2000 (by slate_date_et and game_id).
All SQLite DBs opened strictly read-only (?mode=ro). Memory-lean (<1.5 GB RSS).
"""

from __future__ import annotations

import gc
import glob
import hashlib
import json
import math
import os
import re
import sqlite3
import sys
import time
import unicodedata
from datetime import datetime
from typing import Dict, List, Tuple
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, THIS_DIR)

from joint_gamescript_mc import (
    STATS,
    compute_lag1_player_expectations,
    compute_lag1_team_expectations,
    fit_gamescript_params,
    indep_gauss_prob,
    indep_nb_prob,
    pairwise_copula_joint_prob,
    simulate_game,
    sklar_anchored_hits,
)

ET = ZoneInfo("America/New_York")
B_BOOT = 2000


def norm_name(name: str) -> str:
    if not isinstance(name, str):
        return ""
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    s = s.lower().strip()
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def kalshi_taker_ceil_fee(ask: np.ndarray) -> np.ndarray:
    a = np.clip(np.asarray(ask, dtype=np.float64), 0.0, 1.0)
    return np.ceil(7.0 * a * (1.0 - a) - 1e-12) / 100.0


def kalshi_taker_cont_fee(ask: np.ndarray) -> np.ndarray:
    a = np.clip(np.asarray(ask, dtype=np.float64), 0.0, 1.0)
    return 0.07 * a * (1.0 - a)


def brier(p: np.ndarray, y: np.ndarray) -> np.ndarray:
    p = np.clip(np.asarray(p, dtype=np.float64), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, dtype=np.float64)
    return (p - y) ** 2


def logloss(p: np.ndarray, y: np.ndarray) -> np.ndarray:
    p = np.clip(np.asarray(p, dtype=np.float64), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, dtype=np.float64)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def clustered_bootstrap_mean(
    values: np.ndarray,
    clusters: np.ndarray,
    B: int = B_BOOT,
    seed: int = 20261225,
) -> Dict[str, float]:
    """Fast cluster bootstrap CI for sample mean (ratio estimator: sum_c S_c / sum_c N_c)."""
    v = np.asarray(values, dtype=np.float64)
    c = np.asarray(clusters)
    mask = np.isfinite(v)
    v = v[mask]
    c = c[mask]
    n = len(v)
    if n == 0:
        return {"mean": float("nan"), "ci_lo": float("nan"), "ci_hi": float("nan"), "n": 0, "n_clusters": 0}
    _, inv = np.unique(c, return_inverse=True)
    k = int(inv.max()) + 1
    c_sums = np.bincount(inv, weights=v, minlength=k)
    c_cnts = np.bincount(inv, minlength=k).astype(np.float64)
    est = float(c_sums.sum() / c_cnts.sum())
    if k < 2:
        return {"mean": est, "ci_lo": est, "ci_hi": est, "n": int(n), "n_clusters": int(k)}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    boot_sums = c_sums[idx].sum(axis=1)
    boot_cnts = c_cnts[idx].sum(axis=1)
    boots = boot_sums / np.maximum(boot_cnts, 1.0)
    lo, hi = np.quantile(boots, [0.025, 0.975])
    return {
        "mean": round(est, 6),
        "ci_lo": round(float(lo), 6),
        "ci_hi": round(float(hi), 6),
        "n": int(n),
        "n_clusters": int(k),
    }


def upper_tail_buckets(p: np.ndarray, y: np.ndarray) -> Dict[str, Dict]:
    p = np.asarray(p, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    out = {}
    bins = [
        ("0.80_0.85", (p >= 0.80) & (p < 0.85)),
        ("0.85_0.90", (p >= 0.85) & (p < 0.90)),
        ("0.90_0.95", (p >= 0.90) & (p < 0.95)),
        ("ge_0.85", p >= 0.85),
        ("ge_0.90", p >= 0.90),
    ]
    ece_num = 0.0
    ece_den = 0
    for lbl, m in bins:
        cnt = int(m.sum())
        if cnt == 0:
            out[lbl] = {"n": 0}
            continue
        mp = float(p[m].mean())
        eh = float(y[m].mean())
        out[lbl] = {
            "n": cnt,
            "mean_p": round(mp, 4),
            "emp_hit": round(eh, 4),
            "bias_pp": round((mp - eh) * 100.0, 2),
            "bust_rate": round(1.0 - eh, 4),
        }
        if lbl in ("0.80_0.85", "0.85_0.90", "0.90_0.95"):
            ece_num += cnt * abs(mp - eh)
            ece_den += cnt
    out["upper_tail_ece_80_95"] = round(ece_num / ece_den, 5) if ece_den > 0 else None
    return out


def eval_panel_a(pf_all: pd.DataFrame, tg_all: pd.DataFrame, params: Dict, nba_corr_cfg: Dict) -> Dict:
    """Full-season 2025-26 walk-forward OOS evaluation (1,231 games)."""
    t0 = time.time()
    # Compute lag-1 expectations across 2023..2025 (strictly lag-1, ZERO lookahead)
    pf_exp = compute_lag1_player_expectations(pf_all[pf_all["season"].isin([2023, 2024, 2025])].copy())
    tg_exp = compute_lag1_team_expectations(tg_all[tg_all["season"].isin([2023, 2024, 2025])].copy())

    test_pf = pf_exp[pf_exp["season"] == 2025].copy()
    test_tg = tg_exp[tg_exp["season"] == 2025].copy()

    home_tg = test_tg[test_tg["home"] == 1][["gid", "date", "team", "opp", "margin", "exp_net_rtg"]].copy()
    away_tg = test_tg[test_tg["home"] == 0][["gid", "team", "exp_net_rtg"]].rename(
        columns={"team": "away_team", "exp_net_rtg": "away_exp_net_rtg"}
    )
    games = home_tg.merge(away_tg, on="gid", how="inner")
    games["exp_margin_home"] = params["hca"] + 0.85 * (games["exp_net_rtg"] - games["away_exp_net_rtg"])
    game_ctx_map = {
        str(r["gid"]): {
            "date": str(r["date"]),
            "home_team": str(r["team"]),
            "actual_margin_home": float(r["margin"]),
            "exp_margin_home": float(r["exp_margin_home"]),
        }
        for r in games.to_dict("records")
    }

    pseudo_lines = {
        "pts": [9.5, 14.5, 19.5, 24.5],
        "reb": [3.5, 5.5, 7.5, 9.5],
        "ast": [1.5, 3.5, 5.5, 7.5],
        "tpm": [0.5, 1.5, 2.5],
        "pra": [14.5, 19.5, 24.5, 29.5],
    }

    single_rows = []
    sgp_rows = {2: [], 3: [], 4: []}
    # Also store per-date legs for cross-game combos
    date_hi_legs: Dict[str, List[Dict]] = {}

    n_games_sim = 0
    for gid, grp in test_pf.groupby("gid", sort=True):
        gid_s = str(gid)
        if gid_s not in game_ctx_map:
            continue
        gctx = game_ctx_map[gid_s]
        grp = grp.reset_index(drop=True)
        players = []
        for r in grp.to_dict("records"):
            players.append({
                "pid": str(r["pid"]),
                "team": str(r["team"]),
                "is_home": int(r["home"]),
                "starter": int(r["starter"]),
                "exp_min": float(r["exp_min"]),
                "exp_pts_pm": float(r["exp_pts_pm"]),
                "exp_reb_pm": float(r["exp_reb_pm"]),
                "exp_ast_pm": float(r["exp_ast_pm"]),
                "exp_tpm_pm": float(r["exp_tpm_pm"]),
                "prior_games": int(r["prior_games"]),
                "act_pts": float(r["pts"]),
                "act_reb": float(r["reb"]),
                "act_ast": float(r["ast"]),
                "act_tpm": float(r["tpm"]),
                "act_pra": float(r["pts"] + r["reb"] + r["ast"]),
            })
        if len(players) < 8:
            continue

        seed = int(hashlib.md5(gid_s.encode()).hexdigest()[:8], 16)
        sim = simulate_game(players, gctx, params, S=2000, seed=seed)
        n_games_sim += 1

        # Collect eligible player-stat legs for single-leg & high-prob SGP combos
        hi_starter_legs = []
        for idx, p in enumerate(players):
            if p["prior_games"] < 10 or p["exp_min"] < 18.0:
                continue
            for stat in ("pts", "reb", "ast", "tpm", "pra"):
                if stat == "pra":
                    mu_u = p["exp_min"] * (p["exp_pts_pm"] + p["exp_reb_pm"] + p["exp_ast_pm"])
                    alpha_u = 0.115
                else:
                    mu_u = p["exp_min"] * p[f"exp_{stat}_pm"]
                    alpha_u = params["alpha_uncond"][stat]
                act_val = p[f"act_{stat}"]
                sim_c = sim["counts"][stat][:, idx]
                sim_l = sim["latent"][stat][:, idx]

                best_hi = None
                for line in pseudo_lines[stat]:
                    p_nb = indep_nb_prob(mu_u, alpha_u, line)
                    if p_nb < 0.15 or p_nb > 0.96:
                        continue
                    p_g = indep_gauss_prob(mu_u, alpha_u, line)
                    p_mc = float(np.clip(np.mean(sim_c > line), 1e-4, 1.0 - 1e-4))
                    y = 1 if act_val > line else 0
                    single_rows.append((
                        gctx["date"], gid_s, stat, p["starter"],
                        p_mc, p_nb, p_g, y, abs(gctx["actual_margin_home"])
                    ))
                    # Track best starter high-prob leg in [0.80, 0.95] per player (avoid duplicate player in same SGP)
                    if p["starter"] == 1 and stat != "pra" and 0.80 <= p_nb <= 0.95:
                        if best_hi is None or abs(p_nb - 0.88) < abs(best_hi["p_nb"] - 0.88):
                            best_hi = {
                                "game_id": gid_s,
                                "date": gctx["date"],
                                "player_id": p["pid"],
                                "team": p["team"],
                                "stat": stat,
                                "line": line,
                                "p_nb": p_nb,
                                "p_mc": p_mc,
                                "y": y,
                                "hits_mc": (sim_c > line),
                                "hits_anch": sklar_anchored_hits(sim_c, sim_l, p_nb),
                            }
                if best_hi is not None:
                    hi_starter_legs.append(best_hi)

        # Deduplicate to 1 high-prob leg per distinct starter (preferring closest to 0.88)
        by_pid = {}
        for lg in hi_starter_legs:
            pid = lg["player_id"]
            if pid not in by_pid or abs(lg["p_nb"] - 0.88) < abs(by_pid[pid]["p_nb"] - 0.88):
                by_pid[pid] = lg
        pool = list(by_pid.values())
        pool.sort(key=lambda x: x["player_id"])

        if pool:
            date_hi_legs.setdefault(gctx["date"], []).extend([
                {k: v for k, v in lg.items() if k not in ("hits_mc", "hits_anch")}
                for lg in pool[:4]
            ])

        # Build deterministic 2-leg, 3-leg, 4-leg SGP combos from distinct starters in this game
        rng_c = np.random.default_rng(seed ^ 0x5A5A)
        n_pool = len(pool)
        abs_m = abs(gctx["actual_margin_home"])
        for k_leg in (2, 3, 4):
            if n_pool < k_leg:
                continue
            # Sample up to 6 deterministic combinations per game
            from itertools import combinations
            all_c = list(combinations(range(n_pool), k_leg))
            if len(all_c) > 6:
                picks = rng_c.choice(len(all_c), size=6, replace=False)
                chosen = [all_c[int(i)] for i in sorted(picks)]
            else:
                chosen = all_c
            for ci, idxs in enumerate(chosen):
                legs = [pool[i] for i in idxs]
                y_vec = np.array([lg["y"] for lg in legs], dtype=np.int32)
                n_miss_act = int(np.sum(y_vec == 0))
                y_all_hit = 1 if n_miss_act == 0 else 0
                y_2p_miss = 1 if n_miss_act >= 2 else 0
                y_all_miss = 1 if n_miss_act == k_leg else 0

                p_nb_arr = np.array([lg["p_nb"] for lg in legs], dtype=np.float64)
                p_indep_hit = float(np.prod(p_nb_arr))
                # Independent P(>=2 miss) & P(all miss)
                p_indep_all_miss = float(np.prod(1.0 - p_nb_arr))
                p_indep_0miss = p_indep_hit
                p_indep_1miss = float(sum(
                    (1.0 - p_nb_arr[j]) * np.prod(np.delete(p_nb_arr, j)) for j in range(k_leg)
                ))
                p_indep_2p_miss = float(np.clip(1.0 - p_indep_0miss - p_indep_1miss, 0.0, 1.0))

                # MC standalone joint
                h_mc = np.stack([lg["hits_mc"] for lg in legs], axis=1)
                nm_mc = np.sum(~h_mc, axis=1)
                p_mc_hit = float(np.clip(np.mean(nm_mc == 0), 1e-4, 1.0 - 1e-4))
                p_mc_2p_miss = float(np.mean(nm_mc >= 2))
                p_mc_all_miss = float(np.mean(nm_mc == k_leg))

                # MC Sklar-anchored to B0_INDEP_NB marginals (pure joint-script correlation!)
                h_an = np.stack([lg["hits_anch"] for lg in legs], axis=1)
                nm_an = np.sum(~h_an, axis=1)
                p_an_hit = float(np.clip(np.mean(nm_an == 0), 1e-4, 1.0 - 1e-4))
                p_an_2p_miss = float(np.mean(nm_an >= 2))
                p_an_all_miss = float(np.mean(nm_an == k_leg))

                # Repo pairwise Gaussian copula baseline
                p_pw_hit, p_pw_2p_miss, p_pw_all_miss = pairwise_copula_joint_prob(
                    p_nb_arr, legs, nba_corr_cfg, S=2000, seed=(seed + ci * 17 + k_leg) & 0xFFFFFFFF
                )

                sgp_rows[k_leg].append((
                    gctx["date"], gid_s, abs_m,
                    y_all_hit, y_2p_miss, y_all_miss,
                    p_indep_hit, p_indep_2p_miss, p_indep_all_miss,
                    p_pw_hit, p_pw_2p_miss, p_pw_all_miss,
                    p_mc_hit, p_mc_2p_miss, p_mc_all_miss,
                    p_an_hit, p_an_2p_miss, p_an_all_miss,
                ))

    # Summarize Single-Leg Panel A
    sdf = pd.DataFrame(single_rows, columns=[
        "date", "gid", "stat", "starter", "p_mc", "p_nb", "p_g", "y", "abs_margin"
    ])
    single_summary = {}
    for name, col in [("MC_JOINT_STANDALONE", "p_mc"), ("B0_INDEP_NB", "p_nb"), ("B0_INDEP_GAUSS", "p_g")]:
        br = brier(sdf[col], sdf["y"])
        ll = logloss(sdf[col], sdf["y"])
        single_summary[name] = {
            "n": int(len(sdf)),
            "brier": round(float(br.mean()), 6),
            "logloss": round(float(ll.mean()), 6),
            "upper_tail": upper_tail_buckets(sdf[col], sdf["y"]),
        }
    # Clustered bootstrap deltas: MC - B0_INDEP_NB and MC - B0_INDEP_GAUSS
    single_deltas = {}
    for base_name, base_col in [("B0_INDEP_NB", "p_nb"), ("B0_INDEP_GAUSS", "p_g")]:
        d_br = brier(sdf["p_mc"], sdf["y"]) - brier(sdf[base_col], sdf["y"])
        d_ll = logloss(sdf["p_mc"], sdf["y"]) - logloss(sdf[base_col], sdf["y"])
        single_deltas[f"MC_minus_{base_name}"] = {
            "brier_date_boot": clustered_bootstrap_mean(d_br, sdf["date"]),
            "brier_game_boot": clustered_bootstrap_mean(d_br, sdf["gid"]),
            "logloss_date_boot": clustered_bootstrap_mean(d_ll, sdf["date"]),
            "logloss_game_boot": clustered_bootstrap_mean(d_ll, sdf["gid"]),
        }
        # Upper-tail (p_nb >= 0.80) delta
        m_hi = sdf["p_nb"] >= 0.80
        single_deltas[f"MC_minus_{base_name}_hi80"] = {
            "brier_date_boot": clustered_bootstrap_mean(d_br[m_hi], sdf["date"][m_hi]),
            "logloss_date_boot": clustered_bootstrap_mean(d_ll[m_hi], sdf["date"][m_hi]),
        }

    # Summarize Multi-Leg SGP Panel A
    sgp_summary = {}
    for k_leg in (2, 3, 4):
        cdf = pd.DataFrame(sgp_rows[k_leg], columns=[
            "date", "gid", "abs_margin",
            "y_hit", "y_2p_miss", "y_all_miss",
            "p_indep_hit", "p_indep_2p_miss", "p_indep_all_miss",
            "p_pw_hit", "p_pw_2p_miss", "p_pw_all_miss",
            "p_mc_hit", "p_mc_2p_miss", "p_mc_all_miss",
            "p_an_hit", "p_an_2p_miss", "p_an_all_miss",
        ])
        if len(cdf) == 0:
            sgp_summary[f"sgp_{k_leg}leg"] = {"n": 0}
            continue
        models = {}
        for mname, pfx in [
            ("B0_INDEP_NB", "p_indep"),
            ("B0_PAIRWISE_COPULA", "p_pw"),
            ("MC_JOINT_STANDALONE", "p_mc"),
            ("MC_JOINT_ANCHORED_NB", "p_an"),
        ]:
            br = brier(cdf[f"{pfx}_hit"], cdf["y_hit"])
            ll = logloss(cdf[f"{pfx}_hit"], cdf["y_hit"])
            models[mname] = {
                "n": int(len(cdf)),
                "emp_joint_hit": round(float(cdf["y_hit"].mean()), 4),
                "mean_p_hit": round(float(cdf[f"{pfx}_hit"].mean()), 4),
                "bias_hit_pp": round(float((cdf[f"{pfx}_hit"].mean() - cdf["y_hit"].mean()) * 100.0), 2),
                "brier_hit": round(float(br.mean()), 6),
                "logloss_hit": round(float(ll.mean()), 6),
                "emp_2p_miss": round(float(cdf["y_2p_miss"].mean()), 4),
                "mean_p_2p_miss": round(float(cdf[f"{pfx}_2p_miss"].mean()), 4),
                "ratio_2p_miss": round(float(cdf[f"{pfx}_2p_miss"].mean() / max(cdf["y_2p_miss"].mean(), 1e-6)), 3),
                "emp_all_miss": round(float(cdf["y_all_miss"].mean()), 4),
                "mean_p_all_miss": round(float(cdf[f"{pfx}_all_miss"].mean()), 4),
            }
        # Blowout regime slice (|margin| >= 15 and >= 20)
        blow = {}
        for thr in (15.0, 20.0):
            sub = cdf[cdf["abs_margin"] >= thr]
            if len(sub) > 0:
                blow[f"abs_margin_ge_{int(thr)}"] = {
                    "n": int(len(sub)),
                    "emp_joint_hit": round(float(sub["y_hit"].mean()), 4),
                    "emp_2p_miss": round(float(sub["y_2p_miss"].mean()), 4),
                    "indep_p_hit": round(float(sub["p_indep_hit"].mean()), 4),
                    "mc_p_hit": round(float(sub["p_mc_hit"].mean()), 4),
                    "an_p_hit": round(float(sub["p_an_hit"].mean()), 4),
                    "indep_p_2p_miss": round(float(sub["p_indep_2p_miss"].mean()), 4),
                    "mc_p_2p_miss": round(float(sub["p_mc_2p_miss"].mean()), 4),
                    "an_p_2p_miss": round(float(sub["p_an_2p_miss"].mean()), 4),
                }
        # Clustered bootstrap deltas: MC_ANCHORED - INDEP and MC_STANDALONE - INDEP and MC_ANCHORED - PAIRWISE
        deltas = {}
        for tag, col_a, col_b in [
            ("MC_STANDALONE_minus_INDEP", "p_mc_hit", "p_indep_hit"),
            ("MC_ANCHORED_minus_INDEP", "p_an_hit", "p_indep_hit"),
            ("MC_ANCHORED_minus_PAIRWISE", "p_an_hit", "p_pw_hit"),
        ]:
            dbr = brier(cdf[col_a], cdf["y_hit"]) - brier(cdf[col_b], cdf["y_hit"])
            dll = logloss(cdf[col_a], cdf["y_hit"]) - logloss(cdf[col_b], cdf["y_hit"])
            deltas[tag] = {
                "brier_date_boot": clustered_bootstrap_mean(dbr, cdf["date"]),
                "brier_game_boot": clustered_bootstrap_mean(dbr, cdf["gid"]),
                "logloss_date_boot": clustered_bootstrap_mean(dll, cdf["date"]),
                "logloss_game_boot": clustered_bootstrap_mean(dll, cdf["gid"]),
            }
        sgp_summary[f"sgp_{k_leg}leg"] = {"models": models, "blowout_slice": blow, "deltas": deltas}

    # Cross-game sanity check (2-leg, 3-leg, 4-leg across DIFFERENT games on same date)
    xgame_summary = {}
    rng_x = np.random.default_rng(777)
    for k_leg in (2, 3, 4):
        x_rows = []
        for dt, lgs in sorted(date_hi_legs.items()):
            # Group by game_id, take 1 leg per game
            by_g = {}
            for lg in lgs:
                if lg["game_id"] not in by_g:
                    by_g[lg["game_id"]] = lg
            g_list = list(by_g.values())
            if len(g_list) < k_leg:
                continue
            for _ in range(min(15, len(g_list))):
                idx = rng_x.choice(len(g_list), size=k_leg, replace=False)
                chosen = [g_list[int(i)] for i in idx]
                y_hit = 1 if all(c["y"] == 1 for c in chosen) else 0
                p_nb = float(np.prod([c["p_nb"] for c in chosen]))
                p_mc = float(np.prod([c["p_mc"] for c in chosen]))
                x_rows.append((dt, y_hit, p_nb, p_mc))
        if x_rows:
            xdf = pd.DataFrame(x_rows, columns=["date", "y_hit", "p_nb", "p_mc"])
            xgame_summary[f"xgame_{k_leg}leg"] = {
                "n": int(len(xdf)),
                "emp_joint_hit": round(float(xdf["y_hit"].mean()), 4),
                "indep_nb_mean_p": round(float(xdf["p_nb"].mean()), 4),
                "mc_mean_p": round(float(xdf["p_mc"].mean()), 4),
                "indep_nb_brier": round(float(brier(xdf["p_nb"], xdf["y_hit"]).mean()), 6),
                "mc_brier": round(float(brier(xdf["p_mc"], xdf["y_hit"]).mean()), 6),
                "indep_nb_ll": round(float(logloss(xdf["p_nb"], xdf["y_hit"]).mean()), 6),
                "mc_ll": round(float(logloss(xdf["p_mc"], xdf["y_hit"]).mean()), 6),
            }

    return {
        "n_games_simulated": n_games_sim,
        "elapsed_sec": round(time.time() - t0, 1),
        "single_leg": single_summary,
        "single_leg_deltas": single_deltas,
        "sgp": sgp_summary,
        "cross_game": xgame_summary,
    }


def load_2026_box_history() -> pd.DataFrame:
    """Load 2026-27 NBA box scores from data/raw/nba_v2/box & data/raw/nba_box with UTC -> ET slate_date."""
    rows = []
    seen_gid = set()
    files = sorted(glob.glob("data/raw/nba_v2/box/*.json")) + sorted(glob.glob("data/raw/nba_box/*.json"))
    for fp in files:
        try:
            with open(fp) as f:
                d = json.load(f)
        except Exception:
            continue
        gid = str(d.get("id", os.path.basename(fp).replace(".json", "")))
        if gid in seen_gid:
            continue
        seen_gid.add(gid)
        dt_str = d.get("date", "")
        if not dt_str:
            continue
        try:
            ts = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
            slate_et = ts.astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            continue
        for t_entry in d.get("players", []):
            team_abbr = str(t_entry.get("team", {}).get("abbreviation", "")).upper()
            stats_blocks = t_entry.get("statistics", [])
            if not stats_blocks:
                continue
            sb = stats_blocks[0]
            names = sb.get("names", [])
            idx_map = {nm: i for i, nm in enumerate(names)}
            for ath in sb.get("athletes", []):
                if ath.get("didNotPlay"):
                    continue
                st = ath.get("stats", [])
                if not st or len(st) < len(names):
                    continue
                try:
                    min_raw = str(st[idx_map.get("MIN", 0)])
                    if ":" in min_raw:
                        parts = min_raw.split(":")
                        mins = float(parts[0]) + float(parts[1]) / 60.0
                    else:
                        mins = float(min_raw)
                except Exception:
                    continue
                if mins <= 0:
                    continue
                def _get_f(col, default=0.0):
                    if col not in idx_map:
                        return default
                    val = str(st[idx_map[col]])
                    if "-" in val:
                        val = val.split("-")[0]
                    try:
                        return float(val)
                    except Exception:
                        return default
                p_name = ath.get("athlete", {}).get("displayName", "")
                rows.append({
                    "gid": gid,
                    "slate_date_et": slate_et,
                    "player_norm": norm_name(p_name),
                    "team": team_abbr,
                    "starter": 1 if ath.get("starter") else 0,
                    "min": mins,
                    "pts": _get_f("PTS"),
                    "reb": _get_f("REB"),
                    "ast": _get_f("AST"),
                    "tpm": _get_f("3PT"),
                })
    df = pd.DataFrame(rows)
    if len(df):
        df = df.sort_values(["slate_date_et", "gid", "player_norm"]).reset_index(drop=True)
    return df


def load_2026_spreads_ro() -> Dict[Tuple[str, str], float]:
    """Load NBA pregame spreads strictly read-only from data/game_lines.db?mode=ro.
    Returns map (game_date, norm_team_name_or_abbr) -> expected team margin (positive = favored).
    """
    con = sqlite3.connect("file:data/game_lines.db?mode=ro", uri=True)
    rows = con.execute("""
        SELECT game_date, home, away, line, is_close
        FROM game_lines
        WHERE LOWER(sport)='nba' AND season=2026 AND LOWER(market)='spread' AND line IS NOT NULL
    """).fetchall()
    con.close()
    # Aggregate median spread per (game_date, home, away), preferring is_close=1
    by_g = {}
    for gdate, home, away, line, is_close in rows:
        key = (str(gdate), str(home), str(away))
        by_g.setdefault(key, []).append((int(is_close or 0), float(line)))

    # Map full NBA team names to 3-letter codes
    name_to_abbr = {
        "atlanta hawks": "ATL", "boston celtics": "BOS", "brooklyn nets": "BKN",
        "charlotte hornets": "CHA", "chicago bulls": "CHI", "cleveland cavaliers": "CLE",
        "dallas mavericks": "DAL", "denver nuggets": "DEN", "detroit pistons": "DET",
        "golden state warriors": "GSW", "houston rockets": "HOU", "indiana pacers": "IND",
        "los angeles clippers": "LAC", "la clippers": "LAC", "los angeles lakers": "LAL",
        "memphis grizzlies": "MEM", "miami heat": "MIA", "milwaukee bucks": "MIL",
        "minnesota timberwolves": "MIN", "new orleans pelicans": "NOP", "new york knicks": "NYK",
        "oklahoma city thunder": "OKC", "orlando magic": "ORL", "philadelphia 76ers": "PHI",
        "phoenix suns": "PHX", "portland trail blazers": "POR", "sacramento kings": "SAC",
        "san antonio spurs": "SAS", "toronto raptors": "TOR", "utah jazz": "UTA",
        "washington wizards": "WAS",
    }
    spread_map = {}
    for (gdate, home, away), vals in by_g.items():
        close_vals = [v for ic, v in vals if ic == 1]
        use = close_vals if close_vals else [v for _, v in vals]
        # In standard odds, home spread = -6.5 means home is favored by +6.5 -> exp_margin_home = -spread
        med_line = float(np.median(use))
        h_ab = name_to_abbr.get(home.lower().strip(), "")
        a_ab = name_to_abbr.get(away.lower().strip(), "")
        if h_ab and a_ab:
            spread_map[(gdate, h_ab, a_ab)] = -med_line
    return spread_map


def eval_panel_b_f3(params: Dict, nba_corr_cfg: Dict) -> Dict:
    """Real Kalshi F3 settled NBA prop panel (Dec 3 - Dec 25, 2026 ET)."""
    t0 = time.time()

    # 1. Load finalized KXNBA results
    res_map = {}
    with open("research/forward_tracker/results.jsonl") as f:
        for line in f:
            if "KXNBA" not in line:
                continue
            obj = json.loads(line)
            if obj.get("status") == "finalized" and obj.get("result") in ("yes", "no"):
                res_map[obj["ticker"]] = 1 if obj["result"] == "yes" else 0

    # 2. Stream quote_time_log in chunks of 50 (low RAM)
    snaps = sorted(glob.glob("research/model_continuous/quote_time_log/log/snap_*.parquet"))
    nba_series = {"KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"}
    cols_keep = [
        "series", "event_ticker", "game_key", "ticker", "line", "game_id",
        "game_start_utc", "minutes_to_tip", "pregame", "player", "team",
        "proj_minutes", "side", "bid", "ask", "ask_valid", "mid", "model_p", "model_p_raw"
    ]
    latest = {}
    for i in range(0, len(snaps), 50):
        dfs = []
        for p in snaps[i : i + 50]:
            try:
                df = pd.read_parquet(p, columns=cols_keep)
            except Exception:
                df = pd.read_parquet(p)
                df = df[[c for c in cols_keep if c in df.columns]]
            df = df[
                df["series"].isin(nba_series)
                & (df["pregame"] == True)
                & (df["side"] == "yes")
                & (df["ticker"].isin(res_map))
                & df["minutes_to_tip"].notna()
                & (df["minutes_to_tip"] >= 0)
            ]
            if len(df):
                dfs.append(df)
        if not dfs:
            continue
        chunk = pd.concat(dfs, ignore_index=True)
        chunk = chunk.sort_values("minutes_to_tip").drop_duplicates("ticker", keep="first")
        for row in chunk.to_dict("records"):
            tk = row["ticker"]
            if tk not in latest or row["minutes_to_tip"] < latest[tk]["minutes_to_tip"]:
                latest[tk] = row
        del dfs, chunk
        gc.collect()

    f3 = pd.DataFrame(list(latest.values()))
    f3["y"] = f3["ticker"].map(res_map).astype(int)

    # Convert game_start_utc -> America/New_York ET slate_date_et (CoS-064 guardrail!)
    def _to_et_date(s):
        try:
            ts = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
            return ts.astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            return "unknown"

    f3["slate_date_et"] = f3["game_start_utc"].map(_to_et_date)
    series_to_stat = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
    f3["stat"] = f3["series"].map(series_to_stat)
    f3["player_norm"] = f3["player"].map(norm_name)
    f3["team"] = f3["team"].astype(str).str.upper()

    # Build canonical game key per NBA game (strip series prefix from event_ticker)
    f3["nba_game_code"] = f3["event_ticker"].astype(str).str.split("-").str[1]

    # 3. Load 2026-27 box history & pregame spreads
    box26 = load_2026_box_history()
    spread_map = load_2026_spreads_ro()

    # Pre-index box26 by player_norm for strictly lag-1 lookup (< slate_date_et)
    box_by_p = {}
    if len(box26):
        for pn, grp in box26.groupby("player_norm", sort=False):
            box_by_p[pn] = grp[["slate_date_et", "min", "pts", "reb", "ast", "tpm", "starter"]].to_dict("records")

    # Role shrinkage priors
    role_rates = {
        "pts": {1: 0.50, 0: 0.42},
        "reb": {1: 0.19, 0: 0.18},
        "ast": {1: 0.11, 0: 0.09},
        "tpm": {1: 0.055, 0: 0.048},
    }

    # 4. Simulate every F3 NBA game
    single_out = []
    sgp_out = {2: [], 3: [], 4: []}
    date_hi_f3: Dict[str, List[Dict]] = {}
    n_f3_games = 0

    for gcode, gdf in f3.groupby("nba_game_code", sort=True):
        slate_dt = str(gdf["slate_date_et"].iloc[0])
        teams = sorted(gdf["team"].unique().tolist())
        # Determine home/away & spread from game_lines.db if available
        home_team = teams[-1] if teams else ""
        exp_margin_home = params["hca"]
        if len(teams) == 2:
            t0_ab, t1_ab = teams[0], teams[1]
            if (slate_dt, t0_ab, t1_ab) in spread_map:
                home_team = t0_ab
                exp_margin_home = spread_map[(slate_dt, t0_ab, t1_ab)]
            elif (slate_dt, t1_ab, t0_ab) in spread_map:
                home_team = t1_ab
                exp_margin_home = spread_map[(slate_dt, t1_ab, t0_ab)]

        # Build unique player list for this game
        p_rows = gdf.groupby("player_norm", sort=True).first().reset_index()
        players = []
        p_idx_map = {}
        for idx, pr in enumerate(p_rows.to_dict("records")):
            pn = pr["player_norm"]
            proj_m = float(pr["proj_minutes"]) if pd.notna(pr["proj_minutes"]) and float(pr["proj_minutes"]) > 4 else 24.0
            hist = [r for r in box_by_p.get(pn, []) if r["slate_date_et"] < slate_dt]
            n_h = len(hist)
            starter = 1 if (n_h > 0 and np.mean([r["starter"] for r in hist[-5:]]) >= 0.5) or (n_h == 0 and proj_m >= 26.0) else 0
            tot_min = sum(r["min"] for r in hist)
            prior_min = 6.0 * (30.0 if starter else 18.0)
            rates = {}
            for s in STATS:
                tot_s = sum(r[s] for r in hist)
                pr_r = role_rates[s][starter]
                rates[s] = float(np.clip((tot_s + prior_min * pr_r) / max(tot_min + prior_min, 1.0), 0.002, 2.0))

            p_idx_map[pn] = idx
            players.append({
                "pid": pn,
                "team": str(pr["team"]),
                "is_home": 1 if str(pr["team"]) == home_team else 0,
                "starter": starter,
                "exp_min": float(np.clip(proj_m, 5.0, 42.0)),
                "exp_pts_pm": rates["pts"],
                "exp_reb_pm": rates["reb"],
                "exp_ast_pm": rates["ast"],
                "exp_tpm_pm": rates["tpm"],
                "prior_26_games": n_h,
            })

        if len(players) < 2:
            continue

        seed = int(hashlib.md5(f"f3_{gcode}".encode()).hexdigest()[:8], 16)
        sim = simulate_game(players, {"exp_margin_home": exp_margin_home}, params, S=4000, seed=seed)
        n_f3_games += 1

        hi_legs_mid = []
        hi_legs_mod = []
        for row in gdf.to_dict("records"):
            pn = row["player_norm"]
            p_i = p_idx_map[pn]
            p_obj = players[p_i]
            stat = row["stat"]
            line = float(row["line"])
            y = int(row["y"])
            mid = float(row["mid"]) if pd.notna(row["mid"]) else float("nan")
            ask = float(row["ask"]) if pd.notna(row["ask"]) else float("nan")
            mod_p = float(row["model_p"]) if pd.notna(row["model_p"]) else float("nan")

            sim_c = sim["counts"][stat][:, p_i]
            sim_l = sim["latent"][stat][:, p_i]
            p_mc = float(np.clip(np.mean(sim_c > line), 1e-4, 1.0 - 1e-4))
            mu_u = p_obj["exp_min"] * p_obj[f"exp_{stat}_pm"]
            p_nb = indep_nb_prob(mu_u, params["alpha_uncond"][stat], line)

            single_out.append({
                "slate_date_et": slate_dt,
                "game_code": gcode,
                "ticker": row["ticker"],
                "stat": stat,
                "starter": p_obj["starter"],
                "prior_26_games": p_obj["prior_26_games"],
                "y": y,
                "p_mc": p_mc,
                "p_nb": p_nb,
                "model_p": mod_p,
                "mid": mid,
                "ask": ask,
                "ask_valid": bool(row.get("ask_valid", True)),
            })

            # Collect high-prob real Kalshi legs (mid in [0.80, 0.96]) for SGP evaluation
            if np.isfinite(mid) and np.isfinite(mod_p) and 0.80 <= mid <= 0.96:
                hi_legs_mid.append({
                    "game_id": gcode,
                    "date": slate_dt,
                    "player_id": pn,
                    "team": p_obj["team"],
                    "stat": stat,
                    "line": line,
                    "mid": mid,
                    "model_p": mod_p,
                    "p_mc": p_mc,
                    "p_nb": p_nb,
                    "y": y,
                    "hits_mc": (sim_c > line),
                    "hits_an_mkt": sklar_anchored_hits(sim_c, sim_l, mid),
                    "hits_an_mod": sklar_anchored_hits(sim_c, sim_l, mod_p),
                })

        # Deduplicate to 1 high-prob leg per distinct player per game (prefer closest to 0.88 mid)
        by_p = {}
        for lg in hi_legs_mid:
            pid = lg["player_id"]
            if pid not in by_p or abs(lg["mid"] - 0.88) < abs(by_p[pid]["mid"] - 0.88):
                by_p[pid] = lg
        pool = list(by_p.values())
        pool.sort(key=lambda x: x["player_id"])

        if pool:
            date_hi_f3.setdefault(slate_dt, []).extend([
                {k: v for k, v in lg.items() if k not in ("hits_mc", "hits_an_mkt", "hits_an_mod")}
                for lg in pool[:4]
            ])

        rng_c = np.random.default_rng(seed ^ 0x3C3C)
        n_pool = len(pool)
        from itertools import combinations
        for k_leg in (2, 3, 4):
            if n_pool < k_leg:
                continue
            all_c = list(combinations(range(n_pool), k_leg))
            if len(all_c) > 12:
                picks = rng_c.choice(len(all_c), size=12, replace=False)
                chosen = [all_c[int(i)] for i in sorted(picks)]
            else:
                chosen = all_c
            for ci, idxs in enumerate(chosen):
                legs = [pool[i] for i in idxs]
                y_vec = np.array([lg["y"] for lg in legs], dtype=np.int32)
                n_miss = int(np.sum(y_vec == 0))
                y_hit = 1 if n_miss == 0 else 0
                y_2p_miss = 1 if n_miss >= 2 else 0
                y_all_miss = 1 if n_miss == k_leg else 0

                def _indep_stats(arr):
                    p0 = float(np.prod(arr))
                    p_all_m = float(np.prod(1.0 - arr))
                    p1 = float(sum((1.0 - arr[j]) * np.prod(np.delete(arr, j)) for j in range(k_leg)))
                    return p0, float(np.clip(1.0 - p0 - p1, 0.0, 1.0)), p_all_m

                mid_arr = np.array([lg["mid"] for lg in legs], dtype=np.float64)
                mod_arr = np.array([lg["model_p"] for lg in legs], dtype=np.float64)
                m_hit, m_2m, m_am = _indep_stats(mid_arr)
                d_hit, d_2m, d_am = _indep_stats(mod_arr)

                # Pairwise copula on mid & on model_p
                pw_m_hit, pw_m_2m, pw_m_am = pairwise_copula_joint_prob(
                    mid_arr, legs, nba_corr_cfg, S=3000, seed=(seed + ci * 13 + k_leg) & 0xFFFFFFFF
                )
                pw_d_hit, pw_d_2m, pw_d_am = pairwise_copula_joint_prob(
                    mod_arr, legs, nba_corr_cfg, S=3000, seed=(seed + ci * 29 + k_leg) & 0xFFFFFFFF
                )

                def _sim_stats(key):
                    H = np.stack([lg[key] for lg in legs], axis=1)
                    nm = np.sum(~H, axis=1)
                    return (
                        float(np.clip(np.mean(nm == 0), 1e-4, 1.0 - 1e-4)),
                        float(np.mean(nm >= 2)),
                        float(np.mean(nm == k_leg)),
                    )

                mc_hit, mc_2m, mc_am = _sim_stats("hits_mc")
                am_hit, am_2m, am_am = _sim_stats("hits_an_mkt")
                ad_hit, ad_2m, ad_am = _sim_stats("hits_an_mod")

                sgp_out[k_leg].append((
                    slate_dt, gcode, y_hit, y_2p_miss, y_all_miss,
                    m_hit, m_2m, m_am,
                    d_hit, d_2m, d_am,
                    pw_m_hit, pw_m_2m, pw_m_am,
                    pw_d_hit, pw_d_2m, pw_d_am,
                    mc_hit, mc_2m, mc_am,
                    am_hit, am_2m, am_am,
                    ad_hit, ad_2m, ad_am,
                ))

    # Summarize Single-Leg Panel B F3
    fdf = pd.DataFrame(single_out)
    valid = fdf[fdf["mid"].notna() & fdf["model_p"].notna()].copy()
    single_f3 = {}
    for name, col in [
        ("B1_MARKET_CLOSE", "mid"),
        ("B1_CURRENT_MODEL", "model_p"),
        ("B0_INDEP_NB", "p_nb"),
        ("MC_JOINT_STANDALONE", "p_mc"),
    ]:
        br = brier(valid[col], valid["y"])
        ll = logloss(valid[col], valid["y"])
        single_f3[name] = {
            "n": int(len(valid)),
            "brier": round(float(br.mean()), 6),
            "logloss": round(float(ll.mean()), 6),
            "upper_tail": upper_tail_buckets(valid[col], valid["y"]),
        }

    single_f3_deltas = {}
    for bname, bcol in [("B0_INDEP_NB", "p_nb"), ("B1_CURRENT_MODEL", "model_p"), ("B1_MARKET_CLOSE", "mid")]:
        dbr = brier(valid["p_mc"], valid["y"]) - brier(valid[bcol], valid["y"])
        dll = logloss(valid["p_mc"], valid["y"]) - logloss(valid[bcol], valid["y"])
        single_f3_deltas[f"MC_minus_{bname}"] = {
            "brier_date_boot": clustered_bootstrap_mean(dbr, valid["slate_date_et"]),
            "brier_game_boot": clustered_bootstrap_mean(dbr, valid["game_code"]),
            "logloss_date_boot": clustered_bootstrap_mean(dll, valid["slate_date_et"]),
            "logloss_game_boot": clustered_bootstrap_mean(dll, valid["game_code"]),
        }

    # Economic taker check on F3 (strict Kalshi ceil fee + continuous fee)
    econ = {}
    tk_df = valid[valid["ask"].notna() & (valid["ask"] > 0.02) & (valid["ask"] < 0.98) & valid["ask_valid"]].copy()
    fee_ceil = kalshi_taker_ceil_fee(tk_df["ask"].to_numpy())
    fee_cont = kalshi_taker_cont_fee(tk_df["ask"].to_numpy())
    pnl_ceil = tk_df["y"].to_numpy() - tk_df["ask"].to_numpy() - fee_ceil
    pnl_cont = tk_df["y"].to_numpy() - tk_df["ask"].to_numpy() - fee_cont
    edge_mc = tk_df["p_mc"].to_numpy() - tk_df["ask"].to_numpy() - fee_ceil
    for thr in (0.02, 0.05, 0.08):
        m = edge_mc >= thr
        cnt = int(m.sum())
        if cnt < 5:
            econ[f"mc_edge_ge_{int(thr*100)}pp"] = {"n": cnt}
            continue
        cost = tk_df["ask"].to_numpy()[m] + fee_ceil[m]
        roi_per_bet = pnl_ceil[m] / np.maximum(cost, 0.01)
        # Capital-weighted ROI via cluster bootstrap on pnl / cost
        econ[f"mc_edge_ge_{int(thr*100)}pp"] = {
            "n": cnt,
            "emp_hit": round(float(tk_df["y"].to_numpy()[m].mean()), 4),
            "mean_ask": round(float(tk_df["ask"].to_numpy()[m].mean()), 4),
            "mean_ceil_fee": round(float(fee_ceil[m].mean()), 4),
            "mean_cont_fee": round(float(fee_cont[m].mean()), 4),
            "net_pnl_per_contract_ceil": clustered_bootstrap_mean(pnl_ceil[m], tk_df["slate_date_et"].to_numpy()[m]),
            "net_roi_ceil_pct": round(float(pnl_ceil[m].sum() / np.maximum(cost.sum(), 1e-6) * 100.0), 2),
            "net_roi_cont_pct": round(float(pnl_cont[m].sum() / np.maximum((tk_df["ask"].to_numpy()[m] + fee_cont[m]).sum(), 1e-6) * 100.0), 2),
            "mean_bet_roi_date_boot": clustered_bootstrap_mean(roi_per_bet, tk_df["slate_date_et"].to_numpy()[m]),
        }

    # Summarize Multi-Leg Real Kalshi SGP Panel B
    sgp_f3 = {}
    for k_leg in (2, 3, 4):
        cdf = pd.DataFrame(sgp_out[k_leg], columns=[
            "date", "gcode", "y_hit", "y_2p_miss", "y_all_miss",
            "m_hit", "m_2m", "m_am",
            "d_hit", "d_2m", "d_am",
            "pw_m_hit", "pw_m_2m", "pw_m_am",
            "pw_d_hit", "pw_d_2m", "pw_d_am",
            "mc_hit", "mc_2m", "mc_am",
            "am_hit", "am_2m", "am_am",
            "ad_hit", "ad_2m", "ad_am",
        ])
        if len(cdf) == 0:
            sgp_f3[f"sgp_{k_leg}leg"] = {"n": 0}
            continue
        models = {}
        for mname, pfx in [
            ("B1_MARKET_CLOSE_INDEP", "m"),
            ("B0_PAIRWISE_COPULA_MKT", "pw_m"),
            ("MC_JOINT_ANCHORED_MARKET", "am"),
            ("B1_CURRENT_MODEL_INDEP", "d"),
            ("B0_PAIRWISE_COPULA_MOD", "pw_d"),
            ("MC_JOINT_ANCHORED_MODEL", "ad"),
            ("MC_JOINT_STANDALONE", "mc"),
        ]:
            br = brier(cdf[f"{pfx}_hit"], cdf["y_hit"])
            ll = logloss(cdf[f"{pfx}_hit"], cdf["y_hit"])
            models[mname] = {
                "n": int(len(cdf)),
                "emp_joint_hit": round(float(cdf["y_hit"].mean()), 4),
                "mean_p_hit": round(float(cdf[f"{pfx}_hit"].mean()), 4),
                "bias_hit_pp": round(float((cdf[f"{pfx}_hit"].mean() - cdf["y_hit"].mean()) * 100.0), 2),
                "brier_hit": round(float(br.mean()), 6),
                "logloss_hit": round(float(ll.mean()), 6),
                "emp_2p_miss": round(float(cdf["y_2p_miss"].mean()), 4),
                "mean_p_2p_miss": round(float(cdf[f"{pfx}_2m"].mean()), 4),
                "ratio_2p_miss": round(float(cdf[f"{pfx}_2m"].mean() / max(cdf["y_2p_miss"].mean(), 1e-6)), 3),
                "emp_all_miss": round(float(cdf["y_all_miss"].mean()), 4),
                "mean_p_all_miss": round(float(cdf[f"{pfx}_am"].mean()), 4),
            }
        deltas = {}
        for tag, ca, cb in [
            ("MC_ANCH_MKT_minus_MKT_INDEP", "am_hit", "m_hit"),
            ("MC_ANCH_MKT_minus_PW_MKT", "am_hit", "pw_m_hit"),
            ("MC_ANCH_MOD_minus_MOD_INDEP", "ad_hit", "d_hit"),
            ("MC_STANDALONE_minus_MKT_INDEP", "mc_hit", "m_hit"),
        ]:
            dbr = brier(cdf[ca], cdf["y_hit"]) - brier(cdf[cb], cdf["y_hit"])
            dll = logloss(cdf[ca], cdf["y_hit"]) - logloss(cdf[cb], cdf["y_hit"])
            deltas[tag] = {
                "brier_date_boot": clustered_bootstrap_mean(dbr, cdf["date"]),
                "brier_game_boot": clustered_bootstrap_mean(dbr, cdf["gcode"]),
                "logloss_date_boot": clustered_bootstrap_mean(dll, cdf["date"]),
                "logloss_game_boot": clustered_bootstrap_mean(dll, cdf["gcode"]),
            }
        sgp_f3[f"sgp_{k_leg}leg"] = {"models": models, "deltas": deltas}

    return {
        "n_f3_games": n_f3_games,
        "n_f3_legs": int(len(valid)),
        "dates_et": [str(valid["slate_date_et"].min()), str(valid["slate_date_et"].max())],
        "n_dates_et": int(valid["slate_date_et"].nunique()),
        "elapsed_sec": round(time.time() - t0, 1),
        "single_leg": single_f3,
        "single_leg_deltas": single_f3_deltas,
        "sgp": sgp_f3,
        "economic_taker_check": econ,
    }


def main():
    t_start = time.time()
    print("[1/4] Loading TRAIN (2023-24) and fitting Joint Game-Script MC parameters...")
    pf = pd.read_pickle("data/nba_factors/player_features.pkl")
    tg = pd.read_pickle("data/nba_factors/team_games.pkl")
    with open("data/correlations.json") as f:
        nba_corr_cfg = json.load(f)["leagues"]["nba"]

    tr_pf = pf[pf["season"].isin([2023, 2024])].copy()
    tr_tg = tg[tg["season"].isin([2023, 2024])].copy()
    params = fit_gamescript_params(tr_pf, tr_tg)
    del tr_pf, tr_tg
    gc.collect()
    print(f"      Fitted on {params['train_games']} games, {params['train_player_games']} player-games.")

    print("[2/4] Running OOS Test Panel A: Full-Season 2025-26 Walk-Forward (1,231 games)...")
    panel_a = eval_panel_a(pf, tg, params, nba_corr_cfg)
    del pf, tg
    gc.collect()
    print(f"      Panel A done in {panel_a['elapsed_sec']}s ({panel_a['n_games_simulated']} games).")

    print("[3/4] Running OOS Test Panel B: Real Kalshi F3 NBA Prop Panel (Dec 3 - Dec 25, 2026 ET)...")
    panel_b = eval_panel_b_f3(params, nba_corr_cfg)
    print(f"      Panel B done in {panel_b['elapsed_sec']}s ({panel_b['n_f3_games']} games, {panel_b['n_f3_legs']} legs).")

    results = {
        "generated_utc": datetime.utcnow().isoformat() + "Z",
        "total_elapsed_sec": round(time.time() - t_start, 1),
        "train_params": params,
        "panel_a_2025_26_walkforward": panel_a,
        "panel_b_f3_kalshi_dec2026": panel_b,
    }
    out_path = os.path.join(THIS_DIR, "results.json")
    with open(out_path, "w") as f:
        json.dump(results, f, indent=2)
    print(f"[4/4] Saved {out_path} ({os.path.getsize(out_path):,} bytes).")


if __name__ == "__main__":
    main()
