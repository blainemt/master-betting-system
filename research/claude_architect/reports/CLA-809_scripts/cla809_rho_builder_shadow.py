"""CLA-809 shadow ticket builder: fixed-multiplier selection by rho (research only).

NOT EXECUTED: the parallel runner refuses python3. The jq programs in README.md are
the reference; every number in the report came from them. Run the doctests with
`python3 -m doctest cla809_rho_builder_shadow.py -v` before trusting this port.

This module never places orders, never sends RFQs and never opens a database.
Input: a prewarm pool JSON ({"legs": [...]}, each leg with ticker, side, side_ask,
side_bid, leg_type, sport, game_key, event_ticker, player). Output: one shadow row
per (rule, rung) in schema `cla809.rho_builder_shadow.v1`.
"""
from __future__ import annotations

import json
import math
import sys
from dataclasses import dataclass, field

SCHEMA = "cla809.rho_builder_shadow.v1"
PROT_FLOOR = 0.96          # *PROT YES anchors: ask >= 96c (CLA-276/716/781)
PROT_MAX_WIDTH_C = 4       # *PROT YES anchors: quoted <= 4c wide (CLA-701/716)
LINE_MAX_WIDTH_C = 4       # other legs: <= 4c wide at decision quote
SHADOW_PRICE_FLOOR = 0.70  # research floor; live pool floor stays where Blaine set it
GAME_CAP = 3               # legs per game
TAX_BUDGET = 0.35          # sum ln(ask/mid) per ticket (keeps >= 70% of fair)
RUNGS = (100, 250, 500, 1000)


@dataclass
class Leg:
    ticker: str
    side: str
    sport: str
    leg_type: str
    game: str
    entity: str
    ask: float
    bid: float

    @property
    def width_c(self) -> int:
        return round((self.ask - self.bid) * 100)

    @property
    def mid(self) -> float:
        return (self.ask + self.bid) / 2

    @property
    def rho(self) -> float:
        """Multiplier bought per unit of log win-probability spent.

        >>> round(Leg("t","yes","NHL","spread_no","g","e",0.80,0.79).rho, 3)
        0.973
        >>> round(Leg("t","yes","NBA","prot_yes_floor","g","e",0.98,0.97).rho, 3)
        0.798
        """
        return math.log(1 / self.ask) / math.log(1 / self.mid)

    @property
    def tax(self) -> float:
        return math.log(self.ask / self.mid)


def eligible(leg: Leg, floor: float = SHADOW_PRICE_FLOOR) -> tuple[bool, str]:
    """Vetoes. Order matters only for the reason string."""
    if leg.sport.upper() in ("NCAAB", "CBB"):
        return False, "V_NCAAB"
    if leg.sport.upper() not in ("NBA", "NFL", "NHL", "NCAAF", "MLB"):
        return False, "V_SPORT"
    if leg.bid is None or leg.bid <= 0:
        return False, "V_NO_BID"
    if leg.leg_type == "prot_yes_floor":
        if not leg.ticker.split("-")[0].endswith("PROT"):
            return False, "V_YES_PROP_NOT_PROT"
        if leg.ask < PROT_FLOOR:
            return False, "V_PROT_LT96"
        if leg.width_c > PROT_MAX_WIDTH_C:
            return False, "V_PROT_WIDE"
        return True, "ANCHOR"
    if leg.leg_type.startswith("player_no") or leg.leg_type == "no_ceiling":
        return False, "V_NO_CEILING"
    if leg.width_c > LINE_MAX_WIDTH_C:
        return False, "V_WIDE"
    if leg.ask >= 0.97 and leg.width_c >= 2:
        return False, "V_97_WIDE"  # rho < 0.75: buys almost no multiplier (T3)
    if leg.mid < floor:
        return False, "V_FLOOR"
    return True, "MULT"


@dataclass
class Ticket:
    legs: list = field(default_factory=list)
    ln_m: float = 0.0

    def add(self, leg: Leg) -> None:
        self.legs.append(leg)
        self.ln_m += math.log(1 / leg.ask)

    def summary(self) -> dict:
        n = len(self.legs)
        lpm = sum(math.log(l.mid) for l in self.legs)
        tax = sum(l.tax for l in self.legs)
        return {
            "n_legs": n,
            "posted_mult": round(math.exp(self.ln_m), 1),
            "p_win_mid": math.exp(lpm),
            "spread_tax": round(tax, 4),
            "fair_share": round(math.exp(-tax), 4),
            "n_anchor": sum(1 for l in self.legs if l.leg_type == "prot_yes_floor"),
            "legs": [f"{l.ticker}:{l.side}" for l in self.legs],
        }


def build(legs: list, rung: float, key: str, n_anchor: int = 1) -> Ticket:
    """Greedy: required anchors first (highest mid), then fill by `key` descending.

    key = "rho" for fixed-multiplier rungs (this brief), "mid" for the CLA-716 order.
    One leg per entity (player ladder or game-market), GAME_CAP legs per game.
    """
    t, used, per_game = Ticket(), set(), {}
    anchors = sorted((l for l in legs if l.leg_type == "prot_yes_floor"), key=lambda l: -l.mid)
    others = sorted((l for l in legs if l.leg_type != "prot_yes_floor"),
                    key=lambda l: -(l.rho if key == "rho" else l.mid))
    for pool, limit in ((anchors, n_anchor), (others, None)):
        taken = 0
        for leg in pool:
            if t.ln_m >= math.log(rung) or (limit is not None and taken >= limit):
                break
            if leg.entity in used or per_game.get(leg.game, 0) >= GAME_CAP:
                continue
            t.add(leg)
            used.add(leg.entity)
            per_game[leg.game] = per_game.get(leg.game, 0) + 1
            taken += 1
    return t


def from_pool(pool: dict, floor: float) -> tuple[list, dict]:
    keep, vetoes = [], {}
    for r in pool.get("legs", []):
        leg = Leg(r["ticker"], r.get("side", "yes"), r.get("sport", ""), r.get("leg_type", ""),
                  r.get("game_key", ""), f'{r.get("event_ticker","")}|{r.get("player") or ""}',
                  float(r.get("side_ask") or 0), float(r.get("side_bid") or 0))
        ok, why = eligible(leg, floor)
        vetoes[why] = vetoes.get(why, 0) + 1
        if ok:
            keep.append(leg)
    return keep, vetoes


def main(path: str, floor: float = SHADOW_PRICE_FLOOR) -> None:
    pool = json.load(open(path))
    legs, vetoes = from_pool(pool, floor)
    for key in ("mid", "rho"):
        for rung in RUNGS:
            t = build(legs, rung, key)
            s = t.summary()
            row = {"schema": SCHEMA, "pool_generated": pool.get("generated_pt"), "rule": key,
                   "rung": rung, "reached": s["posted_mult"] >= rung,
                   "within_tax_budget": s["spread_tax"] <= TAX_BUDGET,
                   "eligible_legs": len(legs), "veto_counts": vetoes, **s}
            print(json.dumps(row))


if __name__ == "__main__":
    main(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else SHADOW_PRICE_FLOOR)
