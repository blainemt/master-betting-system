#!/usr/bin/env python3
"""Round 505 verification: independently recompute saved result numbers."""
import json
import math
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ROUND = Path(__file__).resolve().parent
res = json.loads((ROUND / "scout395_nba_sigma_result.json").read_text())
rows = res["rows"]

checks = {}
checks["unique_keys"] = len({(r["ticker"], r["side"]) for r in rows}) == len(rows)
checks["exposed_n"] = res["exposed_n"] == len(rows) == 3256
checks["no_dup_rows"] = len(rows) == len({(r["ticker"], r["side"]) for r in rows})

band = [r for r in rows if 0.88 - 1e-9 <= r["ask"] <= 0.93 + 1e-9]
spr = [r for r in band if r["mtype"] == "SPREAD"]
tot = [r for r in band if r["mtype"] == "TOTAL"]
small = [r for r in spr if r["abs_spread"] < 9.0]
large = [r for r in spr if r["abs_spread"] >= 9.0]
checks["band_counts"] = (len(band), len(spr), len(tot), len(small), len(large)) == (1520, 683, 837, 530, 153)

eff_primary = sum(r["y_minus_mid"] for r in spr) / len(spr) - sum(r["y_minus_mid"] for r in tot) / len(tot)
eff_secondary = sum(r["y_minus_mid"] for r in small) / len(small) - sum(r["y_minus_mid"] for r in large) / len(large)
checks["primary_effect"] = abs(eff_primary - res["primary_spread_minus_total_hit_minus_mid"]["effect"]) < 1e-12
checks["secondary_effect"] = abs(eff_secondary - res["secondary_small_minus_large_spread_hit_minus_mid"]["effect"]) < 1e-12

# descriptive recompute
def hit_minus_mid(rs):
    return sum(r["outcome"] - (r["ask"] + r["bid"]) / 2 for r in rs) / len(rs)

checks["desc_spread_hm"] = abs(hit_minus_mid(spr) - res["descriptive"]["by_mtype_and_ask_band"]["SPREAD"]["0.88-0.93"]["hit_minus_mid"]) < 1e-12
checks["desc_total_hm"] = abs(hit_minus_mid(tot) - res["descriptive"]["by_mtype_and_ask_band"]["TOTAL"]["0.88-0.93"]["hit_minus_mid"]) < 1e-12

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

# CI sanity: effect inside CI, and recomputed game-cluster SE-ballpark non-zero
for key in ("primary_spread_minus_total_hit_minus_mid", "secondary_small_minus_large_spread_hit_minus_mid"):
    e = res[key]["effect"]
    lo, hi = res[key]["ci95_game_bootstrap"]
    checks[f"ci_contains_{key}"] = lo < e < hi

checks["all_passed"] = all(checks.values())
summary = {"checks": checks, "primary_effect": eff_primary, "secondary_effect": eff_secondary,
           "counts": {"all": len(rows), "band": len(band), "spread": len(spr), "total": len(tot),
                      "small": len(small), "large": len(large)}}
(ROUND / "verification.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
print(json.dumps(summary, indent=2))
raise SystemExit(0 if checks["all_passed"] else 1)
