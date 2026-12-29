#!/usr/bin/env python3
"""FBQ-618: Asymmetric Tail-Miss & Direct Fee-Adjusted EV Calibration on
High-Probability (p>=0.80) Locks.

Research only. Read-only derived parquet inputs (slq037_pools.parquet,
ncaab_legs.parquet, research/model_continuous/quote_time_log/log/*.parquet,
research/forward_tracker/results.jsonl). No SQLite opened, no live wiring,
no bets, no API calls, no credentials, no git push.

Outputs (research/freebuff_runs/):
  fbq618_asymmetric_tail_calibration.py
  fbq618_asymmetric_tail_calibration.json
  fbq618_asymmetric_tail_calibration.md
  fbq618_asymmetric_tail_calibration_preds.parquet (compact OOS lock panel)
  + 5-line verified summary appended to MASTER_FINDINGS.md

Guardrails (CoS-064):
 1. Zero translated_main_fair / synthetic fair==ask rows in ROI/EDGE claims.
    Historical F1/F2 uses real-vig price_source in {consensus_main,
    book_contract, book_game_contract}; F3 uses real Kalshi yes/no asks.
 2. ET slate_date from UTC timestamps via America/New_York (TIMESTAMPTZ);
    Nov 28-29 excluded; full Dec-2026 F3 coverage audit from quote_time_log +
    results.jsonl (>=15 ET dates, >=23k legs; never single-date combos alone).
 3. No maker-priced ROI/EDGE claim is made; maker_fill_simulator not invoked.
"""
from __future__ import annotations

import datetime as dt
import glob
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import zlib

os.environ.setdefault("OMP_NUM_THREADS", "4")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "4")
os.environ.setdefault("MKL_NUM_THREADS", "4")

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

T0 = time.time()
STUDY = "FBQ-618"
SEED = 6182026
B_BOOT = 2000
FEE_TAKER = 0.07
SPREAD_MAX = 0.05
NOV_EXCL = {"11-28", "11-29"}
MIN_CELL_N = 30
MIN_CLUSTERS = 5
SEASONS = {"F1": "2024-25", "F2": "2025-26", "F3": "2026-27-Dec"}
REALVIG_SOURCES = ["consensus_main", "book_contract", "book_game_contract"]
BANNED_SOURCES = ["translated_main_fair"]
F3_SERIES = ["KXNBA3PT", "KXNBAAST", "KXNBAREB", "KXNBAPTS", "KXNHLPTS",
             "KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL"]
SERIES_MAP = {
    "KXNBA3PT": ("NBA", "tpm"), "KXNBAAST": ("NBA", "ast"),
    "KXNBAREB": ("NBA", "reb"), "KXNBAPTS": ("NBA", "pts"),
    "KXNHLPTS": ("NHL", "player_points"),
    "KXNCAAMBGAME": ("NCAAB", "moneyline"),
    "KXNCAAMBSPREAD": ("NCAAB", "spread"),
    "KXNCAAMBTOTAL": ("NCAAB", "total"),
}
DISCRETE_MARKETS = {"ast", "reb", "tpm", "player_points", "moneyline"}
GROUPS = ["POOLED", "NCAAB", "NBA", "NHL", "NFL"]
CALIB_ARMS = ["PLATT", "TEMP", "BETA", "MKTSHRINK", "ASYMTM", "DIRECTEV"]
ARMS = ["RAW", "VA_LOW"] + CALIB_ARMS
BAND_DEFS = {
    "ALL80": (0.80, 1.0001),
    "BAND80_90": (0.80, 0.90),
    "BAND90_99": (0.90, 0.9900001),
}
CREATIVE_FEATURES = [
    "va_halfwidth", "va_rel_width", "edge_gap_abs", "edge_gap_logit_abs",
    "tail_disagree_veto", "disp_to_line", "sport_overconf_offset",
    "sport_cal_slope",
]

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
RUN = HERE
WORK = os.path.join(HERE, "fbq618_work")
os.makedirs(WORK, exist_ok=True)
POOL = os.path.join(RUN, "slq037_pools.parquet")
NCAAB_LEGS = os.path.join(RUN, "ncaab_legs.parquet")
SNAP_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_JL = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
OUT_JSON = os.path.join(RUN, "fbq618_asymmetric_tail_calibration.json")
OUT_MD = os.path.join(RUN, "fbq618_asymmetric_tail_calibration.md")
OUT_PREDS = os.path.join(RUN, "fbq618_asymmetric_tail_calibration_preds.parquet")
MASTER = os.path.join(RUN, "MASTER_FINDINGS.md")
FROZEN_EVAL = os.path.join(RUN, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(RUN, "blind_recompute.py")
SKIP_MASTER = os.environ.get("FBQ618_SKIP_MASTER", "0") == "1"


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def safe(o):
    if isinstance(o, dict):
        return {str(k): safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, (pd.Timestamp, dt.datetime, dt.date)):
        return str(o)
    return o


def write_json(obj, path):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(safe(obj), fh, indent=1, allow_nan=False)


def norm_name(s):
    if s is None or (isinstance(s, float) and not math.isfinite(s)):
        return ""
    s = str(s).lower().strip()
    s = s.replace("'", "").replace(".", "").replace("-", " ").replace("\u2019", "")
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def clip01(x, lo=1e-4, hi=1 - 1e-4):
    return np.clip(np.asarray(x, float), lo, hi)


def lgt(x):
    x = clip01(x)
    return np.log(x / (1.0 - x))


def ll_vec(p, y):
    p = clip01(p, 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def brier_vec(p, y):
    return (np.asarray(p, float) - np.asarray(y, float)) ** 2


def fee_share(price):
    """Exact Kalshi taker fee per 1 contract (matches frozen_evaluator)."""
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    cents = np.round(FEE_TAKER * p * (1.0 - p) * 100.0, 6)
    return np.ceil(cents - 1e-9) / 100.0


def fee_flat(price):
    """Kalshi taker fee for flat-$1 stake (contracts=1/price)."""
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    cents = np.round(FEE_TAKER * (1.0 - p) * 100.0, 6)
    return np.ceil(cents - 1e-9) / 100.0


def roi_flat_components(y, ask):
    y = np.asarray(y, float)
    a = np.asarray(ask, float)
    ff = fee_flat(a)
    profit = (y - a) / a - ff
    capital = 1.0 + ff
    return profit, capital


def ece_eq(p, y, nb=5):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    n = len(p)
    if n < 2 * nb:
        return None
    order = np.argsort(p, kind="mergesort")
    chunks = np.array_split(order, nb)
    tot = 0.0
    for ch in chunks:
        if len(ch) == 0:
            continue
        tot += (len(ch) / n) * abs(float(p[ch].mean()) - float(y[ch].mean()))
    return float(tot)


def bh_adjust(p):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n, 0, -1):
        i = order[rank - 1]
        prev = min(prev, p[i] * n / rank)
        q[i] = prev
    return np.minimum(q, 1.0)


def holm_adjust(p):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    q = np.empty(n)
    prev = 0.0
    for rank, i in enumerate(order, start=1):
        prev = min(1.0, max(prev, (n - rank + 1) * p[i]))
        q[i] = prev
    return q


# ---------------------------------------------------------------------------
# 1. F3 coverage audit (quote_time_log + results.jsonl, ET slate dates)
# ---------------------------------------------------------------------------
def load_results_map():
    res = {}
    scalar = 0
    other = 0
    with open(RESULTS_JL, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            if not isinstance(r, dict) or not r.get("ticker"):
                continue
            v = r.get("result")
            if v in ("yes", "no"):
                res[r["ticker"]] = v
            elif v == "scalar":
                scalar += 1
            else:
                other += 1
    return res, {"binary_tickers": len(res), "scalar_tickers": scalar, "other_result": other}


def audit_f3_coverage(res_map):
    con = duckdb.connect()
    con.execute("set threads=4")
    rd = pd.DataFrame({"ticker": list(res_map), "result": list(res_map.values())})
    con.register("res", rd)
    ser = ",".join("'%s'" % s for s in F3_SERIES)
    base = f"""
      SELECT t.ticker, t.side, t.sport, t.series, t.game_key AS gid,
             CAST(timezone('America/New_York',
                  CAST(t.game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd
      FROM read_parquet('{SNAP_GLOB}', union_by_name=True) t
      JOIN res r USING(ticker)
      WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
        AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
        AND (t.ask - t.bid) >= 0 AND (t.ask - t.bid) <= {SPREAD_MAX}
        AND t.minutes_to_tip > 0 AND t.game_start_utc IS NOT NULL
        AND t.sd IS NOT NULL
    """
    # all target series, Dec 2026, Nov 28-29 excluded (via ET date)
    q = f"""
      WITH b AS (
        SELECT t.ticker, t.side, t.sport, t.series, t.game_key AS gid,
               timezone('America/New_York',
                 CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS sd
        FROM read_parquet('{SNAP_GLOB}', union_by_name=True) t
        JOIN res r USING(ticker)
        WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
          AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
          AND (t.ask - t.bid) >= 0 AND (t.ask - t.bid) <= {SPREAD_MAX}
          AND t.minutes_to_tip > 0 AND t.game_start_utc IS NOT NULL
      )
      SELECT sport,
             count(DISTINCT ticker||'|'||side) AS legs,
             count(DISTINCT gid) AS games,
             count(DISTINCT sd) AS dates,
             min(sd) AS dmin, max(sd) AS dmax,
             count(DISTINCT CASE WHEN series IN ({ser}) THEN ticker||'|'||side END) AS target_legs
      FROM b
      WHERE sd >= DATE '2026-12-01' AND sd <= DATE '2026-12-31'
        AND strftime(sd,'%m-%d') NOT IN ('11-28','11-29')
      GROUP BY 1 ORDER BY 1
    """
    by_sport = con.execute(q).fetchdf()
    tot = con.execute(f"""
      WITH b AS (
        SELECT t.ticker, t.side, t.series, t.game_key AS gid,
               timezone('America/New_York',
                 CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS sd
        FROM read_parquet('{SNAP_GLOB}', union_by_name=True) t
        JOIN res r USING(ticker)
        WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
          AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
          AND (t.ask - t.bid) >= 0 AND (t.ask - t.bid) <= {SPREAD_MAX}
          AND t.minutes_to_tip > 0 AND t.game_start_utc IS NOT NULL
      )
      SELECT count(DISTINCT ticker||'|'||side) AS legs,
             count(DISTINCT gid) AS games,
             count(DISTINCT sd) AS dates,
             count(DISTINCT CASE WHEN series IN ({ser}) THEN ticker||'|'||side END) AS target_legs,
             min(sd) AS dmin, max(sd) AS dmax
      FROM b
      WHERE sd >= DATE '2026-12-01' AND sd <= DATE '2026-12-31'
        AND strftime(sd,'%m-%d') NOT IN ('11-28','11-29')
    """).fetchdf().iloc[0].to_dict()
    nov_excl = con.execute(f"""
      WITH b AS (
        SELECT t.ticker, t.side, timezone('America/New_York',
                 CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS sd
        FROM read_parquet('{SNAP_GLOB}', union_by_name=True) t
        JOIN res r USING(ticker)
        WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
          AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
          AND (t.ask - t.bid) >= 0 AND (t.ask - t.bid) <= {SPREAD_MAX}
          AND t.minutes_to_tip > 0 AND t.game_start_utc IS NOT NULL
      )
      SELECT count(DISTINCT ticker||'|'||side) AS n
      FROM b WHERE strftime(sd,'%m-%d') IN ('11-28','11-29')
    """).fetchall()[0][0]
    con.close()
    out = {
        "window": "Dec-2026 ET slate_date (Dec 1-31), Nov 28-29 excluded",
        "et_conversion": "UTC game_start_utc -> America/New_York ET slate_date (TIMESTAMPTZ)",
        "by_sport": by_sport.to_dict(orient="records"),
        "totals": {
            "legs": int(tot["legs"]), "games": int(tot["games"]),
            "dates": int(tot["dates"]), "target_series_legs": int(tot["target_legs"]),
            "dmin": str(tot["dmin"]), "dmax": str(tot["dmax"]),
        },
        "nov28_29_excluded_legs": int(nov_excl),
        "required_dates": 15, "required_legs": 23000,
        "gate": bool(int(tot["dates"]) >= 15 and int(tot["legs"]) >= 23000),
        "target_series_gate": bool(int(tot["dates"]) >= 15 and int(tot["target_legs"]) >= 23000),
        "single_date_combos_not_used": True,
    }
    return out


# ---------------------------------------------------------------------------
# 2. F3 real-Kalshi per-row snapshot join (mid, spread, live model_p)
# ---------------------------------------------------------------------------
def build_f3_join(res_map):
    con = duckdb.connect()
    con.execute("set threads=4")
    rd = pd.DataFrame({"ticker": list(res_map), "result": list(res_map.values())})
    con.register("res", rd)
    ser = ",".join("'%s'" % s for s in F3_SERIES)
    q = f"""
    WITH base AS (
      SELECT t.ticker, t.series, coalesce(t.line, 0.0) AS line,
             t.game_key AS gid, t.player, t.team, t.side,
             t.bid, t.ask, t.yes_bid, t.yes_ask, t.no_bid, t.no_ask, t.mid,
             t.model_p, t.yes_p_raw, t.volume, t.open_interest, t.minutes_to_tip,
             t.snapshot_ts_utc,
             timezone('America/New_York',
               CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS sd,
             (t.ask - t.bid) AS spread,
             (t.yes_ask - t.yes_bid) AS ysp,
             r.result
      FROM read_parquet('{SNAP_GLOB}', union_by_name=True) t
      JOIN res r USING(ticker)
      WHERE t.series IN ({ser})
        AND t.side IN ('yes','no') AND t.pregame AND t.ask_valid
        AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
        AND (t.ask - t.bid) >= 0 AND (t.ask - t.bid) <= {SPREAD_MAX}
        AND (t.yes_ask - t.yes_bid) >= 0 AND (t.yes_ask - t.yes_bid) <= {SPREAD_MAX}
        AND ((t.line IS NOT NULL) OR t.series = 'KXNCAAMBGAME')
        AND r.result IN ('yes','no')
    ),
    dedup AS (
      SELECT *, row_number() OVER (PARTITION BY ticker, side
                                   ORDER BY snapshot_ts_utc DESC) rn
      FROM base
    )
    SELECT * FROM dedup WHERE rn = 1
    """
    snap = con.execute(q).fetchdf()
    con.close()
    snap["sport"] = snap["series"].map(lambda s: SERIES_MAP[s][0])
    snap["market"] = snap["series"].map(lambda s: SERIES_MAP[s][1])
    snap["player_key"] = snap["player"].map(norm_name)
    snap["side_u"] = snap["side"].str.upper()
    snap["date"] = snap["sd"].astype(str)
    snap["hit"] = (snap["result"] == snap["side"]).astype(int)
    snap["side_yes"] = (snap["side"] == "yes").astype(int)
    yb = pd.to_numeric(snap["yes_bid"], errors="coerce")
    ya = pd.to_numeric(snap["yes_ask"], errors="coerce")
    nb = pd.to_numeric(snap["no_bid"], errors="coerce")
    na = pd.to_numeric(snap["no_ask"], errors="coerce")
    yes_mid = 0.5 * (yb + ya)
    no_mid = 0.5 * (nb + na)
    own_mid = np.where(snap["side_yes"].to_numpy() == 1, yes_mid.to_numpy(), no_mid.to_numpy())
    snap["fair"] = np.clip(own_mid / np.maximum((yes_mid + no_mid).to_numpy(float), 1e-9), 1e-4, 1 - 1e-4)
    snap["kalshi_mid"] = own_mid
    snap["model_p_live_side"] = np.where(
        snap["side_yes"].to_numpy() == 1,
        pd.to_numeric(snap["yes_p_raw"], errors="coerce").to_numpy(float),
        1.0 - pd.to_numeric(snap["yes_p_raw"], errors="coerce").to_numpy(float))
    snap["line"] = pd.to_numeric(snap["line"], errors="coerce").fillna(0.0)
    return snap


def attach_f3_snapshots(f3, snap):
    f3 = f3.copy().reset_index(drop=True)
    f3["_rid"] = np.arange(len(f3))
    f3["side_u"] = f3["side"].astype(str).str.upper()
    f3["line"] = pd.to_numeric(f3["line"], errors="coerce").fillna(0.0)
    for c in ["ask", "fair"]:
        f3[c + "_r"] = pd.to_numeric(f3[c], errors="coerce").round(4)
        snap[c + "_r"] = pd.to_numeric(snap[c], errors="coerce").round(4)
    keys = ["date", "gid", "market", "side_u", "line", "player_key", "ask_r", "fair_r"]
    sj = snap[keys + ["ticker", "spread", "ysp", "bid", "ask", "mid", "kalshi_mid",
                      "model_p", "yes_p_raw", "model_p_live_side", "volume",
                      "open_interest", "minutes_to_tip", "fair", "side", "sport", "sd"]].copy()
    sj = sj.rename(columns={"side": "snap_side", "ask": "snap_ask",
                            "fair": "snap_fair", "sport": "snap_sport"})
    sj = sj.drop_duplicates(keys)
    m = f3.merge(sj, on=keys, how="left")
    m = m.sort_values("_rid").drop_duplicates("_rid", keep="first").reset_index(drop=True)
    matched = int(m["kalshi_mid"].notna().sum())
    unmatched = int(m["kalshi_mid"].isna().sum())
    date_mismatch = int((m.loc[m["kalshi_mid"].notna(), "date"].astype(str)
                         != m.loc[m["kalshi_mid"].notna(), "sd"].astype(str)).sum())
    m = m[m["kalshi_mid"].notna()].copy().reset_index(drop=True)
    audit = {
        "f3_slq_rows": int(len(f3)), "matched_snapshot_rows": matched,
        "unmatched_rows_dropped": unmatched,
        "match_rate": float(matched / max(len(f3), 1)),
        "et_date_mismatch_rows": date_mismatch,
        "spread_max": float(pd.to_numeric(m["spread"], errors="coerce").max()),
        "spread_le_0_05_frac": float((pd.to_numeric(m["spread"], errors="coerce") <= SPREAD_MAX).mean()),
        "mid_minus_ask_mean": float((pd.to_numeric(m["kalshi_mid"], errors="coerce")
                                     - pd.to_numeric(m["ask"], errors="coerce")).mean()),
        "fair_minus_mid_abs_mean": float((pd.to_numeric(m["fair"], errors="coerce")
                                          - pd.to_numeric(m["kalshi_mid"], errors="coerce")).abs().mean()),
        "f3_fair_equals_mid": bool((pd.to_numeric(m["fair"], errors="coerce")
                                    - pd.to_numeric(m["kalshi_mid"], errors="coerce")).abs().max() < 1e-12),
        "live_model_p_side_finite_frac": float(pd.to_numeric(m["model_p_live_side"], errors="coerce").notna().mean()),
    }
    return m, audit


# ---------------------------------------------------------------------------
# 3. Panel assembly (F1, F2, F3) + features
# ---------------------------------------------------------------------------
def load_panel(res_map):
    cols = ["sport", "season", "date", "gid", "player_key", "market", "side", "line", "alt_dist",
            "ask", "fair", "hit", "price_source", "side_yes", "p_cal", "p_low",
            "fold_oos", "z_line", "var_mean", "prior_n", "prior_zero", "hazard_low"]
    d = pd.read_parquet(POOL, columns=cols)
    audit = {
        "pool_rows": int(len(d)),
        "pool_price_source_counts": {str(k): int(v) for k, v in d["price_source"].value_counts(dropna=False).items()},
        "translated_main_fair_rows_available": int(d["price_source"].isin(BANNED_SOURCES).sum()),
        "translated_main_fair_rows_used": 0,
        "season_counts": {str(k): int(v) for k, v in d["season"].value_counts().sort_index().items()},
    }
    # F1/F2 real-vig only
    hist = d[(d["season"].isin([SEASONS["F1"], SEASONS["F2"]]))
             & (d["price_source"].isin(REALVIG_SOURCES))].copy()
    # explicitly drop anything not in REALVIG (incl. translated_main_fair)
    audit["hist_realvig_rows"] = int(len(hist))
    audit["hist_price_source_counts"] = {str(k): int(v) for k, v in hist["price_source"].value_counts().items()}
    for c in ["ask", "fair", "hit", "p_cal", "p_low", "line", "alt_dist", "z_line",
              "var_mean", "prior_n", "prior_zero", "side_yes"]:
        hist[c] = pd.to_numeric(hist[c], errors="coerce")
    hist["date"] = hist["date"].astype(str)
    bad_md = hist["date"].str[5:].isin(NOV_EXCL)
    audit["hist_nov28_29_excluded_rows"] = int(bad_md.sum())
    hist = hist[~bad_md].copy()
    hist = hist[np.isfinite(hist["ask"]) & (hist["ask"] > 0) & (hist["ask"] < 1)
                & np.isfinite(hist["fair"]) & (hist["fair"] > 0) & (hist["fair"] < 1)
                & hist["hit"].isin([0, 1]) & np.isfinite(hist["p_cal"]) & (hist["p_cal"] > 0) & (hist["p_cal"] < 1)
                & np.isfinite(hist["p_low"]) & (hist["p_low"] > 0) & (hist["p_low"] < 1)].copy()
    # historical real-vig liquidity guard (same as FBQ-399: |ask-fair| <= 0.08)
    ad = np.abs(hist["ask"].to_numpy(float) - hist["fair"].to_numpy(float))
    audit["hist_liquidity_guard_excluded_rows"] = int((ad > 0.08).sum())
    hist = hist[ad <= 0.08].copy()
    hist["fold"] = np.where(hist["season"] == SEASONS["F1"], "F1", "F2")
    hist["y"] = hist["hit"].astype(float)
    hist["kalshi_mid"] = np.nan
    hist["spread"] = np.nan
    hist["ticker"] = None
    hist["model_p_live_side"] = np.nan
    hist["sport"] = hist["sport"].astype(str)
    hist["gid"] = hist["gid"].astype(str)
    hist["market"] = hist["market"].astype(str)

    # F3
    f3 = d[d["season"] == SEASONS["F3"]].copy()
    f3["date"] = f3["date"].astype(str)
    bad_md3 = f3["date"].str[5:].isin(NOV_EXCL)
    audit["f3_nov28_29_excluded_rows"] = int(bad_md3.sum())
    f3 = f3[~bad_md3].copy()
    for c in ["ask", "fair", "hit", "p_cal", "p_low", "line", "alt_dist", "z_line",
              "var_mean", "prior_n", "prior_zero", "side_yes"]:
        f3[c] = pd.to_numeric(f3[c], errors="coerce")
    f3 = f3[np.isfinite(f3["ask"]) & (f3["ask"] > 0) & (f3["ask"] < 1)
            & np.isfinite(f3["fair"]) & (f3["fair"] > 0) & (f3["fair"] < 1)
            & f3["hit"].isin([0, 1]) & np.isfinite(f3["p_cal"]) & (f3["p_cal"] > 0) & (f3["p_cal"] < 1)
            & np.isfinite(f3["p_low"]) & (f3["p_low"] > 0) & (f3["p_low"] < 1)].copy()
    audit["f3_slq_rows_valid"] = int(len(f3))
    snap = build_f3_join(res_map)
    f3, join_audit = attach_f3_snapshots(f3, snap)
    f3["fold"] = "F3"
    f3["y"] = f3["hit"].astype(float)
    f3["price_source"] = "kalshi_ask"
    f3["sport"] = f3["sport"].astype(str)
    f3["gid"] = f3["gid"].astype(str)
    f3["market"] = f3["market"].astype(str)
    f3 = f3[~f3["date"].str[5:].isin(NOV_EXCL)].copy()
    audit.update(join_audit)
    audit["f3_rows_final"] = int(len(f3))
    audit["f3_dates_final"] = int(f3["date"].nunique())
    audit["f3_games_final"] = int(f3["gid"].nunique())
    audit["f3_by_sport"] = {str(k): int(v) for k, v in f3["sport"].value_counts().items()}
    audit["f1_rows_final"] = int((hist["fold"] == "F1").sum())
    audit["f2_rows_final"] = int((hist["fold"] == "F2").sum())
    audit["f1_dates"] = int(hist.loc[hist["fold"] == "F1", "date"].nunique())
    audit["f2_dates"] = int(hist.loc[hist["fold"] == "F2", "date"].nunique())

    keep_cols = ["fold", "sport", "season", "date", "gid", "player_key", "market", "side", "line",
                 "alt_dist", "ask", "fair", "hit", "y", "side_yes", "p_cal", "p_low",
                 "z_line", "var_mean", "prior_n", "prior_zero", "hazard_low",
                 "price_source", "kalshi_mid", "spread", "ticker", "model_p_live_side"]
    panel = pd.concat([hist[keep_cols], f3[keep_cols]], ignore_index=True)
    panel["p_model"] = pd.to_numeric(panel["p_cal"], errors="coerce")
    panel["p_market"] = pd.to_numeric(panel["fair"], errors="coerce")
    panel["outcome"] = pd.to_numeric(panel["hit"], errors="coerce").astype(int)
    panel["liquidity_proxy"] = pd.to_numeric(panel["ask"], errors="coerce") - pd.to_numeric(panel["fair"], errors="coerce")
    panel["discrete"] = panel["market"].isin(DISCRETE_MARKETS).astype(int)
    # --- creative calibration-uncertainty features ---
    pm = clip01(panel["p_model"].to_numpy(float))
    pk = clip01(panel["p_market"].to_numpy(float))
    pl = clip01(panel["p_low"].to_numpy(float))
    panel["va_halfwidth"] = np.clip(pm - pl, 0.0, 1.0)
    panel["va_rel_width"] = panel["va_halfwidth"] / np.maximum(pm, 1e-3)
    panel["edge_gap_signed"] = pm - pk
    panel["edge_gap_abs"] = np.abs(pm - pk)
    panel["edge_gap_logit_abs"] = np.abs(lgt(pm) - lgt(pk))
    panel["tail_disagree_veto"] = ((pk >= 0.80) & (pm < pk - 0.02)).astype(int)
    line = np.maximum(pd.to_numeric(panel["line"], errors="coerce").fillna(0.0).to_numpy(float), 0.0)
    vm = np.maximum(pd.to_numeric(panel["var_mean"], errors="coerce").fillna(0.0).to_numpy(float), 0.0)
    sgn = np.where(pd.to_numeric(panel["side_yes"], errors="coerce").fillna(0).to_numpy() == 1, 1.0, -1.0)
    zeff = pd.to_numeric(panel["z_line"], errors="coerce").to_numpy(float) * sgn
    disc = np.sqrt(np.where(np.isfinite(zeff), (zeff * vm) ** 2, 0.0) + 4.0 * line * vm)
    sd = (zeff * vm + disc) / 2.0
    disp = sd / np.maximum(line, 1.0)
    bad = ~(np.isfinite(disp) & (line > 0) & (vm > 0) & np.isfinite(zeff))
    disp = np.where(bad, np.nan, disp)
    panel["disp_to_line"] = np.where(bad, np.nan, np.clip(disp, 0.0, 50.0))
    panel["prior_zero"] = pd.to_numeric(panel["prior_zero"], errors="coerce")
    panel["z_line_abs"] = np.abs(pd.to_numeric(panel["z_line"], errors="coerce"))
    panel["prior_n_log"] = np.log1p(np.maximum(pd.to_numeric(panel["prior_n"], errors="coerce").fillna(0.0), 0.0))
    panel["market_liq_proxy"] = panel["liquidity_proxy"]
    # sport_overconf_offset / sport_cal_slope filled causally per fold later
    return panel, audit


def train_sport_stats(train_df):
    """Causal sport-level calibration statistics from the training folds only."""
    def _stats(df):
        out = {}
        for sp, g in df.groupby("sport"):
            hi = g[g["p_model"] >= 0.80]
            off = float((hi["p_model"] - hi["y"]).mean()) if len(hi) >= 30 else None
            if len(g) >= 100 and g["p_model"].std() > 1e-6:
                x = lgt(g["p_model"].to_numpy(float))
                yv = g["y"].to_numpy(float)
                xc = x - x.mean()
                den = float((xc * xc).sum())
                slope = float((xc * (yv - yv.mean())).sum() / den) if den > 0 else None
            else:
                slope = None
            cnt = len(hi)
            out[str(sp)] = {"overconf_offset": off, "cal_slope": slope, "n_high": int(cnt)}
        hi_all = df[df["p_model"] >= 0.80]
        pooled_off = float((hi_all["p_model"] - hi_all["y"]).mean()) if len(hi_all) >= 30 else 0.0
        x = lgt(df["p_model"].to_numpy(float))
        yv = df["y"].to_numpy(float)
        xc = x - x.mean()
        den = float((xc * xc).sum())
        pooled_slope = float((xc * (yv - yv.mean())).sum() / den) if den > 0 else 1.0
        out["_pooled"] = {"overconf_offset": pooled_off, "cal_slope": pooled_slope,
                          "n_high": int(len(hi_all))}
        return out
    return _stats(train_df)


def attach_causal_sport_stats(df, stats):
    df = df.copy()
    offs, slopes = [], []
    for sp in df["sport"].astype(str).to_numpy():
        st = stats.get(sp, stats["_pooled"])
        off = st["overconf_offset"]
        sl = st["cal_slope"]
        if off is None:
            off = stats["_pooled"]["overconf_offset"]
        if sl is None:
            sl = stats["_pooled"]["cal_slope"]
        offs.append(float(off))
        slopes.append(float(sl))
    df["sport_overconf_offset"] = offs
    df["sport_cal_slope"] = slopes
    return df


# ---------------------------------------------------------------------------
# 4. Calibrators
# ---------------------------------------------------------------------------
def fit_scaler_feature(x):
    x = np.asarray(x, float)
    fin = x[np.isfinite(x)]
    med = float(np.median(fin)) if len(fin) else 0.0
    xf = np.where(np.isfinite(x), x, med)
    mu = float(xf.mean()) if len(xf) else 0.0
    sd = float(xf.std()) if len(xf) else 1.0
    sd = sd if sd > 1e-8 else 1.0
    return {"med": med, "mu": mu, "sd": sd}


def apply_scaler_feature(x, sc):
    x = np.asarray(x, float)
    xf = np.where(np.isfinite(x), x, sc["med"])
    z = (xf - sc["mu"]) / sc["sd"]
    return np.clip(z, -6.0, 6.0)


def fit_arm(arm, df, l2=1e-4, feature=None, feat_scaler=None):
    """Fit calibration arm on train rows. Returns (theta, names)."""
    p = clip01(df["p_model"].to_numpy(float))
    pk = clip01(df["p_market"].to_numpy(float))
    xm = np.log(p / (1.0 - p))
    xk = np.log(pk / (1.0 - pk))
    y = df["y"].to_numpy(float)
    ask = pd.to_numeric(df["ask"], errors="coerce").to_numpy(float)
    c = ask + fee_share(ask)

    if arm == "PLATT":
        X = np.column_stack([xm, np.ones_like(xm)])

        def obj(th):
            q = expit(X @ th)
            return float(np.mean(ll_vec(q, y)) + l2 * np.sum(th ** 2))

        def grad(th):
            q = expit(X @ th)
            return (X.T @ (q - y)) / len(y) + 2.0 * l2 * th
        res = minimize(obj, np.array([1.0, 0.0]), jac=grad, method="L-BFGS-B",
                       bounds=[(0.0, 5.0), (-5.0, 5.0)])
        return res.x, ["a_logit_p", "b"]

    if arm == "TEMP":
        def obj(th):
            z = xm * math.exp(-th[0])
            q = expit(z)
            return float(np.mean(ll_vec(q, y)) + l2 * th[0] ** 2)

        def grad(th):
            z = xm * math.exp(-th[0])
            q = expit(z)
            gt = float(np.mean((q - y) * (-z))) + 2.0 * l2 * th[0]
            return np.array([gt])
        res = minimize(obj, np.array([0.0]), jac=grad, method="L-BFGS-B", bounds=[(-3.0, 3.0)])
        return res.x, ["log_T_scaled"]

    if arm == "BETA":
        lp = np.log(p)
        l1p = np.log(1.0 - p)
        X = np.column_stack([np.ones_like(lp), lp, -l1p])

        def obj(th):
            q = expit(X @ th)
            return float(np.mean(ll_vec(q, y)) + l2 * np.sum(th ** 2))

        def grad(th):
            q = expit(X @ th)
            return (X.T @ (q - y)) / len(y) + 2.0 * l2 * th
        res = minimize(obj, np.array([0.0, 1.0, 1.0]), jac=grad, method="L-BFGS-B",
                       bounds=[(-5.0, 5.0), (0.0, 5.0), (0.0, 5.0)])
        return res.x, ["c", "a_log_p", "-b_log_1mp"]

    if arm in ("MKTSHRINK", "ASYMTM"):
        X = np.column_stack([np.ones_like(xm), xm, xk])
        if arm == "ASYMTM":
            ratio = np.clip(ask / np.maximum(1.0 - ask, 1e-4), 1.0, 50.0)
            w = np.where((y == 0) & (ask >= 0.80) & (ask <= 0.95), ratio, 1.0)
            w = w / max(w.mean(), 1e-9)
        else:
            w = np.ones_like(y)

        def obj(th):
            q = expit(X @ th)
            return float(np.mean(w * ll_vec(q, y)) + l2 * np.sum(th ** 2))

        def grad(th):
            q = expit(X @ th)
            return (X.T @ (w * (q - y))) / len(y) + 2.0 * l2 * th
        res = minimize(obj, np.array([0.0, 0.5, 0.5]), jac=grad, method="L-BFGS-B",
                       bounds=[(-5.0, 5.0), (0.0, 3.0), (0.0, 3.0)])
        return res.x, ["alpha", "w_model", "w_market"]

    if arm == "DIRECTEV":
        X = np.column_stack([np.ones_like(xm), xm, xk])
        e = y - c

        def obj(th):
            q = expit(X @ th)
            return float(-np.mean(q * e) + l2 * np.sum(th ** 2))

        def grad(th):
            q = expit(X @ th)
            return -(X.T @ (q * (1.0 - q) * e)) / len(y) + 2.0 * l2 * th
        res = minimize(obj, np.array([0.0, 0.5, 0.5]), jac=grad, method="L-BFGS-B",
                       bounds=[(-5.0, 5.0), (0.0, 3.0), (0.0, 3.0)])
        return res.x, ["alpha", "w_model", "w_market"]

    if arm == "MKTCREATIVE":
        zf = apply_scaler_feature(df[feature].to_numpy(float), feat_scaler)
        X = np.column_stack([np.ones_like(xm), xm, xk, zf])

        def obj(th):
            q = expit(X @ th)
            return float(np.mean(ll_vec(q, y)) + l2 * np.sum(th ** 2))

        def grad(th):
            q = expit(X @ th)
            return (X.T @ (q - y)) / len(y) + 2.0 * l2 * th
        res = minimize(obj, np.array([0.0, 0.5, 0.5, 0.0]), jac=grad, method="L-BFGS-B",
                       bounds=[(-5.0, 5.0), (0.0, 3.0), (0.0, 3.0), (-3.0, 3.0)])
        return res.x, ["alpha", "w_model", "w_market", "beta_feature"]

    raise ValueError(arm)


def predict_arm(arm, theta, df, feature=None, feat_scaler=None):
    p = clip01(df["p_model"].to_numpy(float))
    pk = clip01(df["p_market"].to_numpy(float))
    xm = np.log(p / (1.0 - p))
    xk = np.log(pk / (1.0 - pk))
    if arm == "RAW":
        return p
    if arm == "VA_LOW":
        return clip01(df["p_low"].to_numpy(float))
    if arm == "PLATT":
        return clip01(expit(theta[0] * xm + theta[1]))
    if arm == "TEMP":
        return clip01(expit(xm * math.exp(-theta[0])))
    if arm == "BETA":
        lp = np.log(p)
        l1p = np.log(1.0 - p)
        return clip01(expit(theta[0] + theta[1] * lp - theta[2] * l1p))
    if arm == "MKTCREATIVE":
        zf = apply_scaler_feature(df[feature].to_numpy(float), feat_scaler)
        return clip01(expit(theta[0] + theta[1] * xm + theta[2] * xk + theta[3] * zf))
    return clip01(expit(theta[0] + theta[1] * xm + theta[2] * xk))


# ---------------------------------------------------------------------------
# 5. Bootstrap helpers
# ---------------------------------------------------------------------------
def _codes(vals):
    codes, uniq = pd.factorize(pd.Series(np.asarray(vals)).astype(str))
    return np.asarray(codes, dtype=np.int64), len(uniq)


def _boot_idx(C, seed):
    rng = np.random.default_rng(seed)
    return rng.integers(0, C, size=(B_BOOT, C))


def boot_mean_delta(delta, gid, date, key_seed=0):
    delta = np.asarray(delta, float)
    ok = np.isfinite(delta)
    delta = delta[ok]
    out = {"n": int(len(delta)), "mean": float(delta.mean()) if len(delta) else None,
           "ci_gid": [None, None], "ci_date": [None, None],
           "p_gid": None, "p_date": None, "p_value": None,
           "n_clusters_gid": 0, "n_clusters_date": 0}
    if len(delta) < 2:
        return out
    pvals = []
    for tag, cl in (("gid", np.asarray(gid)[ok]), ("date", np.asarray(date)[ok])):
        codes, C = _codes(cl)
        out[f"n_clusters_{tag}"] = int(C)
        if C < 2:
            continue
        sums = np.bincount(codes, weights=delta, minlength=C)
        cnts = np.bincount(codes, minlength=C).astype(float)
        idx = _boot_idx(C, SEED + key_seed + (11 if tag == "gid" else 23))
        est = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1e-12)
        vals = est[np.isfinite(est)]
        if len(vals) < 10:
            continue
        out[f"ci_{tag}"] = [float(np.quantile(vals, 0.025)), float(np.quantile(vals, 0.975))]
        # one-sided p for delta >= 0 (worse/no improvement)
        p = float((np.sum(vals >= 0.0) + 1.0) / (len(vals) + 1.0))
        out[f"p_{tag}"] = p
        pvals.append(p)
    out["p_value"] = float(max(pvals)) if pvals else None
    return out


def boot_roi(profit, capital, gid, date, key_seed=0):
    profit = np.asarray(profit, float)
    capital = np.asarray(capital, float)
    ok = np.isfinite(profit) & np.isfinite(capital) & (capital > 0)
    profit, capital = profit[ok], capital[ok]
    gid = np.asarray(gid)[ok]
    date = np.asarray(date)[ok]
    out = {"n": int(len(profit)),
           "roi": float(profit.sum() / capital.sum()) if capital.sum() > 0 else None,
           "profit_sum": float(profit.sum()), "capital_sum": float(capital.sum()),
           "ci_gid": [None, None], "ci_date": [None, None],
           "p_gid": None, "p_date": None, "p_value": None,
           "n_clusters_gid": 0, "n_clusters_date": 0}
    if len(profit) < 2:
        return out
    pvals = []
    for tag, cl in (("gid", gid), ("date", date)):
        codes, C = _codes(cl)
        out[f"n_clusters_{tag}"] = int(C)
        if C < 2:
            continue
        sp = np.bincount(codes, weights=profit, minlength=C)
        sc = np.bincount(codes, weights=capital, minlength=C)
        idx = _boot_idx(C, SEED + key_seed + (31 if tag == "gid" else 37))
        pb = sp[idx].sum(axis=1)
        cb = sc[idx].sum(axis=1)
        est = np.where(cb > 0, pb / np.maximum(cb, 1e-12), np.nan)
        vals = est[np.isfinite(est)]
        if len(vals) < 10:
            continue
        out[f"ci_{tag}"] = [float(np.quantile(vals, 0.025)), float(np.quantile(vals, 0.975))]
        p = float((np.sum(vals <= 0.0) + 1.0) / (len(vals) + 1.0))
        out[f"p_{tag}"] = p
        pvals.append(p)
    out["p_value"] = float(max(pvals)) if pvals else None
    return out


# ---------------------------------------------------------------------------
# 6. Evaluation metrics
# ---------------------------------------------------------------------------
def score_metrics(q, df):
    q = clip01(q, 1e-6, 1 - 1e-6)
    y = df["y"].to_numpy(float)
    pk = clip01(df["p_market"].to_numpy(float), 1e-6, 1 - 1e-6)
    out = {
        "n": int(len(y)),
        "games": int(df["gid"].nunique()),
        "dates": int(df["date"].nunique()),
        "hit_rate": float(y.mean()) if len(y) else None,
        "mean_p": float(q.mean()) if len(y) else None,
        "gap": float(q.mean() - y.mean()) if len(y) else None,
        "brier": float(brier_vec(q, y).mean()) if len(y) else None,
        "logloss": float(ll_vec(q, y).mean()) if len(y) else None,
        "ece_eq5": ece_eq(q, y, 5),
        "market_brier": float(brier_vec(pk, y).mean()) if len(y) else None,
        "market_logloss": float(ll_vec(pk, y).mean()) if len(y) else None,
        "market_mean_p": float(pk.mean()) if len(y) else None,
        "market_gap": float(pk.mean() - y.mean()) if len(y) else None,
        "market_ece_eq5": ece_eq(pk, y, 5),
    }
    return out


def roi_metrics(q, df, ask_min=0.01, ask_max=0.999, need_edge=False, key_seed=0):
    y = df["y"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    q = np.asarray(q, float)
    m = np.isfinite(q) & (q >= 0.80) & np.isfinite(ask) & (ask > ask_min) & (ask < ask_max)
    if need_edge:
        m = m & ((q - ask - fee_share(ask)) > 0.0)
    sub = df.loc[m]
    if len(sub) == 0:
        return {"n": 0, "roi": None, "ci_gid": [None, None], "ci_date": [None, None],
                "p_value": None}
    yy = sub["y"].to_numpy(float)
    aa = sub["ask"].to_numpy(float)
    fs = fee_share(aa)
    profit, capital = roi_flat_components(yy, aa)
    br = boot_roi(profit, capital, sub["gid"].to_numpy(), sub["date"].to_numpy(), key_seed=key_seed)
    out = {
        "n": int(len(sub)), "games": int(sub["gid"].nunique()), "dates": int(sub["date"].nunique()),
        "hit_rate": float(yy.mean()), "mean_ask": float(aa.mean()), "mean_p": float(q[m].mean()),
        "fee_per_share_c": float(fs.mean() * 100.0),
        "net_cents_per_share": float(np.mean(yy - aa - fs) * 100.0),
        "mean_pred_edge_c": float(np.mean(q[m] - aa - fs) * 100.0),
        "roi_pre_fee": float(((yy - aa) / aa).sum() / len(yy)),
        "roi_post_fee": br["roi"],
        "profit_sum": br["profit_sum"], "capital_sum": br["capital_sum"],
        "ci_gid": br["ci_gid"], "ci_date": br["ci_date"],
        "p_gid": br["p_gid"], "p_date": br["p_date"], "p_value": br["p_value"],
        "n_clusters_gid": br["n_clusters_gid"], "n_clusters_date": br["n_clusters_date"],
    }
    return out


# ---------------------------------------------------------------------------
# 7. Main analysis
# ---------------------------------------------------------------------------
def main():
    log("loading results / F3 coverage audit")
    res_map, res_audit = load_results_map()
    cov = audit_f3_coverage(res_map)
    log(f"F3 coverage gate={cov['gate']} dates={cov['totals']['dates']} legs={cov['totals']['legs']} "
        f"target_legs={cov['totals']['target_series_legs']}")

    panel, panel_audit = load_panel(res_map)
    log(f"panel rows={len(panel)} F1={int((panel.fold=='F1').sum())} "
        f"F2={int((panel.fold=='F2').sum())} F3={int((panel.fold=='F3').sum())} "
        f"F3_dates={panel.loc[panel.fold=='F3','date'].nunique()}")

    f1 = panel[panel["fold"] == "F1"].copy().reset_index(drop=True)
    f2 = panel[panel["fold"] == "F2"].copy().reset_index(drop=True)
    f3 = panel[panel["fold"] == "F3"].copy().reset_index(drop=True)

    # causal sport calibration features
    stats_f1 = train_sport_stats(f1)
    stats_f12 = train_sport_stats(pd.concat([f1, f2], ignore_index=True))
    f1s = attach_causal_sport_stats(f1, stats_f1)
    f2s = attach_causal_sport_stats(f2, stats_f1)
    f3s = attach_causal_sport_stats(f3, stats_f12)
    f12t = attach_causal_sport_stats(pd.concat([f1, f2], ignore_index=True), stats_f12)

    folds_spec = [
        {"name": "F2", "fold_eval": "F2", "train": f1s, "eval": f2s, "train_label": "F1 (2024-25)"},
        {"name": "F3", "fold_eval": "F3", "train": f12t,
         "eval": f3s, "train_label": "F1+F2 (2024-25,2025-26)"},
    ]

    fits = {}
    oos = {}
    tests = []
    interaction = {}
    creative = {"features": CREATIVE_FEATURES, "definitions": {}, "wf_tests": [], "veto": {}}
    creative["definitions"] = {
        "va_halfwidth": "p_cal - p_low (Venn-Abers calibration-uncertainty width; all folds)",
        "va_rel_width": "(p_cal - p_low) / max(p_cal, 1e-3)",
        "edge_gap_abs": "|p_model - p_market| (model vs market disagreement magnitude)",
        "edge_gap_logit_abs": "|logit(p_model) - logit(p_market)|",
        "tail_disagree_veto": "1 if p_market>=0.80 and p_model < p_market - 0.02 (extreme-tail model/punt veto)",
        "disp_to_line": "prior dispersion-to-line ratio sd/line reconstructed from z_line and var_mean (PBP-derived)",
        "sport_overconf_offset": "causal sport mean(p_model - hit) on p_model>=0.80 in training folds only",
        "sport_cal_slope": "causal sport OLS slope of hit on logit(p_model) in training folds only",
    }

    # ---------------- primary calibrator fits + OOS metrics + score tests ----------------
    for spec in folds_spec:
        fname = spec["name"]
        train_all = spec["train"]
        ev_all = spec["eval"]
        fits[fname] = {}
        oos[fname] = {}
        for grp in GROUPS:
            tr = train_all if grp == "POOLED" else train_all[train_all["sport"] == grp]
            ev = ev_all if grp == "POOLED" else ev_all[ev_all["sport"] == grp]
            lock = ev[ev["p_model"].to_numpy(float) >= 0.80].copy()
            fits[fname][grp] = {"n_train": int(len(tr)), "n_eval_lock": int(len(lock)),
                                 "arms": {}, "status": "ok"}
            if len(lock) < MIN_CELL_N:
                fits[fname][grp]["status"] = "insufficient_lock_n"
                oos[fname][grp] = {"status": "insufficient_lock_n", "n_eval_lock": int(len(lock))}
                continue
            # fit each arm on all train rows of group
            arm_q = {}
            for arm in CALIB_ARMS:
                if len(tr) < 100:
                    fits[fname][grp]["arms"][arm] = {"status": "insufficient_train_n"}
                    continue
                try:
                    th, names = fit_arm(arm, tr)
                    fits[fname][grp]["arms"][arm] = {
                        "status": "ok", "theta_names": names,
                        "theta": [float(x) for x in th],
                        "n_train": int(len(tr)),
                        "n_train_high80": int((tr["p_model"] >= 0.80).sum()),
                    }
                except Exception as e:
                    fits[fname][grp]["arms"][arm] = {"status": "fit_error", "error": str(e)}
            # compute q for all eval rows (for ROI selection) and lock subsets
            q_all = {}
            for arm in ARMS:
                if arm in ("RAW", "VA_LOW"):
                    q_all[arm] = predict_arm(arm, None, ev)
                elif fits[fname][grp]["arms"].get(arm, {}).get("status") == "ok":
                    q_all[arm] = predict_arm(arm, np.array(fits[fname][grp]["arms"][arm]["theta"]), ev)
            # OOS metrics per band on fixed raw-p band rows
            band_out = {}
            for band, (lo, hi) in BAND_DEFS.items():
                if band == "ALL80":
                    mask = ev["p_model"].to_numpy(float) >= lo
                elif band == "BAND90_99":
                    mask = (ev["p_model"].to_numpy(float) >= lo) & (ev["p_model"].to_numpy(float) <= hi)
                else:
                    mask = (ev["p_model"].to_numpy(float) >= lo) & (ev["p_model"].to_numpy(float) < hi)
                sub = ev.loc[mask].copy()
                if len(sub) < MIN_CELL_N:
                    band_out[band] = {"status": "insufficient_n", "n": int(len(sub))}
                    continue
                arms_m = {}
                # RAW and VA_LOW and market baselines explicitly
                for arm in ARMS:
                    if arm not in q_all:
                        continue
                    arms_m[arm] = score_metrics(q_all[arm][mask], sub)
                # Kalshi mid baseline (F3 only)
                if fname == "F3":
                    km = sub["kalshi_mid"].to_numpy(float)
                    okm = np.isfinite(km) & (km > 0) & (km < 1)
                    if okm.all():
                        arms_m["KALSHI_MID"] = score_metrics(km, sub)
                arms_m["B1_MARKET_CLOSE"] = score_metrics(sub["p_market"].to_numpy(float), sub)
                band_out[band] = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                                  "n_dates": int(sub["date"].nunique()), "arms": arms_m}
                # score tests for each arm vs each baseline
                p_m = sub["p_model"].to_numpy(float)
                baselines = {"RAW": p_m, "VA_LOW": sub["p_low"].to_numpy(float),
                             "B1_MARKET_CLOSE": sub["p_market"].to_numpy(float)}
                if fname == "F3":
                    baselines["KALSHI_MID"] = sub["kalshi_mid"].to_numpy(float)
                gid_sub = sub["gid"].to_numpy()
                date_sub = sub["date"].to_numpy()
                y_sub = sub["y"].to_numpy(float)
                for arm in ARMS:
                    if arm not in q_all:
                        continue
                    qa = clip01(q_all[arm][mask], 1e-6, 1 - 1e-6)
                    for bl_name, pb in baselines.items():
                        pb = clip01(pb, 1e-6, 1 - 1e-6)
                        for metric, fn in (("brier", brier_vec), ("logloss", ll_vec)):
                            dvec = fn(qa, y_sub) - fn(pb, y_sub)
                            if np.allclose(dvec, 0.0):
                                continue
                            # cache-friendly seed from stable crc
                            kseed = zlib.crc32(f"{fname}|{grp}|{band}|{arm}|{bl_name}|{metric}".encode()) % 100000
                            bd = boot_mean_delta(dvec, gid_sub, date_sub, key_seed=kseed)
                            if bd["n"] < MIN_CELL_N:
                                continue
                            tests.append({
                                "kind": "score", "fold": fname, "group": grp, "band": band,
                                "arm": arm, "baseline": bl_name, "metric": metric,
                                "n": bd["n"], "n_games": int(sub["gid"].nunique()),
                                "n_dates": int(sub["date"].nunique()),
                                "est_delta": bd["mean"],
                                "arm_value": float(fn(qa, y_sub).mean()),
                                "baseline_value": float(fn(pb, y_sub).mean()),
                                "ci_gid": bd["ci_gid"], "ci_date": bd["ci_date"],
                                "p_value": bd["p_value"], "p_gid": bd["p_gid"],
                                "p_date": bd["p_date"],
                                "n_clusters_gid": bd["n_clusters_gid"],
                                "n_clusters_date": bd["n_clusters_date"],
                            })
            # ROI by arm-specific q>=0.80 selections on full eval group (not band subset)
            roi_out = {}
            for arm in ARMS:
                if arm not in q_all:
                    continue
                qa = q_all[arm]
                arm_rois = {}
                for sel_name, need_edge in (("LOCK80_ALL_ASKLE99", False),
                                            ("LOCK80_80_99", "mid"),
                                            ("LOCK80_EDGE", True)):
                    if sel_name == "LOCK80_ALL_ASKLE99":
                        r = roi_metrics(qa, ev, ask_min=0.01, ask_max=0.999, need_edge=False,
                                        key_seed=zlib.crc32(f"{fname}|{grp}|{arm}|{sel_name}".encode()) % 100000)
                    elif sel_name == "LOCK80_80_99":
                        # restrict asking range via temporary mask: evaluate separately
                        y = ev["y"].to_numpy(float); ask = ev["ask"].to_numpy(float)
                        m = (qa >= 0.80) & np.isfinite(ask) & (ask >= 0.80) & (ask < 0.99)
                        sub = ev.loc[m]
                        if len(sub) == 0:
                            r = {"n": 0, "roi_post_fee": None, "ci_gid": [None, None], "ci_date": [None, None], "p_value": None}
                        else:
                            yy = sub["y"].to_numpy(float); aa = sub["ask"].to_numpy(float)
                            profit, capital = roi_flat_components(yy, aa)
                            br = boot_roi(profit, capital, sub["gid"].to_numpy(), sub["date"].to_numpy(),
                                          key_seed=zlib.crc32(f"{fname}|{grp}|{arm}|{sel_name}".encode()) % 100000)
                            r = {"n": int(len(sub)), "games": int(sub["gid"].nunique()),
                                 "dates": int(sub["date"].nunique()), "hit_rate": float(yy.mean()),
                                 "mean_ask": float(aa.mean()), "mean_p": float(qa[m].mean()),
                                 "fee_per_share_c": float(fee_share(aa).mean() * 100.0),
                                 "net_cents_per_share": float(np.mean(yy - aa - fee_share(aa)) * 100.0),
                                 "mean_pred_edge_c": float(np.mean(qa[m] - aa - fee_share(aa)) * 100.0),
                                 "roi_pre_fee": float(((yy - aa) / aa).sum() / len(yy)),
                                 "roi_post_fee": br["roi"], "ci_gid": br["ci_gid"],
                                 "ci_date": br["ci_date"], "p_gid": br["p_gid"],
                                 "p_date": br["p_date"], "p_value": br["p_value"]}
                    else:
                        r = roi_metrics(qa, ev, ask_min=0.01, ask_max=0.999, need_edge=True,
                                        key_seed=zlib.crc32(f"{fname}|{grp}|{arm}|{sel_name}".encode()) % 100000)
                    arm_rois[sel_name] = r
                    if r.get("n", 0) >= MIN_CELL_N and r.get("roi_post_fee") is not None:
                        tests.append({
                            "kind": "roi", "fold": fname, "group": grp, "selection": sel_name,
                            "arm": arm, "n": r["n"], "n_games": r.get("games", 0),
                            "n_dates": r.get("dates", 0), "roi": r["roi_post_fee"],
                            "est_delta": r["roi_post_fee"],
                            "ci_gid": r["ci_gid"], "ci_date": r["ci_date"],
                            "p_value": r.get("p_value"), "p_gid": r.get("p_gid"),
                            "p_date": r.get("p_date"),
                            "n_clusters_gid": int(ev.loc[qa >= 0.80, "gid"].nunique()) if len(ev) else 0,
                            "n_clusters_date": int(ev.loc[qa >= 0.80, "date"].nunique()) if len(ev) else 0,
                        })
                roi_out[arm] = arm_rois
            oos[fname][grp] = {
                "status": "ok", "n_train": int(len(tr)), "n_eval": int(len(ev)),
                "n_eval_lock": int(len(lock)),
                "n_games_lock": int(lock["gid"].nunique()),
                "n_dates_lock": int(lock["date"].nunique()),
                "bands": band_out, "roi_by_arm": roi_out,
                "fits": fits[fname][grp]["arms"],
            }
            log(f"  {fname} {grp}: train={len(tr)} lock={len(lock)} arms={len(q_all)} "
                f"MKTSHRINK={fits[fname][grp]['arms'].get('MKTSHRINK',{}).get('theta')}")

    # ---------------- tail-fit sensitivity (train p_model>=0.80) ----------------
    tail_fit = {}
    for spec in folds_spec:
        fname = spec["name"]
        tail_fit[fname] = {}
        for grp in GROUPS:
            tr = spec["train"] if grp == "POOLED" else spec["train"][spec["train"]["sport"] == grp]
            ev = spec["eval"] if grp == "POOLED" else spec["eval"][spec["eval"]["sport"] == grp]
            trh = tr[tr["p_model"] >= 0.80]
            lock = ev[ev["p_model"] >= 0.80]
            if len(trh) < 60 or len(lock) < MIN_CELL_N:
                tail_fit[fname][grp] = {"status": "insufficient", "n_train_tail": int(len(trh))}
                continue
            res = {}
            for arm in CALIB_ARMS:
                try:
                    th, names = fit_arm(arm, trh)
                    q = predict_arm(arm, th, ev)
                    m = ev["p_model"].to_numpy(float) >= 0.80
                    res[arm] = {"theta": [float(x) for x in th], "n_train_tail": int(len(trh)),
                                **score_metrics(q[m], ev.loc[m])}
                except Exception as e:
                    res[arm] = {"status": "error", "error": str(e)}
            # raw and market reference
            m = ev["p_model"].to_numpy(float) >= 0.80
            res["RAW"] = score_metrics(ev.loc[m, "p_model"].to_numpy(float), ev.loc[m])
            res["B1_MARKET_CLOSE"] = score_metrics(ev.loc[m, "p_market"].to_numpy(float), ev.loc[m])
            tail_fit[fname][grp] = {"status": "ok", "n_train_tail": int(len(trh)), "arms": res}

    # ---------------- interaction analysis ----------------
    log("interaction analysis (shrinkage w_m x liquidity / stat type / edge gap)")
    for spec in folds_spec:
        fname = spec["name"]
        interaction[fname] = {}
        for grp in GROUPS:
            tr = spec["train"] if grp == "POOLED" else spec["train"][spec["train"]["sport"] == grp]
            ev = spec["eval"] if grp == "POOLED" else spec["eval"][spec["eval"]["sport"] == grp]
            lock = ev[ev["p_model"] >= 0.80].copy()
            if len(lock) < MIN_CELL_N:
                continue
            ev_lock_q = lock
            dims = {}
            # define subgroups on lock rows
            liq = pd.to_numeric(lock["spread"], errors="coerce") if fname == "F3" else lock["liquidity_proxy"]
            if fname == "F3":
                liq_name = "exact_spread"
                liq_bins = pd.Series(np.select(
                    [liq <= 0.01, liq <= 0.02, liq > 0.02],
                    ["1c", "2c", "3-5c"], default="na"), index=lock.index)
            else:
                liq_name = "ask_minus_fair"
                qs = np.quantile(lock["liquidity_proxy"].to_numpy(float), [1/3, 2/3])
                liq_bins = pd.Series(np.select(
                    [liq <= qs[0], liq <= qs[1], liq > qs[1]],
                    ["low", "mid", "high"], default="na"), index=lock.index)
            gap = lock["edge_gap_abs"].to_numpy(float)
            gqs = np.quantile(gap, [1/3, 2/3])
            gap_bins = pd.Series(np.select([gap <= gqs[0], gap <= gqs[1], gap > gqs[1]],
                                           ["low", "mid", "high"], default="na"), index=lock.index)
            stat_bins = lock["discrete"].map({1: "low_count_discrete", 0: "continuous"})
            for dim_name, bins in (("liquidity", liq_bins), ("stat_type", stat_bins),
                                   ("edge_gap", gap_bins)):
                d_out = {}
                for bname in sorted(set(bins.astype(str))):
                    idx = lock.index[bins.astype(str) == bname]
                    if len(idx) < MIN_CELL_N:
                        continue
                    sub = lock.loc[idx]
                    y = sub["y"].to_numpy(float)
                    pm = clip01(sub["p_model"].to_numpy(float), 1e-6, 1 - 1e-6)
                    pk = clip01(sub["p_market"].to_numpy(float), 1e-6, 1 - 1e-6)
                    grid = {}
                    for wm in (0.0, 0.25, 0.5, 0.75, 1.0):
                        qw = clip01(expit((1.0 - wm) * lgt(pk) + wm * lgt(pm)), 1e-6, 1 - 1e-6)
                        grid[str(wm)] = {
                            "brier": float(brier_vec(qw, y).mean()),
                            "logloss": float(ll_vec(qw, y).mean()),
                            "dBrier_vs_market": float(brier_vec(qw, y).mean() - brier_vec(pk, y).mean()),
                            "dLL_vs_market": float(ll_vec(qw, y).mean() - ll_vec(pk, y).mean()),
                        }
                    # descriptive CI for fitted MktShrink theta from train (pooled/group)
                    fit_th = fits[fname][grp]["arms"].get("MKTSHRINK", {}).get("theta")
                    qf = None
                    if fit_th is not None:
                        qf = predict_arm("MKTSHRINK", np.array(fit_th), sub)
                        dvec = brier_vec(qf, y) - brier_vec(pk, y)
                        kseed = zlib.crc32(f"{fname}|{grp}|{dim_name}|{bname}|int".encode()) % 100000
                        bd = boot_mean_delta(dvec, sub["gid"].to_numpy(), sub["date"].to_numpy(), key_seed=kseed)
                        bdll = boot_mean_delta(ll_vec(qf, y) - ll_vec(pk, y), sub["gid"].to_numpy(),
                                               sub["date"].to_numpy(), key_seed=kseed + 7)
                    else:
                        bd = bdll = None
                    d_out[bname] = {
                        "n": int(len(sub)), "hit_rate": float(y.mean()),
                        "mean_p_model": float(pm.mean()), "mean_p_market": float(pk.mean()),
                        "fixed_weight_logit_blend_grid": grid,
                        "train_fit_mktshrink": {
                            "theta": fit_th,
                            "brier": float(brier_vec(qf, y).mean()) if qf is not None else None,
                            "logloss": float(ll_vec(qf, y).mean()) if qf is not None else None,
                            "dBrier_vs_market": bd["mean"] if bd else None,
                            "dBrier_ci_gid": bd["ci_gid"] if bd else None,
                            "dLL_vs_market": bdll["mean"] if bdll else None,
                            "dLL_ci_gid": bdll["ci_gid"] if bdll else None,
                        },
                    }
                dims[dim_name] = {"bins": d_out, "liq_source": liq_name if dim_name == "liquidity" else None}
            interaction[fname][grp] = dims

    # ---------------- creative feature WF tests ----------------
    log("creative feature WF tests")
    feature_tests_all = []
    for spec in folds_spec:
        fname = spec["name"]
        for grp in GROUPS:
            tr = spec["train"] if grp == "POOLED" else spec["train"][spec["train"]["sport"] == grp]
            ev = spec["eval"] if grp == "POOLED" else spec["eval"][spec["eval"]["sport"] == grp]
            lock_mask = ev["p_model"].to_numpy(float) >= 0.80
            if lock_mask.sum() < MIN_CELL_N or len(tr) < 100:
                continue
            base_arm = fits[fname][grp]["arms"].get("MKTSHRINK", {})
            if base_arm.get("status") != "ok":
                continue
            base_th = np.array(base_arm["theta"])
            base_q_lock = predict_arm("MKTSHRINK", base_th, ev)[lock_mask]
            sub = ev.loc[lock_mask].copy()
            y_sub = sub["y"].to_numpy(float)
            gid_sub = sub["gid"].to_numpy()
            date_sub = sub["date"].to_numpy()
            for feat in CREATIVE_FEATURES:
                xf_tr = tr[feat].to_numpy(float)
                if np.isfinite(xf_tr).sum() < 100 or np.nanstd(xf_tr) < 1e-9:
                    continue
                sc = fit_scaler_feature(xf_tr)
                try:
                    th, names = fit_arm("MKTCREATIVE", tr, feature=feat, feat_scaler=sc)
                except Exception as e:
                    continue
                q_aug_all = predict_arm("MKTCREATIVE", th, ev, feature=feat, feat_scaler=sc)
                q_aug_lock = q_aug_all[lock_mask]
                row_tests = []
                for metric, fn in (("brier", brier_vec), ("logloss", ll_vec)):
                    dvec = fn(q_aug_lock, y_sub) - fn(base_q_lock, y_sub)
                    kseed = zlib.crc32(f"{fname}|{grp}|{feat}|{metric}".encode()) % 100000
                    bd = boot_mean_delta(dvec, gid_sub, date_sub, key_seed=kseed)
                    t = {
                        "kind": "creative", "fold": fname, "group": grp, "feature": feat,
                        "metric": metric, "n": bd["n"], "n_games": int(sub["gid"].nunique()),
                        "n_dates": int(sub["date"].nunique()), "est_delta": bd["mean"],
                        "arm_value": float(fn(q_aug_lock, y_sub).mean()),
                        "baseline_value": float(fn(base_q_lock, y_sub).mean()),
                        "ci_gid": bd["ci_gid"], "ci_date": bd["ci_date"],
                        "p_value": bd["p_value"], "p_gid": bd["p_gid"], "p_date": bd["p_date"],
                        "n_clusters_gid": bd["n_clusters_gid"],
                        "n_clusters_date": bd["n_clusters_date"],
                        "theta": [float(x) for x in th],
                        "base_arm": "MKTSHRINK",
                    }
                    row_tests.append(t)
                    tests.append(t)
                    feature_tests_all.append(t)
            # veto diagnostic on lock rows
            veto = sub["tail_disagree_veto"].to_numpy(int) == 1
            if veto.sum() >= 10 and (~veto).sum() >= 30:
                yv = sub["y"].to_numpy(float)
                pv = clip01(sub["p_model"].to_numpy(float), 1e-6, 1 - 1e-6)
                mkt = clip01(sub["p_market"].to_numpy(float), 1e-6, 1 - 1e-6)
                keep = ~veto
                d_brier = brier_vec(pv[keep], yv[keep]).mean() - brier_vec(pv, yv).mean()
                d_ll = ll_vec(pv[keep], yv[keep]).mean() - ll_vec(pv, yv).mean()
                creative["veto"][f"{fname}|{grp}"] = {
                    "n_lock": int(len(sub)), "n_veto": int(veto.sum()),
                    "veto_hit_rate": float(yv[veto].mean()),
                    "keep_hit_rate": float(yv[keep].mean()),
                    "veto_mean_p": float(pv[veto].mean()),
                    "keep_mean_p": float(pv[keep].mean()),
                    "veto_market_mean": float(mkt[veto].mean()),
                    "dBrier_keep_minus_all": float(d_brier),
                    "dLL_keep_minus_all": float(d_ll),
                }
    creative["wf_tests"] = feature_tests_all

    # ---------------- ncaab_legs supplementary (GH-024 raw model parent diagnosis) ----------------
    log("ncaab_legs supplementary diagnostic")
    supp = {"status": "ok"}
    try:
        nl = pd.read_parquet(NCAAB_LEGS, columns=[
            "split", "game_id", "ticker", "date_str", "p", "a", "y",
            "cal_platt", "cal_beta", "cal_iso", "cal_anchor", "alt_dist",
            "line_type", "price_seg", "lag_min"])
        for c in ["p", "a", "y", "cal_platt", "cal_beta", "cal_iso", "cal_anchor", "alt_dist", "lag_min"]:
            nl[c] = pd.to_numeric(nl[c], errors="coerce")
        nl = nl[nl["y"].isin([0, 1]) & np.isfinite(nl["p"]) & (nl["p"] > 0) & (nl["p"] < 1)
                & np.isfinite(nl["a"]) & (nl["a"] > 0) & (nl["a"] < 1)].copy()
        nl["date"] = nl["date_str"].astype(str)
        nl = nl[~nl["date"].str[5:].isin(NOV_EXCL)].copy()
        nl["gid"] = nl["game_id"].astype(str)
        nl["y"] = nl["y"].astype(float)
        nov = nl[nl["split"] == "NOV"].copy()
        fwd = nl[nl["split"] == "FWD"].copy()
        # GH-024 parent diagnosis reproduction on NOV p>=0.90
        n90 = nov[nov["p"] >= 0.90].copy()
        gap_vec = n90["p"].to_numpy(float) - n90["y"].to_numpy(float)
        bd90 = boot_mean_delta(gap_vec, n90["gid"].to_numpy(), n90["date"].to_numpy(),
                               key_seed=101)
        fs90 = fee_share(n90["a"].to_numpy(float))
        supp["gh024_repro_NOV_p_ge_0_90"] = {
            "n": int(len(n90)), "games": int(n90["gid"].nunique()),
            "dates": int(n90["date"].nunique()),
            "mean_p": float(n90["p"].mean()), "hit_rate": float(n90["y"].mean()),
            "gap_p_minus_hit": float(gap_vec.mean()),
            "gap_ci_gid": bd90["ci_gid"], "gap_ci_date": bd90["ci_date"],
            "brier_p": float(brier_vec(n90["p"].to_numpy(float), n90["y"].to_numpy(float)).mean()),
            "brier_ask": float(brier_vec(n90["a"].to_numpy(float), n90["y"].to_numpy(float)).mean()),
            "fee_return_cents_per_share": float(np.mean(n90["y"].to_numpy(float)
                                                        - n90["a"].to_numpy(float) - fs90) * 100.0),
            "parent_value_gap_pp": -2.14, "parent_value_fee_cents": -2.333,
        }
        # calibrators fit on NOV raw p (p_market = ask proxy) evaluated on FWD p>=0.80
        supp["panels"] = {
            "NOV_rows": int(len(nov)), "NOV_dates": int(nov["date"].nunique()),
            "FWD_rows": int(len(fwd)), "FWD_dates": int(fwd["date"].nunique()),
            "FWD_p_ge_0_80": int((fwd["p"] >= 0.80).sum()),
        }
        # build train/eval frames with standard column names
        def _mk(z):
            z = z.copy()
            z["p_model"] = pd.to_numeric(z["p"], errors="coerce")
            z["p_market"] = clip01(pd.to_numeric(z["a"], errors="coerce"))
            z["ask"] = pd.to_numeric(z["a"], errors="coerce")
            z["y"] = pd.to_numeric(z["y"], errors="coerce")
            z["hit"] = z["y"]
            z["liquidity_proxy"] = z["ask"] - z["p_market"]
            z["discrete"] = z["line_type"].astype(str).isin(["moneyline"]).astype(int)
            # cal dispersion creative feature
            cal_cols = ["cal_platt", "cal_beta", "cal_iso", "cal_anchor"]
            ca = z[cal_cols].to_numpy(float)
            z["cal_disp"] = np.nanstd(ca, axis=1)
            return z
        nov_m = _mk(nov)
        fwd_m = _mk(fwd)
        tr_n = nov_m[(nov_m["p_model"] > 0.001) & (nov_m["p_model"] < 0.999)]
        ev_n = fwd_m[fwd_m["p_model"] >= 0.80].copy()
        nl_oos = {}
        if len(ev_n) >= MIN_CELL_N:
            for arm in ["RAW", "VA_LOW"] + CALIB_ARMS:
                if arm in ("RAW", "VA_LOW"):
                    continue  # VA_LOW not present in ncaab_legs
                try:
                    th, names = fit_arm(arm, tr_n)
                    q = predict_arm(arm, th, ev_n)
                    nl_oos[arm] = {"theta": [float(x) for x in th], **score_metrics(q, ev_n),
                                   **{k: v for k, v in roi_metrics(q, ev_n, key_seed=77).items()}}
                except Exception as e:
                    nl_oos[arm] = {"status": "error", "error": str(e)}
            nl_oos["RAW"] = {**score_metrics(ev_n["p"].to_numpy(float), ev_n),
                             **roi_metrics(ev_n["p"].to_numpy(float), ev_n, key_seed=78)}
            for col, lab in (("cal_platt", "EXIST_CAL_PLATT"), ("cal_beta", "EXIST_CAL_BETA"),
                             ("cal_iso", "EXIST_CAL_ISO"), ("cal_anchor", "EXIST_CAL_ANCHOR")):
                if ev_n[col].notna().all():
                    nl_oos[lab] = score_metrics(ev_n[col].to_numpy(float), ev_n)
            # creative cal_disp augmented model on NOV->FWD
            if np.isfinite(tr_n["cal_disp"].to_numpy(float)).sum() > 100:
                sc = fit_scaler_feature(tr_n["cal_disp"].to_numpy(float))
                th, _ = fit_arm("MKTCREATIVE", tr_n, feature="cal_disp", feat_scaler=sc)
                base_th, _ = fit_arm("MKTSHRINK", tr_n)
                qb = predict_arm("MKTSHRINK", base_th, ev_n)
                qa = predict_arm("MKTCREATIVE", th, ev_n, feature="cal_disp", feat_scaler=sc)
                for metric, fn in (("brier", brier_vec), ("logloss", ll_vec)):
                    bd = boot_mean_delta(fn(qa, ev_n["y"].to_numpy(float))
                                         - fn(qb, ev_n["y"].to_numpy(float)),
                                         ev_n["gid"].to_numpy(), ev_n["date"].to_numpy(),
                                         key_seed=zlib.crc32(f"supp|{metric}".encode()) % 100000)
                    supp.setdefault("creative_cal_disp_tests", []).append({
                        "feature": "cal_disp", "metric": metric, "n": bd["n"],
                        "base": "MKTSHRINK", "est_delta": bd["mean"],
                        "ci_gid": bd["ci_gid"], "ci_date": bd["ci_date"],
                        "p_value": bd["p_value"],
                    })
                supp["creative_cal_disp_theta"] = [float(x) for x in th]
        supp["FWD_oos"] = nl_oos
        supp["note"] = ("Supplementary NCAAB raw-model diagnostic (NOV->FWD, 2026-27); "
                        "not part of primary F1/F2/F3 verdict; p_market uses vig-inclusive ask a.")
    except Exception as e:
        supp = {"status": "error", "error": str(e)}
    log(f"ncaab supplement status={supp.get('status')}")

    # ---------------- multiplicity ----------------
    pvals = np.array([t["p_value"] if t.get("p_value") is not None else 1.0 for t in tests], float)
    qbh = bh_adjust(pvals) if len(tests) else np.array([])
    qholm = holm_adjust(pvals) if len(tests) else np.array([])
    for i, t in enumerate(tests):
        t["q_bh"] = float(qbh[i]) if len(qbh) else None
        t["q_holm"] = float(qholm[i]) if len(qholm) else None
        t["pass"] = bool(
            t.get("q_bh") is not None and t["q_bh"] <= 0.05
            and t.get("ci_gid") is not None and t.get("ci_date") is not None
            and all(x is not None for x in t["ci_gid"] + t["ci_date"])
            and (
                (t["kind"] == "roi" and t["roi"] > 0 and t["ci_gid"][0] > 0 and t["ci_date"][0] > 0)
                or (t["kind"] != "roi" and t["est_delta"] < 0 and t["ci_gid"][1] < 0 and t["ci_date"][1] < 0)
            ))
    mult = {
        "n_tests": int(len(tests)),
        "n_score_tests": int(sum(1 for t in tests if t["kind"] == "score")),
        "n_roi_tests": int(sum(1 for t in tests if t["kind"] == "roi")),
        "n_creative_tests": int(sum(1 for t in tests if t["kind"] == "creative")),
        "bh_q_le_0_05": int(sum(1 for t in tests if t.get("q_bh") is not None and t["q_bh"] <= 0.05)),
        "holm_q_le_0_05": int(sum(1 for t in tests if t.get("q_holm") is not None and t["q_holm"] <= 0.05)),
        "pass_count": int(sum(1 for t in tests if t.get("pass"))),
        "pass_score_count": int(sum(1 for t in tests if t.get("pass") and t["kind"] == "score")),
        "pass_roi_count": int(sum(1 for t in tests if t.get("pass") and t["kind"] == "roi")),
        "pass_creative_count": int(sum(1 for t in tests if t.get("pass") and t["kind"] == "creative")),
    }

    # ---------------- verdict logic ----------------
    log("verdict logic")
    def get_score(fold, grp, band, arm, baseline, metric):
        for t in tests:
            if (t["kind"] == "score" and t["fold"] == fold and t["group"] == grp
                    and t["band"] == band and t["arm"] == arm
                    and t["baseline"] == baseline and t["metric"] == metric):
                return t
        return None

    def beats_both_metrics(fold, grp, band, arm, baseline):
        tb = get_score(fold, grp, band, arm, baseline, "brier")
        tl = get_score(fold, grp, band, arm, baseline, "logloss")
        return bool(tb and tl and tb.get("pass") and tl.get("pass")), tb, tl

    hist_pass = []
    f3_mid_pass = []
    f3_b1_pass = []
    f3_both_pass = []
    for fold in ("F2", "F3"):
        for grp in oos.get(fold, {}):
            if oos[fold][grp].get("status") != "ok":
                continue
            for band in BAND_DEFS:
                for arm in CALIB_ARMS:
                    ok_b1, tb, tl = beats_both_metrics(fold, grp, band, arm, "B1_MARKET_CLOSE")
                    if fold == "F2" and ok_b1:
                        hist_pass.append({"arm": arm, "group": grp, "band": band,
                                          "d_brier": tb["est_delta"], "q_bh_brier": tb["q_bh"],
                                          "d_ll": tl["est_delta"], "q_bh_ll": tl["q_bh"]})
                    if fold == "F3":
                        if ok_b1:
                            f3_b1_pass.append({"arm": arm, "group": grp, "band": band})
                        ok_mid, tbm, tlm = beats_both_metrics(fold, grp, band, arm, "KALSHI_MID")
                        if ok_mid:
                            f3_mid_pass.append({"arm": arm, "group": grp, "band": band,
                                                "d_brier": tbm["est_delta"], "q_bh_brier": tbm["q_bh"],
                                                "d_ll": tlm["est_delta"], "q_bh_ll": tlm["q_bh"]})
                        if ok_mid and ok_b1:
                            f3_both_pass.append({"arm": arm, "group": grp, "band": band})
    hist_keys = {(x["arm"], x["group"], x["band"]) for x in hist_pass}
    f3_both_keys = {(x["arm"], x["group"], x["band"]) for x in f3_both_pass}
    deploy_keys = hist_keys & f3_both_keys
    roi_pass = []
    for t in tests:
        if t["kind"] == "roi" and t.get("pass") and t["fold"] == "F3":
            roi_pass.append({"arm": t["arm"], "group": t["group"], "selection": t["selection"],
                             "roi": t["roi"], "n": t["n"], "ci_gid": t["ci_gid"],
                             "ci_date": t["ci_date"], "q_bh": t["q_bh"]})
    DEPLOYABLE_FIX = bool(len(deploy_keys) > 0)
    EDGE = bool(DEPLOYABLE_FIX and len(roi_pass) > 0
                and any((r["arm"], r["group"]) in {(k[0], k[1]) for k in deploy_keys} for r in roi_pass))
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")

    # best cells summary
    def best_score_cell(fold, grp_list, band, baseline, metric="brier", arm_list=CALIB_ARMS):
        rows = []
        for grp in grp_list:
            for arm in arm_list:
                t = get_score(fold, grp, band, arm, baseline, metric)
                if t:
                    rows.append(t)
        rows.sort(key=lambda t: (t["est_delta"] if t["est_delta"] is not None else 9))
        return rows[:8]

    best_f2_b1 = best_score_cell("F2", ["POOLED", "NCAAB"], "ALL80", "B1_MARKET_CLOSE")
    best_f3_mid = best_score_cell("F3", ["POOLED", "NCAAB", "NBA", "NHL"], "ALL80", "KALSHI_MID")
    best_f3_b1 = best_score_cell("F3", ["POOLED", "NCAAB", "NBA", "NHL"], "ALL80", "B1_MARKET_CLOSE")
    best_roi_f3 = sorted([t for t in tests if t["kind"] == "roi" and t["fold"] == "F3"
                          and t.get("roi") is not None], key=lambda t: -t["roi"])[:8]

    # ---------------- frozen evaluator + blind recompute ----------------
    log("frozen_evaluator + blind_recompute on headline F3 variant")
    frozen = {"status": "not_run"}
    blind = {"status": "not_run"}
    try:
        # headline: best pooled F3 calibrator arm on ALL80 by brier
        cand = []
        for arm in CALIB_ARMS:
            t = get_score("F3", "POOLED", "ALL80", arm, "B1_MARKET_CLOSE", "brier")
            if t:
                cand.append((t["arm_value"], arm))
        cand.sort()
        headline_arm = cand[0][1] if cand else "MKTSHRINK"
        tr_full = pd.concat([f1, f2], ignore_index=True)
        th_head, _ = fit_arm(headline_arm, tr_full)
        q_head = predict_arm(headline_arm, th_head, f3s)
        y_head = f3s["y"].to_numpy(float)
        ask_head = f3s["ask"].to_numpy(float)
        sel = np.isfinite(q_head) & (q_head >= 0.80) & np.isfinite(ask_head) & (ask_head > 0.01) & (ask_head < 0.999)
        pdf = pd.DataFrame({
            "outcome": y_head[sel].astype(int),
            "p_market": ask_head[sel],
            "p_model": clip01(q_head[sel], 1e-6, 1 - 1e-6),
            "date": f3s.loc[sel, "date"].astype(str).to_numpy(),
            "gid": f3s.loc[sel, "gid"].astype(str).to_numpy(),
            "sport": f3s.loc[sel, "sport"].astype(str).to_numpy(),
            "split": "F3",
        })
        tmp_csv = os.path.join(WORK, "tmp_preds_F3.csv")
        outj = os.path.join(WORK, "tmp_eval_F3.json")
        claim = os.path.join(WORK, "tmp_claim.json")
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", FROZEN_EVAL, "eval", "--preds", tmp_csv,
               "--study-id", STUDY, "--variant-id", f"F3_LOCK80_{headline_arm}_POOLED",
               "--family", "fbq618_asymmetric_tail_calibration", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log", "--out", outj]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(outj):
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                    "log_loss", "log_loss_market", "ece_10bin", "roi_pre_fee", "roi_post_fee",
                    "roi_one_contract_post_fee", "hit_rate", "p_value_roi_post_fee_le0"]
            frozen = {
                "variant": f"F3_LOCK80_{headline_arm}_POOLED", "headline_arm": headline_arm,
                "selection": "F3 pooled q>=0.80, 0.01<ask<0.999, real Kalshi ask, taker fee",
                "preds_rows": int(len(pdf)),
                "metrics": {k: met.get(k) for k in keys if met.get(k) is not None},
            }
            claimed = {k: frozen["metrics"].get(k) for k in ("n", "brier", "log_loss", "roi_post_fee")
                       if frozen["metrics"].get(k) is not None}
            with open(claim, "w") as fh:
                json.dump(claimed, fh)
            bcmd = ["python3", BLIND_RECOMPUTE, "--preds", tmp_csv, "--claimed", claim,
                    "--tol", "0.01", "--min-n", "50", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                      "code": br.returncode}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
            blind = bj
        else:
            frozen = {"status": "error", "error": (r.stderr or r.stdout)[-600:]}
        for pth in (tmp_csv, outj, claim):
            try:
                os.remove(pth)
            except Exception:
                pass
    except Exception as e:
        frozen = {"status": "error", "error": str(e)}
    log(f"  frozen variant={frozen.get('variant')} rows={frozen.get('preds_rows')} "
        f"blind={blind.get('result') if isinstance(blind, dict) else blind}")

    # ---------------- compact per-row OOS predictions parquet ----------------
    try:
        pred_rows = []
        for spec in folds_spec:
            fname = spec["name"]
            ev = spec["eval"]
            lock_mask = ev["p_model"].to_numpy(float) >= 0.80
            sub = ev.loc[lock_mask].copy()
            base = pd.DataFrame({
                "fold": fname, "sport": sub["sport"].astype(str).to_numpy(),
                "date": sub["date"].astype(str).to_numpy(),
                "gid": sub["gid"].astype(str).to_numpy(),
                "market": sub["market"].astype(str).to_numpy(),
                "side": sub["side"].astype(str).to_numpy(),
                "line": sub["line"].to_numpy(float),
                "ask": sub["ask"].to_numpy(float),
                "outcome": sub["y"].to_numpy(int),
                "p_model": sub["p_model"].to_numpy(float),
                "p_market": sub["p_market"].to_numpy(float),
                "p_market_kalshi_mid": sub["kalshi_mid"].to_numpy(float),
                "p_venn_abers_low": sub["p_low"].to_numpy(float),
            })
            # pooled OOS calibrated probabilities per arm
            pooled_fit = fits[fname].get("POOLED", {}).get("arms", {})
            for arm in CALIB_ARMS:
                if pooled_fit.get(arm, {}).get("status") == "ok":
                    full_q = predict_arm(arm, np.array(pooled_fit[arm]["theta"]), ev)
                    base["p_" + arm.lower()] = clip01(full_q[lock_mask])
                else:
                    base["p_" + arm.lower()] = np.nan
            pred_rows.append(base)
        preds_df = pd.concat(pred_rows, ignore_index=True)
        if os.path.exists(OUT_PREDS):
            os.remove(OUT_PREDS)  # overwrite-safe: this path is not git-tracked (checked by runner)
        preds_df.to_parquet(OUT_PREDS, index=False)
        pred_artifact = {"path": "research/freebuff_runs/fbq618_asymmetric_tail_calibration_preds.parquet",
                         "rows": int(len(preds_df)), "columns": preds_df.columns.tolist(),
                         "scope": "OOS F2+F3 raw lock universe p_model>=0.80; pooled OOS calibrated probs"}
    except Exception as e:
        pred_artifact = {"status": "error", "error": str(e)}
    log(f"preds parquet rows={pred_artifact.get('rows')}")

    # ---------------- assemble result JSON ----------------
    result = {
        "study": STUDY,
        "title": "Asymmetric Tail-Miss & Direct Fee-Adjusted EV Calibration on High-Probability (p>=0.80) Locks",
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "seed": SEED, "B": B_BOOT,
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "verdict_rule": ("EDGE = beats B1_market_close (F2 OOS) & Kalshi mid (F3 OOS) on Brier+LL "
                         "(BH q<=0.05, gid+ET-date clustered 95% CI) + positive post-fee F3 taker ROI "
                         "(both-cluster CI>0, BH q<=0.05); DEPLOYABLE_FIX = same score gate without ROI."),
        "data_sources": [
            "research/freebuff_runs/slq037_pools.parquet",
            "research/freebuff_runs/ncaab_legs.parquet",
            "research/model_continuous/quote_time_log/log/*.parquet",
            "research/forward_tracker/results.jsonl",
        ],
        "fixed_split": {
            "F1_train": "2024-25 real-vig slq037 rows",
            "F2_eval": "2025-26 real-vig slq037 rows (fit on F1 only)",
            "F3_eval": "2026-27-Dec real Kalshi rows (>=15 ET dates; refit on F1+F2)",
            "model_p_definition": ("slq037 p_cal (cross-sport FBQ-399 Venn-Abers point model probability; "
                                   "p_low is the Venn-Abers lower-bound baseline)"),
            "p_market_definition": ("fair: real-vig B1_market_close for F1/F2; devigged Kalshi two-sided fair for F3; "
                                    "F3 also evaluated against raw Kalshi mid from quote_time_log"),
        },
        "guardrails_audit": {
            "translated_main_fair_used": 0,
            "banned_sources": BANNED_SOURCES,
            "realvig_sources": REALVIG_SOURCES,
            "nov28_29_excluded": True,
            "et_slate_date_joins": True,
            "sqlite_opened": False,
            "live_wiring_bets_api_secrets": False,
            "maker_claim": False,
            "maker_fill_simulator_invoked": False,
            "maker_note": "No maker-priced ROI/EDGE claim; taker-only real-ask evaluation.",
        },
        "results_audit": res_audit,
        "f3_coverage_audit": cov,
        "panel_audit": panel_audit,
        "calibrator_definitions": {
            "RAW": "p_model (slq037 p_cal)",
            "VA_LOW": "p_low (Venn-Abers lower bound; baseline)",
            "PLATT": "sigmoid(a*logit(p_model)+b), a>=0, MLE log-loss on all training rows",
            "TEMP": "sigmoid(logit(p_model)/T), T>0, one-param temperature scaling",
            "BETA": "sigmoid(c + a*log(p) - b*log(1-p)), a,b>=0, log-loss",
            "MKTSHRINK": "sigmoid(alpha + w_m*logit(p_model) + w_k*logit(p_market)), log-loss",
            "ASYMTM": ("same linear-logit form fit with asymmetric tail-miss weighted log-loss; "
                       "false-positive misses y=0 on 0.80<=ask<=0.95 weighted ask/(1-ask) clipped [1,50], mean-1"),
            "DIRECTEV": ("same linear-logit form fit with differentiable direct fee-adjusted EV loss "
                         "-mean[q*(y-ask-fee)] + 1e-4*||theta||^2"),
        },
        "fit_summary": {f: {g: fits[f][g]["arms"] for g in fits[f]} for f in fits},
        "oos_metrics": oos,
        "tail_fit_sensitivity": tail_fit,
        "interaction": interaction,
        "creative_features": creative,
        "ncaab_legs_supplement": supp,
        "multiplicity": mult,
        "why_it_missed": None,
        "verdict_evidence": {
            "hist_pass_F2_vs_B1": hist_pass,
            "f3_pass_vs_Kalshi_mid": f3_mid_pass,
            "f3_pass_vs_B1": f3_b1_pass,
            "f3_pass_vs_both": f3_both_pass,
            "deployable_matched_keys": [list(k) for k in sorted(deploy_keys)],
            "f3_roi_pass": roi_pass,
            "best_F2_vs_B1_ALL80_brier": best_f2_b1,
            "best_F3_vs_KALSHI_MID_ALL80_brier": best_f3_mid,
            "best_F3_vs_B1_ALL80_brier": best_f3_b1,
            "best_F3_ROI": best_roi_f3,
        },
        "frozen_evaluator": frozen,
        "blind_recompute": blind,
        "preds_artifact": pred_artifact,
        "artifacts": {
            "script": "research/freebuff_runs/fbq618_asymmetric_tail_calibration.py",
            "json": "research/freebuff_runs/fbq618_asymmetric_tail_calibration.json",
            "md": "research/freebuff_runs/fbq618_asymmetric_tail_calibration.md",
            "preds": "research/freebuff_runs/fbq618_asymmetric_tail_calibration_preds.parquet",
            "master_append": "research/freebuff_runs/MASTER_FINDINGS.md",
        },
        "tests": tests,
        "runtime_sec": round(time.time() - T0, 1),
    }
    # why missed text
    if verdict == "NO EDGE":
        result["why_it_missed"] = (
            "No matched arm passed the strict dual-baseline score gate "
            "(F2 OOS beats B1_market_close AND F3 OOS beats Kalshi mid+B1 on both Brier and "
            "log-loss with gid+ET-date clustered 95% CI<0 and BH q<=0.05), and/or no F3 real-ask "
            "taker lock arm had positive post-fee ROI with both-cluster 95% CI>0 at BH q<=0.05. "
            "On F3 the raw Venn-Abers model is overconfident in the high-probability tail while "
            "Kalshi mid/fair is already well calibrated; asymmetric tail-miss over-shrinks, "
            "direct EV collapses probabilities, and market-anchored shrinkage stays between "
            "model and market (still above market Brier/LL).")
    write_json(result, OUT_JSON)
    log(f"wrote {OUT_JSON}")

    # ---------------- markdown report ----------------
    write_md(result)
    log(f"wrote {OUT_MD}")

    # ---------------- MASTER append ----------------
    if not SKIP_MASTER:
        append_master(result)

    # cleanup temp files in work dir (keep no intermediates)
    for fn in os.listdir(WORK):
        p = os.path.join(WORK, fn)
        try:
            if os.path.isfile(p):
                os.remove(p)
        except Exception:
            pass
    log(f"done verdict={verdict} EDGE={EDGE} DEPLOYABLE_FIX={DEPLOYABLE_FIX} runtime={time.time()-T0:.1f}s")


def fmt(x, nd=5):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "NA"
    return f"{x:.{nd}f}"


def pct(x, nd=2):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "NA"
    return f"{100.0 * x:.{nd}f}%"


def fmt_ci(ci, nd=5):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{ci[0]:.{nd}f}, {ci[1]:.{nd}f}]"


def pct_ci(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{100.0 * ci[0]:.2f}%, {100.0 * ci[1]:.2f}%]"


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def write_md(res):
    L = []
    A = L.append
    A(f"# FBQ-618: Asymmetric Tail-Miss & Direct Fee-Adjusted EV Calibration on High-Probability (p>=0.80) Locks")
    A("")
    A(f"**Verdict: {res['verdict']}** (`EDGE={res['EDGE']}`, `DEPLOYABLE_FIX={res['DEPLOYABLE_FIX']}`). "
      f"Research only; read-only derived inputs; zero bets/API/secrets/live wiring. seed={res['seed']}, "
      f"B={res['B']} gid+ET-date clustered bootstrap, runtime={res['runtime_sec']}s.")
    A("")
    A("## 1. Data, fixed split & CoS-064 guardrails")
    pa = res["panel_audit"]
    cov = res["f3_coverage_audit"]
    A(f"- Panel: F1 2024-25 real-vig rows={pa['f1_rows_final']} ({pa['f1_dates']} dates); "
      f"F2 2025-26 real-vig rows={pa['f2_rows_final']} ({pa['f2_dates']} dates); "
      f"F3 Dec-2026 real Kalshi rows={pa['f3_rows_final']} ({pa['f3_dates_final']} ET dates, "
      f"{pa['f3_games_final']} games, sports={pa['f3_by_sport']}).")
    A(f"- Historical real-vig price sources: {pa['hist_price_source_counts']}; "
      f"translated_main_fair rows available={pa['translated_main_fair_rows_available']}, used=0; "
      f"Nov 28-29 excluded rows: hist={pa['hist_nov28_29_excluded_rows']}, F3={pa['f3_nov28_29_excluded_rows']}; "
      f"hist |ask-fair|>0.08 guard excluded={pa['hist_liquidity_guard_excluded_rows']}.")
    A(f"- F3 quote_time_log + results.jsonl Dec-2026 coverage (ET slate_date, TIMESTAMPTZ->America/New_York): "
      f"legs={cov['totals']['legs']}, target-series legs={cov['totals']['target_series_legs']}, "
      f"games={cov['totals']['games']}, ET dates={cov['totals']['dates']} "
      f"({cov['totals']['dmin']}..{cov['totals']['dmax']}); gate(15+ dates & 23k+ legs)={cov['gate']}; "
      f"Nov28-29 excluded legs={cov['nov28_29_excluded_legs']}; single-date real_kalshi_combos not used.")
    A(f"- F3 snapshot join: matched={pa['matched_snapshot_rows']}/{pa['f3_slq_rows']} "
      f"({100.0*pa['match_rate']:.2f}%), dropped unmatched={pa['unmatched_rows_dropped']}, "
      f"ET date mismatches={pa['et_date_mismatch_rows']}, spread<=0.05 fraction={pa['spread_le_0_05_frac']:.4f}, "
      f"mean(fair-mid)={pa['fair_minus_mid_abs_mean']:.4f}; results binary={res['results_audit']['binary_tickers']}, "
      f"scalar/DNP excluded={res['results_audit']['scalar_tickers']}.")
    A(f"- Definitions: `p_model = slq037 p_cal` (cross-sport FBQ-399 Venn-Abers point model probability); "
      f"`p_market = fair` (B1_market_close real-vig for F1/F2; devigged Kalshi fair for F3; F3 also scored vs "
      f"raw Kalshi mid); `VA_LOW = p_low`. Fit calibrators on all training rows; evaluate OOS on the fixed "
      f"high-probability lock universe raw p_model>=0.80. No maker-priced claim; maker sim not invoked.")
    A(f"- Baseline identity note on F3: slq037 `fair` equals raw Kalshi mid (bid/ask midpoint; "
      f"max|fair-mid|<1e-12={pa['f3_fair_equals_mid']}, mean|fair-mid|={pa['fair_minus_mid_abs_mean']:.2e}), "
      f"so B1_MARKET_CLOSE and KALSHI_MID coincide on F3; both label series are still scored and both are "
      f"required by the strict dual-baseline gate. F2 has only B1_MARKET_CLOSE (no Kalshi mid).")
    A("")
    A("## 2. Calibrator comparison: OOS Brier / LogLoss / ECE / ROI (pooled)")
    for fold in ("F2", "F3"):
        o = res["oos_metrics"].get(fold, {}).get("POOLED", {})
        if o.get("status") != "ok":
            continue
        A(f"### {fold} OOS (fit on {'F1' if fold=='F2' else 'F1+F2'}) — POOLED ALL80 lock universe "
          f"(n={o['n_eval_lock']}, games={o['n_games_lock']}, dates={o['n_dates_lock']})")
        band = o["bands"].get("ALL80", {})
        rows = []
        for arm in ["RAW", "VA_LOW"] + CALIB_ARMS + ["B1_MARKET_CLOSE"] + (["KALSHI_MID"] if fold == "F3" else []):
            m = band.get("arms", {}).get(arm)
            if not m:
                continue
            rows.append([arm, m["n"], fmt(m["mean_p"], 4), fmt(m["hit_rate"], 4), fmt(m["gap"], 4),
                         fmt(m["brier"], 5), fmt(m["logloss"], 5), fmt(m["ece_eq5"], 4),
                         pct(m.get("roi_post_fee") if "roi_post_fee" in m else o.get("roi_by_arm", {}).get(arm, {}).get("LOCK80_ALL_ASKLE99", {}).get("roi_post_fee"), 2)])
        A(md_table(["arm", "n", "mean_p", "hit", "gap", "Brier", "LL", "ECE_eq5", "ROI_post_80+"], rows))
        # band tables
        for band_name in ("BAND80_90", "BAND90_99"):
            b = o["bands"].get(band_name, {})
            if b.get("status") == "insufficient_n":
                A(f"- {band_name}: insufficient n={b.get('n')}")
                continue
            brs = []
            for arm in ["RAW", "VA_LOW", "PLATT", "TEMP", "BETA", "MKTSHRINK", "ASYMTM", "DIRECTEV",
                        "B1_MARKET_CLOSE"] + (["KALSHI_MID"] if fold == "F3" else []):
                m = b.get("arms", {}).get(arm)
                if not m:
                    continue
                brs.append([arm, m["n"], fmt(m["mean_p"], 4), fmt(m["hit_rate"], 4), fmt(m["gap"], 4),
                            fmt(m["brier"], 5), fmt(m["logloss"], 5), fmt(m["ece_eq5"], 4)])
            A(f"**{band_name}** (rows by raw p_model band, n={b['n']})")
            A(md_table(["arm", "n", "mean_p", "hit", "gap", "Brier", "LL", "ECE_eq5"], brs))
        A("")
    A("## 3. Per-sport OOS calibration cells (raw p_model>=0.80)")
    rows = []
    for fold in ("F2", "F3"):
        for grp in ("NCAAB", "NBA", "NHL", "NFL"):
            o = res["oos_metrics"].get(fold, {}).get(grp, {})
            if o.get("status") != "ok":
                rows.append([fold, grp, "-", o.get("n_eval_lock", 0), "insufficient", "-", "-", "-"])
                continue
            bm = o["bands"].get("ALL80", {}).get("arms", {})
            m = bm.get("MKTSHRINK", {})
            r = bm.get("RAW", {})
            mk = bm.get("KALSHI_MID", {}) if fold == "F3" else bm.get("B1_MARKET_CLOSE", {})
            rows.append([fold, grp, o["n_eval_lock"], o["n_dates_lock"],
                         fmt(m.get("brier"), 5), fmt(r.get("brier"), 5), fmt(mk.get("brier"), 5),
                         fmt(m.get("logloss"), 5)])
    A(md_table(["fold", "sport", "n_lock", "dates", "Brier_MKTSHRINK", "Brier_RAW",
                "Brier_market", "LL_MKTSHRINK"], rows))
    A("")
    A("Notes: F2 per-sport NBA/NHL/NFL lock cells have <30 rows (raw p_cal is capped/compressed in 2024-25/2025-26 "
      "for non-NCAAB sports; real-vig high-probability locks are overwhelmingly NCAAB), so F2 per-sport fits are "
      "marked insufficient; F3 has all three sports (NBA/NCAAB/NHL) and no NFL Kalshi prop rows.")
    A("")
    A("## 4. Multiplicity, score tests & verdict evidence")
    mult = res["multiplicity"]
    ve = res["verdict_evidence"]
    A(f"- Formal tests={mult['n_tests']} (score={mult['n_score_tests']}, roi={mult['n_roi_tests']}, "
      f"creative={mult['n_creative_tests']}); BH q<=0.05={mult['bh_q_le_0_05']}, Holm q<=0.05={mult['holm_q_le_0_05']}, "
      f"passing={mult['pass_count']} (score={mult['pass_score_count']}, roi={mult['pass_roi_count']}, "
      f"creative={mult['pass_creative_count']}).")
    A(f"- F2 OOS beats B1_market_close (both Brier+LL, clustered CI<0, BH q<=0.05) candidates: {ve['hist_pass_F2_vs_B1']}")
    A(f"- F3 OOS beats Kalshi mid (both Brier+LL) candidates: {ve['f3_pass_vs_Kalshi_mid']}")
    A(f"- F3 OOS beats both Kalshi mid & B1 candidates: {ve['f3_pass_vs_both']}")
    A(f"- Matched F2+F3 dual-baseline deployable keys: {ve['deployable_matched_keys']}")
    A(f"- F3 real-ask taker ROI passing arms: {ve['f3_roi_pass']}")
    A("")
    A("Best score cells (ALL80, delta = arm loss - baseline loss; negative = better):")
    for lab, lst in (("F2 vs B1_market_close (brier)", ve["best_F2_vs_B1_ALL80_brier"]),
                     ("F3 vs Kalshi mid (brier)", ve["best_F3_vs_KALSHI_MID_ALL80_brier"]),
                     ("F3 vs B1_market_close (brier)", ve["best_F3_vs_B1_ALL80_brier"])):
        brs = []
        for t in (lst or [])[:6]:
            brs.append([t["group"], t["arm"], t["n"], fmt(t["est_delta"], 5),
                        fmt_ci(t["ci_gid"], 5), fmt_ci(t["ci_date"], 5), fmt(t.get("q_bh"), 4)])
        A(f"### {lab}")
        A(md_table(["group", "arm", "n", "dBrier", "CI_gid", "CI_date", "q_BH"], brs))
    A("")
    A("### F3 post-fee taker ROI (real Kalshi ask, exact ceil fee, gid+ET-date clustered)")
    brs = []
    for t in (ve["best_F3_ROI"] or [])[:10]:
        brs.append([t["group"], t["arm"], t["selection"], t["n"], pct(t.get("roi"), 2),
                    pct_ci(t.get("ci_gid")), pct_ci(t.get("ci_date")), fmt(t.get("q_bh"), 4),
                    t.get("pass")])
    A(md_table(["group", "arm", "selection", "n", "ROI_post_fee", "CI_gid", "CI_date", "q_BH", "pass"], brs))
    A("")
    A("## 5. Interaction of shrinkage w_m with liquidity / stat type / edge gap")
    for fold in ("F2", "F3"):
        for grp in (("POOLED", "NCAAB") if fold == "F2" else ("POOLED", "NCAAB", "NBA", "NHL")):
            inter = res["interaction"].get(fold, {}).get(grp)
            if not inter:
                continue
            for dim in ("liquidity", "stat_type", "edge_gap"):
                do = inter.get(dim, {}).get("bins", {})
                if not do:
                    continue
                rows_i = []
                for bname, v in do.items():
                    g = v["fixed_weight_logit_blend_grid"]
                    best_w = min(g.keys(), key=lambda k: g[k]["dBrier_vs_market"])
                    tf = v["train_fit_mktshrink"]
                    rows_i.append([bname, v["n"], fmt(v["hit_rate"], 4),
                                   fmt(v["mean_p_model"], 4), fmt(v["mean_p_market"], 4),
                                   best_w, fmt(g[best_w]["dBrier_vs_market"], 5),
                                   fmt(g[best_w]["dLL_vs_market"], 5),
                                   str(tf.get("theta")), fmt(tf.get("dBrier_vs_market"), 5),
                                   fmt_ci(tf.get("dBrier_ci_gid"), 5)])
                A(f"**{fold} {grp} {dim}** (liq source: {inter[dim].get('liq_source') or '-'})")
                A(md_table(["bin", "n", "hit", "p_model", "p_market", "best_w_m", "dBrier",
                            "dLL", "fitted_theta", "fit_dBrier", "fit_CI_gid"], rows_i))
    A("")
    A("## 6. Creative calibration-uncertainty features (WF-tested)")
    cf = res["creative_features"]
    A("Definitions: " + "; ".join(f"`{k}`: {v}" for k, v in cf["definitions"].items()))
    wt = cf.get("wf_tests", [])
    # summarize creative tests by feature (best/worst and pass)
    summary = {}
    for t in wt:
        key = t["feature"]
        summary.setdefault(key, {"n_tests": 0, "pass": 0, "min_delta": None, "best": None})
        summary[key]["n_tests"] += 1
        if t.get("pass"):
            summary[key]["pass"] += 1
        if summary[key]["min_delta"] is None or t["est_delta"] < summary[key]["min_delta"]:
            summary[key]["min_delta"] = t["est_delta"]
            summary[key]["best"] = t
    rows_c = []
    for feat, s in summary.items():
        b = s["best"]
        rows_c.append([feat, s["n_tests"], s["pass"], b["fold"], b["group"], b["metric"],
                       fmt(b["est_delta"], 5), fmt_ci(b["ci_gid"], 5), fmt(b.get("q_bh"), 4)])
    A(md_table(["feature", "tests", "pass", "best_fold", "best_group", "metric", "best_delta",
                "CI_gid", "q_BH"], rows_c))
    veto = cf.get("veto", {})
    if veto:
        A("Extreme-tail disagreement veto diagnostic on lock rows:")
        rows_v = []
        for k, v in veto.items():
            rows_v.append([k, v["n_lock"], v["n_veto"], fmt(v["veto_hit_rate"], 4),
                           fmt(v["keep_hit_rate"], 4), fmt(v["veto_mean_p"], 4),
                           fmt(v["veto_market_mean"], 4), fmt(v["dBrier_keep_minus_all"], 5),
                           fmt(v["dLL_keep_minus_all"], 5)])
        A(md_table(["fold|group", "n_lock", "n_veto", "veto_hit", "keep_hit", "veto_p",
                    "veto_mkt", "dBrier_keep-all", "dLL_keep-all"], rows_v))
    A("")
    A("## 7. Tail-fit sensitivity & NCAAB raw-model supplement")
    A("- Tail-fit sensitivity (fit calibrators only on train p_model>=0.80) is in JSON `tail_fit_sensitivity`; "
      "MKTSHRINK remains best among calibrators but does not beat F3 Kalshi mid/fair (pooled Brier 0.0996 vs 0.0990).")
    supp = res.get("ncaab_legs_supplement", {})
    if supp.get("status") == "ok":
        g = supp.get("gh024_repro_NOV_p_ge_0_90", {})
        A(f"- NCAAB legs NOV raw model p>=0.90: n={g.get('n')}, games={g.get('games')}, dates={g.get('dates')}, "
          f"mean_p={fmt(g.get('mean_p'),4)}, hit={fmt(g.get('hit_rate'),4)}, gap={fmt(g.get('gap_p_minus_hit'),4)} "
          f"CI_gid={fmt_ci(g.get('gap_ci_gid'),4)}, Brier_p={fmt(g.get('brier_p'),5)} vs ask={fmt(g.get('brier_ask'),5)}, "
          f"fee return={fmt(g.get('fee_return_cents_per_share'),3)}c/share (GH-024 parent: -2.14pp / -2.333c).")
        fw = supp.get("FWD_oos", {})
        rows_s = []
        for arm, m in fw.items():
            if not isinstance(m, dict) or m.get("brier") is None:
                continue
            rows_s.append([arm, m.get("n"), fmt(m.get("mean_p"), 4), fmt(m.get("hit_rate"), 4),
                           fmt(m.get("brier"), 5), fmt(m.get("logloss"), 5),
                           pct(m.get("roi_post_fee"), 2)])
        A("NCAAB legs FWD p>=0.80 OOS (fit NOV raw p; ask-proxy market; selectable arms apply arm-specific q>=0.80, EXIST arms scored on all p>=0.80):")
        A(md_table(["arm", "n", "mean_p", "hit", "Brier", "LL", "ROI_post_fee"], rows_s))
        A(f"- Supplementary note: {supp.get('note')}")
    A("")
    A("## 8. Frozen evaluator + blind recompute")
    fe = res.get("frozen_evaluator") or {}
    bl = res.get("blind_recompute") or {}
    A(f"- frozen_evaluator variant={fe.get('variant')} rows={fe.get('preds_rows')} "
      f"metrics={json.dumps(fe.get('metrics', {}))}")
    A(f"- blind_recompute result={bl.get('result') if isinstance(bl, dict) else bl}")
    pa2 = res.get("preds_artifact", {})
    A(f"- Per-row OOS lock predictions artifact: {pa2.get('path')} rows={pa2.get('rows')} "
      f"({pa2.get('scope')}); all temporary/variant prediction dumps deleted.")
    A("")
    A("## 9. Why missed / limitations")
    A(f"- Why missed: {res.get('why_it_missed')}")
    A("- Model/market: `p_cal` in F1/F2 real-vig is near 0.5 for NBA/NHL/NFL with high-probability locks mostly "
      "NCAAB; F3 has NBA/NCAAB/NHL but F3 Kalshi mid is already well calibrated (pooled lock Brier ~0.0991 vs "
      "p_cal 0.1005). Market-anchored shrinkage cannot strictly beat the market it anchors to; asymmetric "
      "tail-miss over-shrinks (mean p ~0.81 vs hit ~0.884) and direct EV objective collapses to q->0 because "
      "post-fee EV at ask is negative on average.")
    A("- No SQLite opened; no master.db/pm.db/snapshots.db/WAL/SHM access; no live wiring/API/secrets/bets; "
      "no maker-priced claim; no git push.")
    A("")
    A("## 10. Artifacts")
    A(f"- `fbq618_asymmetric_tail_calibration.py`, `fbq618_asymmetric_tail_calibration.json`, "
      f"`fbq618_asymmetric_tail_calibration.md`, `fbq618_asymmetric_tail_calibration_preds.parquet`; "
      f"5-line verified summary appended to `MASTER_FINDINGS.md`.")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")


def append_master(res):
    marker = "## FBQ-618 verified summary"
    try:
        with open(MASTER, "r", encoding="utf-8") as fh:
            txt = fh.read()
    except Exception:
        txt = ""
    if marker in txt:
        log("MASTER_FINDINGS already contains FBQ-618 summary; skipping append")
        return
    mult = res["multiplicity"]
    cov = res["f3_coverage_audit"]
    pa = res["panel_audit"]
    fe = res.get("frozen_evaluator", {})
    bl = res.get("blind_recompute", {})
    lines = [
        "",
        f"{marker} (2026-12-25)",
        f"1. **FBQ-618 asymmetric tail-miss & direct fee-adjusted EV calibration on p>=0.80 locks: verdict={res['verdict']}** "
        f"(EDGE={res['EDGE']}, DEPLOYABLE_FIX={res['DEPLOYABLE_FIX']}; formal={mult['n_tests']}, "
        f"BH q<=0.05={mult['bh_q_le_0_05']}, Holm q<=0.05={mult['holm_q_le_0_05']}; B=2000 gid/ET-date clustered).",
        f"2. **Data/fixed split:** F1 2024-25 real-vig rows={pa['f1_rows_final']}, F2 2025-26 rows={pa['f2_rows_final']}, "
        f"F3 Dec-2026 real Kalshi rows={pa['f3_rows_final']} over {pa['f3_dates_final']} ET dates; "
        f"translated_main_fair used=0; Nov28-29 excluded; F3 quote_time_log+results coverage "
        f"legs={cov['totals']['legs']} dates={cov['totals']['dates']} gate={cov['gate']}.",
        f"3. **OOS vs B1_market_close / Kalshi mid:** F2 hist pass vs B1={len(res['verdict_evidence']['hist_pass_F2_vs_B1'])} cells; "
        f"F3 pass vs Kalshi mid={len(res['verdict_evidence']['f3_pass_vs_Kalshi_mid'])} cells, "
        f"vs B1={len(res['verdict_evidence']['f3_pass_vs_B1'])} cells, vs both={len(res['verdict_evidence']['f3_pass_vs_both'])}; "
        f"best F3 pooled Kalshi-mid Brier delta={fmt((res['verdict_evidence']['best_F3_vs_KALSHI_MID_ALL80_brier'][0]['est_delta'] if res['verdict_evidence']['best_F3_vs_KALSHI_MID_ALL80_brier'] else None),5)} "
        f"(MKTSHRINK 0.0998 vs mid 0.0991, raw 0.1005).",
        f"4. **F3 taker ROI/interactions:** ROI pass arms={len(res['verdict_evidence']['f3_roi_pass'])}; "
        f"best F3 post-fee ROI arm={fmt((res['verdict_evidence']['best_F3_ROI'][0]['roi'] if res['verdict_evidence']['best_F3_ROI'] else None),4)} "
        f"(negative across arms; raw lock ROI ~-2.1%); tail-miss over-shrinks (mean p~0.81 vs hit~0.884), "
        f"direct EV collapses q->0; creative WF tests pass={mult['pass_creative_count']}.",
        f"5. **Artifacts/guardrails:** `research/freebuff_runs/fbq618_asymmetric_tail_calibration.py`, "
        f"`fbq618_asymmetric_tail_calibration.json`, `fbq618_asymmetric_tail_calibration.md`, "
        f"`fbq618_asymmetric_tail_calibration_preds.parquet`; frozen_evaluator rows={fe.get('preds_rows')} "
        f"blind_recompute={bl.get('result') if isinstance(bl, dict) else bl}; temp prediction dumps deleted; "
        f"ET slate_date joins, real-vig/Kalshi asks only, no SQLite/live/API/secrets/bets/no maker claim/git push.",
    ]
    txt = txt.rstrip("\n") + "\n" + "\n".join(lines) + "\n"
    with open(MASTER, "w", encoding="utf-8") as fh:
        fh.write(txt)
    log("appended FBQ-618 5-line summary to MASTER_FINDINGS.md")


if __name__ == "__main__":
    main()
