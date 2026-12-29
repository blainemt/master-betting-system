#!/usr/bin/env python3
"""CLA-812 T4: (a) walk-forward sigma multiplier per (sport, family): fit on the
first half of dates (Brier grid 0.90-1.25), score on the second half against
plain sigma. (b) ladder arithmetic: legs needed per rung and the compounding
cost of ask overstatement by width bucket (T2 hit - ask values).
Input: t1_legs.jsonl (from t1_tail_shape_wf.py). Output: t4.json
"""
import json
import math
import os
from collections import defaultdict
from statistics import NormalDist

HERE = os.path.dirname(os.path.abspath(__file__))
nd = NormalDist()


def main():
    legs = [json.loads(l) for l in open(os.path.join(HERE, "t1_legs.jsonl"))]
    legs = [x for x in legs if x["k"] >= 1.5]
    out = {"sigma_mult": [], "ladder": [], "width_compound": []}
    grid = [round(0.90 + 0.01 * i, 2) for i in range(36)]
    for key in sorted({(x["sp"], x["fam"]) for x in legs}):
        sub = [x for x in legs if (x["sp"], x["fam"]) == key]
        dates = sorted({x["d"] for x in sub})
        mid = dates[len(dates) // 2]
        h1 = [x for x in sub if x["d"] < mid]
        h2 = [x for x in sub if x["d"] >= mid]

        def p_at(x, m):
            z = nd.inv_cdf(min(max(x["pn"], 1e-9), 1 - 1e-9))
            return nd.cdf(z / m)

        def brier(rows, m):
            return sum((x["y"] - p_at(x, m)) ** 2 for x in rows) / len(rows)
        best = min(grid, key=lambda m: brier(h1, m))
        b_plain, b_fit = brier(h2, 1.0), brier(h2, best)
        hit2 = sum(x["y"] for x in h2) / len(h2)
        out["sigma_mult"].append({"sp": key[0], "fam": key[1], "n_h1": len(h1), "n_h2": len(h2),
                                  "mult_fit_h1": best, "brier_h2_plain": round(b_plain, 6),
                                  "brier_h2_fit": round(b_fit, 6), "h2_gain": round(b_plain - b_fit, 6),
                                  "h2_hit": round(hit2, 4),
                                  "h2_mean_p_plain": round(sum(p_at(x, 1.0) for x in h2) / len(h2), 4),
                                  "h2_mean_p_fit": round(sum(p_at(x, best) for x in h2) / len(h2), 4)})
    for rung in (100, 250, 500, 1000):
        for a in (0.80, 0.85, 0.90, 0.93, 0.96, 0.98):
            n = math.ceil(math.log(rung) / -math.log(a))
            out["ladder"].append({"rung": rung, "mean_ask": a, "legs_needed": n})
        out["ladder"].append({"rung": rung, "max_mean_ask_at_26_legs": round(rung ** (-1 / 26), 4),
                              "max_mean_ask_at_12_legs": round(rung ** (-1 / 12), 4)})
    for floor in (0.85, 0.90, 0.96):
        out["ladder"].append({"floor": floor, "max_posted_at_26_legs": round(floor ** -26, 1),
                              "max_posted_at_12_legs": round(floor ** -12, 2)})
    # T2 measured (ALL classes, re-read quote): hit, hit - ask (pp)
    for w, hit, gap in (("w0-1", 0.9100, -0.20), ("w2-4", 0.9173, -1.01), ("w5+", 0.9099, -3.54)):
        ratio = hit / (hit - gap / 100)
        out["width_compound"].append({"width": w, "true_over_ask": round(ratio, 5),
                                      **{"ticket_eff_%d_legs" % n: round(ratio ** n, 3) for n in (6, 12, 16, 26, 44)}})
    json.dump(out, open(os.path.join(HERE, "t4.json"), "w"), indent=1)
    for k in out:
        for r in out[k]:
            print(k, json.dumps(r))


if __name__ == "__main__":
    main()
