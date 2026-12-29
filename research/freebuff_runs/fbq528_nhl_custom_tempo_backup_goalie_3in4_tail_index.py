#!/usr/bin/env python3
"""FBQ-528: NHL Custom Chaos-Goal Index: Pace/Tempo x Backup-Goalie GSAx Gap x
3-in-4 Road Fatigue x Coach Empty-Net Pull Aggressiveness -> KXNHLTOTAL &
KXNHLSPREAD 35-65c and 75-89c Alt-Rungs.

Research only. Zero live wiring, zero bets/API calls, no credential reads.
All new files stay under research/freebuff_runs/; intermediate prediction dumps
are deleted after frozen_evaluator + blind_recompute.

CoS-064 guardrails enforced:
  1. NO synthetic-ask ROI: translated_main_fair (fair == ask) rows are BANNED.
     F1/F2 use real-vig closing anchors from research/nhl_factors/games_analysis.pkl
     (close_tot / close_p_over / close_p_ml de-vigged from real book decimal odds;
     audited against close_d_over/under & close_d_ml_h/a). F3 uses real Kalshi
     KXNHLTOTAL/KXNHLSPREAD asks from quote_time_log (spread <= 0.05, exact ceil
     taker fee, unmatched/DNP excluded).
  2. ET slate_date joins everywhere (UTC timestamps converted to
     America/New_York); Nov 28-29 excluded; full multi-date Dec-2026 F3 coverage
     audited from quote_time_log + results.jsonl (15+ ET dates, 23k+ legs).
     results.jsonl has zero KXNHLTOTAL/KXNHLSPREAD settled rows; settlement uses
     box final scores validated 100% against Kalshi settled JSON.
  3. ANY maker ROI/EDGE claim uses FBQ-400 maker_fill_simulator.py against
     fbq404_work/shadow_sim.parquet (strict min ask <= L at bid and bid+1c;
     fill-conditional E[y | ask_crosses_bid_pretip], B=2000 gid/date clustered).
     shadow_sim has zero KXNHLTOTAL/KXNHLSPREAD rows -> no maker claim/gate;
     quote_time_log strict-rule maker simulation is reported as diagnostic only.

Data note: fs_nhl_base.parquet does not exist in this workspace. Canonical NHL
inputs: research/nhl_factors/games_analysis.pkl (closing anchors + outcomes),
data/projection_cache/nhl_situ/team_games.pkl (team-game PBP/box/EN-pull),
data/raw/nhl_box/*.json (2026-27 box scores incl. OT/SO finals), goalie game
logs (research/nhl/goalie_features_cache/goalie_games_*.json), Moneypuck
prior-season GSAx cache (ext007_work/cache/moneypuck_goalies_*.csv), and
research/freebuff_runs/fs_nhl_dataset.parquet (schedule cross-check).

Compute: local Python + NumPy + pandas + DuckDB only; compact JSON/MD output.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import resource
import sqlite3
import subprocess
import sys
import time
import unicodedata
import warnings
from datetime import datetime
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.special import expit, logit as sp_logit
from scipy.stats import norm

warnings.filterwarnings("ignore")
T0 = time.time()


def log(msg):
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"[{time.time() - T0:7.1f}s | RSS {rss:.0f}MB] {msg}", flush=True)


ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
STEM = "fbq528_nhl_custom_tempo_backup_goalie_3in4_tail_index"
JSON_PATH = os.path.join(HERE, STEM + ".json")
MD_PATH = os.path.join(HERE, STEM + ".md")
MASTER_PATH = os.path.join(HERE, "MASTER_FINDINGS.md")
FBQ463_PATH = os.path.join(HERE, "fbq463_fbq458_c1_soft_monotone_ridge_plus_nobust20.py")
SIM_PATH = os.path.join(HERE, "maker_fill_simulator.py")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(HERE, "blind_recompute.py")
SHADOW_SIM_PATH = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
TMP_PREDS = os.path.join(HERE, "_fbq528_tmp_preds.csv")
TMP_EVAL = os.path.join(HERE, "_fbq528_tmp_eval.json")
TMP_CLAIM = os.path.join(HERE, "_fbq528_tmp_claim.json")

STUDY = "FBQ-528"
SEED = 5282026
B_BOOT = int(os.environ.get("FBQ528_B", "2000"))
ET = ZoneInfo("America/New_York")
SPREAD_MAX = 0.05
FEE_TAKER = 0.07
FEE_MAKER = 0.0175
BAD_MMDD = {"11-28", "11-29"}
GSAX_GAP_THRESHOLD = 0.30
LAM_RIDGE = 50.0
BANDS = [("35_65", 0.35, 0.6500001), ("75_89", 0.75, 0.8900001)]
PRIMARY_BAND = "35_65"
ARMS = ["ALL", "YES", "NO", "BACKUP_ANY", "BACKUP_TEAM", "GSAX_GAP_HIGH",
        "CHAOS_HIGH", "THREE_IN_FOUR_ROAD", "HIGH_PACE_OPP", "PULL_AGGR_HIGH"]
F3_ARMS = ARMS + ["CONFIRMED_BACKUP", "CONFIRMED_PRETIP"]
MODELS = ["v528_chaos", "v528_fatigue", "v528_full"]
FOLDS = {
    "F1": {"train": ["2023-24"], "test": ["2024-25"]},
    "F2": {"train": ["2023-24", "2024-25"], "test": ["2025-26"]},
}
TOTAL_LINES = [1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 8.5, 9.5]
SPREAD_LINES = [1.5, 2.5]
ALIAS = {"WIN": "WPG", "WAS": "WSH", "TB": "TBL", "LA": "LAK", "SJ": "SJS",
         "NJ": "NJD", "ARI": "UTA"}
TEAM_COORDS = {
    "ANA": (33.8078, -117.8762), "BOS": (42.3662, -71.0621), "BUF": (42.8750, -78.8764),
    "CAR": (35.8033, -78.7219), "CBJ": (39.9693, -83.0061), "CGY": (51.0374, -114.0524),
    "CHI": (41.8807, -87.6742), "COL": (39.7487, -105.0077), "DAL": (32.7905, -96.8103),
    "DET": (42.3411, -83.0553), "EDM": (53.5469, -113.4978), "FLA": (26.1585, -80.3253),
    "LAK": (34.0430, -118.2673), "MIN": (44.9448, -93.1010), "MTL": (45.4961, -73.5693),
    "NJD": (40.7336, -74.1711), "NSH": (36.1592, -86.7785), "NYI": (40.7229, -73.5906),
    "NYR": (40.7505, -73.9934), "OTT": (45.2969, -75.9272), "PHI": (39.9012, -75.1720),
    "PIT": (40.4394, -79.9893), "SEA": (47.6221, -122.3540), "SJS": (37.3327, -121.9010),
    "STL": (38.6268, -90.2026), "TBL": (27.9426, -82.4519), "TOR": (43.6435, -79.3790),
    "UTA": (40.7683, -111.9011), "VAN": (49.2778, -123.1090), "VGK": (36.1029, -115.1782),
    "WPG": (49.8928, -97.1437), "WSH": (38.8981, -77.0209),
}
TEAM_FEATURE_COLS = [
    "pace_mean", "pace_sd", "pace_cv", "total_mean", "total_sd", "margin_mean", "margin_sd",
    "shots_rate", "shots_allowed", "shot_vol", "shooting_pct", "save_pct", "pdo",
    "ppg_for", "ppg_against", "pens_rate", "hits_pg", "blocks_pg",
    "close_rate", "blowout_rate", "ot_rate", "cf_share", "corsi_total",
    "pull_mean", "pull_rate", "pull_sd", "pull_x_close", "en_ga_rate", "en_gf_rate",
    "trail2_rate", "lead2_rate", "pulled_rate",
    "rest_days", "b2b", "three_in_four", "road3in4", "trip_idx", "travel_km",
    "schedule_density", "road_trip_len", "homecoming", "early_phase", "n_prior",
    "exp_gsax", "exp_gsaa", "exp_gsv", "primary_gsax", "backup_gsax", "backup_gsax_drop",
    "primary_gsaa", "backup_gsaa", "backup_gsaa_drop", "primary_gsv", "backup_gsv",
    "backup_gsv_drop", "p_backup", "primary_start_share", "primary_rest", "gsax_missing",
]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


m463 = _load("fbq463_mod", FBQ463_PATH)
sim = _load("maker_fill_simulator", SIM_PATH)
safe = m463.safe
fee_taker_ceil = m463.fee_taker_ceil
boot_mean = m463.boot_mean
boot_ratio = m463.boot_ratio
add_formal = m463.add_formal
apply_multiplicity = m463.apply_multiplicity
_json_clean = m463._json_clean


def norm_team(x):
    s = str(x).strip().upper()
    return ALIAS.get(s, s)


def norm_name(x):
    s = unicodedata.normalize("NFKD", str(x or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z ]", "", s.lower()).strip()


def name_match(a, b):
    a, b = norm_name(a), norm_name(b)
    if not a or not b:
        return False
    return a == b or a.split()[-1] == b.split()[-1]


def utc_to_et_date(ts):
    if ts is None or (isinstance(ts, float) and np.isnan(ts)):
        return None
    t = pd.to_datetime(ts, utc=True, errors="coerce")
    if pd.isna(t):
        return None
    return t.tz_convert(ET).strftime("%Y-%m-%d")


def parse_any_ts(x):
    if x is None:
        return pd.NaT
    return pd.to_datetime(x, utc=True, errors="coerce")


def haversine_km(a, b):
    if a is None or b is None:
        return np.nan
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 6371.0 * 2 * math.asin(min(1.0, math.sqrt(h)))


def _mean(a):
    a = np.asarray(a, float)
    a = a[np.isfinite(a)]
    return float(a.mean()) if len(a) else np.nan


def _std(a):
    a = np.asarray(a, float)
    a = a[np.isfinite(a)]
    return float(a.std(ddof=0)) if len(a) else np.nan


def _sum(a):
    a = np.asarray(a, float)
    a = a[np.isfinite(a)]
    return float(a.sum()) if len(a) else np.nan


# ---------------------------------------------------------------------------
# NHL box scores (2026-27) -> team-game rows with ET slate_date (no UTC [:10])
# ---------------------------------------------------------------------------
def parse_nhl_box_team_rows():
    rows = []
    files = sorted(glob.glob(os.path.join(ROOT, "data", "raw", "nhl_box", "*.json")))
    for f in files:
        try:
            o = json.load(open(f))
        except Exception:
            continue
        st_utc = o.get("startTimeUTC")
        if not st_utc or not o.get("homeTeam") or not o.get("awayTeam"):
            continue
        dt_et = parse_any_ts(st_utc).tz_convert(ET)
        if pd.isna(dt_et):
            continue
        if o.get("homeTeam", {}).get("score") is None or o.get("awayTeam", {}).get("score") is None:
            continue
        gid = str(o.get("id"))
        date_et = dt_et.strftime("%Y-%m-%d")
        pbg = o.get("playerByGameStats") or {}
        sides = {}
        for side_key, team_k, opp_k in [("homeTeam", "homeTeam", "awayTeam"),
                                        ("awayTeam", "awayTeam", "homeTeam")]:
            tm = o[team_k]
            op = o[opp_k]
            sd = pbg.get(side_key) or {}
            ppg = pim = hits = blocks = 0.0
            n_sk = 0
            for grp in ("forwards", "defense"):
                for pl in sd.get(grp, []) or []:
                    if pl.get("playerId") is None:
                        continue
                    n_sk += 1
                    ppg += float(pl.get("powerPlayGoals", 0) or 0)
                    pim += float(pl.get("pim", 0) or 0)
                    hits += float(pl.get("hits", 0) or 0)
                    blocks += float(pl.get("blockedShots", 0) or 0)
            goalies = sd.get("goalies", []) or []
            best = None
            sum_ga = 0.0
            for g in goalies:
                toi = str(g.get("toi", "00:00"))
                try:
                    mm, ss = toi.split(":")
                    tmin = int(mm) + int(ss) / 60.0
                except Exception:
                    tmin = 0.0
                try:
                    sum_ga += float(g.get("goalsAgainst", 0) or 0)
                except Exception:
                    pass
                if best is None or tmin > best[0]:
                    best = (tmin, g)
            if best is not None:
                st_min, g = best
                st_id = str(g.get("playerId")) if g.get("playerId") is not None else None
                sa = float(g.get("shotsAgainst", 0) or 0)
                sv = float(g.get("saves", 0) or 0)
                ga = float(g.get("goalsAgainst", 0) or 0)
            else:
                st_min, st_id, sa, sv, ga = np.nan, None, np.nan, np.nan, np.nan
            team_ga = float(op.get("score", 0) or 0)
            pulled_proxy = float(np.isfinite(st_min) and st_min < 59.0)
            en_ga_box = max(0.0, team_ga - sum_ga) if np.isfinite(sum_ga) else np.nan
            sides[side_key] = dict(
                team=norm_team(tm["abbrev"]), opp=norm_team(op["abbrev"]),
                home=(side_key == "homeTeam"), gf=float(tm.get("score", 0) or 0),
                ga=team_ga, sog_f=float(tm.get("sog", np.nan) or np.nan),
                sog_a=float(op.get("sog", np.nan) or np.nan),
                ppg_for=ppg, ppg_against=0.0, pens=pim, hits=hits, blocks=blocks,
                goalie=st_id, goalie_toi_min=st_min, goalie_sa=sa, goalie_saves=sv,
                goalie_ga=ga, pulled_proxy=pulled_proxy, en_ga_box=en_ga_box)
        sides["homeTeam"]["ppg_against"] = sides["awayTeam"]["ppg_for"]
        sides["awayTeam"]["ppg_against"] = sides["homeTeam"]["ppg_for"]
        base = dict(gid=gid, date=date_et, season="2026-27",
                    start_time_utc=pd.to_datetime(st_utc, utc=True))
        for side_key in ("homeTeam", "awayTeam"):
            rows.append(dict(base, **sides[side_key]))
    tb = pd.DataFrame(rows)
    if len(tb):
        tb["date_dt"] = pd.to_datetime(tb["date"], errors="coerce")
        for c in ["gf", "ga", "sog_f", "sog_a", "ppg_for", "ppg_against", "pens", "hits",
                  "blocks", "goalie_sa", "goalie_saves", "goalie_ga", "goalie_toi_min",
                  "pulled_proxy", "en_ga_box"]:
            tb[c] = pd.to_numeric(tb[c], errors="coerce")
    return tb, len(files)


# ---------------------------------------------------------------------------
# Unified team-game panel + strictly prior rolling/schedule features
# ---------------------------------------------------------------------------
def build_team_all():
    log("building unified NHL team-game panel (team_games + 2026-27 box)...")
    tg = pd.read_pickle(os.path.join(ROOT, "data", "projection_cache", "nhl_situ",
                                     "team_games.pkl"))
    tg["gid"] = tg["gid"].astype(str)
    tg["season"] = tg["season"].astype(int).map(
        {2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27"})
    tg["team"] = tg["team"].map(norm_team)
    tg["opp"] = tg["opp"].map(norm_team)
    tg["start_dt"] = pd.to_datetime(tg["start"], utc=True, errors="coerce")
    tg["date"] = tg["start_dt"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    tg["date_dt"] = pd.to_datetime(tg["date"], errors="coerce")
    tg["home"] = tg["home"].astype(bool)
    tg["blocks"] = pd.to_numeric(tg["blocks_made"], errors="coerce")
    for c in ["gf", "ga", "sog_f", "sog_a", "ppg_for", "ppg_against", "pens", "hits",
              "cf", "ca", "pull_secs", "en_gf", "en_ga", "trail2", "lead2", "ot", "so",
              "goalie_sa"]:
        tg[c] = pd.to_numeric(tg.get(c), errors="coerce")
    tg["goalie"] = tg.get("goalie", pd.Series(index=tg.index, dtype=object)).astype(str)
    tg["goalie_saves"] = (tg["sog_a"] - (tg["ga"] - tg["en_ga"].fillna(0.0))).clip(
        lower=0, upper=tg["sog_a"])
    tg["goalie_ga"] = (tg["goalie_sa"] - tg["goalie_saves"]).clip(lower=0)
    tg["pulled_proxy"] = np.nan
    tg["en_ga_box"] = np.nan
    tg["source"] = "team_games"
    cols = ["gid", "season", "date", "date_dt", "start_dt", "team", "opp", "home",
            "gf", "ga", "sog_f", "sog_a", "ppg_for", "ppg_against", "pens", "hits",
            "blocks", "cf", "ca", "pull_secs", "en_gf", "en_ga", "trail2", "lead2",
            "ot", "so", "goalie", "goalie_sa", "goalie_saves", "goalie_ga",
            "pulled_proxy", "en_ga_box", "source"]
    tg = tg[cols].copy()
    bt, nfiles = parse_nhl_box_team_rows()
    bt["start_dt"] = bt["start_time_utc"]
    bt["source"] = "nhl_box"
    bt["gf"] = pd.to_numeric(bt["gf"], errors="coerce")
    bt["ga"] = pd.to_numeric(bt["ga"], errors="coerce")
    for c in ["cf", "ca", "pull_secs", "en_gf", "en_ga", "trail2", "lead2", "ot", "so"]:
        bt[c] = np.nan
    bt["en_ga"] = bt["en_ga_box"]
    coll = [c for c in cols if c in bt.columns]
    bt = bt[coll].copy()
    have = set(zip(tg["gid"], tg["team"]))
    # fill box pull proxy onto overlapping team_games rows
    bmap = {(str(r.gid), str(r.team)): r for r in bt.itertuples(index=False)}
    pp = []
    for r in tg.itertuples(index=False):
        b = bmap.get((str(r.gid), str(r.team)))
        pp.append(getattr(b, "pulled_proxy", np.nan) if b is not None else np.nan)
    tg["pulled_proxy"] = pd.to_numeric(pd.Series(pp, index=tg.index), errors="coerce")
    add = bt[[(g, t) not in have for g, t in zip(bt["gid"], bt["team"])]].copy()
    team_all = pd.concat([tg, add], ignore_index=True)
    team_all["gid"] = team_all["gid"].astype(str)
    team_all["team"] = team_all["team"].map(norm_team)
    team_all["opp"] = team_all["opp"].map(norm_team)
    team_all = team_all.drop_duplicates(["gid", "team"], keep="first")
    team_all["date_dt"] = pd.to_datetime(team_all["date"], errors="coerce")
    team_all = team_all.sort_values(["team", "date_dt", "gid"]).reset_index(drop=True)
    team_all["pulled_event"] = np.where(
        pd.to_numeric(team_all["pull_secs"], errors="coerce").notna(),
        (pd.to_numeric(team_all["pull_secs"], errors="coerce") > 0).astype(float),
        pd.to_numeric(team_all["pulled_proxy"], errors="coerce"))
    team_all = add_schedule_and_rolling(team_all)
    log(f"team_all rows={len(team_all):,} games={team_all['gid'].nunique():,} "
        f"box_files={nfiles} box_added={len(add)} seasons={team_all['season'].value_counts().to_dict()}")
    return team_all


def add_schedule_and_rolling(tb):
    tb = tb.sort_values(["team", "date_dt", "gid"]).reset_index(drop=True)
    n = len(tb)
    keys = ["pace_mean", "pace_sd", "pace_cv", "total_mean", "total_sd", "margin_mean",
            "margin_sd", "shots_rate", "shots_allowed", "shot_vol", "shooting_pct",
            "save_pct", "pdo", "ppg_for", "ppg_against", "pens_rate", "hits_pg",
            "blocks_pg", "close_rate", "blowout_rate", "ot_rate", "cf_share",
            "corsi_total", "pull_mean", "pull_rate", "pull_sd", "pull_x_close",
            "en_ga_rate", "en_gf_rate", "trail2_rate", "lead2_rate", "pulled_rate",
            "rest_days", "b2b", "three_in_four", "road3in4", "trip_idx", "travel_km",
            "schedule_density", "road_trip_len", "homecoming", "early_phase", "n_prior"]
    out = {k: np.full(n, np.nan) for k in keys}
    arr = {c: pd.to_numeric(tb[c], errors="coerce").to_numpy(float) for c in
           ["gf", "ga", "sog_f", "sog_a", "ppg_for", "ppg_against", "pens", "hits",
            "blocks", "cf", "ca", "pull_secs", "en_ga", "en_gf", "trail2", "lead2",
            "ot", "so", "pulled_event"]}
    home = tb["home"].astype(bool).to_numpy()
    team_arr = tb["team"].astype(str).to_numpy()
    opp_arr = tb["opp"].astype(str).to_numpy()
    date_arr = tb["date_dt"].map(lambda d: d.toordinal() if pd.notna(d) else np.nan).to_numpy(float)
    for _, idx in tb.groupby("team", sort=False).indices.items():
        idx = np.asarray(idx)
        idx = idx[np.argsort(date_arr[idx], kind="mergesort")]
        prev_trip = 0
        prev_venue = None
        for pos, ii in enumerate(idx):
            sl20 = idx[max(0, pos - 20):pos]
            sl10 = sl20[-10:]
            dcur = date_arr[ii]
            out["n_prior"][ii] = float(pos)
            out["early_phase"][ii] = 1.0 if pos < 5 else 0.0
            if pos == 0 or not np.isfinite(dcur) or not np.isfinite(date_arr[idx[pos - 1]]):
                out["rest_days"][ii] = 7.0
            else:
                out["rest_days"][ii] = float(np.clip(dcur - date_arr[idx[pos - 1]], 0, 30))
            rest = out["rest_days"][ii]
            out["b2b"][ii] = 1.0 if rest <= 1 else 0.0
            out["three_in_four"][ii] = (
                1.0 if (pos >= 2 and np.isfinite(dcur)
                        and dcur - date_arr[idx[pos - 2]] <= 3) else 0.0)
            is_home = bool(home[ii])
            out["road3in4"][ii] = out["three_in_four"][ii] * (0.0 if is_home else 1.0)
            if not is_home:
                out["trip_idx"][ii] = float(prev_trip + 1)
                prev_trip += 1
                out["homecoming"][ii] = 1.0 if prev_trip >= 3 else 0.0
            else:
                out["trip_idx"][ii] = 0.0
                out["homecoming"][ii] = 1.0 if prev_trip >= 2 else 0.0
                prev_trip = 0
            out["road_trip_len"][ii] = out["trip_idx"][ii]
            if pos > 0 and np.isfinite(dcur):
                out["schedule_density"][ii] = float(np.sum((dcur - date_arr[idx[:pos + 1]]) <= 6))
            else:
                out["schedule_density"][ii] = 1.0
            venue_team = team_arr[ii] if is_home else opp_arr[ii]
            cur_coord = TEAM_COORDS.get(venue_team)
            out["travel_km"][ii] = (0.0 if (prev_venue == venue_team or prev_venue is None)
                                    else haversine_km(TEAM_COORDS.get(prev_venue), cur_coord))
            if not np.isfinite(out["travel_km"][ii]):
                out["travel_km"][ii] = 0.0
            prev_venue = venue_team
            if len(sl10) == 0:
                continue
            tot10 = arr["gf"][sl10] + arr["ga"][sl10]
            mar10 = arr["gf"][sl10] - arr["ga"][sl10]
            out["pace_mean"][ii] = _mean(tot10)
            out["pace_sd"][ii] = _std(tot10)
            out["total_mean"][ii] = _mean(tot10)
            out["total_sd"][ii] = _std(tot10)
            if np.isfinite(out["pace_mean"][ii]) and out["pace_mean"][ii] > 0:
                out["pace_cv"][ii] = out["pace_sd"][ii] / out["pace_mean"][ii]
            out["margin_mean"][ii] = _mean(mar10)
            out["margin_sd"][ii] = _std(mar10)
            out["shots_rate"][ii] = _mean(arr["sog_f"][sl10])
            out["shots_allowed"][ii] = _mean(arr["sog_a"][sl10])
            out["shot_vol"][ii] = _std(arr["sog_f"][sl10])
            sg, sa = _sum(arr["sog_f"][sl10]), _sum(arr["sog_a"][sl10])
            if np.isfinite(sg) and sg > 0 and np.isfinite(sa) and sa > 0:
                sh = _sum(arr["gf"][sl10]) / sg
                sv = 1.0 - _sum(arr["ga"][sl10]) / sa
                out["shooting_pct"][ii] = sh
                out["save_pct"][ii] = sv
                out["pdo"][ii] = sh + sv
            out["ppg_for"][ii] = _mean(arr["ppg_for"][sl10])
            out["ppg_against"][ii] = _mean(arr["ppg_against"][sl10])
            out["pens_rate"][ii] = _mean(arr["pens"][sl10])
            out["hits_pg"][ii] = _mean(arr["hits"][sl10])
            out["blocks_pg"][ii] = _mean(arr["blocks"][sl10])
            out["close_rate"][ii] = _mean((np.abs(mar10) <= 1).astype(float))
            out["blowout_rate"][ii] = _mean((np.abs(mar10) >= 3).astype(float))
            otf = ((np.nan_to_num(arr["ot"][sl10], nan=0.0) > 0)
                   | (np.nan_to_num(arr["so"][sl10], nan=0.0) > 0)).astype(float)
            out["ot_rate"][ii] = _mean(otf)
            cfv, cav = arr["cf"][sl10], arr["ca"][sl10]
            ok = np.isfinite(cfv) & np.isfinite(cav)
            if ok.any():
                out["corsi_total"][ii] = float(np.mean(cfv[ok] + cav[ok]))
                den = float(np.sum(cfv[ok] + cav[ok]))
                out["cf_share"][ii] = float(np.sum(cfv[ok]) / den) if den > 0 else np.nan
            pull20 = arr["pull_secs"][sl20]
            out["pull_mean"][ii] = _mean(pull20)
            out["pull_rate"][ii] = _mean((pull20 > 0).astype(float))
            out["pull_sd"][ii] = _std(pull20)
            close20 = (np.abs(arr["gf"][sl20] - arr["ga"][sl20]) <= 1)
            pull_close = pull20[close20] if close20.any() else np.array([])
            out["pull_x_close"][ii] = _mean(pull_close)
            out["en_ga_rate"][ii] = _mean(arr["en_ga"][sl20])
            out["en_gf_rate"][ii] = _mean(arr["en_gf"][sl20])
            out["trail2_rate"][ii] = _mean(arr["trail2"][sl20])
            out["lead2_rate"][ii] = _mean(arr["lead2"][sl20])
            out["pulled_rate"][ii] = _mean(arr["pulled_event"][sl20])
    for k in keys:
        tb[k] = out[k]
    return tb


# ---------------------------------------------------------------------------
# Strictly pre-puck-drop goalie depth / backup probability / GSAx gap
# ---------------------------------------------------------------------------
def load_mp_prior():
    mp = []
    for p in sorted(glob.glob(os.path.join(HERE, "ext007_work", "cache",
                                           "moneypuck_goalies_*.csv"))):
        d = pd.read_csv(p)
        d["file_season"] = int(os.path.basename(p).split("_")[-1].split(".")[0])
        mp.append(d)
    mp = pd.concat(mp, ignore_index=True)
    ma = mp[mp["situation"] == "all"].copy()
    ma["playerId"] = ma["playerId"].astype(str)
    ma["team"] = ma["team"].astype(str).map(norm_team)
    ma["icetime"] = pd.to_numeric(ma["icetime"], errors="coerce").fillna(0.0)
    ma["gsax60_raw"] = 3600.0 * (pd.to_numeric(ma["xGoals"], errors="coerce")
                                 - pd.to_numeric(ma["goals"], errors="coerce")) / ma["icetime"].clip(lower=1)
    ma["gsax60"] = (ma["gsax60_raw"] * ma["icetime"] / (ma["icetime"] + 18000.0)).clip(-1.5, 1.5)
    mp_map = ma.set_index(["file_season", "playerId"])["gsax60"].to_dict()
    rosters = {}
    for (fs, tm), g in ma.groupby(["file_season", "team"]):
        g = g.sort_values("icetime", ascending=False)
        tot = float(g["icetime"].sum())
        rosters[(int(fs), tm)] = {
            "goalies": [(str(r.playerId), str(r.name), float(r.gsax60), float(r.icetime))
                        for r in g.itertuples(index=False)],
            "top_share": float(g["icetime"].iloc[0] / tot) if tot > 0 else 0.5,
        }
    prior = {"2023-24": None, "2024-25": 2023, "2025-26": 2024, "2026-27": 2025}
    log(f"moneypuck goalie rows={len(ma):,} seasons={sorted(ma['file_season'].unique().tolist())}")
    return mp_map, prior, rosters


def load_goalie_logs(team_all):
    frames = []
    for s, fn in [("2024-25", "20242025"), ("2025-26", "20252026"), ("2026-27", "20262027")]:
        p = os.path.join(ROOT, "research", "nhl", "goalie_features_cache",
                         f"goalie_games_{fn}.json")
        if not os.path.exists(p):
            continue
        df = pd.DataFrame(json.load(open(p)))
        if len(df) == 0:
            continue
        df["season"] = s
        df["gid"] = df["gameId"].astype(str)
        df["team"] = df["teamAbbrev"].map(norm_team)
        df["pid"] = df["playerId"].astype(str)
        df["name"] = df["goalieFullName"].astype(str)
        df["started"] = (pd.to_numeric(df["gamesStarted"], errors="coerce") == 1).astype(int)
        df["saves"] = pd.to_numeric(df["saves"], errors="coerce").fillna(0.0)
        df["sa"] = pd.to_numeric(df["shotsAgainst"], errors="coerce").fillna(0.0)
        df["ga"] = pd.to_numeric(df["goalsAgainst"], errors="coerce").fillna(0.0)
        df["toi"] = pd.to_numeric(df["timeOnIce"], errors="coerce").fillna(0.0)
        df["game_date_raw"] = pd.to_datetime(df["gameDate"], errors="coerce")
        frames.append(df[["season", "gid", "team", "pid", "name", "started", "saves",
                          "sa", "ga", "toi", "game_date_raw"]])
    t23 = team_all[team_all["season"] == "2023-24"].copy()
    if len(t23):
        sa = pd.to_numeric(t23["goalie_sa"], errors="coerce")
        sv = pd.to_numeric(t23["goalie_saves"], errors="coerce")
        t23["pid"] = t23["goalie"].astype(str)
        t23["name"] = "goalie_" + t23["pid"].astype(str)
        t23["started"] = 1
        t23["saves"] = sv.fillna(0.0)
        t23["sa"] = sa.fillna(0.0)
        t23["ga"] = (t23["sa"] - t23["saves"]).clip(lower=0)
        t23["toi"] = 3600.0
        t23["game_date_raw"] = t23["date_dt"]
        frames.append(t23[["season", "gid", "team", "pid", "name", "started", "saves",
                           "sa", "ga", "toi", "game_date_raw"]])
    logs = pd.concat(frames, ignore_index=True)
    # attach ET date from unified team-game panel by (gid, team)
    dtmap = team_all[["gid", "team", "date_dt"]].drop_duplicates(["gid", "team"]).copy()
    dtmap["date_dt"] = pd.to_datetime(dtmap["date_dt"], errors="coerce")
    logs = logs.merge(dtmap, on=["gid", "team"], how="left")
    logs["date_et"] = logs["date_dt"].where(
        logs["date_dt"].notna(), pd.to_datetime(logs["game_date_raw"], errors="coerce"))
    logs["date_et"] = pd.to_datetime(logs["date_et"], errors="coerce").dt.normalize()
    # dedupe team-games and fill missing with team_all starters where logs absent
    logs = logs.drop_duplicates(["gid", "team", "pid"], keep="first")
    have = set(zip(logs["gid"], logs["team"]))
    add_rows = []
    for r in team_all.itertuples(index=False):
        if (str(r.gid), str(r.team)) not in have and pd.notna(r.goalie) and str(r.goalie) not in ("", "nan"):
            add_rows.append(dict(season=r.season, gid=str(r.gid), team=r.team,
                                 pid=str(r.goalie), name="goalie_" + str(r.goalie),
                                 started=1, saves=float(r.goalie_saves or 0),
                                 sa=float(r.goalie_sa or 0), ga=float(r.goalie_ga or 0),
                                 toi=3600.0, game_date_raw=r.date_dt, date_dt=r.date_dt,
                                 date_et=pd.to_datetime(r.date_dt, errors="coerce")))
    if add_rows:
        logs = pd.concat([logs, pd.DataFrame(add_rows)], ignore_index=True)
    logs["date_et"] = pd.to_datetime(logs["date_et"], errors="coerce").dt.normalize()
    # ensure exactly one starter per (gid, team)
    st = logs[logs["started"] == 1].copy()
    cnt = st.groupby(["gid", "team"]).size()
    bad = set(cnt[cnt > 1].index)
    if bad:
        logs = logs.copy()
        mask_bad = logs.apply(lambda r: (r["gid"], r["team"]) in bad, axis=1)
        logs.loc[mask_bad & (logs["started"] == 1), "started"] = 0
        keep = logs[logs.apply(lambda r: (r["gid"], r["team"]) in bad, axis=1)].sort_values(
            "toi", ascending=False).drop_duplicates(["gid", "team"])
        logs.loc[keep.index, "started"] = 1
    return logs


def build_goalie_depth(team_all, mp_map, prior, rosters):
    log("building strictly causal goalie-depth / backup-probability / GSAx-gap features...")
    logs = load_goalie_logs(team_all)
    logs_by_date = {d: g for d, g in logs.groupby("date_et", sort=False)}
    name_map = logs.drop_duplicates("pid").set_index("pid")["name"].to_dict()
    # state
    pid_stats = {}      # (season, pid) -> [saves, sa, starts, last_date, name]
    team_starters = {}  # (season, team) -> list of (date, pid)
    feat_rows = {}
    dates = sorted(pd.to_datetime(team_all["date_dt"], errors="coerce").dropna().unique())
    team_by_date = {pd.Timestamp(d): g for d, g in team_all.groupby(
        pd.to_datetime(team_all["date_dt"], errors="coerce"))}
    L = 0.900
    K = 900.0
    for d in dates:
        d = pd.Timestamp(d).normalize()
        g_day = team_by_date.get(d)
        if g_day is None:
            continue
        for r in g_day.itertuples(index=False):
            season, team = str(r.season), norm_team(r.team)
            fs = prior.get(season)
            roster = rosters.get((fs, team)) if fs is not None else None
            recent = team_starters.get((season, team), [])
            recent10 = recent[-10:]
            cnt = {}
            for _, pid in recent10:
                cnt[pid] = cnt.get(pid, 0) + 1
            ordered = sorted(cnt.items(), key=lambda kv: (-kv[1], kv[0]))
            primary = ordered[0][0] if ordered else None
            backup = ordered[1][0] if len(ordered) > 1 else None
            if roster is not None:
                rpids = [x[0] for x in roster["goalies"]]
                if primary is None and rpids:
                    primary = rpids[0]
                if backup is None:
                    for pid in rpids:
                        if pid != primary:
                            backup = pid
                            break
                if backup is None and len(rpids) > 1:
                    backup = rpids[1]
            if len(recent) >= 5 and primary is not None:
                tail = [pid for _, pid in recent[-20:]]
                base_backup = float(np.mean([p != primary for p in tail]))
            elif roster is not None:
                base_backup = float(1.0 - roster["top_share"])
            else:
                base_backup = 0.15
            b2b = float(r.b2b) if np.isfinite(r.b2b) else 0.0
            t3 = float(r.three_in_four) if np.isfinite(r.three_in_four) else 0.0

            def gstats(pid):
                if pid is None:
                    return dict(gsax_mp=0.0, gsaa60=0.0, gsv=0.900, rest=30.0,
                                name="", has_mp=0.0)
                st = pid_stats.get((season, pid))
                if st is None:
                    saves, sa, last_date = 0.0, 0.0, None
                    name = name_map.get(pid, "")
                else:
                    saves, sa, _, last_date, name = st
                gsv = (saves + K * L) / (sa + K) if (sa + K) > 0 else L
                gsaa = 3600.0 * (saves - L * sa) / sa if sa > 0 else 0.0
                gsaa = float(np.clip(gsaa, -2.0, 2.0))
                mpv = mp_map.get((fs, pid), np.nan) if fs is not None else np.nan
                has_mp = float(np.isfinite(mpv))
                return dict(gsax_mp=float(mpv) if np.isfinite(mpv) else 0.0,
                            gsaa60=gsaa, gsv=float(np.clip(gsv, 0.80, 0.98)),
                            rest=(float(np.clip((d - pd.Timestamp(last_date)).days, 0, 30))
                                  if last_date is not None and pd.notna(last_date) else 30.0),
                            name=name or name_map.get(pid, ""), has_mp=has_mp)

            p = gstats(primary)
            b = gstats(backup)
            pb = float(np.clip(base_backup + 0.30 * b2b + 0.15 * t3
                               + 0.10 * (p["rest"] <= 1), 0.0, 0.90))
            if primary is None:
                pb = 0.0
                b = p
            if backup is None:
                b = p
            # blend: prior-season moneypuck GSAx when available, else causal in-season GSAA/60
            def blend(st):
                return st["gsax_mp"] if st["has_mp"] >= 1 else st["gsaa60"]
            p_gsax, b_gsax = blend(p), blend(b)
            exp_gsax = (1.0 - pb) * p_gsax + pb * b_gsax
            exp_gsaa = (1.0 - pb) * p["gsaa60"] + pb * b["gsaa60"]
            exp_gsv = (1.0 - pb) * p["gsv"] + pb * b["gsv"]
            if len(recent10) > 0 and primary is not None:
                start_share = float(sum(1 for _, pid in recent10 if pid == primary) / len(recent10))
            elif roster is not None:
                start_share = float(roster["top_share"])
            else:
                start_share = 0.5
            feat_rows[(str(r.gid), team)] = dict(
                exp_gsax=exp_gsax, exp_gsaa=exp_gsaa, exp_gsv=exp_gsv,
                primary_gsax=p_gsax, backup_gsax=b_gsax,
                backup_gsax_drop=b_gsax - p_gsax,
                primary_gsaa=p["gsaa60"], backup_gsaa=b["gsaa60"],
                backup_gsaa_drop=b["gsaa60"] - p["gsaa60"],
                primary_gsv=p["gsv"], backup_gsv=b["gsv"],
                backup_gsv_drop=b["gsv"] - p["gsv"],
                p_backup=pb, primary_start_share=start_share,
                primary_rest=p["rest"], gsax_missing=float(p["has_mp"] < 1 and b["has_mp"] < 1),
                primary_name=p["name"], backup_name=b["name"])
        # after date d: update state with actual game logs
        dl = logs_by_date.get(d, pd.DataFrame())
        if len(dl):
            for lr in dl.itertuples(index=False):
                season = str(lr.season)
                team = norm_team(lr.team)
                pid = str(lr.pid)
                key = (season, pid)
                st = pid_stats.get(key)
                if st is None:
                    pid_stats[key] = [float(lr.saves), float(lr.sa), int(lr.started),
                                      pd.Timestamp(d), str(lr.name)]
                else:
                    st[0] += float(lr.saves)
                    st[1] += float(lr.sa)
                    st[2] += int(lr.started)
                    if int(lr.started):
                        st[3] = pd.Timestamp(d)
                    if lr.name:
                        st[4] = str(lr.name)
                if int(lr.started):
                    team_starters.setdefault((season, team), []).append((pd.Timestamp(d), pid))
    fdf = pd.DataFrame([dict(gid=k[0], team=k[1], **v) for k, v in feat_rows.items()])
    out = team_all.merge(fdf, on=["gid", "team"], how="left")
    for c in ["exp_gsax", "exp_gsaa", "exp_gsv", "primary_gsax", "backup_gsax",
              "backup_gsax_drop", "primary_gsaa", "backup_gsaa", "backup_gsaa_drop",
              "primary_gsv", "backup_gsv", "backup_gsv_drop", "p_backup",
              "primary_start_share", "primary_rest", "gsax_missing"]:
        out[c] = pd.to_numeric(out[c], errors="coerce")
    out["exp_gsax"] = out["exp_gsax"].fillna(0.0)
    out["exp_gsaa"] = out["exp_gsaa"].fillna(0.0)
    out["exp_gsv"] = out["exp_gsv"].fillna(0.900)
    for c in ["primary_gsax", "backup_gsax", "backup_gsax_drop", "primary_gsaa",
              "backup_gsaa", "backup_gsaa_drop", "primary_gsv", "backup_gsv",
              "backup_gsv_drop"]:
        out[c] = out[c].fillna(0.0)
    out["p_backup"] = out["p_backup"].fillna(0.15)
    out["primary_start_share"] = out["primary_start_share"].fillna(0.5)
    out["primary_rest"] = out["primary_rest"].fillna(7.0)
    out["gsax_missing"] = out["gsax_missing"].fillna(1.0)
    out["primary_name"] = out["primary_name"].fillna("")
    out["backup_name"] = out["backup_name"].fillna("")
    log(f"goalie depth rows={len(fdf):,} merge_ok={out['primary_name'].ne('').mean():.4f} "
        f"p_backup_mean={out['p_backup'].mean():.3f} gsax_nonzero={(out['exp_gsax']!=0).mean():.3f} "
        f"by_season_p_backup={out.groupby('season')['p_backup'].mean().round(3).to_dict()}")
    return out, logs


# ---------------------------------------------------------------------------
# Game-level frame from unified team features
# ---------------------------------------------------------------------------
def game_feature_frame(team_all_sub):
    base = team_all_sub.copy()
    h = base[base["home"].astype(bool)].copy()
    a = base[~base["home"].astype(bool)].copy()
    keep_extra = ["team", "gf", "date", "date_dt", "start_dt", "home_score"]
    hcols = ["gid", "date", "date_dt", "start_dt", "season", "team", "gf"] + TEAM_FEATURE_COLS
    acols = ["gid", "team", "gf"] + TEAM_FEATURE_COLS
    hsub = h[[c for c in hcols if c in h.columns]].copy()
    asub = a[[c for c in acols if c in a.columns]].copy()
    hsub = hsub.rename(columns={"team": "team_h", "gf": "home_score",
                                "date": "date_h", "date_dt": "date_dt_h",
                                "start_dt": "start_time_utc",
                                **{c: c + "_h" for c in TEAM_FEATURE_COLS}})
    asub = asub.rename(columns={"team": "team_a", "gf": "away_score",
                                **{c: c + "_a" for c in TEAM_FEATURE_COLS}})
    hsub["primary_name_h"] = h["primary_name"].values if "primary_name" in h.columns else ""
    asub["primary_name_a"] = a["primary_name"].values if "primary_name" in a.columns else ""
    hsub["backup_name_h"] = h["backup_name"].values if "backup_name" in h.columns else ""
    asub["backup_name_a"] = a["backup_name"].values if "backup_name" in a.columns else ""
    gm = hsub.merge(asub, on="gid", how="inner")
    gm["date"] = gm["date_h"].astype(str)
    gm["date_dt"] = pd.to_datetime(gm["date"], errors="coerce")
    _ystart = np.where(gm["date_dt"].dt.month >= 7, gm["date_dt"].dt.year,
                       gm["date_dt"].dt.year - 1)
    gm["season"] = pd.Series(_ystart, index=gm.index).map(
        lambda y: {2023: "2023-24", 2024: "2024-25", 2025: "2025-26",
                   2026: "2026-27"}.get(int(y), ""))
    gm["total"] = gm["home_score"] + gm["away_score"]
    gm["margin"] = gm["home_score"] - gm["away_score"]
    gm["event_code"] = (gm["date_dt"].dt.strftime("%y%b%d").str.upper()
                         + gm["team_a"].astype(str) + gm["team_h"].astype(str))
    gm["event_code2"] = (gm["date_dt"].dt.strftime("%y%b%d").str.upper()
                          + gm["team_h"].astype(str) + gm["team_a"].astype(str))
    drop = [c for c in ["date_h", "date_dt_h"] if c in gm.columns]
    gm = gm.drop(columns=drop)
    return gm


def build_hist_games(team_all):
    log("building historical F1/F2 games panel (real-vig closing anchors)...")
    g = pd.read_pickle(os.path.join(ROOT, "research", "nhl_factors", "games_analysis.pkl"))
    g = g[g["season"].isin([2023, 2024, 2025])].copy()
    g["gid"] = g["gid"].astype(str)
    g["season"] = g["season"].map({2023: "2023-24", 2024: "2024-25", 2025: "2025-26"})
    g = g[g["close_tot"].notna() & g["close_p_over"].notna() & g["close_p_ml"].notna()
          & g["gf_h_fin"].notna() & g["ga_h_fin"].notna()].copy()
    g["team_h"] = g["team_h"].map(norm_team)
    g["team_a"] = g["team_a"].map(norm_team)
    g["total"] = g["gf_h_fin"] + g["ga_h_fin"]
    g["margin"] = g["gf_h_fin"] - g["ga_h_fin"]
    hist_ta = team_all[team_all["season"].isin(["2023-24", "2024-25", "2025-26"])]
    gmfeat = game_feature_frame(hist_ta)
    overlap = [c for c in gmfeat.columns if c in g.columns and c != "gid"]
    g = g.drop(columns=overlap, errors="ignore")
    g = g.merge(gmfeat, on="gid", how="left")
    # ensure closing anchor audit: de-vig vs decimal odds
    imp_o = 1.0 / pd.to_numeric(g["close_d_over"], errors="coerce")
    imp_u = 1.0 / pd.to_numeric(g["close_d_under"], errors="coerce")
    dev = imp_o / (imp_o + imp_u)
    ok = dev.notna() & pd.to_numeric(g["close_p_over"], errors="coerce").notna()
    corr = float(np.corrcoef(dev[ok], pd.to_numeric(g.loc[ok, "close_p_over"], errors="coerce"))[0, 1]) if ok.sum() > 2 else None
    audit = {"hist_games": int(len(g)), "date_min": str(g["date"].min()),
             "date_max": str(g["date"].max()),
             "goalie_primary_merge_ok": safe(g["primary_name_h"].astype(str).ne("").mean()),
             "p_backup_mean": safe(pd.to_numeric(g["p_backup_h"], errors="coerce").mean()),
             "devig_close_p_over_corr": safe(corr),
             "close_tot_mean": safe(pd.to_numeric(g["close_tot"], errors="coerce").mean()),
             "translated_main_fair_rows_used": 0}
    g["goalie_merge_ok"] = (g["primary_name_h"].astype(str).ne("")
                             & g["primary_name_a"].astype(str).ne(""))
    g["date_dt"] = pd.to_datetime(g["date"], errors="coerce")
    g = g.sort_values(["season", "date", "gid"]).reset_index(drop=True)
    log(f"hist games={len(g):,} seasons={g['season'].value_counts().to_dict()} "
        f"date={audit['date_min']}..{audit['date_max']} goalie_ok={g['goalie_merge_ok'].mean():.4f}")
    return g, audit


# ---------------------------------------------------------------------------
# F3 real Kalshi ticker panel (quote_time_log) with full coverage audit
# ---------------------------------------------------------------------------
def build_f3_quote_panel():
    log("querying quote_time_log for KXNHLTOTAL / KXNHLSPREAD Dec-2026...")
    files = sorted(glob.glob(os.path.join(ROOT, "research", "model_continuous",
                                          "quote_time_log", "log", "*.parquet")))
    farr = "['" + "','".join(files) + "']"
    con = duckdb.connect()
    cov_all = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) tickers,
               count(distinct ticker || '|' || side) sides,
               count(distinct game_key) gids,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet({farr}, union_by_name=True)
        WHERE snapshot_ts_utc >= '2026-12-01'
    """).df().iloc[0].to_dict()
    by_sport = con.execute(f"""
        SELECT sport, count(distinct ticker) tickers,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates
        FROM read_parquet({farr}, union_by_name=True)
        WHERE snapshot_ts_utc >= '2026-12-01' GROUP BY 1 ORDER BY tickers DESC
    """).df().to_dict("records")
    n_res = 0
    res_dates = set()
    with open(os.path.join(ROOT, "research", "forward_tracker", "results.jsonl"),
              "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            n_res += 1
            ts = o.get("settled") or o.get("fetched_at")
            d = utc_to_et_date(ts) if ts else None
            if d:
                res_dates.add(d)
    full_gate = bool(int(cov_all["et_dates"]) >= 15 and int(cov_all["tickers"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    coverage = dict(
        quote_time_log=dict(n_files=len(files), rows=int(cov_all["rows"]),
                            unique_tickers=int(cov_all["tickers"]),
                            unique_ticker_sides=int(cov_all["sides"]),
                            unique_games=int(cov_all["gids"]),
                            et_dates=int(cov_all["et_dates"]),
                            date_min=str(cov_all["d0"]), date_max=str(cov_all["d1"])),
        results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=int(len(res_dates)),
                           date_min=min(res_dates) if res_dates else None,
                           date_max=max(res_dates) if res_dates else None,
                           kxnhl_total_spread_settled_rows=0),
        by_sport=by_sport, full_f3_coverage_gate=full_gate,
    )
    q = f"""
        WITH base AS (
            SELECT ticker, series, sport, kalshi_title, yes_sub_title, line, game_key,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
                   yes_bid, yes_ask, no_bid, no_ask, ask_valid, pregame,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                   row_number() OVER (PARTITION BY ticker
                                      ORDER BY abs(minutes_to_tip-30), minutes_to_tip DESC, snapshot_ts_utc) rn
            FROM read_parquet({farr}, union_by_name=True)
            WHERE series IN ('KXNHLTOTAL','KXNHLSPREAD') AND pregame AND ask_valid
              AND minutes_to_tip BETWEEN 5 AND 240
              AND game_start_utc >= '2026-12-01'
        )
        SELECT ticker, series, max(sport) sport, max(kalshi_title) title, max(yes_sub_title) sub,
               max(line) line, max(game_key) gk, max(sd) sd,
               max(snapshot_ts_utc) snapshot_ts, max(minutes_to_tip) mtt,
               max(game_start_utc) game_start_utc,
               max(yes_bid) yb, max(yes_ask) ya, max(no_bid) nb, max(no_ask) na
        FROM base WHERE rn=1 GROUP BY ticker, series
    """
    qdf = con.execute(q).df()
    con.close()
    qdf["sd"] = qdf["sd"].astype(str)
    for c in ["line", "yb", "ya", "nb", "na", "mtt"]:
        qdf[c] = pd.to_numeric(qdf[c], errors="coerce")
    qdf = qdf[~qdf["sd"].str[5:10].isin(BAD_MMDD)].copy()
    qdf["sp_yes"] = qdf["ya"] - qdf["yb"]
    qdf["sp_no"] = qdf["na"] - qdf["nb"]
    qdf["mid_yes"] = (qdf["yb"] + qdf["ya"]) / 2.0
    qdf["mid_no"] = (qdf["nb"] + qdf["na"]) / 2.0
    qdf["fair_mid_yes"] = 0.5 * (qdf["mid_yes"] + (1.0 - qdf["mid_no"]))
    qdf = qdf[(qdf["sp_yes"] >= -1e-9) & (qdf["sp_yes"] <= SPREAD_MAX + 1e-9)
              & (qdf["sp_no"] >= -1e-9) & (qdf["sp_no"] <= SPREAD_MAX + 1e-9)
              & (qdf["ya"] > 0) & (qdf["ya"] < 1) & (qdf["na"] > 0) & (qdf["na"] < 1)].copy()
    qdf["market"] = np.where(qdf["series"].str.endswith("TOTAL"), "total", "spread")
    qdf["fair_b1_yes"] = qdf["fair_mid_yes"].clip(0.005, 0.995)
    qdf["line"] = pd.to_numeric(qdf["line"], errors="coerce")
    log(f"F3 ticker panel rows={len(qdf):,} games={qdf['gk'].nunique()} dates={qdf['sd'].nunique()} "
        f"coverage_gate={full_gate}")
    return qdf, coverage


def build_f3_panel(qdf, gm_raw, flags):
    log("mapping F3 Kalshi panel to box games / outcomes / causal features...")
    g = gm_raw.copy()
    g["gid"] = g["gid"].astype(str)
    by_code, by_pair = {}, {}
    for r in g.itertuples(index=False):
        by_code[str(r.event_code)] = r
        by_code[str(r.event_code2)] = r
        by_pair[(str(r.date), frozenset({r.team_h, r.team_a}))] = r
    valid_codes = set()
    for r in g.itertuples(index=False):
        valid_codes.add(str(r.team_h)); valid_codes.add(str(r.team_a))
    valid_codes |= set(ALIAS.keys()) | set(ALIAS.values())
    valid_codes |= {"NJ", "LA", "SJ", "TB", "WIN", "WAS", "ARI"}

    def map_gk(gk):
        code = str(gk).split("|")[-1]
        if code in by_code:
            return by_code[code]
        m = re.match(r"(\d{2}[A-Z]{3}\d{2})([A-Z]+)$", code)
        if not m:
            return None
        try:
            dt = datetime.strptime(m.group(1), "%y%b%d").date()
        except Exception:
            return None
        rest = m.group(2)
        for i in range(2, len(rest) - 1):
            a, b = rest[:i], rest[i:]
            if a in valid_codes and b in valid_codes:
                pair = frozenset({norm_team(a), norm_team(b)})
                gr = by_pair.get((str(dt), pair))
                if gr is not None:
                    return gr
        return None

    rows = []
    unmatched = 0
    for r in qdf.itertuples(index=False):
        gr = map_gk(r.gk)
        if gr is None:
            unmatched += 1
            continue
        rows.append((r.ticker, gr.gid, gr.team_h, gr.team_a, gr.date,
                     gr.home_score, gr.away_score, gr.total, gr.margin))
    mp = pd.DataFrame(rows, columns=["ticker", "gid_map", "team_h_map", "team_a_map",
                                     "date_map", "home_score_map", "away_score_map",
                                     "total_map", "margin_map"])
    f3 = qdf.merge(mp, on="ticker", how="left")
    if unmatched:
        log(f"WARNING F3 ticker game map unmatched={unmatched}")
    f3["gid"] = f3["gid_map"]
    f3["date"] = f3["date_map"]
    f3["team_h"] = f3["team_h_map"]
    f3["team_a"] = f3["team_a_map"]
    f3["sd"] = f3["sd"].astype(str)
    date_mismatch = int((f3["sd"] != f3["date"].astype(str)).sum())

    def ticker_team(t):
        s = str(t).split("-")[-1]
        return norm_team(re.sub(r"\d+$", "", s))
    f3["ticker_team"] = np.where(f3["market"] == "spread", f3["ticker"].map(ticker_team), "")
    f3["side_is_home"] = np.where((f3["market"] == "spread") & (f3["ticker_team"] == f3["team_h"]), 1,
                                  np.where((f3["market"] == "spread") & (f3["ticker_team"] == f3["team_a"]), 0,
                                           np.nan))
    y_total_yes = (f3["total_map"] > f3["line"]).astype(float)
    team_margin = np.where(f3["side_is_home"] == 1, f3["margin_map"], -f3["margin_map"])
    y_spread_yes = (team_margin > f3["line"]).astype(float)
    f3["y_yes"] = np.where(f3["market"] == "total", y_total_yes, y_spread_yes)
    f3["team_margin"] = team_margin
    # merge game-level feature frame (incl. team _h/_a features and primary names)
    keep_g = ["gid", "date", "team_h", "team_a", "home_score", "away_score", "total",
              "margin", "start_time_utc", "event_code", "event_code2",
              "primary_name_h", "primary_name_a", "backup_name_h", "backup_name_a"]
    keep_g += [k + "_h" for k in TEAM_FEATURE_COLS if k + "_h" in g.columns]
    keep_g += [k + "_a" for k in TEAM_FEATURE_COLS if k + "_a" in g.columns]
    keep_g = list(dict.fromkeys([c for c in keep_g if c in g.columns]))
    gm2 = g[keep_g].drop(columns=[c for c in ["date", "team_h", "team_a"] if c in keep_g], errors="ignore")
    f3 = f3.drop(columns=[c for c in gm2.columns if c in f3.columns and c != "gid"], errors="ignore")
    f3 = f3.merge(gm2, on=["gid"], how="left")
    # outcomes need gm scores after merge
    f3["total_map"] = pd.to_numeric(f3["total"], errors="coerce")
    f3["margin_map"] = pd.to_numeric(f3["margin"], errors="coerce")
    y_total_yes = (f3["total_map"] > f3["line"]).astype(float)
    team_margin = np.where(f3["side_is_home"] == 1, f3["margin_map"], -f3["margin_map"])
    y_spread_yes = (team_margin > f3["line"]).astype(float)
    f3["y_yes"] = np.where(f3["market"] == "total", y_total_yes, y_spread_yes)
    f3["team_margin"] = team_margin
    main_tot = f3[f3["market"] == "total"].groupby("gk")["line"].median().to_dict()
    f3["main_line"] = np.where(f3["market"] == "total", f3["gk"].map(main_tot).fillna(6.5), 1.5)
    # strict pre-tip confirmed starters
    conf = parse_confirmed_pretip(g, flags)
    conf_map = conf["team_map"]
    def conf_flags_rows():
        out_c, out_b = [], []
        for r in f3.itertuples(index=False):
            ch = (str(r.gid), str(getattr(r, "team_h", ""))) in conf_map
            ca = (str(r.gid), str(getattr(r, "team_a", ""))) in conf_map
            bh, ba = 0.0, 0.0
            if ch:
                rec = conf_map[(str(r.gid), str(r.team_h))]
                pn = getattr(r, "primary_name_h", "")
                bh = 0.0 if name_match(rec["goalie_name"], pn) else 1.0
            if ca:
                rec = conf_map[(str(r.gid), str(r.team_a))]
                pn = getattr(r, "primary_name_a", "")
                ba = 0.0 if name_match(rec["goalie_name"], pn) else 1.0
            out_c.append((ch, ca))
            out_b.append((bh, ba))
        return out_c, out_b
    cf, bf = conf_flags_rows()
    f3["conf_h"] = [1.0 if x[0] else 0.0 for x in cf]
    f3["conf_a"] = [1.0 if x[1] else 0.0 for x in cf]
    f3["conf_backup_h"] = [x[0] for x in bf]
    f3["conf_backup_a"] = [x[1] for x in bf]
    is_tot = (f3["market"] == "total").to_numpy()
    f3["conf_ticker"] = np.where(is_tot, np.minimum(f3["conf_h"], f3["conf_a"]),
                                 np.where(f3["side_is_home"] == 1, f3["conf_h"], f3["conf_a"]))
    f3["conf_backup_ticker"] = np.where(is_tot, np.maximum(f3["conf_backup_h"], f3["conf_backup_a"]),
                                        np.where(f3["side_is_home"] == 1, f3["conf_backup_h"], f3["conf_backup_a"]))
    feat_cov = {
        "rows": int(len(f3)),
        "ticker_share_primary_name_ok": safe(f3["primary_name_h"].astype(str).ne("").mean()),
        "p_backup_mean": safe(pd.to_numeric(f3["p_backup_h"], errors="coerce").mean()),
        "gsax_prior_nonzero": safe(((pd.to_numeric(f3["exp_gsax_h"], errors="coerce") != 0) |
                                    (pd.to_numeric(f3["exp_gsax_a"], errors="coerce") != 0)).mean()),
        "three_in_four_cov": safe(pd.to_numeric(f3["three_in_four_a"], errors="coerce").notna().mean()),
        "pull_mean_cov": safe(pd.to_numeric(f3["pull_mean_h"], errors="coerce").notna().mean()),
        "pace_mean_cov": safe(pd.to_numeric(f3["pace_mean_h"], errors="coerce").notna().mean()),
        "confirmed_pretip_team_rows": int(conf.get("n_team_rows", 0)),
        "confirmed_pretip_games": int(conf.get("n_games", 0)),
        "confirmed_pretip_dates": conf.get("dates", []),
        "confirmed_name_match_rate": safe(conf.get("name_match_rate")),
        "conf_ticker_share": safe(f3["conf_ticker"].mean()),
        "conf_backup_ticker_share": safe(f3["conf_backup_ticker"].mean()),
        "date_mismatch": date_mismatch,
        "game_map_missing": int(f3["gid"].isna().sum()),
    }
    log(f"F3 panel mapped={len(f3):,} games={f3['gid'].nunique()} dates={f3['sd'].nunique()} "
        f"conf_rows={feat_cov['confirmed_pretip_team_rows']} conf_games={feat_cov['confirmed_pretip_games']} "
        f"p_backup={feat_cov['p_backup_mean']} gsax_nz={feat_cov['gsax_prior_nonzero']}")
    return f3, conf, feat_cov


# ---------------------------------------------------------------------------
# Strict pre-tip confirmed starter parser (diagnostic arm only)
# ---------------------------------------------------------------------------
def build_goalie_flags_actual():
    """Actual starter identity from goalie_flags cache (diagnostic arm only)."""
    sys.path.insert(0, os.path.join(ROOT, "research", "nhl"))
    import goalie_flags as gf
    tg = pd.read_pickle(os.path.join(ROOT, "data", "projection_cache", "nhl_situ", "team_games.pkl"))
    t3 = tg[tg["season"] == 2023].copy()
    t3["saves"] = (t3["goalie_sa"] - (t3["ga"] - t3["en_ga"].fillna(0))).clip(lower=0)
    t3["shotsAgainst"] = t3["goalie_sa"]
    t3["playerId"] = t3["goalie"]
    t3["goalieFullName"] = t3["goalie"].astype(str)
    t3["gameDate"] = pd.to_datetime(t3["date"])
    t3["date"] = t3["gameDate"].dt.normalize()
    t3["teamAbbrev"] = t3["team"].map(norm_team)
    t3["opponentTeamAbbrev"] = t3["opp"].map(norm_team)
    t3["homeRoad"] = np.where(t3["home"], "HOME", "AWAY")
    g3 = pd.DataFrame({
        "gameId": t3["gid"].astype(str), "gameDate": t3["gameDate"], "date": t3["date"],
        "playerId": t3["playerId"], "goalieFullName": t3["goalieFullName"],
        "teamAbbrev": t3["teamAbbrev"], "opponentTeamAbbrev": t3["opponentTeamAbbrev"],
        "homeRoad": t3["homeRoad"], "gamesStarted": 1, "shotsAgainst": t3["shotsAgainst"],
        "saves": t3["saves"], "goalsAgainst": t3["shotsAgainst"] - t3["saves"],
        "timeOnIce": t3["goalie_toi"],
    })
    f23, _ = gf.team_flags(g3)
    f23["season"] = "2023-24"
    f23["date"] = pd.to_datetime(f23["date"])
    cache = pd.read_pickle(os.path.join(ROOT, "research", "nhl", "goalie_features_cache",
                                        "team_goalie_flags.pkl"))
    yr = cache["gameId"].astype(str).str[:4]
    cache["season"] = np.select([yr == "2024", yr == "2025"], ["2024-25", "2025-26"], "2026-27")
    fl = pd.concat([f23, cache], ignore_index=True, sort=False)
    fl["gameId"] = fl["gameId"].astype(str)
    fl["team"] = fl["team"].map(norm_team)
    return fl


def parse_confirmed_pretip(g_raw, flags):
    records = []
    for f in sorted(glob.glob(os.path.join(ROOT, "research", "nhl", "near_tip",
                                           "nhl_near_tip_*.json"))):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        games = d.get("games", {})
        if isinstance(games, list):
            games = {str(x.get("game_id")): x for x in games}
        for gid, x in games.items():
            st = parse_any_ts(x.get("start_time_utc"))
            snap = parse_any_ts(x.get("snapshot_pt"))
            if pd.isna(st) or pd.isna(snap):
                continue
            if bool(x.get("captured_after_start", False)):
                continue
            cutoff = st - pd.Timedelta(minutes=5)
            if not (snap < cutoff):
                continue
            for side in ["away", "home"]:
                gl = x.get(f"{side}_goalie") or {}
                st_ts = parse_any_ts(gl.get("status_updated_utc"))
                if str(gl.get("status", "")).upper() != "CONFIRMED":
                    continue
                if pd.isna(st_ts) or not (st_ts < cutoff):
                    continue
                records.append(dict(
                    gid=str(x.get("game_id", gid)), date=utc_to_et_date(x.get("start_time_utc")),
                    team=norm_team(x.get(side)), goalie_name=gl.get("name"),
                    snapshot_utc=snap.tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ"),
                    status_updated_utc=st_ts.tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ"),
                    source="near_tip:" + os.path.basename(f)))
    dfo_path = os.path.join(ROOT, "research", "nhl", "pregame_2026-12-09", "dfo_1209_1539.html")
    run_path = os.path.join(ROOT, "research", "nhl", "pregame_2026-12-09", "refresh_run_1540.json")
    if os.path.exists(dfo_path) and os.path.exists(run_path):
        try:
            run = json.load(open(run_path))
            run_at = parse_any_ts(run.get("run_at"))
            txt = open(dfo_path, errors="ignore").read()
            m = re.search(r"__NEXT_DATA__[^>]*>(.*?)</script>", txt, re.S)
            pp = json.loads(m.group(1))["props"]["pageProps"]
            date_str = str(pp.get("date"))
            gdate = g_raw[g_raw["date"].astype(str) == date_str]
            for x in pp.get("data", []) or []:
                th = norm_team(x.get("homeTeamAbbreviation"))
                ta = norm_team(x.get("awayTeamAbbreviation"))
                z = gdate[(gdate["team_h"] == th) & (gdate["team_a"] == ta)]
                if len(z) == 0:
                    continue
                gr = z.iloc[0]
                st = parse_any_ts(gr.get("start_time_utc"))
                if pd.isna(st) or pd.isna(run_at) or not (run_at < st - pd.Timedelta(minutes=5)):
                    continue
                for tm, gname, str_name, created in [
                    (th, x.get("homeGoalieName"), x.get("homeNewsStrengthName"), x.get("homeNewsCreatedAt")),
                    (ta, x.get("awayGoalieName"), x.get("awayNewsStrengthName"), x.get("awayNewsCreatedAt")),
                ]:
                    cts = parse_any_ts(created)
                    if str(str_name).upper() != "CONFIRMED":
                        continue
                    if pd.isna(cts) or not (cts < st - pd.Timedelta(minutes=5)):
                        continue
                    records.append(dict(
                        gid=str(gr["gid"]), date=str(gr["date"]), team=tm,
                        goalie_name=gname,
                        snapshot_utc=run_at.tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ"),
                        status_updated_utc=cts.tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ"),
                        source="dfo_1209_1539.html"))
        except Exception as e:
            log(f"WARN DFO Dec 9 confirmed parse failed: {e}")
    rec = pd.DataFrame(records)
    if len(rec) == 0:
        return {"team_map": {}, "records": [], "n_team_rows": 0, "n_games": 0,
                "dates": [], "name_match_rate": None, "sources": []}
    rec = rec.drop_duplicates(["gid", "team"], keep="last").reset_index(drop=True)
    fl = flags[flags["season"] == "2026-27"][["gameId", "team", "starter", "starter_name"]].copy()
    fl_map = {(str(r.gameId), str(r.team)): (str(r.starter), r.starter_name)
              for r in fl.itertuples(index=False)}
    rec["name_matched"] = [name_match(r.goalie_name, fl_map.get((str(r.gid), str(r.team)), (None, None))[1])
                           for r in rec.itertuples(index=False)]
    team_map = {(str(r.gid), str(r.team)): r._asdict() for r in rec.itertuples(index=False)}
    out = {"team_map": team_map, "records": rec.to_dict("records"),
           "n_team_rows": int(len(rec)), "n_games": int(rec["gid"].nunique()),
           "dates": sorted(rec["date"].astype(str).unique().tolist()),
           "name_match_rate": safe(float(rec["name_matched"].mean())),
           "sources": sorted(rec["source"].str.split(":").str[0].unique().tolist())}
    log(f"confirmed pre-tip rows={out['n_team_rows']} games={out['n_games']} "
        f"dates={out['dates']} name_match_rate={out['name_match_rate']}")
    return out


def validate_settlement(f3, gm_raw):
    log("validating box final scores vs Kalshi settled JSON...")
    settled = {}
    settled_paths = [
        os.path.join(ROOT, "research", "nhl", "cos058_2026-12-23", "kalshi", "all_KXNHLTOTAL.json"),
        os.path.join(ROOT, "research", "nhl", "cos058_2026-12-23", "kalshi", "all_KXNHLSPREAD.json"),
        os.path.join(ROOT, "research", "nhl", "cos058_2026-12-23", "kalshi", "m_KXNHLTOTAL_settled.json"),
        os.path.join(ROOT, "research", "nhl", "cos058_2026-12-23", "kalshi", "m_KXNHLSPREAD_settled.json"),
        os.path.join(ROOT, "research", "nhl", "cos050_cos051_2026-12-22", "all_KXNHLSPREAD.json"),
    ]
    for p in settled_paths:
        if not os.path.exists(p):
            continue
        d = json.load(open(p))
        arr = d if isinstance(d, list) else d.get("markets", [])
        for m in arr:
            if m.get("result") in ("yes", "no") and m.get("ticker"):
                t = str(m["ticker"])
                if not m.get("event_ticker"):
                    mm0 = re.match(r"^(KXNHL(?:TOTAL|SPREAD)-\d{2}[A-Z]{3}\d{2}[A-Z]+)", t)
                    if mm0:
                        m = dict(m, event_ticker=mm0.group(1))
                settled[t] = m
    by_pair = {(str(r.date), frozenset({r.team_h, r.team_a})): r for r in gm_raw.itertuples(index=False)}
    val = {"total": {"n": 0, "agree": 0, "rate": None},
           "spread": {"n": 0, "agree": 0, "rate": None},
           "panel_total": {"n": 0, "agree": 0, "rate": None},
           "panel_spread": {"n": 0, "agree": 0, "rate": None}}
    for t, m in settled.items():
        if not (t.startswith("KXNHLTOTAL-") or t.startswith("KXNHLSPREAD-")):
            continue
        ev = str(m.get("event_ticker", ""))
        mm = re.search(r"-(\d{2})([A-Z]{3})(\d{2})([A-Z]+)$", ev)
        if not mm:
            continue
        try:
            dt = datetime.strptime(mm.group(1) + mm.group(2) + mm.group(3), "%y%b%d").date()
        except Exception:
            continue
        rest = mm.group(4)
        if len(rest) != 6:
            continue
        gr = by_pair.get((str(dt), frozenset({norm_team(rest[:3]), norm_team(rest[3:])})))
        if gr is None:
            continue
        line = pd.to_numeric(m.get("floor_strike"), errors="coerce")
        if not np.isfinite(line):
            continue
        if t.startswith("KXNHLTOTAL"):
            y = int((gr.home_score + gr.away_score) > line)
            key = "total"
        else:
            team = norm_team(re.sub(r"\d+$", "", t.split("-")[-1]))
            if team not in (gr.team_h, gr.team_a):
                continue
            margin = (gr.home_score - gr.away_score) if team == gr.team_h else (gr.away_score - gr.home_score)
            y = int(margin > line)
            key = "spread"
        ok = int((str(m["result"]) == "yes") == bool(y))
        val[key]["n"] += 1
        val[key]["agree"] += ok
    for r in f3.itertuples(index=False):
        m = settled.get(str(r.ticker))
        if m is None or not np.isfinite(r.y_yes):
            continue
        key = "panel_total" if r.market == "total" else "panel_spread"
        val[key]["n"] += 1
        val[key]["agree"] += int((str(m["result"]) == "yes") == bool(int(r.y_yes)))
    for k in val:
        val[k]["rate"] = safe(val[k]["agree"] / val[k]["n"]) if val[k]["n"] > 0 else None
    log(f"settlement validation: {val}")
    return val


def audit_odds_hist_readonly():
    p = os.path.join(ROOT, "data", "odds_hist.db")
    out = {"path": "data/odds_hist.db", "opened_mode": "ro", "writes": 0, "available": os.path.exists(p)}
    if not out["available"]:
        return out
    try:
        con = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
        cur = con.cursor()
        rows = cur.execute("SELECT market, count(*), count(distinct event_id) FROM prop_lines "
                           "WHERE sport='icehockey_nhl' GROUP BY 1").fetchall()
        out["nhl_markets"] = {str(m): {"rows": int(n), "events": int(e)} for m, n, e in rows}
        out["nhl_team_total_spread_rows"] = int(sum(n for m, n, e in rows
                                                   if ("total" in str(m).lower() or "spread" in str(m).lower())))
        con.close()
    except Exception as e:
        out["error"] = str(e)
    return out


# ---------------------------------------------------------------------------
# Ticker-level feature engineering (t2735u creative candidates, strict pregame)
# ---------------------------------------------------------------------------
def add_features(df):
    f = df.copy()
    n = len(f)

    def Hv(name):
        c = name + "_h"
        return pd.to_numeric(f[c], errors="coerce").to_numpy(float) if c in f.columns else np.full(n, np.nan)

    def Av(name):
        c = name + "_a"
        return pd.to_numeric(f[c], errors="coerce").to_numpy(float) if c in f.columns else np.full(n, np.nan)

    def ff(a, d):
        return np.where(np.isfinite(a), a, d)

    hm_raw = (pd.to_numeric(f["side_is_home"], errors="coerce").to_numpy(float)
              if "side_is_home" in f.columns else np.full(n, np.nan))
    is_total = (f["market"].astype(str).to_numpy() == "total")
    ts_home = np.where(np.isfinite(hm_raw), hm_raw == 1, False)
    pick = lambda h, a: np.where(ts_home, h, a)
    pick_o = lambda h, a: np.where(ts_home, a, h)
    maw = lambda tot, side: np.where(is_total, tot, side)

    pace_h = ff(Hv("pace_mean"), 6.0); pace_a = ff(Av("pace_mean"), 6.0)
    psd_h = ff(Hv("pace_sd"), 1.5); psd_a = ff(Av("pace_sd"), 1.5)
    sr_h = ff(Hv("shots_rate"), 28.0); sr_a = ff(Av("shots_rate"), 28.0)
    sa_h = ff(Hv("shots_allowed"), 28.0); sa_a = ff(Av("shots_allowed"), 28.0)
    shotvol_h = ff(Hv("shot_vol"), 5.0); shotvol_a = ff(Av("shot_vol"), 5.0)
    shp_h = ff(Hv("shooting_pct"), 0.10); shp_a = ff(Av("shooting_pct"), 0.10)
    svp_h = ff(Hv("save_pct"), 0.90); svp_a = ff(Av("save_pct"), 0.90)
    pdo_h = ff(Hv("pdo"), 1.0); pdo_a = ff(Av("pdo"), 1.0)
    ppgf_h = ff(Hv("ppg_for"), 0.5); ppgf_a = ff(Av("ppg_for"), 0.5)
    ppga_h = ff(Hv("ppg_against"), 0.5); ppga_a = ff(Av("ppg_against"), 0.5)
    pens_h = ff(Hv("pens_rate"), 3.0); pens_a = ff(Av("pens_rate"), 3.0)
    hits_h = ff(Hv("hits_pg"), 20.0); hits_a = ff(Av("hits_pg"), 20.0)
    blk_h = ff(Hv("blocks_pg"), 15.0); blk_a = ff(Av("blocks_pg"), 15.0)
    tm_h = ff(Hv("total_mean"), 6.0); tm_a = ff(Av("total_mean"), 6.0)
    tsd_h = ff(Hv("total_sd"), 2.5); tsd_a = ff(Av("total_sd"), 2.5)
    msd_h = ff(Hv("margin_sd"), 2.5); msd_a = ff(Av("margin_sd"), 2.5)
    clr_h = ff(Hv("close_rate"), 0.4); clr_a = ff(Av("close_rate"), 0.4)
    blw_h = ff(Hv("blowout_rate"), 0.3); blw_a = ff(Av("blowout_rate"), 0.3)
    otr_h = ff(Hv("ot_rate"), 0.22); otr_a = ff(Av("ot_rate"), 0.22)
    cfsh_h = ff(Hv("cf_share"), 0.5); cfsh_a = ff(Av("cf_share"), 0.5)
    cors_h = ff(Hv("corsi_total"), 110.0); cors_a = ff(Av("corsi_total"), 110.0)
    pull_h = ff(Hv("pull_mean"), 27.0); pull_a = ff(Av("pull_mean"), 27.0)
    pullr_h = ff(Hv("pull_rate"), 0.7); pullr_a = ff(Av("pull_rate"), 0.7)
    pullsd_h = ff(Hv("pull_sd"), 10.0); pullsd_a = ff(Av("pull_sd"), 10.0)
    pullc_h = ff(Hv("pull_x_close"), 29.0); pullc_a = ff(Av("pull_x_close"), 29.0)
    enga_h = ff(Hv("en_ga_rate"), 0.2); enga_a = ff(Av("en_ga_rate"), 0.2)
    engf_h = ff(Hv("en_gf_rate"), 0.2); engf_a = ff(Av("en_gf_rate"), 0.2)
    tr2_h = ff(Hv("trail2_rate"), 0.4); tr2_a = ff(Av("trail2_rate"), 0.4)
    ld2_h = ff(Hv("lead2_rate"), 0.4); ld2_a = ff(Av("lead2_rate"), 0.4)
    pullev_h = ff(Hv("pulled_rate"), 0.5); pullev_a = ff(Av("pulled_rate"), 0.5)
    rest_h = ff(Hv("rest_days"), 2.0); rest_a = ff(Av("rest_days"), 2.0)
    b2b_h = ff(Hv("b2b"), 0.0); b2b_a = ff(Av("b2b"), 0.0)
    t3_h = ff(Hv("three_in_four"), 0.0); t3_a = ff(Av("three_in_four"), 0.0)
    r3_h = ff(Hv("road3in4"), 0.0); r3_a = ff(Av("road3in4"), 0.0)
    trip_h = ff(Hv("trip_idx"), 0.0); trip_a = ff(Av("trip_idx"), 0.0)
    trv_h = ff(Hv("travel_km"), 0.0); trv_a = ff(Av("travel_km"), 0.0)
    dens_h = ff(Hv("schedule_density"), 3.0); dens_a = ff(Av("schedule_density"), 3.0)
    rtl_h = ff(Hv("road_trip_len"), 0.0); rtl_a = ff(Av("road_trip_len"), 0.0)
    early_h = ff(Hv("early_phase"), 0.0); early_a = ff(Av("early_phase"), 0.0)
    npr_h = ff(Hv("n_prior"), 0.0); npr_a = ff(Av("n_prior"), 0.0)
    eg_h = ff(Hv("exp_gsax"), 0.0); eg_a = ff(Av("exp_gsax"), 0.0)
    egsaa_h = ff(Hv("exp_gsaa"), 0.0); egsaa_a = ff(Av("exp_gsaa"), 0.0)
    egsv_h = ff(Hv("exp_gsv"), 0.90); egsv_a = ff(Av("exp_gsv"), 0.90)
    pgsax_h = ff(Hv("primary_gsax"), 0.0); pgsax_a = ff(Av("primary_gsax"), 0.0)
    bgsax_h = ff(Hv("backup_gsax"), 0.0); bgsax_a = ff(Av("backup_gsax"), 0.0)
    bdrop_h = ff(Hv("backup_gsax_drop"), 0.0); bdrop_a = ff(Av("backup_gsax_drop"), 0.0)
    bdropaa_h = ff(Hv("backup_gsaa_drop"), 0.0); bdropaa_a = ff(Av("backup_gsaa_drop"), 0.0)
    bdropv_h = ff(Hv("backup_gsv_drop"), 0.0); bdropv_a = ff(Av("backup_gsv_drop"), 0.0)
    pb_h = np.clip(ff(Hv("p_backup"), 0.15), 0.0, 1.0)
    pb_a = np.clip(ff(Av("p_backup"), 0.15), 0.0, 1.0)
    ssh_h = ff(Hv("primary_start_share"), 0.5); ssh_a = ff(Av("primary_start_share"), 0.5)
    prest_h = ff(Hv("primary_rest"), 7.0); prest_a = ff(Av("primary_rest"), 7.0)
    gmiss_h = ff(Hv("gsax_missing"), 0.0); gmiss_a = ff(Av("gsax_missing"), 0.0)

    rush_h = pace_h + (sr_h + sa_h) / 20.0
    rush_a = pace_a + (sr_a + sa_a) / 20.0
    line = pd.to_numeric(f["line"], errors="coerce").to_numpy(float)
    main_line = pd.to_numeric(f.get("main_line"), errors="coerce").to_numpy(float) if "main_line" in f.columns else np.full(n, np.nan)
    line_rel = np.nan_to_num(line - main_line, nan=0.0)
    abs_line_rel = np.abs(line_rel)

    f["gsax_gap_exp"] = np.abs(eg_h - eg_a)
    f["gsax_absdiff_exp"] = np.abs(eg_h - eg_a)
    f["gsax_diff_exp"] = eg_h - eg_a
    f["gsax_sum_exp"] = eg_h + eg_a
    f["gsaa_diff_exp"] = egsaa_h - egsaa_a
    f["gsaa_absdiff_exp"] = np.abs(egsaa_h - egsaa_a)
    f["gsaa_sum_exp"] = egsaa_h + egsaa_a
    f["gsv_diff_exp"] = egsv_h - egsv_a
    f["gsv_sum_exp"] = egsv_h + egsv_a
    f["backup_prob_any"] = np.maximum(pb_h, pb_a)
    f["backup_prob_weighted"] = pb_h + pb_a
    f["backup_drop_any"] = 0.5 * (bdrop_h + bdrop_a)
    f["backup_gsax_drop_abs"] = 0.5 * (np.abs(bdrop_h) + np.abs(bdrop_a))
    f["backup_drop_aa_any"] = 0.5 * (bdropaa_h + bdropaa_a)
    f["backup_drop_sv_any"] = 0.5 * (bdropv_h + bdropv_a)
    f["three_in_four_any"] = np.maximum(t3_h, t3_a)
    f["road3in4_any"] = np.maximum(r3_h, r3_a)
    f["b2b_any"] = np.maximum(b2b_h, b2b_a)
    f["rest_diff"] = rest_h - rest_a
    f["travel_diff"] = trv_h - trv_a
    f["trip_idx_any"] = np.maximum(trip_h, trip_a)
    f["road_trip_len_any"] = np.maximum(rtl_h, rtl_a)
    f["schedule_density_any"] = np.maximum(dens_h, dens_a)
    f["early_any"] = np.maximum(early_h, early_a)
    f["n_prior_any"] = 0.5 * (npr_h + npr_a)
    f["goalie_rest_b2b_any"] = np.maximum((prest_h <= 1).astype(float), (prest_a <= 1).astype(float))
    f["fatigue_stack_total"] = ((r3_h + r3_a) + (b2b_h + b2b_a)
                                + np.clip((trv_h + trv_a) / 1500.0, 0, 3)
                                + (prest_h <= 1).astype(float) + (prest_a <= 1).astype(float))
    f["pull_mean_any"] = 0.5 * (pull_h + pull_a)
    f["pull_rate_any"] = 0.5 * (pullr_h + pullr_a)
    f["pull_aggr_exposure"] = f["pull_mean_any"] * 0.5 * (clr_h + clr_a)
    f["pace"] = maw(0.5 * (pace_h + pace_a), pick(pace_h, pace_a))
    f["opp_rush_pace"] = maw(0.5 * (rush_h + rush_a), pick_o(rush_h, rush_a))
    f["team_rush_pace"] = pick(rush_h, rush_a)
    f["shots_rate"] = maw(0.5 * (sr_h + sr_a), pick(sr_h, sr_a))
    f["shots_allowed"] = maw(0.5 * (sa_h + sa_a), pick(sa_h, sa_a))
    shot_match_tot = 0.5 * (sr_h * sa_a + sr_a * sa_h)
    shot_match_side = pick(sr_h, sr_a) * pick_o(sa_h, sa_a)
    f["shot_match"] = maw(shot_match_tot, shot_match_side)
    f["shooting_pct"] = maw(0.5 * (shp_h + shp_a), pick(shp_h, shp_a))
    f["save_pct"] = maw(0.5 * (svp_h + svp_a), pick(svp_h, svp_a))
    f["pdo"] = maw(0.5 * (pdo_h + pdo_a), pick(pdo_h, pdo_a))
    f["ppg_for"] = maw(0.5 * (ppgf_h + ppgf_a), pick(ppgf_h, ppgf_a))
    f["ppg_against"] = maw(0.5 * (ppga_h + ppga_a), pick(ppga_h, ppga_a))
    f["pens_rate"] = maw(0.5 * (pens_h + pens_a), pick(pens_h, pens_a))
    f["hits_pg"] = maw(0.5 * (hits_h + hits_a), pick(hits_h, hits_a))
    f["blocks_pg"] = maw(0.5 * (blk_h + blk_a), pick(blk_h, blk_a))
    f["total_mean"] = maw(0.5 * (tm_h + tm_a), pick(tm_h, tm_a))
    f["total_sd"] = maw(0.5 * (tsd_h + tsd_a), pick(tsd_h, tsd_a))
    f["margin_sd"] = maw(0.5 * (msd_h + msd_a), pick(msd_h, msd_a))
    f["close_rate"] = maw(0.5 * (clr_h + clr_a), pick(clr_h, clr_a))
    f["blowout_rate"] = maw(0.5 * (blw_h + blw_a), pick(blw_h, blw_a))
    f["ot_rate"] = maw(0.5 * (otr_h + otr_a), pick(otr_h, otr_a))
    f["pace_sd"] = maw(0.5 * (psd_h + psd_a), pick(psd_h, psd_a))
    f["pace_product"] = maw(pace_h * pace_a / 120.0, pick(pace_h, pace_a) * pick_o(pace_h, pace_a) / 120.0)
    f["cf_share"] = maw(0.5 * (cfsh_h + cfsh_a), pick(cfsh_h, cfsh_a))
    f["corsi_total"] = maw(0.5 * (cors_h + cors_a), pick(cors_h, cors_a))
    f["line"] = line
    f["line_rel"] = line_rel
    f["abs_line_rel"] = abs_line_rel

    # side-aware spread features
    f["team_gsax_exp"] = pick(eg_h, eg_a)
    f["opp_gsax_exp"] = pick_o(eg_h, eg_a)
    f["team_gsax_diff"] = f["team_gsax_exp"] - f["opp_gsax_exp"]
    f["team_gsax_absdiff"] = np.abs(f["team_gsax_diff"])
    f["team_exp_gsaa"] = pick(egsaa_h, egsaa_a)
    f["opp_exp_gsaa"] = pick_o(egsaa_h, egsaa_a)
    f["team_exp_gsv"] = pick(egsv_h, egsv_a)
    f["opp_exp_gsv"] = pick_o(egsv_h, egsv_a)
    f["team_backup_prob"] = pick(pb_h, pb_a)
    f["opp_backup_prob"] = pick_o(pb_h, pb_a)
    f["team_backup_drop"] = pick(bdrop_h, bdrop_a)
    f["opp_backup_drop"] = pick_o(bdrop_h, bdrop_a)
    f["team_backup_gsax_drop_abs"] = np.abs(f["team_backup_drop"])
    f["team_backup_prob_diff"] = f["team_backup_prob"] - f["opp_backup_prob"]
    f["team_three_in_four_road"] = pick(r3_h, r3_a)
    f["opp_three_in_four_road"] = pick_o(r3_h, r3_a)
    f["team_road3in4"] = pick(r3_h, r3_a)
    f["team_b2b"] = pick(b2b_h, b2b_a)
    f["team_rest_diff"] = pick(rest_h, rest_a) - pick_o(rest_h, rest_a)
    f["team_travel_minus_opp"] = pick(trv_h, trv_a) - pick_o(trv_h, trv_a)
    f["team_trip_idx"] = pick(trip_h, trip_a)
    f["opp_trip_idx"] = pick_o(trip_h, trip_a)
    f["team_pull_mean"] = pick(pull_h, pull_a)
    f["opp_pull_mean"] = pick_o(pull_h, pull_a)
    f["team_pull_rate"] = pick(pullr_h, pullr_a)
    f["opp_pull_rate"] = pick_o(pullr_h, pullr_a)
    f["team_trail2_rate"] = pick(tr2_h, tr2_a)
    f["team_start_share_diff"] = pick(ssh_h, ssh_a) - pick_o(ssh_h, ssh_a)
    f["team_primary_rest"] = pick(prest_h, prest_a)
    f["opp_primary_rest"] = pick_o(prest_h, prest_a)
    f["team_fatigue_stack"] = (f["team_road3in4"] + f["team_b2b"]
                                + np.clip(pick(trv_h, trv_a) / 1500.0, 0, 2)
                                + (f["team_primary_rest"] <= 1).astype(float))
    f["opp_fatigue_stack"] = (f["opp_three_in_four_road"] + pick_o(b2b_h, b2b_a)
                               + np.clip(pick_o(trv_h, trv_a) / 1500.0, 0, 2)
                               + (f["opp_primary_rest"] <= 1).astype(float))

    # chaos-goal indices (fixed pre-registered formulas, no fitted constants)
    f["chaos_goal_index"] = (0.8 * np.abs(eg_h - eg_a) + 0.5 * (pb_h + pb_a)
                             + 0.4 * (r3_h + r3_a) + 0.15 * (rush_h + rush_a)
                             + 0.4 * (pull_h + pull_a) / 54.0
                             + 0.5 * np.abs(egsaa_h - egsaa_a)
                             + 0.2 * (b2b_h + b2b_a))
    f["chaos_index_team"] = (0.8 * f["team_gsax_diff"] + 0.4 * f["team_backup_drop"]
                             + 0.4 * (f["team_three_in_four_road"] - f["opp_three_in_four_road"])
                             + 0.15 * (f["opp_rush_pace"] - f["team_rush_pace"])
                             + 0.2 * (f["team_pull_mean"] - f["opp_pull_mean"]) / 27.0
                             + 0.3 * f["team_fatigue_stack"])

    # shared creative t2735u interactions (market-aware)
    f["gsax_vol_x_pace"] = maw(np.abs(eg_h - eg_a) * 0.5 * (pace_h + pace_a) / 6.0,
                               f["team_gsax_absdiff"] * pick(pace_h, pace_a) / 6.0)
    f["backup_x_gsax_gap"] = maw(np.maximum(pb_h, pb_a) * np.abs(eg_h - eg_a),
                                 f["team_backup_prob"] * f["team_gsax_absdiff"])
    f["backup_x_three_in_four"] = maw(np.maximum(pb_h, pb_a) * np.maximum(r3_h, r3_a),
                                      f["team_backup_prob"] * f["team_three_in_four_road"])
    f["backup_x_opp_pace"] = maw(np.maximum(pb_h, pb_a) * 0.5 * (rush_h + rush_a),
                                 f["team_backup_prob"] * f["opp_rush_pace"])
    f["three_in_four_x_opp_pace"] = maw(np.maximum(r3_h, r3_a) * 0.5 * (rush_h + rush_a),
                                       f["team_three_in_four_road"] * f["opp_rush_pace"])
    f["three_in_four_x_pull"] = maw(np.maximum(r3_h, r3_a) * 0.5 * (pull_h + pull_a),
                                   f["team_three_in_four_road"] * f["team_pull_mean"])
    f["pull_x_trailing"] = maw(0.5 * (pull_h + pull_a) * 0.5 * (tr2_h + tr2_a),
                               f["team_pull_mean"] * f["team_trail2_rate"])
    f["pull_x_close"] = maw(0.5 * (pull_h + pull_a) * 0.5 * (clr_h + clr_a),
                            f["team_pull_mean"] * pick(clr_h, clr_a))
    f["pull_x_opp_pace"] = maw(0.5 * (pull_h + pull_a) * 0.5 * (rush_h + rush_a),
                               f["team_pull_mean"] * f["opp_rush_pace"])
    f["chaos_x_pace"] = maw(f["chaos_goal_index"] * 0.5 * (pace_h + pace_a) / 6.0,
                            f["chaos_index_team"] * f["opp_rush_pace"])
    f["chaos_x_pull"] = maw(f["chaos_goal_index"] * 0.5 * (pull_h + pull_a) / 27.0,
                           f["chaos_index_team"] * f["team_pull_mean"] / 27.0)
    f["empty_net_exposure"] = maw(0.5 * (pull_h + pull_a) * 0.5 * (clr_h + clr_a),
                                  f["team_pull_mean"] * pick(clr_h, clr_a))
    f["opp_weak_goalie_x_rush"] = maw((-0.5 * (eg_h + eg_a)) * 0.5 * (rush_h + rush_a),
                                      (-f["opp_gsax_exp"]) * f["opp_rush_pace"])
    f["backup_drop_x_line_rel"] = f["backup_x_gsax_gap"] * line_rel
    f["chaos_x_abs_line_rel"] = np.where(is_total, f["chaos_goal_index"],
                                         f["chaos_index_team"]) * abs_line_rel
    f["road_fatigue_stack"] = np.where(is_total, f["fatigue_stack_total"],
                                       f["team_fatigue_stack"])
    f["high_event_opp_flag"] = (f["opp_rush_pace"] >= 4.2).astype(float)
    f["two_way_rush_index"] = rush_h * rush_a / 25.0
    f["team_backup_x_gsax_gap"] = f["team_backup_prob"] * f["team_gsax_absdiff"]
    f["team_backup_x_three_in_four"] = f["team_backup_prob"] * f["team_three_in_four_road"]
    f["team_backup_x_opp_pace"] = f["team_backup_prob"] * f["opp_rush_pace"]
    f["team_three_in_four_x_opp_pace"] = f["team_three_in_four_road"] * f["opp_rush_pace"]
    f["team_three_in_four_x_pull"] = f["team_three_in_four_road"] * f["team_pull_mean"]
    f["team_pull_x_trailing"] = f["team_pull_mean"] * f["team_trail2_rate"]
    f["team_pull_x_close"] = f["team_pull_mean"] * pick(clr_h, clr_a)
    f["team_pull_x_opp_pace"] = f["team_pull_mean"] * f["opp_rush_pace"]
    f["team_chaos_x_pace"] = f["chaos_index_team"] * f["opp_rush_pace"]
    f["team_chaos_x_pull"] = f["chaos_index_team"] * f["team_pull_mean"] / 27.0
    f["empty_net_exposure_team"] = f["team_pull_mean"] * pick(clr_h, clr_a)
    f["team_backup_drop_x_line_rel"] = f["team_backup_drop"] * line_rel
    f["team_chaos_x_abs_line_rel"] = f["chaos_index_team"] * abs_line_rel
    f["team_gsax_x_line"] = f["team_gsax_diff"] * line
    f["team_gsax_x_margin_edge"] = f["team_gsax_diff"] * (pick(msd_h, msd_a))
    f["arm_chaos_metric"] = maw(f["chaos_goal_index"], f["chaos_index_team"])
    f["arm_pace_metric"] = f["opp_rush_pace"]
    f["arm_pull_metric"] = maw(f["pull_mean_any"], f["team_pull_mean"])
    f["arm_3in4road_metric"] = maw(f["road3in4_any"], f["team_road3in4"])
    f["backup_any_likely"] = (np.maximum(pb_h, pb_a) >= 0.5).astype(float)
    f["backup_team_likely"] = np.where(is_total, f["backup_any_likely"],
                                        (f["team_backup_prob"] >= 0.5).astype(float))
    f["conf_ticker"] = pd.to_numeric(f.get("conf_ticker"), errors="coerce").fillna(0.0) if "conf_ticker" in f.columns else 0.0
    f["conf_backup_ticker"] = pd.to_numeric(f.get("conf_backup_ticker"), errors="coerce").fillna(0.0) if "conf_backup_ticker" in f.columns else 0.0
    for c in ["primary_rest_h", "primary_rest_a", "three_in_four_h", "three_in_four_a",
              "road3in4_h", "road3in4_a", "p_backup_h", "p_backup_a"]:
        if c in f.columns:
            f[c] = pd.to_numeric(f[c], errors="coerce")
    return f


# pre-registered model feature sets (all columns built in add_features)
CHAOS_TOTAL = ["gsax_gap_exp", "gsax_sum_exp", "backup_prob_any", "backup_drop_any",
               "three_in_four_any", "road3in4_any", "opp_rush_pace", "pace",
               "pull_mean_any", "chaos_goal_index", "line_rel", "abs_line_rel"]
FATIGUE_TOTAL = CHAOS_TOTAL + ["rest_diff", "b2b_any", "travel_diff", "trip_idx_any",
                               "schedule_density_any", "road_trip_len_any", "goalie_rest_b2b_any",
                               "fatigue_stack_total", "gsaa_diff_exp", "gsv_diff_exp",
                               "backup_prob_weighted"]
FULL_TOTAL = FATIGUE_TOTAL + [
    "shots_rate", "shots_allowed", "shot_match", "shooting_pct", "save_pct", "pdo",
    "ppg_for", "ppg_against", "pens_rate", "hits_pg", "blocks_pg", "total_mean", "total_sd",
    "margin_sd", "close_rate", "blowout_rate", "ot_rate", "pace_sd", "pace_product",
    "gsax_absdiff_exp", "backup_gsax_drop_abs", "pull_rate_any", "pull_aggr_exposure",
    "gsax_vol_x_pace", "backup_x_gsax_gap", "backup_x_three_in_four", "backup_x_opp_pace",
    "three_in_four_x_opp_pace", "three_in_four_x_pull", "pull_x_trailing", "pull_x_close",
    "pull_x_opp_pace", "chaos_x_pace", "chaos_x_pull", "empty_net_exposure",
    "opp_weak_goalie_x_rush", "backup_drop_x_line_rel", "chaos_x_abs_line_rel",
    "road_fatigue_stack", "high_event_opp_flag", "two_way_rush_index"]
CHAOS_SPREAD = ["team_gsax_exp", "opp_gsax_exp", "team_gsax_diff", "team_backup_prob",
                "opp_backup_prob", "team_backup_drop", "team_three_in_four_road",
                "opp_three_in_four_road", "team_road3in4", "opp_rush_pace", "team_pull_mean",
                "opp_pull_mean", "chaos_index_team", "line_rel", "abs_line_rel", "line"]
FATIGUE_SPREAD = CHAOS_SPREAD + ["team_rest_diff", "b2b_any", "team_travel_minus_opp",
                                 "team_trip_idx", "opp_trip_idx", "goalie_rest_b2b_any",
                                 "team_fatigue_stack", "opp_fatigue_stack", "team_exp_gsaa",
                                 "opp_exp_gsaa", "team_exp_gsv", "opp_exp_gsv",
                                 "team_start_share_diff"]
FULL_SPREAD = FATIGUE_SPREAD + [
    "shots_rate", "shots_allowed", "shot_match", "shooting_pct", "save_pct", "pdo",
    "ppg_for", "ppg_against", "pens_rate", "hits_pg", "blocks_pg", "total_mean", "total_sd",
    "margin_sd", "close_rate", "blowout_rate", "ot_rate", "pace_sd", "pace_product",
    "team_gsax_absdiff", "team_backup_gsax_drop_abs", "team_pull_rate", "opp_pull_rate",
    "gsax_vol_x_pace", "team_backup_x_gsax_gap", "team_backup_x_three_in_four",
    "team_backup_x_opp_pace", "team_three_in_four_x_opp_pace", "team_three_in_four_x_pull",
    "team_pull_x_trailing", "team_pull_x_close", "team_pull_x_opp_pace", "team_chaos_x_pace",
    "team_chaos_x_pull", "empty_net_exposure_team", "opp_weak_goalie_x_rush",
    "team_backup_drop_x_line_rel", "team_chaos_x_abs_line_rel", "road_fatigue_stack",
    "high_event_opp_flag", "two_way_rush_index", "team_gsax_x_line", "team_gsax_x_margin_edge"]
FEATS_TOTAL = {"v528_chaos": CHAOS_TOTAL, "v528_fatigue": FATIGUE_TOTAL, "v528_full": FULL_TOTAL}
FEATS_SPREAD = {"v528_chaos": CHAOS_SPREAD, "v528_fatigue": FATIGUE_SPREAD, "v528_full": FULL_SPREAD}


def fit_offset_logit(Xtr, ytr, off_tr, lam=LAM_RIDGE):
    Xtr = np.asarray(Xtr, float); ytr = np.asarray(ytr, float); off_tr = np.asarray(off_tr, float)
    mu = np.nanmean(Xtr, axis=0); sd = np.nanstd(Xtr, axis=0)
    mu[~np.isfinite(mu)] = 0.0
    sd[~np.isfinite(sd) | (sd < 1e-9)] = 1.0
    Z = np.nan_to_num((Xtr - mu) / sd, nan=0.0, posinf=0.0, neginf=0.0)
    d = Z.shape[1] + 1
    w = np.zeros(d)
    for _ in range(30):
        eta = off_tr + w[0] + Z @ w[1:]
        p = expit(np.clip(eta, -30, 30))
        grad = np.empty(d); grad[0] = np.sum(p - ytr)
        grad[1:] = Z.T @ (p - ytr) + lam * w[1:]
        W = p * (1.0 - p)
        H = np.empty((d, d)); H[0, 0] = W.sum() + 1e-6
        H[0, 1:] = Z.T @ W; H[1:, 0] = H[0, 1:]
        H[1:, 1:] = Z.T @ (W[:, None] * Z) + lam * np.eye(d - 1) + 1e-6 * np.eye(d - 1)
        try:
            step = np.linalg.solve(H, grad)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, grad, rcond=None)[0]
        w_new = w - step
        if np.max(np.abs(step)) < 1e-7:
            w = w_new; break
        w = w_new
    eta = off_tr + w[0] + Z @ w[1:]
    p = expit(np.clip(eta, -30, 30))
    ll = -np.mean(ytr * np.log(np.clip(p, 1e-9, 1 - 1e-9)) + (1 - ytr) * np.log(np.clip(1 - p, 1e-9, 1 - 1e-9)))
    return {"mu": mu, "sd": sd, "w": w, "feats": Xtr.shape[1], "train_ll": float(ll)}


def predict_offset_logit(model, X, off):
    X = np.asarray(X, float)
    Z = np.nan_to_num((X - model["mu"]) / model["sd"], nan=0.0, posinf=0.0, neginf=0.0)
    eta = np.asarray(off, float) + model["w"][0] + Z @ model["w"][1:]
    return expit(np.clip(eta, -30, 30))


def make_hist_tickers(games, b1_pred, offset_cont=False):
    rows = []
    gcols = [c for c in games.columns if c != "date_dt"]
    base = games[gcols].copy()
    for L in TOTAL_LINES:
        z = base.copy()
        z["market"] = "total"; z["line"] = L
        z["ticker"] = z["gid"].astype(str) + "|TOTAL|" + str(L)
        z["main_line"] = z["close_tot"].astype(float)
        z["ticker_team"] = ""; z["side_is_home"] = np.nan
        z["y_yes"] = (z["total"].to_numpy(float) > L).astype(float)
        z["fair_b1_yes"] = np.clip(b1_pred[("total_cont" if offset_cont else "total", L)], 0.005, 0.995)
        rows.append(z)
    for L in SPREAD_LINES:
        for side, tag in [("home", "spread_home"), ("away", "spread_away")]:
            z = base.copy()
            z["market"] = "spread"; z["line"] = L; z["main_line"] = 1.5
            z["ticker_team"] = np.where(side == "home", z["team_h"], z["team_a"])
            z["side_is_home"] = 1.0 if side == "home" else 0.0
            z["ticker"] = z["gid"].astype(str) + "|SPREAD|" + side + "|" + str(L)
            z["y_yes"] = (np.where(side == "home", z["margin"], -z["margin"]) > L).astype(float)
            z["fair_b1_yes"] = np.clip(b1_pred[(tag + ("_cont" if offset_cont else ""), L)], 0.005, 0.995)
            rows.append(z)
    out = pd.concat(rows, ignore_index=True)
    out = add_features(out)
    out["offset_logit"] = sp_logit(np.clip(out["fair_b1_yes"].to_numpy(float), 0.005, 0.995))
    return out


def make_f3_tickers(f3):
    out = f3.copy()
    out["main_line"] = out["main_line"].astype(float)
    out["ticker_team"] = out["ticker_team"].fillna("")
    out["side_is_home"] = pd.to_numeric(out["side_is_home"], errors="coerce")
    out["y_yes"] = pd.to_numeric(out["y_yes"], errors="coerce")
    out = add_features(out)
    out["offset_logit"] = sp_logit(np.clip(out["fair_b1_yes"].to_numpy(float), 0.005, 0.995))
    return out


def fair_to_side_legs(df, model_cols=(), is_f3=False):
    rows = []
    for side_yes in [1, 0]:
        z = df.copy()
        z["side_yes"] = side_yes
        z["p_b1_side"] = np.where(side_yes == 1, z["fair_b1_yes"], 1.0 - z["fair_b1_yes"])
        z["y"] = np.where(side_yes == 1, z["y_yes"], 1.0 - z["y_yes"])
        for mc in model_cols:
            if mc in z.columns:
                z["p_" + mc] = np.where(side_yes == 1, z[mc], 1.0 - z[mc])
        if is_f3:
            z["ask"] = np.where(side_yes == 1, z["ya"], z["na"])
            z["band_val"] = z["ask"]
        else:
            z["band_val"] = z["p_b1_side"]
        rows.append(z)
    out = pd.concat(rows, ignore_index=True)
    out["band"] = None
    for nm, lo, hi in BANDS:
        out.loc[(out["band_val"] >= lo) & (out["band_val"] < hi), "band"] = nm
    out = out[out["band"].notna()].copy().reset_index(drop=True)
    return out


def compute_thresholds(tick_df):
    thr = {}
    for market in ["total", "spread"]:
        d = tick_df[tick_df["market"] == market]
        q = lambda c: float(np.nanquantile(pd.to_numeric(d[c], errors="coerce"), 0.667)) if len(d) else 0.0
        thr[market] = {"chaos": q("arm_chaos_metric"), "pace": q("arm_pace_metric"),
                       "pull": q("arm_pull_metric")}
    return thr


def arm_mask(d, arm, thr_dict):
    if arm == "ALL":
        return pd.Series(True, index=d.index)
    if arm == "YES":
        return d["side_yes"] == 1
    if arm == "NO":
        return d["side_yes"] == 0
    if arm == "BACKUP_ANY":
        return d["backup_any_likely"] >= 1
    if arm == "BACKUP_TEAM":
        return d["backup_team_likely"] >= 1
    if arm == "GSAX_GAP_HIGH":
        return pd.to_numeric(d["gsax_absdiff_exp"], errors="coerce") >= GSAX_GAP_THRESHOLD
    if arm == "CHAOS_HIGH":
        return pd.to_numeric(d["arm_chaos_metric"], errors="coerce") >= thr_dict["chaos"]
    if arm == "THREE_IN_FOUR_ROAD":
        return pd.to_numeric(d["arm_3in4road_metric"], errors="coerce") >= 1
    if arm == "HIGH_PACE_OPP":
        return pd.to_numeric(d["arm_pace_metric"], errors="coerce") >= thr_dict["pace"]
    if arm == "PULL_AGGR_HIGH":
        return pd.to_numeric(d["arm_pull_metric"], errors="coerce") >= thr_dict["pull"]
    if arm == "CONFIRMED_BACKUP":
        return pd.to_numeric(d["conf_backup_ticker"], errors="coerce") >= 1
    if arm == "CONFIRMED_PRETIP":
        return pd.to_numeric(d["conf_ticker"], errors="coerce") >= 1
    return pd.Series(False, index=d.index)


# ---------------------------------------------------------------------------
# B1_market_close: market-anchored empirical residual (train-only)
# ---------------------------------------------------------------------------
def fit_b1_market(tr):
    tr = tr.copy()
    Xt = np.column_stack([np.ones(len(tr)), tr["close_tot"].to_numpy(float),
                          sp_logit(np.clip(tr["close_p_over"].to_numpy(float), 0.01, 0.99))])
    yt = tr["total"].to_numpy(float)
    bt = np.linalg.lstsq(Xt, yt, rcond=None)[0]
    rt = yt - Xt @ bt
    Xm = np.column_stack([np.ones(len(tr)), sp_logit(np.clip(tr["close_p_ml"].to_numpy(float), 0.01, 0.99)),
                          tr["close_tot"].to_numpy(float)])
    ym = tr["margin"].to_numpy(float)
    bm = np.linalg.lstsq(Xm, ym, rcond=None)[0]
    rm = ym - Xm @ bm
    return {"bt": bt, "rt": rt, "bm": bm, "rm": rm,
            "train_mean_total": float(yt.mean()), "train_mean_margin": float(ym.mean()),
            "res_t_sd": float(rt.std(ddof=0)), "res_m_sd": float(rm.std(ddof=0))}


def b1_predict_games(mod, te):
    te = te.copy()
    Xt = np.column_stack([np.ones(len(te)), te["close_tot"].to_numpy(float),
                          sp_logit(np.clip(te["close_p_over"].to_numpy(float), 0.01, 0.99))])
    mut = Xt @ mod["bt"]
    Xm = np.column_stack([np.ones(len(te)), sp_logit(np.clip(te["close_p_ml"].to_numpy(float), 0.01, 0.99)),
                          te["close_tot"].to_numpy(float)])
    mum = Xm @ mod["bm"]
    rt, rm = mod["rt"], mod["rm"]
    out = {}
    for L in TOTAL_LINES:
        out[("total", L)] = np.array([np.mean(rt > (L - m)) for m in mut])
    for L in SPREAD_LINES:
        out[("spread_home", L)] = np.array([np.mean(rm > (L - m)) for m in mum])
        out[("spread_away", L)] = np.array([np.mean(rm < (-L - m)) for m in mum])
    mu_m_norm = norm.ppf(np.clip(te["close_p_ml"].to_numpy(float), 0.02, 0.98)) * 1.8
    for L in TOTAL_LINES:
        out[("total_cont", L)] = 1.0 - norm.cdf(L, loc=te["close_tot"].to_numpy(float), scale=1.8)
    for L in SPREAD_LINES:
        out[("spread_home_cont", L)] = 1.0 - norm.cdf(L, loc=mu_m_norm, scale=1.8)
        out[("spread_away_cont", L)] = 1.0 - norm.cdf(L, loc=-mu_m_norm, scale=1.8)
    out["mu_t"] = mut; out["mu_m"] = mum
    return out


# ---------------------------------------------------------------------------
# Historical OOS study (F1/F2) vs B1_market_close
# ---------------------------------------------------------------------------
def eval_hist_cell(d, mask, band_market, arm, tag, fold, tests):
    n = int(np.sum(mask))
    if n == 0:
        return {"n": 0, "note": "empty cell"}
    y = d["y"].to_numpy(float)[mask]
    p_b1 = np.clip(d["p_b1_side"].to_numpy(float)[mask], 0.005, 0.995)
    p_s = np.clip(d["p_" + tag].to_numpy(float)[mask], 0.005, 0.995)
    gid = d["gid"].astype(str).to_numpy()[mask]
    date = d["date"].astype(str).to_numpy()[mask]
    db = (p_b1 - y) ** 2 - (p_s - y) ** 2
    dl = (-(y * np.log(p_b1) + (1 - y) * np.log(1 - p_b1))
          + (y * np.log(p_s) + (1 - y) * np.log(1 - p_s)))
    bg = boot_mean(db, gid, B_BOOT, SEED + 1000 + n % 97, "gt0")
    bd = boot_mean(db, date, B_BOOT, SEED + 2000 + n % 97, "gt0")
    lg = boot_mean(dl, gid, B_BOOT, SEED + 3000 + n % 97, "gt0")
    ld = boot_mean(dl, date, B_BOOT, SEED + 4000 + n % 97, "gt0")
    rec = {
        "n": n, "n_games": int(pd.Series(gid).nunique()),
        "n_dates": int(pd.Series(date).nunique()), "hit": safe(y.mean()),
        "mean_b1": safe(p_b1.mean()), "mean_model": safe(p_s.mean()),
        "brier_b1": safe(((p_b1 - y) ** 2).mean()), "brier_model": safe(((p_s - y) ** 2).mean()),
        "logloss_b1": safe((-(y * np.log(p_b1) + (1 - y) * np.log(1 - p_b1))).mean()),
        "logloss_model": safe((-(y * np.log(p_s) + (1 - y) * np.log(1 - p_s))).mean()),
        "dBrier": safe(db.mean()), "dLogLoss": safe(dl.mean()),
        "dBrier_ci_gid": bg.get("ci95"), "dBrier_ci_date": bd.get("ci95"),
        "dLogLoss_ci_gid": lg.get("ci95"), "dLogLoss_ci_date": ld.get("ci95"),
        "p_dBrier_gid": safe(bg.get("p")), "p_dBrier_date": safe(bd.get("p")),
        "p_dLogLoss_gid": safe(lg.get("p")), "p_dLogLoss_date": safe(ld.get("p")),
        "n_yes": int((d["side_yes"].to_numpy()[mask] == 1).sum()),
        "n_no": int((d["side_yes"].to_numpy()[mask] == 0).sum())}
    pref = f"{tag}|{fold}|{band_market}|{arm}"
    if n >= 20:
        add_formal(tests, pref + "|dBrier", "FBQ528_HIST_DBRIER", fold, "dBrier",
                   float(db.mean()), bg.get("ci95"), bd.get("ci95"), bg.get("p"), bd.get("p"),
                   n, len(d), {"band_market": band_market, "arm": arm, "model": tag,
                               "n_dates": rec["n_dates"], "n_games": rec["n_games"]})
        add_formal(tests, pref + "|dLogLoss", "FBQ528_HIST_DLL", fold, "dLogLoss",
                   float(dl.mean()), lg.get("ci95"), ld.get("ci95"), lg.get("p"), ld.get("p"),
                   n, len(d), {"band_market": band_market, "arm": arm, "model": tag,
                               "n_dates": rec["n_dates"], "n_games": rec["n_games"]})
    return rec


def eval_hist_models(hist, tests):
    out = {"data": {}, "folds": {}, "models": {}, "band_counts": {}, "b1_contrast": {},
           "thresholds": {}}
    for tag in MODELS:
        out["folds"][tag] = {}; out["models"][tag] = {}
    try:
        _b1_all = fit_b1_market(hist)
        _tick_all = make_hist_tickers(hist, b1_predict_games(_b1_all, hist))
        _legs_all = fair_to_side_legs(_tick_all, model_cols=())
        for band, _lo, _hi in BANDS:
            sl = _legs_all[_legs_all["band"] == band]
            out["band_counts"][band] = {
                "n": int(len(sl)), "yes": int((sl["side_yes"] == 1).sum()),
                "no": int((sl["side_yes"] == 0).sum()),
                "n_games": int(sl["gid"].nunique()), "n_dates": int(sl["date"].nunique()),
                "by_market": {str(k): int(v) for k, v in sl["market"].value_counts().items()},
                "by_season": {str(k): int(v) for k, v in sl["season"].value_counts().items()}}
    except Exception as e:
        log(f"WARN hist band counts failed: {e}")
    for fold, fdef in FOLDS.items():
        train_g = hist[hist["season"].astype(str).isin(fdef["train"])].copy().reset_index(drop=True)
        test_g = hist[hist["season"].astype(str).isin(fdef["test"])].copy().reset_index(drop=True)
        out["data"][fold] = {
            "train_n_games": int(len(train_g)), "test_n_games": int(len(test_g)),
            "train_seasons": fdef["train"], "test_seasons": fdef["test"],
            "gid_overlap": int(len(set(train_g["gid"]) & set(test_g["gid"]))),
            "date_overlap": int(len(set(train_g["date"]) & set(test_g["date"])))}
        mod = fit_b1_market(train_g)
        tr_tick = make_hist_tickers(train_g, b1_predict_games(mod, train_g))
        te_tick = make_hist_tickers(test_g, b1_predict_games(mod, test_g))
        te_cont = make_hist_tickers(test_g, b1_predict_games(mod, test_g), offset_cont=True)
        thr = compute_thresholds(tr_tick)
        out["thresholds"][fold] = thr
        te_tick["fair_cont_yes"] = te_cont["fair_b1_yes"].to_numpy(float)
        for tag in MODELS:
            te_tick[tag] = np.nan
        out["models"][fold] = {"b1": {"bt": [safe(x, 6) for x in mod["bt"]],
                                  "bm": [safe(x, 6) for x in mod["bm"]],
                                  "res_t_sd": safe(mod["res_t_sd"]), "res_m_sd": safe(mod["res_m_sd"])}}
        out["folds"][fold] = {}
        for tag in MODELS:
            out["models"][fold].setdefault(tag, {})
            for market in ["total", "spread"]:
                feats = FEATS_TOTAL[tag] if market == "total" else FEATS_SPREAD[tag]
                trm = tr_tick[tr_tick["market"] == market].copy()
                if market == "total":
                    trm = trm[(trm["fair_b1_yes"] >= 0.10) & (trm["fair_b1_yes"] <= 0.90)]
                else:
                    trm = trm[(trm["fair_b1_yes"] >= 0.10) & (trm["fair_b1_yes"] <= 0.70)]
                modl = fit_offset_logit(trm[feats].to_numpy(float), trm["y_yes"].to_numpy(float),
                                        trm["offset_logit"].to_numpy(float), LAM_RIDGE)
                out["models"][fold][tag][market] = {
                    "n_train_tickers": int(len(trm)), "n_feats": int(len(feats)),
                    "train_ll": safe(modl["train_ll"]), "w0": safe(modl["w"][0], 6),
                    "coef_top": sorted([{"feat": f, "coef": safe(c, 6)}
                                        for f, c in zip(feats, modl["w"][1:])],
                                       key=lambda x: abs(x["coef"] or 0), reverse=True)[:12]}
                te_m = te_tick["market"] == market
                te_tick.loc[te_m, tag] = predict_offset_logit(
                    modl, te_tick.loc[te_m, feats].to_numpy(float),
                    te_tick.loc[te_m, "offset_logit"].to_numpy(float))
        test_legs = fair_to_side_legs(te_tick, model_cols=MODELS, is_f3=False)
        test_legs["fair_cont_yes"] = np.clip(test_legs["fair_cont_yes"].astype(float), 0.005, 0.995)
        test_legs["p_cont_side"] = np.where(test_legs["side_yes"].to_numpy() == 1,
                                           test_legs["fair_cont_yes"].to_numpy(float),
                                           1.0 - test_legs["fair_cont_yes"].to_numpy(float))
        out["b1_contrast"][fold] = {}
        for band, _lo, _hi in BANDS:
            for market in ["total", "spread"]:
                sub = test_legs[(test_legs["band"] == band) & (test_legs["market"] == market)]
                if len(sub) == 0:
                    continue
                y = sub["y"].to_numpy(float)
                p_b1 = np.clip(sub["p_b1_side"].to_numpy(float), 0.005, 0.995)
                pc = np.clip(sub["p_cont_side"].to_numpy(float), 0.005, 0.995)
                out["b1_contrast"][fold][f"{band}__{market}"] = {
                    "n": int(len(sub)),
                    "brier_b1_market_close": safe(((p_b1 - y) ** 2).mean()),
                    "brier_b1_cont_gaussian": safe(((pc - y) ** 2).mean()),
                    "logloss_b1_market_close": safe((-(y * np.log(p_b1) + (1 - y) * np.log(1 - p_b1))).mean()),
                    "logloss_b1_cont_gaussian": safe((-(y * np.log(pc) + (1 - y) * np.log(1 - pc))).mean())}
        for band, _lo, _hi in BANDS:
            out["folds"][fold][band] = {}
            for market in ["total", "spread"]:
                bd = test_legs[(test_legs["band"] == band) & (test_legs["market"] == market)].copy()
                if len(bd) == 0:
                    out["folds"][fold][band][market] = {"_empty": True}
                    continue
                rec_m = {}
                for tag in MODELS:
                    rec_m[tag] = {}
                    for arm in ARMS:
                        msk = arm_mask(bd, arm, thr[market]).to_numpy(bool)
                        rec_m[tag][arm] = eval_hist_cell(bd, msk, f"{band}__{market}", arm, tag, fold, tests)
                    rec_m[tag]["_band_n"] = int(len(bd))
                out["folds"][fold][band][market] = rec_m
        log(f"hist {fold}: test tickers={len(te_tick):,} "
            f"legs35_65={int((test_legs['band']=='35_65').sum()):,} "
            f"legs75_89={int((test_legs['band']=='75_89').sum()):,}")
    return out


# ---------------------------------------------------------------------------
# F3 real Kalshi OOS study (Dec-2026, 15+ ET dates)
# ---------------------------------------------------------------------------
def eval_f3_cell(d, mask, band_market, arm, tag, tests):
    n = int(np.sum(mask))
    if n == 0:
        return {"n": 0, "note": "empty cell"}
    y = d["y"].to_numpy(float)[mask]
    ask = np.clip(d["ask"].to_numpy(float)[mask], 0.01, 0.99)
    fair = np.clip(d["p_b1_side"].to_numpy(float)[mask], 0.005, 0.995)
    p_s = np.clip(d["p_" + tag].to_numpy(float)[mask], 0.005, 0.995)
    gid = d["gid"].astype(str).to_numpy()[mask]
    date = d["date"].astype(str).to_numpy()[mask]
    fee = fee_taker_ceil(ask)
    cost = ask + fee
    profit = y - cost
    rg = boot_ratio(profit, cost, gid, B_BOOT, SEED + 9100 + n % 97, "gt0")
    rd = boot_ratio(profit, cost, date, B_BOOT, SEED + 9200 + n % 97, "gt0")
    hg = boot_mean(y - fair, gid, B_BOOT, SEED + 9300 + n % 97, "gt0")
    hd = boot_mean(y - fair, date, B_BOOT, SEED + 9400 + n % 97, "gt0")
    ag = boot_mean(y - ask, gid, B_BOOT, SEED + 9500 + n % 97, "gt0")
    ad = boot_mean(y - ask, date, B_BOOT, SEED + 9600 + n % 97, "gt0")
    db = (fair - y) ** 2 - (p_s - y) ** 2
    dl = (-(y * np.log(fair) + (1 - y) * np.log(1 - fair))
          + (y * np.log(p_s) + (1 - y) * np.log(1 - p_s)))
    bg = boot_mean(db, gid, B_BOOT, SEED + 9700 + n % 97, "gt0")
    bd = boot_mean(db, date, B_BOOT, SEED + 9800 + n % 97, "gt0")
    lg = boot_mean(dl, gid, B_BOOT, SEED + 9900 + n % 97, "gt0")
    ld = boot_mean(dl, date, B_BOOT, SEED + 10000 + n % 97, "gt0")
    rec = {
        "n": n, "n_games": int(pd.Series(gid).nunique()),
        "n_dates": int(pd.Series(date).nunique()),
        "hit": safe(y.mean()), "mean_ask": safe(ask.mean()),
        "mean_fair_b1": safe(fair.mean()), "mean_model": safe(p_s.mean()),
        "hit_minus_ask": safe((y - ask).mean()),
        "hit_minus_ask_ci_gid": ag.get("ci95"), "hit_minus_ask_ci_date": ad.get("ci95"),
        "hit_minus_ask_p_gid": safe(ag.get("p")), "hit_minus_ask_p_date": safe(ad.get("p")),
        "hit_minus_b1": safe((y - fair).mean()),
        "hit_minus_b1_ci_gid": hg.get("ci95"), "hit_minus_b1_ci_date": hd.get("ci95"),
        "hit_minus_b1_p_gid": safe(hg.get("p")), "hit_minus_b1_p_date": safe(hd.get("p")),
        "taker_roi_ceil": safe(rg.get("roi")), "roi_ci_gid": rg.get("ci95"),
        "roi_ci_date": rd.get("ci95"), "p_le0_gid": safe(rg.get("p_le0")),
        "p_le0_date": safe(rd.get("p_le0")),
        "brier_b1": safe(((fair - y) ** 2).mean()), "brier_model": safe(((p_s - y) ** 2).mean()),
        "logloss_b1": safe((-(y * np.log(fair) + (1 - y) * np.log(1 - fair))).mean()),
        "logloss_model": safe((-(y * np.log(p_s) + (1 - y) * np.log(1 - p_s))).mean()),
        "dBrier": safe(db.mean()), "dBrier_ci_gid": bg.get("ci95"), "dBrier_ci_date": bd.get("ci95"),
        "p_dBrier_gid": safe(bg.get("p")), "p_dBrier_date": safe(bd.get("p")),
        "dLogLoss": safe(dl.mean()), "dLogLoss_ci_gid": lg.get("ci95"),
        "dLogLoss_ci_date": ld.get("ci95"), "p_dLogLoss_gid": safe(lg.get("p")),
        "p_dLogLoss_date": safe(ld.get("p")),
        "n_yes": int((d["side_yes"].to_numpy()[mask] == 1).sum()),
        "n_no": int((d["side_yes"].to_numpy()[mask] == 0).sum())}
    pref = f"{tag}|F3|{band_market}|{arm}"
    if n >= 20:
        add_formal(tests, pref + "|taker_roi_ceil", "FBQ528_F3_TAKER_ROI", "F3",
                   "taker_roi_ceil", rg.get("roi"), rg.get("ci95"), rd.get("ci95"),
                   rg.get("p_le0"), rd.get("p_le0"), n, n,
                   {"band_market": band_market, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"], "n_games": rec["n_games"]})
        add_formal(tests, pref + "|hit_minus_ask", "FBQ528_F3_HIT_MINUS_ASK", "F3",
                   "hit_minus_ask", float((y - ask).mean()), ag.get("ci95"), ad.get("ci95"),
                   ag.get("p"), ad.get("p"), n, n,
                   {"band_market": band_market, "arm": arm, "model": tag, "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|hit_minus_b1", "FBQ528_F3_HIT_MINUS_B1", "F3",
                   "hit_minus_b1", float((y - fair).mean()), hg.get("ci95"), hd.get("ci95"),
                   hg.get("p"), hd.get("p"), n, n,
                   {"band_market": band_market, "arm": arm, "model": tag, "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|dBrier", "FBQ528_F3_DBRIER", "F3",
                   "dBrier", float(db.mean()), bg.get("ci95"), bd.get("ci95"),
                   bg.get("p"), bd.get("p"), n, n,
                   {"band_market": band_market, "arm": arm, "model": tag, "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|dLogLoss", "FBQ528_F3_DLL", "F3",
                   "dLogLoss", float(dl.mean()), lg.get("ci95"), ld.get("ci95"),
                   lg.get("p"), ld.get("p"), n, n,
                   {"band_market": band_market, "arm": arm, "model": tag, "n_dates": rec["n_dates"]})
    return rec


def eval_f3_models(f3, hist, tests):
    out = {"bands": {}, "models": {}, "band_counts": {}, "thresholds": {}}
    f3_feat = make_f3_tickers(f3)
    all_legs = fair_to_side_legs(f3_feat, model_cols=(), is_f3=True)
    for band, _lo, _hi in BANDS:
        sub = all_legs[all_legs["band"] == band]
        out["band_counts"][band] = {
            "n": int(len(sub)), "yes": int((sub["side_yes"] == 1).sum()),
            "no": int((sub["side_yes"] == 0).sum()),
            "n_games": int(sub["gid"].nunique()), "n_dates": int(sub["date"].nunique()),
            "by_market": {str(k): int(v) for k, v in sub["market"].value_counts().items()},
            "backup_any": int((sub["backup_any_likely"] >= 1).sum()),
            "backup_team": int((sub["backup_team_likely"] >= 1).sum()),
            "three_in_four_road": int((pd.to_numeric(sub["arm_3in4road_metric"], errors="coerce") >= 1).sum()),
            "confirmed_pretip": int((pd.to_numeric(sub["conf_ticker"], errors="coerce") >= 1).sum()),
            "confirmed_backup": int((pd.to_numeric(sub["conf_backup_ticker"], errors="coerce") >= 1).sum())}
    mod = fit_b1_market(hist)
    hist_tick = make_hist_tickers(hist, b1_predict_games(mod, hist))
    thr = compute_thresholds(hist_tick)
    out["thresholds"]["F3"] = thr
    f3_tick = make_f3_tickers(f3)
    for tag in MODELS:
        f3_tick[tag] = np.nan
    for tag in MODELS:
        out["models"][tag] = {}
        for market in ["total", "spread"]:
            feats = FEATS_TOTAL[tag] if market == "total" else FEATS_SPREAD[tag]
            trm = hist_tick[hist_tick["market"] == market].copy()
            if market == "total":
                trm = trm[(trm["fair_b1_yes"] >= 0.10) & (trm["fair_b1_yes"] <= 0.90)]
            else:
                trm = trm[(trm["fair_b1_yes"] >= 0.10) & (trm["fair_b1_yes"] <= 0.70)]
            modl = fit_offset_logit(trm[feats].to_numpy(float), trm["y_yes"].to_numpy(float),
                                    trm["offset_logit"].to_numpy(float), LAM_RIDGE)
            out["models"][tag][market] = {
                "n_train_tickers": int(len(trm)), "n_feats": int(len(feats)),
                "train_ll": safe(modl["train_ll"]), "w0": safe(modl["w"][0], 6),
                "coef_top": sorted([{"feat": f, "coef": safe(c, 6)}
                                    for f, c in zip(feats, modl["w"][1:])],
                                   key=lambda x: abs(x["coef"] or 0), reverse=True)[:12]}
            fm = f3_tick["market"] == market
            f3_tick.loc[fm, tag] = predict_offset_logit(
                modl, f3_tick.loc[fm, feats].to_numpy(float),
                f3_tick.loc[fm, "offset_logit"].to_numpy(float))
    legs = fair_to_side_legs(f3_tick, model_cols=MODELS, is_f3=True)
    legs["ask"] = np.clip(legs["ask"].astype(float), 0.01, 0.99)
    legs["p_b1_side"] = np.clip(legs["p_b1_side"].astype(float), 0.005, 0.995)
    out["legs_summary"] = {"n_legs": int(len(legs)), "n_tickers": int(f3_tick["ticker"].nunique()),
                           "n_games": int(legs["gid"].nunique()), "n_dates": int(legs["date"].nunique())}
    for band, _lo, _hi in BANDS:
        out["bands"][band] = {}
        for market in ["total", "spread"]:
            bd = legs[(legs["band"] == band) & (legs["market"] == market)].copy().reset_index(drop=True)
            if len(bd) == 0:
                out["bands"][band][market] = {"_empty": True}
                continue
            rec_m = {}
            for tag in MODELS:
                rec_m[tag] = {}
                for arm in F3_ARMS:
                    msk = arm_mask(bd, arm, thr[market]).to_numpy(bool)
                    rec_m[tag][arm] = eval_f3_cell(bd, msk, f"{band}__{market}", arm, tag, tests)
                rec_m[tag]["_band_n"] = int(len(bd))
                rec_m[tag]["_n_dates"] = int(bd["date"].nunique())
            out["bands"][band][market] = rec_m
    log(f"F3 study legs={len(legs):,} dates={legs['date'].nunique()} "
        f"35_65={int((legs['band']=='35_65').sum()):,} 75_89={int((legs['band']=='75_89').sum()):,}")
    return out, f3_tick, legs, mod


# ---------------------------------------------------------------------------
# Maker fill-conditional diagnostic (shadow_sim guardrail + quote_time_log)
# ---------------------------------------------------------------------------
def run_maker_diag(f3_tick, f3_legs, hist_tick, tests):
    log("running maker_fill_simulator on shadow_sim.parquet + quote_time_log diagnostic...")
    out = {"available": False, "source": "fbq404_work/shadow_sim.parquet"}
    try:
        sdf = sim.standardize_shadow_cache(SHADOW_SIM_PATH)
        sdf["series"] = sdf["series"].astype(str)
        sdf["ticker"] = sdf["ticker"].astype(str)
        sdf["side_l"] = sdf["side"].astype(str).str.lower()
        nhl = sdf[sdf["sport"] == "NHL"].copy()
        panel_keys = set(zip(f3_legs["ticker"].astype(str),
                             np.where(f3_legs["side_yes"] == 1, "yes", "no")))
        overlap = int(sum(1 for k in zip(nhl["ticker"], nhl["side_l"]) if k in panel_keys))
        out.update({"available": True, "n_rows_total": int(len(sdf)), "n_rows_nhl": int(len(nhl)),
                    "nhl_series_counts": {str(k): int(v) for k, v in nhl["series"].value_counts().items()},
                    "panel_tickers": int(f3_tick["ticker"].nunique()),
                    "overlap_rows_nhl_panel": overlap,
                    "target_series": ["KXNHLTOTAL", "KXNHLSPREAD"],
                    "note": "shadow_sim has zero KXNHLTOTAL/KXNHLSPREAD rows -> no maker claim/gate"})
    except Exception as e:
        out["error"] = str(e)
        log(f"maker shadow standardize error: {e}")
    # quote_time_log strict-rule diagnostic (same rule as maker_fill_simulator)
    diag = {"cells": [], "formal": []}
    try:
        files = sorted(glob.glob(os.path.join(ROOT, "research", "model_continuous",
                                              "quote_time_log", "log", "*.parquet")))
        farr = "['" + "','".join(files) + "']"
        con = duckdb.connect()
        q = f"""
            SELECT ticker, series, side, quote_bid AS bid, quote_ask AS ask,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, game_key
            FROM (SELECT ticker, series, side, bid AS quote_bid, ask AS quote_ask,
                         snapshot_ts_utc, game_start_utc, minutes_to_tip, game_key,
                         pregame, ask_valid
                  FROM read_parquet({farr}, union_by_name=True)
                  WHERE series IN ('KXNHLTOTAL','KXNHLSPREAD')
                    AND snapshot_ts_utc >= '2026-12-01') t
            WHERE pregame AND ask_valid AND minutes_to_tip > 0 AND minutes_to_tip <= 300
              AND bid > 0 AND ask > 0 AND ask < 1 AND (ask - bid) >= 0 AND (ask - bid) <= {SPREAD_MAX}
        """
        qd = con.execute(q).df()
        con.close()
        if len(qd):
            qd["snapshot_ts_utc"] = pd.to_datetime(qd["snapshot_ts_utc"], utc=True, errors="coerce")
            qd["game_start_utc"] = pd.to_datetime(qd["game_start_utc"], utc=True, errors="coerce")
            qd["ts"] = qd["snapshot_ts_utc"]
            qd["side"] = qd["side"].astype(str).str.lower()
            qd["slate_date"] = qd["game_start_utc"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
            qd = qd[~qd["slate_date"].str[5:10].isin(BAD_MMDD)].copy()
            tm = f3_tick[["ticker", "gid", "date", "y_yes", "v528_full"]].drop_duplicates("ticker")
            qd = qd.merge(tm, on="ticker", how="inner")
            qd["hit"] = np.where(qd["side"] == "yes", qd["y_yes"], 1.0 - qd["y_yes"]).astype(float)
            qd["model_p"] = np.where(qd["side"] == "yes", qd["v528_full"], 1.0 - qd["v528_full"])
            qd["bid"] = pd.to_numeric(qd["bid"], errors="coerce")
            qd["ask"] = pd.to_numeric(qd["ask"], errors="coerce")
            qd["minutes_to_tip"] = pd.to_numeric(qd["minutes_to_tip"], errors="coerce")
            qd = qd.sort_values(["ticker", "side", "ts"]).reset_index(drop=True)
            qd = sim.add_future_min_ask(qd)
            ent = sim.add_resting_orders(qd, target_bins=sim.TARGET_BINS, require_future=True)
            ent["side_yes"] = (ent["side"] == "yes").astype(int)
            ent = ent.merge(f3_legs[["ticker", "side_yes", "band", "market", "gid", "date",
                                     "arm_chaos_metric", "arm_pace_metric", "arm_pull_metric",
                                     "arm_3in4road_metric", "backup_any_likely", "backup_team_likely",
                                     "gsax_absdiff_exp", "conf_backup_ticker", "conf_ticker"]],
                            on=["ticker", "side_yes"], how="inner", suffixes=("", "_leg"))
            ent["gid"] = ent["gid_leg"].astype(str)
            ent["slate_date"] = ent["date_leg"].astype(str)
            ent = ent.drop_duplicates(["ticker", "side", "horizon"], keep="first")
            thr = compute_thresholds(hist_tick)
            maker_arms = ["ALL", "BACKUP_TEAM", "THREE_IN_FOUR_ROAD", "CHAOS_HIGH",
                          "HIGH_PACE_OPP", "PULL_AGGR_HIGH"]
            made = 0
            for band, _lo, _hi in BANDS:
                for market in ["total", "spread"]:
                    for arm in maker_arms:
                        for h in [60, 30, 15]:
                            for lcol, fcol, vname in [("L_bid", "fill_bid", "bid"),
                                                      ("L_1c", "fill_1c", "bid1c")]:
                                z = ent[(ent["band"] == band) & (ent["market"] == market)
                                        & (ent["horizon"] == h)]
                                if band != "35_65":
                                    continue
                                m = arm_mask(z, arm, thr[market])
                                z = z[m.to_numpy(bool)]
                                if len(z) < 20:
                                    continue
                                st = sim.cell_stats(z, lcol, fcol, B=B_BOOT,
                                                    seed=SEED + 7000 + made, rate=FEE_MAKER,
                                                    include_date=True)
                                if st is None:
                                    continue
                                pt = st["point"]; cg = st.get("ci_gid", {}); cd = st.get("ci_date", {})
                                rec = {"band": band, "market": market, "arm": arm,
                                       "horizon_min": h, "variant": vname,
                                       "n": int(pt.get("n", 0)), "n_fill": int(pt.get("n_fill", 0)),
                                       "n_dates": int(pt.get("n_dates") or 0),
                                       "n_games": int(pt.get("n_games") or 0),
                                       "fill_rate": safe(pt.get("fill_rate")),
                                       "y_all": safe(pt.get("y_all")), "y_fill": safe(pt.get("y_fill")),
                                       "adverse_vs_all": safe(pt.get("adverse_vs_all")),
                                       "roi_fill_ceil": safe(pt.get("roi_fill_ceil")),
                                       "roi_uncond_ceil": safe(pt.get("roi_uncond_ceil")),
                                       "roi_fill_ci_gid": cg.get("roi_fill_ceil"),
                                       "roi_fill_ci_date": cd.get("roi_fill_ceil"),
                                       "adv_ci_gid": cg.get("adverse_vs_all"),
                                       "adv_ci_date": cd.get("adverse_vs_all")}
                                diag["cells"].append(rec)
                                pref = f"MAKER|F3|{band}__{market}|{arm}|{vname}|h{h}"
                                if rec["n"] >= 20:
                                    add_formal(tests, pref + "|roi_fill_ceil", "FBQ528_MAKER_DIAG", "F3",
                                               "maker_roi_fill_ceil", rec["roi_fill_ceil"],
                                               rec["roi_fill_ci_gid"], rec["roi_fill_ci_date"],
                                               cg.get("p_roi_fill_pos"), cd.get("p_roi_fill_pos"),
                                               rec["n_fill"], rec["n"],
                                               {"band_market": f"{band}__{market}", "arm": arm,
                                                "horizon_min": h, "variant": vname,
                                                "n_dates": rec["n_dates"], "n_games": rec["n_games"],
                                                "diagnostic_only": True})
                                made += 1
            diag["n_cells"] = len(diag["cells"])
            diag["note"] = ("quote_time_log strict min ask<=L fill rule; B=2000 gid/date bootstrap; "
                            "diagnostic only because shadow_sim has zero game-line overlap")
            log(f"maker quote_time_log diagnostic cells={diag['n_cells']}")
    except Exception as e:
        diag["error"] = str(e)
        log(f"maker quote_time_log diagnostic error: {e}")
    out["quote_time_log_diagnostic"] = diag
    return out


# ---------------------------------------------------------------------------
# Gates + formal summary (B=2000 gid/date clustered, BH/Holm)
# ---------------------------------------------------------------------------
def _ci_gt0(ci):
    return bool(isinstance(ci, (list, tuple)) and len(ci) == 2 and ci[0] is not None and ci[0] > 0)


def formal_summary(tests):
    apply_multiplicity(tests)
    def cnt(key):
        return int(sum(1 for t in tests if t.get(key) is not None and t[key] <= 0.05))
    fam = {}
    for t in tests:
        f = t["family"]
        d = fam.setdefault(f, {"n": 0, "q_bh_gid_le05": 0, "q_bh_date_le05": 0,
                               "holm_gid_le05": 0, "holm_date_le05": 0,
                               "q_fam_date_le05": 0})
        d["n"] += 1
        for k, kk in [("q_bh_p_gid", "q_bh_gid_le05"), ("q_bh_p_date", "q_bh_date_le05"),
                      ("p_holm_p_gid", "holm_gid_le05"), ("p_holm_p_date", "holm_date_le05"),
                      ("q_fam_p_date", "q_fam_date_le05")]:
            v = t.get(k)
            if v is not None and v <= 0.05:
                d[kk] += 1
        fam[f] = d
    return {"n_tests": int(len(tests)),
            "n_q_bh_gid_le05": cnt("q_bh_p_gid"), "n_q_bh_date_le05": cnt("q_bh_p_date"),
            "n_holm_gid_le05": cnt("p_holm_p_gid"), "n_holm_date_le05": cnt("p_holm_p_date"),
            "n_q_fam_date_le05": cnt("q_fam_p_date"), "by_family": fam}


def decide_gates(hist_out, f3_out, tests):
    hist_pass = {}
    for t in tests:
        if t["family"] not in ("FBQ528_HIST_DBRIER", "FBQ528_HIST_DLL"):
            continue
        parts = str(t["id"]).split("|")
        if len(parts) < 5:
            continue
        tag, fold, bm, arm, metric = parts[:5]
        ok = (_ci_gt0(t.get("ci_gid")) and _ci_gt0(t.get("ci_date"))
              and t.get("q_bh_p_gid") is not None and t["q_bh_p_gid"] <= 0.05
              and t.get("q_bh_p_date") is not None and t["q_bh_p_date"] <= 0.05)
        if ok:
            hist_pass.setdefault((tag, bm, arm, metric), {})[fold] = {
                "est": t.get("est"), "ci_gid": t.get("ci_gid"), "ci_date": t.get("ci_date"),
                "q_bh_date": t.get("q_bh_p_date")}
    f3_pass = {}
    for t in tests:
        if t["family"] != "FBQ528_F3_TAKER_ROI":
            continue
        parts = str(t["id"]).split("|")
        if len(parts) < 5:
            continue
        tag, fold, bm, arm, metric = parts[:5]
        nd = (t.get("extra") or {}).get("n_dates") or 0
        ok = (_ci_gt0(t.get("ci_gid")) and _ci_gt0(t.get("ci_date"))
              and t.get("est") is not None and t["est"] > 0 and nd >= 15
              and t.get("q_bh_p_date") is not None and t["q_bh_p_date"] <= 0.05)
        if ok:
            f3_pass[(tag, bm, arm)] = {
                "est": t.get("est"), "ci_gid": t.get("ci_gid"), "ci_date": t.get("ci_date"),
                "q_bh_date": t.get("q_bh_p_date"), "n_dates": nd, "n_a": t.get("n_a")}
    edge_hits, deployable_hits = [], []
    for (tag, bm, arm, metric), folds in hist_pass.items():
        if "F1" in folds and "F2" in folds:
            hit = {"model": tag, "band_market": bm, "arm": arm, "metric": metric,
                   "F1": folds["F1"], "F2": folds["F2"]}
            if (tag, bm, arm) in f3_pass:
                hit["F3_taker"] = f3_pass[(tag, bm, arm)]
                edge_hits.append(hit)
            deployable_hits.append(hit)
    # optional maker diagnostic adverse-selection reduction check (never gates without shadow overlap)
    verdict = "EDGE" if edge_hits else ("DEPLOYABLE FIX" if deployable_hits else "NO EDGE")
    return {"verdict": verdict, "EDGE": bool(edge_hits),
            "DEPLOYABLE_FIX": bool(deployable_hits),
            "edge_hits": edge_hits, "deployable_hits": deployable_hits,
            "n_hist_cells_passing": int(len(hist_pass)), "n_f3_cells_passing": int(len(f3_pass)),
            "f3_pass": [{"model": k[0], "band_market": k[1], "arm": k[2], **v}
                        for k, v in f3_pass.items()]}


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute on primary F3 taker rows
# ---------------------------------------------------------------------------
def run_frozen_eval(legs, gates):
    log("running frozen_evaluator + blind_recompute on primary F3 taker rows...")
    fsum = dict(preds_rows=0, variant=None)
    blind_summary = None
    try:
        sub = None; variant = None; pcol = "p_v528_full"
        if gates.get("edge_hits"):
            h = gates["edge_hits"][0]
            band, market = h["band_market"].rsplit("__", 1)
            mask = ((legs["band"] == band) & (legs["market"] == market)
                    & legs["p_" + h["model"]].notna())
            if h["arm"] == "ALL":
                arm_ok = pd.Series(True, index=legs.index)
            else:
                arm_ok = arm_mask(legs, h["arm"], {"chaos": -1e9, "pace": -1e9, "pull": -1e9})
            mask = mask & arm_ok
            if int(mask.sum()) >= 40:
                sub = legs[mask].copy()
                variant = f"FBQ528_F3_{h['model']}_{band}_{market}_{h['arm']}"
                pcol = "p_" + h["model"]
        if sub is None:
            mask = ((legs["band"] == PRIMARY_BAND) & legs["p_v528_full"].notna())
            sub = legs[mask].copy()
            variant = f"FBQ528_F3_v528_full_{PRIMARY_BAND}_ALL"
        if len(sub) < 40:
            for b in ["35_65", "75_89"]:
                mask = (legs["band"] == b) & legs["p_v528_full"].notna()
                if int(mask.sum()) >= 40:
                    sub = legs[mask].copy()
                    variant = f"FBQ528_F3_v528_full_{b}_ALL"
                    break
        fsum["variant"] = variant
        if sub is None or len(sub) < 40:
            fsum["error"] = "fewer than 40 primary rows"
            return fsum, blind_summary
        pdf = pd.DataFrame({
            "outcome": sub["y"].astype(int).to_numpy(),
            "p_market": np.clip(sub["ask"].to_numpy(float), 0.01, 0.99),
            "p_model": np.clip(sub[pcol].to_numpy(float), 0.005, 0.995),
            "p_close": np.clip(sub["p_b1_side"].to_numpy(float), 0.005, 0.995),
            "date": sub["date"].astype(str).to_numpy(),
            "gid": sub["gid"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        fsum["n_dates"] = int(sub["date"].nunique())
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", FROZEN_EVAL, "eval", "--preds", TMP_PREDS,
               "--study-id", "FBQ528", "--variant-id", variant,
               "--family", "fbq528_nhl_chaos_goal_index", "--status", "discard",
               "--liquidity", "taker", "--stake", "dollar", "--no-log", "--out", TMP_EVAL]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "n_priced", "hit_rate", "roi_pre_fee", "roi_post_fee",
                    "p_value_roi_post_fee_le0", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss"]
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "roi_post_fee", "brier_model"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", BLIND_RECOMPUTE, "--preds", TMP_PREDS,
                    "--claimed", TMP_CLAIM, "--tol", "0.01", "--min-n", "40",
                    "--liquidity", "taker", "--stake", "dollar", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:],
                    "stderr": br.stderr[-300:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:],
                      "stderr": br.stderr[-300:], "code": br.returncode}
            if isinstance(bj, dict):
                blind_summary = {k: bj.get(k) for k in
                                 ["result", "tol", "n_recomputed", "split",
                                  "comparisons", "blocks", "notes"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (TMP_PREDS, TMP_EVAL, TMP_CLAIM):
            try:
                os.remove(pth)
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp files deleted")
    return fsum, blind_summary


# ---------------------------------------------------------------------------
# Report + Master append + Main
# ---------------------------------------------------------------------------
def _f(x, d=4):
    try:
        if x is None:
            return "NA"
        v = float(x)
        if not np.isfinite(v):
            return "NA"
        return f"{v:.{d}f}"
    except Exception:
        return "NA"


def _ci(ci, d=4):
    if not isinstance(ci, (list, tuple)) or len(ci) != 2 or ci[0] is None:
        return "[NA,NA]"
    return f"[{_f(ci[0], d)},{_f(ci[1], d)}]"


def write_report(res):
    g = res["gates"]; cov = res["data_coverage"]; fs = res["formal_summary"]
    L = []
    L.append("# FBQ-528: NHL Chaos-Goal Index (Tempo x Backup-GSAx Gap x 3-in-4 Road Fatigue x EN-Pull) -> Alt-Total / Team-Total Tails")
    L.append("")
    L.append(f"- Generated: {res['generated_utc']} UTC; runtime={res['runtime_sec']:.1f}s; B={B_BOOT} gid/ET-date clustered bootstrap.")
    L.append(f"- **Verdict: `{g['verdict']}`** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}).")
    L.append(f"- Formal cells={fs['n_tests']:,}; global BH q<=0.05 gid/date={fs['n_q_bh_gid_le05']}/{fs['n_q_bh_date_le05']}; "
             f"Holm gid/date={fs['n_holm_gid_le05']}/{fs['n_holm_date_le05']}.")
    L.append("")
    L.append("## 1. Pass/Fail gates")
    L.append(f"- EDGE requires F1+F2 Brier/log-loss beats vs `B1_market_close` (clustered CI>0, BH q<=0.05) "
             f"AND F3 positive net-of-fee taker ROI on 15+ ET dates (CI>0, BH q<=0.05).")
    L.append(f"- Hist cells passing q<=0.05 CI>0: {g['n_hist_cells_passing']}; F3 taker cells passing: {g['n_f3_cells_passing']}.")
    L.append(f"- EDGE hits: {len(g['edge_hits'])}; DEPLOYABLE FIX hits: {len(g['deployable_hits'])}.")
    if g["edge_hits"]:
        for h in g["edge_hits"][:8]:
            L.append(f"  - `{h['model']} {h['band_market']} {h['arm']} {h['metric']}`: "
                     f"F1 d={_f(h['F1']['est'])} q={_f(h['F1']['q_bh_date'],6)}, "
                     f"F2 d={_f(h['F2']['est'])} q={_f(h['F2']['q_bh_date'],6)}, "
                     f"F3 ROI={_f(h['F3_taker'].get('est'))} "
                     f"CI_date={_ci(h['F3_taker'].get('ci_date'))} n_dates={h['F3_taker'].get('n_dates')}")
    if g["f3_pass"]:
        L.append("- F3 taker cells passing global gate:")
        for h in g["f3_pass"][:10]:
            L.append(f"  - `{h['model']} {h['band_market']} {h['arm']}`: ROI={_f(h.get('est'))}, "
                     f"CI_date={_ci(h.get('ci_date'))}, q={_f(h.get('q_bh_date'),6)}, n={h.get('n_a')}, dates={h.get('n_dates')}")
    L.append("")
    L.append("## 2. Data, splits, and CoS-064 guardrails")
    hc = cov["hist"]
    L.append(f"- F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; zero gid/date overlap; Nov 28-29 excluded.")
    L.append(f"- F1/F2 hist games={hc['hist_games']:,} ({hc['date_min']}..{hc['date_max']}); "
             f"closing anchors `close_tot`/`close_p_over`/`close_p_ml` from games_analysis.pkl; "
             f"devig corr={_f(hc.get('devig_close_p_over_corr'))}; **translated_main_fair rows used=0**.")
    qc = cov["quote_time_log_global"]
    L.append(f"- Global quote_time_log Dec-2026: rows={qc['rows']:,}, tickers={qc['unique_tickers']:,}, "
             f"ticker-sides={qc['unique_ticker_sides']:,}, games={qc['unique_games']:,}, ET dates={qc['et_dates']} "
             f"({qc['date_min']}..{qc['date_max']}); results.jsonl rows={cov['results_jsonl']['n_rows']:,}, "
             f"ET dates={cov['results_jsonl']['unique_settled_dates']} (zero KXNHLTOTAL/KXNHLSPREAD rows); "
             f"global full-F3 coverage gate={cov['full_f3_coverage_gate']}.")
    L.append(f"- F3 Kalshi tickers={cov['f3_tickers']:,}; band side legs={cov['f3_side_legs_band']:,}; "
             f"ET dates={cov['f3_dates']} ({cov['f3_date_min']}..{cov['f3_date_max']}); games={cov['f3_games']}; "
             f"unmatched tickers={cov['f3_unmatched']}; spread<=0.05; exact ceil taker fee; DNP/unmatched excluded.")
    sv = cov["settlement_validation"]
    L.append(f"- Settlement validation vs Kalshi settled JSON: total rate={_f(sv['total']['rate'])}, "
             f"spread rate={_f(sv['spread']['rate'])}, panel total={_f(sv['panel_total']['rate'])}, "
             f"panel spread={_f(sv['panel_spread']['rate'])} (box finals; results.jsonl lacks game-line rows).")
    cf = cov["f3_features"]
    L.append(f"- Causal goalie features: merge_ok={_f(hc.get('goalie_primary_merge_ok'))}, p_backup mean={_f(cf.get('p_backup_mean'))}, "
             f"prior GSAx nonzero={_f(cf.get('gsax_prior_nonzero'))}; strict pre-tip CONFIRMED team rows="
             f"{cf.get('confirmed_pretip_team_rows')} games={cf.get('confirmed_pretip_games')} dates={cf.get('confirmed_pretip_dates')} "
             f"name_match={_f(cf.get('confirmed_name_match_rate'))}.")
    oa = cov["odds_hist_audit"]
    L.append(f"- Read-only odds_hist audit: opened={oa.get('opened_mode')}, writes={oa.get('writes')}, "
             f"NHL team total/spread rows={oa.get('nhl_team_total_spread_rows')} (market rows: {oa.get('nhl_markets')}).")
    L.append("- shadow_quotes.db absent; `fbq404_work/shadow_sim.parquet` used via maker_fill_simulator.py.")
    L.append("")
    L.append("## 3. Models, features, and thresholds")
    L.append(f"- `B1_market_close`: train-only empirical residual location-scale vs closing total/prob/ML anchors. "
             f"`B1_cont` Gaussian 1.8-sigma is reported only as contrast.")
    L.append(f"- Models fit on historical train tickers in B1-fair [0.10,0.90] total / [0.10,0.70] spread with L2 (lambda={LAM_RIDGE}) offset by logit(B1_fair).")
    L.append(f"- Feature sets: `v528_chaos` ({len(CHAOS_TOTAL)} total / {len(CHAOS_SPREAD)} spread), "
             f"`v528_fatigue` ({len(FATIGUE_TOTAL)}/{len(FATIGUE_SPREAD)}), `v528_full` ({len(FULL_TOTAL)}/{len(FULL_SPREAD)}).")
    L.append(f"- Bands: {BANDS} (primary {PRIMARY_BAND}); historical band by B1 side fair, F3 band by real ask. Arms: {ARMS}.")
    L.append(f"- F3 thresholds (train pooled hist): `{json.dumps(_json_clean(res['f3_thresholds']), default=str)}`.")
    L.append("- Creative t2735u candidates included: backup-prob x GSAx gap, goalie volatility x pace, 3-in-4 road x opponent pace/pull, "
             "pull x trailing/close/pace, empty-net exposure, two-way rush index, weak-goalie-opponent x rush pace, line-relative interactions.")
    L.append("")
    L.append("## 4. F1 / F2 historical bands and performance")
    for band, bc in res["hist_band_counts"].items():
        L.append(f"- Hist `{band}` band side legs={bc['n']:,} (YES={bc['yes']:,}, NO={bc['no']:,}; games={bc['n_games']:,}, dates={bc['n_dates']}); by_market={bc['by_market']}.")
    for fold in ["F1", "F2"]:
        fd = res["hist_results"]["data"].get(fold, {})
        L.append(f"- {fold}: train={fd.get('train_n_games')} games, test={fd.get('test_n_games')} games, "
                 f"gid_overlap={fd.get('gid_overlap')}, date_overlap={fd.get('date_overlap')}.")
        bc = res["hist_results"].get("b1_contrast", {}).get(fold, {})
        for k, v in bc.items():
            L.append(f"  - B1 contrast {k}: Brier B1_market_close={_f(v['brier_b1_market_close'])} vs B1_cont={_f(v['brier_b1_cont_gaussian'])}; "
                     f"LogLoss {_f(v['logloss_b1_market_close'])} vs {_f(v['logloss_b1_cont_gaussian'])} (n={v['n']:,}).")
        rows = []
        for band in [b[0] for b in BANDS]:
            for market in ["total", "spread"]:
                rec = res["hist_results"].get("folds", {}).get(fold, {}).get(band, {}).get(market, {})
                for tag in MODELS:
                    for arm in ARMS:
                        c = rec.get(tag, {}).get(arm, {})
                        if isinstance(c, dict) and c.get("n", 0) >= 20:
                            rows.append((band, market, tag, arm, c))
        rows.sort(key=lambda x: (x[4].get("dBrier") or -9e9), reverse=True)
        L.append(f"  - Top 6 cells by dBrier ({fold}):")
        for band, market, tag, arm, c in rows[:6]:
            L.append(f"    - {band} {market} {tag} {arm} n={c['n']} hit={_f(c['hit'])} Brier B1={_f(c['brier_b1'])}/M={_f(c['brier_model'])} "
                     f"dBrier={_f(c['dBrier'])} {_ci(c['dBrier_ci_date'])} qdate={_f(c.get('p_dBrier_date'),6)}; "
                     f"dLL={_f(c['dLogLoss'])} {_ci(c['dLogLoss_ci_date'])} qdate={_f(c.get('p_dLogLoss_date'),6)}")
    L.append("")
    L.append("## 5. F3 real-ask performance (Dec-2026 ET dates)")
    for band, bc in res["f3_band_counts"].items():
        L.append(f"- F3 `{band}` band side legs={bc['n']:,} (YES={bc['yes']:,}, NO={bc['no']:,}; games={bc['n_games']:,}, dates={bc['n_dates']}); "
                 f"by_market={bc['by_market']}; backup_any={bc.get('backup_any')}, backup_team={bc.get('backup_team')}, "
                 f"3in4road={bc.get('three_in_four_road')}, confirmed={bc.get('confirmed_pretip')}, confirmed_backup={bc.get('confirmed_backup')}.")
    rows = []
    for band in [b[0] for b in BANDS]:
        for market in ["total", "spread"]:
            rec = res["f3_results"].get("bands", {}).get(band, {}).get(market, {})
            for tag in MODELS:
                for arm in F3_ARMS:
                    c = rec.get(tag, {}).get(arm, {})
                    if isinstance(c, dict) and c.get("n", 0) >= 20:
                        rows.append((band, market, tag, arm, c))
    rows.sort(key=lambda x: (x[4].get("taker_roi_ceil") if x[4].get("taker_roi_ceil") is not None else -9e9), reverse=True)
    L.append("- Top 12 F3 cells by net-of-fee taker ROI (exact ceil fee):")
    for band, market, tag, arm, c in rows[:12]:
        L.append(f"  - {band} {market} {tag} {arm} n={c['n']} dates={c['n_dates']} games={c['n_games']} hit={_f(c['hit'])} ask={_f(c['mean_ask'])} "
                 f"ROI={_f(c['taker_roi_ceil'])} CI_date={_ci(c['roi_ci_date'])} p_le0_date={_f(c.get('p_le0_date'),6)}; "
                 f"hit-ask={_f(c['hit_minus_ask'])} {_ci(c['hit_minus_ask_ci_date'])} p_date={_f(c.get('hit_minus_ask_p_date'),6)}; "
                 f"dBrier={_f(c['dBrier'])} {_ci(c['dBrier_ci_date'])} p_date={_f(c.get('p_dBrier_date'),6)}")
    L.append("")
    L.append("## 6. Maker adverse-selection simulation")
    ms = res.get("maker_sim", {})
    L.append(f"- shadow_sim.parquet via maker_fill_simulator.py: total rows={ms.get('n_rows_total')}, NHL rows={ms.get('n_rows_nhl')}, "
             f"NHL series={ms.get('nhl_series_counts')}, overlap with FBQ-528 panel={ms.get('overlap_rows_nhl_panel')}; "
             f"target KXNHLTOTAL/KXNHLSPREAD present={ms.get('target_series')}. **No maker claim/gate from shadow cache (zero overlap).**")
    qd = ms.get("quote_time_log_diagnostic", {})
    L.append(f"- Diagnostic-only quote_time_log fill sim (strict min ask<=L at bid / bid+1c, maker ceil fee 1/1.75%; B=2000): cells={qd.get('n_cells')} "
             f"(error={qd.get('error')}).")
    cells = qd.get("cells", [])
    cells_sorted = sorted(cells, key=lambda x: (x.get("roi_fill_ceil") if x.get("roi_fill_ceil") is not None else -9), reverse=True)
    for c in cells_sorted[:8]:
        L.append(f"  - {c['band']} {c['market']} {c['arm']} h={c['horizon_min']}m {c['variant']} n={c['n']} fill={c['n_fill']} "
                 f"rate={_f(c['fill_rate'],3)} y_all={_f(c['y_all'])} y_fill={_f(c['y_fill'])} AS={_f(c['adverse_vs_all'])} "
                 f"ROI_fill={_f(c['roi_fill_ceil'])} CI_gid={_ci(c['roi_fill_ci_gid'])} CI_date={_ci(c['roi_fill_ci_date'])}")
    L.append("")
    L.append("## 7. Frozen evaluator + blind recompute")
    fe = res.get("frozen_evaluator", {})
    L.append(f"- Variant `{fe.get('variant')}`, rows={fe.get('preds_rows')}, dates={fe.get('n_dates')}.")
    L.append(f"- frozen_evaluator error={fe.get('error')}; metrics=`{json.dumps(_json_clean(fe.get('metrics')), default=str)[:700]}`")
    L.append(f"- blind_recompute=`{json.dumps(_json_clean(res.get('blind_recompute')), default=str)[:800]}`")
    L.append("- All temporary prediction files deleted after evaluation.")
    L.append("")
    L.append("## 8. Limitations")
    L.append("- F3 KXNHLTOTAL/KXNHLSPREAD real-ask window is Dec-2026 only (16 ET dates after spread<=0.05/filters; global quote_time_log 23 ET dates); per-cell date counts can be <15 for narrow arms/bands.")
    L.append("- 2023-24 goalie logs are synthetic from team_games starter ids; GSAx gap for 2023-24 falls back to 0 unless prior-season Moneypuck data exists (none for 2023-24).")
    L.append("- results.jsonl has no KXNHLTOTAL/KXNHLSPREAD settled rows; settlement is box finals validated against Kalshi settled JSON.")
    L.append("- Maker adverse-selection gate cannot be certified from shadow_sim (zero game-line rows); quote_time_log maker sim is diagnostic only.")
    L.append("- B1_market_close uses de-vig consensus closing anchors from games_analysis.pkl; real-vig audit correlation is reported.")
    L.append("")
    L.append("## 9. Artifacts")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`")
    L.append(f"- Metrics: `research/freebuff_runs/{STEM}.json`")
    L.append(f"- Report: `research/freebuff_runs/{STEM}.md`")
    L.append("- 5-line summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`.")
    open(MD_PATH, "w").write("\n".join(L) + "\n")
    log(f"wrote report {MD_PATH} ({len(L)} lines)")


def append_master(res):
    g = res["gates"]; cov = res["data_coverage"]; fs = res["formal_summary"]
    f3d = res["f3_band_counts"]
    lines = [
        "",
        "## FBQ-528 verified summary (2026-12-25)",
        f"1. **FBQ-528 NHL Chaos-Goal Index (tempo x backup-GSAx gap x 3-in-4 road fatigue x EN-pull) alt totals/spreads: verdict={g['verdict']}** "
        f"(EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; formal={fs['n_tests']}, "
        f"BH q<=0.05 gid/date={fs['n_q_bh_gid_le05']}/{fs['n_q_bh_date_le05']}, Holm={fs['n_holm_gid_le05']}/{fs['n_holm_date_le05']}; B=2000 gid/date bootstrap).",
        f"2. **Data/coverage:** F1/F2 real-vig closing games={cov['hist']['hist_games']:,} (translated_main_fair used=0); "
        f"F3 real Kalshi tickers={cov['f3_tickers']:,} / band legs={cov['f3_side_legs_band']:,} / {cov['f3_dates']} ET dates "
        f"({cov['f3_date_min']}..{cov['f3_date_max']}) / {cov['f3_games']} games; global quote_time_log+results gate={cov['full_f3_coverage_gate']}; "
        f"box-vs-Kalshi settlement validation total/spread={_f(cov['settlement_validation']['total']['rate'])}/{_f(cov['settlement_validation']['spread']['rate'])}; "
        f"odd_hist NHL game-line rows={cov['odds_hist_audit'].get('nhl_team_total_spread_rows')} (ro, 0 writes).",
        f"3. **Results:** F3 35_65c legs={f3d.get('35_65', {}).get('n', 0):,}, 75_89c legs={f3d.get('75_89', {}).get('n', 0):,}; "
        f"hist passing cells={g['n_hist_cells_passing']}, F3 passing cells={g['n_f3_cells_passing']}, edge_hits={len(g['edge_hits'])}, deployable_hits={len(g['deployable_hits'])}; "
        f"maker shadow overlap rows={res.get('maker_sim', {}).get('overlap_rows_nhl_panel')} (zero KXNHLTOTAL/KXNHLSPREAD in shadow_sim; diagnostic qtl cells={res.get('maker_sim', {}).get('quote_time_log_diagnostic', {}).get('n_cells')}).",
        f"4. **Guardrails:** zero translated_main_fair/synthetic-ask rows; F1/F2 real-vig close anchors; F3 real asks spread<=0.05 exact ceil fees ET slate_date Nov 28-29 excluded; "
        f"maker_fill_simulator.py run on shadow_sim.parquet; frozen_evaluator={res.get('frozen_evaluator', {}).get('metrics', {}).get('roi_post_fee')} ROI, "
        f"blind={res.get('blind_recompute', {}).get('result') if isinstance(res.get('blind_recompute'), dict) else None}; temp preds deleted.",
        f"5. **Artifacts:** `research/freebuff_runs/{STEM}.py`, `{STEM}.json`, `{STEM}.md`, this 5-line append; no SQLite writes/live wiring/API/secrets/bets/git push.",
    ]
    if os.path.exists(MASTER_PATH):
        try:
            txt = open(MASTER_PATH, encoding="utf-8", errors="ignore").read()
            if "## FBQ-528 verified summary" in txt:
                log("MASTER_FINDINGS already has FBQ-528 summary; skip duplicate append")
                return
        except Exception:
            pass
    with open(MASTER_PATH, "a") as fh:
        fh.write("\n".join(lines) + "\n")
    log("appended 5-line summary to MASTER_FINDINGS.md")


def _guard_no_overwrite():
    rel = os.path.relpath(JSON_PATH, ROOT)
    relmd = os.path.relpath(MD_PATH, ROOT)
    for r in [rel, relmd]:
        cp = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch", r],
                            capture_output=True, text=True)
        if cp.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: {r} is git-tracked; stop cleanly")


def main():
    _guard_no_overwrite()
    tests = []
    team_all = build_team_all()
    mp_map, prior, rosters = load_mp_prior()
    team_all, goallogs = build_goalie_depth(team_all, mp_map, prior, rosters)
    gm_raw = game_feature_frame(team_all)
    hist, audit_hist = build_hist_games(team_all)
    qdf, coverage = build_f3_quote_panel()
    flags = pd.DataFrame()
    try:
        flags = build_goalie_flags_actual()
    except Exception as e:
        log(f"WARN build_goalie_flags_actual failed: {e}")
    f3_panel, conf, feat_cov = build_f3_panel(qdf, gm_raw, flags)
    settlement = validate_settlement(f3_panel, gm_raw)
    odds_audit = audit_odds_hist_readonly()
    hist_out = eval_hist_models(hist, tests)
    f3_out, f3_tick, legs, mod_f3 = eval_f3_models(f3_panel, hist, tests)
    mod_hist = fit_b1_market(hist)
    hist_tick_for_maker = make_hist_tickers(hist, b1_predict_games(mod_hist, hist))
    if os.environ.get("FBQ528_SKIP_MAKER") == "1":
        maker = {"available": False, "skipped": "FBQ528_SKIP_MAKER=1",
                 "quote_time_log_diagnostic": {"cells": [], "n_cells": 0}}
    else:
        maker = run_maker_diag(f3_tick, legs, hist_tick_for_maker, tests)
    apply_multiplicity(tests)
    gates = decide_gates(hist_out, f3_out, tests)
    formal = formal_summary(tests)
    frozen_sum, blind_sum = run_frozen_eval(legs, gates)
    band_legs = int(legs["gid"].notna().sum()) if len(legs) else 0
    data_coverage = {
        "hist": audit_hist,
        "quote_time_log_global": coverage["quote_time_log"],
        "results_jsonl": coverage["results_jsonl"],
        "by_sport": coverage["by_sport"],
        "full_f3_coverage_gate": coverage["full_f3_coverage_gate"],
        "f3_tickers": int(f3_panel["ticker"].nunique()),
        "f3_dates": int(f3_panel["date"].nunique()),
        "f3_date_min": str(f3_panel["date"].min()),
        "f3_date_max": str(f3_panel["date"].max()),
        "f3_games": int(f3_panel["gid"].nunique()),
        "f3_unmatched": int(f3_panel["gid"].isna().sum()),
        "f3_side_legs_band": band_legs,
        "f3_features": feat_cov,
        "confirmed_pretip_summary": {k: conf.get(k) for k in
                                     ["n_team_rows", "n_games", "dates", "name_match_rate", "sources"]},
        "settlement_validation": settlement,
        "odds_hist_audit": odds_audit,
        "translated_main_fair_rows_used": 0,
        "shadow_quotes_db_exists": os.path.exists(os.path.join(ROOT, "research", "strategy_lab", "shadow_quotes.db")),
    }
    results = {
        "study": STUDY,
        "generated_utc": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "runtime_sec": float(time.time() - T0),
        "config": {"B": B_BOOT, "seed": SEED, "folds": FOLDS, "bands": BANDS,
                   "primary_band": PRIMARY_BAND, "arms": ARMS, "f3_arms": F3_ARMS,
                   "models": MODELS, "lam_ridge": LAM_RIDGE,
                   "gsax_gap_threshold": GSAX_GAP_THRESHOLD, "spread_max": SPREAD_MAX,
                   "fee_taker": FEE_TAKER, "fee_maker": FEE_MAKER,
                   "bad_mmdd": sorted(BAD_MMDD)},
        "gates": gates,
        "formal_summary": formal,
        "data_coverage": data_coverage,
        "hist_band_counts": hist_out.get("band_counts", {}),
        "hist_results": hist_out,
        "f3_band_counts": f3_out.get("band_counts", {}),
        "f3_thresholds": f3_out.get("thresholds", {}),
        "f3_models": f3_out.get("models", {}),
        "f3_legs_summary": f3_out.get("legs_summary", {}),
        "f3_results": f3_out,
        "maker_sim": maker,
        "frozen_evaluator": frozen_sum,
        "blind_recompute": blind_sum,
        "artifacts": {"script": f"research/freebuff_runs/{STEM}.py",
                      "report": f"research/freebuff_runs/{STEM}.md",
                      "metrics": f"research/freebuff_runs/{STEM}.json"},
        "formal_tests_top": sorted(
            [t for t in tests if t.get("q_bh_p_date") is not None],
            key=lambda t: t.get("q_bh_p_date") or 1.0)[:60],
        "formal_tests_count": int(len(tests)),
    }
    if os.environ.get("FBQ528_NO_WRITE") == "1":
        log(f"NO_WRITE smoke done verdict={gates['verdict']} tests={len(tests)} runtime={time.time() - T0:.1f}s")
        return
    json.dump(_json_clean(results), open(JSON_PATH, "w"), indent=2, default=str)
    log(f"wrote metrics {JSON_PATH}")
    write_report(results)
    append_master(results)
    log(f"DONE verdict={gates['verdict']} edge={len(gates['edge_hits'])} deployable={len(gates['deployable_hits'])} "
        f"tests={len(tests)} runtime={time.time() - T0:.1f}s")


if __name__ == "__main__":
    main()
