#!/usr/bin/env python3
"""CLA-395: composition of the replay tickets used as worked examples (pools dated < 2026-12-27).
Run: python3 -I research/claude_architect/reports/CLA-395_scripts/example_tickets.py
"""
import json
import math
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cla395_leg_rules as R  # noqa: E402

rows = [json.loads(x) for x in open(os.path.join(os.path.dirname(HERE), "CLA-359_scripts", "placed_legs_d26.jsonl"))]
assert max(r["date"] for r in rows) < "2026-12-27"
SPORT = {"cfb": "ncaaf"}


def cands(D):
    out = []
    for r in rows:
        if r["date"] != D or r["ask"] is None or not (0.80 <= r["ask"] <= 0.99):
            continue
        h = 0.018 if "PROT" in r["series"] else 0.01
        parts = r["t"].split("-")
        fam = R.family(r["series"])
        out.append(dict(ticker=r["t"], side=r["side"], ask=r["ask"], bid=round(r["ask"] - 2 * h, 4),
                        sport=SPORT.get(r["sport"], r["sport"]), game=r["gm"],
                        player=parts[2] if fam in ("prot", "prop") and len(parts) > 2 else None,
                        team=parts[2] if fam == "line" and len(parts) > 2 else None,
                        start_ok=True, goalie_confirmed=True, y=r["y"]))
    return out


res = []
for D, allow in (("2026-12-23", True), ("2026-12-26", False), ("2026-12-26", True), ("2026-12-23", False)):
    c = cands(D)
    tk, srows, rep = R.build_wave(c, allow_player_no=allow)
    adm = [r for r in srows if r["eligible"]]
    first = Counter(r["rules_failed"][0] for r in srows if r["rules_failed"])
    item = {"date": D, "player_no": allow, "cands": len(c), "admitted": len(adm),
            "admitted_by_family": dict(Counter(r["family"] + ":" + r["side"] for r in adm)),
            "first_fail": dict(first.most_common(10)), "capacity_x": rep["capacity_x"], "tickets": []}
    for t in tk:
        L = t["legs"]
        item["tickets"].append({
            "rung": t["rung"], "legs": len(L), "games": len({l["game"] for l in L}),
            "by_family": dict(Counter(R.family(R.series_of(l["ticker"])) + ":" + l["side"] for l in L)),
            "by_sport": dict(Counter(l["sport"] for l in L)),
            "ask_min": min(l["ask"] for l in L), "ask_max": max(l["ask"] for l in L),
            "ask_mean": round(sum(l["ask"] for l in L) / len(L), 3),
            "posted": round(math.prod(1 / l["ask"] for l in L), 1),
            "R": round(math.prod(R.p_use(l) / l["ask"] for l in L), 3),
            "p_all_hit": round(math.prod(R.p_use(l) for l in L), 5),
            "p_le1_miss_approx": None,
            "missed": [l["ticker"] + ":" + l["side"] for l in L if l["y"] == 0],
            "first_legs": [(l["ticker"], l["side"], l["ask"]) for l in L[:10]],
        })
        ps = [R.p_use(l) for l in L]
        # Poisson-binomial P(<= 1 miss)
        dp = [1.0]
        for p in ps:
            nd = [0.0] * (len(dp) + 1)
            for k, v in enumerate(dp):
                nd[k] += v * p
                nd[k + 1] += v * (1 - p)
            dp = nd
        item["tickets"][-1]["p_le1_miss_approx"] = round(dp[0] + dp[1], 4)
    res.append(item)
with open(os.path.join(HERE, "example_tickets.json"), "w") as fh:
    json.dump(res, fh, indent=1)
print(json.dumps(res, indent=1))
