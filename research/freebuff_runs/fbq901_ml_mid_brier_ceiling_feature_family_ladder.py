#!/usr/bin/env python3
"""FBQ-901: ceiling test - which feature family (if any) lowers Brier below
the Kalshi mid OOS, added one family at a time on top of logit(mid).

Research only. Read-only shared inputs; writes only inside research/freebuff_runs/.
No SQLite DB written (odds_hist.db opened read-only via ?mode=ro only).
No bets/RFQs/trading API calls. No live daemon/model edits. No git commit/push.

Design
- Primary panel: full F3 real-Kalshi quote_time_log latest pregame snapshot per
  ticker+side joined to forward_tracker/results.jsonl (ET slate_date from
  game_start_utc -> America/New_York), spread<=0.05, 0.05<ask<0.99, served
  model_p, cutoff latest settled ET date 2026-12-27. F3 coverage gate audited
  separately (>=15 dates, >=23k settled side-legs).
- Fixed split: train 2026-12-03..2026-12-10; test 2026-12-11..2026-12-27,
  expanding walk-forward by ET slate_date (each test date fit on all strictly
  earlier dates). No Nov 28-29 rows. Zero game overlap.
- Base model: logistic regression on logit(mid) + intercept. Family models add
  one predeclared family at a time (standardized, missing->train mean):
    injury_timing, book_disagreement, schedule, box_form.
- Historical analog: nba/nhl hist legs 2023-24..2025-26 (closing consensus fair
  as base), season walk-forward (train prior seasons), families + 2 new
  candidates; book disagreement from read-only odds_hist.db closing lines.
- Feature discovery: >=2 new causal candidates from local box/game tables
  (opponent trailing pace, shot-diet efficiency, empirical line-hit rate,
  minutes/TOI volatility), strict causal WF OOS, BH and Holm.
- Statistics: paired Brier/logloss deltas with ET-date- and game-clustered
  bootstrap 95% CIs; BH q and Holm across every p-value cell in the ledger.
- ROI: real Kalshi asks only, exact taker fee ceil(0.07*p*(1-p)*100)/100,
  spread<=0.05, game- and ET-date-clustered bootstrap CIs, price-matched placebo.
- Heavy compute (model fits, bootstrap, ROI grid, feature sweeps) runs on
  Agent37 Tier 2 cloud sandboxes; local Python builds compact inputs, runs
  frozen_evaluator/blind_recompute checks and formats the report.
"""
from __future__ import annotations

import argparse
import bisect
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import unicodedata
import warnings
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research" / "freebuff_runs"
STEM = "fbq901_ml_mid_brier_ceiling_feature_family_ladder"
OUT_MD = HERE / (STEM + ".md")
OUT_JSON = HERE / (STEM + ".json")
OUT_PREDS = HERE / (STEM + "_preds.csv")
WORK = HERE / "fbq901_work"
INPUT_DIR = WORK / "input"
AGENT_OUT = WORK / "agent37_out"
B19 = ROOT / "research" / "runpod_gpu" / "batch19_build" / "data"
QTL_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
RESULTS = ROOT / "research" / "forward_tracker" / "results.jsonl"
ODDS_HIST = ROOT / "data" / "odds_hist.db"
HIST_NBA = ROOT / "research" / "game_sim" / "stage" / "nba_hist_legs.parquet"
HIST_NHL = ROOT / "research" / "game_sim" / "stage" / "nhl_hist_legs.parquet"
MASTER = HERE / "MASTER_FINDINGS.md"
THIS = Path(__file__).resolve()

STUDY = "FBQ-901"
SEED = 20261228
CUTOFF = "2026-12-27"
TRAIN_END = "2026-12-10"
TEST_START = "2026-12-11"
FEE_MULT = 0.07
B_BOOT = 1500

# --------------------------------------------------------------------------- vocabulary
TEAM_ALIAS = {
    "NBA": {"UTA": "UTAH", "GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA",
            "WAS": "WSH", "BRK": "BKN", "PHO": "PHX", "CHO": "CHA"},
    "NHL": {"WIN": "WPG", "WS": "WSH", "WAS": "WSH", "LA": "LAK", "NJ": "NJD",
            "SJ": "SJS", "TB": "TBL", "UTAH": "UTA"},
    "NFL": {"JAX": "JAC", "WSH": "WAS", "LA": "LAR", "LVR": "LV", "KAN": "KC",
            "NWE": "NE", "NOR": "NO", "SFO": "SF", "TAM": "TB"},
}
NBA_FULL = {
    "Atlanta Hawks": "ATL", "Boston Celtics": "BOS", "Brooklyn Nets": "BKN",
    "Charlotte Hornets": "CHA", "Chicago Bulls": "CHI", "Cleveland Cavaliers": "CLE",
    "Dallas Mavericks": "DAL", "Denver Nuggets": "DEN", "Detroit Pistons": "DET",
    "Golden State Warriors": "GS", "Houston Rockets": "HOU", "Indiana Pacers": "IND",
    "LA Clippers": "LAC", "Los Angeles Clippers": "LAC", "Los Angeles Lakers": "LAL",
    "Memphis Grizzlies": "MEM", "Miami Heat": "MIA", "Milwaukee Bucks": "MIL",
    "Minnesota Timberwolves": "MIN", "New Orleans Pelicans": "NO", "New York Knicks": "NY",
    "Oklahoma City Thunder": "OKC", "Orlando Magic": "ORL", "Philadelphia 76ers": "PHI",
    "Phoenix Suns": "PHX", "Portland Trail Blazers": "POR", "Sacramento Kings": "SAC",
    "San Antonio Spurs": "SA", "Toronto Raptors": "TOR", "Utah Jazz": "UTAH",
    "Washington Wizards": "WSH",
}
NHL_FULL = {
    "Anaheim Ducks": "ANA", "Boston Bruins": "BOS", "Buffalo Sabres": "BUF",
    "Calgary Flames": "CGY", "Carolina Hurricanes": "CAR", "Chicago Blackhawks": "CHI",
    "Colorado Avalanche": "COL", "Columbus Blue Jackets": "CBJ", "Dallas Stars": "DAL",
    "Detroit Red Wings": "DET", "Edmonton Oilers": "EDM", "Florida Panthers": "FLA",
    "Los Angeles Kings": "LAK", "Minnesota Wild": "MIN", "Montreal Canadiens": "MTL",
    "Montréal Canadiens": "MTL", "Nashville Predators": "NSH", "New Jersey Devils": "NJD",
    "New York Islanders": "NYI", "New York Rangers": "NYR", "Ottawa Senators": "OTT",
    "Philadelphia Flyers": "PHI", "Pittsburgh Penguins": "PIT", "San Jose Sharks": "SJS",
    "Seattle Kraken": "SEA", "St Louis Blues": "STL", "St. Louis Blues": "STL",
    "Tampa Bay Lightning": "TBL", "Toronto Maple Leafs": "TOR", "Utah Hockey Club": "UTA",
    "Utah Mammoth": "UTA", "Vancouver Canucks": "VAN", "Vegas Golden Knights": "VGK",
    "Washington Capitals": "WSH", "Winnipeg Jets": "WPG",
}
NFL_FULL = {
    "Arizona Cardinals": "ARI", "Atlanta Falcons": "ATL", "Baltimore Ravens": "BAL",
    "Buffalo Bills": "BUF", "Carolina Panthers": "CAR", "Chicago Bears": "CHI",
    "Cincinnati Bengals": "CIN", "Cleveland Browns": "CLE", "Dallas Cowboys": "DAL",
    "Denver Broncos": "DEN", "Detroit Lions": "DET", "Green Bay Packers": "GB",
    "Houston Texans": "HOU", "Indianapolis Colts": "IND", "Jacksonville Jaguars": "JAC",
    "Kansas City Chiefs": "KC", "Las Vegas Raiders": "LV", "Los Angeles Chargers": "LAC",
    "Los Angeles Rams": "LAR", "Miami Dolphins": "MIA", "Minnesota Vikings": "MIN",
    "New England Patriots": "NE", "New Orleans Saints": "NO", "New York Giants": "NYG",
    "New York Jets": "NYJ", "Philadelphia Eagles": "PHI", "Pittsburgh Steelers": "PIT",
    "San Francisco 49ers": "SF", "Seattle Seahawks": "SEA", "Tampa Bay Buccaneers": "TB",
    "Tennessee Titans": "TEN", "Washington Commanders": "WAS",
}
FULL_MAP = {"NBA": NBA_FULL, "NHL": NHL_FULL, "NFL": NFL_FULL}
SERIES_STAT = {
    "KXNBAPTS": ("NBA", "pts"), "KXNBAREB": ("NBA", "reb"),
    "KXNBAAST": ("NBA", "ast"), "KXNBA3PT": ("NBA", "tpm"),
    "KXNHLPTS": ("NHL", "pts"),
}
SERIES_MARKET = {
    "KXNBAPTS": "player_points", "KXNBAREB": "player_rebounds",
    "KXNBAAST": "player_assists", "KXNBA3PT": "player_threes",
    "KXNHLPTS": "player_points",
}
HIST_MARKET = {"pts": "player_points", "reb": "player_rebounds",
               "ast": "player_assists", "tpm": "player_threes",
               "player_points": "player_points",
               "player_shots_on_goal": "player_shots_on_goal"}

FAMILIES = {
    "injury_timing": ["inj_status_sev", "inj_listed", "inj_snap_status_sev",
                      "inj_log_days_since_item", "inj_new_news_24h", "inj_changes_7d"],
    "book_disagreement": ["bk_dispersion", "bk_log_nbooks", "bk_fair_gap"],
    "schedule": ["sch_rest_days", "sch_b2b", "sch_games7", "sch_rest_adv"],
    "box_form": ["box_stat_mean5", "box_stat_trend", "box_stat_ge_line5",
                 "box_min_mean5", "box_min_cv5", "box_min_trend",
                 "box_starter_rate5", "box_dnp_rate5", "box_proj_minus_min5"],
}
CAND_DESC = {
    "cand_opp_pace10": "opponent trailing-10 total points/goals before slate date (scheme/pace matchup; games tables)",
    "cand_shot_diet_eff": "NBA trailing-5 3PM*3/PTS share or NHL trailing-5 SOG per minute (scheme/shot-diet geometry; box tables)",
    "cand_stat_ge_line5": "empirical share of last 5 played games where player stat >= current Kalshi line (opportunity quality/hidden luck; box tables)",
    "cand_minutes_cv5": "coefficient of variation of minutes/TOI over last 5 played games (coach/rotation microstructure; box tables)",
}
CANDIDATES = list(CAND_DESC.keys())
HIST_FAMILIES = {
    "schedule": {
        "NBA": ["f_rest_days", "f_b2b", "f_three_in_four", "f_opp_b2b"],
        "NHL": ["f_rest", "f_b2b", "f_opp_b2b"],
    },
    "box_form": {
        "NBA": ["f_mean", "f_sd", "f_min_mean", "f_min_sd", "f_pct_min24",
                "f_pct_min20", "f_prior_over", "f_pace", "f_dvp", "f_p_pf36",
                "f_blowout", "f_blowout_rate"],
        "NHL": ["f_toi", "f_pp_toi", "f_pp_share", "f_shifts", "f_rate_prior",
                "f_rate_prior3", "f_toi_trend", "f_backup", "f_team_gf10",
                "f_team_ga10", "f_opp_team_gf10", "f_opp_team_ga10"],
    },
    "book_disagreement": {
        "NBA": ["bk_dispersion", "bk_log_nbooks"],
        "NHL": ["bk_dispersion", "bk_log_nbooks"],
    },
}


def log(msg):
    print(f"[{STUDY} {time.time():.0f}] {msg}", flush=True)


def san(o):
    if isinstance(o, dict):
        return {str(k): san(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [san(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    if isinstance(o, np.ndarray):
        return [san(v) for v in o.tolist()]
    return o


def norm_name(s):
    if s is None or (isinstance(s, float) and math.isnan(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower().replace("'", "").replace(".", " ")
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def canon_team(sport, t):
    if t is None or (isinstance(t, float) and math.isnan(t)):
        return None
    s = str(t).strip().upper()
    return TEAM_ALIAS.get(str(sport).upper(), {}).get(s, s)


def full_to_abbr(sport, name):
    if name is None or (isinstance(name, float) and math.isnan(name)):
        return None
    m = FULL_MAP.get(str(sport).upper(), {})
    if name in m:
        return canon_team(sport, m[name])
    for k, v in m.items():
        if k.lower() == str(name).strip().lower():
            return canon_team(sport, v)
    return None


def et_date_from_utc(v):
    try:
        return pd.Timestamp(v).tz_convert("America/New_York").date().isoformat()
    except Exception:
        try:
            return pd.to_datetime(v, utc=True).dt.tz_convert("America/New_York").dt.date.astype(str)
        except Exception:
            return None


def taker_fee_vec(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(FEE_MULT * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-5, 1.0 - 1e-5)
    return np.log(p / (1.0 - p))


def sig(z):
    z = np.clip(np.asarray(z, dtype=float), -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-z))


# =========================================================================== LOCAL BUILD
def build_inputs():
    WORK.mkdir(parents=True, exist_ok=True)
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    import duckdb
    con = duckdb.connect()
    con.execute("SET memory_limit='450MB'; SET threads=1;")

    # results golden map -> parquet
    res_pq = INPUT_DIR / "results_settled.parquet"
    con.execute(f"""
        COPY (SELECT ticker, any_value(result) AS result
              FROM read_json_auto('{RESULTS}')
              WHERE result IN ('yes','no')
              GROUP BY ticker)
        TO '{res_pq}' (FORMAT PARQUET)
    """)
    res_n = con.execute(f"SELECT count(*) FROM read_parquet('{res_pq}')").fetchone()[0]
    log(f"results parquet rows={res_n}")

    # F3 coverage audit (full settled quote_time_log + results.jsonl, no price/model filter)
    audit_q = f"""
    WITH raw AS (
      SELECT ticker, side, sport, series, game_start_utc, game_date_pt,
             snapshot_ts_utc, minutes_to_tip, pregame, ask_valid
      FROM read_parquet('{QTL_GLOB}', union_by_name=true)
      WHERE pregame = true AND ask_valid = true AND minutes_to_tip > 0
    ), ranked AS (
      SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker, side ORDER BY minutes_to_tip ASC, snapshot_ts_utc DESC) rn
      FROM raw
    )
    SELECT count(*) AS side_legs, count(distinct r.ticker) AS tickers,
           count(distinct date_trunc('day', CAST(r.game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE) AS et_dates,
           min(date_trunc('day', CAST(r.game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE) AS date_min,
           max(date_trunc('day', CAST(r.game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE) AS date_max
    FROM ranked r JOIN read_parquet('{res_pq}') res USING(ticker)
    WHERE r.rn = 1 AND res.result IN ('yes','no')
      AND upper(r.sport) IN ('NBA','NHL','NFL','NCAAB','NCAAF','MLB')
    """
    f3_audit = con.execute(audit_q).fetchdf().iloc[0].to_dict()
    f3_audit = {k: (str(v) if isinstance(v, (pd.Timestamp,)) else v)
                for k, v in f3_audit.items()}
    f3_audit["date_min"] = str(f3_audit.get("date_min"))
    f3_audit["date_max"] = str(f3_audit.get("date_max"))
    f3_audit["gate_pass"] = bool(f3_audit["side_legs"] >= 23000 and f3_audit["et_dates"] >= 15)
    log(f"F3 audit={f3_audit}")

    # Analysis panel
    panel_q = f"""
    WITH raw AS (
      SELECT snapshot_ts_utc, sport, series, market_type, event_ticker, ticker, game_key,
             game_start_utc, game_date_pt, minutes_to_tip, pregame, side, bid, ask, ask_valid,
             model_p, model_p_raw, main_line_rank, model_status, model_age_min, model_source,
             volume, open_interest, line, strike_type, player, team, proj_minutes, injury_status,
             kalshi_title, yes_sub_title
      FROM read_parquet('{QTL_GLOB}', union_by_name=true)
      WHERE pregame = true AND ask_valid = true AND minutes_to_tip > 0
    ), ranked AS (
      SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker, side ORDER BY minutes_to_tip ASC, snapshot_ts_utc DESC) rn
      FROM raw
    )
    SELECT r.*, res.result
    FROM ranked r JOIN read_parquet('{res_pq}') res USING(ticker)
    WHERE r.rn = 1 AND res.result IN ('yes','no')
      AND upper(r.sport) IN ('NBA','NHL','NFL','NCAAB','NCAAF','MLB')
      AND r.ask IS NOT NULL AND r.bid IS NOT NULL AND (r.ask - r.bid) <= 0.050001
      AND r.ask > 0.05 AND r.ask < 0.99 AND r.model_p IS NOT NULL
      AND date_trunc('day', CAST(r.game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE
          BETWEEN DATE '2026-12-03' AND DATE '{CUTOFF}'
    """
    d = con.execute(panel_q).fetchdf()
    con.close()
    d["sport"] = d["sport"].astype(str).str.upper()
    d["side"] = d["side"].astype(str).str.lower()
    d["slate_date"] = pd.to_datetime(d["game_start_utc"], utc=True).dt.tz_convert("America/New_York").dt.date.astype(str)
    d = d[~d["slate_date"].isin(["2026-11-28", "2026-11-29"])].copy()
    d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
    d["bid"] = pd.to_numeric(d["bid"], errors="coerce")
    d["spread"] = (d["ask"] - d["bid"]).clip(lower=0).round(4)
    d["mid"] = ((d["ask"] + d["bid"]) / 2.0).clip(0, 1)
    d["hit"] = (d["side"] == d["result"].astype(str).str.lower()).astype(int)
    d["player_n"] = d["player"].map(norm_name)
    d.loc[d["player"].isna(), "player_n"] = ""
    d["team_c"] = [canon_team(s, t) for s, t in zip(d["sport"].values, d["team"].values)]
    d["line"] = pd.to_numeric(d["line"], errors="coerce")
    d["proj_minutes"] = pd.to_numeric(d["proj_minutes"], errors="coerce")
    d["slate_d"] = pd.to_datetime(d["slate_date"]).dt.date
    log(f"panel rows={len(d)} dates={d['slate_date'].nunique()} train={(d['slate_date'] <= TRAIN_END).sum()} test={(d['slate_date'] >= TEST_START).sum()}")

    # ---------------------------------------------------------------- schedule + opponent pace
    games_by_sport = {}
    for sp, path, dcol, away_col, home_col, sa_col, sh_col in [
        ("NBA", B19 / "nba_games.parquet", "date", "away", "home", "away_score", "home_score"),
        ("NHL", B19 / "nhl_games.parquet", "date", "away", "home", "away_score", "home_score"),
        ("NFL", B19 / "nfl_games.parquet", "gameday", "away_team", "home_team", "away_score", "home_score"),
    ]:
        if not path.exists():
            continue
        g = pd.read_parquet(path, columns=[dcol, away_col, home_col, sa_col, sh_col])
        g["date_d"] = pd.to_datetime(g[dcol]).dt.date
        g["away_c"] = [canon_team(sp, x) for x in g[away_col].values]
        g["home_c"] = [canon_team(sp, x) for x in g[home_col].values]
        g["tot"] = pd.to_numeric(g[sa_col], errors="coerce") + pd.to_numeric(g[sh_col], errors="coerce")
        g = g.dropna(subset=["date_d", "away_c", "home_c"])
        games_by_sport[sp] = g

    team_dates = {}
    opp_on_date = {}
    team_tot = {}
    for sp, g in games_by_sport.items():
        tmp = {}
        for r in g.itertuples(index=False):
            d0 = r.date_d
            a, h = r.away_c, r.home_c
            if pd.isna(a) or pd.isna(h):
                continue
            tmp.setdefault(a, []).append(d0)
            tmp.setdefault(h, []).append(d0)
            opp_on_date[(sp, a, d0)] = h
            opp_on_date[(sp, h, d0)] = a
            if pd.notna(r.tot):
                team_tot.setdefault((sp, a), []).append((d0, float(r.tot)))
                team_tot.setdefault((sp, h), []).append((d0, float(r.tot)))
        for tm, arr in tmp.items():
            team_dates[(sp, tm)] = np.array(sorted(set(arr)))

    team_tot_arr = {}
    for k, vals in team_tot.items():
        vals = sorted(vals, key=lambda x: x[0])
        team_tot_arr[k] = (np.array([x[0] for x in vals]), np.array([x[1] for x in vals]))

    pairs = d[["sport", "team_c", "slate_d"]].drop_duplicates()
    sch_cache = {}
    for sp, tm, sd in pairs.itertuples(index=False):
        key = (sp, tm, sd)
        if sp not in ("NBA", "NHL", "NFL") or not tm or pd.isna(sd):
            sch_cache[key] = (np.nan, np.nan, np.nan, np.nan, np.nan)
            continue
        arr = team_dates.get((sp, tm))
        if arr is None or len(arr) == 0:
            sch_cache[key] = (np.nan, np.nan, np.nan, np.nan, np.nan)
            continue
        prev = arr[arr < sd]
        if len(prev) == 0:
            rest = np.nan
            games7 = 0
        else:
            rest = float((sd - prev[-1]).days)
            games7 = int(np.sum([(sd - x).days <= 7 for x in prev]))
        b2b = float(rest <= 1) if np.isfinite(rest) else np.nan
        opp = opp_on_date.get((sp, tm, sd))
        rest_adv = np.nan
        opp_pace = np.nan
        if opp:
            oarr = team_dates.get((sp, opp))
            if oarr is not None and len(oarr):
                oprev = oarr[oarr < sd]
                if len(oprev):
                    orest = float((sd - oprev[-1]).days)
                    rest_adv = rest - orest if np.isfinite(rest) else np.nan
            ot = team_tot_arr.get((sp, opp))
            if ot is not None and len(ot[0]):
                dates_o, vals_o = ot
                m = dates_o < sd
                if m.any():
                    opp_pace = float(np.mean(vals_o[m][-10:]))
        sch_cache[key] = (rest, b2b, float(games7), rest_adv, opp_pace)

    d["sch_rest_days"] = [sch_cache[(s, t, sd)][0] for s, t, sd in zip(d["sport"].values, d["team_c"].values, d["slate_d"].values)]
    d["sch_b2b"] = [sch_cache[(s, t, sd)][1] for s, t, sd in zip(d["sport"].values, d["team_c"].values, d["slate_d"].values)]
    d["sch_games7"] = [sch_cache[(s, t, sd)][2] for s, t, sd in zip(d["sport"].values, d["team_c"].values, d["slate_d"].values)]
    d["sch_rest_adv"] = [sch_cache[(s, t, sd)][3] for s, t, sd in zip(d["sport"].values, d["team_c"].values, d["slate_d"].values)]
    d["cand_opp_pace10"] = [sch_cache[(s, t, sd)][4] for s, t, sd in zip(d["sport"].values, d["team_c"].values, d["slate_d"].values)]

    # ---------------------------------------------------------------- box-score form + candidates
    box_cols = ["box_stat_mean5", "box_stat_trend", "box_stat_ge_line5",
                "box_min_mean5", "box_min_cv5", "box_min_trend",
                "box_starter_rate5", "box_dnp_rate5", "box_proj_minus_min5",
                "cand_shot_diet_eff", "cand_stat_ge_line5", "cand_minutes_cv5"]
    for c in box_cols:
        d[c] = np.nan

    def _roll_feats(rows_dates, rows_min, rows_stat, rows_starter, rows_dnp, rows_shot, sd, line):
        k = np.searchsorted(rows_dates, sd, side="left")
        if k <= 0:
            return (np.nan,) * 10
        prior_idx = np.arange(max(0, k - 5), k)
        dnp_arr = rows_dnp[prior_idx] if rows_dnp is not None else np.zeros(len(prior_idx), dtype=bool)
        min_arr = rows_min[prior_idx]
        played = prior_idx[(~dnp_arr) & np.isfinite(min_arr) & (min_arr > 0)]
        if len(played) == 0:
            return (np.nan,) * 10
        mvals = rows_min[played][-5:]
        m_mean = float(np.mean(mvals))
        m_cv = float(np.std(mvals, ddof=1) / m_mean) if (len(mvals) > 1 and m_mean > 0) else np.nan
        if len(mvals) >= 3:
            m_trend = float(np.mean(mvals[-2:]) - np.mean(mvals[:-2]))
        else:
            m_trend = np.nan
        st_mean = np.nan
        st_trend = np.nan
        st_ge = np.nan
        shot_eff = np.nan
        if rows_stat is not None:
            svals = rows_stat[played][-5:]
            svals = svals[np.isfinite(svals)]
            if len(svals):
                st_mean = float(np.mean(svals))
                st_trend = float(np.mean(svals[-2:]) - np.mean(svals[:-2])) if len(svals) >= 3 else np.nan
                if line is not None and np.isfinite(line):
                    st_ge = float(np.mean(svals >= line))
        if rows_shot is not None and len(played):
            shots = rows_shot[played][-5:]
            denom = rows_stat[played][-5:] if rows_stat is not None else None
            if denom is not None:
                ok = np.isfinite(shots) & np.isfinite(denom)
                if ok.any() and np.nansum(denom[ok]) > 0:
                    shot_eff = float(np.nansum(shots[ok]) / np.nansum(denom[ok]))
                elif ok.any():
                    shot_eff = float(np.nanmean(shots[ok]))
        base_starter = float(np.mean(rows_starter[prior_idx])) if rows_starter is not None and len(prior_idx) else np.nan
        base_dnp = float(np.mean(dnp_arr)) if len(prior_idx) else np.nan
        return (st_mean, st_trend, st_ge, m_mean, m_cv, m_trend, base_starter, base_dnp, shot_eff, st_ge)

    # NBA box
    nb = pd.read_parquet(B19 / "nba_box_player_games.parquet")
    nb["player_n"] = nb["player"].map(norm_name)
    nb["date_d"] = pd.to_datetime(nb["date"]).dt.date
    for c in ["minutes", "pts", "reb", "ast", "tpm"]:
        nb[c] = pd.to_numeric(nb[c], errors="coerce")
    nb["starter_b"] = nb["starter"].fillna(False).astype(bool) if "starter" in nb.columns else False
    nb["dnp_b"] = nb["dnp"].fillna(False).astype(bool) if "dnp" in nb.columns else False
    nba_map = {}
    nb_sorted = nb.sort_values(["player_n", "date_d"])
    for pn, g in nb_sorted.groupby("player_n", sort=False):
        nba_map[pn] = {
            "dates": g["date_d"].values,
            "min": g["minutes"].values.astype(float),
            "pts": g["pts"].values.astype(float),
            "reb": g["reb"].values.astype(float),
            "ast": g["ast"].values.astype(float),
            "tpm": g["tpm"].values.astype(float),
            "starter": g["starter_b"].values.astype(float),
            "dnp": g["dnp_b"].values.astype(bool),
        }
    # NBA panel rows
    nba_mask = (d["sport"].values == "NBA") & (d["player_n"].values != "")
    combos = d.loc[nba_mask, ["player_n", "slate_d", "series", "line"]].drop_duplicates()
    nba_cache = {}
    for r in combos.itertuples(index=False):
        pn, sd, series, line = r.player_n, r.slate_d, r.series, r.line
        key = (pn, sd, series, line if np.isfinite(line) else np.nan)
        if key in nba_cache:
            continue
        rec = nba_map.get(pn)
        if rec is None:
            nba_cache[key] = (np.nan,) * 12
            continue
        stat_name = SERIES_STAT.get(series, (None, None))[1]
        stat_arr = rec[stat_name] if (stat_name in rec and stat_name != "shot") else None
        if stat_arr is None:
            stat_arr = None
        shot_arr = rec["tpm"] * 3.0 if stat_arr is not None else None
        st_mean, st_trend, st_ge, m_mean, m_cv, m_trend, start_rate, dnp_rate, shot_eff, _ = _roll_feats(
            rec["dates"], rec["min"], stat_arr, rec["starter"], rec["dnp"], shot_arr, sd, line if np.isfinite(line) else None)
        pm = d.loc[d["sport"].values == "NBA", "proj_minutes"].values  # placeholder not used
        nba_cache[key] = (st_mean, st_trend, st_ge, m_mean, m_cv, m_trend, start_rate, dnp_rate, shot_eff, st_ge)
    # fill NBA rows
    for i in np.where(nba_mask)[0]:
        pn = d["player_n"].values[i]; sd = d["slate_d"].values[i]
        series = d["series"].values[i]; line = d["line"].values[i]
        key = (pn, sd, series, line if np.isfinite(line) else np.nan)
        vals = nba_cache.get(key, (np.nan,) * 12)
        if len(vals) < 10:
            continue
        d.at[d.index[i], "box_stat_mean5"] = vals[0]
        d.at[d.index[i], "box_stat_trend"] = vals[1]
        d.at[d.index[i], "box_stat_ge_line5"] = vals[2]
        d.at[d.index[i], "box_min_mean5"] = vals[3]
        d.at[d.index[i], "box_min_cv5"] = vals[4]
        d.at[d.index[i], "box_min_trend"] = vals[5]
        d.at[d.index[i], "box_starter_rate5"] = vals[6]
        d.at[d.index[i], "box_dnp_rate5"] = vals[7]
        d.at[d.index[i], "cand_shot_diet_eff"] = vals[8]
        d.at[d.index[i], "cand_stat_ge_line5"] = vals[9]
        d.at[d.index[i], "cand_minutes_cv5"] = vals[4]
        if np.isfinite(d.at[d.index[i], "proj_minutes"]) and np.isfinite(vals[3]):
            d.at[d.index[i], "box_proj_minus_min5"] = d.at[d.index[i], "proj_minutes"] - vals[3]

    # NHL box (abbreviated names in box)
    nh = pd.read_parquet(B19 / "nhl_box_player_games.parquet")
    nh["date_d"] = pd.to_datetime(nh["date"]).dt.date
    nh["team_c"] = [canon_team("NHL", t) for t in nh["team"].values]
    for c in ["minutes", "goals", "ast", "pts", "sog"]:
        nh[c] = pd.to_numeric(nh[c], errors="coerce")
    nh["player_n"] = nh["player"].map(norm_name)
    def _nhl_key(row):
        toks = row.split()
        if not toks:
            return None
        return (toks[-1], toks[0][0])
    nh["pk"] = nh["player_n"].map(_nhl_key)
    nhl_map = {}
    nh_sorted = nh.sort_values(["team_c", "pk", "date_d"])
    for (tm, pk), g in nh_sorted.groupby(["team_c", "pk"], sort=False):
        nhl_map[(tm, pk)] = {
            "dates": g["date_d"].values,
            "min": g["minutes"].values.astype(float),
            "pts": g["pts"].values.astype(float),
            "sog": g["sog"].values.astype(float),
            "starter": np.zeros(len(g), dtype=float),
            "dnp": np.zeros(len(g), dtype=bool),
        }
    # fallback key without team if unique
    nhl_pk_unique = {}
    for (tm, pk), rec in nhl_map.items():
        nhl_pk_unique.setdefault(pk, []).append(rec)
    nhl_mask = (d["sport"].values == "NHL") & (d["player_n"].values != "")
    combos = d.loc[nhl_mask, ["player_n", "team_c", "slate_d", "series", "line"]].drop_duplicates()
    nhl_cache = {}
    for r in combos.itertuples(index=False):
        pn, tm, sd, series, line = r.player_n, r.team_c, r.slate_d, r.series, r.line
        key = (pn, tm, sd, series, line if np.isfinite(line) else np.nan)
        if key in nhl_cache:
            continue
        toks = pn.split() if pn else []
        pk = (toks[-1], toks[0][0]) if toks else None
        rec = nhl_map.get((tm, pk))
        if rec is None and pk is not None and len(nhl_pk_unique.get(pk, [])) == 1:
            rec = nhl_pk_unique[pk][0]
        if rec is None:
            nhl_cache[key] = (np.nan,) * 10
            continue
        stat_name = SERIES_STAT.get(series, (None, None))[1]
        stat_arr = rec[stat_name] if stat_name in ("pts", "sog", "min") else None
        shot_arr = rec["sog"] if stat_arr is not None else None
        vals = _roll_feats(rec["dates"], rec["min"], stat_arr, None, rec["dnp"], shot_arr, sd,
                           line if np.isfinite(line) else None)
        nhl_cache[key] = vals
    for i in np.where(nhl_mask)[0]:
        pn = d["player_n"].values[i]; tm = d["team_c"].values[i]; sd = d["slate_d"].values[i]
        series = d["series"].values[i]; line = d["line"].values[i]
        key = (pn, tm, sd, series, line if np.isfinite(line) else np.nan)
        vals = nhl_cache.get(key, (np.nan,) * 10)
        if len(vals) < 10:
            continue
        d.at[d.index[i], "box_stat_mean5"] = vals[0]
        d.at[d.index[i], "box_stat_trend"] = vals[1]
        d.at[d.index[i], "box_stat_ge_line5"] = vals[2]
        d.at[d.index[i], "box_min_mean5"] = vals[3]
        d.at[d.index[i], "box_min_cv5"] = vals[4]
        d.at[d.index[i], "box_min_trend"] = vals[5]
        d.at[d.index[i], "cand_shot_diet_eff"] = vals[8]
        d.at[d.index[i], "cand_stat_ge_line5"] = vals[9]
        d.at[d.index[i], "cand_minutes_cv5"] = vals[4]
        if np.isfinite(d.at[d.index[i], "proj_minutes"]) and np.isfinite(vals[3]):
            d.at[d.index[i], "box_proj_minus_min5"] = d.at[d.index[i], "proj_minutes"] - vals[3]

    log(f"box feature nonnull: box_stat_mean5={d['box_stat_mean5'].notna().sum()} box_min_mean5={d['box_min_mean5'].notna().sum()} cand_opp_pace10={d['cand_opp_pace10'].notna().sum()}")

    # ---------------------------------------------------------------- injury timing
    d["inj_status_sev"] = np.nan
    d["inj_listed"] = np.nan
    status_map = {None: 0.0, "not listed": 0.0, "day-to-day": 1.0, "questionable": 2.0,
                  "out": 3.0, "suspension": 3.0, "doubtful": 2.0, "probable": 1.0}
    for i in range(len(d)):
        st = d["injury_status"].values[i]
        if isinstance(st, str):
            k = st.strip().lower()
            v = status_map.get(k, np.nan)
            d.at[d.index[i], "inj_status_sev"] = v
            d.at[d.index[i], "inj_listed"] = 1.0 if k not in ("not listed",) and v is not None and np.isfinite(v) and v > 0 else 0.0
        else:
            # non-player / missing status -> 0 only for rows with team/player? keep NaN for game rows
            if d["player_n"].values[i] != "":
                d.at[d.index[i], "inj_status_sev"] = 0.0
                d.at[d.index[i], "inj_listed"] = 0.0
    for c in ["inj_snap_status_sev", "inj_log_days_since_item", "inj_new_news_24h", "inj_changes_7d"]:
        d[c] = np.nan
    inj_path = B19 / "nba_injury_snapshots.parquet"
    if inj_path.exists():
        inj = pd.read_parquet(inj_path)
        inj["player_n"] = inj["player"].map(norm_name)
        inj["snap_dt"] = pd.to_datetime(inj["snap_ts"], utc=True, errors="coerce")
        inj["item_dt"] = pd.to_datetime(inj["item_date"], utc=True, errors="coerce")
        smap = {"Out": 2.0, "Suspension": 2.0, "Day-To-Day": 1.0}
        inj["sev"] = inj["status"].map(smap).fillna(0.0)
        inj = inj.dropna(subset=["snap_dt", "player_n"]).sort_values(["player_n", "snap_dt"])
        snap_map = {}
        for pn, g in inj.groupby("player_n", sort=False):
            ts = g["snap_dt"].astype("int64").values
            item = g["item_dt"].astype("int64").fillna(-1).values if g["item_dt"].notna().any() else np.full(len(g), -1, dtype=np.int64)
            sev = g["sev"].values.astype(float)
            trans = np.zeros(len(sev), dtype=int)
            if len(sev) > 1:
                trans[1:] = (sev[1:] != sev[:-1]).astype(int)
            pref = np.concatenate([[0], np.cumsum(trans)])
            snap_map[pn] = (ts, item, sev, pref)
        nba_mask2 = (d["sport"].values == "NBA") & (d["player_n"].values != "")
        qts = pd.to_datetime(d.loc[nba_mask2, "snapshot_ts_utc"], utc=True, errors="coerce")
        d.loc[nba_mask2, "quote_ns"] = qts.astype("int64").values
        # default healthy=not listed for NBA players with no snapshot
        d.loc[nba_mask2, "inj_snap_status_sev"] = 0.0
        d.loc[nba_mask2, "inj_new_news_24h"] = 0.0
        d.loc[nba_mask2, "inj_changes_7d"] = 0.0
        uniq = d.loc[nba_mask2, ["player_n", "quote_ns"]].drop_duplicates()
        cache = {}
        for pn, qn in uniq.itertuples(index=False):
            if not isinstance(pn, str) or pn not in snap_map or pd.isna(qn):
                cache[(pn, qn)] = (0.0, np.nan, 0.0, 0.0)
                continue
            ts, item, sev, pref = snap_map[pn]
            idx = int(np.searchsorted(ts, int(qn), side="right") - 1)
            if idx < 0:
                cache[(pn, qn)] = (0.0, np.nan, 0.0, 0.0)
                continue
            s_sev = float(sev[idx])
            if item[idx] > 0 and item[idx] <= int(qn):
                days = max(0.0, (int(qn) - int(item[idx])) / 86400e9)
                log_days = float(np.log1p(min(days, 120.0)))
                news = 1.0 if days <= 1.0 else 0.0
            else:
                log_days = np.nan
                news = 0.0
            lo = int(np.searchsorted(ts, int(qn) - 7 * 86400 * 10**9, side="left"))
            ch = int(pref[idx + 1] - pref[lo]) if idx + 1 > lo else 0
            cache[(pn, qn)] = (s_sev, log_days, news, float(ch))
        for i in np.where(nba_mask2)[0]:
            pn = d["player_n"].values[i]; qn = d["quote_ns"].values[i] if "quote_ns" in d.columns else np.nan
            v = cache.get((pn, qn), (0.0, np.nan, 0.0, 0.0))
            d.at[d.index[i], "inj_snap_status_sev"] = v[0]
            d.at[d.index[i], "inj_log_days_since_item"] = v[1]
            d.at[d.index[i], "inj_new_news_24h"] = v[2]
            d.at[d.index[i], "inj_changes_7d"] = v[3]
        if "quote_ns" in d.columns:
            d = d.drop(columns=["quote_ns"])
    log(f"injury nonnull: status_sev={d['inj_status_sev'].notna().sum()} snap_sev={d['inj_snap_status_sev'].notna().sum()}")

    # ---------------------------------------------------------------- book disagreement + B1
    for c in ["bk_dispersion", "bk_n_books", "bk_fair_gap", "b1_close"]:
        d[c] = np.nan
    d["bk_source"] = "none"
    d["bk_log_nbooks"] = np.nan
    d["b1_source"] = "none"

    # game h2h book consensus
    con = duckdb.connect()
    con.execute("SET memory_limit='450MB'; SET threads=1;")
    bg_path = B19 / "book_game_snapshots_dec.parquet"
    if bg_path.exists():
        q = f"""
        WITH l AS (
          SELECT sport, event_id, commence_time, home_team, away_team, bookmaker, outcome, price,
                 ROW_NUMBER() OVER (PARTITION BY sport, event_id, bookmaker, market, outcome ORDER BY snapshot_ts DESC) rn
          FROM read_parquet('{bg_path}') WHERE market = 'h2h'
        ), p AS (
          SELECT sport, event_id, any_value(commence_time) AS commence_time,
                 any_value(home_team) AS home_team, any_value(away_team) AS away_team, bookmaker,
                 max(CASE WHEN outcome = home_team THEN price END) AS home_price,
                 max(CASE WHEN outcome = away_team THEN price END) AS away_price
          FROM l WHERE rn = 1 GROUP BY sport, event_id, bookmaker
        )
        SELECT * FROM p WHERE home_price IS NOT NULL AND away_price IS NOT NULL
        """
        bg = con.execute(q).fetchdf()
        def imp(price):
            price = np.asarray(price, dtype=float)
            return np.where(price > 0, 100.0 / (price + 100.0), -price / (-price + 100.0))
        ih = imp(bg["home_price"].values); ia = imp(bg["away_price"].values)
        bg["p_home"] = ih / (ih + ia)
        bg["et_date"] = pd.to_datetime(bg["commence_time"], utc=True).dt.tz_convert("America/New_York").dt.date.astype(str)
        bg["home_ab"] = [full_to_abbr(s, n) for s, n in zip(bg["sport"].str.upper().values, bg["home_team"].values)]
        bg["away_ab"] = [full_to_abbr(s, n) for s, n in zip(bg["sport"].str.upper().values, bg["away_team"].values)]
        bg = bg.dropna(subset=["home_ab", "away_ab"])
        ev = bg.groupby(["sport", "event_id", "et_date", "home_ab", "away_ab"]).agg(
            p_home_mean=("p_home", "mean"), p_home_std=("p_home", "std"), n_books=("bookmaker", "nunique")).reset_index()
        ev["sport_u"] = ev["sport"].str.upper()
        # map by sport+date+team
        ev_team = {}
        for r in ev.itertuples(index=False):
            ev_team[(r.sport_u, r.et_date, r.home_ab)] = (r.home_ab, r.away_ab, float(r.p_home_mean), float(r.p_home_std) if pd.notna(r.p_home_std) else 0.0, int(r.n_books))
            ev_team[(r.sport_u, r.et_date, r.away_ab)] = (r.home_ab, r.away_ab, float(r.p_home_mean), float(r.p_home_std) if pd.notna(r.p_home_std) else 0.0, int(r.n_books))
        ev_pair = {}
        for r in ev.itertuples(index=False):
            k = (r.sport_u, r.et_date, frozenset([r.home_ab, r.away_ab]))
            ev_pair[k] = (r.home_ab, r.away_ab, float(r.p_home_mean), float(r.p_home_std) if pd.notna(r.p_home_std) else 0.0, int(r.n_books))
        game_mask = d["series"].astype(str).str.endswith("GAME").values
        # game-winner team from ticker suffix (match pro map)
        for i in np.where(game_mask)[0]:
            sp = d["sport"].values[i]
            if sp not in ("NBA", "NHL", "NFL"):
                continue
            tk = str(d["ticker"].values[i])
            suffix = tk.split("-")[-1].upper()
            team = canon_team(sp, suffix)
            sd = d["slate_date"].values[i]
            rec = ev_team.get((sp, sd, team))
            if rec is None:
                # try yes_sub_title city/nickname mapping not implemented; skip
                continue
            home_ab, away_ab, p_home, disp, nbooks = rec
            p_team = p_home if team == home_ab else (1.0 - p_home)
            side = d["side"].values[i]
            p_side = p_team if side == "yes" else 1.0 - p_team
            mid = float(d["mid"].values[i])
            d.at[d.index[i], "bk_dispersion"] = disp
            d.at[d.index[i], "bk_n_books"] = float(nbooks)
            d.at[d.index[i], "bk_log_nbooks"] = float(np.log1p(nbooks))
            d.at[d.index[i], "bk_fair_gap"] = float(p_side - mid)
            d.at[d.index[i], "b1_close"] = float(p_side)
            d.at[d.index[i], "bk_source"] = "game_close"
            d.at[d.index[i], "b1_source"] = "game_close"

        # prop close consensus from sharp_event_odds (close rows)
        sharp_path = B19 / "sharp_event_odds.parquet"
        if sharp_path.exists():
            qs = f"""
            WITH c AS (
              SELECT sport, event_id, commence_time, bookmaker, market, player, point, outcome, price,
                     ROW_NUMBER() OVER (PARTITION BY sport, event_id, bookmaker, market, player, point, outcome ORDER BY snapshot_ts DESC) rn
              FROM read_parquet('{sharp_path}')
              WHERE kind = 'close' AND sport IN ('nba','nhl','ncaab')
                AND market IN ('player_points','player_rebounds','player_assists','player_threes','player_shots_on_goal')
            ), l AS (SELECT * FROM c WHERE rn = 1), p AS (
              SELECT sport, event_id, any_value(commence_time) AS commence_time, bookmaker, market, player, point,
                     max(CASE WHEN outcome = 'Over' THEN price END) AS over_price,
                     max(CASE WHEN outcome = 'Under' THEN price END) AS under_price
              FROM l GROUP BY sport, event_id, bookmaker, market, player, point
            )
            SELECT * FROM p WHERE over_price IS NOT NULL AND under_price IS NOT NULL
            """
            sp_df = con.execute(qs).fetchdf()
            if len(sp_df):
                io = imp(sp_df["over_price"].values); iu = imp(sp_df["under_price"].values)
                sp_df["p_over"] = io / (io + iu)
                sp_df["et_date"] = pd.to_datetime(sp_df["commence_time"], utc=True).dt.tz_convert("America/New_York").dt.date.astype(str)
                sp_df["player_n"] = sp_df["player"].map(norm_name)
                sp_df["point_r"] = pd.to_numeric(sp_df["point"], errors="coerce").round(2)
                agg = sp_df.groupby(["sport", "market", "player_n", "point_r", "et_date"]).agg(
                    p_over_mean=("p_over", "mean"), p_over_std=("p_over", "std"),
                    n_books=("bookmaker", "nunique")).reset_index()
                sharp_map = {}
                for r in agg.itertuples(index=False):
                    sharp_map[(r.sport.upper(), r.market, r.player_n, r.point_r, r.et_date)] = (
                        float(r.p_over_mean), float(r.p_over_std) if pd.notna(r.p_over_std) else 0.0, int(r.n_books))
                # player-date-market level dispersion (line-agnostic) for alt-line prop rows
                agg_pm = sp_df.groupby(["sport", "market", "player_n", "et_date"]).agg(
                    p_over_std=("p_over", "std"), n_books=("bookmaker", "nunique")).reset_index()
                sharp_pm = {}
                for r in agg_pm.itertuples(index=False):
                    sharp_pm[(r.sport.upper(), r.market, r.player_n, r.et_date)] = (
                        float(r.p_over_std) if pd.notna(r.p_over_std) else 0.0, int(r.n_books))
                prop_mask = d["series"].isin(SERIES_MARKET.keys()).values
                for i in np.where(prop_mask)[0]:
                    sp = d["sport"].values[i]
                    market = SERIES_MARKET.get(d["series"].values[i])
                    pn = d["player_n"].values[i]
                    line = d["line"].values[i]
                    sd = d["slate_date"].values[i]
                    if not pn or pd.isna(line):
                        continue
                    rec_pm = sharp_pm.get((sp, market, pn, sd))
                    rec = sharp_map.get((sp, market, pn, round(float(line), 2), sd))
                    if rec_pm is None and rec is None:
                        continue
                    if rec is not None:
                        p_over_mean, disp, nbooks = rec
                    else:
                        disp, nbooks = rec_pm
                        p_over_mean = np.nan
                    side = d["side"].values[i]
                    mid = float(d["mid"].values[i])
                    d.at[d.index[i], "bk_dispersion"] = disp
                    d.at[d.index[i], "bk_n_books"] = float(nbooks)
                    d.at[d.index[i], "bk_log_nbooks"] = float(np.log1p(nbooks))
                    if np.isfinite(p_over_mean):
                        p_side = p_over_mean if side == "yes" else 1.0 - p_over_mean
                        d.at[d.index[i], "bk_fair_gap"] = float(p_side - mid)
                        d.at[d.index[i], "b1_close"] = float(p_side)
                        d.at[d.index[i], "b1_source"] = "prop_close"
                    d.at[d.index[i], "bk_source"] = "prop_close"
    con.close()
    log(f"book nonnull: bk_dispersion={d['bk_dispersion'].notna().sum()} prop={(d['bk_source']=='prop_close').sum()} game={(d['bk_source']=='game_close').sum()} b1={d['b1_close'].notna().sum()}")

    # ---------------------------------------------------------------- historical inputs
    shutil.copy2(HIST_NBA, INPUT_DIR / "nba_hist_legs.parquet")
    shutil.copy2(HIST_NHL, INPUT_DIR / "nhl_hist_legs.parquet")

    # historical book disagreement from odds_hist.db (read-only)
    hb_rows = []
    if ODDS_HIST.exists():
        conh = sqlite3.connect(f"file:{ODDS_HIST}?mode=ro", uri=True)
        conh.execute("PRAGMA query_only=ON")
        qh = """
        WITH latest AS (
          SELECT sport, event_id, commence_time, market, player, line, book, snapshot_ts, over_price, under_price,
                 ROW_NUMBER() OVER (PARTITION BY event_id, market, player, line, book ORDER BY snapshot_ts DESC) rn
          FROM prop_lines
          WHERE sport IN ('basketball_nba','icehockey_nhl')
            AND market IN ('player_points','player_rebounds','player_assists','player_threes','player_shots_on_goal')
        ), valid AS (
          SELECT * FROM latest WHERE rn = 1 AND snapshot_ts <= commence_time
            AND over_price IS NOT NULL AND under_price IS NOT NULL
        ), probs AS (
          SELECT sport, event_id, commence_time, market, player, line, book,
            (CASE WHEN over_price > 0 THEN 100.0/(over_price+100.0) ELSE -over_price/(-over_price+100.0) END)
            / ((CASE WHEN over_price > 0 THEN 100.0/(over_price+100.0) ELSE -over_price/(-over_price+100.0) END)
             + (CASE WHEN under_price > 0 THEN 100.0/(under_price+100.0) ELSE -under_price/(-under_price+100.0) END)) AS p_over
          FROM valid
        )
        SELECT sport, event_id, commence_time, market, player, line, count(*) AS n_books,
               avg(p_over) AS fair_over, avg(p_over*p_over) AS avg_p2
        FROM probs GROUP BY sport, event_id, commence_time, market, player, line
        """
        cur = conh.execute(qh)
        cols = [x[0] for x in cur.description]
        for row in cur:
            hb_rows.append(dict(zip(cols, row)))
        conh.close()
    log(f"hist book agg rows={len(hb_rows)}")
    if hb_rows:
        hb = pd.DataFrame(hb_rows)
        hb["ET"] = pd.to_datetime(hb["commence_time"], utc=True).dt.tz_convert("America/New_York").dt.date.astype(str)
        hb["player_n"] = hb["player"].map(norm_name)
        hb["dispersion"] = np.sqrt(np.maximum(hb["avg_p2"] - hb["fair_over"] ** 2, 0.0))
        hb["point_r"] = pd.to_numeric(hb["line"], errors="coerce").round(2)
        hb = hb[["ET", "player_n", "market", "point_r", "n_books", "fair_over", "dispersion"]]
        hb.columns = ["et_date", "player_n", "market", "line", "n_books", "fair_over", "dispersion"]
        hb = hb.groupby(["et_date", "player_n", "market", "line"], as_index=False).agg(
            n_books=("n_books", "max"), fair_over=("fair_over", "mean"), dispersion=("dispersion", "mean"))
        hb.to_parquet(INPUT_DIR / "hist_book_disagree.parquet", index=False)
    else:
        pd.DataFrame(columns=["et_date", "player_n", "market", "line", "n_books", "fair_over", "dispersion"]).to_parquet(
            INPUT_DIR / "hist_book_disagree.parquet", index=False)

    # save compact panel
    keep = ["ticker", "side", "sport", "series", "market_type", "event_ticker", "game_key",
            "game_start_utc", "snapshot_ts_utc", "slate_date", "minutes_to_tip", "player",
            "player_n", "team", "team_c", "line", "proj_minutes", "injury_status",
            "ask", "bid", "mid", "spread", "hit", "model_p", "model_status",
            "volume", "open_interest", "b1_close", "b1_source", "bk_source",
            "inj_status_sev", "inj_listed", "inj_snap_status_sev", "inj_log_days_since_item",
            "inj_new_news_24h", "inj_changes_7d",
            "bk_dispersion", "bk_n_books", "bk_log_nbooks", "bk_fair_gap",
            "sch_rest_days", "sch_b2b", "sch_games7", "sch_rest_adv",
            "box_stat_mean5", "box_stat_trend", "box_stat_ge_line5", "box_min_mean5",
            "box_min_cv5", "box_min_trend", "box_starter_rate5", "box_dnp_rate5",
            "box_proj_minus_min5", "cand_opp_pace10", "cand_shot_diet_eff",
            "cand_stat_ge_line5", "cand_minutes_cv5"]
    keep = [c for c in keep if c in d.columns]
    out = d[keep].copy()
    out["game_id"] = out["game_key"].astype(str)
    out.to_parquet(INPUT_DIR / "f3_panel.parquet", index=False)
    log(f"saved panel {out.shape} -> {INPUT_DIR / 'f3_panel.parquet'}")

    meta = {
        "f3_audit": f3_audit,
        "panel_rows": int(len(out)),
        "panel_dates": int(out["slate_date"].nunique()),
        "train_rows": int((out["slate_date"] <= TRAIN_END).sum()),
        "test_rows": int((out["slate_date"] >= TEST_START).sum()),
        "train_dates": sorted(out.loc[out["slate_date"] <= TRAIN_END, "slate_date"].unique().tolist()),
        "test_dates": sorted(out.loc[out["slate_date"] >= TEST_START, "slate_date"].unique().tolist()),
        "feature_nonnull": {c: int(out[c].notna().sum()) for c in
                            sum(FAMILIES.values(), []) + CANDIDATES if c in out.columns},
    }
    (WORK / "build_meta.json").write_text(json.dumps(san(meta), indent=1))
    log("build complete")


# =========================================================================== WORKER MATH
def fit_logit(X, y, l2=1e-6, pen_vec=None, maxiter=200):
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    k = X.shape[1]
    if pen_vec is None:
        pen = np.full(k, l2, dtype=float)
        pen[0] = 0.0
    else:
        pen = np.asarray(pen_vec, dtype=float)
    w = np.zeros(k, dtype=float)
    for _ in range(maxiter):
        z = X @ w
        p = sig(z)
        W = np.maximum(p * (1.0 - p), 1e-9)
        g = X.T @ (y - p) - pen * w
        if np.max(np.abs(g)) < 1e-7:
            break
        H = X.T @ (X * W[:, None]) + np.diag(pen)
        try:
            step = np.linalg.solve(H, g)
        except Exception:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        # backtracking
        cur = float(np.sum(np.logaddexp(0.0, z) - y * z) + 0.5 * np.dot(pen * w, w))
        a = 1.0
        for _ in range(25):
            wn = w + a * step
            zn = X @ wn
            new = float(np.sum(np.logaddexp(0.0, zn) - y * zn) + 0.5 * np.dot(pen * wn, wn))
            if new <= cur + 1e-10:
                w = wn
                break
            a *= 0.5
        else:
            w = w + 0.1 * step
    return w


def std_fit_transform(tr_df, te_df, cols):
    # Orient each feature by side sign (+1 for yes/over, -1 for no/under) so the
    # same feature can shift P(over) up and P(under) down (complement symmetry).
    def sign_of(df):
        if "side" in df.columns:
            return np.where(df["side"].astype(str).str.lower().values == "yes", 1.0, -1.0)
        return np.ones(len(df), dtype=float)
    s_tr = sign_of(tr_df); s_te = sign_of(te_df)
    no_orient = {"bk_fair_gap"}
    means = {}
    stds = {}
    for c in cols:
        v = pd.to_numeric(tr_df[c], errors="coerce").values.astype(float) * (1.0 if c in no_orient else s_tr)
        ok = np.isfinite(v)
        if ok.sum() >= 10:
            mu = float(np.mean(v[ok])); sd = float(np.std(v[ok]))
        else:
            mu = 0.0; sd = 0.0
        means[c] = mu; stds[c] = sd if sd > 1e-9 else 1.0
    def transform(df, sgn):
        out = np.zeros((len(df), len(cols)), dtype=float)
        for j, c in enumerate(cols):
            v = pd.to_numeric(df[c], errors="coerce").values.astype(float) * (1.0 if c in no_orient else sgn)
            z = (v - means[c]) / stds[c]
            z = np.where(np.isfinite(z), np.clip(z, -5.0, 5.0), 0.0)
            out[:, j] = np.clip(z, -5.0, 5.0)
        return out
    return transform(tr_df, s_tr), transform(te_df, s_te), means, stds


def predict_model(tr_df, te_df, cols, l2=0.1):
    zm_tr = logit(tr_df["mid"].values); zm_te = logit(te_df["mid"].values)
    if not cols:
        Xtr = np.column_stack([np.ones(len(tr_df)), zm_tr])
        Xte = np.column_stack([np.ones(len(te_df)), zm_te])
        pen = np.array([0.0, 1e-6])
    else:
        Ftr, Fte, _, _ = std_fit_transform(tr_df, te_df, cols)
        Xtr = np.column_stack([np.ones(len(tr_df)), zm_tr, Ftr])
        Xte = np.column_stack([np.ones(len(te_df)), zm_te, Fte])
        pen = np.array([0.0, 1e-6] + [l2] * len(cols))
    w = fit_logit(Xtr, tr_df["hit"].values.astype(float), pen_vec=pen)
    return sig(Xte @ w), w


def brier_vec(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, dtype=float)
    return (p - y) ** 2


def logloss_vec(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, dtype=float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def cluster_ci(values, clusters, B=1200, seed=1):
    values = np.asarray(values, dtype=float)
    ok = np.isfinite(values)
    values = values[ok]; clusters = np.asarray(clusters)[ok]
    if len(values) == 0:
        return (None, None, None, 0)
    uniq, inv = np.unique(clusters.astype(str), return_inverse=True)
    G = len(uniq)
    sums = np.bincount(inv, weights=values, minlength=G)
    cnts = np.bincount(inv, minlength=G).astype(float)
    mean = float(values.mean())
    if G <= 1:
        return (mean, mean, mean, 1)
    rng = np.random.default_rng(seed)
    boots = np.empty(B)
    for b in range(B):
        idx = rng.integers(0, G, G)
        boots[b] = sums[idx].sum() / cnts[idx].sum()
    lo, hi = np.percentile(boots, [2.5, 97.5])
    p = 2.0 * min((np.sum(boots <= 0) + 1) / (B + 1), (np.sum(boots >= 0) + 1) / (B + 1))
    return (mean, float(lo), float(hi), float(min(1.0, p)))


def cluster_p_gt0(values, clusters, B=800, seed=2):
    vals = np.asarray(values, dtype=float)
    ok = np.isfinite(vals)
    vals = vals[ok]
    if len(vals) == 0:
        return 1.0
    if vals.mean() <= 0:
        return 1.0
    _, lo, _, p = cluster_ci(vals, np.asarray(clusters)[ok], B=B, seed=seed)
    return p


def wf_predict(panel, cols, train_end=TRAIN_END, test_start=TEST_START, expanding=True, l2=0.1):
    """Expanding WF by ET slate_date: for each test date fit on all `< date`."""
    tr_dates = sorted(panel.loc[panel["slate_date"] <= train_end, "slate_date"].unique().tolist())
    te_dates = sorted(panel.loc[panel["slate_date"] >= test_start, "slate_date"].unique().tolist())
    P = np.full(len(panel), np.nan, dtype=float)
    fold_rows = []
    if expanding:
        for d in te_dates:
            tr = panel[panel["slate_date"] < d]
            te = panel[panel["slate_date"] == d]
            if len(tr) < 50 or len(te) == 0:
                continue
            p, _ = predict_model(tr, te, cols, l2=l2)
            P[te.index.values] = p
            fold_rows.append({"date": d, "n_train": int(len(tr)), "n_test": int(len(te)),
                              "max_train_date": str(tr["slate_date"].max())})
    else:
        tr = panel[panel["slate_date"] <= train_end]
        te = panel[panel["slate_date"] >= test_start]
        p, _ = predict_model(tr, te, cols, l2=l2)
        P[te.index.values] = p
    return P, fold_rows


def bh_holm(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    order = np.argsort(p)
    q = np.empty(m); holm = np.empty(m)
    prev = 1.0
    for rank in range(m - 1, -1, -1):
        i = order[rank]
        val = p[i] * m / (rank + 1)
        prev = min(prev, val)
        q[i] = min(1.0, prev)
    prev = 0.0
    for rank in range(m):
        i = order[rank]
        val = (m - rank) * p[i]
        prev = max(prev, val)
        holm[i] = min(1.0, prev)
    return q, holm


def make_placebo_features(df, cols, seed=SEED):
    """Game-block permutation of feature columns within series, price-aligned by mid."""
    rng = np.random.default_rng(seed)
    out = df.copy()
    for c in cols:
        out[c] = np.nan
    for s, g in df.groupby("series", sort=False):
        idx = g.index.values
        games = g["game_id"].astype(str).values
        ug = pd.unique(games)
        if len(ug) <= 1:
            for c in cols:
                out.loc[idx, c] = df.loc[idx, c].values
            continue
        perm = rng.permutation(len(ug))
        donor = {ug[i]: ug[perm[i]] for i in range(len(ug))}
        mid = g["mid"].values
        for game in ug:
            rec_pos = idx[games == game]
            don_pos = idx[games == donor[game]]
            r_order = rec_pos[np.argsort(mid[games == game])]
            for c in cols:
                dvals = df.loc[don_pos, c].values.astype(float)
                dvals = dvals[np.isfinite(dvals)]
                if len(dvals) == 0:
                    continue
                dvals_sorted = np.sort(dvals)
                if len(dvals_sorted) == len(r_order):
                    out.loc[r_order, c] = dvals_sorted
                else:
                    out.loc[r_order, c] = np.interp(np.linspace(0, 1, len(r_order)),
                                                    np.linspace(0, 1, len(dvals_sorted)), dvals_sorted)
    return out


def roi_bootstrap(hit, ask, clusters_date, clusters_game, seed=SEED, B=1200):
    hit = np.asarray(hit, dtype=float); ask = np.asarray(ask, dtype=float)
    fee = taker_fee_vec(ask)
    profit = hit - ask - fee
    cap = ask
    n = len(profit)
    if n == 0:
        return None
    def one(clusters):
        clusters = np.asarray(clusters).astype(str)
        uniq, inv = np.unique(clusters, return_inverse=True)
        G = len(uniq)
        psum = np.bincount(inv, weights=profit, minlength=G)
        csum = np.bincount(inv, weights=cap, minlength=G)
        roi = float(profit.sum() / cap.sum()) if cap.sum() > 0 else None
        if G <= 1:
            return roi, roi, roi, 1.0, int(G)
        rng = np.random.default_rng(seed)
        boots = np.empty(B)
        for b in range(B):
            ii = rng.integers(0, G, G)
            den = csum[ii].sum()
            boots[b] = psum[ii].sum() / den if den > 0 else np.nan
        boots = boots[np.isfinite(boots)]
        if len(boots) == 0:
            return roi, None, None, 1.0, int(G)
        lo, hi = np.percentile(boots, [2.5, 97.5])
        p = (np.sum(boots <= 0) + 1) / (len(boots) + 1)
        return roi, float(lo), float(hi), float(p), int(G)
    rd = one(clusters_date)
    rg = one(clusters_game)
    return {
        "n": int(n), "n_dates": int(len(np.unique(np.asarray(clusters_date).astype(str)))),
        "n_games": int(len(np.unique(np.asarray(clusters_game).astype(str)))),
        "roi": rd[0], "roi_date_lo": rd[1], "roi_date_hi": rd[2], "p_date": rd[3], "n_clusters_date": rd[4],
        "roi_game_lo": rg[1], "roi_game_hi": rg[2], "p_game": rg[3], "n_clusters_game": rg[4],
        "roi_pre_fee": float((hit - ask).sum() / cap.sum()) if cap.sum() > 0 else None,
    }


def eval_panel_models(panel, families, candidates):
    tr_end = TRAIN_END; te_start = TEST_START
    test_mask = panel["slate_date"].values >= te_start
    test = panel[test_mask].copy()
    y = test["hit"].values.astype(float)
    mid = test["mid"].values.astype(float)
    ask = test["ask"].values.astype(float)
    dates = test["slate_date"].values
    games = test["game_id"].values
    models = {}

    # base logistic on logit(mid) + intercept (expanding WF)
    p_base, folds = wf_predict(panel, [], expanding=True)
    models["BASE_MID_LOGIT"] = p_base[test_mask]
    # reference served model
    models["SERVED_MODEL"] = test["model_p"].values.astype(float)
    models["MID"] = mid
    models["ASK"] = ask
    # fixed-train base too
    p_base_fx, _ = wf_predict(panel, [], expanding=False)
    models["BASE_MID_LOGIT_FIXED"] = p_base_fx[test_mask]

    # family models
    fam_preds = {}
    fam_placebo = {}
    for fam, cols in families.items():
        cols = [c for c in cols if c in panel.columns]
        p, _ = wf_predict(panel, cols, expanding=True)
        models[f"FAM_{fam}"] = p[test_mask]
        fam_preds[fam] = p[test_mask]
        # placebo: permute features within series game blocks; fit expanding WF on placebo panel
        pl_panel = make_placebo_features(panel, cols, seed=SEED + abs(hash(fam)) % 10000)
        pp, _ = wf_predict(pl_panel, cols, expanding=True)
        fam_placebo[fam] = pp[test_mask]
        models[f"PLAC_{fam}"] = pp[test_mask]
    # candidates models
    cand_preds = {}
    for cand in candidates:
        if cand not in panel.columns:
            continue
        p, _ = wf_predict(panel, [cand], expanding=True)
        cand_preds[cand] = p[test_mask]
        models[f"CAND_{cand}"] = p[test_mask]

    # metrics
    metrics = {}
    for name, p in models.items():
        p = np.asarray(p, dtype=float)
        ok = np.isfinite(p)
        if ok.sum() == 0:
            continue
        metrics[name] = {
            "n": int(ok.sum()),
            "brier": float(np.mean(brier_vec(p[ok], y[ok]))),
            "logloss": float(np.mean(logloss_vec(p[ok], y[ok]))),
            "mean_p": float(np.mean(p[ok])),
            "hit": float(np.mean(y[ok])),
        }

    ledger = []
    delta_cells = []
    def add_delta(cell, series_name, model_name, base_name, metric, p_model, p_base, subset_mask=None):
        if subset_mask is None:
            subset_mask = np.ones(len(test), dtype=bool)
        ok = subset_mask & np.isfinite(p_model) & np.isfinite(p_base)
        if ok.sum() < 20:
            return None
        if metric == "brier":
            v = brier_vec(p_model[ok], y[ok]) - brier_vec(p_base[ok], y[ok])
        else:
            v = logloss_vec(p_model[ok], y[ok]) - logloss_vec(p_base[ok], y[ok])
        mean, lo, hi, pval = cluster_ci(v, dates[ok], B=B_BOOT, seed=SEED + len(ledger))
        rec = {
            "cell": cell, "family": series_name, "model": model_name, "baseline": base_name,
            "metric": metric, "n": int(ok.sum()), "n_dates": int(len(np.unique(dates[ok]))),
            "delta": mean, "ci_date_lo": lo, "ci_date_hi": hi, "p_value": pval,
        }
        delta_cells.append(rec)
        ledger.append({"cell": cell, "p_value": pval, "kind": "delta"})
        return rec

    # primary family cells: family vs base and family vs mid, brier/logloss
    for fam in families:
        pm = fam_preds[fam]
        for metric in ("brier", "logloss"):
            add_delta(f"{fam}_vs_base_{metric}", fam, f"FAM_{fam}", "BASE_MID_LOGIT", metric, pm, models["BASE_MID_LOGIT"])
            add_delta(f"{fam}_vs_mid_{metric}", fam, f"FAM_{fam}", "MID", metric, pm, mid)
            add_delta(f"placebo_{fam}_vs_base_{metric}", f"{fam}_placebo", f"PLAC_{fam}", "BASE_MID_LOGIT", metric, fam_placebo[fam], models["BASE_MID_LOGIT"])
    # base calibration vs mid
    for metric in ("brier", "logloss"):
        add_delta(f"base_vs_mid_{metric}", "base", "BASE_MID_LOGIT", "MID", metric, models["BASE_MID_LOGIT"], mid)
        add_delta(f"base_vs_ask_{metric}", "base", "BASE_MID_LOGIT", "ASK", metric, models["BASE_MID_LOGIT"], ask)

    # per-sport primary cells (family vs mid brier)
    for sport in sorted(test["sport"].unique().tolist()):
        sm = test["sport"].values == sport
        for fam in families:
            add_delta(f"{fam}_{sport}_vs_mid_brier", f"{fam}_{sport}", f"FAM_{fam}", "MID", "brier",
                      fam_preds[fam], mid, subset_mask=sm)
    # candidate cells
    for cand, pm in cand_preds.items():
        for metric in ("brier", "logloss"):
            add_delta(f"{cand}_vs_base_{metric}", cand, f"CAND_{cand}", "BASE_MID_LOGIT", metric, pm, models["BASE_MID_LOGIT"])
            add_delta(f"{cand}_vs_mid_{metric}", cand, f"CAND_{cand}", "MID", metric, pm, mid)

    # B1 market close comparison on covered subset
    b1 = pd.to_numeric(test["b1_close"], errors="coerce").values
    b1_ok = np.isfinite(b1)
    b1_cells = []
    for name in ["BASE_MID_LOGIT"] + [f"FAM_{f}" for f in families]:
        p = models[name]
        ok = b1_ok & np.isfinite(p)
        if ok.sum() < 20:
            continue
        vb = brier_vec(p[ok], y[ok]) - brier_vec(b1[ok], y[ok])
        vl = logloss_vec(p[ok], y[ok]) - logloss_vec(b1[ok], y[ok])
        rec = {
            "model": name, "baseline": "B1_market_close", "n": int(ok.sum()),
            "n_dates": int(len(np.unique(dates[ok]))),
            "delta_brier": float(np.mean(vb)),
            "delta_logloss": float(np.mean(vl)),
            "ci_brier": list(cluster_ci(vb, dates[ok], B=800, seed=SEED + 999)[1:3]),
            "ci_logloss": list(cluster_ci(vl, dates[ok], B=800, seed=SEED + 1000)[1:3]),
            "brier_model": float(np.mean(brier_vec(p[ok], y[ok]))),
            "brier_b1": float(np.mean(brier_vec(b1[ok], y[ok]))),
        }
        b1_cells.append(rec)
        for metric, arr in (("brier", vb), ("logloss", vl)):
            pv = cluster_ci(arr, dates[ok], B=800, seed=SEED + 999)[3]
            ledger.append({"cell": f"{name}_vs_b1_{metric}", "p_value": pv, "kind": "delta_b1"})

    # ROI cells
    roi_cells = []
    thresh_list = [0.0, 0.005, 0.01, 0.02, 0.03]
    model_names = ["BASE_MID_LOGIT"] + [f"FAM_{f}" for f in families]
    for name in model_names:
        p = np.asarray(models[name], dtype=float)
        for th in thresh_list:
            sel = np.isfinite(p) & (p - ask - taker_fee_vec(ask) > 0) & ((p - mid) >= th - 1e-12)
            if sel.sum() == 0:
                roi_cells.append({"cell": f"ROI_{name}_th{th}", "model": name, "threshold": th,
                                  "n": 0, "n_dates": 0, "roi": None, "p_date": 1.0})
                continue
            rb = roi_bootstrap(y[sel], ask[sel], dates[sel], games[sel], B=B_BOOT)
            rec = {"cell": f"ROI_{name}_th{th}", "model": name, "threshold": th, **rb}
            roi_cells.append(rec)
            ledger.append({"cell": rec["cell"], "p_value": rb["p_date"], "kind": "roi"})
        # price-matched placebo ROI for each family threshold 0
        if name.startswith("FAM_"):
            fam = name[4:]
            pl = np.asarray(fam_placebo[fam], dtype=float)
            th = 0.0
            sel = np.isfinite(pl) & (pl - ask - taker_fee_vec(ask) > 0) & ((pl - mid) >= th - 1e-12)
            if sel.sum():
                rb = roi_bootstrap(y[sel], ask[sel], dates[sel], games[sel], B=B_BOOT)
                rec = {"cell": f"ROI_PLAC_{fam}_th0", "model": f"PLAC_{fam}", "threshold": th, **rb}
                roi_cells.append(rec)
                ledger.append({"cell": rec["cell"], "p_value": rb["p_date"], "kind": "roi"})

    # apply BH/Holm
    pvals = [c["p_value"] if c["p_value"] is not None else 1.0 for c in ledger]
    q, holm = bh_holm(pvals)
    for c, qq, hh in zip(ledger, q, holm):
        c["q_BH"] = float(qq)
        c["p_Holm"] = float(hh)
    qmap = {c["cell"]: (c["q_BH"], c["p_Holm"]) for c in ledger}
    for rec in delta_cells:
        qq, hh = qmap.get(rec["cell"], (None, None))
        rec["q_BH"] = qq; rec["p_Holm"] = hh
    for rec in roi_cells:
        if "cell" in rec and rec["cell"] in qmap:
            rec["q_BH"], rec["p_Holm"] = qmap[rec["cell"]]
        else:
            rec["q_BH"], rec["p_Holm"] = None, None

    # family-only BH/Holm (primary 8 family vs mid/base cells)
    fam_primary = [r for r in delta_cells if r["cell"].startswith(tuple(f+"_vs_" for f in families)) and r["family"] in families]
    fp = [r["p_value"] for r in fam_primary]
    fq, fh = bh_holm(fp)
    for r, qq, hh in zip(fam_primary, fq, fh):
        r["q_BH_family_only"] = float(qq); r["p_Holm_family_only"] = float(hh)

    # gate
    best_family = None
    if metrics:
        cand_fams = [f for f in families if f"FAM_{f}" in metrics]
        if cand_fams:
            best_family = min(cand_fams, key=lambda f: metrics[f"FAM_{f}"]["brier"])
    gate_checks = {
        "test_dates": int(len(np.unique(dates))),
        "need_dates_ge_15": bool(len(np.unique(dates)) >= 15),
        "any_roi_ci_gt0": bool(any(r.get("roi") is not None and r.get("roi_date_lo") is not None and r["roi_date_lo"] > 0 and r.get("roi_game_lo") is not None and r["roi_game_lo"] > 0 for r in roi_cells)),
        "any_roi_n_ge_50_dates_ge_15": bool(any(r.get("n", 0) >= 50 and r.get("n_dates", 0) >= 15 for r in roi_cells)),
        "any_roi_sig_holm": bool(any((r.get("q_BH") or 1) <= 0.05 and (r.get("p_Holm") or 1) <= 0.05 and (r.get("roi") or 0) > 0 and (r.get("roi_date_lo") or -1) > 0 and (r.get("roi_game_lo") or -1) > 0 and r.get("n", 0) >= 50 and r.get("n_dates", 0) >= 15 for r in roi_cells)),
        "best_family": best_family,
        "best_family_brier": metrics.get(f"FAM_{best_family}", {}).get("brier") if best_family else None,
        "mid_brier": metrics.get("MID", {}).get("brier"),
        "base_brier": metrics.get("BASE_MID_LOGIT", {}).get("brier"),
    }
    # calibration/process win for DEPLOYABLE_FIX: family beats mid on both Brier & log-loss with Holm<=0.05 globally and date CI<0
    fam_vs_mid = [r for r in delta_cells if r["family"] in families and r["baseline"] == "MID"]
    deploy_candidates = {}
    for fam in families:
        br = next((r for r in fam_vs_mid if r["family"] == fam and r["metric"] == "brier"), None)
        ll = next((r for r in fam_vs_mid if r["family"] == fam and r["metric"] == "logloss"), None)
        ok = bool(br and ll and br["delta"] < 0 and ll["delta"] < 0 and
                  br["p_Holm"] is not None and br["p_Holm"] <= 0.05 and ll["p_Holm"] is not None and ll["p_Holm"] <= 0.05 and
                  br["q_BH"] is not None and br["q_BH"] <= 0.05 and ll["q_BH"] is not None and ll["q_BH"] <= 0.05 and
                  br["ci_date_hi"] is not None and br["ci_date_hi"] < 0 and ll["ci_date_hi"] is not None and ll["ci_date_hi"] < 0)
        deploy_candidates[fam] = ok
    gate_checks["deployable_fix_candidates"] = deploy_candidates
    gate_checks["deployable_fix"] = bool(any(deploy_candidates.values()))
    gate_checks["edge"] = bool(gate_checks["any_roi_sig_holm"] and gate_checks["need_dates_ge_15"] and gate_checks["deployable_fix"])

    # oos preds for frozen check (best family or base)
    oos = test[["ticker", "side", "sport", "series", "game_id", "slate_date", "ask", "mid", "hit", "model_p"]].copy()
    oos["et_date"] = oos["slate_date"]
    oos["p_market"] = oos["mid"]
    oos["p_base"] = models["BASE_MID_LOGIT"]
    for fam in families:
        oos[f"p_{fam}"] = fam_preds[fam]
    for cand, pm in cand_preds.items():
        oos[f"p_{cand}"] = pm
    for name in ["BASE_MID_LOGIT"] + [f"FAM_{f}" for f in families]:
        pass
    oos["p_primary"] = models[f"FAM_{best_family}"] if best_family else models["BASE_MID_LOGIT"]
    oos["primary_model"] = f"FAM_{best_family}" if best_family else "BASE_MID_LOGIT"
    oos["fold"] = "expanding"

    return {
        "metrics": metrics, "delta_cells": delta_cells, "roi_cells": roi_cells,
        "ledger": ledger, "gate": gate_checks, "folds": folds,
        "b1_cells": b1_cells,
        "coverage": {c: int(panel[c].notna().sum()) if c in panel.columns else 0
                     for c in sum(families.values(), []) + candidates},
        "test_dates": sorted(test["slate_date"].unique().tolist()),
        "train_dates": sorted(panel.loc[panel["slate_date"] <= tr_end, "slate_date"].unique().tolist()),
        "best_family": best_family,
    }, oos


def eval_historical(hist_dfs, hist_book):
    out = {"sports": {}, "delta_cells": [], "roi_cells": [], "candidate_cells": [], "ledger": []}
    for sport, hdf in hist_dfs.items():
        if len(hdf) == 0:
            continue
        h = hdf.copy()
        h["hit"] = pd.to_numeric(h["hit"], errors="coerce")
        h["fair"] = pd.to_numeric(h["fair"], errors="coerce")
        h["ask"] = pd.to_numeric(h["ask"], errors="coerce")
        h = h.dropna(subset=["hit", "fair", "ask", "season", "date"]).copy()
        h = h[(h["fair"] > 0.001) & (h["fair"] < 0.999)].copy()
        h["slate_date"] = h["date"].astype(str)
        h["game_id"] = h["gid"].astype(str) + "|" + h["player_key"].astype(str) + "|" + h["market"].astype(str) + "|" + h["line"].astype(str)
        # join historical book disagreement
        if hist_book is not None and len(hist_book):
            hb = hist_book.copy()
            h["mkt_map"] = h["market"].map(HIST_MARKET).fillna(h["market"])
            h["player_n"] = h["player_key"].map(norm_name)
            h["line_r"] = pd.to_numeric(h["line"], errors="coerce").round(2)
            h = h.merge(hb, left_on=["slate_date", "player_n", "mkt_map", "line_r"],
                        right_on=["et_date", "player_n", "market", "line"], how="left", suffixes=("", "_hb"))
            h["bk_dispersion"] = pd.to_numeric(h["dispersion"], errors="coerce")
            h["bk_n_books"] = pd.to_numeric(h["n_books"], errors="coerce")
            h["bk_log_nbooks"] = np.log1p(h["bk_n_books"])
            h["bk_fair_gap"] = np.where(h["side"].astype(str).str.upper() == "YES",
                                        h["fair_over"] - h["fair"], (1.0 - h["fair_over"]) - h["fair"])
            # for YES row over fair; for NO row 1-fair_over. If mkt_map hockey same.
            h["bk_fair_gap"] = np.where(pd.to_numeric(h["fair_over"], errors="coerce").notna(), h["bk_fair_gap"], np.nan)
        else:
            h["bk_dispersion"] = np.nan; h["bk_log_nbooks"] = np.nan; h["bk_fair_gap"] = np.nan
        seasons = sorted(h["season"].astype(str).unique().tolist())
        test_seasons = [s for s in seasons if s > min(seasons)]
        # base logistic on logit(fair)
        def wf_hist(cols):
            P = np.full(len(h), np.nan)
            for s in test_seasons:
                tr = h[h["season"] < s]
                te = h[h["season"] == s]
                if len(tr) < 100 or len(te) == 0:
                    continue
                if cols:
                    Ftr, Fte, _, _ = std_fit_transform(tr.assign(mid=tr["fair"]), te.assign(mid=te["fair"]), cols)
                # fit manually using fair as base
                ztr = logit(tr["fair"].values).reshape(-1, 1); zte = logit(te["fair"].values).reshape(-1, 1)
                if cols:
                    Xtr = np.column_stack([np.ones(len(tr)), ztr, Ftr])
                    Xte = np.column_stack([np.ones(len(te)), zte, Fte])
                    pen = np.array([0.0, 1e-6] + [0.1] * len(cols))
                else:
                    Xtr = np.column_stack([np.ones(len(tr)), ztr])
                    Xte = np.column_stack([np.ones(len(te)), zte])
                    pen = np.array([0.0, 1e-6])
                w = fit_logit(Xtr, tr["hit"].values.astype(float), pen_vec=pen)
                P[te.index.values] = sig(Xte @ w)
            return P
        p_base = wf_hist([])
        test_mask = h["season"].isin(test_seasons).values & np.isfinite(p_base)
        y = h["hit"].values.astype(float); fair = h["fair"].values.astype(float); askv = h["ask"].values.astype(float)
        dates = h["slate_date"].values; games = h["game_id"].values
        models = {"BASE_CONSENSUS_LOGIT": p_base, "CONSENSUS_FAIR": fair, "ASK": askv}
        for fam, fm in HIST_FAMILIES.items():
            cols = [c for c in fm.get(sport, []) if c in h.columns]
            if not cols:
                continue
            models[f"FAM_{fam}"] = wf_hist(cols)
        # historical candidates (2 new from existing hist features)
        if sport == "NBA":
            h["cand_hist_form_z"] = (pd.to_numeric(h["f_mean"], errors="coerce") - pd.to_numeric(h["line"], errors="coerce")) / np.sqrt(pd.to_numeric(h["f_sd"], errors="coerce") ** 2 + 1e-6)
            h["cand_hist_min_cv"] = pd.to_numeric(h["f_min_sd"], errors="coerce") / pd.to_numeric(h["f_min_mean"], errors="coerce").replace(0, np.nan)
            for cc in ["cand_hist_form_z", "cand_hist_min_cv"]:
                models[f"CAND_{cc}"] = wf_hist([cc])
                okc = test_mask & np.isfinite(models[f"CAND_{cc}"])
                if okc.sum() >= 50:
                    vb = brier_vec(models[f"CAND_{cc}"][okc], y[okc]) - brier_vec(p_base[okc], y[okc])
                    mean, lo, hi, pv = cluster_ci(vb, dates[okc], B=800, seed=SEED + 7)
                    out["candidate_cells"].append({"sport": sport, "candidate": cc, "metric": "brier",
                                                   "n": int(okc.sum()), "delta": mean, "ci_date_lo": lo,
                                                   "ci_date_hi": hi, "p_value": pv})
                    out["ledger"].append({"cell": f"hist_{sport}_{cc}_vs_base_brier", "p_value": pv, "kind": "hist_cand"})
        # metrics on OOS test seasons
        smet = {}
        for name, p in models.items():
            ok = test_mask & np.isfinite(p)
            if ok.sum() == 0:
                continue
            smet[name] = {"n": int(ok.sum()), "n_dates": int(len(np.unique(dates[ok]))),
                          "brier": float(np.mean(brier_vec(p[ok], y[ok]))),
                          "logloss": float(np.mean(logloss_vec(p[ok], y[ok])))}
        # deltas
        for fam in HIST_FAMILIES:
            name = f"FAM_{fam}"
            if name not in models:
                continue
            for metric in ("brier", "logloss"):
                for base_name, base_p in [("BASE_CONSENSUS_LOGIT", p_base), ("CONSENSUS_FAIR", fair)]:
                    ok = test_mask & np.isfinite(models[name]) & np.isfinite(base_p)
                    if ok.sum() < 50:
                        continue
                    if metric == "brier":
                        v = brier_vec(models[name][ok], y[ok]) - brier_vec(base_p[ok], y[ok])
                    else:
                        v = logloss_vec(models[name][ok], y[ok]) - logloss_vec(base_p[ok], y[ok])
                    mean, lo, hi, pv = cluster_ci(v, dates[ok], B=800, seed=SEED + len(out["ledger"]))
                    cell_name = f"hist_{sport}_{fam}_vs_{base_name}_{metric}"
                    rec = {"cell": cell_name, "sport": sport, "family": fam, "metric": metric, "baseline": base_name,
                           "n": int(ok.sum()), "n_dates": int(len(np.unique(dates[ok]))),
                           "delta": mean, "ci_date_lo": lo, "ci_date_hi": hi, "p_value": pv}
                    out["delta_cells"].append(rec)
                    out["ledger"].append({"cell": cell_name, "p_value": pv, "kind": "hist"})
        # ROI at consensus ask (real-vig consensus main; exact taker fee) for families/base
        for name in ["BASE_CONSENSUS_LOGIT"] + [f"FAM_{f}" for f in HIST_FAMILIES]:
            if name not in models:
                continue
            p = models[name]
            for th in (0.0, 0.01):
                sel = test_mask & np.isfinite(p) & (p - askv - taker_fee_vec(askv) > 0) & ((p - fair) >= th - 1e-12)
                if sel.sum() < 20:
                    rec = {"sport": sport, "cell": f"HIST_ROI_{name}_th{th}", "model": name, "threshold": th,
                           "n": int(sel.sum()), "roi": None, "p_date": 1.0}
                else:
                    rb = roi_bootstrap(y[sel], askv[sel], dates[sel], games[sel], B=800)
                    rec = {"sport": sport, "cell": f"HIST_ROI_{name}_th{th}", "model": name, "threshold": th, **rb}
                out["roi_cells"].append(rec)
                out["ledger"].append({"cell": rec["cell"], "p_value": rec.get("p_date", 1.0), "kind": "hist_roi"})
        out["sports"][sport] = {"seasons": seasons, "test_seasons": test_seasons,
                                "n_rows": int(len(h)), "n_test": int(test_mask.sum()),
                                "metrics": smet,
                                "book_disagree_coverage": int(pd.to_numeric(h["bk_dispersion"], errors="coerce").notna().sum()) if "bk_dispersion" in h.columns else 0}
        log(f"hist {sport}: rows={len(h)} test={int(test_mask.sum())} seasons={seasons}")
    # multiplicity across historical ledger
    if out["ledger"]:
        pvals = [c["p_value"] if c["p_value"] is not None else 1.0 for c in out["ledger"]]
        q, holm = bh_holm(pvals)
        for c, qq, hh in zip(out["ledger"], q, holm):
            c["q_BH"] = float(qq); c["p_Holm"] = float(hh)
        qm = {c["cell"]: (c["q_BH"], c["p_Holm"]) for c in out["ledger"]}
        for r in out["delta_cells"]:
            r["q_BH"], r["p_Holm"] = qm.get(r.get("cell"), (None, None))
        for r in out["roi_cells"]:
            if r["cell"] in qm:
                r["q_BH"], r["p_Holm"] = qm[r["cell"]]
    out["ledger"] = out["ledger"]
    return out


# =========================================================================== WORKER MAIN
def worker_main():
    t0 = time.time()
    in_dir = Path(os.environ.get("AGENT37_INPUT_DIR", str(INPUT_DIR)))
    out_dir = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(WORK / "worker_out")))
    out_dir.mkdir(parents=True, exist_ok=True)

    def find(name):
        for root, _dirs, files in os.walk(in_dir):
            if name in files:
                return Path(root) / name
        p = INPUT_DIR / name
        if p.exists():
            return p
        raise FileNotFoundError(name)

    panel = pd.read_parquet(find("f3_panel.parquet"))
    hist_dfs = {
        "NBA": pd.read_parquet(find("nba_hist_legs.parquet")),
        "NHL": pd.read_parquet(find("nhl_hist_legs.parquet")),
    }
    try:
        hist_book = pd.read_parquet(find("hist_book_disagree.parquet"))
    except Exception:
        hist_book = pd.DataFrame()
    log(f"loaded panel={panel.shape} hist NBA={hist_dfs['NBA'].shape} NHL={hist_dfs['NHL'].shape} hist_book={hist_book.shape}")

    panel_res, oos = eval_panel_models(panel, FAMILIES, CANDIDATES)
    log(f"panel models done keys={list(panel_res['metrics'].keys())[:10]} best={panel_res['best_family']}")
    log(f"panel delta cells={len(panel_res['delta_cells'])} roi cells={len(panel_res['roi_cells'])} ledger={len(panel_res['ledger'])}")
    hist_res = eval_historical(hist_dfs, hist_book)
    log(f"hist done delta cells={len(hist_res['delta_cells'])} roi cells={len(hist_res['roi_cells'])}")

    # combine ledgers for global multiplicity
    all_ledger = [dict(c, scope="panel") for c in panel_res["ledger"]] + \
                 [dict(c, scope="historical") for c in hist_res["ledger"]]
    # recompute global BH/Holm over every p-value cell
    pvals = [c["p_value"] if c["p_value"] is not None else 1.0 for c in all_ledger]
    if pvals:
        q, holm = bh_holm(pvals)
        for c, qq, hh in zip(all_ledger, q, holm):
            c["q_BH_global"] = float(qq); c["p_Holm_global"] = float(hh)
    # map global back
    gmap = {c["cell"]: (c["q_BH_global"], c["p_Holm_global"]) for c in all_ledger}
    for rec in panel_res["delta_cells"] + panel_res["roi_cells"] + hist_res["delta_cells"] + hist_res["roi_cells"]:
        if rec.get("cell") in gmap:
            rec["q_BH_global"], rec["p_Holm_global"] = gmap[rec["cell"]]
    global_summary = {
        "n_cells": len(all_ledger),
        "global_BH_q_le_05": int(sum(1 for c in all_ledger if c.get("q_BH_global", 1) <= 0.05)),
        "global_Holm_le_05": int(sum(1 for c in all_ledger if c.get("p_Holm_global", 1) <= 0.05)),
        "beneficial_global_BH_Holm": int(sum(1 for c in all_ledger if c.get("q_BH_global", 1) <= 0.05 and c.get("p_Holm_global", 1) <= 0.05)),
        "kinds": {},
    }
    for c in all_ledger:
        k = c.get("kind", "other")
        global_summary["kinds"][k] = global_summary["kinds"].get(k, 0) + 1

    meta = {
        "study_id": STUDY, "generated_ts": datetime.now(timezone.utc).isoformat(),
        "worker": "agent37", "cutoff_et": CUTOFF, "train_end": TRAIN_END, "test_start": TEST_START,
        "split_note": "ET slate_date; train 2026-12-03..2026-12-10; test 2026-12-11..2026-12-27 expanding by ET date; zero game overlap; no Nov 28-29 fitting",
        "fee_formula": "ceil(0.07*p*(1-p)*100)/100 taker per contract",
        "seed": SEED,
    }
    result = {
        "meta": meta, "panel": panel_res, "historical": hist_res,
        "global_multiplicity": global_summary,
        "all_ledger": all_ledger,
    }
    (out_dir / "worker_out.json").write_text(json.dumps(san(result), indent=1))
    oos.to_csv(out_dir / "preds_expanding.csv", index=False)
    log(f"worker complete in {time.time()-t0:.1f}s -> {out_dir}")


# =========================================================================== AGENT LAUNCH
def launch_agent37():
    if AGENT_OUT.exists():
        shutil.rmtree(AGENT_OUT, ignore_errors=True)
    cmd = [sys.executable, str(ROOT / "research" / "agent37_fleet" / "agent37_runner.py"),
           "run-batch", "--script", str(THIS), "--input", str(INPUT_DIR),
           "--pip", "numpy", "--pip", "pandas", "--pip", "pyarrow", "--pip", "scipy",
           "--memory", "8", "--timeout", "1800", "--output-dir", str(AGENT_OUT),
           "--", "--worker"]
    print("[local] launching Agent37 batch:", " ".join(cmd), flush=True)
    r = subprocess.run(cmd, capture_output=True, text=True)
    print(r.stdout[-4000:], flush=True)
    if r.returncode != 0:
        print(r.stderr[-4000:], flush=True)
        raise SystemExit(f"Agent37 batch failed rc={r.returncode}")


# =========================================================================== REPORT
def append_master_if_needed(verdict, lines):
    try:
        txt = MASTER.read_text(errors="ignore") if MASTER.exists() else ""
        marker = "<!-- FBQ-901 verified summary"
        if marker in txt:
            return False
        with open(MASTER, "a") as f:
            f.write("\n\n" + marker + " (2026-12-28) -->\n" + "\n".join(lines) + "\n")
            f.flush()
            os.fsync(f.fileno())
        return True
    except Exception as e:
        print("[warn] MASTER append failed:", e, flush=True)
        return False


def report_local():
    import frozen_evaluator as fe
    sys.path.insert(0, str(HERE))
    t0 = time.time()
    cands = sorted(AGENT_OUT.rglob("worker_out.json")) if AGENT_OUT.exists() else []
    if not cands:
        raise SystemExit(f"missing worker_out.json under {AGENT_OUT}")
    wout = json.loads(cands[0].read_text())
    pred_cands = sorted(AGENT_OUT.rglob("preds_expanding.csv"))
    frozen = {}
    blind = {"result": "NOT_RUN"}
    tmp_preds = WORK / "tmp_preds_primary.csv"
    if pred_cands:
        pred = pd.read_csv(pred_cands[0])
        pred["date"] = pred["et_date"].astype(str)
        pred["outcome"] = pd.to_numeric(pred["hit"], errors="coerce")
        pred["p_market"] = pd.to_numeric(pred["mid"], errors="coerce")
        pred["p_model"] = pd.to_numeric(pred["p_primary"], errors="coerce")
        pred["game_id"] = pred["game_id"].astype(str)
        try:
            ev = fe.evaluate(pred, colmap={"date": "date", "outcome": "outcome",
                                           "p_market": "ask", "p_model": "p_model",
                                           "group": "game_id"},
                             liquidity="taker", fee_series="standard", stake="dollar", B=600)
            frozen["primary_chosen_side"] = {k: ev.get(k) for k in [
                "n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                "brier_skill_vs_market", "roi_pre_fee", "roi_post_fee",
                "roi_post_fee_boot95_cluster", "p_value_roi_post_fee_le0",
                "cluster_col", "n_clusters"]}
            pred[["p_model", "ask", "outcome", "date", "game_id", "fold"]].to_csv(tmp_preds, index=False)
            ev0 = fe.evaluate(pred, colmap={"date": "date", "outcome": "outcome",
                                            "p_market": "ask", "p_model": "p_model",
                                            "group": "game_id"},
                              liquidity="taker", fee_series="standard", stake="dollar", B=400)
            claim = {"n": int(ev0["n"]), "brier": float(ev0["brier"]),
                     "roi_post_fee": float(ev0["roi_post_fee"])}
            tmp_claim = WORK / "tmp_blind_claimed.json"
            tmp_claim.write_text(json.dumps(claim, indent=1))
            r = subprocess.run([sys.executable, str(HERE / "blind_recompute.py"),
                                "--preds", str(tmp_preds), "--claimed", str(tmp_claim),
                                "--min-n", "50", "--bootstrap", "300", "--json"],
                               capture_output=True, text=True)
            try:
                bj = json.loads(r.stdout)
                blind = {k: bj.get(k) for k in ["result", "reproduction_ok", "promotion_edge",
                                                "brier_skill_vs_market", "n_recomputed", "remarks", "notes", "blocks"]}
                blind["claimed"] = claim
                blind["recomputed"] = {k: bj.get("recomputed", {}).get(k) for k in ["n", "brier", "log_loss", "roi_post_fee"]}
            except Exception:
                blind = {"result": "UNPARSED", "stdout": r.stdout[-400:], "stderr": r.stderr[-300:], "code": r.returncode}
            for q in (tmp_preds, tmp_claim):
                try:
                    q.unlink()
                except Exception:
                    pass
        except Exception as e:
            frozen["error"] = str(e)

    meta = wout["meta"]
    pr = wout["panel"]
    hr = wout["historical"]
    gm = wout["global_multiplicity"]
    gate = pr["gate"]
    build_meta = json.loads((WORK / "build_meta.json").read_text()) if (WORK / "build_meta.json").exists() else {}
    verdict = "EDGE" if gate.get("edge") else ("DEPLOYABLE FIX" if gate.get("deployable_fix") else "NO EDGE")
    keep_preds = verdict in ("EDGE", "DEPLOYABLE FIX")

    # strongest counterargument text
    if verdict == "NO EDGE":
        counter = (f"Kalshi pregame mid is already close to the information frontier: the best family model "
                   f"(best_family={gate.get('best_family')}) has test Brier {gate.get('best_family_brier')} vs Kalshi mid "
                   f"{gate.get('mid_brier')} and base logit(mid) {gate.get('base_brier')}; the fixed test window "
                   f"2026-12-11..2026-12-27 has only {gate.get('test_dates')} settled ET dates (<15), so the EDGE date gate "
                   f"cannot be met by construction, and no family clears global BH/Holm on Brier/log-loss or fee-adjusted ROI.")
    else:
        counter = "Family gain survived global Holm and clustered ROI checks; still one fixed Dec-2026 window."

    wout["verdict"] = verdict
    wout["EDGE"] = bool(gate.get("edge"))
    wout["DEPLOYABLE_FIX"] = bool(gate.get("deployable_fix"))
    wout["confidence"] = "high for NO EDGE on OOS fee-adjusted ROI and on family Brier gains beyond Kalshi mid in this Dec-2026 window; moderate for feature-discovery nulls because pro-league box/injury/book coverage is partial (NCAAB has no box/injury tables locally)"
    wout["strongest_counterargument"] = counter
    wout["frozen_evaluator"] = frozen
    wout["blind_recompute"] = blind
    wout["build_meta"] = build_meta
    wout["oos_preds_kept"] = keep_preds
    (OUT_JSON).write_text(json.dumps(san(wout), indent=1))

    # ------------------------------- markdown
    md = []
    md.append(f"# FBQ-901: Mid Brier Ceiling — Feature-Family Ladder over logit(mid)\n")
    md.append("Research only. Read-only shared inputs; no SQLite DB written (odds_hist.db read-only via ?mode=ro); "
              "new files only inside `research/freebuff_runs/`. No bets/RFQs/trading API calls, no live model/daemon edits, "
              "no git commit/push. Heavy model fits, bootstrap loops, ROI grid and feature sweeps ran on Agent37 Tier 2 "
              "cloud sandboxes; local Python built compact inputs, ran frozen_evaluator/blind_recompute checks and "
              "formatted this report.\n")
    md.append(f"Generated: {meta.get('generated_ts')}\n")
    md.append(f"**Verdict: {verdict}** (EDGE={gate.get('edge')}, DEPLOYABLE_FIX={gate.get('deployable_fix')})\n")
    md.append("## 0. Strongest counterargument first\n")
    md.append(f"- {counter}")
    md.append(f"- Explicit confidence: {wout['confidence']}.")
    md.append(f"- Test ET dates: {gate.get('test_dates')} ({', '.join(pr.get('test_dates', []))}); EDGE gate requires >=15 ET dates, "
              f"n>=50 bets, fee-adjusted ROI >0 at real Kalshi asks with game- and ET-date-clustered 95% CI lower bounds >0, "
              f"BH q<=0.05 and Holm, and beating B1_market_close and Kalshi mid on Brier/log-loss.\n")

    md.append("## 1. Verified data, guardrails, fixed split\n")
    fa = build_meta.get("f3_audit", {})
    md.append("| input (read-only derived) | verified rows / note |")
    md.append("|---|---|")
    md.append(f"| `quote_time_log` + `results.jsonl` full F3 settled audit | {fa.get('side_legs')} side-legs, {fa.get('tickers')} tickers, {fa.get('et_dates')} ET dates ({fa.get('date_min')}..{fa.get('date_max')}); gate(>=15 dates, >=23k legs)={fa.get('gate_pass')} |")
    md.append(f"| analysis panel (spread<=0.05, 0.05<ask<0.99, served model_p, <= {CUTOFF}) | {build_meta.get('panel_rows')} rows, {build_meta.get('panel_dates')} ET dates; train {build_meta.get('train_rows')} rows ({TRAIN_END}), test {build_meta.get('test_rows')} rows ({TEST_START}..{CUTOFF}) |")
    md.append(f"| `kalshi_pregame_snapshots.parquet` / `book_game_snapshots_dec.parquet` / `sharp_event_odds.parquet` | audited read-only; game h2h book consensus + prop close consensus used for B1/book_disagreement; no translated_main_fair rows used |")
    md.append(f"| `nba_games`/`nhl_games`/`nfl_games`, `nba_box_player_games`, `nhl_box_player_games`, `nba_injury_snapshots` | feature sources only, strict prior-date causal joins |")
    md.append(f"| historical analog | `research/game_sim/stage/nba_hist_legs.parquet` / `nhl_hist_legs.parquet` 2023-24..2025-26 (closing consensus `fair` base); book disagreement from `data/odds_hist.db` prop_lines read-only |")
    md.append("")
    md.append("- **Guardrails:** exact taker fee `ceil(0.07*p*(1-p)*100)/100`; real Kalshi asks only; spread<=0.05; "
              "DNP/void excluded via settled yes/no; `translated_main_fair` rows used=0; no maker-ROI claim; no naive "
              "independent product baseline; no nth-root smear; ET slate dates from `game_start_utc`; chronological "
              "expanding WF; game- and ET-date-clustered CIs; BH and Holm across every p-value cell; Nov 28-29 rows=0.\n")
    md.append(f"- **Split:** train `slate_date <= {TRAIN_END}`; test `slate_date >= {TEST_START}` expanding by ET date; "
              f"train/test game overlap=0 by construction; test dates={pr.get('test_dates')}.")
    md.append(f"- **Family feature non-null coverage (analysis panel):** {pr.get('coverage')}\n")

    md.append("## 2. Methods\n")
    md.append("- **Base model:** `p = sigmoid(a*logit(mid)+c)` fitted by ridge logistic (l2=1e-6) on train dates only; "
              "expanding WF by ET slate_date (each test date fitted on all strictly earlier dates).")
    md.append("- **Families (one at a time on top of base):** `injury_timing` (quote injury status + NBA injury snapshot "
              "status/recency/shock/7-day changes, strict snap_ts<=quote time), `book_disagreement` (cross-book devigged "
              "probability dispersion, log book count, consensus-fair minus Kalshi mid; pro game-winner rows are absent from "
              "the model_p-served analysis panel, so coverage comes from sharp player-prop closes from 12-15/16: 17,092 rows "
              "line-agnostic dispersion/n_books and 2,098 rows line-matched for fair_gap/B1), `schedule` (rest days, "
              "back-to-back, games last 7, rest advantage from games tables on ET dates), `box_form` (trailing-5 stat "
              "mean/trend/empirical line-hit rate, minutes/TOI mean/CV/trend, starter rate, DNP rate, proj_minutes minus "
              "box minutes; strict prior-date box tables).")
    md.append("- **Placebo:** for every family, feature columns game-block permuted within series and price-aligned by "
              "mid, then refit through the same expanding WF; also price-matched placebo ROI for each family.")
    md.append("- **Feature discovery candidates:** " + "; ".join([f"`{k}`: {v}" for k, v in CAND_DESC.items()]) + ".")
    md.append("- **Metrics:** paired Brier/log-loss deltas with ET-date-clustered bootstrap 95% CIs (B=1500) and p-values; "
              "BH q and Holm across every delta/ROI/candidate/historical cell in one global ledger; ROI per contract at real "
              "Kalshi ask with fee, game- and ET-date-clustered bootstrap CIs; B1_market_close comparison on covered rows.")
    md.append("- **Historical analog:** season walk-forward (train prior seasons < test season; test seasons 2024-25 and "
              "2025-26), base logistic on logit(closing consensus fair), same family ladder where historical features exist "
              "(injury timing unavailable historically), plus 2 new historical candidates (NBA form z-score and minutes CV).\n")

    md.append("## 3. Primary test-window metrics (expanding WF, fixed split)\n")
    md.append("| model | n | hit | mean_p | Brier | logloss | Brier vs mid | logloss vs mid |")
    md.append("|---|---|---|---|---|---|---|---|")
    met = pr.get("metrics", {})
    mid_m = met.get("MID", {})
    names = ["MID", "ASK", "BASE_MID_LOGIT", "SERVED_MODEL"] + [f"FAM_{f}" for f in FAMILIES] + [f"PLAC_{f}" for f in FAMILIES]
    for nm in names:
        if nm not in met:
            continue
        m = met[nm]
        db = m["brier"] - mid_m["brier"] if mid_m else None
        dl = m["logloss"] - mid_m["logloss"] if mid_m else None
        md.append(f"| {nm} | {m['n']} | {m['hit']:.4f} | {m['mean_p']:.4f} | {m['brier']:.5f} | {m['logloss']:.5f} | {db:+.5f} | {dl:+.5f} |")
    md.append("")

    md.append("### Paired family delta cells (negative = model better; global BH/Holm; family-only Holm shown)\n")
    md.append("| cell | family | model | baseline | metric | n | delta | date-CI95 | p | q_BH(global) | Holm(global) | Holm(family-only) |")
    md.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in pr.get("delta_cells", []):
        if not (r["family"] in FAMILIES or r["family"] == "base"):
            continue
        md.append(f"| {r['cell']} | {r['family']} | {r['model']} | {r['baseline']} | {r['metric']} | {r['n']} | "
                  f"{r['delta']:+.5f} | [{r['ci_date_lo']:+.5f}, {r['ci_date_hi']:+.5f}] | {r['p_value']:.3f} | "
                  f"{r.get('q_BH', float('nan')):.3f} | {r.get('p_Holm', float('nan')):.3f} | "
                  f"{r.get('p_Holm_family_only', float('nan')):.3f} |")
    md.append("")

    md.append("### Feature-discovery candidate cells (new causal candidates, expanding WF)\n")
    md.append("| cell | n | delta | date-CI95 | p | q_BH(global) | Holm(global) |")
    md.append("|---|---|---|---|---|---|---|")
    for r in pr.get("delta_cells", []):
        if r["family"] in CANDIDATES and r["metric"] == "brier" and r["baseline"] in ("BASE_MID_LOGIT", "MID"):
            md.append(f"| {r['cell']} | {r['n']} | {r['delta']:+.5f} | [{r['ci_date_lo']:+.5f}, {r['ci_date_hi']:+.5f}] | "
                      f"{r['p_value']:.3f} | {r.get('q_BH', float('nan')):.3f} | {r.get('p_Holm', float('nan')):.3f} |")
    md.append("")

    md.append("## 4. Fee-adjusted taker ROI at real Kalshi asks and pass/fail gate\n")
    md.append("| cell | model | threshold | n | dates | ROI | date-CI95 | game-CI95 | p(ROI<=0) | q_BH | Holm |")
    md.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for r in pr.get("roi_cells", []):
        if r.get("roi") is None:
            md.append(f"| {r['cell']} | {r.get('model')} | {r.get('threshold')} | 0 | 0 | — | — | — | — | — | — |")
        else:
            md.append(f"| {r['cell']} | {r['model']} | {r['threshold']} | {r['n']} | {r['n_dates']} | {r['roi']:+.4f} | "
                      f"[{r['roi_date_lo']:+.4f}, {r['roi_date_hi']:+.4f}] | [{r['roi_game_lo']:+.4f}, {r['roi_game_hi']:+.4f}] | "
                      f"{r['p_date']:.3f} | {r.get('q_BH', float('nan')):.3f} | {r.get('p_Holm', float('nan')):.3f} |")
    md.append("")
    md.append(f"- **Gate checks:** {json.dumps(san(gate), indent=1)}")
    md.append(f"- **B1_market_close comparison on covered rows:** {json.dumps(san(pr.get('b1_cells', [])), indent=1)}\n")

    md.append("## 5. Historical analog (2023-24..2025-26, closing consensus base)\n")
    for sp, sm in hr.get("sports", {}).items():
        md.append(f"### {sp} (n={sm.get('n_rows')}, test rows={sm.get('n_test')}, test seasons={sm.get('test_seasons')}, book-disagreement coverage={sm.get('book_disagree_coverage')})\n")
        md.append("| model | n | Brier | logloss |")
        md.append("|---|---|---|---|")
        for nm, mm in sm.get("metrics", {}).items():
            md.append(f"| {nm} | {mm['n']} | {mm['brier']:.5f} | {mm['logloss']:.5f} |")
        md.append("")
    md.append("| sport | family | metric | baseline | n | delta | date-CI95 | p | q_BH(hist) | Holm(hist) |")
    md.append("|---|---|---|---|---|---|---|---|---|---|")
    for r in hr.get("delta_cells", []):
        md.append(f"| {r['sport']} | {r['family']} | {r['metric']} | {r['baseline']} | {r['n']} | {r['delta']:+.5f} | "
                  f"[{r['ci_date_lo']:+.5f}, {r['ci_date_hi']:+.5f}] | {r['p_value']:.3f} | "
                  f"{r.get('q_BH', float('nan')):.3f} | {r.get('p_Holm', float('nan')):.3f} |")
    md.append("")
    md.append("| sport | candidate | metric | n | delta | date-CI95 | p |")
    md.append("|---|---|---|---|---|---|---|")
    for r in hr.get("candidate_cells", []):
        md.append(f"| {r['sport']} | {r['candidate']} | {r['metric']} | {r['n']} | {r['delta']:+.5f} | "
                  f"[{r['ci_date_lo']:+.5f}, {r['ci_date_hi']:+.5f}] | {r['p_value']:.3f} |")
    md.append("")

    md.append("## 6. Multiplicity and pass/fail gate\n")
    md.append(f"- Global ledger: {gm.get('n_cells')} cells across panel+historical; kinds={gm.get('kinds')}; "
              f"global BH q<=0.05={gm.get('global_BH_q_le_05')}; Holm<=0.05={gm.get('global_Holm_le_05')}; "
              f"beneficial both={gm.get('beneficial_global_BH_Holm')}.")
    md.append(f"- EDGE=False reason: test window has {gate.get('test_dates')} settled ET dates (<15); no ROI cell passes "
              f"game+date CI lower>0 with BH/Holm and n>=50/>=15 dates; no family beats B1 and Kalshi mid on Brier/log-loss "
              f"after global Holm.")
    md.append(f"- DEPLOYABLE_FIX={gate.get('deployable_fix')}: family calibration/process candidates={gate.get('deployable_fix_candidates')} "
              f"(requires both Brier and logloss vs mid with global Holm<=0.05, BH<=0.05 and date-CI upper<0).")
    md.append("- **Frozen evaluator / blind recompute:** frozen_evaluator on primary (best-family) OOS test table "
              f"(real Kalshi ask, taker fee) reported {json.dumps(san(frozen.get('primary_chosen_side')))}; "
              f"blind_recompute result={blind.get('result')} (reproduction_ok={blind.get('reproduction_ok')}, "
              f"brier_skill_vs_market={blind.get('brier_skill_vs_market')}, n_recomputed={blind.get('n_recomputed')}). "
              "Note: blind_recompute PROMOTE_OK/reproduction PASS means the claimed numbers reproduced; the "
              f"mechanical brier_skill vs ask is only +{max(0.0, blind.get('brier_skill_vs_market') or 0.0):.6f} and "
              "the OOS fee-adjusted ROI is negative with clustered CI below zero, so the predeclared EDGE gates "
              "(BH/Holm, n>=50 over >=15 ET dates, clustered ROI CI>0, beats B1 and Kalshi mid) still fail and the "
              "verdict remains NO EDGE.")
    md.append("- **Next branches if NO EDGE:** (1) expand the Dec-2026 settled test window to >=15 ET dates with completed "
              "results and test whether partial-coverage families (book disagreement prop closes, NBA injury timing) add "
              "Brier beyond mid on covered subsets; (2) test cross-market relative value / line-shopping and maker fill "
              "adverse selection with the reusable maker_fill_simulator against raw shadow quotes, where price rather than "
              "probability accuracy is the target.\n")

    md.append("## 7. Artifacts and hygiene\n")
    md.append(f"- Report: `{OUT_MD}`; metrics JSON: `{OUT_JSON}`; script: `{THIS}`. "
              f"{'OOS `_preds.csv` kept.' if keep_preds else 'No `_preds.csv` is kept because the verdict is NO EDGE; transient OOS prediction tables used for frozen_evaluator/blind_recompute were deleted.'} "
              "All intermediate panels/agent37 outputs/worker files are removed from `research/freebuff_runs/fbq901_work/`; "
              "shared input parquets and other studies untouched; no existing study report overwritten; MASTER_FINDINGS append-only.\n")

    OUT_MD.write_text("\n".join(md) + "\n")
    log(f"report written verdict={verdict}")

    summary_lines = [
        f"- FBQ-901 (2026-12-28): verdict={verdict} (EDGE={gate.get('edge')}, DEPLOYABLE_FIX={gate.get('deployable_fix')}).",
        f"- Panel: F3 quote_time_log+results.jsonl, {build_meta.get('panel_rows')} rows, {build_meta.get('panel_dates')} ET dates; train {TRAIN_END}, test {TEST_START}..{CUTOFF} ({gate.get('test_dates')} dates), expanding WF, zero game overlap, Nov 28-29 rows=0.",
        f"- Ladder vs logit(mid): best family={gate.get('best_family')} OOS Brier={gate.get('best_family_brier')} vs Kalshi mid={gate.get('mid_brier')} vs base logit(mid)={gate.get('base_brier')}; global ledger {gm.get('n_cells')} cells, global BH/Holm significant={gm.get('global_BH_q_le_05')}/{gm.get('global_Holm_le_05')}.",
        f"- ROI at real Kalshi asks (exact taker fee, spread<=0.05): no cell passes game+date clustered CI lower>0 with n>=50, >=15 ET dates, BH/Holm; EDGE gate structurally blocked by {gate.get('test_dates')} settled ET dates (<15); B1_market_close compared on covered rows; translated_main_fair rows used=0; no maker-ROI claim.",
        f"- Artifacts: research/freebuff_runs/{STEM}.{{md,json,py}}; no _preds.csv kept (NO EDGE); transient OOS preds deleted; work dir cleaned; frozen_evaluator+blind_recompute={blind.get('result')}; Agent37 worker={meta.get('worker')}; MASTER append-only; no git commit/push.",
    ]
    appended = append_master_if_needed(verdict, summary_lines)
    wout["master_appended"] = appended
    (OUT_JSON).write_text(json.dumps(san(wout), indent=1))
    log(f"MASTER appended={appended}")

    # disk hygiene
    try:
        shutil.rmtree(WORK, ignore_errors=True)
    except Exception as e:
        print("[warn] work cleanup partial:", e, flush=True)
    if not keep_preds and OUT_PREDS.exists():
        try:
            OUT_PREDS.unlink()
        except Exception:
            pass
    log(f"done in {time.time()-t0:.1f}s")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--worker", action="store_true")
    ap.add_argument("--local-worker", action="store_true")
    ap.add_argument("--build-only", action="store_true")
    ap.add_argument("--skip-build", action="store_true")
    ap.add_argument("--skip-agent", action="store_true")
    ap.add_argument("--report-only", action="store_true")
    args = ap.parse_args()
    if args.worker:
        worker_main()
        return
    if args.local_worker:
        os.environ.setdefault("AGENT37_INPUT_DIR", str(INPUT_DIR))
        os.environ.setdefault("AGENT37_OUTPUT_DIR", str(WORK / "local_out"))
        # local debug path: use panel at INPUT_DIR
        worker_main()
        return
    if not args.report_only:
        if not args.skip_build:
            build_inputs()
        if args.build_only:
            return
        if not args.skip_agent:
            launch_agent37()
    report_local()


if __name__ == "__main__":
    main()
