#!/usr/bin/env python3
"""Exp 329: NFL Lowered Rush/Rec Yards & Receptions YES Alt-Rung Concavity,
Zero-Inflated Hurdle-Gamma Model & Real Kalshi Ask/Fee Calibration
(2023-2025 Multi-Season Walk-Forward OOS + 91 Settled 2026 Games / 24 ET Dates).

Research only. Paper money only. Read-only SQLite URI (?mode=ro).
Zero live wiring, zero orders, zero external sends.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sqlite3
import unicodedata
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.special import gammaincc, ndtr
from sklearn.linear_model import LogisticRegression

ROOT = "/workspace/master-betting"
OUT_DIR = os.path.join(ROOT, "research/strategy_lab")
OUT_JSON = os.path.join(OUT_DIR, "exp329_nfl_hurdle_gamma_alt_rungs.json")
OUT_MD = os.path.join(OUT_DIR, "exp329_nfl_hurdle_gamma_alt_rungs.md")

CLEAN_PATH = os.path.join(ROOT, "research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet")
MASTER_DB = os.path.join(ROOT, "data/master.db")
GAMES_CSV = os.path.join(ROOT, "data/raw/nfl_games.csv")
WEEK_2026 = os.path.join(ROOT, "data/raw/nfl_week_2026.csv")
SNAP_2026 = os.path.join(ROOT, "data/raw/nfl_v2/snap_counts_2026.csv")
ROSTER_2026 = os.path.join(ROOT, "data/raw/nfl_v4/roster_weekly_2026.csv")

SPEC = {
    "exp": 329,
    "seed": 329,
    "bootstrap_B": 1000,
    "markets": ["player_rush_yds", "player_reception_yds", "player_receptions"],
    "hist_folds": [
        {"name": "F1_2024", "train": [2023], "test": [2024]},
        {"name": "F2_2025", "train": [2023, 2024], "test": [2025]},
    ],
    "kalshi_2026_weeks": [8, 15],
    "max_spread": 0.05,
    "taker_fee_formula": "ceil(0.07 * p * (1 - p) * 100) / 100",
    "cells": [
        "H1_LOW_ALL_HG_vs_B1",
        "H2_HIGH_ALL_HG_vs_B1",
        "H3_LOW_ALL_HG_vs_GAUSS",
        "H4_LOW_HIGHFLOOR_HG_vs_B1",
        "K1_YES_ALL_65_90",
        "K2_YES_RUSH_65_90",
        "K3_YES_REC_YDS_65_90",
        "K4_YES_RECEPTIONS_65_90",
        "K5_YES_ALL_50_65",
        "K6_YES_ALL_35_50",
        "K7_YES_ALL_15_35",
        "K8_YES_ALL_05_15",
        "K9_YES_DEEP_LOWERED_R3PLUS",
        "K10_YES_HG_EDGE_GE3_65_90",
        "K11_YES_HG_EDGE_GE5_35_70",
        "K12_YES_LOW_ZERO_MASS_65_90",
        "K13_NO_ALL_65_90",
        "K14_NO_RUSH_65_90",
        "K15_NO_REC_YDS_65_90",
        "K16_NO_HIGH_ZERO_MASS_15_35",
    ],
}
SPEC_HASH = hashlib.sha256(json.dumps(SPEC, sort_keys=True).encode()).hexdigest()


def taker_fee(p: np.ndarray) -> np.ndarray:
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def norm_n(s: str) -> str:
    if not isinstance(s, str):
        return ""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"[^a-z0-9 ]+", " ", s.lower()).strip()
    return re.sub(r"\s+", " ", s)


def norm_base(s: str) -> str:
    n = norm_n(s)
    return re.sub(r"\b(jr|sr|ii|iii|iv|v)\b$", "", n).strip()


def brier(y: np.ndarray, p: np.ndarray) -> np.ndarray:
    return (y - p) ** 2


def logloss(y: np.ndarray, p: np.ndarray) -> np.ndarray:
    pc = np.clip(p, 1e-5, 1.0 - 1e-5)
    return -(y * np.log(pc) + (1.0 - y) * np.log(1.0 - pc))


def cluster_boot_mean(vals: np.ndarray, clusters: np.ndarray, B: int = 1000, seed: int = 329):
    vals = np.asarray(vals, dtype=float)
    clusters = np.asarray(clusters)
    uniq, inv = np.unique(clusters, return_inverse=True)
    G = len(uniq)
    if G < 2 or len(vals) == 0:
        return {"est": float(np.mean(vals)) if len(vals) else None, "ci": [None, None], "p": 1.0, "n_clusters": int(G)}
    sums = np.bincount(inv, weights=vals, minlength=G)
    cnts = np.bincount(inv, minlength=G).astype(float)
    est = float(sums.sum() / cnts.sum())
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    b_sums = sums[idx].sum(axis=1)
    b_cnts = cnts[idx].sum(axis=1)
    b_est = b_sums / np.maximum(b_cnts, 1.0)
    lo, hi = np.quantile(b_est, [0.025, 0.975])
    # two-sided bootstrap p-value around 0
    p_le0 = (np.sum(b_est <= 0.0) + 1.0) / (B + 1.0)
    p_ge0 = (np.sum(b_est >= 0.0) + 1.0) / (B + 1.0)
    p_two = float(min(1.0, 2.0 * min(p_le0, p_ge0)))
    return {"est": est, "ci": [float(lo), float(hi)], "p": p_two, "n_clusters": int(G)}


def cluster_boot_roi(y: np.ndarray, ask: np.ndarray, clusters: np.ndarray, B: int = 1000, seed: int = 329):
    y = np.asarray(y, dtype=float)
    ask = np.asarray(ask, dtype=float)
    cost = ask + taker_fee(ask)
    pnl = y - cost
    clusters = np.asarray(clusters)
    uniq, inv = np.unique(clusters, return_inverse=True)
    G = len(uniq)
    if G < 2 or len(y) == 0:
        roi = float(pnl.sum() / cost.sum()) if cost.sum() > 0 else None
        return {"roi": roi, "ci": [None, None], "p": 1.0, "n_clusters": int(G)}
    p_sums = np.bincount(inv, weights=pnl, minlength=G)
    c_sums = np.bincount(inv, weights=cost, minlength=G)
    roi = float(p_sums.sum() / c_sums.sum())
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    b_roi = p_sums[idx].sum(axis=1) / np.maximum(c_sums[idx].sum(axis=1), 1e-9)
    lo, hi = np.quantile(b_roi, [0.025, 0.975])
    p_le0 = (np.sum(b_roi <= 0.0) + 1.0) / (B + 1.0)
    p_ge0 = (np.sum(b_roi >= 0.0) + 1.0) / (B + 1.0)
    p_two = float(min(1.0, 2.0 * min(p_le0, p_ge0)))
    return {"roi": roi, "ci": [float(lo), float(hi)], "p": p_two, "n_clusters": int(G)}


def bh_holm(pvals: list[float]):
    m = len(pvals)
    order = np.argsort(pvals)
    # BH
    bh = np.empty(m, dtype=float)
    prev = 1.0
    for rank_rev in range(m - 1, -1, -1):
        idx = order[rank_rev]
        q = min(prev, pvals[idx] * m / (rank_rev + 1))
        bh[idx] = q
        prev = q
    # Holm
    holm = np.empty(m, dtype=float)
    prev_h = 0.0
    for rank in range(m):
        idx = order[rank]
        h = max(prev_h, min(1.0, pvals[idx] * (m - rank)))
        holm[idx] = h
        prev_h = h
    return bh.tolist(), holm.tolist()


def gamma_surv(line: np.ndarray, k: float, scale: np.ndarray) -> np.ndarray:
    x = np.maximum(line, 0.0) / np.maximum(scale, 1e-6)
    return gammaincc(k, x)


def fit_hurdle_gamma_market(train_df: pd.DataFrame):
    """Fit zero-mass logistic p0(x), Gamma shape k, and Gaussian CV_g on training fold."""
    # Deduplicate to player-game level for actual distribution fitting
    pg = train_df.drop_duplicates(subset=["gid", "pid"]).copy()
    feat_cols = ["modal_line", "snap_pct_ewm5", "targets_ewm5", "carries_ewm5"]
    for c in feat_cols:
        if c not in pg.columns:
            pg[c] = 0.0
    X = pg[feat_cols].fillna(0.0).values
    y_zero = (pg["actual"].values <= 0.0).astype(int)
    if y_zero.sum() >= 5 and (len(y_zero) - y_zero.sum()) >= 5:
        clf = LogisticRegression(C=0.5, max_iter=500)
        clf.fit(X, y_zero)
    else:
        clf = None
        p0_const = float(y_zero.mean()) if len(y_zero) else 0.05

    # Positive part: fit Gamma shape k & scale-multiplier alpha where scale = alpha * modal_line / k
    # anchored so S_HG(modal_line) matches empirical hit rate near modal_line
    pos = pg[pg["actual"] > 0.0].copy()
    ratios = pos["actual"].values / np.maximum(pos["modal_line"].values, 1.0)
    ratios = ratios[(ratios > 0) & (ratios < 8.0)]
    mean_r = float(np.mean(ratios)) if len(ratios) else 1.0
    var_r = float(np.var(ratios)) if len(ratios) else 0.5
    k_mom = max(0.8, min(15.0, (mean_r ** 2) / max(var_r, 0.05)))

    # Refine (k, alpha) directly on training contracts Brier score (strictly in-sample!)
    lines = train_df["line"].values.astype(float)
    modals = np.maximum(train_df["modal_line"].values.astype(float), 1.0)
    y_tr = train_df["y"].values.astype(float)
    X_tr = train_df[feat_cols].fillna(0.0).values
    p0_tr = clf.predict_proba(X_tr)[:, 1] if clf is not None else np.full(len(train_df), p0_const)

    # Fit alpha for a given k so mean predicted p at modal matches empirical
    def loss_k(k_val):
        # Solve scale = alpha * modal / k_val; median of Gamma(k, 1) ~ k - 1/3
        # Anchor scale so that (1 - p0) * S_gamma(modal; k, scale) ~ 0.50 -> approximate scale = modal / max(k - 0.33, 0.4)
        scale = modals / max(k_val - 0.33, 0.4)
        p_hat = (1.0 - p0_tr) * gamma_surv(lines, k_val, scale)
        return float(np.mean((y_tr - p_hat) ** 2))

    res_k = minimize_scalar(loss_k, bounds=(0.8, 12.0), method="bounded")
    k_opt = float(res_k.x)

    # Also fit alpha multiplier around modal anchor
    def loss_alpha(alpha):
        scale = alpha * modals / max(k_opt - 0.33, 0.4)
        p_hat = (1.0 - p0_tr) * gamma_surv(lines, k_opt, scale)
        return float(np.mean((y_tr - p_hat) ** 2))

    res_a = minimize_scalar(loss_alpha, bounds=(0.6, 1.6), method="bounded")
    alpha_opt = float(res_a.x)

    # Fit naive Gaussian CV_g on training contracts: p_gauss = 1 - Phi((line - modal) / (cv * modal))
    def loss_cv(cv):
        z = (lines - modals) / np.maximum(cv * modals, 1.0)
        p_g = 1.0 - ndtr(z)
        return float(np.mean((y_tr - p_g) ** 2))

    res_cv = minimize_scalar(loss_cv, bounds=(0.15, 1.5), method="bounded")
    cv_opt = float(res_cv.x)

    return {
        "clf": clf,
        "p0_const": float(y_zero.mean()) if len(y_zero) else 0.05,
        "k": k_opt,
        "alpha": alpha_opt,
        "cv_gauss": cv_opt,
        "k_mom": k_mom,
        "feat_cols": feat_cols,
        "n_train": int(len(train_df)),
        "zero_rate_train": float(y_zero.mean()),
    }


def predict_hurdle_gamma(model: dict, df: pd.DataFrame):
    feat_cols = model["feat_cols"]
    X = np.column_stack([df[c].fillna(0.0).values if c in df.columns else np.zeros(len(df)) for c in feat_cols])
    p0 = model["clf"].predict_proba(X)[:, 1] if model["clf"] is not None else np.full(len(df), model["p0_const"])
    lines = df["line"].values.astype(float)
    modals = np.maximum(df["modal_line"].values.astype(float), 1.0)
    k = model["k"]
    scale = model["alpha"] * modals / max(k - 0.33, 0.4)
    p_hg = np.clip((1.0 - p0) * gamma_surv(lines, k, scale), 1e-4, 1.0 - 1e-4)
    z = (lines - modals) / np.maximum(model["cv_gauss"] * modals, 1.0)
    p_gauss = np.clip(1.0 - ndtr(z), 1e-4, 1.0 - 1e-4)
    return p_hg, p_gauss, p0


def load_2026_kalshi_full_ladder(models_23_25: dict):
    """Load ALL spread<=0.05 pregame Kalshi rungs for weeks 8-15 across rush_yds, rec_yds, receptions."""
    games = pd.read_csv(GAMES_CSV, low_memory=False)
    games = games[(games["season"] == 2026) & (games["game_type"] == "REG")].copy()
    games["week"] = pd.to_numeric(games["week"], errors="coerce")
    g = games[(games["week"] >= 8) & (games["week"] <= 15)].copy()
    g["espn"] = g["espn"].astype(str)
    # Kickoff UTC
    if "gameday" in g.columns and "gametime" in g.columns:
        dt_str = g["gameday"].astype(str) + " " + g["gametime"].astype(str).fillna("13:00")
        g["kickoff_utc"] = pd.to_datetime(dt_str, errors="coerce").dt.tz_localize("America/New_York", nonexistent="shift_forward", ambiguous="NaT").dt.tz_convert("UTC")
    else:
        g["kickoff_utc"] = pd.NaT

    # Build 2026 name lookup & lagged features (strictly causal prior weeks < week)
    w = pd.read_csv(WEEK_2026, usecols=[
        "game_id", "season", "week", "season_type", "player_id", "player_display_name",
        "position", "team", "targets", "carries", "attempts", "receptions",
        "rushing_yards", "receiving_yards",
    ], low_memory=False)
    w = w[w["season_type"].astype(str) == "REG"].copy()
    w["game_id"] = w["game_id"].astype(str)
    w["player_id"] = w["player_id"].astype(str)
    w["week"] = pd.to_numeric(w["week"], errors="coerce")
    for c in ["targets", "carries", "attempts", "receptions", "rushing_yards", "receiving_yards"]:
        w[c] = pd.to_numeric(w[c], errors="coerce").fillna(0.0)
    w["vol"] = w["targets"] + w["carries"] + w["attempts"]

    # Snap counts
    snaps = pd.read_csv(SNAP_2026, low_memory=False)
    snaps = snaps[snaps["game_type"].astype(str) == "REG"].copy()
    snaps["gid"] = snaps["game_id"].astype(str)
    snaps["sn"] = snaps["player"].map(norm_n)
    snaps["offense_snaps"] = pd.to_numeric(snaps["offense_snaps"], errors="coerce").fillna(0.0)
    snaps["offense_pct"] = pd.to_numeric(snaps.get("offense_pct", 0.0), errors="coerce").fillna(0.0)
    snap_map = snaps.groupby(["gid", "sn"], as_index=False)[["offense_snaps", "offense_pct"]].max()

    # Strictly causal lagged EWM5 per player_id using weeks < current week
    w_pg = w.groupby(["player_id", "week", "game_id"], as_index=False)[["targets", "carries", "receptions", "rushing_yards", "receiving_yards"]].sum()
    w_pg = w_pg.sort_values(["player_id", "week"])
    for c in ["targets", "carries"]:
        w_pg[f"{c}_ewm5"] = w_pg.groupby("player_id")[c].transform(lambda s: s.shift(1).ewm(span=5, min_periods=1).mean()).fillna(0.0)

    # Also build snap_pct_ewm5 by normalized name
    sn_wk = snaps.copy()
    sn_wk["week"] = pd.to_numeric(sn_wk["week"], errors="coerce")
    sn_wk = sn_wk.sort_values(["sn", "week"])
    sn_wk["snap_pct_ewm5"] = sn_wk.groupby("sn")["offense_pct"].transform(lambda s: s.shift(1).ewm(span=5, min_periods=1).mean()).fillna(0.5)
    snap_lag_map = sn_wk.drop_duplicates(["gid", "sn"]).set_index(["gid", "sn"])["snap_pct_ewm5"].to_dict()

    # Latest player lookup
    latest = w.sort_values(["player_id", "week"]).groupby("player_id").tail(1)[["player_id", "player_display_name", "team", "position"]].copy()
    vol = w.groupby("player_id")["vol"].sum().rename("vol")
    latest = latest.merge(vol, on="player_id", how="left")
    latest["nn"] = latest["player_display_name"].map(norm_n)
    latest["nb"] = latest["player_display_name"].map(norm_base)
    lookup = {}
    for r in latest.itertuples(index=False):
        for key in {r.nn, r.nb}:
            lookup.setdefault(key, []).append({"pid": r.player_id, "name": r.player_display_name, "team": r.team, "vol": float(r.vol)})

    roster_lookup = {}
    if os.path.exists(ROSTER_2026):
        rr = pd.read_csv(ROSTER_2026, usecols=["season", "team", "week", "game_type", "full_name", "gsis_id"], low_memory=False)
        rr = rr[(rr["season"] == 2026) & (rr["game_type"].astype(str) == "REG")].sort_values("week")
        for r in rr.groupby("gsis_id").tail(1).itertuples(index=False):
            if not r.gsis_id or pd.isna(r.gsis_id):
                continue
            for key in {norm_n(r.full_name), norm_base(r.full_name)}:
                roster_lookup.setdefault(key, []).append({"pid": str(r.gsis_id), "name": r.full_name, "team": r.team, "vol": 0.0})

    def match_player(name, game_teams):
        for lk in (lookup, roster_lookup):
            for key in (norm_n(name), norm_base(name)):
                cand = lk.get(key)
                if not cand:
                    continue
                if game_teams:
                    c2 = [c for c in cand if str(c["team"]) in game_teams]
                    if c2:
                        cand = c2
                cand = sorted(cand, key=lambda c: -c["vol"])
                return cand[0]["pid"], cand[0]["name"]
        return None, name

    # Query master.db read-only
    con = sqlite3.connect(f"file:{MASTER_DB}?mode=ro", uri=True)
    rows = []
    cols = "event_id, market, selection, line, price, player, fetched_at, pregame"
    for eid in g["espn"].tolist():
        rr = con.execute(
            f"SELECT {cols} FROM quotes WHERE event_id=? AND book='Kalshi' AND league='nfl' "
            "AND market IN ('PROP:player_rush_yds','PROP:player_reception_yds','PROP:player_receptions')",
            (eid,),
        ).fetchall()
        if rr:
            rows.extend(rr)
    con.close()

    q = pd.DataFrame(rows, columns=cols.split(", "))
    q["ft"] = pd.to_datetime(q["fetched_at"], format="ISO8601", utc=True, errors="coerce")
    q["price"] = pd.to_numeric(q["price"], errors="coerce")
    q["line"] = pd.to_numeric(q["line"], errors="coerce")
    q["pregame"] = pd.to_numeric(q["pregame"], errors="coerce")

    gmap = {str(r.espn): r for r in g.itertuples(index=False)}
    q["kickoff"] = q["event_id"].astype(str).map(lambda e: gmap[e].kickoff_utc if e in gmap else pd.NaT)
    pre = q[(q["pregame"] == 1) & q["ft"].notna() & q["kickoff"].notna() & (q["ft"] < q["kickoff"])].copy()
    pre["_last"] = pre.groupby(["event_id", "market"])["ft"].transform("max")
    snap = pre[pre["ft"] == pre["_last"]].copy()

    P = snap.pivot_table(index=["event_id", "market", "player", "line"], columns="selection", values="price", aggfunc="last").dropna(subset=["over", "under"]).reset_index()
    P["market"] = P["market"].map({
        "PROP:player_reception_yds": "player_reception_yds",
        "PROP:player_rush_yds": "player_rush_yds",
        "PROP:player_receptions": "player_receptions",
    })
    P = P[(P["over"] > 0.01) & (P["over"] < 0.99) & (P["under"] > 0.01) & (P["under"] < 0.99)].copy()
    P["spread"] = (P["over"] + P["under"] - 1.0).clip(lower=0.0)
    raw_n = len(P)
    P = P[P["spread"] <= 0.05].copy()

    P["event_id"] = P["event_id"].astype(str)
    P["gid"] = P["event_id"].map(lambda e: gmap[e].game_id if e in gmap else None)
    P["week"] = P["event_id"].map(lambda e: int(gmap[e].week) if e in gmap else np.nan)
    P["date"] = P["event_id"].map(lambda e: str(gmap[e].gameday) if e in gmap else None)
    P["home_team"] = P["event_id"].map(lambda e: gmap[e].home_team if e in gmap else None)
    P["away_team"] = P["event_id"].map(lambda e: gmap[e].away_team if e in gmap else None)
    P = P[P["gid"].notna()].copy()

    pids, pnames = [], []
    for r in P.itertuples(index=False):
        pid, nm = match_player(r.player, {str(r.home_team), str(r.away_team)})
        pids.append(pid)
        pnames.append(nm)
    P["pid"] = pids
    P["player_matched"] = pnames
    P = P[P["pid"].notna()].copy()
    P["pid"] = P["pid"].astype(str)

    # Identify main_line (over closest to 0.50) and rung rank for lowered rungs
    P = P.sort_values(["gid", "market", "pid", "line"], ascending=[True, True, True, False]).reset_index(drop=True)
    P["_dist"] = (P["over"] - 0.50).abs()
    P["_ord"] = P.groupby(["gid", "market", "pid"])["_dist"].rank(method="first", ascending=True)
    main_line = P[P["_ord"] == 1].set_index(["gid", "market", "pid"])["line"]
    P["modal_line"] = P.set_index(["gid", "market", "pid"]).index.map(main_line)
    P["rung_rank_low"] = 0
    is_low = P["line"] < P["modal_line"]
    if is_low.any():
        P.loc[is_low, "rung_rank_low"] = P[is_low].groupby(["gid", "market", "pid"])["line"].rank(method="first", ascending=False).astype(int)

    # Grade actuals with strict DNP exclusion
    st = w.groupby(["game_id", "player_id"], as_index=False)[["rushing_yards", "receiving_yards", "receptions"]].sum()
    st_map = st.set_index(["game_id", "player_id"])[["rushing_yards", "receiving_yards", "receptions"]]
    snap_dict = snap_map.set_index(["gid", "sn"])["offense_snaps"].to_dict()
    stat_col_map = {"player_rush_yds": "rushing_yards", "player_reception_yds": "receiving_yards", "player_receptions": "receptions"}

    actuals = np.full(len(P), np.nan)
    for i, r in enumerate(P.itertuples(index=False)):
        scol = stat_col_map[r.market]
        if (r.gid, r.pid) in st_map.index:
            actuals[i] = float(st_map.loc[(r.gid, r.pid), scol])
        else:
            sn_key = (r.gid, norm_n(r.player_matched))
            if snap_dict.get(sn_key, 0.0) > 0.0:
                actuals[i] = 0.0
    P["actual"] = actuals
    n_dnp = int(P["actual"].isna().sum())
    P = P[P["actual"].notna()].copy()
    P["y_yes"] = (P["actual"] > P["line"]).astype(float)
    P["y_no"] = 1.0 - P["y_yes"]
    P["yes_ask"] = P["over"].astype(float)
    P["no_ask"] = P["under"].astype(float)
    P["yes_mid"] = (P["yes_ask"] + (1.0 - P["no_ask"])) / 2.0
    P["no_mid"] = 1.0 - P["yes_mid"]

    # Attach strictly causal lagged features for Hurdle-Gamma scoring
    lag_map = w_pg.set_index(["game_id", "player_id"])[["targets_ewm5", "carries_ewm5"]].to_dict("index")
    t_ewm, c_ewm, s_ewm = [], [], []
    for r in P.itertuples(index=False):
        d = lag_map.get((r.gid, r.pid))
        t_ewm.append(d["targets_ewm5"] if d else 0.0)
        c_ewm.append(d["carries_ewm5"] if d else 0.0)
        s_ewm.append(snap_lag_map.get((r.gid, norm_n(r.player_matched)), 0.5))
    P["targets_ewm5"] = t_ewm
    P["carries_ewm5"] = c_ewm
    P["snap_pct_ewm5"] = s_ewm

    # Score with 2023-2025 trained Hurdle-Gamma models (strictly out-of-sample on 2026!)
    p_hg = np.full(len(P), np.nan)
    p_g = np.full(len(P), np.nan)
    p0_arr = np.full(len(P), np.nan)
    for mkt, mdl in models_23_25.items():
        mask = P["market"] == mkt
        if mask.any():
            ph, pg_v, p0_v = predict_hurdle_gamma(mdl, P[mask])
            p_hg[mask.values] = ph
            p_g[mask.values] = pg_v
            p0_arr[mask.values] = p0_v
    P["p_hg"] = p_hg
    P["p_gauss"] = p_g
    P["p0_hat"] = p0_arr

    meta = {
        "raw_ladder_rows": int(raw_n),
        "spread_le_0p05_rows": int(len(P) + n_dnp),
        "dnp_excluded": int(n_dnp),
        "final_graded_rungs": int(len(P)),
        "n_games": int(P["gid"].nunique()),
        "n_dates": int(P["date"].nunique()),
        "date_min": str(P["date"].min()),
        "date_max": str(P["date"].max()),
        "by_market": {k: int(v) for k, v in P["market"].value_counts().to_dict().items()},
    }
    return P, meta


def main():
    print("Exp 329 starting... SPEC_HASH =", SPEC_HASH[:16])
    need_cols = [
        "gid", "pid", "date", "nfl_season", "source", "market", "alt_dir",
        "line", "modal_line", "market_p", "actual", "y",
        "snap_pct_ewm5", "targets_ewm5", "carries_ewm5",
    ]
    df = pd.read_parquet(CLEAN_PATH, columns=need_cols)
    book = df[(df["source"] == "book_2023_2025") & (df["market"].isin(SPEC["markets"])) & df["y"].notna() & df["market_p"].notna()].copy()
    book["date_str"] = book["date"].astype(str).str.slice(0, 10)

    # Walk-forward OOS F1 (2024) + F2 (2025)
    oos_parts = []
    fold_params = {}
    for fold in SPEC["hist_folds"]:
        tr = book[book["nfl_season"].isin(fold["train"])]
        te = book[book["nfl_season"].isin(fold["test"])].copy()
        fold_params[fold["name"]] = {}
        p_hg = np.full(len(te), np.nan)
        p_g = np.full(len(te), np.nan)
        p0_v = np.full(len(te), np.nan)
        for mkt in SPEC["markets"]:
            tr_m = tr[tr["market"] == mkt]
            te_mask = te["market"] == mkt
            mdl = fit_hurdle_gamma_market(tr_m)
            fold_params[fold["name"]][mkt] = {k: v for k, v in mdl.items() if k != "clf"}
            ph, pg_x, p0_x = predict_hurdle_gamma(mdl, te[te_mask])
            p_hg[te_mask.values] = ph
            p_g[te_mask.values] = pg_x
            p0_v[te_mask.values] = p0_x
        te["p_hg"] = p_hg
        te["p_gauss"] = p_g
        te["p0_hat"] = p0_v
        te["fold"] = fold["name"]
        oos_parts.append(te)
    oos = pd.concat(oos_parts, ignore_index=True)

    # Fit 2023-2025 full training models for strictly OOS 2026 Kalshi scoring
    models_23_25 = {}
    params_23_25 = {}
    for mkt in SPEC["markets"]:
        mdl = fit_hurdle_gamma_market(book[book["market"] == mkt])
        models_23_25[mkt] = mdl
        params_23_25[mkt] = {k: v for k, v in mdl.items() if k != "clf"}

    # Load 2026 real Kalshi full ladder
    K, k_meta = load_2026_kalshi_full_ladder(models_23_25)
    print("2026 Kalshi graded full ladder:", k_meta)

    results = []

    def eval_hist_cell(name: str, sub: pd.DataFrame, p_cand_col: str, p_base_col: str):
        y = sub["y"].values.astype(float)
        # Positive dBrier = candidate beats baseline (baseline_brier - cand_brier > 0)
        db = brier(y, sub[p_base_col].values) - brier(y, sub[p_cand_col].values)
        dll = logloss(y, sub[p_base_col].values) - logloss(y, sub[p_cand_col].values)
        bg = cluster_boot_mean(db, sub["gid"].values, B=SPEC["bootstrap_B"], seed=SPEC["seed"])
        bd = cluster_boot_mean(db, sub["date_str"].values, B=SPEC["bootstrap_B"], seed=SPEC["seed"] + 1)
        p_cons = max(bg["p"], bd["p"])
        results.append({
            "cell": name,
            "type": "hist_oos_dBrier",
            "n": int(len(sub)),
            "n_games": int(sub["gid"].nunique()),
            "n_dates": int(sub["date_str"].nunique()),
            "brier_cand": float(np.mean(brier(y, sub[p_cand_col].values))),
            "brier_base": float(np.mean(brier(y, sub[p_base_col].values))),
            "est": bg["est"],
            "dLogLoss": float(np.mean(dll)),
            "ci_game": bg["ci"],
            "ci_date": bd["ci"],
            "p_game": bg["p"],
            "p_date": bd["p"],
            "p_cons": p_cons,
            "positive": bool(bg["est"] is not None and bg["est"] > 0),
        })

    eval_hist_cell("H1_LOW_ALL_HG_vs_B1", oos[oos["alt_dir"] == "low"], "p_hg", "market_p")
    eval_hist_cell("H2_HIGH_ALL_HG_vs_B1", oos[oos["alt_dir"] == "high"], "p_hg", "market_p")
    eval_hist_cell("H3_LOW_ALL_HG_vs_GAUSS", oos[oos["alt_dir"] == "low"], "p_hg", "p_gauss")
    eval_hist_cell("H4_LOW_HIGHFLOOR_HG_vs_B1", oos[(oos["alt_dir"] == "low") & (oos["snap_pct_ewm5"] >= 0.70)], "p_hg", "market_p")

    def eval_kalshi_cell(name: str, sub: pd.DataFrame, side: str):
        y_col = "y_yes" if side == "YES" else "y_no"
        ask_col = "yes_ask" if side == "YES" else "no_ask"
        mid_col = "yes_mid" if side == "YES" else "no_mid"
        y = sub[y_col].values.astype(float)
        ask = sub[ask_col].values.astype(float)
        mid = sub[mid_col].values.astype(float)
        bg = cluster_boot_roi(y, ask, sub["gid"].values, B=SPEC["bootstrap_B"], seed=SPEC["seed"])
        bd = cluster_boot_roi(y, ask, sub["date"].values, B=SPEC["bootstrap_B"], seed=SPEC["seed"] + 1)
        p_cons = max(bg["p"], bd["p"])
        hit_minus_mid = float(np.mean(y - mid)) if len(sub) else None
        results.append({
            "cell": name,
            "type": f"kalshi_2026_{side}_taker_roi",
            "side": side,
            "n": int(len(sub)),
            "n_games": int(sub["gid"].nunique()),
            "n_dates": int(sub["date"].nunique()),
            "hit_rate": float(np.mean(y)) if len(sub) else None,
            "mean_ask": float(np.mean(ask)) if len(sub) else None,
            "mean_mid": float(np.mean(mid)) if len(sub) else None,
            "hit_minus_mid_pp": float(hit_minus_mid * 100.0) if hit_minus_mid is not None else None,
            "est": bg["roi"],
            "ci_game": bg["ci"],
            "ci_date": bd["ci"],
            "p_game": bg["p"],
            "p_date": bd["p"],
            "p_cons": p_cons,
            "positive": bool(bg["roi"] is not None and bg["roi"] > 0),
        })

    # 12 YES-side cells
    eval_kalshi_cell("K1_YES_ALL_65_90", K[(K["yes_ask"] >= 0.65) & (K["yes_ask"] <= 0.90)], "YES")
    eval_kalshi_cell("K2_YES_RUSH_65_90", K[(K["market"] == "player_rush_yds") & (K["yes_ask"] >= 0.65) & (K["yes_ask"] <= 0.90)], "YES")
    eval_kalshi_cell("K3_YES_REC_YDS_65_90", K[(K["market"] == "player_reception_yds") & (K["yes_ask"] >= 0.65) & (K["yes_ask"] <= 0.90)], "YES")
    eval_kalshi_cell("K4_YES_RECEPTIONS_65_90", K[(K["market"] == "player_receptions") & (K["yes_ask"] >= 0.65) & (K["yes_ask"] <= 0.90)], "YES")
    eval_kalshi_cell("K5_YES_ALL_50_65", K[(K["yes_ask"] >= 0.50) & (K["yes_ask"] < 0.65)], "YES")
    eval_kalshi_cell("K6_YES_ALL_35_50", K[(K["yes_ask"] >= 0.35) & (K["yes_ask"] < 0.50)], "YES")
    eval_kalshi_cell("K7_YES_ALL_15_35", K[(K["yes_ask"] >= 0.15) & (K["yes_ask"] < 0.35)], "YES")
    eval_kalshi_cell("K8_YES_ALL_05_15", K[(K["yes_ask"] >= 0.05) & (K["yes_ask"] < 0.15)], "YES")
    eval_kalshi_cell("K9_YES_DEEP_LOWERED_R3PLUS", K[(K["rung_rank_low"] >= 3) & (K["yes_ask"] >= 0.65)], "YES")
    eval_kalshi_cell("K10_YES_HG_EDGE_GE3_65_90", K[(K["yes_ask"] >= 0.65) & (K["yes_ask"] <= 0.90) & ((K["p_hg"] - K["yes_ask"]) >= 0.03)], "YES")
    eval_kalshi_cell("K11_YES_HG_EDGE_GE5_35_70", K[(K["yes_ask"] >= 0.35) & (K["yes_ask"] <= 0.70) & ((K["p_hg"] - K["yes_ask"]) >= 0.05)], "YES")
    eval_kalshi_cell("K12_YES_LOW_ZERO_MASS_65_90", K[(K["yes_ask"] >= 0.65) & (K["yes_ask"] <= 0.90) & (K["p0_hat"] <= 0.05)], "YES")

    # 4 Mirror NO-side cells (NEVER pooled with YES!)
    eval_kalshi_cell("K13_NO_ALL_65_90", K[(K["no_ask"] >= 0.65) & (K["no_ask"] <= 0.90)], "NO")
    eval_kalshi_cell("K14_NO_RUSH_65_90", K[(K["market"] == "player_rush_yds") & (K["no_ask"] >= 0.65) & (K["no_ask"] <= 0.90)], "NO")
    eval_kalshi_cell("K15_NO_REC_YDS_65_90", K[(K["market"] == "player_reception_yds") & (K["no_ask"] >= 0.65) & (K["no_ask"] <= 0.90)], "NO")
    eval_kalshi_cell("K16_NO_HIGH_ZERO_MASS_15_35", K[(K["no_ask"] >= 0.15) & (K["no_ask"] <= 0.35) & (K["p0_hat"] >= 0.15)], "NO")

    # Multiplicity adjustment across all 20 cells
    pvals = [r["p_cons"] for r in results]
    bh_q, holm_p = bh_holm(pvals)
    n_pos_sig_bh = 0
    n_pos_sig_holm = 0
    for r, q, h in zip(results, bh_q, holm_p):
        r["bh_q"] = float(q)
        r["holm_p"] = float(h)
        if r["positive"] and q <= 0.05:
            n_pos_sig_bh += 1
        if r["positive"] and h <= 0.05:
            n_pos_sig_holm += 1

    # Descriptive Brier comparison on 2026 Kalshi full ladder
    k_brier_mid = float(np.mean(brier(K["y_yes"].values, K["yes_mid"].values)))
    k_brier_hg = float(np.mean(brier(K["y_yes"].values, K["p_hg"].values)))
    k_brier_gauss = float(np.mean(brier(K["y_yes"].values, K["p_gauss"].values)))
    k_zero_rate = float((K["actual"] <= 0.0).mean())

    out = {
        "exp": 329,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "spec_hash": SPEC_HASH,
        "spec": SPEC,
        "n_cells": len(results),
        "n_pos_sig_bh": n_pos_sig_bh,
        "n_pos_sig_holm": n_pos_sig_holm,
        "hist_oos_n": int(len(oos)),
        "hist_fold_params": fold_params,
        "params_23_25": params_23_25,
        "kalshi_2026_meta": k_meta,
        "kalshi_2026_brier": {
            "mid": k_brier_mid,
            "hurdle_gamma": k_brier_hg,
            "naive_gaussian": k_brier_gauss,
            "zero_actual_rate": k_zero_rate,
        },
        "cells": results,
    }
    with open(OUT_JSON, "w") as f:
        json.dump(out, f, indent=2)

    # Write concise MD report
    lines = [
        "# Exp 329: NFL Lowered Rush/Rec Yards & Receptions YES Alt-Rung Concavity, Zero-Inflated Hurdle-Gamma & Real Kalshi Ask/Fee Calibration",
        f"- **Spec SHA-256:** `{SPEC_HASH}`",
        f"- **Multiplicity:** `N_cells = {len(results)}` | Positive & BH `q<=0.05`: **{n_pos_sig_bh}** | Positive & Holm `p<=0.05`: **{n_pos_sig_holm}**",
        f"- **Historical Walk-Forward OOS (2024–2025):** `n = {len(oos):,}` book contracts across 3 markets",
        f"- **Real Kalshi 2026 Full Ladder (Weeks 8–15, spread<=0.05, DNP excluded):** `n = {k_meta['final_graded_rungs']:,}` rungs across **{k_meta['n_games']} games / {k_meta['n_dates']} ET dates** ({k_meta['date_min']}..{k_meta['date_max']})",
        f"- **2026 Kalshi Brier:** Mid = `{k_brier_mid:.5f}` | Hurdle-Gamma = `{k_brier_hg:.5f}` | Naive Gaussian = `{k_brier_gauss:.5f}` | Zero-actual rate = `{k_zero_rate*100:.2f}%`",
        "",
        "| Cell | N | Games | Dates | Metric / ROI | Hit - Mid (pp) | 95% CI (Game) | 95% CI (Date) | BH q | Holm p |",
        "|---|---:|---:|---:|---:|---:|---|---|---:|---:|",
    ]
    for r in results:
        if r["type"] == "hist_oos_dBrier":
            m_str = f"dBrier {r['est']:+.5f}"
            hm = "-"
            cg = f"[{r['ci_game'][0]:+.5f}, {r['ci_game'][1]:+.5f}]" if r["ci_game"][0] is not None else "n/a"
            cd = f"[{r['ci_date'][0]:+.5f}, {r['ci_date'][1]:+.5f}]" if r["ci_date"][0] is not None else "n/a"
        else:
            m_str = f"{r['est']*100:+.2f}%" if r["est"] is not None else "n/a"
            hm = f"{r['hit_minus_mid_pp']:+.2f}" if r["hit_minus_mid_pp"] is not None else "n/a"
            cg = f"[{r['ci_game'][0]*100:+.2f}%, {r['ci_game'][1]*100:+.2f}%]" if r["ci_game"][0] is not None else "n/a"
            cd = f"[{r['ci_date'][0]*100:+.2f}%, {r['ci_date'][1]*100:+.2f}%]" if r["ci_date"][0] is not None else "n/a"
        lines.append(f"| {r['cell']} | {r['n']} | {r['n_games']} | {r['n_dates']} | {m_str} | {hm} | {cg} | {cd} | {r['bh_q']:.4f} | {r['holm_p']:.4f} |")

    with open(OUT_MD, "w") as f:
        f.write("\n".join(lines) + "\n")

    print("\n".join(lines))


if __name__ == "__main__":
    main()
