#!/usr/bin/env python3
"""Reproduce the printed reliability table without reopening outcome rows."""
import hashlib
import json
from pathlib import Path

ROOT = Path("research/model_continuous")
BASE = ROOT / "reliability_2026-11-29"
SOURCE = BASE / "2026-12-09_REFRESH.md"
VERIFICATION = ROOT / "round_472/reliability_verification.json"
OUTPUT = BASE / "2026-12-10_REFRESH.md"
LOCAL_OUTPUT = Path("research/model_continuous/round_494/reliability_verification.json")


def table_rows(text):
    rows = [line for line in text.splitlines() if line.startswith("|")]
    assert len(rows) == 8, len(rows)
    return rows


verification = json.loads(VERIFICATION.read_text())
rows = table_rows(SOURCE.read_text())
names = ["<50", "50-60", "60-70", "70-80", "80-90", "90-95"]
for row, name in zip(rows[2:], names, strict=True):
    cells = [cell.strip() for cell in row.strip("|").split("|")]
    bucket = verification["buckets"][name]
    assert [int(cells[i].replace(",", "")) for i in (1, 2, 3)] == [
        bucket["n"], bucket["games"], bucket["hits"]
    ]
    assert cells[4] == f"{100 * bucket['hits'] / bucket['n']:.2f}%"
    assert cells[5] == f"{100 * bucket['mean_p']:.2f}%"
    assert cells[6] == f"{100 * bucket['mean_ask']:.2f}%"

assert sum(verification["buckets"][name]["n"] for name in names) == verification["all"]["n"] == 5020
assert sum(verification["buckets"][name]["hits"] for name in names) == verification["all"]["hits"] == 2304
assert verification["source_rows"] == 5262
assert verification["excluded"] == 242
assert verification["source_rows"] - verification["excluded"] == verification["all"]["n"]
assert verification["all"]["games"] == 16

refresh = """# Printed Model % reliability — December 10, 2026

The strongest counterargument is that these are the same selected, correlated November 29 paper sides already studied; this repeat adds no evidence that the model beats Kalshi. Confidence is high in the checked published arithmetic and low in generalization.

This refresh reproduces the December 9 published table without reopening outcomes or adding a sensitivity. Of 5,262 source ticker-sides, 242 were conservatively excluded, leaving 5,020 sides in 16 games with 2,304 hits. Related rungs and opposite sides are dependent; recorded asks are quotes, not verified fills. This repeat adds 0 newly scored sides and 0 new held-out comparisons.

""" + "\n".join(rows) + """

Source: [December 9 refresh](2026-12-09_REFRESH.md), checked against [round 472's previously verified aggregates](../round_472/reliability_verification.json). This check verifies published table arithmetic, not original source provenance. No coefficient was fitted and nothing was promoted.
"""

if OUTPUT.exists():
    assert OUTPUT.read_text() == refresh, "A different Dec 10 refresh already exists; do not overwrite it."
else:
    with OUTPUT.open("x") as handle:
        handle.write(refresh)

assert table_rows(OUTPUT.read_text()) == rows
files = [SOURCE, VERIFICATION, OUTPUT]
result = {
    "verification": "passed",
    "source_ticker_sides": verification["source_rows"],
    "excluded": verification["excluded"],
    "retained": verification["all"]["n"],
    "games": verification["all"]["games"],
    "hits": verification["all"]["hits"],
    "newly_scored": 0,
    "new_held_out": 0,
    "sha256": {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in files},
}
LOCAL_OUTPUT.write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps(result, indent=2))
