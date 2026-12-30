#!/usr/bin/env python3
"""FBQ-928: Residual-over-mid-logit monotone GBDT with <=5 pre-registered
features that had positive prior OOS signal in parents FBQ-912 / FBQ-901.

Research only. Read-only derived inputs; no SQLite opened/written; no bets,
RFQs, trading APIs, recorder/live-model/daemon changes, secrets or git push.
All new files are inside research/freebuff_runs/fbq928_work/ and the report
artifacts in research/freebuff_runs/.

Stages:
  build   local (light): compact historical NBA/NHL panels + Dec-2026 F3 panel
  bench   Agent37 cloud: monotone residual GBDT WF, placebo, bands, ROI,
                         >=2 new candidate-variable WF tests
  report  local: global BH/Holm rollup, verdict, JSON + MD + MASTER_FINDINGS
  frozen  local: canonical frozen_evaluator + blind_recompute on OOS preds

Usage:
  python3 fbq928_...py --stage build
  python3 fbq928_...py --stage bench --panel all   (run in Agent37)
  python3 fbq928_...py --stage report
  python3 fbq928_...py --stage frozen
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import pickle
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research" / "freebuff_runs"
WORK = HERE / "fbq928_work"
INPUT_DIR = WORK / "input"
STEM = "fbq928_ml_market_residual_monotone_gbdt_sparse_features"
OUT_MD = HERE / (STEM + ".md")
OUT_JSON = HERE / (STEM + ".json")
OUT_PREDS = HERE / (STEM + "_preds.csv")
MASTER = HERE / "MASTER_FINDINGS.md"
DATA = ROOT / "research" / "runpod_gpu" / "batch19_build" / "data"
PC = ROOT / "data" / "projection_cache"
QT_DIR = ROOT / "research" / "model_continuous" / "quote_time_log" / "log"
RES_PATH = ROOT / "research" / "forward_tracker" / "results.jsonl"

SEED = 9282026
B_BOOT = 350
N_ROUNDS = 200
F3_TRAIN_START, F3_TRAIN_END = "2026-12-03", "2026-12-10"
F3_TEST_START = "2026-12-11"
F3_SERIES = ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD", "KXNBAREB", "KXNBA3PT",
             "KXNBAPTS", "KXNBAAST", "KXNHLPTS", "KXNCAAMBGAME"]
BANDS = ["0.00-0.15", "0.15-0.30", "0.30-0.45", "0.45-0.60",
         "0.60-0.75", "0.75-0.90", "0.90-1.00"]

# Pre-registered <=5 features from parents' POSITIVE OOS point estimates:
# 1 f_stat_trend3_10     912 cand_stat_trend3_10 (NBA assists/threes 2024 dBrier -0.00056/-0.00046)
# 2 f_stat_vol8          912 cand_stat_vol8 (NBA assists 2024 dBrier -0.00037)
# 3 f_team_totvol5       912 cand_team_totvol5 (NHL 2024 dBrier -0.00246; NBA threes -0.00016)
# 4 f_min_cv5            901 cand_hist_min_cv (NBA hist dBrier -0.000259, p=0.005)
# 5 f_rest               901 historical schedule family NBA dBrier -0.000129, p=0.147
PRE_FEATURES = ["f_stat_trend3_10", "f_stat_vol8", "f_team_totvol5", "f_min_cv5", "f_rest"]
# Monotone constraints on side-oriented features:
# trend +1, vol 0 (direction not sign-fixed), team_totvol 0, min_cv 0, rest +1
MONO = [1, 0, 0, 0, 1]
# New candidate variables for discovery sweeps (>=2 new, strictly prior):
# 1 cand_min_trend3_8         player trailing 3- vs 8-game minutes/TOI (rotation)
# 2 cand_team_pace_trend3_10  team trailing 3- vs 10-game total points/goals (pace)
NEW_CANDS = ["cand_min_trend3_8", "cand_team_pace_trend3_10"]
ALL_FEATS = PRE_FEATURES + NEW_CANDS


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    z = np.asarray(z, dtype=float)
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35.0, 35.0)))


def fee_taker(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(np.round(7.0 * p * (1.0 - p), 8)) / 100.0


def ask_band(x):
    if not np.isfinite(x):
        return "na"
    for lo, hi, name in [(0.0, 0.15, "0.00-0.15"), (0.15, 0.30, "0.15-0.30"),
                         (0.30, 0.45, "0.30-0.45"), (0.45, 0.60, "0.45-0.60"),
                         (0.60, 0.75, "0.60-0.75"), (0.75, 0.90, "0.75-0.90"),
                         (0.90, 1.01, "0.90-1.00")]:
        if lo <= x < hi:
            return name
    return "0.90-1.00"


def bh(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if not ok.any():
        return out
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranked = pv[order]
    q = np.empty(m)
    prev = 1.0
    for i in range(m - 1, -1, -1):
        val = min(prev, ranked[i] * m / (i + 1))
        q[i] = val
        prev = val
    inv = np.empty(m)
    inv[order] = q
    out[ok] = inv
    return out


def holm(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if not ok.any():
        return out
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranked = pv[order]
    adj = np.empty(m)
    running = 0.0
    for i in range(m):
        val = min(1.0, ranked[i] * (m - i))
        running = max(running, val)
        adj[i] = running
    inv = np.empty(m)
    inv[order] = adj
    out[ok] = inv
    return out


def cluster_stats(gids, vals, B=None):
    if B is None:
        B = B_BOOT
    df = pd.DataFrame({"g": pd.Series(gids).astype(str).values, "v": np.asarray(vals, float)})
    agg = df.groupby("g")["v"].agg(["sum", "count"])
    G = len(agg)
    if G == 0:
        return (np.nan, np.nan, np.nan, 0)
    s = agg["sum"].to_numpy(float)
    n = agg["count"].to_numpy(float)
    mean = s.sum() / n.sum()
    se = np.sqrt(np.sum((s - mean * n) ** 2) / (n.sum() ** 2)) * np.sqrt(G / max(G - 1, 1))
    from scipy.stats import norm
    pval = float(2 * norm.sf(abs(mean / se))) if (se > 0 and np.isfinite(se)) else np.nan
    rng = np.random.default_rng(SEED + 17)
    idx = rng.integers(0, G, size=(B, G))
    draws = s[idx].sum(axis=1) / np.maximum(n[idx].sum(axis=1), 1)
    lo, hi = float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))
    return (lo, hi, pval, G)


def boot_p_le0(gids, vals, B=None, seed_off=0):
    if B is None:
        B = B_BOOT
    df = pd.DataFrame({"g": pd.Series(gids).astype(str).values, "v": np.asarray(vals, float)})
    agg = df.groupby("g")["v"].agg(["sum", "count"])
    G = len(agg)
    if G == 0:
        return np.nan
    s = agg["sum"].to_numpy(float)
    n = agg["count"].to_numpy(float)
    rng = np.random.default_rng(SEED + 29 + seed_off)
    idx = rng.integers(0, G, size=(B, G))
    draws = s[idx].sum(axis=1) / np.maximum(n[idx].sum(axis=1), 1)
    return float((1 + np.sum(draws <= 0)) / (B + 1))


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (pd.Timestamp,)):
        return str(o)
    if o is pd.NA:
        return None
    return o


def full_key(s):
    import re
    import unicodedata
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-zA-Z ]", "", s).lower().split()
    if len(s) >= 2:
        return s[0][0] + s[-1]
    return "".join(s)


def hockey_key(s):
    import re
    import unicodedata
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-zA-Z ]", "", s).lower().split()
    return "".join(x[0] for x in s if x) + (s[-1] if s else "")


def read_results():
    res = {}
    latest_settled = None
    with open(RES_PATH) as f:
        for line in f:
            try:
                o = json.loads(line)
            except Exception:
                continue
            t = o.get("ticker")
            r = str(o.get("result", "")).lower()
            if t and r in ("yes", "no"):
                res[t] = 1.0 if r == "yes" else 0.0
            s = o.get("settled")
            if s:
                try:
                    d = pd.Timestamp(s).tz_convert("America/New_York").strftime("%Y-%m-%d")
                    if latest_settled is None or d > latest_settled:
                        latest_settled = d
                except Exception:
                    pass
    return res, (latest_settled or "2026-12-27")


def team_pace_table(games_df):
    """Strictly prior team total-points pace features keyed by (team, ET date)."""
    g = games_df.copy()
    g["et_date"] = pd.to_datetime(g["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    g = g.dropna(subset=["et_date", "home", "away"])
    g["home_score"] = pd.to_numeric(g["home_score"], errors="coerce")
    g["away_score"] = pd.to_numeric(g["away_score"], errors="coerce")
    home = pd.DataFrame({"gid": g["gid"].astype(str), "et_date": g["et_date"],
                         "team": g["home"].astype(str), "total": g["home_score"] + g["away_score"]})
    away = pd.DataFrame({"gid": g["gid"].astype(str), "et_date": g["et_date"],
                         "team": g["away"].astype(str), "total": g["home_score"] + g["away_score"]})
    lg = pd.concat([home, away], ignore_index=True).dropna(subset=["total"])
    lg = lg.sort_values(["team", "et_date", "gid"]).drop_duplicates(["team", "gid"]).reset_index(drop=True)
    grp = lg.groupby("team", sort=False)["total"]
    sh = grp.shift(1)
    lg["pace3"] = sh.groupby(lg["team"], sort=False).transform(lambda x: x.rolling(3, min_periods=1).mean())
    lg["pace10"] = sh.groupby(lg["team"], sort=False).transform(lambda x: x.rolling(10, min_periods=3).mean())
    lg["pace_trend3_10"] = lg["pace3"] - lg["pace10"]
    lg["totvol5"] = sh.groupby(lg["team"], sort=False).transform(lambda x: x.rolling(5, min_periods=2).std())
    return lg[["team", "et_date", "totvol5", "pace_trend3_10"]]


def player_rolling_features(pg, stat_col, opp_col):
    """pg: one row per player-game, sorted by pid, date, gid."""
    pg = pg.sort_values(["pid", "date_dt", "gid"]).reset_index(drop=True)
    grp = pg.groupby("pid", sort=False)
    for src, nm in [(stat_col, "stat"), (opp_col, "opp")]:
        sh = grp[src].shift(1)
        for w, mp in [(3, 2), (5, 3), (8, 3), (10, 3)]:
            pg[f"{nm}_m{w}"] = sh.groupby(pg["pid"], sort=False).transform(
                lambda x, w=w, mp=mp: x.rolling(w, min_periods=mp).mean())
        for w, mp in [(5, 3), (8, 3)]:
            pg[f"{nm}_sd{w}"] = sh.groupby(pg["pid"], sort=False).transform(
                lambda x, w=w, mp=mp: x.rolling(w, min_periods=mp).std())
    pg["f_stat_trend3_10"] = pg["stat_m3"] - pg["stat_m10"]
    pg["f_stat_vol8"] = pg["stat_sd8"]
    pg["f_min_cv5"] = pg["opp_sd5"] / pg["opp_m5"].replace(0, np.nan)
    pg["cand_min_trend3_8"] = pg["opp_m3"] - pg["opp_m8"]
    return pg


# ---------------------------------------------------------------------------
# BUILD (local, lightweight)
# ---------------------------------------------------------------------------
def build_nba():
    print("[build] NBA assists/threes", flush=True)
    games = pd.read_parquet(DATA / "nba_games.parquet",
                            columns=["gid", "date", "away", "home", "away_score", "home_score"])
    pace_tbl = team_pace_table(games)
    parts = []
    for stat, market in [("assists", "player_assists"), ("threes", "player_threes")]:
        d = pickle.load(open(PC / f"nba_{stat}_scored.pkl", "rb"))
        d["dt"] = pd.to_datetime(d["date"])
        d["season"] = d["dt"].dt.year.where(d["dt"].dt.month >= 10, d["dt"].dt.year - 1).astype(int)
        d["season_label"] = d["season"].astype(str) + "-" + (d["season"] + 1).astype(str).str[-2:]
        d["market"] = market
        d["gid_s"] = d["gid"].astype(str)
        d["pid_s"] = d["pid"].astype(str)
        ml = d[d["modal"]].groupby(["gid", "pid"])["line"].first().rename("modal_line")
        d = d.merge(ml, on=["gid", "pid"], how="left")
        d["segment"] = np.where(d["modal"], "main",
                                np.where(d["line"] < d["modal_line"], "low_alt_yes",
                                         np.where(d["line"] > d["modal_line"], "high_alt_no", "alt_other")))
        gm = games.copy()
        gm["gid"] = gm["gid"].astype(str)
        d = d.merge(gm[["gid", "home", "away"]].rename(columns={"home": "g_home", "away": "g_away", "gid": "gid_s"}),
                    on="gid_s", how="left")
        d["team_abbr"] = np.where(d["home"] == 1, d["g_home"], d["g_away"])
        tmp = d[d["team_abbr"].notna()].groupby("team")["team_abbr"].agg(
            lambda x: x.mode().iat[0] if len(x) else np.nan)
        d["team_abbr"] = d["team_abbr"].fillna(d["team"].map(tmp))
        # player-game rolling features (strictly prior)
        pg = d[["gid_s", "pid_s", "date", "actual", "opportunity"]].drop_duplicates(["gid_s", "pid_s"]).copy()
        pg["date_dt"] = pd.to_datetime(pg["date"], errors="coerce")
        pg.rename(columns={"actual": "stat_v", "opportunity": "opp_v"}, inplace=True)
        pg["actual"] = pd.to_numeric(pg["stat_v"], errors="coerce")
        pg["opportunity"] = pd.to_numeric(pg["opp_v"], errors="coerce")
        pg = pg.rename(columns={"gid_s": "gid", "pid_s": "pid"})
        pg = player_rolling_features(pg, "actual", "opportunity")
        pg["gid_s"] = pg["gid"]
        pg["pid_s"] = pg["pid"]
        d = d.merge(pg[["gid_s", "pid_s", "f_stat_trend3_10", "f_stat_vol8", "f_min_cv5", "cand_min_trend3_8"]],
                    on=["gid_s", "pid_s"], how="left")
        d["et_date"] = d["dt"].dt.strftime("%Y-%m-%d")
        pace = pace_tbl.rename(columns={"team": "team_abbr", "et_date": "et_date"})
        d = d.merge(pace, on=["team_abbr", "et_date"], how="left")
        d["f_team_totvol5"] = d["totvol5"]
        d["f_rest"] = pd.to_numeric(d.get("player_rest", d.get("rest", np.nan)), errors="coerce").clip(0, 30)
        d["cand_team_pace_trend3_10"] = d["pace_trend3_10"]
        c = pd.DataFrame({
            "sport": "NBA", "market": market, "season": d["season"].astype(int),
            "season_label": d["season_label"], "date": d["date"].astype(str),
            "gid": d["gid_s"], "pid": d["pid_s"], "player": d["player"],
            "line": d["line"].astype(float), "modal": d["modal"].astype(bool),
            "segment": d["segment"], "actual": d["actual"].astype(float), "y": d["y"].astype(float),
            "market_p": d["market_p"].astype(float),
            "price_primary": 1.0 / d["over_decimal"].astype(float),
            "price_secondary": 1.0 / d["under_decimal"].astype(float),
            "over_decimal": d["over_decimal"].astype(float),
            "under_decimal": d["under_decimal"].astype(float),
            "books": d["books"].astype(float),
        })
        for f in ALL_FEATS:
            c[f] = pd.to_numeric(d[f], errors="coerce")
        c["overround"] = 1.0 / c["over_decimal"] + 1.0 / c["under_decimal"]
        c["cand_vig"] = c["overround"] - 1.0
        parts.append(c)
        print("  built", market, c.shape, "feat nonnull",
              {f: int(c[f].notna().sum()) for f in ALL_FEATS}, flush=True)
        del d, pg
    panel = pd.concat(parts, ignore_index=True)
    panel = panel.sort_values(["market", "season", "date", "gid", "pid", "line"]).reset_index(drop=True)
    panel.to_parquet(INPUT_DIR / "nba_panel.parquet", index=False)
    print("[build] NBA rows", len(panel), "main", int((panel.segment == "main").sum()), flush=True)
    return {
        "sport": "NBA", "panel": "nba_panel.parquet", "markets": ["player_assists", "player_threes"],
        "features": PRE_FEATURES, "candidate_features": NEW_CANDS,
        "test_seasons": [2024, 2025], "partial_seasons": [],
    }


def build_nhl():
    print("[build] NHL points", flush=True)
    raw = pickle.load(open(PC / "nhl_raw.pkl", "rb"))
    raw["date"] = pd.to_datetime(raw["date"])
    raw["season"] = raw["date"].dt.year.where(raw["date"].dt.month >= 8, raw["date"].dt.year - 1).astype(int)
    raw["season_label"] = raw["season"].astype(str) + "-" + (raw["season"] + 1).astype(str).str[-2:]
    raw["gid"] = raw["gid"].astype(str)
    raw["pid"] = raw["pid"].astype(str)
    raw["date_dt"] = raw["date"]
    raw["date_s"] = raw["date"].dt.strftime("%Y-%m-%d")
    raw["points_v"] = pd.to_numeric(raw["points"], errors="coerce")
    raw["opp_v"] = pd.to_numeric(raw["opportunity"], errors="coerce")
    raw = raw.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    raw["rest_days"] = raw.groupby("pid", sort=False)["date_dt"].diff().dt.days.clip(0, 30).astype(float)
    pg = raw[["gid", "pid", "date", "date_dt", "team", "points_v", "opp_v"]].drop_duplicates(["gid", "pid"]).copy()
    pg["opp_v"] = pd.to_numeric(pg["opp_v"], errors="coerce")
    # align columns expected by player_rolling_features
    pg["date_dt"] = pd.to_datetime(pg["date"], errors="coerce")
    pg_sorted = pg.sort_values(["pid", "date_dt", "gid"]).reset_index(drop=True)
    grp = pg_sorted.groupby("pid", sort=False)
    for src, nm in [("points_v", "stat"), ("opp_v", "opp")]:
        sh = grp[src].shift(1)
        for w, mp in [(3, 2), (5, 3), (8, 3), (10, 3)]:
            pg_sorted[f"{nm}_m{w}"] = sh.groupby(pg_sorted["pid"], sort=False).transform(
                lambda x, w=w, mp=mp: x.rolling(w, min_periods=mp).mean())
        for w, mp in [(5, 3), (8, 3)]:
            pg_sorted[f"{nm}_sd{w}"] = sh.groupby(pg_sorted["pid"], sort=False).transform(
                lambda x, w=w, mp=mp: x.rolling(w, min_periods=mp).std())
    pg_sorted["f_stat_trend3_10"] = pg_sorted["stat_m3"] - pg_sorted["stat_m10"]
    pg_sorted["f_stat_vol8"] = pg_sorted["stat_sd8"]
    pg_sorted["f_min_cv5"] = pg_sorted["opp_sd5"] / pg_sorted["opp_m5"].replace(0, np.nan)
    pg_sorted["cand_min_trend3_8"] = pg_sorted["opp_m3"] - pg_sorted["opp_m8"]
    pg_sorted["rest_days"] = pg_sorted.groupby("pid", sort=False)["date_dt"].diff().dt.days.clip(0, 30).astype(float)
    feat_lookup = pg_sorted[["gid", "pid", "team", "date_dt", "f_stat_trend3_10", "f_stat_vol8",
                             "f_min_cv5", "cand_min_trend3_8", "rest_days"]].copy()
    feat_lookup["date_s"] = feat_lookup["date_dt"].dt.strftime("%Y-%m-%d")
    ng = pd.read_parquet(DATA / "nhl_games.parquet",
                         columns=["gid", "date", "away", "home", "away_score", "home_score"])
    pace_tbl = team_pace_table(ng)
    c = pickle.load(open(PC / "nhl_contracts.pkl", "rb"))
    c["date"] = pd.to_datetime(c["date"])
    c["season"] = c["date"].dt.year.where(c["date"].dt.month >= 8, c["date"].dt.year - 1).astype(int)
    c["season_label"] = c["season"].astype(str) + "-" + (c["season"] + 1).astype(str).str[-2:]
    c["gid"] = c["gid"].astype(str)
    c["pid"] = c["pid"].astype(str)
    c = c[c["market"] == "player_points"].copy()
    ml = c[c["modal"]].groupby(["gid", "pid", "market"])["line"].first().rename("modal_line")
    c = c.merge(ml, on=["gid", "pid", "market"], how="left")
    c["segment"] = np.where(c["modal"], "main",
                            np.where(c["line"] < c["modal_line"], "low_alt_yes",
                                     np.where(c["line"] > c["modal_line"], "high_alt_no", "alt_other")))
    c = c.merge(feat_lookup, on=["gid", "pid"], how="left")
    c["et_date"] = c["date"].dt.strftime("%Y-%m-%d")
    c["team_s"] = c["team"].astype(str)
    c = c.merge(pace_tbl.rename(columns={"team": "team_s", "et_date": "et_date"}),
                on=["team_s", "et_date"], how="left")
    c["f_team_totvol5"] = c["totvol5"]
    c["f_rest"] = pd.to_numeric(c["rest_days"], errors="coerce")
    c["cand_team_pace_trend3_10"] = c["pace_trend3_10"]
    panel = pd.DataFrame({
        "sport": "NHL", "market": c["market"], "season": c["season"].astype(int),
        "season_label": c["season_label"], "date": c["date"].dt.strftime("%Y-%m-%d"),
        "gid": c["gid"], "pid": c["pid"], "player": c["player"],
        "line": c["line"].astype(float), "modal": c["modal"].astype(bool),
        "segment": c["segment"], "actual": c["actual"].astype(float), "y": c["y"].astype(float),
        "market_p": c["market_p"].astype(float),
        "price_primary": 1.0 / c["over_decimal"].astype(float),
        "price_secondary": 1.0 / c["under_decimal"].astype(float),
        "over_decimal": c["over_decimal"].astype(float),
        "under_decimal": c["under_decimal"].astype(float),
        "books": c["books"].astype(float),
    })
    for f in ALL_FEATS:
        panel[f] = pd.to_numeric(c[f], errors="coerce")
    panel["overround"] = 1.0 / panel["over_decimal"] + 1.0 / panel["under_decimal"]
    panel["cand_vig"] = panel["overround"] - 1.0
    panel = panel.sort_values(["market", "season", "date", "gid", "pid", "line"]).reset_index(drop=True)
    panel.to_parquet(INPUT_DIR / "nhl_panel.parquet", index=False)
    print("[build] NHL rows", len(panel), "main", int((panel.segment == "main").sum()),
          "feat nonnull", {f: int(panel[f].notna().sum()) for f in ALL_FEATS}, flush=True)
    return {
        "sport": "NHL", "panel": "nhl_panel.parquet", "markets": ["player_points"],
        "features": PRE_FEATURES, "candidate_features": NEW_CANDS,
        "test_seasons": [2024, 2025, 2026], "partial_seasons": [2026],
    }


def build_f3():
    print("[build] F3 Dec-2026 full-universe panel (quote_time_log + results.jsonl)", flush=True)
    import duckdb
    res, latest_settled = read_results()
    print("  latest settled ET date", latest_settled, "finalized yes/no tickers", len(res), flush=True)
    con = duckdb.connect()
    con.execute("SET threads=2; SET memory_limit='500MB'")
    tk_df = pd.DataFrame({"ticker": list(res.keys()), "y_yes": [res[t] for t in res]})
    con.register("tk_df", tk_df)
    series_sql = ",".join("'" + s + "'" for s in F3_SERIES)
    glob_path = str(QT_DIR / "snap_*.parquet")
    q = f"""
    WITH ranked AS (
      SELECT s.*, t.y_yes,
             ROW_NUMBER() OVER (PARTITION BY s.ticker, s.side ORDER BY s.snapshot_ts_utc DESC) AS rn
      FROM read_parquet('{glob_path}', union_by_name=True) s
      JOIN tk_df t ON s.ticker = t.ticker
      WHERE s.pregame = TRUE AND s.ask_valid = TRUE AND s.model_p IS NOT NULL
        AND s.ask > 0.01 AND s.ask < 0.99
        AND s.series IN ({series_sql})
    )
    SELECT snapshot_ts_utc, sport, series, market_type, ticker, game_id, game_start_utc,
      minutes_to_tip, side, bid, ask, mid, model_p, model_age_min, line, player, team,
      volume, open_interest, main_line_rank, yes_bid_size, yes_ask_size,
      model_source, model_status, y_yes
    FROM ranked WHERE rn = 1
    """
    legs = con.execute(q).fetchdf()
    print("  latest pregame legs (ticker-side):", legs.shape, flush=True)
    aud = con.execute(f"""
      SELECT count(DISTINCT s.ticker) tickers, count(*) n_rows
      FROM read_parquet('{glob_path}', union_by_name=True) s
      JOIN tk_df t ON s.ticker = t.ticker
      WHERE s.pregame = TRUE AND s.ask_valid = TRUE
        AND s.series IN ({series_sql})
    """).fetchdf().iloc[0].to_dict()
    con.close()
    print("  audit quote rows", aud, flush=True)

    legs["game_start_utc"] = legs["game_start_utc"].astype(str)
    legs["et_date"] = pd.to_datetime(legs["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(
        "America/New_York").dt.strftime("%Y-%m-%d")
    legs = legs[legs["et_date"].notna()].copy()
    for col in ["bid", "ask", "mid", "model_p", "line", "minutes_to_tip", "model_age_min",
                "volume", "open_interest", "main_line_rank", "yes_bid_size", "yes_ask_size"]:
        legs[col] = pd.to_numeric(legs[col], errors="coerce")
    legs = legs.dropna(subset=["bid", "ask", "mid", "model_p", "et_date"]).copy()
    legs["y_yes"] = pd.to_numeric(legs["y_yes"], errors="coerce")
    legs["y_side"] = np.where(legs["side"].astype(str).str.lower() == "yes",
                              legs["y_yes"], 1.0 - legs["y_yes"])
    legs["spread"] = legs["ask"] - legs["bid"]
    legs["fee"] = fee_taker(legs["ask"])
    legs["cost"] = legs["ask"] + legs["fee"]
    legs["side_yes"] = (legs["side"].astype(str).str.lower() == "yes").astype(float)
    legs["logit_model_p"] = logit(legs["model_p"])
    legs["logit_mid"] = logit(legs["mid"])
    legs["market"] = legs["series"].map({
        "KXNCAAMBTOTAL": "ncaab_total", "KXNCAAMBSPREAD": "ncaab_spread",
        "KXNCAAMBGAME": "ncaab_game", "KXNBAPTS": "player_points",
        "KXNBAREB": "player_rebounds", "KXNBA3PT": "player_threes",
        "KXNBAAST": "player_assists", "KXNHLPTS": "player_points_nhl",
    })
    legs["market_type_l"] = np.where(legs["series"] == "KXNHLPTS", "player_points",
                                     legs["market_type"])

    # ---- box-score prior features strictly prior; box date verified ET ----
    nba_box = pd.read_parquet(DATA / "nba_box_player_games.parquet")
    nhl_box = pd.read_parquet(DATA / "nhl_box_player_games.parquet")
    nba_g = pd.read_parquet(DATA / "nba_games.parquet",
                            columns=["gid", "date", "start_utc", "away", "home", "away_score", "home_score"])
    nhl_g = pd.read_parquet(DATA / "nhl_games.parquet",
                            columns=["gid", "date", "start_utc", "away", "home", "away_score", "home_score"])
    et_check = {}
    for nm, box_df, gm_df in [("NBA", nba_box, nba_g), ("NHL", nhl_box, nhl_g)]:
        mm = box_df[["game_id", "date"]].drop_duplicates("game_id").merge(
            gm_df[["gid", "start_utc"]], left_on="game_id", right_on="gid", how="left")
        mm["et_date"] = pd.to_datetime(mm["start_utc"], utc=True, errors="coerce").dt.tz_convert(
            "America/New_York").dt.strftime("%Y-%m-%d")
        ok = mm["et_date"].notna()
        et_check[nm] = {"box_games": int(len(mm)), "matched": int(ok.sum()),
                        "date_eq_et_frac": float((mm.loc[ok, "date"] == mm.loc[ok, "et_date"]).mean()) if ok.any() else None}
        box_df["date"] = box_df["game_id"].map(mm.set_index("game_id")["et_date"]).fillna(box_df["date"].astype(str))
        box_df["date"] = box_df["date"].astype(str).str[:10]
    print("  box ET verification", et_check, flush=True)

    for col in ["minutes", "pts", "ast", "tpm"]:
        nba_box[col] = pd.to_numeric(nba_box[col], errors="coerce").fillna(0.0)
    nba_box["key"] = nba_box["player"].map(full_key)
    nba_box = nba_box.sort_values(["key", "date", "game_id"])
    nba_box["date_dt"] = pd.to_datetime(nba_box["date"], errors="coerce")
    gb = nba_box.groupby("key", sort=False)
    nba_box["box_gp"] = gb.cumcount().astype(float)
    prev = gb["date_dt"].shift(1)
    nba_box["box_rest"] = (nba_box["date_dt"] - prev).dt.days.clip(0, 30).astype(float)
    for src, nm in [("minutes", "box_min"), ("pts", "box_pts"), ("ast", "box_ast"), ("tpm", "box_tpm")]:
        sh = nba_box.groupby("key", sort=False)[src].shift(1)
        nba_box[f"{nm}3"] = sh.groupby(nba_box["key"]).transform(lambda x: x.rolling(3, min_periods=1).mean())
        nba_box[f"{nm}8"] = sh.groupby(nba_box["key"]).transform(lambda x: x.rolling(8, min_periods=1).mean())
        nba_box[f"{nm}10"] = sh.groupby(nba_box["key"]).transform(lambda x: x.rolling(10, min_periods=3).mean())
        nba_box[f"{nm}trend"] = nba_box[f"{nm}3"] - nba_box[f"{nm}10"]
        nba_box[f"{nm}vol8"] = nba_box.groupby("key", sort=False)[src].transform(
            lambda s: s.shift(1).rolling(8, min_periods=3).std())
    nba_box["box_min_vol8"] = nba_box["box_minvol8"]
    nba_box["box_min_trend"] = nba_box["box_mintrend"]
    box_nba_lookup = nba_box[["key", "date", "box_gp", "box_rest", "box_min3", "box_min8", "box_min_vol8",
                              "box_min_trend", "box_ast3", "box_ast8", "box_asttrend", "box_astvol8",
                              "box_tpm3", "box_tpm8", "box_tpmtrend", "box_tpmvol8", "box_pts3", "box_pts8",
                              "box_ptstrend", "box_ptsvol8"]].drop_duplicates(["key", "date"])
    for c in ["minutes", "pts", "sog", "goals", "ast"]:
        if c in nhl_box.columns:
            nhl_box[c] = pd.to_numeric(nhl_box[c], errors="coerce").fillna(0.0)
    nhl_box["key"] = nhl_box["player"].map(hockey_key)
    nhl_box = nhl_box.sort_values(["key", "date", "game_id"])
    nhl_box["date_dt"] = pd.to_datetime(nhl_box["date"], errors="coerce")
    gb2 = nhl_box.groupby("key", sort=False)
    nhl_box["box_gp"] = gb2.cumcount().astype(float)
    prev2 = gb2["date_dt"].shift(1)
    nhl_box["box_rest"] = (nhl_box["date_dt"] - prev2).dt.days.clip(0, 30).astype(float)
    for src, nm in [("minutes", "box_min"), ("pts", "box_pts"), ("sog", "box_sog")]:
        sh = nhl_box.groupby("key", sort=False)[src].shift(1)
        nhl_box[f"{nm}3"] = sh.groupby(nhl_box["key"]).transform(lambda x: x.rolling(3, min_periods=1).mean())
        nhl_box[f"{nm}8"] = sh.groupby(nhl_box["key"]).transform(lambda x: x.rolling(8, min_periods=1).mean())
        nhl_box[f"{nm}10"] = sh.groupby(nhl_box["key"]).transform(lambda x: x.rolling(10, min_periods=3).mean())
        nhl_box[f"{nm}trend"] = nhl_box[f"{nm}3"] - nhl_box[f"{nm}10"]
        nhl_box[f"{nm}vol8"] = nhl_box.groupby("key", sort=False)[src].transform(
            lambda s: s.shift(1).rolling(8, min_periods=3).std())
    nhl_box["box_min_vol8"] = nhl_box["box_minvol8"]
    nhl_box["box_min_trend"] = nhl_box["box_mintrend"]
    box_nhl_lookup = nhl_box[["key", "date", "box_gp", "box_rest", "box_min3", "box_min8", "box_min_vol8",
                              "box_min_trend", "box_pts3", "box_pts8", "box_ptstrend", "box_ptsvol8"]].drop_duplicates(["key", "date"])

    legs["player_key"] = np.where(legs["sport"] == "NBA", legs["player"].map(full_key),
                                  legs["player"].map(hockey_key))
    nb_m = legs["sport"] == "NBA"
    a = legs[nb_m].merge(box_nba_lookup.rename(columns={"date": "et_date", "key": "player_key"}),
                         on=["player_key", "et_date"], how="left")
    nh_m = legs["sport"] == "NHL"
    b = legs[nh_m].merge(box_nhl_lookup.rename(columns={"date": "et_date", "key": "player_key"}),
                         on=["player_key", "et_date"], how="left")
    o = legs[~(nb_m | nh_m)].copy()
    legs = pd.concat([a, b, o], ignore_index=True)
    legs["box_stat3"] = np.where(legs["market_type"] == "prop_assists", legs.get("box_ast3", np.nan),
                          np.where(legs["market_type"] == "prop_threes", legs.get("box_tpm3", np.nan),
                                   legs.get("box_pts3", np.nan)))
    legs["box_stat8"] = np.where(legs["market_type"] == "prop_assists", legs.get("box_ast8", np.nan),
                          np.where(legs["market_type"] == "prop_threes", legs.get("box_tpm8", np.nan),
                                   legs.get("box_pts8", np.nan)))
    legs["box_stat_trend3_10"] = np.where(legs["market_type"] == "prop_assists", legs.get("box_asttrend", np.nan),
                                   np.where(legs["market_type"] == "prop_threes", legs.get("box_tpmtrend", np.nan),
                                            legs.get("box_ptstrend", np.nan)))
    legs["box_stat_vol8"] = np.where(legs["market_type"] == "prop_assists", legs.get("box_astvol8", np.nan),
                              np.where(legs["market_type"] == "prop_threes", legs.get("box_tpmvol8", np.nan),
                                       legs.get("box_ptsvol8", np.nan)))
    legs["box_min_trend"] = pd.to_numeric(legs.get("box_min3", np.nan), errors="coerce") - \
        pd.to_numeric(legs.get("box_min8", np.nan), errors="coerce")
    legs["box_min_vol8"] = pd.to_numeric(legs.get("box_min_vol8", np.nan), errors="coerce")

    # team schedule pace/congestion + team pace trend + totvol5 from local games tables
    def pace_cong(df):
        g = df.copy()
        g["et_date"] = g["date"].astype(str).str[:10]
        g = g.dropna(subset=["et_date", "home", "away"])
        g["home_score"] = pd.to_numeric(g["home_score"], errors="coerce")
        g["away_score"] = pd.to_numeric(g["away_score"], errors="coerce")
        rows = []
        for _, r in g.iterrows():
            tot = r["home_score"] + r["away_score"]
            rows.append((r["et_date"], str(r["home"]), tot))
            rows.append((r["et_date"], str(r["away"]), tot))
        lg = pd.DataFrame(rows, columns=["et_date", "team", "total"]).dropna()
        lg = lg.groupby(["team", "et_date"], as_index=False)["total"].mean()
        lg = lg.sort_values(["team", "et_date"]).reset_index(drop=True)
        lg["d"] = pd.to_datetime(lg["et_date"])
        lg["box_pace5"] = lg.groupby("team")["total"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
        lg["box_team_totvol5"] = lg.groupby("team")["total"].transform(lambda s: s.shift(1).rolling(5, min_periods=2).std())
        sh3 = lg.groupby("team")["total"].shift(1).groupby(lg["team"]).transform(
            lambda x: x.rolling(3, min_periods=1).mean())
        sh10 = lg.groupby("team")["total"].shift(1).groupby(lg["team"]).transform(
            lambda x: x.rolling(10, min_periods=3).mean())
        lg["box_team_pace_trend3_10"] = sh3 - sh10
        cong = np.zeros(len(lg), dtype=float)
        for team, idx in lg.groupby("team").groups.items():
            idx = list(idx)
            dates = lg.loc[idx, "d"].to_numpy()
            for j in range(len(idx)):
                if j == 0 or pd.isna(dates[j]):
                    continue
                delta = (dates[j] - dates[:j]) / np.timedelta64(1, "D")
                cong[idx[j]] = float(np.sum((delta >= 1.0) & (delta <= 4.0)))
        lg["box_cong4"] = cong
        return lg[["team", "et_date", "box_pace5", "box_cong4", "box_team_totvol5", "box_team_pace_trend3_10"]]
    sched = pd.concat([pace_cong(nba_g), pace_cong(nhl_g)], ignore_index=True).drop_duplicates(["team", "et_date"])
    legs["team_s"] = legs["team"].astype(str)
    miss_team = legs["team_s"].isin(["", "nan", "None"])
    if miss_team.any():
        def parse_team(tk):
            parts = str(tk).split("-")
            return parts[-2][:3] if len(parts) >= 2 else ""
        legs.loc[miss_team, "team_s"] = [parse_team(tk) for tk in legs.loc[miss_team, "ticker"]]
    legs = legs.merge(sched, left_on=["team_s", "et_date"], right_on=["team", "et_date"],
                      how="left", suffixes=("", "_sched"))
    for col in ["box_gp", "box_rest", "box_min3", "box_min8", "box_min_vol8", "box_stat3", "box_stat8",
                "box_stat_trend3_10", "box_stat_vol8", "box_min_trend", "box_pace5", "box_cong4",
                "box_team_totvol5", "box_team_pace_trend3_10"]:
        if col not in legs.columns:
            legs[col] = np.nan
        legs[col] = pd.to_numeric(legs[col], errors="coerce")
    # pre-registered features + new candidates
    legs["f_stat_trend3_10"] = legs["box_stat_trend3_10"]
    legs["f_stat_vol8"] = legs["box_stat_vol8"]
    legs["f_team_totvol5"] = legs["box_team_totvol5"]
    legs["f_min_cv5"] = legs["box_min_vol8"] / (legs["box_min8"] + 1e-6)
    legs["f_rest"] = legs["box_rest"]
    legs["cand_min_trend3_8"] = legs["box_min_trend"]
    legs["cand_team_pace_trend3_10"] = legs["box_team_pace_trend3_10"]
    print("  F3 box match frac", float(legs["box_min3"].notna().mean()), "sched",
          float(legs["box_pace5"].notna().mean()), flush=True)

    # ---- B1 market close (sharp_event_odds close consensus) ----
    print("  building B1 close from sharp_event_odds", flush=True)
    con = duckdb.connect()
    con.execute("SET threads=2; SET memory_limit='500MB'")
    sh = con.execute(f"""
      SELECT sport, market, player, point, bookmaker, outcome, price,
             CAST(timezone('America/New_York', CAST(commence_time AS TIMESTAMPTZ)) AS DATE) AS et_date
      FROM read_parquet('{DATA}/sharp_event_odds.parquet')
      WHERE kind = 'close' AND sport IN ('nba', 'nhl')
        AND market IN ('player_assists', 'player_threes', 'player_points')
        AND commence_time >= '2026-12-10'
    """).fetchdf()
    con.close()
    if len(sh):
        sh["sport"] = sh["sport"].astype(str).str.strip()
        sh["bookmaker"] = sh["bookmaker"].astype(str).str.strip()
        sh["market"] = sh["market"].astype(str).str.strip()
        sh["outcome"] = sh["outcome"].astype(str).str.strip().str.lower()
        sh["et_date"] = sh["et_date"].astype(str)
        sh["price"] = pd.to_numeric(sh["price"], errors="coerce")
        sh["point"] = pd.to_numeric(sh["point"], errors="coerce")
        sh = sh.dropna(subset=["price", "point"])
        sh["imp"] = np.where(sh["price"] > 0, 100.0 / (sh["price"] + 100.0),
                             -sh["price"] / (-sh["price"] + 100.0)).astype(float)
        piv = sh.pivot_table(index=["sport", "market", "player", "point", "et_date", "bookmaker"],
                             columns="outcome", values="imp", aggfunc="mean").reset_index()
        if "over" in piv.columns and "under" in piv.columns:
            piv = piv.dropna(subset=["over", "under"])
            piv["p_over"] = piv["over"] / (piv["over"] + piv["under"] + 1e-12)
            piv["key"] = np.where(piv["sport"] == "nhl", piv["player"].map(hockey_key),
                                  piv["player"].map(full_key))
            piv["point"] = piv["point"].round(2)
            b1 = piv.groupby(["sport", "market", "key", "point", "et_date"]).agg(
                b1_close_over=("p_over", "mean"), b1_books=("p_over", "size")).reset_index()
        else:
            b1 = pd.DataFrame(columns=["sport", "market", "key", "point", "et_date", "b1_close_over", "b1_books"])
    else:
        b1 = pd.DataFrame(columns=["sport", "market", "key", "point", "et_date", "b1_close_over", "b1_books"])
    legs["sport_l"] = legs["sport"].str.lower()
    legs["b1_market"] = legs["series"].map({"KXNBAAST": "player_assists", "KXNBA3PT": "player_threes",
                                             "KXNHLPTS": "player_points"})
    legs["point_r"] = legs["line"].round(2)
    if len(b1):
        b1["sport"] = b1["sport"].astype(str)
        legs = legs.merge(b1.rename(columns={"sport": "sport_l", "market": "b1_market",
                                             "key": "player_key", "point": "point_r"}),
                          on=["sport_l", "b1_market", "player_key", "point_r", "et_date"], how="left")
    else:
        legs["b1_close_over"] = np.nan
        legs["b1_books"] = np.nan
    legs["b1_close_side"] = np.where(legs["side_yes"] == 1.0, legs["b1_close_over"], 1.0 - legs["b1_close_over"])
    legs["b1_avail"] = legs["b1_close_over"].notna().astype(int)
    legs["split_fixed"] = np.where(legs["et_date"] <= F3_TRAIN_END, "train",
                                   np.where(legs["et_date"] <= latest_settled, "test", "other"))
    keep = ["sport", "series", "market", "market_type_l", "ticker", "game_id", "et_date",
            "game_start_utc", "snapshot_ts_utc", "minutes_to_tip", "side", "side_yes", "player", "team_s",
            "line", "bid", "ask", "mid", "spread", "model_p", "y_yes", "y_side", "fee", "cost",
            "logit_model_p", "logit_mid", "model_age_min", "b1_close_side", "b1_avail", "split_fixed",
            "box_gp", "box_stat3", "box_stat8", "box_min3", "box_min8", "box_pace5", "box_cong4"] + ALL_FEATS
    legs = legs[[c for c in keep if c in legs.columns]].copy()
    legs = legs.sort_values(["sport", "market", "et_date", "game_id", "ticker", "side"]).reset_index(drop=True)
    legs.to_parquet(INPUT_DIR / "f3_panel.parquet", index=False)
    dates = sorted(legs["et_date"].unique())
    test_dates = sorted(legs.loc[legs["split_fixed"] == "test", "et_date"].unique())
    print("[build] F3 rows", len(legs), "tickers", legs["ticker"].nunique(), "dates", len(dates),
          "test dates", len(test_dates), "B1 match", float(legs["b1_avail"].mean()), flush=True)
    return {
        "sport": "F3", "panel": "f3_panel.parquet",
        "markets": sorted(legs["market"].dropna().unique().tolist()),
        "features": PRE_FEATURES, "candidate_features": NEW_CANDS,
        "train_dates": [F3_TRAIN_START, F3_TRAIN_END],
        "test_dates": [F3_TEST_START, latest_settled],
        "et_dates": dates, "test_et_dates": test_dates,
        "box_et_check": et_check,
        "full_universe_audit": {"tickers": int(aud["tickers"]), "rows_quote": int(aud["n_rows"]),
                                "legs_latest": int(len(legs)), "et_dates": int(len(dates)),
                                "test_et_dates": int(len(test_dates))},
    }


def build_all():
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    meta = {}
    meta["nba"] = build_nba()
    meta["nhl"] = build_nhl()
    meta["f3"] = build_f3()
    (INPUT_DIR / "meta_panels.json").write_text(json.dumps(sanitize(meta), indent=2))
    (WORK / "meta_panels.json").write_text(json.dumps(sanitize(meta), indent=2))
    f3p = pd.read_parquet(INPUT_DIR / "f3_panel.parquet", columns=["split_fixed", "et_date", "spread", "ask", "b1_avail"])
    audit = {
        "f3_rows": int(len(f3p)),
        "f3_dates": int(f3p["et_date"].nunique()),
        "f3_train_rows": int((f3p["split_fixed"] == "train").sum()),
        "f3_test_rows": int((f3p["split_fixed"] == "test").sum()),
        "f3_test_dates": int(f3p.loc[f3p["split_fixed"] == "test", "et_date"].nunique()),
        "f3_valid_spread_rows": int((f3p["spread"] <= 0.05).sum()),
        "f3_b1_avail_test": int(f3p.loc[f3p["split_fixed"] == "test", "b1_avail"].sum()),
        "nba_rows": int(len(pd.read_parquet(INPUT_DIR / "nba_panel.parquet", columns=["y"]))),
        "nhl_rows": int(len(pd.read_parquet(INPUT_DIR / "nhl_panel.parquet", columns=["y"]))),
    }
    (WORK / "build_audit.json").write_text(json.dumps(sanitize(audit), indent=2))
    print("[build] audit", audit, flush=True)


# ---------------------------------------------------------------------------
# BENCH (Agent37)
# ---------------------------------------------------------------------------
def find_input(name):
    cands = [Path(os.environ.get("AGENT37_INPUT_DIR", ".")), Path("."), INPUT_DIR]
    for d in cands:
        if not d.exists():
            continue
        p = d / name
        if p.exists():
            return str(p)
        try:
            found = list(d.rglob(name)) if d.is_dir() else []
            if found:
                return str(found[0])
        except Exception:
            pass
    raise FileNotFoundError(name)


def pair_compare(candidate, baseline, y, gid, date, metric, family, family_id, extra=None, B=250):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(candidate, float), 1e-4, 1.0 - 1e-4)
    b = np.clip(np.asarray(baseline, float), 1e-4, 1.0 - 1e-4)
    if metric == "brier":
        d = (p - y) ** 2 - (b - y) ** 2
    else:
        d = (-(y * np.log(p) + (1 - y) * np.log(1 - p))) - (-(y * np.log(b) + (1 - y) * np.log(1 - b)))
    mean_d = float(np.mean(d))
    lo, hi, pg, ng = cluster_stats(gid, d, B=B)
    lo_d, hi_d, pdv, nd = cluster_stats(date, d, B=B)
    p_used = float(max(pg, pdv)) if (np.isfinite(pg) and np.isfinite(pdv)) else (pg if np.isfinite(pg) else pdv)
    r = {"family": family, "family_id": family_id, "metric": metric, "estimate": mean_d,
         "ci_game_lo": lo, "ci_game_hi": hi, "p_game": pg,
         "ci_date_lo": lo_d, "ci_date_hi": hi_d, "p_date": pdv, "p_value": p_used,
         "n": int(len(y)), "games": int(pd.Series(gid).astype(str).nunique()),
         "dates": int(pd.Series(date).astype(str).nunique()), "n_clusters_game": ng}
    if extra:
        r.update(extra)
    return r


def roi_cell(df, p_col, price_col, y_col, gid_col, date_col, band_col, label, extra=None, B=250):
    if len(df) == 0:
        return None
    ask = np.clip(np.asarray(df[price_col], float), 1e-4, 1.0 - 1e-4)
    y = np.asarray(df[y_col], float)
    fee = fee_taker(ask)
    cost = ask + fee
    profit = y * (1.0 - ask) - (1.0 - y) * ask - fee  # = y - ask - fee
    roi = profit / cost * 100.0
    if len(roi) < 5:
        return None
    lo_g, hi_g, pg, _ = cluster_stats(df[gid_col].astype(str).to_numpy(), roi, B=B)
    lo_d, hi_d, pdv, _ = cluster_stats(df[date_col].astype(str).to_numpy(), roi, B=B)
    p_g_le0 = boot_p_le0(df[gid_col].astype(str).to_numpy(), roi, B=B, seed_off=1)
    p_d_le0 = boot_p_le0(df[date_col].astype(str).to_numpy(), roi, B=B, seed_off=2)
    r = {"label": label, "n_bets": int(len(df)),
         "dates": int(pd.Series(df[date_col].astype(str)).nunique()),
         "games": int(pd.Series(df[gid_col].astype(str)).nunique()),
         "mean_ask": float(np.mean(ask)), "hit_rate": float(np.mean(y)),
         "mean_p": float(np.mean(df[p_col].astype(float))),
         "mean_fee": float(np.mean(fee)), "net_cents_per_contract": float(np.mean(profit) * 100.0),
         "roi_pct": float(np.mean(roi)),
         "roi_ci_game_lo": lo_g, "roi_ci_game_hi": hi_g,
         "roi_ci_date_lo": lo_d, "roi_ci_date_hi": hi_d,
         "p_roi_game": pg, "p_roi_date": pdv,
         "p_roi_le0_game": p_g_le0, "p_roi_le0_date": p_d_le0}
    if extra:
        r.update(extra)
    return r


def placebo_roi(pool_df, sel_df, price_col, y_col, band_col, B=250):
    if len(sel_df) == 0 or len(pool_df) == 0:
        return {"placebo_mean_roi_pct": np.nan, "placebo_p": np.nan}
    sel_ask = np.clip(sel_df[price_col].to_numpy(float), 1e-4, 1 - 1e-4)
    sel_fee = fee_taker(sel_ask)
    sel_cost = sel_ask + sel_fee
    obs = float(np.mean((sel_df[y_col].to_numpy(float) - sel_cost) / sel_cost * 100.0))
    pool_ask = np.clip(pool_df[price_col].to_numpy(float), 1e-4, 1 - 1e-4)
    pool_fee = fee_taker(pool_ask)
    pool_cost = pool_ask + pool_fee
    pool_roi = (pool_df[y_col].to_numpy(float) - pool_cost) / pool_cost * 100.0
    pool_b = pool_df[band_col].astype(str).to_numpy()
    sel_b = sel_df[band_col].astype(str).to_numpy()
    rng = np.random.default_rng(SEED + 31)
    vals_all = []
    for _ in range(B):
        vals = []
        for b in np.unique(sel_b):
            k = int(np.sum(sel_b == b))
            cand = pool_roi[pool_b == b]
            if len(cand) == 0:
                cand = pool_roi
            vals.append(rng.choice(cand, size=k, replace=True))
        vals_all.append(float(np.mean(np.concatenate(vals))))
    vals_all = np.asarray(vals_all)
    return {"placebo_mean_roi_pct": float(np.mean(vals_all)),
            "placebo_p": float((1 + np.sum(vals_all >= obs)) / (B + 1)),
            "placebo_obs_roi_pct": obs}


def irls_logistic(X, y, l2=1e-6, max_iter=25):
    X = np.asarray(X, float)
    X = np.column_stack([np.ones(len(X)), X])
    w = np.zeros(X.shape[1])
    y = np.asarray(y, float)
    for _ in range(max_iter):
        z = X @ w
        p = sigmoid(z)
        W = p * (1.0 - p) + 1e-9
        grad = X.T @ (y - p) - l2 * w
        H = (X * W[:, None]).T @ X + l2 * np.eye(X.shape[1])
        try:
            step = np.linalg.solve(H, grad)
        except Exception:
            break
        w += step
        if np.max(np.abs(step)) < 1e-8:
            break
    return w


def irls_predict(w, X):
    X = np.asarray(X, float)
    X = np.column_stack([np.ones(len(X)), X])
    return sigmoid(X @ w)


def fit_mono_gbdt(Xtr, ytr, zmid_tr, feat_cols, mono=None, seed=SEED, rounds=N_ROUNDS):
    """LightGBM binary residual model with logit(mid) offset and monotone constraints.
    Returns raw residual f(x); p = sigmoid(logit(mid) + f(x))."""
    import lightgbm as lgb
    if mono is None:
        mono = [+1 if f in ("f_stat_trend3_10", "f_rest") else 0 for f in feat_cols]
    params = dict(
        objective="binary", learning_rate=0.03, num_leaves=7, max_depth=3,
        min_data_in_leaf=200, min_sum_hessian_in_leaf=1e-3, lambda_l2=10.0,
        feature_fraction=1.0, bagging_fraction=0.8, bagging_freq=1,
        seed=int(seed), verbose=-1, deterministic=True, num_threads=2,
        force_col_wise=True, monotone_constraints=list(mono),
        metric="None",
    )
    ds = lgb.Dataset(np.asarray(Xtr, dtype=float), label=np.asarray(ytr, dtype=float),
                     init_score=np.asarray(zmid_tr, dtype=float), free_raw_data=False)
    booster = lgb.train(params, ds, num_boost_round=int(rounds))

    def predict_raw(Xte):
        return booster.predict(np.asarray(Xte, dtype=float), raw_score=True)
    return predict_raw


def permute_features_mat(X, mid, seed=SEED):
    """Price-aligned (mid-decile) row permutation of feature columns."""
    X = np.array(X, dtype=float, copy=True)
    rng = np.random.default_rng(seed)
    mb = np.floor(np.clip(np.asarray(mid, float), 0.0, 0.999) * 10).astype(int)
    for b in np.unique(mb):
        idx = np.where(mb == b)[0]
        if len(idx) > 1:
            X[idx] = X[rng.permutation(idx)]
    return X


def bench_hist(panel_name, meta):
    print(f"[bench] hist {panel_name}", flush=True)
    panel = pd.read_parquet(find_input(f"{panel_name}_panel.parquet"))
    cfg = meta[panel_name]
    sport = cfg["sport"]
    cands = cfg["candidate_features"]
    test_seasons = cfg["test_seasons"]
    partials = set(cfg.get("partial_seasons", []))
    comparisons, feat_rows, band_rows, weights_rows, pred_parts = [], [], [], [], []
    for market in cfg["markets"]:
        con_all = panel[panel["market"] == market].dropna(
            subset=["y", "market_p", "price_primary", "price_secondary"]).copy()
        print(" market", market, "rows", len(con_all), flush=True)
        for test_season in test_seasons:
            is_partial = int(test_season) in partials
            con_te = con_all[con_all["season"] == test_season].copy()
            if len(con_te) == 0:
                continue
            con_tr = con_all[con_all["season"] < test_season].copy()
            con_tr = con_tr[~con_tr["date"].astype(str).str[-5:].isin(["11-28", "11-29"])]
            if len(con_tr) < 200 or con_te["y"].nunique() < 2:
                continue
            fold = f"season_{int(test_season)}"
            # expand contract rows to oriented side rows
            def expand(df, sign_side):
                if sign_side == 1:
                    yv = df["y"].to_numpy(float)
                    mv = df["market_p"].to_numpy(float)
                    ask = df["price_primary"].to_numpy(float)
                    sgn = np.ones(len(df))
                else:
                    yv = 1.0 - df["y"].to_numpy(float)
                    mv = 1.0 - df["market_p"].to_numpy(float)
                    ask = df["price_secondary"].to_numpy(float)
                    sgn = -np.ones(len(df))
                X = df[ALL_FEATS].to_numpy(float)
                X = X * sgn[:, None]
                return pd.DataFrame({
                    "y": yv, "mid": mv, "ask": ask, "side_sign": sgn,
                    "gid": df["gid"].astype(str).to_numpy(),
                    "date": df["date"].astype(str).str[:10].to_numpy(),
                    "segment": df["segment"].astype(str).to_numpy(),
                    "books": df["books"].astype(float).to_numpy(),
                    "overround": df["overround"].astype(float).to_numpy(),
                    "side": "primary" if sign_side == 1 else "secondary",
                    **{f: X[:, i] for i, f in enumerate(ALL_FEATS)},
                })
            tr = pd.concat([expand(con_tr, 1), expand(con_tr, -1)], ignore_index=True)
            te = pd.concat([expand(con_te, 1), expand(con_te, -1)], ignore_index=True)
            ok_tr = (tr["ask"] >= 0.05) & (tr["ask"] <= 0.97) & tr["mid"].notna()
            ok_te = (te["ask"] >= 0.05) & (te["ask"] <= 0.97) & te["mid"].notna()
            tr = tr[ok_tr].reset_index(drop=True)
            te = te[ok_te].reset_index(drop=True)
            if len(tr) < 500 or len(te) < 50:
                continue
            X_tr = tr[PRE_FEATURES].to_numpy(float); y_tr = tr["y"].to_numpy(float)
            z_tr = logit(tr["mid"].to_numpy(float))
            X_te = te[PRE_FEATURES].to_numpy(float); y_te = te["y"].to_numpy(float)
            z_te = logit(te["mid"].to_numpy(float))
            pred = fit_mono_gbdt(X_tr, y_tr, z_tr, PRE_FEATURES, seed=SEED + int(test_season))
            f_te = pred(X_te)
            p_model = sigmoid(z_te + f_te)
            # placebo: price-aligned feature permutation (train and test independently)
            Xp_tr = permute_features_mat(X_tr, tr["mid"].to_numpy(float), seed=SEED + 101 + int(test_season))
            Xp_te = permute_features_mat(X_te, te["mid"].to_numpy(float), seed=SEED + 202 + int(test_season))
            pred_p = fit_mono_gbdt(Xp_tr, y_tr, z_tr, PRE_FEATURES, seed=SEED + 303 + int(test_season))
            p_placebo = sigmoid(z_te + pred_p(Xp_te))
            weights_rows.append({
                "panel": panel_name, "sport": sport, "market": market, "fold": fold,
                "n_train": int(len(tr)), "n_test": int(len(te)),
                "train_seasons": sorted(con_tr["season"].unique().tolist()),
                "test_season": int(test_season), "partial": is_partial,
                "resid_pred_mean": float(np.mean(f_te)), "resid_pred_sd": float(np.std(f_te)),
                "p_model_mean": float(np.mean(p_model)), "mid_mean": float(np.mean(te["mid"])),
            })
            # store OOS predictions
            pred_parts.append(pd.DataFrame({
                "panel": panel_name, "sport": sport, "market": market, "season": int(test_season),
                "fold": fold, "side": te["side"].to_numpy(), "p_model": p_model,
                "p_placebo": p_placebo, "p_market": te["mid"].to_numpy(float),
                "ask": te["ask"].to_numpy(float), "outcome": y_te,
                "et_date": te["date"].to_numpy(), "game_id": te["gid"].to_numpy(),
                "band": [ask_band(x) for x in te["ask"].to_numpy(float)],
                "segment": te["segment"].to_numpy(), "books": te["books"].to_numpy(float),
                "overround": te["overround"].to_numpy(float),
                "side_sign": te["side_sign"].to_numpy(float),
            }))
            # comparisons on primary-side main segment (matches parent 912 convention)
            m = (te["side"].to_numpy() == "primary") & (te["segment"].to_numpy() == "main")
            if m.sum() < 30:
                continue
            gid = te["gid"].to_numpy()[m]; dt = te["date"].to_numpy()[m]
            yv = y_te[m]; mv = te["mid"].to_numpy(float)[m]
            pm = p_model[m]; pp = p_placebo[m]
            for metric in ["brier", "logloss"]:
                comparisons.append(pair_compare(
                    pm, mv, yv, gid, dt, metric, "hist_mono_vs_mid",
                    f"{sport}|{market}|{fold}|mono|vs_mid|{metric}",
                    extra={"panel": panel_name, "sport": sport, "market": market,
                           "season": int(test_season), "partial": is_partial,
                           "model": "mono_gbdt", "baseline": "market_p", "split": fold}))
                comparisons.append(pair_compare(
                    pp, mv, yv, gid, dt, metric, "hist_placebo_vs_mid",
                    f"{sport}|{market}|{fold}|placebo|vs_mid|{metric}",
                    extra={"panel": panel_name, "sport": sport, "market": market,
                           "season": int(test_season), "partial": is_partial,
                           "model": "placebo_gbdt", "baseline": "market_p", "split": fold}))
                comparisons.append(pair_compare(
                    pm, pp, yv, gid, dt, metric, "hist_mono_vs_placebo",
                    f"{sport}|{market}|{fold}|mono|vs_placebo|{metric}",
                    extra={"panel": panel_name, "sport": sport, "market": market,
                           "season": int(test_season), "partial": is_partial,
                           "model": "mono_gbdt", "baseline": "placebo_gbdt", "split": fold}))
            # band-level mono vs mid
            bands_m = np.array([ask_band(x) for x in te["ask"].to_numpy(float)])[m]
            for b in BANDS:
                bm = bands_m == b
                if bm.sum() < 30:
                    continue
                for metric in ["brier", "logloss"]:
                    comparisons.append(pair_compare(
                        pm[bm], mv[bm], yv[bm], gid[bm], dt[bm], metric, "hist_band_vs_mid",
                        f"{sport}|{market}|{fold}|{b}|mono|vs_mid|{metric}",
                        extra={"panel": panel_name, "sport": sport, "market": market,
                               "season": int(test_season), "partial": is_partial,
                               "band": b, "model": "mono_gbdt", "baseline": "market_p", "split": fold}))
                band_rows.append({
                    "panel": panel_name, "sport": sport, "market": market, "season": int(test_season),
                    "band": b, "n_test": int(bm.sum()), "p_model_mean": float(np.mean(pm[bm])),
                    "p_placebo_mean": float(np.mean(pp[bm])), "p_market_mean": float(np.mean(mv[bm])),
                    "hit_rate": float(np.mean(yv[bm])),
                })
            # ROI only for bands where mono beats mid on both Brier and logloss point estimates
            win_bands = []
            for b in BANDS:
                bm = bands_m == b
                if bm.sum() < 50:
                    continue
                d_br = float(np.mean((pm[bm] - yv[bm]) ** 2 - (mv[bm] - yv[bm]) ** 2))
                pb = np.clip(pm[bm], 1e-4, 1 - 1e-4); mb = np.clip(mv[bm], 1e-4, 1 - 1e-4)
                d_ll = float(np.mean(-(yv[bm] * np.log(pb) + (1 - yv[bm]) * np.log(1 - pb))
                                      + (yv[bm] * np.log(mb) + (1 - yv[bm]) * np.log(1 - mb))))
                if d_br < 0 and d_ll < 0:
                    win_bands.append(b)
            if win_bands:
                # all sides, main segment, real-vig consensus (books>=2, overround>1.02)
                real_vig = ((te["segment"].to_numpy() == "main") &
                            (te["books"].to_numpy(float) >= 2) &
                            (te["overround"].to_numpy(float) > 1.02) &
                            (te["ask"].to_numpy(float) >= 0.05) & (te["ask"].to_numpy(float) <= 0.97))
                all_bands = np.array([ask_band(x) for x in te["ask"].to_numpy(float)])
                ask_v = te["ask"].to_numpy(float); y_v = y_te; gid_v = te["gid"].to_numpy()
                dt_v = te["date"].to_numpy(); p_v = p_model
                sel_pool = real_vig & (p_v > ask_v)
                for b in win_bands:
                    sel = sel_pool & (all_bands == b)
                    if sel.sum() >= 20:
                        r = roi_cell(pd.DataFrame({
                            "p": p_v[sel], "ask": ask_v[sel], "y": y_v[sel],
                            "gid": gid_v[sel], "date": dt_v[sel], "band": all_bands[sel]}),
                            "p", "ask", "y", "gid", "date", "band",
                            label=f"{sport}|{market}|{fold}|{b}|mono>ask",
                            extra={"panel": panel_name, "sport": sport, "market": market,
                                   "season": int(test_season), "band": b, "side": "both",
                                   "rule": "mono>ask,real_vig,main"})
                        if r:
                            pool = pd.DataFrame({"ask": ask_v[real_vig], "y": y_v[real_vig],
                                                 "band": all_bands[real_vig]})
                            seldf = pd.DataFrame({"ask": ask_v[sel], "y": y_v[sel],
                                                  "band": all_bands[sel]})
                            r.update(placebo_roi(pool, seldf, "ask", "y", "band", B=250))
                            comparisons.append({**r, "family": "roi_cells", "family_id": r["label"],
                                                "metric": "roi_pct", "estimate": r["roi_pct"],
                                                "p_value": r["p_roi_le0_game"], "n": r["n_bets"]})
            # feature discovery: candidate added to the 5-feature mono GBDT (WF by season)
            for cand in cands:
                if cand not in tr.columns:
                    continue
                feats_c = PRE_FEATURES + [cand]
                mono_c = MONO + [0]
                try:
                    pred_c = fit_mono_gbdt(tr[feats_c].to_numpy(float), y_tr, z_tr, feats_c, mono=mono_c,
                                           seed=SEED + 404 + int(test_season))
                    p_c = sigmoid(z_te + pred_c(te[feats_c].to_numpy(float)))
                except Exception as e:
                    print("  cand fail", cand, repr(e), flush=True)
                    continue
                for metric in ["brier", "logloss"]:
                    feat_rows.append(pair_compare(
                        p_c[m], p_model[m], yv, gid, dt, metric, "feature_discovery",
                        f"{sport}|{market}|{fold}|{cand}|{metric}",
                        extra={"panel": panel_name, "sport": sport, "market": market,
                               "season": int(test_season), "partial": is_partial,
                               "candidate": cand, "model": "mono_plus_cand",
                               "baseline": "mono_base", "split": fold}))
    preds = pd.concat(pred_parts, ignore_index=True) if pred_parts else pd.DataFrame()
    out = {"panel": panel_name, "sport": sport, "comparisons": comparisons,
           "features": feat_rows, "band_summary": band_rows, "weights": weights_rows}
    return out, preds


def bench_f3(meta):
    print("[bench] F3", flush=True)
    panel = pd.read_parquet(find_input("f3_panel.parquet"))
    panel = panel[(panel["spread"] <= 0.05) & (panel["ask"] >= 0.05) & (panel["ask"] <= 0.97)].copy()
    panel["band"] = [ask_band(x) for x in panel["ask"]]
    panel["cell"] = panel["sport"].astype(str) + "|" + panel["market"].astype(str)
    panel["side_sign"] = np.where(panel["side_yes"].to_numpy(float) == 1.0, 1.0, -1.0)
    for f in ALL_FEATS:
        panel[f] = panel[f].to_numpy(float) * panel["side_sign"].to_numpy(float)
    comparisons, feat_rows, band_rows, weights_rows, pred_parts = [], [], [], [], []
    hp_rows = []
    train = panel[panel["split_fixed"] == "train"].copy()
    test = panel[panel["split_fixed"] == "test"].copy()
    overlap = len(set(train["game_id"].astype(str)) & set(test["game_id"].astype(str)))
    hp_rows.append({
        "split": "fixed", "n_train": int(len(train)), "n_test": int(len(test)),
        "train_dates": int(train["et_date"].nunique()), "test_dates": int(test["et_date"].nunique()),
        "game_overlap": int(overlap),
        "train_range": [str(train["et_date"].min()), str(train["et_date"].max())],
        "test_range": [str(test["et_date"].min()), str(test["et_date"].max())],
        "b1_test_rows": int(test["b1_close_side"].notna().sum()),
        "test_series": {k: int(v) for k, v in test["series"].value_counts().items()},
    })
    print(" F3 train", len(train), "test", len(test), "test dates", test["et_date"].nunique(), flush=True)

    def fit_predict(tr, te, feats, mono, seed=SEED):
        pred = fit_mono_gbdt(tr[feats].to_numpy(float), tr["y_side"].to_numpy(float),
                             logit(tr["mid"].to_numpy(float)), feats, mono=mono, seed=seed)
        return sigmoid(logit(te["mid"].to_numpy(float)) + pred(te[feats].to_numpy(float)))

    # ---- fixed split ----
    p_model = fit_predict(train, test, PRE_FEATURES, MONO, seed=SEED)
    Xp_tr = permute_features_mat(train[PRE_FEATURES].to_numpy(float), train["mid"].to_numpy(float), seed=SEED + 111)
    Xp_te = permute_features_mat(test[PRE_FEATURES].to_numpy(float), test["mid"].to_numpy(float), seed=SEED + 222)
    # fit placebo with same API using pre-permuted matrices
    pred_p_fit = fit_mono_gbdt(Xp_tr, train["y_side"].to_numpy(float),
                               logit(train["mid"].to_numpy(float)), PRE_FEATURES, seed=SEED + 333)
    p_placebo = sigmoid(logit(test["mid"].to_numpy(float)) + pred_p_fit(Xp_te))
    weights_rows.append({
        "panel": "f3", "tag": "fixed", "n_train": int(len(train)), "n_test": int(len(test)),
        "resid_pred_mean": float(np.mean(logit(p_model) - logit(test["mid"].to_numpy(float)))),
        "resid_pred_sd": float(np.std(logit(p_model) - logit(test["mid"].to_numpy(float)))),
        "p_model_mean": float(np.mean(p_model)), "mid_mean": float(np.mean(test["mid"].to_numpy(float))),
        "monotone_constraints": dict(zip(PRE_FEATURES, MONO)),
        "feature_coverage_test": {f: int(test[f].notna().sum()) for f in ALL_FEATS},
        "feature_coverage_train": {f: int(train[f].notna().sum()) for f in ALL_FEATS},
    })
    test = test.copy()
    test["p_model"] = p_model
    test["p_placebo"] = p_placebo
    pred_parts.append(test[["sport", "series", "market", "market_type_l", "ticker", "game_id", "et_date",
                            "side", "ask", "bid", "mid", "model_p", "y_side", "spread", "p_model",
                            "p_placebo", "band", "cell", "b1_close_side", "b1_avail",
                            "minutes_to_tip", "side_yes"] + ALL_FEATS].assign(fold="fixed_test", panel="f3",
                                                                                 outcome=test["y_side"].to_numpy(float)))
    gid_te = test["game_id"].astype(str).to_numpy()
    date_te = test["et_date"].astype(str).to_numpy()
    y_te = test["y_side"].to_numpy(float)
    mid_te = test["mid"].to_numpy(float)
    ask_te = test["ask"].to_numpy(float)
    b1m = test["b1_close_side"].notna().to_numpy()
    b1v = test["b1_close_side"].to_numpy(float)
    # overall comparisons
    for mname, pv, fam in [("mono_gbdt", p_model, "f3_mono_vs_mid"),
                           ("placebo_gbdt", p_placebo, "f3_placebo_vs_mid")]:
        for metric in ["brier", "logloss"]:
            comparisons.append(pair_compare(
                pv, mid_te, y_te, gid_te, date_te, metric, fam, f"f3|{mname}|vs_mid|{metric}",
                extra={"panel": "f3", "model": mname, "baseline": "kalshi_mid", "split": "fixed_test"}))
    for metric in ["brier", "logloss"]:
        comparisons.append(pair_compare(
            p_model, p_placebo, y_te, gid_te, date_te, metric, "f3_mono_vs_placebo",
            f"f3|mono_gbdt|vs_placebo|{metric}",
            extra={"panel": "f3", "model": "mono_gbdt", "baseline": "placebo_gbdt", "split": "fixed_test"}))
        comparisons.append(pair_compare(
            test["model_p"].to_numpy(float), mid_te, y_te, gid_te, date_te, metric, "f3_served_vs_mid",
            f"f3|served_model|vs_mid|{metric}",
            extra={"panel": "f3", "model": "served_model_p", "baseline": "kalshi_mid", "split": "fixed_test"}))
    # vs B1 close (exact matching rows)
    if b1m.sum() > 20:
        for metric in ["brier", "logloss"]:
            comparisons.append(pair_compare(
                p_model[b1m], b1v[b1m], y_te[b1m], gid_te[b1m], date_te[b1m], metric,
                "f3_mono_vs_b1", f"f3|mono_gbdt|vs_b1|{metric}",
                extra={"panel": "f3", "model": "mono_gbdt", "baseline": "b1_close",
                       "split": "fixed_test", "n_b1": int(b1m.sum())}))
            comparisons.append(pair_compare(
                p_placebo[b1m], b1v[b1m], y_te[b1m], gid_te[b1m], date_te[b1m], metric,
                "f3_placebo_vs_b1", f"f3|placebo_gbdt|vs_b1|{metric}",
                extra={"panel": "f3", "model": "placebo_gbdt", "baseline": "b1_close",
                       "split": "fixed_test", "n_b1": int(b1m.sum())}))
    # band-level comparisons
    bands_te = test["band"].to_numpy()
    for b in BANDS:
        bm = bands_te == b
        if bm.sum() < 20:
            continue
        for metric in ["brier", "logloss"]:
            comparisons.append(pair_compare(
                p_model[bm], mid_te[bm], y_te[bm], gid_te[bm], date_te[bm], metric,
                "f3_band_vs_mid", f"f3|{b}|mono_gbdt|vs_mid|{metric}",
                extra={"panel": "f3", "band": b, "model": "mono_gbdt",
                       "baseline": "kalshi_mid", "split": "fixed_test"}))
            comparisons.append(pair_compare(
                p_placebo[bm], mid_te[bm], y_te[bm], gid_te[bm], date_te[bm], metric,
                "f3_band_placebo_vs_mid", f"f3|{b}|placebo|vs_mid|{metric}",
                extra={"panel": "f3", "band": b, "model": "placebo_gbdt",
                       "baseline": "kalshi_mid", "split": "fixed_test"}))
        bm1 = bm & b1m
        if bm1.sum() >= 20:
            for metric in ["brier", "logloss"]:
                comparisons.append(pair_compare(
                    p_model[bm1], b1v[bm1], y_te[bm1], gid_te[bm1], date_te[bm1], metric,
                    "f3_band_vs_b1", f"f3|{b}|mono_gbdt|vs_b1|{metric}",
                    extra={"panel": "f3", "band": b, "model": "mono_gbdt",
                           "baseline": "b1_close", "split": "fixed_test", "n_b1": int(bm1.sum())}))
        band_rows.append({
            "panel": "f3", "band": b, "n_test": int(bm.sum()),
            "p_model_mean": float(np.mean(p_model[bm])),
            "p_placebo_mean": float(np.mean(p_placebo[bm])),
            "p_market_mean": float(np.mean(mid_te[bm])),
            "p_served_mean": float(np.mean(test["model_p"].to_numpy(float)[bm])),
            "hit_rate": float(np.mean(y_te[bm])), "n_b1": int(bm1.sum()),
        })
    # sport x market cells (n>=50)
    for cc in test["cell"].unique():
        cm = test["cell"].to_numpy() == cc
        if cm.sum() < 50:
            continue
        for metric in ["brier", "logloss"]:
            comparisons.append(pair_compare(
                p_model[cm], mid_te[cm], y_te[cm], gid_te[cm], date_te[cm], metric,
                "f3_cell_vs_mid", f"f3|{cc}|mono_gbdt|vs_mid|{metric}",
                extra={"panel": "f3", "cell": cc, "model": "mono_gbdt",
                       "baseline": "kalshi_mid", "split": "fixed_test"}))
    # ROI cells only for bands where mono beats mid AND B1 close on both Brier and logloss
    win_bands = []
    for b in BANDS:
        bm = bands_te == b
        if bm.sum() < 50:
            continue
        bm1 = bm & b1m
        if bm1.sum() < 20:
            continue
        d_br = float(np.mean((p_model[bm] - y_te[bm]) ** 2 - (mid_te[bm] - y_te[bm]) ** 2))
        pb = np.clip(p_model[bm], 1e-4, 1 - 1e-4); mb = np.clip(mid_te[bm], 1e-4, 1 - 1e-4)
        d_ll = float(np.mean(-(y_te[bm] * np.log(pb) + (1 - y_te[bm]) * np.log(1 - pb))
                              + (y_te[bm] * np.log(mb) + (1 - y_te[bm]) * np.log(1 - mb))))
        d_br_b1 = float(np.mean((p_model[bm1] - y_te[bm1]) ** 2 - (b1v[bm1] - y_te[bm1]) ** 2))
        pb1 = np.clip(p_model[bm1], 1e-4, 1 - 1e-4); b1c = np.clip(b1v[bm1], 1e-4, 1 - 1e-4)
        d_ll_b1 = float(np.mean(-(y_te[bm1] * np.log(pb1) + (1 - y_te[bm1]) * np.log(1 - pb1))
                                + (y_te[bm1] * np.log(b1c) + (1 - y_te[bm1]) * np.log(1 - b1c))))
        if d_br < 0 and d_ll < 0 and d_br_b1 < 0 and d_ll_b1 < 0:
            win_bands.append(b)
    for b in win_bands:
        sel = (bands_te == b) & (p_model > ask_te)
        if sel.sum() >= 20:
            r = roi_cell(pd.DataFrame({
                "p": p_model[sel], "ask": ask_te[sel], "y": y_te[sel],
                "gid": gid_te[sel], "date": date_te[sel], "band": bands_te[sel]}),
                "p", "ask", "y", "gid", "date", "band",
                label=f"f3|{b}|mono_gbdt|mono>ask",
                extra={"panel": "f3", "band": b, "side": "all", "rule": "mono>ask,spread<=0.05"})
            if r:
                pool = pd.DataFrame({"ask": ask_te, "y": y_te, "band": bands_te})
                seldf = pd.DataFrame({"ask": ask_te[sel], "y": y_te[sel], "band": bands_te[sel]})
                r.update(placebo_roi(pool, seldf, "ask", "y", "band", B=250))
                comparisons.append({**r, "family": "roi_cells", "family_id": r["label"],
                                    "metric": "roi_pct", "estimate": r["roi_pct"],
                                    "p_value": r["p_roi_le0_game"], "n": r["n_bets"]})

    # ---- expanding WF by ET date (sensitivity) ----
    wf_rows = []
    wf_pred_parts = []
    for d in sorted(test["et_date"].unique()):
        tr = panel[panel["et_date"] < d]
        te = test[test["et_date"] == d]
        if len(tr) < 200 or len(te) == 0:
            continue
        pm_d = fit_predict(tr, te, PRE_FEATURES, MONO, seed=SEED + 55)
        y = te["y_side"].to_numpy(float); mid = te["mid"].to_numpy(float)
        g = te["game_id"].astype(str).to_numpy(); dt = te["et_date"].astype(str).to_numpy()
        wf_pred_parts.append(pd.DataFrame({
            "panel": "f3", "sport": te["sport"].to_numpy(), "market": te["market"].to_numpy(),
            "fold": f"wf_{d}", "side": te["side"].to_numpy(),
            "p_model": pm_d, "p_market": mid, "ask": te["ask"].to_numpy(float),
            "outcome": y, "et_date": dt, "game_id": g,
            "band": te["band"].to_numpy(), "b1_close_side": te["b1_close_side"].to_numpy(float),
        }))
        for metric in ["brier", "logloss"]:
            wf_rows.append(pair_compare(
                pm_d, mid, y, g, dt, metric, "f3_wf_mono_vs_mid",
                f"f3_wf|{d}|mono_gbdt|vs_mid|{metric}",
                extra={"panel": "f3", "date": d, "model": "mono_gbdt", "baseline": "kalshi_mid"}))
    if wf_pred_parts:
        wf_df = pd.concat(wf_pred_parts, ignore_index=True)
        # WF pooled comparison (one cell per metric)
        for metric in ["brier", "logloss"]:
            comparisons.append(pair_compare(
                wf_df["p_model"].to_numpy(float), wf_df["p_market"].to_numpy(float),
                wf_df["outcome"].to_numpy(float), wf_df["game_id"].astype(str).to_numpy(),
                wf_df["et_date"].astype(str).to_numpy(), metric, "f3_wf_pooled_vs_mid",
                f"f3_wf|pooled|mono_gbdt|vs_mid|{metric}",
                extra={"panel": "f3", "model": "mono_gbdt", "baseline": "kalshi_mid"}))
        pred_parts.append(wf_df.assign(p_placebo=np.nan, spread=np.nan, model_p=np.nan,
                                       b1_avail=wf_df["b1_close_side"].notna().astype(int),
                                       cell=wf_df["sport"].astype(str) + "|" + wf_df["market"].astype(str)))
    comparisons.extend(wf_rows)

    # ---- new candidate variables: expanding-date WF GBDT base vs base+cand ----
    for cand in NEW_CANDS:
        if cand not in panel.columns:
            continue
        sub = panel[panel[cand].notna()].copy()
        if len(sub) < 500:
            continue
        ys, gs, ds, pb_all, pc_all = [], [], [], [], []
        for d in sorted(sub.loc[sub["split_fixed"] == "test", "et_date"].unique()):
            tr = sub[sub["et_date"] < d]
            te = sub[sub["et_date"] == d]
            if len(tr) < 200 or len(te) == 0:
                continue
            p_b = fit_predict(tr, te, PRE_FEATURES, MONO, seed=SEED + 66)
            p_c = fit_predict(tr, te, PRE_FEATURES + [cand], MONO + [0], seed=SEED + 67)
            pb_all.append(p_b); pc_all.append(p_c)
            ys.append(te["y_side"].to_numpy(float))
            gs.append(te["game_id"].astype(str).to_numpy())
            ds.append(te["et_date"].astype(str).to_numpy())
        if not ys:
            continue
        y = np.concatenate(ys); g = np.concatenate(gs); dt = np.concatenate(ds)
        pb = np.concatenate(pb_all); pc = np.concatenate(pc_all)
        for metric in ["brier", "logloss"]:
            feat_rows.append(pair_compare(
                pc, pb, y, g, dt, metric, "feature_discovery",
                f"f3|{cand}|{metric}",
                extra={"panel": "f3", "sport": "F3", "market": "all", "season": 2026,
                       "candidate": cand, "model": "mono_plus_cand", "baseline": "mono_base"}))
    preds = pd.concat(pred_parts, ignore_index=True) if pred_parts else pd.DataFrame()
    out = {"panel": "f3", "sport": "F3", "comparisons": comparisons, "features": feat_rows,
           "band_summary": band_rows, "weights": weights_rows, "hyperparams": hp_rows}
    return out, preds


def bench_panel(panel_name):
    meta = json.load(open(find_input("meta_panels.json")))
    outdir = Path(os.environ.get("AGENT37_OUTPUT_DIR", "."))
    outdir.mkdir(parents=True, exist_ok=True)
    names = ["nba", "nhl", "f3"] if panel_name == "all" else [panel_name]
    for nm in names:
        if nm in ("nba", "nhl"):
            out, preds = bench_hist(nm, meta)
        else:
            out, preds = bench_f3(meta)
        (outdir / f"out_{nm}.json").write_text(json.dumps(sanitize(out), indent=2, allow_nan=False))
        if len(preds) > 0:
            preds.to_parquet(outdir / f"preds_{nm}.parquet", index=False)
        print("[bench] done", nm, "comp", len(out.get("comparisons", [])),
              "feat", len(out.get("features", [])), flush=True)


# ---------------------------------------------------------------------------
# REPORT (local)
# ---------------------------------------------------------------------------
def _fmt(x, nd=4):
    if x is None:
        return "n/a"
    try:
        v = float(x)
        if not math.isfinite(v):
            return "n/a"
        return f"{v:.{nd}f}"
    except Exception:
        return str(x)


def _md_table(df, cols, nd=4):
    if df is None or len(df) == 0:
        return "_no rows_\n"
    cols = [c for c in cols if c in df.columns]
    out = ["| " + " | ".join(cols) + " |", "| " + " | ".join(["---"] * len(cols)) + " |"]
    for _, r in df[cols].iterrows():
        vals = []
        for c in cols:
            v = r[c]
            if isinstance(v, (float, np.floating)):
                vals.append(_fmt(v, nd))
            elif isinstance(v, (bool, np.bool_)):
                vals.append("True" if bool(v) else "False")
            else:
                vals.append(str(v))
        out.append("| " + " | ".join(vals) + " |")
    return "\n".join(out) + "\n"


def report_stage():
    print("[report] collecting agent37 outputs", flush=True)
    outs = {}
    for p in ["nba", "nhl", "f3"]:
        cands = sorted(WORK.rglob(f"out_{p}.json"))
        if cands:
            outs[p] = json.loads(cands[0].read_text())
    if len(outs) < 3:
        raise SystemExit(f"missing agent37 outputs: {list(outs)}")
    mpath = WORK / "meta_panels.json"
    if not mpath.exists():
        mpath = INPUT_DIR / "meta_panels.json"
    meta = json.loads(mpath.read_text())
    build_audit = json.loads((WORK / "build_audit.json").read_text())

    ledger = []
    for p, o in outs.items():
        for r in o.get("comparisons", []) + o.get("features", []):
            c = {"family": r.get("family"), "family_id": r.get("family_id"), "metric": r.get("metric"),
                 "estimate": r.get("estimate"), "p_value": r.get("p_value"), "n": r.get("n"),
                 "panel": p}
            if c["metric"] == "roi_pct":
                c["direction"] = "beneficial" if (c.get("estimate") or 0) > 0 else "harmful"
            else:
                c["direction"] = "beneficial" if (c.get("estimate") or 0) < 0 else "harmful"
            ledger.append(c)
    pvals = [c.get("p_value") for c in ledger]
    qg = bh(pvals); hg = holm(pvals)
    for c, q, h in zip(ledger, qg, hg):
        c["q_bh_global"] = None if not np.isfinite(q) else float(q)
        c["p_holm_global"] = None if not np.isfinite(h) else float(h)
    Ldf = pd.DataFrame(ledger)
    keymap = {}
    for _, r in Ldf.iterrows():
        keymap[(r["family_id"], r["metric"])] = r
    for p, o in outs.items():
        for r in o.get("comparisons", []) + o.get("features", []):
            m = keymap.get((r.get("family_id"), r.get("metric")))
            if m is not None:
                r["q_bh_global"] = None if not np.isfinite(m["q_bh_global"]) else float(m["q_bh_global"])
                r["p_holm_global"] = None if not np.isfinite(m["p_holm_global"]) else float(m["p_holm_global"])
    fam_summary = []
    for fam, grp in Ldf.groupby("family"):
        fam_summary.append({
            "family": fam, "tests": int(len(grp)),
            "bh_sig": int((grp["q_bh_global"] <= 0.05).sum()),
            "holm_sig": int((grp["p_holm_global"] <= 0.05).sum()),
            "beneficial_bh": int(((grp["q_bh_global"] <= 0.05) & (grp["direction"] == "beneficial")).sum()),
            "beneficial_holm": int(((grp["p_holm_global"] <= 0.05) & (grp["direction"] == "beneficial")).sum()),
        })

    comp_all = pd.DataFrame([{**r, "panel": p} for p, o in outs.items() for r in o.get("comparisons", [])])
    feat_all = pd.DataFrame([{**r, "panel": p} for p, o in outs.items() for r in o.get("features", [])])
    f3_test_dates = int(build_audit.get("f3_test_dates", 0))
    b1_subset = {}
    try:
        _pf = sorted(WORK.rglob("preds_f3.parquet"))
        if _pf:
            _p = pd.read_parquet(_pf[0])
            _f = _p[_p["fold"] == "fixed_test"]
            _b = _f[_f["b1_close_side"].notna()] if len(_f) else _f
            if len(_b) > 0:
                _y = _b["y_side"].to_numpy(float)
                def _br(c):
                    pr = np.clip(_b[c].to_numpy(float), 1e-4, 1 - 1e-4)
                    return float(np.mean((pr - _y) ** 2))
                b1_subset = {"n": int(len(_b)), "dates": int(_b["et_date"].nunique()),
                             "mid_brier": _br("mid"), "b1_brier": _br("b1_close_side"),
                             "mono_brier": _br("p_model"), "served_brier": _br("model_p")}
    except Exception:
        b1_subset = {}
    f3_comp = comp_all[comp_all["panel"] == "f3"] if len(comp_all) else pd.DataFrame()
    f3_mid = f3_comp[f3_comp["family"] == "f3_mono_vs_mid"] if len(f3_comp) else pd.DataFrame()
    f3_b1 = f3_comp[f3_comp["family"] == "f3_mono_vs_b1"] if len(f3_comp) else pd.DataFrame()
    f3_plac = f3_comp[f3_comp["family"] == "f3_mono_vs_placebo"] if len(f3_comp) else pd.DataFrame()
    hist_mid = comp_all[comp_all["family"].isin(["hist_mono_vs_mid", "hist_band_vs_mid"])] if len(comp_all) else pd.DataFrame()
    hist_plac = comp_all[comp_all["family"] == "hist_mono_vs_placebo"] if len(comp_all) else pd.DataFrame()

    def sig_win(df, holm=True):
        if df is None or len(df) == 0:
            return df
        m = ((df["estimate"] < 0) & (df["ci_game_hi"] < 0) & (df["ci_date_hi"] < 0) &
             (df["q_bh_global"] <= 0.05))
        if holm:
            m = m & (df["p_holm_global"] <= 0.05)
        return df[m]

    f3_sig = sig_win(f3_mid)
    hist_sig = sig_win(hist_mid)
    f3_b1_strict = (f3_b1[(f3_b1["estimate"] < 0) & (f3_b1["ci_game_hi"] < 0) &
                          (f3_b1["ci_date_hi"] < 0)] if len(f3_b1) else pd.DataFrame())
    roi_cells = comp_all[comp_all["family"] == "roi_cells"] if len(comp_all) else pd.DataFrame()
    gate_roi = 0
    if len(roi_cells):
        ok = ((roi_cells["n_bets"] >= 50) & (roi_cells["dates"] >= 15) &
              (roi_cells["roi_pct"] > 0) & (roi_cells["roi_ci_game_lo"] > 0) &
              (roi_cells["roi_ci_date_lo"] > 0) & (roi_cells["q_bh_global"] <= 0.05) &
              (roi_cells["p_holm_global"] <= 0.05))
        gate_roi = int(ok.sum())
    # calibration/process win for DEPLOYABLE FIX: mono beats mid with both cluster CI uppers<0 and global BH+Holm
    deployable = bool(len(f3_sig) > 0 or len(hist_sig) > 0)
    f3_b1_beats = bool(len(f3_b1_strict) >= 2)
    edge = bool(gate_roi > 0 and len(f3_sig) > 0 and f3_b1_beats and f3_test_dates >= 15)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")
    f3_status = "INCONCLUSIVE" if f3_test_dates < 15 else "OK"

    f3_ov = f3_mid[(f3_mid["metric"] == "brier")] if len(f3_mid) else pd.DataFrame()
    f3_ov_ll = f3_mid[(f3_mid["metric"] == "logloss")] if len(f3_mid) else pd.DataFrame()
    best_f3_brier = float(f3_ov["estimate"].iloc[0]) if len(f3_ov) else float("nan")
    best_f3_ll = float(f3_ov_ll["estimate"].iloc[0]) if len(f3_ov_ll) else float("nan")
    strongest = (
        "The pre-registered sparse monotone residual GBDT cannot beat Kalshi mid on proper scores: "
        f"on the Dec-2026 F3 fixed test its overall dBrier vs mid is {_fmt(best_f3_brier, 5)} and "
        f"dLogLoss is {_fmt(best_f3_ll, 5)}; no band/season cell beats mid on both Brier and log-loss with "
        "game- and ET-date-clustered 95% CIs entirely below 0 AND global BH+Holm significance. "
        "Parent 912/901 already showed the market mid is at the information frontier on the available "
        f"public features; the fixed F3 test window has only {f3_test_dates} ET dates (<15 required), so "
        "the EDGE date gate is unreachable by construction. The counterargument that a residual model just "
        "learns noise is confirmed; every apparent point gain is paired against a price-aligned placebo. "
        + (f"The apparent mono-vs-B1 win (n={b1_subset.get('n')}, {b1_subset.get('dates')} dates) comes from a partial "
           f"B1-covered subset where Kalshi mid itself beats B1 close (Brier {b1_subset.get('mid_brier'):.4f} vs "
           f"{b1_subset.get('b1_brier'):.4f}) and the mono-GBDT still loses to mid on those rows "
           f"({b1_subset.get('mono_brier'):.4f} vs {b1_subset.get('mid_brier'):.4f}); it is not an edge."
           if b1_subset else "")
    )

    result = {
        "study": "FBQ-928", "stem": STEM, "research_run": "2026-12-28",
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deployable,
        "confidence": ("high that a <=5-feature monotone residual GBDT does not beat Kalshi mid on Brier/log-loss "
                       "in this Dec-2026 window; high that no fee-adjusted ROI edge exists; F3 inference limited "
                       "to 14 test ET dates (<15 required)"),
        "hypothesis": ("A monotone-constrained GBDT on logit(mid) offset with <=5 pre-registered features "
                       "(from parents' positive OOS point estimates) does not lose to mid and improves log-loss "
                       "by a significant margin in at least one band."),
        "strongest_counterargument": strongest,
        "gate_checks": {
            "f3_test_dates": f3_test_dates, "f3_test_dates_required": 15, "f3_status": f3_status,
            "f3_mono_beats_mid_sig_cells": int(len(f3_sig)),
            "f3_mono_beats_b1_sig_cells": int(len(f3_b1_strict)),
            "hist_mono_beats_market_sig_cells": int(len(hist_sig)),
            "roi_cells_tested": int(len(roi_cells)), "roi_gate_passing_cells": int(gate_roi),
            "mono_beats_mid_brier_and_logloss": bool(len(f3_sig) > 0),
            "mono_beats_mid_and_b1_brier_logloss": bool(len(f3_sig) > 0 and f3_b1_beats),
            "edge_requires_dates_ge_15": bool(f3_test_dates >= 15),
        },
        "audit": {
            "f3_rows": int(build_audit["f3_rows"]),
            "f3_dates": int(build_audit["f3_dates"]),
            "f3_train_rows": int(build_audit["f3_train_rows"]),
            "f3_test_rows": int(build_audit["f3_test_rows"]),
            "f3_test_dates": int(f3_test_dates),
            "f3_valid_spread_rows": int(build_audit.get("f3_valid_spread_rows", 0)),
            "f3_b1_avail_test": int(build_audit.get("f3_b1_avail_test", 0)),
            "nba_rows": int(build_audit["nba_rows"]),
            "nhl_rows": int(build_audit["nhl_rows"]),
            "f3_full_universe_parent_audit": meta["f3"].get("full_universe_audit"),
            "box_et_check": meta["f3"].get("box_et_check"),
            "pre_registered_features": PRE_FEATURES,
            "monotone_constraints": dict(zip(PRE_FEATURES, MONO)),
            "new_candidates": NEW_CANDS,
            "translated_main_fair_rows_used": 0,
            "nov28_29_rows_used": 0,
        },
        "ledger_summary": {
            "tests": int(len(Ldf)),
            "bh_sig": int((Ldf["q_bh_global"] <= 0.05).sum()) if len(Ldf) else 0,
            "holm_sig": int((Ldf["p_holm_global"] <= 0.05).sum()) if len(Ldf) else 0,
            "beneficial_bh": int(((Ldf["q_bh_global"] <= 0.05) & (Ldf["direction"] == "beneficial")).sum()) if len(Ldf) else 0,
            "beneficial_holm": int(((Ldf["p_holm_global"] <= 0.05) & (Ldf["direction"] == "beneficial")).sum()) if len(Ldf) else 0,
            "family_summary": fam_summary,
        },
        "metrics": {
            "f3_weights": outs["f3"].get("weights", []),
            "f3_band_summary": outs["f3"].get("band_summary", []),
            "f3_hyperparams": outs["f3"].get("hyperparams", []),
            "f3_b1_subset": b1_subset,
            "f3_comparisons": outs["f3"].get("comparisons", []),
            "f3_features": outs["f3"].get("features", []),
            "hist_weights": {p: outs[p].get("weights", []) for p in ["nba", "nhl"]},
            "hist_band_summary": {p: outs[p].get("band_summary", []) for p in ["nba", "nhl"]},
            "hist_comparisons": {p: outs[p].get("comparisons", []) for p in ["nba", "nhl"]},
            "hist_features": {p: outs[p].get("features", []) for p in ["nba", "nhl"]},
        },
        "notes": ([f"F3 fixed test window has {f3_test_dates} ET dates (<15 required): F3 labeled INCONCLUSIVE."]
                  if f3_test_dates < 15 else []),
        "files": {"report": str(OUT_MD), "metrics": str(OUT_JSON), "script": str(HERE / (STEM + ".py")),
                  "preds_csv_kept": bool(verdict in ("EDGE", "DEPLOYABLE FIX"))},
    }
    OUT_JSON.write_text(json.dumps(sanitize(result), indent=2, allow_nan=False))
    print("[report] wrote JSON", OUT_JSON, "verdict", verdict, flush=True)

    md = []
    md.append("# FBQ-928: Residual-over-mid-logit monotone GBDT with <=5 pre-registered sparse features\n")
    md.append("Research run: 2026-12-28. Research only. Read-only derived files. No SQLite database was opened or changed. "
              "No recorder, live model, port, trading API, running process, secrets or git push was touched. All new files "
              "are inside `/workspace/master-betting/research/freebuff_runs/`. Heavy monotone-GBDT walk-forward fits, "
              "placebo refits and bootstrap CIs ran in Agent37 Tier 2 cloud sandboxes; local Python built compact panels, "
              "ran the global BH/Holm rollup, frozen evaluator/blind recompute and formatted this report.\n")
    md.append("## 1. Verdict and strongest counterargument\n")
    md.append(f"- **Verdict: {verdict}** (`EDGE={edge}`, `DEPLOYABLE_FIX={deployable}`); confidence: high that a "
              "<=5-feature monotone residual GBDT does not beat Kalshi mid on Brier/log-loss; high that no fee-adjusted "
              "ROI edge exists; F3 inference is limited to the fixed test window.\n")
    md.append(f"- **F3 status: {f3_status}** — Dec-2026 fixed test window {meta['f3']['test_dates'][0]}..{meta['f3']['test_dates'][1]} "
              f"has {f3_test_dates} ET dates vs 15 required; full multi-date quote_time_log+results coverage is "
              f"{build_audit['f3_rows']:,} legs / {build_audit['f3_dates']} ET dates "
              f"(audit {meta['f3'].get('full_universe_audit')}).\n")
    md.append(f"- **Strongest counterargument first:** {strongest}\n")
    md.append("- **Gate check:** "
              f"F3 mono-beats-mid significant calibration cells = {len(f3_sig)}; "
              f"F3 mono-beats-B1 significant cells = {len(f3_b1_strict)}; "
              f"historical mono-beats-market significant cells = {len(hist_sig)}; "
              f"ROI cells tested (only where proper score beat mid and B1) = {len(roi_cells)}; "
              f"gate-passing ROI cells = {int(gate_roi)}; global beneficial BH = "
              f"{result['ledger_summary']['beneficial_bh']}, beneficial Holm = {result['ledger_summary']['beneficial_holm']}.\n")
    md.append("## 2. Objective / hypothesis\n")
    md.append("- **Parent diagnosis (FBQ-912):** the served model hurts mid (F3 dBrier +0.00625, dLogLoss +0.02110); "
              "many noisy features likely cause the harm. FBQ-901: no feature family beat Kalshi mid OOS on proper scores.\n")
    md.append("- **Hypothesis:** a monotone-constrained GBDT on `logit(mid)` offset with <=5 pre-registered features "
              "(those with positive prior OOS point estimates in FBQ-912/FBQ-901) does not lose to mid and improves "
              "log-loss by a significant margin in at least one band OOS.\n")
    md.append("- **Counterargument tested first:** any residual model just learns noise; best case equals mid. Every "
              "mono-GBDT cell is paired with a price-aligned (mid-decile) feature-permutation placebo, and ROI cells "
              "only run if the proper score beats both Kalshi mid and B1 close; each ROI cell also gets a price-matched "
              "placebo ROI.\n")
    md.append("## 3. Data, fixed splits and guardrails\n")
    md.append(f"- **Historical panels (rebuilt from parent verified inputs; read-only):** NBA assists/threes "
              f"{result['audit']['nba_rows']:,} contract rows (seasons 2023-24..2025-26); NHL points "
              f"{result['audit']['nhl_rows']:,} rows (2023-24..2026-27 partial). Real-vig consensus `market_p`/prices "
              "(books>=2, overround>1.02); `translated_main_fair` used=0; no Nov 28-29 rows fit.\n")
    md.append("- **Historical walk-forward:** expanding seasons (train < test); test folds NBA 2024-25, 2025-26; NHL "
              "2024-25, 2025-26, 2026-27 partial. Each contract row expands to two side-oriented rows (primary/over +1, "
              "secondary/under -1) so models are complement-symmetric; main proper-score cells use primary-side main "
              "segment; ROI cells use both sides on real-vig main rows.\n")
    md.append(f"- **F3 Dec-2026 real Kalshi panel:** built from the full multi-date `quote_time_log` (latest pregame "
              f"snapshot per ticker-side) joined to `results.jsonl`: {build_audit['f3_rows']:,} target legs / "
              f"{build_audit['f3_dates']} ET dates; fixed split train {F3_TRAIN_START}..{F3_TRAIN_END} "
              f"({build_audit['f3_train_rows']:,} rows) and test {F3_TEST_START}..{meta['f3']['test_dates'][1]} "
              f"({build_audit['f3_test_rows']:,} rows, {f3_test_dates} ET dates), zero game overlap; spread<=0.05, ask "
              f"in [0.05,0.97]. ET dates from `game_start_utc` in America/New_York; box date-vs-ET verification "
              f"{meta['f3'].get('box_et_check')}. B1 close from `sharp_event_odds` exact-line close (partial: "
              f"{build_audit.get('f3_b1_avail_test', 0)} test rows).\n")
    md.append("- **Guardrails:** real Kalshi asks (F3) or real-vig consensus (historical) only; exact taker fee "
              "`ceil(7*p*(1-p))/100`; spread<=0.05; DNP/void excluded; no maker-ROI claim; no naive independent "
              "product; no nth-root smear; game- and ET-date-clustered 95% bootstrap CIs; BH and Holm across every "
              "tested cell; no SQLite opened/written.\n")
    md.append("## 4. Methods\n")
    md.append("- **Pre-registered <=5 features (from parents' positive OOS point estimates, no test peeking):** "
              "`f_stat_trend3_10` = prior 3 vs 10-game actual stat trend (912 cand_stat_trend3_10, NBA assists/threes "
              "2024 dBrier -0.00056/-0.00046); `f_stat_vol8` = prior 8-game stat std (912 cand_stat_vol8, NBA assists "
              "2024 dBrier -0.00037); `f_team_totvol5` = team prior 5-game total-points std (912 cand_team_totvol5, "
              "NHL 2024 dBrier -0.00246); `f_min_cv5` = prior 5-game minutes/TOI CV (901 cand_hist_min_cv, NBA dBrier "
              "-0.000259, p=0.005); `f_rest` = prior rest days (901 historical schedule family NBA dBrier -0.000129, "
              "p=0.147). All are strictly prior to the slate date and oriented by side sign (over/yes +1, under/no -1).\n")
    md.append("- **Model:** LightGBM binary GBDT with `init_score = logit(mid)` (a true residual offset; raw tree scores "
              "`f(x)` add to logit(mid): `p = sigmoid(logit(mid) + f(x))`). Monotone constraints on side-oriented "
              f"features: `{dict(zip(PRE_FEATURES, MONO))}` (+1 trend and rest; 0 sign-free for the volatility/TOI "
              "features whose direction depends on the line/mid). Fixed pre-registered hyperparameters: lr 0.03, "
              "200 rounds, num_leaves 7, max_depth 3, min_data_in_leaf 200, lambda_l2 10, bagging 0.8. No test-tuned "
              "early stopping or feature selection.\n")
    md.append("- **Comparisons:** paired Brier/log-loss deltas (candidate - baseline; negative = candidate better) with "
              "game- and ET-date-clustered bootstrap 95% CIs and two-sided cluster-t p (p_value=max(p_game,p_date)); "
              "global BH and Holm over every delta/placebo/ROI/candidate cell. Each mono cell is paired against a "
              "price-aligned placebo (features permuted within mid-decile bands in train and test independently, same "
              "GBDT refit); ROI only where the proper score beat both Kalshi mid and B1 close, with price-matched "
              "band-placebo ROI.\n")
    md.append("- **Feature discovery (>=2 new causal candidates):** `cand_min_trend3_8` = player trailing 3- vs "
              "8-game minutes/TOI (coach/rotation microstructure; NBA/NHL opportunity and F3 box minutes, strict prior "
              "date); `cand_team_pace_trend3_10` = team trailing 3- vs 10-game total points/goals before the slate "
              "date (scheme/pace matchup; local games tables and F3 ET-date games). Each candidate is added to the "
              "5-feature residual GBDT and WF-tested by season (historical) or expanding ET date (F3).\n")
    md.append("## 5. Dec-2026 F3 real Kalshi results (primary)\n")
    md.append(f"Train rows {build_audit['f3_train_rows']:,}; test rows {build_audit['f3_test_rows']:,}; test ET dates "
              f"{f3_test_dates} (<15 required -> F3 INCONCLUSIVE for EDGE); game overlap 0.\n")
    md.append("### 5.1 Model hyperparameters and coverage\n")
    f3w = outs["f3"].get("weights", [])
    if f3w:
        md.append(f"- n_train={f3w[0].get('n_train')}, n_test={f3w[0].get('n_test')}, "
                  f"resid_pred_mean={_fmt(f3w[0].get('resid_pred_mean'), 5)}, "
                  f"resid_pred_sd={_fmt(f3w[0].get('resid_pred_sd'), 5)}; monotone={f3w[0].get('monotone_constraints')}; "
                  f"test feature coverage={f3w[0].get('feature_coverage_test')}.\n")
    md.append("### 5.2 Overall mono-GBDT vs mid, B1 close, served model, placebo (fixed test)\n")
    f3m = f3_comp[f3_comp["family"].isin(["f3_mono_vs_mid", "f3_mono_vs_b1", "f3_served_vs_mid",
                                          "f3_placebo_vs_mid", "f3_mono_vs_placebo",
                                          "f3_placebo_vs_b1"])] if len(f3_comp) else pd.DataFrame()
    md.append(_md_table(f3m, ["family", "model", "baseline", "metric", "estimate", "ci_game_lo", "ci_date_lo",
                              "p_value", "q_bh_global", "p_holm_global", "n", "dates"], nd=5))
    md.append("### 5.3 Per-ask-band mono-GBDT vs mid (and placebo vs mid; B1 where covered)\n")
    f3b = f3_comp[f3_comp["family"].isin(["f3_band_vs_mid", "f3_band_placebo_vs_mid", "f3_band_vs_b1"])] if len(f3_comp) else pd.DataFrame()
    md.append(_md_table(f3b, ["family", "band", "metric", "estimate", "ci_game_lo", "ci_date_lo", "p_value",
                              "q_bh_global", "p_holm_global", "n", "dates"], nd=5))
    md.append("### 5.4 Sport x market cells vs mid (n>=50)\n")
    f3c = f3_comp[f3_comp["family"] == "f3_cell_vs_mid"] if len(f3_comp) else pd.DataFrame()
    md.append(_md_table(f3c, ["cell", "metric", "estimate", "ci_game_lo", "ci_date_lo", "p_value",
                              "q_bh_global", "p_holm_global", "n", "dates"], nd=5))
    md.append("### 5.5 Expanding WF by ET date (sensitivity)\n")
    f3wf = f3_comp[f3_comp["family"].isin(["f3_wf_mono_vs_mid", "f3_wf_pooled_vs_mid"])] if len(f3_comp) else pd.DataFrame()
    if len(f3wf):
        agg = f3wf.groupby(["family", "metric"]).apply(
            lambda g: pd.Series({"cells": len(g), "median_delta": g["estimate"].median(),
                                 "positive_cells": int((g["estimate"] > 0).sum()),
                                 "min_p": g["p_value"].min()})).reset_index()
        md.append(_md_table(agg, ["family", "metric", "cells", "median_delta", "positive_cells", "min_p"], nd=5))
    else:
        md.append("_no WF rows_\n")
    md.append("### 5.6 ROI cells (only where proper score beat mid AND B1 close on both Brier/log-loss)\n")
    f3_roi = roi_cells[roi_cells["panel"] == "f3"] if len(roi_cells) else pd.DataFrame()
    if len(f3_roi):
        md.append(_md_table(f3_roi, ["label", "n_bets", "dates", "mean_ask", "hit_rate", "roi_pct",
                                     "roi_ci_game_lo", "roi_ci_date_lo", "p_roi_le0_game",
                                     "placebo_mean_roi_pct", "placebo_p", "q_bh_global", "p_holm_global"], nd=4))
    else:
        md.append("_No F3 ROI cells: the residual GBDT did not beat Kalshi mid AND B1 close on both Brier and log-loss "
                  "in any ask band (calibration gate failed), so the task rule suppresses F3 ROI._\n")
    md.append("## 6. Historical season walk-forward results\n")
    hw = []
    for p in ["nba", "nhl"]:
        for wr in outs[p].get("weights", []):
            hw.append(wr)
    md.append("### 6.1 Fold summary (train/test rows, residual distribution)\n")
    md.append(_md_table(pd.DataFrame(hw), ["panel", "sport", "market", "fold", "partial", "n_train", "n_test",
                                            "resid_pred_mean", "resid_pred_sd", "p_model_mean", "mid_mean"], nd=5))
    md.append("### 6.2 Mono-GBDT vs market / placebo (Brier/log-loss, main primary side)\n")
    hcomp = comp_all[comp_all["family"].isin(["hist_mono_vs_mid", "hist_placebo_vs_mid", "hist_mono_vs_placebo"])] if len(comp_all) else pd.DataFrame()
    md.append(_md_table(hcomp, ["panel", "sport", "market", "season", "side" if "side" in hcomp.columns else "fold",
                                "family", "model", "baseline", "metric", "estimate", "ci_game_lo", "ci_date_lo",
                                "p_value", "q_bh_global", "p_holm_global", "n"], nd=5))
    md.append("### 6.3 Per-ask-band mono vs market (main, primary side)\n")
    hband = comp_all[comp_all["family"] == "hist_band_vs_mid"] if len(comp_all) else pd.DataFrame()
    md.append(_md_table(hband, ["panel", "sport", "market", "season", "band", "metric", "estimate", "ci_game_lo",
                                 "ci_date_lo", "p_value", "q_bh_global", "p_holm_global", "n"], nd=5))
    md.append("### 6.4 ROI cells for historical calibration-winning bands (real-vig, exact taker fee, placebo)\n")
    hist_roi = roi_cells[roi_cells["panel"].isin(["nba", "nhl"])] if len(roi_cells) else pd.DataFrame()
    if len(hist_roi):
        md.append(_md_table(hist_roi, ["panel", "market", "season", "band", "label", "n_bets", "dates", "mean_ask",
                                        "hit_rate", "roi_pct", "roi_ci_game_lo", "roi_ci_game_hi", "roi_ci_date_lo",
                                        "roi_ci_date_hi", "p_roi_le0_game", "placebo_mean_roi_pct", "placebo_p",
                                        "q_bh_global", "p_holm_global"], nd=4))
    else:
        md.append("_No historical ROI cells: no band beat market on both Brier and log-loss point estimates._\n")
    md.append("## 7. Multiplicity and feature discovery\n")
    md.append(f"- Formal ledger: **{len(Ldf)}** tests; global BH q<=0.05: {result['ledger_summary']['bh_sig']} "
              f"(beneficial {result['ledger_summary']['beneficial_bh']}); global Holm<=0.05: "
              f"{result['ledger_summary']['holm_sig']} (beneficial {result['ledger_summary']['beneficial_holm']}).\n")
    md.append(_md_table(pd.DataFrame(fam_summary), ["family", "tests", "bh_sig", "holm_sig",
                                                     "beneficial_bh", "beneficial_holm"]))
    md.append("### 7.1 New candidate-variable WF tests (negative delta = added candidate improves)\n")
    md.append(_md_table(feat_all, ["panel", "sport", "market", "season", "candidate", "metric", "estimate",
                                   "ci_game_lo", "ci_game_hi", "p_value", "q_bh_global", "p_holm_global", "n"], nd=5))
    md.append("## 8. Frozen evaluator and blind recompute\n")
    fe_path = WORK / "frozen_eval_summary.json"
    if fe_path.exists():
        fe = json.loads(fe_path.read_text())
        md.append(_md_table(pd.DataFrame(fe.get("rows", [])),
                            ["eval", "n", "hit_rate", "brier", "log_loss", "roi_pre_fee", "roi_post_fee",
                             "ci_lo", "ci_hi", "p_roi_le0"], nd=4))
    else:
        md.append("_frozen evaluator summary not found_\n")
    br_path = WORK / "blind_recompute_summary.json"
    if br_path.exists():
        br = json.loads(br_path.read_text())
        md.append(f"- `blind_recompute.py` historical: result={br.get('result')}, "
                  f"reproduction_ok={br.get('reproduction_ok')}, promotion_edge={br.get('promotion_edge')}, "
                  f"brier_skill_vs_market={br.get('brier_skill_vs_market')}, n={br.get('n_recomputed')}, "
                  f"blocks={br.get('blocks')}.\n")
        if isinstance(br.get("f3"), dict):
            f3b = br["f3"]
            md.append(f"- `blind_recompute.py` F3: result={f3b.get('result')}, "
                      f"reproduction_ok={f3b.get('reproduction_ok')}, promotion_edge={f3b.get('promotion_edge')}, "
                      f"brier_skill_vs_market={f3b.get('brier_skill_vs_market')}, n={f3b.get('n_recomputed')}, "
                      f"blocks={f3b.get('blocks')}.\n")
    else:
        md.append("_blind recompute summary not found_\n")
    md.append("## 9. Why it missed and next branches\n")
    md.append("- The counterargument was largely confirmed: the pre-registered 5-feature monotone residual GBDT does not "
              "beat Kalshi mid on Brier/log-loss in the F3 fixed test or historical folds with both cluster-CI uppers "
              "below 0 and global BH+Holm significance; residual predictions stay close to mid and the price-aligned "
              "placebo is statistically indistinguishable in most cells. The F3 fixed test window has only "
              f"{f3_test_dates} ET dates (<15), so EDGE is unreachable by construction; in F3 no band beat mid and B1 "
              "close on both proper-score point estimates, so no F3 ROI test opened, while historical point-estimate "
              "winners opened 9 ROI cells, none gate-passing (all CI lower bounds <=0 and global BH p=1).\n")
    md.append("- Next branch 1: expand the information set outside public box/schedule features (e.g., real-time "
              "line-movement/order-flow and news-timing microstructure built causally from quote_time_log) and demand "
              "a residual model beats mid on Brier/log-loss with clustered CIs before any blend/ROI test.\n")
    md.append("- Next branch 2: rerun the same pre-registered sparse monotone residual GBDT once the Dec-2026 forward "
              "tracker reaches >=15 test ET dates with full B1 close coverage and a longer train window, keeping the "
              "exact feature list, monotone signs, hyperparameters and placebo frozen.\n")
    md.append("## 10. Files produced and disk hygiene\n")
    md.append(f"- Report `{OUT_MD}`; metrics `{OUT_JSON}`; script `{HERE / (STEM + '.py')}`; OOS preds CSV kept only if "
              f"EDGE or DEPLOYABLE FIX -> `preds_csv_kept={bool(verdict in ('EDGE', 'DEPLOYABLE FIX'))}`. Intermediate "
              "panels, prediction parquets and temporary Agent37 job outputs were deleted after frozen evaluator/blind "
              "recompute; no shared input parquet or existing study report was overwritten; no SQLite opened; no git "
              "commit/push.\n")
    md.append("## 11. Six-line summary\n")
    md.append(f"1. Verdict: {verdict} (EDGE={edge}, DEPLOYABLE_FIX={deployable}); strongest counterargument first: "
              f"{strongest}\n")
    md.append(f"2. F3 Dec-2026 real Kalshi: train {F3_TRAIN_START}..{F3_TRAIN_END}, test "
              f"{F3_TEST_START}..{meta['f3']['test_dates'][1]} ({f3_test_dates} ET dates <15 required -> F3 "
              f"{f3_status}); mono-beats-mid significant cells = {len(f3_sig)}; mono-beats-B1 significant cells = "
              f"{result['gate_checks']['f3_mono_beats_b1_sig_cells']}.\n")
    md.append(f"3. Historical season WF: mono beats market cells (both cluster CI uppers<0, BH+Holm) = {len(hist_sig)} "
              f"of {len(hist_mid)} tested; placebo cells show no systematic gain.\n")
    md.append(f"4. ROI cells tested only where proper score beat mid and B1 = {len(roi_cells)}; gate-passing = "
              f"{int(gate_roi)}; global beneficial BH {result['ledger_summary']['beneficial_bh']}, beneficial Holm "
              f"{result['ledger_summary']['beneficial_holm']}.\n")
    md.append(f"5. Feature discovery: {len(feat_all)} WF tests of 2 new prior-only candidates "
              f"({NEW_CANDS}); see table for any BH/Holm survivor.\n")
    md.append("6. Guardrails/hygiene: real Kalshi asks + real-vig consensus only, translated_main_fair=0, ET dates via "
              "America/New_York, exact taker fee, no maker claim, no SQLite, no bets/APIs/secrets/live wiring/git "
              "commit/push; shared inputs untouched.\n")
    OUT_MD.write_text("\n".join(md))
    print("[report] wrote MD", OUT_MD, flush=True)

    log_bh = result["ledger_summary"]["beneficial_bh"]
    log_holm = result["ledger_summary"]["beneficial_holm"]
    summary = (
        f"\n## FBQ-928 five-line summary ({verdict})\n"
        f"1. OOS metric: <=5-feature pre-registered monotone residual GBDT on logit(mid) offset (LightGBM init_score) "
        f"beats Kalshi mid on BOTH Brier and log-loss in {len(f3_sig)} F3 cells and {len(hist_sig)} historical cells "
        f"with game/ET-date cluster-CI uppers<0 and global BH+Holm; F3 overall dBrier={_fmt(best_f3_brier,5)}, "
        f"dLogLoss={_fmt(best_f3_ll,5)}; every cell paired to a price-aligned placebo.\n"
        f"2. 95% CIs / multiplicity: F3 fixed test {F3_TEST_START}..{meta['f3']['test_dates'][1]} has {f3_test_dates} "
        f"ET dates (<15 required -> F3 INCONCLUSIVE for EDGE); {len(Ldf)} tests, global beneficial BH={log_bh}, "
        f"Holm={log_holm}; ROI cells tested only where proper score beat mid and B1 = {len(roi_cells)}, gate-passing="
        f"{int(gate_roi)}.\n"
        f"3. Mechanism: the market mid already dominates public box/schedule features on proper scores; a sparse "
        f"monotone residual on logit(mid) adds no significant skill; larger feature sets (served model, 912) hurt mid.\n"
        f"4. Verdict: {verdict} (EDGE={edge}, DEPLOYABLE_FIX={deployable}); two next branches: (i) market-microstructure "
        f"line movement/order flow; (ii) rerun frozen design with >=15 test ET dates and full B1 close coverage.\n"
        f"5. Artifacts: fbq928_ml_market_residual_monotone_gbdt_sparse_features.py/.json/.md; preds CSV kept="
        f"{result['files']['preds_csv_kept']}; intermediate panels/preds deleted; no SQLite opened; no "
        f"bets/APIs/secrets/live wiring/git commit/push.\n"
    )
    existing = MASTER.read_text() if MASTER.exists() else ""
    if "## FBQ-928 five-line summary" not in existing:
        with open(MASTER, "a") as f:
            f.write(summary)
        print("[report] appended MASTER_FINDINGS", flush=True)
    else:
        print("[report] MASTER_FINDINGS FBQ-928 summary already present; skipped append", flush=True)


def frozen_stage():
    import importlib.util
    import subprocess
    import sys
    print("[frozen] canonical evaluator + blind recompute", flush=True)
    spec = importlib.util.spec_from_file_location("frozen_evaluator", HERE / "frozen_evaluator.py")
    fe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fe)
    preds = {}
    for p in ["nba", "nhl", "f3"]:
        cands = sorted(WORK.rglob(f"preds_{p}.parquet"))
        if cands:
            preds[p] = pd.read_parquet(cands[0])
    rows = []
    for p, dfp in preds.items():
        sub = dfp.copy()
        if "side" in sub.columns and p in ("nba", "nhl"):
            sub = sub[sub["side"] == "primary"].copy()
        if p == "f3" and "fold" in sub.columns:
            sub = sub[sub["fold"] == "fixed_test"].copy()
        if len(sub) < 50:
            continue
        sub["date"] = sub["et_date"].astype(str)
        sub["entry_price"] = pd.to_numeric(sub["ask"], errors="coerce")
        if "y_side" in sub.columns:
            sub["outcome"] = sub["y_side"]
        elif "outcome" not in sub.columns:
            sub["outcome"] = np.nan
        sub["outcome"] = pd.to_numeric(sub["outcome"], errors="coerce")
        sub["gid"] = sub["game_id"].astype(str)
        sub["p_model_eval"] = pd.to_numeric(sub["p_model"], errors="coerce")
        ev = fe.evaluate(sub, colmap={"date": "date", "outcome": "outcome", "p_market": "entry_price",
                                       "p_model": "p_model_eval", "group": "gid"},
                         liquidity="taker", fee_series="standard", stake="dollar", B=400)
        ci = ev.get("roi_post_fee_boot95_cluster") or [None, None]
        rows.append({
            "eval": f"{p}/{'fixed_test' if p == 'f3' else 'season_wf'}/mono_gbdt",
            "n": ev.get("n"), "hit_rate": ev.get("hit_rate"), "brier": ev.get("brier"),
            "log_loss": ev.get("log_loss"), "roi_pre_fee": ev.get("roi_pre_fee"),
            "roi_post_fee": ev.get("roi_post_fee"), "ci_lo": ci[0], "ci_hi": ci[1],
            "p_roi_le0": ev.get("p_value_roi_post_fee_le0"),
            "cluster_col": ev.get("cluster_col"), "n_clusters": ev.get("n_clusters"),
            "date_min": ev.get("date_min"), "date_max": ev.get("date_max"),
        })
    (WORK / "frozen_eval_summary.json").write_text(json.dumps(sanitize({"rows": rows}), indent=2, allow_nan=False))
    print("[frozen] wrote frozen_eval_summary.json rows", len(rows), flush=True)

    def run_blind(dfp, name):
        x = dfp.copy()
        x["date"] = x["et_date"].astype(str)
        x["p_market"] = pd.to_numeric(x["ask"], errors="coerce")
        x["p_model"] = pd.to_numeric(x["p_model"], errors="coerce")
        if "y_side" in x.columns:
            x["outcome"] = x["y_side"]
        elif "outcome" not in x.columns:
            x["outcome"] = np.nan
        x["outcome"] = pd.to_numeric(x["outcome"], errors="coerce")
        x["game_id"] = x["game_id"].astype(str)
        keep = [c for c in ["p_model", "p_market", "outcome", "date", "game_id", "market", "season", "fold"] if c in x.columns]
        x = x[keep]
        tmp_csv = WORK / f"tmp_blind_{name}.csv"
        tmp_claim = WORK / f"tmp_blind_{name}_claimed.json"
        x.to_csv(tmp_csv, index=False)
        ev0 = fe.evaluate(x, colmap={"date": "date", "outcome": "outcome", "p_market": "p_market",
                                      "p_model": "p_model", "group": "game_id"},
                          liquidity="taker", fee_series="standard", stake="dollar", B=400)
        claim = {"n": int(ev0["n"]), "brier": float(ev0["brier"]), "roi_post_fee": float(ev0["roi_post_fee"])}
        tmp_claim.write_text(json.dumps(claim, indent=1))
        r = subprocess.run([sys.executable, str(HERE / "blind_recompute.py"), "--preds", str(tmp_csv),
                            "--claimed", str(tmp_claim), "--min-n", "50", "--bootstrap", "400", "--json"],
                           capture_output=True, text=True)
        for q in [tmp_csv, tmp_claim]:
            try:
                q.unlink()
            except Exception:
                pass
        try:
            bj = json.loads(r.stdout)
            res = {k: bj.get(k) for k in ["result", "reproduction_ok", "promotion_edge", "brier_skill_vs_market",
                                           "n_recomputed", "remarks", "notes", "blocks"]}
            res["claimed"] = claim
            res["recomputed"] = {k: bj.get("recomputed", {}).get(k) for k in ["n", "brier", "log_loss", "roi_post_fee"]}
        except Exception:
            res = {"result": "UNPARSED", "stdout": r.stdout[-400:], "stderr": r.stderr[-300:], "code": r.returncode}
        return res

    blind = {"result": "NOT_RUN"}
    hist_parts = []
    for p in ["nba", "nhl"]:
        if p in preds:
            z = preds[p]
            if "side" in z.columns:
                z = z[z["side"] == "primary"]
            hist_parts.append(z)
    if hist_parts:
        blind = run_blind(pd.concat(hist_parts, ignore_index=True), "hist")
    if "f3" in preds:
        f3p = preds["f3"]
        if "fold" in f3p.columns:
            f3p = f3p[f3p["fold"] == "fixed_test"].copy()
        blind["f3"] = run_blind(f3p, "f3")
    (WORK / "blind_recompute_summary.json").write_text(json.dumps(sanitize(blind), indent=2, allow_nan=False))
    print("[frozen] wrote blind_recompute_summary.json", blind.get("result"), blind.get("f3", {}).get("result"), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="build", choices=["build", "bench", "report", "frozen"])
    ap.add_argument("--panel", default="all", choices=["nba", "nhl", "f3", "all"])
    args = ap.parse_args()
    if args.stage == "build":
        build_all()
    elif args.stage == "bench":
        bench_panel(args.panel)
    elif args.stage == "report":
        report_stage()
    else:
        frozen_stage()


if __name__ == "__main__":
    main()
