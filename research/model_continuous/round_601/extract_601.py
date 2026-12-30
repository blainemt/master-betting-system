#!/usr/bin/env python3
"""Round 601 compact outcome-free extract (streaming, low memory).

Reads the NCAAB `game_snapshots` tape (2,557 parquet files) one file at a time
and writes ONLY pregame `totals` rows (Over/Under with finite point and price)
with the columns the preflight/worker need. Streaming write via pyarrow keeps
peak RSS tiny. Outcome-free: no score, no outcome join, no fit.

Writes research/model_continuous/round_601/ncaab_totals_extract.parquet and
extract_601_meta.json.
"""
from __future__ import annotations

import glob
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent
SRC = Path("/workspace/master-betting/data/odds_api_historical/game_snapshots/sport=ncaab")
COLS = ["snapshot_ts", "commence_time", "event_id", "home_team", "away_team",
        "bookmaker", "market", "outcome", "point", "price"]
OUT_COLS = ["snapshot_ts", "commence_time", "event_id", "home_team", "away_team",
            "bookmaker", "outcome", "point", "price"]


def main():
    t0 = time.time()
    files = sorted(glob.glob(str(SRC / "*.parquet")))
    if not files:
        raise SystemExit(f"no parquet files under {SRC}")
    dst = ROOT / "ncaab_totals_extract.parquet"
    if dst.exists():
        dst.unlink()
    writer = None
    rows_total = 0
    rows_totals_raw = 0
    rows_totals_pregame = 0
    events = set()
    books = set()
    written = 0
    for f in files:
        d = pd.read_parquet(f, columns=COLS)
        rows_total += int(len(d))
        if len(d) == 0:
            continue
        d = d[d["market"].astype(str) == "totals"].copy()
        if len(d) == 0:
            continue
        rows_totals_raw += int(len(d))
        st = pd.to_datetime(d["snapshot_ts"], utc=True, errors="coerce")
        ct = pd.to_datetime(d["commence_time"], utc=True, errors="coerce")
        keep = st.notna() & ct.notna() & (st < ct)
        d = d[keep].copy()
        if len(d) == 0:
            continue
        d["snapshot_ts"] = st[keep].astype("datetime64[ns, UTC]")
        d["commence_time"] = ct[keep].astype("datetime64[ns, UTC]")
        d["outcome"] = d["outcome"].astype(str)
        d = d[d["outcome"].isin(["Over", "Under"])].copy()
        if len(d) == 0:
            continue
        pr = pd.to_numeric(d["price"], errors="coerce")
        pt = pd.to_numeric(d["point"], errors="coerce")
        d["price"] = pr.astype("float32")
        d["point"] = pt.astype("float32")
        d = d[np.isfinite(d["price"]) & (d["price"] != 0) & np.isfinite(d["point"])].copy()
        if len(d) == 0:
            continue
        rows_totals_pregame += int(len(d))
        events |= set(d["event_id"].astype(str).unique())
        books |= set(d["bookmaker"].astype(str).unique())
        table = pa.Table.from_pandas(d[OUT_COLS], preserve_index=False)
        if writer is None:
            schema = table.schema
            writer = pq.ParquetWriter(str(dst), schema, compression="zstd")
        writer.write_table(table)
        written += int(len(d))
    if writer is not None:
        writer.close()
    size = int(dst.stat().st_size) if dst.exists() else 0
    meta = {
        "files": len(files),
        "rows_total": rows_total,
        "rows_totals_raw": rows_totals_raw,
        "rows_totals_pregame": rows_totals_pregame,
        "extract_rows": written,
        "extract_bytes": size,
        "events": len(events),
        "books": len(books),
        "seconds": round(time.time() - t0, 1),
    }
    (ROOT / "extract_601_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2), flush=True)


if __name__ == "__main__":
    main()
