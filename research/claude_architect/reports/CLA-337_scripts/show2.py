#!/usr/bin/env python3
"""CLA-337: compact printer for the replay tiers and the walk-forward blocks (read-only)."""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
j = json.load(open(os.path.join(HERE, "res_R_rule_replay.json")))
print("replay legs", j["legs"], "dates", j["dates"], "split", j["split"])
for k, v in j["tiers"].items():
    row = []
    for h in ("all", "first_half", "second_half"):
        a = v.get(h)
        if a:
            row.append("%s n=%s d=%s hit=%.3f ask=%.3f gap=%+.3f se=%.3f brier=%.4f" % (h, a["n"], a["dates"], a["hit"], a["ask"], a["gap"], a["se"], a["brier_ask"]))
    print(k, " | ".join(row))
for k in j:
    if k not in ("legs", "dates", "split", "tiers"):
        print(k, json.dumps(j[k])[:600])

a2 = json.load(open(os.path.join(HERE, "res_A2_real_legs.json")))
print("A2 keys", list(a2.keys()))
for k in a2:
    if "wf" in k.lower() or "walk" in k.lower() or "brier" in k.lower():
        print(k, json.dumps(a2[k])[:1500])
a1 = json.load(open(os.path.join(HERE, "res_A1_box_panels.json")))
print("A1 keys", list(a1.keys()))
for k in a1:
    if "wf" in k.lower() or "walk" in k.lower() or "offset" in k.lower():
        print(k, json.dumps(a1[k])[:2500])
