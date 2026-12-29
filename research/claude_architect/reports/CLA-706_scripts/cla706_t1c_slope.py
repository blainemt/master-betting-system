"""T1c: is the markup elasticity e (slope of ln P/A on ln posted) stable by week and on Dec 26?
need = ask^(1-e) depends on e only, so a level shift in r does not move the marginal need."""
import json
import math
import os
import statistics as st
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cla706_analysis as AN  # noqa: E402

T = AN.load_tickets()
oot = json.load(open(os.path.join(HERE, "r6_dec26_oot.json")))["rows"]


def fit(rows):
    X = [[1.0, x] for x, _ in rows]
    y = [v for _, v in rows]
    b = AN.ols(X, y)
    res = [v - (b[0] + b[1] * x) for x, v in rows]
    n = len(rows)
    mx = st.mean(x for x, _ in rows)
    sxx = sum((x - mx) ** 2 for x, _ in rows)
    se = math.sqrt(sum(r * r for r in res) / max(n - 2, 1) / sxx) if sxx > 0 else None
    return {"n": n, "level": round(b[0], 3), "e": round(b[1], 3), "se_e": round(se, 3) if se else None,
            "need_90c": round(0.9 ** (1 - b[1]), 4), "need_96c": round(0.96 ** (1 - b[1]), 4)}


weeks = [("Dec 1-7", "2026-12-01", "2026-12-08"), ("Dec 8-14", "2026-12-08", "2026-12-15"),
         ("Dec 15-21", "2026-12-15", "2026-12-22"), ("Dec 22-25", "2026-12-22", "2026-12-26")]
out = {}
for nm, lo, hi in weeks:
    rows = [(t["lnpost"], t["lnr"]) for t in T if lo <= t["d"] < hi and t["lnpost"] >= math.log(10)]
    out[nm] = fit(rows)
out["Dec 1-25 (>=10x)"] = fit([(t["lnpost"], t["lnr"]) for t in T if t["lnpost"] >= math.log(10)])
d26 = [(math.log(r["posted"]), math.log(r["P_over_A"])) for r in oot if r["posted"] >= 10]
out["Dec 26 receipts (>=10x)"] = fit(d26)
out["Dec 26 receipts (10-2000x)"] = fit([p for p in d26 if p[0] < math.log(2000)])
AN.dump("r8_slope_stability.json", out)
print(json.dumps(out, indent=1))
