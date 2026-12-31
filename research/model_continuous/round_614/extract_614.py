#!/usr/bin/env python3
"""Round 614 compact outcome-free extract (streaming, low memory).

Reads the NCAAF `game_snapshots` tape (3,495 parquet files) one file at a time
and writes ONLY pregame `spreads` rows (outcome is one of the two teams) with
the columns the preflight/worker need. Outcome-free: no score, no outcome
join, no fit.

Writes research/model_continuous/round_614/ncaaf_sph_extract.parquet and
extract_614_meta.json.
"""
from __future__ import annotations

import glob
import hashlib
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent
SRC = Path("/workspace/master-betting/data/odds_api_historical/game_snapshots/sport=ncaaf")
COLS = ["snapshot_ts", "commence_time", "event_id", "home_team", "away_team",
        "bookmaker", "market", "outcome", "point", "price"]


def main():
    t0 = time.time()
    files = sorted(glob.glob(str(SRC / "*.parquet")))
    if not files:
        raise SystemExit(f"no parquet files under {SRC}")
    names_hash = hashlib.sha256(
        "\n".join(Path(f).name for f in files).encode()
    ).hexdigest()
    dst = ROOT / "ncaaf_sph_extract.parquet"
    if dst.exists():
        dst.unlink()
    writer = None
    rows_total = 0
    rows_sp_raw = 0
    rows_sp_pre = 0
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
        st_k = st[keep]
        ct_k = ct[keep]
        d["snapshot_ts"] = st_k.astype("datetime64[ns, UTC]")
        d["commence_time"] = ct_k.astype("datetime64[ns, UTC]")
        pr = pd.to_numeric(d["price"], errors="coerce")
        d["price"] = pr.astype("float32")
        keep2 = np.isfinite(d["price"]) & (d["price"] != 0)
        d = d[keep2].copy()
        if len(d) == 0:
            continue
        oc = d["outcome"].astype(str)
        keep3 = (oc.to_numpy() == d["home_team"].astype(str).to_numpy()) | \
                (oc.to_numpy() == d["away_team"].astype(str).to_numpy())
        d = d[keep3].copy()
        if len(d) == 0:
            continue
        pt = pd.to_numeric(d["point"], errors="coerce")
        keep4 = np.isfinite(pt.to_numpy(dtype=float))
        d = d[keep4].copy()
        pt = pt[keep4]
        if len(d) == 0:
            continue
        d["point"] = pt.astype("float32")
        rows_sp_pre += int(len(d))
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
        "file_names_sha256": names_hash,
        "rows_total": rows_total,
        "rows_spreads_raw": rows_sp_raw,
        "rows_spreads_pregame": rows_sp_pre,
        "extract_rows": written,
        "extract_bytes": size,
        "events": len(events),
        "books": len(books),
        "seconds": round(time.time() - t0, 1),
    }
    (ROOT / "extract_614_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2), flush=True)


if __name__ == "__main__":
    main()
