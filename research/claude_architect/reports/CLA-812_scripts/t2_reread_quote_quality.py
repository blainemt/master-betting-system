#!/usr/bin/env python3
"""CLA-812 T2: is the re-read (last pre-tip) quote trustworthy? Split by width at
re-read (wL), lead of the re-read (ldL, minutes to tip) and price band, per class.

Input: CLA-725 legs725.jsonl (Kalshi tracker legs Dec 3-26, graded). No DB.
Only legs with mL >= 0.85 are scored (the re-read set region).
Also: a walk-forward "width haircut" test (prior-date mean of y - mL in the
wide bucket, applied to wide legs only) scored by Brier against the raw mid.
Output: t2_quote_quality.json
"""
import json
import math
import os
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "CLA-725_scripts", "legs725.jsonl")


def cls(r):
    sp, sd, se = r["sp"], r["sd"], r["se"]
    if sp == "ncaab":
        if "TOTAL" in se:
            return "ncaab_total_" + sd
        if "SPREAD" in se:
            return "ncaab_spread_" + sd
        return "ncaab_other_" + sd
    if sp == "nba":
        if any(t in se for t in ("SPREAD", "TOTAL", "GAME")):
            return "nba_game_" + sd
        return "nba_prop_" + sd
    if sp == "nhl":
        if any(t in se for t in ("SPREAD", "TOTAL", "GAME")):
            return "nhl_game_" + sd
        return "nhl_prop_" + sd
    return sp + "_" + sd


def wb(w):
    return "w0-1" if w <= 1 else ("w2-4" if w <= 4 else "w5+")


def lb(m):
    return "a_<=30m" if m <= 30 else ("b_30-120m" if m <= 120 else ("c_2-6h" if m <= 360 else "d_>6h"))


def pb(p):
    return "p85-90" if p < 0.90 else ("p90-93" if p < 0.93 else ("p93-96" if p < 0.96 else "p96+"))


def gse(sub, f):
    m = sum(f(x) for x in sub) / len(sub)
    g = defaultdict(float)
    for x in sub:
        g[x["g"]] += f(x) - m
    return math.sqrt(sum(v * v for v in g.values())) / len(sub)


def stat(sub):
    n = len(sub)
    hit = sum(x["y"] for x in sub) / n
    m = sum(x["mL"] for x in sub) / n
    a = sum(x["aL"] for x in sub if x.get("aL") is not None) / max(1, sum(1 for x in sub if x.get("aL") is not None))
    return {"n": n, "games": len({x["g"] for x in sub}), "hit": round(hit, 4), "mL": round(m, 4),
            "hit_mL_pp": round(100 * (hit - m), 2), "se_pp": round(100 * gse(sub, lambda x: x["y"] - x["mL"]), 2),
            "hit_aL_pp": round(100 * (hit - a), 2),
            "brier_mL": round(sum((x["y"] - x["mL"]) ** 2 for x in sub) / n, 5)}


def main():
    rows = [json.loads(l) for l in open(SRC)]
    rows = [r for r in rows if r["d"] < "2026-12-27" and r["mL"] is not None and r["mL"] >= 0.85]
    for r in rows:
        r["c"] = cls(r)
    out = {"n": len(rows), "class_counts": {}, "by_width": [], "by_lead": [], "by_price_width": [], "wf_width_haircut": {}}
    cc = defaultdict(int)
    for r in rows:
        cc[r["c"]] += 1
    out["class_counts"] = dict(sorted(cc.items(), key=lambda kv: -kv[1]))
    groups = {"ALL": rows, "ALL_ex_ncaab": [r for r in rows if r["sp"] != "ncaab"]}
    for c in cc:
        if cc[c] >= 200:
            groups[c] = [r for r in rows if r["c"] == c]
    for name, sub in groups.items():
        for key, fn, tgt in (("wL", wb, "by_width"), ("ldL", lb, "by_lead")):
            buckets = defaultdict(list)
            for r in sub:
                buckets[fn(r[key])].append(r)
            for b in sorted(buckets):
                if len(buckets[b]) >= 30:
                    s = stat(buckets[b])
                    s.update({"group": name, "bucket": b})
                    out[tgt].append(s)
        buckets = defaultdict(list)
        for r in sub:
            buckets[(pb(r["mL"]), "wide" if r["wL"] >= 5 else "tight")].append(r)
        for b in sorted(buckets):
            if len(buckets[b]) >= 30:
                s = stat(buckets[b])
                s.update({"group": name, "bucket": "|".join(b)})
                out["by_price_width"].append(s)
    # walk-forward width haircut: offset = prior-date mean(y - mL) over wide (wL>=5) legs, shrunk n/(n+300)
    dates = sorted({r["d"] for r in rows})
    raw = cal = 0.0
    nn = 0
    for i, d in enumerate(dates):
        if i < 5:
            continue
        tr = [r for r in rows if r["d"] < d and r["wL"] >= 5]
        te = [r for r in rows if r["d"] == d and r["wL"] >= 5]
        if not tr or not te:
            continue
        off = sum(r["y"] - r["mL"] for r in tr) / len(tr) * len(tr) / (len(tr) + 300)
        for r in te:
            p = min(0.995, max(0.5, r["mL"] + off))
            raw += (r["y"] - r["mL"]) ** 2
            cal += (r["y"] - p) ** 2
            nn += 1
    out["wf_width_haircut"] = {"n": nn, "brier_raw_mid": round(raw / nn, 5), "brier_haircut": round(cal / nn, 5)}
    json.dump(out, open(os.path.join(HERE, "t2_quote_quality.json"), "w"), indent=1)
    print(json.dumps(out["class_counts"]))
    print(json.dumps(out["wf_width_haircut"]))


if __name__ == "__main__":
    main()
