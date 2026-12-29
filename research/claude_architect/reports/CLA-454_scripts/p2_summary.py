"""P2: ticket-level summary by posted multiple; realized credit (fill multiple / posted multiple);
miss structure; sole-miss attribution. Read-only on tickets454/legs454."""
import json, math, os, collections, statistics as st
D = os.path.dirname(os.path.abspath(__file__))
T = [json.loads(l) for l in open(os.path.join(D, "tickets454.jsonl"))]
L = [json.loads(l) for l in open(os.path.join(D, "legs454.jsonl"))]


def bucket(m):
    if m is None:
        return "na"
    for lo, hi, name in ((0, 3, "a<3x"), (3, 20, "b3-20x"), (20, 100, "c20-100x"), (100, 300, "d100-300x"),
                         (300, 1000, "e300-1kx"), (1000, 3000, "f1k-3kx"), (3000, 1e18, "g3kx+")):
        if lo <= m < hi:
            return name


rows = collections.defaultdict(list)
for t in T:
    rows[bucket(t["posted"])].append(t)
print("bucket n won0miss won<=1 medMiss expMiss@ask medCredit(fill/posted) med_fill_x  stake$ ret$")
for b in sorted(rows):
    R = rows[b]
    cr = [t["fillmult"] / t["posted"] for t in R if t["fillmult"] and t["posted"]]
    fx = [t["fillmult"] for t in R if t["fillmult"]]
    em = []
    for t in R:
        pass
    stake = sum(t["stake"] or 0 for t in R)
    ret = sum((t["contracts"] or 0) for t in R if t["won_legs"])
    print(b, len(R), sum(t["won_legs"] for t in R), sum(t["n_miss"] <= 1 for t in R),
          st.median([t["n_miss"] for t in R]),
          round(st.median(cr), 3) if cr else None, round(st.median(fx), 1) if fx else None,
          round(stake, 2), round(ret, 2))

# expected misses at ask per ticket and P(win) at ask
byT = collections.defaultdict(list)
for l in L:
    byT[l["tk"]].append(l)
tot_pw = 0; tot_w = 0
for t in T:
    ls = byT[t["tk"]]
    if all(l["a"] for l in ls):
        tot_pw += math.prod(l["a"] for l in ls)
print("tickets", len(T), "sum P(win) at ask", round(tot_pw, 2), "actual all-hit", sum(t["won_legs"] for t in T))
print("won tickets detail:")
for t in T:
    if t["won_legs"]:
        print(" ", t["ld"], t["tag"], "n", t["n"], "posted", round(t["posted"] or 0, 1), "fill", round(t["fillmult"] or 0, 1),
              "stake", t["stake"], "contracts", t["contracts"], "rev", t["revenue"], "cashed", t["cashed"])
# sole-miss attribution
sole = [t for t in T if t["n_miss"] == 1]
c = collections.Counter()
for t in sole:
    for l in byT[t["tk"]]:
        if l["y"] == 0:
            band = "97+" if (l["a"] or 0) >= 0.97 else ("90-97" if (l["a"] or 0) >= 0.90 else "<90")
            c[(l["cls"], "SG" if l["k"] > 1 else "IND", "first" if l["rg"] == 1 else "added", band)] += 1
print("one-miss tickets", len(sole))
for k, v in c.most_common():
    print("  ", k, v)
print("misses per ticket distribution", sorted(collections.Counter(t["n_miss"] for t in T).items())[:12])
print("price source by bucket", collections.Counter((bucket(t["posted"]), t["psrc"]) for t in T).most_common(30))
