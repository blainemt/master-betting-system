"""CLA-718 leg-selection rule layer (shadow only). Standard library only.

NOT EXECUTED: python3 needed approval in the parallel runner. The executed
reference is the jq rule stage in README.md ("Rule stage"); its output is
shadow_cla718_dec03_26.jsonl. Before trusting this port, run a parity test
against that file. Research only: this module never places, sizes or
blocks a live order. Every output row has action "log_only" and
shadow_stake_usd 0.0.
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from itertools import combinations

SCHEMA = "cla718.leg_rules.v1"
FLOOR_DEFAULT = 0.90          # Blaine's requested floor, applied to the PLACEMENT mid
PROT_YES_MIN_ASK = 0.96       # standing rule (CLA-184/274/296)
TIGHT_MAX_WIDTH = 0.0501
MIN_BID = 0.30
STEAM_HC = 4                  # 2c in half-cent units
S718_HC = 5                   # 2.5c in half-cent units
MAX_LEGS_PER_GAME = 3         # CLA-356..391 rule set
SHADOW_FLAGS = ("S689_1_UPSTEAM90", "S718_1_UPSTEAM90_GE25")


def half_cents(x: float) -> int:
    """Integer half-cents. This is the fix for the CLA-689 float defect:
    (0.92 - 0.90) >= 0.02 is False in IEEE doubles."""
    return int(round(x * 200.0))


def tight(ask, bid) -> bool:
    return ask is not None and bid is not None and (ask - bid) <= TIGHT_MAX_WIDTH and bid >= MIN_BID


@dataclass
class Leg:
    leg: str                      # "TICKER:side"
    date: str
    game: str
    ask_screen: float | None
    bid_screen: float | None
    ask_place: float | None
    bid_place: float | None
    y: int | None = None

    @property
    def ticker(self) -> str:
        return self.leg.split(":")[0]

    @property
    def side(self) -> str:
        return self.leg.split(":")[1]

    @property
    def series(self) -> str:
        return self.ticker.split("-")[0]

    @property
    def entity(self) -> str:
        parts = self.ticker.split("-")
        return parts[2] if len(parts) > 2 else self.ticker

    @property
    def is_prot(self) -> bool:
        # Series-suffix test only. A substring test matches player names
        # such as "Protas" (CLA-709/712 trap).
        return self.series.endswith("PROT")


def evaluate_leg(leg: Leg, floor: float = FLOOR_DEFAULT) -> dict:
    ok0 = tight(leg.ask_screen, leg.bid_screen)
    ok1 = tight(leg.ask_place, leg.bid_place)
    m0 = (leg.ask_screen + leg.bid_screen) / 2 if leg.ask_screen is not None and leg.bid_screen is not None else None
    m1 = (leg.ask_place + leg.bid_place) / 2 if leg.ask_place is not None and leg.bid_place is not None else None
    flags: list[str] = []
    if not ok1:
        flags.append("R_BOOK_NOT_TIGHT")
    if m1 is None or m1 < floor:
        flags.append("R1_FLOOR_FAIL_AT_PLACE")
    if leg.is_prot and leg.side == "yes" and (leg.ask_place is None or leg.ask_place < PROT_YES_MIN_ASK):
        flags.append("R5_PROT_UNDER_96")
    dh = None
    if m0 is not None and m1 is not None:
        dh = half_cents(m1) - half_cents(m0)
        if ok0 and ok1 and m0 >= 0.90 and dh >= STEAM_HC:
            flags.append("S689_1_UPSTEAM90")
        if ok0 and ok1 and m0 >= 0.90 and dh >= S718_HC:
            flags.append("S718_1_UPSTEAM90_GE25")
        if ok0 and ok1 and dh <= -STEAM_HC and m1 < 0.90:
            flags.append("F_BELOW_90_AFTER_DRIFT")
    hard = [f for f in flags if f not in SHADOW_FLAGS]
    steam = None if dh is None else ("with" if dh >= STEAM_HC else "against" if dh <= -STEAM_HC else "flat")
    p_shadow = m1
    if "S689_1_UPSTEAM90" in flags:
        p_shadow = min(m0, m1)
    return {
        "schema": SCHEMA, "leg": leg.leg, "series": leg.series, "date": leg.date,
        "game": leg.game, "entity": leg.entity, "side": leg.side,
        "is_prot_yes": leg.is_prot and leg.side == "yes",
        "mid_screen": m0, "mid_place": m1, "drift_halfcents": dh, "steam": steam,
        "floor": floor, "eligible": not hard, "flags": flags,
        "p_leg": m1, "p_shadow": p_shadow,
        "action": "log_only", "shadow_stake_usd": 0.0, "y": leg.y,
    }


@dataclass
class TicketLint:
    n_legs: int
    max_per_game: int
    same_side_entity_pairs: int
    opp_side_entity_pairs: int
    n_s689: int
    n_s718: int
    mid_product: float
    shadow_product: float
    violations: list[str] = field(default_factory=list)


def lint_ticket(rows: list[dict]) -> TicketLint:
    """rows: outputs of evaluate_leg for one ticket."""
    per_game: dict[str, int] = {}
    for r in rows:
        per_game[r["game"]] = per_game.get(r["game"], 0) + 1
    same = opp = 0
    for a, b in combinations(rows, 2):
        if a["entity"] == b["entity"]:
            if a["side"] == b["side"]:
                same += 1
            else:
                opp += 1
    mp = sp = 1.0
    for r in rows:
        mp *= r["p_leg"] or 0.0
        sp *= r["p_shadow"] or 0.0
    v: list[str] = []
    if any(not r["eligible"] for r in rows):
        v.append("T_INELIGIBLE_LEG")
    if max(per_game.values() or [0]) > MAX_LEGS_PER_GAME:
        v.append("T_GAME_CAP")
    if same:
        v.append("T_ENTITY_CAP")            # one leg per entity (existing rule)
    if opp:
        v.append("T_OPP_SIDE_SAME_ENTITY")  # CLA-718: negative coupling
    return TicketLint(
        n_legs=len(rows), max_per_game=max(per_game.values() or [0]),
        same_side_entity_pairs=same, opp_side_entity_pairs=opp,
        n_s689=sum("S689_1_UPSTEAM90" in r["flags"] for r in rows),
        n_s718=sum("S718_1_UPSTEAM90_GE25" in r["flags"] for r in rows),
        mid_product=mp, shadow_product=sp, violations=v,
    )


def main(path: str) -> None:
    with open(path) as fh:
        for line in fh:
            x = json.loads(line)
            leg = Leg(x["l"], x["d"], x["g"], x.get("a0"), x.get("b0"), x.get("a1"), x.get("b1"), x.get("y"))
            print(json.dumps(evaluate_leg(leg)))


if __name__ == "__main__":
    main(sys.argv[1])
