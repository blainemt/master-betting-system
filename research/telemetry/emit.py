"""Tiny, zero-dependency, non-blocking emit() helper for any lane.

Usage:
    from research.telemetry import emit
    emit("candidate_leg", {"ticker": "...", "side": "yes", "model_p": 0.91, "ask": 0.88})

Guarantees:
- Append-only JSONL partitioned by PT day under research/telemetry/events/YYYY-MM-DD.jsonl
- Safe under concurrent writers via fcntl.flock + O_APPEND
- Never raises by default (raise_on_error=False), so logging failures never block placement or grading.
"""
from __future__ import annotations

import fcntl
import json
import os
from collections import defaultdict
from pathlib import Path
from typing import Iterable

from .schema import build_envelope

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EVENTS_DIR = REPO_ROOT / "research" / "telemetry" / "events"


def _events_dir(events_dir: str | Path | None = None) -> Path:
    env_override = os.environ.get("TELEMETRY_EVENTS_DIR")
    if events_dir is not None:
        return Path(events_dir)
    if env_override:
        return Path(env_override)
    return DEFAULT_EVENTS_DIR


def _append_lines(path: Path, lines: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    blob = "".join(lines).encode("utf-8")
    while True:
        fd = os.open(str(path), os.O_CREAT | os.O_WRONLY | os.O_APPEND, 0o644)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            # A completed day may have been archived while this writer waited.
            if os.fstat(fd).st_nlink == 0:
                continue
            view = memoryview(blob)
            while view:
                written = os.write(fd, view)
                if written <= 0:
                    raise OSError("telemetry append wrote no bytes")
                view = view[written:]
            return
        finally:
            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
            finally:
                os.close(fd)


def emit(
    event_type: str,
    payload: dict,
    *,
    ts_pt: str | None = None,
    slate_date: str | None = None,
    source: str | None = None,
    event_id: str | None = None,
    events_dir: str | Path | None = None,
    raise_on_error: bool = False,
) -> dict | None:
    """Append one schema-versioned telemetry event. Returns envelope dict or None on suppressed error."""
    try:
        env = build_envelope(
            event_type,
            payload,
            ts_pt=ts_pt,
            slate_date=slate_date,
            source=source,
            event_id=event_id,
        )
        from .attribution import ensure_event_agent
        env = ensure_event_agent(env)
        out_path = _events_dir(events_dir) / f"{env['day']}.jsonl"
        _append_lines(out_path, [json.dumps(env, separators=(",", ":"), default=str) + "\n"])
        return env
    except Exception:
        if raise_on_error:
            raise
        return None


def emit_batch(
    envelopes: Iterable[dict],
    *,
    events_dir: str | Path | None = None,
    raise_on_error: bool = False,
) -> int:
    """Append pre-built envelopes (or tuples of (event_type, payload)) partitioned by day.

    Returns count of written events.
    """
    try:
        by_day: dict[str, list[str]] = defaultdict(list)
        count = 0
        for item in envelopes:
            if isinstance(item, tuple):
                etype, payload = item[0], item[1]
                kw = item[2] if len(item) > 2 else {}
                env = build_envelope(etype, payload, **kw)
            else:
                env = item
            from .attribution import ensure_event_agent
            env = ensure_event_agent(env)
            by_day[env["day"]].append(json.dumps(env, separators=(",", ":"), default=str) + "\n")
            count += 1
        base = _events_dir(events_dir)
        for day, lines in by_day.items():
            _append_lines(base / f"{day}.jsonl", lines)
        return count
    except Exception:
        if raise_on_error:
            raise
        return 0
