#!/usr/bin/env python3
"""Push live tracker snapshots to the hosted Betting Command Center web app.

Reads research/live_tracker/latest.json (or a supplied path) and POSTs normalized
ticket payloads to https://betting-command-center.apps.grok.bot/api/ingest/tracker.

Requires env vars (never printed or logged):
  - CURSOR_API_KEY  (sent as x-cursor-app-token)
  - INGEST_TOKEN    (sent as Authorization: Bearer ...)
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_HOST = "https://betting-command-center.apps.grok.bot"
DEFAULT_TRACKER_JSON = Path("/workspace/master-betting/research/live_tracker/latest.json")


def normalize_ticket(row: dict[str, Any], updated_at: str) -> dict[str, Any]:
    """Map a live_tracker row into the Betting Command Center ticket schema."""
    order_id = str(row.get("order_id") or "")
    ticket_id = str(row.get("ticker") or order_id or row.get("name") or "")
    danger = row.get("danger") or []
    if not isinstance(danger, list):
        danger = []
    return {
        "ticket_id": ticket_id,
        "order_id": order_id,
        "name": row.get("name") or ticket_id,
        "platform": row.get("platform") or "Kalshi",
        "stake": float(row.get("stake") or 0.0),
        "payout": float(row.get("payout") or 0.0),
        "filled_mult": float(row.get("payout_multiple") or 0.0),
        "status": str(row.get("status") or "open"),
        "hit_pct": float(row.get("hit_pct") or 0.0),
        "won_legs": int(row.get("won") or 0),
        "lost_legs": int(row.get("lost") or 0),
        "open_legs": int(row.get("open") or 0),
        "protected_picks_count": int(row.get("protected_picks_count") or 0),
        "danger_legs": danger,
        "updated_at": updated_at,
    }


def build_tracker_payload(snapshot: dict[str, Any], clear_examples: bool = True) -> dict[str, Any]:
    updated_at = str(snapshot.get("generated_at") or "")
    rows = snapshot.get("rows") or []
    tickets = [normalize_ticket(r, updated_at) for r in rows if isinstance(r, dict)]
    return {
        "clear_examples": clear_examples,
        "generated_at": updated_at,
        "date": snapshot.get("date"),
        "tickets": tickets,
    }


def post_json(url: str, payload: dict[str, Any], cursor_api_key: str, ingest_token: str, timeout: int = 20) -> dict[str, Any]:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "content-type": "application/json",
            "x-cursor-app-token": cursor_api_key,
            "authorization": f"Bearer {ingest_token}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            ctype = resp.headers.get("content-type", "")
            raw = resp.read().decode("utf-8", errors="replace")
            if "application/json" not in ctype.lower():
                raise RuntimeError(f"Non-JSON response (HTTP {resp.status}, content-type={ctype!r}) - check CURSOR_API_KEY")
            data = json.loads(raw)
            if not data.get("ok"):
                raise RuntimeError(f"Ingest returned ok=false: {data}")
            return data
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")[:300]
        raise RuntimeError(f"HTTP {exc.code} from {url}: {err_body}") from exc


def main() -> int:
    parser = argparse.ArgumentParser(description="Push live_tracker snapshot to Betting Command Center.")
    parser.add_argument("--input", type=Path, default=DEFAULT_TRACKER_JSON, help="Path to tracker JSON snapshot")
    parser.add_argument("--host", default=os.environ.get("COMMAND_CENTER_HOST", DEFAULT_HOST), help="Target app base URL")
    parser.add_argument("--keep-examples", action="store_true", help="Set clear_examples=false")
    parser.add_argument("--dry-run", action="store_true", help="Validate and print payload summary without POSTing")
    args = parser.parse_args()

    if not args.input.exists():
        print(f"ERROR: snapshot not found: {args.input}", file=sys.stderr)
        return 2

    snapshot = json.loads(args.input.read_text(encoding="utf-8"))
    payload = build_tracker_payload(snapshot, clear_examples=not args.keep_examples)

    if args.dry_run:
        sample = payload["tickets"][0] if payload["tickets"] else None
        print(json.dumps({
            "dry_run": True,
            "endpoint": f"{args.host.rstrip('/')}/api/ingest/tracker",
            "date": payload["date"],
            "generated_at": payload["generated_at"],
            "clear_examples": payload["clear_examples"],
            "ticket_count": len(payload["tickets"]),
            "sample_ticket": sample,
        }, indent=2))
        return 0

    cursor_api_key = os.environ.get("CURSOR_API_KEY", "").strip()
    ingest_token = os.environ.get("INGEST_TOKEN", "").strip()
    missing = [name for name, val in [("CURSOR_API_KEY", cursor_api_key), ("INGEST_TOKEN", ingest_token)] if not val]
    if missing:
        print(f"ERROR: missing required env var(s): {', '.join(missing)}", file=sys.stderr)
        return 1

    url = f"{args.host.rstrip('/')}/api/ingest/tracker"
    result = post_json(url, payload, cursor_api_key, ingest_token)
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
