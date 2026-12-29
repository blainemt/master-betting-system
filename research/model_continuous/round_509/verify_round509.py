#!/usr/bin/env python3
"""Round 509 verification: independently recompute saved result numbers."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ROUND = Path(__file__).resolve().parent
res = json.loads((ROUND / "scout393_nba_total_result.json").read_text())
rows = res["rows"]

checks = {}
checks["unique_keys"] = len({(r["ticker"], r["side"]) for r in rows}) == len(rows)
checks["exposed_n"] = res["exposed_n"] == len(rows) == 783
checks["no_dup_rows"] = len(rows) == len({(r["ticker"], r["side"]) for r in rows})

over = [r for r in rows if r["side"] == "yes"]
under = [r for r in rows if r["side"] == "no"]
checks["side_counts"] = (len(over), len(under)) == (402, 381)
checks["games_dates"] = (len({r["cluster"] for r in rows}), len({r["pt_date"] for r in rows})) == (75, 13)

eff_primary = sum(r["y_minus_ask_fee"] for r in rows) / len(rows)
eff_secondary = (sum(r["y_minus_mid"] for r in over) / len(over)
                 - sum(r["y_minus_mid"] for r in under) / len(under))
checks["primary_effect"] = abs(eff_primary - res["primary_all_pregame_hit_minus_ask_fee"]["effect"]) < 1e-12
checks["secondary_effect"] = abs(eff_secondary - res["secondary_over_minus_under_hit_minus_mid"]["effect"]) < 1e-12

# outcomes consistent with settlement file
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

# pregame filter held
checks["all_pregame"] = all(r["hours_to_occ"] > 3.5 for r in rows)
checks["all_ask_band"] = all(0.88 - 1e-9 <= r["ask"] <= 0.995 + 1e-9 for r in rows)

# cushion arithmetic spot check
checks["cushion_sign"] = all(
    (r["cushion"] == (r["game_total"] - r["strike"] if r["side"] == "yes" else r["strike"] - r["game_total"]))
    for r in rows
)

for key in ("primary_all_pregame_hit_minus_ask_fee", "secondary_over_minus_under_hit_minus_mid"):
    e = res[key]["effect"]
    lo, hi = res[key]["ci95_game_bootstrap"]
    checks[f"ci_contains_{key}"] = lo < e < hi

checks["all_passed"] = all(checks.values())
summary = {"checks": checks, "primary_effect": eff_primary, "secondary_effect": eff_secondary,
           "counts": {"all": len(rows), "over": len(over), "under": len(under)}}
(ROUND / "verification.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
print(json.dumps(summary, indent=2))
raise SystemExit(0 if checks["all_passed"] else 1)
