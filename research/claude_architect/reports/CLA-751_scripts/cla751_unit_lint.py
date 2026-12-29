#!/usr/bin/env python3
"""CLA-751 unit x direction ticket lint (research prototype, standard library only).

NEVER EXECUTED in the CLA-751 runner (python3 needs approval there). The jq
programs in README.md are the executed reference; first job once python3 is
allowed is parity against l1_ticket_lint_by_sport.json / l2_ticket_coupling_factor.json.

Reads JSONL candidate tickets: {"ticket": str, "sport": str, "legs": [{"ticker": str,
"side": "yes"|"no", "p_leg": float}]} and writes one cla751.unit_lint.v1 row per ticket.
Log-only: it never changes p_leg, stake or leg choice.
"""
import json
import math
import re
import sys

GAME_RE = re.compile(r"GAME|SPREAD|TOTAL|1H|1Q")

# Pair-class miss-coupling ratios (R). Only classes that held in both time windows
# (CLA-751 section 4.3) carry a value; everything else is treated as independent (1.0).
R_TABLE = {
    "nba": {"T_ENTITY_same_side_xstat": 3.0, "T_OPP_same_entity": 0.5},
    "nhl": {"same_unit_same_dir": 1.5},
    "nfl": {"same_unit_opp_dir": 0.3},
}
# Hard named vetoes (process rules, need Blaine's sign-off before any live use).
VETO = {
    ("*", "T_OPP_same_entity"),        # CLA-718 T-OPP, all sports
    ("nfl", "same_unit_opp_dir"),      # U-NFL-SCRIPT: same team, opposite directions
    ("ncaab", "margin_opposed"),       # research only; NCAAB never on live tickets
}


def team_of(entity, matchup):
    """Longest-safe team prefix: try 3, then 2, then 4 letters against either end of the matchup."""
    for n in (3, 2, 4):
        if len(entity) > n and (entity[:n] == matchup[:n] or entity[:n] == matchup[-n:]):
            return entity[:n]
    return None


def parse(leg):
    parts = leg["ticker"].split("-")
    series = parts[0]
    game_tok = parts[1]
    is_game = bool(GAME_RE.search(series))
    is_total = "TOTAL" in series and "TEAM" not in series
    ent = re.sub(r"[0-9]", "", parts[2]) if is_game else parts[2]
    if is_total:
        unit = "GAME"
    elif is_game:
        unit = ent
    else:
        unit = team_of(parts[2], game_tok[7:])
    return {
        "lk": leg["ticker"] + ":" + leg["side"],
        "gt": game_tok,
        "stat": series.replace("PROT", ""),
        "kind": "G" if is_game else "P",
        "ent": ent,
        "unit": unit,
        "dir": -1 if leg["side"] == "yes" else 1,   # -1: misses when unit is low; +1: misses when high
        "side": leg["side"],
        "q": 1.0 - float(leg["p_leg"]),
    }


def pair_class(a, b):
    if a["kind"] == "P" and b["kind"] == "P" and a["ent"] == b["ent"]:
        if a["side"] != b["side"]:
            return "T_OPP_same_entity"
        return "rungs" if a["stat"] == b["stat"] else "T_ENTITY_same_side_xstat"
    if a["kind"] == "G" and b["kind"] == "G" and a["stat"] == b["stat"] and a["ent"] == b["ent"]:
        return "game_same_mkt_rungs"
    if a["unit"] == b["unit"]:
        rel = "same_unit"
    elif "GAME" in (a["unit"], b["unit"]):
        rel = "team_x_game"
    else:
        rel = "opp_teams"
    return rel + ("_same_dir" if a["dir"] * b["dir"] > 0 else "_opp_dir")


def lint(ticket):
    sport = ticket["sport"]
    legs = [parse(x) for x in ticket["legs"]]
    table = R_TABLE.get(sport, {})
    log_factor, classes, vetoes = 0.0, {}, []
    for i in range(len(legs)):
        for j in range(i + 1, len(legs)):
            a, b = legs[i], legs[j]
            if a["gt"] != b["gt"] or a["lk"] == b["lk"] or a["unit"] is None or b["unit"] is None:
                continue
            c = pair_class(a, b)
            if sport == "ncaab" and a["kind"] == "G" and b["kind"] == "G" and c == "opp_teams_same_dir":
                c = "margin_opposed"
            classes[c] = classes.get(c, 0) + 1
            log_factor += (table.get(c, 1.0) - 1.0) * a["q"] * b["q"]
            if ("*", c) in VETO or (sport, c) in VETO:
                vetoes.append([a["lk"], b["lk"], c])
    mid_product = math.prod(1.0 - x["q"] for x in legs)
    return {
        "schema": "cla751.unit_lint.v1",
        "ticket": ticket.get("ticket"),
        "sport": sport,
        "n_legs": len(legs),
        "pair_classes": classes,
        "vetoes": vetoes,
        "mid_product": mid_product,
        "coupling_factor": math.exp(log_factor),   # second-order; trust only when |log| < 0.1
        "shadow_product": mid_product * math.exp(log_factor),
        "action": "log_only",
        "shadow_stake_usd": 0.0,
    }


def main():
    for line in sys.stdin:
        line = line.strip()
        if line:
            print(json.dumps(lint(json.loads(line))))


if __name__ == "__main__":
    main()
