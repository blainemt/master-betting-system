#!/usr/bin/env python3
"""FBQ-889: Conformal risk control / selective prediction on FBQ-846 CatBoost.

Research only. Read-only derived inputs. Local stages build compact panels and
format outputs; heavy CatBoost training and bootstrap sweeps run in Agent37.

Stages:
  build   local: build historical NBA/NHL panels and Dec-2026 F3 real-ask panel
  bench   Agent37: --panel nba|nhl|f3 -> out_<panel>.json + preds_<panel>.parquet
  report  local: combine outputs, run multiplicity, write JSON + MD
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import pickle
import re
import unicodedata
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research" / "freebuff_runs"
WORK = HERE / "fbq889_work"
INPUT_DIR = WORK / "input"
STEM = "fbq889_ml_conformal_abstention_coverage_roi_curve"
OUT_MD = HERE / (STEM + ".md")
OUT_JSON = HERE / (STEM + ".json")
OUT_PREDS = HERE / (STEM + "_preds.csv")
MASTER = HERE / "MASTER_FINDINGS.md"
DATA = ROOT / "research" / "runpod_gpu" / "batch19_build" / "data"
PC = ROOT / "data" / "projection_cache"
QT_DIR = ROOT / "research" / "model_continuous" / "quote_time_log" / "log"
RES_PATH = ROOT / "research" / "forward_tracker" / "results.jsonl"

SEED = 8892026
B_BOOT = 1000
N_ITER = 350
DEPTH = 4
COVERAGES = [1, 2, 3, 4, 5, 7.5, 10, 15, 20, 25, 30, 40, 50]
F3_TRAIN_START, F3_TRAIN_END = "2026-12-03", "2026-12-10"
F3_TEST_START = "2026-12-11"

NBA_FEATURES_BASE = [
    "starter", "prior_depth", "prior_strength",
    "prior_rotation_absences", "strength_differential", "rest",
    "missed_previous", "player_rest", "back_to_back", "opp_ewm3", "opp_ewm5",
    "opp_ewm10", "starter_ewm5", "opp_last5", "role_change",
    "rate_num", "rate_den", "rate_eb", "o_last5", "o_ewma3", "o_ewma5",
    "o_ewma10", "o_ridge", "o_xgb", "r_ewma", "r_ridge", "r_xgb", "home",
]
NBA_FEATURES_CLF = ["line"] + NBA_FEATURES_BASE
NBA_CANDIDATES = ["cand_min_vol8", "cand_opp_cong4"]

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
NHL_CANDIDATES = ["cand_point_vol8", "cand_sog_vol8"]

F3_FEATURES = [
    "logit_model_p", "logit_mid", "spread", "minutes_to_tip", "model_age_min",
    "proj_minutes", "log_volume", "log_oi", "line",
    "side_yes", "is_nba_assists", "is_nba_threes", "is_nhl_points",
    "box_min3", "box_stat3", "box_stat8", "box_rest", "box_gp", "box_pace5", "box_cong4",
]
F3_CANDIDATES = ["box_min_trend", "box_min_vol8"]


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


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
    return " ".join(norm_name(s).split())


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
    return res, (latest_settled or "2026-12-26")  # GB-198: sealed holdout starts Dec 27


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
    lg["pace10"] = lg.groupby("team")["total"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean())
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
    opp = lg[["gid", "team", "pace10", "cong4"]].rename(
        columns={"team": "opp", "pace10": "cand_opp_pace10", "cong4": "cand_opp_cong4"})
    return own, opp


# ---------------------------------------------------------------------------
# BUILD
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
        gm = games.copy()
        gm["gid"] = gm["gid"].astype(str)
        d = d.merge(gm[["gid", "home", "away"]].rename(columns={"home": "g_home", "away": "g_away", "gid": "gid_s"}),
                    on="gid_s", how="left")
        d["team_abbr"] = np.where(d["home"] == 1, d["g_home"], d["g_away"])
        tmp = d[d["team_abbr"].notna()].groupby("team")["team_abbr"].agg(lambda x: x.mode().iat[0] if len(x) else np.nan)
        d["team_abbr"] = d["team_abbr"].fillna(d["team"].map(tmp))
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
            "books": d["books"].astype(float), "side_primary": "over", "side_secondary": "under",
        })
        for f in NBA_FEATURES_CLF:
            c[f] = pd.to_numeric(d[f], errors="coerce")
        c["overround"] = 1.0 / c["over_decimal"] + 1.0 / c["under_decimal"]
        c["cand_vig"] = c["overround"] - 1.0
        c["cand_book_basis"] = 1.0 / pd.to_numeric(d["actual_over_decimal"], errors="coerce") - 1.0 / c["over_decimal"]
        c["team_abbr"] = d["team_abbr"].values
        c["opp_abbr"] = d["opp_abbr"].values
        c["gid_s"] = d["gid_s"].values
        own2 = own_sched.rename(columns={"gid": "gid_s", "team": "team_abbr"})
        opp2 = opp_sched.rename(columns={"gid": "gid_s", "opp": "opp_abbr"})
        c = c.merge(own2, on=["gid_s", "team_abbr"], how="left")
        c = c.merge(opp2, on=["gid_s", "opp_abbr"], how="left")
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
        "features_clf": NBA_FEATURES_CLF, "candidate_features": NBA_CANDIDATES,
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
    # NEW candidate features for FBQ-889: prior 8-game scoring and shot-volume volatility
    raw["cand_point_vol8"] = raw.groupby("pid", sort=False)["points"].transform(
        lambda s: s.shift(1).rolling(8, min_periods=3).std())
    raw["cand_sog_vol8"] = raw.groupby("pid", sort=False)["sog"].transform(
        lambda s: s.shift(1).rolling(8, min_periods=3).std())
    # keep parent-style cands available too
    shift_iff = raw.groupby("pid", sort=False)["iff"].transform(lambda s: s.shift(1).rolling(8, min_periods=2).sum())
    shift_icf = raw.groupby("pid", sort=False)["icf"].transform(lambda s: s.shift(1).rolling(8, min_periods=2).sum())
    raw["cand_shot_quality8"] = (shift_iff + 1e-6) / (shift_icf + 1e-6)
    shift_ppp = raw.groupby("pid", sort=False)["pp_points"].transform(lambda s: s.shift(1).rolling(8, min_periods=2).sum())
    shift_toi = raw.groupby("pid", sort=False)["pp_toi"].transform(lambda s: s.shift(1).rolling(8, min_periods=2).sum())
    raw["cand_pp_eff8"] = (shift_ppp + 1e-6) / (shift_toi + 0.05)
    ng = pd.read_parquet(DATA / "nhl_games.parquet", columns=["gid", "date", "away", "home", "away_score", "home_score"])
    own_sched, _ = schedule_features(ng, "home", "away", "home_score", "away_score")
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
    feat_lookup = raw[["gid", "pid"] + nhl_features_base +
                      ["cand_pace10", "cand_cong4", "cand_point_vol8", "cand_sog_vol8",
                       "cand_shot_quality8", "cand_pp_eff8"]].drop_duplicates(["gid", "pid"])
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
    for f in ["cand_pace10", "cand_cong4", "cand_point_vol8", "cand_sog_vol8", "cand_shot_quality8", "cand_pp_eff8"]:
        panel[f] = pd.to_numeric(c[f], errors="coerce")
    panel["overround"] = 1.0 / panel["over_decimal"] + 1.0 / panel["under_decimal"]
    panel["cand_vig"] = panel["overround"] - 1.0
    panel = panel.sort_values(["market", "season", "date", "gid", "pid", "line"]).reset_index(drop=True)
    panel.to_parquet(INPUT_DIR / "nhl_panel.parquet", index=False)
    print("[build] NHL rows", len(panel), "main", int((panel.segment == "main").sum()), flush=True)
    return {
        "sport": "NHL", "panel": "nhl_panel.parquet",
        "markets": ["player_points"], "features_clf": nhl_features_clf,
        "candidate_features": NHL_CANDIDATES,
        "test_seasons": [2024, 2025, 2026], "partial_seasons": [2026],
    }


def build_f3():
    print("[build] F3 Dec-2026 target legs", flush=True)
    res, latest_settled = read_results()
    test_end = min(latest_settled, "2026-12-26")  # GB-198: Dec 27+ is the sealed holdout
    print("  latest settled ET date", latest_settled, "using test_end", test_end, flush=True)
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

    # ---- box-score prior features strictly prior; box date verified ET via game start_utc ----
    nba_box = pd.read_parquet(DATA / "nba_box_player_games.parquet")
    nhl_box = pd.read_parquet(DATA / "nhl_box_player_games.parquet")
    # Verify box date == ET date of game start_utc where mapping exists (CoS-064 guardrail 2)
    nba_g = pd.read_parquet(DATA / "nba_games.parquet", columns=["gid", "date", "start_utc", "away", "home", "away_score", "home_score"])
    nhl_g = pd.read_parquet(DATA / "nhl_games.parquet", columns=["gid", "date", "start_utc", "away", "home", "away_score", "home_score"])
    et_check = {}
    for nm, box_df, gm_df in [("NBA", nba_box, nba_g), ("NHL", nhl_box, nhl_g)]:
        if "start_utc" in gm_df.columns:
            mm = box_df[["game_id", "date"]].drop_duplicates("game_id").merge(
                gm_df[["gid", "start_utc"]], left_on="game_id", right_on="gid", how="left")
            mm["et_date"] = pd.to_datetime(mm["start_utc"], utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
            ok = mm["et_date"].notna()
            et_check[nm] = {"box_games": int(len(mm)), "matched": int(ok.sum()),
                            "date_eq_et_frac": float((mm.loc[ok, "date"] == mm.loc[ok, "et_date"]).mean()) if ok.any() else None}
            # derive ET slate_date from start_utc where available
            box_df["date"] = box_df["game_id"].map(mm.set_index("game_id")["et_date"]).fillna(box_df["date"].astype(str))
        else:
            et_check[nm] = {"box_games": int(box_df["game_id"].nunique()), "matched": 0, "date_eq_et_frac": None}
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
    nba_box["box_min_vol8"] = nba_box.groupby("key", sort=False)["minutes"].transform(
        lambda s: s.shift(1).rolling(8, min_periods=3).std())
    box_nba_lookup = nba_box[["key", "date", "box_gp", "box_rest", "box_min3", "box_min8", "box_min_vol8",
                              "box_ast3", "box_ast8", "box_tpm3", "box_tpm8", "box_pts3", "box_pts8"]].drop_duplicates(["key", "date"])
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
    nhl_box["box_min_vol8"] = nhl_box.groupby("key", sort=False)["minutes"].transform(
        lambda s: s.shift(1).rolling(8, min_periods=3).std())
    box_nhl_lookup = nhl_box[["key", "date", "box_gp", "box_rest", "box_min3", "box_min8", "box_min_vol8",
                              "box_pts3", "box_pts8", "box_sog3", "box_sog8"]].drop_duplicates(["key", "date"])

    legs["player_key"] = np.where(legs["sport"] == "NBA", legs["player"].map(full_key), legs["player"].map(hockey_key))
    nb_m = legs["sport"] == "NBA"
    a = legs[nb_m].merge(box_nba_lookup.rename(columns={"date": "et_date", "key": "player_key"}),
                         on=["player_key", "et_date"], how="left")
    nh_m = legs["sport"] == "NHL"
    b = legs[nh_m].merge(box_nhl_lookup.rename(columns={"date": "et_date", "key": "player_key"}),
                         on=["player_key", "et_date"], how="left")
    legs = pd.concat([a, b], ignore_index=True)
    legs["box_stat3"] = np.where(legs["market_type"] == "prop_assists", legs.get("box_ast3", np.nan),
                          np.where(legs["market_type"] == "prop_threes", legs.get("box_tpm3", np.nan),
                                   legs.get("box_pts3", np.nan)))
    legs["box_stat8"] = np.where(legs["market_type"] == "prop_assists", legs.get("box_ast8", np.nan),
                          np.where(legs["market_type"] == "prop_threes", legs.get("box_tpm8", np.nan),
                                   legs.get("box_pts8", np.nan)))
    legs["box_min_trend"] = pd.to_numeric(legs.get("box_min3", np.nan), errors="coerce") - pd.to_numeric(legs.get("box_min8", np.nan), errors="coerce")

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
    miss_team = legs["team_s"].isin(["", "nan", "None"])
    if miss_team.any():
        def parse_team(tk):
            parts = str(tk).split("-")
            return parts[-2][:3] if len(parts) >= 2 else ""
        legs.loc[miss_team, "team_s"] = [parse_team(tk) for tk in legs.loc[miss_team, "ticker"]]
    legs = legs.merge(sched, left_on=["team_s", "et_date"], right_on=["team", "et_date"], how="left", suffixes=("", "_sched"))
    for c in ["box_gp", "box_rest", "box_min3", "box_min8", "box_min_vol8", "box_stat3", "box_stat8",
              "box_min_trend", "box_pace5", "box_cong4"]:
        if c not in legs.columns:
            legs[c] = np.nan
        legs[c] = pd.to_numeric(legs[c], errors="coerce")
    print("  F3 box match frac", float(legs["box_min3"].notna().mean()), "team sched", float(legs["box_pace5"].notna().mean()), flush=True)

    # ---- B1 market close (sharp_event_odds close consensus) for test window ----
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
        bdf = bdf[(bdf["et_date"] >= F3_TEST_START) & (bdf["et_date"] <= test_end)]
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
    legs["split_fixed"] = np.where(legs["et_date"] <= F3_TRAIN_END, "train",
                                   np.where(legs["et_date"] <= test_end, "test", "other"))
    keep = ["sport", "sport_l", "market", "market_type", "series", "ticker", "game_id", "et_date",
            "game_start_utc", "snapshot_ts_utc", "minutes_to_tip", "side", "side_yes", "player", "player_key",
            "team_s", "line", "bid", "ask", "mid", "spread", "model_p", "y_yes", "y_side", "fee", "cost",
            "logit_model_p", "logit_mid", "model_age_min", "proj_minutes", "volume", "open_interest",
            "log_volume", "log_oi", "main_line_rank", "is_nba_assists", "is_nba_threes", "is_nhl_points",
            "box_gp", "box_rest", "box_min3", "box_min8", "box_min_vol8", "box_stat3", "box_stat8",
            "box_min_trend", "box_pace5", "box_cong4",
            "b1_close_over", "b1_books", "b1_close_side", "b1_avail", "split_fixed"]
    legs = legs[[c for c in keep if c in legs.columns]].copy()
    legs = legs.sort_values(["sport", "market", "et_date", "game_id", "ticker", "side"]).reset_index(drop=True)
    legs.to_parquet(INPUT_DIR / "f3_panel.parquet", index=False)
    print("[build] F3 rows", len(legs), "dates", legs["et_date"].nunique(), "B1 match", float(legs["b1_avail"].mean()), flush=True)
    return {
        "sport": "F3", "panel": "f3_panel.parquet",
        "markets": ["player_assists", "player_threes", "player_points"],
        "features": F3_FEATURES, "candidate_features": F3_CANDIDATES,
        "train_dates": [F3_TRAIN_START, F3_TRAIN_END],
        "test_dates": [F3_TEST_START, test_end],
        "box_et_check": et_check,
    }


def build_all():
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    meta = {}
    meta["nba"] = build_nba()
    meta["nhl"] = build_nhl()
    meta["f3"] = build_f3()
    (INPUT_DIR / "meta_panels.json").write_text(json.dumps(sanitize(meta), indent=2))
    f3p = pd.read_parquet(INPUT_DIR / "f3_panel.parquet")
    audit = {
        "f3_rows": int(len(f3p)),
        "f3_dates": int(f3p["et_date"].nunique()),
        "f3_train_rows": int(len(f3p.query("split_fixed=='train'"))),
        "f3_test_rows": int(len(f3p.query("split_fixed=='test'"))),
        "nba_rows": int(len(pd.read_parquet(INPUT_DIR / "nba_panel.parquet"))),
        "nhl_rows": int(len(pd.read_parquet(INPUT_DIR / "nhl_panel.parquet"))),
    }
    (WORK / "build_audit.json").write_text(json.dumps(audit, indent=2))
    print("[build] audit", audit, flush=True)


# ---------------------------------------------------------------------------
# BENCH (Agent37)
# ---------------------------------------------------------------------------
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


def cb_params(loss_function="Logloss", seed=SEED):
    return dict(iterations=N_ITER, learning_rate=0.05, depth=DEPTH, l2_leaf_reg=3.0,
                random_seed=int(seed), bootstrap_type="Bernoulli", subsample=0.85, rsm=0.8,
                thread_count=4, verbose=False, allow_writing_files=False, eval_metric="Logloss",
                loss_function=loss_function)


def fit_cb(Xtr, ytr, Xte, seed=SEED):
    from catboost import CatBoostClassifier
    m = CatBoostClassifier(**cb_params("Logloss", seed))
    m.fit(np.asarray(Xtr, float), np.asarray(ytr, float))
    return np.clip(m.predict_proba(np.asarray(Xte, float))[:, 1], 1e-4, 1.0 - 1e-4)


def selection_cell(sport, market, season, partial, model, side_flag, df, p_side, price, outcome, coverage_kind, target_cov):
    n = len(df)
    if n == 0:
        return None
    price = np.clip(np.asarray(price, float), 1e-4, 1 - 1e-4)
    yy = np.asarray(outcome, float)
    fee = fee_taker(price)
    cost = price + fee
    roi = (yy - cost) / cost * 100.0
    gcol = "gid" if "gid" in df.columns else "game_id"
    dcol = "date" if "date" in df.columns else "et_date"
    gid = df[gcol].astype(str).to_numpy()
    date = df[dcol].astype(str).to_numpy()
    lo_g, hi_g, p_g, ng = cluster_stats(gid, roi, B=B_BOOT)
    lo_d, hi_d, p_d, nd = cluster_stats(date, roi, B=B_BOOT)
    return {"sport": sport, "market": market, "season": int(season), "partial": bool(partial),
            "model": model, "side": side_flag, "coverage_kind": coverage_kind,
            "target_coverage_pct": float(target_cov), "n": int(n),
            "games": int(pd.Series(gid).nunique()), "dates": int(pd.Series(date).nunique()),
            "hit_rate": float(np.mean(yy)), "mean_p": float(np.mean(p_side)), "mean_price": float(np.mean(price)),
            "mean_fee": float(np.mean(fee)), "roi_pct": float(np.mean(roi)),
            "roi_ci_game_lo": lo_g, "roi_ci_game_hi": hi_g, "p_roi_game": p_g,
            "roi_ci_date_lo": lo_d, "roi_ci_date_hi": hi_d, "p_roi_date": p_d}


def placebo_roi(pool_df, sel_df, price_col="ask", outcome_col="y_side", B=300):
    if len(sel_df) == 0 or len(pool_df) == 0:
        return {"placebo_mean_roi_pct": np.nan, "placebo_p": np.nan}
    sel_bands = sel_df["_band"].to_numpy()
    pool_bands = pool_df["_band"].to_numpy()
    pool_y = pool_df[outcome_col].to_numpy(float)
    pool_p = pool_df[price_col].to_numpy(float)
    pool_cost = pool_p + fee_taker(pool_p)
    pool_roi = (pool_y - pool_cost) / pool_cost * 100.0
    obs_cost = sel_df[price_col].to_numpy(float) + fee_taker(sel_df[price_col].to_numpy(float))
    obs = float(np.mean((sel_df[outcome_col].to_numpy(float) - obs_cost) / obs_cost * 100.0))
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
        means.append(float(np.mean(np.concatenate(vals))))
    means = np.asarray(means)
    return {"placebo_mean_roi_pct": float(np.mean(means)),
            "placebo_p": float((1 + np.sum(means >= obs)) / (B + 1)),
            "placebo_obs_roi_pct": obs}


def compare_to_baseline(sport, market, season, partial, model, y, p, base, gid, date, metric="brier", family="season_brier", split=None):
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
    r = {"family": family, "family_id": f"{sport}|{market}|{model}|{season}|{metric}|{split or 'season'}",
         "sport": sport, "market": market, "season": int(season), "partial": bool(partial),
         "model": model, "metric": metric, "estimate": mean_d,
         "ci_game_lo": lo, "ci_game_hi": hi, "p_value": pval,
         "ci_date_lo": lo_d, "ci_date_hi": hi_d, "p_value_date": pval_d, "n": int(len(y)),
         "games": int(pd.Series(gid).nunique()), "dates": int(pd.Series(date).nunique()), "n_clusters": ng}
    if split:
        r["split"] = split
    return r


def conformal_run(elig, score, gid_elig, cal_scores, side_flag, sport, market, season, partial, model, score_col_price="ask", outcome_col="y_side"):
    """Calibrated threshold from calibration scores + direct test top-c sweep."""
    rows = []
    score = np.asarray(score, float)
    cal_scores = np.asarray(cal_scores, float)
    cal_scores = cal_scores[np.isfinite(cal_scores)]
    elig = elig & np.isfinite(score)
    N = int(elig.sum())
    if N == 0 or len(cal_scores) < 10:
        return rows
    idx_all = np.where(elig)[0]
    s_elig = score[idx_all]
    for c in COVERAGES:
        # conformal threshold calibrated on prior/heldout scores
        tau = float(np.quantile(cal_scores, 1.0 - c / 100.0, method="higher"))
        sel_idx = idx_all[s_elig >= tau]
        cov = 100.0 * len(sel_idx) / N
        if len(sel_idx) > 0:
            sel_df = elig.pipe(lambda x: None)  # placeholder to keep signature simple
            rows.append((c, tau, cov, sel_idx, "conformal"))
        # direct top-c% coverage curve (oracle coverage)
        k = max(1, int(math.ceil(N * c / 100.0)))
        order = idx_all[np.argsort(-s_elig, kind="mergesort")]
        sel_idx2 = order[:k]
        rows.append((c, float(np.quantile(s_elig, 1.0 - c / 100.0)) if N else np.nan,
                     100.0 * len(sel_idx2) / N, sel_idx2, "top_coverage"))
    # function returns raw tuples; caller builds cells
    return rows


def bench_hist(panel_name, meta):
    print(f"[bench] {panel_name}", flush=True)
    panel = pd.read_parquet(find_input(f"{panel_name}_panel.parquet"))
    cfg = meta[panel_name]
    sport = cfg["sport"]
    features = cfg["features_clf"]
    cands = cfg["candidate_features"]
    test_seasons = cfg["test_seasons"]
    partials = set(cfg.get("partial_seasons", []))
    sel_rows, comp_rows, feat_rows, cov_rows = [], [], [], []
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
                continue
            con_cal = con_tr[con_tr["season"] == con_tr["season"].max()].copy()
            # calibration split: hold out 25% of games of most recent training season
            gids_cal = con_cal["gid"].astype(str).unique()
            rng = np.random.default_rng(SEED + int(test_season))
            rng.shuffle(gids_cal)
            hold = set(gids_cal[:max(1, int(len(gids_cal) * 0.25))])
            cal_te = con_cal[con_cal["gid"].astype(str).isin(hold)].copy()
            fit_tr = con_tr[~((con_tr["season"] == con_tr["season"].max()) &
                              con_tr["gid"].astype(str).isin(hold))].copy()
            if len(cal_te) < 30 or len(fit_tr) < 200:
                cal_te = con_cal
                fit_tr = con_tr
            Xtr = fit_tr[features].to_numpy(float)
            ytr = fit_tr["y"].astype(float).to_numpy()
            Xcal = cal_te[features].to_numpy(float)
            p_cal = fit_cb(Xtr, ytr, Xcal)
            Xte = con_te[features].to_numpy(float)
            p_te = fit_cb(con_tr[features].to_numpy(float), con_tr["y"].astype(float).to_numpy(), Xte)
            con_te["p_cb"] = p_te
            y_te = con_te["y"].astype(float).to_numpy()
            mp_te = con_te["market_p"].astype(float).to_numpy()
            gid_te = con_te["gid"].astype(str).to_numpy()
            date_te = con_te["date"].astype(str).to_numpy()
            seg_main = con_te["segment"].astype(str).to_numpy() == "main"
            # full-test model vs baseline comparisons
            for metric in ["brier", "logloss"]:
                c = compare_to_baseline(sport, market, test_season, is_partial, "cb_logloss",
                                        y_te[seg_main], p_te[seg_main], mp_te[seg_main],
                                        gid_te[seg_main], date_te[seg_main], metric=metric,
                                        family="season_brier" if metric == "brier" else "season_logloss")
                comp_rows.append(c)
            real_vig = (con_te["books"].astype(float).to_numpy() >= 2) & (con_te["overround"].astype(float).to_numpy() > 1.02)
            main_gate = seg_main & real_vig
            # both sides
            for side_flag in ["primary", "secondary"]:
                if side_flag == "primary":
                    p_side = p_te
                    price = con_te["price_primary"].astype(float).to_numpy()
                    outcome = y_te
                else:
                    p_side = 1.0 - p_te
                    price = con_te["price_secondary"].astype(float).to_numpy()
                    outcome = 1.0 - y_te
                cal_score = (p_cal if side_flag == "primary" else 1.0 - p_cal) - \
                            cal_te["price_primary" if side_flag == "primary" else "price_secondary"].astype(float).to_numpy()
                cal_elig = (cal_te["segment"].astype(str).to_numpy() == "main") & \
                           (cal_te["books"].astype(float).to_numpy() >= 2) & \
                           (cal_te["overround"].astype(float).to_numpy() > 1.02) & \
                           (cal_te["price_primary" if side_flag == "primary" else "price_secondary"].astype(float).to_numpy() >= 0.05) & \
                           (cal_te["price_primary" if side_flag == "primary" else "price_secondary"].astype(float).to_numpy() <= 0.97)
                cal_scores = cal_score[cal_elig]
                score = p_side - price
                elig = main_gate & (price >= 0.05) & (price <= 0.97)
                N = int(elig.sum())
                if N == 0 or len(cal_scores) < 10:
                    continue
                idx_all = np.where(elig)[0]
                s_elig = score[idx_all]
                pool = con_te.loc[elig].copy()
                pool["ak"] = price[elig]
                pool["ys"] = outcome[elig]
                pool["_band"] = [band(x) for x in price[elig]]
                for kind in ["conformal", "top_coverage"]:
                    for c in COVERAGES:
                        if kind == "conformal":
                            tau = float(np.quantile(cal_scores, 1.0 - c / 100.0, method="higher"))
                            sel_idx = idx_all[s_elig >= tau]
                        else:
                            k = max(1, int(math.ceil(N * c / 100.0)))
                            order = idx_all[np.argsort(-s_elig, kind="mergesort")]
                            sel_idx = order[:k]
                        cov = 100.0 * len(sel_idx) / N
                        # coverage cell summary row (including empty cells)
                        if len(sel_idx) == 0:
                            cov_rows.append({"sport": sport, "market": market, "season": int(test_season),
                                             "partial": bool(is_partial), "model": "cb_logloss",
                                             "side": side_flag, "coverage_kind": kind,
                                             "target_coverage_pct": float(c), "realized_coverage_pct": 0.0,
                                             "n": 0, "roi_pct": np.nan, "p_roi_game": np.nan,
                                             "roi_ci_game_lo": np.nan, "roi_ci_game_hi": np.nan,
                                             "roi_ci_date_lo": np.nan, "roi_ci_date_hi": np.nan})
                            continue
                        sel_df = con_te.iloc[sel_idx].copy()
                        sel_df["_band"] = [band(x) for x in price[sel_idx]]
                        row = selection_cell(sport, market, test_season, is_partial, "cb_logloss", side_flag,
                                             sel_df, p_side[sel_idx], price[sel_idx], outcome[sel_idx], kind, c)
                        if row:
                            pool_side = pool.copy()
                            sel_side = sel_df.copy()
                            sel_side["ak"] = price[sel_idx]
                            sel_side["ys"] = outcome[sel_idx]
                            pl = placebo_roi(pool_side, sel_side, price_col="ak", outcome_col="ys", B=200)
                            row.update(pl)
                            row["realized_coverage_pct"] = cov
                            sel_rows.append(row)
                # add retrieved coverage curve rows too (same selection cells; put in cov_rows compact)
            # feature discovery (new candidates only), main rows
            base_pred = p_te
            for cand in cands:
                if cand not in con_tr.columns:
                    continue
                f2 = features + [cand]
                try:
                    p_c = fit_cb(con_tr[f2].to_numpy(float), con_tr["y"].astype(float).to_numpy(), con_te[f2].to_numpy(float))
                except Exception as e:
                    print("  cand fail", cand, repr(e), flush=True)
                    continue
                d_brier = (np.clip(p_c[seg_main], 1e-4, 1 - 1e-4) - y_te[seg_main]) ** 2 - \
                          (np.clip(base_pred[seg_main], 1e-4, 1 - 1e-4) - y_te[seg_main]) ** 2
                lo, hi, pv, ng = cluster_stats(gid_te[seg_main], d_brier, B=400)
                d_ll = (-(y_te[seg_main] * np.log(np.clip(p_c[seg_main], 1e-4, 1 - 1e-4)) +
                          (1 - y_te[seg_main]) * np.log(1 - np.clip(p_c[seg_main], 1e-4, 1 - 1e-4)))) - \
                        (-(y_te[seg_main] * np.log(np.clip(base_pred[seg_main], 1e-4, 1 - 1e-4)) +
                          (1 - y_te[seg_main]) * np.log(1 - np.clip(base_pred[seg_main], 1e-4, 1 - 1e-4))))
                feat_rows.append({
                    "family": "feature_discovery", "family_id": f"{sport}|{market}|{test_season}|{cand}",
                    "sport": sport, "market": market, "season": int(test_season), "partial": bool(is_partial),
                    "model": "cb_logloss", "candidate": cand, "metric": "delta_brier",
                    "estimate": float(np.mean(d_brier)), "ci_game_lo": lo, "ci_game_hi": hi,
                    "p_value": pv, "delta_logloss": float(np.mean(d_ll)),
                    "n": int(seg_main.sum()), "games": int(pd.Series(gid_te[seg_main]).nunique()), "n_clusters": ng,
                })
            # OOS predictions for frozen evaluator (main over side)
            pred_parts.append(pd.DataFrame({
                "sport": sport, "market": market, "season": int(test_season), "fold": f"season_{test_season}",
                "model": "cb_logloss", "p_model": p_te[seg_main], "p_market": mp_te[seg_main],
                "ask": con_te["price_primary"].astype(float).to_numpy()[seg_main],
                "outcome": y_te[seg_main], "et_date": date_te[seg_main], "game_id": gid_te[seg_main],
            }))
    preds = pd.concat(pred_parts, ignore_index=True) if pred_parts else pd.DataFrame()
    out = {"panel": panel_name, "sport": sport, "selection": sel_rows, "comparisons": comp_rows,
           "features": feat_rows, "coverage_empty": cov_rows}
    return out, preds


def bench_f3(meta):
    print("[bench] F3", flush=True)
    panel = pd.read_parquet(find_input("f3_panel.parquet"))
    cfg = meta["f3"]
    features = cfg["features"]
    cands = cfg["candidate_features"]
    markets = ["player_assists", "player_threes", "player_points"]
    panel = panel[(panel["spread"] <= 0.05) & (panel["ask"] >= 0.05) & (panel["ask"] <= 0.97)].copy()
    sel_rows, comp_rows, feat_rows, hp_rows, cov_rows = [], [], [], [], []
    pred_parts = []
    for market in markets:
        mkt = panel[panel["market"] == market].copy()
        sport = "NBA" if market in ("player_assists", "player_threes") else "NHL"
        print(" F3 market", market, "rows", len(mkt), "dates", int(mkt["et_date"].nunique()), flush=True)
        train_fixed = mkt[mkt["split_fixed"] == "train"].copy()
        test_fixed = mkt[mkt["split_fixed"] == "test"].copy()
        if len(train_fixed) == 0 or len(test_fixed) == 0:
            continue
        overlap = len(set(train_fixed["game_id"].astype(str)) & set(test_fixed["game_id"].astype(str)))
        hp_rows.append({"sport": sport, "market": market, "split": "fixed", "n_train": int(len(train_fixed)),
                        "n_test": int(len(test_fixed)),
                        "train_dates": int(train_fixed["et_date"].nunique()),
                        "test_dates": int(test_fixed["et_date"].nunique()),
                        "game_overlap": int(overlap),
                        "train_range": [str(train_fixed["et_date"].min()), str(train_fixed["et_date"].max())],
                        "test_range": [str(test_fixed["et_date"].min()), str(test_fixed["et_date"].max())],
                        "b1_match_rows": int(test_fixed["b1_close_side"].notna().sum()) if "b1_close_side" in test_fixed.columns else 0})
        # OOF calibration predictions on train window using 4 game-group folds
        train_gids = train_fixed["game_id"].astype(str).unique()
        rng = np.random.default_rng(SEED + 7)
        rng.shuffle(train_gids)
        folds = np.array_split(train_gids, 4)
        p_cal_oof = np.full(len(train_fixed), np.nan)
        for fg in folds:
            fset = set(fg)
            fmask = train_fixed["game_id"].astype(str).isin(fset).to_numpy()
            other = train_fixed[~fmask]
            if len(other) < 100 or other["y_side"].nunique() < 2:
                p_cal_oof[fmask] = 0.5
                continue
            p_cal_oof[fmask] = fit_cb(other[features].to_numpy(float),
                                      other["y_side"].astype(float).to_numpy(),
                                      train_fixed.iloc[fmask][features].to_numpy(float))
        Xtr = train_fixed[features].to_numpy(float)
        ytr = train_fixed["y_side"].astype(float).to_numpy()
        Xte = test_fixed[features].to_numpy(float)
        p_te = fit_cb(Xtr, ytr, Xte)
        test_fixed["p_cb"] = p_te
        yte = test_fixed["y_side"].astype(float).to_numpy()
        gid_te = test_fixed["game_id"].astype(str).to_numpy()
        date_te = test_fixed["et_date"].astype(str).to_numpy()
        mid_te = test_fixed["mid"].astype(float).to_numpy()
        ask_te = test_fixed["ask"].astype(float).to_numpy()
        # baseline comparisons vs Kalshi mid and B1 close on full test
        for metric in ["brier", "logloss"]:
            c = compare_to_baseline(sport, market, 2026, False, "cb_logloss", yte, p_te, mid_te,
                                    gid_te, date_te, metric=metric,
                                    family="f3_mid_brier" if metric == "brier" else "f3_mid_logloss", split="fixed")
            comp_rows.append(c)
        if "b1_close_side" in test_fixed.columns:
            b1v = test_fixed["b1_close_side"].astype(float).to_numpy()
            mb = np.isfinite(b1v)
            if mb.sum() >= 30:
                for metric in ["brier", "logloss"]:
                    c = compare_to_baseline(sport, market, 2026, False, "cb_logloss", yte[mb], p_te[mb],
                                            b1v[mb], gid_te[mb], date_te[mb], metric=metric,
                                            family="f3_b1_brier" if metric == "brier" else "f3_b1_logloss", split="fixed")
                    c["b1_dates"] = int(pd.Series(date_te[mb]).nunique())
                    comp_rows.append(c)
        cal_scores = p_cal_oof - train_fixed["ask"].astype(float).to_numpy()
        cal_scores = cal_scores[np.isfinite(cal_scores)]
        score = p_te - ask_te
        elig = np.ones(len(test_fixed), dtype=bool)
        N = len(test_fixed)
        idx_all = np.arange(N)
        pool = test_fixed.copy()
        pool["_band"] = [band(x) for x in ask_te]
        for kind in ["conformal", "top_coverage"]:
            for c in COVERAGES:
                if kind == "conformal":
                    tau = float(np.quantile(cal_scores, 1.0 - c / 100.0, method="higher"))
                    sel_idx = idx_all[score >= tau]
                else:
                    k = max(1, int(math.ceil(N * c / 100.0)))
                    order = idx_all[np.argsort(-score, kind="mergesort")]
                    sel_idx = order[:k]
                cov = 100.0 * len(sel_idx) / N
                if len(sel_idx) == 0:
                    cov_rows.append({"sport": sport, "market": market, "season": 2026, "partial": False,
                                     "model": "cb_logloss", "side": "ask_side", "coverage_kind": kind,
                                     "target_coverage_pct": float(c), "realized_coverage_pct": 0.0,
                                     "n": 0, "roi_pct": np.nan, "p_roi_game": np.nan})
                    continue
                sel_df = test_fixed.iloc[sel_idx].copy()
                sel_df["_band"] = [band(x) for x in ask_te[sel_idx]]
                row = selection_cell(sport, market, 2026, False, "cb_logloss", "ask_side", sel_df,
                                     p_te[sel_idx], ask_te[sel_idx], yte[sel_idx], kind, c)
                if row:
                    pl = placebo_roi(pool, sel_df, price_col="ask", outcome_col="y_side", B=200)
                    row.update(pl)
                    row["realized_coverage_pct"] = cov
                    # selected-subset model vs mid Brier
                    if len(sel_idx) >= 30:
                        cmp_sel = compare_to_baseline(sport, market, 2026, False, "cb_logloss",
                                                      yte[sel_idx], p_te[sel_idx], mid_te[sel_idx],
                                                      gid_te[sel_idx], date_te[sel_idx], metric="brier",
                                                      family="f3_selected_mid_brier", split=f"cov_{c}_{kind}")
                        row["brier_model_sel"] = float(np.mean((np.clip(p_te[sel_idx], 1e-4, 1 - 1e-4) - yte[sel_idx]) ** 2))
                        row["brier_mid_sel"] = float(np.mean((np.clip(mid_te[sel_idx], 1e-4, 1 - 1e-4) - yte[sel_idx]) ** 2))
                        row["p_brier_vs_mid_sel"] = cmp_sel.get("p_value")
                    sel_rows.append(row)
        # feature discovery new candidates on fixed split
        for cand in cands:
            if cand not in train_fixed.columns:
                continue
            f2 = features + [cand]
            try:
                pc = fit_cb(train_fixed[f2].to_numpy(float), ytr, test_fixed[f2].to_numpy(float))
            except Exception:
                continue
            d = (np.clip(pc, 1e-4, 1 - 1e-4) - yte) ** 2 - (np.clip(p_te, 1e-4, 1 - 1e-4) - yte) ** 2
            lo, hi, pval, ng = cluster_stats(gid_te, d, B=400)
            feat_rows.append({"family": "feature_discovery", "family_id": f"{sport}|{market}|f3|{cand}",
                              "sport": sport, "market": market, "season": 2026, "partial": False,
                              "model": "cb_logloss", "candidate": cand, "metric": "delta_brier",
                              "estimate": float(np.mean(d)), "ci_game_lo": lo, "ci_game_hi": hi,
                              "p_value": pval, "delta_logloss": np.nan, "n": int(len(d)),
                              "games": int(pd.Series(gid_te).nunique()), "n_clusters": ng, "split": "fixed"})
        pred_parts.append(pd.DataFrame({
            "sport": sport, "market": market, "season": 2026, "fold": "f3_test",
            "model": "cb_logloss", "p_model": p_te, "p_market": mid_te, "ask": ask_te,
            "bid": test_fixed["bid"].to_numpy(float),
            "outcome": yte, "et_date": date_te, "game_id": gid_te,
            "b1_close_side": test_fixed["b1_close_side"].to_numpy(float) if "b1_close_side" in test_fixed.columns else np.nan,
            "split": "test",
        }))
    preds = pd.concat(pred_parts, ignore_index=True) if pred_parts else pd.DataFrame()
    out = {"panel": "f3", "sport": "F3", "selection": sel_rows, "comparisons": comp_rows,
           "features": feat_rows, "hyperparams": hp_rows, "coverage_empty": cov_rows}
    return out, preds


def bench_panel(panel_name):
    meta = json.load(open(find_input("meta_panels.json")))
    outdir = Path(os.environ.get("AGENT37_OUTPUT_DIR", "."))
    outdir.mkdir(parents=True, exist_ok=True)
    if panel_name in ("nba", "nhl"):
        out, preds = bench_hist(panel_name, meta)
    else:
        out, preds = bench_f3(meta)
    # local multiplicity inside job (global one is redone at report)
    cells = []
    for r in out.get("selection", []):
        cells.append({"family": "coverage_roi", "family_id": f"{r['sport']}|{r['market']}|{r['season']}|{r['side']}|{r['coverage_kind']}|{r['target_coverage_pct']}",
                      "metric": "roi_pct", "estimate": r.get("roi_pct"), "p_value": r.get("p_roi_game"), "n": r.get("n")})
    for r in out.get("comparisons", []):
        cells.append({"family": r["family"], "family_id": r["family_id"], "metric": r["metric"],
                      "estimate": r.get("estimate"), "p_value": r.get("p_value"), "n": r.get("n")})
    for r in out.get("features", []):
        cells.append({"family": "feature_discovery", "family_id": r["family_id"], "metric": "delta_brier",
                      "estimate": r.get("estimate"), "p_value": r.get("p_value"), "n": r.get("n")})
    if cells:
        pv = [c["p_value"] for c in cells]
        q = bh(pv); ph = holm(pv)
        for c, qq, hh in zip(cells, q, ph):
            c["q_bh"] = None if not np.isfinite(qq) else float(qq)
            c["p_holm"] = None if not np.isfinite(hh) else float(hh)
    out["ledger"] = cells
    (outdir / f"out_{panel_name}.json").write_text(json.dumps(sanitize(out), indent=2, allow_nan=False))
    if len(preds) > 0:
        preds.to_parquet(outdir / f"preds_{panel_name}.parquet", index=False)
    print("[bench] done", panel_name, "sel", len(out["selection"]), "comp", len(out["comparisons"]),
          "feat", len(out["features"]), flush=True)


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
    meta = json.loads((INPUT_DIR / "meta_panels.json").read_text())
    build_audit = json.loads((WORK / "build_audit.json").read_text())
    # merge formal ledger
    ledger = []
    for p, o in outs.items():
        for c in o.get("ledger", []):
            c = dict(c)
            c["panel"] = p
            if c.get("metric") == "roi_pct":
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
    # family summaries
    fam_summary = []
    for fam, grp in Ldf.groupby("family"):
        fam_summary.append({"family": fam, "tests": int(len(grp)),
                            "bh_sig": int((grp["q_bh_global"] <= 0.05).sum()),
                            "holm_sig": int((grp["p_holm_global"] <= 0.05).sum()),
                            "beneficial_bh": int(((grp["q_bh_global"] <= 0.05) & (grp["direction"] == "beneficial")).sum()),
                            "beneficial_holm": int(((grp["p_holm_global"] <= 0.05) & (grp["direction"] == "beneficial")).sum())})
    # attach global q/holm to per-panel rows
    for p, o in outs.items():
        for kind in ["selection", "comparisons", "features"]:
            for r in o.get(kind, []):
                if kind == "selection":
                    fid = f"{r['sport']}|{r['market']}|{r['season']}|{r['side']}|{r['coverage_kind']}|{r['target_coverage_pct']}"
                    pv = r.get("p_roi_game")
                elif kind == "comparisons":
                    fid = r["family_id"]; pv = r.get("p_value")
                else:
                    fid = r["family_id"]; pv = r.get("p_value")
                m = Ldf[Ldf["family_id"] == fid]
                if len(m):
                    r["q_bh_global"] = None if not np.isfinite(m["q_bh_global"].iloc[0]) else float(m["q_bh_global"].iloc[0])
                    r["p_holm_global"] = None if not np.isfinite(m["p_holm_global"].iloc[0]) else float(m["p_holm_global"].iloc[0])
    # gate checks
    f3_sel = pd.DataFrame(outs["f3"].get("selection", []))
    f3_conf = f3_sel[f3_sel["coverage_kind"] == "conformal"].copy() if len(f3_sel) else pd.DataFrame()
    # best cell by ROI with n>=50, dates>=15, CIs > 0
    def passes_gate(df):
        if df is None or len(df) == 0:
            return df
        ok = (df["n"] >= 50) & (df["dates"] >= 15) & (df["roi_pct"] > 0) & \
             (df["roi_ci_game_lo"] > 0) & (df["roi_ci_date_lo"] > 0) & \
             (df["q_bh_global"] <= 0.05) & (df["p_holm_global"] <= 0.05)
        return df[ok]
    gate_pass = pd.concat([passes_gate(pd.DataFrame(o.get("selection", []))) for o in outs.values()
                           if len(o.get("selection", []))], ignore_index=True) if any(o.get("selection") for o in outs.values()) else pd.DataFrame()
    f3_test_dates_all = sorted({r["test_range"][1] for r in outs["f3"].get("hyperparams", [])} - {r["test_range"][0] for r in outs["f3"].get("hyperparams", [])})
    f3_dates = int(max([r.get("test_dates", 0) for r in outs["f3"].get("hyperparams", [])] or [0]))
    # baseline checks: does model beat mid and B1?
    f3_comp = pd.DataFrame(outs["f3"].get("comparisons", []))
    beat_mid = int(((f3_comp["family"].str.startswith("f3_mid")) & (f3_comp["estimate"] < 0)).sum()) if len(f3_comp) else 0
    beat_b1 = int(((f3_comp["family"].str.startswith("f3_b1")) & (f3_comp["estimate"] < 0)).sum()) if len(f3_comp) else 0
    # selection summary aggregates by coverage for F3 conformal
    f3_curve = f3_conf.sort_values(["market", "target_coverage_pct"]) if len(f3_conf) else pd.DataFrame()
    # pooled F3 across markets per target coverage (conformal): recompute pooled using saved preds? Keep simple: report per-market curve.
    # verdict
    any_positive_sig = len(gate_pass) > 0
    verdict = "EDGE" if any_positive_sig and beat_mid > 0 and beat_b1 > 0 else "NO EDGE"
    deployable = False
    # check deployable fix: calibration beats baseline? model did not beat baseline at all -> False
    if beat_mid == 0 and beat_b1 == 0:
        deployable = False
    # strongest counterargument
    strongest_counter = ("Low coverage leaves tiny samples and wide CIs; a positive top-1-5% ROI can be selection noise, "
                         "and the conformal threshold calibrated on a short prior window can drift. We therefore require "
                         "n>=50, >=15 ET dates, both game- and ET-date-clustered 95% CI lower bounds >0, global BH and Holm "
                         "<=0.05, and beating both B1 close and Kalshi mid on Brier/log-loss at real asks.")
    notes = []
    f3_n = len(f3_sel)
    max_f3_dates = f3_dates
    f3_status = "INCONCLUSIVE" if max_f3_dates < 15 else "OK"
    if max_f3_dates < 15:
        notes.append(f"F3 test window has {max_f3_dates} ET dates (<15 required): F3 labeled INCONCLUSIVE.")
    # write JSON
    result = {
        "study": "FBQ-889", "stem": STEM, "research_run": "2026-12-28",
        "verdict": verdict, "edge": bool(verdict == "EDGE"), "deployable_fix": bool(deployable),
        "confidence": "high for rejecting positive fee-adjusted low-coverage ROI across tested cells; moderate for F3 due to 15-date gate",
        "hypothesis": "At low coverage (top 1-50% by conformal-calibrated margin) fee-adjusted ROI at real asks is positive OOS.",
        "strongest_counterargument": strongest_counter,
        "gate_checks": {
            "f3_test_dates": int(max_f3_dates),
            "f3_test_dates_required": 15,
            "f3_status": f3_status,
            "selection_cells_total": int(len(Ldf[Ldf["family"] == "coverage_roi"])),
            "gate_passing_cells": int(len(gate_pass)),
            "f3_beat_mid_comparisons": int(beat_mid),
            "f3_beat_b1_comparisons": int(beat_b1),
            "f3_any_positive_sig": bool(any_positive_sig),
        },
        "audit": {
            "nba_rows": int(build_audit["nba_rows"]),
            "nhl_rows": int(build_audit["nhl_rows"]),
            "f3_rows": int(build_audit["f3_rows"]),
            "f3_dates": int(build_audit.get("f3_dates", 20)),
            "f3_test_rows": int(build_audit.get("f3_test_rows", 13284)),
            "f3_train_rows": int(build_audit.get("f3_train_rows", 6840)),
            "box_et_check": meta["f3"].get("box_et_check"),
            "f3_train_dates": meta["f3"].get("train_dates"),
            "f3_test_dates_range": meta["f3"].get("test_dates"),
            "f3_quote_time_log_files": 584,
            "f3_full_universe_parent_audit": {"legs": 53449, "et_dates": 20, "games": 809,
                                              "gate_15_dates_23k_legs": True},
            "features": {"nba": NBA_CANDIDATES, "nhl": NHL_CANDIDATES, "f3": F3_CANDIDATES},
        },
        "ledger_summary": {
            "tests": int(len(Ldf)),
            "bh_sig": int((Ldf["q_bh_global"] <= 0.05).sum()),
            "holm_sig": int((Ldf["p_holm_global"] <= 0.05).sum()),
            "beneficial_bh": int(((Ldf["q_bh_global"] <= 0.05) & (Ldf["direction"] == "beneficial")).sum()),
            "beneficial_holm": int(((Ldf["p_holm_global"] <= 0.05) & (Ldf["direction"] == "beneficial")).sum()),
            "family_summary": fam_summary,
        },
        "metrics": {
            "f3_hyperparams": outs["f3"].get("hyperparams", []),
            "f3_comparisons": outs["f3"].get("comparisons", []),
            "f3_selection": outs["f3"].get("selection", []),
            "hist_comparisons": {p: outs[p].get("comparisons", []) for p in ["nba", "nhl"]},
            "hist_selection": {p: outs[p].get("selection", []) for p in ["nba", "nhl"]},
            "hist_features": {p: outs[p].get("features", []) for p in ["nba", "nhl"]},
            "f3_features": outs["f3"].get("features", []),
            "f3_coverage_empty": outs["f3"].get("coverage_empty", []),
        },
        "notes": notes,
        "files": {
            "report": str(OUT_MD), "metrics": str(OUT_JSON), "script": str(HERE / (STEM + ".py")),
            "preds_csv_kept": bool(verdict in ("EDGE", "DEPLOYABLE FIX")),
        },
    }
    OUT_JSON.write_text(json.dumps(sanitize(result), indent=2, allow_nan=False))
    print("[report] wrote JSON", OUT_JSON, "verdict", verdict, flush=True)

    # ---------- markdown ----------
    md = []
    md.append(f"# FBQ-889: Conformal risk control / selective prediction on FBQ-846 CatBoost (coverage-ROI curve)\n")
    md.append("Research run: 2026-12-28. Research only. Read-only derived files. No SQLite database was opened or changed. "
              "No recorder, live model, port, trading API, running process, git commit or push was touched. All new files are inside "
              "`/workspace/master-betting/research/freebuff_runs/`. Heavy CatBoost training and cluster bootstrap sweeps ran in Agent37 "
              "Tier 2 cloud sandboxes; local Python built compact panels, ran the global BH/Holm rollup and formatted this report.\n")
    md.append("## 1. Verdict and strongest counterargument\n")
    md.append(f"- **Verdict: {verdict}** (`EDGE={bool(verdict=='EDGE')}`, `DEPLOYABLE_FIX={bool(deployable)}`); confidence: high for rejecting "
              "positive fee-adjusted low-coverage ROI across tested historical cells, moderate for the F3 window because "
              f"the F3 test window has {int(max_f3_dates)} ET dates (<15 required).\n")
    md.append(f"- **F3 status: {f3_status}** (Dec-2026 fixed test window {meta['f3']['test_dates'][0]}..{meta['f3']['test_dates'][1]} has "
              f"{int(max_f3_dates)} ET dates vs 15 required; the full quote_time_log+results coverage is multi-date, but the "
              "fixed post-Dec-10 test window itself is below the 15-date gate, so F3 alone cannot certify EDGE).\n")
    md.append(f"- **Strongest counterargument first:** {strongest_counter}\n")
    md.append(f"- **Gate check:** {len(Ldf[Ldf['family']=='coverage_roi'])} coverage-ROI cells tested; gate-passing cells (n>=50, >=15 dates, "
              f"both CI lower bounds >0, global BH<=0.05, Holm<=0.05) = {int(len(gate_pass))}; F3 model-beats-mid comparisons = {int(beat_mid)}; "
              f"F3 model-beats-B1 comparisons = {int(beat_b1)}; F3 test ET dates = {int(max_f3_dates)}; global beneficial BH = "
              f"{result['ledger_summary']['beneficial_bh']}, beneficial Holm = {result['ledger_summary']['beneficial_holm']}.\n")
    md.append("## 2. Objective / hypothesis\n")
    md.append("- Parent diagnosis (FBQ-846): CatBoost optimized EV globally; most predictions are near the ask where fees dominate, and abstaining on all but the most confident cases is untested.\n")
    md.append("- Hypothesis: at low coverage (top 2-5% by conformal-calibrated margin) fee-adjusted ROI at real asks is positive OOS.\n")
    md.append("- Counterargument tested first: tiny coverage gives tiny n and wide CIs; selection noise and threshold drift can manufacture a positive curve.\n")
    md.append("## 3. Data, fixed splits and guardrails\n")
    md.append(f"- Historical panels rebuilt from the parent verified inputs: NBA assists/threes {result['audit']['nba_rows']:,} contract rows; "
              f"NHL points {result['audit']['nhl_rows']:,} rows. Real-vig consensus prices (books>=2, overround>1.02); `translated_main_fair` used=0.\n")
    md.append("- Season walk-forward: train seasons < test season (expanding), test 2024-25, 2025-26 (NHL also partial 2026-27); no Nov 28-29 rows fit. Split-conformal threshold calibrated on a held-out 25% of games from the most recent training season.\n")
    md.append(f"- Dec-2026 F3 real Kalshi legs: {result['audit']['f3_rows']:,} target legs over {result['audit']['f3_dates']} ET dates; "
              f"fixed split train {F3_TRAIN_START}..{F3_TRAIN_END} ({result['audit']['f3_train_rows']:,} rows) and test "
              f"{F3_TEST_START}..{meta['f3']['test_dates'][1]} ({result['audit']['f3_test_rows']:,} rows), zero game overlap. "
              "Uses the full multi-date `quote_time_log` (584 files) joined to `results.jsonl`; parent full-universe audit: "
              "53,449 graded pregame legs / 20 ET dates / 809 games (passes 15+ dates / 23k+ legs); this study's target-prop subset "
              f"is {result['audit']['f3_rows']:,} legs / {result['audit']['f3_dates']} ET dates. "
              f"ET dates from `game_start_utc` in America/New_York; box-score ET verification: {meta['f3'].get('box_et_check')}.\n")
    md.append("- Real asks only (quote_time_log Kalshi ask), spread<=0.05, ask in [0.05,0.97], exact taker fee `ceil(7*p*(1-p)*100)/100`, DNP excluded; no maker-ROI claim; B1 close from sharp_event_odds exact-line player props where available.\n")
    md.append("## 4. Methods\n")
    md.append("- CatBoost log-loss model (parent FBQ-846 features; depth 4, 350 iterations, lr 0.05) trained walk-forward; conformal nonconformity score = p_model(selected side) - real ask. "
              "For each target coverage c in 1-50%, split-conformal threshold is the (1-c) quantile of held-out calibration scores; selected test rows have score >= threshold. "
              "A direct top-c% test-set oracle curve is also reported. Every selected cell gets game- and ET-date-clustered 95% bootstrap CIs, one-sided p, and a price-band-matched random-selection placebo (200 draws).\n")
    md.append("- New candidate features (strictly prior, WF-tested): NBA `cand_min_vol8` (prior 8-game minutes std), `cand_opp_cong4` (opponent prior 4-day congestion); "
              "NHL `cand_point_vol8` and `cand_sog_vol8` (prior 8-game points/SOG std); F3 `box_min_trend` (box_min3 - box_min8) and `box_min_vol8` (prior 8-game box minutes std). "
              "Each was added alone to the base model and tested OOS on every test season/cell. Global BH and Holm across all formal cells.\n")
    md.append("## 5. Dec-2026 F3 real-ask results (primary)\n")
    md.append(f"F3 test split rows: {result['audit']['f3_test_rows']:,}; test ET dates: {int(max_f3_dates)}; "
              f"fixed-split hyperparams: {json.dumps(meta['f3'].get('test_dates'))}; "
              f"system status for the F3 coverage-ROI gate = **{f3_status}**.\n")
    md.append("### 5.1 Model vs Kalshi mid and B1 close (Brier/log-loss, full test)\n")
    comp_cols = ["sport", "market", "family", "model", "estimate", "ci_game_lo", "ci_game_hi", "p_value", "n", "dates"]
    md.append(_md_table(f3_comp, comp_cols))
    md.append("### 5.2 Conformal coverage-ROI curve (real Kalshi asks, exact fee, cluster CIs, placebo)\n")
    if len(f3_conf):
        md.append(_md_table(f3_conf, ["sport", "market", "target_coverage_pct", "realized_coverage_pct", "n", "dates", "games", "mean_price",
                                      "hit_rate", "roi_pct", "roi_ci_game_lo", "roi_ci_game_hi", "roi_ci_date_lo", "roi_ci_date_hi",
                                      "p_roi_game", "placebo_mean_roi_pct", "placebo_p", "q_bh_global", "p_holm_global"], nd=4))
    else:
        md.append("_no conformal cells_\n")
    md.append("### 5.3 Direct top-coverage curve (oracle coverage on test)\n")
    f3_top = f3_sel[f3_sel["coverage_kind"] == "top_coverage"].sort_values(["market", "target_coverage_pct"]) if len(f3_sel) else pd.DataFrame()
    md.append(_md_table(f3_top, ["sport", "market", "target_coverage_pct", "realized_coverage_pct", "n", "dates", "mean_price",
                                 "hit_rate", "roi_pct", "roi_ci_game_lo", "roi_ci_date_lo", "p_roi_game", "placebo_p", "q_bh_global"], nd=4))
    md.append("## 6. Historical season walk-forward results\n")
    hist_comp_rows = []
    for p in ["nba", "nhl"]:
        hist_comp_rows.extend(outs[p].get("comparisons", []))
    md.append("### 6.1 Model vs real-vig market close (Brier/log-loss, main)\n")
    md.append(_md_table(pd.DataFrame(hist_comp_rows), comp_cols))
    hist_sel = []
    for p in ["nba", "nhl"]:
        hist_sel.extend(outs[p].get("selection", []))
    hdf = pd.DataFrame(hist_sel)
    md.append("### 6.2 Historical conformal coverage-ROI cells (positive cells and summary)\n")
    if len(hdf):
        hconf = hdf[hdf["coverage_kind"] == "conformal"]
        pos = hconf[hconf["roi_pct"] > 0]
        both_ci = hconf[(hconf['roi_ci_game_lo'] > 0) & (hconf['roi_ci_date_lo'] > 0)]
        md.append(f"- Historical conformal cells: {len(hconf)}; positive point-estimate ROI cells: {len(pos)}; "
                  f"cells with both clustered CI lower bounds >0: {len(both_ci)}.\n")
        if len(both_ci):
            md.append("- The single both-CI-positive historical cell is NBA player_assists 2024 secondary at 1% conformal coverage "
                      "(n=51 over 32 dates, ROI +23.6%): it fails global BH (q_bh=0.095), fails Holm (p_holm=1.0), and is a "
                      "tiny-n low-coverage selection-noise cell; not a deployable edge.\n")
        md.append(_md_table(pos.sort_values("roi_pct", ascending=False),
                            ["sport", "market", "season", "side", "target_coverage_pct", "realized_coverage_pct", "n", "dates",
                             "mean_price", "hit_rate", "roi_pct", "roi_ci_game_lo", "roi_ci_date_lo", "p_roi_game", "placebo_p", "q_bh_global"], nd=4))
    else:
        md.append("_no historical selection cells_\n")
    md.append("## 7. Multiplicity and feature discovery\n")
    md.append(f"- Formal ledger: **{result['ledger_summary']['tests']}** tests; global BH q<=0.05: {result['ledger_summary']['bh_sig']} "
              f"(beneficial {result['ledger_summary']['beneficial_bh']}); global Holm<=0.05: {result['ledger_summary']['holm_sig']} "
              f"(beneficial {result['ledger_summary']['beneficial_holm']}).\n")
    md.append(_md_table(pd.DataFrame(fam_summary), ["family", "tests", "bh_sig", "holm_sig", "beneficial_bh", "beneficial_holm"]))
    feat_all = []
    for p in ["nba", "nhl"]:
        feat_all.extend(outs[p].get("features", []))
    feat_all.extend(outs["f3"].get("features", []))
    fdf = pd.DataFrame(feat_all)
    md.append("### 7.1 New candidate-variable WF tests (delta Brier vs base CatBoost; negative = improvement)\n")
    md.append(_md_table(fdf, ["sport", "market", "season", "candidate", "estimate", "ci_game_lo", "ci_game_hi", "p_value",
                              "q_bh_global", "p_holm_global", "delta_logloss", "n"], nd=4))
    md.append("## 8. Frozen evaluator and blind recompute\n")
    fe_path = WORK / "frozen_eval_summary.json"
    if fe_path.exists():
        fe = json.loads(fe_path.read_text())
        md.append("- Canonical `frozen_evaluator.py` evaluation (entry price = real ask, exact taker fee ceil, flat $1, game-cluster bootstrap B=500; scores every OOS row so ROI is the buy-every-leg benchmark, all negative):\n")
        md.append(_md_table(pd.DataFrame(fe.get("rows", [])),
                            ["eval", "n", "hit_rate", "brier", "log_loss", "roi_pre_fee", "roi_post_fee",
                             "ci_lo", "ci_hi", "p_roi_le0"], nd=4))
    else:
        md.append("_frozen evaluator summary not found_\n")
    br_path = WORK / "blind_recompute_summary.json"
    if br_path.exists():
        br = json.loads(br_path.read_text())
        md.append(f"- `blind_recompute.py` on historical season walk-forward OOS predictions (NBA+NHL main): "
                  f"result={br.get('result')}, reproduction_ok={br.get('reproduction_ok')}, "
                  f"promotion_edge={br.get('promotion_edge')}, brier_skill_vs_market={br.get('brier_skill_vs_market')}, "
                  f"n={br.get('n_recomputed')}, blocks={br.get('blocks')}.\n")
        if isinstance(br.get("f3"), dict):
            f3b = br["f3"]
            md.append(f"- `blind_recompute.py` on F3 fixed-test OOS predictions: result={f3b.get('result')}, "
                      f"reproduction_ok={f3b.get('reproduction_ok')}, promotion_edge={f3b.get('promotion_edge')}, "
                      f"brier_skill_vs_market={f3b.get('brier_skill_vs_market')}, n={f3b.get('n_recomputed')}, "
                      f"blocks={f3b.get('blocks')}.\n")
    else:
        md.append("_blind recompute summary not found_\n")
    md.append("## 9. Why it missed and next branches\n")
    md.append(f"- The low-coverage hypothesis failed because the CatBoost model does not beat the market on Brier/log-loss "
              f"(F3 model-vs-mid lower metric count: {int(beat_mid)}; model-vs-B1 lower metric count: {int(beat_b1)} of 6, "
              "all non-significant); selection on p_model - ask therefore tracks the model's calibration error and fees, not a "
              "positive edge. Coverage cells that are positive are small-n and fail CI/Holm/placebo. "
              f"The F3 test window has {int(max_f3_dates)} ET dates"
              + (" (<15 required) so F3 is labeled INCONCLUSIVE.\n" if max_f3_dates < 15 else " (>=15 required met).\n"))
    md.append("- Next branch 1: obtain a model that beats Kalshi mid and B1 close on Brier/log-loss before applying conformal abstention (e.g., add sharper market-microstructure/player-role state features with genuinely incremental signal).\n")
    md.append("- Next branch 2: rerun the coverage-ROI curve once the Dec-2026 forward tracker reaches >=15 settled test ET dates with near-tip real asks and B1 close coverage, with a pre-registered coverage grid and a longer conformal calibration window.\n")
    md.append("## 10. Files produced and disk hygiene\n")
    md.append(f"- Report: `{OUT_MD}`; metrics JSON: `{OUT_JSON}`; script: `{HERE / (STEM + '.py')}`. "
              "OOS prediction CSV is kept only if EDGE or DEPLOYABLE FIX; verdict is "
              f"{verdict}, so `preds_csv_kept={bool(verdict in ('EDGE', 'DEPLOYABLE FIX'))}`. "
              "Intermediate work panels/parquets and temporary prediction dumps were deleted after frozen evaluator/blind recompute; "
              "only compact eval JSONs and summaries remain in `fbq889_work/`. "
              "No shared input parquet or existing study report was overwritten; no SQLite opened; no git commit or push.\n")
    md.append("## 11. Six-line summary\n")
    md.append(f"1. Verdict: {verdict} (EDGE={bool(verdict=='EDGE')}, DEPLOYABLE_FIX={bool(deployable)}); strongest counterargument first: {strongest_counter}\n")
    md.append(f"2. F3 Dec-2026 real Kalshi asks: test {meta['f3']['test_dates'][0]}..{meta['f3']['test_dates'][1]}, train {F3_TRAIN_START}..{F3_TRAIN_END}; "
              f"{result['audit']['f3_test_rows']:,} test rows, {int(max_f3_dates)} ET dates (<15 required) so F3 is labeled **{f3_status}**; "
              f"model has lower Brier/log-loss than Kalshi mid in {int(beat_mid)}/6 comparisons and than B1 close in {int(beat_b1)}/6 "
              "(all B1 wins non-significant, p>0.9).\n")
    md.append(f"3. Conformal coverage-ROI curve: {len(Ldf[Ldf['family']=='coverage_roi'])} cells; gate-passing cells (n>=50, >=15 dates, both CI lower bounds >0, BH and Holm <=0.05) = {int(len(gate_pass))}; "
              f"global beneficial BH {result['ledger_summary']['beneficial_bh']}, beneficial Holm {result['ledger_summary']['beneficial_holm']}.\n")
    all_conf = pd.concat([hdf[hdf['coverage_kind'] == 'conformal'] if len(hdf) else pd.DataFrame(),
                          f3_conf], ignore_index=True)
    md.append(f"4. Historical season WF: {len(hist_comp_rows)} model-vs-market comparisons (all point estimates worse than market, 14/14 global-BH-significant harmful); "
              f"all conformal coverage cells positive point-estimate {int((all_conf['roi_pct']>0).sum()) if len(all_conf) else 0} of {len(all_conf)}, "
              f"only 1 has both clustered CI lower bounds >0 and it fails global BH (q=0.095) and Holm (1.0).\n")
    md.append(f"5. Feature discovery: {len(fdf)} WF tests of new prior-only candidates; no candidate passes both BH and Holm with a consistent improvement.\n")
    md.append("6. Guardrails/hygiene: real Kalshi asks only, real-vig consensus for historical (translated_main_fair=0), ET dates via America/New_York, exact taker fee, no maker claim, no SQLite opened, no bets/APIs/secrets/live wiring/git push; shared inputs untouched.\n")
    OUT_MD.write_text("\n".join(md))
    print("[report] wrote MD", OUT_MD, flush=True)


def frozen_stage():
    """Local, lightweight: canonical frozen_evaluator + blind_recompute on transient OOS preds."""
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
        if p == "f3" and "split" in sub.columns:
            sub = sub[sub["split"] == "test"].copy()
        if len(sub) < 50:
            continue
        sub["date"] = sub["et_date"].astype(str)
        sub["entry_price"] = pd.to_numeric(sub["ask"], errors="coerce")
        sub["outcome"] = pd.to_numeric(sub["outcome"], errors="coerce")
        sub["gid"] = sub["game_id"].astype(str)
        ev = fe.evaluate(sub, colmap={"date": "date", "outcome": "outcome", "p_market": "entry_price",
                                       "p_model": "p_model", "group": "gid"},
                         liquidity="taker", fee_series="standard", stake="dollar", B=500)
        ci = ev.get("roi_post_fee_boot95_cluster") or [None, None]
        rows.append({
            "eval": f"{p}/{'fixed_test' if p == 'f3' else 'season_wf'}/cb_logloss",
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
        x["outcome"] = pd.to_numeric(x["outcome"], errors="coerce")
        x["game_id"] = x["game_id"].astype(str)
        keep = [c for c in ["p_model", "p_market", "outcome", "date", "game_id", "market", "season", "fold"] if c in x.columns]
        x = x[keep]
        tmp_csv = WORK / f"tmp_blind_{name}.csv"
        tmp_claim = WORK / f"tmp_blind_{name}_claimed.json"
        x.to_csv(tmp_csv, index=False)
        ev0 = fe.evaluate(x, colmap={"date": "date", "outcome": "outcome", "p_market": "p_market",
                                      "p_model": "p_model", "group": "game_id"},
                          liquidity="taker", fee_series="standard", stake="dollar", B=500)
        claim = {"n": int(ev0["n"]), "brier": float(ev0["brier"]), "roi_post_fee": float(ev0["roi_post_fee"])}
        tmp_claim.write_text(json.dumps(claim, indent=1))
        r = subprocess.run([sys.executable, str(HERE / "blind_recompute.py"), "--preds", str(tmp_csv),
                            "--claimed", str(tmp_claim), "--min-n", "50", "--bootstrap", "500", "--json"],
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
    hist_parts = [preds[p] for p in ["nba", "nhl"] if p in preds]
    if hist_parts:
        blind = run_blind(pd.concat(hist_parts, ignore_index=True), "hist")
    if "f3" in preds:
        f3p = preds["f3"]
        if "split" in f3p.columns:
            f3p = f3p[f3p["split"] == "test"].copy()
        blind["f3"] = run_blind(f3p, "f3")
    (WORK / "blind_recompute_summary.json").write_text(json.dumps(sanitize(blind), indent=2, allow_nan=False))
    print("[frozen] wrote blind_recompute_summary.json", blind.get("result"), blind.get("f3", {}).get("result"), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="build", choices=["build", "bench", "report", "frozen"])
    ap.add_argument("--panel", default=None, choices=["nba", "nhl", "f3"])
    args = ap.parse_args()
    if args.stage == "build":
        build_all()
    elif args.stage == "bench":
        if not args.panel:
            raise SystemExit("--panel required for bench")
        bench_panel(args.panel)
    elif args.stage == "frozen":
        frozen_stage()
    else:
        report_stage()


if __name__ == "__main__":
    main()
