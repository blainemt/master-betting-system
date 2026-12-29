"""CLA-776 a5: live (intra-slate) version of the CLA-732 LTT class monitor.

At each placement second t, the monitor knows (a) every unique leg of the class graded on earlier
slates and (b) legs of the same slate whose game had ended before t (end = tip + sport duration;
tip = t_leg + lead*60, median per game). Naive alert: lower-tail p <= 0.05 with n >= 20; Bonferroni
block: p <= 0.10/K. The question: does same-day settled evidence raise an alarm early enough to matter
for later waves of the same slate, beyond the prior-date monitor?
Class = sport|type|band as in CLA-732. Output: a5_out.json"""
import json, math, collections, os, sys, statistics
sys.path.insert(0, os.path.dirname(__file__))
import common as C

DUR = {"nba": 150, "nhl": 160, "nfl": 200, "ncaab": 130, "ncaaf": 210, "mlb": 190}
rows = [o for o in C.load() if C.priced(o)]
for o in rows:
    o["k"] = f'{o["s"]}|{C.leg_type(o)}|{C.band(o["a"])}'
    p = o["ticker"].split("-")
    o["game"] = p[1] if len(p) > 1 else None
# game tip from lead
tips = collections.defaultdict(list)
for o in rows:
    if o.get("t") and o.get("lead") is not None and o["game"]:
        tips[o["game"]].append(o["t"] + 60 * o["lead"])
tip = {g: statistics.median(v) for g, v in tips.items()}
U = C.uniq(rows)
for o in U:
    g = tip.get(o["game"])
    o["end"] = g + 60 * DUR.get(o["s"], 180) if g else None
dates = sorted({o["d"] for o in U})


def phi(z):
    return 0.5 * math.erfc(-z / math.sqrt(2))


def stats(legs):
    s = collections.defaultdict(lambda: [0, 0, 0.0, 0.0])
    for o in legs:
        c = s[o["k"]]; c[0] += 1; c[1] += o["y"]; c[2] += o["a"]; c[3] += o["a"] * (1 - o["a"])
    res = {}
    elig = {k: c for k, c in s.items() if c[0] >= 20}
    K = max(len(elig), 1)
    for k, c in elig.items():
        z = (c[1] - c[2] + 0.5) / math.sqrt(c[3]) if c[3] > 0 else 0
        p = phi(z)
        res[k] = {"n": c[0], "p": p, "naive": p <= 0.05, "bonf": p <= 0.10 / K, "gap": (c[1] - c[2]) / c[0]}
    return res


# evaluate each ticket-leg copy at its placement second
copies = [o for o in rows if o.get("t")]
prior_cache = {}
events = collections.Counter()
cells = collections.defaultdict(list)
first_alarm = {}
for o in sorted(copies, key=lambda o: o["t"]):
    d = o["d"]
    if d not in prior_cache:
        prior_cache[d] = [u for u in U if u["d"] < d]
    prior = prior_cache[d]
    same = [u for u in U if u["d"] == d and u["end"] is not None and u["end"] < o["t"]]
    sp = stats(prior).get(o["k"])
    sl = stats(prior + same).get(o["k"])
    a_prior = bool(sp and sp["naive"])
    a_live = bool(sl and sl["naive"])
    b_prior = bool(sp and sp["bonf"])
    b_live = bool(sl and sl["bonf"])
    tag = ("both" if a_prior and a_live else ("live_only" if a_live else ("prior_only" if a_prior else "none")))
    cells[("naive", tag)].append(o)
    cells[("bonf", "both" if b_prior and b_live else ("live_only" if b_live else ("prior_only" if b_prior else "none")))].append(o)
    if a_live and not a_prior:
        first_alarm.setdefault((d, o["k"]), {"t": o["t"], "same_day_settled": sum(1 for u in same if u["k"] == o["k"]),
                                             "n": sl["n"], "gap_pp": round(100 * sl["gap"], 2), "p": round(sl["p"], 4)})
    events[(d, len(same) > 0)] += 1
out = {"copies": len(copies), "unique": len(U),
       "copies_with_any_same_day_settled_evidence": sum(v for k, v in events.items() if k[1]),
       "cells": {f"{a}|{b}": C.gap_stats(v) | {"unique_legs": len({(o['d'], o['l']) for o in v}), "tickets": len({o['tk'] for o in v})}
                 for (a, b), v in sorted(cells.items())},
       "live_only_alarm_first_fire": {f"{k[0]}|{k[1]}": v for k, v in sorted(first_alarm.items())},
       "fired_classes": {f"{a}|{b}": collections.Counter(f'{o["d"]}|{o["k"]}' for o in v).most_common(12)
                         for (a, b), v in sorted(cells.items()) if b != "none"},
       "hand_rule_share": {f"{a}|{b}": round(sum(1 for o in v if C.hand_rule(o)) / len(v), 3) for (a, b), v in sorted(cells.items())},
       "after_hand_rules": {f"{a}|{b}": C.gap_stats([o for o in v if not C.hand_rule(o)]) for (a, b), v in sorted(cells.items())},
       "hand_rule_share_of_live_only_naive": round(sum(1 for o in cells[("naive", "live_only")] if C.hand_rule(o)) / max(1, len(cells[("naive", "live_only")])), 3)}
json.dump(out, open(f"{C.R}/CLA-776_scripts/a5_out.json", "w"), indent=1)
print(json.dumps(out, indent=0))
