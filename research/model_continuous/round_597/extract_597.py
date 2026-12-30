#!/usr/bin/env python3
"""Round 597 compact outcome-free extract.

Reads the NCAAB `game_snapshots` spreads tape (2,557 parquet files) and keeps
ONLY pregame `spreads` rows with the 10 columns the preflight/worker need.
Outcome-free: no score, no outcome join, no fit. Writes
`research/model_continuous/round_597/ncaab_spreads_extract.parquet` so the
Agent37 upload is small and reliable.
"""
from __future__ import annotations

import glob
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
SRC = Path("/workspace/master-betting/data/odds_api_historical/game_snapshots/sport=ncaab")
COLS = ["snapshot_ts", "commence_time", "event_id", "home_team", "away_team",
        "bookmaker", "market", "outcome", "point", "price"]


def main():
    t0 = time.time()
    files = sorted(glob.glob(str(SRC / "*.parquet")))
    parts = []
    rows_total = 0
    rows_spread_raw = 0
    rows_spread_pregame = 0
    for f in files:
        d = pd.read_parquet(f, columns=COLS)
        rows_total += int(len(d))
        d = d[d["market"].astype(str) == "spreads"]
        if len(d) == 0:
            continue
        rows_spread_raw += int(len(d))
        st = pd.to_datetime(d["snapshot_ts"], utc=True, errors="coerce")
        ct = pd.to_datetime(d["commence_time"], utc=True, errors="coerce")
        keep = st.notna() & ct.notna() & (st < ct)
        d = d[keep].copy()
        if len(d) == 0:
            continue
        rows_spread_pregame += int(len(d))
        parts.append(d[COLS])
    out = pd.concat(parts, ignore_index=True)
    # compact dtypes
    out["point"] = pd.to_numeric(out["point"], errors="coerce").astype("float32")
    out["price"] = pd.to_numeric(out["price"], errors="coerce").astype("float32")
    dst = ROOT / "ncaab_spreads_extract.parquet"
    out.to_parquet(dst, index=False, compression="zstd")
    meta = {
        "files": len(files),
        "rows_total": rows_total,
        "rows_spread_raw": rows_spread_raw,
        "rows_spread_pregame": rows_spread_pregame,
        "extract_rows": int(len(out)),
        "extract_bytes": int(dst.stat().st_size),
        "events": int(out["event_id"].nunique()),
        "books": int(out["bookmaker"].nunique()),
        "seconds": round(time.time() - t0, 1),
    }
    (ROOT / "extract_597_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2), flush=True)


if __name__ == "__main__":
    main()
