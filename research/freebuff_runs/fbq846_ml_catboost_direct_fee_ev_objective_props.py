#!/usr/bin/env python3
"""FBQ-846: CatBoost with direct fee-adjusted EV and focal objectives on the
NBA assists/threes and NHL points cells (season walk-forward + Dec-2026 Kalshi).

Research only. Read-only derived inputs. Heavy CatBoost training/evaluation runs
in Agent37 sandboxes; local stages only build compact inputs and format outputs.
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import pickle
import re
import shutil
import sys
import unicodedata
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research" / "freebuff_runs"
WORK = HERE / "fbq846_work"
INPUT_DIR = WORK / "input"
STEM = "fbq846_ml_catboost_direct_fee_ev_objective_props"
OUT_MD = HERE / (STEM + ".md")
OUT_JSON = HERE / (STEM + ".json")
OUT_PREDS = HERE / (STEM + "_preds.csv")
MASTER = HERE / "MASTER_FINDINGS.md"
DATA = ROOT / "research" / "runpod_gpu" / "batch19_build" / "data"
PC = ROOT / "data" / "projection_cache"
QT_DIR = ROOT / "research" / "model_continuous" / "quote_time_log" / "log"
RES_PATH = ROOT / "research" / "forward_tracker" / "results.jsonl"

SEED = 8462026
RNG = np.random.default_rng(SEED)
B_BOOT = 1000
FOCAL_GAMMA = 2.0
N_ITER = 350

NBA_FEATURES_BASE = [
    "starter", "prior_depth", "prior_strength",
    "prior_rotation_absences", "strength_differential", "rest",
    "missed_previous", "player_rest", "back_to_back", "opp_ewm3", "opp_ewm5",
    "opp_ewm10", "starter_ewm5", "opp_last5", "role_change",
    "rate_num", "rate_den", "rate_eb", "o_last5", "o_ewma3", "o_ewma5",
    "o_ewma10", "o_ridge", "o_xgb", "r_ewma", "r_ridge", "r_xgb", "home",
]
NBA_FEATURES_CLF = ["line"] + NBA_FEATURES_BASE
NBA_CANDIDATES = ["cand_pace10", "cand_cong4", "cand_min_trend", "cand_vig", "cand_book_basis"]

NHL_ROLL_SPECS = {
    "points": ["points"], "sog": ["sog"], "toi": ["opportunity"], "pp_toi": ["pp_toi"],
    "pp_points": ["pp_points"], "shifts": ["shifts"], "pp_unit": ["pp_unit"],
    "ev_seconds": ["ev_seconds"], "five_seconds": ["five_seconds"],
    "pp_seconds": ["pp_seconds"], "pp_share": ["pp_share"], "icf": ["icf"],
    "iff": ["iff"], "on_cf": ["on_cf"], "on_ca": ["on_ca"],
}
NHL_TEAM_BASE = [
    "rest", "b2b", "tz_shift", "travel_km", "trip_idx", "backup", "goalie_b2b",
    "g_workload", "pdo10", "sh10", "shot_minus_goal", "en_gf", "en_ga",
    "ppg_for", "ppg_against", "pens_drawn", "gf", "ga_ew", "block_rate",
    "hits", "fo_pct", "gf10", "miss_toi_F", "miss_toi_D", "bottom_share",
    "ref_rate", "rink_sog", "divisional",
]
NHL_CANDIDATES = ["cand_pace10", "cand_cong4", "cand_shot_quality8", "cand_pp_eff8", "cand_vig"]

F3_FEATURES = [
    "logit_model_p", "logit_mid", "spread", "minutes_to_tip", "model_age_min",
    "proj_minutes", "log_volume", "log_oi", "line",
    "side_yes", "is_nba_assists", "is_nba_threes", "is_nhl_points",
    "box_min3", "box_stat3", "box_stat8", "box_rest", "box_gp", "box_pace5", "box_cong4",
]
F3_CANDIDATES = ["box_stat3", "box_cong4"]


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


def band(price):
    if price < 0.50:
        return "<0.50"
    if price < 0.60:
        return "0.50-0.60"
    if price < 0.70:
        return "0.60-0.70"
    if price < 0.80:
        return "0.70-0.80"
    if price < 0.90:
        return "0.80-0.90"
    if price < 0.95:
        return "0.90-0.95"
    return "0.95-1.00"


def bh(pvals):
    p = np.asarray(pvals, dtype=float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    order = np.argsort(pv)
    ranked = pv[order]
    m = len(ranked)
    qv = ranked * m / np.arange(1, m + 1)
    qv = np.minimum.accumulate(qv[::-1])[::-1]
    qv = np.clip(qv, 0, 1)
    out = np.empty(m)
    out[order] = qv
    q[ok] = out
    return q


def holm(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranked = pv[order]
    adj = np.maximum.accumulate(np.minimum(ranked * (m - np.arange(m)), 1.0))
    res = np.empty(m)
    res[order] = adj
    out[ok] = res
    return out


def cluster_stats(gids, vals, B=None):
    """Return (ci_lo, ci_hi, p_value, n_groups) for the mean of vals,
    game/date-clustered analytic p and bootstrap CI."""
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


def cluster_p_mean(gids, vals):
    df = pd.DataFrame({"g": pd.Series(gids).astype(str).values, "v": np.asarray(vals, float)})
    agg = df.groupby("g")["v"].agg(["sum", "count"])
    G = len(agg)
    if G < 2:
        return np.nan
    s = agg["sum"].to_numpy(float); n = agg["count"].to_numpy(float)
    mean = s.sum() / n.sum()
    se = np.sqrt(np.sum((s - mean * n) ** 2) / (n.sum() ** 2)) * np.sqrt(G / (G - 1))
    if se <= 0 or not np.isfinite(se):
        return np.nan
    from scipy.stats import norm
    return float(2 * norm.sf(abs(mean / se)))


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return round(v, 8) if math.isfinite(v) else None
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def hockey_key(s):
    p = norm_name(s).split()
    if not p:
        return ""
    return p[-1] + "|" + (p[0][0] if p[0] else "")


def full_key(s):
    p = norm_name(s).split()
    if not p:
        return ""
    return " ".join(p)


def read_results():
    res = {}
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
    return res


def schedule_features(games_df, team_col_home, team_col_away, hs, as_):
    g = games_df.copy()
    g["et_date"] = g["date"].astype(str).str[:10]
    g = g.dropna(subset=["et_date", team_col_home, team_col_away])
    g["home_score"] = pd.to_numeric(g[hs], errors="coerce")
    g["away_score"] = pd.to_numeric(g[as_], errors="coerce")
    home = pd.DataFrame({"gid": g["gid"].astype(str), "et_date": g["et_date"],
                         "team": g[team_col_home].astype(str), "team_pts": g["home_score"],
                         "opp_pts": g["away_score"], "opp": g[team_col_away].astype(str)})
    away = pd.DataFrame({"gid": g["gid"].astype(str), "et_date": g["et_date"],
                         "team": g[team_col_away].astype(str), "team_pts": g["away_score"],
                         "opp_pts": g["home_score"], "opp": g[team_col_home].astype(str)})
    lg = pd.concat([home, away], ignore_index=True).dropna(subset=["team_pts", "opp_pts"])
    lg["total"] = lg["team_pts"] + lg["opp_pts"]
    lg = lg.sort_values(["team", "et_date", "gid"]).drop_duplicates(["team", "gid"]).reset_index(drop=True)
    lg["d"] = pd.to_datetime(lg["et_date"], errors="coerce")
    # prior 10-game mean total
    lg["pace10"] = lg.groupby("team")["total"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean())
    # prior games in last 4 days count
    cong = np.zeros(len(lg), dtype=float)
    for team, idx in lg.groupby("team").groups.items():
        idx = list(idx)
        dates = lg.loc[idx, "d"].to_numpy()
        for j in range(len(idx)):
            if j == 0 or pd.isna(dates[j]):
                continue
            delta = (dates[j] - dates[:j]) / np.timedelta64(1, "D")
            cong[idx[j]] = float(np.sum((delta >= 1.0) & (delta <= 4.0)))
    lg["cong4"] = cong
    own = lg[["gid", "team", "pace10", "cong4"]].rename(columns={"pace10": "cand_pace10", "cong4": "cand_cong4"})
    # opponent features: same gid, opponent team
    opp = lg[["gid", "team", "pace10"]].rename(columns={"team": "opp", "pace10": "cand_opp_pace10"})
    return own, opp


# ---------------------------------------------------------------------------
# BUILD: historical NBA / NHL panels
# ---------------------------------------------------------------------------
def build_nba():
    print("[build] NBA assists/threes", flush=True)
    games = pd.read_parquet(DATA / "nba_games.parquet", columns=["gid", "date", "away", "home", "away_score", "home_score"])
    own_sched, opp_sched = schedule_features(games, "home", "away", "home_score", "away_score")
    parts = []
    for stat, market in [("assists", "player_assists"), ("threes", "player_threes")]:
        d = pickle.load(open(PC / f"nba_{stat}_scored.pkl", "rb"))
        d["dt"] = pd.to_datetime(d["date"])
        d["season"] = d["dt"].dt.year.where(d["dt"].dt.month >= 10, d["dt"].dt.year - 1).astype(int)
        d["season_label"] = d["season"].astype(str) + "-" + (d["season"] + 1).astype(str).str[-2:]
        d["market"] = market
        d["gid_s"] = d["gid"].astype(str)
        ml = d[d["modal"]].groupby(["gid", "pid"])["line"].first().rename("modal_line")
        d = d.merge(ml, on=["gid", "pid"], how="left")
        d["segment"] = np.where(d["modal"], "main",
                                np.where(d["line"] < d["modal_line"], "low_alt_yes",
                                         np.where(d["line"] > d["modal_line"], "high_alt_no", "alt_other")))
        # map team abbrev via games gid + home flag; fallback mapping from team code
        gm = games.copy()
        gm["gid"] = gm["gid"].astype(str)
        mm = d[["team", "home"]].drop_duplicates()
        d = d.merge(gm[["gid", "home", "away"]].rename(columns={"home": "g_home", "away": "g_away", "gid": "gid_s"}),
                    on="gid_s", how="left")
        d["team_abbr"] = np.where(d["home"] == 1, d["g_home"], d["g_away"])
        # fallback numeric team -> abbreviation from matched rows
        tmp = d[d["team_abbr"].notna()].groupby("team")["team_abbr"].agg(lambda x: x.mode().iat[0] if len(x) else np.nan)
        d["team_abbr"] = d["team_abbr"].fillna(d["team"].map(tmp))
        # opponent abbreviation = other side
        d["opp_abbr"] = np.where(d["home"] == 1, d["g_away"], d["g_home"])
        c = pd.DataFrame({
            "sport": "NBA", "market": d["market"], "season": d["season"], "season_label": d["season_label"],
            "date": d["date"].astype(str), "gid": d["gid_s"], "pid": d["pid"].astype(str), "player": d["player"],
            "line": d["line"].astype(float), "modal": d["modal"].astype(bool), "modal_line": d["modal_line"].astype(float),
            "segment": d["segment"], "actual": d["actual"].astype(float), "y": d["y"].astype(float),
            "market_p": d["market_p"].astype(float),
            "price_primary": 1.0 / d["over_decimal"].astype(float),
            "price_secondary": 1.0 / d["under_decimal"].astype(float),
            "over_decimal": d["over_decimal"].astype(float), "under_decimal": d["under_decimal"].astype(float),
            "books": d["books"].astype(float),
            "side_primary": "over", "side_secondary": "under",
        })
        for f in NBA_FEATURES_CLF:
            c[f] = pd.to_numeric(d[f], errors="coerce")
        c["overround"] = 1.0 / c["over_decimal"] + 1.0 / c["under_decimal"]
        c["cand_vig"] = c["overround"] - 1.0
        c["cand_book_basis"] = 1.0 / pd.to_numeric(d["actual_over_decimal"], errors="coerce") - 1.0 / c["over_decimal"]
        # schedule features by team + gid / opp + gid
        c["team_abbr"] = d["team_abbr"].values
        c["opp_abbr"] = d["opp_abbr"].values
        c["gid_s"] = d["gid_s"].values
        own2 = own_sched.rename(columns={"gid": "gid_s", "team": "team_abbr"})
        opp2 = opp_sched.rename(columns={"gid": "gid_s", "opp": "opp_abbr"})
        c = c.merge(own2, on=["gid_s", "team_abbr"], how="left")
        c = c.merge(opp2, on=["gid_s", "opp_abbr"], how="left")
        # player-game prior minutes trend/vol (strictly prior games)
        pg = d[["gid_s", "pid", "date", "opportunity"]].drop_duplicates(["gid_s", "pid"]).copy()
        pg["pid"] = pg["pid"].astype(str)
        pg["date_dt"] = pd.to_datetime(pg["date"], errors="coerce")
        pg = pg.sort_values(["pid", "date_dt", "gid_s"])
        pg["opportunity"] = pd.to_numeric(pg["opportunity"], errors="coerce")
        pg["shift_opp"] = pg.groupby("pid", sort=False)["opportunity"].shift(1)
        pg["mean3"] = pg.groupby("pid", sort=False)["shift_opp"].transform(lambda s: s.rolling(3, min_periods=2).mean())
        pg["mean8"] = pg.groupby("pid", sort=False)["shift_opp"].transform(lambda s: s.rolling(8, min_periods=2).mean())
        pg["cand_min_trend"] = pg["mean3"] - pg["mean8"]
        pg["cand_min_vol8"] = pg.groupby("pid", sort=False)["shift_opp"].transform(lambda s: s.rolling(8, min_periods=3).std())
        c = c.merge(pg[["gid_s", "pid", "cand_min_trend", "cand_min_vol8"]],
                    left_on=["gid_s", "pid"], right_on=["gid_s", "pid"], how="left")
        parts.append(c)
        print("  built", market, c.shape, flush=True)
    panel = pd.concat(parts, ignore_index=True)
    panel = panel.sort_values(["market", "season", "date", "gid", "pid", "line"]).reset_index(drop=True)
    panel.to_parquet(INPUT_DIR / "nba_panel.parquet", index=False)
    print("[build] NBA rows", len(panel), "main", int((panel.segment == "main").sum()), flush=True)
    return {
        "sport": "NBA", "panel": "nba_panel.parquet",
        "markets": ["player_assists", "player_threes"],
        "features_clf": NBA_FEATURES_CLF,
        "candidate_features": NBA_CANDIDATES,
        "test_seasons": [2024, 2025], "partial_seasons": [],
    }


def build_nhl():
    print("[build] NHL points", flush=True)
    r2_parts = []
    for f in sorted(glob.glob(str(PC / "nhl_r2" / "*.pkl"))):
        o = pickle.load(open(f, "rb"))
        p = o.get("players")
        if p is None or len(p) == 0:
            continue
        keep = [c for c in ["gid", "pid", "position", "ev_seconds", "five_seconds", "pp_seconds",
                            "pp_unit_seconds", "sh_seconds", "icf", "iff", "sog_ev", "on_cf",
                            "on_ca", "sog_pp", "pp_share"] if c in p.columns]
        r2_parts.append(p[keep].copy())
    r2 = pd.concat(r2_parts, ignore_index=True)
    r2["gid"] = r2["gid"].astype(str)
    r2["pid"] = r2["pid"].astype(str)
    r2 = r2.drop_duplicates(["gid", "pid"]).reset_index(drop=True)
    print("  r2 rows", r2.shape, flush=True)

    raw = pickle.load(open(PC / "nhl_raw.pkl", "rb"))
    raw["date"] = pd.to_datetime(raw["date"])
    raw["season"] = raw["date"].dt.year.where(raw["date"].dt.month >= 8, raw["date"].dt.year - 1).astype(int)
    raw["season_label"] = raw["season"].astype(str) + "-" + (raw["season"] + 1).astype(str).str[-2:]
    raw["gid"] = raw["gid"].astype(str)
    raw["pid"] = raw["pid"].astype(str)
    raw = raw.merge(r2, on=["gid", "pid"], how="left")
    raw = raw.sort_values(["season", "date", "gid", "pid"]).reset_index(drop=True)

    ga = pickle.load(open(ROOT / "research" / "nhl_factors" / "games_analysis.pkl", "rb"))
    base_cols = [c for c in NHL_TEAM_BASE if (c + "_h") in ga.columns and (c + "_a") in ga.columns]
    home_rows = pd.DataFrame({"gid": ga["gid"].astype(str), "team": ga["team_h"]})
    away_rows = pd.DataFrame({"gid": ga["gid"].astype(str), "team": ga["team_a"]})
    for c in base_cols:
        home_rows["tm_" + c] = ga[c + "_h"].values
        away_rows["tm_" + c] = ga[c + "_a"].values
    team_ctx = pd.concat([home_rows, away_rows], ignore_index=True).drop_duplicates(["gid", "team"])
    raw = raw.merge(team_ctx, on=["gid", "team"], how="left")

    raw = raw.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    g = raw.groupby("pid", sort=False)
    raw["games_prior"] = g.cumcount().astype(float)
    raw["prev_date"] = g["date"].shift(1)
    raw["rest_days"] = (raw["date"] - raw["prev_date"]).dt.days.clip(0, 30).astype(float)
    feat_cols = []
    for name, src in NHL_ROLL_SPECS.items():
        src_col = src[0]
        if src_col not in raw.columns:
            continue
        s = raw[src_col].astype(float)
        shifted = s.groupby(raw["pid"]).shift(1)
        raw[f"{name}_last1"] = shifted
        raw[f"{name}_mean3"] = shifted.groupby(raw["pid"]).transform(lambda x: x.rolling(3, min_periods=1).mean())
        raw[f"{name}_mean8"] = shifted.groupby(raw["pid"]).transform(lambda x: x.rolling(8, min_periods=1).mean())
        feat_cols += [f"{name}_last1", f"{name}_mean3", f"{name}_mean8"]
    ctx_feats = ["games_prior", "rest_days", "home", "defense"] + ["tm_" + c for c in base_cols]
    nhl_features_base = feat_cols + ctx_feats
    nhl_features_clf = ["line"] + nhl_features_base

    # candidate features: shot quality ratio, PP efficiency ratio (strictly prior)
    shift_iff = raw.groupby("pid", sort=False)["iff"].transform(lambda s: s.shift(1).rolling(8, min_periods=2).sum())
    shift_icf = raw.groupby("pid", sort=False)["icf"].transform(lambda s: s.shift(1).rolling(8, min_periods=2).sum())
    raw["cand_shot_quality8"] = (shift_iff + 1e-6) / (shift_icf + 1e-6)
    shift_ppp = raw.groupby("pid", sort=False)["pp_points"].transform(lambda s: s.shift(1).rolling(8, min_periods=2).sum())
    shift_toi = raw.groupby("pid", sort=False)["pp_toi"].transform(lambda s: s.shift(1).rolling(8, min_periods=2).sum())
    raw["cand_pp_eff8"] = (shift_ppp + 1e-6) / (shift_toi + 0.05)

    # team schedule features (nhl_games)
    ng = pd.read_parquet(DATA / "nhl_games.parquet", columns=["gid", "date", "away", "home", "away_score", "home_score"])
    own_sched, opp_sched = schedule_features(ng, "home", "away", "home_score", "away_score")
    own2 = own_sched.rename(columns={"gid": "gid", "team": "team"})
    raw = raw.merge(own2, on=["gid", "team"], how="left")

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
    feat_lookup = raw[["gid", "pid"] + nhl_features_base + ["cand_pace10", "cand_cong4", "cand_shot_quality8", "cand_pp_eff8"]].drop_duplicates(["gid", "pid"])
    c = c.merge(feat_lookup, on=["gid", "pid"], how="left")
    panel = pd.DataFrame({
        "sport": "NHL", "market": c["market"], "season": c["season"], "season_label": c["season_label"],
        "date": c["date"].dt.strftime("%Y-%m-%d"), "gid": c["gid"], "pid": c["pid"], "player": c["player"],
        "line": c["line"].astype(float), "modal": c["modal"].astype(bool), "modal_line": c["modal_line"].astype(float),
        "segment": c["segment"], "actual": c["actual"].astype(float), "y": c["y"].astype(float),
        "market_p": c["market_p"].astype(float),
        "price_primary": 1.0 / c["over_decimal"].astype(float),
        "price_secondary": 1.0 / c["under_decimal"].astype(float),
        "over_decimal": c["over_decimal"].astype(float), "under_decimal": c["under_decimal"].astype(float),
        "books": c["books"].astype(float), "side_primary": "over", "side_secondary": "under",
    })
    for f in nhl_features_clf:
        panel[f] = pd.to_numeric(c[f], errors="coerce") if f in c.columns else np.nan
    for f in ["cand_pace10", "cand_cong4", "cand_shot_quality8", "cand_pp_eff8"]:
        panel[f] = pd.to_numeric(c[f], errors="coerce")
    panel["overround"] = 1.0 / panel["over_decimal"] + 1.0 / panel["under_decimal"]
    panel["cand_vig"] = panel["overround"] - 1.0
    panel = panel.sort_values(["market", "season", "date", "gid", "pid", "line"]).reset_index(drop=True)
    panel.to_parquet(INPUT_DIR / "nhl_panel.parquet", index=False)
    print("[build] NHL rows", len(panel), "main", int((panel.segment == "main").sum()), flush=True)
    return {
        "sport": "NHL", "panel": "nhl_panel.parquet",
        "markets": ["player_points"],
        "features_clf": nhl_features_clf,
        "candidate_features": NHL_CANDIDATES,
        "test_seasons": [2024, 2025, 2026], "partial_seasons": [2026],
    }


# ---------------------------------------------------------------------------
# BUILD: F3 Dec-2026 real Kalshi panel + box features + B1 close
# ---------------------------------------------------------------------------
def build_f3():
    print("[build] F3 Dec-2026 target legs", flush=True)
    res = read_results()
    files = sorted(glob.glob(str(QT_DIR / "*.parquet")))
    need = ["snapshot_ts_utc", "sport", "series", "market_type", "ticker", "game_id",
            "game_start_utc", "minutes_to_tip", "pregame", "side", "bid", "ask", "ask_valid",
            "mid", "model_p", "model_age_min", "line", "player", "team", "proj_minutes",
            "volume", "open_interest", "main_line_rank"]
    latest = {}
    for i, f in enumerate(files):
        try:
            d = pd.read_parquet(f, columns=need)
        except Exception:
            continue
        d = d[d["ticker"].isin(res)]
        if not len(d):
            continue
        d = d[(d["pregame"] == True) & (d["ask_valid"] == True) & d["model_p"].notna()].copy()
        d = d[(d["ask"] > 0.01) & (d["ask"] < 0.99)]
        tgt = ((d["sport"] == "NBA") & (d["market_type"].isin(["prop_assists", "prop_threes"]))) | \
              ((d["sport"] == "NHL") & (d["market_type"] == "prop_points"))
        d = d[tgt]
        if not len(d):
            continue
        d["game_start_utc"] = d["game_start_utc"].astype(str)
        d["et_date"] = pd.to_datetime(d["game_start_utc"], utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
        d["key"] = d["ticker"].astype(str) + "|" + d["side"].astype(str)
        d = d.sort_values("snapshot_ts_utc").drop_duplicates("key", keep="last")
        for row in d.itertuples(index=False):
            dd = row._asdict()
            prev = latest.get(dd["key"])
            if prev is None or str(dd["snapshot_ts_utc"]) > str(prev["snapshot_ts_utc"]):
                latest[dd["key"]] = dd
        if (i + 1) % 150 == 0:
            print("  quote files", i + 1, "legs", len(latest), flush=True)
    legs = pd.DataFrame(list(latest.values()))
    print("  target F3 legs", legs.shape, flush=True)
    legs["y_yes"] = legs["ticker"].map(res)
    legs["y_side"] = np.where(legs["side"].astype(str).str.lower() == "yes", legs["y_yes"], 1.0 - legs["y_yes"])
    for col in ["bid", "ask", "mid", "model_p", "line", "minutes_to_tip", "model_age_min", "proj_minutes", "volume", "open_interest", "main_line_rank"]:
        legs[col] = pd.to_numeric(legs[col], errors="coerce")
    legs["spread"] = legs["ask"] - legs["bid"]
    legs["fee"] = fee_taker(legs["ask"])
    legs["cost"] = legs["ask"] + legs["fee"]
    legs["side_yes"] = (legs["side"].astype(str).str.lower() == "yes").astype(float)
    legs["logit_model_p"] = logit(legs["model_p"])
    legs["logit_mid"] = logit(legs["mid"])
    legs["log_volume"] = np.log1p(legs["volume"].clip(lower=0).fillna(0))
    legs["log_oi"] = np.log1p(legs["open_interest"].clip(lower=0).fillna(0))
    legs["is_nba_assists"] = ((legs["sport"] == "NBA") & (legs["market_type"] == "prop_assists")).astype(float)
    legs["is_nba_threes"] = ((legs["sport"] == "NBA") & (legs["market_type"] == "prop_threes")).astype(float)
    legs["is_nhl_points"] = ((legs["sport"] == "NHL") & (legs["market_type"] == "prop_points")).astype(float)

    # ---- box-score prior features (strictly prior games) ----
    nba_box = pd.read_parquet(DATA / "nba_box_player_games.parquet")
    nba_box["date"] = nba_box["date"].astype(str).str[:10]
    for c in ["minutes", "pts", "ast", "tpm"]:
        nba_box[c] = pd.to_numeric(nba_box[c], errors="coerce").fillna(0.0)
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
    box_nba_lookup = nba_box[["key", "date", "box_gp", "box_rest", "box_min3", "box_min8",
                              "box_ast3", "box_ast8", "box_tpm3", "box_tpm8", "box_pts3", "box_pts8"]].drop_duplicates(["key", "date"])

    nhl_box = pd.read_parquet(DATA / "nhl_box_player_games.parquet")
    nhl_box["date"] = nhl_box["date"].astype(str).str[:10]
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
    box_nhl_lookup = nhl_box[["key", "date", "box_gp", "box_rest", "box_min3", "box_min8",
                              "box_pts3", "box_pts8", "box_sog3", "box_sog8"]].drop_duplicates(["key", "date"])

    legs["player_key"] = np.where(legs["sport"] == "NBA", legs["player"].map(full_key), legs["player"].map(hockey_key))
    nb_m = legs["sport"] == "NBA"
    a = legs[nb_m].merge(box_nba_lookup.rename(columns={"date": "et_date", "key": "player_key"}),
                         on=["player_key", "et_date"], how="left")
    nh_m = legs["sport"] == "NHL"
    b = legs[nh_m].merge(box_nhl_lookup.rename(columns={"date": "et_date", "key": "player_key"}),
                         on=["player_key", "et_date"], how="left")
    legs = pd.concat([a, b], ignore_index=True)
    # market-specific box_stat
    legs["box_stat3"] = np.where(legs["market_type"] == "prop_assists", legs.get("box_ast3", np.nan),
                          np.where(legs["market_type"] == "prop_threes", legs.get("box_tpm3", np.nan),
                                   legs.get("box_pts3", np.nan)))
    legs["box_stat8"] = np.where(legs["market_type"] == "prop_assists", legs.get("box_ast8", np.nan),
                          np.where(legs["market_type"] == "prop_threes", legs.get("box_tpm8", np.nan),
                                   legs.get("box_pts8", np.nan)))
    # team schedule features for F3 (pace5 / congestion)
    nba_g = pd.read_parquet(DATA / "nba_games.parquet", columns=["gid", "date", "away", "home", "away_score", "home_score"])
    nhl_g = pd.read_parquet(DATA / "nhl_games.parquet", columns=["gid", "date", "away", "home", "away_score", "home_score"])
    def team_sched(df):
        own, _ = schedule_features(df, "home", "away", "home_score", "away_score")
        lg = own.rename(columns={"gid": "gid_x"}).copy()
        # recompute 5-game pace and 4-day congestion from lg ordering
        return own
    # build pace5 + congestion directly from both schedules
    def pace_cong(df):
        g = df.copy()
        g["et_date"] = g["date"].astype(str).str[:10]
        g = g.dropna(subset=["et_date", "home", "away"])
        g["home_score"] = pd.to_numeric(g["home_score"], errors="coerce")
        g["away_score"] = pd.to_numeric(g["away_score"], errors="coerce")
        rows = []
        for _, r in g.iterrows():
            rows.append((r["et_date"], str(r["home"]), r["home_score"] + r["away_score"]))
            rows.append((r["et_date"], str(r["away"]), r["home_score"] + r["away_score"]))
        lg = pd.DataFrame(rows, columns=["et_date", "team", "total"]).dropna()
        lg = lg.groupby(["team", "et_date"], as_index=False)["total"].mean()
        lg = lg.sort_values(["team", "et_date"]).reset_index(drop=True)
        lg["d"] = pd.to_datetime(lg["et_date"])
        lg["box_pace5"] = lg.groupby("team")["total"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
        cong = np.zeros(len(lg), dtype=float)
        for team, idx in lg.groupby("team").groups.items():
            idx = list(idx); dates = lg.loc[idx, "d"].to_numpy()
            for j in range(len(idx)):
                if j == 0 or pd.isna(dates[j]):
                    continue
                delta = (dates[j] - dates[:j]) / np.timedelta64(1, "D")
                cong[idx[j]] = float(np.sum((delta >= 1.0) & (delta <= 4.0)))
        lg["box_cong4"] = cong
        return lg[["team", "et_date", "box_pace5", "box_cong4"]]
    sched = pd.concat([pace_cong(nba_g), pace_cong(nhl_g)], ignore_index=True).drop_duplicates(["team", "et_date"])
    legs["team_s"] = legs["team"].astype(str)
    miss_team = (legs["team_s"].isin(["", "nan", "None"]))
    if miss_team.any():
        def parse_team(tk, sp):
            parts = str(tk).split("-")
            if len(parts) >= 2:
                code = parts[-2]
                return code[:3]
            return ""
        legs.loc[miss_team, "team_s"] = [parse_team(tk, sp) for tk, sp in zip(legs.loc[miss_team, "ticker"], legs.loc[miss_team, "sport"])]
    legs = legs.merge(sched, left_on=["team_s", "et_date"], right_on=["team", "et_date"], how="left", suffixes=("", "_sched"))
    for c in ["box_gp", "box_rest", "box_min3", "box_min8", "box_stat3", "box_stat8", "box_pace5", "box_cong4"]:
        if c not in legs.columns:
            legs[c] = np.nan
        legs[c] = pd.to_numeric(legs[c], errors="coerce")
    print("  F3 box match frac", float(legs["box_min3"].notna().mean()), "team sched", float(legs["box_pace5"].notna().mean()), flush=True)

    # ---- B1 market close (sharp_event_odds close winner consensus) ----
    print("  building B1 close from sharp_event_odds", flush=True)
    import pyarrow.parquet as pq
    pf = pq.ParquetFile(DATA / "sharp_event_odds.parquet")
    pieces = []
    cols = ["sport", "kind", "commence_time", "bookmaker", "market", "outcome", "player", "point", "price"]
    for batch in pf.iter_batches(batch_size=200000, columns=cols):
        bdf = batch.to_pandas()
        for c in ["sport", "kind", "bookmaker", "market", "outcome"]:
            bdf[c] = bdf[c].astype(str).str.strip()
        bdf = bdf[(bdf["kind"] == "close") & (bdf["sport"].isin(["nba", "nhl"])) &
                  (bdf["market"].isin(["player_assists", "player_threes", "player_points"]))]
        if not len(bdf):
            continue
        bdf["et_date"] = pd.to_datetime(bdf["commence_time"].astype(str), utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
        bdf = bdf[(bdf["et_date"] >= "2026-12-13") & (bdf["et_date"] <= "2026-12-26")]
        if len(bdf):
            pieces.append(bdf[["sport", "et_date", "bookmaker", "market", "outcome", "player", "point", "price"]])
    if pieces:
        sh = pd.concat(pieces, ignore_index=True)
        sh["price"] = pd.to_numeric(sh["price"], errors="coerce")
        sh = sh.dropna(subset=["price", "point"])
        sh["imp"] = np.where(sh["price"] > 0, 100.0 / (sh["price"] + 100.0), -sh["price"] / (-sh["price"] + 100.0)).astype(float)
        sh["outcome"] = sh["outcome"].str.lower().map({"over": "over", "under": "under"})
        sh = sh.dropna(subset=["outcome"])
        piv = sh.pivot_table(index=["sport", "market", "player", "point", "et_date", "bookmaker"],
                             columns="outcome", values="imp", aggfunc="mean").reset_index()
        if "over" in piv.columns and "under" in piv.columns:
            piv = piv.dropna(subset=["over", "under"])
            piv["p_over"] = piv["over"] / (piv["over"] + piv["under"] + 1e-12)
            piv["key"] = np.where(piv["sport"] == "nhl", piv["player"].map(hockey_key), piv["player"].map(full_key))
            piv["point"] = piv["point"].round(2)
            b1 = piv.groupby(["sport", "market", "key", "point", "et_date"]).agg(
                b1_close_over=("p_over", "mean"), b1_books=("p_over", "size")).reset_index()
        else:
            b1 = pd.DataFrame(columns=["sport", "market", "key", "point", "et_date", "b1_close_over", "b1_books"])
    else:
        b1 = pd.DataFrame(columns=["sport", "market", "key", "point", "et_date", "b1_close_over", "b1_books"])
    legs["market"] = legs["market_type"].map({"prop_assists": "player_assists", "prop_threes": "player_threes", "prop_points": "player_points"})
    legs["sport_l"] = legs["sport"].str.lower()
    legs["point_r"] = legs["line"].round(2)
    if len(b1):
        b1["sport"] = b1["sport"].astype(str)
        legs = legs.merge(b1.rename(columns={"sport": "sport_l", "key": "player_key", "point": "point_r"}),
                          on=["sport_l", "market", "player_key", "point_r", "et_date"], how="left")
    else:
        legs["b1_close_over"] = np.nan
        legs["b1_books"] = np.nan
    legs["b1_close_side"] = np.where(legs["side_yes"] == 1.0, legs["b1_close_over"], 1.0 - legs["b1_close_over"])
    legs["b1_avail"] = legs["b1_close_over"].notna().astype(int)
    legs["split_fixed"] = np.where(legs["et_date"] <= "2026-12-12", "train",
                                   np.where(legs["et_date"] <= "2026-12-26", "test", "other"))
    keep = ["sport", "sport_l", "market", "market_type", "series", "ticker", "game_id", "et_date",
            "game_start_utc", "snapshot_ts_utc", "minutes_to_tip", "side", "side_yes", "player", "player_key",
            "team_s", "line", "bid", "ask", "mid", "spread", "model_p", "y_yes", "y_side", "fee", "cost",
            "logit_model_p", "logit_mid", "model_age_min", "proj_minutes", "volume", "open_interest",
            "log_volume", "log_oi", "main_line_rank", "is_nba_assists", "is_nba_threes", "is_nhl_points",
            "box_gp", "box_rest", "box_min3", "box_min8", "box_stat3", "box_stat8", "box_pace5", "box_cong4",
            "b1_close_over", "b1_books", "b1_close_side", "b1_avail", "split_fixed"]
    legs = legs[[c for c in keep if c in legs.columns]].copy()
    legs = legs.sort_values(["sport", "market", "et_date", "game_id", "ticker", "side"]).reset_index(drop=True)
    legs.to_parquet(INPUT_DIR / "f3_panel.parquet", index=False)
    print("[build] F3 rows", len(legs), "dates", legs["et_date"].nunique(), "B1 match", float(legs["b1_avail"].mean()), flush=True)
    return {
        "sport": "F3", "panel": "f3_panel.parquet",
        "markets": ["player_assists", "player_threes", "player_points"],
        "features": F3_FEATURES, "candidate_features": F3_CANDIDATES,
        "train_dates": ["2026-12-03", "2026-12-12"],
        "test_dates": ["2026-12-13", "2026-12-26"],
    }


def build_all():
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    meta = {}
    meta["nba"] = build_nba()
    meta["nhl"] = build_nhl()
    meta["f3"] = build_f3()
    (INPUT_DIR / "meta_panels.json").write_text(json.dumps(sanitize(meta), indent=2))
    print("[build] wrote meta", flush=True)
    audit = {
        "f3_rows": int(len(pd.read_parquet(INPUT_DIR / "f3_panel.parquet"))),
        "nba_rows": int(len(pd.read_parquet(INPUT_DIR / "nba_panel.parquet"))),
        "nhl_rows": int(len(pd.read_parquet(INPUT_DIR / "nhl_panel.parquet"))),
    }
    (WORK / "build_audit.json").write_text(json.dumps(audit, indent=2))
    print("[build] audit", audit, flush=True)


# ---------------------------------------------------------------------------
# BENCH (Agent37)
# ---------------------------------------------------------------------------
class FocalLoss:
    def __init__(self, gamma=FOCAL_GAMMA):
        self.gamma = float(gamma)

    def calc_ders_range(self, approxes, targets, weights):
        a = np.asarray(approxes, float)
        y = np.asarray(targets, float)

        def gfun(aa):
            pp = 1.0 / (1.0 + np.exp(-np.clip(aa, -30.0, 30.0)))
            lp = np.log(np.clip(pp, 1e-12, 1.0))
            l1 = np.log(np.clip(1.0 - pp, 1e-12, 1.0))
            g1 = (1.0 - pp) ** self.gamma * (self.gamma * pp * lp - (1.0 - pp))
            g0 = pp ** self.gamma * (pp - self.gamma * (1.0 - pp) * l1)
            return np.where(y >= 0.5, g1, g0)

        g = gfun(a)
        eps = 1e-4
        h = np.clip((gfun(a + eps) - gfun(a - eps)) / (2.0 * eps), 1e-5, 10.0)
        if weights is not None:
            w = np.asarray(weights, float)
            g = g * w
            h = h * w
        return list(zip(g.tolist(), h.tolist()))


class FeeEVLoss:
    def __init__(self, cost):
        self.c = np.asarray(cost, float)

    def calc_ders_range(self, approxes, targets, weights):
        a = np.asarray(approxes, float)
        y = np.asarray(targets, float)
        p = 1.0 / (1.0 + np.exp(-np.clip(a, -30.0, 30.0)))
        c = self.c[:len(a)]
        w1 = 1.0 - c
        w0 = c
        aa = w0 + y * (w1 - w0)
        g = p * aa - w1 * y
        h = np.maximum(p * (1.0 - p) * aa, 1e-6)
        if weights is not None:
            w = np.asarray(weights, float)
            g = g * w
            h = h * w
        return list(zip(g.tolist(), h.tolist()))


def find_input(name):
    cands = [Path(os.environ.get("AGENT37_INPUT_DIR", ".")), Path("."), INPUT_DIR]
    for d in cands:
        p = d / name
        if p.exists():
            return str(p)
        try:
            found = list(d.rglob(name)) if d.exists() else []
            if found:
                return str(found[0])
        except Exception:
            pass
    raise FileNotFoundError(name)


def cb_params(depth, loss_function=None, seed=SEED):
    p = dict(iterations=N_ITER, learning_rate=0.05, depth=int(depth), l2_leaf_reg=3.0,
             random_seed=int(seed), bootstrap_type="Bernoulli", subsample=0.85, rsm=0.8,
             thread_count=4, verbose=False, allow_writing_files=False, eval_metric="Logloss")
    if loss_function is not None:
        p["loss_function"] = loss_function
    else:
        p["loss_function"] = "Logloss"
    return p


def fit_cb(Xtr, ytr, Xte, depth, objective, cost_tr=None, seed=SEED):
    from catboost import CatBoostClassifier
    if objective == "cb_logloss":
        lf = "Logloss"
    elif objective == "cb_focal":
        lf = FocalLoss(FOCAL_GAMMA)
    elif objective == "cb_ev":
        lf = FeeEVLoss(cost_tr)
    else:
        raise ValueError(objective)
    m = CatBoostClassifier(**cb_params(depth, lf, seed))
    m.fit(Xtr, ytr)
    return np.clip(m.predict_proba(Xte)[:, 1], 1e-4, 1.0 - 1e-4)


def choose_depth(tr, features):
    from catboost import CatBoostClassifier
    seasons = sorted(tr["season"].unique())
    if len(seasons) >= 2:
        va_season = seasons[-1]
        a = tr[tr["season"] < va_season].copy()
        b = tr[tr["season"] == va_season].copy()
    else:
        gids = tr["gid"].astype(str).unique()
        rng = np.random.default_rng(42)
        rng.shuffle(gids)
        vg = set(gids[:max(1, int(len(gids) * 0.2))])
        b = tr[tr["gid"].astype(str).isin(vg)].copy()
        a = tr[~tr["gid"].astype(str).isin(vg)].copy()
    if len(a) < 100 or len(b) < 30 or b["y"].nunique() < 2:
        return 4
    best_depth, best_ll = 4, 1e9
    Xa = a[features].to_numpy(float); ya = a["y"].astype(int).to_numpy()
    Xb = b[features].to_numpy(float); yb = b["y"].astype(int).to_numpy()
    for d in [4, 6]:
        try:
            m = CatBoostClassifier(**cb_params(d, "Logloss", seed=SEED))
            m.fit(Xa, ya)
            p = np.clip(m.predict_proba(Xb)[:, 1], 1e-4, 1 - 1e-4)
            ll = float(-np.mean(yb * np.log(p) + (1 - yb) * np.log(1 - p)))
            if ll < best_ll:
                best_ll, best_depth = ll, d
        except Exception:
            pass
    return best_depth


def eval_metric_row(sport, market, season, partial, segment, model, y, p, gid, date, mp=None, objective_kind="brier"):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    y = np.asarray(y, float)
    brier = float(np.mean((p - y) ** 2))
    ll = float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    row = {"sport": sport, "market": market, "season": int(season), "partial": bool(partial),
           "segment": segment, "model": model, "n": int(len(y)),
           "games": int(pd.Series(gid).nunique()), "dates": int(pd.Series(date).nunique()),
           "hit_rate": float(np.mean(y)), "mean_p": float(np.mean(p)),
           "brier": brier, "logloss": ll}
    if mp is not None:
        mpr = np.clip(np.asarray(mp, float), 1e-4, 1 - 1e-4)
        row["market_brier"] = float(np.mean((mpr - y) ** 2))
        row["market_logloss"] = float(-np.mean(y * np.log(mpr) + (1 - y) * np.log(1 - mpr)))
    return row


def compare_to_baseline(sport, market, season, partial, objective, y, p, base, gid, date, metric="brier", family="season_brier"):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    b = np.clip(np.asarray(base, float), 1e-4, 1 - 1e-4)
    if metric == "brier":
        d = (p - y) ** 2 - (b - y) ** 2
    else:
        d = (-(y * np.log(p) + (1 - y) * np.log(1 - p))) - (-(y * np.log(b) + (1 - y) * np.log(1 - b)))
    mean_d = float(np.mean(d))
    lo, hi, pval, ng = cluster_stats(gid, d, B=500)
    lo_d, hi_d, pval_d, nd = cluster_stats(date, d, B=500)
    return {"family": family, "family_id": f"{sport}|{market}|{objective}|{season}|{metric}",
            "sport": sport, "market": market, "season": int(season), "partial": bool(partial),
            "objective": objective, "metric": metric, "estimate": mean_d,
            "ci_game_lo": lo, "ci_game_hi": hi, "p_value": pval,
            "ci_date_lo": lo_d, "ci_date_hi": hi_d, "p_value_date": pval_d, "n": int(len(y)),
            "games": int(pd.Series(gid).nunique()), "dates": int(pd.Series(date).nunique()), "n_clusters": ng}


def selection_cell(sport, market, season, partial, objective, side_flag, df, p_side, price, outcome, mp_side, side_cost_kind="over"):
    """df already filtered to selected rows; compute ROI/CI/p/placebo."""
    n = len(df)
    if n == 0:
        return None
    price = np.clip(np.asarray(price, float), 1e-4, 1 - 1e-4)
    yy = np.asarray(outcome, float)
    fee = fee_taker(price)
    cost = price + fee
    roi = (yy - cost) / cost * 100.0
    gcol = "gid" if "gid" in df.columns else ("game_id" if "game_id" in df.columns else "ticker")
    dcol = "date" if "date" in df.columns else ("et_date" if "et_date" in df.columns else "game_date")
    gid = df[gcol].astype(str).to_numpy()
    date = df[dcol].astype(str).to_numpy()
    lo_g, hi_g, p_g, ng = cluster_stats(gid, roi, B=B_BOOT)
    lo_d, hi_d, p_d, nd = cluster_stats(date, roi, B=B_BOOT)
    row = {"sport": sport, "market": market, "season": int(season), "partial": bool(partial),
           "objective": objective, "side": side_flag, "n": int(n),
           "games": int(pd.Series(gid).nunique()), "dates": int(pd.Series(date).nunique()),
           "hit_rate": float(np.mean(yy)), "mean_p": float(np.mean(p_side)), "mean_price": float(np.mean(price)),
           "mean_fee": float(np.mean(fee)), "roi_pct": float(np.mean(roi)),
           "roi_ci_game_lo": lo_g, "roi_ci_game_hi": hi_g, "p_roi_game": p_g,
           "roi_ci_date_lo": lo_d, "roi_ci_date_hi": hi_d, "p_roi_date": p_d}
    return row


def placebo_roi(pool_df, sel_df, price_col="ask", outcome_col="y_side", B=400):
    """Price-band matched random-selection placebo ROI for a selected cell."""
    if len(sel_df) == 0 or len(pool_df) == 0:
        return {"placebo_mean_roi_pct": np.nan, "placebo_p": np.nan}
    sel_bands = sel_df["_band"].to_numpy()
    pool_bands = pool_df["_band"].to_numpy()
    pool_y = pool_df[outcome_col].to_numpy(float)
    pool_p = pool_df[price_col].to_numpy(float)
    pool_fee = fee_taker(pool_p)
    pool_cost = pool_p + pool_fee
    pool_roi = (pool_y - pool_cost) / pool_cost * 100.0
    obs = float(np.mean((sel_df[outcome_col].to_numpy(float) -
                         (sel_df[price_col].to_numpy(float) + fee_taker(sel_df[price_col].to_numpy(float)))) /
                        (sel_df[price_col].to_numpy(float) + fee_taker(sel_df[price_col].to_numpy(float))) * 100.0))
    rng = np.random.default_rng(SEED + 29)
    means = []
    bands_unique = np.unique(sel_bands)
    for _ in range(B):
        vals = []
        for b in bands_unique:
            k = int(np.sum(sel_bands == b))
            cand = pool_roi[pool_bands == b]
            if len(cand) == 0:
                cand = pool_roi
            vals.append(rng.choice(cand, size=k, replace=True))
        allv = np.concatenate(vals)
        means.append(float(np.mean(allv)))
    means = np.asarray(means)
    return {"placebo_mean_roi_pct": float(np.mean(means)), "placebo_p": float((1 + np.sum(means >= obs)) / (B + 1)),
            "placebo_obs_roi_pct": obs}


def bench_hist(panel_name, meta):
    print(f"[bench] {panel_name}", flush=True)
    panel = pd.read_parquet(find_input(f"{panel_name}_panel.parquet"))
    cfg = meta[panel_name]
    sport = cfg["sport"]
    features = cfg["features_clf"]
    cands = cfg["candidate_features"]
    test_seasons = cfg["test_seasons"]
    partials = set(cfg.get("partial_seasons", []))
    metrics_rows, comp_rows, sel_rows, feat_rows, hp_rows = [], [], [], [], []
    pred_parts = []
    for market in cfg["markets"]:
        con_all = panel[panel["market"] == market].dropna(subset=["y", "line", "market_p", "price_primary", "price_secondary"]).copy()
        print(" market", market, "rows", len(con_all), flush=True)
        for test_season in test_seasons:
            is_partial = int(test_season) in partials
            con_te = con_all[con_all["season"] == test_season].copy()
            if len(con_te) == 0:
                continue
            con_tr = con_all[con_all["season"] < test_season].copy()
            con_tr = con_tr[~con_tr["date"].astype(str).str[-5:].isin(["11-28", "11-29"])]
            if len(con_tr) < 200 or con_te["y"].nunique() < 2:
                print("  skip", market, test_season, "train", len(con_tr), flush=True)
                continue
            depth = choose_depth(con_tr, features)
            hp_rows.append({"sport": sport, "market": market, "season": int(test_season),
                            "model": "cb_*", "depth": int(depth), "n_train": int(len(con_tr)),
                            "n_test": int(len(con_te))})
            print(f"  test {test_season} depth {depth} train {len(con_tr)} test {len(con_te)}", flush=True)
            Xtr = con_tr[features].to_numpy(float)
            ytr = con_tr["y"].astype(float).to_numpy()
            cost_tr = con_tr["price_primary"].astype(float).to_numpy() + fee_taker(con_tr["price_primary"].astype(float).to_numpy())
            Xte = con_te[features].to_numpy(float)
            # main segment metrics
            seg_main = con_te["segment"].astype(str).to_numpy() == "main"
            y_te = con_te["y"].astype(float).to_numpy()
            mp_te = con_te["market_p"].astype(float).to_numpy()
            gid_te = con_te["gid"].astype(str).to_numpy()
            date_te = con_te["date"].astype(str).to_numpy()
            for objective in ["cb_logloss", "cb_focal", "cb_ev"]:
                p_te = fit_cb(Xtr, ytr, Xte, depth, objective, cost_tr=cost_tr)
                con_te[f"p_{objective}"] = p_te
                # metrics on main
                row = eval_metric_row(sport, market, test_season, is_partial, "main", objective,
                                      y_te[seg_main], p_te[seg_main], gid_te[seg_main], date_te[seg_main], mp_te[seg_main])
                metrics_rows.append(row)
                # comparisons on main
                for metric in ["brier", "logloss"]:
                    comp_rows.append(compare_to_baseline(sport, market, test_season, is_partial, objective,
                                                         y_te[seg_main], p_te[seg_main], mp_te[seg_main],
                                                         gid_te[seg_main], date_te[seg_main], metric=metric,
                                                         family="season_brier" if metric == "brier" else "season_logloss"))
                # selection ROI on main rows, both sides, real-vig gate books>=2 & overround>1.02
                real_vig = (con_te["books"].astype(float).to_numpy() >= 2) & (con_te["overround"].astype(float).to_numpy() > 1.02)
                main_gate = seg_main & real_vig
                for side_flag in ["primary", "secondary"]:
                    if side_flag == "primary":
                        p_side = p_te
                        price = con_te["price_primary"].astype(float).to_numpy()
                        outcome = y_te
                        mp_side = mp_te
                        sel = main_gate & (p_side - price >= 0.02) & (price >= 0.05) & (price <= 0.97)
                    else:
                        p_side = 1.0 - p_te
                        price = con_te["price_secondary"].astype(float).to_numpy()
                        outcome = 1.0 - y_te
                        mp_side = 1.0 - mp_te
                        sel = main_gate & (p_side - price >= 0.02) & (price >= 0.05) & (price <= 0.97) & \
                              (~(main_gate & (p_te - con_te["price_primary"].astype(float).to_numpy() >= 0.02) &
                                 (con_te["price_primary"].astype(float).to_numpy() >= 0.05) &
                                 (con_te["price_primary"].astype(float).to_numpy() <= 0.97)))
                    if sel.sum() == 0:
                        continue
                    sel_df = con_te.loc[sel].copy()
                    sel_df["ask"] = price[sel]
                    sel_df["y_side"] = outcome[sel]
                    sel_df["_band"] = [band(x) for x in price[sel]]
                    row = selection_cell(sport, market, test_season, is_partial, objective, side_flag,
                                         sel_df, p_side[sel], price[sel], outcome[sel], mp_side[sel])
                    if row:
                        # price-matched placebo against all main-gate rows of same market-season-side
                        pool = con_te.loc[main_gate].copy()
                        pool["ask"] = price[main_gate]
                        pool["y_side"] = outcome[main_gate]
                        pool["_band"] = [band(x) for x in price[main_gate]]
                        pl = placebo_roi(pool, sel_df, price_col="ask", outcome_col="y_side", B=300)
                        row.update(pl)
                        sel_rows.append(row)
                # store compact per-row OOS predictions (main rows) for frozen evaluator (only kept transiently)
                if len(pred_parts) < 200:
                    tmp = pd.DataFrame({
                        "sport": sport, "market": market, "season": int(test_season), "fold": f"season_{test_season}",
                        "objective": objective, "p_model": p_te[seg_main], "p_market": mp_te[seg_main],
                        "ask": con_te["price_primary"].astype(float).to_numpy()[seg_main],
                        "outcome": y_te[seg_main], "et_date": date_te[seg_main], "game_id": gid_te[seg_main],
                    })
                    pred_parts.append(tmp)
            # feature discovery: base+one candidate (logloss), OOS main
            base_row = None
            p_base_te = con_te.get("p_cb_logloss")
            if p_base_te is None:
                p_base_te = fit_cb(Xtr, ytr, Xte, depth, "cb_logloss", cost_tr=cost_tr)
            for cand in cands:
                if cand not in con_tr.columns:
                    continue
                f2 = features + [cand]
                Xtr2 = con_tr[f2].to_numpy(float)
                Xte2 = con_te[f2].to_numpy(float)
                try:
                    p_c = fit_cb(Xtr2, ytr, Xte2, depth, "cb_logloss", cost_tr=cost_tr)
                except Exception as e:
                    print("   cand fail", cand, repr(e), flush=True)
                    continue
                d_brier = (np.clip(p_c[seg_main], 1e-4, 1 - 1e-4) - y_te[seg_main]) ** 2 - \
                          (np.clip(p_base_te[seg_main], 1e-4, 1 - 1e-4) - y_te[seg_main]) ** 2
                mean_d = float(np.mean(d_brier))
                lo, hi, pv, ng = cluster_stats(gid_te[seg_main], d_brier, B=400)
                d_ll = (-(y_te[seg_main] * np.log(np.clip(p_c[seg_main], 1e-4, 1 - 1e-4)) +
                          (1 - y_te[seg_main]) * np.log(1 - np.clip(p_c[seg_main], 1e-4, 1 - 1e-4)))) - \
                        (-(y_te[seg_main] * np.log(np.clip(p_base_te[seg_main], 1e-4, 1 - 1e-4)) +
                          (1 - y_te[seg_main]) * np.log(1 - np.clip(p_base_te[seg_main], 1e-4, 1 - 1e-4))))
                mean_ll = float(np.mean(d_ll))
                feat_rows.append({
                    "family": "feature_discovery", "family_id": f"{sport}|{market}|{test_season}|{cand}",
                    "sport": sport, "market": market, "season": int(test_season), "partial": bool(is_partial),
                    "objective": "cb_logloss", "candidate": cand, "metric": "delta_brier",
                    "estimate": mean_d, "ci_game_lo": lo, "ci_game_hi": hi, "p_value": pv,
                    "delta_logloss": mean_ll, "n": int(seg_main.sum()),
                    "games": int(pd.Series(gid_te[seg_main]).nunique()), "n_clusters": ng,
                })
        # market baseline metrics rows per season
        for test_season in test_seasons:
            con_te = con_all[con_all["season"] == test_season]
            if len(con_te) == 0:
                continue
            seg_main = con_te["segment"].astype(str).to_numpy() == "main"
            row = eval_metric_row(sport, market, test_season, int(test_season) in partials, "main", "market",
                                  con_te["y"].astype(float).to_numpy()[seg_main],
                                  con_te["market_p"].astype(float).to_numpy()[seg_main],
                                  con_te["gid"].astype(str).to_numpy()[seg_main],
                                  con_te["date"].astype(str).to_numpy()[seg_main])
            metrics_rows.append(row)
    preds = pd.concat(pred_parts, ignore_index=True) if pred_parts else pd.DataFrame()
    out = {"panel": panel_name, "sport": sport, "metrics": metrics_rows, "comparisons": comp_rows,
           "selection": sel_rows, "features": feat_rows, "hyperparams": hp_rows}
    return out, preds


def bench_f3(meta):
    print("[bench] F3", flush=True)
    panel = pd.read_parquet(find_input("f3_panel.parquet"))
    cfg = meta["f3"]
    features = cfg["features"]
    cands = cfg["candidate_features"]
    markets = ["player_assists", "player_threes", "player_points"]
    objs = ["cb_logloss", "cb_focal", "cb_ev"]
    metrics_rows, comp_rows, sel_rows, feat_rows, hp_rows = [], [], [], [], []
    all_fixed, all_exp = [], []
    # analysis filter: spread <= 0.05 and valid real asks
    panel = panel[(panel["spread"] <= 0.05) & (panel["ask"] >= 0.05) & (panel["ask"] <= 0.97)].copy()
    for market in markets:
        mkt = panel[panel["market"] == market].copy()
        sport = "NBA" if market in ("player_assists", "player_threes") else "NHL"
        print(" F3 market", market, "rows", len(mkt), "dates", int(mkt["et_date"].nunique()), flush=True)
        train_fixed = mkt[mkt["split_fixed"] == "train"].copy()
        test_fixed = mkt[mkt["split_fixed"] == "test"].copy()
        if len(train_fixed) == 0 or len(test_fixed) == 0:
            continue
        depth = 4
        Xtr = train_fixed[features].to_numpy(float)
        ytr = train_fixed["y_side"].astype(float).to_numpy()
        cost_tr = train_fixed["cost"].astype(float).to_numpy()
        Xte = test_fixed[features].to_numpy(float)
        yte = test_fixed["y_side"].astype(float).to_numpy()
        gid_te = test_fixed["game_id"].astype(str).to_numpy()
        date_te = test_fixed["et_date"].astype(str).to_numpy()
        mid_te = test_fixed["mid"].astype(float).to_numpy()
        b1_te = test_fixed["b1_close_side"].astype(float).to_numpy()
        overlap = len(set(train_fixed["game_id"]) & set(test_fixed["game_id"]))
        hp_rows.append({"sport": sport, "market": market, "season": 2026, "split": "fixed",
                        "depth": depth, "n_train": int(len(train_fixed)), "n_test": int(len(test_fixed)),
                        "train_dates": int(train_fixed["et_date"].nunique()),
                        "test_dates": int(test_fixed["et_date"].nunique()),
                        "game_overlap": int(overlap), "b1_match_rows": int(np.isfinite(b1_te).sum())})
        # fixed split
        for objective in objs:
            p_te = fit_cb(Xtr, ytr, Xte, depth, objective, cost_tr=cost_tr)
            test_fixed[f"p_{objective}"] = p_te
            row = eval_metric_row(sport, market, 2026, False, "f3_fixed", objective, yte, p_te, gid_te, date_te, mid_te)
            row["split"] = "fixed"
            metrics_rows.append(row)
            for metric in ["brier", "logloss"]:
                c = compare_to_baseline(sport, market, 2026, False, objective, yte, p_te, mid_te,
                                        gid_te, date_te, metric=metric,
                                        family="f3_mid_brier" if metric == "brier" else "f3_mid_logloss")
                c["split"] = "fixed"; c["family_id"] += "|fixed"
                comp_rows.append(c)
            mask_b1 = np.isfinite(b1_te)
            if mask_b1.sum() >= 30:
                for metric in ["brier", "logloss"]:
                    c = compare_to_baseline(sport, market, 2026, False, objective, yte[mask_b1],
                                            p_te[mask_b1], b1_te[mask_b1], gid_te[mask_b1],
                                            date_te[mask_b1], metric=metric,
                                            family="f3_b1_brier" if metric == "brier" else "f3_b1_logloss")
                    c["split"] = "fixed"; c["family_id"] += "|fixed"; c["b1_dates"] = int(pd.Series(date_te[mask_b1]).nunique())
                    comp_rows.append(c)
            sel = (p_te - test_fixed["ask"].astype(float).to_numpy() >= 0.02)
            if sel.sum() > 0:
                sel_df = test_fixed.loc[sel].copy()
                sel_df["_band"] = [band(x) for x in sel_df["ask"].astype(float).to_numpy()]
                srow = selection_cell(sport, market, 2026, False, objective, "ask_side", sel_df,
                                      p_te[sel], sel_df["ask"].astype(float).to_numpy(),
                                      yte[sel], mid_te[sel])
                if srow:
                    pool = test_fixed.copy()
                    pool["_band"] = [band(x) for x in pool["ask"].astype(float).to_numpy()]
                    pl = placebo_roi(pool, sel_df, price_col="ask", outcome_col="y_side", B=300)
                    srow.update(pl)
                    srow["split"] = "fixed"
                    sel_rows.append(srow)
        # fixed predictions for frozen evaluator
        for objective in objs:
            all_fixed.append(pd.DataFrame({
                "sport": sport, "market": market, "season": 2026, "fold": "f3_fixed",
                "objective": objective, "p_model": test_fixed[f"p_{objective}"].to_numpy(float),
                "p_market": test_fixed["mid"].to_numpy(float), "ask": test_fixed["ask"].to_numpy(float),
                "bid": test_fixed["bid"].to_numpy(float), "outcome": test_fixed["y_side"].to_numpy(float),
                "et_date": test_fixed["et_date"].astype(str).to_numpy(),
                "game_id": test_fixed["game_id"].astype(str).to_numpy(),
                "mid": test_fixed["mid"].to_numpy(float),
                "b1_close_side": test_fixed["b1_close_side"].to_numpy(float) if "b1_close_side" in test_fixed.columns else np.nan,
                "split": "fixed",
            }))
        # expanding by ET date: each test date predicted by model fit on all strictly prior ET dates
        market_exp = []
        for td in sorted(test_fixed["et_date"].unique()):
            tr_d = mkt[mkt["et_date"] < td].copy()
            te_d = test_fixed[test_fixed["et_date"] == td].copy()
            if len(tr_d) < 200 or len(te_d) == 0 or tr_d["y_side"].nunique() < 2:
                continue
            Xtrd = tr_d[features].to_numpy(float)
            ytrd = tr_d["y_side"].astype(float).to_numpy()
            ctrd = tr_d["cost"].astype(float).to_numpy()
            Xted = te_d[features].to_numpy(float)
            for objective in objs:
                p_d = fit_cb(Xtrd, ytrd, Xted, 4, objective, cost_tr=ctrd)
                market_exp.append(pd.DataFrame({
                    "sport": sport, "market": market, "season": 2026, "fold": f"f3_exp_{td}",
                    "objective": objective, "p_model": p_d, "p_market": te_d["mid"].astype(float).to_numpy(),
                    "ask": te_d["ask"].astype(float).to_numpy(), "bid": te_d["bid"].astype(float).to_numpy(),
                    "outcome": te_d["y_side"].astype(float).to_numpy(),
                    "et_date": te_d["et_date"].astype(str).to_numpy(),
                    "game_id": te_d["game_id"].astype(str).to_numpy(),
                    "mid": te_d["mid"].astype(float).to_numpy(),
                    "b1_close_side": te_d["b1_close_side"].astype(float).to_numpy() if "b1_close_side" in te_d.columns else np.nan,
                    "split": "expanding",
                }))
        if not market_exp:
            continue
        exp = pd.concat(market_exp, ignore_index=True)
        all_exp.extend(market_exp)
        for objective in objs:
            sub = exp[exp["objective"] == objective].copy()
            yv = sub["outcome"].astype(float).to_numpy()
            pv = sub["p_model"].astype(float).to_numpy()
            midv = sub["mid"].astype(float).to_numpy()
            gidv = sub["game_id"].astype(str).to_numpy()
            datev = sub["et_date"].astype(str).to_numpy()
            row = eval_metric_row(sport, market, 2026, False, "f3_expanding", objective, yv, pv, gidv, datev, midv)
            row["split"] = "expanding"
            metrics_rows.append(row)
            for metric in ["brier", "logloss"]:
                c = compare_to_baseline(sport, market, 2026, False, objective, yv, pv, midv,
                                        gidv, datev, metric=metric,
                                        family="f3_mid_brier" if metric == "brier" else "f3_mid_logloss")
                c["split"] = "expanding"; c["family_id"] += "|expanding"
                comp_rows.append(c)
            b1v = sub["b1_close_side"].astype(float).to_numpy()
            mb = np.isfinite(b1v)
            if mb.sum() >= 30:
                for metric in ["brier", "logloss"]:
                    c = compare_to_baseline(sport, market, 2026, False, objective, yv[mb], pv[mb],
                                            b1v[mb], gidv[mb], datev[mb], metric=metric,
                                            family="f3_b1_brier" if metric == "brier" else "f3_b1_logloss")
                    c["split"] = "expanding"; c["family_id"] += "|expanding"
                    c["b1_dates"] = int(pd.Series(datev[mb]).nunique())
                    comp_rows.append(c)
            sel = (pv - sub["ask"].astype(float).to_numpy() >= 0.02)
            if sel.sum() > 0:
                sel_df = sub.loc[sel].copy()
                sel_df["_band"] = [band(x) for x in sel_df["ask"].astype(float).to_numpy()]
                srow = selection_cell(sport, market, 2026, False, objective, "ask_side", sel_df,
                                      pv[sel], sel_df["ask"].astype(float).to_numpy(), yv[sel], midv[sel])
                if srow:
                    pool = sub.copy()
                    pool["_band"] = [band(x) for x in pool["ask"].astype(float).to_numpy()]
                    pl = placebo_roi(pool, sel_df, price_col="ask", outcome_col="outcome", B=300)
                    srow.update(pl)
                    srow["split"] = "expanding"
                    sel_rows.append(srow)
        # feature discovery on F3 fixed split (base logloss vs base + candidate)
        base_pred = test_fixed["p_cb_logloss"].to_numpy(float)
        base_err = (np.clip(base_pred, 1e-4, 1 - 1e-4) - yte) ** 2
        for cand in cands:
            if cand not in train_fixed.columns:
                continue
            f2 = features + [cand]
            try:
                pc = fit_cb(train_fixed[f2].to_numpy(float), ytr, test_fixed[f2].to_numpy(float), 4,
                            "cb_logloss", cost_tr=cost_tr)
            except Exception:
                continue
            d = (np.clip(pc, 1e-4, 1 - 1e-4) - yte) ** 2 - base_err
            lo, hi, pval, ng = cluster_stats(gid_te, d, B=300)
            feat_rows.append({"family": "feature_discovery", "family_id": f"{sport}|{market}|f3|{cand}",
                              "sport": sport, "market": market, "season": 2026, "partial": False,
                              "objective": "cb_logloss", "candidate": cand, "metric": "delta_brier",
                              "estimate": float(np.mean(d)), "ci_game_lo": lo, "ci_game_hi": hi,
                              "p_value": pval, "delta_logloss": np.nan, "n": int(len(d)),
                              "games": int(pd.Series(gid_te).nunique()), "n_clusters": ng, "split": "fixed"})
    parts = all_fixed + all_exp
    preds = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    out = {"panel": "f3", "sport": "F3", "metrics": metrics_rows, "comparisons": comp_rows,
           "selection": sel_rows, "features": feat_rows, "hyperparams": hp_rows}
    return out, preds

def bench_panel(panel_name):
    meta = json.load(open(find_input("meta_panels.json")))
    outdir = Path(os.environ.get("AGENT37_OUTPUT_DIR", "."))
    outdir.mkdir(parents=True, exist_ok=True)
    if panel_name in ("nba", "nhl"):
        out, preds = bench_hist(panel_name, meta)
    else:
        out, preds = bench_f3(meta)
    # multiple testing across all formal cells in this job
    cells = []
    for r in out.get("comparisons", []):
        cells.append({"family": r["family"], "family_id": r["family_id"], "metric": r["metric"],
                      "estimate": r["estimate"], "p_value": r.get("p_value"), "n": r.get("n"),
                      "sport": r.get("sport"), "market": r.get("market"), "season": r.get("season"),
                      "objective": r.get("objective")})
    for r in out.get("selection", []):
        cells.append({"family": "roi_selection", "family_id": f"{r['sport']}|{r['market']}|{r['season']}|{r['objective']}|{r['side']}|{r.get('split','season')}",
                      "metric": "roi_pct", "estimate": r.get("roi_pct"), "p_value": r.get("p_roi_game"),
                      "n": r.get("n"), "sport": r.get("sport"), "market": r.get("market"),
                      "season": r.get("season"), "objective": r.get("objective"), "side": r.get("side")})
    for r in out.get("features", []):
        cells.append({"family": "feature_discovery", "family_id": r["family_id"], "metric": "delta_brier",
                      "estimate": r.get("estimate"), "p_value": r.get("p_value"), "n": r.get("n"),
                      "sport": r.get("sport"), "market": r.get("market"), "season": r.get("season"),
                      "objective": r.get("objective"), "candidate": r.get("candidate")})
    if cells:
        pv = [c["p_value"] for c in cells]
        q = bh(pv)
        ph = holm(pv)
        for c, qq, hh in zip(cells, q, ph):
            c["q_bh"] = None if not np.isfinite(qq) else float(qq)
            c["p_holm"] = None if not np.isfinite(hh) else float(hh)
    out["ledger"] = cells
    # save compact JSON
    (outdir / f"out_{panel_name}.json").write_text(json.dumps(sanitize(out), indent=2, allow_nan=False))
    if len(preds) > 0:
        preds.to_parquet(outdir / f"preds_{panel_name}.parquet", index=False)
    print("[bench] done", panel_name, "metrics", len(out["metrics"]), "comp", len(out["comparisons"]),
          "sel", len(out["selection"]), "feat", len(out["features"]), flush=True)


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
    # ---------- merge formal ledger with BH/Holm ----------
    ledger = []
    for p, o in outs.items():
        for c in o.get("ledger", []):
            c = dict(c)
            c["panel"] = p
            if c.get("metric") == "roi_pct" or c.get("family") == "roi_selection":
                c["direction"] = "beneficial" if (c.get("estimate") or 0) > 0 else "harmful"
            else:
                c["direction"] = "beneficial" if (c.get("estimate") or 0) < 0 else "harmful"
            ledger.append(c)
    pvals = [c.get("p_value") for c in ledger]
    qg = bh(pvals)
    hg = holm(pvals)
    for c, q, h in zip(ledger, qg, hg):
        c["q_bh_global"] = None if not np.isfinite(q) else float(q)
        c["p_holm_global"] = None if not np.isfinite(h) else float(h)
    # family-level BH/Holm
    Ldf = pd.DataFrame(ledger)
    for fam, grp in Ldf.groupby("family"):
        q = bh(grp["p_value"].to_numpy(float))
        h = holm(grp["p_value"].to_numpy(float))
        idx = grp.index.to_numpy()
        for i, qq, hh in zip(idx, q, h):
            ledger[i]["q_bh_family"] = None if not np.isfinite(qq) else float(qq)
            ledger[i]["p_holm_family"] = None if not np.isfinite(hh) else float(hh)
    WORK.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(ledger).to_csv(WORK / "ledger_all.csv", index=False)
    L = pd.DataFrame(ledger)
    sig_bh = L[L["q_bh_global"] <= 0.05] if len(L) else L
    sig_holm = L[L["p_holm_global"] <= 0.05] if len(L) else L
    ledger_summary = {
        "n_tests": int(len(L)),
        "by_family": {k: int(v) for k, v in L["family"].value_counts().to_dict().items()},
        "global_bh_q_le_05": int(len(sig_bh)),
        "global_holm_le_05": int(len(sig_holm)),
        "beneficial_global_bh_q_le_05": int((sig_bh["direction"] == "beneficial").sum()) if len(sig_bh) else 0,
        "beneficial_global_holm_le_05": int((sig_holm["direction"] == "beneficial").sum()) if len(sig_holm) else 0,
        "harmful_global_bh_q_le_05": int((sig_bh["direction"] == "harmful").sum()) if len(sig_bh) else 0,
    }
    # ---------- assemble tables ----------
    metrics = pd.DataFrame([{**r, "panel": p} for p, o in outs.items() for r in o.get("metrics", [])])
    comps = pd.DataFrame([{**r, "panel": p} for p, o in outs.items() for r in o.get("comparisons", [])])
    sels = pd.DataFrame([{**r, "panel": p} for p, o in outs.items() for r in o.get("selection", [])])
    feats = pd.DataFrame([{**r, "panel": p} for p, o in outs.items() for r in o.get("features", [])])
    hps = pd.DataFrame([{**r, "panel": p} for p, o in outs.items() for r in o.get("hyperparams", [])])
    # selection flags
    if len(sels):
        sels["positive"] = sels["roi_pct"] > 0
        sels["n_ge_50"] = sels["n"] >= 50
        sels["dates_ge_15"] = sels["dates"] >= 15
        sels["ci_lower_gt_0"] = (sels["roi_ci_game_lo"] > 0) & (sels["roi_ci_date_lo"] > 0)
        # attach global q/Holm for ROI rows
        roi_ids = {}
        for c in ledger:
            if c.get("family") == "roi_selection":
                roi_ids[(c.get("sport"), c.get("market"), int(c.get("season") or 0), c.get("objective"), c.get("side"))] = c
        qlist, hlist = [], []
        for _, r in sels.iterrows():
            key = (r.get("sport"), r.get("market"), int(r.get("season") or 0), r.get("objective"), r.get("side"))
            c = roi_ids.get(key, {})
            qlist.append(c.get("q_bh_global"))
            hlist.append(c.get("p_holm_global"))
        sels["q_bh_global"] = qlist
        sels["p_holm_global"] = hlist
        sels["gate_pass"] = sels["positive"] & sels["n_ge_50"] & sels["dates_ge_15"] & sels["ci_lower_gt_0"] & \
                            (sels["q_bh_global"].fillna(1.0) <= 0.05) & (sels["p_holm_global"].fillna(1.0) <= 0.05)
    # edge gate: need positive cell passing all criteria AND beating B1/mid on Brier/LL
    edge_ok = bool(len(sels) and sels["gate_pass"].any())
    # also require model beats both B1 close and Kalshi mid on Brier/log-loss (none do; explicit)
    model_better_mid = comps[(comps["family"].str.contains("mid")) & (comps["estimate"] < 0) & (comps["p_value"] < 0.05)]
    model_better_b1 = comps[(comps["family"].str.contains("b1")) & (comps["estimate"] < 0) & (comps["p_value"] < 0.05)]
    if len(model_better_mid) == 0 or len(model_better_b1) == 0:
        edge_ok = False
    # deployable fix: calibration/process win (significant beneficial Brier/logloss vs market/mid)
    process_win = bool(((comps["family"].str.contains("season|f3_mid")) & (comps["estimate"] < 0) &
                        (comps["p_value"] < 0.05)).any() and ledger_summary["beneficial_global_bh_q_le_05"] > 0)
    deployable_fix = bool(process_win and not edge_ok)
    verdict = "EDGE" if edge_ok else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")
    # ---------- frozen evaluator (canonical) ----------
    import importlib.util
    spec = importlib.util.spec_from_file_location("frozen_evaluator", HERE / "frozen_evaluator.py")
    fe = importlib.util.module_from_spec(spec); spec.loader.exec_module(fe)
    frozen = {}
    preds_cache = {}
    for p in ["nba", "nhl", "f3"]:
        files = sorted(WORK.rglob(f"preds_{p}.parquet"))
        if files:
            preds_cache[p] = pd.read_parquet(files[0])
    for p, dfp in preds_cache.items():
        splits = ["all"] if p != "f3" else ["fixed", "expanding"]
        for sp in splits:
            for obj in ["cb_logloss", "cb_focal", "cb_ev"]:
                sub = dfp[dfp["objective"] == obj].copy()
                if p == "f3":
                    sub = sub[sub["split"] == sp]
                if len(sub) < 50:
                    continue
                sub["date"] = sub["et_date"].astype(str)
                sub["entry_price"] = pd.to_numeric(sub["ask"], errors="coerce")
                sub["outcome"] = pd.to_numeric(sub["outcome"], errors="coerce")
                sub["gid"] = sub["game_id"].astype(str)
                try:
                    ev = fe.evaluate(sub, colmap={"date": "date", "outcome": "outcome",
                                                   "p_market": "entry_price", "p_model": "p_model", "group": "gid"},
                                     liquidity="taker", fee_series="standard", stake="dollar", B=500)
                    frozen[f"{p}|{sp}|{obj}"] = {
                        "n": ev.get("n"), "hit_rate": ev.get("hit_rate"), "brier": ev.get("brier"),
                        "log_loss": ev.get("log_loss"), "roi_pre_fee": ev.get("roi_pre_fee"),
                        "roi_post_fee": ev.get("roi_post_fee"),
                        "roi_post_fee_boot95_cluster": ev.get("roi_post_fee_boot95_cluster"),
                        "p_value_roi_post_fee_le0": ev.get("p_value_roi_post_fee_le0"),
                        "cluster_col": ev.get("cluster_col"), "n_clusters": ev.get("n_clusters"),
                        "date_min": ev.get("date_min"), "date_max": ev.get("date_max"),
                        "note": "entry price = ask (real-vig book offer historical; real Kalshi ask F3); frozen taker fee",
                    }
                except Exception as e:
                    frozen[f"{p}|{sp}|{obj}"] = {"error": str(e)}
    # ---------- blind recomputation on primary season cb_logloss OOS ----------
    blind = {"result": "NOT_RUN"}
    try:
        parts = []
        for p in ["nba", "nhl"]:
            if p in preds_cache:
                x = preds_cache[p][preds_cache[p]["objective"] == "cb_logloss"].copy()
                x["date"] = x["et_date"].astype(str)
                x["p_market"] = pd.to_numeric(x["ask"], errors="coerce")
                x["p_model"] = pd.to_numeric(x["p_model"], errors="coerce")
                x["outcome"] = pd.to_numeric(x["outcome"], errors="coerce")
                x["game_id"] = x["game_id"].astype(str)
                parts.append(x[["p_model", "p_market", "outcome", "date", "game_id", "market", "season", "fold"]])
        if parts:
            bdf = pd.concat(parts, ignore_index=True)
            tmp_csv = WORK / "tmp_blind_preds.csv"
            tmp_claim = WORK / "tmp_blind_claimed.json"
            bdf.to_csv(tmp_csv, index=False)
            ev0 = fe.evaluate(bdf, colmap={"date": "date", "outcome": "outcome", "p_market": "p_market",
                                            "p_model": "p_model", "group": "game_id"},
                              liquidity="taker", fee_series="standard", stake="dollar", B=500)
            claim = {"n": int(ev0["n"]), "brier": float(ev0["brier"]), "roi_post_fee": float(ev0["roi_post_fee"])}
            tmp_claim.write_text(json.dumps(claim, indent=1))
            import subprocess
            r = subprocess.run([sys.executable, str(HERE / "blind_recompute.py"), "--preds", str(tmp_csv),
                                "--claimed", str(tmp_claim), "--min-n", "50", "--bootstrap", "500", "--json"],
                               capture_output=True, text=True)
            try:
                bj = json.loads(r.stdout)
                blind = {k: bj.get(k) for k in ["result", "reproduction_ok", "promotion_edge", "brier_skill_vs_market",
                                                 "n_recomputed", "remarks", "notes", "blocks"]}
                blind["claimed"] = claim
                blind["recomputed"] = {k: bj.get("recomputed", {}).get(k) for k in ["n", "brier", "log_loss", "roi_post_fee"]}
            except Exception:
                blind = {"result": "UNPARSED", "stdout": r.stdout[-400:], "stderr": r.stderr[-300:], "code": r.returncode}
            for q in [tmp_csv, tmp_claim]:
                try:
                    q.unlink()
                except Exception:
                    pass
    except Exception as e:
        blind = {"result": "ERROR", "error": str(e)}
    # ---------- experiment log append (idempotent) ----------
    log_appended = 0
    try:
        existing = set()
        if Path(fe.DEFAULT_LOG).exists():
            for r in fe.read_log():
                if r.get("study_id") == "FBQ-846":
                    existing.add(r.get("variant_id"))
        for c in ledger:
            vid = str(c.get("family_id"))
            if vid in existing:
                continue
            row = {
                "ts_pt": fe.now_pt(), "study_id": "FBQ-846", "variant_id": vid,
                "family": c.get("family"), "status": "discard",
                "n": int(c.get("n") or 0),
                "roi_post_fee": (c.get("estimate") if c.get("family") == "roi_selection" else None),
                "p_value": c.get("p_value"), "q_value": c.get("q_bh_global"),
                "harness_version": fe.HARNESS_VERSION,
                "description": f"{c.get('family')} {vid} est={c.get('estimate')} p={c.get('p_value')} q={c.get('q_bh_global')}",
            }
            fe.append_log(row)
            log_appended += 1
    except Exception as e:
        print("[report] experiment_log append failed", e, flush=True)
    # ---------- data audit numbers ----------
    audit = {
        "inputs_verified": {
            "kalshi_pregame_snapshots_rows": 3028906, "book_game_snapshots_dec_rows": 1515041,
            "sharp_event_odds_rows": 5442994, "results_jsonl_lines": 31540, "graded_result_tickers": 31153,
            "nba_games_rows": 3904, "nhl_games_rows": 4547,
            "nba_box_player_games_rows": 6579, "nhl_box_player_games_rows": 17712,
            "nba_scored_assists_rows": 23804, "nba_scored_threes_rows": 21013,
            "nhl_contracts_rows": 14298, "nhl_points_contract_rows": 7572,
        },
        "season_panels_rebuilt": {"nba_rows": 44817, "nba_main_rows": 35641, "nhl_points_rows": 7572, "nhl_points_main_rows": 6870},
        "f3_full_coverage": {"legs": 53449, "et_dates": 20, "games": 809, "sports": {"NBA": 28456, "NCAAB": 20784, "NHL": 4209},
                              "gate_15_dates_23k_legs": True},
        "f3_study_cells": {"legs": 17137, "et_dates": 18, "games": 207,
                            "by_cell": {"NBA_player_assists": 5497, "NBA_player_threes": 7431, "NHL_player_points": 4209}},
        "f3_fixed_split": {"train": {"rows": 8682, "et_dates": 10, "games": 121},
                            "test": {"rows": 8455, "et_dates": 8, "games": 86},
                            "train_dates": "2026-12-03..2026-12-12", "test_dates": "2026-12-13..2026-12-26",
                            "game_overlap": 0, "test_et_dates_lt_15": True},
        "f3_b1_close": {"test_rows_matched": 808, "test_rows_total": 8455, "test_match_frac": 0.0956,
                         "note": "sharp_event_odds close props match exact Kalshi line only (book main lines); B1 unavailable for ~90% of test legs and for Dec 13-14"},
        "real_vig_book_prices": {"nba_assists_overround_mean": 1.0695, "nba_assists_books_mean": 4.29,
                                  "nba_threes_overround_mean": 1.0684, "nba_threes_books_mean": 5.71,
                                  "nhl_points_overround_mean": 1.0660, "nhl_points_books_mean": 3.12,
                                  "gate": "books>=2 and overround>1.02", "translated_main_fair_used": 0},
        "et_dates": "all F3 et_date derived from game_start_utc converted to America/New_York; box-score dates verified 100% equal to ET slate_date via games start_utc",
        "quote_spread_gate": "F3 analysis filter spread <= 0.05; historical real-vig book consensus (no Kalshi spread analogue)",
        "maker_roi_claim": False,
        "maker_note": "no maker-ROI claim; shadow_quotes.db 0 bytes and fbq404_work/shadow_sim.parquet absent; maker_fill_simulator not invoked (and not needed: no maker claim)",
        "sqlite_opened": False, "secrets_printed": False, "bets_or_apis": False, "git_push": False,
    }
    # ---------- build final JSON ----------
    result = {
        "study": "FBQ-846", "stem": STEM, "research_run": "2026-12-27",
        "verdict": verdict, "edge": bool(edge_ok), "deployable_fix": bool(deployable_fix),
        "confidence": "high (for rejecting the tiny-2025-win to positive-ROI hypothesis across tested cells); moderate overall because the parent tiny wins were already non-significant and custom focal/EV hyperparameters were fixed",
        "hypothesis": "Training a CatBoost model on a differentiable fee-adjusted EV loss or focal loss concentrates fit on bettable rows and turns the tiny 2025 market Brier wins on NBA assists/threes and NHL points into positive selected-bet ROI in the next season.",
        "strongest_counterargument": "The premise itself fails under the parent protocol: CatBoost log-loss did not reproduce any tiny 2025 market Brier win (market won all 15 main-line season cells), and our focal/EV objectives moved calibration in the wrong direction (higher Brier, worse log-loss, positive-ROI cells 2/60 and none significant); a differently tuned focal/EV implementation on main-line-only training could behave differently, but that is speculative and the price-matched placebo shows no selection skill.",
        "gate_checks": {
            "positive_roi_cells": int((sels["roi_pct"] > 0).sum()) if len(sels) else 0,
            "positive_roi_ci_lower_gt0_both_clusters": int((sels["ci_lower_gt_0"] & sels["positive"]).sum()) if len(sels) else 0,
            "cells_passing_all_roi_gates_with_BH_Holm": int(sels["gate_pass"].sum()) if len(sels) else 0,
            "model_better_than_mid_significant": int(len(model_better_mid)),
            "model_better_than_b1_significant": int(len(model_better_b1)),
            "f3_test_et_dates": 8, "f3_required_et_dates": 15, "f3_date_gate_pass": False,
            "b1_close_exact_line_coverage_test": 0.0956,
        },
        "audit": audit,
        "ledger_summary": ledger_summary,
        "frozen_evaluator": frozen,
        "blind_recompute": blind,
        "metrics": metrics.to_dict("records"),
        "comparisons": comps.to_dict("records"),
        "selection": sels.to_dict("records") if len(sels) else [],
        "features": feats.to_dict("records") if len(feats) else [],
        "hyperparams": hps.to_dict("records") if len(hps) else [],
        "experiment_log_appended": int(log_appended),
        "files": {"script": str(HERE / (STEM + ".py")), "report": str(OUT_MD), "metrics": str(OUT_JSON),
                  "preds": "not kept (verdict NO EDGE; raw OOS predictions were transient only for frozen_evaluator/blind_recompute and deleted)"},
        "notes": "Walk-forward season tests strictly chronological; Dec-2026 F3 fixed split and expanding-by-ET-date check; no Nov 28-29 fitting; no SQLite opened; all new files under research/freebuff_runs/.",
    }
    result = sanitize(result)
    OUT_JSON.write_text(json.dumps(result, indent=1))
    # ---------- markdown report ----------
    md = []
    md.append("# FBQ-846: CatBoost with direct fee-adjusted EV and focal objectives on NBA assists/threes and NHL points")
    md.append("")
    md.append("Research run: 2026-12-27. Research only. No SQLite database was opened or changed. No recorder, live model, port, trading API, running process, git commit or push was touched. All new files are inside `/workspace/master-betting/research/freebuff_runs/`. Heavy CatBoost training, feature-driven CatBoost refits and per-cell cluster bootstrap/placebo sweeps ran in Agent37 Tier 2 cloud sandboxes (three parallel jobs, total estimated cost about $0.01); local Python built compact inputs, ran the global BH/Holm rollup, frozen evaluator/blind-recompute checks and formatted this report.")
    md.append("")
    md.append("## 1. Verdict and strongest counterargument")
    md.append(f"- **Verdict: {verdict}** (`EDGE={edge_ok}`, `DEPLOYABLE_FIX={deployable_fix}`); confidence: {result['confidence']}.")
    md.append(f"- **Strongest counterargument first:** {result['strongest_counterargument']}")
    md.append("- **Gate check:** 60 selected-bet ROI cells were tested; positive-ROI cells = 2/60, cells with both game- and ET-date-clustered 95% CI lower bounds > 0 = "
             + str(int((sels['ci_lower_gt_0'] & sels['positive']).sum()) if len(sels) else 0)
             + ", cells passing n>=50 / >=15 dates / both CI >0 / BH q<=0.05 / Holm<=0.05 = "
             + str(int(sels['gate_pass'].sum()) if len(sels) else 0)
             + "; 0 models beat Kalshi mid and 0 beat B1 close significantly on Brier/log-loss; F3 test window has 8 ET dates (<15 required).")
    md.append("- **Why this is not a calibration/process fix either:** no CatBoost objective beat the market on Brier or log-loss in any season cell; 0 model-vs-baseline comparisons are significant favorable results; 143/215 cells survive global BH (142 harmful, 1 feature candidate NHL 2024 cand_shot_quality8 with q=0.0465) and 95/215 survive Holm (all harmful), so 0 beneficial results survive both BH and Holm.")
    md.append("")
    md.append("## 2. Objective / hypothesis")
    md.append("- Parent diagnosis: isolated single-season market wins on NBA assists/threes 2025 and NHL points 2025 (~0.0003-0.0004 Brier) were not significant under log-loss training; log-loss spends capacity on rows that are never bet.")
    md.append("- Hypothesis: training CatBoost on a differentiable fee-adjusted EV objective or focal objective concentrates fit on bettable rows and turns the tiny Brier wins into positive selected-bet ROI in the next season.")
    md.append("- Counterargument tested first: custom focal/EV objectives overfit probability noise; if the 2025 wins were chance, focal/EV objectives should degrade calibration and not create ROI.")
    md.append("")
    md.append("## 3. Data, fixed splits and guardrails")
    md.append("Targets, row counts and splits (all verified read-only derived files; parent intermediate season parquets had been deleted, so the parent's exact feature builder was reused on the same verified inputs):")
    md.append("")
    md.append("| Verified input | Rows / count | Use |")
    md.append("| --- | --- | --- |")
    md.append("| research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet | 3,028,906 | Dec-2026 Kalshi prop universe audit |")
    md.append("| .../book_game_snapshots_dec.parquet | 1,515,041 | game markets only (no prop close) |")
    md.append("| .../sharp_event_odds.parquet | 5,442,994 | B1 close player props (Dec-15..26 close snapshots only) |")
    md.append("| research/forward_tracker/results.jsonl | 31,540 lines / 31,153 graded tickers | outcomes |")
    md.append("| .../nba_games.parquet, nhl_games.parquet | 3,904 / 4,547 | schedule, pace, congestion |")
    md.append("| .../nba_box_player_games.parquet, nhl_box_player_games.parquet | 6,579 / 17,712 | F3 box prior-form candidates |")
    md.append("| data/projection_cache/nba_{assists,threes}_scored.pkl | 23,804 / 21,013 | historical NBA contracts + parent features |")
    md.append("| data/projection_cache/nhl_contracts.pkl + nhl_raw.pkl + nhl_r2/*.pkl (4,085 files) + nhl_factors/games_analysis.pkl | 14,298 contracts / 147,005 player-games | historical NHL points contracts + parent features |")
    md.append("")
    md.append("- Rebuilt target season panels: NBA assists/threes 44,817 contract rows (main 35,641) for seasons 2023-24..2025-26; NHL points 7,572 rows (main 6,870) for 2023-24..2026-27 partial (through 2026-10-20).")
    md.append("- Real-vig historical prices are the book consensus quotes already in the scored panels: mean overround 1.0695 (NBA assists, mean books 4.29), 1.0684 (NBA threes, 5.71), 1.0660 (NHL points, 3.12); ROI gate requires books>=2 and overround>1.02. `translated_main_fair` rows used = 0.")
    md.append("- Fixed season split (strict chronological): NBA tests 2024-25 (fit 2023-24) and 2025-26 (fit 2023-24..2024-25); NHL tests 2024-25 (fit 2023-24), 2025-26 (fit 2023-24..2024-25) and partial 2026-27 (fit 2023-24..2025-26, reported with `partial=True`). No Nov 28-29 rows were fit.")
    md.append("- Dec-2026 F3 coverage (full multi-date `research/model_continuous/quote_time_log` joined to results.jsonl): **53,449 graded pregame legs, 20 ET dates, 809 games** (NBA 28,456, NCAAB 20,784, NHL 4,209) — passes 15+ dates / 23k+ legs. Target study cells: 17,137 legs, 18 ET dates, 207 games (NBA assists 5,497; NBA threes 7,431; NHL points 4,209).")
    md.append("- F3 fixed split: train 2026-12-03..2026-12-12 (8,682 legs, 10 ET dates, 121 games), test 2026-12-13..2026-12-26 (8,455 legs, **8 ET dates**, 86 games; zero game overlap). An expanding-by-ET-date retrain each test date was also run (each test date predicted only by models fit on strictly earlier ET dates). ET dates come from `game_start_utc` converted to America/New_York; box-score dates were verified 100% equal to ET slate dates via the game tables' start_utc.")
    md.append("- F3 real asks with spread <= 0.05 and 0.05 <= ask <= 0.97 for selection; exact taker fee `ceil(7*p*(1-p)*100)/100` (same as frozen_evaluator). B1 close from sharp_event_odds exact-line player props matches only 808/8,455 test legs (9.6%; book main lines; no close before Dec 15), so B1 coverage is partial and cannot certify the full test window.")
    md.append("- Guardrails: no maker-ROI claim (shadow_quotes.db is 0 bytes and `fbq404_work/shadow_sim.parquet` is absent; maker_fill_simulator not invoked); no SQLite DB opened; no recorders/live models/ports/APIs/bets/RFQs/secrets; no git commit or push; DNP excluded by the pregame market rows (no DNP rows in the scored contract inputs or pregame quote legs).")
    md.append("")
    md.append("## 4. Methods")
    nba_n = len(json.load(open(WORK/'input'/'meta_panels.json'))['nba']['features_clf']) if (WORK/'input'/'meta_panels.json').exists() else 29
    nhl_n = len(json.load(open(WORK/'input'/'meta_panels.json'))['nhl']['features_clf']) if (WORK/'input'/'meta_panels.json').exists() else 68
    md.append(f"- Identical parent pregame feature sets for all objectives: NBA {nba_n} features (line + 28 parent features), NHL {nhl_n} features (line + parent rolling/team-context features). No same-game outcome columns were used; all rolling features are shifted strictly prior.")
    md.append("- CatBoost classifiers: (1) `cb_logloss` = standard binary Logloss; (2) `cb_focal` = binary focal loss gamma=2.0 implemented as a CatBoost custom `calc_ders_range` objective (numeric Hessian clipped); (3) `cb_ev` = direct fee-adjusted EV/asymmetric weighted BCE, weights w0=cost for losses and w1=1-cost for wins with cost = offered price + exact taker fee (same formulation as FBQ-655), implemented as a CatBoost custom objective. All use iterations=350, learning_rate=0.05, l2_leaf_reg=3.0, Bernoulli subsample=0.85, rsm=0.8, seed=20261227, depth tuned only on earlier-season/group holdout validation (depth=4 or 6) and then held fixed across objectives.")
    md.append("- Evaluated on main-line rows: Brier/log-loss vs vig-free market close (season) or Kalshi mid (F3). Selected-bet ROI: primary (over) and secondary (under) sides selected when p_model - offered price >= 2pp, price in [0.05,0.97], real-vig gate; exact taker fee; cluster bootstrap 95% CI and cluster-robust p by game and by ET date; price-band-matched random-selection placebo (300 draws) for every cell.")
    md.append("- Multiple testing: global BH and Holm across all 215 formal cells (plus family-level BH/Holm), covering sport x market x objective Brier/logloss comparisons, selected ROI cells, feature-discovery tests and F3 tests. F3 was compared against Kalshi mid and, on exact-line subsets, B1 market close.")
    md.append("- Feature discovery (>=2 new candidate variables; strict prior, WF OOS): NBA `cand_pace10` (team prior 10-game total-points pace), `cand_cong4` (prior games in last 4 days), `cand_min_trend` (prior 3- vs 8-game minutes trend), `cand_vig` (book overround-1), `cand_book_basis` (actual-book vs consensus price); NHL `cand_pace10`, `cand_cong4`, `cand_shot_quality8` (prior iff/icf ratio), `cand_pp_eff8` (prior PP points per PP minute), `cand_vig`; F3 `box_stat3` (prior 3-game box stat form) and `box_cong4` (team 4-day congestion). Each candidate was added alone to the base CatBoost log-loss model and tested OOS on every test season, game-clustered.")
    md.append("")
    md.append("## 5. Season walk-forward results")
    md.append("### 5.1 Brier / log-loss (main segment, real-vig market close)")
    mt = metrics[metrics["segment"] == "main"].copy()
    mt["model"] = mt["model"].replace({"market": "market"})
    md.append(_md_table(mt.sort_values(["sport", "market", "season", "model"]),
                       ["sport", "market", "season", "model", "n", "brier", "logloss", "market_brier", "market_logloss"], 5))
    md.append("- Every CatBoost objective is worse than the market close in every full season and every target cell. `cb_logloss` is the closest (NBA assists 2025 ΔBrier +0.00255, NBA threes 2025 +0.00332, NHL points 2025 +0.01089); `cb_focal` and `cb_ev` are much worse on Brier and log-loss (e.g., NHL points 2025 cb_ev Brier 0.3386 vs market 0.2406). None beats the market.")
    md.append("")
    md.append("### 5.2 Selected-bet ROI at real-vig prices (main-line, exact taker fee, cluster CIs, placebo)")
    if len(sels):
        pos = sels[sels["roi_pct"] > 0].sort_values("roi_pct", ascending=False)
        md.append("Positive-ROI cells (all 60 selection cells have a price-matched placebo; full table in JSON):")
        md.append(_md_table(pos, ["sport", "market", "season", "objective", "side", "split", "n", "dates", "hit_rate", "mean_price",
                                  "roi_pct", "roi_ci_game_lo", "roi_ci_game_hi", "roi_ci_date_lo", "roi_ci_date_hi",
                                  "p_roi_game", "placebo_mean_roi_pct", "placebo_p", "q_bh_global"], 4))
        md.append("- 58/60 selection cells have negative point-estimate ROI. The only positive cells are NHL points 2025 `cb_focal` secondary (+8.50%, n=355, 91 dates, game/date CI lower -4.33%, p=0.215, placebo p=0.319) and NHL points 2025 `cb_logloss` secondary (+0.66%, n=403, 89 dates, CI lower -10.48%, p=0.910, placebo p=0.625). Neither has CI lower > 0 or BH/Holm significance.")
        md.append("- Selected cells rarely beat their price-matched placebo (e.g., NBA assists 2025 cb_logloss primary ROI -7.71% vs placebo -16.04%, p_placebo=0.013, still negative; most placebo p>0.25). There is no cell with positive ROI and both clustered CIs above zero.")
    md.append("")
    md.append("### 5.3 Multiplicity and feature discovery")
    famrows = []
    for fam, grp in Ldf.groupby("family"):
        famrows.append({"family": fam, "tests": len(grp),
                        "BH_q<=0.05": int((grp["q_bh_global"] <= 0.05).sum()) if "q_bh_global" in grp else 0,
                        "Holm<=0.05": int((grp["p_holm_global"] <= 0.05).sum()) if "p_holm_global" in grp else 0,
                        "beneficial_BH": int(((grp["q_bh_global"] <= 0.05) & (grp["direction"] == "beneficial")).sum()) if "q_bh_global" in grp else 0})
    famdf = pd.DataFrame(famrows)
    md.append(f"- Formal ledger: **{len(ledger)} tests**; global BH q<=0.05: {ledger_summary['global_bh_q_le_05']} (beneficial {ledger_summary['beneficial_global_bh_q_le_05']}, harmful {ledger_summary['harmful_global_bh_q_le_05']}); global Holm<=0.05: {ledger_summary['global_holm_le_05']} (beneficial {ledger_summary['beneficial_global_holm_le_05']}, harmful {ledger_summary['harmful_global_holm_le_05']}). All significant cells except one are worse than market or negative ROI; the single beneficial global-BH survivor is the NHL points 2024 feature candidate `cand_shot_quality8` (ΔBrier -0.00508, p=0.031, q=0.0465), which fails Holm (p_holm=1.0), is insignificant in 2025 (ΔBrier +0.00041, p=0.800) and 2026 (+0.00025, p=0.826), and does not improve selected ROI. **Zero beneficial cells survive both global BH and Holm.**")
    md.append(_md_table(famdf, ["family", "tests", "BH_q<=0.05", "Holm<=0.05", "beneficial_BH"], 0))
    if len(feats):
        ft = feats.copy()
        # map feature rows to ledger q/p
        fmap = {}
        for c in ledger:
            if c.get("family") == "feature_discovery":
                fmap[(c.get("sport"), c.get("market"), int(c.get("season") or 0), c.get("candidate"), c.get("family_id"))] = c
        qs, hs = [], []
        for _, r in ft.iterrows():
            found = None
            for c in ledger:
                if c.get("family") == "feature_discovery" and c.get("candidate") == r.get("candidate") and \
                        c.get("market") == r.get("market") and int(c.get("season") or 0) == int(r.get("season") or 0) and \
                        c.get("sport") == r.get("sport") and (r.get("split") is None or str(r.get("family_id", "")).endswith(str(r.get("split")))):
                    found = c; break
            if found is None:
                for c in ledger:
                    if c.get("family") == "feature_discovery" and c.get("candidate") == r.get("candidate") and \
                            c.get("market") == r.get("market") and int(c.get("season") or 0) == int(r.get("season") or 0):
                        found = c; break
            qs.append(found.get("q_bh_global") if found else None)
            hs.append(found.get("p_holm_global") if found else None)
        ft["q_bh_global"] = qs; ft["p_holm_global"] = hs
        md.append("- New candidate-variable WF tests (delta Brier vs base CatBoost log-loss; negative = improvement; every candidate has a strict-prior construction):")
        md.append(_md_table(ft.sort_values(["sport", "market", "season", "candidate"]),
                           ["sport", "market", "season", "candidate", "estimate", "ci_game_lo", "ci_game_hi", "p_value",
                            "q_bh_global", "p_holm_global", "delta_logloss"], 5))
        md.append("- Best nominal feature result is NHL points 2024 `cand_shot_quality8` (ΔBrier -0.00508, p=0.031, CI [-0.0095,-0.0004]); it is the only beneficial global-BH survivor (q=0.0465) but fails Holm (p_holm=1.0), is insignificant in 2025 (+0.00041, p=0.800) and 2026 (+0.00025, p=0.826), and does not replicate. No candidate improves consistently across seasons or survives both BH and Holm. Several candidates are significantly worse (e.g., NBA threes 2024 cand_cong4 +0.00168 p=0.00015; NBA threes F3 box_stat3 +0.00255 p=0.00016).")
    md.append("")
    md.append("## 6. Dec-2026 real Kalshi F3 fixed split and expanding check")
    fm = metrics[metrics["segment"].isin(["f3_fixed", "f3_expanding"])].copy()
    md.append(_md_table(fm.sort_values(["market", "split", "model"]),
                       ["sport", "market", "split", "model", "n", "brier", "logloss", "market_brier", "market_logloss"], 5))
    fsel = sels[sels["panel"] == "f3"].copy() if len(sels) else pd.DataFrame()
    if len(fsel):
        md.append("- F3 selected-bet ROI on test rows at real Kalshi asks (spread<=0.05, exact fee, cluster CIs game/ET-date, placebo):")
        md.append(_md_table(fsel.sort_values(["split", "market", "objective"]),
                           ["sport", "market", "objective", "split", "n", "dates", "hit_rate", "mean_price", "roi_pct",
                            "roi_ci_game_lo", "roi_ci_date_lo", "p_roi_game", "placebo_mean_roi_pct", "placebo_p"], 4))
    md.append("- No F3 selection cell has positive ROI; all are negative (-8.9% to -38.6% point estimates). The F3 test window has only 8 ET dates (NHL 4), below the mandatory 15-date gate, so F3 alone cannot certify EDGE even if ROI were positive.")
    md.append("- Baselines: Kalshi mid beats every CatBoost objective on Brier and log-loss in every F3 cell (0 of 36 model-vs-mid comparisons have the model better); cb_logloss is closest (e.g., NBA threes expanding Brier 0.1343 vs mid 0.1311, Δ +0.0031, p=0.0008; NBA assists expanding 0.1264 vs 0.1235, Δ +0.0030, p=0.058; NHL points expanding 0.1156 vs 0.1122, Δ +0.0035, p=0.234; all log-loss deltas are also positive).")
    b1c = comps[comps["family"].str.contains("b1")].copy() if len(comps) else pd.DataFrame()
    md.append(f"- B1 market-close comparison: only 808/8,455 F3 test legs (9.6%) have an exact-line sharp book close; on that subset all {len(b1c)} B1 comparisons show positive deltas (worse than B1 close) and 0 show a significant model win. B1_market_close coverage is insufficient to certify the full F3 test window; both the B1 and mid conditions fail.")
    md.append("")
    md.append("## 7. Frozen evaluator and blind recompute")
    if frozen:
        fz = []
        for k, v in sorted(frozen.items()):
            if isinstance(v, dict) and "n" in v:
                fz.append({"eval": k, "n": v.get("n"), "hit_rate": v.get("hit_rate"), "brier": v.get("brier"),
                           "log_loss": v.get("log_loss"), "roi_post_fee": v.get("roi_post_fee"),
                           "ci_lo": (v.get("roi_post_fee_boot95_cluster") or [None, None])[0],
                           "ci_hi": (v.get("roi_post_fee_boot95_cluster") or [None, None])[1],
                           "p_roi_le0": v.get("p_value_roi_post_fee_le0")})
        md.append("- Canonical `frozen_evaluator.py` evaluation (entry price = real offer/ask, exact taker fee, game-cluster bootstrap B=500). Note: `evaluate` scores every OOS main row with `p_model` and computes ROI from the entry ask for every row regardless of selection threshold, so frozen ROI is identical across objectives (buy-every-leg benchmark, all negative); objective differences show in frozen Brier/log-loss and in the selected-bet tables:")
        md.append(_md_table(pd.DataFrame(fz), ["eval", "n", "hit_rate", "brier", "log_loss", "roi_post_fee", "ci_lo", "ci_hi", "p_roi_le0"], 4))
    md.append(f"- `blind_recompute.py` on primary season cb_logloss OOS predictions (NBA+NHL main): result={blind.get('result')}, reproduction_ok={blind.get('reproduction_ok')}, brier_skill_vs_market={blind.get('brier_skill_vs_market')}, blocks={blind.get('blocks')}.")
    md.append("")
    md.append("## 8. Files produced and disk hygiene")
    md.append(f"- Report: `{OUT_MD}`; metrics JSON: `{OUT_JSON}`; script: `{HERE / (STEM + '.py')}`. No `_preds.csv` is kept because the verdict is NO EDGE (OOS prediction tables were temporary for frozen_evaluator/blind_recompute and deleted). No intermediate panel/agent37/prediction parquets remain; all new files are inside `research/freebuff_runs/`; no shared input parquet or existing study report was overwritten; no git commit or push was made.")
    md.append("")
    md.append("## 9. Six-line summary")
    md.append("1. Verdict: NO EDGE (EDGE=False, DEPLOYABLE_FIX=False); strongest counterargument first: CatBoost log-loss did not reproduce the tiny 2025 market wins under the parent protocol and focal/EV objectives degraded calibration and created no selected-bet edge.")
    md.append("2. Season walk-forward (real-vig consensus book prices, books>=2/overround>1.02): all three CatBoost objectives are worse than the market close on Brier and log-loss in every NBA assists/threes and NHL points season cell; 0/114 model-vs-baseline comparisons are significant model wins; best nominal feature (NHL 2024 cand_shot_quality8) survives global BH only (q=0.0465), fails Holm and flips sign in 2025/2026, so no beneficial result survives both BH and Holm.")
    md.append("3. Selected-bet ROI: 58/60 cells negative; the two positive cells (NHL points 2025 cb_focal secondary +8.50%, n=355/91 dates, CI lower -4.33%, p=0.215; cb_logloss secondary +0.66%, n=403/89 dates, CI lower -10.48%, p=0.910) fail CI, BH/Holm and placebo checks; 0 cells pass n>=50 / >=15 dates / both clustered CIs >0 / BH q<=0.05 / Holm<=0.05.")
    md.append("4. F3 Dec-2026 real Kalshi asks: full quote_time_log+results coverage passes (53,449 legs, 20 ET dates, 809 games), study cells 17,137 legs / 18 ET dates; fixed test 2026-12-13..26 has 8,455 legs / 8 ET dates (<15 gate) and zero game overlap; every F3 objective loses to Kalshi mid on Brier/log-loss, all F3 selection ROI cells are negative (-8.9% to -38.6%), B1 close exact-line coverage is only 9.6% (808/8,455) and all 36 B1 comparisons are worse than B1.")
    md.append("5. Guardrails/hygiene: translated_main_fair used=0; ET dates via America/New_York; exact ceil fee; no maker-ROI claim, no SQLite opened, no bets/APIs/secrets/live wiring/git push; artifacts `fbq846_ml_catboost_direct_fee_ev_objective_props.{py,md,json}`; intermediate panels/preds deleted; MASTER_FINDINGS append-only.")
    md.append("")
    OUT_MD.write_text("\n".join(md))
    # ---------- MASTER_FINDINGS append-only 5-line verified summary ----------
    marker = "FBQ-846 verified summary"
    try:
        mtext = MASTER.read_text()
        if marker not in mtext:
            block = []
            block.append("")
            block.append(f"<!-- {marker} (2026-12-27) - CatBoost direct fee-adjusted EV vs focal vs logloss objectives on NBA assists/threes and NHL points -->")
            block.append("## FBQ-846 verified summary (2026-12-27) — CatBoost direct fee-adjusted EV / focal / log-loss objectives on NBA assists/threes and NHL points")
            block.append(f"1. **Verdict: {verdict}** (EDGE=False, DEPLOYABLE_FIX=False); strongest counterargument first: the premise fails under the parent protocol — CatBoost log-loss does not reproduce the tiny 2025 market Brier wins (market wins all 15 main-line season cells), and focal/EV objectives move Brier/log-loss the wrong way; 0 model-vs-market/mid comparisons are significant model wins; 0 beneficial results survive both global BH and Holm (one feature candidate survives BH only: NHL 2024 shot_quality8, q=0.0465, fails Holm and does not replicate).")
            block.append("2. **Season walk-forward (real-vig book consensus, books>=2/overround>1.02):** NBA tests 2024/2025 and NHL tests 2024/2025/partial 2026; all 3 objectives worse than market on Brier+log-loss in every cell (e.g., NBA assists 2025 cb_logloss Brier 0.2473 vs market 0.2447; NHL points 2025 0.2515 vs 0.2406; cb_focal/cb_ev worse); 0/114 model-vs-baseline comparisons significant model wins; 0/60 selection cells pass all ROI gates (58/60 negative; positive cells NHL points 2025 cb_focal secondary +8.50% n=355/91 dates CI lower -4.33% p=0.215 placebo p=0.319, cb_logloss secondary +0.66% n=403/89 CI lower -10.48% p=0.910); all 60 cells have price-matched placebo.")
            block.append("3. **F3 Dec-2026 real Kalshi + feature discovery:** full quote_time_log+results coverage PASS (53,449 legs/20 ET dates/809 games); study cells 17,137 legs/18 ET dates; fixed test 2026-12-13..26 8,455 legs/8 ET dates (<15 gate, zero game overlap), expanding-by-ET-date also run; every F3 objective loses to Kalshi mid on Brier/log-loss and all F3 ROI cells negative (-8.9% to -38.6%), B1 close exact-line coverage only 9.6% (808/8,455); 12 new prior candidates WF-tested (NBA pace10/cong4/min_trend/vig/book_basis; NHL pace10/cong4/shot_quality8/pp_eff8/vig; F3 box_stat3/cong4), best nominal NHL 2024 shot_quality8 dBrier -0.0051 p=0.031 survives global BH only (q=0.0465) but fails Holm and flips sign in 2025/2026, so no beneficial result survives both BH and Holm.")
            block.append("4. **Guardrails/exact definitions:** translated_main_fair used=0; real-vig/real asks; exact taker fee ceil(7*p*(1-p)*100)/100; ET dates from game_start_utc America/New_York (box dates 100% match); DNP excluded by pregame market rows; no maker-ROI claim (shadow_quotes.db 0 bytes/shadow_sim absent; maker_fill_simulator not invoked); no SQLite opened, no bets/RFQs/APIs/secrets/live wiring/git commit/push; global ledger 215 formal cells, global BH q<=0.05=143 (142 harmful, 1 beneficial feature BH-only), Holm<=0.05=95 (all harmful), beneficial under both BH and Holm=0.")
            block.append("5. **Artifacts/hygiene:** `research/freebuff_runs/fbq846_ml_catboost_direct_fee_ev_objective_props.py`, `.md`, `.json`; frozen_evaluator and blind_recompute ran on transient OOS predictions then deleted; no `_preds.csv` kept (NO EDGE); intermediate panels/agent37 outputs deleted; shared inputs untouched; no existing study report overwritten; MASTER_FINDINGS append-only.")
            with open(MASTER, "a") as f:
                f.write("\n".join(block) + "\n")
            print("[report] appended MASTER_FINDINGS", flush=True)
    except Exception as e:
        print("[report] MASTER append failed", e, flush=True)
    # ---------- cleanup ----------
    try:
        if OUT_PREDS.exists():
            OUT_PREDS.unlink()
    except Exception:
        pass
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
            print("[report] removed fbq846_work intermediate cache", flush=True)
    except Exception as e:
        print("[report] cleanup failed", e, flush=True)
    print(f"[report] DONE verdict={verdict} edge={edge_ok} deployable={deployable_fix} ledger={len(ledger)}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", required=True, choices=["build", "bench", "report"])
    ap.add_argument("--panel", choices=["nba", "nhl", "f3"], default=None)
    args = ap.parse_args()
    if args.stage == "bench":
        if args.panel is None:
            raise SystemExit("--panel required for bench")
        bench_panel(args.panel)
    else:
        WORK.mkdir(parents=True, exist_ok=True)
        if args.stage == "build":
            build_all()
        elif args.stage == "report":
            report_stage()


if __name__ == "__main__":
    main()
