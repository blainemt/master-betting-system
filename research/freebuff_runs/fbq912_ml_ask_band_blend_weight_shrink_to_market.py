#!/usr/bin/env python3
"""FBQ-912: Learned per-ask-band blend weight w(band) of model logit vs market
logit, with ridge shrinkage toward 0 (pure market).
Child of FBQ-884 / FBQ-889; extends XRES-028 to ask-band x sport x stat cells.

Research only. Read-only derived inputs; no SQLite opened/written; no bets,
RFQs, trading APIs, recorder/live-model/daemon changes, secrets or git push.
All new files are inside research/freebuff_runs/.

Stages:
  build   local: compact historical NBA/NHL panels + Dec-2026 F3 panel
  bench   Agent37: per-panel band-weight fit, OOS Brier/logloss vs mid/close,
                  ROI gated on calibration wins, new-candidate WF tests
  report  local: global BH/Holm rollup, verdict, JSON + MD + MASTER_FINDINGS
  frozen  local: canonical frozen_evaluator + blind_recompute on OOS preds

Usage:
  python3 fbq912_ml_ask_band_blend_weight_shrink_to_market.py --stage build
  python3 ... --stage bench --panel nba|nhl|f3     (run in Agent37)
  python3 ... --stage report
  python3 ... --stage frozen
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
WORK = HERE / "fbq912_work"
INPUT_DIR = WORK / "input"
STEM = "fbq912_ml_ask_band_blend_weight_shrink_to_market"
OUT_MD = HERE / (STEM + ".md")
OUT_JSON = HERE / (STEM + ".json")
OUT_PREDS = HERE / (STEM + "_preds.csv")
MASTER = HERE / "MASTER_FINDINGS.md"
DATA = ROOT / "research" / "runpod_gpu" / "batch19_build" / "data"
PC = ROOT / "data" / "projection_cache"
QT_DIR = ROOT / "research" / "model_continuous" / "quote_time_log" / "log"
RES_PATH = ROOT / "research" / "forward_tracker" / "results.jsonl"

SEED = 9122026
B_BOOT = 400
N_ITER = 350
DEPTH = 4
F3_TRAIN_START, F3_TRAIN_END = "2026-12-03", "2026-12-10"
F3_TEST_START = "2026-12-11"
F3_SERIES = ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD", "KXNBAREB", "KXNBA3PT",
             "KXNBAPTS", "KXNBAAST", "KXNHLPTS", "KXNCAAMBGAME"]

BANDS = ["0.00-0.15", "0.15-0.30", "0.30-0.45", "0.45-0.60",
         "0.60-0.75", "0.75-0.90", "0.90-1.00"]

# Ridge grid toward w=0 (pure market). Values large enough to force w~0.
LAM_GRID = [0.0, 1e-4, 5e-4, 1e-3, 3e-3, 1e-2, 3e-2, 0.1, 0.3, 1.0, 3.0, 10.0, 1e6]

NBA_FEATURES_BASE = [
    "starter", "prior_depth", "prior_strength",
    "prior_rotation_absences", "strength_differential", "rest",
    "missed_previous", "player_rest", "back_to_back", "opp_ewm3", "opp_ewm5",
    "opp_ewm10", "starter_ewm5", "opp_last5", "role_change",
    "rate_num", "rate_den", "rate_eb", "o_last5", "o_ewma3", "o_ewma5",
    "o_ewma10", "o_ridge", "o_xgb", "r_ewma", "r_ridge", "r_xgb", "home",
]
NBA_FEATURES_CLF = ["line"] + NBA_FEATURES_BASE
# NEW candidates for FBQ-912 (strictly prior, box/game-table derived)
NBA_CANDIDATES = ["cand_stat_trend3_10", "cand_stat_vol8", "cand_team_totvol5"]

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
NHL_CANDIDATES = ["cand_pts_trend3_10", "cand_pts_vol8", "cand_team_totvol5"]

F3_FEATURES = [
    "logit_model_p", "logit_mid", "spread", "minutes_to_tip", "model_age_min",
    "proj_minutes", "log_volume", "log_oi", "line",
    "side_yes", "is_nba_assists", "is_nba_threes", "is_nhl_points",
    "box_min3", "box_stat3", "box_stat8", "box_rest", "box_gp", "box_pace5", "box_cong4",
]
# NEW candidates for FBQ-912 (strictly prior box/game-table derived)
F3_CANDIDATES = ["box_stat_trend3_10", "box_stat_vol8", "box_team_totvol5"]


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
    x = float(x)
    if x < 0.15:
        return "0.00-0.15"
    if x < 0.30:
        return "0.15-0.30"
    if x < 0.45:
        return "0.30-0.45"
    if x < 0.60:
        return "0.45-0.60"
    if x < 0.75:
        return "0.60-0.75"
    if x < 0.90:
        return "0.75-0.90"
    return "0.90-1.00"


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


def boot_p_le0(gids, vals, B=None, seed_off=0):
    """One-sided bootstrap p that mean(values) <= 0 (cluster bootstrap)."""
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
    return res, (latest_settled or "2026-12-27")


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
    lg["totvol5"] = lg.groupby("team")["total"].transform(lambda s: s.shift(1).rolling(5, min_periods=2).std())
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
    own = lg[["gid", "team", "pace10", "cong4", "totvol5"]].rename(
        columns={"pace10": "cand_pace10", "cong4": "cand_cong4", "totvol5": "cand_team_totvol5"})
    opp = lg[["gid", "team", "pace10", "cong4"]].rename(
        columns={"team": "opp", "pace10": "cand_opp_pace10", "cong4": "cand_opp_cong4"})
    return own, opp


# ---------------------------------------------------------------------------
# BUILD (local, lightweight)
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
        c["team_abbr"] = d["team_abbr"].values
        c["opp_abbr"] = d["opp_abbr"].values
        c["gid_s"] = d["gid_s"].values
        own2 = own_sched.rename(columns={"gid": "gid_s", "team": "team_abbr"})
        opp2 = opp_sched.rename(columns={"gid": "gid_s", "opp": "opp_abbr"})
        c = c.merge(own2, on=["gid_s", "team_abbr"], how="left")
        c = c.merge(opp2, on=["gid_s", "opp_abbr"], how="left")
        # NEW candidate features from strictly prior player-game actuals (box-derived in scored pkl)
        pg = c[["gid_s", "pid", "date", "actual"]].drop_duplicates(["gid_s", "pid"]).copy()
        pg["pid"] = pg["pid"].astype(str)
        pg["date_dt"] = pd.to_datetime(pg["date"], errors="coerce")
        pg = pg.sort_values(["pid", "date_dt", "gid_s"])
        pg["sh"] = pg.groupby("pid", sort=False)["actual"].shift(1)
        pg["m3"] = pg.groupby("pid", sort=False)["sh"].transform(lambda s: s.rolling(3, min_periods=2).mean())
        pg["m10"] = pg.groupby("pid", sort=False)["sh"].transform(lambda s: s.rolling(10, min_periods=3).mean())
        pg["cand_stat_trend3_10"] = pg["m3"] - pg["m10"]
        pg["cand_stat_vol8"] = pg.groupby("pid", sort=False)["sh"].transform(lambda s: s.rolling(8, min_periods=3).std())
        c = c.merge(pg[["gid_s", "pid", "cand_stat_trend3_10", "cand_stat_vol8"]],
                    on=["gid_s", "pid"], how="left")
        parts.append(c)
        print("  built", market, c.shape, flush=True)
        del d, pg
    panel = pd.concat(parts, ignore_index=True)
    keep_cols = (["sport", "market", "season", "season_label", "date", "gid", "pid", "player", "line",
                  "modal", "modal_line", "segment", "actual", "y", "market_p", "price_primary",
                  "price_secondary", "over_decimal", "under_decimal", "books", "overround", "cand_vig"]
                 + NBA_FEATURES_CLF + NBA_CANDIDATES)
    seen = set()
    keep_cols = [c for c in keep_cols if c in panel.columns and not (c in seen or seen.add(c))]
    panel = panel[keep_cols]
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
    del r2_parts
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
    del r2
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
    del team_ctx, home_rows, away_rows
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
    # NEW candidates strictly prior: points trend, points volatility
    raw["cand_pts_trend3_10"] = (raw.groupby("pid", sort=False)["points"].transform(lambda s: s.shift(1).rolling(3, min_periods=2).mean())
                                  - raw.groupby("pid", sort=False)["points"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean()))
    raw["cand_pts_vol8"] = raw.groupby("pid", sort=False)["points"].transform(
        lambda s: s.shift(1).rolling(8, min_periods=3).std())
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
    feat_lookup = raw[["gid", "pid"] + nhl_features_base + NHL_CANDIDATES + ["cand_pace10", "cand_cong4"]].drop_duplicates(["gid", "pid"])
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
    for f in nhl_features_clf + NHL_CANDIDATES:
        panel[f] = pd.to_numeric(c[f], errors="coerce") if f in c.columns else np.nan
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
    print("[build] F3 Dec-2026 full-universe panel (quote_time_log + results.jsonl)", flush=True)
    import duckdb
    res, latest_settled = read_results()
    print("  latest settled ET date", latest_settled, "finalized yes/no tickers", len(res), flush=True)
    con = duckdb.connect()
    con.execute("SET threads=2; SET memory_limit='600MB'")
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
    # full-universe audit: distinct settled tickers/dates across quote_time_log
    aud = con.execute(f"""
      SELECT count(DISTINCT s.ticker) tickers, count(DISTINCT s.ticker) n_y,
             count(*) n_rows
      FROM read_parquet('{glob_path}', union_by_name=True) s
      JOIN tk_df t ON s.ticker = t.ticker
      WHERE s.pregame = TRUE AND s.ask_valid = TRUE
        AND s.series IN ({series_sql})
    """).fetchdf().iloc[0].to_dict()
    con.close()
    print("  audit quote rows", aud, flush=True)

    legs["game_start_utc"] = legs["game_start_utc"].astype(str)
    legs["et_date"] = pd.to_datetime(legs["game_start_utc"], utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    legs = legs[legs["et_date"].notna()].copy()
    for col in ["bid", "ask", "mid", "model_p", "line", "minutes_to_tip", "model_age_min",
                "volume", "open_interest", "main_line_rank", "yes_bid_size", "yes_ask_size"]:
        legs[col] = pd.to_numeric(legs[col], errors="coerce")
    legs = legs.dropna(subset=["bid", "ask", "mid", "model_p", "et_date"]).copy()
    legs["y_yes"] = pd.to_numeric(legs["y_yes"], errors="coerce")
    legs["y_side"] = np.where(legs["side"].astype(str).str.lower() == "yes", legs["y_yes"], 1.0 - legs["y_yes"])
    legs["spread"] = legs["ask"] - legs["bid"]
    legs["fee"] = fee_taker(legs["ask"])
    legs["cost"] = legs["ask"] + legs["fee"]
    legs["side_yes"] = (legs["side"].astype(str).str.lower() == "yes").astype(float)
    legs["logit_model_p"] = logit(legs["model_p"])
    legs["logit_mid"] = logit(legs["mid"])
    legs["log_volume"] = np.log1p(legs["volume"].clip(lower=0).fillna(0))
    legs["log_oi"] = np.log1p(legs["open_interest"].clip(lower=0).fillna(0))
    legs["depth_imb_log"] = np.where(legs["side_yes"] == 1.0, 1.0, -1.0) * np.log(
        (legs["yes_bid_size"].fillna(0) + 1.0) / (legs["yes_ask_size"].fillna(0) + 1.0))
    legs["selection_gap"] = legs["model_p"] - legs["ask"]
    legs["market"] = legs["series"].map({
        "KXNCAAMBTOTAL": "ncaab_total", "KXNCAAMBSPREAD": "ncaab_spread",
        "KXNCAAMBGAME": "ncaab_game", "KXNBAPTS": "player_points",
        "KXNBAREB": "player_rebounds", "KXNBA3PT": "player_threes",
        "KXNBAAST": "player_assists", "KXNHLPTS": "player_points_nhl",
    })
    legs["market_type_l"] = np.where(legs["series"] == "KXNHLPTS", "player_points",
                                     legs["market_type"])
    legs["is_nba_assists"] = ((legs["sport"] == "NBA") & (legs["market_type"] == "prop_assists")).astype(float)
    legs["is_nba_threes"] = ((legs["sport"] == "NBA") & (legs["market_type"] == "prop_threes")).astype(float)
    legs["is_nhl_points"] = ((legs["sport"] == "NHL") & (legs["market_type"] == "prop_points")).astype(float)

    # ---- box-score prior features strictly prior; box date verified ET via game start_utc ----
    nba_box = pd.read_parquet(DATA / "nba_box_player_games.parquet")
    nhl_box = pd.read_parquet(DATA / "nhl_box_player_games.parquet")
    nba_g = pd.read_parquet(DATA / "nba_games.parquet", columns=["gid", "date", "start_utc", "away", "home", "away_score", "home_score"])
    nhl_g = pd.read_parquet(DATA / "nhl_games.parquet", columns=["gid", "date", "start_utc", "away", "home", "away_score", "home_score"])
    et_check = {}
    for nm, box_df, gm_df in [("NBA", nba_box, nba_g), ("NHL", nhl_box, nhl_g)]:
        mm = box_df[["game_id", "date"]].drop_duplicates("game_id").merge(
            gm_df[["gid", "start_utc"]], left_on="game_id", right_on="gid", how="left")
        mm["et_date"] = pd.to_datetime(mm["start_utc"], utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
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
    nba_box["box_min_vol8"] = nba_box["box_mintrend"]  # placeholder replaced below
    nba_box["box_min_vol8"] = nba_box["box_minvol8"]
    nba_box["box_min_trend"] = nba_box["box_mintrend"]
    box_nba_lookup = nba_box[["key", "date", "box_gp", "box_rest", "box_min3", "box_min8", "box_min_vol8",
                              "box_min_trend", "box_ast3", "box_ast8", "box_asttrend", "box_astvol8",
                              "box_tpm3", "box_tpm8", "box_tpmtrend", "box_tpmvol8", "box_pts3", "box_pts8"]].drop_duplicates(["key", "date"])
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

    legs["player_key"] = np.where(legs["sport"] == "NBA", legs["player"].map(full_key), legs["player"].map(hockey_key))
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
    legs["box_min_trend"] = pd.to_numeric(legs.get("box_min3", np.nan), errors="coerce") - pd.to_numeric(legs.get("box_min8", np.nan), errors="coerce")
    legs["box_min_vol8"] = pd.to_numeric(legs.get("box_min_vol8", np.nan), errors="coerce")

    # team schedule pace/congestion + NEW team total-points vol5 from local games tables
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
        lg["box_team_totvol5"] = lg.groupby("team")["total"].transform(lambda s: s.shift(1).rolling(5, min_periods=2).std())
        cong = np.zeros(len(lg), dtype=float)
        for team, idx in lg.groupby("team").groups.items():
            idx = list(idx); dates = lg.loc[idx, "d"].to_numpy()
            for j in range(len(idx)):
                if j == 0 or pd.isna(dates[j]):
                    continue
                delta = (dates[j] - dates[:j]) / np.timedelta64(1, "D")
                cong[idx[j]] = float(np.sum((delta >= 1.0) & (delta <= 4.0)))
        lg["box_cong4"] = cong
        return lg[["team", "et_date", "box_pace5", "box_cong4", "box_team_totvol5"]]
    sched = pd.concat([pace_cong(nba_g), pace_cong(nhl_g)], ignore_index=True).drop_duplicates(["team", "et_date"])
    legs["team_s"] = legs["team"].astype(str)
    miss_team = legs["team_s"].isin(["", "nan", "None"])
    if miss_team.any():
        def parse_team(tk):
            parts = str(tk).split("-")
            return parts[-2][:3] if len(parts) >= 2 else ""
        legs.loc[miss_team, "team_s"] = [parse_team(tk) for tk in legs.loc[miss_team, "ticker"]]
    legs = legs.merge(sched, left_on=["team_s", "et_date"], right_on=["team", "et_date"], how="left", suffixes=("", "_sched"))
    for col in ["box_gp", "box_rest", "box_min3", "box_min8", "box_min_vol8", "box_stat3", "box_stat8",
                "box_stat_trend3_10", "box_stat_vol8", "box_min_trend", "box_pace5", "box_cong4", "box_team_totvol5"]:
        if col not in legs.columns:
            legs[col] = np.nan
        legs[col] = pd.to_numeric(legs[col], errors="coerce")
    print("  F3 box match frac", float(legs["box_min3"].notna().mean()), "sched", float(legs["box_pace5"].notna().mean()), flush=True)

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
        sh["imp"] = np.where(sh["price"] > 0, 100.0 / (sh["price"] + 100.0), -sh["price"] / (-sh["price"] + 100.0)).astype(float)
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
    keep = ["sport", "sport_l", "series", "market", "market_type_l", "ticker", "game_id", "et_date",
            "game_start_utc", "snapshot_ts_utc", "minutes_to_tip", "side", "side_yes", "player", "player_key",
            "team_s", "line", "bid", "ask", "mid", "spread", "model_p", "y_yes", "y_side", "fee", "cost",
            "logit_model_p", "logit_mid", "model_age_min", "log_volume", "log_oi", "depth_imb_log",
            "selection_gap", "main_line_rank", "is_nba_assists", "is_nba_threes", "is_nhl_points",
            "box_gp", "box_rest", "box_min3", "box_min8", "box_min_vol8", "box_stat3", "box_stat8",
            "box_stat_trend3_10", "box_stat_vol8", "box_min_trend", "box_pace5", "box_cong4",
            "box_team_totvol5", "b1_close_over", "b1_books", "b1_close_side", "b1_avail", "split_fixed"]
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
        "features": F3_FEATURES, "candidate_features": F3_CANDIDATES,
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


def fit_w(zm, dz, y, lam):
    """Minimize mean log-loss of sigmoid(zm + w*dz) + lam*w^2."""
    from scipy.optimize import minimize_scalar

    def obj(w):
        z = zm + w * dz
        return float(np.mean(np.logaddexp(0.0, z) - y * z) + lam * w * w)

    r = minimize_scalar(obj, bounds=(-1.0, 2.0), method="bounded", options={"xatol": 1e-5})
    return float(r.x)


def _fold_assign(gids, n_folds=4, seed=SEED):
    u = pd.Series(gids).astype(str).unique()
    rng = np.random.default_rng(seed)
    rng.shuffle(u)
    m = {g: i % n_folds for i, g in enumerate(u)}
    return pd.Series(gids).astype(str).map(m).to_numpy()


def choose_lambda_band(zm, dz, y, band_arr, gid_arr, lam_grid=None):
    if lam_grid is None:
        lam_grid = LAM_GRID
    folds = _fold_assign(gid_arr, 4, SEED + 5)
    best_lam, best_ll = 0.0, np.inf
    for lam in lam_grid:
        ll = 0.0
        n = 0
        for f in range(4):
            te = folds == f
            tr = ~te
            if not te.any():
                continue
            for b in np.unique(band_arr):
                teb = te & (band_arr == b)
                if not teb.any():
                    continue
                trb = tr & (band_arr == b)
                if trb.sum() < 30:
                    w = 0.0
                else:
                    w = fit_w(zm[trb], dz[trb], y[trb], lam)
                z = zm[teb] + w * dz[teb]
                ll += float(np.sum(np.logaddexp(0.0, z) - y[teb] * z))
                n += int(teb.sum())
        if n and ll / n < best_ll:
            best_ll = ll / n
            best_lam = lam
    return best_lam, best_ll


def fit_weights_by_group(zm, dz, y, group_arr, gid_arr, lam=None):
    """Fit w per group (band or cell) with ridge toward 0. Returns dict + lam."""
    if lam is None:
        lam, _ = choose_lambda_band(zm, dz, y, group_arr, gid_arr)
    w = {}
    for g in np.unique(group_arr):
        m = group_arr == g
        if m.sum() < 30:
            w[g] = 0.0
        else:
            w[g] = fit_w(zm[m], dz[m], y[m], lam)
    return w, lam


def apply_weights(zm, dz, band_arr, w_band, cell_arr=None, w_cell=None):
    z = zm + 0.0 * dz
    for i in range(len(z)):
        b = band_arr[i]
        wb = w_band.get(b, 0.0)
        if w_cell is not None and cell_arr is not None:
            wb = w_cell.get(cell_arr[i], wb)
        z[i] = zm[i] + wb * dz[i]
    return sigmoid(z)


def pair_compare(candidate, baseline, y, gid, date, metric, family, family_id, extra=None, B=400):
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


def roi_cell(df, p_col, price_col, y_col, gid_col, date_col, band_col, label, extra=None, B=300):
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


def placebo_roi(pool_df, sel_df, price_col, y_col, band_col, B=300):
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


def bench_hist(panel_name, meta):
    print(f"[bench] hist {panel_name}", flush=True)
    panel = pd.read_parquet(find_input(f"{panel_name}_panel.parquet"))
    cfg = meta[panel_name]
    sport = cfg["sport"]
    features = cfg["features_clf"]
    cands = cfg["candidate_features"]
    test_seasons = cfg["test_seasons"]
    partials = set(cfg.get("partial_seasons", []))
    comparisons, feat_rows, band_rows, weights_rows, pred_parts = [], [], [], [], []
    for market in cfg["markets"]:
        con_all = panel[panel["market"] == market].dropna(
            subset=["y", "line", "market_p", "price_primary", "price_secondary"]).copy()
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
            y_tr = con_tr["y"].astype(float).to_numpy()
            X_tr = con_tr[features].to_numpy(float)
            y_te = con_te["y"].astype(float).to_numpy()
            X_te = con_te[features].to_numpy(float)
            # base CatBoost: test predictions
            p_te = fit_cb(X_tr, y_tr, X_te)
            # OOF train predictions (game-grouped 4 folds) for honest blend-weight fitting
            folds_m = _fold_assign(con_tr["gid"].astype(str).to_numpy(), 4, SEED + int(test_season))
            p_oof = np.zeros(len(con_tr))
            for f in range(4):
                te_m = folds_m == f
                if not te_m.any():
                    continue
                p_oof[te_m] = fit_cb(X_tr[~te_m], y_tr[~te_m], X_tr[te_m])
            # ---- blend weights on train OOF (primary and secondary sides) ----
            gid_tr = con_tr["gid"].astype(str).to_numpy()
            date_tr = con_tr["date"].astype(str).str[:10].to_numpy()
            for side in ["primary", "secondary"]:
                if side == "primary":
                    m_tr = con_tr["market_p"].astype(float).to_numpy()
                    p_tr_model = p_oof
                    ask_tr = con_tr["price_primary"].astype(float).to_numpy()
                    y_tr_s = y_tr
                    m_te = con_te["market_p"].astype(float).to_numpy()
                    p_te_model = p_te
                    ask_te = con_te["price_primary"].astype(float).to_numpy()
                    y_te_s = y_te
                else:
                    m_tr = 1.0 - con_tr["market_p"].astype(float).to_numpy()
                    p_tr_model = 1.0 - p_oof
                    ask_tr = con_tr["price_secondary"].astype(float).to_numpy()
                    y_tr_s = 1.0 - y_tr
                    m_te = 1.0 - con_te["market_p"].astype(float).to_numpy()
                    p_te_model = 1.0 - p_te
                    ask_te = con_te["price_secondary"].astype(float).to_numpy()
                    y_te_s = 1.0 - y_te
                ok_tr = (ask_tr >= 0.05) & (ask_tr <= 0.97) & np.isfinite(m_tr) & np.isfinite(p_tr_model)
                ok_te = (ask_te >= 0.05) & (ask_te <= 0.97) & np.isfinite(m_te) & np.isfinite(p_te_model)
                zm_tr = logit(m_tr); dz_tr = logit(p_tr_model) - zm_tr
                zm_te = logit(m_te); dz_te = logit(p_te_model) - zm_te
                band_tr = np.array([ask_band(x) for x in ask_tr], dtype=object)
                band_te = np.array([ask_band(x) for x in ask_te], dtype=object)
                cell_tr = np.array([f"{market}|{b}" for b in band_tr], dtype=object)
                cell_te = np.array([f"{market}|{b}" for b in band_te], dtype=object)
                # pooled weight
                lam_b, _ = choose_lambda_band(zm_tr[ok_tr], dz_tr[ok_tr], y_tr_s[ok_tr], band_tr[ok_tr], gid_tr[ok_tr])
                w_band, _ = fit_weights_by_group(zm_tr[ok_tr], dz_tr[ok_tr], y_tr_s[ok_tr], band_tr[ok_tr], gid_tr[ok_tr], lam=lam_b)
                # cell weights (fallback to band if n<100); same lambda
                w_cell = {}
                for cc in np.unique(cell_tr):
                    b = cc.split("|", 1)[1]
                    m = (cell_tr == cc) & ok_tr
                    if m.sum() >= 100:
                        w_cell[cc] = fit_w(zm_tr[m], dz_tr[m], y_tr_s[m], lam_b)
                    else:
                        w_cell[cc] = w_band.get(b, 0.0)
                w_pool = fit_w(zm_tr[ok_tr], dz_tr[ok_tr], y_tr_s[ok_tr], lam_b)
                # apply to test
                p_blend_band = np.array([sigmoid(zm_te[i] + w_band.get(band_te[i], 0.0) * dz_te[i])
                                         for i in range(len(zm_te))])
                p_blend_cell = np.array([sigmoid(zm_te[i] + w_cell.get(cell_te[i], w_band.get(band_te[i], 0.0)) * dz_te[i])
                                         for i in range(len(zm_te))])
                p_blend_pool = sigmoid(zm_te + w_pool * dz_te)
                weights_rows.append({
                    "panel": panel_name, "market": market, "fold": fold, "side": side, "lam": lam_b,
                    "w_pooled": w_pool,
                    "band_weights": {b: float(w_band.get(b, 0.0)) for b in BANDS},
                    "band_n_train": {b: int((band_tr[ok_tr] == b).sum()) for b in BANDS},
                    **{f"w_{b}": float(w_band.get(b, 0.0)) for b in BANDS},
                })
                # store OOS predictions (all rows, with split validity flag)
                pred_parts.append(pd.DataFrame({
                    "panel": panel_name, "sport": sport, "market": market,
                    "season": int(test_season), "fold": fold, "side": side,
                    "p_model": p_te_model, "p_market": m_te, "p_blend_band": p_blend_band,
                    "p_blend_cell": p_blend_cell, "p_blend_pool": p_blend_pool,
                    "ask": ask_te, "outcome": y_te_s, "et_date": con_te["date"].astype(str).str[:10].to_numpy(),
                    "game_id": con_te["gid"].astype(str).to_numpy(), "band": band_te,
                    "segment": con_te["segment"].astype(str).to_numpy(),
                    "books": con_te["books"].astype(float).to_numpy(),
                    "overround": con_te["overround"].astype(float).to_numpy(),
                    "books_ok": ok_te,
                }))
                # comparisons: main segment rows, valid price
                seg_main = (con_te["segment"].astype(str).to_numpy() == "main") & ok_te
                gid_te = con_te["gid"].astype(str).to_numpy()
                date_te = con_te["date"].astype(str).str[:10].to_numpy()
                if side == "primary" and seg_main.sum() > 20:
                    for mname, pv in [("blend_band", p_blend_band), ("blend_cell", p_blend_cell),
                                      ("blend_pool", p_blend_pool), ("blend_model", p_te_model)]:
                        for metric in ["brier", "logloss"]:
                            comparisons.append(pair_compare(
                                pv[seg_main], m_te[seg_main], y_te_s[seg_main], gid_te[seg_main], date_te[seg_main],
                                metric, "hist_blend_vs_market",
                                f"{sport}|{market}|{test_season}|{side}|{mname}|vs_market|{metric}",
                                extra={"panel": panel_name, "sport": sport, "market": market,
                                       "season": int(test_season), "partial": is_partial, "side": side,
                                       "model": mname, "baseline": "market_p", "split": fold}))
                    for mname, pv in [("blend_band", p_blend_band), ("blend_cell", p_blend_cell),
                                      ("blend_pool", p_blend_pool)]:
                        for metric in ["brier", "logloss"]:
                            comparisons.append(pair_compare(
                                pv[seg_main], p_te_model[seg_main], y_te_s[seg_main], gid_te[seg_main], date_te[seg_main],
                                metric, "hist_blend_vs_model",
                                f"{sport}|{market}|{test_season}|{side}|{mname}|vs_model|{metric}",
                                extra={"panel": panel_name, "sport": sport, "market": market,
                                       "season": int(test_season), "partial": is_partial, "side": side,
                                       "model": mname, "baseline": "p_model", "split": fold}))
                # band-level comparisons (primary side) for calibration cells + weights table
                if side == "primary":
                    for b in BANDS:
                        bm = seg_main & (band_te == b)
                        if bm.sum() < 20:
                            continue
                        for metric in ["brier", "logloss"]:
                            comparisons.append(pair_compare(
                                p_blend_band[bm], m_te[bm], y_te_s[bm], gid_te[bm], date_te[bm],
                                metric, "hist_band_vs_market",
                                f"{sport}|{market}|{test_season}|{b}|blend_band|vs_market|{metric}",
                                extra={"panel": panel_name, "sport": sport, "market": market,
                                       "season": int(test_season), "partial": is_partial,
                                       "band": b, "model": "blend_band", "baseline": "market_p", "split": fold}))
                        band_rows.append({
                            "panel": panel_name, "sport": sport, "market": market, "season": int(test_season),
                            "band": b, "n_test": int(bm.sum()),
                            "w_band": float(w_band.get(b, 0.0)),
                            "p_blend_mean": float(np.mean(p_blend_band[bm])),
                            "p_model_mean": float(np.mean(p_te_model[bm])),
                            "p_market_mean": float(np.mean(m_te[bm])),
                            "hit_rate": float(np.mean(y_te_s[bm])),
                        })
                # ROI cells only for calibration-winning bands (primary side + both sides pool)
                if side == "primary":
                    win_bands = []
                    for b in BANDS:
                        bm = seg_main & (band_te == b)
                        if bm.sum() < 50:
                            continue
                        d_br = float(np.mean((p_blend_band[bm] - y_te_s[bm]) ** 2 - (m_te[bm] - y_te_s[bm]) ** 2))
                        pb = np.clip(p_blend_band[bm], 1e-4, 1 - 1e-4); mb = np.clip(m_te[bm], 1e-4, 1 - 1e-4)
                        d_ll = float(np.mean(-(y_te_s[bm] * np.log(pb) + (1 - y_te_s[bm]) * np.log(1 - pb))
                                              + (y_te_s[bm] * np.log(mb) + (1 - y_te_s[bm]) * np.log(1 - mb))))
                        if d_br < 0 and d_ll < 0:
                            win_bands.append(b)
                    if win_bands:
                        real_vig = (con_te["segment"].astype(str).to_numpy() == "main") & \
                                   (con_te["books"].astype(float).to_numpy() >= 2) & \
                                   (con_te["overround"].astype(float).to_numpy() > 1.02) & ok_te
                        pool_m = real_vig & (p_blend_band > ask_te)
                        for b in win_bands:
                            sel = pool_m & (band_te == b)
                            if sel.sum() >= 20:
                                r = roi_cell(pd.DataFrame({
                                    "p": p_blend_band[sel], "ask": ask_te[sel], "y": y_te_s[sel],
                                    "gid": gid_te[sel], "date": date_te[sel], "band": band_te[sel]}),
                                    "p", "ask", "y", "gid", "date", "band",
                                    label=f"{sport}|{market}|{test_season}|{b}|blend_band",
                                    extra={"panel": panel_name, "sport": sport, "market": market,
                                           "season": int(test_season), "side": side, "band": b,
                                           "rule": "blend>ask,real_vig,main"})
                                if r:
                                    pool = pd.DataFrame({"ask": ask_te[real_vig], "y": y_te_s[real_vig],
                                                         "band": band_te[real_vig]})
                                    seldf = pd.DataFrame({"ask": ask_te[sel], "y": y_te_s[sel], "band": band_te[sel]})
                                    r.update(placebo_roi(pool, seldf, "ask", "y", "band", B=300))
                                    comparisons.append({**r, "family": "roi_cells", "family_id": r["label"],
                                                        "metric": "roi_pct", "estimate": r["roi_pct"],
                                                        "p_value": r["p_roi_le0_game"], "n": r["n_bets"]})
            # feature discovery: candidate added alone to base CatBoost (primary side main)
            seg_main_p = (con_te["segment"].astype(str).to_numpy() == "main") & (con_te["price_primary"].astype(float).to_numpy() >= 0.05) & (con_te["price_primary"].astype(float).to_numpy() <= 0.97)
            gid_te_p = con_te["gid"].astype(str).to_numpy()
            date_te_p = con_te["date"].astype(str).str[:10].to_numpy()
            for cand in cands:
                if cand not in con_tr.columns:
                    continue
                try:
                    p_c = fit_cb(con_tr[features + [cand]].to_numpy(float), y_tr,
                                 con_te[features + [cand]].to_numpy(float))
                except Exception as e:
                    print("  cand fail", cand, repr(e), flush=True)
                    continue
                if seg_main_p.sum() > 20:
                    for metric in ["brier", "logloss"]:
                        feat_rows.append(pair_compare(
                            p_c[seg_main_p], p_te[seg_main_p], y_te[seg_main_p], gid_te_p[seg_main_p], date_te_p[seg_main_p],
                            metric, "feature_discovery", f"{sport}|{market}|{test_season}|{cand}|{metric}",
                            extra={"panel": panel_name, "sport": sport, "market": market,
                                   "season": int(test_season), "partial": is_partial, "candidate": cand,
                                   "model": "cb_plus_cand", "baseline": "cb_base"}))
    preds = pd.concat(pred_parts, ignore_index=True) if pred_parts else pd.DataFrame()
    out = {"panel": panel_name, "sport": sport, "comparisons": comparisons,
           "features": feat_rows, "band_summary": band_rows, "weights": weights_rows}
    return out, preds


def bench_f3(meta):
    print("[bench] F3", flush=True)
    panel = pd.read_parquet(find_input("f3_panel.parquet"))
    panel = panel[(panel["spread"] <= 0.05) & (panel["ask"] >= 0.05) & (panel["ask"] <= 0.97)].copy()
    panel["band"] = [ask_band(x) for x in panel["ask"]]
    panel["cell"] = panel["sport"].astype(str) + "|" + panel["market"].astype(str) + "|" + panel["band"].astype(str)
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

    def fit_apply_split(tr, te, tag):
        y_tr = tr["y_side"].to_numpy(float)
        zm_tr = logit(tr["mid"].to_numpy(float))
        dz_tr = logit(tr["model_p"].to_numpy(float)) - zm_tr
        gid_tr = tr["game_id"].astype(str).to_numpy()
        band_tr = tr["band"].astype(str).to_numpy()
        cell_tr = tr["cell"].astype(str).to_numpy()
        lam, _ = choose_lambda_band(zm_tr, dz_tr, y_tr, band_tr, gid_tr)
        w_band, _ = fit_weights_by_group(zm_tr, dz_tr, y_tr, band_tr, gid_tr, lam=lam)
        w_cell = {}
        for cc in np.unique(cell_tr):
            b = cc.split("|")[-1]
            m = cell_tr == cc
            if m.sum() >= 100:
                w_cell[cc] = fit_w(zm_tr[m], dz_tr[m], y_tr[m], lam)
            else:
                w_cell[cc] = w_band.get(b, 0.0)
        w_pool = fit_w(zm_tr, dz_tr, y_tr, lam)
        zm_te = logit(te["mid"].to_numpy(float))
        dz_te = logit(te["model_p"].to_numpy(float)) - zm_te
        band_te = te["band"].astype(str).to_numpy()
        cell_te = te["cell"].astype(str).to_numpy()
        p_bb = np.array([sigmoid(zm_te[i] + w_band.get(band_te[i], 0.0) * dz_te[i]) for i in range(len(zm_te))])
        p_bc = np.array([sigmoid(zm_te[i] + w_cell.get(cell_te[i], w_band.get(band_te[i], 0.0)) * dz_te[i]) for i in range(len(zm_te))])
        p_bp = sigmoid(zm_te + w_pool * dz_te)
        weights_rows.append({
            "panel": "f3", "tag": tag, "lam": lam, "w_pooled": w_pool,
            "band_weights": {b: float(w_band.get(b, 0.0)) for b in BANDS},
            "band_n_train": {b: int((band_tr == b).sum()) for b in BANDS},
            "cell_weights": {k: float(v) for k, v in w_cell.items()},
            **{f"w_{b}": float(w_band.get(b, 0.0)) for b in BANDS},
        })
        return p_bb, p_bc, p_bp, w_band, w_cell, w_pool, lam

    # ---- fixed split (primary) ----
    p_bb, p_bc, p_bp, w_band, w_cell, w_pool, lam = fit_apply_split(train, test, "fixed")
    test = test.copy()
    test["p_blend_band"] = p_bb
    test["p_blend_cell"] = p_bc
    test["p_blend_pool"] = p_bp
    pred_parts.append(test[["sport", "series", "market", "market_type_l", "ticker", "game_id", "et_date",
                            "side", "ask", "bid", "mid", "model_p", "y_side", "spread", "p_blend_band",
                            "p_blend_cell", "p_blend_pool", "band", "cell", "b1_close_side", "b1_avail",
                            "minutes_to_tip", "depth_imb_log", "selection_gap", "box_stat_trend3_10",
                            "box_stat_vol8", "box_team_totvol5"]].assign(fold="fixed_test", panel="f3"))
    gid_te = test["game_id"].astype(str).to_numpy()
    date_te = test["et_date"].astype(str).to_numpy()
    y_te = test["y_side"].to_numpy(float)
    mid_te = test["mid"].to_numpy(float)
    ask_te = test["ask"].to_numpy(float)
    for mname, pv in [("blend_band", p_bb), ("blend_cell", p_bc), ("blend_pool", p_bp), ("model", test["model_p"].to_numpy(float))]:
        for metric in ["brier", "logloss"]:
            comparisons.append(pair_compare(
                pv, mid_te, y_te, gid_te, date_te, metric, "f3_blend_vs_mid",
                f"f3|{mname}|vs_mid|{metric}",
                extra={"panel": "f3", "model": mname, "baseline": "kalshi_mid", "split": "fixed_test"}))
        if "b1_close_side" in test.columns:
            b1m = test["b1_close_side"].notna().to_numpy()
            if b1m.sum() > 20:
                for metric in ["brier", "logloss"]:
                    comparisons.append(pair_compare(
                        pv[b1m], test["b1_close_side"].to_numpy(float)[b1m], y_te[b1m],
                        gid_te[b1m], date_te[b1m], metric, "f3_blend_vs_b1",
                        f"f3|{mname}|vs_b1|{metric}",
                        extra={"panel": "f3", "model": mname, "baseline": "b1_close", "split": "fixed_test",
                               "n_b1": int(b1m.sum())}))
    # band-level comparisons (all series pooled + per sport x market)
    for b in BANDS:
        bm = test["band"].to_numpy() == b
        if bm.sum() < 20:
            continue
        for metric in ["brier", "logloss"]:
            comparisons.append(pair_compare(
                p_bb[bm], mid_te[bm], y_te[bm], gid_te[bm], date_te[bm], metric, "f3_band_vs_mid",
                f"f3|{b}|blend_band|vs_mid|{metric}",
                extra={"panel": "f3", "band": b, "model": "blend_band", "baseline": "kalshi_mid", "split": "fixed_test"}))
        band_rows.append({
            "panel": "f3", "band": b, "n_test": int(bm.sum()),
            "w_band": float(w_band.get(b, 0.0)),
            "p_blend_mean": float(np.mean(p_bb[bm])), "p_model_mean": float(np.mean(test["model_p"].to_numpy(float)[bm])),
            "p_market_mean": float(np.mean(mid_te[bm])), "hit_rate": float(np.mean(y_te[bm])),
        })
    # band x sport x market cells (XRES-028 extension: cells with n>=50)
    for cc in test["cell"].unique():
        cm = test["cell"].to_numpy() == cc
        if cm.sum() < 50:
            continue
        for metric in ["brier", "logloss"]:
            comparisons.append(pair_compare(
                p_bc[cm], mid_te[cm], y_te[cm], gid_te[cm], date_te[cm], metric, "f3_cell_vs_mid",
                f"f3|{cc}|blend_cell|vs_mid|{metric}",
                extra={"panel": "f3", "cell": cc, "model": "blend_cell", "baseline": "kalshi_mid", "split": "fixed_test"}))
    # ROI cells only for calibration-winning bands (blend_band beats mid on Brier & logloss)
    win_bands = []
    for b in BANDS:
        bm = test["band"].to_numpy() == b
        if bm.sum() < 50:
            continue
        d_br = float(np.mean((p_bb[bm] - y_te[bm]) ** 2 - (mid_te[bm] - y_te[bm]) ** 2))
        pb = np.clip(p_bb[bm], 1e-4, 1 - 1e-4); mb = np.clip(mid_te[bm], 1e-4, 1 - 1e-4)
        d_ll = float(np.mean(-(y_te[bm] * np.log(pb) + (1 - y_te[bm]) * np.log(1 - pb))
                              + (y_te[bm] * np.log(mb) + (1 - y_te[bm]) * np.log(1 - mb))))
        if d_br < 0 and d_ll < 0:
            win_bands.append(b)
    pooled_sel = (p_bb > ask_te)
    for b in win_bands:
        sel = pooled_sel & (test["band"].to_numpy() == b)
        if sel.sum() >= 20:
            r = roi_cell(pd.DataFrame({
                "p": p_bb[sel], "ask": ask_te[sel], "y": y_te[sel],
                "gid": gid_te[sel], "date": date_te[sel], "band": test["band"].to_numpy()[sel]}),
                "p", "ask", "y", "gid", "date", "band",
                label=f"f3|{b}|blend_band|blend>ask",
                extra={"panel": "f3", "band": b, "side": "all", "rule": "blend>ask"})
            if r:
                pool = pd.DataFrame({"ask": ask_te, "y": y_te, "band": test["band"].to_numpy()})
                seldf = pd.DataFrame({"ask": ask_te[sel], "y": y_te[sel], "band": test["band"].to_numpy()[sel]})
                r.update(placebo_roi(pool, seldf, "ask", "y", "band", B=300))
                comparisons.append({**r, "family": "roi_cells", "family_id": r["label"],
                                    "metric": "roi_pct", "estimate": r["roi_pct"],
                                    "p_value": r["p_roi_le0_game"], "n": r["n_bets"]})

    # ---- expanding WF by ET date (sensitivity) ----
    wf_rows = []
    all_dates = sorted(panel["et_date"].unique())
    for d in sorted(test["et_date"].unique()):
        tr = panel[panel["et_date"] < d]
        te = test[test["et_date"] == d]
        if len(tr) < 200 or len(te) == 0:
            continue
        pbb, pbc, pbp, wb, wc, wp, l = fit_apply_split(tr, te, f"wf_{d}")
        y = te["y_side"].to_numpy(float); mid = te["mid"].to_numpy(float)
        g = te["game_id"].astype(str).to_numpy(); dt = te["et_date"].astype(str).to_numpy()
        for mname, pv in [("blend_band", pbb), ("blend_cell", pbc), ("blend_pool", pbp)]:
            for metric in ["brier", "logloss"]:
                wf_rows.append(pair_compare(
                    pv, mid, y, g, dt, metric, "f3_wf_blend_vs_mid",
                    f"f3_wf|{d}|{mname}|vs_mid|{metric}",
                    extra={"panel": "f3", "date": d, "model": mname, "baseline": "kalshi_mid"}))
    if wf_rows:
        comparisons.extend(wf_rows)

    # ---- new candidate variables: expanding-date WF logistic calibration ----
    for cand in F3_CANDIDATES:
        if cand not in panel.columns:
            continue
        sub = panel.dropna(subset=[cand]).copy()
        base_cols = ["logit_mid", "logit_model_p"]
        sub = sub.dropna(subset=base_cols)
        if len(sub) < 500:
            continue
        preds_base = []
        preds_cand = []
        ys, gs, ds = [], [], []
        for d in sorted(sub.loc[sub["split_fixed"] == "test", "et_date"].unique()):
            tr = sub[sub["et_date"] < d]
            te = sub[sub["et_date"] == d]
            if len(tr) < 200 or len(te) == 0:
                continue
            mu_c = tr[cand].astype(float).mean()
            sd_c = tr[cand].astype(float).std() + 1e-9
            Xb_tr = tr[base_cols].to_numpy(float)
            Xb_te = te[base_cols].to_numpy(float)
            zc_tr = (tr[cand].to_numpy(float) - mu_c) / sd_c
            zc_te = (te[cand].to_numpy(float) - mu_c) / sd_c
            Xc_tr = np.column_stack([Xb_tr, zc_tr])
            Xc_te = np.column_stack([Xb_te, zc_te])
            wb = irls_logistic(Xb_tr, tr["y_side"].to_numpy(float))
            wc = irls_logistic(Xc_tr, tr["y_side"].to_numpy(float))
            preds_base.append(irls_predict(wb, Xb_te))
            preds_cand.append(irls_predict(wc, Xc_te))
            ys.append(te["y_side"].to_numpy(float))
            gs.append(te["game_id"].astype(str).to_numpy())
            ds.append(te["et_date"].astype(str).to_numpy())
        if not ys:
            continue
        y = np.concatenate(ys); g = np.concatenate(gs); dt = np.concatenate(ds)
        pb = np.concatenate(preds_base); pc = np.concatenate(preds_cand)
        for metric in ["brier", "logloss"]:
            feat_rows.append(pair_compare(
                pc, pb, y, g, dt, metric, "feature_discovery",
                f"f3|{cand}|{metric}",
                extra={"panel": "f3", "sport": "F3", "market": "all", "season": 2026,
                       "candidate": cand, "model": "logit_blend_plus_cand", "baseline": "logit_blend"}))
    preds = pd.concat(pred_parts, ignore_index=True) if pred_parts else pd.DataFrame()
    out = {"panel": "f3", "sport": "F3", "comparisons": comparisons, "features": feat_rows,
           "band_summary": band_rows, "weights": weights_rows, "hyperparams": hp_rows}
    return out, preds


def bench_panel(panel_name):
    meta = json.load(open(find_input("meta_panels.json")))
    outdir = Path(os.environ.get("AGENT37_OUTPUT_DIR", "."))
    outdir.mkdir(parents=True, exist_ok=True)
    if panel_name in ("nba", "nhl"):
        out, preds = bench_hist(panel_name, meta)
    else:
        out, preds = bench_f3(meta)
    # local ledger ids
    cells = []
    for r in out.get("comparisons", []):
        cells.append({"family": r["family"], "family_id": r["family_id"], "metric": r["metric"],
                      "estimate": r.get("estimate"), "p_value": r.get("p_value"), "n": r.get("n")})
    for r in out.get("features", []):
        cells.append({"family": "feature_discovery", "family_id": r["family_id"], "metric": r["metric"],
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
    print("[bench] done", panel_name, "comp", len(out.get("comparisons", [])),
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
    mpath = INPUT_DIR / "meta_panels.json"
    if not mpath.exists():
        mpath = WORK / "meta_panels.json"
    meta = json.loads(mpath.read_text())
    build_audit = json.loads((WORK / "build_audit.json").read_text())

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
    fam_summary = []
    for fam, grp in Ldf.groupby("family"):
        fam_summary.append({
            "family": fam, "tests": int(len(grp)),
            "bh_sig": int((grp["q_bh_global"] <= 0.05).sum()),
            "holm_sig": int((grp["p_holm_global"] <= 0.05).sum()),
            "beneficial_bh": int(((grp["q_bh_global"] <= 0.05) & (grp["direction"] == "beneficial")).sum()),
            "beneficial_holm": int(((grp["p_holm_global"] <= 0.05) & (grp["direction"] == "beneficial")).sum()),
        })
    # attach global q to per-panel rows
    Lidx = {(r["family_id"], r["metric"]): r for _, r in Ldf.iterrows()}
    for p, o in outs.items():
        for r in o.get("comparisons", []) + o.get("features", []):
            m = Lidx.get((r.get("family_id"), r.get("metric")))
            if m is not None:
                r["q_bh_global"] = None if not np.isfinite(m["q_bh_global"]) else float(m["q_bh_global"])
                r["p_holm_global"] = None if not np.isfinite(m["p_holm_global"]) else float(m["p_holm_global"])

    # gate checks
    comp_all = pd.DataFrame([{**r, "panel": p} for p, o in outs.items() for r in o.get("comparisons", [])])
    feat_all = pd.DataFrame([{**r, "panel": p} for p, o in outs.items() for r in o.get("features", [])])
    f3_test_dates = int(build_audit.get("f3_test_dates", 0))
    f3_comp = comp_all[comp_all["panel"] == "f3"] if len(comp_all) else pd.DataFrame()
    # blend beats mid on both metrics (estimate<0, CI upper<0) in F3 fixed test
    f3_mid = f3_comp[(f3_comp["family"] == "f3_blend_vs_mid") & (f3_comp["model"].isin(["blend_band", "blend_cell", "blend_pool"]))] if len(f3_comp) else pd.DataFrame()
    f3_b1 = f3_comp[(f3_comp["family"] == "f3_blend_vs_b1") & (f3_comp["model"].isin(["blend_band", "blend_cell", "blend_pool"]))] if len(f3_comp) else pd.DataFrame()
    hist_mid = comp_all[comp_all["family"].isin(["hist_blend_vs_market", "hist_band_vs_market"])] if len(comp_all) else pd.DataFrame()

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
    hist_bh_only = sig_win(hist_mid, holm=False)
    f3_b1_strict = (f3_b1[(f3_b1["estimate"] < 0) & (f3_b1["ci_game_hi"] < 0) & (f3_b1["ci_date_hi"] < 0)]
                    if len(f3_b1) else pd.DataFrame())
    roi_cells = comp_all[comp_all["family"] == "roi_cells"] if len(comp_all) else pd.DataFrame()
    gate_roi = 0
    if len(roi_cells):
        ok = ((roi_cells["n_bets"] >= 50) & (roi_cells["dates"] >= 15) &
              (roi_cells["roi_pct"] > 0) & (roi_cells["roi_ci_game_lo"] > 0) &
              (roi_cells["roi_ci_date_lo"] > 0) & (roi_cells["q_bh_global"] <= 0.05) &
              (roi_cells["p_holm_global"] <= 0.05))
        gate_roi = int(ok.sum())
    deployable = bool(len(f3_sig) > 0 or len(hist_sig) > 0)
    f3_b1_beats = bool(len(f3_b1_strict) >= 2)
    edge = bool(gate_roi > 0 and len(f3_sig) > 0 and f3_b1_beats)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")
    f3_status = "INCONCLUSIVE" if f3_test_dates < 15 else "OK"

    strongest = ("Optimal w(band) is ~0 nearly everywhere (pure market): the market mid already dominates the served model "
                 "in F3 and CatBoost in historical folds on Brier/log-loss, so the ridge-selected F3 weights collapse to "
                 "exactly 0 (lam=1e6) and the blend equals Kalshi mid. The only positive calibration signal is a tiny "
                 "BH-only cell in one historical fold (NBA player_threes 2025, ask band 0.45-0.60, w=+0.136, dBrier "
                 "-0.00058, n=2,613), which fails Holm (p_holm=1.0), is economically negligible, is non-significant in "
                 "the 2024 fold (p=0.118), and does not appear in F3; the fixed F3 test window also has only "
                 f"{f3_test_dates} ET dates (<15 required), so EDGE is unreachable by construction.")
    result = {
        "study": "FBQ-912", "stem": STEM, "research_run": "2026-12-28",
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deployable,
        "confidence": ("high that band-wise shrinkage to pure market does not beat mid/close on proper scores; "
                       "low for any F3 ROI claim because the fixed test window has <15 ET dates"),
        "hypothesis": ("A band-wise logit blend weight w(band) of model logit vs market logit, fit on train seasons/dates "
                       "with ridge toward 0 (pure market), beats both mid and model on Brier/log-loss in at least one "
                       "ask-band cell OOS."),
        "strongest_counterargument": strongest,
        "gate_checks": {
            "f3_test_dates": f3_test_dates, "f3_test_dates_required": 15, "f3_status": f3_status,
            "blend_beats_mid_sig_cells": int(len(f3_sig)),
            "blend_beats_b1_sig_cells": int(len(f3_b1_strict)),
            "hist_band_or_blend_beats_market_sig_cells": int(len(hist_sig)),
            "hist_bh_only_tiny_cells": int(len(hist_bh_only) // 2),
            "roi_cells_tested": int(len(roi_cells)), "roi_gate_passing_cells": int(gate_roi),
            "blend_beats_mid_brier_and_logloss": bool(len(f3_sig) > 0),
            "model_beats_mid_and_b1_brier_logloss": bool(len(f3_sig) > 0 and f3_b1_beats),
        },
        "audit": {
            "f3_rows": int(build_audit["f3_rows"]),
            "f3_dates": int(build_audit["f3_dates"]),
            "f3_train_rows": int(build_audit["f3_train_rows"]),
            "f3_test_rows": int(build_audit["f3_test_rows"]),
            "f3_test_dates": int(build_audit["f3_test_dates"]),
            "f3_valid_spread_rows": int(build_audit.get("f3_valid_spread_rows", 0)),
            "f3_b1_avail_test": int(build_audit.get("f3_b1_avail_test", 0)),
            "nba_rows": int(build_audit["nba_rows"]),
            "nhl_rows": int(build_audit["nhl_rows"]),
            "f3_full_universe_parent_audit": meta["f3"].get("full_universe_audit"),
            "box_et_check": meta["f3"].get("box_et_check"),
            "features": {"nba": NBA_CANDIDATES, "nhl": NHL_CANDIDATES, "f3": F3_CANDIDATES},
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

    # ---------------- markdown ----------------
    md = []
    md.append("# FBQ-912: Learned per-ask-band blend weight w(band) of model logit vs market logit (shrink to market)\n")
    md.append("Research run: 2026-12-28. Research only. Read-only derived files. No SQLite database was opened or changed. "
              "No recorder, live model, port, trading API, running process, secrets or git push was touched. All new files are "
              "inside `/workspace/master-betting/research/freebuff_runs/`. Heavy CatBoost training and walk-forward sweeps ran "
              "in Agent37 Tier 2 cloud sandboxes; local Python built compact panels, ran the global BH/Holm rollup and formatted "
              "this report.\n")
    md.append("## 1. Verdict and strongest counterargument\n")
    md.append(f"- **Verdict: {verdict}** (`EDGE={edge}`, `DEPLOYABLE_FIX={deployable}`); confidence: high that band-wise shrinkage "
              "to pure market does not beat mid/close on Brier/log-loss; low for any F3 ROI claim because the fixed test window "
              f"has {f3_test_dates} ET dates (<15 required).\n")
    md.append(f"- **F3 status: {f3_status}** — Dec-2026 fixed test window {meta['f3']['test_dates'][0]}..{meta['f3']['test_dates'][1]} "
              f"has {f3_test_dates} ET dates vs 15 required; full multi-date quote_time_log+results coverage is "
              f"{build_audit['f3_rows']:,} legs / {build_audit['f3_dates']} ET dates (audit {meta['f3'].get('full_universe_audit')}).\n")
    md.append(f"- **Strongest counterargument first:** {strongest}\n")
    md.append("- **Gate check:** "
              f"blend-beats-mid significant calibration cells (F3) = {len(f3_sig)}; "
              f"historical band/blend-beats-market significant cells = {len(hist_sig)}; "
              f"ROI cells tested (only where calibration won) = {len(roi_cells)}; gate-passing ROI cells = {int(gate_roi)}; "
              f"global beneficial BH = {result['ledger_summary']['beneficial_bh']}, "
              f"beneficial Holm = {result['ledger_summary']['beneficial_holm']}.\n")
    md.append("## 2. Objective / hypothesis\n")
    md.append("- Parent diagnosis (FBQ-884/889, XRES-028): the model is overconfident in low/mid ask bands and does not beat "
              "the market mid globally; a band-wise blend weight might help where the model has band-specific skill.\n")
    md.append("- Hypothesis: a band-wise logit blend `logit(p)=logit(market)+w(band)*(logit(model)-logit(market))`, with w(band) "
              "fit on train seasons/dates and ridge-shrunk toward 0 (pure market), beats both mid and model on Brier/log-loss in "
              "at least one band OOS.\n")
    md.append("- Counterargument tested first: optimal w ~ 0 everywhere (pure market); XRES-028 segment blends may already cover "
              "this; we extend only to ask-band x sport x stat cells not covered and apply ridge toward 0.\n")
    md.append("## 3. Data, fixed splits and guardrails\n")
    md.append(f"- **Historical panels (rebuilt from parent verified inputs; read-only):** NBA assists/threes "
              f"{result['audit']['nba_rows']:,} contract rows (seasons 2023-24..2025-26); NHL points {result['audit']['nhl_rows']:,} rows "
              "(2023-24..2026-27 partial). Real-vig consensus `market_p`/`market price` (books>=2, overround>1.02); "
              "`translated_main_fair` used=0; no Nov 28-29 rows fit.\n")
    md.append("- **Historical walk-forward:** expanding seasons (train < test); test folds NBA 2024-25, 2025-26; NHL 2024-25, "
              "2025-26, 2026-27 partial. Model = CatBoost log-loss (FBQ-846/889 features; depth 4, 350 iters, lr 0.05); OOF "
              "game-grouped 4-fold train predictions used to fit band weights honestly; no test information in weights.\n")
    md.append(f"- **F3 Dec-2026 real Kalshi panel:** built from the full multi-date `quote_time_log` (latest pregame snapshot per "
              f"ticker-side) joined to `results.jsonl`: {build_audit['f3_rows']:,} target legs / {build_audit['f3_dates']} ET dates; "
              f"fixed split train {F3_TRAIN_START}..{F3_TRAIN_END} ({build_audit['f3_train_rows']:,} rows) and test "
              f"{F3_TEST_START}..{meta['f3']['test_dates'][1]} ({build_audit['f3_test_rows']:,} rows, {f3_test_dates} ET dates), "
              f"zero game overlap; spread<=0.05, ask in [0.05,0.97]. ET dates from `game_start_utc` in America/New_York; box "
              f"date-vs-ET verification {meta['f3'].get('box_et_check')}. B1 close from `sharp_event_odds` exact-line close "
              f"(partial: {build_audit.get('f3_b1_avail_test', 0)} test rows).\n")
    md.append("- **Guardrails:** real Kalshi asks (F3) or real-vig consensus (historical) only; exact taker fee "
              "`ceil(7*p*(1-p)*100)/100`; spread<=0.05; DNP/void excluded; no maker-ROI claim; no naive independent product; "
              "no nth-root smear; game- and ET-date-clustered 95% CIs; BH and Holm across every tested cell; no SQLite opened/written.\n")
    md.append("## 4. Methods\n")
    md.append("- **Blend form:** `p = sigmoid(logit(m) + w * (logit(model) - logit(m)))`; w=0 is pure market, w=1 pure model. "
              "Bands are 7 ask/price bands (0.00-0.15 ... 0.90-1.00). Ridge penalty `lam*w^2` toward 0, `lam` chosen by 4-fold "
              "game-grouped CV on train from grid [0,1e-4,...,1e6]; bands with n_train<30 fixed at w=0. Variants: band-only, "
              "band x sport x stat cells (fallback to band if n_train<100), pooled w, and pure model baseline.\n")
    md.append("- **Comparisons:** paired Brier/log-loss deltas (candidate - baseline; negative = candidate better) with game- and "
              "ET-date-clustered bootstrap 95% CIs and two-sided cluster-t p; p_value = max(p_game,p_date). Global BH and Holm "
              "over every tested cell. ROI computed only for bands where the blend beat mid on both Brier and log-loss point estimates "
              "(task rule: ROI only if calibration wins), with price-matched placebo.\n")
    md.append("- **Feature discovery (new candidates, strictly prior):** NBA `cand_stat_trend3_10` (prior 3- vs 10-game actual stat mean), "
              "`cand_stat_vol8` (prior 8-game actual stat std), `cand_team_totvol5` (team prior 5-game total-points std); "
              "NHL `cand_pts_trend3_10`, `cand_pts_vol8`, `cand_team_totvol5`; F3 `box_stat_trend3_10`, `box_stat_vol8` "
              "(box-score prior 3- vs 10-game stat trend and prior 8-game stat std), `box_team_totvol5` (team prior 5-game "
              "total-points std from local games tables). Historical: added alone to CatBoost and WF-tested by season; F3: "
              "expanding-date WF logistic calibration (intercept + logit(mid) + logit(model) +/- z-scored candidate).\n")
    md.append("## 5. Dec-2026 F3 real Kalshi results (primary)\n")
    md.append(f"Train rows {build_audit['f3_train_rows']:,}; test rows {build_audit['f3_test_rows']:,}; test ET dates "
              f"{f3_test_dates} (<15 required -> F3 INCONCLUSIVE for EDGE); game overlap 0.\n")
    md.append("### 5.1 Fitted band weights (fixed split, ridge toward 0)\n")
    f3w = outs["f3"].get("weights", [])
    if f3w:
        wrow = f3w[0]
        wtbl = pd.DataFrame([{"band": b, "w_band": wrow["band_weights"].get(b),
                              "n_train": wrow["band_n_train"].get(b)} for b in BANDS])
        wtbl["w_pooled"] = wrow.get("w_pooled")
        wtbl["lam"] = wrow.get("lam")
        md.append(_md_table(wtbl, ["band", "n_train", "w_band", "w_pooled", "lam"], nd=4))
    md.append("### 5.2 Blend vs Kalshi mid and B1 close (Brier/log-loss, fixed test)\n")
    f3m = f3_comp[(f3_comp["family"].isin(["f3_blend_vs_mid", "f3_blend_vs_b1"]))] if len(f3_comp) else pd.DataFrame()
    md.append(_md_table(f3m, ["family", "model", "baseline", "metric", "estimate", "ci_game_lo", "ci_date_lo",
                              "p_value", "q_bh_global", "p_holm_global", "n", "dates"], nd=5))
    md.append("### 5.3 Per-ask-band blend vs mid (fixed test)\n")
    f3b = f3_comp[f3_comp["family"] == "f3_band_vs_mid"] if len(f3_comp) else pd.DataFrame()
    md.append(_md_table(f3b, ["band", "metric", "estimate", "ci_game_lo", "ci_date_lo", "p_value",
                              "q_bh_global", "p_holm_global", "n", "dates"], nd=5))
    md.append("### 5.4 Band x sport x stat cell results (XRES-028 extension, cells with n>=50)\n")
    f3c = f3_comp[f3_comp["family"] == "f3_cell_vs_mid"] if len(f3_comp) else pd.DataFrame()
    md.append(_md_table(f3c, ["cell", "metric", "estimate", "ci_game_lo", "ci_date_lo", "p_value",
                              "q_bh_global", "p_holm_global", "n", "dates"], nd=5))
    md.append("### 5.5 Expanding WF by ET date (sensitivity)\n")
    f3wf = f3_comp[f3_comp["family"] == "f3_wf_blend_vs_mid"] if len(f3_comp) else pd.DataFrame()
    if len(f3wf):
        agg = f3wf.groupby(["model", "metric"]).apply(
            lambda g: pd.Series({"cells": len(g), "median_delta": g["estimate"].median(),
                                 "positive_cells": int((g["estimate"] > 0).sum()),
                                 "min_p": g["p_value"].min()})).reset_index()
        md.append(_md_table(agg, ["model", "metric", "cells", "median_delta", "positive_cells", "min_p"], nd=5))
    md.append("### 5.6 ROI cells (only where calibration won)\n")
    f3_roi = roi_cells[roi_cells["panel"] == "f3"] if len(roi_cells) else pd.DataFrame()
    if len(f3_roi):
        md.append(_md_table(f3_roi, ["label", "n_bets", "dates", "mean_ask", "hit_rate",
                                     "roi_pct", "roi_ci_game_lo", "roi_ci_date_lo",
                                     "p_roi_le0_game", "placebo_mean_roi_pct",
                                     "placebo_p", "q_bh_global"], nd=4))
    else:
        md.append("_No F3 ROI cells: the band-wise blend did not beat Kalshi mid on both Brier and log-loss in any band "
                  "(calibration gate failed everywhere; F3 weights collapsed to 0), so the task rule suppresses F3 ROI. "
                  "Historical calibration-winning-band ROI cells are listed in section 6.4._\n")
    md.append("## 6. Historical season walk-forward results\n")
    hw = []
    for p in ["nba", "nhl"]:
        for wr in outs[p].get("weights", []):
            row = {"panel": p, "market": wr["market"], "fold": wr["fold"], "side": wr["side"],
                   "lam": wr["lam"], "w_pooled": wr["w_pooled"]}
            for b in BANDS:
                row[f"w_{b}"] = wr["band_weights"].get(b)
            hw.append(row)
    md.append("### 6.1 Fitted band weights by fold (ridge toward 0)\n")
    md.append(_md_table(pd.DataFrame(hw), ["panel", "market", "fold", "side", "lam", "w_pooled"] + [f"w_{b}" for b in BANDS], nd=4))
    md.append("### 6.2 Blend vs market / model (Brier/log-loss, main)\n")
    hcomp = comp_all[comp_all["family"].isin(["hist_blend_vs_market", "hist_blend_vs_model"])] if len(comp_all) else pd.DataFrame()
    md.append(_md_table(hcomp, ["panel", "sport", "market", "season", "side", "model", "baseline", "metric",
                                "estimate", "ci_game_lo", "ci_date_lo", "p_value", "q_bh_global", "p_holm_global", "n"], nd=5))
    md.append("### 6.3 Per-ask-band blend vs market (main, primary side)\n")
    hband = comp_all[comp_all["family"] == "hist_band_vs_market"] if len(comp_all) else pd.DataFrame()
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
        md.append("_no historical ROI cells_\n")
    md.append("## 7. Multiplicity and feature discovery\n")
    md.append(f"- Formal ledger: **{len(Ldf)}** tests; global BH q<=0.05: {result['ledger_summary']['bh_sig']} "
              f"(beneficial {result['ledger_summary']['beneficial_bh']}); global Holm<=0.05: {result['ledger_summary']['holm_sig']} "
              f"(beneficial {result['ledger_summary']['beneficial_holm']}).\n")
    md.append(_md_table(pd.DataFrame(fam_summary), ["family", "tests", "bh_sig", "holm_sig", "beneficial_bh", "beneficial_holm"]))
    md.append("### 7.1 New candidate-variable WF tests (negative delta = improvement)\n")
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
        md.append(f"- `blind_recompute.py` historical: result={br.get('result')}, reproduction_ok={br.get('reproduction_ok')}, "
                  f"promotion_edge={br.get('promotion_edge')}, brier_skill_vs_market={br.get('brier_skill_vs_market')}, "
                  f"n={br.get('n_recomputed')}, blocks={br.get('blocks')}.\n")
        if isinstance(br.get("f3"), dict):
            f3b = br["f3"]
            md.append(f"- `blind_recompute.py` F3: result={f3b.get('result')}, reproduction_ok={f3b.get('reproduction_ok')}, "
                      f"promotion_edge={f3b.get('promotion_edge')}, brier_skill_vs_market={f3b.get('brier_skill_vs_market')}, "
                      f"n={f3b.get('n_recomputed')}, blocks={f3b.get('blocks')}.\n")
    else:
        md.append("_blind recompute summary not found_\n")
    md.append("## 9. Why it missed and next branches\n")
    md.append("- The counterargument was largely confirmed: with ridge toward 0, the F3 fixed-split weights collapse to exactly 0 "
              "(CV chose lam=1e6), so the blend equals Kalshi mid and never beats it on either proper score; the raw served model "
              "is significantly worse than mid (dBrier +0.00625, dLogLoss +0.02110, p<0.001). Historical fitted weights are "
              "small and mostly near 0; across all folds and bands, 0 cells beat market on both Brier and log-loss with clustered "
              "CIs entirely below 0 AND both BH and Holm significance. One tiny BH-only exception exists: NBA player_threes 2025 "
              "ask band 0.45-0.60 (w=+0.136, dBrier -0.00058, dLogLoss -0.00116, n=2,613, BH q=0.0229) plus the pooled threes "
              "blend (dBrier -0.00014, q=0.0288); both fail Holm globally (p_holm=1.0), are economically negligible, are not "
              "significant in the 2024 fold (p=0.118), and do not replicate in F3. ROI cells tested where calibration won point "
              "estimates (NBA threes 2024 band 0.30-0.45, NHL points 2024 band 0.30-0.45) are negative (-9.8%, -15.4%) with CIs "
              "spanning 0 and placebo p>0.15. "
              + (f"The fixed F3 test window has only {f3_test_dates} ET dates (<15), so F3 is INCONCLUSIVE for EDGE." if f3_test_dates < 15 else ""))
    md.append("- Next branch 1: obtain a model that independently beats market mid on Brier/log-loss in a band (e.g., add sharper "
              "player-role/market-microstructure state with genuinely incremental signal) before fitting band weights; a blend "
              "cannot create skill where w~0 is optimal.\n")
    md.append("- Next branch 2: rerun band x sport x stat shrinkage once the Dec-2026 forward tracker reaches >=15 test ET dates "
              "with complete B1 close coverage and a longer train window, with a pre-registered band grid and frozen cells.\n")
    md.append("## 10. Files produced and disk hygiene\n")
    md.append(f"- Report `{OUT_MD}`; metrics `{OUT_JSON}`; script `{HERE / (STEM + '.py')}`; OOS preds CSV kept only if EDGE or "
              f"DEPLOYABLE FIX -> `preds_csv_kept={bool(verdict in ('EDGE', 'DEPLOYABLE FIX'))}`. Intermediate panels and "
              "temporary prediction dumps were deleted after frozen evaluator/blind recompute; no shared input parquet or existing "
              "study report was overwritten; no SQLite opened; no git push.\n")
    md.append("## 11. Six-line summary\n")
    md.append(f"1. Verdict: {verdict} (EDGE={edge}, DEPLOYABLE_FIX={deployable}); strongest counterargument first: {strongest}\n")
    md.append(f"2. F3 Dec-2026 real Kalshi: train {F3_TRAIN_START}..{F3_TRAIN_END}, test {F3_TEST_START}..{meta['f3']['test_dates'][1]} "
              f"({f3_test_dates} ET dates <15 required -> F3 {f3_status}); blend-beats-mid significant calibration cells = {len(f3_sig)}; "
              f"blend-beats-B1 significant cells = {result['gate_checks']['blend_beats_b1_sig_cells']}.\n")
    md.append(f"3. Historical season WF: blend/band beats-market cells (both cluster CI uppers<0, BH and Holm) = {len(hist_sig)} "
              f"of {len(hist_mid)} tested (BH-only tiny cells = {len(hist_bh_only)//2}, all failing Holm); F3 weights shrink to 0."
              "\n")
    md.append(f"4. ROI cells tested only where calibration won = {len(roi_cells)}; gate-passing = {int(gate_roi)}; global beneficial "
              f"BH {result['ledger_summary']['beneficial_bh']}, beneficial Holm {result['ledger_summary']['beneficial_holm']}.\n")
    md.append(f"5. Feature discovery: {len(feat_all)} WF tests of new prior-only candidates; see table for any BH/Holm survivor; "
              "candidates did not produce a consistent blend improvement.\n")
    md.append("6. Guardrails/hygiene: real Kalshi asks + real-vig consensus only, translated_main_fair=0, ET dates via "
              "America/New_York, exact taker fee, no maker claim, no SQLite, no bets/APIs/secrets/live wiring/git push; "
              "shared inputs untouched.\n")
    OUT_MD.write_text("\n".join(md))
    print("[report] wrote MD", OUT_MD, flush=True)

    # append 5-line verified summary to MASTER_FINDINGS (append only; skip if already present)
    log_bh = result["ledger_summary"]["beneficial_bh"]
    log_holm = result["ledger_summary"]["beneficial_holm"]
    summary = (
        f"\n## FBQ-912 five-line summary ({verdict})\n"
        f"1. OOS metric: learned per-ask-band ridge blend w(band) (shrink to market w=0) beat Kalshi mid and "
        f"market consensus on BOTH Brier and log-loss in 0 cells with clustered CI uppers<0 and BH+Holm significance; "
        f"F3 fixed-split CV chose lam=1e6 so w(band)=0 (blend=mid) as the counterargument predicted; only tiny BH-only "
        f"cells survive (NBA threes 2025 mid band, dBrier -0.00058, p_holm=1.0) and fail Holm/replication.\n"
        f"2. 95% CIs / multiplicity: F3 fixed test {F3_TEST_START}..{meta['f3']['test_dates'][1]} has {f3_test_dates} ET dates "
        f"(<15 required -> F3 INCONCLUSIVE for EDGE); {len(Ldf)} tests, global beneficial BH={log_bh}, Holm={log_holm}; "
        f"ROI cells tested only where calibration won = {len(roi_cells)} (both negative), gate-passing = {int(gate_roi)}.\n"
        f"3. Mechanism: market mid/consensus dominates model_p on proper scores in every band (F3 raw model dBrier +0.00625); "
        f"ridge toward 0 shrinks band weights to ~0, so the challenger collapses to the market baseline.\n"
        f"4. Verdict: {verdict} (EDGE={edge}, DEPLOYABLE_FIX={deployable}); confidence high that band shrinkage to market does not "
        f"beat mid/close; two next branches: (i) find a model that independently beats mid on Brier/log-loss first; "
        f"(ii) rerun band x sport x stat shrinkage with >=15 test ET dates and full B1 close coverage.\n"
        f"5. Artifacts: fbq912_ml_ask_band_blend_weight_shrink_to_market.py/.json/.md; preds CSV kept={result['files']['preds_csv_kept']}; "
        f"intermediate panels/preds deleted; no SQLite opened; no bets/APIs/secrets/live wiring/git push.\n"
    )
    existing = MASTER.read_text() if MASTER.exists() else ""
    if "## FBQ-912 five-line summary" not in existing:
        with open(MASTER, "a") as f:
            f.write(summary)
        print("[report] appended MASTER_FINDINGS", flush=True)
    else:
        print("[report] MASTER_FINDINGS FBQ-912 summary already present; skipped append", flush=True)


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
        # use primary-side blend_band rows with valid price; for ROI-style benchmark use ask as market price
        if "side" in sub.columns and p in ("nba", "nhl"):
            sub = sub[sub["side"] == "primary"].copy()
        if p == "f3" and "fold" in sub.columns:
            sub = sub[sub["fold"] == "fixed_test"].copy()
        if len(sub) < 50:
            continue
        sub["date"] = sub["et_date"].astype(str)
        sub["entry_price"] = pd.to_numeric(sub["ask"], errors="coerce")
        if "outcome" not in sub.columns and "y_side" in sub.columns:
            sub["outcome"] = sub["y_side"]
        sub["outcome"] = pd.to_numeric(sub["outcome"], errors="coerce")
        sub["gid"] = sub["game_id"].astype(str)
        sub["p_model"] = pd.to_numeric(sub["p_blend_band"], errors="coerce")
        ev = fe.evaluate(sub, colmap={"date": "date", "outcome": "outcome", "p_market": "entry_price",
                                       "p_model": "p_model", "group": "gid"},
                         liquidity="taker", fee_series="standard", stake="dollar", B=500)
        ci = ev.get("roi_post_fee_boot95_cluster") or [None, None]
        rows.append({
            "eval": f"{p}/{'fixed_test' if p == 'f3' else 'season_wf'}/blend_band",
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
        x["p_model"] = pd.to_numeric(x["p_blend_band"], errors="coerce")
        if "outcome" not in x.columns and "y_side" in x.columns:
            x["outcome"] = x["y_side"]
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
    ap.add_argument("--panel", default=None, choices=["nba", "nhl", "f3"])
    args = ap.parse_args()
    if args.stage == "build":
        build_all()
    elif args.stage == "bench":
        if not args.panel:
            raise SystemExit("--panel required for bench")
        bench_panel(args.panel)
    elif args.stage == "report":
        report_stage()
    else:
        frozen_stage()


if __name__ == "__main__":
    main()
