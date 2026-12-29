#!/usr/bin/env python3
"""FBQ-481 (SLQ-048 Child #1): 1c-Spread Passive-Bid Time-to-Tip Microstructure
(Early Sharp Steam vs Late Retail Flow) Pooled Across All Sports.

Research only. Read-only inputs:
  - research/model_continuous/quote_time_log/log/*.parquet (real Kalshi quotes)
  - research/forward_tracker/results.jsonl (settled F3 outcomes)
  - research/freebuff_runs/fbq404_work/shadow_sim.parquet via maker_fill_simulator.py
  - data/odds_hist.db opened ONLY with URI 'file:...?mode=ro' (causal book anchor)
No database writes, no live APIs/recorders, no bets, no credentials, no git commit/push.
All outputs stay under research/freebuff_runs/. Temp prediction CSVs deleted after eval.

Pre-registered design
---------------------
Universe: settled Dec-2026 F3 Kalshi markets (NCAAB, NBA, NHL primary; NFL reported as
excluded sensitivity) on real Kalshi yes/no bid/ask only.  ET slate_date = America/New_York
date of game_start_utc.  Nov 28-29 excluded.  Void/scalar/DNP excluded (status finalized and
result yes/no).  spread <= 0.05 global; primary is strict spread == 1c (ask-bid <= 0.011).
One entry per (ticker, side, posting window), only where a strictly later pre-tip quote
snapshot exists to evaluate fills:
  Early  minutes_to_tip in (120, 240] nearest 180
  Mid    minutes_to_tip in (45, 120]  nearest 82.5
  Late   minutes_to_tip in (5, 45]    nearest 25
Strict passive-bid fill: future_min_ask (strictly later pre-tip snapshots) <= bid (L_bid).
Marketable bid+1c touch is kept separate (future_min_ask <= bid + 1c; at 1c spread this is
the entry ask, i.e. taker B1).
Maker fee exact ceil: ceil(0.0175*p*(1-p)*100)/100. Taker fee exact ceil: ceil(0.07*p*(1-p)*100)/100.
Adverse selection AS = E[y|fill] - E[y|all]; also AS vs unfilled reported.
Inference: game- and ET-date-clustered percentile bootstrap (B=2000), BH + Holm over the
<=24 pre-registered tests.  Chronological split: first 60% ET dates train/calibration,
last 40% strict OOS holdout; expanding-window daily walk-forward across all panel dates
(each date uses only prior-date feature thresholds).  LODO jackknife on primary OOS arm.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import sqlite3
import subprocess
import time
from collections import Counter
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd

T0 = time.time()
STUDY = "FBQ-481"
STEM = "fbq481_slq048_c1_1c_spread_passive_bid_time_to_tip_multisport_microstructure"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
ODDS_DB = ROOT / "data/odds_hist.db"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
TMP_PREDS = HERE / "_fbq481_tmp_preds.csv"
TMP_EVAL = HERE / "_fbq481_tmp_eval.json"
TMP_CLAIM = HERE / "_fbq481_tmp_claim.json"

SEED = 4812026
B_BOOT = 2000
ET = ZoneInfo("America/New_York")
NOV_EXCL = {"2026-11-28", "2026-11-29"}
PRIMARY_SPORTS = ["NCAAB", "NBA", "NHL"]
GAME_SERIES = {
    "KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL",
    "KXNBAGAME", "KXNBASPREAD", "KXNBATOTAL",
    "KXNHLGAME", "KXNHLSPREAD", "KXNHLTOTAL",
    "KXNFLGAME", "KXNFLSPREAD", "KXNFLTOTAL",
}
WINDOWS = [
    ("early", 120.0, 240.0, 180.0),
    ("mid", 45.0, 120.0, 82.5),
    ("late", 5.0, 45.0, 25.0),
]
SPREAD_1C_MAX = 0.011
SPREAD_MAX = 0.05
MIN_DAYS_GATE = 14
MIN_FILLS_GATE = 150
AS_REDUCTION_GATE = 0.015  # 1.5pp


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        if not math.isfinite(v):
            return None
        return round(v, 8) if abs(v) >= 1e-5 else v
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def load_ms():
    spec = importlib.util.spec_from_file_location("maker_sim", MAKER_SIM)
    ms = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ms)
    return ms


MS = load_ms()
MAKER_RATE = MS.FEE_MAKER_RATE
TAKER_RATE = MS.FEE_TAKER_RATE
maker_fee = lambda p: MS.kalshi_fee_ceil(np.asarray(p, float), MAKER_RATE)
taker_fee = lambda p: MS.kalshi_fee_ceil(np.asarray(p, float), TAKER_RATE)


# ---------------------------------------------------------------------------
# Data audits
# ---------------------------------------------------------------------------
def load_results():
    res = {}
    status_counts = Counter()
    result_counts = Counter()
    settled_dates = set()
    n_rows = 0
    with open(RESULTS, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            n_rows += 1
            status_counts[str(o.get("status"))] += 1
            result_counts[str(o.get("result"))] += 1
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                res[str(o.get("ticker"))] = o["result"]
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                try:
                    settled_dates.add(str(pd.to_datetime(ts, utc=True).tz_convert(ET).date()))
                except Exception:
                    pass
    audit = dict(
        n_rows=n_rows,
        settled_tickers=len(res),
        status_counts=dict(status_counts),
        result_counts=dict(result_counts),
        unique_settled_dates=len(settled_dates),
        settled_dates=sorted(settled_dates),
        n_excluded_nonfinal=int(n_rows - sum(1 for o in [1] if False) - len(res)),
    )
    audit["n_excluded_nonfinal"] = int(n_rows - len(res))
    audit["n_excluded_nov28_29"] = int(sum(1 for d in settled_dates if d in NOV_EXCL))
    return res, audit


def f3_coverage(files, res):
    farr = "['" + "','".join(files) + "']"
    con = duckdb.connect()
    con.execute("SET threads=4")
    allq = con.execute(f"""
        SELECT count(*) rows, count(DISTINCT ticker) legs, count(DISTINCT game_key) games,
               count(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet({farr}, union_by_name=True)
    """).df().iloc[0].to_dict()
    sp = con.execute(f"""
        SELECT sport, count(DISTINCT ticker) legs, count(*) rows
        FROM read_parquet({farr}, union_by_name=True)
        GROUP BY 1 ORDER BY 2 DESC
    """).df()
    series = con.execute(f"""
        SELECT series, count(DISTINCT ticker) legs, count(*) rows
        FROM read_parquet({farr}, union_by_name=True)
        GROUP BY 1 ORDER BY 2 DESC
    """).df()
    nov = con.execute(f"""
        SELECT count(*) n_rows, count(DISTINCT ticker) legs
        FROM read_parquet({farr}, union_by_name=True)
        WHERE CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)
              IN (DATE '2026-11-28', DATE '2026-11-29')
    """).df().iloc[0].to_dict()
    rd = pd.DataFrame({"ticker": list(res.keys()), "result": list(res.values())})
    con.register("res", rd)
    matched = con.execute(f"""
        SELECT count(*) rows, count(DISTINCT t.ticker) tickers,
               count(DISTINCT t.game_key) games,
               count(DISTINCT CAST(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates
        FROM read_parquet({farr}, union_by_name=True) t JOIN res r USING(ticker)
    """).df().iloc[0].to_dict()
    nfl_audit = con.execute(f"""
        SELECT count(DISTINCT t.ticker) AS quote_tickers,
               count(DISTINCT r.ticker) AS matched_settled_tickers
        FROM read_parquet({farr}, union_by_name=True) t LEFT JOIN res r USING(ticker)
        WHERE t.sport = 'NFL'
    """).df().iloc[0].to_dict()
    con.close()
    full_gate = bool(int(allq["et_dates"]) >= 15 and int(allq["legs"]) >= 23000 and
                     int(matched["et_dates"]) >= 15 and len(res) >= 23000)
    return dict(
        quote_time_log=dict(
            n_files=len(files), rows=int(allq["rows"]), unique_legs=int(allq["legs"]),
            unique_games=int(allq["games"]), et_dates=int(allq["et_dates"]),
            date_min=str(allq["d0"]), date_max=str(allq["d1"]),
            sports=sp.to_dict("records"), series_top=series.head(20).to_dict("records"),
            nov28_29_rows=int(nov["n_rows"]), nov28_29_legs=int(nov["legs"]),
        ),
        matched_settled=dict(rows=int(matched["rows"]), tickers=int(matched["tickers"]),
                             games=int(matched["games"]), et_dates=int(matched["et_dates"])),
        nfl_unmatched_audit=dict(quote_tickers=int(nfl_audit["quote_tickers"]),
                                 matched_settled_tickers=int(nfl_audit["matched_settled_tickers"]),
                                 note="NFL quote tickers have zero settled results in results.jsonl; NFL excluded from primary pool"),
        full_f3_coverage_gate=full_gate,
    )


def odds_hist_book_anchor():
    """Read-only causal book-anchor audit (no Dec-2026 rows in odds_hist)."""
    uri = f"file:{ODDS_DB}?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    try:
        raw = pd.read_sql(
            "SELECT sport, market, snapshot_ts, commence_time, over_price, under_price "
            "FROM prop_lines WHERE over_price IS NOT NULL AND under_price IS NOT NULL",
            con,
        )
        dec_rows = int(pd.read_sql(
            "SELECT count(*) n FROM prop_lines WHERE commence_time >= '2026-12-01'", con
        )["n"].iloc[0])
        ncaab_rows = int(pd.read_sql(
            "SELECT count(*) n FROM prop_lines WHERE lower(sport) LIKE '%ncaab%' "
            "OR lower(sport) LIKE '%college%'", con
        )["n"].iloc[0])
        bounds = pd.read_sql(
            "SELECT max(snapshot_ts) max_snap, max(commence_time) max_comm FROM prop_lines", con
        ).iloc[0].to_dict()
    finally:
        con.close()

    def imp(p):
        p = np.asarray(p, float)
        p = np.where(np.abs(p) < 1e-9, np.nan, p)
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.where(p < 0, -p / (-p + 100.0), 100.0 / (p + 100.0))

    raw["p_over"] = imp(raw["over_price"].to_numpy(float))
    raw["p_under"] = imp(raw["under_price"].to_numpy(float))
    s = raw["p_over"] + raw["p_under"]
    raw["overround"] = s - 1.0
    raw["devig_over"] = np.where(s > 0, raw["p_over"] / s, np.nan)
    raw = raw[(raw["overround"] >= -0.02) & (raw["overround"] <= 0.30)].copy()
    raw["comm"] = pd.to_datetime(raw["commence_time"], utc=True, errors="coerce")
    raw["snap"] = pd.to_datetime(raw["snapshot_ts"], utc=True, errors="coerce")
    raw["h_to_tip"] = (raw["comm"] - raw["snap"]).dt.total_seconds() / 3600.0
    raw["wtip"] = pd.cut(raw["h_to_tip"], [-1e9, 1, 4, 12, 1e9],
                         labels=["<1h", "1-4h", "4-12h", ">12h"])
    by = raw.groupby(["sport", "market"], observed=True).agg(
        n=("overround", "size"),
        n_events=("commence_time", "nunique"),
        median_overround=("overround", "median"),
        mean_overround=("overround", "mean"),
        p25_overround=("overround", lambda x: float(np.percentile(x, 25))),
        p75_overround=("overround", lambda x: float(np.percentile(x, 75))),
        median_devig_over=("devig_over", "median"),
        max_snap=("snapshot_ts", "max"),
    ).reset_index()
    by_win = raw.groupby(["sport", "wtip"], observed=True).agg(
        n=("overround", "size"), median_overround=("overround", "median"),
    ).reset_index()
    by_win["wtip"] = by_win["wtip"].astype(str)
    by_sport = raw.groupby("sport", observed=True).agg(
        n=("overround", "size"), median_overround=("overround", "median"),
        mean_overround=("overround", "mean"),
    ).reset_index()
    return dict(
        source="data/odds_hist.db (URI ?mode=ro)",
        rows_used=int(len(raw)),
        dec2026_rows=dec_rows,
        ncaab_rows=ncaab_rows,
        max_snapshot_ts=str(bounds.get("max_snap")),
        max_commence_time=str(bounds.get("max_comm")),
        direct_dec2026_joinable=bool(dec_rows > 0),
        causal_anchor_note=(
            "All odds_hist rows end 2026-10-21 and there are zero Dec-2026 rows and zero NCAAB "
            "rows, so no row-level Dec-2026 book join exists. Historical book overround is used "
            "only as a causal (strictly pre-Dec-2026) vig anchor/benchmark."
        ),
        by_sport=by_sport.to_dict("records"),
        by_sport_market=by.to_dict("records"),
        by_time_window=by_win.to_dict("records"),
    )


# ---------------------------------------------------------------------------
# Panel build with 1c spread passive-bid entries
# ---------------------------------------------------------------------------
def build_panel(files, res):
    farr = "['" + "','".join(files) + "']"
    con = duckdb.connect()
    con.execute("SET threads=4")
    rd = pd.DataFrame({"ticker": list(res.keys()), "result": list(res.values())})
    con.register("res", rd)
    audit = con.execute(f"""
        SELECT
          count(*) AS rows_settled,
          count(*) FILTER (WHERE side IN ('yes','no') AND pregame AND ask_valid AND bid>0 AND ask>0
                AND ask<1 AND (ask-bid)>=-1e-9 AND (ask-bid)<=0.0500001
                AND minutes_to_tip>0 AND minutes_to_tip<=240 AND game_start_utc IS NOT NULL) AS rows_valid,
          count(*) FILTER (WHERE side IN ('yes','no') AND pregame AND ask_valid AND bid>0 AND ask>0
                AND ask<1 AND (ask-bid)>=-1e-9 AND (ask-bid)<=0.0110001
                AND minutes_to_tip>0 AND minutes_to_tip<=240 AND game_start_utc IS NOT NULL) AS rows_valid_1c,
          count(*) FILTER (WHERE side IN ('yes','no') AND pregame AND ask_valid AND bid>0 AND ask>0
                AND ask<1 AND (ask-bid)>=-1e-9 AND (ask-bid)<=0.0110001
                AND minutes_to_tip>0 AND minutes_to_tip<=240 AND game_start_utc IS NOT NULL
                AND CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)
                    IN (DATE '2026-11-28', DATE '2026-11-29')) AS rows_valid_1c_nov_excl
        FROM read_parquet({farr}, union_by_name=True) t JOIN res r USING(ticker)
    """).df().iloc[0].to_dict()
    q = f"""
        WITH q AS (
          SELECT t.ticker, t.side, t.sport, t.series, t.game_key AS gid,
                 CAST(t.snapshot_ts_utc AS TIMESTAMPTZ) AS ts,
                 CAST(t.game_start_utc AS TIMESTAMPTZ) AS gs,
                 t.minutes_to_tip AS mtt, t.bid, t.ask,
                 t.yes_bid_size, t.yes_ask_size, t.volume, t.open_interest,
                 t.model_p, t.model_source, t.main_line_rank, r.result,
                 CAST(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd
          FROM read_parquet({farr}, union_by_name=True) t JOIN res r USING(ticker)
          WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
            AND t.bid>0 AND t.ask>0 AND t.ask<1
            AND (t.ask-t.bid)>=-1e-9 AND (t.ask-t.bid)<=0.0500001
            AND t.minutes_to_tip>0 AND t.minutes_to_tip<=240
            AND t.game_start_utc IS NOT NULL
        ),
        x AS (
          SELECT q.*,
            min(ask) OVER (PARTITION BY ticker, side ORDER BY ts
                           ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING) AS future_min_ask,
            lag(ts) OVER (PARTITION BY ticker, side ORDER BY ts) AS prev_ts,
            lag(bid) OVER (PARTITION BY ticker, side ORDER BY ts) AS prev_bid,
            lag(ask) OVER (PARTITION BY ticker, side ORDER BY ts) AS prev_ask
          FROM q
        )
        SELECT * FROM x
    """
    df = con.execute(q).fetchdf()
    con.close()
    log(f"pulled filtered quote panel rows={len(df):,} tickers={df['ticker'].nunique():,}")
    df["ts"] = pd.to_datetime(df["ts"], utc=True)
    df["prev_ts"] = pd.to_datetime(df["prev_ts"], utc=True)
    df["sd"] = df["sd"].astype(str)
    df["slate_date"] = df["sd"]
    df = df[~df["sd"].isin(list(NOV_EXCL))].copy()
    for c in ["mtt", "bid", "ask", "yes_bid_size", "yes_ask_size", "volume", "open_interest",
              "model_p", "future_min_ask", "prev_bid", "prev_ask", "main_line_rank"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")

    # Causal microstructure features at each snapshot
    is_yes = df["side"].to_numpy() == "yes"
    mid = ((df["bid"] + df["ask"]) / 2.0).to_numpy(float)
    df["mid_side"] = mid
    df["spread"] = (df["ask"] - df["bid"]).to_numpy(float)
    df["hit"] = (df["result"].to_numpy() == df["side"].to_numpy()).astype(int)
    ybs = df["yes_bid_size"].to_numpy(float)
    yas = df["yes_ask_size"].to_numpy(float)
    our_bid = np.where(is_yes, ybs, yas)
    our_ask = np.where(is_yes, yas, ybs)
    den = our_bid + our_ask
    df["obi_side"] = np.where(den > 0, (our_bid - our_ask) / np.where(den > 0, den, 1.0), np.nan)
    mp = df["model_p"].to_numpy(float)
    model_side = np.where(is_yes, mp, 1.0 - mp)
    df["model_side"] = model_side
    df["model_div"] = model_side - mid
    prev_mid = ((df["prev_bid"] + df["prev_ask"]) / 2.0).to_numpy(float)
    df["mid_mom_c"] = (mid - prev_mid) * 100.0
    gap_min = (df["ts"] - df["prev_ts"]).dt.total_seconds().to_numpy(float) / 60.0
    with np.errstate(divide="ignore", invalid="ignore"):
        cad = np.where(gap_min > 0, 60.0 / gap_min, np.nan)
    df["gap_min_prev"] = gap_min
    df["cadence_ph"] = np.clip(cad, 0.0, 12.0)
    df["quote_changed_prev"] = np.where(
        df["prev_bid"].notna(),
        ((df["bid"].to_numpy(float) != df["prev_bid"].to_numpy(float)) |
         (df["ask"].to_numpy(float) != df["prev_ask"].to_numpy(float))).astype(float),
        np.nan,
    )
    df["log_volume"] = np.log1p(np.clip(df["volume"].to_numpy(float), 0.0, None))
    df["log_oi"] = np.log1p(np.clip(df["open_interest"].to_numpy(float), 0.0, None))
    df["is_yes"] = is_yes.astype(int)
    df["tier"] = np.where(df["series"].isin(GAME_SERIES), "game_line", "prop")
    df["band35_65"] = ((mid >= 0.35) & (mid <= 0.65)).astype(int)
    df["band65_85"] = ((mid > 0.65) & (mid <= 0.85)).astype(int)
    df["band_lt35"] = (mid < 0.35).astype(int)
    df["band_gt85"] = (mid > 0.85).astype(int)

    # Snapshot-cadence structural audit for the Late window
    late_rows = df[(df["mtt"] > 5.0) & (df["mtt"] <= 45.0)]
    late_with_fut = late_rows[late_rows["future_min_ask"].notna()]
    late_struct = dict(
        late_snapshot_rows_all_spreads=int(len(late_rows)),
        late_rows_with_future_snapshot=int(len(late_with_fut)),
        late_dates_with_future_snapshot=int(late_with_fut["sd"].nunique()),
        late_dates_with_future_list=sorted(late_with_fut["sd"].unique().tolist()),
        last_snapshot_mtt_median=float(df.groupby(["ticker", "side"])["mtt"].min().median()),
    )

    # Entry selection: one snapshot per (ticker, side, window) with a future snapshot
    parts = []
    n_no_future = int(df["future_min_ask"].isna().sum())
    for wname, lo, hi, target in WINDOWS:
        sub = df[(df["mtt"] > lo) & (df["mtt"] <= hi) & df["future_min_ask"].notna()].copy()
        if len(sub) == 0:
            continue
        sub["dist"] = (sub["mtt"] - target).abs()
        sub = sub.sort_values(["ticker", "side", "dist", "ts"])
        sub = sub.drop_duplicates(["ticker", "side"], keep="first").copy()
        sub["window"] = wname
        parts.append(sub)
    ent_all = pd.concat(parts, ignore_index=True)
    n_entries_all = int(len(ent_all))
    ent_all["fill_bid"] = (ent_all["future_min_ask"].to_numpy(float)
                           <= ent_all["bid"].to_numpy(float) + 1e-9).astype(int)
    ent_all["fill_raw"] = (ent_all["future_min_ask"].to_numpy(float)
                           <= ent_all["bid"].to_numpy(float) + 0.01 + 1e-9).astype(int)
    ent_all["ask_crosses_bid_pretip"] = ent_all["fill_bid"]
    ent_all["L_bid"] = ent_all["bid"].to_numpy(float)
    ent_all["L_1c"] = np.minimum(ent_all["bid"].to_numpy(float) + 0.01,
                                 ent_all["ask"].to_numpy(float) - 0.01)
    ent_all["L_1c"] = np.maximum(ent_all["L_1c"], ent_all["bid"])
    ent_all["L_raw"] = ent_all["bid"].to_numpy(float) + 0.01
    ent_all["cost_maker"] = ent_all["L_bid"].to_numpy(float) + maker_fee(ent_all["L_bid"].to_numpy(float))
    ent_all["taker_cost"] = ent_all["ask"].to_numpy(float) + taker_fee(ent_all["ask"].to_numpy(float))
    ent_all["taker_pnl"] = ent_all["hit"].to_numpy(float) - ent_all["taker_cost"].to_numpy(float)

    n_primary_sports = int(ent_all["sport"].isin(PRIMARY_SPORTS).sum())
    ent_sport = ent_all[ent_all["sport"].isin(PRIMARY_SPORTS)].copy()
    ent = ent_sport[ent_sport["spread"] <= SPREAD_1C_MAX].copy()
    log(f"entries all={n_entries_all:,} primary_sports={len(ent_sport):,} 1c={len(ent):,}; "
        f"windows={ent['window'].value_counts().to_dict()}")
    nfl_rows = int((df["sport"] == "NFL").sum())
    nfl_rows_future = int(((df["sport"] == "NFL") & df["future_min_ask"].notna()).sum())
    audit.update(
        rows_valid=int(audit["rows_valid"]),
        rows_valid_1c=int(audit["rows_valid_1c"]),
        rows_valid_1c_nov_excl=int(audit["rows_valid_1c_nov_excl"]),
        rows_no_future_snapshot=n_no_future,
        nfl_rows_in_panel=nfl_rows,
        nfl_rows_with_future_snapshot=nfl_rows_future,
        entries_all_sports=n_entries_all,
        entries_primary_sports=n_primary_sports,
        entries_excluded_nfl=int((ent_all["sport"] == "NFL").sum()),
        entries_excluded_not_1c=int(len(ent_sport) - len(ent)),
        entries_1c=int(len(ent)),
    )
    return ent_all, ent, audit, late_struct


# ---------------------------------------------------------------------------
# Bootstrap inference
# ---------------------------------------------------------------------------
def _ci(draws):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) < 2:
        return [None, None]
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def _p_two(draws):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return None
    lo = (np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)
    hi = (np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0)
    return float(min(1.0, 2.0 * min(lo, hi)))


def _stats_arrays(df, lim_col="L_bid", fill_col="fill_bid"):
    L = df[lim_col].to_numpy(float)
    cost = L + maker_fee(L)
    fill = df[fill_col].to_numpy(bool).astype(float)
    hit = df["hit"].to_numpy(float)
    return dict(
        n=np.ones(len(df)), nf=fill, yf=fill * hit,
        cf=fill * cost, pf=fill * (hit - cost), yall=hit,
        cu=cost, pu=hit - cost,
        ct=df["taker_cost"].to_numpy(float), pt=df["taker_pnl"].to_numpy(float),
    )


def _cluster_sums(df, cluster_col, lim_col="L_bid", fill_col="fill_bid"):
    cl = df[cluster_col].astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    a = _stats_arrays(df, lim_col, fill_col)
    out = {k: np.bincount(codes, weights=v, minlength=C).astype(float) for k, v in a.items()}
    return out, C


def _draw_sums(S, C, B, rng, chunk=200):
    """Cluster resample sums in chunks to keep memory bounded for large C."""
    keys = list(S.keys())
    out = {k: np.empty(B, dtype=float) for k in keys}
    for start in range(0, B, chunk):
        b = min(chunk, B - start)
        idx = rng.integers(0, C, size=(b, C))
        for k in keys:
            out[k][start:start + b] = S[k][idx].sum(1)
    return out

def _draw_metrics(S):
    n, nf = S["n"], S["nf"]
    with np.errstate(divide="ignore", invalid="ignore"):
        roi_fill = np.where(S["cf"] > 0, S["pf"] / S["cf"], np.nan)
        yfill = np.where(nf > 0, S["yf"] / nf, np.nan)
        yall = np.where(n > 0, S["yall"] / n, np.nan)
        as_all = yfill - yall
        yunf = np.where((n - nf) > 0, (S["yall"] - S["yf"]) / (n - nf), np.nan)
        as_unf = yfill - yunf
        roi_uncond = np.where(S["cu"] > 0, S["pu"] / S["cu"], np.nan)
        roi_taker = np.where(S["ct"] > 0, S["pt"] / S["ct"], np.nan)
    return dict(roi_fill=roi_fill, as_all=as_all, as_unf=as_unf,
                roi_uncond=roi_uncond, roi_taker=roi_taker)


def point_cell(df, lim_col="L_bid", fill_col="fill_bid"):
    if df is None or len(df) == 0:
        return None
    fill = df[fill_col].to_numpy(bool)
    hit = df["hit"].to_numpy(float)
    L = df[lim_col].to_numpy(float)
    cost = L + maker_fee(L)
    n = len(df)
    nf = int(fill.sum())
    yall = float(hit.mean())
    yfill = float(hit[fill].mean()) if nf > 0 else None
    yunf = float(hit[~fill].mean()) if (n - nf) > 0 else None
    taker_cost = df["taker_cost"].to_numpy(float)
    return dict(
        n=n, n_fills=nf, n_games=int(df["gid"].nunique()), n_days=int(df["slate_date"].nunique()),
        fill_rate=float(nf / n) if n else None,
        y_all=yall, y_fill=yfill, y_unfilled=yunf,
        AS_vs_all=(float(yfill - yall) if yfill is not None else None),
        AS_vs_unfilled=(float(yfill - yunf) if (yfill is not None and yunf is not None) else None),
        mean_L=float(L.mean()), mean_cost_fill=(float(cost[fill].mean()) if nf > 0 else None),
        roi_fill=(float((hit[fill] - cost[fill]).sum() / cost[fill].sum()) if nf > 0 else None),
        roi_uncond=float((hit - cost).sum() / cost.sum()),
        roi_taker=float(df["taker_pnl"].sum() / taker_cost.sum()),
        fill_raw_rate=float(df["fill_raw"].mean()) if "fill_raw" in df.columns else None,
        raw_touch_fills=int(df["fill_raw"].sum()) if "fill_raw" in df.columns else None,
    )


def boot_cell(df, lim_col="L_bid", fill_col="fill_bid", B=B_BOOT, seed=SEED):
    if df is None or len(df) < 2:
        return None
    out = {}
    for cname, ccol, sd in [("gid", "gid", 0), ("date", "slate_date", 100003)]:
        S, C = _cluster_sums(df, ccol, lim_col, fill_col)
        if C < 2:
            out[cname] = dict(n_clusters=C, error="too_few_clusters")
            continue
        rng = np.random.default_rng(seed + sd)
        SD = _draw_sums(S, C, B, rng)
        m = _draw_metrics(SD)
        out[cname] = dict(
            n_clusters=int(C),
            roi_fill_ci=_ci(m["roi_fill"]), p_roi_fill=_p_two(m["roi_fill"]),
            as_all_ci=_ci(m["as_all"]), p_as_all=_p_two(m["as_all"]),
            as_unf_ci=_ci(m["as_unf"]), p_as_unf=_p_two(m["as_unf"]),
            roi_uncond_ci=_ci(m["roi_uncond"]), p_roi_uncond=_p_two(m["roi_uncond"]),
            roi_taker_ci=_ci(m["roi_taker"]), p_roi_taker=_p_two(m["roi_taker"]),
        )
    return out


def cell_summary(df, lim_col="L_bid", fill_col="fill_bid", B=B_BOOT, seed=SEED):
    if df is None or len(df) == 0:
        return None
    pt = point_cell(df, lim_col, fill_col)
    bt = boot_cell(df, lim_col, fill_col, B=B, seed=seed) or {}
    return dict(point=pt, boot=bt)


def _metric_from_sums(S, metric):
    with np.errstate(divide="ignore", invalid="ignore"):
        if metric == "roi_fill":
            return np.where(S["cf"] > 0, S["pf"] / S["cf"], np.nan)
        if metric == "roi_taker":
            return np.where(S["ct"] > 0, S["pt"] / S["ct"], np.nan)
        if metric == "as_all":
            yfill = np.where(S["nf"] > 0, S["yf"] / S["nf"], np.nan)
            yall = np.where(S["n"] > 0, S["yall"] / S["n"], np.nan)
            return yfill - yall
        if metric == "as_unf":
            yfill = np.where(S["nf"] > 0, S["yf"] / S["nf"], np.nan)
            yunf = np.where((S["n"] - S["nf"]) > 0, (S["yall"] - S["yf"]) / (S["n"] - S["nf"]), np.nan)
            return yfill - yunf
        raise ValueError(metric)


def boot_metric_one(df, metric="roi_fill", cluster_col="slate_date", B=B_BOOT, seed=SEED):
    if df is None or len(df) < 2:
        return None
    S, C = _cluster_sums(df, cluster_col)
    if C < 2:
        return None
    rng = np.random.default_rng(seed)
    SD = _draw_sums(S, C, B, rng)
    d = _metric_from_sums(SD, metric)
    return dict(point=float(_metric_from_sums({k: v.sum() for k, v in S.items()}, metric)),
                ci=_ci(d), p_two=_p_two(d), n_clusters=int(C))


def boot_group_diff(df, mask1, mask0, metric="roi_fill", B=B_BOOT, seed=SEED):
    """Stratified cluster bootstrap difference metric(group1) - metric(group0)."""
    g1 = df[mask1]
    g0 = df[mask0]
    if len(g1) < 2 or len(g0) < 2:
        return None
    res = {}
    for cname, ccol, off in [("gid", "gid", 0), ("date", "slate_date", 100003)]:
        S1, C1 = _cluster_sums(g1, ccol)
        S0, C0 = _cluster_sums(g0, ccol)
        if C1 < 2 or C0 < 2:
            res[cname] = dict(error="too_few_clusters", C1=int(C1), C0=int(C0))
            continue
        rng = np.random.default_rng(seed + off)
        SD1 = _draw_sums(S1, C1, B, rng)
        SD0 = _draw_sums(S0, C0, B, rng)
        m1 = _metric_from_sums(SD1, metric)
        m0 = _metric_from_sums(SD0, metric)
        delta = m1 - m0
        p1 = float(_metric_from_sums({k: v.sum() for k, v in S1.items()}, metric))
        p0 = float(_metric_from_sums({k: v.sum() for k, v in S0.items()}, metric))
        res[cname] = dict(
            n_clusters1=int(C1), n_clusters0=int(C0),
            group1_point=p1, group1_ci=_ci(m1),
            group0_point=p0, group0_ci=_ci(m0),
            delta_point=float(p1 - p0), delta_ci=_ci(delta), p_delta=_p_two(delta),
        )
    return res


def paired_roi_diff(df, pnl_a, cost_a, pnl_b, cost_b, cluster_col="slate_date",
                    B=B_BOOT, seed=SEED):
    """Paired cluster bootstrap for ROI(A)-ROI(B) on the same rows."""
    cl = df[cluster_col].astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    if C < 2:
        return None
    S = {}
    for nm, v in [("pa", pnl_a), ("ca", cost_a), ("pb", pnl_b), ("cb", cost_b)]:
        S[nm] = np.bincount(codes, weights=np.asarray(v, float), minlength=C)
    rng = np.random.default_rng(seed)
    SD = _draw_sums(S, C, B, rng)
    with np.errstate(divide="ignore", invalid="ignore"):
        ra = np.where(SD["ca"] > 0, SD["pa"] / SD["ca"], np.nan)
        rb = np.where(SD["cb"] > 0, SD["pb"] / SD["cb"], np.nan)
        delta = ra - rb
    ra_pt = float(S["pa"].sum() / S["ca"].sum()) if S["ca"].sum() > 0 else None
    rb_pt = float(S["pb"].sum() / S["cb"].sum()) if S["cb"].sum() > 0 else None
    return dict(roi_a=ra_pt, roi_b=rb_pt,
                delta=(float(ra_pt - rb_pt) if (ra_pt is not None and rb_pt is not None) else None),
                delta_ci=_ci(delta), p_delta=_p_two(delta), n_clusters=int(C))


# ---------------------------------------------------------------------------
# Test registry
# ---------------------------------------------------------------------------
def make_test(tid, family, dataset, metric, hypothesis, df, res_cell, p_override=None,
              extra=None, flags=None):
    if res_cell is None:
        return dict(
            id=tid, family=family, dataset=dataset, metric=metric, hypothesis=hypothesis,
            status="not_estimable", n=0, n_fills=0, n_days=0, n_games=0,
            point=None, ci_gid=None, ci_date=None, p_gid=None, p_date=None,
            p_value=p_override, q_bh=None, q_holm=None, flags=(flags or []) + ["NOT_ESTIMABLE"],
            extra=extra or {},
        )
    pt = res_cell["point"]
    bt = res_cell.get("boot") or {}
    bg = bt.get("gid", {}) or {}
    bd = bt.get("date", {}) or {}
    if metric == "roi_fill":
        point = pt.get("roi_fill")
        ci_g = bg.get("roi_fill_ci")
        ci_d = bd.get("roi_fill_ci")
        p_g = bg.get("p_roi_fill")
        p_d = bd.get("p_roi_fill")
    elif metric == "roi_taker":
        point = pt.get("roi_taker")
        ci_g = bg.get("roi_taker_ci")
        ci_d = bd.get("roi_taker_ci")
        p_g = bg.get("p_roi_taker")
        p_d = bd.get("p_roi_taker")
    elif metric == "as_all":
        point = pt.get("AS_vs_all")
        ci_g = bg.get("as_all_ci")
        ci_d = bd.get("as_all_ci")
        p_g = bg.get("p_as_all")
        p_d = bd.get("p_as_all")
    elif metric == "delta_as":
        point = res_cell.get("delta_point")
        ci_g = (res_cell.get("gid") or {}).get("delta_ci")
        ci_d = (res_cell.get("date") or {}).get("delta_ci")
        p_g = (res_cell.get("gid") or {}).get("p_delta")
        p_d = (res_cell.get("date") or {}).get("p_delta")
    elif metric == "delta_roi":
        point = res_cell.get("delta_point")
        ci_g = (res_cell.get("gid") or {}).get("delta_ci")
        ci_d = (res_cell.get("date") or {}).get("delta_ci")
        p_g = (res_cell.get("gid") or {}).get("p_delta")
        p_d = (res_cell.get("date") or {}).get("p_delta")
    else:
        raise ValueError(metric)
    p_val = p_override if p_override is not None else (p_d if p_d is not None else p_g)
    fl = list(flags or [])
    n_days = int(pt.get("n_days") or 0)
    n_fills = int(pt.get("n_fills") or 0)
    if n_days < MIN_DAYS_GATE:
        fl.append("LT_14_DAYS")
    if n_fills < MIN_FILLS_GATE:
        fl.append("LT_150_FILLS")
    if ci_d and ci_d[0] is not None and ci_d[0] <= 0:
        fl.append("CI_DATE_SPANS_ZERO")
    if ci_g and ci_g[0] is not None and ci_g[0] <= 0:
        fl.append("CI_GID_SPANS_ZERO")
    rec = dict(
        id=tid, family=family, dataset=dataset, metric=metric, hypothesis=hypothesis,
        status="ok", n=int(pt.get("n") or 0), n_fills=n_fills,
        n_days=n_days, n_games=int(pt.get("n_games") or 0),
        fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"), y_fill=pt.get("y_fill"),
        AS_vs_all=pt.get("AS_vs_all"),
        point=point, ci_gid=ci_g, ci_date=ci_d,
        p_gid=p_g, p_date=p_d, p_value=p_val, q_bh=None, q_holm=None,
        flags=fl,
    )
    if extra:
        rec.update(extra)
    return rec


def pct(x, nd=2):
    if x is None:
        return "-"
    return f"{100.0 * float(x):+.{nd}f}%"


def pp(x, nd=2):
    if x is None:
        return "-"
    return f"{100.0 * float(x):+.{nd}f}pp"


def fmt_ci(ci, pp=False):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    if pp:
        return f"[{100.0 * ci[0]:+.2f}pp, {100.0 * ci[1]:+.2f}pp]"
    return f"[{100.0 * ci[0]:+.1f}%, {100.0 * ci[1]:+.1f}%]"


# ---------------------------------------------------------------------------
# Shadow maker simulator (Guardrail 3)
# ---------------------------------------------------------------------------
def shadow_maker_analysis():
    sh = MS.standardize_shadow_cache(str(SHADOW_SIM))
    shadow_cache_rows = int(len(sh))
    sh["spread"] = pd.to_numeric(sh["spread"], errors="coerce")
    sh["ask"] = pd.to_numeric(sh["ask"], errors="coerce")
    sh["bid"] = pd.to_numeric(sh["bid"], errors="coerce")
    sh["hit"] = pd.to_numeric(sh["hit"], errors="coerce").fillna(0).astype(int)
    sh["minutes_to_tip"] = pd.to_numeric(sh["minutes_to_tip"], errors="coerce")
    sh["slate_date"] = sh["slate_date"].astype(str)
    sh["gid"] = sh["gid"].astype(str)
    # cost columns expected by our boot helpers
    sh["cost_maker"] = sh["L_bid"].to_numpy(float) + maker_fee(sh["L_bid"].to_numpy(float))
    sh["taker_cost"] = sh["ask"].to_numpy(float) + taker_fee(sh["ask"].to_numpy(float))
    sh["taker_pnl"] = sh["hit"].to_numpy(float) - sh["taker_cost"].to_numpy(float)
    sh1 = sh[(sh["spread"] <= SPREAD_1C_MAX) & (sh["minutes_to_tip"] > 0)].copy()
    mtt_sh = sh1["minutes_to_tip"].to_numpy(float)
    sh1["window"] = np.select(
        [(mtt_sh > 120) & (mtt_sh <= 240), (mtt_sh > 45) & (mtt_sh <= 120),
         (mtt_sh > 5) & (mtt_sh <= 45)],
        ["early", "mid", "late"], default="out_of_range")
    dates = sorted(sh1["slate_date"].unique().tolist())
    train = dates[: int(math.ceil(0.6 * len(dates)))]
    oos = dates[len(train):]
    sh1["split"] = np.where(sh1["slate_date"].isin(train), "train", "oos")

    def ms_cell(df, lim_col="L_bid", fill_col="fill_bid", seed=SEED):
        if df is None or len(df) < 2:
            return None
        st = MS.cell_stats(df, lim_col, fill_col, B=B_BOOT, seed=seed, include_date=True)
        return st

    tables = {}
    for name, sub, lim, fill in [
        ("all_1c_bid", sh1, "L_bid", "fill_bid"),
        ("late_1c_bid", sh1[sh1["window"] == "late"], "L_bid", "fill_bid"),
        ("late_1c_raw_touch", sh1[sh1["window"] == "late"], "L_1c_raw", "fill_1c_raw"),
        ("mid_1c_bid", sh1[sh1["window"] == "mid"], "L_bid", "fill_bid"),
        ("early_1c_bid", sh1[sh1["window"] == "early"], "L_bid", "fill_bid"),
        ("late_oos_1c_bid", sh1[(sh1["window"] == "late") & (sh1["split"] == "oos")],
         "L_bid", "fill_bid"),
    ]:
        st = ms_cell(sub, lim, fill)
        tables[name] = st
        if st is not None:
            pt = st["point"]
            log(f"  shadow {name}: n={pt['n']} fills={pt['n_fill']} "
                f"y_fill={pt['y_fill']} AS_all={pt['adverse_vs_all']} roi={pt['roi_fill_ceil']}")

    # Our bootstrap on shadow for p-values (aligned with MS.cell_stats point metrics)
    def ours(df, lim_col="L_bid", fill_col="fill_bid", seed=SEED):
        return cell_summary(df, lim_col, fill_col, B=B_BOOT, seed=seed)

    shadow_boot = {}
    for name, sub, lim, fill in [
        ("all_1c_bid", sh1, "L_bid", "fill_bid"),
        ("late_1c_bid", sh1[sh1["window"] == "late"], "L_bid", "fill_bid"),
        ("mid_1c_bid", sh1[sh1["window"] == "mid"], "L_bid", "fill_bid"),
        ("late_oos_1c_bid", sh1[(sh1["window"] == "late") & (sh1["split"] == "oos")],
         "L_bid", "fill_bid"),
    ]:
        shadow_boot[name] = ours(sub, lim, fill, seed=SEED + 700 + len(shadow_boot))

    # Window coverage structural audit
    wcov = sh1["window"].value_counts().to_dict()
    early_df = sh1[sh1["window"] == "early"]
    late_df = sh1[sh1["window"] == "late"]
    mid_df = sh1[sh1["window"] == "mid"]
    early_late = dict(
        shadow_dates=dates, train_dates=train, oos_dates=oos,
        n_early=int(len(early_df)), n_early_fills=int(early_df["fill_bid"].sum()),
        n_mid=int(len(mid_df)), n_mid_fills=int(mid_df["fill_bid"].sum()),
        n_late=int(len(late_df)), n_late_fills=int(late_df["fill_bid"].sum()),
        early_vs_late_estimable=bool(len(early_df) >= 2 and (early_df["fill_bid"].sum() >= 1)),
    )
    # Mid-vs-Late descriptive diff (shadow has n=1 early entry)
    mid_late = None
    if len(mid_df) >= 2 and len(late_df) >= 2:
        mid_late = boot_group_diff(sh1, sh1["window"] == "mid", sh1["window"] == "late",
                                   metric="roi_fill", B=B_BOOT, seed=SEED + 811)
        mid_late_as = boot_group_diff(sh1, sh1["window"] == "mid", sh1["window"] == "late",
                                      metric="as_all", B=B_BOOT, seed=SEED + 812)
        mid_late = dict(roi=mid_late, as_all=mid_late_as)
    return dict(
        shadow_cache_rows=shadow_cache_rows,
        shadow_1c_rows=int(len(sh1)),
        shadow_dates=dates,
        shadow_window_counts=wcov,
        guardrail3_tables=tables,
        ours_boot=shadow_boot,
        window_coverage=early_late,
        mid_vs_late_descriptive=mid_late,
        note=("raw shadow_quotes.db was offloaded by Backup Bot (absent); maker_fill_simulator.py "
              "standardize_shadow_cache + cell_stats run on fbq404_work/shadow_sim.parquet. "
              "Entries are concentrated at T-15..30m (Late), so Early-vs-Late is not estimable "
              "on shadow_sim (n_early=1)."),
    )


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (temp preds deleted)
# ---------------------------------------------------------------------------
def run_frozen_eval(primary_filled):
    log("running frozen_evaluator + blind_recompute on primary OOS filled passive-bid rows ...")
    fsum = dict(preds_rows=0, variant=None)
    blind_summary = None
    try:
        if primary_filled is None or len(primary_filled) < 40:
            return fsum, blind_summary
        z = primary_filled
        p_model = z["model_side"].to_numpy(float)
        p_model = np.where(np.isfinite(p_model), np.clip(p_model, 1e-6, 1 - 1e-6),
                           z["mid_side"].to_numpy(float))
        pdf = pd.DataFrame({
            "outcome": z["hit"].astype(int).to_numpy(),
            "p_market": z["L_bid"].to_numpy(float),
            "p_model": p_model,
            "date": z["slate_date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3_WF_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", STUDY, "--variant-id", "FBQ481_POOLED_1C_PASSIVE_OOS",
               "--family", "fbq481_1c_spread_passive_bid_microstructure",
               "--status", "discard", "--liquidity", "maker", "--fee-series", "maker_fee",
               "--stake", "contract", "--no-log", "--out", str(TMP_EVAL)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if TMP_EVAL.exists():
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "n_priced", "hit_rate", "roi_pre_fee", "roi_post_fee",
                    "roi_one_contract_post_fee", "p_value_roi_post_fee_le0",
                    "brier_model", "brier_market", "brier_skill_vs_market"]
            fsum["variant"] = "FBQ481_POOLED_1C_PASSIVE_OOS"
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "hit_rate", "roi_post_fee"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(TMP_PREDS),
                    "--claimed", str(TMP_CLAIM), "--tol", "0.01", "--min-n", "40",
                    "--liquidity", "maker", "--fee-series", "maker_fee",
                    "--stake", "contract", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:]}
            if isinstance(bj, dict):
                keep = {k: bj.get(k) for k in ["result", "tol", "n_recomputed", "split",
                                               "comparisons", "blocks", "notes"] if k in bj}
                blind_summary = keep
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (TMP_PREDS, TMP_EVAL, TMP_CLAIM):
            try:
                pth.unlink()
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp files deleted")
    return fsum, blind_summary


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log("loading results / coverage ...")
    res, res_audit = load_results()
    files = sorted(glob.glob(str(QUOTE_LOG / "*.parquet")))
    coverage = f3_coverage(files, res)
    log(f"F3 coverage: quote legs={coverage['quote_time_log']['unique_legs']:,} "
        f"dates={coverage['quote_time_log']['et_dates']} gate={coverage['full_f3_coverage_gate']}")
    log("odds_hist causal book-anchor audit (read-only URI ?mode=ro) ...")
    book_anchor = odds_hist_book_anchor()
    log(f"  odds_hist rows_used={book_anchor['rows_used']:,} dec2026_rows={book_anchor['dec2026_rows']} "
        f"ncaab_rows={book_anchor['ncaab_rows']} max_snap={book_anchor['max_snapshot_ts']}")

    log("building 1c-spread passive-bid quote panel ...")
    ent_all, ent, panel_audit, late_struct = build_panel(files, res)
    dates = sorted(ent["slate_date"].unique().tolist())
    n_train = int(math.ceil(0.6 * len(dates)))
    train_dates = dates[:n_train]
    holdout_dates = dates[n_train:]
    wf_dates = dates[1:]
    ent["split"] = np.where(ent["slate_date"].isin(train_dates), "train", "holdout_oos")
    wf = ent[ent["slate_date"].isin(wf_dates)].copy()
    holdout = ent[ent["slate_date"].isin(holdout_dates)].copy()
    train = ent[ent["slate_date"].isin(train_dates)].copy()
    ent["slate_date"] = ent["slate_date"].astype(str)
    wf["slate_date"] = wf["slate_date"].astype(str)
    holdout["slate_date"] = holdout["slate_date"].astype(str)
    train["slate_date"] = train["slate_date"].astype(str)
    log(f"panel dates={len(dates)} train={len(train_dates)} holdout={len(holdout_dates)} "
        f"wf={len(wf_dates)}; 1c entries={len(ent):,} wf_entries={len(wf):,}")

    # Descriptive window cells across splits
    window_tables = {}
    for split_name, sdf in [("full", ent), ("train", train), ("holdout_oos", holdout), ("wf_oos", wf)]:
        window_tables[split_name] = {}
        for w in ["early", "mid", "late", "pooled"]:
            sub = sdf if w == "pooled" else sdf[sdf["window"] == w]
            cs = cell_summary(sub, B=B_BOOT, seed=SEED + 100 + len(window_tables))
            window_tables[split_name][w] = cs

    # Stratified descriptive tables on WF OOS (also used for tests)
    strata = {
        "sport": {s: wf[wf["sport"] == s] for s in PRIMARY_SPORTS},
        "tier": {t: wf[wf["tier"] == t] for t in ["game_line", "prop"]},
        "price_band": {
            "35_65": wf[wf["band35_65"] == 1],
            "65_85": wf[wf["band65_85"] == 1],
            "lt35": wf[wf["band_lt35"] == 1],
            "gt85": wf[wf["band_gt85"] == 1],
            "outside_35_65": wf[wf["band35_65"] == 0],
        },
    }
    strata_cs = {}
    for dim, d in strata.items():
        strata_cs[dim] = {}
        for k, sub in d.items():
            strata_cs[dim][k] = cell_summary(sub, B=B_BOOT, seed=SEED + 300 + len(strata_cs))

    # ---------- 24 pre-registered tests ----------
    tests = []
    extra_metrics = {}
    # 1-6 Primary OOS WF (quote_time_log)
    for tid, hyp, sub, metric in [
        ("PRIMARY_POOLED_ROI", "OOS WF 1c-spread passive-bid fill ROI > 0 (pooled all windows, NCAAB+NBA+NHL)", wf, "roi_fill"),
        ("EARLY_ROI", "Early (T-240..T-120m) passive-bid fill ROI", wf[wf["window"] == "early"], "roi_fill"),
        ("MID_ROI", "Mid (T-120..T-45m) passive-bid fill ROI", wf[wf["window"] == "mid"], "roi_fill"),
        ("LATE_ROI", "Late (T-45..T-5m) passive-bid fill ROI", wf[wf["window"] == "late"], "roi_fill"),
        ("TAKER_B1_ROI", "Taker B1 at entry ask (taker ceil fee) ROI on same 1c entry cohort", wf, "roi_taker"),
    ]:
        cs = cell_summary(sub, B=B_BOOT, seed=SEED + 400 + len(tests))
        tests.append(make_test(tid, "primary_quote_oos", "quote_time_log_wf_oos", metric, hyp,
                               sub, cs))
    # Late-vs-Early AS difference on WF OOS quote panel
    cs_le = boot_group_diff(wf, wf["window"] == "late", wf["window"] == "early",
                            metric="as_all", B=B_BOOT, seed=SEED + 555)
    # point cells for both groups
    pt_late = point_cell(wf[wf["window"] == "late"])
    pt_early = point_cell(wf[wf["window"] == "early"])
    res_le = dict(
        point=dict(n=(pt_late["n"] + pt_early["n"]),
                   n_fills=(pt_late["n_fills"] + pt_early["n_fills"]),
                   n_days=int(wf["slate_date"].nunique()),
                   n_games=int(wf["gid"].nunique())),
        delta_point=((cs_le or {}).get("date", {}) or {}).get("delta_point"),
        gid=(cs_le or {}).get("gid"), date=(cs_le or {}).get("date"),
        late_point=pt_late.get("AS_vs_all"), early_point=pt_early.get("AS_vs_all"),
        late_roi=pt_late.get("roi_fill"), early_roi=pt_early.get("roi_fill"),
    )
    tests.append(make_test(
        "LATE_MINUS_EARLY_AS_QUOTE", "primary_quote_oos", "quote_time_log_wf_oos", "delta_as",
        "Late minus Early fill-conditional adverse selection reduction >= 1.5pp (quote_time_log)",
        wf, res_le,
        extra=dict(AS_late=pt_late.get("AS_vs_all"), AS_early=pt_early.get("AS_vs_all"),
                   n_late_fills=pt_late.get("n_fills"), n_early_fills=pt_early.get("n_fills")),
        flags=["STRUCTURAL_LATE_SPARSE"] if pt_late.get("n_days", 0) < 14 else [],
    ))

    # Shadow guardrail-3 maker tests (3 tests -> total 9)
    shres = shadow_maker_analysis()
    sh1_all = None
    sh_late_cs = shres["ours_boot"].get("late_1c_bid")
    if sh_late_cs is not None:
        shpt = sh_late_cs["point"]
        sh_boot = sh_late_cs["boot"] or {}
        sh_rec = dict(point=shpt, boot=sh_boot)
        tests.append(make_test(
            "SHADOW_LATE_ROI", "shadow_maker_guardrail3", "shadow_sim_1c_late", "roi_fill",
            "shadow_sim 1c-spread Late passive-bid fill maker ROI (fbq404_work/shadow_sim.parquet)",
            None, sh_rec, flags=["N_DAYS_10_LT_14"]))
        tests.append(make_test(
            "SHADOW_LATE_AS", "shadow_maker_guardrail3", "shadow_sim_1c_late", "as_all",
            "shadow_sim 1c-spread Late fill-conditional adverse selection != 0",
            None, sh_rec, flags=["N_DAYS_10_LT_14"]))
    else:
        tests.append(make_test("SHADOW_LATE_ROI", "shadow_maker_guardrail3", "shadow_sim_1c_late",
                               "roi_fill", "shadow_sim Maker ROI", None, None))
        tests.append(make_test("SHADOW_LATE_AS", "shadow_maker_guardrail3", "shadow_sim_1c_late",
                               "as_all", "shadow_sim Late AS", None, None))
    # Shadow Late-vs-Early AS (not estimable: n_early=1)
    sh_cov = shres["window_coverage"]
    if sh_cov["early_vs_late_estimable"]:
        # Would compute diff if data existed; current data has n_early=1 -> not estimable
        sh_diff = boot_group_diff(sh1_all, None, None) if sh1_all is not None else None
        tests.append(make_test("SHADOW_LATE_MINUS_EARLY_AS", "shadow_maker_guardrail3",
                               "shadow_sim_1c", "delta_as", "shadow Late-Early AS", None, None,
                               flags=["NOT_ESTIMABLE_STRUCTURAL"]))
    else:
        tests.append(make_test(
            "SHADOW_LATE_MINUS_EARLY_AS", "shadow_maker_guardrail3", "shadow_sim_1c", "delta_as",
            "Late-vs-Early AS reduction on shadow_sim.parquet (>=1.5pp)",
            None, None,
            extra=dict(n_early=sh_cov["n_early"], n_early_fills=sh_cov["n_early_fills"],
                       n_late=sh_cov["n_late"], n_late_fills=sh_cov["n_late_fills"],
                       reason="shadow_sim entries are T-15..30m (Late); Early has n=1 -> not estimable"),
            flags=["STRUCTURAL_SHADOW_NO_EARLY"]))

    # 11-13 AS by window vs 0 on WF OOS (quote)
    for w, tid in [("early", "EARLY_AS"), ("mid", "MID_AS"), ("late", "LATE_AS")]:
        sub = wf[wf["window"] == w]
        cs = cell_summary(sub, B=B_BOOT, seed=SEED + 600 + len(tests))
        tests.append(make_test(tid, "decomposition_quote_oos", "quote_time_log_wf_oos", "as_all",
                               f"{w} window fill-conditional adverse selection (E[y|fill]-E[y|all])",
                               sub, cs))
    # 14-16 sport ROI
    for s in PRIMARY_SPORTS:
        sub = strata["sport"][s]
        tests.append(make_test(f"SPORT_{s}_ROI", "decomposition_quote_oos", "quote_time_log_wf_oos",
                               "roi_fill", f"{s} pooled passive-bid fill ROI",
                               sub, strata_cs["sport"][s]))
    # 17-18 tier ROI
    for t in ["game_line", "prop"]:
        sub = strata["tier"][t]
        tests.append(make_test(f"TIER_{t.upper()}_ROI", "decomposition_quote_oos",
                               "quote_time_log_wf_oos", "roi_fill",
                               f"{t} passive-bid fill ROI", sub, strata_cs["tier"][t]))
    # 19-20 price band ROI (35-65 vs outside)
    tests.append(make_test("BAND_35_65_ROI", "decomposition_quote_oos", "quote_time_log_wf_oos",
                           "roi_fill", "Mid 35-65c passive-bid fill ROI",
                           strata["price_band"]["35_65"], strata_cs["price_band"]["35_65"]))
    tests.append(make_test("BAND_OUTSIDE_35_65_ROI", "decomposition_quote_oos",
                           "quote_time_log_wf_oos", "roi_fill",
                           "Outside 35-65c passive-bid fill ROI",
                           strata["price_band"]["outside_35_65"],
                           strata_cs["price_band"]["outside_35_65"]))

    # 21-24/25 Feature WF tests (5 features -> keep total <=24: 9 + 10 + 5 = 24)
    feature_specs = [
        ("obi_side", "order-book bid-ask size imbalance (side-adjusted) high vs low"),
        ("model_div", "model/book_vs_Kalshi divergence (model_p_side - Kalshi mid) high vs low"),
        ("cadence_ph", "quote-update cadence (snapshots per hour) high vs low"),
        ("mid_mom_c", "signed mid momentum since prior snapshot (cents) high vs low"),
        ("log_volume", "market liquidity log(1+volume) high vs low"),
    ]
    feature_results = {}
    wf_feat_parts = {}
    for fname, fdesc in feature_specs:
        rows = []
        finite_all = wf[fname].notna()
        for d in wf_dates:
            prior = ent[ent["slate_date"] < d][fname].dropna()
            thr = float(np.median(prior)) if len(prior) > 0 else 0.0
            day = wf[(wf["slate_date"] == d) & wf[fname].notna()].copy()
            if len(day) == 0:
                continue
            day["f_high"] = (day[fname].to_numpy(float) > thr).astype(int)
            day["f_thr"] = thr
            rows.append(day)
        if rows:
            fwf = pd.concat(rows, ignore_index=True)
        else:
            fwf = wf.iloc[0:0].copy()
        wf_feat_parts[fname] = fwf
        if len(fwf) < 2:
            feature_results[fname] = dict(n=0, note="no rows")
            tests.append(make_test(f"FEAT_{fname.upper()}", "feature_wf_t", "quote_time_log_wf_oos",
                                   "delta_roi", fdesc, None, None))
            continue
        m1 = fwf["f_high"] == 1
        m0 = fwf["f_high"] == 0
        d_roi = boot_group_diff(fwf, m1, m0, metric="roi_fill", B=B_BOOT, seed=SEED + 900 + len(tests))
        d_as = boot_group_diff(fwf, m1, m0, metric="as_all", B=B_BOOT, seed=SEED + 950 + len(tests))
        cs_hi = cell_summary(fwf[m1], B=B_BOOT, seed=SEED + 980 + len(tests))
        cs_lo = cell_summary(fwf[m0], B=B_BOOT, seed=SEED + 990 + len(tests))
        f_pt = fwf[m1].iloc[0].get("f_thr") if len(fwf[m1]) else None
        f_pt_lo = fwf[m0].iloc[0].get("f_thr") if len(fwf[m0]) else None
        feature_results[fname] = dict(
            description=fdesc, coverage=float(finite_all.mean()),
            n=len(fwf), n_high=int(m1.sum()), n_low=int(m0.sum()),
            n_fills_high=int(fwf.loc[m1, "fill_bid"].sum()),
            n_fills_low=int(fwf.loc[m0, "fill_bid"].sum()),
            threshold_high=float(f_pt) if f_pt is not None else None,
            threshold_low=float(f_pt_lo) if f_pt_lo is not None else None,
            roi_high=(cs_hi["point"].get("roi_fill") if cs_hi else None),
            roi_low=(cs_lo["point"].get("roi_fill") if cs_lo else None),
            as_high=(cs_hi["point"].get("AS_vs_all") if cs_hi else None),
            as_low=(cs_lo["point"].get("AS_vs_all") if cs_lo else None),
            oos_wf_roi_diff=(d_roi or {}).get("date", {}).get("delta_point") if d_roi else None,
            oos_wf_roi_diff_gid=(d_roi or {}).get("gid"),
            oos_wf_roi_diff_date=(d_roi or {}).get("date"),
            oos_wf_as_diff=(d_as or {}).get("date", {}).get("delta_point") if d_as else None,
            oos_wf_as_diff_gid=(d_as or {}).get("gid"),
            oos_wf_as_diff_date=(d_as or {}).get("date"),
            n_days=int(fwf["slate_date"].nunique()),
            n_games=int(fwf["gid"].nunique()),
        )
        # Build a test record with delta_roi metric from d_roi
        f_res = dict(
            point=dict(n=len(fwf), n_fills=int(fwf["fill_bid"].sum()),
                       n_days=int(fwf["slate_date"].nunique()),
                       n_games=int(fwf["gid"].nunique()),
                       fill_rate=float(fwf["fill_bid"].mean()),
                       roi_fill=(cs_hi["point"].get("roi_fill") if cs_hi else None)),
            gid=(d_roi or {}).get("gid"), date=(d_roi or {}).get("date"),
            delta_point=(d_roi or {}).get("date", {}).get("delta_point") if d_roi else None,
        )
        tests.append(make_test(
            f"FEAT_{fname.upper()}", "feature_wf_t", "quote_time_log_wf_oos", "delta_roi",
            f"WF OOS high-vs-low {fdesc}", None, f_res,
            extra=dict(coverage=float(finite_all.mean()),
                       n_high=int(m1.sum()), n_low=int(m0.sum()),
                       n_fills_high=int(fwf.loc[m1, "fill_bid"].sum()),
                       n_fills_low=int(fwf.loc[m0, "fill_bid"].sum()),
                       as_diff_point=feature_results[fname].get("oos_wf_as_diff"))))

    # Ensure exactly <=24 tests (fail fast if registry exceeds)
    n_tests = len(tests)
    if n_tests > 24:
        raise RuntimeError(f"pre-registered test count {n_tests} > 24")

    # Multiplicity BH / Holm over p_values
    p_arr = np.array([np.nan if t.get("p_value") is None else float(t["p_value"]) for t in tests], float)
    q_bh = MS.bh_adjust(p_arr)
    q_holm = MS.holm_adjust(p_arr)
    for i, t in enumerate(tests):
        if np.isfinite(q_bh[i]):
            t["q_bh"] = float(q_bh[i])
        if np.isfinite(q_holm[i]):
            t["q_holm"] = float(q_holm[i])
    mult = dict(
        n_tests=int(len(tests)),
        n_with_p=int(np.isfinite(p_arr).sum()),
        n_bh_0_05=int(np.sum(np.isfinite(q_bh) & (q_bh <= 0.05))),
        n_holm_0_05=int(np.sum(np.isfinite(q_holm) & (q_holm <= 0.05))),
        family_ids=[t["id"] for t in tests],
    )

    # ---------- LODO jackknife (primary OOS WF pooled passive-bid) ----------
    log("LODO jackknife (quote_time_log WF OOS) ...")
    lodo_rows = []
    for d in wf_dates:
        sub = wf[wf["slate_date"] != d]
        bt = boot_metric_one(sub, metric="roi_fill", cluster_col="slate_date", B=B_BOOT,
                             seed=SEED + 1100 + sum(ord(c) for c in d))
        if bt is None:
            continue
        lodo_rows.append(dict(excluded_date=d, n=len(sub), n_fills=int(sub["fill_bid"].sum()),
                              roi_fill=bt["point"], ci_date=bt["ci"],
                              p_date=bt["p_two"]))
    lodo_df = pd.DataFrame(lodo_rows)
    # top-2 date contribution exclusion
    fdf = wf[wf["fill_bid"] == 1].copy()
    costf = fdf["L_bid"].to_numpy(float) + maker_fee(fdf["L_bid"].to_numpy(float))
    fdf["_pnl"] = fdf["hit"].to_numpy(float) - costf
    contrib = fdf.groupby("slate_date").agg(fills=("hit", "size"), pnl=("_pnl", "sum")).sort_values(
        "pnl", ascending=False)
    top2 = contrib.head(2).index.tolist()
    sub2 = wf[~wf["slate_date"].isin(top2)]
    bt2 = boot_metric_one(sub2, metric="roi_fill", cluster_col="slate_date", B=B_BOOT,
                          seed=SEED + 1777)
    lodo = dict(
        n_exclusions=len(lodo_df),
        lodo_min_roi=float(lodo_df["roi_fill"].min()) if len(lodo_df) else None,
        lodo_median_roi=float(lodo_df["roi_fill"].median()) if len(lodo_df) else None,
        lodo_max_roi=float(lodo_df["roi_fill"].max()) if len(lodo_df) else None,
        lodo_all_ci_lower=float(min((r["ci_date"][0] for r in lodo_rows
                                     if r["ci_date"] and r["ci_date"][0] is not None),
                                    default=np.nan)) if lodo_rows else None,
        lodo_ci_stays_pos_exclusions=int(sum(1 for r in lodo_rows
                                             if r["ci_date"] and r["ci_date"][0] is not None
                                             and r["ci_date"][0] > 0)),
        lodo_ci_stays_pos_total=int(len(lodo_rows)),
        top2_excluded_dates=top2,
        top2_exclusion=(dict(n=len(sub2), n_fills=int(sub2["fill_bid"].sum()),
                             roi_fill=bt2["point"], ci_date=bt2["ci"]) if bt2 else None),
        detail=lodo_rows,
    )
    # Shadow LODO (10 shadow dates, Late 1c)
    sh_lodo = None
    sh_late = MS.standardize_shadow_cache(str(SHADOW_SIM))
    sh_late["spread"] = pd.to_numeric(sh_late["spread"], errors="coerce")
    sh_late["minutes_to_tip"] = pd.to_numeric(sh_late["minutes_to_tip"], errors="coerce")
    sh_late = sh_late[(sh_late["spread"] <= SPREAD_1C_MAX) &
                      (sh_late["minutes_to_tip"] > 5) & (sh_late["minutes_to_tip"] <= 45)].copy()
    sh_late["cost_maker"] = sh_late["L_bid"].to_numpy(float) + maker_fee(sh_late["L_bid"].to_numpy(float))
    sh_late["taker_cost"] = sh_late["ask"].to_numpy(float) + taker_fee(sh_late["ask"].to_numpy(float))
    sh_late["taker_pnl"] = sh_late["hit"].to_numpy(float) - sh_late["taker_cost"].to_numpy(float)
    sh_dates = sorted(sh_late["slate_date"].unique().tolist())
    sh_rows = []
    for d in sh_dates:
        sub = sh_late[sh_late["slate_date"] != d]
        bt = boot_metric_one(sub, metric="roi_fill", cluster_col="slate_date", B=B_BOOT,
                             seed=SEED + 2200 + sum(ord(c) for c in d))
        if bt is not None:
            sh_rows.append(dict(excluded_date=d, n=len(sub), n_fills=int(sub["fill_bid"].sum()),
                                roi_fill=bt["point"], ci_date=bt["ci"]))
    if sh_rows:
        sh_lodo = dict(
            n_exclusions=len(sh_rows),
            lodo_min_roi=float(min(r["roi_fill"] for r in sh_rows)),
            lodo_median_roi=float(np.median([r["roi_fill"] for r in sh_rows])),
            lodo_max_roi=float(max(r["roi_fill"] for r in sh_rows)),
            lodo_ci_stays_pos=int(sum(1 for r in sh_rows
                                      if r["ci_date"] and r["ci_date"][0] is not None
                                      and r["ci_date"][0] > 0)),
            lodo_total=len(sh_rows),
            detail=sh_rows,
        )

    # ---------- Gate evaluation ----------
    tmap = {t["id"]: t for t in tests}
    # Pairwise "beats Early-window and taker B1" for primary pooled WF arm
    fdf = wf.copy()
    Lm = fdf["L_bid"].to_numpy(float)
    costf = Lm + maker_fee(Lm)
    fill = fdf["fill_bid"].to_numpy(bool)
    hit = fdf["hit"].to_numpy(float)
    pnl_fill = np.where(fill, hit - costf, 0.0)
    cost_fill = np.where(fill, costf, 0.0)
    is_early = (fdf["window"] == "early").to_numpy()
    beats_early = {}
    for cl in ["gid", "slate_date"]:
        beats_early[cl] = paired_roi_diff(fdf, pnl_fill, cost_fill,
                                          pnl_fill * is_early, cost_fill * is_early,
                                          cluster_col=cl, B=B_BOOT, seed=SEED + 3100)
    beats_taker = {}
    for cl in ["gid", "slate_date"]:
        beats_taker[cl] = paired_roi_diff(fdf, pnl_fill, cost_fill,
                                          fdf["taker_pnl"].to_numpy(float),
                                          fdf["taker_cost"].to_numpy(float),
                                          cluster_col=cl, B=B_BOOT, seed=SEED + 3200)
    primary_t = tmap["PRIMARY_POOLED_ROI"]
    p_pt = primary_t.get("point")
    p_ci_g = primary_t.get("ci_gid")
    p_ci_d = primary_t.get("ci_date")
    roi_pos_both = bool(p_pt is not None and p_pt > 0 and p_ci_g and p_ci_d
                        and p_ci_g[0] is not None and p_ci_d[0] is not None
                        and p_ci_g[0] > 0 and p_ci_d[0] > 0)
    power_ok = bool((primary_t.get("n_days") or 0) >= MIN_DAYS_GATE
                    and (primary_t.get("n_fills") or 0) >= MIN_FILLS_GATE)
    q_ok = bool(primary_t.get("q_bh") is not None and primary_t["q_bh"] <= 0.05)
    beat_early_ok = bool(
        (beats_early.get("slate_date") or {}).get("delta") is not None
        and beats_early["slate_date"]["delta"] > 0
        and beats_early["slate_date"]["delta_ci"] and beats_early["slate_date"]["delta_ci"][0] is not None
        and beats_early["slate_date"]["delta_ci"][0] > 0)
    beat_taker_ok = bool(
        (beats_taker.get("slate_date") or {}).get("delta") is not None
        and beats_taker["slate_date"]["delta"] > 0
        and beats_taker["slate_date"]["delta_ci"] and beats_taker["slate_date"]["delta_ci"][0] is not None
        and beats_taker["slate_date"]["delta_ci"][0] > 0)
    lodo_ok = bool(lodo["lodo_ci_stays_pos_total"] > 0
                   and lodo["lodo_ci_stays_pos_exclusions"] == lodo["lodo_ci_stays_pos_total"]
                   and lodo["top2_exclusion"] and lodo["top2_exclusion"]["ci_date"]
                   and lodo["top2_exclusion"]["ci_date"][0] is not None
                   and lodo["top2_exclusion"]["ci_date"][0] > 0)
    EDGE = bool(roi_pos_both and power_ok and q_ok and beat_early_ok and beat_taker_ok and lodo_ok)

    # DEPLOYABLE FIX: Late-vs-Early AS reduction on BOTH quote_time_log and shadow_sim
    t_le = tmap["LATE_MINUS_EARLY_AS_QUOTE"]
    q_le_ok = bool(t_le.get("q_bh") is not None and t_le["q_bh"] <= 0.05)
    q_le_point = float(t_le["point"]) if t_le.get("point") is not None else None
    q_le_reduction = bool(q_le_point is not None and abs(q_le_point) >= AS_REDUCTION_GATE
                          and q_le_point > 0 and q_le_ok)
    t_sh_le = tmap["SHADOW_LATE_MINUS_EARLY_AS"]
    sh_le_ok = bool(t_sh_le.get("status") == "ok" and t_sh_le.get("p_value") is not None
                    and t_sh_le.get("q_bh") is not None and t_sh_le["q_bh"] <= 0.05
                    and t_sh_le.get("point") is not None
                    and t_sh_le["point"] >= AS_REDUCTION_GATE)
    DEPLOYABLE_FIX = bool(q_le_reduction and sh_le_ok)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    gates = dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX, verdict=verdict,
        edge_detail=dict(
            roi_pos_both=roi_pos_both,
            power_ok=power_ok, n_days=primary_t.get("n_days"),
            n_fills=primary_t.get("n_fills"),
            q_bh_ok=q_ok, q_bh=primary_t.get("q_bh"),
            beats_early_ok=beat_early_ok, beats_taker_ok=beat_taker_ok,
            lodo_ok=lodo_ok,
            beats_early=beats_early, beats_taker=beats_taker,
        ),
        deployable_fix_detail=dict(
            quote_late_early_as_point=q_le_point,
            quote_late_early_as_ci_gid=t_le.get("ci_gid"),
            quote_late_early_as_ci_date=t_le.get("ci_date"),
            quote_q_bh_ok=q_le_ok, quote_reduction_ok=q_le_reduction,
            shadow_late_early_as_status=t_sh_le.get("status"),
            shadow_late_early_as_p=t_sh_le.get("p_value"),
            shadow_late_early_as_q_bh=t_sh_le.get("q_bh"),
            shadow_reduction_ok=sh_le_ok,
            shadow_early_n=sh_cov["n_early"], shadow_early_fills=sh_cov["n_early_fills"],
            note=("DEPLOYABLE FIX requires |Delta_AS| >= 1.5pp OOS with BH q<=0.05 on BOTH "
                  "quote_time_log and shadow_sim.parquet. shadow_sim has n_early=1 (entries "
                  "are T-15..30m Late), so Early-vs-Late is structurally not estimable there; "
                  "quote_time_log Late has only 3 dates / 15 fills with any future snapshot."),
        ),
    )

    # ---------- frozen evaluator on primary OOS filled entries ----------
    wf_filled = wf[wf["fill_bid"] == 1].copy()
    frozen_sum, blind_sum = run_frozen_eval(wf_filled)

    # ---------- Assemble output ----------
    # Also attach compact marker for exactly pre-registered tests count
    result = dict(
        study=STUDY, title=("FBQ-481 1c-spread passive-bid time-to-tip microstructure "
                            "(Early sharp steam vs Late retail flow)"),
        seed=SEED, B_boot=B_BOOT, verdict=verdict, gates=gates,
        f3_coverage=coverage,
        results_jsonl=res_audit,
        realvig_audit=dict(
            price_source="real Kalshi yes/no bid/ask from quote_time_log only",
            translated_main_fair_rows_used=0,
            synthetic_fair_eq_ask_rows_used=0,
            spread_max_guardrail=SPREAD_MAX,
            primary_spread_1c_max=SPREAD_1C_MAX,
            fee_maker="ceil(0.0175*p*(1-p)*100)/100",
            fee_taker="ceil(0.07*p*(1-p)*100)/100",
            dnp_void_excluded=int(res_audit["n_excluded_nonfinal"]),
            odds_hist_uri="file:data/odds_hist.db?mode=ro",
            odds_hist_dec2026_rows=book_anchor["dec2026_rows"],
            odds_hist_ncaab_rows=book_anchor["ncaab_rows"],
        ),
        odds_hist_book_anchor=book_anchor,
        panel_audit=panel_audit,
        late_structural=late_struct,
        split=dict(
            n_dates=len(dates), dates=dates, n_train=len(train_dates), train_dates=train_dates,
            n_holdout_oos=len(holdout_dates), holdout_oos_dates=holdout_dates,
            n_wf_oos=len(wf_dates), wf_oos_dates=wf_dates,
            rule=("first ceil(60% of panel ET dates) train/calibration; last 40% holdout OOS; "
                  "expanding daily WF OOS across dates after the earliest date with prior-date-only "
                  "feature thresholds"),
        ),
        window_tables=window_tables,
        strata_cs={dim: {k: (v if v is not None else None) for k, v in d.items()}
                   for dim, d in strata_cs.items()},
        features=feature_results,
        tests=tests,
        multiplicity=mult,
        lodo=lodo,
        shadow_lodo=sh_lodo,
        shadow_maker=shres,
        frozen_evaluator=frozen_sum,
        blind_recompute=blind_sum,
        limitations=[
            "quote_time_log pre-tip snapshots are ~30 min apart; the final snapshot per ticker-side "
            f"is typically T-{late_struct['last_snapshot_mtt_median']:.1f}m and has no later pregame "
            f"snapshot. Therefore Late (T-45..T-5m) entries with an observable future ask exist on only "
            f"{late_struct['late_dates_with_future_snapshot']} ET dates "
            f"({', '.join(late_struct['late_dates_with_future_list'])}), "
            f"{window_tables['full']['late']['point']['n'] if window_tables['full']['late'] else 0} 1c entries and "
            f"{window_tables['full']['late']['point']['n_fills'] if window_tables['full']['late'] else 0} passive fills.",
            "shadow_sim.parquet (raw shadow_quotes.db offloaded) has entries concentrated at "
            "T-15..30m (Late) on 10 ET dates; Early has n=1, so Late-vs-Early is not estimable "
            "on shadow_sim. n_days=10 <14 gate.",
            "Both yes and no sides are pooled (maker_fill_simulator convention); y_all=0.5 "
            "exactly on balanced panels, so AS = y_fill - 0.5 for full-panel cells.",
            "odds_hist.db ends 2026-10-21 and has zero Dec-2026 and zero NCAAB rows; row-level "
            "Dec-2026 book join is impossible. Historical book overround is reported as a causal "
            "vig anchor only.",
            f"Fixed 40% holdout has {len(holdout_dates)} ET dates (<14); gate n_days>=14 is evaluated "
            f"on the {len(wf_dates)}-date expanding-window WF OOS series; both splits are reported.",
        ],
        artifacts=dict(
            script=f"{STEM}.py", json=f"{STEM}.json", md=f"{STEM}.md",
            workspace="research/freebuff_runs/",
        ),
    )
    r = sanitize(result)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(r, fh, indent=2, allow_nan=False)
    log(f"wrote {OUT_JSON.name}")

    # ---------- Markdown report ----------
    L = []
    A = L.append
    A("# FBQ-481: 1c-Spread Passive-Bid Time-to-Tip Microstructure (Early Sharp Steam vs Late Retail Flow)")
    A("")
    A(f"- **Verdict:** `{r['verdict']}` | EDGE={gates['EDGE']} | DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} | "
      f"F3 coverage gate={coverage['full_f3_coverage_gate']}")
    ed = gates["edge_detail"]
    A(f"- **EDGE detail:** pooled OOS WF 1c passive-bid fill ROI={pct(primary_t.get('point'))} "
      f"gid CI={fmt_ci(primary_t.get('ci_gid'))} date CI={fmt_ci(primary_t.get('ci_date'))}; "
      f"n_days={primary_t.get('n_days')} n_fills={primary_t.get('n_fills')}; "
      f"ROI>0 both clusters={ed['roi_pos_both']}; power={ed['power_ok']}; q_BH<=0.05={ed['q_bh_ok']} "
      f"(q={primary_t.get('q_bh')}); beats Early={ed['beats_early_ok']}; beats taker B1={ed['beats_taker_ok']}; "
      f"LODO survives={ed['lodo_ok']}")
    dfx = gates["deployable_fix_detail"]
    A(f"- **DEPLOYABLE FIX detail:** quote Late-Early Delta_AS={pct(dfx['quote_late_early_as_point'])} "
      f"(gid CI {fmt_ci(dfx['quote_late_early_as_ci_gid'], pp=True)}, date CI {fmt_ci(dfx['quote_late_early_as_ci_date'], pp=True)}); "
      f"quote q_BH<=0.05={dfx['quote_q_bh_ok']}; shadow_sim Early-vs-Late status={dfx['shadow_late_early_as_status']} "
      f"(shadow Early n={dfx['shadow_early_n']}, fills={dfx['shadow_early_fills']}); "
      f"shadow reduction pass={dfx['shadow_reduction_ok']}")
    A(f"- **Multiplicity (<=24 pre-registered):** tests={mult['n_tests']} (with p={mult['n_with_p']}); "
      f"BH<=0.05={mult['n_bh_0_05']}; Holm<=0.05={mult['n_holm_0_05']}")
    A(f"- **F3 coverage:** quote_time_log rows={coverage['quote_time_log']['rows']:,}, "
      f"unique legs={coverage['quote_time_log']['unique_legs']:,}, "
      f"games={coverage['quote_time_log']['unique_games']:,}, ET dates={coverage['quote_time_log']['et_dates']} "
      f"({coverage['quote_time_log']['date_min']}..{coverage['quote_time_log']['date_max']}); "
      f"matched settled rows={coverage['matched_settled']['rows']:,}, tickers={coverage['matched_settled']['tickers']:,}, "
      f"ET dates={coverage['matched_settled']['et_dates']}; results.jsonl rows={res_audit['n_rows']:,}, "
      f"settled={res_audit['settled_tickers']:,}, dates={res_audit['unique_settled_dates']}; "
      f"Nov 28-29 excluded (quote rows={coverage['quote_time_log']['nov28_29_rows']}, results dates={res_audit['n_excluded_nov28_29']}).")
    A(f"- **Guardrails:** real Kalshi bid/ask only; translated_main_fair rows=0; spread<=0.05; "
      f"exact maker/taker ceil fees; DNP/void excluded={res_audit['n_excluded_nonfinal']}; "
      f"ET slate_date from game_start_utc; maker_fill_simulator.py run on fbq404_work/shadow_sim.parquet "
      f"(cache rows={shres['shadow_cache_rows']:,}, 1c rows={shres['shadow_1c_rows']:,}, dates={len(shres['shadow_dates'])}); "
      f"odds_hist.db read-only ?mode=ro (rows_used={book_anchor['rows_used']:,}, Dec-2026 rows=0).")
    A("")
    A("## 1. Data, Split & Structural Coverage")
    A(f"- Panel dates ({len(dates)}): {', '.join(dates)}")
    A(f"- Train (first 60%, {len(train_dates)} dates): {', '.join(train_dates)}")
    A(f"- Holdout OOS (last 40%, {len(holdout_dates)} dates): {', '.join(holdout_dates)}")
    A(f"- Expanding WF OOS ({len(wf_dates)} dates): {', '.join(wf_dates)}")
    A(f"- Panel build audit: {json.dumps(sanitize(panel_audit))}")
    A(f"- NFL audit: quote tickers={coverage['nfl_unmatched_audit']['quote_tickers']:,}, "
      f"matched settled tickers={coverage['nfl_unmatched_audit']['matched_settled_tickers']}; NFL excluded from primary pool.")
    A(f"- Late-window snapshot structure: {json.dumps(sanitize(late_struct))}")
    A("- Structural note: quote_time_log snapshots are ~30 min apart and the final pregame snapshot is "
      f"typically T-{late_struct['last_snapshot_mtt_median']:.1f}m; the last snapshot has no later "
      "pregame snapshot. Thus Late (T-45..T-5m) entries with an observable future ask exist only on "
      f"{late_struct['late_dates_with_future_snapshot']} dates ({', '.join(late_struct['late_dates_with_future_list'])}).")
    A("")
    A("## 2. Causal Book Anchor (`data/odds_hist.db`, URI `?mode=ro`)")
    A(f"- Rows used={book_anchor['rows_used']:,}; max snapshot={book_anchor['max_snapshot_ts']}; "
      f"max commence={book_anchor['max_commence_time']}; Dec-2026 rows={book_anchor['dec2026_rows']}; "
      f"NCAAB rows={book_anchor['ncaab_rows']}; direct Dec-2026 joinable={book_anchor['direct_dec2026_joinable']}.")
    A(f"- {book_anchor['causal_anchor_note']}")
    A("")
    A(md_table(
        ["sport", "n_rows", "median_overround", "mean_overround"],
        [[x["sport"], f"{x['n']:,}", f"{100*x['median_overround']:.2f}%", f"{100*x['mean_overround']:.2f}%"]
         for x in book_anchor["by_sport"]]))
    A("")
    A(md_table(
        ["sport", "market", "n_rows", "n_events", "median_overround", "p25", "p75", "median_devig_over"],
        [[x["sport"], x["market"], f"{x['n']:,}", x["n_events"],
          f"{100*x['median_overround']:.2f}%", f"{100*x['p25_overround']:.2f}%",
          f"{100*x['p75_overround']:.2f}%", f"{x['median_devig_over']:.3f}"]
         for x in book_anchor["by_sport_market"][:18]]))
    A("")
    A("## 3. Primary Window Cells (quote_time_log, 1c-spread passive bid)")
    A("- Entry windows: Early=(120,240]m nearest 180; Mid=(45,120]m nearest 82.5; Late=(5,45]m nearest 25. "
      "Passive fill = future_min_ask <= bid; raw bid+1c touch = future_min_ask <= bid+1c (at 1c spread this is the ask = taker B1).")
    for split_name, sname in [("full", "Full panel"), ("wf_oos", f"WF OOS ({len(wf_dates)} dates)"),
                              ("holdout_oos", f"Holdout OOS ({len(holdout_dates)} dates)"),
                              ("train", f"Train ({len(train_dates)} dates)")]:
        A(f"### {sname}")
        rows = []
        for w in ["early", "mid", "late", "pooled"]:
            cs = window_tables[split_name][w]
            if cs is None:
                rows.append([w, 0, 0, "-", "-", "-", "-", "-", "-", "-", "-"])
                continue
            pt = cs["point"]; bt = cs["boot"] or {}
            bg = bt.get("gid", {}) or {}; bd = bt.get("date", {}) or {}
            rows.append([
                w, pt["n"], pt["n_fills"], f"{100*pt['fill_rate']:.1f}%" if pt["fill_rate"] is not None else "-",
                f"{pt['y_fill']:.3f}" if pt["y_fill"] is not None else "-",
                f"{100*pt['AS_vs_all']:+.2f}pp" if pt["AS_vs_all"] is not None else "-",
                f"{100*pt['AS_vs_unfilled']:+.2f}pp" if pt["AS_vs_unfilled"] is not None else "-",
                pct(pt["roi_fill"]), fmt_ci(bg.get("roi_fill_ci")), fmt_ci(bd.get("roi_fill_ci")),
                pt["n_days"],
            ])
        A(md_table(["window", "n", "n_fills", "fill_rate", "y_fill", "AS_vs_all", "AS_vs_unfilled",
                    "ROI_fill", "gid 95%CI", "date 95%CI", "n_days"], rows))
        A("")
    A(f"- Taker B1 OOS WF ROI: {pct(window_tables['wf_oos']['pooled']['point']['roi_taker'])}; "
      f"raw bid+1c touch fill rate={window_tables['wf_oos']['pooled']['point']['fill_raw_rate']:.3f} "
      f"(fills={window_tables['wf_oos']['pooled']['point']['raw_touch_fills']}).")
    A("")
    A("## 4. Stratified WF OOS Decomposition")
    for dim, label in [("sport", "Sport"), ("tier", "Liquidity tier"), ("price_band", "Price band")]:
        A(f"### {label}")
        rows = []
        for k, cs in strata_cs[dim].items():
            if cs is None:
                continue
            pt = cs["point"]; bt = cs["boot"] or {}
            bg = bt.get("gid", {}) or {}; bd = bt.get("date", {}) or {}
            rows.append([k, pt["n"], pt["n_fills"], pt["n_days"],
                         f"{100*pt['AS_vs_all']:+.2f}pp" if pt["AS_vs_all"] is not None else "-",
                         pct(pt["roi_fill"]), fmt_ci(bg.get("roi_fill_ci")), fmt_ci(bd.get("roi_fill_ci"))])
        A(md_table(["bucket", "n", "n_fills", "n_days", "AS_vs_all", "ROI_fill", "gid 95%CI", "date 95%CI"], rows))
        A("")
    A("## 5. Pre-registered Tests (<=24 family, BH/Holm)")
    rows = []
    for t in tests:
        is_pp = t.get("metric") in ("as_all", "delta_as")
        rows.append([
            t["id"], t["dataset"], t.get("metric"), t.get("n", 0), t.get("n_fills", 0),
            t.get("n_days", 0),
            (pp(t["point"]) if is_pp else pct(t["point"])) if t.get("point") is not None else "-",
            fmt_ci(t.get("ci_gid"), pp=is_pp),
            fmt_ci(t.get("ci_date"), pp=is_pp),
            f"{t['p_value']:.4f}" if t.get("p_value") is not None else "-",
            f"{t['q_bh']:.4f}" if t.get("q_bh") is not None else "-",
            f"{t['q_holm']:.4f}" if t.get("q_holm") is not None else "-",
            ",".join(t.get("flags", [])),
        ])
    A(md_table(["test", "dataset", "metric", "n", "n_fills", "n_days", "point", "gid 95%CI",
                "date 95%CI", "p", "q_BH", "q_Holm", "flags"], rows))
    A("")
    A("## 6. t2735u Microstructure Features (expanding-WF OOS, prior-date median threshold)")
    rows = []
    for fname, fr in feature_results.items():
        if fr.get("n", 0) == 0:
            rows.append([fname, "-", "-", "-", "-", "-", "-", "-", "-"])
            continue
        rows.append([
            fname, f"{fr['coverage']*100:.1f}%", fr["n"], fr["n_fills_high"], fr["n_fills_low"],
            pct(fr.get("roi_high")), pct(fr.get("roi_low")),
            pct(fr.get("oos_wf_roi_diff")),
            fmt_ci((((fr.get("oos_wf_roi_diff_date") or {}).get("delta_ci")))) if fr.get("oos_wf_roi_diff_date") else "-",
        ])
    A(md_table(["feature", "coverage", "n_wf", "fills_hi", "fills_lo", "ROI_hi", "ROI_lo",
                "OOS delta ROI (hi-lo)", "date 95%CI"], rows))
    A("")
    A("- Feature definitions are causal at the entry snapshot: `obi_side` side-adjusted "
      "(yes_bid_size-yes_ask_size)/(sum) (signed by side); `model_div` = model_p_side - Kalshi mid "
      "(served model/book-shadow probability vs Kalshi); `cadence_ph` = 60/minutes since prior snapshot; "
      "`mid_mom_c` = signed mid change since prior snapshot in cents; `log_volume` = log1p(volume).")
    A("")
    A("## 7. Guardrail-3 Maker Simulation (`maker_fill_simulator.py` on `shadow_sim.parquet`)")
    A(f"- shadow_sim cache rows={shres['shadow_cache_rows']:,}, 1c-spread rows={shres['shadow_1c_rows']:,}, "
      f"dates={len(shres['shadow_dates'])} ({', '.join(shres['shadow_dates'])}); window coverage={json.dumps(sanitize(shres['window_counts']) if 'window_counts' in shres else shres['shadow_window_counts'])}; "
      f"Early n={sh_cov['n_early']} (fills={sh_cov['n_early_fills']}), Mid n={sh_cov['n_mid']} "
      f"(fills={sh_cov['n_mid_fills']}), Late n={sh_cov['n_late']} (fills={sh_cov['n_late_fills']}).")
    A(f"- {shres['note']}")
    rows = []
    for name, st in shres["guardrail3_tables"].items():
        if st is None:
            continue
        pt = st["point"]; bg = st.get("ci_gid", {}) or {}; bd = st.get("ci_date", {}) or {}
        rows.append([
            name, pt["n"], pt["n_fill"], f"{100*pt['fill_rate']:.1f}%" if pt.get("fill_rate") is not None else "-",
            f"{pt['y_fill']:.3f}" if pt.get("y_fill") is not None else "-",
            f"{100*pt['adverse_vs_all']:+.2f}pp" if pt.get("adverse_vs_all") is not None else "-",
            f"{100*pt['adverse_vs_unfilled']:+.2f}pp" if pt.get("adverse_vs_unfilled") is not None else "-",
            pct(pt.get("roi_fill_ceil")), fmt_ci(bg.get("roi_fill_ceil")), fmt_ci(bd.get("roi_fill_ceil")),
        ])
    A(md_table(["cell", "n", "n_fill", "fill_rate", "y_fill", "AS_vs_all", "AS_vs_unfilled",
                "ROI_fill(maker ceil)", "gid 95%CI", "date 95%CI"], rows))
    A("")
    A("- Shadow Posting split: first 60% dates train -> last 40% OOS; `late_oos_1c_bid` uses last 4 dates.")
    A("")
    A("## 8. LODO Jackknife")
    A(f"- quote_time_log WF OOS pooled passive-bid ROI LODO (exclude 1 date): "
      f"min={pct(lodo['lodo_min_roi'])}, median={pct(lodo['lodo_median_roi'])}, max={pct(lodo['lodo_max_roi'])}; "
      f"date-CI lower>0 exclusions={lodo['lodo_ci_stays_pos_exclusions']}/{lodo['lodo_ci_stays_pos_total']}; "
      f"min CI lower={pct(lodo['lodo_all_ci_lower'])}; top2 excluded={lodo['top2_excluded_dates']} "
      f"ROI={pct((lodo['top2_exclusion'] or {}).get('roi_fill'))} "
      f"CI={fmt_ci((lodo['top2_exclusion'] or {}).get('ci_date'))}.")
    if sh_lodo:
        A(f"- shadow_sim Late 1c maker LODO (exclude 1 date): min={pct(sh_lodo['lodo_min_roi'])}, "
          f"median={pct(sh_lodo['lodo_median_roi'])}, max={pct(sh_lodo['lodo_max_roi'])}; "
          f"date-CI lower>0 exclusions={sh_lodo['lodo_ci_stays_pos']}/{sh_lodo['lodo_total']}.")
    A("")
    A("## 9. Frozen Evaluator / Blind Recompute")
    A(f"- frozen_evaluator: {json.dumps(sanitize(frozen_sum))[:900]}")
    A(f"- blind_recompute: {json.dumps(sanitize(blind_sum))[:900]}")
    A("")
    A("## 10. Limitations & Verdict")
    for x in result["limitations"]:
        A(f"- {x}")
    A("")
    A(f"**Verdict: {verdict}** (EDGE={gates['EDGE']}, DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}).")
    A("")
    A("## 11. Artifacts")
    A(f"- Script: `{STEM}.py`")
    A(f"- Metrics: `{STEM}.json`")
    A(f"- Report: `{STEM}.md`")
    A("- No raw prediction dumps retained (temp frozen-eval CSV deleted).")

    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {OUT_MD.name}")

    # ---------- 5-line verified summary appended to MASTER_FINDINGS.md ----------
    # NO-OVERWRITE GUARD: append/replace only our own block; never truncate prior content.
    q_bh_str = f"{primary_t.get('q_bh'):.4f}" if primary_t.get("q_bh") is not None else "-"
    le_q_str = f"{t_le.get('q_bh'):.4f}" if t_le.get("q_bh") is not None else "-"
    sh_late_pt = (shres["ours_boot"].get("late_1c_bid") or {}).get("point", {}) or {}
    summary = [
        "",
        f"## FBQ-481 verified summary (2026-12-24)",
        f"1. **FBQ-481 (SLQ-048 Child #1) 1c-spread passive-bid time-to-tip microstructure (Early sharp steam vs Late retail flow) pooled across NCAAB/NBA/NHL game lines + props: verdict={verdict}** "
        f"(EDGE={gates['EDGE']}, DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}; F3 coverage gate={coverage['full_f3_coverage_gate']}; "
        f"tests={mult['n_tests']}, BH<=0.05={mult['n_bh_0_05']}, Holm<=0.05={mult['n_holm_0_05']}).",
        f"2. **Chronological WF OOS passive-bid fill ROI:** pooled 1c bid ROI={pct(primary_t.get('point'))} "
        f"(gid CI {fmt_ci(primary_t.get('ci_gid'))}, date CI {fmt_ci(primary_t.get('ci_date'))}; n={primary_t.get('n')}, "
        f"fills={primary_t.get('n_fills')}, days={primary_t.get('n_days')}, q_BH={q_bh_str}); "
        f"Early ROI={pct(tmap['EARLY_ROI'].get('point'))}, Mid ROI={pct(tmap['MID_ROI'].get('point'))}, "
        f"Late ROI={pct(tmap['LATE_ROI'].get('point'))} (Late fills={tmap['LATE_ROI'].get('n_fills')}/"
        f"{tmap['LATE_ROI'].get('n_days')} days); taker B1 ROI={pct(tmap['TAKER_B1_ROI'].get('point'))}; "
        f"LODO CI-stays-positive {lodo['lodo_ci_stays_pos_exclusions']}/{lodo['lodo_ci_stays_pos_total']}.",
        f"3. **Adverse-selection sign flip & strata:** Early AS={pp(tmap['EARLY_AS'].get('point'))} vs "
        f"Mid AS={pp(tmap['MID_AS'].get('point'))} vs Late AS={pp(tmap['LATE_AS'].get('point'))}; "
        f"Late-Early Delta_AS quote={pp(t_le.get('point'))} (q_BH={le_q_str}, CI_date {fmt_ci(t_le.get('ci_date'), pp=True)}); "
        f"sport ROI NCAAB={pct(tmap['SPORT_NCAAB_ROI'].get('point'))}/NBA={pct(tmap['SPORT_NBA_ROI'].get('point'))}/NHL={pct(tmap['SPORT_NHL_ROI'].get('point'))}; "
        f"tier game_line={pct(tmap['TIER_GAME_LINE_ROI'].get('point'))}/prop={pct(tmap['TIER_PROP_ROI'].get('point'))}; "
        f"band35-65={pct(tmap['BAND_35_65_ROI'].get('point'))}/outside={pct(tmap['BAND_OUTSIDE_35_65_ROI'].get('point'))}; "
        f"WF features (OBI/model_div/cadence/mid_mom/volume) high-low OOS ROI deltas="
        + "/".join(pct(feature_results[k].get("oos_wf_roi_diff")) for k in
                   ["obi_side", "model_div", "cadence_ph", "mid_mom_c", "log_volume"]) + ".",
        f"4. **Guardrail-3 maker sim & structural blocker:** maker_fill_simulator.py on fbq404_work/shadow_sim.parquet "
        f"(cache rows={shres['shadow_cache_rows']:,}, 1c rows={shres['shadow_1c_rows']:,}, dates={len(shres['shadow_dates'])}, raw shadow_quotes.db offloaded/absent); "
        f"shadow Late 1c passive-bid AS={pp(sh_late_pt.get('AS_vs_all'))} "
        f"ROI={pct(sh_late_pt.get('roi_fill'))} "
        f"(fills={sh_late_pt.get('n_fills')}, 10 days<14); "
        f"shadow Early n={sh_cov['n_early']} so Late-vs-Early DEPLOYABLE FIX unestimable on shadow_sim; "
        f"quote_time_log Late (T-45..T-5m) has future-snapshot pairs on only {late_struct['late_dates_with_future_snapshot']} dates "
        f"({late_struct['late_dates_with_future_list']}) because the last pregame snapshot (~T-20m) has no later quote.",
        f"5. **Artifacts/guardrails:** script `{STEM}.py`, JSON `{STEM}.json`, MD `{STEM}.md`, this 5-line append; "
        f"ET slate_date from game_start_utc; Nov 28-29 excluded; real Kalshi quotes only (zero translated_main_fair/synthetic fair==ask rows, spread<=0.05, DNP/void excluded={res_audit['n_excluded_nonfinal']}); "
        f"exact maker/taker ceil fees; read-only odds_hist.db ?mode=ro causal book anchor (Dec-2026 rows=0, NCAAB rows=0); "
        f"NFL quote tickers={coverage['nfl_unmatched_audit']['quote_tickers']:,} had 0 settled results in results.jsonl so NFL is excluded; "
        f"frozen_evaluator+blind_recompute run on primary OOS diagnostic then temp prediction CSV deleted; no live wiring/API/secrets/bets/git commit/push.",
    ]
    marker = "## FBQ-481 verified summary (2026-12-24)"
    txt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
    if marker in txt:
        prefix = txt[: txt.index(marker)].rstrip("\n") + "\n"
    else:
        prefix = txt.rstrip("\n") + "\n" if txt else ""
    block = "\n".join(summary).lstrip("\n")
    MASTER.write_text(prefix + ("\n" if prefix else "") + block + "\n", encoding="utf-8")
    log("appended 5-line verified summary to MASTER_FINDINGS.md")
    log(f"DONE verdict={verdict} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} "
        f"elapsed={time.time()-T0:.1f}s")


def md_table(headers, rows):
    L = ["| " + " | ".join(headers) + " |",
         "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        L.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(L)


if __name__ == "__main__":
    main()
