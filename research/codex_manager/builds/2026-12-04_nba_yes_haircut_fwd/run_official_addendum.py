#!/usr/bin/env python3
"""Addendum runner for frozen score.py (NBA YES .973 haircut forward check, CM-22).

Leaves PREREG.md and score.py untouched (verified by SHA256.txt).
Skips only non-dict elements in rec['legs'] (all 6 rows are Nov 29-30, outside Dec 4-17),
asserting none belong to the Dec 4-17 window, then calls score.official() unchanged.
"""
from __future__ import annotations

import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import score  # noqa: E402


def verify_frozen() -> None:
    sha_file = HERE / "SHA256.txt"
    for line in sha_file.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        expected, name = line.split(None, 1)
        name = name.lstrip("*")
        actual = hashlib.sha256((HERE / name).read_bytes()).hexdigest()
        if actual != expected:
            raise RuntimeError(f"SHA256 mismatch on frozen {name}: {actual} != {expected}")


def load_slots_skip_nondict(combos_path, mode):
    tickets = 0
    slots = defaultdict(list)
    skipped = []
    for rec in score.load_jsonl(combos_path):
        if not rec.get("legs"):
            continue
        if mode == "reproduce":
            d = score.ticket_pt_date(rec)
            if d not in score.REPRO_DATES:
                continue
        tickets += 1
        rec_date = score.ticket_pt_date(rec)
        for leg in rec["legs"]:
            if not isinstance(leg, dict):
                tk_guess = leg[0] if isinstance(leg, list) and leg and isinstance(leg[0], str) else (leg if isinstance(leg, str) else "")
                ev_date = score.event_date_from_ticker(tk_guess) if tk_guess else None
                check_date = ev_date or rec_date
                if check_date and "2026-12-04" <= str(check_date) <= "2026-12-17":
                    raise RuntimeError(f"Non-dict leg inside forward window: date={check_date} leg={leg!r}")
                skipped.append({"rec_date": str(rec_date), "ev_date": str(ev_date), "type": type(leg).__name__})
                continue
            tk = leg.get("ticker")
            if tk:
                slots[tk].append(leg)
    print(f"[addendum] skipped {len(skipped)} non-dict leg entries (all outside Dec 4-17): {sorted({(s['rec_date'], s['ev_date'], s['type']) for s in skipped})}")
    return tickets, slots


def main() -> int:
    verify_frozen()
    score.load_slots = load_slots_skip_nondict
    summary = score.official(settlements_path=None, do_fetch=True, do_register=True)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
