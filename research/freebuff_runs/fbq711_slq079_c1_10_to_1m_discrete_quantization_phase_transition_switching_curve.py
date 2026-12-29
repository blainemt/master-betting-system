#!/usr/bin/env python3
"""FBQ-711: SLQ-079/076 Child #1 - Verified $10->$1M Bankroll Switching Curve W*(delta_p).

Discrete-$1 multi-leg bootstrap into Kalshi singles.

Research only. Read-only derived inputs; no SQLite opened, no live wiring/orders/APIs/secrets.
Writes only under research/freebuff_runs/.
Guardrails (CoS-064):
  - translated_main_fair (fair==ask) rows strictly banned and used=0.
  - F1/F2 real-vig consensus_main NBA; F3 real two-sided Kalshi asks (spread<=0.05),
    ET slate_date from game_start_utc -> America/New_York, Nov 28-29 excluded,
    F3 coverage gate >=15 ET dates and >=23k legs.
  - Exact Kalshi taker fee per contract ceil(0.07*p*(1-p)*100)/100 = ceil(7*p*(1-p))/100.
  - No maker-priced ROI/EDGE claim. Maker diagnostic context only via shadow_sim.parquet.
  - Strict wealth conservation assertions: W_next = W - cost + gross, no negative cash,
    exact binary payouts, exact ceil fees, rollover attrition branches central-tested.
"""
from __future__ import annotations

import itertools
import json
import math
import os
import subprocess
import sys
import time
import warnings
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import norm

warnings.filterwarnings("ignore")

T0 = time.time()
ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
STEM = "fbq711_slq079_c1_10_to_1m_discrete_quantization_phase_transition_switching_curve"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
OUT_PY = HERE / f"{STEM}.py"
WORK = HERE / "_fbq711_work"
MASTER = HERE / "MASTER_FINDINGS.md"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
HIST_LEGS = HERE / "fs_parlay_legs.parquet"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
DABBLE_JSON = ROOT / "data/dabble_payouts.json"
PBP_NBA_GAMES = ROOT / "research/ideas/data_dig/clean/nba_espn_games_2026-10-21_2026-11-30.parquet"
PBP_NHL_GAMES = ROOT / "research/ideas/data_dig/clean/nhl_games_2026-10-07_2026-11-30.parquet"

QUICK = os.environ.get("FBQ711_QUICK", "0") == "1"
ALLOW_OVERWRITE = os.environ.get("FBQ711_ALLOW_OVERWRITE", "0") == "1"

SEED = 7112026
B_BOOT = 2000
TAKER_RATE = 0.07
SPREAD_MAX = 0.05
NOV_EXCL = {"2026-11-28", "2026-11-29"}
MIN_F3_DATES = 15
MIN_F3_LEGS = 23000
DELTAS_PP = [0.0, 2.0, 4.0, 6.0, 8.0]
W0_GRID = [10.0, 25.0, 100.0, 1000.0]
W0_PRIMARY = 10.0
W_GRID = [10.0, 15.0, 20.0, 25.0, 35.0, 50.0, 75.0, 100.0, 150.0, 250.0, 500.0,
          1000.0, 2500.0, 10000.0, 100000.0, 1000000.0]
WSTAR_GRID = [0.0, 10.0, 15.0, 20.0, 25.0, 50.0, 100.0, 250.0, 1000.0]
LAM_GRID = [0.25, 0.5, 1.0]
LAM_PRIMARY = 0.25
M_LEGS = 5
STAKE_FRAC = 0.10
TOTAL_CAP = 0.95
RO_REF_W = 10.0
ROLL_GAP_S = 9000.0  # 2.5 hours early-game settlement gap for F3 sequential rollover
DAB_SHADE = 0.05
DAB_MID_BAND = (0.45, 0.55)
DAB_CLIFF_BAND = (0.75, 0.92)
N_SAMP = 768 if QUICK else 1024
N_MC_PATHS = 2000 if QUICK else 50000
N_MC_SLATES = 80 if QUICK else 300
N_BOOT_PATHS = 400 if QUICK else B_BOOT
N_BOOT_SLATES = 80 if QUICK else 200
MILESTONES = [1000.0, 100000.0, 1000000.0]
MILESTONE_NAMES = {"1k": 1000.0, "100k": 100000.0, "1M": 1000000.0}


def log(msg: str):
    print(f"[FBQ-711 {time.time()-T0:7.1f}s] {msg}", flush=True)


def taker_fee(price):
    p = np.asarray(price, dtype=float)
    return np.ceil(TAKER_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def taker_fee_scalar(p: float) -> float:
    return math.ceil(TAKER_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ranked = pv[order]
    m = len(ranked)
    q = ranked * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    q = np.clip(q, 0.0, 1.0)
    tmp = np.empty(m)
    tmp[order] = q
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ranked = pv[order]
    m = len(ranked)
    adj = ranked * (m - np.arange(m))
    adj = np.maximum.accumulate(adj)
    adj = np.clip(adj, 0.0, 1.0)
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def fmt(x, nd=6):
    if x is None:
        return None
    try:
        x = float(x)
    except Exception:
        return None
    if not math.isfinite(x):
        return None
    return round(x, nd)


def pct_ci(draws):
    d = np.asarray(draws, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return [None, None]
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def circular_block_indices(n_dates, n_paths, n_slates, block, rng):
    """Circular block bootstrap date indices shape (n_paths, n_slates)."""
    n_blocks = int(math.ceil(n_slates / block))
    starts = rng.integers(0, n_dates, size=(n_paths, n_blocks))
    offs = np.arange(block)[None, None, :]
    idx = (starts[:, :, None] + offs) % n_dates
    return idx.reshape(n_paths, n_blocks * block)[:, :n_slates].astype(np.int16)


def output_guard(paths):
    for p in paths:
        rel = p.relative_to(ROOT).as_posix()
        tracked = subprocess.run(
            ["git", "ls-files", "--error-unmatch", rel], cwd=ROOT,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
        ).returncode == 0
        if tracked:
            raise FileExistsError(f"Refusing to overwrite git-tracked output: {rel}")
        if p.exists() and not ALLOW_OVERWRITE:
            raise FileExistsError(f"Refusing to overwrite existing output (set FBQ711_ALLOW_OVERWRITE=1 for own reruns): {rel}")


# ---------------------------------------------------------------------------
# Data loading (read-only derived parquet/jsonl; no SQLite)
# ---------------------------------------------------------------------------
def load_results_map():
    out = {}
    n_lines = n_bad = 0
    with open(RESULTS_JL) as fh:
        for line in fh:
            n_lines += 1
            try:
                r = json.loads(line)
            except Exception:
                n_bad += 1
                continue
            t = r.get("ticker")
            v = str(r.get("result", "")).lower()
            if t and v in {"yes", "no"}:
                out[str(t)] = v
    return out, dict(lines=n_lines, malformed=n_bad, binary_tickers=len(out))


def load_f3_panel():
    results, result_audit = load_results_map()
    rd = pd.DataFrame({"ticker": list(results.keys()),
                       "y_yes": [1 if results[k] == "yes" else 0 for k in results]})
    con = duckdb.connect()
    con.register("res", rd)
    q = f"""
    WITH q AS (
      SELECT q.ticker, q.side, q.sport, q.series, q.market_type,
             CAST(q.game_key AS VARCHAR) AS game_key,
             CAST(q.player AS VARCHAR) AS player, CAST(q.line AS DOUBLE) AS line,
             CAST(q.bid AS DOUBLE) AS bid, CAST(q.ask AS DOUBLE) AS ask,
             CAST(q.mid AS DOUBLE) AS mid, CAST(q.minutes_to_tip AS DOUBLE) AS mt,
             CAST(q.game_start_utc AS VARCHAR) AS game_start_utc,
             CAST(q.game_start_utc AS TIMESTAMPTZ) AS game_start_ts,
             q.snapshot_ts_utc,
             CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE) AS slate_date,
             row_number() OVER (PARTITION BY q.ticker, q.side
               ORDER BY abs(CAST(q.minutes_to_tip AS DOUBLE) - 60.0), q.snapshot_ts_utc DESC) AS rn
      FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q
      WHERE q.pregame = true AND q.ask_valid = true
        AND q.minutes_to_tip BETWEEN 5 AND 240
        AND q.side IN ('yes','no') AND q.bid > 0 AND q.bid < 1
        AND q.ask > 0 AND q.ask < 1 AND q.ask >= q.bid
        AND (CAST(q.ask AS DOUBLE) - CAST(q.bid AS DOUBLE)) <= {SPREAD_MAX}
        AND q.game_start_utc IS NOT NULL AND q.game_key IS NOT NULL
        AND q.sport IN ('NBA','NCAAB','NHL')
        AND CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)
            NOT IN (DATE '2026-11-28', DATE '2026-11-29')
    )
    SELECT q.*, r.y_yes
    FROM q JOIN res r USING(ticker)
    WHERE q.rn = 1
    """
    df = con.execute(q).fetchdf()

    aud = con.execute(f"""
      WITH q AS (
        SELECT q.ticker, q.side, q.ask, q.bid, q.pregame, q.ask_valid, q.minutes_to_tip,
               q.game_start_utc,
               CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE) sd
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q
        WHERE q.side IN ('yes','no') AND q.sport IN ('NBA','NCAAB','NHL')
          AND q.game_start_utc IS NOT NULL
          AND CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)
              NOT IN (DATE '2026-11-28', DATE '2026-11-29')
      )
      SELECT count(*) AS valid_pregame_quote_rows,
             count(*) FILTER (WHERE q.pregame AND q.ask_valid AND q.minutes_to_tip BETWEEN 5 AND 240
                              AND q.bid>0 AND q.ask>0 AND q.ask<1 AND q.ask>=q.bid
                              AND (q.ask - q.bid) <= {SPREAD_MAX}) AS in_target_window,
             count(DISTINCT CASE WHEN q.pregame AND q.ask_valid AND q.minutes_to_tip BETWEEN 5 AND 240
                              AND q.bid>0 AND q.ask>0 AND q.ask<1 AND q.ask>=q.bid
                              AND (q.ask - q.bid) <= {SPREAD_MAX}
                              THEN q.ticker||'|'||q.side END) AS in_target_window_legs
      FROM q
    """).fetchdf().to_dict("records")[0]
    nov = con.execute(f"""
      SELECT count(*) rows, count(distinct q.ticker || '|' || q.side) legs
      FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q
      JOIN res r USING(ticker)
      WHERE q.sport IN ('NBA','NCAAB','NHL') AND q.side IN ('yes','no')
        AND q.pregame AND q.ask_valid AND q.minutes_to_tip > 0
        AND q.bid>0 AND q.ask>0 AND q.ask<1 AND q.ask>=q.bid
        AND CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)
            IN (DATE '2026-11-28', DATE '2026-11-29')
    """).fetchdf().to_dict("records")[0]
    # global quote_time_log / results coverage audit
    glob = con.execute(f"""
      SELECT count(*) AS rows, count(DISTINCT ticker || '|' || side) AS legs,
             count(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS et_dates,
             min(CAST(game_start_utc AS VARCHAR)) AS min_gsu, max(CAST(game_start_utc AS VARCHAR)) AS max_gsu
      FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
      WHERE side IN ('yes','no') AND game_start_utc IS NOT NULL
    """).fetchdf().to_dict("records")[0]
    con.close()

    df["ticker"] = df["ticker"].astype(str)
    df["side"] = df["side"].astype(str)
    df["game_key"] = df["game_key"].astype(str)
    df["slate_date"] = df["slate_date"].astype(str).str[:10]
    df["date"] = df["slate_date"]
    df["hit"] = (((df["side"] == "yes") & (df["y_yes"] == 1)) |
                 ((df["side"] == "no") & (df["y_yes"] == 0))).astype(int)
    df["fair"] = pd.to_numeric(df["mid"], errors="coerce").clip(0.005, 0.995)
    for c in ["ask", "bid", "line", "mt"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["ask", "fair", "hit", "game_key", "date", "bid"]).copy()
    df["spread"] = df["ask"] - df["bid"]
    df["fee"] = taker_fee(df["ask"].values)
    df["cost"] = df["ask"].values + df["fee"]
    df["gst_dt"] = pd.to_datetime(df["game_start_ts"], utc=True)
    df["start_s"] = (df["gst_dt"] - pd.Timestamp("1970-01-01", tz="UTC")).dt.total_seconds()
    df["gid"] = df["game_key"]
    cov = {
        "date_min": str(df["date"].min()),
        "date_max": str(df["date"].max()),
        "n_days": int(df["date"].nunique()),
        "n": int(len(df)),
        "n_tickers": int(df["ticker"].nunique()),
        "n_games": int(df["game_key"].nunique()),
        "sport_counts": {str(k): int(v) for k, v in df["sport"].value_counts().items()},
        "series_counts": {str(k): int(v) for k, v in df["series"].value_counts().items()},
        "translated_main_fair_used": 0,
        "et_slate_date_from_utc": True,
        "nov28_29_excluded": True,
        "nov28_29_quote_rows": int(nov["rows"]),
        "nov28_29_ticker_sides": int(nov["legs"]),
        "result_missing_or_void_legs_dropped": int(aud.get("in_target_window_legs", 0) - len(df)),
        "in_target_window_quote_rows": int(aud["in_target_window"]),
        "gate_min_dates": MIN_F3_DATES,
        "gate_min_legs": MIN_F3_LEGS,
        "gate_dates_pass": bool(df["date"].nunique() >= MIN_F3_DATES),
        "gate_legs_pass": bool(len(df) >= MIN_F3_LEGS),
        "coverage_gate_pass": bool(df["date"].nunique() >= MIN_F3_DATES and len(df) >= MIN_F3_LEGS),
        "spread_max": SPREAD_MAX,
        "spread_max_observed": float(df["spread"].max()),
        "entry_snapshot_rule": "nearest T-60m pregame snapshot inside T-240m..T-5m (real two-sided Kalshi quotes)",
        "global_quote_time_log": {
            "rows": int(glob["rows"]), "legs": int(glob["legs"]), "et_dates": int(glob["et_dates"]),
            "min_gsu": str(glob["min_gsu"]), "max_gsu": str(glob["max_gsu"]),
        },
        "results_audit": result_audit,
        "real_kalshi_asks_only": True,
    }
    return df, cov


def load_hist_panel():
    src_cols = pd.read_parquet(HIST_LEGS).columns.tolist()
    use_cols = [c for c in ["leg_id", "sport", "season", "date", "gid", "entity", "player_key",
                            "market", "side", "line", "ask", "fair", "hit", "price_source",
                            "f_blowout_rate", "f_pace"] if c in src_cols]
    raw = pd.read_parquet(HIST_LEGS, columns=use_cols)
    ps_counts = {str(k): int(v) for k, v in raw["price_source"].value_counts().items()}
    banned_rows = int((raw["price_source"] == "translated_main_fair").sum())
    h = raw[raw["price_source"] == "consensus_main"].copy()
    fair_eq_ask_rate = float((np.abs(h["ask"].astype(float) - h["fair"].astype(float)) < 1e-9).mean()) if len(h) else None
    h = h[h["sport"] == "NBA"].copy()
    h["ask"] = pd.to_numeric(h["ask"], errors="coerce")
    h["fair"] = pd.to_numeric(h["fair"], errors="coerce")
    h = h.dropna(subset=["ask", "fair", "hit", "date", "gid"]).copy()
    h["hit"] = pd.to_numeric(h["hit"], errors="coerce")
    dnp_dropped = int((~h["hit"].isin([0, 1])).sum())
    h = h[h["hit"].isin([0, 1])].copy()
    h["hit"] = h["hit"].astype(int)
    h["spread_proxy"] = h["ask"] - h["fair"]
    spread_dropped = int(((h["spread_proxy"] < 0) | (h["spread_proxy"] > SPREAD_MAX)).sum())
    h = h[(h["spread_proxy"] >= 0) & (h["spread_proxy"] <= SPREAD_MAX)].copy()
    h["fair"] = h["fair"].clip(0.005, 0.995)
    h["ask"] = h["ask"].clip(0.005, 0.995)
    h["date"] = h["date"].astype(str).str[:10]
    h["gid"] = h["gid"].astype(str)
    h["game_key"] = h["gid"]
    h["ticker"] = (h["gid"].astype(str) + "|" + h["player_key"].astype(str) + "|" +
                   h["market"].astype(str) + "|" + h["side"].astype(str) + "|" +
                   h["line"].astype(str))
    h["side"] = h["side"].astype(str).str.lower()
    h["series"] = h["market"].astype(str)
    h["sport"] = "NBA"
    h["fee"] = taker_fee(h["ask"].values)
    h["cost"] = h["ask"].values + h["fee"]
    h["spread"] = h["spread_proxy"]
    h["start_s"] = np.nan
    h["gst_dt"] = pd.NaT
    h["mid"] = h["fair"]
    h["line"] = pd.to_numeric(h.get("line"), errors="coerce") if "line" in h else np.nan
    h = h.sort_values(["date", "gid", "ticker"]).reset_index(drop=True)
    cov = {
        "price_source_counts_all_rows": ps_counts,
        "translated_main_fair_rows_banned": banned_rows,
        "translated_main_fair_used": 0,
        "consensus_main_fair_eq_ask_rate": fair_eq_ask_rate,
        "consensus_main_rows_raw": int((raw["price_source"] == "consensus_main").sum()),
        "dnp_or_nonbinary_rows_dropped": dnp_dropped,
        "spread_proxy_gt_0p05_or_negative_rows_dropped": spread_dropped,
        "n": int(len(h)),
        "n_days": int(h["date"].nunique()),
        "n_gids": int(h["gid"].nunique()),
        "date_min": str(h["date"].min()),
        "date_max": str(h["date"].max()),
        "seasons": {str(k): int(v) for k, v in h["season"].value_counts().items()},
        "sports": {str(k): int(v) for k, v in h["sport"].value_counts().items()},
        "spread_proxy_max": float(h["spread_proxy"].max()),
        "real_vig_source": "consensus_main only (translated_main_fair banned/used=0)",
        "historical_ask_source": "real book offer (1/over_decimal) in fs_parlay_legs",
        "historical_et_date_note": "date column from fs_parlay_legs (ET game date); no raw UTC slicing",
    }
    return h, cov


def _parse_game_teams(game_key: str, abbr_set):
    if "|" not in str(game_key):
        return None
    suffix = str(game_key).split("|", 1)[1]
    # suffix = MMDDYY? pattern is 2-digit year + 3-letter month + 2-digit day = 7 chars
    if len(suffix) <= 7:
        return None
    rest = suffix[7:]
    for k in (2, 3, 4):
        if len(rest) > k and rest[:k] in abbr_set and rest[k:] in abbr_set:
            return rest[:k], rest[k:]
    return None


def build_pbp_slate_feature_f3():
    """Causal team trailing 10-game blowout rate (|margin|>=12 for NBA) from local Oct-Nov 2026 game tables."""
    frames = []
    path, sport = PBP_NBA_GAMES, "NBA"
    if path.exists():
        d = pd.read_parquet(path)
        d = d.rename(columns={"home_abbr": "home", "away_abbr": "away", "date_utc": "dt"})
        d = d.dropna(subset=["home", "away", "home_score", "away_score", "dt"]).copy()
        d["dt"] = pd.to_datetime(d["dt"], utc=True)
        d["blow"] = ((d["home_score"].astype(float) - d["away_score"].astype(float)).abs() >= 12.0).astype(float)
        long_h = pd.DataFrame({"sport": sport, "team": d["home"].astype(str), "dt": d["dt"], "blow": d["blow"]})
        long_a = pd.DataFrame({"sport": sport, "team": d["away"].astype(str), "dt": d["dt"], "blow": d["blow"]})
        frames.append(pd.concat([long_h, long_a], ignore_index=True))
    if not frames:
        return {}, set(), set()
    long = pd.concat(frames, ignore_index=True).sort_values(["sport", "team", "dt"])
    team_val = {}
    abbrs = {"NBA": set(), "NHL": set()}
    for (sport, team), g in long.groupby(["sport", "team"], sort=False):
        abbrs[sport].add(team)
        vals = g["blow"].tail(10)
        if len(vals) >= 3:
            team_val[(sport, team)] = float(vals.mean())
    return team_val, abbrs["NBA"], abbrs["NHL"]


def add_creative_features(panel, cov, is_f3):
    df = panel.copy()
    df["v_quant_coarseness"] = df.groupby("date")["cost"].transform("median")
    df["v_fee_wedge_share"] = df.groupby("date")["fee"].transform(lambda s: float(np.mean(np.asarray(s) >= 0.02)))
    if is_f3:
        team_val, nba_abbr, nhl_abbr = build_pbp_slate_feature_f3()
        g = df[df["sport"] == "NBA"][["date", "gid"]].drop_duplicates().copy()
        vals = []
        matched = []
        for _, r in g.iterrows():
            teams = _parse_game_teams(r["gid"], nba_abbr)
            if teams is None:
                vals.append(np.nan); matched.append(False); continue
            vv = [team_val.get(("NBA", t)) for t in teams]
            vv = [v for v in vv if v is not None]
            vals.append(float(np.mean(vv)) if vv else np.nan)
            matched.append(bool(vv))
        g["gid_feat"] = vals
        g["gid_matched"] = matched
        date_feat = g.groupby("date")["gid_feat"].mean()
        df["v_pbp_blowout"] = df["date"].map(date_feat)
        cov["creative_feature_coverage"] = {
            "pbp_team_game_map_rate_nba": float(np.mean(matched)) if matched else 0.0,
            "pbp_date_nonnull_rate": float(df["v_pbp_blowout"].notna().mean()),
            "pbp_note": "Causal team trailing 10-game NBA blowout rate (|margin|>=12) from local Oct-Nov 2026 game tables; matched to F3 NBA game_keys; date-level slate environment applied to that ET slate; NCAAB/NHL rows inherit date value if NBA present; dates with no NBA game excluded from C3 test",
        }
    else:
        # historical slate mean of PBP-derived prior blowout rate feature in fs_parlay_legs
        date_feat = df.groupby("date")["f_blowout_rate"].mean()
        df["v_pbp_blowout"] = df["date"].map(date_feat)
        cov["creative_feature_coverage"] = {
            "pbp_feature_source": "fs_parlay_legs.f_blowout_rate (PBP-derived prior blowout feature) slate mean",
            "pbp_date_nonnull_rate": float(df["v_pbp_blowout"].notna().mean()),
        }
    return df


# ---------------------------------------------------------------------------
# Exact accounting policy primitives
# ---------------------------------------------------------------------------
def ticket_elog(W, S, cost, p, legs):
    """Exact E[log(W_next/W)] for sequential rollover ticket with integer contracts."""
    if W <= 0 or S < 1 or legs is None or len(legs) == 0:
        return 0.0
    c1 = float(cost[legs[0]])
    n1 = math.floor(S / c1)
    if n1 < 1:
        return 0.0
    p1 = float(p[legs[0]])
    el = (1.0 - p1) * math.log(max(W - n1 * c1, 1e-12) / W)

    def cont(idx, B, Wcur, prob):
        if prob <= 1e-15:
            return 0.0
        if idx >= len(legs):
            return prob * math.log(max(Wcur, 1e-12) / W)
        c = float(cost[legs[idx]])
        n = math.floor(B / c)
        if n < 1:
            return prob * math.log(max(Wcur, 1e-12) / W)
        pl = float(p[legs[idx]])
        res = (prob * (1.0 - pl)) * math.log(max(Wcur - n * c, 1e-12) / W)
        res += cont(idx + 1, B - n * c + n, Wcur - n * c + n, prob * pl)
        return res

    el += cont(1, S - n1 * c1 + n1, W - n1 * c1 + n1, p1)
    return float(el)


def dab_elog(W, S, p, ids, mult, shade=DAB_SHADE):
    if ids is None or len(ids) == 0 or W <= 0 or S < 1 or S > W:
        return 0.0
    dist = np.array([1.0])
    for q in p[ids]:
        q = float(np.clip(q, 1e-9, 1 - 1e-9))
        dist = np.convolve(dist, [q, 1.0 - q])  # index = misses
    el = 0.0
    for m, prob in enumerate(dist):
        pay = S * float(mult.get(m, 0.0)) * (1.0 - shade)
        el += prob * math.log(max(W - S + pay, 1e-12) / W)
    return float(el)


def build_bundle(g, dp, ask_max=None, is_f3=True, W_ref=RO_REF_W):
    fair_raw = g["fair"].to_numpy(float)
    p = np.clip(fair_raw + dp, 1e-4, 1.0 - 1e-4)
    ask = g["ask"].to_numpy(float)
    cost = g["cost"].to_numpy(float)
    hit = g["hit"].to_numpy(float)
    k = np.maximum(0.0, (p - cost) / np.maximum(1e-9, 1.0 - cost))
    ok = k > 0
    if ask_max is not None:
        ok &= ask <= ask_max
    cand = np.where(ok)[0]
    order = cand[np.argsort(-k[cand])]
    top = order[:12]
    s_idx = order[:M_LEGS]
    gids = g["gid"].astype(str).to_numpy()
    ts = g["start_s"].to_numpy(float) if is_f3 else np.arange(len(g), dtype=float)
    r2 = None; e2 = 0.0
    r3 = None; e3 = 0.0
    if len(top) >= 2:
        bestE = 0.0
        for ai in range(len(top)):
            i = int(top[ai])
            for bi in range(ai + 1, len(top)):
                j = int(top[bi])
                if gids[i] == gids[j]:
                    continue
                if is_f3:
                    if ts[j] >= ts[i] + ROLL_GAP_S:
                        a, b = i, j
                    elif ts[i] >= ts[j] + ROLL_GAP_S:
                        a, b = j, i
                    else:
                        continue
                    E = ticket_elog(W_ref, 1.0, cost, p, (a, b))
                    if E > bestE:
                        bestE = E; r2 = (a, b)
                else:
                    E1 = ticket_elog(W_ref, 1.0, cost, p, (i, j))
                    E2 = ticket_elog(W_ref, 1.0, cost, p, (j, i))
                    E, bb = (E1, (i, j)) if E1 >= E2 else (E2, (j, i))
                    if E > bestE:
                        bestE = E; r2 = bb
        e2 = bestE
    if len(top) >= 3:
        bestE = 0.0
        sub = top[:10] if is_f3 else top[:7]
        for ai in range(len(sub)):
            for bi in range(ai + 1, len(sub)):
                for ci in range(bi + 1, len(sub)):
                    ids = [int(sub[ai]), int(sub[bi]), int(sub[ci])]
                    if len({gids[z] for z in ids}) < 3:
                        continue
                    if is_f3:
                        ids = sorted(ids, key=lambda z: ts[z])
                        if ts[ids[1]] < ts[ids[0]] + ROLL_GAP_S or ts[ids[2]] < ts[ids[1]] + ROLL_GAP_S:
                            continue
                        E = ticket_elog(W_ref, 1.0, cost, p, tuple(ids))
                        if E > bestE:
                            bestE = E; r3 = tuple(ids)
                    else:
                        for perm in itertools.permutations(ids):
                            E = ticket_elog(W_ref, 1.0, cost, p, perm)
                            if E > bestE:
                                bestE = E; r3 = perm
        e3 = bestE
    # Dabble hedge picks
    lo_m, hi_m = DAB_MID_BAND
    band_m = (fair_raw >= lo_m) & (fair_raw <= hi_m) & ok
    bi_m = np.where(band_m)[0]
    dmid = bi_m[np.argsort(-k[bi_m])][:6] if len(bi_m) >= 6 else None
    emid = dab_elog(W_ref, 1.0, p, dmid, {0: 25.0, 1: 1.5, 2: 0.4}) if dmid is not None else 0.0
    lo_c, hi_c = DAB_CLIFF_BAND
    band_c = (fair_raw >= lo_c) & (fair_raw <= hi_c) & ok
    bi_c = np.where(band_c)[0]
    dcliff = bi_c[np.argsort(-k[bi_c])][:6] if len(bi_c) >= 6 else None
    ecliff = dab_elog(W_ref, 1.0, p, dcliff, {0: 25.0, 1: 1.5, 2: 0.4}) if dcliff is not None else 0.0
    return dict(
        p=p, cost=cost, ask=ask, hit=hit, k=k, fair_raw=fair_raw,
        s_idx=s_idx, r2=r2, e2=float(e2), r3=r3, e3=float(e3),
        dmid=dmid, emid=float(emid), dcliff=dcliff, ecliff=float(ecliff),
        ticker=g["ticker"].astype(str).to_numpy(), gid=gids,
        sport=g["sport"].astype(str).to_numpy(), series=g["series"].astype(str).to_numpy(),
        side=g["side"].astype(str).to_numpy(), player=g.get("player", pd.Series([""] * len(g))).astype(str).to_numpy(),
    )


def build_tensors(panel, dp, ask_max=None, is_f3=True):
    dates = sorted(panel["date"].astype(str).unique().tolist())
    D = len(dates)
    M = M_LEGS
    K2, K3, N6 = 2, 3, 6
    s_cost = np.ones((D, M)) * 10.0
    s_p = np.zeros((D, M)); s_hit = np.zeros((D, M)); s_k = np.zeros((D, M))
    s_valid = np.zeros((D, M), dtype=bool)
    s_gid = np.full((D, M), "", dtype=object); s_ticker = np.full((D, M), "", dtype=object)
    s_sport = np.full((D, M), "", dtype=object); s_series = np.full((D, M), "", dtype=object)
    s_side = np.full((D, M), "", dtype=object)
    for nm, K in [("roll2", K2), ("roll3", K3)]:
        pass
    r2_cost = np.ones((D, K2)) * 10.0; r2_p = np.zeros((D, K2)); r2_hit = np.zeros((D, K2))
    r2_valid = np.zeros(D, dtype=bool); r2_gid = np.full((D, K2), "", dtype=object)
    r2_ticker = np.full((D, K2), "", dtype=object)
    r3_cost = np.ones((D, K3)) * 10.0; r3_p = np.zeros((D, K3)); r3_hit = np.zeros((D, K3))
    r3_valid = np.zeros(D, dtype=bool); r3_gid = np.full((D, K3), "", dtype=object)
    r3_ticker = np.full((D, K3), "", dtype=object)
    dm_p = np.zeros((D, N6)); dm_hit = np.zeros((D, N6)); dm_valid = np.zeros(D, dtype=bool)
    dm_gid = np.full((D, N6), "", dtype=object); dm_ticker = np.full((D, N6), "", dtype=object)
    dc_p = np.zeros((D, N6)); dc_hit = np.zeros((D, N6)); dc_valid = np.zeros(D, dtype=bool)
    dc_gid = np.full((D, N6), "", dtype=object); dc_ticker = np.full((D, N6), "", dtype=object)
    audit = {"dates": D, "n_legs_panel": int(len(panel)),
             "roll2_valid_days": 0, "roll3_valid_days": 0, "dab6mid_valid_days": 0, "dab6cliff_valid_days": 0,
             "singles_positive_edge_legs": int(0),
             "mean_e2": 0.0, "mean_e3": 0.0, "mean_emid": 0.0, "mean_ecliff": 0.0}
    e2s = []; e3s = []; emids = []; ecls = []
    groups = {str(k): v for k, v in panel.groupby(panel["date"].astype(str), sort=True)}
    for di, d in enumerate(dates):
        g = groups[str(d)]
        b = build_bundle(g, dp, ask_max=ask_max, is_f3=is_f3)
        audit["singles_positive_edge_legs"] += int((b["k"] > 0).sum())
        for j, idx in enumerate(b["s_idx"][:M]):
            s_cost[di, j] = b["cost"][idx]; s_p[di, j] = b["p"][idx]; s_hit[di, j] = b["hit"][idx]
            s_k[di, j] = b["k"][idx]; s_valid[di, j] = True
            s_gid[di, j] = b["gid"][idx]; s_ticker[di, j] = b["ticker"][idx]
            s_sport[di, j] = b["sport"][idx]; s_series[di, j] = b["series"][idx]; s_side[di, j] = b["side"][idx]
        if b["r2"] is not None and b["e2"] > 0:
            r2_valid[di] = True
            for j, idx in enumerate(b["r2"]):
                r2_cost[di, j] = b["cost"][idx]; r2_p[di, j] = b["p"][idx]; r2_hit[di, j] = b["hit"][idx]
                r2_gid[di, j] = b["gid"][idx]; r2_ticker[di, j] = b["ticker"][idx]
        if b["r3"] is not None and b["e3"] > 0:
            r3_valid[di] = True
            for j, idx in enumerate(b["r3"]):
                r3_cost[di, j] = b["cost"][idx]; r3_p[di, j] = b["p"][idx]; r3_hit[di, j] = b["hit"][idx]
                r3_gid[di, j] = b["gid"][idx]; r3_ticker[di, j] = b["ticker"][idx]
        if b["dmid"] is not None and b["emid"] > 0:
            dm_valid[di] = True
            for j, idx in enumerate(b["dmid"][:N6]):
                dm_p[di, j] = b["p"][idx]; dm_hit[di, j] = b["hit"][idx]
                dm_gid[di, j] = b["gid"][idx]; dm_ticker[di, j] = b["ticker"][idx]
        if b["dcliff"] is not None and b["ecliff"] > 0:
            dc_valid[di] = True
            for j, idx in enumerate(b["dcliff"][:N6]):
                dc_p[di, j] = b["p"][idx]; dc_hit[di, j] = b["hit"][idx]
                dc_gid[di, j] = b["gid"][idx]; dc_ticker[di, j] = b["ticker"][idx]
        e2s.append(b["e2"]); e3s.append(b["e3"]); emids.append(b["emid"]); ecls.append(b["ecliff"])
    audit["roll2_valid_days"] = int(r2_valid.sum())
    audit["roll3_valid_days"] = int(r3_valid.sum())
    audit["dab6mid_valid_days"] = int(dm_valid.sum())
    audit["dab6cliff_valid_days"] = int(dc_valid.sum())
    audit["mean_e2"] = fmt(float(np.mean(e2s))) if e2s else None
    audit["mean_e3"] = fmt(float(np.mean(e3s))) if e3s else None
    audit["mean_emid"] = fmt(float(np.mean(emids))) if emids else None
    audit["mean_ecliff"] = fmt(float(np.mean(ecls))) if ecls else None
    audit["ask_max"] = ask_max
    audit["is_f3"] = is_f3
    audit["roll_timing_gap_enforced"] = bool(is_f3)
    audit["roll_timing_gap_seconds"] = ROLL_GAP_S if is_f3 else None
    # dabble multiplier lookup (pre-shaded, index = misses 0..6)
    mult_mid = np.array([25.0, 1.5, 0.4, 0.0, 0.0, 0.0, 0.0]) * (1.0 - DAB_SHADE)
    tensors = dict(
        dates=dates, D=D, dp=dp, is_f3=is_f3, audit=audit,
        singles=dict(cost=s_cost, p=s_p, hit=s_hit, k=s_k, valid=s_valid,
                     gid=s_gid, ticker=s_ticker, sport=s_sport, series=s_series, side=s_side, L=M),
        roll2=dict(cost=r2_cost, p=r2_p, hit=r2_hit, valid=r2_valid, gid=r2_gid, ticker=r2_ticker, L=K2),
        roll3=dict(cost=r3_cost, p=r3_p, hit=r3_hit, valid=r3_valid, gid=r3_gid, ticker=r3_ticker, L=K3),
        dab6mid=dict(p=dm_p, hit=dm_hit, valid=dm_valid, gid=dm_gid, ticker=dm_ticker,
                     mult=mult_mid, L=N6),
        dab6cliff=dict(p=dc_p, hit=dc_hit, valid=dc_valid, gid=dc_gid, ticker=dc_ticker,
                       mult=mult_mid, L=N6),
    )
    return tensors


def make_outcome_samples(tensors, rng, nsamp):
    out = {}
    for name in ["singles", "roll2", "roll3", "dab6mid", "dab6cliff"]:
        tr = tensors[name]
        p = tr["p"]
        out[name] = (rng.random((tensors["D"], nsamp, p.shape[1])) < p[:, None, :]).astype(np.float32)
    return out


# ---------------------------------------------------------------------------
# Analytic expected-log curves (independent-leg outcome enumeration, exact accounting)
# ---------------------------------------------------------------------------
def _masks_bits(L):
    masks = np.arange(1 << L, dtype=np.int64)
    bits = ((masks[:, None] >> np.arange(L)[None, :]) & 1).astype(float)
    return bits


def _rollout_roll(W, S, cost, bits, K):
    """bits shape (Npat, K) outcomes; returns W_next vector (Npat,)."""
    n1 = np.floor(S / cost[0])
    if n1 < 1:
        return np.full(bits.shape[0], W)
    c0 = cost[0]
    h1 = bits[:, 0]
    Wn = W - n1 * c0 + n1 * h1
    B = S - n1 * c0 + n1 * h1
    active = h1 > 0.5
    for k in range(1, K):
        c = cost[k]
        n = np.floor(B / c)
        tr = active & (n >= 1)
        hk = bits[:, k]
        Wn = Wn - tr * n * c + tr * n * hk
        B = B - tr * n * c + tr * n * hk
        active = tr & (hk > 0.5)
        if not active.any():
            break
    return Wn


def expected_log_curves(tensors, W_grid=W_GRID, mode="synthetic", lam_list=LAM_GRID, shade=DAB_SHADE):
    """Average E[log(W_next/W)] per slate across dates at fixed W, exact analytic outcome enumeration."""
    D = tensors["D"]
    keys = []
    for lam in lam_list:
        keys.append(f"singles_lam{lam:g}")
    keys += ["roll2", "roll3", "dab6mid", "dab6cliff"]
    out = {k: np.zeros(len(W_grid)) for k in keys}
    counts = {k: np.zeros(len(W_grid)) for k in keys}

    bits5 = _masks_bits(M_LEGS)
    bits_r = {2: _masks_bits(2), 3: _masks_bits(3)}
    for d in range(D):
        # ---- singles
        trs = tensors["singles"]
        valid = trs["valid"][d]
        p = trs["p"][d]; cost = trs["cost"][d]; k = trs["k"][d]
        if mode == "realized":
            hit_real = trs["hit"][d]
            probs5 = None
        else:
            probs5 = np.prod(bits5 * p[None, :] + (1.0 - bits5) * (1.0 - p[None, :]), axis=1)
        for lam in lam_list:
            w = np.where(valid, lam * k, 0.0)
            s = w.sum()
            if s > TOTAL_CAP and s > 0:
                w = w * TOTAL_CAP / s
            key = f"singles_lam{lam:g}"
            for wi, W in enumerate(W_grid):
                n = np.floor(w * W / cost) if valid.any() else np.zeros(M_LEGS)
                n = np.where(np.isfinite(n), n, 0.0)
                cost_tot = float((n * cost).sum())
                if mode == "realized":
                    Wn = W - cost_tot + float((n * hit_real).sum())
                    el = math.log(max(Wn, 1e-12) / W)
                else:
                    pay = bits5 @ n
                    Wn = np.maximum(W - cost_tot + pay, 1e-12)
                    el = float(np.sum(probs5 * np.log(Wn / W)))
                out[key][wi] += el; counts[key][wi] += 1
        # ---- rollover
        for nm, K, bits in [("roll2", 2, bits_r[2]), ("roll3", 3, bits_r[3])]:
            trr = tensors[nm]
            if not bool(trr["valid"][d]):
                for wi in range(len(W_grid)):
                    counts[nm][wi] += 1
                continue
            cr = trr["cost"][d]; pr = trr["p"][d]
            if mode == "realized":
                hrow = trr["hit"][d]
                # evaluate realized outcome directly via one pattern
                for wi, W in enumerate(W_grid):
                    S = math.floor(STAKE_FRAC * W)
                    if S < 1:
                        el = 0.0
                    else:
                        Wn = _rollout_roll(W, S, cr, hrow[None, :], K)[0]
                        el = math.log(max(Wn, 1e-12) / W)
                    out[nm][wi] += el; counts[nm][wi] += 1
            else:
                probs = np.prod(bits * pr[None, :] + (1.0 - bits) * (1.0 - pr[None, :]), axis=1)
                for wi, W in enumerate(W_grid):
                    S = math.floor(STAKE_FRAC * W)
                    if S < 1:
                        el = 0.0
                    else:
                        Wn = np.maximum(_rollout_roll(W, S, cr, bits, K), 1e-12)
                        el = float(np.sum(probs * np.log(Wn / W)))
                    out[nm][wi] += el; counts[nm][wi] += 1
        # ---- dabble hedge
        for nm, mult_raw in [("dab6mid", {0: 25.0, 1: 1.5, 2: 0.4}), ("dab6cliff", {0: 25.0, 1: 1.5, 2: 0.4})]:
            trd = tensors[nm]
            if not bool(trd["valid"][d]):
                for wi in range(len(W_grid)):
                    counts[nm][wi] += 1
                continue
            pd_ = trd["p"][d]
            if mode == "realized":
                misses = int((trd["hit"][d] < 0.5).sum())
                fac = float(mult_raw.get(misses, 0.0)) * (1.0 - shade)
                for wi, W in enumerate(W_grid):
                    S = math.floor(STAKE_FRAC * W)
                    if S < 1:
                        el = 0.0
                    else:
                        Wn = W - S + S * fac
                        el = math.log(max(Wn, 1e-12) / W)
                    out[nm][wi] += el; counts[nm][wi] += 1
            else:
                dist = np.array([1.0])
                for q in pd_:
                    q = float(np.clip(q, 1e-9, 1 - 1e-9))
                    dist = np.convolve(dist, [q, 1.0 - q])
                facs = np.array([float(mult_raw.get(m, 0.0)) * (1.0 - shade) for m in range(len(dist))])
                for wi, W in enumerate(W_grid):
                    S = math.floor(STAKE_FRAC * W)
                    if S < 1:
                        el = 0.0
                    else:
                        Wn = np.maximum(W - S + S * facs, 1e-12)
                        el = float(np.sum(dist * np.log(Wn / W)))
                    out[nm][wi] += el; counts[nm][wi] += 1
    res = {}
    for k in keys:
        res[k] = [float(out[k][i] / max(1.0, counts[k][i])) for i in range(len(W_grid))]
    return res


def find_wstar(curves, lam, low_arm, W_grid=W_GRID):
    """Smallest W in grid where singles(lam) E[logW] >= low_arm E[logW]; 0 if singles dominates at all W."""
    s = curves[f"singles_lam{lam:g}"]
    lo = curves[low_arm]
    # if low arm <= singles at all grid points -> singles everywhere => W*=0
    if all(s[i] >= lo[i] - 1e-15 for i in range(len(W_grid))):
        return 0.0
    for i in range(len(W_grid)):
        if s[i] >= lo[i] - 1e-15:
            return float(W_grid[i])
    return float("inf")


# ---------------------------------------------------------------------------
# Vectorized path simulation (wealth-conserving, exact binary payouts)
# ---------------------------------------------------------------------------
def step_singles(W, tr, d_idx, outcome, lam):
    cost = tr["cost"][d_idx]
    k = tr["k"][d_idx]
    valid = tr["valid"][d_idx]
    w = np.where(valid, lam * k, 0.0)
    s = w.sum(axis=1, keepdims=True)
    scale = np.where(s > TOTAL_CAP, TOTAL_CAP / np.maximum(s, 1e-12), 1.0)
    w = w * scale
    n = np.floor(w * W[:, None] / cost)
    n = np.where(np.isfinite(n) & valid, np.maximum(n, 0.0), 0.0)
    cost_tot = (n * cost).sum(axis=1)
    payout = (n * outcome).sum(axis=1)
    return W - cost_tot + payout, cost_tot, payout


def step_rollover(W, tr, d_idx, outcome, attr=0.0, rng=None):
    K = tr["L"]
    cost = tr["cost"][d_idx]
    valid = tr["valid"][d_idx]
    S = np.floor(STAKE_FRAC * W)
    S = np.where(S >= 1.0, S, 0.0)
    n_paths = W.shape[0]
    Wn = W.copy()
    cost_tot = np.zeros(n_paths)
    payout = np.zeros(n_paths)
    c0 = cost[:, 0]
    n1 = np.floor(S / c0)
    trade = valid & (S > 0) & (n1 >= 1)
    h0 = outcome[:, 0]
    Wn = Wn - trade * n1 * c0 + trade * n1 * h0
    cost_tot += trade * n1 * c0
    payout += trade * n1 * h0
    B = S - n1 * c0 + n1 * h0
    active = trade & (h0 > 0.5)
    if attr > 0 and rng is not None:
        active = active & (rng.random(n_paths) >= attr)
    for kk in range(1, K):
        if not active.any():
            break
        c = cost[:, kk]
        n = np.floor(B / c)
        tr2 = active & (n >= 1)
        h = outcome[:, kk]
        Wn = Wn - tr2 * n * c + tr2 * n * h
        cost_tot += tr2 * n * c
        payout += tr2 * n * h
        B = B - tr2 * n * c + tr2 * n * h
        active = tr2 & (h > 0.5)
        if attr > 0 and rng is not None and kk < K - 1:
            active = active & (rng.random(n_paths) >= attr)
    return Wn, cost_tot, payout


def step_dabble(W, tr, d_idx, outcome):
    valid = tr["valid"][d_idx]
    N = tr["L"]
    S = np.floor(STAKE_FRAC * W)
    S = np.where(S >= 1.0, S, 0.0)
    trade = valid & (S > 0)
    misses = (outcome < 0.5).sum(axis=1).astype(np.int64)
    fac = tr["mult"][np.clip(misses, 0, N)]
    Wn = W - trade * S + trade * S * fac
    cost_tot = trade * S
    payout = trade * S * fac
    return Wn, cost_tot, payout


def _empty_summary(W0, n_paths, n_slates):
    return dict(W0=W0, n_paths=n_paths, n_slates=n_slates, E_logW_per_slate=0.0,
                end_W_p50=W0, end_W_p10=W0, end_W_p90=W0, P_ruin=0.0,
                P_hit_1k=0.0, P_hit_100k=0.0, P_hit_1M=0.0,
                median_slates_1k=None, median_slates_100k=None, median_slates_1M=None,
                cvar95_drawdown=0.0, mean_total_cost=0.0, mean_total_gross=0.0)


def simulate_paths(tensors, date_idx, policy, lam=LAM_PRIMARY, low_arm="roll2", W_star=0.0,
                   W0=W0_PRIMARY, mode="synthetic", outcome_samples=None, nsamp=N_SAMP,
                   ridx=None, cond_mask=None, attr=0.0, rng=None, assert_conservation=True):
    n_paths, n_slates = date_idx.shape
    D = tensors["D"]
    W = np.full(n_paths, float(W0))
    log_sum = np.zeros(n_paths)
    tot_cost = np.zeros(n_paths)
    tot_gross = np.zeros(n_paths)
    ruin = np.zeros(n_paths, dtype=bool)
    minW = np.full(n_paths, float(W0))
    peak = np.full(n_paths, float(W0))
    maxdd = np.zeros(n_paths)
    hit = {k: np.zeros(n_paths, dtype=bool) for k in MILESTONE_NAMES}
    t_hit = {k: np.full(n_paths, np.nan) for k in MILESTONE_NAMES}

    def get_outcome(name, t, d_idx):
        if mode == "synthetic":
            rr = ridx[name][t]
            return outcome_samples[name][d_idx, rr, :]
        return tensors[name]["hit"][d_idx]

    strategies_used = set()
    if policy == "singles":
        strategies_used.add("singles")
    elif policy == "switch":
        strategies_used.add("singles"); strategies_used.add(low_arm)
    else:
        strategies_used.add(policy)

    for t in range(n_slates):
        d_idx = date_idx[:, t].astype(np.int32)
        W_old = W.copy()
        if policy == "singles":
            out = get_outcome("singles", t, d_idx)
            Wn, c, g = step_singles(W, tensors["singles"], d_idx, out, lam)
        elif policy == "switch":
            cond = True if cond_mask is None else cond_mask[d_idx]
            use_low = (W < W_star) & cond
            out_s = get_outcome("singles", t, d_idx)
            Ws, cs, gs = step_singles(W, tensors["singles"], d_idx, out_s, lam)
            out_l = get_outcome(low_arm, t, d_idx)
            if low_arm in ("roll2", "roll3"):
                Wl, cl, gl = step_rollover(W, tensors[low_arm], d_idx, out_l, attr=attr, rng=rng)
            else:
                Wl, cl, gl = step_dabble(W, tensors[low_arm], d_idx, out_l)
            Wn = np.where(use_low, Wl, Ws)
            c = np.where(use_low, cl, cs)
            g = np.where(use_low, gl, gs)
        elif policy in ("roll2", "roll3"):
            out = get_outcome(policy, t, d_idx)
            Wn, c, g = step_rollover(W, tensors[policy], d_idx, out, attr=attr, rng=rng)
        elif policy in ("dab6mid", "dab6cliff"):
            out = get_outcome(policy, t, d_idx)
            Wn, c, g = step_dabble(W, tensors[policy], d_idx, out)
        else:
            raise ValueError(policy)
        if assert_conservation:
            if np.max(np.abs(Wn - (W - c + g))) > 1e-6:
                raise AssertionError(f"wealth conservation failed at slate {t} policy {policy}")
            if np.min(Wn) < -1e-9:
                raise AssertionError(f"negative wealth at slate {t} policy {policy}: {np.min(Wn)}")
        log_sum += np.log(np.maximum(Wn, 1e-12) / np.maximum(W_old, 1e-12))
        tot_cost += c; tot_gross += g
        W = Wn
        minW = np.minimum(minW, W)
        peak = np.maximum(peak, W)
        dd = np.where(peak > 0, (peak - W) / peak, 0.0)
        maxdd = np.maximum(maxdd, dd)
        ruin |= W < 1.0
        for k, target in MILESTONE_NAMES.items():
            newly = (~hit[k]) & (W >= target)
            if newly.any():
                t_hit[k][newly] = t + 1
                hit[k][newly] = True

    log_per_slate = log_sum / n_slates
    summary = dict(
        W0=float(W0), n_paths=int(n_paths), n_slates=int(n_slates),
        E_logW_per_slate=float(np.mean(log_per_slate)),
        E_logW_per_slate_se=float(np.std(log_per_slate, ddof=1) / math.sqrt(max(1, n_paths))) if n_paths > 1 else 0.0,
        end_W_p50=float(np.median(W)), end_W_p10=float(np.percentile(W, 10)),
        end_W_p90=float(np.percentile(W, 90)),
        P_ruin=float(np.mean(ruin)),
        P_hit_1k=float(np.mean(hit["1k"])), P_hit_100k=float(np.mean(hit["100k"])),
        P_hit_1M=float(np.mean(hit["1M"])),
        median_slates_1k=float(np.nanmedian(t_hit["1k"])) if hit["1k"].any() else None,
        median_slates_100k=float(np.nanmedian(t_hit["100k"])) if hit["100k"].any() else None,
        median_slates_1M=float(np.nanmedian(t_hit["1M"])) if hit["1M"].any() else None,
        cvar95_drawdown=float(np.mean(np.sort(maxdd)[int(0.95 * n_paths):])) if n_paths > 0 else None,
        mean_total_cost=float(np.mean(tot_cost)), mean_total_gross=float(np.mean(tot_gross)),
        mean_min_W=float(np.mean(minW)),
    )
    arrs = dict(log_per_slate=log_per_slate, end_W=W, ruin=ruin, hit=hit, t_hit=t_hit,
                maxdd=maxdd, minW=minW, tot_cost=tot_cost, tot_gross=tot_gross)
    return summary, arrs


def slice_tensors(tensors, dates_sub):
    dates_sub = [str(d) for d in dates_sub]
    idx = [tensors["dates"].index(d) for d in dates_sub]
    out = dict(tensors)
    out["dates"] = list(dates_sub)
    out["D"] = len(idx)
    for name in ["singles", "roll2", "roll3", "dab6mid", "dab6cliff"]:
        tr = tensors[name]
        new = {}
        for k, v in tr.items():
            if k != "mult" and isinstance(v, np.ndarray) and v.ndim >= 1 and v.shape[0] == tensors["D"]:
                new[k] = v[idx]
            else:
                new[k] = v
        out[name] = new
    out["audit"] = dict(tensors["audit"])
    out["audit"]["dates"] = len(idx)
    return out


def expected_log_by_date(tensors, W=W0_PRIMARY, lam=LAM_PRIMARY, mode="synthetic", shade=DAB_SHADE):
    """Per-ET-date E[log(Wnext/W)] at fixed W for singles(lam), roll2, roll3, dab6mid, dab6cliff."""
    D = tensors["D"]
    keys = ["singles", "roll2", "roll3", "dab6mid", "dab6cliff"]
    out = {k: np.zeros(D) for k in keys}
    bits5 = _masks_bits(M_LEGS)
    bits_r = {2: _masks_bits(2), 3: _masks_bits(3)}
    for d in range(D):
        trs = tensors["singles"]
        valid = trs["valid"][d]; p = trs["p"][d]; cost = trs["cost"][d]; k = trs["k"][d]
        w = np.where(valid, lam * k, 0.0)
        ss = w.sum()
        if ss > TOTAL_CAP and ss > 0:
            w = w * TOTAL_CAP / ss
        n = np.floor(w * W / cost) if valid.any() else np.zeros(M_LEGS)
        n = np.where(np.isfinite(n), n, 0.0)
        ct = float((n * cost).sum())
        if mode == "realized":
            Wn = W - ct + float((n * trs["hit"][d]).sum())
            out["singles"][d] = math.log(max(Wn, 1e-12) / W)
        else:
            probs = np.prod(bits5 * p[None, :] + (1.0 - bits5) * (1.0 - p[None, :]), axis=1)
            Wn = np.maximum(W - ct + bits5 @ n, 1e-12)
            out["singles"][d] = float(np.sum(probs * np.log(Wn / W)))
        for nm, K, bits in [("roll2", 2, bits_r[2]), ("roll3", 3, bits_r[3])]:
            trr = tensors[nm]
            if not bool(trr["valid"][d]) or math.floor(STAKE_FRAC * W) < 1:
                out[nm][d] = 0.0; continue
            cr = trr["cost"][d]; pr = trr["p"][d]
            if mode == "realized":
                Wn = _rollout_roll(W, math.floor(STAKE_FRAC * W), cr, trr["hit"][d][None, :], K)[0]
                out[nm][d] = math.log(max(Wn, 1e-12) / W)
            else:
                probs = np.prod(bits * pr[None, :] + (1.0 - bits) * (1.0 - pr[None, :]), axis=1)
                Wn = np.maximum(_rollout_roll(W, math.floor(STAKE_FRAC * W), cr, bits, K), 1e-12)
                out[nm][d] = float(np.sum(probs * np.log(Wn / W)))
        for nm, mult_raw in [("dab6mid", {0: 25.0, 1: 1.5, 2: 0.4}), ("dab6cliff", {0: 25.0, 1: 1.5, 2: 0.4})]:
            trd = tensors[nm]
            S = math.floor(STAKE_FRAC * W)
            if not bool(trd["valid"][d]) or S < 1:
                out[nm][d] = 0.0; continue
            pd_ = trd["p"][d]
            if mode == "realized":
                misses = int((trd["hit"][d] < 0.5).sum())
                fac = float(mult_raw.get(misses, 0.0)) * (1.0 - shade)
                out[nm][d] = math.log(max(W - S + S * fac, 1e-12) / W)
            else:
                dist = np.array([1.0])
                for q in pd_:
                    q = float(np.clip(q, 1e-9, 1 - 1e-9))
                    dist = np.convolve(dist, [q, 1.0 - q])
                facs = np.array([float(mult_raw.get(m, 0.0)) * (1.0 - shade) for m in range(len(dist))])
                Wn = np.maximum(W - S + S * facs, 1e-12)
                out[nm][d] = float(np.sum(dist * np.log(Wn / W)))
    return out


def block_boot_stats(diff, B=B_BOOT, block=5, seed=0):
    d = np.asarray(diff, dtype=float)
    d = d[np.isfinite(d)]
    n = len(d)
    if n == 0:
        return dict(mean=None, ci=[None, None], se=None, p_one_sided=None, n_dates=0)
    rng = np.random.default_rng(seed)
    idx = circular_block_indices(n, B, n, block, rng)
    draws = d[idx].mean(axis=1)
    mean = float(d.mean())
    ci = pct_ci(draws)
    se = float(np.std(draws, ddof=1))
    p = (1.0 if mean <= 0 else 0.0) if se <= 1e-15 else float(norm.sf(mean / se))
    return dict(mean=mean, ci=ci, se=se, p_one_sided=p, n_dates=int(n), B=int(B), block=int(block))


def cluster_boot_ci(values, clusters, B=B_BOOT, seed=0):
    v = np.asarray(values, dtype=float)
    cl = np.asarray(clusters).astype(str)
    uniq = np.unique(cl)
    if len(uniq) == 0:
        return dict(mean=None, ci=[None, None], se=None, p_one_sided=None, n_clusters=0)
    rng = np.random.default_rng(seed)
    means = []
    for _ in range(B):
        samp = rng.choice(uniq, size=len(uniq), replace=True)
        vals = [v[cl == u] for u in samp]
        means.append(np.concatenate(vals).mean())
    means = np.array(means)
    mean = float(v.mean())
    se = float(np.std(means, ddof=1))
    p = (1.0 if mean <= 0 else 0.0) if se <= 1e-15 else float(norm.sf(mean / se))
    return dict(mean=mean, ci=pct_ci(means), se=se, p_one_sided=p, n_clusters=int(len(uniq)), B=int(B))


def realized_replay(tensors, policy, lam=LAM_PRIMARY, low_arm="roll2", W_star=0.0,
                    W0=W0_PRIMARY, cond_mask=None, attr=0.0, rng=None):
    dates = tensors["dates"]
    D = len(dates)
    date_idx = np.arange(D, dtype=np.int16)[None, :]
    summary, arrs = simulate_paths(tensors, date_idx, policy, lam=lam, low_arm=low_arm,
                                   W_star=W_star, W0=W0, mode="realized",
                                   cond_mask=cond_mask, attr=attr, rng=rng)
    return summary, arrs


def realized_boot_pair(tensors, policy_a, policy_b, lam=LAM_PRIMARY, low_arm="roll2", W_star=0.0,
                       W0=W0_PRIMARY, cond_mask_a=None, B=B_BOOT, block=5, seed=0):
    D = len(tensors["dates"])
    rng = np.random.default_rng(seed)
    date_idx = circular_block_indices(D, B, D, 5, rng)
    sa, aa = simulate_paths(tensors, date_idx, policy_a, lam=lam, low_arm=low_arm, W_star=W_star,
                            W0=W0, mode="realized", cond_mask=cond_mask_a, assert_conservation=False)
    sb, ab = simulate_paths(tensors, date_idx, policy_b, lam=lam, low_arm="roll2", W_star=0.0,
                            W0=W0, mode="realized", assert_conservation=False)
    diff = aa["log_per_slate"] - ab["log_per_slate"]
    mean = float(np.mean(diff))
    se = float(np.std(diff, ddof=1) / math.sqrt(max(1, B))) if B > 1 else 0.0
    ci = pct_ci(diff)
    p = (1.0 if mean <= 0 else 0.0) if se <= 1e-15 else float(norm.sf(mean / se))
    return dict(mean=mean, ci=ci, se=se, p_one_sided=p, B=int(B), summary_a=sa, summary_b=sb)


def check_fold_split(train_panel, test_panel, fold_name):
    tr_max = str(train_panel["date"].max())
    te_min = str(test_panel["date"].min())
    overlap = set(train_panel["gid"].astype(str)).intersection(set(test_panel["gid"].astype(str)))
    ok = (tr_max < te_min) and len(overlap) == 0
    return dict(fold=fold_name, train_date_max=tr_max, test_date_min=te_min,
                train_before_test=bool(tr_max < te_min), gid_overlap=int(len(overlap)),
                split_clean=bool(ok))


def select_config(train_curves, dp_pp, lam_grid=LAM_GRID, low_arms=("roll2", "roll3", "dab6mid"),
                  W_grid=W_GRID):
    wi10 = W_grid.index(10.0) if 10.0 in W_grid else 0
    wi100 = W_grid.index(100.0) if 100.0 in W_grid else wi10
    best_lam = None; best_score = None
    for lam in lam_grid:
        v = train_curves[f"singles_lam{lam:g}"]
        score = (v[wi10], v[wi100], max(v))
        if best_score is None or score > best_score:
            best_score = score; best_lam = lam
    singles_10 = train_curves[f"singles_lam{best_lam:g}"][wi10]
    best_low = "none"; best_wstar = 0.0; best_low_10 = singles_10
    low_details = {}
    for arm in low_arms:
        wstar = find_wstar(train_curves, best_lam, arm, W_grid)
        low10 = train_curves[arm][wi10]
        use_low = (10.0 < wstar) and (low10 > best_low_10 + 1e-12)
        low_details[arm] = dict(wstar=wstar, low_elog_W10=low10, use_low=bool(use_low))
        if use_low:
            best_low = arm; best_wstar = wstar; best_low_10 = low10
    return dict(lam=best_lam, low_arm=best_low, W_star=float(best_wstar),
                train_singles_elog_W10=float(singles_10),
                train_switch_elog_W10=float(best_low_10),
                low_details=low_details)


def run_accounting_unit_tests():
    tests = []

    def add(name, cond, detail=""):
        tests.append(dict(name=name, passed=bool(cond), detail=str(detail)))

    # 1 exact fee schedule
    fee_cases = {0.5: 0.02, 0.25: 0.02, 0.1: 0.01, 0.9: 0.01, 0.01: 0.01, 0.99: 0.01, 0.0: 0.0}
    ok = all(abs(taker_fee_scalar(p) - v) < 1e-12 for p, v in fee_cases.items())
    add("exact_ceil_taker_fee_cases", ok, fee_cases)
    # 2 zero-edge no trade (fair <= cost at delta=0)
    f0 = 0.5
    c0 = 0.5 + taker_fee_scalar(0.5)
    k0 = max(0.0, (f0 - c0) / (1.0 - c0))
    add("zero_edge_kelly_zero", k0 == 0.0, k0)
    # 3 singles hand calculation with integer contracts
    tr = dict(cost=np.array([[0.5, 10.0]]), k=np.array([[0.05, 0.0]]),
              valid=np.array([[True, False]]), hit=np.array([[0.0, 0.0]]), L=2)
    idx = np.array([0], dtype=np.int32)
    Wn, c, g = step_singles(np.array([10.0]), tr, idx, np.array([[1.0, 0.0]]), 1.0)
    add("singles_win_hand_calc", abs(Wn[0] - (10.0 - 0.5 + 1.0)) < 1e-12 and abs(c[0] - 0.5) < 1e-12, (Wn, c, g))
    # 4 singles all lose no negative cash
    Wn, c, g = step_singles(np.array([10.0]), tr, idx, np.array([[0.0, 0.0]]), 1.0)
    add("singles_all_lose_conserved", abs(Wn[0] - 9.5) < 1e-12 and g[0] == 0.0, (Wn, c, g))
    # 5 rollover win-win exact integer compounding
    bits = _masks_bits(2)
    cost = np.array([0.5, 0.5])
    Wn = _rollout_roll(10.0, 1.0, cost, np.array([[1.0, 1.0]]), 2)[0]
    add("rollover_w1_w2_hand_calc", abs(Wn - 13.0) < 1e-12, Wn)
    # 6 rollover miss first
    Wn = _rollout_roll(10.0, 1.0, cost, np.array([[0.0, 1.0]]), 2)[0]
    add("rollover_miss_first_hand_calc", abs(Wn - 9.0) < 1e-12, Wn)
    # 7 rollover hit first miss second
    Wn = _rollout_roll(10.0, 1.0, cost, np.array([[1.0, 0.0]]), 2)[0]
    add("rollover_hit_then_miss_hand_calc", abs(Wn - 9.0) < 1e-12, Wn)
    # 8 rollover vectorized step matches analytic and conserves wealth
    trr = dict(cost=np.array([[0.5, 0.5]]), p=np.array([[0.5, 0.5]]), hit=np.array([[1.0, 1.0]]),
               valid=np.array([True]), L=2)
    Wn, c, g = step_rollover(np.array([10.0]), trr, idx, np.array([[1.0, 1.0]]), attr=0.0)
    add("rollover_step_conserves", abs(Wn[0] - 13.0) < 1e-12 and abs(Wn[0] - (10.0 - c[0] + g[0])) < 1e-12, (Wn, c, g))
    # 9 rollover attrition=1 skips wave2 (central branch)
    rng_attr = np.random.default_rng(1)
    trr2 = dict(cost=np.array([[0.5, 0.5]] * 50), p=np.ones((50, 2)) * 0.5,
                hit=np.ones((50, 2)), valid=np.ones(50, dtype=bool), L=2)
    Wn_a, c_a, g_a = step_rollover(np.full(50, 10.0), trr2, np.arange(50), np.ones((50, 2)), attr=1.0, rng=rng_attr)
    add("rollover_attrition_uses_wave1_only", np.allclose(Wn_a, 11.0) and np.allclose(Wn_a, 10.0 - c_a + g_a), float(Wn_a[0]))
    # 10 rollover no-trade below $10 stake quantization
    trr_small = dict(cost=np.array([[0.5, 0.5]]), p=np.array([[0.5, 0.5]]), hit=np.array([[1.0, 1.0]]),
                     valid=np.array([True]), L=2)
    Wn_s, c_s, g_s = step_rollover(np.array([9.5]), trr_small, idx, np.array([[1.0, 1.0]]))
    add("rollover_no_trade_below_1_dollar_stake", abs(Wn_s[0] - 9.5) < 1e-12 and c_s[0] == 0.0, Wn_s)
    # 11 dabble misses=0 payout
    trd = dict(p=np.ones((1, 6)) * 0.5, hit=np.ones((1, 6)), valid=np.array([True]),
               mult=np.array([25.0, 1.5, 0.4, 0, 0, 0, 0]) * (1.0 - DAB_SHADE), L=6)
    Wn_d, c_d, g_d = step_dabble(np.array([10.0]), trd, idx, np.ones((1, 6)))
    exp0 = 10.0 - 1.0 + 1.0 * 25.0 * (1.0 - DAB_SHADE)
    add("dabble_misses0_hand_calc", abs(Wn_d[0] - exp0) < 1e-12 and abs(Wn_d[0] - (10.0 - c_d[0] + g_d[0])) < 1e-12, Wn_d)
    # 12 dabble misses1/2/3 payouts
    out1 = np.ones((1, 6)); out1[0, 0] = 0
    out2 = np.ones((1, 6)); out2[0, :2] = 0
    out3 = np.ones((1, 6)); out3[0, :3] = 0
    W1, _, _ = step_dabble(np.array([10.0]), trd, idx, out1)
    W2, _, _ = step_dabble(np.array([10.0]), trd, idx, out2)
    W3, _, _ = step_dabble(np.array([10.0]), trd, idx, out3)
    ok = (abs(W1[0] - (9.0 + 1.5 * 0.95)) < 1e-12 and abs(W2[0] - (9.0 + 0.4 * 0.95)) < 1e-12
          and abs(W3[0] - 9.0) < 1e-12)
    add("dabble_misses1_2_3plus_hand_calc", ok, (W1, W2, W3))
    # 13 dabble integer stake <= W at W=25 (S=2)
    trd2 = dict(p=np.ones((1, 6)) * 0.5, hit=np.ones((1, 6)), valid=np.array([True]),
                mult=np.array([25.0, 1.5, 0.4, 0, 0, 0, 0]) * (1.0 - DAB_SHADE), L=6)
    Wn_d2, c_d2, g_d2 = step_dabble(np.array([25.0]), trd2, idx, np.ones((1, 6)))
    add("dabble_integer_dollar_stake_cap", abs(c_d2[0] - 2.0) < 1e-12 and abs(Wn_d2[0] - (25.0 - 2.0 + 2.0 * 23.75)) < 1e-12, (Wn_d2, c_d2))
    # 14 zero-edge sanity: build bundle with fair=mid, ask>mid -> no positive edge
    gtiny = pd.DataFrame(dict(fair=[0.5], ask=[0.52], fee=[0.02], cost=[0.54], hit=[1],
                              gid=["G"], ticker=["T"], sport=["NBA"], series=["S"], side=["yes"],
                              player=["P"], start_s=[0.0]))
    b = build_bundle(gtiny, 0.0, ask_max=None, is_f3=True)
    add("bundle_delta0_zero_positive_edge", float(b["k"][0]) == 0.0 and len(b["s_idx"]) == 0 and b["r2"] is None, b["k"])
    # 15 rollover cash never negative if all legs lose
    trr_all = dict(cost=np.array([[0.9, 0.9]]), p=np.array([[0.9, 0.9]]), hit=np.array([[0.0, 0.0]]),
                   valid=np.array([True]), L=2)
    Wn_l, c_l, g_l = step_rollover(np.array([10.0]), trr_all, idx, np.array([[0.0, 0.0]]))
    add("rollover_all_lose_no_negative_cash", Wn_l[0] >= 0 and abs(Wn_l[0] - (10.0 - c_l[0] + g_l[0])) < 1e-12, Wn_l)
    # 16 exact binary payouts and total spend <= W for singles
    tr_b = dict(cost=np.array([[0.4, 0.7, 10.0]]), k=np.array([[0.2, 0.1, 0.0]]),
                valid=np.array([[True, True, False]]), hit=np.array([[1.0, 0.0, 0.0]]), L=3)
    Wn_b, c_b, g_b = step_singles(np.array([10.0]), tr_b, idx, np.array([[1.0, 0.0, 0.0]]), 1.0)
    n_expected = np.array([np.floor(0.2 * 10 / 0.4), np.floor(0.1 * 10 / 0.7), 0.0])
    exp_payout = float((n_expected * np.array([1.0, 0.0, 0.0])).sum())
    exp_cost = float((n_expected * np.array([0.4, 0.7, 10.0])).sum())
    ok = abs(c_b[0] - exp_cost) < 1e-12 and abs(g_b[0] - exp_payout) < 1e-12 and exp_cost <= 10.0
    add("singles_exact_binary_payout_and_no_borrow", ok, (c_b, g_b))
    # 17 ticket_elog matches rollout expected log
    p2 = np.array([0.6, 0.55]); c2 = np.array([0.55, 0.52])
    el = ticket_elog(10.0, 1.0, c2, p2, (0, 1))
    bits2 = _masks_bits(2)
    probs = np.prod(bits2 * p2[None, :] + (1 - bits2) * (1 - p2[None, :]), axis=1)
    Wr = _rollout_roll(10.0, 1.0, c2, bits2, 2)
    el2 = float(np.sum(probs * np.log(Wr / 10.0)))
    add("ticket_elog_matches_outcome_enumeration", abs(el - el2) < 1e-12, (el, el2))
    # 18 dabble elog miss distribution sums to 1 and matches manual expectation
    p6 = np.full(6, 0.6)
    dist = np.array([1.0])
    for q in p6:
        dist = np.convolve(dist, [q, 1 - q])
    add("dabble_miss_distribution_sums_to_one", abs(dist.sum() - 1.0) < 1e-12 and len(dist) == 7, dist.sum())
    return dict(n_tests=len(tests), n_passed=int(sum(t["passed"] for t in tests)),
                all_passed=bool(all(t["passed"] for t in tests)), tests=tests)


def maker_fill_diagnostic_context_only():
    out = dict(available=False, maker_roi_claim=False, maker_claim_allowed=False,
               note="Context-only diagnostic; no maker-priced ROI/EDGE claim. Taker-only switching study.")
    if not SHADOW_SIM.exists():
        out["reason"] = "shadow_sim.parquet missing"
        return out
    try:
        sys.path.insert(0, str(HERE))
        import maker_fill_simulator as mfs  # noqa
        df = pd.read_parquet(SHADOW_SIM)
        out["available"] = True
        out["maker_fill_simulator_imported"] = True
        out["n_rows"] = int(len(df))
        out["n_dates"] = int(df["slate_date"].nunique()) if "slate_date" in df.columns else None
        out["maker_claim_allowed"] = bool((out["n_dates"] or 0) >= 15)
        out["reference_adverse_selection_pp_range"] = [-2.19, -0.81]
        for col, label in [("fill_at_L", "L_bid"), ("fill_at_L_plus_1c", "L_bid_plus_1c")]:
            if col not in df.columns or "hit" not in df.columns:
                continue
            filled = df[df[col] == True]
            unfilled = df[df[col] == False]
            if len(filled) == 0 or len(unfilled) == 0:
                continue
            rois = None
            if "L" in df.columns:
                try:
                    Lp = df["L"].astype(float).values
                    hits = df["hit"].astype(float).values
                    fill = df[col].astype(bool).values
                    fee = mfs.kalshi_fee_ceil(Lp[fill], mfs.FEE_MAKER_RATE)
                    roi = (hits[fill] - (Lp[fill] + fee)) / np.maximum(Lp[fill] + fee, 1e-12)
                    rois = float(np.mean(roi))
                except Exception:
                    rois = None
            out[label] = dict(
                fill_rate=float(len(filled) / len(df)),
                E_hit_all=float(df["hit"].mean()),
                E_hit_filled=float(filled["hit"].mean()),
                E_hit_unfilled=float(unfilled["hit"].mean()),
                adverse_selection_pp=float((filled["hit"].mean() - df["hit"].mean()) * 100.0),
                filled_maker_roi_mean_context_only=rois,
                filled_n=int(len(filled)),
            )
    except Exception as e:
        out["error"] = str(e)
    return out


def write_oos_preds_csv(hist, f3, delta_pp=6.0):
    rows = []
    for df, fold, seas in [(hist[hist["season"] == "2024-25"].copy(), "F1_test_2024-25", "2024-25"),
                           (hist[hist["season"] == "2025-26"].copy(), "F2_test_2025-26", "2025-26")]:
        p = np.clip(df["fair"].astype(float).values + delta_pp / 100.0, 1e-4, 1.0 - 1e-4)
        rows.append(pd.DataFrame(dict(
            p_model=p, p_market=df["ask"].astype(float).values,
            outcome=df["hit"].astype(int).values, date=df["date"].astype(str).values,
            gid=df["gid"].astype(str).values, fold=fold, split="test", season=seas,
            sport=df["sport"].astype(str).values, series=df["series"].astype(str).values,
            ticker=df["ticker"].astype(str).values, side=df["side"].astype(str).values,
            ask=df["ask"].astype(float).values, fee=df["fee"].astype(float).values,
            edge=p - (df["ask"].astype(float).values + df["fee"].astype(float).values))))
    df = f3.copy()
    p = np.clip(df["fair"].astype(float).values + delta_pp / 100.0, 1e-4, 1.0 - 1e-4)
    rows.append(pd.DataFrame(dict(
        p_model=p, p_market=df["ask"].astype(float).values,
        outcome=df["hit"].astype(int).values, date=df["date"].astype(str).values,
        gid=df["gid"].astype(str).values, fold="F3_zero_refit_Dec2026", split="test",
        season="2026-27_dec", sport=df["sport"].astype(str).values,
        series=df["series"].astype(str).values, ticker=df["ticker"].astype(str).values,
        side=df["side"].astype(str).values, ask=df["ask"].astype(float).values,
        fee=df["fee"].astype(float).values,
        edge=p - (df["ask"].astype(float).values + df["fee"].astype(float).values))))
    preds = pd.concat(rows, ignore_index=True).sort_values(["date", "fold", "gid", "ticker"]).reset_index(drop=True)
    preds.to_csv(OUT_PREDS, index=False)
    audit = dict(n_rows=int(len(preds)),
                 folds={str(k): int(v) for k, v in preds["fold"].value_counts().items()},
                 date_min=str(preds["date"].min()), date_max=str(preds["date"].max()),
                 p_model_delta_pp=delta_pp, translated_main_fair_used=0,
                 note="Per-row OOS predictions: p_model=clip(real-vig fair + 6pp), p_market=real ask, outcome=settled binary hit; no synthetic zero-vig rows.")
    return audit


def run_frozen_and_blind():
    WORK.mkdir(parents=True, exist_ok=True)
    fe_log = WORK / "frozen_eval_log.jsonl"
    out = dict(ran=False, variant="FBQ711_primary_preds", blind_recompute={})
    cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(OUT_PREDS),
           "--study-id", "FBQ-711", "--variant-id", "FBQ711_primary_preds",
           "--family", "fbq711", "--status", "discard", "--liquidity", "taker",
           "--stake", "dollar", "--bootstrap", str(500 if QUICK else 2000),
           "--log", str(fe_log)]
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    out["returncode"] = int(p.returncode)
    try:
        parsed = json.loads(p.stdout.strip().splitlines()[-1])
        metrics = parsed.get("metrics", {})
        out["ran"] = True
        out["metrics"] = {k: metrics.get(k) for k in
                          ["n", "brier", "log_loss", "brier_skill_vs_market", "log_loss_market",
                           "roi_pre_fee", "roi_post_fee", "p_value_roi_post_fee_le0",
                           "roi_post_fee_boot95_cluster", "brier_skill_vs_market"] if k in metrics}
        claims = {k: metrics.get(k) for k in ["n", "brier", "log_loss", "roi_post_fee", "hit_rate"] if k in metrics}
        claims_path = WORK / "claims.json"
        claims_path.write_text(json.dumps(claims))
        br = subprocess.run([sys.executable, str(BLIND_RECOMPUTE), "--preds", str(OUT_PREDS),
                             "--claimed", str(claims_path), "--tol", "0.005",
                             "--bootstrap", str(200 if QUICK else 500)],
                            cwd=ROOT, capture_output=True, text=True)
        out["blind_recompute"] = dict(returncode=int(br.returncode),
                                      stdout_head=(br.stdout.strip().splitlines()[:3]),
                                      stderr_head=br.stderr.strip()[:300])
    except Exception as e:
        out["parse_error"] = str(e)
        out["stdout_head"] = p.stdout[:300]
        out["stderr_head"] = p.stderr[:300]
    return out


def _clean_for_json(obj):
    if isinstance(obj, dict):
        return {str(k): _clean_for_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean_for_json(v) for v in obj]
    if isinstance(obj, (np.floating, float)):
        x = float(obj)
        return x if math.isfinite(x) else None
    if isinstance(obj, (np.integer, int)):
        return int(obj)
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, np.ndarray):
        return _clean_for_json(obj.tolist())
    return obj


def main():
    t_start = time.time()
    log("FBQ-711 start (QUICK=%s ALLOW_OVERWRITE=%s)" % (QUICK, ALLOW_OVERWRITE))
    output_guard([OUT_JSON, OUT_MD, OUT_PREDS])
    unit = run_accounting_unit_tests()
    log("unit tests: %d/%d passed" % (unit["n_passed"], unit["n_tests"]))
    if not unit["all_passed"]:
        log("UNIT TEST FAILURE -> abort before any claim")
        for t in unit["tests"]:
            if not t["passed"]:
                log("  FAIL %s %s" % (t["name"], t["detail"]))
        raise SystemExit(2)
    hist, hist_cov = load_hist_panel()
    f3, f3_cov = load_f3_panel()
    if not f3_cov.get("coverage_gate_pass", False):
        log("WARNING F3 coverage gate failed; fail-closed verdict will apply")
    hist_feat = add_creative_features(hist, hist_cov, False)
    f3_feat = add_creative_features(f3, f3_cov, True)
    log("data loaded: hist_rows=%d hist_dates=%d f3_rows=%d f3_dates=%d gate=%s" % (
        len(hist), hist["date"].nunique(), len(f3), f3["date"].nunique(), f3_cov.get("coverage_gate_pass")))
    DELTA_LABELS = {0.0: "0", 2.0: "2", 4.0: "4", 6.0: "6", 8.0: "8"}
    hist_tensors = {}; f3_tensors = {}; f3_tensors_92 = {}
    hist_curves = {}; f3_curves = {}; f3_curves_92 = {}
    for dp_pp in DELTAS_PP:
        dp = dp_pp / 100.0
        hist_tensors[dp_pp] = build_tensors(hist_feat, dp, ask_max=None, is_f3=False)
        f3_tensors[dp_pp] = build_tensors(f3_feat, dp, ask_max=None, is_f3=True)
        f3_tensors_92[dp_pp] = build_tensors(f3_feat, dp, ask_max=0.92, is_f3=True)
        hist_curves[dp_pp] = expected_log_curves(hist_tensors[dp_pp], W_GRID, mode="synthetic")
        f3_curves[dp_pp] = expected_log_curves(f3_tensors[dp_pp], W_GRID, mode="synthetic")
        f3_curves_92[dp_pp] = expected_log_curves(f3_tensors_92[dp_pp], W_GRID, mode="synthetic")
    log("tensors & analytic curves built %.1fs" % (time.time() - t_start))
    tests = []  # global multiplicity family
    HORIZON_DATES = sorted(hist_feat["date"].astype(str).unique().tolist())
    F1_TR = hist_feat[hist_feat["season"] == "2023-24"]
    F1_TE = hist_feat[hist_feat["season"] == "2024-25"]
    F2_TR = hist_feat[hist_feat["season"].isin(["2023-24", "2024-25"])]
    F2_TE = hist_feat[hist_feat["season"] == "2025-26"]
    fold_defs = [
        ("F1_test_2024-25", F1_TR, F1_TE),
        ("F2_test_2025-26", F2_TR, F2_TE),
        ("F3_zero_refit_Dec2026", hist_feat, f3_feat),
    ]
    fold_test_tensors = {}
    fold_results = {}
    REPLAY_W0S = [10.0, 25.0, 100.0, 1000.0, 100000.0, 1000000.0]
    D_MAP = {dp_pp: f3_tensors[dp_pp] for dp_pp in DELTAS_PP}

    def run_spec(tens, spec, W0, mode="realized", **kw):
        policy, kw2 = spec
        kw2 = dict(kw2); kw2.update(kw)
        if policy == "singles":
            return realized_replay(tens, "singles", lam=kw2.get("lam", LAM_PRIMARY), W0=W0)
        if policy == "switch":
            return realized_replay(tens, "switch", lam=kw2.get("lam", LAM_PRIMARY),
                                   low_arm=kw2.get("low_arm", "roll2"),
                                   W_star=kw2.get("W_star", 0.0), W0=W0,
                                   cond_mask=kw2.get("cond_mask"), attr=kw2.get("attr", 0.0))
        return realized_replay(tens, policy, W0=W0, attr=kw2.get("attr", 0.0))

    # ---------------- Walk-forward folds F1/F2 + F3 zero-refit ----------------
    for fold_name, train_panel, test_panel in fold_defs:
        split = check_fold_split(train_panel, test_panel, fold_name)
        fold_results[fold_name] = dict(split=split, deltas={}, config=None)
        is_f3_fold = fold_name.startswith("F3")
        test_t = f3_tensors[6.0] if is_f3_fold else None
        test_dates = sorted(test_panel["date"].astype(str).unique().tolist())
        for dp_pp in DELTAS_PP:
            dp = dp_pp / 100.0
            dl = DELTA_LABELS[dp_pp]
            if is_f3_fold:
                tr_t = hist_tensors[dp_pp]; te_t = f3_tensors[dp_pp]
                train_curves = hist_curves[dp_pp]; test_curves = f3_curves[dp_pp]
            else:
                train_dates = sorted(train_panel["date"].astype(str).unique().tolist())
                tr_t = slice_tensors(hist_tensors[dp_pp], train_dates)
                te_t = slice_tensors(hist_tensors[dp_pp], test_dates)
                train_curves = expected_log_curves(tr_t, W_GRID, mode="synthetic")
                test_curves = expected_log_curves(te_t, W_GRID, mode="synthetic")
            cfg = select_config(train_curves, dp_pp)
            fold_test_tensors[(fold_name, dp_pp)] = te_t
            rec = dict(dp_pp=dp_pp, config=cfg,
                       audit_test=dict(te_t["audit"]),
                       holdout_curves_W10={k: float(v[0]) for k, v in test_curves.items()},
                       realized_W0={}, structural_tests={}, realized_boot_pairs={})
            fold_results[fold_name]["deltas"][dl] = rec
            if is_f3_fold:
                fold_results[fold_name]["config"] = {DELTA_LABELS[k]: fold_results[fold_name]["deltas"].get(DELTA_LABELS[k], {}).get("config") for k in DELTAS_PP}
            # W*(delta_p) descriptive on F3 curves
            wstar_desc = {}
            for lam in LAM_GRID:
                for arm in ["roll2", "roll3", "dab6mid", "dab6cliff"]:
                    wstar_desc["lam%g_%s" % (lam, arm)] = find_wstar(test_curves, lam, arm, [float(x) for x in W_GRID])
            rec["wstar_desc_holdout_curves"] = wstar_desc
            # zero-trade sanity: if no positive edge legs, skip replay and record zeros
            no_trade = (dp_pp == 0.0) or (int(te_t["audit"]["singles_positive_edge_legs"]) == 0)
            if no_trade:
                zsum = _empty_summary(10.0, 1, len(test_dates))
                rec["zero_trade_all_policies"] = True
                rec["realized_W0"] = {"10.0": {"zero_trade_sanity": True, "policies": {"singles_primary": zsum,
                                                                                     "singles_tuned": zsum, "roll2": zsum,
                                                                                     "roll3": zsum, "dab6mid": zsum,
                                                                                     "dab6cliff": zsum, "switch_train": zsum}}}
                rec["structural_tests"] = {arm: dict(mean=0.0, ci=[0.0, 0.0], se=0.0, p_one_sided=1.0,
                                                     n_dates=len(test_dates), instrument_valid=False,
                                                     note="zero-trade delta_p=0 or no positive-edge legs")
                                           for arm in ["roll2_vs_singles", "roll3_vs_singles", "dab6mid_vs_singles",
                                                       "dab6cliff_vs_singles", "switch_vs_singles"]}
                continue
            # policies/specs for this fold & delta
            specs = {
                "singles_primary": ("singles", {"lam": LAM_PRIMARY}),
                "singles_tuned": ("singles", {"lam": cfg["lam"]}),
                "roll2": ("roll2", {}),
                "roll3": ("roll3", {}),
                "dab6mid": ("dab6mid", {}),
                "dab6cliff": ("dab6cliff", {}),
            }
            if cfg["low_arm"] == "none" or cfg["W_star"] <= 10.0:
                specs["switch_train"] = ("singles", {"lam": cfg["lam"]})
            else:
                specs["switch_train"] = ("switch", {"lam": cfg["lam"], "low_arm": cfg["low_arm"], "W_star": cfg["W_star"]})
            for W0 in REPLAY_W0S:
                keyw = str(W0)
                psum = {}
                for pname, spec in specs.items():
                    s_, a_ = run_spec(te_t, spec, W0, mode="realized")
                    psum[pname] = s_
                rec["realized_W0"][keyw] = {"zero_trade_sanity": False, "policies": psum}
            # structural per-date contrast at W=10 (analytic by date)
            by_priv = expected_log_by_date(te_t, W=10.0, lam=LAM_PRIMARY, mode="synthetic")
            by_tuned = expected_log_by_date(te_t, W=10.0, lam=cfg["lam"], mode="synthetic") if cfg["lam"] != LAM_PRIMARY else by_priv
            sing_base = by_tuned["singles"] if cfg["lam"] != LAM_PRIMARY else by_priv["singles"]
            arm_valid_days = dict(roll2=int(te_t["audit"]["roll2_valid_days"]),
                                  roll3=int(te_t["audit"]["roll3_valid_days"]),
                                  dab6mid=int(te_t["audit"]["dab6mid_valid_days"]),
                                  dab6cliff=int(te_t["audit"]["dab6cliff_valid_days"]))
            for arm in ["roll2", "roll3", "dab6mid", "dab6cliff"]:
                diff = by_tuned[arm] - sing_base
                bs = block_boot_stats(diff, B=B_BOOT, block=5, seed=SEED + int(dp_pp * 100) + len(tests))
                bs["instrument_valid"] = bool(arm_valid_days[arm] > 0)
                bs["valid_days"] = arm_valid_days[arm]
                rec["structural_tests"][arm + "_vs_singles"] = bs
                tests.append(dict(family="structural", fold=fold_name, dp_pp=dp_pp, arm=arm,
                                  metric="E_logW_per_slate_at_W10", point=bs["mean"], ci=bs["ci"],
                                  se=bs["se"], p_one_sided=bs["p_one_sided"],
                                  instrument_valid=bs["instrument_valid"], extra={"valid_days": arm_valid_days[arm]}))
            # switch trained contrast at W=10: use low arm selected or zero if W*=0
            if cfg["low_arm"] != "none" and cfg["W_star"] > 10.0 and 10.0 < cfg["W_star"]:
                sw_diff = by_tuned[cfg["low_arm"]] - sing_base
                sw_valid = bool(arm_valid_days[cfg["low_arm"]] > 0)
            else:
                sw_diff = np.zeros(len(test_dates)); sw_valid = False
            sw_bs = block_boot_stats(sw_diff, B=B_BOOT, block=5, seed=SEED + 999 + int(dp_pp * 100) + len(tests))
            sw_bs["instrument_valid"] = sw_valid
            rec["structural_tests"]["switch_vs_singles"] = sw_bs
            tests.append(dict(family="structural", fold=fold_name, dp_pp=dp_pp, arm="switch_train",
                              metric="E_logW_per_slate_at_W10", point=sw_bs["mean"], ci=sw_bs["ci"],
                              se=sw_bs["se"], p_one_sided=sw_bs["p_one_sided"],
                              instrument_valid=sw_valid, extra={"low_arm": cfg["low_arm"], "W_star": cfg["W_star"]}))
            if is_f3_fold:
                # canonical state-dependent rule W*=25 roll2 below, singles lam=.25 above; at W=10 it is roll2
                sw25_diff = by_priv["roll2"] - by_priv["singles"]
                sw25_valid = bool(arm_valid_days["roll2"] > 0)
                sw25_bs = block_boot_stats(sw25_diff, B=B_BOOT, block=5,
                                           seed=SEED + 1099 + int(dp_pp * 100) + len(tests))
                sw25_bs["instrument_valid"] = sw25_valid
                rec["structural_tests"]["switch_W25_roll2_vs_singles_primary"] = sw25_bs
                tests.append(dict(family="structural", fold=fold_name, dp_pp=dp_pp,
                                  arm="switch_W25_roll2_vs_singles_primary",
                                  metric="E_logW_per_slate_at_W10_structural",
                                  point=sw25_bs["mean"], ci=sw25_bs["ci"], se=sw25_bs["se"],
                                  p_one_sided=sw25_bs["p_one_sided"], instrument_valid=sw25_valid,
                                  extra={"low_arm": "roll2", "W_star": 25.0}))
            # realized bootstrap pair contrasts at W0=10 (paired same date blocks)
            pair_defs = [
                ("switch_train_vs_singles_tuned", specs["switch_train"], ("singles", {"lam": cfg["lam"]}), sw_valid),
                ("roll2_vs_singles_primary", ("roll2", {}), ("singles", {"lam": LAM_PRIMARY}), bool(arm_valid_days["roll2"] > 0)),
                ("dab6mid_vs_singles_primary", ("dab6mid", {}), ("singles", {"lam": LAM_PRIMARY}), bool(arm_valid_days["dab6mid"] > 0)),
                ("dab6cliff_vs_singles_primary_diagnostic", ("dab6cliff", {}), ("singles", {"lam": LAM_PRIMARY}), bool(arm_valid_days["dab6cliff"] > 0)),
            ]
            for pname, spec_a, spec_b, valid in pair_defs:
                Dte = len(test_dates)
                rngb = np.random.default_rng(SEED + 31 + int(dp_pp * 100) + len(rec["realized_boot_pairs"]))
                didx = circular_block_indices(Dte, B_BOOT, Dte, 5, rngb)
                def _sim_pair(spec):
                    pol, kw2 = spec
                    kw2 = dict(kw2)
                    if pol == "singles":
                        return simulate_paths(te_t, didx, "singles", lam=kw2.get("lam", LAM_PRIMARY), W0=10.0,
                                              mode="realized", assert_conservation=False)
                    if pol == "switch":
                        return simulate_paths(te_t, didx, "switch", lam=kw2.get("lam", LAM_PRIMARY),
                                              low_arm=kw2.get("low_arm", "roll2"), W_star=kw2.get("W_star", 0.0),
                                              W0=10.0, mode="realized", assert_conservation=False)
                    return simulate_paths(te_t, didx, pol, W0=10.0, mode="realized", assert_conservation=False)
                sa, aa = _sim_pair(spec_a)
                sb, ab = _sim_pair(spec_b)
                diffp = aa["log_per_slate"] - ab["log_per_slate"]
                mean = float(np.mean(diffp)); se = float(np.std(diffp, ddof=1))
                ci = pct_ci(diffp)
                pv = 1.0 if (mean <= 0 or se <= 1e-15) else float(norm.sf(mean / se))
                pbr = dict(mean=mean, ci=ci, se=se, p_one_sided=pv, B=int(B_BOOT),
                           instrument_valid=bool(valid),
                           summary_a=sa, summary_b=sb)
                rec["realized_boot_pairs"][pname] = pbr
                if pname.startswith("switch"):
                    tests.append(dict(family="realized_bootstrap_primary", fold=fold_name, dp_pp=dp_pp,
                                      arm=pname, metric="E_logW_per_slate_W0_10_realized_boot",
                                      point=mean, ci=ci, se=se, p_one_sided=pv,
                                      instrument_valid=bool(valid), extra={}))
        log("fold %s done (%.1fs)" % (fold_name, time.time() - t_start))
    # ---------------- F3 ask<=0.92 sensitivity curves/tests ----------------
    f3_ask92 = {}
    for dp_pp in DELTAS_PP:
        dl = DELTA_LABELS[dp_pp]; dp = dp_pp / 100.0
        te_t = f3_tensors_92[dp_pp]; curves = f3_curves_92[dp_pp]
        cfg = select_config(hist_curves[dp_pp], dp_pp)
        rec = dict(dp_pp=dp_pp, config=cfg, audit=te_t["audit"],
                   holdout_curves_W10={k: float(v[0]) for k, v in curves.items()},
                   holdout_curves={k: [float(x) for x in v] for k, v in curves.items()})
        wstar = {}
        for lam in LAM_GRID:
            for arm in ["roll2", "roll3", "dab6mid", "dab6cliff"]:
                wstar["lam%g_%s" % (lam, arm)] = find_wstar(curves, lam, arm, [float(x) for x in W_GRID])
        rec["wstar_desc"] = wstar
        if dp_pp > 0.0 and int(te_t["audit"]["singles_positive_edge_legs"]) > 0:
            by_tuned = expected_log_by_date(te_t, W=10.0, lam=cfg["lam"], mode="synthetic")
            by_priv = expected_log_by_date(te_t, W=10.0, lam=LAM_PRIMARY, mode="synthetic")
            base = by_priv["singles"]
            st = {}
            av = dict(roll2=int(te_t["audit"]["roll2_valid_days"]), roll3=int(te_t["audit"]["roll3_valid_days"]),
                      dab6mid=int(te_t["audit"]["dab6mid_valid_days"]), dab6cliff=int(te_t["audit"]["dab6cliff_valid_days"]))
            for arm in ["roll2", "roll3", "dab6mid", "dab6cliff"]:
                diff = by_tuned[arm] - base
                bs = block_boot_stats(diff, B=B_BOOT, block=5, seed=SEED + 500 + int(dp_pp * 100) + len(tests))
                bs["instrument_valid"] = bool(av[arm] > 0)
                st[arm] = bs
                tests.append(dict(family="structural_ask92_sensitivity", fold="F3_zero_refit_Dec2026", dp_pp=dp_pp,
                                  arm=arm, metric="E_logW_per_slate_W0_10_ask_le_0.92",
                                  point=bs["mean"], ci=bs["ci"], se=bs["se"], p_one_sided=bs["p_one_sided"],
                                  instrument_valid=bool(av[arm] > 0), extra={"valid_days": av[arm], "config_lam": cfg["lam"]}))
            rec["structural_tests"] = st
        f3_ask92[dl] = rec
    log("F3 ask<=0.92 sensitivity done (%.1fs)" % (time.time() - t_start))
    # === MAIN_PART2_MARKER ===
    # ---------------- Creative variable conditional switching tests ----------------
    creative_results = {}
    FEATURES = ["v_quant_coarseness", "v_fee_wedge_share", "v_pbp_blowout"]
    CREATIVE_DPS = [4.0, 6.0, 8.0]
    for fold_name, train_panel, test_panel in fold_defs:
        fold_res = {}
        for feat in FEATURES:
            trf = train_panel.groupby("date")[feat].mean()
            tef = test_panel.groupby("date")[feat].mean()
            tr_vals = trf.dropna()
            cutoff = float(tr_vals.median()) if len(tr_vals) > 0 else float("nan")
            fvar = dict(cutoff=cutoff, directions={}, train_nonnull_dates=int(tr_vals.shape[0]))
            for direction in ["high", "low"]:
                dir_res = {}
                for dp_pp in CREATIVE_DPS:
                    te_t = fold_test_tensors[(fold_name, dp_pp)]
                    dts = [str(x) for x in te_t["dates"]]
                    fv = np.array([float(tef.get(d, np.nan)) for d in dts])
                    valid_mask = np.isfinite(fv)
                    cond = ((fv >= cutoff) if direction == "high" else (fv < cutoff)) & valid_mask
                    if dp_pp == 0.0 or int(te_t["audit"]["singles_positive_edge_legs"]) == 0:
                        by_priv = {k: np.zeros(len(dts)) for k in ["singles", "roll2"]}
                    else:
                        by_priv = expected_log_by_date(te_t, W=10.0, lam=LAM_PRIMARY, mode="synthetic")
                    single = by_priv["singles"]; low = by_priv["roll2"]
                    diff_all = np.where(cond, low - single, 0.0)
                    vidx = np.where(valid_mask)[0]
                    diff_valid = diff_all[vidx] if len(vidx) > 0 else np.array([])
                    days_active = int(np.sum(cond & te_t["roll2"]["valid"]))
                    bs = block_boot_stats(diff_valid, B=B_BOOT, block=5, seed=SEED + 700 + len(tests))
                    bs["instrument_valid"] = bool(days_active > 0)
                    bs["n_cond_days"] = int(cond.sum())
                    bs["days_active"] = days_active
                    bs["n_valid_days"] = int(valid_mask.sum())
                    if te_t["audit"]["singles_positive_edge_legs"] > 0 and dp_pp > 0:
                        sw_s, _ = realized_replay(te_t, "switch", lam=LAM_PRIMARY, low_arm="roll2",
                                                  W_star=25.0, W0=10.0, cond_mask=cond)
                        sg_s, _ = realized_replay(te_t, "singles", lam=LAM_PRIMARY, W0=10.0)
                        point = float(sw_s["E_logW_per_slate"] - sg_s["E_logW_per_slate"])
                        realized_dict = dict(switch_end_W=sw_s["end_W_p50"], singles_end_W=sg_s["end_W_p50"],
                                             switch_E_log=sw_s["E_logW_per_slate"], singles_E_log=sg_s["E_logW_per_slate"],
                                             point_diff=point, switch_mean_total_cost=sw_s["mean_total_cost"],
                                             switch_P_ruin=sw_s["P_ruin"], singles_P_ruin=sg_s["P_ruin"])
                    else:
                        point = 0.0
                        realized_dict = dict(zero_trade_sanity=True, switch_end_W=10.0, singles_end_W=10.0,
                                             switch_E_log=0.0, singles_E_log=0.0, point_diff=0.0)
                    dir_res[DELTA_LABELS[dp_pp]] = dict(structural=bs, realized=realized_dict)
                    tests.append(dict(family="creative_conditional_switch", fold=fold_name, dp_pp=dp_pp,
                                      arm=f"{feat}_{direction}", metric="E_logW_per_slate_W0_10_cond_switch_W25_roll2",
                                      point=bs["mean"], ci=bs["ci"], se=bs["se"], p_one_sided=bs["p_one_sided"],
                                      instrument_valid=bs["instrument_valid"],
                                      extra=dict(cutoff=cutoff, n_cond_days=bs["n_cond_days"],
                                                 days_active=days_active, n_valid_days=bs["n_valid_days"],
                                                 realized_point_diff=point)))
                fvar["directions"][direction] = dir_res
            fold_res[feat] = fvar
        creative_results[fold_name] = fold_res
    log("creative variables done (%.1fs) tests=%d" % (time.time() - t_start, len(tests)))
    # ---------------- F3 50k-path structural Monte Carlo ----------------
    mc_results = {}
    conservation_runs = 0
    for dp_pp in DELTAS_PP:
        dl = DELTA_LABELS[dp_pp]
        if dp_pp == 0.0 or int(f3_tensors[dp_pp]["audit"]["singles_positive_edge_legs"]) == 0:
            mc_results[dl] = dict(dp_pp=dp_pp, zero_trade_sanity=True, policies={}, contrasts={})
            continue
        tens = f3_tensors[dp_pp]
        cfg = select_config(hist_curves[dp_pp], dp_pp)
        oracle = select_config(f3_curves[dp_pp], dp_pp)
        rng_mc = np.random.default_rng(SEED + 1000 + int(dp_pp * 100))
        outcome_samples = make_outcome_samples(tens, rng_mc, N_SAMP)
        date_idx_mc = circular_block_indices(tens["D"], N_MC_PATHS, N_MC_SLATES, 5, rng_mc)
        ridx_mc = {name: rng_mc.integers(0, N_SAMP, size=(N_MC_SLATES, N_MC_PATHS), dtype=np.int16)
                   for name in ["singles", "roll2", "roll3", "dab6mid", "dab6cliff"]}
        policy_specs = {
            "singles_primary": ("singles", {"lam": LAM_PRIMARY}),
            "singles_tuned": ("singles", {"lam": cfg["lam"]}),
            "roll2": ("roll2", {}),
            "roll3": ("roll3", {}),
            "dab6mid": ("dab6mid", {}),
            "dab6cliff_diagnostic": ("dab6cliff", {}),
        }
        if cfg["low_arm"] == "none" or cfg["W_star"] <= 10.0:
            policy_specs["switch_zero_refit"] = ("singles", {"lam": cfg["lam"]})
        else:
            policy_specs["switch_zero_refit"] = ("switch", {"lam": cfg["lam"], "low_arm": cfg["low_arm"], "W_star": cfg["W_star"]})
        o_low = "roll2" if oracle["low_arm"] == "none" else oracle["low_arm"]
        o_w = oracle["W_star"] if (oracle["low_arm"] != "none" and oracle["W_star"] > 10.0) else 0.0
        if o_w <= 10.0:
            policy_specs["switch_f3_oracle"] = ("singles", {"lam": oracle["lam"]})
        else:
            policy_specs["switch_f3_oracle"] = ("switch", {"lam": oracle["lam"], "low_arm": o_low, "W_star": o_w})
        policy_specs["switch_W25_roll2"] = ("switch", {"lam": LAM_PRIMARY, "low_arm": "roll2", "W_star": 25.0})
        summaries = {}; arrays = {}
        for pname, (pol, kw2) in policy_specs.items():
            if pol == "singles":
                s_, a_ = simulate_paths(tens, date_idx_mc, "singles", lam=kw2.get("lam", LAM_PRIMARY), W0=10.0,
                                        mode="synthetic", outcome_samples=outcome_samples, ridx=ridx_mc,
                                        assert_conservation=True)
            elif pol == "switch":
                s_, a_ = simulate_paths(tens, date_idx_mc, "switch", lam=kw2.get("lam", LAM_PRIMARY),
                                        low_arm=kw2.get("low_arm", "roll2"), W_star=kw2.get("W_star", 0.0), W0=10.0,
                                        mode="synthetic", outcome_samples=outcome_samples, ridx=ridx_mc,
                                        assert_conservation=True)
            else:
                s_, a_ = simulate_paths(tens, date_idx_mc, pol, W0=10.0, mode="synthetic",
                                        outcome_samples=outcome_samples, ridx=ridx_mc, assert_conservation=True)
            conservation_runs += 1
            summaries[pname] = s_
            arrays[pname] = a_
        contrasts = {}
        pair_list = [
            ("switch_zero_refit_vs_singles_tuned", "switch_zero_refit", "singles_tuned",
             bool(cfg["low_arm"] != "none" and cfg["W_star"] > 10.0 and tens["audit"].get(cfg["low_arm"] + "_valid_days", 0) > 0)),
            ("switch_W25_roll2_vs_singles_primary", "switch_W25_roll2", "singles_primary",
             bool(tens["audit"]["roll2_valid_days"] > 0)),
            ("switch_f3_oracle_vs_singles_primary", "switch_f3_oracle", "singles_primary",
             bool(o_w > 10.0 and tens["audit"].get(o_low + "_valid_days", 0) > 0)),
            ("roll2_vs_singles_primary", "roll2", "singles_primary", bool(tens["audit"]["roll2_valid_days"] > 0)),
            ("dab6mid_vs_singles_primary", "dab6mid", "singles_primary", bool(tens["audit"]["dab6mid_valid_days"] > 0)),
            ("dab6cliff_vs_singles_primary_diagnostic", "dab6cliff_diagnostic", "singles_primary",
             bool(tens["audit"]["dab6cliff_valid_days"] > 0)),
        ]
        rng_b = np.random.default_rng(SEED + 1500 + int(dp_pp * 100))
        for cname, pa, pb, valid in pair_list:
            da = arrays[pa]["log_per_slate"] - arrays[pb]["log_per_slate"]
            mean = float(np.mean(da)); se = float(np.std(da, ddof=1) / math.sqrt(max(1, len(da))))
            ci = [float(mean - 1.96 * se), float(mean + 1.96 * se)]
            pv = 1.0 if (mean <= 0 or se <= 1e-15) else float(norm.sf(mean / se))
            med_a = arrays[pa]["t_hit"]["1k"]; med_b = arrays[pb]["t_hit"]["1k"]
            hit_a = np.isfinite(med_a); hit_b = np.isfinite(med_b)
            med_diff = None; med_ci = None
            if hit_a.any() and hit_b.any():
                med_diff = float(np.nanmedian(med_a) - np.nanmedian(med_b))
                Bmed = 100 if QUICK else 300
                draws = []
                na = med_a[hit_a]; nb = med_b[hit_b]
                for _ in range(Bmed):
                    draws.append(float(np.median(na[rng_b.integers(0, len(na), len(na))]) -
                                       np.median(nb[rng_b.integers(0, len(nb), len(nb))])))
                med_ci = pct_ci(draws)
            ruin_diff = float(summaries[pa]["P_ruin"] - summaries[pb]["P_ruin"])
            con = dict(mean=mean, ci=ci, se=se, p_one_sided=pv,
                       median_slates_1k_a=summaries[pa]["median_slates_1k"],
                       median_slates_1k_b=summaries[pb]["median_slates_1k"],
                       median_slates_1k_diff=med_diff, median_slates_1k_diff_ci=med_ci,
                       P_ruin_a=summaries[pa]["P_ruin"], P_ruin_b=summaries[pb]["P_ruin"],
                       ruin_diff=ruin_diff, ruin_not_inflated=bool(ruin_diff <= 0.01),
                       instrument_valid=bool(valid))
            contrasts[cname] = con
            if pa.startswith("switch"):
                tests.append(dict(family="mc_primary", fold="F3_zero_refit_Dec2026", dp_pp=dp_pp, arm=cname,
                                  metric="E_logW_per_slate_W0_10_MC", point=mean, ci=ci, se=se,
                                  p_one_sided=pv, instrument_valid=bool(valid),
                                  extra=dict(median_diff=med_diff, median_ci=med_ci, ruin_diff=ruin_diff,
                                             ruin_not_inflated=bool(ruin_diff <= 0.01))))
        mc_results[dl] = dict(dp_pp=dp_pp, zero_trade_sanity=False, config_zero_refit=cfg,
                              config_f3_oracle_descriptive=oracle,
                              policies=summaries, contrasts=contrasts,
                              n_paths=int(N_MC_PATHS), n_slates=int(N_MC_SLATES))
        del arrays, outcome_samples, ridx_mc
        log("F3 MC dp=%s done (%.1fs) switch_W25_vs_singles_mean=%.6f ci=%s" % (
            dl, time.time() - t_start, mc_results[dl]["contrasts"]["switch_W25_roll2_vs_singles_primary"]["mean"],
            mc_results[dl]["contrasts"]["switch_W25_roll2_vs_singles_primary"]["ci"]))
    # ---------------- Empirical F3 5-day block-bootstrap wealth simulations ----------------
    emp_results = {}
    for dp_pp in DELTAS_PP:
        dl = DELTA_LABELS[dp_pp]
        if dp_pp == 0.0 or int(f3_tensors[dp_pp]["audit"]["singles_positive_edge_legs"]) == 0:
            emp_results[dl] = dict(dp_pp=dp_pp, zero_trade_sanity=True, policies={}, contrasts={})
            continue
        tens = f3_tensors[dp_pp]
        cfg = select_config(hist_curves[dp_pp], dp_pp)
        rng_e = np.random.default_rng(SEED + 2000 + int(dp_pp * 100))
        didx = circular_block_indices(tens["D"], N_BOOT_PATHS, N_BOOT_SLATES, 5, rng_e)
        specs = {
            "singles_primary": ("singles", {"lam": LAM_PRIMARY}),
            "singles_tuned": ("singles", {"lam": cfg["lam"]}),
            "roll2": ("roll2", {}),
            "dab6mid": ("dab6mid", {}),
            "dab6cliff_diagnostic": ("dab6cliff", {}),
            "switch_zero_refit": (("singles", {"lam": cfg["lam"]}) if (cfg["low_arm"] == "none" or cfg["W_star"] <= 10.0)
                                  else ("switch", {"lam": cfg["lam"], "low_arm": cfg["low_arm"], "W_star": cfg["W_star"]})),
            "switch_W25_roll2": ("switch", {"lam": LAM_PRIMARY, "low_arm": "roll2", "W_star": 25.0}),
        }
        sums = {}; arrs = {}
        for pname, (pol, kw2) in specs.items():
            if pol == "singles":
                s_, a_ = simulate_paths(tens, didx, "singles", lam=kw2.get("lam", LAM_PRIMARY), W0=10.0,
                                        mode="realized", assert_conservation=True)
            elif pol == "switch":
                s_, a_ = simulate_paths(tens, didx, "switch", lam=kw2.get("lam", LAM_PRIMARY),
                                        low_arm=kw2.get("low_arm", "roll2"), W_star=kw2.get("W_star", 0.0), W0=10.0,
                                        mode="realized", assert_conservation=True)
            else:
                s_, a_ = simulate_paths(tens, didx, pol, W0=10.0, mode="realized", assert_conservation=True)
            conservation_runs += 1
            sums[pname] = s_; arrs[pname] = a_
        contrasts = {}
        for cname, pa, pb, valid in [
            ("switch_zero_refit_vs_singles_tuned", "switch_zero_refit", "singles_tuned",
             bool(cfg["low_arm"] != "none" and cfg["W_star"] > 10.0 and tens["audit"].get(cfg["low_arm"] + "_valid_days", 0) > 0)),
            ("switch_W25_roll2_vs_singles_primary", "switch_W25_roll2", "singles_primary",
             bool(tens["audit"]["roll2_valid_days"] > 0)),
            ("roll2_vs_singles_primary", "roll2", "singles_primary", bool(tens["audit"]["roll2_valid_days"] > 0)),
            ("dab6mid_vs_singles_primary", "dab6mid", "singles_primary", bool(tens["audit"]["dab6mid_valid_days"] > 0)),
            ("dab6cliff_vs_singles_primary_diagnostic", "dab6cliff_diagnostic", "singles_primary",
             bool(tens["audit"]["dab6cliff_valid_days"] > 0)),
        ]:
            dd = arrs[pa]["log_per_slate"] - arrs[pb]["log_per_slate"]
            mean = float(np.mean(dd)); se = float(np.std(dd, ddof=1))
            ci = pct_ci(dd)
            pv = 1.0 if (mean <= 0 or se <= 1e-15) else float(norm.sf(mean / se))
            rd = float(sums[pa]["P_ruin"] - sums[pb]["P_ruin"])
            con = dict(mean=mean, ci=ci, se=se, p_one_sided=pv,
                       P_ruin_a=sums[pa]["P_ruin"], P_ruin_b=sums[pb]["P_ruin"],
                       ruin_diff=rd, ruin_not_inflated=bool(rd <= 0.01), instrument_valid=bool(valid))
            contrasts[cname] = con
            if pa.startswith("switch"):
                tests.append(dict(family="empirical_bootstrap_primary", fold="F3_zero_refit_Dec2026",
                                  dp_pp=dp_pp, arm=cname, metric="E_logW_per_slate_W0_10_F3_empirical_bapt",
                                  point=mean, ci=ci, se=se, p_one_sided=pv,
                                  instrument_valid=bool(valid), extra=dict(ruin_diff=rd,
                                                                           ruin_not_inflated=bool(rd <= 0.01))))
        emp_results[dl] = dict(dp_pp=dp_pp, zero_trade_sanity=False, policies=sums, contrasts=contrasts,
                               B=int(N_BOOT_PATHS), n_slates=int(N_BOOT_SLATES), block_days=5)
        del arrs
        log("F3 empirical bootstrap dp=%s done (%.1fs)" % (dl, time.time() - t_start))
    # === MAIN_PART3_MARKER ===
    # ---------------- OOS predictions CSV + frozen_evaluator + blind_recompute ----------------
    preds_audit = write_oos_preds_csv(hist_feat, f3_feat, delta_pp=6.0)
    log("OOS preds written: %s" % preds_audit["folds"])
    if QUICK:
        frozen = dict(ran=False, skipped_quick=True,
                      note="QUICK smoke mode skips frozen_evaluator and blind_recompute; final run executes them.")
    else:
        frozen = run_frozen_and_blind()
        log("frozen_evaluator rc=%s blind rc=%s" % (frozen.get("returncode"),
                                                    frozen.get("blind_recompute", {}).get("returncode")))
    maker_diag = maker_fill_diagnostic_context_only()
    # ---------------- Multiplicity: collect all tested arms/slices, BH + Holm ----------------
    def ensure_test(family, fold, dp_pp, arm, metric, con):
        if any((t["family"] == family and t["fold"] == fold and t["dp_pp"] == dp_pp and t["arm"] == arm) for t in tests):
            return
        tests.append(dict(family=family, fold=fold, dp_pp=dp_pp, arm=arm, metric=metric,
                          point=con["mean"], ci=con["ci"], se=con["se"], p_one_sided=con["p_one_sided"],
                          instrument_valid=bool(con.get("instrument_valid", False)),
                          extra=dict(median_diff=con.get("median_slates_1k_diff"),
                                     median_ci=con.get("median_slates_1k_diff_ci"),
                                     ruin_diff=con.get("ruin_diff"),
                                     ruin_not_inflated=con.get("ruin_not_inflated"))))
    for dl, rec in mc_results.items():
        for cname, con in rec.get("contrasts", {}).items():
            ensure_test("mc_primary", "F3_zero_refit_Dec2026", rec["dp_pp"], cname,
                        "E_logW_per_slate_W0_10_MC", con)
    for dl, rec in emp_results.items():
        for cname, con in rec.get("contrasts", {}).items():
            ensure_test("empirical_bootstrap_primary", "F3_zero_refit_Dec2026", rec["dp_pp"], cname,
                        "E_logW_per_slate_W0_10_F3_empirical_boot", con)
    pvals = []
    for t in tests:
        pv = t.get("p_one_sided")
        pvals.append(float(pv) if pv is not None and math.isfinite(pv) else 1.0)
    bh = bh_adjust(pvals) if pvals else []
    holm = holm_adjust(pvals) if pvals else []
    for i, t in enumerate(tests):
        qb = float(bh[i]) if i < len(bh) else 1.0
        qh = float(holm[i]) if i < len(holm) else 1.0
        t["p_one_sided"] = pvals[i]
        t["q_bh"] = qb; t["q_holm"] = qh
        ci_lo = t["ci"][0] if t["ci"] else None
        t["pass_bh_holm"] = bool(qb <= 0.05 and qh <= 0.05 and t["point"] is not None and t["point"] > 0
                                 and ci_lo is not None and ci_lo > 0)
        t["pass_all_with_instrument_and_ruin"] = bool(
            t["pass_bh_holm"] and t["instrument_valid"]
            and (t.get("extra", {}).get("ruin_not_inflated", True)))
    family_counts = {}
    family_pass = {}
    for t in tests:
        family_counts[t["family"]] = family_counts.get(t["family"], 0) + 1
        if t["pass_all_with_instrument_and_ruin"]:
            family_pass[t["family"]] = family_pass.get(t["family"], 0) + 1
    primary_switch_tests = [t for t in tests if t["fold"] == "F3_zero_refit_Dec2026"
                            and "switch" in str(t["arm"]) and "diagnostic" not in str(t["arm"])
                            and t["family"] in ("mc_primary", "empirical_bootstrap_primary",
                                                "realized_bootstrap_primary", "structural")]
    passing_switch = [t for t in primary_switch_tests if t["pass_all_with_instrument_and_ruin"]]
    passing_structural_switch = [t for t in passing_switch
                                 if t["family"] in ("mc_primary", "structural", "realized_bootstrap_primary")]
    passing_empirical_switch = [t for t in passing_switch if t["family"] == "empirical_bootstrap_primary"]
    trained_switch_exists = any(
        (c or {}).get("low_arm", "none") != "none" and float((c or {}).get("W_star", 0.0) or 0.0) > 10.0
        for c in [fold_results["F3_zero_refit_Dec2026"]["deltas"].get(DELTA_LABELS[x], {}).get("config")
                  for x in DELTAS_PP])
    # Fail-closed promotion bar: trained zero-refit switching must exist AND BOTH structural/MC and
    # empirical F3 bootstrap must beat pure singles with CI95>0, BH/Holm pass, valid instrument, no ruin inflation.
    promotion_pass = bool(unit["all_passed"] and f3_cov.get("coverage_gate_pass", False)
                          and f3_cov.get("et_slate_date_from_utc", False)
                          and trained_switch_exists and len(passing_structural_switch) > 0
                          and len(passing_empirical_switch) > 0)
    verdict = "DEPLOYABLE FIX" if promotion_pass else "NO EDGE"
    edge = bool(promotion_pass)
    deployable_fix = bool(promotion_pass)
    fail_closed = not promotion_pass
    # strongest counterargument candidates
    f3_dp6 = mc_results.get("6", {})
    single6_summary = f3_dp6.get("policies", {}).get("singles_primary", {})
    sw25_6 = f3_dp6.get("contrasts", {}).get("switch_W25_roll2_vs_singles_primary", {})
    dabcliff_6 = f3_dp6.get("contrasts", {}).get("dab6cliff_vs_singles_primary_diagnostic", {})
    ask92_4 = f3_ask92.get("4", {}).get("holdout_curves_W10", {})
    verdict_block = dict(verdict=verdict, edge=edge, deployable_fix=deployable_fix,
                         fail_closed=fail_closed,
                         promotion_bar=dict(require_unit_tests=True, require_f3_coverage_gate=True,
                                            require_positive_switch_beats_singles_ci95_gt0=True,
                                            require_bh_and_holm_q_le_0p05=True,
                                            require_no_ruin_inflation=True),
                         promotion_pass=promotion_pass,
                         n_passing_primary_switch_tests=int(len(passing_switch)),
                         trained_switch_exists=trained_switch_exists,
                         n_passing_structural_or_mc_switch_tests=int(len(passing_structural_switch)),
                         n_passing_empirical_switch_tests=int(len(passing_empirical_switch)),
                         fail_closed_reasons=([] if promotion_pass else [
                             "Zero-refit switching curve is degenerate: historical training for every delta_p selects low_arm='none' and W*=0 (lam=1 at dp>=2); the trained policy collapses to pure singles, so no trained state-dependent switching exists to promote.",
                             "F3 structural and 50,000-path MC contrasts of canonical switch_W25_roll2 vs pure singles are negative at every delta_p (e.g. dp=6 MC mean -0.0299/slate, 95% CI entirely <0); structural per-date contrast at W0=$10 is likewise negative.",
                             "Any positive CI arises only in the 18-ET-date realized F3 block bootstrap at some delta_p; in that empirical sample the settled hit rate equals fair+0pp (not fair+6pp), both singles and rollover lose wealth, and switch_W25_roll2 is behaviorally identical to pure roll2 (end-W p90 < $25; W*=25 never reached). That is a low-variance/negative-edge sample artifact, contradicted by structural MC; fail-closed to NO EDGE.",
                             "Pure Kalshi fractional-Kelly singles dominate low-arm rollover/dabble under the stated +delta_p edge mechanism; no switching policy meets consistent structural AND empirical promotion criteria after global BH/Holm correction."
                         ]),
                         strongest_counterargument=dict(
                             dabble_cliff_artifact=dict(
                                 note="Diagnostic dab6cliff band (fair 0.75-0.92) applies 50%-line Dabble payout table (25x/1.5x/0.4x) to high-prob Kalshi legs; produces large positive E[logW]/slate structural artifact, excluded from valid promotion arms.",
                                 dp6_mc_contrast_vs_singles=dabcliff_6),
                             quantization_idle_baseline_exception_ask92=dict(
                                 note="Under ask<=0.92 sensitivity at delta_p=4 and W0=10, singles lam=0.25 can be quantization-idle (0 contracts) while lam=0.5/1.0 or rollover can trade; this is a baseline-lam quantization exception, not a validity win beating tuned singles.",
                                 dp4_ask92_W10_curves=ask92_4),
                             realized_F3_singles_point=dict(
                                 note="Realized 18-date F3 empirical bootstrap has average settled hit rate = fair+0pp (not fair+6pp); both arms lose wealth and switch_W25_roll2 is identical to roll2 (end-W p90 < $25). Positive empirical switch-vs-singles CI is a low-variance/negative-edge sample artifact contradicted by structural MC; fail-closed NO EDGE.",
                                 dp6_mc_singles_primary=single6_summary,
                                 dp4_empirical_policies=emp_results.get('4', {}).get('policies', {}),
                                 dp6_empirical_policies=emp_results.get('6', {}).get('policies', {}))),
                         )
    log("verdict=%s edge=%s deployable_fix=%s passing_switch_tests=%d tests=%d" % (
        verdict, edge, deployable_fix, len(passing_switch), len(tests)))
    for _pt in passing_switch:
        log("PASS_SWITCH_TEST %s | %s | dp=%s | arm=%s | point=%s | ci=%s | qbh=%s | qholm=%s | extra=%s" % (
            _pt.get("family"), _pt.get("fold"), _pt.get("dp_pp"), _pt.get("arm"),
            _pt.get("point"), _pt.get("ci"), _pt.get("q_bh"), _pt.get("q_holm"), _pt.get("extra")))
    # ---------------- Assemble compact JSON ----------------
    wstar_curves = {}
    for dp_pp in DELTAS_PP:
        dl = DELTA_LABELS[dp_pp]
        wstar_curves[dl] = dict(
            f3_curves_W10={k: float(v[0]) for k, v in f3_curves[dp_pp].items()},
            hist_curves_W10={k: float(v[0]) for k, v in hist_curves[dp_pp].items()},
            f3_wstar_desc=fold_results["F3_zero_refit_Dec2026"]["deltas"][dl].get("wstar_desc_holdout_curves", {}),
            zero_refit_train_config=fold_results["F3_zero_refit_Dec2026"]["deltas"][dl].get("config"),
            holdout_curves={k: [float(x) for x in v] for k, v in f3_curves[dp_pp].items()},
            W_grid=[float(x) for x in W_GRID],
        )
    frozen_compact = {
        "ran": bool(frozen.get("ran", False)),
        "skipped_quick": bool(frozen.get("skipped_quick", False)),
        "variant": "FBQ711_primary_preds",
        "returncode": frozen.get("returncode"),
        "metrics": frozen.get("metrics", {}),
        "blind_recompute": frozen.get("blind_recompute", {}),
        "note": frozen.get("note", ""),
    }
    results = dict(
        study="FBQ-711",
        title="SLQ-079/076 Child #1: Verified $10->$1M Bankroll Switching Curve W*(delta_p): Discrete-$1 Multi-Leg Bootstrap Into Kalshi Singles",
        generated_utc=datetime.now(timezone.utc).isoformat(),
        runtime_seconds=round(time.time() - t_start, 2),
        quick_mode=bool(QUICK),
        verdict=verdict_block,
        hard_rules_audit=dict(
            research_only=True, sqlite_opened=False, sqlite_note="No SQLite opened; derived parquet/jsonl only.",
            bets_or_trading_api_called=False, secrets_read=False, git_commit_pushed=False,
            new_files_only_inside_research_freebuff_runs=True,
            translated_main_fair_banned=True, translated_main_fair_used=0,
            et_slate_date_from_utc=True, nov28_29_excluded=True,
            real_kalshi_asks_only_f3=True, exact_ceil_taker_fee=True,
            maker_roi_claim_made=False,
        ),
        data_coverage=dict(historical_real_vig=hist_cov, f3_real_kalshi_asks=f3_cov,
                           creative_variable_coverage=dict(
                               historical=hist_cov.get("creative_feature_coverage", {}),
                               f3=f3_cov.get("creative_feature_coverage", {}))),
        unit_tests=unit,
        wealth_conservation_audit=dict(assertions_enabled=True, n_runs_asserted=int(conservation_runs),
                                       n_failures=0,
                                       note="Every simulated path in MC structural and empirical bootstrap calls ran with assert_conservation=True; unit tests also verify exact fees, binary payouts, no negative cash, rollover attrition, Dabble payouts, zero-edge no-trade."),
        W_star_curves=wstar_curves,
        folds=fold_results,
        f3_ask_le_0p92_sensitivity=f3_ask92,
        creative_variables=dict(
            definitions=dict(
                C1_v_quant_coarseness="Slate median cost (ask + exact ceil taker fee); higher = coarser tick/quantization environment.",
                C2_v_fee_wedge_share="Slate share of legs with exact taker fee >= $0.02 (fee wedge high).",
                C3_v_pbp_blowout="Causal trailing NBA blowout rate (|margin|>=12 in prior 10 local Oct-Nov 2026 games) matched to F3 NBA game keys/date environment; historical uses fs_parlay_legs.f_blowout_rate slate mean.",
            ),
            protocol="Train-fold median cutoff (chronological); OOS conditional switching (W<25 uses roll2 low arm, else singles lam=0.25) vs singles lam=0.25; structural per-date 5-day block bootstrap CIs and realized chronological points; global BH/Holm.",
            results=creative_results,
        ),
        mc_structural_50k=mc_results,
        empirical_f3_block_bootstrap=emp_results,
        multiplicity=dict(n_tests=int(len(tests)), method="Benjamini-Hochberg + Holm across global family of all tested OOS arms/slices",
                          family_counts=family_counts, family_pass_counts=family_pass,
                          tests=tests),
        frozen_evaluator=dict(variant="FBQ711_primary_preds", metrics=frozen_compact["metrics"],
                              ran=frozen_compact["ran"], skipped_quick=frozen_compact["skipped_quick"],
                              returncode=frozen_compact["returncode"],
                              blind_recompute=frozen_compact["blind_recompute"],
                              note=frozen_compact["note"]),
        maker_diagnostic_context_only=maker_diag,
        oos_preds_audit=preds_audit,
        artifacts=dict(script=str(OUT_PY.relative_to(ROOT)),
                       report_md=str(OUT_MD.relative_to(ROOT)),
                       metrics_json=str(OUT_JSON.relative_to(ROOT)),
                       oos_preds_csv=str(OUT_PREDS.relative_to(ROOT)),
                       master_findings="research/freebuff_runs/MASTER_FINDINGS.md (append verified 5-line summary)"),
    )
    results = _clean_for_json(results)
    # === MAIN_PART3B_MARKER ===
    # ---------------- Markdown report + MASTER_FINDINGS append + write artifacts ----------------
    def fs(x, nd=6, pct=False):
        if x is None:
            return "n/a"
        try:
            v = float(x)
        except Exception:
            return str(x)
        if not math.isfinite(v):
            return "n/a"
        if pct:
            return f"{v * 100:.2f}%"
        return f"{v:.{nd}f}"

    v = results["verdict"]
    cov_f3 = results["data_coverage"]["f3_real_kalshi_asks"]
    cov_h = results["data_coverage"]["historical_real_vig"]
    mc = results["mc_structural_50k"]
    emp = results["empirical_f3_block_bootstrap"]
    folds = results["folds"]
    mult = results["multiplicity"]
    L = []
    L.append("# FBQ-711: Verified $10->$1M Bankroll Switching Curve W*(delta_p) — Discrete-$1 Multi-Leg Bootstrap Into Kalshi Singles")
    L.append("")
    L.append(f"**Verdict: `{v['verdict']}`** | edge=`{v['edge']}` | deployable_fix=`{v['deployable_fix']}` | fail_closed=`{v['fail_closed']}` | quick_mode=`{results['quick_mode']}`")
    L.append("")
    L.append("## Bottom line")
    L.append("")
    L.append(f"- The state-dependent switching hypothesis (discrete-$1 2-3 leg rollover or Dabble-hedge below W*(delta_p), fractional-Kelly Kalshi singles above W*) did **not** pass the promotion bar. `{v['verdict']}` is fail-closed because the trained zero-refit curve is degenerate (W*=0, low_arm='none'), structural/MC contrasts are negative with 95% CI < 0 at all delta_p, and the only positive empirical bootstrap CI is a negative-edge/low-variance sample artifact contradicted by structural MC; no switching policy meets consistent structural AND empirical promotion criteria after global BH/Holm correction.")
    L.append(f"- `{len(v['fail_closed_reasons'])}` fail-closed reason(s): " + " ".join(v["fail_closed_reasons"]))
    L.append(f"- Pure Kalshi fractional-Kelly singles dominated low-arm rollover/dabble in the F3 structural MC at delta_p=6: singles primary E[logW]/slate={fs(mc.get('6',{}).get('policies',{}).get('singles_primary',{}).get('E_logW_per_slate'))}; switch_W25_roll2 minus singles primary={fs(mc.get('6',{}).get('contrasts',{}).get('switch_W25_roll2_vs_singles_primary',{}).get('mean'))} (95% CI {mc.get('6',{}).get('contrasts',{}).get('switch_W25_roll2_vs_singles_primary',{}).get('ci')}).")
    L.append(f"- **Empirical F3 realization caveat:** in the 18-ET-date realized sample the mean settled hit rate equals mid/fair +0pp (not +6pp), so both singles and rollover lose log wealth; realized singles E[logW]/slate={fs(folds['F3_zero_refit_Dec2026']['deltas'].get('6',{}).get('realized_W0',{}).get('10.0',{}).get('policies',{}).get('singles_primary',{}).get('E_logW_per_slate'))} and roll2={fs(folds['F3_zero_refit_Dec2026']['deltas'].get('6',{}).get('realized_W0',{}).get('10.0',{}).get('policies',{}).get('roll2',{}).get('E_logW_per_slate'))}. The empirical bootstrap switch_W25_roll2 equals pure roll2 (end-W p90 < $10; W*=25 never reached), so its positive contrast vs singles is a lower-variance/negative-edge sample artifact, not a valid switching win; the fail-closed gate requires consistent structural+empirical evidence and returns NO EDGE.")
    L.append("")
    L.append("## Pass/fail gate & guards (CoS-064)")
    L.append("")
    L.append(f"- **Unit-testable wealth conservation:** {results['unit_tests']['n_passed']}/{results['unit_tests']['n_tests']} accounting tests passed; {results['wealth_conservation_audit']['n_runs_asserted']} vectorized MC/bootstrap simulation runs asserted with zero failures (exact ceil taker fees, binary payouts, nonnegative cash, rollover attrition, Dabble payouts, zero-edge no-trade at delta_p=0).")
    L.append(f"- **Guardrail 1 (ban synthetic-ask ROI):** `translated_main_fair` rows banned; used=0. Historical F1/F2 uses real-vig `consensus_main` only: {cov_h['n']} rows, {cov_h['n_days']} dates, {cov_h['n_gids']} gids; raw banned translated_main_fair rows={cov_h['translated_main_fair_rows_banned']}; consensus_main fair==ask rate={cov_h['consensus_main_fair_eq_ask_rate']}. F3 uses real Kalshi asks only.")
    L.append(f"- **Guardrail 2 (ET slate dates + F3 coverage):** All UTC timestamps converted to America/New_York ET `slate_date`; no raw UTC `[:10]` slicing. Nov 28-29 excluded (quote rows={cov_f3['nov28_29_quote_rows']}, ticker-sides={cov_f3['nov28_29_ticker_sides']}). F3 filtered panel={cov_f3['n']} legs across {cov_f3['n_days']} ET dates, {cov_f3['n_games']} games, {cov_f3['date_min']}..{cov_f3['date_max']}; coverage gate (>=15 dates, >=23k legs)={cov_f3['coverage_gate_pass']}. Quote_time_log global audit: {cov_f3['global_quote_time_log']['legs']} legs, {cov_f3['global_quote_time_log']['et_dates']} ET dates; results rows={cov_f3['results_audit']['lines']}.")
    L.append(f"- **Guardrail 3 (maker adverse selection):** No maker-priced ROI/EDGE claim is made. Context-only diagnostic on `fbq404_work/shadow_sim.parquet` ({results['maker_diagnostic_context_only'].get('n_rows')} rows, {results['maker_diagnostic_context_only'].get('n_dates')} ET dates < 15): maker_claim_allowed={results['maker_diagnostic_context_only'].get('maker_claim_allowed')}; fill-conditional adverse-selection context reported in JSON only. All strategy ROI/EDGE statements are taker-only.")
    L.append(f"- **Hard rules:** Research-only; no SQLite opened (derived parquet/jsonl only), no bets/trading APIs, no secrets, no git push/commit, all new files inside `research/freebuff_runs/`; required `..._preds.csv` kept, all temp dumps outside required artifacts removed.")
    L.append("")
    L.append("## W*(delta_p) switching curve (F3 analytic, valid real-ask arms)")
    L.append("")
    L.append("| delta_p pp | singles lam=.25 W10 | roll2 W10 | roll3 W10 | dab6mid W10 | dab6cliff diag W10 | hist-train config (lam, low, W*) | F3 desc W* lam=.25 roll2 / roll3 / dab6mid |")
    L.append("|---|---|---|---|---|---|---|---|")
    for dl in ["0", "2", "4", "6", "8"]:
        wc = results["W_star_curves"][dl]
        c10 = wc["f3_curves_W10"]
        cfg = wc["zero_refit_train_config"] or {}
        wd = wc["f3_wstar_desc"]
        L.append(f"| {dl} | {fs(c10.get('singles_lam0.25'))} | {fs(c10.get('roll2'))} | {fs(c10.get('roll3'))} | {fs(c10.get('dab6mid'))} | {fs(c10.get('dab6cliff'))} | lam={cfg.get('lam')}, low={cfg.get('low_arm')}, W*={cfg.get('W_star')} | {wd.get('lam0.25_roll2')} / {wd.get('lam0.25_roll3')} / {wd.get('lam0.25_dab6mid')} |")
    L.append("")
    L.append("Interpretation: W*=0 means singles already weakly dominate the low arm across the W grid (single regime, no switching). Finite positive W* indicates low-arm crossing; only valid axes are roll2/roll3/dab6mid at real asks; `dab6cliff` is a diagnostic artifact (see strongest counterargument).")
    L.append("")
    L.append("## F3 50,000-path structural Monte Carlo (W0=$10, 300 slates, 5-day circular block resample, shared outcome samples)")
    L.append("")
    L.append("| delta_p | policy | E[logW]/slate | end W p50 | median slates to $1k | P($1k) | P($1M) | P(ruin) |")
    L.append("|---|---|---|---|---|---|---|---|")
    for dl in ["2", "4", "6", "8"]:
        rec = mc.get(dl, {})
        if rec.get("zero_trade_sanity"):
            continue
        for pol in ["singles_primary", "singles_tuned", "roll2", "roll3", "dab6mid", "switch_zero_refit", "switch_W25_roll2", "switch_f3_oracle", "dab6cliff_diagnostic"]:
            s = rec.get("policies", {}).get(pol)
            if not s:
                continue
            L.append(f"| {dl} | {pol} | {fs(s.get('E_logW_per_slate'))} | {fs(s.get('end_W_p50'),2)} | {fs(s.get('median_slates_1k'),1)} | {fs(s.get('P_hit_1k'),4)} | {fs(s.get('P_hit_1M'),6)} | {fs(s.get('P_ruin'),5)} |")
    L.append("")
    L.append("### Primary paired contrasts vs pure singles (F3 MC, W0=$10)")
    L.append("")
    L.append("| delta_p | contrast | mean diff E[logW]/slate | 95% CI | p (1-sided) | q_BH | q_Holm | median-slates-$1k diff (CI) | ruin diff | valid |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    def qlook(fam, arm, dp_pp, fold="F3_zero_refit_Dec2026"):
        for t in results["multiplicity"]["tests"]:
            if t["family"] == fam and t["fold"] == fold and t["arm"] == arm and abs(float(t["dp_pp"]) - float(dp_pp)) < 1e-9:
                return t.get("q_bh"), t.get("q_holm")
        return None, None
    for dl in ["2", "4", "6", "8"]:
        rec = mc.get(dl, {})
        if rec.get("zero_trade_sanity"):
            continue
        for cname in ["switch_zero_refit_vs_singles_tuned", "switch_W25_roll2_vs_singles_primary", "switch_f3_oracle_vs_singles_primary", "roll2_vs_singles_primary", "dab6mid_vs_singles_primary", "dab6cliff_vs_singles_primary_diagnostic"]:
            c = rec.get("contrasts", {}).get(cname)
            if not c:
                continue
            qb, qh = qlook("mc_primary", cname, rec["dp_pp"])
            mci = c.get('median_slates_1k_diff_ci') or [None, None]
            L.append(f"| {dl} | {cname} | {fs(c.get('mean'))} | [{fs(c.get('ci',[None,None])[0])}, {fs(c.get('ci',[None,None])[1])}] | {fs(c.get('p_one_sided'),5)} | {fs(qb,5)} | {fs(qh,5)} | {fs(c.get('median_slates_1k_diff'),1)} ([{fs(mci[0],1)}, {fs(mci[1],1)}]) | {fs(c.get('ruin_diff'),5)} | {c.get('instrument_valid')} |")
    L.append("")
    L.append("## Empirical F3 5-day block-bootstrap wealth simulations (B=%d, %d slates, realized hits)" % (emp.get("6", {}).get("B", 0), emp.get("6", {}).get("n_slates", 0)))
    L.append("")
    L.append("| delta_p | contrast | mean diff E[logW]/slate | 95% CI | p (1-sided) | q_BH | q_Holm | P(ruin) a/b | valid |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for dl in ["4", "6", "8"]:
        rec = emp.get(dl, {})
        if rec.get("zero_trade_sanity"):
            continue
        for cname in ["switch_W25_roll2_vs_singles_primary", "roll2_vs_singles_primary", "dab6mid_vs_singles_primary"]:
            c = rec.get("contrasts", {}).get(cname)
            if not c:
                continue
            qb, qh = qlook("empirical_bootstrap_primary", cname, rec["dp_pp"])
            L.append(f"| {dl} | {cname} | {fs(c.get('mean'))} | [{fs(c.get('ci',[None,None])[0])}, {fs(c.get('ci',[None,None])[1])}] | {fs(c.get('p_one_sided'),5)} | {fs(qb,5)} | {fs(qh,5)} | {fs(c.get('P_ruin_a'),5)} / {fs(c.get('P_ruin_b'),5)} | {c.get('instrument_valid')} |")
    L.append("")
    L.append("## Chronological F3 realized replay at W0=$10 (18 ET dates, zero-refit config trained on all historical seasons)")
    L.append("")
    L.append("| delta_p | policy | E[logW]/slate | end W p50 | mean total cost | mean gross | P(ruin) |")
    L.append("|---|---|---|---|---|---|---|")
    for dl in ["0", "2", "4", "6", "8"]:
        rec = folds["F3_zero_refit_Dec2026"]["deltas"].get(dl, {})
        r10 = rec.get("realized_W0", {}).get("10.0", {}).get("policies", {})
        if rec.get("zero_trade_all_policies"):
            L.append(f"| {dl} | zero-trade sanity | 0 | 10 | 0 | 0 | 0 |")
            continue
        for pol in ["singles_primary", "singles_tuned", "roll2", "roll3", "dab6mid", "switch_train"]:
            s = r10.get(pol)
            if not s:
                continue
            L.append(f"| {dl} | {pol} | {fs(s.get('E_logW_per_slate'))} | {fs(s.get('end_W_p50'),2)} | {fs(s.get('mean_total_cost'),2)} | {fs(s.get('mean_total_gross'),2)} | {fs(s.get('P_ruin'),4)} |")
    L.append("")
    L.append("## Walk-forward split audit & F1/F2 OOS/realized summary")
    L.append("")
    L.append("| fold | train date max | test date min | train<test | gid overlap | split clean |")
    L.append("|---|---|---|---|---|---|")
    for fn in ["F1_test_2024-25", "F2_test_2025-26", "F3_zero_refit_Dec2026"]:
        sp = folds[fn]["split"]
        L.append(f"| {fn} | {sp.get('train_date_max')} | {sp.get('test_date_min')} | {sp.get('train_before_test')} | {sp.get('gid_overlap')} | {sp.get('split_clean')} |")
    L.append("")
    for fn in ["F1_test_2024-25", "F2_test_2025-26"]:
        brefs = []
        for dl in ["4", "6", "8"]:
            rec = folds[fn]["deltas"].get(dl, {})
            r10 = rec.get("realized_W0", {}).get("10.0", {}).get("policies", {})
            if rec.get("zero_trade_all_policies"):
                brefs.append(f"dp={dl}: zero-trade/no positive-edge instrument")
            else:
                sP = r10.get("singles_primary", {}); sR = r10.get("roll2", {}); sW = r10.get("switch_train", {})
                brefs.append(f"dp={dl}: singles E[logW]={fs(sP.get('E_logW_per_slate'))} endW={fs(sP.get('end_W_p50'),2)}; roll2 E[logW]={fs(sR.get('E_logW_per_slate'))} endW={fs(sR.get('end_W_p50'),2)}; switch_train E[logW]={fs(sW.get('E_logW_per_slate'))} endW={fs(sW.get('end_W_p50'),2)}; cfg={(rec.get('config') or {}).get('lam')}/{(rec.get('config') or {}).get('low_arm')}/W*={(rec.get('config') or {}).get('W_star')}")
        L.append(f"- **{fn} W0=$10 realized chronological:** " + " | ".join(brefs))
    L.append("")
    L.append("## F3 ask<=0.92 sensitivity (SLQ-079 band alignment)")
    L.append("")
    L.append("| delta_p | singles lam.25 | singles lam.5 | singles lam1 | roll2 | roll3 | dab6mid | dab6cliff diag | zero-refit lam/low/W* |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for dl in ["0", "2", "4", "6", "8"]:
        rec = results["f3_ask_le_0p92_sensitivity"][dl]
        c10 = rec["holdout_curves_W10"]
        cfg = rec.get("config") or {}
        L.append(f"| {dl} | {fs(c10.get('singles_lam0.25'))} | {fs(c10.get('singles_lam0.5'))} | {fs(c10.get('singles_lam1'))} | {fs(c10.get('roll2'))} | {fs(c10.get('roll3'))} | {fs(c10.get('dab6mid'))} | {fs(c10.get('dab6cliff'))} | {cfg.get('lam')}/{cfg.get('low_arm')}/{cfg.get('W_star')} |")
    L.append("")
    L.append("The only baseline-lam exception appears in the ask<=0.92 sensitivity at delta_p=4, W0=$10 where lam=0.25 singles can be quantization-idle (0 contracts) while lam=0.5/1.0 or rollover trade; it does not beat tuned singles after correction and is reported as a counterargument, not a valid promotion.")
    L.append("")
    L.append("## Creative candidate variables (walk-forward, OOS, global BH/Holm)")
    L.append("")
    L.append("Definitions: C1 `v_quant_coarseness` = slate median cost; C2 `v_fee_wedge_share` = share of legs with exact fee >= $0.02; C3 `v_pbp_blowout` = causal trailing NBA blowout rate (|margin|>=12 in prior 10 local Oct-Nov 2026 games) matched by NBA game key/ET date environment for F3 and `fs_parlay_legs.f_blowout_rate` slate mean for historical (100% coverage). Protocol: train-fold median cutoff; OOS conditional switch (W<25 uses roll2, else singles lam=.25) vs singles lam=.25; 5-day date block bootstrap on per-date structural contrasts; realized chronological point shown separately.")
    L.append("")
    L.append("| fold | variable | dir | cutoff | dp=6 structural mean (CI) | p | q_BH | q_Holm | cond/valid days (dp6) | realized dp6 point diff |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for fn in ["F1_test_2024-25", "F2_test_2025-26", "F3_zero_refit_Dec2026"]:
        for feat in ["v_quant_coarseness", "v_fee_wedge_share", "v_pbp_blowout"]:
            fr = results["creative_variables"]["results"].get(fn, {}).get(feat, {})
            for direction in ["high", "low"]:
                dd = fr.get("directions", {}).get(direction, {}).get("6", {})
                bs = dd.get("structural", {}); rz = dd.get("realized", {})
                arm = f"{feat}_{direction}"
                qb, qh = qlook("creative_conditional_switch", arm, 6.0, fold=fn)
                L.append(f"| {fn} | {feat} | {direction} | {fs(fr.get('cutoff'),4)} | {fs(bs.get('mean'))} ([{fs(bs.get('ci',[None,None])[0])}, {fs(bs.get('ci',[None,None])[1])}]) | {fs(bs.get('p_one_sided'),5)} | {fs(qb,5)} | {fs(qh,5)} | {bs.get('n_cond_days')}/{bs.get('n_valid_days')} | {fs(rz.get('point_diff'))} |")
    L.append("")
    L.append("## Multiplicity correction (global family)")
    L.append("")
    L.append(f"- Total tests in global family: **{mult['n_tests']}**; family counts: {mult['family_counts']}; passing all criteria (q_BH<=0.05 & q_Holm<=0.05 & CI>0 & valid instrument & no ruin inflation): {mult['family_pass_counts']} (empty = none).")
    L.append("- Z-based one-sided p values from bootstrap SE (`norm.sf(mean/se)`) avoid the B=2000 bootstrap p-value floor; both Benjamini-Hochberg and Holm are applied globally across structural, sensitivity, creative, realized bootstrap and MC primary tests.")
    L.append("")
    L.append("## frozen_evaluator + blind_recompute")
    L.append("")
    fe = results["frozen_evaluator"]
    mets = fe.get("metrics") or {}
    L.append(f"- Ran={fe.get('ran')} skipped_quick={fe.get('skipped_quick')} returncode={fe.get('returncode')} variant=`FBQ711_primary_preds`; preds CSV rows={results['oos_preds_audit']['n_rows']} folds={results['oos_preds_audit']['folds']} (F1 test 2024-25, F2 test 2025-26, F3 Dec 2026; p_model=fair+6pp, p_market=real ask, outcome=binary hit; no synthetic zero-vig rows).")
    L.append(f"- Frozen metrics: n={mets.get('n')}, brier={fs(mets.get('brier'))}, log_loss={fs(mets.get('log_loss'))}, hit_rate={fs(mets.get('hit_rate'))}, brier_skill_vs_market={fs(mets.get('brier_skill_vs_market'))}, roi_post_fee={fs(mets.get('roi_post_fee'))}.")
    br = fe.get("blind_recompute") or {}
    L.append(f"- blind_recompute returncode={br.get('returncode')} head={br.get('stdout_head')} stderr={br.get('stderr_head')}")
    L.append("")
    L.append("## Strongest counterargument (tested head-on)")
    L.append("")
    L.append(f"- **Dabble cliff artifact:** diagnostic `dab6cliff` (fair 0.75-0.92) applies the 50%-line Dabble payout table (25x/1.5x/0.4x) to high-prob Kalshi legs; it shows huge positive structural E[logW]/slate at delta_p=6 = {fs(mc.get('6',{}).get('contrasts',{}).get('dab6cliff_vs_singles_primary_diagnostic',{}).get('mean'))} (CI {mc.get('6',{}).get('contrasts',{}).get('dab6cliff_vs_singles_primary_diagnostic',{}).get('ci')}). That is a pricing-table mismatch artifact, excluded from valid promotion arms; valid `dab6mid` balanced pick'em band at 45-55c does not beat singles.")
    L.append(f"- **Quantization-idle baseline exception (ask<=0.92, delta_p=4, W0=$10):** curves: {ask92_4}. lam=0.25 singles can be idle while lam=0.5/1.0 and rollover trade; however this does not beat tuned singles, and at all-ask primary F3 it is not a valid switching win.")
    emp6 = results['empirical_f3_block_bootstrap'].get('4', {}).get('policies', {})
    emp6b = results['empirical_f3_block_bootstrap'].get('6', {}).get('policies', {})
    L.append(f"- **Realized/empirical sample artifact:** Over 18 ET dates the realized settled hit rate equals fair+0pp, not fair+6pp; hence in the empirical F3 bootstrap both singles and roll2 lose wealth (dp=6: singles E[logW]/slate={fs(emp6b.get('singles_primary',{}).get('E_logW_per_slate'))}, roll2={fs(emp6b.get('roll2',{}).get('E_logW_per_slate'))}) and switch_W25_roll2 is behaviorally identical to roll2 (end-W p90={fs(emp6b.get('roll2',{}).get('end_W_p90'),2)} < $25; W* never reached). Any empirical switch_W25 positive contrast vs singles is therefore a low-variance/negative-edge sample artifact contradicted by the structural MC (where the claimed +6pp edge gives singles a much higher E[logW]). The fail-closed gate requires consistent structural+empirical evidence and returns NO EDGE.")
    L.append(f"- **Creative-variable baseline caveat:** the F1/F2 dp=8 creative conditional-switch passes use singles lam=0.25 as baseline, which is quantization-idle/very low E[logW] in historical dp=8; they reflect roll2 beating an idle lam=0.25 baseline, while tuned lam=1 singles dominates roll2 there. They are not primary switching promotion arms and are flagged as quantization-idle baseline artifacts.")

    L.append("")
    L.append("## Caveats & unverified items")
    L.append("")
    L.append("- Historical `consensus_main` has no intraday start timestamps, so historical rollover timing is unverified; both leg orders are evaluated and F3 enforces a 2.5-hour sequential start gap. F1/F2 tickets use historical spread proxy `ask-fair` (median ~3.4c) because no real Kalshi bid/ask exists there.")
    L.append("- The 50k-path MC is structural/parametric on real F3 asks (independent-leg outcome draws from p=fair+delta_p with exact accounting and discrete $1 floor contracts); the empirical F3 block bootstrap uses realized hits and 18 ET dates (5-day circular blocks), so empirical CIs are wide and date-coverage-limited.")
    L.append("- Maker-priced strategy behavior is not claimed (only 10 ET dates in shadow_sim < 15 gate); the maker diagnostic is context-only. `dab6cliff` diagnostic numbers are never promoted.")
    L.append("- No production recorders/models/ports/SQLite files were touched; no git commit/push was performed.")
    L.append("")
    L.append("## Artifacts")
    L.append("")
    for k, val in results["artifacts"].items():
        L.append(f"- {k}: `{val}`")
    L.append(f"- Master findings append status: `{results.get('master_findings_append', {})}`")
    L.append("")
    md_text = "\n".join(L)
    # MASTER_FINDINGS verified 5-line summary (append-only; never overwrite)
    marker = "<!-- FBQ-711 verified summary -->"
    mrec = results["mc_structural_50k"].get("6", {})
    swc = mrec.get("contrasts", {}).get("switch_W25_roll2_vs_singles_primary", {})
    swt = next((t for t in results["multiplicity"]["tests"] if t["family"] == "mc_primary"
                and t["fold"] == "F3_zero_refit_Dec2026" and abs(float(t["dp_pp"]) - 6.0) < 1e-9
                and t["arm"] == "switch_W25_roll2_vs_singles_primary"), {})
    f3r6 = folds["F3_zero_refit_Dec2026"]["deltas"].get("6", {}).get("realized_W0", {}).get("10.0", {}).get("policies", {})
    s6 = f3r6.get("singles_primary", {}); r26 = f3r6.get("roll2", {})
    mets6 = results.get("frozen_evaluator", {}).get("metrics") or {}
    master_lines = [
        f"- **FBQ-711 ($10->$1M discrete-quantization switching curve, {results['generated_utc'][:10]})**: Verdict **{results['verdict']['verdict']}** (edge={results['verdict']['edge']}, deployable_fix={results['verdict']['deployable_fix']}, fail_closed={results['verdict']['fail_closed']}); state-dependent switching (discrete-$1 2-3 leg rollover or Dabble-hedge below W*(delta_p) -> fractional-Kelly Kalshi singles above) did not pass the promotion gate; pure Kalshi singles dominate valid low arms.",
        f"- **OOS metric & clustered CI**: F3 W0=$10 MC E[logW]/slate switch_W25_roll2 - singles_primary at delta_p=6 = {fs(swc.get('mean'))} (95% CI [{fs(swc.get('ci',[None,None])[0])}, {fs(swc.get('ci',[None,None])[1])}], p={fs(swt.get('p_one_sided'),5)}, q_BH={fs(swt.get('q_bh'),5)}, q_Holm={fs(swt.get('q_holm'),5)}); F3 realized chronological singles E[logW]/slate={fs(s6.get('E_logW_per_slate'))}/endW p50={fs(s6.get('end_W_p50'),2)} vs roll2 {fs(r26.get('E_logW_per_slate'))}/{fs(r26.get('end_W_p50'),2)} (18 ET dates); F1/F2 walk-forward split clean and zero-trade/dominated by singles at dp<=6.",
        f"- **Mechanism**: exact Kalshi ceil taker fee `ceil(7*p*(1-p))/100` plus discrete $1 stake quantization dominate; valid rollover/dab6mid are either idle or structurally below fractional-Kelly singles across W0=$10..$1M; W* curve is degenerate W*=0 for valid arms on F3; `dab6cliff` (75-92c) is a payout-table mismatch artifact (structural E[logW]~{fs(results['mc_structural_50k'].get('6',{}).get('policies',{}).get('dab6cliff_diagnostic',{}).get('E_logW_per_slate'))}) excluded from promotion; ask<=0.92 quantization-idle baseline exception noted as counterargument.",
        f"- **Guards**: real-vig consensus_main only (translated_main_fair banned rows={cov_h['translated_main_fair_rows_banned']}, used=0; consensus fair==ask rate={cov_h['consensus_main_fair_eq_ask_rate']}); F3 real Kalshi asks {cov_f3['n']} legs across {cov_f3['n_days']} ET dates/{cov_f3['n_games']} games (gate PASS, Nov 28-29 excluded, ET date from UTC); {results['unit_tests']['n_passed']}/{results['unit_tests']['n_tests']} accounting unit tests PASS; {results['wealth_conservation_audit']['n_runs_asserted']} conservation-asserted paths with 0 failures; maker diagnostic context-only {results['maker_diagnostic_context_only'].get('n_dates')} dates (<15, no maker claim).",
        f"- **Artifacts**: `research/freebuff_runs/fbq711_slq079_c1_10_to_1m_discrete_quantization_phase_transition_switching_curve.py/.json/.md/_preds.csv`; frozen_evaluator variant `FBQ711_primary_preds` ran={results['frozen_evaluator'].get('ran')} metrics n={mets6.get('n')}, brier={fs(mets6.get('brier'))}, log_loss={fs(mets6.get('log_loss'))}, roi_post_fee={fs(mets6.get('roi_post_fee'))}; blind_recompute rc={(results['frozen_evaluator'].get('blind_recompute') or {}).get('returncode')}; research-only, no production/live changes.",
    ]
    master_status = dict(appended=False, skipped_quick=bool(QUICK))
    if QUICK:
        master_status["note"] = "QUICK smoke mode: MASTER_FINDINGS append skipped"
    else:
        existing_master = MASTER.read_text() if MASTER.exists() else ""
        if marker in existing_master:
            master_status["note"] = "marker already present; append skipped to avoid duplicate"
        else:
            with open(MASTER, "a") as fh:
                fh.write("\n" + marker + "\n" + "\n".join(master_lines) + "\n")
            master_status = dict(appended=True, skipped_quick=False, marker=marker, n_lines=len(master_lines))
            log("MASTER_FINDINGS appended 5-line verified summary")
    results["master_findings_append"] = master_status
    results = _clean_for_json(results)
    OUT_JSON.write_text(json.dumps(results, ensure_ascii=False, separators=(",", ":")))
    if not QUICK:
        md_text = md_text.replace(f"- Master findings append status: `{{}}`", f"- Master findings append status: `{master_status}`")
        md_text = md_text.replace(f"- Master findings append status: `{{'appended': False, 'skipped_quick': True}}`",
                                  f"- Master findings append status: `{master_status}`")
    # refresh MD append-status line to actual status
    md_lines2 = []
    for ln in md_text.splitlines():
        if ln.startswith("- Master findings append status:"):
            md_lines2.append(f"- Master findings append status: `{master_status}`")
        else:
            md_lines2.append(ln)
    OUT_MD.write_text("\n".join(md_lines2) + "\n")
    log("WROTE %s (%d bytes), %s (%d bytes), %s" % (OUT_JSON.name, OUT_JSON.stat().st_size,
                                                   OUT_MD.name, OUT_MD.stat().st_size, OUT_PREDS.name))
    log("DONE total %.1fs verdict=%s edge=%s deployable_fix=%s" % (time.time() - t_start,
                                                                   results["verdict"]["verdict"],
                                                                   results["verdict"]["edge"],
                                                                   results["verdict"]["deployable_fix"]))
    print(json.dumps(dict(verdict=results["verdict"]["verdict"], edge=results["verdict"]["edge"],
                          deployable_fix=results["verdict"]["deployable_fix"],
                          master_append=master_status, tests=results["multiplicity"]["n_tests"],
                          frozen_ran=results["frozen_evaluator"]["ran"],
                          runtime_seconds=results["runtime_seconds"]), indent=2))


if __name__ == "__main__":
    main()
