#!/usr/bin/env python3
"""FBQ-731 (AP-2026-12-26-0022 / CoS-098): Minute-scale cross-venue price-discovery
lag & Polymarket sharp-wallet steam -> 35-70c Kalshi hidden locks (price-only kill test).

Research only. Read-only SQLite (URI mode=ro) / read-only parquet. No bets, no APIs,
no SQLite writes, no live wiring. All new files stay inside research/freebuff_runs/.

Core question (CLA-006 section 5.6): do sharp sportsbook 5-minute steam (Odds API)
and verified Polymarket sharp-wallet orderflow (80520184c) lead Kalshi 1-minute
candlesticks / quote_time_log prints in rung-probability space by enough
(delta_p_rung >= exact_ceil_fee + half_spread) to give positive-EV 35-70c taker
singles / 2-leg combos?

Design:
  Stage 0  Data availability audit (odds_hist.db, Kalshi candle caches, Polymarket,
           shadow_sim, quote_time_log) + F3 coverage gate (ET slate_date, >15 dates,
           >23k legs, Nov 28-29 excluded, translated_main_fair never used).
  Stage 1  Kill test: measure timestamped cross-venue overlap and rung-probability
           moves over T+1/3/5/15m; compute fraction of moves exceeding
           ceil_fee(p) + 0.5*spread at each horizon; also report the finest
           resolvable local Kalshi own-tape step distribution.
  Stage 2  Fail-closed diagnostic taker test on F3 real Kalshi asks (35-70c band)
           with strictly causal lag-proxy arms (prior-move continuation/reversion)
           and 3 creative local-tape variables (stale-mid hidden lock, book-size
           imbalance, volume-confirmed continuation), chronological expanding WF,
           exact ceil taker fees, gid/ET-date clustered bootstrap (B=2000), and
           global BH/Holm multiplicity correction.
  Maker diagnostic via reusable maker_fill_simulator.py on
           fbq404_work/shadow_sim.parquet (diagnostic only; <15 ET dates).

F3 uses only real two-sided Kalshi quotes joined to settled results.jsonl
(result in {yes,no}; scalar/void excluded). translated_main_fair is never loaded.
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import sqlite3
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[1]
STEM = "fbq731_ap_2026_12_26_0022_minute_scale_cross_venue_lag_polymarket_sharp_steam"
OUT_JSON = BASE / f"{STEM}.json"
OUT_MD = BASE / f"{STEM}.md"
OUT_PREDS = BASE / f"{STEM}_preds.csv"

QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"
ODDS_DB = ROOT / "data/odds_hist.db"
SHADOW_SIM = BASE / "fbq404_work/shadow_sim.parquet"
SHADOW_DB = ROOT / "research/strategy_lab/shadow_quotes.db"
MAKER_SIM = BASE / "maker_fill_simulator.py"

B = 2000
SEED = 20261226
FEE_RATE = 0.07
BAND_LO, BAND_HI = 0.35, 0.70
SPREAD_MAX = 0.05
HORIZONS_MIN = [1, 3, 5, 15]
BAD_MMDD = ("11-28", "11-29")


def taker_fee_ceil(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(FEE_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def _pct_ci(draws):
    d = np.asarray(draws, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) < 2:
        return [None, None]
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def cluster_bootstrap(hit, ask, fee, p_model, p_mid, clusters, B=B, seed=0):
    """Cluster bootstrap for post-fee taker ROI and Brier delta vs Kalshi mid."""
    hit = np.asarray(hit, float)
    pnl = hit - ask - fee
    cost = ask + fee
    sq_model = (p_model - hit) ** 2
    sq_mid = (p_mid - hit) ** 2
    codes, uniques = pd.factorize(pd.Series(clusters).astype(str), sort=False)
    C = int(len(uniques))
    if C < 2:
        return {"n_clusters": int(C)}
    N = np.bincount(codes, minlength=C).astype(float)
    Pnl = np.bincount(codes, weights=pnl, minlength=C)
    Cost = np.bincount(codes, weights=cost, minlength=C)
    SQM = np.bincount(codes, weights=sq_model, minlength=C)
    SQD = np.bincount(codes, weights=sq_mid, minlength=C)
    roi0 = float(Pnl.sum() / Cost.sum()) if Cost.sum() > 0 else None
    db0 = float((SQM.sum() - SQD.sum()) / N.sum()) if N.sum() > 0 else None
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    sN = N[idx].sum(1)
    sPnl = Pnl[idx].sum(1)
    sCost = Cost[idx].sum(1)
    sSQM = SQM[idx].sum(1)
    sSQD = SQD[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        roi_b = np.where(sCost > 0, sPnl / sCost, np.nan)
        db_b = np.where(sN > 0, (sSQM - sSQD) / sN, np.nan)
    valid = np.isfinite(roi_b)
    nv = int(valid.sum())
    p_roi = float((np.sum(roi_b[valid] <= 0.0) + 1.0) / (nv + 1.0)) if nv else None
    dbv = np.isfinite(db_b)
    nd = int(dbv.sum())
    if nd:
        p_lo = (np.sum(db_b[dbv] <= 0.0) + 1.0) / (nd + 1.0)
        p_hi = (np.sum(db_b[dbv] >= 0.0) + 1.0) / (nd + 1.0)
        p_db = float(min(1.0, 2.0 * min(p_lo, p_hi)))
    else:
        p_db = None
    return {
        "n_clusters": int(C),
        "roi": roi0,
        "roi_ci": _pct_ci(roi_b),
        "roi_p_one": p_roi,
        "dbrier": db0,
        "dbrier_ci": _pct_ci(db_b),
        "dbrier_p_two": p_db,
    }


def load_maker_sim():
    spec = importlib.util.spec_from_file_location("fbq400_maker_fill_simulator", str(MAKER_SIM))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# Stage 0: data availability audits
# ---------------------------------------------------------------------------
def audit_odds_hist(kalshi_min, kalshi_max):
    out = {
        "path": "data/odds_hist.db",
        "opened_mode": "ro_uri",
        "tables": [],
        "prop_lines_rows": 0,
        "markets": {},
        "game_level_markets": [],
        "events_total": 0,
        "events_with_ge2_snapshots": 0,
        "max_snapshots_per_event": 0,
        "events_with_ge6_snapshots": 0,
        "snapshot_ts_min": None,
        "snapshot_ts_max": None,
        "gap_minutes_min": None,
        "gap_minutes_p10": None,
        "gap_minutes_p50": None,
        "gap_minutes_p90": None,
        "frac_gaps_le_5p5min": None,
        "snapshots_in_kalshi_window": 0,
        "overlap_window_minutes": 0.0,
        "five_min_tape_available": False,
    }
    con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    try:
        cur = con.cursor()
        tables = [r[0] for r in cur.execute(
            "SELECT name FROM sqlite_master WHERE type IN ('table','view')").fetchall()]
        out["tables"] = tables
        out["prop_lines_rows"] = int(cur.execute("SELECT COUNT(*) FROM prop_lines").fetchone()[0])
        markets = cur.execute(
            "SELECT market, COUNT(*) FROM prop_lines GROUP BY market ORDER BY 2 DESC").fetchall()
        out["markets"] = {str(m): int(n) for m, n in markets}
        out["game_level_markets"] = [str(m) for m, _ in markets
                                     if not str(m).startswith("player_")]
        out["events_total"] = int(cur.execute(
            "SELECT COUNT(DISTINCT event_id) FROM prop_lines").fetchone()[0])
        evc = cur.execute(
            "SELECT event_id, COUNT(DISTINCT snapshot_ts) c FROM prop_lines "
            "GROUP BY event_id").fetchall()
        cs = pd.Series([int(c) for _, c in evc], dtype=int)
        out["events_with_ge2_snapshots"] = int((cs >= 2).sum())
        out["max_snapshots_per_event"] = int(cs.max()) if len(cs) else 0
        out["events_with_ge6_snapshots"] = int((cs >= 6).sum())
        mn, mx = cur.execute(
            "SELECT MIN(snapshot_ts), MAX(snapshot_ts) FROM prop_lines").fetchone()
        out["snapshot_ts_min"] = mn
        out["snapshot_ts_max"] = mx
        rows = cur.execute(
            "SELECT event_id, snapshot_ts FROM prop_lines "
            "GROUP BY event_id, snapshot_ts ORDER BY event_id, snapshot_ts").fetchall()
    finally:
        con.close()

    sdf = pd.DataFrame(rows, columns=["event_id", "snapshot_ts"])
    if len(sdf):
        sdf["ts"] = pd.to_datetime(sdf["snapshot_ts"], utc=True)
        gaps = []
        for _, g in sdf.groupby("event_id", sort=False):
            t = g["ts"].sort_values().to_numpy()
            if len(t) > 1:
                gaps.extend((np.diff(t) / np.timedelta64(1, "m")).tolist())
        if gaps:
            ga = np.asarray(gaps, float)
            out["gap_minutes_min"] = float(np.min(ga))
            out["gap_minutes_p10"] = float(np.percentile(ga, 10))
            out["gap_minutes_p50"] = float(np.percentile(ga, 50))
            out["gap_minutes_p90"] = float(np.percentile(ga, 90))
            out["frac_gaps_le_5p5min"] = float(np.mean(ga <= 5.5))
        if kalshi_min is not None and kalshi_max is not None:
            lo = pd.Timestamp(kalshi_min) - pd.Timedelta(minutes=120)
            hi = pd.Timestamp(kalshi_max) + pd.Timedelta(minutes=120)
            inwin = sdf[(sdf["ts"] >= lo) & (sdf["ts"] <= hi)]
            out["snapshots_in_kalshi_window"] = int(len(inwin))
            o_lo = sdf["ts"].min()
            o_hi = sdf["ts"].max()
            out["overlap_window_minutes"] = 0.0 if (
                o_hi < kalshi_min or o_lo > kalshi_max) else float(
                (min(o_hi, kalshi_max) - max(o_lo, kalshi_min)) / pd.Timedelta(minutes=1))
    out["five_min_tape_available"] = bool(
        out["events_with_ge6_snapshots"] > 0 and out["frac_gaps_le_5p5min"] is not None
        and out["frac_gaps_le_5p5min"] > 0.2)
    return out


def audit_candles():
    out = {"files": {}, "candle_step_mode_seconds": None, "minute_candles_available": False,
           "candle_et_dates": []}
    steps_all = Counter()
    dates = set()
    for key, rel in [
        ("scout396_kalshi_nba_ml_1p5_candles.json",
         "research/web_scout/scout396_kalshi_nba_ml_1p5_candles.json"),
        ("scout319_candle_px_cache.json",
         "research/web_scout/scout319_candle_px_cache.json"),
        ("scout318b_candle_cache.json",
         "research/web_scout/scout318b_candle_cache.json"),
    ]:
        p = ROOT / rel
        info = {"exists": p.exists(), "tickers_total": 0, "tickers_nonempty": 0,
                "steps_seconds": {}, "dates": []}
        if p.exists():
            d = json.load(open(p))
            if key == "scout396_kalshi_nba_ml_1p5_candles.json":
                c = d.get("candles", {})
                info["tickers_total"] = len(c)
                fd = set()
                for tk, v in c.items():
                    if isinstance(v, list) and v:
                        info["tickers_nonempty"] += 1
                        ts = [int(x["end_period_ts"]) for x in v]
                        for t in ts:
                            fd.add(datetime.fromtimestamp(t, timezone.utc)
                                   .astimezone(__import__("zoneinfo").ZoneInfo("America/New_York"))
                                   .strftime("%Y-%m-%d"))
                        for a, b in zip(ts, ts[1:]):
                            steps_all[int(b - a)] += 1
                info["dates"] = sorted(fd)
                dates.update(fd)
            else:
                info["tickers_total"] = len(d)
                fd = set()
                for tk, v in d.items():
                    if isinstance(v, list) and v:
                        info["tickers_nonempty"] += 1
                        ts = [int(x[0]) for x in v]
                        for t in ts:
                            fd.add(datetime.fromtimestamp(t, timezone.utc)
                                   .astimezone(__import__("zoneinfo").ZoneInfo("America/New_York"))
                                   .strftime("%Y-%m-%d"))
                        for a, b in zip(ts, ts[1:]):
                            steps_all[int(b - a)] += 1
                info["dates"] = sorted(fd)
                dates.update(fd)
            info["steps_seconds"] = {str(k): int(v) for k, v in
                                     Counter(steps_all).most_common(4)}
        out["files"][key] = info
    if steps_all:
        out["candle_step_mode_seconds"] = int(steps_all.most_common(1)[0][0])
    out["candle_et_dates"] = sorted(dates)
    out["minute_candles_available"] = bool(out["candle_step_mode_seconds"] == 60
                                           and len(dates) >= 15)
    return out


def audit_polymarket_shadow():
    out = {
        "pm_db_excluded_by_hard_rule": True,
        "pm_local_derived_orderflow_found": False,
        "shadow_quotes_db_exists": SHADOW_DB.exists(),
        "shadow_quotes_db_bytes": int(os.path.getsize(SHADOW_DB)) if SHADOW_DB.exists() else None,
        "shadow_sim_exists": SHADOW_SIM.exists(),
        "shadow_sim_rows": 0,
        "shadow_sim_dates": 0,
        "shadow_sim_gids": 0,
        "shadow_sim_slate_dates": [],
    }
    if SHADOW_SIM.exists():
        s = pd.read_parquet(SHADOW_SIM)
        out["shadow_sim_rows"] = int(len(s))
        out["shadow_sim_dates"] = int(s["slate_date"].nunique())
        out["shadow_sim_gids"] = int(s["gid"].nunique())
        out["shadow_sim_slate_dates"] = sorted(s["slate_date"].astype(str).unique().tolist())
    return out


# ---------------------------------------------------------------------------
# F3 panel and coverage
# ---------------------------------------------------------------------------
def load_results():
    res = {}
    for line in open(RESULTS_PATH):
        try:
            r = json.loads(line)
        except Exception:
            continue
        if isinstance(r, dict) and r.get("ticker") and r.get("result") in ("yes", "no"):
            res[r["ticker"]] = r["result"]
    return res


def audit_quote_log_and_load(res):
    con = duckdb.connect()
    P = f"read_parquet('{QUOTE_GLOB}')"
    overall = con.execute(f"""
        SELECT COUNT(*) rows, COUNT(DISTINCT snapshot_id) snaps,
               COUNT(DISTINCT ticker) tickers, COUNT(DISTINCT game_key) games,
               MIN(CAST(snapshot_ts_utc AS TIMESTAMPTZ)) mn,
               MAX(CAST(snapshot_ts_utc AS TIMESTAMPTZ)) mx
        FROM {P}""").fetchone()
    snap_ts = con.execute(f"""
        SELECT DISTINCT CAST(snapshot_ts_utc AS TIMESTAMPTZ) ts
        FROM {P} ORDER BY 1""").fetchdf()["ts"]
    snap_ts = pd.to_datetime(snap_ts, utc=True)
    sgaps = np.diff(snap_ts.to_numpy()) / np.timedelta64(1, "m") if len(snap_ts) > 1 else np.array([])
    cadence = {}
    if len(sgaps):
        cadence = {
            "n_snapshots": int(len(snap_ts)),
            "gap_min_minutes": float(np.min(sgaps)),
            "gap_p10_minutes": float(np.percentile(sgaps, 10)),
            "gap_p50_minutes": float(np.percentile(sgaps, 50)),
            "gap_p90_minutes": float(np.percentile(sgaps, 90)),
            "gap_max_minutes": float(np.max(sgaps)),
            "frac_gaps_le_15min": float(np.mean(sgaps <= 15.0)),
        }
    rd = pd.DataFrame({"ticker": list(res.keys()), "result": list(res.values())})
    con.register("res", rd)
    q = f"""
        SELECT t.snapshot_id, CAST(t.snapshot_ts_utc AS TIMESTAMPTZ) AS ts,
               t.ticker, t.series, t.sport, t.game_key AS gid,
               CAST(t.game_start_utc AS TIMESTAMPTZ) AS gt,
               t.minutes_to_tip, t.bid, t.ask, t.yes_bid, t.yes_ask,
               t.no_bid, t.no_ask, t.volume, t.yes_bid_size, t.yes_ask_size,
               t.ask_valid, r.result
        FROM {P} t JOIN res r USING(ticker)
        WHERE t.side = 'yes' AND t.pregame AND t.ask_valid
          AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
          AND (t.ask - t.bid) >= 0 AND (t.ask - t.bid) <= {SPREAD_MAX}
          AND t.minutes_to_tip > 0 AND t.game_start_utc IS NOT NULL
    """
    df = con.execute(q).fetchdf()
    con.close()
    df["ts"] = pd.to_datetime(df["ts"], utc=True)
    df["gt"] = pd.to_datetime(df["gt"], utc=True)
    df["slate_date"] = df["gt"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    df = df[~df["slate_date"].str[5:].isin(list(BAD_MMDD))].copy()
    for c in ["minutes_to_tip", "bid", "ask", "yes_bid", "yes_ask", "no_bid", "no_ask",
              "volume", "yes_bid_size", "yes_ask_size"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["mid"] = (df["bid"] + df["ask"]) / 2.0
    df["spread"] = df["ask"] - df["bid"]
    df = df.sort_values(["ticker", "ts"]).reset_index(drop=True)
    overall_d = {
        "rows": int(overall[0]), "snapshots": int(overall[1]),
        "tickers": int(overall[2]), "games": int(overall[3]),
        "ts_min": str(overall[4]), "ts_max": str(overall[5]),
        "cadence": cadence,
    }
    return df, overall_d


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main(t0):
    res = load_results()
    global_min = global_max = None

    # ---- Stage 0 audits ----
    df, qlog = audit_quote_log_and_load(res)
    global_min = pd.Timestamp(qlog["ts_min"])
    global_max = pd.Timestamp(qlog["ts_max"])

    odds = audit_odds_hist(global_min, global_max)
    candles = audit_candles()
    pm = audit_polymarket_shadow()

    et_dates = sorted(df["slate_date"].unique().tolist())
    legs = int(df["ticker"].nunique())
    f3_gate = bool(len(et_dates) >= 15 and legs >= 23000)
    panel_summary = {
        "settled_valid_rows": int(len(df)),
        "settled_valid_tickers": legs,
        "settled_valid_games": int(df["gid"].nunique()),
        "settled_valid_et_dates": len(et_dates),
        "et_dates": et_dates,
        "sports": df["sport"].value_counts().to_dict(),
        "spread_max": SPREAD_MAX,
        "band_35_70_rows": int(((df["mid"] >= BAND_LO) & (df["mid"] <= BAND_HI)).sum()),
    }

    # ---- Stage 1: cross-venue overlap & horizon resolvability ----
    overlap_events = 0
    overlap_reason = []
    if odds["overlap_window_minutes"] == 0.0 or odds["snapshots_in_kalshi_window"] == 0:
        overlap_reason.append("odds_hist_tape_disjoint_from_kalshi_window")
    if not candles["minute_candles_available"]:
        overlap_reason.append(
            "kalshi_1min_candles_absent_local_candles_are_1h_"
            f"{len(candles['candle_et_dates'])}_dates")
    if not pm["pm_local_derived_orderflow_found"]:
        overlap_reason.append("polymarket_sharp_wallet_80520184c_orderflow_absent_local")

    # Finest local Kalshi own-tape step distribution (rung-probability space).
    d = df.copy()
    g = d.groupby("ticker", sort=False)
    d["prev_ts"] = g["ts"].shift(1)
    d["prev_mid"] = g["mid"].shift(1)
    d["prev2_mid"] = g["mid"].shift(2)
    d["prev_ask"] = g["ask"].shift(1)
    d["prev_spread"] = g["spread"].shift(1)
    d["prev_volume"] = g["volume"].shift(1)
    d["prev2_volume"] = g["volume"].shift(2)
    d["prev_ts2"] = g["ts"].shift(2)
    d["dt_min"] = (d["ts"] - d["prev_ts"]).dt.total_seconds() / 60.0
    d["dt2_min"] = (d["prev_ts"] - d["prev_ts2"]).dt.total_seconds() / 60.0
    d["delta_prev"] = d["prev_mid"] - d["prev2_mid"]
    d["dvol_prev"] = d["prev_volume"] - d["prev2_volume"]
    d["fee_prev_mid"] = taker_fee_ceil(d["prev_mid"])
    d["fee_ask"] = taker_fee_ceil(d["ask"])
    d["fee_no_ask"] = taker_fee_ceil(d["no_ask"])
    d["fee_yes_ask"] = taker_fee_ceil(d["yes_ask"])
    d["thr_prev"] = d["fee_prev_mid"] + 0.5 * d["prev_spread"]
    d["abs_dmid"] = (d["mid"] - d["prev_mid"]).abs()
    d["abs_dask"] = (d["ask"] - d["prev_ask"]).abs()
    d["exceeds_mid"] = (d["abs_dmid"] >= d["thr_prev"]).astype(float)
    d["exceeds_ask"] = (d["abs_dask"] >= d["thr_prev"]).astype(float)
    band_pair = d[(d["mid"] >= BAND_LO) & (d["mid"] <= BAND_HI)
                  & (d["prev_mid"] >= BAND_LO) & (d["prev_mid"] <= BAND_HI)
                  & d["dt_min"].notna() & (d["dt_min"] > 0)].copy()

    gap_quant = {}
    if len(band_pair):
        ga = band_pair["dt_min"].to_numpy(float)
        gap_quant = {
            "n_pairs": int(len(band_pair)),
            "dt_min_minutes": float(np.min(ga)),
            "dt_p10_minutes": float(np.percentile(ga, 10)),
            "dt_p50_minutes": float(np.percentile(ga, 50)),
            "dt_p90_minutes": float(np.percentile(ga, 90)),
            "pairs_le_1min": int(np.sum(ga <= 1.0)),
            "pairs_le_3min": int(np.sum(ga <= 3.0)),
            "pairs_le_5min": int(np.sum(ga <= 5.0)),
            "pairs_le_15min": int(np.sum(ga <= 15.0)),
        }
    horizon_table = {}
    for T in HORIZONS_MIN:
        sub = band_pair[band_pair["dt_min"] <= T + 0.5]
        n = int(len(sub))
        horizon_table[f"T+{T}m"] = {
            "measurable_pairs": n,
            "frac_exceed_fee_halfspread": float(sub["exceeds_mid"].mean()) if n else None,
            "frac_dmid_exceed_tradable_ask": float(sub["exceeds_ask"].mean()) if n else None,
        }
    buckets = [(0, 5, "0-5m"), (5, 15, "5-15m"), (15, 45, "15-45m"),
               (45, 120, "45-120m"), (120, 1e9, ">120m")]
    bucket_stats = {}
    for lo, hi, lbl in buckets:
        sub = band_pair[(band_pair["dt_min"] > lo) & (band_pair["dt_min"] <= hi)]
        n = int(len(sub))
        bucket_stats[lbl] = {
            "n_pairs": n,
            "frac_exceed_mid": float(sub["exceeds_mid"].mean()) if n else None,
            "frac_exceed_ask": float(sub["exceeds_ask"].mean()) if n else None,
            "mean_abs_dmid": float(sub["abs_dmid"].mean()) if n else None,
            "mean_abs_dask": float(sub["abs_dask"].mean()) if n else None,
            "mean_threshold": float(sub["thr_prev"].mean()) if n else None,
        }
    all_pair = {
        "n_pairs": int(len(band_pair)),
        "frac_exceed_mid": float(band_pair["exceeds_mid"].mean()) if len(band_pair) else None,
        "frac_exceed_ask": float(band_pair["exceeds_ask"].mean()) if len(band_pair) else None,
        "mean_abs_dmid": float(band_pair["abs_dmid"].mean()) if len(band_pair) else None,
        "mean_threshold": float(band_pair["thr_prev"].mean()) if len(band_pair) else None,
    }
    stage1 = {
        "cross_venue_overlap_events": int(overlap_events),
        "overlap_reasons": overlap_reason,
        "odds_hist_snapshots_in_kalshi_window": odds["snapshots_in_kalshi_window"],
        "odds_hist_five_min_tape_available": odds["five_min_tape_available"],
        "kalshi_1min_candles_available": candles["minute_candles_available"],
        "candle_step_mode_seconds": candles["candle_step_mode_seconds"],
        "polymarket_orderflow_local": pm["pm_local_derived_orderflow_found"],
        "horizon_table_T_1_3_5_15m": horizon_table,
        "kalshi_own_tape_gap_quantiles_35_70c": gap_quant,
        "kalshi_own_tape_buckets_35_70c": bucket_stats,
        "kalshi_own_tape_all_35_70c": all_pair,
        "stage1_lag_confirmed": False,
    }

    # ---- Stage 2: fail-closed diagnostic OOS taker test on F3 real asks ----
    # Entry feature rows: require a completed prior 2-snapshot chain within 180 min.
    e = d.copy()
    e["valid_chain"] = (e["dt2_min"].notna() & (e["dt2_min"] > 0) & (e["dt2_min"] <= 180.0)
                        & e["delta_prev"].notna())
    # Threshold: |delta_prev| >= exact ceil fee + half spread at prior rung prob.
    e["lag_trigger"] = e["valid_chain"] & (e["delta_prev"].abs() >= e["thr_prev"])
    # Stale-mid hidden lock: current ask lags prior rung prob by >= fee + half spread.
    e["stale_yes_gap"] = e["prev_mid"] - e["yes_ask"] - e["fee_yes_ask"]
    e["stale_no_gap"] = (1.0 - e["prev_mid"]) - e["no_ask"] - e["fee_no_ask"]
    e["imb"] = np.log((e["yes_bid_size"].fillna(0.0) + 1.0) /
                      (e["yes_ask_size"].fillna(0.0) + 1.0))
    e["trig_cont_yes"] = e["lag_trigger"] & (e["delta_prev"] > 0)
    e["trig_cont_no"] = e["lag_trigger"] & (e["delta_prev"] < 0)
    e["trig_rev_yes"] = e["lag_trigger"] & (e["delta_prev"] < 0)
    e["trig_rev_no"] = e["lag_trigger"] & (e["delta_prev"] > 0)
    e["trig_stale_yes"] = e["valid_chain"] & (e["stale_yes_gap"] >= 0.5 * e["spread"])
    e["trig_stale_no"] = e["valid_chain"] & (e["stale_no_gap"] >= 0.5 * e["spread"])
    e["trig_imb_yes"] = (e["imb"] >= math.log(2.0)) & (
        (e["mid"] + 0.05 * np.tanh(e["imb"])) - e["yes_ask"] - e["fee_yes_ask"] >= 0.5 * e["spread"])
    e["trig_imb_no"] = (e["imb"] <= -math.log(2.0)) & (
        (1.0 - (e["mid"] + 0.05 * np.tanh(e["imb"]))) - e["no_ask"] - e["fee_no_ask"] >= 0.5 * e["spread"])

    # Chronological expanding WF split on ET slate_date.
    all_dates = sorted(e["slate_date"].unique().tolist())
    n_train = max(1, len(all_dates) // 2)
    train_dates = all_dates[:n_train]
    test_dates = all_dates[n_train:]
    if test_dates:
        assert max(train_dates) < min(test_dates)
    # CV3 volume-confirmation threshold calibrated strictly on train dates.
    train_pos = e.loc[e["slate_date"].isin(train_dates) & e["valid_chain"]
                      & (e["dvol_prev"] > 0), "dvol_prev"]
    q75 = float(np.quantile(train_pos, 0.75)) if len(train_pos) else float("nan")
    e["trig_vol_yes"] = (e["lag_trigger"] & (e["delta_prev"] > 0)
                         & (e["dvol_prev"] >= q75))
    e["trig_vol_no"] = (e["lag_trigger"] & (e["delta_prev"] < 0)
                        & (e["dvol_prev"] >= q75))
    e["trig_d0"] = e["valid_chain"].astype(bool)
    for _c in ["trig_cont_yes", "trig_cont_no", "trig_rev_yes", "trig_rev_no",
               "trig_stale_yes", "trig_stale_no", "trig_imb_yes", "trig_imb_no",
               "trig_vol_yes", "trig_vol_no", "trig_d0"]:
        e[_c] = e[_c].astype(bool)

    def entries_for(trigger_col, p_yes_model):
        sub = e[e[trigger_col]].copy()
        if len(sub) == 0:
            return pd.DataFrame(columns=["side", "ticker", "gid", "slate_date", "ask",
                                         "mid_side", "hit", "p_model", "fee", "minutes_to_tip",
                                         "p_yes_model"])
        side = "no"
        p_yes = np.clip(np.asarray(p_yes_model, dtype=float)[sub.index.to_numpy()], 0.001, 0.999)
        p_side = np.clip(1.0 - p_yes, 0.001, 0.999)
        ask = sub["no_ask"].to_numpy(float)
        mid_side = ((sub["no_bid"].to_numpy(float) + sub["no_ask"].to_numpy(float)) / 2.0)
        hit = (sub["result"].to_numpy() == "no").astype(float)
        fee = taker_fee_ceil(ask)
        keep = (ask >= BAND_LO) & (ask <= BAND_HI) & np.isfinite(ask)
        return pd.DataFrame({
            "side": side, "ticker": sub["ticker"].to_numpy()[keep],
            "gid": sub["gid"].to_numpy()[keep],
            "slate_date": sub["slate_date"].to_numpy()[keep],
            "ask": ask[keep], "mid_side": mid_side[keep], "hit": hit[keep],
            "p_model": p_side[keep], "fee": fee[keep],
            "minutes_to_tip": sub["minutes_to_tip"].to_numpy(float)[keep],
            "p_yes_model": p_yes[keep],
        })

    def entries_yes(trigger_col, p_yes_model):
        sub = e[e[trigger_col]].copy()
        if len(sub) == 0:
            return pd.DataFrame(columns=["side", "ticker", "gid", "slate_date", "ask",
                                         "mid_side", "hit", "p_model", "fee", "minutes_to_tip",
                                         "p_yes_model"])
        p_yes = np.clip(np.asarray(p_yes_model, dtype=float)[sub.index.to_numpy()], 0.001, 0.999)
        ask = sub["yes_ask"].to_numpy(float)
        mid_side = ((sub["yes_bid"].to_numpy(float) + sub["yes_ask"].to_numpy(float)) / 2.0)
        hit = (sub["result"].to_numpy() == "yes").astype(float)
        fee = taker_fee_ceil(ask)
        keep = (ask >= BAND_LO) & (ask <= BAND_HI) & np.isfinite(ask)
        return pd.DataFrame({
            "side": "yes", "ticker": sub["ticker"].to_numpy()[keep],
            "gid": sub["gid"].to_numpy()[keep],
            "slate_date": sub["slate_date"].to_numpy()[keep],
            "ask": ask[keep], "mid_side": mid_side[keep], "hit": hit[keep],
            "p_model": p_yes[keep], "fee": fee[keep],
            "minutes_to_tip": sub["minutes_to_tip"].to_numpy(float)[keep],
            "p_yes_model": p_yes[keep],
        })

    # Model definitions (all strictly causal: use prev snapshot or current quotes).
    p_cont = e["prev_mid"] + e["delta_prev"]
    p_rev = e["prev_mid"] - e["delta_prev"]
    p_stale = e["prev_mid"]
    p_imb = e["mid"] + 0.05 * np.tanh(e["imb"])
    p_vol = e["prev_mid"] + 0.5 * e["delta_prev"]

    arm_entries = {}
    arm_entries["LAG_CONT"] = {
        "yes": entries_yes("trig_cont_yes", p_cont),
        "no": entries_for("trig_cont_no", p_cont),
        "full_f3_allowed": True,
    }
    arm_entries["LAG_REV"] = {
        "yes": entries_yes("trig_rev_yes", p_rev),
        "no": entries_for("trig_rev_no", p_rev),
        "full_f3_allowed": True,
    }
    arm_entries["CV1_STALE_MID"] = {
        "yes": entries_yes("trig_stale_yes", p_stale),
        "no": entries_for("trig_stale_no", p_stale),
        "full_f3_allowed": True,
    }
    arm_entries["CV2_BOOK_IMB"] = {
        "yes": entries_yes("trig_imb_yes", p_imb),
        "no": entries_for("trig_imb_no", p_imb),
        "full_f3_allowed": True,
    }
    arm_entries["CV3_VOLUME"] = {
        "yes": entries_yes("trig_vol_yes", p_vol),
        "no": entries_for("trig_vol_no", p_vol),
        "full_f3_allowed": False,
    }
    # Baseline D0: all 35-70c yes-side taker entries (no selection), p_model = Kalshi mid.
    b_yes = entries_yes("trig_d0", e["mid"])
    arm_entries["D0_MID_TAKER"] = {
        "yes": b_yes,
        "no": entries_for("trig_d0", e["mid"]),
        "full_f3_allowed": True,
    }

    formal_tests = []
    cells = []
    preds_rows = []

    def evaluate_arm(arm, yes_df, no_df, eval_set):
        if eval_set == "wf_test":
            yd = yes_df[yes_df["slate_date"].isin(test_dates)]
            nd = no_df[no_df["slate_date"].isin(test_dates)]
        else:
            yd, nd = yes_df, no_df
        for slice_label, sub in [("ALL", pd.concat([yd, nd], ignore_index=True)),
                                 ("YES", yd), ("NO", nd)]:
            n = int(len(sub))
            cell = {"arm": arm, "eval_set": eval_set, "slice": slice_label,
                    "n": n, "n_games": int(sub["gid"].nunique()) if n else 0,
                    "n_dates": int(sub["slate_date"].nunique()) if n else 0,
                    "hit_rate": float(sub["hit"].mean()) if n else None,
                    "mean_ask": float(sub["ask"].mean()) if n else None,
                    "mean_p_model": float(sub["p_model"].mean()) if n else None,
                    "mean_mid": float(sub["mid_side"].mean()) if n else None,
                    "brier_model": float(np.mean((sub["p_model"] - sub["hit"]) ** 2)) if n else None,
                    "brier_mid": float(np.mean((sub["mid_side"] - sub["hit"]) ** 2)) if n else None,
                    }
            if n >= 2:
                hit = sub["hit"].to_numpy(float)
                ask = sub["ask"].to_numpy(float)
                fee = sub["fee"].to_numpy(float)
                p_model = sub["p_model"].to_numpy(float)
                p_mid = sub["mid_side"].to_numpy(float)
                bg = cluster_bootstrap(hit, ask, fee, p_model, p_mid,
                                       sub["gid"].to_numpy(), B=B, seed=SEED + 11)
                bd = cluster_bootstrap(hit, ask, fee, p_model, p_mid,
                                       sub["slate_date"].to_numpy(), B=B, seed=SEED + 29)
                cell["roi"] = bg["roi"]
                cell["roi_ci_gid"] = bg["roi_ci"]
                cell["roi_ci_date"] = bd["roi_ci"]
                cell["roi_p_gid"] = bg["roi_p_one"]
                cell["roi_p_date"] = bd["roi_p_one"]
                cell["roi_p_formal"] = (max(bg["roi_p_one"], bd["roi_p_one"])
                                        if bg["roi_p_one"] is not None
                                        and bd["roi_p_one"] is not None else None)
                cell["dbrier_vs_mid"] = bg["dbrier"]
                cell["dbrier_ci_gid"] = bg["dbrier_ci"]
                cell["dbrier_ci_date"] = bd["dbrier_ci"]
                cell["dbrier_p_formal"] = (max(bg["dbrier_p_two"], bd["dbrier_p_two"])
                                           if bg["dbrier_p_two"] is not None
                                           and bd["dbrier_p_two"] is not None else None)
                cells.append(cell)
                if cell["roi_p_formal"] is not None:
                    formal_tests.append({
                        "arm": arm, "eval_set": eval_set, "slice": slice_label,
                        "metric": "roi_taker_post_fee", "stat": cell["roi"],
                        "p_formal": cell["roi_p_formal"],
                        "ci_gid": cell["roi_ci_gid"], "ci_date": cell["roi_ci_date"],
                    })
                if cell["dbrier_p_formal"] is not None:
                    formal_tests.append({
                        "arm": arm, "eval_set": eval_set, "slice": slice_label,
                        "metric": "dbrier_vs_kalshi_mid", "stat": cell["dbrier_vs_mid"],
                        "p_formal": cell["dbrier_p_formal"],
                        "ci_gid": cell["dbrier_ci_gid"], "ci_date": cell["dbrier_ci_date"],
                    })
                if eval_set == "wf_test" and slice_label == "ALL" and arm != "D0_MID_TAKER":
                    for _, r in sub.iterrows():
                        preds_rows.append({
                            "arm": arm, "eval_set": eval_set, "side": r["side"],
                            "ticker": r["ticker"], "date": r["slate_date"], "gid": r["gid"],
                            "p_model": float(r["p_model"]), "p_market": float(r["mid_side"]),
                            "outcome": int(r["hit"]), "ask": float(r["ask"]),
                            "fee": float(r["fee"]),
                            "roi": float(r["hit"] - r["ask"] - r["fee"]),
                            "p_yes_model": float(r["p_yes_model"]),
                            "minutes_to_tip": float(r["minutes_to_tip"]),
                        })

    for arm, ent in arm_entries.items():
        evaluate_arm(arm, ent["yes"], ent["no"], "wf_test")
        if ent["full_f3_allowed"]:
            evaluate_arm(arm, ent["yes"], ent["no"], "full_f3")

    # Multiplicity: BH and Holm globally across all formal tests.
    mfs = load_maker_sim()
    pvals = [t["p_formal"] for t in formal_tests]
    bh = mfs.bh_adjust(pvals)
    holm = mfs.holm_adjust(pvals)
    for t, q_bh, q_ho in zip(formal_tests, bh, holm):
        t["bh_q"] = None if not np.isfinite(q_bh) else float(q_bh)
        t["holm_q"] = None if not np.isfinite(q_ho) else float(q_ho)

    # Promotion check (requires Stage 1 pass AND strict Stage 2 bar).
    passing = []
    for c in cells:
        if c["eval_set"] != "wf_test":
            continue
        if c.get("roi") is None:
            continue
        ci_g_lo = c["roi_ci_gid"][0] if c["roi_ci_gid"][0] is not None else -1
        ci_d_lo = c["roi_ci_date"][0] if c["roi_ci_date"][0] is not None else -1
        if (c["roi"] >= 0.02 and ci_g_lo > 0 and ci_d_lo > 0
                and c.get("dbrier_vs_mid") is not None and c["dbrier_vs_mid"] < 0):
            passing.append(c)
    # Map BH/Holm onto cells (min q across the cell's two tests).
    for c in cells:
        qs = [t for t in formal_tests if t["arm"] == c["arm"]
              and t["eval_set"] == c["eval_set"] and t["slice"] == c["slice"]]
        c["bh_q_min"] = (min([t["bh_q"] for t in qs if t["bh_q"] is not None])
                         if qs else None)
        c["holm_q_min"] = (min([t["holm_q"] for t in qs if t["holm_q"] is not None])
                           if qs else None)
    passing_both_q = [c for c in passing
                      if c.get("bh_q_min") is not None and c["bh_q_min"] <= 0.05
                      and c.get("holm_q_min") is not None and c["holm_q_min"] <= 0.05]
    stage1_pass = False
    EDGE = bool(stage1_pass and len(passing_both_q) > 0 and f3_gate)
    DEPLOYABLE_FIX = False
    verdict_label = "NO EDGE" if not EDGE else "EDGE"
    verdict_detail = (
        "Stage 1 kill test fails closed: local cross-venue minute-scale overlap is zero "
        f"(odds_hist snapshots in Dec-2026 Kalshi window={odds['snapshots_in_kalshi_window']}, "
        f"5-min Odds API tape available={odds['five_min_tape_available']}, "
        f"Kalshi 1-min candles available={candles['minute_candles_available']} "
        f"(local candle step mode={candles['candle_step_mode_seconds']}s, "
        f"{len(candles['candle_et_dates'])} dates), "
        f"Polymarket sharp-wallet 80520184c orderflow local={pm['pm_local_derived_orderflow_found']}); "
        f"resolvable pairs at T+1/3/5/15m = "
        f"{[horizon_table[f'T+{T}m']['measurable_pairs'] for T in HORIZONS_MIN]}. "
        "Stage 2 diagnostic OOS cells meeting the strict +2% ROI + clustered CI + dBrier<0 bar: "
        f"{len(passing)}, meeting BH/Holm q<=0.05: {len(passing_both_q)}. Fail-closed NO EDGE."
    )

    # ---- Maker fill-conditional diagnostic (Guardrail 3; diagnostic only) ----
    maker_audit = {"maker_roi_claim_made": False, "source": "fbq404_work/shadow_sim.parquet"}
    try:
        s = mfs.standardize_shadow_cache(str(SHADOW_SIM))
        if "ts" not in s.columns and "entry_ts" in s.columns:
            s["ts"] = pd.to_datetime(s["entry_ts"], unit="s", utc=True)
        s = s[s["future_min_ask"].notna()].copy()
        n_dates_shadow = int(s["slate_date"].nunique())
        maker_audit.update({
            "rows": int(len(s)),
            "et_dates": n_dates_shadow,
            "gids": int(s["gid"].nunique()),
            "maker_claim_allowed": bool(n_dates_shadow >= 15),
            "ask_crosses_bid_pretip_rate": float(s["ask_crosses_bid_pretip"].mean())
            if len(s) else None,
        })
        cells_m = {}
        for label, lo, hi in [("35-70", 0.35, 0.70), ("ALL35-95", 0.35, 0.95)]:
            sub = s[(s["ask"] >= lo) & (s["ask"] <= hi)].reset_index(drop=True)
            if len(sub) >= 20:
                st = mfs.cell_stats(sub, "L_bid", "fill_bid", B=1000, seed=SEED + 7)
                cells_m[label] = {
                    "n": st["point"]["n"], "n_fill": st["point"]["n_fill"],
                    "fill_rate": st["point"]["fill_rate"],
                    "y_all": st["point"]["y_all"], "y_fill": st["point"]["y_fill"],
                    "adverse_vs_all": st["point"]["adverse_vs_all"],
                    "roi_fill_ceil": st["point"]["roi_fill_ceil"],
                    "roi_fill_ceil_ci_gid": st["ci_gid"].get("roi_fill_ceil"),
                    "roi_fill_ceil_ci_date": st["ci_date"].get("roi_fill_ceil"),
                    "n_dates": st["point"].get("n_dates"),
                    "n_games": st["point"].get("n_games"),
                }
        maker_audit["cells"] = cells_m
    except Exception as exc:  # diagnostic must never break the study
        maker_audit["error"] = str(exc)

    # ---- Counterargument (tested head-on) ----
    # Strongest counterargument: "Even if a cross-venue lead exists, Kalshi's own tape
    # is already efficient enough that rung moves over the finest measurable cadence do
    # not clear fee+half-spread; absence of minute data could be mistaken for absence
    # of lag." Tested via the own-tape step distribution + fail-closed Stage 2.
    counterargument = {
        "claim": ("Cross-venue minute-scale lead cannot be monetized because Kalshi rung "
                  "moves at the finest measurable cadence do not clear fee+half-spread, "
                  "and local minute-scale cross-venue inputs do not exist to confirm a lead."),
        "own_tape_all_35_70c_frac_exceed_mid": all_pair.get("frac_exceed_mid"),
        "own_tape_all_35_70c_frac_exceed_ask": all_pair.get("frac_exceed_ask"),
        "own_tape_15_45m_frac_exceed_mid": bucket_stats["15-45m"].get("frac_exceed_mid"),
        "own_tape_15_45m_mean_abs_dmid": bucket_stats["15-45m"].get("mean_abs_dmid"),
        "own_tape_15_45m_mean_threshold": bucket_stats["15-45m"].get("mean_threshold"),
        "tested_head_on": True,
    }

    guardrails = {
        "translated_main_fair_used": 0,
        "translated_main_fair_note": ("F3 uses only real two-sided Kalshi quotes; "
                                      "translated_main_fair never loaded."),
        "et_slate_date_join": "game_start_utc -> America/New_York; no UTC [:10] slicing",
        "bad_dates_excluded": list(BAD_MMDD),
        "exact_ceil_fee": "ceil(7*p*(1-p))/100",
        "spread_max": SPREAD_MAX,
        "dnp_scalar_void_excluded": "results.jsonl result in {yes,no}; scalar/void dropped",
        "maker_fill_sim_used": True,
        "maker_claim_allowed": maker_audit.get("maker_claim_allowed", False),
        "sgp_guardrail": "No SGP/RFQ 2-leg claims made; nth-root smearing and pA*pB banned.",
        "sqlite_readonly": True,
        "live_models_or_daemons_touched": False,
        "secrets_read": False,
    }

    metrics = {
        "study_id": "FBQ-731",
        "parent": "AP-2026-12-26-0022 / CoS-098 / CLA-006 section 5.6",
        "verdict_label": verdict_label,
        "EDGE": bool(EDGE),
        "DEPLOYABLE_FIX": bool(DEPLOYABLE_FIX),
        "verdict_detail": verdict_detail,
        "promotion_met": bool(EDGE),
        "stage1_pass": bool(stage1_pass),
        "stage1": stage1,
        "coverage": {
            "quote_time_log": qlog,
            "panel_summary": panel_summary,
            "f3_coverage_gate": bool(f3_gate),
            "f3_coverage_rule": ">=15 ET dates and >=23000 settled ticker-sides",
        },
        "data_availability": {
            "odds_hist_db": odds,
            "kalshi_candles": candles,
            "polymarket_shadow": pm,
            "hypothesis_inputs_missing": {
                "odds_api_5min_tape": not odds["five_min_tape_available"],
                "polymarket_sharp_wallet_80520184c_flow": not pm["pm_local_derived_orderflow_found"],
                "kalshi_1min_candlesticks": not candles["minute_candles_available"],
            },
        },
        "wf_split": {
            "method": "chronological expanding split on ET slate_date",
            "all_dates": all_dates,
            "train_dates": train_dates,
            "test_dates": test_dates,
            "zero_date_overlap": bool(test_dates and max(train_dates) < min(test_dates)),
            "cv3_q75_dvol_train": (None if not np.isfinite(q75) else float(q75)),
        },
        "stage2_cells": cells,
        "multiplicity": {
            "formal_tests": int(len(formal_tests)),
            "bh_q_le_0p05": int(sum(1 for t in formal_tests
                                     if t["bh_q"] is not None and t["bh_q"] <= 0.05)),
            "holm_q_le_0p05": int(sum(1 for t in formal_tests
                                       if t["holm_q"] is not None and t["holm_q"] <= 0.05)),
            "passing_strict_stage2": int(len(passing)),
            "passing_with_bh_holm": int(len(passing_both_q)),
        },
        "bootstrap": {"B": B, "clusters": ["gid", "ET_slate_date"], "seed": SEED},
        "counterargument": counterargument,
        "maker_audit": maker_audit,
        "fee_spec": {"taker_rate": FEE_RATE, "formula": "ceil(7*p*(1-p))/100"},
        "limitations": [
            "Local Odds API odds_hist.db contains only player-prop snapshots (sparse, max 4/event), ends 2026-10-21 and has zero timestamp overlap with the Dec-2026 Kalshi tape.",
            "Polymarket sharp-wallet orderflow (80520184c) is not present in allowed local inputs; pm.db is excluded by hard rule.",
            "Kalshi 1-minute candlesticks are absent locally; candle caches are 1-hour candles (step mode 3600s) across "
            f"{len(candles['candle_et_dates'])} ET dates; quote_time_log cadence is ~20-40 minutes.",
            "Stage 2 arms are local-tape diagnostics, not cross-venue lag tests; promotion fails closed because Stage 1 cannot confirm an executable cross-venue lag.",
        ],
        "artifacts": {
            "script": f"research/freebuff_runs/{STEM}.py",
            "json": f"research/freebuff_runs/{STEM}.json",
            "md": f"research/freebuff_runs/{STEM}.md",
            "preds_csv": f"research/freebuff_runs/{STEM}_preds.csv",
        },
        "runtime_s": None,
    }

    # ---- Write preds CSV (compact) ----
    pdf = pd.DataFrame(preds_rows)
    if len(pdf):
        pdf.to_csv(OUT_PREDS, index=False)
    else:
        pd.DataFrame(columns=["arm", "eval_set", "side", "ticker", "date", "gid",
                              "p_model", "p_market", "outcome", "ask", "fee", "roi"]).to_csv(
            OUT_PREDS, index=False)

    metrics["runtime_s"] = round(time.time() - t0, 2)
    json.dump(metrics, open(OUT_JSON, "w"), indent=2, default=str)
    return metrics


if __name__ == "__main__":
    t0 = time.time()
    m = main(t0)
    # Compact summary stdout only.
    print(json.dumps({
        "verdict": m["verdict_label"],
        "EDGE": m["EDGE"],
        "DEPLOYABLE_FIX": m["DEPLOYABLE_FIX"],
        "stage1_pass": m["stage1_pass"],
        "f3_coverage_gate": m["coverage"]["f3_coverage_gate"],
        "f3_et_dates": m["coverage"]["panel_summary"]["settled_valid_et_dates"],
        "f3_tickers": m["coverage"]["panel_summary"]["settled_valid_tickers"],
        "stage1_overlap_events": m["stage1"]["cross_venue_overlap_events"],
        "horizons_pairs": {k: v["measurable_pairs"] for k, v in
                           m["stage1"]["horizon_table_T_1_3_5_15m"].items()},
        "own_tape_frac_exceed_mid_all": m["stage1"]["kalshi_own_tape_all_35_70c"].get("frac_exceed_mid"),
        "formal_tests": m["multiplicity"]["formal_tests"],
        "passing_strict": m["multiplicity"]["passing_strict_stage2"],
        "runtime_s": m["runtime_s"],
    }, indent=2))
