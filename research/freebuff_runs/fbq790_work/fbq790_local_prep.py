#!/usr/bin/env python3
"""FBQ-790 local prep: compact F3 Kalshi panel + compact NBA pid->name map.

Lightweight, read-only inputs. Writes only under research/freebuff_runs/fbq790_work/.
Heavy model fitting/bootstrap runs on Agent37 from the compact outputs.
"""
from __future__ import annotations

import glob
import json
import time
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs/fbq790_work"
OUT.mkdir(parents=True, exist_ok=True)
QDIR = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
NBA_BASE = ROOT / "research/freebuff_runs/fs_nba_base.parquet"
BAD = {"2026-11-28", "2026-11-29"}


def log(msg: str) -> None:
    print(f"[fbq790-prep {time.strftime('%H:%M:%S')}] {msg}", flush=True)


def build_pid_map() -> None:
    t0 = time.time()
    df = pd.read_parquet(NBA_BASE, columns=["gid", "pid", "player", "date_et", "season"])
    df["gid"] = df["gid"].astype(str)
    df["pid"] = df["pid"].astype(str)
    df = df.drop_duplicates(["gid", "pid"])
    out = OUT / "nba_pid_map.parquet"
    df.to_parquet(out, index=False)
    log(f"pid map rows={len(df)} -> {out.name} in {time.time()-t0:.1f}s")


def build_f3() -> None:
    t0 = time.time()
    res = {}
    rows = 0
    binary = 0
    with open(RESULTS, encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            rows += 1
            tick = str(o.get("ticker", ""))
            r = str(o.get("result", "")).lower()
            if tick and o.get("status") == "finalized" and r in ("yes", "no"):
                binary += 1
                res[tick] = 1 if r == "yes" else 0
    log(f"results rows={rows} finalized_binary={binary} unique={len(res)}")
    files = sorted(glob.glob(str(QDIR / "*.parquet")))
    log(f"quote files={len(files)}")
    con = duckdb.connect()
    con.execute("SET memory_limit='512MB'")
    con.execute("SET threads=2")
    con.execute("SET preserve_insertion_order=false")
    con.register("res", pd.DataFrame({"ticker": list(res), "outcome": list(res.values())}))
    q = """
    WITH q AS (
      SELECT ticker, series, sport, market_type, game_key AS gid, game_id,
             side, bid, ask, line, minutes_to_tip, snapshot_ts_utc,
             player, model_p, model_source, injury_status, proj_minutes,
             game_start_utc,
             CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS slate_date,
             COUNT(*) OVER (PARTITION BY ticker, side) AS n_snap,
             date_diff('second',
               min(CAST(snapshot_ts_utc AS TIMESTAMPTZ)) OVER (PARTITION BY ticker, side),
               max(CAST(snapshot_ts_utc AS TIMESTAMPTZ)) OVER (PARTITION BY ticker, side)) / 60.0 AS span_min
      FROM read_parquet(?, union_by_name=true)
      WHERE pregame AND ask_valid AND side IN ('yes','no')
        AND bid > 0 AND ask > 0 AND ask < 1
        AND (ask - bid) BETWEEN 0 AND 0.05
        AND model_p IS NOT NULL
        AND minutes_to_tip BETWEEN 5 AND 240
        AND game_start_utc IS NOT NULL
    ), ranked AS (
      SELECT *, row_number() OVER (
        PARTITION BY ticker, side
        ORDER BY abs(minutes_to_tip - 30), snapshot_ts_utc) AS rn
      FROM q
    )
    SELECT r.ticker, r.side, r.series, r.sport, r.market_type, r.gid, r.game_id,
           CAST(r.slate_date AS VARCHAR) AS date,
           r.bid, r.ask, (r.bid + r.ask) / 2.0 AS mid,
           r.line, r.minutes_to_tip, r.snapshot_ts_utc,
           r.player, r.model_p, r.model_source, r.proj_minutes,
           r.n_snap, r.span_min, res.outcome
    FROM ranked r JOIN res USING(ticker)
    WHERE r.rn = 1
    """
    df = con.execute(q, [files]).fetchdf()
    con.close()
    df["ticker"] = df["ticker"].astype(str)
    df["gid"] = df["gid"].astype(str)
    df["side"] = df["side"].astype(str).str.lower()
    df["date"] = df["date"].astype(str)
    df["outcome"] = pd.to_numeric(df["outcome"], errors="coerce")
    df = df[df["outcome"].notna()].copy()
    df["outcome"] = df["outcome"].astype(int)
    out = OUT / "f3_panel_raw.parquet"
    df.to_parquet(out, index=False)
    dec = df[df["date"].between("2026-12-01", "2026-12-31") & ~df["date"].isin(BAD)].copy()
    summary = {
        "quote_files": len(files),
        "results_rows": rows,
        "finalized_binary_results": binary,
        "raw_rows": int(len(df)),
        "raw_dates": int(df["date"].nunique()),
        "dec_rows": int(len(dec)),
        "dec_et_dates": int(dec["date"].nunique()),
        "dec_date_min": str(dec["date"].min()) if len(dec) else None,
        "dec_date_max": str(dec["date"].max()) if len(dec) else None,
        "dec_games": int(dec["gid"].nunique()) if len(dec) else 0,
        "dec_tickers": int(dec["ticker"].nunique()) if len(dec) else 0,
        "dec_by_series": dec.groupby("series").size().to_dict() if len(dec) else {},
        "dec_by_side": dec["side"].value_counts().to_dict() if len(dec) else {},
        "elapsed_sec": round(time.time() - t0, 1),
    }
    (OUT / "f3_build_summary.json").write_text(json.dumps(summary, indent=2))
    log(f"f3 raw={len(df)} dec={len(dec)} dates={summary['dec_et_dates']} in {time.time()-t0:.1f}s")


if __name__ == "__main__":
    build_pid_map()
    build_f3()
