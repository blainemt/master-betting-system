"""Print selected ledger rows. Usage: python3 view.py <prefix> [<prefix> ...]  (variant id prefixes)."""
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
rows = list(csv.DictReader(open(os.path.join(HERE, "out", "ledger.csv"))))


def f(v, nd=4):
    if v == "":
        return "."
    try:
        return ("%+." + str(nd) + "f") % float(v)
    except ValueError:
        return v


def show(r):
    print("%-44s %-12s nL=%5s hit=%s ask=%s prof=%s t=%s gap=%s t=%s | nN=%5s prof=%s t=%s gap=%s | diff=%s t=%s G=%s/%s" % (
        r["variant"][:44], r["split"], r["n_locked"],
        f(r["hit_locked"], 3), f(r["ask_locked"], 3), f(r["profit_locked"]), f(r["t_profit_locked"], 2),
        f(r["gap_locked"]), f(r["t_gap_locked"], 2), r["n_not"], f(r["profit_not"]), f(r["t_profit_not"], 2),
        f(r["gap_not"]), f(r["diff_profit"]), f(r["t_diff_profit"], 2), r["G_game"], r["G_date"]))


exact = [a[3:] for a in sys.argv[1:] if a.startswith("eq:")]
pref = [a for a in sys.argv[1:] if not a.startswith("eq:")]
for r in rows:
    if r["variant"] in exact or any(r["variant"].startswith(p) for p in pref):
        show(r)
