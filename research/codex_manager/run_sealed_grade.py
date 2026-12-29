#!/usr/bin/env python3
"""Run r101/r119 sealed graders only at or after 2026-12-22 16:00 UTC. Paper only; no bets."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

UTC = dt.timezone.utc
SEAL = dt.datetime(2026, 12, 22, 16, tzinfo=UTC)
REPO = Path("/workspace/master-betting")
OUT = REPO / "research/codex_manager/grades"
LOG = REPO / "research/codex_manager/logs"


def now_utc() -> dt.datetime:
    return dt.datetime.now(UTC)


def write_json(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, sort_keys=True, default=str) + "\n")
    tmp.replace(path)


def refuse_early(round_id: str) -> dict:
    n = now_utc()
    return {
        "job": f"sealed_{round_id}",
        "status": "REFUSED_SEALED",
        "now_utc": n.isoformat(),
        "seal_utc": SEAL.isoformat(),
        "reason": f"{round_id} window is sealed until {SEAL.isoformat()}; no receipts or settlements were opened.",
    }


def grade_r101() -> dict:
    n = now_utc()
    if n < SEAL:
        return refuse_early("r101")
    sys.path.insert(0, str(REPO / "research/codex_buckwild_2026-11-17/round_101"))
    import p4  # noqa: E402

    # p4.grade also enforces GRADE_AFTER == SEAL
    result = p4.grade(now=n)
    return {
        "job": "sealed_r101",
        "status": result.get("status", "UNKNOWN"),
        "now_utc": n.isoformat(),
        "seal_utc": SEAL.isoformat(),
        "result": result,
        "note": "Backup to round_101/worker.py, which also grades after the seal. Output is written only under research/codex_manager/grades/; captures were not modified.",
    }


def grade_r119() -> dict:
    n = now_utc()
    if n < SEAL:
        return refuse_early("r119")
    schedule = REPO / "research/codex_manager/grades/r119_independent_schedule.json"
    if not schedule.is_file():
        return {
            "job": "sealed_r119",
            "status": "WAITING_INDEPENDENT_SCHEDULE",
            "now_utc": n.isoformat(),
            "seal_utc": SEAL.isoformat(),
            "reason": (
                "r119 grade.py requires an independently audited schedule "
                "(independent_verified is True, plus source and audit_note). "
                "Place that file at research/codex_manager/grades/r119_independent_schedule.json "
                "AFTER the seal, then re-run. This job did not open receipts or settlements."
            ),
            "expected_schedule": str(schedule),
        }
    sys.path.insert(0, str(REPO / "research/codex_buckwild_2026-11-17/round_119"))
    import grade as r119_grade  # noqa: E402
    import collector as c  # noqa: E402

    receipts = c.HERE / "receipts"
    result = r119_grade.grade(str(schedule), str(receipts), now=n)
    return {
        "job": "sealed_r119",
        "status": result.get("status", "UNKNOWN"),
        "now_utc": n.isoformat(),
        "seal_utc": SEAL.isoformat(),
        "schedule": str(schedule),
        "result": result,
        "note": "Receipts were not modified. promotion is left as the existing grader reports it.",
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("round_id", choices=["r101", "r119"])
    args = ap.parse_args()
    if args.round_id == "r101":
        out = grade_r101()
    else:
        out = grade_r119()
    stamp = now_utc().strftime("%Y%m%dT%H%M%SZ")
    dest = OUT / f"{args.round_id}_{out['status']}_{stamp}.json"
    write_json(dest, out)
    print(json.dumps({"wrote": str(dest), "status": out["status"]}, indent=2))
    # Non-zero only for unexpected errors; sealed refusal is an expected no-op.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
