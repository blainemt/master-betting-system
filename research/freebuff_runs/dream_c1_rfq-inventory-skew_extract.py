#!/usr/bin/env python3
"""Stage A: scan quote_time_log snapshot parquets and write a compact liquid pregame yes-book panel.

Read-only on shared inputs. Writes only inside research/freebuff_runs/dream_c1_rfq-inventory-skew_work/.
Lightweight streaming (one snapshot file at a time).
"""
import glob
import json
import os
import sys

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = "/workspace/master-betting"
WORK = os.path.join(ROOT, "research/freebuff_runs/dream_c1_rfq-inventory-skew_work")
OUT = os.path.join(WORK, "quote_panel_liquid.parquet")
META = os.path.join(WORK, "extract_meta.json")
SPREAD_MAX = 0.05
MAX_DATE = "2026-12-26"
MIN_DATE = "2026-12-03"

COLS = ["snapshot_ts_utc", "ticker", "side", "series", "sport", "game_key",
        "yes_bid", "yes_ask", "no_bid", "no_ask", "game_start_utc",
        "minutes_to_tip", "pregame", "ask_valid"]

os.makedirs(WORK, exist_ok=True)
files = sorted(glob.glob(os.path.join(ROOT,
    "research/model_continuous/quote_time_log/log/snap_*.parquet")))

raw_rows = 0
raw_tickers = set()
raw_dates = set()
kept_rows = 0
kept_tickers = set()
kept_dates = set()
raw_files = 0
writer = None
schema = None
batch = []
BATCH = 20

# coverage stats: unique snapshot files scanned, and per-date raw row counts
per_et_date_raw = {}

for i, f in enumerate(files):
    d = pd.read_parquet(f, columns=COLS)
    raw_files += 1
    raw_rows += len(d)
    raw_tickers.update(d["ticker"].dropna().unique().tolist())
    # raw coverage ET date from game_start_utc for pregame rows with a timestamp
    gs = pd.to_datetime(d["game_start_utc"], utc=True, errors="coerce")
    et_dates = gs.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    for dt, c in et_dates.value_counts(dropna=False).items():
        if isinstance(dt, str):
            raw_dates.add(dt)
            per_et_date_raw[dt] = per_et_date_raw.get(dt, 0) + int(c)

    x = d[(d["side"] == "yes") & (d["pregame"] == True) & (d["ask_valid"] == True)].copy()
    if len(x) == 0:
        continue
    x["ts"] = pd.to_datetime(x["snapshot_ts_utc"], utc=True)
    x["gst"] = pd.to_datetime(x["game_start_utc"], utc=True)
    x["slate_date"] = x["gst"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    x["snap_et_date"] = x["ts"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    for c in ("yes_bid", "yes_ask", "no_bid", "no_ask", "minutes_to_tip"):
        x[c] = pd.to_numeric(x[c], errors="coerce")
    x = x[(x["minutes_to_tip"] > 0)
          & (x["yes_bid"] > 0) & (x["yes_ask"] < 1)
          & (x["yes_ask"] > x["yes_bid"])
          & ((x["yes_ask"] - x["yes_bid"]) <= SPREAD_MAX + 1e-9)
          & (x["slate_date"] >= MIN_DATE) & (x["slate_date"] <= MAX_DATE)
          & (x["snap_et_date"] <= MAX_DATE)
          & x["gst"].notna()].copy()
    if len(x) == 0:
        continue
    x = x.sort_values(["ticker", "ts"]).drop_duplicates(["ticker", "ts"], keep="last")
    x["gid"] = x["game_key"].astype(str)
    out = pd.DataFrame({
        "ticker": x["ticker"].astype(str).to_numpy(),
        "ts_epoch": (x["ts"].dt.tz_convert("UTC").dt.tz_localize(None).astype("datetime64[s]").astype("int64")).to_numpy(np.int64),
        "slate_date": x["slate_date"].astype(str).to_numpy(),
        "series": x["series"].astype(str).to_numpy(),
        "sport": x["sport"].astype(str).to_numpy(),
        "gid": x["gid"].to_numpy(),
        "yes_bid": x["yes_bid"].astype(float).to_numpy(),
        "yes_ask": x["yes_ask"].astype(float).to_numpy(),
        "minutes_to_tip": x["minutes_to_tip"].astype(float).to_numpy(),
    })
    kept_rows += len(out)
    kept_tickers.update(out["ticker"].unique().tolist())
    kept_dates.update(out["slate_date"].unique().tolist())
    tbl = pa.Table.from_pandas(out, preserve_index=False)
    if writer is None:
        schema = tbl.schema
        writer = pq.ParquetWriter(OUT, schema, compression="zstd")
    batch.append(tbl)
    if len(batch) >= BATCH:
        writer.write_table(pa.concat_tables(batch))
        batch = []
    if (i + 1) % 100 == 0:
        print(f"scanned {i+1}/{len(files)} kept={kept_rows}", flush=True)

if batch:
    writer.write_table(pa.concat_tables(batch))
if writer is not None:
    writer.close()

meta = {
    "raw_files": raw_files,
    "raw_rows": raw_rows,
    "raw_unique_tickers": len(raw_tickers),
    "raw_et_dates": len([d for d in raw_dates if d]),
    "raw_et_date_min": min(raw_dates) if raw_dates else None,
    "raw_et_date_max": max(raw_dates) if raw_dates else None,
    "kept_rows": int(kept_rows),
    "kept_unique_tickers": int(len(kept_tickers)),
    "kept_et_dates": sorted(kept_dates),
    "kept_et_date_count": len(kept_dates),
    "output": OUT,
    "output_bytes": os.path.getsize(OUT) if os.path.exists(OUT) else 0,
}
with open(META, "w") as fh:
    json.dump(meta, fh, indent=2)
print(json.dumps(meta, indent=2))
