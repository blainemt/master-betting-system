#!/usr/bin/env python3
"""Verify round 496 bucket arithmetic, look ledger state, and save Holm adjustment."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ROUND = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "research/model_continuous"))
import look_ledger  # noqa: E402

SAMPLE_ID = "scout243_tip_buckets_post_2026_12_09_excl_r494"
result = json.loads((ROUND / "scout243_tip_buckets_result.json").read_text())
rows = result["rows"]

checks = {}
checks["rows_match_exposed_n"] = len(rows) == result["exposed_n"] == 4783
checks["rows_match_cohort"] = len(rows) == result["cohort"]["eligible_unique_ticker_sides"]
checks["bucket_n_sum"] = sum(v["n"] for v in result["buckets"].values() if v) == len(rows)
checks["sport_n_sum"] = sum(
    v["n"] for d in result["by_sport"].values() for v in d.values() if v
) == len(rows)
checks["primary_equals_bucket"] = (
    result["buckets"][result["primary_bucket"]]["n"] == result["primary"]["n"] == 862
)
checks["held_out_zero"] = result["held_out_oos_n"] == 0
checks["promoted_false"] = result["promoted"] is False
checks["look_count_two"] = look_ledger.look_count(SAMPLE_ID) == 2
checks["games_203"] = len({r["cluster"] for r in rows}) == 203
checks["late_ge_9pm_966"] = result["cohort"]["late_ge_9pm_et_n"] == 966

# Recompute primary paired differences directly from saved rows.
def loss(p, y, kind):
    if kind == "brier":
        return (p - y) ** 2
    p = min(max(p, 0.001), 0.999)
    return -(y * (p and __import__("math").log(p)) + (1 - y) * __import__("math").log(1 - p))

primary_rows = [r for r in rows if r["bucket"] == "9pm_1030pm_ET"]
import math  # noqa: E402

def ll(p, y):
    p = min(max(p, 0.001), 0.999)
    return -(y * math.log(p) + (1 - y) * math.log(1 - p))

brier_delta = sum((r["cal_p"] - r["outcome"]) ** 2 - (r["ask"] - r["outcome"]) ** 2 for r in primary_rows) / len(primary_rows)
ll_delta = sum(ll(r["cal_p"], r["outcome"]) - ll(r["ask"], r["outcome"]) for r in primary_rows) / len(primary_rows)
checks["brier_delta_recomputed"] = abs(brier_delta - result["primary"]["brier_delta_cal_p_minus_ask"]) < 1e-12
checks["ll_delta_recomputed"] = abs(ll_delta - result["primary"]["log_loss_delta_cal_p_minus_ask"]) < 1e-12

adjusted = look_ledger.holm_adjust(SAMPLE_ID)
out = {
    "checks": checks,
    "all_checks_pass": all(checks.values()),
    "recomputed": {"brier_delta": brier_delta, "log_loss_delta": ll_delta},
    "holm_adjustment": adjusted,
}
(ROUND / "verification_holm.json").write_text(json.dumps(out, indent=2, sort_keys=True) + "\n")
print(json.dumps(out, indent=2, sort_keys=True))
if not out["all_checks_pass"]:
    raise SystemExit(1)
