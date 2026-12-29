"""CLA-368 profile: structure of the public 85-95c export. Read-only; prints only."""
import collections
import statistics

import cla368_lib as L

rows = L.load()
print("rows", len(rows))
sp = L.split_of
c = collections.Counter((sp(r["date"]), r["sport"], r["leg_type"]) for r in rows)
for k in sorted(c):
    print(k, c[k])
for s in L.SPLITS:
    ds = {r["date"] for r in rows if sp(r["date"]) == s}
    gs = {r["game"] for r in rows if sp(r["date"]) == s}
    print(s, "dates", len(ds), min(ds), max(ds), "games", len(gs))
gpd = collections.defaultdict(set)
for r in rows:
    gpd[r["date"]].add(r["game"])
for s in L.SPLITS:
    v = sorted(len(g) for d, g in gpd.items() if sp(d) == s)
    print(s, "games/date min/med/max", v[0], statistics.median(v), v[-1],
          "dates>=3", sum(x >= 3 for x in v), ">=5", sum(x >= 5 for x in v), ">=8", sum(x >= 8 for x in v),
          "of", len(v))
agg = collections.defaultdict(lambda: [0, 0.0, 0.0])
for r in rows:
    a = agg[(sp(r["date"]), L.width_bucket(r))]
    a[0] += 1
    a[1] += r["outcome_hit"]
    a[2] += r["ask"]
for k in sorted(agg):
    a = agg[k]
    print("width", k, a[0], "hit %.4f ask %.4f gap %+.4f" % (a[1] / a[0], a[2] / a[0], (a[1] - a[2]) / a[0]))
q = collections.Counter(r["quote_minutes_before_start"] for r in rows)
print("qmbs top", q.most_common(8), "min", min(q), "max", max(q))
k = collections.Counter((r["date"], r["kalshi_ticker"], r["side"]) for r in rows)
print("dup date-ticker-side rows", sum(1 for v in k.values() if v > 1))
bs = collections.defaultdict(set)
for r in rows:
    bs[r["kalshi_ticker"]].add(r["side"])
print("tickers", len(bs), "with both sides", sum(1 for v in bs.values() if len(v) == 2))
print("outcome values", collections.Counter(r["outcome_hit"] for r in rows))
print("ask values", sorted(collections.Counter(r["ask"] for r in rows).items()))
fam = collections.Counter((r["sport"], r["stat_family"], r["leg_type"], r["side"]) for r in rows)
for kk, v in sorted(fam.items()):
    print("fam", kk, v)
lg = collections.Counter(collections.Counter((r["date"], r["game"]) for r in rows).values())
print("legs per game dist (first 25)", sorted(lg.items())[:25], "max", max(lg))
gd = collections.defaultdict(set)
for r in rows:
    gd[r["game"]].add(r["date"])
print("games on >1 date", sum(1 for v in gd.values() if len(v) > 1), "of", len(gd))
# mirror structure: per game, per family, number of legs and distinct event keys
mk = collections.Counter()
for r in rows:
    mk[(r["date"], r["game"], L.event_key(r))] += 1
print("event-key multiplicity", sorted(collections.Counter(mk.values()).items()))
ex = [k for k, v in mk.items() if v > 1][:6]
for e in ex:
    print("mirror example", e, [(r["kalshi_ticker"], r["side"], r["bid"], r["ask"], r["outcome_hit"]) for r in rows
                                if (r["date"], r["game"], L.event_key(r)) == e])
# sports per date by split
sd = collections.defaultdict(collections.Counter)
for r in rows:
    sd[sp(r["date"])][r["sport"]] += 1
print({k: dict(v) for k, v in sd.items()})
