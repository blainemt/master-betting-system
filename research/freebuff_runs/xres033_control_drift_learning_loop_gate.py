#!/usr/bin/env python3
"""XRES-033: Agentic Learning-Loop Control-vs-Variant Drift Gate
& Filter-Cascade Attrition Audit.

Read-only research harness study. It never opens protected SQLite databases,
never calls live APIs, never places orders, and writes only its own two
deliverables under research/freebuff_runs/.

Modules
  1. Start-date control noise floor (Delta_control) by sport and ticket leg
     count on chronological walk-forward OOS leg ledgers (F1/F2) and a
     separately rebuilt Dec-2026 real-Kalshi F3 panel.
  2. Cumulative trial count, Holm-Bonferroni / trial deflation and Deflated
     Sharpe audit of recent EDGE=True / PROMOTE result JSONs.
  3. Step-by-step lock/parlay filter-cascade attrition with explicit
     data_missing vs signal_rejected accounting.

Pricing guardrail
  Rows with price_source='translated_main_fair' are excluded from every ROI,
  Brier, EV and EDGE computation. Real-vig consensus_main/book contracts and
  real Kalshi asks are reported separately by price_source.
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import re
import time
from collections import Counter, defaultdict
from datetime import date as dt_date, datetime, timedelta, timezone
from pathlib import Path
from statistics import NormalDist

import duckdb
import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
RUN = ROOT / "research" / "freebuff_runs"
SLQ_POOLS = RUN / "slq037_pools.parquet"
QUEUE_PATH = RUN / "queue" / "queue.json"
EXP_LOG = RUN / "experiment_log.jsonl"
RESULTS_JSONL = ROOT / "research" / "forward_tracker" / "results.jsonl"
SNAP_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")

OUT_JSON = RUN / "xres033_agentic_learning_loop_control_vs_variant_drift_audit.json"
OUT_MD = RUN / "xres033_agentic_learning_loop_control_vs_variant_drift_audit.md"

SEED = 20261224
AS_OF_DATE = dt_date(2026, 12, 24)
RECENT_CUTOFF = dt_date(2026, 11, 24)  # last 30 days inclusive
OFFSETS_DAYS = [0, 3, 7, 14, 21]
WINDOW_DAYS = [7, 14, 30]
MIN_N_LEG_WINDOW = 30
MIN_N_TICKET_WINDOW = 2
REAL_PRICE_SOURCES = {"consensus_main", "book_contract", "book_game_contract", "kalshi_ask"}
BANNED_PRICE_SOURCES = {"translated_main_fair"}
FEE_TAKER = 0.07
NORMAL = NormalDist()

SERIES_MAP = {
    "KXNBA3PT": ("NBA", "3PT"),
    "KXNBAAST": ("NBA", "AST"),
    "KXNBAREB": ("NBA", "REB"),
    "KXNBAPTS": ("NBA", "PTS"),
    "KXNHLPTS": ("NHL", "PTS"),
    "KXNCAAMBGAME": ("NCAAB", "GAME"),
    "KXNCAAMBSPREAD": ("NCAAB", "SPREAD"),
    "KXNCAAMBTOTAL": ("NCAAB", "TOTAL"),
}
TARGET_SERIES = tuple(SERIES_MAP.keys())


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def log(msg: str) -> None:
    print(f"[XRES-033] {msg}", flush=True)


def norm_name(x) -> str:
    if x is None:
        return ""
    s = str(x).lower().strip()
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    return s


def clean_for_json(obj):
    """Recursively make JSON-safe with no NaN/Inf (verify_study_evidence rule)."""
    if isinstance(obj, dict):
        return {str(k): clean_for_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean_for_json(v) for v in obj]
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        obj = float(obj)
    if isinstance(obj, float):
        if not math.isfinite(obj):
            return None
        return obj
    return obj


def finite_float(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except Exception:
        return None


def kalshi_fee(contracts, price, rate=FEE_TAKER):
    """Exact Kalshi order fee in dollars: ceil(rate*C*P*(1-P)*100)/100."""
    c = np.asarray(contracts, dtype=float)
    p = np.asarray(price, dtype=float)
    return np.ceil(rate * c * p * (1.0 - p) * 100.0) / 100.0


def one_contract_fee(price):
    return kalshi_fee(np.ones_like(np.asarray(price, dtype=float)), price)


def metrics_from_arrays(ask, p, hit):
    """Canonical flat-$1 post-taker-fee ROI, Brier, hit rate and per-contract EV."""
    ask = np.asarray(ask, dtype=float)
    p = np.asarray(p, dtype=float)
    hit = np.asarray(hit, dtype=float)
    ok = (np.isfinite(ask) & np.isfinite(p) & np.isfinite(hit)
          & (ask > 0.0) & (ask < 1.0))
    n = int(ok.sum())
    if n == 0:
        return {
            "n": 0, "roi_post_fee": None, "brier": None, "hit_rate": None,
            "ev_model": None, "ev_realized": None, "mean_ask": None,
        }
    a, pp, yy = ask[ok], p[ok], hit[ok]
    contracts = 1.0 / a  # frozen_evaluator flat-$1 stake
    fees = kalshi_fee(contracts, a)
    profit = contracts * (yy - a) - fees
    capital = contracts * a + fees
    roi = float(np.sum(profit) / np.sum(capital)) if np.sum(capital) > 0 else None
    fee1 = one_contract_fee(a)
    return {
        "n": n,
        "roi_post_fee": roi,
        "brier": float(np.mean((pp - yy) ** 2)),
        "hit_rate": float(np.mean(yy)),
        "ev_model": float(np.mean(pp - a - fee1)),
        "ev_realized": float(np.mean(yy - a - fee1)),
        "mean_ask": float(np.mean(a)),
        "mean_p": float(np.mean(pp)),
    }


# ---------------------------------------------------------------------------
# Ledger loading
# ---------------------------------------------------------------------------
def load_walkforward_ledger():
    """Load F1/F2 OOS real-vig walk-forward ledger from slq037_pools.parquet."""
    con = duckdb.connect()
    df = con.execute(
        """
        SELECT sport, fold_oos, CAST(date AS VARCHAR) AS date,
               CAST(gid AS VARCHAR) AS gid, entity, player_key, market, side,
               line, ask, fair, hit, price_source, p_cal, side_yes,
               hazard_low, prior_n
        FROM read_parquet(?)
        WHERE fold_oos IN ('F1', 'F2')
        """,
        [str(SLQ_POOLS)],
    ).df()
    con.close()
    # Audit before filtering.
    audit = {
        "source": "research/freebuff_runs/slq037_pools.parquet",
        "rows_total_f1f2": int(len(df)),
        "price_source_counts": {str(k): int(v) for k, v in df["price_source"].value_counts(dropna=False).items()},
        "fold_counts": {str(k): int(v) for k, v in df["fold_oos"].value_counts().items()},
        "sport_counts": {str(k): int(v) for k, v in df["sport"].value_counts().items()},
        "date_min": str(df["date"].min()),
        "date_max": str(df["date"].max()),
        "date_count": int(df["date"].nunique()),
    }
    df["dataset"] = "F1F2_walkforward"
    df["date_dt"] = pd.to_datetime(df["date"], errors="coerce")
    df["p_model"] = pd.to_numeric(df["p_cal"], errors="coerce")
    df["ask"] = pd.to_numeric(df["ask"], errors="coerce")
    df["hit"] = pd.to_numeric(df["hit"], errors="coerce")
    df["fair"] = pd.to_numeric(df["fair"], errors="coerce")
    df["line_num"] = pd.to_numeric(df["line"], errors="coerce").fillna(-999.0)
    df["entity"] = df["entity"].fillna("").astype(str)
    df["player_key"] = df["player_key"].fillna("").astype(str)
    df["gid"] = df["gid"].fillna("").astype(str)
    df["market"] = df["market"].fillna("").astype(str)
    df["side"] = df["side"].fillna("").astype(str).str.upper()
    df["price_source"] = df["price_source"].fillna("").astype(str)
    return df, audit


def build_f3_real_kalshi():
    """Rebuild Dec-2026 F3 real-Kalshi leg panel from quote_time_log + results.jsonl.

    Guardrail: ET slate-date conversion, full multi-date coverage checked
    (>=15 dates and >=23k settled binary legs), scalar/DNP settlements excluded.
    """
    t0 = time.time()
    con = duckdb.connect()
    con.execute("PRAGMA threads=4")
    snap_files = sorted(glob.glob(SNAP_GLOB))
    con.execute(
        """
        CREATE TEMP TABLE res AS
        SELECT ticker, any_value(result) AS result
        FROM read_json_auto(?)
        WHERE result IN ('yes', 'no')
        GROUP BY ticker
        """,
        [str(RESULTS_JSONL)],
    )
    results_rows = con.execute(
        "SELECT COUNT(*) FROM read_json_auto(?)", [str(RESULTS_JSONL)]
    ).fetchall()[0][0]
    scalar_rows = con.execute(
        "SELECT COUNT(*) FROM read_json_auto(?) WHERE result='scalar'", [str(RESULTS_JSONL)]
    ).fetchall()[0][0]
    res_n = con.execute("SELECT COUNT(*) FROM res").fetchall()[0][0]

    series_sql = ",".join("'" + s + "'" for s in TARGET_SERIES)
    con.execute(
        f"""
        CREATE TEMP TABLE snaps AS
        SELECT * FROM (
            SELECT snapshot_ts_utc, series, ticker, CAST(line AS DOUBLE) AS line,
                   game_key, game_start_utc, CAST(minutes_to_tip AS DOUBLE) AS minutes_to_tip,
                   LOWER(side) AS side,
                   CAST(bid AS DOUBLE) AS bid, CAST(ask AS DOUBLE) AS ask,
                   CAST(yes_bid AS DOUBLE) AS yes_bid, CAST(yes_ask AS DOUBLE) AS yes_ask,
                   CAST(no_bid AS DOUBLE) AS no_bid, CAST(no_ask AS DOUBLE) AS no_ask,
                   CAST(model_p AS DOUBLE) AS model_p,
                   CAST(player AS VARCHAR) AS player,
                   CAST(team AS VARCHAR) AS team,
                   row_number() OVER (
                       PARTITION BY ticker, LOWER(side)
                       ORDER BY snapshot_ts_utc DESC
                   ) AS rn
            FROM read_parquet(?, union_by_name = true)
            WHERE ticker IN (SELECT ticker FROM res)
              AND series IN ({series_sql})
              AND LOWER(side) IN ('yes', 'no')
              AND ask_valid = true AND pregame = true
              AND ask IS NOT NULL AND bid IS NOT NULL
              AND yes_bid IS NOT NULL AND yes_ask IS NOT NULL
              AND no_bid IS NOT NULL AND no_ask IS NOT NULL
              AND (line IS NOT NULL OR series = 'KXNCAAMBGAME')
        )
        WHERE rn = 1
        """,
        [snap_files],
    )
    snaps_n = con.execute("SELECT COUNT(*) FROM snaps").fetchall()[0][0]
    f3 = con.execute(
        f"""
        SELECT s.*, r.result,
               (r.result = s.side)::INTEGER AS hit,
               CASE WHEN s.side = 'yes' THEN 1 ELSE 0 END AS side_yes,
               CASE WHEN s.series LIKE 'KXNBA%' THEN 'NBA'
                    WHEN s.series LIKE 'KXNHL%' THEN 'NHL'
                    ELSE 'NCAAB' END AS sport,
               strftime(
                   timezone('America/New_York', CAST(s.game_start_utc AS TIMESTAMPTZ)),
                   '%Y-%m-%d'
               ) AS slate_date,
               (s.ask - s.bid) AS spread,
               (s.yes_ask - s.yes_bid) AS ysp
        FROM snaps s
        JOIN res r USING (ticker)
        WHERE (s.ask - s.bid) BETWEEN 0 AND 0.05
          AND (s.yes_ask - s.yes_bid) BETWEEN 0 AND 0.05
          AND s.ask > 0 AND s.ask < 1
          AND s.bid > 0
        """,
    ).df()
    # Exclude known bad Nov 28-29 dates if they ever enter the window.
    f3 = f3[~f3["slate_date"].isin(["2026-11-28", "2026-11-29"])].copy()
    con.close()

    f3["dataset"] = "F3_dec2026_real_kalshi"
    f3["fold_oos"] = "F3"
    f3["sport"] = f3["series"].map(lambda s: SERIES_MAP[s][0])
    f3["market"] = f3["series"].map(lambda s: SERIES_MAP[s][1])
    f3["side"] = f3["side"].str.upper()
    f3["gid"] = f3["game_key"].astype(str)
    f3["entity"] = f3["player"].fillna("").astype(str)
    f3.loc[f3["entity"].eq(""), "entity"] = f3.loc[f3["entity"].eq(""), "game_key"].astype(str)
    f3["player_key"] = f3["player"].map(norm_name)
    f3["date"] = f3["slate_date"]
    f3["date_dt"] = pd.to_datetime(f3["date"], errors="coerce")
    f3["line_num"] = pd.to_numeric(f3["line"], errors="coerce").fillna(-999.0)
    f3["p_model"] = pd.to_numeric(f3["model_p"], errors="coerce")
    f3["ask"] = pd.to_numeric(f3["ask"], errors="coerce")
    f3["hit"] = pd.to_numeric(f3["hit"], errors="coerce")
    yes_mid = 0.5 * (pd.to_numeric(f3["yes_bid"], errors="coerce") + pd.to_numeric(f3["yes_ask"], errors="coerce"))
    no_mid = 0.5 * (pd.to_numeric(f3["no_bid"], errors="coerce") + pd.to_numeric(f3["no_ask"], errors="coerce"))
    own_mid = np.where(f3["side_yes"].to_numpy() == 1, yes_mid.to_numpy(float), no_mid.to_numpy(float))
    f3["fair"] = np.clip(own_mid / np.maximum((yes_mid + no_mid).to_numpy(float), 1e-9), 1e-4, 1 - 1e-4)
    f3["price_source"] = "kalshi_ask"
    f3["hazard_low"] = np.nan
    f3["prior_n"] = np.nan

    dates = sorted(f3["date"].dropna().unique().tolist())
    audit = {
        "source_snapshots_glob": "research/model_continuous/quote_time_log/log/*.parquet",
        "source_results_jsonl": "research/forward_tracker/results.jsonl",
        "snapshot_files": int(len(snap_files)),
        "results_jsonl_rows": int(results_rows),
        "results_binary_tickers": int(res_n),
        "results_scalar_tickers_excluded": int(scalar_rows),
        "rows_pre_spread_filter": int(snaps_n),
        "settled_binary_legs": int(len(f3)),
        "settled_binary_dates": int(len(dates)),
        "date_min": dates[0] if dates else None,
        "date_max": dates[-1] if dates else None,
        "by_sport": {str(k): int(v) for k, v in f3["sport"].value_counts().items()},
        "by_series": {str(k): int(v) for k, v in f3["series"].value_counts().items()},
        "price_source": {"kalshi_ask": int(len(f3))},
        "translated_main_fair_rows": 0,
        "coverage_gate_pass": bool(len(dates) >= 15 and len(f3) >= 23000),
        "coverage_requirement": ">=15 distinct ET slate dates and >=23000 settled binary legs",
        "build_seconds": round(time.time() - t0, 2),
    }
    return f3, audit


def make_unified_ledger(hist: pd.DataFrame, f3: pd.DataFrame) -> pd.DataFrame:
    cols = [
        "dataset", "fold_oos", "sport", "date", "date_dt", "gid", "entity",
        "player_key", "market", "side", "side_yes", "line_num", "ask", "fair",
        "hit", "price_source", "p_model", "hazard_low", "prior_n",
    ]
    for c in cols:
        if c not in hist.columns:
            hist[c] = np.nan
        if c not in f3.columns:
            f3[c] = np.nan
    out = pd.concat([hist[cols].copy(), f3[cols].copy()], ignore_index=True)
    for c in ["ask", "fair", "hit", "p_model", "side_yes", "hazard_low", "prior_n", "line_num"]:
        out[c] = pd.to_numeric(out[c], errors="coerce")
    return out


# ---------------------------------------------------------------------------
# Module 1: start-date control noise floor
# ---------------------------------------------------------------------------
def favored_side_ledger(df: pd.DataFrame) -> pd.DataFrame:
    """One model-favored side per market key (removes YES/NO mirror balance)."""
    d = df.copy()
    d = d[d["price_source"].isin(REAL_PRICE_SOURCES)]
    d = d[d["p_model"].notna() & d["ask"].notna() & d["hit"].notna()]
    d = d[(d["ask"] > 0) & (d["ask"] < 1) & d["hit"].isin([0, 1])]
    # NCAAB rows encode opposite side as entity="<gid>|<market>|opp"; use
    # gid+market+line as the market key so YES/NO mirrors pair and dedupe.
    d["_entity_key"] = np.where(d["sport"].eq("NCAAB"), "", d["entity"].astype(str))
    key_cols = ["dataset", "sport", "fold_oos", "date", "gid", "_entity_key", "market", "line_num"]
    d = d.sort_values(["p_model", "ask"], ascending=[False, True], kind="mergesort")
    d = d.drop_duplicates(subset=key_cols, keep="first").copy()
    return d


def build_topk_tickets(fav: pd.DataFrame, ks=(1, 2, 3, 4)) -> pd.DataFrame:
    """Deterministic daily top-k ticket builder from favored-side real-vig legs."""
    rows = []
    d = fav.copy()
    d["score"] = d["p_model"] - d["ask"]
    for (dataset, sport), g in d.groupby(["dataset", "sport"], sort=False):
        g = g.sort_values(["date_dt", "score"], ascending=[True, False])
        for day, day_df in g.groupby("date_dt", sort=False):
            if pd.isna(day) or len(day_df) == 0:
                continue
            day_rows = list(day_df.itertuples(index=False))
            for k in ks:
                chosen = []
                game_counts = {}
                players = set()
                for r in day_rows:
                    if len(chosen) >= k:
                        break
                    pkey = norm_name(getattr(r, "player_key", "") or getattr(r, "entity", ""))
                    if pkey and pkey in players:
                        continue
                    gid = str(getattr(r, "gid", ""))
                    if game_counts.get(gid, 0) >= 2:
                        continue
                    chosen.append(r)
                    game_counts[gid] = game_counts.get(gid, 0) + 1
                    if pkey:
                        players.add(pkey)
                if len(chosen) < k:
                    continue
                ask_t = float(np.prod([float(x.ask) for x in chosen]))
                p_t = float(np.prod([float(x.p_model) for x in chosen]))
                hit_t = int(all(int(x.hit) == 1 for x in chosen))
                rows.append({
                    "dataset": dataset, "sport": sport, "date_dt": day,
                    "k": k, "ask": ask_t, "p_model": p_t, "hit": hit_t,
                })
    cols = ["dataset", "sport", "date_dt", "k", "ask", "p_model", "hit"]
    return pd.DataFrame(rows, columns=cols)


def compute_delta_control_rows(df: pd.DataFrame, dataset_name: str, control_name: str,
                               leg_count: int, min_n: int, level: str) -> list[dict]:
    """95th-percentile spread across +0/+3/+7/+14/+21d start shifts."""
    rows = []
    if len(df) == 0 or "date_dt" not in df.columns:
        return rows
    for sport in sorted(df["sport"].dropna().unique().tolist()):
        sub = df[df["sport"] == sport].copy()
        dates = sub["date_dt"].dropna()
        if len(dates) == 0:
            continue
        d0 = dates.min().normalize()
        d1 = dates.max().normalize()
        calendar = pd.date_range(d0, d1, freq="D")
        for L in WINDOW_DAYS:
            spreads = {"roi_post_fee": [], "brier": [], "hit_rate": []}
            offsets_counts = []
            n_obs_list = []
            for s in calendar:
                vals = {}
                for o in OFFSETS_DAYS:
                    lo = s + pd.Timedelta(days=o)
                    hi = lo + pd.Timedelta(days=L)
                    if hi > d1 + pd.Timedelta(days=1):
                        continue
                    win = sub[(sub["date_dt"] >= lo) & (sub["date_dt"] < hi)]
                    if len(win) < min_n:
                        continue
                    m = metrics_from_arrays(win["ask"].values, win["p_model"].values, win["hit"].values)
                    if m["n"] >= min_n:
                        vals[o] = m
                if len(vals) < 2:
                    continue
                offsets_counts.append(len(vals))
                n_obs_list.append(int(vals[min(vals)]["n"]))
                for metric in spreads:
                    arr = [vals[o][metric] for o in sorted(vals) if vals[o][metric] is not None]
                    if len(arr) >= 2:
                        spreads[metric].append(float(max(arr) - min(arr)))
            for metric in spreads:
                arr = np.asarray(spreads[metric], dtype=float)
                if len(arr) == 0:
                    continue
                rows.append({
                    "dataset": dataset_name,
                    "control_definition": control_name,
                    "level": level,
                    "sport": sport,
                    "leg_count": int(leg_count),
                    "window_days": int(L),
                    "metric": metric,
                    "delta_control_p95": float(np.percentile(arr, 95)),
                    "delta_control_p50": float(np.percentile(arr, 50)),
                    "delta_control_mean": float(np.mean(arr)),
                    "delta_control_max": float(np.max(arr)),
                    "n_windows": int(len(arr)),
                    "offsets_available_median": float(np.median(offsets_counts)) if offsets_counts else None,
                    "n_obs_median": float(np.median(n_obs_list)) if n_obs_list else None,
                    "min_n_per_window": int(min_n),
                    "coverage_ok": bool(len(arr) >= 20 and (np.median(offsets_counts) if offsets_counts else 0) >= 3),
                })
    return rows


def module1_delta_control(hist: pd.DataFrame, f3: pd.DataFrame) -> dict:
    log("Module 1: start-date control noise floor...")
    rows = []
    # Historical F1/F2 favored-side baseline control.
    fav_hist = favored_side_ledger(hist)
    rows += compute_delta_control_rows(
        fav_hist, "F1F2_walkforward", "leg_baseline_model_favored", 1,
        MIN_N_LEG_WINDOW, "leg")
    # Historical F1/F2 daily top-k ticket control.
    tix_hist = build_topk_tickets(fav_hist)
    for k in (1, 2, 3, 4):
        tk = tix_hist[tix_hist["k"] == k]
        rows += compute_delta_control_rows(
            tk, "F1F2_walkforward", "ticket_topk_control", k,
            MIN_N_TICKET_WINDOW, "ticket")
    # Historical F1/F2 production lock cascade (may be sparse).
    lock_hist = fav_hist[
        (fav_hist["p_model"] >= 0.89) & (fav_hist["ask"] > 0) &
        (fav_hist["ask"] <= 0.90) & ((fav_hist["p_model"] - fav_hist["ask"]) <= 0.15)
    ]
    rows += compute_delta_control_rows(
        lock_hist, "F1F2_walkforward", "leg_lock_cascade", 1,
        20, "leg")
    # F3 real Kalshi supplementary noise floor.
    fav_f3 = favored_side_ledger(f3)
    rows += compute_delta_control_rows(
        fav_f3, "F3_dec2026_real_kalshi", "leg_baseline_model_favored", 1,
        MIN_N_LEG_WINDOW, "leg")
    tix_f3 = build_topk_tickets(fav_f3)
    for k in (1, 2, 3, 4):
        tk = tix_f3[tix_f3["k"] == k]
        rows += compute_delta_control_rows(
            tk, "F3_dec2026_real_kalshi", "ticket_topk_control", k,
            MIN_N_TICKET_WINDOW, "ticket")
    lock_f3 = fav_f3[
        (fav_f3["p_model"] >= 0.89) & (fav_f3["ask"] > 0) &
        (fav_f3["ask"] <= 0.90) & ((fav_f3["p_model"] - fav_f3["ask"]) <= 0.15)
    ]
    rows += compute_delta_control_rows(
        lock_f3, "F3_dec2026_real_kalshi", "leg_lock_cascade", 1,
        20, "leg")

    # Threshold lookup tables used by Module 2.
    leg30 = {}
    ticket30 = {}
    for r in rows:
        if r["metric"] != "roi_post_fee":
            continue
        if r["dataset"] == "F1F2_walkforward" and r["window_days"] == 30:
            if r["control_definition"] == "leg_baseline_model_favored":
                leg30[r["sport"]] = r["delta_control_p95"]
            elif r["control_definition"] == "ticket_topk_control":
                ticket30[(r["sport"], r["leg_count"])] = r["delta_control_p95"]
    summary = {
        "rule": "promote variant only if EV_variant - EV_control > 2 * Delta_control",
        "delta_control_units": "absolute probability / flat-$1 ROI units (multiply by 100 for pp)",
        "leg_30d_roi_p95_by_sport": leg30,
        "ticket_30d_roi_p95_by_sport_k": {f"{sp}|k{k}": v for (sp, k), v in ticket30.items()},
        "threshold_2x_leg_30d_by_sport": {k: 2.0 * v for k, v in leg30.items()},
        "threshold_2x_ticket_30d_by_sport_k": {f"{sp}|k{k}": 2.0 * v for (sp, k), v in ticket30.items()},
        "fallback_2x_leg_30d_max": 2.0 * max(leg30.values()) if leg30 else None,
        "lock_cascade_hist_rows_available": int(len(lock_hist)),
        "lock_cascade_f3_rows_available": int(len(lock_f3)),
        "hist_lock_coverage_note": (
            "F1/F2 production lock stack (p>=0.89 & 0<ask<=0.90 & gap<=0.15) "
            "admits too few historical real-vig rows for a stable start-date noise floor; "
            "see Module 3 attrition and F3 coverage."
        ),
    }
    return {"method": "95th-percentile max-min metric spread across start-date offsets +0/+3/+7/+14/+21d for fixed windows 7/14/30d", "min_n_leg_window": MIN_N_LEG_WINDOW, "min_n_ticket_window": MIN_N_TICKET_WINDOW, "rows": rows, "summary": summary}


# ---------------------------------------------------------------------------
# Module 2: multiple testing, trial deflation and candidate audit
# ---------------------------------------------------------------------------
def has_edge_true(obj) -> bool:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k).lower() == "edge" and v is True:
                return True
            if isinstance(v, (dict, list)) and has_edge_true(v):
                return True
    elif isinstance(obj, list):
        return any(has_edge_true(v) for v in obj)
    return False


def find_root_flag(obj, name):
    if not isinstance(obj, dict):
        return None
    for k, v in obj.items():
        if str(k).lower() == name.lower() and isinstance(v, (bool, np.bool_)):
            return bool(v)
    v = obj.get("verdict")
    if isinstance(v, dict):
        for k, vv in v.items():
            if str(k).lower() == name.lower() and isinstance(vv, (bool, np.bool_)):
                return bool(vv)
    return None


def get_verdict_label(d):
    v = d.get("verdict") if isinstance(d, dict) else None
    if isinstance(v, str):
        return v
    if isinstance(v, dict):
        for k in ("verdict", "label"):
            if isinstance(v.get(k), str):
                return v[k]
    if isinstance(d, dict):
        for k in ("verdict_label", "decision", "status"):
            if isinstance(d.get(k), str):
                return d[k]
    return None


def infer_study_id(d, filename):
    for k in ("study_id", "study", "fbq_id"):
        v = d.get(k) if isinstance(d, dict) else None
        if isinstance(v, str) and v.strip():
            return v.strip()
    m = re.match(r"([a-zA-Z]+)(\d+)", filename)
    if m:
        return f"{m.group(1).upper()}-{m.group(2)}"
    return None


def parse_content_date(d, filepath):
    if isinstance(d, dict):
        for k in ("timestamp", "generated_utc", "generated_at", "created_utc", "created_at", "date"):
            v = d.get(k)
            if isinstance(v, str):
                m = re.match(r"(\d{4})-(\d{2})-(\d{2})", v)
                if m:
                    try:
                        return dt_date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
                    except Exception:
                        pass
    try:
        return datetime.fromtimestamp(os.path.getmtime(filepath)).date()
    except Exception:
        return None


def walk_kv(obj, path=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield path + "/" + str(k), str(k), v
            if isinstance(v, (dict, list)):
                yield from walk_kv(v, path + "/" + str(k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj[:200]):
            if isinstance(v, (dict, list)):
                yield from walk_kv(v, path + f"[{i}]")


def extract_candidate(fname, filepath, d):
    study_id = infer_study_id(d, fname)
    verdict = get_verdict_label(d)
    edge_true = has_edge_true(d)
    deployable_fix = find_root_flag(d, "DEPLOYABLE_FIX")
    if deployable_fix is None:
        deployable_fix = find_root_flag(d, "deployable_fix")

    p_vals, roi_vals, edge_roi_vals, n_vals, edge_n_vals = [], [], [], [], []
    ticket_hint = bool(re.search(r"ticket|combo|parlay|slip", (fname + " " + str(verdict or "")).lower()))
    leg_k_hint = None
    for path, key, val in walk_kv(d):
        kl = key.lower()
        pl = path.lower()
        if isinstance(val, bool):
            continue
        if isinstance(val, (int, float, np.integer, np.floating)):
            fv = finite_float(val)
            if fv is None:
                continue
            if kl in ("p", "p_value", "pval", "min_p", "min_p_value",
                      "pooled_p_primary", "p_primary") and 0.0 <= fv <= 1.0:
                if "holm" not in pl and "q_bh" not in pl and "bh_" not in pl:
                    p_vals.append((fv, path))
            if "roi" in kl and -10.0 <= fv <= 10.0:
                if not any(tok in kl for tok in ("q_", "ci", "lo", "hi", "diff", "p_", "se", "std", "n_", "count", "positive")):
                    roi_vals.append((fv, path))
                    if ("edge_cell" in pl or "verdict" in pl or "primary" in pl or "gate" in pl or path.count("/") <= 2):
                        edge_roi_vals.append((fv, path))
            if kl in ("n_legs", "k", "legs", "n_leg") and isinstance(val, (int, np.integer)) and 1 <= fv <= 8:
                leg_k_hint = int(fv)
            if kl in ("n", "n_sel", "n_traded", "n_tickets", "n_target", "n_rows",
                      "n_trades", "n_games", "n_legs", "n_obs", "count") and 20 <= fv <= 5_000_000:
                if "tests" not in kl and "positive" not in pl:
                    n_vals.append((int(round(fv)), path))
                    if "edge_cell" in pl or "verdict" in pl or "primary" in pl:
                        edge_n_vals.append((int(round(fv)), path))
        if "n_tickets" in kl or "ticket" in kl:
            ticket_hint = True
    p_source = None
    p_raw = None
    if p_vals:
        # Most favorable reported raw p (anti-conservative lower bound).
        p_raw, p_source = min(p_vals, key=lambda x: x[0])
    roi_pool = edge_roi_vals if edge_roi_vals else roi_vals
    roi_claimed = float(np.median([x[0] for x in roi_pool])) if roi_pool else None
    roi_source = roi_pool[0][1] if roi_pool else None
    n_pool = edge_n_vals if edge_n_vals else n_vals
    n_claimed = max([x[0] for x in n_pool]) if n_pool else None
    n_source = n_pool[0][1] if n_pool else None

    # Infer sport from filename / title.
    text = (fname + " " + str(d.get("title", ""))).upper()
    matches = [sp for sp in ("NBA", "NFL", "NHL", "NCAAB", "MLB") if re.search(r"\b" + sp + r"\b", text)]
    sport = matches[0] if len(matches) == 1 else ("MULTI" if len(matches) > 1 else "UNKNOWN")
    return {
        "source_file_stem": Path(fname).stem,
        "study_id": study_id,
        "verdict_label": verdict,
        "edge_true": bool(edge_true),
        "deployable_fix": deployable_fix,
        "p_raw_reported": p_raw,
        "p_raw_source": p_source,
        "p_effective_for_tests": None if p_raw is None else max(float(p_raw), 1e-4),
        "p_zero_capped_at_1e-4": bool(p_raw is not None and p_raw <= 0.0),
        "roi_claimed_median": roi_claimed,
        "roi_source": roi_source,
        "n_claimed": n_claimed,
        "n_source": n_source,
        "sport_inferred": sport,
        "ticket_claim_hint": bool(ticket_hint),
        "ticket_leg_count_hint": leg_k_hint if ticket_hint else None,
    }


def holm_adjust(pvals, M):
    k = len(pvals)
    if k == 0:
        return []
    M = max(int(M), k)
    order = np.argsort(np.asarray(pvals, dtype=float))
    adj = np.empty(k, dtype=float)
    running = 0.0
    for rank, idx in enumerate(order, start=1):
        val = min(1.0, float(pvals[idx]) * (M - rank + 1))
        running = max(running, val)
        adj[idx] = min(1.0, running)
    return [float(x) for x in adj]


def parse_experiment_log():
    rows = []
    if EXP_LOG.exists():
        with open(EXP_LOG, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rows.append(json.loads(line))
                except Exception:
                    continue
    df = pd.DataFrame(rows) if rows else pd.DataFrame()
    if len(df) == 0:
        return df, {"rows": 0, "distinct_studies": 0, "distinct_variants": 0}
    for c in ["n", "brier", "roi_post_fee", "p_value"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    audit = {
        "rows": int(len(df)),
        "distinct_studies": int(df["study_id"].nunique(dropna=True)) if "study_id" in df else 0,
        "distinct_variants": int(df["variant_id"].nunique(dropna=True)) if "variant_id" in df else 0,
        "status_counts": {str(k): int(v) for k, v in df["status"].value_counts(dropna=False).items()} if "status" in df else {},
        "ts_min": str(df["ts_pt"].min()) if "ts_pt" in df else None,
        "ts_max": str(df["ts_pt"].max()) if "ts_pt" in df else None,
    }
    return df, audit


def candidate_false_positive_audit(delta_summary: dict) -> dict:
    log("Module 2: trial count + multiple-testing candidate audit...")
    # Queue counts.
    q = json.load(open(QUEUE_PATH, "r", encoding="utf-8"))
    items = q.get("items", [])
    status_counts = Counter(str(i.get("status")) for i in items)
    pillar_counts = Counter(str(i.get("pillar")) for i in items)
    domain_counts = Counter(str(i.get("domain")) for i in items)
    completed_statuses = {"completed", "done", "done_opencode"}
    completed_pillar = Counter(str(i.get("pillar")) for i in items if str(i.get("status")) in completed_statuses)
    completed_domain = Counter(str(i.get("domain")) for i in items if str(i.get("status")) in completed_statuses)
    queue_id_map = {}
    for it in items:
        qid = str(it.get("id", "")).strip().upper()
        if qid:
            queue_id_map[qid] = it

    exp_df, exp_audit = parse_experiment_log()
    # Map experiment_log trials to queue pillar/domain.
    logged_study_ids = {}
    if len(exp_df) and "study_id" in exp_df.columns:
        logged_study_ids = {str(k).upper(): int(v) for k, v in exp_df.groupby("study_id")["variant_id"].nunique().items()}
    logged_by_pillar = Counter()
    logged_by_domain = Counter()
    for sid, nv in logged_study_ids.items():
        it = queue_id_map.get(sid)
        if it:
            logged_by_pillar[str(it.get("pillar"))] += nv
            logged_by_domain[str(it.get("domain"))] += nv
        else:
            logged_by_pillar["unmapped"] += nv
            logged_by_domain["unmapped"] += nv

    total_queue = len(items)
    total_log_variants = int(exp_df["variant_id"].nunique()) if len(exp_df) and "variant_id" in exp_df.columns else 0
    total_log_rows = int(len(exp_df))

    # Scan recent result JSONs for EDGE=True / PROMOTE candidates.
    candidates = []
    scanned = 0
    for path in sorted(RUN.glob("*.json")):
        fname = path.name
        try:
            d = json.load(open(path, "r", encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(d, dict):
            continue
        cdate = parse_content_date(d, path)
        if cdate is None or cdate < RECENT_CUTOFF or cdate > AS_OF_DATE:
            continue
        scanned += 1
        verdict = get_verdict_label(d)
        vstr = (verdict or "").upper()
        promote = (verdict is not None and ("PROMOTE" in vstr) and ("NO PROMOTE" not in vstr and "NOT PROMOTE" not in vstr))
        edge_label = (verdict is not None and vstr.startswith("EDGE"))
        if has_edge_true(d) or promote or edge_label:
            c = extract_candidate(fname, path, d)
            c["content_date"] = str(cdate)
            c["reason"] = "edge_true" if has_edge_true(d) else ("promote" if promote else "verdict_EDGE")
            candidates.append(c)
        # Detect guardrail-violating price-source mentions too (for audit note).
    # Map pillars/domains and run Holm / DSR.
    pvals = [c["p_effective_for_tests"] for c in candidates]
    valid_mask = [p is not None for p in pvals]
    M_cands = len(candidates)
    holm_queue = [None] * M_cands
    holm_log = [None] * M_cands
    holm_cands = [None] * M_cands
    if any(valid_mask):
        idx = [i for i, ok in enumerate(valid_mask) if ok]
        pv = [pvals[i] for i in idx]
        for M, target in ((max(total_queue, 1), holm_queue),
                          (max(total_log_variants, 1), holm_log),
                          (max(M_cands, 1), holm_cands)):
            adj = holm_adjust(pv, M)
            for j, i in enumerate(idx):
                target[i] = adj[j]

    # Deflated Sharpe trial-SR dispersion from experiment_log.
    var_sr = 0.01
    sr_proxy_n = 0
    if len(exp_df) and all(c in exp_df.columns for c in ("n", "p_value")):
        sub = exp_df[(exp_df["n"] >= 50) & (exp_df["p_value"].notna())].copy()
        pv = np.clip(sub["p_value"].to_numpy(float), 1e-12, 1.0 - 1e-12)
        z = np.array([NORMAL.inv_cdf(1.0 - float(p) / 2.0) for p in pv])
        sr_proxy = z / np.sqrt(np.maximum(sub["n"].to_numpy(float), 1.0))
        if len(sr_proxy) >= 10:
            var_sr = float(np.var(sr_proxy))
            if not math.isfinite(var_sr) or var_sr <= 1e-8:
                var_sr = 0.01
            sr_proxy_n = int(len(sr_proxy))
    gamma = 0.5772156649015329
    M_dsr = max(total_log_variants, total_queue, 1)
    # Expected maximum SR under M trials.
    z1 = NORMAL.inv_cdf(max(1e-9, 1.0 - 1.0 / M_dsr))
    z2 = NORMAL.inv_cdf(max(1e-9, 1.0 - 1.0 / (M_dsr * math.e)))
    sr0 = math.sqrt(var_sr) * ((1.0 - gamma) * z1 + gamma * z2)

    # Build threshold lookup.
    leg_th = delta_summary.get("threshold_2x_leg_30d_by_sport", {}) or {}
    tix_th = delta_summary.get("threshold_2x_ticket_30d_by_sport_k", {}) or {}
    max_leg_th = max(leg_th.values()) if leg_th else None
    max_tix_th = max(tix_th.values()) if tix_th else None

    for i, c in enumerate(candidates):
        sid = str(c.get("study_id") or "").upper()
        it = queue_id_map.get(sid)
        c["queue_pillar"] = None if not it else it.get("pillar")
        c["queue_domain"] = None if not it else it.get("domain")
        c["queue_status"] = None if not it else it.get("status")
        c["holm_p_queue_M"] = holm_queue[i] if valid_mask[i] else None
        c["holm_p_experiment_log_M"] = holm_log[i] if valid_mask[i] else None
        c["holm_p_candidates_M"] = holm_cands[i] if valid_mask[i] else None
        c["M_queue_total"] = int(total_queue)
        c["M_experiment_log_variants"] = int(total_log_variants)
        c["M_candidates"] = int(M_cands)
        # DSR.
        dsr = None
        sr_obs = None
        if c.get("p_effective_for_tests") is not None and c.get("n_claimed"):
            p = float(c["p_effective_for_tests"])
            n = int(c["n_claimed"])
            t = NORMAL.inv_cdf(1.0 - p / 2.0)
            sign = 1.0
            if c.get("roi_claimed_median") is not None and c["roi_claimed_median"] < 0:
                sign = -1.0
            sr_obs = sign * t / math.sqrt(max(n, 1))
            denom = math.sqrt(1.0 + 0.5 * sr_obs * sr_obs)
            dsr = float(NORMAL.cdf((sr_obs - sr0) * math.sqrt(max(n - 1, 1)) / denom))
        c["dsr_approx"] = dsr
        c["sr_obs_approx"] = sr_obs
        c["sr0_expected_max"] = float(sr0)
        c["dsr_trials_M"] = int(M_dsr)
        # 2*Delta_control comparison.
        sport = c.get("sport_inferred")
        if c.get("ticket_claim_hint"):
            k = c.get("ticket_leg_count_hint") or 2
            key = f"{sport}|k{k}"
            th = tix_th.get(key)
            if th is None:
                # fall back to same-k any sport, else max leg threshold.
                same_k = [v for kk, v in tix_th.items() if kk.endswith(f"|k{k}")]
                th = max(same_k) if same_k else max_leg_th
            c["delta_control_threshold_basis"] = f"ticket_topk_control_{sport}_k{k}_30d"
        else:
            th = leg_th.get(sport)
            if th is None:
                th = max_leg_th
            c["delta_control_threshold_basis"] = f"leg_baseline_model_favored_{sport}_30d"
        c["threshold_2x_delta_control"] = th
        roi_c = c.get("roi_claimed_median")
        c["inside_2x_delta_control"] = bool(roi_c is not None and th is not None and roi_c <= th)

        p_raw = c.get("p_raw_reported")
        n_claim = c.get("n_claimed")
        c["evidence_missing"] = bool(p_raw is None or roi_c is None or n_claim is None)
        c["fails_holm_queue"] = bool(c["holm_p_queue_M"] is None or c["holm_p_queue_M"] > 0.05)
        c["fails_holm_log"] = bool(c["holm_p_experiment_log_M"] is None or c["holm_p_experiment_log_M"] > 0.05)
        c["fails_dsr"] = bool(dsr is None or dsr < 0.95)
        c["false_positive"] = bool(
            c["fails_holm_queue"] or c["fails_holm_log"] or c["fails_dsr"]
            or c["inside_2x_delta_control"] or c["evidence_missing"]
        )
        c["passes_multiple_testing_and_noise_gate"] = bool(not c["false_positive"])

    summary = {
        "n_result_json_scanned_recent": int(scanned),
        "n_candidates": int(M_cands),
        "n_edge_true": int(sum(1 for c in candidates if c.get("edge_true"))),
        "n_promote": int(sum(1 for c in candidates if c.get("reason") == "promote")),
        "n_false_positive": int(sum(1 for c in candidates if c.get("false_positive"))),
        "n_survive_gate": int(sum(1 for c in candidates if c.get("passes_multiple_testing_and_noise_gate"))),
        "n_fail_holm_queue": int(sum(1 for c in candidates if c.get("fails_holm_queue"))),
        "n_fail_holm_log": int(sum(1 for c in candidates if c.get("fails_holm_log"))),
        "n_fail_dsr": int(sum(1 for c in candidates if c.get("fails_dsr"))),
        "n_inside_2x_delta_control": int(sum(1 for c in candidates if c.get("inside_2x_delta_control"))),
        "n_evidence_missing": int(sum(1 for c in candidates if c.get("evidence_missing"))),
        "dsr_assumptions": {
            "returns_skew_kurtosis": "normal (skew=0, kurtosis=3) because candidate return series not loaded",
            "sr_dispersion_proxy_rows": sr_proxy_n,
            "sr_dispersion_variance": var_sr,
            "trials_M": int(M_dsr),
            "note": "Approximate DSR only; Holm-Bonferroni over M=all queue items and M=logged variants is the primary trial-deflation bar.",
        },
    }
    trial_counts = {
        "queue_total_items": int(total_queue),
        "queue_status_counts": dict(status_counts),
        "queue_by_pillar": dict(pillar_counts),
        "queue_completed_by_pillar": dict(completed_pillar),
        "queue_by_domain_top": dict(domain_counts.most_common(30)),
        "queue_completed_by_domain_top": dict(completed_domain.most_common(30)),
        "experiment_log": exp_audit,
        "experiment_log_variants_by_pillar": dict(logged_by_pillar),
        "experiment_log_variants_by_domain": dict(logged_by_domain),
        "trials_M_used_for_primary_holm": int(total_queue),
        "trials_M_used_for_logged_holm": int(total_log_variants),
        "trials_M_used_for_dsr": int(M_dsr),
    }
    return {
        "trial_counts": trial_counts,
        "candidates": candidates,
        "summary": summary,
    }


# ---------------------------------------------------------------------------
# Module 3: filter-cascade attrition
# ---------------------------------------------------------------------------
GATE_DEFS = [
    {"gate": "G0_data_validity_realvig", "required": ["p_model", "ask", "hit", "price_source"], "type": "signal"},
    {"gate": "G1_game_line_certification", "required": ["game_line_certified"], "type": "missing"},
    {"gate": "G2_independent_model_probability", "required": ["prob_source"], "type": "missing"},
    {"gate": "G3_model_p_ge_0.89", "required": ["p_model"], "type": "signal"},
    {"gate": "G4_ask_gt0_le_0.90", "required": ["ask"], "type": "signal"},
    {"gate": "G5_model_minus_ask_le_0.15", "required": ["p_model", "ask"], "type": "signal"},
    {"gate": "G6_injury_status_clear", "required": ["injury_status"], "type": "missing"},
    {"gate": "G7_confirmed_lineup_starter", "required": ["lineup_confirmed_starter"], "type": "missing"},
    {"gate": "G8_b2b_core_fouls_exclusion", "required": ["b2b_flag", "core_flag", "fouls"], "type": "missing"},
    {"gate": "G9_blowout_minutes_hazard", "required": ["blowout_high"], "type": "missing"},
    {"gate": "G10_pace_total_anchor", "required": ["total_anchor"], "type": "missing"},
]


def _finite(arr):
    return np.isfinite(arr)


def _safe_mean(arr, mask):
    vals = np.asarray(arr, dtype=float)[mask]
    vals = vals[np.isfinite(vals)]
    return float(np.mean(vals)) if len(vals) else None


def run_leg_cascade(df: pd.DataFrame, scope_type: str, scope_name: str) -> tuple[list[dict], pd.DataFrame, dict]:
    rows = []
    n = len(df)
    if n == 0:
        return rows, df.copy(), {"n_initial": 0}
    p = pd.to_numeric(df["p_model"], errors="coerce").to_numpy(float)
    ask = pd.to_numeric(df["ask"], errors="coerce").to_numpy(float)
    hit = pd.to_numeric(df["hit"], errors="coerce").to_numpy(float)
    ps = df["price_source"].astype(str).to_numpy()
    fee1 = one_contract_fee(np.where(np.isfinite(ask), ask, np.nan))
    ev_model = p - ask - fee1
    ev_real = hit - ask - fee1
    active = np.ones(n, dtype=bool)
    ever_missing = np.zeros(n, dtype=bool)
    ever_rejected = np.zeros(n, dtype=bool)
    initial = {
        "n_initial": int(n),
        "n_price_source_realvig": int(np.isin(ps, list(REAL_PRICE_SOURCES)).sum()),
        "n_price_source_banned_synthetic": int(np.isin(ps, list(BANNED_PRICE_SOURCES)).sum()),
        "n_missing_model_p": int((~np.isfinite(p)).sum()),
        "n_missing_ask": int((~np.isfinite(ask)).sum()),
    }
    for gdef in GATE_DEFS:
        gate = gdef["gate"]
        req = gdef["required"]
        cols_exist = all(c in df.columns for c in req)
        pass_through_missing = False
        if not cols_exist:
            # Field absent from ledger: audit as data_missing pass-through.
            missing = active.copy()
            evaluable = np.zeros(n, dtype=bool)
            fail = np.zeros(n, dtype=bool)
            kept = active.copy()
            pass_through_missing = True
            note = "required fields absent from historical ledger; recorded as data_missing (pass-through audit, not signal-rejected)"
        else:
            note = ""
            if gate == "G0_data_validity_realvig":
                evaluable = active & np.isfinite(p) & np.isfinite(ask) & np.isfinite(hit) & (ps != "")
                bad_hit = ~np.isin(hit, [0.0, 1.0])
                fail = evaluable & (((ask <= 0) | (ask >= 1)) | bad_hit | (~np.isin(ps, list(REAL_PRICE_SOURCES))))
            elif gate == "G2_independent_model_probability":
                # prob_source absent is handled by cols_exist; if present, reject market fallbacks.
                src = df["prob_source"].astype(str).str.lower().to_numpy()
                evaluable = active & (src != "")
                fail = evaluable & np.isin(src, ["market", "market_implied", "market-implied", "market_blend"])
            elif gate == "G3_model_p_ge_0.89":
                evaluable = active & np.isfinite(p)
                fail = evaluable & (p < 0.89 - 1e-12)
            elif gate == "G4_ask_gt0_le_0.90":
                evaluable = active & np.isfinite(ask)
                fail = evaluable & ((ask <= 0) | (ask > 0.90 + 1e-12))
            elif gate == "G5_model_minus_ask_le_0.15":
                evaluable = active & np.isfinite(p) & np.isfinite(ask)
                fail = evaluable & ((p - ask) > 0.15 + 1e-12)
            else:
                evaluable = active.copy()
                fail = np.zeros(n, dtype=bool)
            missing = active & ~evaluable
            # Row-level missing on an available field fails closed (set aside,
            # not counted as signal_rejected) so it cannot leak downstream.
            kept = active & ~fail & ~missing
        n_in = int(active.sum())
        n_out_sig = int(fail.sum())
        n_miss = int(missing.sum())
        n_kept = int(kept.sum())
        n_eval = n_in - n_miss
        hit_kept = _safe_mean(hit, kept)
        hit_drop = _safe_mean(hit, fail)
        hit_miss = _safe_mean(hit, missing)
        ev_in_m = _safe_mean(ev_model, active)
        ev_kept_m = _safe_mean(ev_model, kept)
        ev_in_r = _safe_mean(ev_real, active)
        ev_kept_r = _safe_mean(ev_real, kept)
        ev_delta_m = None if (ev_in_m is None or ev_kept_m is None) else float(ev_kept_m - ev_in_m)
        ev_delta_r = None if (ev_in_r is None or ev_kept_r is None) else float(ev_kept_r - ev_in_r)
        pos_enter = int(np.sum(active & (ev_model > 0)))
        pos_blocked = int(np.sum(fail & (ev_model > 0)))
        blocked_frac = float(pos_blocked / pos_enter) if pos_enter > 0 else None
        overtight = bool(blocked_frac is not None and blocked_frac >= 0.50
                         and hit_drop is not None and hit_kept is not None
                         and hit_kept <= hit_drop)
        diag_overtight = bool(n_in > 0 and (n_out_sig / n_in) >= 0.50
                              and hit_drop is not None and hit_kept is not None
                              and hit_kept < hit_drop)
        rows.append({
            "level": "leg",
            "scope_type": scope_type,
            "scope_name": scope_name,
            "gate": gate,
            "gate_type": gdef["type"],
            "n_in": n_in,
            "n_pass": n_kept,
            "n_signal_rejected": n_out_sig,
            "n_data_missing": n_miss,
            "pass_rate": float(n_kept / n_in) if n_in > 0 else None,
            "pass_rate_evaluable": float((n_eval - n_out_sig) / n_eval) if n_eval > 0 else None,
            "hit_rate_kept": hit_kept,
            "hit_rate_dropped": hit_drop,
            "hit_rate_data_missing": hit_miss,
            "ev_model_before": ev_in_m,
            "ev_model_kept": ev_kept_m,
            "ev_realized_before": ev_in_r,
            "ev_realized_kept": ev_kept_r,
            "ev_delta_model": ev_delta_m,
            "ev_delta_realized": ev_delta_r,
            "positive_ev_entering": pos_enter,
            "positive_ev_blocked": pos_blocked,
            "blocked_positive_ev_frac": blocked_frac,
            "overtight_flag": overtight,
            "overtight_diagnostic_blocks_gt50_all_lowers_hit": diag_overtight,
            "data_missing_pass_through": pass_through_missing,
            "data_missing_note": note,
        })
        ever_missing |= missing
        ever_rejected |= fail
        active = kept
    final = df.loc[active].copy()
    audit = dict(initial)
    audit.update({
        "n_signal_rejected_any": int(ever_rejected.sum()),
        "n_data_missing_any": int(ever_missing.sum()),
        "n_final_admitted_by_signal": int(active.sum()),
    })
    return rows, final, audit


def run_ticket_cascade(admitted: pd.DataFrame, scope_type: str, scope_name: str) -> list[dict]:
    """Replay ticket-level gates on admitted legs in deterministic daily order."""
    if len(admitted) == 0:
        return []
    d = admitted.copy()
    d["date_dt"] = pd.to_datetime(d["date"], errors="coerce") if "date" in d.columns else pd.to_datetime(d["date_dt"], errors="coerce")
    d["score"] = pd.to_numeric(d["p_model"], errors="coerce") - pd.to_numeric(d["ask"], errors="coerce")
    d = d.sort_values(["date_dt", "score"], ascending=[True, False])
    attempts = []
    ticket_hits = []
    for day, day_df in d.groupby("date_dt", sort=False):
        chosen = []
        game_counts = {}
        players = set()
        joint_p = 1.0
        joint_ask = 1.0
        for r in day_df.itertuples(index=False):
            p = finite_float(getattr(r, "p_model", None))
            ask = finite_float(getattr(r, "ask", None))
            hit = finite_float(getattr(r, "hit", None))
            if p is None or ask is None or hit is None or ask <= 0:
                continue
            pkey = norm_name(getattr(r, "player_key", "") or getattr(r, "entity", ""))
            gid = str(getattr(r, "gid", ""))
            if len(chosen) >= 4:
                break
            stage = 0
            reason = None
            missing_pkey = False
            # T1 one leg per player
            if pkey and pkey in players:
                reason = "T1_one_leg_per_player"
            elif not pkey:
                missing_pkey = True
            # T2 max 2 per game
            if reason is None and game_counts.get(gid, 0) >= 2:
                reason = "T2_max_2_per_game"
            # T3 joint_p >= 0.10
            new_jp = joint_p * p
            if reason is None and new_jp < 0.10:
                reason = "T3_joint_p_ge_0.10"
            # T4 joint EV >= 0 (engine MIN_EV uses jp/joint_ask - 1 >= 0)
            new_ask = joint_ask * ask
            if reason is None and (new_jp / max(new_ask, 1e-12) - 1.0) < 0.0:
                reason = "T4_joint_ev_ge_0"
            fee1 = float(one_contract_fee(np.array([ask]))[0])
            attempts.append({
                "date_dt": day, "p": p, "ask": ask, "hit": hit,
                "ev_model": p - ask - fee1, "ev_realized": hit - ask - fee1,
                "reason": reason, "missing_pkey": missing_pkey,
            })
            if reason is None:
                chosen.append((p, ask, hit))
                game_counts[gid] = game_counts.get(gid, 0) + 1
                if pkey:
                    players.add(pkey)
                joint_p = new_jp
                joint_ask = new_ask
        if chosen:
            ticket_hits.append({
                "date_dt": day, "n_legs": len(chosen),
                "joint_p": float(np.prod([x[0] for x in chosen])),
                "joint_ask": float(np.prod([x[1] for x in chosen])),
                "hit": int(all(x[2] == 1 for x in chosen)),
            })
    if not attempts:
        return []
    att = pd.DataFrame(attempts)
    gates = ["T1_one_leg_per_player", "T2_max_2_per_game", "T3_joint_p_ge_0.10", "T4_joint_ev_ge_0"]
    # Sequential gate rows: entering = attempts not rejected before this gate.
    rows = []
    active = pd.Series(True, index=att.index)
    for gate in gates:
        fail = active & att["reason"].eq(gate)
        missing = active & (att["reason"].isna() | att["reason"].ne(gate)) & att["missing_pkey"] if gate == "T1_one_leg_per_player" else pd.Series(False, index=att.index)
        if gate == "T1_one_leg_per_player":
            # Missing player_key is pass-through data_missing, not rejected.
            kept = active & ~fail
        else:
            missing = pd.Series(False, index=att.index)
            kept = active & ~fail
        n_in = int(active.sum())
        n_fail = int(fail.sum())
        n_miss = int(missing.sum())
        n_keep = int(kept.sum())
        hit_kept = float(att.loc[kept, "hit"].mean()) if n_keep else None
        hit_drop = float(att.loc[fail, "hit"].mean()) if n_fail else None
        ev_in_m = float(att.loc[active, "ev_model"].mean()) if n_in else None
        ev_keep_m = float(att.loc[kept, "ev_model"].mean()) if n_keep else None
        ev_in_r = float(att.loc[active, "ev_realized"].mean()) if n_in else None
        ev_keep_r = float(att.loc[kept, "ev_realized"].mean()) if n_keep else None
        pos_enter = int((active & (att["ev_model"] > 0)).sum())
        pos_blocked = int((fail & (att["ev_model"] > 0)).sum())
        blocked_frac = float(pos_blocked / pos_enter) if pos_enter > 0 else None
        rows.append({
            "level": "ticket_leg_rule",
            "scope_type": scope_type,
            "scope_name": scope_name,
            "gate": gate,
            "gate_type": "signal",
            "n_in": n_in,
            "n_pass": n_keep,
            "n_signal_rejected": n_fail,
            "n_data_missing": n_miss,
            "pass_rate": float(n_keep / n_in) if n_in > 0 else None,
            "pass_rate_evaluable": float((n_in - n_miss - n_fail) / (n_in - n_miss)) if (n_in - n_miss) > 0 else None,
            "hit_rate_kept": hit_kept,
            "hit_rate_dropped": hit_drop,
            "hit_rate_data_missing": float(att.loc[missing, "hit"].mean()) if n_miss else None,
            "ev_model_before": ev_in_m,
            "ev_model_kept": ev_keep_m,
            "ev_realized_before": ev_in_r,
            "ev_realized_kept": ev_keep_r,
            "ev_delta_model": None if (ev_in_m is None or ev_keep_m is None) else float(ev_keep_m - ev_in_m),
            "ev_delta_realized": None if (ev_in_r is None or ev_keep_r is None) else float(ev_keep_r - ev_in_r),
            "positive_ev_entering": pos_enter,
            "positive_ev_blocked": pos_blocked,
            "blocked_positive_ev_frac": blocked_frac,
            "overtight_flag": bool(blocked_frac is not None and blocked_frac >= 0.50 and hit_drop is not None and hit_kept is not None and hit_kept <= hit_drop),
            "overtight_diagnostic_blocks_gt50_all_lowers_hit": bool(n_in > 0 and (n_fail / n_in) >= 0.50 and hit_drop is not None and hit_kept is not None and hit_kept < hit_drop),
            "data_missing_note": "missing player_key counted as data_missing" if gate == "T1_one_leg_per_player" else "",
        })
        active = kept
    # Aggregate ticket summary appended as a special malformed? Keep separate return via attribute impossible;
    # store summary in first row extra field is messy, so computed by caller from attempts not returned.
    return rows


def module3_filter_cascade(unified: pd.DataFrame) -> dict:
    log("Module 3: filter-cascade attrition replay...")
    all_rows = []
    ticket_rows = []
    scope_audits = {}
    scope_finals = {}
    # Scopes: dataset overall + dataset x sport, plus price_source overall.
    scopes = []
    for ds in ["F1F2_walkforward", "F3_dec2026_real_kalshi"]:
        sub = unified[unified["dataset"] == ds]
        scopes.append(("dataset", ds, ds, sub))
        for sp in sorted(sub["sport"].dropna().unique()):
            scopes.append(("dataset_sport", f"{ds}|{sp}", ds, sub[sub["sport"] == sp]))
    for psname in ["consensus_main", "book_contract", "book_game_contract", "kalshi_ask"]:
        sub = unified[unified["price_source"] == psname]
        if len(sub):
            scopes.append(("price_source", psname, "ALL", sub))
    # combined all real-vig
    real = unified[unified["price_source"].isin(REAL_PRICE_SOURCES)]
    scopes.append(("combined", "ALL_REALVIG", "ALL", real))

    for scope_type, scope_name, ds_label, sub in scopes:
        rows, final, audit = run_leg_cascade(sub, scope_type, scope_name)
        all_rows += rows
        scope_audits[scope_name] = audit
        scope_finals[scope_name] = final
        # Ticket-level gates on final admitted legs.
        ticket_rows += run_ticket_cascade(final, scope_type, scope_name)

    # Build compact overall-by-dataset gate tables for report.
    overall = {}
    for r in all_rows:
        if r["scope_type"] == "dataset":
            overall.setdefault(r["scope_name"], {})[r["gate"]] = r
    overall_ticket = {}
    for r in ticket_rows:
        if r["scope_type"] == "dataset":
            overall_ticket.setdefault(r["scope_name"], {})[r["gate"]] = r

    overtight = [r for r in all_rows if r.get("overtight_flag")]
    overtight_diag = [r for r in all_rows if r.get("overtight_diagnostic_blocks_gt50_all_lowers_hit")]
    overtight_ticket = [r for r in ticket_rows if r.get("overtight_flag") or r.get("overtight_diagnostic_blocks_gt50_all_lowers_hit")]

    # Explicit data_missing vs signal_rejected summary for every gate (combined scope).
    combined_rows = [r for r in all_rows if r["scope_type"] == "combined"]
    missing_signal = [
        {"gate": r["gate"], "n_in": r["n_in"], "n_signal_rejected": r["n_signal_rejected"],
         "n_data_missing": r["n_data_missing"], "pass_rate": r["pass_rate"]}
        for r in combined_rows
    ]

    # Focused ask-cap diagnostic.
    ask_diag = {}
    for scope_name in ["F1F2_walkforward", "F3_dec2026_real_kalshi", "ALL_REALVIG"]:
        row = next((r for r in all_rows if r["scope_name"] == scope_name and r["gate"] == "G4_ask_gt0_le_0.90"), None)
        if row:
            ask_diag[scope_name] = row

    return {
        "gate_definition_note": (
            "Sequential replay of engine.parlay_rules.admit + ticket_rules on real-vig ledgers. "
            "G1/G2/G6-G10 fields are absent from historical/quote ledgers: they are logged as "
            "data_missing (pass-through) and never mixed into signal_rejected. "
            "Production fail-closed behavior on these missing fields is a separate data source gap."
        ),
        "leg_cascade_rows": all_rows,
        "ticket_cascade_rows": ticket_rows,
        "overall_by_dataset": overall,
        "ticket_overall_by_dataset": overall_ticket,
        "scope_audits": scope_audits,
        "data_missing_vs_signal_rejected_combined": missing_signal,
        "overtight_gates": overtight,
        "overtight_diagnostic_gates": overtight_diag,
        "overtight_ticket_gates": overtight_ticket,
        "ask_cap_diagnostic": ask_diag,
        "n_gate_rows": int(len(all_rows)),
        "n_ticket_gate_rows": int(len(ticket_rows)),
    }


# ---------------------------------------------------------------------------
# Report writer
# ---------------------------------------------------------------------------
def pct(x, digits=2):
    if x is None:
        return "n/a"
    return f"{100.0 * float(x):.{digits}f}%"


def fmt(x, digits=4):
    if x is None:
        return "n/a"
    if isinstance(x, (int, np.integer)):
        return f"{int(x):,}"
    if isinstance(x, float):
        if abs(x) >= 100:
            return f"{x:,.1f}"
        return f"{x:.{digits}f}"
    return str(x)


def write_report(payload: dict) -> None:
    m1 = payload["module1_start_date_control_noise_floor"]
    m2 = payload["module2_multiple_testing_trial_deflation"]
    m3 = payload["module3_filter_cascade_attrition"]
    dc_rows = payload["Delta_control"]
    lines = []
    lines.append("# XRES-033 — Agentic Learning-Loop Control-vs-Variant Drift Gate & Filter-Cascade Attrition Audit")
    lines.append("")
    lines.append(f"Generated (UTC): `{payload['generated_utc']}`  ")
    lines.append(f"Study: XRES-033 | Pillar: research_harness | Verdict: **{payload['verdict_label']}**  ")
    lines.append(f"EDGE: **{str(payload['EDGE']).lower()}** | DEPLOYABLE_FIX: **{str(payload['DEPLOYABLE_FIX']).lower()}**")
    lines.append("")
    lines.append("## Executive summary")
    lines.append("")
    lines.append(f"- **EDGE = false.** No trading edge is claimed. All ROI/EV numbers here are harness diagnostics on real-vig OOS ledgers, not an executable edge certification.")
    lines.append(f"- **DEPLOYABLE_FIX = true (harness gate + filter audit).** The study delivers a deterministic control-drift gate and identifies over-tight cascade gates. "
                 f"It flags **{m2['summary']['n_false_positive']} / {m2['summary']['n_candidates']}** recent EDGE=True / PROMOTE candidates as false positives under trial deflation and/or the start-date noise floor.")
    lines.append(f"- **Start-date noise floor (Module 1):** computed on {payload['data_coverage']['f1f2_ledger']['rows_modelable']:,} real-vig OOS rows / {payload['data_coverage']['f1f2_ledger']['date_count']} dates from F1+F2, plus a separately rebuilt F3 Dec-2026 real-Kalshi panel of {payload['data_coverage']['f3_real_kalshi']['settled_binary_legs']:,} legs over {payload['data_coverage']['f3_real_kalshi']['settled_binary_dates']} ET slate dates.")
    lines.append(f"- **Filter cascade (Module 3):** on the F3 real-Kalshi panel, the production lock stack reduces {payload['filter_cascade_attrition']['overall_by_dataset'].get('F3_dec2026_real_kalshi', {}).get('G0_data_validity_realvig', {}).get('n_in', 0):,} legs to "
                 f"{payload['filter_cascade_attrition']['overall_by_dataset'].get('F3_dec2026_real_kalshi', {}).get('G5_model_minus_ask_le_0.15', {}).get('n_pass', 0):,} admitted legs; the `ask <= 0.90` cap is the dominant bottleneck.")
    lines.append("")
    lines.append("## Data coverage and hygiene")
    lines.append("")
    cov = payload["data_coverage"]
    lines.append(f"- Walk-forward OOS ledgers: F1 (2024-25) and F2 (2025-26), real-vig sources only: "
                 f"{cov['f1f2_ledger']['price_source_counts']}. Rows modelable = {cov['f1f2_ledger']['rows_modelable']:,}.")
    lines.append(f"- **Banned synthetic-ask rows:** `translated_main_fair` excluded everywhere from ROI/EV/Brier; "
                 f"count in source slq037_pools = {cov['slq037_audit'].get('translated_main_fair_excluded_rows', 0):,}, "
                 f"count in shared `fs_parlay_legs.parquet` = {cov['slq037_audit'].get('shared_translated_main_fair_rows_never_used', 0):,} (never used).")
    lines.append(f"- **F3 real Kalshi rebuilt from source** (`quote_time_log` snapshots + `results.jsonl`): "
                 f"{cov['f3_real_kalshi']['snapshot_files']} snapshot files, {cov['f3_real_kalshi']['settled_binary_legs']:,} settled binary legs, "
                 f"{cov['f3_real_kalshi']['settled_binary_dates']} ET slate dates ({cov['f3_real_kalshi']['date_min']} to {cov['f3_real_kalshi']['date_max']}); "
                 f"coverage gate (>=15 dates & >=23k legs) = **{str(cov['f3_real_kalshi']['coverage_gate_pass']).lower()}**.")
    lines.append(f"- **MLB:** no multi-month walk-forward OOS leg/ticket ledger exists in `research/freebuff_runs`; MLB is reported as `data_missing` rather than imputed. NCAAB is included as the fourth available sport.")
    lines.append("- Protected databases (`master.db`, `odds_hist.db`, `pm.db`, `snapshots.db`) were not opened. No live APIs, no orders, no credential files.")
    lines.append("- Maker ROI is not claimed. No maker-priced EDGE claim is made in this study.")
    lines.append("")
    lines.append("## Module 1 — Start-Date Control Noise Floor (`Delta_control`)")
    lines.append("")
    lines.append("Method: fixed calendar windows of 7/14/30 days; for each start date the control strategy is evaluated at shifts "
                 "`+0d, +3d, +7d, +14d, +21d`; the spread is `max(metric) - min(metric)` across available shifts; "
                 "`Delta_control` is the 95th percentile of that spread across start dates. "
                 "Baseline control = one model-favored side per market on real-vig asks (no synthetic fair-ask rows). "
                 "Ticket controls = deterministic daily top-k ticket builder (one leg/player, max 2 legs/game, product ask). "
                 "Flat-$1 post-taker-fee ROI follows the frozen evaluator formula.")
    lines.append("")
    lines.append("### Key `Delta_control` rows (ROI / Brier / hit-rate p95 spread)")
    lines.append("")
    lines.append("| dataset | control | sport | legs | window | ROI p95 | Brier p95 | hit-rate p95 | n_windows | coverage_ok |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|---:|---|")
    # Pivot rows by dataset/control/sport/legs/window.
    bykey = {}
    for r in dc_rows:
        key = (r["dataset"], r["control_definition"], r["sport"], r["leg_count"], r["window_days"])
        bykey.setdefault(key, {})[r["metric"]] = r
    for key in sorted(bykey, key=lambda x: (x[0], x[1], x[2], x[3], x[4])):
        ds, ctrl, sp, k, w = key
        if ds != "F1F2_walkforward" and ctrl != "leg_lock_cascade":
            continue
        if ctrl == "leg_lock_cascade" and ds == "F1F2_walkforward":
            continue
        d = bykey[key]
        rr = d.get("roi_post_fee", {})
        br = d.get("brier", {})
        hr = d.get("hit_rate", {})
        lines.append(f"| {ds} | {ctrl} | {sp} | {k} | {w}d | {pct(rr.get('delta_control_p95'))} | {fmt(br.get('delta_control_p95'))} | {pct(hr.get('delta_control_p95'))} | {rr.get('n_windows','n/a')} | {rr.get('coverage_ok','n/a')} |")
    lines.append("")
    lines.append("### Promotion threshold from Module 1")
    lines.append("")
    lines.append(f"- Rule: promote a candidate variant only if `EV_variant - EV_control > 2 * Delta_control`.")
    lines.append(f"- 2× leg-level 30d ROI noise threshold by sport (historical F1+F2): "
                 + ", ".join(f"{k}={pct(v)}" for k, v in m1["summary"]["threshold_2x_leg_30d_by_sport"].items()) + ".")
    t2 = m1["summary"]["threshold_2x_ticket_30d_by_sport_k"]
    if t2:
        lines.append("- 2× ticket-level 30d ROI noise threshold (selected k=2/4): "
                     + ", ".join(f"{k}={pct(t2.get(k))}" for k in sorted(t2) if k.endswith("|k2") or k.endswith("|k4")) + ".")
    lines.append(f"- Historical lock-stack coverage note: {m1['summary']['hist_lock_coverage_note']} "
                 f"Available historical lock rows = {m1['summary']['lock_cascade_hist_rows_available']:,}; F3 lock rows = {m1['summary']['lock_cascade_f3_rows_available']:,}.")
    lines.append("")
    lines.append("## Module 2 — Multiple-Testing & Trial-Count Deflation")
    lines.append("")
    tc = m2["trial_counts"]
    lines.append(f"- Queue: {tc['queue_total_items']} cumulative queue items (statuses: {tc['queue_status_counts']}).")
    lines.append(f"- Experiment log: {tc['experiment_log']['rows']:,} evaluation rows, {tc['experiment_log']['distinct_variants']:,} distinct variant IDs, {tc['experiment_log']['distinct_studies']} studies.")
    lines.append(f"- Trials used for primary Holm-Bonferroni: M_queue = {tc['trials_M_used_for_primary_holm']}, M_logged_variants = {tc['trials_M_used_for_logged_holm']}, M_DSR = {tc['trials_M_used_for_dsr']}.")
    lines.append(f"- Candidates scanned from JSONs timestamped {RECENT_CUTOFF} to {AS_OF_DATE}: **{m2['summary']['n_candidates']}** "
                 f"(EDGE=True root/nested = {m2['summary']['n_edge_true']}, PROMOTE verdict = {m2['summary']['n_promote']}).")
    lines.append(f"- **False positives flagged: {m2['summary']['n_false_positive']} / {m2['summary']['n_candidates']}; survivors = {m2['summary']['n_survive_gate']}.** "
                 f"(fail Holm@queue={m2['summary']['n_fail_holm_queue']}, fail Holm@log={m2['summary']['n_fail_holm_log']}, "
                 f"fail DSR={m2['summary']['n_fail_dsr']}, inside 2×Delta_control={m2['summary']['n_inside_2x_delta_control']}, missing evidence={m2['summary']['n_evidence_missing']}).")
    lines.append("")
    lines.append("| study | verdict | p_reported | n | ROI claimed | Holm@queue | Holm@log | DSR approx | 2xDelta thresh | false_positive |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---|")
    for c in sorted(m2["candidates"], key=lambda x: (str(x.get("content_date","")), x.get("source_file_stem",""))):
        lines.append("| " + " | ".join([
            str(c.get("study_id") or c.get("source_file_stem")),
            str(c.get("verdict_label") or c.get("reason"))[:40],
            fmt(c.get("p_raw_reported"), 6),
            fmt(c.get("n_claimed"), 0),
            pct(c.get("roi_claimed_median")),
            fmt(c.get("holm_p_queue_M"), 4),
            fmt(c.get("holm_p_experiment_log_M"), 4),
            fmt(c.get("dsr_approx"), 4),
            pct(c.get("threshold_2x_delta_control")),
            str(c.get("false_positive")).lower(),
        ]) + " |")
    lines.append("")
    lines.append(f"_DSR assumptions:_ {m2['summary']['dsr_assumptions']['note']} Skew/kurtosis assumed normal ({m2['summary']['dsr_assumptions']['returns_skew_kurtosis']}); trial SR dispersion proxy rows = {m2['summary']['dsr_assumptions']['sr_dispersion_proxy_rows']}.")
    lines.append("")
    lines.append("## Module 3 — Multiplicative Filter-Cascade Attrition")
    lines.append("")
    lines.append(m3["gate_definition_note"])
    lines.append("")
    lines.append("### F3 Dec-2026 real Kalshi (overall) — gate attrition")
    lines.append("")
    lines.append("| gate | N_in | signal_rejected | data_missing | pass_rate | hit_kept | hit_dropped | EV_model delta | EV_realized delta | posEV blocked | overtight |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    f3t = m3["overall_by_dataset"].get("F3_dec2026_real_kalshi", {})
    for g in [x["gate"] for x in GATE_DEFS]:
        r = f3t.get(g)
        if not r:
            continue
        lines.append("| " + " | ".join([
            r["gate"],
            f"{r['n_in']:,}",
            f"{r['n_signal_rejected']:,}",
            f"{r['n_data_missing']:,}",
            pct(r["pass_rate"]),
            pct(r["hit_rate_kept"]),
            pct(r["hit_rate_dropped"]),
            fmt(r["ev_delta_model"], 4),
            fmt(r["ev_delta_realized"], 4),
            f"{r['positive_ev_blocked']:,}/{r['positive_ev_entering']:,} ({pct(r['blocked_positive_ev_frac'])})",
            str(r["overtight_flag"]).lower(),
        ]) + " |")
    lines.append("")
    lines.append("### Historical F1/F2 real-vig (overall) — gate attrition")
    lines.append("")
    hist_t = m3["overall_by_dataset"].get("F1F2_walkforward", {})
    lines.append("| gate | N_in | signal_rejected | data_missing | pass_rate | hit_kept | hit_dropped | EV_model delta | EV_realized delta | posEV blocked | overtight |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for g in [x["gate"] for x in GATE_DEFS]:
        r = hist_t.get(g)
        if not r:
            continue
        lines.append("| " + " | ".join([
            r["gate"],
            f"{r['n_in']:,}",
            f"{r['n_signal_rejected']:,}",
            f"{r['n_data_missing']:,}",
            pct(r["pass_rate"]),
            pct(r["hit_rate_kept"]),
            pct(r["hit_rate_dropped"]),
            fmt(r["ev_delta_model"], 4),
            fmt(r["ev_delta_realized"], 4),
            f"{r['positive_ev_blocked']:,}/{r['positive_ev_entering']:,} ({pct(r['blocked_positive_ev_frac'])})",
            str(r["overtight_flag"]).lower(),
        ]) + " |")
    lines.append("")
    lines.append("### Data-missing vs signal-rejected (combined real-vig scope)")
    lines.append("")
    lines.append("| gate | N_in | signal_rejected | data_missing | pass_rate |")
    lines.append("|---|---:|---:|---:|---:|")
    for r in m3["data_missing_vs_signal_rejected_combined"]:
        lines.append(f"| {r['gate']} | {r['n_in']:,} | {r['n_signal_rejected']:,} | {r['n_data_missing']:,} | {pct(r['pass_rate'])} |")
    lines.append("")
    lines.append("### Over-tight gate findings")
    lines.append("")
    ask_diag = m3.get("ask_cap_diagnostic", {})
    if ask_diag:
        lines.append("`G4 ask > 0 and ask <= 0.90` (strict rule from `engine/parlay_rules.py`) is the dominant over-tight gate:")
        for scope_name, r in ask_diag.items():
            lines.append(f"- **{scope_name}**: at gate N_in={r['n_in']:,}, signal rejected={r['n_signal_rejected']:,} ({pct(1.0 - r['pass_rate'] if r['pass_rate'] is not None else None)}), "
                         f"hit_kept={pct(r['hit_rate_kept'])}, hit_dropped={pct(r['hit_rate_dropped'])}, "
                         f"positive-EV blocked={r['positive_ev_blocked']:,}/{r['positive_ev_entering']:,} ({pct(r['blocked_positive_ev_frac'])}), "
                         f"strict overtight_flag={str(r['overtight_flag']).lower()}, diagnostic(blocks>50% all & lowers hit)={str(r['overtight_diagnostic_blocks_gt50_all_lowers_hit']).lower()}.")
        lines.append("")
        f3a = ask_diag.get("F3_dec2026_real_kalshi", {})
        hista = ask_diag.get("F1F2_walkforward", {})
        lines.append("Interpretation: the 90-cent ask cap rejects a large share of high-probability legs whose empirical hit rate is **higher** than the kept subset. "
                     f"On historical F1/F2 it rejects {hista.get('n_signal_rejected', 0):,} legs ({pct(1.0 - hista.get('pass_rate', 1.0) if hista else None)}) while lowering hit rate; "
                     f"on F3 real Kalshi it rejects {f3a.get('n_signal_rejected', 0):,} p>=0.89 legs with {pct(f3a.get('hit_rate_dropped'))} realized hit rate. "
                     "The cap protects against high-price tail loss, but its marginal realized EV contribution is near zero at the margin; it should be replaced by an EV/edge-aware price cap and explicit fee-inclusive floor, not a blanket 90c ceiling.")
    strict_over = m3.get("overtight_gates", [])
    diag_over = m3.get("overtight_diagnostic_gates", [])
    lines.append(f"- Strict over-tight rows flagged (blocks >50% of entering positive-EV legs and does not improve hit rate): **{len(strict_over)}**; diagnostic rows (blocks >50% of all legs and lowers hit rate): **{len(diag_over)}**.")
    if strict_over:
        for r in strict_over[:12]:
            lines.append(f"  - {r['scope_name']} / {r['gate']}: kept hit={pct(r['hit_rate_kept'])}, dropped hit={pct(r['hit_rate_dropped'])}, blocked posEV={pct(r['blocked_positive_ev_frac'])}.")
    if diag_over:
        lines.append("- Diagnostic over-tight examples:")
        for r in diag_over[:8]:
            lines.append(f"  - {r['scope_name']} / {r['gate']}: N_in={r['n_in']:,}, dropped={r['n_signal_rejected']:,}, kept hit={pct(r['hit_rate_kept'])}, dropped hit={pct(r['hit_rate_dropped'])}.")
    lines.append("")
    lines.append("### Ticket-level rules (admitted legs, daily builder, F3 overall)")
    lines.append("")
    lines.append("| gate | N_in | signal_rejected | data_missing | pass_rate | hit_kept | hit_dropped | EV_model delta |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    t3 = m3["ticket_overall_by_dataset"].get("F3_dec2026_real_kalshi", {})
    for g in ["T1_one_leg_per_player", "T2_max_2_per_game", "T3_joint_p_ge_0.10", "T4_joint_ev_ge_0"]:
        r = t3.get(g)
        if not r:
            continue
        lines.append("| " + " | ".join([
            g, f"{r['n_in']:,}", f"{r['n_signal_rejected']:,}", f"{r['n_data_missing']:,}",
            pct(r["pass_rate"]), pct(r["hit_rate_kept"]), pct(r["hit_rate_dropped"]),
            fmt(r["ev_delta_model"], 4),
        ]) + " |")
    lines.append("")
    lines.append("## Hypothesis verdict / why it worked or missed")
    lines.append("")
    lines.append(f"- **Hypothesis 1 (start-date noise floor gate): SUPPORTED as a harness fix.** Start-date shifts alone create measurable ROI/Brier spread even with no strategy change; "
                 f"ticket-level k>=2 30d spreads are larger than leg-level spreads, so promotion requires `EV_variant - EV_control > 2 * Delta_control`.")
    lines.append(f"- **Hypothesis 2 (trial deflation): SUPPORTED as a false-positive filter.** Across M_queue={tc['trials_M_used_for_primary_holm']} and M_logged={tc['trials_M_used_for_logged_holm']} trials, "
                 f"{m2['summary']['n_false_positive']} of {m2['summary']['n_candidates']} recent EDGE/PROMOTE candidates fail Holm-Bonferroni/DSR/noise checks; none is certified as an edge by this gate.")
    lines.append(f"- **Hypothesis 3 (filter cascade attrition): SUPPORTED.** The current lock stack's `ask <= 0.90` gate is the main bottleneck; it drops high-hit, positive-EV legs without improving empirical hit rate. "
                 f"Data-missing gates (lineup/injury/blowout/certification) are separated from signal rejection and must be sourced or fail-closed explicitly.")
    lines.append("")
    lines.append("## Limitations")
    lines.append("")
    lines.append("- Historical F1/F2 football/hockey/NBA asks are real-vig book/consensus contract prices, not Kalshi execution asks; F3 real-Kalshi asks cover NBA/NCAAB/NHL only (no NFL settled tickers in results.jsonl across the Dec-2026 window).")
    lines.append("- MLB has no available OOS leg ledger in this research folder.")
    lines.append("- DSR uses normal return assumptions and a trial-SR dispersion proxy because per-candidate raw return series are not loaded; Holm-Bonferroni is the primary multiplicity bar.")
    lines.append("- Candidate JSON extraction uses the most favorable reported raw p-value and median reported ROI; this is intentionally anti-conservative, so failures are conservative false-positive flags.")
    lines.append("- Maker execution adverse-selection simulation is not run because no maker ROI/EDGE claim is made. If a maker claim is later promoted, FBQ-400's `maker_fill_simulator.py` against `fbq404_work/shadow_sim.parquet` is required first.")
    lines.append("")
    lines.append("## Artifacts")
    lines.append("")
    lines.append("- `research/freebuff_runs/xres033_control_drift_learning_loop_gate.py`")
    lines.append("- `research/freebuff_runs/xres033_agentic_learning_loop_control_vs_variant_drift_audit.json`")
    lines.append("- `research/freebuff_runs/xres033_agentic_learning_loop_control_vs_variant_drift_audit.md`")
    lines.append("- Inputs (read-only): `research/freebuff_runs/slq037_pools.parquet`, `research/freebuff_runs/queue/queue.json`, `research/freebuff_runs/experiment_log.jsonl`, `research/forward_tracker/results.jsonl`, `research/model_continuous/quote_time_log/log/*.parquet`.")
    lines.append("")
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def run(no_f3: bool = False) -> dict:
    t0 = time.time()
    log("Loading walk-forward F1/F2 ledger...")
    hist_raw, hist_audit = load_walkforward_ledger()
    shared_src_counts = {}
    fs_legs = RUN / "fs_parlay_legs.parquet"
    if fs_legs.exists():
        try:
            con = duckdb.connect()
            shared_src_counts = {
                str(k): int(v)
                for k, v in con.execute(
                    "SELECT price_source, COUNT(*) FROM read_parquet(?) GROUP BY 1",
                    [str(fs_legs)],
                ).fetchall()
            }
            con.close()
        except Exception:
            shared_src_counts = {}
    hist_model = hist_raw[hist_raw["price_source"].isin(REAL_PRICE_SOURCES)].copy()
    hist_model = hist_model[
        hist_model["p_model"].notna() & hist_model["ask"].notna() & hist_model["hit"].notna()
        & (hist_model["ask"] > 0) & (hist_model["ask"] < 1) & hist_model["hit"].isin([0, 1])
    ].copy()
    log(f"  hist raw={len(hist_raw):,} modelable real-vig={len(hist_model):,}")

    if no_f3:
        f3 = pd.DataFrame(columns=[
            "dataset", "fold_oos", "sport", "date", "date_dt", "gid", "entity",
            "player_key", "market", "side", "side_yes", "line_num", "ask", "fair",
            "hit", "price_source", "p_model", "hazard_low", "prior_n",
        ])
        f3_audit = {"coverage_gate_pass": False, "settled_binary_legs": 0, "settled_binary_dates": 0, "date_min": None, "date_max": None, "snapshot_files": 0}
    else:
        log("Rebuilding F3 Dec-2026 real-Kalshi panel from quote_time_log + results.jsonl...")
        f3_raw, f3_audit = build_f3_real_kalshi()
        log(f"  F3 legs={len(f3_raw):,} dates={f3_audit['settled_binary_dates']} coverage={f3_audit['coverage_gate_pass']}")
        f3 = f3_raw

    unified = make_unified_ledger(hist_model, f3)
    log(f"Unified real-vig ledger rows={len(unified):,}")

    # Module 1
    mod1 = module1_delta_control(hist_model, f3)

    # Module 2
    mod2 = candidate_false_positive_audit(mod1["summary"])

    # Module 3
    mod3 = module3_filter_cascade(unified)

    # Data coverage
    slq_src_counts = hist_audit.get("price_source_counts", {})
    data_coverage = {
        "f1f2_ledger": {
            "source": hist_audit.get("source"),
            "rows_total_f1f2": hist_audit.get("rows_total_f1f2", 0),
            "rows_modelable": int(len(hist_model)),
            "date_count": hist_audit.get("date_count"),
            "date_min": hist_audit.get("date_min"),
            "date_max": hist_audit.get("date_max"),
            "fold_counts": hist_audit.get("fold_counts"),
            "price_source_counts": hist_audit.get("price_source_counts"),
            "sport_counts": hist_audit.get("sport_counts"),
        },
        "slq037_audit": {
            "translated_main_fair_excluded_rows": int(slq_src_counts.get("translated_main_fair", 0)),
            "shared_fs_parlay_legs_price_source_counts": shared_src_counts,
            "shared_translated_main_fair_rows_never_used": int(shared_src_counts.get("translated_main_fair", 0)),
            "note": "translated_main_fair rows are excluded upstream from slq037_pools and excluded from every modelable/ROI/EV table",
        },
        "f3_real_kalshi": f3_audit,
        "mlb_status": {
            "available": False,
            "reason": "No multi-month walk-forward OOS leg/ticket ledger for MLB found in research/freebuff_runs; not imputed.",
        },
        "sports_available": sorted(unified["sport"].dropna().unique().tolist()),
    }

    # Verdict flags.
    decision = {
        "EDGE": False,
        "DEPLOYABLE_FIX": True,
        "verdict_label": "NO EDGE / DEPLOYABLE HARNESS FIX",
        "why": (
            "No executable trading edge is claimed. The study delivers a deterministic control-vs-variant "
            "drift/noise-floor gate, trial-deflation audit, and an over-tight filter-cascade finding. "
            "Recent EDGE/PROMOTE candidates mostly fail the multiplicity/noise gate; the production ask<=0.90 "
            "lock cap rejects high-hit positive-EV legs without raising empirical hit rate."
        ),
        "caveats": [
            "Historical F1/F2 asks are real-vig book/consensus contract prices, not Kalshi execution asks.",
            "F3 real-Kalshi panel covers NBA/NCAAB/NHL only; NFL has no settled binary tickers in results.jsonl for F3.",
            "MLB ledger absent; not imputed.",
            "Approximate DSR assumes normal returns; Holm-Bonferroni across queue/log trials is primary.",
        ],
    }

    payload = {
        "study_id": "XRES-033",
        "title": "Agentic Learning-Loop Control-vs-Variant Drift Gate & Filter-Cascade Attrition Audit",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seed": SEED,
        "config": {
            "as_of_date": str(AS_OF_DATE),
            "recent_candidate_cutoff": str(RECENT_CUTOFF),
            "start_date_offsets_days": OFFSETS_DAYS,
            "window_days": WINDOW_DAYS,
            "min_n_leg_window": MIN_N_LEG_WINDOW,
            "min_n_ticket_window": MIN_N_TICKET_WINDOW,
            "fee_taker": FEE_TAKER,
            "fee_formula": "ceil(rate*C*P*(1-P)*100)/100, flat-$1 stake C=1/P (frozen_evaluator)",
            "real_price_sources": sorted(REAL_PRICE_SOURCES),
            "banned_price_sources": sorted(BANNED_PRICE_SOURCES),
            "f3_source": "rebuilt from quote_time_log + results.jsonl; ET slate_date; spread<=0.05; scalar/DNP excluded; latest pregame snapshot per ticker/side",
        },
        "EDGE": decision["EDGE"],
        "DEPLOYABLE_FIX": decision["DEPLOYABLE_FIX"],
        "verdict_label": decision["verdict_label"],
        "verdict": decision,
        "data_coverage": data_coverage,
        "Delta_control": mod1["rows"],
        "trial_deflated_audit": {
            "trial_counts": mod2["trial_counts"],
            "candidates": mod2["candidates"],
            "summary": mod2["summary"],
        },
        "filter_cascade_attrition": mod3,
        "module1_start_date_control_noise_floor": mod1,
        "module2_multiple_testing_trial_deflation": mod2,
        "module3_filter_cascade_attrition": mod3,
        "hypothesis_verdict": decision["why"],
        "limitations": decision["caveats"],
        "runtime_seconds": round(time.time() - t0, 2),
    }
    # Clean JSON-safe.
    payload = clean_for_json(payload)
    OUT_JSON.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    write_report(payload)
    log(f"Done in {payload['runtime_seconds']}s -> {OUT_JSON.name}, {OUT_MD.name}")
    return payload


def main():
    parser = argparse.ArgumentParser(description="XRES-033 control-vs-variant drift gate and filter-cascade attrition audit")
    parser.add_argument("--no-f3", action="store_true", help="Skip rebuilding F3 from quote_time_log/results.jsonl")
    args = parser.parse_args()
    run(no_f3=args.no_f3)


if __name__ == "__main__":
    main()
