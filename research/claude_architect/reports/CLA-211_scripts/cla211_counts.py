#!/usr/bin/env python3
"""CLA-211: scoreboard counts (same-player pair types on tickets, protected YES by band and date, fills by zone)."""
import json, collections, os

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/"
tl = [json.loads(l) for l in open(R + "CLA-175_scripts/tl.jsonl")]
CORE = {"nba", "nhl", "nfl", "cbb", "cfb", "mlb"}
bad = {r["tk"] for r in tl if r["sp"] not in CORE}
by = collections.defaultdict(dict)
for r in tl:
    if r["tk"] in bad:
        continue
    by[r["tk"]].setdefault((r["m"], r["s"]), r)
priced = {tk: list(L.values()) for tk, L in by.items() if all(x["a"] is not None for x in L.values())}


def stat(m):
    return m.split("-")[0].replace("PROT", "")


typ = collections.Counter()
tk_with = collections.Counter()
corr = []
seen = set()
for tk, L in priced.items():
    g = collections.defaultdict(list)
    for x in L:
        p = x["m"].split("-")
        if len(p) >= 4:
            g[(p[1], p[2])].append(x)
    has = set()
    for G in g.values():
        for i in range(len(G)):
            for j in range(i + 1, len(G)):
                a, b = G[i], G[j]
                ss = stat(a["m"]) == stat(b["m"])
                t = ("same stat" if ss else "diff stat") + ", " + (("both " + a["s"]) if a["s"] == b["s"] else "yes+no")
                typ[t] += 1
                has.add(t)
                key = tuple(sorted([a["m"] + a["s"], b["m"] + b["s"]]))
                if key not in seen and 0.845 <= a["a"] <= 0.995 and 0.845 <= b["a"] <= 0.995:
                    seen.add(key)
                    ex = None
                    if ss and a["s"] != b["s"]:
                        ex = a["a"] + b["a"] - 1
                    elif ss:
                        ex = min(a["a"], b["a"])
                    corr.append((t, a["d"], a["y"] * b["y"], a["a"] * b["a"], ex))
    for t in has:
        tk_with[t] += 1
print("ticket-level same-player pair counts", dict(typ))
print("tickets containing each type", dict(tk_with), "of", len(priced))
for t in sorted({c[0] for c in corr}):
    S = [c for c in corr if c[0] == t]
    n = len(S)
    ex = [c for c in S if c[4] is not None]
    line = "on-ticket unique in-band pairs %-24s n=%5d dates=%2d joint=%5.1f prod_asks=%5.1f" % (
        t, n, len({c[1] for c in S}), sum(c[2] for c in S) / n * 100, sum(c[3] for c in S) / n * 100)
    if ex:
        line += " exact_at_asks=%5.1f" % (sum(c[4] for c in ex) / len(ex) * 100)
    print(line)

first = {}
for tk, L in sorted(priced.items(), key=lambda kv: str(kv[1][0].get("ts"))):
    for x in L:
        if x["cls"] == "PROT_YES":
            first.setdefault((x["m"], x["s"]), x)
P = list(first.values())


def band(a):
    return "<85" if a < 0.845 else "85-89" if a < 0.895 else "90-94" if a < 0.945 else "95-97" if a < 0.975 else "98-99" if a < 0.995 else "100"


tab = collections.defaultdict(lambda: [0, 0, 0.0])
for x in P:
    for key in [(band(x["a"]), "all"), (band(x["a"]), x["d"])]:
        tab[key][0] += 1
        tab[key][1] += x["y"]
        tab[key][2] += x["a"]
dates = sorted({x["d"] for x in P})
for b in ["<85", "85-89", "90-94", "95-97", "98-99", "100"]:
    v = tab[(b, "all")]
    if v[0]:
        print("PROT YES", b, "n", v[0], "hit", round(100 * v[1] / v[0], 1), "ask", round(100 * v[2] / v[0], 1), "| by date",
              [(d[5:], tab[(b, d)][0], tab[(b, d)][1]) for d in dates if tab[(b, d)][0]])
print("PROT YES sports", collections.Counter(x["sp"] for x in P))

F = [json.loads(l) for l in open(R + "CLA-080_scripts/fills.jsonl")]
z = collections.Counter()
zd = collections.defaultdict(set)
for f in F:
    if not f.get("date") or f.get("posted") is None:
        continue
    zone = "SHORT" if f["posted"] < 25 else "MID" if f["posted"] < 100 else "LONG" if f["posted"] < 1000 else "XL"
    z[zone] += 1
    zd[zone].add(f["date"])
ds = [f["date"] for f in F if f.get("date")]
print("fills by zone", dict(z), "dates per zone", dict((k, len(v)) for k, v in zd.items()), "range", min(ds), max(ds))

ind = set()
for tk, L in priced.items():
    kg = collections.Counter(x["m"].split("-")[1] for x in L)
    for x in L:
        if kg[x["m"].split("-")[1]] == 1 and 0.845 <= x["a"] <= 0.995:
            ind.add((x["d"], x["m"], x["s"]))
dd = collections.Counter(k[0] for k in ind)
v = sorted(dd.values())
print("independent in-band unique legs", len(ind), "dates", len(dd), "median per date", v[len(v) // 2])
sl = collections.Counter(L[0]["ld"] for L in priced.values())
print("slates", len(sl), "last 8", sorted(sl.items())[-8:])
