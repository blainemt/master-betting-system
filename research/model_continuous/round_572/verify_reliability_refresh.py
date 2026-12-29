#!/usr/bin/env python3
"""Tiny local check of the December 27, 2026 reliability-refresh table arithmetic."""
import json
from pathlib import Path

ROUND = Path(__file__).resolve().parent
table = [
    ("5-50", 2742, 16, 727),
    ("50-60", 624, 16, 345),
    ("60-70", 583, 16, 384),
    ("70-80", 528, 16, 392),
    ("80-90", 484, 16, 405),
    ("90-95", 59, 15, 51),
]
sides = sum(s for _, s, _, _ in table)
hits = sum(h for _, _, _, h in table)
assert sides == 5020, sides
assert hits == 2304, hits
exp = {
    "5-50": 26.51, "50-60": 55.29, "60-70": 65.87,
    "70-80": 74.24, "80-90": 83.68, "90-95": 86.44,
}
for k, s, _, h in table:
    got = round(100 * h / s, 2)
    assert got == exp[k], (k, got, exp[k])
payload = {
    "status": "passed",
    "reliability_table_verified": {"sides": sides, "hits": hits},
    "newly_scored_sides": 0,
    "new_held_out_comparisons": 0,
}
(ROUND / "reliability_refresh_verification.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
print(json.dumps(payload, indent=2, sort_keys=True))
