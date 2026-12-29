"""CLA-755 prototype: cross-sport rung, switch and exposure rules (v755).

UNEXECUTED (python3 is not runnable in the Claude Architect parallel runner).
Research/shadow only. No network calls, no orders, no RFQs, no database access.
Reads a pool of already-quoted legs (dicts) and emits shadow rows with schema
`cla755.xsport_rungs.v1`. p_leg is always the tight mid (CLA-687/723).
"""
from __future__ import annotations

import math
import unittest
from collections import defaultdict

SCHEMA = "cla755.xsport_rungs.v1"
CORE = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
# Kalshi strike step per sport for game-total ladders (from observed tickers).
TOTAL_STEP = {"nba": 2, "ncaab": 4, "nfl": 3, "ncaaf": 3, "mlb": 1, "nhl": 1}
# Measured mean cost of one rung step at a >=90c safest rung (pp), CLA-723 + C1-C5b.
RUNG_COST_PP = {
    ("nba", "prop_no"): 15.0, ("nhl", "prop_no"): 15.0, ("nba", "prop_yes"): 17.4,
    ("nfl", "rec_no"): 9.5, ("nfl", "recy_no"): 9.4, ("nfl", "ry_no"): 7.1,
    ("nfl", "rec_yes"): 8.6, ("nfl", "recy_yes"): 18.4, ("nfl", "ry_yes"): 21.1,
    ("mlb", "k_no"): 4.7, ("mlb", "k_yes"): 8.8,
    ("ncaab", "spread"): 6.0, ("ncaab", "total"): 3.1,
}
# Mean spread tax per leg (log) at 85c+ tight books, C6.
WIDTH_TAX = {"nba_props": 0.0096, "nhl_props": 0.0097, "ncaab_moneyline": 0.0060,
             "ncaab_spread": 0.0109, "ncaab_total": 0.0151}
# Sports with a *PROT YES player-prop series (CLA-542); others: YES props barred.
PROT_SPORTS = {"nba", "nfl"}


def hc(p: float) -> int:
    return int(round(200 * p))


def kappa(ask: float, mid: float) -> float:
    return math.log(ask) / math.log(mid)


def stem_key(leg: dict) -> tuple:
    """Exposure unit: all rungs of one (date, sport, player-or-game, stat, side)."""
    owner = leg.get("player") or leg["game"]
    return (leg["date"], leg["sport"], owner, leg["stat"], leg["side"])


def safest_first(legs: list[dict]) -> dict:
    """Return {stem: safest admitted leg}; safest = highest mid within the stem."""
    best = {}
    for leg in legs:
        k = stem_key(leg)
        if k not in best or leg["mid"] > best[k]["mid"]:
            best[k] = leg
    return best


def admit(leg: dict, floor: float) -> list[str]:
    v = []
    if leg["sport"] not in CORE:
        v.append("V_SCOPE")
    if leg["sport"] == "ncaab":
        v.append("V_NCAAB")
    bid, ask = leg.get("bid", 0), leg.get("ask", 0)
    if not (0 < bid < ask < 1):
        v.append("V_NO_QUOTE")
        return v
    if hc(ask) - hc(bid) > 10:
        v.append("V_WIDE")
    if hc(leg["mid"]) < hc(floor):
        v.append("V_BELOW_FLOOR")
    if hc(ask) >= 196:
        v.append("V_98C_FILLER")
    if leg["cls"] == "prop_yes":
        if leg["sport"] not in PROT_SPORTS or not leg["series"].endswith("PROT"):
            v.append("V_YES_PROP_NOT_PROT")
        elif hc(ask) < 192:
            v.append("V_PROT_UNDER_96")
    if leg["cls"] == "booster" and hc(leg["mid"]) > 194:
        v.append("V_BOOSTER_OVER_97")
    return v


def build_wave(pool: list[dict], n_tickets: int, mult: float, floor: float,
               stem_wave_cap: float = 0.5, game_cap: int = 3,
               cross_sport_pool: list[dict] | None = None) -> dict:
    """Greedy kappa builder for a wave of tickets with v755 exposure units.

    - one rung per stem across the WHOLE wave (R755-2): a stem that is capped is
      never replaced by a tighter rung of the same stem; the builder switches.
    - a stem may appear on at most stem_wave_cap of the wave's tickets.
    - if the sport pool runs dry (NFL single-game dates), fall back to the
      cross-sport pool (CLA-748 D3x), else mark the ticket INFEASIBLE.
    """
    rows = []
    for leg in pool + (cross_sport_pool or []):
        leg = dict(leg)
        leg["vetoes"] = admit(leg, floor)
        rows.append(leg)
    admitted = [l for l in rows if not l["vetoes"]]
    chosen_rung = safest_first(admitted)          # V_TIGHTER_RUNG, wave-wide
    for l in rows:
        if not l["vetoes"] and chosen_rung[stem_key(l)] is not l:
            l["vetoes"].append("V_TIGHTER_RUNG")
    cands = sorted(chosen_rung.values(),
                   key=lambda l: (-kappa(l["ask"], l["mid"]), l["ask"] - l["bid"], -l["mid"]))
    uses = defaultdict(int)
    tickets = []
    for t in range(n_tickets):
        legs, games, m = [], defaultdict(int), 1.0
        for l in cands:
            k = stem_key(l)
            if uses[k] + 1 > max(1, int(stem_wave_cap * n_tickets)):
                continue                           # capped: switch, never tighter
            if games[l["game"]] >= game_cap or (l["cls"] == "booster" and games[l["game"]]):
                continue
            legs.append(l)
            games[l["game"]] += 1
            m /= l["ask"]
            if m >= mult:
                break
        feasible = m >= mult
        if feasible:
            for l in legs:
                uses[stem_key(l)] += 1
        p = math.prod(l["mid"] for l in legs) if legs else 0.0
        tickets.append({"schema": SCHEMA, "ticket": t, "feasible": feasible,
                        "n_legs": len(legs), "mult_ask": m, "pwin_mid": p,
                        "r_mid": p * m, "sports": sorted({l["sport"] for l in legs}),
                        "cross_sport": len({l["sport"] for l in legs}) > 1,
                        "legs": [f'{l["ticker"]}:{l["side"]}' for l in legs] if feasible else []})
    return {"legs": rows, "tickets": tickets}


class T(unittest.TestCase):
    def _leg(self, **kw):
        base = dict(date="2026-12-26", sport="nba", player="A", game="G1", stat="pts",
                    side="no", cls="prop_no", series="KXNBAPTS", ticker="X", bid=0.89,
                    ask=0.90, mid=0.895)
        base.update(kw)
        return base

    def test_tighter_rung_vetoed(self):
        a = self._leg(ticker="A20")
        b = self._leg(ticker="A15", bid=0.78, ask=0.79, mid=0.785)
        out = build_wave([a, b], 1, 1.05, 0.75)
        codes = {l["ticker"]: l["vetoes"] for l in out["legs"]}
        self.assertIn("V_TIGHTER_RUNG", codes["A15"])

    def test_mlb_yes_prop_barred(self):
        leg = self._leg(sport="mlb", cls="prop_yes", series="KXMLBKS", ask=0.97, bid=0.96, mid=0.965)
        self.assertIn("V_YES_PROP_NOT_PROT", admit(leg, 0.85))

    def test_prot_under_96(self):
        leg = self._leg(sport="nfl", cls="prop_yes", series="KXNFLRECPROT", ask=0.95, bid=0.94, mid=0.945)
        self.assertIn("V_PROT_UNDER_96", admit(leg, 0.85))

    def test_stem_wave_cap_switches(self):
        a = self._leg(player="A", ticker="A", game="G1")
        b = self._leg(player="B", ticker="B", game="G2")
        out = build_wave([a, b], 2, 1.1, 0.85, stem_wave_cap=0.5)
        firsts = [t["legs"][0] for t in out["tickets"] if t["legs"]]
        self.assertEqual(len(set(firsts)), len(firsts))


if __name__ == "__main__":
    unittest.main()
