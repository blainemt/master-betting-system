#!/usr/bin/env python3
"""Round 620 compact outcome-free extract (streaming, low memory).

Reads the NCAAF `event_odds/kind=close_alts` tape (2,816 files) one file at a
time and writes ONLY `market == "alternate_totals"` rows in the PT-date window
[2024-08-01, 2027-01-01) whose outcome is Over or Under, with a strict pregame
snapshot (`snapshot_ts < commence_time`), finite nonzero price and finite
point. Outcome-free: no score, no outcome join, no fit.

Writes research/model_continuous/round_620/alt_totals_620_extract.parquet and
extract_620_meta.json.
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

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
SRC = ROOT / "data/odds_api_historical/event_odds/sport=ncaaf/kind=close_alts"
SPORT = "ncaaf"
WIN_START, WIN_END = "2024-08-01", "2027-01-01"
COLS = ["event_id", "snapshot_ts", "commence_time", "home_team", "away_team",
        "bookmaker", "market", "outcome", "point", "price"]
OUT_COLS = ["sport", "event_id", "commence_time", "home_team", "away_team",
            "pt_date", "bookmaker", "side", "point", "price"]


def main():
    t0 = time.time()
    dst = ROUND / "alt_totals_620_extract.parquet"
    if dst.exists():
        dst.unlink()
    writer = None
    files = sorted(glob.glob(str(SRC / "*.parquet")))
    names_hash = hashlib.sha256("\n".join(Path(f).name for f in files).encode()).hexdigest()
    stats = {
        "files": len(files), "file_names_sha256": names_hash,
        "files_no_alt_totals": 0, "files_bad": 0, "files_out_of_window": 0,
        "files_multi_event": 0, "files_bad_commence": 0,
        "raw_alt_totals_rows": 0, "rows_not_over_under": 0,
        "rows_snapshot_at_or_after_commence": 0,
        "rows_in_window": 0, "rows_kept": 0,
        "events": 0, "books": 0,
    }
    events = set()
    books = set()
    for f in files:
        try:
            t = pq.read_table(f, columns=COLS,
                              filters=[("market", "=", "alternate_totals")])
        except Exception:
            stats["files_bad"] += 1
            continue
        if t.num_rows == 0:
            stats["files_no_alt_totals"] += 1
            continue
        d = t.to_pandas()
        stats["raw_alt_totals_rows"] += int(len(d))
        if d["event_id"].nunique() != 1:
            stats["files_multi_event"] += 1
        ct = pd.to_datetime(d["commence_time"].iloc[0], utc=True, errors="coerce")
        if pd.isna(ct):
            stats["files_bad_commence"] += 1
            continue
        pt_date = ct.tz_convert("America/Los_Angeles").strftime("%Y-%m-%d")
        if not (WIN_START <= pt_date < WIN_END):
            stats["files_out_of_window"] += 1
            continue
        stats["rows_in_window"] += int(len(d))
        oc = d["outcome"].astype(str)
        side = oc.str.lower()
        m = side.isin(["over", "under"]).to_numpy()
        stats["rows_not_over_under"] += int((~m).sum())
        d = d[m].copy()
        d["side"] = side[m].to_numpy()
        if len(d) == 0:
            continue
        sn = pd.to_datetime(d["snapshot_ts"], utc=True, errors="coerce")
        cm = pd.to_datetime(d["commence_time"], utc=True, errors="coerce")
        # Strict pregame rule (frozen for round 620): keep ONLY rows with
        # snapshot_ts < commence_time. 136 of 2,756 events have their only
        # alternate_totals snapshot at/after scheduled kickoff (mostly ~40s
        # capture latency, 9 >5 min, 1 at 180 min); those events are excluded
        # so no in-play information can enter the closing-line proxy.
        pg = (sn.notna() & cm.notna() & (sn < cm)).to_numpy()
        stats["rows_snapshot_at_or_after_commence"] += int((~pg).sum())
        late = (sn - cm).dt.total_seconds() / 60.0
        if len(d) and np.isfinite(late.max()):
            stats["max_snapshot_after_commence_min"] = round(float(max(
                stats.get("max_snapshot_after_commence_min", -1e9), late.max())), 3)
        d = d[pg].copy()
        if len(d) == 0:
            continue
        pr = pd.to_numeric(d["price"], errors="coerce")
        pt = pd.to_numeric(d["point"], errors="coerce")
        keep = np.isfinite(pr) & (pr != 0) & np.isfinite(pt)
        d = d[keep].copy()
        if len(d) == 0:
            continue
        out = pd.DataFrame({
            "sport": SPORT,
            "event_id": d["event_id"].astype(str).to_numpy(),
            "commence_time": d["commence_time"].astype(str).to_numpy(),
            "home_team": d["home_team"].astype(str).to_numpy(),
            "away_team": d["away_team"].astype(str).to_numpy(),
            "pt_date": pt_date,
            "bookmaker": d["bookmaker"].astype(str).to_numpy(),
            "side": d["side"].astype(str).to_numpy(),
            "point": pd.to_numeric(d["point"], errors="coerce").astype("float64").to_numpy(),
            "price": pd.to_numeric(d["price"], errors="coerce").astype("float64").to_numpy(),
        })
        stats["rows_kept"] += int(len(out))
        events |= set(out["event_id"].unique())
        books |= set(out["bookmaker"].unique())
        table = pa.Table.from_pandas(out[OUT_COLS], preserve_index=False)
        if writer is None:
            schema = table.schema
            writer = pq.ParquetWriter(str(dst), schema, compression="zstd")
        writer.write_table(table)
    if writer is not None:
        writer.close()
    stats["events"] = int(len(events))
    stats["books"] = int(len(books))
    meta = {
        "sport": SPORT,
        "window_pt": [WIN_START, WIN_END],
        "stats": stats,
        "extract_bytes": int(dst.stat().st_size) if dst.exists() else 0,
        "seconds": round(time.time() - t0, 1),
    }
    (ROUND / "extract_620_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2), flush=True)


if __name__ == "__main__":
    main()
