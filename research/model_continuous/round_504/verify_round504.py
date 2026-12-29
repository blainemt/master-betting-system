#!/usr/bin/env python3
"""Independent verification of round 504 saved rows, contrasts and ledger entries."""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ROUND = Path(__file__).resolve().parent
d = json.loads((ROUND / "scout365_backup_goalie_result.json").read_text())
rows = d["rows"]

checks = {}
checks["row_count"] = {"value": len(rows), "expected": d["exposed_n"], "ok": len(rows) == d["exposed_n"] == 970}
checks["unique_ticker_side"] = {"value": len(set((r["ticker"], r["side"]) for r in rows)), "ok": len(set((r["ticker"], r["side"]) for r in rows)) == len(rows)}

# selection invariants
checks["selection_invariants"] = {
    "ok": all(
        r["sport"] == "nhl" and r["market"] == "player_points"
        and r["side"] in ("yes", "no")
        and 0 < r["ask"] < 1 and r["ask"] > r["bid"] > 0
        and r["ask"] - r["bid"] <= 0.06 + 1e-12
        and 0 < r["lead_hours"] <= 3 + 1e-9
        and "2026-12-03" <= r["date_pt"] <= "2026-12-16"
        and r["outcome"] in (0, 1)
        and r["opp_backup"] in (0, 1)
        and abs(r["mid"] - (r["ask"] + r["bid"]) / 2) < 1e-12
        for r in rows
    )
}

# exclusion overlap against prior rounds
excl = set()
for rel, key in [
    ("research/model_continuous/round_494/scout233_result.json", "rows"),
    ("research/model_continuous/round_496/scout243_tip_buckets_result.json", "rows"),
    ("research/model_continuous/round_498/cbb_shadow_mid_cal_result.json", "rows"),
    ("research/model_continuous/round_500/scout243_tip_time_dec16_result.json", "rows"),
    ("research/model_continuous/round_502/scout349_log_pool_dec17_result.json", "rows"),
    ("research/model_continuous/round_503/scout357_early_vs_late_result.json", "rows"),
]:
    dd = json.loads((ROOT / rel).read_text())
    rr = dd.get(key) or []
    if isinstance(rr, dict):
        rr = list(rr.values())
    for r in rr:
        s = r.get("side")
        if not s and isinstance(r.get("leg"), str):
            s = r["leg"].split(":")[-1]
        t = r.get("ticker") or r.get("event") or r.get("game_id")
        if t and s in ("yes", "no"):
            excl.add((t, s))
overlap = sum((r["ticker"], r["side"]) in excl for r in rows)
checks["prior_round_overlap"] = {"value": overlap, "ok": overlap == 0}

arm_b = [r for r in rows if r["side"] == "no" and r["ask"] >= 0.70 and r["opp_backup"] == 1]
arm_s = [r for r in rows if r["side"] == "no" and r["ask"] >= 0.70 and r["opp_backup"] == 0]
checks["arm_counts"] = {
    "backup_n": len(arm_b), "backup_games": len(set(r["cluster"] for r in arm_b)),
    "starter_n": len(arm_s), "starter_games": len(set(r["cluster"] for r in arm_s)),
    "ok": len(arm_b) == 318 and len(set(r["cluster"] for r in arm_b)) == 47
          and len(arm_s) == 485 and len(set(r["cluster"] for r in arm_s)) == 63,
}
prim = sum(r["y_minus_mid"] for r in arm_b) / len(arm_b)
sec = sum(r["y_minus_mid"] for r in arm_b) / len(arm_b) - sum(r["y_minus_mid"] for r in arm_s) / len(arm_s)
p = d["primary_no_high_vs_backup_hit_minus_mid"]
s = d["secondary_no_high_backup_minus_starter_hit_minus_mid"]
checks["primary_effect"] = {"recomputed": prim, "reported": p["effect"], "ok": abs(prim - p["effect"]) < 1e-12, "ci_contains": p["ci95_game_bootstrap"][0] < prim < p["ci95_game_bootstrap"][1]}
checks["secondary_effect"] = {"recomputed": sec, "reported": s["effect_backup_minus_starter"], "ok": abs(sec - s["effect_backup_minus_starter"]) < 1e-12}
checks["scout_bar_met"] = {"value": p["scout_adoption_bar_met"], "ok": p["scout_adoption_bar_met"] is False}

ledger = []
with open(ROOT / "research/model_continuous/LOOK_LEDGER.jsonl") as f:
    for line in f:
        if line.strip():
            row = json.loads(line)
            if row.get("sample_id") == d["sample_id"]:
                ledger.append(row)
checks["ledger_rows"] = {"value": len(ledger), "ok": len(ledger) == 2 and all(r["round"] == "504" for r in ledger)}

checks["all_ok"] = all(v.get("ok", False) for v in checks.values() if isinstance(v, dict) and "ok" in v) and checks["all_ok"] if False else all(
    (v.get("ok") if isinstance(v, dict) and "ok" in v else True) for v in checks.values()
)
(ROUND / "verification.json").write_text(json.dumps(checks, indent=2, sort_keys=True) + "\n")
print(json.dumps(checks, indent=2, sort_keys=True))
if not checks["all_ok"]:
    raise SystemExit(1)
