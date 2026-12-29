#!/usr/bin/env python3
"""CLA-492 pass 4 (research only): per slate, the largest ticket that could be built from legs we
actually had placement quotes for, using only legs that pass today's live placer rules plus the
Protected YES >= 96c gate. One leg per player (or per game-line series), at most `cap` per game,
ranked by anchor probability (mid if bid >= 0.30 else ask). Usage: a4_compliant_ticket.py <reports_dir> <out_json>
"""
import json, math, sys, collections, importlib.util

R = sys.argv[1]
OUT = sys.argv[2]
HOLD = "2026-12-26"
spec = importlib.util.spec_from_file_location("a1", R + "/CLA-492_scripts/a1_rules.py")
a1 = importlib.util.module_from_spec(spec); spec.loader.exec_module(a1)

legs = [json.loads(x) for x in open(R + "/CLA-453_scripts/legs453.jsonl") if x.strip()]
assert max(r["d"] for r in legs) <= HOLD
legs.sort(key=lambda r: (r["ts"] or "", r["ticket"]))
seen = {}
for r in legs:
    k = r["tk"] + "|" + r["sd"]
    if k not in seen:
        seen[k] = r
U = [r for r in seen.values() if r["a"] is not None and a1.live_rules_ok(r) and a1.g96(r)]


def anchor(r):
    return r["mid"] if (r.get("b") or 0) >= 0.30 and r.get("mid") is not None else r["a"]


def ent(r):
    p = r["tk"].split("-")
    if r["se"] in a1.BOOST or r["se"] in a1.ML:
        return p[1] + "|" + r["se"]
    return p[1] + "|" + (p[2] if len(p) > 2 else "")


out = {}
for cap in (3, 4):
    for floor in (0.0, 0.90, 0.93):
        rows = []
        byd = collections.defaultdict(list)
        for r in U:
            if anchor(r) >= floor:
                byd[r["d"]].append(r)
        for d in sorted(byd):
            cand = sorted(byd[d], key=lambda r: (-anchor(r), r["tk"]))
            es, gs, ch = set(), collections.Counter(), []
            for r in cand:
                e = ent(r)
                if e in es or gs[r["game"]] >= cap:
                    continue
                es.add(e); gs[r["game"]] += 1; ch.append(r)
            lnm = sum(-math.log(r["a"]) for r in ch)
            rows.append({"d": d, "legs": len(ch), "mult_ask": round(math.exp(lnm), 2), "misses": sum(1 - r["y"] for r in ch),
                         "exp_miss_anchor": round(sum(1 - anchor(r) for r in ch), 2),
                         "p_clean_anchor": round(math.prod(anchor(r) for r in ch), 3)})
        key = "cap%d_floor%.2f" % (cap, floor)
        out[key] = {"days": len(rows), "mean_mult": round(sum(x["mult_ask"] for x in rows) / max(1, len(rows)), 2),
                    "max_mult": max((x["mult_ask"] for x in rows), default=None),
                    "days_ge10x": sum(1 for x in rows if x["mult_ask"] >= 10),
                    "clean_days": sum(1 for x in rows if x["misses"] == 0),
                    "exp_clean": round(sum(x["p_clean_anchor"] for x in rows), 2),
                    "misses": sum(x["misses"] for x in rows), "exp_misses": round(sum(x["exp_miss_anchor"] for x in rows), 1),
                    "rows": rows}
# calibration of the compliant pool itself, by class
cls = collections.defaultdict(lambda: [0, 0, 0.0, 0.0])
for r in U:
    k = ("PROT_YES_96" if r["se"].endswith("PROT") else ("SPREAD_NO" if r["se"] in a1.SP else ("GAMETOTAL_NO" if r["se"] in a1.GT else ("TEAMTOTAL" if r["se"] in a1.TT else ("ML_YES" if r["se"] in a1.ML else "OTHER")))))
    x = cls[k]; x[0] += 1; x[1] += r["y"]; x[2] += r["a"]; x[3] += anchor(r)
out["pool_calibration"] = {k: {"n": n, "hit": round(100 * h / n, 1), "ask": round(100 * a / n, 1), "anchor": round(100 * m / n, 1)} for k, (n, h, a, m) in sorted(cls.items())}
out["pool_n"] = len(U)
json.dump(out, open(OUT, "w"), indent=1)
for k, v in out.items():
    if isinstance(v, dict) and "rows" in v:
        print(k, {kk: vv for kk, vv in v.items() if kk != "rows"})
print("pool", out["pool_n"], json.dumps(out["pool_calibration"]))
