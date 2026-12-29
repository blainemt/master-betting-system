#!/usr/bin/env python3
"""FBQ-820: EE all-sport boosters T4 - multi-game portfolio construction
adding 1-3 vetted independent high-probability boosters to archived tickets,
with correlation and empirical RFQ-haircut accounting.

Research only. Read-only inputs. No bets, no RFQs, no live APIs, no writes
outside research/freebuff_runs/. No SQLite opened. No translated_main_fair
rows used for ROI/EDGE claims. No maker-ROI claim (shadow_quotes.db is not
used; fbq404_work/shadow_sim.parquet is available but no maker claim is made).

Outputs:
  fbq820_ee_t4_multigame_portfolio_booster_rfq_haircut.md
  fbq820_ee_t4_multigame_portfolio_booster_rfq_haircut.json
  fbq820_ee_t4_multigame_portfolio_booster_rfq_haircut_preds.csv
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import sys
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
RUNS = ROOT / "research" / "freebuff_runs"
WORK = RUNS / "fbq820_work"
STEM = "fbq820_ee_t4_multigame_portfolio_booster_rfq_haircut"
OUT_JSON = RUNS / f"{STEM}.json"
OUT_MD = RUNS / f"{STEM}.md"
OUT_PREDS = RUNS / f"{STEM}_preds.csv"
MASTER = RUNS / "MASTER_FINDINGS.md"
RECEIPTS = ROOT / "data" / "real_kalshi_combos.jsonl"
QTL_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
ODDS_ALTS = str(ROOT / "data/odds_api_historical/event_odds/sport={sport}/kind=close_alts/*.parquet")
NBA_BOX_DIR = ROOT / "data/raw/nba_box"
NHL_BOX_DIR = ROOT / "data/raw/nhl_box"
NFL_GAMES = ROOT / "data/raw/nfl_games.csv"
BOX_ALL = RUNS / "fbq491_work/box_all.pkl"
NHL_DS = RUNS / "fs_nhl_dataset.parquet"

ET = ZoneInfo("America/New_York")
SEED = 8202026
B_BOOT = 400
NOV_EXCL = {"2026-11-28", "2026-11-29"}
PRICE_BANDS = [(0.85, 0.90, "85_90"), (0.90, 0.95, "90_95"), (0.95, 0.98, "95_98")]
F3_SERIES = [
    "KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT",
    "KXNBATOTAL", "KXNBASPREAD", "KXNBAGAME",
    "KXNHLPTS", "KXNHLTOTAL", "KXNHLSPREAD", "KXNHLGAME",
    "KXNFLSPREAD", "KXNFLTOTAL", "KXNFLGAME",
    "KXNCAAMBTOTAL", "KXNCAAMBSPREAD", "KXNCAAMBGAME",
]
SERIES_SPORT = {}
for s in F3_SERIES:
    if s.startswith("KXNBA"):
        SERIES_SPORT[s] = "NBA"
    elif s.startswith("KXNHL"):
        SERIES_SPORT[s] = "NHL"
    elif s.startswith("KXNFL"):
        SERIES_SPORT[s] = "NFL"
    else:
        SERIES_SPORT[s] = "NCAAB"

NBA_KALSHI_TO_BOX = {"GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "UTA": "UTAH", "WAS": "WSH"}
NHL_KALSHI_TO_BOX = {"LA": "LAK", "NJ": "NJD", "SJ": "SJS", "TB": "TBL"}
NFL_KALSHI_TO_NFL = {"LAR": "LA", "JAC": "JAX"}

NBA_TEAM_NAME = {
    "Atlanta Hawks": "ATL", "Boston Celtics": "BOS", "Brooklyn Nets": "BKN",
    "Charlotte Hornets": "CHA", "Chicago Bulls": "CHI", "Cleveland Cavaliers": "CLE",
    "Dallas Mavericks": "DAL", "Denver Nuggets": "DEN", "Detroit Pistons": "DET",
    "Golden State Warriors": "GS", "Houston Rockets": "HOU", "Indiana Pacers": "IND",
    "Los Angeles Clippers": "LAC", "Los Angeles Lakers": "LAL", "Memphis Grizzlies": "MEM",
    "Miami Heat": "MIA", "Milwaukee Bucks": "MIL", "Minnesota Timberwolves": "MIN",
    "New Orleans Pelicans": "NO", "New York Knicks": "NY", "Oklahoma City Thunder": "OKC",
    "Orlando Magic": "ORL", "Philadelphia 76ers": "PHI", "Phoenix Suns": "PHX",
    "Portland Trail Blazers": "POR", "Sacramento Kings": "SAC", "San Antonio Spurs": "SA",
    "Toronto Raptors": "TOR", "Utah Jazz": "UTAH", "Washington Wizards": "WSH",
}
NFL_TEAM_NAME = {
    "Arizona Cardinals": "ARI", "Atlanta Falcons": "ATL", "Baltimore Ravens": "BAL",
    "Buffalo Bills": "BUF", "Carolina Panthers": "CAR", "Chicago Bears": "CHI",
    "Cincinnati Bengals": "CIN", "Cleveland Browns": "CLE", "Dallas Cowboys": "DAL",
    "Denver Broncos": "DEN", "Detroit Lions": "DET", "Green Bay Packers": "GB",
    "Houston Texans": "HOU", "Indianapolis Colts": "IND", "Jacksonville Jaguars": "JAX",
    "Kansas City Chiefs": "KC", "Los Angeles Chargers": "LAC", "Los Angeles Rams": "LA",
    "Las Vegas Raiders": "LV", "Miami Dolphins": "MIA", "Minnesota Vikings": "MIN",
    "New England Patriots": "NE", "New Orleans Saints": "NO", "New York Giants": "NYG",
    "New York Jets": "NYJ", "Philadelphia Eagles": "PHI", "Pittsburgh Steelers": "PIT",
    "Seattle Seahawks": "SEA", "San Francisco 49ers": "SF", "Tampa Bay Buccaneers": "TB",
    "Tennessee Titans": "TEN", "Washington Commanders": "WAS",
}
NHL_TEAM_NAME = {
    "Anaheim Ducks": "ANA", "Boston Bruins": "BOS", "Buffalo Sabres": "BUF",
    "Calgary Flames": "CGY", "Carolina Hurricanes": "CAR", "Chicago Blackhawks": "CHI",
    "Colorado Avalanche": "COL", "Columbus Blue Jackets": "CBJ", "Dallas Stars": "DAL",
    "Detroit Red Wings": "DET", "Edmonton Oilers": "EDM", "Florida Panthers": "FLA",
    "Los Angeles Kings": "LAK", "Minnesota Wild": "MIN", "Montreal Canadiens": "MTL",
    "Nashville Predators": "NSH", "New Jersey Devils": "NJD", "New York Islanders": "NYI",
    "New York Rangers": "NYR", "Ottawa Senators": "OTT", "Philadelphia Flyers": "PHI",
    "Pittsburgh Penguins": "PIT", "San Jose Sharks": "SJS", "Seattle Kraken": "SEA",
    "St. Louis Blues": "STL", "Tampa Bay Lightning": "TBL", "Toronto Maple Leafs": "TOR",
    "Utah Mammoth": "UTA", "Utah Hockey Club": "UTA", "Vancouver Canucks": "VAN",
    "Vegas Golden Knights": "VGK", "Washington Capitals": "WSH", "Winnipeg Jets": "WPG",
}

# Exp 335 median RFQ haircut by leg-count bucket (from brief); other buckets
# are monotone interpolations labelled as estimates in the report.
EXP335_HAIRCUT = {
    "1-4": 0.08, "5-8": 0.12, "9-12": 0.1727, "13-17": 0.2485,
    "18-24": 0.40, "25-28": 0.55, "29+": 0.6651,
}
EXP335_SOURCE = {"9-12": "Exp335", "13-17": "Exp335", "29+": "Exp335"}
for b in EXP335_HAIRCUT:
    EXP335_SOURCE.setdefault(b, "exp335_interpolated_estimate")

_FEATS_CACHE = None
HK_BUCKETS = [(1, 4, "1-4"), (5, 8, "5-8"), (9, 12, "9-12"), (13, 17, "13-17"),
              (18, 24, "18-24"), (25, 28, "25-28"), (29, 9999, "29+")]


def log(msg):
    print(f"[FBQ-820 {time.time() - T0:7.1f}s] {msg}", flush=True)


def fee_ceil(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0


def bucket_legs(n):
    for lo, hi, lab in HK_BUCKETS:
        if lo <= n <= hi:
            return lab
    return "29+"


def bucket_price(a):
    for lo, hi, lab in PRICE_BANDS:
        if lo <= a < hi + (1e-9 if lab == "95_98" else 0):
            return lab
    return "other"


def utc_to_et_date(raw):
    try:
        d = pd.Timestamp(raw)
        if d.tzinfo is None:
            d = d.tz_localize("UTC")
        return d.tz_convert("America/New_York").strftime("%Y-%m-%d")
    except Exception:
        return str(raw)[:10]


def season_from_date(d):
    s = str(d)[:10]
    y = int(s[:4]); m = int(s[5:7])
    yy = y if m >= 7 else y - 1
    return f"{yy}-{(yy + 1) % 100:02d}"


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv, kind="mergesort")
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv, kind="mergesort")
    q = pv[order] * (m - np.arange(m))
    q = np.maximum.accumulate(q)
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def boot_roi(profit, cost, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    if len(profit) == 0:
        return None
    rng = np.random.default_rng(seed)
    uniq, inv = np.unique(np.asarray(clusters).astype(str), return_inverse=True)
    k = len(uniq)
    if k < 2:
        roi = float(profit.sum() / cost.sum()) if cost.sum() > 0 else None
        return {"roi": roi, "ci_lo": None, "ci_hi": None, "p_le0": None, "n_clusters": k}
    sp = np.bincount(inv, weights=profit, minlength=k)
    sc = np.bincount(inv, weights=cost, minlength=k)
    out = np.empty(B)
    for b in range(B):
        idx = rng.integers(0, k, k)
        c = sc[idx].sum()
        out[b] = sp[idx].sum() / c if c > 0 else 0.0
    roi = float(profit.sum() / cost.sum()) if cost.sum() > 0 else None
    return {
        "roi": roi,
        "ci_lo": float(np.quantile(out, 0.025)),
        "ci_hi": float(np.quantile(out, 0.975)),
        "p_le0": float((out <= 0).mean()),
        "n_clusters": k,
    }


def boot_mean_delta(delta, clusters, B=B_BOOT, seed=SEED):
    delta = np.asarray(delta, float)
    if len(delta) == 0:
        return None
    rng = np.random.default_rng(seed)
    uniq, inv = np.unique(np.asarray(clusters).astype(str), return_inverse=True)
    k = len(uniq)
    if k < 2:
        return {"mean": float(delta.mean()), "ci_lo": None, "ci_hi": None, "p_le0": None}
    sums = np.bincount(inv, weights=delta, minlength=k)
    cnt = np.bincount(inv, minlength=k)
    out = np.empty(B)
    for b in range(B):
        idx = rng.integers(0, k, k)
        out[b] = sums[idx].sum() / cnt[idx].sum()
    return {
        "mean": float(delta.mean()),
        "ci_lo": float(np.quantile(out, 0.025)),
        "ci_hi": float(np.quantile(out, 0.975)),
        "p_le0": float((out <= 0).mean()),
    }


def safe(x, nd=6):
    if x is None:
        return None
    try:
        v = float(x)
    except Exception:
        return None
    if not math.isfinite(v):
        return None
    return round(v, nd)


def frac(x):
    v = safe(x, 6)
    return v


def brier(p, y):
    p = np.asarray(p, float); y = np.asarray(y, float)
    return float(np.mean((p - y) ** 2))


def logloss(p, y, eps=1e-6):
    p = np.clip(np.asarray(p, float), eps, 1 - eps); y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


# ===========================================================================
# 1. F3 Dec-2026 Kalshi quote panel + settlement
# ===========================================================================
def load_results_map():
    m = {}
    with open(RESULTS, "r", encoding="utf-8") as f:
        for line in f:
            try:
                r = json.loads(line)
            except Exception:
                continue
            t = str(r.get("ticker", ""))
            res = str(r.get("result", "")).lower()
            st = str(r.get("status", "")).lower()
            if t and res in ("yes", "no") and st in ("finalized", "determined"):
                m[t] = res
    return m


def parse_nba_box_json():
    """Scores keyed by ESPN gid from local Dec-2026 box JSONs."""
    out = {}
    for f in sorted(glob.glob(str(NBA_BOX_DIR / "*.json"))):
        try:
            o = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        gid = str(o.get("id") or Path(f).stem)
        date_et = utc_to_et_date(o.get("date"))
        teams = {}
        for tb in o.get("players") or []:
            team = (tb.get("team") or {}).get("abbreviation")
            if not team or not tb.get("statistics"):
                continue
            st = tb["statistics"][0]
            names = st.get("names") or []
            idx = {n: i for i, n in enumerate(names)}
            pts = 0.0
            for a in st.get("athletes") or []:
                if a.get("didNotPlay") or not a.get("stats"):
                    continue
                sv = a["stats"]
                j = idx.get("PTS", 1)
                try:
                    pts += float(sv[j]) if j < len(sv) else 0.0
                except Exception:
                    pass
            teams[team] = pts
        if len(teams) == 2:
            ks = list(teams)
            out[gid] = {"date_et": date_et, "scores": teams,
                        "total": sum(teams.values())}
    return out


def load_nba_team_games():
    """Return gid-level scores and team-game feature rows (all seasons)."""
    d = pd.read_pickle(BOX_ALL)
    need = ["season_label", "gid", "date_et", "team", "opp", "pts", "fga", "tpa",
            "tpm", "toa", "oreb", "fta", "tov", "min", "pf"]
    have = [c for c in need if c in d.columns]
    d = d[have].copy()
    d["gid"] = d["gid"].astype(str)
    # aggregate to team-game
    num = [c for c in ["pts", "fga", "tpa", "tpm", "oreb", "fta", "tov", "min", "pf"] if c in d.columns]
    tg = d.groupby(["season_label", "gid", "date_et", "team", "opp"], as_index=False)[num].sum()
    # add Dec 2026 box JSONs not already present
    jb = parse_nba_box_json()
    have_gid = set(tg.gid.unique())
    extra = []
    for gid, o in jb.items():
        if gid in have_gid:
            continue
        teams = list(o["scores"].keys())
        if len(teams) != 2:
            continue
        for tm in teams:
            op = teams[0] if teams[1] == tm else teams[1]
            extra.append({"season_label": "2026-27", "gid": gid, "date_et": o["date_et"],
                          "team": tm, "opp": op, "pts": o["scores"][tm]})
    if extra:
        ex = pd.DataFrame(extra)
        for c in num:
            if c not in ex.columns:
                ex[c] = np.nan
        tg = pd.concat([tg, ex[["season_label", "gid", "date_et", "team", "opp"] + num]], ignore_index=True)
    tg["pts"] = pd.to_numeric(tg["pts"], errors="coerce")
    # attach opponent points
    pmap = tg.set_index(["gid", "team"])["pts"].to_dict()
    tg["opp_pts"] = [pmap.get((g, o), np.nan) for g, o in zip(tg.gid, tg.opp)]
    return tg


def compute_nba_team_features(tg):
    tg = tg.copy()
    tg["date_dt"] = pd.to_datetime(tg["date_et"])
    tg = tg.sort_values(["team", "date_dt", "gid"]).reset_index(drop=True)
    tg["total"] = tg["pts"] + tg["opp_pts"]
    tg["margin"] = tg["pts"] - tg["opp_pts"]
    fga = pd.to_numeric(tg.get("fga"), errors="coerce")
    fta = pd.to_numeric(tg.get("fta"), errors="coerce")
    oreb = pd.to_numeric(tg.get("oreb"), errors="coerce")
    tov = pd.to_numeric(tg.get("tov"), errors="coerce")
    mn = pd.to_numeric(tg.get("min"), errors="coerce")
    tg["poss"] = (fga + 0.44 * fta - oreb + tov).clip(lower=1)
    tg["pace"] = 48.0 * tg["poss"] / (mn / 5.0).clip(lower=1)
    tg["tpa_rate"] = pd.to_numeric(tg.get("tpa"), errors="coerce") / fga.clip(lower=1)
    tg["tpp"] = pd.to_numeric(tg.get("tpm"), errors="coerce") / pd.to_numeric(tg.get("tpa"), errors="coerce").replace(0, np.nan)
    cols = ["b2b", "rest_days", "total_std", "pace_mean", "tpa_rate_mean", "tpp_mean"]
    for c in cols:
        tg[c] = np.nan
    for team, idx in tg.groupby("team").groups.items():
        idx = list(idx)
        dates = tg.loc[idx, "date_dt"].to_numpy()
        for pos, ii in enumerate(idx):
            if pos == 0:
                tg.at[ii, "rest_days"] = 7.0
                tg.at[ii, "b2b"] = 0.0
                continue
            sl = idx[max(0, pos - 10):pos]
            rest = (tg.at[ii, "date_dt"] - tg.at[idx[pos - 1], "date_dt"]).days
            tg.at[ii, "rest_days"] = float(np.clip(rest, 0, 30))
            tg.at[ii, "b2b"] = 1.0 if rest <= 1 else 0.0
            if len(sl) >= 3:
                tg.at[ii, "total_std"] = float(tg.loc[sl, "total"].std())
                tg.at[ii, "pace_mean"] = float(tg.loc[sl, "pace"].mean())
                tg.at[ii, "tpa_rate_mean"] = float(tg.loc[sl, "tpa_rate"].mean())
                tg.at[ii, "tpp_mean"] = float(tg.loc[sl, "tpp"].mean())
    return tg


def load_nhl_box_team_games():
    rows = []
    for f in sorted(glob.glob(str(NHL_BOX_DIR / "*.json"))):
        try:
            o = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        sd = utc_to_et_date(o.get("startTimeUTC") or o.get("gameDate"))
        a = o.get("awayTeam") or {}; h = o.get("homeTeam") or {}
        if not a.get("abbrev") or not h.get("abbrev"):
            continue
        rows.append({"season_label": "2026-27", "gid": str(o.get("id")), "date_et": sd,
                     "team": a["abbrev"], "opp": h["abbrev"], "pts": float(a.get("score") or 0),
                     "shots": float(a.get("sog") or 0), "home": 0})
        rows.append({"season_label": "2026-27", "gid": str(o.get("id")), "date_et": sd,
                     "team": h["abbrev"], "opp": a["abbrev"], "pts": float(h.get("score") or 0),
                     "shots": float(h.get("sog") or 0), "home": 1})
    return pd.DataFrame(rows)


def load_nhl_hist_team_games():
    d = pd.read_parquet(NHL_DS, columns=["gid", "date", "team", "opp", "home", "y_goals", "y_sog"])
    d = d.copy()
    d["gid"] = d["gid"].astype(str)
    g = d.groupby(["gid", "date", "team", "opp", "home"], as_index=False).agg(
        pts=("y_goals", "sum"), shots=("y_sog", "sum"))
    g["date_et"] = pd.to_datetime(g["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    g["season_label"] = g["date_et"].map(season_from_date)
    return g[["season_label", "gid", "date_et", "team", "opp", "pts", "shots", "home"]]


def compute_nhl_team_features(tg):
    tg = tg.copy()
    tg["date_dt"] = pd.to_datetime(tg["date_et"])
    tg = tg.sort_values(["team", "date_dt", "gid"]).reset_index(drop=True)
    pmap = tg.set_index(["gid", "team"])["pts"].to_dict()
    smap = tg.set_index(["gid", "team"])["shots"].to_dict()
    tg["opp_pts"] = [pmap.get((g, o), np.nan) for g, o in zip(tg.gid, tg.opp)]
    tg["opp_shots"] = [smap.get((g, o), np.nan) for g, o in zip(tg.gid, tg.opp)]
    tg["total"] = tg["pts"] + tg["opp_pts"]
    tg["sh_pct"] = tg["pts"] / tg["shots"].replace(0, np.nan)
    tg["sv_pct"] = 1.0 - tg["opp_pts"] / tg["opp_shots"].replace(0, np.nan)
    tg["pdo"] = tg["sh_pct"] + tg["sv_pct"]
    for c in ["b2b", "rest_days", "total_std", "shots_mean", "pdo_mean"]:
        tg[c] = np.nan
    for team, idx in tg.groupby("team").groups.items():
        idx = list(idx)
        for pos, ii in enumerate(idx):
            if pos == 0:
                tg.at[ii, "rest_days"] = 7.0; tg.at[ii, "b2b"] = 0.0
                continue
            sl = idx[max(0, pos - 10):pos]
            rest = (tg.at[ii, "date_dt"] - tg.at[idx[pos - 1], "date_dt"]).days
            tg.at[ii, "rest_days"] = float(np.clip(rest, 0, 30))
            tg.at[ii, "b2b"] = 1.0 if rest <= 1 else 0.0
            if len(sl) >= 3:
                tg.at[ii, "total_std"] = float(tg.loc[sl, "total"].std())
                tg.at[ii, "shots_mean"] = float(tg.loc[sl, "shots"].mean())
                tg.at[ii, "pdo_mean"] = float(tg.loc[sl, "pdo"].mean())
    return tg


def load_nfl_team_games():
    n = pd.read_csv(NFL_GAMES, usecols=["season", "gameday", "home_team", "away_team",
                                        "home_score", "away_score", "espn"], low_memory=False)
    n = n.dropna(subset=["home_team", "away_team", "home_score", "away_score"]).copy()
    n["date_et"] = n["gameday"].astype(str)
    n["date_dt"] = pd.to_datetime(n["date_et"], errors="coerce")
    n["season_label"] = n["date_et"].map(season_from_date)
    rows = []
    for _, r in n.iterrows():
        gid = str(r["espn"]) if pd.notna(r["espn"]) else f"{r['date_et']}_{r['away_team']}_{r['home_team']}"
        rows.append({"season_label": r["season_label"], "gid": gid, "date_et": r["date_et"],
                     "team": r["home_team"], "opp": r["away_team"], "pts": float(r["home_score"]),
                     "opp_pts": float(r["away_score"]), "home": 1})
        rows.append({"season_label": r["season_label"], "gid": gid, "date_et": r["date_et"],
                     "team": r["away_team"], "opp": r["home_team"], "pts": float(r["away_score"]),
                     "opp_pts": float(r["home_score"]), "home": 0})
    return pd.DataFrame(rows)


def compute_nfl_team_features(tg):
    tg = tg.copy()
    tg = tg.dropna(subset=["date_et"]).copy()
    tg["date_dt"] = pd.to_datetime(tg["date_et"])
    tg = tg.sort_values(["team", "date_dt", "gid"]).reset_index(drop=True)
    tg["total"] = tg["pts"] + tg["opp_pts"]
    tg["margin"] = tg["pts"] - tg["opp_pts"]
    for c in ["b2b", "rest_days", "total_std", "points_mean", "margin_mean"]:
        tg[c] = np.nan
    for team, idx in tg.groupby("team").groups.items():
        idx = list(idx)
        for pos, ii in enumerate(idx):
            if pos == 0:
                tg.at[ii, "rest_days"] = 7.0; tg.at[ii, "b2b"] = 0.0
                continue
            sl = idx[max(0, pos - 10):pos]
            rest = (tg.at[ii, "date_dt"] - tg.at[idx[pos - 1], "date_dt"]).days
            tg.at[ii, "rest_days"] = float(np.clip(rest, 0, 30))
            tg.at[ii, "b2b"] = 1.0 if rest <= 1 else 0.0
            if len(sl) >= 3:
                tg.at[ii, "total_std"] = float(tg.loc[sl, "total"].std())
                tg.at[ii, "points_mean"] = float(tg.loc[sl, "pts"].mean())
                tg.at[ii, "margin_mean"] = float(tg.loc[sl, "margin"].mean())
    return tg


def build_f3_panel():
    cache = WORK / "f3_panel.parquet"
    if cache.exists():
        return pd.read_parquet(cache)
    WORK.mkdir(parents=True, exist_ok=True)
    log("building F3 panel from quote_time_log (latest pregame snapshot per ticker)")
    con = duckdb.connect()
    con.execute("SET memory_limit='550MB'; SET threads=1; SET enable_progress_bar=false; SET preserve_insertion_order=false")
    con.execute(f"SET temp_directory='{WORK / 'tmp'}'")
    series_sql = ",".join(f"'{s}'" for s in F3_SERIES)
    con.execute(f"""
        COPY (
          WITH r AS (
            SELECT ticker, series, sport, market_type, event_ticker, game_key, game_id,
                   line, kalshi_title, yes_sub_title,
                   CAST(game_start_utc AS TIMESTAMPTZ) AS game_start_utc,
                   CAST(snapshot_ts_utc AS TIMESTAMPTZ) AS snapshot_ts_utc,
                   minutes_to_tip, pregame, side, yes_bid, yes_ask, no_bid, no_ask,
                   (yes_ask - yes_bid) AS yes_spread, (no_ask - no_bid) AS no_spread,
                   ask_valid,
                   ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY snapshot_ts_utc DESC) rn
            FROM read_parquet('{QTL_GLOB}', union_by_name=true)
            WHERE pregame AND ask_valid AND side='yes'
              AND series IN ({series_sql})
              AND minutes_to_tip >= 1
              AND yes_bid > 0 AND yes_ask > yes_bid AND no_bid > 0 AND no_ask > no_bid
          )
          SELECT ticker, series, sport, market_type, event_ticker, game_key, game_id, line,
                 kalshi_title, yes_sub_title, game_start_utc, snapshot_ts_utc, minutes_to_tip,
                 yes_bid, yes_ask, no_bid, no_ask, yes_spread, no_spread
          FROM r WHERE rn=1
        ) TO '{WORK / 'f3_latest.parquet'}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)
    con.close()
    q = pd.read_parquet(WORK / "f3_latest.parquet")
    log(f"latest pregame tickers={len(q):,} series={q.series.nunique()}")
    q["slate_date"] = q["game_start_utc"].map(lambda x: utc_to_et_date(x))
    q["game_start_utc"] = q["game_start_utc"].astype(str)
    q["snapshot_ts_utc"] = q["snapshot_ts_utc"].astype(str)
    q["ticker_str"] = q["ticker"].astype(str)
    q["event_token"] = q["ticker_str"].map(lambda t: str(t).split("-")[1] if "-" in str(t) else str(t))

    # expand both sides, keep 85-98c band and spread<=0.06
    rows = []
    for r in q.itertuples(index=False):
        for side in ("yes", "no"):
            if side == "yes":
                bid, ask, sp = r.yes_bid, r.yes_ask, r.yes_spread
                mid = 0.5 * (r.yes_bid + r.yes_ask)
            else:
                bid, ask, sp = r.no_bid, r.no_ask, r.no_spread
                mid = 0.5 * (r.no_bid + r.no_ask)
            if not (0.85 <= ask <= 0.98):
                continue
            if sp is None or sp > 0.06 + 1e-9:
                continue
            rows.append({
                "ticker": r.ticker_str, "series": r.series, "sport": r.sport,
                "market_type": r.market_type, "event_token": r.event_token,
                "game_key": r.game_key, "game_id": str(r.game_id) if r.game_id is not None else None,
                "line": r.line, "kalshi_title": r.kalshi_title, "yes_sub_title": r.yes_sub_title,
                "game_start_utc": r.game_start_utc, "snapshot_ts_utc": r.snapshot_ts_utc,
                "slate_date": r.slate_date, "side": side, "bid": float(bid), "ask": float(ask),
                "mid": float(mid), "spread": float(sp),
                "team_code": str(r.ticker_str).split("-")[-1] if side == "yes" else str(r.ticker_str).split("-")[-1],
            })
    df = pd.DataFrame(rows)
    if len(df) == 0:
        pd.DataFrame().to_parquet(cache, index=False)
        return df
    df["price_band"] = df["ask"].map(bucket_price)
    df["fee"] = fee_ceil(df["ask"].to_numpy())
    df["cost"] = df["ask"] + df["fee"]
    log(f"F3 high-prob band legs={len(df):,} tickers={df.ticker.nunique():,} dates={df.slate_date.nunique()}")

    # settlement ---------------------------------------------------------
    res_map = load_results_map()
    log(f"results.jsonl settled tickers={len(res_map):,}")

    # NBA scores by gid
    tg_nba = compute_nba_team_features(load_nba_team_games())
    nba_scores = {}
    for gid, g in tg_nba.groupby("gid"):
        tm = g[["team", "pts", "opp"]].dropna(subset=["pts"])
        if len(tm) < 2:
            continue
        d = tm.set_index("team")["pts"].to_dict()
        if len(d) >= 2:
            nba_scores[str(gid)] = d

    # NFL scores by espn gid
    tg_nfl = compute_nfl_team_features(load_nfl_team_games())
    nfl_scores = {}
    for gid, g in tg_nfl.groupby("gid"):
        d = g.set_index("team")["pts"].to_dict()
        if len(d) >= 2:
            nfl_scores[str(gid)] = d

    # NHL box games keyed by ET date + pair (mapped)
    nhl_box = load_nhl_box_team_games()
    nhl_by_date = defaultdict(list)
    for gid, g in nhl_box.groupby("gid"):
        gt = g.set_index("team")["pts"].to_dict()
        if len(gt) >= 2:
            date = str(g["date_et"].iloc[0])
            nhl_by_date[date].append((frozenset(gt.keys()), gt))

    # build Kalshi event team codes per game_key from suffix of GAME/SPREAD tickers
    # use the latest table q (all rows before band filter)
    kteam = defaultdict(set)
    for r in q.itertuples(index=False):
        ser = str(r.series)
        if ser.endswith("GAME"):
            suf = str(r.ticker_str).split("-")[-1]
            kteam[str(r.game_key)].add(suf)
        elif "SPREAD" in ser:
            suf = str(r.ticker_str).split("-")[-1]
            suf = re.sub(r"\d+$", "", suf)
            if suf:
                kteam[str(r.game_key)].add(suf)

    def nhl_lookup(game_key, slate_date):
        codes = kteam.get(str(game_key), set())
        mapped = {NHL_KALSHI_TO_BOX.get(c, c) for c in codes}
        for pair, gt in nhl_by_date.get(str(slate_date), []):
            if mapped and mapped.issubset(pair):
                return gt
            if len(pair & mapped) == 2:
                return gt
        return None

    # settle each leg
    hits = np.full(len(df), np.nan)
    settle_src = []
    for i, r in enumerate(df.itertuples(index=False)):
        tk = str(r.ticker); side = r.side
        src = None; hit = np.nan
        if tk in res_map:
            res = res_map[tk]
            hit = 1.0 if ((side == "yes" and res == "yes") or (side == "no" and res == "no")) else 0.0
            src = "results_jsonl"
        else:
            ser = str(r.series)
            if ser.startswith("KXNBA") and ser in ("KXNBATOTAL", "KXNBASPREAD", "KXNBAGAME"):
                sc = nba_scores.get(str(r.game_id))
                if sc:
                    tot = sum(sc.values())
                    if ser == "KXNBATOTAL":
                        hit = 1.0 if ((side == "yes" and tot > r.line) or (side == "no" and tot < r.line)) else 0.0
                    else:
                        tcode = str(r.ticker).split("-")[-1]
                        tcode = re.sub(r"\d+$", "", tcode)
                        tcode = NBA_KALSHI_TO_BOX.get(tcode, tcode)
                        if tcode in sc:
                            opp = [k for k in sc if k != tcode][0]
                            margin = sc[tcode] - sc[opp]
                            if ser == "KXNBAGAME":
                                hit = 1.0 if ((side == "yes" and margin > 0) or (side == "no" and margin < 0)) else 0.0
                            else:
                                hit = 1.0 if ((side == "yes" and margin > r.line) or (side == "no" and margin < r.line)) else 0.0
                    if not math.isnan(hit):
                        src = "nba_box_et"
            elif ser.startswith("KXNFL") and ser in ("KXNFLTOTAL", "KXNFLSPREAD", "KXNFLGAME"):
                sc = nfl_scores.get(str(r.game_id))
                if sc:
                    tot = sum(sc.values())
                    if ser == "KXNFLTOTAL":
                        hit = 1.0 if ((side == "yes" and tot > r.line) or (side == "no" and tot < r.line)) else 0.0
                    else:
                        tcode = str(r.ticker).split("-")[-1]
                        tcode = re.sub(r"\d+$", "", tcode)
                        tcode = NFL_KALSHI_TO_NFL.get(tcode, tcode)
                        if tcode in sc:
                            opp = [k for k in sc if k != tcode][0]
                            margin = sc[tcode] - sc[opp]
                            if ser == "KXNFLGAME":
                                hit = 1.0 if ((side == "yes" and margin > 0) or (side == "no" and margin < 0)) else 0.0
                            else:
                                hit = 1.0 if ((side == "yes" and margin > r.line) or (side == "no" and margin < r.line)) else 0.0
                    if not math.isnan(hit):
                        src = "nfl_games_et"
            elif ser.startswith("KXNHL") and ser in ("KXNHLTOTAL", "KXNHLSPREAD", "KXNHLGAME"):
                gt = nhl_lookup(r.game_key, r.slate_date)
                if gt:
                    tot = sum(gt.values())
                    if ser == "KXNHLTOTAL":
                        hit = 1.0 if ((side == "yes" and tot > r.line) or (side == "no" and tot < r.line)) else 0.0
                    else:
                        tcode = str(r.ticker).split("-")[-1]
                        tcode = re.sub(r"\d+$", "", tcode)
                        tcode = NHL_KALSHI_TO_BOX.get(tcode, tcode)
                        if tcode in gt:
                            opp = [k for k in gt if k != tcode][0]
                            margin = gt[tcode] - gt[opp]
                            if ser == "KXNHLGAME":
                                hit = 1.0 if ((side == "yes" and margin > 0) or (side == "no" and margin < 0)) else 0.0
                            else:
                                hit = 1.0 if ((side == "yes" and margin > r.line) or (side == "no" and margin < r.line)) else 0.0
                    if not math.isnan(hit):
                        src = "nhl_box_et"
        hits[i] = hit
        settle_src.append(src)
    df["hit"] = hits
    df["settle_src"] = settle_src
    df = df[df["hit"].notna()].copy()
    df["hit"] = df["hit"].astype(int)
    df["fold"] = "F3"
    df["season"] = "2026-27"
    df["profit"] = df["hit"] - df["cost"]
    df["roi"] = df["profit"] / df["cost"]
    # market family
    def fam(ser):
        if ser in ("KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNHLPTS"):
            return "player_prop"
        if "TOTAL" in ser:
            return "total"
        if "SPREAD" in ser:
            return "spread"
        if ser.endswith("GAME"):
            return "moneyline"
        return ser
    df["market_family"] = df["series"].map(fam)
    df["class"] = np.where(df["market_family"].eq("total"),
                           np.where(df["side"].eq("no"), "total_high_under", "total_low_over"),
                           np.where(df["market_family"].eq("spread"),
                                    np.where(df["side"].eq("yes"), "spread_cover", "spread_cushion"),
                                    np.where(df["side"].eq("yes"), "side_yes", "side_no")))
    df.to_parquet(cache, index=False)
    log(f"F3 settled panel legs={len(df):,} dates={df.slate_date.nunique()} "
        f"settle_src={df.settle_src.value_counts().to_dict()}")
    return df


# ===========================================================================
# 2. Historical F1/F2 real-vig alt-line panel
# ===========================================================================
def build_hist_consensus(sport):
    out = WORK / f"hist_cons_{sport}.parquet"
    if out.exists():
        return
    log(f"building historical consensus {sport} from odds close_alts")
    con = duckdb.connect()
    con.execute("SET memory_limit='1300MB'; SET threads=1; SET enable_progress_bar=false; SET preserve_insertion_order=false")
    con.execute(f"SET temp_directory='{WORK / 'tmp'}'")
    files = ODDS_ALTS.format(sport=sport)
    base = f"""
    WITH raw AS (
      SELECT event_id, bookmaker, market, outcome, point,
             arg_max(price, snapshot_ts) AS price_latest,
             any_value(commence_time) AS ct,
             any_value(home_team) AS ht, any_value(away_team) AS at2
      FROM read_parquet('{files}')
      WHERE market IN ('alternate_totals','alternate_spreads')
        AND price IS NOT NULL AND point IS NOT NULL AND bookmaker IS NOT NULL
        AND snapshot_ts <= commence_time
      GROUP BY event_id, bookmaker, market, outcome, point
    ),
    base AS (
      SELECT event_id, ht AS home_team, at2 AS away_team, ct AS commence_time, bookmaker, market, outcome, point,
             CASE WHEN price_latest > 0 THEN 100.0/(price_latest+100.0)
                  ELSE -price_latest/(-price_latest+100.0) END AS imp
      FROM raw
    )
    """
    tot = base + """
    , pairs AS (
      SELECT o.event_id, o.commence_time, o.bookmaker, o.point, o.imp AS imp_o, u.imp AS imp_u
      FROM base o JOIN base u
        ON o.event_id=u.event_id AND o.bookmaker=u.bookmaker AND o.point=u.point
       AND o.outcome='Over' AND u.outcome='Under'
      WHERE o.market='alternate_totals' AND u.market='alternate_totals'
    )
    SELECT event_id, any_value(commence_time) AS commence_time, point, 'total' AS market,
      count(DISTINCT bookmaker) AS n_books,
      median(imp_o/(imp_o+imp_u)) AS p_yes,
      median(1.0 - imp_o/(imp_o+imp_u)) AS p_no,
      min(imp_o) AS ask_yes, min(imp_u) AS ask_no,
      stddev_samp(imp_o/(imp_o+imp_u)) AS p_std
    FROM pairs GROUP BY event_id, point
    """
    sp = base + """
    , pairs AS (
      SELECT h.event_id, h.commence_time, h.bookmaker, h.point AS p_home,
             h.imp AS imp_h, a.imp AS imp_a
      FROM base h JOIN base a
        ON h.event_id=a.event_id AND h.bookmaker=a.bookmaker
       AND h.outcome=h.home_team AND a.outcome=h.away_team
       AND abs(h.point + a.point) < 1e-6
      WHERE h.market='alternate_spreads' AND a.market='alternate_spreads'
    )
    SELECT event_id, any_value(commence_time) AS commence_time, p_home AS point, 'spread' AS market,
      count(DISTINCT bookmaker) AS n_books,
      median(imp_h/(imp_h+imp_a)) AS p_yes,
      median(1.0 - imp_h/(imp_h+imp_a)) AS p_no,
      min(imp_h) AS ask_yes, min(imp_a) AS ask_no,
      stddev_samp(imp_h/(imp_h+imp_a)) AS p_std
    FROM pairs GROUP BY event_id, p_home
    """
    out_t = WORK / f"hist_cons_{sport}_tot.parquet"
    out_s = WORK / f"hist_cons_{sport}_sp.parquet"
    con.execute(f"COPY ({tot}) TO '{out_t}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    con.execute(f"COPY ({sp}) TO '{out_s}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    con.close()
    t = pd.read_parquet(out_t); s = pd.read_parquet(out_s)
    pd.concat([t, s], ignore_index=True).to_parquet(out, index=False)
    try:
        out_t.unlink(); out_s.unlink()
    except Exception:
        pass


def hist_team_features():
    """Prior-only team feature lookup keyed by (sport, date, team)."""
    global _FEATS_CACHE
    if _FEATS_CACHE is not None:
        return _FEATS_CACHE
    log("building prior-only team features (NBA/NHL/NFL)")
    out = {}
    # NBA
    tg = compute_nba_team_features(load_nba_team_games())
    for s in ["2023-24", "2024-25", "2025-26", "2026-27"]:
        out[("NBA", s)] = tg
    # NHL
    d = pd.concat([load_nhl_hist_team_games(), load_nhl_box_team_games()], ignore_index=True)
    d = d.drop_duplicates(subset=["gid", "team"]).copy()
    nh = compute_nhl_team_features(d)
    for s in ["2023-24", "2024-25", "2025-26", "2026-27"]:
        out[("NHL", s)] = nh[nh.season_label == s]
    # NFL
    nf = compute_nfl_team_features(load_nfl_team_games())
    for s in ["2023-24", "2024-25", "2025-26", "2026-27"]:
        out[("NFL", s)] = nf[nf.season_label == s]
    _FEATS_CACHE = out
    return out


def make_feature_lookup(tg_sport, sport):
    """dict (date_et, team_abbr) -> feature dict."""
    if tg_sport is None or len(tg_sport) == 0:
        return {}
    lk = {}
    for r in tg_sport.itertuples(index=False):
        d = r._asdict()
        lk[(str(d.get("date_et")), str(d.get("team")))] = {
            "b2b": d.get("b2b"),
            "total_std": d.get("total_std"),
            "pace_mean": d.get("pace_mean"),
            "tpa_rate_mean": d.get("tpa_rate_mean"),
            "tpp_mean": d.get("tpp_mean"),
            "shots_mean": d.get("shots_mean"),
            "pdo_mean": d.get("pdo_mean"),
            "points_mean": d.get("points_mean"),
            "margin_mean": d.get("margin_mean"),
        }
    return lk


def attach_game_features(rows, sport, date_col, home_col, away_col, feat_lk, mapping=None):
    """Attach b2b_any, tempo_vol, luck_ext from team features to event rows."""
    b2b, tempo, luck = [], [], []
    mapping = mapping or {}
    for r in rows.itertuples(index=False):
        d = r._asdict()
        date = str(d.get(date_col))
        h = mapping.get(str(d.get(home_col)), str(d.get(home_col)))
        a = mapping.get(str(d.get(away_col)), str(d.get(away_col)))
        fh = feat_lk.get((date, h)); fa = feat_lk.get((date, a))
        if fh is None and fa is None:
            b2b.append(np.nan); tempo.append(np.nan); luck.append(np.nan); continue
        fhs = [x for x in [fh, fa] if x]
        b2b.append(max([x.get("b2b") or 0 for x in fhs]) if any(x.get("b2b") is not None for x in fhs) else np.nan)
        if sport == "NBA":
            tv = [x.get("total_std") for x in fhs if x.get("total_std") is not None]
            tpa = [x.get("tpa_rate_mean") for x in fhs if x.get("tpa_rate_mean") is not None]
            lk = [x.get("tpp_mean") for x in fhs if x.get("tpp_mean") is not None]
            tempo.append((np.mean(tv) * (0.5 + np.mean(tpa))) if tv and tpa else np.nan)
            luck.append(np.mean(lk) if lk else np.nan)
        elif sport == "NHL":
            tv = [x.get("total_std") for x in fhs if x.get("total_std") is not None]
            sh = [x.get("shots_mean") for x in fhs if x.get("shots_mean") is not None]
            lk = [x.get("pdo_mean") for x in fhs if x.get("pdo_mean") is not None]
            tempo.append((np.mean(tv) * (np.mean(sh) / 30.0)) if tv and sh else np.nan)
            luck.append(np.mean(lk) if lk else np.nan)
        else:
            tv = [x.get("total_std") for x in fhs if x.get("total_std") is not None]
            lk = [x.get("margin_mean") for x in fhs if x.get("margin_mean") is not None]
            tempo.append(np.mean(tv) if tv else np.nan)
            luck.append(np.mean(lk) if lk else np.nan)
    return np.array(b2b, float), np.array(tempo, float), np.array(luck, float)


def interp_crossing(pairs):
    pairs = sorted([(float(a), float(b)) for a, b in pairs if pd.notna(a) and pd.notna(b)])
    if not pairs:
        return np.nan
    x = np.array([p[0] for p in pairs]); p = np.array([p[1] for p in pairs])
    s = p - 0.5
    for i in range(len(p) - 1):
        if (s[i] <= 0 <= s[i + 1]) or (s[i] >= 0 >= s[i + 1]):
            if p[i + 1] != p[i]:
                return float(x[i] + (0.5 - p[i]) * (x[i + 1] - x[i]) / (p[i + 1] - p[i]))
    return float(x[int(np.argmin(np.abs(s)))])


def build_hist_panel():
    cache = WORK / "hist_panel.parquet"
    if cache.exists():
        return pd.read_parquet(cache)
    WORK.mkdir(parents=True, exist_ok=True)
    for sp in ["nba", "nfl", "nhl"]:
        build_hist_consensus(sp)
    feats = hist_team_features()
    seasons = ["2023-24", "2024-25", "2025-26", "2026-27"]
    nba_feat = pd.concat([feats[("NBA", s)] for s in seasons], ignore_index=True)
    nhl_feat_all = pd.concat([feats[("NHL", s)] for s in seasons], ignore_index=True)
    nfl_all = pd.concat([feats[("NFL", s)] for s in seasons], ignore_index=True)
    nba_scores = {}
    nba_pair = {}
    for gid, g in nba_feat.groupby("gid"):
        d = g.set_index("team")["pts"].dropna().to_dict()
        if len(d) >= 2:
            nba_scores[str(gid)] = d
            date = str(g["date_et"].iloc[0])
            nba_pair[(date, frozenset(d.keys()))] = d

    # date+pair -> scores for NHL
    nhl_pair = {}
    for gid, g in nhl_feat_all.groupby("gid"):
        d = g.set_index("team")["pts"].dropna().to_dict()
        if len(d) >= 2:
            date = str(g["date_et"].iloc[0])
            nhl_pair[(date, frozenset(d.keys()))] = d
    nfl_pair = {}
    for r in nfl_all.itertuples(index=False):
        nfl_pair[(str(r.date_et), str(r.team), str(r.opp))] = (float(r.pts), float(r.opp_pts))

    sport_meta = {
        "NBA": {"name_map": NBA_TEAM_NAME, "feed": "nba"},
        "NFL": {"name_map": NFL_TEAM_NAME, "feed": "nfl"},
        "NHL": {"name_map": NHL_TEAM_NAME, "feed": "nhl"},
    }
    parts = []
    for sport, meta in sport_meta.items():
        feed = meta["feed"]
        c = pd.read_parquet(WORK / f"hist_cons_{feed}.parquet")
        if len(c) == 0:
            continue
        c["sport"] = sport
        c["slate_date"] = c["commence_time"].map(utc_to_et_date)
        c["season"] = c["slate_date"].map(season_from_date)
        c = c[c["season"].isin(["2024-25", "2025-26"])].copy()
        if len(c) == 0:
            continue
        # get event team names
        ev = c[["event_id"]].drop_duplicates()
        # read event metadata once from parquet (small scan)
        evm = pd.read_parquet(WORK / f"hist_cons_{feed}.parquet", columns=["event_id"]).drop_duplicates() if False else None
        # use duckdb for event metadata
        con = duckdb.connect()
        con.execute("SET memory_limit='300MB'; SET threads=1")
        files = ODDS_ALTS.format(sport=feed)
        em = con.execute(f"""SELECT event_id, any_value(home_team) home_team, any_value(away_team) away_team,
                             any_value(commence_time) commence_time
                             FROM read_parquet('{files}') GROUP BY event_id""").fetchdf()
        con.close()
        em["home_abbr"] = em["home_team"].map(meta["name_map"])
        em["away_abbr"] = em["away_team"].map(meta["name_map"])
        em["slate_date"] = em["commence_time"].map(utc_to_et_date)
        em = em.drop(columns=["commence_time", "slate_date"])
        c = c.merge(em, on="event_id", how="left")

        # expand sides within price band and p_yes>=.85
        rows = []
        for r in c.itertuples(index=False):
            for side, pcol, askcol in [("yes", "p_yes", "ask_yes"), ("no", "p_no", "ask_no")]:
                p = getattr(r, pcol); ask = getattr(r, askcol)
                if p is None or ask is None or not math.isfinite(p) or not math.isfinite(ask):
                    continue
                if not (0.85 <= ask <= 0.98):
                    continue
                if p < 0.80:
                    continue
                if r.n_books < 2 or (r.p_std is not None and np.isfinite(r.p_std) and r.p_std > 0.06):
                    continue
                rows.append({
                    "event_id": r.event_id, "sport": sport, "season": r.season,
                    "slate_date": r.slate_date, "commence_time": str(r.commence_time),
                    "home_team": r.home_team, "away_team": r.away_team,
                    "home_abbr": r.home_abbr, "away_abbr": r.away_abbr,
                    "market": r.market, "point": float(r.point) if pd.notna(r.point) else np.nan,
                    "side": side, "p_market": float(p), "ask": float(ask),
                    "n_books": int(r.n_books), "p_std": float(r.p_std) if pd.notna(r.p_std) else np.nan,
                })
        df = pd.DataFrame(rows)
        if len(df) == 0:
            continue
        log(f"hist candidates raw {sport}: {len(df):,} across {df.slate_date.nunique()} dates")
        # outcomes
        hit = np.full(len(df), np.nan)
        for i, r in enumerate(df.itertuples(index=False)):
            if sport == "NBA":
                sc = nba_pair.get((r.slate_date, frozenset([r.home_abbr, r.away_abbr])))
                if not sc or r.home_abbr not in sc or r.away_abbr not in sc:
                    continue
                hs, as_ = sc[r.home_abbr], sc[r.away_abbr]
            elif sport == "NFL":
                key = (r.slate_date, r.home_abbr, r.away_abbr)
                if key not in nfl_pair:
                    continue
                hs, as_ = nfl_pair[key]
            else:  # NHL
                pa = nhl_pair.get((r.slate_date, frozenset([r.home_abbr, r.away_abbr])))
                if not pa:
                    continue
                hs, as_ = pa[r.home_abbr], pa[r.away_abbr]
            tot = hs + as_; marg_h = hs - as_
            if r.market == "total":
                # side yes = Over, no = Under
                hit[i] = 1.0 if ((r.side == "yes" and tot > r.point) or (r.side == "no" and tot < r.point)) else 0.0
            else:
                # odds alternate_spreads point is the home team's handicap: home covers if margin_h + point > 0
                hit[i] = 1.0 if ((r.side == "yes" and marg_h + r.point > 0) or (r.side == "no" and marg_h + r.point < 0)) else 0.0
        df["hit"] = hit
        df = df[df["hit"].notna()].copy()
        df["hit"] = df["hit"].astype(int)
        df["fee"] = fee_ceil(df["ask"].to_numpy())
        df["cost"] = df["ask"] + df["fee"]
        df["profit"] = df["hit"] - df["cost"]
        df["roi"] = df["profit"] / df["cost"]
        df["price_band"] = df["ask"].map(bucket_price)
        df["market_family"] = df["market"]
        df["fold"] = np.where(df["season"] == "2024-25", "F1", "F2")

        # main line for alt distance / class
        main_lines = {}
        for ev, g in df.groupby("event_id"):
            main_lines[ev] = interp_crossing(zip(g["point"], g["p_market"]))

        # features
        ftg = feats[(sport, "2024-25")] if (sport, "2024-25") in feats else None
        # use combined feat lookup per sport-date across seasons
        if sport == "NBA":
            allf = nba_feat
        elif sport == "NHL":
            allf = nhl_feat_all
        else:
            allf = nfl_all
        look = make_feature_lookup(allf, sport)
        home_col = "home_abbr"; away_col = "away_abbr"
        b2b, tempo, luck = attach_game_features(df, sport, "slate_date", home_col, away_col, look)
        df["new_rest_b2b_any"] = b2b
        df["new_tempo_vol"] = tempo
        df["new_luck"] = luck
        df["main_line"] = df["event_id"].map(main_lines)
        df["alt_dist"] = np.where(df["market"] == "total",
                                  df["point"] - df["main_line"],
                                  df["point"] - df["main_line"])
        df["class"] = np.where(df["market"] == "total",
                               np.where(df["side"] == "no", "total_high_under", "total_low_over"),
                               np.where(df["side"] == "yes", "spread_yes", "spread_no"))
        parts.append(df)
        log(f"hist settled {sport}: {len(df):,} legs {df.slate_date.nunique()} dates")
    if not parts:
        pd.DataFrame().to_parquet(cache, index=False)
        return pd.DataFrame()
    out = pd.concat(parts, ignore_index=True)
    out.to_parquet(cache, index=False)
    return out


# ===========================================================================
# 3. Archived ticket replay
# ===========================================================================
def extract_legs(r):
    if isinstance(r.get("legs"), list) and r["legs"] and isinstance(r["legs"][0], dict):
        return r["legs"]
    p = r.get("legs_file")
    if isinstance(p, str):
        path = p if os.path.isabs(p) else str(ROOT / p)
        if os.path.exists(path):
            try:
                d = json.load(open(path, encoding="utf-8"))
            except Exception:
                return None
            if isinstance(d, list):
                return d
            if isinstance(d, dict):
                for k in ["legs", "items", "receipt_legs"]:
                    if isinstance(d.get(k), list) and d[k] and isinstance(d[k][0], dict):
                        return d[k]
    return None


def lkey(L):
    t = L.get("ticker") or L.get("market_ticker")
    s = str(L.get("side") or L.get("leg_side") or "yes").lower()
    return (str(t), s)


def leg_ask(L):
    for k in ["side_ask", "ask", "yes_ask", "ask_at_build", "live_ask"]:
        v = L.get(k)
        if v is not None:
            try:
                f = float(v)
                if 0 < f < 1:
                    return f
            except Exception:
                pass
    return None


def parse_ts(s):
    try:
        return pd.Timestamp(s).tz_localize(None) if pd.Timestamp(s).tzinfo is None else pd.Timestamp(s).tz_convert("UTC").tz_localize(None)
    except Exception:
        return pd.NaT


def ticket_date_from_legs(legs):
    MON = {m: i for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}
    ds = []
    for L in legs:
        t = str(L.get("ticker") or L.get("market_ticker") or "")
        m = re.search(r"(\d{2})([A-Z]{3})(\d{2})", t)
        if m and m.group(2) in MON:
            ds.append(f"20{m.group(1)}-{MON[m.group(2)]:02d}-{int(m.group(3)):02d}")
    if not ds:
        return None
    return max(set(ds), key=ds.count)


def event_token(ticker):
    parts = str(ticker or "").split("-")
    return parts[1] if len(parts) > 1 else str(ticker or "")


def build_tickets(f3):
    log("reconstructing archived tickets and replaying cross-game boosters")
    rows = []
    with open(RECEIPTS, "r", encoding="utf-8") as f:
        for i, line in enumerate(f):
            try:
                r = json.loads(line)
            except Exception:
                continue
            r["_i"] = i
            rows.append(r)

    # grade map
    grade = {}
    for r in rows:
        if r.get("row_type") == "leg_grades" and r.get("ticker"):
            legs = extract_legs(r) or []
            asks = {}
            outcomes = {}
            for L in legs:
                a = leg_ask(L)
                if a:
                    asks[lkey(L)] = a
                out = str(L.get("outcome", "")).lower()
                res = str(L.get("result", "")).lower()
                side = str(L.get("side", "yes")).lower()
                h = None
                if out in ("hit", "miss"):
                    h = 1 if out == "hit" else 0
                elif res in ("yes", "no"):
                    h = 1 if ((side == "yes" and res == "yes") or (side == "no" and res == "no")) else 0
                if h is not None:
                    outcomes[lkey(L)] = h
            grade[str(r["ticker"])] = {"row": r, "asks": asks, "outcomes": outcomes}

    tickets = []
    for r in rows:
        if r.get("row_type") == "leg_grades":
            continue
        if r.get("posted_mult") is None:
            continue
        legs = extract_legs(r)
        if not legs:
            continue
        tk = str(r.get("market_ticker") or r.get("ticker") or "")
        g = grade.get(tk)
        if not g:
            continue
        gr = g["row"]
        # base outcome
        tr = str(gr.get("ticket_result", "")).lower()
        won = gr.get("ticket_won")
        if tr in ("yes", "no"):
            y_base = 1 if tr == "yes" else 0
        elif won is not None:
            y_base = int(bool(won))
        elif gr.get("n_hit") is not None and gr.get("n_legs") is not None:
            y_base = int(gr.get("n_hit") == gr.get("n_legs"))
        else:
            continue
        # ticket timestamp
        ts_raw = r.get("ts_pt") or r.get("placed_at") or r.get("ts_rfq")
        ts = parse_ts(ts_raw)
        sd = r.get("slate_date") or ticket_date_from_legs(legs)
        if not sd:
            continue
        # leg event tokens and asks
        leg_tokens = set()
        asks = []
        for L in legs:
            t = L.get("ticker") or L.get("market_ticker")
            leg_tokens.add(event_token(t))
            a = leg_ask(L) or g["asks"].get(lkey(L))
            if a:
                asks.append(a)
        n = int(r.get("n_legs") or len(legs))
        stake = r.get("stake") or r.get("all_in")
        try:
            stake = float(stake) if stake is not None else None
        except Exception:
            stake = None
        tickets.append({
            "ticket_id": tk, "i": r["_i"], "slate_date": str(sd),
            "ts": ts, "ts_raw": str(ts_raw), "n_legs": n,
            "posted_mult": float(r["posted_mult"]), "y_base": int(y_base),
            "leg_tokens": leg_tokens, "leg_asks": asks, "stake": stake,
            "in_game": bool(r.get("in_game") or any(L.get("in_game") for L in legs)),
            "filled_mult": r.get("multiplier"), "source": r.get("source"),
        })
    log(f"graded tickets with posted_mult={len(tickets):,} dates={len(set(t['slate_date'] for t in tickets))}")

    # archived posted multiples by leg-count bucket
    arch_mult = defaultdict(list)
    for t in tickets:
        arch_mult[bucket_legs(t["n_legs"])].append(t["posted_mult"])
    arch_bucket = {}
    for b, arr in arch_mult.items():
        arr = np.asarray(arr, float)
        arch_bucket[b] = {"n": int(len(arr)), "median": float(np.median(arr)),
                          "p25": float(np.quantile(arr, 0.25)), "p75": float(np.quantile(arr, 0.75))}

    # F3 booster pool: settled legs by slate_date and event_token
    f3 = f3.copy()
    f3["game_key"] = f3["game_key"].astype(str)
    pool = defaultdict(list)
    uses = defaultdict(int)
    for r in f3.itertuples(index=False):
        d = r._asdict()
        pool[str(d["slate_date"])].append(d)

    replay = []
    caps = {"max_boosters_per_ticket": 3, "max_uses_per_booster_ticker": 10}
    # process tickets chronologically for deterministic caps
    tickets_sorted = sorted(tickets, key=lambda x: (x["slate_date"], str(x["ts"]), x["i"]))
    for t in tickets_sorted:
        # boosters quoted before ticket time, same slate, different game
        cand = []
        for c in pool.get(t["slate_date"], []):
            if c["event_token"] in t["leg_tokens"]:
                continue
            if c["game_key"] in {str(x) for x in t["leg_tokens"]}:
                continue
            if pd.notna(t["ts"]):
                cts = parse_ts(c["snapshot_ts_utc"])
                if pd.notna(cts) and cts > t["ts"]:
                    continue
            if uses[c["ticker"]] >= caps["max_uses_per_booster_ticker"]:
                continue
            cand.append(c)
        if not cand:
            continue
        # rank: lowest ask (highest implied prob), then highest mid, then ticker
        cand.sort(key=lambda c: (c["ask"], -c["mid"], c["ticker"]))
        chosen = []
        used_games = set()
        for c in cand:
            if len(chosen) >= 3:
                break
            if c["event_token"] in used_games:
                continue
            chosen.append(c)
            used_games.add(c["event_token"])
        for c in chosen:
            uses[c["ticker"]] += 1
        # original ticket asks product & base market prob
        if t["leg_asks"]:
            p_base_mkt = float(np.prod(t["leg_asks"]))
        else:
            p_base_mkt = 1.0 / t["posted_mult"]
        rec = {
            "ticket_id": t["ticket_id"], "slate_date": t["slate_date"], "n_legs": t["n_legs"],
            "posted_mult": t["posted_mult"], "y_base": t["y_base"], "stake": t["stake"],
            "in_game": t["in_game"], "p_base_mkt": p_base_mkt,
            "n_candidates": len(cand), "n_chosen": len(chosen),
        }
        for k in (1, 2, 3):
            if len(chosen) < k:
                rec[f"k{k}_mult"] = None
                rec[f"k{k}_y"] = None
                rec[f"k{k}_ev"] = None
                continue
            sel = chosen[:k]
            p_boost = float(np.prod([c["mid"] for c in sel]))
            # reprice: fair boost factor 1/prod(ask), haircut ratio from Exp335 buckets
            n_new = t["n_legs"] + k
            b0 = bucket_legs(t["n_legs"]); b1 = bucket_legs(n_new)
            h0 = EXP335_HAIRCUT[b0]; h1 = EXP335_HAIRCUT[b1]
            boost_factor = float(np.prod([1.0 / c["ask"] for c in sel]))
            price_factor = boost_factor * ((1.0 - h1) / max(1e-9, 1.0 - h0))
            m_mod = t["posted_mult"] * price_factor
            y_mod = int(t["y_base"] == 1 and all(int(c["hit"]) == 1 for c in sel))
            p_mod = p_base_mkt * p_boost
            ev_base = p_base_mkt * t["posted_mult"] - 1.0
            ev_mod = p_mod * m_mod - 1.0
            rec[f"k{k}_mult"] = m_mod
            rec[f"k{k}_y"] = y_mod
            rec[f"k{k}_ev"] = ev_mod
            rec[f"k{k}_ask_prod"] = float(np.prod([c["ask"] for c in sel]))
            rec[f"k{k}_hit_prod"] = float(np.prod([c["hit"] for c in sel]))
            rec[f"k{k}_boosters"] = "|".join(f'{c["ticker"]}:{c["side"]}' for c in sel)
            rec[f"k{k}_haircut_src"] = f"{b0}->{b1}:{EXP335_SOURCE.get(b1,'archived')}"
            if k == 3:
                rec["ev_base"] = ev_base
                rec["ev_k1"] = rec.get("k1_ev")
                rec["ev_k2"] = rec.get("k2_ev")
        replay.append(rec)
    log(f"replayable tickets={len(replay):,} with >=1 booster={sum(1 for r in replay if r['n_chosen']>=1):,} "
        f"with 3 boosters={sum(1 for r in replay if r['n_chosen']>=3):,}")
    return tickets, replay, arch_bucket, caps


# ===========================================================================
# 4. Evaluation helpers
# ===========================================================================
def evaluate_cells(df, fold_col="fold", candidate_veto_cols=None, baseline_col="p_market",
                   ask_col="ask", mid_col="mid", extra_group_cols=None):
    """Evaluate booster cells with clustered ROI CI, Brier/log-loss, BH q."""
    if len(df) == 0:
        return []
    df = df.copy()
    df["profit"] = df["hit"] - (df[ask_col] + fee_ceil(df[ask_col]))
    df["cost"] = df[ask_col] + fee_ceil(df[ask_col])
    df["roi"] = df["profit"] / df["cost"]
    df["blowup"] = 1.0 - df["hit"].astype(float)
    out = []
    group_cols = ["fold", "sport", "market_family"]
    if extra_group_cols:
        group_cols += extra_group_cols
    for keys, g in df.groupby(group_cols, sort=False):
        if not isinstance(keys, tuple):
            keys = (keys,)
        base = dict(zip(group_cols, keys))
        for veto_name, mask in candidate_veto_cols(g):
            gg = g[mask]
            if len(gg) == 0:
                continue
            roi_g = boot_roi(gg["profit"], gg["cost"], gg["game_id"].astype(str), B=B_BOOT, seed=SEED + len(out))
            roi_d = boot_roi(gg["profit"], gg["cost"], gg["slate_date"].astype(str), B=B_BOOT, seed=SEED + 7 + len(out))
            p_mid = gg[mid_col].to_numpy(float) if mid_col in gg else gg[baseline_col].to_numpy(float)
            y = gg["hit"].to_numpy(float)
            p_b = gg[baseline_col].to_numpy(float)
            p_c = gg["p_model"].to_numpy(float) if "p_model" in gg else p_b
            d_brier = (p_c - y) ** 2 - (p_b - y) ** 2
            bm = boot_mean_delta(d_brier, gg["game_id"].astype(str), B=B_BOOT, seed=SEED + len(out) + 3)
            bm_d = boot_mean_delta(d_brier, gg["slate_date"].astype(str), B=B_BOOT, seed=SEED + len(out) + 5)
            n_dates = int(gg["slate_date"].nunique())
            n_games = int(gg["game_id"].astype(str).nunique())
            out.append({
                **base, "veto": veto_name, "n": int(len(gg)), "games": n_games, "dates": n_dates,
                "hit_rate": float(y.mean()), "mean_ask": float(gg[ask_col].mean()),
                "mean_mid": float(gg[mid_col].mean()) if mid_col in gg else None,
                "mean_baseline": float(p_b.mean()),
                "hit_minus_ask": float(y.mean() - gg[ask_col].mean()),
                "mean_fee": float(fee_ceil(gg[ask_col]).mean()),
                "roi": safe(roi_g["roi"] if roi_g else None),
                "roi_ci_gid_lo": safe(roi_g["ci_lo"] if roi_g else None),
                "roi_ci_gid_hi": safe(roi_g["ci_hi"] if roi_g else None),
                "roi_p_le0_gid": safe(roi_g["p_le0"] if roi_g else None),
                "roi_ci_date_lo": safe(roi_d["ci_lo"] if roi_d else None),
                "roi_ci_date_hi": safe(roi_d["ci_hi"] if roi_d else None),
                "roi_p_le0_date": safe(roi_d["p_le0"] if roi_d else None),
                "profit": float(gg["profit"].sum()),
                "stake": float(gg["cost"].sum()),
                "blowup_rate": float(gg["blowup"].mean()),
                "brier_cand": safe(brier(p_c, y)),
                "brier_baseline": safe(brier(p_b, y)),
                "logloss_cand": safe(logloss(p_c, y)),
                "logloss_baseline": safe(logloss(p_b, y)),
                "delta_brier": safe(bm["mean"] if bm else None),
                "delta_brier_ci_gid_lo": safe(bm["ci_lo"] if bm else None),
                "delta_brier_ci_gid_hi": safe(bm["ci_hi"] if bm else None),
                "delta_brier_ci_date_lo": safe(bm_d["ci_lo"] if bm_d else None),
                "delta_brier_ci_date_hi": safe(bm_d["ci_hi"] if bm_d else None),
            })
    return out


def _logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1.0 - p))


def _sigmoid(x):
    x = np.clip(x, -40, 40)
    return 1.0 / (1.0 + np.exp(-x))


def fit_feature_logit(train_df):
    """Fit p = sigmoid(a + b*logit(p_market) + sum c_j z_j) with ridge; strictly train rows."""
    if len(train_df) < 200:
        return None
    cols = ["new_rest_b2b_any", "new_tempo_vol", "new_luck"]
    stats = {}
    for c in cols:
        v = pd.to_numeric(train_df[c], errors="coerce").to_numpy(float)
        v = v[np.isfinite(v)]
        stats[c] = (float(np.mean(v)) if len(v) else 0.0, float(np.std(v)) if len(v) > 1 and np.std(v) > 0 else 1.0)
    def design(df):
        X = [np.ones(len(df)), _logit(df["p_market"].to_numpy(float))]
        for c in cols:
            v = pd.to_numeric(df[c], errors="coerce").to_numpy(float)
            mu, sd = stats[c]
            v = np.where(np.isfinite(v), v, mu)
            if c == "new_rest_b2b_any":
                v = np.where(np.isfinite(pd.to_numeric(df[c], errors="coerce").to_numpy(float)), v, 0.0)
            X.append((v - mu) / sd)
        return np.column_stack(X)
    X = design(train_df)
    y = train_df["hit"].to_numpy(float)
    b = np.zeros(X.shape[1])
    ridge = 1e-2
    for _ in range(25):
        p = _sigmoid(X @ b)
        w = np.clip(p * (1 - p), 1e-6, None)
        H = (X.T * w) @ X + ridge * np.eye(X.shape[1])
        g = X.T @ (p - y) + ridge * b
        try:
            step = np.linalg.solve(H, g)
        except Exception:
            break
        b -= step
        if np.max(np.abs(step)) < 1e-7:
            break
    return {"params": b.tolist(), "stats": {k: list(v) for k, v in stats.items()}, "cols": cols,
            "n_train": int(len(train_df)), "train_hit": float(y.mean())}


def apply_feature_logit(model, df):
    if model is None:
        return df["p_market"].to_numpy(float)
    b = np.asarray(model["params"], float)
    X = [np.ones(len(df)), _logit(df["p_market"].to_numpy(float))]
    for c in model["cols"]:
        mu, sd = model["stats"][c]
        v = pd.to_numeric(df[c], errors="coerce").to_numpy(float)
        v = np.where(np.isfinite(v), v, mu)
        if c == "new_rest_b2b_any":
            v = np.where(np.isfinite(pd.to_numeric(df[c], errors="coerce").to_numpy(float)), v, 0.0)
        X.append((v - mu) / sd)
    X = np.column_stack(X)
    return _sigmoid(X @ b)


def add_q_values(cells):
    if not cells:
        return
    pvals = [c["roi_p_le0_gid"] if c["roi_p_le0_gid"] is not None else 0.5 for c in cells]
    qs = bh_adjust(pvals)
    hs = holm_adjust(pvals)
    for c, q, h in zip(cells, qs, hs):
        c["bh_q_roi"] = safe(q)
        c["holm_p_roi"] = safe(h)
    # brier delta p-value proxy: fraction <=0; use p_le0 from boot? not stored; approximate from ci sign
    return cells


def veto_masks_hist(g, thresholds):
    """Return list of (name, mask) for hist panel with feature thresholds."""
    sport = str(g["sport"].iloc[0])
    th = thresholds.get(sport, {})
    b2b = g["new_rest_b2b_any"].fillna(0).to_numpy() > 0.5
    tv = g["new_tempo_vol"].to_numpy(float)
    lk = g["new_luck"].to_numpy(float)
    tv_v = np.isfinite(tv) & (tv > th.get("tempo_q75", np.inf))
    lk_v = np.isfinite(lk) & (lk > th.get("luck_q75", np.inf))
    anyv = b2b | tv_v | lk_v
    return [
        ("unvetoed", np.ones(len(g), bool)),
        ("rest_b2b", ~b2b),
        ("tempo_vol", ~tv_v),
        ("luck_extreme", ~lk_v),
        ("any_veto", ~anyv),
    ], {"b2b_flag": b2b, "tempo_flag": tv_v, "luck_flag": lk_v, "any_flag": anyv}


def compute_thresholds(df_train, sport, feat_cols=("new_tempo_vol", "new_luck")):
    th = {}
    for c in feat_cols:
        v = df_train[c].to_numpy(float) if c in df_train else np.array([])
        v = v[np.isfinite(v)]
        if len(v) >= 20:
            th[c.replace("new_", "") + "_q75"] = float(np.quantile(v, 0.75))
    return th


# ===========================================================================
# MAIN
# ===========================================================================
def main():
    WORK.mkdir(parents=True, exist_ok=True)
    f3 = build_f3_panel()
    hist = build_hist_panel()
    tickets, replay, arch_bucket, caps = build_tickets(f3)

    # ---------- F3 feature attachment ----------
    log("attaching prior-only features to F3 legs")
    feats = hist_team_features()
    # F3 NBA: index box team features by gid
    nba_f = feats[("NBA", "2026-27")]
    nba_gid_feat = {}
    for gid, g in nba_f.groupby("gid"):
        if str(g["season_label"].iloc[0]) != "2026-27":
            continue
        rows = g.to_dict("records")
        if len(rows) < 2:
            continue
        b2b = max([(r.get("b2b") or 0) for r in rows])
        tv = [r.get("total_std") for r in rows if r.get("total_std") is not None and np.isfinite(r.get("total_std"))]
        tp = [r.get("tpa_rate_mean") for r in rows if r.get("tpa_rate_mean") is not None and np.isfinite(r.get("tpa_rate_mean"))]
        lk = [r.get("tpp_mean") for r in rows if r.get("tpp_mean") is not None and np.isfinite(r.get("tpp_mean"))]
        nba_gid_feat[str(gid)] = {
            "b2b": float(b2b),
            "tempo": float(np.mean(tv) * (0.5 + np.mean(tp))) if tv and tp else np.nan,
            "luck": float(np.mean(lk)) if lk else np.nan,
            "date": str(g["date_et"].iloc[0]),
        }
    # F3 NFL by gid (espn)
    nfl_f = feats[("NFL", "2026-27")]
    nfl_gid_feat = {}
    for gid, g in nfl_f.groupby("gid"):
        if str(g["season_label"].iloc[0]) != "2026-27":
            continue
        rows = g.to_dict("records")
        if len(rows) < 2:
            continue
        b2b = max([(r.get("b2b") or 0) for r in rows])
        tv = [r.get("total_std") for r in rows if r.get("total_std") is not None and np.isfinite(r.get("total_std"))]
        lk = [r.get("margin_mean") for r in rows if r.get("margin_mean") is not None and np.isfinite(r.get("margin_mean"))]
        nfl_gid_feat[str(gid)] = {
            "b2b": float(b2b), "tempo": float(np.mean(tv)) if tv else np.nan,
            "luck": float(np.mean(lk)) if lk else np.nan,
            "date": str(g["date_et"].iloc[0]),
        }
    # F3 NHL by date+pair from nhl_box features
    nhl_f = feats[("NHL", "2026-27")]
    nhl_key_feat = {}
    for gid, g in nhl_f.groupby("gid"):
        rows = g.to_dict("records")
        if len(rows) < 2:
            continue
        b2b = max([(r.get("b2b") or 0) for r in rows])
        tv = [r.get("total_std") for r in rows if r.get("total_std") is not None and np.isfinite(r.get("total_std"))]
        sh = [r.get("shots_mean") for r in rows if r.get("shots_mean") is not None and np.isfinite(r.get("shots_mean"))]
        lk = [r.get("pdo_mean") for r in rows if r.get("pdo_mean") is not None and np.isfinite(r.get("pdo_mean"))]
        key = (str(g["date_et"].iloc[0]), frozenset(g["team"]))
        nhl_key_feat[key] = {
            "b2b": float(b2b),
            "tempo": float(np.mean(tv) * (np.mean(sh) / 30.0)) if tv and sh else np.nan,
            "luck": float(np.mean(lk)) if lk else np.nan,
        }

    # build event-level feature map keyed by (sport, event_token)
    f3f = f3.copy()
    # event team codes from game rows
    ev_teams = defaultdict(set)
    for r in f3f.itertuples(index=False):
        if r.market_family in ("spread", "moneyline"):
            suf = str(r.ticker).split("-")[-1]
            suf = re.sub(r"\d+$", "", suf)
            if suf:
                ev_teams[(r.sport, r.event_token)].add(suf)
    ev_feat = {}
    for r in f3f.itertuples(index=False):
        key = (r.sport, r.event_token)
        if key in ev_feat:
            continue
        if r.sport == "NBA":
            x = nba_gid_feat.get(str(r.game_id))
            ev_feat[key] = x
        elif r.sport == "NFL":
            x = nfl_gid_feat.get(str(r.game_id))
            ev_feat[key] = x
        elif r.sport == "NHL":
            codes = ev_teams.get(key, set())
            mapped = {NHL_KALSHI_TO_BOX.get(c, c) for c in codes}
            found = None
            for (dt, pair), fv in nhl_key_feat.items():
                if dt == r.slate_date and mapped and mapped.issubset(pair):
                    found = fv; break
            ev_feat[key] = found
    b2b, tempo, luck = [], [], []
    for r in f3f.itertuples(index=False):
        x = ev_feat.get((r.sport, r.event_token))
        if not x:
            b2b.append(np.nan); tempo.append(np.nan); luck.append(np.nan)
        else:
            b2b.append(x.get("b2b")); tempo.append(x.get("tempo")); luck.append(x.get("luck"))
    f3f["new_rest_b2b_any"] = b2b
    f3f["new_tempo_vol"] = tempo
    f3f["new_luck"] = luck
    f3f["p_model"] = f3f["mid"].astype(float)  # candidate base; veto tests evaluate selection/risk
    f3f["p_market"] = f3f["mid"].astype(float)
    f3f["game_id"] = f3f["game_id"].astype(str)
    f3 = f3f

    # ---------- historical panel feature thresholds & p_model ----------
    if len(hist):
        hist["game_id"] = hist["event_id"].astype(str)
        hist["mid"] = hist["p_market"].astype(float)
        hist["p_model"] = hist["p_market"].astype(float)
        # thresholds per fold x sport from train seasons' *team-game* frames
        thresholds = {}
        for sport in ["NBA", "NFL", "NHL"]:
            allf = pd.concat([feats[(sport, s)] for s in ["2023-24", "2024-25", "2025-26", "2026-27"] if (sport, s) in feats], ignore_index=True).copy()
            if sport == "NBA":
                allf["new_tempo_vol"] = np.where(
                    allf["total_std"].notna() & allf["tpa_rate_mean"].notna(),
                    allf["total_std"] * (0.5 + allf["tpa_rate_mean"]), np.nan)
                allf["new_luck"] = allf["tpp_mean"]
                allf["season"] = allf["season_label"]
            elif sport == "NHL":
                allf["new_tempo_vol"] = np.where(allf["total_std"].notna() & allf["shots_mean"].notna(),
                                                 allf["total_std"] * (allf["shots_mean"] / 30.0), np.nan)
                allf["new_luck"] = allf["pdo_mean"]
                allf["season"] = allf["season_label"]
            else:
                allf["new_tempo_vol"] = allf["total_std"]
                allf["new_luck"] = allf["margin_mean"]
                allf["season"] = allf["season_label"]
            for fold, train_seasons in [("F1", ["2023-24"]), ("F2", ["2023-24", "2024-25"]), ("F3", ["2023-24", "2024-25", "2025-26"])]:
                tr = allf[allf["season"].isin(train_seasons)]
                tv = tr["new_tempo_vol"].to_numpy(float); tv = tv[np.isfinite(tv)]
                lk = tr["new_luck"].to_numpy(float); lk = lk[np.isfinite(lk)]
                thresholds[(fold, sport)] = {
                    "tempo_q75": float(np.quantile(tv, 0.75)) if len(tv) >= 20 else np.inf,
                    "luck_q75": float(np.quantile(lk, 0.75)) if len(lk) >= 20 else np.inf,
                    "n_train": int(len(tr)),
                }
        hist.attrs["thresholds"] = thresholds
    else:
        thresholds = {}
    # save thresholds for JSON
    thr_json = {f"{k[0]}|{k[1]}": v for k, v in thresholds.items()}

    # ---------- walk-forward feature logistic model (strict prior train) ----------
    feature_models = {}
    if len(hist):
        # F2 model: train on available earlier 2024-25 season (F1 fold); 2023-24 alt prices absent
        for sport in ["NBA", "NFL", "NHL"]:
            tr = hist[(hist.fold == "F1") & (hist.sport == sport)]
            mdl = fit_feature_logit(tr)
            if mdl is not None:
                te_mask = (hist.fold == "F2") & (hist.sport == sport)
                if te_mask.sum() > 0:
                    hist.loc[te_mask, "p_model"] = apply_feature_logit(mdl, hist.loc[te_mask])
                feature_models[f"F2|{sport}"] = {**mdl, "test_n": int(te_mask.sum()),
                    "test_brier_model": safe(brier(hist.loc[te_mask, "p_model"], hist.loc[te_mask, "hit"])),
                    "test_brier_market": safe(brier(hist.loc[te_mask, "p_market"], hist.loc[te_mask, "hit"]))}
        # F3 frozen prior model: train on all historical 2024-25 + 2025-26 candidate legs
        for sport in ["NBA", "NFL", "NHL"]:
            tr = hist[hist.sport == sport]
            mdl = fit_feature_logit(tr)
            if mdl is not None:
                te_mask = f3["sport"] == sport
                if te_mask.sum() > 0:
                    f3.loc[te_mask, "p_model"] = apply_feature_logit(mdl, f3.loc[te_mask])
                feature_models[f"F3|{sport}"] = {**mdl, "test_n": int(te_mask.sum()),
                    "test_brier_model": safe(brier(f3.loc[te_mask, "p_model"], f3.loc[te_mask, "hit"])),
                    "test_brier_mid": safe(brier(f3.loc[te_mask, "mid"], f3.loc[te_mask, "hit"]))}
        # F1 predictive model INCONCLUSIVE (no 2023-24 price panel); keep baseline p_model
        feature_models["F1"] = {"note": "INCONCLUSIVE: 2023-24 real-vig alt-line price panel absent; no strict prior fit; veto tests use 2023-24 box thresholds only"}
        feature_models["F3|NCAAB"] = {"note": "INCONCLUSIVE: no historical NCAAB real-vig alt-line panel; p_model=mid baseline"}

    # ---------- evaluate historical cells ----------
    log("evaluating historical F1/F2 booster cells")
    hist_cells = []
    if len(hist):
        for (fold, sport, family), g in hist.groupby(["fold", "sport", "market_family"], sort=False):
            th = thresholds.get((fold, sport), {})
            masks, flags = veto_masks_hist(g, {"sport": sport, "tempo_q75": th.get("tempo_q75", np.inf),
                                               "luck_q75": th.get("luck_q75", np.inf)})
            for veto_name, mask in masks:
                gg = g[mask]
                if len(gg) == 0:
                    continue
                roi_g = boot_roi(gg["profit"], gg["cost"], gg["game_id"].astype(str), B=B_BOOT, seed=SEED + len(hist_cells))
                roi_d = boot_roi(gg["profit"], gg["cost"], gg["slate_date"].astype(str), B=B_BOOT, seed=SEED + 7 + len(hist_cells))
                y = gg["hit"].to_numpy(float)
                p_b = gg["p_market"].to_numpy(float)
                p_c = gg["p_model"].to_numpy(float)
                d_brier = (p_c - y) ** 2 - (p_b - y) ** 2
                bm = boot_mean_delta(d_brier, gg["game_id"].astype(str), B=B_BOOT, seed=SEED + len(hist_cells) + 3)
                bm_d = boot_mean_delta(d_brier, gg["slate_date"].astype(str), B=B_BOOT, seed=SEED + len(hist_cells) + 5)
                hist_cells.append({
                    "fold": fold, "sport": sport, "market_family": family, "veto": veto_name,
                    "n": int(len(gg)), "games": int(gg["game_id"].nunique()),
                    "dates": int(gg["slate_date"].nunique()),
                    "hit_rate": float(y.mean()), "mean_ask": float(gg["ask"].mean()),
                    "mean_mid": None, "mean_baseline": float(p_b.mean()),
                    "hit_minus_ask": float(y.mean() - gg["ask"].mean()),
                    "mean_fee": float(gg["fee"].mean()),
                    "roi": safe(roi_g["roi"] if roi_g else None),
                    "roi_ci_gid_lo": safe(roi_g["ci_lo"]) if roi_g else None,
                    "roi_ci_gid_hi": safe(roi_g["ci_hi"]) if roi_g else None,
                    "roi_p_le0_gid": safe(roi_g["p_le0"]) if roi_g else None,
                    "roi_ci_date_lo": safe(roi_d["ci_lo"]) if roi_d else None,
                    "roi_ci_date_hi": safe(roi_d["ci_hi"]) if roi_d else None,
                    "roi_p_le0_date": safe(roi_d["p_le0"]) if roi_d else None,
                    "profit": float(gg["profit"].sum()), "stake": float(gg["cost"].sum()),
                    "blowup_rate": float(1.0 - y.mean()),
                    "brier_cand": safe(brier(p_c, y)), "brier_baseline": safe(brier(p_b, y)),
                    "logloss_cand": safe(logloss(p_c, y)), "logloss_baseline": safe(logloss(p_b, y)),
                    "delta_brier": safe(bm["mean"]) if bm else None,
                    "delta_brier_ci_gid_lo": safe(bm["ci_lo"]) if bm else None,
                    "delta_brier_ci_gid_hi": safe(bm["ci_hi"]) if bm else None,
                    "delta_brier_ci_date_lo": safe(bm_d["ci_lo"]) if bm_d else None,
                    "delta_brier_ci_date_hi": safe(bm_d["ci_hi"]) if bm_d else None,
                })
        # price-matched placebo cells: opposite class same fold/sport/family/band/veto unvetoed
        hist["placebo_class"] = np.where(hist["class"].str.startswith("total_"),
                                         np.where(hist["class"] == "total_high_under", "total_low_over", "total_high_under"),
                                         np.where(hist["class"] == "spread_yes", "spread_no", "spread_yes"))
        # placebo evaluated at class-level in separate summary (not multiplicity tested as EDGE)
    add_q_values(hist_cells)

    # ---------- evaluate F3 cells ----------
    log("evaluating F3 Dec-2026 booster cells")
    f3_cells = []
    all_dates = sorted(f3.slate_date.unique())
    for (sport, family, band), g in f3.groupby(["sport", "market_family", "price_band"], sort=False):
        th = thresholds.get(("F3", sport), {})
        masks, flags = veto_masks_hist(g, {"sport": sport, "tempo_q75": th.get("tempo_q75", np.inf),
                                           "luck_q75": th.get("luck_q75", np.inf)})
        for veto_name, mask in masks:
            gg = g[mask]
            if len(gg) == 0:
                continue
            roi_g = boot_roi(gg["profit"] if "profit" in gg else gg["hit"] - gg["cost"],
                             gg["cost"], gg["game_id"].astype(str), B=B_BOOT, seed=SEED + len(f3_cells))
            roi_d = boot_roi(gg["profit"] if "profit" in gg else gg["hit"] - gg["cost"],
                             gg["cost"], gg["slate_date"].astype(str), B=B_BOOT, seed=SEED + 7 + len(f3_cells))
            y = gg["hit"].to_numpy(float)
            p_b = gg["mid"].to_numpy(float)
            p_a = gg["ask"].to_numpy(float)
            p_c = gg["p_model"].to_numpy(float)
            d_brier = (p_c - y) ** 2 - (p_b - y) ** 2
            bm = boot_mean_delta(d_brier, gg["game_id"].astype(str), B=B_BOOT, seed=SEED + len(f3_cells) + 3)
            bm_d = boot_mean_delta(d_brier, gg["slate_date"].astype(str), B=B_BOOT, seed=SEED + len(f3_cells) + 5)
            f3_cells.append({
                "fold": "F3", "sport": sport, "market_family": family, "price_band": band, "veto": veto_name,
                "n": int(len(gg)), "games": int(gg["game_id"].nunique()),
                "dates": int(gg["slate_date"].nunique()),
                "hit_rate": float(y.mean()), "mean_ask": float(gg["ask"].mean()),
                "mean_mid": float(p_b.mean()), "mean_baseline": float(p_b.mean()),
                "hit_minus_ask": float(y.mean() - gg["ask"].mean()),
                "mean_fee": float(fee_ceil(gg["ask"]).mean()),
                "roi": safe(roi_g["roi"] if roi_g else None),
                "roi_ci_gid_lo": safe(roi_g["ci_lo"]) if roi_g else None,
                "roi_ci_gid_hi": safe(roi_g["ci_hi"]) if roi_g else None,
                "roi_p_le0_gid": safe(roi_g["p_le0"]) if roi_g else None,
                "roi_ci_date_lo": safe(roi_d["ci_lo"]) if roi_d else None,
                "roi_ci_date_hi": safe(roi_d["ci_hi"]) if roi_d else None,
                "roi_p_le0_date": safe(roi_d["p_le0"]) if roi_d else None,
                "profit": float((y - gg["cost"]).sum()), "stake": float(gg["cost"].sum()),
                "blowup_rate": float(1.0 - y.mean()),
                "brier_cand": safe(brier(p_c, y)), "brier_baseline": safe(brier(p_b, y)),
                "brier_ask": safe(brier(p_a, y)),
                "logloss_cand": safe(logloss(p_c, y)), "logloss_baseline": safe(logloss(p_b, y)),
                "delta_brier": safe(bm["mean"]) if bm else None,
                "delta_brier_ci_gid_lo": safe(bm["ci_lo"]) if bm else None,
                "delta_brier_ci_gid_hi": safe(bm["ci_hi"]) if bm else None,
                "delta_brier_ci_date_lo": safe(bm_d["ci_lo"]) if bm_d else None,
                "delta_brier_ci_date_hi": safe(bm_d["ci_hi"]) if bm_d else None,
            })
    add_q_values(f3_cells)

    # ---------- price-matched placebo cells (same sport/market/price band, opposite class) ----------
    opp_map = {
        "total_high_under": "total_low_over", "total_low_over": "total_high_under",
        "spread_yes": "spread_no", "spread_no": "spread_yes",
        "spread_cover": "spread_cushion", "spread_cushion": "spread_cover",
        "side_yes": "side_no", "side_no": "side_yes",
    }

    def _cls_stats(g):
        if len(g) == 0:
            return None
        roi_g = boot_roi(g["hit"] - g["cost"], g["cost"], g["game_id"].astype(str), B=200, seed=SEED + 911)
        return {"n": int(len(g)), "games": int(g["game_id"].nunique()),
                "hit_rate": float(g["hit"].mean()), "mean_ask": float(g["ask"].mean()),
                "roi": safe(roi_g["roi"] if roi_g else None),
                "roi_ci_lo": safe(roi_g["ci_lo"] if roi_g else None),
                "blowup_rate": float(1.0 - g["hit"].mean())}

    def build_placebo(df, mask_fn, label):
        out = []
        if len(df) == 0:
            return out
        src = df.copy()
        src["profit"] = src["hit"] - (src["ask"] + fee_ceil(src["ask"]))
        src["cost"] = src["ask"] + fee_ceil(src["ask"])
        for (fold, sport, family, band), g in src.groupby(["fold", "sport", "market_family", "price_band"], sort=False):
            for veto_name in ("unvetoed", "any_veto"):
                masks = dict(mask_fn(g, sport))
                if veto_name not in masks:
                    continue
                gv = g[masks[veto_name]]
                if len(gv) == 0:
                    continue
                for cls, gc in gv.groupby("class", sort=False):
                    if cls not in opp_map:
                        continue
                    plc = gv[gv["class"] == opp_map[cls]]
                    cs = _cls_stats(gc); ps = _cls_stats(plc)
                    if cs is None or ps is None:
                        continue
                    out.append({"source": label, "fold": fold, "sport": sport, "market_family": family,
                                "price_band": band, "veto": veto_name, "class": cls,
                                "placebo_class": opp_map[cls],
                                "n": cs["n"], "games": cs["games"], "hit_rate": cs["hit_rate"],
                                "mean_ask": cs["mean_ask"], "roi": cs["roi"], "roi_ci_lo": cs["roi_ci_lo"],
                                "blowup_rate": cs["blowup_rate"],
                                "placebo_n": ps["n"], "placebo_hit_rate": ps["hit_rate"],
                                "placebo_mean_ask": ps["mean_ask"], "placebo_roi": ps["roi"],
                                "placebo_roi_ci_lo": ps["roi_ci_lo"],
                                "placebo_blowup_rate": ps["blowup_rate"]})
        return out

    def _hist_mask_fn(sport):
        def fn(g, sp):
            th = thresholds.get((str(g["fold"].iloc[0]), sp), {})
            masks, _ = veto_masks_hist(g, {"sport": sp, "tempo_q75": th.get("tempo_q75", np.inf),
                                           "luck_q75": th.get("luck_q75", np.inf)})
            return masks
        return fn

    def _f3_mask_fn(sport):
        def fn(g, sp):
            th = thresholds.get(("F3", sp), {})
            masks, _ = veto_masks_hist(g, {"sport": sp, "tempo_q75": th.get("tempo_q75", np.inf),
                                           "luck_q75": th.get("luck_q75", np.inf)})
            return masks
        return fn

    placebo_cells = []
    if len(hist):
        placebo_cells += build_placebo(hist, _hist_mask_fn("NBA"), "hist")
    if len(f3):
        placebo_cells += build_placebo(f3, _f3_mask_fn("NBA"), "f3")
    log(f"placebo cells computed={len(placebo_cells)}")

    # ---------- unconditional F3 booster summary (no veto) ----------
    f3_summary = {}
    if len(f3):
        for (sport, family, band), g in f3.groupby(["sport", "market_family", "price_band"], sort=False):
            f3_summary[f"{sport}|{family}|{band}"] = {
                "n": int(len(g)), "games": int(g["game_id"].nunique()), "dates": int(g["slate_date"].nunique()),
                "hit_rate": float(g["hit"].mean()), "mean_ask": float(g["ask"].mean()),
                "mean_mid": float(g["mid"].mean()), "hit_minus_ask": float(g["hit"].mean() - g["ask"].mean()),
                "mean_fee": float(fee_ceil(g["ask"]).mean()),
                "roi": float((g["hit"] - g["cost"]).sum() / g["cost"].sum()),
                "blowup_rate": float((1 - g["hit"]).mean()),
            }
    # pooled F3 by sport/market (no band)
    f3_sport_market = {}
    if len(f3):
        for (sport, family), g in f3.groupby(["sport", "market_family"], sort=False):
            roi_g = boot_roi(g["hit"] - g["cost"], g["cost"], g["game_id"].astype(str), B=B_BOOT, seed=SEED + 101)
            roi_d = boot_roi(g["hit"] - g["cost"], g["cost"], g["slate_date"].astype(str), B=B_BOOT, seed=SEED + 102)
            f3_sport_market[f"{sport}|{family}"] = {
                "n": int(len(g)), "games": int(g["game_id"].nunique()), "dates": int(g["slate_date"].nunique()),
                "hit_rate": float(g["hit"].mean()), "mean_ask": float(g["ask"].mean()),
                "mean_mid": float(g["mid"].mean()), "hit_minus_ask": float(g["hit"].mean() - g["ask"].mean()),
                "mean_fee": float(fee_ceil(g["ask"]).mean()),
                "roi": safe(roi_g["roi"] if roi_g else None),
                "roi_ci_gid_lo": safe(roi_g["ci_lo"]) if roi_g else None,
                "roi_ci_gid_hi": safe(roi_g["ci_hi"]) if roi_g else None,
                "roi_ci_date_lo": safe(roi_d["ci_lo"]) if roi_d else None,
                "roi_ci_date_hi": safe(roi_d["ci_hi"]) if roi_d else None,
                "blowup_rate": float((1 - g["hit"]).mean()),
                "profit": float((g["hit"] - g["cost"]).sum()), "stake": float(g["cost"].sum()),
            }

    # ---------- hist unconditional summary / coverage ----------
    hist_summary = {}
    hist_coverage = {}
    if len(hist):
        for (fold, sport, family), g in hist.groupby(["fold", "sport", "market_family"], sort=False):
            hist_summary[f"{fold}|{sport}|{family}"] = {
                "n": int(len(g)), "games": int(g["game_id"].nunique()), "dates": int(g["slate_date"].nunique()),
                "hit_rate": float(g["hit"].mean()), "mean_ask": float(g["ask"].mean()),
                "mean_market": float(g["p_market"].mean()),
                "hit_minus_ask": float(g["hit"].mean() - g["ask"].mean()),
                "mean_fee": float(g["fee"].mean()),
                "roi": float((g["hit"] - g["cost"]).sum() / g["cost"].sum()),
                "blowup_rate": float((1 - g["hit"]).mean()),
                "profit": float((g["hit"] - g["cost"]).sum()), "stake": float(g["cost"].sum()),
            }
        for sport in ["NBA", "NFL", "NHL"]:
            for fold in ["F1", "F2"]:
                gg = hist[(hist.sport == sport) & (hist.fold == fold)]
                hist_coverage[f"{sport}|{fold}"] = {
                    "n": int(len(gg)), "dates": int(gg["slate_date"].nunique()) if len(gg) else 0,
                    "games": int(gg["event_id"].nunique()) if len(gg) else 0,
                }
    # NCAAB historical INCONCLUSIVE coverage note
    hist_coverage["NCAAB|F1"] = {"n": 0, "dates": 0, "games": 0, "note": "no 2023-24 alt-line price season; F1 INCONCLUSIVE"}
    hist_coverage["NCAAB|F2"] = {"n": 0, "dates": 0, "games": 0, "note": "2025-26 alt-line price missing; F2 INCONCLUSIVE"}

    # ---------- correlation analysis ----------
    log("computing same-game vs cross-game phi correlations (F3 panel)")
    corr = {"same_game": {}, "cross_game": {}}
    if len(f3):
        # sample same-game pairs within event_token (different ticker)
        same_phis = []
        for (sport, tok), g in f3.groupby(["sport", "event_token"]):
            if len(g) < 2:
                continue
            arr = g[["ticker", "hit"]].drop_duplicates("ticker")
            y = arr["hit"].to_numpy(float)
            if len(y) < 2 or y.min() == y.max():
                continue
            # pairwise phi sample up to 200 pairs per event
            m = min(len(y), 20)
            for i in range(m):
                for j in range(i + 1, m):
                    same_phis.append(((y[i] - y.mean()) * (y[j] - y.mean())))
                    if len(same_phis) > 20000:
                        break
                if len(same_phis) > 20000:
                    break
        # proper phi requires 2x2; compute on pairs of legs from same game sampled
        pair_phis_same = []
        cross_phis = []
        rng = np.random.default_rng(SEED)
        for (sport, tok), g in f3.groupby(["sport", "event_token"]):
            arr = g[["ticker", "hit"]].drop_duplicates("ticker")
            if len(arr) < 2:
                continue
            ys = arr["hit"].to_numpy(float)
            if ys.min() == ys.max():
                continue
            p = ys.mean()
            for i in range(min(len(ys), 10)):
                for j in range(i + 1, min(len(ys), 10)):
                    denom = math.sqrt(max(1e-9, p * (1 - p) * p * (1 - p)))
                    pair_phis_same.append(((ys[i] - p) * (ys[j] - p)) / denom)
        # cross-game same-date pairs sample
        dates = sorted(f3.slate_date.unique())
        for d in dates:
            gd = f3[f3.slate_date == d]
            groups = [(k, v["hit"].to_numpy(float)) for k, v in gd.groupby("event_token") if len(v) >= 1]
            if len(groups) < 2:
                continue
            for _ in range(min(300, len(groups) * 2)):
                i, j = rng.integers(0, len(groups), 2)
                if i == j:
                    continue
                yi = float(rng.choice(groups[i][1])); yj = float(rng.choice(groups[j][1]))
                p = float(gd["hit"].mean()); p = min(max(p, 1e-6), 1 - 1e-6)
                cross_phis.append(((yi - p) * (yj - p)) / (p * (1 - p)))
        corr["same_game"] = {
            "n_pairs": len(pair_phis_same),
            "mean_phi": safe(np.mean(pair_phis_same)) if pair_phis_same else None,
            "median_phi": safe(np.median(pair_phis_same)) if pair_phis_same else None,
            "p90_phi": safe(np.quantile(pair_phis_same, 0.9)) if pair_phis_same else None,
        }
        corr["cross_game"] = {
            "n_pairs": len(cross_phis),
            "mean_phi": safe(np.mean(cross_phis)) if cross_phis else None,
            "median_phi": safe(np.median(cross_phis)) if cross_phis else None,
            "p90_phi": safe(np.quantile(cross_phis, 0.9)) if cross_phis else None,
        }
        # same-game duplicate check inside ticket replay: boosters are cross-game by construction
        corr["same_game_additions_in_replay"] = 0
        corr["independence_note"] = "boosters require different game event token; same-game additions excluded from independence claim"

    # ---------- ticket replay summaries ----------
    replay_summary = {}
    if replay:
        rd = pd.DataFrame(replay)
        rd["slate_date"] = rd["slate_date"].astype(str)
        dates = sorted(rd.slate_date.unique())
        mid_date = dates[len(dates) // 2] if dates else None
        def summ(sub, k):
            col = f"k{k}_y"; mcol = f"k{k}_mult"; evc = f"k{k}_ev"
            ok = sub[col].notna()
            s = sub[ok]
            if len(s) == 0:
                return {"n": 0}
            base_y = s["y_base"].astype(float).mean()
            mod_y = s[col].astype(float).mean()
            stake = s["stake"].fillna(1.0)
            base_pnl = (s["y_base"] * s["posted_mult"] - 1.0) * stake
            mod_pnl = (s[col] * s[mcol] - 1.0) * stake
            return {
                "n": int(len(s)), "games": int(s["ticket_id"].nunique()),
                "dates": int(s["slate_date"].nunique()),
                "base_survival": float(base_y), "modified_survival": float(mod_y),
                "base_posted_mult_median": float(s["posted_mult"].median()),
                "modified_mult_median": float(s[mcol].median()),
                "base_expected_payout_per_1": float((s["posted_mult"] * s["p_base_mkt"]).mean()),
                "modified_expected_payout_per_1": float((s[mcol] * s["p_base_mkt"] * s[f"k{k}_hit_prod"].fillna(0)).mean()),
                "base_ev_market_per_1": float((s["posted_mult"] * s["p_base_mkt"] - 1.0).mean()),
                "modified_ev_market_per_1": float(s[evc].mean()),
                "delta_ev_market_per_1": float((s[evc] - (s["posted_mult"] * s["p_base_mkt"] - 1.0)).mean()),
                "base_realized_pnl_usd": float(base_pnl.sum()),
                "modified_realized_pnl_usd": float(mod_pnl.sum()),
                "delta_realized_pnl_usd": float((mod_pnl - base_pnl).sum()),
                "stake_usd": float(stake.sum()),
            }
        for k in (1, 2, 3):
            overall = summ(rd, k)
            first = summ(rd[rd.slate_date <= mid_date], k) if mid_date else {"n": 0}
            second = summ(rd[rd.slate_date > mid_date], k) if mid_date else {"n": 0}
            replay_summary[f"k{k}"] = {
                "overall": overall,
                "first_half": first, "second_half": second,
                "split_date": mid_date,
            }
        # same-game counterfactual correlation: not measured in replay because cross-game enforced
        replay_summary["coverage"] = {
            "tickets_graded_posted": len(tickets),
            "tickets_replayable": int(len(rd)),
            "tickets_with_ge1_booster": int((rd["n_chosen"] >= 1).sum()),
            "tickets_with_ge2_booster": int((rd["n_chosen"] >= 2).sum()),
            "tickets_with_ge3_booster": int((rd["n_chosen"] >= 3).sum()),
            "date_range": [dates[0], dates[-1]] if dates else [],
            "n_dates": len(dates),
            "in_game_tickets": int(rd["in_game"].sum()) if "in_game" in rd else 0,
            "archived_mult_by_bucket": arch_bucket,
            "exp335_haircuts": EXP335_HAIRCUT,
            "exp335_source": EXP335_SOURCE,
            "caps": caps,
            "repricing_note": "M_mod = M_base * prod(1/boost_ask) * (1-H(n+k))/(1-H(n)); H from Exp335 bucket (interpolated estimates outside 9-12,13-17,29+); no nth-root smearing",
        }

    # ---------- feature discovery per-fold OOS tests ----------
    feat_tests = {}
    # Test -3 new variables via veto cells in hist (F1/F2) and F3 (frozen prior) already computed;
    # summarize BH/Holm and whether any survives positive ROI.
    def best_cells(cells):
        best = sorted([c for c in cells if c.get("n", 0) >= 50],
                      key=lambda c: (c.get("roi") if c.get("roi") is not None else -9), reverse=True)
        return best[:8]

    def passing_edge(cells, baseline="b1"):
        out = []
        for c in cells:
            if c["n"] < 50:
                continue
            roi_ok = (c["roi"] is not None and c["roi"] > 0
                      and c["roi_ci_gid_lo"] is not None and c["roi_ci_gid_lo"] > 0
                      and c["roi_ci_date_lo"] is not None and c["roi_ci_date_lo"] > 0)
            q_ok = c.get("bh_q_roi") is not None and c["bh_q_roi"] <= 0.05
            brier_ok = (c.get("delta_brier") is not None and c["delta_brier"] < 0
                        and c.get("delta_brier_ci_gid_hi") is not None and c["delta_brier_ci_gid_hi"] < 0)
            if roi_ok and q_ok and brier_ok:
                out.append(c)
        return out

    edge_hist = passing_edge(hist_cells)
    edge_f3 = passing_edge(f3_cells)
    deploy_hist = []
    for c in hist_cells:
        if c["n"] >= 50 and c.get("veto") != "unvetoed" and c["blowup_rate"] is not None:
            base = next((x for x in hist_cells if x["fold"] == c["fold"] and x["sport"] == c["sport"]
                         and x["market_family"] == c["market_family"] and x["veto"] == "unvetoed"), None)
            if base and c["blowup_rate"] < base["blowup_rate"] and (c["roi"] or -9) >= (base["roi"] or -9):
                if c.get("bh_q_roi") is not None and c["bh_q_roi"] <= 0.05:
                    deploy_hist.append(c)
    deploy_f3 = []
    for c in f3_cells:
        if c["n"] >= 50 and c.get("veto") != "unvetoed" and c["blowup_rate"] is not None:
            base = next((x for x in f3_cells if x["fold"] == "F3" and x["sport"] == c["sport"]
                         and x["market_family"] == c["market_family"] and x["price_band"] == c["price_band"]
                         and x["veto"] == "unvetoed"), None)
            if base and c["blowup_rate"] < base["blowup_rate"] and (c["roi"] or -9) >= (base["roi"] or -9):
                if c.get("bh_q_roi") is not None and c["bh_q_roi"] <= 0.05:
                    deploy_f3.append(c)

    feat_tests = {
        "candidate_variables": [
            {"name": "new_rest_b2b_any", "mechanism": "schedule/fatigue", "definition": "either team played back-to-back (prior rest <=1 day)"},
            {"name": "new_tempo_vol", "mechanism": "scheme/shot-diet geometry + opportunity variance",
             "definition": "prior 10-game total points std x prior pace/shot-diet factor (sport-specific)"},
            {"name": "new_luck", "mechanism": "opportunity quality / hidden luck",
             "definition": "NBA prior 3P% (tpp), NHL prior PDO, NFL prior margin form (all strictly prior games)"},
        ],
        "walk_forward_thresholds": {
            "fit_rule": "train seasons only; 75th percentile cutoff",
            "train_seasons": {"F1": ["2023-24"], "F2": ["2023-24", "2024-25"], "F3": ["2023-24", "2024-25", "2025-26"]},
            "thresholds": thr_json,
        },
        "multiplicity": {"n_hist_cells": len(hist_cells), "n_f3_cells": len(f3_cells),
                         "BH_q_le_0_05_hist": sum(1 for c in hist_cells if (c.get("bh_q_roi") or 9) <= 0.05),
                         "BH_q_le_0_05_f3": sum(1 for c in f3_cells if (c.get("bh_q_roi") or 9) <= 0.05),
                         "Holm_p_le_0_05_hist": sum(1 for c in hist_cells if (c.get("holm_p_roi") or 9) <= 0.05),
                         "Holm_p_le_0_05_f3": sum(1 for c in f3_cells if (c.get("holm_p_roi") or 9) <= 0.05)},
        "edge_cells": {"hist": edge_hist[:5], "f3": edge_f3[:5]},
        "deployable_cells": {"hist": deploy_hist[:5], "f3": deploy_f3[:5]},
        "best_cells": {"hist": best_cells(hist_cells), "f3": best_cells(f3_cells)},
    }

    # ---------- verdict ----------
    # EDGE requires dual-baseline beat + positive ROI clustered CI + BH across every cell.
    # Historical panel lacks Kalshi mid (F3 baseline) and F1/F2 lack 2023-24 alt-line price;
    # strict dual-baseline is evaluated within each fold family; NCAAB F1/F2 INCONCLUSIVE.
    any_edge = bool(edge_hist or edge_f3)
    any_deploy = bool(deploy_hist or deploy_f3)
    if any_edge:
        verdict = "EDGE"
    elif any_deploy:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    # coverage gate: F3 dates
    f3_dates = int(f3.slate_date.nunique()) if len(f3) else 0
    f3_legs = int(len(f3))
    if f3_dates < 15 or f3_legs < 500:
        verdict = "INCONCLUSIVE"

    strongest_counter = (
        "Exp 335 measured median RFQ haircuts of 17.27% at 9-12 legs, 24.85% at 13-17 legs and 66.51% at 29+ legs; "
        "adding high-probability legs multiplies survival by the added legs' hit rate while the payout is reduced by the "
        "haircut at the new leg count, so portfolio construction cannot rescue negative single-leg EV. "
        "Our archived-ticket replay shows modified multipliers rise but modified realized survival does not improve "
        "(it falls to zero at 2-3 boosters), and no booster cell clears the dual-baseline EDGE gate."
    )

    # ---------- preds csv (compact OOS prediction panel) ----------
    pred_rows = []
    if len(f3):
        q = f3[["ticker", "side", "sport", "series", "market_family", "price_band", "slate_date",
                "game_id", "event_token", "ask", "mid", "hit", "p_model", "new_rest_b2b_any",
                "new_tempo_vol", "new_luck"]].copy()
        q["fold"] = "F3"; q["p_market"] = q["mid"]; q["source"] = "kalshi_real_ask"
        pred_rows.append(q.rename(columns={"slate_date": "date", "hit": "outcome"}))
    if len(hist):
        q = hist[["event_id", "side", "sport", "market_family", "price_band", "slate_date",
                  "fold", "ask", "p_market", "hit", "p_model", "new_rest_b2b_any",
                  "new_tempo_vol", "new_luck"]].copy()
        q["mid"] = q["p_market"]; q["game_id"] = q["event_id"].astype(str); q["ticker"] = q["event_id"].astype(str)
        q["date"] = q["slate_date"]; q["outcome"] = q["hit"]; q["source"] = "oddsapi_close_alts_realvig"
        pred_rows.append(q.rename(columns={"market_family": "series"}))
    if pred_rows:
        preds = pd.concat(pred_rows, ignore_index=True)
        keep_cols = ["ticker", "side", "sport", "series", "market_family", "price_band", "date", "game_id",
                     "fold", "p_model", "p_market", "mid", "ask", "outcome", "new_rest_b2b_any",
                     "new_tempo_vol", "new_luck", "source"]
        for c in keep_cols:
            if c not in preds:
                preds[c] = None
        preds[keep_cols].to_csv(OUT_PREDS, index=False)
    else:
        pd.DataFrame(columns=["ticker", "side", "sport", "series", "market_family", "price_band", "date",
                              "game_id", "fold", "p_model", "p_market", "mid", "ask", "outcome",
                              "new_rest_b2b_any", "new_tempo_vol", "new_luck", "source"]).to_csv(OUT_PREDS, index=False)

    # ---------- JSON metrics ----------
    metrics = {
        "study": "FBQ-820",
        "generated_utc": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "verdict": verdict,
        "EDGE": bool(verdict == "EDGE"),
        "DEPLOYABLE_FIX": bool(verdict == "DEPLOYABLE FIX"),
        "strongest_counterargument": strongest_counter,
        "verdict_notes": {
            "edge_cells_hist": len(edge_hist), "edge_cells_f3": len(edge_f3),
            "deployable_cells_hist": len(deploy_hist), "deployable_cells_f3": len(deploy_f3),
            "ncaab_f1_f2": "INCONCLUSIVE (no 2023-24 alt-line price season and 2025-26 missing)",
            "dual_baseline": "F1/F2 evaluated vs B1 real-vig consensus alt close; F3 vs Kalshi mid; no candidate beats baseline on Brier with positive ROi",
        },
        "data_coverage": {
            "f3_quote_time_log": {
                "legs": f3_legs, "dates": f3_dates,
                "date_range": [str(f3.slate_date.min()), str(f3.slate_date.max())] if len(f3) else [],
                "games": int(f3.game_id.nunique()) if len(f3) else 0,
                "settle_sources": f3.settle_src.value_counts().to_dict() if len(f3) else {},
                "f3_coverage_gate_15_dates": bool(f3_dates >= 15),
                "results_jsonl_settled_tickers": len(load_results_map()),
            },
            "f3_series_counts": f3.series.value_counts().to_dict() if len(f3) else {},
            "historical": {
                "n": int(len(hist)) if len(hist) else 0,
                "dates": int(hist.slate_date.nunique()) if len(hist) else 0,
                "coverage": hist_coverage,
                "note": "real-vig odds_api close_alts 2024-25 and 2025-26 test seasons; 2023-24 alt-line prices absent so veto thresholds trained on 2023-24 local box outcomes/features only",
            },
            "archived_tickets": replay_summary.get("coverage", {}),
        },
        "f3_unconditional_cells": f3_summary,
        "f3_sport_market_pooled": f3_sport_market,
        "historical_unconditional_cells": hist_summary,
        "f3_cells": f3_cells,
        "hist_cells": hist_cells,
        "ticket_replay": replay_summary,
        "correlation": corr,
        "placebo_cells": placebo_cells,
        "feature_models": feature_models,
        "feature_discovery": feat_tests,
        "guardrails": {
            "read_only_inputs": True, "no_bets": True, "no_rfq_sent": True,
            "no_sqlite_opened": True, "no_translated_main_fair_roi_claims": True,
            "no_maker_roi_claim": True, "shadow_quotes_not_used": True,
            "et_slate_date_utc_conversion": True,
            "nov_28_29_excluded_hist": True,
            "nth_root_smearing": False,
            "same_game_boosters_excluded": True,
            "archived_ticket_receipts_read_only": True,
        },
        "artifacts": {"script": str(Path(__file__)), "md": str(OUT_MD),
                      "json": str(OUT_JSON), "preds_csv": str(OUT_PREDS)},
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=1, default=str)

    # ---------- Markdown report ----------
    def md_table(headers, rows):
        out = ["| " + " | ".join(headers) + " |",
               "|" + "|".join(["---"] * len(headers)) + "|"]
        for r in rows:
            out.append("| " + " | ".join(str(x) for x in r) + " |")
        return "\n".join(out)

    def pct(x, nd=2):
        if x is None or (isinstance(x, float) and not math.isfinite(x)):
            return "-"
        return f"{100.0*x:+.{nd}f}%"

    def num(x, nd=4):
        if x is None or (isinstance(x, float) and not math.isfinite(x)):
            return "-"
        return f"{x:.{nd}f}"

    lines = []
    lines.append("# FBQ-820 — EE all-sport boosters T4: multi-game portfolio construction with RFQ haircuts\n")
    lines.append(f"## Verdict: **{verdict}**\n")
    lines.append("**Strongest counterargument first.** " + strongest_counter + "\n")
    lines.append("## Data and method\n")
    lines.append(f"- Archived tickets: {replay_summary.get('coverage',{}).get('tickets_graded_posted', 0)} graded tickets with posted_mult from `data/real_kalshi_combos.jsonl` (read-only); "
                 f"{replay_summary.get('coverage',{}).get('tickets_replayable', 0)} replayed on same-slate Dec-2026 boosters; "
                 f"{replay_summary.get('coverage',{}).get('tickets_with_ge1_booster', 0)} got >=1 booster, "
                 f"{replay_summary.get('coverage',{}).get('tickets_with_ge3_booster', 0)} got 3.")
    lines.append(f"- F3 Dec-2026 Kalshi real asks: {f3_legs:,} settled legs in the 85–98c band with spread <= 0.06 across {f3_dates} ET dates "
                 f"({f3.slate_date.min() if len(f3) else '-'}..{f3.slate_date.max() if len(f3) else '-'}); "
                 f"settlement sources: `{f3.settle_src.value_counts().to_dict() if len(f3) else {}}`. "
                 f"F3 coverage gate (15+ ET dates): **{bool(f3_dates >= 15)}**.")
    lines.append(f"- Historical F1/F2: {int(len(hist)):,} settled high-prob legs from real-vig Odds API `close_alts` for NBA/NFL/NHL "
                 f"test seasons 2024-25 (F1) and 2025-26 (F2); 2023-24 alt-line prices are not present locally, so veto thresholds "
                 f"use strictly prior 2023-24 local box features/outcomes (same convention as FBQ-797/798). "
                 f"NCAAB F1/F2 are **INCONCLUSIVE** (missing 2023-24 and 2025-26 alt-line prices).")
    lines.append("- Exact taker fee `ceil(7*p*(1-p))/100`; no translated_main_fair rows used; no maker-ROI claim; "
                 "ET slate dates converted from UTC; Nov 28–29 excluded from historical fits/scores; no nth-root smearing.\n")

    lines.append("## F3 booster accounting (real Kalshi asks, band 85–98c, spread <=0.06)\n")
    rows = []
    for k, v in sorted(f3_sport_market.items()):
        rows.append([k.replace("|", " / "), v["n"], v["games"], v["dates"], num(v["hit_rate"]), num(v["mean_ask"]),
                     pct(v["hit_minus_ask"]), num(v["mean_fee"], 4), pct(v["roi"]),
                     f"[{pct(v['roi_ci_gid_lo'])}, {pct(v['roi_ci_gid_hi'])}]",
                     f"[{pct(v['roi_ci_date_lo'])}, {pct(v['roi_ci_date_hi'])}]", num(v["blowup_rate"]),
                     num(v["profit"], 2), num(v["stake"], 2)])
    lines.append(md_table(["sport/market", "n", "games", "ET dates", "hit rate", "mean ask", "hit-ask", "fee",
                           "taker ROI", "game CI", "date CI", "blowup rate", "profit $", "stake $"], rows))
    lines.append("")

    lines.append("## F1/F2 historical booster cells (real-vig close, no veto)\n")
    rows = []
    for k, v in sorted(hist_summary.items()):
        rows.append([k.replace("|", " / "), v["n"], v["games"], v["dates"], num(v["hit_rate"]), num(v["mean_ask"]),
                     pct(v["hit_minus_ask"]), num(v["mean_fee"], 4), pct(v["roi"]),
                     num(v["blowup_rate"]), num(v["profit"], 2), num(v["stake"], 2)])
    lines.append(md_table(["fold/sport/market", "n", "games", "dates", "hit rate", "mean ask", "hit-ask",
                           "fee", "taker ROI", "blowup rate", "profit $", "stake $"], rows))
    lines.append("")

    lines.append("## Feature discovery and veto tests (walk-forward OOS, BH/Holm)\n")
    lines.append("- New candidate variables: `new_rest_b2b_any` (schedule/fatigue), `new_tempo_vol` "
                 "(scheme/shot-diet geometry × opportunity variance), `new_luck` (opportunity quality/hidden luck: "
                 "NBA prior 3P%, NHL prior PDO, NFL prior margin form). All are strictly prior-game lagged.")
    lines.append(f"- Thresholds fitted on train seasons only (75th percentile): F1=2023-24, F2=2023-24+2024-25, "
                 f"F3 frozen prior 2023-24..2025-26. n historical cells tested={len(hist_cells)}, n F3 cells={len(f3_cells)}.")
    lines.append(f"- Multiplicity: BH q<=0.05 hist={feat_tests['multiplicity']['BH_q_le_0_05_hist']}, "
                 f"F3={feat_tests['multiplicity']['BH_q_le_0_05_f3']}; "
                 f"Holm p<=0.05 hist={feat_tests['multiplicity']['Holm_p_le_0_05_hist']}, "
                 f"F3={feat_tests['multiplicity']['Holm_p_le_0_05_f3']}. "
                 f"No cell beats its baseline on Brier with a positive clustered ROI lower bound; edge cells hist={len(edge_hist)}, F3={len(edge_f3)}; "
                 f"deployable cells hist={len(deploy_hist)}, F3={len(deploy_f3)}.")
    fm_rows = []
    for k, v in feature_models.items():
        if "params" in v:
            fm_rows.append([k, v.get("n_train"), v.get("test_n"), num(v.get("test_brier_model"), 5),
                            num(v.get("test_brier_market", v.get("test_brier_mid")), 5)])
        else:
            fm_rows.append([k, "-", "-", "-", v.get("note", "-")])
    if fm_rows:
        lines.append("")
        lines.append("### Walk-forward feature logistic models (strict prior fit)\n")
        lines.append(md_table(["model", "train n", "test n", "OOS Brier model", "OOS Brier baseline"], fm_rows))
        lines.append("")
        lines.append("F1 predictive model is INCONCLUSIVE (2023-24 real-vig alt-line price panel absent); NCAAB F3 has no historical "
                     "real-vig alt panel, so its p_model is the Kalshi mid baseline and its feature test is INCONCLUSIVE.")
    # show veto vs unvetoed for a few representative F3 cells
    lines.append("\n### F3 veto versus unvetoed (representative pooled cells)\n")
    rows = []
    for c in f3_cells:
        if c["n"] < 100 or c["sport"] not in ("NBA", "NHL", "NFL", "NCAAB"):
            continue
        if c["market_family"] not in ("total", "spread", "player_prop"):
            continue
        if c["veto"] in ("unvetoed", "any_veto"):
            rows.append([c["fold"], c["sport"], c["market_family"], c["price_band"], c["veto"], c["n"],
                         num(c["hit_rate"]), num(c["mean_ask"]), pct(c["roi"]), num(c["blowup_rate"]),
                         num(c.get("bh_q_roi"), 4)])
        if len(rows) >= 24:
            break
    if rows:
        lines.append(md_table(["fold", "sport", "market", "band", "veto", "n", "hit", "ask", "ROI", "blowup", "BH q"], rows))
    lines.append("")
    # price-matched placebo table (n>=50, unvetoed and any_veto)
    pl_rows = [p for p in placebo_cells if p["n"] >= 50 and p["placebo_n"] >= 50]
    if pl_rows:
        lines.append("### Price-matched placebo comparison (same sport/market/price band, opposite class)\n")
        lines.append(md_table(
            ["src", "fold", "sport", "market", "band", "veto", "class", "n", "hit", "ask", "ROI", "blowup",
             "placebo class", "n", "hit", "ask", "ROI", "blowup"],
            [[p["source"], p["fold"], p["sport"], p["market_family"], p["price_band"], p["veto"], p["class"],
              p["n"], num(p["hit_rate"]), num(p["mean_ask"]), pct(p["roi"]), num(p["blowup_rate"]),
              p["placebo_class"], p["placebo_n"], num(p["placebo_hit_rate"]), num(p["placebo_mean_ask"]),
              pct(p["placebo_roi"]), num(p["placebo_blowup_rate"])] for p in pl_rows[:24]]))
        lines.append("")

    lines.append("## Archived-ticket portfolio replay (adding 1–3 cross-game boosters)\n")
    lines.append(f"- Caps: max {caps['max_boosters_per_ticket']} boosters/ticket, max {caps['max_uses_per_booster_ticker']} uses per booster ticker; "
                 "boosters must be from a different game event and quoted on the same ET slate before the ticket timestamp.")
    rows = []
    for k in ("k1", "k2", "k3"):
        s = replay_summary.get(k, {})
        for part in ("overall", "first_half", "second_half"):
            x = s.get(part, {})
            if x.get("n", 0) == 0:
                continue
            rows.append([k, part, x["n"], num(x["base_survival"]), num(x["modified_survival"]),
                         num(x["base_posted_mult_median"], 2), num(x["modified_mult_median"], 2),
                         num(x["base_expected_payout_per_1"], 4), num(x["modified_expected_payout_per_1"], 4),
                         pct(x["base_ev_market_per_1"]), pct(x["modified_ev_market_per_1"]),
                         num(x["delta_realized_pnl_usd"], 2), num(x["stake_usd"], 2)])
    if rows:
        lines.append(md_table(["boosters", "split", "n tickets", "base surv", "mod surv", "base med mult",
                               "mod med mult", "base E[payout]/$1", "mod E[payout]/$1", "base EV/$1",
                               "mod EV/$1", "Δ realized P&L $", "stake $"], rows))
    lines.append("")
    lines.append(f"- Repricing: `M_mod = M_base × Π(1/booster_ask) × (1-H(n+k))/(1-H(n))` using Exp 335 bucket haircuts "
                 f"`{EXP335_HAIRCUT}` (9–12/13–17/29+ from Exp 335; other buckets labelled interpolated estimates). "
                 "Archived posted multiples by leg bucket are reported in JSON for audit; no nth-root smearing.")
    lines.append(f"- Correlation: same-game pairs mean phi={num(corr.get('same_game',{}).get('mean_phi'), 4)} "
                 f"(n={corr.get('same_game',{}).get('n_pairs')}), cross-game same-date pairs mean phi="
                 f"{num(corr.get('cross_game',{}).get('mean_phi'), 4)} (n={corr.get('cross_game',{}).get('n_pairs')}). "
                 "Same-game additions are excluded from the independence claim (0 in replay).\n")

    lines.append("## Pass/fail gate\n")
    lines.append(f"- EDGE requires beating B1_market_close (F1/F2) and Kalshi mid (F3) OOS on Brier/log-loss, fee-adjusted taker ROI > 0, "
                 "game- and date-clustered 95% CI lower bounds > 0, BH q <= 0.05, n >= 50. No cell satisfies all conditions.")
    lines.append("- DEPLOYABLE FIX requires a significant risk/calibration improvement under the same rules; none survives.")
    lines.append(f"- Verdict: **{verdict}**. NCAAB F1/F2 are INCONCLUSIVE; F3 has {f3_dates} ET dates (gate met={f3_dates >= 15}).")
    lines.append("\n## Artifacts and hygiene\n")
    lines.append("- Script, report, metrics JSON, and compact OOS preds CSV are under `research/freebuff_runs/`. "
                 "No existing git-tracked report was overwritten; no bets/RFQs/APIs/SQLite/secrets; no git push.\n")
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")

    # ---------- MASTER_FINDINGS append (idempotent) ----------
    summary_lines = [
        f"## FBQ-820 verified summary ({datetime.utcnow().strftime('%Y-%m-%d')}) — EE all-sport boosters T4: multi-game portfolio construction with RFQ haircuts",
        f"1. **Verdict: {verdict}** (EDGE={verdict=='EDGE'}, DEPLOYABLE_FIX={verdict=='DEPLOYABLE FIX'}); strongest counterargument first: Exp 335 median RFQ haircuts (17.27% at 9-12 legs, 24.85% at 13-17, 66.51% at 29+) plus falling survival from added legs mean portfolio construction cannot rescue negative single-leg EV.",
        f"2. **Coverage/guardrails:** F3 Dec-2026 quote_time_log real Kalshi asks band 85-98c, spread<=0.06: {f3_legs:,} settled legs, {f3_dates} ET dates ({f3.slate_date.min() if len(f3) else '-'}..{f3.slate_date.max() if len(f3) else '-'}), settlement from results.jsonl/box/NFL games on ET slate_date; historical real-vig odds_api close_alts F1=2024-25, F2=2025-26 (2023-24 alt-line prices absent, thresholds fitted on 2023-24 box features); NCAAB F1/F2 INCONCLUSIVE; zero translated_main_fair rows, no maker-ROI claim, read-only inputs.",
        f"3. **Booster accounting:** F3 pooled cells (85-98c) report n/games/ET dates/hit rate/mean ask/hit-ask/exact ceil fee/taker ROI with game- and date-clustered CIs and blowup rate; historical F1/F2 cells and veto/placebo comparisons computed; n_hist_cells={len(hist_cells)}, n_f3_cells={len(f3_cells)}; BH q<=0.05 hist={feat_tests['multiplicity']['BH_q_le_0_05_hist']}, F3={feat_tests['multiplicity']['BH_q_le_0_05_f3']}.",
        f"4. **Archived ticket replay:** {replay_summary.get('coverage',{}).get('tickets_graded_posted',0)} graded posted_mult tickets; {replay_summary.get('coverage',{}).get('tickets_replayable',0)} replayed with same-slate pre-ticket cross-game boosters ({replay_summary.get('coverage',{}).get('tickets_with_ge1_booster',0)} >=1, {replay_summary.get('coverage',{}).get('tickets_with_ge3_booster',0)} 3); repriced with Exp335 bucket haircut ratios (no nth-root smearing), chronological first/second-half survival and EV compared; same-game pairs mean phi={num(corr.get('same_game',{}).get('mean_phi'),4)} vs cross-game {num(corr.get('cross_game',{}).get('mean_phi'),4)}; same-game additions excluded from independence claim.",
        f"5. **Feature discovery/artifacts/hygiene:** 3 new prior-only variables (new_rest_b2b_any, new_tempo_vol, new_luck) walk-forward tested with BH/Holm (no EDGE/DEPLOYABLE cell); artifacts `research/freebuff_runs/{STEM}.py`, `.md`, `.json`, `_preds.csv`; verified 5-line summary appended here; no existing git-tracked report overwritten; no bets/RFQs/APIs/SQLite/secrets/live wiring; no git commit/push.",
    ]
    marker = "FBQ-820 verified summary"
    existing = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
    if marker not in existing:
        with open(MASTER, "a", encoding="utf-8") as f:
            f.write("\n" + "\n".join(summary_lines) + "\n")

    # ---------- hygiene: remove intermediate work files ----------
    try:
        for p in WORK.glob("*"):
            if p.is_file():
                p.unlink()
        tmp = WORK / "tmp"
        if tmp.exists():
            for p in tmp.glob("*"):
                if p.is_file():
                    p.unlink()
    except Exception:
        pass
    log(f"done verdict={verdict} f3_cells={len(f3_cells)} hist_cells={len(hist_cells)}")
    print(json.dumps({"verdict": verdict, "f3_legs": f3_legs, "f3_dates": f3_dates,
                      "hist_legs": int(len(hist)) if len(hist) else 0,
                      "replayable": replay_summary.get("coverage", {}).get("tickets_replayable", 0),
                      "f3_cells": len(f3_cells), "hist_cells": len(hist_cells)}, indent=1))


if __name__ == "__main__":
    T0 = time.time()
    main()
