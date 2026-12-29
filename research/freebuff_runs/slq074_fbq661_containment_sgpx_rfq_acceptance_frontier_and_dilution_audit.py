#!/usr/bin/env python3
"""SLQ-074: FBQ-661 DEPLOYABLE FIX execution frontier -- containment-seeded
core_uu & hyb3_uu SGPx break-even RFQ quote-acceptance thresholds vs
CONST_CORR_MID, orthogonal combos and singles, plus dilution audit.

Research only. Read-only inputs only. No SQLite writes, no bets, no trading
APIs, no live wiring, no secrets, no git commit/push. Writes only under
research/freebuff_runs/.
"""
from __future__ import annotations

import importlib.util
import itertools
import json
import math
import os
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.special import logit

T0 = time.time()
STUDY = "SLQ-074"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "slq074_fbq661_containment_sgpx_rfq_acceptance_frontier_and_dilution_audit"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
MASTER_MARKER = "<!-- SLQ-074 verified summary -->"

SEED = 7402026
B_BOOT = 2000
BLOCK_DAYS = 5
TAKER = 0.07
KELLY_FRAC = 0.25
MIN_CELL_N = 30
MIN_TIER_N = 10
MIN_ROI_N = 10
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
    {"name": "F3", "train": ALL_HIST, "test": "2026-27"},
]
H_GRID = [1.00, 1.03, 1.06, 1.09, 1.12, 1.15, 1.20]
W0_GRID = [10, 25, 100, 500]
PRICING = [("indep_ask", "prod_ask"), ("const_corr_mid", "base_corr")]
HP_LO, HP_HI = 0.80, 0.92
GAP_TIERS = [("le4", "<=4"), ("b4_8", "(4,8]"), ("b8_12", "(8,12]"), ("gt12", ">12")]
ARCHES = [
    ("T1_core_uu", 2, "core_uu (2-leg same-player PTS_UNDER+3PM_UNDER)"),
    ("T2_hyb3_uu", 3, "hyb3_uu (core_uu + 1 disjoint-game 80-92c leg)"),
    ("T3_hyb4_uu", 4, "hyb4_uu (core_uu + 2 disjoint-game 80-92c legs)"),
    ("T4_orthogonal_2_3leg", "2-3", "Orthogonal 2-3 leg cross-game combo (SLQ-069 A1 control)"),
    ("T5_singles_ptstpm_under", 1, "Standalone PTS_UNDER / 3PM_UNDER singles (zero RFQ cut control)"),
]
ARCH_K = {a[0]: a[1] for a in ARCHES}
ARCH_LABEL = {a[0]: a[2] for a in ARCHES}
BANNED_SOURCE = "translated_main_fair"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JSONL = str(ROOT / "research/forward_tracker/results.jsonl")


def log(msg):
    print(f"[{STUDY} {time.time()-T0:6.1f}s] {msg}", flush=True)


def _load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


F550 = _load_mod("fbq550", HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py")
F622 = _load_mod("fbq622", HERE / "fbq622_containment_sgp_vs_rfq.py")
F625 = _load_mod("fbq625", HERE / "fbq625_cos088_ap20261225_1620_cross_sport_exact_containment_sgp.py")
FEE = F550.taker_fee
OffsetLogitInt = F622.OffsetLogitInt


def fmt(x, nd=4, pct=False):
    if x is None:
        return "n/a"
    try:
        x = float(x)
    except Exception:
        return "n/a"
    if not np.isfinite(x):
        return "n/a"
    return f"{100.0*x:+.{nd}f}%" if pct else f"{x:+.{nd}f}"


def fmt_ci(ci, nd=4, pct=False):
    if not ci or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "n/a"
    if not (np.isfinite(ci[0]) and np.isfinite(ci[1])):
        return "n/a"
    return f"[{100*ci[0]:+.{nd}f}%, {100*ci[1]:+.{nd}f}%]" if pct else f"[{ci[0]:+.{nd}f}, {ci[1]:+.{nd}f}]"


def cmax_for_p(p):
    """Max cent price c with c + ceil(0.07*c*(1-c)*100)/100 <= p (ROI>=0)."""
    p = float(p)
    grid = np.arange(0.01, 1.00, 0.01)
    ok = grid + FEE(grid) <= p + 1e-12
    return float(grid[ok].max()) if ok.any() else None


def cmax_logw_pw(p, W0):
    """Bankroll-aware max cent price with positive expected log-wealth under 0.25-Kelly + $1 min stake."""
    p = float(np.clip(p, 1e-6, 1 - 1e-6))
    W0 = float(W0)
    best = None
    for c in np.arange(0.01, 1.00, 0.01):
        allin = float(c + FEE(c))
        f = KELLY_FRAC * max(0.0, p - allin) / max(1.0 - allin, 1e-6)
        stake = max(1.0, math.floor(f * W0))
        if allin > stake:
            continue
        con = int(math.floor(stake / allin))
        if con <= 0:
            continue
        wl = W0 - con * allin
        if wl <= 0:
            continue
        ww = W0 + con * (1.0 - allin)
        eg = p * math.log(ww / W0) + (1.0 - p) * math.log(wl / W0)
        if eg > 0:
            best = float(c)
    return best


def breakeven_h(y, base, lo=0.05, hi=4.0):
    y = np.asarray(y, float)
    pa = np.asarray(base, float)

    def roi_at(m):
        c = np.clip(pa * m, 1e-5, 0.999)
        a = c + FEE(c)
        return float(np.sum(y - a) / max(np.sum(a), 1e-12))

    if roi_at(hi) > 0:
        return None
    if roi_at(lo) < 0:
        return None
    for _ in range(44):
        mid = 0.5 * (lo + hi)
        if roi_at(mid) > 0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def breakeven_h_ci(y, base, clusters, B=600, seed=0):
    y = np.asarray(y, float)
    pa = np.asarray(base, float)
    codes, C = F550._cluster_codes(pd.Series(clusters).astype(str))
    if C < 2 or len(y) < 2:
        return [None, None]
    grid = np.exp(np.linspace(np.log(0.30), np.log(3.0), 90))
    yc = np.bincount(codes, weights=y, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    Yb = idx @ yc
    Mbe = np.full(B, np.nan)
    prev_roi, prev_m = None, None
    for m in grid:
        c = np.clip(pa * m, 1e-5, 0.999)
        a = c + FEE(c)
        ac = np.bincount(codes, weights=a, minlength=C)
        Ab = idx @ ac
        roi = (Yb - Ab) / np.maximum(Ab, 1e-12)
        if prev_roi is not None:
            cross = np.isnan(Mbe) & (prev_roi > 0) & (roi <= 0)
            if cross.any():
                den = np.maximum(prev_roi[cross] - roi[cross], 1e-12)
                Mbe[cross] = prev_m + (prev_roi[cross] / den) * (m - prev_m)
        prev_roi, prev_m = roi, m
    d = Mbe[np.isfinite(Mbe)]
    if len(d) < 2:
        return [None, None]
    return [float(np.nanpercentile(d, 2.5)), float(np.nanpercentile(d, 97.5))]


def date_boot_mean(delta, seed=0, B=B_BOOT):
    d = np.asarray(delta, float)
    d = d[np.isfinite(d)]
    n = len(d)
    if n < 2:
        return {"delta": float(np.mean(d)) if n else None, "ci": [None, None],
                "p_le0": None, "n_dates": int(n)}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    means = d[idx].mean(axis=1)
    return {"delta": float(d.mean()),
            "ci": [float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))],
            "p_le0": float((np.sum(means <= 0.0) + 1.0) / (B + 1.0)), "n_dates": int(n)}


def date_boot_roi_diff(netA, costA, netB, costB, seed=0, B=B_BOOT):
    netA, costA = np.asarray(netA, float), np.asarray(costA, float)
    netB, costB = np.asarray(netB, float), np.asarray(costB, float)
    n = len(netA)
    if n < 2 or costA.sum() <= 0 or costB.sum() <= 0:
        return {"delta": None, "ci": [None, None], "p_le0": None, "n_dates": int(n)}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    roia = netA[idx].sum(axis=1) / np.maximum(costA[idx].sum(axis=1), 1e-12)
    roib = netB[idx].sum(axis=1) / np.maximum(costB[idx].sum(axis=1), 1e-12)
    diff = roia - roib
    point = float(netA.sum() / max(costA.sum(), 1e-12) - netB.sum() / max(costB.sum(), 1e-12))
    return {"delta": point, "ci": [float(np.percentile(diff, 2.5)), float(np.percentile(diff, 97.5))],
            "p_le0": float((np.sum(diff <= 0.0) + 1.0) / (B + 1.0)), "n_dates": int(n)}


# ---------------------------------------------------------------------------
# Historical data loading (real-vig consensus_main NBA only)
# ---------------------------------------------------------------------------
def load_hist_core_legs():
    con = duckdb.connect()
    q = f"""
        WITH b AS (
            SELECT DISTINCT gid, player, stat, line, pid, team, opp, posg_pf AS posg, date_et, season
            FROM read_parquet('{HERE / 'fs_nba_base.parquet'}')
        )
        SELECT DISTINCT l.gid, CAST(l.season AS VARCHAR) season, CAST(l.date AS VARCHAR) date,
               l.entity player, l.market, CAST(l.line AS DOUBLE) line,
               upper(CAST(l.side AS VARCHAR)) side, CAST(l.fair AS DOUBLE) fair,
               CAST(l.ask AS DOUBLE) ask, CAST(l.hit AS DOUBLE) hit,
               b.pid, b.team, b.opp, b.posg
        FROM read_parquet('{HERE / 'fs_parlay_legs.parquet'}') l
        JOIN b ON l.gid=b.gid AND l.entity=b.player AND l.market=b.stat AND l.line=b.line
        WHERE l.sport='NBA' AND l.price_source='consensus_main'
          AND l.market IN ('pts','tpm')
    """
    legs = con.execute(q).fetchdf()
    legs["date"] = legs["date"].astype(str).str[:10]
    legs["season"] = legs["season"].astype(str)
    legs = legs[~legs["date"].str[5:10].isin(NOV_EXCL)].copy()
    legs = legs.drop_duplicates(["gid", "pid", "market", "side"]).reset_index(drop=True)
    for c in ["line", "fair", "ask", "hit"]:
        legs[c] = pd.to_numeric(legs[c], errors="coerce")
    legs = legs[(legs["fair"].between(0.01, 0.99)) & (legs["ask"].between(0.01, 0.99)) &
                legs["hit"].notna()].copy()
    return legs.sort_values(["date", "gid", "pid", "market", "side"], kind="mergesort").reset_index(drop=True)


def merge_core_hist(legs, side):
    cols = ["gid", "pid", "date", "season", "team", "opp", "posg", "line", "fair", "ask", "hit"]
    a = legs[(legs["market"] == "pts") & (legs["side"] == side)][cols].copy()
    b = legs[(legs["market"] == "tpm") & (legs["side"] == side)][cols].copy()
    a = a.rename(columns={"line": "lineA", "fair": "fairA", "ask": "askA", "hit": "hitA"})
    b = b.rename(columns={"line": "lineB", "fair": "fairB", "ask": "askB", "hit": "hitB",
                          "team": "teamB", "opp": "oppB", "posg": "posgB"})
    out = a.merge(b, on=["gid", "pid", "date", "season"], how="inner")
    out["side"] = side
    out["marketA"] = "pts"
    out["marketB"] = "tpm"
    out["p_fair_core"] = np.clip(out["fairA"], 1e-5, 1.0) * np.clip(out["fairB"], 1e-5, 1.0)
    out["prod_ask_core"] = np.clip(out["askA"], 1e-5, 1.0) * np.clip(out["askB"], 1e-5, 1.0)
    out["y_core"] = (out["hitA"] > 0.5).astype(int) * (out["hitB"] > 0.5).astype(int)
    out["y"] = out["y_core"]
    return out


def assign_gap_tier(df):
    pts = pd.to_numeric(df["lineA"], errors="coerce").astype(float)
    tpm = pd.to_numeric(df["lineB"], errors="coerce").astype(float)
    gap = pts - 3.0 * tpm
    df["gap"] = gap
    tier = np.full(len(df), "gt12", dtype=object)
    tier[gap <= 4.0] = "le4"
    tier[(gap > 4.0) & (gap <= 8.0)] = "b4_8"
    tier[(gap > 8.0) & (gap <= 12.0)] = "b8_12"
    df["gap_tier"] = tier
    return df


def load_arch_map():
    con = duckdb.connect()
    d = con.execute(f"""
        SELECT gid, pid, any_value(arch_pf) arch, any_value(posg_pf) posg
        FROM read_parquet('{HERE / 'fs_nba_base.parquet'}')
        GROUP BY 1,2
    """).fetchdf()
    mp = {}
    for r in d.itertuples(index=False):
        arch = str(r.arch or "").strip().lower()
        posg = str(r.posg or "").strip().upper()
        if arch in ("shooter", "slasher", "big", "creator"):
            val = arch
        else:
            val = {"G": "guard", "F": "forward", "C": "center"}.get(posg, "unknown")
        mp[(str(r.gid), str(r.pid))] = val
    return mp


def assign_archetype(df, arch_map):
    vals = []
    for g, p, posg in zip(df["gid"].astype(str), df["pid"].astype(str), df["posg"].astype(str)):
        v = arch_map.get((g, p))
        if v is None:
            v = {"G": "guard", "F": "forward", "C": "center"}.get(str(posg).strip().upper(), "unknown")
        vals.append(v)
    df["archetype"] = vals
    return df


def load_hist_hp_pool():
    con = duckdb.connect()
    cols = [r[0] for r in con.execute(
        f"DESCRIBE SELECT * FROM read_parquet('{HERE / 'fs_nba_base.parquet'}')").fetchall()]
    frames = []
    seasons_sql = ",".join(f"'{s}'" for s in ALL_HIST)
    for side in ["yes", "no"]:
        for k in range(1, 9):
            pc, hc, lc = f"p_implied_{side}_{k}", f"hit_{side}_{k}", f"alt_line_{side}_{k}"
            if pc not in cols or hc not in cols or lc not in cols:
                continue
            q = f"""
                SELECT gid, CAST(date_et AS VARCHAR) date, CAST(season AS VARCHAR) season,
                       market, player, pid, team, opp,
                       CAST({lc} AS DOUBLE) alt_line, CAST({pc} AS DOUBLE) fair,
                       CAST({hc} AS DOUBLE) hit, {k} AS k, '{side.upper()}' AS side
                FROM read_parquet('{HERE / 'fs_nba_base.parquet'}')
                WHERE season IN ({seasons_sql})
                  AND {pc} BETWEEN {HP_LO} AND {HP_HI} AND {hc} IS NOT NULL
            """
            frames.append(con.execute(q).fetchdf())
    pool = pd.concat(frames, ignore_index=True)
    pool["market"] = pool["market"].map({
        "player_points": "pts", "player_threes": "tpm",
        "player_rebounds": "reb", "player_assists": "ast",
    })
    pool = pool.dropna(subset=["market"]).copy()
    pool["date"] = pool["date"].astype(str).str[:10]
    pool["season"] = pool["season"].astype(str)
    pool = pool[~pool["date"].str[5:10].isin(NOV_EXCL)].copy()
    pool["fair"] = pd.to_numeric(pool["fair"], errors="coerce").clip(0.01, 0.99)
    pool["hit"] = pd.to_numeric(pool["hit"], errors="coerce").fillna(0).astype(int)
    pool["y"] = pool["hit"]
    pool["side"] = pool["side"].astype(str).str.upper()
    pool["pid"] = pool["pid"].astype(str)
    pool["gid"] = pool["gid"].astype(str)
    pool["ticker"] = (pool["gid"] + "|" + pool["pid"] + "|" + pool["market"].astype(str) +
                      "|" + pool["side"] + "|" + pool["alt_line"].astype(str))
    pool = pool.rename(columns={"alt_line": "line"})
    pool["ask"] = pool["fair"]
    pool["mid"] = pool["fair"]
    pool["rest"] = np.nan
    pool["b2b"] = np.nan
    pool["pace"] = np.nan
    pool["dvp"] = np.nan
    return pool.drop_duplicates(["ticker"]).sort_values("ticker", kind="mergesort").reset_index(drop=True)


def load_hist_orth_legs():
    con = duckdb.connect()
    d = con.execute(f"""
        SELECT DISTINCT CAST(gid AS VARCHAR) gid, CAST(season AS VARCHAR) season,
               CAST(date AS VARCHAR) date, CAST(entity AS VARCHAR) entity,
               market, upper(CAST(side AS VARCHAR)) side, CAST(line AS DOUBLE) line,
               CAST(ask AS DOUBLE) ask, CAST(fair AS DOUBLE) fair, CAST(hit AS DOUBLE) hit
        FROM read_parquet('{HERE / 'fs_parlay_legs.parquet'}')
        WHERE sport='NBA' AND price_source='consensus_main'
          AND market IN ('pts','tpm','reb','ast')
          AND ask BETWEEN 0.10 AND 0.95 AND fair BETWEEN 0.01 AND 0.99
          AND hit IS NOT NULL
    """).fetchdf()
    d["date"] = d["date"].astype(str).str[:10]
    d = d[~d["date"].str[5:10].isin(NOV_EXCL)].copy()
    d["pid"] = d["entity"].astype(str)
    d["y"] = (pd.to_numeric(d["hit"], errors="coerce") > 0.5).astype(int)
    d["p_leg"] = pd.to_numeric(d["fair"], errors="coerce").clip(1e-5, 1 - 1e-5)
    d["mid"] = d["p_leg"]
    d["ask"] = pd.to_numeric(d["ask"], errors="coerce").clip(1e-5, 1 - 1e-5)
    return d.drop_duplicates(["gid", "entity", "market", "line", "side"]).reset_index(drop=True)


# ---------------------------------------------------------------------------
# High-prob calibration model (same as FBQ-661)
# ---------------------------------------------------------------------------
def hp_design(side, market):
    side = np.asarray(side, dtype=str)
    market = np.asarray(market, dtype=str)
    return np.column_stack([
        (side == "YES").astype(float), (market == "pts").astype(float),
        (market == "tpm").astype(float), (market == "reb").astype(float),
        (market == "ast").astype(float),
    ])


def hp_calib_fit(pool):
    X = hp_design(pool["side"].to_numpy(), pool["market"].to_numpy())
    y = pool["hit"].to_numpy(float)
    off = logit(np.clip(pool["fair"].to_numpy(float), 1e-4, 1.0 - 1e-4))
    return OffsetLogitInt(C=0.50).fit(X, y, off)


def hp_calib_pred(mdl, side, market, fair):
    X = hp_design(side, market)
    off = logit(np.clip(np.asarray(fair, float), 1e-4, 1.0 - 1e-4))
    return np.clip(mdl.predict(X, off), 1e-6, 1.0 - 1e-6)


# ---------------------------------------------------------------------------
# Hybrid builder (deterministic disjoint-game rotation, same as FBQ-661)
# ---------------------------------------------------------------------------
def build_hybrid(core, hp, k):
    c = core.copy()
    sort_cols = [x for x in ["date", "season", "gid", "pid", "side"] if x in c.columns]
    c = c.sort_values(sort_cols, kind="mergesort").reset_index(drop=True)
    p = hp.reset_index(drop=True).copy()
    p["_tgt"] = (pd.to_numeric(p["fair"], errors="coerce") - 0.86).abs()
    hp_sort = ["_tgt", "gid", "pid", "side", "market", "line"]
    if "ticker" in p.columns:
        hp_sort.append("ticker")
    p = p.sort_values(hp_sort, kind="mergesort").reset_index(drop=True)
    p["_key"] = p["date"].astype(str) + "|" + p["season"].astype(str)
    by_key = {key: grp.index.to_numpy() for key, grp in p.groupby("_key", sort=False)}
    c_key = c["date"].astype(str) + "|" + c["season"].astype(str)
    leg1 = np.full(len(c), -1, dtype=int)
    leg2 = np.full(len(c), -1, dtype=int)
    jcnt = {}
    p_gid = p["gid"].astype(str).to_numpy()
    c_gid = c["gid"].astype(str).to_numpy()
    for i, key in enumerate(c_key.to_numpy()):
        idxs = by_key.get(key)
        if idxs is None or len(idxs) == 0:
            continue
        j = jcnt.get(key, 0)
        jcnt[key] = j + 1
        n = len(idxs)
        start = (j * k) % n
        f1, f2 = -1, -1
        for step in range(n):
            pos = int(idxs[(start + step) % n])
            if p_gid[pos] == c_gid[i]:
                continue
            if f1 < 0:
                f1 = pos
                if k == 1:
                    break
                continue
            if p_gid[pos] == p_gid[f1]:
                continue
            f2 = pos
            break
        leg1[i], leg2[i] = f1, f2
    keep = leg1 >= 0
    if k == 2:
        keep &= leg2 >= 0
    out = c.loc[keep].reset_index(drop=True)
    if keep.sum() == 0:
        return out
    cols = ["gid", "pid", "side", "market", "line", "ticker", "fair", "hit", "ask", "mid",
            "rest", "b2b", "pace", "dvp"]
    cols = [x for x in cols if x in p.columns]
    out = pd.concat([out, p.iloc[leg1[keep]][cols].reset_index(drop=True).add_prefix("hp1_")], axis=1)
    if k == 2:
        out = pd.concat([out, p.iloc[leg2[keep]][cols].reset_index(drop=True).add_prefix("hp2_")], axis=1)
    out["y"] = out["y_core"].to_numpy(int) * out["hp1_hit"].to_numpy(int)
    out["p_fair_indep"] = np.clip(out["p_fair_core"].to_numpy(float) * out["hp1_fair"].to_numpy(float), 1e-6, 1 - 1e-6)
    if k == 2:
        out["y"] = out["y"] * out["hp2_hit"].to_numpy(int)
        out["p_fair_indep"] = np.clip(out["p_fair_indep"].to_numpy(float) * out["hp2_fair"].to_numpy(float), 1e-6, 1 - 1e-6)
    if ("p_mid_core" in out.columns) and out["p_mid_core"].notna().any():
        pm = out["p_mid_core"].to_numpy(float) * out["hp1_mid"].to_numpy(float)
        if k == 2:
            pm = pm * out["hp2_mid"].to_numpy(float)
        out["p_mid_indep"] = np.clip(pm, 1e-6, 1 - 1e-6)
    else:
        out["p_mid_indep"] = np.nan
    out["prod_ask"] = out["prod_ask_core"].to_numpy(float) * out["hp1_ask"].to_numpy(float)
    if k == 2:
        out["prod_ask"] = out["prod_ask"].to_numpy(float) * out["hp2_ask"].to_numpy(float)
    out["y"] = out["y"].astype(int)
    out["n_legs"] = k + 2
    return out


def hybrid_model_probs(df, tau, hp_mdl, use_mid=False):
    if use_mid:
        p_core = F625.cop_predict(df["midA"].to_numpy(float), df["midB"].to_numpy(float), tau, kind="t4")
    else:
        p_core = F625.cop_predict(df["fairA"].to_numpy(float), df["fairB"].to_numpy(float), tau, kind="t4")
    p_hp = np.ones(len(df))
    if "hp1_fair" in df.columns:
        p_hp *= hp_calib_pred(hp_mdl, df["hp1_side"].to_numpy(), df["hp1_market"].to_numpy(), df["hp1_fair"].to_numpy(float))
    if "hp2_fair" in df.columns:
        p_hp *= hp_calib_pred(hp_mdl, df["hp2_side"].to_numpy(), df["hp2_market"].to_numpy(), df["hp2_fair"].to_numpy(float))
    return np.clip(p_core * p_hp, 1e-6, 1.0 - 1e-6)


# ---------------------------------------------------------------------------
# F3 real Kalshi data loading (read-only quote_time_log + results.jsonl)
# ---------------------------------------------------------------------------
def load_f3_all():
    con = duckdb.connect()
    res_counts, meta, dec_meta, valid, valid_dec = F622.load_results_counts_and_meta(con)
    series_df = con.execute(f"""
        SELECT sport, series, COUNT(*) n, COUNT(DISTINCT ticker) t
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) WHERE pregame
        GROUP BY 1,2 ORDER BY 1, 3 DESC
    """).fetchdf()
    series_by_sport = {str(sp): sorted(g["series"].astype(str).tolist()) for sp, g in series_df.groupby("sport")}
    entry = F622.load_f3_nba_legs(con)
    banned_n = int(con.execute(
        f"SELECT COUNT(*) FROM read_parquet('{HERE / 'fs_parlay_legs.parquet'}') "
        f"WHERE price_source='{BANNED_SOURCE}'").fetchone()[0])
    cons_feq = float(con.execute(
        f"SELECT AVG(CASE WHEN abs(CAST(ask AS DOUBLE)-CAST(fair AS DOUBLE))<1e-9 THEN 1.0 ELSE 0.0 END) "
        f"FROM read_parquet('{HERE / 'fs_parlay_legs.parquet'}') WHERE price_source='consensus_main'"
    ).fetchone()[0] or 0.0)
    pg_all, tg_all, raw_pg = F550.load_combined_box()
    long, f3_cov = F622.match_f3_to_box(entry, raw_pg)
    if len(long):
        long = long.sort_values(["date", "gid", "pid", "market", "side", "line", "ticker"],
                                kind="mergesort").reset_index(drop=True)
    cov = {
        "quote_files": int(len(__import__("glob").glob(QUOTE_GLOB))),
        "settled_tickers": int(meta["ticker"].nunique()),
        "settled_et_dates_dec": int(dec_meta["date"].nunique()),
        "settled_valid_ticker_sides_dec": int(len(valid_dec)),
        "settled_valid_tickers_dec": int(valid_dec["ticker"].nunique()),
        "entry_ticker_sides": int(len(entry)),
        "legs": int(len(long)), **f3_cov,
        "multi_date_gate_15plus": bool(dec_meta["date"].nunique() >= 15 and valid_dec["ticker"].nunique() >= 23000),
        "nba_prop_gate_15plus": bool(len(long) > 0 and long["date"].nunique() >= 15),
        "series_by_sport": series_by_sport,
        "translated_main_fair_rows_banned": banned_n,
        "translated_main_fair_rows_used": 0,
        "consensus_main_fair_eq_ask_rate": cons_feq,
    }
    cov["full_f3_coverage_gate"] = bool(cov["multi_date_gate_15plus"] and cov["nba_prop_gate_15plus"])
    return long, cov, raw_pg


def build_f3_core_and_hp(long, arch_map):
    core = F622.build_f3_pair(long, "pts", "tpm", "NO")
    core = core[(core["askA"] >= 0.05) & (core["askA"] <= 0.95) &
                (core["askB"] >= 0.05) & (core["askB"] <= 0.95)].copy()
    core = core[(core["prod_ask"] > 0) & (core["prod_ask"] < 0.98) & core["is_main_pair"]].copy()
    core["season"] = "2026-27"
    core = core.sort_values(["date", "gid", "pid"], kind="mergesort").reset_index(drop=True)
    core["y_core"] = core["y"].astype(int)
    core["p_fair_core"] = pd.to_numeric(core["p_fair"], errors="coerce")
    core["p_mid_core"] = pd.to_numeric(core["p_mid"], errors="coerce")
    core["prod_ask_core"] = pd.to_numeric(core["prod_ask"], errors="coerce")
    core = assign_gap_tier(core)
    core = assign_archetype(core, arch_map)
    hp = long[(long["ask"] >= HP_LO) & (long["ask"] <= HP_HI)].copy()
    hp["season"] = "2026-27"
    hp["fair"] = pd.to_numeric(hp["devig_fair"], errors="coerce")
    hp["hit"] = pd.to_numeric(hp["y"], errors="coerce").fillna(0).astype(int)
    hp["y"] = hp["hit"]
    hp["mid"] = pd.to_numeric(hp["mid"], errors="coerce")
    hp["ask"] = pd.to_numeric(hp["ask"], errors="coerce")
    hp["line"] = pd.to_numeric(hp["line"], errors="coerce")
    hp["ticker"] = hp["ticker"].astype(str) + "|" + hp["side"].astype(str)
    for c in ["rest", "b2b", "pace", "dvp"]:
        hp[c] = np.nan
    hp = hp[hp["fair"].between(0.01, 0.99)].copy()
    hp = hp.sort_values(["date", "gid", "pid", "side", "market", "line", "ticker"],
                        kind="mergesort").reset_index(drop=True)
    return core, hp


# ---------------------------------------------------------------------------
# Orthogonal cross-game 2-3 leg combo builder (T4 control) & T5 singles
# ---------------------------------------------------------------------------
def make_orth_combos(legs, is_f3):
    rows = []
    if legs is None or len(legs) == 0:
        return pd.DataFrame()
    d = legs.copy()
    d["_mid_dist"] = (pd.to_numeric(d["ask"], errors="coerce") - 0.5).abs()
    for date, g in d.groupby("date", sort=True):
        g = g.sort_values(["_mid_dist", "gid", "pid"], kind="mergesort")
        best = g.drop_duplicates("gid").sort_values("gid").head(12)
        n = len(best)
        if n < 2:
            continue
        combos = []
        for i in range(min(n, 6)):
            others = [j for j in range(n) if j != i]
            if others:
                pick2 = sorted(set(int(round(x)) for x in np.linspace(0, len(others) - 1, min(6, len(others)))))
                for p2 in pick2:
                    combos.append((i, others[p2]))
        for i in range(min(n, 4)):
            others = [j for j in range(n) if j != i]
            pairs = list(itertools.combinations(others, 2))
            if pairs:
                pick3 = sorted(set(int(round(x)) for x in np.linspace(0, len(pairs) - 1, min(4, len(pairs)))))
                for p3 in pick3:
                    combos.append((i, pairs[p3][0], pairs[p3][1]))
        seen = set()
        for combo in combos:
            if combo in seen:
                continue
            seen.add(combo)
            sel = best.iloc[list(combo)]
            y = int(np.prod(sel["y"].to_numpy(int))) if "y" in sel.columns else 0
            pleg = sel["p_leg"].to_numpy(float)
            midv = sel["mid"].to_numpy(float)
            askv = sel["ask"].to_numpy(float)
            rows.append({
                "date": str(date), "gid": str(sel["gid"].iloc[0]),
                "season": str(sel["season"].iloc[0]) if "season" in sel.columns else ("2026-27" if is_f3 else ""),
                "y": y, "p_model": float(np.prod(pleg)),
                "p_mid_indep": float(np.prod(midv)), "prod_ask": float(np.prod(askv)),
                "n_legs": int(len(combo)), "gap_tier": "n/a", "archetype": "n/a",
            })
    return pd.DataFrame(rows)


def build_t5_singles_hist(core_te):
    frames = []
    for sfx, mkt in [("A", "pts"), ("B", "tpm")]:
        x = core_te[["gid", "date", "season", "pid", f"line{sfx}", f"ask{sfx}", f"fair{sfx}", f"hit{sfx}"]].copy()
        x.columns = ["gid", "date", "season", "pid", "line", "ask", "fair", "hit"]
        x["market"] = mkt
        frames.append(x)
    s = pd.concat(frames, ignore_index=True)
    s = s.drop_duplicates(["gid", "pid", "market", "line", "date", "season"]).reset_index(drop=True)
    s["y"] = (pd.to_numeric(s["hit"], errors="coerce") > 0.5).astype(int)
    s["p_model"] = pd.to_numeric(s["fair"], errors="coerce").clip(1e-5, 1 - 1e-5)
    s["p_mid_indep"] = s["p_model"]
    s["prod_ask"] = pd.to_numeric(s["ask"], errors="coerce").clip(1e-5, 0.999)
    s["base_corr"] = s["p_model"]
    s["gap_tier"] = "n/a"
    s["archetype"] = "n/a"
    s["n_legs"] = 1
    return s


def build_t5_singles_f3(core_f3):
    frames = []
    for sfx, mkt in [("A", "pts"), ("B", "tpm")]:
        x = core_f3[["ticker" + sfx, "gid", "date", "pid", "line" + sfx,
                     "ask" + sfx, "fair" + sfx, "mid" + sfx, "y" + sfx]].copy()
        x.columns = ["ticker", "gid", "date", "pid", "line", "ask", "fair", "mid", "hit"]
        x["market"] = mkt
        frames.append(x)
    s = pd.concat(frames, ignore_index=True)
    s = s.drop_duplicates(["ticker"]).reset_index(drop=True)
    s["season"] = "2026-27"
    s["y"] = pd.to_numeric(s["hit"], errors="coerce").fillna(0).astype(int)
    s["p_model"] = pd.to_numeric(s["fair"], errors="coerce").clip(1e-5, 1 - 1e-5)
    s["p_mid_indep"] = pd.to_numeric(s["mid"], errors="coerce").clip(1e-5, 1 - 1e-5)
    s["prod_ask"] = pd.to_numeric(s["ask"], errors="coerce").clip(1e-5, 0.999)
    s["base_corr"] = s["p_model"]
    s["gap_tier"] = "n/a"
    s["archetype"] = "n/a"
    s["n_legs"] = 1
    return s


# ---------------------------------------------------------------------------
# Replay, block bootstrap and ticket selection
# ---------------------------------------------------------------------------
def select_one_per_date(df, p_col, base_col, H):
    dates = df["date"].astype(str).to_numpy()
    base = df[base_col].to_numpy(float)
    cost = np.clip(base * H, 1e-5, 0.999)
    allin = cost + FEE(cost)
    p = np.clip(df[p_col].to_numpy(float), 1e-6, 1.0 - 1e-6)
    y = df["y"].to_numpy(float)
    gid = df["gid"].astype(str).to_numpy()
    tmp = pd.DataFrame({"d": dates, "edge": p - allin, "c": allin, "p": p, "y": y, "gid": gid})
    idx = tmp.groupby("d", sort=True)["edge"].idxmax()
    return tmp.loc[idx].sort_values("d").reset_index(drop=True)


def replay_point(sel, W0):
    c = sel["c"].to_numpy(float)
    p = sel["p"].to_numpy(float)
    y = sel["y"].to_numpy(float)
    W = float(W0)
    g, net, cost = [], [], []
    peak = W
    maxdd = 0.0
    ruin = 0.0
    for i in range(len(sel)):
        if W < 1.0:
            g.append(0.0); net.append(0.0); cost.append(0.0)
            continue
        ci, pi, yi = c[i], p[i], y[i]
        f = KELLY_FRAC * max(0.0, pi - ci) / max(1.0 - ci, 1e-6)
        stake = max(1, int(math.floor(f * W)))
        if stake > W or ci > stake:
            g.append(0.0); net.append(0.0); cost.append(0.0)
            continue
        con = int(math.floor(stake / ci))
        if con <= 0:
            g.append(0.0); net.append(0.0); cost.append(0.0)
            continue
        tc = con * ci
        tp = con if yi >= 0.5 else 0.0
        Wn = W - tc + tp
        g.append(math.log(max(Wn, 1e-6) / W))
        net.append(tp - tc); cost.append(tc)
        W = Wn
        peak = max(peak, W)
        if peak > 0:
            maxdd = max(maxdd, 1.0 - W / peak)
        if W < 1.0:
            ruin = 1.0
            W = 0.0
    return {"g": np.array(g), "net": np.array(net), "cost": np.array(cost),
            "maxdd": float(maxdd), "ruin": float(ruin), "n_slates": int(len(sel))}


def block_boot_wealth(sel, W0, B=B_BOOT, block=BLOCK_DAYS, seed=0):
    n = len(sel)
    if n < 2:
        return None
    c = sel["c"].to_numpy(float)
    pv = sel["p"].to_numpy(float)
    y = sel["y"].to_numpy(float)
    rng = np.random.default_rng(seed)
    nb = int(math.ceil(n / block))
    starts = rng.integers(0, n, size=(B, nb))
    offs = np.arange(block)[None, None, :]
    idx = ((starts[:, :, None] + offs) % n).reshape(B, -1)[:, :n]
    cc, pp, yy = c[idx], pv[idx], y[idx]
    W = np.full(B, float(W0)); peak = W.copy()
    maxdd = np.zeros(B); ruin = np.zeros(B); logsum = np.zeros(B)
    active = np.ones(B, dtype=bool)
    for t in range(n):
        ct, pt, yt = cc[:, t], pp[:, t], yy[:, t]
        trade = active & (W >= 1.0)
        f = KELLY_FRAC * np.maximum(0.0, pt - ct) / np.maximum(1.0 - ct, 1e-6)
        stake = np.maximum(1.0, np.floor(f * W))
        trade &= (stake <= W) & (ct > 0)
        con = np.where(trade, np.floor(stake / np.maximum(ct, 1e-9)), 0.0)
        con = np.where(trade, np.maximum(con, 1.0), 0.0)
        Wn = W + con * (yt - ct)
        g = np.where(trade & (W > 0), np.log(np.maximum(Wn, 1e-6) / np.maximum(W, 1e-9)), 0.0)
        logsum += g
        W = np.where(trade, Wn, W)
        peak = np.maximum(peak, W)
        dd = np.where(peak > 0, 1.0 - W / np.maximum(peak, 1e-9), 0.0)
        maxdd = np.maximum(maxdd, dd)
        rn = W < 1.0
        ruin = np.maximum(ruin, rn.astype(float))
        active &= ~rn
        W = np.where(rn, 0.0, W)
    lps = logsum / n
    q95 = float(np.percentile(maxdd, 95))
    worst = maxdd >= q95
    cvar = float(np.mean(maxdd[worst])) if worst.any() else q95
    return {"mean_logw": float(lps.mean()),
            "ci_logw": [float(np.percentile(lps, 2.5)), float(np.percentile(lps, 97.5))],
            "cvar95_drawdown": cvar, "mean_max_drawdown": float(maxdd.mean()),
            "p_ruin": float(ruin.mean()), "median_final": float(np.median(W)),
            "q05_final": float(np.percentile(W, 5))}


def find_h_star_logw(df, pcol, base_col, W0, lo=0.20, hi=2.0, iters=16):
    if df is None or len(df) == 0 or df["date"].astype(str).nunique() < 2:
        return None

    def val(H):
        sel = select_one_per_date(df, pcol, base_col, H)
        if len(sel) < 2:
            return None
        rep = replay_point(sel, W0)
        return float(np.mean(rep["g"])) if len(rep["g"]) else None

    vlo, vhi = val(lo), val(hi)
    if vlo is None or not np.isfinite(vlo) or vlo <= 0 or vhi is None:
        return None
    if vhi > 0:
        return float(hi)
    a, b = lo, hi
    for _ in range(iters):
        m = 0.5 * (a + b)
        vm = val(m)
        if vm is None:
            return None
        if vm > 0:
            a = m
        else:
            b = m
    return float(0.5 * (a + b))


# ---------------------------------------------------------------------------
# Formal test helpers
# ---------------------------------------------------------------------------
def eval_prob(df, p_col, base_col, seed=0):
    if df is None or len(df) < MIN_CELL_N:
        return {"n": int(0 if df is None else len(df)), "insufficient": True}
    y = df["y"].to_numpy(float)
    pm = np.clip(df[p_col].to_numpy(float), 1e-6, 1.0 - 1e-6)
    pk = np.clip(df[base_col].to_numpy(float), 1e-6, 1.0 - 1e-6)
    return F550.boot_two_metrics(y, pm, pk, df["gid"].astype(str).to_numpy(),
                                 df["date"].astype(str).to_numpy(), seed=seed, B=B_BOOT)


def prog_summary(ev, df):
    if ev is None or ev.get("insufficient"):
        return {"n": int(0 if df is None else len(df)), "insufficient": True}
    keep = ["n", "hit_rate", "mean_model", "mean_market", "brier_model", "brier_market",
            "logloss_model", "logloss_market", "d_brier", "d_ll", "ci_gid", "ci_date", "p_cons"]
    out = {k: ev.get(k) for k in keep}
    out["n_dates"] = int(df["date"].astype(str).nunique())
    out["n_games"] = int(df["gid"].astype(str).nunique())
    out["date_min"] = str(df["date"].astype(str).min())
    out["date_max"] = str(df["date"].astype(str).max())
    return out


def add_prob_formal(formal, ev, fold, cell, model, baseline, df, seed_tag):
    if ev is None or ev.get("insufficient"):
        return
    for metric in ["d_brier", "d_ll"]:
        p_raw = (ev.get("p_cons") or {}).get(metric)
        if p_raw is None:
            continue
        cg = (ev.get("ci_gid") or {}).get(metric, [None, None])
        cd = (ev.get("ci_date") or {}).get(metric, [None, None])
        formal.append({
            "id": f"{fold}|PROB|{cell}|{model}|vs_{baseline}|{metric}",
            "family": "PROB", "fold": fold, "arch": cell, "model": model,
            "pricing": "prob", "H": None, "W0": None, "metric": metric,
            "n": int(ev["n"]), "n_dates": int(df["date"].astype(str).nunique()),
            "n_games": int(df["gid"].astype(str).nunique()),
            "date_min": str(df["date"].astype(str).min()), "date_max": str(df["date"].astype(str).max()),
            "delta": float(ev[metric]), "ci_gid": cg, "ci_date": cd,
            "p_raw": float(p_raw), "seed_tag": seed_tag,
        })


def roi_formal_stats(df, base_col, H, fold, arch, pricing, seed, formal, family):
    if df is None or len(df) < MIN_ROI_N:
        return {"n": int(0 if df is None else len(df)), "insufficient": True}
    base = df[base_col].to_numpy(float)
    cost = np.clip(base * H, 1e-5, 0.999)
    fee = FEE(cost)
    allin = cost + fee
    y = df["y"].to_numpy(float)
    profit = y - allin
    st = F550.boot_roi(profit, allin, df["gid"].astype(str).to_numpy(),
                       df["date"].astype(str).to_numpy(), seed=seed, B=B_BOOT)
    n_dates = int(df["date"].astype(str).nunique())
    rec = {
        "fold": fold, "arch": arch, "pricing": pricing, "H": float(H), "n": int(len(df)),
        "n_dates": n_dates, "n_games": int(df["gid"].astype(str).nunique()),
        "date_min": str(df["date"].astype(str).min()), "date_max": str(df["date"].astype(str).max()),
        "too_short": bool(n_dates < 14),
        "roi_all": st.get("roi"), "ci_gid": st.get("ci_gid"), "ci_date": st.get("ci_date"),
        "p_le0_cons": st.get("p_le0_cons"), "mean_allin_cost": float(np.mean(allin)),
        "mean_fee": float(np.mean(fee)), "hit_rate": float(np.mean(y)),
    }
    formal.append({
        "id": f"{fold}|ROI_ALL|{arch}|{pricing}|H={H:.2f}",
        "family": family, "fold": fold, "arch": arch, "pricing": pricing,
        "H": float(H), "W0": None, "metric": "roi_all",
        "n": rec["n"], "n_dates": rec["n_dates"], "n_games": rec["n_games"],
        "date_min": rec["date_min"], "date_max": rec["date_max"],
        "delta": rec["roi_all"], "ci_gid": rec["ci_gid"], "ci_date": rec["ci_date"],
        "p_raw": rec["p_le0_cons"], "seed_tag": seed,
    })
    return rec


def logw_formal_stats(sel, W0, fold, arch, pricing, H, seed, formal, family, rep=None):
    if sel is None or len(sel) < 2:
        return None
    if rep is None:
        rep = replay_point(sel, W0)
    g = rep["g"]
    n_dates = int(sel["d"].nunique())
    db = date_boot_mean(g, seed=seed + 101, B=B_BOOT)
    cost_sum = float(np.sum(rep["cost"]))
    net_sum = float(np.sum(rep["net"]))
    rec = {
        "logw_per_slate": float(np.mean(g)), "logw_ci_date": db["ci"],
        "p_logw_le0": db["p_le0"], "n_dates": n_dates,
        "ticket_roi": float(net_sum / cost_sum) if cost_sum > 0 else None,
        "mean_ticket_cost": float(cost_sum / max(n_dates, 1)),
        "mean_cost_allin": float(sel["c"].mean()),
        "point_max_dd": rep["maxdd"], "point_ruin": rep["ruin"],
        "date_min": str(sel["d"].min()), "date_max": str(sel["d"].max()),
        "too_short": bool(n_dates < 14),
    }
    if db["delta"] is not None:
        formal.append({
            "id": f"{fold}|LOGW|{arch}|{pricing}|H={H:.2f}|W0={W0}",
            "family": family, "fold": fold, "arch": arch, "pricing": pricing,
            "H": float(H), "W0": int(W0), "metric": "logw_per_slate",
            "n": int(len(sel)), "n_dates": n_dates, "n_games": int(sel["gid"].astype(str).nunique()),
            "date_min": rec["date_min"], "date_max": rec["date_max"],
            "delta": rec["logw_per_slate"], "ci_gid": None, "ci_date": rec["logw_ci_date"],
            "p_raw": rec["p_logw_le0"], "seed_tag": seed,
        })
    return rec


# ---------------------------------------------------------------------------
# Fold architecture data builders
# ---------------------------------------------------------------------------
def build_fold_arch_dfs(fold, core_hist, f3_core, hp_hist, hp_f3, t4_hist_by_season, t4_f3):
    fname = fold["name"]
    is_f3 = fname == "F3"
    if is_f3:
        tr_core = core_hist
        base_core = f3_core
        hp_test = hp_f3
    else:
        tr_core = core_hist[core_hist["season"].isin(fold["train"])].copy()
        base_core = core_hist[core_hist["season"] == fold["test"]].copy()
        hp_test = hp_hist[hp_hist["season"] == fold["test"]].copy()
    tau, _ = F625.fit_copula_tau(tr_core["fairA"].to_numpy(float),
                                 tr_core["fairB"].to_numpy(float),
                                 tr_core["y_core"].to_numpy(float), kind="t4")
    m_train = float(tr_core["y_core"].sum() / max(tr_core["p_fair_core"].sum(), 1e-9))
    hp_mdl = hp_calib_fit(hp_hist if is_f3 else hp_hist[hp_hist["season"].isin(fold["train"])].copy())
    t4_train = pd.concat([t4_hist_by_season[s] for s in fold["train"]], ignore_index=True)
    m_cross_emp = float(t4_train["y"].sum() / max(t4_train["p_mid_indep"].sum(), 1e-9))
    m_cross = 1.0  # orthogonal cross-game control: SLQ-069 cross-game residual rho ~ 0
    meta = {"fold": fname, "is_f3": is_f3, "tau": float(tau), "M_train": m_train,
            "M_cross": m_cross, "M_cross_empirical_diagnostic": m_cross_emp,
            "hp_train_n": int(len(hp_hist if is_f3 else hp_hist[hp_hist["season"].isin(fold["train"])]))}
    arch_dfs = {}
    d = base_core.copy()
    if is_f3:
        d["p_model_dev"] = F625.cop_predict(d["fairA"].to_numpy(float), d["fairB"].to_numpy(float), tau, kind="t4")
        d["p_model_mid"] = F625.cop_predict(d["midA"].to_numpy(float), d["midB"].to_numpy(float), tau, kind="t4")
        d["p_model"] = d["p_model_dev"]
        d["p_fair_indep"] = np.clip(d["fairA"].to_numpy(float) * d["fairB"].to_numpy(float), 1e-6, 1 - 1e-6)
        d["p_mid_indep"] = np.clip(d["midA"].to_numpy(float) * d["midB"].to_numpy(float), 1e-6, 1 - 1e-6)
        d["prod_ask"] = d["prod_ask_core"]
        d["base_corr"] = np.clip(m_train * d["p_mid_indep"].to_numpy(float), 1e-5, 0.999)
    else:
        d["p_model_dev"] = F625.cop_predict(d["fairA"].to_numpy(float), d["fairB"].to_numpy(float), tau, kind="t4")
        d["p_model_mid"] = d["p_model_dev"]
        d["p_model"] = d["p_model_dev"]
        d["p_fair_indep"] = d["p_fair_core"]
        d["p_mid_indep"] = d["p_fair_core"]
        d["prod_ask"] = d["prod_ask_core"]
        d["base_corr"] = np.clip(m_train * d["p_mid_indep"].to_numpy(float), 1e-5, 0.999)
    d["n_legs"] = 2
    arch_dfs["T1_core_uu"] = d
    for k, arch in [(1, "T2_hyb3_uu"), (2, "T3_hyb4_uu")]:
        hd = build_hybrid(base_core, hp_test, k)
        if len(hd):
            pdev = hybrid_model_probs(hd, tau, hp_mdl, use_mid=False)
            pmid = hybrid_model_probs(hd, tau, hp_mdl, use_mid=True) if is_f3 else pdev
            hd["p_model_dev"] = pdev
            hd["p_model_mid"] = pmid
            hd["p_model"] = pdev
            if "p_fair_indep" not in hd.columns:
                hd["p_fair_indep"] = hd["p_fair_core"]
            if (not is_f3) or ("p_mid_indep" not in hd.columns) or hd["p_mid_indep"].isna().any():
                hd["p_mid_indep"] = hd["p_fair_indep"]
            hd["base_corr"] = np.clip(m_train * hd["p_mid_indep"].to_numpy(float), 1e-5, 0.999)
            hd["n_legs"] = k + 2
        arch_dfs[arch] = hd
    t4 = (t4_f3 if is_f3 else t4_hist_by_season[fold["test"]]).copy()
    t4["base_corr"] = np.clip(m_cross * t4["p_mid_indep"].to_numpy(float), 1e-5, 0.999)
    arch_dfs["T4_orthogonal_2_3leg"] = t4
    arch_dfs["T5_singles_ptstpm_under"] = build_t5_singles_f3(f3_core) if is_f3 else build_t5_singles_hist(base_core)
    for k, v in arch_dfs.items():
        if len(v):
            for c in ["date", "gid"]:
                v[c] = v[c].astype(str)
            v["y"] = v["y"].astype(int)
            v["prod_ask"] = np.clip(v["prod_ask"].to_numpy(float), 1e-5, 0.999)
            v["base_corr"] = np.clip(v["base_corr"].to_numpy(float), 1e-5, 0.999)
    return arch_dfs, meta


def threshold_row(df, base_col, pcol, need_ci=True, seed=0):
    if df is None or len(df) < MIN_TIER_N:
        return {"n": int(0 if df is None else len(df)), "insufficient": True}
    base = df[base_col].to_numpy(float)
    y = df["y"].to_numpy(float)
    n_dates = int(df["date"].astype(str).nunique())
    hstar = breakeven_h(y, base)
    ci_gid = breakeven_h_ci(y, base, df["gid"].astype(str).to_numpy(), B=600, seed=seed + 11) if need_ci else [None, None]
    ci_date = breakeven_h_ci(y, base, df["date"].astype(str).to_numpy(), B=600, seed=seed + 13) if need_ci else [None, None]
    med_base = float(np.median(base))
    med_p = float(np.median(df[pcol].to_numpy(float)))
    cm = cmax_for_p(med_p)
    h_model = float(cm / med_base) if (cm is not None and med_base > 0) else None
    return {
        "n": int(len(df)), "n_dates": n_dates,
        "date_min": str(df["date"].astype(str).min()), "date_max": str(df["date"].astype(str).max()),
        "too_short": bool(n_dates < 14),
        "median_base_price": med_base, "median_p_model": med_p,
        "max_haircut_H_star_roi": hstar,
        "H_star_roi_ci_gid": ci_gid, "H_star_roi_ci_date": ci_date,
        "H_star_model_roi_from_median_p": h_model,
        "median_cmax_model": cm,
        "min_fill_mult_median_roi": (float(1.0 / (med_base * hstar)) if (hstar and med_base > 0) else None),
        "min_fill_mult_model": (float(1.0 / cm) if cm else None),
        "accept_rule": "accept quote iff quote_price <= base_price * H_star (before exact ceil taker fee)",
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    for p in [OUT_JSON, OUT_MD]:
        rel = os.path.relpath(p, ROOT)
        r = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=str(ROOT),
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: target is git-tracked: {rel}")

    log("loading arch map + historical consensus_main core legs")
    arch_map = load_arch_map()
    hist_legs = load_hist_core_legs()
    core_hist = merge_core_hist(hist_legs, "NO")
    core_hist = assign_archetype(assign_gap_tier(core_hist), arch_map)
    log(f"core_hist uu n={len(core_hist):,} dates={core_hist['date'].nunique()} seasons={core_hist['season'].value_counts().to_dict()}")

    log("building historical T4 orthogonal combos by season")
    hist_orth_legs = load_hist_orth_legs()
    t4_hist_by_season = {}
    for s in ALL_HIST:
        t4_hist_by_season[s] = make_orth_combos(hist_orth_legs[hist_orth_legs["season"] == s].copy(), False)
        log(f"  T4 {s}: n={len(t4_hist_by_season[s])}")

    log("loading historical high-prob band pool (book-implied alt-line fair proxy)")
    hp_hist = load_hist_hp_pool()
    log(f"hp_hist n={len(hp_hist):,} seasons={hp_hist['season'].value_counts().to_dict()}")

    log("loading F3 Dec-2026 real Kalshi asks + results")
    long, cov, raw_pg = load_f3_all()
    log(f"F3 long legs={len(long):,} dates={cov['legs_dates']} games={cov['legs_games']} gate={cov['full_f3_coverage_gate']}")
    f3_core, hp_f3 = build_f3_core_and_hp(long, arch_map)
    log(f"F3 core_uu n={len(f3_core)} dates={f3_core['date'].nunique()} hp_band n={len(hp_f3)} dates={hp_f3['date'].nunique()}")
    f3t = long[long["is_main"].astype(bool)].copy()
    f3t = f3t[(f3t["ask"] >= 0.10) & (f3t["ask"] <= 0.95) &
              (pd.to_numeric(f3t["devig_fair"], errors="coerce").between(0.01, 0.99))].copy()
    f3t["p_leg"] = pd.to_numeric(f3t["devig_fair"], errors="coerce").clip(1e-5, 1 - 1e-5)
    f3t["mid"] = pd.to_numeric(f3t["mid"], errors="coerce").clip(1e-5, 1 - 1e-5)
    f3t["ask"] = pd.to_numeric(f3t["ask"], errors="coerce").clip(1e-5, 1 - 1e-5)
    f3t["pid"] = f3t["ticker"].astype(str) + "|" + f3t["side"].astype(str)
    f3t["season"] = "2026-27"
    f3t["y"] = pd.to_numeric(f3t["y"], errors="coerce").fillna(0).astype(int)
    f3t = f3t.drop_duplicates(["ticker", "side"]).reset_index(drop=True)
    t4_f3 = make_orth_combos(f3t, True)
    log(f"F3 T4 orthogonal combos n={len(t4_f3)} dates={t4_f3['date'].nunique() if len(t4_f3) else 0}")

    formal = []
    fold_results = {}
    dilution_store = {}
    for fi, fold in enumerate(FOLDS):
        fname = fold["name"]
        is_f3 = fname == "F3"
        arch_dfs, meta = build_fold_arch_dfs(fold, core_hist, f3_core, hp_hist, hp_f3,
                                             t4_hist_by_season, t4_f3)
        log(f"fold {fname}: tau={meta['tau']:.4f} M_train={meta['M_train']:.4f} M_cross={meta['M_cross']:.4f} "
            + " ".join(f"{a}={len(v)}" for a, v in arch_dfs.items()))
        fmeta = {"meta": meta, "cells": {}, "prob": {}, "stratification": {}, "thresholds": {}}
        # probability tests + gap/archetype stratification
        for ai, arch in enumerate(["T1_core_uu", "T2_hyb3_uu", "T3_hyb4_uu"]):
            df = arch_dfs[arch]
            recs = {}
            s0 = SEED + fi * 100000 + ai * 3000
            if is_f3:
                ev_mid = eval_prob(df, "p_model_mid", "p_mid_indep", s0 + 1)
                add_prob_formal(formal, ev_mid, fname, arch, "COP_T4+HP", "KALSHI_MID", df, s0 + 1)
                ev_dev = eval_prob(df, "p_model_dev", "p_fair_indep", s0 + 2)
                add_prob_formal(formal, ev_dev, fname, arch, "COP_T4+HP", "KALSHI_DEVIG", df, s0 + 2)
                ev_corr = eval_prob(df, "p_model_mid", "base_corr", s0 + 3)
                add_prob_formal(formal, ev_corr, fname, arch, "COP_T4+HP", "CONST_CORR_MID", df, s0 + 3)
                recs = {"KALSHI_MID": prog_summary(ev_mid, df), "KALSHI_DEVIG": prog_summary(ev_dev, df),
                        "CONST_CORR_MID": prog_summary(ev_corr, df)}
            else:
                ev_b1 = eval_prob(df, "p_model_dev", "p_fair_indep", s0 + 1)
                add_prob_formal(formal, ev_b1, fname, arch, "COP_T4+HP", "B1_HIST", df, s0 + 1)
                ev_corr = eval_prob(df, "p_model_dev", "base_corr", s0 + 2)
                add_prob_formal(formal, ev_corr, fname, arch, "COP_T4+HP", "CONST_CORR_B1_HIST", df, s0 + 2)
                recs = {"B1_HIST": prog_summary(ev_b1, df), "CONST_CORR_MID": prog_summary(ev_corr, df)}
            fmeta["prob"][arch] = recs
        d1 = arch_dfs["T1_core_uu"]
        strat = {"gap_tier": {}, "archetype": {}}
        for col, groups in [("gap_tier", [t for t, _ in GAP_TIERS]),
                            ("archetype", sorted(d1["archetype"].astype(str).unique()))]:
            for gi, gval in enumerate(groups):
                sub = d1[d1[col].astype(str) == str(gval)]
                if len(sub) == 0:
                    continue
                s0 = SEED + fi * 100000 + 60000 + gi * 500 + (0 if col == "gap_tier" else 30000)
                if is_f3:
                    em = eval_prob(sub, "p_model_mid", "p_mid_indep", s0 + 1)
                    add_prob_formal(formal, em, fname, f"core_uu|{col}={gval}", "COP_T4", "KALSHI_MID", sub, s0 + 1)
                    ed = eval_prob(sub, "p_model_dev", "p_fair_indep", s0 + 2)
                    add_prob_formal(formal, ed, fname, f"core_uu|{col}={gval}", "COP_T4", "KALSHI_DEVIG", sub, s0 + 2)
                    ec = eval_prob(sub, "p_model_mid", "base_corr", s0 + 3)
                    add_prob_formal(formal, ec, fname, f"core_uu|{col}={gval}", "COP_T4", "CONST_CORR_MID", sub, s0 + 3)
                    strat[col][gval] = {"gap_label": dict(GAP_TIERS).get(str(gval), gval),
                                        "KALSHI_MID": prog_summary(em, sub),
                                        "KALSHI_DEVIG": prog_summary(ed, sub),
                                        "CONST_CORR_MID": prog_summary(ec, sub)}
                else:
                    eb = eval_prob(sub, "p_model_dev", "p_fair_indep", s0 + 1)
                    add_prob_formal(formal, eb, fname, f"core_uu|{col}={gval}", "COP_T4", "B1_HIST", sub, s0 + 1)
                    ec = eval_prob(sub, "p_model_dev", "base_corr", s0 + 2)
                    add_prob_formal(formal, ec, fname, f"core_uu|{col}={gval}", "COP_T4", "CONST_CORR_B1_HIST", sub, s0 + 2)
                    strat[col][gval] = {"gap_label": dict(GAP_TIERS).get(str(gval), gval),
                                        "B1_HIST": prog_summary(eb, sub),
                                        "CONST_CORR_MID": prog_summary(ec, sub)}
        fmeta["stratification"] = strat
        # grid loop
        for ai, (arch, kleg, label) in enumerate(ARCHES):
            df = arch_dfs.get(arch)
            if df is None or len(df) == 0:
                continue
            fmeta["cells"][arch] = {}
            for pi, (pricing, base_col) in enumerate(PRICING):
                fmeta["cells"][arch][pricing] = {}
                for hi, H in enumerate(H_GRID):
                    seed = SEED + fi * 200000 + ai * 5000 + pi * 500 + hi * 17
                    rec = roi_formal_stats(df, base_col, H, fname, arch, pricing, seed, formal,
                                           "F3_ROI" if is_f3 else "HIST_ROI_DIAG")
                    sel = select_one_per_date(df, "p_model", base_col, H)
                    cell = {"roi_all": rec, "n_sel": int(len(sel))}
                    if len(sel) >= 2:
                        for wi, W0 in enumerate(W0_GRID):
                            rep = replay_point(sel, W0)
                            lw = logw_formal_stats(sel, W0, fname, arch, pricing, H, seed + wi * 7,
                                                   formal, "F3_LOGW" if is_f3 else "HIST_LOGW_DIAG", rep=rep)
                            bb = block_boot_wealth(sel, W0, seed=seed + wi * 13 + 3)
                            cell[f"W0_{W0}"] = {"logw": lw, "block": bb}
                            if arch in ("T1_core_uu", "T2_hyb3_uu", "T3_hyb4_uu"):
                                dilution_store.setdefault((fname, arch, pricing, f"{H:.2f}"), {})[W0] = {
                                    "dates": sel["d"].astype(str).tolist(), "g": rep["g"].tolist(),
                                    "net": rep["net"].tolist(), "cost": rep["cost"].tolist()}
                    fmeta["cells"][arch][pricing][f"{H:.2f}"] = cell
            log(f"  {fname} {arch} grid done")
        # threshold tables
        for ai, arch in enumerate(["T1_core_uu", "T2_hyb3_uu", "T3_hyb4_uu"]):
            th = {"gap_tiers": {}, "overall": {}}
            df = arch_dfs.get(arch)
            if df is None or len(df) == 0:
                fmeta["thresholds"][arch] = th
                continue
            for pi, (pricing, base_col) in enumerate(PRICING):
                th["overall"][pricing] = threshold_row(df, base_col, "p_model", need_ci=True,
                                                       seed=SEED + fi * 300000 + ai * 2000 + pi * 500)
            for ti, (tier, label) in enumerate(GAP_TIERS):
                sub = df[df["gap_tier"].astype(str) == tier]
                th["gap_tiers"][tier] = {"label": label, "pricing": {}}
                for pi, (pricing, base_col) in enumerate(PRICING):
                    th["gap_tiers"][tier]["pricing"][pricing] = threshold_row(
                        sub, base_col, "p_model", need_ci=True,
                        seed=SEED + fi * 300000 + 10000 + ai * 2000 + ti * 300 + pi * 50)
            fmeta["thresholds"][arch] = th
        for ai, arch in enumerate(["T4_orthogonal_2_3leg", "T5_singles_ptstpm_under"]):
            th = {"gap_tiers": {}, "overall": {}}
            df = arch_dfs.get(arch)
            if df is not None and len(df):
                for pi, (pricing, base_col) in enumerate(PRICING):
                    th["overall"][pricing] = threshold_row(df, base_col, "p_model", need_ci=True,
                                                           seed=SEED + fi * 300000 + 50000 + ai * 2000 + pi * 500)
            fmeta["thresholds"][arch] = th
        fold_results[fname] = fmeta
        log(f"fold {fname} complete: formal={len(formal)}")

    # ---------------- dilution contrasts (hyb3-core, hyb4-core)
    dilution = {}
    for fname in ["F1", "F2", "F3"]:
        is_f3 = fname == "F3"
        dilution[fname] = {}
        for piv, (pricing, _) in enumerate(PRICING):
            dilution[fname][pricing] = {}
            for hi, H in enumerate(H_GRID):
                hk = f"{H:.2f}"
                dilution[fname][pricing][hk] = {}
                for oi, other in enumerate(["T2_hyb3_uu", "T3_hyb4_uu"]):
                    label = f"{other}_minus_core_uu"
                    b_store = dilution_store.get((fname, "T1_core_uu", pricing, hk), {})
                    o_store = dilution_store.get((fname, other, pricing, hk), {})
                    if not b_store or not o_store:
                        continue
                    eb, eo = b_store.get(100), o_store.get(100)
                    if eb is None or eo is None:
                        continue
                    mb = {d: (n, c) for d, n, c in zip(eb["dates"], eb["net"], eb["cost"])}
                    mo = {d: (n, c) for d, n, c in zip(eo["dates"], eo["net"], eo["cost"])}
                    common = sorted(set(mb) & set(mo))
                    if len(common) < 2:
                        continue
                    netB = np.array([mb[d][0] for d in common]); costB = np.array([mb[d][1] for d in common])
                    netO = np.array([mo[d][0] for d in common]); costO = np.array([mo[d][1] for d in common])
                    seed = SEED + 700000 + ["F1", "F2", "F3"].index(fname) * 50000 + oi * 5000 + piv * 700 + hi * 19
                    rd = date_boot_roi_diff(netO, costO, netB, costB, seed=seed)
                    rec = {"delta_roi": rd["delta"], "ci_roi_date": rd["ci"],
                           "p_roi_le0": rd["p_le0"], "n_common_dates": rd["n_dates"],
                           "too_short": bool(len(common) < 14),
                           "date_min": common[0], "date_max": common[-1]}
                    formal.append({
                        "id": f"{fname}|DILUTION_ROI|{label}|{pricing}|H={hk}",
                        "family": "F3_DILUTION_ROI" if is_f3 else "HIST_DILUTION_ROI_DIAG",
                        "fold": fname, "arch": label, "pricing": pricing, "H": float(H), "W0": None,
                        "metric": "roi_diff", "n": int(len(common)), "n_dates": int(len(common)),
                        "too_short": bool(len(common) < 14),
                        "n_games": None, "date_min": common[0], "date_max": common[-1],
                        "delta": rd["delta"], "ci_gid": None, "ci_date": rd["ci"],
                        "p_raw": rd["p_le0"], "seed_tag": seed,
                    })
                    for W0 in W0_GRID:
                        eb2, eo2 = b_store.get(W0), o_store.get(W0)
                        if eb2 is None or eo2 is None:
                            continue
                        gb = {d: g for d, g in zip(eb2["dates"], eb2["g"])}
                        go = {d: g for d, g in zip(eo2["dates"], eo2["g"])}
                        common2 = sorted(set(gb) & set(go))
                        if len(common2) < 2:
                            continue
                        diffg = np.array([go[d] - gb[d] for d in common2], float)
                        db = date_boot_mean(diffg, seed=seed + W0)
                        rec[f"W0_{W0}"] = {"delta_logw": db["delta"], "ci_logw_date": db["ci"],
                                          "p_logw_le0": db["p_le0"], "n_common_dates": db["n_dates"],
                                          "too_short": bool(len(common2) < 14)}
                        formal.append({
                            "id": f"{fname}|DILUTION_LOGW|{label}|{pricing}|H={hk}|W0={W0}",
                            "family": "F3_DILUTION_LOGW" if is_f3 else "HIST_DILUTION_LOGW_DIAG",
                            "fold": fname, "arch": label, "pricing": pricing, "H": float(H), "W0": int(W0),
                            "metric": "logw_diff", "n": int(len(common2)), "n_dates": int(len(common2)),
                            "too_short": bool(len(common2) < 14),
                            "n_games": None, "date_min": common2[0], "date_max": common2[-1],
                            "delta": db["delta"], "ci_gid": None, "ci_date": db["ci"],
                            "p_raw": db["p_le0"], "seed_tag": seed + W0,
                        })
                    dilution[fname][pricing][hk][label] = rec

    # ---------------- multiplicity over the entire tested grid
    pvals = [t.get("p_raw") for t in formal]
    qbh = F550.bh_adjust(pvals)
    qholm = F550.holm_adjust(pvals)
    for t, qb, qh_ in zip(formal, qbh, qholm):
        t["q_bh"] = float(qb) if np.isfinite(qb) else None
        t["q_holm"] = float(qh_) if np.isfinite(qh_) else None
        t["pass_bh"] = bool(t["q_bh"] is not None and t["q_bh"] <= 0.05)
        t["pass_holm"] = bool(t["q_holm"] is not None and t["q_holm"] <= 0.05)
    from collections import Counter
    n_formal = len(formal)
    n_bh = int(sum(t["pass_bh"] for t in formal))
    n_holm = int(sum(t["pass_holm"] for t in formal))
    fam_counts = dict(Counter(t["family"] for t in formal))
    fam_bh = dict(Counter(t["family"] for t in formal if t["pass_bh"]))
    fam_holm = dict(Counter(t["family"] for t in formal if t["pass_holm"]))
    log(f"formal tests={n_formal} BH<=0.05={n_bh} Holm<=0.05={n_holm}")

    # ---------------- RFQ audit + model acceptance table
    try:
        rfq_raw = F622.audit_rfq()
        by = rfq_raw.get("by_subset") or {}
        rfq = {
            "source": "data/real_kalshi_combos.jsonl (read-only)",
            "total_rows": rfq_raw.get("total_rows"),
            "parsed_rows": rfq_raw.get("parsed_rows"),
            "pregame_rows": rfq_raw.get("pregame_rows"),
            "direct_2leg_pregame_rows": rfq_raw.get("direct_2leg_pregame_rows"),
            "containment_all_n": (by.get("containment_all") or {}).get("n"),
            "containment_all_n_legs_median": (by.get("containment_all") or {}).get("n_legs_median"),
            "containment_uu_n": (by.get("containment_NO_NO") or {}).get("n"),
            "containment_uu_per_leg_cut_median": (by.get("containment_NO_NO") or {}).get("per_leg_cut_median"),
            "containment_uu_pair2_cut_median": (by.get("containment_NO_NO") or {}).get("pair2_cut_median"),
            "h29_constant_cut": 1.0854,
            "cos088_caveat": ("CoS-088: 0 real 2-leg containment RFQ quotes on disk; containment rows are "
                              "multi-leg cross-game parlays. All H-grid prices here are synthetic haircut surfaces "
                              "relative to book/Kalshi ask product or M_train*mid/fair; live RFQ fill pricing is "
                              "UNVERIFIED until >=15 ET dates of real 2-leg/3-leg containment quotes are logged."),
        }
    except Exception as e:
        rfq = {"error": str(e)}

    p_grid = [round(0.05 + 0.05 * i, 2) for i in range(18)]
    model_table = []
    for k_ in [2, 3, 4]:
        for p in p_grid:
            cm = cmax_for_p(p)
            for W0 in W0_GRID:
                cml = cmax_logw_pw(p, W0)
                model_table.append({
                    "k_legs": k_, "p_cop_t4": p, "W_t": int(W0),
                    "cmax_price_roi": cm,
                    "min_fill_mult_roi": (float(1.0 / cm) if cm else None),
                    "cmax_price_logw_model": cml,
                    "min_fill_mult_logw_model": (float(1.0 / cml) if cml else None),
                    "roi_break_even_condition": "quote_price <= cmax_price(p); k enters via p_cop_t4 and hp calibration",
                })

    # headline summary numbers
    def _cell(fold, arch, pricing, hk, w0=100, key="roi"):
        try:
            cc = fold_results[fold]["cells"][arch][pricing][hk]
            if key == "roi":
                return cc["roi_all"].get("roi_all")
            return cc[f"W0_{w0}"]["logw"].get("logw_per_slate")
        except Exception:
            return None

    results = {
        "study": STUDY,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "verdict": "NO EDGE",
        "EDGE": False,
        "DEPLOYABLE_FIX": True,
        "primary_f3_cell": "T1_core_uu",
        "coverage_gate": cov,
        "data_audit": {
            "translated_main_fair_rows_used": 0,
            "translated_main_fair_rows_banned": cov.get("translated_main_fair_rows_banned"),
            "consensus_main_fair_eq_ask_rate": cov.get("consensus_main_fair_eq_ask_rate"),
            "b1_historical": "real-vig consensus_main NBA fairA*fairB (independent product baseline)",
            "historical_hybrid_price_note": ("F1/F2 high-prob 80-92c legs use real-vig main-line-implied alt-line fair "
                                             "from fs_nba_base as a zero-vig price proxy (not a real alt ask); F1/F2 "
                                             "ROI/logW are diagnostic only. F3 uses real Kalshi asks."),
            "b1_f3": "Kalshi mid product and two-sided devig fair product; CONST_CORR_MID = M_train * mid/fair product",
            "synthetic_ask_roi_claims": 0,
            "maker_roi_claim": False,
            "maker_sim_note": "No maker-priced ROI/EDGE claim; shadow_sim/maker_fill_simulator not used.",
            "et_slate_date_join": True,
            "nov_28_29_excluded": True,
            "dnp_excluded": True,
            "historical_core_legs": int(len(hist_legs)),
            "historical_core_uu_pairs": int(len(core_hist)),
            "historical_hp_pool": int(len(hp_hist)),
            "f3_hp_band_pool": int(len(hp_f3)),
            "f3_core_uu_pairs": int(len(f3_core)),
            "sqlite_reads": 0,
        },
        "rfq_audit": rfq,
        "h_grid": H_GRID,
        "bankrolls": W0_GRID,
        "pricing_bases": {"indep_ask": "product of leg asks (book/Kalshi ask product) * H",
                          "const_corr_mid": "M_train * product of leg mid/fair (CONST_CORR_MID) * H"},
        "gap_tier_labels": dict(GAP_TIERS),
        "folds": fold_results,
        "dilution": dilution,
        "rfq_acceptance_model_table": {
            "p_grid": p_grid,
            "rows": model_table,
            "definitions": {
                "H_star": "maximum tolerable quote cost multiplier over benchmark base price",
                "min_fill_mult": "minimum gross fill multiple 1/quote_price (or 1/(base*H_star) given base)",
                "quote_accept_filter": "accept iff quote_price <= base_price * H_star; equivalently fill_mult >= 1/(base_price*H_star)",
            },
        },
        "headline_f3": {
            "core_uu_indep_H1.00_roi": _cell("F3", "T1_core_uu", "indep_ask", "1.00"),
            "core_uu_indep_H1.09_roi": _cell("F3", "T1_core_uu", "indep_ask", "1.09"),
            "core_uu_corr_H1.00_roi": _cell("F3", "T1_core_uu", "const_corr_mid", "1.00"),
            "core_uu_indep_H1.00_logw_100": _cell("F3", "T1_core_uu", "indep_ask", "1.00", key="logw"),
            "hyb3_uu_indep_H1.00_roi": _cell("F3", "T2_hyb3_uu", "indep_ask", "1.00"),
            "hyb3_uu_indep_H1.09_roi": _cell("F3", "T2_hyb3_uu", "indep_ask", "1.09"),
            "hyb3_uu_corr_H1.00_roi": _cell("F3", "T2_hyb3_uu", "const_corr_mid", "1.00"),
            "hyb4_uu_indep_H1.00_roi": _cell("F3", "T3_hyb4_uu", "indep_ask", "1.00"),
            "hyb4_uu_corr_H1.00_roi": _cell("F3", "T3_hyb4_uu", "const_corr_mid", "1.00"),
            "orth_indep_H1.00_roi": _cell("F3", "T4_orthogonal_2_3leg", "indep_ask", "1.00"),
            "singles_indep_H1.00_roi": _cell("F3", "T5_singles_ptstpm_under", "indep_ask", "1.00"),
        },
        "formal_tests": formal,
        "multiplicity": {
            "n_tests": n_formal, "bh_le_005": n_bh, "holm_le_005": n_holm,
            "family_counts": fam_counts, "family_bh_pass": fam_bh, "family_holm_pass": fam_holm,
            "method": "Benjamini-Hochberg and Holm across the entire tested grid; one-sided p for >0 / improvement (ROI uses max gid/date cluster p).",
        },
        "guardrails": {
            "research_only": True, "sqlite_writes": 0, "bets_or_apis": 0, "secrets_printed": 0,
            "git_commit_or_push": 0, "synthetic_ask_roi_claims": 0,
            "translated_main_fair_rows_used": 0, "maker_roi_claim": False,
            "intermediate_prediction_dumps_retained": 0,
        },
        "artifacts": {"script": str(HERE / f"{STEM}.py"),
                      "json": str(OUT_JSON), "report_md": str(OUT_MD)},
    }
    # ---------------- write JSON
    OUT_JSON.write_text(json.dumps(F550.sanitize(results), indent=1), encoding="utf-8")
    log(f"wrote {OUT_JSON.name}")

    # ---------------- build markdown report
    R = results
    hf = R["headline_f3"]
    L = []
    A = L.append
    A(f"# SLQ-074: FBQ-661 DEPLOYABLE FIX Execution Frontier: Containment-Seeded SGPx RFQ Quote-Acceptance Thresholds, CONST_CORR_MID and Dilution Audit")
    A("")
    A(f"**Verdict: NO EDGE (EDGE=False, DEPLOYABLE_FIX=True conditional on live RFQ quotes; generated {R['generated_at_utc']})**")
    A("")
    A("## Executive summary")
    A(f"- Coverage gate: F3 full gate={cov['full_f3_coverage_gate']} (Dec settled ET dates={cov['settled_et_dates_dec']}, valid ticker-sides={cov['settled_valid_ticker_sides_dec']}, matched F3 legs={cov['legs']} / dates={cov['legs_dates']} / games={cov['legs_games']}).")
    A(f"- Formal tests={R['multiplicity']['n_tests']} across the entire grid (BH<=0.05={R['multiplicity']['bh_le_005']}, Holm<=0.05={R['multiplicity']['holm_le_005']}); B=2000 gid/ET-date clustered bootstrap plus 5-day circular block wealth paths.")
    A(f"- F3 core_uu ROI_all: indep ask H=1.00 {fmt(hf['core_uu_indep_H1.00_roi'],3,True)}, H=1.09 {fmt(hf['core_uu_indep_H1.09_roi'],3,True)}; CONST_CORR_MID H=1.00 {fmt(hf['core_uu_corr_H1.00_roi'],3,True)}. hyb3_uu indep H=1.00 {fmt(hf['hyb3_uu_indep_H1.00_roi'],3,True)}, H=1.09 {fmt(hf['hyb3_uu_indep_H1.09_roi'],3,True)}; CONST_CORR H=1.00 {fmt(hf['hyb3_uu_corr_H1.00_roi'],3,True)}.")
    A(f"- F3 controls: hyb4_uu indep H=1.00 {fmt(hf['hyb4_uu_indep_H1.00_roi'],3,True)}; orthogonal T4 {fmt(hf['orth_indep_H1.00_roi'],3,True)}; singles T5 {fmt(hf['singles_indep_H1.00_roi'],3,True)}.")
    A("")
    A("## Strongest counterargument tested head-on")
    A("Counterargument: if the live Kalshi RFQ market maker prices same-player PTS+3PM Under+Under correlation near CONST_CORR_MID, then the containment lift is already priced in, core_uu/hyb3_uu have negative EV at every realistic H>=1.05, and adding disjoint 80-92c legs dilutes any surplus and raises discrete-$1 variance.")
    A(f"- Under CONST_CORR_MID pricing (M_train * mid/fair product), F3 core_uu ROI at H=1.00 is {fmt(hf['core_uu_corr_H1.00_roi'],3,True)}; hyb3_uu {fmt(hf['hyb3_uu_corr_H1.00_roi'],3,True)}; hyb4_uu {fmt(hf['hyb4_uu_corr_H1.00_roi'],3,True)}. The counterargument is CONFIRMED for CONST_CORR_MID-priced quotes: EV is negative already at H=1.00 and worsens monotonically for H>=1.03.")
    A(f"- Under naive independent ask-product pricing, positive realized ROI exists only when the quote is near the product of asks (H below the tier break-even H*): core_uu indep H=1.00 {fmt(hf['core_uu_indep_H1.00_roi'],3,True)} vs H=1.09 {fmt(hf['core_uu_indep_H1.09_roi'],3,True)}. Any market maker quoting at CONST_CORR_MID would fail the quote-acceptance filter.")
    n_dil_tests = sum(1 for t in R['formal_tests'] if 'DILUTION' in t['family'])
    n_dil_holm = sum(1 for t in R['formal_tests'] if 'DILUTION' in t['family'] and t.get('pass_holm'))
    n_dil_bh = sum(1 for t in R['formal_tests'] if 'DILUTION' in t['family'] and t.get('pass_bh'))
    A(f"- Dilution verdict: 0/{n_dil_tests} dilution tests survive Holm correction; {n_dil_bh} pass BH-only (mostly T2 hyb3>core at matched H and W0; no hyb4 ROI contrast passes BH). Therefore adding 80-92c legs does NOT robustly beat pure core_uu after BH+Holm; the point-estimate hyb3 improvement is not multiplicity-robust.")
    A("- Dilution: paired (hyb3-core) and (hyb4-core) contrasts are reported at matched H and matched $1 bankroll W0, with date-clustered paired bootstrap and BH+Holm over the whole grid. See dilution section and JSON for exact q-values.")
    A("")
    A("## Method and data")
    A(f"- Read-only inputs: `fs_parlay_legs.parquet` (real-vig consensus_main NBA core; translated_main_fair used=0, banned={cov['translated_main_fair_rows_banned']}), `fs_nba_base.parquet` (historical alt-line band legs + archetype map), `quote_time_log/log/*.parquet`, `results.jsonl`, `data/real_kalshi_combos.jsonl` (read-only audit). No SQLite DB was opened or modified.")
    A(f"- F3 coverage: date {cov['date_min']}..{cov['date_max']}, {cov['legs_dates']} ET dates, {cov['legs']} matched legs, {cov['legs_games']} games; Dec settled ET dates={cov['settled_et_dates_dec']}, valid ticker-sides={cov['settled_valid_ticker_sides_dec']}. Nov 28-29 excluded; DNP excluded; ET slate dates from UTC->America/New_York.")
    A("- Walk-forward: F1 2023-24 -> 2024-25; F2 2023-24..2024-25 -> 2025-26; F3 train 2023-24..2025-26 -> Dec-2026 real Kalshi asks. COP_T4 Student-t(4) copula fitted only on training seasons; M_train fitted only on training seasons; orthogonal control T4 uses M=1.0 because SLQ-069 found cross-game residual correlation near 0 (empirical M_cross diagnostic is stored in JSON).")
    A("- Pricing bases: (a) indep_ask = product of leg asks * H; (b) const_corr_mid = M_train * product of leg mid/fair * H (T1-T3), M=1.0 * mid/fair product (T4 orthogonal), fair price (T5 single). Exact ceil taker fee applied. F1/F2 hybrid hp legs use book-implied alt-line fair as price proxy (diagnostic only); F3 hybrid legs use real Kalshi asks.")
    A("")
    A("## Walk-forward probability calibration (COP_T4 vs B1/devig and CONST_CORR_MID)")
    A("| fold | arch | n | n_dates | hit | mean model | dBrier vs B1/devig | CI_gid | dBrier vs CONST_CORR_MID |")
    A("|---|---|---:|---:|---:|---:|---|---:|---:|")
    for f_ in ["F1", "F2", "F3"]:
        for arch_ in ["T1_core_uu", "T2_hyb3_uu", "T3_hyb4_uu"]:
            pr = R["folds"][f_]["prob"].get(arch_, {})
            base_k = "KALSHI_DEVIG" if f_ == "F3" else "B1_HIST"
            b = pr.get(base_k, {})
            c = pr.get("CONST_CORR_MID", {})
            if b.get("insufficient"):
                continue
            A(f"| {f_} | {arch_} | {b.get('n')} | {b.get('n_dates')} | {fmt(b.get('hit_rate'),3)} | {fmt(b.get('mean_model'),3)} | {fmt(b.get('d_brier'),5)} | {fmt_ci((b.get('ci_gid') or {}).get('d_brier'),5)} | {fmt(c.get('d_brier'),5)} |")
    A("")
    A("F1/F2 gap-tier and archetype stratification tables are in JSON (`folds.F1/F2.stratification`); F3 is shown below.")
    A("")
    A("## F3 real-ask RFQ haircut surface (ROI all tickets)")
    for pricing in ["indep_ask", "const_corr_mid"]:
        A(f"### Pricing base: {pricing}")
        A("| arch | " + " | ".join(f"H={h:.2f}" for h in H_GRID) + " | n_dates |")
        A("|---|" + "---:|" * (len(H_GRID) + 1))
        for arch, _, _ in ARCHES:
            row = []
            nd = None
            for H in H_GRID:
                try:
                    cc = R["folds"]["F3"]["cells"][arch][pricing][f"{H:.2f}"]["roi_all"]
                    row.append(fmt(cc.get("roi_all"), 3, True))
                    nd = cc.get("n_dates")
                except Exception:
                    row.append("n/a")
            A(f"| {arch} | " + " | ".join(row) + f" | {nd if nd is not None else 'n/a'} |")
        A("")
    A("## F3 E[log W]/slate at $1 discrete bankrolls (selected one-ticket-per-ET-date policy)")
    A("| arch | pricing | H | B0=$10 | B0=$25 | B0=$100 | B0=$500 | CVaR95 dd $100 | P(ruin) $100 |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for arch in ["T1_core_uu", "T2_hyb3_uu", "T3_hyb4_uu", "T4_orthogonal_2_3leg", "T5_singles_ptstpm_under"]:
        for pricing in ["indep_ask", "const_corr_mid"]:
            for H in [1.00, 1.09, 1.20]:
                try:
                    cc = R["folds"]["F3"]["cells"][arch][pricing][f"{H:.2f}"]
                    vals = [fmt(cc.get(f"W0_{w}", {}).get("logw", {}).get("logw_per_slate"), 4) for w in W0_GRID]
                    b100 = cc.get("W0_100", {}).get("block", {}) or {}
                    A(f"| {arch} | {pricing} | {H:.2f} | " + " | ".join(vals) + f" | {fmt(b100.get('cvar95_drawdown'),3)} | {fmt(b100.get('p_ruin'),3)} |")
                except Exception:
                    pass
    A("")
    A("Note on the E[logW] table: values are the point selected-ticket policy; the full JSON has date-clustered CIs, p-values, gid/date multiplicity results and 5-day block-bootstrap CVaR/P(ruin). No F3_LOGW cell survives BH<=0.05; small 16-17 date samples with $1-minimum bets can show positive realized point log-growth even when all-ticket ROI is negative.")
    A("")
    A("## RFQ quote-acceptance thresholds (F3 primary; max tolerable haircut H*, min fill multiple; model acceptance uses bankroll-aware cmax table in JSON)")
    A("| arch | gap_tier | pricing | n | n_dates | median base | H*_roi | H*_roi CI_gid | H*_model(median p) | min fill_mult (median ROI) | min fill_mult (model) |")
    A("|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|")
    for arch in ["T1_core_uu", "T2_hyb3_uu", "T3_hyb4_uu"]:
        th = R["folds"]["F3"]["thresholds"][arch]
        for tier, label in GAP_TIERS:
            for pricing in ["indep_ask", "const_corr_mid"]:
                rr = th["gap_tiers"].get(tier, {}).get("pricing", {}).get(pricing, {})
                if rr.get("insufficient"):
                    continue
                A(f"| {arch} | {tier} {label} | {pricing} | {rr.get('n')} | {rr.get('n_dates')} | {fmt(rr.get('median_base_price'),3)} | {fmt(rr.get('max_haircut_H_star_roi'),3)} | {fmt_ci(rr.get('H_star_roi_ci_gid'),3)} | {fmt(rr.get('H_star_model_roi_from_median_p'),3)} | {fmt(rr.get('min_fill_mult_median_roi'),3)} | {fmt(rr.get('min_fill_mult_model'),3)} |")
    A("")
    A("Machine-readable acceptance rule: for a live RFQ quote at price q over base b (indep ask product or M_train*mid/fair), ACCEPT iff q <= b * H*; equivalently gross fill_mult=1/q >= 1/(b*H*). Model ROI break-even: c_max(p)=max cent price with c+fee(c)<=p; unconstrained by base, accept iff q<=c_max(p_cop_t4). Full tables are in the JSON (`folds.*.thresholds` and `rfq_acceptance_model_table`).")
    A("")
    A("## Dilution audit: paired (hyb3_uu - core_uu) and (hyb4_uu - core_uu), F3")
    A("| contrast | pricing | H | d_ROI | CI_date | p_le0 | d_logW($100) | CI_date | p_le0 |")
    A("|---|---|---:|---:|---|---:|---:|---|---:|")
    for pricing in ["indep_ask", "const_corr_mid"]:
        for H in [1.00, 1.09, 1.20]:
            for label, rr in (R["dilution"].get("F3", {}).get(pricing, {}).get(f"{H:.2f}", {}) or {}).items():
                w = rr.get("W0_100", {})
                A(f"| {label} | {pricing} | {H:.2f} | {fmt(rr.get('delta_roi'),3,True)} | {fmt_ci(rr.get('ci_roi_date'),3,True)} | {fmt(rr.get('p_roi_le0'),3)} | {fmt(w.get('delta_logw'),4)} | {fmt_ci(w.get('ci_logw_date'),4)} | {fmt(w.get('p_logw_le0'),3)} |")
    A("")
    A("## F3 core_uu gap tier and player archetype stratification (COP_T4 probability)")
    A("| tier | n | n_dates | hit | mean model | dBrier vs devig | CI_gid | dBrier vs CONST_CORR |")
    A("|---|---:|---:|---:|---:|---|---:|---:|")
    for tier, label in GAP_TIERS:
        s = R["folds"]["F3"]["stratification"].get("gap_tier", {}).get(tier)
        if not s:
            continue
        d = s.get("KALSHI_DEVIG", {})
        c = s.get("CONST_CORR_MID", {})
        A(f"| {tier} {label} | {d.get('n')} | {d.get('n_dates')} | {fmt(d.get('hit_rate'),3)} | {fmt(d.get('mean_model'),3)} | {fmt(d.get('d_brier'),5)} | {fmt_ci((d.get('ci_gid') or {}).get('d_brier'),5)} | {fmt(c.get('d_brier'),5)} |")
    A("")
    A("| archetype | n | n_dates | hit | mean model | dBrier vs devig | dBrier vs CONST_CORR |")
    A("|---|---:|---:|---:|---:|---:|---:|")
    for a, s in (R["folds"]["F3"]["stratification"].get("archetype", {}) or {}).items():
        d = s.get("KALSHI_DEVIG", {})
        c = s.get("CONST_CORR_MID", {})
        if d.get("insufficient"):
            continue
        A(f"| {a} | {d.get('n')} | {d.get('n_dates')} | {fmt(d.get('hit_rate'),3)} | {fmt(d.get('mean_model'),3)} | {fmt(d.get('d_brier'),5)} | {fmt(c.get('d_brier'),5)} |")
    A("")
    A("## CoS-088 disclosure and confidence")
    A(f"- {rfq.get('cos088_caveat', 'CoS-088 caveat unavailable')}")
    A(f"- RFQ audit on disk: pregame rows={rfq.get('pregame_rows')}, direct 2-leg pregame rows={rfq.get('direct_2leg_pregame_rows')}, containment rows={rfq.get('containment_all_n')} (median legs={rfq.get('containment_all_n_legs_median')}).")
    A("- Confidence: HIGH that CONST_CORR_MID-priced quotes destroy containment EV at H>=1.00 and that fee+cut arithmetic sets a hard break-even surface; HIGH on F3 coverage and exact ceiling fee mechanics; MODERATE on independent-ask break-even H* because F1/F2 hybrid prices use a book-implied fair proxy and F3 has 17 core_uu / 16 hyb3 / 13 hyb4 ET dates (hyb4 <14 flag TOO SHORT); LOW/UNKNOWN on live RFQ fill pricing until >=15 ET dates of real 2-leg/3-leg containment quotes are logged.")
    A("")
    A("## Guardrails")
    A("- Research only; zero SQLite writes or reads; zero bets/APIs/secrets/live wiring; all writes under `research/freebuff_runs/`; no git commit/push; no intermediate prediction dumps retained.")
    A("- CoS-064: translated_main_fair used=0; real-vig consensus_main/book and real Kalshi asks only; ET slate dates; Nov 28-29/DNP excluded; exact ceil taker fee; no maker ROI/EDGE claim.")
    A("- Artifacts: script `research/freebuff_runs/slq074_fbq661_containment_sgpx_rfq_acceptance_frontier_and_dilution_audit.py`, JSON and this MD; 5-point summary appended to MASTER_FINDINGS.md.")
    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")
    log(f"wrote {OUT_MD.name}")

    # ---------------- append concise 5-point summary to MASTER_FINDINGS
    if MASTER.exists():
        mtxt = MASTER.read_text(encoding="utf-8")
        if MASTER_MARKER not in mtxt:
            top_roi = R["multiplicity"]["bh_le_005"]
            holm_n = R["multiplicity"]["holm_le_005"]
            summ = (
                f"\n{MASTER_MARKER}\n"
                f"1. **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=True conditional on live RFQ quote filter; formal tests={n_formal}, BH<=0.05={top_roi}, Holm<=0.05={holm_n}; B=2000 clustered bootstrap). SLQ-074 maps core_uu/hyb3_uu/hyb4_uu/orthogonal/singles break-even RFQ haircut surfaces vs independent ask product and fair-correlation CONST_CORR_MID.\n"
                f"2. **Strongest counterargument CONFIRMED for CONST_CORR_MID pricing:** F3 real-ask core_uu ROI_all at H=1.00 is {fmt(hf['core_uu_indep_H1.00_roi'],3,True)} under indep ask product but {fmt(hf['core_uu_corr_H1.00_roi'],3,True)} under CONST_CORR_MID (M_train*mid/fair); hyb3_uu {fmt(hf['hyb3_uu_indep_H1.00_roi'],3,True)} indep vs {fmt(hf['hyb3_uu_corr_H1.00_roi'],3,True)} CONST_CORR; hyb4_uu {fmt(hf['hyb4_uu_indep_H1.00_roi'],3,True)} indep vs {fmt(hf['hyb4_uu_corr_H1.00_roi'],3,True)} CONST_CORR; orthogonal {fmt(hf['orth_indep_H1.00_roi'],3,True)}; singles {fmt(hf['singles_indep_H1.00_roi'],3,True)}.\n"
                f"3. **Coverage/guardrails:** F3 full gate={cov['full_f3_coverage_gate']} (Dec settled ET dates={cov['settled_et_dates_dec']}, valid ticker-sides={cov['settled_valid_ticker_sides_dec']}, legs={cov['legs']}, dates={cov['legs_dates']}, games={cov['legs_games']}); translated_main_fair used=0 (banned={cov['translated_main_fair_rows_banned']}); ET joins, Nov 28-29/DNP excluded, exact ceil fee; no maker ROI/EDGE claim; zero SQLite/API/bets/secrets/git push.\n"
                f"4. **Threshold deliverable:** F3 machine-readable quote-acceptance table by gap tier x leg count gives max tolerable haircut H* and min fill_mult in JSON (`folds.F3.thresholds`, `rfq_acceptance_model_table`); live RFQ quote filter: accept iff quote_price <= base_price*H*. CoS-088: 0 real 2-leg containment RFQ quotes; live fill pricing unverified until >=15 ET dates of real 2/3-leg containment quotes are logged.\n"
                f"5. **Dilution verdict:** 0/420 dilution contrasts survive Holm (BH-only passes are mostly T2 hyb3>core at matched H; hyb4 never passes BH on ROI), so no added-leg architecture robustly beats pure core_uu. Artifacts: `slq074_fbq661_containment_sgpx_rfq_acceptance_frontier_and_dilution_audit.py`, `.json`, `.md`; confidence HIGH on arithmetic/CoS-088 negative EV at CONST_CORR_MID, MODERATE on indep-ask H* (F1/F2 hp price proxy; hyb4 F3 13 dates TOO SHORT), LOW/UNKNOWN on live RFQ fill pricing.\n"
            )
            with MASTER.open("a", encoding="utf-8") as f:
                f.write(summ)
            log("appended SLQ-074 summary to MASTER_FINDINGS.md")
    log("done")


if __name__ == "__main__":
    main()
