"""P10: close (cash-out) rows for kept tickets whose legs all hit (Dec 26 and earlier)."""
import json, os
D = os.path.dirname(os.path.abspath(__file__))
T = [json.loads(l) for l in open(os.path.join(D, "tickets454.jsonl"))]
want = {t["tk"]: t for t in T if t["cashed"]}
for line in open("/workspace/master-betting/data/real_kalshi_combos.jsonl"):
    r = json.loads(line)
    if r.get("event") == "close" and r.get("ticker") in want:
        t = want[r["ticker"]]
        print(t["tag"], t["ld"], "all_legs_hit", t["won_legs"], "n", t["n"], "stake", r.get("stake"), "proceeds", r.get("revenue"),
              "contracts", r.get("contracts"), "yes_price", r.get("yes_price"), "closed", r.get("closed_time"))
