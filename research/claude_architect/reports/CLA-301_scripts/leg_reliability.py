#!/usr/bin/env python3
"""CLA-301: leg-probability reliability, executed in Python (CLA-265 ran it in jq only).

Inputs: CLA-182_scripts/panel.jsonl and CLA-174_scripts/panel_dec26.jsonl
(tracked Kalshi legs with bid, ask, production probability and result,
2026-12-03 .. 2026-12-26). The quote is the last one before the start.
Nothing is fitted except the walk-forward offset, which uses earlier dates only.

    python3 -B -I leg_reliability.py <reports_dir> <out.json>
"""
import json
import math
import sys
from collections import defaultdict


def load(reports):
    rows = []
    for line in open(reports + "/CLA-182_scripts/panel.jsonl"):
        r = json.loads(line)
        rows.append({"s": r.get("s"), "d": r.get("d"), "y": r.get("y"), "a": r.get("a"), "b": r.get("b"), "cp": r.get("cp")})
    for line in open(reports + "/CLA-174_scripts/panel_dec26.jsonl"):
        r = json.loads(line)
        if r.get("lt") is not None and r.get("tip") is not None and not (r["lt"] < r["tip"]):
            continue
        rows.append({"s": r.get("sp"), "d": r.get("d"), "y": r.get("y"), "a": r.get("a"), "b": r.get("b"), "cp": r.get("c")})
    out = []
    for r in rows:
        if r["a"] is None or r["b"] is None or r["b"] <= 0 or r["y"] is None or r["cp"] is None:
            continue
        a, b = r["a"], r["b"]
        mid = (a + b) / 2
        kap = math.log(a) / math.log(mid) if 0 < mid < 1 and 0 < a < 1 else None
        r.update(mid=mid, w=a - b, l1=(b < 0.30 or a - b > 0.0505 or (kap is not None and kap < 0.60)),
                 nc=a >= 0.99, mn=min(r["cp"], mid), grp="ncaab" if r["s"] in ("ncaab", "cbb") else "core5")
        out.append(r)
    return out


def stats(rows, extra=None):
    n = len(rows)
    if n == 0:
        return None
    byd = defaultdict(list)
    for r in rows:
        byd[r["d"]].append(r)
    G = len(byd)

    def cse(fn):
        if G < 2:
            return None
        tot = [sum(fn(r) for r in v) for v in byd.values()]
        return round(math.sqrt(G / (G - 1) * sum(t * t for t in tot)) / n * 100, 1)

    def mean(k):
        return sum(r[k] for r in rows) / n

    hit = mean("y")
    res = {"n": n, "dates": G, "ask": round(mean("a"), 4), "mid": round(mean("mid"), 4), "model": round(mean("cp"), 4),
           "hit": round(hit, 4), "hit_minus_mid_pp": round((hit - mean("mid")) * 100, 1), "se_mid": cse(lambda r: r["y"] - r["mid"]),
           "hit_minus_ask_pp": round((hit - mean("a")) * 100, 1), "se_ask": cse(lambda r: r["y"] - r["a"]),
           "brier_ask": round(sum((r["y"] - r["a"]) ** 2 for r in rows) / n, 4),
           "brier_mid": round(sum((r["y"] - r["mid"]) ** 2 for r in rows) / n, 4),
           "brier_min": round(sum((r["y"] - r["mn"]) ** 2 for r in rows) / n, 4)}
    if extra:
        res["brier_mid_offset"] = round(sum((r["y"] - r[extra]) ** 2 for r in rows) / n, 4)
    return res


def main(reports, out):
    R = load(reports)
    D = sorted({r["d"] for r in R})
    sel = [r for r in R if not r["l1"] and not r["nc"] and r["mid"] >= 0.90]
    # walk-forward offset on the mid, by sport group and label, earlier dates only
    acc = defaultdict(lambda: [0.0, 0])
    test = []
    for i, d in enumerate(D):
        day = [r for r in R if r["d"] == d]
        if i >= 5:
            for r in day:
                s, n = acc[(r["grp"], r["l1"])]
                r["mo"] = min(max(r["mid"] + s / (n + 200), 0.01), 0.999)
                test.append(r)
        for r in day:
            k = (r["grp"], r["l1"])
            acc[k][0] += r["y"] - r["mid"]
            acc[k][1] += 1
    bands = []
    for lo, hi in ((0.80, 0.85), (0.85, 0.90), (0.90, 0.93), (0.93, 0.96), (0.96, 1.01)):
        rows = [r for r in R if not r["l1"] and not r["nc"] and r["grp"] == "core5" and lo <= r["mid"] < hi]
        bands.append({"band": "%.2f-%.2f" % (lo, hi), **stats(rows)})
    res = {
        "rows": len(R), "dates": len(D), "first": D[0], "last": D[-1],
        "all": stats(R), "ask90": stats([r for r in R if r["a"] >= 0.90]),
        "selected_core5": stats([r for r in sel if r["grp"] == "core5"]),
        "selected_ncaab": stats([r for r in sel if r["grp"] == "ncaab"]),
        "selected_core5_model_lt90": stats([r for r in sel if r["grp"] == "core5" and r["cp"] < 0.90]),
        "selected_ncaab_model_lt90": stats([r for r in sel if r["grp"] == "ncaab" and r["cp"] < 0.90]),
        "bands_core5_tight": bands,
        "l1_ask90": stats([r for r in R if r["l1"] and r["a"] >= 0.90]),
        "l2_ask90": stats([r for r in R if not r["l1"] and r["a"] >= 0.90]),
        "wf_first_test_date": D[5],
        "wf_all": stats(test, "mo"), "wf_ask90": stats([r for r in test if r["a"] >= 0.90], "mo"),
        "wf_selected_core5": stats([r for r in test if not r["l1"] and not r["nc"] and r["mid"] >= 0.90 and r["grp"] == "core5"], "mo"),
    }
    with open(out, "w") as fh:
        json.dump(res, fh, indent=1)
    print(json.dumps(res))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
