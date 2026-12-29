#!/usr/bin/env python3
"""Independent verification for round 502 result JSON."""
import json
from pathlib import Path

import numpy as np

ROUND = Path(__file__).resolve().parent
res = json.loads((ROUND / "scout349_log_pool_dec17_result.json").read_text())
rows = res["rows"]
cbb_nhl = [r for r in rows if r["sport"] in ("ncaab", "nhl")]
nba = [r for r in rows if r["sport"] == "nba"]

primary = float(np.mean([(r["cal_p"] - r["outcome"]) ** 2 - (r["mid"] - r["outcome"]) ** 2 for r in cbb_nhl]))
secondary = float(np.mean([(r["cal_p"] - r["outcome"]) ** 2 - (r["mid"] - r["outcome"]) ** 2 for r in nba]))

assert res["exposed_n"] == len(rows) == 670, res["exposed_n"]
assert len(cbb_nhl) == 357 and len(nba) == 313
assert len({r["cluster"] for r in rows}) == 26
assert len({r["cluster"] for r in cbb_nhl}) == 23
assert len({r["cluster"] for r in nba}) == 3
assert abs(primary - res["primary_cbb_nhl_cal_minus_mid_brier"]["effect"]) < 1e-12
assert abs(secondary - res["secondary_nba_cal_minus_mid_brier"]["effect"]) < 1e-12
assert all(r["outcome"] in (0, 1) for r in rows)
assert all(abs(r["mid"] - (r["ask"] + r["bid"]) / 2.0) < 1e-12 for r in rows)
assert res["held_out_oos_n"] == 0 and res["prospective_n"] == 0 and res["promoted"] is False
ledger = json.loads((ROUND / "verification_holm.json").read_text())
assert len(ledger["holm_rows"]) == 2
assert ledger["holm_rows"][0]["n"] == 357 and ledger["holm_rows"][1]["n"] == 313
assert abs(ledger["holm_rows"][0]["effect"] - primary) < 1e-12
assert abs(ledger["holm_rows"][1]["effect"] - secondary) < 1e-12
payload = {
    "status": "passed",
    "n_rows": len(rows),
    "n_games": len({r["cluster"] for r in rows}),
    "n_cbb_nhl": len(cbb_nhl),
    "n_nba": len(nba),
    "primary_recomputed": primary,
    "secondary_recomputed": secondary,
    "ledger_rows_for_sample": len(ledger["holm_rows"]),
    "holm_p_primary": ledger["holm_rows"][0]["holm_p"],
    "holm_p_secondary": ledger["holm_rows"][1]["holm_p"],
}
(ROUND / "verification.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
print(json.dumps(payload, indent=2, sort_keys=True))
