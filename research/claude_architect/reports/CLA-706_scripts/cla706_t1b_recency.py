"""T1b: expanding vs rolling-window price curve, scored day by day, including the Dec 26 receipts (prices only)."""
import json
import math
import os
import statistics as st
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cla706_analysis as AN  # noqa: E402
import cla706_marginal_add as M  # noqa: E402

T = AN.load_tickets()
oot = json.load(open(os.path.join(HERE, "r6_dec26_oot.json")))["rows"]
tests = [{"d": t["d"], "A": t["A"], "lnr": t["lnr"]} for t in T]
tests += [{"d": "2026-12-26", "A": 1 / r["posted"], "lnr": math.log(r["P_over_A"])} for r in oot]
days = sorted({t["d"] for t in tests})


def dshift(d, k):
    import datetime as dt
    return (dt.date.fromisoformat(d) - dt.timedelta(days=k)).isoformat()


arms = {"expanding": None, "roll7": 7, "roll10": 10}
err = defaultdict(list)
byday = defaultdict(lambda: defaultdict(float))
for D in days:
    for nm, w in arms.items():
        tr = [t for t in T if t["d"] < D and (w is None or t["d"] >= dshift(D, w))]
        if len([t for t in T if t["d"] < D]) < 30:
            continue
        cur = M.PriceCurve.fit([(t["A"], t["P"]) for t in tr]) if len(tr) >= 30 else M.PriceCurve.fit([(t["A"], t["P"]) for t in T if t["d"] < D])
        for t in [x for x in tests if x["d"] == D]:
            e = cur.ln_r(t["A"]) - t["lnr"]
            err[nm].append((D, math.log(1 / t["A"]), e))
            byday[nm][D] += abs(e)
out = {}
for nm, rows in err.items():
    o = {"n": len(rows), "median_abs_pct_err": round(100 * st.median(abs(math.exp(e) - 1) for _, _, e in rows), 1),
         "median_signed_lnerr": round(st.median(e for _, _, e in rows), 3)}
    d26 = [e for d, _, e in rows if d == "2026-12-26"]
    o["dec26_median_signed_lnerr"] = round(st.median(d26), 3) if d26 else None
    late = [e for d, _, e in rows if d >= "2026-12-15"]
    o["dec15_26_median_abs_pct_err"] = round(100 * st.median(abs(math.exp(e) - 1) for e in late), 1)
    out[nm] = o
for nm in ("roll7", "roll10"):
    diff = [byday["expanding"][d] - byday[nm][d] for d in byday["expanding"]]
    out[nm]["gain_vs_expanding_day_z"] = round(AN.zstat(diff), 2)
    out[nm]["days_better"] = sum(1 for x in diff if x > 0)
    out[nm]["days"] = len(diff)
AN.dump("r7_curve_recency.json", out)
print(json.dumps(out, indent=1))
