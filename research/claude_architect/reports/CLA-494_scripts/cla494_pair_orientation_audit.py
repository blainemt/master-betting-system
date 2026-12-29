#!/usr/bin/env python3
"""CLA-494 same-game booster pair orientation audit (shadow / advisory only).

Standard library only. Reads ticket-leg rows, writes one JSON row per ticket.
Never places, blocks or edits a live ticket. NOT EXECUTED in the CLA-494 runner
(python3 was refused); the jq programs in README.md are the reference.
First run: python3 cla494_pair_orientation_audit.py --selftest

Leg row fields used: tk, ld, g (game code), m (market ticker), s (side yes/no),
a (ask, 0..1), cls ("TAIL" for boosters), c7 (game_total/team_total/spread), sp.
"""
import argparse
import json
import math
import re
import sys
from collections import defaultdict
from itertools import combinations

SCHEMA = "cla494_pair_orientation_audit_v1"
POS_COS = 0.5      # cos >= 0.5 and < 0.9  -> "pos"  (same game script)
NEST_COS = 0.9     # cos >= 0.9            -> "nested" (same axis, same direction)
NEG_COS = -0.5     # cos <= -0.5           -> "neg"  (hedge)
LAMBDA_REF = 3.6   # universe lift at a 15% miss rate (NBA 3.50, NCAAB 3.60, NFL 3.96, NHL 3.32)
LAMBDA_EXP = 0.91  # fitted from the 15% -> 10% lift step (3.6 -> 5.2)
P_FLOOR = 0.03


def leg_vector(leg):
    """Miss direction in (own-team, other-team) score space.

    Returns (team, own, other). team == "" for game totals (symmetric).
    spread NO on T  : miss when T wins big           -> (+1, -1)
    spread YES on T : miss when T fails to cover     -> (-1, +1)
    team total YES T: miss when T scores low         -> (-1,  0)
    team total NO T : miss when T scores high        -> (+1,  0)
    game total YES  : miss when both low             -> (-1, -1)
    game total NO   : miss when both high            -> (+1, +1)
    """
    sfx = leg["m"].split("-")[-1]
    team = re.sub(r"[0-9.]+$", "", sfx)
    sgn = 1 if leg["s"] == "no" else -1
    c7 = leg.get("c7")
    if c7 == "game_total":
        return ("", sgn, sgn)
    if c7 == "team_total":
        return (team, sgn, 0)
    return (team, sgn, -sgn)  # spread


def pair_cos(va, vb):
    ta, oa, xa = va
    tb, ob, xb = vb
    if ta == "" or tb == "" or ta == tb:
        dot = oa * ob + xa * xb
    else:
        dot = oa * xb + xa * ob
    return dot / math.sqrt((oa * oa + xa * xa) * (ob * ob + xb * xb))


def pair_class(c):
    if c >= NEST_COS:
        return "nested"
    if c >= POS_COS:
        return "pos"
    if c > NEG_COS:
        return "zero"
    return "neg"


def pair_lambda(c, pa, pb):
    """Ratio P(both miss) / (pa*pb). pa, pb are miss probabilities (1 - ask)."""
    mx = max(pa, pb)
    cls = pair_class(c)
    if cls == "nested":
        return 1.0 / mx
    if cls == "pos":
        g = max(math.sqrt(pa * pb), P_FLOOR)
        return min(LAMBDA_REF * (0.15 / g) ** LAMBDA_EXP, 1.0 / mx)
    if cls == "zero":
        return 1.0
    return 0.0


def pb_dist(ps):
    """Poisson-binomial over hit probabilities ps -> list P(k misses)."""
    d = [1.0]
    for p in ps:
        nd = [0.0] * (len(d) + 1)
        for i, v in enumerate(d):
            nd[i] += v * p
            nd[i + 1] += v * (1 - p)
        d = nd
    return d


def pair_deltas(a_a, a_b, lam, rest_asks):
    """Exact change from independence for one pair, rest independent.

    dP(clean)  = (lam-1) pa pb P0_rest
    dP(<=1)    = (lam-1) pa pb (P1_rest - P0_rest)
    """
    pa, pb = 1 - a_a, 1 - a_b
    d = pb_dist(rest_asks)
    p0 = d[0]
    p1 = d[1] if len(d) > 1 else 0.0
    k = (lam - 1.0) * pa * pb
    return k * p0, k * (p1 - p0)


def audit_ticket(legs, collection="all_or_nothing"):
    priced = all(l.get("a") is not None for l in legs)
    boosters = [l for l in legs if l.get("cls") == "TAIL"]
    by_game = defaultdict(list)
    for l in boosters:
        by_game[l["g"]].append(l)
    pairs, flags = [], set()
    for g, bs in by_game.items():
        for la, lb in combinations(bs, 2):
            c = pair_cos(leg_vector(la), leg_vector(lb))
            row = {"g": g, "ma": la["m"], "mb": lb["m"], "cos": round(c, 2), "cls": pair_class(c)}
            if priced:
                lam = pair_lambda(c, 1 - la["a"], 1 - lb["a"])
                rest = [l["a"] for l in legs if l is not la and l is not lb]
                d0, d1 = pair_deltas(la["a"], lb["a"], lam, rest)
                row.update({"lambda": round(lam, 3), "d_p_clean": d0, "d_p_le1": d1})
                harmful = d0 < 0 if collection == "all_or_nothing" else d1 < 0
                if harmful and row["cls"] in ("pos", "neg", "nested"):
                    flags.add("pair_%s_hurts_%s" % (row["cls"], collection))
            pairs.append(row)
    out = {
        "schema": SCHEMA,
        "tk": legs[0].get("tk") if legs else None,
        "slate": legs[0].get("ld") if legs else None,
        "collection": collection,
        "n_legs": len(legs),
        "n_boosters": len(boosters),
        "n_booster_games": len(by_game),
        "n_pairs": {k: sum(1 for p in pairs if p["cls"] == k) for k in ("nested", "pos", "zero", "neg")},
        "pairs": pairs,
        "flags": sorted(flags),
        "priced": priced,
        "advisory_only": True,
    }
    if priced:
        d = pb_dist([l["a"] for l in legs])
        out["p_clean_indep"] = d[0]
        out["p_le1_indep"] = d[0] + (d[1] if len(d) > 1 else 0.0)
        out["mu_misses"] = sum(1 - l["a"] for l in legs)
        out["sum_d_p_clean"] = sum(p.get("d_p_clean", 0.0) for p in pairs)
        out["sum_d_p_le1"] = sum(p.get("d_p_le1", 0.0) for p in pairs)
    return out


def _selftest():
    L = lambda m, s, c7, a, g="26DEC01AAABBB": {"tk": "T", "ld": "2026-12-01", "g": g, "m": m, "s": s, "c7": c7, "a": a, "cls": "TAIL"}
    sp_no_aaa = L("KXNBASPREAD-26DEC01AAABBB-AAA12", "no", "spread", 0.85)
    tt_yes_bbb = L("KXNBATEAMTOTAL-26DEC01AAABBB-BBB101", "yes", "team_total", 0.85)
    tt_yes_aaa = L("KXNBATEAMTOTAL-26DEC01AAABBB-AAA108", "yes", "team_total", 0.85)
    tot_no = L("KXNBATOTAL-26DEC01AAABBB-240", "no", "game_total", 0.85)
    c = lambda x, y: round(pair_cos(leg_vector(x), leg_vector(y)), 2)
    assert c(sp_no_aaa, tt_yes_bbb) == 0.71, c(sp_no_aaa, tt_yes_bbb)   # underdog stays close, twice
    assert c(sp_no_aaa, tt_yes_aaa) == -0.71                            # hedge
    assert c(sp_no_aaa, tot_no) == 0.0                                  # independent axes
    assert c(tot_no, L("KXNBATEAMTOTAL-26DEC01AAABBB-AAA130", "no", "team_total", 0.9)) == 0.71
    assert pair_class(1.0) == "nested" and pair_class(-1.0) == "neg"
    assert abs(pair_lambda(0.71, 0.15, 0.15) - 3.6) < 1e-9
    assert 5.0 < pair_lambda(0.71, 0.10, 0.10) < 5.4
    assert pair_lambda(-0.71, 0.15, 0.15) == 0.0
    d0, d1 = pair_deltas(0.85, 0.85, 3.6, [])
    assert abs(d0 - 2.6 * 0.0225) < 1e-12 and abs(d1 + 2.6 * 0.0225) < 1e-12
    d = pb_dist([0.9, 0.8])
    assert abs(sum(d) - 1) < 1e-12 and abs(d[0] - 0.72) < 1e-12 and abs(d[2] - 0.02) < 1e-12
    r = audit_ticket([sp_no_aaa, tt_yes_bbb, tt_yes_aaa], "one_miss")
    # sp NO AAA + TT YES BBB = pos; sp NO AAA + TT YES AAA = neg; TT YES BBB + TT YES AAA = zero
    assert r["n_pairs"] == {"nested": 0, "pos": 1, "zero": 1, "neg": 1}, r["n_pairs"]
    assert "pair_pos_hurts_one_miss" in r["flags"]
    r2 = audit_ticket([sp_no_aaa, tt_yes_aaa], "all_or_nothing")
    assert "pair_neg_hurts_all_or_nothing" in r2["flags"]
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--legs", help="JSONL of ticket-leg rows (e.g. CLA-206_scripts/tl2.jsonl)")
    ap.add_argument("--collection", default="all_or_nothing", choices=["all_or_nothing", "one_miss"])
    ap.add_argument("--max-slate", default="2026-12-26", help="holdout guard: ignore slates after this date")
    args = ap.parse_args()
    if args.selftest:
        _selftest()
        return
    if not args.legs:
        ap.error("--legs required")
    by_tk = defaultdict(list)
    with open(args.legs) as fh:
        for line in fh:
            r = json.loads(line)
            if r.get("ld", "") > args.max_slate:
                continue
            by_tk[r["tk"]].append(r)
    for tk in sorted(by_tk):
        sys.stdout.write(json.dumps(audit_ticket(by_tk[tk], args.collection)) + "\n")


if __name__ == "__main__":
    main()
