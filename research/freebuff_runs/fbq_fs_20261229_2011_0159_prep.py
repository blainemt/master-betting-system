#!/usr/bin/env python3
"""FBQ-FS-20261229-2011-0159 (family prop_markets_alt_lines; focus ALL): prep.

Lightweight local prep only (<512 MB). Copies already-derived compact prop
alt-ladder panels into this study's work dir, builds a compact cross-sport
Dec-2026 real-Kalshi F3 pregame panel from the read-only quote_time_log, and
writes coverage_audit.json + meta.json.

Research only. Read-only derived inputs; no SQLite opened; no bets/APIs;
no live model edits; no git commit/push. All data used ET slate_date <= 2026-12-26.
All new files stay inside research/freebuff_runs/.
"""
from __future__ import annotations

import glob
import json
import shutil
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
FR = ROOT / "research/freebuff_runs"
STUDY = "FBQ-FS-20261229-2011-0159"
WORK = FR / "fbq_fs_20261229_2011_0159_work"
INP = WORK / "inputs"
INP.mkdir(parents=True, exist_ok=True)

MAX_DATE = "2026-12-26"
MIN_DATE = "2026-12-03"
BAD_MMDD = {"11-28", "11-29"}
SPREAD_MAX = 0.05
QTL_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
RESULTS_JSONL = ROOT / "research/forward_tracker/results.jsonl"
T0 = time.time()


def log(msg: str) -> None:
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


def copy_input(src: Path, name: str) -> dict:
    dst = INP / name
    if not dst.exists():
        shutil.copy2(src, dst)
    n_rows = None
    try:
        import pyarrow.parquet as pq
        n_rows = int(pq.ParquetFile(dst).metadata.num_rows)
    except Exception:
        pass
    return {"src": str(src), "dst": str(dst), "rows": n_rows}


def load_results():
    res = {}
    rows = 0
    dec = 0
    dts = set()
    tickers = set()
    with open(RESULTS_JSONL) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            rows += 1
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                t = str(o.get("ticker", ""))
                s = str(o.get("settled", ""))
                if s.startswith("2026-12") and s[:10] <= MAX_DATE:
                    dec += 1
                    dts.add(s[:10])
                    tickers.add(t)
                if t:
                    res[t] = int(o["result"] == "yes")
    summary = {
        "results_rows": rows,
        "dec2026_finalized_le_cutoff": dec,
        "settled_dates": len(dts),
        "unique_tickers": len(tickers),
        "date_min": min(dts) if dts else None,
        "date_max": max(dts) if dts else None,
    }
    return res, summary


def build_f3_full(res):
    import duckdb

    files = sorted(glob.glob(QTL_GLOB))
    farr = "[" + ",".join("'" + p.replace("'", "''") + "'" for p in files) + "]"
    con = duckdb.connect(config={"memory_limit": "160MB", "threads": 1})

    qcov = con.execute(f"""
      SELECT COUNT(*) rows, COUNT(DISTINCT ticker) legs,
             COUNT(DISTINCT CAST(timezone('America/New_York',
                 CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
             MIN(CAST(timezone('America/New_York',
                 CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
             MAX(CAST(timezone('America/New_York',
                 CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
      FROM read_parquet({farr}, union_by_name=true)
      WHERE pregame
        AND CAST(timezone('America/New_York',
                CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)
            BETWEEN DATE '2026-12-03' AND DATE '2026-12-26'
    """).fetchdf().iloc[0].to_dict()
    qcov = {k: (str(v)[:10] if k in ("d0", "d1") else int(v)) for k, v in qcov.items()}
    log(f"quote_time_log Dec-2026 ET coverage: {qcov}")

    q = f"""
      WITH b AS (
        SELECT ticker, series, sport, market_type, event_ticker, game_key,
               game_id, line, kalshi_title, yes_sub_title, strike_type,
               player, team, game_start_utc, game_date_pt,
               CAST(timezone('America/New_York',
                   CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS slate_date,
               minutes_to_tip, snapshot_ts_utc,
               yes_bid, yes_ask, no_bid, no_ask, yes_bid_size, yes_ask_size,
               volume, open_interest, model_p, model_p_raw, proj_minutes,
               injury_status, main_line_rank,
               row_number() OVER (
                   PARTITION BY ticker
                   ORDER BY minutes_to_tip ASC, snapshot_ts_utc DESC
               ) rn
        FROM read_parquet({farr}, union_by_name=true)
        WHERE pregame AND ask_valid
          AND lower(side) = 'yes'
          AND minutes_to_tip BETWEEN 5 AND 240
          AND game_start_utc IS NOT NULL
          AND CAST(timezone('America/New_York',
                  CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)
              BETWEEN DATE '2026-12-03' AND DATE '2026-12-26'
      )
      SELECT * EXCLUDE(rn) FROM b WHERE rn = 1
    """
    df = con.execute(q).fetchdf()
    con.close()
    log(f"F3 latest-pregame rows (all series, side=yes): {len(df):,}")

    df["slate_date"] = pd.to_datetime(df["slate_date"]).dt.strftime("%Y-%m-%d")
    for c in ["line", "yes_bid", "yes_ask", "no_bid", "no_ask", "minutes_to_tip",
              "model_p", "model_p_raw", "proj_minutes", "main_line_rank",
              "volume", "open_interest"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    for c in ["yes_ask", "no_ask", "yes_bid", "no_bid"]:
        df[c] = df[c].round(4)
    df["spr_yes"] = (df["yes_ask"] - df["yes_bid"]).clip(lower=0)
    df["spr_no"] = (df["no_ask"] - df["no_bid"]).clip(lower=0)
    df["result_yes"] = df["ticker"].map(res)
    df = df[df["result_yes"].notna()].copy()
    df["result_yes"] = df["result_yes"].astype(int)

    ok = (
        df["yes_ask"].between(0.01, 0.99) & df["no_ask"].between(0.01, 0.99)
        & (df["yes_bid"] >= 0.0) & (df["no_bid"] >= 0.0)
        & (df["spr_yes"] <= SPREAD_MAX + 1e-9) & (df["spr_no"] <= SPREAD_MAX + 1e-9)
        & (df["slate_date"] >= MIN_DATE) & (df["slate_date"] <= MAX_DATE)
        & (~df["slate_date"].str[5:10].isin(BAD_MMDD))
    )
    df = df[ok].copy()
    df["spread"] = np.maximum(df["spr_yes"], df["spr_no"])
    df["mid_yes"] = (df["yes_bid"] + df["yes_ask"]) / 2.0
    df["fair_yes"] = (df["mid_yes"] + 1.0 - (df["no_bid"] + df["no_ask"]) / 2.0) / 2.0
    df["ask_yes"] = df["yes_ask"]
    df["ask_no"] = df["no_ask"]
    df["y_yes"] = df["result_yes"].astype(float)
    df["date"] = df["slate_date"]

    # ET date consistency check from game_start_utc
    gs = pd.to_datetime(df["game_start_utc"], utc=True, errors="coerce")
    etd = gs.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    df["et_date_check"] = etd
    et_mismatch = int((etd != df["date"]).sum())
    snap_ok = (pd.to_datetime(df["snapshot_ts_utc"], utc=True, errors="coerce") < gs).mean()

    keep = [
        "ticker", "series", "sport", "market_type", "event_ticker", "game_key",
        "game_id", "line", "kalshi_title", "yes_sub_title", "strike_type",
        "player", "team", "game_start_utc", "game_date_pt", "slate_date", "date",
        "minutes_to_tip", "snapshot_ts_utc", "yes_bid", "yes_ask", "no_bid",
        "no_ask", "ask_yes", "ask_no", "mid_yes", "fair_yes", "spread",
        "volume", "open_interest", "model_p", "model_p_raw", "proj_minutes",
        "injury_status", "main_line_rank", "y_yes",
    ]
    out = df[keep].copy()
    out.to_parquet(INP / "f3_full_panel.parquet", index=False)
    log(f"f3_full_panel wrote rows={len(out):,} tickers={out.ticker.nunique():,} "
        f"dates={out.date.nunique()} span={out.date.min()}..{out.date.max()}")

    block = {
        "rows": int(len(out)),
        "tickers": int(out["ticker"].nunique()),
        "et_dates": int(out["date"].nunique()),
        "date_min": str(out["date"].min()),
        "date_max": str(out["date"].max()),
        "et_date_mismatch_vs_game_start_utc": et_mismatch,
        "snapshot_before_game_start_share": float(snap_ok),
        "by_sport_series": {f"{k[0]}|{k[1]}": int(v) for k, v in
                            out.groupby(["sport", "series"]).size().items()},
        "fair_eq_ask_rate": float((out["fair_yes"] - out["ask_yes"]).abs().lt(1e-6).mean()),
        "ask_yes_range": [float(out["ask_yes"].min()), float(out["ask_yes"].max())],
        "spread_max": float(out["spread"].max()),
        "minutes_to_tip_min": float(out["minutes_to_tip"].min()),
        "minutes_to_tip_max": float(out["minutes_to_tip"].max()),
    }
    return out, qcov, block


def main() -> None:
    copies = {}
    for name, src in {
        "hist_alt_panel.parquet": FR / "fbq_fs_20261228_1935_0039_work/inputs/hist_alt_panel.parquet",
        "f3_alt_panel.parquet": FR / "fbq_fs_20261228_1935_0039_work/inputs/f3_alt_panel.parquet",
    }.items():
        copies[name] = copy_input(src, name)
        log(f"input {name}: rows={copies[name]['rows']} src={src}")

    res, res_summary = load_results()
    log(f"results.jsonl: {res_summary}")

    f3_full, qcov, f3_full_block = build_f3_full(res)
    del f3_full

    h = pd.read_parquet(INP / "hist_alt_panel.parquet")
    f3 = pd.read_parquet(INP / "f3_alt_panel.parquet")
    h["date"] = h["date"].astype(str)
    f3["date"] = f3["date"].astype(str)
    h["y_consistency"] = (h["y_yes"].astype(float) == (h["actual"] > h["line"]).astype(float))
    hist_block = {
        "rows_all_rungs": int(len(h)),
        "rows_main": int((h["rung_bucket"] == "main").sum()),
        "rows_near": int((h["rung_bucket"] == "near").sum()),
        "rows_far": int((h["rung_bucket"] == "far").sum()),
        "dates": int(h["date"].nunique()),
        "date_min": str(h["date"].min()),
        "date_max": str(h["date"].max()),
        "seasons": {str(k): int(v) for k, v in h["season"].value_counts().sort_index().items()},
        "by_sport_market": {f"{k[0]}|{k[1]}": int(v) for k, v in
                            h.groupby(["sport", "market"]).size().items()},
        "fair_eq_ask_rate": float((h["fair_yes"] - h["ask_yes"]).abs().lt(1e-6).mean()),
        "y_consistency_rate": float(h["y_consistency"].mean()),
        "ask_yes_range": [float(h["ask_yes"].min()), float(h["ask_yes"].max())],
        "ask_no_range": [float(h["ask_no"].min()), float(h["ask_no"].max())],
    }
    f3_block = {
        "rows_all_rungs": int(len(f3)),
        "rows_main": int((f3["rung_bucket"] == "main").sum()),
        "rows_near": int((f3["rung_bucket"] == "near").sum()),
        "rows_far": int((f3["rung_bucket"] == "far").sum()),
        "tickers": int(f3["ticker"].nunique()),
        "date_min": str(f3["date"].min()),
        "date_max": str(f3["date"].max()),
        "et_dates": int(f3["date"].nunique()),
        "games": int(f3["game_id"].nunique()),
        "by_sport_market": {f"{k[0]}|{k[1]}": int(v) for k, v in
                            f3.groupby(["sport", "market"]).size().items()},
        "fair_eq_ask_rate": float((f3["fair_yes"] - f3["ask_yes"]).abs().lt(1e-6).mean()),
        "date_definition": "game_start_utc converted to America/New_York slate_date",
    }

    cov = {
        "study_id": STUDY,
        "family": "prop_markets_alt_lines",
        "max_date_used": MAX_DATE,
        "quote_time_log": {"quote_files": len(glob.glob(QTL_GLOB)), **qcov},
        "results_jsonl": res_summary,
        "multi_date_gate_15dates_23klegs": bool(
            qcov.get("et_dates", 0) >= 15 and qcov.get("legs", 0) >= 23000
            and res_summary["dec2026_finalized_le_cutoff"] >= 23000),
        "f3_full_panel": f3_full_block,
        "f3_prop_panel": f3_block,
        "hist_prop_panel": hist_block,
        "inputs_copied": copies,
    }
    (INP / "coverage_audit.json").write_text(json.dumps(cov, indent=2))
    meta = {
        "study_id": STUDY,
        "family": "prop_markets_alt_lines",
        "focus_sport": "ALL",
        "objective": ("New walk-forward prop alt-line variants across NBA/NFL/NHL historical "
                      "real-vig consensus ladders + Dec-2026 real Kalshi props and NCAAB extreme "
                      "alt spreads; near-miss/adjacent rungs and exact inverse sides."),
        "max_date_used": MAX_DATE,
        "inputs": copies,
    }
    (INP / "meta.json").write_text(json.dumps(meta, indent=2))
    log(f"coverage gate={cov['multi_date_gate_15dates_23klegs']} "
        f"f3_full dates={f3_full_block['et_dates']} tickers={f3_full_block['tickers']} "
        f"f3_prop rows={f3_block['rows_all_rungs']} dates={f3_block['et_dates']} "
        f"hist rows={hist_block['rows_all_rungs']}")
    log(f"f3_full by sport/series={f3_full_block['by_sport_series']}")


if __name__ == "__main__":
    main()
