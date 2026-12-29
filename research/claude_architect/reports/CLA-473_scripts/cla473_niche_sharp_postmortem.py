#!/usr/bin/env python3
"""CLA-473 shadow lint and post-mortem grader: niche models and reverse-engineered sharp accounts.

NOT EXECUTED: the parallel runner refused python3 on Dec 27, 2026. The jq programs in README.md
are the reference; this is a standard-library port of passes p1 (flags), p2 (ticket
counterfactual with exact random-drop null) and p9 (sole-miss killers).

Shadow only. Never places orders, never sends RFQs, never opens a database.
Input: JSONL rows shaped like CLA-473_scripts/pl473.jsonl
  (ticket, tk, sd, sport, cls, a, b, mid, cp, mp, p_engine/pe, y, stake, d, game, unit).

Usage:
  python3 cla473_niche_sharp_postmortem.py lint   --legs pool.jsonl  > shadow_legs.jsonl
  python3 cla473_niche_sharp_postmortem.py grade  --legs pl473.jsonl > grade.json
  python3 cla473_niche_sharp_postmortem.py --selftest
"""
import argparse
import json
import math
import sys
from collections import defaultdict

SCHEMA_LEG = "cla473.niche_sharp.leg.v1"
SCHEMA_TICKET = "cla473.niche_sharp.ticket.v1"
E3 = 0.03
E5 = 0.05
D2 = 0.02
PROT_MIN = 0.96
B98 = 0.98
WIDE_C = 5
MIN_BID = 0.30
PROT_HAIRCUT = 0.06


def mid_of(leg):
    a, b = leg.get("a"), leg.get("b")
    if a is None or b is None or b < MIN_BID:
        return None
    return (a + b) / 2.0


def cal_p_true(leg):
    cp, a = leg.get("cp"), leg.get("a")
    if cp is None or a is None or cp == a:
        return None
    return cp


def standing_cut(leg):
    a = leg.get("a")
    return ((leg.get("cls") == "PROT_FLOOR_YES" and a is not None and a < PROT_MIN)
            or leg.get("cls") == "STD_PROP_YES"
            or leg.get("sport") == "ncaab")


def leg_flags(leg):
    """Return the shadow fields for one leg (placement-time information only)."""
    a = leg.get("a")
    m = leg.get("mid") if leg.get("mid") is not None else mid_of(leg)
    cpt = cal_p_true(leg)
    mp = leg.get("mp")
    pe = leg.get("pe", leg.get("p_engine"))
    edges = [x - m for x in (cpt, mp) if x is not None and m is not None]
    edge = max(edges) if edges else None
    width = round((a - leg["b"]) * 100) if (a is not None and leg.get("b") is not None) else None
    kappa = None
    if m is not None and a is not None and 0 < m < 1 and 0 < a < 1:
        kappa = math.log(a) / math.log(m)
    flags = []
    if standing_cut(leg):
        flags.append("S3_BLOCK")
    if edge is not None and edge >= E3:
        flags.append("E3_SHADOW")
    if edge is not None and edge >= E5:
        flags.append("E5_SHADOW")
    if cpt is not None and a is not None and cpt <= a - D2:
        flags.append("D2_SHADOW")
    prot_hc = (leg.get("cls") == "PROT_FLOOR_YES" and a is not None and a < PROT_MIN
               and pe is not None and abs(pe - (a - PROT_HAIRCUT)) < 0.005)
    if prot_hc:
        flags.append("ENGINE_EQ_PROT_HAIRCUT")
    if a is not None and a >= B98:
        flags.append("B98_EFFICIENCY")
    if width is not None and width >= WIDE_C:
        flags.append("WIDE5_SHADOW")
    return {"mid": m, "cal_p_true": cpt, "edge_model": edge, "kappa": kappa, "width_c": width,
            "standing_cut": standing_cut(leg), "engine_is_prot_haircut": prot_hc, "flags": flags}


def null_rescue(n, misses, k):
    """Exact P(a random k-of-n drop removes every miss and keeps at least one leg)."""
    if misses == 0 or k < misses or k >= n:
        return 0.0
    p = 1.0
    for i in range(misses):
        p *= (k - i) / (n - i)
    return p


RULES = {
    "E3": lambda l, f: f["edge_model"] is not None and f["edge_model"] >= E3,
    "D2": lambda l, f: "D2_SHADOW" in f["flags"],
    "K85": lambda l, f: f["kappa"] is not None and f["kappa"] < 0.85,
    "B85": lambda l, f: l["a"] < 0.85,
    "B98": lambda l, f: l["a"] >= B98,
    "WIDE5": lambda l, f: f["width_c"] is not None and f["width_c"] >= WIDE_C,
    "P96": lambda l, f: l.get("cls") == "PROT_FLOOR_YES" and l["a"] < PROT_MIN,
    "STAND3": lambda l, f: f["standing_cut"],
}


def counterfactual(tickets, rule):
    """Mirror of pass p2 for one rule. tickets: dict ticket_id -> list of legs with y and mid."""
    out = defaultdict(float)
    for legs in tickets.values():
        if any(l.get("mid") is None for l in legs):
            continue
        fl = [leg_flags(l) for l in legs]
        drop = [RULES[rule](l, f) for l, f in zip(legs, fl)]
        dropped = [l for l, d in zip(legs, drop) if d]
        kept = [l for l, d in zip(legs, drop) if not d]
        n, k = len(legs), len(dropped)
        misses = sum(1 - l["y"] for l in legs)
        out["tickets"] += 1
        out["affected"] += 1 if k else 0
        out["legs_dropped"] += k
        out["dropped_misses"] += sum(1 - l["y"] for l in dropped)
        out["passed_winners"] += sum(l["y"] for l in dropped)
        out["exp_miss_mid"] += sum(1 - l["mid"] for l in dropped)
        if dropped and kept and all(l["y"] == 1 for l in kept) and any(l["y"] == 0 for l in dropped):
            out["rescued"] += 1
        if dropped and kept:
            out["rescued_exp_mid"] += math.prod(l["mid"] for l in kept) - math.prod(l["mid"] for l in legs)
        if kept:
            out["random_null"] += null_rescue(n, misses, k)
    out["rule"] = rule
    return dict(out)


def sole_miss_killers(tickets):
    """Mirror of pass p9: legs that were the only miss on a ticket."""
    kills = defaultdict(lambda: {"kills": 0})
    for legs in tickets.values():
        if any(l.get("mid") is None for l in legs):
            continue
        miss = [l for l in legs if l["y"] == 0]
        if len(miss) != 1:
            continue
        l = miss[0]
        key = l["tk"] + "|" + l["sd"]
        f = leg_flags(l)
        row = kills[key]
        row.update({"tk": l["tk"], "cls": l.get("cls"), "a": l["a"], "mid": l["mid"],
                    "e3": "E3_SHADOW" in f["flags"], "s3": f["standing_cut"]})
        row["kills"] += 1
    return sorted(kills.values(), key=lambda r: -r["kills"])


def read_jsonl(path):
    with open(path) as fh:
        return [json.loads(x) for x in fh if x.strip()]


def group_tickets(rows):
    t = defaultdict(list)
    for r in rows:
        t[r["ticket"]].append(r)
    return t


def lint(rows, slate=None):
    for r in rows:
        f = leg_flags(r)
        yield {"schema": SCHEMA_LEG, "shadow_only": True, "slate": slate or r.get("d"),
               "ticket_id": r.get("ticket"), "ticker": r.get("tk"), "side": r.get("sd"),
               "sport": r.get("sport"), "cls": r.get("cls"), "ask": r.get("a"), "bid": r.get("b"),
               "cal_p": r.get("cp"), "model_p": r.get("mp"), "p_engine": r.get("pe", r.get("p_engine")),
               "result": None, "clv_c": None, "graded_at": None, **f}


def selftest():
    legs = [
        {"ticket": "T1", "tk": "A", "sd": "no", "sport": "nba", "cls": "PROP_CEILING_NO", "a": 0.91, "b": 0.89, "mid": 0.90, "cp": 0.94, "mp": None, "pe": 0.91, "y": 0},
        {"ticket": "T1", "tk": "B", "sd": "yes", "sport": "nba", "cls": "PROT_FLOOR_YES", "a": 0.90, "b": 0.86, "mid": 0.88, "cp": 0.90, "mp": None, "pe": 0.84, "y": 1},
        {"ticket": "T1", "tk": "C", "sd": "no", "sport": "nhl", "cls": "TAIL_TOTAL_NO", "a": 0.93, "b": 0.91, "mid": 0.92, "cp": None, "mp": None, "pe": 0.93, "y": 1},
    ]
    f0, f1 = leg_flags(legs[0]), leg_flags(legs[1])
    assert "E3_SHADOW" in f0["flags"] and not f0["standing_cut"]
    assert f1["engine_is_prot_haircut"] and f1["standing_cut"]
    assert abs(null_rescue(3, 1, 1) - 1 / 3) < 1e-12
    assert null_rescue(3, 2, 1) == 0.0 and null_rescue(3, 1, 3) == 0.0
    cf = counterfactual(group_tickets(legs), "E3")
    assert cf["rescued"] == 1 and cf["dropped_misses"] == 1 and cf["passed_winners"] == 0
    cf2 = counterfactual(group_tickets(legs), "STAND3")
    assert cf2["rescued"] == 0 and cf2["passed_winners"] == 1
    assert sole_miss_killers(group_tickets(legs))[0]["kills"] == 1
    print("selftest ok")


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("cmd", nargs="?", choices=["lint", "grade"])
    p.add_argument("--legs")
    p.add_argument("--slate")
    p.add_argument("--selftest", action="store_true")
    a = p.parse_args(argv)
    if a.selftest:
        selftest()
        return 0
    rows = read_jsonl(a.legs)
    if a.cmd == "lint":
        for row in lint(rows, a.slate):
            print(json.dumps(row))
    elif a.cmd == "grade":
        t = group_tickets(rows)
        print(json.dumps({"rules": [counterfactual(t, r) for r in RULES],
                          "sole_miss_killers": sole_miss_killers(t)}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
