"""CLA-675 placement-time leg gate, v2 of the CLA-645 gate (prototype; NOT executed, NOT wired in).

Research / spec only. This module makes no network calls, places no orders, sends no RFQs
and reads no database. A caller would pass in quotes it already fetched with GET-only code.

Changes from cla645.gate_leg.v1 (see the CLA-675 report, sections 4 to 6):
  * R0 uses an authoritative tip time (ESPN/league schedule), never pool `phase` or the Kalshi
    fallback start (CLA-649: 3 h late). An unknown tip time gives HOLD_TIP.
  * R1a clean book is width <= 0.05 and bid >= 0.30 (the placer default admits up to 0.08).
  * R1b qualifies on the MID, not the ask.
  * R5 *PROT YES band is checked on the placement ask.
  * R9 pool/screen age: a screen older than 120 min must be rebuilt, not just re-quoted.
  * R10 placement quote age: the quote used must be <= 5 min old.
  * The shared-leg-cap exemption must not use the stale pool model_p (edge_exempt is always False).
  * Shadow flags S675_1_FRESH_DROP and S675_2_OVERNIGHT, plus the CLA-645 flags. Flags never
    change the action.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List, Optional

SCHEMA_LEG = "cla675.gate_leg.v2"
SCHEMA_TICKET = "cla675.gate_ticket.v2"

MAX_WIDTH = 0.05
MIN_BID = 0.30
PROT_YES_MIN_ASK = 0.96
MAX_SCREEN_AGE_MIN = 120.0
MAX_QUOTE_AGE_MIN = 5.0
NEWS_HOLD_MIN = 20.0
SHARP_MOVE_PTS = 4.0
SHARP_FRESH_MIN = 10.0
QUIET_MID = 0.02
STEAM = 0.02


@dataclass
class Quote:
    ask: float
    bid: float
    t: int                     # epoch seconds of the GET


@dataclass
class Leg:
    leg: str                   # ticker:side
    sport: str                 # nba / nfl / nhl / ncaab / ncaaf / mlb only
    leg_class: str             # prot_yes_floor / player_no / game_yes / game_no_booster
    tip: Optional[int]         # authoritative start (ESPN / league); None if unknown
    tip_source: Optional[str]  # "espn" / "league" / "kalshi_fallback" / "pool_phase" / None
    t_screen: int
    ask_screen: float
    bid_screen: float
    cal_p: Optional[float] = None
    screened: bool = True
    m_prev: Optional[float] = None          # mid at the previous re-quote, if any
    t_prev: Optional[int] = None
    news_age_min: Optional[float] = None    # minutes since the last ESPN status stamp (player or same-team starter)
    sharp_move_pts: Optional[float] = None  # devigged book move against the leg over 60 min, points
    sharp_update_age_min: Optional[float] = None  # age of the BOOK's own last_update, not the cache file


CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}


def mid(ask: float, bid: float) -> float:
    return (ask + bid) / 2.0


def gate_leg(leg: Leg, q: Quote, now: int, floor: float = 0.90, live_kalshi: bool = True) -> dict:
    """Return one shadow row. First rule that fires sets the action."""
    if leg.sport not in CORE6:
        raise ValueError("non-core sport: %s" % leg.sport)
    m = mid(q.ask, q.bid)
    width = q.ask - q.bid
    m_screen = mid(leg.ask_screen, leg.bid_screen)
    drift = m - m_screen
    screen_age = (now - leg.t_screen) / 60.0
    quote_age = (now - q.t) / 60.0
    quiet = leg.m_prev is not None and abs(m - leg.m_prev) < QUIET_MID
    qual = min(leg.cal_p, m) if (leg.sport == "ncaab" and leg.cal_p is not None) else m

    if leg.tip is None or leg.tip_source not in ("espn", "league"):
        action = "HOLD_TIP"
    elif now >= leg.tip:
        action = "BLOCK_LIVE"
    elif live_kalshi and leg.sport == "ncaab":
        action = "BLOCK_SPORT"              # NCAAB never on live Kalshi tickets
    elif quote_age > MAX_QUOTE_AGE_MIN:
        action = "HOLD_REQUOTE"
    elif screen_age > MAX_SCREEN_AGE_MIN and leg.screened:
        action = "HOLD_RESCREEN"            # rebuild the pool; ADD_LATE legs are being missed
    elif width > MAX_WIDTH + 1e-9 or q.bid < MIN_BID:
        action = "HOLD_BOOK"
    elif leg.news_age_min is not None and leg.news_age_min <= NEWS_HOLD_MIN and quiet:
        action = "HOLD_NEWS"
    elif (leg.sharp_move_pts is not None and leg.sharp_move_pts >= SHARP_MOVE_PTS
          and leg.sharp_update_age_min is not None and leg.sharp_update_age_min <= SHARP_FRESH_MIN
          and quiet):
        action = "HOLD_SHARP"
    elif leg.leg_class == "prot_yes_floor" and q.ask < PROT_YES_MIN_ASK:
        action = "DROP_PROT_BAND"           # switch to another player's safer rung
    elif qual < floor:
        action = "DROP_REQUOTE"
    else:
        action = "KEEP" if leg.screened else "ADD_LATE"

    flags: List[str] = []
    if drift <= -STEAM:
        flags.append("STEAM_AGAINST")
    if drift >= STEAM and m_screen >= 0.90:
        flags.append("S645_1_UPSTEAM")
    if (leg.m_prev is not None and leg.t_prev is not None and m - leg.m_prev <= -STEAM
            and (q.t - leg.t_prev) <= 75 * 60):
        flags.append("S675_1_FRESH_DROP")
    if leg.tip is not None and 12 * 3600 <= leg.tip - q.t < 24 * 3600:
        flags.append("S675_2_OVERNIGHT")
    if leg.cal_p is not None and leg.cal_p - m > 0.05:
        flags.append("MODEL_MINUS_MID_GT5C")

    return {
        "schema": SCHEMA_LEG, "leg": leg.leg, "sport": leg.sport, "leg_class": leg.leg_class,
        "tip_ts": leg.tip, "tip_source": leg.tip_source, "t_screen": leg.t_screen, "t_place": q.t,
        "screen_age_min": round(screen_age, 1), "quote_age_min": round(quote_age, 2),
        "lead_min_place": None if leg.tip is None else round((leg.tip - q.t) / 60.0, 1),
        "ask_screen": leg.ask_screen, "bid_screen": leg.bid_screen, "mid_screen": round(m_screen, 4),
        "ask_place": q.ask, "bid_place": q.bid, "mid_place": round(m, 4), "width_place": round(width, 4),
        "drift": round(drift, 4), "qual_place": round(qual, 4), "floor": floor,
        "p_leg": round(m, 4),                # never above the mid; no steam/model/blend offset
        "edge_exempt": False,                # do not exempt from the shared-leg cap on pool model_p
        "news_age_min": leg.news_age_min, "sharp_move_pts": leg.sharp_move_pts,
        "sharp_update_age_min": leg.sharp_update_age_min,
        "action": action, "flags": flags, "y": None,
    }


def rfq_pred_log_markup(ask_product: float, a: float = -0.541, b: float = 0.203) -> float:
    """CLA-645 fit on Dec 1-16 fills: ln(P/A) = a + b ln(1/A). Refit daily on earlier fills only."""
    return a + b * math.log(1.0 / ask_product)


def gate_ticket(rows: List[dict], *, ticket_tag: str, stake_usd: float, rfq_price: Optional[float] = None,
                tol: float = 0.35) -> dict:
    kept = [r for r in rows if r["action"] in ("KEEP", "ADD_LATE")]
    sports = sorted({r["sport"] for r in kept})
    a_prod = 1.0
    for r in kept:
        a_prod *= r["ask_place"]
    resid = None
    rich = None
    if rfq_price is not None and kept:
        resid = math.log(rfq_price / a_prod) - rfq_pred_log_markup(a_prod)
        rich = resid > tol
    return {
        "schema": SCHEMA_TICKET, "ticket_tag": ticket_tag, "n_legs": len(kept), "sports": sports,
        "any_live": any(r["action"] == "BLOCK_LIVE" for r in rows),
        "any_hold": any(r["action"].startswith("HOLD") for r in rows),
        "exp_miss": round(sum(1.0 - r["p_leg"] for r in kept), 3),
        "p_all": round(math.prod(r["p_leg"] for r in kept), 5) if kept else None,
        "ask_product": round(a_prod, 6), "rfq_price": rfq_price,
        "ln_markup_resid": None if resid is None else round(resid, 3), "rfq_rich": rich,
        "split_sport_alt": len(sports) > 1, "stake_usd": stake_usd,
        # rows = the legs intended for this ticket; any hold or live block stops the whole ticket
        "placeable": bool(kept) and not any(r["action"] == "BLOCK_LIVE" or r["action"].startswith("HOLD")
                                             for r in rows),
    }


def dabble_finalize(rows: List[dict], n: int = 16) -> List[dict]:
    """Dabble slip from post-news re-quoted rows: exactly 16 legs, one per game where possible,
    ranked by p_leg (mid or no-vig). Raises if 16 clean legs are not available."""
    ok = sorted((r for r in rows if r["action"] in ("KEEP", "ADD_LATE")), key=lambda r: -r["p_leg"])
    out, games = [], set()
    for r in ok:
        g = r["leg"].split("-")[1] if "-" in r["leg"] else r["leg"]
        if g in games:
            continue
        out.append(r)
        games.add(g)
        if len(out) == n:
            return out
    for r in ok:                                   # second pass if fewer than 16 games
        if r not in out:
            out.append(r)
            if len(out) == n:
                return out
    raise RuntimeError("fewer than %d clean legs; do not pad a Dabble slip" % n)
