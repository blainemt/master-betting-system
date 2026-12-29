#!/usr/bin/env python3
"""Independent verification for round 503 result JSON and the December 18 reliability refresh."""
import json
import math
from pathlib import Path

import numpy as np

ROUND = Path(__file__).resolve().parent
res = json.loads((ROUND / "scout357_early_vs_late_result.json").read_text())
rows = res["rows"]

assert len(rows) == 1684 and res["exposed_n"] == 1684
assert res["prospective_n"] == 0 and res["held_out_oos_n"] == 0 and res["promoted"] is False
assert len({r["cluster"] for r in rows}) == 84
assert sorted({r["date_pt"] for r in rows}) == ["2026-12-16", "2026-12-17"]
assert all(r["early_lead_hours"] >= 4.0 - 1e-9 and r["early_lead_hours"] <= 8.0 + 1e-9 for r in rows)
assert all(r["late_lead_hours"] <= 1.0 + 1e-9 and r["late_lead_hours"] >= 0.0 for r in rows)
assert all(r["early_ask"] - r["early_bid"] <= 0.06 + 1e-9 for r in rows)
assert all(r["late_ask"] - r["late_bid"] <= 0.06 + 1e-9 for r in rows)
assert all(r["outcome"] in (0, 1) for r in rows)

primary = float(np.mean([(r["early_mid"] - r["outcome"]) ** 2 - (r["late_mid"] - r["outcome"]) ** 2 for r in rows]))
assert abs(primary - res["primary_early_minus_late_brier_all"]["effect"]) < 1e-12
nba = [r for r in rows if r["sport"] == "nba"]
assert len(nba) == 1005
x = np.array([r["late_mid"] - r["early_mid"] for r in nba])
y = np.array([r["outcome"] - r["early_mid"] for r in nba])
slope = float(np.linalg.lstsq(np.c_[np.ones(len(nba)), x], y, rcond=None)[0][1])
assert abs(slope - res["secondary_nba_drift_slope"]["effect"]) < 1e-12
assert abs(res["cohort"]["floor_early_mid_ge_080_n"] - 1078) == 0
clean = [r for r in rows if not r["prior_round_overlap"]]
assert len(clean) == 180 and len({r["cluster"] for r in clean}) == 26
assert abs(res["cohort"]["prior_round_overlap_legs"] - 1504) == 0

ledger = json.loads((ROUND / "verification_holm.json").read_text())
assert len(ledger["holm_rows"]) == 2
assert all(row["sample_id"] == "scout357_early_vs_late_dec14_2026" for row in ledger["holm_rows"])
assert abs(ledger["holm_rows"][0]["effect"] - primary) < 1e-12
assert abs(ledger["holm_rows"][1]["effect"] - slope) < 1e-12

# Reliability refresh table arithmetic (same verified published table as Dec 17).
table = [
    ("5-50", 2742, 727), ("50-60", 624, 345), ("60-70", 583, 384),
    ("70-80", 528, 392), ("80-90", 484, 405), ("90-95", 59, 51),
]
assert sum(s for _, s, _ in table) == 5020
assert sum(h for _, _, h in table) == 2304
assert max(s for _, s, _ in table) <= 5020 and min(round(100 * h / s, 2) for _, s, h in table) == 26.51

payload = {
    "status": "passed",
    "exposed_n": len(rows),
    "games": len({r["cluster"] for r in rows}),
    "primary_recomputed": primary,
    "secondary_nba_slope_recomputed": slope,
    "non_overlap_legs": len(clean),
    "holmed_primary_p": ledger["holm_rows"][0]["holm_p"],
    "holmed_secondary_p": ledger["holm_rows"][1]["holm_p"],
    "reliability_table_verified": {"sides": 5020, "hits": 2304},
}
(ROUND / "verification.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
print(json.dumps(payload, indent=2, sort_keys=True))
