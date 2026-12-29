#!/usr/bin/env python3
"""CLA-297: walk-forward class haircut for protected YES floors asked under 96c.

Input: CLA-175_scripts/tl.jsonl (one row per placed ticket-leg: m market ticker, s side, a ask,
y result, d date, cls class). A leg is counted once per (m, s), at its first row.
For each slate date D the haircut is the mean of (ask - result) over qualifying legs on dates
before D (0 when fewer than MIN_PRIOR legs). The estimate for a leg on D is ask - haircut.
Dates on or after SEAL_DATE are refused. Standard library only.
"""
import json
import math
import sys
from collections import defaultdict

SEAL_DATE = "2026-12-27"
MIN_PRIOR = 100
BAND_HI = 0.96


def unique_prot_legs(path, lo=0.0, hi=BAND_HI):
    seen, out = set(), []
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            if r.get("cls") != "PROT_YES" or r.get("a") is None or r.get("y") not in (0, 1):
                continue
            if not r.get("d") or r["d"] >= SEAL_DATE:
                continue
            k = (r["m"], r["s"])
            if k in seen:
                continue
            seen.add(k)
            if lo <= r["a"] < hi:
                out.append({"d": r["d"], "a": float(r["a"]), "y": int(r["y"]), "g": r.get("g")})
    return out


def walk_forward(legs, min_prior=MIN_PRIOR):
    by = defaultdict(list)
    for r in legs:
        by[r["d"]].append(r)
    rows, prior = [], []
    for d in sorted(by):
        h = sum(r["a"] - r["y"] for r in prior) / len(prior) if len(prior) >= min_prior else 0.0
        cur = by[d]
        n = len(cur)
        hit = sum(r["y"] for r in cur) / n
        ask = sum(r["a"] for r in cur) / n
        rows.append({"date": d, "n": n, "prior_n": len(prior), "haircut": round(h, 4), "hit": round(hit, 4),
                     "mean_ask": round(ask, 4), "gap_ask": round(hit - ask, 4),
                     "gap_haircut": round(hit - (ask - h), 4),
                     "brier_ask": sum((r["y"] - r["a"]) ** 2 for r in cur) / n,
                     "brier_haircut": sum((r["y"] - (r["a"] - h)) ** 2 for r in cur) / n,
                     "scored": len(prior) >= min_prior})
        prior.extend(cur)
    return rows


def pooled(rows):
    s = [r for r in rows if r["scored"]]
    n = sum(r["n"] for r in s)
    if not n:
        return {"n": 0}
    w = lambda k: sum(r[k] * r["n"] for r in s) / n
    d = [(r["brier_haircut"] - r["brier_ask"], r["n"]) for r in s]
    mean = sum(x * m for x, m in d) / n
    k = len(d)
    se = math.sqrt(k / (k - 1.0) * sum((m * (x - mean)) ** 2 for x, m in d)) / n if k > 1 else None
    return {"n": n, "dates": k, "hit": w("hit"), "mean_ask": w("mean_ask"), "gap_ask": w("gap_ask"),
            "gap_haircut": w("gap_haircut"), "brier_ask": w("brier_ask"), "brier_haircut": w("brier_haircut"),
            "brier_change": mean, "se_date_clustered": se,
            "dates_better": sum(1 for x, _ in d if x < 0)}


def main(argv):
    path = argv[1]
    res = {}
    for name, lo, hi in (("under_96c", 0.0, 0.96), ("90c_to_96c", 0.90, 0.96), ("under_90c", 0.0, 0.90),
                         ("96c_plus", 0.96, 1.01)):
        legs = unique_prot_legs(path, lo, hi)
        rows = walk_forward(legs)
        res[name] = {"legs": len(legs), "by_date": rows, "pooled_scored": pooled(rows)}
    if len(argv) > 2:
        with open(argv[2], "w") as fh:
            json.dump(res, fh, indent=1, sort_keys=True)
    print(json.dumps(res, sort_keys=True))


if __name__ == "__main__":
    main(sys.argv)
