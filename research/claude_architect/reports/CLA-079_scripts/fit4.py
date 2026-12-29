"""CLA-079 fit4.py : interaction of the quote curve with the production fill/fair floors.

all-in fill/fair = (contracts / all-in cost) / posted = keep_prefee / (1 + 0.07 * (1 - P)).
Floors read from research/live_snipe/preplacement_gate.py:119,121 (0.85 default, 0.60 absolute).

Usage: python3 -I fit4.py
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.argv = [sys.argv[0], "none"]
sys.path.insert(0, HERE)
import fit as F  # noqa: E402

D, rows = F.D, F.rows
med, q = F.med, F.q


def ff(r):
    return F.allin_mult(r["P"]) * r["A"]


print("posted bucket | n | median all-in fill/fair | share >= 0.85 | share >= 0.60 | share >= 0.40")
edges = [1, 20, 50, 100, 150, 200, 300, 400, 600, 800, 1200, 1600, 2400, 3200, 6400, 1e12]
for lo, hi in zip(edges[:-1], edges[1:]):
    L = [ff(r) for r in rows if lo <= 1 / r["A"] < hi]
    if L:
        print("%6.0f-%-6s | %3d | %.3f | %.2f | %.2f | %.2f" % (lo, ("%.0f" % hi) if hi < 1e11 else "up", len(L), med(L), sum(1 for x in L if x >= 0.85) / len(L), sum(1 for x in L if x >= 0.60) / len(L), sum(1 for x in L if x >= 0.40) / len(L)))
print("\nobs that reached each all-in rung: rung | n | share with fill/fair >= 0.60 | median fill/fair | max")
for tgt in (100, 250, 500, 1000):
    L = [ff(r) for r in rows if F.allin_mult(r["P"]) >= tgt]
    if L:
        print("  >=%dx | %3d | %.2f | %.3f | %.3f" % (tgt, len(L), sum(1 for x in L if x >= 0.60) / len(L), med(L), max(L)))
print("\nhighest all-in multiple among obs with fill/fair >= 0.60: top 12")
L = sorted([(F.allin_mult(r["P"]), ff(r), 1 / r["A"], r["n"], r["day"], r["src"], (r.get("tag") or "")[:24]) for r in rows if ff(r) >= 0.60], reverse=True)[:12]
for x in L:
    print("  all-in %.0fx | ff %.3f | posted %.0f | legs %d | %s | %s | %s" % x)
print("\nhighest all-in multiple among obs with fill/fair >= 0.85: top 6")
L = sorted([(F.allin_mult(r["P"]), ff(r), 1 / r["A"], r["n"], r["day"], r["src"], (r.get("tag") or "")[:24]) for r in rows if ff(r) >= 0.85], reverse=True)[:6]
for x in L:
    print("  all-in %.0fx | ff %.3f | posted %.0f | legs %d | %s | %s | %s" % x)
print("\nsettled result of fills by fill/fair class (legs known, all-core): class | n | won | sum A | sum P")
S = [r for r in rows if r["src"] == "fill" and r.get("outcome") and (r["outcome"].get("result") in ("yes", "no") or r["outcome"].get("lg_result") in ("yes", "no"))]
for nm, lo, hi in (("ff >= 0.85", 0.85, 9), ("0.60-0.85", 0.60, 0.85), ("< 0.60", 0, 0.60)):
    L = [r for r in S if lo <= ff(r) < hi]
    print("  %10s | %3d | %d | %.3f | %.3f" % (nm, len(L), sum(1 for r in L if (r["outcome"].get("result") or r["outcome"].get("lg_result")) == "yes"), sum(r["A"] for r in L), sum(r["P"] for r in L)))
