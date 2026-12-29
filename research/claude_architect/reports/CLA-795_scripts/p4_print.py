#!/usr/bin/env python3
"""Print s4 detail tables (digest)."""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
R = json.load(open(os.path.join(HERE, "s4_results.json")))


def f(c):
    if not c or c.get("n", 0) == 0:
        return "n0"
    return "n%d g%s ask%.3f hit%.3f res%+.2f(%.2f) t%s" % (c["n"], c.get("games"), c["p"], c["hit"], c["res_pp"], c["se_pp"], c.get("t"))


print("P1 by day x window (forward)")
for d, dd in R["P1"]["by_day_window_fwd"].items():
    print(" ", d, "W=%s" % R["P1"]["chosen_W"][d], " | ".join(w + " " + f(v) for w, v in dd.items()))
print("P2 game pairs 0-20")
for x in R["P2"]["ip_0_20"]["game_pairs"]:
    print(" ", x)
print("P2 game pairs 20-60")
for x in R["P2"]["ip_20_60"]["game_pairs"]:
    print(" ", x)
for scope, o in R["P3"].items():
    print("P3", scope)
    for ln, d in o.items():
        for w, v in d.items():
            print(" ", ln, w, f(v))
print("P4")
for w, o in R["P4"].items():
    for k, v in o.items():
        print(" ", w, k, f(v))
