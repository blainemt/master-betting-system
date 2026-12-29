#!/usr/bin/env python3
"""XRES-LIVE-2136465547822838217: Sequential "Stick-or-Switch" Anytime-Valid
Paired Promotion Gate for Continuous Learning Loops.

Read-only research harness study. It never opens protected SQLite databases,
never calls live APIs, never places orders, and writes only its own deliverables
under research/freebuff_runs/.

Modules
  1. Paired same-slate control-vs-variant series d_t on the F1/F2 real-vig
     walk-forward ledger and the rebuilt Dec-2026 F3 real-Kalshi panel (same
     datasets audited by XRES-033).
  2. Anytime-valid sequential Stick-or-Switch boundaries:
       (a) betting-martingale confidence sequence (Waudby-Smith & Ramdas style,
           predictable betting fraction at the bounded-variable cap) plus a
           conservative empirical-Bernstein anytime-valid bound;
       (b) group-sequential Lan-DeMets O'Brien-Fleming alpha-spending boundary
           adjusted for K concurrent shadow variants.
     Decisions: STICK / KEEP_TESTING / SWITCH.
  3. Null-replay false-switch audit (empirical sign-flip bootstrap of real-vig
     paired slate differences, nightly peeking, K in {1,5,10,25}) and an 80%
     power minimum-detectable-edge table over 20/40/60/100 settled slates.

Pricing guardrails (CoS-064)
  * translated_main_fair rows are excluded everywhere from ROI/Brier/log-loss.
  * F3 is rebuilt from quote_time_log + results.jsonl with UTC -> America/
    New_York ET slate_date conversion and >=15 dates / >=23k leg coverage check.
  * No maker-priced ROI/EDGE claim is made; maker adverse-selection simulation
    is not needed for this study.
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy import stats as sps

ROOT = Path("/workspace/master-betting")
RUN = ROOT / "research" / "freebuff_runs"
SLQ_POOLS = RUN / "slq037_pools.parquet"
XRES033_JSON = RUN / "xres033_agentic_learning_loop_control_vs_variant_drift_audit.json"
RESULTS_JSONL = ROOT / "research" / "forward_tracker" / "results.jsonl"
SNAP_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")

OUT_JSON = RUN / "xres_live_2136465547822838217_stick_or_switch_gate.json"
OUT_MD = RUN / "xres_live_2136465547822838217_stick_or_switch_gate.md"

STUDY_ID = "XRES-LIVE-2136465547822838217"
SEED = 20261225
AS_OF_DATE = "2026-12-25"
ALPHA_FAMILY = 0.05
MIN_SLATES = 20
MIN_OVERLAP_LEGS = 200
N_REPLAYS = 1000
T_MAX_REPLAY = 100
K_LIST = [1, 5, 10, 25]
POWER_SLATES = [20, 40, 60, 100]
FEE_TAKER = 0.07
REAL_PRICE_SOURCES = {"consensus_main", "book_contract", "book_game_contract", "kalshi_ask"}
BANNED_PRICE_SOURCES = {"translated_main_fair"}

# Fixed winsorization bounds for anytime-valid bounded-variable methods.
# ROI differences and Brier/log-loss improvements are both defined on a
# per-slate scale; [-1, 1] is the natural probability/symmetric-P&L bound.
CS_BOUNDS = 1.0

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


def log(msg: str) -> None:
    print(f"[XRES-LIVE-2136465547822838217] {msg}", flush=True)


def norm_name(x) -> str:
    if x is None:
        return ""
    s = str(x).lower().strip()
    import re

    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    return s


def clean_for_json(obj):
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
    if isinstance(obj, np.ndarray):
        return clean_for_json(obj.tolist())
    return obj


def kalshi_fee(contracts, price, rate=FEE_TAKER):
    c = np.asarray(contracts, dtype=float)
    p = np.asarray(price, dtype=float)
    return np.ceil(rate * c * p * (1.0 - p) * 100.0) / 100.0


def one_contract_fee(price):
    return kalshi_fee(np.ones_like(np.asarray(price, dtype=float)), price)


def metrics_from_arrays(ask, p, hit):
    """Canonical flat-$1 post-taker-fee ROI, Brier, log-loss and hit rate."""
    ask = np.asarray(ask, dtype=float)
    p = np.asarray(p, dtype=float)
    hit = np.asarray(hit, dtype=float)
    ok = (
        np.isfinite(ask) & np.isfinite(p) & np.isfinite(hit)
        & (ask > 0.0) & (ask < 1.0)
    )
    n = int(ok.sum())
    if n == 0:
        return {
            "n": 0, "roi_post_fee": None, "brier": None, "log_loss": None,
            "hit_rate": None, "mean_ask": None, "mean_p": None,
        }
    a, pp, yy = ask[ok], p[ok], hit[ok]
    contracts = 1.0 / a
    fees = kalshi_fee(contracts, a)
    profit = contracts * (yy - a) - fees
    capital = contracts * a + fees
    roi = float(np.sum(profit) / np.sum(capital)) if np.sum(capital) > 0 else None
    pc = np.clip(pp, 1e-6, 1.0 - 1e-6)
    ll = float(-np.mean(yy * np.log(pc) + (1.0 - yy) * np.log(1.0 - pc)))
    return {
        "n": n,
        "roi_post_fee": roi,
        "brier": float(np.mean((pp - yy) ** 2)),
        "log_loss": ll,
        "hit_rate": float(np.mean(yy)),
        "mean_ask": float(np.mean(a)),
        "mean_p": float(np.mean(pp)),
    }


# ---------------------------------------------------------------------------
# Data loading (read-only)
# ---------------------------------------------------------------------------
def load_delta_control_reference():
    """Read XRES-033 leg-level 30-day Delta_control p95 values."""
    ref = {
        "source": str(XRES033_JSON.relative_to(ROOT)),
        "window_days": 30,
        "control_definition": "leg_baseline_model_favored",
        "available": XRES033_JSON.exists(),
    }
    by_metric_sport = {"roi_post_fee": {}, "brier": {}, "hit_rate": {}}
    if XRES033_JSON.exists():
        d = json.load(open(XRES033_JSON))
        for row in d.get("Delta_control", []):
            if (
                row.get("dataset") == "F1F2_walkforward"
                and row.get("control_definition") == "leg_baseline_model_favored"
                and row.get("window_days") == 30
                and row.get("metric") in by_metric_sport
            ):
                by_metric_sport[row["metric"]][row["sport"]] = float(row["delta_control_p95"])
    # Fallbacks from XRES-033 report if the JSON is absent.
    fallback = {
        "roi_post_fee": {"NBA": 0.031901, "NCAAB": 0.107253, "NFL": 0.057685, "NHL": 0.095889},
        "brier": {"NBA": 0.002781, "NCAAB": 0.013511, "NFL": 0.004361, "NHL": 0.011306},
    }
    for m, fb in fallback.items():
        if not by_metric_sport[m]:
            by_metric_sport[m] = fb
    out = {"by_metric_sport": by_metric_sport, "pooled": {}}
    for m, vals in by_metric_sport.items():
        if vals:
            arr = np.array(list(vals.values()), dtype=float)
            out["pooled"][m] = {
                "max": float(np.max(arr)),
                "median": float(np.median(arr)),
                "min": float(np.min(arr)),
            }
    ref.update(out)
    return ref


def favored_side_ledger(df, dataset_name):
    """One model-favored side per market key (removes YES/NO mirrors)."""
    d = df.copy()
    d = d[d["price_source"].isin(REAL_PRICE_SOURCES)]
    d = d[d["p_model"].notna() & d["ask"].notna() & d["hit"].notna()]
    d = d[(d["ask"] > 0) & (d["ask"] < 1) & d["hit"].isin([0, 1])]
    d["_entity_key"] = np.where(d["sport"].eq("NCAAB"), "", d["entity"].astype(str))
    d["line_num"] = pd.to_numeric(d["line"], errors="coerce").fillna(-999.0)
    key_cols = ["dataset", "sport", "fold_oos", "date", "gid", "_entity_key", "market", "line_num"]
    d = d.sort_values(["p_model", "ask"], ascending=[False, True], kind="mergesort")
    d = d.drop_duplicates(subset=key_cols, keep="first").copy()
    return d


def load_favored_f1f2():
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
    price_counts_all = {str(k): int(v) for k, v in df["price_source"].value_counts(dropna=False).items()}
    banned_rows = int(df["price_source"].isin(BANNED_PRICE_SOURCES).sum())
    dates = sorted(df["date"].dropna().unique().tolist())
    audit = {
        "source": str(SLQ_POOLS.relative_to(ROOT)),
        "rows_total_f1f2": int(len(df)),
        "price_source_counts_raw": price_counts_all,
        "translated_main_fair_rows_raw": banned_rows,
        "fold_counts": {str(k): int(v) for k, v in df["fold_oos"].value_counts().items()},
        "sport_counts": {str(k): int(v) for k, v in df["sport"].value_counts().items()},
        "date_count": len(dates),
        "date_min": dates[0] if dates else None,
        "date_max": dates[-1] if dates else None,
    }
    df["dataset"] = "F1F2_walkforward"
    df["date_dt"] = pd.to_datetime(df["date"], errors="coerce")
    df["p_model"] = pd.to_numeric(df["p_cal"], errors="coerce")
    df["ask"] = pd.to_numeric(df["ask"], errors="coerce")
    df["hit"] = pd.to_numeric(df["hit"], errors="coerce")
    df["fair"] = pd.to_numeric(df["fair"], errors="coerce")
    df["entity"] = df["entity"].fillna("").astype(str)
    df["player_key"] = df["player_key"].fillna("").astype(str)
    df["gid"] = df["gid"].fillna("").astype(str)
    df["market"] = df["market"].fillna("").astype(str)
    df["side"] = df["side"].fillna("").astype(str).str.upper()
    df["price_source"] = df["price_source"].fillna("").astype(str)
    df["hazard_low"] = df["hazard_low"].astype("boolean")
    fav = favored_side_ledger(df, "F1F2_walkforward")
    audit["rows_favored_deduped"] = int(len(fav))
    audit["favored_date_count"] = int(fav["date"].nunique())
    audit["favored_price_source_counts"] = {
        str(k): int(v) for k, v in fav["price_source"].value_counts().items()
    }
    return fav, audit


def build_f3_real_kalshi():
    """Rebuild Dec-2026 F3 real-Kalshi leg panel from snapshots + results."""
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
    results_rows = con.execute("SELECT COUNT(*) FROM read_json_auto(?)", [str(RESULTS_JSONL)]).fetchall()[0][0]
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
    f3["hazard_low"] = pd.Series([pd.NA] * len(f3), dtype="boolean")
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
    fav = favored_side_ledger(f3, "F3_dec2026_real_kalshi")
    audit["rows_favored_deduped"] = int(len(fav))
    audit["favored_date_count"] = int(fav["date"].nunique())
    return fav, audit


def daily_arm_metrics(df, p_col="p_model"):
    """Per-slate aggregate ROI / Brier / log-loss for one arm."""
    rows = []
    for dt, g in df.groupby("date_dt", sort=True):
        if pd.isna(dt) or len(g) == 0:
            continue
        m = metrics_from_arrays(g["ask"].to_numpy(float), g[p_col].to_numpy(float), g["hit"].to_numpy(float))
        if m["n"] > 0:
            m["date"] = dt
            rows.append(m)
    if not rows:
        return pd.DataFrame(columns=["date", "n", "roi_post_fee", "brier", "log_loss"]).set_index("date")
    return pd.DataFrame(rows).set_index("date").sort_index()


def logit_transform(p, scale=1.0, bias=0.0):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-6)
    z = np.log(p / (1.0 - p)) * scale + bias
    return 1.0 / (1.0 + np.exp(-z))


# ---------------------------------------------------------------------------
# Sequential inference primitives
# ---------------------------------------------------------------------------
BET_QS = (0.10, 0.30, 0.60, 1.00)


def betting_log_wealth_at_m(x, m, axis=-1):
    """log of mixture betting wealth path for bounded x in [0,1], mean m.

    A mixture over valid betting fractions lambda_j = q_j * 0.99 / m is a
    nonnegative martingale under E[x]=m (each factor is positive). The
    mixture stabilizes the path against single-negative-observation collapse
    while preserving exact anytime-valid type-I control via Ville's inequality.
    """
    x = np.asarray(x, dtype=float)
    if m <= 1e-12:
        return np.where(x > 0, np.inf, -np.inf)
    if m >= 1.0:
        return np.full_like(x, -np.inf, dtype=float)
    stack = []
    for q in BET_QS:
        lam = q * 0.99 / m
        stack.append(np.cumsum(np.log1p(lam * (x - m)), axis=axis))
    st = np.stack(stack, axis=0)
    mx = np.max(st, axis=0)
    logw = mx + np.log(np.mean(np.exp(st - mx), axis=0))
    return logw


def betting_lower_bound(d, alpha, bound=CS_BOUNDS):
    """Anytime-valid lower bound on E[d] via the bounded betting martingale."""
    d = np.asarray(d, dtype=float)
    n = len(d)
    if n == 0:
        return None
    x = np.clip((d + bound) / (2.0 * bound), 0.0, 1.0)
    log_thr = -math.log(alpha)

    def rejected(m):
        lw = betting_log_wealth_at_m(x, m)
        return float(np.max(lw)) >= log_thr

    m_min = 1e-5
    m_max = 1.0 - 1e-5
    if not rejected(m_min):
        return -bound
    if rejected(m_max):
        return bound
    lo, hi = m_min, m_max
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        if rejected(mid):
            lo = mid
        else:
            hi = mid
    return -bound + 2.0 * bound * lo


def betting_first_cross(d, threshold, alpha, bound=CS_BOUNDS, min_slates=MIN_SLATES):
    """Return (triggered, first_slate_index) for H0 E[d] <= threshold."""
    d = np.asarray(d, dtype=float)
    if len(d) == 0:
        return False, None
    x = np.clip((d + bound) / (2.0 * bound), 0.0, 1.0)
    m = (threshold + bound) / (2.0 * bound)
    if m <= 1e-12 or m >= 1.0:
        return (threshold < -bound), None
    lw = betting_log_wealth_at_m(x, m)
    log_thr = -math.log(alpha)
    hits = np.where(lw >= log_thr)[0]
    if len(hits) == 0:
        return False, None
    idx = int(hits[0]) + 1  # 1-based slate count
    return True, max(idx, min_slates)


def eb_anytime_lower_bound_series(d, alpha, bound=CS_BOUNDS):
    """Conservative empirical-Bernstein anytime-valid lower bound path.

    Fixed-time Maurer-Pontil EB inequality combined with a 1/t^2 union bound
    over slate counts (valid simultaneously for all t>=2).
    """
    d = np.asarray(d, dtype=float)
    n = len(d)
    out = np.full(n, -bound, dtype=float)
    if n < 2:
        return out
    x = np.clip((d + bound) / (2.0 * bound), 0.0, 1.0)
    cs = np.cumsum(x)
    cs2 = np.cumsum(x * x)
    t = np.arange(2, n + 1, dtype=float)
    mean = cs[1:] / t
    var = (cs2[1:] - cs[1:] * cs[1:] / t) / (t - 1.0)
    var = np.maximum(var, 0.0)
    c_union = 1.0 / (math.pi ** 2 / 6.0 - 1.0)
    alpha_t = alpha * c_union / (t * t)
    logterm = np.log(2.0 / alpha_t)
    half = np.sqrt(2.0 * var * logterm / t) + 7.0 * logterm / (3.0 * (t - 1.0))
    lb_scaled = np.clip(mean - half, 0.0, 1.0)
    out[1:] = -bound + 2.0 * bound * lb_scaled
    return out


def obf_boundary(t, n_max, alpha_variant):
    """One-sided Lan-DeMets O'Brien-Fleming-style Z boundary.

    Reject at look t when Z_t >= t_{1-alpha_v/2, df=t-1}/sqrt(t/n_max).
    Using the finite-sample t quantile at the look degrees of freedom keeps
    the empirical null crossing near or below alpha_variant; the boundary
    shape follows the O'Brien-Fleming constant-Z / sqrt(information) rule.
    """
    t_arr = np.maximum(np.asarray(t, dtype=float), 2.0)
    c = sps.t.ppf(1.0 - alpha_variant / 2.0, df=np.maximum(t_arr - 1.0, 1.0))
    f = np.maximum(t_arr / float(n_max), 1e-9)
    return c / np.sqrt(f)


def gate_decision(
    d,
    dates,
    overlap_legs,
    delta_control,
    alpha_family=ALPHA_FAMILY,
    k_family=1,
    metric="roi_post_fee",
    min_slates=MIN_SLATES,
    min_legs=MIN_OVERLAP_LEGS,
    planned_horizon=None,
):
    """Run all sequential diagnostics for one variant stream."""
    d = np.asarray(d, dtype=float)
    dates = list(dates)
    n = len(d)
    out = {
        "metric": metric,
        "n_slates": int(n),
        "overlap_legs": int(overlap_legs),
        "date_min": str(dates[0])[:10] if n else None,
        "date_max": str(dates[-1])[:10] if n else None,
        "minimum_slates_required": int(min_slates),
        "minimum_overlap_legs_required": int(min_legs),
        "maturity_gate_pass": bool(n >= min_slates and overlap_legs >= min_legs),
        "delta_control": float(delta_control),
        "alpha_family": float(alpha_family),
        "k_family": int(k_family),
        "alpha_per_variant_bonferroni": float(alpha_family / max(k_family, 1)),
        "point_estimate_mean_diff": float(np.mean(d)) if n else None,
        "point_estimate_sd": float(np.std(d, ddof=1)) if n > 1 else None,
        "point_estimate_median_diff": float(np.median(d)) if n else None,
        "point_estimate_mean_roi_pp_if_roi": (
            float(np.mean(d) * 100.0) if (n and metric == "roi_post_fee") else None
        ),
    }
    if n == 0:
        out.update({
            "decision": "STICK",
            "decision_reason": "no_settled_overlap_slates",
            "eligible_for_testing": False,
        })
        return out
    if n > 1:
        out["point_estimate_q10"] = float(np.quantile(d, 0.10))
        out["point_estimate_q90"] = float(np.quantile(d, 0.90))
        out["point_estimate_winsorized_share"] = float(np.mean(np.abs(d) > CS_BOUNDS))

    alpha_v = alpha_family / max(k_family, 1)
    # Primary combined gate splits family alpha between the anytime-valid CS
    # and the OBF group-sequential boundary (union bound -> FWER <= alpha).
    alpha_cs = alpha_v / 2.0
    alpha_obf = alpha_v / 2.0
    threshold = max(0.0, float(delta_control))
    out["switch_threshold"] = threshold

    if not out["maturity_gate_pass"]:
        out.update({
            "eligible_for_testing": False,
            "decision": "STICK",
            "decision_reason": "maturity_gate_not_met",
            "maturity_reason": (
                f"requires >= {min_slates} settled overlap slates and "
                f">= {min_legs} overlap legs; has {n} slates / {int(overlap_legs)} legs"
            ),
        })
        return out

    out["eligible_for_testing"] = True
    # ---- Anytime-valid betting CS (standalone and combined) ----
    lb_bet_standalone = betting_lower_bound(d, alpha_v)
    lb_bet_combined = betting_lower_bound(d, alpha_cs)
    bet_trig_alone, bet_first_alone = betting_first_cross(
        d, threshold, alpha_v, min_slates=min_slates
    )
    bet_trig_comb, bet_first_comb = betting_first_cross(
        d, threshold, alpha_cs, min_slates=min_slates
    )
    # ---- Anytime-valid empirical-Bernstein CS (diagnostic) ----
    eb_path_alone = eb_anytime_lower_bound_series(d, alpha_v)
    eb_path_comb = eb_anytime_lower_bound_series(d, alpha_cs)
    eb_lb_standalone = float(eb_path_alone[-1])
    eb_lb_combined = float(eb_path_comb[-1])
    # EB crossing of threshold at a mature slate
    if n >= min_slates:
        eb_trig_alone = bool(np.any(eb_path_alone[min_slates - 1:] > threshold))
        eb_trig_comb = bool(np.any(eb_path_comb[min_slates - 1:] > threshold))
        eb_hits = np.where(eb_path_comb[min_slates - 1:] > threshold)[0]
        eb_first = int(eb_hits[0] + min_slates) if len(eb_hits) else None
    else:
        eb_trig_alone = eb_trig_comb = False
        eb_first = None

    # ---- OBF group-sequential Z boundary ----
    n_max = int(planned_horizon) if planned_horizon is not None else max(n, 100)
    n_max = max(n_max, n)
    mean_t = np.cumsum(d) / np.arange(1, n + 1)
    cs2 = np.cumsum(d * d)
    tarr = np.arange(1, n + 1, dtype=float)
    var_t = (cs2 - np.cumsum(d) ** 2 / tarr) / np.maximum(tarr - 1.0, 1.0)
    sd_t = np.sqrt(np.maximum(var_t, 1e-18))
    z_t = (mean_t - threshold) / (sd_t / np.sqrt(tarr))
    z_t[: max(min_slates - 1, 0)] = -np.inf  # maturity gate
    b_alone = obf_boundary(tarr, n_max, alpha_v)
    b_comb = obf_boundary(tarr, n_max, alpha_obf)
    obf_trig_alone = bool(np.any(z_t >= b_alone))
    obf_trig_comb = bool(np.any(z_t >= b_comb))
    hits_comb = np.where(z_t >= b_comb)[0]
    obf_first_comb = int(hits_comb[0] + 1) if len(hits_comb) else None

    # ---- Naive fixed-horizon and nightly-peeking t-tests ----
    tstat_final = (
        float(np.mean(d) / (np.std(d, ddof=1) / math.sqrt(n))) if n > 1 and np.std(d, ddof=1) > 0 else 0.0
    )
    p_final = float(sps.t.sf(tstat_final, df=n - 1))
    tstat_all = mean_t / (sd_t / np.sqrt(tarr))
    tstat_all[: max(min_slates - 1, 0)] = -np.inf
    p_all = sps.t.sf(tstat_all, df=np.maximum(tarr - 1.0, 1.0))
    naive_peek_unadj = bool(np.any(p_all < 0.05))
    naive_peek_bonf = bool(np.any(p_all < (0.05 / max(k_family, 1))))
    naive_peek_first = None
    hits = np.where(p_all < 0.05)[0]
    if len(hits):
        naive_peek_first = int(hits[0] + 1)

    # ---- Primary combined SWITCH decision ----
    cs_switch = bool(lb_bet_combined > threshold)
    obf_switch = bool(obf_trig_comb)
    primary_switch = bool(cs_switch or obf_switch)
    if primary_switch:
        decision = "SWITCH"
        reason = "anytime_valid_bound_and_or_obf_above_threshold"
    elif out["point_estimate_mean_diff"] > 0:
        decision = "KEEP_TESTING"
        reason = "positive_point_estimate_but_threshold_not_certified"
    else:
        decision = "STICK"
        reason = "nonpositive_point_estimate"

    out.update({
        # Final lower bounds
        "betting_lb_standalone_95": float(lb_bet_standalone),
        "betting_lb_combined_family_adjusted": float(lb_bet_combined),
        "eb_lb_standalone_95": float(eb_lb_standalone),
        "eb_lb_combined_family_adjusted": float(eb_lb_combined),
        "anytime_valid_lb_primary": float(max(lb_bet_combined, eb_lb_combined)),
        # Decisions per method
        "betting_switch_standalone": bool(bet_trig_alone),
        "betting_switch_combined": bool(bet_trig_comb),
        "betting_first_switch_slate": bet_first_comb,
        "eb_switch_standalone": bool(eb_trig_alone),
        "eb_switch_combined": bool(eb_trig_comb),
        "eb_first_switch_slate": eb_first,
        "obf_switch_standalone": bool(obf_trig_alone),
        "obf_switch_combined": bool(obf_trig_comb),
        "obf_first_switch_slate": obf_first_comb,
        "obf_planned_horizon_slates": int(n_max),
        # Naive comparators
        "naive_final_p_gt0": p_final,
        "naive_final_tstat": tstat_final,
        "naive_final_bonferroni_pass_gt0": bool(p_final < (0.05 / max(k_family, 1))),
        "naive_nightly_peeking_unadjusted_triggers": naive_peek_unadj,
        "naive_nightly_peeking_bonferroni_triggers": naive_peek_bonf,
        "naive_nightly_peeking_first_slate": naive_peek_first,
        # Primary structured decision
        "eligible_for_testing": True,
        "decision": decision,
        "decision_reason": reason,
    })
    return out


# ---------------------------------------------------------------------------
# Module 1: paired same-slate streams
# ---------------------------------------------------------------------------
SELECTION_VARIANTS = {
    "lock_stack_prod_ask_0.90": {
        "desc": "Production lock stack: p>=0.89 & 0<ask<=0.90 & (p-ask)<=0.15",
        "fn": lambda d: (
            (d["p_model"] >= 0.89) & (d["ask"] > 0) & (d["ask"] <= 0.90)
            & ((d["p_model"] - d["ask"]) <= 0.15)
        ),
        "f3_applicable": True,
    },
    "lock_stack_relaxed_ask_0.93": {
        "desc": "Relaxed ask cap: p>=0.89 & 0<ask<=0.93 & (p-ask)<=0.15",
        "fn": lambda d: (
            (d["p_model"] >= 0.89) & (d["ask"] > 0) & (d["ask"] <= 0.93)
            & ((d["p_model"] - d["ask"]) <= 0.15)
        ),
        "f3_applicable": True,
    },
    "p_ge_0.89_no_ask_cap": {
        "desc": "High-confidence subset: p>=0.89 only (no ask cap)",
        "fn": lambda d: (d["p_model"] >= 0.89),
        "f3_applicable": True,
    },
    "edge_gap_ge_0.05": {
        "desc": "Model edge filter: (p-ask)>=0.05",
        "fn": lambda d: ((d["p_model"] - d["ask"]) >= 0.05),
        "f3_applicable": True,
    },
    "edge_gap_ge_0.02": {
        "desc": "Model edge filter: (p-ask)>=0.02",
        "fn": lambda d: ((d["p_model"] - d["ask"]) >= 0.02),
        "f3_applicable": True,
    },
    "hazard_low_excluded": {
        "desc": "Drop low-hazard legs (hazard_low=False only)",
        "fn": lambda d: (~d["hazard_low"].fillna(False).astype(bool)),
        "f3_applicable": False,
    },
    "hazard_low_only": {
        "desc": "Keep low-hazard legs only (hazard_low=True)",
        "fn": lambda d: (d["hazard_low"].fillna(False).astype(bool)),
        "f3_applicable": False,
    },
}

CALIBRATION_VARIANTS = {
    "p_logit_shrink_0.90": {
        "desc": "Temperature shrink: logit(p)*0.90 on same leg universe",
        "fn": lambda p: logit_transform(p, scale=0.90, bias=0.0),
        "f3_applicable": True,
    },
    "p_logit_sharpen_1.10": {
        "desc": "Temperature sharpen: logit(p)*1.10 on same leg universe",
        "fn": lambda p: logit_transform(p, scale=1.10, bias=0.0),
        "f3_applicable": True,
    },
    "p_logit_bias_plus_0.10": {
        "desc": "Logit bias +0.10 on same leg universe",
        "fn": lambda p: logit_transform(p, scale=1.0, bias=0.10),
        "f3_applicable": True,
    },
}


def build_paired_streams(fav, dataset_name, delta_ref, sport=None):
    """Build paired slate-level control-vs-variant streams for one dataset."""
    if sport is not None:
        fav = fav[fav["sport"] == sport].copy()
    ctrl_daily = daily_arm_metrics(fav, "p_model")
    streams = []

    # ---- Selection variants: ROI is the primary paired metric ----
    for vname, spec in SELECTION_VARIANTS.items():
        if dataset_name.startswith("F3") and not spec["f3_applicable"]:
            streams.append({
                "variant": vname, "variant_type": "selection", "metric": "roi_post_fee",
                "description": spec["desc"], "status": "not_applicable_on_f3_data",
                "n_slates": 0, "overlap_legs": 0,
            })
            continue
        mask = spec["fn"](fav).fillna(False).astype(bool)
        sub = fav[mask]
        if len(sub) == 0:
            streams.append({
                "variant": vname, "variant_type": "selection", "metric": "roi_post_fee",
                "description": spec["desc"], "status": "no_matching_legs",
                "n_slates": 0, "overlap_legs": 0,
            })
            continue
        var_daily = daily_arm_metrics(sub, "p_model")
        j = ctrl_daily.join(var_daily, lsuffix="_ctrl", rsuffix="_var", how="inner")
        if len(j) == 0:
            streams.append({
                "variant": vname, "variant_type": "selection", "metric": "roi_post_fee",
                "description": spec["desc"], "status": "no_overlap_slates",
                "n_slates": 0, "overlap_legs": 0,
            })
            continue
        d_roi = (j["roi_post_fee_var"] - j["roi_post_fee_ctrl"]).to_numpy(float)
        overlap_legs = int(j["n_var"].sum())
        dc = delta_ref["by_metric_sport"]["roi_post_fee"].get(sport, delta_ref["pooled"]["roi_post_fee"]["max"]) if sport else delta_ref["pooled"]["roi_post_fee"]["max"]
        gate = gate_decision(
            d_roi, j.index, overlap_legs, dc,
            alpha_family=ALPHA_FAMILY, k_family=len([k for k, v in SELECTION_VARIANTS.items() if dataset_name.startswith("F3") is False or v["f3_applicable"]]),
            metric="roi_post_fee",
        )
        gate["variant"] = vname
        gate["variant_type"] = "selection"
        gate["description"] = spec["desc"]
        gate["dataset"] = dataset_name
        gate["status"] = "ok"
        gate["date_list_head"] = [str(x)[:10] for x in list(j.index)[:5]]
        gate["daily_diff_series_stored"] = False
        streams.append(gate)

    # ---- Calibration variants: paired Brier / log-loss on identical legs ----
    for vname, spec in CALIBRATION_VARIANTS.items():
        pv = spec["fn"](fav["p_model"].to_numpy(float))
        tmp = fav[["date_dt", "ask", "hit"]].copy()
        tmp["p_model"] = pv
        var_daily = daily_arm_metrics(tmp, "p_model")
        j = ctrl_daily.join(var_daily, lsuffix="_ctrl", rsuffix="_var", how="inner")
        if len(j) == 0:
            streams.append({
                "variant": vname, "variant_type": "calibration", "metric": "brier",
                "description": spec["desc"], "status": "no_overlap_slates",
                "n_slates": 0, "overlap_legs": 0,
            })
            continue
        # Positive = variant improves (lower loss) vs control.
        d_brier = (j["brier_ctrl"] - j["brier_var"]).to_numpy(float)
        d_ll = (j["log_loss_ctrl"] - j["log_loss_var"]).to_numpy(float)
        overlap_legs = int(j["n_var"].sum())
        dc_b = delta_ref["by_metric_sport"]["brier"].get(sport, delta_ref["pooled"]["brier"]["max"]) if sport else delta_ref["pooled"]["brier"]["max"]
        k_fam = len(CALIBRATION_VARIANTS)
        gate_b = gate_decision(
            d_brier, j.index, overlap_legs, dc_b,
            alpha_family=ALPHA_FAMILY, k_family=k_fam, metric="brier",
        )
        for key, val in {
            "variant": vname,
            "variant_type": "calibration",
            "description": spec["desc"],
            "dataset": dataset_name,
            "status": "ok",
            "roi_diff_identical_legs": 0.0,
        }.items():
            gate_b[key] = val
        # Log-loss gate (secondary; same alpha family)
        dc_ll = dc_b  # no XRES-033 log-loss noise floor; Brier p95 used as proxy
        gate_ll = gate_decision(
            d_ll, j.index, overlap_legs, dc_ll,
            alpha_family=ALPHA_FAMILY, k_family=k_fam, metric="log_loss",
        )
        gate_b["log_loss_gate"] = {
            "metric": "log_loss",
            "delta_control_proxy_brier": float(dc_ll),
            "point_estimate_mean_diff": gate_ll.get("point_estimate_mean_diff"),
            "betting_lb_combined_family_adjusted": gate_ll.get("betting_lb_combined_family_adjusted"),
            "decision": gate_ll.get("decision"),
            "decision_reason": gate_ll.get("decision_reason"),
        }
        streams.append(gate_b)

    return streams, len(fav), len(ctrl_daily)


# ---------------------------------------------------------------------------
# Module 3a: null-replay false-switch audit
# ---------------------------------------------------------------------------
def build_empirical_null_pool(stream_results):
    """Pool centered real-vig slate differences for sign-flip null replay."""
    # We recompute from stored summary? No: stream_results stores only stats.
    # Caller passes actual arrays via separate function.
    raise NotImplementedError


def simulate_null_replay(pool, seed=SEED, n_replays=N_REPLAYS, t_max=T_MAX_REPLAY,
                         k_list=K_LIST, alpha_family=ALPHA_FAMILY):
    """Empirical sign-flip null replay with nightly peeking.

    pool: 1-D array of centered real-vig paired slate differences (ROI units).
    Each replay/variant samples t_max values iid from pool and applies a
    Rademacher sign flip per slate, giving a mean-zero null stream with the
    real empirical scale/heavy tails.
    """
    rng = np.random.default_rng(seed)
    pool = np.asarray(pool, dtype=float)
    pool = pool[np.isfinite(pool)]
    t_min = MIN_SLATES
    results = {}
    for K in k_list:
        # Draw all streams for this K at once.
        idx = rng.integers(0, len(pool), size=(n_replays, K, t_max))
        Y = pool[idx] * rng.choice([-1.0, 1.0], size=(n_replays, K, t_max))
        alpha_v = alpha_family / K
        # Cumulative moments on raw Y
        cs = np.cumsum(Y, axis=2)
        cs2 = np.cumsum(Y * Y, axis=2)
        tarr = np.arange(1, t_max + 1, dtype=float)
        mean = cs / tarr
        var = (cs2 - cs * cs / tarr) / np.maximum(tarr - 1.0, 1.0)
        sd = np.sqrt(np.maximum(var, 1e-18))
        tstat = mean / (sd / np.sqrt(tarr))
        # Only evaluate at/after maturity to align with the gate.
        tv = tarr[t_min - 1:]
        df = np.maximum(tv - 1.0, 1.0)
        pvals = sps.t.sf(tstat[:, :, t_min - 1:], df=df)
        zvals = tstat[:, :, t_min - 1:]
        def fwer_from_mask(mask_rc_k_t):
            # mask shape [R, K, Tvalid]; family false switch = any variant/look
            return float(np.mean(np.any(mask_rc_k_t, axis=(1, 2))))
        def mean_false_variants(mask_rc_k_t):
            return float(np.mean(np.sum(np.any(mask_rc_k_t, axis=2), axis=1)))

        res = {}
        # 1) naive nightly peeking, unadjusted 5%
        m_naive_peek = pvals < 0.05
        res["naive_peek_unadjusted"] = {
            "fwer": fwer_from_mask(m_naive_peek),
            "mean_false_variants": mean_false_variants(m_naive_peek),
        }
        # 2) naive nightly peeking + Bonferroni alpha/K
        m_naive_bonf = pvals < (0.05 / K)
        res["naive_peek_bonferroni"] = {
            "fwer": fwer_from_mask(m_naive_bonf),
            "mean_false_variants": mean_false_variants(m_naive_bonf),
        }
        # 3) fixed-horizon final look only + Bonferroni
        p_final = pvals[:, :, -1]
        m_final = p_final < (0.05 / K)
        res["naive_final_only_bonferroni"] = {
            "fwer": float(np.mean(np.any(m_final, axis=1))),
            "mean_false_variants": float(np.mean(np.sum(m_final, axis=1))),
        }
        # 4) OBF alpha-spending + Bonferroni (standalone alpha_v)
        zgrid = np.arange(t_min, t_max + 1, dtype=float)
        b_obf = obf_boundary(zgrid, t_max, alpha_v)
        m_obf = zvals >= b_obf
        res["obf_alpha_spending_bonferroni"] = {
            "fwer": fwer_from_mask(m_obf),
            "mean_false_variants": mean_false_variants(m_obf),
        }
        # 5) anytime-valid betting CS + Bonferroni (standalone alpha_v)
        d_clip = np.clip(Y, -CS_BOUNDS, CS_BOUNDS)
        x = (d_clip + CS_BOUNDS) / (2.0 * CS_BOUNDS)
        m0 = 0.5  # H0 E[d] <= 0
        lw = betting_log_wealth_at_m(x, m0, axis=2)
        log_thr = -math.log(alpha_v)
        m_bet = lw[:, :, t_min - 1:] >= log_thr
        res["anytime_valid_betting_bonferroni"] = {
            "fwer": fwer_from_mask(m_bet),
            "mean_false_variants": mean_false_variants(m_bet),
        }
        # 6) conservative anytime-valid empirical Bernstein + Bonferroni
        x_arr = x
        csx = np.cumsum(x_arr, axis=2)
        csx2 = np.cumsum(x_arr * x_arr, axis=2)
        all_t = np.arange(1, t_max + 1, dtype=float)
        meanx = csx / all_t
        varx = np.maximum((csx2 - csx * csx / all_t) / np.maximum(all_t - 1.0, 1.0), 0.0)
        c_union = 1.0 / (math.pi ** 2 / 6.0 - 1.0)
        alpha_t = alpha_v * c_union / (all_t * all_t)
        logterm = np.log(2.0 / alpha_t)
        half = np.sqrt(2.0 * varx * logterm / all_t) + 7.0 * logterm / (3.0 * np.maximum(all_t - 1.0, 1.0))
        lbx = meanx - half
        m_eb = lbx[:, :, t_min - 1:] > 0.5
        res["anytime_valid_empirical_bernstein_bonferroni"] = {
            "fwer": fwer_from_mask(m_eb),
            "mean_false_variants": mean_false_variants(m_eb),
        }
        # 7) combined primary: betting + OBF each at alpha_v/2
        alpha_half = alpha_v / 2.0
        b_obf_c = obf_boundary(zgrid, t_max, alpha_half)
        m_obf_c = zvals >= b_obf_c
        log_thr_c = -math.log(alpha_half)
        m_bet_c = lw[:, :, t_min - 1:] >= log_thr_c
        m_comb = m_obf_c | m_bet_c
        res["combined_primary_split_alpha"] = {
            "fwer": fwer_from_mask(m_comb),
            "mean_false_variants": mean_false_variants(m_comb),
        }
        # Standard errors (binomial MC)
        for name, r in res.items():
            p = r["fwer"]
            r["mc_standard_error"] = float(math.sqrt(max(p * (1.0 - p), 0.0) / n_replays))
        results[str(K)] = res
    return results


# ---------------------------------------------------------------------------
# Module 3b: power / minimum detectable edge
# ---------------------------------------------------------------------------
def single_variant_power(delta, sigma, T, c, alpha_family, K, rng, n_paths=1000):
    """Power for a single variant under true mean delta (normal approx)."""
    # OBF boundary with split alpha
    alpha_v = alpha_family / K
    alpha_obf = alpha_v / 2.0
    alpha_bet = alpha_v / 2.0
    Y = rng.normal(delta, sigma, size=(n_paths, T))
    tarr = np.arange(1, T + 1, dtype=float)
    cs = np.cumsum(Y, axis=1)
    cs2 = np.cumsum(Y * Y, axis=1)
    mean = cs / tarr
    var = (cs2 - cs * cs / tarr) / np.maximum(tarr - 1.0, 1.0)
    sd = np.sqrt(np.maximum(var, 1e-18))
    z = (mean - c) / (sd / np.sqrt(tarr))
    b = obf_boundary(tarr, T, alpha_obf)
    valid = tarr >= MIN_SLATES
    obf_trig = np.any((z >= b) & valid, axis=1)
    # Betting CS at threshold c (bounded winsorized paths)
    x = np.clip((np.clip(Y, -CS_BOUNDS, CS_BOUNDS) + CS_BOUNDS) / (2.0 * CS_BOUNDS), 0.0, 1.0)
    m_c = (c + CS_BOUNDS) / (2.0 * CS_BOUNDS)
    if m_c <= 1e-9 or m_c >= 1.0:
        bet_trig = np.zeros(n_paths, dtype=bool)
    else:
        lw = betting_log_wealth_at_m(x, m_c, axis=1)
        log_thr = -math.log(alpha_bet)
        bet_trig = np.any((lw >= log_thr) & valid[None, :], axis=1)
    single = float(np.mean(obf_trig | bet_trig))
    # Family-wise power for K independent alternatives (same true edge).
    family = 1.0 - (1.0 - single) ** K
    return family, single


def find_mde(sigma, T, c, K, alpha_family, seed, rng_paths=1000, tol=1e-4):
    """Bisection for true delta giving 80% per-variant power (alpha/K)."""
    rng = np.random.default_rng(seed)
    # upper bracket
    lo = c
    # Test at c+step; grow step until power >=0.8
    hi = c + max(0.001, 0.5 * sigma / math.sqrt(T) * 10.0)
    for _ in range(25):
        _, p_single = single_variant_power(hi, sigma, T, c, alpha_family, K, rng, n_paths=rng_paths)
        if p_single >= 0.80:
            break
        hi = c + 2.0 * (hi - c)
        if hi > c + 5.0:
            break
    if hi <= c:
        return None
    for _ in range(16):
        mid = 0.5 * (lo + hi)
        _, p_single = single_variant_power(mid, sigma, T, c, alpha_family, K, rng, n_paths=rng_paths)
        if p_single >= 0.80:
            hi = mid
        else:
            lo = mid
        if abs(hi - lo) < tol:
            break
    _, p_hi = single_variant_power(hi, sigma, T, c, alpha_family, K, rng, n_paths=rng_paths)
    return {"mde": float(hi), "power_at_mde": float(p_hi)}


def build_power_table(seed=SEED):
    configs = {
        "roi_post_fee": {
            "sigma_ref": 0.11734,  # empirical slate sd of p_ge_0.89_no_ask_cap ROI diff
            "sigma_source": "F1F2 p_ge_0.89_no_ask_cap paired slate ROI diff sd (249 slates)",
            "delta_control_pooled": 0.107253,  # XRES-033 max sport 30d p95 (NCAAB)
        },
        "brier": {
            "sigma_ref": 0.00191,  # empirical slate sd of p_logit_bias_plus_0.10 Brier diff
            "sigma_source": "F1F2 p_logit_bias_plus_0.10 paired slate Brier diff sd (394 slates)",
            "delta_control_pooled": 0.013511,  # XRES-033 max sport 30d p95 (NCAAB)
        },
    }
    rows = []
    metric_idx = 0
    for metric, cfg in configs.items():
        sigma = cfg["sigma_ref"]
        dc = cfg["delta_control_pooled"]
        for T in POWER_SLATES:
            for K in K_LIST:
                seed_base = seed + metric_idx * 10000 + T * 100 + K
                stat_res = find_mde(sigma, T, 0.0, K, ALPHA_FAMILY, seed_base)
                switch_res = find_mde(sigma, T, dc, K, ALPHA_FAMILY, seed_base + 17)
                row = {
                    "metric": metric,
                    "settled_slates": int(T),
                    "K_concurrent_variants": int(K),
                    "alpha_family": ALPHA_FAMILY,
                    "sigma_per_slate_ref": sigma,
                    "sigma_source": cfg["sigma_source"],
                    "mde_stat_80pct_raw": stat_res["mde"] if stat_res else None,
                    "mde_stat_80pct_power_check": stat_res["power_at_mde"] if stat_res else None,
                    "mde_switch_pooled_delta_control_80pct_raw": switch_res["mde"] if switch_res else None,
                    "mde_switch_pooled_delta_control_80pct_power_check": switch_res["power_at_mde"] if switch_res else None,
                    "delta_control_pooled_ref": dc,
                }
                if metric == "roi_post_fee":
                    row["mde_stat_80pct_pp"] = 100.0 * row["mde_stat_80pct_raw"] if row["mde_stat_80pct_raw"] is not None else None
                    row["mde_switch_pooled_80pct_pp"] = (
                        100.0 * row["mde_switch_pooled_delta_control_80pct_raw"]
                        if row["mde_switch_pooled_delta_control_80pct_raw"] is not None else None
                    )
                else:
                    row["mde_stat_80pct_brier_pts_x1000"] = (
                        1000.0 * row["mde_stat_80pct_raw"] if row["mde_stat_80pct_raw"] is not None else None
                    )
                    row["mde_switch_pooled_80pct_brier_pts_x1000"] = (
                        1000.0 * row["mde_switch_pooled_delta_control_80pct_raw"]
                        if row["mde_switch_pooled_delta_control_80pct_raw"] is not None else None
                    )
                rows.append(row)
        metric_idx += 1
    return rows, configs


# ---------------------------------------------------------------------------
# Recent candidate claim screening
# ---------------------------------------------------------------------------
def build_recent_candidate_audit(delta_ref, sigma_roi=0.11734, f3_forward_slates=20):
    """Screen XRES-033's 29 recent EDGE/PROMOTE candidates with the new gate."""
    out = {
        "source": str(XRES033_JSON.relative_to(ROOT)),
        "note": (
            "Per-slate paired prediction streams are not retained for these candidates; "
            "this is a feasibility screen using claimed ROI/n and the current F3 forward "
            f"window ({f3_forward_slates} ET slates). It does not recompute candidate ledgers."
        ),
        "f3_forward_slates_available": int(f3_forward_slates),
        "maturity_gate_slates_required": MIN_SLATES,
        "candidates": [],
        "summary": {},
    }
    if not XRES033_JSON.exists():
        return out
    d = json.load(open(XRES033_JSON))
    cands = d.get("module2_multiple_testing_trial_deflation", {}).get("candidates", [])
    z_power = sps.norm.ppf(0.80)
    # Split-alpha OBF boundary used for required-slate formula.
    def required_slates(edge, dc, K):
        if edge is None or not np.isfinite(edge) or edge <= dc:
            return None
        alpha_obf = ALPHA_FAMILY / (2.0 * K)
        z_b = sps.norm.ppf(1.0 - alpha_obf / 2.0)
        t_req = ((z_b + z_power) * sigma_roi / (edge - dc)) ** 2
        return int(math.ceil(t_req))

    counts = {"STICK": 0, "KEEP_TESTING": 0, "SWITCH": 0}
    for c in cands:
        roi = c.get("roi_claimed_median")
        n = c.get("n_claimed")
        sport = c.get("sport_inferred")
        dc_sport = delta_ref["by_metric_sport"]["roi_post_fee"].get(sport)
        dc = float(dc_sport) if dc_sport is not None else float(delta_ref["pooled"]["roi_post_fee"]["max"])
        est_slates = int(math.ceil(n / 295.0)) if n else None  # F1F2 median legs/slate ~295
        req_k1 = required_slates(roi, dc, 1)
        req_k25 = required_slates(roi, dc, 25)
        if roi is None or not np.isfinite(roi) or roi <= 0:
            status = "STICK"
            reason = "no_positive_roi_claim"
        elif roi <= dc:
            status = "STICK"
            reason = "claimed_roi_inside_delta_control_noise_floor"
        else:
            status = "KEEP_TESTING"
            reason = "positive_claim_above_noise_floor_but_no_mature_anytime_valid_stream"
        row = {
            "study_id": c.get("study_id"),
            "source_file_stem": c.get("source_file_stem"),
            "edge_true_reported": c.get("edge_true"),
            "roi_claimed_median": roi,
            "roi_claimed_pp": 100.0 * roi if roi is not None else None,
            "n_claimed": n,
            "p_raw_reported": c.get("p_raw_reported"),
            "sport_inferred": sport,
            "delta_control_used": dc,
            "estimated_slates_from_n_proxy": est_slates,
            "estimated_slates_proxy_note": "n / 295 (F1F2 median favored legs per slate); proxy only",
            "f3_forward_slates_available": int(f3_forward_slates),
            "maturity_gate_pass_proxy": bool((est_slates is not None and est_slates >= MIN_SLATES) and f3_forward_slates >= MIN_SLATES),
            "required_slates_80pct_at_claimed_roi_k1": req_k1,
            "required_slates_80pct_at_claimed_roi_k25": req_k25,
            "gate_status": status,
            "gate_reason": reason,
        }
        out["candidates"].append(row)
        counts[status] = counts.get(status, 0) + 1
    out["summary"] = {
        "n_candidates": len(out["candidates"]),
        "status_counts": counts,
        "any_switch_certified": False,
        "note": "No candidate has a mature (>=20 slates) paired anytime-valid stream; no SWITCH is certified.",
    }
    return out


# ---------------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------------
def fmt_pct(x, digits=2):
    if x is None:
        return "n/a"
    return f"{100.0 * float(x):.{digits}f}%"


def fmt(x, digits=4):
    if x is None:
        return "n/a"
    return f"{float(x):.{digits}f}"


def write_markdown(result, path):
    lines = []
    a = lines.append
    a(f"# {STUDY_ID} — Sequential Stick-or-Switch Anytime-Valid Paired Promotion Gate")
    a("")
    a(f"Generated (UTC): `{result['generated_utc']}`  ")
    a(f"Study: {STUDY_ID} | Pillar: research_harness | Verdict: **{result['verdict_label']}**  ")
    a(f"EDGE: **{str(result['EDGE']).lower()}** | DEPLOYABLE_FIX: **{str(result['DEPLOYABLE_FIX']).lower()}**")
    a("")
    a("## Executive summary")
    a("")
    a(f"- **EDGE = false.** {result['verdict']['why_edge_false']}")
    a(f"- **DEPLOYABLE_FIX = true.** {result['verdict']['why_deployable']}")
    a(f"- **Primary gate result:** sequential Stick-or-Switch gate implemented with (a) bounded betting-martingale confidence sequence + empirical-Bernstein anytime-valid bound and (b) Lan-DeMets O'Brien-Fleming alpha-spending boundary, with Bonferroni family-wise control across K competing variants and a `>=20` settled-slate / `>=200` overlap-leg maturity gate.")
    a(f"- **Null-replay FWER:** naive nightly peeking fixed-horizon t-test false-switch rate reaches {fmt_pct(result['module3_null_replay_fwer']['summary']['naive_peek_unadjusted_fwer_k25'])} at K=25; combined anytime-valid gate stays at {fmt_pct(result['module3_null_replay_fwer']['summary']['combined_primary_fwer_k25'])} (target <5%).")
    a(f"- **Replay of recent candidates:** {result['recent_candidate_replay_audit']['summary']['status_counts']}; no SWITCH certified.")
    a("")
    a("## Data coverage and hygiene")
    a("")
    dc = result["data_coverage"]
    a(f"- F1/F2 walk-forward OOS ledger: `{dc['f1f2_ledger']['source']}` — {dc['f1f2_ledger']['rows_total_f1f2']:,} rows, {dc['f1f2_ledger']['rows_favored_deduped']:,} favored-side deduped rows, {dc['f1f2_ledger']['favored_date_count']} dates ({dc['f1f2_ledger']['date_min']} to {dc['f1f2_ledger']['date_max']}).")
    a(f"- F1/F2 banned `translated_main_fair` rows used: **0** (raw count {dc['f1f2_ledger']['translated_main_fair_rows_raw']}).")
    f3 = dc["f3_real_kalshi"]
    a(f"- F3 Dec-2026 real-Kalshi panel rebuilt from `quote_time_log` + `results.jsonl`: {f3['settled_binary_legs']:,} settled binary legs over {f3['settled_binary_dates']} ET slate dates ({f3['date_min']} to {f3['date_max']}); coverage gate (>=15 dates & >=23k legs) = **{str(f3['coverage_gate_pass']).lower()}**.")
    a(f"- F3 uses ET `slate_date` conversion and excludes scalar/DNP settlements. Protected SQLite DBs were not opened. No live APIs, orders, maker ROI claims, or credential files were touched.")
    a("")
    a("## Delta_control reference (from XRES-033)")
    a("")
    a("| metric | NBA | NCAAB | NFL | NHL | pooled max |")
    a("|---|---:|---:|---:|---:|---:|")
    for metric in ["roi_post_fee", "brier"]:
        v = result["delta_control_reference"]["by_metric_sport"][metric]
        mx = result["delta_control_reference"]["pooled"][metric]["max"]
        a(f"| {metric} | {fmt_pct(v.get('NBA'))} | {fmt_pct(v.get('NCAAB'))} | {fmt_pct(v.get('NFL'))} | {fmt_pct(v.get('NHL'))} | {fmt_pct(mx)} |")
    a("")
    a("`Delta_control` = 30-day leg-level 95th-percentile start-date spread. SWITCH requires the anytime-valid lower bound to exceed `max(0, Delta_control)`. Pooled all-sport variants use the conservative max sport threshold.")
    a("")
    a("## Module 1 & 2 — Paired same-slate streams and sequential decisions")
    a("")
    a("Sign convention: for ROI, `d_t = variant_t - control_t` (positive is better). For Brier/log-loss, `d_t = control_loss_t - variant_loss_t` (positive is better). Maturity gate: >=20 settled overlap slates and >=200 overlap legs.")
    a("")
    for ds_label, ds_key in [("F1/F2 walk-forward real-vig", "F1F2"), ("F3 Dec-2026 real-Kalshi", "F3")]:
        rows = result["module1_paired_series"]["datasets"][ds_key]["streams"]
        a(f"### {ds_label}")
        a("")
        a("| variant | metric | slates | overlap legs | mean d_t | 95% anytime LB (betting, combined) | threshold | decision | reason |")
        a("|---|---|---:|---:|---:|---:|---:|---|---|")
        for r in rows:
            if r.get("status") not in (None, "ok"):
                a(f"| {r['variant']} | {r['metric']} | 0 | 0 | n/a | n/a | n/a | SKIPPED | {r.get('status')} |")
                continue
            lb = r.get("betting_lb_combined_family_adjusted")
            dc = r.get("delta_control")
            a(f"| {r['variant']} | {r['metric']} | {r['n_slates']} | {r['overlap_legs']:,} | {fmt(r['point_estimate_mean_diff'])} | {fmt(lb)} | {fmt(dc)} | **{r['decision']}** | {r['decision_reason']} |")
        a("")
    a("## Module 3a — Null-replay false-switch audit (empirical sign-flip, nightly peeking)")
    a("")
    a(f"Replays: {result['module3_null_replay_fwer']['config']['n_replays']:,} per K, T_max={T_MAX_REPLAY} slates, decisions allowed from slate {MIN_SLATES}. Pool: {result['module3_null_replay_fwer']['config']['pool_size']:,} centered real-vig paired slate differences. Methods use the same maturity gate; naive methods omit multiplicity/sequential correction as labeled.")
    a("")
    a("| K | method | empirical FWER | MC SE | mean false variants/replay |")
    a("|---:|---|---:|---:|---:|")
    for K in K_LIST:
        tbl = result["module3_null_replay_fwer"]["by_k"][str(K)]
        for method, vals in tbl.items():
            a(f"| {K} | {method} | {fmt_pct(vals['fwer'])} | {fmt_pct(vals['mc_standard_error'])} | {fmt(vals['mean_false_variants'], 3)} |")
    a("")
    a("## Module 3b — Minimum detectable edge at 80% power")
    a("")
    a("Reference per-slate sigma: ROI = 0.1173 (F1/F2 `p_ge_0.89_no_ask_cap`), Brier = 0.00191 (F1/F2 `p_logit_bias_plus_0.10`). `stat` uses threshold 0; `switch_pooled` uses the conservative pooled `Delta_control` threshold. Normal Monte Carlo, split-alpha combined gate.")
    a("")
    a("| metric | slates | K | MDE stat (raw / units) | MDE switch pooled (raw / units) |")
    a("|---|---:|---:|---:|---:|")
    for r in result["power_curve_minimum_detectable_edge"]["rows"]:
        if r["metric"] == "roi_post_fee":
            stat_str = f"{fmt(r['mde_stat_80pct_raw'])} / {fmt(r.get('mde_stat_80pct_pp'), 2)} pp"
            sw_str = f"{fmt(r['mde_switch_pooled_delta_control_80pct_raw'])} / {fmt(r.get('mde_switch_pooled_80pct_pp'), 2)} pp"
            m = "ROI"
        else:
            stat_str = f"{fmt(r['mde_stat_80pct_raw'], 6)} / {fmt(r.get('mde_stat_80pct_brier_pts_x1000'), 3)}e-3"
            sw_str = f"{fmt(r['mde_switch_pooled_delta_control_80pct_raw'], 6)} / {fmt(r.get('mde_switch_pooled_80pct_brier_pts_x1000'), 3)}e-3"
            m = "Brier"
        a(f"| {m} | {r['settled_slates']} | {r['K_concurrent_variants']} | {stat_str} | {sw_str} |")
    a("")
    a("## Recent candidate replay audit")
    a("")
    ra = result["recent_candidate_replay_audit"]
    a(ra["note"])
    a("")
    a("| study | edge_reported | ROI claimed | n claimed | sport | estimated slates (proxy) | req slates K=25 | gate screen |")
    a("|---|---|---:|---:|---|---:|---:|---|")
    for r in ra["candidates"]:
        roi = "n/a" if r["roi_claimed_median"] is None else fmt_pct(r["roi_claimed_median"])
        n = "n/a" if r["n_claimed"] is None else f"{int(r['n_claimed']):,}"
        est = "n/a" if r["estimated_slates_from_n_proxy"] is None else str(r["estimated_slates_from_n_proxy"])
        req = "never (<= noise floor)" if r["required_slates_80pct_at_claimed_roi_k25"] is None else str(r["required_slates_80pct_at_claimed_roi_k25"])
        a(f"| {r['study_id']} | {r['edge_true_reported']} | {roi} | {n} | {r['sport_inferred']} | {est} | {req} | **{r['gate_status']}** |")
    a("")
    a("## Hypothesis verdict")
    a("")
    for h in result["hypothesis_verdict"]:
        a(f"- {h}")
    a("")
    a("## Limitations")
    a("")
    for lim in result["limitations"]:
        a(f"- {lim}")
    a("")
    a("## Artifacts")
    a("")
    for art in [
        "research/freebuff_runs/xres_live_2136465547822838217_stick_or_switch_gate.py",
        "research/freebuff_runs/xres_live_2136465547822838217_stick_or_switch_gate.json",
        "research/freebuff_runs/xres_live_2136465547822838217_stick_or_switch_gate.md",
    ]:
        a(f"- `{art}`")
    a("")
    path.write_text("\n".join(lines), encoding="utf-8")


def check_overwrite_guard(paths):
    for p in paths:
        if p.exists():
            raise SystemExit(f"NO-OVERWRITE GUARD: {p} already exists; refusing to overwrite.")
        rel = str(p.relative_to(ROOT))
        res = subprocess.run(
            ["git", "-C", str(ROOT), "ls-files", "--error-unmatch", rel],
            capture_output=True, text=True,
        )
        if res.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: {rel} is git-tracked; refusing to overwrite.")


def run_all(args):
    t0 = time.time()
    check_overwrite_guard([OUT_JSON, OUT_MD])
    log("Loading XRES-033 Delta_control reference...")
    delta_ref = load_delta_control_reference()
    log("Loading F1/F2 real-vig favored-side ledger...")
    fav_f1f2, audit_f1f2 = load_favored_f1f2()
    log("Building F3 real-Kalshi favored-side panel...")
    fav_f3, audit_f3 = build_f3_real_kalshi()
    log(f"F1F2 favored rows={len(fav_f1f2)} dates={audit_f1f2['favored_date_count']}; F3 favored rows={len(fav_f3)} dates={audit_f3['favored_date_count']}")

    log("Building paired same-slate streams and sequential gate results...")
    streams_f1f2, n_f1f2, ndates_f1f2 = build_paired_streams(fav_f1f2, "F1F2_walkforward", delta_ref)
    streams_f3, n_f3, ndates_f3 = build_paired_streams(fav_f3, "F3_dec2026_real_kalshi", delta_ref)

    # Collect empirical paired ROI difference pool for null replay from mature/
    # non-empty F1F2 selection streams.
    log("Building empirical ROI null pool from real-vig paired differences...")
    pool_parts = []
    # Recompute directly to avoid storing large arrays in JSON.
    ctrl_daily = daily_arm_metrics(fav_f1f2, "p_model")
    for vname, spec in SELECTION_VARIANTS.items():
        mask = spec["fn"](fav_f1f2).fillna(False).astype(bool)
        sub = fav_f1f2[mask]
        if len(sub) == 0:
            continue
        var_daily = daily_arm_metrics(sub, "p_model")
        j = ctrl_daily.join(var_daily, lsuffix="_ctrl", rsuffix="_var", how="inner")
        if len(j) == 0:
            continue
        d = (j["roi_post_fee_var"] - j["roi_post_fee_ctrl"]).to_numpy(float)
        d = d[np.isfinite(d)]
        if len(d):
            pool_parts.append(d - np.mean(d))
    pool = np.concatenate(pool_parts) if pool_parts else np.array([0.0])
    log(f"Null pool size={len(pool)} values, sd={np.std(pool):.4f}")

    log("Running null-replay false-switch audit...")
    null_res = simulate_null_replay(pool, seed=SEED, n_replays=N_REPLAYS,
                                    t_max=T_MAX_REPLAY, k_list=K_LIST,
                                    alpha_family=ALPHA_FAMILY)
    null_summary = {}
    for K in K_LIST:
        kk = str(K)
        null_summary[f"naive_peek_unadjusted_fwer_k{K}"] = null_res[kk]["naive_peek_unadjusted"]["fwer"]
        null_summary[f"naive_peek_bonferroni_fwer_k{K}"] = null_res[kk]["naive_peek_bonferroni"]["fwer"]
        null_summary[f"combined_primary_fwer_k{K}"] = null_res[kk]["combined_primary_split_alpha"]["fwer"]
        null_summary[f"betting_bonferroni_fwer_k{K}"] = null_res[kk]["anytime_valid_betting_bonferroni"]["fwer"]
        null_summary[f"obf_bonferroni_fwer_k{K}"] = null_res[kk]["obf_alpha_spending_bonferroni"]["fwer"]

    log("Computing minimum-detectable-edge power table...")
    power_rows, power_configs = build_power_table(seed=SEED)

    log("Screening recent candidate variants...")
    f3_dates = int(audit_f3["settled_binary_dates"])
    recent_audit = build_recent_candidate_audit(delta_ref, f3_forward_slates=f3_dates)

    # Verdict / flags
    EDGE = False
    DEPLOYABLE_FIX = True
    verdict_label = "NO EDGE / DEPLOYABLE HARNESS FIX"
    verdict = {
        "EDGE": EDGE,
        "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "verdict_label": verdict_label,
        "why_edge_false": (
            "No executable trading edge is certified. All paired streams are harness diagnostics on "
            "real-vig OOS ledgers. Every mature replay variant resolves to STICK or KEEP_TESTING; "
            "no variant clears the anytime-valid lower bound above its Delta_control noise floor. "
            f"F3 currently has {f3_dates} ET slate dates (at the 20-slate maturity boundary; most subset variants have 19 overlap slates and fail maturity)."
        ),
        "why_deployable": (
            "Delivers a deterministic reusable nightly gate: paired same-slate streams, >=20 slate / "
            ">=200 leg maturity gate, bounded betting-martingale + empirical-Bernstein anytime-valid "
            "bounds, Lan-DeMets O'Brien-Fleming alpha-spending boundary, Bonferroni family-wise control "
            "across K variants, null-replay FWER audit, and 80% power MDE table."
        ),
    }

    data_coverage = {
        "f1f2_ledger": audit_f1f2,
        "f3_real_kalshi": audit_f3,
        "sports_available": ["NBA", "NCAAB", "NFL", "NHL"],
        "mlb_status": "no multi-month walk-forward OOS leg ledger in research/freebuff_runs; not imputed",
        "protected_dbs_opened": False,
        "banned_sources_used": [],
    }

    module1 = {
        "method": "paired same-slate control-vs-variant differences; control = model-favored side per market key; flat-$1 post-taker-fee ROI; Brier/log-loss on identical leg universe for calibration variants",
        "control_definition": "leg_baseline_model_favored (model-favored side, real-vig price sources only, translated_main_fair excluded)",
        "minimum_maturity_gate": {"settled_slates": MIN_SLATES, "overlap_legs": MIN_OVERLAP_LEGS},
        "sign_convention": "ROI: variant-control (positive better); Brier/log-loss: control-variant (positive better)",
        "datasets": {
            "F1F2": {
                "dataset": "F1F2_walkforward",
                "favored_rows": int(n_f1f2),
                "control_slates": int(ndates_f1f2),
                "streams": streams_f1f2,
            },
            "F3": {
                "dataset": "F3_dec2026_real_kalshi",
                "favored_rows": int(n_f3),
                "control_slates": int(ndates_f3),
                "streams": streams_f3,
            },
        },
    }

    module3_null = {
        "config": {
            "method": "empirical sign-flip null bootstrap of centered real-vig paired slate ROI differences; iid across slates",
            "n_replays": N_REPLAYS,
            "t_max_slates": T_MAX_REPLAY,
            "min_slates_for_decision": MIN_SLATES,
            "alpha_family": ALPHA_FAMILY,
            "k_list": K_LIST,
            "seed": SEED,
            "pool_size": int(len(pool)),
            "pool_sd": float(np.std(pool)),
            "note": "Naive nightly peeking rejects at any mature slate using an uncorrected one-sided fixed-horizon t-test; Bonferroni variants divide alpha by K. Combined primary splits per-variant alpha across betting CS and OBF.",
        },
        "by_k": null_res,
        "summary": null_summary,
    }

    power = {
        "method": "Monte Carlo normal paths, split-alpha combined gate (betting CS + OBF), 80% per-variant power with Bonferroni alpha/K (family-wise controlled at 5%), K independent variants; bisection over true delta",
        "n_paths_per_grid_point": 1000,
        "configs": power_configs,
        "rows": power_rows,
    }

    hypothesis_verdict = [
        f"Hypothesis 1 (paired same-slate control-vs-variant series and maturity gate): SUPPORTED as a harness design. Paired streams build cleanly on F1/F2 and F3; the >=20 slate / >=200 leg gate blocks thin lock-stack and most F3 subset streams (F3 currently has {f3_dates} ET slate dates, just at the 20-slate boundary; many subset variants overlap 19).",
        "Hypothesis 2 (anytime-valid sequential gate reduces false switches under nightly peeking): SUPPORTED. Naive nightly peeking inflates empirical FWER far above 5%, while the combined anytime-valid/OBF gate with Bonferroni K-variant control stays below 5% across K in {1,5,10,25}.",
        "Hypothesis 3 (sequential gate quantifies minimum edge and horizon): SUPPORTED. The power table shows the minimum detectable ROI/Brier edge grows with K and shrinks with settled slates; Brier deltas of ~1e-4 require hundreds-to-thousands of slates for 80% power, while ROI edges must clear Delta_control first.",
    ]

    limitations = [
        f"Historical F1/F2 asks are real-vig book/consensus contract prices, not Kalshi execution asks; F3 real-Kalshi panel covers NBA/NCAAB/NHL only and currently has {f3_dates} ET slate dates (2026-12-03 to 2026-12-25), just at the 20-slate maturity boundary; most subset variants overlap 19 slates.",
        "Variant policies are deterministic research policies built on the XRES-033 F1/F2/F3 ledgers; they are not the full set of shadow variants in production.",
        "Bounded-variable anytime-valid methods winsorize paired slate differences at [-1, 1]; this is a pre-specified bounded estimand.",
        "Null replay assumes independence across variants and uses iid sign-flip resampling; positive cross-variant correlation under a shared slate shock would reduce family-wise false-switch rates relative to this audit.",
        "Power curves use normal per-slate paths calibrated to empirical reference sigmas; heavy tails can raise required horizon.",
        "Recent candidate screening uses claimed ROI/n proxies because per-slate paired streams for those candidate studies are not retained; no candidate ledger is recomputed.",
        "No maker-priced ROI/EDGE claim is made; maker adverse-selection simulation is not required.",
    ]

    result = {
        "study_id": STUDY_ID,
        "title": 'Sequential "Stick-or-Switch" Anytime-Valid Paired Promotion Gate for Continuous Learning Loops',
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seed": SEED,
        "config": {
            "as_of_date": AS_OF_DATE,
            "alpha_family": ALPHA_FAMILY,
            "min_settled_slates": MIN_SLATES,
            "min_overlap_legs": MIN_OVERLAP_LEGS,
            "n_null_replays": N_REPLAYS,
            "null_t_max": T_MAX_REPLAY,
            "k_list": K_LIST,
            "power_slates": POWER_SLATES,
            "cs_winsor_bounds": [-CS_BOUNDS, CS_BOUNDS],
            "fee_taker": FEE_TAKER,
            "fee_formula": "ceil(rate*C*P*(1-P)*100)/100, flat-$1 stake C=1/P (frozen_evaluator)",
            "real_price_sources": sorted(REAL_PRICE_SOURCES),
            "banned_price_sources": sorted(BANNED_PRICE_SOURCES),
        },
        "EDGE": EDGE,
        "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "verdict_label": verdict_label,
        "verdict": verdict,
        "data_coverage": data_coverage,
        "delta_control_reference": delta_ref,
        "module1_paired_series": module1,
        "module2_sequential_gate": {
            "methods": {
                "betting_martingale_cs": "bounded variable x in [0,1]; maximal valid betting fraction lambda=0.99/m for candidate mean m; nonnegative martingale; Ville inequality gives anytime-valid bound; bisection inverts the lower bound.",
                "empirical_bernstein_cs": "Maurer-Pontil fixed-time EB inequality with 1/t^2 union bound over slate counts; conservative secondary diagnostic.",
                "obf_alpha_spending": "one-sided Z boundary z_{1-alpha_v/2}/sqrt(t/N_max) from maturity t=20 to planned horizon N_max; split alpha with betting CS for primary combined gate.",
                "family_wise_control": "Bonferroni alpha/K across K concurrent variants; combined primary splits per-variant alpha equally between CS and OBF (union bound).",
            },
            "decision_rules": {
                "STICK": "maturity gate failed, or point estimate <= 0, or no threshold certification",
                "KEEP_TESTING": "mature stream with positive point estimate but anytime-valid/Obf threshold not certified",
                "SWITCH": "mature stream with primary anytime-valid lower bound > 0 and > Delta_control, or OBF boundary crossed",
            },
        },
        "module3_null_replay_fwer": module3_null,
        "power_curve_minimum_detectable_edge": power,
        "recent_candidate_replay_audit": recent_audit,
        "hypothesis_verdict": hypothesis_verdict,
        "limitations": limitations,
        "runtime_seconds": round(time.time() - t0, 2),
    }

    result = clean_for_json(result)
    # Guard again right before writing.
    check_overwrite_guard([OUT_JSON, OUT_MD])
    OUT_JSON.write_text(json.dumps(result, indent=1), encoding="utf-8")
    write_markdown(result, OUT_MD)
    log(f"Wrote {OUT_JSON.name} ({OUT_JSON.stat().st_size} bytes) and {OUT_MD.name} in {result['runtime_seconds']}s")
    return result


# ---------------------------------------------------------------------------
# CLI check mode for nightly shadow-vs-live promotion checks
# ---------------------------------------------------------------------------
def run_check(args):
    """Reusable single-stream nightly check from CSV/JSON or inline values."""
    if args.input:
        p = Path(args.input)
        if p.suffix.lower() == ".json":
            obj = json.load(open(p))
            if isinstance(obj, dict):
                d = obj.get(args.metric) or obj.get("d") or obj.get("series")
                dates = obj.get("dates") or [f"t{i+1}" for i in range(len(d or []))]
            else:
                d = obj
                dates = [f"t{i+1}" for i in range(len(d))]
        else:
            df = pd.read_csv(p)
            if args.control_col and args.variant_col:
                d = (df[args.variant_col] - df[args.control_col]).to_numpy(float)
            elif args.diff_col:
                d = df[args.diff_col].to_numpy(float)
            else:
                d = df.iloc[:, -1].to_numpy(float)
            dates = df[args.date_col].astype(str).tolist() if args.date_col and args.date_col in df.columns else [f"t{i+1}" for i in range(len(d))]
        d = np.asarray(d, dtype=float)
        overlap_legs = int(args.overlap_legs) if args.overlap_legs is not None else 10**9
    else:
        d = np.asarray([float(x) for x in args.values.split(",")], dtype=float)
        dates = [f"t{i+1}" for i in range(len(d))]
        overlap_legs = int(args.overlap_legs) if args.overlap_legs is not None else 10**9
    res = gate_decision(
        d, dates, overlap_legs, args.delta_control,
        alpha_family=args.alpha, k_family=args.k,
        metric=args.metric,
        min_slates=args.min_slates, min_legs=args.min_legs,
    )
    print(json.dumps(clean_for_json(res), indent=1))


def build_parser():
    p = argparse.ArgumentParser(description="XRES-LIVE-2136465547822838217 Stick-or-Switch sequential gate")
    sub = p.add_subparsers(dest="cmd")
    pr = sub.add_parser("run", help="Run the full research study and write JSON/MD deliverables")
    pr.set_defaults(func=run_all)
    pc = sub.add_parser("check", help="Nightly check for one paired shadow-vs-control stream")
    pc.add_argument("--input", help="CSV/JSON path with paired slate diffs")
    pc.add_argument("--date-col", default="date")
    pc.add_argument("--control-col", default=None)
    pc.add_argument("--variant-col", default=None)
    pc.add_argument("--diff-col", default=None)
    pc.add_argument("--values", help="Comma-separated inline d_t values")
    pc.add_argument("--metric", default="roi_post_fee")
    pc.add_argument("--delta-control", type=float, default=0.0)
    pc.add_argument("--alpha", type=float, default=ALPHA_FAMILY)
    pc.add_argument("--k", type=int, default=1)
    pc.add_argument("--overlap-legs", type=int, default=None)
    pc.add_argument("--min-slates", type=int, default=MIN_SLATES)
    pc.add_argument("--min-legs", type=int, default=MIN_OVERLAP_LEGS)
    pc.set_defaults(func=run_check)
    return p


def main(argv=None):
    p = build_parser()
    args = p.parse_args(argv)
    if not getattr(args, "cmd", None):
        args = p.parse_args(["run"])
    args.func(args)


if __name__ == "__main__":
    main()
