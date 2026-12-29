"""CLA-419 analysis 1: slot vs unique-leg gap (concentration), by-date clustering, and miss mechanisms.

Miss mechanism classes for a missed YES floor (realised box needed; post-mortem only, never a feature):
  DNP        : no minutes / ledger dnp
  MINUTES    : realised minutes < 0.75 x as-of min20
  VOLUME     : minutes ok, on-floor teammate makes < 0.75 x expected (as-of on-floor makes per minute x minutes)
  SHARE      : minutes and teammate makes ok, assists share of teammate makes < 0.6 x as-of share
  NARROW     : missed by exactly one assist with none of the above
  OTHER
For NO ceilings the mirror classes are MIN_UP (minutes > 1.25 x min20), SHARE_UP, VOLUME_UP, NARROW, OTHER.
"""
import json, os, collections, math
OUT = os.path.dirname(os.path.abspath(__file__)) + "/"
L = [json.loads(l) for l in open(OUT + "ast_legs_feat.jsonl")]
pg = {}
for line in open("/workspace/master-betting/research/claude_architect/reports/CLA-140_scripts/pg140.jsonl"):
    r = json.loads(line); pg.setdefault(r["id"], []).append(r)
for v in pg.values():
    v.sort(key=lambda r: r["dt"])


def clus_gap(rows, key):
    """hit - ask gap with cluster-robust SE by key."""
    g = [r for r in rows if r["o"] in ("hit", "miss") and r["ask"] is not None]
    if not g:
        return None
    n = len(g)
    e = [(1.0 if r["o"] == "hit" else 0.0) - r["ask"] for r in g]
    m = sum(e) / n
    cl = collections.defaultdict(float)
    for r, x in zip(g, e):
        cl[key(r)] += x - m
    G = len(cl)
    se = math.sqrt(sum(v * v for v in cl.values()) * (G / max(G - 1, 1))) / n
    return n, sum(r["o"] == "hit" for r in g) / n, sum(r["ask"] for r in g) / n, 100 * m, 100 * se, G


def show(name, rows, key=lambda r: r["gdate"]):
    c = clus_gap(rows, key)
    if c:
        print(f"{name:46s} n={c[0]:4d} hit={c[1]:.3f} ask={c[2]:.3f} gap={c[3]:+.1f}±{c[4]:.1f} (G={c[5]})")


uniq = {}
cnt = collections.Counter()
for r in L:
    k = r["t"] + "|" + r["s"]
    uniq.setdefault(k, r); cnt[k] += 1
U = list(uniq.values())
for r in U:
    r["nslots"] = cnt[r["t"] + "|" + r["s"]]
print("== slot vs unique, by side/series")
for nm, f in [("PROT YES", lambda r: r["s"] == "yes" and r["prot"]), ("std YES", lambda r: r["s"] == "yes" and not r["prot"]),
              ("NO", lambda r: r["s"] == "no")]:
    show("slots  " + nm, [r for r in L if f(r)])
    show("unique " + nm, [r for r in U if f(r)])
print("== PROT YES by month (slots / unique)")
for mo in ("2026-10", "2026-11", "2026-12"):
    show("slots " + mo, [r for r in L if r["s"] == "yes" and r["prot"] and r["gdate"].startswith(mo)])
    show("unique " + mo, [r for r in U if r["s"] == "yes" and r["prot"] and r["gdate"].startswith(mo)])
print("== reuse: unique PROT YES legs by number of ticket slots")
for lo, hi in ((1, 2), (2, 5), (5, 10), (10, 20), (20, 999)):
    show(f"slots {lo}-{hi-1}", [r for r in U if r["s"] == "yes" and r["prot"] and lo <= r["nslots"] < hi])
print("== slots per date (PROT YES): missed-slot share from top-2 legs")
byd = collections.defaultdict(list)
for r in L:
    if r["s"] == "yes" and r["prot"]:
        byd[r["gdate"]].append(r)
tot_m = 0; top_m = 0
for d in sorted(byd):
    rs = byd[d]
    ms = [r for r in rs if r["o"] == "miss"]
    c = collections.Counter(r["t"] for r in ms)
    top2 = sum(v for _, v in c.most_common(2))
    tot_m += len(ms); top_m += top2
    if ms:
        print(d, "slots", len(rs), "miss slots", len(ms), "unique missed", len(c), "top2 slots", top2, c.most_common(2))
print("total PROT YES miss slots", tot_m, "from top-2 legs per date", top_m)

# ---------- mechanism ----------
def mech(r):
    if r["o"] != "miss":
        return None
    if r.get("dnp") or (r.get("r_min") is not None and r["r_min"] == 0):
        return "DNP"
    if r.get("r_min") is None:
        if r.get("minutes") is not None and r.get("f_min20") and r["minutes"] < 0.75 * r["f_min20"]:
            return "MINUTES"
        return "NO_BOX"
    pid = r["pid2"]; date = r["gdate"]
    h = [x for x in pg[pid] if x["d"] < date][-20:]
    if not h or not r.get("f_min20"):
        return "NO_HIST"
    mins = sum(x["min"] for x in h)
    tm_pm = sum(sum(x["c"].get(t + "m", 0) for t in "3RMP") for x in h) / max(mins, 1)
    share = r.get("f_ash20")
    if r["s"] == "yes":
        if r["r_min"] < 0.75 * r["f_min20"]:
            return "MINUTES"
        if r["r_tm"] < 0.75 * tm_pm * r["r_min"]:
            return "VOLUME"
        if share and r["r_tm"] > 0 and r["r_ast"] / r["r_tm"] < 0.6 * share:
            return "SHARE"
        if r["rung"] is not None and r["r_ast"] == r["rung"] - 1:
            return "NARROW"
        return "OTHER"
    else:
        if r["r_min"] > 1.25 * r["f_min20"]:
            return "MIN_UP"
        if share and r["r_tm"] > 0 and r["r_ast"] / r["r_tm"] > 1.4 * share:
            return "SHARE_UP"
        if r["r_tm"] > 1.25 * tm_pm * r["r_min"]:
            return "VOLUME_UP"
        if r["rung"] is not None and r["r_ast"] == r["rung"]:
            return "NARROW"
        return "OTHER"


print("== mechanism of missed UNIQUE legs")
for s in ("yes", "no"):
    c = collections.Counter(mech(r) for r in U if r["s"] == s and r["o"] == "miss")
    cs = collections.Counter()
    for r in U:
        if r["s"] == s and r["o"] == "miss":
            cs[mech(r)] += r["nslots"]
    print(s, "unique", dict(c), "slot-weighted", dict(cs))
# also mechanisms for misses with as-of share info: realised assists distribution of YES 2+ misses
c = collections.Counter((r["rung"], r.get("r_ast", r.get("actual"))) for r in U if r["s"] == "yes" and r["o"] == "miss")
print("YES misses (rung, realised assists)", sorted(c.items(), key=lambda kv: -kv[1])[:15])
with open(OUT + "unique_legs.jsonl", "w") as fo:
    for r in U:
        r["mech"] = mech(r)
        fo.write(json.dumps(r) + "\n")
