"""Rebuild derived telemetry, enrich outcomes, export credits and write daily reports."""
from __future__ import annotations

import json
import traceback
import datetime as dt

from .canonical import Sources, rebuild
from .credits import export_credits, has_canonical
from .emit import REPO_ROOT
from .enrich import enrich_outcomes
from .games import GameIndex
from .index import DEFAULT_DB_PATH, open_ro
from .schema import now_pt


def finish_refresh():
    from .daily_tracker import build_daily_tracker
    out = {"errors": {}}

    def step(name, fn):
        try:
            out[name] = fn()
        except Exception as exc:
            traceback.print_exc()
            out["errors"][name] = f"{type(exc).__name__}: {exc}"
        return out.get(name)

    gi = GameIndex(REPO_ROOT)
    src = Sources(REPO_ROOT, gi)
    conn = open_ro(DEFAULT_DB_PATH)
    try:
        ready = has_canonical(conn)
    finally:
        conn.close()
    if not ready:
        step("canonical", lambda: rebuild(gi=gi, sources=src).get("canonical_legs"))
    step("box_enrichment", lambda: enrich_outcomes(gi=gi, sources=src))
    audit = step("canonical", lambda: rebuild(gi=gi, sources=src))
    if isinstance(audit, dict):
        out["canonical"] = {"legs": audit["canonical_legs"], "tickets": audit["canonical_ticket_status"]}
    del src, gi
    from .attribution_backfill import run as attribution_backfill
    attributed = step("attribution_backfill", attribution_backfill)
    if isinstance(attributed, dict):
        out["attribution_backfill"] = {
            "records_by_kind": attributed["records_by_kind"],
            "coverage": attributed["after"],
        }
    credits = step("credits", lambda: export_credits())
    if isinstance(credits, dict):
        out["credits"] = credits.get("records")
    now = now_pt()
    today = now.date()
    tracker = step("tracker", lambda: build_daily_tracker(today.isoformat()))
    # Late games finish after midnight; refresh yesterday's slate as well.
    step("previous_day", lambda: build_daily_tracker((today - dt.timedelta(days=1)).isoformat())["date"])
    # build_daily_tracker updates latest files; restore today's report as latest.
    if tracker:
        from pathlib import Path
        import os, shutil
        base = Path(REPO_ROOT) / "research/telemetry"
        for ext in ("md", "json"):
            srcp = base / f"daily_tracker_{today.isoformat()}.{ext}"
            dst = base / f"daily_tracker_latest.{ext}"
            tmp = base / f".daily_tracker_latest.{ext}.tmp"
            shutil.copyfile(srcp, tmp)
            os.replace(tmp, dst)
    return out


if __name__ == "__main__":
    print(json.dumps(finish_refresh(), indent=2, default=str))
