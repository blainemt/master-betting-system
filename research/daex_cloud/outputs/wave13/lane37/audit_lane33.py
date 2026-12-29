"""Independent adversarial audit of outputs/lane33 (synthetic only; never places bets).

All math and search is re-implemented here. The lane33 module is imported ONLY in
probe_guards(), to observe how its input guards behave. Run writes audit_results.json.
"""

import hashlib
import json
import math
import re
import sys
from itertools import combinations
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
TARGET = HERE.parent / "lane33"
SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
LADDERS = (100, 250, 500, 1000)
FEE, MARKUP, PER_GAME, PLAYERS = 0.07, 0.01, 3, 4
FILL_FLOOR = 0.60          # from bundles/LANE2 brief
BIN = 0.001                # log-gross bin width of the search


def net_profit_fee(gross, f=FEE):
    return gross - f * (gross - 1)


def net_price_fee(gross, f=FEE):
    """ASSUMED alternative (from memory, unverified): fee f*P*(1-P) per contract, paid on top."""
    price = 1.0 / gross
    return 1.0 / (price + f * price * (1 - price))


def solve_gross(target, net_fn, f=FEE):
    lo, hi = 1.0, target * 3.0
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if net_fn(mid, f) < target else (lo, mid)
    return hi


def build_pool(sport, profile):
    """Safe-rung legs only, as (p, quote, player_index, game_index)."""
    games = profile["games"]
    total = games * PLAYERS
    step = (profile["p_high"] - profile["p_low"]) / (total - 1)
    out = []
    for i in range(total):
        p = round(profile["p_high"] - step * i, 6)
        out.append((p, round(p + MARKUP, 6), i, i % games))
    return out


def pairs_of(legs):
    return sum(1 for a, b in combinations(legs, 2) if a[3] == b[3])


def metrics(legs, c, f=FEE):
    gross = 1.0
    ind = 1.0
    for p, q, _, _ in legs:
        gross /= q
        ind *= p
    m = pairs_of(legs)
    pen = ind * (1 - c) ** m
    return {"n_legs": len(legs), "same_game_pairs": m, "gross": gross, "net": net_profit_fee(gross, f),
            "p_ind": ind, "p_pen": pen,
            "ev_ind": ind * net_profit_fee(gross, f) - 1,
            "ev_pen": pen * net_profit_fee(gross, f) - 1,
            "fill_fair_ind": gross * ind, "fill_fair_pen": gross * pen}


def greedy(pool, ladder=None, n_legs=None, capped=()):
    """My restatement of lane33's selection rule (highest p first)."""
    chosen, per = [], {}
    for leg in pool:                     # pool is already in descending p
        if leg[2] in capped or per.get(leg[3], 0) >= PER_GAME:
            continue
        chosen.append(leg)
        per[leg[3]] = per.get(leg[3], 0) + 1
        if n_legs is not None and len(chosen) == n_legs:
            return chosen
        if n_legs is None and math.prod(1 / x[1] for x in chosen) >= ladder:
            return chosen
    return None


def max_gross(pool, capped=()):
    """Exact maximum gross: every factor 1/q > 1, so take the 3 lowest-p legs per game."""
    by_game = {}
    for leg in pool:
        if leg[2] not in capped:
            by_game.setdefault(leg[3], []).append(leg)
    legs = [x for g in sorted(by_game) for x in sorted(by_game[g])[:PER_GAME]]
    return math.prod(1 / x[1] for x in legs), legs


def best_route(pool, ladder, c, capped=(), width=BIN):
    """Search safe-rung subsets (<=3 per game) reaching gross>=ladder for the highest EV.

    Binned dynamic programme: every answer is truly feasible; optimality is up to bin width.
    """
    by_game = {}
    for leg in pool:
        if leg[2] not in capped:
            by_game.setdefault(leg[3], []).append(leg)
    goal = math.log(ladder)
    biggest = max(-math.log(x[1]) for x in pool)
    limit = goal + biggest + 1e-9        # beyond this a leg can be dropped, raising EV
    lc = math.log(1 - c)
    states = {0: (0.0, 0.0, ())}         # bin -> (log gross, log p, legs)
    for game in sorted(by_game):
        options = []
        for k in range(1, PER_GAME + 1):
            for sub in combinations(by_game[game], k):
                options.append((-sum(math.log(x[1]) for x in sub),
                                sum(math.log(x[0]) for x in sub) + lc * k * (k - 1) / 2, sub))
        new = dict(states)
        for g, v, legs in states.values():
            for dg, dv, sub in options:
                g2 = g + dg
                if g2 > limit:
                    continue
                key = int(g2 / width)
                old = new.get(key)
                if old is None or g2 + v + dv > old[0] + old[1]:
                    new[key] = (g2, v + dv, legs + sub)
        states = new
    best = None
    for g, v, legs in states.values():
        if g >= goal:
            ev = math.exp(v) * net_profit_fee(math.exp(g)) - 1
            if best is None or ev > best[0]:
                best = (ev, legs)
    return None if best is None else list(best[1])


def poisson_power(lam0, ratio, alpha=0.05):
    """Exact two-sided (equal tails) Poisson test of mean lam0 against ratio*lam0."""
    def pmf(k, lam):
        return math.exp(k * math.log(lam) - lam - math.lgamma(k + 1))
    top = int(lam0 * 4 + 50)
    cdf, lo, hi = 0.0, -1, None
    for k in range(top):
        before = cdf
        cdf += pmf(k, lam0)
        if cdf <= alpha / 2:
            lo = k
        if hi is None and 1 - before <= alpha / 2:
            hi = k
    lam1 = ratio * lam0
    return sum(pmf(k, lam1) for k in range(top) if k <= lo or (hi is not None and k >= hi))


def parse_report_table(text):
    rows = {}
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 6 and cells[0] in SPORTS and "games" not in cells[1] and "," in cells[1]:
            rows[cells[0]] = cells[2:]
    return rows


def format_cell(m):
    if m is None:
        return "infeasible"
    ev = lambda x: ("%.2f" % x).replace("-0.", "\u2212.")
    return "%d/%d, %s \u2192 %s" % (m["n_legs"], m["same_game_pairs"], ev(m["ev_ind"]), ev(m["ev_pen"]))


def reproduce(saved):
    """Every saved number against this file's own arithmetic."""
    checked, bad = 0, []

    def cmp(name, mine, theirs, tol):
        nonlocal checked
        checked += 1
        if abs(mine - theirs) > tol:
            bad.append({"field": name, "mine": mine, "lane33": theirs})

    keys = {"gross_multiplier": ("gross", 6e-5), "net_return": ("net", 6e-5),
            "joint_p_independent": ("p_ind", 6e-9), "joint_p_penalised": ("p_pen", 6e-9),
            "ev_per_dollar_independent": ("ev_ind", 6e-5), "ev_per_dollar_penalised": ("ev_pen", 6e-5),
            "n_legs": ("n_legs", 0), "same_game_pairs": ("same_game_pairs", 0)}
    for sport in SPORTS:
        block = saved["sports"][sport]
        pool, c = build_pool(sport, block["profile"]), block["profile"]["penalty"]
        for ladder in LADDERS:
            row = block["kalshi"]["%dx" % ladder]
            legs = greedy(pool, ladder)
            cmp("%s %d feasible" % (sport, ladder), legs is not None, row["feasible"], 0)
            if legs is None or not row["feasible"]:
                continue
            swapped = greedy(pool, ladder, capped={legs[0][2]})
            for label, mine, theirs in (("", metrics(legs, c), row),
                                        (" capped", metrics(swapped, c), row["cap_substitution"])):
                for key, (short, tol) in keys.items():
                    cmp("%s %d%s %s" % (sport, ladder, label, key), mine[short], theirs[key], tol)
        dab = metrics(greedy(pool, n_legs=16), c)
        for key in ("n_legs", "same_game_pairs", "joint_p_independent", "joint_p_penalised"):
            cmp("%s dabble %s" % (sport, key), dab[keys[key][0]], block["dabble_16"][key], keys[key][1])
    p = 0.77 ** 20
    w = saved["worked_20_legs_p077"]
    cmp("worked joint", p, w["joint_p"], 6e-9)
    cmp("worked gross fair", 1 / p, w["gross_at_fair_quotes"], 6e-5)
    cmp("worked ev fair", p * net_profit_fee(1 / p) - 1, w["ev_at_fair_quotes"], 6e-7)
    cmp("worked gross marked", 0.78 ** -20, w["gross_at_1c_markup"], 6e-5)
    cmp("worked ev marked", p * net_profit_fee(0.78 ** -20) - 1, w["ev_at_1c_markup"], 6e-5)
    for t in LADDERS:
        cmp("gross needed %d" % t, solve_gross(t, net_profit_fee),
            saved["gross_needed_for_net_target"]["%dx" % t], 6e-5)
    for f, value in saved["fee_sensitivity_net_at_gross_1000"].items():
        cmp("fee sensitivity " + f, net_profit_fee(1000, float(f)), value, 6e-5)
    for r, value in saved["expected_hits_to_detect_joint_ratio"].items():
        z = 1.959964 + 0.841621
        cmp("hits " + r, (z / (2 * (1 - float(r) ** 0.5))) ** 2, value, 6e-3)
    return {"values_checked": checked, "mismatches": bad}


def analyse(saved, sports=SPORTS, width=BIN):
    cells, table = {}, {}
    for sport in sports:
        profile = saved["sports"][sport]["profile"]
        pool, c = build_pool(sport, profile), profile["penalty"]
        top_gross, top_legs = max_gross(pool)
        table[sport] = []
        for ladder in LADDERS:
            legs = greedy(pool, ladder)
            table[sport].append(format_cell(None if legs is None else metrics(legs, c)))
            cell = {"lane33_feasible": legs is not None, "exact_max_gross": round(top_gross, 2),
                    "truly_feasible_gross": top_gross >= ladder,
                    "truly_feasible_net": net_profit_fee(top_gross) >= ladder}
            if legs is not None:
                m = metrics(legs, c)
                cell["lane33_route"] = {k: round(v, 6) for k, v in m.items()}
            for tag, obj_c in (("best_independent", 0.0), ("best_penalised", c)):
                found = best_route(pool, ladder, obj_c, width=width)
                if found is None and top_gross >= ladder:
                    found = top_legs
                if found is not None:
                    cell[tag] = {k: round(v, 6) for k, v in metrics(found, c).items()}
            cells["%s_%dx" % (sport, ladder)] = cell
    return cells, table


def cap_stress(saved):
    """Cap the top k players: with highest-p-first, capping more can CREATE feasibility."""
    out = {}
    for sport, ladder in (("NBA", 500), ("NBA", 1000), ("NHL", 1000)):
        pool = build_pool(sport, saved["sports"][sport]["profile"])
        first = next((k for k in range(len(pool))
                      if greedy(pool, ladder, capped=set(range(k))) is not None), None)
        out["%s_%dx" % (sport, ladder)] = {"min_top_players_capped_to_become_feasible": first}
    return out


def penalty_sign(saved):
    pool = build_pool("NFL", saved["sports"]["NFL"]["profile"])
    legs = greedy(pool, 1000)
    return {str(c): round(metrics(legs, c)["ev_pen"], 4) for c in (-0.05, -0.02, 0.0, 0.02, 0.05)}


def probe_guards():
    """Behavioural probes of the audited guards (the only use of the lane33 module)."""
    sys.path.insert(0, str(TARGET))
    import gb145_multiplier_audit as target
    pool = target.make_pool("NFL")
    top = target.route(pool, ladder=100)["legs"][0]["player"]
    ledger = {top: target.CAP_USD}
    nan_route = target.route(pool, ladder=100, ledger=ledger, stake=float("nan"))

    def accepted(leg):
        try:
            target.check_leg(leg)
            return True
        except target.AuditError:
            return False

    bare = dict(pool[0], market="SYN-no-marker")
    return {"nan_stake_puts_capped_player_on_slip":
                nan_route is not None and any(x["player"] == top for x in nan_route["legs"]),
            "lowercase_yes_without_PROT_accepted": accepted(dict(bare, side="yes")),
            "missing_side_without_PROT_accepted": accepted({k: v for k, v in bare.items() if k != "side"}),
            "uppercase_yes_without_PROT_accepted": accepted(bare)}


def substitution_claim(saved):
    """Leg-count change when lane33's top player is capped, and the Dabble table as printed."""
    deltas = sorted({row["cap_substitution"]["n_legs"] - row["n_legs"]
                     for s in SPORTS for row in saved["sports"][s]["kalshi"].values() if row["feasible"]})
    lines = (TARGET / "REPORT.md").read_text().splitlines()
    at = next(i for i, x in enumerate(lines) if x.startswith("| NBA | NFL |"))
    printed = [c.strip() for c in lines[at + 2].strip("|").split("|")]
    mine = []
    for s in SPORTS:
        prof = saved["sports"][s]["profile"]
        m = metrics(greedy(build_pool(s, prof), n_legs=16), prof["penalty"])
        mine.append(("%.4f \u2192 %.4f" % (m["p_ind"], m["p_pen"])).replace("0.", "."))
    return {"cap_leg_count_deltas": deltas, "dabble_table_matches": printed == mine}


def build_results(width=BIN):
    saved = json.loads((TARGET / "results_summary.json").read_text())
    cells, table = analyse(saved, width=width)
    report = (TARGET / "REPORT.md").read_text()
    theirs = parse_report_table(report)
    routed = [v["lane33_route"] for v in cells.values() if v["lane33_feasible"]]
    deltas = []
    for name, v in cells.items():
        if v["lane33_feasible"]:
            r = v["lane33_route"]
            deltas.append((v["best_penalised"]["ev_pen"] - r["ev_pen"],
                           v["best_independent"]["ev_ind"] - r["ev_ind"], name))
    dabble_n = {}
    for f in (0.5, 0.8):
        lam = ((1.959964 + 0.841621) / (2 * (1 - f ** 0.5))) ** 2
        dabble_n[str(f)] = {"expected_wins": round(lam, 2),
                            "exact_poisson_power": round(poisson_power(lam, f), 4)}
    return {
        "label": "SYNTHETIC - audit of synthetic inputs; no real out-of-sample edge",
        "target_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in sorted(TARGET.iterdir()) if p.is_file()},
        "search_bin_width": width,
        "reproduction": reproduce(saved),
        "report_table_mismatches": [s for s in SPORTS if theirs.get(s) != table[s]],
        "report_table_rows_parsed": len(theirs),
        "cells": cells,
        "summary": {
            "feasible_cells_lane33": len(routed),
            "false_infeasible": sorted(k for k, v in cells.items()
                                       if not v["lane33_feasible"] and v["truly_feasible_gross"]),
            "truly_infeasible": sorted(k for k, v in cells.items() if not v["truly_feasible_gross"]),
            "cells_missing_net_ladder": sum(r["net"] < int(k.split("_")[1][:-1])
                for k, v in cells.items() if v["lane33_feasible"] for r in [v["lane33_route"]]),
            "cells_below_fill_floor_independent": sum(r["fill_fair_ind"] < FILL_FLOOR for r in routed),
            "cells_below_fill_floor_penalised": sum(r["fill_fair_pen"] < FILL_FLOOR for r in routed),
            "cells_over_16_legs": sum(r["n_legs"] > 16 for r in routed),
            "search_gain_ev_penalised_min_max": [round(min(d[0] for d in deltas), 4),
                                                 round(max(d[0] for d in deltas), 4)],
            "search_gain_ev_independent_min_max": [round(min(d[1] for d in deltas), 4),
                                                   round(max(d[1] for d in deltas), 4)],
        },
        "gross_needed": {"%dx" % t: {"profit_fee": round(solve_gross(t, net_profit_fee), 4),
                                     "price_fee_assumed": round(solve_gross(t, net_price_fee), 4)}
                         for t in LADDERS},
        "nfl_1000x_penalised_ev_by_c": penalty_sign(saved),
        "haircut_0405_ev_at_20x077": round(0.77 ** 20 * net_profit_fee(0.405 / 0.77 ** 20) - 1, 4),
        "cap_stress": cap_stress(saved),
        "substitution_and_dabble": substitution_claim(saved),
        "power": dabble_n,
        "guard_probes": probe_guards(),
        "report_mentions": {"stake_or_player_cap_amount": bool(re.search(r"\$\s?(5|25)\b", report)),
                            "fill_fair_0405": "0.405" in report or " .405" in report},
    }


if __name__ == "__main__":
    text = json.dumps(build_results(), indent=2, sort_keys=True) + "\n"
    (HERE / "audit_results.json").write_bytes(text.encode())
    print("wrote audit_results.json")
