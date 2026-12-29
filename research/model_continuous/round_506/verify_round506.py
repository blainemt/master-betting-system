#!/usr/bin/env python3
"""Round 506: independent verification of saved Scout #380 NFL total result."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ROUND = Path(__file__).resolve().parent
res = json.loads((ROUND / "scout380_nfl_total_result.json").read_text())
rows = res["rows"]

checks = {}
checks["unique_keys"] = len({(r["ticker"], r["side"]) for r in rows}) == len(rows)
checks["exposed_n"] = res["exposed_n"] == len(rows) == 349
blocked = [r for r in rows if r["low_total"] and r["deep"] and r["leg_type"] == "under"]
du = [r for r in rows if r["deep"] and r["leg_type"] == "under"]
do = [r for r in rows if r["deep"] and r["leg_type"] == "over"]
checks["counts"] = (len(blocked), len(du), len(do)) == (27, 129, 140)
checks["games_29"] = len({r["cluster"] for r in rows}) == 29

p_eff = sum(r["outcome"] - r["ask"] - r["fee"] for r in blocked) / len(blocked)
s_eff = (sum(r["y_minus_mid"] for r in du) / len(du) -
         sum(r["y_minus_mid"] for r in do) / len(do))
checks["primary_effect"] = abs(p_eff - res["primary_blocked_low_deep_under_hit_minus_ask_fee"]["effect"]) < 1e-12
checks["secondary_effect"] = abs(s_eff - res["secondary_deep_under_minus_deep_over_hit_minus_mid"]["effect"]) < 1e-12

settled = {}
for line in (ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl").open():
    if not line.strip():
        continue
    try:
        rr = json.loads(line)
    except Exception:
        continue
    settled.setdefault(rr.get("ticker"), rr.get("result"))
mismatch = sum(1 for r in rows if (1 if settled.get(r["ticker"]) == r["side"] else 0) != r["outcome"])
checks["outcome_matches_settlement"] = mismatch == 0

for key in ("primary_blocked_low_deep_under_hit_minus_ask_fee",
            "secondary_deep_under_minus_deep_over_hit_minus_mid"):
    e = res[key]["effect"]
    lo, hi = res[key]["ci95_game_bootstrap"]
    checks[f"ci_contains_{key}"] = lo < e < hi

sys.path.insert(0, str(ROOT / "research/model_continuous"))
import look_ledger  # noqa: E402
ledger = [r for r in look_ledger._read() if r["sample_id"] == res["sample_id"]]
checks["ledger_rows_2"] = len(ledger) == 2

checks["all_passed"] = all(checks.values())
summary = {"checks": checks, "primary_effect": p_eff, "secondary_effect": s_eff,
           "counts": {"all": len(rows), "blocked": len(blocked), "deep_under": len(du),
                      "deep_over": len(do)},
           "overlap_with_round501": res["cohort"]["overlap_with_round501_rows"]}
(ROUND / "verification.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
print(json.dumps(summary, indent=2))
raise SystemExit(0 if checks["all_passed"] else 1)
