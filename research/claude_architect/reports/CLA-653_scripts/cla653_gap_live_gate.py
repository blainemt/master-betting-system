"""CLA-653 shadow gate: external-model gaps x live/sharp/news state.

Research prototype. NOT executed (python3 script runs are refused in the
Claude Architect parallel-worker runner). Log-only: it never places, never
sends RFQs, never changes a live ticket. Every row carries shadow_stake_usd = 0.0.

Layered on top of the CLA-645 placement gate (R0-R7). This module only adds
the CLA-653 fields/flags:
  - news attribution of the screen->placement move (gap 8, lead S653-1)
  - per-book move-recency consensus (gap 6; needs per-book last_update)
  - feed staleness checks for the Odds API 5-minute feed
  - NHL starter-uncertainty flag (gap 2; team goals legs only)
  - last-10 red light (gap 11), per-stat projection gap (gap 1) as audit fields
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional

SCHEMA = "cla653.gap_live.v1"
MOVE_THR = 0.02            # 2c on the Kalshi mid, screen -> placement
NEWS_MIN_B10 = 20.0        # player's last-10 average minutes for an "Out" event to count
FEED_MAX_AGE_MIN = 6.0     # 5-minute Odds API feed: fetch older than this = STALE_FEED
BOOK_MAX_AGE_MIN = 10.0    # a book's own last_update older than this is not "fresh"
SHARP_MOVE_PTS = 4.0       # devigged move against the leg, probability points
TAU_GRID = (15.0, 30.0, 60.0, 120.0)  # move-recency decay constants to test (minutes)


@dataclass
class BookQuote:
    book: str
    p_devig: float                 # power-devigged probability for the leg's side (CLA-188)
    last_update_min: float         # minutes since the book's own last_update
    last_change_min: Optional[float]  # minutes since the book's price last CHANGED (None = unknown)
    p_prev: Optional[float] = None  # devigged probability before that change


@dataclass
class OutEvent:
    t_min_ago: float               # minutes before placement re-quote
    team: str
    b10: float                     # last-10 average minutes of the player
    own_player: bool = False


@dataclass
class LegState:
    leg: str                       # ticker:side
    sport: str                     # nba|nfl|nhl|ncaab|ncaaf|mlb
    team: str
    tip_ts: int
    t_screen: int
    t_place: int
    ask_screen: float
    bid_screen: float
    ask_place: float
    bid_place: float
    is_prot_yes: bool = False
    leg_class: str = "player_prop"  # player_prop|team_total|spread|moneyline|game_total
    news_covered: bool = False      # True only if the injury feed was live for this game over [t_screen, t_place]
    events: List[OutEvent] = field(default_factory=list)
    books: List[BookQuote] = field(default_factory=list)
    feed_fetch_age_min: Optional[float] = None
    l10: Optional[float] = None
    q_per_stat: Optional[float] = None   # P(leg) from the per-stat half-life projection
    p_n1_start: Optional[float] = None   # NHL: P(No.1 goalie starts) for the leg's relevant team
    goalie_confirmed: Optional[bool] = None


def _mid(a: float, b: float) -> float:
    return (a + b) / 2.0


def news_class(leg: LegState, window_min: float) -> str:
    """Attribute the screen->placement move. Only 20+ min players turning Out count."""
    if not leg.news_covered:
        return "unknown"
    ev = [e for e in leg.events if e.t_min_ago <= window_min and e.b10 >= NEWS_MIN_B10]
    if any(e.team == leg.team for e in ev):
        return "same_team"
    if ev:
        return "opp_team"
    return "no_news"


def recency_consensus(books: List[BookQuote], tau: float) -> Optional[float]:
    """Gap 6: weight books by how recently they MOVED, not how recently they were fetched."""
    num = den = 0.0
    for q in books:
        if q.last_update_min > BOOK_MAX_AGE_MIN or q.last_change_min is None:
            continue
        w = math.exp(-q.last_change_min / tau)
        num += w * q.p_devig
        den += w
    return None if den == 0 else num / den


def flat_consensus(books: List[BookQuote]) -> Optional[float]:
    fresh = [q.p_devig for q in books if q.last_update_min <= BOOK_MAX_AGE_MIN]
    return None if not fresh else sum(fresh) / len(fresh)


def sharp_move_against(books: List[BookQuote], window_min: float = 60.0) -> Optional[float]:
    """Largest devigged move against the leg, in points, among fresh books that changed in the window."""
    moves = [100.0 * (q.p_prev - q.p_devig) for q in books
             if q.p_prev is not None and q.last_change_min is not None
             and q.last_change_min <= window_min and q.last_update_min <= BOOK_MAX_AGE_MIN]
    return max(moves) if moves else None


def gate_row(leg: LegState, floor: float = 0.90) -> Dict:
    m0 = _mid(leg.ask_screen, leg.bid_screen)
    m1 = _mid(leg.ask_place, leg.bid_place)
    drift = m1 - m0
    window = (leg.t_place - leg.t_screen) / 60.0
    nc = news_class(leg, window)
    flags: List[str] = []
    holds: List[str] = []

    # Feed staleness: sharp gates switch off (not block) when the feed is stale.
    feed_ok = leg.feed_fetch_age_min is not None and leg.feed_fetch_age_min <= FEED_MAX_AGE_MIN
    if not feed_ok:
        flags.append("F_STALE_FEED")
    if leg.books and all(q.last_change_min is None for q in leg.books):
        flags.append("F_NO_MOVE_STAMP")

    # Gap 8 / S653-1: unexplained down-move (shadow only).
    if drift <= -MOVE_THR:
        flags.append({"no_news": "S653_1_NONEWS_AGAINST", "same_team": "S653_2_NEWS_AGAINST",
                      "opp_team": "S653_2_NEWS_AGAINST", "unknown": "S653_NEWS_UNKNOWN_AGAINST"}[nc])

    # Gap 6: sharp hold (needs move stamps and a fresh feed).
    smv = sharp_move_against(leg.books) if feed_ok else None
    if smv is not None and smv >= SHARP_MOVE_PTS and abs(drift) < MOVE_THR:
        holds.append("H_SHARP_UNMATCHED")

    # Gap 2: NHL starter uncertainty (team goals legs only; player points showed no window effect).
    if leg.sport == "nhl" and leg.leg_class in ("team_total", "game_total", "spread", "moneyline"):
        if leg.goalie_confirmed is not True and leg.p_n1_start is not None and 0.30 <= leg.p_n1_start <= 0.75:
            holds.append("H_GOALIE_UNCONFIRMED")

    # Gap 11 / gap 1: audit fields only.
    if leg.l10 is not None and leg.l10 <= 0.8 and m1 >= 0.90:
        flags.append("F_RED_LIGHT")
    model_gap = None if leg.q_per_stat is None else leg.q_per_stat - m1

    cons = {f"cons_tau{int(t)}": recency_consensus(leg.books, t) for t in TAU_GRID}
    return {
        "schema": SCHEMA, "leg": leg.leg, "sport": leg.sport, "leg_class": leg.leg_class,
        "is_prot_yes": leg.is_prot_yes, "t_screen": leg.t_screen, "t_place": leg.t_place,
        "lead_min_place": (leg.tip_ts - leg.t_place) // 60, "live": leg.t_place >= leg.tip_ts,
        "mid_screen": round(m0, 4), "mid_place": round(m1, 4), "drift": round(drift, 4),
        "news_class": nc, "news_covered": leg.news_covered,
        "feed_fetch_age_min": leg.feed_fetch_age_min, "sharp_move_against_pts": smv,
        "cons_flat": flat_consensus(leg.books), **cons,
        "l10": leg.l10, "q_per_stat_minus_mid": model_gap,
        "p_n1_start": leg.p_n1_start, "goalie_confirmed": leg.goalie_confirmed,
        "flags": flags, "holds": holds,
        "p_leg": round(m1, 4),          # never adjusted by any CLA-653 field
        "action": "log_only", "shadow_stake_usd": 0.0, "y": None,
    }
