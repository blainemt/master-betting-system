#!/usr/bin/env python3
"""Round 617 compact outcome-free extract (streaming, low memory).

Reads the NBA + NHL `event_odds/kind=close_alts` tape one file at a time and
writes ONLY `market == "alternate_spreads"` rows in the PT-date window
[2024-09-01, 2026-09-01) whose outcome is the file's home_team or away_team,
with finite nonzero price and finite point. Outcome-free: no score, no outcome
join, no fit.

Writes research/model_continuous/round_617/alt_spreads_617_extract.parquet and
extract_617_meta.json.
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
SRC_ROOT = ROOT / "data/odds_api_historical/event_odds"
SPORTS = ["nba", "nhl"]
WIN_START, WIN_END = "2024-09-01", "2026-09-01"
COLS = ["event_id", "snapshot_ts", "commence_time", "home_team", "away_team",
        "bookmaker", "market", "outcome", "point", "price"]
OUT_COLS = ["sport", "event_id", "commence_time", "home_team", "away_team",
            "pt_date", "bookmaker", "side", "point", "price"]


def main():
    t0 = time.time()
    dst = ROUND / "alt_spreads_617_extract.parquet"
    if dst.exists():
        dst.unlink()
    writer = None
    per_sport = {}
    for sport in SPORTS:
        files = sorted(glob.glob(str(SRC_ROOT / f"sport={sport}" / "kind=close_alts" / "*.parquet")))
        names_hash = hashlib.sha256("\n".join(Path(f).name for f in files).encode()).hexdigest()
        stats = {
            "files": len(files), "file_names_sha256": names_hash,
            "files_no_alt_spreads": 0, "files_bad": 0, "files_out_of_window": 0,
            "files_multi_event": 0, "raw_alt_spreads_rows": 0,
            "rows_in_window": 0, "rows_kept": 0, "events": 0, "books": 0,
        }
        events = set()
        books = set()
        for f in files:
            try:
                t = pq.read_table(f, columns=COLS,
                                  filters=[("market", "=", "alternate_spreads")])
            except Exception:
                stats["files_bad"] += 1
                continue
            if t.num_rows == 0:
                stats["files_no_alt_spreads"] += 1
                continue
            d = t.to_pandas()
            stats["raw_alt_spreads_rows"] += int(len(d))
            if d["event_id"].nunique() != 1:
                stats["files_multi_event"] += 1
            ct = pd.to_datetime(d["commence_time"].iloc[0], utc=True, errors="coerce")
            if pd.isna(ct):
                continue
            pt_date = ct.tz_convert("America/Los_Angeles").strftime("%Y-%m-%d")
            if not (WIN_START <= pt_date < WIN_END):
                stats["files_out_of_window"] += 1
                continue
            stats["rows_in_window"] += int(len(d))
            home = str(d["home_team"].iloc[0])
            away = str(d["away_team"].iloc[0])
            oc = d["outcome"].astype(str)
            is_home = oc.to_numpy() == home
            is_away = oc.to_numpy() == away
            m = is_home | is_away
            if not m.any():
                continue
            d = d[m].copy()
            d["side"] = np.where(is_home[m], "home", "away")
            pr = pd.to_numeric(d["price"], errors="coerce")
            pt = pd.to_numeric(d["point"], errors="coerce")
            keep = np.isfinite(pr) & (pr != 0) & np.isfinite(pt)
            d = d[keep].copy()
            if len(d) == 0:
                continue
            out = pd.DataFrame({
                "sport": sport,
                "event_id": d["event_id"].astype(str).to_numpy(),
                "commence_time": d["commence_time"].astype(str).to_numpy(),
                "home_team": d["home_team"].astype(str).to_numpy(),
                "away_team": d["away_team"].astype(str).to_numpy(),
                "pt_date": pt_date,
                "bookmaker": d["bookmaker"].astype(str).to_numpy(),
                "side": d["side"].astype(str).to_numpy(),
                "point": pd.to_numeric(d["point"], errors="coerce").astype("float32").to_numpy(),
                "price": pd.to_numeric(d["price"], errors="coerce").astype("float32").to_numpy(),
            })
            stats["rows_kept"] += int(len(out))
            events |= set(out["event_id"].unique())
            books |= set(out["bookmaker"].unique())
            table = pa.Table.from_pandas(out[OUT_COLS], preserve_index=False)
            if writer is None:
                schema = table.schema
                writer = pq.ParquetWriter(str(dst), schema, compression="zstd")
            writer.write_table(table)
        stats["events"] = int(len(events))
        stats["books"] = int(len(books))
        per_sport[sport] = stats
        print(sport, stats, flush=True)
    if writer is not None:
        writer.close()
    meta = {
        "sports": SPORTS,
        "window_pt": [WIN_START, WIN_END],
        "by_sport": per_sport,
        "extract_bytes": int(dst.stat().st_size) if dst.exists() else 0,
        "seconds": round(time.time() - t0, 1),
    }
    (ROUND / "extract_617_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2), flush=True)


if __name__ == "__main__":
    main()
