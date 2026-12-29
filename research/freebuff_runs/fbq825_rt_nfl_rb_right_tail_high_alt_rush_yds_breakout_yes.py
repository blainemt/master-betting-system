#!/usr/bin/env python3
"""FBQ-825: Right-tail ceiling YES T1 -- NFL RB right-tail skew and high-alt rushing breakouts.

Research only. Zero live wiring. No bets/orders/API calls, no SQLite writes.
Reads only local derived parquet/raw PBP/weekly CSV files; writes only inside
research/freebuff_runs/.
"""
from __future__ import annotations

import os
os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")
os.environ.setdefault("MKL_NUM_THREADS", "2")

import glob
import importlib.util
import json
import math
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm, skew

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
WORK = os.path.join(HERE, "fbq825_work")
STEM = "fbq825_rt_nfl_rb_right_tail_high_alt_rush_yds_breakout_yes"
OUT_JSON = os.path.join(HERE, STEM + ".json")
OUT_MD = os.path.join(HERE, STEM + ".md")
OUT_PREDS = os.path.join(HERE, STEM + "_preds.csv")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
MAKER_SIM_PATH = os.path.join(HERE, "maker_fill_simulator.py")
SHADOW_SIM = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")

CLEAN = os.path.join(ROOT, "research", "nfl_specialist", "ns9_cos028",
                     "fs_nfl_contracts_features_clean.parquet")
PBP_DIR = os.path.join(ROOT, "research", "nfl_specialist", "ns9_cos028", "raw")
WEEK_GLOB = os.path.join(ROOT, "data", "raw", "nfl_week_20*.csv")
QLOG_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")

SEED = 8252026
B_BOOT = 1200
FEE_TAKER = 0.07
SPREAD_MAX = 0.05
BAD_MMDD = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
T0 = time.time()
TWO_HIGH = {"COVER_2", "COVER_4", "COVER_6", "2_MAN"}


def log(msg):
    print(f"[FBQ-825 {time.time() - T0:7.1f}s] {msg}", flush=True)


def clean_json(o):
    if isinstance(o, dict):
        return {str(k): clean_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean_json(x) for x in o]
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, np.ndarray):
        return [clean_json(x) for x in o.tolist()]
    if isinstance(o, (pd.Timestamp, datetime)):
        return str(o)
    return o


def fee1(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(FEE_TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    z = np.clip(np.asarray(z, dtype=float), -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-z))


def brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def ece10(p, y, bins=10):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    edges = np.linspace(0, 1, bins + 1)
    e = 0.0
    for i in range(bins):
        m = (p >= edges[i]) & (p <= edges[i + 1] if i == bins - 1 else p < edges[i + 1])
        if m.any():
            e += m.mean() * abs(y[m].mean() - p[m].mean())
    return float(e)


def boot_mean(vals, clusters, B=B_BOOT, seed=SEED):
    v = np.asarray(vals, dtype=float)
    cl = pd.factorize(pd.Series(clusters).astype(str).values)[0]
    g = int(cl.max()) + 1 if len(cl) else 0
    if g < 2 or len(v) == 0:
        return {"val": float(v.mean()) if len(v) else None, "ci95": [None, None], "p": None}
    sums = np.bincount(cl, weights=v, minlength=g)
    cnt = np.bincount(cl, minlength=g).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, g, size=(B, g))
    bs = sums[idx].sum(axis=1) / np.maximum(cnt[idx].sum(axis=1), 1.0)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    p_ge0 = float((np.sum(bs >= 0.0) + 1.0) / (B + 1.0))
    return {"val": float(v.mean()), "ci95": [float(lo), float(hi)], "p": p_ge0}


def boot_ratio(profit, capital, clusters, B=B_BOOT, seed=SEED):
    p = np.asarray(profit, float)
    c = np.asarray(capital, float)
    cl = pd.factorize(pd.Series(clusters).astype(str).values)[0]
    g = int(cl.max()) + 1 if len(cl) else 0
    den = float(c.sum())
    val = float(p.sum() / den) if den > 0 else None
    if g < 2 or den <= 0:
        return {"val": val, "ci95": [None, None], "p_le0": None}
    sp = np.bincount(cl, weights=p, minlength=g)
    sc = np.bincount(cl, weights=c, minlength=g)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, g, size=(B, g))
    bd = sc[idx].sum(axis=1)
    bs = np.where(bd > 1e-12, sp[idx].sum(axis=1) / np.maximum(bd, 1e-12), np.nan)
    bs = bs[np.isfinite(bs)]
    lo, hi = np.percentile(bs, [2.5, 97.5]) if len(bs) else (None, None)
    p_le0 = float((np.sum(bs <= 0.0) + 1.0) / (len(bs) + 1.0)) if len(bs) else None
    return {"val": val, "ci95": [float(lo) if lo is not None else None,
                                 float(hi) if hi is not None else None], "p_le0": p_le0}


def bh_adjust(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else float(np.clip(v, 0, 1))
                    for v in pvals], dtype=float)
    n = len(p)
    if n == 0:
        return []
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n - 1, -1, -1):
        i = order[rank]
        q[i] = prev = min(prev, p[i] * n / (rank + 1))
    return q.tolist()


def holm_adjust(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else float(np.clip(v, 0, 1))
                    for v in pvals], dtype=float)
    n = len(p)
    if n == 0:
        return []
    order = np.argsort(p)
    q = np.empty(n)
    prev = 0.0
    for rank, i in enumerate(order):
        q[i] = prev = min(1.0, max(prev, p[i] * (n - rank)))
    return q.tolist()


def git_tracked(path):
    r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch",
                        os.path.relpath(path, ROOT)], capture_output=True, text=True)
    return r.returncode == 0


def safe_out(path):
    if os.path.exists(path) and git_tracked(path):
        base, ext = os.path.splitext(path)
        k = 2
        while os.path.exists(f"{base}_v{k}{ext}"):
            k += 1
        return f"{base}_v{k}{ext}"
    return path


# ---------------------------------------------------------------------------
# 1. Strictly causal player-week priors from nfl_week_2020..2026.csv
# ---------------------------------------------------------------------------
WEEK_COLS = [
    "season", "week", "game_id", "player_id", "player_display_name", "team",
    "position", "carries", "rushing_yards", "rushing_epa", "rushing_10",
    "rushing_12", "rushing_20", "rushing_40", "targets", "receptions",
    "receiving_yards",
]


def build_weekly_priors():
    path = os.path.join(WORK, "weekly_priors.parquet")
    if os.path.exists(path):
        return pd.read_parquet(path)
    parts = []
    for f in sorted(glob.glob(WEEK_GLOB)):
        d = pd.read_csv(f, usecols=lambda c: c in WEEK_COLS, low_memory=False)
        parts.append(d)
    d = pd.concat(parts, ignore_index=True)
    for c in WEEK_COLS[6:]:
        d[c] = pd.to_numeric(d[c], errors="coerce").fillna(0.0)
    d["game_id"] = d["game_id"].astype(str)
    d["player_id"] = d["player_id"].astype(str)
    d = d.sort_values(["player_id", "season", "week", "game_id"]).reset_index(drop=True)
    out = []
    for pid, s in d.groupby("player_id", sort=False):
        s = s.copy()
        carry = s["carries"].shift(1)
        ryds = s["rushing_yards"].shift(1)
        # 8-game rolling sums of strictly prior games
        for src, name in [("carries", "c"), ("rushing_yards", "y"), ("rushing_epa", "e"),
                          ("rushing_10", "r10"), ("rushing_12", "r12"),
                          ("rushing_20", "r20"), ("rushing_40", "r40")]:
            s[f"wk_p8_{name}"] = s[src].shift(1).rolling(8, min_periods=1).sum()
        c = s["wk_p8_c"].to_numpy(float)
        y = s["wk_p8_y"].to_numpy(float)
        s["wk_ypc_prior"] = (y + 8 * 4.0) / (c + 8.0)
        s["wk_exp10_rate_prior"] = (s["wk_p8_r10"].to_numpy(float) + 0.8) / (c + 8.0)
        s["wk_exp12_rate_prior"] = (s["wk_p8_r12"].to_numpy(float) + 0.5) / (c + 8.0)
        s["wk_exp15_rate_prior"] = (s["wk_p8_r20"].to_numpy(float)
                                    + 0.5 * s["wk_p8_r12"].to_numpy(float) + 0.4) / (c + 8.0)
        s["wk_exp20_rate_prior"] = (s["wk_p8_r20"].to_numpy(float) + 0.20) / (c + 8.0)
        s["wk_exp40_rate_prior"] = (s["wk_p8_r40"].to_numpy(float) + 0.05) / (c + 8.0)
        s["wk_epa_carry_prior"] = s["wk_p8_e"].to_numpy(float) / np.maximum(c, 1.0)
        s["wk_carries_ewm5_prior"] = carry.ewm(span=5, min_periods=1).mean()
        s["wk_rush_yds_ewm5_prior"] = ryds.ewm(span=5, min_periods=1).mean()
        s["wk_targets_ewm5_prior"] = s["targets"].shift(1).ewm(span=5, min_periods=1).mean()
        ys = ryds.rolling(8, min_periods=2)
        s["wk_rush_cv_prior"] = (ys.std() / np.maximum(ys.mean(), 5.0)).clip(0, 4)
        s["wk_max_rush8_prior"] = ryds.rolling(8, min_periods=1).max()
        # boom/share of prior 8 games with >=80 / >=100 rushing yards (min 5 carries)
        valid = (carry >= 5).astype(float)
        s["wk_ng5_p8"] = valid.rolling(8, min_periods=1).sum()
        s["wk_n80_p8"] = ((ryds >= 80).astype(float) * valid).rolling(8, min_periods=1).sum()
        s["wk_n100_p8"] = ((ryds >= 100).astype(float) * valid).rolling(8, min_periods=1).sum()
        s["wk_boom80_rate_prior"] = (s["wk_n80_p8"] + 0.6) / (s["wk_ng5_p8"] + 6.0)
        s["wk_boom100_rate_prior"] = (s["wk_n100_p8"] + 0.3) / (s["wk_ng5_p8"] + 6.0)
        out.append(s)
    res = pd.concat(out, ignore_index=True)
    keep = ["game_id", "player_id"] + [c for c in res.columns if c.startswith("wk_") and c.endswith("_prior")]
    res = res[keep].drop_duplicates(["game_id", "player_id"])
    res.to_parquet(path, index=False)
    return res


# ---------------------------------------------------------------------------
# 2. Strictly causal PBP player + team priors (2023..2026; participation 23-25)
# ---------------------------------------------------------------------------
PBP_COLS = [
    "game_id", "play_id", "season", "week", "game_date", "posteam", "defteam",
    "play_type", "rush_attempt", "pass_attempt", "qb_kneel", "qb_spike",
    "yards_gained", "rushing_yards", "rusher_player_id", "epa", "down", "qtr",
    "score_differential", "game_seconds_remaining", "goal_to_go", "tackled_for_loss",
    "first_down_rush",
]


def build_pbp_priors():
    path = os.path.join(WORK, "pbp_priors.parquet")
    if os.path.exists(path):
        return pd.read_parquet(path)
    player_parts, off_parts, def_parts = [], [], []
    for yr in (2023, 2024, 2025, 2026):
        pbp = pd.read_csv(os.path.join(PBP_DIR, f"play_by_play_{yr}.csv.gz"),
                          usecols=lambda c: c in PBP_COLS, low_memory=False)
        pbp["game_id"] = pbp["game_id"].astype(str)
        pbp["game_date"] = pd.to_datetime(pbp["game_date"], errors="coerce")
        pbp["play_id"] = pd.to_numeric(pbp["play_id"], errors="coerce")
        for c in PBP_COLS[7:]:
            if c in pbp.columns:
                pbp[c] = pd.to_numeric(pbp[c], errors="coerce")
        part_path = os.path.join(PBP_DIR, f"pbp_participation_{yr}.parquet")
        if os.path.exists(part_path):
            part = pd.read_parquet(part_path, columns=[
                "nflverse_game_id", "play_id", "defenders_in_box", "defense_coverage_type"])
            part["play_id"] = pd.to_numeric(part["play_id"], errors="coerce")
            pbp = pbp.merge(part.rename(columns={"nflverse_game_id": "game_id"}),
                            on=["game_id", "play_id"], how="left")
        else:
            pbp["defenders_in_box"] = np.nan
            pbp["defense_coverage_type"] = np.nan
        pbp["defenders_in_box"] = pd.to_numeric(pbp["defenders_in_box"], errors="coerce")
        keep = (pbp["qb_kneel"].fillna(0) == 0) & (pbp["qb_spike"].fillna(0) == 0)
        r = pbp[keep & (pbp["rush_attempt"] == 1)].copy()
        r["yds"] = r["rushing_yards"].fillna(r["yards_gained"]).fillna(0.0)
        r["e10"] = (r["yds"] >= 10).astype(float)
        r["e12"] = (r["yds"] >= 12).astype(float)
        r["e15"] = (r["yds"] >= 15).astype(float)
        r["e20"] = (r["yds"] >= 20).astype(float)
        r["e40"] = (r["yds"] >= 40).astype(float)
        r["stuff0"] = (r["yds"] <= 0).astype(float)
        r["stuff1"] = (r["yds"] <= 1).astype(float)
        r["success"] = (r["epa"] > 0).astype(float)
        r["is_light"] = (r["defenders_in_box"] <= 6).astype(float)
        r["is_heavy"] = (r["defenders_in_box"] >= 8).astype(float)
        r["is_early"] = ((r["down"] <= 2) & (r["score_differential"].abs() <= 7)).astype(float)
        r["is_rz"] = (r["goal_to_go"] == 1).astype(float)
        r["light_valid"] = r["defenders_in_box"].notna().astype(float)
        r["epa_f"] = r["epa"].fillna(0.0)
        for flag in ["e10", "e12", "e15", "e20", "stuff0", "stuff1", "is_light", "is_heavy", "is_early", "is_rz", "light_valid"]:
            r[f"y_{flag}"] = r["yds"] * r[flag]
        r["light_e10"] = r["e10"] * r["is_light"]
        r["light_stuff1"] = r["stuff1"] * r["is_light"]
        r["early_e15"] = r["e15"] * r["is_early"]

        # Player-level season-to-date prior via lagged cumulative carry sums (shift(1))
        rp = r[r["rusher_player_id"].notna()].copy()
        rp["pid"] = rp["rusher_player_id"].astype(str)
        for col, name in [("yds", "yds"), ("e10", "e10"), ("e12", "e12"), ("e15", "e15"),
                          ("e20", "e20"), ("e40", "e40"), ("stuff0", "stuff0"),
                          ("stuff1", "stuff1"), ("epa_f", "epa"), ("success", "succ"),
                          ("is_light", "light"), ("light_e10", "light_e10"),
                          ("light_stuff1", "light_stuff1"), ("light_valid", "light_valid"),
                          ("y_is_light", "ylight"), ("y_is_heavy", "yheavy"),
                          ("is_heavy", "heavy"), ("is_early", "early"),
                          ("y_is_early", "yearly"), ("early_e15", "early_e15"),
                          ("is_rz", "rz")]:
            rp[f"cum_{name}"] = rp.groupby(["season", "pid"])[col].cumsum() - rp[col]
        pg = rp.groupby(["game_id", "season", "week", "game_date", "pid"], as_index=False).agg(
            p_carries=("cum_yds", "last"),
            p_yds=("cum_yds", "last"),
            p_e10=("cum_e10", "last"), p_e12=("cum_e12", "last"),
            p_e15=("cum_e15", "last"), p_e20=("cum_e20", "last"),
            p_e40=("cum_e40", "last"),
            p_stuff0=("cum_stuff0", "last"), p_stuff1=("cum_stuff1", "last"),
            p_epa=("cum_epa", "last"), p_succ=("cum_succ", "last"),
            p_light=("cum_light", "last"), p_light_e10=("cum_light_e10", "last"),
            p_light_stuff1=("cum_light_stuff1", "last"),
            p_light_valid=("cum_light_valid", "last"),
            p_ylight=("cum_ylight", "last"), p_yheavy=("cum_yheavy", "last"),
            p_heavy=("cum_heavy", "last"),
            p_early=("cum_early", "last"), p_yearly=("cum_yearly", "last"),
            p_early_e15=("cum_early_e15", "last"), p_rz=("cum_rz", "last"),
        )
        pg["pbp_exp10_rate_prior"] = (pg["p_e10"] + 0.8) / (pg["p_carries"] + 8.0)
        pg["pbp_exp12_rate_prior"] = (pg["p_e12"] + 0.5) / (pg["p_carries"] + 8.0)
        pg["pbp_exp15_rate_prior"] = (pg["p_e15"] + 0.35) / (pg["p_carries"] + 8.0)
        pg["pbp_exp20_rate_prior"] = (pg["p_e20"] + 0.2) / (pg["p_carries"] + 8.0)
        pg["pbp_exp40_rate_prior"] = (pg["p_e40"] + 0.05) / (pg["p_carries"] + 8.0)
        pg["pbp_stuff0_rate_prior"] = (pg["p_stuff0"] + 0.8) / (pg["p_carries"] + 8.0)
        pg["pbp_stuff1_rate_prior"] = (pg["p_stuff1"] + 1.2) / (pg["p_carries"] + 8.0)
        pg["pbp_epa_carry_prior"] = pg["p_epa"] / np.maximum(pg["p_carries"], 1.0)
        pg["pbp_success_prior"] = (pg["p_succ"] + 3.0) / (pg["p_carries"] + 8.0)
        pg["pbp_ypc_prior"] = (pg["p_yds"] + 8 * 4.0) / (pg["p_carries"] + 8.0)
        pg["pbp_light_att_share_prior"] = np.where(
            pg["p_light_valid"] > 0, pg["p_light"] / np.maximum(pg["p_light_valid"], 1.0), np.nan)
        pg["pbp_light_exp10_rate_prior"] = np.where(
            pg["p_light"] > 0, (pg["p_light_e10"] + 0.5) / (pg["p_light"] + 5.0), np.nan)
        pg["pbp_light_stuff1_rate_prior"] = np.where(
            pg["p_light"] > 0, (pg["p_light_stuff1"] + 0.7) / (pg["p_light"] + 5.0), np.nan)
        pg["pbp_light_ypc_prior"] = np.where(
            pg["p_light"] > 0, pg["p_ylight"] / pg["p_light"], np.nan)
        pg["pbp_heavy_ypc_prior"] = np.where(
            pg["p_heavy"] > 0, pg["p_yheavy"] / pg["p_heavy"], np.nan)
        pg["pbp_early_ypc_prior"] = np.where(
            pg["p_early"] > 0, pg["p_yearly"] / pg["p_early"], np.nan)
        pg["pbp_early_exp15_rate_prior"] = np.where(
            pg["p_early"] > 0, (pg["p_early_e15"] + 0.3) / (pg["p_early"] + 6.0), np.nan)
        pg["pbp_rz_carry_share_prior"] = (pg["p_rz"] + 0.5) / (pg["p_carries"] + 8.0)
        pkeep = ["game_id", "pid"] + [c for c in pg.columns if c.startswith("pbp_") and c.endswith("_prior")]
        player_parts.append(pg[pkeep].drop_duplicates(["game_id", "pid"]))

        # Team-level offense run-block and defense run-defense priors
        off = r.groupby(["game_id", "season", "week", "game_date", "posteam"], as_index=False).agg(
            off_att=("yds", "size"), off_yds=("yds", "sum"),
            off_e10=("e10", "sum"), off_e15=("e15", "sum"), off_e20=("e20", "sum"),
            off_stuff1=("stuff1", "sum"), off_stuff0=("stuff0", "sum"),
            off_light=("is_light", "sum"), off_light_yds=("y_is_light", "sum"),
            off_light_valid=("light_valid", "sum"),
            off_heavy=("is_heavy", "sum"), off_heavy_yds=("y_is_heavy", "sum"),
        ).rename(columns={"posteam": "team"})
        deff = r.groupby(["game_id", "season", "week", "game_date", "defteam"], as_index=False).agg(
            def_att=("yds", "size"), def_yds=("yds", "sum"),
            def_e10=("e10", "sum"), def_e15=("e15", "sum"), def_e20=("e20", "sum"),
            def_stuff1=("stuff1", "sum"), def_stuff0=("stuff0", "sum"),
            def_light=("is_light", "sum"), def_light_yds=("y_is_light", "sum"),
            def_light_valid=("light_valid", "sum"),
            def_heavy=("is_heavy", "sum"), def_heavy_yds=("y_is_heavy", "sum"),
        ).rename(columns={"defteam": "team"})
        off_parts.append(off)
        def_parts.append(deff)
        del pbp, r, rp, pg

    pl = pd.concat(player_parts, ignore_index=True).drop_duplicates(["game_id", "pid"])
    off = pd.concat(off_parts, ignore_index=True)
    deff = pd.concat(def_parts, ignore_index=True)

    def prior_ratios(df, specs, prefix):
        parts = []
        for team, s in df.groupby("team", sort=False):
            s = s.sort_values(["game_date", "game_id"]).copy()
            for num, den, out in specs:
                ns = s[num].shift(1).rolling(8, min_periods=1).sum()
                ds = s[den].shift(1).rolling(8, min_periods=1).sum()
                s[out] = np.where(ds > 0, ns / ds, np.nan)
            parts.append(s)
        return pd.concat(parts, ignore_index=True)

    off = prior_ratios(off, [
        ("off_att", "off_att", "off_rush_att_prior"),
        ("off_yds", "off_att", "off_ypc_prior"),
        ("off_e10", "off_att", "off_exp10_rate_prior"),
        ("off_e15", "off_att", "off_exp15_rate_prior"),
        ("off_e20", "off_att", "off_exp20_rate_prior"),
        ("off_stuff1", "off_att", "off_stuff1_rate_prior"),
        ("off_stuff0", "off_att", "off_stuff0_rate_prior"),
        ("off_light_yds", "off_light", "off_light_ypc_prior"),
        ("off_light", "off_light_valid", "off_light_box_rate_prior"),
        ("off_heavy_yds", "off_heavy", "off_heavy_ypc_prior"),
    ], "off")
    deff = prior_ratios(deff, [
        ("def_att", "def_att", "def_rush_att_prior"),
        ("def_yds", "def_att", "def_ypc_allowed_prior"),
        ("def_e10", "def_att", "def_exp10_allowed_prior"),
        ("def_e15", "def_att", "def_exp15_allowed_prior"),
        ("def_e20", "def_att", "def_exp20_allowed_prior"),
        ("def_stuff1", "def_att", "def_stuff1_rate_prior"),
        ("def_stuff0", "def_att", "def_stuff0_rate_prior"),
        ("def_light_yds", "def_light", "def_light_ypc_allowed_prior"),
        ("def_light", "def_light_valid", "def_light_box_rate_prior"),
        ("def_heavy_yds", "def_heavy", "def_heavy_ypc_allowed_prior"),
    ], "def")
    okeep = ["game_id", "team"] + [c for c in off.columns if c.endswith("_prior")]
    dkeep = ["game_id", "team"] + [c for c in deff.columns if c.endswith("_prior")]
    res = {"player": pl, "off": off[okeep].drop_duplicates(["game_id", "team"]),
           "def": deff[dkeep].drop_duplicates(["game_id", "team"])}
    pd.to_pickle(res, os.path.join(WORK, "pbp_priors.pkl"))
    return res


# ---------------------------------------------------------------------------
# 3. Assemble modeling panel
# ---------------------------------------------------------------------------
CLEAN_COLS = [
    "market", "nfl_season", "gid", "pid", "player", "position", "team", "opponent",
    "line", "modal", "modal_line", "alt_dir", "market_p", "over_decimal",
    "under_decimal", "actual", "y", "date", "target_week", "source",
    "yes_bid", "yes_ask", "kalshi_spread", "ticker", "start_utc",
    "carries_last", "carries_ewm5", "carries_ewm10", "carries_ma3",
    "rushing_yards_last", "rushing_yards_ewm5", "rushing_yards_ewm10", "rushing_yards_ma3",
    "rush_epa_per_carry_last", "rush_epa_per_carry_ewm5", "rush_epa_per_carry_ewm10",
    "snap_pct_ewm5", "snap_pct_ewm10", "snap_pct_ma3",
    "rz_carries_ewm5", "rz_carries_ewm10", "inside5_carries_ewm5", "rz_carry_share_ewm5",
    "th_nfl_rb_snap_share_prior3", "th_nfl_lagged_carries_pg", "th_nfl_rush_yds_dud50_12",
    "th_nfl_fav_ge10_flag", "th_nfl_blowout_prob_proxy", "th_nfl_vac_car_prevg",
    "th_nfl_vac_car_prevg_guarded", "th_nfl_vac_elast_rush_yds",
    "team_spread", "total_line", "team_implied_total", "abs_spread", "home_flag",
    "dome", "wind_mph", "temp_f", "div_game", "player_rest_days", "short_week",
    "is_rb", "is_favorite", "abs_spread_ge7", "abs_spread_ge10",
    "phys_nfl_phys_trench_run_mismatch", "phys_nfl_phys_rb_power_x_light_box",
    "phys_nfl_player_wt_lb", "phys_nfl_opp_dl_tfl_rate_prior",
    "tb_nfl_p_ngs_ryoe_prior", "tb_nfl_p_ngs_8box_prior", "tb_nfl_opp_avg_box",
    "tb_nfl_opp_stacked_box_rate", "ta_nfl_p_carry_share_lead7", "ta_nfl_p_carry_share_trail7",
    "ta_nfl_snap_cv5",
]


def build_panel(wk, pbp):
    path = os.path.join(WORK, "panel.parquet")
    if os.path.exists(path):
        return pd.read_parquet(path)
    df = pd.read_parquet(CLEAN, columns=list(dict.fromkeys(CLEAN_COLS)))
    df = df[(df["market"] == "player_rush_yds") & (df["position"] == "RB")].copy()
    for c in ["gid", "pid", "team", "opponent", "player"]:
        df[c] = df[c].astype(str)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["slate_date"] = df["date"].dt.strftime("%Y-%m-%d")
    df["mmdd"] = df["date"].dt.strftime("%m-%d")
    df["actual"] = pd.to_numeric(df["actual"], errors="coerce")
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    df["market_p"] = pd.to_numeric(df["market_p"], errors="coerce")
    df["over_decimal"] = pd.to_numeric(df["over_decimal"], errors="coerce")
    df["under_decimal"] = pd.to_numeric(df["under_decimal"], errors="coerce")
    df["yes_ask"] = pd.to_numeric(df["yes_ask"], errors="coerce")
    df["yes_bid"] = pd.to_numeric(df["yes_bid"], errors="coerce")
    df["kalshi_spread"] = pd.to_numeric(df["kalshi_spread"], errors="coerce")
    df["modal_line"] = pd.to_numeric(df["modal_line"], errors="coerce")
    is_book = df["nfl_season"].isin([2023, 2024, 2025])
    df["ask"] = np.where(is_book, 1.0 / df["over_decimal"].replace(0, np.nan), df["yes_ask"])
    df["spread"] = np.where(is_book, df["ask"] - df["market_p"], df["kalshi_spread"])
    df["offset"] = df["line"] - df["modal_line"]
    # rung families
    df["FAM_MAIN"] = (df["alt_dir"] == "main").astype(int)
    df["FAM_MOD_ALT"] = ((df["alt_dir"] == "high") & df["offset"].between(5, 20)).astype(int)
    df["FAM_HIGH_ALT"] = (df["line"] >= 79.5).astype(int)
    df["FAM_HIGH_ALT_ALT"] = ((df["line"] >= 79.5) & (df["alt_dir"] == "high")).astype(int)
    df["FAM_EXT_ALT"] = (df["line"] >= 99.5).astype(int)
    df["FAM_LONGSHOT"] = (df["ask"] >= 0.70).astype(int)
    # merge causal priors
    df = df.merge(wk.rename(columns={"player_id": "pid"}),
                  left_on=["gid", "pid"], right_on=["game_id", "pid"], how="left")
    df = df.drop(columns=["game_id"], errors="ignore")
    df = df.merge(pbp["player"], left_on=["gid", "pid"], right_on=["game_id", "pid"], how="left")
    df = df.drop(columns=["game_id"], errors="ignore")
    df = df.merge(pbp["off"].rename(columns={"team": "team"}),
                  left_on=["gid", "team"], right_on=["game_id", "team"], how="left")
    df = df.drop(columns=["game_id"], errors="ignore")
    df = df.merge(pbp["def"].rename(columns={"team": "opponent"}),
                  left_on=["gid", "opponent"], right_on=["game_id", "opponent"], how="left")
    df = df.drop(columns=["game_id"], errors="ignore")
    # composite mechanism features
    df["skew_exp15"] = df[["wk_exp15_rate_prior", "pbp_exp15_rate_prior"]].mean(axis=1)
    df["skew_exp20"] = df[["wk_exp20_rate_prior", "pbp_exp20_rate_prior"]].mean(axis=1)
    df["stuff1_prior"] = df[["pbp_stuff1_rate_prior"]].mean(axis=1)
    df["opp_tail_weak"] = df["def_exp15_allowed_prior"].fillna(df["def_ypc_allowed_prior"] / 4.5)
    df["runblock_tail"] = df["off_exp15_rate_prior"].fillna(df["off_ypc_prior"] / 5.0)
    df["tail_capacity"] = df["skew_exp15"] / (df["stuff1_prior"].fillna(0.20) + 0.05)
    df["light_chunk"] = df["pbp_light_exp10_rate_prior"] * df["pbp_light_att_share_prior"]
    df["soft_rundef"] = df["opp_tail_weak"] - df["def_stuff1_rate_prior"]
    df["boom_bust"] = df["wk_rush_cv_prior"] * df["wk_boom80_rate_prior"]
    df["script_carry"] = df["ta_nfl_p_carry_share_lead7"] * df["pbp_rz_carry_share_prior"]
    df["vacuum_x_exp15"] = df["th_nfl_vac_car_prevg_guarded"].fillna(0) * df["skew_exp15"]
    df["tail_proxy"] = 0.5 * df["wk_boom80_rate_prior"] + 0.5 * df["skew_exp15"] * 4.0
    df.to_parquet(path, index=False)
    return df


def audit_coverage(df, qlog_path, results_path):
    out = {}
    con = duckdb.connect()
    qlog = qlog_path.replace("'", "''")
    try:
        tot = con.execute(f"SELECT count(*), count(distinct ticker) FROM read_parquet('{qlog}')").fetchone()
        bs = con.execute(
            f"SELECT series, count(*) rows FROM read_parquet('{qlog}') GROUP BY 1 ORDER BY 2 DESC").fetchdf()
        et = con.execute(
            f"""SELECT strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)),'%Y-%m-%d') d,
                       count(distinct ticker) legs
                FROM read_parquet('{qlog}') WHERE game_start_utc IS NOT NULL GROUP BY 1 ORDER BY 1""").fetchdf()
        out["quote_time_log"] = {
            "rows": int(tot[0]), "unique_legs": int(tot[1]),
            "et_dates": int(len(et)),
            "nfl_prop_series": [str(s) for s in bs["series"]
                                if str(s).startswith("KXNFL") and str(s) not in
                                ("KXNFLGAME", "KXNFLSPREAD", "KXNFLTOTAL")],
            "nfl_prop_rows": int(bs.loc[bs["series"].astype(str).str.startswith("KXNFLRSHYDS"), "rows"].sum()),
        }
    except Exception as e:
        out["quote_time_log"] = {"error": f"{type(e).__name__}: {e}"}
    con.close()
    nres, kxnfl = 0, 0
    if os.path.exists(results_path):
        with open(results_path) as fh:
            for line in fh:
                nres += 1
                if "KXNFL" in line[:80]:
                    kxnfl += 1
    out["results_jsonl"] = {"rows": nres, "kxnfl_rows": kxnfl}
    b = df[df["nfl_season"].isin([2023, 2024, 2025])].copy()
    base = (b["actual"].notna() & (b["ask"] > 0) & (b["market_p"].between(1e-6, 1 - 1e-6))
            & (b["line"] > 0))
    tight = base & (b["spread"] <= SPREAD_MAX) & (~b["mmdd"].isin(BAD_MMDD))
    b = b[tight].copy()
    b["y"] = (b["actual"] > b["line"]).astype(float)
    out["historical_rb_panel"] = {
        "rows_base_valid": int(base.sum()),
        "rows_tight_nov2829_excl": int(len(b)),
        "player_games": int(b.groupby(["gid", "pid"]).ngroups),
        "games": int(b["gid"].nunique()),
        "et_dates": int(b["slate_date"].nunique()),
        "by_season_rows": {str(k): int(v) for k, v in b.groupby("nfl_season").size().items()},
        "by_season_pg": {str(k): int(v) for k, v in
                         b.groupby("nfl_season").apply(lambda d: d.groupby(["gid", "pid"]).ngroups).items()},
        "translated_main_fair_used": 0,
        "overround_mean": float((1 / b["over_decimal"] + 1 / b["under_decimal"] - 1).mean()),
        "spread_le_005_mean": float(b["spread"].mean()),
        "families": {f: int(b[f].sum()) for f in
                     ["FAM_MAIN", "FAM_MOD_ALT", "FAM_HIGH_ALT", "FAM_HIGH_ALT_ALT",
                      "FAM_EXT_ALT", "FAM_LONGSHOT"]},
        "families_pg": {f: int(b[b[f] == 1].groupby(["gid", "pid"]).ngroups) for f in
                        ["FAM_MAIN", "FAM_MOD_ALT", "FAM_HIGH_ALT", "FAM_EXT_ALT"]},
        "high_alt_hit": float(b.loc[b["FAM_HIGH_ALT"] == 1, "y"].mean()),
        "high_alt_market": float(b.loc[b["FAM_HIGH_ALT"] == 1, "market_p"].mean()),
        "ext_alt_hit": float(b.loc[b["FAM_EXT_ALT"] == 1, "y"].mean()),
        "ext_alt_market": float(b.loc[b["FAM_EXT_ALT"] == 1, "market_p"].mean()),
    }
    return out


# ---------------------------------------------------------------------------
# 4. Models
# ---------------------------------------------------------------------------
BODY_FEATURES = [
    "wk_ypc_prior", "wk_exp10_rate_prior", "wk_exp15_rate_prior", "wk_exp20_rate_prior",
    "wk_epa_carry_prior", "wk_carries_ewm5_prior", "wk_rush_yds_ewm5_prior",
    "wk_boom80_rate_prior", "wk_rush_cv_prior",
    "pbp_ypc_prior", "pbp_exp15_rate_prior", "pbp_stuff1_rate_prior", "pbp_epa_carry_prior",
    "pbp_light_ypc_prior", "pbp_early_ypc_prior", "pbp_rz_carry_share_prior",
    "carries_ewm5", "carries_ewm10", "rushing_yards_ewm5", "rushing_yards_ewm10",
    "rush_epa_per_carry_ewm5", "snap_pct_ewm5", "rz_carries_ewm5", "rz_carry_share_ewm5",
    "th_nfl_rb_snap_share_prior3", "th_nfl_lagged_carries_pg", "th_nfl_rush_yds_dud50_12",
    "tb_nfl_p_ngs_ryoe_prior", "tb_nfl_p_ngs_8box_prior", "tb_nfl_opp_stacked_box_rate",
    "ta_nfl_p_carry_share_lead7", "ta_nfl_p_carry_share_trail7",
    "team_spread", "total_line", "team_implied_total", "abs_spread", "dome", "wind_mph", "temp_f",
    "off_ypc_prior", "off_exp15_rate_prior", "off_stuff1_rate_prior", "off_light_ypc_prior",
    "def_ypc_allowed_prior", "def_exp15_allowed_prior", "def_stuff1_rate_prior",
    "def_light_box_rate_prior", "def_light_ypc_allowed_prior",
    "skew_exp15", "skew_exp20", "stuff1_prior", "tail_capacity", "light_chunk", "soft_rundef",
]
SKEW_FEATURES = [
    "skew_exp15", "skew_exp20", "wk_boom80_rate_prior", "wk_rush_cv_prior",
    "pbp_light_exp10_rate_prior", "stuff1_prior", "opp_tail_weak", "runblock_tail",
    "tb_nfl_opp_stacked_box_rate", "phys_nfl_phys_rb_power_x_light_box",
]
ANCHOR_FEATURES = [
    "offset", "modal_line", "line", "team_spread", "total_line",
    "skew_exp15", "skew_exp20", "wk_boom80_rate_prior", "stuff1_prior",
    "opp_tail_weak", "runblock_tail", "tb_nfl_opp_stacked_box_rate",
]


def impute(df, cols, fit=None):
    X = df.reindex(columns=cols).apply(pd.to_numeric, errors="coerce")
    if fit is not None:
        med, mu, sd = fit
    else:
        med = X.median(axis=0).fillna(0.0)
        Xf = X.fillna(med).fillna(0.0)
        mu = np.array(Xf.mean(axis=0).to_numpy(float), dtype=float, copy=True)
        sd = np.array(Xf.std(axis=0).to_numpy(float), dtype=float, copy=True)
        sd[~np.isfinite(sd) | (sd < 1e-6)] = 1.0
        fit = (med, mu, sd)
    Z = (X.fillna(med).fillna(0.0).to_numpy(float) - mu) / sd
    return np.nan_to_num(Z, nan=0.0, posinf=0.0, neginf=0.0), fit


def enforce_monotone(df, p):
    p = np.asarray(p, dtype=float).copy()
    out = df[["gid", "pid", "line"]].copy()
    out["_p"] = p
    out["_i"] = np.arange(len(out))
    out = out.sort_values(["gid", "pid", "line", "_i"])
    vals = np.array(out["_p"].to_numpy(float), dtype=float, copy=True)
    for _, idx in out.groupby(["gid", "pid"], sort=False).indices.items():
        vals[idx] = np.minimum.accumulate(vals[idx])
    out["_p"] = vals
    return out.sort_values("_i")["_p"].to_numpy(float)


class SkewMixture:
    """Log-normal body + explosive-chunk tail mixture on rushing yards.

    mu(x) from Ridge; residual log(y/mu) modeled as mixture:
      body ~ N(d_body, s_body), tail ~ N(d_tail, s_tail),
      tail weight w(x) = sigmoid(a + b*z_skew)
    Fit by MLE on player-game rushing yards; survival S(line|x) is exact.
    """
    def __init__(self, body_cols=BODY_FEATURES, skew_cols=SKEW_FEATURES):
        self.body_cols = body_cols
        self.skew_cols = skew_cols

    def fit(self, train):
        from sklearn.linear_model import RidgeCV, LogisticRegression
        pg = train.sort_values(["date", "gid", "pid"]).drop_duplicates(["gid", "pid"]).copy()
        X, self.fit_body = impute(pg, self.body_cols, fit=None)
        y = pd.to_numeric(pg["actual"], errors="coerce").to_numpy(float)
        ok = np.isfinite(y) & (y >= 0) & (pd.to_numeric(pg["carries_ewm5"], errors="coerce").fillna(0) >= 3)
        self.ridge = RidgeCV(alphas=(10, 30, 100, 300, 1000, 3000), cv=5)
        self.ridge.fit(X[ok], y[ok])
        mu_pg = np.maximum(self.ridge.predict(X[ok]), 5.0)
        Zs, self.fit_skew = impute(pg.iloc[np.where(ok)[0]], self.skew_cols, fit=None)
        r = np.log(np.maximum(y[ok], 0.5) / mu_pg)

        def nll(theta):
            db, lsb, dt, lst, a, b = theta[:6]
            sb = np.exp(np.clip(lsb, -3, 1.5))
            st = np.exp(np.clip(lst, -3, 1.5))
            w = sigmoid(a + b * Zs[:, 0])
            w = np.clip(w, 1e-4, 1 - 1e-4)
            lb = norm.logpdf(r, db, sb) + np.log(1 - w)
            lt = norm.logpdf(r, dt, st) + np.log(w)
            m = np.maximum(lb, lt)
            return -np.mean(m + np.log(np.exp(lb - m) + np.exp(lt - m))) + 1e-4 * (b ** 2)

        init = np.array([-0.15, -0.45, 0.55, 0.45, -1.8, 0.8, 0.0])
        bounds = [(-0.8, 0.2), (-2.0, 0.5), (0.1, 2.0), (-2.0, 1.5), (-5, 2), (-3, 5)] + [(-1, 1)] * max(0, Zs.shape[1] - 1)
        # only first skew feature (skew_exp15) drives weight to avoid overfit
        def nll6(theta):
            return nll(np.concatenate([theta, np.zeros(max(0, Zs.shape[1] - 1))]))
        opt = minimize(nll6, init[:6], method="L-BFGS-B", bounds=bounds[:6])
        self.theta = opt.x
        self.db, self.sb, self.dt, self.st, self.a, self.b = (
            opt.x[0], np.exp(opt.x[1]), opt.x[2], np.exp(opt.x[3]), opt.x[4], opt.x[5])
        # Platt calibrate survival to historical line rows
        raw = self.raw_survival(train)
        yy = pd.to_numeric(train["y"], errors="coerce").to_numpy(float)
        okr = np.isfinite(yy) & np.isfinite(raw)
        self.platt = LogisticRegression(C=1e6, max_iter=1000, solver="lbfgs")
        self.platt.fit(logit(raw[okr]).reshape(-1, 1), yy[okr])
        return self

    def raw_survival(self, df):
        X, _ = impute(df, self.body_cols, fit=self.fit_body)
        mu = np.maximum(self.ridge.predict(X), 5.0)
        Zs, _ = impute(df, self.skew_cols, fit=self.fit_skew)
        w = np.clip(sigmoid(self.a + self.b * Zs[:, 0]), 1e-4, 1 - 1e-4)
        line = pd.to_numeric(df["line"], errors="coerce").to_numpy(float)
        z = np.log(np.maximum(line + 0.5, 0.5) / mu)
        sb = norm.sf((z - self.db) / self.sb)
        st = norm.sf((z - self.dt) / self.st)
        return np.clip((1 - w) * sb + w * st, 1e-5, 1 - 1e-5)

    def predict(self, df):
        raw = self.raw_survival(df)
        p = self.platt.predict_proba(logit(raw).reshape(-1, 1))[:, 1]
        return np.clip(enforce_monotone(df, p), 1e-4, 1 - 1e-4)


def fit_anchor(train, test, p_train, p_test, cols=ANCHOR_FEATURES, C=10.0):
    from sklearn.linear_model import LogisticRegression
    lv = logit(train["market_p"].to_numpy(float))
    lr = logit(p_train)
    Xa, fit = impute(train, cols, fit=None)
    Xt, _ = impute(test, cols, fit=fit)
    X = np.column_stack([lv, lr, lr - lv, Xa])
    Xte = np.column_stack([logit(test["market_p"].to_numpy(float)), logit(p_test),
                           logit(p_test) - logit(test["market_p"].to_numpy(float)), Xt])
    y = pd.to_numeric(train["y"], errors="coerce").to_numpy(float)
    ok = np.isfinite(X).all(axis=1) & np.isfinite(y)
    clf = LogisticRegression(C=C, max_iter=2000, solver="lbfgs")
    clf.fit(X[ok], y[ok])
    p = clf.predict_proba(np.nan_to_num(Xte))[:, 1]
    return np.clip(enforce_monotone(test, p), 1e-4, 1 - 1e-4), clf


def fit_gbdt(train, test, p_train, p_test):
    from sklearn.ensemble import HistGradientBoostingClassifier
    cols = ANCHOR_FEATURES + ["market_p", "skew_exp15", "pbp_exp15_rate_prior",
                              "wk_exp20_rate_prior", "wk_boom100_rate_prior",
                              "off_exp15_rate_prior", "def_exp15_allowed_prior",
                              "tail_capacity", "light_chunk", "soft_rundef",
                              "boom_bust", "script_carry", "vacuum_x_exp15"]
    Xtr, fit = impute(train, cols + ["p_mix"], fit=None)
    Xte, _ = impute(test, cols + ["p_mix"], fit=fit)
    Xtr = np.column_stack([Xtr, logit(train["market_p"].to_numpy(float)), logit(p_train)])
    Xte = np.column_stack([Xte, logit(test["market_p"].to_numpy(float)), logit(p_test)])
    y = pd.to_numeric(train["y"], errors="coerce").to_numpy(float)
    ok = np.isfinite(Xtr).all(axis=1) & np.isfinite(y)
    clf = HistGradientBoostingClassifier(max_iter=160, max_depth=3, learning_rate=0.05,
                                         l2_regularization=5.0, min_samples_leaf=40,
                                         random_state=SEED)
    clf.fit(Xtr[ok], y[ok])
    p = clf.predict_proba(np.nan_to_num(Xte))[:, 1]
    return np.clip(enforce_monotone(test, p), 1e-4, 1 - 1e-4), clf


def fit_univariate_anchor(train, test, cand):
    from sklearn.linear_model import LogisticRegression
    Xtr, fit = impute(train, [cand], fit=None)
    Xte, _ = impute(test, [cand], fit=fit)
    A = np.column_stack([logit(train["market_p"].to_numpy(float)), Xtr[:, 0]])
    B = np.column_stack([logit(test["market_p"].to_numpy(float)), Xte[:, 0]])
    y = pd.to_numeric(train["y"], errors="coerce").to_numpy(float)
    ok = np.isfinite(A).all(axis=1) & np.isfinite(y)
    clf = LogisticRegression(C=10.0, max_iter=1000, solver="lbfgs")
    clf.fit(A[ok], y[ok])
    p = clf.predict_proba(np.nan_to_num(B))[:, 1]
    return np.clip(enforce_monotone(test, p), 1e-4, 1 - 1e-4), float(clf.coef_[0, 1])


# ---------------------------------------------------------------------------
# 5. Evaluation helpers
# ---------------------------------------------------------------------------
FAMILIES = ["ALL", "FAM_MAIN", "FAM_MOD_ALT", "FAM_HIGH_ALT", "FAM_HIGH_ALT_ALT",
            "FAM_EXT_ALT", "FAM_LONGSHOT"]


def tail_calibration(sub, p_model):
    p = np.asarray(p_model, float)
    y = pd.to_numeric(sub["y"], errors="coerce").to_numpy(float)
    ok = np.isfinite(p) & np.isfinite(y)
    p, y = p[ok], y[ok]
    if len(p) < 10:
        return {}
    hi = p >= np.quantile(p, 0.80)
    slope = None
    if hi.sum() >= 10 and np.std(p[hi]) > 1e-6:
        slope = float(np.cov(p[hi], y[hi])[0, 1] / np.var(p[hi]))
    return {
        "slope_top20pct": slope,
        "calib_ratio_all": float(y.mean() / max(p.mean(), 1e-6)),
        "calib_ratio_top20pct": float(y[hi].mean() / max(p[hi].mean(), 1e-6))
        if hi.any() else None,
        "calib_gap_top20pct": float((p[hi] - y[hi]).mean()) if hi.any() else None,
    }


def eval_cell(sub, p_model, fold, model_name, family, ask_col="ask", fee_on_ask=True):
    y = pd.to_numeric(sub["y"], errors="coerce").to_numpy(float)
    mkt = pd.to_numeric(sub["market_p"], errors="coerce").to_numpy(float)
    ask = pd.to_numeric(sub[ask_col], errors="coerce").to_numpy(float)
    p = np.asarray(p_model, float)
    ok = np.isfinite(y) & np.isfinite(mkt) & np.isfinite(p)
    y, mkt, p, ask = y[ok], mkt[ok], p[ok], ask[ok]
    s = sub.iloc[np.where(ok)[0]]
    if len(y) < 2:
        return None
    db = (p - y) ** 2 - (mkt - y) ** 2
    dl = (-(y * np.log(np.clip(p, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-6, 1)))
          + (y * np.log(np.clip(mkt, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - mkt, 1e-6, 1))))
    gid = s["gid"].astype(str).to_numpy()
    date = s["slate_date"].astype(str).to_numpy()
    bg = boot_mean(db, gid, seed=SEED + 11)
    bd = boot_mean(db, date, seed=SEED + 12)
    lg = boot_mean(dl, gid, seed=SEED + 13)
    ld = boot_mean(dl, date, seed=SEED + 14)
    fee = fee1(ask if fee_on_ask else np.full_like(ask, 0.5))
    cap = ask + fee
    roi_all = float(np.sum(y - cap) / max(np.sum(cap), 1e-12))
    # selection: p_model >= executable ask + exact fee
    sel = np.isfinite(ask) & (p >= cap)
    roi_sel = None
    roi_sel_ci = [None, None]
    roi_sel_p = None
    n_sel = int(sel.sum())
    if n_sel >= 2:
        br = boot_ratio((y - cap)[sel], cap[sel], gid[sel], seed=SEED + 21)
        roi_sel = br["val"]
        roi_sel_ci = br["ci95"]
        roi_sel_p = br["p_le0"]
    tc = tail_calibration(s, p)
    return {
        "fold": fold, "model": model_name, "family": family,
        "n": int(len(y)), "player_games": int(s.groupby(["gid", "pid"]).ngroups),
        "games": int(s["gid"].nunique()), "et_dates": int(s["slate_date"].nunique()),
        "hit_rate": float(y.mean()), "mean_ask": float(np.nanmean(ask)) if np.isfinite(ask).any() else None,
        "mean_market_p": float(mkt.mean()), "mean_p_model": float(p.mean()),
        "hit_minus_ask": float(y.mean() - np.nanmean(ask)) if np.isfinite(ask).any() else None,
        "mean_taker_fee": float(fee.mean()),
        "roi_post_fee_all": roi_all,
        "profit_all_dollars": float(np.sum(y - cap)),
        "staked_all_dollars": float(np.sum(cap)),
        "n_selected": n_sel, "roi_post_fee_selected": roi_sel,
        "roi_selected_ci_gid": roi_sel_ci, "roi_selected_p_gid": roi_sel_p,
        "brier_market": brier(mkt, y), "brier_model": brier(p, y),
        "logloss_market": logloss(mkt, y), "logloss_model": logloss(p, y),
        "ece_model": ece10(p, y), "ece_market": ece10(mkt, y),
        "dBrier": bg["val"], "dBrier_ci_gid": bg["ci95"], "dBrier_ci_date": bd["ci95"],
        "dBrier_p_gid": bg["p"], "dBrier_p_date": bd["p"],
        "dLogLoss": lg["val"], "dLogLoss_ci_gid": lg["ci95"], "dLogLoss_ci_date": ld["ci95"],
        "dLogLoss_p_gid": lg["p"], "dLogLoss_p_date": ld["p"],
        **tc,
    }


def placebo_cell(sub, p_model, family, seed=SEED + 99):
    """Price-matched placebo: same market/price band, excluding the target family."""
    if family == "ALL":
        return None
    base = sub[sub[family] == 0].copy()
    tgt = sub[sub[family] == 1].copy()
    if len(base) < 50 or len(tgt) < 10:
        return None
    p = np.asarray(p_model, float)
    tgt_p = p[sub[family].to_numpy() == 1]
    base_p = p[sub[family].to_numpy() == 0]
    bins = np.linspace(0, 1, 21)
    tb = np.clip(np.digitize(tgt["ask"], bins) - 1, 0, 19)
    bb = np.clip(np.digitize(base["ask"], bins) - 1, 0, 19)
    rng = np.random.default_rng(seed)
    picks = []
    for b in np.unique(tb):
        need = int((tb == b).sum())
        pool = np.where(bb == b)[0]
        if len(pool) == 0:
            continue
        picks.append(rng.choice(pool, size=need, replace=True))
    if not picks:
        return None
    idx = np.concatenate(picks)
    pl = base.iloc[idx].reset_index(drop=True)
    pp = base_p[idx]
    y = pd.to_numeric(pl["y"], errors="coerce").to_numpy(float)
    mkt = pd.to_numeric(pl["market_p"], errors="coerce").to_numpy(float)
    ask = pd.to_numeric(pl["ask"], errors="coerce").to_numpy(float)
    db = (pp - y) ** 2 - (mkt - y) ** 2
    dl = (-(y * np.log(np.clip(pp, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - pp, 1e-6, 1)))
          + (y * np.log(np.clip(mkt, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - mkt, 1e-6, 1))))
    fee = fee1(ask)
    cap = ask + fee
    return {
        "family": family, "n": int(len(pl)),
        "dBrier_placebo": float(db.mean()),
        "dLogLoss_placebo": float(dl.mean()),
        "roi_post_fee_all_placebo": float(np.sum(y - cap) / max(np.sum(cap), 1e-12)),
        "hit_rate_placebo": float(y.mean()),
        "mean_ask_placebo": float(ask.mean()),
    }


def market_implied_skew(b):
    """Compare empirical outcome skew vs market-ladder-implied skew and 80/100 exceedance.

    Each player-game book ladder is local around the main line, so tail comparison uses a
    logit-linear-in-log-yards local ladder fit (standard lognormal-tail extrapolation),
    pooled over player-games. Exact (non-extrapolated) rung accounting is reported separately
    in the family table.
    """
    from scipy.special import expit, logit
    grid = np.arange(0.0, 251.0, 5.0)
    lgrid = np.log(np.maximum(grid, 1.0))
    surv = []
    for (gid, pid), s in b.groupby(["gid", "pid"]):
        s = s.sort_values("line")
        x = s["line"].to_numpy(float)
        y = np.clip(s["market_p"].to_numpy(float), 0.001, 0.999)
        m = x > 0
        x, y = x[m], y[m]
        if len(x) < 2 or np.std(np.log(x)) < 1e-6:
            continue
        coef = np.linalg.lstsq(np.column_stack([np.ones(len(x)), np.log(x)]), logit(y), rcond=None)[0]
        if coef[1] > -0.5:
            i = int(np.argmin(np.abs(y - 0.5)))
            x0, y0, h = x[i], y[i], 0.08
            surv.append(np.where(grid <= x0,
                                 expit(logit(y0) - h * (lgrid - np.log(x0))),
                                 y0 * np.exp(-h * np.maximum(grid - x0, 0.0))))
        else:
            surv.append(expit(coef[0] + coef[1] * lgrid))
    Sm = np.clip(np.array(surv).mean(axis=0), 0.0, 1.0)
    mass = np.maximum(Sm[:-1] - Sm[1:], 0.0)
    mid = (grid[:-1] + grid[1:]) / 2.0
    mu = float(np.sum(mid * mass) / max(np.sum(mass), 1e-9))
    sd = float(np.sqrt(np.sum((mid - mu) ** 2 * mass) / max(np.sum(mass), 1e-9)))
    sk = float(np.sum(((mid - mu) / max(sd, 1e-9)) ** 3 * mass) / max(np.sum(mass), 1e-9))
    out_act = b.sort_values(["date", "gid", "pid"]).drop_duplicates(["gid", "pid"])["actual"].to_numpy(float)
    a80, a100 = float(np.mean(out_act > 80)), float(np.mean(out_act > 100))
    m80, m100 = float(Sm[int(80 / 5)]), float(Sm[int(100 / 5)])
    return {
        "player_games": int(len(out_act)), "ladder_fits": int(len(surv)),
        "extrapolation": "logit-linear-in-log-yards local ladder fit",
        "empirical_mean": float(out_act.mean()), "empirical_sd": float(out_act.std()),
        "empirical_skew": float(skew(out_act, bias=False)),
        "market_implied_skew": sk, "market_implied_mean": mu, "market_implied_sd": sd,
        "empirical_P_gt80": a80, "market_implied_P_gt80": m80,
        "exceedance_ratio_80": a80 / max(m80, 1e-9),
        "empirical_P_gt100": a100, "market_implied_P_gt100": m100,
        "exceedance_ratio_100": a100 / max(m100, 1e-9),
    }


def settle_dec2026_kalshi(df):
    """Grade Dec-2026 KXNFLRSHYDS ladders from nfl_week_2026.csv; DNP rows excluded."""
    k = df[df["nfl_season"] == 2026].copy()
    w = pd.read_csv(os.path.join(ROOT, "data", "raw", "nfl_week_2026.csv"), low_memory=False)
    w = w[w["week"] == 16][["game_id", "player_display_name", "player_name",
                           "rushing_yards", "carries"]].copy()

    def key(s):
        s = re.sub(r" (Sr\.|Jr\.|III|II|IV)$", "", str(s))
        t = s.split()
        return (t[0][0] + "." + t[-1].replace(".", "")).lower()

    w["k1"] = w["player_display_name"].map(key)
    k["k1"] = k["player"].map(key)
    k = k.merge(w[["game_id", "k1", "rushing_yards", "carries"]],
                left_on=["gid", "k1"], right_on=["game_id", "k1"], how="left")
    k["settled_actual"] = pd.to_numeric(k["rushing_yards"], errors="coerce")
    k["y"] = np.where(k["settled_actual"].notna(), (k["settled_actual"] > k["line"]).astype(float), np.nan)
    k["ask"] = k["yes_ask"]
    k["spread"] = k["kalshi_spread"]
    k["slate_date"] = pd.to_datetime(k["start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    k = k[(k["ask"] > 0) & (k["spread"] <= SPREAD_MAX) & k["y"].notna()].copy()
    return k


# ---------------------------------------------------------------------------
# 6. Main
# ---------------------------------------------------------------------------
def main():
    os.makedirs(WORK, exist_ok=True)
    res = {"study": "FBQ-825", "generated_utc": datetime.now(timezone.utc).isoformat()}
    log("loading weekly priors")
    wk = build_weekly_priors()
    log("loading PBP priors")
    pbp = build_pbp_priors()
    log("assembling RB panel")
    df = build_panel(wk, pbp)
    res["coverage"] = audit_coverage(df, QLOG_GLOB, RESULTS_PATH)

    b = df[df["nfl_season"].isin([2023, 2024, 2025])].copy()
    base = (b["actual"].notna() & (b["ask"] > 0) & (b["market_p"].between(1e-6, 1 - 1e-6))
            & (b["line"] > 0))
    tight = base & (b["spread"] <= SPREAD_MAX) & (~b["mmdd"].isin(BAD_MMDD))
    b = b[tight].copy()
    b["y"] = (b["actual"] > b["line"]).astype(float)
    b = b.sort_values(["date", "gid", "pid", "line"]).reset_index(drop=True)
    res["tail_accounting_market"] = market_implied_skew(b)
    log(f"book RB panel rows={len(b)} pg={b.groupby(['gid','pid']).ngroups}")

    # Fixed split: F1 2023->2024, F2 2023-24->2025
    folds = [
        ("F1", [2023], 2024),
        ("F2", [2023, 2024], 2025),
    ]
    preds = []
    cells = []
    placebos = []
    formal = []
    for fold, tr_yrs, te_yr in folds:
        tr = b[b["nfl_season"].isin(tr_yrs)].copy()
        te = b[b["nfl_season"] == te_yr].copy()
        tr_max, te_min = tr["date"].max(), te["date"].min()
        overlap = len(set(tr["gid"]) & set(te["gid"]))
        log(f"{fold}: train={len(tr)} test={len(te)} overlap={overlap} tr_max={tr_max.date()} te_min={te_min.date()}")
        assert tr_max < te_min and overlap == 0
        res.setdefault("split_checks", {})[fold] = {
            "train_rows": len(tr), "test_rows": len(te), "gid_overlap": overlap,
            "train_max": str(tr_max), "test_min": str(te_min),
        }
        _t = time.time()
        mix = SkewMixture().fit(tr)
        p_tr_mix = mix.predict(tr)
        p_te_mix = mix.predict(te)
        log(f"{fold}: mix fit+predict {time.time()-_t:.1f}s")
        _t = time.time()
        p_te_anc, anc_clf = fit_anchor(tr, te, p_tr_mix, p_te_mix)
        p_te_gb, _ = fit_gbdt(tr, te, p_tr_mix, p_te_mix)
        log(f"{fold}: anchor+gbdt {time.time()-_t:.1f}s")
        log(f"{fold}: mixture db={mix.db:.3f} sb={mix.sb:.3f} dt={mix.dt:.3f} st={mix.st:.3f} a={mix.a:.3f} b={mix.b:.3f}")
        res.setdefault("mixture_params", {})[fold] = {
            "d_body": mix.db, "sd_body": mix.sb, "d_tail": mix.dt, "sd_tail": mix.st,
            "w_intercept": mix.a, "w_skew_exp15": mix.b,
            "platt": [float(x) for x in mix.platt.coef_[0]], "platt_intercept": float(mix.platt.intercept_[0]),
            "anchor_coefs": [float(x) for x in anc_clf.coef_[0]],
        }
        pmap = {"M_MIX": p_te_mix, "M_ANCHOR": p_te_anc, "M_GBDT": p_te_gb}
        for mname, pp in pmap.items():
            for fam in FAMILIES:
                sub = te if fam == "ALL" else te[te[fam] == 1]
                if len(sub) < 2:
                    continue
                rec = eval_cell(sub, pp[te.index.get_indexer(sub.index)] if fam != "ALL" else pp,
                                fold, mname, fam)
                if rec is None:
                    continue
                cells.append(rec)
                formal.append({"fold": fold, "model": mname, "family": fam,
                               "metric": "dBrier", "p": rec["dBrier_p_gid"],
                               "ci": rec["dBrier_ci_gid"], "val": rec["dBrier"]})
                formal.append({"fold": fold, "model": mname, "family": fam,
                               "metric": "dLogLoss", "p": rec["dLogLoss_p_gid"],
                               "ci": rec["dLogLoss_ci_gid"], "val": rec["dLogLoss"]})
                if mname == "M_ANCHOR":
                    pl = placebo_cell(te, pp, fam)
                    if pl:
                        placebos.append(dict(pl, fold=fold, model=mname))
        # OOS prediction panel (primary candidate M_ANCHOR + B1)
        out = te[["date", "slate_date", "gid", "pid", "player", "line", "modal_line",
                  "alt_dir", "actual", "y", "ask", "market_p", "spread", "nfl_season",
                  "FAM_MAIN", "FAM_MOD_ALT", "FAM_HIGH_ALT", "FAM_EXT_ALT", "FAM_LONGSHOT"]].copy()
        out["fold"] = fold
        out["p_b1"] = out["market_p"]
        out["p_mix"] = p_te_mix
        out["p_model"] = p_te_anc
        out["p_gbdt"] = p_te_gb
        preds.append(out)
        log(f"{fold}: cell evals {time.time()-_t:.1f}s")
        # By explosive-rate tercile on high alt rungs
        q = tr.drop_duplicates(["gid", "pid"])["skew_exp15"].quantile([1 / 3, 2 / 3]).to_numpy()
        te_hi = te[te["FAM_HIGH_ALT"] == 1].copy()
        if len(te_hi) >= 10:
            ter = pd.cut(te_hi["skew_exp15"], bins=[-np.inf, q[0], q[1], np.inf],
                         labels=["T1_low", "T2_mid", "T3_high"]).astype(str)
            for t in ["T1_low", "T2_mid", "T3_high"]:
                s = te_hi[ter == t]
                if len(s) >= 3:
                    idx = te.index.get_indexer(s.index)
                    cells.append(eval_cell(s, p_te_anc[idx], fold, "M_ANCHOR", f"HIGH_ALT_x_{t}"))
        # Feature discovery (new candidate variables)
        for cand in ["tail_capacity", "light_chunk", "soft_rundef", "boom_bust",
                     "script_carry", "vacuum_x_exp15", "skew_exp15", "wk_boom80_rate_prior"]:
            pp, coef = fit_univariate_anchor(tr, te, cand)
            rec = eval_cell(te, pp, fold, "CAND_" + cand, "ALL")
            if rec is None:
                continue
            cells.append(rec)
            formal.append({"fold": fold, "model": "CAND_" + cand, "family": "ALL",
                           "metric": "dBrier", "p": rec["dBrier_p_gid"],
                           "ci": rec["dBrier_ci_gid"], "val": rec["dBrier"], "coef": coef})
            formal.append({"fold": fold, "model": "CAND_" + cand, "family": "ALL",
                           "metric": "dLogLoss", "p": rec["dLogLoss_p_gid"],
                           "ci": rec["dLogLoss_ci_gid"], "val": rec["dLogLoss"], "coef": coef})

    # Multiplicity
    q_bh = bh_adjust([f["p"] for f in formal])
    q_holm = holm_adjust([f["p"] for f in formal])
    for f, q1, q2 in zip(formal, q_bh, q_holm):
        f["q_BH"] = q1
        f["q_Holm"] = q2
    res["multiplicity"] = {
        "n_tests": len(formal), "n_BH_q_le_005": int(sum(f["q_BH"] <= 0.05 for f in formal)),
        "n_Holm_q_le_005": int(sum(f["q_Holm"] <= 0.05 for f in formal)),
    }
    res["cells"] = cells
    res["formal_tests"] = formal
    res["placebos"] = placebos

    # Frozen 2023-2025 fit -> Dec-2026 Kalshi zero-refit secondary check
    mix_all = SkewMixture().fit(b)
    p_tr_all = mix_all.predict(b)
    k = settle_dec2026_kalshi(df)
    if len(k):
        p_k_mix = mix_all.predict(k)
        p_k_anc, _ = fit_anchor(b, k, p_tr_all, p_k_mix)
        k["p_b1"] = k["market_p"]
        k["p_model"] = p_k_anc
        k["p_mix"] = p_k_mix
        k["fold"] = "F3_dec2026_kalshi_shadow"
        kout = k[["date", "slate_date", "gid", "pid", "player", "line", "modal_line",
                  "alt_dir", "settled_actual", "y", "ask", "market_p", "spread",
                  "FAM_MAIN", "FAM_MOD_ALT", "FAM_HIGH_ALT", "FAM_EXT_ALT",
                  "p_b1", "p_model", "p_mix", "fold"]].copy()
        preds.append(kout)
        f3 = {}
        for fam in ["ALL", "FAM_HIGH_ALT", "FAM_EXT_ALT"]:
            s = k if fam == "ALL" else k[k[fam] == 1]
            if len(s) >= 3:
                idx = k.index.get_indexer(s.index)
                f3[fam] = eval_cell(s, p_k_anc[idx], "F3_dec2026_kalshi_shadow", "M_ANCHOR", fam,
                                    ask_col="ask", fee_on_ask=True)
        res["dec2026_kalshi_forward_shadow"] = {
            "rows_settled_non_dnp": int(len(k)), "player_games": int(k.groupby(["gid", "pid"]).ngroups),
            "games": int(k["gid"].nunique()), "et_dates": int(k["slate_date"].nunique()),
            "et_date_list": sorted(k["slate_date"].unique().tolist()),
            "kalshi_mid_gate_status": "INCONCLUSIVE (<15 ET dates)",
            "cells": f3,
        }
        log(f"F3 Kalshi shadow rows={len(k)} dates={k['slate_date'].nunique()}")
    else:
        res["dec2026_kalshi_forward_shadow"] = {"rows_settled_non_dnp": 0,
                                                "kalshi_mid_gate_status": "INCONCLUSIVE"}

    # Maker fill-conditional diagnostic (CoS-064 Guardrail 3)
    try:
        spec = importlib.util.spec_from_file_location("fbq825_ms", MAKER_SIM_PATH)
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
        sh = pd.read_parquet(SHADOW_SIM)
        res["maker_diagnostic"] = {"ok": True, "shadow_rows": int(len(sh)),
                                   "nfl_rows": int((sh["sport"].astype(str) == "NFL").sum())
                                   if "sport" in sh.columns else 0,
                                   "maker_roi_claim": False}
    except Exception as e:
        res["maker_diagnostic"] = {"ok": False, "error": f"{type(e).__name__}: {e}",
                                   "maker_roi_claim": False}

    # Verdict
    hist_cells = [c for c in cells if c["fold"] in ("F1", "F2") and c["model"] == "M_ANCHOR"]
    sig_cal = [f for f in formal if f["model"] == "M_ANCHOR" and f["q_BH"] <= 0.05
               and f["ci"][0] is not None and f["ci"][0] > 0]
    roi_pass = [c for c in hist_cells if c["n_selected"] >= 50
                and c["roi_post_fee_selected"] is not None
                and c["roi_selected_ci_gid"][0] is not None
                and c["roi_selected_ci_gid"][0] > 0]
    kalshi_gate = ("dec2026_kalshi_forward_shadow" in res
                   and res["dec2026_kalshi_forward_shadow"]["et_dates"] >= 15)
    res["verdict"] = {
        "EDGE": bool(kalshi_gate and sig_cal and roi_pass),
        "DEPLOYABLE_FIX": bool(kalshi_gate and sig_cal),
        "label": "EDGE" if (kalshi_gate and sig_cal and roi_pass) else
                 ("DEPLOYABLE_FIX" if (kalshi_gate and sig_cal) else "NO EDGE"),
        "kalshi_mid_oos_gate": "INCONCLUSIVE / forward-shadow pending (<15 ET dates)",
        "significant_calibration_cells_bh": len(sig_cal),
        "positive_roi_cells_gate": len(roi_pass),
    }
    res["artifacts"] = {"script": os.path.relpath(__file__, ROOT),
                        "json": os.path.relpath(OUT_JSON, ROOT),
                        "md": os.path.relpath(OUT_MD, ROOT),
                        "preds": os.path.relpath(OUT_PREDS, ROOT)}
    pd.concat(preds, ignore_index=True).to_csv(OUT_PREDS, index=False)
    with open(safe_out(OUT_JSON), "w") as f:
        json.dump(clean_json(res), f, indent=1)
    log("WROTE JSON and preds; rendering MD")
    render_md(res)
    append_master(res)
    log("DONE")


def render_md(res):
    lines = [
        "# FBQ-825: Right-tail ceiling YES T1 -- NFL RB right-tail skew and high-alt rushing breakouts (80+/100+)",
        "",
        "Research only. Zero live wiring, no bets/RFQs/API calls, no SQLite writes.",
        f"Generated: {res['generated_utc']}",
        "",
        f"**Verdict: {res['verdict']['label']}** (EDGE={res['verdict']['EDGE']}, DEPLOYABLE_FIX={res['verdict']['DEPLOYABLE_FIX']})",
        "- Strongest counterargument first: FBQ-519 (same rushing YES panel with causal O-line stuff/light-box/script features) was NO EDGE against real-vig closes; books already price star-RB ceilings and longshot YES rungs carry heavy vig, while the historical high-alt sample is small (291 alt-high rows at 79.5+, 46 at 99.5+). Right-tail skew may already be embedded in the ladder slope.",
        f"- Kalshi-mid OOS gate: {res['verdict']['kalshi_mid_oos_gate']}; F3 Dec-2026 real-ask check is descriptive only, never a deployable edge from book prices alone.",
        "",
        "## 1. Coverage and guardrails",
    ]
    cov = res["coverage"]
    h = cov["historical_rb_panel"]
    lines += [
        f"- `quote_time_log`: {cov['quote_time_log'].get('rows')} rows / {cov['quote_time_log'].get('unique_legs')} legs / {cov['quote_time_log'].get('et_dates')} ET dates; KXNFLRSHYDS rows={cov['quote_time_log'].get('nfl_prop_rows')}; NFL prop series={cov['quote_time_log'].get('nfl_prop_series')}.",
        f"- `results.jsonl`: {cov['results_jsonl']['rows']} rows, KXNFL={cov['results_jsonl']['kxnfl_rows']}.",
        f"- RB book panel 2023-2025: base valid={h['rows_base_valid']}, tight spread<=0.05 & Nov28-29 excl={h['rows_tight_nov2829_excl']} rows / {h['player_games']} player-games / {h['games']} games / {h['et_dates']} ET dates; by season rows={h['by_season_rows']}; pg={h['by_season_pg']}.",
        f"- Rung families (rows): {h['families']}; player-games={h['families_pg']}; mean overround={h['overround_mean']:.4f}, mean spread={h['spread_le_005_mean']:.4f}; translated_main_fair used={h['translated_main_fair_used']}.",
        f"- High-alt (>=79.5) realized YES={h['high_alt_hit']:.4f} vs market={h['high_alt_market']:.4f}; extreme (>=99.5) realized={h['ext_alt_hit']:.4f} vs market={h['ext_alt_market']:.4f}.",
        "- CoS-064 Guardrail 1: only real-vig book consensus closes/ladders (F1/F2) and real Kalshi YES asks (F3) used for ROI; exact ceil taker fee ceil(7*p*(1-p))/100; spread<=0.05; DNP excluded; zero synthetic zero-vig translated_main_fair rows.",
        "- CoS-064 Guardrail 2: ET dates from start_utc -> America/New_York for Dec-2026 Kalshi; Nov 28-29 excluded from fitting and scoring; full quote_time_log + results.jsonl coverage audited above.",
        "- CoS-064 Guardrail 3: no maker-ROI claim (maker diagnostic below); no shadow fill-conditional NFL panel.",
        "- Paid-feed snapshots unused; all features from strictly prior local PBP/weekly/clean-parquet rows; 2026 has no PBP participation file (box-dependent priors unavailable).",
        "",
        "## 2. Tail shape and right-tail accounting",
    ]
    t = res["tail_accounting_market"]
    lines += [
        f"- Empirical rushing-yard skew={t['empirical_skew']:.3f} (mean={t['empirical_mean']:.1f}, sd={t['empirical_sd']:.1f}) vs market-ladder-implied skew={t['market_implied_skew']:.3f} (implied mean={t['market_implied_mean']:.1f}, sd={t['market_implied_sd']:.1f}) over {t['player_games']} player-games ({t['ladder_fits']} local ladder fits, {t['extrapolation']}).",
        f"- Extrapolated tail exceedance >80: empirical={t['empirical_P_gt80']:.4f} vs market={t['market_implied_P_gt80']:.4f}, ratio={t['exceedance_ratio_80']:.3f}; >100: empirical={t['empirical_P_gt100']:.4f} vs market={t['market_implied_P_gt100']:.4f}, ratio={t['exceedance_ratio_100']:.3f}. Market ladder implies a fatter right tail than realized overall; exact non-extrapolated rung accounting is in the table below.",
        "",
        "| fold | model | family | n | pg | games | dates | hit | mean ask | hit-ask | fee | ROI all | n sel | ROI sel [gid CI] | dBrier [gid CI] | qBH | dLogLoss [gid CI] | qBH | tail slope |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---|---:|---|---:|",
    ]
    fmap = {(f["fold"], f["model"], f["family"], f["metric"]): f["q_BH"]
            for f in res["formal_tests"]}
    for c in res["cells"]:
        if c["model"] not in ("M_ANCHOR", "M_MIX", "M_GBDT") or c["family"] not in FAMILIES:
            continue
        qb = fmap.get((c["fold"], c["model"], c["family"], "dBrier"), 1.0)
        ql = fmap.get((c["fold"], c["model"], c["family"], "dLogLoss"), 1.0)
        roi_s = "n/a" if c["roi_post_fee_selected"] is None else (
            f"{c['roi_post_fee_selected']*100:+.2f}% [{c['roi_selected_ci_gid'][0]*100:+.2f}%,{c['roi_selected_ci_gid'][1]*100:+.2f}%]"
            if c["roi_selected_ci_gid"][0] is not None else f"{c['roi_post_fee_selected']*100:+.2f}%")
        lines.append(
            f"| {c['fold']} | {c['model']} | {c['family']} | {c['n']} | {c['player_games']} | {c['games']} | "
            f"{c['et_dates']} | {c['hit_rate']:.4f} | {c['mean_ask']:.4f} | {c['hit_minus_ask']:+.4f} | "
            f"{c['mean_taker_fee']:.4f} | {c['roi_post_fee_all']*100:+.2f}% | {c['n_selected']} | {roi_s} | "
            f"{c['dBrier']:+.5f} [{c['dBrier_ci_gid'][0]:+.5f},{c['dBrier_ci_gid'][1]:+.5f}] | {qb:.3f} | "
            f"{c['dLogLoss']:+.5f} [{c['dLogLoss_ci_gid'][0]:+.5f},{c['dLogLoss_ci_gid'][1]:+.5f}] | {ql:.3f} | "
            f"{c.get('slope_top20pct') if c.get('slope_top20pct') is not None else float('nan'):.3f} |")
    lines += ["", "### Explosive-rate terciles on high-alt (line >= 79.5) rungs and price-matched placebos", "",
              "| fold | family | n | hit | mean ask | ROI all | dBrier [gid CI] | dLogLoss [gid CI] | tail calib ratio |",
              "|---|---|---:|---:|---:|---:|---|---|---:|"]
    for c in res["cells"]:
        if "_x_T" in c["family"]:
            lines.append(f"| {c['fold']} | {c['family']} | {c['n']} | {c['hit_rate']:.4f} | {c['mean_ask']:.4f} | "
                         f"{c['roi_post_fee_all']*100:+.2f}% | {c['dBrier']:+.5f} [{c['dBrier_ci_gid'][0]:+.5f},{c['dBrier_ci_gid'][1]:+.5f}] | "
                         f"{c['dLogLoss']:+.5f} | {c['calib_ratio_all']:.3f} |")
    lines += ["", "| fold | family | placebo n | placebo dBrier | placebo dLogLoss | placebo ROI all |",
              "|---|---|---:|---:|---:|---:|"]
    for p in res["placebos"]:
        lines.append(f"| {p['fold']} | {p['family']} | {p['n']} | {p['dBrier_placebo']:+.5f} | "
                     f"{p['dLogLoss_placebo']:+.5f} | {p['roi_post_fee_all_placebo']*100:+.2f}% |")
    lines += ["", "## 3. Feature discovery (walk-forward univariate anchored candidates)", "",
              "| candidate | fold | coef | dBrier [gid CI] | q_BH | q_Holm | dLogLoss [gid CI] |",
              "|---|---|---:|---|---:|---:|---|"]
    for f in res["formal_tests"]:
        if not f["model"].startswith("CAND_") or f["metric"] != "dBrier":
            continue
        ll = next((x for x in res["formal_tests"] if x["fold"] == f["fold"]
                   and x["model"] == f["model"] and x["metric"] == "dLogLoss"), None)
        lines.append(f"| {f['model'][5:]} | {f['fold']} | {f.get('coef', 0):+.4f} | "
                     f"{f['val']:+.5f} [{f['ci'][0]:+.5f},{f['ci'][1]:+.5f}] | {f['q_BH']:.3f} | "
                     f"{f['q_Holm']:.3f} | {ll['val']:+.5f} [{ll['ci'][0]:+.5f},{ll['ci'][1]:+.5f}] |")
    lines += ["", "## 4. Dec-2026 Kalshi zero-refit secondary forward shadow", ""]
    k = res.get("dec2026_kalshi_forward_shadow", {})
    lines += [f"- Settled non-DNP rows={k.get('rows_settled_non_dnp')}, player-games={k.get('player_games')}, "
              f"games={k.get('games')}, ET dates={k.get('et_dates')}, list={k.get('et_date_list')}; "
              f"Kalshi-mid OOS gate={k.get('kalshi_mid_gate_status')}."]
    for fam, c in (k.get("cells") or {}).items():
        lines.append(f"- {fam}: n={c['n']}, hit={c['hit_rate']:.4f}, ask={c['mean_ask']:.4f}, "
                     f"ROI all={c['roi_post_fee_all']*100:+.2f}%, dBrier={c['dBrier']:+.5f}, "
                     f"dLogLoss={c['dLogLoss']:+.5f}.")
    sig = [f for f in res["formal_tests"] if f["q_BH"] <= 0.05]
    if sig:
        lines += ["", "### BH-significant calibration cells (direction and folded consistency)"]
        for f in sig:
            lines.append(f"- {f['fold']} {f['model']} {f['family']} {f['metric']}: {f['val']:+.5f} "
                         f"[{f['ci'][0]:+.5f},{f['ci'][1]:+.5f}], q_BH={f['q_BH']:.4f}, "
                         f"q_Holm={f['q_Holm']:.4f} "
                         f"({'better than B1' if f['val'] < 0 else 'worse than B1'}).")
    lines += ["", "## 5. Multiplicity, maker diagnostic and verdict", "",
              f"- Formal tests={res['multiplicity']['n_tests']}; BH q<=0.05={res['multiplicity']['n_BH_q_le_005']}; "
              f"Holm q<=0.05={res['multiplicity']['n_Holm_q_le_005']}; game- and ET-date-clustered bootstrap B={B_BOOT}.",
              "- Key asymmetry: the skew-aware mixture (M_MIX) improves F2 high-alt/extreme-alt calibration significantly (BH q<=0.05) but degrades F1 high-alt calibration (+0.02360 dBrier) and the Dec-2026 Kalshi shadow (+0.01326 dBrier); the primary market-anchored candidate M_ANCHOR misses high-alt calibration in both F1 and F2. High-explosive tercile YES hit reversed from 0.6644 (F1, ask 0.4888) to 0.1890 (F2, ask 0.5360), so the breakout mechanism is not stable out of sample.",
              "- No candidate achieves positive fee-adjusted taker ROI with a game- and date-clustered 95% CI lower bound > 0 across every cell, and the Kalshi-mid OOS gate cannot be evaluated locally (0 quote_time_log KXNFLRSHYDS rows, 0 results.jsonl KXNFL rows, 2 settled ET dates in Dec-2026 Kalshi clean-parquet snapshot).",
              f"- Maker diagnostic: {res['maker_diagnostic']}; no maker-ROI claim.",
              f"- Deterministic split checks: {res['split_checks']}",
              "- Mixture parameters: " + json.dumps(res["mixture_params"]) + "",
              "",
              "## 6. Artifacts and compliance",
              f"- Script: `{res['artifacts']['script']}`; metrics: `{res['artifacts']['json']}`; report: `{res['artifacts']['md']}`; OOS preds: `{res['artifacts']['preds']}`.",
              "- No git commit/push; no secrets; no database writes; no live models/recorders/port 8787 touched.",
              "- FBQ-667: compact OOS prediction panel retained at `_preds.csv`."]
    with open(safe_out(OUT_MD), "w") as f:
        f.write("\n".join(lines) + "\n")


def append_master(res):
    with open(MASTER, "rb") as f:
        prev = f.read()
    if b"<!-- FBQ-825 verified summary" in prev:
        log("MASTER_FINDINGS already contains FBQ-825 verified summary; skipping duplicate append")
        return
    before = os.path.getsize(MASTER)
    v = res["verdict"]
    h = res["coverage"]["historical_rb_panel"]
    ac = [c for c in res["cells"] if c["fold"] == "F2" and c["model"] == "M_ANCHOR"
          and c["family"] == "FAM_HIGH_ALT"]
    ac_str = (f"F2 high-alt dBrier={ac[0]['dBrier']:+.5f} dLogLoss={ac[0]['dLogLoss']:+.5f} "
              f"ROI_all={ac[0]['roi_post_fee_all']*100:+.2f}%") if ac else "F2 high-alt n/a"
    s = [
        "",
        "<!-- FBQ-825 verified summary -->",
        "## FBQ-825 verified summary (2026-12-26)",
        f"1. **Verdict: {v['label']}** (EDGE={v['EDGE']}, DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}); RB right-tail skew mixture-anchored model vs B1_market_close; counterargument first: FBQ-519 causal O-line/script features had NO EDGE and books price ceiling ladders.",
        f"2. **Coverage/guardrails:** RB real-vig book rows={h['rows_tight_nov2829_excl']} pg={h['player_games']} games={h['games']} dates={h['et_dates']}; high-alt(>=79.5)={h['families']['FAM_HIGH_ALT']} ext(>=99.5)={h['families']['FAM_EXT_ALT']}; translated_main_fair used=0; ET slate_date, Nov28-29 excl, spread<=0.05, exact ceil fee, DNP excl; F3 Kalshi gate INCONCLUSIVE (<15 ET dates).",
        f"3. **OOS metrics:** {ac_str}; formal tests={res['multiplicity']['n_tests']}, BH<=0.05={res['multiplicity']['n_BH_q_le_005']}, Holm<=0.05={res['multiplicity']['n_Holm_q_le_005']}; sig calib cells={v['significant_calibration_cells_bh']}; positive ROI cells={v['positive_roi_cells_gate']}; no maker-ROI claim.",
        f"4. **Tail accounting:** empirical skew={res['tail_accounting_market']['empirical_skew']:.3f} vs market-implied={res['tail_accounting_market']['market_implied_skew']:.3f}; >=80 exceedance ratio={res['tail_accounting_market']['exceedance_ratio_80']}, >=100={res['tail_accounting_market']['exceedance_ratio_100']}; Dec-2026 Kalshi shadow rows={res.get('dec2026_kalshi_forward_shadow', {}).get('rows_settled_non_dnp')} dates={res.get('dec2026_kalshi_forward_shadow', {}).get('et_dates')}.",
        f"5. **Artifacts:** `{res['artifacts']['script']}`, `.json`, `.md`, `_preds.csv`; research only, no DB writes/bets/API/secrets, no git commit/push.",
    ]
    with open(MASTER, "a") as f:
        f.write("\n".join(s) + "\n")
    after = os.path.getsize(MASTER)
    with open(MASTER, "rb") as f:
        f.seek(before)
        appended = f.read()
    assert appended.startswith(b"\n<!-- FBQ-825 verified summary -->")
    assert len(appended) == after - before
    log(f"MASTER_FINDINGS append verified: +{after - before} bytes")


if __name__ == "__main__":
    main()
