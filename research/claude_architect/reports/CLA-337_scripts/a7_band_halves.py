#!/usr/bin/env python3
"""CLA-337 pass A7: half-split of the 80-85c ask band on tracked NO legs (graded, dates <= 2026-12-26).
Output: res_A7_band_halves.json"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cla337_pp1_rules as m

R = os.path.dirname(HERE)
CUT, SPLIT = "2026-12-26", "2026-12-10"
L = [r for r in m.rd(os.path.join(R, "CLA-242_scripts", "shadow_legs_all.jsonl")) if r["slate_date"] <= CUT and r["src"] != "trk_dec27"]
T = [r for r in L if r.get("result") in (0, 1) and r["src"] in ("trk_dec03_21", "ft_dec26") and r["quote_before_start"]
     and r["width"] is not None and round(r["width"], 3) < 0.05 and r["side"] == "no" and r.get("ask") is not None]
out = {}
for name, lo, hi in (("80_85", 0.80, 0.85), ("85_plus", 0.85, 1.01)):
    B = [r for r in T if lo <= r["ask"] < hi]
    out[name] = {"all": m.cell(B), "first_half": m.cell([r for r in B if r["slate_date"] < SPLIT]), "second_half": m.cell([r for r in B if r["slate_date"] >= SPLIT])}
    for h, c in out[name].items():
        print(name, h, c)
json.dump(out, open(os.path.join(HERE, "res_A7_band_halves.json"), "w"), indent=1)
