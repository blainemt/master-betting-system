"""CLA-366 data profile (read-only). Usage: python3 -I profile.py <jsonl>"""
import json
import sys
from collections import Counter, defaultdict

path = sys.argv[1]
rows = [json.loads(line) for line in open(path)]
print("rows", len(rows))
print("keys", sorted(rows[0].keys()))
print("dates", min(r["date"] for r in rows), max(r["date"] for r in rows))
print("leg_type", Counter(r["leg_type"] for r in rows))
print("stat_family", Counter(r["stat_family"] for r in rows).most_common(40))
print("sport", Counter(r["sport"] for r in rows))
print("side", Counter(r["side"] for r in rows))
print("qmin", Counter(r["quote_minutes_before_start"] for r in rows).most_common(20))
print("hit", Counter(r["outcome_hit"] for r in rows))
print("ask range", min(r["ask"] for r in rows), max(r["ask"] for r in rows))

g = [r for r in rows if r["leg_type"] in ("game_team", "game_total")]
print("\nGAME LEGS", len(g))
print("sport x family x side")
c = Counter((r["sport"], r["leg_type"], r["stat_family"], r["side"]) for r in g)
for k in sorted(c):
    print(" ", k, c[k])
print("team blank by side/family", Counter((r["stat_family"], r["side"], r["team"] == "") for r in g))
print("player nonblank in game legs", sum(1 for r in g if r["player"]))
# duplicate keys
c2 = Counter((r["kalshi_ticker"], r["side"]) for r in g)
print("max rows per ticker-side", max(c2.values()), "n ticker-sides", len(c2))
c3 = Counter((r["kalshi_ticker"], r["side"], r["quote_minutes_before_start"]) for r in g)
print("max rows per ticker-side-qmin", max(c3.values()))
# spread width
w = Counter()
for r in g:
    width = round(r["ask"] - r["bid"], 2) if r["bid"] is not None else None
    b = None if width is None else ("<=0.02" if width <= 0.02 else "<=0.05" if width <= 0.05 else "<=0.10" if width <= 0.10 else ">0.10")
    w[(r["stat_family"], b)] += 1
print("width", sorted(w.items(), key=str))
# ticker prefixes
pf = Counter((r["sport"], r["stat_family"], r["kalshi_ticker"].split("-")[0]) for r in g)
for k in sorted(pf):
    print(" ", k, pf[k])
# split counts
def split(d):
    return "train" if d <= "2026-09-30" else "test" if d <= "2026-11-30" else "holdout"
sc = Counter((split(r["date"]), r["sport"], r["stat_family"]) for r in g)
for k in sorted(sc):
    print(" ", k, sc[k])
# games with ML rows
games = defaultdict(set)
for r in g:
    games[r["game"]].add(r["stat_family"])
print("games", len(games), "with ML", sum(1 for v in games.values() if "ML" in v))
print("family sets", Counter(tuple(sorted(v)) for v in games.values()))
# date per month
print("month", sorted(Counter(r["date"][:7] for r in g).items()))
# samples
import random
random.seed(1)
for fam in ("ML", "Spread", "Total"):
    xs = [r for r in g if r["stat_family"] == fam]
    for r in random.sample(xs, 8):
        print(json.dumps(r))
