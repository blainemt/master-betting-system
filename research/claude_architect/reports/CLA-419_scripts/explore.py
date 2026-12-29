"""CLA-419 exploration: coverage and basic cells of placed assists legs (sealed through Dec 26)."""
import json, os, collections
OUT = os.path.dirname(os.path.abspath(__file__)) + "/"
L = [json.loads(l) for l in open(OUT + "ast_legs_feat.jsonl")]
T = [json.loads(l) for l in open(OUT + "tickets.jsonl")]


def summ(rows, name):
    g = [r for r in rows if r["o"] in ("hit", "miss")]
    if not g:
        print(name, "n=0"); return
    h = sum(r["o"] == "hit" for r in g)
    a = [r["ask"] for r in g if r["ask"] is not None]
    ma = sum(a) / len(a) if a else float("nan")
    print(f"{name:40s} n={len(g):4d} hit={h/len(g):.3f} ask={ma:.3f} gap={100*(h/len(g)-ma):+.1f}")


print("dates", collections.Counter(r["gdate"][:7] for r in L))
print("first/last", min(r["gdate"] for r in L), max(r["gdate"] for r in L))
print("outcomes", collections.Counter(r["o"] for r in L))
print("join", collections.Counter(r["join"] for r in L))
print("has m20", sum(1 for r in L if r.get("f_n20")), "n20>=8", sum(1 for r in L if (r.get("f_n20") or 0) >= 8))
print("feat140", sum(1 for r in L if r.get("t_pa36") is not None), "tos", sum(1 for r in L if r.get("t_tos") is not None))
print("realised box", sum(1 for r in L if r.get("r_ast") is not None), "actual from ledger", sum(1 for r in L if r.get("actual") is not None))
summ(L, "all")
for s in ("yes", "no"):
    for p in (True, False):
        summ([r for r in L if r["s"] == s and r["prot"] == p], f"side={s} prot={p}")
for s in ("yes", "no"):
    for k in (2, 4, 6, 8, 10):
        summ([r for r in L if r["s"] == s and r["rung"] == k], f"side={s} rung={k}")
for lo, hi in ((0, .8), (.8, .85), (.85, .9), (.9, .93), (.93, .96), (.96, 1.01)):
    summ([r for r in L if r["s"] == "yes" and r["ask"] is not None and lo <= r["ask"] < hi], f"YES ask {lo}-{hi}")
    summ([r for r in L if r["s"] == "no" and r["ask"] is not None and lo <= r["ask"] < hi], f"NO ask {lo}-{hi}")
# unique legs (ticker|side) vs ticket-leg slots
u = {}
for r in L:
    u.setdefault(r["t"] + "|" + r["s"], r)
summ(list(u.values()), "UNIQUE legs")
for s in ("yes", "no"):
    summ([r for r in u.values() if r["s"] == s], f"UNIQUE side={s}")
# tickets
TA = [t for t in T if t["has_ast"]]
print("tickets with assists leg", len(TA), "results", collections.Counter(t["tres"] for t in TA))
print("unfinalized>0", sum(1 for t in TA if t["unf"] > 0))
by = collections.defaultdict(list)
for r in L:
    by[r["combo"]].append(r)
cat = collections.Counter()
for t in TA:
    if t["unf"] > 0:
        cat["unfinalized"] += 1; continue
    am = sum(1 for r in by[t["combo"]] if r["o"] == "miss")
    if t["nmiss"] == 0:
        cat["won(no miss)"] += 1
    elif am == t["nmiss"]:
        cat["lost: only assists misses (%d)" % min(am, 3)] += 1
    elif am > 0:
        cat["lost: assists + other misses"] += 1
    else:
        cat["lost: no assists miss"] += 1
print(cat)
print("ticket legs per ticket median", sorted(t["n"] for t in TA)[len(TA)//2])
print("months of tickets", collections.Counter(str(t["maxd"])[:4] for t in TA))
