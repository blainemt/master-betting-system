"""Reconcile Lane 37's dispute of Lane 33 (synthetic only; never places bets).

Imports nothing from either lane. Reads their saved JSON only to compare numbers.
Method: exact maximum gross for reachability, a local search for witness routes, and a
Lagrangian upper bound that holds for EVERY route, searched or not.
"""

import datetime as dt
import itertools
import json
import math
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
LADDERS = (100, 250, 500, 1000)
FEE, MARKUP, PER_GAME, FLOOR = 0.07, 0.01, 3, 0.60
LAST_DATE = dt.date(2026, 12, 26)
# sport: (games, p_high, p_low, same-game penalty). Synthetic, copied from Lane 33's inputs.
PROFILES = {
    "NBA": (8, 0.82, 0.72, 0.03), "NFL": (14, 0.80, 0.70, 0.05), "NHL": (8, 0.80, 0.68, 0.04),
    "NCAAB": (40, 0.82, 0.70, 0.03), "NCAAF": (30, 0.81, 0.69, 0.05), "MLB": (14, 0.79, 0.69, 0.02),
}


def build_pool(sport):
    """Safe rungs only, four players per game."""
    if sport not in PROFILES:
        raise ValueError("sport not in core 6: %r" % (sport,))
    games, high, low, _ = PROFILES[sport]
    n = games * 4
    pool = []
    for i in range(n):
        p = round(high - (high - low) * i / (n - 1), 6)
        pool.append({"sport": sport, "date": LAST_DATE.isoformat(), "player": i, "game": i % games,
                     "p": p, "q": round(p + MARKUP, 6), "side": "YES", "rung": "safe",
                     "market": "SYN-%s-P%03d*PROT" % (sport, i)})
    return pool


def validate_route(legs, ladder, stake_usd=5.0, protected_picks=True):
    """Return a list of rule violations (empty when the route is legal)."""
    errors = []
    if protected_picks is not True:
        errors.append("protected_picks")
    if isinstance(stake_usd, bool) or not isinstance(stake_usd, (int, float)) \
            or not math.isfinite(stake_usd) or stake_usd <= 0:
        errors.append("stake")
    if len({x["player"] for x in legs}) != len(legs):
        errors.append("duplicate_player")
    games = [x["game"] for x in legs]
    if any(games.count(g) > PER_GAME for g in set(games)):
        errors.append("per_game")
    for x in legs:
        if x["sport"] not in SPORTS:
            errors.append("sport")
        if dt.date.fromisoformat(x["date"]) > LAST_DATE:
            errors.append("date")
        if x["side"] != "YES" or not x["market"].endswith("*PROT"):
            errors.append("prot")
        if x["rung"] != "safe":
            errors.append("rung")
    if gross(legs) < ladder:
        errors.append("below_ladder")
    return errors


def gross(legs):
    return math.prod(1 / x["q"] for x in legs)


def pair_count(legs):
    games = [x["game"] for x in legs]
    return sum(math.comb(games.count(g), 2) for g in set(games))


def evaluate(legs, c):
    g = gross(legs)
    joint = math.prod(x["p"] for x in legs) * (1 - c) ** pair_count(legs)
    return {"n_legs": len(legs), "gross": g, "ev": joint * (g - FEE * (g - 1)) - 1,
            "fill_fair": joint * g}


def max_gross(pool, max_legs=None):
    """Exact: every leg multiplies gross by >1, so take the longest odds allowed."""
    per, legs = {}, []
    for x in sorted(pool, key=lambda x: x["q"]):
        if per.get(x["game"], 0) < PER_GAME and (max_legs is None or len(legs) < max_legs):
            legs.append(x)
            per[x["game"]] = per.get(x["game"], 0) + 1
    return gross(legs), legs


def game_options(pool, c):
    """Per game: every legal subset as (log gross, log fill/fair, legs)."""
    games = {}
    for x in pool:
        games.setdefault(x["game"], []).append(x)
    out = []
    for legs in games.values():
        options = []
        for k in range(PER_GAME + 1):
            for sub in itertools.combinations(legs, k):
                options.append((-sum(math.log(x["q"]) for x in sub),
                                sum(math.log(x["p"] / x["q"]) for x in sub)
                                + math.comb(k, 2) * math.log(1 - c), sub))
        out.append(options)
    return out


def bound(options, ladder):
    """Upper bound on log fill/fair over all routes with gross >= ladder.

    For any lam >= 0 and feasible route: value <= value + lam*(log gross - log ladder),
    and the right side is maximised game by game. Returns (bound, lam).
    """
    goal = math.log(ladder)

    def dual(lam):
        return sum(max(v + lam * g for g, v, _ in opts) for opts in options) - lam * goal

    lo, hi = 0.0, 5.0
    for _ in range(100):               # dual is convex in lam
        a, b = lo + (hi - lo) / 3, hi - (hi - lo) / 3
        lo, hi = (lo, b) if dual(a) < dual(b) else (a, hi)
    return dual(lo), lo


def search(pool, ladder, c):
    """Best legal route found: several feasible starts, then add / drop / swap."""
    top, top_legs = max_gross(pool)
    if top < ladder:
        return None
    options = game_options(pool, c)
    lam = bound(options, ladder)[1]
    starts = [top_legs]
    for scale in (1.0, 1.001, 1.01, 1.05, 1.2):
        legs = [x for opts in options for x in max(opts, key=lambda o: o[1] + lam * scale * o[0])[2]]
        if gross(legs) >= ladder:
            starts.append(legs)
    goal = math.log(ladder)
    best_score, best = -math.inf, None
    lg = {x["player"]: -math.log(x["q"]) for x in pool}
    lv = {x["player"]: math.log(x["p"] / x["q"]) for x in pool}
    step = math.log(1 - c)

    def score(g, v):
        return v + math.log(1 - FEE + FEE * math.exp(-g))

    for start in starts:
        legs = {x["player"]: x for x in start}
        while True:
            count = {}
            for x in legs.values():
                count[x["game"]] = count.get(x["game"], 0) + 1
            g = sum(lg[i] for i in legs)
            v = sum(lv[i] for i in legs) + step * sum(math.comb(n, 2) for n in count.values())
            move, current = None, score(g, v)
            outs = [None] + list(legs.values())
            ins = [None] + [x for x in pool if x["player"] not in legs]
            for out in outs:
                for new in ins:
                    ng, nv = g, v
                    if out:
                        ng -= lg[out["player"]]
                        nv -= lv[out["player"]] + step * (count[out["game"]] - 1)
                    if new:
                        have = count.get(new["game"], 0) - bool(out and out["game"] == new["game"])
                        if have >= PER_GAME:
                            continue
                        ng += lg[new["player"]]
                        nv += lv[new["player"]] + step * have
                    if ng >= goal + 1e-12 and score(ng, nv) > current + 1e-12:
                        move, current = (out, new), score(ng, nv)
            if move is None:
                break
            if move[0]:
                del legs[move[0]["player"]]
            if move[1]:
                legs[move[1]["player"]] = move[1]
        if score(g, v) > best_score:
            best_score, best = score(g, v), list(legs.values())
    return best


def ev_upper(log_fill_fair, ladder):
    """net/gross = 1 - f + f/gross, which is largest at gross = ladder."""
    return math.exp(log_fill_fair) * (1 - FEE + FEE / ladder) - 1


def cell(sport, ladder):
    pool, c = build_pool(sport), PROFILES[sport][3]
    top = max_gross(pool)[0]
    out = {"max_gross": top, "max_gross_16_legs": max_gross(pool, 16)[0],
           "reachable_gross": top >= ladder, "reachable_net": top - FEE * (top - 1) >= ladder}
    if top < ladder:
        return out
    legs = search(pool, ladder, c)
    limit = bound(game_options(pool, c), ladder)[0]
    out["witness"] = dict(evaluate(legs, c), violations=validate_route(legs, ladder))
    out["ev_upper_bound"] = ev_upper(limit, ladder)
    out["fill_fair_upper_bound"] = math.exp(limit)
    return out


def load(lane, name):
    path = HERE.parent / lane / name
    return json.loads(path.read_text()) if path.exists() else None


def build_results():
    lane33 = load("lane33", "results_summary.json")
    lane37 = load("lane37", "audit_results.json")
    cells = {}
    for sport in SPORTS:
        for ladder in LADDERS:
            name = "%s_%dx" % (sport, ladder)
            row = cell(sport, ladder)
            if lane33:
                old = lane33["sports"][sport]["kalshi"]["%dx" % ladder]
                row["lane33_feasible"] = old["feasible"]
                if old["feasible"]:
                    row["lane33_ev"] = old["ev_per_dollar_penalised"]
            if lane37 and "best_penalised" in lane37["cells"][name]:
                row["lane37_ev"] = lane37["cells"][name]["best_penalised"]["ev_pen"]
            cells[name] = row
    old = [v for v in cells.values() if v.get("lane33_feasible")]
    reach = [v for v in cells.values() if v["reachable_gross"]]
    with37 = [v for v in reach if "lane37_ev" in v]
    return {
        "label": "SYNTHETIC - no real quotes, outcomes or out-of-sample edge",
        "assumptions": {"fee_on_profit": FEE, "markup": MARKUP, "per_game": PER_GAME,
                        "players_per_game": 4, "fill_fair_floor": FLOOR, "profiles": PROFILES},
        "compared_with": {"lane33": bool(lane33), "lane37": bool(lane37)},
        "cells": cells,
        "summary": {
            "reachable_cells": len(reach),
            "unreachable": sorted(k for k, v in cells.items() if not v["reachable_gross"]),
            "reachable_but_lane33_infeasible": sorted(
                k for k, v in cells.items() if v["reachable_gross"] and v.get("lane33_feasible") is False),
            "lane33_cells": len(old),
            "witness_beats_lane33": sum(v["witness"]["ev"] > v["lane33_ev"] for v in old),
            "improvement_min_max": [min(v["witness"]["ev"] - v["lane33_ev"] for v in old),
                                    max(v["witness"]["ev"] - v["lane33_ev"] for v in old)] if old else None,
            "max_ev_upper_bound": max(v["ev_upper_bound"] for v in reach),
            "max_bound_gap": max(v["ev_upper_bound"] - v["witness"]["ev"] for v in reach),
            "lane37_above_bound": sum(v["lane37_ev"] > v["ev_upper_bound"] + 1e-6 for v in with37),
            "witness_minus_lane37_min_max": [
                min(v["witness"]["ev"] - v["lane37_ev"] for v in with37),
                max(v["witness"]["ev"] - v["lane37_ev"] for v in with37)] if with37 else None,
            "cells_that_cannot_meet_fill_floor": sorted(
                k for k, v in cells.items() if v["reachable_gross"] and v["fill_fair_upper_bound"] < FLOOR),
            "reachable_within_16_legs": sorted(
                k for k, v in cells.items() if v["max_gross_16_legs"] >= int(k.split("_")[1][:-1])),
        },
    }


if __name__ == "__main__":
    text = json.dumps(build_results(), indent=2, sort_keys=True) + "\n"
    (HERE / "reconcile_results.json").write_bytes(text.encode())
    print(json.dumps(json.loads(text)["summary"], indent=1))
    for name, row in json.loads(text)["cells"].items():
        w = row.get("witness", {})
        print(name, round(row["max_gross"]), w.get("n_legs"), row.get("lane33_ev"),
              w.get("ev") and round(w["ev"], 4), row.get("lane37_ev") and round(row["lane37_ev"], 4),
              row.get("ev_upper_bound") and round(row["ev_upper_bound"], 4),
              row.get("fill_fair_upper_bound") and round(row["fill_fair_upper_bound"], 4))
