#!/usr/bin/env python3
"""CLA-690 v2 of the CLA-661 X-news shadow gate. Research/shadow only.

No network, no database, no order or RFQ code; nothing here is imported by production.
Fixes the 8 defects CLA-690 found by executing the CLA-661 prototype (D1-D8 in the report)
and adds the S690-1 shadow field. An X item still only HOLDs; it never changes p, rank or $ stake.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, asdict, field
from typing import Iterable, Optional

SNOWFLAKE_EPOCH_MS = 1288834974657
CHANNEL_P90_MAX_MIN = 15
POST_MAX_AGE_MIN = 360
ABSORB_WAIT_MIN = 20
CONFIRM_WINDOW_MIN = 30
UNABSORBED_STEAM_C = 4.0
KALSHI_ABSORBED_C = 1.0
QUOTE_MAX_AGE_MIN = 90
S690_LO_MIN, S690_HI_MIN = 60, 360   # S690-1 shadow window: teammate Out 1-6 h before the quote
CORE_SPORTS = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}
SUFFIX = {"jr", "sr", "ii", "iii", "iv"}

# D1: drop bare "scratch" (8 of 10 method-post hits were "from scratch"); require a status phrase.
GLN_RE = re.compile(
    r"(?i)\b(ruled out|(?<!from )scratched|late scratch|will not play|won.t play|out tonight|"
    r"starting goalie|confirmed starter|starts in net|game.time decision|\bGTD\b|inactive|"
    r"starting lineup|questionable|doubtful|day-to-day|rest(ed|ing) tonight|not expected to play)\b"
)


def snowflake_to_epoch_s(post_id: str) -> float:
    return ((int(post_id) >> 22) + SNOWFLAKE_EPOCH_MS) / 1000.0


@dataclass
class Channel:
    name: str
    p90_lag_min: float


@dataclass
class Post:
    post_id: str
    handle: str
    text: str
    captured_s: float
    channel: str
    tracked_tier: str
    team_hint: Optional[str] = None     # team the author covers (beat writers); None if unknown


@dataclass
class Leg:
    leg_id: str
    sport: str
    market: str
    side: str
    player: Optional[str]
    team: str
    opp: str
    teammates_rot: tuple
    goalies: tuple
    mid_c: float
    mid_at_post_c: Optional[float]
    book_fair_c: Optional[float]
    book_fair_at_post_c: Optional[float]
    quote_age_min: float
    in_play: bool
    start_s: float
    slate_surnames: dict = field(default_factory=dict)   # surname -> count of players with it on the slate
    tm_out_ages_min: tuple = ()                          # ages (min) of 20+ min teammate Outs known at now (S690-1)


def name_tokens(name: str) -> list:
    toks = [re.sub(r"[^a-z]", "", t.lower()) for t in name.replace("-", " ").split()]
    return [t for t in toks if t and t not in SUFFIX]


def mentions(text: str, name: Optional[str], team: Optional[str] = None, post_team: Optional[str] = None,
             slate_surnames: Optional[dict] = None) -> bool:
    """D2/D3: whole-word match; full name, or surname only when unique on the slate (or the author's team matches)."""
    if not name:
        return False
    toks = name_tokens(name)
    if len(toks) < 2:
        return False
    words = re.findall(r"[a-z]+", text.lower().replace("-", " "))
    full = " ".join(toks)
    if full in " ".join(words):
        return True
    sur = toks[-1]
    if sur not in words:
        return False
    if slate_surnames and slate_surnames.get(sur, 1) > 1:
        return post_team is not None and team is not None and post_team == team
    return True


def route_post(post: Post, channels: dict) -> str:
    if post.tracked_tier != "news" or not GLN_RE.search(post.text or ""):
        return "research_only"
    ch = channels.get(post.channel)
    if ch is None or ch.p90_lag_min > CHANNEL_P90_MAX_MIN:
        return "ignored_channel"
    return "gate"


def relation(post: Post, leg: Leg) -> Optional[str]:
    ss = leg.slate_surnames
    if mentions(post.text, leg.player, leg.team, post.team_hint, ss):
        return "own"
    if leg.sport in ("NBA", "NCAAB", "NFL", "NCAAF") and any(mentions(post.text, t, leg.team, post.team_hint, ss) for t in leg.teammates_rot):
        return "teammate"
    if leg.sport == "NHL" and leg.market in ("team_total", "game_total", "spread", "moneyline"):
        if any(mentions(post.text, g, None, None, ss) for g in leg.goalies):
            return "goalie"
    return None


def _row(leg, post=None, **kw):
    d = dict(leg_id=leg.leg_id, sport=leg.sport, post_id=None, handle=None, channel=None, post_age_min=None,
             route=None, relation=None, decision="PASS", reason="", release_after_s=None, mid_c=leg.mid_c,
             book_move_c=None, kalshi_move_c=None, s690_tm_out_60_360=any(S690_LO_MIN <= a < S690_HI_MIN for a in leg.tm_out_ages_min))
    if post is not None:
        d.update(post_id=post.post_id, handle=post.handle, channel=post.channel)
    d.update(kw)
    return d


def evaluate(leg: Leg, posts: Iterable[Post], channels: dict, now_s: float, confirmed_ids: frozenset = frozenset()) -> list:
    if leg.sport not in CORE_SPORTS:                                   # D8: log, never silently drop
        return [_row(leg, route="out_of_scope", decision="NOT_EVALUATED", reason="sport outside core 6")]
    rows = []
    for p in posts:
        if p.captured_s > now_s:                                       # D4: no look-ahead in replay
            continue
        created = snowflake_to_epoch_s(p.post_id)
        age = (now_s - created) / 60.0
        if age < 0:                                                    # D5: clock error, never hold on it
            continue
        r = route_post(p, channels)
        if r == "research_only":
            continue
        rel = relation(p, leg)
        if rel is None:
            continue
        if r == "ignored_channel":                                    # D7: emit the row the schema promises
            rows.append(_row(leg, p, post_age_min=round(age, 1), route=r, relation=rel, reason="channel p90 lag > 15 min"))
            continue
        if leg.in_play:
            rows.append(_row(leg, p, post_age_min=round(age, 1), route="gate", relation=rel, decision="NOT_EVALUATED",
                             reason="in_play: X never acts in-game"))
            continue
        if age > POST_MAX_AGE_MIN:
            rows.append(_row(leg, p, post_age_min=round(age, 1), route="ignored_stale", relation=rel, reason="post older than 6 h"))
            continue
        conf = p.post_id in confirmed_ids
        if age > CONFIRM_WINDOW_MIN and not conf:
            rows.append(_row(leg, p, post_age_min=round(age, 1), route="gate", relation=rel, reason="unconfirmed after 30 min; hold lapsed"))
            continue
        release = created + ABSORB_WAIT_MIN * 60
        bm = (leg.book_fair_c - leg.book_fair_at_post_c) if (leg.book_fair_c is not None and leg.book_fair_at_post_c is not None) else None
        km = (leg.mid_c - leg.mid_at_post_c) if leg.mid_at_post_c is not None else None
        base = dict(post_age_min=round(age, 1), route="gate", relation=rel, release_after_s=release, book_move_c=bm, kalshi_move_c=km)
        if bm is not None and km is not None and bm <= -UNABSORBED_STEAM_C and abs(km) < KALSHI_ABSORBED_C:
            rows.append(_row(leg, p, decision="BLOCK_UNABSORBED", reason="book moved >=4c against leg, Kalshi mid flat", **base))
        elif now_s < release or leg.quote_age_min > QUOTE_MAX_AGE_MIN:
            rows.append(_row(leg, p, decision="HOLD_REQUOTE", reason="inside 20-min absorption window or stale quote", **base))
        else:                                                          # D6: honest reason when unconfirmed
            rows.append(_row(leg, p, decision="PASS", reason=("re-quoted after absorption window; use current mid unchanged" if conf
                                                              else "20-30 min, unconfirmed; use current mid unchanged"), **base))
    if not rows:
        rows.append(_row(leg, route="gate", reason="no relevant X news"))
    return rows
