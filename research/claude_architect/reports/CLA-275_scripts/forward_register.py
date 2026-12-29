#!/usr/bin/env python3
"""Build today's shadow files and freeze the forward-test numbers.
Usage: forward_register.py <repo root> <slate YYYY-MM-DD> [<CLA-272 shadow file for the same slate>]"""
import json
import math
import os
import sys
import time
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import source_status as ss  # noqa: E402

root, slate = sys.argv[1], sys.argv[2]
asof = int(time.time()) - 30          # never a future decision time
legs, feeds = ss.build_shadow(slate, asof, os.path.join(root, "research/forward_tracker/log.jsonl"),
                              os.path.join(root, "research/forward_tracker/runs.jsonl"), HERE,
                              os.path.join(root, "data/predictions"), os.path.join(root, "research/availability/snapshots"))
ok = [r for r in legs if r["builder_hint"] == "ok" and r["p_use"] is not None and r["p_use"] >= 0.90]
units = {}
for r in ok:
    units.setdefault(r["unit"], []).append(r)
sum_p = sum(r["p_use"] for r in ok)
naive_sd = math.sqrt(sum(r["p_use"] * (1 - r["p_use"]) for r in ok))
# legs of one player move together: treat each unit's legs as perfectly dependent for the bound
unit_sd = math.sqrt(sum((sum(x["p_use"] for x in v) / len(v)) * (1 - sum(x["p_use"] for x in v) / len(v)) * len(v) ** 2 for v in units.values()))
listed = sorted({(r["player"], r["team"], r["inj_label"], r["void_p"]) for r in legs if r["void_risk"] == "elevated"})
reg = {
    "schema": "cla275.source_status.forward_test.v1", "slate": slate, "asof_utc": ss.iso(asof),
    "first_tip_utc": min(r["tip_utc"] for r in legs), "last_tip_utc": max(r["tip_utc"] for r in legs),
    "legs": len(legs), "by_sport": dict(Counter(r["sport"] for r in legs)),
    "gate": dict(Counter(r["gate"] for r in legs)), "builder_hint": dict(Counter(r["builder_hint"] for r in legs)),
    "flags": dict(Counter(f for r in legs for f in r["flags"])), "telemetry": dict(Counter(f for r in legs for f in r["telemetry"])),
    "ok_mid90": {"legs": len(ok), "units": len(units), "by_cls": dict(Counter(r["cls"] for r in ok)), "by_sport": dict(Counter(r["sport"] for r in ok)),
                 "predicted_hits": round(sum_p, 2), "predicted_rate": round(sum_p / len(ok), 4) if ok else None,
                 "sd_independent": round(naive_sd, 2), "sd_unit_dependent": round(unit_sd, 2),
                 "counts_against_mid_if_hits_below": math.floor(sum_p - 2 * unit_sd) if ok else None},
    "listed_players": [{"player": a, "team": b, "label": c, "void_p": d, "legs": sum(1 for r in legs if r["player"] == a and r["void_risk"] == "elevated")} for a, b, c, d in listed],
    "block_legs": [r["leg"] for r in legs if r["gate"] == "BLOCK"],
    "feed_rollup": ss.feed_rollup(feeds),
    "feeds": [{k: f[k] for k in ("feed", "sport", "status", "age_min", "source")} for f in feeds],
}
if len(sys.argv) > 3 and os.path.exists(sys.argv[3]):
    theirs = {}
    with open(sys.argv[3]) as fh:
        for ln in fh:
            v = json.loads(ln)
            theirs[v["leg"]] = v
    cross = Counter()
    for r in legs:
        v = theirs.get(r["leg"])
        cross["%s|%s" % (v.get("builder_hint") if v else "absent", r["builder_hint"])] += 1
    reg["hint_cross_cla272_vs_cla275"] = dict(sorted(cross.items()))
    reg["cla272_asof_utc"] = next(iter(theirs.values()))["asof_utc"] if theirs else None
with open(os.path.join(HERE, "forward_test_%s.json" % slate), "w") as fh:
    json.dump(reg, fh, indent=1)
print(json.dumps(reg))
