#!/usr/bin/env python3
"""FBQ-943: Cross-market information spillover: do game moneyline and total
moves lead same-game player-prop quotes?

Research only. Read-only shared derived inputs (parquet/jsonl); SQLite is NOT
opened. No bets / trading APIs / RFQ calls. All new files are inside
research/freebuff_runs/. No git commit or push.

Pre-registered plan (written before scoring)
--------------------------------------------
Primary hypothesis P1 (same-game game-total spillover):
  When the same-game consensus game-total implied total moves UP by at least
  the training-selected threshold over the fixed pre-entry window, buy the
  same-game player-prop OVER side at the subsequent real prop ask; when the
  consensus game-total implied total moves DOWN by at least the threshold, buy
  the prop UNDER side at the subsequent real ask. Compare with price-matched
  props in games whose game market did NOT move, and with the reversal
  direction (game total up -> prop under; total down -> prop over).
- Historical game window (NBA/NHL/NFL 2024-25 & 2025-26): consensus game total
  at target 'open' snapshot -> consensus game total at latest snapshot at or
  before T-60min, from data/odds_api_historical/game_snapshots. Entry is the
  historical real-vig closing prop ask (nba_hist_legs consensus_main;
  nhl_hist_legs / fs_parlay_legs NFL book_contract; translated_main_fair rows
  banned). Outcome is hit (YES/NO side). Main prop lines only (alt_dist==0).
  Game snapshots start 2024-10-21 (2024-25 season), so 2023-24 has NO
  game-move history: fold train-2023-24 -> test-2024-25 is not estimable for
  fitted models; 2024-25 is evaluated only with the pre-frozen default
  threshold rule (no fitting) and 2025-26 is the supervised walk-forward test
  (train 2024-25 -> test 2025-26).
- Dec-2026 F3 secondary execution check: canonical FBQ-911 Design B
  rolling-origin folds on ET dates from game_start_utc in America/New_York:
  fold1 train 12-03..06 -> test 12-07..13; fold2 train 12-03..13 -> test
  12-14..19; fold3 train 12-03..19 -> test 12-21..27; gap 12-20 excluded.
  Threshold selected only on each fold's training dates; no fitting on
  Nov 28-29, 2026 (dates not present). F3 signal: Kalshi same-game total
  implied-total move over the latest game snapshot strictly before the T-30
  entry snapshot (lag1), with sharp book_game_snapshots_dec consensus total/ML
  moves and Kalshi team moneyline moves as secondary signals. Entry: main
  (ATM) prop rung side at the real Kalshi ask at the T-30 snapshot, spread
  <= 0.05, ask in [0.05,0.97], finalized yes/no only, DNP excluded. Fee is
  frozen_evaluator exact taker fee ceil(7*p*(1-p))/100 per contract at flat
  $1 stake (contracts = 1/ask). No maker-ROI claim is made.
- Fixed spread/multiplicity: every tested cell (signal source x direction x
  threshold/fold/model x metric, including feature-discovery candidates) is
  put in one ledger and BH and Holm corrected across all cells. Cluster
  bootstrap 95% CIs are computed by game and by ET date.
- Feature discovery (>=2 invented candidates per sweep, strict WF OOS):
  historical candidates from verified local tables: prop book depth at close
  and cross-book fair dispersion from research/feature_mart/prop_lines
  (derived odds_hist.db prop_lines; real-vig fair), plus game-total book
  dispersion; F3 candidates from local box tables (research/runpod_gpu/
  batch19_build/data/nba_box_player_games.parquet, nhl_box_player_games.parquet,
  ET dates): recent-5 usage-form z, recent minutes load, and usage x game
  total-move interaction.
- Heavy model fits, walk-forward sweeps and bootstrap loops run on Agent37;
  local Python builds compact panels (DuckDB single-thread, 450 MB cap), runs
  frozen_evaluator/blind_recompute on primary OOS predictions and formats the
  report.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
import warnings
import zlib
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research" / "freebuff_runs"
STEM = "fbq943_corr_cross_market_total_moves_to_prop_ladders"
OUT_MD = HERE / (STEM + ".md")
OUT_JSON = HERE / (STEM + ".json")
OUT_PREDS = HERE / (STEM + "_preds.csv")
WORK = HERE / "fbq943_work"
INPUT_DIR = WORK / "input"
AGENT_OUT = WORK / "agent37_out"
B19 = ROOT / "research" / "runpod_gpu" / "batch19_build" / "data"
QTL_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
RESULTS = ROOT / "research" / "forward_tracker" / "results.jsonl"
HIST_NBA = ROOT / "research" / "game_sim" / "stage" / "nba_hist_legs.parquet"
HIST_NHL = ROOT / "research" / "game_sim" / "stage" / "nhl_hist_legs.parquet"
FS_PARLAY = ROOT / "research" / "runpod_gpu" / "payload" / "fs_parlay_legs.parquet"
PROP_LINES = {
    "NBA": ROOT / "research" / "feature_mart" / "prop_lines" / "sport=basketball_nba" / "part-0.parquet",
    "NHL": ROOT / "research" / "feature_mart" / "prop_lines" / "sport=icehockey_nhl" / "part-0.parquet",
    "NFL": ROOT / "research" / "feature_mart" / "prop_lines" / "sport=americanfootball_nfl" / "part-0.parquet",
}
GAME_SNAP = {
    "NBA": ROOT / "data" / "odds_api_historical" / "game_snapshots" / "sport=nba",
    "NHL": ROOT / "data" / "odds_api_historical" / "game_snapshots" / "sport=nhl",
    "NFL": ROOT / "data" / "odds_api_historical" / "game_snapshots" / "sport=nfl",
}
TARGETS = {
    "NBA": ROOT / "data" / "odds_api_historical" / "targets" / "sport=nba" / "game_snapshot_targets.parquet",
    "NHL": ROOT / "data" / "odds_api_historical" / "targets" / "sport=nhl" / "game_snapshot_targets.parquet",
    "NFL": ROOT / "data" / "odds_api_historical" / "targets" / "sport=nfl" / "game_snapshot_targets.parquet",
}
BOOK_GAME_DEC = B19 / "book_game_snapshots_dec.parquet"
SHARP_EVENT = B19 / "sharp_event_odds.parquet"
BOX_NBA = B19 / "nba_box_player_games.parquet"
BOX_NHL = B19 / "nhl_box_player_games.parquet"
CANON_SPLIT = HERE / "fbq911_canonical_dec2026_split.json"
MASTER = HERE / "MASTER_FINDINGS.md"
THIS = Path(__file__).resolve()

STUDY = "FBQ-943"
SEED = 9432026
B_BOOT = 1000
FEE_MULT = 0.07
AUDIT_START = "2026-12-03"
AUDIT_END = "2026-12-27"
NO_FIT_DATES = ("2026-11-28", "2026-11-29")
SIGMA = {"NBA": 12.0, "NHL": 3.0, "NFL": 10.0}
TOT_THRESH = [0.5, 1.0, 1.5, 2.0, 3.0]
ML_THRESH = [0.01, 0.02, 0.03, 0.05, 0.075, 0.10]
DEFAULT_TOT_THRESH = 1.0
DEFAULT_ML_THRESH = 0.02
NO_MOVE_TOTAL = 0.25
NO_MOVE_ML = 0.005

CANON_FOLDS = [
    {"fold": 1, "train_start": "2026-12-03", "train_end": "2026-12-06",
     "test_start": "2026-12-07", "test_end": "2026-12-13"},
    {"fold": 2, "train_start": "2026-12-03", "train_end": "2026-12-13",
     "test_start": "2026-12-14", "test_end": "2026-12-19"},
    {"fold": 3, "train_start": "2026-12-03", "train_end": "2026-12-19",
     "test_start": "2026-12-21", "test_end": "2026-12-27"},
]

TEAM_ALIAS = {
    "NBA": {"UTA": "UTAH", "GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA",
            "WAS": "WSH", "BRK": "BKN", "PHO": "PHX", "CHO": "CHA"},
    "NHL": {"WIN": "WPG", "WS": "WSH", "WAS": "WSH", "LA": "LAK", "NJ": "NJD",
            "SJ": "SJS", "TB": "TBL", "UTAH": "UTA"},
    "NFL": {"JAX": "JAC", "WSH": "WAS", "LA": "LAR", "LVR": "LV", "KAN": "KC",
            "NWE": "NE", "NOR": "NO", "SFO": "SF", "TAM": "TB"},
}

PROP_SERIES = ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNHLPTS"]
GAME_SERIES = ["KXNBATOTAL", "KXNBAGAME", "KXNHLTOTAL", "KXNHLGAME",
               "KXNFLTOTAL", "KXNFLGAME"]
QTL_SERIES = PROP_SERIES + GAME_SERIES
SERIES_TO_MARKET = {
    "KXNBAPTS": "player_points", "KXNBAREB": "player_rebounds",
    "KXNBAAST": "player_assists", "KXNBA3PT": "player_threes",
    "KXNHLPTS": "player_points",
}
HIST_MARKET_MAP = {
    "pts": "player_points", "reb": "player_rebounds", "ast": "player_assists",
    "tpm": "player_threes", "player_points": "player_points",
    "player_rebounds": "player_rebounds", "player_assists": "player_assists",
    "player_threes": "player_threes",
    "player_shots_on_goal": "player_shots_on_goal",
    "player_reception_yds": "player_reception_yds",
    "player_receptions": "player_receptions",
    "player_rush_yds": "player_rush_yds",
}
SHARP_PROP_MARKETS = ["player_points", "player_rebounds", "player_assists",
                      "player_threes"]

BASE_HIST_FEATS = [
    "line", "logit_ask", "side_yes", "day_of_season", "f_mean", "f_sd",
    "f_min_mean", "f_min_sd", "f_pct_min24", "f_pct_min20", "f_prior_over",
    "f_rest_days", "f_b2b", "f_three_in_four", "f_opp_b2b", "f_pace", "f_dvp",
    "f_p_pf36", "f_blowout", "f_blowout_rate", "f_n_prior", "f_prior_miss",
    "f_rest", "f_toi", "f_pp_toi", "f_pp_share", "f_shifts", "f_rate_prior",
    "f_rate_prior3", "f_toi_trend", "f_backup", "f_team_gf10", "f_team_ga10",
    "f_opp_team_gf10", "f_opp_team_ga10", "f_ewm5_stat", "f_ewm5_usage",
    "f_target_share", "f_wopr", "f_route", "f_snap", "f_is_qb", "f_is_rb",
    "f_is_wr", "f_is_te",
]
SIGNAL_HIST_FEATS = [
    "sig_total_all", "sig_total_pin", "sig_ml_all", "sig_ml_pin",
    "abs_sig_total_all", "abs_sig_ml_all", "open_total_all", "open_ml_all",
    "t60_over_prob_all", "total_prob_move_all", "over_prob_sd_all",
    "nbooks_tot", "nbooks_h2h",
]
CAND_HIST_FEATS = ["cand_book_depth", "cand_fair_dispersion",
                   "cand_game_dispersion", "cand_form_gap"]

BASE_F3_FEATS = [
    "line", "ask", "bid", "mid", "spread", "logit_ask", "side_yes",
    "minutes_to_tip", "n_rungs", "atm_dist",
    "k_implied_total", "k_d_tot_1", "k_d_tot_2", "k_tot_line",
    "k_ml_prob", "k_d_ml_1", "k_d_ml_2",
    "s_implied_total", "s_d_tot_1", "s_d_tot_2",
    "s_ml_prob", "s_d_ml_1", "s_d_ml_2",
]
CAND_F3_FEATS = ["cand_usage_trend", "cand_minutes_load",
                 "cand_usage_x_totmove"]
CAT_FEATS = ["sport_u", "market"]


# =========================================================================== helpers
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
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return o


def norm_name(s):
    if s is None or (isinstance(s, float) and math.isnan(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = s.replace("'", "").replace(".", " ")
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def canon_team(sport, t):
    if t is None or (isinstance(t, float) and math.isnan(t)):
        return None
    s = str(t).strip().upper()
    return TEAM_ALIAS.get(str(sport).upper(), {}).get(s, s)


def et_date_series(v):
    dt = pd.to_datetime(v, utc=True, errors="coerce")
    return dt.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")


def taker_fee_vec(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(np.round(7.0 * p * (1.0 - p), 8) - 1e-12) / 100.0


def fee_adjusted_roi(outcome, ask):
    """Flat $1 stake at ask with exact frozen_evaluator taker fee."""
    y = np.asarray(outcome, dtype=float)
    p = np.asarray(ask, dtype=float)
    ok = np.isfinite(y) & np.isfinite(p) & (p > 0) & (p < 1)
    p = p[ok]
    y = y[ok]
    if len(p) == 0:
        return np.array([])
    contracts = 1.0 / p
    # frozen_evaluator kalshi_fee(contracts=1/p, price=p): ceil(rate*C*p*(1-p))/100
    fee = np.ceil(np.round(FEE_MULT * contracts * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0
    profit = contracts * (y - p) - fee
    capital = contracts * p + fee
    return profit / capital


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


def duck_con():
    import duckdb
    WORK.mkdir(parents=True, exist_ok=True)
    tmp = "/tmp/fbq943_tmp"
    os.makedirs(tmp, exist_ok=True)
    con = duckdb.connect()
    con.execute("SET threads=1; SET memory_limit='450MB';")
    con.execute(f"SET temp_directory='{tmp}';")
    return con


def norm_ppf(p):
    from scipy.stats import norm
    return norm.ppf(np.clip(np.asarray(p, dtype=float), 0.02, 0.98))


# =========================================================================== build historical
def build_game_consensus(sport):
    """Aggregate game_snapshots to event x snapshot consensus (all books + pinnacle)."""
    path = str(GAME_SNAP[sport] / "*.parquet")
    out = WORK / f"cons_{sport.lower()}.parquet"
    con = duck_con()
    q = f"""
    COPY (
    WITH raw AS (
      SELECT event_id, snapshot_ts, cast(snapshot_ts AS TIMESTAMPTZ) sts,
             cast(commence_time AS TIMESTAMPTZ) cts, commence_time, home_team,
             away_team, lower(bookmaker) book, market, outcome, point, price
      FROM read_parquet('{path}', union_by_name=true)
      WHERE commence_time >= '2024-10-01' AND commence_time < '2026-09-01'
        AND market IN ('h2h','totals')
    ),
    imp AS (
      SELECT *, CASE WHEN price > 0 THEN 100.0/(price+100.0) ELSE -price/(-price+100.0) END imp
      FROM raw WHERE price IS NOT NULL AND price <> 0
    ),
    h2hb AS (
      SELECT event_id, snapshot_ts, sts, cts, commence_time, home_team, away_team, book,
             max(CASE WHEN outcome=home_team THEN imp END) ih,
             max(CASE WHEN outcome=away_team THEN imp END) ia
      FROM imp WHERE market='h2h' GROUP BY 1,2,3,4,5,6,7,8
    ),
    h2h AS (
      SELECT event_id, snapshot_ts, sts, min(cts) cts,
             any_value(home_team) home_team, any_value(away_team) away_team,
             avg(ih/(ih+ia)) AS home_prob_all,
             avg(CASE WHEN book IN ('pinnacle','circasports','lowvig','matchbook','bookmaker','betonlineag','betanysports','betanysports_eu') THEN ih/(ih+ia) END) AS home_prob_pin,
             count(DISTINCT CASE WHEN ih IS NOT NULL AND ia IS NOT NULL AND ih>0 AND ia>0 THEN book END) nbooks_h2h
      FROM h2hb WHERE ih IS NOT NULL AND ia IS NOT NULL AND ih>0 AND ia>0
      GROUP BY 1,2,3
    ),
    totb AS (
      SELECT event_id, snapshot_ts, sts, cts, commence_time, book, point,
             max(CASE WHEN lower(outcome)='over' THEN imp END) io,
             max(CASE WHEN lower(outcome)='under' THEN imp END) iu
      FROM imp WHERE market='totals' GROUP BY 1,2,3,4,5,6,7
    ),
    tot AS (
      SELECT event_id, snapshot_ts, sts, min(cts) cts,
             median(point) AS tot_line_all,
             avg(io/(io+iu)) AS over_prob_all,
             median(CASE WHEN book IN ('pinnacle','circasports','lowvig','matchbook','bookmaker','betonlineag','betanysports','betanysports_eu') THEN point END) AS tot_line_pin,
             avg(CASE WHEN book IN ('pinnacle','circasports','lowvig','matchbook','bookmaker','betonlineag','betanysports','betanysports_eu') THEN io/(io+iu) END) AS over_prob_pin,
             stddev_samp(io/(io+iu)) AS over_prob_sd_all,
             count(DISTINCT CASE WHEN io IS NOT NULL AND iu IS NOT NULL AND io>0 AND iu>0 THEN book END) nbooks_tot
      FROM totb WHERE io IS NOT NULL AND iu IS NOT NULL AND io>0 AND iu>0
      GROUP BY 1,2,3
    ),
    ev AS (
      SELECT event_id, any_value(commence_time) commence_time,
             any_value(home_team) home_team, any_value(away_team) away_team
      FROM raw GROUP BY 1
    )
    SELECT split_part('{sport}','|',1) AS sport, COALESCE(h.event_id,t.event_id) event_id,
           COALESCE(h.snapshot_ts,t.snapshot_ts) snapshot_ts,
           COALESCE(h.sts,t.sts) sts, ev.commence_time, ev.home_team, ev.away_team,
           h.home_prob_all, h.home_prob_pin,
           t.tot_line_all, t.over_prob_all, t.tot_line_pin, t.over_prob_pin,
           t.over_prob_sd_all, h.nbooks_h2h, t.nbooks_tot
    FROM h2h h FULL OUTER JOIN tot t
      ON h.event_id=t.event_id AND h.snapshot_ts=t.snapshot_ts
    LEFT JOIN ev ON ev.event_id=COALESCE(h.event_id,t.event_id)
    ) TO '{out}' (FORMAT PARQUET)
    """
    con.execute(q)
    n = int(con.execute(f"SELECT count(*) FROM read_parquet('{out}')").fetchone()[0])
    con.close()
    log(f"game consensus {sport}: event-snapshots={n}")


def build_hist_event_signals():
    """Per-sport open and T-60 consensus game signals."""
    all_ev = []
    meta = {}
    for sport in ["NBA", "NHL", "NFL"]:
        build_game_consensus(sport)
        cons = pd.read_parquet(WORK / f"cons_{sport.lower()}.parquet")
        cons["sts"] = pd.to_datetime(cons["sts"], utc=True, errors="coerce")
        cons["commence_ts"] = pd.to_datetime(cons["commence_time"], utc=True, errors="coerce")
        cons["implied_total_all"] = pd.to_numeric(cons["tot_line_all"], errors="coerce") + \
            SIGMA[sport] * norm_ppf(cons["over_prob_all"])
        cons["implied_total_pin"] = pd.to_numeric(cons["tot_line_pin"], errors="coerce") + \
            SIGMA[sport] * norm_ppf(cons["over_prob_pin"])
        # open from targets; fallback earliest observed snapshot where target open is absent
        tgt = pd.read_parquet(TARGETS[sport])
        tgt_open = tgt[tgt["role"].astype(str).str.lower() == "open"][["event_id", "snapshot_ts"]].drop_duplicates()
        tgt_open = tgt_open.rename(columns={"snapshot_ts": "open_snap_ts"})
        o = cons.merge(tgt_open, left_on=["event_id", "snapshot_ts"],
                       right_on=["event_id", "open_snap_ts"], how="inner")
        o = o.sort_values("sts").groupby("event_id").tail(1)
        n_open_target = int(o["event_id"].nunique())
        have_open = set(o["event_id"].unique())
        # earliest observed snapshot with both markets present (fallback)
        e_avail = cons[cons["home_prob_all"].notna() & cons["tot_line_all"].notna()].sort_values("sts").groupby("event_id").head(1)
        e_fb = e_avail[~e_avail["event_id"].isin(have_open)].copy()
        o = pd.concat([o, e_fb], ignore_index=True).sort_values("sts").groupby("event_id").tail(1)
        open_cols = {
            "home_prob_all": "open_ml_all", "home_prob_pin": "open_ml_pin",
            "tot_line_all": "open_total_line_all", "over_prob_all": "open_over_prob_all",
            "tot_line_pin": "open_total_line_pin", "over_prob_pin": "open_over_prob_pin",
            "implied_total_all": "open_total_all", "implied_total_pin": "open_total_pin",
            "over_prob_sd_all": "open_over_prob_sd_all",
            "nbooks_h2h": "open_nbooks_h2h", "nbooks_tot": "open_nbooks_tot",
        }
        op = o[["event_id"] + list(open_cols.keys())].rename(columns=open_cols)
        n_open_fallback = int(len(e_fb))
        log(f"open match {sport}: target={n_open_target} fallback={n_open_fallback}")
        # T-60: latest snapshot at or before commence - 60 min
        elig = cons[cons["sts"] <= cons["commence_ts"] - pd.Timedelta(minutes=60)].copy()
        t = elig.sort_values("sts").groupby("event_id").tail(1)
        t60_cols = {
            "home_prob_all": "t60_ml_all", "home_prob_pin": "t60_ml_pin",
            "tot_line_all": "t60_total_line_all", "over_prob_all": "t60_over_prob_all",
            "tot_line_pin": "t60_total_line_pin", "over_prob_pin": "t60_over_prob_pin",
            "implied_total_all": "t60_total_all", "implied_total_pin": "t60_total_pin",
            "over_prob_sd_all": "over_prob_sd_all",
            "nbooks_h2h": "nbooks_h2h", "nbooks_tot": "nbooks_tot",
        }
        t60p = t[["event_id"] + list(t60_cols.keys())].rename(columns=t60_cols)
        ev = op.merge(t60p, on="event_id", how="inner")
        # signals (team-relative ML handled when joining hist legs)
        ev["sig_total_all"] = ev["t60_total_all"] - ev["open_total_all"]
        ev["sig_total_pin"] = ev["t60_total_pin"] - ev["open_total_pin"]
        ev["d_ml_home_all"] = ev["t60_ml_all"] - ev["open_ml_all"]
        ev["d_ml_home_pin"] = ev["t60_ml_pin"] - ev["open_ml_pin"]
        ev["total_prob_move_all"] = ev["t60_over_prob_all"] - ev["open_over_prob_all"]
        ev["sport"] = sport
        all_ev.append(ev)
        meta[sport] = {
            "events_consensus": int(cons["event_id"].nunique()),
            "events_open_target_matched": int(n_open_target),
            "events_open_fallback_earliest": int(n_open_fallback),
            "events_open_matched": int(op["event_id"].nunique()),
            "events_t60_matched": int(t60p["event_id"].nunique()),
            "events_open_t60": int(ev["event_id"].nunique()),
            "events_pin_total": int(ev["sig_total_pin"].notna().sum()),
            "events_pin_ml": int(ev["t60_ml_pin"].notna().sum()),
        }
        log(f"hist game signals {sport}: {meta[sport]}")
        for c in ["cons", "o", "op", "elig", "t", "t60p", "ev"]:
            try:
                del locals()[c]
            except Exception:
                pass
    ev = pd.concat(all_ev, ignore_index=True)
    ev.to_parquet(WORK / "hist_event_signals.parquet", index=False)
    return meta


def build_hist_legs():
    """Extract main-line historical real-vig prop legs and map event_id + candidates."""
    con = duck_con()
    parts = []
    meta = {}
    # candidate prop quote aggregates at close from derived odds_hist prop_lines
    cand_tabs = []
    for sport, path, extra in [
        ("NBA", str(HIST_NBA), ""),
        ("NHL", str(HIST_NHL), ""),
        ("NFL", str(FS_PARLAY), " AND sport='NFL'"),
    ]:
        out = WORK / f"hist_legs_mapped_{sport.lower()}.parquet"
        plsport = {"NBA": "basketball_nba", "NHL": "icehockey_nhl", "NFL": "americanfootball_nfl"}[sport]
        plpath = str(PROP_LINES[sport])
        # map main lines (alt_dist==0) to prop_lines event_id; real-vig only
        if sport == "NBA":
            team_expr = "lower(team) AS team_key"
            home_expr = "home AS home_flag"
            excl = "pk_norm, team_key, home"
        else:
            team_expr = "NULL::VARCHAR AS team_key"
            home_expr = "NULL::INTEGER AS home_flag"
            excl = "pk_norm, team_key"
        q = f"""
        COPY (
        WITH hl0 AS (
          SELECT *, lower(player_key) AS pk_norm,
                 {team_expr},
                 {home_expr},
                 CASE market WHEN 'pts' THEN 'player_points' WHEN 'reb' THEN 'player_rebounds'
                             WHEN 'ast' THEN 'player_assists' WHEN 'tpm' THEN 'player_threes'
                             ELSE market END AS market_mapped
          FROM read_parquet('{path}')
          WHERE season IN ('2024-25','2025-26') {extra}
            AND price_source IN ('consensus_main','book_contract')
            AND alt_dist = 0
            AND line IS NOT NULL AND ask IS NOT NULL AND fair IS NOT NULL AND hit IS NOT NULL
            AND abs(ask - fair) >= 1e-9
            AND ask >= 0.05 AND ask <= 0.97
        ),
        map AS (
          SELECT DISTINCT slate_date_et AS d, lower(player) AS pk, market, line, event_id
          FROM read_parquet('{plpath}')
          WHERE slate_date_et >= '2024-09-01' AND slate_date_et < '2026-09-01'
        ),
        hm AS (
          SELECT d, pk, market, line, min(event_id) AS event_id
          FROM map GROUP BY 1,2,3,4
        )
        SELECT '{sport}' AS sport, hl0.* EXCLUDE({excl}), hm.event_id
        FROM hl0
        LEFT JOIN hm
        ON hl0.date = hm.d AND hl0.pk_norm = hm.pk
           AND hl0.market_mapped = hm.market
           AND abs(hl0.line - hm.line) < 1e-6
        ) TO '{out}' (FORMAT PARQUET)
        """
        con.execute(q)
        n = con.execute(f"SELECT count(*) n, count(event_id) mapped, count(distinct date) nd FROM read_parquet('{out}')").fetchdf().iloc[0].to_dict()
        log(f"hist legs mapped {sport}: {n}")
        meta[sport] = {k: int(v) for k, v in n.items()}
    # candidate prop quote aggregates from derived prop_lines parquet (odds_hist.db::prop_lines)
    for sport in ["NBA", "NHL", "NFL"]:
        out = WORK / f"cand_prop_{sport.lower()}.parquet"
        plpath = str(PROP_LINES[sport])
        q = f"""
        COPY (
        WITH pl AS (
          SELECT slate_date_et AS d, lower(player) AS pk, market, line, event_id,
                 snapshot_ts, hours_before_commence, lower(book) AS book,
                 over_fair_novig
          FROM read_parquet('{plpath}')
          WHERE slate_date_et >= '2024-09-01' AND slate_date_et < '2026-09-01'
            AND market IN ('player_points','player_rebounds','player_assists',
                           'player_threes','player_shots_on_goal','player_reception_yds',
                           'player_receptions','player_rush_yds')
        ),
        close_snap AS (
          SELECT d, pk, market, line, event_id,
                 max(snapshot_ts) AS close_ts
          FROM pl
          WHERE hours_before_commence >= 0
          GROUP BY 1,2,3,4,5
        )
        SELECT c.d, c.pk, c.market, c.line, c.event_id,
               count(DISTINCT p.book) AS cand_book_depth,
               stddev_samp(p.over_fair_novig) AS cand_fair_dispersion
        FROM close_snap c
        JOIN pl p ON p.event_id=c.event_id AND p.d=c.d AND p.pk=c.pk
          AND p.market=c.market AND abs(p.line-c.line)<1e-6 AND p.snapshot_ts=c.close_ts
        GROUP BY 1,2,3,4,5
        ) TO '{out}' (FORMAT PARQUET)
        """
        con.execute(q)
    con.close()
    return meta


def build_hist_panel():
    sig_meta = build_hist_event_signals()
    leg_meta = build_hist_legs()
    ev = pd.read_parquet(WORK / "hist_event_signals.parquet")
    ev["date_et"] = et_date_series(ev["commence_time"]) if "commence_time" in ev.columns else None
    frames = []
    cand_frames = []
    for sport in ["NBA", "NHL", "NFL"]:
        d = pd.read_parquet(WORK / f"hist_legs_mapped_{sport.lower()}.parquet")
        if len(d) == 0:
            continue
        c = pd.read_parquet(WORK / f"cand_prop_{sport.lower()}.parquet")
        cmap = {m: m for m in ["player_points", "player_rebounds", "player_assists",
                               "player_threes", "player_shots_on_goal",
                               "player_reception_yds", "player_receptions",
                               "player_rush_yds"]}
        d["market_mapped"] = d["market"].map(lambda m: HIST_MARKET_MAP.get(str(m), str(m)))
        d["pk_norm"] = d["player_key"].astype(str).str.lower()
        if "home" not in d.columns:
            d["home"] = np.nan
        if "home_flag" in d.columns:
            d["home"] = d["home_flag"]
        if "team" not in d.columns:
            d["team"] = None
        # candidate join
        c["line_cand"] = pd.to_numeric(c["line"], errors="coerce").round(4)
        c = c.rename(columns={"d": "date", "pk": "pk_norm", "market": "market_mapped"})
        d["line_cand"] = pd.to_numeric(d["line"], errors="coerce").round(4)
        d = d.merge(c[["date", "pk_norm", "market_mapped", "line_cand",
                       "cand_book_depth", "cand_fair_dispersion"]],
                    on=["date", "pk_norm", "market_mapped", "line_cand"],
                    how="left")
        d = d.drop(columns=[x for x in ["line_cand"] if x in d.columns])
        d["date"] = d["date"].astype(str)
        # event signals
        e = ev[ev["sport"] == sport].copy()
        d = d.merge(e[["event_id", "sig_total_all", "sig_total_pin",
                       "d_ml_home_all", "d_ml_home_pin", "open_total_all",
                       "t60_total_all", "t60_over_prob_all",
                       "total_prob_move_all", "over_prob_sd_all", "nbooks_tot",
                       "nbooks_h2h", "open_ml_all", "t60_ml_all",
                       "open_total_pin", "t60_total_pin"]],
                    on="event_id", how="left")
        # team-relative moneyline move (home/team sides present for NBA historical legs)
        home_num = pd.to_numeric(d.get("home"), errors="coerce").to_numpy(float)
        home_sign = np.where(home_num == 1, 1.0, np.where(home_num == 0, -1.0, np.nan))
        d["sig_ml_all"] = home_sign * pd.to_numeric(d["d_ml_home_all"], errors="coerce").to_numpy(float)
        d["sig_ml_pin"] = home_sign * pd.to_numeric(d["d_ml_home_pin"], errors="coerce").to_numpy(float)
        d["abs_sig_total_all"] = pd.to_numeric(d["sig_total_all"], errors="coerce").abs()
        d["abs_sig_ml_all"] = pd.to_numeric(d["sig_ml_all"], errors="coerce").abs()
        d["cand_game_dispersion"] = pd.to_numeric(d["over_prob_sd_all"], errors="coerce")
        # form gap candidate from pre-entry prior stats (existing hist features)
        sign_side = np.where(d["side"].astype(str).str.upper() == "YES", 1.0, -1.0)
        if sport == "NBA":
            gap = (pd.to_numeric(d["f_mean"], errors="coerce") - pd.to_numeric(d["line"], errors="coerce")) * sign_side / np.maximum(pd.to_numeric(d["f_sd"], errors="coerce").abs(), 1.0)
        elif sport == "NHL":
            gap = (pd.to_numeric(d["f_rate_prior"], errors="coerce") / 60.0 * pd.to_numeric(d["f_toi"], errors="coerce") - pd.to_numeric(d["line"], errors="coerce")) * sign_side
        else:
            gap = (pd.to_numeric(d["f_ewm5_stat"], errors="coerce") - pd.to_numeric(d["line"], errors="coerce")) * sign_side / np.maximum(pd.to_numeric(d["f_sd"], errors="coerce").abs(), 1.0)
        d["cand_form_gap"] = gap
        d["sport_u"] = sport.lower()
        d["side_yes"] = (d["side"].astype(str).str.upper() == "YES").astype(int)
        d["y_side"] = pd.to_numeric(d["hit"], errors="coerce")
        askv = pd.to_numeric(d["ask"], errors="coerce").to_numpy(float)
        d["logit_ask"] = np.log(np.clip(askv, 1e-5, 1 - 1e-5) / (1 - np.clip(askv, 1e-5, 1 - 1e-5)))
        d["date_dt"] = pd.to_datetime(d["date"], errors="coerce")
        d["day_of_season"] = d.groupby("season")["date_dt"].transform(lambda s: (s - s.min()).dt.days).astype(float)
        for c_ in BASE_HIST_FEATS + SIGNAL_HIST_FEATS + CAND_HIST_FEATS:
            if c_ not in d.columns:
                d[c_] = np.nan
            d[c_] = pd.to_numeric(d[c_], errors="coerce")
        frames.append(d)
        # candidate coverage
        cand_frames.append(d)
    d = pd.concat(frames, ignore_index=True, sort=False)
    keep = ["sport", "sport_u", "season", "date", "event_id", "gid", "player_key",
            "market", "market_mapped", "side", "side_yes", "line", "alt_dist",
            "ask", "fair", "hit", "y_side", "price_source"] + \
           [c for c in BASE_HIST_FEATS + SIGNAL_HIST_FEATS + CAND_HIST_FEATS if c in d.columns] + \
           ["team", "home", "opponent"]
    keep = list(dict.fromkeys([c for c in keep if c in d.columns]))
    d = d[keep].copy()
    d["fold"] = np.where(d["season"] == "2024-25", 1, np.where(d["season"] == "2025-26", 2, 0))
    d.to_parquet(INPUT_DIR / "hist_panel.parquet", index=False)
    # diagnostics
    by_seas = d.groupby("season").agg(rows=("y_side", "size"), dates=("date", "nunique"),
                                      events=("event_id", "nunique"),
                                      sig_total=("sig_total_all", lambda s: int(s.notna().sum())),
                                      sig_ml=("sig_ml_all", lambda s: int(s.notna().sum()))).to_dict("index")
    # 2023-24 availability check from raw legs (no game snapshots)
    audit = {
        "hist_rows": int(len(d)),
        "hist_by_season": {str(k): {kk: int(vv) for kk, vv in v.items()} for k, v in by_seas.items()},
        "hist_price_sources": d["price_source"].value_counts().to_dict(),
        "hist_translated_main_fair_used": 0,
        "hist_ask_eq_fair_rows": int(((d["ask"] - d["fair"]).abs() < 1e-12).sum()),
        "hist_sig_total_nonnull": int(d["sig_total_all"].notna().sum()),
        "hist_sig_total_pin_nonnull": int(d["sig_total_pin"].notna().sum()),
        "hist_sig_ml_nonnull": int(d["sig_ml_all"].notna().sum()),
        "hist_candidate_coverage": {c: int(d[c].notna().sum()) for c in CAND_HIST_FEATS},
        "hist_game_signals": sig_meta,
        "hist_leg_mapping": leg_meta,
        "hist_event_duplicate_signal_rows": int(d.duplicated(subset=["event_id", "side", "market_mapped", "line"]).sum()),
        "hist_game_snapshot_2023_24_available": False,
    }
    log(f"hist panel rows={len(d)} seasons={list(d['season'].unique())}")
    return audit


# =========================================================================== build F3
def build_f3():
    log("build F3 Dec-2026 panels from quote_time_log + results.jsonl + book_game_snapshots_dec")
    con = duck_con()
    res_pq = WORK / "f3_results.parquet"
    con.execute(f"""
    COPY (
      SELECT ticker, any_value(result) AS result
      FROM read_json_auto('{RESULTS}')
      WHERE status = 'finalized' AND result IN ('yes','no')
      GROUP BY 1
    ) TO '{res_pq}' (FORMAT PARQUET)
    """)
    # full coverage audit (guardrail 2)
    aud = con.execute(f"""
    WITH r AS (
      SELECT s.ticker, s.side, s.sport, s.game_start_utc, s.minutes_to_tip,
             ROW_NUMBER() OVER (PARTITION BY s.ticker, s.side
               ORDER BY s.minutes_to_tip ASC, s.snapshot_ts_utc DESC) AS rn
      FROM read_parquet('{QTL_GLOB}', union_by_name=true) s
      JOIN read_parquet('{res_pq}') res USING(ticker)
      WHERE s.pregame = true AND s.ask_valid = true AND s.minutes_to_tip > 0
        AND lower(s.sport) IN ('nba','nhl','nfl','ncaab')
    )
    SELECT count(*) AS side_legs, count(DISTINCT ticker) AS tickers,
           count(DISTINCT CAST(date_trunc('day', CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York') AS DATE)) AS et_dates,
           min(CAST(date_trunc('day', CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York') AS DATE)) AS date_min,
           max(CAST(date_trunc('day', CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York') AS DATE)) AS date_max
    FROM r WHERE rn = 1
    """).fetchdf().iloc[0].to_dict()
    f3_audit = {
        "side_legs": int(aud["side_legs"]),
        "tickers": int(aud["tickers"]),
        "et_dates": int(aud["et_dates"]),
        "date_min": str(aud["date_min"]),
        "date_max": str(aud["date_max"]),
        "gate_pass": bool(int(aud["et_dates"]) >= 15 and int(aud["side_legs"]) >= 23000),
    }
    log(f"F3 full coverage audit: {f3_audit}")

    qtl_pq = WORK / "qtl_needed.parquet"
    con.execute(f"""
    COPY (
      SELECT sport, series, market_type, event_ticker, game_key, ticker,
             yes_sub_title, line, game_id, game_start_utc, minutes_to_tip,
             pregame, bid, ask, mid, ask_valid, side, player, team,
             snapshot_id, snapshot_ts_utc,
             substr(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS VARCHAR), 1, 10) AS et_date
      FROM read_parquet('{QTL_GLOB}', union_by_name=true)
      WHERE pregame = true AND minutes_to_tip > 0
        AND series IN ({','.join("'" + s + "'" for s in QTL_SERIES)})
        AND lower(side) IN ('yes','no')
        AND bid IS NOT NULL AND ask IS NOT NULL AND mid IS NOT NULL
        AND CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) >= DATE '2026-12-03'
        AND CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) <= DATE '2026-12-27'
    ) TO '{qtl_pq}' (FORMAT PARQUET)
    """)
    n_qtl = int(con.execute(f"SELECT count(*) FROM read_parquet('{qtl_pq}')").fetchone()[0])
    log(f"qtl_needed rows={n_qtl}")

    # main-rung F3 prop rows (both sides of ATM ticker per player-market-snapshot)
    prop_pq = WORK / "f3_prop_main_raw.parquet"
    side_lt = "('yes','no')"
    con.execute(f"""
    COPY (
    WITH base AS (
      SELECT q.*, lower(q.side) AS side_l, q.side, r.result AS result_yes,
             CASE WHEN lower(q.side)='yes' THEN (r.result='yes')::INT ELSE (r.result='no')::INT END AS outcome
      FROM read_parquet('{qtl_pq}') q
      JOIN read_parquet('{res_pq}') r USING(ticker)
      WHERE q.series IN ({','.join("'" + s + "'" for s in PROP_SERIES)})
        AND lower(q.side) IN {side_lt}
        AND q.ask_valid = true AND q.bid > 0 AND q.ask < 1
        AND (q.ask - q.bid) <= 0.0500001
        AND q.ask >= 0.05 AND q.ask <= 0.97
        AND q.et_date >= '2026-12-03' AND q.et_date <= '2026-12-27'
    ),
    y AS (SELECT * FROM base WHERE side_l='yes'),
    cnt AS (
      SELECT game_key, snapshot_id, player, series, count(*) AS n_rungs,
             count(DISTINCT line) AS n_lines
      FROM y GROUP BY 1,2,3,4
    ),
    pick AS (
      SELECT * FROM (
        SELECT y.*, ROW_NUMBER() OVER (
          PARTITION BY game_key, snapshot_id, player, series
          ORDER BY abs(y.mid - 0.5), (y.ask - y.bid), y.line) AS rn
        FROM y
      ) WHERE rn = 1
    )
    SELECT b.*, c.n_rungs, c.n_lines, abs(b.mid - 0.5) AS atm_dist
    FROM base b
    JOIN pick p ON p.ticker = b.ticker AND p.snapshot_id = b.snapshot_id AND p.game_key = b.game_key
    JOIN cnt c ON c.game_key = b.game_key AND c.snapshot_id = b.snapshot_id
               AND c.player = b.player AND c.series = b.series
    ) TO '{prop_pq}' (FORMAT PARQUET)
    """)
    n_prop = int(con.execute(f"SELECT count(*) FROM read_parquet('{prop_pq}')").fetchone()[0])
    log(f"f3 main-rung prop rows={n_prop}")

    # B1 close benchmark from sharp_event_odds close props
    b1_pq = WORK / "b1_close_raw.parquet"
    con.execute(f"""
    COPY (
    WITH sh AS (
      SELECT lower(sport) AS sport_u, lower(market) AS market, lower(outcome) AS outcome,
             player, point, price, lower(bookmaker) AS book, commence_time, snapshot_ts
      FROM read_parquet('{SHARP_EVENT}')
      WHERE kind = 'close' AND lower(sport) IN ('nba','nhl')
        AND lower(market) IN ({','.join("'" + m + "'" for m in SHARP_PROP_MARKETS)})
        AND commence_time >= '2026-12-03' AND commence_time < '2026-12-28'
    ),
    imp AS (
      SELECT *, CASE WHEN price > 0 THEN 100.0/(price+100.0) ELSE -price/(-price+100.0) END AS imp
      FROM sh WHERE price IS NOT NULL AND price <> 0
    ),
    piv AS (
      SELECT sport_u, market, player, point, book, commence_time, snapshot_ts,
             max(CASE WHEN outcome='over' THEN imp END) AS io,
             max(CASE WHEN outcome='under' THEN imp END) AS iu
      FROM imp GROUP BY 1,2,3,4,5,6,7
    ),
    latest AS (
      SELECT sport_u, market, player, point, book, max(snapshot_ts) AS max_ts
      FROM piv GROUP BY 1,2,3,4,5
    )
    SELECT p.sport_u, p.market, p.player, p.point, min(p.commence_time) AS commence_time,
           avg(p.io/(p.io+p.iu)) AS b1_close_over, count(DISTINCT p.book) AS b1_books
    FROM piv p JOIN latest l ON l.sport_u=p.sport_u AND l.market=p.market
      AND l.player=p.player AND l.point=p.point AND l.book=p.book AND l.max_ts=p.snapshot_ts
    WHERE p.io IS NOT NULL AND p.iu IS NOT NULL AND p.io > 0 AND p.iu > 0
    GROUP BY 1,2,3,4
    ) TO '{b1_pq}' (FORMAT PARQUET)
    """)
    b1 = pd.read_parquet(b1_pq)
    b1["et_date"] = et_date_series(b1["commence_time"])
    b1["player_key"] = b1["player"].map(norm_name)
    b1["line_r"] = pd.to_numeric(b1["point"], errors="coerce").round(4)
    b1g = b1.groupby(["sport_u", "market", "player_key", "line_r", "et_date"]).agg(
        b1_close_over=("b1_close_over", "mean"), b1_books=("b1_books", "max")).reset_index()
    log(f"B1 close groups={len(b1g)} dates={b1g['et_date'].nunique()}")

    # sharp game snapshots for Dec-2026 (book_game_snapshots_dec)
    sharp_cons = WORK / "sharp_dec_cons.parquet"
    con.execute(f"""
    COPY (
    WITH raw AS (
      SELECT lower(sport) AS sport_u, event_id, snapshot_ts,
             cast(snapshot_ts AS TIMESTAMPTZ) AS sts, cast(commence_time AS TIMESTAMPTZ) AS cts,
             commence_time, home_team, away_team, lower(bookmaker) AS book, market,
             lower(outcome) AS outcome_l, outcome, point, price
      FROM read_parquet('{BOOK_GAME_DEC}')
      WHERE lower(sport) IN ('nba','nhl') AND market IN ('h2h','totals')
        AND cast(commence_time AS TIMESTAMPTZ) >= TIMESTAMPTZ '2026-12-03 00:00:00+00'
        AND cast(commence_time AS TIMESTAMPTZ) < TIMESTAMPTZ '2026-12-28 00:00:00+00'
    ),
    imp AS (
      SELECT *, CASE WHEN price > 0 THEN 100.0/(price+100.0) ELSE -price/(-price+100.0) END AS imp
      FROM raw WHERE price IS NOT NULL AND price <> 0
    ),
    h2hb AS (
      SELECT sport_u, event_id, snapshot_ts, sts, cts, commence_time, home_team, away_team, book,
             max(CASE WHEN outcome=home_team THEN imp END) ih,
             max(CASE WHEN outcome=away_team THEN imp END) ia
      FROM imp WHERE market='h2h' GROUP BY 1,2,3,4,5,6,7,8,9
    ),
    h2h AS (
      SELECT sport_u, event_id, snapshot_ts, sts, min(cts) cts,
             any_value(commence_time) commence_time, any_value(home_team) home_team,
             any_value(away_team) away_team,
             avg(ih/(ih+ia)) AS home_prob_all,
             avg(CASE WHEN book IN ('pinnacle','circasports','lowvig','matchbook','bookmaker','betonlineag','betanysports','betanysports_eu') THEN ih/(ih+ia) END) AS home_prob_pin,
             count(DISTINCT CASE WHEN ih IS NOT NULL AND ia IS NOT NULL AND ih>0 AND ia>0 THEN book END) nbooks_h2h
      FROM h2hb WHERE ih IS NOT NULL AND ia IS NOT NULL AND ih>0 AND ia>0
      GROUP BY 1,2,3,4
    ),
    totb AS (
      SELECT sport_u, event_id, snapshot_ts, sts, cts, commence_time, book, point,
             max(CASE WHEN outcome_l='over' THEN imp END) io,
             max(CASE WHEN outcome_l='under' THEN imp END) iu
      FROM imp WHERE market='totals' GROUP BY 1,2,3,4,5,6,7
    ),
    tot AS (
      SELECT sport_u, event_id, snapshot_ts, sts, min(cts) cts,
             median(point) AS tot_line_all, avg(io/(io+iu)) AS over_prob_all,
             median(CASE WHEN book IN ('pinnacle','circasports','lowvig','matchbook','bookmaker','betonlineag','betanysports','betanysports_eu') THEN point END) AS tot_line_pin,
             avg(CASE WHEN book IN ('pinnacle','circasports','lowvig','matchbook','bookmaker','betonlineag','betanysports','betanysports_eu') THEN io/(io+iu) END) AS over_prob_pin,
             count(DISTINCT CASE WHEN io IS NOT NULL AND iu IS NOT NULL AND io>0 AND iu>0 THEN book END) nbooks_tot
      FROM totb WHERE io IS NOT NULL AND iu IS NOT NULL AND io>0 AND iu>0
      GROUP BY 1,2,3,4
    ),
    ev AS (
      SELECT sport_u, event_id, any_value(commence_time) commence_time,
             any_value(home_team) home_team, any_value(away_team) away_team
      FROM raw GROUP BY 1,2
    )
    SELECT ev.sport_u, COALESCE(h.event_id,t.event_id) event_id,
           COALESCE(h.snapshot_ts,t.snapshot_ts) snapshot_ts,
           COALESCE(h.sts,t.sts) sts, ev.commence_time, ev.home_team, ev.away_team,
           h.home_prob_all, h.home_prob_pin, h.nbooks_h2h,
           t.tot_line_all, t.over_prob_all, t.tot_line_pin, t.over_prob_pin, t.nbooks_tot
    FROM h2h h FULL OUTER JOIN tot t ON h.sport_u=t.sport_u AND h.event_id=t.event_id AND h.snapshot_ts=t.snapshot_ts
    LEFT JOIN ev ON ev.event_id=COALESCE(h.event_id,t.event_id) AND ev.sport_u=COALESCE(h.sport_u,t.sport_u)
    ) TO '{sharp_cons}' (FORMAT PARQUET)
    """)
    con.close()

    # ---------------- pandas: game states (Kalshi totals/ML + sharp Dec + B1 join)
    q = pd.read_parquet(qtl_pq, columns=[
        "sport", "series", "game_key", "ticker", "line", "game_id", "game_start_utc",
        "minutes_to_tip", "bid", "ask", "mid", "ask_valid", "side", "yes_sub_title",
        "snapshot_id", "snapshot_ts_utc", "et_date"])
    game_rows = q[q["series"].isin(GAME_SERIES)].copy()
    game_rows["side_l"] = game_rows["side"].astype(str).str.lower()
    game_rows["sport_u"] = game_rows["sport"].astype(str).str.lower()
    game_rows["snap_ts"] = pd.to_datetime(game_rows["snapshot_ts_utc"], utc=True, errors="coerce").dt.tz_convert(None)
    game_rows["bid"] = pd.to_numeric(game_rows["bid"], errors="coerce")
    game_rows["ask"] = pd.to_numeric(game_rows["ask"], errors="coerce")
    game_rows["mid"] = pd.to_numeric(game_rows["mid"], errors="coerce")
    game_rows["line"] = pd.to_numeric(game_rows["line"], errors="coerce")
    game_rows["minutes_to_tip"] = pd.to_numeric(game_rows["minutes_to_tip"], errors="coerce")
    game_rows = game_rows[(game_rows["ask_valid"] == True) & (game_rows["bid"] > 0) &
                          (game_rows["ask"] < 1) & (game_rows["side_l"].isin(["yes", "no"]))]
    game_rows["spread"] = game_rows["ask"] - game_rows["bid"]

    # full team-name -> raw game ticker code map
    gm = game_rows[(game_rows["side_l"] == "yes") & (game_rows["series"].str.endswith("GAME"))].copy()
    gm["raw_code"] = gm["ticker"].astype(str).str.rsplit("-", n=1).str[-1].str.upper()
    gm["team_full_key"] = gm["yes_sub_title"].map(norm_name)
    team_map = gm.groupby(["sport_u", "team_full_key"])["raw_code"].agg(
        lambda s: s.value_counts().index[0]).reset_index()
    team_map["team_c"] = [canon_team(s, c) for s, c in zip(team_map["sport_u"], team_map["raw_code"])]
    team_map.to_parquet(WORK / "kalshi_team_map.parquet", index=False)

    # Kalshi total implied total per game/snapshot via linear interpolation at over mid=0.5
    tot = game_rows[(game_rows["side_l"] == "yes") & (game_rows["series"].str.endswith("TOTAL")) &
                    (game_rows["spread"] <= 0.0500001) & game_rows["line"].notna() &
                    game_rows["mid"].between(0.01, 0.99)].copy()
    tot_meta = tot.groupby(["game_key", "snapshot_id"]).agg(
        sport_u=("sport_u", "first"), game_id=("game_id", "first"),
        et_date=("et_date", "first"), minutes_to_tip=("minutes_to_tip", "first"),
        snap_ts=("snap_ts", "first")).reset_index()
    rows_t = []
    for (gk, sid), g in tot.groupby(["game_key", "snapshot_id"], sort=False):
        gg = g.groupby("line", as_index=False)["mid"].mean().sort_values("line")
        if len(gg) < 2:
            continue
        p = gg["mid"].to_numpy(float)
        L = gg["line"].to_numpy(float)
        above = p >= 0.5
        if not above.any() or above.all():
            continue
        a_idx = np.where(above)[0].max()
        b_idx = a_idx + 1
        if b_idx >= len(L):
            continue
        pA, pB = p[a_idx], p[b_idx]
        LA, LB = L[a_idx], L[b_idx]
        if pA == pB:
            imp = float(LA)
        else:
            imp = float(LA + (pA - 0.5) / (pA - pB) * (LB - LA))
        nearest_line = float(L[np.argmin(np.abs(p - 0.5))])
        rows_t.append((gk, sid, imp, nearest_line, len(gg)))
    tot_state = pd.DataFrame(rows_t, columns=["game_key", "snapshot_id", "k_implied_total",
                                              "k_tot_line", "k_tot_nrungs"])
    tot_state = tot_state.merge(tot_meta, on=["game_key", "snapshot_id"], how="left")
    tot_state = tot_state.sort_values(["game_key", "snap_ts", "snapshot_id"]).reset_index(drop=True)
    for lag in [1, 2]:
        tot_state[f"k_d_tot_{lag}"] = tot_state.groupby("game_key")["k_implied_total"].shift(lag)
        tot_state[f"k_dt_tot_{lag}"] = tot_state.groupby("game_key")["snap_ts"].shift(lag)
        tot_state[f"k_dt_tot_{lag}_min"] = (tot_state["snap_ts"] - tot_state[f"k_dt_tot_{lag}"]).dt.total_seconds() / 60.0
        tot_state[f"k_d_tot_{lag}"] = tot_state["k_implied_total"] - tot_state[f"k_d_tot_{lag}"]
    tot_state = tot_state.rename(columns={"snap_ts": "g_snap_ts"}).drop(columns=["k_dt_tot_1", "k_dt_tot_2"], errors="ignore")

    # Kalshi team moneyline probs
    ml = gm[(gm["spread"] <= 0.0500001) & gm["mid"].between(0.01, 0.99)].copy()
    ml["team_c"] = [canon_team(s, c) for s, c in zip(ml["sport_u"], ml["raw_code"])]
    ml_state = ml.groupby(["game_key", "snapshot_id", "team_c"]).agg(
        sport_u=("sport_u", "first"), game_id=("game_id", "first"),
        et_date=("et_date", "first"), minutes_to_tip=("minutes_to_tip", "first"),
        snap_ts=("snap_ts", "first"), k_ml_prob=("mid", "mean")).reset_index()
    ml_state = ml_state.sort_values(["game_key", "team_c", "snap_ts", "snapshot_id"]).reset_index(drop=True)
    for lag in [1, 2]:
        prev = ml_state.groupby(["game_key", "team_c"])["k_ml_prob"].shift(lag)
        ml_state[f"k_d_ml_{lag}"] = ml_state["k_ml_prob"] - prev
        prev_t = ml_state.groupby(["game_key", "team_c"])["snap_ts"].shift(lag)
        ml_state[f"k_dt_ml_{lag}_min"] = (ml_state["snap_ts"] - prev_t).dt.total_seconds() / 60.0
    ml_state = ml_state.rename(columns={"snap_ts": "g_snap_ts"})
    log(f"Kalshi game states: total rows={len(tot_state)} ml rows={len(ml_state)}")

    # sharp Dec game consensus -> map to Kalshi game_key
    sc = pd.read_parquet(sharp_cons)
    sc["sts"] = pd.to_datetime(sc["sts"], utc=True, errors="coerce").dt.tz_convert(None)
    sc["et_date"] = et_date_series(sc["commence_time"])
    sc["home_full_key"] = sc["home_team"].map(norm_name)
    sc["away_full_key"] = sc["away_team"].map(norm_name)
    tm = team_map.rename(columns={"team_full_key": "home_full_key", "raw_code": "home_raw"})[["sport_u", "home_full_key", "home_raw"]]
    sc = sc.merge(tm, on=["sport_u", "home_full_key"], how="left")
    tm2 = team_map.rename(columns={"team_full_key": "away_full_key", "raw_code": "away_raw"})[["sport_u", "away_full_key", "away_raw"]]
    sc = sc.merge(tm2, on=["sport_u", "away_full_key"], how="left")
    sc["token"] = pd.to_datetime(sc["et_date"], errors="coerce").dt.strftime("%y%b%d").str.upper()
    sc["game_key"] = sc["sport_u"].str.upper() + "|" + sc["token"].fillna("") + sc["away_raw"].fillna("") + sc["home_raw"].fillna("")
    q_keys = set(tot_state["game_key"].dropna().unique()) | set(ml_state["game_key"].dropna().unique())
    sc = sc[sc["game_key"].isin(q_keys)].copy()
    log(f"sharp Dec mapped rows={len(sc)} events={sc['event_id'].nunique() if len(sc) else 0}")
    sharp_games_matched = int(sc["game_key"].nunique()) if len(sc) else 0
    sharp_events_matched = int(sc["event_id"].nunique()) if len(sc) else 0
    sc["s_implied_total"] = pd.to_numeric(sc["tot_line_all"], errors="coerce") + 12.0 * np.where(sc["sport_u"] == "nhl", 0.25, 1.0) * norm_ppf(sc["over_prob_all"])
    # use sport-specific sigma for sharp total
    sc["s_implied_total"] = np.where(sc["sport_u"] == "nhl",
        pd.to_numeric(sc["tot_line_all"], errors="coerce") + SIGMA["NHL"] * norm_ppf(sc["over_prob_all"]),
        pd.to_numeric(sc["tot_line_all"], errors="coerce") + SIGMA["NBA"] * norm_ppf(sc["over_prob_all"]))
    sharp_tot_state = sc[sc["s_implied_total"].notna()].sort_values(["game_key", "sts"]).copy()
    sharp_tot_state = sharp_tot_state.groupby(["game_key", "sts"], as_index=False).last()
    sharp_tot_state["s_d_tot_1"] = sharp_tot_state["s_implied_total"] - sharp_tot_state.groupby("game_key")["s_implied_total"].shift(1)
    sharp_tot_state["s_d_tot_2"] = sharp_tot_state["s_implied_total"] - sharp_tot_state.groupby("game_key")["s_implied_total"].shift(2)
    sharp_tot_state["s_prev_ts"] = sharp_tot_state.groupby("game_key")["sts"].shift(1)
    sharp_tot_state["s_dt_tot_1_min"] = (sharp_tot_state["sts"] - sharp_tot_state["s_prev_ts"]).dt.total_seconds() / 60.0
    sharp_tot_state = sharp_tot_state.rename(columns={"sts": "s_snap_ts"})
    sharp_total_cols = ["game_key", "s_snap_ts", "s_implied_total", "s_d_tot_1", "s_d_tot_2", "s_dt_tot_1_min"]
    # sharp team ML: home prob & away prob (only consensus all-books h2h; pin not required)
    sc_h = sc[sc["home_prob_all"].notna() & sc["home_raw"].notna()].copy()
    sc_h["team_c"] = [canon_team(s, c) for s, c in zip(sc_h["sport_u"], sc_h["home_raw"])]
    sc_h["s_ml_prob"] = sc_h["home_prob_all"]
    sc_a = sc[sc["home_prob_all"].notna() & sc_h["away_raw"].notna()].copy() if False else sc[sc["home_prob_all"].notna() & sc["away_raw"].notna()].copy()
    sc_a["team_c"] = [canon_team(s, c) for s, c in zip(sc_a["sport_u"], sc_a["away_raw"])]
    sc_a["s_ml_prob"] = 1.0 - sc_a["home_prob_all"]
    sharp_ml_state = pd.concat([
        sc_h[["game_key", "team_c", "sts", "s_ml_prob"]],
        sc_a[["game_key", "team_c", "sts", "s_ml_prob"]],
    ], ignore_index=True).rename(columns={"sts": "s_snap_ts"})
    sharp_ml_state = sharp_ml_state.sort_values(["game_key", "team_c", "s_snap_ts"])
    sharp_ml_state = sharp_ml_state.groupby(["game_key", "team_c", "s_snap_ts"], as_index=False)["s_ml_prob"].mean()
    sharp_ml_state["s_d_ml_1"] = sharp_ml_state["s_ml_prob"] - sharp_ml_state.groupby(["game_key", "team_c"])["s_ml_prob"].shift(1)
    sharp_ml_state["s_d_ml_2"] = sharp_ml_state["s_ml_prob"] - sharp_ml_state.groupby(["game_key", "team_c"])["s_ml_prob"].shift(2)
    sharp_ml_cols = ["game_key", "team_c", "s_snap_ts", "s_ml_prob", "s_d_ml_1", "s_d_ml_2"]

    # prop panel load + team canonical
    p = pd.read_parquet(prop_pq)
    p["sport_u"] = p["sport"].astype(str).str.lower()
    p["market"] = p["series"].map(SERIES_TO_MARKET)
    p["player_key"] = p["player"].map(norm_name)
    p["team_c"] = [canon_team(s, t) for s, t in zip(p["sport_u"], p["team"])]
    p["side_l"] = p["side"].astype(str).str.lower()
    p["side_yes"] = (p["side_l"] == "yes").astype(int)
    p["snap_ts"] = pd.to_datetime(p["snapshot_ts_utc"], utc=True, errors="coerce").dt.tz_convert(None)
    p["bid"] = pd.to_numeric(p["bid"], errors="coerce")
    p["ask"] = pd.to_numeric(p["ask"], errors="coerce")
    p["mid"] = pd.to_numeric(p["mid"], errors="coerce")
    p["spread"] = p["ask"] - p["bid"]
    p["outcome"] = pd.to_numeric(p["outcome"], errors="coerce")
    p["minutes_to_tip"] = pd.to_numeric(p["minutes_to_tip"], errors="coerce")
    p["line"] = pd.to_numeric(p["line"], errors="coerce")
    p["logit_ask"] = np.log(np.clip(p["ask"].to_numpy(float), 1e-5, 1 - 1e-5) /
                            (1 - np.clip(p["ask"].to_numpy(float), 1e-5, 1 - 1e-5)))

    # strict-prior and forward game signal merges
    def merge_state(df, state, right_cols, key_team=False, direction="backward"):
        d = df.sort_values("snap_ts").copy()
        s = state.sort_values("g_snap_ts" if "g_snap_ts" in state.columns else "s_snap_ts").copy()
        rtime = "g_snap_ts" if "g_snap_ts" in s.columns else "s_snap_ts"
        by = ["game_key", "team_c"] if key_team else ["game_key"]
        d = pd.merge_asof(d, s[by + [rtime] + right_cols].sort_values(rtime),
                          left_on="snap_ts", right_on=rtime, by=by,
                          direction=direction, allow_exact_matches=False)
        return d

    p = merge_state(p, tot_state, ["g_snap_ts", "k_implied_total", "k_tot_line", "k_tot_nrungs",
                                   "k_d_tot_1", "k_d_tot_2", "k_dt_tot_1_min"], key_team=False, direction="backward")
    p = p.rename(columns={"g_snap_ts": "g_prev_ts"})
    p = merge_state(p, tot_state, ["g_snap_ts", "k_d_tot_1"], key_team=False, direction="forward")
    p = p.rename(columns={"g_snap_ts": "g_next_ts", "k_d_tot_1": "k_d_tot_next_1"})
    p = merge_state(p, ml_state, ["g_snap_ts", "k_ml_prob", "k_d_ml_1", "k_d_ml_2"], key_team=True, direction="backward")
    p = p.rename(columns={"g_snap_ts": "g_prev_ts_ml"})
    if len(sharp_tot_state):
        p = merge_state(p, sharp_tot_state, ["s_snap_ts", "s_implied_total", "s_d_tot_1", "s_d_tot_2", "s_dt_tot_1_min"],
                        key_team=False, direction="backward")
        p = p.rename(columns={"s_snap_ts": "s_prev_ts"})
    else:
        for c in ["s_prev_ts", "s_implied_total", "s_d_tot_1", "s_d_tot_2", "s_dt_tot_1_min"]:
            p[c] = np.nan
    if len(sharp_ml_state):
        p = merge_state(p, sharp_ml_state, ["s_snap_ts", "s_ml_prob", "s_d_ml_1", "s_d_ml_2"],
                        key_team=True, direction="backward")
        p = p.rename(columns={"s_snap_ts": "s_prev_ts_ml"})
    else:
        for c in ["s_prev_ts_ml", "s_ml_prob", "s_d_ml_1", "s_d_ml_2"]:
            p[c] = np.nan
    p["signal_lag_min"] = (p["snap_ts"] - p["g_prev_ts"]).dt.total_seconds() / 60.0
    p["sharp_lag_min"] = (p["snap_ts"] - p["s_prev_ts"]).dt.total_seconds() / 60.0

    # B1 close merge
    p["line_r"] = pd.to_numeric(p["line"], errors="coerce").round(4)
    p = p.merge(b1g, on=["sport_u", "market", "player_key", "line_r", "et_date"], how="left")
    p["b1_close_side"] = np.where(p["side_yes"] == 1, p["b1_close_over"], 1.0 - p["b1_close_over"])

    # DNP exclusion + box candidate usage features
    box_frames = []
    box_nba = pd.read_parquet(BOX_NBA)
    box_nba["sport_u"] = "nba"
    box_nba["date"] = box_nba["date"].astype(str)
    box_nba["player_key"] = box_nba["player"].map(norm_name)
    box_nba["team_c"] = [canon_team("nba", t) for t in box_nba["team"]]
    box_nba["dnp_flag"] = box_nba["dnp"].astype(bool)
    box_nba["value"] = pd.to_numeric(box_nba["pts"], errors="coerce").fillna(0) + \
        pd.to_numeric(box_nba["reb"], errors="coerce").fillna(0) + \
        pd.to_numeric(box_nba["ast"], errors="coerce").fillna(0)
    box_nba["minutes"] = pd.to_numeric(box_nba["minutes"], errors="coerce")
    box_nba["played"] = (~box_nba["dnp_flag"]) & (box_nba["minutes"] > 0)
    box_frames.append(box_nba[["sport_u", "game_id", "date", "team_c", "player_key", "dnp_flag", "played", "value", "minutes"]])
    box_nhl = pd.read_parquet(BOX_NHL)
    box_nhl["sport_u"] = "nhl"
    box_nhl["date"] = box_nhl["date"].astype(str)
    box_nhl["player_key"] = box_nhl["player"].map(norm_name)
    box_nhl["team_c"] = [canon_team("nhl", t) for t in box_nhl["team"]]
    box_nhl["minutes"] = pd.to_numeric(box_nhl["minutes"], errors="coerce")
    box_nhl["played"] = box_nhl["minutes"].notna() & (box_nhl["minutes"] > 0)
    box_nhl["dnp_flag"] = ~box_nhl["played"]
    # values: shots on goal + 2*goals + assists (box has sog/goals/ast/pts)
    sog = pd.to_numeric(box_nhl.get("sog"), errors="coerce").fillna(0)
    goals = pd.to_numeric(box_nhl.get("goals"), errors="coerce").fillna(0)
    ast = pd.to_numeric(box_nhl.get("ast"), errors="coerce").fillna(0)
    box_nhl["value"] = sog + 2.0 * goals + ast
    box_frames.append(box_nhl[["sport_u", "game_id", "date", "team_c", "player_key", "dnp_flag", "played", "value", "minutes"]])
    box = pd.concat(box_frames, ignore_index=True)
    # map DNP by game_id + player; fallback date + team_c + player
    p["player_key"] = p["player"].map(norm_name)
    dnp_key_g = box[box["dnp_flag"]][["sport_u", "game_id", "player_key"]].drop_duplicates()
    dnp_key_d = box[box["dnp_flag"]][["sport_u", "date", "team_c", "player_key"]].drop_duplicates()
    p = p.merge(dnp_key_g.assign(_dnp_g=1), on=["sport_u", "game_id", "player_key"], how="left")
    p = p.merge(dnp_key_d.assign(_dnp_d=1), left_on=["sport_u", "et_date", "team_c", "player_key"],
                right_on=["sport_u", "date", "team_c", "player_key"], how="left")
    p["dnp_excluded"] = ((p["_dnp_g"] == 1) | (p["_dnp_d"] == 1)).astype(int)
    p = p.drop(columns=[c for c in ["_dnp_g", "_dnp_d", "date"] if c in p.columns])
    # box coverage flag: any box row for that game/date
    box_game_ids = set(box["game_id"].astype(str))
    p["box_game_covered"] = p["game_id"].astype(str).isin(box_game_ids).astype(int)

    # prior usage features strictly before ET date
    boxp = box[box["played"]].copy()
    all_dates = sorted(p["et_date"].dropna().unique().tolist())
    feat_rows = []
    for (spu, pk), g in boxp.sort_values("date").groupby(["sport_u", "player_key"]):
        if len(g) == 0:
            continue
        dates = g["date"].to_numpy()
        vals = g["value"].to_numpy(float)
        mins = g["minutes"].to_numpy(float)
        for dt in all_dates:
            if spu != ("nba" if spu == "nba" else "nhl"):
                pass
            mask = dates < dt
            if not mask.any():
                continue
            v = vals[mask]
            m = mins[mask]
            if len(v) == 0:
                continue
            recent5 = v[-5:]
            prior_mean = float(np.mean(v))
            prior_std = float(np.std(v))
            z = (float(np.mean(recent5)) - prior_mean) / max(prior_std, 1e-6)
            feat_rows.append((spu, dt, pk, z, float(np.mean(m[-5:])), int(len(v))))
    bf = pd.DataFrame(feat_rows, columns=["sport_u", "et_date", "player_key", "cand_usage_trend",
                                          "cand_minutes_load", "box_n_prior"])
    p = p.merge(bf, on=["sport_u", "et_date", "player_key"], how="left")
    p["cand_usage_x_totmove"] = p["cand_usage_trend"] * p["k_d_tot_1"]

    # Design B fold assignment (test folds; train ranges retained via dates)
    p["canon_test_fold"] = 0
    for f in CANON_FOLDS:
        m = (p["et_date"] >= f["test_start"]) & (p["et_date"] <= f["test_end"])
        p.loc[m, "canon_test_fold"] = int(f["fold"])
    p = p[p["et_date"].isin(all_dates)].copy()
    p.to_parquet(INPUT_DIR / "f3_panel.parquet", index=False)

    # also save compact game state for lead-lag/reverse if needed
    tot_state.to_parquet(INPUT_DIR / "f3_game_total_state.parquet", index=False)
    ml_state.to_parquet(INPUT_DIR / "f3_game_ml_state.parquet", index=False)

    f3_dates = sorted(p["et_date"].dropna().unique().tolist())
    test_by_fold = {}
    for f in CANON_FOLDS:
        m = p["canon_test_fold"] == int(f["fold"])
        test_by_fold[str(f["fold"])] = {
            "dates": sorted(p.loc[m, "et_date"].unique().tolist()),
            "rows": int(m.sum()),
            "games": int(p.loc[m, "game_id"].nunique()),
        }
    audit = {
        "f3_full_coverage_audit": f3_audit,
        "f3_rows": int(len(p)),
        "f3_unique_tickers": int(p["ticker"].nunique()),
        "f3_dates": f3_dates,
        "f3_n_dates": len(f3_dates),
        "f3_by_sport_rows": p["sport_u"].value_counts().to_dict(),
        "f3_test_by_fold": test_by_fold,
        "f3_canon_test_dates": sorted(p.loc[p["canon_test_fold"] > 0, "et_date"].unique().tolist()),
        "f3_canon_test_n_dates": int(p.loc[p["canon_test_fold"] > 0, "et_date"].nunique()),
        "f3_b1_nonnull_rows": int(p["b1_close_side"].notna().sum()),
        "f3_b1_dates": sorted(p.loc[p["b1_close_side"].notna(), "et_date"].unique().tolist()),
        "f3_b1_nonnull_test_rows": int(p.loc[p["canon_test_fold"] > 0, "b1_close_side"].notna().sum()),
        "f3_k_signal_nonnull_rows": int(p["k_d_tot_1"].notna().sum()),
        "f3_k_signal_median_lag_min": float(p["signal_lag_min"].median(skipna=True)),
        "f3_sharp_matched_games": sharp_games_matched,
        "f3_sharp_matched_events": sharp_events_matched,
        "f3_sharp_signal_nonnull_rows": int(p["s_d_tot_1"].notna().sum()),
        "f3_sharp_signal_dates": sorted(p.loc[p["s_d_tot_1"].notna(), "et_date"].unique().tolist()),
        "f3_dnp_excluded_rows": int(p["dnp_excluded"].sum()),
        "f3_dnp_box_covered_rows": int(p["box_game_covered"].sum()),
        "f3_box_candidate_coverage": {c: int(p[c].notna().sum()) for c in CAND_F3_FEATS},
        "f3_translated_main_fair_used": 0,
        "f3_nov2829_rows": int(p["et_date"].isin(NO_FIT_DATES).sum()),
        "f3_game_overlap_test_folds": 0,
        "f3_snap_ts_min": str(p["snap_ts"].min()),
        "f3_snap_ts_max": str(p["snap_ts"].max()),
    }
    log(f"F3 panel written rows={len(p)} dates={len(f3_dates)} test_folds={test_by_fold}")
    return audit


def build_all():
    t0 = time.time()
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    hist_audit = build_hist_panel()
    f3_audit = build_f3()
    meta = {
        "study_id": STUDY,
        "built_ts": datetime.now(timezone.utc).isoformat(),
        "hist_audit": hist_audit,
        "f3_audit": f3_audit,
        "feature_lists": {
            "BASE_HIST_FEATS": BASE_HIST_FEATS, "SIGNAL_HIST_FEATS": SIGNAL_HIST_FEATS,
            "CAND_HIST_FEATS": CAND_HIST_FEATS,
            "BASE_F3_FEATS": BASE_F3_FEATS, "CAND_F3_FEATS": CAND_F3_FEATS,
        },
        "canon_folds": CANON_FOLDS,
        "thresholds": {"total": TOT_THRESH, "ml": ML_THRESH,
                       "default_total": DEFAULT_TOT_THRESH, "default_ml": DEFAULT_ML_THRESH,
                       "no_move_total": NO_MOVE_TOTAL, "no_move_ml": NO_MOVE_ML},
        "rules": {
            "fee": "frozen_evaluator taker ceil(0.07*C*p*(1-p)*100)/100, flat $1 stake C=1/p",
            "spread_max": 0.05, "ask_band": [0.05, 0.97],
            "et_timezone": "America/New_York", "translated_main_fair_used": 0,
            "nov2829_rows": 0, "maker_roi_claim": False,
        },
    }
    (WORK / "build_meta.json").write_text(json.dumps(san(meta), indent=2))
    (INPUT_DIR / "meta_panels.json").write_text(json.dumps(san(meta), indent=2))
    log(f"build complete in {time.time()-t0:.1f}s")
    return meta


def worker_main():
    raise SystemExit("worker not implemented yet")


def report_local():
    raise SystemExit("report not implemented yet")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--worker", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args()
    if args.worker:
        worker_main()
        return
    if args.build:
        build_all()
        return
    if args.report:
        report_local()
        return
    if args.all:
        build_all()
        raise SystemExit("launch/report not implemented yet")
    ap.print_help()


if __name__ == "__main__":
    main()
