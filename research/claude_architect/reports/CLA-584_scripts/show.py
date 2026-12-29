#!/usr/bin/env python3
"""Print CLA-584 result tables. Usage: python3 -I show.py T1|T2|T3|T4|T5|T6|T7|T8"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
R = json.load(open(os.path.join(HERE, "results_584.json")))
w = sys.argv[1]
if w == "T1":
    for sp, v in R["T1"].items():
        print("==", sp, "split", v["split_date"])
        for c in v["cells"]:
            a, h1, h2 = c["all"], c["h1"], c["h2"]
            print("%-5s %-5s pa=%.3f pb=%.3f n=%5d both=%4d exp=%6.1f r=%s z=%s rho=%s | h1 %s/%s r=%s | h2 %s/%s r=%s" % (
                c["a"], c["b"], c["pa"], c["pb"], a["n"], a["both"], a["exp"], a["ratio"], a["z"], a["rho"],
                h1.get("both"), h1.get("exp"), h1.get("ratio"), h2.get("both"), h2.get("exp"), h2.get("ratio")))
elif w == "T8" and os.path.exists(os.path.join(HERE, "results_584_v2.json")):
    print(json.dumps(json.load(open(os.path.join(HERE, "results_584_v2.json"))), indent=1))
else:
    print(json.dumps(R[w], indent=1))
