#!/usr/bin/env python3
"""FBQ-831: Right-tail ceiling YES T7 -- NCAAB high-alt player points, rebounds,
and assists ceilings (research-only)."""
from __future__ import annotations

import gc
import glob
import importlib.util
import json
import math
import os
import re
import subprocess
import time
import unicodedata
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import skew

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
STEM = "fbq831_rt_ncaab_high_alt_points_reb_ceiling_breakout_yes"
A37_IN = os.environ.get("AGENT37_INPUT_DIR")
A37_OUT = os.environ.get("AGENT37_OUTPUT_DIR")
OFFLOAD = bool(A37_IN and A37_OUT)
if OFFLOAD:
    # Agent37 cloud sandbox: read exported inputs from AGENT37_INPUT_DIR,
    # write results to AGENT37_OUTPUT_DIR (cwd is AGENT37_INPUT_DIR).
    IN = os.path.join(A37_IN, "a37_inputs")
    if not os.path.isdir(IN):
        IN = A37_IN
    OUT_DIR = A37_OUT
    OUT_JSON = os.path.join(OUT_DIR, STEM + ".json")
    OUT_MD = os.path.join(OUT_DIR, STEM + ".md")
    OUT_PREDS = os.path.join(OUT_DIR, STEM + "_preds.csv")
    MASTER = None
    MAKER_SIM_PATH = os.path.join(IN, "maker_fill_simulator.py")
    SHADOW_SIM = os.path.join(IN, "shadow_sim.parquet")
    CBB = os.path.join(IN, "cbb")
    ODDS_GLOB = os.path.join(IN, "ncaab_close", "*.parquet")
    QLOG_GLOB = os.path.join(IN, "__absent_quote_time_log__", "*.parquet")
    RESULTS_PATH = os.path.join(IN, "__absent_results__.jsonl")
    FS_LEGS = os.path.join(IN, "__absent_fs_parlay_legs__.parquet")
    KP_DIR = os.path.join(IN, "kenpom")
    ENV_AUDIT = os.path.join(IN, "env_audit.json")
else:
    OUT_DIR = HERE
    OUT_JSON = os.path.join(HERE, STEM + ".json")
    OUT_MD = os.path.join(HERE, STEM + ".md")
    OUT_PREDS = os.path.join(HERE, STEM + "_preds.csv")
    MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
    MAKER_SIM_PATH = os.path.join(HERE, "maker_fill_simulator.py")
    SHADOW_SIM = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
    CBB = os.path.join(ROOT, "data", "cbb")
    ODDS_GLOB = os.path.join(ROOT, "data", "odds_api_historical", "event_odds",
                             "sport=ncaab", "kind=close", "*.parquet")
    QLOG_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log",
                             "log", "*.parquet")
    RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
    FS_LEGS = os.path.join(HERE, "fs_parlay_legs.parquet")
    KP_DIR = os.path.join(ROOT, "data", "_guardian_paid_feeds", "kenpom", "2026-12-26")
    ENV_AUDIT = None

SEED = 8312026
B_BOOT = 800
FEE_TAKER = 0.07
SPREAD_MAX = 0.05
BAD_MMDD = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
T0 = time.time()

MARKETS = {
    "player_points": {"stat": "points", "rungs": [19.5, 24.5, 29.5],
                      "offsets": [-6.0, -3.0, 0.0, 3.0, 6.0]},
    "player_rebounds": {"stat": "rebounds", "rungs": [9.5, 11.5],
                        "offsets": [-3.0, -1.5, 0.0, 1.5, 3.0]},
    "player_assists": {"stat": "assists", "rungs": [5.5, 7.5],
                       "offsets": [-2.0, -1.0, 0.0, 1.0, 2.0]},
}
PRIMARY_RUNG = {"player_points": 19.5, "player_rebounds": 9.5,
                "player_assists": 5.5}
FAM_HIGH_LINES = {"player_points": 19.5, "player_rebounds": 9.5,
                  "player_assists": 5.5}
FAM_EXT_LINES = {"player_points": 24.5, "player_rebounds": 11.5,
                 "player_assists": 7.5}
CANDIDATES = [
    ("nv_pace_eff_mismatch",
     "pred_pace/100 x (own_prior_off_eff - opp_prior_def_eff) x prior_min/32"),
    ("nv_ft_ceiling",
     "opponent prior defensive foul rate (per 100 poss) x player prior FTA per minute x 36"),
    ("nv_orb_mismatch",
     "(0.5 x (own prior ORB rate + opp prior ORB allowed rate) - 0.28) x player prior ORB per minute x 36"),
    ("nv_rest_days",
     "days since player's previous game (clipped 0-14; fatigue/schedule physicality)"),
    ("nv_shot_geometry",
     "player prior 3PA per minute x predicted pace x prior minutes/32 (shot-diet geometry)"),
]


def log(msg):
    print(f"[FBQ-831 {time.time() - T0:7.1f}s] {msg}", flush=True)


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


def normname(x):
    s = unicodedata.normalize("NFKD", str(x)).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", "").replace("'", "").replace("-", " ")
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def to_et_date(series):
    return pd.to_datetime(series, utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")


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
    return {"val": val,
            "ci95": [float(lo) if lo is not None else None,
                     float(hi) if hi is not None else None],
            "p_le0": p_le0}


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
    if OFFLOAD:
        return False
    try:
        r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch",
                            os.path.relpath(path, ROOT)], capture_output=True, text=True)
        return r.returncode == 0
    except Exception:
        return False


def safe_out(path):
    if os.path.exists(path) and git_tracked(path):
        base, ext = os.path.splitext(path)
        k = 2
        while os.path.exists(f"{base}_v{k}{ext}"):
            k += 1
        return f"{base}_v{k}{ext}"
    return path




# ---------------------------------------------------------------------------
# 1. Load NCAAB player box scores and build strictly prior-only features
# ---------------------------------------------------------------------------
def load_regular_box():
    con = duckdb.connect()
    pfiles = [os.path.join(CBB, f"player_box_{y}.parquet") for y in range(2023, 2028)]
    pcols = ("game_id, season, game_date_time, athlete_id, "
             "athlete_display_name, team_id, opponent_team_id, minutes, "
             "field_goals_attempted, three_point_field_goals_attempted, "
             "free_throws_attempted, offensive_rebounds, rebounds, assists, points, "
             "starter, did_not_play, home_away")
    p = con.execute(
        f"SELECT {pcols} FROM read_parquet({pfiles!r}, union_by_name=true) "
        "WHERE season_type = 2 AND did_not_play = false AND minutes > 0").fetchdf()
    tfiles = [os.path.join(CBB, f"team_box_{y}.parquet") for y in range(2023, 2028)]
    tcols = ("game_id, season, game_date_time, team_id, "
             "opponent_team_id, team_score, opponent_team_score, "
             "field_goals_attempted, three_point_field_goals_attempted, "
             "free_throws_attempted, offensive_rebounds, defensive_rebounds, "
             "turnovers, fouls")
    t = con.execute(
        f"SELECT {tcols} FROM read_parquet({tfiles!r}, union_by_name=true) "
        "WHERE season_type = 2").fetchdf()
    con.close()
    p["et_dt"] = pd.to_datetime(p["game_date_time"], utc=True).dt.tz_convert(ET)
    p["et_date"] = p["et_dt"].dt.strftime("%Y-%m-%d")
    t["et_dt"] = pd.to_datetime(t["game_date_time"], utc=True).dt.tz_convert(ET)
    t["et_date"] = t["et_dt"].dt.strftime("%Y-%m-%d")
    return p, t


def build_team_prior(t):
    """Prior-only team tempo / efficiency / foul / FT / ORB rates (strictly prior games)."""
    t = t.copy()
    for c in ["team_score", "opponent_team_score", "field_goals_attempted",
              "three_point_field_goals_attempted", "free_throws_attempted",
              "offensive_rebounds", "defensive_rebounds", "turnovers", "fouls"]:
        t[c] = pd.to_numeric(t[c], errors="coerce").fillna(0.0)
    opp = t[["game_id", "team_id", "team_score", "field_goals_attempted",
             "free_throws_attempted", "offensive_rebounds", "defensive_rebounds",
             "turnovers", "fouls"]].rename(columns={
                 "team_id": "opp_team_id", "team_score": "opp_team_score",
                 "field_goals_attempted": "opp_fga",
                 "free_throws_attempted": "opp_fta",
                 "offensive_rebounds": "opp_orb",
                 "defensive_rebounds": "opp_drb",
                 "turnovers": "opp_tov", "fouls": "opp_fouls"})
    t = t.merge(opp, left_on=["game_id", "opponent_team_id"],
                right_on=["game_id", "opp_team_id"], how="left")
    t["opp_team_score"] = t["opponent_team_score"].fillna(t["opp_team_score"])
    for c in ["opp_team_score", "opp_fga", "opp_fta", "opp_orb", "opp_drb",
              "opp_tov", "opp_fouls"]:
        t[c] = pd.to_numeric(t[c], errors="coerce").fillna(0.0)
    t["poss"] = t["field_goals_attempted"] + 0.44 * t["free_throws_attempted"] - t["offensive_rebounds"] + t["turnovers"]
    t["poss_opp"] = t["opp_fga"] + 0.44 * t["opp_fta"] - t["opp_orb"] + t["opp_tov"]
    t["_pace"] = 0.5 * (t["poss"] + t["poss_opp"])
    t["_off_eff"] = 100.0 * t["team_score"] / t["poss"].replace(0, np.nan)
    t["_def_eff"] = 100.0 * t["opp_team_score"] / t["poss_opp"].replace(0, np.nan)
    t["_ft_rate"] = t["free_throws_attempted"] / t["field_goals_attempted"].replace(0, np.nan)
    t["_three_pt_rate"] = t["three_point_field_goals_attempted"] / t["field_goals_attempted"].replace(0, np.nan)
    t["_orb_rate"] = t["offensive_rebounds"] / (t["offensive_rebounds"] + t["opp_drb"]).replace(0, np.nan)
    t["_opp_orb_allowed"] = t["opp_orb"] / (t["opp_orb"] + t["defensive_rebounds"]).replace(0, np.nan)
    t["_foul_rate"] = 100.0 * t["fouls"] / t["poss"].replace(0, np.nan)
    t["_to_rate"] = t["turnovers"] / t["poss"].replace(0, np.nan)
    metrics = ["pace", "off_eff", "def_eff", "ft_rate", "three_pt_rate",
               "orb_rate", "opp_orb_allowed", "foul_rate", "to_rate"]
    for m in metrics:
        t["_" + m] = pd.to_numeric(t["_" + m], errors="coerce").replace([np.inf, -np.inf], np.nan).fillna(0.0)
    t = t.sort_values(["team_id", "et_dt", "game_id"]).reset_index(drop=True)
    t["t_prior_n"] = t.groupby("team_id").cumcount().astype(float)
    pn = t["t_prior_n"].replace(0, np.nan)
    for m in metrics:
        s = t["_" + m]
        psum = s.groupby(t["team_id"]).cumsum() - s
        t["t_prior_" + m] = psum / pn
    keep = (["game_id", "team_id", "t_prior_n"] +
            ["t_prior_" + m for m in metrics])
    return t[keep].copy()


def build_panel():
    p, t = load_regular_box()
    log(f"loaded regular player_box rows={len(p)} team_box rows={len(t)}")
    team_prior = build_team_prior(t)
    del t
    gc.collect()
    # played rows only: DNP and 0-minute rows excluded from all outcomes/scoring
    p = p[(p["did_not_play"] == False) & (pd.to_numeric(p["minutes"], errors="coerce") > 0)].copy()  # noqa: E712
    p = p.sort_values(["athlete_id", "et_dt", "game_id"]).reset_index(drop=True)
    p["norm_name"] = p["athlete_display_name"].map(normname)
    p["mmdd"] = pd.to_datetime(p["et_date"]).dt.strftime("%m-%d")
    for c in ["minutes", "points", "rebounds", "assists", "field_goals_attempted",
              "three_point_field_goals_attempted", "free_throws_attempted",
              "offensive_rebounds", "starter"]:
        p[c] = pd.to_numeric(p[c], errors="coerce").fillna(0.0)
    p["prior_n"] = p.groupby("athlete_id").cumcount().astype(float)
    pn = p["prior_n"].replace(0, np.nan)
    for col, tag in [("points", "points"), ("rebounds", "rebounds"),
                     ("assists", "assists"), ("minutes", "min"),
                     ("field_goals_attempted", "fga"),
                     ("three_point_field_goals_attempted", "3pa"),
                     ("free_throws_attempted", "fta"),
                     ("offensive_rebounds", "orb")]:
        s = p[col]
        psum = s.groupby(p["athlete_id"]).cumsum() - s
        pmean = psum / pn
        p["prior_" + tag + "_mean"] = pmean
        if tag in ("points", "rebounds", "assists", "min"):
            sq = s * s
            psq = sq.groupby(p["athlete_id"]).cumsum() - sq
            var = (psq - (psum ** 2) / pn) / (pn - 1.0).replace(0, np.nan)
            p["prior_" + tag + "_sd"] = np.sqrt(np.clip(var, 0.0, None))
    p["prior_starter_rate"] = (p["starter"].groupby(p["athlete_id"]).cumsum() - p["starter"]) / pn
    p["prior_fta_per_min"] = p["prior_fta_mean"] / p["prior_min_mean"].replace(0, np.nan)
    p["prior_orb_per_min"] = p["prior_orb_mean"] / p["prior_min_mean"].replace(0, np.nan)
    p["prior_3pa_per_min"] = p["prior_3pa_mean"] / p["prior_min_mean"].replace(0, np.nan)
    p["prior_pts_per_min"] = p["prior_points_mean"] / p["prior_min_mean"].replace(0, np.nan)
    # rest days since player's previous game (schedule/fatigue)
    prev_d = p.groupby("athlete_id")["et_date"].shift(1)
    rest = (pd.to_datetime(p["et_date"]) - pd.to_datetime(prev_d)).dt.days
    p["rest_days"] = rest.fillna(7.0).clip(0, 14).astype(float)
    # prior empirical exceedance rate/count at each rung (strictly prior player games)
    for mkt, spec in MARKETS.items():
        stat = spec["stat"]
        for line in spec["rungs"]:
            ind = (p[stat] > line).astype(float)
            ph = ind.groupby(p["athlete_id"]).cumsum() - ind
            rid = f"{stat}_{line}"
            p["ph_" + rid] = ph
            p["pr_" + rid] = ph / pn
    # own and opponent strictly prior team features merged on (game_id, team_id)
    tcols = ["t_prior_n", "t_prior_pace", "t_prior_off_eff", "t_prior_def_eff",
             "t_prior_ft_rate", "t_prior_three_pt_rate", "t_prior_orb_rate",
             "t_prior_opp_orb_allowed", "t_prior_foul_rate", "t_prior_to_rate"]
    own = team_prior[["game_id", "team_id"] + tcols].rename(
        columns={c: "own_" + c for c in tcols})
    opp = team_prior[["game_id", "team_id"] + tcols].rename(
        columns={"team_id": "opponent_team_id",
                 **{c: "opp_" + c for c in tcols}})
    p = p.merge(own, on=["game_id", "team_id"], how="left")
    p = p.merge(opp, on=["game_id", "opponent_team_id"], how="left")
    p["pred_pace"] = 0.5 * (p["own_t_prior_pace"] + p["opp_t_prior_pace"])
    p["off_eff_mismatch"] = p["own_t_prior_off_eff"] - p["opp_t_prior_def_eff"]
    p["def_eff_mismatch"] = p["opp_t_prior_off_eff"] - p["own_t_prior_def_eff"]
    p["exp_margin"] = (p["off_eff_mismatch"] - p["def_eff_mismatch"]) * p["pred_pace"] / 100.0
    p["home_flag"] = (p["home_away"].astype(str) == "home").astype(float)
    p["nv_pace_eff_mismatch"] = p["pred_pace"] / 100.0 * p["off_eff_mismatch"] * p["prior_min_mean"] / 32.0
    p["nv_ft_ceiling"] = p["opp_t_prior_foul_rate"] * p["prior_fta_per_min"] * 36.0
    p["nv_orb_mismatch"] = (0.5 * (p["own_t_prior_orb_rate"] + p["opp_t_prior_opp_orb_allowed"]) - 0.28) * p["prior_orb_per_min"] * 36.0
    p["nv_rest_days"] = p["rest_days"]
    p["nv_shot_geometry"] = p["prior_3pa_per_min"] * p["pred_pace"] * p["prior_min_mean"] / 32.0
    p["n_team_prior"] = p["own_t_prior_n"].fillna(0) + p["opp_t_prior_n"].fillna(0)
    keep_final = [
        "game_id", "athlete_id", "et_date", "season", "mmdd", "norm_name",
        "home_away", "prior_n", "points", "rebounds", "assists",
        "prior_points_mean", "prior_points_sd", "prior_rebounds_mean",
        "prior_rebounds_sd", "prior_assists_mean", "prior_assists_sd",
        "prior_min_mean", "prior_min_sd", "prior_fta_per_min",
        "prior_orb_per_min", "prior_3pa_per_min", "prior_starter_rate",
        "prior_fga_mean", "rest_days"]
    keep_final += [c for mkt, spec in MARKETS.items()
                   for line in spec["rungs"]
                   for c in [f"ph_{spec['stat']}_{line}"]]
    keep_final += TEAM_FEATS + [c for c, _ in CANDIDATES]
    drop_cols = [c for c in p.columns if c not in set(keep_final)]
    p.drop(columns=drop_cols, inplace=True)
    for c in keep_final:
        if p[c].dtype == np.float64:
            p[c] = p[c].astype(np.float32)
    for c in ["game_id", "athlete_id"]:
        if p[c].dtype == object:
            p[c] = pd.to_numeric(p[c], errors="coerce").fillna(-1).astype(np.int64)
    p["norm_name"] = p["norm_name"].astype("category")
    p["home_away"] = p["home_away"].astype("category")
    p["mmdd"] = p["mmdd"].astype("category")
    del team_prior, own, opp
    gc.collect()
    log(f"panel played rows={len(p)} seasons={p.groupby('season').size().to_dict()}")
    return p


# ---------------------------------------------------------------------------
# 2. Modelling / evaluation helpers
# ---------------------------------------------------------------------------
TEAM_FEATS = ["pred_pace", "off_eff_mismatch", "def_eff_mismatch",
              "opp_t_prior_foul_rate", "own_t_prior_ft_rate",
              "own_t_prior_orb_rate", "opp_t_prior_opp_orb_allowed",
              "own_t_prior_three_pt_rate", "home_flag"]


def stat_feats(market):
    stat = MARKETS[market]["stat"]
    return [f"prior_{stat}_mean", f"prior_{stat}_sd", "prior_min_mean",
            "prior_min_sd", "prior_fta_per_min", "prior_orb_per_min",
            "prior_3pa_per_min", "prior_starter_rate", "prior_fga_mean",
            "rest_days"]


def prep_xy(df, feats, medians=None):
    X = df[feats].copy()
    for c in feats:
        X[c] = pd.to_numeric(X[c], errors="coerce")
    if medians is None:
        medians = {}
        for c in feats:
            v = X[c].replace([np.inf, -np.inf], np.nan)
            med = float(v.median()) if v.notna().any() else 0.0
            medians[c] = med
    for c in feats:
        X[c] = X[c].replace([np.inf, -np.inf], np.nan).fillna(medians[c])
    return X.to_numpy(dtype=np.float32), medians


def _fit_lr(X, y, lam=1.0):
    """Lean NumPy/SciPy logistic regression (standardized, mild L2), no sklearn."""
    from scipy.optimize import minimize
    X = np.asarray(X, dtype=np.float32)
    y = np.asarray(y, dtype=np.float64)
    mu = X.mean(axis=0)
    sd = X.std(axis=0)
    sd[sd < 1e-8] = 1.0
    Z = np.empty((len(X), X.shape[1] + 1), dtype=np.float64)
    Z[:, 0] = 1.0
    Z[:, 1:] = (X - mu) / sd
    n = len(y)
    l2 = lam / max(n, 1)
    def obj(w):
        z = np.clip(Z @ w, -30.0, 30.0)
        p = 1.0 / (1.0 + np.exp(-z))
        loss = (-np.mean(y * np.log(p + 1e-12) + (1.0 - y) * np.log(1.0 - p + 1e-12))
                + 0.5 * l2 * float(np.sum(w[1:] ** 2)))
        g = Z.T @ (p - y) / n
        g[1:] += l2 * w[1:]
        return loss, g
    r = minimize(obj, np.zeros(Z.shape[1]), jac=True, method="L-BFGS-B",
                 options={"maxiter": 200})
    return r.x, mu, sd


def _predict_lr(params, X):
    w, mu, sd = params
    X = np.asarray(X, dtype=np.float32)
    Z = np.empty((len(X), X.shape[1] + 1), dtype=np.float64)
    Z[:, 0] = 1.0
    Z[:, 1:] = (X - mu) / sd
    return sigmoid(Z @ w)


def fit_logit(train, test, feats, y_tr, max_rows=90000):
    idx = np.arange(len(train))
    if len(idx) > max_rows:
        rng = np.random.default_rng(SEED)
        idx = np.sort(rng.choice(idx, size=max_rows, replace=False))
    tr = train.iloc[idx]
    y = np.asarray(y_tr, float)[idx]
    Xtr, med = prep_xy(tr, feats)
    Xte, _ = prep_xy(test, feats, med)
    base = float(y.mean()) if len(y) else 0.0
    if len(y) < 20 or y.sum() < 5 or y.sum() > len(y) - 5:
        return np.full(len(test), base), med, None, base
    params = _fit_lr(Xtr, y)
    p = _predict_lr(params, Xte)
    coef = {c: float(v) for c, v in zip(feats, params[0][1:])}
    return p, med, coef, base


def tail_calibration(y, p):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    ok = np.isfinite(p) & np.isfinite(y)
    p, y = p[ok], y[ok]
    if len(p) < 10:
        return {"slope_top20pct": None, "calib_ratio_all": None,
                "calib_ratio_top20pct": None, "calib_gap_top20pct": None}
    hi = p >= np.quantile(p, 0.80)
    slope = None
    if hi.sum() >= 10 and np.std(p[hi]) > 1e-6:
        slope = float(np.cov(p[hi], y[hi])[0, 1] / np.var(p[hi]))
    return {
        "slope_top20pct": slope,
        "calib_ratio_all": float(y.mean() / max(p.mean(), 1e-9)),
        "calib_ratio_top20pct": float(y[hi].mean() / max(p[hi].mean(), 1e-9))
        if hi.any() else None,
        "calib_gap_top20pct": float((p[hi] - y[hi]).mean()) if hi.any() else None,
    }


def paired_delta_metrics(y, p_model, p_base, gid, sl_date, seed_off=0):
    y = np.asarray(y, float)
    pm = np.asarray(p_model, float)
    pb = np.asarray(p_base, float)
    ok = np.isfinite(y) & np.isfinite(pm) & np.isfinite(pb)
    y, pm, pb = y[ok], pm[ok], pb[ok]
    g = np.asarray(gid)[ok]
    d = np.asarray(sl_date)[ok]
    if len(y) < 2:
        return None
    db = (pm - y) ** 2 - (pb - y) ** 2
    dl = (-(y * np.log(np.clip(pm, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - pm, 1e-6, 1)))
          + (y * np.log(np.clip(pb, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - pb, 1e-6, 1))))
    bg = boot_mean(db, g, seed=SEED + seed_off + 11)
    bd = boot_mean(db, d, seed=SEED + seed_off + 12)
    lg = boot_mean(dl, g, seed=SEED + seed_off + 13)
    ld = boot_mean(dl, d, seed=SEED + seed_off + 14)
    return {
        "dBrier": bg["val"], "dBrier_ci_gid": bg["ci95"], "dBrier_p_gid": bg["p"],
        "dBrier_ci_date": bd["ci95"], "dBrier_p_date": bd["p"],
        "dLogLoss": lg["val"], "dLogLoss_ci_gid": lg["ci95"], "dLogLoss_p_gid": lg["p"],
        "dLogLoss_ci_date": ld["ci95"], "dLogLoss_p_date": ld["p"],
    }


def eval_dist_cell(sub, y, p_model, p_base, fold, market, rung, model_name):
    y = np.asarray(y, float)
    pm = np.asarray(p_model, float)
    pb = np.asarray(p_base, float)
    ok = np.isfinite(y) & np.isfinite(pm) & np.isfinite(pb)
    s = sub.iloc[np.where(ok)[0]]
    y, pm, pb = y[ok], pm[ok], pb[ok]
    if len(y) < 2:
        return None
    met = paired_delta_metrics(y, pm, pb, s["game_id"].astype(str).to_numpy(),
                               s["et_date"].astype(str).to_numpy(), seed_off=len(model_name) + int(rung * 10))
    tc = tail_calibration(y, pm)
    rec = {
        "fold": fold, "market": market, "rung": float(rung), "model": model_name,
        "n": int(len(y)), "player_games": int(s.groupby(["game_id", "athlete_id"]).ngroups),
        "games": int(s["game_id"].nunique()), "et_dates": int(s["et_date"].nunique()),
        "hit_rate": float(y.mean()), "mean_p_model": float(pm.mean()),
        "mean_p_b0": float(pb.mean()),
        "brier_model": brier(pm, y), "brier_b0": brier(pb, y),
        "logloss_model": logloss(pm, y), "logloss_b0": logloss(pb, y),
        "ece_model": ece10(pm, y), "ece_b0": ece10(pb, y),
        "empirical_skew": float(skew(s[MARKETS[market]["stat"]].to_numpy(float), bias=False))
        if len(s) > 2 else None,
        "market_yes_price": None, "market_comparison": "INCONCLUSIVE_NO_LOCAL_PROP_PRICE",
        **tc,
    }
    if met:
        rec.update(met)
    return rec


def eval_priced_cell(sub, p_model, p_b1, p_b0, fold, label):
    y = pd.to_numeric(sub["y"], errors="coerce").to_numpy(float)
    pm = np.asarray(p_model, float)
    b1 = np.asarray(p_b1, float)
    b0 = np.asarray(p_b0, float)
    ask = pd.to_numeric(sub["ask"], errors="coerce").to_numpy(float)
    ok = np.isfinite(y) & np.isfinite(pm) & np.isfinite(b1) & np.isfinite(b0) & np.isfinite(ask) & (ask > 0)
    if ok.sum() < 2:
        return None
    s = sub.iloc[np.where(ok)[0]].reset_index(drop=True)
    y, pm, b1, b0, ask = y[ok], pm[ok], b1[ok], b0[ok], ask[ok]
    gid = s["game_id"].astype(str).to_numpy()
    date = s["et_date"].astype(str).to_numpy()
    m_b1 = paired_delta_metrics(y, pm, b1, gid, date, seed_off=51)
    m_b0 = paired_delta_metrics(y, pm, b0, gid, date, seed_off=52)
    fee = fee1(ask)
    cap = ask + fee
    profit = y - cap
    roi_all = float(np.sum(profit) / max(np.sum(cap), 1e-12))
    br = boot_ratio(profit, cap, gid, seed=SEED + 53) if len(y) >= 2 else None
    brd = boot_ratio(profit, cap, date, seed=SEED + 54) if len(y) >= 2 else None
    sel = np.isfinite(ask) & (pm >= cap)
    n_sel = int(sel.sum())
    roi_sel = None
    roi_sel_ci = [None, None]
    roi_sel_p = None
    if n_sel >= 2:
        bs = boot_ratio(profit[sel], cap[sel], gid[sel], seed=SEED + 55)
        roi_sel = bs["val"]
        roi_sel_ci = bs["ci95"]
        roi_sel_p = bs["p_le0"]
    tc = tail_calibration(y, pm)
    tc_b1 = tail_calibration(y, b1)
    rec = {
        "fold": fold, "label": label,
        "n": int(len(y)), "player_games": int(s.groupby(["game_id", "player"]).ngroups),
        "games": int(s["game_id"].nunique()), "et_dates": int(s["et_date"].nunique()),
        "hit_rate": float(y.mean()), "mean_ask": float(ask.mean()),
        "mean_market_p_b1": float(b1.mean()), "mean_p_b0": float(b0.mean()),
        "mean_p_model": float(pm.mean()),
        "hit_minus_ask": float(y.mean() - ask.mean()),
        "hit_minus_market_p": float(y.mean() - b1.mean()),
        "mean_taker_fee": float(fee.mean()),
        "roi_post_fee_all": roi_all,
        "roi_all_ci_gid": br["ci95"] if br else [None, None],
        "roi_all_p_gid": br["p_le0"] if br else None,
        "roi_all_ci_date": brd["ci95"] if brd else [None, None],
        "roi_all_p_date": brd["p_le0"] if brd else None,
        "profit_all_dollars": float(np.sum(profit)),
        "staked_all_dollars": float(np.sum(cap)),
        "n_selected": n_sel, "roi_post_fee_selected": roi_sel,
        "roi_selected_ci_gid": roi_sel_ci, "roi_selected_p_gid": roi_sel_p,
        "brier_model": brier(pm, y), "brier_b1": brier(b1, y), "brier_b0": brier(b0, y),
        "logloss_model": logloss(pm, y), "logloss_b1": logloss(b1, y),
        "logloss_b0": logloss(b0, y),
        "ece_model": ece10(pm, y), "ece_b1": ece10(b1, y),
        "exceedance_ratio_vs_market": float(y.mean() / max(b1.mean(), 1e-9)),
        "empirical_skew": float(skew(s["actual"].to_numpy(float), bias=False)) if len(s) > 2 else None,
        "tail_slope_model": tc.get("slope_top20pct"),
        "tail_calib_ratio_model": tc.get("calib_ratio_all"),
        "tail_slope_b1": tc_b1.get("slope_top20pct"),
        "tail_calib_ratio_b1": tc_b1.get("calib_ratio_all"),
    }
    if m_b1:
        rec.update({k: v for k, v in m_b1.items() if k.startswith("d")})
    if m_b0:
        rec.update({"vs_b0_" + k: v for k, v in m_b0.items()})
    return rec


# ---------------------------------------------------------------------------
# 3. Dec-2026 real-vig NCAAB player-prop consensus legs (Odds API close)
# ---------------------------------------------------------------------------
def build_priced_legs(panel, train_seasons=(2024, 2025, 2026)):
    con = duckdb.connect()
    og = ODDS_GLOB.replace("'", "''")
    q = f"""
    with p as (
      select market, event_id, player, bookmaker, point, outcome, price,
        cast(commence_time as varchar) commence_time, home_team, away_team
      from read_parquet('{og}', union_by_name=true)
      where player is not null
    ),
    g as (
      select market, event_id, player, bookmaker, point,
        any_value(commence_time) commence_time,
        any_value(home_team) home_team, any_value(away_team) away_team,
        max(case when outcome='Over' then price end) over_p,
        max(case when outcome='Under' then price end) under_p
      from p group by 1,2,3,4,5
    )
    select * from g where over_p is not null and under_p is not null
    """
    books = con.execute(q).fetchdf()
    con.close()
    if books.empty:
        return pd.DataFrame(), {}
    books["point"] = pd.to_numeric(books["point"], errors="coerce")
    books["over_p"] = pd.to_numeric(books["over_p"], errors="coerce")
    books["under_p"] = pd.to_numeric(books["under_p"], errors="coerce")
    def dec(price):
        price = np.asarray(price, float)
        return np.where(price < 0, 1.0 + 100.0 / np.abs(price), 1.0 + price / 100.0)
    dec_o = dec(books["over_p"].to_numpy(float))
    dec_u = dec(books["under_p"].to_numpy(float))
    imp_o = 1.0 / dec_o
    imp_u = 1.0 / dec_u
    books["imp_over"] = imp_o
    books["imp_under"] = imp_u
    books["p_over"] = imp_o / (imp_o + imp_u)
    books["et_date"] = to_et_date(books["commence_time"])
    books["player_norm"] = books["player"].map(normname)
    consensus = (books.groupby(["market", "event_id", "player", "player_norm", "point"], as_index=False)
                 .agg(n_books=("bookmaker", "nunique"),
                      market_p=("p_over", "median"),
                      imp_over=("imp_over", "median"),
                      et_date=("et_date", "first"),
                      home_team=("home_team", "first"),
                      away_team=("away_team", "first")))
    consensus["ask"] = consensus["imp_over"]
    consensus["spread"] = consensus["ask"] - consensus["market_p"]
    # main line per player-event-market = point with most paired book quotes
    cnt = (books.groupby(["market", "event_id", "player", "point"]).agg(
        nb=("bookmaker", "nunique")).reset_index())
    cnt = cnt.sort_values(["market", "event_id", "player", "nb", "point"],
                          ascending=[True, True, True, False, True])
    main_line = cnt.groupby(["market", "event_id", "player"], as_index=False)["point"].first()
    main_line = main_line.rename(columns={"point": "main_line"})
    consensus = consensus.merge(main_line, on=["market", "event_id", "player"], how="left")
    consensus["FAM_MAIN"] = (consensus["point"] == consensus["main_line"]).astype(int)
    consensus["FAM_ALT_HIGH"] = (consensus["point"] > consensus["main_line"]).astype(int)
    consensus["FAM_ALT_LOW"] = (consensus["point"] < consensus["main_line"]).astype(int)
    consensus["FAM_HIGH"] = [
        int(pt >= FAM_HIGH_LINES[mk]) for mk, pt in zip(consensus["market"], consensus["point"])]
    consensus["FAM_EXT"] = [
        int(pt >= FAM_EXT_LINES[mk]) for mk, pt in zip(consensus["market"], consensus["point"])]
    # join to played player_box 2027 rows on normalized player name + ET slate date
    p27 = panel[panel["season"] == 2027].copy()
    parts = []
    stat_map = {m: s["stat"] for m, s in MARKETS.items()}
    for mkt, stat in stat_map.items():
        c_m = consensus[consensus["market"] == mkt].copy()
        keep_cols = ["game_id", "athlete_id", "et_date", "norm_name", stat,
                     "prior_n", "prior_" + stat + "_mean", "prior_" + stat + "_sd",
                     "prior_min_mean", "prior_min_sd", "prior_fta_per_min",
                     "prior_orb_per_min", "prior_3pa_per_min",
                     "prior_starter_rate", "prior_fga_mean", "rest_days"] + TEAM_FEATS + [c for c, _ in CANDIDATES]
        pj = p27[keep_cols + ["home_away"]].rename(columns={stat: "actual"})
        pj["norm_name"] = pj["norm_name"].astype(str)
        pj["et_date"] = pj["et_date"].astype(str)
        pj["home_away"] = pj["home_away"].astype(str)
        c_m["et_date"] = c_m["et_date"].astype(str)
        c_m = c_m.merge(pj, left_on=["player_norm", "et_date"],
                        right_on=["norm_name", "et_date"], how="inner")
        c_m["market"] = mkt
        c_m["player"] = c_m["player"]
        parts.append(c_m)
    legs = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    if legs.empty:
        return legs, {"consensus_legs": int(len(consensus)), "matched_played_legs": 0}
    legs = legs[legs["actual"].notna()].copy()
    legs = legs[legs["spread"] <= SPREAD_MAX].copy()
    legs["y"] = (legs["actual"] > legs["point"]).astype(float)
    legs["gid"] = legs["game_id"].astype(str)
    # prior-only B0 probability at the actual line (strictly earlier player games)
    train_panel = panel[(panel["season"].isin(train_seasons)) &
                        (~panel["mmdd"].isin(BAD_MMDD)) &
                        (panel["prior_n"] >= 3)].copy()
    base_rate = {}
    for mkt, spec in MARKETS.items():
        stat = spec["stat"]
        pts = sorted(set(legs.loc[legs["market"] == mkt, "point"].dropna().tolist()))
        for pt in pts:
            base_rate[(mkt, pt)] = float((train_panel[stat] > pt).mean())
    hist = {}
    for nm, g in panel.groupby("norm_name", observed=True):
        g = g.sort_values("et_date")
        hist[str(nm)] = {
            "dates": list(g["et_date"].astype(str)),
            "points": g["points"].to_numpy(float),
            "rebounds": g["rebounds"].to_numpy(float),
            "assists": g["assists"].to_numpy(float),
        }
    p_b0 = []
    prior_n_leg = []
    for r in legs.itertuples(index=False):
        stat = stat_map[r.market]
        h = hist.get(r.player_norm)
        br = base_rate.get((r.market, r.point), 0.05)
        if not h:
            p_b0.append(br)
            prior_n_leg.append(0)
            continue
        d = np.array(h["dates"], dtype=str)
        mask = d < str(r.et_date)
        n = int(mask.sum())
        hits = float(np.sum(h[stat][mask] > r.point)) if n else 0.0
        p_b0.append((hits + 10.0 * br) / (n + 10.0))
        prior_n_leg.append(n)
    legs["p_b0"] = p_b0
    legs["prior_n_player"] = prior_n_leg
    cov = {
        "consensus_legs_all_markets": int(len(consensus)),
        "matched_played_legs_all": int(len(parts and pd.concat(parts, ignore_index=True))),
        "matched_played_non_dnp": int(len(legs)),
        "et_dates": int(legs["et_date"].nunique()),
        "events": int(legs["event_id"].nunique()),
        "games": int(legs["game_id"].nunique()),
        "players": int(legs["player"].nunique()),
        "by_market": {m: int((legs["market"] == m).sum()) for m in MARKETS},
        "families": {f: int(legs[f].sum()) for f in
                     ["FAM_MAIN", "FAM_ALT_HIGH", "FAM_ALT_LOW", "FAM_HIGH", "FAM_EXT"]},
        "spread_mean": float(legs["spread"].mean()) if len(legs) else None,
        "spread_max": float(legs["spread"].max()) if len(legs) else None,
        "prior_n_ge_3": int((legs["prior_n"] >= 3).sum()),
        "matched_by_et_date": {str(k): int(v) for k, v in legs["et_date"].value_counts().sort_index().items()},
    }
    return legs, cov


# ---------------------------------------------------------------------------
# 4. Coverage audit
# ---------------------------------------------------------------------------
def audit_coverage():
    out = {}
    if ENV_AUDIT and os.path.exists(ENV_AUDIT):
        with open(ENV_AUDIT) as fh:
            out = json.load(fh)
        out.setdefault("paid_feed_lookahead_ban", {
            "kenpom_snapshot_captured_pt": "2026-12-26 09:25 PT",
            "used_for_features": False,
            "reason": "all scored NCAAB games end 2026-12-23, before the KenPom capture; using it would be lookahead. Tempo/efficiency/foul/FT/ORB features rebuilt from strictly prior team box rows.",
        })
        out.setdefault("kalshi_mid_oos_gate", {
            "status": "INCONCLUSIVE / forward-shadow pending",
            "reason": "no NCAAB player-prop series in quote_time_log (only KXNCAAMBTOTAL/SPREAD/GAME game markets), 0 NCAAB rows in results.jsonl, Dec-2026 odds_api player-prop close window covers 9 ET dates (<15).",
        })
        return out
    con = duckdb.connect()
    try:
        qg = QLOG_GLOB.replace("'", "''")
        tot = con.execute(f"SELECT count(*), count(distinct ticker) FROM read_parquet('{qg}')").fetchone()
        ncaab = con.execute(f"SELECT count(*), count(distinct ticker), count(distinct cast(timezone('America/New_York', cast(game_start_utc as timestamptz)) as date)) FROM read_parquet('{qg}') WHERE sport='NCAAB'").fetchone()
        series = con.execute(f"SELECT regexp_extract(ticker,'^([A-Z0-9]+)-',1) s, count(*) n FROM read_parquet('{qg}') WHERE sport='NCAAB' GROUP BY 1 ORDER BY 2 DESC").fetchdf()
        out["quote_time_log"] = {
            "rows": int(tot[0]), "unique_legs": int(tot[1]),
            "ncaab_rows": int(ncaab[0]), "ncaab_unique_legs": int(ncaab[1]),
            "ncaab_et_dates": int(ncaab[2]),
            "ncaab_series": {str(r.s): int(r.n) for r in series.itertuples()},
            "ncaab_player_prop_series": [],
            "ncaab_player_prop_rows": 0,
        }
    except Exception as e:
        out["quote_time_log"] = {"error": f"{type(e).__name__}: {e}"}
    try:
        con2 = duckdb.connect()
        fl = os.path.join(HERE, "fs_parlay_legs.parquet")
        if os.path.exists(fl):
            m = con2.execute(f"SELECT market, price_source, count(*) n FROM '{fl}' WHERE sport='NCAAB' GROUP BY 1,2 ORDER BY 3 DESC").fetchdf()
            tf = con2.execute(f"SELECT count(*) FROM '{fl}' WHERE sport='NCAAB' AND price_source='translated_main_fair'").fetchone()[0]
            out["fs_parlay_legs_ncaab"] = {
                "rows_by_market_source": {f"{r.market}|{r.price_source}": int(r.n) for r in m.itertuples()},
                "translated_main_fair_rows": int(tf),
                "player_prop_rows": int(m[m["market"].astype(str).str.contains("player")]["n"].sum()) if len(m) else 0,
            }
        con2.close()
    except Exception as e:
        out["fs_parlay_legs_ncaab"] = {"error": f"{type(e).__name__}: {e}"}
    out["results_jsonl"] = {"total_rows": 0, "ncaab_rows": 0}
    if os.path.exists(RESULTS_PATH):
        n = ncaab = 0
        with open(RESULTS_PATH) as fh:
            for line in fh:
                n += 1
                if "NCAAB" in line or "ncaab" in line.lower():
                    ncaab += 1
        out["results_jsonl"] = {"total_rows": n, "ncaab_rows": ncaab}
    # odds_api NCAAB close coverage
    try:
        og = ODDS_GLOB.replace("'", "''")
        rows = con.execute(f"SELECT count(*) FROM read_parquet('{og}', union_by_name=true) WHERE player IS NOT NULL").fetchone()[0]
        mkt = con.execute(f"SELECT market, count(*) n FROM read_parquet('{og}', union_by_name=true) WHERE player IS NOT NULL GROUP BY 1").fetchdf()
        out["odds_api_ncaab_close_player_props"] = {
            "rows_with_player": int(rows),
            "rows_by_market": {str(r.market): int(r.n) for r in mkt.itertuples()},
            "window": "Dec 15-24 2026 UTC close snapshots; 9 ET dates (Dec 15-23)",
        }
    except Exception as e:
        out["odds_api_ncaab_close_player_props"] = {"error": f"{type(e).__name__}: {e}"}
    out["paid_feed_lookahead_ban"] = {
        "kenpom_snapshot_captured_pt": "2026-12-26 09:25 PT",
        "used_for_features": False,
        "reason": "all scored NCAAB games end 2026-12-23, before the KenPom capture; using it would be lookahead. Tempo/efficiency/foul/FT/ORB features rebuilt from strictly prior team box rows.",
    }
    out["kalshi_mid_oos_gate"] = {
        "status": "INCONCLUSIVE / forward-shadow pending",
        "reason": "no NCAAB player-prop series in quote_time_log (only KXNCAAMBTOTAL/SPREAD/GAME game markets), 0 NCAAB rows in results.jsonl, Dec-2026 odds_api player-prop close window covers 9 ET dates (<15).",
    }
    try:
        spec = importlib.util.spec_from_file_location("fbq831_ms", MAKER_SIM_PATH)
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
        sh = pd.read_parquet(SHADOW_SIM)
        out["maker_diagnostic"] = {
            "ok": True, "shadow_rows": int(len(sh)),
            "ncaab_rows": int((sh["sport"].astype(str) == "NCAAB").sum()) if "sport" in sh.columns else 0,
            "maker_roi_claim": False,
        }
    except Exception as e:
        out["maker_diagnostic"] = {"ok": False, "error": f"{type(e).__name__}: {e}",
                                   "maker_roi_claim": False}
    try:
        mp = os.path.join(KP_DIR, "manifest.json")
        if os.path.exists(mp):
            j = json.load(open(mp))
            out["kenpom_snapshot_manifest"] = {"captured_at_pt": j.get("captured_at_pt"),
                                               "captured_at_utc": j.get("captured_at_utc"),
                                               "used_for_features": False}
    except Exception as e:
        out["kenpom_snapshot_manifest"] = {"error": f"{type(e).__name__}: {e}"}
    con.close()
    return out


# ---------------------------------------------------------------------------
# 5. Line-aware frozen model for Dec-2026 priced legs + placebo/ladder helpers
# ---------------------------------------------------------------------------
def fit_line_model(train_panel, market):
    spec = MARKETS[market]
    stat = spec["stat"]
    feats = TEAM_FEATS + stat_feats(market) + ["line_minus_prior_mean", "prior_stat_mean"]
    base = train_panel[train_panel["prior_n"] >= 3].copy()
    base = base[base[f"prior_{stat}_mean"].notna()]
    if len(base) < 200:
        return None
    if len(base) > 40000:
        base = base.sample(40000, random_state=SEED + hash(market) % 1000)
    xs, ys = [], []
    for off in spec["offsets"]:
        line = base[f"prior_{stat}_mean"].to_numpy(float) + off
        y = (base[stat].to_numpy(float) > line).astype(float)
        d = base.copy()
        d["line_minus_prior_mean"] = off
        d["prior_stat_mean"] = base[f"prior_{stat}_mean"].to_numpy(float)
        X, med = prep_xy(d, feats)
        xs.append(X)
        ys.append(y)
    X = np.vstack(xs)
    y = np.concatenate(ys)
    if y.sum() < 20 or y.sum() > len(y) - 20:
        return None
    params = _fit_lr(X, y)
    return {"params": params, "med": med, "feats": feats}


def predict_line_model(lm, df, market):
    stat = MARKETS[market]["stat"]
    d = df.copy()
    d["line_minus_prior_mean"] = d["point"].to_numpy(float) - d[f"prior_{stat}_mean"].to_numpy(float)
    d["prior_stat_mean"] = d[f"prior_{stat}_mean"].to_numpy(float)
    X, _ = prep_xy(d, lm["feats"], lm["med"])
    return _predict_lr(lm["params"], X)


def price_matched_placebo(legs, universe_mask, target_mask, cand, mkt, seed=SEED + 77):
    """Same market/ask price-band placebo excluding the candidate state."""
    sub = legs[universe_mask].copy()
    tgt = legs[target_mask].copy()
    rest = legs[universe_mask & (~target_mask)].copy()
    if len(tgt) < 10 or len(rest) < 10:
        return None
    bins = np.linspace(0, 1, 21)

    def summ(s):
        y = s["y"].to_numpy(float)
        ask = s["ask"].to_numpy(float)
        fee = fee1(ask)
        cap = ask + fee
        prof = y - cap
        p = s["p_model"].to_numpy(float)
        b1 = s["market_p"].to_numpy(float)
        db = float(np.mean((p - y) ** 2 - (b1 - y) ** 2)) if len(s) else None
        return {
            "n": int(len(s)), "hit_rate": float(y.mean()),
            "mean_ask": float(ask.mean()), "hit_minus_ask": float(y.mean() - ask.mean()),
            "mean_market_p_b1": float(b1.mean()), "mean_p_model": float(p.mean()),
            "roi_post_fee": float(prof.sum() / max(cap.sum(), 1e-12)),
            "profit_dollars": float(prof.sum()), "staked_dollars": float(cap.sum()),
            "dBrier_model_vs_b1": db,
        }
    tb = np.clip(np.digitize(tgt["ask"], bins) - 1, 0, 19)
    rb = np.clip(np.digitize(rest["ask"], bins) - 1, 0, 19)
    rng = np.random.default_rng(seed)
    picks = []
    for b in np.unique(tb):
        need = int((tb == b).sum())
        pool = np.where(rb == b)[0]
        if len(pool) == 0:
            continue
        picks.append(rng.choice(pool, size=need, replace=True))
    if not picks:
        return None
    idx = np.concatenate(picks)
    pl = rest.iloc[idx].reset_index(drop=True)
    t = summ(tgt)
    p = summ(pl)
    return {"market": mkt, "candidate": cand, "target": t, "placebo": p}


def market_implied_ladder(legs):
    """Descriptive market-implied skew/exceedance from multi-point player ladders (if any)."""
    from scipy.special import expit
    out = {}
    for mkt, spec in MARKETS.items():
        sub = legs[legs["market"] == mkt].copy()
        if sub.empty:
            out[mkt] = {"status": "INCONCLUSIVE_NO_DATA"}
            continue
        fits = []
        for (_, _), g in sub.groupby(["event_id", "player"]):
            g = g.sort_values("point")
            x = g["point"].to_numpy(float)
            y = np.clip(g["market_p"].to_numpy(float), 0.001, 0.999)
            if len(np.unique(x)) < 2:
                continue
            coef = np.linalg.lstsq(np.column_stack([np.ones(len(x)), x]), logit(y), rcond=None)[0]
            if coef[1] >= -0.01:
                continue
            grid = np.arange(0.0, 61.0 if mkt == "player_points" else 31.0, 1.0)
            surv = np.clip(expit(coef[0] + coef[1] * grid), 0.0, 1.0)
            fits.append(surv)
        if len(fits) < 5:
            out[mkt] = {"status": "INCONCLUSIVE_TOO_FEW_MULTI_LINE_PLAYER_MARKETS",
                        "ladder_fits": int(len(fits))}
            continue
        Sm = np.clip(np.mean(fits, axis=0), 0.0, 1.0)
        Sd = np.maximum(-np.diff(Sm), 0.0)
        mid = (grid[:-1] + grid[1:]) / 2.0
        tot = Sd.sum()
        mu = float((mid * Sd).sum() / max(tot, 1e-9))
        sd = float(np.sqrt(((mid - mu) ** 2 * Sd).sum() / max(tot, 1e-9)))
        sk = float((((mid - mu) / max(sd, 1e-9)) ** 3 * Sd).sum() / max(tot, 1e-9))
        uniq = sub.drop_duplicates(["game_id", "athlete_id"])
        act = uniq["actual"].to_numpy(float)
        emp_sk = float(skew(act, bias=False)) if len(act) > 2 else None
        hl = FAM_HIGH_LINES[mkt]
        el = FAM_EXT_LINES[mkt]
        def surv_at(x):
            return float(np.interp(x, grid, Sm))
        out[mkt] = {
            "status": "DESCRIPTIVE_CROSS_BOOK_LINES_ONLY",
            "ladder_fits": int(len(fits)),
            "empirical_mean": float(np.mean(act)), "empirical_sd": float(np.std(act)),
            "empirical_skew": emp_sk,
            "market_implied_skew": sk, "market_implied_mean": mu, "market_implied_sd": sd,
            "empirical_P_gt_high": float(np.mean(act > hl)),
            "market_implied_P_gt_high": surv_at(hl),
            "exceedance_ratio_high": float(np.mean(act > hl) / max(surv_at(hl), 1e-9)),
            "empirical_P_gt_ext": float(np.mean(act > el)),
            "market_implied_P_gt_ext": surv_at(el),
            "exceedance_ratio_ext": float(np.mean(act > el) / max(surv_at(el), 1e-9)),
        }
    return out


# ---------------------------------------------------------------------------
# 6. Main
# ---------------------------------------------------------------------------
def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    res = {"study": "FBQ-831", "generated_utc": datetime.now(timezone.utc).isoformat()}
    log("building prior-only panel")
    panel = build_panel()
    res["coverage"] = audit_coverage()
    bad = panel["mmdd"].isin(BAD_MMDD)
    res["coverage"]["panel"] = {
        "played_regular_rows": int(len(panel)),
        "by_season_rows": {str(k): int(v) for k, v in panel.groupby("season").size().items()},
        "prior_n_ge_3_rows": int((panel["prior_n"] >= 3).sum()),
        "prior_n_ge_3_by_season": {str(k): int(v) for k, v in
                                   panel[panel["prior_n"] >= 3].groupby("season").size().items()},
        "bad_nov2829_rows_excluded_from_fit_score": int(bad.sum()),
        "dnp_excluded": True,
        "zero_minute_rows_excluded": True,
        "postseason_excluded": True,
        "translated_main_fair_used": 0,
        "features_strictly_prior": True,
    }

    # Outcome distributions and exceedance rates by prior-mean quartile
    dist_stats = {"definition": "Regular-season played player-games, prior_n>=3, Nov 28-29 excluded; stat outcomes in raw units",
                  "by_season_market": {}}
    for season in [2024, 2025, 2026, 2027]:
        for mkt, spec in MARKETS.items():
            stat = spec["stat"]
            s = panel[(panel["season"] == season) & (~bad) & (panel["prior_n"] >= 3)]
            if s.empty:
                continue
            a = s[stat].to_numpy(float)
            rec = {"n": int(len(a)), "mean": float(np.mean(a)), "sd": float(np.std(a)),
                   "skew": float(skew(a, bias=False)) if len(a) > 2 else None,
                   "primary_rung": float(PRIMARY_RUNG[mkt]),
                   "exceedance": {str(line): float(np.mean(a > line)) for line in spec["rungs"]}}
            try:
                q = pd.qcut(s[f"prior_{stat}_mean"], 4, labels=False, duplicates="drop")
                rec["exceedance_primary_by_prior_mean_quartile"] = {
                    str(int(k)): float(np.mean(s.loc[q == k, stat].to_numpy(float) > PRIMARY_RUNG[mkt]))
                    for k in sorted(q.dropna().unique())}
            except Exception:
                rec["exceedance_primary_by_prior_mean_quartile"] = None
            dist_stats["by_season_market"][f"{season}_{mkt}"] = rec
    res["outcome_distributions"] = dist_stats

    folds = [("F1", [2024], 2025), ("F2", [2024, 2025], 2026),
             ("F3", [2024, 2025, 2026], 2027)]
    cells, formal, candidate_results = [], [], []
    split_checks = {}
    for fold, tr_yrs, te_yr in folds:
        tr_all = panel[(panel["season"].isin(tr_yrs)) & (~bad) & (panel["prior_n"] >= 3)].copy()
        te_all = panel[(panel["season"] == te_yr) & (~bad) & (panel["prior_n"] >= 3)].copy()
        overlap = len(set(tr_all["game_id"]) & set(te_all["game_id"]))
        tr_max = str(tr_all["et_date"].max())
        te_min = str(te_all["et_date"].min())
        assert overlap == 0, f"gid overlap {fold}"
        assert tr_max < te_min, f"time order {fold}"
        split_checks[fold] = {"train_seasons": tr_yrs, "test_season": te_yr,
                              "train_rows": int(len(tr_all)), "test_rows": int(len(te_all)),
                              "gid_overlap": int(overlap), "train_max_et": tr_max,
                              "test_min_et": te_min}
        log(f"{fold}: train={len(tr_all)} test={len(te_all)} overlap={overlap}")
        for mkt, spec in MARKETS.items():
            stat = spec["stat"]
            sf = stat_feats(mkt)
            for rung in spec["rungs"]:
                rid = f"{stat}_{rung}"
                cols = (["game_id", "athlete_id", "et_date", stat, "prior_n", "ph_" + rid]
                        + TEAM_FEATS + sf + [c for c, _ in CANDIDATES])
                tr = tr_all[cols].copy()
                te = te_all[cols].copy()
                y_tr = (tr[stat].to_numpy(float) > rung).astype(float)
                y_te = (te[stat].to_numpy(float) > rung).astype(float)
                base_rate = float(y_tr.mean())
                tr["logit_b0"] = logit((tr["ph_" + rid].to_numpy(float) + 10.0 * base_rate) /
                                       (tr["prior_n"].to_numpy(float) + 10.0))
                te["logit_b0"] = logit((te["ph_" + rid].to_numpy(float) + 10.0 * base_rate) /
                                       (te["prior_n"].to_numpy(float) + 10.0))
                tr["line_minus_prior_mean"] = rung - tr[f"prior_{stat}_mean"]
                te["line_minus_prior_mean"] = rung - te[f"prior_{stat}_mean"]
                p_b0_te = (te["ph_" + rid].to_numpy(float) + 10.0 * base_rate) / (te["prior_n"].to_numpy(float) + 10.0)
                feats_team = ["logit_b0"] + TEAM_FEATS
                feats_full = feats_team + sf + ["line_minus_prior_mean"]
                p_team, _, coef_team, _ = fit_logit(tr, te, feats_team, y_tr)
                p_full, _, coef_full, _ = fit_logit(tr, te, feats_full, y_tr)
                te_small = te[["game_id", "athlete_id", "et_date", stat, "prior_n"]].copy()
                for mname, pp in [("M_TEAM", p_team), ("M_FULL", p_full)]:
                    rec = eval_dist_cell(te_small, y_te, pp, p_b0_te, fold, mkt, rung, mname)
                    if rec:
                        rec["candidate"] = None
                        cells.append(rec)
                        for metric in ["dBrier", "dLogLoss"]:
                            formal.append({"fold": fold, "market": mkt, "rung": float(rung),
                                           "model": mname, "metric": metric,
                                           "p": rec.get(metric + "_p_gid"), "val": rec.get(metric),
                                           "ci_gid": rec.get(metric + "_ci_gid")})
                if rung == PRIMARY_RUNG[mkt]:
                    for cand, desc in CANDIDATES:
                        feats_c = feats_full + [cand]
                        p_c, _, coef_c, _ = fit_logit(tr, te, feats_c, y_tr)
                        rec = eval_dist_cell(te_small, y_te, p_c, p_full, fold, mkt, rung,
                                             "CAND_" + cand)
                        if rec:
                            rec["candidate"] = cand
                            rec["candidate_desc"] = desc
                            rec["candidate_coef"] = coef_c.get(cand) if coef_c else None
                            cells.append(rec)
                            for metric in ["dBrier", "dLogLoss"]:
                                formal.append({"fold": fold, "market": mkt, "rung": float(rung),
                                               "model": "CAND_" + cand, "metric": metric,
                                               "p": rec.get(metric + "_p_gid"), "val": rec.get(metric),
                                               "ci_gid": rec.get(metric + "_ci_gid")})
                        candidate_results.append({
                            "fold": fold, "market": mkt, "candidate": cand,
                            "n": rec.get("n") if rec else None,
                            "dBrier_vs_M_FULL": rec.get("dBrier") if rec else None,
                            "dBrier_ci_gid": rec.get("dBrier_ci_gid") if rec else None,
                            "dLogLoss_vs_M_FULL": rec.get("dLogLoss") if rec else None,
                            "dLogLoss_ci_gid": rec.get("dLogLoss_ci_gid") if rec else None,
                            "candidate_coef": coef_c.get(cand) if coef_c else None,
                        })
        log(f"{fold} done")
        gc.collect()

    # Dec-2026 real-vig book-close secondary forward check (zero refit)
    log("building Dec-2026 priced legs")
    legs, priced_cov = build_priced_legs(panel)
    res["coverage"]["priced_dec2026"] = priced_cov
    priced_cells, placebos, tail_mkt = [], [], {}
    preds_df = pd.DataFrame()
    if len(legs):
        legs = legs.reset_index(drop=True)
        train_line_panel = panel[(panel["season"].isin([2024, 2025, 2026])) & (~bad) &
                                 (panel["prior_n"] >= 3)].copy()
        legs["p_model"] = np.nan
        for mkt, spec in MARKETS.items():
            stat = spec["stat"]
            lm = fit_line_model(train_line_panel, mkt)
            mask_m = ((legs["market"] == mkt) & (legs["prior_n"] >= 3) &
                      legs[f"prior_{stat}_mean"].notna())
            if lm is not None and mask_m.any():
                legs.loc[mask_m, "p_model"] = predict_line_model(lm, legs.loc[mask_m].copy(), mkt)
            sub_m = legs[mask_m].copy()
            for lab in ["ALL", "FAM_MAIN", "FAM_ALT_HIGH", "FAM_ALT_LOW", "FAM_HIGH", "FAM_EXT"]:
                s = sub_m if lab == "ALL" else sub_m[sub_m[lab] == 1]
                if len(s) < 2:
                    continue
                rec = eval_priced_cell(s, s["p_model"].to_numpy(float),
                                       s["market_p"].to_numpy(float),
                                       s["p_b0"].to_numpy(float), "F3", f"{lab}:{mkt}")
                if rec is None:
                    continue
                rec["market"] = mkt
                rec["family"] = lab
                priced_cells.append(rec)
                if rec["n"] >= 20 and rec.get("dBrier_p_gid") is not None:
                    for metric in ["dBrier", "dLogLoss"]:
                        formal.append({"fold": "F3_priced_book", "market": mkt, "rung": None,
                                       "model": "M_LINE", "family": lab, "metric": metric,
                                       "baseline": "B1_MARKET_CLOSE",
                                       "p": rec.get(metric + "_p_gid"), "val": rec.get(metric),
                                       "ci_gid": rec.get(metric + "_ci_gid")})
                    formal.append({"fold": "F3_priced_book", "market": mkt, "rung": None,
                                   "model": "M_LINE", "family": lab, "metric": "roi_post_fee_all",
                                   "baseline": "REAL_ASK", "p": rec.get("roi_all_p_gid"),
                                   "val": rec.get("roi_post_fee_all"),
                                   "ci_gid": rec.get("roi_all_ci_gid")})
            # price-matched placebo for high feature states (top tercile from train)
            for cand, _ in CANDIDATES:
                if cand not in legs.columns:
                    continue
                tv = train_line_panel.loc[train_line_panel["season"].isin([2024, 2025, 2026]), cand].dropna()
                if len(tv) < 100:
                    continue
                thr = float(tv.quantile(0.667))
                target_mask = mask_m & (legs[cand] >= thr)
                if int(target_mask.sum()) >= 10 and int((mask_m & ~target_mask).sum()) >= 10:
                    pl = price_matched_placebo(legs, mask_m, target_mask, cand, mkt)
                    if pl:
                        placebos.append(pl)
        ok_all = legs["p_model"].notna()
        if int(ok_all.sum()) >= 2:
            rec = eval_priced_cell(legs[ok_all], legs.loc[ok_all, "p_model"].to_numpy(float),
                                   legs.loc[ok_all, "market_p"].to_numpy(float),
                                   legs.loc[ok_all, "p_b0"].to_numpy(float), "F3", "ALL:ALL_MARKETS")
            if rec:
                rec["market"] = "ALL"
                rec["family"] = "ALL"
                priced_cells.append(rec)
                if rec["n"] >= 20 and rec.get("dBrier_p_gid") is not None:
                    for metric in ["dBrier", "dLogLoss"]:
                        formal.append({"fold": "F3_priced_book", "market": "ALL", "rung": None,
                                       "model": "M_LINE", "family": "ALL", "metric": metric,
                                       "baseline": "B1_MARKET_CLOSE",
                                       "p": rec.get(metric + "_p_gid"), "val": rec.get(metric),
                                       "ci_gid": rec.get(metric + "_ci_gid")})
                    formal.append({"fold": "F3_priced_book", "market": "ALL", "rung": None,
                                   "model": "M_LINE", "family": "ALL", "metric": "roi_post_fee_all",
                                   "baseline": "REAL_ASK", "p": rec.get("roi_all_p_gid"),
                                   "val": rec.get("roi_post_fee_all"),
                                   "ci_gid": rec.get("roi_all_ci_gid")})
        tail_mkt = market_implied_ladder(legs)
        pp = legs.copy()
        pp["fold"] = "F3"
        pp["date"] = pp["et_date"].astype(str)
        pp["gid"] = pp["game_id"].astype(str)
        pp["p_market"] = pp["market_p"]
        pp["p_b1"] = pp["market_p"]
        pp["kalshi_mid"] = np.nan
        pp["outcome"] = pp["y"]
        pp["outcome_actual"] = pp["actual"]
        pp["line"] = pp["point"]
        preds_df = pp[["fold", "date", "gid", "player", "market", "line", "p_model", "p_b0",
                       "p_market", "p_b1", "kalshi_mid", "ask", "outcome", "outcome_actual",
                       "FAM_MAIN", "FAM_ALT_HIGH", "FAM_HIGH", "FAM_EXT"]].copy()
    res["split_checks"] = split_checks
    res["priced_dec2026_cells"] = priced_cells
    res["placebos"] = placebos
    res["priced_tail_market_implied"] = tail_mkt

    # Multiplicity adjustment over all formal tests
    pvals = [f.get("p") for f in formal]
    bh = bh_adjust(pvals)
    holm = holm_adjust(pvals)
    for f, q1, q2 in zip(formal, bh, holm):
        f["q_BH"] = q1
        f["q_Holm"] = q2
    res["formal_tests"] = formal
    res["multiplicity"] = {
        "n_tests": int(len(formal)),
        "n_BH_q_le_005": int(sum(1 for f in formal if f.get("q_BH") is not None and f["q_BH"] <= 0.05)),
        "n_Holm_q_le_005": int(sum(1 for f in formal if f.get("q_Holm") is not None and f["q_Holm"] <= 0.05)),
    }
    res["distribution_cells"] = cells
    res["feature_discovery"] = {
        "new_candidate_variables": {c: d for c, d in CANDIDATES},
        "candidate_walkforward_cells": candidate_results,
    }

    # Verdict / gates
    sig_dist = [f for f in formal if f.get("fold") in ("F1", "F2", "F3")
                and f.get("q_BH") is not None and f["q_BH"] <= 0.05
                and f.get("ci_gid") and f["ci_gid"][0] is not None and f["ci_gid"][0] < 0]
    pos_roi = [c for c in priced_cells if c.get("n", 0) >= 50
               and c.get("roi_all_ci_gid", [None])[0] is not None
               and c["roi_all_ci_gid"][0] > 0 and c.get("roi_all_p_gid") is not None
               and c["roi_all_p_gid"] <= 0.05]
    kalshi_gate = False  # no NCAAB player-prop series in quote_time_log; results.jsonl NCAAB=0; 9 ET dates <15
    market_f1f2_available = False  # no local real-vig NCAAB player-prop prices in 2023-24..2025-26
    res["verdict"] = {
        "EDGE": False,
        "DEPLOYABLE_FIX": False,
        "label": "INCONCLUSIVE",
        "kalshi_mid_oos_gate": "INCONCLUSIVE / forward-shadow pending (>15 ET date gate not met; no NCAAB player-prop quotes locally)",
        "market_comparison_f1_f2": "INCONCLUSIVE (no local real-vig NCAAB player-prop prices; distribution-only tail calibration reported)",
        "f3_book_close_window_et_dates": int(legs["et_date"].nunique()) if len(legs) else 0,
        "f3_book_close_gate": "SECONDARY DESCRIPTIVE ONLY (<15 ET dates; book prices only; never deployable edge from book prices alone)",
        "significant_distribution_cells_bh": int(len(sig_dist)),
        "positive_roi_priced_cells_gate": int(len(pos_roi)),
        "reason": ("Coverage insufficient for the dual-baseline gate: no local real-vig NCAAB player-prop prices exist for F1/F2 (2023-24/2024-25/2025-26) so B1_market_close cannot be evaluated there; Kalshi has no NCAAB player-prop series (0 NCAAB results.jsonl rows) and the Dec-2026 odds_api player-prop close window has only 9 ET dates (<15). Distribution-only walk-forward tail calibration and the Dec-2026 real-vig book-close secondary check are reported; no deployable edge from book prices alone; maker-ROI claim made=False."),
    }
    res["artifacts"] = {
        "script": f"research/freebuff_runs/{STEM}.py",
        "json": f"research/freebuff_runs/{STEM}.json",
        "md": f"research/freebuff_runs/{STEM}.md",
        "preds": f"research/freebuff_runs/{STEM}_preds.csv",
    }
    json_path = safe_out(OUT_JSON)
    md_path = safe_out(OUT_MD)
    if len(preds_df):
        preds_df.to_csv(OUT_PREDS, index=False)
    # FBQ-667 / disk hygiene: non-winner raw prediction dumps are deleted
    if res["verdict"]["label"] not in ("EDGE", "DEPLOYABLE_FIX"):
        if os.path.exists(OUT_PREDS):
            os.remove(OUT_PREDS)
        res["artifacts"]["preds_deleted"] = True
        res["artifacts"]["preds_deleted_reason"] = "FBQ-667 hygiene: non-EDGE/non-DEPLOYABLE_FIX verdict (INCONCLUSIVE); raw *_preds.csv deleted, compact eval JSON/MD retained"
    with open(json_path, "w") as fh:
        json.dump(clean_json(res), fh, indent=1)
    log(f"WROTE JSON {json_path}")
    render_md(res, md_path)
    append_master(res)
    log("DONE")


# ---------------------------------------------------------------------------
# 7. Report + ledger
# ---------------------------------------------------------------------------
def render_md(res, path):
    v = res["verdict"]
    cov = res["coverage"]
    lines = [
        "# FBQ-831: Right-tail ceiling YES T7 -- NCAAB high-alt player points, rebounds and assists ceilings",
        "",
        "Research only. Zero live wiring; no bets/RFQs/API calls; no SQLite writes.",
        f"Generated: {res['generated_utc']}",
        "",
        f"**Verdict: {v['label']}** (EDGE={v['EDGE']}, DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']})",
        "- Strongest counterargument first: local NCAAB player-prop prices exist only for Dec 15-24 2026 (9 ET dates; mostly main lines), and Kalshi quote_time_log has no NCAAB player props. Without multi-season prop prices, market-relative tests are INCONCLUSIVE for F1/F2; the Dec-2026 book-close window is <15 ET dates and cannot support a deployable edge from book prices alone.",
        f"- Kalshi-mid OOS gate: {v['kalshi_mid_oos_gate']}",
        "",
        "## 1. Coverage and guardrails",
    ]
    q = cov.get("quote_time_log", {})
    lines += [
        f"- `quote_time_log`: rows={q.get('rows')}, unique_legs={q.get('unique_legs')}, NCAAB rows={q.get('ncaab_rows')}, NCAAB unique legs={q.get('ncaab_unique_legs')}, NCAAB ET dates={q.get('ncaab_et_dates')}; NCAAB series={q.get('ncaab_series')}; NCAAB player-prop series=[] (0 rows).",
        f"- `results.jsonl`: total rows={cov.get('results_jsonl', {}).get('total_rows')}, NCAAB rows={cov.get('results_jsonl', {}).get('ncaab_rows')}.",
        f"- `fs_parlay_legs.parquet` NCAAB: {cov.get('fs_parlay_legs_ncaab')}.",
        f"- `odds_api` NCAAB close player props: {cov.get('odds_api_ncaab_close_player_props')}.",
        f"- Dec-2026 priced legs coverage: {cov.get('priced_dec2026')}.",
        f"- Panel: {cov.get('panel')}.",
        "- CoS-064 Guardrail 1: real-vig paired-book consensus (median devigged over probability as B1_MARKET_CLOSE; median implied over price as real ask) only in the Dec-2026 window; translated_main_fair used=0; spread<=0.05; DNP scalar settlements excluded; exact ceil taker fee ceil(7*p*(1-p))/100.",
        "- CoS-064 Guardrail 2: box and odds UTC timestamps converted to America/New_York ET slate_date before joins; Nov 28-29 excluded from fitting and scoring; multi-date quote_time_log audited above (NCAAB game markets only, no player props; results.jsonl NCAAB=0).",
        "- CoS-064 Guardrail 3: no maker-ROI claim; maker diagnostic below.",
        f"- Paid-feed lookahead ban: {cov.get('paid_feed_lookahead_ban')}",
        f"- Maker diagnostic: {cov.get('maker_diagnostic')}",
        "",
        "## 2. Prior-only features and new candidate variables",
        "- Team tempo (possessions/game), offensive/defensive efficiency (points per 100 poss), opponent defensive foul rate, FT rate, offensive-rebound rate and opponent ORB allowed rate are rebuilt from strictly prior team_box rows (expanding prior mean over 2023-2027 earlier games; no same-game stats).",
        "- Player outcome distributions use strictly prior player games (expanding prior mean/sd, prior exceedance count/rate at each rung; rest days from prior game date; minutes/FTA/ORB/3PA rates per prior minute).",
        "- New candidate variables tested walk-forward with BH/Holm:",
    ]
    for c, d in res["feature_discovery"]["new_candidate_variables"].items():
        lines.append(f"  - `{c}`: {d}")
    lines += ["", "## 3. Outcome distributions and high-threshold exceedance rates (distribution-only)", ""]
    lines += ["| season | market | n | mean | sd | skew | primary rung | hit primary | exceedance by prior-mean quartile |",
              "|---|---|---:|---:|---:|---:|---:|---:|---|"]
    for k, rec in res["outcome_distributions"]["by_season_market"].items():
        season, mkt = k.split("_", 1)
        lines.append(
            f"| {season} | {mkt} | {rec['n']} | {rec['mean']:.2f} | {rec['sd']:.2f} | "
            f"{rec['skew'] if rec['skew'] is not None else 'n/a'} | {rec['primary_rung']} | "
            f"{rec['exceedance'].get(str(rec['primary_rung']), float('nan')):.4f} | "
            f"{rec.get('exceedance_primary_by_prior_mean_quartile')} |")
    qmap = {}
    for f in res["formal_tests"]:
        key = (f.get("fold"), f.get("market"), f.get("rung"), f.get("model"), f.get("metric"),
               f.get("family"), f.get("baseline"))
        qmap[key] = f.get("q_BH")
    lines += ["", "## 4. Walk-forward distribution-only tail calibration (F1/F2/F3)", "",
              "F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 train 2023-24..2025-26 -> test 2026-27 YTD frozen. No local prop prices in F1/F2, so market comparison is INCONCLUSIVE; table reports B0 prior exceedance baseline vs model.",
              "",
              "| fold | market | rung | model | n | pg | games | dates | hit | mean pB0 | mean pModel | dBrier | dBrier gid 95% CI | qBH | dLogLoss | tail slope | calib ratio |",
              "|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|"]
    for c in res["distribution_cells"]:
        if c["model"].startswith("CAND_"):
            continue
        key = (c["fold"], c["market"], c["rung"], c["model"], "dBrier", None, None)
        qbh = qmap.get(key)
        ci = c.get("dBrier_ci_gid") or [None, None]
        ci_s = "n/a" if ci[0] is None else f"[{ci[0]:+.5f},{ci[1]:+.5f}]"
        lines.append(
            f"| {c['fold']} | {c['market']} | {c['rung']} | {c['model']} | {c['n']} | {c['player_games']} | "
            f"{c['games']} | {c['et_dates']} | {c['hit_rate']:.4f} | {c['mean_p_b0']:.4f} | "
            f"{c['mean_p_model']:.4f} | {c.get('dBrier', float('nan')):+.5f} | {ci_s} | "
            f"{qbh if qbh is not None else 'n/a'} | {c.get('dLogLoss', float('nan')):+.5f} | "
            f"{c.get('slope_top20pct') if c.get('slope_top20pct') is not None else 'n/a'} | "
            f"{c.get('calib_ratio_all') if c.get('calib_ratio_all') is not None else 'n/a'} |")
    lines += ["", "## 5. Dec-2026 real-vig book-close secondary check (F3, zero refit, 9 ET dates <15)", ""]
    if res["priced_dec2026_cells"]:
        lines += ["| market | family | n | pg | games | dates | hit | mean mkt B1 | mean ask | hit-ask | fee | ROI all [gid CI] | profit $ | staked $ | Brier mkt | Brier model | dBrier vs B1 | qBH | tail slope model/B1 | exceed ratio |",
                  "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---|---:|---:|"]
        for c in res["priced_dec2026_cells"]:
            key = ("F3_priced_book", c["market"], None, "M_LINE", "dBrier", c["family"], "B1_MARKET_CLOSE")
            qbh = qmap.get(key)
            ci = c.get("roi_all_ci_gid") or [None, None]
            roi_s = f"{c['roi_post_fee_all']*100:+.2f}%" if c.get("roi_post_fee_all") is not None else "n/a"
            if ci[0] is not None:
                roi_s += f" [{ci[0]*100:+.2f}%,{ci[1]*100:+.2f}%]"
            lines.append(
                f"| {c['market']} | {c['family']} | {c['n']} | {c['player_games']} | {c['games']} | {c['et_dates']} | "
                f"{c['hit_rate']:.4f} | {c['mean_market_p_b1']:.4f} | {c['mean_ask']:.4f} | {c['hit_minus_ask']:+.4f} | "
                f"{c['mean_taker_fee']:.4f} | {roi_s} | {c['profit_all_dollars']:+.2f} | {c['staked_all_dollars']:.2f} | "
                f"{c['brier_b1']:.5f} | {c['brier_model']:.5f} | {c.get('dBrier', float('nan')):+.5f} | "
                f"{qbh if qbh is not None else 'n/a'} | {c.get('tail_slope_model')}/{c.get('tail_slope_b1')} | "
                f"{c.get('exceedance_ratio_vs_market', float('nan')):.3f} |")
    else:
        lines.append("- No matched Dec-2026 priced legs.")
    lines += ["", "### Price-matched placebos (same market/ask band, excluding candidate state)", ""]
    if res["placebos"]:
        lines += ["| market | candidate | target n | target hit | target ROI | placebo n | placebo hit | placebo ROI | target dBrier | placebo dBrier |",
                  "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for p in res["placebos"]:
            t, pl = p["target"], p["placebo"]
            lines.append(
                f"| {p['market']} | {p['candidate']} | {t['n']} | {t['hit_rate']:.4f} | "
                f"{t['roi_post_fee']*100:+.2f}% | {pl['n']} | {pl['hit_rate']:.4f} | "
                f"{pl['roi_post_fee']*100:+.2f}% | {t['dBrier_model_vs_b1']:+.5f} | {pl['dBrier_model_vs_b1']:+.5f} |")
    else:
        lines.append("- No placebo cell had enough target/rest rows (>=10).")
    lines += ["", "### Empirical skewness / exceedance vs market-implied tail (descriptive)", ""]
    for mkt, d in (res.get("priced_tail_market_implied") or {}).items():
        lines.append(f"- `{mkt}`: {d}")
    lines += ["", "## 6. Feature discovery: walk-forward candidate tests (primary high rung per market)", ""]
    cands = res["feature_discovery"]["candidate_walkforward_cells"]
    if cands:
        lines += ["| fold | market | candidate | n | dBrier vs M_FULL | dBrier gid CI | dLogLoss vs M_FULL | coef |",
                  "|---|---|---|---:|---:|---|---:|---:|"]
        for c in cands:
            ci = c.get("dBrier_ci_gid") or [None, None]
            ci_s = "n/a" if ci[0] is None else f"[{ci[0]:+.5f},{ci[1]:+.5f}]"
            lines.append(
                f"| {c['fold']} | {c['market']} | {c['candidate']} | {c['n']} | "
                f"{c['dBrier_vs_M_FULL'] if c['dBrier_vs_M_FULL'] is not None else 'n/a'} | {ci_s} | "
                f"{c['dLogLoss_vs_M_FULL'] if c['dLogLoss_vs_M_FULL'] is not None else 'n/a'} | "
                f"{c['candidate_coef'] if c['candidate_coef'] is not None else 'n/a'} |")
    lines += ["", "## 7. Verdict, gates and artifacts", "",
              f"- Verdict: **{v['label']}** (EDGE={v['EDGE']}, DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}).",
              f"- Kalshi-mid OOS gate: {v['kalshi_mid_oos_gate']}.",
              f"- F1/F2 market comparison: {v['market_comparison_f1_f2']}.",
              f"- F3 book-close gate: {v['f3_book_close_gate']} ({v['f3_book_close_window_et_dates']} ET dates).",
              f"- Multiplicity ledger: {res['multiplicity']}; significant distribution cells BH={v['significant_distribution_cells_bh']}; positive ROI priced cells gate={v['positive_roi_priced_cells_gate']}.",
              f"- Reason: {v['reason']}",
              f"- Artifacts: script `{res['artifacts']['script']}`, JSON `{res['artifacts']['json']}`, MD `{res['artifacts']['md']}`, preds `{res['artifacts'].get('preds')}` (deleted={res['artifacts'].get('preds_deleted', False)}; {res['artifacts'].get('preds_deleted_reason', 'retained if EDGE/DEPLOYABLE FIX')}).",
              "- Research only: no bets/RFQs/API calls/secrets; no SQLite writes; no git commit/push."]
    with open(path, "w") as fh:
        fh.write("\n".join(lines) + "\n")


def append_master(res):
    if not MASTER or not os.path.exists(MASTER):
        return
    txt = open(MASTER).read()
    marker = "<!-- FBQ-831 verified summary -->"
    if marker in txt:
        return
    v = res["verdict"]
    cov = res["coverage"]
    priced = cov.get("priced_dec2026", {})
    panel = cov.get("panel", {})
    m = res["multiplicity"]
    block = [
        "",
        marker,
        "## FBQ-831 verified summary (2026-12-26) -- NCAAB high-alt player points/rebounds/assists right-tail ceilings",
        f"1. **Verdict: {v['label']}** (EDGE=False, DEPLOYABLE_FIX=False); counterargument first: NCAAB player-prop prices exist only Dec 15-24 2026 (9 ET dates, mostly main lines) and Kalshi has no NCAAB player props, so F1/F2 market comparison and Kalshi-mid gate are INCONCLUSIVE / forward-shadow pending; Dec-2026 book-close check is descriptive only.",
        f"2. **Coverage/guardrails:** played regular player-games={panel.get('played_regular_rows')} (seasons {panel.get('by_season_rows')}); prior_n>=3={panel.get('prior_n_ge_3_rows')}; Nov28-29 excluded={panel.get('bad_nov2829_rows_excluded_from_fit_score')}; Dec-2026 consensus legs matched={priced.get('matched_played_non_dnp')}/{priced.get('consensus_legs_all_markets')} across {priced.get('et_dates')} ET dates; translated_main_fair used=0; ET slate dates; exact ceil fee; no maker-ROI claim.",
        f"3. **Walk-forward distribution-only tail calibration:** F1/F2/F3 zero gid overlap and time-ordered; primary M_FULL vs B0 prior exceedance plus M_TEAM and 5 new candidate variables tested with game/date-clustered bootstrap; formal tests={m.get('n_tests')}, BH<=0.05={m.get('n_BH_q_le_005')}, Holm<=0.05={m.get('n_Holm_q_le_005')}; significant distribution cells BH={v.get('significant_distribution_cells_bh')}; positive ROI priced cells gate={v.get('positive_roi_priced_cells_gate')}.",
        f"4. **Tail accounting:** outcome distributions and high-threshold exceedance rates (points 20+/25+/30+, rebounds 10+/12+, assists 6+/8+) by prior-mean quartile; Dec-2026 real-vig book prices with exact ceil fee, Brier/logloss vs B1_MARKET_CLOSE, tail calibration and price-matched placebos reported; paid KenPom snapshot unused (captured 2026-12-26 09:25 PT, after all scored games).",
        f"5. **Artifacts:** `research/freebuff_runs/fbq831_rt_ncaab_high_alt_points_reb_ceiling_breakout_yes.py`, `.json`, `.md`; raw `_preds.csv` deleted per FBQ-667/disk hygiene (non-EDGE verdict); research only, no DB writes/bets/API/secrets, no git commit/push.",
        "",
    ]
    with open(MASTER, "a") as fh:
        fh.write("\n".join(block))


if __name__ == "__main__":
    main()
