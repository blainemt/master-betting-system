"""CLA-945 shadow layer: cla945.booster_engine_wf.v1

UNEXECUTED. python3 was refused in the research runner on 2026-12-30, so this
module has never been run and none of the report's numbers come from it. The
tested logic is the set of jq programs in README.md; this is a port for review.

Research and shadow only. Pure functions over dict rows; no network, no
database, no order or RFQ code, no import of production modules.

Rules (report section 4):
  * leg probability = tight Kalshi mid (width <= 4c, ask <= 0.98)
  * a *PROT YES leg counts as a 90%+ leg only at ask >= 0.96
  * YES player props must be *PROT; NCAAB never enters a Kalshi ticket
  * the CLA-179 vetting gate and the G715 verdict are logged as tags and are
    never used for admission (they failed walk-forward replication)
  * one rung per player; a second unit on a game is a pricing warning
  * a class whose cumulative z reaches -3 is put on hold for review
"""
from __future__ import annotations

import math
from collections import defaultdict
from typing import Dict, Iterable, List, Optional

SCHEMA = "cla945.booster_engine_wf.v1"
CORE_SPORTS = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
TICKET_BLOCKED_SPORTS = {"ncaab"}          # standing rule: no NCAAB on Kalshi tickets
MAX_WIDTH_C = 4
MAX_ASK = 0.98
FLOOR_90 = 0.90
FLOOR_SAFE = 0.94
PROT_ASK_FLOOR = 0.96
DRIFT_HOLD_Z = -3.0
VET_MIN_LEGS, VET_MIN_SLATES, VET_MIN_BIAS = 60, 4, -0.015   # CLA-179, frozen


def mid_and_width(bid: Optional[float], ask: Optional[float]):
    """Return (mid, width in cents) or (None, None) when the book is one-sided."""
    if bid is None or ask is None or bid <= 0:
        return None, None
    return (bid + ask) / 2.0, int(round((ask - bid) * 100))


def is_prot_series(ticker: str) -> bool:
    """True when the series name (first ticker token) ends in PROT.

    Test the series token, not the whole ticker: a player code can contain
    the letters PROT.
    """
    return ticker.split("-")[0].endswith("PROT")


def leg_class(leg: dict) -> str:
    mk, side = leg.get("market", ""), leg.get("side", "yes")
    if mk.startswith("player_"):
        return "yes_floor" if side == "yes" else "no_ceiling"
    if mk in ("total", "spread"):
        return f"{mk}_{side}"
    return "ml"


def p_leg(leg: dict) -> Optional[float]:
    m, w = mid_and_width(leg.get("bid"), leg.get("ask"))
    if m is None or w > MAX_WIDTH_C or leg["ask"] > MAX_ASK:
        return None
    return m


def vet179(history: Iterable[dict]) -> bool:
    """CLA-179 gate on a cell's earlier legs. Tag only; never an admission rule."""
    rows = list(history)
    if len(rows) < VET_MIN_LEGS or len({r["date"] for r in rows}) < VET_MIN_SLATES:
        return False
    return sum(r["y"] - r["ask"] for r in rows) / len(rows) >= VET_MIN_BIAS


class ClassMonitor:
    """Cumulative z of (hit - p) per class, updated once per settled slate."""

    def __init__(self) -> None:
        self.resid: Dict[str, float] = defaultdict(float)
        self.var: Dict[str, float] = defaultdict(float)

    def z(self, cls: str) -> float:
        v = self.var[cls]
        return self.resid[cls] / math.sqrt(v) if v > 0 else 0.0

    def update(self, settled_units: Iterable[dict]) -> None:
        """settled_units: one row per unit with cls, p_leg and outcome y (0/1).

        Call only for dates that are outside the sealed holdout.
        """
        for u in settled_units:
            self.resid[u["cls"]] += u["y"] - u["p_leg"]
            self.var[u["cls"]] += u["p_leg"] * (1.0 - u["p_leg"])

    def on_hold(self, cls: str) -> bool:
        return self.z(cls) <= DRIFT_HOLD_Z


def unit_key(leg: dict) -> str:
    if leg.get("market", "").startswith("player_"):
        return f"{leg['game']}|{leg['player']}"
    return f"{leg['game']}|{leg['market']}"


def score_pool(legs: Iterable[dict], monitor: ClassMonitor,
               cell_history: Optional[Dict[str, List[dict]]] = None) -> List[dict]:
    """Return one shadow row per unit (the highest-p leg of each unit)."""
    best: Dict[str, dict] = {}
    for leg in legs:
        sport = leg["sport"].lower()
        if sport not in CORE_SPORTS:
            continue
        cls = leg_class(leg)
        prot_yes = is_prot_series(leg["ticker"]) and leg.get("side", "yes") == "yes"
        if cls == "yes_floor" and not prot_yes:
            continue                      # YES player props must be *PROT
        p = p_leg(leg)
        m, w = mid_and_width(leg.get("bid"), leg.get("ask"))
        if prot_yes:
            counts = leg["ask"] >= PROT_ASK_FLOOR and p is not None
        else:
            counts = p is not None and p >= FLOOR_90
        hold = None
        if sport in TICKET_BLOCKED_SPORTS:
            hold = "NCAAB_RESEARCH_ONLY"
        elif monitor.on_hold(f"{sport}/{cls}"):
            hold = "CLASS_DRIFT"
        cell = f"{sport}/{cls}"
        row = {
            "schema": SCHEMA, "slate_date": leg.get("date"), "sport": sport, "cls": cls,
            "unit": unit_key(leg), "ticker": leg["ticker"], "side": leg.get("side", "yes"),
            "ask": leg.get("ask"), "bid": leg.get("bid"), "mid": m, "width_c": w,
            "p_leg": p, "counts_90": counts,
            "tier": "safe" if (p is not None and p >= FLOOR_SAFE) else "base",
            "is_prot_yes": prot_yes, "twin_mid": leg.get("twin_mid"),
            "tail_pn": leg.get("tail_pn"),
            "vet179": vet179((cell_history or {}).get(cell, [])),
            "g715": leg.get("g715"), "class_cz": round(monitor.z(cell), 2),
            "hold": hold, "game": leg["game"], "player": leg.get("player"),
            "outcome": None, "sealed": True,
        }
        cur = best.get(row["unit"])
        if cur is None or (row["p_leg"] or 0.0) > (cur["p_leg"] or 0.0):
            best[row["unit"]] = row
    return list(best.values())


def build_ticket(units: List[dict], n_legs: int, capped_players: Optional[set] = None) -> dict:
    """Order by p descending; one rung per player; skip capped players.

    A capped player is skipped outright (switch player); the function never
    falls back to a tighter rung of the same player.
    """
    capped_players = capped_players or set()
    legs, players, games, warnings = [], set(), defaultdict(int), []
    for u in sorted((x for x in units if x["counts_90"] and x["hold"] is None),
                    key=lambda x: -x["p_leg"]):
        if u["player"] and (u["player"] in players or u["player"] in capped_players):
            continue
        if games[u["game"]] > 0:
            warnings.append(f"same-game pricing: {u['unit']}")
        legs.append(u)
        games[u["game"]] += 1
        if u["player"]:
            players.add(u["player"])
        if len(legs) == n_legs:
            break
    prod_p = math.prod(u["p_leg"] for u in legs) if legs else None
    prod_ask = math.prod(u["ask"] for u in legs) if legs else None
    return {"schema": SCHEMA, "n_legs": len(legs), "complete": len(legs) == n_legs,
            "ticket_p": prod_p, "product_of_asks": prod_ask,
            "expected_misses": sum(1.0 - u["p_leg"] for u in legs),
            "warnings": warnings, "legs": [u["ticker"] + ":" + u["side"] for u in legs]}


def lint_ticket(ticket_units: List[dict], dabble: bool = False) -> List[str]:
    """Pre-bet lint (report section 5). Returns a list of problems; empty = clean."""
    problems = []
    if dabble and len(ticket_units) != 16:
        problems.append("Dabble slip must have exactly 16 legs")
    seen_players = set()
    for u in ticket_units:
        if u["p_leg"] is None:
            problems.append(f"no tight quote: {u['ticker']}")
        if u["cls"] == "yes_floor" and not u["is_prot_yes"]:
            problems.append(f"YES player prop is not *PROT: {u['ticker']}")
        if u["is_prot_yes"] and (u["ask"] or 0) < PROT_ASK_FLOOR:
            problems.append(f"*PROT YES under 96c is not a 90%+ leg: {u['ticker']}")
        if u["sport"] in TICKET_BLOCKED_SPORTS and not dabble:
            problems.append(f"NCAAB leg on a Kalshi ticket: {u['ticker']}")
        if u["hold"] == "CLASS_DRIFT":
            problems.append(f"class on drift hold: {u['ticker']}")
        if u["player"]:
            if u["player"] in seen_players:
                problems.append(f"two rungs on one player: {u['player']}")
            seen_players.add(u["player"])
    return problems
