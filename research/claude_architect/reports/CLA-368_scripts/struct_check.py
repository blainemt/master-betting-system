"""CLA-368 structure check: mirror pairs and two-sided tickers. Reads no outcomes."""
import collections

import cla368_lib as L

rows = L.load()
sides = collections.defaultdict(set)
fam = {}
for r in rows:
    sides[r["kalshi_ticker"]].add(r["side"])
    fam[r["kalshi_ticker"]] = r["stat_family"]
two = [t for t, s in sides.items() if len(s) == 2]
print("two-sided tickers", len(two), collections.Counter(fam[t] for t in two))
ek = collections.Counter((r["date"], r["game"], L.event_key(r)) for r in rows if r["stat_family"] == "ML")
print("ML event keys", len(ek), "with 2 rows", sum(1 for v in ek.values() if v == 2), "with >2", sum(1 for v in ek.values() if v > 2))
ml_games = {r["game"] for r in rows if r["stat_family"] == "ML"}
print("ML games", len(ml_games), "ML rows", sum(1 for r in rows if r["stat_family"] == "ML"))
# in a mirror pair, do the two rows always share the outcome?
grp = collections.defaultdict(list)
for r in rows:
    if r["stat_family"] == "ML":
        grp[(r["date"], r["game"], L.event_key(r))].append(r)
pairs = [v for v in grp.values() if len(v) == 2]
same_side = sum(1 for a, b in pairs if a["side"] == b["side"])
print("pairs", len(pairs), "same-side pairs (opposite teams, both YES or both NO)", same_side,
      "opposite-side pairs (true mirrors)", len(pairs) - same_side)
