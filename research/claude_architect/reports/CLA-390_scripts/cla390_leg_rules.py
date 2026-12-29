"""CLA-390 leg-selection rules prototype (Top 120 scored threads).

RESEARCH / SHADOW ONLY. NOT EXECUTED: Python was unavailable to the runner that wrote this file.
The numbers in the report come from the jq programs in README.md; the tests below pin this port
to those check values. This module never places orders, never sends RFQs, never opens SQLite.

Usage (shadow):
    python3 cla390_leg_rules.py --panel ../CLA-292_scripts/fl_all.jsonl --selftest
"""
from __future__ import annotations

import argparse
import json
import math
import unittest
from collections import defaultdict

SCHEMA = "cla390.leg_rule.v1"
FAIR = {100: 140.0, 250: 400.0, 500: 1000.0, 1000: 3000.0}
LIVE_SPORTS = {"nba", "nfl", "nhl", "ncaaf", "mlb"}  # NCAAB research only
MAX_WIDTH = 0.05
KALSHI_TOP = 0.98
PROT_MIN = 0.96
DABBLE_TOP_SHADOW = 0.96
WAVE_LEG_SHARE = 0.40
WAVE_GAME_SHARE = 0.60


# ---------------------------------------------------------------- admission

def mid(leg):
    return (leg["bid"] + leg["ask"]) / 2.0


def p_used(leg):
    return min(leg["cal_p"], mid(leg))


def hard_vetoes(leg, floor):
    """Return the list of HARD rule ids (report 5.1) that the leg fails."""
    v = []
    m = mid(leg)
    if leg["sport"] not in LIVE_SPORTS:
        v.append("S0")
    if not leg.get("pregame_verified", False):
        v.append("S1")
    if p_used(leg) < floor:
        v.append("S2")
    if leg["ask"] - leg["bid"] > MAX_WIDTH + 1e-9:
        v.append("S3")
    if leg["ask"] > KALSHI_TOP + 1e-9:
        v.append("S4")
    if leg["cal_p"] >= 0.90 and m < 0.90:
        v.append("S5")
    if leg.get("is_player_prop") and leg["side"] == "yes":
        if not leg.get("is_prot"):
            v.append("S6_not_prot")
        elif leg["ask"] < PROT_MIN - 1e-9:
            v.append("S6_prot_under_96")
    if leg.get("is_player_prop") and leg["side"] == "no":
        v.append("S7")
    if leg.get("quote_age_min", 0) > 12 * 60 and not leg.get("rechecked", False):
        v.append("S8")
    if leg.get("injury_status") not in (None, "active"):
        v.append("S9")
    return v


def kappa(leg):
    return math.log(leg["ask"]) / math.log(p_used(leg))


def classify(leg):
    if leg.get("is_player_prop") and leg["side"] == "yes":
        return "prot_floor"
    if leg.get("is_tail_booster"):
        return "booster"
    return "anchor"


# ---------------------------------------------------------------- shadow flags

def momentum_flags(rows):
    """rows: tracked legs with keys l, fam, d, sd, lm, y (fl_all.jsonl shape).

    Returns {(entity, fam, date): 'hot'|'cold'|'both'|'neutral'} using the player's most recent
    EARLIER date in the same family (report section 2). Entity = third ticker segment.
    """
    by_day = defaultdict(lambda: {"cold": False, "hot": False})
    for r in rows:
        ent = r["l"].split(":")[0].split("-")[2]
        p_yes = r["lm"] if r["sd"] == "yes" else 1 - r["lm"]
        y_yes = r["y"] if r["sd"] == "yes" else 1 - r["y"]
        k = (ent, r["fam"], r["d"])
        if p_yes >= 0.80 and y_yes == 0:
            by_day[k]["cold"] = True
        if p_yes <= 0.25 and y_yes == 1:
            by_day[k]["hot"] = True
    series = defaultdict(list)
    for (ent, fam, d), f in by_day.items():
        series[(ent, fam)].append((d, f))
    out = {}
    for (ent, fam), lst in series.items():
        lst.sort()
        for i in range(1, len(lst)):
            prev = lst[i - 1][1]
            flag = ("both" if prev["cold"] and prev["hot"] else
                    "cold" if prev["cold"] else "hot" if prev["hot"] else "neutral")
            out[(ent, fam, lst[i][0])] = flag
    return out


def shadow_flags(leg, flag_map=None):
    f = []
    if flag_map is not None and leg.get("is_player_prop") and leg["side"] == "yes":
        if flag_map.get((leg["entity_code"], leg["family"], leg["slate_date"])) == "hot":
            f.append("HOT_PRIOR_FLOOR")
    if leg.get("first_mid") is not None and round(100 * (mid(leg) - leg["first_mid"])) <= -3:
        f.append("DRIFT_FALL3")
    if leg.get("prior_games") is not None and leg["prior_games"] < 10:
        f.append("THIN_HISTORY")
    if mid(leg) > DABBLE_TOP_SHADOW:
        f.append("DABBLE_TOP_CAP_96")
    return f


# ---------------------------------------------------------------- construction

def capacity(legs, per_game=3):
    """Log capacity C: best legs by ln(1/ask), one per entity, <= per_game per game."""
    best = {}
    for leg in legs:
        e = leg["entity"]
        if e not in best or leg["ask"] < best[e]["ask"]:
            best[e] = leg
    by_game = defaultdict(list)
    for leg in best.values():
        by_game[leg["game_id"]].append(math.log(1 / leg["ask"]))
    return sum(sum(sorted(v, reverse=True)[:per_game]) for v in by_game.values())


def build_ticket(legs, rung, wave_counts=None, wave_tickets=0, per_game=3):
    """Greedy rung builder: boosters, then PROT floors, then anchors by kappa.

    legs must already pass hard_vetoes. Returns (ticket, notes). Never moves to a tighter rung of a
    capped entity (X6): a capped entity is skipped entirely.
    """
    target = math.log(FAIR[rung])
    if capacity(legs, per_game) < target + 0.5:
        return [], ["L1_not_buildable"]
    wave_counts = wave_counts or {}
    order = {"booster": 0, "prot_floor": 1, "anchor": 2}
    cand = sorted(legs, key=lambda l: (order[classify(l)], -l.get("cushion", 0) if classify(l) == "prot_floor" else -kappa(l)))
    ticket, ents, games, notes = [], set(), defaultdict(int), []
    booster_games, scoring_floor_games = set(), set()
    nhl_team = defaultdict(int)
    ln_sum = 0.0
    for leg in cand:
        if ln_sum >= target:
            break
        e, g, cls = leg["entity"], leg["game_id"], classify(leg)
        cap = max(1, int(WAVE_LEG_SHARE * max(wave_tickets, 1)))
        if wave_counts.get(leg["ticker"], 0) >= cap:
            notes.append(("X6_switch", e))
            ents.add(e)  # block every other rung of this entity too
            continue
        if e in ents or games[g] >= per_game:
            continue
        if cls == "booster" and games[g] > 0:
            continue  # X5
        if g in booster_games:
            continue  # X5
        if cls == "prot_floor" and leg.get("scoring_stat") and g in booster_games:
            continue  # X4
        if leg["sport"] == "nhl" and leg.get("team") and nhl_team[leg["team"]] >= 2:
            continue  # X3
        ticket.append(leg)
        ents.add(e)
        games[g] += 1
        ln_sum += math.log(1 / leg["ask"])
        if cls == "booster":
            booster_games.add(g)
        if cls == "prot_floor" and leg.get("scoring_stat"):
            scoring_floor_games.add(g)
        if leg["sport"] == "nhl" and leg.get("team"):
            nhl_team[leg["team"]] += 1
    if ln_sum < target:
        return [], notes + ["target_not_reached"]
    return ticket, notes


def greedy16(legs, top=0.985, per_game=2):
    """Dabble slip: top 16 by mid, one per entity, <= per_game per game, mid <= top."""
    out, ents, games = [], set(), defaultdict(int)
    for leg in sorted(legs, key=lambda l: -l["lm"]):
        if leg["lm"] > top + 1e-9 or leg["lm"] < 0.85:
            continue
        if leg["ent"] in ents or games[leg["g"]] >= per_game:
            continue
        out.append(leg)
        ents.add(leg["ent"])
        games[leg["g"]] += 1
        if len(out) == 16:
            break
    return out


def dabble_replay(rows, top):
    legs = []
    for r in rows:
        if r["sp"] in ("nba", "nhl") and 0.85 <= r["lm"] <= 0.985:
            legs.append(dict(r, ent=r["g"] + "|" + r["l"].split(":")[0].split("-")[2]))
    by_d = defaultdict(list)
    for leg in legs:
        by_d[leg["d"]].append(leg)
    slips = [s for s in (greedy16(v, top) for _, v in sorted(by_d.items())) if len(s) == 16]
    hits = sum(sum(l["y"] for l in s) for s in slips)
    exp = sum(sum(l["lm"] for l in s) for s in slips)
    perfect = sum(1 for s in slips if all(l["y"] == 1 for l in s))
    return {"slips": len(slips), "hits": hits, "exp": round(exp, 1), "perfect": perfect}


def shadow_row(leg, build_id, built_at, vetoes, flags, selected_for=(), switched_from=None, c3=None):
    return {
        "schema": SCHEMA, "build_id": build_id, "built_at": built_at,
        "slate_date": leg.get("slate_date"), "ticker": leg["ticker"], "side": leg["side"],
        "sport": leg["sport"], "family": leg.get("family"), "entity": leg.get("entity"),
        "game_id": leg.get("game_id"), "bid": leg["bid"], "ask": leg["ask"], "mid": mid(leg),
        "cal_p": leg["cal_p"], "p_used": p_used(leg), "quote_age_min": leg.get("quote_age_min"),
        "cls": classify(leg), "kappa": kappa(leg), "waste": 1 - kappa(leg),
        "hard_vetoes": list(vetoes), "shadow_flags": list(flags), "selected_for": list(selected_for),
        "switched_from": switched_from, "rung_capacity_C3": c3,
        "result": None, "close_mid": None, "stale_close": None, "clv_pp": None,
    }


# ---------------------------------------------------------------- tests

PANEL = None


class TestCheckValues(unittest.TestCase):
    """Pinned to the jq check values in README.md (P1, P6)."""

    def test_dabble_uncapped(self):
        r = dabble_replay(PANEL, 0.985)
        self.assertEqual((r["slips"], r["hits"], r["perfect"]), (13, 198, 4))
        self.assertAlmostEqual(r["exp"], 200.4, places=1)

    def test_dabble_cap96(self):
        r = dabble_replay(PANEL, 0.96)
        self.assertEqual((r["slips"], r["hits"], r["perfect"]), (13, 203, 8))

    def test_momentum_cell(self):
        fm = momentum_flags([r for r in PANEL if r["sp"] in ("nba", "nhl")])
        cell = [r for r in PANEL if r["sp"] == "nba" and r["sd"] == "yes" and 0.85 <= r["lm"] <= 0.985
                and fm.get((r["l"].split(":")[0].split("-")[2], r["fam"], r["d"])) == "hot"]
        self.assertEqual(len(cell), 238)

    def test_vetoes(self):
        leg = {"sport": "nba", "pregame_verified": True, "bid": 0.92, "ask": 0.94, "cal_p": 0.95,
               "side": "yes", "is_player_prop": True, "is_prot": True}
        self.assertIn("S6_prot_under_96", hard_vetoes(leg, 0.85))
        leg2 = dict(leg, sport="ncaab", is_player_prop=False)
        self.assertIn("S0", hard_vetoes(leg2, 0.85))


def main():
    global PANEL
    ap = argparse.ArgumentParser()
    ap.add_argument("--panel", required=True)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    with open(a.panel) as fh:
        PANEL = [json.loads(x) for x in fh if x.strip()]
    if a.selftest:
        unittest.main(argv=["x"], exit=False)
    for top in (0.985, 0.97, 0.96):
        print(top, dabble_replay(PANEL, top))


if __name__ == "__main__":
    main()
