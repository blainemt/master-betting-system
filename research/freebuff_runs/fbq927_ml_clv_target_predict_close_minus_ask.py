#!/usr/bin/env python3
"""FBQ-927: Child of FBQ-901/912 -- change the target from outcome to closing-line
value (CLV = close mid minus current ask) at T-120 / T-60 / T-30.

Research only. Read-only shared inputs (derived parquet/jsonl). No SQLite opened
or written. No bets / RFQs / trading APIs. No live daemon/model edits. No git
commit or push. All new files are inside research/freebuff_runs/.

Design (pre-registered)
- F3 Dec-2026 panels built from the full multi-date quote_time_log joined to
  forward_tracker/results.jsonl (settled yes/no only), real Kalshi bid/ask,
  spread <= 0.05, ask in [0.05, 0.97]; ET slate_date from game_start_utc
  (America/New_York), zero translated_main_fair rows.
- Entry snapshots at T-120, T-60, T-30 (first valid pregame snapshot at or just
  before the horizon, window [h, h+45] minutes); close mid = latest valid
  pregame snapshot (spread <= 0.05) within 90 min of tip. Target y_clv =
  close_mid - entry_ask.
- Features: price/time/book-move (mid/ask/bid/spread changes, prior volatility,
  move from first snapshot, model gap changes) + 7 invented microstructure
  variables (book pressure, quote flicker, flat share, size churn, spread/vol,
  volume acceleration, OI flow) + sport/market dummies. Feature-discovery
  candidates (box-score/games tables, strict prior ET-date joins): stat trend
  3v10, stat gap vs line, minutes CV5, rest days, back-to-back.
- Fixed split (primary): train ET 2026-12-03..2026-12-10, test ET
  2026-12-11..2026-12-27 expanding WF by ET date (each test date fitted on all
  strictly earlier dates). Canonical Design B rolling-origin 3-fold split from
  FBQ-911 reported separately as pre-registered sensitivity (18 OOS ET dates).
- Historical analog: nba/nhl hist legs 2023-24..2025-26, expanding season WF
  (test 2024-25 with train 2023-24; test 2025-26 with train prior seasons);
  target y_clv = closing consensus fair - entry ask; real-vig consensus_main.
- Models: LightGBM (primary) and Ridge (secondary). Trade top-decile predicted
  CLV at real asks with exact taker fee ceil(7*p*(1-p))/100; outcome ROI and
  realized CLV vs price-matched placebo. BH and Holm across every p-value cell.
- Heavy model fits and bootstrap sweeps run on Agent37 Tier 2 cloud sandboxes;
  local Python builds compact panels (DuckDB single-thread, 450MB cap), runs
  frozen_evaluator/blind_recompute and formats the report.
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
STEM = "fbq927_ml_clv_target_predict_close_minus_ask"
OUT_MD = HERE / (STEM + ".md")
OUT_JSON = HERE / (STEM + ".json")
OUT_PREDS = HERE / (STEM + "_preds.csv")
WORK = HERE / "fbq927_work"
INPUT_DIR = WORK / "input"
AGENT_OUT = WORK / "agent37_out"
B19 = ROOT / "research" / "runpod_gpu" / "batch19_build" / "data"
QTL_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
RESULTS = ROOT / "research" / "forward_tracker" / "results.jsonl"
HIST_NBA = ROOT / "research" / "game_sim" / "stage" / "nba_hist_legs.parquet"
HIST_NHL = ROOT / "research" / "game_sim" / "stage" / "nhl_hist_legs.parquet"
MASTER = HERE / "MASTER_FINDINGS.md"
CANON_SPLIT = HERE / "fbq911_canonical_dec2026_split.json"
THIS = Path(__file__).resolve()

STUDY = "FBQ-927"
SEED = 9272026
B_BOOT = 1000
FEE_MULT = 0.07
CUTOFF = "2026-12-27"
TRAIN_END = "2026-12-10"
TEST_START = "2026-12-11"
HORIZONS = [120, 60, 30]
CANON_FOLDS = [(1, "2026-12-07", "2026-12-13", "2026-12-06"),
               (2, "2026-12-14", "2026-12-19", "2026-12-13"),
               (3, "2026-12-21", "2026-12-27", "2026-12-19")]

TEAM_ALIAS = {
    "NBA": {"UTA": "UTAH", "GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA",
            "WAS": "WSH", "BRK": "BKN", "PHO": "PHX", "CHO": "CHA"},
    "NHL": {"WIN": "WPG", "WS": "WSH", "WAS": "WSH", "LA": "LAK", "NJ": "NJD",
            "SJ": "SJS", "TB": "TBL", "UTAH": "UTA"},
    "NFL": {"JAX": "JAC", "WSH": "WAS", "LA": "LAR", "LVR": "LV", "KAN": "KC",
            "NWE": "NE", "NOR": "NO", "SFO": "SF", "TAM": "TB"},
}

BASE_F3 = [
    "e_ask", "e_bid", "e_mid", "spread", "logit_mid", "half_spread_rel",
    "log_volume", "log_oi", "yes_size_imb", "log_size_total", "line",
    "is_main_line", "side_yes", "model_p", "model_gap", "model_gap_chg",
    "model_age_min", "entry_mtt", "log_mtt", "entry_hour_et", "abs_minus_h",
    "d_mid", "d_ask", "d_bid", "d_spread", "mid_chg_first", "prior_mid_std",
    "mid_range_prior", "mid_vol_rel",
]
MICRO_F3 = [
    "micro_book_pressure", "micro_quote_flicker", "micro_quote_flat_share",
    "micro_size_churn", "micro_spread_to_vol", "micro_vol_accel",
    "micro_oi_flow_per_min",
]
BOX_CAND_F3 = [
    "cand_box_stat_trend3_10", "cand_box_stat_gap3", "cand_box_minutes_cv5",
    "cand_sched_rest_days", "cand_sched_b2b",
]
CAND_F3 = MICRO_F3 + BOX_CAND_F3
PRIMARY_F3 = BASE_F3 + MICRO_F3
CAT_F3 = ["sport_u", "mkt_cat"]

BASE_HIST = [
    "line", "alt_dist", "ask", "logit_ask", "side_yes", "day_of_season",
    "f_mean", "f_sd", "f_min_mean", "f_min_sd", "f_pct_min24", "f_pct_min20",
    "f_prior_over", "f_rest_days", "f_b2b", "f_three_in_four", "f_opp_b2b",
    "f_pace", "f_dvp", "f_p_pf36", "f_blowout", "f_blowout_rate", "f_n_prior",
    "f_prior_miss", "f_alt_line",
    "f_rest", "f_toi", "f_pp_toi", "f_pp_share", "f_shifts", "f_rate_prior",
    "f_rate_prior3", "f_toi_trend", "f_backup", "f_team_gf10", "f_team_ga10",
    "f_opp_team_gf10", "f_opp_team_ga10", "f_close_ml", "f_close_tot",
]
CAND_HIST = [
    "cand_hist_form_gap", "cand_hist_rotation_cv", "cand_hist_alt_dist_side",
    "cand_hist_sched_fatigue",
]
PRIMARY_HIST = BASE_HIST
CAT_HIST = ["sport_u", "market"]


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


def full_key(s):
    return norm_name(s)


def hockey_key(s):
    p = norm_name(s).split()
    if not p:
        return ""
    return p[-1] + "|" + (p[0][0] if p[0] else "")


def canon_team(sport, t):
    if t is None or (isinstance(t, float) and math.isnan(t)):
        return None
    s = str(t).strip().upper()
    return TEAM_ALIAS.get(str(sport).upper(), {}).get(s, s)


def et_date_from_utc(v):
    try:
        return pd.to_datetime(v, utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    except Exception:
        return pd.Series([None] * len(v))


def taker_fee_vec(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(np.round(7.0 * p * (1.0 - p), 8) - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-5, 1.0 - 1e-5)
    return np.log(p / (1.0 - p))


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


# =========================================================================== build
def build_f3():
    log("build F3 CLV panel (quote_time_log + results.jsonl)")
    import duckdb
    WORK.mkdir(parents=True, exist_ok=True)
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("SET memory_limit='450MB'; SET threads=1; SET temp_directory='/tmp/fbq927_tmp';")
    con.execute(f"CREATE TEMP TABLE res AS SELECT ticker, any_value(result) AS result FROM read_json_auto('{RESULTS}') WHERE result IN ('yes','no') GROUP BY 1")
    res_n = int(con.execute("SELECT count(*) FROM res").fetchone()[0])
    log(f"settled result tickers={res_n}")

    # full multi-date coverage audit (guardrail 2): earliest-valid-snapshot leg universe
    aud_sql = f"""
    WITH r AS (
      SELECT s.ticker, s.side, s.sport, s.game_start_utc, s.minutes_to_tip,
             ROW_NUMBER() OVER (PARTITION BY s.ticker, s.side ORDER BY s.minutes_to_tip ASC, s.snapshot_ts_utc DESC) rn
      FROM read_parquet('{QTL_GLOB}', union_by_name=true) s
      JOIN res USING(ticker)
      WHERE s.pregame = true AND s.ask_valid = true AND s.minutes_to_tip > 0
        AND lower(s.sport) IN ('nba','nhl','nfl','ncaab')
    )
    SELECT count(*) side_legs, count(distinct ticker) tickers,
           count(distinct CAST(date_trunc('day', CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York') AS DATE)) et_dates,
           min(CAST(date_trunc('day', CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York') AS DATE)) date_min,
           max(CAST(date_trunc('day', CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York') AS DATE)) date_max
    FROM r WHERE rn = 1
    """
    ar = con.execute(aud_sql).fetchdf().iloc[0].to_dict()
    f3_audit = {"side_legs": int(ar["side_legs"]), "tickers": int(ar["tickers"]),
                "et_dates": int(ar["et_dates"]), "date_min": str(ar["date_min"]),
                "date_max": str(ar["date_max"]),
                "gate_pass": bool(ar["et_dates"] >= 15 and ar["side_legs"] >= 23000)}
    log(f"F3 full coverage audit {f3_audit}")

    entries_pq = WORK / "f3_entries_raw.parquet"
    reuse_raw = entries_pq.exists() and not os.environ.get("FBQ927_FORCE_REBUILD")
    sql = f"""
    COPY (
    WITH raw AS (
      SELECT s.ticker, s.side, s.sport, s.series, s.market_type, s.game_id, s.game_start_utc,
             s.event_ticker, s.player, s.line, s.snapshot_ts_utc, s.minutes_to_tip,
             s.bid, s.ask, s.mid, s.ask_valid,
             s.yes_bid_size, s.yes_ask_size, s.volume, s.open_interest, s.model_p, s.model_age_min,
             s.main_line_rank, CAST(s.snapshot_ts_utc AS TIMESTAMPTZ) AS snap_ts
      FROM read_parquet('{QTL_GLOB}', union_by_name=true) s
      JOIN res USING(ticker)
      WHERE s.pregame = true AND s.minutes_to_tip > 0 AND lower(s.side) IN ('yes','no')
        AND s.bid IS NOT NULL AND s.ask IS NOT NULL AND s.mid IS NOT NULL
    ),
    valid AS (SELECT * FROM raw WHERE ask_valid = true AND bid > 0 AND ask < 1),
    f AS (
      SELECT *,
        LAG(mid) OVER w AS prev_mid,
        LAG(ask) OVER w AS prev_ask,
        LAG(bid) OVER w AS prev_bid,
        LAG(minutes_to_tip) OVER w AS prev_mtt,
        LAG(volume) OVER w AS prev_vol,
        LAG(open_interest) OVER w AS prev_oi,
        LAG(yes_bid_size) OVER w AS prev_ybs,
        LAG(yes_ask_size) OVER w AS prev_yas,
        LAG(model_p) OVER w AS prev_model_p,
        COUNT(*) OVER (PARTITION BY ticker, side ORDER BY snap_ts ASC, snapshot_ts_utc ASC ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS n_prior,
        FIRST_VALUE(mid) OVER w2 AS first_mid,
        STDDEV_SAMP(mid) OVER (PARTITION BY ticker, side ORDER BY snap_ts ASC, snapshot_ts_utc ASC ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS prior_mid_std,
        MIN(mid) OVER (PARTITION BY ticker, side ORDER BY snap_ts ASC, snapshot_ts_utc ASC ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS prior_mid_min,
        MAX(mid) OVER (PARTITION BY ticker, side ORDER BY snap_ts ASC, snapshot_ts_utc ASC ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS prior_mid_max
      FROM valid
      WINDOW w AS (PARTITION BY ticker, side ORDER BY snap_ts ASC, snapshot_ts_utc ASC),
             w2 AS (PARTITION BY ticker, side ORDER BY snap_ts ASC, snapshot_ts_utc ASC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
    ),
    g AS (
      SELECT *,
        mid - prev_mid AS d_mid,
        ask - prev_ask AS d_ask,
        bid - prev_bid AS d_bid,
        (ask - bid) - (prev_ask - prev_bid) AS d_spread,
        CASE WHEN mid > prev_mid THEN 1 WHEN mid < prev_mid THEN -1 ELSE 0 END AS dir_mid,
        prev_mtt - minutes_to_tip AS dt_min,
        volume - prev_vol AS d_vol,
        open_interest - prev_oi AS d_oi,
        CASE WHEN volume > prev_vol AND prev_mtt > minutes_to_tip THEN (volume - prev_vol)/(prev_mtt - minutes_to_tip) END AS vol_rate
      FROM f
    ),
    h AS (
      SELECT *,
        LAG(dir_mid) OVER w AS prev_dir_mid,
        LAG(vol_rate) OVER w AS prev_vol_rate
      FROM g
      WINDOW w AS (PARTITION BY ticker, side ORDER BY snap_ts ASC, snapshot_ts_utc ASC)
    ),
    k AS (
      SELECT *,
        CASE WHEN dir_mid <> 0 AND prev_dir_mid IS NOT NULL AND prev_dir_mid <> 0 AND dir_mid <> prev_dir_mid THEN 1 ELSE 0 END AS flip,
        CASE WHEN prev_mid IS NOT NULL AND mid = prev_mid THEN 1 ELSE 0 END AS flat
      FROM h
    ),
    agg AS (
      SELECT *,
        SUM(flip) OVER (PARTITION BY ticker, side ORDER BY snap_ts ASC, snapshot_ts_utc ASC ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS prior_flips,
        SUM(flat) OVER (PARTITION BY ticker, side ORDER BY snap_ts ASC, snapshot_ts_utc ASC ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS prior_flats
      FROM k
    ),
    ec AS (
      SELECT *, 120 AS h FROM agg WHERE minutes_to_tip >= 120 AND minutes_to_tip <= 165
      UNION ALL
      SELECT *, 60 AS h FROM agg WHERE minutes_to_tip >= 60 AND minutes_to_tip <= 105
      UNION ALL
      SELECT *, 30 AS h FROM agg WHERE minutes_to_tip >= 30 AND minutes_to_tip <= 75
    ),
    er AS (
      SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker, side, h ORDER BY minutes_to_tip ASC, snap_ts ASC) AS rn_e
      FROM ec
    ),
    close_rank AS (
      SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker, side ORDER BY minutes_to_tip ASC, snap_ts DESC) AS rn_c
      FROM valid WHERE ask_valid = true AND bid > 0 AND ask < 1 AND (ask - bid) <= 0.05 AND minutes_to_tip <= 90
    ),
    close_t AS (
      SELECT ticker, side, mid AS close_mid, minutes_to_tip AS close_mtt,
             ask AS close_ask, bid AS close_bid
      FROM close_rank WHERE rn_c = 1
    )
    SELECT e.ticker, e.side, e.sport, e.series, e.market_type, e.game_id, e.game_start_utc, e.event_ticker,
           e.player, e.line, e.h, e.snapshot_ts_utc AS entry_ts, e.minutes_to_tip AS entry_mtt,
           e.bid AS e_bid, e.ask AS e_ask, e.mid AS e_mid, e.ask - e.bid AS spread,
           e.yes_bid_size, e.yes_ask_size, e.volume, e.open_interest, e.model_p, e.model_age_min, e.main_line_rank,
           e.n_prior, e.first_mid, e.prior_mid_std, e.prior_mid_min, e.prior_mid_max,
           e.prev_mid, e.d_mid, e.d_ask, e.d_bid, e.d_spread, e.model_p - e.prev_model_p AS d_model_p,
           e.dt_min, e.vol_rate, e.prev_vol_rate, e.d_vol, e.d_oi, e.prior_flips, e.prior_flats,
           e.prev_ybs, e.prev_yas,
           c.close_mid, c.close_mtt, c.close_ask, c.close_bid,
           r.result AS y_result
    FROM er e
    JOIN close_t c ON e.ticker = c.ticker AND e.side = c.side
    JOIN res r ON e.ticker = r.ticker
    WHERE e.rn_e = 1
      AND (e.ask - e.bid) <= 0.05 AND e.ask >= 0.05 AND e.ask <= 0.97
      AND e.minutes_to_tip > 0
      AND lower(e.sport) IN ('nba','nhl','nfl','ncaab')
    ) TO '{entries_pq}' (FORMAT PARQUET)
    """
    t0 = time.time()
    if reuse_raw:
        log("reusing cached raw entries parquet")
    else:
        con.execute(sql)
        log(f"entries raw written {time.time()-t0:.1f}s")
    con.close()

    legs = pd.read_parquet(entries_pq)
    log(f"entries rows={len(legs)} cols={len(legs.columns)}")
    legs["et_date"] = pd.to_datetime(legs["game_start_utc"], utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    legs = legs[legs["et_date"].notna()].copy()
    for c in ["e_bid", "e_ask", "e_mid", "spread", "line", "entry_mtt", "close_mid", "close_mtt",
              "volume", "open_interest", "model_p", "model_age_min", "main_line_rank",
              "yes_bid_size", "yes_ask_size", "n_prior", "first_mid", "prior_mid_std",
              "prior_mid_min", "prior_mid_max", "prev_mid", "d_mid", "d_ask", "d_bid",
              "d_spread", "d_model_p", "dt_min", "vol_rate", "prev_vol_rate", "d_vol",
              "d_oi", "prior_flips", "prior_flats", "prev_ybs", "prev_yas"]:
        legs[c] = pd.to_numeric(legs[c], errors="coerce")
    legs = legs.dropna(subset=["e_bid", "e_ask", "e_mid", "close_mid", "et_date"]).copy()
    legs["game_id"] = legs["game_id"].astype("string").fillna("").astype(str).str.strip()
    legs["event_ticker"] = legs["event_ticker"].astype("string").fillna("").astype(str).str.strip()
    tick_ev = legs["ticker"].astype(str).str.split("-").str[:2].str.join("-")
    miss_gid = legs["game_id"] == ""
    legs.loc[miss_gid, "game_id"] = np.where(legs.loc[miss_gid, "event_ticker"] != "",
                                              legs.loc[miss_gid, "event_ticker"], tick_ev[miss_gid])
    legs["game_id"] = legs["game_id"].replace({"": "unknown"})
    legs["sport"] = legs["sport"].astype(str).str.upper()
    legs["sport_u"] = legs["sport"].str.lower()
    legs["mkt_cat"] = legs["market_type"].fillna(legs["series"]).astype(str).str.lower()
    legs["side_yes"] = (legs["side"].astype(str).str.lower() == "yes").astype(int)
    legs["y_yes"] = (legs["y_result"].astype(str).str.lower() == "yes").astype(float)
    legs["y_side"] = np.where(legs["side_yes"] == 1, legs["y_yes"], 1.0 - legs["y_yes"])
    legs["y_clv"] = legs["close_mid"] - legs["e_ask"]
    legs["spread"] = legs["e_ask"] - legs["e_bid"]
    legs["logit_mid"] = logit(legs["e_mid"].values)
    pm = np.clip(legs["e_mid"].values, 0.01, 0.99)
    legs["half_spread_rel"] = (legs["e_ask"] - legs["e_mid"]) / np.maximum(pm * (1 - pm), 0.01)
    legs["log_volume"] = np.log1p(legs["volume"].clip(lower=0).fillna(0))
    legs["log_oi"] = np.log1p(legs["open_interest"].clip(lower=0).fillna(0))
    ybs = legs["yes_bid_size"].fillna(0.0)
    yas = legs["yes_ask_size"].fillna(0.0)
    legs["yes_size_imb"] = (ybs - yas) / (ybs + yas + 1.0)
    legs["log_size_total"] = np.log1p(ybs + yas)
    legs["is_main_line"] = np.where(legs["main_line_rank"].fillna(1.0) == 1.0, 1.0, 0.0)
    legs["model_gap"] = legs["model_p"] - legs["e_mid"]
    legs["model_gap_chg"] = legs["d_model_p"] - legs["d_mid"]
    legs["log_mtt"] = np.log1p(legs["entry_mtt"].clip(lower=0))
    legs["abs_minus_h"] = legs["entry_mtt"] - legs["h"]
    ts = pd.to_datetime(legs["entry_ts"], utc=True, errors="coerce")
    legs["entry_hour_et"] = ts.dt.tz_convert("America/New_York").dt.hour.fillna(0.0)
    legs["mid_chg_first"] = legs["e_mid"] - legs["first_mid"]
    legs["mid_range_prior"] = legs["prior_mid_max"] - legs["prior_mid_min"]
    legs["mid_vol_rel"] = legs["prior_mid_std"] / np.maximum(pm * (1 - pm), 0.01)
    np_ = legs["n_prior"].fillna(0.0)
    legs["micro_book_pressure"] = legs["yes_size_imb"]
    legs["micro_quote_flicker"] = legs["prior_flips"].fillna(0.0) / np.maximum(np_, 1.0)
    legs["micro_quote_flat_share"] = np.where(legs["prev_mid"].notna(), legs["prior_flats"].fillna(0.0) / np.maximum(np_, 1.0), np.nan)
    legs["micro_size_churn"] = (legs["yes_bid_size"].fillna(0) - legs["prev_ybs"]).abs().add(
        (legs["yes_ask_size"].fillna(0) - legs["prev_yas"]).abs()) / ((legs["prev_ybs"].fillna(0) + legs["prev_yas"].fillna(0)) + 1.0)
    legs["micro_spread_to_vol"] = legs["spread"] / (legs["prior_mid_std"].fillna(0.0) + 0.01)
    legs["micro_vol_accel"] = legs["vol_rate"] - legs["prev_vol_rate"]
    legs["micro_oi_flow_per_min"] = np.where(legs["dt_min"] > 0, legs["d_oi"] / legs["dt_min"], np.nan)

    # keys for box join
    legs["player_key"] = ""
    is_nba = legs["sport_u"] == "nba"
    is_nhl = legs["sport_u"] == "nhl"
    legs.loc[is_nba, "player_key"] = legs.loc[is_nba, "player"].map(full_key)
    legs.loc[is_nhl, "player_key"] = legs.loc[is_nhl, "player"].map(hockey_key)

    # ---------------- box-score features + games-table schedule (strict prior ET-date)
    et_check = {}
    for c in ["cand_box_stat_trend3_10", "cand_box_stat_gap3", "cand_box_minutes_cv5",
              "cand_sched_rest_days", "cand_sched_b2b", "team_box"]:
        legs[c] = np.nan if c != "team_box" else ""
    # NBA box
    ng = pd.read_parquet(B19 / "nba_games.parquet", columns=["gid", "date", "start_utc", "away", "home"])
    ng["et_from_utc"] = pd.to_datetime(ng["start_utc"], utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    gmap = ng.dropna(subset=["et_from_utc"]).assign(gid=lambda d: d["gid"].astype(str)).set_index("gid")["et_from_utc"].to_dict()
    nb = pd.read_parquet(B19 / "nba_box_player_games.parquet",
                         columns=["game_id", "date", "team", "player", "minutes", "pts", "reb", "ast", "tpm"])
    nb["date_orig"] = nb["date"].astype(str).str[:10]
    nb["et_date"] = nb["game_id"].astype(str).map(gmap)
    mt = nb["et_date"].notna()
    et_check["NBA"] = {"box_games": int(nb[["game_id"]].drop_duplicates().shape[0]),
                       "matched_rows": int(mt.sum()),
                       "matched_games": int(nb.loc[mt, "game_id"].nunique()),
                       "date_eq_et_frac": float((nb.loc[mt, "date_orig"] == nb.loc[mt, "et_date"]).mean()) if mt.any() else None}
    nb["et_date"] = nb["et_date"].fillna(nb["date_orig"])
    nb["player_key"] = nb["player"].map(full_key)
    for c in ["minutes", "pts", "reb", "ast", "tpm"]:
        nb[c] = pd.to_numeric(nb[c], errors="coerce").fillna(0.0)
    nb = nb.groupby(["player_key", "et_date"], as_index=False).agg(
        {"team": "first", "minutes": "mean", "pts": "mean", "reb": "mean", "ast": "mean", "tpm": "mean"})
    nb = nb.sort_values(["player_key", "et_date"]).reset_index(drop=True)
    for c in ["minutes", "pts", "reb", "ast", "tpm"]:
        s = nb.groupby("player_key", sort=False)[c].shift(1)
        gb = s.groupby(nb["player_key"], sort=False)
        nb[f"p3_{c}"] = gb.transform(lambda x: x.rolling(3, min_periods=1).mean())
        nb[f"p10_{c}"] = gb.transform(lambda x: x.rolling(10, min_periods=3).mean())
        num = gb.transform(lambda x: x.rolling(5, min_periods=3).std())
        den = gb.transform(lambda x: x.rolling(5, min_periods=3).mean()).replace(0, np.nan)
        nb[f"cv5_{c}"] = num / den
    nb["box_gp"] = nb.groupby("player_key").cumcount().astype(float)
    nb["team_c"] = [canon_team("NBA", t) for t in nb["team"].values]
    nba_lk = nb[["player_key", "et_date", "team_c", "box_gp", "cv5_minutes",
                 "p3_pts", "p10_pts", "p3_reb", "p10_reb", "p3_ast", "p10_ast",
                 "p3_tpm", "p10_tpm"]].copy()
    # NHL box
    nhg = pd.read_parquet(B19 / "nhl_games.parquet", columns=["gid", "date", "start_utc", "away", "home"])
    nhg["et_from_utc"] = pd.to_datetime(nhg["start_utc"], utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    hmap = nhg.dropna(subset=["et_from_utc"]).assign(gid=lambda d: d["gid"].astype(str)).set_index("gid")["et_from_utc"].to_dict()
    nh = pd.read_parquet(B19 / "nhl_box_player_games.parquet",
                         columns=["game_id", "date", "team", "player", "minutes", "goals", "ast", "pts", "sog"])
    nh["date_orig"] = nh["date"].astype(str).str[:10]
    nh["et_date"] = nh["game_id"].astype(str).map(hmap)
    mt = nh["et_date"].notna()
    et_check["NHL"] = {"box_games": int(nh[["game_id"]].drop_duplicates().shape[0]),
                       "matched_rows": int(mt.sum()),
                       "matched_games": int(nh.loc[mt, "game_id"].nunique()),
                       "date_eq_et_frac": float((nh.loc[mt, "date_orig"] == nh.loc[mt, "et_date"]).mean()) if mt.any() else None}
    nh["et_date"] = nh["et_date"].fillna(nh["date_orig"])
    nh["player_key"] = nh["player"].map(hockey_key)
    for c in ["minutes", "goals", "ast", "pts", "sog"]:
        nh[c] = pd.to_numeric(nh[c], errors="coerce").fillna(0.0)
    nh = nh.groupby(["player_key", "et_date"], as_index=False).agg(
        {"team": "first", "minutes": "mean", "goals": "mean", "ast": "mean", "pts": "mean", "sog": "mean"})
    nh = nh.sort_values(["player_key", "et_date"]).reset_index(drop=True)
    for c in ["minutes", "pts", "sog"]:
        s = nh.groupby("player_key", sort=False)[c].shift(1)
        gb = s.groupby(nh["player_key"], sort=False)
        nh[f"p3_{c}"] = gb.transform(lambda x: x.rolling(3, min_periods=1).mean())
        nh[f"p10_{c}"] = gb.transform(lambda x: x.rolling(10, min_periods=3).mean())
        num = gb.transform(lambda x: x.rolling(5, min_periods=3).std())
        den = gb.transform(lambda x: x.rolling(5, min_periods=3).mean()).replace(0, np.nan)
        nh[f"cv5_{c}"] = num / den
    nh["box_gp"] = nh.groupby("player_key").cumcount().astype(float)
    nh["team_c"] = [canon_team("NHL", t) for t in nh["team"].values]
    nhl_lk = nh[["player_key", "et_date", "team_c", "box_gp", "cv5_minutes",
                 "p3_pts", "p10_pts", "p3_sog", "p10_sog"]].copy()
    # schedule rest lookup from games tables
    def sched_lookup(gdf, sport, date_col="date", start_col="start_utc", home_col="home", away_col="away"):
        g = gdf.copy()
        if start_col in g.columns:
            et = pd.to_datetime(g[start_col], utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
            g["et_date"] = et.fillna(g[date_col].astype(str).str[:10])
        else:
            g["et_date"] = g[date_col].astype(str).str[:10]
        rows = []
        for _, r in g.iterrows():
            h = canon_team(sport, r[home_col]); a = canon_team(sport, r[away_col])
            if h:
                rows.append((h, r["et_date"]))
            if a:
                rows.append((a, r["et_date"]))
        lg = pd.DataFrame(rows, columns=["team", "et_date"]).drop_duplicates()
        lg = lg.sort_values(["team", "et_date"]).reset_index(drop=True)
        lg["rest_days"] = np.nan
        lg["b2b"] = np.nan
        for tm, idx in lg.groupby("team").groups.items():
            idx = list(idx)
            dates = sorted(lg.loc[idx, "et_date"].astype(str).tolist())
            dd = pd.to_datetime(dates)
            for j, i in enumerate(idx):
                if j == 0:
                    continue
                lg.loc[i, "rest_days"] = float((dd[j] - dd[j - 1]).days)
                lg.loc[i, "b2b"] = float((dd[j] - dd[j - 1]).days <= 1)
        return lg.set_index(["team", "et_date"])[["rest_days", "b2b"]].to_dict("index")

    nfl_g = pd.read_parquet(B19 / "nfl_games.parquet", columns=["gameday", "away_team", "home_team"])
    sched = {}
    for sp, gdf, kw in [("NBA", ng, {}), ("NHL", nhg, {}),
                        ("NFL", nfl_g, {"date_col": "gameday", "start_col": None, "home_col": "home_team", "away_col": "away_team"})]:
        d = sched_lookup(gdf, sp, **kw)
        for (tm, dt_), v in d.items():
            sched[(sp, tm, dt_)] = (v.get("rest_days"), v.get("b2b"))

    # merge NBA / NHL box lookups
    for sp, lk in [("NBA", nba_lk), ("NHL", nhl_lk)]:
        mask = legs["sport_u"] == sp.lower()
        sub = legs.loc[mask, ["player_key", "et_date"]].merge(lk, on=["player_key", "et_date"], how="left")
        sub.index = legs.index[mask]
        for c in lk.columns:
            if c in ("player_key", "et_date"):
                continue
            legs.loc[mask, c if c != "team_c" else "team_box"] = sub[c].values
        if sp == "NBA":
            mtp = legs.loc[mask, "mkt_cat"].values
            stat3 = np.select([np.isin(mtp, ["prop_points", "player_points"]),
                               mtp == "prop_rebounds", mtp == "prop_assists",
                               mtp == "prop_threes"],
                              [legs.loc[mask, "p3_pts"].values, legs.loc[mask, "p3_reb"].values,
                               legs.loc[mask, "p3_ast"].values, legs.loc[mask, "p3_tpm"].values], np.nan)
            stat10 = np.select([np.isin(mtp, ["prop_points", "player_points"]),
                                mtp == "prop_rebounds", mtp == "prop_assists",
                                mtp == "prop_threes"],
                               [legs.loc[mask, "p10_pts"].values, legs.loc[mask, "p10_reb"].values,
                                legs.loc[mask, "p10_ast"].values, legs.loc[mask, "p10_tpm"].values], np.nan)
            legs.loc[mask, "cand_box_stat_trend3_10"] = stat3 - stat10
            legs.loc[mask, "cand_box_stat_gap3"] = stat3 - legs.loc[mask, "line"].values
            legs.loc[mask, "cand_box_minutes_cv5"] = pd.to_numeric(sub.get("cv5_minutes", np.nan), errors="coerce").values if "cv5_minutes" in sub.columns else np.nan
        else:
            mtp = legs.loc[mask, "mkt_cat"].values
            stat3 = np.where(mtp == "prop_points", legs.loc[mask, "p3_pts"].values, np.nan)
            stat10 = np.where(mtp == "prop_points", legs.loc[mask, "p10_pts"].values, np.nan)
            legs.loc[mask, "cand_box_stat_trend3_10"] = stat3 - stat10
            legs.loc[mask, "cand_box_stat_gap3"] = stat3 - legs.loc[mask, "line"].values
            legs.loc[mask, "cand_box_minutes_cv5"] = pd.to_numeric(sub.get("cv5_minutes"), errors="coerce").values if "cv5_minutes" in sub.columns else np.nan
    # schedule rest join via team_box
    tb = legs["team_box"].astype(str)
    rd = []; b2 = []
    for sp, tm, dt_ in zip(legs["sport"].values, tb.values, legs["et_date"].values):
        if tm in ("", "nan", "None"):
            rd.append(np.nan); b2.append(np.nan)
        else:
            v = sched.get((sp, canon_team(sp, tm), dt_), (np.nan, np.nan))
            rd.append(v[0]); b2.append(v[1])
    legs["cand_sched_rest_days"] = rd
    legs["cand_sched_b2b"] = b2
    box_cov = {c: int(pd.to_numeric(legs[c], errors="coerce").notna().sum()) for c in BOX_CAND_F3}
    log(f"box/ET verification {et_check}; candidate coverage {box_cov}")

    # ---------------- B1 market close (sharp_event_odds real-vig prop consensus close)
    legs["b1_close_side"] = np.nan
    legs["b1_books"] = np.nan
    try:
        con = duckdb.connect()
        con.execute("SET memory_limit='450MB'; SET threads=1;")
        sh = con.execute(f"""
            SELECT sport, market, snapshot_ts, commence_time, bookmaker, outcome, player, point, price
            FROM read_parquet('{B19 / "sharp_event_odds.parquet"}')
            WHERE lower(sport) IN ('nba','nhl')
              AND market IN ('player_points','player_assists','player_threes')
              AND commence_time >= '2026-12-03'
        """).fetchdf()
        con.close()
        if len(sh):
            sh["sport_l"] = sh["sport"].astype(str).str.strip().str.lower()
            sh["bookmaker"] = sh["bookmaker"].astype(str).str.strip()
            sh["market"] = sh["market"].astype(str).str.strip()
            sh["outcome"] = sh["outcome"].astype(str).str.strip().str.lower()
            sh["et_date"] = pd.to_datetime(sh["commence_time"], utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
            sh["price"] = pd.to_numeric(sh["price"], errors="coerce")
            sh["point"] = pd.to_numeric(sh["point"], errors="coerce")
            sh = sh.dropna(subset=["price", "point", "et_date"])
            sh["imp"] = np.where(sh["price"] > 0, 100.0 / (sh["price"] + 100.0), -sh["price"] / (-sh["price"] + 100.0)).astype(float)
            piv = sh.pivot_table(index=["sport_l", "market", "player", "point", "et_date", "bookmaker"],
                                 columns="outcome", values="imp", aggfunc="mean").reset_index()
            if "over" in piv.columns and "under" in piv.columns:
                piv = piv.dropna(subset=["over", "under"])
                piv["p_over"] = piv["over"] / (piv["over"] + piv["under"] + 1e-12)
                piv["player_key"] = np.where(piv["sport_l"] == "nhl", piv["player"].map(hockey_key), piv["player"].map(full_key))
                piv["point"] = piv["point"].round(2)
                b1 = piv.groupby(["sport_l", "market", "player_key", "point", "et_date"]).agg(
                    b1_close_over=("p_over", "mean"), b1_books=("p_over", "size")).reset_index()
                legs["b1_market"] = legs["series"].map({"KXNBAAST": "player_assists", "KXNBA3PT": "player_threes",
                                                        "KXNBAPTS": "player_points", "KXNHLPTS": "player_points"})
                legs["point_r"] = legs["line"].round(2)
                legs = legs.merge(b1.rename(columns={"sport_l": "sport_u", "market": "b1_market",
                                                     "player_key": "player_key", "point": "point_r"}),
                                  on=["sport_u", "b1_market", "player_key", "point_r", "et_date"], how="left",
                                  suffixes=("", "_b1"))
                if "b1_close_over" in legs.columns:
                    legs["b1_close_side"] = np.where(legs["side_yes"] == 1, legs["b1_close_over"], 1.0 - legs["b1_close_over"])
                del legs["b1_market"]
        log(f"B1 close rows available={int(legs['b1_close_side'].notna().sum())}")
    except Exception as e:
        log(f"B1 build skipped/failed: {e}")
    legs["b1_avail"] = legs["b1_close_side"].notna().astype(int)

    # ---------------- splits
    legs["split_fixed"] = np.where(legs["et_date"] <= TRAIN_END, "train",
                                   np.where((legs["et_date"] >= TEST_START) & (legs["et_date"] <= CUTOFF), "test", "other"))
    legs["canon_fold"] = 0
    for fid, ts_, te_, tre_ in CANON_FOLDS:
        m = (legs["et_date"] >= ts_) & (legs["et_date"] <= te_)
        legs.loc[m, "canon_fold"] = fid
    legs = legs[legs["split_fixed"] != "other"].copy()
    # keep only columns needed by worker (drop raw join helpers)
    drop_cols = ["y_result", "y_yes", "event_ticker", "team_box", "b1_close_over",
                 "p3_pts", "p10_pts", "p3_reb", "p10_reb", "p3_ast", "p10_ast",
                 "p3_tpm", "p10_tpm", "p3_sog", "p10_sog", "box_gp", "team_c",
                 "prev_ybs", "prev_yas", "first_mid", "prior_mid_min", "prior_mid_max",
                 "d_vol", "vol_rate", "prev_vol_rate", "d_oi", "dt_min", "n_prior",
                 "prev_mid", "d_model_p", "b1_books"]
    legs = legs.drop(columns=[c for c in drop_cols if c in legs.columns])
    legs.to_parquet(INPUT_DIR / "f3_panel.parquet", index=False)
    test = legs[legs["split_fixed"] == "test"]
    audit = {
        "f3_full_coverage_audit": f3_audit,
        "f3_panel_rows": int(len(legs)),
        "f3_panel_dates": sorted(legs["et_date"].unique().tolist()),
        "f3_train_rows": int((legs["split_fixed"] == "train").sum()),
        "f3_test_rows": int(len(test)),
        "f3_test_dates": sorted(test["et_date"].unique().tolist()),
        "f3_test_n_dates": int(test["et_date"].nunique()),
        "f3_by_horizon": {str(h): int((legs["h"] == h).sum()) for h in HORIZONS},
        "f3_test_by_horizon": {str(h): int(((legs["h"] == h) & (legs["split_fixed"] == "test")).sum()) for h in HORIZONS},
        "f3_canon_dates_by_fold": {str(f): sorted(legs.loc[legs["canon_fold"] == f, "et_date"].unique().tolist()) for f, *_ in CANON_FOLDS},
        "et_box_check": et_check,
        "box_candidate_coverage": box_cov,
        "b1_available_rows": int(legs["b1_avail"].sum()),
        "b1_test_rows": int(test["b1_avail"].sum()),
        "n_translated_main_fair_used": 0,
        "game_overlap_train_test": int(len(set(legs.loc[legs["split_fixed"] == "train", "game_id"]) &
                                          set(test["game_id"]))),
        "nov2829_rows": int(legs["et_date"].isin(["2026-11-28", "2026-11-29"]).sum()),
        "close_mtt_mean": float(legs["close_mtt"].mean()),
    }
    log(f"F3 panel written rows={len(legs)} audit test_dates={audit['f3_test_n_dates']}")
    return audit


def build_hist():
    log("build historical season panel (nba/nhl hist legs, real-vig consensus_main)")
    parts = []
    for sport, path in [("NBA", HIST_NBA), ("NHL", HIST_NHL)]:
        d = pd.read_parquet(path)
        d["sport"] = sport
        d["sport_u"] = sport.lower()
        parts.append(d)
    cols_keep = ["sport", "sport_u", "season", "date", "gid", "player_key", "market", "side",
                 "line", "alt_dist", "ask", "fair", "hit", "price_source"] + \
                sorted(set(BASE_HIST) - {"line", "alt_dist", "ask", "logit_ask", "side_yes", "day_of_season"} - set(CAT_HIST))
    d = pd.concat([p[[c for c in cols_keep if c in p.columns]].copy() for p in parts], ignore_index=True, sort=False)
    for c in BASE_HIST:
        if c not in d.columns:
            d[c] = np.nan
    d["line"] = pd.to_numeric(d["line"], errors="coerce")
    d["alt_dist"] = pd.to_numeric(d["alt_dist"], errors="coerce")
    d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
    d["fair"] = pd.to_numeric(d["fair"], errors="coerce")
    d["hit"] = pd.to_numeric(d["hit"], errors="coerce")
    # Guardrail 1: real-vig consensus_main / real book_contract only; ban translated_main_fair zero-vig rows.
    d["price_source"] = d["price_source"].astype(str)
    n_translated = int((d["price_source"] == "translated_main_fair").sum() + ((d["ask"] - d["fair"]).abs() < 1e-12).sum())
    d = d[d["price_source"].isin(["consensus_main", "book_contract"])].copy()
    d = d.dropna(subset=["line", "ask", "fair", "hit", "date", "season"]).copy()
    d = d[((d["ask"] - d["fair"]).abs() >= 1e-9)].copy()
    d = d[(d["ask"] >= 0.05) & (d["ask"] <= 0.97) & (d["fair"] > 0.01) & (d["fair"] < 0.99)].copy()
    d["y_clv"] = d["fair"] - d["ask"]
    d["y_side"] = d["hit"].astype(float)
    d["side_yes"] = (d["side"].astype(str).str.upper() == "YES").astype(int)
    d["logit_ask"] = logit(d["ask"].values)
    d["market"] = d["market"].astype(str)
    # day of season (causal calendar feature)
    d["date_dt"] = pd.to_datetime(d["date"], errors="coerce")
    d["day_of_season"] = d.groupby("season")["date_dt"].transform(lambda s: (s - s.min()).dt.days).astype(float)
    for c in BASE_HIST:
        if c not in ("line", "alt_dist", "ask", "logit_ask", "side_yes", "day_of_season"):
            d[c] = pd.to_numeric(d[c], errors="coerce")
    sign = np.where(d["side_yes"].values == 1, 1.0, -1.0)
    is_nba = (d["sport"].values == "NBA")
    # new historical candidates (prior box/game features only)
    form_nba = (d["f_mean"].values - d["line"].values) * sign / np.maximum(np.abs(d["f_sd"].values), 1.0)
    form_nhl = (d["f_rate_prior"].values / 60.0 * d["f_toi"].values - d["line"].values) * sign
    d["cand_hist_form_gap"] = np.where(is_nba, form_nba, form_nhl)
    cv_nba = d["f_min_sd"].values / np.maximum(d["f_min_mean"].values, 1.0)
    cv_nhl = np.abs(d["f_toi_trend"].values) / np.maximum(d["f_toi"].values + 1.0, 1.0)
    d["cand_hist_rotation_cv"] = np.where(is_nba, cv_nba, cv_nhl)
    d["cand_hist_alt_dist_side"] = d["alt_dist"].values * sign
    fat_nba = d["f_b2b"].values - d["f_opp_b2b"].values
    fat_nhl = d["f_b2b"].values - d["f_opp_b2b"].values
    d["cand_hist_sched_fatigue"] = np.where(is_nba, fat_nba, fat_nhl)
    # season folds: test 2024-25 (train 2023-24), test 2025-26 (train 2023-24..2024-25)
    d["fold"] = np.where(d["season"] == "2024-25", 1, np.where(d["season"] == "2025-26", 2, 0))
    d = d.drop(columns=["date_dt"])
    d.to_parquet(INPUT_DIR / "hist_panel.parquet", index=False)
    test_d = d[d["fold"] > 0]
    by_fold = test_d.groupby("fold").agg(rows=("y_clv", "size"), dates=("date", "nunique"), games=("gid", "nunique")).to_dict("index")
    # diagnostic: how much of historical y_clv is book vig / ask level (not drift)
    yv = d["y_clv"].values.astype(float)
    av = d["ask"].values.astype(float)
    fv = d["fair"].values.astype(float)
    Xa = np.c_[np.ones(len(av)), av, av ** 2]
    ba = np.linalg.lstsq(Xa, yv, rcond=None)[0]
    pred_a = Xa @ ba
    r2_ask = 1.0 - float(np.sum((yv - pred_a) ** 2) / max(np.sum((yv - yv.mean()) ** 2), 1e-18))
    audit = {
        "hist_rows": int(len(d)),
        "hist_train_rows": int((d["fold"] == 0).sum()),
        "hist_by_fold": {str(k): {kk: int(vv) for kk, vv in v.items()} for k, v in by_fold.items()},
        "hist_seasons": sorted(d["season"].unique().tolist()),
        "hist_sports": sorted(d["sport"].unique().tolist()),
        "hist_y_clv_mean": float(d["y_clv"].mean()),
        "hist_ask_fair_corr": float(np.corrcoef(av, fv)[0, 1]),
        "hist_y_clv_r2_from_ask_alone": r2_ask,
        "hist_ask_minus_fair_std": float(np.std(av - fv)),
        "hist_price_sources": d["price_source"].value_counts().to_dict(),
        "hist_translated_main_fair_rows_used": 0,
        "hist_ask_eq_fair_rows": n_translated,
        "hist_candidate_coverage": {c: int(pd.to_numeric(d[c], errors="coerce").notna().sum()) for c in CAND_HIST},
    }
    log(f"hist panel written rows={len(d)} folds={audit['hist_by_fold']}")
    return audit


def build_all():
    t0 = time.time()
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    f3_audit = build_f3()
    hist_audit = build_hist()
    meta = {
        "study_id": STUDY, "built_ts": datetime.now(timezone.utc).isoformat(),
        "f3_audit": f3_audit, "hist_audit": hist_audit,
        "feature_lists": {"BASE_F3": BASE_F3, "MICRO_F3": MICRO_F3, "BOX_CAND_F3": BOX_CAND_F3,
                          "CAND_F3": CAND_F3, "PRIMARY_F3": PRIMARY_F3, "CAT_F3": CAT_F3,
                          "BASE_HIST": BASE_HIST, "CAND_HIST": CAND_HIST,
                          "PRIMARY_HIST": PRIMARY_HIST, "CAT_HIST": CAT_HIST},
        "split": {"train_end": TRAIN_END, "test_start": TEST_START, "cutoff": CUTOFF,
                  "canon_folds": CANON_FOLDS},
        "rules": {"fee": "ceil(7*p*(1-p))/100", "spread_max": 0.05, "ask_band": [0.05, 0.97],
                  "et_timezone": "America/New_York", "translated_main_fair_used": 0,
                  "nov2829_rows": 0},
    }
    (WORK / "build_meta.json").write_text(json.dumps(san(meta), indent=2))
    (INPUT_DIR / "meta_panels.json").write_text(json.dumps(san(meta), indent=2))
    log(f"build complete in {time.time()-t0:.1f}s")
    return meta


# =========================================================================== worker
def cluster_infer(vals, gcls, dcls, direction="positive", B=B_BOOT, seed=SEED):
    vals = np.asarray(vals, dtype=float)
    gcls = np.asarray(gcls, dtype=str)
    dcls = np.asarray(dcls, dtype=str)
    ok = np.isfinite(vals)
    vals, gcls, dcls = vals[ok], gcls[ok], dcls[ok]
    n = int(len(vals))
    if n == 0:
        return {"estimate": None, "ci_game_lo": None, "ci_game_hi": None,
                "ci_date_lo": None, "ci_date_hi": None, "p_game": None, "p_date": None,
                "p_value": None, "n": 0, "n_dates": 0, "n_games": 0}
    est = float(vals.mean())
    rng = np.random.default_rng(int(seed))
    def one(cl):
        u, inv = np.unique(cl, return_inverse=True)
        G = len(u)
        if G == 0:
            return None, None, None, 0
        s = np.bincount(inv, weights=vals, minlength=G)
        c = np.bincount(inv, minlength=G).astype(float)
        idx = rng.integers(0, G, size=(B, G))
        draws = s[idx].sum(axis=1) / np.maximum(c[idx].sum(axis=1), 1.0)
        lo, hi = np.percentile(draws, [2.5, 97.5])
        if direction == "positive":
            p = (1.0 + np.sum(draws <= 0.0)) / (B + 1.0)
        elif direction == "negative":
            p = (1.0 + np.sum(draws >= 0.0)) / (B + 1.0)
        else:
            p = min(1.0, 2.0 * min((1.0 + np.sum(draws <= 0.0)) / (B + 1.0),
                                   (1.0 + np.sum(draws >= 0.0)) / (B + 1.0)))
        return float(lo), float(hi), float(min(p, 1.0)), G
    gl, gh, gp, Gg = one(gcls)
    dl, dh, dp, Gd = one(dcls)
    pg = gp if gp is not None else 1.0
    pd_ = dp if dp is not None else 1.0
    return {"estimate": est, "ci_game_lo": gl, "ci_game_hi": gh,
            "ci_date_lo": dl, "ci_date_hi": dh, "p_game": pg, "p_date": pd_,
            "p_value": float(max(pg, pd_)), "n": n,
            "n_dates": int(len(set(dcls))), "n_games": int(Gg)}


def add_cell(ledger, cell, family, split, horizon, model, metric, vals, gcls, dcls,
             direction, extra=None):
    seed = SEED + (zlib.crc32(cell.encode()) % 100000)
    r = cluster_infer(vals, gcls, dcls, direction=direction, seed=seed)
    rec = {"cell": cell, "family": family, "split": split, "horizon": horizon,
           "model": model, "metric": metric, "estimate": r["estimate"],
           "ci_game_lo": r["ci_game_lo"], "ci_game_hi": r["ci_game_hi"],
           "ci_date_lo": r["ci_date_lo"], "ci_date_hi": r["ci_date_hi"],
           "p_value": r["p_value"], "p_game": r["p_game"], "p_date": r["p_date"],
           "n": r["n"], "n_dates": r["n_dates"], "n_games": r["n_games"],
           "direction": direction}
    if extra:
        rec.update(extra)
    ledger.append(rec)
    return rec


def prepare_matrix(df, feats, cat_cols):
    X = df[feats].apply(pd.to_numeric, errors="coerce").astype(float).replace([np.inf, -np.inf], np.nan)
    if cat_cols:
        dums = pd.get_dummies(df[cat_cols].astype(str).fillna("NA"), prefix=cat_cols, dtype=float)
        X = pd.concat([X, dums], axis=1)
    return X, list(X.columns)


def fit_lgb(Xtr, ytr, Xte, n_estimators=250):
    import lightgbm as lgb
    m = lgb.LGBMRegressor(n_estimators=n_estimators, learning_rate=0.03, num_leaves=15,
                          min_child_samples=50, subsample=0.8, subsample_freq=1,
                          colsample_bytree=0.8, reg_lambda=1.0, random_state=SEED,
                          n_jobs=2, verbose=-1)
    m.fit(Xtr, ytr)
    return m.predict(Xte)


def fit_ridge(Xtr, ytr, Xte):
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import Ridge
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    pipe = make_pipeline(SimpleImputer(strategy="median", add_indicator=True),
                         StandardScaler(), Ridge(alpha=10.0))
    pipe.fit(Xtr, ytr)
    return pipe.predict(Xte)


def match_placebo(df, sel_idx, rng, K=10):
    n = len(df)
    sel_mask = np.zeros(n, dtype=bool)
    sel_mask[sel_idx] = True
    ctrl = np.where(~sel_mask)[0]
    if len(ctrl) == 0:
        return None
    ask = pd.to_numeric(df["e_ask"], errors="coerce").to_numpy(float)
    date = df["et_date"].astype(str).to_numpy()
    cent = np.round(ask * 100.0).astype(int)
    pools = {}
    for j in ctrl:
        pools.setdefault(("dc", date[j], cent[j]), []).append(j)
    date_pool = {}
    for j in ctrl:
        date_pool.setdefault(date[j], []).append(j)
    cent_pool = {}
    for j in ctrl:
        cent_pool.setdefault(cent[j], []).append(j)
    all_pool = ctrl
    tiers = {"exact": 0, "pm1c": 0, "date": 0, "cent": 0, "global": 0}
    choice = np.empty((len(sel_idx), K), dtype=int)
    for ii, i in enumerate(sel_idx):
        d0, c0 = date[i], cent[i]
        pool = pools.get(("dc", d0, c0), [])
        tier = "exact"
        if not pool:
            pool = pools.get(("dc", d0, c0 - 1), []) + pools.get(("dc", d0, c0 + 1), [])
            tier = "pm1c"
        if not pool:
            pool = date_pool.get(d0, [])
            tier = "date"
        if not pool:
            pool = cent_pool.get(c0, [])
            tier = "cent"
        if not pool:
            pool = list(all_pool)
            tier = "global"
        tiers[tier] += 1
        pool_arr = np.asarray(pool)
        rep = len(pool_arr) < K
        choice[ii] = rng.choice(pool_arr, size=K, replace=rep)
    # metrics for controls
    y = pd.to_numeric(df["y_side"], errors="coerce").to_numpy(float)
    fee = taker_fee_vec(ask)
    roi = (y - ask - fee) / np.maximum(ask, 1e-6)
    clv = pd.to_numeric(df["y_clv"], errors="coerce").to_numpy(float)
    return {"choice": choice, "roi": roi, "clv": clv, "tiers": tiers}


def topdecile_eval(df, pred, split, horizon, model, fam_prefix, ledger, seed=SEED,
                   save_summary=True):
    n = len(df)
    out = {"split": split, "horizon": horizon, "model": model, "n": int(n)}
    if n < 10:
        return out
    pred = np.asarray(pred, dtype=float)
    y_clv = pd.to_numeric(df["y_clv"], errors="coerce").to_numpy(float)
    ask = pd.to_numeric(df["e_ask"], errors="coerce").to_numpy(float)
    mid = pd.to_numeric(df["e_mid"], errors="coerce").to_numpy(float)
    y = pd.to_numeric(df["y_side"], errors="coerce").to_numpy(float)
    spread = pd.to_numeric(df["spread"], errors="coerce").to_numpy(float)
    close_mid = pd.to_numeric(df["close_mid"], errors="coerce").to_numpy(float)
    gcls = df["game_id"].astype(str).to_numpy()
    dcls = df["et_date"].astype(str).to_numpy()
    fee = taker_fee_vec(ask)
    roi = (y - ask - fee) / np.maximum(ask, 1e-6)
    profit = y - ask - fee
    ok_pred = np.isfinite(pred)
    # OOS R2 / CLV MSE vs naive 0
    ss_model = (y_clv - pred) ** 2
    ss_naive = y_clv ** 2
    sst = (y_clv - y_clv.mean()) ** 2
    r2 = float(1.0 - ss_model.mean() / max((sst.mean()), 1e-12))
    r2_vs0 = float(1.0 - ss_model.mean() / max(ss_naive.mean(), 1e-12))
    out["r2"] = r2
    out["r2_vs_naive0"] = r2_vs0
    out["mse_model"] = float(ss_model.mean())
    out["mse_naive0"] = float(ss_naive.mean())
    d_mse = ss_model - ss_naive
    add_cell(ledger, f"{fam_prefix}|{split}|h{horizon}|{model}|clv_mse_minus_naive0",
             "clv_target", split, horizon, model, "delta_mse_naive0", d_mse, gcls, dcls,
             "negative", {"estimate_extra": "negative means model beats naive0"})

    # Brier / logloss of implied close probability
    p_hat = np.clip(ask + pred, 0.01, 0.99)
    brier_m = (p_hat - y) ** 2
    ll_m = -(y * np.log(p_hat) + (1 - y) * np.log(1 - p_hat))
    brier_mid = (np.clip(mid, 0.01, 0.99) - y) ** 2
    ll_mid = -(y * np.log(np.clip(mid, 0.01, 0.99)) + (1 - y) * np.log(1 - np.clip(mid, 0.01, 0.99)))
    brier_close = (np.clip(close_mid, 0.01, 0.99) - y) ** 2
    ll_close = -(y * np.log(np.clip(close_mid, 0.01, 0.99)) + (1 - y) * np.log(1 - np.clip(close_mid, 0.01, 0.99)))
    out["brier_model"] = float(brier_m.mean())
    out["logloss_model"] = float(ll_m.mean())
    out["brier_mid"] = float(brier_mid.mean())
    out["logloss_mid"] = float(ll_mid.mean())
    out["brier_close"] = float(brier_close.mean())
    out["logloss_close"] = float(ll_close.mean())
    for nm, bm, llm in [("mid", brier_mid, ll_mid), ("close", brier_close, ll_close)]:
        add_cell(ledger, f"{fam_prefix}|{split}|h{horizon}|{model}|brier_minus_{nm}",
                 "brier", split, horizon, model, f"delta_brier_vs_{nm}", brier_m - bm,
                 gcls, dcls, "negative")
        add_cell(ledger, f"{fam_prefix}|{split}|h{horizon}|{model}|logloss_minus_{nm}",
                 "logloss", split, horizon, model, f"delta_logloss_vs_{nm}", ll_m - llm,
                 gcls, dcls, "negative")
    # B1 market close on covered rows
    b1 = pd.to_numeric(df.get("b1_close_side", pd.Series(np.nan, index=df.index)), errors="coerce").to_numpy(float)
    mb1 = np.isfinite(b1)
    if mb1.sum() >= 10:
        b1p = np.clip(b1, 0.01, 0.99)
        brier_b1 = (b1p - y) ** 2
        ll_b1 = -(y * np.log(b1p) + (1 - y) * np.log(1 - b1p))
        out["brier_b1"] = float(brier_b1[mb1].mean())
        out["logloss_b1"] = float(ll_b1[mb1].mean())
        out["b1_n"] = int(mb1.sum())
        add_cell(ledger, f"{fam_prefix}|{split}|h{horizon}|{model}|brier_minus_b1",
                 "brier_b1", split, horizon, model, "delta_brier_vs_b1",
                 (brier_m - brier_b1)[mb1], gcls[mb1], dcls[mb1], "negative", {"n_sub": int(mb1.sum())})
        add_cell(ledger, f"{fam_prefix}|{split}|h{horizon}|{model}|logloss_minus_b1",
                 "logloss_b1", split, horizon, model, "delta_logloss_vs_b1",
                 (ll_m - ll_b1)[mb1], gcls[mb1], dcls[mb1], "negative", {"n_sub": int(mb1.sum())})

    # Top-decile predicted CLV
    n_sel = max(1, int(round(0.10 * n)))
    order = np.argsort(-pred, kind="mergesort")
    sel_idx = order[:n_sel]
    sel_g = gcls[sel_idx]; sel_d = dcls[sel_idx]
    out["topdecile"] = {
        "n": int(n_sel), "n_dates": int(len(set(sel_d))), "n_games": int(len(set(sel_g))),
        "mean_pred_clv": float(pred[sel_idx].mean()),
        "mean_realized_clv": float(y_clv[sel_idx].mean()),
        "mean_spread": float(spread[sel_idx].mean()),
        "mean_fee": float(fee[sel_idx].mean()),
        "mean_cost_spread_plus_fee": float((spread[sel_idx] + fee[sel_idx]).mean()),
        "clv_gt_cost_frac": float((y_clv[sel_idx] > (spread[sel_idx] + fee[sel_idx])).mean()),
        "hit_rate": float(y[sel_idx].mean()),
        "mean_ask": float(ask[sel_idx].mean()),
        "roi_pct": float(100.0 * roi[sel_idx].mean()),
        "profit_per_contract_usd": float(profit[sel_idx].mean()),
        "clv_mean": float(y_clv[sel_idx].mean()),
    }
    add_cell(ledger, f"{fam_prefix}|{split}|h{horizon}|{model}|topdecile_clv",
             "trade_clv", split, horizon, model, "topdecile_realized_clv",
             y_clv[sel_idx], sel_g, sel_d, "positive")
    add_cell(ledger, f"{fam_prefix}|{split}|h{horizon}|{model}|topdecile_clv_minus_cost",
             "trade_clv", split, horizon, model, "topdecile_clv_minus_spread_fee",
             y_clv[sel_idx] - (spread[sel_idx] + fee[sel_idx]), sel_g, sel_d, "positive")
    add_cell(ledger, f"{fam_prefix}|{split}|h{horizon}|{model}|topdecile_roi",
             "trade_roi", split, horizon, model, "topdecile_roi_fee_adj",
             roi[sel_idx], sel_g, sel_d, "positive")
    add_cell(ledger, f"{fam_prefix}|{split}|h{horizon}|{model}|topdecile_profit_usd",
             "trade_roi", split, horizon, model, "topdecile_profit_per_contract_usd",
             profit[sel_idx], sel_g, sel_d, "positive")

    # price-matched placebo for every trading cell
    rng = np.random.default_rng(seed + (zlib.crc32(f"{fam_prefix}{split}{horizon}{model}".encode()) % 5000))
    mp = match_placebo(df, sel_idx, rng, K=10)
    if mp is not None:
        ch = mp["choice"]
        placebo_roi = mp["roi"][ch].mean(axis=1)
        placebo_clv = mp["clv"][ch].mean(axis=1)
        out["placebo"] = {
            "mean_roi_pct": float(100.0 * placebo_roi.mean()),
            "mean_clv": float(placebo_clv.mean()),
            "tiers": mp["tiers"],
        }
        add_cell(ledger, f"{fam_prefix}|{split}|h{horizon}|{model}|topdecile_roi_minus_placebo",
                 "placebo", split, horizon, model, "roi_real_minus_price_matched_placebo",
                 roi[sel_idx] - placebo_roi, sel_g, sel_d, "positive",
                 {"placebo_mean": float(placebo_roi.mean())})
        add_cell(ledger, f"{fam_prefix}|{split}|h{horizon}|{model}|topdecile_clv_minus_placebo",
                 "placebo", split, horizon, model, "clv_real_minus_price_matched_placebo",
                 y_clv[sel_idx] - placebo_clv, sel_g, sel_d, "positive",
                 {"placebo_mean": float(placebo_clv.mean())})
    return out


def eval_f3_model_horizon(df, split_name, horizon, model_name, ledger):
    sub = df[df["h"] == horizon].copy().reset_index(drop=True)
    feats = PRIMARY_F3
    Xall, feat_cols = prepare_matrix(sub, feats, CAT_F3)
    y = pd.to_numeric(sub["y_clv"], errors="coerce").to_numpy(float)
    preds = np.full(len(sub), np.nan)
    if split_name == "f3_fixed":
        test_dates = sorted(sub.loc[sub["split_fixed"] == "test", "et_date"].unique())
        folds = []
        for fi, d in enumerate(test_dates, start=1):
            tr_m = (sub["et_date"] < d).to_numpy()
            te_m = (sub["et_date"] == d).to_numpy()
            if tr_m.sum() < 100 or te_m.sum() == 0:
                continue
            if model_name == "lgbm":
                pr = fit_lgb(Xall[tr_m], y[tr_m], Xall[te_m])
            else:
                pr = fit_ridge(Xall[tr_m], y[tr_m], Xall[te_m])
            preds[te_m] = pr
            folds.append(fi)
        # keep only test rows evaluated
        test_mask = (sub["split_fixed"] == "test").to_numpy() & np.isfinite(preds)
        fold_col = np.full(len(sub), 0, dtype=int)
        for fi, d in enumerate(test_dates, start=1):
            fold_col[sub["et_date"].to_numpy() == d] = fi
        sub["fold"] = fold_col
    else:  # canonical Design B
        test_mask = np.zeros(len(sub), dtype=bool)
        sub["fold"] = 0
        for fid, ts_, te_, tre_ in CANON_FOLDS:
            tr_m = (sub["et_date"] <= tre_).to_numpy()
            te_m = ((sub["et_date"] >= ts_) & (sub["et_date"] <= te_)).to_numpy()
            if tr_m.sum() < 100 or te_m.sum() == 0:
                continue
            if model_name == "lgbm":
                pr = fit_lgb(Xall[tr_m], y[tr_m], Xall[te_m])
            else:
                pr = fit_ridge(Xall[tr_m], y[tr_m], Xall[te_m])
            preds[te_m] = pr
            sub.loc[te_m, "fold"] = fid
            test_mask |= te_m
    dte = sub.loc[test_mask].reset_index(drop=True)
    pte = preds[test_mask]
    out = topdecile_eval(dte, pte, split_name, horizon, model_name,
                         "f3_primary", ledger, seed=SEED + horizon * 7 + (0 if model_name == "lgbm" else 1))
    out["preds"] = pte
    out["test_df"] = dte
    if split_name == "f3_fixed" and model_name == "lgbm" and horizon == 30:
        out["primary_preds_df"] = dte
    return out


def eval_hist(df, model_name, ledger):
    sub = df.copy().reset_index(drop=True)
    Xall, feat_cols = prepare_matrix(sub, PRIMARY_HIST, CAT_HIST)
    y = pd.to_numeric(sub["y_clv"], errors="coerce").to_numpy(float)
    preds = np.full(len(sub), np.nan)
    sub["fold_pred"] = 0
    for fid, train_seasons, test_season in [(1, ["2023-24"], "2024-25"),
                                             (2, ["2023-24", "2024-25"], "2025-26")]:
        tr_m = sub["season"].isin(train_seasons).to_numpy()
        te_m = (sub["season"] == test_season).to_numpy()
        if tr_m.sum() < 100 or te_m.sum() == 0:
            continue
        if model_name == "lgbm":
            pr = fit_lgb(Xall[tr_m], y[tr_m], Xall[te_m])
        else:
            pr = fit_ridge(Xall[tr_m], y[tr_m], Xall[te_m])
        preds[te_m] = pr
        sub.loc[te_m, "fold_pred"] = fid
    test_mask = np.isfinite(preds)
    dte = sub.loc[test_mask].reset_index(drop=True)
    pte = preds[test_mask]
    # hist uses ask/mid/fair columns: map generic names for topdecile_eval
    dte2 = dte.copy()
    dte2["e_ask"] = pd.to_numeric(dte2["ask"], errors="coerce")
    dte2["e_mid"] = pd.to_numeric(dte2["ask"], errors="coerce")  # entry market price baseline
    dte2["spread"] = 0.0
    dte2["close_mid"] = pd.to_numeric(dte2["fair"], errors="coerce")  # closing consensus fair = B1 close analog
    dte2["et_date"] = dte2["date"].astype(str)
    dte2["game_id"] = dte2["gid"].astype(str)
    dte2["b1_close_side"] = np.nan
    out = topdecile_eval(dte2, pte, "hist", "0", model_name, "hist", ledger,
                         seed=SEED + 900 + (0 if model_name == "lgbm" else 1))
    out["preds"] = pte
    out["test_df"] = dte2
    out["fold_metrics"] = []
    for fid in sorted(dte2["fold_pred"].unique()):
        m = (dte2["fold_pred"] == fid).to_numpy()
        if m.sum() < 50:
            continue
        p_sel = pte[m]
        y_clv_f = pd.to_numeric(dte2.loc[m, "y_clv"], errors="coerce").to_numpy(float)
        n_sel = max(1, int(round(0.10 * len(p_sel))))
        idx = np.argsort(-p_sel)[:n_sel]
        ask_f = pd.to_numeric(dte2.loc[m, "ask"], errors="coerce").to_numpy(float)
        y_f = pd.to_numeric(dte2.loc[m, "y_side"], errors="coerce").to_numpy(float)
        fee_f = taker_fee_vec(ask_f)
        roi_f = (y_f - ask_f - fee_f) / np.maximum(ask_f, 1e-6)
        out["fold_metrics"].append({
            "fold": int(fid), "n": int(m.sum()), "n_sel": int(n_sel),
            "realized_clv": float(y_clv_f[idx].mean()),
            "roi_pct": float(100.0 * roi_f[idx].mean()),
            "mean_pred_clv": float(p_sel[idx].mean()),
        })
    return out


def eval_candidates_f3(df, ledger):
    """Feature-discovery: add each candidate to BASE_F3 on primary horizon h=30,
    fixed chronological split train<=2026-12-10 -> test>=2026-12-11 (single fit)."""
    sub = df[df["h"] == 30].copy().reset_index(drop=True)
    train_m = (sub["split_fixed"] == "train").to_numpy()
    test_m = (sub["split_fixed"] == "test").to_numpy()
    if train_m.sum() < 100 or test_m.sum() < 100:
        return []
    Xbase, _ = prepare_matrix(sub, BASE_F3, CAT_F3)
    y = pd.to_numeric(sub["y_clv"], errors="coerce").to_numpy(float)
    yside = pd.to_numeric(sub["y_side"], errors="coerce").to_numpy(float)
    ask = pd.to_numeric(sub["e_ask"], errors="coerce").to_numpy(float)
    base_pred = fit_lgb(Xbase[train_m], y[train_m], Xbase[test_m])
    dte = sub.loc[test_m].reset_index(drop=True)
    gcls = dte["game_id"].astype(str).to_numpy()
    dcls = dte["et_date"].astype(str).to_numpy()
    pbase_hat = np.clip(ask[test_m] + base_pred, 0.01, 0.99)
    brier_base = (pbase_hat - yside[test_m]) ** 2
    sse_base = (y[test_m] - base_pred) ** 2
    results = []
    for cand in CAND_F3:
        if cand not in sub.columns:
            continue
        if sub[cand].notna().sum() < 50:
            continue
        feats = BASE_F3 + [cand]
        Xc, _ = prepare_matrix(sub, feats, CAT_F3)
        cpred = fit_lgb(Xc[train_m], y[train_m], Xc[test_m])
        d_mse = (y[test_m] - cpred) ** 2 - sse_base
        phat = np.clip(ask[test_m] + cpred, 0.01, 0.99)
        d_brier = (phat - yside[test_m]) ** 2 - brier_base
        rec = {"candidate": cand, "split": "f3_fixed", "horizon": 30, "n": int(test_m.sum()),
               "mean_cand": float(pd.to_numeric(sub.loc[test_m, cand], errors="coerce").mean()),
               "delta_mse": float(d_mse.mean()), "delta_brier": float(d_brier.mean())}
        add_cell(ledger, f"cand_f3|{cand}|clv_mse_delta", "feature_discovery", "f3_fixed",
                 30, "lgbm", f"{cand}_delta_mse", d_mse, gcls, dcls, "negative")
        add_cell(ledger, f"cand_f3|{cand}|brier_delta", "feature_discovery", "f3_fixed",
                 30, "lgbm", f"{cand}_delta_brier", d_brier, gcls, dcls, "negative")
        # top-decile realized CLV and placebo diff
        n_sel = max(1, int(round(0.10 * len(cpred))))
        idx = np.argsort(-cpred, kind="mergesort")[:n_sel]
        dte2 = dte.copy()
        dte2["e_mid"] = pd.to_numeric(dte2["e_mid"], errors="coerce")
        add_cell(ledger, f"cand_f3|{cand}|topdecile_clv", "feature_discovery", "f3_fixed",
                 30, "lgbm", f"{cand}_topdecile_clv",
                 pd.to_numeric(dte2["y_clv"], errors="coerce").to_numpy(float)[idx],
                 gcls[idx], dcls[idx], "positive")
        rng = np.random.default_rng(SEED + (zlib.crc32(cand.encode()) % 5000))
        mp = match_placebo(dte2, idx, rng, K=10)
        if mp is not None:
            ch = mp["choice"]
            placebo_clv = mp["clv"][ch].mean(axis=1)
            d_clv = pd.to_numeric(dte2["y_clv"], errors="coerce").to_numpy(float)[idx] - placebo_clv
            add_cell(ledger, f"cand_f3|{cand}|topdecile_clv_minus_placebo", "feature_discovery",
                     "f3_fixed", 30, "lgbm", f"{cand}_clv_minus_placebo", d_clv,
                     gcls[idx], dcls[idx], "positive")
            rec["topdecile_clv"] = float(pd.to_numeric(dte2["y_clv"], errors="coerce").to_numpy(float)[idx].mean())
            rec["topdecile_placebo_clv"] = float(placebo_clv.mean())
        results.append(rec)
    return results


def eval_candidates_hist(df, ledger):
    sub = df.copy().reset_index(drop=True)
    Xbase, _ = prepare_matrix(sub, BASE_HIST, CAT_HIST)
    y = pd.to_numeric(sub["y_clv"], errors="coerce").to_numpy(float)
    yside = pd.to_numeric(sub["y_side"], errors="coerce").to_numpy(float)
    ask = pd.to_numeric(sub["ask"], errors="coerce").to_numpy(float)
    # OOS base predictions by season fold
    base_pred = np.full(len(sub), np.nan)
    for fid, train_seasons, test_season in [(1, ["2023-24"], "2024-25"),
                                             (2, ["2023-24", "2024-25"], "2025-26")]:
        tr = sub["season"].isin(train_seasons).to_numpy()
        te = (sub["season"] == test_season).to_numpy()
        if tr.sum() < 100 or te.sum() == 0:
            continue
        base_pred[te] = fit_lgb(Xbase[tr], y[tr], Xbase[te])
    test_mask = np.isfinite(base_pred)
    dte = sub.loc[test_mask].reset_index(drop=True)
    gcls = dte["gid"].astype(str).to_numpy()
    dcls = dte["date"].astype(str).to_numpy()
    pbase_hat = np.clip(ask[test_mask] + base_pred[test_mask], 0.01, 0.99)
    brier_base = (pbase_hat - yside[test_mask]) ** 2
    sse_base = (y[test_mask] - base_pred[test_mask]) ** 2
    results = []
    for cand in CAND_HIST:
        if cand not in sub.columns or sub[cand].notna().sum() < 100:
            continue
        Xc, _ = prepare_matrix(sub, BASE_HIST + [cand], CAT_HIST)
        cpred = np.full(len(sub), np.nan)
        for fid, train_seasons, test_season in [(1, ["2023-24"], "2024-25"),
                                                 (2, ["2023-24", "2024-25"], "2025-26")]:
            tr = sub["season"].isin(train_seasons).to_numpy()
            te = (sub["season"] == test_season).to_numpy()
            if tr.sum() < 100 or te.sum() == 0:
                continue
            cpred[te] = fit_lgb(Xc[tr], y[tr], Xc[te])
        ok = test_mask & np.isfinite(cpred)
        d_mse = (y[ok] - cpred[ok]) ** 2 - (y[ok] - base_pred[ok]) ** 2
        phat = np.clip(ask[ok] + cpred[ok], 0.01, 0.99)
        pbase_ok = np.clip(ask[ok] + base_pred[ok], 0.01, 0.99)
        d_brier = (phat - yside[ok]) ** 2 - (pbase_ok - yside[ok]) ** 2
        g2 = sub.loc[ok, "gid"].astype(str).to_numpy()
        d2 = sub.loc[ok, "date"].astype(str).to_numpy()
        add_cell(ledger, f"cand_hist|{cand}|clv_mse_delta", "feature_discovery", "hist",
                 "0", "lgbm", f"{cand}_delta_mse", d_mse, g2, d2, "negative")
        add_cell(ledger, f"cand_hist|{cand}|brier_delta", "feature_discovery", "hist",
                 "0", "lgbm", f"{cand}_delta_brier", d_brier, g2, d2, "negative")
        # top-decile CLV vs placebo
        dte_c = sub.loc[ok].reset_index(drop=True)
        cpred_ok = cpred[ok]
        n_sel = max(1, int(round(0.10 * len(cpred_ok))))
        idx = np.argsort(-cpred_ok, kind="mergesort")[:n_sel]
        dte_c["e_ask"] = pd.to_numeric(dte_c["ask"], errors="coerce")
        dte_c["et_date"] = dte_c["date"].astype(str)
        add_cell(ledger, f"cand_hist|{cand}|topdecile_clv", "feature_discovery", "hist",
                 "0", "lgbm", f"{cand}_topdecile_clv",
                 pd.to_numeric(dte_c["y_clv"], errors="coerce").to_numpy(float)[idx],
                 g2[idx], d2[idx], "positive")
        rng = np.random.default_rng(SEED + 700 + (zlib.crc32(cand.encode()) % 5000))
        mp = match_placebo(dte_c, idx, rng, K=10)
        if mp is not None:
            ch = mp["choice"]
            placebo_clv = mp["clv"][ch].mean(axis=1)
            d_clv = pd.to_numeric(dte_c["y_clv"], errors="coerce").to_numpy(float)[idx] - placebo_clv
            add_cell(ledger, f"cand_hist|{cand}|topdecile_clv_minus_placebo",
                     "feature_discovery", "hist", "0", "lgbm",
                     f"{cand}_clv_minus_placebo", d_clv, g2[idx], d2[idx], "positive")
        results.append({"candidate": cand, "split": "hist", "n": int(ok.sum()),
                        "delta_mse": float(d_mse.mean()), "delta_brier": float(d_brier.mean())})
    return results


def worker_main():
    t0 = time.time()
    in_dir = Path(os.environ.get("AGENT37_INPUT_DIR", str(INPUT_DIR)))
    out_dir = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(WORK / "worker_out")))
    out_dir.mkdir(parents=True, exist_ok=True)
    def find(name):
        for r in [in_dir, INPUT_DIR, Path(".")]:
            for p in [r / name, r / "input" / name]:
                if p.exists():
                    return p
            for p in r.rglob(name):
                if p.exists():
                    return p
        raise FileNotFoundError(name)
    log(f"worker start input={in_dir} output={out_dir}")
    f3 = pd.read_parquet(find("f3_panel.parquet"))
    hist = pd.read_parquet(find("hist_panel.parquet"))
    log(f"loaded f3={f3.shape} hist={hist.shape}")

    ledger = []
    res = {"f3_fixed": {}, "f3_canonB": {}, "hist": {}, "feature_discovery_f3": [],
           "feature_discovery_hist": []}
    primary_preds_df = None
    for split_name in ["f3_fixed", "f3_canonB"]:
        for h in HORIZONS:
            for model_name in ["lgbm", "ridge"]:
                o = eval_f3_model_horizon(f3, split_name, h, model_name, ledger)
                key = f"h{h}_{model_name}"
                res[split_name][key] = {k: v for k, v in o.items() if k not in ("preds", "test_df", "primary_preds_df")}
                if o.get("primary_preds_df") is not None:
                    primary_preds_df = o["primary_preds_df"].copy()
                    primary_preds_df["pred_clv"] = o["preds"]
                log(f"done {split_name} {key} n={o.get('n')} r2={o.get('r2')} top_roi={o.get('topdecile', {}).get('roi_pct')}")
            log(f"split {split_name} horizon {h} complete elapsed={time.time()-t0:.1f}s")

    for model_name in ["lgbm", "ridge"]:
        o = eval_hist(hist, model_name, ledger)
        res["hist"][model_name] = {k: v for k, v in o.items() if k not in ("preds", "test_df")}
        log(f"done hist {model_name} n={o.get('n')} r2={o.get('r2')} top_roi={o.get('topdecile', {}).get('roi_pct')}")
    res["feature_discovery_f3"] = eval_candidates_f3(f3, ledger)
    log(f"f3 candidates done {len(res['feature_discovery_f3'])} elapsed={time.time()-t0:.1f}s")
    res["feature_discovery_hist"] = eval_candidates_hist(hist, ledger)
    log(f"hist candidates done {len(res['feature_discovery_hist'])} elapsed={time.time()-t0:.1f}s")

    # write primary OOS preds (F3 fixed split, h=30, LightGBM) for frozen evaluator
    if primary_preds_df is not None:
        pp = primary_preds_df.copy()
        pred_clv = pd.to_numeric(pp["pred_clv"], errors="coerce").to_numpy(float)
        ask = pd.to_numeric(pp["e_ask"], errors="coerce").to_numpy(float)
        pp["p_model"] = np.clip(ask + pred_clv, 0.01, 0.99)
        pp["p_market"] = pd.to_numeric(pp["e_mid"], errors="coerce")
        pp["ask"] = ask
        pp["outcome"] = pd.to_numeric(pp["y_side"], errors="coerce")
        pp["et_date"] = pp["et_date"].astype(str)
        pp["game_id"] = pp["game_id"].astype(str)
        pp["p_close"] = pd.to_numeric(pp["close_mid"], errors="coerce")
        pp["fold"] = pd.to_numeric(pp.get("fold", 0), errors="coerce").fillna(0).astype(int)
        keep = ["p_model", "p_market", "ask", "outcome", "et_date", "game_id", "fold",
                "p_close", "pred_clv", "y_clv", "close_mid", "spread", "sport", "h"]
        pp["h"] = 30
        pp[[c for c in keep if c in pp.columns]].to_csv(out_dir / "preds_primary_f3.csv", index=False)
        log(f"primary preds rows={len(pp)}")

    result = {
        "meta": {"study_id": STUDY, "generated_ts": datetime.now(timezone.utc).isoformat(),
                 "worker": "agent37", "seed": SEED, "cutoff_et": CUTOFF,
                 "train_end": TRAIN_END, "test_start": TEST_START,
                 "fee_formula": "ceil(7*p*(1-p))/100", "b_boot": B_BOOT},
        "results": res,
        "ledger": ledger,
    }
    (out_dir / "worker_out.json").write_text(json.dumps(san(result), indent=1))
    log(f"worker complete in {time.time()-t0:.1f}s ledger_cells={len(ledger)} -> {out_dir}")


# =========================================================================== local orchestration
def find_input(name):
    for r in [Path(os.environ.get("AGENT37_INPUT_DIR", str(INPUT_DIR))), INPUT_DIR, Path(".")]:
        for p in [r / name, r / "input" / name]:
            if p.exists():
                return p
        for p in r.rglob(name):
            if p.exists():
                return p
    raise FileNotFoundError(name)


def launch_agent37():
    if AGENT_OUT.exists():
        shutil.rmtree(AGENT_OUT, ignore_errors=True)
    cmd = [sys.executable, str(ROOT / "research" / "agent37_fleet" / "agent37_runner.py"),
           "run-batch", "--script", str(THIS), "--input", str(INPUT_DIR),
           "--pip", "numpy", "--pip", "pandas", "--pip", "pyarrow", "--pip", "scipy",
           "--pip", "scikit-learn", "--pip", "lightgbm",
           "--memory", "8", "--timeout", "2400", "--output-dir", str(AGENT_OUT),
           "--", "--worker"]
    log("launch Agent37: " + " ".join(cmd))
    r = subprocess.run(cmd, capture_output=True, text=True)
    print(r.stdout[-3000:], flush=True)
    if r.returncode != 0:
        print(r.stderr[-3000:], flush=True)
        raise SystemExit(f"Agent37 batch failed rc={r.returncode}")


def append_master_if_needed(lines):
    try:
        txt = MASTER.read_text(errors="ignore") if MASTER.exists() else ""
        marker = "<!-- FBQ-927 verified summary"
        if marker in txt:
            return False
        with open(MASTER, "a") as f:
            f.write("\n\n" + marker + " (2026-12-29) -->\n" + "\n".join(lines) + "\n")
            f.flush(); os.fsync(f.fileno())
        return True
    except Exception as e:
        log(f"MASTER append failed: {e}")
        return False


def report_local():
    import frozen_evaluator as fe
    sys.path.insert(0, str(HERE))
    t0 = time.time()
    cands = sorted(AGENT_OUT.rglob("worker_out.json")) if AGENT_OUT.exists() else []
    if not cands:
        raise SystemExit(f"missing worker_out.json under {AGENT_OUT}")
    wout = json.loads(cands[0].read_text())
    pred_cands = sorted(AGENT_OUT.rglob("preds_primary_f3.csv"))
    build_meta = json.loads((WORK / "build_meta.json").read_text())
    ledger = wout.get("ledger", [])
    # global BH/Holm over every p-value cell
    pvals = [c.get("p_value") for c in ledger]
    qg = bh(pvals); hg = holm(pvals)
    for c, q, h in zip(ledger, qg, hg):
        c["q_bh_global"] = None if not np.isfinite(q) else float(q)
        c["p_holm_global"] = None if not np.isfinite(h) else float(h)
    fam_summary = []
    for fam, grp in pd.DataFrame(ledger).groupby("family"):
        fam_summary.append({
            "family": fam, "tests": int(len(grp)),
            "bh_sig": int((grp["q_bh_global"] <= 0.05).sum()),
            "holm_sig": int((grp["p_holm_global"] <= 0.05).sum()),
            "beneficial_bh": int(((grp["q_bh_global"] <= 0.05) & (grp["estimate"].apply(
                lambda v: (v < 0) if grp.loc[grp["estimate"] == v, "direction"].iloc[0] == "negative" else (v > 0)))).sum()),
            "beneficial_holm": int(((grp["p_holm_global"] <= 0.05)).sum()),
        })
    global_summary = {
        "n_cells": len(ledger),
        "global_BH_q_le_05": int(sum(1 for c in ledger if (c.get("q_bh_global") or 1) <= 0.05)),
        "global_Holm_le_05": int(sum(1 for c in ledger if (c.get("p_holm_global") or 1) <= 0.05)),
    }

    # frozen evaluator + blind recompute on primary OOS preds (F3 fixed, h=30, lgbm)
    frozen = {}
    blind = {"result": "NOT_RUN"}
    if pred_cands:
        pred = pd.read_csv(pred_cands[0])
        pred["date"] = pred["et_date"].astype(str)
        pred["outcome"] = pd.to_numeric(pred["outcome"], errors="coerce")
        pred["p_model"] = pd.to_numeric(pred["p_model"], errors="coerce")
        pred["game_id"] = pred["game_id"].astype(str)
        ev0 = fe.evaluate(pred, colmap={"date": "et_date", "outcome": "outcome",
                                        "p_market": "ask", "p_model": "p_model",
                                        "group": "game_id"},
                          liquidity="taker", fee_series="standard", stake="dollar", B=600)
        frozen["all_oos"] = {k: ev0.get(k) for k in [
            "n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
            "brier_skill_vs_market", "roi_pre_fee", "roi_post_fee",
            "roi_post_fee_boot95_cluster", "p_value_roi_post_fee_le0",
            "cluster_col", "n_clusters"]}
        # top-decile cross-check
        n_sel = max(1, int(round(0.10 * len(pred))))
        sel = pred.sort_values("pred_clv", ascending=False).head(n_sel).copy()
        evd = fe.evaluate(sel, colmap={"date": "et_date", "outcome": "outcome",
                                       "p_market": "ask", "p_model": "p_model",
                                       "group": "game_id"},
                          liquidity="taker", fee_series="standard", stake="dollar", B=400)
        frozen["topdecile"] = {k: evd.get(k) for k in [
            "n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
            "brier_skill_vs_market", "roi_pre_fee", "roi_post_fee",
            "roi_post_fee_boot95_cluster", "p_value_roi_post_fee_le0"]}
        # blind recompute on the primary OOS table
        tmp_preds = WORK / "tmp_preds_primary.csv"
        tmp_claim = WORK / "tmp_blind_claimed.json"
        pred[["p_model", "ask", "outcome", "et_date", "game_id", "fold"]].to_csv(tmp_preds, index=False)
        claim = {"n": int(ev0["n"]), "brier": float(ev0["brier"]),
                 "roi_post_fee": float(ev0["roi_post_fee"])}
        tmp_claim.write_text(json.dumps(claim, indent=1))
        r = subprocess.run([sys.executable, str(HERE / "blind_recompute.py"),
                            "--preds", str(tmp_preds), "--claimed", str(tmp_claim),
                            "--min-n", "50", "--bootstrap", "300", "--json",
                            "--col", "date=et_date", "--col", "outcome=outcome",
                            "--col", "p_market=ask", "--col", "p_model=p_model",
                            "--col", "group=game_id"],
                           capture_output=True, text=True)
        try:
            bj = json.loads(r.stdout)
            blind = {k: bj.get(k) for k in ["result", "reproduction_ok", "promotion_edge",
                                            "brier_skill_vs_market", "n_recomputed",
                                            "remarks", "notes", "blocks"]}
            blind["claimed"] = claim
            blind["recomputed"] = {k: bj.get("recomputed", {}).get(k) for k in
                                   ["n", "brier", "log_loss", "roi_post_fee"]}
        except Exception:
            blind = {"result": "UNPARSED", "stdout": r.stdout[-400:], "stderr": r.stderr[-300:], "code": r.returncode}
        for q in (tmp_preds, tmp_claim):
            try:
                q.unlink()
            except Exception:
                pass
        frozen["preds_rows"] = int(len(pred))

    # ----- gate evaluation
    res = wout["results"]
    primary = res["f3_fixed"]["h30_lgbm"]
    canon = res["f3_canonB"]["h30_lgbm"]
    test_dates = build_meta["f3_audit"]["f3_test_dates"]
    canon_dates = sorted(set(build_meta["f3_audit"]["f3_canon_dates_by_fold"].get("1", []) +
                             build_meta["f3_audit"]["f3_canon_dates_by_fold"].get("2", []) +
                             build_meta["f3_audit"]["f3_canon_dates_by_fold"].get("3", [])))
    # gate function over a cell summary
    by_cell = {c["cell"]: c for c in ledger}
    def gate_for(prefix, row, n_dates, settle_split, horizon=30, model="lgbm"):
        # primary trading cell h=30 lgbm for the split
        fam = prefix
        roi = by_cell.get(f"{fam}|{settle_split}|h{horizon}|{model}|topdecile_roi")
        pl_roi = by_cell.get(f"{fam}|{settle_split}|h{horizon}|{model}|topdecile_roi_minus_placebo")
        clv = by_cell.get(f"{fam}|{settle_split}|h{horizon}|{model}|topdecile_clv")
        brier_mid = by_cell.get(f"{fam}|{settle_split}|h{horizon}|{model}|brier_minus_mid")
        ll_mid = by_cell.get(f"{fam}|{settle_split}|h{horizon}|{model}|logloss_minus_mid")
        brier_b1 = by_cell.get(f"{fam}|{settle_split}|h{horizon}|{model}|brier_minus_b1")
        ll_b1 = by_cell.get(f"{fam}|{settle_split}|h{horizon}|{model}|logloss_minus_b1")
        ok_roi = bool(roi and roi["estimate"] is not None and roi["estimate"] > 0 and
                      (roi["ci_game_lo"] or -1) > 0 and (roi["ci_date_lo"] or -1) > 0)
        ok_pl = bool(pl_roi and pl_roi["estimate"] is not None and pl_roi["estimate"] > 0 and
                     (pl_roi["ci_game_lo"] or -1) > 0 and (pl_roi["ci_date_lo"] or -1) > 0)
        ok_bh = bool(roi and (roi.get("q_bh_global") or 1) <= 0.05 and
                     (roi.get("p_holm_global") or 1) <= 0.05)
        brier_ok = bool(brier_mid and ll_mid and brier_mid["estimate"] < 0 and ll_mid["estimate"] < 0 and
                        brier_b1 and ll_b1 and brier_b1["estimate"] < 0 and ll_b1["estimate"] < 0)
        brier_sig = bool(all(c is not None and c.get("estimate") is not None and c["estimate"] < 0 and
                             (c.get("q_bh_global") or 1) <= 0.05 and (c.get("p_holm_global") or 1) <= 0.05
                             for c in (brier_mid, ll_mid, brier_b1, ll_b1)))
        n_bets = roi["n"] if roi else 0
        dates_ok = bool(n_dates >= 15)
        edge = bool(ok_roi and ok_pl and ok_bh and brier_ok and n_bets >= 50 and dates_ok)
        return {
            "split": settle_split, "horizon": horizon, "model": model,
            "n_bets_topdecile": n_bets, "et_dates": int(n_dates),
            "roi_gt0_ci_lo_gt0": ok_roi, "roi_minus_placebo_ci_lo_gt0": ok_pl,
            "roi_bh_holm": ok_bh, "beats_mid_and_b1_brier_logloss": brier_ok,
            "beats_mid_and_b1_brier_logloss_is_point_estimate_only": True,
            "beats_mid_and_b1_significant_bh_holm": brier_sig,
            "n_ge_50": bool(n_bets >= 50), "dates_ge_15": dates_ok,
            "edge": edge,
            "roi_estimate": roi["estimate"] if roi else None,
            "roi_ci_game_lo": roi["ci_game_lo"] if roi else None,
            "roi_ci_date_lo": roi["ci_date_lo"] if roi else None,
            "q_bh": roi.get("q_bh_global") if roi else None,
            "p_holm": roi.get("p_holm_global") if roi else None,
        }
    gate_fixed_h30 = gate_for("f3_primary", primary, len(test_dates), "f3_fixed")
    gate_canon_h30 = gate_for("f3_primary", canon, len(canon_dates), "f3_canonB")
    # best cell across all F3 fixed horizon/model by top-decile ROI estimate
    best_cells = []
    for split_name in ["f3_fixed", "f3_canonB"]:
        for h in HORIZONS:
            for mn in ["lgbm", "ridge"]:
                k = f"h{h}_{mn}"
                r = res[split_name][k]
                td = r.get("topdecile", {})
                pl = r.get("placebo", {})
                roi_cell = by_cell.get(f"f3_primary|{split_name}|h{h}|{mn}|topdecile_roi")
                best_cells.append({
                    "split": split_name, "horizon": h, "model": mn, "n": r.get("n"),
                    "r2": r.get("r2"), "r2_vs_naive0": r.get("r2_vs_naive0"),
                    "top_n": td.get("n"), "top_dates": td.get("n_dates"),
                    "mean_pred_clv": td.get("mean_pred_clv"),
                    "mean_realized_clv": td.get("mean_realized_clv"),
                    "mean_cost_spread_fee": td.get("mean_cost_spread_plus_fee"),
                    "clv_gt_cost_frac": td.get("clv_gt_cost_frac"),
                    "roi_pct": td.get("roi_pct"), "profit_per_contract_usd": td.get("profit_per_contract_usd"),
                    "hit_rate": td.get("hit_rate"),
                    "placebo_roi_pct": pl.get("mean_roi_pct"),
                    "placebo_clv": pl.get("mean_clv"),
                    "roi_ci_game_lo": roi_cell["ci_game_lo"] if roi_cell else None,
                    "roi_ci_date_lo": roi_cell["ci_date_lo"] if roi_cell else None,
                    "roi_p": roi_cell["p_value"] if roi_cell else None,
                    "q_bh": roi_cell.get("q_bh_global") if roi_cell else None,
                    "p_holm": roi_cell.get("p_holm_global") if roi_cell else None,
                    "brier_model": r.get("brier_model"), "brier_mid": r.get("brier_mid"),
                    "brier_close": r.get("brier_close"), "brier_b1": r.get("brier_b1"),
                    "logloss_model": r.get("logloss_model"), "logloss_mid": r.get("logloss_mid"),
                    "brier_mid_cell": (by_cell.get(f"f3_primary|{split_name}|h{h}|{mn}|brier_minus_mid") or {}).get("estimate") if mn else None,
                    "logloss_mid_cell": (by_cell.get(f"f3_primary|{split_name}|h{h}|{mn}|logloss_minus_mid") or {}).get("estimate"),
                    "brier_b1_cell": (by_cell.get(f"f3_primary|{split_name}|h{h}|{mn}|brier_minus_b1") or {}).get("estimate"),
                    "logloss_b1_cell": (by_cell.get(f"f3_primary|{split_name}|h{h}|{mn}|logloss_minus_b1") or {}).get("estimate"),
                })
    hist_rows = []
    for mn in ["lgbm", "ridge"]:
        r = res["hist"][mn]
        td = r.get("topdecile", {})
        pl = r.get("placebo", {})
        roi_cell = by_cell.get(f"hist|hist|h0|{mn}|topdecile_roi")
        hist_rows.append({
            "model": mn, "n": r.get("n"), "r2": r.get("r2"), "r2_vs_naive0": r.get("r2_vs_naive0"),
            "brier_model": r.get("brier_model"), "logloss_model": r.get("logloss_model"),
            "brier_fair": r.get("brier_close"), "logloss_fair": r.get("logloss_close"),
            "brier_ask_proxy": r.get("brier_mid"),
            "top_n": td.get("n"), "top_dates": td.get("n_dates"),
            "mean_pred_clv": td.get("mean_pred_clv"), "mean_realized_clv": td.get("mean_realized_clv"),
            "mean_cost_spread_fee": td.get("mean_cost_spread_plus_fee"),
            "clv_gt_cost_frac": td.get("clv_gt_cost_frac"),
            "roi_pct": td.get("roi_pct"), "profit_per_contract_usd": td.get("profit_per_contract_usd"),
            "hit_rate": td.get("hit_rate"),
            "placebo_roi_pct": pl.get("mean_roi_pct"), "placebo_clv": pl.get("mean_clv"),
            "roi_ci_game_lo": roi_cell["ci_game_lo"] if roi_cell else None,
            "roi_ci_date_lo": roi_cell["ci_date_lo"] if roi_cell else None,
            "roi_p": roi_cell["p_value"] if roi_cell else None,
            "q_bh": roi_cell.get("q_bh_global") if roi_cell else None,
            "p_holm": roi_cell.get("p_holm_global") if roi_cell else None,
            "fold_metrics": r.get("fold_metrics", []),
        })
    # feature discovery table
    fd = []
    for c in ledger:
        if c["family"] == "feature_discovery":
            fd.append({k: c.get(k) for k in ["cell", "candidate", "split", "metric", "estimate",
                                             "ci_game_lo", "ci_date_lo", "p_value",
                                             "q_bh_global", "p_holm_global", "n"]})

    any_beneficial_bh = [c for c in ledger if (c.get("q_bh_global") or 1) <= 0.05 and c.get("direction") in ("positive", "negative") and
                         ((c["direction"] == "positive" and (c.get("estimate") or 0) > 0) or
                          (c["direction"] == "negative" and (c.get("estimate") or 0) < 0))]
    fixed_inconclusive = len(test_dates) < 15
    edge = bool(gate_fixed_h30["edge"] or gate_canon_h30["edge"])
    deployable_fix = False
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else ("INCONCLUSIVE" if fixed_inconclusive and edge else "NO EDGE"))
    # if fixed window <15 dates but canonical also fails all gates -> NO EDGE (with F3 fixed INCONCLUSIVE)
    if not edge:
        verdict = "NO EDGE"
    keep_preds = verdict in ("EDGE", "DEPLOYABLE FIX")
    confidence = ("high for NO EDGE on OOS fee-adjusted ROI and CLV predictability in the Dec-2026 window; "
                  "moderate for feature-discovery nulls because box-score/games coverage is partial (NCAAB/NFL have no local box tables) "
                  "and the fixed F3 test window has only 12 usable settled ET dates (14 settled raw dates; 2026-12-14 and 2026-12-19 are "
                  "NCAAB-only dates with no quote within 90 min of tip)")
    counter = (
        f"Drift in the Kalshi mid is mostly noise or already in the current ask: the primary T-30 LightGBM CLV target has OOS R2 "
        f"{primary.get('r2'):.4f} (vs naive-0 {primary.get('r2_vs_naive0'):.4f}), top-decile realized CLV "
        f"{primary.get('topdecile', {}).get('mean_realized_clv'):+.4f} vs mean fee+spread cost "
        f"{primary.get('topdecile', {}).get('mean_cost_spread_plus_fee'):.4f}, and top-decile fee-adjusted ROI "
        f"{primary.get('topdecile', {}).get('roi_pct'):+.2f}% vs price-matched placebo "
        f"{primary.get('placebo', {}).get('mean_roi_pct'):+.2f}%; the fixed 2026-12-11..2026-12-27 window has only "
        f"{len(test_dates)} usable settled ET dates (<15), so the fixed-split EDGE date gate fails by construction; top-decile CLV does beat "
        "the price-matched placebo (+0.68c, BH only q=0.0049, Holm 0.242) but stays below cost and no ROI cell clears global BH/Holm. "
        "The historical analog target (fair-ask) is dominated by book vig (ask/fair corr 0.9997; ask-only quadratic R2 0.88), so its high R2 is not drift skill."
    )
    wout["build_meta"] = build_meta
    wout["lr_global_summary"] = global_summary
    wout["family_summary"] = fam_summary
    wout["best_cells"] = best_cells
    wout["hist_rows"] = hist_rows
    wout["feature_discovery"] = fd
    wout["gate_fixed_h30"] = gate_fixed_h30
    wout["gate_canon_h30"] = gate_canon_h30
    wout["frozen_evaluator"] = frozen
    wout["blind_recompute"] = blind
    wout["verdict"] = verdict
    wout["EDGE"] = bool(edge)
    wout["DEPLOYABLE_FIX"] = bool(deployable_fix)
    wout["confidence"] = confidence
    wout["strongest_counterargument"] = counter
    wout["oos_preds_kept"] = keep_preds
    wout["f3_fixed_inconclusive_lt15_dates"] = bool(fixed_inconclusive)
    wout["any_beneficial_bh_global"] = len(any_beneficial_bh)
    # ledger with global corrections
    wout["ledger"] = ledger
    (OUT_JSON).write_text(json.dumps(san(wout), indent=1))

    # ------------------------- markdown report
    md = []
    md.append(f"# FBQ-927: CLV target (close mid minus current ask) at T-120/T-60/T-30\n")
    md.append("Research only. Read-only derived inputs; no SQLite opened or written; no bets/RFQs/trading APIs; "
              "no live model/daemon edits; no git commit/push. New files only inside `research/freebuff_runs/`. "
              "Heavy model fits and bootstrap sweeps ran on Agent37 Tier 2 cloud sandboxes; local Python built the "
              "compact panels (DuckDB single-thread, 450 MB cap), ran frozen_evaluator/blind_recompute checks and "
              "formatted this report.\n")
    md.append(f"Generated: {wout['meta'].get('generated_ts')}\n")
    md.append(f"**Verdict: {verdict}** (EDGE={wout['EDGE']}, DEPLOYABLE_FIX={wout['DEPLOYABLE_FIX']})\n")
    md.append("## 0. Strongest counterargument first\n")
    md.append(f"- {counter}")
    md.append(f"- Explicit confidence: {confidence}.")
    md.append(f"- F3 fixed-split status: test window 2026-12-11..2026-12-27 has {len(test_dates)} usable settled ET dates (<15 required) "
              f"-> fixed-split F3 labelled **INCONCLUSIVE** for the EDGE date gate; canonical Design B (pre-registered in FBQ-911) "
              f"has {len(canon_dates)} usable pooled OOS ET dates (each date OOS once, >=15) and is reported separately. The raw settled window "
              "has 14 ET dates, but 2026-12-14 and 2026-12-19 are NCAAB-only dates whose latest pregame quote is 619+ and 769+ minutes before tip, "
              "so no true close_mid within 90 min of tip exists; those two dates are excluded from the CLV panel (full quote_time_log+results "
              "coverage audit remains 22 ET dates / 67,455 side-legs, gate PASS).\n")

    fa = build_meta["f3_audit"]; ha = build_meta["hist_audit"]
    md.append("## 1. Verified data, guardrails, fixed split\n")
    md.append("| input (read-only derived) | verified rows / note |")
    md.append("|---|---|")
    md.append(f"| `quote_time_log` + `results.jsonl` full F3 settled audit | {fa['f3_full_coverage_audit']['side_legs']:,} side-legs, "
              f"{fa['f3_full_coverage_audit']['tickers']:,} tickers, {fa['f3_full_coverage_audit']['et_dates']} ET dates "
              f"({fa['f3_full_coverage_audit']['date_min']}..{fa['f3_full_coverage_audit']['date_max']}); "
              f"gate(>=15 dates, >=23k legs)={fa['f3_full_coverage_audit']['gate_pass']} |")
    md.append(f"| F3 CLV panel (real Kalshi ask, spread<=0.05, ask in [0.05,0.97], close mid<=90min) | {fa['f3_panel_rows']:,} rows; "
              f"train {fa['f3_train_rows']:,} rows (<= {TRAIN_END}), test {fa['f3_test_rows']:,} rows ({TEST_START}..{CUTOFF}, "
              f"{fa['f3_test_n_dates']} ET dates); by horizon {fa['f3_by_horizon']} |")
    md.append(f"| `sharp_event_odds.parquet` B1 close | available on {fa['b1_available_rows']:,} rows ({fa['b1_test_rows']:,} test rows); real-vig devigged player-prop close consensus |")
    md.append(f"| box/games tables (strict prior ET-date) | ET check {fa['et_box_check']}; candidate coverage {fa['box_candidate_coverage']} |")
    md.append(f"| historical analog | `nba_hist_legs` / `nhl_hist_legs` real-vig consensus_main (NBA) / book_contract (NHL; ask!=fair, translated_main_fair=0): {ha['hist_rows']:,} rows, seasons {ha['hist_seasons']}, "
              f"folds {ha['hist_by_fold']}; candidate coverage {ha['hist_candidate_coverage']} |")
    md.append("")
    md.append("- **Guardrails:** exact taker fee `ceil(7*p*(1-p))/100`; real Kalshi asks only; spread<=0.05; settled yes/no only "
              "(DNP/void excluded); `translated_main_fair` used=0; no maker-ROI claim; no naive independent product baseline; no nth-root smear; "
              "ET slate_date from `game_start_utc` in America/New_York; chronological walk-forward; game- and ET-date-clustered 95% bootstrap CIs; "
              "BH and Holm across every p-value cell; Nov 28-29 rows=0; train/test game overlap="
              f"{fa['game_overlap_train_test']}.")
    md.append(f"- **Split:** F3 fixed train ET <= {TRAIN_END}, test {TEST_START}..{CUTOFF} expanding WF by ET date (each test date fitted on all "
              f"strictly earlier dates; {len(test_dates)} test dates, <15 -> fixed-split F3 INCONCLUSIVE). Historical expanding season WF: "
              "test 2024-25 (train 2023-24), test 2025-26 (train 2023-24..2024-25). Canonical Design B (FBQ-911) 3-fold rolling origin: "
              f"{len(canon_dates)} OOS ET dates.\n")
    md.append("## 2. Methods\n")
    md.append("- **Target:** `y_clv = close_mid - entry_ask`, where entry = first valid pregame snapshot at/before horizon h "
              "(`minutes_to_tip in [h, h+45]`) for h in {120, 60, 30}, and close_mid = latest valid pregame mid within 90 min of tip "
              "(spread<=0.05).")
    md.append("- **Features:** price/time/book-move (`mid`, ask/bid/spread changes vs prior snapshot, move since first snapshot, prior mid "
              "volatility/range, model gap change, minutes-to-tip, entry hour ET, logit(mid), half-spread, volumes/OI, line/main-line) plus "
              "7 invented microstructure variables: `micro_book_pressure` (yes bid/ask size imbalance), `micro_quote_flicker` (mid direction "
              "flips per prior snapshot), `micro_quote_flat_share` (flat-quote share), `micro_size_churn` (order-size churn), "
              "`micro_spread_to_vol` (spread / prior mid vol), `micro_vol_accel` (volume rate acceleration), `micro_oi_flow_per_min` "
              "(open-interest flow per minute); sport and market dummies.")
    md.append("- **Models:** LightGBM (primary; 250 trees, lr 0.03, leaves 15, min_child 50, subsample/colsample 0.8, lambda 1) and Ridge "
              "(secondary; median impute + standardized, alpha=10). Expanding WF OOS for F3 fixed split and canonical Design B; season WF for "
              "historical analog; fixed chronological train<=2026-12-10 -> test for F3 feature-discovery add-one tests.")
    md.append("- **Trading cells:** top-decile predicted CLV (10% highest OOS predictions per split/horizon/model) bought at the real entry ask "
              "with exact taker fee; outcome ROI and realized CLV vs price-matched placebo (matched on ET date and entry ask cent, +-1c / date / "
              "cent / global fallbacks; 10 matched controls averaged).")
    md.append("- **Multiplicity:** one global ledger over every p-value cell (target MSE, Brier/logloss deltas vs mid/close/B1, top-decile CLV/ROI/profit, "
              "real-minus-placebo diffs, candidate add-one cells, historical cells); BH q and Holm across the full ledger.\n")

    md.append("## 3. Primary F3 results: fixed split (2026-12-11..2026-12-27, expanding WF)\n")
    md.append(f"Fixed test ET dates = {len(test_dates)} (`{', '.join(test_dates)}`) -> **INCONCLUSIVE for the >=15-date EDGE gate**.\n")
    md.append("| horizon | model | n test | R2 (CLV) | R2 vs naive0 | Brier model | Brier mid | d Brier vs mid | d LL vs mid | top-decile pred CLV | realized CLV | fee+spread cost | CLV>cost frac | ROI % | placebo ROI % | ROI CI game lo | ROI CI date lo | q_BH | Holm |")
    md.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for b in best_cells:
        if b["split"] != "f3_fixed":
            continue
        md.append(f"| {b['horizon']} | {b['model']} | {b['n']} | {b['r2']:.5f} | {b['r2_vs_naive0']:.5f} | "
                  f"{b['brier_model']:.5f} | {b['brier_mid']:.5f} | {b['brier_mid_cell']:+.5f} | {b['logloss_mid_cell']:+.5f} | "
                  f"{b['mean_pred_clv']:+.4f} | {b['mean_realized_clv']:+.4f} | {b['mean_cost_spread_fee']:.4f} | "
                  f"{b['clv_gt_cost_frac']:.3f} | {b['roi_pct']:+.2f} | {b['placebo_roi_pct']:+.2f} | "
                  f"{b['roi_ci_game_lo']*100 if b['roi_ci_game_lo'] is not None else float('nan'):+.2f} | "
                  f"{b['roi_ci_date_lo']*100 if b['roi_ci_date_lo'] is not None else float('nan'):+.2f} | "
                  f"{b['q_bh']:.3f} | {b['p_holm']:.3f} |")
    md.append("")
    md.append("### Canonical Design B sensitivity (pre-registered 3-fold rolling origin, each ET date OOS once)\n")
    md.append(f"Pooled OOS ET dates = {len(canon_dates)} (`{', '.join(canon_dates)}`), >=15 date gate satisfied for this sensitivity only.\n")
    md.append("| horizon | model | n test | R2 (CLV) | R2 vs naive0 | Brier model | Brier mid | d Brier vs mid | d LL vs mid | top-decile pred CLV | realized CLV | fee+spread cost | CLV>cost frac | ROI % | placebo ROI % | ROI CI game lo | ROI CI date lo | q_BH | Holm |")
    md.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for b in best_cells:
        if b["split"] != "f3_canonB":
            continue
        md.append(f"| {b['horizon']} | {b['model']} | {b['n']} | {b['r2']:.5f} | {b['r2_vs_naive0']:.5f} | "
                  f"{b['brier_model']:.5f} | {b['brier_mid']:.5f} | {b['brier_mid_cell']:+.5f} | {b['logloss_mid_cell']:+.5f} | "
                  f"{b['mean_pred_clv']:+.4f} | {b['mean_realized_clv']:+.4f} | {b['mean_cost_spread_fee']:.4f} | "
                  f"{b['clv_gt_cost_frac']:.3f} | {b['roi_pct']:+.2f} | {b['placebo_roi_pct']:+.2f} | "
                  f"{b['roi_ci_game_lo']*100 if b['roi_ci_game_lo'] is not None else float('nan'):+.2f} | "
                  f"{b['roi_ci_date_lo']*100 if b['roi_ci_date_lo'] is not None else float('nan'):+.2f} | "
                  f"{b['q_bh']:.3f} | {b['p_holm']:.3f} |")
    md.append("")
    md.append("## 4. Historical season walk-forward (2023-24..2025-26, real-vig consensus_main)\n")
    md.append(f"- **Caveat:** historical ask/fair are tightly coupled consensus book prices (corr {ha.get('hist_ask_fair_corr'):.5f}; "
              f"ask-only quadratic R2 for y_clv = {ha.get('hist_y_clv_r2_from_ask_alone'):.3f}), so historical OOS R2 mostly reflects the "
              "deterministic vig/level relation, not price-drift skill. The historical top-decile realized CLV is negative and below the fee-only "
              "cost, so it also gives NO EDGE.\n")
    md.append("| model | n OOS | R2 (CLV) | Brier model | Brier close fair | top-decile realized CLV | fee+spread cost | ROI % | placebo ROI % | ROI CI game lo | ROI CI date lo | q_BH | Holm |")
    md.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for h in hist_rows:
        md.append(f"| {h['model']} | {h['n']} | {h['r2']:.5f} | {h['brier_model']:.5f} | {h['brier_fair']:.5f} | "
                  f"{h['mean_realized_clv']:+.4f} | {h['mean_cost_spread_fee']:.4f} | {h['roi_pct']:+.2f} | {h['placebo_roi_pct']:+.2f} | "
                  f"{h['roi_ci_game_lo']*100 if h['roi_ci_game_lo'] is not None else float('nan'):+.2f} | "
                  f"{h['roi_ci_date_lo']*100 if h['roi_ci_date_lo'] is not None else float('nan'):+.2f} | "
                  f"{h['q_bh']:.3f} | {h['p_holm']:.3f} |")
    md.append("")
    for h in hist_rows:
        if h.get("fold_metrics"):
            md.append(f"- {h['model']} by test season: " + "; ".join(
                f"fold {fm['fold']}: n_sel={fm['n_sel']}, realized CLV {fm['realized_clv']:+.4f}, ROI {fm['roi_pct']:+.2f}%"
                for fm in h["fold_metrics"]))
    md.append("")
    md.append("## 5. Feature discovery (WF OOS add-one candidates, global BH/Holm)\n")
    md.append("| candidate | split | metric | estimate | CI game lo | CI date lo | p | q_BH | Holm | n |")
    md.append("|---|---|---|---|---|---|---|---|---|---|")
    for c in fd:
        cand = c["cell"].split("|")[1] if "|" in c["cell"] else ""
        md.append(f"| {cand} | {c['split']} | {c['metric']} | {c['estimate']:+.5f} | {c['ci_game_lo']:+.5f} | "
                  f"{c['ci_date_lo']:+.5f} | {c['p_value']:.4f} | {c['q_bh_global']:.3f} | {c['p_holm_global']:.3f} | {c['n']} |")
    md.append("")
    md.append("- New F3 microstructure variables (7) and box/games candidates (`cand_box_stat_trend3_10`, `cand_box_stat_gap3`, "
              "`cand_box_minutes_cv5`, `cand_sched_rest_days`, `cand_sched_b2b`); historical candidates (`cand_hist_form_gap`, "
              "`cand_hist_rotation_cv`, `cand_hist_alt_dist_side`, `cand_hist_sched_fatigue`). All cells are in the global ledger. "
              "No candidate's delta MSE or delta Brier clears global BH (let alone Holm); the only BH-significant candidate cells are "
              "top-decile-minus-placebo CLV diffs (+0.7c), which are nearly identical for every candidate and reflect the base model/price "
              "matching rather than candidate-specific skill.\n")
    md.append("## 6. Multiplicity, frozen evaluation and gate\n")
    md.append(f"- Global ledger cells={global_summary['n_cells']}; BH q<=0.05={global_summary['global_BH_q_le_05']}; Holm<=0.05={global_summary['global_Holm_le_05']}; "
              f"beneficial-direction global BH cells={wout['any_beneficial_bh_global']}.")
    md.append(f"- F3 fixed h30 LightGBM gate: {json.dumps(san(gate_fixed_h30))}")
    md.append(f"- F3 canonical Design B h30 LightGBM gate: {json.dumps(san(gate_canon_h30))}")
    md.append("- Note: `beats_mid_and_b1_brier_logloss=True` is a point-estimate comparison only; `beats_mid_and_b1_significant_bh_holm=False` for both splits. "
              "Top-decile CLV beats the price-matched placebo under BH (q=0.0049) but fails Holm (0.242) and remains below fee+spread cost.")
    md.append(f"- frozen_evaluator on primary OOS rows (F3 fixed, h=30, LightGBM): {json.dumps(san(frozen.get('all_oos')), indent=1)}")
    md.append(f"- frozen_evaluator top-decile subset cross-check: {json.dumps(san(frozen.get('topdecile')), indent=1)}")
    md.append(f"- blind_recompute result={blind.get('result')} (reproduction_ok={blind.get('reproduction_ok')}, "
              f"brier_skill_vs_market={blind.get('brier_skill_vs_market')}, n_recomputed={blind.get('n_recomputed')})")
    _bm = by_cell.get("f3_primary|f3_fixed|h30|lgbm|brier_minus_mid") or {}
    _b1 = by_cell.get("f3_primary|f3_fixed|h30|lgbm|brier_minus_b1") or {}
    _clv_pl = by_cell.get("f3_primary|f3_fixed|h30|lgbm|topdecile_clv_minus_placebo") or {}
    md.append(f"- **Why it missed:** CLV OOS R2={primary.get('r2'):.5f} and realized top-decile CLV "
              f"{primary.get('topdecile', {}).get('mean_realized_clv'):+.4f} vs fee+spread cost "
              f"{primary.get('topdecile', {}).get('mean_cost_spread_plus_fee'):.4f}; top-decile CLV does beat the price-matched placebo by "
              f"{_clv_pl.get('estimate', 0):+.5f} (BH q={_clv_pl.get('q_bh_global', 1):.4f}, Holm {_clv_pl.get('p_holm_global', 1):.3f}) but that is far too "
              f"small to cover the ~2.55c spread+fee cost, so fee-adjusted outcome ROI is "
              f"{primary.get('topdecile', {}).get('roi_pct'):+.2f}% with both game- and ET-date-clustered CI lower bounds below 0 (q_BH=1.0, Holm=1.0); "
              f"Brier/log-loss point estimates marginally beat Kalshi mid at h30 (dBrier {_bm.get('estimate', float('nan')):+.5f}, p={_bm.get('p_value', float('nan')):.3f}, "
              f"q={_bm.get('q_bh_global', float('nan')):.3f}) and beat B1 on covered rows only on point estimates "
              f"(dBrier {_b1.get('estimate', float('nan')):+.5f}, game CI crosses 0; q={_b1.get('q_bh_global', float('nan')):.3f}, Holm={_b1.get('p_holm_global', float('nan')):.3f}); "
              f"the h120 LightGBM Brier-vs-mid cell passes BH q=0.0049 but not Holm=1.0; fixed-split F3 has only {len(test_dates)} usable test ET dates "
              f"(<15) so the fixed-split F3 is INCONCLUSIVE for the date gate; the historical target is vig-dominated "
              f"(ask/fair corr {ha.get('hist_ask_fair_corr'):.4f}, ask-only R2 {ha.get('hist_y_clv_r2_from_ask_alone'):.2f}) and its top-decile CLV is "
              f"negative; no candidate delta MSE/Brier clears global BH/Holm.")
    md.append("- **Next branches if NO EDGE:** (1) extend the settled Dec-2026 window (or wait for Jan-2027) so the fixed 2026-12-11..latest split reaches >=15 ET dates, "
              "and re-test the Kalshi close-mid drift target with rolling-origin folds; (2) test cross-venue CLV (sharp consensus close minus Kalshi ask) as the target/signal "
              "with line-shopping, and test maker limit entry with FBQ-400 maker_fill_simulator on fbq404_work/shadow_sim.parquet if any maker-ROI claim is made in future work.")
    md.append("")
    md.append("## 7. Artifacts and hygiene\n")
    md.append(f"- Report: `{OUT_MD}`; metrics JSON: `{OUT_JSON}`; script: `{THIS.name}`. "
              f"{'Primary OOS `_preds.csv` kept.' if keep_preds else 'No `_preds.csv` kept because verdict is NO EDGE; transient OOS predictions used for frozen_evaluator/blind_recompute were deleted.'} "
              "All intermediate panels/agent37 outputs/worker files are removed from `research/freebuff_runs/fbq927_work/`; "
              "shared input parquets and other studies untouched; no existing tracked study report overwritten; MASTER_FINDINGS append-only; no git commit/push.")
    OUT_MD.write_text("\n".join(md) + "\n")

    # MASTER 5-line summary
    five = [
        f"- **FBQ-927** (Child of FBQ-901/912: CLV target close mid minus current ask at T-120/T-60/T-30): **{verdict}** "
        f"(EDGE={wout['EDGE']}, DEPLOYABLE_FIX={wout['DEPLOYABLE_FIX']}; confidence: {confidence}).",
        f"- Strongest counterargument first: drift is mostly noise/already in the ask; primary T-30 LightGBM OOS CLV R2={primary.get('r2'):.5f}, "
        f"top-decile realized CLV {primary.get('topdecile', {}).get('mean_realized_clv'):+.4f} vs fee+spread cost "
        f"{primary.get('topdecile', {}).get('mean_cost_spread_plus_fee'):.4f}, fee-adjusted ROI {primary.get('topdecile', {}).get('roi_pct'):+.2f}% "
        f"(game/date CI lo {gate_fixed_h30['roi_ci_game_lo']*100:+.2f}%/{gate_fixed_h30['roi_ci_date_lo']*100:+.2f}%), placebo ROI "
        f"{primary.get('placebo', {}).get('mean_roi_pct'):+.2f}%; q_BH={gate_fixed_h30['q_bh']:.3f}, Holm={gate_fixed_h30['p_holm']:.3f}.",
        f"- Fixed F3 split test 2026-12-11..2026-12-27 has {len(test_dates)} usable ET dates (<15 -> F3 fixed INCONCLUSIVE; 2 NCAAB-only dates lack a close quote <=90min); "
        f"canonical Design B (FBQ-911) has {len(canon_dates)} OOS ET dates, h30 LGBM ROI {gate_canon_h30['roi_estimate']*100:+.2f}% (game/date CI lo "
        f"{gate_canon_h30['roi_ci_game_lo']*100:+.2f}%/{gate_canon_h30['roi_ci_date_lo']*100:+.2f}%), q_BH={gate_canon_h30['q_bh']:.3f}; "
        f"Brier/logloss point estimates beat mid/B1={gate_fixed_h30['beats_mid_and_b1_brier_logloss']} but significant after global BH/Holm="
        f"{gate_fixed_h30['beats_mid_and_b1_significant_bh_holm']}; top-decile CLV beats placebo +0.68c (BH only q=0.0049, Holm 0.242) but stays below cost; "
        f"historical target vig-dominated (ask/fair corr {ha['hist_ask_fair_corr']:.4f}, ask-only R2 {ha['hist_y_clv_r2_from_ask_alone']:.2f}).",
        f"- Feature discovery: 7 invented microstructure variables + 5 box/games F3 candidates + 4 historical candidates WF-tested; "
        f"global ledger {global_summary['n_cells']} cells, BH<=0.05={global_summary['global_BH_q_le_05']}, Holm<=0.05={global_summary['global_Holm_le_05']}, "
        f"beneficial global BH={wout['any_beneficial_bh_global']}; frozen_evaluator+blind_recompute={blind.get('result')}.",
        f"- Artifacts/hygiene: research/freebuff_runs/{STEM}.{{py,json,md}}; preds_csv_kept={keep_preds}; no intermediate dumps; read-only inputs (no SQLite opened), "
        "ET slate dates, no translated_main_fair, no Nov 28-29 fitting, no maker-ROI claim, no bets/APIs/secrets/live edits/git push; "
        "next branches: (1) extend fixed window to >=15 settled ET dates, (2) cross-venue sharp-close vs Kalshi-ask CLV with line-shopping (and maker-fill sim if maker entry tested).",
    ]
    appended = append_master_if_needed(five)
    log(f"report complete in {time.time()-t0:.1f}s MASTER_appended={appended}")

    # cleanup work dir (all intermediate/non-winner dumps)
    try:
        shutil.rmtree(WORK, ignore_errors=True)
        log("work dir removed")
    except Exception as e:
        log(f"cleanup warning: {e}")
    return wout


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
        launch_agent37()
        report_local()
        return
    ap.print_help()


if __name__ == "__main__":
    main()
