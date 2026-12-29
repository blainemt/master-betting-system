"""CLA-657 pick-card live/sharp gate prototype (shadow only, NOT EXECUTED in the authoring runner).

Research prototype. Pure functions; no network, no orders, no RFQs, no database access.
Spec: ../cla-657_live_and_sharp_market_integration_d_picks_site_features_bett.md sections 6-8.
The executed reference is the inline jq in README.md (python3 was refused in the runner).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

SCHEMA_LEG = "cla657.pick_card_live.v1"
SCHEMA_TICKET = "cla657.ticket_card.v1"

QUOTE_MAX_AGE_S = 90          # G0
TIGHT_WIDTH_C = 5             # tight quote
MIN_BID_C = 30                # one-sided book trap (CLA-637)
STALE_DISCOUNT_C = 3          # G2: ask <= round(100*screen_p) - 3  (2c+ below worst = fair-1)
LIVE_GUARD_S = 60             # G3: in_play if now >= tip - 60
BOOK_MAX_AGE_S = 300          # G4: Odds API fetch age
UNABSORBED_BLOCK_C = -4       # G4 (CLA-640)
NEWS_HOLD_S = 1200            # G5 (CLA-114 lag 10-20 min)
PROT_FLOOR = 0.96             # protected floor (CLA-276/283/648)
PROT_HAIRCUT = 0.06
LIVE_SPORTS = {"nba", "nfl", "nhl", "ncaaf", "mlb"}   # NCAAB research only
CORE_SPORTS = LIVE_SPORTS | {"ncaab"}


@dataclass
class Leg:
    leg: str
    sport: str
    cls: str                      # PROT_YES | STD_YES | NO_CEIL | TAIL_TOTAL_NO | SPREAD | ML
    is_player_prop: bool
    on_prot_ticker: bool
    ask_c: Optional[int]
    bid_c: Optional[int]
    quote_ts: float
    tip_ts: float
    screen_p: Optional[float]
    book_fetch_age_s: Optional[float] = None
    book_move_c: Optional[float] = None
    status_now: Optional[str] = None
    news_age_s: Optional[float] = None
    safer_rung_capped: bool = False
    flags: list = field(default_factory=list)


def tight(ask_c: Optional[int], bid_c: Optional[int]) -> bool:
    if ask_c is None or bid_c is None:
        return False
    return (ask_c - bid_c) <= TIGHT_WIDTH_C and bid_c >= MIN_BID_C


def card_p(leg: Leg) -> Optional[float]:
    """Fresh tight mid; protected haircut applies to the *PROT quote only."""
    if not tight(leg.ask_c, leg.bid_c):
        return None
    mid = (leg.ask_c + leg.bid_c) / 200.0
    if leg.cls == "PROT_YES" and mid < PROT_FLOOR:
        mid = mid - PROT_HAIRCUT
    return round(mid, 4)


def evaluate_leg(leg: Leg, now: float, floor: float) -> dict:
    gates = {k: "PASS" for k in ("G0", "G1", "G3", "G4", "G5", "G6", "G7", "G8")}
    gates["G2"] = "NONE"
    flags = list(leg.flags)

    def out(action: str, p: Optional[float]) -> dict:
        drift = None
        if p is not None and leg.screen_p is not None:
            drift = round(100.0 * (p - leg.screen_p), 1)
        return {"schema": SCHEMA_LEG, "shadow_only": True, "leg": leg.leg, "sport": leg.sport,
                "cls": leg.cls, "eval_ts": now, "card_p": p, "screen_p": leg.screen_p,
                "drift_c": drift, "quote_age_s": now - leg.quote_ts,
                "in_play": now >= leg.tip_ts - LIVE_GUARD_S, "gates": gates,
                "action": action, "flags": flags}

    if leg.sport not in CORE_SPORTS:
        gates["G7"] = "BLOCK"
        return out("BLOCK_SCOPE", None)
    if now - leg.quote_ts > QUOTE_MAX_AGE_S:
        gates["G0"] = "REQUOTE"
        return out("REQUOTE", None)
    p = card_p(leg)
    if p is None:
        gates["G1"] = "DROP"
        return out("DROP_BOOK", None)
    if leg.screen_p is not None and leg.ask_c <= round(100 * leg.screen_p) - STALE_DISCOUNT_C:
        gates["G2"] = "STALE_DISCOUNT"
        flags.append("STALE_DISCOUNT")
    if p < floor:
        gates["G1"] = "DROP"
        return out("DROP_REQUOTE", p)
    if now >= leg.tip_ts - LIVE_GUARD_S:
        gates["G3"] = "BLOCK"
        return out("BLOCK_LIVE", p)
    if leg.book_fetch_age_s is None or leg.book_fetch_age_s > BOOK_MAX_AGE_S or leg.book_move_c is None:
        gates["G4"] = "NOT_EVALUATED"
    else:
        kalshi_move_c = 0.0 if leg.screen_p is None else 100.0 * (p - leg.screen_p)
        if leg.book_move_c - kalshi_move_c <= UNABSORBED_BLOCK_C:
            gates["G4"] = "BLOCK"
            return out("BLOCK_STEAM", p)
    if leg.status_now is None or (leg.news_age_s is not None and leg.news_age_s < NEWS_HOLD_S):
        gates["G5"] = "HOLD"          # fails closed on a null status (CLA-650)
        return out("HOLD_NEWS", p)
    if leg.is_player_prop and leg.cls in ("PROT_YES", "STD_YES") and not leg.on_prot_ticker:
        gates["G6"] = "BLOCK"
        return out("BLOCK_PROT", p)
    if leg.safer_rung_capped:
        gates["G8"] = "SWITCH_PLAYER"
        return out("SWITCH_PLAYER", p)
    if leg.sport not in LIVE_SPORTS:
        gates["G7"] = "RESEARCH_ONLY"
        return out("BLOCK_SCOPE", p)
    return out("KEEP", p)


def ticket_card(ticket_id: str, legs_p: list, stake_usd: float, m_quoted: Optional[float],
                fee_ticket: float, now: float) -> dict:
    """Ticket-level fair and minimum acceptable multiple (replaces leg worst price)."""
    p_ticket = math.prod(legs_p) if legs_p else 0.0
    m_fair = (1.0 / p_ticket) if p_ticket > 0 else None
    m_min = m_fair * (1.0 + fee_ticket) if m_fair is not None else None
    return {"schema": SCHEMA_TICKET, "shadow_only": True, "ticket_id": ticket_id, "eval_ts": now,
            "k_legs": len(legs_p), "p_ticket": round(p_ticket, 6),
            "m_fair": None if m_fair is None else round(m_fair, 4),
            "m_min": None if m_min is None else round(m_min, 4),
            "m_quoted": m_quoted,
            "quote_vs_min": None if (m_quoted is None or not m_min) else round(m_quoted / m_min, 4),
            "stake_usd": stake_usd,
            "fair_payout_usd": None if m_fair is None else round(stake_usd * m_fair, 2),
            "min_payout_usd": None if m_min is None else round(stake_usd * m_min, 2),
            "expected_misses": round(sum(1.0 - p for p in legs_p), 3),
            "protected_picks": True}


if __name__ == "__main__":
    import json
    lg = Leg(leg="KXNBAPTS-26DEC20AAABBB-AAAXPLAYER1-15:yes", sport="nba", cls="PROT_YES",
             is_player_prop=True, on_prot_ticker=True, ask_c=97, bid_c=96, quote_ts=1000.0,
             tip_ts=5000.0, screen_p=0.965, book_fetch_age_s=120, book_move_c=0.0,
             status_now="Not listed", news_age_s=99999)
    print(json.dumps(evaluate_leg(lg, now=1030.0, floor=0.90)))
    print(json.dumps(ticket_card("demo", [0.95] * 12, 2.50, 1.80, 0.0, 1030.0)))
