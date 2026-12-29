#!/usr/bin/env python3
"""FBQ-800 NCAAB extreme alternate total/spread booster study (research only).

Heavy reads, feature rebuilds, joins, walk-forward sweeps and bootstrap loops
run on Agent37 Tier 2 sandboxes.  This script never opens SQLite, makes network
calls, or writes outside AGENT37_OUTPUT_DIR when running in a sandbox.  The
local collect stage only merges compact results and writes the requested
artifacts under research/freebuff_runs/.

Stages:
  history       F1 historical alt-ladder panel (Odds API close_alts, Nov-Dec 2024)
  f3            Dec-2026 Kalshi quote scan shard + real-vig book alt-ladder check
  make-manifest build the 4-job Agent37 manifest (history + 3 quote shards)
  collect       merge compact outputs, apply global BH/Holm, write report/json
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

from scipy.optimize import minimize
from scipy.special import ndtr

STUDY = "FBQ-800"
BAND_LO, BAND_HI = 0.85, 0.98
SPREAD_CAP = 0.06
PRICE_BANDS = [(0.85, 0.90), (0.90, 0.95), (0.95, 0.9800001)]
EXCLUDE_MMDD = {"11-28", "11-29"}
KALSHI_FEE_CAP = 0.06

FEATS = [
    "tempo", "eff_gap", "eff_vol", "foul_rate", "fta_rate", "three_rate",
    "close_share", "pace_vol", "proj_margin_abs", "b2b_any",
]
NEW_FEATURES = ["three_rate", "close_share", "pace_vol", "b2b_any"]

# (name, feature, direction, quantile-or-value, note)
VETO_SPECS = [
    ("high_tempo", "tempo", ">=", "q75", "veto high strictly-prior predicted tempo"),
    ("high_foul_rate", "foul_rate", ">=", "q75", "veto high strictly-prior fouls/100 poss"),
    ("close_proj_margin", "proj_margin_abs", "<=", "q25", "veto close projected margin (OT risk)"),
    ("unstable_efficiency", "eff_vol", ">=", "q75", "veto unstable prior net efficiency"),
    ("small_efficiency_gap", "eff_gap", "<=", "q25", "veto small prior efficiency gap"),
    ("high_three_rate", "three_rate", ">=", "q75", "new: veto high prior 3PA/FGA shot diet"),
    ("high_close_share", "close_share", ">=", "q75", "new: veto high prior close-game share"),
    ("high_pace_vol", "pace_vol", ">=", "q75", "new: veto high prior tempo volatility"),
    ("back_to_back", "b2b_any", "==", 1.0, "new: veto back-to-back"),
]

TEAM_ALIAS = {
    "albany great danes": "UAlbany Great Danes",
    "american eagles": "American University Eagles",
    "arkansas-little rock trojans": "Little Rock Trojans",
    "army knights": "Army Black Knights",
    "boston univ. terriers": "Boston University Terriers",
    "csu bakersfield roadrunners": "Cal State Bakersfield Roadrunners",
    "csu fullerton titans": "Cal State Fullerton Titans",
    "csu northridge matadors": "Cal State Northridge Matadors",
    "cal baptist lancers": "California Baptist Lancers",
    "central connecticut st blue devils": "Central Connecticut Blue Devils",
    "florida intl golden panthers": "Florida International Panthers",
    "fort wayne mastodons": "Purdue Fort Wayne Mastodons",
    "gw revolutionaries": "George Washington Revolutionaries",
    "gardner-webb bulldogs": "Gardner-Webb Runnin' Bulldogs",
    "grambling st tigers": "Grambling Tigers",
    "grand canyon antelopes": "Grand Canyon Lopes",
    "liu sharks": "Long Island University Sharks",
    "long beach st 49ers": "Long Beach State Beach",
    "loyola (chi) ramblers": "Loyola Chicago Ramblers",
    "loyola (md) greyhounds": "Loyola Maryland Greyhounds",
    "miss valley st delta devils": "Mississippi Valley State Delta Devils",
    "mt. st. marys mountaineers": "Mount St. Mary's Mountaineers",
    "n colorado bears": "Northern Colorado Bears",
    "nicholls st colonels": "Nicholls Colonels",
    "prairie view panthers": "Prairie View A&M Panthers",
    "regent university royals": "Regent Royals",
    "se missouri st redhawks": "Southeast Missouri State Redhawks",
    "sam houston st bearkats": "Sam Houston Bearkats",
    "seattle redhawks": "Seattle U Redhawks",
    "st. thomas (mn) tommies": "St. Thomas-Minnesota Tommies",
    "tenn-martin skyhawks": "UT Martin Skyhawks",
    "texas a&m-cc islanders": "Texas A&M-Corpus Christi Islanders",
    "umkc kangaroos": "Kansas City Roos",
    "iupui jaguars": "IU Indianapolis Jaguars",
}


def _in_dir():
    p = Path(os.environ["AGENT37_INPUT_DIR"])
    return p


def _out_dir():
    p = Path(os.environ["AGENT37_OUTPUT_DIR"])
    p.mkdir(parents=True, exist_ok=True)
    return p


def _jsonable(x):
    if isinstance(x, dict):
        return {str(k): _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]
    if hasattr(x, "item"):
        try:
            return _jsonable(x.item())
        except Exception:
            pass
    if isinstance(x, float):
        return None if (not math.isfinite(x)) else x
    return x


def _finite(v, default=None):
    try:
        f = float(v)
        return f if math.isfinite(f) else default
    except Exception:
        return default


def _fee(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0


def _ndtr(x):
    return ndtr(np.asarray(x, dtype=float))


def _erfc(x):
    return math.erfc(float(x))


def _boot_mean_ci(vals, groups, seed=800, nboot=1000):
    x = np.asarray(vals, dtype=float)
    g = np.asarray(groups, dtype=str)
    ok = np.isfinite(x) & (g != "nan")
    x, g = x[ok], g[ok]
    if len(x) < 2 or len(np.unique(g)) < 2:
        return [None, None]
    ug, inv = np.unique(g, return_inverse=True)
    sums = np.bincount(inv, weights=x, minlength=len(ug))
    counts = np.bincount(inv, minlength=len(ug))
    rng = np.random.default_rng(seed)
    ix = rng.integers(0, len(ug), size=(nboot, len(ug)))
    draws = sums[ix].sum(axis=1) / counts[ix].sum(axis=1)
    return [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]


def _cluster_p(vals, groups, seed=800, nboot=1000):
    x = np.asarray(vals, dtype=float)
    g = np.asarray(groups, dtype=str)
    ok = np.isfinite(x) & (g != "nan")
    x, g = x[ok], g[ok]
    if len(x) < 2 or len(np.unique(g)) < 2:
        return None
    ug, inv = np.unique(g, return_inverse=True)
    sums = np.bincount(inv, weights=x, minlength=len(ug))
    counts = np.bincount(inv, minlength=len(ug))
    rng = np.random.default_rng(seed)
    ix = rng.integers(0, len(ug), size=(nboot, len(ug)))
    draws = sums[ix].sum(axis=1) / counts[ix].sum(axis=1)
    se = float(np.std(draws, ddof=1))
    mu = float(np.mean(x))
    if se == 0:
        return 1.0 if mu == 0 else 0.0
    return float(_erfc(abs(mu / se) / math.sqrt(2.0)))


def _p_welch_game(df, mask_a, mask_b):
    a = df.loc[mask_a].groupby("gid")["hit"].mean().to_numpy(float)
    b = df.loc[mask_b].groupby("gid")["hit"].mean().to_numpy(float)
    if len(a) < 2 or len(b) < 2:
        return None
    d = float(a.mean() - b.mean())
    se = math.sqrt(float(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))
    if se == 0:
        return 1.0 if d == 0 else 0.0
    return float(_erfc(abs(d / se) / math.sqrt(2.0)))


def _bh_holm(rows, pkey="p_raw"):
    valid = [i for i, r in enumerate(rows) if r.get(pkey) is not None]
    n = len(valid)
    if n == 0:
        return rows
    order = sorted(valid, key=lambda i: float(rows[i][pkey]))
    bh_run = 1.0
    bh = {}
    for rev_rank, ix in enumerate(reversed(order), 1):
        val = float(rows[ix][pkey]) * n / (n - rev_rank + 1)
        bh_run = min(bh_run, val)
        bh[ix] = min(1.0, bh_run)
    holm_run = 0.0
    holm = {}
    for rank, ix in enumerate(order):
        holm_run = max(holm_run, (n - rank) * float(rows[ix][pkey]))
        holm[ix] = min(1.0, holm_run)
    for i in range(len(rows)):
        if i in bh:
            rows[i]["q_bh"] = bh[i]
            rows[i]["p_holm"] = holm[i]
        else:
            rows[i]["q_bh"] = None
            rows[i]["p_holm"] = None
    return rows


# ---------------------------------------------------------------------------
# Input discovery
# ---------------------------------------------------------------------------
def _parquet_files(root):
    return sorted(p for p in root.rglob("*.parquet"))


def _odds_files(root, kind):
    ps = _parquet_files(root)
    out = []
    for p in ps:
        s = p.as_posix()
        if "quote_time_log" in s or p.name.startswith("snap_"):
            continue
        if kind == "close_alts":
            if "close_alts" in s:
                out.append(p)
        elif kind == "close":
            if "close_alts" in s:
                continue
            if "kind=close" in s or "/close/" in s or p.parent.name == "close":
                out.append(p)
    return sorted(out)


def _one(root, name):
    hits = sorted(root.rglob(name))
    if not hits:
        raise FileNotFoundError(name)
    return hits[0]


def _parse_snapshot_date_file(name):
    m = re.search(r"(\d{8}T\d{4}Z)", name)
    return m.group(1) if m else name


# ---------------------------------------------------------------------------
# Team-game features (strictly prior, built from local team box scores)
# ---------------------------------------------------------------------------
def build_team_features(root):
    tb_files = sorted(root.rglob("team_box_*.parquet"))
    if not tb_files:
        raise FileNotFoundError("team_box_*.parquet")
    need = [
        "game_id", "team_id", "opponent_team_id", "team_home_away", "team_score",
        "opponent_team_score", "fouls", "free_throws_attempted",
        "field_goals_attempted", "three_point_field_goals_attempted",
        "offensive_rebounds", "turnovers",
    ]
    parts = []
    for f in tb_files:
        m = re.search(r"team_box_(\d{4})", f.name)
        if not m:
            continue
        s = int(m.group(1))
        df = pd.read_parquet(f)
        keep = [c for c in need if c in df.columns]
        df = df[keep].copy()
        df["season"] = s
        parts.append(df)
    tb = pd.concat(parts, ignore_index=True)
    for c in need:
        if c not in tb.columns:
            tb[c] = np.nan

    g = pd.read_parquet(_one(root, "games.parquet"))
    gcols = [
        "game_id", "season", "start_utc", "final", "periods", "home_id", "away_id",
        "home_abbr", "away_abbr", "home_name", "away_name", "home_display",
        "away_display", "home_score", "away_score", "game_day",
    ]
    g = g[[c for c in gcols if c in g.columns]].copy()
    g["game_id"] = pd.to_numeric(g["game_id"], errors="coerce")
    g = g[g["game_id"].notna()].copy()
    g["game_id"] = g["game_id"].astype("int64")
    start = pd.to_datetime(g["start_utc"], utc=True, errors="coerce")
    g["slate_date"] = start.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    g["pt_date"] = start.dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d")
    g = g[g["final"].astype(str).str.lower().isin(["true", "1"])].copy()
    g["home_score"] = pd.to_numeric(g["home_score"], errors="coerce")
    g["away_score"] = pd.to_numeric(g["away_score"], errors="coerce")
    g = g[g["home_score"].notna() & g["away_score"].notna()].copy()
    g["margin"] = g["home_score"] - g["away_score"]
    g["total_points"] = g["home_score"] + g["away_score"]

    tb["game_id"] = pd.to_numeric(tb["game_id"], errors="coerce")
    tb = tb[tb["game_id"].notna()].copy()
    tb["game_id"] = tb["game_id"].astype("int64")
    tb = tb.merge(
        g[["game_id", "start_utc", "periods", "slate_date", "pt_date",
           "home_id", "away_id", "home_abbr", "away_abbr", "home_display",
           "away_display", "home_name", "away_name", "home_score", "away_score",
           "margin", "total_points"]],
        on="game_id", how="inner",
    )
    tb = tb[tb["home_score"].notna()].copy()

    opp_cols = [
        "fouls", "free_throws_attempted", "field_goals_attempted",
        "three_point_field_goals_attempted", "offensive_rebounds", "turnovers",
    ]
    opp = tb[["game_id", "team_id"] + opp_cols].rename(
        columns={**{c: "opp_" + c for c in opp_cols}, "team_id": "opponent_team_id"}
    )
    tb = tb.merge(opp, on=["game_id", "opponent_team_id"], how="left")

    for c in ["fouls", "free_throws_attempted", "field_goals_attempted",
              "three_point_field_goals_attempted", "offensive_rebounds", "turnovers",
              "opp_fouls", "opp_free_throws_attempted", "opp_field_goals_attempted",
              "opp_three_point_field_goals_attempted", "opp_offensive_rebounds",
              "opp_turnovers", "team_score", "opponent_team_score"]:
        tb[c] = pd.to_numeric(tb[c], errors="coerce")

    tb["poss"] = (tb["field_goals_attempted"] + 0.44 * tb["free_throws_attempted"]
                  - tb["offensive_rebounds"] + tb["turnovers"]).clip(lower=30.0)
    tb["opp_poss"] = (tb["opp_field_goals_attempted"] + 0.44 * tb["opp_free_throws_attempted"]
                      - tb["opp_offensive_rebounds"] + tb["opp_turnovers"]).clip(lower=30.0)
    periods = pd.to_numeric(tb["periods"], errors="coerce").fillna(2.0)
    minutes = 40.0 + 5.0 * np.maximum(0.0, periods - 2.0)
    tb["pace40"] = 0.5 * (tb["poss"] + tb["opp_poss"]) * 40.0 / minutes
    tb["ppp"] = tb["team_score"] / tb["poss"]
    tb["opp_ppp"] = tb["opponent_team_score"] / tb["opp_poss"]
    tb["net"] = tb["ppp"] - tb["opp_ppp"]
    tb["foul100"] = 100.0 * tb["fouls"] / tb["poss"]
    tb["fta_rate"] = tb["free_throws_attempted"] / tb["field_goals_attempted"].clip(lower=1.0)
    tb["three_rate"] = (tb["three_point_field_goals_attempted"]
                        / tb["field_goals_attempted"].clip(lower=1.0))
    tb["margin"] = tb["team_score"] - tb["opponent_team_score"]
    tb["close_game"] = (tb["margin"].abs() <= 8).astype(float)
    tb["ot"] = (periods > 2).astype(float)
    tb["start_utc"] = pd.to_datetime(tb["start_utc"], utc=True, errors="coerce")
    tb["slate_date"] = tb["slate_date"].astype(str)

    tb = tb.sort_values(["season", "team_id", "start_utc", "game_id"]).reset_index(drop=True)
    grp_keys = ["season", "team_id"]
    tb["n_prior"] = tb.groupby(grp_keys, sort=False).cumcount().astype(float)
    mean_cols = ["pace40", "ppp", "opp_ppp", "net", "margin", "foul100", "fta_rate",
                 "three_rate", "close_game", "ot", "team_score", "opponent_team_score"]
    n_prior = tb["n_prior"].to_numpy(float)
    for c in mean_cols:
        x = pd.to_numeric(tb[c], errors="coerce").fillna(0.0)
        cs = tb.assign(_x=x).groupby(grp_keys, sort=False)["_x"].cumsum().to_numpy(float) - x.to_numpy(float)
        with np.errstate(divide="ignore", invalid="ignore"):
            prior = np.where(n_prior > 0, cs / n_prior, np.nan)
        tb["_raw_prior_" + c] = prior
    for c in ["net", "pace40"]:
        x = pd.to_numeric(tb[c], errors="coerce").fillna(0.0)
        cs = tb.assign(_x=x).groupby(grp_keys, sort=False)["_x"].cumsum().to_numpy(float) - x.to_numpy(float)
        x2 = x * x
        cs2 = tb.assign(_x=x2).groupby(grp_keys, sort=False)["_x"].cumsum().to_numpy(float) - x2.to_numpy(float)
        with np.errstate(divide="ignore", invalid="ignore"):
            mu = np.where(n_prior > 0, cs / n_prior, np.nan)
            var = np.where(n_prior >= 2, (cs2 - n_prior * mu * mu) / np.maximum(n_prior - 1.0, 1.0), np.nan)
        tb["_raw_prior_" + c + "_std"] = np.sqrt(np.clip(var, 0.0, None))

    # prior-season team averages (season-1) for shrinkage
    season_team = tb.groupby(["season", "team_id"], as_index=False)[mean_cols].mean()
    season_team["net_std"] = tb.groupby(["season", "team_id"], as_index=False)["net"].std()["net"]
    season_team["pace40_std"] = tb.groupby(["season", "team_id"], as_index=False)["pace40"].std()["pace40"]
    prev_lookup = {}
    for r in season_team.itertuples(index=False):
        prev_lookup[(int(r.season) + 1, int(r.team_id))] = r
    global_mean = tb.groupby("season")[mean_cols].mean()
    global_std = tb.groupby("season")[["net", "pace40"]].std()
    K = 4.0

    def prev_val(season, team_id, col, fallback):
        r = prev_lookup.get((int(season), int(team_id)))
        if r is not None:
            v = getattr(r, col, None)
            if v is not None and math.isfinite(float(v)):
                return float(v)
        if season - 1 in global_mean.index and col in global_mean.columns:
            v = global_mean.loc[season - 1, col]
            if math.isfinite(float(v)):
                return float(v)
        return float(fallback)

    def prev_std(season, team_id, col, fallback):
        r = prev_lookup.get((int(season), int(team_id)))
        if r is not None:
            v = getattr(r, col, None)
            if v is not None and math.isfinite(float(v)):
                return float(v)
        if season - 1 in global_std.index and col in global_std.columns:
            v = global_std.loc[season - 1, col]
            if math.isfinite(float(v)):
                return float(v)
        return float(fallback)

    fallback_means = tb[mean_cols].mean()
    fallback_std = tb[["net", "pace40"]].std()
    seasons = tb["season"].to_numpy(int)
    team_ids = tb["team_id"].to_numpy(int)
    for c in mean_cols:
        prev_arr = np.array([prev_val(seasons[i], team_ids[i], c, fallback_means[c])
                             for i in range(len(tb))], dtype=float)
        raw = tb["_raw_prior_" + c].to_numpy(float)
        raw = np.where(np.isfinite(raw), raw, 0.0)
        shrunk = (n_prior * raw + K * prev_arr) / (n_prior + K)
        tb["f_prior_" + c] = shrunk
    for c in ["net", "pace40"]:
        prev_arr = np.array([prev_std(seasons[i], team_ids[i], c + "_std", fallback_std[c])
                             for i in range(len(tb))], dtype=float)
        raw = tb["_raw_prior_" + c + "_std"].to_numpy(float)
        raw = np.where(np.isfinite(raw), raw, 0.0)
        tb["f_prior_" + c + "_std"] = (n_prior * raw + K * prev_arr) / (n_prior + K)

    tb = tb.sort_values(["team_id", "start_utc", "game_id"]).reset_index(drop=True)
    prev_start = tb.groupby("team_id", sort=False)["start_utc"].shift(1)
    rest_days = (tb["start_utc"] - prev_start).dt.total_seconds() / 86400.0
    tb["rest_days"] = rest_days
    tb["b2b"] = (rest_days <= 1.5).astype(float)

    home = tb[tb["team_home_away"].astype(str).str.lower() == "home"].set_index("game_id")
    away = tb[tb["team_home_away"].astype(str).str.lower() == "away"].set_index("game_id")
    common = home.index.intersection(away.index)
    gf = pd.DataFrame(index=common)
    gf["game_id"] = common.astype("int64")
    for c in ["season", "slate_date", "pt_date", "start_utc", "home_display", "away_display",
              "home_abbr", "away_abbr", "home_name", "away_name",
              "home_score", "away_score", "margin", "total_points", "periods"]:
        col = c if c in home.columns else c
        gf[c] = home.loc[common, col].values

    def hv(col):
        return home.loc[common, col].to_numpy(float)

    def av(col):
        return away.loc[common, col].to_numpy(float)

    gf["h_prior_pace"] = hv("f_prior_pace40")
    gf["a_prior_pace"] = av("f_prior_pace40")
    gf["tempo"] = 0.5 * (gf["h_prior_pace"] + gf["a_prior_pace"])
    gf["h_prior_net"] = hv("f_prior_net")
    gf["a_prior_net"] = av("f_prior_net")
    gf["eff_gap"] = (gf["h_prior_net"] - gf["a_prior_net"]).abs()
    gf["h_prior_net_std"] = hv("f_prior_net_std")
    gf["a_prior_net_std"] = av("f_prior_net_std")
    gf["eff_vol"] = 0.5 * (gf["h_prior_net_std"] + gf["a_prior_net_std"])
    gf["foul_rate"] = 0.5 * (hv("f_prior_foul100") + av("f_prior_foul100"))
    gf["fta_rate"] = 0.5 * (hv("f_prior_fta_rate") + av("f_prior_fta_rate"))
    gf["three_rate"] = 0.5 * (hv("f_prior_three_rate") + av("f_prior_three_rate"))
    gf["close_share"] = 0.5 * (hv("f_prior_close_game") + av("f_prior_close_game"))
    gf["h_prior_pace_std"] = hv("f_prior_pace40_std")
    gf["a_prior_pace_std"] = av("f_prior_pace40_std")
    gf["pace_vol"] = 0.5 * (gf["h_prior_pace_std"] + gf["a_prior_pace_std"])
    gf["h_rest"] = np.where(np.isfinite(hv("rest_days")), hv("rest_days"), 7.0)
    gf["a_rest"] = np.where(np.isfinite(av("rest_days")), av("rest_days"), 7.0)
    gf["b2b_any"] = ((gf["h_rest"] <= 1.5) | (gf["a_rest"] <= 1.5)).astype(float)
    gf["h_prior_margin"] = hv("f_prior_margin")
    gf["a_prior_margin"] = av("f_prior_margin")
    gf["proj_margin"] = gf["h_prior_margin"] - gf["a_prior_margin"] + 3.5
    gf["proj_margin_abs"] = gf["proj_margin"].abs()
    gf["pred_total_local"] = 0.5 * (
        hv("f_prior_team_score") + hv("f_prior_opponent_team_score")
        + av("f_prior_team_score") + av("f_prior_opponent_team_score")
    )
    gf = gf.reset_index(drop=True)
    gf["game_id"] = pd.to_numeric(gf["game_id"], errors="coerce").astype("int64")
    gf["game_id_str"] = gf["game_id"].astype(str)
    gf["pair"] = [tuple(sorted([str(a), str(b)]))
                  for a, b in zip(gf["home_display"], gf["away_display"])]
    gf["slate_date"] = gf["slate_date"].astype(str)
    gf["pt_date"] = gf["pt_date"].astype(str)
    return gf, tb


# ---------------------------------------------------------------------------
# Residual (main-line anchored) feature model
# ---------------------------------------------------------------------------
def closing_consensus(root):
    cl = pd.read_parquet(_one(root, "closing_lines.parquet"))
    if "phase" in cl.columns:
        cl = cl[cl["phase"].astype(str).str.lower().eq("explicit_close")].copy()
    cl["game_id"] = pd.to_numeric(cl["game_id"], errors="coerce")
    cl = cl[cl["game_id"].notna()].copy()
    cl["game_id"] = cl["game_id"].astype("int64")
    for c in ["home_spread", "total"]:
        cl[c] = pd.to_numeric(cl[c], errors="coerce")
    agg = cl.groupby("game_id", as_index=False).agg(
        main_total=("total", "median"), main_home_spread=("home_spread", "median")
    )
    return agg.dropna(subset=["main_total", "main_home_spread"])


def _ridge_fit(X, y, lam=20.0):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    X1 = np.column_stack([np.ones(len(X)), X])
    P = np.eye(X1.shape[1]) * lam
    P[0, 0] = 0.0
    return np.linalg.solve(X1.T @ X1 + P, X1.T @ y)


def _fit_log_sigma(resid, X, lam=20.0):
    resid = np.asarray(resid, float)
    X = np.asarray(X, float)
    if len(resid) < 20:
        return np.r_[np.log(max(np.std(resid), 1.0)), np.zeros(X.shape[1])]

    def nll(params):
        a = params[0]
        g = params[1:]
        ls = np.clip(a + X @ g, np.log(1.5), np.log(80.0))
        s = np.exp(ls)
        return float(np.mean(ls + 0.5 * (resid / s) ** 2) + lam * np.mean(g ** 2))

    x0 = np.r_[np.log(max(float(np.std(resid)), 1e-3)), np.zeros(X.shape[1])]
    res = minimize(nll, x0, method="L-BFGS-B", options={"maxiter": 600})
    return np.asarray(res.x, float)


def fit_residual_model(gf, cl_agg, train_seasons, tag=""):
    g = gf[gf["season"].isin(train_seasons)].merge(cl_agg, on="game_id", how="inner")
    g["mmdd"] = g["slate_date"].astype(str).str[5:10]
    g = g[~g["mmdd"].isin(EXCLUDE_MMDD)].copy()
    for c in FEATS + ["total_points", "margin", "main_total", "main_home_spread", "pred_total_local"]:
        g[c] = pd.to_numeric(g[c], errors="coerce")
    g = g.dropna(subset=FEATS + ["total_points", "margin", "main_total", "main_home_spread", "pred_total_local"])
    if len(g) < 100:
        raise RuntimeError(f"insufficient training games for model {tag}: {len(g)}")
    feat_mean = g[FEATS].mean()
    feat_std = g[FEATS].std().replace(0.0, 1.0).fillna(1.0)
    Z = ((g[FEATS] - feat_mean) / feat_std).to_numpy(float)
    gap = (g["pred_total_local"] - g["main_total"]).to_numpy(float)
    gap_mean, gap_std = float(np.mean(gap)), float(np.std(gap) or 1.0)
    Ztot = np.column_stack([Z, (gap - gap_mean) / gap_std])
    y_t = (g["total_points"] - g["main_total"]).to_numpy(float)
    beta_t = _ridge_fit(Ztot, y_t, lam=20.0)
    pred_t = np.column_stack([np.ones(len(Ztot)), Ztot]) @ beta_t
    resid_t = y_t - pred_t
    sig_t = _fit_log_sigma(resid_t, Ztot, lam=20.0)
    y_s = (g["margin"] + g["main_home_spread"]).to_numpy(float)
    sig_s = _fit_log_sigma(y_s, Z, lam=20.0)
    model = {
        "tag": tag,
        "train_seasons": list(map(int, train_seasons)),
        "train_games": int(len(g)),
        "FEATS": list(FEATS),
        "feat_mean": feat_mean.to_dict(),
        "feat_std": feat_std.to_dict(),
        "local_gap_mean": gap_mean,
        "local_gap_std": gap_std,
        "total_mean_beta": beta_t.tolist(),
        "total_sigma_a": float(sig_t[0]),
        "total_sigma_g": sig_t[1:].tolist(),
        "spread_sigma_a": float(sig_s[0]),
        "spread_sigma_g": sig_s[1:].tolist(),
        "sd_min_total": 6.0,
        "sd_max_total": 30.0,
        "sd_min_spread": 4.0,
        "sd_max_spread": 30.0,
        "resid_total_mean": float(np.mean(y_t)),
        "resid_total_std": float(np.std(y_t)),
        "resid_spread_mean": float(np.mean(y_s)),
        "resid_spread_std": float(np.std(y_s)),
    }
    return model


def predict_panel(df, model):
    p = np.full(len(df), np.nan)
    feats = model["FEATS"]
    fm = pd.Series(model["feat_mean"])
    fs = pd.Series(model["feat_std"])
    Xcols = df.reindex(columns=feats).astype(float)
    ok_feat = Xcols.notna().all(axis=1)
    X = ((Xcols - fm[feats].values) / fs[feats].values).to_numpy(float)
    mt = (df["market_family"].eq("total") & ok_feat
          & df["main_total"].notna() & df["line"].notna())
    if mt.any():
        sub = df[mt]
        gap = ((sub["pred_total_local"].to_numpy(float) - sub["main_total"].to_numpy(float)
                - model["local_gap_mean"]) / model["local_gap_std"])
        Xt = np.column_stack([X[mt.to_numpy()], gap])
        beta = np.asarray(model["total_mean_beta"], float)
        mu = sub["main_total"].to_numpy(float) + np.column_stack([np.ones(len(Xt)), Xt]) @ beta
        ls = model["total_sigma_a"] + Xt @ np.asarray(model["total_sigma_g"], float)
        sd = np.exp(np.clip(ls, math.log(model["sd_min_total"]), math.log(model["sd_max_total"])))
        p_over = _ndtr((mu - sub["line"].to_numpy(float)) / sd)
        side = sub["side_norm"].astype(str).str.lower().to_numpy()
        p[mt.to_numpy()] = np.where(side == "over", p_over, 1.0 - p_over)
    ms = (df["market_family"].eq("spread") & ok_feat & df["cushion"].notna())
    if ms.any():
        sub = df[ms]
        ls = model["spread_sigma_a"] + X[ms.to_numpy()] @ np.asarray(model["spread_sigma_g"], float)
        sd = np.exp(np.clip(ls, math.log(model["sd_min_spread"]), math.log(model["sd_max_spread"])))
        p[ms.to_numpy()] = _ndtr(sub["cushion"].to_numpy(float) / sd)
    return p


# ---------------------------------------------------------------------------
# Odds panel (real-vig book alternate ladders)
# ---------------------------------------------------------------------------
def _norm_name(s):
    s = str(s).lower().replace(".", "").replace("'", "")
    s = re.sub(r"\bst\b", "state", s)
    s = s.replace("&", "and").replace("-", " ")
    return re.sub(r"\s+", " ", s).strip()


def _name_mapper(names):
    import difflib
    nn = {}
    for x in names:
        nn.setdefault(_norm_name(x), x)

    def map_name(x):
        if x in names:
            return x
        k = _norm_name(x)
        if k in nn:
            return nn[k]
        if k in TEAM_ALIAS:
            t = _norm_name(TEAM_ALIAS[k])
            if t in nn:
                return nn[t]
            cand = difflib.get_close_matches(t, list(nn), n=1, cutoff=0.6)
            if cand:
                return nn[cand[0]]
        cand = difflib.get_close_matches(k, list(nn), n=1, cutoff=0.72)
        if cand:
            return nn[cand[0]]
        return None
    return map_name, nn


def _am2imp(price):
    p = np.asarray(price, float)
    return np.where(p > 0, 100.0 / (100.0 + p), np.abs(p) / (100.0 + np.abs(p)))


def _am2dec(price):
    p = np.asarray(price, float)
    return np.where(p > 0, 1.0 + p / 100.0, 1.0 + 100.0 / np.abs(p))


def read_odds(root, kind):
    files = _odds_files(root, kind)
    if not files:
        raise FileNotFoundError(f"no odds files for kind={kind}")
    import duckdb
    con = duckdb.connect()
    farr = "[" + ",".join("'" + p.as_posix().replace("'", "''") + "'" for p in files) + "]"
    df = con.execute(f"""
        select event_id, any_value(commence_time) commence_time,
               any_value(home_team) home_team, any_value(away_team) away_team,
               outcome, market, point, price, any_value(bookmaker) bookmaker
        from read_parquet({farr}, union_by_name=true)
        where market in ('alternate_totals','alternate_spreads')
          and point is not null and price is not null and price <> 0
        group by event_id, outcome, market, point, price
    """).df()
    con.close()
    # The group-by above would merge bookmakers with identical prices: keep bookmaker
    # via a second exact read (cheap) only if duplicates exist.
    return df


def read_odds_exact(root, kind):
    files = _odds_files(root, kind)
    if not files:
        raise FileNotFoundError(f"no odds files for kind={kind}")
    import duckdb
    con = duckdb.connect()
    farr = "[" + ",".join("'" + p.as_posix().replace("'", "''") + "'" for p in files) + "]"
    df = con.execute(f"""
        select event_id, commence_time, home_team, away_team, bookmaker, market,
               outcome, point, price
        from read_parquet({farr}, union_by_name=true)
        where market in ('alternate_totals','alternate_spreads')
          and point is not null and price is not null and price <> 0
    """).df()
    con.close()
    return df


def build_book_alt_panel(root, kind, gf, season, date_min=None, date_max=None):
    raw = read_odds_exact(root, kind)
    con_meta = pd.DataFrame({
        "event_id": raw["event_id"], "commence_time": raw["commence_time"],
        "home_team": raw["home_team"], "away_team": raw["away_team"],
    }).drop_duplicates("event_id")
    ct = pd.to_datetime(con_meta["commence_time"], utc=True, errors="coerce")
    con_meta["slate_date"] = ct.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    names = sorted(set(gf["home_display"].dropna()) | set(gf["away_display"].dropna()))
    mapper, _ = _name_mapper(names)
    team_vals = sorted(set(raw["home_team"].dropna()) | set(raw["away_team"].dropna())
                       | set(raw.loc[raw["market"].eq("alternate_spreads"), "outcome"].dropna()))
    tmap = {x: mapper(x) for x in team_vals}
    con_meta["home_display"] = con_meta["home_team"].map(tmap)
    con_meta["away_display"] = con_meta["away_team"].map(tmap)
    con_meta["pair"] = [tuple(sorted([str(a), str(b)]))
                        for a, b in zip(con_meta["home_display"], con_meta["away_display"])]

    gm = gf[gf["season"].eq(season)].copy()
    gm = gm[["game_id", "slate_date", "pair", "home_display", "away_display",
             "home_score", "away_score", "margin", "total_points"]].drop_duplicates(
        ["slate_date", "pair"])
    ev = con_meta.merge(gm, on=["slate_date", "pair"], how="left",
                        suffixes=("", "_g"))
    if date_min is not None:
        ev = ev[ev["slate_date"] >= date_min]
    if date_max is not None:
        ev = ev[ev["slate_date"] <= date_max]
    ev["mmdd"] = ev["slate_date"].astype(str).str[5:10]
    ev = ev[~ev["mmdd"].isin(EXCLUDE_MMDD)]
    ev_map = ev.dropna(subset=["game_id"])[["event_id", "game_id", "slate_date",
                                             "home_display", "away_display",
                                             "home_score", "away_score", "margin",
                                             "total_points"]].copy()
    ev_map["game_id"] = ev_map["game_id"].astype("int64")

    raw = raw.merge(ev_map, on="event_id", how="inner")
    raw["imp"] = _am2imp(raw["price"].to_numpy(float))
    raw["dec"] = _am2dec(raw["price"].to_numpy(float))
    raw["line"] = pd.to_numeric(raw["point"], errors="coerce")

    gf_feat_cols = list(dict.fromkeys(["game_id"] + FEATS + ["pred_total_local", "proj_margin_abs"]))
    gf_feat = gf[gf_feat_cols].copy()
    gf_feat = gf_feat.drop_duplicates("game_id")

    records = []
    # ---- totals ----
    tot = raw[raw["market"].eq("alternate_totals")].copy()
    tot["outcome"] = tot["outcome"].astype(str)
    tot = tot[tot["outcome"].isin(["Over", "Under"])].copy()
    k = ["event_id", "bookmaker", "line"]
    tot["psum"] = tot.groupby(k, dropna=False)["imp"].transform("sum")
    tot["ncnt"] = tot.groupby(k, dropna=False)["outcome"].transform("nunique")
    tot["p_fair"] = np.where((tot["ncnt"].eq(2)) & (tot["psum"] > 0),
                             tot["imp"] / tot["psum"], np.nan)
    tot = tot[tot["p_fair"].notna()].copy()
    ov = tot[tot["outcome"].eq("Over")].groupby(["event_id", "line"], as_index=False)["p_fair"].median()
    ov["d"] = (ov["p_fair"] - 0.5).abs()
    main_t = ov.sort_values(["event_id", "d", "line"]).groupby("event_id", as_index=False).first()
    main_t = main_t[["event_id", "line"]].rename(columns={"line": "main_line"})
    tot = tot.merge(main_t, on="event_id", how="left")
    tot["hit"] = np.where(tot["outcome"].eq("Under"),
                          tot["total_points"] < tot["line"], tot["total_points"] > tot["line"])
    idx = tot.groupby(["event_id", "line", "outcome"])["dec"].idxmax()
    best = tot.loc[idx].copy()
    pm = tot.groupby(["event_id", "line", "outcome"], as_index=False).agg(
        p_market=("p_fair", "median"), n_books=("bookmaker", "nunique"))
    best = best.merge(pm, on=["event_id", "line", "outcome"], how="left")
    best["ask"] = best["imp"]
    best["market_family"] = "total"
    best["side_norm"] = best["outcome"].astype(str).str.lower().map(
        {"over": "Over", "under": "Under"})
    best["rung_dist"] = (best["line"] - best["main_line"]).abs()
    best["cushion"] = np.nan
    best["main_total"] = best["main_line"]
    best["line_display"] = best["line"].map(lambda x: f"{x:.1f}")
    best["side_name"] = best["outcome"].astype(str)
    records.append(best)

    # ---- spreads ----
    spr = raw[raw["market"].eq("alternate_spreads")].copy()
    spr["team"] = spr["outcome"].map(tmap)
    spr = spr[spr["team"].notna()].copy()
    spr["opp_team"] = np.where(spr["team"].eq(spr["home_display"]),
                               spr["away_display"], spr["home_display"])
    peer = spr[["event_id", "bookmaker", "line", "team", "imp"]].rename(
        columns={"line": "peer_line", "team": "opp_team", "imp": "peer_imp"})
    spr = spr.merge(peer, on=["event_id", "bookmaker", "opp_team"], how="left")
    spr = spr[spr["line"].eq(-spr["peer_line"])].copy()
    spr["p_fair"] = spr["imp"] / (spr["imp"] + spr["peer_imp"])
    spr["team_margin"] = np.where(spr["team"].eq(spr["home_display"]),
                                  spr["margin"], -spr["margin"])
    spr["hit"] = (spr["team_margin"] + spr["line"]) > 0
    spr = spr[(spr["team_margin"] + spr["line"]).abs() > 1e-9].copy()
    ms = spr.groupby(["event_id", "team", "line"], as_index=False)["p_fair"].median()
    ms["d"] = (ms["p_fair"] - 0.5).abs()
    main_s = ms.sort_values(["event_id", "team", "d", "line"]).groupby(
        ["event_id", "team"], as_index=False).first()
    main_s = main_s[["event_id", "team", "line"]].rename(columns={"line": "main_line"})
    spr = spr.merge(main_s, on=["event_id", "team"], how="left")
    idx = spr.groupby(["event_id", "team", "line"])["dec"].idxmax()
    bs = spr.loc[idx].copy()
    pm_s = spr.groupby(["event_id", "team", "line"], as_index=False).agg(
        p_market=("p_fair", "median"), n_books=("bookmaker", "nunique"))
    bs = bs.merge(pm_s, on=["event_id", "team", "line"], how="left")
    bs["ask"] = bs["imp"]
    bs["market_family"] = "spread"
    bs["side_norm"] = "cushion"
    bs["cushion"] = bs["line"] - bs["main_line"]
    bs["rung_dist"] = bs["cushion"].abs()
    bs["main_total"] = np.nan
    bs["line_display"] = bs["line"].map(lambda x: f"{x:+.1f}")
    bs["side_name"] = bs["team"].astype(str)
    records.append(bs)

    panel = pd.concat([r for r in records], ignore_index=True, sort=False)
    panel["gid"] = panel["game_id"].astype(str)
    panel["date"] = panel["slate_date"].astype(str)
    panel["fee"] = 0.0
    panel["cost"] = panel["ask"]
    panel["profit"] = panel["hit"].astype(float) - panel["cost"]
    panel["roi"] = panel["profit"] / panel["cost"]
    panel["p_model"] = np.nan
    panel["kalshi_mid"] = np.nan
    panel["p_b1"] = panel["p_market"]
    panel = panel.merge(gf_feat, on="game_id", how="left")
    # model predictions
    try:
        panel["p_model"] = predict_panel(panel, build_book_alt_panel._model)  # type: ignore[attr-defined]
    except Exception:
        pass
    coverage = {
        "odds_rows_raw": int(len(raw)),
        "events_in_window": int(ev_map["event_id"].nunique()),
        "events_mapped": int(raw["event_id"].nunique()),
        "panel_rows": int(len(panel)),
        "panel_games": int(panel["gid"].nunique()),
        "panel_dates": int(panel["date"].nunique()),
        "date_min": str(panel["date"].min()) if len(panel) else None,
        "date_max": str(panel["date"].max()) if len(panel) else None,
        "unmatched_team_names": int(sum(1 for v in tmap.values() if v is None)),
    }
    return panel, coverage


def add_book_model_predictions(panel, model):
    panel = panel.copy()
    panel["p_model"] = predict_panel(panel, model)
    panel["p_b1"] = panel["p_market"]
    return panel


# ---------------------------------------------------------------------------
# Calibration table & booster evaluation
# ---------------------------------------------------------------------------
def rung_bucket_labels(panel):
    mk = panel["market_family"].astype(str)
    out = pd.Series(index=panel.index, dtype=object)
    tmask = mk.eq("total")
    smask = mk.eq("spread")
    d = pd.to_numeric(panel["rung_dist"], errors="coerce")
    out[tmask & (d <= 15)] = "r0_15"
    out[tmask & (d > 15) & (d <= 20)] = "r15_20"
    out[tmask & (d > 20)] = "r20plus"
    out[smask & (d <= 10)] = "r0_10"
    out[smask & (d > 10) & (d <= 15)] = "r10_15"
    out[smask & (d > 15)] = "r15plus"
    return out


def price_band_labels(ask):
    a = pd.to_numeric(ask, errors="coerce")
    out = pd.Series(index=a.index, dtype=object)
    out[(a >= 0.85) & (a <= 0.90)] = "85_90"
    out[(a > 0.90) & (a <= 0.95)] = "90_95"
    out[(a > 0.95) & (a <= 0.98)] = "95_98"
    return out


def calibration_table(panel):
    df = panel.copy()
    df["rk"] = rung_bucket_labels(df)
    df["pb"] = pd.cut(pd.to_numeric(df["ask"], errors="coerce"),
                      [0.0, 0.5, 0.7, 0.8, 0.85, 0.90, 0.95, 0.9800001, 1.01],
                      labels=["lt50", "50_70", "70_80", "80_85", "85_90", "90_95", "95_98", "gt98"])
    df = df.dropna(subset=["hit", "ask", "p_market"])
    rows = []
    for (fam, rk, pb), q in df.groupby(["market_family", "rk", "pb"], observed=True, sort=True):
        if len(q) == 0:
            continue
        rows.append({
            "market_family": str(fam), "rung_bucket": str(rk), "price_band": str(pb),
            "n": int(len(q)), "games": int(q["gid"].nunique()),
            "hit_rate": float(q["hit"].mean()),
            "mean_ask": float(q["ask"].mean()),
            "mean_p_market": float(q["p_market"].mean()),
            "hit_minus_ask": float(q["hit"].mean() - q["ask"].mean()),
            "hit_minus_p_market": float(q["hit"].mean() - q["p_market"].mean()),
            "brier_market": float(np.mean((q["p_market"] - q["hit"]) ** 2)),
        })
    return rows


def _metrics(df, label, price_mode):
    if df is None or len(df) == 0:
        return {"n": 0, "games": 0, "et_dates": 0, "hit_rate": None, "mean_ask": None,
                "hit_minus_ask": None, "mean_fee": None, "mean_p_market": None,
                "fee_adjusted_taker_roi": None, "roi_ci_game": [None, None],
                "roi_ci_date": [None, None], "loss_share": None,
                "brier_market": None, "selection": label}
    d = df
    hit = d["hit"].to_numpy(float)
    ask = d["ask"].to_numpy(float)
    fee = d["fee"].to_numpy(float)
    cost = d["cost"].to_numpy(float)
    roi = d["roi"].to_numpy(float)
    profit = d["profit"].to_numpy(float)
    pm = d["p_market"].to_numpy(float)
    out = {
        "n": int(len(d)), "games": int(d["gid"].nunique()),
        "et_dates": int(d["date"].nunique()),
        "hit_rate": float(hit.mean()),
        "mean_ask": float(ask.mean()),
        "hit_minus_ask": float(hit.mean() - ask.mean()),
        "mean_fee": float(fee.mean()),
        "mean_cost": float(cost.mean()),
        "hit_minus_cost": float(hit.mean() - cost.mean()),
        "mean_p_market": float(np.nanmean(pm)) if np.isfinite(pm).any() else None,
        "stake_dollars": float(cost.sum()),
        "profit_dollars": float(profit.sum()),
        "fee_adjusted_taker_roi": float(np.mean(roi)),
        "aggregate_roi": float(profit.sum() / max(cost.sum(), 1e-12)),
        "roi_ci_game": _boot_mean_ci(roi, d["gid"], 800),
        "roi_ci_date": _boot_mean_ci(roi, d["date"], 801),
        "brier_market": float(np.mean((pm - hit) ** 2)) if np.isfinite(pm).all() else None,
        "loss_share": float(1.0 - hit.mean()),
        "price_mode": price_mode,
        "selection": label,
    }
    pmod = d["p_model"].to_numpy(float)
    ok = np.isfinite(pmod) & np.isfinite(hit)
    if ok.sum() > 0:
        pclip = np.clip(pmod[ok], 1e-4, 1 - 1e-4)
        y = hit[ok]
        out["n_model"] = int(ok.sum())
        out["mean_p_model"] = float(pmod[ok].mean())
        out["brier_model"] = float(np.mean((pclip - y) ** 2))
        out["logloss_model"] = float(-np.mean(y * np.log(pclip) + (1 - y) * np.log(1 - pclip)))
        pmc = np.clip(pm[ok], 1e-4, 1 - 1e-4)
        out["logloss_market"] = float(-np.mean(y * np.log(pmc) + (1 - y) * np.log(1 - pmc)))
        out["dBrier_model_minus_market"] = float(out["brier_model"] - np.mean((pmc - y) ** 2))
        out["dLogLoss_model_minus_market"] = float(out["logloss_model"] - out["logloss_market"])
    else:
        out["n_model"] = 0
    return out


def _placebo(cell, mask_keep, n_draws=150, seed=800):
    kept = cell[mask_keep]
    if len(kept) == 0 or len(cell) == 0:
        return {"placebo_n": 0, "placebo_hit_mean": None, "placebo_loss_share": None,
                "placebo_roi_mean": None, "placebo_roi_ci": [None, None]}
    kbin = np.round(kept["ask"].to_numpy(float) * 100.0).astype(int)
    pbin = np.round(cell["ask"].to_numpy(float) * 100.0).astype(int)
    counts = pd.Series(kbin).value_counts().to_dict()
    idx_by_bin = {b: np.where(pbin == b)[0] for b in counts}
    ask_arr = cell["ask"].to_numpy(float)
    hit_arr = cell["hit"].to_numpy(float)
    roi_arr = cell["roi"].to_numpy(float)
    rng = np.random.default_rng(seed)
    hit_m, roi_m = [], []
    for _ in range(n_draws):
        hsum, rsum, n = 0.0, 0.0, 0
        for b, c in counts.items():
            arr = idx_by_bin.get(b)
            if arr is None or len(arr) == 0:
                j = int(np.argmin(np.abs(ask_arr - b / 100.0)))
                arr = np.array([j])
            pick = rng.choice(arr, size=int(c), replace=True)
            hsum += float(hit_arr[pick].sum())
            rsum += float(roi_arr[pick].sum())
            n += int(c)
        hit_m.append(hsum / n)
        roi_m.append(rsum / n)
    hit_m = np.asarray(hit_m)
    roi_m = np.asarray(roi_m)
    return {
        "placebo_n": int(len(kept)),
        "placebo_hit_mean": float(np.mean(hit_m)),
        "placebo_hit_ci": [float(np.percentile(hit_m, 2.5)), float(np.percentile(hit_m, 97.5))],
        "placebo_loss_share": float(1.0 - np.mean(hit_m)),
        "placebo_roi_mean": float(np.mean(roi_m)),
        "placebo_roi_ci": [float(np.percentile(roi_m, 2.5)), float(np.percentile(roi_m, 97.5))],
    }


def _threshold_for(thresholds, spec):
    name, feat, op, q, note = spec
    if op in (">=", "<="):
        return float(thresholds[feat][q])
    return float(q)


def _flag(df, feature, op, thr):
    x = pd.to_numeric(df[feature], errors="coerce")
    if op == ">=":
        return x >= thr
    if op == "<=":
        return x <= thr
    if op == "==":
        return x == thr
    return pd.Series(False, index=df.index)


def eval_booster(panel, thresholds, fold, price_source, price_mode):
    """Cells, veto cells, feature tests, model-vs-baseline tests on a booster panel."""
    df = panel.copy()
    df["pb"] = price_band_labels(df["ask"])
    df["rk"] = rung_bucket_labels(df)
    df = df[df["pb"].notna()].copy()
    df["family_key"] = df["market_family"].astype(str)
    df["cell"] = df["family_key"] + "|" + df["pb"].astype(str) + "|" + df["rk"].astype(str)
    cells_rows, veto_rows, feature_tests, model_rows, model_tests = [], [], [], [], []

    # unvetoed cells
    cell_groups = {}
    for cell_key, cell in df.groupby("cell", sort=True):
        fam, pb, rk = cell_key.split("|")
        m = _metrics(cell, f"{fold}:{cell_key}:unvetoed", price_mode)
        m.update({"fold": fold, "cell": cell_key, "market_family": fam,
                  "price_band": pb, "rung_bucket": rk, "veto": "none",
                  "unvetoed": True, "price_source": price_source})
        cells_rows.append(m)
        if len(cell) >= 50:
            cell_groups[cell_key] = cell

    # veto cells on cells with n>=50
    for cell_key, cell in cell_groups.items():
        fam, pb, rk = cell_key.split("|")
        for spec in VETO_SPECS:
            name, feat, op, q, note = spec
            if feat not in cell.columns:
                continue
            thr = _threshold_for(thresholds, spec)
            sub = cell[cell[feat].notna()].copy()
            if len(sub) < 20:
                continue
            flag = _flag(sub, feat, op, thr)
            kept = sub[~flag].copy()
            vetoed = sub[flag].copy()
            if len(kept) == 0 or len(vetoed) == 0:
                continue
            mk = _metrics(kept, f"{fold}:{cell_key}:veto_{name}", price_mode)
            mv = _metrics(vetoed, f"{fold}:{cell_key}:vetoed_out_{name}", price_mode)
            mu = _metrics(sub, f"{fold}:{cell_key}:unvetoed_same_{name}", price_mode)
            mu_cell = _metrics(cell, f"{fold}:{cell_key}:unvetoed", price_mode)
            plac = _placebo(cell, cell.index.isin(kept.index), seed=800 + len(veto_rows))
            p_hit = _p_welch_game(sub, sub.index.isin(kept.index), sub.index.isin(vetoed.index))
            p_roi = _cluster_p(kept["roi"].to_numpy(float), kept["gid"], 803)
            rec = dict(mk)
            rec.update({
                "fold": fold, "cell": cell_key, "market_family": fam,
                "price_band": pb, "rung_bucket": rk, "veto": name, "veto_note": note,
                "threshold": thr, "feature": feat, "op": op,
                "unvetoed_n": int(len(cell)), "unvetoed_n_same_feature": int(len(sub)),
                "unvetoed_hit_rate": mu_cell["hit_rate"],
                "unvetoed_loss_share": mu_cell["loss_share"],
                "unvetoed_roi": mu_cell["fee_adjusted_taker_roi"],
                "same_feature_unvetoed_hit_rate": mu["hit_rate"],
                "vetoed_out_n": int(len(vetoed)),
                "vetoed_out_hit_rate": float(vetoed["hit"].mean()),
                "vetoed_out_loss_share": float(1.0 - vetoed["hit"].mean()),
                "p_raw_hit_kept_vs_vetoed": p_hit,
                "p_raw_roi_game": p_roi,
                "price_source": price_source,
                **plac,
            })
            veto_rows.append(rec)

    # feature-level walk-forward tests pooled over booster panel
    for spec in VETO_SPECS:
        name, feat, op, q, note = spec
        if feat not in df.columns:
            continue
        thr = _threshold_for(thresholds, spec)
        sub = df[df[feat].notna()].copy()
        if len(sub) < 50:
            continue
        flag = _flag(sub, feat, op, thr)
        hi = sub[flag]
        lo = sub[~flag]
        if len(hi) < 10 or len(lo) < 10:
            continue
        feature_tests.append({
            "fold": fold, "feature": feat, "test": name, "op": op, "threshold": thr,
            "high_n": int(len(hi)), "low_n": int(len(lo)),
            "high_games": int(hi["gid"].nunique()), "low_games": int(lo["gid"].nunique()),
            "high_hit": float(hi["hit"].mean()), "low_hit": float(lo["hit"].mean()),
            "delta_hit_high_minus_low": float(hi["hit"].mean() - lo["hit"].mean()),
            "high_loss_share": float(1.0 - hi["hit"].mean()),
            "low_loss_share": float(1.0 - lo["hit"].mean()),
            "p_raw": _p_welch_game(sub, flag, ~flag),
            "new_candidate_variable": feat in NEW_FEATURES,
            "scope": "pooled_booster_panel",
        })

    # model vs baseline (Brier / log-loss, clustered by game and date)
    def add_model_test(sub, label):
        if len(sub) < 20:
            return
        ok = sub["p_model"].notna() & sub["p_market"].notna() & sub["hit"].notna()
        s = sub[ok]
        if len(s) < 20:
            return
        y = s["hit"].to_numpy(float)
        pm = np.clip(s["p_market"].to_numpy(float), 1e-4, 1 - 1e-4)
        po = np.clip(s["p_model"].to_numpy(float), 1e-4, 1 - 1e-4)
        dbrier = (po - y) ** 2 - (pm - y) ** 2
        dll = (-(y * np.log(po) + (1 - y) * np.log(1 - po))
               - (-(y * np.log(pm) + (1 - y) * np.log(1 - pm))))
        rec = {
            "fold": fold, "label": label, "price_source": price_source,
            "n": int(len(s)), "games": int(s["gid"].nunique()),
            "et_dates": int(s["date"].nunique()),
            "brier_model": float(np.mean((po - y) ** 2)),
            "brier_baseline": float(np.mean((pm - y) ** 2)),
            "brier_market": float(np.nanmean((pm - y) ** 2)),
            "dBrier_model_minus_baseline": float(np.mean(dbrier)),
            "dLogLoss_model_minus_baseline": float(np.mean(dll)),
            "dBrier_ci_game": _boot_mean_ci(dbrier, s["gid"], 811),
            "dBrier_ci_date": _boot_mean_ci(dbrier, s["date"], 812),
            "dLogLoss_ci_game": _boot_mean_ci(dll, s["gid"], 813),
            "p_raw_brier_game": _cluster_p(dbrier, s["gid"], 814),
            "p_raw_logloss_game": _cluster_p(dll, s["gid"], 815),
            "baseline_name": "B1_market_close_alt_fair" if price_mode == "sportsbook" else "Kalshi_mid",
        }
        model_rows.append(rec)
        model_tests.append({**rec, "test": "model_vs_baseline_brier",
                            "p_raw": rec["p_raw_brier_game"]})
        model_tests.append({**rec, "test": "model_vs_baseline_logloss",
                            "p_raw": rec["p_raw_logloss_game"]})

    add_model_test(df, f"{fold}:all_booster_rows")
    for cell_key, cell in cell_groups.items():
        add_model_test(cell, f"{fold}:cell:{cell_key}")

    return {
        "cells": cells_rows,
        "veto_cells": veto_rows,
        "feature_tests": feature_tests,
        "model_baseline": model_rows,
        "model_tests": model_tests,
    }


def compute_thresholds(gf, train_seasons):
    g = gf[gf["season"].isin(train_seasons)].copy()
    g["mmdd"] = g["slate_date"].astype(str).str[5:10]
    g = g[~g["mmdd"].isin(EXCLUDE_MMDD)]
    out = {}
    for feat in FEATS:
        x = pd.to_numeric(g[feat], errors="coerce").dropna()
        if len(x) == 0:
            out[feat] = {"q25": None, "q75": None, "median": None, "n": 0}
        else:
            out[feat] = {
                "q25": float(x.quantile(0.25)), "median": float(x.median()),
                "q75": float(x.quantile(0.75)), "n": int(len(x)),
            }
    return out


# ---------------------------------------------------------------------------
# History stage (F1: train 2023-24 -> test 2024-25 alt ladders Nov-Dec 2024)
# ---------------------------------------------------------------------------
def history_stage():
    root = _in_dir()
    outdir = _out_dir()
    gf, tb = build_team_features(root)
    cl = closing_consensus(root)

    # F2 coverage note: no alternate-ladder real prices for 2025-26
    f2_games = gf[gf["season"].eq(2026)]
    f2_alt_files = 0
    # F1 panel from close_alts (2024-25 season = season 2025)
    panel, cov = build_book_alt_panel(
        root, "close_alts", gf, season=2025,
        date_min="2024-11-04", date_max="2024-12-28")
    model = fit_residual_model(gf, cl, [2024], tag="F1_train_2023_24")
    panel = add_book_model_predictions(panel, model)
    thresholds = compute_thresholds(gf, [2024])

    # calibration table on all real-vig alt rows
    calib = calibration_table(panel)
    # booster panel: 85-98c best-book ask
    bp = panel[(panel["ask"] >= BAND_LO) & (panel["ask"] <= BAND_HI)].copy()
    bp["pb"] = price_band_labels(bp["ask"])
    bp["rk"] = rung_bucket_labels(bp)
    bp = bp[bp["pb"].notna()].copy()
    eval_res = eval_booster(bp, thresholds, "F1", "real_vig_book_alt_ladder_best_available",
                            "sportsbook")
    # descriptive by rung x price band for booster panel
    rung_price = []
    for (fam, rk, pb), q in bp.groupby(["market_family", "rk", "pb"], observed=True, sort=True):
        rung_price.append({
            "market_family": str(fam), "rung_bucket": str(rk), "price_band": str(pb),
            "n": int(len(q)), "games": int(q["gid"].nunique()),
            "et_dates": int(q["date"].nunique()),
            "hit_rate": float(q["hit"].mean()), "mean_ask": float(q["ask"].mean()),
            "mean_p_market": float(q["p_market"].mean()),
            "hit_minus_ask": float(q["hit"].mean() - q["ask"].mean()),
            "hit_minus_p_market": float(q["hit"].mean() - q["p_market"].mean()),
            "fee_adjusted_taker_roi": float(q["roi"].mean()),
            "loss_share": float(1.0 - q["hit"].mean()),
        })
    # feature/value summary of panel
    summ = _metrics(bp, "F1:all_booster", "sportsbook")

    pred_cols = ["p_model", "p_market", "p_b1", "kalshi_mid", "ask", "outcome", "date",
                 "gid", "fold", "market", "line", "side", "price_source",
                 "market_family", "rung_dist", "fee", "cost", "roi", "hit"]
    preds = pd.DataFrame({
        "p_model": bp["p_model"], "p_market": bp["p_market"], "p_b1": bp["p_b1"],
        "kalshi_mid": bp["kalshi_mid"], "ask": bp["ask"], "outcome": bp["hit"],
        "date": bp["date"], "gid": bp["gid"], "fold": "F1",
        "market": bp["market_family"], "line": bp["line_display"],
        "side": bp["side_name"], "price_source": bp["price_source_column"] if "price_source_column" in bp else "real_vig_book_alt_ladder_best_available",
        "market_family": bp["market_family"], "rung_dist": bp["rung_dist"],
        "fee": bp["fee"], "cost": bp["cost"], "roi": bp["roi"], "hit": bp["hit"],
    }).reindex(columns=pred_cols)

    # feature coverage in booster panel / model
    meta = {
        "study": STUDY, "stage": "history",
        "F1": {
            "coverage": cov,
            "panel_booster_rows": int(len(bp)),
            "panel_booster_games": int(bp["gid"].nunique()),
            "panel_booster_dates": int(bp["date"].nunique()),
            "booster_summary": summ,
            "rung_price_table": rung_price,
            "model": model,
            "thresholds": thresholds,
            "feature_nonnull": {f: int(bp[f].notna().sum()) for f in FEATS},
            "p_model_nonnull": int(bp["p_model"].notna().sum()),
        },
        "F2": {
            "season": "2025-26", "alt_ladder_available": False,
            "reason": "Odds API close_alts directory covers only 2024-25 (Nov 4-Dec 28 2024); no 2025-26 alternate-ladder prices exist; fs_parlay_legs NCAAB contains only main lines (price_source book_game_contract, ask ~0.52).",
            "games_in_features": int(f2_games["gid"].nunique()) if "gid" in f2_games else int(len(f2_games)),
            "status": "INCONCLUSIVE",
        },
        "calibration_all_rows": calib,
        "cells": eval_res["cells"],
        "veto_cells": eval_res["veto_cells"],
        "feature_tests": eval_res["feature_tests"],
        "model_baseline": eval_res["model_baseline"],
        "model_tests": eval_res["model_tests"],
        "financials": {
            "booster_stake_dollars": summ.get("stake_dollars"),
            "booster_profit_dollars": summ.get("profit_dollars"),
            "booster_roi_per_dollar": summ.get("fee_adjusted_taker_roi"),
        },
        "guardrails": {
            "translated_main_fair_rows_used": 0,
            "historical_price_source": "Odds API alternate_totals / alternate_spreads real sportsbook prices, two-way de-vigged within book/line",
            "sportsbook_fee": "no exchange fee for sportsbook payouts; Kalshi ceil fee applies only in F3",
            "et_slate_date_join": True,
            "nov28_29_excluded": True,
        },
    }
    (outdir / "fbq800_history_metrics.json").write_text(
        json.dumps(_jsonable(meta), indent=2) + "\n", encoding="utf-8")
    preds.to_csv(outdir / "fbq800_history_preds.csv", index=False)
    print(json.dumps({
        "stage": "history", "booster_rows": int(len(bp)),
        "games": int(bp["gid"].nunique()), "dates": int(bp["date"].nunique()),
        "cells": len(eval_res["cells"]), "veto_cells": len(eval_res["veto_cells"]),
        "feature_tests": len(eval_res["feature_tests"]),
        "model_tests": len(eval_res["model_tests"]),
        "p_model_nonnull": int(bp["p_model"].notna().sum()),
    }, sort_keys=True))


# ---------------------------------------------------------------------------
# F3 stage: quote shard scan + F3 book alt-ladder check (shard 0)
# ---------------------------------------------------------------------------
PLACEHOLDER = None


def _learn_code_map(df, gf):
    """Learn Kalshi team code -> team display from rows with a valid game_id."""
    gm = gf.drop_duplicates("game_id").set_index("game_id_str")
    votes = defaultdict(Counter)
    return votes, gm


def _code_score(code, abbr, disp, nm):
    c = re.sub("[^A-Z]", "", str(code).upper())
    a = re.sub("[^A-Z]", "", str(abbr).upper())
    if not c or not a:
        return 0.0
    s = 0.0
    if c == a:
        s = 3.0
    elif c.startswith(a) or a.startswith(c):
        s = 2.0
    elif c[:3] == a[:3]:
        s = 1.5
    initials = "".join(w[0] for w in re.findall("[A-Z]+", str(disp).upper()))
    if c == initials[:len(c)]:
        s = max(s, 2.0)
    if c in str(disp).upper().replace(" ", "")[:8]:
        s = max(s, 1.0)
    return s


def resolve_game_keys(keys_df, gf):
    """Map Kalshi game_key -> game_id/gf game_id_str using quote game_id or learned codes."""
    g = gf[gf["season"].eq(2027)].copy()
    g["game_id_str"] = g["game_id"].astype(str)
    g["key_pt"] = pd.to_datetime(g["pt_date"], errors="coerce").dt.strftime("%y%b%d").str.upper()
    g["key_et"] = pd.to_datetime(g["slate_date"], errors="coerce").dt.strftime("%y%b%d").str.upper()
    gm_ids = set(g["game_id_str"])
    out = pd.Series(index=keys_df.index, dtype=object)
    qg = keys_df["game_id"].fillna("").astype(str).str.replace(r"\.0$", "", regex=True)
    out[qg.isin(gm_ids)] = qg[qg.isin(gm_ids)]
    # learn codes from keys whose game_id is known
    votes = defaultdict(Counter)
    g_by_id = g.set_index("game_id_str")
    known = keys_df[qg.isin(gm_ids)].drop_duplicates("game_key")
    for r in known.itertuples():
        gid = str(r.game_id).replace(".0", "")
        if gid not in g_by_id.index:
            continue
        gg = g_by_id.loc[gid]
        if isinstance(gg, pd.DataFrame):
            gg = gg.iloc[0]
        tail = re.sub(r"^\d{2}[A-Z]{3}\d{2}", "", str(r.game_key).split("|")[-1])
        best = None
        for i in range(2, len(tail) - 1):
            a, b = tail[:i], tail[i:]
            s1 = (_code_score(a, gg["home_abbr"], gg["home_display"], gg["home_name"])
                  + _code_score(b, gg["away_abbr"], gg["away_display"], gg["away_name"]))
            s2 = (_code_score(a, gg["away_abbr"], gg["away_display"], gg["away_name"])
                  + _code_score(b, gg["home_abbr"], gg["home_display"], gg["home_name"]))
            s = max(s1, s2)
            if best is None or s > best[0]:
                best = (s, a, b, s1 >= s2)
        if best and best[0] >= 3.0:
            s, a, b, order = best
            if order:
                votes[a][str(gg["home_display"])] += 1
                votes[b][str(gg["away_display"])] += 1
            else:
                votes[a][str(gg["away_display"])] += 1
                votes[b][str(gg["home_display"])] += 1
    code_map = {k: v.most_common(1)[0][0] for k, v in votes.items()}
    date_to_games = defaultdict(list)
    for r in g.itertuples():
        date_to_games[(str(r.key_pt), str(r.home_display), str(r.away_display), str(r.game_id_str))].append(r)
        date_to_games[("ET", str(r.key_et), str(r.home_display), str(r.away_display))].append(r)
    # index games by date loosely
    g_by_date = defaultdict(list)
    for r in g.itertuples():
        for kd in {str(r.key_pt), str(r.key_et)}:
            g_by_date[kd].append(r)
    seq_dates = {}
    for kd, rows in g_by_date.items():
        seq_dates[kd] = list({(str(r.home_display), str(r.away_display), str(r.game_id_str), str(r.home_abbr), str(r.away_abbr), str(r.home_name), str(r.away_name)) for r in rows})

    from datetime import datetime, timedelta
    cache = {}
    pending = keys_df[~out.notna()]
    unresolved_keys = set()
    for idx, row in pending.iterrows():
        gk = str(row["game_key"])
        if gk in cache:
            val = cache[gk]
            if val is not None:
                out.loc[idx] = val
            else:
                unresolved_keys.add(gk)
            continue
        m = re.search(r"(\d{2}[A-Z]{3}\d{2})", gk)
        if not m:
            cache[gk] = None
            unresolved_keys.add(gk)
            continue
        kd = m.group(1)
        tail = re.sub(r"^\d{2}[A-Z]{3}\d{2}", "", gk.split("|")[-1])
        try:
            dt = datetime.strptime(kd, "%y%b%d").date()
        except Exception:
            cache[gk] = None
            unresolved_keys.add(gk)
            continue
        cand_dates = [dt.strftime("%y%b%d").upper(),
                      (dt - timedelta(days=1)).strftime("%y%b%d").upper(),
                      (dt + timedelta(days=1)).strftime("%y%b%d").upper()]
        found = None
        codes = []
        for i in range(2, len(tail) - 1):
            a, b = tail[:i], tail[i:]
            if a in code_map and b in code_map:
                codes.append((code_map[a], code_map[b]))
        if codes:
            for cd in cand_dates:
                for (t1, t2) in codes:
                    for rr in seq_dates.get(cd, []):
                        if {rr[0], rr[1]} == {t1, t2}:
                            found = rr[2]
                            break
                    if found:
                        break
                if found:
                    break
        if not found:
            best = None
            for cd in cand_dates:
                for rr in seq_dates.get(cd, []):
                    hd, ad, gid_s, ha, aa, hn, an = rr
                    for i in range(2, len(tail) - 1):
                        a, b = tail[:i], tail[i:]
                        s1 = _code_score(a, ha, hd, hn) + _code_score(b, aa, ad, an)
                        s2 = _code_score(a, aa, ad, an) + _code_score(b, ha, hd, hn)
                        s = max(s1, s2)
                        if best is None or s > best[0]:
                            best = (s, gid_s)
            if best and best[0] >= 4.0:
                found = best[1]
        cache[gk] = found
        if found:
            out.loc[idx] = found
        else:
            unresolved_keys.add(gk)
    return out, {"code_map_codes": len(code_map), "unresolved_keys": int(len(unresolved_keys))}


def f3_stage(limit_files=None):
    import duckdb
    root = _in_dir()
    outdir = _out_dir()
    shard = int(os.environ.get("AGENT37_SHARD_INDEX", "0"))
    shards = int(os.environ.get("AGENT37_SHARD_COUNT", "1"))

    gf, tb = build_team_features(root)
    cl = closing_consensus(root)
    model = fit_residual_model(gf, cl, [2024, 2025, 2026], tag="F3_frozen_prior_2023_24_to_2025_26")
    thresholds = compute_thresholds(gf, [2024, 2025, 2026])

    # ---------------- quote shard scan ----------------
    qfiles = sorted(root.rglob("*.parquet"))
    qfiles = [p for p in qfiles if p.name.startswith("snap_") or "quote_time_log" in p.as_posix()]
    qfiles = sorted(qfiles, key=lambda p: p.name)
    if limit_files:
        qfiles = qfiles[:limit_files]
    qmeta = {"shard": shard, "shards": shards, "quote_files": len(qfiles)}
    if qfiles:
        con = duckdb.connect()
        con.execute("set memory_limit='5000MB'")
        farr = "[" + ",".join("'" + p.as_posix().replace("'", "''") + "'" for p in qfiles) + "]"
        q = f"""
        with raw as (
          select ticker, side, series, line, game_key, game_id, game_start_utc,
                 game_date_pt, snapshot_id, snapshot_ts_utc, minutes_to_tip,
                 yes_bid, yes_ask, no_bid, no_ask, bid, ask, ask_valid,
                 main_line_rank, kalshi_title, yes_sub_title,
                 row_number() over (partition by ticker, side
                     order by abs(minutes_to_tip - 30), minutes_to_tip desc, snapshot_ts_utc) rn
          from read_parquet({farr}, union_by_name=true)
          where sport='NCAAB'
            and series in ('KXNCAAMBTOTAL','KXNCAAMBSPREAD')
            and pregame and ask_valid
            and minutes_to_tip between 5 and 240
            and ticker is not null
        ),
        mn as (
          select snapshot_id, game_key, series,
                 max(case when main_line_rank = 1 then line end) as main_line,
                 max(case when main_line_rank = 1 then ticker end) as main_ticker
          from read_parquet({farr}, union_by_name=true)
          where sport='NCAAB' and series in ('KXNCAAMBTOTAL','KXNCAAMBSPREAD')
            and pregame and main_line_rank = 1
          group by snapshot_id, game_key, series
        )
        select r.ticker, r.side, r.series, r.line, r.game_key, r.game_id,
               r.game_start_utc, r.game_date_pt, r.snapshot_id, r.minutes_to_tip,
               r.yes_bid, r.yes_ask, r.no_bid, r.no_ask, r.bid, r.ask,
               r.main_line_rank, r.kalshi_title, r.yes_sub_title,
               m.main_line, m.main_ticker
        from raw r
        left join mn m on r.snapshot_id = m.snapshot_id
                       and r.game_key = m.game_key
                       and r.series = m.series
        where r.rn = 1
        """
        sel = con.execute(q).df()
        con.close()
    else:
        sel = pd.DataFrame()
    qmeta["selected_rows"] = int(len(sel))
    if len(sel):
        sel = sel[pd.to_numeric(sel["ask"], errors="coerce").between(BAND_LO, BAND_HI)].copy()
        sel["spread_width"] = pd.to_numeric(sel["ask"]) - pd.to_numeric(sel["bid"])
        sel = sel[sel["spread_width"] <= SPREAD_CAP + 1e-9].copy()
        # settle from results.jsonl
        res = {}
        rpath = _one(root, "results.jsonl")
        with open(rpath, "r", encoding="utf-8") as fh:
            for line in fh:
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                t = str(o.get("ticker", ""))
                if t.startswith("KXNCAAMB"):
                    res[t] = str(o.get("result", "")).lower()
        sel["result"] = sel["ticker"].map(res)
        sel = sel[sel["result"].isin(["yes", "no"])].copy()
        sel["hit"] = (((sel["side"].eq("yes")) & (sel["result"].eq("yes")))
                      | ((sel["side"].eq("no")) & (sel["result"].eq("no")))).astype(int)
        # ET date from game_start_utc
        gsu = pd.to_datetime(sel["game_start_utc"], utc=True, errors="coerce")
        sel["date"] = gsu.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
        sel["date"] = sel["date"].fillna(sel["game_date_pt"].astype(str))
        # resolve game ids
        gids, rmeta = resolve_game_keys(sel, gf)
        sel["gid_str"] = gids
        gf_idx = gf.copy()
        gf_idx["game_id_str"] = gf_idx["game_id"].astype(str)
        gf_idx = gf_idx.drop_duplicates("game_id_str").set_index("game_id_str")
        feat_cols = FEATS + ["pred_total_local", "proj_margin_abs", "slate_date"]
        matched_f = sel["gid_str"].isin(set(gf_idx.index))
        for c in FEATS + ["pred_total_local"]:
            sel[c] = sel["gid_str"].map(gf_idx[c]) if c in gf_idx.columns else np.nan
        sel["gid"] = sel["gid_str"].fillna("key:" + sel["game_key"].astype(str))
        # market family / main lines / rung distance / cushion
        sel["market_family"] = np.where(sel["series"].eq("KXNCAAMBTOTAL"), "total", "spread")
        sel["ask"] = pd.to_numeric(sel["ask"], errors="coerce")
        sel["bid"] = pd.to_numeric(sel["bid"], errors="coerce")
        sel["fee"] = _fee(sel["ask"].to_numpy(float))
        sel["cost"] = sel["ask"] + sel["fee"]
        yes_mid = (pd.to_numeric(sel["yes_bid"], errors="coerce")
                   + pd.to_numeric(sel["yes_ask"], errors="coerce")) / 2.0
        sel["kalshi_mid"] = np.where(sel["side"].eq("yes"), yes_mid, 1.0 - yes_mid)
        sel["p_market"] = sel["kalshi_mid"]
        sel["p_b1"] = sel["kalshi_mid"]
        sel["line"] = pd.to_numeric(sel["line"], errors="coerce")
        sel["main_total"] = np.nan
        sel["cushion"] = np.nan
        sel["rung_dist"] = np.nan
        sel["side_norm"] = np.where(sel["market_family"].eq("total"),
                                    np.where(sel["side"].eq("yes"), "Over", "Under"), "cushion")
        # totals
        tm = sel["market_family"].eq("total") & sel["main_line"].notna()
        sel.loc[tm, "main_total"] = pd.to_numeric(sel.loc[tm, "main_line"], errors="coerce")
        sel.loc[tm, "rung_dist"] = (sel.loc[tm, "line"] - sel.loc[tm, "main_total"]).abs()
        # spreads
        sm = sel["market_family"].eq("spread") & sel["main_line"].notna()
        def _team_code(t):
            last = str(t).rsplit("-", 1)[-1]
            return re.sub(r"\d+$", "", last)
        codes = sel["ticker"].map(_team_code)
        main_codes = sel.loc[sm, "main_ticker"].map(_team_code)
        # two team codes per (snapshot_id, game_key) in the spread series
        tmp_codes = pd.DataFrame({
            "snap": sel.loc[sm, "snapshot_id"].to_numpy(),
            "gk": sel.loc[sm, "game_key"].to_numpy(),
            "code": codes.loc[sm].to_numpy(),
        }).drop_duplicates()
        pair_map = {}
        for (snap, gk), q in tmp_codes.groupby(["snap", "gk"], sort=False):
            u = sorted(set(q["code"].astype(str)))
            if len(u) >= 2:
                pair_map[(snap, gk)] = (u[0], u[1])
        M = pd.to_numeric(sel.loc[sm, "main_line"], errors="coerce").abs().to_numpy(float)
        L = pd.to_numeric(sel.loc[sm, "line"], errors="coerce").abs().to_numpy(float)
        is_fav = (codes.loc[sm] == main_codes).to_numpy(bool)
        side_no = sel.loc[sm, "side"].eq("no").to_numpy(bool)
        opp = []
        for snap, gk, c in zip(sel.loc[sm, "snapshot_id"], sel.loc[sm, "game_key"], codes.loc[sm]):
            pr = pair_map.get((snap, gk))
            if pr is None:
                opp.append(None)
            else:
                opp.append(pr[1] if str(c) == pr[0] else pr[0])
        opp_codes = pd.Series(opp, index=sel.index[sm])
        covered_is_fav = np.where(side_no, opp_codes.eq(main_codes).fillna(False).to_numpy(bool), is_fav)
        # side yes on team T, line X = T wins by over X (handicap -X);
        # side no on T, line X = opponent +X covers (handicap +X).
        alt_hcp = np.where(side_no, L, -L)
        main_hcp = np.where(covered_is_fav, -M, M)
        cushion = alt_hcp - main_hcp
        sel.loc[sm, "cushion"] = cushion
        sel.loc[sm, "rung_dist"] = np.abs(cushion)
        sel["profit"] = sel["hit"].astype(float) - sel["cost"]
        sel["roi"] = sel["profit"] / sel["cost"]
        # model predictions (frozen prior fit)
        sel["p_model"] = predict_panel(sel, model)
        sel["price_source"] = "real_kalshi_ask"
        sel["fold"] = "F3"
        sel["market"] = sel["market_family"]
        sel["line_display"] = sel["line"].map(lambda x: f"{x:.1f}")
        sel["side_name"] = sel["side"].astype(str)
        keep_cols = ["ticker", "side", "series", "market_family", "line", "game_key", "gid",
                     "date", "minutes_to_tip", "snapshot_id", "ask", "bid", "fee", "cost",
                     "kalshi_mid", "p_market", "p_b1", "p_model", "hit", "roi", "profit",
                     "rung_dist", "main_line", "main_total", "cushion", "main_line_rank",
                     "price_source", "fold", "market", "line_display", "side_name"]
        keep_cols += FEATS + ["pred_total_local"]
        cand = sel.reindex(columns=keep_cols)
        cand.to_csv(outdir / f"fbq800_f3_kalshi_candidates_shard{shard}.csv", index=False)
        qmeta.update({
            "quote_band_rows": int(len(cand)),
            "quote_band_games": int(cand["gid"].replace("", np.nan).nunique()),
            "quote_band_dates": int(cand["date"].nunique()),
            "date_min": str(cand["date"].min()) if len(cand) else None,
            "date_max": str(cand["date"].max()) if len(cand) else None,
            "results_matched_rows": int(len(cand)),
            "gid_resolved_rows": int(matched_f.sum()),
            "gid_unresolved_rows": int((~matched_f).sum()),
            "p_model_nonnull": int(cand["p_model"].notna().sum()),
            **rmeta,
        })
    # ---------------- F3 book alt-ladder secondary check (shard 0 only) ----------------
    if shard == 0:
        close_files = _odds_files(root, "close")
        if close_files:
            book_panel, book_cov = build_book_alt_panel(
                root, "close", gf, season=2027, date_min="2026-12-15", date_max="2026-12-24")
            book_panel = add_book_model_predictions(book_panel, model)
            book_calib = calibration_table(book_panel)
            book_bp = book_panel[(book_panel["ask"] >= BAND_LO)
                                 & (book_panel["ask"] <= BAND_HI)].copy()
            book_bp["pb"] = price_band_labels(book_bp["ask"])
            book_bp["rk"] = rung_bucket_labels(book_bp)
            book_bp = book_bp[book_bp["pb"].notna()].copy()
            book_bp["fold"] = "F3_book"
            book_bp["market"] = book_bp["market_family"]
            book_bp["side"] = book_bp["side_name"]
            keep = ["market_family", "line", "main_line", "main_total", "cushion",
                    "rung_dist", "ask", "fee", "cost", "p_market", "p_b1", "p_model",
                    "hit", "roi", "profit", "gid", "date", "line_display", "side_name",
                    "price_source", "fold", "market", "side"]
            keep += FEATS + ["pred_total_local"]
            book_bp = book_bp.reindex(columns=keep)
            book_bp.to_csv(outdir / "fbq800_f3_book_candidates_shard0.csv", index=False)
            (outdir / "fbq800_f3_book_meta.json").write_text(json.dumps(_jsonable({
                "coverage": book_cov,
                "booster_rows": int(len(book_bp)),
                "booster_games": int(book_bp["gid"].nunique()),
                "booster_dates": int(book_bp["date"].nunique()),
                "calibration_all_rows": book_calib,
                "model": model,
                "thresholds": thresholds,
                "feature_nonnull": {f: int(book_bp[f].notna().sum()) for f in FEATS},
                "p_model_nonnull": int(book_bp["p_model"].notna().sum()),
            }), indent=2) + "\n", encoding="utf-8")
        else:
            (outdir / "fbq800_f3_book_meta.json").write_text(json.dumps({
                "error": "no close parquet files uploaded"}))
    (outdir / f"fbq800_f3_shard{shard}_metrics.json").write_text(
        json.dumps(_jsonable({
            "study": STUDY, "stage": "f3", "shard": shard, "shards": shards,
            "quote": qmeta, "model": model, "thresholds": thresholds,
        }), indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"stage": "f3", "shard": shard, "shards": shards,
                      "quote_files": len(qfiles),
                      "candidate_rows": int(len(sel)) if len(sel) else 0}, sort_keys=True))


# ---------------------------------------------------------------------------
# Manifest builder
# ---------------------------------------------------------------------------
def make_manifest(manifest_path):
    repo = Path("/workspace/master-betting")
    base = Path(manifest_path).resolve()
    qdir = repo / "research/model_continuous/quote_time_log/log"
    files = sorted(qdir.glob("snap_*.parquet"))
    if not files:
        raise SystemExit("quote_time_log parquet files not found")
    # greedy 3-bin balance by size (under 100 MB cap per job)
    groups = [[], [], []]
    totals = [0, 0, 0]
    for p in sorted(files, key=lambda x: x.stat().st_size, reverse=True):
        ix = int(np.argmin(totals))
        groups[ix].append(p)
        totals[ix] += p.stat().st_size
    common_hist = [
        "../../data/odds_api_historical/event_odds/sport=ncaab/kind=close_alts",
        "../../data/cbb/team_box_2023.parquet",
        "../../data/cbb/team_box_2024.parquet",
        "../../data/cbb/team_box_2025.parquet",
        "../../data/cbb/team_box_2026.parquet",
        "../../data/cbb/team_box_2027.parquet",
        "../../data/cbb/games.parquet",
        "../../data/cbb/closing_lines.parquet",
        "../freebuff_runs/fs_ncaab_features.parquet",
    ]
    common_f3 = [
        "../../data/cbb/team_box_2023.parquet",
        "../../data/cbb/team_box_2024.parquet",
        "../../data/cbb/team_box_2025.parquet",
        "../../data/cbb/team_box_2026.parquet",
        "../../data/cbb/team_box_2027.parquet",
        "../../data/cbb/games.parquet",
        "../../data/cbb/closing_lines.parquet",
        "../../data/odds_api_historical/event_odds/sport=ncaab/kind=close",
        "../forward_tracker/results.jsonl",
    ]
    script = Path(__file__).name
    jobs = [{
        "name": "fbq800_history",
        "script": script,
        "args": ["--stage", "history"],
        "inputs": common_hist,
    }]
    for ix, group in enumerate(groups):
        inputs = [Path(os.path.relpath(p, base.parent)).as_posix() for p in group]
        inputs += common_f3
        jobs.append({
            "name": f"fbq800_f3_shard_{ix}",
            "script": script,
            "args": ["--stage", "f3"],
            "inputs": inputs,
        })
    base.parent.mkdir(parents=True, exist_ok=True)
    base.write_text(json.dumps({"jobs": jobs}, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "manifest": str(base),
        "quote_files_per_shard": [len(g) for g in groups],
        "quote_mb_per_shard": [round(t / 1024 / 1024, 2) for t in totals],
    }, sort_keys=True))


# ---------------------------------------------------------------------------
# Collect stage
# ---------------------------------------------------------------------------
def _fmt(x, nd=4):
    if x is None:
        return "NA"
    try:
        v = float(x)
        return "NA" if not math.isfinite(v) else f"{v:.{nd}f}"
    except Exception:
        return str(x)


def _fmt_ci(ci):
    if not ci or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{float(ci[0]):+.4f},{float(ci[1]):+.4f}]"


def _find_output(root, name):
    hits = list(Path(root).rglob(name))
    return hits[0] if hits else None


def collect_stage(history_dir, f3_dir):
    runs = Path("/workspace/master-betting/research/freebuff_runs")
    hist = Path(history_dir)
    f3root = Path(f3_dir)
    hm_path = _find_output(hist, "fbq800_history_metrics.json")
    if hm_path is None:
        raise SystemExit(f"missing history metrics under {hist}")
    hm = json.loads(hm_path.read_text(encoding="utf-8"))

    # merge F3 shard candidate files
    shard_files = sorted(f3root.rglob("fbq800_f3_kalshi_candidates_shard*.csv"))
    shard_metrics = [json.loads(p.read_text()) for p in sorted(f3root.rglob("fbq800_f3_shard*_metrics.json"))]
    kalshi_parts = []
    for p in shard_files:
        try:
            d = pd.read_csv(p)
            if len(d):
                kalshi_parts.append(d)
        except Exception:
            pass
    kalshi = pd.concat(kalshi_parts, ignore_index=True) if kalshi_parts else pd.DataFrame()
    if len(kalshi):
        kalshi["abs_mtt"] = (pd.to_numeric(kalshi["minutes_to_tip"], errors="coerce") - 30).abs()
        kalshi = kalshi.sort_values(["ticker", "side", "abs_mtt"]).drop_duplicates(
            ["ticker", "side"], keep="first").drop(columns=["abs_mtt"])
    book_path = _find_output(f3root, "fbq800_f3_book_candidates_shard0.csv")
    book = pd.read_csv(book_path) if book_path is not None and book_path.stat().st_size > 5 else pd.DataFrame()
    book_meta_path = _find_output(f3root, "fbq800_f3_book_meta.json")
    book_meta = json.loads(book_meta_path.read_text()) if book_meta_path is not None else {}

    # pick thresholds/model from f3 shard metrics (identical across shards)
    f3_thresholds = None
    f3_model = None
    for sm in shard_metrics:
        if sm.get("thresholds"):
            f3_thresholds = sm["thresholds"]
            f3_model = sm.get("model")
            break
    if f3_thresholds is None and book_meta:
        f3_thresholds = book_meta.get("thresholds")
        f3_model = book_meta.get("model")

    # Evaluate F3 Kalshi
    kalshi_eval = {"cells": [], "veto_cells": [], "feature_tests": [],
                   "model_baseline": [], "model_tests": []}
    kalshi_cov = {
        "rows": int(len(kalshi)), "games": int(kalshi["gid"].replace("", np.nan).nunique()) if len(kalshi) else 0,
        "et_dates": int(kalshi["date"].nunique()) if len(kalshi) else 0,
        "date_min": str(kalshi["date"].min()) if len(kalshi) else None,
        "date_max": str(kalshi["date"].max()) if len(kalshi) else None,
        "shard_metrics": [sm.get("quote") for sm in shard_metrics],
        "model": f3_model,
    }
    if len(kalshi) and f3_thresholds:
        kalshi["p_b1"] = kalshi["p_market"]
        kalshi["market_family"] = kalshi["market_family"].astype(str)
        kalshi["date"] = kalshi["date"].astype(str)
        kalshi_eval = eval_booster(kalshi, f3_thresholds, "F3", "real_kalshi_ask", "kalshi")
    kalshi_summary = _metrics(kalshi, "F3_kalshi:all_booster", "kalshi") if len(kalshi) else {}
    if len(kalshi):
        kalshi["pb"] = price_band_labels(kalshi["ask"])
        kalshi["rk"] = rung_bucket_labels(kalshi)
        kalshi_rung_price = []
        for (fam, rk, pb), q in kalshi.groupby(["market_family", "rk", "pb"], observed=True, sort=True):
            kalshi_rung_price.append({
                "market_family": str(fam), "rung_bucket": str(rk), "price_band": str(pb),
                "n": int(len(q)), "games": int(q["gid"].replace("", np.nan).nunique()),
                "et_dates": int(q["date"].nunique()),
                "hit_rate": float(q["hit"].mean()), "mean_ask": float(q["ask"].mean()),
                "mean_kalshi_mid": float(q["kalshi_mid"].mean()),
                "hit_minus_ask": float(q["hit"].mean() - q["ask"].mean()),
                "fee_adjusted_taker_roi": float(q["roi"].mean()),
                "loss_share": float(1.0 - q["hit"].mean()),
            })
    else:
        kalshi_rung_price = []

    # Evaluate F3 book secondary
    book_eval = {"cells": [], "veto_cells": [], "feature_tests": [],
                 "model_baseline": [], "model_tests": []}
    book_roi = []
    if len(book) and f3_thresholds:
        book["p_b1"] = book["p_market"]
        book["market_family"] = book["market_family"].astype(str)
        book["date"] = book["date"].astype(str)
        book_eval = eval_booster(book, f3_thresholds, "F3_book",
                                 "real_vig_book_alt_ladder_best_available", "sportsbook")
        book_calib = calibration_table(book)
    else:
        book_calib = []
    book_summary = _metrics(book, "F3_book:all_booster", "sportsbook") if len(book) else {}
    book_cov = {
        "rows": int(len(book)),
        "games": int(book["gid"].nunique()) if len(book) else 0,
        "et_dates": int(book["date"].nunique()) if len(book) else 0,
        "date_min": str(book["date"].min()) if len(book) else None,
        "date_max": str(book["date"].max()) if len(book) else None,
    }

    # ---------- combine tests & global BH/Holm ----------
    all_tests = []
    for r in hm.get("veto_cells", []):
        all_tests.append({
            "family": "veto_cell_hit", "fold": "F1", "cell": r.get("cell"),
            "veto": r.get("veto"), "p_raw": r.get("p_raw_hit_kept_vs_vetoed"),
            "n": r.get("n"), "roi": r.get("fee_adjusted_taker_roi"),
            "roi_ci_game": r.get("roi_ci_game"), "loss_share": r.get("loss_share"),
            "hit_rate": r.get("hit_rate"),
        })
    for r in hm.get("feature_tests", []):
        all_tests.append({"family": "feature_hit", "fold": "F1",
                          "feature": r.get("feature"), "test": r.get("test"),
                          "p_raw": r.get("p_raw"), "delta": r.get("delta_hit_high_minus_low")})
    for r in hm.get("model_tests", []):
        all_tests.append({"family": "model_baseline", "fold": "F1",
                          "label": r.get("label"), "test": r.get("test"),
                          "p_raw": r.get("p_raw"), "dBrier": r.get("dBrier_model_minus_baseline")})
    for r in kalshi_eval.get("veto_cells", []):
        all_tests.append({
            "family": "veto_cell_hit", "fold": "F3", "cell": r.get("cell"),
            "veto": r.get("veto"), "p_raw": r.get("p_raw_hit_kept_vs_vetoed"),
            "n": r.get("n"), "roi": r.get("fee_adjusted_taker_roi"),
            "roi_ci_game": r.get("roi_ci_game"), "loss_share": r.get("loss_share"),
            "hit_rate": r.get("hit_rate"),
        })
    for r in kalshi_eval.get("feature_tests", []):
        all_tests.append({"family": "feature_hit", "fold": "F3",
                          "feature": r.get("feature"), "test": r.get("test"),
                          "p_raw": r.get("p_raw"), "delta": r.get("delta_hit_high_minus_low")})
    for r in kalshi_eval.get("model_tests", []):
        all_tests.append({"family": "model_baseline", "fold": "F3",
                          "label": r.get("label"), "test": r.get("test"),
                          "p_raw": r.get("p_raw"), "dBrier": r.get("dBrier_model_minus_baseline")})
    for r in book_eval.get("veto_cells", []):
        all_tests.append({
            "family": "veto_cell_hit", "fold": "F3_book", "cell": r.get("cell"),
            "veto": r.get("veto"), "p_raw": r.get("p_raw_hit_kept_vs_vetoed"),
            "n": r.get("n"), "roi": r.get("fee_adjusted_taker_roi"),
            "roi_ci_game": r.get("roi_ci_game"), "loss_share": r.get("loss_share"),
            "hit_rate": r.get("hit_rate"),
        })
    for r in book_eval.get("feature_tests", []):
        all_tests.append({"family": "feature_hit", "fold": "F3_book",
                          "feature": r.get("feature"), "test": r.get("test"),
                          "p_raw": r.get("p_raw"), "delta": r.get("delta_hit_high_minus_low")})
    for r in book_eval.get("model_tests", []):
        all_tests.append({"family": "model_baseline", "fold": "F3_book",
                          "label": r.get("label"), "test": r.get("test"),
                          "p_raw": r.get("p_raw"), "dBrier": r.get("dBrier_model_minus_baseline")})
    # ROI tests for every reported veto kept-cell (all folds)
    roi_tests = []
    for fold, ev in [("F1", hm), ("F3", kalshi_eval), ("F3_book", book_eval)]:
        for r in ev.get("veto_cells", []):
            if r.get("n", 0) >= 50:
                roi_tests.append({
                    "family": "roi", "fold": fold, "cell": r.get("cell"),
                    "veto": r.get("veto"), "n": r.get("n"),
                    "roi": r.get("fee_adjusted_taker_roi"),
                    "roi_ci_game": r.get("roi_ci_game"),
                    "roi_ci_date": r.get("roi_ci_date"),
                    "p_raw": r.get("p_raw_roi_game"),
                })
    all_tests.extend(roi_tests)
    _bh_holm(all_tests)
    n_sig_bh = sum(1 for r in all_tests if r.get("q_bh") is not None and r["q_bh"] <= 0.05)
    n_sig_holm = sum(1 for r in all_tests if r.get("p_holm") is not None and r["p_holm"] <= 0.05)

    # ---------- gate checks ----------
    def best_roi_row(ev):
        rows = [r for r in ev.get("veto_cells", []) if r.get("n", 0) >= 50
                and r.get("fee_adjusted_taker_roi") is not None]
        if not rows:
            return None
        return max(rows, key=lambda r: r["fee_adjusted_taker_roi"])
    best = {f: best_roi_row(ev) for f, ev in
            [("F1", hm), ("F3", kalshi_eval), ("F3_book", book_eval)]}
    roi_q = {}
    for r in all_tests:
        if r.get("family") == "roi":
            roi_q[(r.get("fold"), r.get("cell"), r.get("veto"))] = r.get("q_bh")
    for f, v in best.items():
        if v is not None:
            v["roi_q_bh"] = roi_q.get((f, v.get("cell"), v.get("veto")))
    roi_ci_pass_raw = False
    roi_pass = False
    for f, r in best.items():
        if not r:
            continue
        ci = r.get("roi_ci_game") or [None, None]
        pos = (r.get("fee_adjusted_taker_roi") or -1) > 0 and ci[0] is not None and ci[0] > 0
        if pos:
            roi_ci_pass_raw = True
            q = r.get("roi_q_bh")
            if q is not None and q <= 0.05:
                roi_pass = True
    # dual baseline: model must beat B1_market_close (F1 real-vig alt fair) AND
    # Kalshi mid (F3) on Brier with game-clustered CI upper < 0.
    def _model_beats(ev):
        for r in ev.get("model_baseline", []):
            ci = r.get("dBrier_ci_game") or [None, None]
            if r.get("dBrier_model_minus_baseline", 1) < 0 and ci[1] is not None and ci[1] < 0:
                return True
        return False
    model_beat_b1 = _model_beats(hm)
    model_beat_kalshi = _model_beats(kalshi_eval)
    model_beat = bool(model_beat_b1 and model_beat_kalshi)
    f2_status = hm.get("F2", {}).get("status", "INCONCLUSIVE")
    f2_alt = hm.get("F2", {}).get("alt_ladder_available", False)
    f3_kalshi_dates = kalshi_cov.get("et_dates", 0)
    f3_book_dates = book_cov.get("et_dates", 0)
    f1_dates = hm.get("F1", {}).get("panel_booster_dates", 0)
    coverage_ok = bool(f2_alt and f3_kalshi_dates >= 15)
    edge = bool(coverage_ok and roi_pass and model_beat and n_sig_bh > 0 and n_sig_holm > 0)
    deployable_fix = bool(coverage_ok and model_beat and n_sig_bh > 0)
    if edge:
        verdict = "EDGE"
    elif deployable_fix:
        verdict = "DEPLOYABLE FIX"
    elif not coverage_ok:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"
    if not f2_alt or f3_kalshi_dates < 15:
        verdict = "INCONCLUSIVE"

    metrics = {
        "study": STUDY,
        "title": "FBQ-800 EE all-sport boosters T1: NCAAB extreme alt-total and alt-spread boosters with local tempo, efficiency, foul-rate and overtime-risk blowup vetoes",
        "verdict": verdict,
        "edge": False if verdict != "EDGE" else True,
        "deployable_fix": False if verdict != "DEPLOYABLE FIX" else True,
        "counterargument_first": "NCAAB closing lines are efficient; FBQ-484 and FBQ-577 found no edge from overtime-mixture and endgame-foul models. Extreme alt-ladder asks carry 5-9pp of sportsbook vig (and Kalshi fees/spread), so a surviving booster needs hit rate above the quoted ask. KenPom and other paid-feed snapshots are single 2026-12-26 captures and are never used on pre-capture games.",
        "candidate_scope": {
            "price_band": [BAND_LO, BAND_HI], "spread_cap": SPREAD_CAP,
            "historical_main_line_source": "per-event/per-team de-vigged alternate ladder (line closest to 0.50)",
            "f3_kalshi_main_line_source": "quote_time_log main_line_rank == 1 at selected snapshot",
            "feature_windows": "strictly prior local team-box rolling stats with prior-season shrinkage (k=4)",
            "excluded_dates": "Nov 28-29",
            "new_candidate_variables": NEW_FEATURES,
        },
        "data_coverage": {
            "F1": {**(hm.get("F1", {}).get("coverage") or {}),
                   "booster_rows": hm.get("F1", {}).get("panel_booster_rows"),
                   "booster_games": hm.get("F1", {}).get("panel_booster_games"),
                   "booster_dates": f1_dates},
            "F2": hm.get("F2", {"status": "INCONCLUSIVE"}),
            "F3_kalshi": {**kalshi_cov, "global_gate_dates_required": 15,
                          "global_gate_pass": f3_kalshi_dates >= 15},
            "F3_book_secondary": {**book_cov, "dates_required_for_primary_gate": 15,
                                  "dates_pass": f3_book_dates >= 15},
        },
        "fixed_split_coverage": {
            "F1": {"train_seasons": ["2023-24"], "test_season": "2024-25",
                   "status": "AVAILABLE_PARTIAL", "test_date_min": "2024-11-04",
                   "test_date_max": "2024-12-28",
                   "note": "Odds API close_alts covers only Nov 4-Dec 28 2024 of the 2024-25 season."},
            "F2": {"train_seasons": ["2023-24", "2024-25"], "test_season": "2025-26",
                   "status": "INCONCLUSIVE",
                   "reason": "No 2025-26 alternate-ladder market prices in any local source; fs_parlay_legs NCAAB has only main lines."},
            "F3": {"train_seasons": ["2023-24", "2024-25", "2025-26"],
                   "test_season": "2026-27 YTD Dec 2026", "status": "AVAILABLE_FROZEN",
                   "kalshi_et_dates": f3_kalshi_dates, "book_et_dates": f3_book_dates},
        },
        "calibration_tables": {
            "F1_real_vig_book_alt_all_rows": hm.get("calibration_all_rows", []),
            "F3_book_secondary_all_rows": book_calib,
        },
        "F1": {
            "booster_summary": hm.get("F1", {}).get("booster_summary"),
            "rung_price_table": hm.get("F1", {}).get("rung_price_table", []),
            "cells": hm.get("cells", []),
            "veto_cells": hm.get("veto_cells", []),
            "feature_tests": hm.get("feature_tests", []),
            "model_baseline": hm.get("model_baseline", []),
            "thresholds": hm.get("F1", {}).get("thresholds"),
            "model": hm.get("F1", {}).get("model"),
            "financials": hm.get("financials"),
        },
        "F3": {
            "kalshi_coverage": kalshi_cov,
            "kalshi_booster_summary": kalshi_summary,
            "kalshi_rung_price_table": kalshi_rung_price,
            "kalshi_cells": kalshi_eval.get("cells", []),
            "kalshi_veto_cells": kalshi_eval.get("veto_cells", []),
            "kalshi_feature_tests": kalshi_eval.get("feature_tests", []),
            "kalshi_model_baseline": kalshi_eval.get("model_baseline", []),
            "book_coverage": book_cov,
            "book_booster_summary": book_summary,
            "book_cells": book_eval.get("cells", []),
            "book_veto_cells": book_eval.get("veto_cells", []),
            "book_feature_tests": book_eval.get("feature_tests", []),
            "book_model_baseline": book_eval.get("model_baseline", []),
            "thresholds": f3_thresholds,
            "model": f3_model,
            "financials": {
                "kalshi_stake_dollars": kalshi_summary.get("stake_dollars") if kalshi_summary else None,
                "kalshi_profit_dollars": kalshi_summary.get("profit_dollars") if kalshi_summary else None,
                "book_stake_dollars": book_summary.get("stake_dollars") if book_summary else None,
                "book_profit_dollars": book_summary.get("profit_dollars") if book_summary else None,
            },
        },
        "multiplicity": {
            "n_tests": len(all_tests),
            "bh_significant_q_le_0_05": n_sig_bh,
            "holm_significant_p_le_0_05": n_sig_holm,
            "tests": all_tests,
        },
        "gate_checks": {
            "coverage_gate_pass": coverage_ok,
            "F2_alt_ladder_available": f2_alt,
            "F3_kalshi_dates": f3_kalshi_dates,
            "F3_kalshi_dates_pass": f3_kalshi_dates >= 15,
            "F1_booster_dates": f1_dates,
            "roi_positive_ci_pass": roi_pass,
            "roi_positive_ci_raw_pass": roi_ci_pass_raw,
            "roi_positive_ci_and_bh_q_le_005_pass": roi_pass,
            "model_beats_baseline_brier_ci_pass": model_beat,
            "model_beats_B1_F1_brier_ci_pass": model_beat_b1,
            "model_beats_Kalshi_mid_F3_brier_ci_pass": model_beat_kalshi,
            "bh_significant_count": n_sig_bh,
            "holm_significant_count": n_sig_holm,
            "best_veto_cell_by_fold": {k: ({"cell": v.get("cell"), "veto": v.get("veto"),
                                            "n": v.get("n"), "hit_rate": v.get("hit_rate"),
                                            "mean_ask": v.get("mean_ask"),
                                            "roi": v.get("fee_adjusted_taker_roi"),
                                            "roi_ci_game": v.get("roi_ci_game"),
                                            "roi_q_bh": v.get("roi_q_bh"),
                                            "loss_share": v.get("loss_share")} if v else None)
                                       for k, v in best.items()},
        },
        "guardrails": {
            "translated_main_fair_rows_used": 0,
            "kalshi_fee_formula": "ceil(7*p*(1-p))/100",
            "maker_roi_claim": False,
            "maker_simulation": "not run; no maker-priced ROI/EDGE claim",
            "sqlite_opened": False,
            "et_slate_date_join": "UTC timestamps converted to America/New_York ET game dates before all joins",
            "paid_feeds_used": False,
            "paid_feed_lookahead_ban": "KenPom/CTG/BI/EH/PFF Dec-26 snapshots not used",
            "nov28_29_excluded": True,
            "bets_or_apis_called": False,
            "live_files_modified": False,
        },
        "artifacts": {
            "report": "research/freebuff_runs/fbq800_ee_t1_ncaab_extreme_alt_total_spread_tempo_foul_veto.md",
            "metrics": "research/freebuff_runs/fbq800_ee_t1_ncaab_extreme_alt_total_spread_tempo_foul_veto.json",
            "script": "research/freebuff_runs/fbq800_ee_t1_ncaab_extreme_alt_total_spread_tempo_foul_veto.py",
            "raw_preds_hygiene": "preds CSV written then deleted because verdict is not EDGE/DEPLOYABLE FIX",
        },
    }

    # ---------- build report ----------
    L = []
    L.append("# FBQ-800 — NCAAB Extreme Alternate Totals & Spreads: Tempo / Efficiency / Foul / OT-Risk Vetoes")
    L.append("")
    L.append("## Strongest counterargument first")
    L.append("NCAAB closing lines are efficient, and the parent studies FBQ-484 and FBQ-577 already found no edge from overtime-mixture and endgame-foul models. Extreme alternate-ladder asks carry large sportsbook vig (about 7-9 cents at 85-98c), and Kalshi takers pay a fee and a bid-ask spread. Any booster must beat the quoted ask after costs; the default expectation is NO EDGE. Paid-feed snapshots (KenPom, Cleaning the Glass, Basketball Index) are single 2026-12-26 captures and were not used on any pre-capture game.")
    L.append("")
    L.append(f"**Verdict: {verdict}.** The fixed multi-season split requires F1, F2 and F3 coverage. F2 (2025-26) has no alternate-ladder real prices in any local source, and the F1 alternate-ladder history covers only Nov 4-Dec 28 2024, so the full fixed-split coverage gate fails and the verdict is INCONCLUSIVE. The available F1 and F3 panels were fully evaluated under the dual-baseline, clustered-CI and BH/Holm rules; gate outcomes are listed below (ROI positive-CI+CI+q<=0.05 pass={roi_pass}, dual-baseline model pass={model_beat} [B1 F1={model_beat_b1}, Kalshi mid F3={model_beat_kalshi}], BH-significant={n_sig_bh}, Holm-significant={n_sig_holm}).")
    L.append("")
    L.append("## Data and method")
    L.append("- F1 history: Odds API `close_alts` `alternate_totals`/`alternate_spreads` (Nov 4-Dec 28 2024, 2024-25 season). American odds are converted to implied probability and de-vigged within bookmaker/market/line (or paired team lines). The event is mapped to a game by ET `slate_date` (UTC converted to America/New_York) plus unordered team pair; Nov 28-29 are excluded from fitting and scoring.")
    L.append("- F3 (Dec 2026): Kalshi `KXNCAAMBTOTAL` and `KXNCAAMBSPREAD` quotes from `quote_time_log` (pregame, `ask_valid`, nearest snapshot to 30 minutes before tip within 5-240 minutes), joined by ticker to settled `results.jsonl`. Real-vig book alt ladders (`kind=close`, Dec 15-24 2026) are a zero-refit secondary check. Side bid-ask width must be <= 0.06 and side ask 0.85-0.98.")
    L.append("- Main lines: historical/alt-ladder main line is the line whose median de-vigged probability is closest to 0.50. Kalshi main line is the `main_line_rank == 1` line at the selected snapshot. Rung distance is |line - main line| for totals and cushion distance from the main spread for spreads.")
    L.append("- Strictly prior features come from local `data/cbb/team_box_*.parquet` (2022-23 through 2026-27) and `games.parquet`: score-adjusted pace, offensive/defensive points per possession, net-efficiency volatility, fouls per 100 possessions, FTA rate, 3PA/FGA shot diet, prior close-game share (margin <= 8), tempo volatility, rest/back-to-back, and projected margin/OT risk. Each is a rolling prior-game average with prior-season shrinkage (k=4). Same-game box/PBP stats are never used.")
    L.append("- Model: heteroscedastic Gaussian survival model around the decision-time main line, fitted on training-season main-line residuals (`total - close_total`, `home_margin + close_home_spread`). The mean total and both scales depend on standardized prior features. F1 trains on 2023-24 only; F3 uses a frozen fit on 2023-24 through 2025-26 (zero refit on 2026-27).")
    L.append("- Vetoes: thresholds are training-season quantiles (q75 or q25; back-to-back = 1). Each cell is evaluated unvetoed, with the veto kept, with the vetoed-out group, and against a price-matched placebo drawn from the same cell with the same 1-cent ask-bin distribution (150 draws). p-values use game-clustered bootstrap/Welch tests; BH q and Holm p are computed across every cell/feature/model/ROI test reported.")
    L.append("")
    L.append("## Coverage and fixed split")
    L.append(f"- F1 (train 2023-24 -> test 2024-25): {hm.get('F1', {}).get('panel_booster_rows')} booster rows, {hm.get('F1', {}).get('panel_booster_games')} games, {f1_dates} ET dates; real-vig book alternate ladder (partial season Nov 4-Dec 28 2024).")
    L.append(f"- F2 (train 2023-24 + 2024-25 -> test 2025-26): INCONCLUSIVE. No 2025-26 alternate-ladder prices exist; `fs_parlay_legs` NCAAB has only main lines (price_source book_game_contract).")
    L.append(f"- F3 Kalshi (frozen prior fit): {kalshi_cov.get('rows')} booster rows, {kalshi_cov.get('games')} games, {kalshi_cov.get('et_dates')} ET dates ({kalshi_cov.get('date_min')} to {kalshi_cov.get('date_max')}); date gate {'PASS' if f3_kalshi_dates >= 15 else 'FAIL'}.")
    L.append(f"- F3 real-vig book alt ladders (secondary): {book_cov.get('rows')} booster rows, {book_cov.get('games')} games, {book_cov.get('et_dates')} ET dates ({book_cov.get('date_min')} to {book_cov.get('date_max')}); fewer than 15 dates, secondary only.")
    L.append("")
    L.append("## Hit vs price by rung distance and price band (booster panel)")
    for label, rows in [("F1 real-vig alt ladder", hm.get("F1", {}).get("rung_price_table", [])),
                        ("F3 Kalshi", kalshi_rung_price)]:
        L.append(f"### {label}")
        if not rows:
            L.append("No rows.")
            continue
        L.append("| market | rung | price band | n | games | dates | hit | mean ask | hit-ask | ROI/$1 | loss share |")
        L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
        for r in rows:
            L.append(f"| {r['market_family']} | {r['rung_bucket']} | {r['price_band']} | {r['n']} | {r['games']} | {r['et_dates']} | {_fmt(r['hit_rate'])} | {_fmt(r['mean_ask'])} | {_fmt(r['hit_minus_ask'])} | {_fmt(r.get('fee_adjusted_taker_roi', r.get('roi')))} | {_fmt(r['loss_share'])} |")
        L.append("")
    L.append("Calibration tables over all real-vig alt rows are in the JSON (`calibration_tables`).")
    L.append("")
    L.append("## Booster accounting (unvetoed cells and veto cells)")
    L.append("Per-$1-staked ROI uses the exact real ask/cost; Kalshi rows use `ceil(7*p*(1-p))/100` (0.01 for 85-98c) and sportsbook rows carry no exchange fee. Full cell/veto/placebo records are in the JSON.")
    for label, ev in [("F1", hm), ("F3 Kalshi", kalshi_eval), ("F3 book", book_eval)]:
        cells = ev.get("cells", [])
        if not cells:
            continue
        L.append(f"### {label} unvetoed cells")
        L.append("| cell | n | games | dates | hit | ask | hit-ask | fee | ROI/$1 | ROI CI(game) | stake$ | P/L$ | blowup |")
        L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|")
        for r in cells:
            L.append(f"| {r['cell']} | {r['n']} | {r['games']} | {r['et_dates']} | {_fmt(r['hit_rate'])} | {_fmt(r['mean_ask'])} | {_fmt(r['hit_minus_ask'])} | {_fmt(r.get('mean_fee'))} | {_fmt(r['fee_adjusted_taker_roi'])} | {_fmt_ci(r.get('roi_ci_game'))} | {r.get('stake_dollars', 0):.2f} | {r.get('profit_dollars', 0):+.2f} | {_fmt(r['loss_share'])} |")
        L.append("")
        vrows = [r for r in ev.get("veto_cells", []) if r.get("n", 0) >= 50]
        vrows = sorted(vrows, key=lambda r: -(r.get("fee_adjusted_taker_roi") or -9))[:8]
        if vrows:
            L.append(f"### {label} top veto kept-cells by ROI (n>=50)")
            L.append("| cell | veto | n | hit | ask | ROI/$1 | ROI CI(game) | blowup | unvetoed blowup | vetoed-out hit | placebo hit (CI) | p_hit |")
            L.append("|---|---|---:|---:|---:|---:|---|---:|---:|---:|---|---:|")
            for r in vrows:
                L.append(f"| {r['cell']} | {r['veto']} | {r['n']} | {_fmt(r['hit_rate'])} | {_fmt(r['mean_ask'])} | {_fmt(r['fee_adjusted_taker_roi'])} | {_fmt_ci(r.get('roi_ci_game'))} | {_fmt(r['loss_share'])} | {_fmt(r.get('unvetoed_loss_share'))} | {_fmt(r.get('vetoed_out_hit_rate'))} | {_fmt(r.get('placebo_hit_mean'))} {_fmt_ci(r.get('placebo_hit_ci'))} | {_fmt(r.get('p_raw_hit_kept_vs_vetoed'))} |")
            L.append("")
    L.append("## Feature discovery and multiplicity")
    mult_note = ("No feature/veto/model test survives FDR control." if n_sig_bh == 0
                 else f"{n_sig_bh} test(s) have BH q<=0.05; check multiplicity.tests, dual-baseline and ROI gates before any claim.")
    L.append(f"New strictly-prior candidate variables tested walk-forward: {', '.join(NEW_FEATURES)} (shot-diet 3PA/FGA, prior close-game share, tempo volatility, back-to-back). Feature-level and cell-level tests are pooled in `multiplicity.tests` ({len(all_tests)} tests): BH q<=0.05 significant = {n_sig_bh}, Holm significant = {n_sig_holm}. {mult_note}")
    L.append("")
    for fold_label, tests in [("F1", hm.get("feature_tests", [])), ("F3 Kalshi", kalshi_eval.get("feature_tests", [])), ("F3 book", book_eval.get("feature_tests", []))]:
        if not tests:
            continue
        L.append(f"### {fold_label} feature tests")
        L.append("| feature | high n | low n | high hit | low hit | delta hit | p_raw |")
        L.append("|---|---:|---:|---:|---:|---:|---:|")
        for r in tests:
            L.append(f"| {r['feature']} | {r['high_n']} | {r['low_n']} | {_fmt(r['high_hit'])} | {_fmt(r['low_hit'])} | {_fmt(r['delta_hit_high_minus_low'])} | {_fmt(r['p_raw'])} |")
        L.append("")
    L.append("## Dual-baseline Brier / log-loss comparison")
    mts = hm.get("model_baseline", []) + kalshi_eval.get("model_baseline", []) + book_eval.get("model_baseline", [])
    if mts:
        L.append("| fold | label | n | dBrier (model-baseline) | CI(game) | dBrier CI(date) | dLogLoss | p_Brier |")
        L.append("|---|---|---:|---:|---|---|---:|---:|")
        for r in mts:
            if "all_booster" in str(r.get("label", "")) or r.get("fold") == "F1":
                L.append(f"| {r.get('fold')} | {r.get('label')} | {r.get('n')} | {_fmt(r.get('dBrier_model_minus_baseline'))} | {_fmt_ci(r.get('dBrier_ci_game'))} | {_fmt_ci(r.get('dBrier_ci_date'))} | {_fmt(r.get('dLogLoss_model_minus_baseline'))} | {_fmt(r.get('p_raw_brier_game'))} |")
        L.append("")
    else:
        L.append("No model-baseline rows with paired predictions.")
    L.append("## Gate checks")
    gc = metrics["gate_checks"]
    bf = gc.get("best_veto_cell_by_fold", {})
    L.append(f"- Coverage gate (F2 alt ladder + F3 >=15 ET dates): {'PASS' if gc['coverage_gate_pass'] else 'FAIL'} (F2 alt ladder available={gc['F2_alt_ladder_available']}, F3 Kalshi dates={gc['F3_kalshi_dates']}).")
    L.append(f"- Positive fee-adjusted taker ROI with game-clustered CI lower bound > 0 and BH q<=0.05: {'PASS' if gc['roi_positive_ci_pass'] else 'FAIL'} (raw CI pass={gc.get('roi_positive_ci_raw_pass')}; best secondary F3_book cell ROI q_bh={_fmt((bf.get('F3_book') or {}).get('roi_q_bh') if isinstance(bf.get('F3_book'), dict) else None)}).")
    L.append(f"- Model beats BOTH baselines on Brier with clustered CI: {'PASS' if gc['model_beats_baseline_brier_ci_pass'] else 'FAIL'} (B1_market_close F1 pass={gc.get('model_beats_B1_F1_brier_ci_pass')}; Kalshi mid F3 pass={gc.get('model_beats_Kalshi_mid_F3_brier_ci_pass')}).")
    L.append(f"- Multiplicity: {gc['bh_significant_count']} BH-significant tests, {gc['holm_significant_count']} Holm-significant tests across {len(all_tests)} tests.")
    for k, v in bf.items():
        if v:
            L.append(f"- Best {k} veto cell by ROI: {v['cell']} / {v['veto']} n={v['n']} hit={_fmt(v['hit_rate'])} ask={_fmt(v['mean_ask'])} ROI={_fmt(v['roi'])} CI={_fmt_ci(v['roi_ci_game'])} blowup={_fmt(v['loss_share'])}.")
    L.append("")
    L.append("## Financials (dollars)")
    f1fin = hm.get("financials", {})
    L.append(f"- F1 booster panel: stake ${_fmt(f1fin.get('booster_stake_dollars'), 2)}, P/L ${_fmt(f1fin.get('booster_profit_dollars'), 2)}, ROI per $1 staked {_fmt(f1fin.get('booster_roi_per_dollar'))}.")
    L.append(f"- F3 Kalshi booster panel: stake ${_fmt(kalshi_summary.get('stake_dollars'), 2)}, P/L ${_fmt(kalshi_summary.get('profit_dollars'), 2)}, ROI per $1 staked {_fmt(kalshi_summary.get('fee_adjusted_taker_roi'))}.")
    L.append(f"- F3 book secondary booster panel: stake ${_fmt(book_summary.get('stake_dollars'), 2)}, P/L ${_fmt(book_summary.get('profit_dollars'), 2)}, ROI per $1 staked {_fmt(book_summary.get('fee_adjusted_taker_roi'))}.")
    L.append("")
    L.append("## Guardrails and hygiene")
    L.append("- No `translated_main_fair` zero-vig rows; no synthetic-ask ROI claim. Real-vig book alternate ladders and real Kalshi asks only.")
    L.append("- ET slate-date conversion applied before all joins; Nov 28-29 excluded; F3 Kalshi uses multi-date quote_time_log + settled results.jsonl.")
    L.append("- No maker-ROI claim and no maker simulation (no maker-priced ROI/EDGE).")
    L.append("- No SQLite opened, no bets/Trading APIs/RFQs, no live files/processes modified, no git commit/push; paid-feed snapshots not used.")
    L.append(f"- Raw prediction CSV written during collect then removed per disk hygiene because the verdict is {verdict} (not EDGE/DEPLOYABLE FIX); compact metrics JSON retains all evaluation results.")
    report_text = "\n".join(L) + "\n"

    # ---------- no-overwrite guard ----------
    names = [
        "fbq800_ee_t1_ncaab_extreme_alt_total_spread_tempo_foul_veto.md",
        "fbq800_ee_t1_ncaab_extreme_alt_total_spread_tempo_foul_veto.json",
        "fbq800_ee_t1_ncaab_extreme_alt_total_spread_tempo_foul_veto_preds.csv",
    ]
    for name in names:
        path = str(Path("research/freebuff_runs") / name)
        chk = subprocess.run(["git", "-C", "/workspace/master-betting", "ls-files",
                              "--error-unmatch", path], capture_output=True, text=True)
        if chk.returncode == 0:
            raise SystemExit(f"REFUSE: {path} is git-tracked; not overwriting")

    # ---------- write artifacts ----------
    report_path = runs / names[0]
    metrics_path = runs / names[1]
    preds_path = runs / names[2]
    report_path.write_text(report_text, encoding="utf-8")
    metrics_path.write_text(json.dumps(_jsonable(metrics), indent=2) + "\n", encoding="utf-8")

    # combined OOS prediction panel (F1 + F3 Kalshi + F3 book), written then
    # removed when verdict is not EDGE/DEPLOYABLE FIX per disk hygiene.
    pred_frames = []
    hp = _find_output(hist, "fbq800_history_preds.csv")
    if hp is not None:
        try:
            pred_frames.append(pd.read_csv(hp))
        except Exception:
            pass
    pred_cols = ["p_model", "p_market", "p_b1", "kalshi_mid", "ask", "outcome", "date",
                 "gid", "fold", "market", "line", "side", "price_source"]
    if len(kalshi):
        pred_frames.append(pd.DataFrame({
            "p_model": kalshi["p_model"], "p_market": kalshi["p_market"],
            "p_b1": kalshi["p_b1"], "kalshi_mid": kalshi["kalshi_mid"],
            "ask": kalshi["ask"], "outcome": kalshi["hit"], "date": kalshi["date"],
            "gid": kalshi["gid"], "fold": "F3", "market": kalshi["market_family"],
            "line": kalshi["line"], "side": kalshi["side"],
            "price_source": "real_kalshi_ask",
        }))
    if len(book):
        pred_frames.append(pd.DataFrame({
            "p_model": book["p_model"], "p_market": book["p_market"],
            "p_b1": book["p_b1"], "kalshi_mid": np.nan, "ask": book["ask"],
            "outcome": book["hit"], "date": book["date"], "gid": book["gid"],
            "fold": "F3_book", "market": book["market_family"], "line": book["line"],
            "side": book["side"], "price_source": "real_vig_book_alt_ladder_best_available",
        }))
    if pred_frames:
        preds = pd.concat(pred_frames, ignore_index=True).reindex(columns=pred_cols)
        preds.to_csv(preds_path, index=False)
        if verdict not in ("EDGE", "DEPLOYABLE FIX"):
            preds_path.unlink(missing_ok=True)
    # append verified 5-line summary to MASTER_FINDINGS.md (append only)
    mf_path = runs / "MASTER_FINDINGS.md"
    if mf_path.exists():
        best_bits = []
        for fk, v in (bf or {}).items():
            if v:
                best_bits.append(f"{fk} best veto {v.get('cell')}/{v.get('veto')} n={v.get('n')} ROI={_fmt(v.get('roi'))} CI={_fmt_ci(v.get('roi_ci_game'))}")
        summary_lines = [
            f"FBQ-800: {verdict}; NCAAB extreme alt-total/spread boosters (85-98c); coverage gate fail = F2 2025-26 alt-ladder prices absent (no certified EDGE/DEPLOYABLE FIX).",
            f"Strongest counterargument: FBQ-484/577 found no NCAAB overtime/endgame-foul edge; alt-ladder vig is 5-9pp and closing lines are efficient.",
            f"Coverage: F1 real-vig alt-ladder Nov 4-Dec 28 2024 ({hm.get('F1', {}).get('panel_booster_rows')} booster rows/{f1_dates} dates); F2 2025-26 INCONCLUSIVE (no alt-ladder prices); F3 Kalshi Dec-2026 {kalshi_cov.get('rows')} rows/{f3_kalshi_dates} dates (+ book alt ladder {book_cov.get('rows')} rows/{f3_book_dates} dates, secondary).",
            f"Accounting: F1 ROI/$1 {_fmt(f1fin.get('booster_roi_per_dollar'))}; F3 Kalshi fee-adjusted ROI/$1 {_fmt(kalshi_summary.get('fee_adjusted_taker_roi'))}; F3 book ROI/$1 {_fmt(book_summary.get('fee_adjusted_taker_roi'))}; {len(all_tests)} tests, BH q<=0.05={n_sig_bh}, Holm={n_sig_holm}; ROI-CI+q<=0.05 pass={roi_pass} (raw CI pass={roi_ci_pass_raw}); model beats B1 F1={model_beat_b1}, Kalshi mid F3={model_beat_kalshi} (dual-baseline={model_beat}); " + ("; ".join(best_bits) if best_bits else "no veto cell n>=50"),
            "Guardrails: no translated_main_fair, no maker claim, ET dates, Nov 28-29 excluded, no SQLite/bets/live changes; raw preds removed per hygiene; no git commit.",
        ]
        existing = mf_path.read_text(encoding="utf-8")
        marker = summary_lines[0]
        if marker not in existing[-20000:]:
            if not existing.endswith("\n"):
                existing += "\n"
            sep = "\n" if not existing.endswith("\n\n") else ""
            with open(mf_path, "a", encoding="utf-8") as fh:
                fh.write(sep + "\n".join(summary_lines) + "\n")
    print(json.dumps({
        "verdict": verdict, "F1_rows": hm.get("F1", {}).get("panel_booster_rows"),
        "F3_kalshi_rows": kalshi_cov.get("rows"), "F3_kalshi_dates": f3_kalshi_dates,
        "F3_book_rows": book_cov.get("rows"), "F3_book_dates": f3_book_dates,
        "tests": len(all_tests), "bh_sig": n_sig_bh, "holm_sig": n_sig_holm,
        "report": str(report_path), "metrics": str(metrics_path),
    }, sort_keys=True))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["history", "f3", "make-manifest", "collect"],
                    default="history")
    ap.add_argument("--manifest", default=str(Path(__file__).with_name("fbq800_f3_manifest.json")))
    ap.add_argument("--history-dir",
                    default="/workspace/master-betting/research/freebuff_runs/fbq800_agent37_history")
    ap.add_argument("--f3-dir",
                    default="/workspace/master-betting/research/freebuff_runs/fbq800_agent37_f3")
    ap.add_argument("--limit-files", type=int, default=0)
    args = ap.parse_args()
    if args.stage == "history":
        history_stage()
    elif args.stage == "f3":
        f3_stage(limit_files=args.limit_files or None)
    elif args.stage == "make-manifest":
        make_manifest(args.manifest)
    elif args.stage == "collect":
        collect_stage(args.history_dir, args.f3_dir)


if __name__ == "__main__":
    main()
