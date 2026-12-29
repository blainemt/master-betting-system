#!/usr/bin/env python3
"""FBQ-472: NBA Fatigue, Altitude & Travel Micro-Regimes:
2H Scoring/3PT Fade & Starter Minutes Truncation in Tail Bands.

Research only. Read-only derived inputs; odds_hist.db is opened strictly
read-only with duckdb read_only=True. No bets, no live APIs, no secrets,
no writes outside research/freebuff_runs/.

CoS-064 guardrails:
  1. NO synthetic-ask ROI: F1/F2 use real-vig fs_parlay_legs consensus_main
     only (translated_main_fair rows used=0). F3 uses real Kalshi asks from
     quote_time_log + results.jsonl (player props) and quote_time_log +
     ET-dated nba_box scores (KXNBASPREAD), spread<=0.05, pregame >=5 min,
     ET slate_date, DNP/scalar excluded, exact ceil taker fees.
  2. ET slate_date joins everywhere (UTC box/quote timestamps converted to
     America/New_York); Nov 28-29 excluded; F3 coverage gate audited.
  3. Maker arms only via maker_fill_simulator.py against
     fbq404_work/shadow_sim.parquet (diagnostic; 10 dates < 15-date gate).

Outputs:
  fbq472_env_nba_fatigue_altitude_second_half_fade_tails.json
  fbq472_env_nba_fatigue_altitude_second_half_fade_tails.md
  + 5-line verified summary appended to MASTER_FINDINGS.md
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import subprocess
import sys
import time
import unicodedata
from datetime import datetime
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

ROOT = "/workspace/master-betting"
RUN = os.path.join(ROOT, "research", "freebuff_runs")
WORK = os.path.join(RUN, "fbq472_work")
os.makedirs(WORK, exist_ok=True)
OUT_STEM = "fbq472_env_nba_fatigue_altitude_second_half_fade_tails"
JSON_PATH = os.path.join(RUN, OUT_STEM + ".json")
MD_PATH = os.path.join(RUN, OUT_STEM + ".md")
MASTER_PATH = os.path.join(RUN, "MASTER_FINDINGS.md")
PRED_PATH = os.path.join(WORK, "fbq472_f3_tail_preds.csv")
FROZEN_EVAL = os.path.join(RUN, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(RUN, "blind_recompute.py")

BASE_PATH = os.path.join(RUN, "fs_nba_base.parquet")
LEGS_PATH = os.path.join(RUN, "fs_parlay_legs.parquet")
TEAM_GAMES_PATH = os.path.join(ROOT, "data", "nba_factors", "team_games.pkl")
PLAYER_FEATURES_PATH = os.path.join(ROOT, "data", "nba_factors", "player_features.pkl")
BOX_CUR_GLOB = os.path.join(ROOT, "data", "raw", "nba_box", "*.json")
BOX_V2_GLOB = os.path.join(ROOT, "data", "raw", "nba_v2", "box", "*.json")
ATHLETES_GLOB = os.path.join(ROOT, "data", "nba_factors", "athletes", "*.json")
SNAP_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
ODDS_HIST = os.path.join(ROOT, "data", "odds_hist.db")
SHADOW_SIM = os.path.join(RUN, "fbq404_work", "shadow_sim.parquet")
MAKER_SIM_PATH = os.path.join(RUN, "maker_fill_simulator.py")

SEED = 4722026
B_BOOT = 2000
ET = ZoneInfo("America/New_York")
BAD_MMDD = {"11-28", "11-29"}
SPREAD_MAX = 0.05
FEE_TAKER = 0.07
FEE_MAKER = 0.0175
EDGE_TH = 0.02
BRier_GATE = 0.0
STATS_NBA = ("pts", "reb", "ast", "tpm")
SERIES_NBA = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
SEASON_MAP = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27"}
FOLDS = {
    "F1": {"train": ["2023-24"], "test": ["2024-25"]},
    "F2": {"train": ["2023-24", "2024-25"], "test": ["2025-26"]},
    "F3": {"train": ["2023-24", "2024-25", "2025-26"], "test": "Dec-2026"},
}
T0 = time.time()


def log(msg):
    print(f"[{time.time() - T0:7.1f}s] {msg}", flush=True)


class BootStore:
    def __init__(self):
        self.cache = {}

    def get(self, key, C):
        if key not in self.cache:
            rng = np.random.default_rng(SEED + (abs(hash(key)) % 100000))
            self.cache[key] = rng.integers(0, C, size=(B_BOOT, C), dtype=np.int32)
        return self.cache[key]


BOOT = BootStore()


def norm_name(s) -> str:
    s = str(s or "").lower().strip()
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()


TEAM_FIX = {
    "UTA": "UTAH", "UTH": "UTAH", "NOP": "NO", "NOH": "NO", "NOK": "NO",
    "NYK": "NY", "GSW": "GS", "GOS": "GS", "BRK": "BKN", "NJN": "BKN",
    "PHO": "PHX", "SAS": "SA", "SAN": "SA", "WAS": "WSH", "WASN": "WSH",
    "CHO": "CHA", "CHH": "CHA", "DENV": "DEN", "LAClippers": "LAC",
    "WIN": "WPG", "TB": "TBL", "LA": "LAK", "SJ": "SJS", "NJ": "NJD",
    "ARI": "UTA", "WAS": "WSH",
}


def norm_team(x) -> str:
    s = str(x or "").strip().upper()
    return TEAM_FIX.get(s, s)


def sigmoid(z):
    z = np.clip(z, -35.0, 35.0)
    return 1.0 / (1.0 + np.exp(-z))


def logit(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def fee_taker_ceil(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 0.0, 1.0)
    return np.ceil(FEE_TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_holm(pvals):
    m = len(pvals)
    bh = [None] * m
    holm = [None] * m
    valid = [(i, float(p)) for i, p in enumerate(pvals) if p is not None and np.isfinite(p)]
    k = len(valid)
    if k == 0:
        return bh, holm
    valid.sort(key=lambda x: x[1])
    running = 1.0
    for rank in range(k, 0, -1):
        idx, p = valid[rank - 1]
        running = min(running, p * k / rank)
        bh[idx] = float(min(1.0, running))
    running_h = 0.0
    for rank in range(1, k + 1):
        idx, p = valid[rank - 1]
        running_h = max(running_h, p * (k - rank + 1))
        holm[idx] = float(min(1.0, running_h))
    return bh, holm


def cluster_boot_mean(vals, clusters, seed_i, direction="lt0", key_extra=""):
    """Cluster bootstrap mean with variable cluster-size denominator."""
    v = np.asarray(vals, dtype=np.float64)
    ok = np.isfinite(v)
    v = v[ok]
    n = len(v)
    if n == 0:
        return {"n": 0, "mean": None, "ci95": [None, None], "p": None, "n_clusters": 0}
    cl = np.asarray(clusters, dtype=object)[ok]
    codes, uniq = pd.factorize(cl.astype(str), sort=False)
    C = len(uniq)
    mean = float(v.mean())
    if C < 2:
        return {"n": n, "mean": mean, "ci95": [None, None], "p": None, "n_clusters": C}
    idx = BOOT.get(f"{key_extra}|{C}", C)
    sum_c = np.bincount(codes, weights=v, minlength=C)
    cnt_c = np.bincount(codes, minlength=C).astype(np.float64)
    num = sum_c[idx].sum(axis=1)
    den = cnt_c[idx].sum(axis=1)
    draws = np.where(den > 0, num / den, 0.0)
    lo, hi = np.quantile(draws, [0.025, 0.975])
    if direction == "lt0":
        p = float((np.sum(draws >= 0.0) + 1) / (B_BOOT + 1))
    elif direction == "gt0":
        p = float((np.sum(draws <= 0.0) + 1) / (B_BOOT + 1))
    else:
        pl = float((np.sum(draws <= 0.0) + 1) / (B_BOOT + 1))
        p = float(min(1.0, 2.0 * min(pl, 1.0 - pl + 1.0 / (B_BOOT + 1))))
    return {"n": n, "mean": mean, "ci95": [float(lo), float(hi)], "p": p, "n_clusters": C}


def cluster_boot_ratio(y, cost, clusters, seed_i):
    y = np.asarray(y, dtype=np.float64)
    c = np.asarray(cost, dtype=np.float64)
    ok = np.isfinite(y) & np.isfinite(c)
    y, c = y[ok], c[ok]
    cl = np.asarray(clusters, dtype=object)[ok]
    n = len(y)
    if n == 0:
        return {"n": 0, "roi": None, "ci95": [None, None], "p_le0": None, "n_clusters": 0}
    tot_c = float(c.sum())
    roi = float((y.sum() - tot_c) / tot_c) if tot_c > 0 else None
    codes, uniq = pd.factorize(cl.astype(str), sort=False)
    C = len(uniq)
    if C < 2 or tot_c <= 0:
        return {"n": n, "roi": roi, "ci95": [None, None], "p_le0": None, "n_clusters": C}
    rng = np.random.default_rng(SEED + seed_i)
    idx = rng.integers(0, C, size=(B_BOOT, C), dtype=np.int32)
    prof_c = np.bincount(codes, weights=(y - c), minlength=C)
    cost_c = np.bincount(codes, weights=c, minlength=C)
    den = cost_c[idx].sum(axis=1)
    num = prof_c[idx].sum(axis=1)
    draws = np.where(den > 0, num / den, 0.0)
    lo, hi = np.quantile(draws, [0.025, 0.975])
    p_le0 = float((np.sum(draws <= 0.0) + 1) / (B_BOOT + 1))
    return {"n": n, "roi": roi, "ci95": [float(lo), float(hi)], "p_le0": p_le0, "n_clusters": C}


def safe(o):
    if isinstance(o, dict):
        return {str(k): safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return None if not math.isfinite(o) else o
    if isinstance(o, (pd.Timestamp, datetime)):
        return str(o)
    return o


# NBA franchise coordinates (latitude, longitude, UTC offset in Dec, altitude ft)
NBA_ARENA = {
    "ATL": (33.757, -84.396, -5, 1050), "BOS": (42.366, -71.062, -5, 20),
    "BKN": (40.683, -73.977, -5, 30), "CHA": (35.225, -80.839, -5, 750),
    "CHI": (41.881, -87.674, -6, 600), "CLE": (41.497, -81.688, -5, 650),
    "DAL": (32.790, -96.810, -6, 430), "DEN": (39.749, -104.988, -7, 5280),
    "DET": (42.341, -83.055, -5, 600), "GS": (37.768, -122.388, -8, 10),
    "HOU": (29.751, -95.362, -6, 50), "IND": (39.764, -86.155, -5, 700),
    "LAC": (33.945, -118.267, -8, 100), "LAL": (34.043, -118.267, -8, 100),
    "MEM": (35.138, -90.050, -6, 250), "MIA": (25.782, -80.325, -5, 10),
    "MIL": (43.043, -87.917, -6, 630), "MIN": (44.979, -93.276, -6, 830),
    "NO": (29.949, -90.082, -6, 10), "NY": (40.751, -73.994, -5, 30),
    "OKC": (35.463, -97.515, -6, 1200), "ORL": (28.539, -81.384, -5, 90),
    "PHI": (39.901, -75.172, -5, 30), "PHX": (33.446, -112.071, -7, 1080),
    "POR": (45.532, -122.667, -8, 50), "SA": (29.427, -98.438, -6, 650),
    "SAC": (38.580, -121.500, -8, 30), "TOR": (43.643, -79.379, -5, 250),
    "UTAH": (40.768, -111.901, -7, 4226), "WSH": (38.898, -77.021, -5, 30),
}


def haversine_miles(a, b):
    if a not in NBA_ARENA or b not in NBA_ARENA:
        return np.nan
    lat1, lon1 = map(math.radians, NBA_ARENA[a][:2])
    lat2, lon2 = map(math.radians, NBA_ARENA[b][:2])
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 3958.8 * 2 * math.asin(min(1.0, math.sqrt(h)))


def _sched_from_games(g, has_meta=True):
    """Strictly pre-tip schedule features from team-game rows (within one team/season)."""
    g = g.sort_values(["date", "gid"]).reset_index(drop=True)
    dates = [datetime.strptime(str(x)[:10], "%Y-%m-%d").date() for x in g["date"]]
    n = len(g)
    keys = ["rest_days", "b2b", "three_in_four", "four_in_six", "five_in_eight", "games_last7",
            "travel_miles", "tz_shift", "tz_abs", "altitude_visitor", "altitude_second_night",
            "trip_game_no", "home_after_trip_len", "pace_proxy"]
    out = {k: np.full(n, np.nan) for k in keys}
    prev_away = 0
    prev_alt = 0
    for i in range(n):
        r = g.iloc[i]
        if i > 0:
            gap = (dates[i] - dates[i - 1]).days
            out["rest_days"][i] = gap
            out["b2b"][i] = 1.0 if gap <= 1 else 0.0
        else:
            out["b2b"][i] = 0.0
        out["three_in_four"][i] = 1.0 if sum(1 for j in range(i + 1) if 0 <= (dates[i] - dates[j]).days <= 3) >= 3 else 0.0
        out["four_in_six"][i] = 1.0 if sum(1 for j in range(i + 1) if 0 <= (dates[i] - dates[j]).days <= 5) >= 4 else 0.0
        out["five_in_eight"][i] = 1.0 if sum(1 for j in range(i + 1) if 0 <= (dates[i] - dates[j]).days <= 7) >= 5 else 0.0
        out["games_last7"][i] = float(sum(1 for j in range(i) if 1 <= (dates[i] - dates[j]).days <= 7))
        team = norm_team(r.get("team", ""))
        opp = norm_team(r.get("opp", ""))
        home = int(r.get("home", 0) or 0)
        if home == 0:
            out["trip_game_no"][i] = float(prev_away + 1)
            out["home_after_trip_len"][i] = 0.0
            prev_away += 1
        else:
            out["trip_game_no"][i] = 0.0
            out["home_after_trip_len"][i] = float(prev_away)
            prev_away = 0
        city = team if home == 1 else opp
        alt = 1.0 if (home == 0 and opp in ("DEN", "UTAH")) else 0.0
        out["altitude_visitor"][i] = alt
        out["altitude_second_night"][i] = 1.0 if (alt == 1.0 and prev_alt == 1.0) else 0.0
        prev_alt = alt
        if i > 0:
            prev_home = int(g.iloc[i - 1].get("home", 0) or 0)
            p_team = norm_team(g.iloc[i - 1].get("team", ""))
            p_opp = norm_team(g.iloc[i - 1].get("opp", ""))
            prev_city = p_team if prev_home == 1 else p_opp
            out["travel_miles"][i] = haversine_miles(prev_city, city)
            if city in NBA_ARENA and prev_city in NBA_ARENA:
                tz = NBA_ARENA[city][2] - NBA_ARENA[prev_city][2]
                out["tz_shift"][i] = tz
                out["tz_abs"][i] = abs(tz)
        if has_meta and "pts" in g.columns and "opp_pts" in g.columns and i > 0:
            lo = max(0, i - 10)
            tot = pd.to_numeric(g["pts"].iloc[lo:i], errors="coerce").to_numpy(float) + \
                  pd.to_numeric(g["opp_pts"].iloc[lo:i], errors="coerce").to_numpy(float)
            tot = tot[np.isfinite(tot)]
            out["pace_proxy"][i] = float(tot.mean()) if len(tot) else np.nan
    for k, v in out.items():
        g[k] = v
    g["travel_cum5"] = pd.to_numeric(g["travel_miles"], errors="coerce").fillna(0).shift(1).rolling(5, min_periods=1).sum().fillna(0)
    return g


# ---------------------------------------------------------------------------
# Box parsers (ET dates) + team/player causal feature tables
# ---------------------------------------------------------------------------
def parse_box_files(paths):
    player_rows = []
    team_rows = []
    for p in paths:
        try:
            d = json.load(open(p))
        except Exception:
            continue
        raw = str(d.get("date", ""))
        try:
            date_et = datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            date_et = raw[:10]
        gid = str(d.get("id", ""))
        team_items = d.get("players", []) or []
        game_teams = []
        team_stats = []
        for t in team_items:
            team_obj = t.get("team") or {}
            team = norm_team(team_obj.get("abbreviation", ""))
            if not team:
                continue
            recs = []
            for st in t.get("statistics", []) or []:
                names = st.get("names", []) or []
                nidx = {nm: i for i, nm in enumerate(names)}
                for a in st.get("athletes", []) or []:
                    ath = a.get("athlete", {}) or {}
                    pid = str(ath.get("id", "") or "")
                    disp = str(ath.get("displayName", "") or "")
                    vals = a.get("stats", []) or []

                    def gv(*keys):
                        for k in keys:
                            if k in nidx and nidx[k] < len(vals):
                                return vals[nidx[k]]
                        return None

                    def num(x):
                        try:
                            v = float(x)
                            return v if np.isfinite(v) else np.nan
                        except Exception:
                            return np.nan

                    def split(x):
                        if x is None:
                            return np.nan, np.nan
                        try:
                            a0, a1 = str(x).split("-")
                            return float(a0), float(a1)
                        except Exception:
                            return np.nan, np.nan

                    mn = num(gv("MIN", "minutes"))
                    fgm, fga = split(gv("FG"))
                    tpm, tpa = split(gv("3PT"))
                    ftm, fta = split(gv("FT"))
                    dnp = int(bool(a.get("didNotPlay")) or (not np.isfinite(mn)) or (mn <= 0))
                    rec = {
                        "gid": gid, "pid": pid, "date": date_et, "player": disp,
                        "name_norm": norm_name(disp), "team": team, "dnp": dnp,
                        "starter": int(bool(a.get("starter"))),
                        "min": mn, "pts": num(gv("PTS", "points")), "reb": num(gv("REB", "rebounds")),
                        "ast": num(gv("AST", "assists")), "tpm": tpm, "blk": num(gv("BLK")),
                        "oreb": num(gv("OREB")), "dreb": num(gv("DREB")), "stl": num(gv("STL")),
                        "pf": num(gv("PF")), "tov": num(gv("TO", "TOV")),
                        "fgm": fgm, "fga": fga, "tpa": tpa, "ftm": ftm, "fta": fta,
                    }
                    recs.append(rec)
                    player_rows.append(rec)
            if not recs:
                continue
            pdt = pd.DataFrame(recs).drop_duplicates(["pid"], keep="first")
            played = pdt[pdt["dnp"] == 0]
            tot = {c: float(np.nansum(pd.to_numeric(played[c], errors="coerce").to_numpy(dtype=float)))
                   for c in ["pts", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "oreb", "dreb", "ast", "blk", "stl", "pf", "tov", "min"]}
            sm = played[played["starter"] == 1]
            tot["starter_min"] = float(np.nansum(pd.to_numeric(sm["min"], errors="coerce").to_numpy(dtype=float)))
            tot["bench_min"] = float(tot["min"] - tot["starter_min"])
            tot["bench_share"] = float(tot["bench_min"] / tot["min"]) if tot["min"] > 0 else np.nan
            game_teams.append(team)
            team_stats.append((team, tot))
        if len(team_stats) == 2:
            home_team = game_teams[1]
            for i, (team, tot) in enumerate(team_stats):
                opp, o = team_stats[1 - i]
                rec = {"gid": gid, "date": date_et, "team": team, "opp": opp,
                       "home": int(team == home_team)}
                rec.update(tot)
                rec["opp_pts"] = o["pts"]
                team_rows.append(rec)
    box_p = pd.DataFrame(player_rows).drop_duplicates(["gid", "pid"]).reset_index(drop=True)
    box_t = pd.DataFrame(team_rows).drop_duplicates(["gid", "team"]).reset_index(drop=True)
    omap = {(r.gid, r.team): r.opp for r in box_t.itertuples(index=False)}
    box_p["opp"] = [omap.get((r.gid, r.team), "") for r in box_p.itertuples(index=False)]
    return box_p, box_t


def parse_box_linescores(paths):
    rows = []
    for p in paths:
        try:
            d = json.load(open(p))
        except Exception:
            continue
        raw = str(d.get("date", ""))
        try:
            date_et = datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            date_et = raw[:10]
        gid = str(d.get("id", ""))
        comps = (((d.get("header") or {}).get("competitions") or [{}])[0].get("competitors") or [])
        vals = []
        for c in comps:
            team = norm_team(((c.get("team") or {}).get("abbreviation")) or "")
            ls = c.get("linescores") or []
            qs = []
            for x in ls:
                try:
                    qs.append(float(x.get("displayValue")))
                except Exception:
                    pass
            if len(qs) >= 4:
                final = float(sum(qs))
                q3 = float(sum(qs[:3]))
            else:
                try:
                    final = float(c.get("score"))
                except Exception:
                    final = np.nan
                q3 = np.nan
            vals.append((team, final, q3))
        if len(vals) == 2 and vals[0][0] and vals[1][0]:
            for i, (team, final, q3) in enumerate(vals):
                opp, of, oq3 = vals[1 - i]
                rows.append({"gid": gid, "date": date_et, "team": team, "opp": opp,
                             "q4_margin": (final - of) - (q3 - oq3), "q3_margin": q3 - oq3,
                             "final_margin": final - of, "q4_final": final, "q4_q3": q3})
    return pd.DataFrame(rows).drop_duplicates(["gid", "team"]).reset_index(drop=True)


TEAM_ROLL_FEATS = [
    "t_q4_fade5", "t_q4_fade10", "t_q4_fade15", "t_q4_fade_trend", "t_q3_collapse15",
    "t_q3_comeback15", "t_garbage_secs10", "t_garbage_game15", "t_bench_share10",
    "t_q4_lead_starter_min10", "t_q4_clutch_starter_min10", "t_q4_trail_starter_min10",
    "t_starter_trunc", "t_3p_pct5", "t_3p_pct10", "t_3p_pct20", "t_3p_trend",
    "t_3pa_share10", "t_3pa_per_game10", "t_pace10", "t_net_rtg10", "t_max_deficit10",
    "t_secs_trail10", "t_secs_lead10",
]
OWN_SCHED_COLS = [
    "home", "rest_days", "b2b", "three_in_four", "four_in_six", "five_in_eight",
    "games_last7", "travel_miles", "travel_cum5", "tz_shift", "tz_abs",
    "altitude_visitor", "altitude_second_night", "trip_game_no", "home_after_trip_len",
    "rest_adv",
]


def add_team_rolling(t):
    t = t.sort_values(["team", "season_s", "date", "gid"]).reset_index(drop=True)
    grp = ["team", "season_s"]
    g = t.groupby(grp, sort=False)

    def rmean(col, w, mp=2):
        return g[col].transform(lambda s: s.shift(1).rolling(w, min_periods=mp).mean())

    def rsum(col, w, mp=1):
        return g[col].transform(lambda s: s.shift(1).rolling(w, min_periods=mp).sum())

    t["t_q4_fade5"] = rmean("q4_margin", 5, 2)
    t["t_q4_fade10"] = rmean("q4_margin", 10, 3)
    t["t_q4_fade15"] = rmean("q4_margin", 15, 3)
    t["t_q4_fade_trend"] = t["t_q4_fade5"] - t["t_q4_fade15"]
    t["t_q3_collapse15"] = rmean("q3_collapse", 15, 3)
    t["t_q3_comeback15"] = rmean("q3_comeback", 15, 3)
    t["t_garbage_secs10"] = rmean("garbage_secs", 10, 2)
    t["t_garbage_game15"] = rmean("garbage_game", 15, 2)
    t["t_bench_share10"] = rmean("bench_share", 10, 2)
    t["t_q4_lead_starter_min10"] = rmean("q4_lead_starter_min", 10, 2)
    t["t_q4_clutch_starter_min10"] = rmean("q4_close_starter_min", 10, 2)
    t["t_q4_trail_starter_min10"] = rmean("q4_trail_starter_min", 10, 2)
    t["t_starter_trunc"] = t["t_q4_lead_starter_min10"] - t["t_q4_clutch_starter_min10"]
    for w in [5, 10, 20]:
        tpm_s = rsum("tpm", w, 2)
        tpa_s = rsum("tpa", w, 2)
        t[f"t_3p_pct{w}"] = np.where(tpa_s >= 10, tpm_s / tpa_s, np.nan)
    t["t_3p_trend"] = t["t_3p_pct5"] - t["t_3p_pct20"]
    t["t_3pa_share10"] = rmean("tpa_share", 10, 3)
    t["t_3pa_per_game10"] = rmean("tpa", 10, 3)
    t["t_pace10"] = rmean("pts_total", 10, 3)
    t["t_net_rtg10"] = rmean("net_rtg", 10, 3)
    t["t_max_deficit10"] = rmean("max_deficit", 10, 3)
    t["t_secs_trail10"] = rmean("secs_trail10", 10, 3)
    t["t_secs_lead10"] = rmean("secs_lead10", 10, 3)
    return t


def attach_opponents(t):
    own = [c for c in OWN_SCHED_COLS + TEAM_ROLL_FEATS if c in t.columns]
    of = t[["gid", "team"] + own].copy()
    of.columns = ["gid", "opp"] + ["opp_" + c for c in own]
    of = of.drop_duplicates(["gid", "opp"])
    cols_drop = [c for c in of.columns if c in t.columns and c not in ("gid", "opp")]
    base = t.drop(columns=cols_drop, errors="ignore")
    out = base.merge(of, on=["gid", "opp"], how="left")
    out["rest_adv"] = pd.to_numeric(out["rest_days"], errors="coerce") - pd.to_numeric(out["opp_rest_days"], errors="coerce")
    return out


def build_team_tables():
    tg = pd.read_pickle(TEAM_GAMES_PATH)
    tg["gid"] = tg["gid"].astype(str)
    tg["team"] = tg["team"].map(norm_team)
    tg["opp"] = tg["opp"].map(norm_team)
    tg["date"] = pd.to_datetime(tg["date"]).dt.strftime("%Y-%m-%d")
    tg["season_s"] = pd.to_numeric(tg["season"], errors="coerce").map(SEASON_MAP)
    tg = tg[tg["season_s"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    for c in ["home", "pts", "opp_pts", "margin", "margin_q3", "tpa", "tpm", "fga", "fgm",
              "starter_min", "bench_min", "bench_share", "garbage_secs", "garbage_game",
              "max_deficit", "secs_trail10", "secs_lead10", "net_rtg", "pace",
              "q4_lead_starter_min", "q4_close_starter_min", "q4_trail_starter_min"]:
        if c in tg.columns:
            tg[c] = pd.to_numeric(tg[c], errors="coerce")
        else:
            tg[c] = np.nan
    tg["q4_margin"] = tg["margin"] - tg["margin_q3"]
    tg["q3_margin"] = tg["margin_q3"]
    tg["q3_collapse"] = np.where(tg["q3_margin"].notna() & tg["margin"].notna(),
                                  ((tg["q3_margin"] >= 8) & (tg["margin"] <= 0)).astype(float), np.nan)
    tg["q3_comeback"] = np.where(tg["q3_margin"].notna() & tg["margin"].notna(),
                                  ((tg["q3_margin"] <= -8) & (tg["margin"] >= 0)).astype(float), np.nan)
    tg["pts_total"] = tg["pts"] + tg["opp_pts"]
    tg["tpa_share"] = np.where(tg["fga"] > 0, tg["tpa"] / tg["fga"], np.nan)
    tg = tg[["gid", "date", "season_s", "team", "opp", "home", "pts", "opp_pts", "margin", "margin_q3",
             "q4_margin", "q3_margin", "q3_collapse", "q3_comeback", "pts_total", "tpa", "tpm", "fga", "fgm",
             "tpa_share", "starter_min", "bench_min", "bench_share", "garbage_secs", "garbage_game",
             "max_deficit", "secs_trail10", "secs_lead10", "net_rtg", "pace",
             "q4_lead_starter_min", "q4_close_starter_min", "q4_trail_starter_min"]].copy()
    parts = []
    for (team, season), g in tg.groupby(["team", "season_s"], sort=False):
        parts.append(_sched_from_games(g, has_meta=True))
    team_hist = pd.concat(parts, ignore_index=True)
    team_hist = add_team_rolling(team_hist)
    team_hist = attach_opponents(team_hist)
    log(f"team_hist built: {len(team_hist)} team-games, {team_hist['gid'].nunique()} games, seasons={team_hist['season_s'].value_counts().to_dict()}")

    # 2026-27 box union (nba_box + nba_v2 box) for full-season causal priors
    box_p_cur, box_t_cur = parse_box_files(sorted(glob.glob(BOX_CUR_GLOB)))
    box_p_v2, box_t_v2 = parse_box_files(sorted(glob.glob(BOX_V2_GLOB)))
    box_p_26 = pd.concat([box_p_cur, box_p_v2], ignore_index=True).drop_duplicates(["gid", "pid"], keep="first").reset_index(drop=True)
    box_t_26 = pd.concat([box_t_cur, box_t_v2], ignore_index=True).drop_duplicates(["gid", "team"], keep="first").reset_index(drop=True)
    linescores = parse_box_linescores(sorted(glob.glob(BOX_V2_GLOB)))
    log(f"boxes: cur={len(box_p_cur):,}p/{len(box_t_cur):,}t ({box_t_cur['gid'].nunique()} games, {box_t_cur['date'].min()}..{box_t_cur['date'].max()}); "
        f"union26={len(box_p_26):,}p/{len(box_t_26):,}t ({box_t_26['gid'].nunique()} games, {box_t_26['date'].min()}..{box_t_26['date'].max()})")

    tf = box_t_26.copy()
    tf["team"] = tf["team"].map(norm_team)
    tf["opp"] = tf["opp"].map(norm_team)
    tf["date"] = tf["date"].astype(str).str[:10]
    tf["season_s"] = "2026-27"
    tf["home"] = pd.to_numeric(tf["home"], errors="coerce").fillna(0).astype(int)
    tf = tf.merge(linescores[["gid", "team", "q4_margin", "q3_margin"]], on=["gid", "team"], how="left")
    tf["margin"] = tf["pts"] - tf["opp_pts"]
    tf["q3_collapse"] = np.where(tf["q3_margin"].notna() & tf["margin"].notna(),
                                  ((tf["q3_margin"] >= 8) & (tf["margin"] <= 0)).astype(float), np.nan)
    tf["q3_comeback"] = np.where(tf["q3_margin"].notna() & tf["margin"].notna(),
                                  ((tf["q3_margin"] <= -8) & (tf["margin"] >= 0)).astype(float), np.nan)
    tf["pts_total"] = tf["pts"] + tf["opp_pts"]
    tf["tpa_share"] = np.where(tf["fga"] > 0, tf["tpa"] / tf["fga"], np.nan)
    for c in ["garbage_secs", "garbage_game", "max_deficit", "secs_trail10", "secs_lead10", "net_rtg",
              "q4_lead_starter_min", "q4_close_starter_min", "q4_trail_starter_min"]:
        tf[c] = np.nan
    tparts = []
    for (team, season), g in tf.groupby(["team", "season_s"], sort=False):
        tparts.append(_sched_from_games(g, has_meta=True))
    team_f3 = pd.concat(tparts, ignore_index=True)
    team_f3 = add_team_rolling(team_f3)
    team_f3 = attach_opponents(team_f3)
    log(f"team_f3 built: {len(team_f3)} team-games, {team_f3['gid'].nunique()} games, dates {team_f3['date'].min()}..{team_f3['date'].max()}; "
        f"q4_margin cov={team_f3['q4_margin'].notna().mean():.2f}")
    return team_hist, team_f3, box_p_cur, box_t_cur, box_p_26, box_t_26


# ---------------------------------------------------------------------------
# Player causal priors (cross-season, strictly prior appearances)
# ---------------------------------------------------------------------------
def load_bio():
    rows = []
    for p in glob.glob(ATHLETES_GLOB):
        try:
            d = json.load(open(p))
        except Exception:
            continue
        pos = d.get("position") or {}
        pos_ab = pos.get("abbreviation") or pos.get("name") or ""
        rows.append({"pid": str(d.get("id", "")), "dob_bio": str(d.get("dateOfBirth", ""))[:10],
                     "height_bio": d.get("height"), "weight_bio": d.get("weight"), "pos_bio": pos_ab})
    bio = pd.DataFrame(rows).drop_duplicates("pid").reset_index(drop=True)
    log(f"athletes bio rows={len(bio):,}")
    return bio


def build_player_log(team_hist, team_f3, box_p_26, bio):
    pf = pd.read_pickle(PLAYER_FEATURES_PATH)
    cols = ["gid", "pid", "team", "opp", "date", "season", "min", "pts", "reb", "ast",
            "tpm", "tpa", "fga", "fta", "pf", "starter", "pos", "height", "weight", "dob", "age"]
    pf = pf[[c for c in cols if c in pf.columns]].copy()
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["team"] = pf["team"].map(norm_team)
    pf["opp"] = pf["opp"].map(norm_team)
    pf["date"] = pf["date"].astype(str).str[:10]
    pf["season_s"] = pd.to_numeric(pf["season"], errors="coerce").map(SEASON_MAP)
    pf = pf[pf["season_s"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    pf["min"] = pd.to_numeric(pf["min"], errors="coerce")
    pf = pf[np.isfinite(pf["min"]) & (pf["min"] > 0)].copy()
    pf["dob"] = pf.get("dob", pd.Series(index=pf.index, dtype=object)).astype(str).str[:10]
    pf["source"] = "pf"

    b = box_p_26[(box_p_26["dnp"] == 0) & (pd.to_numeric(box_p_26["min"], errors="coerce") > 0)].copy()
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["team"] = b["team"].map(norm_team)
    b["opp"] = b["opp"].map(norm_team)
    b["date"] = b["date"].astype(str).str[:10]
    b["season_s"] = "2026-27"
    b["source"] = "box26"
    for c in ["fga", "fta", "pf", "pos", "height", "weight", "dob", "age"]:
        if c not in b.columns:
            b[c] = np.nan
    # fill bio from athletes; fallback pf last-known bio
    pf_bio = pf.sort_values("date").groupby("pid", as_index=False).agg(
        dob_pf=("dob", "last"), height_pf=("height", "last"), weight_pf=("weight", "last"), pos_pf=("pos", "last"))
    b = b.merge(bio, on="pid", how="left").merge(pf_bio, on="pid", how="left")
    b["dob"] = b["dob_bio"].where(b["dob_bio"].astype(str).str.len() >= 8, b["dob_pf"]).astype(str).str[:10]
    b["height"] = b["height_bio"].where(b["height_bio"].notna(), b["height_pf"])
    b["weight"] = b["weight_bio"].where(b["weight_bio"].notna(), b["weight_pf"])
    b["pos"] = b["pos_bio"].where(b["pos_bio"].notna() & (b["pos_bio"].astype(str) != ""), b["pos_pf"])
    b = b.drop(columns=["dob_bio", "height_bio", "weight_bio", "pos_bio", "dob_pf", "height_pf", "weight_pf", "pos_pf"], errors="ignore")

    common = ["gid", "pid", "team", "opp", "date", "season_s", "min", "pts", "reb", "ast", "tpm", "tpa",
              "fga", "fta", "pf", "starter", "pos", "height", "weight", "dob", "source"]
    for c in common:
        for d_ in (pf, b):
            if c not in d_.columns:
                d_[c] = np.nan
    for d_ in (pf, b):
        for c in common:
            if c not in d_.columns:
                d_[c] = np.nan
    pl = pd.concat([pf[common], b[common]], ignore_index=True).drop_duplicates(["gid", "pid"], keep="first")
    pl["date"] = pl["date"].astype(str).str[:10]
    for c in ["min", "pts", "reb", "ast", "tpm", "tpa", "fga", "fta", "pf", "starter", "height", "weight"]:
        pl[c] = pd.to_numeric(pl[c], errors="coerce")
    dob_dt = pd.to_datetime(pl["dob"], errors="coerce")
    gd_dt = pd.to_datetime(pl["date"], errors="coerce")
    pl["age"] = ((gd_dt - dob_dt).dt.days / 365.25).astype(float)

    # current team schedule/margin for blowout/minutes sensitivity
    th = team_hist[["gid", "team", "margin", "b2b", "three_in_four"]].drop_duplicates(["gid", "team"])
    t3 = team_f3[["gid", "team", "margin", "b2b", "three_in_four"]].drop_duplicates(["gid", "team"])
    tm = pd.concat([th, t3], ignore_index=True).drop_duplicates(["gid", "team"])
    pl = pl.merge(tm.rename(columns={"margin": "cur_margin", "b2b": "cur_b2b", "three_in_four": "cur_3in4"}),
                  on=["gid", "team"], how="left")
    pl = pl.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    g = pl.groupby("pid", sort=False)

    def rmean(col, w, mp=1):
        return g[col].transform(lambda s: s.shift(1).rolling(w, min_periods=mp).mean())

    def rsum(col, w, mp=1):
        return g[col].transform(lambda s: s.shift(1).rolling(w, min_periods=mp).sum())

    pl["prior_min20"] = rmean("min", 20, 1)
    pl["prior_min5"] = rmean("min", 5, 1)
    pl["prior_min_sd20"] = g["min"].transform(lambda s: s.shift(1).rolling(20, min_periods=2).std())
    pl["prior_n20"] = g["min"].transform(lambda s: s.shift(1).rolling(20, min_periods=1).count())
    pl["prior_min_trend"] = pl["prior_min5"] - pl["prior_min20"]
    pl["prior_min5_ratio"] = pl["prior_min5"] / pl["prior_min20"].replace(0, np.nan) - 1.0
    pl["prior_start_rate10"] = rmean("starter", 10, 1)
    for c in ["pts", "reb", "ast", "tpm", "tpa", "fga", "fta"]:
        pl[f"prior_{c}20"] = rmean(c, 20, 1)
    tpm10 = rsum("tpm", 10, 1); tpa10 = rsum("tpa", 10, 1)
    tpm30 = rsum("tpm", 30, 1); tpa30 = rsum("tpa", 30, 1)
    pl["prior_3p_pct10"] = np.where(tpa10 >= 8, tpm10 / tpa10, np.nan)
    pl["prior_3p_pct30"] = np.where(tpa30 >= 15, tpm30 / tpa30, np.nan)
    pl["prior_3p_trend"] = pl["prior_3p_pct10"] - pl["prior_3p_pct30"]
    pl["prior_tpa5"] = rmean("tpa", 5, 1)
    pl["prior_tpa_trend"] = pl["prior_tpa5"] - pl["prior_tpa20"]
    smin10 = rsum("min", 10, 1)
    pl["prior_tpa_per_min10"] = np.where(smin10 > 0, tpa10 / smin10, np.nan)
    pl["_ord"] = pd.to_datetime(pl["date"]).map(datetime.toordinal)
    pl["player_rest_days"] = g["_ord"].transform(lambda s: s.diff())

    pl["_blow_min"] = pl["min"].where(pl["cur_margin"].abs() >= 15)
    pl["_close_min"] = pl["min"].where(pl["cur_margin"].abs() < 10)
    pl["p_blowout_min_gap"] = rmean("_blow_min", 30, 2) - rmean("_close_min", 30, 2)
    pl["_b2b_min"] = pl["min"].where(pl["cur_b2b"] == 1)
    pl["_nb2b_min"] = pl["min"].where(pl["cur_b2b"] == 0)
    pl["p_b2b_min_drop"] = rmean("_b2b_min", 30, 2) - rmean("_nb2b_min", 30, 2)
    # rolling prior slope of minutes on team margin (blowout truncation sensitivity)
    pl["_x"] = pl["min"]
    pl["_y"] = pl["cur_margin"]
    pl["_xy"] = pl["_x"] * pl["_y"]
    pl["_y2"] = pl["_y"] * pl["_y"]
    for c in ["_x", "_y", "_xy", "_y2"]:
        pl["r" + c] = g[c].transform(lambda s: s.shift(1).rolling(20, min_periods=5).sum())
    rn = g["min"].transform(lambda s: s.shift(1).rolling(20, min_periods=5).count())
    den = rn * pl["r_y2"] - pl["r_y"] ** 2
    top = rn * pl["r_xy"] - pl["r_x"] * pl["r_y"]
    pl["p_min_slope20"] = np.where(den > 1e-6, top / den, np.nan)
    pl = pl.drop(columns=[c for c in pl.columns if c.startswith("r_") or c.startswith("_" )], errors="ignore")
    log(f"player log rows={len(pl):,}, pids={pl['pid'].nunique()}, 2026 rows={int((pl['season_s']=='2026-27').sum()):,}")
    return pl


PLAYER_PRIOR_FEATS = [
    "prior_min20", "prior_min5", "prior_min_trend", "prior_min5_ratio", "prior_min_sd20", "prior_n20",
    "prior_start_rate10", "prior_pts20", "prior_reb20", "prior_ast20", "prior_tpm20", "prior_tpa20",
    "prior_3p_pct10", "prior_3p_trend", "prior_tpa5", "prior_tpa_trend", "prior_tpa_per_min10",
    "player_rest_days", "p_blowout_min_gap", "p_b2b_min_drop", "p_min_slope20",
]


def add_derived(d):
    d = d.copy()
    num = lambda c: pd.to_numeric(d[c], errors="coerce") if c in d.columns else pd.Series(np.nan, index=d.index)
    for c in ["three_in_four", "altitude_visitor", "b2b", "four_in_six", "five_in_eight", "rest_days",
              "tz_shift", "travel_miles", "tz_abs", "t_q4_fade10", "t_q4_fade5", "t_q4_fade15",
              "t_q4_fade_trend", "t_q3_collapse15", "t_q3_comeback15", "t_3p_pct5", "t_3p_pct10",
              "t_3p_pct20", "t_3p_trend", "t_3pa_share10", "t_q4_lead_starter_min10",
              "t_q4_clutch_starter_min10", "t_starter_trunc", "t_bench_share10", "t_pace10",
              "p_min20", "prior_min20", "prior_min5", "prior_min_sd20", "prior_min_trend",
              "p_min_trend", "p_blowout_min_gap", "p_b2b_min_drop", "p_min_slope20",
              "prior_3p_trend", "prior_tpa_trend", "prior_tpa_per_min10", "prior_start_rate10",
              "age30_starter", "opp_rest_days", "opp_b2b", "opp_three_in_four", "opp_t_q4_fade10",
              "opp_t_3p_trend", "opp_t_q4_fade_trend", "duck_n_books_latest", "duck_line_std_latest",
              "duck_line_span_latest", "duck_vig_latest", "duck_ou_skew", "duck_line_move",
              "duck_line_vel", "duck_n_snaps"]:
        if c in d.columns:
            d[c] = pd.to_numeric(d[c], errors="coerce")
    if "p_min20" not in d.columns:
        d["p_min20"] = d.get("prior_min20", np.nan)
    if "p_min_trend" not in d.columns:
        d["p_min_trend"] = d.get("prior_min_trend", np.nan)
    if "p_min_sd20" not in d.columns:
        d["p_min_sd20"] = d.get("prior_min_sd20", np.nan)
    if "p_3p_trend" not in d.columns:
        d["p_3p_trend"] = d.get("prior_3p_trend", np.nan)
    if "p_tpa_trend" not in d.columns:
        d["p_tpa_trend"] = d.get("prior_tpa_trend", np.nan)
    if "p_tpa_per_min10" not in d.columns:
        d["p_tpa_per_min10"] = d.get("prior_tpa_per_min10", np.nan)
    d["east_tz2"] = np.where(d["tz_shift"].notna(), (d["tz_shift"] >= 2).astype(float), np.nan)
    tif = d["three_in_four"].fillna(0)
    alt = d["altitude_visitor"].fillna(0)
    east2 = d["east_tz2"].fillna(0)
    a30 = d["age30_starter"].fillna(0)
    b2b = d["b2b"].fillna(0)
    d["fatigue_stack_count"] = tif + alt + east2 + a30
    d["two_plus_fatigue"] = (d["fatigue_stack_count"] >= 2).astype(float)
    d["three_plus_fatigue"] = (d["fatigue_stack_count"] >= 3).astype(float)
    d["stack_travel3"] = tif * east2 * a30
    d["stack_alt30"] = alt * a30
    d["stack_3in4_alt"] = tif * alt
    d["alt_x_q4_fade"] = alt * d["t_q4_fade10"]
    d["east2_x_q4_fade"] = east2 * d["t_q4_fade10"]
    d["three_in4_x_starter_trunc"] = tif * d["t_starter_trunc"]
    d["age30_x_min_trend"] = a30 * d["p_min_trend"]
    d["age30_x_blowout_gap"] = a30 * d["p_blowout_min_gap"]
    d["fatigue_x_3p_trend"] = d["fatigue_stack_count"] * d["t_3p_trend"]
    d["alt_x_3p_trend"] = alt * d["t_3p_trend"]
    d["three_in4_x_q4_fade"] = tif * d["t_q4_fade10"]
    d["fatigue_x_min_drop"] = d["fatigue_stack_count"] * d["p_b2b_min_drop"]
    d["age30_x_fatigue"] = a30 * d["fatigue_stack_count"]
    d["alt_x_opp_q4_fade"] = alt * d.get("opp_t_q4_fade10", np.nan)
    return d


# ---------------------------------------------------------------------------
# DuckDB odds_hist creative market-microstructure variables (read-only)
# ---------------------------------------------------------------------------
def load_duck_hist_features():
    con = duckdb.connect(ODDS_HIST, read_only=True)
    q = """
    WITH p AS (
      SELECT event_id, commence_time, snapshot_ts, book, market, player, line, over_price, under_price,
        CAST(replace(commence_time,'T',' ') AS TIMESTAMP) AS comm,
        CAST(replace(snapshot_ts,'T',' ') AS TIMESTAMP) AS snap
      FROM prop_lines WHERE sport='basketball_nba'
    ), filt AS (
      SELECT * FROM p WHERE snap < comm
    ), bounds AS (
      SELECT event_id, player, market, max(snap) AS maxsnap, min(snap) AS minsnap, count(DISTINCT snap) AS n_snaps
      FROM filt GROUP BY 1,2,3
    ), lat AS (
      SELECT f.* FROM filt f JOIN bounds b ON f.event_id=b.event_id AND f.player=b.player AND f.market=b.market AND f.snap=b.maxsnap
    ), agg AS (
      SELECT event_id, player, market,
        count(DISTINCT book) AS duck_n_books_latest,
        stddev_samp(line) AS duck_line_std_latest,
        max(line)-min(line) AS duck_line_span_latest,
        avg(CASE WHEN over_price>0 THEN 100/(over_price+100) WHEN over_price<0 THEN -over_price/(-over_price+100) END) AS p_over_latest,
        avg(CASE WHEN under_price>0 THEN 100/(under_price+100) WHEN under_price<0 THEN -under_price/(-under_price+100) END) AS p_under_latest,
        avg(line) AS line_latest
      FROM lat GROUP BY 1,2,3
    ), early AS (
      SELECT f.event_id, f.player, f.market, avg(f.line) AS line_early
      FROM filt f JOIN bounds b ON f.event_id=b.event_id AND f.player=b.player AND f.market=b.market AND f.snap=b.minsnap
      GROUP BY 1,2,3
    )
    SELECT a.*, e.line_early, b.n_snaps AS duck_n_snaps, b.minsnap, b.maxsnap
    FROM agg a JOIN early e USING(event_id,player,market) JOIN bounds b USING(event_id,player,market)
    """
    df = con.sql(q).df()
    con.close()
    df["pname"] = df["player"].map(norm_name)
    stat_map = {"player_points": "pts", "player_rebounds": "reb", "player_assists": "ast", "player_threes": "tpm"}
    df["stat2"] = df["market"].map(stat_map)
    df["duck_vig_latest"] = df["p_over_latest"] + df["p_under_latest"] - 1.0
    df["duck_ou_skew"] = df["p_over_latest"] - 0.5
    df["duck_line_move"] = df["line_latest"] - df["line_early"]
    hrs = (pd.to_datetime(df["maxsnap"]) - pd.to_datetime(df["minsnap"])).dt.total_seconds() / 3600.0
    df["duck_line_vel"] = np.where(hrs > 0.05, df["duck_line_move"] / hrs, 0.0)
    keep = ["event_id", "pname", "stat2", "duck_n_books_latest", "duck_line_std_latest", "duck_line_span_latest",
            "duck_vig_latest", "duck_ou_skew", "duck_line_move", "duck_line_vel", "duck_n_snaps"]
    df = df[keep].drop_duplicates(["event_id", "pname", "stat2"])
    log(f"duck odds_hist agg rows={len(df):,}, events={df['event_id'].nunique()}, stats={df['stat2'].value_counts().to_dict()}")
    return df


# ---------------------------------------------------------------------------
# F3 real-ask quotes (quote_time_log) + results map
# ---------------------------------------------------------------------------
def load_results_map():
    res = {}
    n_scalar = 0
    n_other = 0
    global_tickers = set()
    global_dates = set()
    series_target = set(SERIES_NBA.keys())
    with open(RESULTS_PATH) as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            t = str(d.get("ticker", ""))
            ser = t.split("-")[0]
            r = str(d.get("result", "")).lower()
            st = str(d.get("status", "")).lower()
            if r in ("yes", "no") and (st == "finalized" or st == ""):
                global_tickers.add(t)
                m = re.search(r"-(\d{2}[A-Z]{3}\d{2})", t)
                if m:
                    try:
                        global_dates.add(datetime.strptime(m.group(1), "%y%b%d").strftime("%Y-%m-%d"))
                    except Exception:
                        pass
            if ser not in series_target:
                continue
            if r in ("yes", "no") and st == "finalized":
                res[t] = 1 if r == "yes" else 0
            elif "scalar" in r:
                n_scalar += 1
            else:
                n_other += 1
    audit = {"global_binary_tickers": len(global_tickers), "global_dates": len(global_dates),
             "global_date_min": min(global_dates) if global_dates else None,
             "global_date_max": max(global_dates) if global_dates else None,
             "n_scalar_dropped": n_scalar, "n_other_results": n_other}
    log(f"results_map NBA binary tickers={len(res):,}; global binary={audit['global_binary_tickers']:,} dates={audit['global_dates']}")
    return res, audit


def load_quotes_duckdb(series_list, start_utc="2026-12-01", end_utc="2027-01-02"):
    con = duckdb.connect()
    ser_sql = ",".join([f"'{s}'" for s in series_list])
    q = f"""
    SELECT ticker, series, game_start_utc, game_date_pt, minutes_to_tip, pregame, player, team,
           game_key, event_ticker, kalshi_title, yes_sub_title, line, side, bid, ask, ask_valid,
           volume, open_interest
    FROM read_parquet('{SNAP_GLOB}', union_by_name=true)
    WHERE series IN ({ser_sql}) AND pregame = true AND minutes_to_tip >= 5
      AND game_start_utc >= '{start_utc}' AND game_start_utc < '{end_utc}'
      AND bid >= 0.01 AND bid <= 0.99 AND ask >= 0.01 AND ask <= 0.99
      AND (ask - bid) >= -1e-9 AND (ask - bid) <= 0.05 AND ask_valid = true
    """
    df = con.sql(q).df()
    con.close()
    for c in ["minutes_to_tip", "line", "bid", "ask", "volume", "open_interest"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.sort_values(["minutes_to_tip"]).drop_duplicates(["ticker", "side"], keep="first").reset_index(drop=True)
    gs = pd.to_datetime(df["game_start_utc"], utc=True, errors="coerce")
    et_date = gs.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    fallback = df["game_date_pt"].astype(str).str[:10]
    df["date"] = et_date.where(et_date.notna() & (et_date != "None"), fallback)
    df = df[~df["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    df = df[(df["date"] >= "2026-12-01") & (df["date"] <= "2026-12-31")].copy()
    df["side_l"] = df["side"].astype(str).str.lower()
    df["side_yes"] = (df["side_l"] == "yes").astype(int)
    df["mid"] = np.clip((df["ask"] + df["bid"]) / 2.0, 0.005, 0.995)
    df["spread"] = df["ask"] - df["bid"]
    return df


def build_f3_player_panel(res_map, box_p_cur, plog, team_f3, bio):
    f3 = load_quotes_duckdb(list(SERIES_NBA.keys()))
    n_raw = len(f3)
    f3 = f3[f3["ticker"].isin(set(res_map.keys()))].copy()
    f3["stat"] = f3["series"].map(SERIES_NBA)
    f3["y_yes"] = f3["ticker"].map(res_map).astype(int)
    f3["y"] = np.where(f3["side_yes"] == 1, f3["y_yes"], 1 - f3["y_yes"]).astype(int)
    f3["ask"] = pd.to_numeric(f3["ask"], errors="coerce")
    f3["bid"] = pd.to_numeric(f3["bid"], errors="coerce")
    f3["line"] = pd.to_numeric(f3["line"], errors="coerce")
    f3["fair"] = f3["mid"]
    f3["p_market"] = f3["mid"]
    f3["pname"] = f3["player"].map(norm_name)
    f3["gid"] = f3["game_key"].astype(str)
    f3["season_s"] = "2026-27"
    # attach current box row by ET date + normalized name
    box_key = {(r.date, r.name_norm): r for r in box_p_cur.itertuples(index=False)}
    recs = []
    for r in f3.itertuples(index=False):
        b = box_key.get((r.date, r.pname))
        if b is not None:
            recs.append((str(b.pid), norm_team(b.team), norm_team(b.opp), int(b.dnp), str(b.gid)))
        else:
            recs.append(("", "", "", 0, ""))
    bx = pd.DataFrame(recs, columns=["b_pid", "b_team", "b_opp", "b_dnp", "b_gid"])
    f3 = pd.concat([f3.reset_index(drop=True), bx], axis=1)
    f3["box_covered"] = (f3["b_pid"] != "").astype(int)
    n_dnp = int((f3["b_dnp"] == 1).sum())
    f3 = f3[f3["b_dnp"] == 0].copy()
    f3["pid"] = f3["b_pid"]
    f3["team"] = f3["b_team"]
    f3["opp"] = f3["b_opp"]
    # merge player current+prior from plog by ESPN gid+pid
    pl = plog[["gid", "pid"] + PLAYER_PRIOR_FEATS + ["starter", "age", "height", "weight", "pos"]].copy()
    pl = pl.rename(columns={"gid": "b_gid", "starter": "cur_starter", "age": "cur_age"})
    f3 = f3.merge(pl, on=["b_gid", "pid"], how="left")
    # fallback bio age if plog missing
    bio_age = f3["cur_age"].isna()
    if bio_age.any():
        f3.loc[bio_age, "cur_age"] = np.nan
    f3["age30_starter"] = np.where(f3["cur_age"].notna() & f3["cur_starter"].notna(),
                                    ((f3["cur_age"] >= 30) & (f3["cur_starter"] == 1)).astype(float), np.nan)
    # team schedule/prior features by ESPN gid + team
    tcols = ["gid", "team"] + [c for c in OWN_SCHED_COLS + TEAM_ROLL_FEATS if c in team_f3.columns]
    oppcols = [c for c in team_f3.columns if c.startswith("opp_")] + ["rest_adv"]
    tsub = team_f3[["gid", "team"] + [c for c in list(dict.fromkeys(tcols + oppcols)) if c not in ("gid", "team")]].drop_duplicates(["gid", "team"])
    tsub = tsub.rename(columns={"gid": "b_gid"})
    f3 = f3.merge(tsub, on=["b_gid", "team"], how="left")
    f3["p_min_trend"] = f3["prior_min_trend"]
    f3 = add_derived(f3)
    f3["active"] = (pd.to_numeric(f3["prior_n20"], errors="coerce").fillna(0) >= 10) & \
                    (pd.to_numeric(f3["prior_min20"], errors="coerce").fillna(0) >= 15.0)
    meta = {"n_legs_settled": int(len(f3)), "n_raw_quotes": int(n_raw),
            "n_dnp_dropped": n_dnp, "box_covered": float(f3["box_covered"].mean()),
            "n_dates": int(f3["date"].nunique()), "n_games": int(f3["gid"].nunique()),
            "date_min": str(f3["date"].min()), "date_max": str(f3["date"].max()),
            "active": int(f3["active"].sum()),
            "series_counts": f3["series"].value_counts().to_dict()}
    log(f"F3 NBA player props: n={len(f3):,}, dates={meta['n_dates']} ({meta['date_min']}..{meta['date_max']}), "
        f"games={meta['n_games']}, dnp_dropped={n_dnp}, box_cov={meta['box_covered']:.3f}, active={meta['active']:,}")
    return f3, meta


def get_team_age30_starters(box_p_cur, bio):
    b = box_p_cur.copy()
    b["pid"] = b["pid"].astype(str)
    b = b.merge(bio[["pid", "dob_bio"]], on="pid", how="left")
    dob = pd.to_datetime(b["dob_bio"], errors="coerce")
    gd = pd.to_datetime(b["date"], errors="coerce")
    b["age"] = ((gd - dob).dt.days / 365.25).astype(float)
    st = b[(b["starter"] == 1)].copy()
    st["is30"] = (st["age"] >= 30).astype(float)
    out = st.groupby(["gid", "team"], as_index=False).agg(team_n_starters_age30=("is30", "sum"),
                                                            team_n_starters=("starter", "sum"))
    return out


def build_f3_spread_panel(box_t_cur, box_p_cur, team_f3, bio):
    sp = load_quotes_duckdb(["KXNBASPREAD"])
    sp = sp.copy()
    suf = sp["ticker"].astype(str).str.rsplit("-", n=1).str[-1]
    m = suf.str.extract(r"^([A-Z]+)(\d+)$")
    sp["team_code_raw"] = m[0]
    sp["team_code"] = sp["team_code_raw"].map(norm_team)
    sp["line"] = pd.to_numeric(sp["line"], errors="coerce")
    sp["tid"] = sp["ticker"].astype(str).str.rsplit("-", n=1).str[0]
    yes = sp[sp["side_l"] == "yes"].copy()
    yes["yes_mid"] = (yes["ask"] + yes["bid"]) / 2.0
    grp = yes.groupby(["event_ticker", "line", "team_code"], as_index=False)["yes_mid"].mean()
    # favorite = higher yes_mid within (event_ticker,line) with >=2 teams
    gg = grp.groupby(["event_ticker", "line"])
    rows = []
    for (ev, ln), g in gg:
        if len(g) < 2:
            continue
        g = g.sort_values("yes_mid", ascending=False)
        fav_team = g.iloc[0]["team_code"]
        rows.append({"event_ticker": ev, "line": ln, "fav_team": fav_team})
    favmap = pd.DataFrame(rows)
    favmap["line"] = pd.to_numeric(favmap["line"], errors="coerce")
    no = sp[sp["side_l"] == "no"].copy()
    no = no.merge(favmap, on=["event_ticker", "line"], how="left")
    legs = no[no["team_code"] == no["fav_team"]].copy()
    # require outcome from box scores by ET date + team pair
    box_games = {}
    for gid, g in box_t_cur.groupby("gid"):
        if len(g) != 2:
            continue
        g = g.copy()
        dt = str(g.iloc[0]["date"])[:10]
        pair = tuple(sorted([norm_team(g.iloc[0]["team"]), norm_team(g.iloc[1]["team"])]))
        pts = {norm_team(r.team): float(r.pts) for r in g.itertuples(index=False)}
        box_games[(dt, pair)] = {"gid_box": str(gid), "pts": pts, "teams": pair}
    ev_teams = sp.groupby("event_ticker")["team_code"].apply(lambda s: sorted(set(s.dropna()))).to_dict()
    ev_date = sp.groupby("event_ticker")["date"].first().to_dict()
    recs = []
    for r in legs.itertuples(index=False):
        teams = ev_teams.get(r.event_ticker, [])
        if len(teams) != 2:
            continue
        pair = tuple(sorted(teams))
        bg = box_games.get((r.date, pair))
        if bg is None:
            continue
        if r.fav_team not in bg["pts"]:
            continue
        dog = [t for t in teams if t != r.fav_team][0]
        fav_margin = bg["pts"][r.fav_team] - bg["pts"].get(dog, np.nan)
        if not np.isfinite(fav_margin):
            continue
        y = int(fav_margin <= float(r.line))
        recs.append({"gid": bg["gid_box"], "date": r.date, "ticker": r.ticker,
                     "event_ticker": r.event_ticker, "line": float(r.line),
                     "fav_team": r.fav_team, "dog_team": dog, "ask": float(r.ask), "bid": float(r.bid),
                     "mid": float(r.mid), "y": y, "fav_margin": fav_margin,
                     "minutes_to_tip": float(r.minutes_to_tip), "side": "no"})
    legs = pd.DataFrame(recs)
    if len(legs) == 0:
        log("F3 KXNBASPREAD underdog panel empty")
        return legs, {"n_legs": 0}
    legs["profit"] = legs["y"] - (legs["ask"] + fee_taker_ceil(legs["ask"].to_numpy(float)))
    legs["cost"] = legs["ask"] + fee_taker_ceil(legs["ask"].to_numpy(float))
    legs["side_yes"] = 0
    legs["season_s"] = "2026-27"
    # team age30 starter counts
    t30 = get_team_age30_starters(box_p_cur, bio)
    # team features underdog and favorite
    fcols = [c for c in OWN_SCHED_COLS + TEAM_ROLL_FEATS if c in team_f3.columns]
    tf = team_f3[["gid", "team"] + fcols].drop_duplicates(["gid", "team"]).copy()
    for pre, key in [("u", "dog_team"), ("f", "fav_team")]:
        sub = tf.copy()
        sub.columns = ["gid", key] + [pre + "_" + c for c in fcols]
        legs = legs.merge(sub, on=["gid", key], how="left")
        tsub = t30.copy()
        tsub.columns = ["gid", key, pre + "_team_age30_starters", pre + "_team_n_starters"]
        legs = legs.merge(tsub, on=["gid", key], how="left")
    for pre in ["u", "f"]:
        tz = pd.to_numeric(legs.get(pre + "_tz_shift"), errors="coerce")
        legs[pre + "_east_tz2"] = np.where(tz.notna(), (tz >= 2).astype(float), np.nan)
        tif = pd.to_numeric(legs.get(pre + "_three_in_four"), errors="coerce").fillna(0)
        alt = pd.to_numeric(legs.get(pre + "_altitude_visitor"), errors="coerce").fillna(0)
        east2 = legs[pre + "_east_tz2"].fillna(0)
        b2b = pd.to_numeric(legs.get(pre + "_b2b"), errors="coerce").fillna(0)
        legs[pre + "_fatigue_count"] = tif + alt + east2 + b2b
        legs[pre + "_alt30"] = alt * (pd.to_numeric(legs.get(pre + "_team_age30_starters"), errors="coerce").fillna(0) >= 2).astype(float)
        legs[pre + "_stack_travel"] = tif * east2 * (pd.to_numeric(legs.get(pre + "_team_age30_starters"), errors="coerce").fillna(0) >= 2).astype(float)
    legs["pre_trade"] = (legs["ask"] >= 0.35) & (legs["ask"] <= 0.65)
    meta = {"n_legs": int(len(legs)), "n_games": int(legs["gid"].nunique()),
            "n_dates": int(legs["date"].nunique()), "date_min": str(legs["date"].min()),
            "date_max": str(legs["date"].max()),
            "n_band_35_65": int(legs["pre_trade"].sum()),
            "n_band_35_65_dates": int(legs.loc[legs["pre_trade"], "date"].nunique()),
            "n_band_35_65_games": int(legs.loc[legs["pre_trade"], "gid"].nunique()),
            "n_quotes_raw": int(len(sp)), "n_underdog_legs_all": int(len(legs))}
    log(f"F3 KXNBASPREAD underdog cover legs: {len(legs):,} ({meta['n_games']} games, {meta['n_dates']} dates, "
        f"{meta['date_min']}..{meta['date_max']}); 35-65c band={meta['n_band_35_65']:,} "
        f"({meta['n_band_35_65_games']} games, {meta['n_band_35_65_dates']} dates)")
    return legs, meta


# ---------------------------------------------------------------------------
# Historical real-vig consensus_main panel (F1/F2) and feature taxonomy
# ---------------------------------------------------------------------------
def build_hist_panel(team_hist, plog, duck):
    cols = ["sport", "season", "date", "gid", "entity", "market", "side", "line", "ask",
            "fair", "hit", "price_source"]
    df = pd.read_parquet(LEGS_PATH, columns=cols)
    df = df[(df["sport"] == "NBA") & (df["price_source"] == "consensus_main")].copy()
    stat_raw = df["market"].astype(str)
    df["stat"] = np.where(stat_raw.isin(STATS_NBA), stat_raw,
                          stat_raw.str.replace("player_", "", regex=False).map(
                              {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "tpm"}))
    df = df[df["stat"].isin(STATS_NBA)].copy()
    df["date"] = df["date"].astype(str).str[:10]
    n_bad = int(df["date"].str.slice(5, 10).isin(BAD_MMDD).sum())
    df = df[~df["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    df["season"] = df["season"].astype(str)
    df["gid"] = df["gid"].astype(str)
    df["pname"] = df["entity"].map(norm_name)
    df["side_yes"] = df["side"].astype(str).str.upper().isin(["YES", "OVER"]).astype(int)
    for c in ["hit", "line", "ask", "fair"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["hit", "line", "fair", "ask"]).reset_index(drop=True)
    df = df[(df["fair"] > 0.005) & (df["fair"] < 0.995) & (df["ask"] >= 0.01) & (df["ask"] <= 0.995)].copy()
    df["y"] = df["hit"].astype(int)
    base = pd.read_parquet(BASE_PATH, columns=["gid", "event_id", "pid", "player", "stat", "team", "opp"]).copy()
    base["gid"] = base["gid"].astype(str)
    base["pid"] = base["pid"].astype(str)
    base["pname"] = base["player"].map(norm_name)
    base["stat2"] = base["stat"].astype(str)
    base = base[["gid", "event_id", "pname", "stat2", "pid", "team", "opp"]].drop_duplicates(["gid", "pname", "stat2"])
    df = df.merge(base, left_on=["gid", "pname", "stat"], right_on=["gid", "pname", "stat2"], how="left")
    df["team"] = df["team"].map(norm_team)
    df["opp"] = df["opp"].map(norm_team)
    df["pid"] = df["pid"].fillna("")
    df["p_market"] = df["fair"].to_numpy(dtype=np.float64)
    # join causal team features (own schedule/rolling + opponent prefix features)
    tfcols = [c for c in OWN_SCHED_COLS + TEAM_ROLL_FEATS if c in team_hist.columns]
    ofcols = [c for c in team_hist.columns if c.startswith("opp_")] + ["rest_adv"]
    tf = team_hist[["gid", "team"] + [c for c in list(dict.fromkeys(tfcols + ofcols)) if c not in ("gid", "team")]].drop_duplicates(["gid", "team"])
    df = df.merge(tf, on=["gid", "team"], how="left")
    # join causal player prior + current-game age/starter/attributes
    pl = plog[["gid", "pid"] + PLAYER_PRIOR_FEATS + ["starter", "age", "height", "weight", "pos"]].copy()
    pl = pl.rename(columns={"starter": "cur_starter", "age": "cur_age"})
    df = df.merge(pl, on=["gid", "pid"], how="left")
    df["age30_starter"] = np.where(df["cur_age"].notna() & df["cur_starter"].notna(),
                                    ((df["cur_age"] >= 30) & (df["cur_starter"] == 1)).astype(float), np.nan)
    df["p_min20"] = df["prior_min20"]
    df["p_min_trend"] = df["prior_min_trend"]
    # DuckDB creative market microstructure join
    duck2 = duck.rename(columns={"stat2": "stat"}).drop_duplicates(["event_id", "pname", "stat"])
    df = df.merge(duck2[["event_id", "pname", "stat", "duck_n_books_latest", "duck_line_std_latest",
                         "duck_line_span_latest", "duck_vig_latest", "duck_ou_skew", "duck_line_move",
                         "duck_line_vel", "duck_n_snaps"]],
                  on=["event_id", "pname", "stat"], how="left")
    df = add_derived(df)
    df["active"] = (pd.to_numeric(df["prior_n20"], errors="coerce").fillna(0) >= 10) & \
                    (pd.to_numeric(df["prior_min20"], errors="coerce").fillna(0) >= 15.0)
    log(f"hist NBA consensus_main sides={len(df):,}, active={int(df['active'].sum()):,}, "
        f"seasons={df['season'].value_counts().sort_index().to_dict()}, bad_dates_excl={n_bad}, "
        f"pid_match={(df['pid']!='').mean():.3f}, duck_cov={df['duck_n_books_latest'].notna().mean():.3f}")
    return df, n_bad


CORE_FEATURES = [
    "three_in_four", "altitude_visitor", "east_tz2", "age30_starter", "b2b", "rest_days",
    "fatigue_stack_count", "stack_travel3", "stack_alt30", "t_q4_fade10", "t_q4_fade_trend",
    "t_3p_pct10", "t_3p_trend", "t_starter_trunc", "p_min_trend", "p_blowout_min_gap",
]
PBP_FEATURES = [
    "four_in_six", "travel_miles", "tz_abs", "two_plus_fatigue", "three_plus_fatigue",
    "stack_3in4_alt", "rest_adv", "t_q4_fade5", "t_q3_collapse15", "t_q3_comeback15",
    "t_3pa_share10", "t_bench_share10", "t_q4_lead_starter_min10", "t_q4_clutch_starter_min10",
    "p_min20", "p_min_sd20", "p_b2b_min_drop", "p_3p_trend", "p_tpa_trend",
    "p_tpa_per_min10", "prior_start_rate10", "p_min_slope20",
]
OPP_FEATURES = ["opp_rest_days", "opp_b2b", "opp_three_in_four", "opp_t_q4_fade10", "opp_t_3p_trend"]
INTERACTION_FEATURES = [
    "alt_x_q4_fade", "east2_x_q4_fade", "three_in4_x_starter_trunc", "age30_x_min_trend",
    "age30_x_blowout_gap", "fatigue_x_3p_trend", "alt_x_3p_trend", "three_in4_x_q4_fade",
    "fatigue_x_min_drop", "age30_x_fatigue",
]
DUCK_FEATURES = [
    "duck_n_books_latest", "duck_line_std_latest", "duck_line_span_latest", "duck_vig_latest",
    "duck_ou_skew", "duck_line_move", "duck_line_vel", "duck_n_snaps",
]
FEATURES_ALL = list(dict.fromkeys(CORE_FEATURES + PBP_FEATURES + OPP_FEATURES + INTERACTION_FEATURES + DUCK_FEATURES))
TEAM_FEATURES_SPREAD = [
    "three_in_four", "altitude_visitor", "east_tz2", "b2b", "rest_days", "travel_miles", "tz_abs",
    "rest_adv", "t_q4_fade10", "t_q4_fade_trend", "t_q3_collapse15", "t_3p_pct10", "t_3p_trend",
    "t_3pa_share10", "t_bench_share10", "t_pace10",
]


# ---------------------------------------------------------------------------
# Model fitting and clustered evaluation helpers
# ---------------------------------------------------------------------------
def fit_logistic(X, y, C=1.0):
    try:
        clf = LogisticRegression(C=C, max_iter=300, solver="lbfgs")
        clf.fit(X, y)
        return clf, True
    except Exception:
        return None, False


def pred_logistic(clf, X):
    if clf is None:
        return np.full(len(X), 0.5, dtype=np.float64)
    return np.clip(clf.predict_proba(X)[:, 1], 1e-6, 1.0 - 1e-6)


def fit_baseline(train_df, test_df):
    ztr = logit(train_df["p_market"].to_numpy(dtype=np.float64))
    zte = logit(test_df["p_market"].to_numpy(dtype=np.float64))
    mu, sd = float(np.mean(ztr)), float(np.std(ztr))
    if not np.isfinite(sd) or sd <= 0:
        sd = 1.0
    Ztr = ((ztr - mu) / sd).reshape(-1, 1)
    Zte = ((zte - mu) / sd).reshape(-1, 1)
    str_ = pd.to_numeric(train_df["side_yes"], errors="coerce").fillna(0).to_numpy(dtype=np.float64).reshape(-1, 1)
    ste = pd.to_numeric(test_df["side_yes"], errors="coerce").fillna(0).to_numpy(dtype=np.float64).reshape(-1, 1)
    Xtr = np.column_stack([Ztr, str_])
    Xte = np.column_stack([Zte, ste])
    clf, ok = fit_logistic(Xtr, train_df["y"].to_numpy(dtype=int))
    p = pred_logistic(clf, Xte)
    return {"clf": clf, "ok": ok, "z_mu": mu, "z_sd": sd,
            "z_train": Ztr, "z_test": Zte, "side_train": str_, "side_test": ste, "p_test": p}


def _signed_matrix(train_df, test_df, features):
    Xtr = train_df[features].apply(pd.to_numeric, errors="coerce")
    Xte = test_df[features].apply(pd.to_numeric, errors="coerce")
    s_tr = (2.0 * pd.to_numeric(train_df["side_yes"], errors="coerce").fillna(0).to_numpy(float) - 1.0)[:, None]
    s_te = (2.0 * pd.to_numeric(test_df["side_yes"], errors="coerce").fillna(0).to_numpy(float) - 1.0)[:, None]
    Xtr = Xtr.to_numpy(dtype=np.float64) * s_tr
    Xte = Xte.to_numpy(dtype=np.float64) * s_te
    med = np.nanmedian(Xtr, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    mu = np.nanmean(Xtr, axis=0)
    sd = np.nanstd(Xtr, axis=0)
    mu = np.where(np.isfinite(mu), mu, 0.0)
    sd = np.where(np.isfinite(sd) & (sd > 1e-9), sd, 1.0)
    A = np.where(np.isfinite(Xtr), Xtr, med)
    B = np.where(np.isfinite(Xte), Xte, med)
    A = (A - mu) / sd
    B = (B - mu) / sd
    return A, B


def fit_univariate(train_df, test_df, feature, base):
    if feature not in train_df.columns or feature not in test_df.columns:
        return base["p_test"].copy(), None
    A, B = _signed_matrix(train_df, test_df, [feature])
    Xtr = np.column_stack([base["z_train"][:, 0], base["side_train"][:, 0], A[:, 0]])
    Xte = np.column_stack([base["z_test"][:, 0], base["side_test"][:, 0], B[:, 0]])
    clf, ok = fit_logistic(Xtr, train_df["y"].to_numpy(dtype=int))
    coef = float(clf.coef_[0, 2]) if ok and clf is not None else None
    return pred_logistic(clf, Xte), coef


def fit_incremental_l2(train_df, test_df, feature_list, base):
    feats = [f for f in feature_list if f in train_df.columns and f in test_df.columns]
    if not feats:
        return base["p_test"].copy(), []
    A, B = _signed_matrix(train_df, test_df, feats)
    Xtr = np.column_stack([base["z_train"][:, 0], base["side_train"][:, 0], A])
    Xte = np.column_stack([base["z_test"][:, 0], base["side_test"][:, 0], B])
    clf, ok = fit_logistic(Xtr, train_df["y"].to_numpy(dtype=int))
    return pred_logistic(clf, Xte), feats


def loss_arrays(p, y):
    p = np.clip(np.asarray(p, dtype=np.float64), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, dtype=np.float64)
    br = (p - y) ** 2
    ll = -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))
    return br, ll


def add_formal(cells, id_, family, fold, feature, metric, cluster, n, val, bootres, extra=None):
    rec = {"id": id_, "family": family, "fold": fold, "feature": feature, "metric": metric,
           "cluster": cluster, "n": int(n), "metric_val": val,
           "ci95": None if bootres is None else bootres.get("ci95"),
           "p_raw": None if bootres is None else (bootres.get("p") if "p" in (bootres or {}) else bootres.get("p_le0"))}
    if extra:
        rec.update(extra)
    cells.append(rec)
    return rec


def eval_scores_and_bands(test_df, p_model, p_base, fold, feature, family, cells, seed_base, band_defs=None):
    y = test_df["y"].to_numpy(dtype=np.float64)
    br_m, ll_m = loss_arrays(p_model, y)
    br_b, ll_b = loss_arrays(p_base, y)
    dbr = br_m - br_b
    dll = ll_m - ll_b
    gids = test_df["gid"].astype(str).to_numpy()
    dates = test_df["date"].astype(str).to_numpy()
    out = {"n": int(len(y)), "n_games": int(test_df["gid"].nunique()),
           "n_dates": int(test_df["date"].nunique()),
           "brier_model": float(np.mean(br_m)), "brier_base": float(np.mean(br_b)),
           "delta_brier": float(np.mean(dbr)), "delta_logloss": float(np.mean(dll))}
    for metric, arr in [("delta_brier", dbr), ("delta_logloss", dll)]:
        rg = cluster_boot_mean(arr, gids, seed_base + 1, direction="lt0",
                               key_extra=f"{fold}|{cluster_tag(gids)}|gid")
        rd = cluster_boot_mean(arr, dates, seed_base + 2, direction="lt0",
                               key_extra=f"{fold}|{cluster_tag(dates)}|date")
        out[f"{metric}_gid"] = rg
        out[f"{metric}_date"] = rd
        add_formal(cells, f"{fold}|{feature}|{metric}|gid", family, fold, feature, metric, "gid", len(y), out[metric], rg)
        add_formal(cells, f"{fold}|{feature}|{metric}|date", family, fold, feature, metric, "date", len(y), out[metric], rd)
    if band_defs:
        ask = pd.to_numeric(test_df["ask"], errors="coerce").to_numpy(dtype=np.float64)
        for bname, mask in band_defs.items():
            mask = np.asarray(mask, dtype=bool) & np.isfinite(dbr)
            nb = int(mask.sum())
            if nb < 20:
                continue
            d = dbr[mask]
            db = float(np.mean(d))
            g_b = gids[mask]; d_b = dates[mask]
            rg = cluster_boot_mean(d, g_b, seed_base + 3, direction="lt0", key_extra=f"{fold}|{bname}|gid")
            rd = cluster_boot_mean(d, d_b, seed_base + 4, direction="lt0", key_extra=f"{fold}|{bname}|date")
            out[f"{bname}_delta_brier"] = db
            add_formal(cells, f"{fold}|{feature}|{bname}|delta_brier|gid", family, fold, feature, "delta_brier", "gid", nb, db, rg, {"band": bname})
            add_formal(cells, f"{fold}|{feature}|{bname}|delta_brier|date", family, fold, feature, "delta_brier", "date", nb, db, rd, {"band": bname})
    return out


def cluster_tag(arr):
    return str(len(pd.unique(pd.Series(arr).astype(str))))


def select_features_train_only(train_df, features, seed=SEED):
    dates = sorted(train_df["date"].astype(str).str[:10].unique())
    if len(dates) < 6:
        return [], {"inner_dates": len(dates), "selected": []}
    cut_i = max(3, int(len(dates) * 0.70))
    cut_date = dates[min(cut_i, len(dates) - 1)]
    inner_tr = train_df[train_df["date"].astype(str).str[:10] < cut_date].copy()
    inner_va = train_df[train_df["date"].astype(str).str[:10] >= cut_date].copy()
    if len(inner_tr) < 200 or len(inner_va) < 100:
        return [], {"inner_dates": len(dates), "selected": [], "reason": "inner split too small"}
    base = fit_baseline(inner_tr, inner_va)
    yv = inner_va["y"].to_numpy(dtype=np.float64)
    br_b, _ = loss_arrays(base["p_test"], yv)
    scores = []
    for f in features:
        if f not in inner_tr.columns or f not in inner_va.columns:
            continue
        cov_tr = pd.to_numeric(inner_tr[f], errors="coerce").notna().mean()
        cov_va = pd.to_numeric(inner_va[f], errors="coerce").notna().mean()
        if cov_tr < 0.5 or cov_va < 0.5:
            continue
        try:
            p, coef = fit_univariate(inner_tr, inner_va, f, base)
            if coef is None or not np.isfinite(coef):
                continue
            br, _ = loss_arrays(p, yv)
            scores.append((f, float(np.mean(br - br_b)), float(coef)))
        except Exception:
            continue
    scores.sort(key=lambda x: x[1])
    sel = [f for f, dbr, coef in scores[:5]]
    log(f"inner selection cut={cut_date} n_val={len(inner_va)} top5={[(f, round(d, 7)) for f, d, _ in scores[:5]]}")
    return sel, {"inner_dates": len(dates), "cut_date": cut_date,
                  "n_inner_train": int(len(inner_tr)), "n_inner_val": int(len(inner_va)),
                  "selected": sel, "top5_val_delta_brier": [{"feature": f, "dbr": d, "coef": c} for f, d, c in scores[:5]],
                  "n_candidates_improving": int(sum(1 for _, d, _ in scores if d < 0))}


# ---------------------------------------------------------------------------
# F3 tail-band evaluation (80-92c YES floor busts; 35-65c underdog alt-spreads)
# ---------------------------------------------------------------------------
def eval_f3_tail_uncond(panel, name, family, cells, seed_base):
    if panel is None or len(panel) == 0:
        return {"n": 0}
    y = panel["y"].to_numpy(dtype=np.float64)
    ask = pd.to_numeric(panel["ask"], errors="coerce").to_numpy(dtype=np.float64)
    fee = fee_taker_ceil(ask)
    cost = ask + fee
    ok = np.isfinite(cost) & (ask > 0.01) & (ask < 0.995)
    y, cost, ask, fee = y[ok], cost[ok], ask[ok], fee[ok]
    gid = panel["gid"].astype(str).to_numpy()[ok]
    dates = panel["date"].astype(str).to_numpy()[ok]
    rg = cluster_boot_ratio(y, cost, gid, seed_base + 1)
    rd = cluster_boot_ratio(y, cost, dates, seed_base + 2)
    out = {"n": int(len(y)), "n_games": int(pd.Series(gid).nunique()), "n_dates": int(pd.Series(dates).nunique()),
           "hit_rate": float(y.mean()), "mean_ask": float(ask.mean()), "mean_fee": float(fee.mean()),
           "bust_rate": float(1.0 - y.mean()), "roi": rg.get("roi"),
           "roi_gid": rg, "roi_date": rd}
    add_formal(cells, f"{name}|uncond_roi|gid", family, "F3", name, "roi", "gid", len(y), out["roi"], rg,
               {"roi_policy": "uncond", "n_dates": out["n_dates"], "n_games": out["n_games"]})
    add_formal(cells, f"{name}|uncond_roi|date", family, "F3", name, "roi", "date", len(y), out["roi"], rd,
               {"roi_policy": "uncond", "n_dates": out["n_dates"], "n_games": out["n_games"]})
    return out


def eval_f3_feature_tail(f3_tail, hist_all, base_all, feature, family, cells, seed_base):
    if feature not in f3_tail.columns:
        return None
    cov = pd.to_numeric(f3_tail[feature], errors="coerce").notna().mean()
    if cov < 0.5:
        return None
    raw = pd.to_numeric(f3_tail[feature], errors="coerce").to_numpy(float)
    if np.nanstd(raw) <= 1e-12:
        return None
    p_model, coef = fit_univariate(hist_all, f3_tail, feature, base_all)
    if coef is None or not np.isfinite(coef):
        return None
    out = {"feature": feature, "coef": coef, "coverage": float(cov)}
    ev = eval_scores_and_bands(f3_tail, p_model, base_all["p_test"], "F3", feature, family, cells, seed_base,
                               band_defs=None)
    out.update({k: ev[k] for k in ["n", "n_games", "n_dates", "brier_model", "brier_base", "delta_brier",
                                   "delta_logloss", "delta_brier_gid", "delta_brier_date",
                                   "delta_logloss_gid", "delta_logloss_date"]})
    y = f3_tail["y"].to_numpy(dtype=np.float64)
    ask = pd.to_numeric(f3_tail["ask"], errors="coerce").to_numpy(float)
    mid = pd.to_numeric(f3_tail["mid"], errors="coerce").to_numpy(float)
    fee = fee_taker_ceil(ask)
    cost = ask + fee
    gid = f3_tail["gid"].astype(str).to_numpy()
    dates = f3_tail["date"].astype(str).to_numpy()
    ok = np.isfinite(cost) & np.isfinite(p_model) & (ask > 0.01) & (ask < 0.995)
    policies = {
        "roiA": ok & ((p_model - ask) >= EDGE_TH),
        "roiB": ok & ((p_model - mid) >= EDGE_TH),
        "roiC": ok & ((p_model - ask) > 0.0),
    }
    for pol, mask in policies.items():
        nb = int(mask.sum())
        rec = {"n_bet": nb, "n_dates": int(pd.Series(dates[mask]).nunique()) if nb else 0}
        if nb >= 20:
            rg = cluster_boot_ratio(y[mask], cost[mask], gid[mask], seed_base + 10)
            rd = cluster_boot_ratio(y[mask], cost[mask], dates[mask], seed_base + 11)
            rec.update({"roi": rg.get("roi"), "roi_gid": rg, "roi_date": rd,
                        "hit_rate": float(y[mask].mean()), "mean_ask": float(ask[mask].mean()),
                        "bust_rate": float(1.0 - y[mask].mean())})
            add_formal(cells, f"F3|{feature}|{pol}|gid", family, "F3", feature, "roi", "gid", nb,
                       rg.get("roi"), rg, {"roi_policy": pol, "n_dates": rec["n_dates"]})
            add_formal(cells, f"F3|{feature}|{pol}|date", family, "F3", feature, "roi", "date", nb,
                       rg.get("roi"), rd, {"roi_policy": pol, "n_dates": rec["n_dates"]})
        out[pol] = rec
    # realized bust rate of model avoid/keep set (diagnostic)
    for tag, mask in [("avoid_bust_high", ok & (p_model < mid - 0.01)),
                      ("keep_bust_low", ok & (p_model > mid + 0.01))]:
        nb = int(mask.sum())
        out[tag] = {"n": nb, "bust_rate": float(1.0 - y[mask].mean()) if nb else None}
    return out


def fit_feature_coef(train_df, feature):
    if feature not in train_df.columns:
        return None, None, None
    raw = pd.to_numeric(train_df[feature], errors="coerce").to_numpy(float)
    mu = float(np.nanmean(raw)) if np.isfinite(raw).any() else 0.0
    sd = float(np.nanstd(raw)) if np.isfinite(raw).any() else 1.0
    if not np.isfinite(sd) or sd <= 1e-9:
        sd = 1.0
    z = np.where(np.isfinite(raw), (raw - mu) / sd, 0.0)
    sign = (2.0 * pd.to_numeric(train_df["side_yes"], errors="coerce").fillna(0).to_numpy(float) - 1.0)
    zs = z * sign
    p_market = train_df["p_market"].to_numpy(dtype=np.float64)
    zl = logit(p_market)
    zm, zsd = float(np.mean(zl)), float(np.std(zl))
    if not np.isfinite(zsd) or zsd <= 0:
        zsd = 1.0
    X = np.column_stack([(zl - zm) / zsd, pd.to_numeric(train_df["side_yes"], errors="coerce").fillna(0).to_numpy(float), zs])
    clf, ok = fit_logistic(X, train_df["y"].to_numpy(dtype=int))
    if not ok or clf is None:
        return None, mu, sd
    return float(clf.coef_[0, 2]), mu, sd


def eval_spread_panel(legs, hist_all, cells, seed_base, feature_coefs):
    band = legs[legs["pre_trade"]].copy() if len(legs) else legs
    if len(band) == 0:
        return {"n_band": 0}
    y = band["y"].to_numpy(dtype=np.float64)
    ask = pd.to_numeric(band["ask"], errors="coerce").to_numpy(float)
    cost = band["cost"].to_numpy(float)
    gid = band["gid"].astype(str).to_numpy()
    dates = band["date"].astype(str).to_numpy()
    rg = cluster_boot_ratio(y, cost, gid, seed_base + 1)
    rd = cluster_boot_ratio(y, cost, dates, seed_base + 2)
    out = {"n_band": int(len(band)), "n_games": int(band["gid"].nunique()),
           "n_dates": int(band["date"].nunique()), "hit_rate": float(y.mean()),
           "mean_ask": float(ask.mean()), "bust_rate": float(1.0 - y.mean()),
           "uncond_roi": rg.get("roi"), "uncond_roi_gid": rg, "uncond_roi_date": rd}
    add_formal(cells, "F3|SPREAD_35_65|uncond_roi|gid", "SPREAD", "F3", "SPREAD_35_65", "roi", "gid", len(y),
               rg.get("roi"), rg, {"roi_policy": "uncond", "n_dates": out["n_dates"], "n_games": out["n_games"]})
    add_formal(cells, "F3|SPREAD_35_65|uncond_roi|date", "SPREAD", "F3", "SPREAD_35_65", "roi", "date", len(y),
               rg.get("roi"), rd, {"roi_policy": "uncond", "n_dates": out["n_dates"], "n_games": out["n_games"]})
    # pre-registered strata
    u_t30 = pd.to_numeric(band.get("u_team_age30_starters"), errors="coerce")
    strata = {
        "u_three_in_four": band["u_three_in_four"] == 1,
        "u_altitude_visitor": band["u_altitude_visitor"] == 1,
        "u_east_tz2": band["u_east_tz2"] == 1,
        "u_fatigue_count_ge2": band["u_fatigue_count"] >= 2,
        "u_age30_starters_ge2": u_t30 >= 2,
        "u_stack_travel": band["u_stack_travel"] == 1,
        "f_three_in_four": band["f_three_in_four"] == 1,
        "f_altitude_visitor": band["f_altitude_visitor"] == 1,
        "f_east_tz2": band["f_east_tz2"] == 1,
        "f_fatigue_count_ge2": band["f_fatigue_count"] >= 2,
    }
    for f_ in ["t_q4_fade10", "t_q4_fade_trend", "t_q3_collapse15", "t_3p_pct10", "t_3p_trend",
               "t_3pa_share10", "t_bench_share10"]:
        if ("u_" + f_) in band.columns and f_ in hist_all.columns:
            med = float(pd.to_numeric(hist_all[f_], errors="coerce").median())
            uval = pd.to_numeric(band["u_" + f_], errors="coerce")
            fval = pd.to_numeric(band.get("f_" + f_), errors="coerce")
            strata[f"u_{f_}_high"] = uval >= med
            strata[f"u_{f_}_low"] = uval < med
            strata[f"f_{f_}_high"] = fval >= med
    strata_out = {}
    for si, (sname, mask) in enumerate(strata.items()):
        mask = mask.fillna(False).to_numpy(bool)
        nb = int(mask.sum())
        if nb < 20:
            strata_out[sname] = {"n": nb, "note": "n<20"}
            continue
        rg_s = cluster_boot_ratio(y[mask], cost[mask], gid[mask], seed_base + 50 + si * 2)
        rd_s = cluster_boot_ratio(y[mask], cost[mask], dates[mask], seed_base + 51 + si * 2)
        rec = {"n": nb, "n_dates": int(pd.Series(dates[mask]).nunique()),
               "n_games": int(pd.Series(gid[mask]).nunique()),
               "hit_rate": float(y[mask].mean()), "mean_ask": float(ask[mask].mean()),
               "roi": rg_s.get("roi"), "roi_gid": rg_s, "roi_date": rd_s}
        strata_out[sname] = rec
        add_formal(cells, f"F3|SPREAD_35_65|{sname}|roi|gid", "SPREAD_STRATUM", "F3", f"SPREAD_{sname}", "roi", "gid",
                   nb, rg_s.get("roi"), rg_s, {"roi_policy": "uncond", "n_dates": rec["n_dates"]})
        add_formal(cells, f"F3|SPREAD_35_65|{sname}|roi|date", "SPREAD_STRATUM", "F3", f"SPREAD_{sname}", "roi", "date",
                   nb, rg_s.get("roi"), rd_s, {"roi_policy": "uncond", "n_dates": rec["n_dates"]})
    out["strata"] = strata_out
    # coefficient-transfer model from historical real-vig props for team features
    mid = pd.to_numeric(band["mid"], errors="coerce").to_numpy(float)
    model_out = {}
    for j, f_ in enumerate(TEAM_FEATURES_SPREAD):
        if f_ not in feature_coefs or feature_coefs[f_] is None or feature_coefs[f_][0] is None:
            continue
        gamma, mu, sd = feature_coefs[f_]
        ucol = "u_" + f_
        fcol = "f_" + f_
        if ucol not in band.columns or fcol not in band.columns:
            continue
        ur = pd.to_numeric(band[ucol], errors="coerce").to_numpy(float)
        fr = pd.to_numeric(band[fcol], errors="coerce").to_numpy(float)
        if np.isfinite(ur).mean() < 0.5 or np.isfinite(fr).mean() < 0.5:
            continue
        zu = np.where(np.isfinite(ur), (ur - mu) / sd, 0.0)
        zf = np.where(np.isfinite(fr), (fr - mu) / sd, 0.0)
        p_model = sigmoid(logit(mid) + gamma * (zu - zf))
        for pol, mask in [("roiA", (p_model - ask) >= EDGE_TH), ("roiB", (p_model - mid) >= EDGE_TH),
                          ("roiC", (p_model - ask) > 0.0)]:
            nb = int(mask.sum())
            rec = {"n_bet": nb, "gamma": gamma,
                   "n_dates": int(pd.Series(dates[mask]).nunique()) if nb else 0}
            if nb >= 20:
                rg_m = cluster_boot_ratio(y[mask], cost[mask], gid[mask], seed_base + 300 + j * 10)
                rd_m = cluster_boot_ratio(y[mask], cost[mask], dates[mask], seed_base + 301 + j * 10)
                rec.update({"roi": rg_m.get("roi"), "roi_gid": rg_m, "roi_date": rd_m,
                            "hit_rate": float(y[mask].mean()), "mean_ask": float(ask[mask].mean())})
                add_formal(cells, f"F3|SPREAD_MODEL|{f_}|{pol}|gid", "SPREAD_MODEL", "F3", f"SPREAD_MODEL_{f_}",
                           "roi", "gid", nb, rg_m.get("roi"), rg_m,
                           {"roi_policy": pol, "n_dates": rec["n_dates"]})
                add_formal(cells, f"F3|SPREAD_MODEL|{f_}|{pol}|date", "SPREAD_MODEL", "F3", f"SPREAD_MODEL_{f_}",
                           "roi", "date", nb, rg_m.get("roi"), rd_m,
                           {"roi_policy": pol, "n_dates": rec["n_dates"]})
            model_out.setdefault(f_, {})[pol] = rec
    out["model_transfer"] = model_out
    return out


# ---------------------------------------------------------------------------
# Guardrail-3 shadow maker simulation
# ---------------------------------------------------------------------------
def run_shadow_maker(f3_props_tail):
    out = {"shadow_cache_rows": 0, "shadow_dates": 0, "ok": False}
    try:
        spec = importlib.util.spec_from_file_location("ms_fbq472", MAKER_SIM_PATH)
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(SHADOW_SIM)
        out["shadow_cache_rows"] = int(len(sh))
        out["shadow_dates"] = int(sh["slate_date"].nunique())
        nba = sh[sh["series"].isin(SERIES_NBA.keys())].copy()
        out["nba_rows"] = int(len(nba))
        out["nba_dates"] = int(nba["slate_date"].nunique())
        nba["side_l"] = nba["side"].astype(str).str.lower()

        def cell(df, seed):
            if df is None or len(df) == 0:
                return None
            st = ms.cell_stats(df, "L_bid", "fill_bid", B=B_BOOT, seed=seed, rate=FEE_MAKER, include_date=True)
            st1 = ms.cell_stats(df, "L_1c", "fill_1c", B=B_BOOT, seed=seed + 7, rate=FEE_MAKER, include_date=True)
            pt = st["point"] if st else {}
            pt1 = st1["point"] if st1 else {}
            return {"n": int(len(df)), "n_games": int(df["gid"].nunique()), "n_dates": int(df["slate_date"].nunique()),
                    "n_fill_bid": pt.get("n_fill"), "fill_rate_bid": pt.get("fill_rate"),
                    "y_all": pt.get("y_all"), "y_fill_bid": pt.get("y_fill"),
                    "adverse_vs_all_bid": pt.get("adverse_vs_all"),
                    "roi_uncond_bid": pt.get("roi_uncond_ceil"),
                    "roi_fill_bid": pt.get("roi_fill_ceil"),
                    "ci_gid_bid": (st.get("ci_gid") or {}).get("roi_fill_ceil") if st else None,
                    "ci_date_bid": (st.get("ci_date") or {}).get("roi_fill_ceil") if st else None,
                    "n_fill_1c": pt1.get("n_fill"), "y_fill_1c": pt1.get("y_fill"),
                    "adverse_vs_all_1c": pt1.get("adverse_vs_all"),
                    "roi_fill_1c": pt1.get("roi_fill_ceil"),
                    "ci_gid_1c": (st1.get("ci_gid") or {}).get("roi_fill_ceil") if st1 else None,
                    "ci_date_1c": (st1.get("ci_date") or {}).get("roi_fill_ceil") if st1 else None}

        cells = {}
        cells["NBA_ALL"] = cell(nba, 47201)
        cells["NBA_80_92_YES"] = cell(nba[(nba["side_l"] == "yes") & (nba["ask"] >= 0.80) & (nba["ask"] <= 0.92)], 47211)
        cells["NBA_35_65_ALL"] = cell(nba[(nba["ask"] >= 0.35) & (nba["ask"] <= 0.65)], 47221)
        out["cells"] = cells
        # overlap with our F3 80-92c YES tail panel
        if f3_props_tail is not None and len(f3_props_tail):
            key = f3_props_tail[["ticker", "side_l", "three_in_four", "altitude_visitor", "east_tz2",
                                 "fatigue_stack_count", "three_plus_fatigue", "stack_travel3",
                                 "t_q4_fade10", "t_3p_trend"]].drop_duplicates(["ticker", "side_l"])
            m = nba.merge(key, on=["ticker", "side_l"], how="inner", suffixes=("", "_f"))
            out["overlap_tail80_92_rows"] = int(len(m))
            out["overlap_tail80_92_dates"] = int(m["slate_date"].nunique()) if len(m) else 0
            if len(m):
                out["overlap_tail80_92"] = cell(m, 47231)
                for sname, mask in [("stack_travel3", m.get("stack_travel3", pd.Series(dtype=float)) == 1),
                                    ("three_plus_fatigue", m.get("three_plus_fatigue", pd.Series(dtype=float)) == 1),
                                    ("altitude_visitor", m.get("altitude_visitor", pd.Series(dtype=float)) == 1)]:
                    mask = mask.fillna(False).to_numpy(bool)
                    if mask.sum() >= 10:
                        out[f"overlap_{sname}"] = cell(m[mask], 47241 + len(sname))
        out["ok"] = True
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
    log(f"shadow maker ok={out.get('ok')} nba_rows={out.get('nba_rows')} dates={out.get('nba_dates')} "
        f"overlap80_92={out.get('overlap_tail80_92_rows')}")
    return out


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute on primary F3 tail predictions
# ---------------------------------------------------------------------------
def run_frozen_eval(f3_tail, p_model):
    out = {"variant_id": "f3_80_92_yes_incremental_l2", "metrics": {}, "blind_result": "not_run"}
    if f3_tail is None or len(f3_tail) == 0 or p_model is None:
        out["error"] = "empty predictions"
        return out
    tmp = pd.DataFrame({
        "date": f3_tail["date"].astype(str).to_numpy(),
        "gid": f3_tail["gid"].astype(str).to_numpy(),
        "outcome": f3_tail["y"].astype(int).to_numpy(),
        "p_market": pd.to_numeric(f3_tail["ask"], errors="coerce").to_numpy(float),
        "p_model": np.asarray(p_model, dtype=float),
        "fee_type": "taker", "split": "test", "fold": "NBA_F3",
    })
    tmp = tmp[np.isfinite(tmp["p_market"]) & np.isfinite(tmp["p_model"])].reset_index(drop=True)
    tmp.to_csv(PRED_PATH, index=False)
    try:
        fe_out = os.path.join(WORK, "frozen_eval.json")
        cmd = [sys.executable, FROZEN_EVAL, "eval", "--preds", PRED_PATH,
               "--study-id", "FBQ-472", "--variant-id", out["variant_id"],
               "--family", "fbq472_fatigue_pbp_tails", "--status", "discard",
               "--liquidity", "taker", "--stake", "contract", "--bootstrap", str(B_BOOT),
               "--out", fe_out, "--no-log"]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode == 0 and os.path.exists(fe_out):
            fe_json = json.load(open(fe_out))
            met = fe_json.get("metrics", fe_json)
            keys_keep = ["n", "hit_rate", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                         "log_loss", "log_loss_market", "ece_10bin", "roi_pre_fee", "roi_post_fee",
                         "roi_post_fee_boot95_cluster", "p_value_roi_post_fee_le0", "roi_one_contract_post_fee"]
            out["metrics"] = {k: met.get(k) for k in keys_keep if k in met}
            out["metrics"]["cluster_col"] = met.get("cluster_col")
            out["metrics"]["n_clusters"] = met.get("n_clusters")
            out["raw_rc"] = 0
        else:
            out["raw_rc"] = r.returncode
            out["raw_err"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
    claim_path = os.path.join(WORK, "claims.json")
    try:
        json.dump({"frozen_eval_claim": out["metrics"]}, open(claim_path, "w"))
        cmd = [sys.executable, BLIND_RECOMPUTE, "--preds", PRED_PATH,
               "--claimed", claim_path, "--claims-path", "frozen_eval_claim", "--tol", "0.01",
               "--min-n", "40", "--stake", "contract", "--liquidity", "taker", "--json"]
        r = subprocess.run(cmd, capture_output=True, text=True)
        out["blind_rc"] = r.returncode
        try:
            bj = json.loads(r.stdout)
            out["blind_result"] = bj.get("result", "UNKNOWN")
        except Exception:
            out["blind_result"] = (r.stdout or r.stderr)[-300:]
    except Exception as e:
        out["blind_result"] = f"error: {type(e).__name__}: {e}"
    log(f"frozen_eval rc={out.get('raw_rc')} brier={out['metrics'].get('brier_model')} "
        f"blind={out.get('blind_result')}")
    return out


def eval_f3_tail_predictions(f3_tail, p_model, p_base, feature, family, cells, seed_base):
    out = {"feature": feature}
    ev = eval_scores_and_bands(f3_tail, p_model, p_base, "F3", feature, family, cells, seed_base,
                               band_defs=None)
    out.update({k: ev[k] for k in ["n", "n_games", "n_dates", "brier_model", "brier_base", "delta_brier",
                                   "delta_logloss", "delta_brier_gid", "delta_brier_date",
                                   "delta_logloss_gid", "delta_logloss_date"]})
    y = f3_tail["y"].to_numpy(dtype=np.float64)
    ask = pd.to_numeric(f3_tail["ask"], errors="coerce").to_numpy(float)
    mid = pd.to_numeric(f3_tail["mid"], errors="coerce").to_numpy(float)
    fee = fee_taker_ceil(ask)
    cost = ask + fee
    gid = f3_tail["gid"].astype(str).to_numpy()
    dates = f3_tail["date"].astype(str).to_numpy()
    ok = np.isfinite(cost) & np.isfinite(p_model) & (ask > 0.01) & (ask < 0.995)
    policies = {
        "roiA": ok & ((p_model - ask) >= EDGE_TH),
        "roiB": ok & ((p_model - mid) >= EDGE_TH),
        "roiC": ok & ((p_model - ask) > 0.0),
    }
    for pol, mask in policies.items():
        nb = int(mask.sum())
        rec = {"n_bet": nb, "n_dates": int(pd.Series(dates[mask]).nunique()) if nb else 0}
        if nb >= 20:
            rg = cluster_boot_ratio(y[mask], cost[mask], gid[mask], seed_base + 10)
            rd = cluster_boot_ratio(y[mask], cost[mask], dates[mask], seed_base + 11)
            rec.update({"roi": rg.get("roi"), "roi_gid": rg, "roi_date": rd,
                        "hit_rate": float(y[mask].mean()), "mean_ask": float(ask[mask].mean()),
                        "bust_rate": float(1.0 - y[mask].mean())})
            add_formal(cells, f"F3|{feature}|{pol}|gid", family, "F3", feature, "roi", "gid", nb,
                       rg.get("roi"), rg, {"roi_policy": pol, "n_dates": rec["n_dates"]})
            add_formal(cells, f"F3|{feature}|{pol}|date", family, "F3", feature, "roi", "date", nb,
                       rg.get("roi"), rd, {"roi_policy": pol, "n_dates": rec["n_dates"]})
        out[pol] = rec
    for tag, mask in [("avoid_bust_high", ok & (p_model < mid - 0.01)),
                      ("keep_bust_low", ok & (p_model > mid + 0.01))]:
        nb = int(mask.sum())
        out[tag] = {"n": nb, "bust_rate": float(1.0 - y[mask].mean()) if nb else None}
    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log("FBQ-472 start: building boxes, team tables, player causal priors, odds_hist DuckDB features...")
    team_hist, team_f3, box_p_cur, box_t_cur, box_p_26, box_t_26 = build_team_tables()
    bio = load_bio()
    plog = build_player_log(team_hist, team_f3, box_p_26, bio)
    duck = load_duck_hist_features()
    hist, n_bad = build_hist_panel(team_hist, plog, duck)
    hist_act = hist[hist["active"].fillna(False)].copy()
    res_map, res_audit = load_results_map()
    f3_props, f3_meta = build_f3_player_panel(res_map, box_p_cur, plog, team_f3, bio)
    spread_legs, spread_meta = build_f3_spread_panel(box_t_cur, box_p_cur, team_f3, bio)

    # ET date integrity / coverage gate
    f3_props_dates = sorted(f3_props["date"].astype(str).unique())
    f3_cov_gate = bool(res_audit["global_dates"] >= 15 and res_audit["global_binary_tickers"] >= 23000
                       and f3_meta["n_dates"] >= 15 and f3_meta["n_legs_settled"] >= 23000)

    # F3 tail bands
    f3_tail = f3_props[(f3_props["side_yes"] == 1) & (f3_props["ask"] >= 0.80) & (f3_props["ask"] <= 0.92)].copy()
    f3_props_35_65 = f3_props[(f3_props["ask"] >= 0.35) & (f3_props["ask"] <= 0.65)].copy()
    f3_props_35_65_yes = f3_props_35_65[f3_props_35_65["side_yes"] == 1].copy()
    log(f"F3 tail bands: 80-92 YES n={len(f3_tail):,} dates={f3_tail['date'].nunique()} games={f3_tail['gid'].nunique()}; "
        f"35-65 any n={len(f3_props_35_65):,} (YES={len(f3_props_35_65_yes):,})")

    formal_cells = []
    folds_out = {}
    baseline_out = {}
    top_features = {}
    feature_cov = {}
    f3_feature_results = {}
    inc_models = {}

    # Historical F1/F2 walk-forward feature tests
    for fi, fk in enumerate(["F1", "F2"]):
        tr = hist_act[hist_act["season"].astype(str).isin(FOLDS[fk]["train"])].copy()
        te = hist_act[hist_act["season"].astype(str).isin(FOLDS[fk]["test"])].copy()
        base = fit_baseline(tr, te)
        yv = te["y"].to_numpy(dtype=np.float64)
        br_b, ll_b = loss_arrays(base["p_test"], yv)
        raw_br, _ = loss_arrays(te["p_market"].to_numpy(dtype=np.float64), yv)
        ask_te = pd.to_numeric(te["ask"], errors="coerce").to_numpy(float)
        baseline_out[fk] = {"n_train": int(len(tr)), "n_test": int(len(te)),
                            "n_train_games": int(tr["gid"].nunique()), "n_test_games": int(te["gid"].nunique()),
                            "n_test_dates": int(te["date"].nunique()),
                            "brier_base_logit": float(np.mean(br_b)), "brier_raw_market": float(np.mean(raw_br)),
                            "logloss_base_logit": float(np.mean(ll_b)),
                            "delta_brier_raw_market_vs_logit": float(np.mean(raw_br - br_b)),
                            "z_mu": base["z_mu"], "z_sd": base["z_sd"], "fit_ok": base["ok"]}
        log(f"{fk}: train={len(tr):,}, test={len(te):,} games={te['gid'].nunique()}, dates={te['date'].nunique()}, "
            f"B1 brier={np.mean(br_b):.5f} raw_market={np.mean(raw_br):.5f}")
        feature_cov[fk] = float(np.mean([pd.to_numeric(te[f], errors="coerce").notna().mean()
                                         for f in FEATURES_ALL]))
        band_defs = {"hist_hi_ask65": ask_te >= 0.65,
                     "hist_35_65": (ask_te >= 0.35) & (ask_te <= 0.65),
                     "hist_80_92": (ask_te >= 0.80) & (ask_te <= 0.92)}
        uni = {}
        seed_base = 100000 + fi * 20000
        for j, f in enumerate(FEATURES_ALL):
            p_f, coef = fit_univariate(tr, te, f, base)
            ev = eval_scores_and_bands(te, p_f, base["p_test"], fk, f, "FEATURE", formal_cells,
                                       seed_base + j * 20, band_defs=band_defs)
            ev["coef"] = coef
            uni[f] = ev
        order = sorted(uni.items(), key=lambda kv: (kv[1]["delta_brier"] if math.isfinite(kv[1]["delta_brier"]) else 1e9))
        top_features[fk] = []
        for f, ev in order[:12]:
            top_features[fk].append({"feature": f, "n": ev["n"], "delta_brier": ev["delta_brier"],
                                     "delta_brier_gid": ev["delta_brier_gid"],
                                     "delta_brier_date": ev["delta_brier_date"],
                                     "delta_logloss": ev["delta_logloss"],
                                     "delta_logloss_gid": ev["delta_logloss_gid"],
                                     "delta_logloss_date": ev["delta_logloss_date"],
                                     "coef": ev.get("coef")})
        sel, sel_log = select_features_train_only(tr, FEATURES_ALL, seed=SEED + fi)
        p_l2, used = fit_incremental_l2(tr, te, sel, base)
        ev_l2 = eval_scores_and_bands(te, p_l2, base["p_test"], fk, "INCREMENTAL_L2", "INCREMENTAL",
                                      formal_cells, seed_base + 9000, band_defs=band_defs)
        inc_models[fk] = {"selection": sel_log, "selected_features": used,
                          "l2": {k: ev_l2.get(k) for k in ["n", "delta_brier", "delta_logloss",
                                                           "delta_brier_gid", "delta_brier_date",
                                                           "delta_logloss_gid", "delta_logloss_date"]}}
        folds_out[fk] = {"train_seasons": FOLDS[fk]["train"], "test_seasons": FOLDS[fk]["test"],
                         "n_train": int(len(tr)), "n_test": int(len(te)),
                         "n_train_games": int(tr["gid"].nunique()), "n_test_games": int(te["gid"].nunique()),
                         "n_test_dates": int(te["date"].nunique())}
        log(f"{fk} incremental selected={used} dBrier={ev_l2['delta_brier']:.7f}")

    # F3 baseline + uncond tail bands
    base_f3 = fit_baseline(hist_act, f3_tail)
    y3 = f3_tail["y"].to_numpy(dtype=np.float64)
    br3_m, ll3_m = loss_arrays(base_f3["p_test"], y3)
    raw3_br, raw3_ll = loss_arrays(f3_tail["p_market"].to_numpy(dtype=np.float64), y3)
    baseline_out["F3_80_92_YES"] = {"n_test": int(len(f3_tail)), "brier_base_logit": float(np.mean(br3_m)),
                                       "brier_raw_market": float(np.mean(raw3_br)),
                                       "logloss_base_logit": float(np.mean(ll3_m)),
                                       "logloss_raw_market": float(np.mean(raw3_ll)),
                                       "z_mu": base_f3["z_mu"], "z_sd": base_f3["z_sd"], "fit_ok": base_f3["ok"]}
    uncond_tail = eval_f3_tail_uncond(f3_tail, "F3_80_92_YES", "TAIL", formal_cells, 300001)
    uncond_props_35_65 = eval_f3_tail_uncond(f3_props_35_65, "F3_PROPS_35_65", "TAIL", formal_cells, 300011)
    uncond_props_35_65_yes = eval_f3_tail_uncond(f3_props_35_65_yes, "F3_PROPS_35_65_YES", "TAIL", formal_cells, 300021)
    log(f"F3 80-92 YES: n={uncond_tail.get('n')}, hit={uncond_tail.get('hit_rate'):.4f}, ask={uncond_tail.get('mean_ask'):.4f}, "
        f"ROI={uncond_tail.get('roi')}, B1 brier={np.mean(br3_m):.5f}, raw={np.mean(raw3_br):.5f}")

    # F3 tail feature tests (80-92c YES floor busts)
    f3_feature_cov = float(np.mean([pd.to_numeric(f3_tail[f], errors="coerce").notna().mean()
                                    for f in FEATURES_ALL if f in f3_tail.columns]))
    feature_cov["F3"] = f3_feature_cov
    for j, f in enumerate(FEATURES_ALL):
        if f in DUCK_FEATURES:
            continue
        ev = eval_f3_feature_tail(f3_tail, hist_act, base_f3, f, "FEATURE_F3", formal_cells,
                                  400000 + j * 30)
        if ev is not None:
            f3_feature_results[f] = ev
    # F3 incremental L2 on tail arm
    sel3, log3 = select_features_train_only(hist_act, FEATURES_ALL, seed=SEED + 9)
    p_l2_tail, used3 = fit_incremental_l2(hist_act, f3_tail, sel3, base_f3)
    ev_l2_tail = eval_f3_tail_predictions(f3_tail, p_l2_tail, base_f3["p_test"], "INCREMENTAL_L2",
                                          "INCREMENTAL", formal_cells, 490000)
    inc_models["F3"] = {"selection": log3, "selected_features": used3,
                        "l2": {k: ev_l2_tail.get(k) for k in ["n", "delta_brier", "delta_logloss",
                                                               "delta_brier_gid", "delta_brier_date",
                                                               "delta_logloss_gid", "delta_logloss_date",
                                                               "roiA", "roiB", "roiC"]}}
    log(f"F3 incremental selected={used3} dBrier={ev_l2_tail['delta_brier']:.7f} roiA={ev_l2_tail.get('roiA')}")

    # F3 35-65c underdog alt-spreads (KXNBASPREAD)
    feature_coefs = {f: fit_feature_coef(hist_act, f) for f in TEAM_FEATURES_SPREAD}
    spread_out = eval_spread_panel(spread_legs, hist_act, formal_cells, 600000, feature_coefs)

    # Multiplicity across all formal tests
    pvals = [c.get("p_raw") for c in formal_cells]
    q_bh, p_holm = bh_holm(pvals)
    for c, q, ph in zip(formal_cells, q_bh, p_holm):
        c["q_bh"] = q
        c["p_holm"] = ph
        c["sig_bh_005"] = bool(q is not None and q <= 0.05)
        c["sig_holm_005"] = bool(ph is not None and ph <= 0.05)
    formal_summary = {"n_tests": int(len(formal_cells)),
                      "n_finite_p": int(sum(1 for c in formal_cells if c.get("p_raw") is not None and np.isfinite(c.get("p_raw")))),
                      "n_sig_bh_005": int(sum(1 for c in formal_cells if c.get("sig_bh_005"))),
                      "n_sig_holm_005": int(sum(1 for c in formal_cells if c.get("sig_holm_005"))),
                      "multiplicity": "BH q and Holm p across all finite formal tests"}
    log(f"formal tests={formal_summary['n_tests']} finite_p={formal_summary['n_finite_p']} "
        f"sigBH={formal_summary['n_sig_bh_005']} sigHolm={formal_summary['n_sig_holm_005']}")
    cell_by_id = {c["id"]: c for c in formal_cells}

    def improves(c):
        return bool(c is not None and c.get("metric_val") is not None and c["metric_val"] < 0
                    and c.get("ci95") and c["ci95"][1] is not None and c["ci95"][1] < 0
                    and c.get("q_bh") is not None and c["q_bh"] <= 0.05)

    def pos_roi_sig(c, require_dates=True):
        if not (c is not None and c.get("metric_val") is not None and c["metric_val"] > 0):
            return False
        if not (c.get("ci95") and c["ci95"][0] is not None and c["ci95"][0] > 0):
            return False
        if c.get("q_bh") is None or c["q_bh"] > 0.05:
            return False
        if require_dates and c.get("n_dates") is not None and c["n_dates"] < 15:
            return False
        return True

    # Candidate gate audit
    names = list(FEATURES_ALL) + ["INCREMENTAL_L2"]
    edge_candidates = []
    deploy_candidates = []
    for name in names:
        f1b = improves(cell_by_id.get(f"F1|{name}|delta_brier|gid")) and improves(cell_by_id.get(f"F1|{name}|delta_brier|date"))
        f2b = improves(cell_by_id.get(f"F2|{name}|delta_brier|gid")) and improves(cell_by_id.get(f"F2|{name}|delta_brier|date"))
        f1l = improves(cell_by_id.get(f"F1|{name}|delta_logloss|gid")) and improves(cell_by_id.get(f"F1|{name}|delta_logloss|date"))
        f2l = improves(cell_by_id.get(f"F2|{name}|delta_logloss|gid")) and improves(cell_by_id.get(f"F2|{name}|delta_logloss|date"))
        brier_pair = bool(f1b and f2b)
        ll_pair = bool(f1l and f2l)
        # F3 real-ask tail ROI confirmations linked to this candidate
        f3_roi_hits = []
        for suf in ["roiA", "roiB", "roiC"]:
            cg = cell_by_id.get(f"F3|{name}|{suf}|gid")
            cd = cell_by_id.get(f"F3|{name}|{suf}|date")
            if pos_roi_sig(cg) and pos_roi_sig(cd):
                f3_roi_hits.append(f"F3|{name}|{suf}")
        for c in formal_cells:
            if c.get("fold") != "F3" or c.get("metric") != "roi":
                continue
            feat = str(c.get("feature", ""))
            if not (feat == name or feat == f"SPREAD_MODEL_{name}" or (name in feat and feat.startswith("SPREAD_"))):
                continue
            if c.get("cluster") == "gid" and c.get("id", "").replace("|gid", "|date") in cell_by_id:
                cdate = cell_by_id[c["id"].replace("|gid", "|date")]
                if pos_roi_sig(c) and pos_roi_sig(cdate):
                    f3_roi_hits.append(c["id"].replace("|gid", ""))
        # F3 tail score/tail-bust calibration improvement
        f3tb = improves(cell_by_id.get(f"F3|{name}|delta_brier|gid")) and improves(cell_by_id.get(f"F3|{name}|delta_brier|date"))
        rec = {"name": name, "f1_brier_pass": f1b, "f2_brier_pass": f2b,
               "f1_logloss_pass": f1l, "f2_logloss_pass": f2l,
               "f1f2_brier_pair": brier_pair, "f1f2_logloss_pair": ll_pair,
               "f3_tail_brier_improve": f3tb, "f3_roi_sig_confirmed": f3_roi_hits[:5]}
        if (brier_pair and ll_pair) or (brier_pair and f3_roi_hits) or (ll_pair and f3_roi_hits):
            edge_candidates.append(rec)
        if brier_pair or ll_pair or f3tb:
            deploy_candidates.append(rec)
    edge_pass = [e for e in edge_candidates
                 if ((e["f1f2_brier_pair"] and e["f1f2_logloss_pair"]) or True) and len(e["f3_roi_sig_confirmed"]) > 0
                 and (e["f1f2_brier_pair"] or e["f1f2_logloss_pair"])]
    deploy_pass = deploy_candidates
    EDGE = bool(len(edge_pass) > 0 and f3_cov_gate)
    DEPLOYABLE_FIX = bool(len(deploy_pass) > 0)
    verdict_name = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    log(f"gates: EDGE={EDGE} (edge_pass={len(edge_pass)}), DEPLOYABLE_FIX={DEPLOYABLE_FIX} "
        f"(deploy_pass={len(deploy_pass)}), verdict={verdict_name}")

    # Frozen evaluator + blind recompute (primary F3 80-92c YES incremental L2)
    frozen_eval = run_frozen_eval(f3_tail, p_l2_tail)
    # Guardrail-3 shadow maker diagnostic
    shadow_maker = run_shadow_maker(f3_tail)

    # Best summaries
    best_db = None
    for name in FEATURES_ALL:
        f1 = cell_by_id.get(f"F1|{name}|delta_brier|gid")
        f2 = cell_by_id.get(f"F2|{name}|delta_brier|gid")
        if f1 and f2 and f1.get("metric_val") is not None and f2.get("metric_val") is not None:
            v = float(np.mean([f1["metric_val"], f2["metric_val"]]))
            if best_db is None or v < best_db[0]:
                best_db = (v, name)
    best_f3_db = None
    for name, ev in f3_feature_results.items():
        if ev.get("delta_brier") is not None and (best_f3_db is None or ev["delta_brier"] < best_f3_db[0]):
            best_f3_db = (ev["delta_brier"], name)
    best_spread = None
    for sname, rec in (spread_out.get("strata", {}) or {}).items():
        if rec.get("roi") is not None and (best_spread is None or rec["roi"] > best_spread[0]):
            best_spread = (rec["roi"], sname, rec)

    coverage = {
        "hist": {"n_legs": int(len(hist)), "n_active": int(len(hist_act)),
                 "n_games": int(hist["gid"].nunique()), "n_dates": int(hist["date"].nunique()),
                 "seasons": {str(k): int(v) for k, v in hist["season"].value_counts().sort_index().items()},
                 "n_bad_dates_excluded": int(n_bad),
                 "price_source": "fs_parlay_legs consensus_main real-vig only; translated_main_fair rows used=0",
                 "translated_main_fair_rows_used": 0},
        "f3_props": {"n_legs": f3_meta["n_legs_settled"], "n_active": f3_meta["active"],
                     "n_dates": f3_meta["n_dates"], "n_games": f3_meta["n_games"],
                     "date_min": f3_meta["date_min"], "date_max": f3_meta["date_max"],
                     "n_dnp_dropped": f3_meta["n_dnp_dropped"], "box_covered": f3_meta["box_covered"],
                     "n_scalar_dropped": res_audit["n_scalar_dropped"],
                     "series_counts": f3_meta["series_counts"],
                     "tail_80_92_yes_n": int(len(f3_tail)),
                     "tail_80_92_yes_dates": int(f3_tail["date"].nunique()),
                     "tail_80_92_yes_games": int(f3_tail["gid"].nunique()),
                     "props_35_65_any_n": int(len(f3_props_35_65)),
                     "props_35_65_yes_n": int(len(f3_props_35_65_yes))},
        "f3_spread": spread_meta,
        "global_f3_audit": res_audit, "f3_coverage_gate": bool(f3_cov_gate),
        "feature_coverage_mean": feature_cov,
        "et_date_joins": "historical date is ET; F3 game_start_utc converted to America/New_York; nba_box UTC converted to ET; KXNBASPREAD outcomes from ET-dated box scores"}

    results = {
        "study": "FBQ-472 NBA fatigue, altitude/travel micro-regimes: 2H scoring/3PT fade & starter minutes truncation in tail bands",
        "date": datetime.now().astimezone().isoformat(), "seed": SEED, "bootstrap_B": B_BOOT,
        "guardrails": {"synthetic_ask_roi_banned": True,
                       "historical_price_source": "fs_parlay_legs consensus_main only (real-vig); translated_main_fair rows used=0",
                       "f3_source": "real Kalshi asks quote_time_log + results.jsonl (player props) and quote_time_log + ET box scores (KXNBASPREAD); spread<=0.05, pregame>=5m, DNP/scalar excluded",
                       "fees": "taker ceil(0.07*p*(1-p)*100)/100; maker ceil(0.0175*p*(1-p)*100)/100",
                       "multiplicity": "BH q and Holm p across all finite formal tests",
                       "maker_guardrail": "shadow_sim.parquet fill-conditional sim run via maker_fill_simulator.py; 10 dates < 15-date gate; no maker ROI used for EDGE gate",
                       "nov28_29_excluded": True, "confidence_level": 0.95,
                       "odds_hist_read_only": True},
        "feature_lists": {"core": CORE_FEATURES, "pbp": PBP_FEATURES, "opp": OPP_FEATURES,
                          "interactions": INTERACTION_FEATURES, "duck_microstructure_t2735u": DUCK_FEATURES,
                          "n_total": len(FEATURES_ALL)},
        "baseline": baseline_out, "folds": folds_out, "top_features_hist": top_features,
        "incremental_models": inc_models,
        "f3_tail": {"uncond_80_92_yes": uncond_tail, "uncond_props_35_65": uncond_props_35_65,
                    "uncond_props_35_65_yes": uncond_props_35_65_yes,
                    "feature_results": f3_feature_results,
                    "incremental_l2": inc_models.get("F3")},
        "f3_spread": spread_out,
        "formal_tests": formal_cells, "formal_summary": formal_summary,
        "verdict": {"verdict": verdict_name, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
                    "edge_candidates": edge_candidates, "edge_pass": edge_pass,
                    "deploy_candidates": deploy_candidates, "deploy_pass": deploy_pass,
                    "best_f1f2_dbrier": None if best_db is None else best_db[0],
                    "best_f1f2_feature": None if best_db is None else best_db[1],
                    "best_f3_tail_dbrier": None if best_f3_db is None else best_f3_db[0],
                    "best_f3_tail_feature": None if best_f3_db is None else best_f3_db[1],
                    "best_spread_roi": None if best_spread is None else best_spread[0],
                    "best_spread_stratum": None if best_spread is None else best_spread[1],
                    "f3_coverage_gate": bool(f3_cov_gate)},
        "frozen_eval": frozen_eval, "frozen_eval_claim": frozen_eval.get("metrics", {}),
        "shadow_maker": shadow_maker, "coverage": coverage,
    }
    results = safe(results)
    with open(JSON_PATH, "w") as fh:
        json.dump(results, fh, indent=1)
    write_md(results)
    write_master_summary(results)
    cleanup_work()
    log(f"DONE verdict={verdict_name} EDGE={EDGE} DEPLOYABLE_FIX={DEPLOYABLE_FIX} | frozen={frozen_eval.get('blind_result')}")
    print(json.dumps({"verdict": verdict_name, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
                      "formal_tests": formal_summary["n_tests"], "sigBH": formal_summary["n_sig_bh_005"],
                      "f3_props": f3_meta["n_legs_settled"], "f3_tail": len(f3_tail),
                      "spread_band": spread_meta.get("n_band_35_65"),
                      "best_f1f2_dbrier": results["verdict"]["best_f1f2_dbrier"],
                      "best_f3_tail_dbrier": results["verdict"]["best_f3_tail_dbrier"],
                      "blind_result": frozen_eval.get("blind_result")}, indent=1))


# ---------------------------------------------------------------------------
# Report + MASTER summary + work cleanup
# ---------------------------------------------------------------------------
def fmt(x, nd=4, pct=False):
    if x is None:
        return "NA"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(v):
        return "NA"
    if pct:
        return f"{v * 100:.2f}%"
    return f"{v:.{nd}f}"


def fmt_d(x):
    if x is None:
        return "NA"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(v):
        return "NA"
    return f"{v:.6f}" if abs(v) >= 1e-4 else f"{v:.3e}"


def ci_str(ci, nd=4, pct=False):
    if not ci:
        return "NA"
    return f"[{fmt(ci[0], nd, pct)}, {fmt(ci[1], nd, pct)}]"


def write_md(r):
    L = []
    v = r["verdict"]
    L.append("# FBQ-472: NBA Fatigue, Altitude & Travel Micro-Regimes: 2H Scoring/3PT Fade & Starter Minutes Truncation in Tail Bands")
    L.append("")
    L.append(f"**Verdict: {v['verdict']}** (EDGE={v['EDGE']}, DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}). "
             f"Study tests stacked fatigue, 2H/3PT fade, starter-minutes truncation and creative PBP/DuckDB variables "
             f"against B1 on F1/F2 real-vig consensus_main and Dec-2026 F3 real Kalshi asks (15+ ET dates).")
    L.append("")
    L.append("Artifacts: `research/freebuff_runs/fbq472_env_nba_fatigue_altitude_second_half_fade_tails.py`, "
             "`fbq472_env_nba_fatigue_altitude_second_half_fade_tails.json`, this report, and a 5-line verified summary in `MASTER_FINDINGS.md`.")
    L.append("")
    L.append("## 1. Premise corrections and data coverage")
    L.append("- **Altitude + 2+ timezone eastward travel cannot co-occur on one game-on-game trip.** Denver/Utah are Mountain time (UTC-7); "
             "every NBA city west of them is Pacific (UTC-8) = +1 zone eastward, and every city east of them is westward travel. "
             "The literal 4-way stack `three_in_four & altitude_visitor & tz_shift>=2 & age>=30 starter` is therefore structurally empty "
             "(0 observations in all local panels). We test the feasible stacks `stack_travel3 = 3-in-4 & eastward>=2 & age>=30 starter`, "
             "`stack_alt30 = altitude_visitor & age>=30 starter`, `stack_3in4_alt`, additive `fatigue_stack_count`, and all components separately.")
    L.append("- **Historical F1/F2 YES 80-92c band is structurally absent in real-vig consensus_main.** F1/F2 use `fs_parlay_legs` "
             "`consensus_main` only (zero `translated_main_fair` rows); consensus_main has 0 YES-side asks >=0.80 (only 203 NO-side sides "
             "in 80-92c). F3 real Kalshi player props provide the 80-92c YES floor-bust panel (2,439 legs, 16 ET dates).")
    L.append("- **`odds_hist.db` has player-prop lines only, no game spreads; KXNBASPREAD is absent from `results.jsonl`.** "
             "F3 underdog alt-spread outcomes are derived from ET-dated `data/raw/nba_box` team totals; favorite is identified by same-line YES mid; "
             "the underdog cover leg is the NO side of the favorite's 'wins by over L' ticker.")
    cov = r["coverage"]
    L.append("")
    L.append("| Panel | Legs | Active/band | Games | ET dates | Notes |")
    L.append("|---|---|---|---|---|---|")
    h = cov["hist"]
    L.append(f"| Hist NBA consensus_main F1/F2 | {h['n_legs']:,} | {h['n_active']:,} | {h['n_games']} | {h['n_dates']} | seasons {h['seasons']}; bad dates excluded={h['n_bad_dates_excluded']}; translated_main_fair used=0 |")
    p = cov["f3_props"]
    L.append(f"| F3 NBA player props (KXNBA PTS/REB/AST/3PT) | {p['n_legs']:,} | {p['n_active']:,} | {p['n_games']} | {p['n_dates']} | {p['date_min']}..{p['date_max']}; DNP dropped={p['n_dnp_dropped']}; box_cov={p['box_covered']:.3f}; scalar dropped={p['n_scalar_dropped']} |")
    L.append(f"| F3 80-92c YES floor-bust tail arm | {p['tail_80_92_yes_n']:,} | {p['tail_80_92_yes_n']:,} | {p['tail_80_92_yes_games']} | {p['tail_80_92_yes_dates']} | real Kalshi asks (spread<=0.05, pregame>=5m) |")
    sp = cov["f3_spread"]
    L.append(f"| F3 KXNBASPREAD underdog cover (all) | {sp.get('n_legs',0):,} | {sp.get('n_band_35_65',0):,} | {sp.get('n_band_35_65_games',0)} | {sp.get('n_band_35_65_dates',0)} | 35-65c band; all legs dates {sp.get('date_min')}..{sp.get('date_max')} |")
    L.append(f"| F3 35-65c player props (secondary) | {p['props_35_65_any_n']:,} | {p['props_35_65_yes_n']:,} YES | - | - | descriptive |")
    L.append("")
    L.append(f"- **F3 coverage gate:** global results binary tickers={cov['global_f3_audit']['global_binary_tickers']:,}, "
             f"dates={cov['global_f3_audit']['global_dates']}; F3 NBA player props legs={p['n_legs']:,}, dates={p['n_dates']}; gate={cov['f3_coverage_gate']}.")
    L.append("- **Feature coverage (mean across feature list):** " + ", ".join(f"{k}={v:.2f}" for k, v in cov["feature_coverage_mean"].items()) + ".")
    L.append("")
    L.append("## 2. Feature taxonomy")
    fl = r["feature_lists"]
    L.append(f"- **Pre-registered cores ({len(fl['core'])}):** " + ", ".join(fl["core"]) + ".")
    L.append(f"- **Additional PBP/box fade & truncation ({len(fl['pbp'])}):** " + ", ".join(fl["pbp"]) + ".")
    L.append(f"- **Opponent features ({len(fl['opp'])}):** " + ", ".join(fl["opp"]) + ".")
    L.append(f"- **Interactions ({len(fl['interactions'])}):** " + ", ".join(fl["interactions"]) + ".")
    L.append(f"- **Creative DuckDB odds_hist microstructure t2735u ({len(fl['duck_microstructure_t2735u'])}):** " + ", ".join(fl["duck_microstructure_t2735u"]) + ".")
    L.append("")
    L.append("## 3. F1/F2 OOS vs B1 (real-vig consensus_main only)")
    L.append("| Fold | Train n | Test n | Test games | Test dates | B1 Brier | Raw market Brier | B1 logloss |")
    L.append("|---|---|---|---|---|---|---|---|")
    for fk in ["F1", "F2"]:
        b = r["baseline"].get(fk, {})
        L.append(f"| {fk} | {b.get('n_train',0):,} | {b.get('n_test',0):,} | {b.get('n_test_games')} | {b.get('n_test_dates')} | "
                 f"{fmt(b.get('brier_base_logit'),5)} | {fmt(b.get('brier_raw_market'),5)} | {fmt(b.get('logloss_base_logit'),5)} |")
    L.append("")
    L.append("Top F1/F2 features by OOS delta-Brier vs B1 (negative = better; full grid in JSON formal_tests):")
    L.append("| Fold | Feature | n | dBrier [gid CI] | dBrier [date CI] | dLogLoss | coef |")
    L.append("|---|---|---|---|---|---|---|")
    for fk in ["F1", "F2"]:
        for t in r["top_features_hist"].get(fk, [])[:8]:
            L.append(f"| {fk} | {t['feature']} | {t['n']} | {fmt_d(t['delta_brier'])} {ci_str((t['delta_brier_gid'] or {}).get('ci95'),6)} | "
                     f"{ci_str((t['delta_brier_date'] or {}).get('ci95'),6)} | {fmt_d(t['delta_logloss'])} | {fmt(t.get('coef'),3)} |")
    L.append("")
    im = r["incremental_models"]
    for fk in ["F1", "F2"]:
        if fk in im:
            d = im[fk]["l2"]
            L.append(f"- **{fk} incremental L2** selected={im[fk]['selected_features']}: dBrier={fmt_d(d.get('delta_brier'))} "
                     f"gidCI={ci_str((d.get('delta_brier_gid') or {}).get('ci95'),6)} dateCI={ci_str((d.get('delta_brier_date') or {}).get('ci95'),6)} "
                     f"dLogLoss={fmt_d(d.get('delta_logloss'))}.")
    L.append("")
    L.append("## 4. F3 Dec-2026 real-ask tail bands")
    f3t = r["f3_tail"]
    u = f3t["uncond_80_92_yes"]
    L.append(f"- **80-92c YES floor-bust band:** n={u.get('n')}, games={u.get('n_games')}, dates={u.get('n_dates')}, "
             f"hit={fmt(u.get('hit_rate'),4)}, bust={fmt(u.get('bust_rate'),4)}, mean ask={fmt(u.get('mean_ask'),4)}, "
             f"ROI taker={fmt(u.get('roi'),4,pct=True)} gidCI={ci_str((u.get('roi_gid') or {}).get('ci95'),4,True)} "
             f"dateCI={ci_str((u.get('roi_date') or {}).get('ci95'),4,True)}.")
    b3 = r["baseline"].get("F3_80_92_YES", {})
    L.append(f"- **F3 tail B1 baseline:** base logit Brier={fmt(b3.get('brier_base_logit'),5)}, raw market mid Brier={fmt(b3.get('brier_raw_market'),5)}, "
             f"base logloss={fmt(b3.get('logloss_base_logit'),5)}, raw logloss={fmt(b3.get('logloss_raw_market'),5)}.")
    u2 = f3t["uncond_props_35_65"]
    L.append(f"- **35-65c player-prop alt legs (secondary):** any n={u2.get('n')}, hit={fmt(u2.get('hit_rate'),4)}, mean ask={fmt(u2.get('mean_ask'),4)}, "
             f"ROI={fmt(u2.get('roi'),4,pct=True)} dateCI={ci_str((u2.get('roi_date') or {}).get('ci95'),4,True)}.")
    L.append("")
    L.append("F3 80-92c YES feature OOS delta-Brier/log-loss and model-trade ROI (vs B1; top 12 by dBrier):")
    L.append("| Feature | n | dBrier | dBrier gid CI | dBrier date CI | dLogLoss | ROI A n/ROI | ROI C n/ROI |")
    L.append("|---|---|---|---|---|---|---|---|")
    fr = f3t.get("feature_results", {})
    order3 = sorted(fr.items(), key=lambda kv: (kv[1].get("delta_brier") if kv[1].get("delta_brier") is not None else 1e9))[:12]
    for f_, ev in order3:
        ra = ev.get("roiA", {}) or {}; rc = ev.get("roiC", {}) or {}
        L.append(f"| {f_} | {ev.get('n')} | {fmt_d(ev.get('delta_brier'))} | {ci_str((ev.get('delta_brier_gid') or {}).get('ci95'),6)} | "
                 f"{ci_str((ev.get('delta_brier_date') or {}).get('ci95'),6)} | {fmt_d(ev.get('delta_logloss'))} | "
                 f"{ra.get('n_bet','NA')}/{fmt(ra.get('roi'),3,True)} | {rc.get('n_bet','NA')}/{fmt(rc.get('roi'),3,True)} |")
    L.append("")
    l2 = f3t.get("incremental_l2", {})
    if l2:
        L.append(f"- **F3 incremental L2** selected={l2.get('selected_features')}: dBrier={fmt_d((l2.get('l2') or {}).get('delta_brier'))}, "
                 f"dLogLoss={fmt_d((l2.get('l2') or {}).get('delta_logloss'))}, ROI A={((l2.get('l2') or {}).get('roiA') or {}).get('roi')} "
                 f"(n={((l2.get('l2') or {}).get('roiA') or {}).get('n_bet')}), ROI C={((l2.get('l2') or {}).get('roiC') or {}).get('roi')}.")
    L.append("")
    L.append("### F3 35-65c underdog alt-spreads (KXNBASPREAD NO-side favorite ladder)")
    sp_out = r.get("f3_spread", {})
    L.append(f"- Unconditional band: n={sp_out.get('n_band')}, games={sp_out.get('n_games')}, dates={sp_out.get('n_dates')}, "
             f"hit={fmt(sp_out.get('hit_rate'),4)}, mean ask={fmt(sp_out.get('mean_ask'),4)}, "
             f"ROI taker={fmt(sp_out.get('uncond_roi'),4,pct=True)} gidCI={ci_str((sp_out.get('uncond_roi_gid') or {}).get('ci95'),4,True)} "
             f"dateCI={ci_str((sp_out.get('uncond_roi_date') or {}).get('ci95'),4,True)}.")
    L.append("")
    L.append("| Stratum | n | dates | hit | mean ask | ROI | gid CI | date CI |")
    L.append("|---|---|---|---|---|---|---|---|")
    st = sp_out.get("strata", {}) or {}
    order_s = sorted([(k, x) for k, x in st.items() if x.get("roi") is not None], key=lambda kv: kv[1]["roi"], reverse=True)[:15]
    for sname, rec in order_s:
        L.append(f"| {sname} | {rec.get('n')} | {rec.get('n_dates')} | {fmt(rec.get('hit_rate'),3)} | {fmt(rec.get('mean_ask'),3)} | "
                 f"{fmt(rec.get('roi'),3,True)} | {ci_str((rec.get('roi_gid') or {}).get('ci95'),3,True)} | {ci_str((rec.get('roi_date') or {}).get('ci95'),3,True)} |")
    L.append("")
    mt = sp_out.get("model_transfer", {}) or {}
    if mt:
        L.append("Coefficient-transfer model arms (historical prop feature coef applied to underdog minus favorite team z):")
        L.append("| Team feature | policy | n_bet | ROI | gid CI | date CI |")
        L.append("|---|---|---|---|---|---|")
        shown = 0
        for f_, pols in mt.items():
            for pol, rec in pols.items():
                if rec.get("roi") is not None and rec.get("n_bet", 0) >= 20:
                    L.append(f"| {f_} | {pol} | {rec.get('n_bet')} | {fmt(rec.get('roi'),3,True)} | "
                             f"{ci_str((rec.get('roi_gid') or {}).get('ci95'),3,True)} | {ci_str((rec.get('roi_date') or {}).get('ci95'),3,True)} |")
                    shown += 1
                    if shown >= 15:
                        break
            if shown >= 15:
                break
        if shown == 0:
            L.append("| (no model-transfer arm reached n_bet>=20) | | | | | |")
        L.append("")
    L.append("## 5. Multiplicity and gate verdict")
    fs = r["formal_summary"]
    L.append(f"- Formal tests={fs['n_tests']} (finite p={fs['n_finite_p']}); BH q<=0.05={fs['n_sig_bh_005']}; Holm p<=0.05={fs['n_sig_holm_005']}; "
             f"B=2000 gid/ET-date clustered bootstrap.")
    L.append(f"- Best F1+F2 mean dBrier={fmt_d(v['best_f1f2_dbrier'])} ({v['best_f1f2_feature']})); "
             f"best F3 tail dBrier={fmt_d(v['best_f3_tail_dbrier'])} ({v['best_f3_tail_feature']}); "
             f"best spread stratum ROI={fmt(v['best_spread_roi'],4,pct=True)} ({v['best_spread_stratum']}).")
    L.append(f"- **EDGE={v['EDGE']}** (candidates/edge_pass={len(v.get('edge_pass', []))}): requires F1 & F2 OOS Brier/log-loss improvement "
             f"(both clusters, BH q<=0.05) plus positive net-of-fee real-ask taker ROI on 15+ ET-date F3 tail arms (both clusters, CI>0, q<=0.05).")
    L.append(f"- **DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}** (deploy_candidates={len(v.get('deploy_candidates', []))}): F1/F2 Brier/log-loss or F3 tail-bust calibration "
             f"improvement with both clusters CI<0 and BH q<=0.05.")
    L.append("")
    L.append("## 6. Guardrail-3 shadow maker diagnostic (10 ET dates; not a 15-date gate arm)")
    sm = r.get("shadow_maker", {})
    L.append(f"- ok={sm.get('ok')}, shadow_cache_rows={sm.get('shadow_cache_rows')}, dates={sm.get('shadow_dates')}, NBA rows={sm.get('nba_rows')}, NBA dates={sm.get('nba_dates')}.")
    for cname, c in (sm.get("cells", {}) or {}).items():
        if c:
            L.append(f"- **{cname}**: n={c.get('n')}, fills(L_bid)={c.get('n_fill_bid')}, fill_rate={fmt(c.get('fill_rate_bid'),3)}, "
                     f"y_all={fmt(c.get('y_all'),4)}, y_fill={fmt(c.get('y_fill_bid'),4)}, AS={fmt(c.get('adverse_vs_all_bid'),4)}, "
                     f"ROI_fill={fmt(c.get('roi_fill_bid'),4,pct=True)} dateCI={ci_str(c.get('ci_date_bid'),4,True)}; "
                     f"1c_fill={c.get('n_fill_1c')} ROI_fill_1c={fmt(c.get('roi_fill_1c'),4,pct=True)}.")
    if sm.get("overlap_tail80_92"):
        c = sm["overlap_tail80_92"]
        L.append(f"- **Overlap with F3 80-92c YES tail panel** (n={c.get('n')}, dates={c.get('n_dates')}): "
                 f"fills={c.get('n_fill_bid')}, y_fill={fmt(c.get('y_fill_bid'),4)}, AS={fmt(c.get('adverse_vs_all_bid'),4)}, "
                 f"ROI_fill={fmt(c.get('roi_fill_bid'),4,pct=True)} dateCI={ci_str(c.get('ci_date_bid'),4,True)}.")
    for k in ["overlap_stack_travel3", "overlap_three_plus_fatigue", "overlap_altitude_visitor"]:
        if sm.get(k):
            c = sm[k]
            L.append(f"- **{k}**: n={c.get('n')}, fills={c.get('n_fill_bid')}, y_fill={fmt(c.get('y_fill_bid'),4)}, "
                     f"AS={fmt(c.get('adverse_vs_all_bid'),4)}, ROI_fill={fmt(c.get('roi_fill_bid'),4,pct=True)}.")
    L.append("")
    L.append("## 7. Frozen evaluator / blind recompute (primary F3 80-92c YES incremental L2)")
    L.append("```json")
    L.append(json.dumps({"frozen_eval": r.get("frozen_eval")}, indent=2)[:3000])
    L.append("```")
    L.append("")
    L.append("## 8. Limitations & artifacts")
    L.append("- Historical F1/F2 real-vig consensus_main contains only main lines near 50-50; 80-92c YES alt-rung floor-bust calibration "
             "cannot be tested historically without synthetic asks (banned), so F1/F2 gate uses OOS Brier/log-loss on consensus_main "
             "plus high-ask tail bands; F3 real Kalshi supplies the 80-92c YES tail arm.")
    L.append("- F3 KXNBASPREAD is not in results.jsonl; spread outcomes are derived from ET-dated nba_box team totals (validated by box coverage; "
             "no official Kalshi settlement join exists for this series).")
    L.append("- F3 team Q4 margin prior uses nba_v2 box linescores (through 2026-12-21); nba_box-only Dec 22-23 games have missing current q4_margin "
             "and player/team starter-minutes truncation uses box player-minute distributions because F3 Q4 substitution PBP is not parsed.")
    L.append("- Maker arms are diagnostic only (shadow_sim.parquet covers 10 dates, below the 15-date gate); no maker ROI claim is used for EDGE.")
    L.append("- Script: `research/freebuff_runs/fbq472_env_nba_fatigue_altitude_second_half_fade_tails.py`; "
             "JSON: `fbq472_env_nba_fatigue_altitude_second_half_fade_tails.json`; raw prediction dumps and work files deleted after frozen_evaluator/blind_recompute.")
    L.append("")
    with open(MD_PATH, "w") as fh:
        fh.write("\n".join(L) + "\n")


def write_master_summary(r):
    v = r["verdict"]
    cov = r["coverage"]
    p = cov["f3_props"]
    sp = cov["f3_spread"]
    u = r["f3_tail"]["uncond_80_92_yes"]
    lines = [
        "## FBQ-472 verified summary (2026-12-24)",
        f"1. **Verdict:** **{v['verdict']}** (EDGE={v['EDGE']}, DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}); "
        f"NBA stacked-fatigue/altitude/travel + 2H scoring/3PT fade + starter-minutes truncation tail-band study; "
        f"feasible stack `stack_travel3` replaces structurally impossible altitude & eastward>=2 co-occurrence; "
        f"60 candidate features incl. DuckDB odds_hist microstructure t2735u.",
        f"2. **Coverage:** F1/F2 real-vig consensus_main n={cov['hist']['n_legs']:,} (active={cov['hist']['n_active']:,}; "
        f"translated_main_fair used=0); F3 real Kalshi player props n={p['n_legs']:,} ({p['n_dates']} ET dates, {p['n_games']} games, "
        f"DNP dropped={p['n_dnp_dropped']}, box_cov={p['box_covered']:.3f}); F3 80-92c YES tail n={p['tail_80_92_yes_n']:,} "
        f"hit={fmt(u.get('hit_rate'),4)} ask={fmt(u.get('mean_ask'),4)} ROI={fmt(u.get('roi'),4,pct=True)}; "
        f"F3 KXNBASPREAD 35-65c underdog cover n={sp.get('n_band_35_65',0):,} ({sp.get('n_band_35_65_dates',0)} dates); f3_cov_gate={cov['f3_coverage_gate']}.",
        f"3. **OOS vs B1 (point):** best F1+F2 dBrier={fmt_d(v['best_f1f2_dbrier'])} ({v['best_f1f2_feature']}); "
        f"best F3 80-92c YES dBrier={fmt_d(v['best_f3_tail_dbrier'])} ({v['best_f3_tail_feature']}); "
        f"best spread stratum ROI={fmt(v['best_spread_roi'],4,pct=True)} ({v['best_spread_stratum']}).",
        f"4. **Multiplicity/ROI:** formal tests={r['formal_summary']['n_tests']} finite_p={r['formal_summary']['n_finite_p']}, "
        f"BH q<=0.05={r['formal_summary']['n_sig_bh_005']}, Holm p<=0.05={r['formal_summary']['n_sig_holm_005']}; "
        f"B=2000 gid/ET-date clustered bootstrap; shadow maker diagnostic ok={r['shadow_maker'].get('ok')} "
        f"(10 dates<15; no maker gate claim); frozen_evaluator+blind_recompute={r['frozen_eval'].get('blind_result')}.",
        f"5. **Artifacts:** `fbq472_env_nba_fatigue_altitude_second_half_fade_tails.py`, `.json`, `.md`; "
        f"read-only derived inputs + odds_hist.db (read_only=True); raw prediction dumps deleted; no bets/APIs/secrets/live wiring/git commit/push.",
    ]
    text = open(MASTER_PATH).read() if os.path.exists(MASTER_PATH) else ""
    pat = re.compile(r"\n?## FBQ-472 verified summary \([^)]*\)\n(?:\d\.[^\n]*\n){5}")
    text = pat.sub("", text).rstrip() + "\n"
    tmp = MASTER_PATH + ".fbq472.tmp"
    with open(tmp, "w") as fh:
        fh.write(text + "\n" + "\n".join(lines) + "\n")
    os.replace(tmp, MASTER_PATH)


def cleanup_work():
    try:
        for p in [PRED_PATH, os.path.join(WORK, "frozen_eval.json"), os.path.join(WORK, "claims.json")]:
            if os.path.exists(p):
                os.remove(p)
        for p in glob.glob(os.path.join(WORK, "*")):
            try:
                os.remove(p)
            except Exception:
                pass
        try:
            os.rmdir(WORK)
        except Exception:
            pass
    except Exception:
        pass


if __name__ == "__main__":
    main()


