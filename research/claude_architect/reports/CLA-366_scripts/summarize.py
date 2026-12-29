"""CLA-366 decision-rule summary over the ledger. Usage: python3 -I summarize.py <jsonl> <out_dir>

Prints: train-chosen rule, cells that pass each pre-declared bar, sign-agreement counts, data checks.
"""
import json
import os
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script folder from sys.path
import cla366_lib as L  # noqa: E402

path, out_dir = sys.argv[1], sys.argv[2]
d = json.load(open(os.path.join(out_dir, "ledger.json")))
by = defaultdict(dict)
order = []
for r in d["rows"]:
    if r["variant"] not in by:
        order.append(r["variant"])
    by[r["variant"]][r["split"]] = r
print("variants", len(order), "cells", len(d["rows"]), "skips", d["skips"])


def ok(r):
    return r.get("n", 0) > 0 and r.get("t") is not None and r.get("t") == r.get("t")


# 1. train-chosen rule
cands = []
for v in order:
    if not (v.startswith("S-DOM|") or v.startswith("S-NON|") or v.startswith("T-NO-ML|")):
        continue
    tr = by[v]["train"]
    if tr.get("n", 0) >= 20:
        cands.append((tr["mean"], v))
cands.sort(reverse=True)
print("\ntrain-chosen candidates (train n >= 20):", len(cands))
for m, v in cands[:5]:
    print("  train mean %+.4f  %s" % (m, v))
    for s in ("train", "test", "holdout", "oos"):
        r = by[v][s]
        if r.get("n"):
            print("      %s n=%d mean=%+.4f t=%+.2f se=%.4f" % (s, r["n"], r["mean"], r["t"], r["se"]))
        else:
            print("      %s n=0" % s)

# 2. bars
both2 = []
both3 = []
pos_both = []
n_eval = 0
for v in order:
    te, ho = by[v]["test"], by[v]["holdout"]
    if not (ok(te) and ok(ho)):
        continue
    n_eval += 1
    same = (te["mean"] > 0) == (ho["mean"] > 0)
    if same and abs(te["t"]) >= 2 and abs(ho["t"]) >= 2:
        both2.append(v)
    if same and abs(te["t"]) >= 3 and abs(ho["t"]) >= 3:
        both3.append(v)
    if te.get("kind") == "mean" and te["mean"] > 0 and ho["mean"] > 0:
        pos_both.append(v)
print("\nvariants with a usable t in both test and holdout:", n_eval)
print("same sign and |t|>=2 in both:", len(both2))
for v in both2:
    print("   ", v, "test %+.4f (t %+.2f, n %s)" % (by[v]["test"]["mean"], by[v]["test"]["t"], by[v]["test"]["n"]),
          "holdout %+.4f (t %+.2f, n %s)" % (by[v]["holdout"]["mean"], by[v]["holdout"]["t"], by[v]["holdout"]["n"]))
print("same sign and |t|>=3 in both:", len(both3), both3)
print("mean-type variants with positive mean in both test and holdout:", len(pos_both))
for v in pos_both:
    print("   ", v, "test %+.4f (t %+.2f, n %s)" % (by[v]["test"]["mean"], by[v]["test"]["t"], by[v]["test"]["n"]),
          "holdout %+.4f (t %+.2f, n %s)" % (by[v]["holdout"]["mean"], by[v]["holdout"]["t"], by[v]["holdout"]["n"]))

# 3. cell-level tallies
tall = Counter()
for r in d["rows"]:
    if r["split"] == "oos" or not ok(r):
        continue
    key = (r["split"], r["kind"])
    tall[key + ("cells",)] += 1
    if abs(r["t"]) >= 2:
        tall[key + ("|t|>=2",)] += 1
        tall[key + ("|t|>=2 " + ("pos" if r["mean"] > 0 else "neg"),)] += 1
    if r["kind"] == "mean" and r["mean"] > 0:
        tall[key + ("mean>0",)] += 1
print("\ncell tallies")
for k in sorted(tall):
    print("  ", k, tall[k])

# 4. diff sign agreement between test and holdout
agree = Counter()
for v in order:
    te, ho = by[v]["test"], by[v]["holdout"]
    if te.get("kind") == "diff" and ok(te) and ok(ho):
        agree[(v.split("|")[0], (te["mean"] > 0) == (ho["mean"] > 0))] += 1
print("\ndifference variants: test/holdout sign agreement", sorted(agree.items()))

# 5. data checks on the raw file
rows = L.load_rows(path)
pair = defaultdict(dict)
for r in rows:
    if r["leg_type"] in ("game_team", "game_total"):
        pair[r["kalshi_ticker"]][r["side"]] = r["outcome_hit"]
both = [v for v in pair.values() if len(v) == 2]
print("\ntickers with both sides in file:", len(both), "complementary outcomes:", sum(1 for v in both if v["yes"] + v["no"] == 1.0))
legs = [json.loads(x) for x in open(os.path.join(out_dir, "legs_tagged.jsonl"))]
c = Counter()
for r in legs:
    if r["fam"] == "Spread":
        c[("Spread", r["split"], "ML universe" if r["ml"] else "no as-of ML")] += 1
        if r["ml"]:
            c[("Spread", r["split"], r["kind"])] += 1
    else:
        c[("Total", r["split"], r["side"], "ML universe" if r["ml"] else "no as-of ML")] += 1
for k in sorted(c):
    print("  ", k, c[k])
g = defaultdict(set)
for r in legs:
    if r["ml"]:
        g[(r["fam"], r["split"], r["sport"])].add(r["game"])
print("games in ML universe by family/split/sport")
for k in sorted(g):
    print("  ", k, len(g[k]))
# misses per small cell
for sport in ("NBA", "NFL"):
    for dr in ("DOM", "NON"):
        xs = [r for r in legs if r["fam"] == "Spread" and r["ml"] and r["sport"] == sport and r["dir"] == dr]
        print("  small cell", sport, dr, "n", len(xs), "hits", sum(r["hit"] for r in xs), "games", len(set(r["game"] for r in xs)))
# NCAAB lo NON holdout
xs = [r for r in legs if r["fam"] == "Spread" and r["ml"] and r["sport"] == "NCAAB" and r["dir"] == "NON" and r["band"] == "lo"]
for s in ("test", "holdout"):
    ys = [r for r in xs if r["split"] == s]
    print("  NCAAB NON lo", s, "n", len(ys), "hits", sum(r["hit"] for r in ys), "games", len(set(r["game"] for r in ys)), "dates", len(set(r["date"] for r in ys)))
