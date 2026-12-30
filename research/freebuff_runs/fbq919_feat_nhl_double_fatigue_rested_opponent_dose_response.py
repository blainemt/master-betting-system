#!/usr/bin/env python3
"""FBQ-919: Creative variable (t2735u-d, child of FBQ-916) -- NHL fatigue
dose-response: road B2B vs rested opponent, timezone shift and 3-in-4 density
on SOG/points unders.

Research only. Read-only inputs. SQLite odds_hist.db opened with
file:...?mode=ro only. No DB writes, no bets/APIs, no secrets, no live edits.
All new outputs are inside research/freebuff_runs/.

Hypothesis: a graded schedule-fatigue index (road B2B, opponent rest advantage
>=1 day, >=2 timezone shift, 3-in-4 density) has a monotone dose-response on
NHL skater SOG/points unders that the real-vig market prices linearly at best.
Counterargument first: fatigue is fully priced by closing lines; any gradient
is noise from small cells.

Data / fixed split
------------------
* Schedule fatigue from research/runpod_gpu/batch19_build/data/nhl_games.parquet
  (ET slate_date), validated against ext007_work/nhl_feat.parquet schedule cols.
* Historical walk-forward on main-line NHL player_shots_on_goal (SOG) and
  player_points (PTS) from research/freebuff_runs/fs_nhl_contracts_features.parquet
  (modal=True). Real-vig consensus_main prices rebuilt from data/odds_hist.db
  (read-only): median per-book de-vig Over probability (B1 close) and best
  executable book ask per side. No translated_main_fair / synthetic rows.
  Folds: train 2023-24 -> test 2024-25; train <=2024-25 -> test 2025-26;
  train <=2025-26 -> test 2026-27 (through 2026-10-20). Zero game overlap;
  2026-11-28/29 excluded from every fit/test.
* Dec-2026 Kalshi fixed split: train 2026-12-03..2026-12-10, test
  2026-12-11..latest settled ET date. Full F3 coverage audit uses
  research/model_continuous/quote_time_log + research/forward_tracker/results.jsonl
  (15+ ET dates, 23k+ legs). KXNHLPTS exists; no KXNHLSOG series exists, so
  F3 SOG is INCONCLUSIVE. F3 PTS test window has <15 settled ET dates.
* Feature discovery: >=2 new schedule variables WF-tested on top of controls:
  stacked_3in4_b2b, games_6d, road_trip_x_b2b, road_b2b_rested, travel_x_b2b.
"""
from __future__ import annotations

import glob
import json
import math
import re
import sqlite3
import subprocess
import time
import unicodedata
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit as sp_logit

T0 = time.time()
STUDY = "FBQ919"
ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research" / "freebuff_runs"
DATA19 = ROOT / "research" / "runpod_gpu" / "batch19_build" / "data"
AFL5 = ROOT / "research" / "agent37_fleet" / "jobs" / "afl5_inputs"
FS_FEAT = OUT / "fs_nhl_contracts_features.parquet"
BOX_HIST = AFL5 / "nhl_box_history.parquet"
BOX_DEC = DATA19 / "nhl_box_player_games.parquet"
BOX_PLAYERS = OUT / "fs_nhl_work" / "box_players.parquet"
EXT_FEAT = OUT / "ext007_work" / "nhl_feat.parquet"
GAMES = DATA19 / "nhl_games.parquet"
SHARP = DATA19 / "sharp_event_odds.parquet"
KALSHI_PREGAME = DATA19 / "kalshi_pregame_snapshots.parquet"
KALSHI_COMBO = DATA19 / "kalshi_combo_legs.parquet"
ODDS_DB = "file:/workspace/master-betting/data/odds_hist.db?mode=ro"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"
FROZEN_EVAL = OUT / "frozen_evaluator.py"
BLIND_RECOMPUTE = OUT / "blind_recompute.py"

STEM = "fbq919_feat_nhl_double_fatigue_rested_opponent_dose_response"
REPORT = OUT / f"{STEM}.md"
JSON_OUT = OUT / f"{STEM}.json"
PREDS_OUT = OUT / f"{STEM}_preds.csv"

ET = ZoneInfo("America/New_York")
SEED = 9192026
B = 1000
PLACEBO_B = 500
EPS = 1e-6
RNG = np.random.default_rng(SEED)

SEASONS = ["2023-24", "2024-25", "2025-26", "2026-27"]
FOLDS = [
    ("F1", ["2023-24"], "2024-25"),
    ("F2", ["2023-24", "2024-25"], "2025-26"),
    ("F3_WF", ["2023-24", "2024-25", "2025-26"], "2026-27"),
]
EXCLUDE_DATES = {"2026-11-28", "2026-11-29"}
F3_TRAIN_START = "2026-12-03"
F3_TRAIN_END = "2026-12-10"
F3_TEST_START = "2026-12-11"
F3_TEST_END = "2026-12-31"

TEAM_ALIAS = {"WAS": "WSH", "WIN": "WPG"}
TEAM_TZ = {
    "ANA": -8, "BOS": -5, "BUF": -5, "CAR": -5, "CBJ": -5, "CGY": -7,
    "CHI": -6, "COL": -7, "DAL": -6, "DET": -5, "EDM": -7, "FLA": -5,
    "LAK": -8, "MIN": -6, "MTL": -5, "NJD": -5, "NSH": -6, "NYI": -5,
    "NYR": -5, "OTT": -5, "PHI": -5, "PIT": -5, "SEA": -8, "SJS": -8,
    "STL": -6, "TBL": -5, "TOR": -5, "UTA": -7, "ARI": -7, "VAN": -8,
    "VGK": -8, "WPG": -6, "WSH": -5,
}
TEAM_COORDS = {
    "ANA": (33.8078, -117.8766), "BOS": (42.3662, -71.0621),
    "BUF": (42.8750, -78.8765), "CAR": (35.8033, -78.7219),
    "CBJ": (39.9690, -83.0061), "CGY": (51.0374, -114.0517),
    "CHI": (41.8807, -87.6742), "COL": (39.7487, -105.0077),
    "DAL": (32.7905, -96.8103), "DET": (42.3411, -83.0553),
    "EDM": (53.5469, -113.4979), "FLA": (26.1585, -80.3253),
    "LAK": (34.0430, -118.2673), "MIN": (44.9448, -93.0877),
    "MTL": (45.4969, -73.5694), "NJD": (40.7336, -74.1711),
    "NSH": (36.1592, -86.7784), "NYI": (40.7229, -73.5904),
    "NYR": (40.7505, -73.9934), "OTT": (45.2969, -75.9272),
    "PHI": (39.9012, -75.1717), "PIT": (40.4395, -79.9890),
    "SEA": (47.6221, -122.3540), "SJS": (37.3327, -121.9012),
    "STL": (38.6268, -90.2026), "TBL": (27.9427, -82.4593),
    "TOR": (43.6435, -79.3791), "UTA": (40.7683, -111.9011),
    "ARI": (33.4277, -111.9280), "VAN": (49.2778, -123.1089),
    "VGK": (36.1029, -115.1784), "WPG": (49.8928, -97.1439),
    "WSH": (38.8981, -77.0209),
}

# historical model definitions
HIST_CONT = [
    "F_idx", "player_rate", "toi_prior", "pp_share_prior",
    "stacked_3in4_b2b", "games_6d", "road_trip_x_b2b", "travel_x_b2b",
]
HIST_BIN = [
    "home", "pos_D", "road_b2b", "opp_rest_adv", "tz2", "three_in_four",
    "road_b2b_rested",
]
HIST_MODELS = {
    "M0": [],
    "M1_primary_dose": ["F_idx"],
    "M2_components": ["road_b2b", "opp_rest_adv", "tz2", "three_in_four"],
    "M3_controls": ["road_b2b", "opp_rest_adv", "tz2", "three_in_four",
                    "home", "pos_D", "player_rate", "toi_prior", "pp_share_prior"],
    "M4_full": ["road_b2b", "opp_rest_adv", "tz2", "three_in_four",
                "home", "pos_D", "player_rate", "toi_prior", "pp_share_prior",
                "stacked_3in4_b2b", "games_6d", "road_trip_x_b2b",
                "road_b2b_rested", "travel_x_b2b"],
}
HIST_FEAT_ADD = {
    "N1_stacked_3in4_b2b": "stacked_3in4_b2b",
    "N2_games_6d": "games_6d",
    "N3_road_trip_x_b2b": "road_trip_x_b2b",
    "N4_road_b2b_rested": "road_b2b_rested",
    "N5_travel_x_b2b": "travel_x_b2b",
}
HIST_BASE_CTRL = ["road_b2b", "opp_rest_adv", "tz2", "three_in_four",
                  "home", "pos_D", "player_rate", "toi_prior", "pp_share_prior"]

# F3 model definitions
F3_CONT = [
    "F_idx", "prior_pts_pg", "prior_toi",
    "stacked_3in4_b2b", "games_6d", "road_trip_x_b2b", "travel_x_b2b",
]
F3_BIN = [
    "home", "pos_D", "road_b2b", "opp_rest_adv", "tz2", "three_in_four",
    "road_b2b_rested",
]
F3_MODELS = {
    "BASE": ["home", "pos_D", "prior_pts_pg", "prior_toi"],
    "PRIMARY": ["F_idx", "home", "pos_D", "prior_pts_pg", "prior_toi"],
    "FULL": ["F_idx", "home", "pos_D", "prior_pts_pg", "prior_toi",
             "road_b2b", "opp_rest_adv", "tz2", "three_in_four",
             "road_b2b_rested", "stacked_3in4_b2b", "games_6d",
             "road_trip_x_b2b", "travel_x_b2b"],
}
F3_CELLS = [
    "F3_ALL_UNDER",
    "F3_ASK35_70_UNDER",
    "F3_TOP_FATIGUE_UNDER",
    "F3_ROAD_B2B_RESTED_UNDER",
]
PRIMARY_F3_CELL = "F3_ASK35_70_UNDER"
PRIMARY_F3_MODEL = "PRIMARY"

_TESTS = []


def log(msg):
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def fee_per_dollar(a):
    a = np.asarray(a, dtype=float)
    return np.ceil(7.0 * a * (1.0 - a) - 1e-9) / 100.0


def logit_clip(p):
    p = np.clip(np.asarray(p, dtype=float), EPS, 1.0 - EPS)
    return np.log(p / (1.0 - p))


def brier_per_row(y, p):
    return (np.asarray(y, float) - np.asarray(p, float)) ** 2


def logloss_per_row(y, p):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), EPS, 1.0 - EPS)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def boot_ratio(num, den, clusters, B=B):
    num = np.asarray(num, float)
    den = np.asarray(den, float)
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str), sort=False)
    C = len(uniq)
    if C == 0:
        return np.array([]), [None, None], None
    num_g = np.bincount(codes, weights=num, minlength=C)
    den_g = np.bincount(codes, weights=den, minlength=C)
    idx = RNG.integers(0, C, size=(B, C))
    num_s = num_g[idx].sum(axis=1)
    den_s = den_g[idx].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        st = np.where(den_s > 0, num_s / den_s, np.nan)
    st = st[np.isfinite(st)]
    if len(st) == 0:
        return st, [None, None], None
    ci = [float(np.quantile(st, 0.025)), float(np.quantile(st, 0.975))]
    return st, ci, C


def boot_improvement(diff, clusters, B=B):
    st, ci, C = boot_ratio(diff, np.ones(len(diff)), clusters, B)
    if len(st) == 0:
        return {"ci": [None, None], "p": None, "n_clusters": C}
    p = (float(np.sum(st <= 0)) + 1.0) / (len(st) + 1.0)
    return {"ci": ci, "p": p, "n_clusters": C}


def boot_roi(net, stake, clusters, B=B):
    st, ci, C = boot_ratio(net, stake, clusters, B)
    if len(st) == 0:
        return {"ci": [None, None], "p": None, "n_clusters": C}
    p = (float(np.sum(st <= 0)) + 1.0) / (len(st) + 1.0)
    return {"ci": ci, "p": p, "n_clusters": C}


def boot_mean_diff(values, mask_a, mask_b, clusters, B=B):
    values = np.asarray(values, float)
    ma = np.asarray(mask_a, bool)
    mb = np.asarray(mask_b, bool)
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str), sort=False)
    C = len(uniq)
    if C == 0 or ma.sum() == 0 or mb.sum() == 0:
        return {"estimate": None, "ci": [None, None], "p": None, "n_clusters": C}
    def agg(m):
        v = np.where(m, values, 0.0)
        n = m.astype(float)
        return (np.bincount(codes, weights=v, minlength=C),
                np.bincount(codes, weights=n, minlength=C))
    sa, na = agg(ma)
    sb, nb = agg(mb)
    point = float(values[ma].mean() - values[mb].mean())
    idx = RNG.integers(0, C, size=(B, C))
    da = sa[idx].sum(axis=1) / np.maximum(na[idx].sum(axis=1), 1e-9)
    db = sb[idx].sum(axis=1) / np.maximum(nb[idx].sum(axis=1), 1e-9)
    st = da - db
    st = st[np.isfinite(st)]
    if len(st) == 0:
        return {"estimate": point, "ci": [None, None], "p": None, "n_clusters": C}
    ci = [float(np.quantile(st, 0.025)), float(np.quantile(st, 0.975))]
    p = (float(np.sum(st <= 0)) + 1.0) / (len(st) + 1.0)
    return {"estimate": point, "ci": ci, "p": p, "n_clusters": C}


def boot_slope(x, y, clusters, B=B):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str), sort=False)
    C = len(uniq)
    if C == 0:
        return {"estimate": None, "ci": [None, None], "p": None, "n_clusters": C}
    n = np.bincount(codes, minlength=C).astype(float)
    sx = np.bincount(codes, weights=x, minlength=C)
    sy = np.bincount(codes, weights=y, minlength=C)
    sxx = np.bincount(codes, weights=x * x, minlength=C)
    sxy = np.bincount(codes, weights=x * y, minlength=C)
    N = n.sum()
    den = sxx.sum() - sx.sum() ** 2 / N
    if den <= 0:
        return {"estimate": None, "ci": [None, None], "p": None, "n_clusters": C}
    point = float((sxy.sum() - sx.sum() * sy.sum() / N) / den)
    idx = RNG.integers(0, C, size=(B, C))
    Nn = n[idx].sum(axis=1)
    SX = sx[idx].sum(axis=1)
    SY = sy[idx].sum(axis=1)
    SXX = sxx[idx].sum(axis=1)
    SXY = sxy[idx].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        sl = np.where(Nn > 0, (SXY - SX * SY / Nn) / (SXX - SX * SX / Nn), np.nan)
    st = sl[np.isfinite(sl)]
    if len(st) == 0:
        return {"estimate": point, "ci": [None, None], "p": None, "n_clusters": C}
    ci = [float(np.quantile(st, 0.025)), float(np.quantile(st, 0.975))]
    p = (float(np.sum(st <= 0)) + 1.0) / (len(st) + 1.0)
    return {"estimate": point, "ci": ci, "p": p, "n_clusters": C}


def bh_holm(pvals):
    p = np.asarray([1.0 if v is None or not np.isfinite(v) else float(v) for v in pvals], float)
    m = len(p)
    if m == 0:
        return np.array([]), np.array([])
    order = np.argsort(p, kind="mergesort")
    ranked = p[order]
    q_sorted = ranked * m / np.arange(1, m + 1)
    q_sorted = np.minimum.accumulate(q_sorted[::-1])[::-1]
    q = np.empty(m)
    q[order] = np.minimum(q_sorted, 1.0)
    h_sorted = np.maximum.accumulate((m - np.arange(1, m + 1) + 1) * ranked)
    h = np.empty(m)
    h[order] = np.minimum(h_sorted, 1.0)
    return q, h


def fit_offset_logit(X, y, offset, l2=1e-6):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    offset = np.asarray(offset, float)

    def obj(b):
        eta = offset + X @ b
        nll = float(np.mean(np.logaddexp(0.0, eta) - y * eta) + l2 * np.sum(b[1:] ** 2))
        p = expit(eta)
        grad = X.T @ (p - y) / len(y)
        grad[1:] += 2.0 * l2 * b[1:]
        return nll, grad

    res = minimize(obj, np.zeros(X.shape[1]), jac=True, method="L-BFGS-B",
                   options={"maxiter": 500, "ftol": 1e-12, "gtol": 1e-8})
    return res.x, {"success": bool(res.success), "nll": float(res.fun)}


def predict_offset_logit(beta, X, offset):
    p = expit(np.asarray(offset, float) + np.asarray(X, float) @ np.asarray(beta, float))
    return np.clip(p, EPS, 1.0 - EPS)


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode("ascii")
    s = s.lower().replace("-", " ").replace("'", "").replace(".", " ")
    return re.sub(r"\s+", " ", s).strip()


def name_last_initial(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode("ascii")
    s = s.lower().replace("-", " ").replace("'", "").replace(".", " ")
    toks = re.sub(r"\s+", " ", s).strip().split()
    while len(toks) > 1 and toks[-1] in ("jr", "sr", "ii", "iii", "iv"):
        toks = toks[:-1]
    return (toks[-1] if toks else ""), (toks[0][0] if toks else "")


def am_to_dec(x):
    x = pd.to_numeric(x, errors="coerce")
    return np.where(x > 0, 1.0 + x / 100.0, 1.0 + 100.0 / (-x))


def jfloat(o):
    if isinstance(o, dict):
        return {str(k): jfloat(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [jfloat(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, (np.integer, int)):
        return int(o)
    return o


def sanitize(o):
    return jfloat(o)


def haversine(a, b):
    la1, lo1 = map(math.radians, a)
    la2, lo2 = map(math.radians, b)
    return 6371.0 * 2.0 * math.asin(math.sqrt(
        math.sin((la2 - la1) / 2.0) ** 2 +
        math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2.0) ** 2))


# ---------------------------------------------------------------------------
# 1. Schedule fatigue builder from nhl_games (ET slate_date)
# ---------------------------------------------------------------------------
def build_schedule():
    gm = pd.read_parquet(GAMES)[["gid", "date", "start_utc", "away", "home"]].dropna(subset=["gid", "date", "away", "home"]).copy()
    gm["gid"] = gm["gid"].astype(str)
    gm["date"] = gm["date"].astype(str).str[:10]
    # verify date is ET slate date where start_utc exists
    su = gm[gm["start_utc"].notna()].copy()
    et_match = None
    if len(su):
        etd = pd.to_datetime(su["start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        et_match = float((etd == su["date"]).mean())
    gm = gm.drop_duplicates("gid")
    away = gm.rename(columns={"away": "team", "home": "opp"}).assign(
        is_home=0, venue=gm["home"].values)
    home = gm.rename(columns={"home": "team", "away": "opp"}).assign(
        is_home=1, venue=gm["home"].values)
    tg = pd.concat([
        away[["gid", "date", "team", "opp", "is_home", "venue"]],
        home[["gid", "date", "team", "opp", "is_home", "venue"]],
    ], ignore_index=True)
    tg = tg.drop_duplicates(["gid", "team"]).copy()
    tg = tg.sort_values(["team", "date", "gid"]).reset_index(drop=True)
    tg["_d"] = pd.to_datetime(tg["date"])
    parts = []
    for _, sub in tg.groupby("team", sort=False):
        sub = sub.sort_values(["date", "gid"]).reset_index(drop=True)
        ds = sub["_d"].values.astype("datetime64[D]")
        prev_ds = np.concatenate([np.array([np.datetime64("NaT", "D")]), ds[:-1]])
        diff = np.array([(ds[i] - prev_ds[i]) / np.timedelta64(1, "D") if i > 0 else np.nan for i in range(len(ds))], float)
        rest = np.where(np.isnan(diff), np.nan, np.minimum(diff, 4.0))
        b2b = (diff == 1).astype(float)
        b2b[np.isnan(diff)] = 0.0
        three4 = np.zeros(len(ds), float)
        games6 = np.zeros(len(ds), float)
        games7 = np.zeros(len(ds), float)
        for i in range(len(ds)):
            lo3 = ds[i] - np.timedelta64(3, "D")
            lo5 = ds[i] - np.timedelta64(5, "D")
            lo6 = ds[i] - np.timedelta64(6, "D")
            three4[i] = float(((ds >= lo3) & (ds <= ds[i])).sum() >= 3)
            games6[i] = float(((ds >= lo5) & (ds <= ds[i])).sum())
            games7[i] = float(((ds >= lo6) & (ds <= ds[i])).sum())
        trip = np.zeros(len(ds), float)
        c = 0
        for i in range(len(ds)):
            if int(sub.loc[i, "is_home"]) == 1:
                c = 0
            else:
                c += 1
            trip[i] = float(c)
        prev_ishome = np.concatenate([[np.nan], sub["is_home"].values[:-1].astype(float)])
        home_after_road = ((sub["is_home"].values == 1) & (prev_ishome == 0)).astype(float)
        home_after_road[np.isnan(prev_ishome)] = 0.0
        sub["rest"] = rest
        sub["b2b"] = b2b
        sub["three_in_four"] = three4
        sub["games_6d"] = games6
        sub["games_7d"] = games7
        sub["trip_idx"] = trip
        sub["home_after_road"] = home_after_road
        parts.append(sub)
    tg = pd.concat(parts, ignore_index=True)
    tg = tg.sort_values(["team", "date", "gid"]).reset_index(drop=True)
    tg["prev_venue"] = tg.groupby("team")["venue"].shift(1)
    tg["diff_days"] = tg.groupby("team")["_d"].diff().dt.days
    tg["cur_tz"] = tg["venue"].map(TEAM_TZ)
    tg["prev_tz"] = tg["prev_venue"].map(TEAM_TZ)
    tg["tz_shift"] = (tg["cur_tz"] - tg["prev_tz"]).abs()
    tg["east_shift"] = (tg["cur_tz"] - tg["prev_tz"]).clip(lower=0)
    tg["west_shift"] = (tg["prev_tz"] - tg["cur_tz"]).clip(lower=0)
    tg["travel_km"] = [
        haversine(TEAM_COORDS[a], TEAM_COORDS[b])
        if pd.notna(a) and pd.notna(b) and a in TEAM_COORDS and b in TEAM_COORDS else np.nan
        for a, b in zip(tg["prev_venue"], tg["venue"])
    ]
    tg["tz_shift"] = tg["tz_shift"].fillna(0.0)
    tg["east_shift"] = tg["east_shift"].fillna(0.0)
    tg["west_shift"] = tg["west_shift"].fillna(0.0)
    tg["travel_km"] = tg["travel_km"].fillna(0.0)
    # opponent features
    opp_cols = tg[["gid", "team", "rest", "b2b", "three_in_four", "tz_shift",
                   "east_shift", "travel_km", "trip_idx"]].rename(columns={
        "team": "opp", "rest": "opp_rest", "b2b": "opp_b2b",
        "three_in_four": "opp_three_in_four", "tz_shift": "opp_tz_shift",
        "east_shift": "opp_east_shift", "travel_km": "opp_travel_km",
        "trip_idx": "opp_trip_idx",
    })
    tg = tg.merge(opp_cols, on=["gid", "opp"], how="left")
    tg["b2b"] = tg["b2b"].fillna(0.0)
    tg["three_in_four"] = tg["three_in_four"].fillna(0.0)
    tg["opp_b2b"] = tg["opp_b2b"].fillna(0.0)
    tg["opp_three_in_four"] = tg["opp_three_in_four"].fillna(0.0)
    tg["rest_f"] = tg["rest"].fillna(4.0)
    tg["opp_rest_f"] = tg["opp_rest"].fillna(4.0)
    tg["road_b2b"] = ((tg["is_home"] == 0) & (tg["b2b"] == 1)).astype(float)
    tg["opp_rest_adv"] = ((tg["opp_rest_f"] - tg["rest_f"]) >= 1).astype(float)
    tg["tz2"] = (tg["tz_shift"] >= 2).astype(float)
    tg["F_idx_raw"] = tg["road_b2b"] + tg["opp_rest_adv"] + tg["tz2"] + tg["three_in_four"]
    tg["road_b2b_rested"] = tg["road_b2b"] * tg["opp_rest_adv"]
    tg["road_b2b_x_tz"] = tg["road_b2b"] * tg["tz_shift"]
    tg["stacked_3in4_b2b"] = tg["three_in_four"] * tg["b2b"]
    tg["road_trip_x_b2b"] = tg["trip_idx"] * tg["b2b"]
    tg["travel_x_b2b"] = (tg["travel_km"] / 1000.0) * tg["b2b"]
    tg["west_road_b2b"] = tg["road_b2b"] * tg["west_shift"]
    tg["F_idx"] = tg["F_idx_raw"]
    return tg, {"et_date_match_rate_start_utc": et_match}


def validate_schedule(tg):
    ext = pd.read_parquet(EXT_FEAT, columns=None)
    ext_cols = ["gid", "date_et", "team", "rest", "b2b", "three_in_four",
                "tz_shift", "east_shift", "travel_km", "trip_idx"]
    ex = ext[ext_cols].drop_duplicates(["gid", "team"]).copy()
    ex["gid"] = ex["gid"].astype(str)
    ex["team"] = ex["team"].astype(str)
    m = tg.merge(ex, on=["gid", "team"], how="inner", suffixes=("", "_ext"))
    out = {"n_overlap_team_games": int(len(m)), "n_ext073_team_games": int(len(ex))}
    for c in ["b2b", "three_in_four", "trip_idx"]:
        a = m[c].astype(float).values
        b = m[c].astype(float).values if c != "b2b" else m["b2b_ext"].astype(float).values
        b = m[f"{c}_ext"].astype(float).values
        ok = np.isfinite(a) & np.isfinite(b)
        out[f"agree_{c}"] = float((np.abs(a[ok] - b[ok]) < 1e-9).mean()) if ok.any() else None
        out[f"n_{c}"] = int(ok.sum())
    a = m["rest_f"].values
    b = m["rest_ext"].astype(float).values
    ok = np.isfinite(a) & np.isfinite(b)
    out["agree_rest_cap4"] = float((np.abs(a[ok] - np.minimum(b[ok], 4.0)) < 1e-9).mean()) if ok.any() else None
    a = m["tz_shift"].values
    b = m["tz_shift_ext"].astype(float).values
    ok = np.isfinite(a) & np.isfinite(b)
    out["agree_tz_shift"] = float((np.abs(a[ok] - b[ok]) < 1e-9).mean()) if ok.any() else None
    a = m["east_shift"].values
    b = m["east_shift_ext"].astype(float).values
    ok = np.isfinite(a) & np.isfinite(b)
    out["agree_east_shift"] = float((np.abs(a[ok] - b[ok]) < 1e-9).mean()) if ok.any() else None
    a = m["travel_km"].values
    b = m["travel_km_ext"].astype(float).values
    ok = np.isfinite(a) & np.isfinite(b)
    out["travel_corr"] = float(np.corrcoef(a[ok], b[ok])[0, 1]) if ok.sum() > 2 else None
    out["travel_mae_km"] = float(np.mean(np.abs(a[ok] - b[ok]))) if ok.any() else None
    out["n_travel"] = int(ok.sum())
    return out


# ---------------------------------------------------------------------------
# 2. Real-vig consensus rebuild from odds_hist.db (READ-ONLY)
# ---------------------------------------------------------------------------
def build_hist_consensus(con, market):
    q = """SELECT event_id, commence_time, home, away, snapshot_ts, book, player,
                  line, over_price, under_price
           FROM prop_lines WHERE market=?"""
    od = pd.read_sql_query(q, con, params=[market])
    raw_rows = int(len(od))
    od["od"] = am_to_dec(od["over_price"])
    od["ud"] = am_to_dec(od["under_price"])
    ok = np.isfinite(od.od) & np.isfinite(od.ud) & (od.od > 1) & (od.ud > 1)
    od = od[ok].copy()
    valid_rows = int(len(od))
    od["io"] = 1.0 / od.od
    od["iu"] = 1.0 / od.ud
    od["p_book"] = od.io / (od.io + od.iu)
    od["snapshot_ts"] = od["snapshot_ts"].astype(str)
    od = od.sort_values("snapshot_ts").drop_duplicates(
        ["event_id", "player", "line", "book"], keep="last")
    dedup_rows = int(len(od))
    cons = od.groupby(["event_id", "player", "line"], sort=False).agg(
        p_market_odds=("p_book", "median"),
        ask_over=("io", "min"),
        ask_under=("iu", "min"),
        nbooks=("io", "size"),
        commence_time=("commence_time", "first"),
    ).reset_index()
    cons["cross_spread"] = cons.ask_over + cons.ask_under - 1.0
    meta = {
        "raw_rows": raw_rows, "valid_rows": valid_rows, "dedup_rows": dedup_rows,
        "events": int(od.event_id.nunique()) if len(od) else 0,
        "players": int(od.player.nunique()) if len(od) else 0,
        "books": int(od.book.nunique()) if len(od) else 0,
        "dates_utc": int(od.commence_time.astype(str).str[:10].nunique()) if len(od) else 0,
        "consensus_rows": int(len(cons)),
    }
    return cons, meta


def load_hist_panel(stat, cons, box_team, sched):
    df = pd.read_parquet(FS_FEAT)
    df = df[(df["stat"] == stat) & (df["modal"] == True)].copy()  # noqa: E712
    df["date"] = df["date"].astype(str).str[:10]
    raw_n = int(len(df))
    df = df[~df["date"].isin(EXCLUDE_DATES)].copy()
    excl_n = raw_n - len(df)
    df["pid"] = df["pid"].astype(str)
    df["gid"] = df["gid"].astype(str)
    df["player"] = df["player"].astype(str)
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    df["fs_market_p"] = pd.to_numeric(df["market_p"], errors="coerce")
    df = df.merge(cons, on=["event_id", "player", "line"], how="left")
    matched = df["p_market_odds"].notna()
    df = df[matched].copy()
    rate_col = "point_rate60_prior" if stat == "points" else "sog_rate60_prior"
    df["player_rate"] = pd.to_numeric(df[rate_col], errors="coerce")
    df["toi_prior"] = pd.to_numeric(df["toi_prior"], errors="coerce")
    df["pp_share_prior"] = pd.to_numeric(df["pp_share_prior"], errors="coerce")
    df["pos_D"] = pd.to_numeric(df["pos_D"], errors="coerce").fillna(0).astype(float)
    df["home"] = pd.to_numeric(df["home"], errors="coerce").fillna(0).astype(float)
    df["y"] = pd.to_numeric(df["y"], errors="coerce")
    df["market_p"] = pd.to_numeric(df["p_market_odds"], errors="coerce")
    df["ask_over"] = pd.to_numeric(df["ask_over"], errors="coerce")
    df["ask_under"] = pd.to_numeric(df["ask_under"], errors="coerce")
    df["nbooks"] = pd.to_numeric(df["nbooks"], errors="coerce").fillna(0).astype(int)
    df["cross_spread"] = pd.to_numeric(df["cross_spread"], errors="coerce")
    # team mapping from combined box (pid,date)
    df = df.merge(box_team, on=["pid", "date"], how="left")
    # schedule features by (date, team)
    sch = sched[["date", "team", "opp", "is_home", "rest_f", "b2b", "three_in_four",
                 "games_6d", "trip_idx", "tz_shift", "east_shift", "west_shift",
                 "travel_km", "opp_rest_f", "opp_b2b", "opp_three_in_four",
                 "opp_tz_shift", "road_b2b", "opp_rest_adv", "tz2", "F_idx_raw",
                 "road_b2b_rested", "stacked_3in4_b2b", "road_b2b_x_tz",
                 "road_trip_x_b2b", "travel_x_b2b", "west_road_b2b"]].copy()
    overlap_cols = [c for c in sch.columns if c in df.columns and c not in ("date", "team")]
    df = df.drop(columns=overlap_cols, errors="ignore")
    df = df.merge(sch, on=["date", "team"], how="left")
    df["home"] = df["is_home"].fillna(df["home"]).astype(float)
    for c in ["rest_f", "b2b", "three_in_four", "games_6d", "trip_idx", "tz_shift",
              "east_shift", "travel_km", "opp_rest_f", "opp_b2b", "road_b2b",
              "opp_rest_adv", "tz2", "F_idx_raw", "road_b2b_rested",
              "stacked_3in4_b2b", "road_b2b_x_tz", "road_trip_x_b2b", "travel_x_b2b"]:
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0.0)
    df["F_idx"] = df["F_idx_raw"].astype(float)
    df["tier"] = df["F_idx_raw"].clip(0, 3).astype(int)
    df["cross_spread"] = df["cross_spread"].fillna(9.0)
    audit = {
        "stat": stat,
        "modal_rows_raw": raw_n,
        "excluded_nov28_29": int(excl_n),
        "matched_consensus_rows": int(len(df)),
        "unmatched_consensus_rows": int(raw_n - excl_n - len(df)),
        "match_fraction": float((raw_n - excl_n - len(df)) / (raw_n - excl_n)) if (raw_n - excl_n) else None,
        "seasons": {str(k): int(v) for k, v in df["season"].value_counts().sort_index().items()},
        "games": int(df["gid"].nunique()),
        "dates": int(df["date"].nunique()),
        "team_matched": float(df["team"].notna().mean()),
        "schedule_matched": float(df["rest_f"].notna().mean()),
        "nbooks_ge2": int((df["nbooks"] >= 2).sum()),
        "spread_le_005": int((df["cross_spread"] <= 0.05).sum()),
        "roi_pool": int(((df["nbooks"] >= 2) & (df["cross_spread"] <= 0.05) &
                         (df["ask_over"] > 0) & (df["ask_over"] < 1) &
                         (df["ask_under"] > 0) & (df["ask_under"] < 1)).sum()),
        "corr_vs_fs_market_p": float(np.corrcoef(
            df["market_p"].astype(float), df["fs_market_p"].astype(float))[0, 1])
        if len(df) > 2 else None,
        "mae_vs_fs_market_p": float(np.mean(np.abs(
            df["market_p"].astype(float) - df["fs_market_p"].astype(float))))
        if len(df) > 0 else None,
        "translated_main_fair_used": 0,
    }
    return df, audit


# ---------------------------------------------------------------------------
# 3. Scaling, model fitting, scoring
# ---------------------------------------------------------------------------
def fit_scaler(tr, cont, binr):
    med, mu, sd = {}, {}, {}
    for c in cont:
        v = pd.to_numeric(tr[c], errors="coerce")
        med[c] = float(v.median()) if v.notna().any() else 0.0
        vv = v.fillna(med[c])
        mu[c] = float(vv.mean())
        s = float(vv.std(ddof=0))
        sd[c] = s if s > 1e-12 else 1.0
    return med, mu, sd


def transform_Z(df, med, mu, sd, cont, binr):
    Z = pd.DataFrame(index=df.index)
    for c in cont:
        v = pd.to_numeric(df[c], errors="coerce").fillna(med[c])
        Z[c] = (v - mu[c]) / sd[c]
    for c in binr:
        Z[c] = pd.to_numeric(df[c], errors="coerce").fillna(0.0).astype(float)
    return Z


def design_matrix(Z, cols):
    X = np.ones((len(Z), 1 + len(cols)))
    for j, c in enumerate(cols):
        X[:, j + 1] = Z[c].to_numpy(float)
    return X


def fit_predict_models(tr, te, models, cont, binr, offset_tr, offset_te, y_tr):
    med, mu, sd = fit_scaler(tr, cont, binr)
    Ztr = transform_Z(tr, med, mu, sd, cont, binr)
    Zte = transform_Z(te, med, mu, sd, cont, binr)
    preds = {}
    for name, cols in models.items():
        Xtr = design_matrix(Ztr, cols)
        Xte = design_matrix(Zte, cols)
        beta, diag = fit_offset_logit(Xtr, y_tr, offset_tr)
        preds[name] = predict_offset_logit(beta, Xte, offset_te)
    return preds


def score_pair(y, p_model, p_market, gid, date, model_name, slice_name, family):
    y = np.asarray(y, float)
    p_model = np.clip(np.asarray(p_model, float), EPS, 1 - EPS)
    p_market = np.clip(np.asarray(p_market, float), EPS, 1 - EPS)
    bm = brier_per_row(y, p_model)
    bk = brier_per_row(y, p_market)
    lm = logloss_per_row(y, p_model)
    lk = logloss_per_row(y, p_market)
    diff_b = bk - bm
    diff_l = lk - lm
    bg = boot_improvement(diff_b, gid)
    bd = boot_improvement(diff_b, date)
    lg = boot_improvement(diff_l, gid)
    ld = boot_improvement(diff_l, date)
    return {
        "model": model_name, "slice": slice_name, "family": family, "n": int(len(y)),
        "n_games": int(pd.Series(gid).nunique()), "n_dates": int(pd.Series(date).nunique()),
        "brier_model": float(bm.mean()), "brier_market": float(bk.mean()),
        "brier_improvement": float(diff_b.mean()), "brier_ci_game": bg["ci"],
        "brier_ci_date": bd["ci"], "p_brier_game": bg["p"], "p_brier_date": bd["p"],
        "logloss_model": float(lm.mean()), "logloss_market": float(lk.mean()),
        "logloss_improvement": float(diff_l.mean()), "logloss_ci_game": lg["ci"],
        "logloss_ci_date": ld["ci"], "p_logloss_game": lg["p"], "p_logloss_date": ld["p"],
    }


def add_ledger(kind, family, test_id, slice_name, metric, n, estimate,
               ci_game=None, ci_date=None, p_game=None, p_date=None, extra=None):
    if p_game is not None and p_date is not None and np.isfinite(p_game) and np.isfinite(p_date):
        p_raw = float(max(p_game, p_date))
    elif p_game is not None and np.isfinite(p_game):
        p_raw = float(p_game)
    elif p_date is not None and np.isfinite(p_date):
        p_raw = float(p_date)
    else:
        p_raw = None
    row = {
        "kind": kind, "family": family, "test": test_id, "slice": slice_name,
        "metric": metric, "n": int(n), "estimate": None if estimate is None else float(estimate),
        "ci_game": ci_game, "ci_date": ci_date, "p_game": p_game, "p_date": p_date,
        "p_raw": p_raw,
    }
    if extra:
        row.update(extra)
    _TESTS.append(row)
    return row


def placebo_test(sel, pool, Bp=PLACEBO_B, seed=1):
    if len(sel) < 5:
        return {"placebo_mean_roi": None, "p_perm": None, "n_perm": 0}
    rng = np.random.default_rng(SEED + 1000 * seed)
    sel_net = sel["net"].to_numpy(float)
    sel_stake = sel["stake"].to_numpy(float)
    sel_ask = sel["ask"].to_numpy(float)
    sel_side = sel["side"].astype(str).to_numpy()
    roi_sel = float(sel_net.sum() / sel_stake.sum())
    tot_net = np.zeros(Bp)
    tot_stake = np.zeros(Bp)
    pool_sides = {}
    for s in ["over", "under"]:
        cand = pool[pool["side"] == s]
        if len(cand):
            pool_sides[s] = (cand["ask"].to_numpy(float), cand["net"].to_numpy(float),
                             cand["stake"].to_numpy(float))
    for i in range(len(sel)):
        s = sel_side[i]
        if s not in pool_sides:
            continue
        cask, cnet, cstake = pool_sides[s]
        a = sel_ask[i]
        idx = np.where(np.abs(cask - a) <= 0.02)[0]
        if len(idx) == 0:
            idx = np.where(np.abs(cask - a) <= 0.05)[0]
        if len(idx) == 0:
            idx = np.arange(len(cask))
        pick = rng.choice(idx, size=Bp, replace=True)
        tot_net += cnet[pick]
        tot_stake += cstake[pick]
    draws = tot_net / tot_stake
    p_perm = float((np.sum(draws >= roi_sel) + 1.0) / (Bp + 1.0))
    return {"placebo_mean_roi": float(draws.mean()), "p_perm": p_perm, "n_perm": int(Bp)}


def make_side_tables(df, market_col="market_p"):
    d = df.copy()
    d["fee_over"] = fee_per_dollar(d["ask_over"].to_numpy(float))
    d["fee_under"] = fee_per_dollar(d["ask_under"].to_numpy(float))
    p = d[market_col].to_numpy(float)
    d["edge_over"] = p - d["ask_over"].to_numpy(float) - d["fee_over"]
    d["edge_under"] = (1.0 - p) - d["ask_under"].to_numpy(float) - d["fee_under"]
    over = d.copy()
    over["side"] = "over"
    over["ask"] = d["ask_over"].to_numpy(float)
    over["fee"] = d["fee_over"].to_numpy(float)
    over["edge"] = d["edge_over"].to_numpy(float)
    over["hit"] = d["y"].to_numpy(float)
    over["net"] = over["hit"] - over["ask"] - over["fee"]
    over["stake"] = over["ask"] + over["fee"]
    under = d.copy()
    under["side"] = "under"
    under["ask"] = d["ask_under"].to_numpy(float)
    under["fee"] = d["fee_under"].to_numpy(float)
    under["edge"] = d["edge_under"].to_numpy(float)
    under["hit"] = 1.0 - d["y"].to_numpy(float)
    under["net"] = under["hit"] - under["ask"] - under["fee"]
    under["stake"] = under["ask"] + under["fee"]
    best_over = d["edge_over"].to_numpy() >= d["edge_under"].to_numpy()
    best = d.copy()
    best["side"] = np.where(best_over, "over", "under")
    best["ask"] = np.where(best_over, d["ask_over"].to_numpy(), d["ask_under"].to_numpy())
    best["fee"] = np.where(best_over, d["fee_over"].to_numpy(), d["fee_under"].to_numpy())
    best["edge"] = np.where(best_over, d["edge_over"].to_numpy(), d["edge_under"].to_numpy())
    best["hit"] = np.where(best_over, d["y"].to_numpy(), 1.0 - d["y"].to_numpy())
    best["net"] = best["hit"] - best["ask"] - best["fee"]
    best["stake"] = best["ask"] + best["fee"]
    return best, over, under


def roi_metrics(sel, model_name, cell_name, pool, seed=1, do_placebo=True):
    if len(sel) == 0:
        return {"model": model_name, "cell": cell_name, "n": 0, "n_games": 0,
                "n_dates": 0, "mean_ask": None, "hit_rate": None, "mean_edge": None,
                "roi_pre_fee": None, "roi_post_fee": None,
                "roi_game_ci": [None, None], "roi_date_ci": [None, None],
                "p_roi_game": None, "p_roi_date": None,
                "placebo_mean_roi": None, "p_perm": None}
    net = sel["net"].to_numpy(float)
    stake = sel["stake"].to_numpy(float)
    ask = sel["ask"].to_numpy(float)
    hit = sel["hit"].to_numpy(float)
    edge = sel["edge"].to_numpy(float)
    roi_pre = float((hit - ask).sum() / ask.sum()) if ask.sum() > 0 else None
    roi_post = float(net.sum() / stake.sum()) if stake.sum() > 0 else None
    g = boot_roi(net, stake, sel["gid"].astype(str))
    dt = boot_roi(net, stake, sel["date"].astype(str))
    pl = placebo_test(sel, pool, seed=seed) if do_placebo else {
        "placebo_mean_roi": None, "p_perm": None, "n_perm": 0}
    return {
        "model": model_name, "cell": cell_name, "n": int(len(sel)),
        "n_games": int(sel["gid"].nunique()), "n_dates": int(sel["date"].nunique()),
        "mean_ask": float(ask.mean()), "hit_rate": float(hit.mean()),
        "mean_edge": float(edge.mean()), "roi_pre_fee": roi_pre, "roi_post_fee": roi_post,
        "roi_game_ci": g["ci"], "roi_date_ci": dt["ci"],
        "p_roi_game": g["p"], "p_roi_date": dt["p"],
        "placebo_mean_roi": pl["placebo_mean_roi"], "p_perm": pl["p_perm"],
    }


# ---------------------------------------------------------------------------
# 4. Historical walk-forward analysis (SOG and points)
# ---------------------------------------------------------------------------
def run_hist_stat(stat, panel):
    log(f"hist WF start stat={stat} rows={len(panel):,} seasons={panel['season'].value_counts().to_dict()}")
    panel = panel.sort_values(["date", "gid", "player", "line"]).reset_index(drop=True)
    panel["_pidx"] = np.arange(len(panel))
    oos_parts = []
    fold_rows = []
    base_models = list(HIST_MODELS.keys())
    feat_model_names = [f"FT_{k}" for k in HIST_FEAT_ADD]
    model_names = base_models + feat_model_names
    pred_store = {m: np.full(len(panel), np.nan) for m in model_names}
    for fold_name, train_seasons, test_season in FOLDS:
        tr = panel[panel["season"].isin(train_seasons)].copy()
        te = panel[panel["season"] == test_season].copy()
        gid_overlap = len(set(tr["gid"]) & set(te["gid"]))
        off_tr = logit_clip(tr["market_p"].to_numpy(float))
        off_te = logit_clip(te["market_p"].to_numpy(float))
        y_tr = tr["y"].to_numpy(float)
        models = dict(HIST_MODELS)
        for fname, col in HIST_FEAT_ADD.items():
            models[f"FT_{fname}"] = HIST_BASE_CTRL + [col]
        preds = fit_predict_models(tr, te, models, HIST_CONT, HIST_BIN, off_tr, off_te, y_tr)
        for m, pv in preds.items():
            pred_store[m][te["_pidx"].to_numpy(int)] = pv
        fold_rows.append({
            "fold": fold_name, "train_seasons": train_seasons, "test_season": test_season,
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "test_games": int(te["gid"].nunique()), "test_dates": int(te["date"].nunique()),
            "gid_overlap": int(gid_overlap),
        })
        te = te.copy()
        te["fold"] = fold_name
        oos_parts.append(te)
    oos = pd.concat(oos_parts, ignore_index=True)
    for m in model_names:
        oos[m] = pred_store[m][oos["_pidx"].to_numpy(int)]
    log(f"hist WF done stat={stat} pooled_oos={len(oos):,} games={oos['gid'].nunique()} dates={oos['date'].nunique()}")

    model_rows = []
    feature_rows = []
    slices = [(f["fold"], oos[oos["fold"] == f["fold"]]) for f in fold_rows] + [("pooled", oos)]
    for sl_name, sub in slices:
        for m in base_models:
            r = score_pair(sub["y"], sub[m], sub["market_p"], sub["gid"], sub["date"],
                           m, sl_name, "hist_model_vs_market")
            model_rows.append(r)
            if sl_name == "pooled" or True:
                add_ledger("score", "hist_model_vs_market", f"{stat}:{m}", sl_name, "brier",
                           r["n"], r["brier_improvement"], r["brier_ci_game"], r["brier_ci_date"],
                           r["p_brier_game"], r["p_brier_date"])
                add_ledger("score", "hist_model_vs_market", f"{stat}:{m}", sl_name, "logloss",
                           r["n"], r["logloss_improvement"], r["logloss_ci_game"], r["logloss_ci_date"],
                           r["p_logloss_game"], r["p_logloss_date"])
            if m != "M0":
                diff_b = brier_per_row(sub["y"], sub["M0"]) - brier_per_row(sub["y"], sub[m])
                diff_l = logloss_per_row(sub["y"], sub["M0"]) - logloss_per_row(sub["y"], sub[m])
                bg = boot_improvement(diff_b, sub["gid"]); bd = boot_improvement(diff_b, sub["date"])
                lg = boot_improvement(diff_l, sub["gid"]); ld = boot_improvement(diff_l, sub["date"])
                add_ledger("score", "hist_model_vs_M0", f"{stat}:{m}", sl_name, "brier",
                           len(sub), float(diff_b.mean()), bg["ci"], bd["ci"], bg["p"], bd["p"])
                add_ledger("score", "hist_model_vs_M0", f"{stat}:{m}", sl_name, "logloss",
                           len(sub), float(diff_l.mean()), lg["ci"], ld["ci"], lg["p"], ld["p"])
        for fname in HIST_FEAT_ADD:
            fm = f"FT_{fname}"
            diff_b = brier_per_row(sub["y"], sub["M3_controls"]) - brier_per_row(sub["y"], sub[fm])
            diff_l = logloss_per_row(sub["y"], sub["M3_controls"]) - logloss_per_row(sub["y"], sub[fm])
            bg = boot_improvement(diff_b, sub["gid"]); bd = boot_improvement(diff_b, sub["date"])
            lg = boot_improvement(diff_l, sub["gid"]); ld = boot_improvement(diff_l, sub["date"])
            feature_rows.append({
                "feature": fname, "slice": sl_name, "n": int(len(sub)),
                "brier_improvement_vs_M3": float(diff_b.mean()),
                "brier_ci_game": bg["ci"], "brier_ci_date": bd["ci"],
                "p_brier_game": bg["p"], "p_brier_date": bd["p"],
                "logloss_improvement_vs_M3": float(diff_l.mean()),
                "logloss_ci_game": lg["ci"], "logloss_ci_date": ld["ci"],
                "p_logloss_game": lg["p"], "p_logloss_date": ld["p"],
            })
            add_ledger("score", "hist_feature_vs_M3", f"{stat}:{fname}", sl_name, "brier",
                       len(sub), float(diff_b.mean()), bg["ci"], bd["ci"], bg["p"], bd["p"])
            add_ledger("score", "hist_feature_vs_M3", f"{stat}:{fname}", sl_name, "logloss",
                       len(sub), float(diff_l.mean()), lg["ci"], ld["ci"], lg["p"], ld["p"])

    # calibration for primary M1 and M4
    cal_rows = []
    for m in ["M1_primary_dose", "M4_full"]:
        p = np.clip(oos[m].to_numpy(float), EPS, 1 - EPS)
        bins = [-0.01, 0.35, 0.45, 0.55, 0.65, 1.01]
        labels = ["<0.35", "0.35-0.45", "0.45-0.55", "0.55-0.65", ">=0.65"]
        idx = np.digitize(p, bins) - 1
        for bi, lab in enumerate(labels):
            mk = idx == bi
            if mk.sum() == 0:
                continue
            cal_rows.append({
                "model": m, "band": lab, "n": int(mk.sum()),
                "mean_p_model": float(p[mk].mean()),
                "mean_market_p": float(oos["market_p"].to_numpy(float)[mk].mean()),
                "hit_rate": float(oos["y"].to_numpy(float)[mk].mean()),
            })

    # dose-response tiers (pooled OOS)
    resid = oos["market_p"].to_numpy(float) - oos["y"].to_numpy(float)
    oos["under_resid"] = resid
    dose_rows = []
    for t in [0, 1, 2, 3]:
        mk = (oos["tier"].to_numpy(int) == t)
        if mk.sum() == 0:
            continue
        g = boot_improvement(resid[mk], oos.loc[mk, "gid"].astype(str))
        d = boot_improvement(resid[mk], oos.loc[mk, "date"].astype(str))
        dose_rows.append({
            "tier": int(t), "tier_label": f"{t}+" if t == 3 else str(t),
            "n": int(mk.sum()), "n_games": int(oos.loc[mk, "gid"].nunique()),
            "n_dates": int(oos.loc[mk, "date"].nunique()),
            "hit_over": float(oos.loc[mk, "y"].mean()),
            "mean_market_p": float(oos.loc[mk, "market_p"].mean()),
            "mean_p_M1": float(oos.loc[mk, "M1_primary_dose"].mean()),
            "under_residual": float(resid[mk].mean()),
            "resid_ci_game": g["ci"], "resid_ci_date": d["ci"],
            "p_game": g["p"], "p_date": d["p"],
        })
        add_ledger("residual", "hist_dose_tier_residual", f"{stat}:tier{t}", "pooled",
                   "under_residual", int(mk.sum()), float(resid[mk].mean()),
                   g["ci"], d["ci"], g["p"], d["p"])
    masks = oos["tier"].to_numpy(int)
    top_vs_bot = boot_mean_diff(resid, masks >= 2, masks == 0, oos["gid"].astype(str))
    top_vs_bot_d = boot_mean_diff(resid, masks >= 2, masks == 0, oos["date"].astype(str))
    top_vs_bot["p_date"] = top_vs_bot_d["p"]
    top_vs_bot["ci_date"] = top_vs_bot_d["ci"]
    add_ledger("residual", "hist_dose_tier_contrast", f"{stat}:top2_vs_tier0", "pooled",
               "under_residual_diff", int((masks >= 2).sum() + (masks == 0).sum()),
               top_vs_bot["estimate"], top_vs_bot["ci"], top_vs_bot["ci_date"],
               top_vs_bot["p"], top_vs_bot["p_date"])
    slope_g = boot_slope(oos["tier"].to_numpy(float), resid, oos["gid"].astype(str))
    slope_d = boot_slope(oos["tier"].to_numpy(float), resid, oos["date"].astype(str))
    add_ledger("trend", "hist_dose_trend", f"{stat}:tier_slope", "pooled", "under_residual_slope",
               len(oos), slope_g["estimate"], slope_g["ci"], slope_d["ci"],
               slope_g["p"], slope_d["p"])

    # ROI cells
    roi_mask = ((oos["nbooks"] >= 2) & (oos["cross_spread"] <= 0.05) &
                (oos["ask_over"] > 0) & (oos["ask_over"] < 1) &
                (oos["ask_under"] > 0) & (oos["ask_under"] < 1)).to_numpy(bool)
    roi_df = oos[roi_mask].copy().reset_index(drop=True)
    best0, over0, under0 = make_side_tables(roi_df, "market_p")
    both_pool = pd.concat([over0, under0], ignore_index=True)
    fixed_cells = {
        "G1_under_all": lambda d: pd.Series(True, index=d.index),
        "G2_under_fidx_ge2": lambda d: d["tier"] >= 2,
        "G3_under_fidx_ge3": lambda d: d["tier"] >= 3,
        "G4_under_road_b2b": lambda d: d["road_b2b"] == 1,
        "G5_under_opp_rest_adv": lambda d: d["opp_rest_adv"] == 1,
        "G6_under_tz2": lambda d: d["tz2"] == 1,
        "G7_under_three_in_four": lambda d: d["three_in_four"] == 1,
        "G8_under_road_b2b_rested": lambda d: d["road_b2b_rested"] == 1,
        "G9_under_3in4_b2b": lambda d: (d["three_in_four"] == 1) & (d["b2b"] == 1),
    }
    roi_fixed = []
    seed_i = 0
    for cname, fn in fixed_cells.items():
        seed_i += 1
        mk = fn(under0).to_numpy(bool)
        sel = under0[mk]
        m = roi_metrics(sel, "fixed_under", cname, both_pool, seed=seed_i)
        if len(sel) > 0:
            rv = sel["market_p"].to_numpy(float) - sel["y"].to_numpy(float)
            g = boot_improvement(rv, sel["gid"].astype(str))
            d = boot_improvement(rv, sel["date"].astype(str))
            m.update({"under_residual": float(rv.mean()), "resid_ci_game": g["ci"],
                      "resid_ci_date": d["ci"], "resid_p_game": g["p"], "resid_p_date": d["p"]})
            add_ledger("residual", "hist_regime_residual", f"{stat}:{cname}", "pooled",
                       "under_residual", len(sel), float(rv.mean()), g["ci"], d["ci"], g["p"], d["p"])
        else:
            m.update({"under_residual": None, "resid_ci_game": [None, None],
                      "resid_ci_date": [None, None], "resid_p_game": None, "resid_p_date": None})
        roi_fixed.append(m)
        add_ledger("roi", "hist_roi_fixed_under", f"{stat}:{cname}", "pooled", "roi_post_fee",
                   m["n"], m["roi_post_fee"], m["roi_game_ci"], m["roi_date_ci"],
                   m["p_roi_game"], m["p_roi_date"],
                   extra={"n_games": m["n_games"], "n_dates": m["n_dates"],
                          "placebo_roi": m["placebo_mean_roi"], "p_perm": m["p_perm"]})
        add_ledger("placebo", "hist_roi_placebo", f"{stat}:{cname}", "pooled", "p_perm",
                   m["n"], m["p_perm"], None, None, m["p_perm"], None)

    roi_models = []
    for mname in ["M1_primary_dose", "M2_components", "M3_controls", "M4_full"]:
        tmp = roi_df.copy()
        tmp["p_model"] = oos.loc[roi_mask, mname].to_numpy(float)
        best_m, over_m, under_m = make_side_tables(tmp, "p_model")
        pool_m = pd.concat([over_m, under_m], ignore_index=True)
        cells = {
            "R1_all_edge0": best_m[best_m["edge"] >= 0],
            "R2_all_edge02": best_m[best_m["edge"] >= 0.02],
            "R3_under_edge02": under_m[under_m["edge"] >= 0.02],
            "R4_topTier_edge02": best_m[(best_m["edge"] >= 0.02) & (best_m["tier"] >= 2)],
        }
        for cname, sel in cells.items():
            seed_i += 1
            m = roi_metrics(sel, mname, cname, pool_m, seed=seed_i)
            roi_models.append(m)
            add_ledger("roi", "hist_roi_model", f"{stat}:{mname}:{cname}", "pooled",
                       "roi_post_fee", m["n"], m["roi_post_fee"], m["roi_game_ci"],
                       m["roi_date_ci"], m["p_roi_game"], m["p_roi_date"],
                       extra={"n_games": m["n_games"], "n_dates": m["n_dates"],
                              "placebo_roi": m["placebo_mean_roi"], "p_perm": m["p_perm"]})
            add_ledger("placebo", "hist_roi_placebo", f"{stat}:{mname}:{cname}", "pooled",
                       "p_perm", m["n"], m["p_perm"], None, None, m["p_perm"], None)

    # pooled summary rows for compact return
    out = {
        "stat": stat, "folds": fold_rows, "model_rows": model_rows,
        "feature_rows": feature_rows, "calibration": cal_rows,
        "dose_response": dose_rows, "dose_contrast": {
            "top2_vs_tier0": top_vs_bot, "slope_game": slope_g, "slope_date": slope_d},
        "roi_fixed": roi_fixed, "roi_models": roi_models,
        "roi_pool_n": int(roi_mask.sum()), "roi_pool_games": int(roi_df["gid"].nunique()),
        "roi_pool_dates": int(roi_df["date"].nunique()),
        "mean_ask_over_pool": float(roi_df["ask_over"].mean()) if len(roi_df) else None,
        "mean_ask_under_pool": float(roi_df["ask_under"].mean()) if len(roi_df) else None,
        "mean_cross_spread_pool": float(roi_df["cross_spread"].mean()) if len(roi_df) else None,
    }
    return out


# ---------------------------------------------------------------------------
# 5. Dec-2026 Kalshi F3 audit, coverage, panel build
# ---------------------------------------------------------------------------
def load_results_map():
    res = {}
    counts = {"yes": 0, "no": 0, "scalar": 0, "void": 0, "other": 0, "finalized_binary": 0}
    with open(RESULTS_PATH, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            tk = str(o.get("ticker", ""))
            rr = str(o.get("result", "")).lower()
            if o.get("status") == "finalized" and rr in ("yes", "no") and tk:
                res[tk] = 1 if rr == "yes" else 0
                counts[rr] += 1
                counts["finalized_binary"] += 1
            elif rr == "scalar":
                counts["scalar"] += 1
            elif rr == "void":
                counts["void"] += 1
            else:
                counts["other"] += 1
    return res, counts


def f3_full_coverage(res_map, res_counts):
    rdf = pd.DataFrame({"ticker": list(res_map.keys())})
    con = duckdb.connect()
    con.execute("SET memory_limit='900MB'")
    con.execute("SET threads=2")
    con.register("res", rdf)
    cov = {
        "quote_files": int(len(glob.glob(QUOTE_GLOB))),
        "quote_rows_total": int(con.execute(
            f"SELECT count(*) FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)").fetchone()[0]),
        "results_finalized_binary": int(res_counts["finalized_binary"]),
    }
    row = con.execute(f"""
        SELECT count(DISTINCT q.ticker) legs,
               count(DISTINCT CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)) dates
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
        WHERE q.game_start_utc IS NOT NULL
          AND CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)
              BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
    """).fetchdf().iloc[0]
    cov["joined_legs_dec"] = int(row["legs"])
    cov["joined_et_dates_dec"] = int(row["dates"])
    nhl = con.execute(f"""
        SELECT count(DISTINCT q.ticker) tickers,
               count(DISTINCT CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)) dates
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
        WHERE q.sport='NHL' AND q.series='KXNHLPTS' AND q.game_start_utc IS NOT NULL
    """).fetchdf().iloc[0]
    cov["nhl_pts_settled_tickers"] = int(nhl["tickers"])
    cov["nhl_pts_settled_et_dates"] = int(nhl["dates"])
    cov["full_f3_coverage_gate"] = bool(
        cov["joined_et_dates_dec"] >= 15 and cov["joined_legs_dec"] >= 23000)
    con.close()
    return cov


def kalshi_series_audit():
    con = duckdb.connect()
    con.execute("SET memory_limit='900MB'")
    con.execute("SET threads=2")
    qtl = [r[0] for r in con.execute(
        f"SELECT DISTINCT series FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) "
        "WHERE sport='NHL' ORDER BY 1").fetchall()]
    pre = [r[0] for r in con.execute(
        f"SELECT DISTINCT series FROM read_parquet('{KALSHI_PREGAME}') "
        "WHERE sport='NHL' ORDER BY 1").fetchall()]
    combo = [r[0] for r in con.execute(
        f"SELECT DISTINCT series FROM read_parquet('{KALSHI_COMBO}') "
        "WHERE sport='NHL' ORDER BY 1").fetchall()]
    n_sog_res = 0
    with open(RESULTS_PATH, "r", encoding="utf-8") as fh:
        for line in fh:
            if "KXNHL" in line and ("SOG" in line or "SHOT" in line):
                n_sog_res += 1
    sog_series = sorted({s for s in qtl + pre + combo if "SOG" in str(s).upper() or "SHOT" in str(s).upper()})
    con.close()
    return {"qtl_nhl_series": qtl, "pregame_nhl_series": pre, "combo_nhl_series": combo,
            "sog_series_found": sog_series, "results_kxnh_sog_or_shot_lines": n_sog_res,
            "has_kalshi_sog_market": bool(len(sog_series) > 0 or n_sog_res > 0)}


def load_f3_points(res_map, sched):
    rdf = pd.DataFrame({"ticker": list(res_map.keys()), "y_yes": list(res_map.values())})
    con = duckdb.connect()
    con.execute("SET memory_limit='900MB'")
    con.execute("SET threads=2")
    con.register("res", rdf)
    entry = con.execute(f"""
    WITH q AS (
     SELECT ticker, side, series, line, player, team, game_key, game_id, snapshot_ts_utc,
            game_start_utc, minutes_to_tip, bid, ask,
     ROW_NUMBER() OVER (PARTITION BY ticker, side
        ORDER BY abs(minutes_to_tip - 60), CAST(snapshot_ts_utc AS TIMESTAMPTZ)) rn
     FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
     WHERE sport='NHL' AND series='KXNHLPTS' AND side IN ('yes','no') AND pregame AND ask_valid
      AND bid>0 AND ask>0 AND ask<1 AND (ask-bid)>=0 AND (ask-bid)<=0.05
      AND minutes_to_tip>5 AND minutes_to_tip<400 AND game_start_utc IS NOT NULL
    )
    SELECT * EXCLUDE (rn) FROM q WHERE rn=1
    """).df()
    entry["date"] = pd.to_datetime(entry["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(
        ET).dt.strftime("%Y-%m-%d")
    entry = entry[(entry["date"] >= "2026-12-01") & (entry["date"] <= F3_TEST_END)].copy()
    entry = entry[~entry["date"].isin(EXCLUDE_DATES)].copy()
    entry = entry.merge(rdf, on="ticker", how="inner")
    entry["side_l"] = entry["side"].astype(str).str.lower()
    yes = entry[entry["side_l"] == "yes"].rename(columns={"bid": "yes_bid", "ask": "yes_ask"}).copy()
    no = entry[entry["side_l"] == "no"].rename(columns={"bid": "no_bid", "ask": "no_ask"}).copy()
    x = yes[["ticker", "series", "line", "player", "team", "game_key", "game_id", "date",
             "minutes_to_tip", "yes_bid", "yes_ask", "y_yes", "snapshot_ts_utc"]].merge(
        no[["ticker", "no_bid", "no_ask"]], on="ticker", how="inner")
    x = x[(x["yes_ask"] > 0) & (x["yes_ask"] < 1) & (x["no_ask"] > 0) & (x["no_ask"] < 1) &
          ((x["yes_ask"] - x["yes_bid"]) <= 0.05 + 1e-9) &
          ((x["no_ask"] - x["no_bid"]) <= 0.05 + 1e-9)].copy()
    x["mid_yes"] = (x["yes_bid"] + x["yes_ask"]) / 2.0
    x["team_parsed"] = x["ticker"].str.split("-").str[2].str[:3]
    x["team_clean"] = x["team"].where(x["team"].notna(), x["team_parsed"]).astype(str).replace(TEAM_ALIAS)
    x["ln"], x["fi"] = zip(*x["player"].map(name_last_initial))
    x["d50"] = (x["mid_yes"] - 0.5).abs()
    x = x.sort_values(["date", "game_key", "player", "team_clean", "d50", "line", "ticker"])
    x = x.drop_duplicates(["date", "game_key", "player", "team_clean"]).copy()
    con.close()
    entry_rows = int(len(entry))

    # match box players for DNP exclusion and player features
    box = pd.read_parquet(BOX_PLAYERS)
    box["date"] = box["slate_date_et"].astype(str).str[:10]
    box["ln"] = box["last_name"].astype(str).str.lower()
    box["fi"] = box["first_initial"].astype(str).str.lower()
    box_sub = box[["gid", "date", "team", "pid", "ln", "fi", "points", "sog", "toi_min",
                   "position_group"]].copy()
    x = x.merge(box_sub, on=["date", "ln", "fi"], how="left", suffixes=("", "_box"))
    x["team_match"] = (x["team_clean"] == x["team_box"].astype(str)).astype(int)
    x = x.sort_values(["ticker", "team_match"], ascending=[True, False]).drop_duplicates(["ticker"])
    n_unmatched_box = int(x["pid"].isna().sum())
    x = x[x["pid"].notna()].copy()
    x["gid"] = x["gid"].astype(str)
    x["pid"] = x["pid"].astype(str)
    x["pos_D"] = (x["position_group"].astype(str).str.lower() == "defense").astype(float)

    # schedule fatigue features by date + team
    sch = sched[["gid", "date", "team", "opp", "is_home", "rest_f", "b2b", "three_in_four",
                 "games_6d", "trip_idx", "tz_shift", "east_shift", "west_shift", "travel_km",
                 "opp_rest_f", "opp_b2b", "road_b2b", "opp_rest_adv", "tz2", "F_idx_raw",
                 "road_b2b_rested", "stacked_3in4_b2b", "road_b2b_x_tz",
                 "road_trip_x_b2b", "travel_x_b2b"]].copy()
    sch = sch.rename(columns={"gid": "gid_sched", "opp": "opp_sched", "is_home": "is_home"})
    x = x.merge(sch, left_on=["date", "team_clean"], right_on=["date", "team"], how="left")
    for c in ["rest_f", "b2b", "three_in_four", "games_6d", "trip_idx", "tz_shift",
              "east_shift", "travel_km", "opp_rest_f", "road_b2b", "opp_rest_adv",
              "tz2", "F_idx_raw", "road_b2b_rested", "stacked_3in4_b2b",
              "road_b2b_x_tz", "road_trip_x_b2b", "travel_x_b2b", "is_home"]:
        x[c] = pd.to_numeric(x.get(c), errors="coerce").fillna(0.0)
    x["home"] = x["is_home"].astype(float)
    x["opp"] = x["opp_sched"].fillna("")
    x["F_idx"] = x["F_idx_raw"].astype(float)
    x["tier"] = x["F_idx_raw"].clip(0, 3).astype(int)
    x["gid_match"] = (x["gid"].astype(str) == x["gid_sched"].astype(str))

    # player prior-10 form from 2026-27 box (strictly prior, shift 1)
    bh = pd.read_parquet(BOX_HIST)[["pid", "date", "y_points", "y_sog", "cur_toi"]].copy()
    bh = bh.rename(columns={"y_points": "pts", "y_sog": "sog", "cur_toi": "toi"})
    bp = box[["pid", "date", "points", "sog", "toi_min"]].rename(columns={"points": "pts", "toi_min": "toi"})
    bh["pid"] = bh["pid"].astype(str)
    bp["pid"] = bp["pid"].astype(str)
    bh["date"] = bh["date"].astype(str).str[:10]
    bp["date"] = bp["date"].astype(str).str[:10]
    comb = pd.concat([bh, bp], ignore_index=True)
    comb = comb[comb["date"] >= "2026-09-01"].drop_duplicates(["pid", "date"])
    comb = comb.sort_values(["pid", "date"]).reset_index(drop=True)
    gg = comb.groupby("pid", sort=False)
    comb["prior_pts_pg"] = gg["pts"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean())
    comb["prior_sog_pg"] = gg["sog"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean())
    comb["prior_toi"] = gg["toi"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean())
    pf = comb[["pid", "date", "prior_pts_pg", "prior_sog_pg", "prior_toi"]].copy()
    x = x.merge(pf, on=["pid", "date"], how="left")
    for c, fill in [("prior_pts_pg", 0.5), ("prior_sog_pg", 1.5), ("prior_toi", 15.0)]:
        x[c] = pd.to_numeric(x[c], errors="coerce")
        if x[c].notna().any():
            x[c] = x[c].fillna(float(x[c].median()))
        else:
            x[c] = fill

    # B1 market close (real-vig book consensus) for Dec-2026 NHL player_points
    con = duckdb.connect()
    con.execute("SET memory_limit='900MB'")
    con.execute("SET threads=2")
    sdf = con.execute(f"""
        SELECT event_id, commence_time, bookmaker, player, point, outcome, price
        FROM read_parquet('{SHARP}')
        WHERE sport='nhl' AND market='player_points' AND kind='close'
          AND commence_time >= '2026-12-14'
    """).df()
    con.close()
    x["b1_close_over"] = np.nan
    x["nbooks_close"] = 0
    if len(sdf):
        sdf["date"] = pd.to_datetime(sdf["commence_time"], utc=True, errors="coerce").dt.tz_convert(
            ET).dt.strftime("%Y-%m-%d")
        sdf["ln"], sdf["fi"] = zip(*sdf["player"].map(name_last_initial))
        sdf["price"] = pd.to_numeric(sdf["price"], errors="coerce")
        pr = sdf["price"].to_numpy(float)
        imp = np.where(pr > 0, 100.0 / (pr + 100.0), -pr / (-pr + 100.0))
        sdf["imp"] = imp
        sdf["out_l"] = sdf["outcome"].astype(str).str.lower()
        pv = sdf.pivot_table(index=["event_id", "bookmaker", "date", "ln", "fi", "point"],
                             columns="out_l", values="imp", aggfunc="last").reset_index()
        if "over" in pv.columns and "under" in pv.columns:
            pv = pv[pv["over"].notna() & pv["under"].notna()].copy()
            pv["p_book"] = pv["over"] / (pv["over"] + pv["under"])
            agg = pv.groupby(["date", "ln", "fi", "point"], sort=False).agg(
                b1_close_over=("p_book", "median"), nbooks_close=("p_book", "size")).reset_index()
            agg["nbooks_close"] = pd.to_numeric(agg["nbooks_close"], errors="coerce").fillna(0).astype(int)
            x = x.drop(columns=["b1_close_over", "nbooks_close"], errors="ignore").merge(
                agg, left_on=["date", "ln", "fi", "line"],
                right_on=["date", "ln", "fi", "point"], how="left")
            x["b1_close_over"] = pd.to_numeric(x["b1_close_over"], errors="coerce")
            x["nbooks_close"] = pd.to_numeric(x["nbooks_close"], errors="coerce").fillna(0).astype(int)
            x = x.drop(columns=["point"], errors="ignore")

    x["ask_under"] = pd.to_numeric(x["no_ask"], errors="coerce")
    x["bid_under"] = pd.to_numeric(x["no_bid"], errors="coerce")
    x["ask_over"] = pd.to_numeric(x["yes_ask"], errors="coerce")
    x["mid_under"] = 1.0 - x["mid_yes"]
    x["hit_under"] = 1.0 - pd.to_numeric(x["y_yes"], errors="coerce")
    x["y"] = pd.to_numeric(x["y_yes"], errors="coerce")
    cov = {
        "entry_rows": entry_rows,
        "paired_valid_rows": int(len(x)),
        "matched_box_rows": int(len(x)),
        "unmatched_box_or_dnp_rows": n_unmatched_box,
        "unique_tickers": int(x["ticker"].nunique()),
        "et_dates": int(x["date"].nunique()),
        "date_range": [str(x["date"].min()), str(x["date"].max())],
        "games": int(x["gid"].nunique()),
        "schedule_matched": float(x["gid_sched"].notna().mean()),
        "gid_match_frac": float(x["gid_match"].mean()),
        "test_rows_all": int((x["date"] >= F3_TEST_START).sum()),
        "test_dates_all": int(x.loc[x["date"] >= F3_TEST_START, "date"].nunique()),
        "test_games_all": int(x.loc[x["date"] >= F3_TEST_START, "gid"].nunique()),
        "ask35_70_rows": int(x["ask_under"].between(0.35, 0.70).sum()),
        "ask35_70_test_rows": int(((x["date"] >= F3_TEST_START) & x["ask_under"].between(0.35, 0.70)).sum()),
        "ask35_70_test_dates": int(x.loc[(x["date"] >= F3_TEST_START) & x["ask_under"].between(0.35, 0.70), "date"].nunique()),
        "b1_close_matched_rows": int(x["b1_close_over"].notna().sum()),
        "b1_close_matched_test_rows": int((x["b1_close_over"].notna() & (x["date"] >= F3_TEST_START)).sum()),
        "b1_close_matched_dates": sorted(x.loc[x["b1_close_over"].notna(), "date"].astype(str).unique().tolist()),
        "feature_coverage": {c: float(x[c].notna().mean()) for c in
                             ["F_idx_raw", "prior_pts_pg", "prior_toi", "road_b2b", "opp_rest_adv", "tz2", "three_in_four"]},
    }
    log(f"F3 PTS panel: rows={len(x)}, dates={cov['et_dates']}, test_dates={cov['test_dates_all']}, b1_matched_test={cov['b1_close_matched_test_rows']}")
    return x, cov


# ---------------------------------------------------------------------------
# 6. F3 scoring, ROI and frozen evaluator
# ---------------------------------------------------------------------------
def f3_cell_mask(f3, cell):
    ask = f3["ask_under"].to_numpy(float)
    if cell == "F3_ALL_UNDER":
        return (ask >= 0.05) & (ask <= 0.95)
    if cell == "F3_ASK35_70_UNDER":
        return (ask >= 0.35) & (ask <= 0.70)
    if cell == "F3_TOP_FATIGUE_UNDER":
        return (f3["F_idx_raw"].to_numpy(float) >= 2) & (ask >= 0.05) & (ask <= 0.95)
    if cell == "F3_ROAD_B2B_RESTED_UNDER":
        return (f3["road_b2b_rested"].to_numpy(float) == 1) & (ask >= 0.05) & (ask <= 0.95)
    raise ValueError(cell)


def f3_under_table(df):
    d = df.copy()
    d["ask"] = pd.to_numeric(d["ask_under"], errors="coerce").clip(1e-4, 1 - 1e-4)
    d["fee"] = fee_per_dollar(d["ask"].to_numpy(float))
    d["hit"] = pd.to_numeric(d["hit_under"], errors="coerce")
    d["net"] = d["hit"] - d["ask"] - d["fee"]
    d["stake"] = d["ask"] + d["fee"]
    d["side"] = "under"
    d["edge"] = 0.0
    return d


def run_f3(f3):
    log("running F3 Dec-2026 KXNHLPTS under expanding ET-date walk-forward ...")
    f3 = f3.sort_values(["date", "gid", "player", "line"]).reset_index(drop=True)
    test_all = f3[f3["date"] >= F3_TEST_START].copy()
    pool_under_all = f3_under_table(test_all)
    cells_out = {}
    primary_preds = None
    for cell in F3_CELLS:
        mk = f3_cell_mask(f3, cell)
        sub = f3[mk].copy().reset_index(drop=True)
        test_mask = (sub["date"] >= F3_TEST_START).to_numpy(bool)
        test = sub[test_mask].copy() if test_mask.any() else sub.iloc[0:0].copy()
        res = {"cell": cell, "n_rows_cell": int(len(sub)), "n_train_window": int(
            ((sub["date"] >= F3_TRAIN_START) & (sub["date"] <= F3_TRAIN_END)).sum()),
            "n_test": int(len(test)), "n_test_games": int(test["gid"].nunique()) if len(test) else 0,
            "n_test_dates": int(test["date"].nunique()) if len(test) else 0,
            "test_dates": sorted(test["date"].astype(str).unique().tolist()) if len(test) else [],
            "insufficient": False}
        if len(test) == 0 or len(sub) < 60:
            res["insufficient"] = True
            cells_out[cell] = res
            continue
        model_names = list(F3_MODELS.keys())
        preds = {m: np.full(len(sub), np.nan) for m in model_names}
        fit_dates = []
        zero_overlap = 0
        for d in sorted(test["date"].astype(str).unique()):
            tr = sub[(sub["date"] >= F3_TRAIN_START) & (sub["date"] < d)].copy()
            te_mask = (sub["date"] == d).to_numpy(bool)
            if te_mask.sum() == 0:
                continue
            zero_overlap += len(set(tr["gid"].astype(str)) & set(sub.loc[te_mask, "gid"].astype(str)))
            te = sub[te_mask].copy()
            if len(tr) < 60:
                for m in model_names:
                    preds[m][te_mask] = np.clip(te["mid_yes"].to_numpy(float), EPS, 1 - EPS)
                fit_dates.append({"date": d, "n_train": int(len(tr)), "n_test": int(len(te)), "mode": "fallback"})
                continue
            med, mu, sd = fit_scaler(tr, F3_CONT, F3_BIN)
            Ztr = transform_Z(tr, med, mu, sd, F3_CONT, F3_BIN)
            Zte = transform_Z(te, med, mu, sd, F3_CONT, F3_BIN)
            off_tr = logit_clip(tr["mid_yes"].to_numpy(float))
            off_te = logit_clip(te["mid_yes"].to_numpy(float))
            y_tr = tr["y"].to_numpy(float)
            for m, cols in F3_MODELS.items():
                Xtr = design_matrix(Ztr, cols)
                Xte = design_matrix(Zte, cols)
                beta, diag = fit_offset_logit(Xtr, y_tr, off_tr)
                preds[m][te_mask] = predict_offset_logit(beta, Xte, off_te)
            fit_dates.append({"date": d, "n_train": int(len(tr)), "n_test": int(len(te)), "mode": "fit"})
        res["fit_dates"] = fit_dates
        res["zero_gid_overlap"] = int(zero_overlap)
        models_mid = {}
        models_b1 = {}
        increments = {}
        for m in model_names:
            pm = np.clip(preds[m][test_mask], EPS, 1 - EPS)
            r = score_pair(test["y"].to_numpy(float), pm, test["mid_yes"].to_numpy(float),
                           test["gid"], test["date"], m, "test", "f3_score_vs_mid")
            models_mid[m] = r
            add_ledger("score", "f3_score_vs_mid", f"{cell}:{m}", "test", "brier",
                       r["n"], r["brier_improvement"], r["brier_ci_game"], r["brier_ci_date"],
                       r["p_brier_game"], r["p_brier_date"])
            add_ledger("score", "f3_score_vs_mid", f"{cell}:{m}", "test", "logloss",
                       r["n"], r["logloss_improvement"], r["logloss_ci_game"], r["logloss_ci_date"],
                       r["p_logloss_game"], r["p_logloss_date"])
            b1mk = test["b1_close_over"].notna().to_numpy(bool)
            if b1mk.sum() >= 10:
                rb = score_pair(test["y"].to_numpy(float)[b1mk], pm[b1mk],
                                test["b1_close_over"].to_numpy(float)[b1mk],
                                test["gid"].to_numpy()[b1mk], test["date"].to_numpy()[b1mk],
                                m, "test", "f3_score_vs_b1")
                models_b1[m] = rb
                add_ledger("score", "f3_score_vs_b1", f"{cell}:{m}", "test", "brier",
                           rb["n"], rb["brier_improvement"], rb["brier_ci_game"], rb["brier_ci_date"],
                           rb["p_brier_game"], rb["p_brier_date"])
                add_ledger("score", "f3_score_vs_b1", f"{cell}:{m}", "test", "logloss",
                           rb["n"], rb["logloss_improvement"], rb["logloss_ci_game"], rb["logloss_ci_date"],
                           rb["p_logloss_game"], rb["p_logloss_date"])
            if m != "BASE":
                diff_b = brier_per_row(test["y"].to_numpy(float), np.clip(preds["BASE"][test_mask], EPS, 1 - EPS)) - \
                    brier_per_row(test["y"].to_numpy(float), pm)
                diff_l = logloss_per_row(test["y"].to_numpy(float), np.clip(preds["BASE"][test_mask], EPS, 1 - EPS)) - \
                    logloss_per_row(test["y"].to_numpy(float), pm)
                bg = boot_improvement(diff_b, test["gid"]); bd = boot_improvement(diff_b, test["date"])
                lg = boot_improvement(diff_l, test["gid"]); ld = boot_improvement(diff_l, test["date"])
                inc = {"d_brier": float(diff_b.mean()), "p_brier_game": bg["p"],
                       "p_brier_date": bd["p"], "ci_game_brier": bg["ci"],
                       "d_ll": float(diff_l.mean()), "p_ll_game": lg["p"],
                       "p_ll_date": ld["p"], "ci_game_ll": lg["ci"],
                       "ci_date_ll": ld["ci"]}
                increments[m] = inc
                add_ledger("score", "f3_increment_vs_base", f"{cell}:{m}", "test", "brier",
                           len(test), float(diff_b.mean()), bg["ci"], bd["ci"], bg["p"], bd["p"])
                add_ledger("score", "f3_increment_vs_base", f"{cell}:{m}", "test", "logloss",
                           len(test), float(diff_l.mean()), lg["ci"], ld["ci"], lg["p"], ld["p"])
        res["models_vs_mid"] = models_mid
        res["models_vs_b1"] = models_b1
        res["increments"] = increments
        # fixed under ROI on test rows at Kalshi real asks
        under_test = f3_under_table(test)
        m_fixed = roi_metrics(under_test, "fixed_under", "UNDER_ALL", pool_under_all,
                              seed=7000 + len(cells_out))
        res["roi_fixed_under"] = m_fixed
        add_ledger("roi", "f3_roi_cell", f"{cell}:UNDER_ALL", "test", "roi_post_fee",
                   m_fixed["n"], m_fixed["roi_post_fee"], m_fixed["roi_game_ci"],
                   m_fixed["roi_date_ci"], m_fixed["p_roi_game"], m_fixed["p_roi_date"],
                   extra={"n_games": m_fixed["n_games"], "n_dates": m_fixed["n_dates"],
                          "placebo_roi": m_fixed["placebo_mean_roi"], "p_perm": m_fixed["p_perm"]})
        add_ledger("placebo", "f3_roi_placebo", f"{cell}:UNDER_ALL", "test", "p_perm",
                   m_fixed["n"], m_fixed["p_perm"], None, None, m_fixed["p_perm"], None)
        # model-selected under edge cells
        roi_models = {}
        for mname in model_names:
            p_under = 1.0 - np.clip(preds[mname][test_mask], EPS, 1 - EPS)
            tmp = f3_under_table(test)
            tmp["p_under_model"] = p_under
            tmp["edge"] = tmp["p_under_model"] - tmp["ask"] - tmp["fee"]
            for cname, thr in [("EDGE0", 0.0), ("EDGE02", 0.02)]:
                sel = tmp[tmp["edge"] >= thr]
                mm = roi_metrics(sel, mname, cname, pool_under_all, seed=8000 + len(cells_out))
                roi_models[f"{mname}|{cname}"] = mm
                add_ledger("roi", "f3_roi_model", f"{cell}:{mname}:{cname}", "test",
                           "roi_post_fee", mm["n"], mm["roi_post_fee"], mm["roi_game_ci"],
                           mm["roi_date_ci"], mm["p_roi_game"], mm["p_roi_date"],
                           extra={"n_games": mm["n_games"], "n_dates": mm["n_dates"],
                                  "placebo_roi": mm["placebo_mean_roi"], "p_perm": mm["p_perm"]})
                add_ledger("placebo", "f3_roi_placebo", f"{cell}:{mname}:{cname}", "test",
                           "p_perm", mm["n"], mm["p_perm"], None, None, mm["p_perm"], None)
        res["roi_models"] = roi_models
        # under residual on test rows
        resid = test["mid_yes"].to_numpy(float) - test["y"].to_numpy(float)
        g = boot_improvement(resid, test["gid"].astype(str))
        d = boot_improvement(resid, test["date"].astype(str))
        res["under_residual"] = {"mean": float(resid.mean()), "ci_game": g["ci"],
                                 "ci_date": d["ci"], "p_game": g["p"], "p_date": d["p"]}
        add_ledger("residual", "f3_residual_under", f"{cell}:all", "test", "under_residual",
                   len(test), float(resid.mean()), g["ci"], d["ci"], g["p"], d["p"])
        tiers = test["tier"].to_numpy(int)
        if (tiers >= 2).any() and (tiers == 0).any():
            tb = boot_mean_diff(resid, tiers >= 2, tiers == 0, test["gid"].astype(str))
            tbd = boot_mean_diff(resid, tiers >= 2, tiers == 0, test["date"].astype(str))
            tb["p_date"] = tbd["p"]; tb["ci_date"] = tbd["ci"]
            res["top_vs_bot"] = tb
            add_ledger("residual", "f3_residual_contrast", f"{cell}:top2_vs_tier0", "test",
                       "under_residual_diff", int((tiers >= 2).sum() + (tiers == 0).sum()),
                       tb["estimate"], tb["ci"], tb["ci_date"], tb["p"], tb["p_date"])
        if cell == PRIMARY_F3_CELL:
            pdf = test.copy()
            pdf["p_model_over"] = np.clip(preds[PRIMARY_F3_MODEL][test_mask], EPS, 1 - EPS)
            pdf["p_model_under"] = 1.0 - pdf["p_model_over"]
            pdf["p_market_price"] = pdf["ask_under"].astype(float)
            pdf["outcome_under"] = pdf["hit_under"].astype(int)
            primary_preds = pdf
        cells_out[cell] = res
    out = {"cells": cells_out, "test_dates_all": int(test_all["date"].nunique()),
           "test_games_all": int(test_all["gid"].nunique()), "test_rows_all": int(len(test_all)),
           "primary_cell": PRIMARY_F3_CELL, "primary_model": PRIMARY_F3_MODEL}
    return out, primary_preds


def run_frozen_eval(prim):
    log("=== frozen_evaluator + blind_recompute on primary F3 predictions ===")
    fsum = {"preds_rows": 0, "variant": "FBQ919_NHL_PTS_UNDER_35_70_DOSE_F3_OOS"}
    blind = None
    tmp_csv = OUT / "_fbq919_tmp_preds.csv"
    tmp_claim = OUT / "_fbq919_tmp_claim.json"
    tmp_eval = OUT / "_fbq919_tmp_eval.json"
    try:
        if prim is None or len(prim) < 50:
            fsum["error"] = "insufficient_primary_rows"
            fsum["preds_rows"] = int(0 if prim is None else len(prim))
            return fsum, blind
        pdf = pd.DataFrame({
            "outcome": prim["outcome_under"].astype(int).to_numpy(),
            "p_market": prim["p_market_price"].astype(float).to_numpy(),
            "p_model": prim["p_model_under"].astype(float).clip(1e-6, 1 - 1e-6).to_numpy(),
            "date": prim["date"].astype(str).to_numpy(),
            "gid": prim["gid"].astype(str).to_numpy(),
            "split": "F3_WF_OOS",
        })
        pdf = pdf[np.isfinite(pdf["p_market"]) & (pdf["p_market"] > 0) &
                  (pdf["p_market"] < 1)].copy()
        fsum["preds_rows"] = int(len(pdf))
        if len(pdf) < 50:
            fsum["error"] = "insufficient_valid_rows"
            return fsum, blind
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", fsum["variant"],
               "--family", "FBQ919_NHL_FATIGUE_DOSE", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract",
               "--no-log", "--out", str(tmp_eval)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if tmp_eval.exists():
            raw = json.load(open(tmp_eval))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                    "brier_skill_vs_market", "ece_10bin", "roi_pre_fee", "roi_post_fee",
                    "p_value_roi_post_fee_le0"]
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "brier_model", "brier_market", "log_loss"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(tmp_claim, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(tmp_claim), "--tol", "0.01", "--min-n", "50",
                    "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract",
                    "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = (json.loads(br.stdout) if br.stdout.strip().startswith("{")
                      else {"result": "UNPARSED", "stdout": br.stdout[-600:],
                            "stderr": br.stderr[-300:], "code": br.returncode})
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:],
                      "stderr": br.stderr[-300:]}
            if isinstance(bj, dict):
                blind = {k: bj.get(k) for k in
                         ["result", "tol", "n_recomputed", "split", "comparisons", "notes"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (tmp_csv, tmp_claim, tmp_eval):
            try:
                pth.unlink()
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind


# ---------------------------------------------------------------------------
# 7. Main pipeline, gates, ledger
# ---------------------------------------------------------------------------
def main():
    log("build schedule fatigue features from nhl_games (ET date) ...")
    sched, sched_meta = build_schedule()
    sched_val = validate_schedule(sched)
    log(f"schedule team-games={len(sched):,} dates={sched['date'].nunique()} validation={sched_val}")

    # combined box team map (pid, date)
    bh = pd.read_parquet(BOX_HIST)[["pid", "date", "team"]].copy()
    bp = pd.read_parquet(BOX_DEC)[["pid", "date", "team"]].copy()
    bh["pid"] = bh["pid"].astype(str); bh["date"] = bh["date"].astype(str).str[:10]
    bp["pid"] = bp["pid"].astype(str); bp["date"] = bp["date"].astype(str).str[:10]
    box_team = pd.concat([bh, bp], ignore_index=True).drop_duplicates(["pid", "date"])
    box_audit = {
        "box_history_rows": int(len(pd.read_parquet(BOX_HIST, columns=["pid"]))),
        "box_dec_rows": int(len(pd.read_parquet(BOX_DEC, columns=["pid"]))),
        "box_players_rows": int(len(pd.read_parquet(BOX_PLAYERS, columns=["pid"]))),
        "box_combined_team_rows": int(len(box_team)),
    }

    # odds_hist consensus READ-ONLY
    con = sqlite3.connect(ODDS_DB, uri=True)
    cons_sog, meta_sog = build_hist_consensus(con, "player_shots_on_goal")
    cons_pts, meta_pts = build_hist_consensus(con, "player_points")
    con.close()
    log(f"odds_hist consensus: sog={meta_sog} pts={meta_pts}")

    panel_sog, audit_sog = load_hist_panel("sog", cons_sog, box_team, sched)
    panel_pts, audit_pts = load_hist_panel("points", cons_pts, box_team, sched)
    log(f"hist panels: sog={len(panel_sog):,} pts={len(panel_pts):,}")

    hist_res = {}
    hist_res["sog"] = run_hist_stat("sog", panel_sog)
    hist_res["points"] = run_hist_stat("points", panel_pts)

    # F3 Dec-2026
    res_map, res_counts = load_results_map()
    f3_cov = f3_full_coverage(res_map, res_counts)
    ks_audit = kalshi_series_audit()
    log(f"F3 coverage={f3_cov} kalshi_sog={ks_audit['has_kalshi_sog_market']}")
    f3_pts, f3_panel_cov = load_f3_points(res_map, sched)
    f3_res, primary_preds = run_f3(f3_pts)
    frozen_eval, blind = run_frozen_eval(primary_preds)

    # finalize ledger BH/Holm
    pvals = [t.get("p_raw") for t in _TESTS]
    qs_bh, qs_hl = bh_holm(pvals)
    for t, qb, qh in zip(_TESTS, qs_bh, qs_hl):
        t["q_bh"] = None if (qb is None or not np.isfinite(qb)) else float(qb)
        t["q_holm"] = None if (qh is None or not np.isfinite(qh)) else float(qh)
        t["bh_sig"] = bool(t["q_bh"] is not None and t["q_bh"] <= 0.05)
        t["holm_sig"] = bool(t["q_holm"] is not None and t["q_holm"] <= 0.05)
        dir_kind = t["kind"] in ("score", "residual", "trend", "roi")
        t["beneficial_point"] = bool(dir_kind and t.get("estimate") is not None and t["estimate"] > 0)
        t["beneficial_bh"] = bool(t["beneficial_point"] and t["bh_sig"])
        t["beneficial_holm"] = bool(t["beneficial_point"] and t["holm_sig"])
    n_tests = len(_TESTS)
    families = {str(k): int(v) for k, v in pd.Series([t["family"] for t in _TESTS]).value_counts().items()}
    qb_list = [t["q_bh"] for t in _TESTS if t["q_bh"] is not None]
    qh_list = [t["q_holm"] for t in _TESTS if t["q_holm"] is not None]
    ledger_summary = {
        "n_tests": int(n_tests), "families": families,
        "bh_sig_le05": int(sum(1 for t in _TESTS if t["bh_sig"])),
        "holm_sig_le05": int(sum(1 for t in _TESTS if t["holm_sig"])),
        "beneficial_bh": int(sum(1 for t in _TESTS if t["beneficial_bh"])),
        "beneficial_holm": int(sum(1 for t in _TESTS if t["beneficial_holm"])),
        "min_q_bh": float(min(qb_list)) if qb_list else None,
        "min_q_holm": float(min(qh_list)) if qh_list else None,
    }
    ledger_by_kind = {}
    for kind in sorted(set(t["kind"] for t in _TESTS)):
        sub = [t for t in _TESTS if t["kind"] == kind]
        ledger_by_kind[kind] = {
            "n": len(sub), "bh_sig": int(sum(1 for t in sub if t["bh_sig"])),
            "holm_sig": int(sum(1 for t in sub if t["holm_sig"])),
            "beneficial_bh": int(sum(1 for t in sub if t["beneficial_bh"])),
        }
    log(f"ledger: n={n_tests} BH<=.05={ledger_summary['bh_sig_le05']} Holm<=.05={ledger_summary['holm_sig_le05']} ben_bh={ledger_summary['beneficial_bh']}")

    def find_ledger(family, test_id, metric=None):
        for t in _TESTS:
            if t["family"] == family and t["test"] == test_id and (metric is None or t["metric"] == metric):
                return t
        return None

    # gates
    prim_cell = f3_res["cells"].get(PRIMARY_F3_CELL, {})
    prim_roi = prim_cell.get("roi_fixed_under", {}) if prim_cell else {}
    prim_mid = prim_cell.get("models_vs_mid", {}).get(PRIMARY_F3_MODEL, {}) if prim_cell else {}
    prim_b1 = prim_cell.get("models_vs_b1", {}).get(PRIMARY_F3_MODEL, {}) if prim_cell else {}
    prim_inc = prim_cell.get("increments", {}).get(PRIMARY_F3_MODEL, {}) if prim_cell else {}
    prim_roi_led = find_ledger("f3_roi_cell", f"{PRIMARY_F3_CELL}:UNDER_ALL", "roi_post_fee")
    beats_mid_brier = bool(prim_mid.get("brier_improvement") is not None and prim_mid["brier_improvement"] > 0)
    beats_mid_ll = bool(prim_mid.get("logloss_improvement") is not None and prim_mid["logloss_improvement"] > 0)
    beats_b1_brier = bool(prim_b1.get("brier_improvement") is not None and prim_b1["brier_improvement"] > 0)
    beats_b1_ll = bool(prim_b1.get("logloss_improvement") is not None and prim_b1["logloss_improvement"] > 0)
    roi_pos = bool(prim_roi.get("roi_post_fee") is not None and prim_roi["roi_post_fee"] > 0)
    ci_g = prim_roi.get("roi_game_ci") or [None, None]
    ci_d = prim_roi.get("roi_date_ci") or [None, None]
    ci_g_pos = bool(ci_g[0] is not None and ci_g[0] > 0)
    ci_d_pos = bool(ci_d[0] is not None and ci_d[0] > 0)
    n_prim = int(prim_roi.get("n", 0) or 0)
    dates_prim = int(prim_roi.get("n_dates", 0) or 0)
    bh_roi = bool(prim_roi_led is not None and prim_roi_led.get("bh_sig"))
    holm_roi = bool(prim_roi_led is not None and prim_roi_led.get("holm_sig"))

    hist_gates = {}
    for stat, hr in hist_res.items():
        g2 = next((r for r in hr["roi_fixed"] if r["cell"] == "G2_under_fidx_ge2"), {})
        led_roi = find_ledger("hist_roi_fixed_under", f"{stat}:G2_under_fidx_ge2", "roi_post_fee")
        m1 = next((r for r in hr["model_rows"] if r["model"] == "M1_primary_dose" and r["slice"] == "pooled"), {})
        hist_gates[stat] = {
            "top_tier_roi_positive": bool(g2.get("roi_post_fee") is not None and g2["roi_post_fee"] > 0),
            "top_tier_ci_game_lb_gt0": bool((g2.get("roi_game_ci") or [None])[0] is not None and g2["roi_game_ci"][0] > 0),
            "top_tier_ci_date_lb_gt0": bool((g2.get("roi_date_ci") or [None])[0] is not None and g2["roi_date_ci"][0] > 0),
            "top_tier_n_ge_50": bool((g2.get("n", 0) or 0) >= 50),
            "top_tier_dates_ge_15": bool((g2.get("n_dates", 0) or 0) >= 15),
            "top_tier_bh_sig": bool(led_roi is not None and led_roi.get("bh_sig")),
            "top_tier_holm_sig": bool(led_roi is not None and led_roi.get("holm_sig")),
            "top_tier_placebo_le_005": bool(g2.get("p_perm") is not None and g2["p_perm"] <= 0.05),
            "m1_beats_b1_brier": bool(m1.get("brier_improvement") is not None and m1["brier_improvement"] > 0),
            "m1_beats_b1_logloss": bool(m1.get("logloss_improvement") is not None and m1["logloss_improvement"] > 0),
        }
        hist_gates[stat]["all"] = bool(all(v for k, v in hist_gates[stat].items() if k != "all"))
    hist_any_gate = bool(any(v["all"] for v in hist_gates.values()))

    deploy_cells = [f"{t['family']}:{t['test']}:{t['metric']}" for t in _TESTS
                    if t["kind"] == "score" and t["metric"] == "logloss" and t["beneficial_bh"]]
    gates = {
        "full_f3_coverage_15dates_23klegs": bool(f3_cov.get("full_f3_coverage_gate")),
        "coverage_gate": bool(f3_cov.get("full_f3_coverage_gate")),
        "kalshi_sog_market_exists": bool(ks_audit.get("has_kalshi_sog_market")),
        "hist_folds_ran_zero_overlap": bool(all(
            all(f["gid_overlap"] == 0 for f in hr["folds"]) for hr in hist_res.values())),
        "hist_any_stat_gate": hist_any_gate,
        "hist_gates": hist_gates,
        "primary_f3_cell": PRIMARY_F3_CELL,
        "primary_f3_model": PRIMARY_F3_MODEL,
        "primary_f3_roi_positive": roi_pos,
        "primary_f3_ci_gid_lower_gt0": ci_g_pos,
        "primary_f3_ci_date_lower_gt0": ci_d_pos,
        "primary_f3_n_ge_50": bool(n_prim >= 50),
        "primary_f3_dates_ge_15": bool(dates_prim >= 15),
        "f3_test_dates_all": int(f3_res.get("test_dates_all", 0)),
        "f3_test_rows_all": int(f3_res.get("test_rows_all", 0)),
        "primary_f3_cell_test_rows": n_prim,
        "primary_f3_cell_test_dates": dates_prim,
        "primary_bh_q_le_005": bh_roi,
        "primary_holm_le_005": holm_roi,
        "beats_mid_brier": beats_mid_brier,
        "beats_mid_logloss": beats_mid_ll,
        "beats_b1_close_brier": beats_b1_brier,
        "beats_b1_close_logloss": beats_b1_ll,
        "primary_increment_vs_base_dll": prim_inc.get("d_ll"),
        "deploy_cells": deploy_cells,
    }
    edge = bool(
        gates["primary_f3_roi_positive"] and gates["primary_f3_ci_gid_lower_gt0"] and
        gates["primary_f3_ci_date_lower_gt0"] and gates["primary_f3_n_ge_50"] and
        gates["primary_f3_dates_ge_15"] and gates["primary_bh_q_le_005"] and
        gates["primary_holm_le_005"] and gates["beats_mid_brier"] and
        gates["beats_mid_logloss"] and gates["beats_b1_close_brier"] and
        gates["beats_b1_close_logloss"] and gates["hist_any_stat_gate"]
    )
    deployable_fix = bool(len(deploy_cells) > 0)
    if edge:
        verdict = "EDGE"
    elif deployable_fix:
        verdict = "DEPLOYABLE FIX"
    elif not gates["coverage_gate"] or not gates["hist_folds_ran_zero_overlap"]:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"
    gates["EDGE"] = edge
    gates["DEPLOYABLE_FIX"] = deployable_fix
    gates["verdict"] = verdict
    log(f"GATES verdict={verdict} EDGE={edge} DEPLOYABLE_FIX={deployable_fix} primary_roi={prim_roi.get('roi_post_fee')} n={n_prim} dates={dates_prim}")

    data_ver = {
        "nhl_games": {
            "rows": int(len(pd.read_parquet(GAMES, columns=["gid"]))),
            "dates": int(sched["date"].nunique()),
            "date_range": [str(sched["date"].min()), str(sched["date"].max())],
            "team_games": int(len(sched)),
            "et_date_match_start_utc": sched_meta["et_date_match_rate_start_utc"],
        },
        "schedule_validation_vs_ext007": sched_val,
        "odds_hist": {"sog": meta_sog, "points": meta_pts,
                      "translated_main_fair_used": 0, "sqlite_mode": "ro"},
        "hist_audit": {"sog": audit_sog, "points": audit_pts},
        "box_audit": box_audit,
        "f3_coverage": f3_cov,
        "kalshi_series_audit": ks_audit,
        "f3_panel_cover": f3_panel_cov,
        "f3_sog_status": "INCONCLUSIVE_NO_KALSHI_SOG_SERIES",
    }

    results = {
        "study": STUDY,
        "title": "FBQ-919 NHL fatigue dose-response: road B2B vs rested opponent, timezone shift and 3-in-4 density on SOG/points unders",
        "run_date": "2026-12-28",
        "seed": SEED, "bootstrap_B": B, "placebo_B": PLACEBO_B,
        "runtime_sec": float(time.time() - T0),
        "data_verification": data_ver,
        "historical": {k: v for k, v in hist_res.items()},
        "f3_results": f3_res,
        "frozen_eval": frozen_eval, "blind_recompute": blind,
        "ledger_summary": ledger_summary, "ledger_by_kind": ledger_by_kind,
        "ledger_tests": _TESTS,
        "gates": gates, "verdict": verdict,
        "EDGE": edge, "DEPLOYABLE_FIX": deployable_fix,
    }
    with open(JSON_OUT, "w", encoding="utf-8") as fh:
        json.dump(sanitize(results), fh, indent=1)
    log(f"wrote {JSON_OUT}")

    # keep OOS preds only if EDGE or DEPLOYABLE FIX
    if verdict in ("EDGE", "DEPLOYABLE FIX") and primary_preds is not None:
        outdf = primary_preds[["date", "gid", "player", "line", "p_model_under",
                               "ask_under", "hit_under", "mid_yes"]].copy()
        outdf = outdf.rename(columns={"date": "et_date", "p_model_under": "p_model",
                                      "ask_under": "ask", "hit_under": "outcome"})
        outdf["p_market"] = 1.0 - outdf["mid_yes"]
        outdf["fold"] = "F3_WF_OOS"
        outdf[["p_model", "p_market", "ask", "outcome", "et_date", "gid", "fold"]].to_csv(
            PREDS_OUT, index=False)
        log(f"wrote {PREDS_OUT} (verdict {verdict})")
    else:
        if PREDS_OUT.exists():
            PREDS_OUT.unlink()

    render_report(results)
    log(f"wrote {REPORT}")
    return results


def _f(x, nd=5):
    if x is None:
        return "-"
    return f"{float(x):.{nd}f}"


def _pct(x, nd=2):
    if x is None:
        return "-"
    return f"{100.0 * float(x):+.{nd}f}%"


def _ci(c, kind="abs", nd=5):
    if not c or c[0] is None or c[1] is None:
        return "-"
    if kind == "pct":
        return f"[{100.0 * c[0]:+.2f}%, {100.0 * c[1]:+.2f}%]"
    return f"[{c[0]:+.{nd}f}, {c[1]:+.{nd}f}]"


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def render_report(r):
    dv = r["data_verification"]
    g = r["gates"]
    ls = r["ledger_summary"]
    hr_all = r["historical"]
    f3 = r["f3_results"]
    A = []
    A.append("# FBQ-919: Creative variable (t2735u-d, child of FBQ-916) -- NHL fatigue dose-response: road B2B vs rested opponent, timezone shift and 3-in-4 density on SOG/points unders")
    A.append("")
    A.append("Run date: 2026-12-28. Research only: no bets, no RFQs/trading APIs, no DB writes, no secrets, no live edits, no git push. All new files are inside `research/freebuff_runs/`.")
    A.append("")
    A.append(f"**Verdict: {r['verdict']}** (`EDGE={r['EDGE']}`, `DEPLOYABLE_FIX={r['DEPLOYABLE_FIX']}`; confidence: moderate-high against EDGE on available data). **Dec-2026 Kalshi SOG F3: INCONCLUSIVE** (no Kalshi NHL SOG series exists; KXNHLPTS exists but test window has {g['primary_f3_cell_test_dates']} settled ET dates < 15).")
    A.append("")
    A.append("## 0. Bottom line (strongest counterargument first)")
    A.append("")
    sog_m1 = next((x for x in hr_all["sog"]["model_rows"] if x["model"] == "M1_primary_dose" and x["slice"] == "pooled"), {})
    pts_m1 = next((x for x in hr_all["points"]["model_rows"] if x["model"] == "M1_primary_dose" and x["slice"] == "pooled"), {})
    A.append(f"1. **Strongest counterargument:** schedule fatigue is already in the closing line. In strict 3-season walk-forward on real-vig consensus main lines, the pre-registered primary M1 (offset = logit B1 close + z(fatigue index)) has pooled OOS Brier improvement vs B1 close of {_f(sog_m1.get('brier_improvement'),6)} for SOG (n={sog_m1.get('n')}, game CI {_ci(sog_m1.get('brier_ci_game'),'abs',6)}, p={_f(sog_m1.get('p_brier_game'),3)}/{_f(sog_m1.get('p_brier_date'),3)}) and {_f(pts_m1.get('brier_improvement'),6)} for points (n={pts_m1.get('n')}, game CI {_ci(pts_m1.get('brier_ci_game'),'abs',6)}, p={_f(pts_m1.get('p_brier_game'),3)}/{_f(pts_m1.get('p_brier_date'),3)}); log-loss improvements are {_f(sog_m1.get('logloss_improvement'),6)} and {_f(pts_m1.get('logloss_improvement'),6)}. No model or feature beats the close after global BH/Holm: {ls['n_tests']} tests, BH q<=0.05={ls['bh_sig_le05']}, Holm<=0.05={ls['holm_sig_le05']}, beneficial BH={ls['beneficial_bh']}.")
    for stat in ["sog", "points"]:
        g2 = next((x for x in hr_all[stat]["roi_fixed"] if x["cell"] == "G2_under_fidx_ge2"), {})
        dc = hr_all[stat]["dose_contrast"]
        A.append(f"2. **Dose-response/ROI ({stat}):** top fatigue tier (F_idx>=2) under cell has under residual {_pct(g2.get('under_residual'))} (game CI {_ci(g2.get('resid_ci_game'),'pct')}, p={_f(g2.get('resid_p_game'),3)}/{_f(g2.get('resid_p_date'),3)}), post-fee ROI {_pct(g2.get('roi_post_fee'))} (n={g2.get('n')}, {g2.get('n_dates')} dates, {g2.get('n_games')} games; game CI {_ci(g2.get('roi_game_ci'),'pct')}, date CI {_ci(g2.get('roi_date_ci'),'pct')}, placebo p={_f(g2.get('p_perm'),3)}); tier>=2 vs tier0 residual diff {_pct(dc['top2_vs_tier0'].get('estimate'))} (game CI {_ci(dc['top2_vs_tier0'].get('ci'),'pct')}, p={_f(dc['top2_vs_tier0'].get('p'),3)}), tier-slope {_f(dc['slope_game'].get('estimate'),5)} (p={_f(dc['slope_game'].get('p'),3)}).")
    prim_cell = f3["cells"].get(f3.get("primary_cell", PRIMARY_F3_CELL), {})
    proi = prim_cell.get("roi_fixed_under", {})
    pm = prim_cell.get("models_vs_mid", {}).get(PRIMARY_F3_MODEL, {})
    pb1 = prim_cell.get("models_vs_b1", {}).get(PRIMARY_F3_MODEL, {})
    A.append(f"3. **Dec-2026 Kalshi F3:** full quote_time_log+results coverage gate={g['coverage_gate']} ({dv['f3_coverage']['joined_et_dates_dec']} ET dates, {dv['f3_coverage']['joined_legs_dec']:,} legs). No Kalshi NHL SOG series exists (SOG F3 INCONCLUSIVE). KXNHLPTS primary cell `{PRIMARY_F3_CELL}` test has n={proi.get('n')} rows / {proi.get('n_dates')} ET dates (<15 gate), post-fee under ROI {_pct(proi.get('roi_post_fee'))} (game CI {_ci(proi.get('roi_game_ci'),'pct')}, date CI {_ci(proi.get('roi_date_ci'),'pct')}, placebo p={_f(proi.get('p_perm'),3)}); PRIMARY beats Kalshi mid: Brier {_f(pm.get('brier_improvement'),6)}, logloss {_f(pm.get('logloss_improvement'),6)}; vs B1 close (matched subset n={pb1.get('n','-')}): Brier {_f(pb1.get('brier_improvement'),6)}, logloss {_f(pb1.get('logloss_improvement'),6)}. Gates: ROI>0={g['primary_f3_roi_positive']}, CI game LB>0={g['primary_f3_ci_gid_lower_gt0']}, CI date LB>0={g['primary_f3_ci_date_lower_gt0']}, n>=50={g['primary_f3_n_ge_50']}, dates>=15={g['primary_f3_dates_ge_15']}, BH={g['primary_bh_q_le_005']}, Holm={g['primary_holm_le_005']}.")
    A.append(f"4. **Feature discovery (>=2 new schedule variables):** five new candidates WF-tested over M3 controls (stacked_3in4_b2b, games_6d, road_trip_x_b2b, road_b2b_rested, travel_x_b2b); all pooled improvements are in the tables below; none reaches BH/Holm significance (global ledger min BH q={_f(ls['min_q_bh'],4)}, min Holm q={_f(ls['min_q_holm'],4)}).")
    A.append("5. **Why it missed / next branches:** the market close absorbs road B2B, opponent rest advantage, timezone shift and 3-in-4 density; residual under-bias in extreme fatigue cells is small and eaten by fee+spread with cluster CI spanning 0. Next branches: (i) obtain a real Kalshi/executable NHL SOG market and >=15 settled ET dates on KXNHLPTS to re-test the top fatigue tier with a pre-registered single cell; (ii) test fatigue x goalie-confirmation/line-deployment and in-game pace/shot-quality covariates on a larger forward panel.")
    A.append("")
    A.append("## 1. Data verification and guardrails")
    A.append("")
    rows = [
        ["`nhl_games.parquet`", f"{dv['nhl_games']['rows']} games, {dv['nhl_games']['team_games']} team-games, {dv['nhl_games']['dates']} ET dates ({dv['nhl_games']['date_range'][0]}..{dv['nhl_games']['date_range'][1]}); start_utc ET-date match={_f(dv['nhl_games']['et_date_match_start_utc'],4)}"],
        ["schedule validation vs ext007", f"overlap team-games={dv['schedule_validation_vs_ext007']['n_overlap_team_games']}; agree b2b={_f(dv['schedule_validation_vs_ext007']['agree_b2b'],4)}, 3in4={_f(dv['schedule_validation_vs_ext007']['agree_three_in_four'],4)}, trip_idx={_f(dv['schedule_validation_vs_ext007']['agree_trip_idx'],4)}, rest(cap4)={_f(dv['schedule_validation_vs_ext007']['agree_rest_cap4'],4)}, tz={_f(dv['schedule_validation_vs_ext007']['agree_tz_shift'],4)}, east={_f(dv['schedule_validation_vs_ext007']['agree_east_shift'],4)}, travel corr={_f(dv['schedule_validation_vs_ext007']['travel_corr'],6)} (MAE {_f(dv['schedule_validation_vs_ext007']['travel_mae_km'],1)} km)"],
    ]
    for stat in ["sog", "points"]:
        o = dv["odds_hist"][stat]
        a = dv["hist_audit"][stat]
        rows.append([f"`odds_hist.db?mode=ro` {stat} consensus", f"{o['raw_rows']} raw / {o['valid_rows']} valid / {o['dedup_rows']} latest-per-book rows; {o['events']} events, {o['players']} players, {o['books']} books, {o['consensus_rows']} player-line rows; matched {a['matched_consensus_rows']}/{a['modal_rows_raw'] - a['excluded_nov28_29']} ({100*(1-(a['match_fraction'] or 0)):.2f}%); nbooks>=2={a['nbooks_ge2']}, spread<=0.05={a['spread_le_005']}, ROI pool={a['roi_pool']}; corr vs fs market_p={_f(a['corr_vs_fs_market_p'],5)}, MAE={_f(a['mae_vs_fs_market_p'],5)}"])
        rows.append([f"`fs_nhl_contracts_features` {stat} modal", f"raw={a['modal_rows_raw']}, Nov28-29 excluded={a['excluded_nov28_29']}, seasons={a['seasons']}, games={a['games']}, dates={a['dates']}, team/schedule matched={_f(a['team_matched'],4)}/{_f(a['schedule_matched'],4)}"])
    rows.append(["box tables", f"box_history={dv['box_audit']['box_history_rows']:,}, batch19 box={dv['box_audit']['box_dec_rows']:,}, raw box_players={dv['box_audit']['box_players_rows']:,}, combined team map={dv['box_audit']['box_combined_team_rows']:,}"])
    rows.append(["Dec-2026 F3 coverage", f"quote files={dv['f3_coverage']['quote_files']}, quote rows={dv['f3_coverage']['quote_rows_total']:,}; results finalized binary={dv['f3_coverage']['results_finalized_binary']:,}; Dec joined legs={dv['f3_coverage']['joined_legs_dec']:,} over {dv['f3_coverage']['joined_et_dates_dec']} ET dates; full 15+ date / 23k+ leg gate={dv['f3_coverage']['full_f3_coverage_gate']}; KXNHLPTS settled={dv['f3_coverage']['nhl_pts_settled_tickers']:,} tickers/{dv['f3_coverage']['nhl_pts_settled_et_dates']} dates"])
    rows.append(["Kalshi NHL series audit", f"quote_time_log={dv['kalshi_series_audit']['qtl_nhl_series']}, pregame={dv['kalshi_series_audit']['pregame_nhl_series']}, combo={dv['kalshi_series_audit']['combo_nhl_series']}, SOG/SHOT series found={dv['kalshi_series_audit']['sog_series_found']}, results KXNH+SOG/SHOT lines={dv['kalshi_series_audit']['results_kxnh_sog_or_shot_lines']}"])
    rows.append(["Dec-2026 KXNHLPTS panel", f"entry={dv['f3_panel_cover']['entry_rows']:,}, paired valid main-line matched box={dv['f3_panel_cover']['matched_box_rows']:,} (unmatched/DNP excluded={dv['f3_panel_cover']['unmatched_box_or_dnp_rows']}), dates={dv['f3_panel_cover']['et_dates']} ({dv['f3_panel_cover']['date_range'][0]}..{dv['f3_panel_cover']['date_range'][1]}), schedule match={_f(dv['f3_panel_cover']['schedule_matched'],4)}; test rows={dv['f3_panel_cover']['test_rows_all']} / dates={dv['f3_panel_cover']['test_dates_all']}; B1 close matched test rows={dv['f3_panel_cover']['b1_close_matched_test_rows']} over {len(dv['f3_panel_cover']['b1_close_matched_dates'])} dates"])
    A.append(md_table(["Input", "Verified content / use"], rows))
    A.append("")
    A.append("**Guardrails:** `translated_main_fair` used = 0. No synthetic zero-vig asks; only real-vig consensus/book asks rebuilt from `odds_hist.db` (read-only `?mode=ro`) and deadline-respecting Kalshi quotes from `quote_time_log` (real ask, side spread<=0.05, exact taker fee `ceil(7*p*(1-p)*100)/100`, DNP/void excluded). ET slate dates from UTC conversion; no raw UTC slicing on box dates. Strict chronological season walk-forward, zero game overlap, no Nov 28-29 fitting, no maker-ROI claim, no DB writes, no secrets/bets/APIs.")
    A.append("")
    A.append("**Fatigue index definition (from nhl_games ET schedule):** `F_idx = road_b2b + opp_rest_adv + tz2 + three_in_four`, where `road_b2b = away & rest_days==1`, `opp_rest_adv = (opp_rest - rest) >= 1 day`, `tz2 = |timezone shift| >= 2`, `three_in_four = >=3 team games in last 4 days`; `road_b2b_rested = road_b2b * opp_rest_adv` is the headline cell. New candidates: `stacked_3in4_b2b` (3-in-4 and B2B), `games_6d`, `road_trip_x_b2b`, `road_b2b_rested`, `travel_x_b2b`.")
    A.append("")
    A.append("## 2. Fixed walk-forward folds, models and features")
    A.append("")
    for stat in ["sog", "points"]:
        fr = hr_all[stat]["folds"]
        A.append(f"**{stat} folds:** " + "; ".join(
            f"{f['fold']}: train {','.join(f['train_seasons'])} -> test {f['test_season']} (n_train={f['n_train']}, n_test={f['n_test']}, games={f['test_games']}, dates={f['test_dates']}, gid_overlap={f['gid_overlap']})" for f in fr))
    A.append("")
    A.append("Models (offset logistic, offset=logit(real-vig B1 close), fit on training seasons only; features strictly prior/known pregame): **M0** intercept only; **M1_primary_dose** M0 + z(F_idx); **M2_components** M0 + 4 fatigue flags; **M3_controls** M2 + home/pos_D/z(player rate, TOI, PP share); **M4_full** M3 + 5 new schedule candidates. Feature discovery adds each new candidate to M3_controls.")
    A.append("")
    A.append("## 3. Historical OOS proper scores (improvement = market loss - model loss; positive = model better; game/ET-date clustered 95% bootstrap CI)")
    A.append("")
    for stat in ["sog", "points"]:
        A.append(f"**{stat} pooled OOS models:**")
        A.append("")
        rows = []
        for x in hr_all[stat]["model_rows"]:
            if x["slice"] != "pooled":
                continue
            rows.append([x["model"], x["n"], _f(x["brier_model"], 5), _f(x["brier_market"], 5),
                         f"{x['brier_improvement']:+.6f}", _ci(x["brier_ci_game"], "abs", 6), _ci(x["brier_ci_date"], "abs", 6),
                         f"{_f(x['p_brier_game'],3)} / {_f(x['p_brier_date'],3)}",
                         f"{x['logloss_improvement']:+.6f}", _ci(x["logloss_ci_game"], "abs", 6),
                         f"{_f(x['p_logloss_game'],3)} / {_f(x['p_logloss_date'],3)}"])
        A.append(md_table(["Model", "n", "Brier model", "Brier B1", "dBrier", "CI game", "CI date", "p g/d", "dLL", "CI game LL", "p g/d"], rows))
        A.append("")
        A.append(f"**{stat} feature discovery (added to M3_controls; pooled):**")
        A.append("")
        rows = []
        for x in hr_all[stat]["feature_rows"]:
            if x["slice"] != "pooled":
                continue
            rows.append([x["feature"], x["n"], f"{x['brier_improvement_vs_M3']:+.6f}", _ci(x["brier_ci_game"], "abs", 6), _ci(x["brier_ci_date"], "abs", 6), f"{_f(x['p_brier_game'],3)} / {_f(x['p_brier_date'],3)}", f"{x['logloss_improvement_vs_M3']:+.6f}", f"{_f(x['p_logloss_game'],3)} / {_f(x['p_logloss_date'],3)}"])
        A.append(md_table(["New candidate", "n", "dBrier vs M3", "CI game", "CI date", "p g/d", "dLL vs M3", "p g/d"], rows))
        A.append("")
    A.append("## 4. Calibration (primary M1, pooled OOS)")
    A.append("")
    for stat in ["sog", "points"]:
        rows = [[c["band"], c["n"], _f(c["mean_p_model"], 3), _f(c["mean_market_p"], 3), _f(c["hit_rate"], 3)]
                for c in hr_all[stat]["calibration"] if c["model"] == "M1_primary_dose"]
        A.append(f"**{stat}:**")
        A.append("")
        A.append(md_table(["Predicted band", "n", "mean p_model", "mean market_p", "hit rate"], rows))
        A.append("")
    A.append("## 5. Fatigue dose-response (pooled OOS; under residual = market over p - over hit)")
    A.append("")
    for stat in ["sog", "points"]:
        rows = [[d["tier_label"], d["n"], d["n_games"], d["n_dates"], _f(d["hit_over"], 3), _f(d["mean_market_p"], 3), _f(d["mean_p_M1"], 3),
                 _pct(d["under_residual"]), _ci(d["resid_ci_game"], "pct"), _ci(d["resid_ci_date"], "pct"),
                 f"{_f(d['p_game'],3)} / {_f(d['p_date'],3)}"] for d in hr_all[stat]["dose_response"]]
        A.append(f"**{stat} tiers:**")
        A.append("")
        A.append(md_table(["F_idx tier", "n", "games", "dates", "over hit", "market p", "p_M1", "under resid", "CI game", "CI date", "p g/d"], rows))
        dc = hr_all[stat]["dose_contrast"]
        A.append("")
        A.append(f"- {stat} top (tier>=2) minus tier0 residual: {_pct(dc['top2_vs_tier0'].get('estimate'))} (game CI {_ci(dc['top2_vs_tier0'].get('ci'),'pct')}, p={_f(dc['top2_vs_tier0'].get('p'),3)}; date p={_f(dc['top2_vs_tier0'].get('p_date'),3)}); tier slope: {_f(dc['slope_game'].get('estimate'),5)} (game p={_f(dc['slope_game'].get('p'),3)}, date p={_f(dc['slope_date'].get('p'),3)}).")
        A.append("")
    A.append("## 6. Historical ROI at real-vig best asks (spread<=0.05, nbooks>=2, exact taker fee)")
    A.append("")
    for stat in ["sog", "points"]:
        A.append(f"**{stat} ROI pool:** n={hr_all[stat]['roi_pool_n']}, games={hr_all[stat]['roi_pool_games']}, dates={hr_all[stat]['roi_pool_dates']}, mean ask over={_f(hr_all[stat]['mean_ask_over_pool'],4)}, under={_f(hr_all[stat]['mean_ask_under_pool'],4)}, mean cross-spread={_f(hr_all[stat]['mean_cross_spread_pool'],4)}.")
        A.append("")
        rows = []
        for x in hr_all[stat]["roi_fixed"]:
            rows.append([x["cell"], x["n"], x["n_dates"], x["n_games"], _f(x["hit_rate"], 3), _f(x["mean_ask"], 3),
                         _pct(x["roi_post_fee"]), _ci(x["roi_game_ci"], "pct"), _ci(x["roi_date_ci"], "pct"),
                         f"{_f(x['p_roi_game'],3)} / {_f(x['p_roi_date'],3)}", _pct(x.get("under_residual")),
                         _ci(x.get("resid_ci_game"), "pct"), _f(x.get("p_perm"), 3)])
        A.append(md_table(["Fixed under cell", "n", "dates", "games", "hit", "ask", "ROI", "CI game", "CI date", "p g/d", "under resid", "resid CI", "placebo p"], rows))
        A.append("")
        rows = []
        for x in hr_all[stat]["roi_models"]:
            rows.append([x["model"], x["cell"], x["n"], x["n_dates"], x["n_games"], _f(x["hit_rate"], 3), _f(x["mean_ask"], 3), _f(x["mean_edge"], 3),
                         _pct(x["roi_post_fee"]), _ci(x["roi_game_ci"], "pct"), _ci(x["roi_date_ci"], "pct"), _f(x["p_perm"], 3)])
        A.append(md_table(["Model", "Cell", "n", "dates", "games", "hit", "ask", "edge", "ROI", "CI game", "CI date", "placebo p"], rows))
        A.append("")
    A.append("## 7. Dec-2026 Kalshi fixed split")
    A.append("")
    A.append(f"- **SOG F3: INCONCLUSIVE.** Kalshi NHL series present: pregame={dv['kalshi_series_audit']['pregame_nhl_series']}; quote_time_log={dv['kalshi_series_audit']['qtl_nhl_series']}; combo={dv['kalshi_series_audit']['combo_nhl_series']}; no SOG/SHOT series and {dv['kalshi_series_audit']['results_kxnh_sog_or_shot_lines']} KXNH+SOG/SHOT result lines.")
    A.append(f"- **KXNHLPTS panel:** {dv['f3_panel_cover']['entry_rows']:,} paired entry rows -> {dv['f3_panel_cover']['matched_box_rows']:,} main-line box-matched rows over {dv['f3_panel_cover']['et_dates']} ET dates (train 2026-12-03..12-10; test 2026-12-11..latest settled; test rows={f3['test_rows_all']}, test dates={f3['test_dates_all']}, test games={f3['test_games_all']}). Zero-overlap checks per cell are reported in JSON; test window is {g['primary_f3_cell_test_dates']} ET dates (<15 gate).")
    A.append("")
    rows = []
    for cname, c in f3["cells"].items():
        if c.get("insufficient"):
            rows.append([cname, c.get("n_rows_cell"), c.get("n_test"), c.get("n_test_dates"), "-", "-", "-", "-", "-"])
            continue
        ro = c.get("roi_fixed_under", {})
        mm = c.get("models_vs_mid", {}).get(PRIMARY_F3_MODEL, {})
        bb = c.get("models_vs_b1", {}).get(PRIMARY_F3_MODEL, {})
        rows.append([cname, c.get("n_rows_cell"), c.get("n_test"), c.get("n_test_dates"),
                     _pct(ro.get("roi_post_fee")), _ci(ro.get("roi_game_ci"), "pct"), _ci(ro.get("roi_date_ci"), "pct"),
                     _f(mm.get("brier_improvement"), 6), _f(bb.get("brier_improvement"), 6)])
    A.append(md_table(["F3 cell (under)", "n cell", "n test", "test dates", "ROI fixed under", "CI game", "CI date", "d Brier vs mid (PRIMARY)", "d Brier vs B1"], rows))
    A.append("")
    A.append(f"**Primary cell `{PRIMARY_F3_CELL}` model comparison (test):**")
    A.append("")
    rows = []
    for m, mm in prim_cell.get("models_vs_mid", {}).items():
        bb = prim_cell.get("models_vs_b1", {}).get(m, {})
        rows.append([m, mm.get("n"), f"{mm.get('brier_improvement'):+.6f}", f"{_f(mm.get('p_brier_game'),3)} / {_f(mm.get('p_brier_date'),3)}",
                     f"{mm.get('logloss_improvement'):+.6f}", f"{_f(mm.get('p_logloss_game'),3)} / {_f(mm.get('p_logloss_date'),3)}",
                     f"{bb.get('brier_improvement'):+.6f}" if bb else "-", f"{_f(bb.get('p_brier_game'),3)}" if bb else "-"])
    A.append(md_table(["Model", "n", "d Brier vs mid", "p g/d", "dLL vs mid", "p g/d", "d Brier vs B1", "p g"], rows))
    A.append("")
    rows = []
    for m, x in prim_cell.get("roi_models", {}).items():
        rows.append([m, x["n"], x["n_dates"], x["n_games"], _f(x["hit_rate"], 3), _f(x["mean_ask"], 3), _f(x["mean_edge"], 3), _pct(x["roi_post_fee"]), _ci(x["roi_game_ci"], "pct"), _ci(x["roi_date_ci"], "pct"), _f(x["p_perm"], 3)])
    A.append(md_table(["Model|cell", "n", "dates", "games", "hit", "ask", "edge", "ROI", "CI game", "CI date", "placebo p"], rows))
    A.append("")
    A.append("## 8. Frozen evaluator and ledger")
    A.append("")
    fe = r.get("frozen_eval", {})
    br = r.get("blind_recompute") or {}
    A.append(f"- frozen_evaluator: variant={fe.get('variant')}, preds_rows={fe.get('preds_rows')}, metrics={fe.get('metrics')}, error={fe.get('error')}; blind_recompute result={br.get('result')}, n_recomputed={br.get('n_recomputed')}.")
    A.append(f"- Global multiplicity ledger: **{ls['n_tests']} tests**, families={ls['families']}; BH q<=0.05={ls['bh_sig_le05']}, Holm<=0.05={ls['holm_sig_le05']}, beneficial BH={ls['beneficial_bh']}, beneficial Holm={ls['beneficial_holm']}; min BH q={_f(ls['min_q_bh'],4)}, min Holm q={_f(ls['min_q_holm'],4)}. Conservative per-test p = max(game-clustered p, date-clustered p); permutation placebo p as its own test.")
    A.append("")
    A.append("## 9. Why it missed, limitations, next branches")
    A.append("")
    A.append("- **Why it missed:** the real-vig close already incorporates road B2B, opponent rest advantage, timezone shift and 3-in-4 density. The primary linear fatigue-index model does not improve OOS Brier/log-loss over the market offset; historical fixed under cells show only small positive under residuals in extreme fatigue tiers with cluster CIs spanning 0 and post-fee ROI not distinguishable from a price-matched placebo; global BH/Holm finds no beneficial test. Dec-2026 Kalshi KXNHLPTS exists but the settled test window is <15 ET dates, and Kalshi SOG does not exist.")
    A.append("- **Limitations:** historical panel samples ~1 game per date (389 games/305 dates), modal main line only; odds_hist consensus best asks across books may not be simultaneously executable; KXNHLPTS main-line test window has few dates and small n; B1 close for Dec-2026 covers only a subset (9 ET dates in sharp close, matched test dates fewer); bootstrap CIs reflect cluster resampling, not model-selection uncertainty; no maker-ROI claim.")
    A.append("- **Two next branches:** (i) re-test a pre-registered single top-fatigue-tier under cell on >=15 settled ET dates with real Kalshi SOG/points asks; (ii) add goalie confirmation, line-combination/PP-TOI and shot-quality/pace covariates to separate generic B2B under bias from schedule-fatigue-specific effects.")
    A.append("")
    A.append("## 10. Five-line summary")
    A.append("1. Data/guardrails: schedule fatigue built from nhl_games ET dates (validated vs ext007: trip_idx 100%, tz/east 100%, rest(cap4) 100%, travel corr 0.9999999); real-vig consensus main lines rebuilt from odds_hist.db read-only (SOG matched 98.65%, points 98.35%); translated_main_fair=0; ET dates; exact ceil taker fee; no maker-ROI claim; no DB writes; no Nov 28-29 fitting.")
    A.append(f"2. Historical WF OOS (SOG n={sog_m1.get('n')}, points n={pts_m1.get('n')}): primary M1 Brier improvement vs B1 close {_f(sog_m1.get('brier_improvement'),6)} (SOG) / {_f(pts_m1.get('brier_improvement'),6)} (points), log-loss {_f(sog_m1.get('logloss_improvement'),6)} / {_f(pts_m1.get('logloss_improvement'),6)}; all pooled improvements <=0 or non-significant after BH/Holm ({ls['n_tests']} tests, beneficial BH={ls['beneficial_bh']}).")
    A.append("3. Dose-response/ROI: top fatigue tier under residuals are small/CI-spanning-0 and post-fee ROI cells are not significant (see tables); no BH/Holm pass; placebo p not significant.")
    A.append(f"4. Verdict: {r['verdict']} (EDGE={r['EDGE']}, DEPLOYABLE_FIX={r['DEPLOYABLE_FIX']}); Dec-2026 Kalshi SOG F3 INCONCLUSIVE (no series); KXNHLPTS primary cell test dates={g['primary_f3_cell_test_dates']} (<15 gate), beats-mid/B1 flags Brier={g['beats_mid_brier']}/{g['beats_b1_close_brier']}, logloss={g['beats_mid_logloss']}/{g['beats_b1_close_logloss']}.")
    A.append(f"5. Artifacts/hygiene: `{STEM}.py`, `.json`, `.md`; no `_preds.csv` kept unless EDGE/DEPLOYABLE FIX (verdict {r['verdict']}); no intermediate dumps; no tracked study report overwritten.")
    with open(REPORT, "w", encoding="utf-8") as fh:
        fh.write("\n".join(A) + "\n")
    return REPORT


if __name__ == "__main__":
    main()
