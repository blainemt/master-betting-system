#!/usr/bin/env python3
"""CLA-943 stage 8: small verification checks for statements in the report (pricing-time fields only)."""
import json, collections, os, re
D = os.path.dirname(os.path.abspath(__file__))
T = [json.loads(l) for l in open(os.path.join(D, "tk943.jsonl"))]
LG = collections.defaultdict(list)
for l in open(os.path.join(D, "lg943.jsonl")):
    l = json.loads(l)
    LG[(l["tag"], l["tse"])].append(l)
nobid = collections.Counter()
ppf = []
for t in T:
    if not (t["A"] and t["P"] and t["core"] and t["day"]):
        continue
    legs = LG[(t["tag"], t["tse"])]
    if any(l["b"] is None for l in legs):
        nobid[(t["day"], re.sub(r"(_TOPUP\d*|_\d+X)", "", str(t["tag"])))] += 1
    if t["pp"] is False and t["day"] >= "2026-12-27":
        cc = collections.Counter(l["cls"] for l in legs)
        ppf.append((t["day"], str(t["tag"]), "live" if (t["live"] or 0) > 0 else "pre", dict(cc)))
print("NOBID families")
for k, v in sorted(nobid.items()):
    print("  ", k, v)
print("PP FALSE forward tickets")
for x in sorted(ppf):
    print("  ", x)
# forward stacked pregame tickets: share of PROT YES and share of those under 96c
for lo, hi, name in ((3, 6, "lpg 3-6"), (6, 99, "lpg 6+")):
    n = p = p96 = 0
    for t in T:
        if not (t["A"] and t["P"] and t["core"] and t["day"] and t["day"] >= "2026-12-27") or (t["live"] or 0) > 0:
            continue
        lpg = t["n"] / t["ng"]
        if lo < lpg <= hi:
            for l in LG[(t["tag"], t["tse"])]:
                n += 1
                if l["cls"] == "prot_yes":
                    p += 1
                    p96 += int(l["a"] < 0.96)
    print(name, "slots", n, "prot_yes", p, "prot_yes_lt96", p96, "share_lt96_of_all", round(p96 / max(n, 1), 3))
