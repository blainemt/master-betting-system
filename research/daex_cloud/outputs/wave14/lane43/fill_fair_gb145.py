"""Fill/fair floor and GB-145 16-leg conflict check (synthetic only; never places bets).

Lane 33 routes are rebuilt here from its saved profiles. Lane 31's own GB-145 gate is
imported read-only and run on them. Nothing outside outputs/lane43/ is written.
"""

import importlib
import itertools
import json
import math
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
OUTPUTS = HERE.parent
LADDERS = (100, 250, 500, 1000)
SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
FEE, MARKUP, PER_GAME, FLOOR, HAIRCUT = 0.07, 0.01, 3, 0.60, 0.405
MAX_LEGS = 16
# Lane 31 CLA-305 joint floors, restated; a test checks they match Lane 31's code.
JOINT_FLOORS = {100: 0.008, 250: 0.004, 500: 0.002, 1000: 0.001}


def lane31():
    path = str(OUTPUTS / "lane31")
    if path not in sys.path:
        sys.path.append(path)
    return importlib.import_module("combo_and_mlb_hook")


def lane33_saved():
    return json.loads((OUTPUTS / "lane33" / "results_summary.json").read_text())


def build_pool(sport, profile):
    n = profile["games"] * 4
    step = (profile["p_high"] - profile["p_low"]) / (n - 1)
    return [{"sport": sport, "player": "%s-P%03d" % (sport, i), "game": i % profile["games"],
             "p": round(profile["p_high"] - step * i, 6),
             "q": round(round(profile["p_high"] - step * i, 6) + MARKUP, 6)} for i in range(n)]


def gross(legs):
    return math.prod(1 / x["q"] for x in legs)


def joint(legs, c=0.0):
    games = [x["game"] for x in legs]
    pairs = sum(math.comb(games.count(g), 2) for g in set(games))
    return math.prod(x["p"] for x in legs) * (1 - c) ** pairs


def ev(p_joint, g):
    return p_joint * (g - FEE * (g - 1)) - 1


def ev_at_fill_fair(ratio, p_joint):
    """EV when the payout is `ratio` x fair: gross = ratio / p_joint."""
    return ev(p_joint, ratio / p_joint)


def take(ordered, stop):
    per, legs = {}, []
    for x in ordered:
        if per.get(x["game"], 0) < PER_GAME:
            legs.append(x)
            per[x["game"]] = per.get(x["game"], 0) + 1
            if stop(legs):
                return legs
    return None


def lane33_route(pool, ladder):
    """Lane 33's rule: highest p first until gross reaches the ladder."""
    return take(sorted(pool, key=lambda x: (-x["p"], x["player"])),
                lambda legs: gross(legs) >= ladder)


def max_gross_16(pool):
    """Exact largest gross with at most 16 legs: longest odds first."""
    legs = take(sorted(pool, key=lambda x: x["q"]), lambda legs: len(legs) == MAX_LEGS)
    return gross(legs)


def best_within_16(pool, ladder, c, width=0.005):
    """Highest fill/fair found with gross >= ladder and <= 16 legs (binned DP, a lower bound)."""
    games = {}
    for x in pool:
        games.setdefault(x["game"], []).append(x)
    limit = math.log(ladder) + max(-math.log(x["q"]) for x in pool)
    states = {(0, 0): (0.0, 0.0, ())}
    for legs in games.values():
        options = [(k, -sum(math.log(x["q"]) for x in sub),
                    sum(math.log(x["p"] / x["q"]) for x in sub) + math.comb(k, 2) * math.log(1 - c),
                    sub)
                   for k in range(1, PER_GAME + 1) for sub in itertools.combinations(legs, k)]
        new = dict(states)
        for (n, _), (g, v, chosen) in states.items():
            for k, dg, dv, sub in options:
                if n + k > MAX_LEGS or g + dg > limit:
                    continue
                key = (n + k, int((g + dg) / width))
                old = new.get(key)
                if old is None or v + dv + g + dg > old[0] + old[1]:
                    new[key] = (g + dg, v + dv, chosen + sub)
        states = new
    found = [s for s in states.values() if s[0] >= math.log(ladder)]
    return list(max(found, key=lambda s: s[1])[2]) if found else None


def gb145_combo(legs, stake=5.0):
    """Translate a route into Lane 31's input. No team ids exist in the synthetic pool."""
    return {"protected_picks": True, "stake_usd": stake, "cash_before_usd": 100.0, "legs": [
        {"leg_id": x["player"], "sport": x["sport"], "side": "YES", "prop_type": "player_prop",
         "market_ticker": "SYN-%s*PROT" % x["player"], "event_id": "%s-G%02d" % (x["sport"], x["game"]),
         "player_id": x["player"], "stat": "synthetic", "model_hit_prob": x["p"],
         "best_quote": x["q"]} for x in legs]}


def run_gate(legs):
    result = lane31().evaluate_gb145(gb145_combo(legs))
    return {"decision": result["decision"],
            "failed": sorted(c["id"] for c in result["checks"] if c["decision"] != "pass")}


def probe_leg_gate(fill_fair):
    """Lane 31's per-leg liquidity gate on an otherwise clean synthetic quote."""
    quote = {"sport": "NFL", "bid": 0.77, "ask": 0.78, "depth_usd": 900.0,
             "quote_age_s": 5.0, "best_contracts": 100}
    if fill_fair is not None:
        quote["fill_fair"] = fill_fair
    return lane31().liquidity_gate(quote)["decision"]


def build_results():
    saved = lane33_saved()
    routes, limited, mismatches = {}, {}, []
    for sport in SPORTS:
        profile = saved["sports"][sport]["profile"]
        pool, c = build_pool(sport, profile), profile["penalty"]
        for ladder in LADDERS:
            name = "%s_%dx" % (sport, ladder)
            old = saved["sports"][sport]["kalshi"]["%dx" % ladder]
            legs = lane33_route(pool, ladder)
            if (legs is not None) != old["feasible"] or (legs and (
                    len(legs) != old["n_legs"] or abs(gross(legs) - old["gross_multiplier"]) > 1e-3)):
                mismatches.append(name)
            if legs:
                g, pi, pp = gross(legs), joint(legs), joint(legs, c)
                routes[name] = {
                    "n_legs": len(legs), "gross": g, "joint_independent": pi, "joint_penalised": pp,
                    "fill_fair_independent": g * pi, "fill_fair_penalised": g * pp,
                    "fill_fair_penalised_net_basis": (g - FEE * (g - 1)) * pp,
                    "meets_joint_floor_independent": pi >= JOINT_FLOORS[ladder],
                    "meets_joint_floor_penalised": pp >= JOINT_FLOORS[ladder],
                    "gb145": run_gate(legs),
                    "gb145_if_cut_to_16_legs": run_gate(legs[:MAX_LEGS]),
                    "gross_after_cut_to_16": gross(legs[:MAX_LEGS]),
                }
            top = max_gross_16(pool)
            if top >= ladder:
                row = {"max_gross": top}
                for label, cc in (("independent", 0.0), ("penalised", c)):
                    best = best_within_16(pool, ladder, cc)
                    g, p = gross(best), joint(best, cc)
                    row[label] = {"n_legs": len(best), "gross": g, "joint": p, "fill_fair": g * p,
                                  "ev": ev(p, g), "meets_fill_floor": g * p >= FLOOR,
                                  "meets_joint_floor": p >= JOINT_FLOORS[ladder],
                                  "gb145": run_gate(best)}
                limited[name] = row
    worked_p = 0.77 ** 20
    values = routes.values()
    return {
        "label": "SYNTHETIC - no real quotes, outcomes or out-of-sample edge",
        "assumptions": {"fee_on_profit": FEE, "markup": MARKUP, "per_game": PER_GAME,
                        "fill_fair_floor": FLOOR, "fill_fair_definition": "quoted gross x model joint p",
                        "joint_floors": JOINT_FLOORS, "max_legs": MAX_LEGS},
        "lane33_route_mismatches": mismatches,
        "fill_fair": {
            "routed_cells": len(routes),
            "below_floor_penalised": sum(v["fill_fair_penalised"] < FLOOR for v in values),
            "below_floor_independent": sum(v["fill_fair_independent"] < FLOOR for v in values),
            "below_floor_penalised_net_basis": sum(v["fill_fair_penalised_net_basis"] < FLOOR for v in values),
            "ev_20_legs_at_0405": ev_at_fill_fair(HAIRCUT, worked_p),
            "ev_20_legs_at_floor": ev_at_fill_fair(FLOOR, worked_p),
            "breakeven_fill_fair_20_legs": (1 - FEE * worked_p) / (1 - FEE),
            "lane31_leg_gate_missing_fill_fair": probe_leg_gate(None),
            "lane31_leg_gate_fill_fair_0405": probe_leg_gate(HAIRCUT),
        },
        "gb145": {
            "routed_cells": len(routes),
            "routes_over_16_legs": sum(v["n_legs"] > MAX_LEGS for v in values),
            "min_legs": min(v["n_legs"] for v in values),
            "max_legs": max(v["n_legs"] for v in values),
            "vetoed": sum(v["gb145"]["decision"] == "veto" for v in values),
            "vetoed_only_for_leg_cap": sum(v["gb145"]["failed"] == ["dabble_leg_cap"] for v in values),
            "meet_joint_floor_independent": sorted(k for k, v in routes.items() if v["meets_joint_floor_independent"]),
            "meet_joint_floor_penalised": sorted(k for k, v in routes.items() if v["meets_joint_floor_penalised"]),
            "joint_floor_times_ladder": {"%dx" % k: round(v * k, 6) for k, v in JOINT_FLOORS.items()},
            "cells_reachable_within_16": sorted(limited),
        },
        "routes": routes,
        "within_16": limited,
    }


if __name__ == "__main__":
    text = json.dumps(build_results(), indent=2, sort_keys=True) + "\n"
    (HERE / "conflict_results.json").write_bytes(text.encode())
    data = json.loads(text)
    print(json.dumps({k: data[k] for k in ("lane33_route_mismatches", "fill_fair", "gb145")}, indent=1))
    for name, row in data["within_16"].items():
        for label in ("independent", "penalised"):
            r = row[label]
            print(name, label, r["n_legs"], round(r["gross"], 1), round(r["joint"], 6),
                  round(r["fill_fair"], 3), round(r["ev"], 3), r["meets_joint_floor"], r["gb145"])
