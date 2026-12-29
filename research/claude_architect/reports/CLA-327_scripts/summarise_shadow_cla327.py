#!/usr/bin/env python3
"""Summaries of the cla327 shadow tagger outputs and the worked-example arithmetic."""
import json
import math
import os
from collections import Counter, defaultdict
from math import comb

P = os.path.dirname(os.path.abspath(__file__)) + "/"


def rj(f):
    with open(P + f, encoding="utf-8") as fh:
        return [json.loads(x) for x in fh if x.strip()]


def shadow_summary():
    L = rj("shadow_legs_cla327_2026-12-27.jsonl")
    T = rj("shadow_tickets_cla327_2026-12-27.jsonl")
    E = rj("shadow_exposure_cla327_2026-12-27.jsonl")
    print("leg rows", len(L), "zone_status (threes legs)",
          dict(Counter(r["zone_status"] for r in L if r["leg_class"].startswith("threes"))))
    print("leg classes", dict(Counter(r["leg_class"] for r in L)))
    print("standing codes (ticket-legs)", dict(Counter(c for r in L for c in r["standing"])))
    distinct = {(x["ticker"], x["side"]): x for x in L if x["standing"]}
    print("distinct legs with a standing code, by series/side",
          dict(Counter((r["series"], r["side"]) for r in distinct.values())))
    print("ticket info codes", dict(Counter("_".join(i.split("_")[:2]) for t in T for i in t["info"])))
    print("tickets with blocks", sum(1 for t in T if t["standing_blocks"]),
          "with reviews", sum(1 for t in T if t["standing_reviews"]))
    print("max YES threes v one defence", dict(Counter(t["max_yes_threes_vs_one_defence"] for t in T)))
    print("tight-rung YES threes per ticket", dict(Counter(t["tight_rung_yes_threes"] for t in T)))
    print("same-player two threes rungs per ticket", dict(Counter(t["same_player_two_threes_rungs"] for t in T)))
    print("same-player threes+points stacks per ticket", dict(Counter(t["same_player_stacks"] for t in T)))
    print("threes NO ceilings per ticket", dict(Counter(t["threes_no_ceilings"] for t in T)))
    em = sorted(t["expected_misses_at_anchor"] for t in T)
    print("expected misses at anchor: min", em[0], "median", em[len(em) // 2], "max", em[-1])
    for t in T:
        print("   ", t["tag"], t["n_legs"], t["n_units"], t["expected_misses_at_anchor"], t["stake_usd"])
    U = [e for e in E if e["row_type"] == "unit_exposure"]
    G = [e for e in E if e["row_type"] == "threes_leg_exposure"]
    print("units", len(U), "over the 40% shadow cap", sum(1 for u in U if u["over_shadow_cap"]))
    print("distinct threes legs", len(G), "yes", sum(1 for g in G if g["side"] == "yes"),
          "no", sum(1 for g in G if g["side"] == "no"))
    print("tight-rung legs over the 20% shadow cap",
          [(g["ticker"], g["dollars"], g["share_of_slate"]) for g in G if g["over_shadow_cap"]])
    print("tight-rung legs all", [(g["ticker"], g["side_ask"], g["dollars"], g["share_of_slate"]) for g in G if g["tight_rung"]])
    print("YES threes distinct by class", dict(Counter(g["zone_class"] for g in G if g["side"] == "yes")),
          "dollar-weighted", {c: round(sum(g["dollars"] for g in G if g["side"] == "yes" and g["zone_class"] == c), 2)
                              for c in ("HI", "MID", "LO", "NA")})
    print("NO ceilings (KXNBA3PTPROT NO):")
    for g in sorted([g for g in G if g["side"] == "no"], key=lambda g: -g["dollars"]):
        print("   ", g["ticker"], "rung", g["rung"], "ask", g["side_ask"], "zone", g["zone_class"], "opp", g["opponent"],
              "$", g["dollars"], g["share_of_slate"])
    print("NO ceilings by class", dict(Counter(g["zone_class"] for g in G if g["side"] == "no")))
    by = defaultdict(set)
    for r in L:
        if r["leg_class"].startswith("threes"):
            by[(r["ticket_tag"], r["unit"])].add((r["side"], r["rung"], r["side_ask"]))
    tw = [(k, sorted(v)) for k, v in by.items() if len(v) > 1]
    print("same-player multi threes legs on one ticket:", len(tw))
    for item, n in Counter(k[1] + " " + str(v) for k, v in tw).most_common(8):
        print("   ", n, item)


def bc(k, n, p):
    return sum(comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k + 1))


def jh(p1, p2, phi):
    return p1 * p2 + phi * math.sqrt(p1 * (1 - p1) * p2 * (1 - p2))


def arithmetic():
    print("\nstack 0.92 x 0.90: independent", round(0.92 * 0.90, 4), "with phi 0.34", round(jh(0.92, 0.90, 0.34), 4))
    print("B3 conditional: P(points miss | threes miss)", round(29 / 85, 4), "P(points miss | threes hit)",
          round((60 - 29) / (702 - 85), 4), "P(threes miss | points miss)", round(29 / 60, 4))
    for p, d, lab in ((0.92, 0.007, "upper bound"), (0.92, 0.0023, "measured third")):
        for m in (3, 5, 7):
            print("zone factor on ticket probability,", lab, "p", p, "legs", m, "all HI", round(((p + d) / p) ** m, 4),
                  "all LO", round(((p - d) / p) ** m, 4))
    print("P(at most 10 of 13 | p 0.924)", round(bc(10, 13, 0.924), 4))
    print("P(at most 10 of 14 | p 0.8407)", round(bc(10, 14, 0.8407), 4))
    print("P(6 of 6 | p 0.92)", round(0.92 ** 6, 4), " P(16+ of 17 | p 0.896)", round(1 - bc(15, 17, 0.896), 4))
    for q in (0.09, 0.04, 0.02):
        print("H1 pass probability (at most 6 misses in 150) at miss rate", q, round(bc(6, 150, q), 4))
    base = 0.63 ** 16
    print("Dabble all-16 at 0.63 per leg", round(base, 6), "3 threes legs at upper bound x", round((0.656 / 0.63) ** 3, 4),
          "at measured third x", round((0.6387 / 0.63) ** 3, 4))
    for n in (828, 2000, 4000):
        print("pairs", n, "approx SE of phi", round(1 / math.sqrt(n), 4))
    for stake, mult in ((3.37, 1111.1), (3.40, 333.3), (2.50, 140.8)):
        print("stake", stake, "fill multiple", mult, "payout", round(stake * mult, 2))
    for p_leg, share in ((0.91, 0.683), (0.90, 0.849)):
        print("one leg at", p_leg, "on", share, "of slate dollars: chance it alone ends that share", round(1 - p_leg, 3),
              "; dollars on $80.88", round(80.88 * share, 2))
    for k in (40, 60, 100):
        print("P(no miss among", k, "independent 0.93 legs)", round(0.93 ** k, 5))


if __name__ == "__main__":
    shadow_summary()
    arithmetic()
