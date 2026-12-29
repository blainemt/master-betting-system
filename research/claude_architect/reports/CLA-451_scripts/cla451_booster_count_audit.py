#!/usr/bin/env python3
"""CLA-451 booster-count audit (shadow only, stdlib only).

NOT EXECUTED in the authoring session (python3 was refused there). The numbers
in the report come from the inline jq programs in README.md; run
`--selftest` first, then `--replay` and compare with the README check values.

Research/shadow use only: reads a JSONL of ticket-legs, writes advisory JSONL.
It places nothing, sends no RFQ and touches no database.

Leg input fields (tl2.jsonl layout): tk, ld, m, s, a, y (optional), sp, ser, g,
cls, c7. Booster = cls == "TAIL".
"""
import argparse
import json
import math
import sys
from collections import defaultdict

SCHEMA = "cla451_booster_count_audit_v1"

# Thresholds (report section 6). Frozen before any Dec 27+ result is opened.
PROT_FLOOR = 0.96          # *PROT YES floors below this are flagged (CLA-394/396 lineage)
SPREAD_NO_FLOOR = 0.90     # core-5 alt-spread NO boosters below this are flagged (rule W1)
GAME_BOOSTER_CAP = 1       # boosters per game per ticket on protected tickets (rule GC1; not the CLA-394 "G1" gate)
NCAAB_SPORT = "cbb"        # NCAAB stays retired from live tickets


def fam(leg):
    if leg.get("cls") != "TAIL":
        return leg.get("cls")
    base = "spread" if leg.get("c7") == "spread" else "total"
    return base + "_" + leg.get("s", "yes") + ("_cbb" if leg.get("sp") == NCAAB_SPORT else "")


def miss_dist(ps):
    """Poisson-binomial distribution of misses; ps are hit probabilities."""
    d = [1.0]
    for p in ps:
        nd = [0.0] * (len(d) + 1)
        for i, v in enumerate(d):
            nd[i] += v * p
            nd[i + 1] += v * (1 - p)
        d = nd
    return d


def leg_flags(leg):
    f = []
    a = leg.get("a")
    if leg.get("cls") == "PROT_YES" and a is not None and a < PROT_FLOOR:
        f.append("prot_yes_below_96c")
    if leg.get("cls") == "TAIL" and leg.get("sp") == NCAAB_SPORT:
        f.append("ncaab_booster_retired")
    if (leg.get("cls") == "TAIL" and leg.get("sp") != NCAAB_SPORT and leg.get("c7") == "spread"
            and leg.get("s") == "no" and a is not None and a < SPREAD_NO_FLOOR):
        f.append("core5_spread_no_below_90c")
    return f


def apply_rules(legs, rules):
    """Return the legs kept under a rule set: subset of {"P96", "B", "W1", "G1"}."""
    kept = []
    for leg in legs:
        fl = leg_flags(leg)
        if "P96" in rules and "prot_yes_below_96c" in fl:
            continue
        if "B" in rules and "ncaab_booster_retired" in fl:
            continue
        if "W1" in rules and "core5_spread_no_below_90c" in fl:
            continue
        kept.append(leg)
    if "GC1" in rules:
        non = [l for l in kept if l.get("cls") != "TAIL"]
        by_game = defaultdict(list)
        for l in kept:
            if l.get("cls") == "TAIL":
                by_game[l.get("g")].append(l)
        boost = []
        for g in sorted(by_game):
            # keep the highest ask; ties by market ticker for determinism
            boost.extend(sorted(by_game[g], key=lambda l: (-(l.get("a") or 0), l.get("m")))[:GAME_BOOSTER_CAP])
        kept = non + boost
    return kept


def same_game_pairs(legs):
    by_game = defaultdict(list)
    for l in legs:
        if l.get("cls") == "TAIL":
            by_game[l.get("g")].append(l)
    out = []
    for g, ls in sorted(by_game.items()):
        for i in range(len(ls)):
            for j in range(i + 1, len(ls)):
                out.append((g, ls[i].get("m"), ls[j].get("m")))
    return out


def audit_ticket(tk, legs, rules=("P96", "B", "W1", "GC1")):
    priced = all(l.get("a") is not None for l in legs)
    kept = apply_rules(legs, set(rules))
    row = {
        "schema": SCHEMA,
        "tk": tk,
        "slate": legs[0].get("ld"),
        "n_legs": len(legs),
        "n_boosters": sum(1 for l in legs if l.get("cls") == "TAIL"),
        "n_boosters_core5": sum(1 for l in legs if l.get("cls") == "TAIL" and l.get("sp") != NCAAB_SPORT),
        "booster_families": sorted({fam(l) for l in legs if l.get("cls") == "TAIL"}),
        "same_game_booster_pairs": len(same_game_pairs(legs)),
        "flags": sorted({f for l in legs for f in leg_flags(l)}
                        | ({"same_game_booster_pair"} if same_game_pairs(legs) else set())),
        "dropped_markets": sorted(l.get("m") for l in legs if l not in kept),
        "n_legs_after": len(kept),
        "priced": priced,
        "rules": sorted(rules),
        "advisory_only": True,
    }
    if priced:
        d0 = miss_dist([l["a"] for l in legs])
        d1 = miss_dist([l["a"] for l in kept])
        row.update({
            "p_clean_at_ask": round(d0[0], 6),
            "p_le1_at_ask": round(d0[0] + (d0[1] if len(d0) > 1 else 0), 6),
            "p_clean_after": round(d1[0], 6),
            "p_le1_after": round(d1[0] + (d1[1] if len(d1) > 1 else 0), 6),
            "log_mult_at_ask": round(sum(-math.log(l["a"]) for l in legs), 6),
            "log_mult_after": round(sum(-math.log(l["a"]) for l in kept), 6),
        })
    if all("y" in l for l in legs):
        row["graded"] = True
        row["misses"] = sum(1 for l in legs if l["y"] == 0)
        row["misses_after"] = sum(1 for l in kept if l["y"] == 0)
    else:
        row["graded"] = False
    return row


def load(path):
    with open(path) as fh:
        return [json.loads(x) for x in fh if x.strip()]


def replay(legs, rules, start=None, end=None):
    by_tk = defaultdict(list)
    for l in legs:
        by_tk[l["tk"]].append(l)
    rows = []
    for tk, ls in by_tk.items():
        if not all(l.get("a") is not None for l in ls):
            continue
        ld = ls[0].get("ld")
        if (start and ld < start) or (end and ld > end):
            continue
        rows.append(audit_ticket(tk, ls, rules))
    s = {
        "tickets": len(rows),
        "clean_after": sum(1 for r in rows if r["misses_after"] == 0),
        "p_clean_after": round(sum(r["p_clean_after"] for r in rows), 1),
        "le1_after": sum(1 for r in rows if r["misses_after"] <= 1),
        "p_le1_after": round(sum(r["p_le1_after"] for r in rows), 1),
        "mean_log_mult_after": round(sum(r["log_mult_after"] for r in rows) / max(len(rows), 1), 2),
    }
    return s


def selftest():
    legs = [
        {"tk": "T", "ld": "2026-12-01", "m": "P1", "s": "yes", "a": 0.93, "y": 1, "sp": "nba", "g": "G1", "cls": "PROT_YES", "c7": "prot_yes"},
        {"tk": "T", "ld": "2026-12-01", "m": "S1", "s": "no", "a": 0.85, "y": 0, "sp": "nba", "g": "G1", "cls": "TAIL", "c7": "spread"},
        {"tk": "T", "ld": "2026-12-01", "m": "TT1", "s": "yes", "a": 0.92, "y": 0, "sp": "nba", "g": "G1", "cls": "TAIL", "c7": "team_total"},
        {"tk": "T", "ld": "2026-12-01", "m": "GT2", "s": "no", "a": 0.91, "y": 1, "sp": "nhl", "g": "G2", "cls": "TAIL", "c7": "game_total"},
        {"tk": "T", "ld": "2026-12-01", "m": "C1", "s": "no", "a": 0.95, "y": 1, "sp": "cbb", "g": "G3", "cls": "TAIL", "c7": "game_total"},
        {"tk": "T", "ld": "2026-12-01", "m": "N1", "s": "no", "a": 0.90, "y": 1, "sp": "nba", "g": "G4", "cls": "NO_CEIL", "c7": "prop_no"},
    ]
    r = audit_ticket("T", legs)
    assert r["n_boosters"] == 4 and r["n_boosters_core5"] == 3, r
    assert r["same_game_booster_pairs"] == 1, r
    assert set(r["flags"]) == {"prot_yes_below_96c", "core5_spread_no_below_90c",
                               "ncaab_booster_retired", "same_game_booster_pair"}, r
    # P96 drops P1; B drops C1; W1 drops S1; GC1 then keeps TT1 (only booster left on game G1) and GT2
    assert r["dropped_markets"] == ["C1", "P1", "S1"], r
    assert r["misses"] == 2 and r["misses_after"] == 1, r
    d = miss_dist([0.5, 0.5])
    assert abs(d[0] - 0.25) < 1e-12 and abs(d[1] - 0.5) < 1e-12
    # GC1 alone keeps the higher ask on a two-booster game
    kept = apply_rules(legs[1:3], {"GC1"})
    assert [l["m"] for l in kept] == ["TT1"], kept
    print("selftest ok")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--replay", help="tl2.jsonl path")
    ap.add_argument("--rules", default="P96,B,W1,GC1")
    ap.add_argument("--start")
    ap.add_argument("--end")
    ap.add_argument("--audit", help="ungraded pool/ticket JSONL -> shadow rows on stdout")
    a = ap.parse_args(argv)
    if a.selftest:
        selftest()
        return 0
    rules = tuple(x for x in a.rules.split(",") if x)
    if a.replay:
        print(json.dumps(replay(load(a.replay), rules, a.start, a.end)))
        return 0
    if a.audit:
        by_tk = defaultdict(list)
        for l in load(a.audit):
            by_tk[l["tk"]].append(l)
        for tk, ls in by_tk.items():
            print(json.dumps(audit_ticket(tk, ls, rules)))
        return 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
