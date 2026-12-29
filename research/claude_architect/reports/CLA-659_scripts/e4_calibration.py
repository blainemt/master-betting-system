#!/usr/bin/env python3
"""CLA-659 E4: reliability tables on the walk-forward test (tracked tight NBA prop legs,
Dec 21-26, as-of open book). Mid vs open-inverted book, and hit-minus-mid by the
book-minus-ask disagreement band. Research only."""
import json, os, collections
R = os.path.dirname(os.path.abspath(__file__))
rows = [json.loads(l) for l in open(os.path.join(R, "e1_legs_asof.jsonl"))]
test = [x for x in rows if x["src"] in ("trk", "d26") and x.get("b") is not None and x["a"] - x["b"] <= 0.0501
        and x["d"] > "2026-12-20"]
bins = [0.0, 0.5, 0.7, 0.8, 0.85, 0.9, 0.93, 0.96, 1.01]


def rel(key):
    out = []
    for lo, hi in zip(bins, bins[1:]):
        z = [x for x in test if lo <= x[key] < hi]
        if z:
            out.append({"bin": "%.2f-%.2f" % (lo, min(hi, 1)), "n": len(z), "pred": round(sum(x[key] for x in z) / len(z), 4),
                        "hit": round(sum(x["y"] for x in z) / len(z), 4)})
    return out


gap = []
for lo, hi in ((-1, -0.05), (-0.05, -0.03), (-0.03, -0.01), (-0.01, 0.01), (0.01, 0.03), (0.03, 0.05), (0.05, 1)):
    z = [x for x in test if lo <= x["pinv"] - x["a"] < hi]
    if z:
        gap.append({"gap": "%+.2f..%+.2f" % (lo, hi), "n": len(z), "mid": round(sum(x["mid"] for x in z) / len(z), 4),
                    "hit": round(sum(x["y"] for x in z) / len(z), 4),
                    "hit_minus_mid": round(sum(x["y"] - x["mid"] for x in z) / len(z), 4)})
res = {"n_test": len(test), "reliability_mid": rel("mid"), "reliability_pinv": rel("pinv"), "gap_bands": gap}
json.dump(res, open(os.path.join(R, "e4_results.json"), "w"), indent=1)
print(json.dumps(res, separators=(",", ":")))
