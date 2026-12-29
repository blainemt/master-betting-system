#!/usr/bin/env python3
"""
Exp 330 (IDEA-385): NFL High-Wind (>=15 mph) Cross-Market Transmission to
Team Totals (2016-2025 Walk-Forward OOS), QB Passing Yards & Team Run-Rate
Substitution (2020-2025 Walk-Forward OOS), Real Closing Sportsbook WR/RB Props
(2023-2025), and Real Kalshi Ladder Microstructure Calibration.

Paper money only. Read-only on all DBs/files. Zero live wiring.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

ROOT = Path("/workspace/master-betting")
OUT_DIR = ROOT / "research/strategy_lab"
OUT_JSON = OUT_DIR / "exp330_nfl_wind_crossmarket_results.json"
OUT_MD = OUT_DIR / "exp330_nfl_wind_crossmarket_REPORT.md"

GAMES_CSV = ROOT / "data/raw/nfl_games.csv"
PROPS_PARQUET = ROOT / "research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet"
SNAPSHOTS_DB = ROOT / "data/snapshots.db"

SPEC = {
    "exp": 330,
    "idea": "IDEA-2026-12-24-385",
    "seed": 330,
    "bootstrap_B": 4000,
    "wind_high_mph": 15.0,
    "wind_calm_max_mph": 10.0,
    "tt_oos_seasons": list(range(2016, 2026)),
    "tt_train_start": 1999,
    "qb_oos_seasons": list(range(2021, 2026)),
    "qb_train_start": 2020,
    "book_prop_seasons": [2023, 2024, 2025],
    "kalshi_taker_fee": "ceil(0.07 * p * (1 - p) * 100) / 100",
    "kalshi_maker_fee": "ceil(0.0175 * p * (1 - p) * 100) / 100",
    "cells": [
        "TT1_HW_80",
        "TT2_HW_85",
        "TT3_CALM_CTRL_80",
        "TT4_DOME_VISITOR_HW_80",
        "TT5_HIGH_TT_HW_80",
        "TT6_HW_VS_CALM_MEAN",
        "QB1_PASS_HW_80",
        "QB2_PASS_HW_85",
        "QB3_PASS_HW_VS_CALM_MEAN",
        "RB1_RUSH_YDS_HW_FLOOR80",
        "RB2_RUSH_ATT_HW_VS_CALM_MEAN",
        "BK1_RECYDS_HW_UNDER_ALL",
        "BK2_RECYDS_HW_UNDER_ALT70",
        "BK3_REC_HW_UNDER_ALL",
        "BK4_RUSHYDS_HW_OVER_ALL",
        "BK5_RECYDS_CALM_CTRL",
        "BK6_RECYDS_HW_VS_CALM_DIFF",
        "BK7_RECYDS_HW_BOOK_ROI",
    ],
}
SPEC_HASH = hashlib.sha256(json.dumps(SPEC, sort_keys=True).encode()).hexdigest()


def kalshi_fee_cent(p: float, coeff: float = 0.07) -> float:
    p = min(max(p, 0.0001), 0.9999)
    return math.ceil(coeff * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def cluster_boot_mean(vals: np.ndarray, clusters: np.ndarray, B: int = 4000, seed: int = 330):
    vals = np.asarray(vals, dtype=float)
    clusters = np.asarray(clusters)
    mask = np.isfinite(vals)
    vals = vals[mask]
    clusters = clusters[mask]
    if len(vals) == 0:
        return {"n": 0, "n_clusters": 0, "est": None, "ci95": [None, None], "p": 1.0}
    uniq, inv = np.unique(clusters, return_inverse=True)
    G = len(uniq)
    est = float(np.mean(vals))
    if G < 2:
        return {"n": int(len(vals)), "n_clusters": int(G), "est": est, "ci95": [None, None], "p": 1.0}
    sums = np.bincount(inv, weights=vals, minlength=G)
    cnts = np.bincount(inv, minlength=G).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    b_est = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1.0)
    lo, hi = np.quantile(b_est, [0.025, 0.975])
    p_le0 = (np.sum(b_est <= 0.0) + 1.0) / (B + 1.0)
    p_ge0 = (np.sum(b_est >= 0.0) + 1.0) / (B + 1.0)
    p_two = float(min(1.0, 2.0 * min(p_le0, p_ge0)))
    return {
        "n": int(len(vals)),
        "n_clusters": int(G),
        "est": round(est, 6),
        "ci95": [round(float(lo), 6), round(float(hi), 6)],
        "p": round(p_two, 6),
    }


def cluster_boot_diff(vals_a: np.ndarray, cl_a: np.ndarray, vals_b: np.ndarray, cl_b: np.ndarray, B: int = 4000, seed: int = 330):
    """Cluster bootstrap of mean(A) - mean(B) over union of (season, week) clusters."""
    va = np.asarray(vals_a, dtype=float)
    ca = np.asarray(cl_a)
    vb = np.asarray(vals_b, dtype=float)
    cb = np.asarray(cl_b)
    ma = np.isfinite(va)
    mb = np.isfinite(vb)
    va, ca = va[ma], ca[ma]
    vb, cb = vb[mb], cb[mb]
    if len(va) == 0 or len(vb) == 0:
        return {"n_a": int(len(va)), "n_b": int(len(vb)), "n_clusters": 0, "est": None, "ci95": [None, None], "p": 1.0}
    uniq = np.unique(np.concatenate([ca, cb]))
    G = len(uniq)
    c2i = {c: i for i, c in enumerate(uniq)}
    ia = np.array([c2i[c] for c in ca], dtype=int)
    ib = np.array([c2i[c] for c in cb], dtype=int)
    sa = np.bincount(ia, weights=va, minlength=G)
    na = np.bincount(ia, minlength=G).astype(float)
    sb = np.bincount(ib, weights=vb, minlength=G)
    nb = np.bincount(ib, minlength=G).astype(float)
    est = float(sa.sum() / na.sum() - sb.sum() / nb.sum())
    if G < 2:
        return {"n_a": int(len(va)), "n_b": int(len(vb)), "n_clusters": int(G), "est": est, "ci95": [None, None], "p": 1.0}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    ba = sa[idx].sum(axis=1)
    bna = na[idx].sum(axis=1)
    bb = sb[idx].sum(axis=1)
    bnb = nb[idx].sum(axis=1)
    valid = (bna > 0) & (bnb > 0)
    b_est = ba[valid] / bna[valid] - bb[valid] / bnb[valid]
    lo, hi = np.quantile(b_est, [0.025, 0.975])
    p_le0 = (np.sum(b_est <= 0.0) + 1.0) / (len(b_est) + 1.0)
    p_ge0 = (np.sum(b_est >= 0.0) + 1.0) / (len(b_est) + 1.0)
    p_two = float(min(1.0, 2.0 * min(p_le0, p_ge0)))
    return {
        "n_a": int(len(va)),
        "n_b": int(len(vb)),
        "n_clusters": int(G),
        "est": round(est, 6),
        "ci95": [round(float(lo), 6), round(float(hi), 6)],
        "p": round(p_two, 6),
    }


def bh_holm_adjust(pvals: list[float]):
    m = len(pvals)
    order = np.argsort(pvals)
    bh = np.empty(m, dtype=float)
    holm = np.empty(m, dtype=float)
    # BH
    prev = 1.0
    for rank_rev in range(m - 1, -1, -1):
        idx = order[rank_rev]
        q = min(prev, pvals[idx] * m / (rank_rev + 1))
        bh[idx] = q
        prev = q
    # Holm
    prev_h = 0.0
    for rank in range(m):
        idx = order[rank]
        qh = min(1.0, max(prev_h, pvals[idx] * (m - rank)))
        holm[idx] = qh
        prev_h = qh
    return [round(float(x), 6) for x in bh], [round(float(x), 6) for x in holm]


def load_games():
    g = pd.read_csv(GAMES_CSV, low_memory=False)
    g = g[g["home_score"].notna() & g["away_score"].notna() & g["total_line"].notna() & g["spread_line"].notna()].copy()
    g["season"] = g["season"].astype(int)
    g["week"] = g["week"].astype(int)
    g["roof_l"] = g["roof"].fillna("").str.lower().str.strip()
    g["is_outdoor"] = g["roof_l"].isin(["outdoors", "open"])
    g["is_indoor"] = g["roof_l"].isin(["dome", "closed"])
    g["wind_n"] = pd.to_numeric(g["wind"], errors="coerce")
    g["temp_n"] = pd.to_numeric(g["temp"], errors="coerce")
    g["cluster"] = g["season"].astype(str) + "-W" + g["week"].astype(str).str.zfill(2)

    # Identify dome-home teams per season (teams whose home games are predominantly indoor)
    home_indoor_rate = g.groupby(["season", "home_team"])["is_indoor"].mean().to_dict()
    g["away_is_dome_team"] = [home_indoor_rate.get((s, t), 0.0) >= 0.75 for s, t in zip(g["season"], g["away_team"])]
    g["home_is_dome_team"] = [home_indoor_rate.get((s, t), 0.0) >= 0.75 for s, t in zip(g["season"], g["home_team"])]
    return g


def run_part_a_team_totals(g: pd.DataFrame):
    # Build team-game rows: home_tt = (total_line + spread_line)/2, away_tt = (total_line - spread_line)/2
    rows = []
    for r in g.itertuples(index=False):
        home_tt = 0.5 * (float(r.total_line) + float(r.spread_line))
        away_tt = 0.5 * (float(r.total_line) - float(r.spread_line))
        rows.append({
            "game_id": r.game_id, "season": r.season, "week": r.week, "cluster": r.cluster,
            "team": r.home_team, "opp": r.away_team, "is_home": 1,
            "actual_pts": float(r.home_score), "implied_tt": home_tt,
            "spread_for_team": float(r.spread_line), "total_line": float(r.total_line),
            "is_outdoor": bool(r.is_outdoor), "is_indoor": bool(r.is_indoor),
            "wind": r.wind_n, "temp": r.temp_n, "is_dome_visitor": False,
        })
        rows.append({
            "game_id": r.game_id, "season": r.season, "week": r.week, "cluster": r.cluster,
            "team": r.away_team, "opp": r.home_team, "is_home": 0,
            "actual_pts": float(r.away_score), "implied_tt": away_tt,
            "spread_for_team": -float(r.spread_line), "total_line": float(r.total_line),
            "is_outdoor": bool(r.is_outdoor), "is_indoor": bool(r.is_indoor),
            "wind": r.wind_n, "temp": r.temp_n, "is_dome_visitor": bool(r.away_is_dome_team),
        })
    tt = pd.DataFrame(rows)
    tt["resid"] = tt["actual_pts"] - tt["implied_tt"]

    # Walk-forward OOS 2016-2025 with expanding train 1999..(s-1)
    oos_dfs = []
    for s in SPEC["tt_oos_seasons"]:
        tr = tt[(tt["season"] >= SPEC["tt_train_start"]) & (tt["season"] < s)]
        te = tt[tt["season"] == s].copy()
        q80 = float(np.quantile(tr["resid"], 0.80))
        q85 = float(np.quantile(tr["resid"], 0.85))
        mu = float(tr["resid"].mean())
        sd = float(tr["resid"].std(ddof=1))
        # Exact train-set hit rates at q80/q85 (accounts for integer point ties!)
        p80_emp = float((tr["resid"] <= q80).mean())
        p85_emp = float((tr["resid"] <= q85).mean())
        te["q80"] = q80
        te["q85"] = q85
        te["p80_fair"] = p80_emp
        te["p85_fair"] = p85_emp
        te["hit80"] = (te["resid"] <= q80).astype(float)
        te["hit85"] = (te["resid"] <= q85).astype(float)
        te["edge80_pp"] = (te["hit80"] - te["p80_fair"]) * 100.0
        te["edge85_pp"] = (te["hit85"] - te["p85_fair"]) * 100.0
        # Also Gaussian threshold check
        g80 = mu + norm.ppf(0.80) * sd
        te["hit80_gauss"] = (te["resid"] <= g80).astype(float)
        te["p80_gauss_fair"] = float((tr["resid"] <= g80).mean())
        te["edge80_gauss_pp"] = (te["hit80_gauss"] - te["p80_gauss_fair"]) * 100.0
        oos_dfs.append(te)
    oos = pd.concat(oos_dfs, ignore_index=True)

    hw = oos[oos["is_outdoor"] & (oos["wind"] >= 15.0)]
    calm = oos[oos["is_outdoor"] & (oos["wind"] < 10.0)]
    dome_vis_hw = hw[hw["is_dome_visitor"]]
    high_tt_hw = hw[hw["implied_tt"] >= 24.0]

    cells = {
        "TT1_HW_80": {
            "desc": "Team-total 80%-band alt-UNDER (outdoor wind>=15, 2016-2025 OOS), hit - p_fair (pp)",
            **cluster_boot_mean(hw["edge80_pp"].values, hw["cluster"].values, B=SPEC["bootstrap_B"], seed=3301),
            "hit_rate": round(float(hw["hit80"].mean()), 4),
            "p_fair": round(float(hw["p80_fair"].mean()), 4),
            "n_games": int(hw["game_id"].nunique()),
        },
        "TT2_HW_85": {
            "desc": "Team-total 85%-band alt-UNDER (outdoor wind>=15, 2016-2025 OOS), hit - p_fair (pp)",
            **cluster_boot_mean(hw["edge85_pp"].values, hw["cluster"].values, B=SPEC["bootstrap_B"], seed=3302),
            "hit_rate": round(float(hw["hit85"].mean()), 4),
            "p_fair": round(float(hw["p85_fair"].mean()), 4),
            "n_games": int(hw["game_id"].nunique()),
        },
        "TT3_CALM_CTRL_80": {
            "desc": "Team-total 80%-band alt-UNDER control (calm outdoor wind<10, 2016-2025 OOS), hit - p_fair (pp)",
            **cluster_boot_mean(calm["edge80_pp"].values, calm["cluster"].values, B=SPEC["bootstrap_B"], seed=3303),
            "hit_rate": round(float(calm["hit80"].mean()), 4),
            "p_fair": round(float(calm["p80_fair"].mean()), 4),
            "n_games": int(calm["game_id"].nunique()),
        },
        "TT4_DOME_VISITOR_HW_80": {
            "desc": "V-385b: Dome-home visitor team-total 80%-band alt-UNDER (outdoor wind>=15, 2016-2025 OOS), hit - p_fair (pp)",
            **cluster_boot_mean(dome_vis_hw["edge80_pp"].values, dome_vis_hw["cluster"].values, B=SPEC["bootstrap_B"], seed=3304),
            "hit_rate": round(float(dome_vis_hw["hit80"].mean()), 4) if len(dome_vis_hw) else None,
            "p_fair": round(float(dome_vis_hw["p80_fair"].mean()), 4) if len(dome_vis_hw) else None,
            "n_games": int(dome_vis_hw["game_id"].nunique()),
        },
        "TT5_HIGH_TT_HW_80": {
            "desc": "High implied team-total (>=24.0) 80%-band alt-UNDER (outdoor wind>=15, 2016-2025 OOS), hit - p_fair (pp)",
            **cluster_boot_mean(high_tt_hw["edge80_pp"].values, high_tt_hw["cluster"].values, B=SPEC["bootstrap_B"], seed=3305),
            "hit_rate": round(float(high_tt_hw["hit80"].mean()), 4) if len(high_tt_hw) else None,
            "p_fair": round(float(high_tt_hw["p80_fair"].mean()), 4) if len(high_tt_hw) else None,
            "n_games": int(high_tt_hw["game_id"].nunique()),
        },
        "TT6_HW_VS_CALM_MEAN": {
            "desc": "Mean team-total residual (actual - implied_tt): outdoor wind>=15 minus calm outdoor wind<10 (pts)",
            **cluster_boot_diff(hw["resid"].values, hw["cluster"].values, calm["resid"].values, calm["cluster"].values, B=SPEC["bootstrap_B"], seed=3306),
            "mean_hw": round(float(hw["resid"].mean()), 3),
            "mean_calm": round(float(calm["resid"].mean()), 3),
        },
    }

    # Season-by-season breakdown for TT1_HW_80
    by_season = {}
    for s, df_s in hw.groupby("season"):
        by_season[int(s)] = {
            "n_team_games": int(len(df_s)),
            "n_games": int(df_s["game_id"].nunique()),
            "edge80_pp": round(float(df_s["edge80_pp"].mean()), 2),
            "mean_resid": round(float(df_s["resid"].mean()), 2),
        }

    # V-308a locked spec curve for Team-Total alt-UNDER
    spec_curve = []
    for w_thr in [12.0, 14.0, 15.0, 16.0, 18.0]:
        for q_lvl in [0.75, 0.80, 0.85, 0.90]:
            for method in ["emp", "gauss"]:
                # compute OOS edge
                vals_sc, cls_sc = [], []
                for s in SPEC["tt_oos_seasons"]:
                    tr = tt[(tt["season"] >= SPEC["tt_train_start"]) & (tt["season"] < s)]
                    te = tt[(tt["season"] == s) & tt["is_outdoor"] & (tt["wind"] >= w_thr)]
                    if len(te) == 0:
                        continue
                    if method == "emp":
                        thr = float(np.quantile(tr["resid"], q_lvl))
                    else:
                        thr = float(tr["resid"].mean() + norm.ppf(q_lvl) * tr["resid"].std(ddof=1))
                    pf = float((tr["resid"] <= thr).mean())
                    vals_sc.extend(((te["resid"] <= thr).astype(float) - pf) * 100.0)
                    cls_sc.extend(te["cluster"].values)
                st = cluster_boot_mean(np.array(vals_sc), np.array(cls_sc), B=1000, seed=3399)
                spec_curve.append({
                    "wind_ge": w_thr, "q": q_lvl, "method": method,
                    "n": st["n"], "est_pp": st["est"], "ci95": st["ci95"],
                    "clears_0": bool(st["ci95"][0] is not None and st["ci95"][0] > 0),
                })

    n_sc = len(spec_curve)
    n_pos = sum(1 for x in spec_curve if x["est_pp"] is not None and x["est_pp"] > 0)
    n_clr = sum(1 for x in spec_curve if x["clears_0"])
    sc_summary = {
        "n_specs": n_sc,
        "pct_positive": round(100.0 * n_pos / max(n_sc, 1), 1),
        "pct_clear_0": round(100.0 * n_clr / max(n_sc, 1), 1),
        "v308a_pass": bool(n_pos / max(n_sc, 1) >= 0.75 and n_clr / max(n_sc, 1) >= 0.25),
        "specs": spec_curve,
    }
    return cells, by_season, sc_summary


def run_part_b_qb_rb_substitution(g: pd.DataFrame):
    # Load nfl_week_2020..2025.csv and aggregate to team-game passing & rushing totals
    wk_dfs = []
    for yr in range(2020, 2026):
        f = ROOT / f"data/raw/nfl_week_{yr}.csv"
        if not f.exists():
            continue
        df = pd.read_csv(f, low_memory=False)
        cols_keep = [c for c in ["season", "week", "game_id", "team", "opponent_team", "passing_yards", "attempts", "completions", "rushing_yards", "carries"] if c in df.columns]
        wk_dfs.append(df[cols_keep])
    wk = pd.concat(wk_dfs, ignore_index=True)
    # Normalize team column name if recent_team vs team
    if "team" not in wk.columns and "recent_team" in wk.columns:
        wk["team"] = wk["recent_team"]
    agg = wk.groupby(["season", "week", "team"], as_index=False).agg(
        pass_yds=("passing_yards", "sum"),
        pass_att=("attempts", "sum"),
        rush_yds=("rushing_yards", "sum"),
        rush_att=("carries", "sum"),
    )

    # Build team-game table from g (2020-2025)
    g20 = g[g["season"] >= 2020].copy()
    trows = []
    for r in g20.itertuples(index=False):
        home_tt = 0.5 * (float(r.total_line) + float(r.spread_line))
        away_tt = 0.5 * (float(r.total_line) - float(r.spread_line))
        trows.append({
            "game_id": r.game_id, "season": r.season, "week": r.week, "cluster": r.cluster,
            "team": r.home_team, "opp": r.away_team, "implied_tt": home_tt,
            "spread_for_team": float(r.spread_line), "total_line": float(r.total_line),
            "is_outdoor": bool(r.is_outdoor), "wind": r.wind_n,
        })
        trows.append({
            "game_id": r.game_id, "season": r.season, "week": r.week, "cluster": r.cluster,
            "team": r.away_team, "opp": r.home_team, "implied_tt": away_tt,
            "spread_for_team": -float(r.spread_line), "total_line": float(r.total_line),
            "is_outdoor": bool(r.is_outdoor), "wind": r.wind_n,
        })
    tg = pd.DataFrame(trows).merge(agg, on=["season", "week", "team"], how="inner")
    tg = tg.sort_values(["team", "season", "week"]).reset_index(drop=True)

    # Leak-free rolling prior team averages (strictly shifted by 1 game within team history)
    for col in ["pass_yds", "rush_yds", "rush_att"]:
        tg[f"prior_{col}"] = tg.groupby("team")[col].transform(lambda s: s.shift(1).ewm(halflife=6, min_periods=2).mean())

    tg = tg.dropna(subset=["prior_pass_yds", "prior_rush_yds", "prior_rush_att"]).copy()

    # Expanding-window walk-forward OLS for OOS seasons 2021-2025
    oos_dfs = []
    for s in SPEC["qb_oos_seasons"]:
        tr = tg[(tg["season"] >= SPEC["qb_train_start"]) & (tg["season"] < s)].copy()
        te = tg[tg["season"] == s].copy()

        # Pass yards OLS: pass_yds ~ 1 + implied_tt + spread_for_team + prior_pass_yds
        X_tr = np.column_stack([np.ones(len(tr)), tr["implied_tt"], tr["spread_for_team"], tr["prior_pass_yds"]])
        X_te = np.column_stack([np.ones(len(te)), te["implied_tt"], te["spread_for_team"], te["prior_pass_yds"]])
        beta_p, *_ = np.linalg.lstsq(X_tr, tr["pass_yds"].values, rcond=None)
        tr_rp = tr["pass_yds"].values - X_tr @ beta_p
        te_rp = te["pass_yds"].values - X_te @ beta_p
        q80_p = float(np.quantile(tr_rp, 0.80))
        q85_p = float(np.quantile(tr_rp, 0.85))
        pf80_p = float((tr_rp <= q80_p).mean())
        pf85_p = float((tr_rp <= q85_p).mean())
        te["r_pass"] = te_rp
        te["pass_hit80"] = (te_rp <= q80_p).astype(float)
        te["pass_hit85"] = (te_rp <= q85_p).astype(float)
        te["pass_edge80_pp"] = (te["pass_hit80"] - pf80_p) * 100.0
        te["pass_edge85_pp"] = (te["pass_hit85"] - pf85_p) * 100.0

        # Rush yards OLS: rush_yds ~ 1 + implied_tt + spread_for_team + prior_rush_yds
        Xr_tr = np.column_stack([np.ones(len(tr)), tr["implied_tt"], tr["spread_for_team"], tr["prior_rush_yds"]])
        Xr_te = np.column_stack([np.ones(len(te)), te["implied_tt"], te["spread_for_team"], te["prior_rush_yds"]])
        beta_r, *_ = np.linalg.lstsq(Xr_tr, tr["rush_yds"].values, rcond=None)
        tr_rr = tr["rush_yds"].values - Xr_tr @ beta_r
        te_rr = te["rush_yds"].values - Xr_te @ beta_r
        q20_r = float(np.quantile(tr_rr, 0.20))
        pf80_r = float((tr_rr >= q20_r).mean())
        te["r_rush"] = te_rr
        te["rush_floor80_hit"] = (te_rr >= q20_r).astype(float)
        te["rush_floor80_edge_pp"] = (te["rush_floor80_hit"] - pf80_r) * 100.0

        # Rush attempts OLS: rush_att ~ 1 + implied_tt + spread_for_team + prior_rush_att
        Xa_tr = np.column_stack([np.ones(len(tr)), tr["implied_tt"], tr["spread_for_team"], tr["prior_rush_att"]])
        Xa_te = np.column_stack([np.ones(len(te)), te["implied_tt"], te["spread_for_team"], te["prior_rush_att"]])
        beta_a, *_ = np.linalg.lstsq(Xa_tr, tr["rush_att"].values, rcond=None)
        te["r_rush_att"] = te["rush_att"].values - Xa_te @ beta_a

        oos_dfs.append(te)

    oos = pd.concat(oos_dfs, ignore_index=True)
    hw = oos[oos["is_outdoor"] & (oos["wind"] >= 15.0)]
    calm = oos[oos["is_outdoor"] & (oos["wind"] < 10.0)]

    cells = {
        "QB1_PASS_HW_80": {
            "desc": "Team passing yards 80%-band alt-UNDER (outdoor wind>=15, 2021-2025 OOS), hit - p_fair (pp)",
            **cluster_boot_mean(hw["pass_edge80_pp"].values, hw["cluster"].values, B=SPEC["bootstrap_B"], seed=3307),
            "hit_rate": round(float(hw["pass_hit80"].mean()), 4),
            "n_games": int(hw["game_id"].nunique()),
        },
        "QB2_PASS_HW_85": {
            "desc": "Team passing yards 85%-band alt-UNDER (outdoor wind>=15, 2021-2025 OOS), hit - p_fair (pp)",
            **cluster_boot_mean(hw["pass_edge85_pp"].values, hw["cluster"].values, B=SPEC["bootstrap_B"], seed=3308),
            "hit_rate": round(float(hw["pass_hit85"].mean()), 4),
            "n_games": int(hw["game_id"].nunique()),
        },
        "QB3_PASS_HW_VS_CALM_MEAN": {
            "desc": "Mean team passing-yards residual: outdoor wind>=15 minus calm outdoor wind<10 (yards)",
            **cluster_boot_diff(hw["r_pass"].values, hw["cluster"].values, calm["r_pass"].values, calm["cluster"].values, B=SPEC["bootstrap_B"], seed=3309),
            "mean_hw": round(float(hw["r_pass"].mean()), 2),
            "mean_calm": round(float(calm["r_pass"].mean()), 2),
        },
        "RB1_RUSH_YDS_HW_FLOOR80": {
            "desc": "V-385a: Team rushing yards 80%-band YES alt-floor (outdoor wind>=15, 2021-2025 OOS), hit - p_fair (pp)",
            **cluster_boot_mean(hw["rush_floor80_edge_pp"].values, hw["cluster"].values, B=SPEC["bootstrap_B"], seed=3310),
            "hit_rate": round(float(hw["rush_floor80_hit"].mean()), 4),
            "n_games": int(hw["game_id"].nunique()),
        },
        "RB2_RUSH_ATT_HW_VS_CALM_MEAN": {
            "desc": "V-385a: Mean team rushing-attempts residual: outdoor wind>=15 minus calm outdoor wind<10 (carries)",
            **cluster_boot_diff(hw["r_rush_att"].values, hw["cluster"].values, calm["r_rush_att"].values, calm["cluster"].values, B=SPEC["bootstrap_B"], seed=3311),
            "mean_hw": round(float(hw["r_rush_att"].mean()), 2),
            "mean_calm": round(float(calm["r_rush_att"].mean()), 2),
        },
    }

    by_season = {}
    for s, df_s in hw.groupby("season"):
        by_season[int(s)] = {
            "n_team_games": int(len(df_s)),
            "pass_edge80_pp": round(float(df_s["pass_edge80_pp"].mean()), 2),
            "mean_r_pass": round(float(df_s["r_pass"].mean()), 1),
            "rush_floor80_pp": round(float(df_s["rush_floor80_edge_pp"].mean()), 2),
            "mean_r_rush_att": round(float(df_s["r_rush_att"].mean()), 2),
        }
    return cells, by_season


def run_part_c_closing_book_props():
    p = pd.read_parquet(PROPS_PARQUET)
    p = p[p["nfl_season"].isin(SPEC["book_prop_seasons"])].copy()
    p = p[p["y"].notna() & p["market_p"].notna()].copy()
    p["is_outdoor"] = (p["roof_outdoors"] == 1) | (p["roof_open"] == 1)
    p["cluster"] = p["nfl_season"].astype(int).astype(str) + "-W" + p["target_week"].astype(int).astype(str).str.zfill(2)
    p["under_y"] = 1.0 - p["y"].astype(float)
    p["under_p"] = 1.0 - p["market_p"].astype(float)
    p["under_edge_pp"] = (p["under_y"] - p["under_p"]) * 100.0
    p["over_edge_pp"] = (p["y"].astype(float) - p["market_p"].astype(float)) * 100.0

    # Real closing sportsbook UNDER ROI using actual_under_decimal (fallback under_decimal)
    udec = p["actual_under_decimal"].fillna(p["under_decimal"])
    p["under_roi_pct"] = np.where(udec.notna() & (udec > 1.0), np.where(p["under_y"] == 1.0, (udec - 1.0) * 100.0, -100.0), np.nan)

    out = p[p["is_outdoor"]]
    hw = out[out["wind_ge15"] == 1]
    calm = out[out["wind_mph"] < 10.0]

    hw_recyds = hw[hw["market"] == "player_reception_yds"]
    hw_recyds_alt70 = hw_recyds[hw_recyds["under_p"] >= 0.70]
    hw_rec = hw[hw["market"] == "player_receptions"]
    hw_rush = hw[hw["market"] == "player_rush_yds"]
    calm_recyds = calm[calm["market"] == "player_reception_yds"]

    cells = {
        "BK1_RECYDS_HW_UNDER_ALL": {
            "desc": "Closing book WR receiving_yds UNDER (outdoor wind>=15, 2023-2025): hit - no_vig_p (pp)",
            **cluster_boot_mean(hw_recyds["under_edge_pp"].values, hw_recyds["cluster"].values, B=SPEC["bootstrap_B"], seed=3312),
            "hit_rate": round(float(hw_recyds["under_y"].mean()), 4),
            "mean_under_p": round(float(hw_recyds["under_p"].mean()), 4),
        },
        "BK2_RECYDS_HW_UNDER_ALT70": {
            "desc": "Closing book WR receiving_yds alt-UNDER (under_p>=0.70, outdoor wind>=15, 2023-2025): hit - no_vig_p (pp)",
            **cluster_boot_mean(hw_recyds_alt70["under_edge_pp"].values, hw_recyds_alt70["cluster"].values, B=SPEC["bootstrap_B"], seed=3313),
            "hit_rate": round(float(hw_recyds_alt70["under_y"].mean()), 4) if len(hw_recyds_alt70) else None,
            "mean_under_p": round(float(hw_recyds_alt70["under_p"].mean()), 4) if len(hw_recyds_alt70) else None,
        },
        "BK3_REC_HW_UNDER_ALL": {
            "desc": "Closing book receptions UNDER (outdoor wind>=15, 2023-2025): hit - no_vig_p (pp)",
            **cluster_boot_mean(hw_rec["under_edge_pp"].values, hw_rec["cluster"].values, B=SPEC["bootstrap_B"], seed=3314),
            "hit_rate": round(float(hw_rec["under_y"].mean()), 4),
            "mean_under_p": round(float(hw_rec["under_p"].mean()), 4),
        },
        "BK4_RUSHYDS_HW_OVER_ALL": {
            "desc": "V-385a: Closing book rush_yds OVER (outdoor wind>=15, 2023-2025): hit - no_vig_p (pp)",
            **cluster_boot_mean(hw_rush["over_edge_pp"].values, hw_rush["cluster"].values, B=SPEC["bootstrap_B"], seed=3315),
            "hit_rate": round(float(hw_rush["y"].mean()), 4),
            "mean_over_p": round(float(hw_rush["market_p"].mean()), 4),
        },
        "BK5_RECYDS_CALM_CTRL": {
            "desc": "Closing book WR receiving_yds UNDER control (calm outdoor wind<10, 2023-2025): hit - no_vig_p (pp)",
            **cluster_boot_mean(calm_recyds["under_edge_pp"].values, calm_recyds["cluster"].values, B=SPEC["bootstrap_B"], seed=3316),
            "hit_rate": round(float(calm_recyds["under_y"].mean()), 4),
            "mean_under_p": round(float(calm_recyds["under_p"].mean()), 4),
        },
        "BK6_RECYDS_HW_VS_CALM_DIFF": {
            "desc": "Closing book WR receiving_yds UNDER edge diff: outdoor wind>=15 minus calm outdoor wind<10 (pp)",
            **cluster_boot_diff(hw_recyds["under_edge_pp"].values, hw_recyds["cluster"].values, calm_recyds["under_edge_pp"].values, calm_recyds["cluster"].values, B=SPEC["bootstrap_B"], seed=3317),
        },
        "BK7_RECYDS_HW_BOOK_ROI": {
            "desc": "Closing book WR receiving_yds UNDER real-odds ROI (outdoor wind>=15, 2023-2025) (%)",
            **cluster_boot_mean(hw_recyds["under_roi_pct"].values, hw_recyds["cluster"].values, B=SPEC["bootstrap_B"], seed=3318),
        },
    }

    by_season = {}
    for s, df_s in hw_recyds.groupby("nfl_season"):
        by_season[int(s)] = {
            "n": int(len(df_s)),
            "under_edge_pp": round(float(df_s["under_edge_pp"].mean()), 2),
            "under_roi_pct": round(float(df_s["under_roi_pct"].dropna().mean()), 2),
        }
    return cells, by_season


def run_part_d_kalshi_microstructure():
    con = sqlite3.connect(f"file:{SNAPSHOTS_DB}?mode=ro", uri=True)
    out = {}
    for series in ["KXNFLTOTAL", "KXNFLSPREAD", "KXNFLPASSYDS", "KXNFLRECYDS", "KXNFLREC", "KXNFLRSHYDS"]:
        rows = con.execute(
            "SELECT yes_bid, yes_ask, no_bid, no_ask FROM kalshi_ladder_snapshot WHERE ticker LIKE ?",
            (series + "%",),
        ).fetchall()
        hs_80 = []
        hs_all = []
        for yb, ya, nb, na in rows:
            if yb is None or ya is None:
                continue
            yb, ya = float(yb), float(ya)
            if ya > 1.5:
                yb, ya = yb / 100.0, ya / 100.0
            if 0.01 <= yb <= ya <= 0.99:
                mid = 0.5 * (yb + ya)
                hs = 0.5 * (ya - yb)
                hs_all.append(hs)
                if (0.75 <= mid <= 0.90) or (0.10 <= mid <= 0.25):
                    hs_80.append(hs)
        med_hs80 = float(np.median(hs_80)) if hs_80 else None
        mean_hs80 = float(np.mean(hs_80)) if hs_80 else None
        # At p=0.80, taker fee = ceil(0.07*0.80*0.20*100)/100 = 0.02 (2.0c!), maker fee = ceil(0.0175*0.16*100)/100 = 0.01 (1.0c!)
        t_fee_80 = kalshi_fee_cent(0.80, 0.07)
        m_fee_80 = kalshi_fee_cent(0.80, 0.0175)
        be_taker_pp = round((med_hs80 + t_fee_80) * 100.0, 2) if med_hs80 is not None else None
        be_maker_pp = round(m_fee_80 * 100.0, 2)
        out[series] = {
            "n_rows": len(rows),
            "n_band_75_90": len(hs_80),
            "median_half_spread_80_c": round(med_hs80 * 100.0, 2) if med_hs80 is not None else None,
            "mean_half_spread_80_c": round(mean_hs80 * 100.0, 2) if mean_hs80 is not None else None,
            "taker_fee_at_80_c": round(t_fee_80 * 100.0, 2),
            "maker_fee_at_80_c": round(m_fee_80 * 100.0, 2),
            "breakeven_taker_pp": be_taker_pp,
            "breakeven_maker_zero_adverse_pp": be_maker_pp,
        }
    con.close()
    return out


def main():
    g = load_games()
    tt_cells, tt_by_season, tt_sc = run_part_a_team_totals(g)
    qb_cells, qb_by_season = run_part_b_qb_rb_substitution(g)
    bk_cells, bk_by_season = run_part_c_closing_book_props()
    kalshi_micro = run_part_d_kalshi_microstructure()

    all_cells = {}
    all_cells.update(tt_cells)
    all_cells.update(qb_cells)
    all_cells.update(bk_cells)

    cell_names = SPEC["cells"]
    pvals = [all_cells[c]["p"] for c in cell_names]
    bh_q, holm_p = bh_holm_adjust(pvals)
    for c, q, hp in zip(cell_names, bh_q, holm_p):
        all_cells[c]["q_bh"] = q
        all_cells[c]["p_holm"] = hp

    results = {
        "exp": 330,
        "idea": SPEC["idea"],
        "spec_sha256": SPEC_HASH,
        "n_cells": len(cell_names),
        "cells": all_cells,
        "part_a_tt_by_season": tt_by_season,
        "part_a_tt_spec_curve_v308a": tt_sc,
        "part_b_qb_by_season": qb_by_season,
        "part_c_book_recyds_by_season": bk_by_season,
        "part_d_kalshi_microstructure": kalshi_micro,
    }
    OUT_JSON.write_text(json.dumps(results, indent=2))

    # Print compact summary table
    print(f"=== EXP 330 SUMMARY (N_cells={len(cell_names)}, spec_sha={SPEC_HASH[:12]}) ===")
    for c in cell_names:
        r = all_cells[c]
        n_str = f"n={r.get('n', f'{r.get("n_a")}/{r.get("n_b")}')}"
        print(f"{c:28s} | {n_str:10s} | cl={r['n_clusters']:3d} | est={str(r['est']):8s} | CI95={r['ci95']} | p={r['p']:.4f} | BH={r['q_bh']:.4f} | Holm={r['p_holm']:.4f}")

    print("\n=== PART A TT1 BY SEASON (2016-2025) ===")
    pos_s = sum(1 for v in tt_by_season.values() if v["edge80_pp"] > 0)
    print(f"Positive seasons: {pos_s}/{len(tt_by_season)}")
    for s, v in sorted(tt_by_season.items()):
        print(f"  {s}: n_tg={v['n_team_games']:2d} ({v['n_games']:2d}g) | edge80={v['edge80_pp']:+.2f}pp | mean_resid={v['mean_resid']:+.2f}pts")

    print(f"\n=== V-308a SPEC CURVE (Team-Total Alt-UNDER) ===")
    print(f"specs={tt_sc['n_specs']} | pct_pos={tt_sc['pct_positive']}% | pct_clear_0={tt_sc['pct_clear_0']}% | V-308a pass={tt_sc['v308a_pass']}")

    print("\n=== PART B QB/RB BY SEASON (2021-2025) ===")
    for s, v in sorted(qb_by_season.items()):
        print(f"  {s}: n_tg={v['n_team_games']:2d} | pass_edge80={v['pass_edge80_pp']:+.2f}pp (r_pass={v['mean_r_pass']:+.1f}y) | rush_flr80={v['rush_floor80_pp']:+.2f}pp (r_att={v['mean_r_rush_att']:+.2f})")

    print("\n=== PART C CLOSING BOOK WR REC_YDS BY SEASON (2023-2025) ===")
    for s, v in sorted(bk_by_season.items()):
        print(f"  {s}: n={v['n']:3d} | under_edge={v['under_edge_pp']:+.2f}pp | book_roi={v['under_roi_pct']:+.2f}%")

    print("\n=== PART D REAL KALSHI 2026 MICROSTRUCTURE (75-90c BAND) ===")
    for ser, v in kalshi_micro.items():
        print(f"  {ser:13s}: n80={v['n_band_75_90']:5d} | med_hs={v['median_half_spread_80_c']}c | mean_hs={v['mean_half_spread_80_c']}c | taker_BE={v['breakeven_taker_pp']}pp | maker_BE={v['breakeven_maker_zero_adverse_pp']}pp")


if __name__ == "__main__":
    main()
