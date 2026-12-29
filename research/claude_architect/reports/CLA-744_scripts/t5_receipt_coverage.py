"""CLA-744: run receipt_checks() over every Dec 25-26 placement record (decision-time fields only).
Output: r9_receipt_coverage.json
"""
import json, os, sys
sys.path.insert(0, "/workspace/master-betting/research/claude_architect/reports/CLA-744_scripts")
from cla744_audit_addons import receipt_checks

RB = "/workspace/master-betting/data/real_bets/"
out = []
for f in sorted(os.listdir(RB)):
    if not f.startswith(("2026-12-25_", "2026-12-26_")) or not f.endswith(".json"):
        continue
    try:
        T = json.load(open(RB + f))
    except Exception:
        continue
    if not isinstance(T, dict):
        continue
    rc = receipt_checks(T)
    rc.update({"file": f, "tag": T.get("tag"), "protected_picks": T.get("protected_picks"), "stake": T.get("stake")})
    out.append(rc)
summ = {}
for key in ("protected_picks_true", "protected_picks_false"):
    L = [r for r in out if bool(r["protected_picks"]) == (key == "protected_picks_true")]
    summ[key] = {"tickets": len(L), "stake": round(sum(float(r["stake"] or 0) for r in L), 2),
                 "q2_auditable": sum(1 for r in L if r["q2_auditable"]),
                 "g1_auditable": sum(1 for r in L if r["g1_auditable"]),
                 "ask_complete": sum(1 for r in L if not r["g2_is_logging_gap"])}
json.dump({"summary": summ, "tickets": out}, open("/workspace/master-betting/research/claude_architect/reports/CLA-744_scripts/r9_receipt_coverage.json", "w"), indent=1)
print(json.dumps(summ))
