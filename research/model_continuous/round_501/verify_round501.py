#!/usr/bin/env python3
"""Independent verification for round 501 result JSON."""
import json
from pathlib import Path

import numpy as np

ROUND = Path(__file__).resolve().parent
res = json.loads((ROUND / "scout255_ask_cent_result.json").read_text())
rows = res["rows"]
tagged = [r for r in rows if r["tagged"]]
rest = [r for r in rows if not r["tagged"]]

primary = float(np.mean([r["outcome"] - r["ask"] for r in tagged]) - np.mean([r["outcome"] - r["ask"] for r in rest]))
secondary = float(np.mean([(r["ask"] - r["outcome"]) ** 2 for r in tagged]) - np.mean([(r["ask"] - r["outcome"]) ** 2 for r in rest]))
assert res["exposed_n"] == len(rows) == 31414, res["exposed_n"]
assert len(tagged) == 4708 and len(rest) == 26706
assert len({r["event"] for r in rows}) == 2610
assert abs(primary - res["primary_tagged_minus_rest_hit_minus_ask"]["effect"]) < 1e-12
assert abs(secondary - res["secondary_tagged_minus_rest_brier_ask"]["effect"]) < 1e-12
assert all(r["cent_mod5"] == 1 for r in tagged)
assert all(r["cent_mod5"] != 1 for r in rest)
assert all(r["outcome"] in (0, 1) for r in rows)
assert res["held_out_oos_n"] == 0 and res["prospective_n"] == 0 and res["promoted"] is False
ledger = json.loads((ROUND / "verification_holm.json").read_text())
assert len(ledger["holm_rows"]) == 2
assert all(row["n"] == 31414 for row in ledger["holm_rows"])
assert abs(ledger["holm_rows"][0]["effect"] - primary) < 1e-12
assert abs(ledger["holm_rows"][1]["effect"] - secondary) < 1e-12
payload = {
    "status": "passed",
    "n_rows": len(rows),
    "n_games": len({r["event"] for r in rows}),
    "n_tagged": len(tagged),
    "n_rest": len(rest),
    "primary_recomputed": primary,
    "secondary_recomputed": secondary,
    "ledger_rows_for_sample": len(ledger["holm_rows"]),
    "holm_p_primary": ledger["holm_rows"][0]["holm_p"],
    "holm_p_secondary": ledger["holm_rows"][1]["holm_p"],
}
(ROUND / "verification.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
print(json.dumps(payload, indent=2, sort_keys=True))
