#!/usr/bin/env python3
"""Print the s2 detail tables as text (digest)."""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
R = json.load(open(os.path.join(HERE, "s2_results.json")))
A, B = R["A"], R["B"]


def f(c):
    if not c or c.get("n", 0) == 0:
        return "n0"
    return "n%d g%s ask%.3f hit%.3f res%+.2f(%.2f) t%s" % (c["n"], c.get("games"), c["p"], c["hit"], c["res_pp"], c["se_pp"], c.get("t"))


print("FINE")
for k, v in A["by_fine_bin"].items():
    print(" ", k, f(v["vs_ask"]), "| mid", v["vs_mid"].get("res_pp"), v["vs_mid"].get("se_pp"), "w", v["mean_width"])
for name in ("by_class_window", "by_band_window", "by_width_window"):
    print(name)
    for c, d in A[name].items():
        for w, v in d.items():
            print(" ", c, w, f(v))
print("DATE 0-20")
for d, v in A["by_date_0_20"].items():
    print(" ", d, f(v))
print("ALLROWS")
for k, v in A["by_window_allrows"].items():
    print(" ", k, f(v))
print("REL")
for w, d in A["reliability"].items():
    print(" ", w, "ece_ask", d["ece_ask"], "ece_mid", d["ece_mid"])
    for b in d["ask"]:
        print("    ask", b)
print("FWD 90+")
for w, v in B["fwd_90plus"].items():
    print(" ", w, f(v["ask"]), "| mid", v["mid"].get("res_pp"), v["mid"].get("se_pp"))
print("FWD CLASS")
for c, d in B["fwd_class_window"].items():
    for w, v in d.items():
        print(" ", c, w, f(v))
print("ARMS BY WINDOW")
for w, d in B["arms_by_window"].items():
    for a, v in d.items():
        print(" ", w, a, f(v))
