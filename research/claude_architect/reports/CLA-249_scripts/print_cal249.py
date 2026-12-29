#!/usr/bin/env python3
"""Print reliability bins and season counts from backtest249.json / multiseason249.json."""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
bt = json.load(open(os.path.join(HERE, "backtest249.json")))
want = ("KAL_TOTAL_NO:ask90:gfoul", "KAL_TOTAL_YES:ask90:gfoul", "KAL_SPREAD:all_sides:ask90:signed_edge",
        "KAL_TOTAL_NO:H1_one_per_game_mid90:gfoul", "BOX_NO_OVER+25:gfoul", "BOX_NO_OVER+30:gfoul", "PL_FLOOR25:ALL:opp_ftr_d")
for c in bt["cells"]:
    if c["fam"] in want:
        print(c["fam"], "n", c["n"], "hit %.3f p0 %.3f p1 %.3f" % (c["hit"], c["p0"], c["p1"]))
        for key in ("cal_p0", "cal_p1"):
            print("  ", key, " | ".join("%s n=%d p=%.3f hit=%.3f" % (b["bin"], b["n"], b["p"], b["hit"]) for b in c[key]))
        print("   thirds p1 vs hit:", " | ".join("n=%d p0=%.3f p1=%.3f hit=%.3f" % (t["n"], t["p0"], t["p1"], t["hit"]) for t in c["ter"]))
n_bad = sum(1 for c in bt["cells"] if c.get("brier") and (c["brier"]["z"] or 0) >= 2)
n_good = sum(1 for c in bt["cells"] if c.get("brier") and (c["brier"]["z"] or 0) <= -2)
print("cells", len(bt["cells"]), "brier better z<=-2:", n_good, "worse z>=2:", n_bad,
      "mean delta %.6f" % (sum(c["brier"]["del"] for c in bt["cells"] if c.get("brier")) / len(bt["cells"])))
ms = json.load(open(os.path.join(HERE, "multiseason249.json")))
print(json.dumps(ms["seasons"]))
tot = [0, 0, 0]
for c in ms["cells"]:
    for s in ("all", "pre2027"):
        v = c["by_season"].get(s)
        if v and "brier" in v and s == "pre2027":
            tot[0] += 1
            tot[1] += int((v["brier"]["z"] or 0) <= -2)
            tot[2] += int((v["brier"]["z"] or 0) >= 2)
print("pre2027 cells", tot[0], "better", tot[1], "worse", tot[2])
for c in ms["cells"]:
    if c["fam"] in ("BOX_NO_OVER+25:gfoul", "BOX_NO_OVER+30:gfoul"):
        v = c["by_season"]["pre2027"]
        print(c["fam"], "pre2027 cal_p1:", " | ".join("%s n=%d p=%.3f hit=%.3f" % (b["bin"], b["n"], b["p"], b["hit"]) for b in v["cal_p1"]),
              "ter_n", v["ter_n"])
