#!/usr/bin/env python3
"""Hourly supervised telemetry refresh loop.

Each cycle:
  1. Incremental backfill of new repo artifacts (combos, receipts, pools, ledgers, git, fleet state)
  2. Auto-grade pending candidate legs (local cache + optional public Kalshi GET)
  3. Sync SQLite index (research/telemetry/telemetry.db)
  4. Regenerate daily_tracker_<today>.{md,json} (+ latest)
  5. Write heartbeat to research/telemetry/heartbeat.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

def datetime_today():
    from research.telemetry.schema import now_pt
    return now_pt().date().isoformat()


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from research.telemetry.backfill import run_backfill
from research.telemetry.grade_and_join import auto_grade_pending
from research.telemetry.index import sync_index
from research.telemetry.schema import now_pt_iso

HB_PATH = ROOT / "research" / "telemetry" / "heartbeat.json"


def _write_hb(obj: dict) -> None:
    tmp = HB_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(obj, indent=2, default=str))
    os.replace(tmp, HB_PATH)


def run_once(fetch_kalshi: bool = True) -> dict:
    t0 = time.time()
    try:
        from research.telemetry.background import recover
        recover()
    except Exception:
        pass
    bf = run_backfill()
    ag = auto_grade_pending(fetch_kalshi=fetch_kalshi)
    idx = sync_index()
    review_error = None
    try:
        from research.telemetry.reviews import collect_reviews
        reviews = collect_reviews()
        sync_index()
    except Exception as exc:
        import traceback
        traceback.print_exc()
        reviews = {}
        review_error = f"{type(exc).__name__}: {exc}"
    from research.telemetry.pipeline import finish_refresh
    derived = finish_refresh()
    if review_error:
        derived.setdefault("errors", {})["reviews"] = review_error
    try:
        from research.telemetry.archive import archive_indexed
        from research.telemetry.index import DEFAULT_DB_PATH, DEFAULT_EVENTS_DIR
        derived["archive"] = archive_indexed(DEFAULT_EVENTS_DIR, DEFAULT_DB_PATH)
    except Exception as exc:
        derived.setdefault("errors", {})["archive"] = f"{type(exc).__name__}: {exc}"
    trk = {"date": datetime_today()}
    trk["md_path"] = str(ROOT / "research" / "telemetry" / f"daily_tracker_{trk['date']}.md")
    hb = {
        "at": now_pt_iso(),
        "seconds": round(time.time() - t0, 2),
        "backfill_new": bf.get("emitted_new", 0),
        "auto_graded": ag.get("newly_graded", 0),
        "indexed_new": idx.get("ingested", 0),
        "reviews": reviews,
        "derived": derived,
        "tracker_date": trk.get("date"),
        "tracker_md": trk.get("md_path"),
    }
    _write_hb(hb)
    return hb


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--interval", type=int, default=3600)
    ap.add_argument("--no-kalshi", action="store_true")
    args = ap.parse_args()
    while True:
        try:
            print(json.dumps(run_once(fetch_kalshi=not args.no_kalshi)), flush=True)
        except Exception as exc:
            import traceback
            traceback.print_exc()
            _write_hb({"at": now_pt_iso(), "error": repr(exc)})
        if not args.loop:
            break
        time.sleep(max(300, args.interval))


if __name__ == "__main__":
    main()
