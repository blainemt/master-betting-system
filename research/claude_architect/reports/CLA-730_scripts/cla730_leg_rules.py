"""CLA-730 leg-selection rules: shadow prototype (research only; NOT EXECUTED in this runner).

Port of the inline jq rule stage in README.md (R730) plus the ticket checks and the
Dabble-16 picker. The jq stage is the executed reference; any disagreement is a bug here.
Never wire this into fast_parlay_placer.py / prewarm_pool.py without Blaine's yes.

All prices are integer cents. Mids are kept in half-cents (ask_c + bid_c) before any
threshold to avoid the float (a+b)/2 defect (CLA-718, CLA-730 sec 4.2).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Iterable, Optional

SCHEMA = "cla730.leg_rules.v1"
LIVE_SPORTS = {"nba", "nfl", "nhl", "ncaaf", "mlb"}      # NCAAB research-only for live tickets
CORE_SPORTS = LIVE_SPORTS | {"ncaab"}
PROT_MIN_C = 96            # *PROT YES floor (CLA-276/702/715/730)
TIGHT_WIDTH_C = 5          # ask - bid <= 5c
TIGHT_BID_C = 30           # bid >= 30c
MAX_QUOTE_AGE_MIN = 120    # rebuild/re-quote beyond this (CLA-675)
IN_PLAY_LEAD_S = 60        # in play if now >= tip - 60 s
POSTED_TARGETS = {100: 220.0, 250: 650.0, 500: 1600.0, 1000: 2200.0}  # placer :60 and :487 (1000 = 2.2x fallback)


@dataclass
class Leg:
    leg: str                 # "TICKER:side"
    sport: str
    side: str                # "yes" | "no"
    is_player_prop: bool
    is_prot: bool            # series name contains PROT and market designated protected (see Protas trap, CLA-709/712)
    ask_c: int               # ask that would be paid
    quote_ask_c: Optional[int] = None
    quote_bid_c: Optional[int] = None
    quote_age_min: Optional[float] = None
    tip_ts: Optional[int] = None        # true UTC epoch from ESPN scoreboard (verified) or None
    now_ts: Optional[int] = None
    actions: list = field(default_factory=list)

    @property
    def entity(self) -> str:
        p = self.leg.split(":")[0].split("-")
        return p[1] + "-" + p[2] if len(p) == 4 else p[0] + "-" + p[1]

    @property
    def game(self) -> str:
        return self.leg.split(":")[0].split("-")[1]


def tight(leg: Leg) -> bool:
    a, b = leg.quote_ask_c, leg.quote_bid_c
    return a is not None and b is not None and (a - b) <= TIGHT_WIDTH_C and b >= TIGHT_BID_C


def mid_halfc(leg: Leg) -> Optional[int]:
    """Fresh tight mid in half-cents (mid*200), or None."""
    return (leg.quote_ask_c + leg.quote_bid_c) if tight(leg) else None


def p_floor(leg: Leg) -> Optional[float]:
    m = mid_halfc(leg)
    if m is None:
        return None
    return min(leg.ask_c * 2, m) / 200.0


def evaluate_leg(leg: Leg, floor_c: int) -> dict:
    acts = []
    if leg.sport not in CORE_SPORTS:
        acts.append("BLOCK_OUT_OF_SCOPE_SPORT")
    if leg.sport == "ncaab":
        acts.append("BLOCK_RESEARCH_ONLY_SPORT")
    if leg.is_player_prop and leg.side == "yes" and not leg.is_prot:
        acts.append("BLOCK_YES_PROP_WITHOUT_PROT")
    if leg.is_player_prop and leg.side == "no":
        acts.append("BLOCK_PLAYER_NO_CEILING")
    if leg.is_prot and leg.side == "yes" and leg.ask_c < PROT_MIN_C:
        acts.append("BLOCK_PROT_UNDER_96C")
    in_play = None
    if leg.tip_ts is not None and leg.now_ts is not None:
        in_play = leg.now_ts >= leg.tip_ts - IN_PLAY_LEAD_S
        if in_play:
            acts.append("BLOCK_IN_PLAY")
    else:
        acts.append("HOLD_START_UNVERIFIED")       # production: fail closed (CLA-704); replay: flag only
    if leg.quote_ask_c is None:
        acts.append("REQUOTE_NO_QUOTE")
    elif not tight(leg):
        acts.append("DROP_BOOK")
    elif leg.quote_age_min is not None and leg.quote_age_min > MAX_QUOTE_AGE_MIN:
        acts.append("REQUOTE_STALE")
    m = mid_halfc(leg)
    if m is not None:
        if min(leg.ask_c * 2, m) < floor_c * 2:
            acts.append("DROP_FLOOR_MID" if m < leg.ask_c * 2 else "DROP_FLOOR_ASK")
    elif leg.ask_c < floor_c:
        acts.append("DROP_FLOOR_ASK")
    blocking = [a for a in acts if a.startswith(("BLOCK", "DROP"))]
    held = [a for a in acts if a.startswith(("REQUOTE", "HOLD"))]
    decision = "BLOCK" if blocking else ("REQUOTE" if held else "PASS")
    pf = p_floor(leg)
    return {
        "schema": SCHEMA, "shadow_only": True, "leg": leg.leg, "sport": leg.sport,
        "entity": leg.entity, "ask_c": leg.ask_c, "quote_ask_c": leg.quote_ask_c,
        "quote_bid_c": leg.quote_bid_c, "quote_age_min": leg.quote_age_min,
        "tight": tight(leg), "mid_fresh": (m / 200.0 if m is not None else None),
        "p_floor": pf, "floor_c": floor_c,
        "floor_basis": ("mid" if (m is not None and m < leg.ask_c * 2) else "ask"),
        "in_play": in_play, "actions": acts, "decision": decision,
        "primary": next((a for a in acts if not a.startswith("FLAG")), "PASS"),
        "rho_est": rho(leg.ask_c / 100.0, pf) if pf else None,
    }


def rho(ask: float, p: float) -> Optional[float]:
    """Share of the leg's log-multiplier lost to price: ln(ask/p)/ln(1/ask)."""
    if not (0 < p <= 1 and 0 < ask < 1):
        return None
    return math.log(ask / p) / math.log(1.0 / ask)


def legs_needed(posted_target: float, mean_ask: float) -> int:
    return math.ceil(math.log(posted_target) / -math.log(mean_ask))


def build_rung(passing: list, rung: int, max_per_entity: int = 1, max_per_game: int = 3) -> dict:
    """Rank PASS legs by p_floor (not ask), apply entity/game caps, fill to the posted target.
    If supply runs out first, return NOT_BUILDABLE instead of padding with blocked legs."""
    target = POSTED_TARGETS[rung]
    ent, gm, chosen, posted = {}, {}, [], 1.0
    for r in sorted(passing, key=lambda r: (-r["p_floor"], r["leg"])):
        e, g = r["entity"], r["leg"].split(":")[0].split("-")[1]
        if ent.get(e, 0) >= max_per_entity or gm.get(g, 0) >= max_per_game:
            continue                      # capped: switch to another player, never a tighter rung
        chosen.append(r)
        ent[e] = ent.get(e, 0) + 1
        gm[g] = gm.get(g, 0) + 1
        posted /= r["ask_c"] / 100.0
        if posted >= target:
            break
    p_ticket = math.prod(r["p_floor"] for r in chosen) if chosen else 0.0
    return {
        "rung": rung, "posted_target": target, "posted": posted, "k_legs": len(chosen),
        "status": "BUILDABLE" if posted >= target else "NOT_BUILDABLE",
        "p_ticket_floor": p_ticket,
        "ev_per_dollar_est": (rung * p_ticket) if posted >= target else None,
        "legs": [r["leg"] for r in chosen],
    }


def ticket_decision(rows: list) -> str:
    live = sum(1 for r in rows if r.get("in_play"))
    if rows and live / len(rows) > 0.5:
        return "SKIP_TICKET_LIVE"
    if any(r["decision"] != "PASS" for r in rows):
        return "REBUILD"
    ents = [r["entity"] for r in rows]
    if len(ents) != len(set(ents)):
        return "REBUILD"                # one leg per player entity (T-OPP, CLA-718)
    return "PLACE"


def dabble16(rows: Iterable[dict], max_per_game: int = 3, lo: float = 0.80, hi: float = 0.97) -> dict:
    """Exactly 16 legs by fresh tight mid; one per entity; <= max_per_game per game.
    Returns NO_SLIP when 16 cannot be filled (never pad below lo)."""
    best = {}
    for r in rows:
        m = r.get("mid_fresh")
        if m is None or not (lo <= m <= hi) or r["sport"] not in LIVE_SPORTS:
            continue
        if r["entity"] not in best or m > best[r["entity"]]["mid_fresh"]:
            best[r["entity"]] = r
    per_game, out = {}, []
    for r in sorted(best.values(), key=lambda r: (-r["mid_fresh"], r["leg"])):
        g = r["leg"].split(":")[0].split("-")[1]
        if per_game.get(g, 0) >= max_per_game:
            continue
        per_game[g] = per_game.get(g, 0) + 1
        out.append(r)
        if len(out) == 16:
            break
    if len(out) < 16:
        return {"status": "NO_SLIP", "k": len(out)}
    return {"status": "SLIP", "k": 16, "p_all16": math.prod(r["mid_fresh"] for r in out),
            "legs": [r["leg"] for r in out]}


if __name__ == "__main__":   # minimal self-checks mirroring README worked examples
    a = Leg("KXNBA3PT-26DEC03UTAPOR-UTABSENSABAUGH28-5:no", "nba", "no", True, False, 90, 90, 89, 12, 2, 1)
    assert "BLOCK_PLAYER_NO_CEILING" in evaluate_leg(a, 90)["actions"]
    b = Leg("KXNBATOTAL-26DEC23X-255:no", "nba", "no", False, False, 91, 91, 88, 30, 10_000, 1)
    out = evaluate_leg(b, 90)
    assert out["p_floor"] == 0.895 and "DROP_FLOOR_MID" in out["actions"], out
    c = Leg("KXNBAPTSPROT-26DEC23X-PLAYER1-10:yes", "nba", "yes", True, True, 95, None, None, None, 10_000, 1)
    assert "BLOCK_PROT_UNDER_96C" in evaluate_leg(c, 90)["actions"]
    assert legs_needed(220, 0.933) == 78
    print("ok")
