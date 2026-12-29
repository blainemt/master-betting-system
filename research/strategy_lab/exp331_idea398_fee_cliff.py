#!/usr/bin/env python3
"""Exp 331: IDEA-398 + V-398a + V-398b — NFL Rush/Rec Yards & Receptions at the
0.80-0.82 (2c) vs 0.83-0.95 (1c) Kalshi Fee Cliff (Arm A Boom-Bust NO, Arm B
Zero-Bust Workhorse YES, V-398b RB1 >=7-pt Favorite Clock-Killing Script)
& Cross-Sport NBA/NHL Prop Fee-Cliff NO-vs-YES Realized ROI Gap (V-398a).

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
import sys
import unicodedata
from datetime import datetime, timezone

import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
OUT_DIR = os.path.join(ROOT, "research/strategy_lab")
OUT_JSON = os.path.join(OUT_DIR, "exp331_idea398_fee_cliff_results.json")
OUT_MD = os.path.join(OUT_DIR, "exp331_idea398_fee_cliff_REPORT.md")

MASTER_DB = os.path.join(ROOT, "data/master.db")
SNAP_DB = os.path.join(ROOT, "data/snapshots.db")
GAMES_CSV = os.path.join(ROOT, "data/raw/nfl_games.csv")
WEEK_2026 = os.path.join(ROOT, "data/raw/nfl_week_2026.csv")
SNAP_2026 = os.path.join(ROOT, "data/raw/nfl_v2/snap_counts_2026.csv")
ROSTER_2026 = os.path.join(ROOT, "data/raw/nfl_v4/roster_weekly_2026.csv")
CHALK_SETTLED = os.path.join(OUT_DIR, "chalk_capture/data/settled.jsonl")
POOL_CACHE = os.path.join(OUT_DIR, "pools/results_public_cache.jsonl")

SPEC = {
    "exp": 331,
    "ideas": ["IDEA-398", "V-398a", "V-398b"],
    "seed": 331,
    "bootstrap_B": 2000,
    "max_spread": 0.05,
    "taker_fee_formula": "ceil(0.07 * p * (1 - p) * 100) / 100",
    "bands": {"fee2c": [0.80, 0.82], "fee1c": [0.83, 0.95]},
    "nfl_weeks": [8, 15],
    "nba_nhl_lead_h": [0.0, 6.0], "nba_nhl_src": "chalk_capture_snap_gz",
    "cells": [
        "N1_NO_ALL_80_82",
        "N2_NO_ALL_83_95",
        "N3_YES_ALL_80_82",
        "N4_YES_ALL_83_95",
        "N5_GAP_NO_MINUS_YES_80_82",
        "N6_GAP_NO_MINUS_YES_83_95",
        "N7_ARMA_NO_83_95_LOW_SNAP",
        "N8_ARMA_NO_83_95_HIGH_ZERO",
        "N9_ARMA_NO_83_95_BAD_ENV",
        "N10_ARMA_NO_83_95_COMPOSITE",
        "N11_ARMB_YES_83_95_WORKHORSE",
        "N12_ARMB_YES_83_95_WORKHORSE_RELAXED",
        "N13_ARMB_YES_80_82_WORKHORSE",
        "N14_ARMB_YES_83_95_WORKHORSE_RECYDS",
        "V398B_RB1_FAV7_YES_83_95",
        "V398B_RB1_FAV7_YES_80_82",
        "V398B_RB1_FAV7_NO_83_95",
        "V398A_NBA_NO_80_82",
        "V398A_NBA_NO_83_95",
        "V398A_NBA_YES_83_95",
        "V398A_NHL_NO_83_95",
        "V398A_NHL_YES_83_95",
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
    return re.sub(r"s+", " ", s)


def norm_base(s: str) -> str:
    n = norm_n(s)
    return re.sub(r"\b(jr|sr|ii|iii|iv|v)\b$", "", n).strip()


def bh_holm(pvals: list[float]) -> tuple[list[float], list[float]]:
    m = len(pvals)
    order = np.argsort(pvals)
    bh = np.empty(m, dtype=float)
    prev = 1.0
    for rank in range(m - 1, -1, -1):
        idx = order[rank]
        q = min(prev, pvals[idx] * m / (rank + 1))
        bh[idx] = q
        prev = q
    holm = np.empty(m, dtype=float)
    prev_h = 0.0
    for rank in range(m):
        idx = order[rank]
        h = max(prev_h, min(1.0, pvals[idx] * (m - rank)))
        holm[idx] = h
        prev_h = h
    return [float(x) for x in bh], [float(x) for x in holm]


def cluster_boot_roi(y: np.ndarray, ask: np.ndarray, clusters: np.ndarray, B: int = 2000, seed: int = 331):
    y = np.asarray(y, dtype=float)
    ask = np.asarray(ask, dtype=float)
    fee = taker_fee(ask)
    cost = ask + fee
    pnl = y - cost
    uniq, inv = np.unique(clusters, return_inverse=True)
    G = len(uniq)
    if G < 2 or len(y) == 0:
        est = float(pnl.sum() / cost.sum()) if cost.sum() > 0 else None
        return {"roi": est, "ci": [None, None], "p": 1.0, "n_clusters": int(G)}
    p_sum = np.bincount(inv, weights=pnl, minlength=G)
    c_sum = np.bincount(inv, weights=cost, minlength=G)
    est = float(p_sum.sum() / c_sum.sum())
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    b_p = p_sum[idx].sum(axis=1)
    b_c = c_sum[idx].sum(axis=1)
    b_roi = b_p / np.maximum(b_c, 1e-9)
    lo, hi = np.quantile(b_roi, [0.025, 0.975])
    p_le0 = (np.sum(b_roi <= 0.0) + 1.0) / (B + 1.0)
    p_ge0 = (np.sum(b_roi >= 0.0) + 1.0) / (B + 1.0)
    p_two = float(min(1.0, 2.0 * min(p_le0, p_ge0)))
    return {"roi": est, "ci": [float(lo), float(hi)], "p": p_two, "n_clusters": int(G)}


def cluster_boot_diff_roi(
    y1: np.ndarray, a1: np.ndarray, c1: np.ndarray,
    y2: np.ndarray, a2: np.ndarray, c2: np.ndarray,
    B: int = 2000, seed: int = 331
):
    """Bootstrap ROI(group1) - ROI(group2) clustered over the union of clusters."""
    y1, a1 = np.asarray(y1, dtype=float), np.asarray(a1, dtype=float)
    y2, a2 = np.asarray(y2, dtype=float), np.asarray(a2, dtype=float)
    cost1 = a1 + taker_fee(a1); pnl1 = y1 - cost1
    cost2 = a2 + taker_fee(a2); pnl2 = y2 - cost2
    all_c = np.unique(np.concatenate([c1, c2]))
    G = len(all_c)
    if G < 2 or len(y1) == 0 or len(y2) == 0:
        return {"roi": None, "ci": [None, None], "p": 1.0, "n_clusters": int(G)}
    cmap = {k: i for i, k in enumerate(all_c)}
    i1 = np.array([cmap[k] for k in c1], dtype=int)
    i2 = np.array([cmap[k] for k in c2], dtype=int)
    p1 = np.bincount(i1, weights=pnl1, minlength=G); k1 = np.bincount(i1, weights=cost1, minlength=G)
    p2 = np.bincount(i2, weights=pnl2, minlength=G); k2 = np.bincount(i2, weights=cost2, minlength=G)
    est = float(p1.sum() / k1.sum() - p2.sum() / k2.sum())
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    b1 = p1[idx].sum(axis=1) / np.maximum(k1[idx].sum(axis=1), 1e-9)
    b2 = p2[idx].sum(axis=1) / np.maximum(k2[idx].sum(axis=1), 1e-9)
    diff = b1 - b2
    lo, hi = np.quantile(diff, [0.025, 0.975])
    p_le0 = (np.sum(diff <= 0.0) + 1.0) / (B + 1.0)
    p_ge0 = (np.sum(diff >= 0.0) + 1.0) / (B + 1.0)
    p_two = float(min(1.0, 2.0 * min(p_le0, p_ge0)))
    return {"roi": est, "ci": [float(lo), float(hi)], "p": p_two, "n_clusters": int(G)}


def lodo_positive_share(y: np.ndarray, ask: np.ndarray, dates: np.ndarray) -> tuple[float, float, float]:
    """Leave-one-date-out ROI range and fraction of LODO folds > 0."""
    cost = ask + taker_fee(ask)
    pnl = y - cost
    uniq = np.unique(dates)
    if len(uniq) < 2:
        return 0.0, 0.0, 0.0
    tot_p, tot_c = pnl.sum(), cost.sum()
    rois = []
    for d in uniq:
        m = (dates == d)
        c_rem = tot_c - cost[m].sum()
        if c_rem > 0:
            rois.append(float((tot_p - pnl[m].sum()) / c_rem))
    if not rois:
        return 0.0, 0.0, 0.0
    return float(np.mean([r > 0 for r in rois])), float(min(rois)), float(max(rois))


def eval_roi_cell(name: str, df: pd.DataFrame, side: str, seed_off: int = 0) -> dict:
    if len(df) == 0:
        return {"cell": name, "n": 0, "n_games": 0, "n_dates": 0, "roi": None, "hit_minus_mid_pp": None,
                "ci_game": [None, None], "ci_date": [None, None], "p_date": 1.0, "p_game": 1.0,
                "lodo_pos_pct": 0.0, "lodo_min": None, "lodo_max": None, "mean_ask": None, "mean_fee": None,
                "mean_spread": None, "maker_mid_roi": None}
    y = df["y_yes"].values if side == "yes" else df["y_no"].values
    ask = df["yes_ask"].values if side == "yes" else df["no_ask"].values
    mid = df["yes_mid"].values if side == "yes" else df["no_mid"].values
    games = df["gid"].values
    dates = df["date"].values
    bg = cluster_boot_roi(y, ask, games, B=SPEC["bootstrap_B"], seed=SPEC["seed"] + seed_off)
    bd = cluster_boot_roi(y, ask, dates, B=SPEC["bootstrap_B"], seed=SPEC["seed"] + 1000 + seed_off)
    lodo_pct, lodo_min, lodo_max = lodo_positive_share(y, ask, dates)
    fee = taker_fee(ask)
    maker_mid_roi = float((y - mid).sum() / mid.sum()) if mid.sum() > 0 else None
    return {
        "cell": name,
        "side": side,
        "n": int(len(df)),
        "n_games": int(df["gid"].nunique()),
        "n_dates": int(df["date"].nunique()),
        "roi": bd["roi"],
        "hit_minus_mid_pp": float((y - mid).mean() * 100.0),
        "hit_rate": float(y.mean()),
        "mean_ask": float(ask.mean()),
        "mean_mid": float(mid.mean()),
        "mean_fee": float(fee.mean()),
        "mean_spread": float(df["spread"].mean()),
        "maker_mid_roi": maker_mid_roi,
        "ci_game": bg["ci"],
        "ci_date": bd["ci"],
        "p_game": bg["p"],
        "p_date": bd["p"],
        "lodo_pos_pct": lodo_pct,
        "lodo_min": lodo_min,
        "lodo_max": lodo_max,
    }


def eval_gap_cell(name: str, df_no: pd.DataFrame, df_yes: pd.DataFrame, seed_off: int = 0) -> dict:
    bg = cluster_boot_diff_roi(
        df_no["y_no"].values, df_no["no_ask"].values, df_no["gid"].values,
        df_yes["y_yes"].values, df_yes["yes_ask"].values, df_yes["gid"].values,
        B=SPEC["bootstrap_B"], seed=SPEC["seed"] + seed_off,
    )
    bd = cluster_boot_diff_roi(
        df_no["y_no"].values, df_no["no_ask"].values, df_no["date"].values,
        df_yes["y_yes"].values, df_yes["yes_ask"].values, df_yes["date"].values,
        B=SPEC["bootstrap_B"], seed=SPEC["seed"] + 1000 + seed_off,
    )
    hm_no = float((df_no["y_no"] - df_no["no_mid"]).mean() * 100.0) if len(df_no) else 0.0
    hm_yes = float((df_yes["y_yes"] - df_yes["yes_mid"]).mean() * 100.0) if len(df_yes) else 0.0
    # LODO on diff
    dates = sorted(set(df_no["date"]).union(set(df_yes["date"])))
    lodo_vals = []
    for d in dates:
        dn = df_no[df_no["date"] != d]; dy = df_yes[df_yes["date"] != d]
        if len(dn) and len(dy):
            cn = dn["no_ask"].values + taker_fee(dn["no_ask"].values)
            cy = dy["yes_ask"].values + taker_fee(dy["yes_ask"].values)
            rn = (dn["y_no"].values - cn).sum() / cn.sum()
            ry = (dy["y_yes"].values - cy).sum() / cy.sum()
            lodo_vals.append(float(rn - ry))
    return {
        "cell": name,
        "side": "no_minus_yes",
        "n": int(len(df_no) + len(df_yes)),
        "n_no": int(len(df_no)),
        "n_yes": int(len(df_yes)),
        "n_games": int(len(set(df_no["gid"]).union(set(df_yes["gid"])))),
        "n_dates": int(len(dates)),
        "roi": bd["roi"],
        "hit_minus_mid_pp": hm_no - hm_yes,
        "ci_game": bg["ci"],
        "ci_date": bd["ci"],
        "p_game": bg["p"],
        "p_date": bd["p"],
        "lodo_pos_pct": float(np.mean([v > 0 for v in lodo_vals])) if lodo_vals else 0.0,
        "lodo_min": float(min(lodo_vals)) if lodo_vals else None,
        "lodo_max": float(max(lodo_vals)) if lodo_vals else None,
    }


def load_nfl_2026_panel() -> pd.DataFrame:
    """Reproduce Exp 329's exact 2026 NFL Kalshi panel (n=20,407, 91g, 24d) + strictly causal pre-game features."""
    games = pd.read_csv(GAMES_CSV, low_memory=False)
    games = games[(games["season"] == 2026) & (games["game_type"] == "REG")].copy()
    games["week"] = pd.to_numeric(games["week"], errors="coerce")
    games["spread_line"] = pd.to_numeric(games["spread_line"], errors="coerce")
    games["total_line"] = pd.to_numeric(games["total_line"], errors="coerce")
    games["wind_n"] = pd.to_numeric(games["wind"], errors="coerce")
    g = games[(games["week"] >= 8) & (games["week"] <= 15)].copy()
    g["espn"] = g["espn"].astype(str)

    # Kickoff UTC
    g["kickoff_utc"] = pd.to_datetime(g["gameday"].astype(str) + " " + g["gametime"].fillna("13:00").astype(str), errors="coerce")
    g["kickoff_utc"] = g["kickoff_utc"].dt.tz_localize("America/New_York", ambiguous="NaT", nonexistent="NaT").dt.tz_convert("UTC")

    # Load weekly player stats & snap counts for ALL 2026 weeks 1..15 (strictly lagged < current week)
    w = pd.read_csv(WEEK_2026, low_memory=False)
    w["week"] = pd.to_numeric(w["week"], errors="coerce")
    w["player_id"] = w["player_id"].astype(str)
    for col in ["rushing_yards", "receiving_yards", "receptions", "carries", "targets"]:
        w[col] = pd.to_numeric(w[col], errors="coerce").fillna(0.0)

    # Player-game stats for weeks 1..15
    w_pg = w.groupby(["game_id", "week", "player_id", "team", "position"], as_index=False)[
        ["rushing_yards", "receiving_yards", "receptions", "carries", "targets"]
    ].sum()

    # Load snap counts 2026
    sn = pd.read_csv(SNAP_2026, low_memory=False)
    sn["week"] = pd.to_numeric(sn["week"], errors="coerce")
    sn["sn"] = sn["player"].astype(str).map(norm_n)
    sn["offense_snaps"] = pd.to_numeric(sn["offense_snaps"], errors="coerce").fillna(0.0)
    sn["offense_pct"] = pd.to_numeric(sn["offense_pct"], errors="coerce").fillna(0.0)
    snap_map = sn.groupby(["game_id", "sn"], as_index=False)[["offense_snaps", "offense_pct"]].max()
    snap_map = snap_map.rename(columns={"game_id": "gid"})

    # Roster map for player matching (identical to Exp 329)
    ros = pd.read_csv(ROSTER_2026, low_memory=False)
    ros["gsis_id"] = ros["gsis_id"].astype(str)
    ros["nn"] = ros["full_name"].astype(str).map(norm_n)
    ros["nb"] = ros["full_name"].astype(str).map(norm_base)
    ros_by_team_nn = {}
    ros_by_team_nb = {}
    ros_by_nn = {}
    ros_pos = {}
    ros_team_wk = {}
    for r in ros.itertuples(index=False):
        if r.gsis_id == "nan":
            continue
        ros_by_team_nn[(str(r.team), r.nn)] = (r.gsis_id, r.full_name)
        ros_by_team_nb[(str(r.team), r.nb)] = (r.gsis_id, r.full_name)
        ros_by_nn[r.nn] = (r.gsis_id, r.full_name)
        ros_pos[r.gsis_id] = str(getattr(r, "position", ""))
        wk = getattr(r, "week", None)
        if pd.notna(wk):
            ros_team_wk[(r.gsis_id, int(wk))] = str(r.team)

    # Also build name->pid from w
    w_name_map = {}
    for r in w[["player_id", "player_display_name", "team"]].drop_duplicates().itertuples(index=False):
        nn = norm_n(str(r.player_display_name))
        w_name_map[(str(r.team), nn)] = (str(r.player_id), str(r.player_display_name))
        w_name_map[("__ANY__", nn)] = (str(r.player_id), str(r.player_display_name))

    def match_player(pname: str, teams: set[str]):
        nn = norm_n(pname)
        nb = norm_base(pname)
        for tm in teams:
            if (tm, nn) in ros_by_team_nn:
                return ros_by_team_nn[(tm, nn)]
            if (tm, nb) in ros_by_team_nb:
                return ros_by_team_nb[(tm, nb)]
            if (tm, nn) in w_name_map:
                return w_name_map[(tm, nn)]
        if nn in ros_by_nn:
            return ros_by_nn[nn]
        if ("__ANY__", nn) in w_name_map:
            return w_name_map[("__ANY__", nn)]
        return None, None

    # Build strictly causal player lagged history by (pid, week) from weeks 1..15
    # Merge snap_pct onto w_pg via (game_id, norm_n(player_display_name))
    pid_to_nn = w.groupby("player_id")["player_display_name"].first().map(norm_n).to_dict()
    snap_by_gid_sn = snap_map.set_index(["gid", "sn"])["offense_pct"].to_dict()
    snap_by_wk_sn = sn.groupby(["week", "sn"])["offense_pct"].max().to_dict()
    sn_snaps_by_wk_sn = sn.groupby(["week", "sn"])["offense_snaps"].max().to_dict()

    # Build complete player-week table including weeks where player played snaps with 0 boxscore stats
    # First get all (pid, week) from w_pg
    w_pg["nn"] = w_pg["player_id"].map(pid_to_nn).fillna("")
    w_pg["offense_pct"] = [
        snap_by_gid_sn.get((r.game_id, r.nn), snap_by_wk_sn.get((r.week, r.nn), np.nan))
        for r in w_pg.itertuples(index=False)
    ]

    # Identify each team's lagged RB1 for each week W (strictly weeks < W): RB with highest cumulative carries
    rb_only = w_pg[w_pg["position"] == "RB"].copy()
    team_rb1_by_week = {}
    for wk in range(8, 16):
        sub = rb_only[rb_only["week"] < wk]
        agg = sub.groupby(["team", "player_id"], as_index=False)["carries"].sum()
        agg = agg.sort_values(["team", "carries"], ascending=[True, False])
        for tm, grp in agg.groupby("team"):
            if len(grp) > 0:
                team_rb1_by_week[(tm, wk)] = str(grp.iloc[0]["player_id"])

    # Compute strictly causal per-player-week lagged metrics (using ONLY weeks < W)
    # Pre-index w_pg by player_id
    pg_by_pid = {pid: grp.sort_values("week") for pid, grp in w_pg.groupby("player_id")}
    sn_by_nn = {k: grp.sort_values("week") for k, grp in sn[sn["offense_snaps"] > 0].groupby("sn")}

    def get_lag_features(pid: str, pname: str, week: int, market: str):
        nn = norm_n(pname)
        grp = pg_by_pid.get(pid)
        prior = grp[grp["week"] < week] if grp is not None else pd.DataFrame()
        # Snap history from snap_counts_2026 directly (captures 0-stat active games too!)
        sn_grp = sn_by_nn.get(nn)
        sn_prior = sn_grp[sn_grp["week"] < week] if sn_grp is not None else pd.DataFrame()
        n_active_prior = int(max(len(prior), len(sn_prior)))
        lag_snap_pct = float(sn_prior["offense_pct"].tail(5).mean()) if len(sn_prior) > 0 else np.nan
        # Last active week for injury-return proxy (missed immediately prior week)
        last_wk = int(sn_prior["week"].max()) if len(sn_prior) > 0 else (int(prior["week"].max()) if len(prior) > 0 else 0)
        # Note: bye week could also cause gap=2; we flag missed_ge2_wks (gap >= 3) or sharp snap drop as injury return
        injury_return = bool((last_wk > 0) and ((week - last_wk) >= 3))

        # Market-specific zero-actual rate over prior active games (L10 = up to 10 prior active games)
        scol = {"player_rush_yds": "rushing_yards", "player_reception_yds": "receiving_yards", "player_receptions": "receptions"}[market]
        if len(sn_prior) > 0:
            # Join prior boxscore onto prior active snap weeks
            prior_wk_val = prior.set_index("week")[scol].to_dict() if len(prior) > 0 else {}
            vals = [float(prior_wk_val.get(int(wk_i), 0.0)) for wk_i in sn_prior["week"].tail(10).tolist()]
            n_g = len(vals)
            zero_rate = float(np.mean([v <= 0.0 for v in vals]))
        elif len(prior) > 0:
            vals = prior[scol].tail(10).values
            n_g = len(vals)
            zero_rate = float(np.mean(vals <= 0.0))
        else:
            n_g = 0
            zero_rate = np.nan

        team_guess = str(prior.iloc[-1]["team"]) if len(prior) > 0 else ros_team_wk.get((pid, week), "")
        pos_guess = str(prior.iloc[-1]["position"]) if len(prior) > 0 else ros_pos.get(pid, "")
        is_rb1 = bool((team_guess, week) in team_rb1_by_week and team_rb1_by_week[(team_guess, week)] == pid)
        return n_g, zero_rate, lag_snap_pct, injury_return, team_guess, pos_guess, is_rb1

    # Query master.db read-only (exact Exp 329 query)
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

    P = snap.pivot_table(
        index=["event_id", "market", "player", "line"],
        columns="selection", values="price", aggfunc="last"
    ).dropna(subset=["over", "under"]).reset_index()
    P["market"] = P["market"].map({
        "PROP:player_reception_yds": "player_reception_yds",
        "PROP:player_rush_yds": "player_rush_yds",
        "PROP:player_receptions": "player_receptions",
    })
    P = P[(P["over"] > 0.01) & (P["over"] < 0.99) & (P["under"] > 0.01) & (P["under"] < 0.99)].copy()
    P["spread"] = (P["over"] + P["under"] - 1.0).clip(lower=0.0)
    P = P[P["spread"] <= SPEC["max_spread"]].copy()

    P["event_id"] = P["event_id"].astype(str)
    P["gid"] = P["event_id"].map(lambda e: gmap[e].game_id if e in gmap else None)
    P["week"] = P["event_id"].map(lambda e: int(gmap[e].week) if e in gmap else np.nan)
    P["date"] = P["event_id"].map(lambda e: str(gmap[e].gameday) if e in gmap else None)
    P["home_team"] = P["event_id"].map(lambda e: gmap[e].home_team if e in gmap else None)
    P["away_team"] = P["event_id"].map(lambda e: gmap[e].away_team if e in gmap else None)
    P["spread_line"] = P["event_id"].map(lambda e: float(gmap[e].spread_line) if e in gmap and pd.notna(gmap[e].spread_line) else np.nan)
    P["total_line"] = P["event_id"].map(lambda e: float(gmap[e].total_line) if e in gmap and pd.notna(gmap[e].total_line) else np.nan)
    P["roof"] = P["event_id"].map(lambda e: str(gmap[e].roof) if e in gmap and pd.notna(gmap[e].roof) else "")
    P["wind"] = P["event_id"].map(lambda e: float(gmap[e].wind_n) if e in gmap and pd.notna(gmap[e].wind_n) else np.nan)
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

    # Grade actuals with strict DNP exclusion (exact Exp 329 logic)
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
    P = P[P["actual"].notna()].copy()

    P["y_yes"] = (P["actual"] > P["line"]).astype(float)
    P["y_no"] = 1.0 - P["y_yes"]
    P["yes_ask"] = P["over"].astype(float)
    P["no_ask"] = P["under"].astype(float)
    P["yes_mid"] = (P["yes_ask"] + (1.0 - P["no_ask"])) / 2.0
    P["no_mid"] = 1.0 - P["yes_mid"]

    # Attach strictly causal features
    lag_cache = {}
    feats = []
    for r in P.itertuples(index=False):
        k = (r.pid, int(r.week), r.market)
        if k not in lag_cache:
            lag_cache[k] = get_lag_features(r.pid, r.player_matched, int(r.week), r.market)
        feats.append(lag_cache[k])
    fcols = ["lag_n_games", "lag_zero_rate", "lag_snap_pct", "injury_return", "player_team", "player_pos", "is_rb1"]
    fdf = pd.DataFrame(feats, columns=fcols, index=P.index)
    P = pd.concat([P, fdf], axis=1)

    # Team spread favoritism (>0 means player's team is favored by that many points)
    # Verified: nfl_games spread_line > 0 means HOME is favored
    team_fav = []
    implied_tt = []
    for r in P.itertuples(index=False):
        if pd.isna(r.spread_line):
            team_fav.append(np.nan); implied_tt.append(np.nan)
        elif r.player_team == r.home_team:
            team_fav.append(float(r.spread_line))
            implied_tt.append(float((r.total_line + r.spread_line) / 2.0) if pd.notna(r.total_line) else np.nan)
        elif r.player_team == r.away_team:
            team_fav.append(float(-r.spread_line))
            implied_tt.append(float((r.total_line - r.spread_line) / 2.0) if pd.notna(r.total_line) else np.nan)
        else:
            team_fav.append(np.nan); implied_tt.append(np.nan)
    P["team_fav_pts"] = team_fav
    P["implied_tt"] = implied_tt
    P["is_dome_or_calm"] = P["roof"].isin(["dome", "closed"]) | ((P["wind"].isna()) | (P["wind"] < 10.0))
    P["is_bad_weather"] = (~P["roof"].isin(["dome", "closed"])) & (P["wind"] >= 15.0)
    return P


def load_nba_nhl_prop_panel() -> pd.DataFrame:
    """Load real Kalshi pre-tip NBA & NHL prop quotes from chalk_capture/data/snap_*.jsonl.gz
    (latest pre-tip snapshot 0 < hours_to_occ <= 6.0 per (ticker, side), spread <= 0.05)
    joined to finalized public Kalshi settlements in chalk_capture/data/settled.jsonl."""
    import glob
    import gzip

    settled = {}
    for path in (CHALK_SETTLED, POOL_CACHE):
        if not os.path.exists(path):
            continue
        with open(path) as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                tk = r.get("ticker")
                res = r.get("result")
                st = r.get("status", "finalized")
                if tk and res in ("yes", "no") and st in ("finalized", "settled", None, ""):
                    settled[tk] = res

    prop_prefixes = (
        "KXNBAPTS-", "KXNBAREB-", "KXNBAAST-", "KXNBA3PT-", "KXNBAPRA-", "KXNBASTL-", "KXNBABLK-",
        "KXNHLPTS-", "KXNHLGOAL-", "KXNHLAST-",
    )
    prop_settled = {k: v for k, v in settled.items() if k.startswith(prop_prefixes)}

    best = {}  # (ticker, side) -> (hours_to_occ, row_dict) -- smallest positive hours_to_occ = closest to tip
    snap_files = sorted(glob.glob(os.path.join(OUT_DIR, "chalk_capture/data/snap_*.jsonl.gz")))
    for sf in snap_files:
        with gzip.open(sf, "rt") as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                tk = r.get("ticker")
                if tk not in prop_settled:
                    continue
                side = str(r.get("side") or "").lower()
                if side not in ("yes", "no"):
                    continue
                h = r.get("hours_to_occ")
                if h is None or not (0.0 < float(h) <= 6.0):
                    continue
                ask = r.get("ask")
                bid = r.get("bid")
                if ask is None or bid is None:
                    continue
                ask, bid = float(ask), float(bid)
                if not (0.01 < ask < 0.99 and 0.0 <= bid <= ask):
                    continue
                sp_val = ask - bid
                if sp_val > SPEC["max_spread"] + 1e-9:
                    continue
                key = (tk, side)
                prev = best.get(key)
                if prev is None or float(h) < prev[0]:
                    parts = tk.split("-")
                    gk = parts[1] if len(parts) >= 2 else str(r.get("event") or tk)
                    sport = "nba" if tk.startswith("KXNBA") else "nhl"
                    dt = str(r.get("pt_date") or (r.get("occ") or "")[:10])
                    res = prop_settled[tk]
                    y = 1.0 if res == side else 0.0
                    mid = (ask + bid) / 2.0
                    best[key] = (float(h), {
                        "ticker": tk,
                        "sport": sport,
                        "side": side,
                        "gid": gk,
                        "date": dt,
                        "ask": ask,
                        "bid": bid,
                        "mid": mid,
                        "spread": sp_val,
                        "y": y,
                        # Compatibility columns for eval_roi_cell
                        "yes_ask": ask if side == "yes" else np.nan,
                        "no_ask": ask if side == "no" else np.nan,
                        "yes_mid": mid if side == "yes" else np.nan,
                        "no_mid": mid if side == "no" else np.nan,
                        "y_yes": y if side == "yes" else np.nan,
                        "y_no": y if side == "no" else np.nan,
                    })
    rows = [v[1] for v in best.values()]
    return pd.DataFrame(rows)


def main():
    print(f"Exp 331 (SPEC SHA-256: {SPEC_HASH})")
    P = load_nfl_2026_panel()
    print(f"Loaded NFL 2026 panel: n={len(P)}, games={P['gid'].nunique()}, dates={P['date'].nunique()}")

    # Helper masks for NFL bands (inclusive cent boundaries)
    m_no_80_82 = (P["no_ask"] >= 0.795) & (P["no_ask"] <= 0.825)
    m_no_83_95 = (P["no_ask"] >= 0.825) & (P["no_ask"] <= 0.955)
    m_yes_80_82 = (P["yes_ask"] >= 0.795) & (P["yes_ask"] <= 0.825)
    m_yes_83_95 = (P["yes_ask"] >= 0.825) & (P["yes_ask"] <= 0.955)

    # Verify exact fee cliff on the panel
    fee_80_82 = float(taker_fee(P.loc[m_no_80_82, "no_ask"].values).mean()) if m_no_80_82.any() else 0.0
    fee_83_95 = float(taker_fee(P.loc[m_no_83_95, "no_ask"].values).mean()) if m_no_83_95.any() else 0.0
    print(f"Verified mean taker fee: 0.80-0.82 = {fee_80_82:.4f} (2c), 0.83-0.95 = {fee_83_95:.4f} (1c)")

    # Arm A masks (strictly causal)
    m_low_snap = P["lag_snap_pct"].notna() & (P["lag_snap_pct"] < 0.55)
    m_high_zero = (P["lag_zero_rate"].notna() & (P["lag_zero_rate"] > 0.0)) | (P["lag_n_games"] < 3)
    m_bad_env = P["is_bad_weather"] | (P["team_fav_pts"].notna() & (P["team_fav_pts"] <= -3.5)) | (P["implied_tt"].notna() & (P["implied_tt"] <= 20.0))
    m_boom_bust = m_low_snap | m_high_zero | P["injury_return"] | m_bad_env

    # Arm B masks (strictly causal Zero-Bust Workhorses)
    m_workhorse_strict = (
        (P["lag_n_games"] >= 3)
        & (P["lag_zero_rate"] == 0.0)
        & (P["lag_snap_pct"].notna() & (P["lag_snap_pct"] >= 0.75))
        & P["is_dome_or_calm"]
        & (P["team_fav_pts"].isna() | (P["team_fav_pts"] >= -3.0))
    )
    m_workhorse_relaxed = (
        (P["lag_n_games"] >= 2)
        & (P["lag_zero_rate"] == 0.0)
        & (P["lag_snap_pct"].notna() & (P["lag_snap_pct"] >= 0.65))
    )

    # V-398b masks (RB1 >= 7-pt favorite clock-killing script on rushing yards)
    m_rb1_fav7 = (P["market"] == "player_rush_yds") & P["is_rb1"] & (P["team_fav_pts"].notna() & (P["team_fav_pts"] >= 7.0))

    # Load NBA/NHL prop panel for V-398a
    Q = load_nba_nhl_prop_panel()
    print(f"Loaded NBA/NHL prop panel: n={len(Q)} (NBA={int((Q['sport']=='nba').sum())}, NHL={int((Q['sport']=='nhl').sum())}), "
          f"games={Q['gid'].nunique() if len(Q) else 0}, dates={Q['date'].nunique() if len(Q) else 0}")

    cells = []
    # Part 1: IDEA-398 NFL
    cells.append(eval_roi_cell("N1_NO_ALL_80_82", P[m_no_80_82], "no", 1))
    cells.append(eval_roi_cell("N2_NO_ALL_83_95", P[m_no_83_95], "no", 2))
    cells.append(eval_roi_cell("N3_YES_ALL_80_82", P[m_yes_80_82], "yes", 3))
    cells.append(eval_roi_cell("N4_YES_ALL_83_95", P[m_yes_83_95], "yes", 4))
    cells.append(eval_gap_cell("N5_GAP_NO_MINUS_YES_80_82", P[m_no_80_82], P[m_yes_80_82], 5))
    cells.append(eval_gap_cell("N6_GAP_NO_MINUS_YES_83_95", P[m_no_83_95], P[m_yes_83_95], 6))

    cells.append(eval_roi_cell("N7_ARMA_NO_83_95_LOW_SNAP", P[m_no_83_95 & m_low_snap], "no", 7))
    cells.append(eval_roi_cell("N8_ARMA_NO_83_95_HIGH_ZERO", P[m_no_83_95 & m_high_zero], "no", 8))
    cells.append(eval_roi_cell("N9_ARMA_NO_83_95_BAD_ENV", P[m_no_83_95 & m_bad_env], "no", 9))
    cells.append(eval_roi_cell("N10_ARMA_NO_83_95_COMPOSITE", P[m_no_83_95 & m_boom_bust], "no", 10))

    cells.append(eval_roi_cell("N11_ARMB_YES_83_95_WORKHORSE", P[m_yes_83_95 & m_workhorse_strict], "yes", 11))
    cells.append(eval_roi_cell("N12_ARMB_YES_83_95_WORKHORSE_RELAXED", P[m_yes_83_95 & m_workhorse_relaxed], "yes", 12))
    cells.append(eval_roi_cell("N13_ARMB_YES_80_82_WORKHORSE", P[m_yes_80_82 & m_workhorse_strict], "yes", 13))
    cells.append(eval_roi_cell("N14_ARMB_YES_83_95_WORKHORSE_RECYDS", P[m_yes_83_95 & m_workhorse_strict & (P["market"] == "player_reception_yds")], "yes", 14))

    # Part 2: V-398b
    cells.append(eval_roi_cell("V398B_RB1_FAV7_YES_83_95", P[m_yes_83_95 & m_rb1_fav7], "yes", 15))
    cells.append(eval_roi_cell("V398B_RB1_FAV7_YES_80_82", P[m_yes_80_82 & m_rb1_fav7], "yes", 16))
    cells.append(eval_roi_cell("V398B_RB1_FAV7_NO_83_95", P[m_no_83_95 & m_rb1_fav7], "no", 17))

    # Part 3: V-398a NBA & NHL
    if len(Q) > 0:
        qnba = Q[Q["sport"] == "nba"]
        qnhl = Q[Q["sport"] == "nhl"]
        qnba_no = qnba[qnba["side"] == "no"]; qnba_yes = qnba[qnba["side"] == "yes"]
        qnhl_no = qnhl[qnhl["side"] == "no"]; qnhl_yes = qnhl[qnhl["side"] == "yes"]
        cells.append(eval_roi_cell("V398A_NBA_NO_80_82", qnba_no[(qnba_no["no_ask"] >= 0.795) & (qnba_no["no_ask"] <= 0.825)], "no", 18))
        cells.append(eval_roi_cell("V398A_NBA_NO_83_95", qnba_no[(qnba_no["no_ask"] >= 0.825) & (qnba_no["no_ask"] <= 0.955)], "no", 19))
        cells.append(eval_roi_cell("V398A_NBA_YES_83_95", qnba_yes[(qnba_yes["yes_ask"] >= 0.825) & (qnba_yes["yes_ask"] <= 0.955)], "yes", 20))
        cells.append(eval_roi_cell("V398A_NHL_NO_83_95", qnhl_no[(qnhl_no["no_ask"] >= 0.825) & (qnhl_no["no_ask"] <= 0.955)], "no", 21))
        cells.append(eval_roi_cell("V398A_NHL_YES_83_95", qnhl_yes[(qnhl_yes["yes_ask"] >= 0.825) & (qnhl_yes["yes_ask"] <= 0.955)], "yes", 22))
    else:
        for nm in ["V398A_NBA_NO_80_82", "V398A_NBA_NO_83_95", "V398A_NBA_YES_83_95", "V398A_NHL_NO_83_95", "V398A_NHL_YES_83_95"]:
            cells.append(eval_roi_cell(nm, pd.DataFrame(), "no", 0))

    # Apply BH + Holm on date-clustered p-values across all 22 cells
    pvals = [c["p_date"] if c["p_date"] is not None else 1.0 for c in cells]
    bh, holm = bh_holm(pvals)
    for c, qv, hp in zip(cells, bh, holm):
        c["bh_q"] = qv
        c["holm_p"] = hp
        c["pass_gate"] = bool(
            c["roi"] is not None and c["roi"] > 0
            and c["ci_date"][0] is not None and c["ci_date"][0] > 0
            and qv < 0.05
            and c["lodo_pos_pct"] >= 0.80
            and c["n_dates"] >= 14
            and c["n"] >= 30
        )

    # Extra descriptive diagnostics (not counted in m): market splits & NBA/NHL 80-82 YES/NO gaps
    diag = {}
    for mkt in ["player_rush_yds", "player_reception_yds", "player_receptions"]:
        sub = P[P["market"] == mkt]
        diag[f"nfl_{mkt}_no_83_95"] = eval_roi_cell(f"diag_{mkt}_no_83_95", sub[(sub["no_ask"] >= 0.825) & (sub["no_ask"] <= 0.955)], "no", 101)
        diag[f"nfl_{mkt}_yes_83_95"] = eval_roi_cell(f"diag_{mkt}_yes_83_95", sub[(sub["yes_ask"] >= 0.825) & (sub["yes_ask"] <= 0.955)], "yes", 102)
        diag[f"nfl_{mkt}_wh_yes_83_95"] = eval_roi_cell(f"diag_{mkt}_wh_yes_83_95", sub[(sub["yes_ask"] >= 0.825) & (sub["yes_ask"] <= 0.955) & m_workhorse_strict.loc[sub.index]], "yes", 103)
    if len(Q) > 0:
        qnba = Q[Q["sport"] == "nba"]; qnhl = Q[Q["sport"] == "nhl"]
        qnba_no = qnba[qnba["side"] == "no"]; qnba_yes = qnba[qnba["side"] == "yes"]
        qnhl_no = qnhl[qnhl["side"] == "no"]; qnhl_yes = qnhl[qnhl["side"] == "yes"]
        diag["nba_yes_80_82"] = eval_roi_cell("diag_nba_yes_80_82", qnba_yes[(qnba_yes["yes_ask"] >= 0.795) & (qnba_yes["yes_ask"] <= 0.825)], "yes", 104)
        diag["nba_gap_80_82"] = eval_gap_cell("diag_nba_gap_80_82", qnba_no[(qnba_no["no_ask"] >= 0.795) & (qnba_no["no_ask"] <= 0.825)], qnba_yes[(qnba_yes["yes_ask"] >= 0.795) & (qnba_yes["yes_ask"] <= 0.825)], 105)
        diag["nba_gap_83_95"] = eval_gap_cell("diag_nba_gap_83_95", qnba_no[(qnba_no["no_ask"] >= 0.825) & (qnba_no["no_ask"] <= 0.955)], qnba_yes[(qnba_yes["yes_ask"] >= 0.825) & (qnba_yes["yes_ask"] <= 0.955)], 106)
        diag["nhl_no_80_82"] = eval_roi_cell("diag_nhl_no_80_82", qnhl_no[(qnhl_no["no_ask"] >= 0.795) & (qnhl_no["no_ask"] <= 0.825)], "no", 107)
        diag["nhl_yes_80_82"] = eval_roi_cell("diag_nhl_yes_80_82", qnhl_yes[(qnhl_yes["yes_ask"] >= 0.795) & (qnhl_yes["yes_ask"] <= 0.825)], "yes", 108)
        diag["nhl_gap_83_95"] = eval_gap_cell("diag_nhl_gap_83_95", qnhl_no[(qnhl_no["no_ask"] >= 0.825) & (qnhl_no["no_ask"] <= 0.955)], qnhl_yes[(qnhl_yes["yes_ask"] >= 0.825) & (qnhl_yes["yes_ask"] <= 0.955)], 109)

    n_pass = sum(1 for c in cells if c["pass_gate"])
    n_pos_bh = sum(1 for c in cells if (c["roi"] or -1) > 0 and c["bh_q"] < 0.05)

    out = {
        "exp": 331,
        "spec_sha256": SPEC_HASH,
        "spec": SPEC,
        "nfl_panel": {"n": int(len(P)), "games": int(P["gid"].nunique()), "dates": int(P["date"].nunique()),
                      "date_min": str(P["date"].min()), "date_max": str(P["date"].max())},
        "nba_nhl_panel": {"n": int(len(Q)), "nba_n": int((Q["sport"] == "nba").sum()) if len(Q) else 0,
                          "nhl_n": int((Q["sport"] == "nhl").sum()) if len(Q) else 0,
                          "games": int(Q["gid"].nunique()) if len(Q) else 0,
                          "dates": int(Q["date"].nunique()) if len(Q) else 0,
                          "date_min": str(Q["date"].min()) if len(Q) else None,
                          "date_max": str(Q["date"].max()) if len(Q) else None},
        "n_cells": len(cells),
        "n_pass_gate": n_pass,
        "n_pos_bh": n_pos_bh,
        "cells": cells,
        "diagnostics": diag,
    }
    with open(OUT_JSON, "w") as f:
        json.dump(out, f, indent=2)

    # Write Markdown report
    lines = [
        "# Exp 331: IDEA-398 + V-398a + V-398b — Kalshi 0.80–0.82 (2c) vs 0.83–0.95 (1c) Fee-Cliff Audit",
        f"- **Spec SHA-256:** `{SPEC_HASH}`",
        f"- **NFL 2026 Panel (exact Exp 329 panel, Weeks 8–15, spread<=0.05, DNP excluded):** `n = {len(P):,}` rungs across **{P['gid'].nunique()} games / {P['date'].nunique()} ET dates** ({P['date'].min()}..{P['date'].max()})",
        f"- **NBA/NHL Kalshi Prop Panel (chalk_capture 0<lead<=6h, spread<=0.05, finalized public settlements):** `n = {len(Q):,}` rungs (NBA={out['nba_nhl_panel']['nba_n']:,}, NHL={out['nba_nhl_panel']['nhl_n']:,}) across **{out['nba_nhl_panel']['games']} games / {out['nba_nhl_panel']['dates']} dates** ({out['nba_nhl_panel']['date_min']}..{out['nba_nhl_panel']['date_max']})",
        f"- **Multiplicity:** `N_cells = {len(cells)}` | Pass full gate (date CI>0, BH q<0.05, LODO>=80%): **{n_pass}/{len(cells)}** | Positive & BH q<0.05: **{n_pos_bh}/{len(cells)}**",
        "",
        "| Cell | N | Games | Dates | Taker ROI | Hit-Mid (pp) | 95% CI (Game) | 95% CI (Date) | BH q | Holm p | LODO>0 | Pass |",
        "|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---|",
    ]
    for c in cells:
        roi_s = f"{c['roi']*100:+.2f}%" if c["roi"] is not None else "NA"
        hm_s = f"{c['hit_minus_mid_pp']:+.2f}" if c["hit_minus_mid_pp"] is not None else "NA"
        cg = f"[{c['ci_game'][0]*100:+.2f}%, {c['ci_game'][1]*100:+.2f}%]" if c["ci_game"][0] is not None else "NA"
        cd = f"[{c['ci_date'][0]*100:+.2f}%, {c['ci_date'][1]*100:+.2f}%]" if c["ci_date"][0] is not None else "NA"
        lines.append(
            f"| {c['cell']} | {c['n']} | {c['n_games']} | {c['n_dates']} | {roi_s} | {hm_s} | {cg} | {cd} | {c['bh_q']:.4f} | {c['holm_p']:.4f} | {c['lodo_pos_pct']*100:.0f}% | {'PASS' if c['pass_gate'] else 'NO'} |"
        )
    with open(OUT_MD, "w") as f:
        f.write("\n".join(lines) + "\n")

    print("\n".join(lines))


if __name__ == "__main__":
    main()
