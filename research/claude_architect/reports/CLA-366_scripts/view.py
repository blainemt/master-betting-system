"""Print ledger rows whose variant id starts with any given prefix. Usage: python3 -I view.py <out_dir> <prefix> [<prefix> ...]

Add --detail to print SE by game, SE by date, hit rate and average ask per split.
"""
import json
import sys

out_dir = sys.argv[1]
args = sys.argv[2:]
detail = "--detail" in args
prefixes = [a for a in args if a != "--detail"]
d = json.load(open(out_dir + "/ledger.json"))
by = {}
order = []
for r in d["rows"]:
    if r["variant"] not in by:
        by[r["variant"]] = {}
        order.append(r["variant"])
    by[r["variant"]][r["split"]] = r


def f(x, nd=4):
    return "" if x is None or x != x else ("%+." + str(nd) + "f") % x


for v in order:
    if not any(v.startswith(p) for p in prefixes):
        continue
    cells = []
    for s in ("train", "test", "holdout", "oos"):
        r = by[v].get(s, {})
        n = r.get("n", 0)
        ns = "%d/%d" % (r.get("na", 0), r.get("nb", 0)) if r.get("kind") == "diff" and n else str(n)
        if detail:
            extra = " seG=%s seD=%s g=%s d=%s" % (f(r.get("se_game")), f(r.get("se_date")), r.get("n_games", ""), r.get("n_dates", ""))
            if "hit" in r:
                extra += " hit=%.4f ask=%.4f" % (r["hit"], r["avg_ask"])
            if "mean_a" in r:
                extra += " a=%s b=%s" % (f(r["mean_a"]), f(r["mean_b"]))
        else:
            extra = ""
        cells.append("%s: n=%s m=%s t=%s%s" % (s, ns, f(r.get("mean")), f(r.get("t"), 2), extra))
    print(v)
    for c in cells:
        print("    " + c)
