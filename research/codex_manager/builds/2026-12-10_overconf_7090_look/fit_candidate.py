#!/usr/bin/env python3
"""Fit an exposed-only 70–90% global probability haircut candidate.

The script reads only the pre-2026-12-04 frozen historical training file. It
does not open prospective captures or grades and does not score a registered
look. The fitted shrink factor minimizes binary log loss subject to a haircut
of the form q = 0.5 + h * (p - 0.5), 0 <= h <= 1.
"""
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from math import isfinite
from pathlib import Path


ROOT = Path(__file__).resolve().parents[4]
BUILD = Path(__file__).resolve().parent
TRAINING = ROOT / "research/codex_manager/builds/2026-12-04_overconf_fwd/freeze/initial_training.jsonl"
MANIFEST = ROOT / "research/codex_manager/builds/2026-12-04_overconf_fwd/freeze/manifest.json"
OUTPUT = BUILD / "CANDIDATE_70_90.json"
CUTOFF = datetime.fromisoformat("2026-12-04T00:00:00+00:00")


def parse_dt(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def main():
    manifest = json.loads(MANIFEST.read_text())
    digest = hashlib.sha256(TRAINING.read_bytes()).hexdigest()
    expected = manifest["sha256"]["research/codex_manager/builds/2026-12-04_overconf_fwd/freeze/initial_training.jsonl"]
    if digest != expected:
        raise SystemExit("frozen historical training hash mismatch")

    rows = []
    for line_number, line in enumerate(TRAINING.read_text().splitlines(), start=1):
        row = json.loads(line)
        if parse_dt(row["issue"]) >= CUTOFF or parse_dt(row["grade"]) >= CUTOFF:
            raise SystemExit(f"non-pre-Dec-4 row in frozen training at line {line_number}")
        p, y = row.get("p"), row.get("y")
        if isinstance(p, (int, float)) and isfinite(p) and 0.70 <= p < 0.90 and y in (0, 1):
            rows.append(row)
    if not rows:
        raise SystemExit("no eligible historical rows")

    # d/dh of binary log loss for q = 0.5 + h * (p - 0.5).
    def derivative(h):
        total = 0.0
        for row in rows:
            p, y = row["p"], row["y"]
            q = 0.5 + h * (p - 0.5)
            total += (q - y) * (p - 0.5) / (q * (1.0 - q))
        return total

    if derivative(0.0) >= 0:
        shrink = 0.0
    elif derivative(1.0) <= 0:
        shrink = 1.0
    else:
        lo, hi = 0.0, 1.0
        for _ in range(100):
            mid = (lo + hi) / 2.0
            if derivative(mid) < 0:
                lo = mid
            else:
                hi = mid
        shrink = (lo + hi) / 2.0

    by_sport = Counter(row["sport"] for row in rows)
    result = {
        "candidate_id": "global_linear_haircut_raw_70_90_v1",
        "status": "proposed_exposed_only",
        "exposed": True,
        "fit_cutoff_utc_exclusive": CUTOFF.isoformat(),
        "training_source": "research/codex_manager/builds/2026-12-04_overconf_fwd/freeze/initial_training.jsonl",
        "training_sha256": digest,
        "training_filter": "binary historical rows with raw p in [0.70, 0.90); issue and grade timestamps strictly before 2026-12-04T00:00:00Z",
        "n_training_rows": len(rows),
        "n_training_rows_by_sport": dict(sorted(by_sport.items())),
        "fit_objective": "minimize pooled binary log loss over h in [0, 1]",
        "formula_inside_band": "p_candidate = 0.5 + h * (p_raw - 0.5)",
        "formula_outside_band": "p_candidate = p_raw",
        "shrink_factor_h": shrink,
        "scope_note": "Exposed historical fit only; not the registered forward-look scorer, not a scored look, and not approved for live use.",
        "frozen_at_utc": "2026-12-11T05:25:00+00:00",
    }
    OUTPUT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(OUTPUT)
    print(f"n_training_rows={len(rows)} shrink_factor_h={shrink:.12g}")


if __name__ == "__main__":
    main()
