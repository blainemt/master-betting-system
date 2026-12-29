#!/usr/bin/env python3
"""CLA-104 prototype: same-game relation labels, fixed correlation table lookup,
pair and block joint probability, veto matching and shadow records.

STATUS: NOT EXECUTED. Python is refused in the research runner, so this file has
never been run. Run `python3 cla104_same_game_joint.py --selftest` before any use.

Research prototype only. It reads a JSON list of legs and writes JSONL to stdout.
It opens no database, imports nothing from production and places nothing.

Input leg: {"ticker": "KXNBAPTSPROT-26DEC27DALSAC-DALCFLAGG32-20", "side": "yes",
            "p": 0.86, "ask": 0.86, "ticket_id": "T1", "abs_line": 11.5, "dog10": true}
`p` is the leg probability the builder uses (the ask until something beats it).
"""
import argparse
import json
import math
import os
import re
import sys
from itertools import combinations

CORE6 = {"nba", "nfl", "nhl", "cbb", "cfb", "mlb"}

# Series prefix -> sport. NCAAB and MLB prefixes must be confirmed against the live
# series list before use; they are placeholders taken from the ticket ledger.
SPORT_PREFIX = [
    ("KXNBA", "nba"), ("KXNFL", "nfl"), ("KXNHL", "nhl"),
    ("KXNCAAMB", "cbb"), ("KXNCAAB", "cbb"), ("KXNCAAF", "cfb"), ("KXMLB", "mlb"),
]
TEAM_STATS = {"SPREAD", "TEAMTOTAL", "GAME", "1HSPREAD"}
GAME_STATS = {"TOTAL", "1HTOTAL"}
SCORING = {"PTS", "PRA", "3PT"}

HERE = os.path.dirname(os.path.abspath(__file__))
TABLE_PATH = os.path.join(HERE, "cla104_phi_table.json")


def parse_leg(leg):
    """Add sport, stat, prot, game, level, unit, team_side, rung to a leg dict."""
    parts = leg["ticker"].split("-")
    series, game = parts[0], parts[1]
    sport = next((s for pre, s in SPORT_PREFIX if series.startswith(pre)), None)
    if sport not in CORE6:
        raise ValueError("leg outside the six core sports: %s" % leg["ticker"])
    pre = next(p for p, s in SPORT_PREFIX if series.startswith(p))
    stat = series[len(pre):]
    prot = stat.endswith("PROT")
    if prot:
        stat = stat[:-4]
    tail = game[7:]  # team codes after YYMONDD
    out = dict(leg, sport=sport, stat=stat, prot=prot, game=game)
    if stat in GAME_STATS:
        out.update(level="G", unit="GAME", team_side="G", rung=parts[2] if len(parts) > 2 else "")
        return out
    if stat in TEAM_STATS:
        m = re.match(r"^([A-Z]+)(\d*)$", parts[2])
        team, rung = (m.group(1), m.group(2)) if m else (parts[2], "")
        out.update(level="T", unit=team, team_side=_side(tail, team), rung=rung)
        return out
    unit = parts[2]
    out.update(level="P", unit=unit, team_side=_side(tail, unit), rung=parts[3] if len(parts) > 3 else "")
    return out


def _side(tail, unit):
    """A if the unit starts with the first team code of the game, B if the second.
    Heuristic: prefer the slate table's team map when it is available."""
    for n in range(min(4, len(tail) - 2), 1, -1):
        if unit.startswith(tail[:n]) and not unit.startswith(tail[-n:]):
            return "A"
        if unit.startswith(tail[-n:]) and not unit.startswith(tail[:n]):
            return "B"
    return "A" if unit.startswith(tail[:2]) else "B"


def relation(x, y):
    """Relation label for two parsed legs from the same game (report section 1.3)."""
    lx, ly = x["level"], y["level"]
    if lx == "P" and ly == "P":
        if x["unit"] == y["unit"]:
            return "ladder" if x["stat"] == y["stat"] else "same"
        return "tm" if x["team_side"] == y["team_side"] else "opp"
    if {lx, ly} == {"P", "T"}:
        p, t = (x, y) if lx == "P" else (y, x)
        return "own" if p["team_side"] == t["team_side"] else "oth"
    if {lx, ly} == {"P", "G"}:
        return "pg"
    if lx == "T" and ly == "T":
        if x["team_side"] == y["team_side"]:
            return "ladder" if x["stat"] == y["stat"] else "sameT"
        return "oppT"
    if {lx, ly} == {"T", "G"}:
        return "tg"
    return "ladder" if x["stat"] == y["stat"] else "gg"


def _grp(leg):
    st = leg["stat"]
    return "SCO" if st in SCORING else st


def family(x, y):
    """Family key used by the correlation table (report section 9.1)."""
    rel = relation(x, y)
    sp = x["sport"]
    if rel in ("same", "tm", "opp"):
        labs = sorted(["%s.%s" % (_grp(x), x["side"]), "%s.%s" % (_grp(y), y["side"])])
        return "%s %s %s" % (sp, rel, "+".join(labs))
    if rel in ("pg", "own", "oth"):
        p, s = (x, y) if x["level"] == "P" else (y, x)
        return "%s %s %s.%s+%s.%s" % (sp, rel, _grp(p), p["side"], s["stat"], s["side"])
    a, b = sorted([x, y], key=lambda l: (l["stat"], l["side"]))
    return "%s %s %s.%s+%s.%s" % (sp, rel, a["stat"], a["side"], b["stat"], b["side"])


def load_table(path=TABLE_PATH):
    with open(path) as fh:
        tab = json.load(fh)
    return {c["family"]: c for c in tab["cells"]}


def pair_joint(p1, p2, phi):
    """P(both hit) = p1 p2 + phi sqrt(p1 q1 p2 q2), kept inside the feasible range."""
    v = math.sqrt(p1 * (1 - p1) * p2 * (1 - p2))
    lo, hi = max(0.0, p1 + p2 - 1.0), min(p1, p2)
    return min(hi, max(lo, p1 * p2 + phi * v))


def kappa(p1, p2, phi):
    """Miss ratio of leg 2 given leg 1 hits: below 1 means the legs win together."""
    j = pair_joint(p1, p2, phi)
    return ((p1 - j) / p1) / (1 - p2) if p1 > 0 and p2 < 1 else 1.0


def implied_phi(p1, p2, surcharge=0.057):
    """Pair correlation that a maker's same-game surcharge would need to be fair."""
    v = math.sqrt(p1 * (1 - p1) * p2 * (1 - p2))
    return surcharge * p1 * p2 / v if v > 0 else float("inf")


def block_joint(legs, table, apply_table=True):
    """Joint probability of a same-game block: product of leg probabilities, times
    the joint gain of each table pair whose use is 'probability', capped at min p.
    Rule S2: no other pair changes the number."""
    prod = 1.0
    for l in legs:
        prod *= l["p"]
    if apply_table:
        for x, y in combinations(legs, 2):
            cell = table.get(family(x, y))
            if cell and cell.get("use") == "probability" and cell.get("phi_use"):
                prod *= pair_joint(x["p"], y["p"], cell["phi_use"]) / (x["p"] * y["p"])
    return min(prod, min(l["p"] for l in legs))


def positions(legs, table):
    """Number of exposure positions in a block: pairs marked 'exposure' or
    'probability' in the table count as one position (rules S7, S8)."""
    parent = list(range(len(legs)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, j in combinations(range(len(legs)), 2):
        cell = table.get(family(legs[i], legs[j]))
        if cell and cell.get("use") in ("exposure", "probability"):
            parent[find(i)] = find(j)
    return len({find(i) for i in range(len(legs))})


def hard_reject(x, y):
    """Enforced rejections (S1): same player twice, or two rungs of one market."""
    rel = relation(x, y)
    if rel == "ladder":
        return "S1_ladder"
    if rel == "same":
        return "S1_same_player"
    return None


def shadow_records(legs, table, slate):
    """Yield pair, block and ticket records for one ticket's legs."""
    parsed = [parse_leg(l) for l in legs]
    for l in parsed:
        # S10: every YES player prop must be a *PROT contract, in every sport.
        # CLA-077 reports no NHL *PROT series, so an NHL YES player prop fails here.
        if l["level"] == "P" and l["side"] == "yes" and not l["prot"]:
            l["_rule_fail"] = "S10_yes_prop_not_prot"
    by_game = {}
    for l in parsed:
        by_game.setdefault(l["game"], []).append(l)
    ticket_p, ticket_p_tab, fails, vetoes, shadow_v, max_pos = 1.0, 1.0, [], [], [], 0
    fails += [l["_rule_fail"] for l in parsed if "_rule_fail" in l]
    tid = legs[0].get("ticket_id")
    for game, block in sorted(by_game.items()):
        for x, y in combinations(block, 2):
            fam = family(x, y)
            cell = table.get(fam, {})
            phi = cell.get("phi", 0.0)
            rej = hard_reject(x, y)
            if rej:
                fails.append(rej)
            v = cell.get("veto")
            if v:
                (vetoes if v == "V1" else shadow_v).append(v)
            yield {"rec": "pair", "schema": "cla104.same_game.v1", "slate": slate, "ticket_id": tid,
                   "sport": x["sport"], "game": game,
                   "leg_a": "%s|%s" % (x["ticker"], x["side"]), "leg_b": "%s|%s" % (y["ticker"], y["side"]),
                   "relation": relation(x, y), "family": fam, "p_a": x["p"], "p_b": y["p"],
                   "ask_a": x.get("ask"), "ask_b": y.get("ask"),
                   "phi_table": phi, "phi_use": cell.get("use", "product"),
                   "joint_indep": round(x["p"] * y["p"], 4), "joint_phi": round(pair_joint(x["p"], y["p"], phi), 4),
                   "kappa": round(kappa(x["p"], y["p"], phi), 3),
                   "G": round(pair_joint(x["p"], y["p"], phi) / (x["p"] * y["p"]), 4),
                   "veto": v, "quote_with": None, "quote_without": None, "result_a": None, "result_b": None}
        bp = block_joint(block, table, apply_table=False)
        bt = block_joint(block, table, apply_table=True)
        pos = positions(block, table)
        max_pos = max(max_pos, pos)
        ticket_p *= bp
        ticket_p_tab *= bt
        n_prot_dog = {}
        for l in block:
            if l["prot"] and l["side"] == "yes" and l.get("dog10"):
                n_prot_dog[l["team_side"]] = n_prot_dog.get(l["team_side"], 0) + 1
        yield {"rec": "block", "schema": "cla104.same_game.v1", "slate": slate, "ticket_id": tid,
               "sport": block[0]["sport"], "game": game, "n_legs": len(block),
               "n_players": len({l["unit"] for l in block if l["level"] == "P"}),
               "n_prot": sum(1 for l in block if l["prot"]), "positions": pos,
               "block_p_product": round(bp, 4), "block_p_table": round(bt, 4),
               "min_p": min(l["p"] for l in block),
               "abs_line": block[0].get("abs_line"), "dog10": any(l.get("dog10") for l in block),
               "s5_flag": any(n > 2 for n in n_prot_dog.values()), "result": None}
    yield {"rec": "ticket", "schema": "cla104.same_game.v1", "slate": slate, "ticket_id": tid,
           "stake_usd": legs[0].get("stake_usd"), "n_legs": len(parsed), "n_games": len(by_game),
           "max_positions_per_game": max_pos, "ticket_p_product": round(ticket_p, 6),
           "ticket_p_table": round(ticket_p_tab, 6), "vetoes_hit": sorted(set(vetoes)),
           "shadow_vetoes_hit": sorted(set(shadow_v)), "rules_failed": sorted(set(fails)), "result": None}


def selftest():
    """Golden values from the report (sections 5.1 and 6)."""
    assert abs(pair_joint(0.86, 0.87, 0.72) - 0.832) < 0.001
    assert abs(pair_joint(0.85, 0.85, 0.149) - 0.741) < 0.001
    assert abs(pair_joint(0.88, 0.83, -0.156) - 0.711) < 0.001
    assert abs(kappa(0.86, 0.86, 0.235) - 0.765) < 0.002
    assert abs(implied_phi(0.90, 0.90) - 0.513) < 0.001
    assert abs(implied_phi(0.85, 0.85) - 0.323) < 0.001
    assert pair_joint(0.95, 0.95, 5.0) == 0.95  # capped at the feasible maximum
    a = parse_leg({"ticker": "KXNBAPTSPROT-26DEC23DALSAC-DALCFLAGG32-20", "side": "yes", "p": 0.86})
    b = parse_leg({"ticker": "KXNBA3PTPROT-26DEC23DALSAC-DALCFLAGG32-2", "side": "yes", "p": 0.87})
    c = parse_leg({"ticker": "KXNBAAST-26DEC23DALSAC-SACDACUFF5-12", "side": "no", "p": 0.90})
    d = parse_leg({"ticker": "KXNBASPREAD-26DEC23DALSAC-SAC19", "side": "no", "p": 0.86})
    e = parse_leg({"ticker": "KXNBATOTAL-26DEC23DALSAC-206", "side": "yes", "p": 0.84})
    assert a["prot"] and a["stat"] == "PTS" and a["team_side"] == "A" and c["team_side"] == "B"
    assert relation(a, b) == "same" and family(a, b) == "nba same SCO.yes+SCO.yes"
    assert relation(a, c) == "opp" and relation(a, d) == "oth" and relation(a, e) == "pg"
    assert family(a, d) == "nba oth SCO.yes+SPREAD.no" and family(a, e) == "nba pg SCO.yes+TOTAL.yes"
    assert relation(d, e) == "tg" and hard_reject(a, b) == "S1_same_player"
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--legs", help="JSON file holding a list of legs for one ticket (default: stdin)")
    ap.add_argument("--slate", default="", help="slate date, YYYY-MM-DD")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        selftest()
        return
    legs = json.load(open(args.legs)) if args.legs else json.load(sys.stdin)
    table = load_table()
    for rec in shadow_records(legs, table, args.slate):
        sys.stdout.write(json.dumps(rec) + "\n")


if __name__ == "__main__":
    main()
