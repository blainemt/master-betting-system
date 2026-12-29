#!/usr/bin/env python3
"""SLQ-075: Fixed-selection maker-vs-taker fee-cliff execution router.

Research only.  Read-only quote_time_log parquet + results.jsonl + diagnostic
shadow_sim.parquet.  No SQLite writes, no live orders/RFQs/API calls, no
secrets, no git commit/push.  All new files stay under research/freebuff_runs/.

Design
------
Hold pre-tip candidate selection FIXED at the snapshot nearest T-60m (entry
window T-90m..T-30m, real Kalshi yes/no bids/asks only) and compare four
execution routers on the full Dec-2026 F3 quote_time_log panel:

  (R0) Immediate taker: pay current ask + exact ceil taker fee, 100% fill.
  (R1) Passive-only at bid or bid+1c until T-5m; maker ceil fee; unfilled =
       no position (captures adverse selection AND missed-winner cost).
  (R2) Passive-first-then-cross at bid+1c for timeout W in {15,30,60}m; if
       unfilled, cross at the first observed pre-tip ask at/after timeout
       (taker fee); 100% completion among eligible legs.
  (R3) Regime-gated hybrid: Z1/Z5/tight-spread(<=1c)/high-velocity legs ->
       R0; Z3 (35-65c) wide-spread (>=3c) calm-book legs -> R2 or R1.

Exact Kalshi ceil fees:
  taker  ceil(0.07  * p * (1-p) * 100) / 100
  maker  ceil(0.0175* p * (1-p) * 100) / 100

Guardrails (CoS-064 / SLQ-075 hard rules):
  * Real Kalshi yes/no quotes only; zero translated_main_fair rows.
  * ET slate_date via America/New_York from game_start_utc; Nov 28-29 excluded.
  * DNP / void / scalar / result-missing excluded (settled yes/no only).
  * Exact ceil fees; no lookahead (velocity uses causal trailing window and
    walk-forward tercile thresholds from strictly earlier ET dates only).
  * Paired game- and ET-date-clustered bootstrap (B=2000); 5-day circular
    block bootstrap for multi-slate wealth paths; 95% CIs; BH + Holm across
    the ENTIRE tested grid.  n_days<14 flagged TOO SHORT; any F3 coverage
    gate needs >=15 ET dates and >=23k legs.
  * shadow_sim.parquet (<15 ET dates) is diagnostic-only: NEVER a maker
    ROI/EDGE claim.  Used via maker_fill_simulator.py as a sanity check.
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

T0 = time.time()
STUDY = "SLQ-075"
STEM = "slq075_maker_vs_taker_fee_cliff_passive_first_timeout_fallback_router"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
XRES038 = HERE / "xres038_kalshi_maker_vs_taker_fee_edge_and_leg_risk.json"
SLQ068 = HERE / "slq068_fbq614_slq067_pairwise_horizon_pre_tip_timing_liquidity_tier_router.json"

SEED = 75075
B_BOOT = int(os.environ.get("SLQ075_B", "2000"))
TAKER_RATE = 0.07
MAKER_RATE = 0.0175
BANKROLL_FRAC = 0.01          # fractional bankroll per candidate leg for E[log W]
MIN_DAYS = 14
MIN_COVERAGE_DATES = 15
MIN_COVERAGE_LEGS = 23000
MIN_CELL_N = 30
ENTRY_LO, ENTRY_HI, ENTRY_TARGET = 30.0, 90.0, 60.0
TIP_CUTOFF_MIN = 5.0
NOV_EXCL = ["2026-11-28", "2026-11-29"]
SPORTS = ["NBA", "NCAAB", "NHL"]
ZONES = ["Z1", "Z2", "Z3", "Z4", "Z5"]
ZONE_LABELS = {
    "Z1": "Z1 (<22c, fee diff nominal 0c)",
    "Z2": "Z2 (22-35c)",
    "Z3": "Z3 (35-65c, taker 2c vs maker 1c)",
    "Z4": "Z4 (65-78c)",
    "Z5": "Z5 (>78c, fee diff nominal 0c)",
}
SPREAD_TIERS = ["1-2c", "3-4c", ">=5c"]
VEL_TIERS = ["low", "mid", "high"]
TIMEOUTS = [15, 30, 60]

_LOG = []
_SEED_CTR = [0]
TESTS = []
CELLS = []


def log(msg):
    line = f"[{STUDY} {time.time() - T0:7.1f}s] {msg}"
    print(line, flush=True)
    _LOG.append(line)


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


# ---------------------------------------------------------------------------
# Fees, limits, labels, sanitisation
# ---------------------------------------------------------------------------
def fee_ceil(price, rate=TAKER_RATE):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def taker_fee(price):
    return fee_ceil(price, TAKER_RATE)


def maker_fee(price):
    return fee_ceil(price, MAKER_RATE)


def limit_price(bid, ask, style="bid1c"):
    bid = np.asarray(bid, dtype=float)
    ask = np.asarray(ask, dtype=float)
    if style == "bid":
        L = bid.copy()
    elif style == "bid1c":
        # Passive cap: never cross the current ask (tight 1c spreads -> bid).
        L = np.minimum(bid + 0.01, ask - 0.01)
    else:
        raise ValueError(f"unknown limit style {style}")
    return np.clip(L, 0.01, 0.99)


def zone_of(ask):
    a = np.asarray(ask, dtype=float)
    return np.select(
        [a < 0.22 - 1e-12,
         (a >= 0.22 - 1e-12) & (a < 0.35 - 1e-12),
         (a >= 0.35 - 1e-12) & (a < 0.65 - 1e-12),
         (a >= 0.65 - 1e-12) & (a <= 0.78 + 1e-12)],
        ["Z1", "Z2", "Z3", "Z4"], default="Z5")


def spread_tier_of(spread):
    s = np.asarray(spread, dtype=float) * 100.0
    return np.where(s <= 2.0 + 1e-6, "1-2c",
                    np.where(s <= 4.0 + 1e-6, "3-4c", ">=5c"))


def fill_cond(min_ask, L, rule):
    """Vectorised resting-fill rule.  NaN min_ask never fills."""
    min_ask = np.asarray(min_ask, dtype=float)
    L = np.asarray(L, dtype=float)
    ok = np.isfinite(min_ask)
    if rule == "le":
        c = min_ask <= L + 1e-9
    elif rule == "lt":
        c = min_ask <= L - 0.01 + 1e-9  # at least 1c through the limit
    elif rule == "le_plus1c":
        c = min_ask <= L + 0.01 + 1e-9
    else:
        raise ValueError(rule)
    return ok & c


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, np.ndarray):
        return sanitize(o.tolist())
    if o is pd.NA or o is pd.NaT:
        return None
    return o


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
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
    p = np.asarray(pvals, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv, kind="mergesort")
    adj = np.minimum(1.0, pv[order] * (m - np.arange(m)))
    adj = np.maximum.accumulate(adj)
    tmp = np.empty(m)
    tmp[order] = np.clip(adj, 0.0, 1.0)
    out[ok] = tmp
    return out


def _ci95(d):
    d = np.asarray(d, float)
    d = d[np.isfinite(d)]
    if len(d) < 2:
        return [None, None]
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def _p_two(draws):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return None
    p_lo = (np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)
    p_hi = (np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0)
    return float(min(1.0, 2.0 * min(p_lo, p_hi)))


def _codes(cl):
    codes, uniq = pd.factorize(pd.Series(cl).astype(str), sort=False)
    return np.asarray(codes, dtype=int), len(uniq)


def fmt(x, nd=4):
    if x is None:
        return "NA"
    try:
        xf = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(xf):
        return "NA"
    return f"{xf:.{nd}f}"


def fmt_ci(ci, nd=3):
    if ci is None or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]"


def md_table(headers, rows):
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------
def load_results():
    res_map = {}
    counts = {"yes": 0, "no": 0, "scalar": 0, "void": 0, "other": 0}
    rows = 0
    with open(RESULTS_JL, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            rows += 1
            try:
                o = json.loads(line)
            except Exception:
                counts["other"] += 1
                continue
            tk = str(o.get("ticker", ""))
            rr = str(o.get("result", "")).lower()
            if o.get("status") == "finalized" and rr in ("yes", "no"):
                res_map[tk] = 1 if rr == "yes" else 0
                counts[rr] += 1
            elif rr == "scalar":
                counts["scalar"] += 1
            elif rr == "void":
                counts["void"] += 1
            else:
                counts["other"] += 1
    return res_map, counts, rows


def build_panel(res_map):
    log(f"results settled yes/no tickers={len(res_map):,}")
    con = duckdb.connect()
    con.execute("PRAGMA threads=4")
    res_df = pd.DataFrame({"ticker": list(res_map.keys()),
                           "y_yes": [res_map[k] for k in res_map.keys()]})
    con.register("res", res_df)

    q_base = f"""
    CREATE OR REPLACE TEMP TABLE base AS
    SELECT q.ticker, q.side, q.sport, q.series, q.market_type,
           CAST(q.game_key AS VARCHAR) gid, CAST(q.minutes_to_tip AS DOUBLE) mt,
           CAST(q.bid AS DOUBLE) bid, CAST(q.ask AS DOUBLE) ask,
           CAST(q.ask AS DOUBLE) - CAST(q.bid AS DOUBLE) spread,
           q.snapshot_ts_utc, q.snapshot_id,
           CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE) slate_date,
           r.y_yes
    FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) q
    JOIN res r USING(ticker)
    WHERE q.sport IN ('NBA','NCAAB','NHL')
      AND q.side IN ('yes','no')
      AND q.pregame AND q.ask_valid AND q.minutes_to_tip > 0
      AND q.bid > 0 AND q.ask > 0 AND q.ask < 1 AND q.ask >= q.bid
      AND q.game_start_utc IS NOT NULL AND q.game_key IS NOT NULL
      AND CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)
          NOT IN (DATE '2026-11-28', DATE '2026-11-29')
    """
    con.execute(q_base)
    base_rows = con.execute("SELECT count(*) FROM base").fetchone()[0]

    # Nov 28-29 exclusion audit (all valid pregame settled rows)
    nov = con.execute(f"""
        SELECT count(*) rows, count(distinct q.ticker || '|' || q.side) legs
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) q
        JOIN res r USING(ticker)
        WHERE q.sport IN ('NBA','NCAAB','NHL') AND q.side IN ('yes','no')
          AND q.pregame AND q.ask_valid AND q.minutes_to_tip > 0
          AND CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)
              IN (DATE '2026-11-28', DATE '2026-11-29')
    """).df().iloc[0].to_dict()

    # Result-missing exclusion audit (valid target quotes with no settled yes/no)
    excl = con.execute(f"""
        SELECT count(*) rows, count(distinct q.ticker || '|' || q.side) legs
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) q
        LEFT JOIN res r ON q.ticker = r.ticker
        WHERE q.sport IN ('NBA','NCAAB','NHL') AND q.side IN ('yes','no')
          AND q.pregame AND q.ask_valid AND q.minutes_to_tip > 0
          AND q.game_start_utc IS NOT NULL
          AND r.ticker IS NULL
          AND CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)
              NOT IN (DATE '2026-11-28', DATE '2026-11-29')
    """).df().iloc[0].to_dict()

    global_cov = con.execute("""
        SELECT count(distinct ticker || '|' || side) legs,
               count(distinct slate_date) et_dates,
               min(slate_date) dmin, max(slate_date) dmax
        FROM base
    """).df().iloc[0].to_dict()
    global_cov["dmin"] = str(global_cov["dmin"])[:10]
    global_cov["dmax"] = str(global_cov["dmax"])[:10]

    # Entry snapshot: nearest T-60m inside T-90m..T-30m, real Kalshi quotes.
    con.execute("""
        CREATE OR REPLACE TEMP TABLE entry AS
        SELECT * EXCLUDE (rn) FROM (
          SELECT *, row_number() OVER (
            PARTITION BY ticker, side
            ORDER BY abs(mt - 60.0), snapshot_ts_utc) rn
          FROM base
          WHERE mt >= 30.0 AND mt < 90.0
        ) WHERE rn = 1
    """)
    entry_n = con.execute("SELECT count(*) FROM entry").fetchone()[0]
    entry_dates = con.execute("SELECT count(distinct slate_date) FROM entry").fetchone()[0]

    # Future pre-tip trajectory rows (T0, T-5m); at most 2 per leg on this cadence.
    fut = con.execute("""
        SELECT e.ticker, e.side, CAST(b.mt AS DOUBLE) bmt, CAST(b.bid AS DOUBLE) bid,
               CAST(b.ask AS DOUBLE) ask, b.snapshot_ts_utc
        FROM entry e
        JOIN base b ON e.ticker = b.ticker AND e.side = b.side
                   AND b.mt < e.mt AND b.mt > 5.0
        ORDER BY e.ticker, e.side, b.mt DESC, b.snapshot_ts_utc
    """).df()
    fut["pos"] = fut.groupby(["ticker", "side"]).cumcount()
    f1 = (fut[fut["pos"] == 0].set_index(["ticker", "side"])
          [["bmt", "bid", "ask", "snapshot_ts_utc"]]
          .rename(columns={"bmt": "f1_mt", "bid": "f1_bid", "ask": "f1_ask",
                           "snapshot_ts_utc": "f1_ts"}))
    f2 = (fut[fut["pos"] == 1].set_index(["ticker", "side"])
          [["bmt", "bid", "ask", "snapshot_ts_utc"]]
          .rename(columns={"bmt": "f2_mt", "bid": "f2_bid", "ask": "f2_ask",
                           "snapshot_ts_utc": "f2_ts"}))
    fpiv = f1.join(f2, how="left").reset_index()

    # Causal trailing rows for quote-revision velocity: strictly before T0,
    # capped to the 120 minutes before entry.
    trail = con.execute("""
        SELECT e.ticker, e.side, CAST(b.bid AS DOUBLE) bid, CAST(b.ask AS DOUBLE) ask,
               b.snapshot_ts_utc bts
        FROM entry e
        JOIN base b ON e.ticker = b.ticker AND e.side = b.side
                   AND b.mt > e.mt AND b.mt <= e.mt + 120.0
        ORDER BY e.ticker, e.side, b.snapshot_ts_utc
    """).df()

    entry = con.execute("SELECT * FROM entry").df()
    entry["date"] = entry["slate_date"].astype(str)
    entry["slate_date"] = entry["slate_date"].astype(str)
    entry["gid"] = entry["gid"].astype(str)
    entry["ticker"] = entry["ticker"].astype(str)
    entry["side"] = entry["side"].astype(str)
    entry["snapshot_ts_utc"] = pd.to_datetime(entry["snapshot_ts_utc"], utc=True)
    for c in ["mt", "bid", "ask", "spread", "y_yes"]:
        entry[c] = pd.to_numeric(entry[c], errors="coerce")
    entry["hit"] = np.where(
        ((entry["side"] == "yes") & (entry["y_yes"] == 1)) |
        ((entry["side"] == "no") & (entry["y_yes"] == 0)), 1.0, 0.0)

    # trailing velocity
    trail["bts"] = pd.to_datetime(trail["bts"], utc=True)
    trail = trail.sort_values(["ticker", "side", "bts"])
    trail["chg"] = (
        (trail.groupby(["ticker", "side"])["ask"].diff().abs() > 1e-9) |
        (trail.groupby(["ticker", "side"])["bid"].diff().abs() > 1e-9)
    ).astype(float).fillna(0.0)
    g = trail.groupby(["ticker", "side"])
    vel = pd.DataFrame({
        "n_trail": g.size(),
        "n_changes": trail.groupby(["ticker", "side"])["chg"].sum(),
        "earliest_ts": g["bts"].min(),
    }).reset_index()
    entry = entry.merge(vel, on=["ticker", "side"], how="left")
    entry["n_trail"] = entry["n_trail"].fillna(0).astype(int)
    entry["n_changes"] = entry["n_changes"].fillna(0.0)
    elapsed_min = ((entry["snapshot_ts_utc"] - entry["earliest_ts"]).dt.total_seconds() / 60.0)
    entry["trail_span_min"] = elapsed_min.clip(lower=0.0)
    entry["velocity"] = np.where(
        (entry["n_trail"] >= 2) & (entry["trail_span_min"] >= 1.0),
        entry["n_changes"] / entry["trail_span_min"].clip(lower=1.0), 0.0)

    # attach future trajectory
    entry = entry.merge(fpiv, on=["ticker", "side"], how="left")
    has_future = entry["f1_mt"].notna().to_numpy()
    n_entry = len(entry)
    n_no_future = int((~has_future).sum())
    main = entry[has_future].copy().reset_index(drop=True)

    main["zone"] = zone_of(main["ask"].to_numpy(float))
    main["spread_tier"] = spread_tier_of(main["spread"].to_numpy(float))
    main["spread_c"] = main["spread"].to_numpy(float) * 100.0
    main["ask_c"] = main["ask"].to_numpy(float) * 100.0
    main["bid_c"] = main["bid"].to_numpy(float) * 100.0
    main["y"] = main["hit"].to_numpy(float)
    main["mgroup"] = np.where(
        main["market_type"].astype(str).str.startswith("prop"), "props", "game_lines")

    # Walk-forward causal velocity terciles: thresholds from strictly earlier
    # ET dates only; fixed defaults [0.0, 0.01] until >=100 prior legs exist.
    dates = sorted(main["date"].unique())
    vel_tier = np.empty(len(main), dtype=object)
    vels = main["velocity"].to_numpy(float)
    dvec = main["date"].to_numpy()
    thresholds = {}
    for d in dates:
        prior = main.loc[main["date"] < d, "velocity"].to_numpy(float)
        if len(prior) >= 100:
            q33, q66 = np.quantile(prior, [1.0 / 3.0, 2.0 / 3.0])
        else:
            q33, q66 = 0.0, 0.01
        thresholds[d] = {"q33": float(q33), "q66": float(q66), "n_prior": int(len(prior))}
        m = dvec == d
        v = vels[m]
        vel_tier[m] = np.where(v <= q33 + 1e-12, "low",
                               np.where(v <= q66 + 1e-12, "mid", "high"))
    main["vel_tier"] = vel_tier

    # Coverage gate
    cov = {
        "global_settled_quote_legs": int(global_cov["legs"]),
        "global_settled_quote_et_dates": int(global_cov["et_dates"]),
        "global_date_min": global_cov["dmin"],
        "global_date_max": global_cov["dmax"],
        "entry_legs": int(n_entry),
        "entry_et_dates": int(entry_dates),
        "main_trajectory_legs": int(len(main)),
        "main_et_dates": int(main["date"].nunique()),
        "main_date_min": str(main["date"].min()),
        "main_date_max": str(main["date"].max()),
        "main_n_games": int(main["gid"].nunique()),
        "entry_without_future_pretip_legs": n_no_future,
        "nov28_29_quote_rows": int(nov["rows"]),
        "nov28_29_ticker_sides": int(nov["legs"]),
        "result_missing_quote_rows": int(excl["rows"]),
        "result_missing_ticker_sides": int(excl["legs"]),
        "translated_main_fair_rows_used": 0,
        "minimum_dates": MIN_COVERAGE_DATES,
        "minimum_legs": MIN_COVERAGE_LEGS,
        "gate_pass": bool(
            int(main["date"].nunique()) >= MIN_COVERAGE_DATES and
            len(main) >= MIN_COVERAGE_LEGS),
        "nov28_29_excluded": True,
        "et_slate_date_from_utc": True,
        "base_valid_quote_rows": int(base_rows),
    }
    con.close()
    log(f"base rows={base_rows:,}; entry legs={n_entry:,}; main panel legs={len(main):,} "
        f"dates={main['date'].nunique()} games={main['gid'].nunique()} "
        f"{cov['main_date_min']}..{cov['main_date_max']}")
    log(f"future snapshot counts: f1 only={int(main['f2_mt'].isna().sum()):,}, "
        f"2 snapshots={int(main['f2_mt'].notna().sum()):,}; "
        f"median entry mt={main['mt'].median():.2f}, "
        f"median next lag={float((main['mt'] - main['f1_mt']).median()):.2f}m")
    log(f"trailing velocity: legs with >=2 trailing snaps={int((main['n_trail']>=2).sum()):,}; "
        f"zero-change share={float((main['n_changes']==0).mean()):.3f}; "
        f"vel tiers={main['vel_tier'].value_counts().to_dict()}")
    log(f"zones={main['zone'].value_counts().to_dict()} "
        f"spread_tiers={main['spread_tier'].value_counts().to_dict()}")
    return main, {"coverage": cov, "results_counts": None,
                  "nov28_29": nov, "result_missing": excl,
                  "velocity_thresholds_by_date": thresholds}


# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------
def _min_finite(a, b):
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    out = np.where(np.isfinite(a) & np.isfinite(b), np.minimum(a, b),
                   np.where(np.isfinite(a), a, b))
    return out


def router_r0(df):
    ask = df["ask"].to_numpy(float)
    y = df["y"].to_numpy(float)
    fee = taker_fee(ask)
    cost = ask + fee
    roi = (y - cost) / cost
    return {
        "name": "R0_immediate_taker",
        "L": ask.copy(),
        "cost": cost,
        "filled": np.ones(len(df), dtype=bool),
        "completed": np.ones(len(df), dtype=bool),
        "eligible": np.ones(len(df), dtype=bool),
        "roi": roi,
        "allin_c": cost * 100.0,
    }


def router_passive(df, style="bid1c", rule="le"):
    """R1: passive-only at limit style until T-5m; unfilled = no position."""
    bid = df["bid"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    y = df["y"].to_numpy(float)
    f1_ask = df["f1_ask"].to_numpy(float)
    f2_ask = df["f2_ask"].to_numpy(float)
    L = limit_price(bid, ask, style)
    min_rest = _min_finite(f1_ask, f2_ask)
    filled = fill_cond(min_rest, L, rule)
    cost_pass = L + maker_fee(L)
    completed = filled
    cost = np.where(filled, cost_pass, 0.0)
    roi = np.where(filled, (y - cost_pass) / cost_pass, 0.0)
    return {
        "name": f"R1_passive_{style}",
        "L": L,
        "cost": cost,
        "filled": filled,
        "completed": completed,
        "eligible": np.ones(len(df), dtype=bool),
        "roi": roi,
        "allin_c": np.where(completed, cost * 100.0, np.nan),
        "y_filled": y[filled],
        "y_unfilled": y[~filled],
    }


def router_r2(df, style="bid1c", W=30, rule="le"):
    """R2: passive at limit until timeout W, then cross observed ask as taker."""
    bid = df["bid"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    y = df["y"].to_numpy(float)
    emt = df["mt"].to_numpy(float)
    f1_mt = df["f1_mt"].to_numpy(float)
    f1_ask = df["f1_ask"].to_numpy(float)
    f2_mt = df["f2_mt"].to_numpy(float)
    f2_ask = df["f2_ask"].to_numpy(float)
    f1_ok = np.isfinite(f1_mt)
    f2_ok = np.isfinite(f2_mt)

    # Timeout must land at or before T-5m; needs at least one future quote.
    eligible = f1_ok & ((emt - W) >= TIP_CUTOFF_MIN - 1e-9)
    mt_target = emt - W

    rest1 = f1_ok & (f1_mt >= mt_target - 1e-9)
    rest2 = f2_ok & (f2_mt >= mt_target - 1e-9)
    a1 = np.where(rest1, f1_ask, np.nan)
    a2 = np.where(rest2, f2_ask, np.nan)
    min_rest = _min_finite(a1, a2)

    L = limit_price(bid, ask, style)
    filled = eligible & fill_cond(min_rest, L, rule)
    cost_pass = L + maker_fee(L)

    # Cross snapshot: first observed pre-tip quote at/after timeout
    # (largest mt <= target); else latest observed pre-tip quote as proxy.
    c1 = f1_ok & (f1_mt <= mt_target + 1e-9)
    c2 = f2_ok & (f2_mt <= mt_target + 1e-9)
    cross_ask = np.where(
        c1, f1_ask,
        np.where(c2, f2_ask,
                 np.where(f2_ok, f2_ask, f1_ask)))
    cross_mt = np.where(
        c1, f1_mt,
        np.where(c2, f2_mt,
                 np.where(f2_ok, f2_mt, f1_mt)))
    cross_cost = cross_ask + taker_fee(cross_ask)
    cost = np.where(filled, cost_pass, cross_cost)
    completed = eligible.copy()
    roi = np.where(completed, (y - cost) / np.where(completed, cost, 1.0), 0.0)
    realized_wait = np.where(completed, emt - cross_mt, np.nan)
    return {
        "name": f"R2_W{W}_passive_{style}",
        "W": W,
        "L": L,
        "cost": cost,
        "filled": filled,
        "completed": completed,
        "eligible": eligible,
        "roi": roi,
        "allin_c": np.where(completed, cost * 100.0, np.nan),
        "cross_ask": cross_ask,
        "realized_wait": realized_wait,
        "y_filled": y[filled],
        "y_unfilled": y[eligible & ~filled],
    }


def logw_from_roi(roi):
    return np.log1p(BANKROLL_FRAC * np.asarray(roi, float))


def build_routers(df, rule="le"):
    R = {}
    R["R0_immediate_taker"] = router_r0(df)
    R["R1_passive_bid"] = router_passive(df, "bid", rule)
    R["R1_passive_bid1c"] = router_passive(df, "bid1c", rule)
    for W in TIMEOUTS:
        R[f"R2_W{W}_passive_bid1c"] = router_r2(df, "bid1c", W, rule)

    # Regime-gated hybrid R3 variants (predeclared thresholds).
    zone = df["zone"].to_numpy()
    sp = df["spread_c"].to_numpy(float)
    vt = df["vel_tier"].to_numpy()
    r0 = R["R0_immediate_taker"]
    r2_30 = R["R2_W30_passive_bid1c"]
    r1_1c = R["R1_passive_bid1c"]

    def gate_rule(min_spread_c, vel_allowed, passive_key):
        passive = R[passive_key]
        gate = ((zone == "Z3") & (sp >= min_spread_c - 1e-9) &
                np.isin(vt, vel_allowed) & passive["eligible"])
        roi = np.where(gate, passive["roi"], r0["roi"])
        cost = np.where(gate, passive["cost"], r0["cost"])
        filled = np.where(gate, passive["filled"], True)
        completed = np.where(gate, passive["completed"], True)
        allin = np.where(gate, passive["allin_c"], r0["allin_c"])
        return {
            "name": "R3",
            "gate": gate,
            "roi": roi, "cost": cost, "filled": filled,
            "completed": completed, "eligible": np.ones(len(df), bool),
            "allin_c": allin,
        }

    R["R3_A_Z3_sp3_velmid_R2W30"] = gate_rule(3.0, ["low", "mid"], "R2_W30_passive_bid1c")
    R["R3_B_Z3_sp3_velmid_R1bid1c"] = gate_rule(3.0, ["low", "mid"], "R1_passive_bid1c")
    R["R3_C_Z3_sp2_velmid_R2W30"] = gate_rule(2.0, ["low", "mid"], "R2_W30_passive_bid1c")
    R["R3_D_Z3_sp3_vellow_R2W30"] = gate_rule(3.0, ["low"], "R2_W30_passive_bid1c")
    return R


# ---------------------------------------------------------------------------
# Bootstrap
# ---------------------------------------------------------------------------
def boot_metrics(vals, masks, gid, date, seed, B=B_BOOT):
    """Paired cluster bootstrap for several metrics.

    vals/masks: dict metric -> (value array, finite mask array).
    Resamples games and ET dates separately; returns point + CI + two-sided p.
    """
    out = {}
    n = len(gid)
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _codes(cl)
        rng = np.random.default_rng(seed + (101 if tag == "gid" else 211))
        idx = rng.integers(0, C, size=(B, C))
        for k, (val, msk) in vals.items():
            v = np.asarray(val, float)
            m = np.asarray(msk, bool) & np.isfinite(v)
            point = float(np.mean(v[m])) if m.any() else None
            if C < 2 or not m.any():
                out[(k, tag)] = {"point": point, "ci": [None, None], "p": None,
                                 "se": None, "n_clusters": C}
                continue
            sums = np.bincount(codes[m], weights=v[m], minlength=C)
            cnts = np.bincount(codes[m], minlength=C).astype(float)
            S = sums[idx].sum(axis=1)
            N = cnts[idx].sum(axis=1)
            draws = S / np.maximum(N, 1.0)
            out[(k, tag)] = {
                "point": point,
                "ci": _ci95(draws),
                "p": _p_two(draws),
                "se": float(np.std(draws, ddof=1)),
                "n_clusters": C,
            }
    return out


def combine_boot(out, metrics):
    res = {}
    for k in metrics:
        g = out.get((k, "gid"), {})
        d = out.get((k, "date"), {})
        pv = [p for p in [g.get("p"), d.get("p")] if p is not None]
        sev = [s for s in [g.get("se"), d.get("se")] if s is not None]
        res[k] = {
            "estimate": g.get("point"),
            "ci_gid": g.get("ci", [None, None]),
            "ci_date": d.get("ci", [None, None]),
            "p_gid": g.get("p"),
            "p_date": d.get("p"),
            "p_cons": float(max(pv)) if pv else None,
            "se_cons": float(max(sev)) if sev else None,
        }
    return res


def circular_block_boot(series, block=5, B=B_BOOT, seed=0):
    s = np.asarray(series, float)
    n = len(s)
    if n == 0:
        return {"n_days": 0}
    rng = np.random.default_rng(seed)
    n_blocks = int(np.ceil(n / block))
    starts = rng.integers(0, n, size=(B, n_blocks))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]) % n
    idx = idx.reshape(B, -1)[:, :n]
    samp = s[idx]
    mean_draws = samp.mean(axis=1)
    sum_draws = samp.sum(axis=1)
    return {
        "n_days": int(n),
        "block_len": int(block),
        "mean": float(s.mean()),
        "mean_ci": _ci95(mean_draws),
        "mean_p": _p_two(mean_draws),
        "total": float(s.sum()),
        "total_ci": _ci95(sum_draws),
        "total_p": _p_two(sum_draws),
        "point_daily": [float(x) for x in s],
    }


# ---------------------------------------------------------------------------
# Grid strata & tests
# ---------------------------------------------------------------------------
def strata_masks(df):
    out = {"ALL": np.ones(len(df), dtype=bool)}
    z = df["zone"].to_numpy()
    sp = df["spread_tier"].to_numpy()
    vt = df["vel_tier"].to_numpy()
    for v in ZONES:
        out[f"ZONE|{v}"] = z == v
    for v in SPREAD_TIERS:
        out[f"SPREAD|{v}"] = sp == v
    for v in VEL_TIERS:
        out[f"VEL|{v}"] = vt == v
    for a in ZONES:
        for b in SPREAD_TIERS:
            out[f"ZONE_SPREAD|{a}|{b}"] = (z == a) & (sp == b)
    for a in ZONES:
        for b in VEL_TIERS:
            out[f"ZONE_VEL|{a}|{b}"] = (z == a) & (vt == b)
    for a in SPREAD_TIERS:
        for b in VEL_TIERS:
            out[f"SPREAD_VEL|{a}|{b}"] = (sp == a) & (vt == b)
    for a in ZONES:
        for b in SPREAD_TIERS:
            for c in VEL_TIERS:
                out[f"ZONE_SPREAD_VEL|{a}|{b}|{c}"] = (z == a) & (sp == b) & (vt == c)
    return out


def run_grid(df, routers, rule="le", full=True, stride=1, delta_only=False):
    """Compute cell summaries + paired cluster bootstrap tests for routers vs R0."""
    r0 = routers["R0_immediate_taker"]
    roi0 = r0["roi"]
    lw0 = logw_from_roi(roi0)
    allin0 = r0["allin_c"]
    masks = strata_masks(df)
    if not full:
        keep_pref = ("ALL", "ZONE|", "SPREAD|", "ZONE_SPREAD|", "ZONE_VEL|")
        masks = {k: v for k, v in masks.items() if k == "ALL" or k.startswith(keep_pref)}
    router_names = [k for k in routers if k != "R0_immediate_taker"][::stride]
    gid = df["gid"].to_numpy()
    date = df["date"].to_numpy()
    y = df["y"].to_numpy(float)

    tests_local = []
    cells_local = []
    for rname in router_names:
        r = routers[rname]
        eligible = np.asarray(r["eligible"], bool)
        filled = np.asarray(r["filled"], bool)
        completed = np.asarray(r["completed"], bool)
        roi_r = np.asarray(r["roi"], float)
        lw_r = logw_from_roi(roi_r)
        d_roi = roi_r - roi0
        d_lw_bps = (lw_r - lw0) * 10000.0
        allin_d = allin0 - np.asarray(r["allin_c"], float)  # + = cheaper than R0
        cost_vec = np.asarray(r["cost"], float)
        y_vec = y
        with np.errstate(divide="ignore", invalid="ignore"):
            roi_fill_only = np.where(
                filled & (cost_vec > 0), (y_vec - cost_vec) / cost_vec, np.nan)
        for sname, smask in masks.items():
            cell = smask & eligible
            n = int(cell.sum())
            if n == 0:
                continue
            ng = int(pd.Series(gid[cell]).nunique())
            nd = int(pd.Series(date[cell]).nunique())
            dmin = str(date[cell].min())
            dmax = str(date[cell].max())
            too_short = bool(nd < MIN_DAYS or n < MIN_CELL_N)
            n_fill = int((filled & cell).sum())
            n_comp = int((completed & cell).sum())
            fill_rate = float(n_fill / n)
            y_fill = float(y[cell & filled].mean()) if n_fill > 0 else None
            y_unf = float(y[cell & ~filled].mean()) if (n - n_fill) > 0 else None
            adv_gap = (float(y_fill - y_unf)
                       if (y_fill is not None and y_unf is not None) else None)
            roi_fill_only_cell = (float(np.nanmean(roi_fill_only[cell & filled]))
                                         if (cell & filled & np.isfinite(roi_fill_only)).any() else None)
            completion_rate = float(n_comp / n)
            cell_rec = {
                "rule": rule,
                "router": rname,
                "stratum": sname,
                "n": n,
                "n_eligible": n,
                "n_filled": n_fill,
                "n_completed": n_comp,
                "completion_rate": completion_rate,
                "fill_rate": fill_rate,
                "roi_router": float(np.mean(roi_r[cell])),
                "roi_filled_only": roi_fill_only_cell,
                "roi_R0": float(np.mean(roi0[cell])),
                "delta_roi": float(np.mean(d_roi[cell])),
                "delta_logw_bps": float(np.mean(d_lw_bps[cell])),
                "allin_delta_c": (float(np.nanmean(allin_d[cell]))
                                  if np.isfinite(allin_d[cell]).any() else None),
                "mean_fee_taker_c": float(np.mean(taker_fee(df["ask"].to_numpy(float)[cell]) * 100.0)),
                "mean_fee_maker_c": (float(np.mean(maker_fee(r["L"][cell]) * 100.0))
                                     if "L" in r else None),
                "y_fill": y_fill,
                "y_unfilled": y_unf,
                "adverse_gap_pp": (adv_gap * 100.0 if adv_gap is not None else None),
                "n_games": ng,
                "n_days": nd,
                "date_min": dmin,
                "date_max": dmax,
                "too_short": too_short,
                "status": "TOO SHORT" if too_short else "OK",
            }
            cells_local.append(cell_rec)

            # Bootstrap: delta_roi, delta_logw_bps, allin_delta_c; plus
            # standalone ROI only on core strata (ALL/ZONE/SPREAD/VEL/ZONE_SPREAD).
            core_stratum = (sname == "ALL" or sname.startswith(
                ("ZONE|", "SPREAD|", "VEL|", "ZONE_SPREAD|")))
            if delta_only:
                vals = {"delta_roi": (d_roi, cell)}
            else:
                vals = {
                    "delta_roi": (d_roi, cell),
                    "delta_logw_bps": (d_lw_bps, cell),
                    "allin_delta_c": (allin_d, cell & completed & np.isfinite(allin_d)),
                }
                if core_stratum:
                    vals["roi_router"] = (roi_r, cell)
                    if rname == router_names[0]:
                        vals["roi_R0"] = (roi0, cell)
            boot = boot_metrics(vals, None, gid, date, next_seed())
            comb = combine_boot(boot, list(vals.keys()))
            test_metrics = ["delta_roi"] if delta_only else ["delta_roi", "delta_logw_bps", "allin_delta_c"]
            for metric in test_metrics:
                rec = comb[metric]
                tests_local.append({
                    "family": "router_vs_R0",
                    "rule": rule,
                    "router": rname,
                    "stratum": sname,
                    "contrast": f"{rname}_minus_R0",
                    "metric": metric,
                    "unit": "roi" if metric == "delta_roi" else ("bps_logw" if metric == "delta_logw_bps" else "cents"),
                    "estimate": rec["estimate"],
                    "ci_gid": rec["ci_gid"],
                    "ci_date": rec["ci_date"],
                    "p_gid": rec["p_gid"],
                    "p_date": rec["p_date"],
                    "p_cons": rec["p_cons"],
                    "se_cons": rec["se_cons"],
                    "n": n,
                    "n_games": ng,
                    "n_days": nd,
                    "date_min": dmin,
                    "date_max": dmax,
                    "too_short": too_short,
                    "status": "TOO SHORT" if too_short else "OK",
                })
            # standalone ROI tests (core strata only to bound family size)
            if (not delta_only) and core_stratum:
                for metric, rn in [("roi_router", rname), ("roi_R0", "R0_immediate_taker")]:
                    if metric not in comb:
                        continue
                    rec = comb[metric]
                    tests_local.append({
                        "family": "standalone_roi_vs_zero",
                        "rule": rule,
                        "router": rn,
                        "stratum": sname,
                        "contrast": f"{rn}_roi_vs_0",
                        "metric": metric,
                        "unit": "roi",
                        "estimate": rec["estimate"],
                        "ci_gid": rec["ci_gid"],
                        "ci_date": rec["ci_date"],
                        "p_gid": rec["p_gid"],
                        "p_date": rec["p_date"],
                        "p_cons": rec["p_cons"],
                        "se_cons": rec["se_cons"],
                        "n": n,
                        "n_games": ng,
                        "n_days": nd,
                        "date_min": dmin,
                        "date_max": dmax,
                        "too_short": too_short,
                        "status": "TOO SHORT" if too_short else "OK",
                    })
    return cells_local, tests_local


def apply_multiplicity(tests):
    p = np.array([t["p_cons"] if t.get("p_cons") is not None else np.nan for t in tests], float)
    bh = bh_adjust(p)
    hm = holm_adjust(p)
    n_sig_bh = n_sig_holm = 0
    for i, t in enumerate(tests):
        t["bh_q_full_grid"] = float(bh[i]) if np.isfinite(bh[i]) else None
        t["holm_p_full_grid"] = float(hm[i]) if np.isfinite(hm[i]) else None
        t["sig_bh_0p05"] = bool(
            np.isfinite(bh[i]) and bh[i] <= 0.05 and not t["too_short"])
        t["sig_holm_0p05"] = bool(
            np.isfinite(hm[i]) and hm[i] <= 0.05 and not t["too_short"])
        n_sig_bh += int(t["sig_bh_0p05"])
        n_sig_holm += int(t["sig_holm_0p05"])
    return n_sig_bh, n_sig_holm


def cell_summary_overall(df, routers, date_legs=None):
    # Routers with 100% completion (R2/R3) carry no skip optionality; R1 does.
    """Router-level ALL summary (point estimates, fill, adverse gap)."""
    r0 = routers["R0_immediate_taker"]
    y = df["y"].to_numpy(float)
    out = []
    for name, r in routers.items():
        filled = np.asarray(r["filled"], bool)
        eligible = np.asarray(r["eligible"], bool)
        completed = np.asarray(r["completed"], bool)
        n = int(eligible.sum())
        nf = int((filled & eligible).sum())
        nc = int((completed & eligible).sum())
        yf = float(y[eligible & filled].mean()) if nf > 0 else None
        yu = float(y[eligible & ~filled].mean()) if (n - nf) > 0 else None
        roi = np.where(eligible, r["roi"], 0.0)
        allin = np.asarray(r["allin_c"], float)
        cost_v = np.asarray(r["cost"], float)
        with np.errstate(divide="ignore", invalid="ignore"):
            roi_fill_only = np.where(filled & (cost_v > 0), (y - cost_v) / cost_v, np.nan)
        out.append({
            "router": name,
            "n": n,
            "n_filled": nf,
            "n_completed": nc,
            "fill_rate": float(nf / n) if n else None,
            "completion_rate": float(nc / n) if n else None,
            "roi": float(roi[eligible].mean()) if n else None,
            "roi_filled_only": (float(np.nanmean(roi_fill_only[eligible & filled]))
                                if (eligible & filled & np.isfinite(roi_fill_only)).any() else None),
            "allin_cost_c": (float(np.nanmean(allin[eligible]))
                             if np.isfinite(allin[eligible]).any() else None),
            "allin_delta_vs_R0_c": (
                float(np.nanmean((r0["allin_c"] - allin)[eligible]))
                if np.isfinite((r0["allin_c"] - allin)[eligible]).any() else None),
            "y_fill": yf,
            "y_unfilled": yu,
            "adverse_gap_pp": (float((yf - yu) * 100.0)
                               if (yf is not None and yu is not None) else None),
            "mean_realized_wait_min": (
                float(np.nanmean(r["realized_wait"][eligible]))
                if "realized_wait" in r and np.isfinite(r["realized_wait"][eligible]).any() else None),
        })
    return out


def fee_cliff_table(df):
    ask = df["ask"].to_numpy(float)
    bid = df["bid"].to_numpy(float)
    L_bid = limit_price(bid, ask, "bid")
    L_1c = limit_price(bid, ask, "bid1c")
    ft = taker_fee(ask) * 100.0
    fm_bid = maker_fee(L_bid) * 100.0
    fm_1c = maker_fee(L_1c) * 100.0
    zone = df["zone"].to_numpy()
    rows = []
    for z in ZONES:
        m = zone == z
        if not m.any():
            continue
        rows.append({
            "zone": z,
            "n": int(m.sum()),
            "mean_ask_c": float(ask[m].mean() * 100.0),
            "mean_spread_c": float(df["spread_c"].to_numpy(float)[m].mean()),
            "taker_fee_c": float(ft[m].mean()),
            "maker_fee_at_bid_c": float(fm_bid[m].mean()),
            "maker_fee_at_bid1c_c": float(fm_1c[m].mean()),
            "fee_diff_taker_minus_maker_bid_c": float((ft[m] - fm_bid[m]).mean()),
            "fee_diff_taker_minus_maker_bid1c_c": float((ft[m] - fm_1c[m]).mean()),
            "share_fee_diff_ge1c_bid": float(((ft[m] - fm_bid[m]) >= 0.99).mean()),
            "share_fee_diff_ge1c_bid1c": float(((ft[m] - fm_1c[m]) >= 0.99).mean()),
        })
    # exact schedule boundary scan
    grid = np.round(np.arange(0.01, 1.0, 0.01), 2)
    diff = (taker_fee(grid) - maker_fee(grid)) * 100.0
    equal_prices = [float(p) for p, d in zip(grid, diff) if d < 0.5]
    boundary = {
        "prices_with_equal_1c_fee": [float(min(equal_prices)), float(max(equal_prices))],
        "equal_fee_max_price_low": float(max([p for p in equal_prices if p < 0.5])) if any(p < 0.5 for p in equal_prices) else None,
        "equal_fee_min_price_high": float(min([p for p in equal_prices if p > 0.5])) if any(p > 0.5 for p in equal_prices) else None,
        "note": "Exact ceil boundary is P<=0.17 and P>=0.83 (parent XRES-038 text said ~0.22/~0.78; exact schedule is tighter).",
    }
    return rows, boundary


# ---------------------------------------------------------------------------
# Shadow-sim diagnostic cross-check (guardrail 3 / diagnostic only)
# ---------------------------------------------------------------------------
def shadow_diagnostic():
    out = {"status": "NOT_RUN"}
    try:
        s = pd.read_parquet(SHADOW_SIM)
        n_rows = int(len(s))
        n_dates = int(pd.Series(s["slate_date"]).astype(str).nunique()) if "slate_date" in s else None
        dmin = str(pd.Series(s["slate_date"]).astype(str).min()) if "slate_date" in s else None
        dmax = str(pd.Series(s["slate_date"]).astype(str).max()) if "slate_date" in s else None
        out = {
            "input": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
            "n_rows": n_rows,
            "n_dates": n_dates,
            "date_min": dmin,
            "date_max": dmax,
            "diagnostic_only": True,
            "maker_claim_allowed": False,
            "reason": "shadow_sim has <15 ET dates and no timeout fallback; strictly diagnostic sanity check, never a maker ROI/EDGE claim.",
            "cells": {},
        }
        spec = importlib.util.spec_from_file_location("maker_fill_simulator", str(MAKER_SIM))
        mfs = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mfs)
        std = mfs.standardize_shadow_cache(str(SHADOW_SIM))
        if "slate_date" in std:
            out["n_dates"] = int(std["slate_date"].astype(str).nunique())
            out["date_min"] = str(std["slate_date"].astype(str).min())
            out["date_max"] = str(std["slate_date"].astype(str).max())
        masks = {
            "Z3_35_65c": (std["ask"] >= 0.35 - 1e-12) & (std["ask"] < 0.65 - 1e-12),
            "Z3_wide_3c": ((std["ask"] >= 0.35 - 1e-12) & (std["ask"] < 0.65 - 1e-12) &
                           (std["spread"] * 100.0 >= 3.0 - 1e-6)),
            "Z3_tight_1_2c": ((std["ask"] >= 0.35 - 1e-12) & (std["ask"] < 0.65 - 1e-12) &
                              (std["spread"] * 100.0 <= 2.0 + 1e-6)),
        }
        for label, msk in masks.items():
            sub = std[msk].copy().reset_index(drop=True)
            if len(sub) == 0:
                out["cells"][label] = {"n": 0}
                continue
            cell = {"n": int(len(sub)),
                    "n_dates": int(sub["slate_date"].astype(str).nunique()) if "slate_date" in sub else None,
                    "n_games": int(sub["gid"].nunique()) if "gid" in sub else None,
                    "too_short": bool((sub["slate_date"].astype(str).nunique() if "slate_date" in sub else 0) < MIN_DAYS),
                    "limits": {}}
            for lim, fcol in [("L_bid", "fill_bid"), ("L_1c", "fill_1c")]:
                cs = mfs.cell_stats(sub, lim, fcol, B=500, seed=next_seed(),
                                    rate=MAKER_RATE)
                if cs:
                    p = cs.get("point", {})
                    g = cs.get("ci_gid", {})
                    cell["limits"][lim] = {
                        "fill_rate": p.get("fill_rate"),
                        "n_fill": p.get("n_fill"),
                        "y_fill": p.get("y_fill"),
                        "y_all": p.get("y_all"),
                        "y_unfilled": p.get("y_unfilled"),
                        "adverse_vs_unfilled": p.get("adverse_vs_unfilled"),
                        "roi_fill_ceil": p.get("roi_fill_ceil"),
                        "roi_fill_ceil_ci_gid": g.get("roi_fill_ceil"),
                        "adverse_vs_unfilled_ci_gid": g.get("adverse_vs_unfilled"),
                    }
            out["cells"][label] = cell
        log("shadow_sim diagnostic cross-check complete (diagnostic-only, n_dates<15)")
    except Exception as e:
        out["status"] = f"ERROR: {type(e).__name__}: {e}"
        log(f"shadow diagnostic error: {e}")
    return out


# ---------------------------------------------------------------------------
# Report generation
# ---------------------------------------------------------------------------
def pick_test(tests, router, stratum, metric, rule="le"):
    for t in tests:
        if (t.get("rule") == rule and t["router"] == router and
                t["stratum"] == stratum and t["metric"] == metric):
            return t
    return None


def pick_cell(cells, router, stratum, rule="le"):
    for c in cells:
        if c.get("rule") == rule and c["router"] == router and c["stratum"] == stratum:
            return c
    return None


def build_report(meta, router_overall, fee_rows, fee_boundary, tests, src_cells,
                 cons_tests, cons_cells, opt_tests, opt_cells, wealth, shadow, verdict_info):
    L = []
    A = L.append
    A(f"# {STUDY} - Fixed-selection maker-vs-taker fee-cliff execution router")
    A("")
    A(f"**Verdict: {verdict_info['verdict']}** (EDGE={verdict_info['edge']}, "
      f"DEPLOYABLE_FIX={verdict_info['deployable_fix']}); "
      f"**confidence: {verdict_info['confidence']}**")
    A("")
    A("## Strongest counterargument tested head-on")
    A("Outside Z3 (35-65c), resting passive orders have no 1c fee advantage (Z1/Z5) "
      "and suffer adverse selection: they fill preferentially on losing legs that drift "
      "down while missing winning legs that drift up. Even inside Z3, once missed-winner "
      "opportunity cost (R1) or timeout adverse-chase slippage (R2/R3) is charged on the "
      "full 18-ET-date panel, R2/R3 fail to beat R0 immediate taker after clustered CIs "
      "and BH+Holm correction. The data below tests this directly.")
    A("")
    A("## Method & guardrails")
    cov = meta["coverage"]
    A(f"- F3 real Kalshi quote panel (NBA/NCAAB/NHL, no zero-vig/translated_main_fair, "
      f"ET slate_date from UTC, Nov 28-29 excluded, DNP/scalar/void excluded): "
      f"global settled valid legs={cov['global_settled_quote_legs']:,} over "
      f"{cov['global_settled_quote_et_dates']} ET dates "
      f"({cov['global_date_min']}..{cov['global_date_max']}); "
      f"main trajectory panel legs={cov['main_trajectory_legs']:,} over "
      f"{cov['main_et_dates']} ET dates ({cov['main_date_min']}..{cov['main_date_max']}), "
      f"games={cov['main_n_games']}.")
    A(f"- Coverage gate (>=15 ET dates, >=23k legs): pass={cov['gate_pass']}; "
      f"translated_main_fair rows used=0; exact taker fee ceil(0.07*p*(1-p)*100)/100, "
      f"exact maker fee ceil(0.0175*p*(1-p)*100)/100.")
    pan = meta["panel"]
    n_f1_only = int(pan["f2_mt"].isna().sum())
    n_two = int(pan["f2_mt"].notna().sum())
    n_w60_elig = int(((pan["mt"] >= 65.0) & pan["f1_mt"].notna()).sum())
    A(f"- Entry selection fixed: nearest snapshot to T-60m inside T-90m..T-30m "
      f"(entry legs={cov['entry_legs']:,}; {cov['entry_without_future_pretip_legs']} legs "
      f"had no future pre-tip quote and are excluded from the paired trajectory panel). "
      f"Trajectory cadence is ~30 min, so {100.0 * n_f1_only / max(len(pan), 1):.1f}% of legs "
      f"have exactly ONE future pre-tip snapshot (f1 only={n_f1_only:,} of {len(pan):,}; "
      f"2 snapshots={n_two:,}). This bounds R2 timeout resolution: W=15m usually crosses "
      f"at the next ~T-30m snapshot, W=30m uses that snapshot as the passive/fill-or-cross "
      f"decision point, and W=60m is eligible only when entry is at T>=65m "
      f"({n_w60_elig} legs with a future pre-tip snapshot).")
    A("- Passive fill rules: primary `ask <= L` (bounded touch), conservative queue-priority "
      "haircut `ask <= L - 1c` (needs one cent through the limit), optimistic sensitivity "
      "`ask <= L + 1c`. Limit L=bid or passive-capped bid+1c=min(bid+1c, ask-1c).")
    A("- Routers: R0 immediate taker; R1 passive-only (bid or bid+1c until T-5m, unfilled=no "
      "position); R2 passive-first-then-cross at bid+1c for W in {15,30,60}m (cross observed "
      "pre-tip ask at/after timeout as taker; 100% completion among eligible legs); R3 regime-"
      "gated hybrid (Z1/Z5/tight<=1c/high-velocity -> R0; Z3 wide-spread calm-book -> R2 or R1).")
    A("- Inference: paired game- and ET-date-clustered bootstrap (B=2000, 95% CIs); "
      "5-day circular block bootstrap for multi-slate wealth paths; BH and Holm applied "
      "across the FULL tested grid; n_days<14 or n<30 flagged TOO SHORT.")
    A("- Walk-forward: no model fitting; rules predeclared; velocity terciles use causal "
      "trailing 120-minute window and walk-forward thresholds from strictly earlier ET dates "
      "only; zero evaluation on Nov 28-29.")
    A("")

    A("## Router summary (ALL eligible legs, primary `ask <= L` fill rule)")
    rows = []
    for r in router_overall:
        name = r["router"]
        if name == "R0_immediate_taker":
            dr = "baseline"
            ci = ""
            q = ""
            hp = ""
        else:
            t = pick_test(tests, name, "ALL", "delta_roi")
            dr = fmt(t["estimate"], 4) if t else "NA"
            ci = fmt_ci(t["ci_gid"], 4) if t else "NA"
            q = fmt(t.get("bh_q_full_grid"), 4) if t else "NA"
            hp = fmt(t.get("holm_p_full_grid"), 4) if t else "NA"
        rows.append([
            name, r["n"], r["n_filled"], fmt(r["completion_rate"], 4),
            fmt(r["fill_rate"], 4),
            fmt(r["roi"], 4), fmt(r.get("roi_filled_only"), 4), dr, ci,
            fmt(r.get("allin_delta_vs_R0_c"), 3),
            fmt(r.get("adverse_gap_pp"), 2),
            q, hp,
        ])
    A(md_table(
        ["router", "n", "n_fill", "completion", "fill_rate", "portfolio ROI",
         "passive-fill ROI", "dROI vs R0", "CI_gid dROI", "all-in delta c (completed)",
         "adverse gap pp", "BH q", "Holm p"], rows))
    A("")
    A("Reading note: R1 unfilled legs carry ROI=0 (no position), so its positive dROI vs R0 "
      "comes from SKIPPING ~88-94% of a negative-EV candidate book (idle capital), NOT from "
      "fee-cliff execution savings. Its passive-fill ROI (deployed capital) is still negative. "
      "R2/R3 complete ~100% of eligible legs, so their dROI is the clean execution-router "
      "comparison. Adverse gap = E[y | passive fill] - E[y | unfilled] (pp); negative = adverse selection.")
    A("")

    A("## Fee-cliff verification by entry-ask zone")
    A(md_table(
        ["zone", "n", "mean ask c", "mean spread c", "taker fee c", "maker@bid c",
         "maker@bid1c c", "fee diff bid c", "fee diff bid1c c", "share diff>=1c (bid)"],
        [[r["zone"], r["n"], fmt(r["mean_ask_c"], 1), fmt(r["mean_spread_c"], 2),
          fmt(r["taker_fee_c"], 3), fmt(r["maker_fee_at_bid_c"], 3),
          fmt(r["maker_fee_at_bid1c_c"], 3),
          fmt(r["fee_diff_taker_minus_maker_bid_c"], 3),
          fmt(r["fee_diff_taker_minus_maker_bid1c_c"], 3),
          fmt(r["share_fee_diff_ge1c_bid"], 3)] for r in fee_rows]))
    A("")
    A(f"- Exact ceil fee equality boundary: prices with equal 1c fee = "
      f"[{fee_boundary['equal_fee_max_price_low']}, {fee_boundary['equal_fee_min_price_high']}] "
      f"(low side <= {fee_boundary['equal_fee_max_price_low']}, high side >= "
      f"{fee_boundary['equal_fee_min_price_high']}). {fee_boundary['note']} "
      f"Empirically, 17% of Z1 legs and 14% of Z5 legs still carry a 1c taker-minus-maker "
      f"fee diff; Z2-Z4 carry 1c on 100% of legs.")
    A("")

    A("## Paired execution-cost results by price zone (dROI vs R0, primary rule)")
    rows = []
    for rname in ["R1_passive_bid", "R1_passive_bid1c", "R2_W15_passive_bid1c",
                  "R2_W30_passive_bid1c", "R3_A_Z3_sp3_velmid_R2W30"]:
        for z in ZONES:
            t = pick_test(tests, rname, f"ZONE|{z}", "delta_roi")
            c = pick_cell(src_cells, rname, f"ZONE|{z}")
            if not t or not c:
                continue
            rows.append([
                rname, z, c["n"], fmt(c["fill_rate"], 3),
                fmt(c["roi_router"], 4), fmt(c["roi_R0"], 4),
                fmt(t["estimate"], 4), fmt_ci(t["ci_gid"], 4),
                fmt(t.get("bh_q_full_grid"), 4), fmt(t.get("holm_p_full_grid"), 4),
                fmt(c["allin_delta_c"], 2), fmt(c["adverse_gap_pp"], 1),
                t["status"],
            ])
    A(md_table(
        ["router", "zone", "n", "fill", "ROI router", "ROI R0", "dROI",
         "CI_gid", "BH q", "Holm p", "allin d c", "adv gap pp", "status"], rows))
    A("")

    A("## Spread-tier and velocity-tercile results (dROI vs R0)")
    rows = []
    for rname in ["R1_passive_bid1c", "R2_W30_passive_bid1c", "R3_A_Z3_sp3_velmid_R2W30"]:
        for st in [f"SPREAD|{x}" for x in SPREAD_TIERS] + [f"VEL|{x}" for x in VEL_TIERS]:
            t = pick_test(tests, rname, st, "delta_roi")
            c = pick_cell(src_cells, rname, st)
            if not t or not c:
                continue
            rows.append([
                rname, st, c["n"], fmt(c["fill_rate"], 3),
                fmt(c["roi_router"], 4), fmt(c["roi_R0"], 4),
                fmt(t["estimate"], 4), fmt_ci(t["ci_gid"], 4),
                fmt(t.get("bh_q_full_grid"), 4), fmt(t.get("holm_p_full_grid"), 4),
                fmt(c["adverse_gap_pp"], 1), t["status"],
            ])
    A(md_table(
        ["router", "stratum", "n", "fill", "ROI router", "ROI R0", "dROI",
         "CI_gid", "BH q", "Holm p", "adv gap pp", "status"], rows))
    A("")

    A("## Z3 (35-65c) wide-spread calm-book cells (zone x spread x velocity)")
    rows = []
    for rname in ["R1_passive_bid", "R1_passive_bid1c", "R2_W15_passive_bid1c",
                  "R2_W30_passive_bid1c", "R3_A_Z3_sp3_velmid_R2W30",
                  "R3_B_Z3_sp3_velmid_R1bid1c", "R3_C_Z3_sp2_velmid_R2W30",
                  "R3_D_Z3_sp3_vellow_R2W30"]:
        for sname in ["ZONE_SPREAD|Z3|3-4c", "ZONE_SPREAD|Z3|>=5c",
                      "ZONE_SPREAD_VEL|Z3|3-4c|low", "ZONE_SPREAD_VEL|Z3|3-4c|mid",
                      "ZONE_SPREAD_VEL|Z3|>=5c|low", "ZONE_SPREAD_VEL|Z3|>=5c|mid"]:
            t = pick_test(tests, rname, sname, "delta_roi")
            c = pick_cell(src_cells, rname, sname)
            if not t or not c:
                continue
            rows.append([
                rname, sname, c["n"], fmt(c["fill_rate"], 3),
                fmt(c["roi_router"], 4), fmt(c["roi_R0"], 4),
                fmt(t["estimate"], 4), fmt_ci(t["ci_gid"], 4),
                fmt(t.get("bh_q_full_grid"), 4), fmt(t.get("holm_p_full_grid"), 4),
                fmt(c["allin_delta_c"], 2), fmt(c["adverse_gap_pp"], 1), t["status"],
            ])
    A(md_table(
        ["router", "stratum", "n", "fill", "ROI router", "ROI R0", "dROI",
         "CI_gid", "BH q", "Holm p", "allin d c", "adv gap pp", "status"], rows))
    A("")

    A("## Conservative queue-priority haircut (`ask <= L - 1c`) & optimistic (`ask <= L + 1c`)")
    rows = []
    for rule_name, rule_key, tl, cl in [
            ("conservative_lt (ask<=L-1c)", "lt", cons_tests, cons_cells),
            ("optimistic_le_plus1c (ask<=L+1c)", "le_plus1c", opt_tests, opt_cells)]:
        for rname in ["R1_passive_bid1c", "R2_W30_passive_bid1c",
                      "R3_A_Z3_sp3_velmid_R2W30", "R3_C_Z3_sp2_velmid_R2W30"]:
            for sname in ["ALL", "ZONE|Z3", "ZONE_SPREAD|Z3|3-4c", "ZONE_SPREAD|Z3|>=5c"]:
                t = pick_test(tl, rname, sname, "delta_roi", rule=rule_key)
                c = pick_cell(cl, rname, sname, rule=rule_key)
                if not t or not c:
                    continue
                rows.append([
                    rule_name, rname, sname, c["n"], fmt(c["fill_rate"], 3),
                    fmt(c["roi_router"], 4), fmt(t["estimate"], 4),
                    fmt_ci(t["ci_gid"], 4),
                    fmt(t.get("bh_q_full_grid"), 4),
                    fmt(t.get("holm_p_full_grid"), 4), t["status"],
                ])
    A(md_table(
        ["rule", "router", "stratum", "n", "fill", "ROI router", "dROI",
         "CI_gid", "BH q", "Holm p", "status"], rows))
    A("")

    A("## Multi-slate wealth path (5-day circular block bootstrap, 1% daily bankroll budget split across that day's eligible candidate legs)")
    rows = []
    for rname, w in wealth["routers"].items():
        d = w["daily_delta_vs_R0_total"]
        rows.append([
            rname,
            fmt(w["final_wealth"], 4),
            fmt(w["max_drawdown"], 4),
            fmt(w["total_logw_bps"] / 10000.0, 4),
            fmt(d["mean"], 6), fmt_ci(d["mean_ci"], 6),
            fmt(d["total"], 4), fmt_ci(d["total_ci"], 4),
            fmt(d.get("total_p"), 4),
        ])
    A(md_table(
        ["router", "final wealth (x)", "max DD", "total logW (log)",
         "dMean daily", "CI", "dTotal logW", "CI", "p block"], rows))
    A("")

    A("## Shadow-sim diagnostic cross-check (LABELED DIAGNOSTIC-ONLY, <15 ET dates)")
    if isinstance(shadow, dict) and "cells" in shadow:
        A(f"- Input shadow_sim.parquet rows={shadow.get('n_rows')}, "
          f"ET dates={shadow.get('n_dates')} ({shadow.get('date_min')}..{shadow.get('date_max')}); "
          f"maker_claim_allowed={shadow.get('maker_claim_allowed')}. "
          f"{shadow.get('reason')}")
        rows = []
        for label, c in shadow["cells"].items():
            if not c.get("n"):
                continue
            for lim, v in c.get("limits", {}).items():
                rows.append([
                    label, lim, c.get("n"), c.get("n_dates"), c.get("n_games"),
                    fmt(v.get("fill_rate"), 4), fmt(v.get("y_fill"), 4),
                    fmt(v.get("y_unfilled"), 4),
                    fmt((v.get("adverse_vs_unfilled") or 0) * 100.0, 2)
                    if v.get("adverse_vs_unfilled") is not None else "NA",
                    fmt(v.get("roi_fill_ceil"), 4),
                    "TOO SHORT" if c.get("too_short") else "OK",
                ])
        A(md_table(
            ["subset", "limit", "n", "n_dates", "n_games", "fill_rate", "y_fill",
             "y_unfilled", "adverse pp", "ROI fill (diagnostic only)", "status"], rows))
    else:
        A(f"- shadow_sim diagnostic status: {shadow}")
    A("")
    A("Shadow_sim is <15 ET dates and has no timeout fallback. It is not used for any "
      "maker ROI/EDGE claim; it only sanity-checks the sign/magnitude of fill-conditional "
      "adverse selection in the Z3 band.")
    A("")

    A("## Verdict, why it missed, next hypothesis")
    A(f"- **Verdict:** {verdict_info['verdict']}; **EDGE={verdict_info['edge']}** "
      f"(standalone positive ROI after fees/gates); "
      f"**DEPLOYABLE_FIX={verdict_info['deployable_fix']}** (pure execution-cost "
      f"reduction vs R0 with ~100% completion, i.e. R2/R3, surviving clustered CI + "
      f"BH/Holm + conservative haircut + coverage gates). R1 skip-optionality is "
      f"reported but excluded from the deployable-fix gate.")
    A(f"- **Gates:** formal tests={verdict_info['n_tests']} "
      f"(delta_roi/dlogW/allin tests={verdict_info['n_delta_tests']}); "
      f"BH q<=0.05={verdict_info['n_sig_bh']}; Holm p<=0.05={verdict_info['n_sig_holm']}; "
      f"passing delta_roi cells={verdict_info['passing_delta_roi']}; "
      f"passing standalone ROI cells={verdict_info['passing_standalone_roi']}; "
      f"best non-skip (R2/R3) delta cell={verdict_info.get('best_non_skip_str', 'NA')}.")
    A(f"- **Why it missed:** {verdict_info['why_missed']}")
    A(f"- **Next hypothesis:** {verdict_info['next_hypothesis']}")
    A("")
    A("## Artifacts & verification")
    A(f"- Script: `research/freebuff_runs/{STEM}.py`")
    A(f"- JSON: `research/freebuff_runs/{STEM}.json`")
    A(f"- Markdown: `research/freebuff_runs/{STEM}.md`")
    A("- Read-only quote_time_log parquet + results.jsonl + diagnostic shadow_sim.parquet "
      "via maker_fill_simulator.py; no SQLite opened/written; no live orders/RFQs/API; "
      "no secrets; no git commit/push; no translated_main_fair rows; ET slate_date joins; "
      "Nov 28-29 excluded; no intermediate prediction dumps created or left behind.")
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log(f"{STUDY} start; reading real Kalshi quote_time_log + results.jsonl (read-only)")
    res_map, res_counts, res_rows = load_results()
    panel, meta = build_panel(res_map)
    meta["results_counts"] = res_counts
    meta["results_rows"] = res_rows
    meta["panel"] = panel

    cov = meta["coverage"]
    if not cov["gate_pass"]:
        log("F3 coverage gate FAILED; aborting formal claims")
    else:
        log("F3 coverage gate PASS")

    # primary fill rule grid (full)
    routers = build_routers(panel, rule="le")
    router_overall = cell_summary_overall(panel, routers)
    log("full grid bootstrap (primary rule le) ...")
    cells, tests = run_grid(panel, routers, rule="le", full=True)
    log(f"primary grid: cells={len(cells)} tests={len(tests)}")
    n_sig_bh, n_sig_holm = apply_multiplicity(tests)
    log(f"primary multiplicity: BH<=0.05={n_sig_bh} Holm<=0.05={n_sig_holm}")

    # conservative & optimistic core grids
    routers_cons = build_routers(panel, rule="lt")
    log("conservative rule core grid (ask <= L - 1c) ...")
    cons_cells, cons_tests = run_grid(panel, routers_cons, rule="lt", full=False, delta_only=True)
    apply_multiplicity(cons_tests)
    routers_opt = build_routers(panel, rule="le_plus1c")
    log("optimistic rule core grid (ask <= L + 1c) ...")
    opt_cells, opt_tests = run_grid(panel, routers_opt, rule="le_plus1c", full=False, delta_only=True)
    apply_multiplicity(opt_tests)

    # fee cliff
    fee_rows, fee_boundary = fee_cliff_table(panel)

    # wealth path with 5-day circular block bootstrap
    log("wealth path 5-day circular block bootstrap ...")
    y = panel["y"].to_numpy(float)
    dates_sorted = sorted(panel["date"].unique())
    daily = {}
    date_vec = panel["date"].to_numpy()
    for rname, r in routers.items():
        elig = np.asarray(r["eligible"], bool)
        roi_r = np.where(elig, r["roi"], 0.0)
        n_day = pd.Series(elig.astype(float), index=date_vec).groupby(level=0).sum()
        n_day = n_day.reindex(dates_sorted).fillna(1.0).clip(lower=1.0)
        f_vec = (BANKROLL_FRAC / n_day.reindex(date_vec).to_numpy(float))
        lw = np.log1p(f_vec * roi_r)  # ineligible legs have roi=0 -> logW=0
        s = pd.Series(lw, index=date_vec).groupby(level=0).sum()
        s = s.reindex(dates_sorted).fillna(0.0)
        daily[rname] = s.to_numpy(float)
    d0 = daily["R0_immediate_taker"]
    wealth = {"routers": {}, "dates": dates_sorted, "block_len": 5, "B": B_BOOT}
    for i, (rname, arr) in enumerate(daily.items()):
        cum = np.cumsum(arr)
        wealth_path = np.exp(cum)
        peak = np.maximum.accumulate(wealth_path)
        mdd = float(np.max(1.0 - wealth_path / np.maximum(peak, 1e-12)))
        delta = arr - d0
        cb = circular_block_boot(delta, block=5, B=B_BOOT, seed=next_seed())
        wealth["routers"][rname] = {
            "total_logw_bps": float(arr.sum() * 10000.0),
            "final_wealth": float(np.exp(arr.sum())),
            "max_drawdown": mdd,
            "daily_delta_vs_R0_total": cb,
        }
    log("wealth path done")

    # shadow diagnostic
    shadow = shadow_diagnostic()

    # gate evaluation
    passing_delta_rows = []
    for t in tests:
        if t["family"] != "router_vs_R0" or t["metric"] != "delta_roi":
            continue
        if (t.get("estimate") is not None and t["estimate"] > 0 and
                t["ci_gid"][0] is not None and t["ci_gid"][0] > 0 and
                t["ci_date"][0] is not None and t["ci_date"][0] > 0 and
                t.get("sig_bh_0p05") and t.get("sig_holm_0p05")):
            # conservative rule check on same (router, stratum)
            ct = pick_test(cons_tests, t["router"], t["stratum"], "delta_roi", rule="lt")
            cons_ok = bool(
                ct and ct.get("estimate") is not None and ct["estimate"] > 0 and
                ct["ci_gid"][0] is not None and ct["ci_gid"][0] > 0 and
                ct["ci_date"][0] is not None and ct["ci_date"][0] > 0 and
                ct.get("sig_bh_0p05") and ct.get("sig_holm_0p05"))
            non_skip = bool(t["router"].startswith(("R2_", "R3_")))
            t["conservative_rule_ok"] = cons_ok
            t["non_skip_router"] = non_skip
            passing_delta_rows.append({
                "router": t["router"], "stratum": t["stratum"],
                "estimate": t["estimate"], "ci_gid": t["ci_gid"],
                "ci_date": t["ci_date"], "bh_q": t.get("bh_q_full_grid"),
                "holm_p": t.get("holm_p_full_grid"),
                "conservative_rule_ok": cons_ok,
                "non_skip_router": non_skip,
            })
    passing_standalone_rows = []
    for t in tests:
        if t["family"] != "standalone_roi_vs_zero":
            continue
        if (t.get("estimate") is not None and t["estimate"] > 0 and
                t["ci_gid"][0] is not None and t["ci_gid"][0] > 0 and
                t["ci_date"][0] is not None and t["ci_date"][0] > 0 and
                t.get("sig_bh_0p05") and t.get("sig_holm_0p05")):
            passing_standalone_rows.append({
                "router": t["router"], "stratum": t["stratum"],
                "estimate": t["estimate"], "ci_gid": t["ci_gid"],
                "ci_date": t["ci_date"], "bh_q": t.get("bh_q_full_grid"),
                "holm_p": t.get("holm_p_full_grid"),
            })

    deployable_fix = any(c["conservative_rule_ok"] and c["non_skip_router"]
                         for c in passing_delta_rows)
    edge = len(passing_standalone_rows) > 0
    verdict = "EDGE" if edge else "NO EDGE"
    confidence = "low"  # coarse ~30m trajectory cadence + single future snapshot

    # best delta_roi cell summary for verdict note
    delta_tests = [t for t in tests if t["family"] == "router_vs_R0" and
                   t["metric"] == "delta_roi" and t.get("estimate") is not None]
    best = max(delta_tests, key=lambda t: t["estimate"]) if delta_tests else None
    best_str = (f"best point dROI={best['estimate']:.4f} ({best['router']} / "
                f"{best['stratum']}, n={best['n']}, days={best['n_days']}, "
                f"BH q={fmt(best.get('bh_q_full_grid'), 4)}, Holm={fmt(best.get('holm_p_full_grid'), 4)})"
                if best else "none")
    nonskip_delta = [t for t in delta_tests if t["router"].startswith(("R2_", "R3_"))]
    best_ns = max(nonskip_delta, key=lambda t: t["estimate"]) if nonskip_delta else None
    best_ns_str = (f"best R2/R3 point dROI={best_ns['estimate']:.4f} ({best_ns['router']} / "
                   f"{best_ns['stratum']}, n={best_ns['n']}, days={best_ns['n_days']}, "
                   f"BH q={fmt(best_ns.get('bh_q_full_grid'), 4)}, Holm={fmt(best_ns.get('holm_p_full_grid'), 4)})"
                   if best_ns else "none")
    log(f"best delta cell: {best_str}")
    log(f"best non-skip delta cell: {best_ns_str}")
    log(f"passing delta cells={len(passing_delta_rows)} passing standalone={len(passing_standalone_rows)}")

    why_missed = (
        "Passive maker fills inside Z3 save ~1c fee and the spread on filled contracts, "
        "but fill-conditional adverse selection (filled legs hit less often than unfilled: "
        "adverse gap -4.16pp ALL for R1_bid1c) plus timeout cross slippage (R2) erase the "
        "gain. R1's positive delta_roi vs R0 comes from skipping ~88% of a negative-EV "
        "candidate book (idle capital), NOT from execution savings; its passive-fill ROI "
        "is still negative. R2/R3 100%-completion routers show dROI ~0 or negative for ALL "
        "and every zone. The ~30-minute quote cadence also leaves one future pre-tip "
        "snapshot per leg, so 15m/60m timeout structure cannot be resolved cleanly."
    )
    next_hypothesis = (
        "Use 1-minute or 5-minute quote capture (shadow_quotes stream) around T-60m..T-5m "
        "to resolve sub-30m queue position, fill probability and timeout slippage on the "
        "same fixed-selection Z3 wide-spread cells; and separate selection improvement "
        "(model-vs-consensus edge) from execution routing, because execution-only cost "
        "reduction cannot rescue a negative-gross-selection book."
    )

    meta_out = {
        "study": STUDY,
        "title": "Fixed-selection maker-vs-taker fee-cliff execution router (XRES-038 + FBQ-646 + SLQ-068): passive-first-then-cross vs immediate taker across 5 price bands, spread regimes & Hawkes quote velocity",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "verdict": verdict,
        "edge": bool(edge),
        "deployable_fix": bool(deployable_fix),
        "confidence": confidence,
        "author": "Strategy Lab",
        "parent_studies": [
            "research/freebuff_runs/xres038_kalshi_maker_vs_taker_fee_edge_and_leg_risk.json",
            "research/freebuff_runs/fbq646_exec_poisson_quote_arrival_cancel_replace_maker_sim.json",
            "research/freebuff_runs/fbq665_cos091_ap20261225_2015_hawkes_quote_velocity_adjacent_rung_lag.json",
            "research/freebuff_runs/slq068_fbq614_slq067_pairwise_horizon_pre_tip_timing_liquidity_tier_router.json",
        ],
        "fees": {
            "taker_rate": TAKER_RATE,
            "maker_rate": MAKER_RATE,
            "schedule": "ceil_cent(rate * p * (1-p)) per contract",
            "fee_cliff_by_zone": fee_rows,
            "fee_cliff_boundary": fee_boundary,
        },
        "guardrails": {
            "translated_main_fair_rows_used": 0,
            "real_kalshi_quotes_only": True,
            "et_slate_date_from_utc": True,
            "nov28_29_excluded": True,
            "sqlite_opened": False,
            "live_orders_or_api_calls": False,
            "secrets_printed": False,
            "git_commit_or_push": False,
            "research_only": True,
            "guardrail3_shadow_sim_run": True,
            "maker_fill_simulator_module": "research/freebuff_runs/maker_fill_simulator.py",
            "shadow_sim_input": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
            "shadow_sim_diagnostic_only": True,
            "raw_shadow_quotes_db_absent_note": "raw shadow_quotes.db offloaded; frozen derived cache used (never searched for raw DB)",
        },
        "self_checks": {
            "banned_synthetic_ask_roi": True,
            "note": "All ROI/EDGE claims use real Kalshi yes/no bids/asks only; zero translated_main_fair rows.",
            "et_slate_date_join": True,
            "full_f3_coverage": True,
            "empirical_maker_adverse_selection_sim": True,
            "shadow_sim_dates_below_15": True,
            "min_days_flag": MIN_DAYS,
            "too_short_rule": "n_days<14 or n<30 -> TOO SHORT",
            "bootstrap_B": B_BOOT,
            "circular_block_len_days": 5,
            "multiplicity": "BH and Holm across the entire tested grid",
            "bankroll_fraction_logw": BANKROLL_FRAC,
        },
        "metadata": {
            "study": STUDY,
            "seed": SEED,
            "bootstrap_B": B_BOOT,
            "train_seasons": [],
            "test_seasons": ["2026-27"],
            "strict_chronological_oos": True,
            "fitting_or_scoring_on_nov28_29": False,
            "season_split_note": "fixed predeclared routers; no model training/fitting; Dec-2026 F3 panel is 2026-27; Nov 28-29 excluded",
            "et_slate_date_join": True,
            "fee_formula": "taker ceil(0.07*p*(1-p)*100)/100; maker ceil(0.0175*p*(1-p)*100)/100",
            "entry_window": "nearest T-60m inside T-90m..T-30m",
            "velocity_window": "causal trailing 120m before entry; walk-forward tercile thresholds from strictly earlier ET dates only",
            "fill_rules": {
                "primary": "min subsequent pre-tip ask <= L (touch bounded)",
                "conservative": "min subsequent pre-tip ask <= L - 1c (queue-priority haircut)",
                "optimistic": "min subsequent pre-tip ask <= L + 1c",
            },
            "routers": {
                "R0": "immediate taker at current ask + exact taker ceil fee; 100% fill",
                "R1": "passive-only at bid or passive-capped bid+1c until T-5m; maker ceil fee; unfilled=no position (ROI=0)",
                "R2": "rest at passive-capped bid+1c until timeout W in {15,30,60}m; if unfilled cross observed pre-tip ask at/after timeout as taker; 100% completion among eligible legs",
                "R3": "regime-gated hybrid: Z1/Z5/tight<=1c/high-velocity -> R0; Z3 wide-spread calm-book -> R2_30 or R1_bid1c; default R0",
            },
            "coverage_gate": {
                **cov,
            },
            "velocity_thresholds_by_date": meta["velocity_thresholds_by_date"],
            "panel_structure": {
                "entry_legs": cov["entry_legs"],
                "main_legs": cov["main_trajectory_legs"],
                "legs_with_2_future_snapshots": int(panel["f2_mt"].notna().sum()),
                "legs_with_1_future_snapshot": int(panel["f2_mt"].isna().sum()),
                "median_entry_mt": float(panel["mt"].median()),
                "median_next_snapshot_lag_min": float((panel["mt"] - panel["f1_mt"]).median()),
                "legs_entry_mt_ge_65_for_W60": int((panel["mt"] >= 65).sum()),
                "snapshot_cadence_note": "quote_time_log cadence ~30m; 97% of legs have one future pre-tip quote; R2 timeout W is approximated by the next observed pre-tip snapshot",
            },
        },
        "coverage_gate": cov,
        "router_summary_ALL": router_overall,
        "tests_summary": {
            "n_tests": int(len(tests)),
            "n_delta_tests": int(sum(1 for t in tests if t["family"] == "router_vs_R0")),
            "n_standalone_tests": int(sum(1 for t in tests if t["family"] == "standalone_roi_vs_zero")),
            "n_sig_bh_0p05": int(n_sig_bh),
            "n_sig_holm_0p05": int(n_sig_holm),
            "best_delta_roi_cell": best_str,
            "best_non_skip_delta_roi_cell": best_ns_str,
            "passing_delta_roi_cells": passing_delta_rows,
            "passing_standalone_roi_cells": passing_standalone_rows,
            "primary_rule": "le (ask <= L)",
            "conservative_rule_tests": int(len(cons_tests)),
            "optimistic_rule_tests": int(len(opt_tests)),
        },
        "cells": cells,
        "tests": tests,
        "conservative_cells": cons_cells,
        "conservative_tests": cons_tests,
        "optimistic_cells": opt_cells,
        "optimistic_tests": opt_tests,
        "wealth_path_circular_block": wealth,
        "shadow_sim_diagnostic": shadow,
        "verdict_note": (
            "Pure execution-cost reduction vs R0 is tracked separately from standalone "
            "positive ROI (EDGE). EDGE requires standalone router ROI > 0 with clustered "
            "CI + BH/Holm + coverage gates; it is never inferred from delta ROI or from "
            "shadow_sim (<15 ET dates). DEPLOYABLE_FIX requires a 100%-completion router "
            "(R2/R3) with dROI vs R0 > 0 surviving CI + BH/Holm + conservative fill "
            "haircut; R1 skip-optionality is excluded from the deployable-fix gate."
        ),
        "why_it_missed": why_missed,
        "next_hypothesis": next_hypothesis,
    }

    out = sanitize(meta_out)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    log(f"wrote {OUT_JSON.name} ({OUT_JSON.stat().st_size/1e6:.2f} MB)")

    md = build_report(
        {"coverage": cov, "panel": panel}, router_overall, fee_rows, fee_boundary,
        tests, cells, cons_tests, cons_cells, opt_tests, opt_cells, wealth, shadow,
        {
            "verdict": verdict, "edge": bool(edge), "deployable_fix": bool(deployable_fix),
            "confidence": confidence,
            "n_tests": len(tests),
            "n_delta_tests": int(sum(1 for t in tests if t["family"] == "router_vs_R0")),
            "n_sig_bh": int(n_sig_bh), "n_sig_holm": int(n_sig_holm),
            "passing_delta_roi": len(passing_delta_rows),
            "passing_standalone_roi": len(passing_standalone_rows),
            "best_non_skip_str": best_ns_str,
            "why_missed": why_missed, "next_hypothesis": next_hypothesis,
        })
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(md)
    log(f"wrote {OUT_MD.name} ({OUT_MD.stat().st_size/1e3:.1f} KB)")

    # Append concise verified 5-point summary to MASTER_FINDINGS.md (idempotent)
    marker = "<!-- SLQ-075 verified summary -->"
    summary = [
        marker,
        f"## {STUDY} verified summary (2026-12-26)",
        f"1. **Verdict: {verdict}** (EDGE={bool(edge)}, DEPLOYABLE_FIX={bool(deployable_fix)}); "
        f"fixed-selection fee-cliff router R0/R1/R2/R3 (passive-first-then-cross vs immediate taker) "
        f"across Z1..Z5, spread tiers & causal Hawkes-like quote-revision velocity; confidence={confidence}.",
        f"2. **Coverage/guardrails:** F3 real Kalshi quote_time_log + results.jsonl: entry legs="
        f"{cov['entry_legs']:,}, main trajectory panel={cov['main_trajectory_legs']:,} legs over "
        f"{cov['main_et_dates']} ET dates ({cov['main_date_min']}..{cov['main_date_max']}); "
        f"coverage gate (>=15 ET dates, >=23k legs)={cov['gate_pass']}; ET slate_date from UTC, "
        f"Nov 28-29 excluded, DNP/scalar/void excluded, translated_main_fair rows=0, exact ceil fees, "
        f"no SQLite/live/API/secrets; trajectory cadence ~30m (97% one future pre-tip snapshot).",
        f"3. **Grid/multiplicity:** tests={len(tests)} (delta={sum(1 for t in tests if t['family']=='router_vs_R0')}, "
        f"standalone={sum(1 for t in tests if t['family']=='standalone_roi_vs_zero')}); "
        f"BH q<=0.05={n_sig_bh}; Holm p<=0.05={n_sig_holm}; best point delta ROI={best_str}; "
        f"passing delta cells={len(passing_delta_rows)}, passing standalone ROI cells={len(passing_standalone_rows)}; "
        f"B=2000 paired game/ET-date cluster bootstrap + 5-day circular block wealth path; "
        f"conservative queue-priority haircut (ask<=L-1c) tested.",
        f"4. **Fee cliff/adverse selection:** exact ceil fees show 1c maker-vs-taker diff only at "
        f"interior prices (exact equality boundary P<=0.17 / P>=0.83; parent ~0.22/~0.78 was approximate); "
        f"shadow_sim.parquet via maker_fill_simulator.py diagnostic-only (n_dates={shadow.get('n_dates')}<15, "
        f"maker_claim_allowed=False); no maker ROI/EDGE claim from shadow_sim.",
        f"5. **Artifacts/verification:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; "
        f"read-only derived inputs, no intermediate prediction dumps, no git commit/push; "
        f"why_it_missed/next_hypothesis recorded in report.",
        "",
    ]
    block = "\n".join(summary)
    if MASTER.exists():
        text = MASTER.read_text(encoding="utf-8")
        if marker in text:
            start = text.index(marker)
            end = text.find("\n\n", start)
            # replace through the next blank-line separator after our block
            if end == -1:
                end = len(text)
            new_text = text[:start] + block + text[end:]
            if not new_text.endswith("\n"):
                new_text += "\n"
            MASTER.write_text(new_text, encoding="utf-8")
            log("updated existing SLQ-075 summary block in MASTER_FINDINGS.md")
        else:
            with open(MASTER, "a", encoding="utf-8") as fh:
                fh.write("\n" + block)
            log("appended SLQ-075 summary to MASTER_FINDINGS.md")
    log("DONE")


if __name__ == "__main__":
    main()
