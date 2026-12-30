#!/usr/bin/env python3
"""Round 605 compact outcome-free extract (streaming, low memory).

Reads the NBA `game_snapshots` tape (3,486 parquet files) one file at a time
and writes ONLY pregame `spreads` rows with the columns the preflight/worker
need. Outcome-free: no score, no outcome join, no fit.

Writes research/model_continuous/round_605/nba_spreads_extract.parquet and
extract_605_meta.json.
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
SRC = Path("/workspace/master-betting/data/odds_api_historical/game_snapshots/sport=nba")
COLS = ["snapshot_ts", "commence_time", "event_id", "home_team", "away_team",
        "bookmaker", "market", "outcome", "point", "price"]


def main():
    t0 = time.time()
    files = sorted(glob.glob(str(SRC / "*.parquet")))
    if not files:
        raise SystemExit(f"no parquet files under {SRC}")
    dst = ROOT / "nba_spreads_extract.parquet"
    if dst.exists():
        dst.unlink()
    writer = None
    rows_total = 0
    rows_sp_raw = 0
    rows_sp_pregame = 0
    events = set()
    books = set()
    written = 0
    for f in files:
        d = pd.read_parquet(f, columns=COLS)
        rows_total += int(len(d))
        if len(d) == 0:
            continue
        d = d[d["market"].astype(str) == "spreads"].copy()
        if len(d) == 0:
            continue
        rows_sp_raw += int(len(d))
        st = pd.to_datetime(d["snapshot_ts"], utc=True, errors="coerce")
        ct = pd.to_datetime(d["commence_time"], utc=True, errors="coerce")
        keep = st.notna() & ct.notna() & (st < ct)
        d = d[keep].copy()
        if len(d) == 0:
            continue
        d["snapshot_ts"] = st[keep].astype("datetime64[ns, UTC]")
        d["commence_time"] = ct[keep].astype("datetime64[ns, UTC]")
        pr = pd.to_numeric(d["price"], errors="coerce")
        pt = pd.to_numeric(d["point"], errors="coerce")
        d["price"] = pr.astype("float32")
        d["point"] = pt.astype("float32")
        keep2 = np.isfinite(d["price"]) & (d["price"] != 0) & np.isfinite(d["point"])
        d = d[keep2].copy()
        if len(d) == 0:
            continue
        rows_sp_pregame += int(len(d))
        events |= set(d["event_id"].astype(str).unique())
        books |= set(d["bookmaker"].astype(str).unique())
        table = pa.Table.from_pandas(d[COLS], preserve_index=False)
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
        "rows_spreads_raw": rows_sp_raw,
        "rows_spreads_pregame": rows_sp_pregame,
        "extract_rows": written,
        "extract_bytes": size,
        "events": len(events),
        "books": len(books),
        "seconds": round(time.time() - t0, 1),
    }
    (ROOT / "extract_605_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2), flush=True)


if __name__ == "__main__":
    main()
