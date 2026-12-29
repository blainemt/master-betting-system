#!/usr/bin/env python3
"""Round 508: independent verification of saved Scout #386 results."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ROUND = Path(__file__).resolve().parent
res = json.loads((ROUND / "scout386_nfl_primetime_result.json").read_text())
pre = json.loads((ROUND / "scout386_nfl_primetime_pregame_result.json").read_text())
rows = res["rows"]

checks = {}
checks["unique_keys"] = len({(r["ticker"], r["side"]) for r in rows}) == len(rows)
checks["exposed_n"] = res["exposed_n"] == len(rows) == 349
pt = [r for r in rows if r["primetime"]]
pt_over = [r for r in pt if r["side"] == "yes"]
oth_over = [r for r in rows if (not r["primetime"]) and r["side"] == "yes"]
checks["counts"] = (len(pt), len(pt_over), len(oth_over)) == (37, 18, 160)
checks["games"] = (len({r["cluster"] for r in rows}),
                   len({r["cluster"] for r in pt})) == (29, 3)

p_eff = sum(r["outcome"] - r["ask"] - r["fee"] for r in pt_over) / len(pt_over)
s_eff = (sum(r["y_minus_mid"] for r in pt_over) / len(pt_over) -
         sum(r["y_minus_mid"] for r in oth_over) / len(oth_over))
checks["primary_effect"] = abs(p_eff - res["primary_primetime_over_hit_minus_ask_fee"]["effect"]) < 1e-12
checks["secondary_effect"] = abs(s_eff - res["secondary_primetime_minus_other_over_hit_minus_mid"]["effect"]) < 1e-12

pre_rows = pre["rows"]
pto = [r for r in pre_rows if r["primetime"] and r["side"] == "yes"]
checks["pregame_counts"] = (len(pre_rows), len(pto)) == (163, 7)
pre_eff = sum(r["outcome"] - r["ask"] - r["fee"] for r in pto) / len(pto)
checks["pregame_primary_effect"] = abs(
    pre_eff - pre["primary_pregame_primetime_over_hit_minus_ask_fee"]["effect"]) < 1e-12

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

for key in ("primary_primetime_over_hit_minus_ask_fee",
            "secondary_primetime_minus_other_over_hit_minus_mid"):
    e = res[key]["effect"]
    lo, hi = res[key]["ci95_game_bootstrap"]
    checks[f"ci_contains_{key}"] = lo < e < hi

sys.path.insert(0, str(ROOT / "research/model_continuous"))
import look_ledger  # noqa: E402
ledger = [r for r in look_ledger._read() if r["sample_id"] == res["sample_id"]]
checks["ledger_rows_3"] = len(ledger) == 3

checks["all_passed"] = all(checks.values())
summary = {"checks": checks, "primary_effect": p_eff, "secondary_effect": s_eff,
           "pregame_primary_effect": pre_eff,
           "counts": {"all": len(rows), "primetime": len(pt), "primetime_over": len(pt_over),
                      "other_over": len(oth_over), "pregame_rows": len(pre_rows),
                      "pregame_primetime_over": len(pto)},
           "overlap_with_round501": res["cohort"]["overlap_with_round501_rows"],
           "overlap_with_round506": res["cohort"]["overlap_with_round506_rows"]}
(ROUND / "verification.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
print(json.dumps(summary, indent=2))
raise SystemExit(0 if checks["all_passed"] else 1)
