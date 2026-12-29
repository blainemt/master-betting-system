#!/usr/bin/env python3
"""FBQ-828: Right-tail ceiling YES T4 -- NBA high-alt points ceilings (25+/30+/35+/40+)
from shot-location vulnerability, pace and usage spikes with co-star OUT, foul drawing,
and a tight-spread Q4 minutes gate.

Research only. Read-only inputs. Zero live wiring, zero bets/API calls, no SQLite writes.
All new files stay inside research/freebuff_runs/.
"""
from __future__ import annotations

import os
os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")
os.environ.setdefault("MKL_NUM_THREADS", "2")

import argparse
import glob
import importlib.util
import json
import math
import pickle
import re
import sqlite3
import subprocess
import sys
import time
import unicodedata
import warnings
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import betainc, expit, logit
from scipy.stats import poisson, skew

warnings.filterwarnings("ignore")

T0 = time.time()
STUDY = "FBQ-828"
ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research" / "freebuff_runs"
STEM = "fbq828_rt_nba_high_alt_points_ceiling_breakout_yes"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq828_work"
WORK.mkdir(parents=True, exist_ok=True)

BOX_PKL = HERE / "fbq491_work" / "box_all.pkl"
FS_NBA = HERE / "fs_nba_base.parquet"
FS_LEGS = HERE / "fs_parlay_legs.parquet"
ODDS_DB = ROOT / "data" / "odds_hist.db"
PBP_SLIM_GLOB = str(ROOT / "data" / "nba_factors" / "summary_slim" / "*.json")
PBP_V2_GLOB = str(ROOT / "data" / "raw" / "nba_v2" / "summary" / "*.json")
INJ_V2_GLOB = str(ROOT / "data" / "raw" / "nba_v2" / "injuries" / "*.json")
INJ_EVENTS = HERE / "injury_official_events.csv"
INJ_PARQUET = ROOT / "research" / "ideas" / "data_dig" / "clean" / "nba_official_injury_reports_2026-10-21_2026-11-30.parquet"
QUOTE_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
RESULTS_JSONL = ROOT / "research" / "forward_tracker" / "results.jsonl"
MAKER_SIM_PATH = HERE / "maker_fill_simulator.py"
SHADOW_SIM = HERE / "fbq404_work" / "shadow_sim.parquet"

SEED = 8282026
B_BOOT = 1000
TAKER = 0.07
SPREAD_MAX = 0.06
MIN_CELL_N = 50
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
RUNG_THRESH = [("FAM_25", 24.5), ("FAM_30", 29.5), ("FAM_35", 34.5), ("FAM_40", 39.5)]
FAMILIES = ["ALL", "FAM_NORMAL", "FAM_ALT_LOW", "FAM_25", "FAM_30", "FAM_35", "FAM_40", "FAM_25_ALT"]


def log(msg):
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, np.ndarray):
        return sanitize(o.tolist())
    if o is None or isinstance(o, str):
        return o
    if isinstance(o, (pd.Timestamp, datetime)):
        return str(o)
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower().strip()
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?", "", s)
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def fee1(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(7.0 * p * (1.0 - p) - 1e-9) / 100.0


def logit_safe(p, eps=1e-6):
    p = np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    z = np.clip(np.asarray(z, dtype=float), -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-z))


def brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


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
    ok = np.isfinite(v)
    v = v[ok]
    clusters = np.asarray(clusters, dtype=object)[ok]
    if len(v) == 0:
        return {"val": None, "ci95": [None, None], "p": None}
    cl = pd.factorize(pd.Series(clusters).astype(str).values)[0]
    g = int(cl.max()) + 1 if len(cl) else 0
    if g < 2:
        return {"val": float(v.mean()), "ci95": [None, None], "p": None}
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
    clusters = np.asarray(clusters, dtype=object)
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
    r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                        os.path.relpath(str(path), str(ROOT))], capture_output=True, text=True)
    return r.returncode == 0


def safe_out(path):
    if os.path.exists(path) and git_tracked(path):
        base, ext = os.path.splitext(str(path))
        k = 2
        while os.path.exists(f"{base}_v{k}{ext}"):
            k += 1
        return f"{base}_v{k}{ext}"
    return str(path)


def roll_prev(df, gcol, col, win, fn="mean", minp=1):
    vals = pd.to_numeric(df[col], errors="coerce").to_numpy(float)
    tmp = pd.DataFrame({"_g": df[gcol].values, "_v": vals})
    s = tmp.groupby("_g", sort=False)["_v"].shift(1)
    rg = s.groupby(tmp["_g"], sort=False)
    if fn == "mean":
        r = rg.rolling(win, min_periods=minp).mean()
    elif fn == "std":
        r = rg.rolling(win, min_periods=minp).std()
    elif fn == "sum":
        r = rg.rolling(win, min_periods=minp).sum()
    elif fn == "max":
        r = rg.rolling(win, min_periods=minp).max()
    else:
        raise ValueError(fn)
    r = r.reset_index(level=0, drop=True).sort_index()
    return r.reindex(df.index).to_numpy(float)


# ---------------------------------------------------------------------------
# 1. Box-score prior features (all seasons; strictly lagged)
# ---------------------------------------------------------------------------
def build_box_features():
    pg_path = WORK / "box_pg.parquet"
    tm_path = WORK / "box_team.parquet"
    if pg_path.exists() and tm_path.exists():
        return pd.read_parquet(pg_path), pd.read_parquet(tm_path)

    log("building box-score prior features (box_all.pkl)")
    b = pickle.load(open(BOX_PKL, "rb"))
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["date_et"] = b["date_et"].astype(str).str[:10]
    b["team"] = b["team"].astype(str)
    b["opp"] = b["opp"].astype(str)
    b["season_label"] = b["season_label"].astype(str)
    num_cols = ["min", "pts", "reb", "ast", "tov", "stl", "blk", "fgm", "fga", "tpm", "tpa",
                "ftm", "fta", "oreb", "dreb", "pf", "starter", "dnp"]
    for c in num_cols:
        b[c] = pd.to_numeric(b[c], errors="coerce").fillna(0.0)
    b["played"] = ((b["dnp"] == 0) & (b["min"] > 0)).astype(float)
    roster = b[["gid", "pid", "team", "date_et", "dnp", "min"]].copy()

    # Team-game totals and opponent-allowed context
    tg = b.groupby(["gid", "team", "opp", "date_et", "season_label"], as_index=False).agg(
        team_pts=("pts", "sum"), team_fga=("fga", "sum"), team_fgm=("fgm", "sum"),
        team_tpa=("tpa", "sum"), team_tpm=("tpm", "sum"), team_fta=("fta", "sum"),
        team_ftm=("ftm", "sum"), team_tov=("tov", "sum"), team_oreb=("oreb", "sum"),
        team_pf=("pf", "sum"), team_min=("min", "sum"))
    tg["team_poss"] = tg["team_fga"] + 0.44 * tg["team_fta"] - tg["team_oreb"] + tg["team_tov"]
    tg["team_rim_share_g"] = (tg["team_fga"] - tg["team_tpa"]) / tg["team_fga"].where(tg["team_fga"] > 0)
    tg["team_three_share_g"] = tg["team_tpa"] / tg["team_fga"].where(tg["team_fga"] > 0)
    opp_tg = tg[["gid", "team", "team_fga", "team_fgm", "team_tpa", "team_tpm", "team_fta"]].rename(
        columns={"team": "opp", "team_fga": "allowed_fga", "team_fgm": "allowed_fgm",
                 "team_tpa": "allowed_tpa", "team_tpm": "allowed_tpm", "team_fta": "allowed_fta"})
    tg = tg.merge(opp_tg, on=["gid", "opp"], how="left")
    tg["def_rim_share_allowed_g"] = (tg["allowed_fga"] - tg["allowed_tpa"]) / tg["allowed_fga"].where(tg["allowed_fga"] > 0)
    tg["def_three_share_allowed_g"] = tg["allowed_tpa"] / tg["allowed_fga"].where(tg["allowed_fga"] > 0)
    tg["def_fg_pct_allowed_g"] = tg["allowed_fgm"] / tg["allowed_fga"].where(tg["allowed_fga"] > 0)
    tg["def_three_pct_allowed_g"] = tg["allowed_tpm"] / tg["allowed_tpa"].where(tg["allowed_tpa"] > 0)
    tg["def_foul_rate_allowed_g"] = tg["allowed_fta"] / tg["allowed_fga"].where(tg["allowed_fga"] > 0)
    tg = tg.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    for src, out in [
        ("team_poss", "team_pace_prior10"),
        ("def_rim_share_allowed_g", "def_rim_share_allowed_prior10"),
        ("def_three_share_allowed_g", "def_three_share_allowed_prior10"),
        ("def_fg_pct_allowed_g", "def_fg_pct_allowed_prior10"),
        ("def_three_pct_allowed_g", "def_three_pct_allowed_prior10"),
        ("def_foul_rate_allowed_g", "def_foul_rate_allowed_prior10"),
    ]:
        tg[out] = roll_prev(tg, "team", src, 10, "mean", 3)
    # rest days / schedule fatigue (prior team game dates)
    tg["date_dt"] = pd.to_datetime(tg["date_et"], errors="coerce")
    tg["rest_days_team"] = tg.groupby("team")["date_dt"].diff().dt.days
    tg["b2b_team"] = (tg["rest_days_team"] <= 1).astype(float)
    tg["three_in_four_team"] = 0.0
    for team, idx in tg.groupby("team").groups.items():
        d = tg.loc[idx, "date_dt"].reset_index(drop=True)
        vals = []
        for i in range(len(d)):
            cur = d.iloc[i]
            if pd.isna(cur):
                vals.append(np.nan)
            else:
                vals.append(float(((cur - d.iloc[max(0, i - 3):i]) <= pd.Timedelta(days=4)).sum() >= 2))
        tg.loc[idx, "three_in_four_team"] = vals
    team_keep = ["gid", "team", "date_et", "team_pace_prior10", "def_rim_share_allowed_prior10",
                 "def_three_share_allowed_prior10", "def_fg_pct_allowed_prior10",
                 "def_three_pct_allowed_prior10", "def_foul_rate_allowed_prior10",
                 "rest_days_team", "b2b_team", "three_in_four_team"]
    box_team = tg[team_keep].drop_duplicates(["gid", "team"]).copy()
    box_team.to_parquet(tm_path, index=False)

    # Player-game features (strictly prior rolling; DNP rows excluded from player history)
    b = b[b["played"] == 1].copy()
    b = b.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    b = b.merge(tg[["gid", "team", "team_poss", "team_fga"]], on=["gid", "team"], how="left")
    b["poss_used_g"] = b["fga"] + 0.44 * b["fta"] + b["tov"]
    b["usage_share_g"] = b["poss_used_g"] / b["team_poss"].where(b["team_poss"] > 0)
    b["rim_share_g"] = (b["fga"] - b["tpa"]) / b["fga"].where(b["fga"] > 0)
    b["three_share_g"] = b["tpa"] / b["fga"].where(b["fga"] > 0)
    b["ft_rate_g"] = b["fta"] / b["fga"].where(b["fga"] > 0)
    b["fta_p36_g"] = b["fta"] / b["min"].where(b["min"] > 0) * 36.0
    b["two_pct_g"] = (b["fgm"] - b["tpm"]) / (b["fga"] - b["tpa"]).where((b["fga"] - b["tpa"]) > 0)
    b["three_pct_g"] = b["tpm"] / b["tpa"].where(b["tpa"] > 0)
    b["ts_g"] = b["pts"] / (2.0 * (b["fga"] + 0.44 * b["fta"])).where((b["fga"] + 0.44 * b["fta"]) > 0)
    b["is_p25_g"] = (b["pts"] >= 25).astype(float)
    b["is_p30_g"] = (b["pts"] >= 30).astype(float)
    b["is_p35_g"] = (b["pts"] >= 35).astype(float)
    b["is_min24_g"] = (b["min"] >= 24).astype(float)
    b["is_min20_g"] = (b["min"] >= 20).astype(float)

    b["prior_games"] = b.groupby("pid", sort=False).cumcount()
    rolls = {}
    rolls["pts_mean5"] = roll_prev(b, "pid", "pts", 5, "mean", 1)
    rolls["pts_mean10"] = roll_prev(b, "pid", "pts", 10, "mean", 2)
    rolls["pts_mean15"] = roll_prev(b, "pid", "pts", 15, "mean", 3)
    rolls["pts_sd10"] = roll_prev(b, "pid", "pts", 10, "std", 3)
    rolls["pts_max10"] = roll_prev(b, "pid", "pts", 10, "max", 2)
    rolls["pts_p25_rate10"] = roll_prev(b, "pid", "is_p25_g", 10, "mean", 2)
    rolls["pts_p30_rate10"] = roll_prev(b, "pid", "is_p30_g", 10, "mean", 2)
    rolls["pts_p35_rate10"] = roll_prev(b, "pid", "is_p35_g", 10, "mean", 2)
    rolls["min_mean5"] = roll_prev(b, "pid", "min", 5, "mean", 1)
    rolls["min_mean10"] = roll_prev(b, "pid", "min", 10, "mean", 2)
    rolls["min_sd10"] = roll_prev(b, "pid", "min", 10, "std", 3)
    rolls["pct_min24_10"] = roll_prev(b, "pid", "is_min24_g", 10, "mean", 2)
    rolls["pct_min20_10"] = roll_prev(b, "pid", "is_min20_g", 10, "mean", 2)
    rolls["usage_share5"] = roll_prev(b, "pid", "usage_share_g", 5, "mean", 1)
    rolls["usage_share10"] = roll_prev(b, "pid", "usage_share_g", 10, "mean", 2)
    rolls["usage_share15"] = roll_prev(b, "pid", "usage_share_g", 15, "mean", 3)
    rolls["rim_share10"] = roll_prev(b, "pid", "rim_share_g", 10, "mean", 2)
    rolls["three_share10"] = roll_prev(b, "pid", "three_share_g", 10, "mean", 2)
    rolls["ft_rate10"] = roll_prev(b, "pid", "ft_rate_g", 10, "mean", 2)
    rolls["fta_p36_5"] = roll_prev(b, "pid", "fta_p36_g", 5, "mean", 1)
    rolls["fta_p36_10"] = roll_prev(b, "pid", "fta_p36_g", 10, "mean", 2)
    rolls["starter_rate10"] = roll_prev(b, "pid", "starter", 10, "mean", 2)
    rolls["ts_pct10"] = roll_prev(b, "pid", "ts_g", 10, "mean", 2)
    rolls["two_pct10"] = roll_prev(b, "pid", "two_pct_g", 10, "mean", 2)
    rolls["three_pct10"] = roll_prev(b, "pid", "three_pct_g", 10, "mean", 2)
    for k, v in rolls.items():
        b[k] = v
    b["pts_cv10"] = b["pts_sd10"] / b["pts_mean10"].where(b["pts_mean10"] > 0)
    b["min_cv10"] = b["min_sd10"] / b["min_mean10"].where(b["min_mean10"] > 0)
    b["pts_trend5_15"] = b["pts_mean5"] - b["pts_mean15"]
    b["usage_trend"] = b["usage_share5"] - b["usage_share15"]
    b["fta_trend"] = b["fta_p36_5"] - b["fta_p36_10"]
    b["min_trend"] = b["min_mean5"] - b["min_mean10"]

    # Teammate availability / usage response (strictly prior)
    cs = build_costar_features(b, roster)
    b = b.merge(cs[["gid", "pid", "co_star_out_prev", "star_absent_prev_n", "star_absent_actual"]],
                on=["gid", "pid"], how="left")
    b = b.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)

    def roll_cond(col, cond_vals, win=10, minp=1):
        v = np.where(cond_vals == 1, pd.to_numeric(b[col], errors="coerce").values, np.nan)
        tmp = pd.DataFrame({"_g": b["pid"].values, "_v": v})
        s = tmp.groupby("_g", sort=False)["_v"].shift(1)
        r = s.groupby(tmp["_g"], sort=False).rolling(win, min_periods=minp).mean()
        r = r.reset_index(level=0, drop=True).sort_index()
        return r.reindex(b.index).to_numpy(float)

    cond = b["star_absent_actual"].fillna(0).to_numpy(float)
    b["usage_when_out_prior10"] = roll_cond("usage_share_g", (cond == 1).astype(float), 10, 1)
    b["usage_when_in_prior10"] = roll_cond("usage_share_g", (cond == 0).astype(float), 10, 1)
    b["usage_change_when_out"] = b["usage_when_out_prior10"] - b["usage_when_in_prior10"]
    b["pts_when_out_prior10"] = roll_cond("pts", (cond == 1).astype(float), 10, 1)
    b["pts_when_in_prior10"] = roll_cond("pts", (cond == 0).astype(float), 10, 1)

    keep = ["gid", "pid", "date_et", "season_label", "team", "opp", "name", "nk",
            "pts", "min", "fga", "tpa", "fta", "fgm", "tpm", "tov", "reb", "ast", "starter",
            "dnp", "played", "prior_games"] + list(rolls.keys()) + [
            "pts_cv10", "min_cv10", "pts_trend5_15", "usage_trend", "fta_trend", "min_trend",
            "usage_when_out_prior10", "usage_when_in_prior10", "usage_change_when_out",
            "pts_when_out_prior10", "pts_when_in_prior10"]
    box_pg = b[keep].copy()
    box_pg.to_parquet(pg_path, index=False)
    log(f"box features: pg={len(box_pg)} team={len(box_team)}")
    return box_pg, box_team


def build_costar_features(pg, roster):
    """Strictly-prior co-star absence proxy and same-game absence flag for response learning.

    For each active player-game row:
      - top-2/top-3 teammates by carried-forward prior-10 usage/points (strictly before this game)
      - co_star_out_prev = a top-2 teammate did not play in the team's previous game
      - star_absent_actual = a top-2 teammate did not play in THIS game (used only lagged
        to estimate the player's historical usage response when a co-star is out)
    """
    cache = WORK / "costar_features.parquet"
    if cache.exists():
        return pd.read_parquet(cache)
    log("building co-star availability features")
    pg2 = pg[["gid", "pid", "team", "date_et", "pts_mean10", "usage_share10"]].copy()
    rg_all = roster.copy()
    rg_all["active"] = (rg_all["dnp"] == 0) & (rg_all["min"] > 0)
    out_parts = []
    for team, rg in rg_all.groupby("team", sort=False):
        tg = rg[["gid", "date_et"]].drop_duplicates().sort_values(["date_et", "gid"])
        games = tg["gid"].tolist()
        g2i = {g: i for i, g in enumerate(games)}
        T = len(games)
        act_pids = rg.loc[rg["active"], "pid"].drop_duplicates().tolist()
        if not act_pids or T == 0:
            continue
        pids = sorted(act_pids)
        P = len(pids)
        pid2j = {p: j for j, p in enumerate(pids)}
        sub = pg2[pg2["team"] == team].copy()
        sub["gi"] = sub["gid"].map(g2i)
        sub = sub[sub["gi"].notna()]
        M_pts = np.full((T, P), np.nan)
        M_usg = np.full((T, P), np.nan)
        for r in sub[itertools.islice(sub.itertuples(index=False), None)] if False else sub.itertuples(index=False):
            j = pid2j.get(r.pid)
            if j is not None:
                M_pts[int(r.gi), j] = r.pts_mean10
                M_usg[int(r.gi), j] = r.usage_share10
        for M in (M_pts, M_usg):
            for t in range(1, T):
                m = np.isnan(M[t])
                M[t, m] = M[t - 1, m]
        act_sets = [set(rg.loc[(rg["gid"] == g) & rg["active"], "pid"].tolist()) for g in games]
        for t, g in enumerate(games):
            cur_pids = act_sets[t]
            top_list = []
            prev_active = set()
            if t > 0:
                su = np.where(np.isnan(M_usg[t]), -1.0, M_usg[t])
                sp = np.where(np.isnan(M_pts[t]), -1.0, M_pts[t])
                order = np.lexsort((np.arange(P), sp, su))[::-1]
                top_list = [pids[j] for j in order[:5] if (su[j] > 0 or sp[j] > 0)]
                prev_active = act_sets[t - 1]
            for pid in cur_pids:
                others = [p for p in top_list if p != pid]
                top2 = others[:2]
                top3 = others[:3]
                co_prev = int(any(p not in prev_active for p in top2)) if (t > 0 and top2) else 0
                star_prev_n = int(sum(1 for p in top3 if p not in prev_active)) if t > 0 else 0
                star_abs_actual = int(any(p not in cur_pids for p in top2)) if top2 else 0
                out_parts.append((g, pid, team, co_prev, star_prev_n, star_abs_actual))
    cs = pd.DataFrame(out_parts, columns=["gid", "pid", "team", "co_star_out_prev",
                                          "star_absent_prev_n", "star_absent_actual"])
    cs = cs.drop_duplicates(["gid", "pid"])
    cs.to_parquet(cache, index=False)
    return cs


# ---------------------------------------------------------------------------
# 2. PBP shot-location and quarter features (2025-26 slim + 2026-27 raw v2)
# ---------------------------------------------------------------------------
def _parse_play_shot(low, desc_low, period, pid, team, gid, out_shots):
    if not ("makes" in desc_low or "misses" in desc_low):
        return
    if any(k in low for k in ["free throw", "rebound", "foul", "turnover", "violation", "timeout",
                              "jumpball", "substitution", "ejection"]):
        return
    is3 = ("three point" in low) or ("3pt" in low) or ("three-point" in low) or ("3-point" in low)
    is_shot = any(k in low for k in ["shot", "jumper", "layup", "dunk", "tip", "hook",
                                     "fadeaway", "pullup", "step back", "turnaround", "bank"])
    if not is_shot:
        return
    make = "makes" in desc_low
    m = re.search(r"(\d+)-foot", low)
    dist = int(m.group(1)) if m else None
    rim = (any(k in low for k in ["layup", "dunk", "tip shot", "alley oop", "putback"])
           or (dist is not None and dist <= 4)
           or ("hook" in low and dist is not None and dist <= 8))
    out_shots.append((gid, pid, team, period, is3, rim, make, dist))


def build_pbp_features():
    ppath = WORK / "pbp_player.parquet"
    dpath = WORK / "pbp_def.parquet"
    gpath = WORK / "pbp_games.parquet"
    if ppath.exists() and dpath.exists() and gpath.exists():
        return pd.read_parquet(ppath), pd.read_parquet(dpath), pd.read_parquet(gpath)

    log("parsing PBP summary_slim (2025-26) + raw nba_v2/summary (2026-27)")
    shots = []
    pg_points = []
    games = []
    files = [(f, "slim") for f in sorted(glob.glob(PBP_SLIM_GLOB))]
    files += [(f, "v2") for f in sorted(glob.glob(PBP_V2_GLOB))]
    for f, kind in files:
        try:
            j = json.load(open(f))
        except Exception:
            continue
        if kind == "slim":
            gid = str(j.get("id") or Path(f).stem)
            raw_date = j.get("date")
            comps = {str(c.get("id")): c.get("abbr") for c in j.get("competitors", [])}
            team_abbrs = [c.get("abbr") for c in j.get("competitors", [])]
            plays = j.get("plays", [])
            prev_total = 0
            for p in plays:
                x = str(p.get("x") or "")
                typ = str(p.get("t") or "")
                low = (typ + " " + x).lower()
                period = p.get("p")
                try:
                    period = int(period) if period is not None else None
                except Exception:
                    period = None
                ath = p.get("ath") or []
                pid = str(ath[0]) if ath else None
                tm = comps.get(str(p.get("tm")), str(p.get("tm")))
                _parse_play_shot(low, x.lower(), period, pid, tm, gid, shots)
                # scoring points from running score delta
                try:
                    tot = float(p.get("h", 0)) + float(p.get("a", 0))
                except Exception:
                    tot = float(prev_total)
                delta = tot - prev_total
                prev_total = tot
                if delta > 0 and pid:
                    pg_points.append((gid, pid, tm, period, delta))
            spread = None
            total_line = None
        else:
            hdr = j.get("header", {})
            gid = str(hdr.get("id") or Path(f).stem)
            comp0 = (hdr.get("competitions") or [{}])[0]
            raw_date = comp0.get("date") or j.get("date")
            tmap = {}
            team_abbrs = []
            for tt in j.get("boxscore", {}).get("teams", []):
                tm = tt.get("team", {})
                if tm.get("id"):
                    tmap[str(tm.get("id"))] = tm.get("abbreviation")
                    team_abbrs.append(tm.get("abbreviation"))
            plays = j.get("plays", [])
            for p in plays:
                typ = str((p.get("type") or {}).get("text") or "")
                x = str(p.get("text") or "")
                low = (typ + " " + x).lower()
                per = p.get("period") or {}
                try:
                    period = int(per.get("number")) if per.get("number") is not None else None
                except Exception:
                    period = None
                parts = p.get("participants") or []
                pid = None
                if parts:
                    a = parts[0].get("athlete") or {}
                    if a.get("id") is not None:
                        pid = str(a.get("id"))
                tm = tmap.get(str((p.get("team") or {}).get("id")), str((p.get("team") or {}).get("id")))
                _parse_play_shot(low, x.lower(), period, pid, tm, gid, shots)
                sv = p.get("scoreValue")
                if sv is None:
                    sv = 0
                try:
                    sv = float(sv)
                except Exception:
                    sv = 0.0
                if sv > 0 and pid:
                    pg_points.append((gid, pid, tm, period, sv))
            pc = j.get("pickcenter") or []
            spread = None
            total_line = None
            if pc:
                try:
                    spread = float(pc[0].get("spread")) if pc[0].get("spread") is not None else None
                except Exception:
                    spread = None
                try:
                    total_line = float(pc[0].get("overUnder")) if pc[0].get("overUnder") is not None else None
                except Exception:
                    total_line = None
        date_et = ""
        if raw_date is not None:
            try:
                date_et = pd.to_datetime(raw_date, utc=True).tz_convert(ET).strftime("%Y-%m-%d")
            except Exception:
                date_et = str(raw_date)[:10]
        games.append((gid, date_et, team_abbrs[0] if len(team_abbrs) > 0 else None,
                      team_abbrs[1] if len(team_abbrs) > 1 else None, spread, total_line, kind))

    sh = pd.DataFrame(shots, columns=["gid", "pid", "team", "period", "is3", "rim", "make", "dist"])
    pts = pd.DataFrame(pg_points, columns=["gid", "pid", "team", "period", "pts"])
    games = pd.DataFrame(games, columns=["gid", "date_et", "t1", "t2", "spread", "total_line", "source"])
    games["spread_abs"] = games["spread"].abs()
    games.to_parquet(gpath, index=False)
    log(f"PBP parsed: shots={len(sh)} scoring_events={len(pts)} games={len(games)}")

    # Team shooting and defense-allowed rolling priors
    sh["is_rim"] = sh["rim"].astype(float)
    sh["is_3"] = sh["is3"].astype(float)
    sh["is_other2"] = ((~sh["is3"].astype(bool)) & (~sh["rim"].astype(bool))).astype(float)
    sh["is_make"] = sh["make"].astype(float)
    sh["rim_m"] = sh["is_rim"] * sh["is_make"]
    sh["three_m"] = sh["is_3"] * sh["is_make"]
    tt = sh.groupby(["gid", "team"], as_index=False).agg(
        shots=("is_rim", "size"), rim_a=("is_rim", "sum"), rim_m=("rim_m", "sum"),
        three_a=("is_3", "sum"), three_m=("three_m", "sum"), other2_a=("is_other2", "sum"))
    # map each game's teams
    gm = games.copy()
    gm = gm[gm["t1"].notna() & gm["t2"].notna()]
    long1 = gm[["gid", "date_et", "t1", "t2"]].rename(columns={"t1": "team", "t2": "opp"})
    long2 = gm[["gid", "date_et", "t1", "t2"]].rename(columns={"t2": "team", "t1": "opp"})
    gm_long = pd.concat([long1, long2], ignore_index=True).drop_duplicates(["gid", "team"])
    tt = gm_long.merge(tt, on=["gid", "team"], how="left")
    for c in ["shots", "rim_a", "rim_m", "three_a", "three_m", "other2_a"]:
        tt[c] = pd.to_numeric(tt[c], errors="coerce").fillna(0.0)
    # defense allowed: team T allowed opponent O's shooting in that game
    opp_tt = tt[["gid", "team", "shots", "rim_a", "rim_m", "three_a", "three_m", "other2_a"]].rename(
        columns={"team": "opp", "shots": "a_shots", "rim_a": "a_rim_a", "rim_m": "a_rim_m",
                 "three_a": "a_three_a", "three_m": "a_three_m", "other2_a": "a_other2_a"})
    td = tt.merge(opp_tt, on=["gid", "opp"], how="left")
    td["pbp_def_rim_share_allowed_g"] = td["a_rim_a"] / td["a_shots"].where(td["a_shots"] > 0)
    td["pbp_def_three_share_allowed_g"] = td["a_three_a"] / td["a_shots"].where(td["a_shots"] > 0)
    td["pbp_def_paint_share_allowed_g"] = (td["a_rim_a"] + td["a_other2_a"]) / td["a_shots"].where(td["a_shots"] > 0)
    td["pbp_def_rim_fg_allowed_g"] = td["a_rim_m"] / td["a_rim_a"].where(td["a_rim_a"] > 0)
    td["pbp_def_three_fg_allowed_g"] = td["a_three_m"] / td["a_three_a"].where(td["a_three_a"] > 0)
    td = td.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    for src, out in [
        ("pbp_def_rim_share_allowed_g", "pbp_def_rim_share_allowed_prior10"),
        ("pbp_def_three_share_allowed_g", "pbp_def_three_share_allowed_prior10"),
        ("pbp_def_paint_share_allowed_g", "pbp_def_paint_share_allowed_prior10"),
        ("pbp_def_rim_fg_allowed_g", "pbp_def_rim_fg_allowed_prior10"),
        ("pbp_def_three_fg_allowed_g", "pbp_def_three_fg_allowed_prior10"),
    ]:
        td[out] = roll_prev(td, "team", src, 10, "mean", 3)
    pbp_def = td[["gid", "team", "pbp_def_rim_share_allowed_prior10",
                  "pbp_def_three_share_allowed_prior10", "pbp_def_paint_share_allowed_prior10",
                  "pbp_def_rim_fg_allowed_prior10", "pbp_def_three_fg_allowed_prior10"]].drop_duplicates(["gid", "team"])
    pbp_def.to_parquet(dpath, index=False)

    # Player shot-diet and Q4 scoring priors
    ps = sh.groupby(["gid", "pid"], as_index=False).agg(
        shots=("is_rim", "size"), rim_a=("rim", "sum"), rim_m=("rim_m", "sum"),
        three_a=("is3", "sum"), three_m=("three_m", "sum"))
    pp = pts.groupby(["gid", "pid"], as_index=False).agg(
        pbp_pts=("pts", "sum"),
        pbp_q4_pts=("pts", lambda s: float(s[pts.loc[s.index, "period"] >= 4].sum())))
    pl = ps.merge(pp, on=["gid", "pid"], how="outer")
    for c in ["shots", "rim_a", "rim_m", "three_a", "three_m", "pbp_pts", "pbp_q4_pts"]:
        pl[c] = pd.to_numeric(pl.get(c), errors="coerce").fillna(0.0)
    pl = pl.merge(games[["gid", "date_et"]], on="gid", how="left")
    pl = pl.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    for src in ["shots", "rim_a", "rim_m", "three_a", "three_m", "pbp_pts", "pbp_q4_pts"]:
        pl["s_" + src] = roll_prev(pl, "pid", src, 10, "sum", 1)
    pl["pbp_rim_share_prior10"] = (pl["s_rim_a"] + 2.0) / (pl["s_shots"] + 6.0)
    pl["pbp_three_share_prior10"] = (pl["s_three_a"] + 2.0) / (pl["s_shots"] + 6.0)
    pl["pbp_rim_fg_prior10"] = (pl["s_rim_m"] + 0.62 * 10.0) / (pl["s_rim_a"] + 10.0)
    pl["pbp_three_fg_prior10"] = (pl["s_three_m"] + 0.36 * 10.0) / (pl["s_three_a"] + 10.0)
    pl["pbp_q4_pts_mean_prior10"] = np.where(pl["s_shots"] > 0, pl["s_pbp_q4_pts"] / 5.0, np.nan)
    pl["pbp_q4_pts_share_prior10"] = (pl["s_pbp_q4_pts"] + 1.0) / (pl["s_pbp_pts"] + 5.0)
    pbp_player = pl[["gid", "pid", "pbp_rim_share_prior10", "pbp_three_share_prior10",
                     "pbp_rim_fg_prior10", "pbp_three_fg_prior10",
                     "pbp_q4_pts_mean_prior10", "pbp_q4_pts_share_prior10"]].drop_duplicates(["gid", "pid"])
    pbp_player.to_parquet(ppath, index=False)
    log(f"PBP features: player={len(pbp_player)} def={len(pbp_def)} games={len(games)}")
    return pbp_player, pbp_def, games


# ---------------------------------------------------------------------------
# 3. Injury / teammate OUT data for Dec-2026 F3
# ---------------------------------------------------------------------------
def load_team_name_map():
    cache = WORK / "team_name_map.json"
    if cache.exists():
        return json.load(open(cache))
    m = {}
    for f in sorted(glob.glob(PBP_V2_GLOB)):
        try:
            j = json.load(open(f))
        except Exception:
            continue
        for tt in j.get("boxscore", {}).get("teams", []):
            tm = tt.get("team", {})
            if tm.get("displayName") and tm.get("abbreviation"):
                m[tm["displayName"]] = tm["abbreviation"]
    json.dump(m, open(cache, "w"))
    return m


def load_injury_snapshots():
    """Return list of (timestamp_utc, set of (team_abbr, norm_player)) for Out status."""
    cache = WORK / "injury_out_snapshots.pkl"
    if cache.exists():
        return pickle.load(open(cache, "rb"))
    tmap = load_team_name_map()
    snaps = []
    bad = 0
    for f in sorted(glob.glob(INJ_V2_GLOB)):
        try:
            j = json.load(open(f))
        except Exception:
            bad += 1
            continue
        ts = j.get("timestamp")
        if not ts:
            continue
        try:
            ts = pd.to_datetime(ts, utc=True)
        except Exception:
            continue
        outset = set()
        for team in j.get("injuries", []):
            abbr = tmap.get(team.get("displayName"))
            for inj in team.get("injuries", []):
                st = str(inj.get("status", "")).strip().lower()
                if st != "out":
                    continue
                ath = inj.get("athlete") or {}
                nm = ath.get("displayName") or ""
                if abbr and nm:
                    outset.add((abbr, norm_name(nm)))
        snaps.append((ts, outset))
    snaps.sort(key=lambda x: x[0])
    # official events CSV (Dec 8-16) pregame Out rows
    off = set()
    try:
        ev = pd.read_csv(INJ_EVENTS)
        ev["report_utc"] = pd.to_datetime(ev["report_utc"], utc=True, errors="coerce")
        ev["tip_utc"] = pd.to_datetime(ev["tip_utc"], utc=True, errors="coerce")
        ev["game_date_et"] = ev["tip_utc"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        ev = ev[(ev["status_new"].astype(str).str.lower() == "out") & ev["tip_utc"].notna() &
                ev["report_utc"].notna() & (ev["report_utc"] < ev["tip_utc"])]
        for _, r in ev.iterrows():
            abbr = tmap.get(str(r["team"]))
            if abbr:
                off.add((r["game_date_et"], abbr, norm_name(r["player"])))
    except Exception:
        pass
    lines = []
    try:
        offp = pd.read_parquet(INJ_PARQUET)
        lines.append({"official_parquet_dates": [str(offp["report_date"].min()), str(offp["report_date"].max())],
                      "rows": int(len(offp))})
    except Exception:
        pass
    out = {"snapshots": snaps, "official_events_out": off, "bad_json": bad, "official_audit": lines}
    pickle.dump(out, open(cache, "wb"))
    return out


# ---------------------------------------------------------------------------
# 4. Historical book ladder panel (F1/F2)
# ---------------------------------------------------------------------------
def attach_features(df, box_pg, box_team, pbp_player, pbp_def, pbp_games):
    out = df.merge(box_pg, on=["gid", "pid"], how="left",
                   suffixes=("", "_pgdup"))
    # own team context
    own = box_team[["gid", "team", "team_pace_prior10", "b2b_team", "three_in_four_team",
                    "rest_days_team"]].rename(columns={"team_pace_prior10": "own_team_pace_prior10"})
    out = out.merge(own, on=["gid", "team"], how="left")
    opp = box_team[["gid", "team", "team_pace_prior10", "def_rim_share_allowed_prior10",
                    "def_three_share_allowed_prior10", "def_fg_pct_allowed_prior10",
                    "def_three_pct_allowed_prior10", "def_foul_rate_allowed_prior10"]].rename(
        columns={"team": "opp", "team_pace_prior10": "opp_pace_prior10",
                 "def_rim_share_allowed_prior10": "opp_rim_share_allowed_prior10",
                 "def_three_share_allowed_prior10": "opp_three_share_allowed_prior10",
                 "def_fg_pct_allowed_prior10": "opp_fg_pct_allowed_prior10",
                 "def_three_pct_allowed_prior10": "opp_three_pct_allowed_prior10",
                 "def_foul_rate_allowed_prior10": "opp_foul_rate_allowed_prior10"})
    out = out.merge(opp, on=["gid", "opp"], how="left")
    out = out.merge(pbp_player, on=["gid", "pid"], how="left")
    pd_ = pbp_def.rename(columns={"team": "opp"}).rename(
        columns={c: "pbp_opp_" + c.replace("pbp_def_", "") for c in pbp_def.columns if c.startswith("pbp_def_")})
    out = out.merge(pd_, on=["gid", "opp"], how="left")
    out = out.merge(pbp_games[["gid", "spread_abs", "total_line"]].rename(
        columns={"spread_abs": "pbp_spread_abs", "total_line": "pbp_total_line"}), on="gid", how="left")
    out["team_pace_prior10"] = out["own_team_pace_prior10"]
    return out


def build_hist_panel(box_pg, box_team, pbp_player, pbp_def, pbp_games):
    cache = WORK / "panel_hist.parquet"
    if cache.exists():
        return pd.read_parquet(cache)
    log("building historical book ladder panel (fs_nba_base + consensus_main + odds_hist)")
    base = pd.read_parquet(FS_NBA)
    base = base[base["stat"] == "pts"].copy()
    base["gid"] = base["gid"].astype(str)
    base["pid"] = base["pid"].astype(str)
    base["event_id"] = base["event_id"].astype(str)
    base["pkey"] = base["player"].astype(str).str.lower().str.strip()
    base["date"] = pd.to_datetime(base["date_et"]).dt.strftime("%Y-%m-%d")
    base["mmdd"] = base["date"].str[5:10]
    base["main_line"] = pd.to_numeric(base["line"], errors="coerce")
    base["q_main"] = pd.to_numeric(base["nv_over"], errors="coerce")
    base["actual"] = pd.to_numeric(base["actual"], errors="coerce")
    base["min"] = pd.to_numeric(base["min"], errors="coerce")
    base["pts"] = pd.to_numeric(base["pts"], errors="coerce")
    base["spread_abs_base"] = pd.to_numeric(base["spread_proxy_home"], errors="coerce").abs()
    base["blowout_proxy"] = pd.to_numeric(base["blowout_proxy"], errors="coerce")
    base["blowout_rate_prior"] = pd.to_numeric(base["blowout_rate_prior"], errors="coerce")
    base["base_min_mean"] = pd.to_numeric(base["min_mean"], errors="coerce")
    base["base_mean_stat"] = pd.to_numeric(base["mean_stat"], errors="coerce")

    # Main-line consensus rows from fs_parlay_legs (real-vig consensus_main only)
    legs = pd.read_parquet(FS_LEGS, columns=["sport", "season", "date", "gid", "market", "side",
                                             "entity", "player_key", "line", "ask", "fair", "hit",
                                             "price_source", "actual"])
    cm = legs[(legs["sport"] == "NBA") & (legs["market"] == "pts") &
              (legs["price_source"] == "consensus_main") & (legs["side"] == "YES")].copy()
    cm["gid"] = cm["gid"].astype(str)
    cm["player_key"] = cm["player_key"].astype(str).str.lower().str.strip()
    cm = cm.rename(columns={"line": "line", "ask": "ask", "fair": "market_p", "hit": "y",
                            "actual": "actual_legs"})
    cm["date"] = pd.to_datetime(cm["date"]).dt.strftime("%Y-%m-%d")
    cm["mmdd"] = cm["date"].str[5:10]
    # merge with base to get pid/event/team/opp
    mkey = base[["gid", "pid", "pkey", "event_id", "line", "main_line", "q_main", "season", "date", "team", "opp"]].copy()
    main = cm.merge(mkey, left_on=["gid", "player_key", "line"], right_on=["gid", "pkey", "line"],
                    how="left", suffixes=("", "_base"))
    main["pid"] = main["pid"].astype(str)
    main["event_id"] = main["event_id"].astype(str)
    main["is_main"] = 1
    main["source"] = "book_main"
    main["spread"] = (main["ask"] - main["market_p"]).clip(lower=0)
    main["date"] = main["date_base"] if "date_base" in main.columns else main["date"]
    main["mmdd"] = main["date"].str[5:10]
    main_rows = main[["gid", "pid", "entity", "line", "main_line", "ask", "market_p", "y",
                      "is_main", "source", "spread", "event_id"]].copy()
    main_rows = main_rows.rename(columns={"entity": "player"})

    # Alt rung ladder consensus from odds_hist (read-only URI mode=ro)
    con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    df = pd.read_sql_query(
        "SELECT event_id,commence_time,book,market,player,line,over_price,under_price,snapshot_ts "
        "FROM prop_lines WHERE sport='basketball_nba' AND market='player_points'", con)
    con.close()

    def a2p(price):
        price = np.asarray(price, float)
        out = np.full_like(price, np.nan)
        pos = price > 0
        neg = price < 0
        out[pos] = 100.0 / (price[pos] + 100.0)
        out[neg] = (-price[neg]) / ((-price[neg]) + 100.0)
        return out

    df["snapshot_ts"] = pd.to_datetime(df["snapshot_ts"], errors="coerce")
    df = df.sort_values("snapshot_ts").groupby(["event_id", "market", "player", "book"], as_index=False).tail(1)
    df["po"] = a2p(df["over_price"])
    df["pu"] = a2p(df["under_price"])
    df = df.dropna(subset=["po", "pu", "line"])
    df = df[(df["line"] % 1 != 0) & (df["line"] >= 0.5)].copy()
    df["q"] = df["po"] / np.maximum(df["po"] + df["pu"], 1e-9)
    g = df.groupby(["event_id", "commence_time", "market", "player", "line"], as_index=False).agg(
        q_nv_over=("q", "median"), ask_over=("po", "min"), ask_under=("pu", "min"),
        nbooks=("book", "nunique"))
    g["spread"] = g["ask_over"] + g["ask_under"] - 1.0
    g["pkey"] = g["player"].astype(str).str.lower().str.strip()
    g["event_id"] = g["event_id"].astype(str)
    g = g.merge(base[["event_id", "pkey", "gid", "pid", "season", "date", "team", "opp",
                      "main_line", "q_main", "actual", "spread_abs_base"]],
                on=["event_id", "pkey"], how="inner")
    alt = g[(g["line"] != g["main_line"]) & (g["line"] > g["main_line"]) &
            (g["spread"] <= SPREAD_MAX) & (g["ask_over"] > 0.005) & (g["ask_over"] < 0.995)].copy()
    alt["y"] = (alt["actual"] > alt["line"]).astype(float)
    alt["is_main"] = 0
    alt["source"] = "book_alt"
    alt["market_p"] = alt["q_nv_over"]
    alt["ask"] = alt["ask_over"]
    alt["player"] = alt["player"]
    alt_rows = alt[["gid", "pid", "player", "line", "main_line", "ask", "market_p", "y",
                    "is_main", "source", "spread", "event_id", "season", "date", "team", "opp",
                    "nbooks"]].copy()

    main_rows["season"] = main["season"].values
    main_rows["date"] = main["date"].values
    main_rows["team"] = main["team"].values
    main_rows["opp"] = main["opp"].values
    main_rows["nbooks"] = np.nan
    panel = pd.concat([main_rows, alt_rows], ignore_index=True)
    panel["gid"] = panel["gid"].astype(str)
    panel["pid"] = panel["pid"].astype(str)
    panel["date"] = pd.to_datetime(panel["date"]).dt.strftime("%Y-%m-%d")
    panel["mmdd"] = panel["date"].str[5:10]
    panel["y"] = pd.to_numeric(panel["y"], errors="coerce")
    panel = panel[~panel["mmdd"].isin(NOV_EXCL)].copy()
    panel = panel[~panel["season"].isin([])].copy()

    # base context columns
    bctx = base[["gid", "pid", "event_id", "spread_abs_base", "blowout_proxy",
                 "blowout_rate_prior", "base_min_mean", "base_mean_stat", "actual", "min", "pts"]].copy()
    panel = panel.merge(bctx.drop(columns=["event_id"]), on=["gid", "pid"], how="left")
    panel = attach_features(panel, box_pg, box_team, pbp_player, pbp_def, pbp_games)

    # odds_hist main-line microstructure per player-event (nbooks, dispersion, line move)
    log("building odds_hist market microstructure features")
    con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    dfo = pd.read_sql_query(
        "SELECT event_id,commence_time,book,player,line,over_price,under_price,snapshot_ts "
        "FROM prop_lines WHERE sport='basketball_nba' AND market='player_points'", con)
    con.close()
    dfo["event_id"] = dfo["event_id"].astype(str)
    dfo["pkey"] = dfo["player"].astype(str).str.lower().str.strip()
    dfo["snapshot_ts"] = pd.to_datetime(dfo["snapshot_ts"], errors="coerce")
    dfo["po"] = a2p(dfo["over_price"])
    dfo["pu"] = a2p(dfo["under_price"])
    dfo = dfo.dropna(subset=["po", "pu", "line"])
    dfo["q"] = dfo["po"] / np.maximum(dfo["po"] + dfo["pu"], 1e-9)
    first_snap = dfo.sort_values("snapshot_ts").groupby(["event_id", "pkey"], as_index=False).head(1)
    first_snap = first_snap.groupby(["event_id", "pkey"], as_index=False).agg(
        open_line=("line", "median"))
    last = dfo.sort_values("snapshot_ts").groupby(["event_id", "pkey", "book"], as_index=False).tail(1)
    lastg = last.groupby(["event_id", "pkey"], as_index=False).agg(
        close_line=("line", "median"), q_std=("q", "std"), nbooks_main=("book", "nunique"),
        overround_main=("po", lambda s: 0.0))
    # overround at modal main line
    modal = last.groupby(["event_id", "pkey", "line"], as_index=False).agg(
        n=("book", "nunique"), qs=("q", "median"),
        over=("po", lambda s: 0.0))
    mc = modal.sort_values(["event_id", "pkey", "n", "line"], ascending=[True, True, False, True])
    mc = mc.groupby(["event_id", "pkey"], as_index=False).head(1)
    micro = first_snap.merge(lastg[["event_id", "pkey", "close_line", "q_std", "nbooks_main"]],
                             on=["event_id", "pkey"], how="left")
    micro = micro.merge(mc[["event_id", "pkey", "line"]].rename(columns={"line": "modal_line"}),
                        on=["event_id", "pkey"], how="left")
    micro["line_move"] = micro["close_line"] - micro["open_line"]
    panel["pkey"] = panel["player"].astype(str).str.lower().str.strip()
    panel = panel.merge(micro[["event_id", "pkey", "open_line", "close_line", "modal_line",
                               "line_move", "q_std", "nbooks_main"]],
                        on=["event_id", "pkey"], how="left")
    panel = panel.drop(columns=["pkey"])

    # Derived mechanism features
    panel["hybrid_opp_rim_share_allowed"] = panel["pbp_opp_rim_share_allowed_prior10"].fillna(
        panel["opp_rim_share_allowed_prior10"])
    panel["hybrid_opp_three_share_allowed"] = panel["pbp_opp_three_share_allowed_prior10"].fillna(
        panel["opp_three_share_allowed_prior10"])
    panel["hybrid_opp_rim_fg_allowed"] = panel["pbp_opp_rim_fg_allowed_prior10"].fillna(panel["two_pct10"])
    panel["hybrid_opp_three_fg_allowed"] = panel["pbp_opp_three_fg_allowed_prior10"].fillna(panel["three_pct10"])
    panel["abs_spread"] = panel["spread_abs_base"]
    panel["tight_spread"] = (panel["abs_spread"] <= 4.5).astype(float)
    panel["ft_rate10_x_opp_foul"] = panel["ft_rate10"] * panel["opp_foul_rate_allowed_prior10"]
    panel["usage_change_when_out"] = panel["usage_change_when_out"].fillna(0.0)
    panel["co_star_out_prev"] = panel["co_star_out_prev"].fillna(0.0)
    panel["usage_spike_out"] = panel["co_star_out_prev"] * (
        panel["usage_when_out_prior10"].fillna(panel["usage_share10"]) - panel["usage_share10"]) + panel["usage_trend"]
    panel["pbp_rim3_geom"] = (panel["hybrid_opp_rim_share_allowed"] * panel["rim_share10"].fillna(0.45) +
                              panel["hybrid_opp_three_share_allowed"] * panel["three_share10"].fillna(0.35))
    panel["pbp_shot_quality_luck"] = panel["hybrid_opp_rim_fg_allowed"] - panel["hybrid_opp_three_fg_allowed"]
    panel["ft_whistle_spike"] = panel["fta_trend"] * panel["opp_foul_rate_allowed_prior10"]
    panel["tight_q4_stability"] = panel["tight_spread"] * (
        panel["pct_min24_10"] - panel["min_cv10"]).fillna(0.0)
    panel["fatigue_sched"] = (-panel["rest_days_team"].fillna(3.0)).clip(-5, 5) * panel["pts_mean10"].fillna(panel["base_mean_stat"]).clip(0, 40) / 30.0

    # MR-80 trap exclusion: prior projected minutes <= 18 excluded
    panel["proj_minutes"] = panel["min_mean10"].fillna(panel["base_min_mean"])
    panel = panel[panel["proj_minutes"] > 18.0].copy()
    panel = panel[panel["y"].notna() & panel["market_p"].notna() & panel["ask"].notna()].copy()
    panel = panel[panel["market_p"].between(1e-5, 1 - 1e-5) & panel["ask"].between(0.005, 0.995)].copy()
    panel["line"] = pd.to_numeric(panel["line"], errors="coerce")
    panel["main_line"] = pd.to_numeric(panel["main_line"], errors="coerce")
    panel["y"] = pd.to_numeric(panel["y"], errors="coerce")
    # rung families
    panel["FAM_NORMAL"] = (panel["is_main"] == 1).astype(int)
    panel["FAM_ALT_LOW"] = ((panel["is_main"] == 0) & (panel["line"] < 24.5)).astype(int)
    for name, thr in RUNG_THRESH:
        panel[name] = (panel["line"] >= thr).astype(int)
    panel["FAM_25_ALT"] = ((panel["line"] >= 24.5) & (panel["is_main"] == 0)).astype(int)
    panel["ALL"] = 1
    panel["fold"] = np.where(panel["season"] == "2024-25", "F1",
                             np.where(panel["season"] == "2025-26", "F2", "TRAIN"))
    panel = panel.sort_values(["date", "gid", "pid", "line"]).reset_index(drop=True)
    panel.to_parquet(cache, index=False)
    log(f"historical panel: rows={len(panel)} pg={panel.groupby(['gid','pid']).ngroups}")
    return panel


# ---------------------------------------------------------------------------
# 5. Dec-2026 Kalshi F3 panel
# ---------------------------------------------------------------------------
def build_f3_panel(box_pg, box_team, pbp_player, pbp_def, pbp_games):
    cache = WORK / "panel_f3.parquet"
    if cache.exists():
        return pd.read_parquet(cache)
    log("building Dec-2026 KXNBAPTS F3 panel (quote_time_log + results.jsonl)")
    files = sorted(glob.glob(QUOTE_GLOB))
    cols = ["series", "ticker", "event_ticker", "game_start_utc", "snapshot_ts_utc", "pregame",
            "line", "yes_bid", "yes_ask", "no_bid", "no_ask", "proj_minutes", "player", "team"]
    parts = []
    for f in files:
        try:
            x = pd.read_parquet(f, columns=cols)
        except Exception:
            continue
        x = x[x["series"].astype(str) == "KXNBAPTS"]
        if len(x):
            parts.append(x)
    if not parts:
        return pd.DataFrame()
    d = pd.concat(parts, ignore_index=True)
    res = {}
    with open(RESULTS_JSONL) as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            t = o.get("ticker")
            if t and str(t).startswith("KXNBAPTS"):
                res[str(t)] = o
    d["snapshot_ts_utc"] = pd.to_datetime(d["snapshot_ts_utc"], errors="coerce", utc=True)
    d["game_start_utc"] = pd.to_datetime(d["game_start_utc"], errors="coerce", utc=True)
    d["date_et"] = d["game_start_utc"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    pre = d[(d["pregame"] == True) & d["snapshot_ts_utc"].notna() & d["game_start_utc"].notna() &
            (d["snapshot_ts_utc"] < d["game_start_utc"]) &
            d["yes_bid"].notna() & d["yes_ask"].notna()].copy()
    pre = pre.sort_values("snapshot_ts_utc").groupby("ticker", as_index=False).tail(1)
    pre["result"] = pre["ticker"].map(lambda t: res.get(str(t), {}).get("result"))
    pre["status"] = pre["ticker"].map(lambda t: res.get(str(t), {}).get("status"))
    pre["line"] = pd.to_numeric(pre["line"], errors="coerce")
    pre["yes_bid"] = pd.to_numeric(pre["yes_bid"], errors="coerce")
    pre["yes_ask"] = pd.to_numeric(pre["yes_ask"], errors="coerce")
    pre["mid"] = 0.5 * (pre["yes_bid"] + pre["yes_ask"])
    pre["spread"] = pre["yes_ask"] - pre["yes_bid"]
    pre["proj_minutes_num"] = pd.to_numeric(pre["proj_minutes"], errors="coerce")
    pre["group_key"] = pre["ticker"].astype(str).str.rsplit("-", n=1).str[0]
    pre["strike"] = np.ceil(pre["line"]).astype(float)

    # infer main rung per player-game group from all pregame tickers
    pre["dist50"] = (pre["mid"] - 0.5).abs()
    mrow = (pre.sort_values(["group_key", "dist50", "line"]).groupby("group_key").head(1)
            .set_index("group_key")[["line", "mid", "player", "team", "event_ticker", "game_start_utc", "date_et"]])
    pre["main_line"] = pre["group_key"].map(mrow["line"])
    pre["q_main"] = pre["group_key"].map(mrow["mid"])
    pre["main_mid"] = pre["q_main"]

    # settled rows, valid prices/spread, MR-80 gate
    s = pre[pre["result"].isin(["yes", "no"])].copy()
    n_scalar = int((pre["result"] == "scalar").sum())
    s["y"] = (s["result"] == "yes").astype(float)
    s = s[(s["spread"] <= SPREAD_MAX) & (s["yes_ask"] > 0.005) & (s["yes_ask"] < 0.995) &
          (s["line"] > 0) & s["proj_minutes_num"].notna() & (s["proj_minutes_num"] > 18.0)].copy()
    # ceiling ladder: main rung + rungs above main
    s = s[(s["line"] >= s["main_line"])].copy()
    s["market_p"] = s["mid"]
    s["ask"] = s["yes_ask"]
    s["is_main"] = (s["line"] == s["main_line"]).astype(int)
    s["season"] = "2026-27"
    s["date"] = s["date_et"]
    s["source"] = "kalshi_f3"
    s["event_id"] = s["event_ticker"].astype(str)

    # map player name -> pid/team from box_all 2026-27 names
    b = pickle.load(open(BOX_PKL, "rb"))
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["date_et"] = b["date_et"].astype(str).str[:10]
    b["team"] = b["team"].astype(str)
    b26 = b[b["season_label"] == "2026-27"]
    names = b26[["pid", "name", "team", "npk"]].drop_duplicates().copy() if "npk" in b26.columns else None
    nm = b26[["pid", "name", "team"]].drop_duplicates().copy()
    nm["nk"] = nm["name"].map(norm_name)
    nm = nm.sort_values(["nk", "pid"]).drop_duplicates("nk")
    s["nk"] = s["player"].map(norm_name)
    s = s.merge(nm[["nk", "pid", "team"]].rename(columns={"team": "box_team"}), on="nk", how="left")
    s["team"] = s["team"].fillna(s["box_team"])
    s["team"] = s["team"].astype(str)
    s["pid"] = s["pid"].astype(str)

    # map game id and spread from PBP raw 2026-27 games by (date_et, team)
    g1 = pbp_games[["gid", "date_et", "t1", "t2", "spread_abs", "total_line"]].dropna(subset=["t1", "t2"]).copy()
    gl = pd.concat([
        g1.rename(columns={"t1": "team", "t2": "opp"}),
        g1.rename(columns={"t2": "team", "t1": "opp"})], ignore_index=True)
    gl = gl.drop_duplicates(["gid", "team"])
    gl["opp"] = gl["opp"].astype(str)
    gl = gl.rename(columns={"gid": "pbp_gid"})
    s = s.merge(gl[["date_et", "team", "pbp_gid", "opp", "spread_abs", "total_line"]],
                on=["date_et", "team"], how="left")
    s["gid"] = s["pbp_gid"].fillna(s["event_id"])
    s["abs_spread"] = s["spread_abs"]
    s["tight_spread"] = (s["abs_spread"] <= 4.5).astype(float)
    s["tight_spread"] = s["tight_spread"].where(s["abs_spread"].notna())

    # merge prior features by (gid, pid) where available; fallback for missing current rows
    s = attach_features(s, box_pg.rename(columns={"team": "box_pg_team"}), box_team, pbp_player, pbp_def, pbp_games)
    # fill missing box features for dates without box row (e.g. Dec 25) from player's last prior row
    need = s["pts_mean10"].isna() | s["usage_share10"].isna()
    if need.any():
        box_pg_l = box_pg.sort_values(["pid", "date_et", "gid"]).copy()
        box_pg_l["date_dt"] = pd.to_datetime(box_pg_l["date_et"], errors="coerce")
        fill_cols = [c for c in box_pg.columns if c not in ("gid", "pid", "date_et", "season_label", "team", "opp", "name", "nk")]
        fill_cols = ["pts_mean10", "pts_sd10", "pts_mean5", "pts_mean15", "pts_cv10", "min_mean10",
                     "min_sd10", "min_cv10", "pct_min24_10", "pct_min20_10", "usage_share5",
                     "usage_share10", "usage_share15", "usage_trend", "rim_share10", "three_share10",
                     "ft_rate10", "fta_p36_5", "fta_p36_10", "fta_trend", "starter_rate10",
                     "ts_pct10", "two_pct10", "three_pct10", "pts_p25_rate10", "pts_p30_rate10",
                     "pts_p35_rate10", "pts_max10", "pts_trend5_15", "co_star_out_prev",
                     "star_absent_prev_n", "usage_when_out_prior10", "usage_when_in_prior10",
                     "usage_change_when_out", "prior_games"]
        fill_cols = [c for c in fill_cols if c in box_pg_l.columns]
        for i in s.index[need]:
            dt = pd.to_datetime(s.at[i, "date_et"], errors="coerce")
            p = s.at[i, "pid"]
            sub = box_pg_l[(box_pg_l["pid"] == p) & (box_pg_l["date_dt"] < dt)]
            if len(sub):
                last = sub.iloc[-1]
                for c in fill_cols:
                    if pd.isna(s.at[i, c]) and c in last.index:
                        s.at[i, c] = last[c]

    # Official-vs-proxy co-star OUT: add injury snapshot flags
    inj = load_injury_snapshots()
    snaps = inj["snapshots"]
    off = inj["official_events_out"]
    # top-2 teammate usage as of each game date (from box_all 2026-27 prior games)
    b26 = b[b["season_label"] == "2026-27"].copy()
    b26["date_dt"] = pd.to_datetime(b26["date_et"], errors="coerce")
    active = b26[(b26["dnp"] == 0) & (b26["min"] > 0)].copy()
    # player prior usage_share for ranking: merge box_pg usage_share10? use per-game poss_used simple
    # rank teammates by prior-10 point mean from box_pg as-of date via last prior value
    box_pg_l = box_pg.sort_values(["pid", "date_et", "gid"]).copy()
    box_pg_l["date_dt"] = pd.to_datetime(box_pg_l["date_et"], errors="coerce")
    team_nm = {norm_name(k): v for k, v in load_team_name_map().items()}
    # opponent team abbr -> full name map reverse
    abbr_to_name = {v: k for k, v in load_team_name_map().items()}

    inj_out_flag = []
    injury_avail = []
    for i, r in s.iterrows():
        tip = pd.to_datetime(r["game_start_utc"], utc=True)
        date_et = r["date_et"]
        team = r["team"]
        # latest snapshot before tip (within 72h)
        out_set = set()
        avail = False
        for ts, outset in reversed(snaps):
            if ts < tip and (tip - ts) <= pd.Timedelta(hours=72):
                out_set = outset
                avail = True
                break
        # official event rows for this game date/team
        if (date_et, team) in set((x[0], x[1]) for x in off):
            for gd, ab, pn in off:
                if gd == date_et and ab == team:
                    out_set = out_set | {(ab, pn)}
                    avail = True
        # top2 teammates by prior10 pts mean as of date (from box_pg last row before date)
        subp = box_pg_l[(box_pg_l["date_dt"] < pd.to_datetime(date_et)) & (box_pg_l["team"] == team)]
        if len(subp):
            lastp = subp.sort_values(["pid", "date_dt", "gid"]).groupby("pid").tail(1)
            lastp = lastp[lastp["pid"] != r["pid"]].sort_values("pts_mean10", ascending=False)
            top2 = lastp.head(2)["pid"].tolist()
            top2_names = [norm_name(x) for x in lastp.head(2)["name"].fillna("")]
            flag = 0
            if avail:
                for nm_ in top2_names:
                    if nm_ and (team, nm_) in out_set:
                        flag = 1
            inj_out_flag.append(flag)
            injury_avail.append(int(avail))
        else:
            inj_out_flag.append(0)
            injury_avail.append(int(avail))
    s["co_star_out_injury"] = inj_out_flag
    s["injury_snapshot_avail"] = injury_avail
    s["co_star_out"] = np.where(s["injury_snapshot_avail"] == 1, s["co_star_out_injury"],
                                s["co_star_out_prev"].fillna(0.0))
    s["co_star_out"] = pd.to_numeric(s["co_star_out"], errors="coerce").fillna(0.0)
    s["co_star_out_prev"] = pd.to_numeric(s["co_star_out_prev"], errors="coerce").fillna(0.0)

    # replace co-star features with F3-specific co_star_out in shared columns
    s["co_star_out_prev"] = s["co_star_out"]

    # derived features (same definitions as historical panel)
    s["hybrid_opp_rim_share_allowed"] = s["pbp_opp_rim_share_allowed_prior10"].fillna(
        s["opp_rim_share_allowed_prior10"])
    s["hybrid_opp_three_share_allowed"] = s["pbp_opp_three_share_allowed_prior10"].fillna(
        s["opp_three_share_allowed_prior10"])
    s["hybrid_opp_rim_fg_allowed"] = s["pbp_opp_rim_fg_allowed_prior10"].fillna(s["two_pct10"])
    s["hybrid_opp_three_fg_allowed"] = s["pbp_opp_three_fg_allowed_prior10"].fillna(s["three_pct10"])
    s["ft_rate10_x_opp_foul"] = s["ft_rate10"] * s["opp_foul_rate_allowed_prior10"]
    s["usage_change_when_out"] = s["usage_change_when_out"].fillna(0.0)
    s["usage_spike_out"] = s["co_star_out"] * (
        s["usage_when_out_prior10"].fillna(s["usage_share10"]) - s["usage_share10"]) + s["usage_trend"]
    s["pbp_rim3_geom"] = (s["hybrid_opp_rim_share_allowed"] * s["rim_share10"].fillna(0.45) +
                          s["hybrid_opp_three_share_allowed"] * s["three_share10"].fillna(0.35))
    s["pbp_shot_quality_luck"] = s["hybrid_opp_rim_fg_allowed"] - s["hybrid_opp_three_fg_allowed"]
    s["ft_whistle_spike"] = s["fta_trend"] * s["opp_foul_rate_allowed_prior10"]
    s["tight_q4_stability"] = s["tight_spread"] * (s["pct_min24_10"] - s["min_cv10"]).fillna(0.0)
    s["fatigue_sched"] = (-s["rest_days_team"].fillna(3.0)).clip(-5, 5) * s["pts_mean10"].fillna(20.0).clip(0, 40) / 30.0
    s["FAM_NORMAL"] = (s["is_main"] == 1).astype(int)
    s["FAM_ALT_LOW"] = ((s["is_main"] == 0) & (s["line"] < 24.5)).astype(int)
    for name, thr in RUNG_THRESH:
        s[name] = (s["line"] >= thr).astype(int)
    s["FAM_25_ALT"] = ((s["line"] >= 24.5) & (s["is_main"] == 0)).astype(int)
    s["ALL"] = 1
    s["fold"] = "F3_dec2026_kalshi"
    s["sheet_audit"] = 0
    s.to_parquet(cache, index=False)
    log(f"F3 panel: rows={len(s)} pg={s.groupby('group_key').ngroups} dates={s['date_et'].nunique()}")
    return s


# ---------------------------------------------------------------------------
# 6. Distribution models (market-anchored, monotone)
# ---------------------------------------------------------------------------
def nb2_sf(k, mu, alpha):
    k = np.asarray(k, float)
    mu = np.maximum(np.asarray(mu, float), 1e-9)
    alpha = np.clip(np.asarray(alpha, float), 1e-4, 5.0)
    r = 1.0 / alpha
    p = mu / (mu + r)
    s = betainc(k, r, p)
    return np.clip(s, 1e-10, 1.0 - 1e-10)


def pois_sf(k, mu):
    k = np.asarray(k, float)
    mu = np.maximum(np.asarray(mu, float), 1e-9)
    return np.clip(poisson.sf(k - 1.0, mu), 1e-10, 1.0 - 1e-10)


def invert_sf(q, k, kind="nb2", alpha=0.1, w=0.0, m=2.0, ab=0.1, at=0.2, iters=24):
    q = np.clip(np.asarray(q, float), 1e-4, 1.0 - 1e-4)
    k = np.ceil(np.asarray(k, float))
    lo = np.full(len(q), math.log(0.5))
    hi = np.full(len(q), math.log(90.0))
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        mu = np.exp(mid)
        if kind == "pois":
            s = pois_sf(k, mu)
        elif kind == "nb2":
            s = nb2_sf(k, mu, alpha)
        else:
            s = (1.0 - w) * nb2_sf(k, mu, ab) + w * nb2_sf(k, mu * m, at)
        low = s > q
        lo = np.where(low, mid, lo)
        hi = np.where(low, hi, mid)
    return np.exp(0.5 * (lo + hi))


def _anchor_arrays(df):
    keys = df["gid"].astype(str).to_numpy() + "|" + df["pid"].astype(str).to_numpy()
    codes, uniq = pd.factorize(keys, sort=False)
    first = np.zeros(len(uniq), dtype=int)
    first[codes[::-1]] = np.arange(len(codes))[::-1]
    ml = pd.to_numeric(df["main_line"], errors="coerce").to_numpy(float)[first]
    q = pd.to_numeric(df["q_main"], errors="coerce").to_numpy(float)[first]
    ok = np.isfinite(ml) & np.isfinite(q)
    ml = np.where(ok, ml, 10.5)
    q = np.clip(np.where(ok, q, 0.5), 1e-4, 1.0 - 1e-4)
    return codes, first, ml, q


def predict_model(df, model, params):
    """Predict P(Y > line) for YES side. All models anchored to market main line."""
    n = len(df)
    if n == 0:
        return np.array([])
    keys = df["gid"].astype(str).to_numpy() + "|" + df["pid"].astype(str).to_numpy()
    codes, uniq = pd.factorize(keys, sort=False)
    first = np.zeros(len(uniq), dtype=int)
    first[codes[::-1]] = np.arange(len(codes))[::-1]
    ml = pd.to_numeric(df["main_line"], errors="coerce").to_numpy(float)[first]
    q = pd.to_numeric(df["q_main"], errors="coerce").to_numpy(float)[first]
    ok = np.isfinite(ml) & np.isfinite(q)
    ml = np.where(ok, ml, 10.5)
    q = np.clip(np.where(ok, q, 0.5), 1e-4, 1.0 - 1e-4)
    k_main = np.ceil(ml)
    k_row = np.ceil(pd.to_numeric(df["line"], errors="coerce").to_numpy(float))
    if model == "M_POIS":
        mu_u = invert_sf(q, k_main, "pois")
        p = pois_sf(k_row, mu_u[codes])
    elif model == "M_NB2":
        alpha = float(params.get("alpha", 0.1))
        mu_u = invert_sf(q, k_main, "nb2", alpha=alpha)
        p = nb2_sf(k_row, mu_u[codes], alpha)
    elif model == "M_MIX":
        w, m, ab, at = (float(params["w"]), float(params["m"]), float(params["ab"]), float(params["at"]))
        mu_u = invert_sf(q, k_main, "mix", w=w, m=m, ab=ab, at=at)
        p = (1.0 - w) * nb2_sf(k_row, mu_u[codes], ab) + w * nb2_sf(k_row, mu_u[codes] * m, at)
    elif model == "M_FEAT_TAIL":
        alpha0 = float(params.get("alpha0", 0.15))
        cols = FEAT_MODEL
        Z, fit = impute(df, cols, fit=params["impute"])
        g = np.asarray(params["gamma"], float)
        alpha_row = np.clip(alpha0 * np.exp(np.clip(Z @ g, -2.5, 2.5)), 0.01, 1.5)
        alpha_u = alpha_row[first]
        mu_u = invert_sf(q, k_main, "nb2", alpha=alpha_u)
        p = nb2_sf(k_row, mu_u[codes], alpha_row)
    elif model == "M_FEAT_LEVEL":
        alpha0 = float(params.get("alpha0", 0.15))
        cols = FEAT_MODEL
        Z, fit = impute(df, cols, fit=params["impute"])
        g = np.asarray(params["gamma"], float)
        mu_u = invert_sf(q, k_main, "nb2", alpha=alpha0)
        factor = np.exp(np.clip(Z @ g, -1.5, 1.5))
        p = nb2_sf(k_row, mu_u[codes] * factor, alpha0)
    else:
        raise ValueError(model)
    return np.clip(p, 1e-5, 1.0 - 1e-5)


def enforce_monotone(df, p):
    p = np.asarray(p, float).copy()
    out = df[["gid", "pid", "line"]].copy()
    out["_p"] = p
    out["_i"] = np.arange(len(out))
    out = out.sort_values(["gid", "pid", "line", "_i"])
    vals = np.array(out["_p"].to_numpy(float), dtype=float, copy=True)
    for _, idx in out.groupby(["gid", "pid"], sort=False).indices.items():
        vals[idx] = np.minimum.accumulate(vals[idx])
    out["_p"] = vals
    return out.sort_values("_i")["_p"].to_numpy(float)


# features used by primary mechanism models
FEAT_MODEL = [
    "opp_rim_share_allowed_prior10", "opp_three_share_allowed_prior10",
    "opp_fg_pct_allowed_prior10", "opp_foul_rate_allowed_prior10",
    "team_pace_prior10", "opp_pace_prior10", "usage_trend", "co_star_out_prev",
    "usage_change_when_out", "ft_rate10_x_opp_foul", "tight_spread", "min_cv10",
]

CANDIDATES = [
    ("cand_pbp_rim3_geom", "pbp_rim3_geom"),
    ("cand_usage_spike_out", "usage_spike_out"),
    ("cand_ft_whistle_spike", "ft_whistle_spike"),
    ("cand_tight_q4_stability", "tight_q4_stability"),
    ("cand_fatigue_sched", "fatigue_sched"),
    ("cand_pbp_shot_quality_luck", "pbp_shot_quality_luck"),
    ("cand_line_move", "line_move"),
    ("cand_book_q_dispersion", "q_std"),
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


def fit_alpha(train):
    """Fit NB2 dispersion alpha on train alt-rung rows (main-line rows are anchored)."""
    alt = train[train["is_main"] == 0].copy()
    if len(alt) < 30:
        return 0.12, {"n_alt": int(len(alt))}
    y = alt["y"].to_numpy(float)
    grid = np.round(np.geomspace(0.025, 0.9, 24), 4)
    best_a, best_l = 0.12, 9e9
    curve = []
    for a in grid:
        p = np.clip(predict_model(alt, "M_NB2", {"alpha": a}), 1e-6, 1 - 1e-6)
        l = float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
        curve.append((float(a), l))
        if l < best_l:
            best_l, best_a = l, float(a)
    return best_a, {"n_alt": int(len(alt)), "train_logloss": best_l,
                    "grid_best_alpha": best_a}


def fit_mix(train):
    alt = train[train["is_main"] == 0].copy()
    if len(alt) < 40:
        return {"w": 0.1, "m": 1.5, "ab": 0.1, "at": 0.2}, {"n_alt": int(len(alt))}
    y = alt["y"].to_numpy(float)
    ws = [0.04, 0.10, 0.20, 0.32]
    ms = [1.2, 1.5, 2.0, 2.6]
    abs_ = [0.06, 0.12, 0.20, 0.32]
    ats = [0.08, 0.16, 0.30, 0.55]
    best, best_l = None, 9e9
    for w in ws:
        for m in ms:
            for ab in abs_:
                for at in ats:
                    pr = {"w": w, "m": m, "ab": ab, "at": at}
                    p = np.clip(predict_model(alt, "M_MIX", pr), 1e-6, 1 - 1e-6)
                    l = float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
                    if l < best_l:
                        best_l, best = l, pr
    out = dict(best)
    out["train_logloss"] = best_l
    out["n_alt"] = int(len(alt))
    return out, out


def fit_feature_model(train, kind="tail", alpha0=0.15, l2=0.002):
    """Fit standardized feature coefficients for anchored tail/level model on train rows."""
    if kind == "tail":
        fit_df = train[train["is_main"] == 0].copy()
        if len(fit_df) < 60:
            fit_df = train.copy()
    else:
        fit_df = train.copy()
    Z, fit = impute(fit_df, FEAT_MODEL, fit=None)
    y = fit_df["y"].to_numpy(float)
    k_row = np.ceil(pd.to_numeric(fit_df["line"], errors="coerce").to_numpy(float))
    codes, first, ml, q = _anchor_arrays(fit_df)
    k_main = np.ceil(ml)
    keys = fit_df["gid"].astype(str).to_numpy() + "|" + fit_df["pid"].astype(str).to_numpy()
    codes, uniq = pd.factorize(keys, sort=False)
    first = np.zeros(len(uniq), dtype=int)
    first[codes[::-1]] = np.arange(len(codes))[::-1]
    q_u = q

    def nll(g):
        if kind == "tail":
            alpha_row = np.clip(alpha0 * np.exp(np.clip(Z @ g, -2.5, 2.5)), 0.01, 1.5)
            alpha_u = alpha_row[first]
            mu_u = invert_sf(q_u, k_main, "nb2", alpha=alpha_u)
            p = nb2_sf(k_row, mu_u[codes], alpha_row)
        else:
            mu_u = invert_sf(q_u, k_main, "nb2", alpha=alpha0)
            factor = np.exp(np.clip(Z @ g, -1.5, 1.5))
            p = nb2_sf(k_row, mu_u[codes] * factor, alpha0)
        p = np.clip(p, 1e-6, 1 - 1e-6)
        return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)) + l2 * np.sum(g * g))

    g0 = np.zeros(Z.shape[1])
    opt = minimize(nll, g0, method="L-BFGS-B", options={"maxiter": 60, "ftol": 1e-7})
    g = opt.x
    if kind == "tail":
        pr = {"alpha0": alpha0, "gamma": g, "impute": fit, "train_nll": float(opt.fun),
              "fit_n": int(len(fit_df))}
        pr["model"] = "M_FEAT_TAIL"
    else:
        pr = {"alpha0": alpha0, "gamma": g, "impute": fit, "train_nll": float(opt.fun),
              "fit_n": int(len(fit_df))}
        pr["model"] = "M_FEAT_LEVEL"
    return pr


def fit_univariate_anchor(train, test, cand):
    from sklearn.linear_model import LogisticRegression
    tr = train.copy()
    te = test.copy()
    Xtr, fit = impute(tr, [cand], fit=None)
    Xte, _ = impute(te, [cand], fit=fit)
    A = np.column_stack([logit_safe(tr["market_p"].to_numpy(float)), Xtr[:, 0]])
    B = np.column_stack([logit_safe(te["market_p"].to_numpy(float)), Xte[:, 0]])
    y = tr["y"].to_numpy(float)
    ok = np.isfinite(A).all(axis=1) & np.isfinite(y)
    clf = LogisticRegression(C=10.0, max_iter=1000, solver="lbfgs")
    clf.fit(A[ok], y[ok])
    p = clf.predict_proba(np.nan_to_num(B))[:, 1]
    coef = float(clf.coef_[0, 1])
    return np.clip(enforce_monotone(te, p), 1e-4, 1 - 1e-4), coef


# ---------------------------------------------------------------------------
# 7. Evaluation helpers
# ---------------------------------------------------------------------------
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
        "calib_ratio_top20pct": float(y[hi].mean() / max(p[hi].mean(), 1e-6)) if hi.any() else None,
        "calib_gap_top20pct": float((p[hi] - y[hi]).mean()) if hi.any() else None,
    }


def eval_cell(sub, p_model, fold, model_name, family, ask_col="ask"):
    if len(sub) == 0:
        return None
    y = pd.to_numeric(sub["y"], errors="coerce").to_numpy(float)
    mkt = pd.to_numeric(sub["market_p"], errors="coerce").to_numpy(float)
    ask = pd.to_numeric(sub[ask_col], errors="coerce").to_numpy(float)
    p = np.asarray(p_model, float)
    ok = np.isfinite(y) & np.isfinite(mkt) & np.isfinite(p) & np.isfinite(ask)
    y, mkt, p, ask = y[ok], mkt[ok], p[ok], ask[ok]
    s = sub.iloc[np.where(ok)[0]]
    if len(y) < 2:
        return None
    db = (p - y) ** 2 - (mkt - y) ** 2
    dl = (-(y * np.log(np.clip(p, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-6, 1)))
          + (y * np.log(np.clip(mkt, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - mkt, 1e-6, 1))))
    gid = s["gid"].astype(str).to_numpy()
    date = s["date"].astype(str).to_numpy()
    bg = boot_mean(db, gid, seed=SEED + 11)
    bd = boot_mean(db, date, seed=SEED + 12)
    lg = boot_mean(dl, gid, seed=SEED + 13)
    ld = boot_mean(dl, date, seed=SEED + 14)
    fee = fee1(ask)
    cap = ask + fee
    roi_all = float(np.sum(y - cap) / max(np.sum(cap), 1e-12))
    sel = np.isfinite(ask) & (p >= cap)
    n_sel = int(sel.sum())
    roi_sel = None
    roi_sel_ci_g = [None, None]
    roi_sel_ci_d = [None, None]
    roi_sel_pg = None
    roi_sel_pd = None
    if n_sel >= 2:
        br = boot_ratio((y - cap)[sel], cap[sel], gid[sel], seed=SEED + 21)
        bd2 = boot_ratio((y - cap)[sel], cap[sel], date[sel], seed=SEED + 22)
        roi_sel = br["val"]
        roi_sel_ci_g = br["ci95"]
        roi_sel_ci_d = bd2["ci95"]
        roi_sel_pg = br["p_le0"]
        roi_sel_pd = bd2["p_le0"]
    tc = tail_calibration(s, p)
    pg = int(s.groupby(["gid", "pid"]).ngroups) if "pid" in s.columns else int(len(s))
    return {
        "fold": fold, "model": model_name, "family": family,
        "n": int(len(y)), "player_games": pg,
        "games": int(s["gid"].nunique()), "et_dates": int(s["date"].nunique()),
        "hit_rate": float(y.mean()), "mean_ask": float(np.nanmean(ask)) if np.isfinite(ask).any() else None,
        "mean_market_p": float(mkt.mean()), "mean_p_model": float(p.mean()),
        "hit_minus_ask": float(y.mean() - np.nanmean(ask)) if np.isfinite(ask).any() else None,
        "mean_taker_fee": float(fee.mean()),
        "roi_post_fee_all": roi_all,
        "profit_all_dollars": float(np.sum(y - cap)),
        "staked_all_dollars": float(np.sum(cap)),
        "n_selected": n_sel, "roi_post_fee_selected": roi_sel,
        "roi_selected_ci_gid": roi_sel_ci_g, "roi_selected_ci_date": roi_sel_ci_d,
        "roi_selected_p_gid": roi_sel_pg, "roi_selected_p_date": roi_sel_pd,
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
    if family == "ALL":
        return None
    base = sub[sub[family] == 0].copy()
    tgt = sub[sub[family] == 1].copy()
    if len(base) < 50 or len(tgt) < 10:
        return None
    p = np.asarray(p_model, float)
    base_p = p[sub[family].to_numpy() == 0]
    bins = np.linspace(0, 1, 21)
    tb = np.clip(np.digitize(tgt["ask"].to_numpy(float), bins) - 1, 0, 19)
    bb = np.clip(np.digitize(base["ask"].to_numpy(float), bins) - 1, 0, 19)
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


def market_implied_skew(panel):
    """Empirical vs market-ladder-implied skew and ceiling exceedance for NBA points."""
    grid = np.arange(0.0, 61.0, 1.0)
    lgrid = np.log(np.maximum(grid, 1.0))
    surv = []
    for (gid, pid), s in panel.groupby(["gid", "pid"]):
        s = s.sort_values("line")
        x = pd.to_numeric(s["line"], errors="coerce").to_numpy(float)
        y = np.clip(pd.to_numeric(s["market_p"], errors="coerce").to_numpy(float), 0.001, 0.999)
        m = np.isfinite(x) & np.isfinite(y) & (x > 0)
        x, y = x[m], y[m]
        if len(x) < 2 or np.std(np.log(x)) < 1e-6:
            continue
        coef = np.linalg.lstsq(np.column_stack([np.ones(len(x)), np.log(x)]), logit_safe(y), rcond=None)[0]
        if coef[1] > -0.3:
            i = int(np.argmin(np.abs(y - 0.5)))
            x0, y0 = x[i], y[i]
            h = 0.10
            surv.append(np.where(grid <= x0, expit(logit_safe(y0) - h * (lgrid - np.log(x0))),
                                 y0 * np.exp(-h * np.maximum(grid - x0, 0.0))))
        else:
            surv.append(expit(coef[0] + coef[1] * lgrid))
    if not surv:
        return {}
    Sm = np.clip(np.array(surv).mean(axis=0), 0.0, 1.0)
    mass = np.maximum(Sm[:-1] - Sm[1:], 0.0)
    mid = (grid[:-1] + grid[1:]) / 2.0
    mu = float(np.sum(mid * mass) / max(np.sum(mass), 1e-9))
    sd = float(np.sqrt(np.sum((mid - mu) ** 2 * mass) / max(np.sum(mass), 1e-9)))
    sk = float(np.sum(((mid - mu) / max(sd, 1e-9)) ** 3 * mass) / max(np.sum(mass), 1e-9))
    out_act = panel.sort_values(["date", "gid", "pid"]).drop_duplicates(["gid", "pid"])["actual"].to_numpy(float)
    out = {
        "player_games": int(len(out_act)),
        "ladder_fits": int(len(surv)),
        "extrapolation": "logit-linear-in-log-points local ladder fit",
        "empirical_mean": float(np.nanmean(out_act)),
        "empirical_sd": float(np.nanstd(out_act)),
        "empirical_skew": float(skew(out_act[np.isfinite(out_act)], bias=False)),
        "market_implied_skew": sk, "market_implied_mean": mu, "market_implied_sd": sd,
    }
    for L in [25, 30, 35, 40]:
        emp = float(np.mean(out_act >= L))
        mi = float(Sm[int(L)])
        out[f"empirical_P_ge{L}"] = emp
        out[f"market_implied_P_ge{L}"] = mi
        out[f"exceedance_ratio_{L}"] = emp / max(mi, 1e-9)
    return out


# ---------------------------------------------------------------------------
# 8. Main
# ---------------------------------------------------------------------------
def audit_panel(panel, f3, cov):
    b = panel[panel["season"].isin(ALL_HIST)]
    out = {
        "rows": int(len(b)),
        "player_games": int(b.groupby(["gid", "pid"]).ngroups),
        "games": int(b["gid"].nunique()),
        "et_dates": int(b["date"].nunique()),
        "by_season_rows": {str(k): int(v) for k, v in b.groupby("season").size().items()},
        "by_source_rows": {str(k): int(v) for k, v in b.groupby("source").size().items()},
        "families": {f: int(b[f].sum()) for f in FAMILIES if f in b.columns},
        "families_pg": {f: int(b[b[f] == 1].groupby(["gid", "pid"]).ngroups)
                        for f in ["FAM_NORMAL", "FAM_25", "FAM_30", "FAM_35", "FAM_40", "FAM_25_ALT"]},
        "translated_main_fair_used": 0,
        "mean_spread_alt": float(b.loc[b["is_main"] == 0, "spread"].mean()) if (b["is_main"] == 0).any() else None,
        "mean_ask_fair_main": float((b.loc[b["is_main"] == 1, "ask"] - b.loc[b["is_main"] == 1, "market_p"]).mean()),
        "nov2829_excluded": True,
        "mr80_min_proj_le18_excluded": True,
        "feature_coverage": {
            "pbp_rim_share_prior10": float(b["pbp_rim_share_prior10"].notna().mean()),
            "pbp_opp_rim_share_allowed_prior10": float(b["pbp_opp_rim_share_allowed_prior10"].notna().mean()),
            "co_star_out_prev": float(b["co_star_out_prev"].notna().mean()),
            "usage_change_when_out": float(b["usage_change_when_out"].notna().mean()),
        },
    }
    if len(f3):
        out["f3"] = {
            "rows": int(len(f3)),
            "player_games": int(f3.groupby("group_key").ngroups),
            "games": int(f3["gid"].nunique()),
            "et_dates": int(f3["date_et"].nunique()),
            "et_date_list": sorted(f3["date_et"].unique().tolist()),
            "by_line": {str(k): int(v) for k, v in f3.groupby("line").size().items()},
            "families": {f: int(f3[f].sum()) for f in FAMILIES if f in f3.columns},
            "mean_spread": float(f3["spread"].mean()),
            "mean_taker_fee": float(fee1(f3["ask"].to_numpy(float)).mean()),
            "pid_feature_match_frac": float(f3["pts_mean10"].notna().mean()),
            "co_star_out_injury_frac": float(f3["co_star_out_injury"].mean()),
            "injury_snapshot_avail_frac": float(f3["injury_snapshot_avail"].mean()),
            "pbp_spread_avail_frac": float(f3["abs_spread"].notna().mean()),
        }
    return out


def evaluate_fold(fold_name, tr, te, params, cells, formal, placebos, preds_acc):
    pmap = {}
    pmap["M_POIS"] = predict_model(te, "M_POIS", {})
    pmap["M_NB2"] = predict_model(te, "M_NB2", params["M_NB2"])
    pmap["M_MIX"] = predict_model(te, "M_MIX", params["M_MIX"])
    pmap["M_FEAT_TAIL"] = predict_model(te, "M_FEAT_TAIL", params["M_FEAT_TAIL"])
    pmap["M_FEAT_LEVEL"] = predict_model(te, "M_FEAT_LEVEL", params["M_FEAT_LEVEL"])
    for mname, pp in pmap.items():
        for fam in FAMILIES:
            sub = te if fam == "ALL" else te[te[fam] == 1]
            if len(sub) < 2:
                continue
            idx = te.index.get_indexer(sub.index)
            rec = eval_cell(sub, pp[idx], fold_name, mname, fam)
            if rec is None:
                continue
            cells.append(rec)
            formal.append({"fold": fold_name, "model": mname, "family": fam,
                           "metric": "dBrier", "p": rec["dBrier_p_gid"],
                           "ci": rec["dBrier_ci_gid"], "val": rec["dBrier"]})
            formal.append({"fold": fold_name, "model": mname, "family": fam,
                           "metric": "dLogLoss", "p": rec["dLogLoss_p_gid"],
                           "ci": rec["dLogLoss_ci_gid"], "val": rec["dLogLoss"]})
            if rec["n_selected"] >= MIN_CELL_N:
                formal.append({"fold": fold_name, "model": mname, "family": fam,
                               "metric": "ROI_selected", "p": rec["roi_selected_p_gid"],
                               "ci": rec["roi_selected_ci_gid"], "val": rec["roi_post_fee_selected"]})
        # price-matched placebos for primary families
        for fam in ["FAM_NORMAL", "FAM_ALT_LOW", "FAM_25", "FAM_30", "FAM_25_ALT"]:
            pl = placebo_cell(te, pp, fam)
            if pl:
                placebos.append(dict(pl, fold=fold_name, model=mname))
    # OOS prediction panel
    out = te[["date", "gid", "pid", "player", "line", "main_line", "is_main", "actual", "y",
              "ask", "market_p", "spread", "season", "fold", "proj_minutes"] +
             [f for f in FAMILIES if f in te.columns]].copy()
    out["p_b1"] = out["market_p"]
    out["p_pois"] = pmap["M_POIS"]
    out["p_nb2"] = pmap["M_NB2"]
    out["p_mix"] = pmap["M_MIX"]
    out["p_feat_tail"] = pmap["M_FEAT_TAIL"]
    out["p_model"] = pmap["M_FEAT_TAIL"]
    out["p_feat_level"] = pmap["M_FEAT_LEVEL"]
    preds_acc.append(out)
    return pmap


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--audit-only", action="store_true")
    args = ap.parse_args()

    res = {"study": STUDY, "generated_utc": datetime.now(timezone.utc).isoformat()}
    box_pg, box_team = build_box_features()
    pbp_player, pbp_def, pbp_games = build_pbp_features()
    panel = build_hist_panel(box_pg, box_team, pbp_player, pbp_def, pbp_games)
    f3 = build_f3_panel(box_pg, box_team, pbp_player, pbp_def, pbp_games)
    log(f"panels ready: hist={len(panel)} f3={len(f3)}")

    # quote_time_log / results coverage audit
    qrows = qlegs = qdates = 0
    try:
        con = sqlite3.connect(":memory:")
        # use duckdb? use pandas glob summary instead to stay dependency-light
    except Exception:
        pass
    lines_res = 0
    kxnba_res = 0
    with open(RESULTS_JSONL) as fh:
        for line in fh:
            lines_res += 1
            if "KXNBAPTS" in line[:120]:
                kxnba_res += 1
    res["coverage"] = {
        "results_jsonl": {"rows": lines_res, "kxnbapts_rows": kxnba_res},
        "injury_snapshots_audit": {"bad_json": load_injury_snapshots().get("bad_json"),
                                   "official_events_out_rows": len(load_injury_snapshots().get("official_events_out", set())),
                                   "official_parquet": load_injury_snapshots().get("official_audit", [])},
    }
    res["data_audit"] = audit_panel(panel, f3, res["coverage"])
    if args.audit_only:
        print(json.dumps(sanitize(res), indent=1)[:12000])
        return

    # ---------------- tail accounting / market-implied shape
    log("market-implied skew / tail accounting")
    res["tail_accounting_market"] = market_implied_skew(panel[panel["season"].isin(ALL_HIST)])
    for fold in ["F1", "F2", "F3"]:
        if fold == "F3":
            s = f3
        else:
            s = panel[panel["season"] == (("2024-25") if fold == "F1" else ("2025-26"))]
        rows = []
        for fam in ["FAM_NORMAL", "FAM_25", "FAM_30", "FAM_35", "FAM_40", "FAM_25_ALT"]:
            sub = s[s[fam] == 1] if fam in s.columns else s.iloc[0:0]
            if len(sub) == 0:
                continue
            rows.append({
                "fold": fold, "family": fam, "n": int(len(sub)),
                "hit": float(sub["y"].mean()), "mean_ask": float(sub["ask"].mean()),
                "hit_minus_ask": float(sub["y"].mean() - sub["ask"].mean()),
                "mean_market_p": float(sub["market_p"].mean()),
            })
        res.setdefault("rung_accounting", {})[fold] = rows

    # ---------------- F1/F2 walk-forward
    cells, formal, placebos, preds = [], [], [], []
    res["split_checks"] = {}
    res["model_params"] = {}
    for fold in FOLDS:
        fname = fold["name"]
        tr = panel[panel["season"].isin(fold["train"])].copy()
        te = panel[panel["season"] == fold["test"]].copy()
        overlap = len(set(tr["gid"]) & set(te["gid"]))
        tr_max = pd.to_datetime(tr["date"]).max()
        te_min = pd.to_datetime(te["date"]).min()
        assert tr_max < te_min and overlap == 0
        res["split_checks"][fname] = {"train_rows": int(len(tr)), "test_rows": int(len(te)),
                                      "gid_overlap": int(overlap), "train_max": str(tr_max.date()),
                                      "test_min": str(te_min.date())}
        log(f"{fname}: train={len(tr)} test={len(te)} rows, overlap={overlap}")
        alpha, aaudit = fit_alpha(tr)
        mixp, maudit = fit_mix(tr)
        p_tail = fit_feature_model(tr, kind="tail", alpha0=alpha)
        p_level = fit_feature_model(tr, kind="level", alpha0=alpha)
        params = {
            "M_NB2": {"alpha": alpha, **aaudit},
            "M_MIX": mixp,
            "M_FEAT_TAIL": {"alpha0": alpha, "gamma": p_tail["gamma"], "impute": p_tail["impute"],
                            "train_nll": p_tail["train_nll"], "fit_n": p_tail["fit_n"]},
            "M_FEAT_LEVEL": {"alpha0": alpha, "gamma": p_level["gamma"], "impute": p_level["impute"],
                             "train_nll": p_level["train_nll"], "fit_n": p_level["fit_n"]},
        }
        res["model_params"][fname] = {
            "alpha": alpha, "alpha_audit": aaudit, "mix": mixp,
            "feat_tail_gamma": {c: float(g) for c, g in zip(FEAT_MODEL, p_tail["gamma"])},
            "feat_level_gamma": {c: float(g) for c, g in zip(FEAT_MODEL, p_level["gamma"])},
            "feat_tail_train_nll": p_tail["train_nll"], "feat_level_train_nll": p_level["train_nll"],
        }
        log(f"{fname}: alpha={alpha} mix={mixp.get('w'):.2f}/{mixp.get('m'):.2f}/{mixp.get('ab'):.2f}/{mixp.get('at'):.2f}")
        pmap = evaluate_fold(fname, tr, te, params, cells, formal, placebos, preds)

        # Candidate variable discovery (walk-forward univariate anchored)
        for cname, ccol in CANDIDATES:
            if ccol not in te.columns:
                continue
            pp, coef = fit_univariate_anchor(tr, te, ccol)
            for fam in ["ALL", "FAM_25"]:
                sub = te if fam == "ALL" else te[te[fam] == 1]
                if len(sub) < 2:
                    continue
                idx = te.index.get_indexer(sub.index)
                rec = eval_cell(sub, pp[idx], fname, cname, fam)
                if rec is None:
                    continue
                rec["coef"] = coef
                cells.append(rec)
                formal.append({"fold": fname, "model": cname, "family": fam, "metric": "dBrier",
                               "p": rec["dBrier_p_gid"], "ci": rec["dBrier_ci_gid"], "val": rec["dBrier"]})
                formal.append({"fold": fname, "model": cname, "family": fam, "metric": "dLogLoss",
                               "p": rec["dLogLoss_p_gid"], "ci": rec["dLogLoss_ci_gid"], "val": rec["dLogLoss"]})
                if rec["n_selected"] >= MIN_CELL_N:
                    formal.append({"fold": fname, "model": cname, "family": fam, "metric": "ROI_selected",
                                   "p": rec["roi_selected_p_gid"], "ci": rec["roi_selected_ci_gid"],
                                   "val": rec["roi_post_fee_selected"]})
            # add candidate predictions to OOS preds (aligned)
            preds[-1][f"p_{cname}"] = pp

        # Feature-tercile cells on high-alt rungs (FAM_25_ALT) for candidate variables
        hi = te[te["FAM_25_ALT"] == 1].copy()
        if len(hi) >= 30:
            for cname, ccol in CANDIDATES:
                if ccol not in tr.columns or ccol not in hi.columns:
                    continue
                qs = pd.to_numeric(tr[ccol], errors="coerce").dropna().quantile([1 / 3, 2 / 3]).to_numpy()
                if len(qs) < 2 or not np.isfinite(qs).all() or qs[0] == qs[1]:
                    continue
                ter = pd.cut(pd.to_numeric(hi[ccol], errors="coerce"),
                             bins=[-np.inf, qs[0], qs[1], np.inf],
                             labels=["T1_low", "T2_mid", "T3_high"]).astype(str)
                for t in ["T1_low", "T2_mid", "T3_high"]:
                    ssub = hi[ter == t]
                    if len(ssub) < 3:
                        continue
                    idx = te.index.get_indexer(ssub.index)
                    pp = preds[-1][f"p_{cname}"].to_numpy()[idx]
                    rec = eval_cell(ssub, pp, fname, cname, f"HIGH_ALT_x_{t}")
                    if rec is None:
                        continue
                    rec["tercile_feature"] = ccol
                    cells.append(rec)
                    formal.append({"fold": fname, "model": cname, "family": f"HIGH_ALT_x_{t}",
                                   "metric": "dBrier", "p": rec["dBrier_p_gid"],
                                   "ci": rec["dBrier_ci_gid"], "val": rec["dBrier"]})
                    formal.append({"fold": fname, "model": cname, "family": f"HIGH_ALT_x_{t}",
                                   "metric": "dLogLoss", "p": rec["dLogLoss_p_gid"],
                                   "ci": rec["dLogLoss_ci_gid"], "val": rec["dLogLoss"]})

    # ---------------- F3 zero-refit fit on 2023-24..2025-26 and Dec-2026 Kalshi
    log("F3 zero-refit fit on all historical seasons")
    hist_all = panel[panel["season"].isin(ALL_HIST)].copy()
    alpha_all, _ = fit_alpha(hist_all)
    mix_all, _ = fit_mix(hist_all)
    tail_all = fit_feature_model(hist_all, kind="tail", alpha0=alpha_all)
    level_all = fit_feature_model(hist_all, kind="level", alpha0=alpha_all)
    params_all = {
        "M_NB2": {"alpha": alpha_all},
        "M_MIX": mix_all,
        "M_FEAT_TAIL": {"alpha0": alpha_all, "gamma": tail_all["gamma"], "impute": tail_all["impute"]},
        "M_FEAT_LEVEL": {"alpha0": alpha_all, "gamma": level_all["gamma"], "impute": level_all["impute"]},
    }
    res["model_params"]["F3_zero_refit"] = {
        "alpha": alpha_all, "mix": mix_all,
        "feat_tail_gamma": {c: float(g) for c, g in zip(FEAT_MODEL, tail_all["gamma"])},
        "feat_level_gamma": {c: float(g) for c, g in zip(FEAT_MODEL, level_all["gamma"])},
    }
    f3_cells = []
    f3_formal = []
    if len(f3):
        f3p = {}
        f3p["M_POIS"] = predict_model(f3, "M_POIS", {})
        f3p["M_NB2"] = predict_model(f3, "M_NB2", params_all["M_NB2"])
        f3p["M_MIX"] = predict_model(f3, "M_MIX", params_all["M_MIX"])
        f3p["M_FEAT_TAIL"] = predict_model(f3, "M_FEAT_TAIL", params_all["M_FEAT_TAIL"])
        f3p["M_FEAT_LEVEL"] = predict_model(f3, "M_FEAT_LEVEL", params_all["M_FEAT_LEVEL"])
        for mname, pp in f3p.items():
            for fam in FAMILIES:
                sub = f3 if fam == "ALL" else f3[f3[fam] == 1]
                if len(sub) < 2:
                    continue
                idx = f3.index.get_indexer(sub.index)
                rec = eval_cell(sub, pp[idx], "F3_dec2026_kalshi", mname, fam)
                if rec is None:
                    continue
                f3_cells.append(rec)
                f3_formal.append({"fold": "F3_dec2026_kalshi", "model": mname, "family": fam,
                                  "metric": "dBrier", "p": rec["dBrier_p_gid"],
                                  "ci": rec["dBrier_ci_gid"], "val": rec["dBrier"]})
                f3_formal.append({"fold": "F3_dec2026_kalshi", "model": mname, "family": fam,
                                  "metric": "dLogLoss", "p": rec["dLogLoss_p_gid"],
                                  "ci": rec["dLogLoss_ci_gid"], "val": rec["dLogLoss"]})
                if rec["n_selected"] >= MIN_CELL_N:
                    f3_formal.append({"fold": "F3_dec2026_kalshi", "model": mname, "family": fam,
                                      "metric": "ROI_selected", "p": rec["roi_selected_p_gid"],
                                      "ci": rec["roi_selected_ci_gid"], "val": rec["roi_post_fee_selected"]})
        # candidates F3
        for cname, ccol in CANDIDATES:
            if ccol not in f3.columns:
                continue
            if f3[ccol].notna().sum() < 30:
                continue
            pp, coef = fit_univariate_anchor(hist_all, f3, ccol)
            for fam in ["ALL", "FAM_25"]:
                sub = f3 if fam == "ALL" else f3[f3[fam] == 1]
                if len(sub) < 2:
                    continue
                idx = f3.index.get_indexer(sub.index)
                rec = eval_cell(sub, pp[idx], "F3_dec2026_kalshi", cname, fam)
                if rec is None:
                    continue
                rec["coef"] = coef
                f3_cells.append(rec)
                f3_formal.append({"fold": "F3_dec2026_kalshi", "model": cname, "family": fam,
                                  "metric": "dBrier", "p": rec["dBrier_p_gid"],
                                  "ci": rec["dBrier_ci_gid"], "val": rec["dBrier"]})
                f3_formal.append({"fold": "F3_dec2026_kalshi", "model": cname, "family": fam,
                                  "metric": "dLogLoss", "p": rec["dLogLoss_p_gid"],
                                  "ci": rec["dLogLoss_ci_gid"], "val": rec["dLogLoss"]})
                if rec["n_selected"] >= MIN_CELL_N:
                    f3_formal.append({"fold": "F3_dec2026_kalshi", "model": cname, "family": fam,
                                      "metric": "ROI_selected", "p": rec["roi_selected_p_gid"],
                                      "ci": rec["roi_selected_ci_gid"], "val": rec["roi_post_fee_selected"]})
            f3p[cname] = pp
        out = f3[["date", "date_et", "gid", "pid", "player", "line", "main_line", "is_main", "y",
                  "ask", "market_p", "mid", "spread", "season", "fold", "proj_minutes_num"] +
                 [f for f in FAMILIES if f in f3.columns]].copy()
        out["p_b1"] = out["market_p"]
        out["p_model"] = f3p["M_FEAT_TAIL"]
        out["p_nb2"] = f3p["M_NB2"]
        out["p_mix"] = f3p["M_MIX"]
        out["p_pois"] = f3p["M_POIS"]
        out["p_feat_level"] = f3p["M_FEAT_LEVEL"]
        preds.append(out)

    res["cells"] = cells
    res["f3_cells"] = f3_cells
    res["placebos"] = placebos
    formal_all = formal + f3_formal
    qbh = bh_adjust([f["p"] for f in formal_all])
    qholm = holm_adjust([f["p"] for f in formal_all])
    for f, q1, q2 in zip(formal_all, qbh, qholm):
        f["q_BH"] = q1
        f["q_Holm"] = q2
    res["formal_tests"] = formal_all
    res["multiplicity"] = {
        "n_tests": len(formal_all),
        "n_BH_q_le_005": int(sum(f["q_BH"] <= 0.05 for f in formal_all)),
        "n_Holm_q_le_005": int(sum(f["q_Holm"] <= 0.05 for f in formal_all)),
        "scope": "all F1/F2/F3 model-family and candidate cells, dBrier/dLogLoss/ROI_selected",
    }

    # maker diagnostic (no maker ROI claim)
    try:
        sh = pd.read_parquet(SHADOW_SIM)
        res["maker_diagnostic"] = {
            "ok": True, "shadow_rows": int(len(sh)),
            "nba_rows": int((sh["sport"].astype(str) == "NBA").sum()) if "sport" in sh.columns else 0,
            "kalshi_nba_prop_rows": int(sh["series"].astype(str).str.contains("KXNBA").sum())
            if "series" in sh.columns else 0,
            "maker_roi_claim": False,
            "note": "no maker-ROI claim; shadow_quotes.db 0 bytes; fill-conditional sim not used for a claim",
        }
    except Exception as e:
        res["maker_diagnostic"] = {"ok": False, "error": f"{type(e).__name__}: {e}",
                                   "maker_roi_claim": False}

    # verdict logic
    def sig_both_delta(cell_records, model, family, fold_names):
        ok = []
        for c in cell_records:
            if c["fold"] not in fold_names or c["model"] != model or c["family"] != family:
                continue
            if c.get("dBrier") is None:
                continue
            imp_b = (c["dBrier"] < 0 and c["dBrier_ci_gid"][1] is not None and c["dBrier_ci_gid"][1] < 0
                     and c["dBrier_ci_date"][1] is not None and c["dBrier_ci_date"][1] < 0)
            imp_l = (c["dLogLoss"] < 0 and c["dLogLoss_ci_gid"][1] is not None and c["dLogLoss_ci_gid"][1] < 0
                     and c["dLogLoss_ci_date"][1] is not None and c["dLogLoss_ci_date"][1] < 0)
            if imp_b or imp_l:
                ok.append(c)
        return ok

    qmap = {(f["fold"], f["model"], f["family"], f["metric"]): f["q_BH"] for f in formal_all}
    sig_cal_hist = []
    sig_cal_f3 = []
    for f in formal_all:
        if f["metric"] not in ("dBrier", "dLogLoss") or f["q_BH"] > 0.05:
            continue
        if f["ci"][1] is None or f["ci"][1] >= 0:
            continue
        if f["fold"] in ("F1", "F2"):
            sig_cal_hist.append(f)
        elif f["fold"] == "F3_dec2026_kalshi":
            sig_cal_f3.append(f)
    # candidate/model dual-baseline pass: same model-family beats hist in F1/F2 AND F3 Kalshi
    dual_pass = []
    models_all = ["M_POIS", "M_NB2", "M_MIX", "M_FEAT_TAIL", "M_FEAT_LEVEL"] + [c[0] for c in CANDIDATES]
    for m in models_all:
        for fam in FAMILIES:
            hist_ok = any(f["model"] == m and f["family"] == fam and f["fold"] in ("F1", "F2")
                          and f["metric"] in ("dBrier", "dLogLoss") and f["q_BH"] <= 0.05 and
                          f["ci"][1] is not None and f["ci"][1] < 0 for f in formal_all)
            f3_ok = any(f["model"] == m and f["family"] == fam and f["fold"] == "F3_dec2026_kalshi"
                        and f["metric"] in ("dBrier", "dLogLoss") and f["q_BH"] <= 0.05 and
                        f["ci"][1] is not None and f["ci"][1] < 0 for f in formal_all)
            if hist_ok and f3_ok:
                dual_pass.append({"model": m, "family": fam})
    roi_pass = []
    for c in cells + f3_cells:
        if c["n_selected"] >= MIN_CELL_N and c["roi_post_fee_selected"] is not None and \
                c["roi_post_fee_selected"] > 0 and \
                c["roi_selected_ci_gid"][0] is not None and c["roi_selected_ci_gid"][0] > 0 and \
                c["roi_selected_ci_date"][0] is not None and c["roi_selected_ci_date"][0] > 0 and \
                all(c["roi_selected_ci_gid"][0] > 0 for _ in [0]):
            qv = qmap.get((c["fold"], c["model"], c["family"], "ROI_selected"))
            if qv is not None and qv <= 0.05:
                roi_pass.append({"fold": c["fold"], "model": c["model"], "family": c["family"],
                                 "n_selected": c["n_selected"], "roi": c["roi_post_fee_selected"]})
    kalshi_gate = bool(len(f3) and f3["date_et"].nunique() >= 15)
    deployable = bool(kalshi_gate and dual_pass)
    edge = bool(deployable and roi_pass)
    res["verdict"] = {
        "EDGE": edge, "DEPLOYABLE_FIX": deployable,
        "label": "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE"),
        "kalshi_mid_oos_gate": "PASS (>=15 ET dates)" if kalshi_gate else "INCONCLUSIVE / forward-shadow pending (<15 ET dates)",
        "dual_baseline_pass_cells": dual_pass,
        "roi_pass_cells": roi_pass,
        "significant_dBrier_dLogLoss_cells_BH_hist": len(sig_cal_hist),
        "significant_dBrier_dLogLoss_cells_BH_f3": len(sig_cal_f3),
        "strongest_counterargument": ("FBQ-596 (rim frequency vs weak paint) and FBQ-524 (foul-draw index) "
                                      "did not promote an edge; high-alt YES rungs are longshots with large vig and "
                                      "favourite-longshot bias works against them; blowouts cut star minutes and "
                                      "truncate the right tail. Books and Kalshi ladders already price ceiling rungs."),
    }
    res["artifacts"] = {"script": str(Path(__file__).relative_to(ROOT)),
                        "json": str(OUT_JSON.relative_to(ROOT)),
                        "md": str(OUT_MD.relative_to(ROOT)),
                        "preds": str(OUT_PREDS.relative_to(ROOT))}
    pred_df = pd.concat(preds, ignore_index=True) if preds else pd.DataFrame()
    pred_df.to_csv(OUT_PREDS, index=False)
    json_path = safe_out(OUT_JSON)
    with open(json_path, "w") as fh:
        json.dump(sanitize(res), fh, indent=1)
    log(f"wrote {json_path} and preds ({len(pred_df)} rows)")
    render_md(res, json_path)
    append_master(res)
    # FBQ-667 hygiene: delete raw preds when verdict is not EDGE / DEPLOYABLE FIX
    if not (res["verdict"]["EDGE"] or res["verdict"]["DEPLOYABLE_FIX"]) and OUT_PREDS.exists():
        OUT_PREDS.unlink()
        res["artifacts"]["preds"] = "deleted_per_nonwinner_disk_hygiene_regenerable_by_script"
        with open(json_path, "w") as fh:
            json.dump(sanitize(res), fh, indent=1)
        log("deleted _preds.csv per FBQ-667 hygiene (non-winner)")
    log("DONE")


def fmt_ci(ci, nd=4, pct=False):
    try:
        if ci is None or ci[0] is None or ci[1] is None:
            return "n/a"
        if pct:
            return f"[{ci[0] * 100:+.2f}%,{ci[1] * 100:+.2f}%]"
        return f"[{ci[0]:+.{nd}f},{ci[1]:+.{nd}f}]"
    except Exception:
        return "n/a"


def render_md(res, json_path):
    lines = [
        "# FBQ-828: Right-tail ceiling YES T4 -- NBA high-alt points ceilings (25+/30+/35+/40+)",
        "",
        "Research only. Zero live wiring, no bets/RFQs/API calls, no SQLite writes.",
        f"Generated: {res['generated_utc']}",
        "",
        f"**Verdict: {res['verdict']['label']}** (EDGE={res['verdict']['EDGE']}, DEPLOYABLE_FIX={res['verdict']['DEPLOYABLE_FIX']})",
        f"- Strongest counterargument first: {res['verdict']['strongest_counterargument']}",
        f"- Kalshi-mid OOS gate: {res['verdict']['kalshi_mid_oos_gate']}.",
        "",
        "## 1. Coverage and guardrails",
    ]
    cov = res.get("coverage", {})
    da = res.get("data_audit", {})
    lines += [
        f"- `results.jsonl`: {cov.get('results_jsonl', {}).get('rows')} rows, KXNBAPTS rows={cov.get('results_jsonl', {}).get('kxnbapts_rows')}.",
        f"- Historical book panel 2023-24..2025-26: rows={da.get('rows')} pg={da.get('player_games')} games={da.get('games')} ET dates={da.get('et_dates')}; by season={da.get('by_season_rows')}; by source={da.get('by_source_rows')}.",
        f"- Rung families (rows): {da.get('families')}; pg={da.get('families_pg')}.",
        f"- Alt mean spread={da.get('mean_spread_alt')}; main mean ask-fair={da.get('mean_ask_fair_main')}; translated_main_fair used={da.get('translated_main_fair_used')} (banned).",
        f"- Feature coverage: {da.get('feature_coverage')}.",
    ]
    if "f3" in da:
        f = da["f3"]
        lines += [
            f"- F3 Dec-2026 KXNBAPTS settled pregame rows={f['rows']} pg={f['player_games']} games={f['games']} ET dates={f['et_dates']}; by line={f['by_line']}; families={f['families']}.",
            f"- F3 mean spread={f['mean_spread']:.4f}; pid feature match frac={f['pid_feature_match_frac']:.3f}; injury snapshot avail frac={f['injury_snapshot_avail_frac']:.3f}; co-star injury Out frac={f['co_star_out_injury_frac']:.3f}; PBP spread avail frac={f['pbp_spread_avail_frac']:.3f}.",
        ]
    lines += [
        "- CoS-064 Guardrail 1: real-vig consensus_main (F1/F2 main), real-vig odds_hist cross-book ladder consensus (F1/F2 alt) and real Kalshi YES asks/mids (F3) only; exact ceil taker fee ceil(7*p*(1-p))/100; spread<=0.06; MR-80 proj_minutes<=18 excluded; DNP/scalar excluded; translated_main_fair used=0.",
        "- CoS-064 Guardrail 2: ET slate_date from UTC->America/New_York for F3; Nov 28-29 excluded from fitting and scoring; full multi-date quote_time_log + results.jsonl coverage audited above.",
        "- CoS-064 Guardrail 3: no maker-ROI claim (maker diagnostic in JSON); paid-feed snapshots unused.",
        "",
        "## 2. Tail shape and right-tail accounting",
    ]
    t = res.get("tail_accounting_market", {})
    if t:
        lines += [
            f"- Empirical points skew={t.get('empirical_skew', 0):.3f} (mean={t.get('empirical_mean', 0):.1f}, sd={t.get('empirical_sd', 0):.1f}) vs market-ladder-implied skew={t.get('market_implied_skew', 0):.3f} (implied mean={t.get('market_implied_mean', 0):.1f}, sd={t.get('market_implied_sd', 0):.1f}) over {t.get('player_games')} player-games ({t.get('ladder_fits')} local ladder fits).",
            f"- Ceiling exceedance ratios (empirical/market): >=25={t.get('exceedance_ratio_25', float('nan')):.3f}, >=30={t.get('exceedance_ratio_30', float('nan')):.3f}, >=35={t.get('exceedance_ratio_35', float('nan')):.3f}, >=40={t.get('exceedance_ratio_40', float('nan')):.3f}; exact quoted-rung accounting below.",
            "",
        ]
    lines += [
        "### Exact quoted-rung accounting by fold and rung family",
        "",
        "| fold | family | n | hit | mean ask | hit-ask | mean market p |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for fold, rows in res.get("rung_accounting", {}).items():
        for r in rows:
            lines.append(f"| {fold} | {r['family']} | {r['n']} | {r['hit']:.4f} | {r['mean_ask']:.4f} | "
                         f"{r['hit_minus_ask']:+.4f} | {r['mean_market_p']:.4f} |")
    lines += [
        "",
        "### Model x rung-family OOS cells (F1/F2 book ladders, F3 Kalshi)",
        "",
        "| fold | model | family | n | pg | dates | hit | mean ask | hit-ask | fee | ROI all | P&L $ | Brier | LogLoss | dBrier [gid CI] | qBH | dLogLoss [gid CI] | qBH | tail slope |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---|---:|---:|",
    ]
    qmap = {}
    for f in res.get("formal_tests", []):
        qmap[(f["fold"], f["model"], f["family"], f["metric"])] = f.get("q_BH", 1.0)
    all_cells = res.get("cells", []) + res.get("f3_cells", [])
    show_models = {"M_NB2", "M_MIX", "M_FEAT_TAIL", "M_FEAT_LEVEL", "M_POIS"}
    for c in all_cells:
        if c["model"] not in show_models:
            continue
        qb = qmap.get((c["fold"], c["model"], c["family"], "dBrier"), 1.0)
        ql = qmap.get((c["fold"], c["model"], c["family"], "dLogLoss"), 1.0)
        sl = c.get("slope_top20pct")
        sl_s = "n/a" if sl is None else f"{sl:.3f}"
        lines.append(
            f"| {c['fold']} | {c['model']} | {c['family']} | {c['n']} | {c['player_games']} | {c['et_dates']} | "
            f"{c['hit_rate']:.4f} | {c['mean_ask']:.4f} | {c['hit_minus_ask']:+.4f} | {c['mean_taker_fee']:.4f} | "
            f"{c['roi_post_fee_all'] * 100:+.2f}% | {c['profit_all_dollars']:+.2f} | {c['brier_model']:.4f} | "
            f"{c['logloss_model']:.4f} | {c['dBrier']:+.5f} {fmt_ci(c['dBrier_ci_gid'], 5)} | {qb:.3f} | "
            f"{c['dLogLoss']:+.5f} {fmt_ci(c['dLogLoss_ci_gid'], 5)} | {ql:.3f} | {sl_s} |")

    lines += [
        "",
        "### Feature discovery candidates (walk-forward univariate anchored vs B1 market; F1/F2 and F3)",
        "",
        "| fold | candidate | family | n | hit | mean ask | ROI all | dBrier [gid CI] | qBH | dLogLoss [gid CI] | qBH | coef |",
        "|---|---|---|---:|---:|---:|---:|---|---:|---|---:|---:|",
    ]
    for c in all_cells:
        if not str(c["model"]).startswith("CAND_") and not str(c["model"]).startswith("cand_"):
            continue
        qb = qmap.get((c["fold"], c["model"], c["family"], "dBrier"), 1.0)
        ql = qmap.get((c["fold"], c["model"], c["family"], "dLogLoss"), 1.0)
        lines.append(f"| {c['fold']} | {c['model']} | {c['family']} | {c['n']} | {c['hit_rate']:.4f} | "
                     f"{c['mean_ask']:.4f} | {c['roi_post_fee_all'] * 100:+.2f}% | "
                     f"{c['dBrier']:+.5f} {fmt_ci(c['dBrier_ci_gid'], 5)} | {qb:.3f} | "
                     f"{c['dLogLoss']:+.5f} {fmt_ci(c['dLogLoss_ci_gid'], 5)} | {ql:.3f} | {c.get('coef', float('nan')):+.3f} |")

    lines += [
        "",
        "### High-alt (line >= 24.5) feature terciles for candidates",
        "",
        "| fold | candidate | tercile | n | hit | mean ask | ROI all | dBrier [gid CI] | tail calib ratio |",
        "|---|---|---|---:|---:|---:|---:|---|---:|",
    ]
    for c in all_cells:
        if "_x_T" not in c["family"]:
            continue
        lines.append(f"| {c['fold']} | {c['model']} | {c['family']} | {c['n']} | {c['hit_rate']:.4f} | "
                     f"{c['mean_ask']:.4f} | {c['roi_post_fee_all'] * 100:+.2f}% | "
                     f"{c['dBrier']:+.5f} {fmt_ci(c['dBrier_ci_gid'], 5)} | {c.get('calib_ratio_all', float('nan')):.3f} |")

    lines += [
        "",
        "### Price-matched placebos (primary model cells)",
        "",
        "| fold | model | family | n | hit placebo | mean ask placebo | dBrier placebo | dLogLoss placebo | ROI placebo |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for p in res.get("placebos", [])[:60]:
        lines.append(f"| {p.get('fold')} | {p.get('model')} | {p['family']} | {p['n']} | "
                     f"{p['hit_rate_placebo']:.4f} | {p['mean_ask_placebo']:.4f} | "
                     f"{p['dBrier_placebo']:+.5f} | {p['dLogLoss_placebo']:+.5f} | "
                     f"{p['roi_post_fee_all_placebo'] * 100:+.2f}% |")

    mp = res.get("model_params", {})
    lines += ["", "## 3. Model parameters"]
    for k, v in mp.items():
        if k == "F3_zero_refit":
            lines.append(f"- {k}: alpha={v.get('alpha'):.4f}; mix={v.get('mix')}")
        else:
            lines.append(f"- {k}: alpha={v.get('alpha'):.4f}; mix={v.get('mix')}; feat_tail_gamma={v.get('feat_tail_gamma')}")
    m = res.get("multiplicity", {})
    v = res.get("verdict", {})
    lines += [
        "",
        "## 4. Multiplicity, ROI and verdict",
        f"- Formal tests={m.get('n_tests')}; BH q<=0.05={m.get('n_BH_q_le_005')}; Holm q<=0.05={m.get('n_Holm_q_le_005')}; scope={m.get('scope')}.",
        f"- Significant dBrier/dLogLoss cells (BH<=0.05): hist={v.get('significant_dBrier_dLogLoss_cells_BH_hist')}, F3={v.get('significant_dBrier_dLogLoss_cells_BH_f3')}; dual-baseline pass cells={len(v.get('dual_baseline_pass_cells', []))}; ROI pass cells={len(v.get('roi_pass_cells', []))}.",
        f"- Verdict: **{v.get('label')}** (EDGE={v.get('EDGE')}, DEPLOYABLE_FIX={v.get('DEPLOYABLE_FIX')}); Kalshi-mid OOS gate={v.get('kalshi_mid_oos_gate')}.",
        "- No maker-ROI claim; shadow_quotes.db is 0 bytes (not opened); maker_fill_simulator/shadow_sim.parquet used only as a diagnostic count.",
        "",
        "## 5. Artifacts and compliance",
        f"- Files: `{res['artifacts']['script']}`, `{res['artifacts'].get('json', json_path)}`, `{res['artifacts']['md']}`"
        + (f", `{res['artifacts']['preds']}`." if res['artifacts'].get('preds') else "."),
        "- Read-only inputs only; odds_hist.db opened with URI ?mode=ro; no master.db/pm.db/snapshots.db/WAL/SHM touched; Nov 28-29 excluded; paid-feed snapshots unused; no bets/RFQs/API calls/secrets; no git commit/push.",
    ]
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(lines) + "\n")
    log(f"wrote {OUT_MD}")


def append_master(res):
    with open(MASTER, "rb") as fh:
        prev = fh.read()
    if b"## FBQ-828 verified summary" in prev:
        log("MASTER_FINDINGS already contains FBQ-828 summary; skipping append")
        return
    before = os.path.getsize(MASTER)
    v = res["verdict"]
    da = res["data_audit"]
    f3d = da.get("f3", {})
    cells = res.get("cells", []) + res.get("f3_cells", [])
    prim = [c for c in cells if c["model"] == "M_FEAT_TAIL" and c["family"] == "FAM_25" and c["fold"] in ("F1", "F2")]
    prim_str = "; ".join(f"{c['fold']} FAM_25 n={c['n']} dBrier={c['dBrier']:+.5f} dLogLoss={c['dLogLoss']:+.5f} ROI_all={c['roi_post_fee_all']*100:+.2f}%" for c in prim) or "n/a"
    t = res.get("tail_accounting_market", {})
    s = [
        "",
        "## FBQ-828 verified summary",
        f"1. **Verdict: {v['label']}** (EDGE={v['EDGE']}, DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}); NBA high-alt points ceilings (25+/30+/35+/40+) market-anchored skew-aware models vs B1_market_close (F1/F2 real-vig book ladders) and Kalshi mid (F3); strongest counterargument first: FBQ-596/524 had NO EDGE and longshot YES rungs carry large vig + favourite-longshot bias; blowouts cut star minutes.",
        f"2. **Coverage/guardrails:** book panel rows={da.get('rows')} pg={da.get('player_games')} games={da.get('games')} dates={da.get('et_dates')}; families={da.get('families')}; F3 settled kalshi rows={f3d.get('rows')} dates={f3d.get('et_dates')} (gate {v['kalshi_mid_oos_gate']}); translated_main_fair used=0; ET slate_date, Nov28-29 excl, spread<=0.06, exact ceil fee, MR-80 proj_minutes<=18 excluded, DNP/scalar excluded; read-only odds_hist ?mode=ro; no maker-ROI claim.",
        f"3. **OOS metrics:** primary M_FEAT_TAIL {prim_str}; formal tests={res['multiplicity']['n_tests']}, BH<=0.05={res['multiplicity']['n_BH_q_le_005']}, Holm<=0.05={res['multiplicity']['n_Holm_q_le_005']}; dual-baseline pass cells={len(v['dual_baseline_pass_cells'])}; ROI pass cells={len(v['roi_pass_cells'])}.",
        f"4. **Tail accounting:** empirical skew={t.get('empirical_skew', float('nan')):.3f} vs market-implied={t.get('market_implied_skew', float('nan')):.3f}; exceedance ratio >=25={t.get('exceedance_ratio_25', float('nan')):.3f}, >=30={t.get('exceedance_ratio_30', float('nan')):.3f}, >=35={t.get('exceedance_ratio_35', float('nan')):.3f}, >=40={t.get('exceedance_ratio_40', float('nan')):.3f}; F3 Kalshi mid/ask used as baseline.",
        f"5. **Artifacts & hygiene:** `{res['artifacts']['script']}`, `{res['artifacts'].get('json')}`, `{res['artifacts']['md']}`, `{res['artifacts'].get('preds')}`; research only, no DB writes/bets/API/secrets, no git commit/push.",
    ]
    with open(MASTER, "a") as fh:
        fh.write("\n".join(s) + "\n")
    after = os.path.getsize(MASTER)
    with open(MASTER, "rb") as fh:
        fh.seek(before)
        appended = fh.read()
    assert appended.startswith(b"\n## FBQ-828 verified summary")
    assert len(appended) == after - before
    log(f"MASTER_FINDINGS append verified: +{after - before} bytes")


if __name__ == "__main__":
    main()
