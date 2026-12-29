"""CLA-368 viewer: prints tables from ./out/ (no data access)."""
import collections
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
what = sys.argv[1] if len(sys.argv) > 1 else "all"


def f(x, p=4):
    return "nan" if x is None or (isinstance(x, float) and math.isnan(x)) else ("%+." + str(p) + "f") % x


if what in ("all", "legs"):
    lt = json.load(open(os.path.join(OUT, "leg_calibration.json")))
    for g in ("pool", "width", "sport_type", "ask", "ask_tight5", "family_side"):
        print("== leg calibration:", g)
        for d in lt:
            if d["group"] == g:
                print("%-22s %-8s n=%6d games=%5d dates=%4d hit=%.4f ask=%.4f gap=%s t=%s (seG %.4f seD %.4f) profit=%s t=%s" % (
                    d["key"], d["split"], d["n"], d["games"], d["dates"], d["hit"], d["ask"], f(d["gap"]),
                    f(d["gap_t"], 2), d["gap_se_game"], d["gap_se_date"], f(d["profit"]), f(d["profit_t"], 2)))

if what in ("all", "ledger"):
    led = json.load(open(os.path.join(OUT, "ledger_long.json")))
    idx = {(r["variant"], r["fee"], r["haircut"], r["split"]): r for r in led}
    variants = []
    for r in led:
        k = (r["variant"], r["pool"], r["size"], r["selection"])
        if k not in variants:
            variants.append(k)
    print("== headline cell (per-leg fee, haircut 1.00) and no-fee, by split: mean (t) [dates]")
    for v, pool, size, sel in variants:
        s = "%s %-12s k=%d %-11s" % (v, pool, size, sel)
        for sp in ("train", "test", "holdout"):
            r = idx.get((v, "legfee", 1.0, sp))
            r0 = idx.get((v, "nofee", 1.0, sp))
            if r is None:
                s += " | %-7s none" % sp
            else:
                s += " | %s fee %s (%s) nofee %s (%s) [%d]" % (sp[:2], f(r["mean"], 3), f(r["t"], 2), f(r0["mean"], 3), f(r0["t"], 2), r["dates"])
        print(s)
    # train-chosen
    cand = [idx[(v, "legfee", 1.0, "train")] for v, _, _, _ in variants if (v, "legfee", 1.0, "train") in idx]
    cand = [r for r in cand if r["dates"] >= 30 and not math.isnan(r["t"])]
    cand.sort(key=lambda r: -r["t"])
    print("== train ranking (headline cell, >=30 train dates), top 12 and bottom 3")
    for r in cand[:12] + cand[-3:]:
        te = idx.get((r["variant"], "legfee", 1.0, "test"))
        ho = idx.get((r["variant"], "legfee", 1.0, "holdout"))
        print(r["variant"], r["pool"], r["size"], r["selection"], "train", f(r["mean"], 3), f(r["t"], 2), r["dates"],
              "| test", f(te["mean"], 3) if te else None, f(te["t"], 2) if te else None,
              "| holdout", f(ho["mean"], 3) if ho else None, f(ho["t"], 2) if ho else None)
    print("rules with >=30 train dates:", len(cand), "of", len(variants))
    # t distribution
    for fee in ("nofee", "legfee", "combofee"):
        for h in (1.0, 0.9, 0.8):
            for sp in ("train", "test", "holdout", "all"):
                ts = [r["t"] for r in led if r["fee"] == fee and r["haircut"] == h and r["split"] == sp and not math.isnan(r["t"])]
                ms = [r["mean"] for r in led if r["fee"] == fee and r["haircut"] == h and r["split"] == sp and not math.isnan(r["t"])]
                if ts:
                    print("tdist", fee, h, sp, "n", len(ts), "mean>0:", sum(m > 0 for m in ms), "t>=2:", sum(t >= 2 for t in ts),
                          "t>=3:", sum(t >= 3 for t in ts), "t<=-2:", sum(t <= -2 for t in ts), "max t %.2f min t %.2f" % (max(ts), min(ts)))
    print("priced variants", len({r["priced_variant"] for r in led}), "ledger rows", len(led))

if what in ("all", "check"):
    c = json.load(open(os.path.join(OUT, "sampler_vs_exact.json")))
    print("worst single date", c["worst_single_date_abs_diff"])
    bad = sorted(c["by_cell"], key=lambda d: -abs(d["sampled"] - d["exact"]))[:8]
    for d in bad:
        print(d)
    big = [d for d in c["by_cell"] if d["dates"] >= 20]
    print("worst pooled diff among cells with >=20 dates", max(abs(d["sampled"] - d["exact"]) for d in big))
