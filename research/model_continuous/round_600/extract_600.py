#!/usr/bin/env python3
"""Round 600 compact outcome-free extract (streaming, low memory).

Reads the NCAAB `game_snapshots` tape (2,557 parquet files) one file at a time
and writes ONLY pregame `h2h` (moneyline; excludes `h2h_lay`) rows with the
columns the preflight/worker need. Streaming write via pyarrow keeps peak RSS
tiny. Outcome-free: no score, no outcome join, no fit.

Writes research/model_continuous/round_600/ncaab_h2h_extract.parquet and
extract_600_meta.json.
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
        "bookmaker", "market", "outcome", "price"]
CAT = ["event_id", "home_team", "away_team", "bookmaker", "outcome"]
OUT_COLS = ["snapshot_ts", "commence_time", "event_id", "home_team", "away_team",
            "bookmaker", "outcome", "price"]


def main():
    t0 = time.time()
    files = sorted(glob.glob(str(SRC / "*.parquet")))
    if not files:
        raise SystemExit(f"no parquet files under {SRC}")
    dst = ROOT / "ncaab_h2h_extract.parquet"
    if dst.exists():
        dst.unlink()
    writer = None
    rows_total = 0
    rows_h2h_raw = 0
    rows_h2h_pregame = 0
    events = set()
    books = set()
    written = 0
    for f in files:
        d = pd.read_parquet(f, columns=COLS)
        rows_total += int(len(d))
        if len(d) == 0:
            continue
        d = d[d["market"].astype(str) == "h2h"].copy()
        if len(d) == 0:
            continue
        rows_h2h_raw += int(len(d))
        st = pd.to_datetime(d["snapshot_ts"], utc=True, errors="coerce")
        ct = pd.to_datetime(d["commence_time"], utc=True, errors="coerce")
        keep = st.notna() & ct.notna() & (st < ct)
        d = d[keep].copy()
        if len(d) == 0:
            continue
        d["snapshot_ts"] = st[keep].astype("datetime64[ns, UTC]")
        d["commence_time"] = ct[keep].astype("datetime64[ns, UTC]")
        pr = pd.to_numeric(d["price"], errors="coerce")
        d["price"] = pr.astype("float32")
        d = d[np.isfinite(d["price"]) & (d["price"] != 0)].copy()
        if len(d) == 0:
            continue
        rows_h2h_pregame += int(len(d))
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
        "rows_h2h_raw": rows_h2h_raw,
        "rows_h2h_pregame": rows_h2h_pregame,
        "extract_rows": written,
        "extract_bytes": size,
        "events": len(events),
        "books": len(books),
        "seconds": round(time.time() - t0, 1),
    }
    (ROOT / "extract_600_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2), flush=True)


if __name__ == "__main__":
    main()
