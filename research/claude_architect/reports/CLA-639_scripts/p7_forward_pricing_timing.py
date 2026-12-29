"""CLA-639 p7: forward pricing check of the knee fill curve on Dec 27-28 placer records, by time to start.

Curve K0 (fit on CLA-582 fx.jsonl, Dec 1-26, p1_out.json): lm = b0 + b1 lnF + b2 max(0, lnF - ln 300), where
lm = ln(posted / fill). The record files store fill_multiple (gross of fee); to remove any convention
offset between the two sources, the intercept is re-centred on the Dec 26 record files (which are inside
the fit window). Prices and timestamps only; no settlement field is read.
"""
import json, math, statistics, collections

OUT = "/workspace/master-betting/research/claude_architect/reports/CLA-639_scripts/"
p1 = json.load(open(OUT + "p1_out.json"))
b = p1["K0"]["b"]
p6 = json.load(open(OUT + "p6_out.json"))
T = [t for t in p6["tickets"] if t.get("posted") and t.get("fill_mult")]


def pred(F):
    lnF = math.log(F)
    return b[0] + b[1] * lnF + b[2] * max(0.0, lnF - math.log(300))

for t in T:
    t["lm"] = math.log(t["posted"] / t["fill_mult"])
    t["res_raw"] = t["lm"] - pred(t["posted"])
d26 = [t["res_raw"] for t in T if t["file"].startswith("2026-12-26")]
off = statistics.median(d26)
for t in T:
    t["res"] = t["res_raw"] - off
out = {"curve_b": b, "dec26_offset_median": round(off, 4), "n_dec26": len(d26)}
for day in ("2026-12-27", "2026-12-28"):
    s = [t for t in T if t["file"].startswith(day)]
    out[day] = {"n": len(s), "mean_res": round(statistics.mean([t["res"] for t in s]), 3),
                "mae": round(statistics.mean([abs(t["res"]) for t in s]), 3),
                "rows": [[t["tag"], round(t["posted"], 1), round(t["fill_mult"], 1), t["min_to_first_start"], round(t["res"], 3)] for t in s]}
# timing bands on Dec 27-28 (all pre-start)
fw = [t for t in T if t["file"][:10] in ("2026-12-27", "2026-12-28") and t["min_to_first_start"] is not None]
bands = collections.OrderedDict([("<=10m", (0, 10)), ("10-20m", (10, 20)), ("20-120m", (20, 120)), ("120m+", (120, 1e9))])
out["fw_by_band"] = {}
for k, (lo, hi) in bands.items():
    s = [t for t in fw if lo < t["min_to_first_start"] <= hi]
    if s:
        out["fw_by_band"][k] = {"n": len(s), "mean_res": round(statistics.mean([t["res"] for t in s]), 3),
                                "median_posted": round(statistics.median([t["posted"] for t in s]), 0),
                                "fill_over_posted_median": round(statistics.median([t["fill_mult"] / t["posted"] for t in s]), 3)}
# below-knee only (posted <= 300x), where the curve is flat and timing is least confounded with size
s = [t for t in fw if t["posted"] <= 300]
out["fw_below_knee"] = [[t["tag"], round(t["posted"], 1), round(t["fill_mult"], 1), t["min_to_first_start"], round(t["fill_mult"] / t["posted"], 3)] for t in s]
# hold-period accounting (stakes only)
hold = [t for t in T if (t["file"].startswith("2026-12-27") and t["tag"] and (t["tag"].startswith("D27_NBA") or t["tag"].startswith("D27_PM"))) or t["file"].startswith("2026-12-28")]
out["after_hold_tickets"] = len(hold)
out["after_hold_stake"] = round(sum(t["stake"] for t in hold), 2)
json.dump(out, open(OUT + "p7_out.json", "w"), indent=1)
print(json.dumps(out, indent=1))
