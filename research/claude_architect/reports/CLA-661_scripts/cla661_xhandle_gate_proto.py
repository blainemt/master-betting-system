#!/usr/bin/env python3
"""CLA-661 shadow prototype: X-handle news router and pre-placement hold gate.

Research/shadow only. No network calls, no database access, no order or RFQ
paths, and nothing here is imported by production code. Every function is pure:
pass in already-captured rows, get back shadow decisions to append to a JSONL
file under research/.

Design rule from CLA-661: an X post can only HOLD a leg (force a wait and a
fresh Kalshi quote). It never boosts a leg, never changes a probability, never
changes a stake, and never acts in-game.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, asdict
from typing import Iterable, Optional

SNOWFLAKE_EPOCH_MS = 1288834974657

# Thresholds (section 9.2 of the report). Each one cites the measurement it rests on.
CHANNEL_P90_MAX_MIN = 15        # a channel may feed the gate only if its p90 capture lag is <= 15 min
POST_MAX_AGE_MIN = 360          # a post older than 6 h at placement is ignored (already priced; CLA-114)
ABSORB_WAIT_MIN = 20            # Kalshi absorbs an Out 10-20 min after the stamp (CLA-114 3.3)
CONFIRM_WINDOW_MIN = 30         # ESPN/official/book confirmation must arrive inside 30 min or the hold lapses
UNABSORBED_STEAM_C = 4.0        # book move >= 4c against the leg with Kalshi mid moved < 1c blocks (CLA-640)
KALSHI_ABSORBED_C = 1.0
QUOTE_MAX_AGE_MIN = 90          # a quote older than 90 min must be re-pulled (CLA-607, CLA-629)
ROTATION_MIN = 20.0             # teammate must average 20+ minutes (NBA/NCAAB) to trigger a teammate hold

CORE_SPORTS = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}

GLN_RE = re.compile(
    r"(?i)(ruled out|questionable|doubtful|scratch(ed)?|will not play|won.t play|out tonight|"
    r"starting goalie|in net|confirmed start(er)?|game.time decision|\bGTD\b|inactive|"
    r"starting lineup|injury report|day-to-day|rest(ed|ing) tonight|not expected to play)"
)


def snowflake_to_epoch_s(post_id: str) -> float:
    """X post ids encode creation time in the top 41 bits."""
    return ((int(post_id) >> 22) + SNOWFLAKE_EPOCH_MS) / 1000.0


@dataclass
class Channel:
    name: str              # e.g. "live_list_listener", "daily_scan"
    p90_lag_min: float     # measured over the trailing 14 days of captures


@dataclass
class Post:
    post_id: str
    handle: str
    text: str
    captured_s: float
    channel: str
    tracked_tier: str      # "news" (beat writer / goalie announcer) or "method" (analytics, quant)


@dataclass
class Leg:
    leg_id: str            # "<ticker>:<side>"
    sport: str
    market: str            # "player_prop", "team_total", "game_total", "spread", "moneyline"
    side: str              # "yes" / "no"
    player: Optional[str]
    team: str
    opp: str
    teammates_rot: tuple   # names of rotation teammates (ROTATION_MIN+), lower-case
    goalies: tuple         # probable goalies, both teams (NHL only), lower-case
    mid_c: float           # current Kalshi mid in cents
    mid_at_post_c: Optional[float]
    book_fair_c: Optional[float]          # Odds API devigged consensus now, cents, toward the leg
    book_fair_at_post_c: Optional[float]
    quote_age_min: float
    in_play: bool
    start_s: float


@dataclass
class ShadowRow:
    leg_id: str
    post_id: Optional[str]
    handle: Optional[str]
    channel: Optional[str]
    post_age_min: Optional[float]
    route: str             # "research_only" | "ignored_stale" | "ignored_channel" | "gate"
    relation: Optional[str]  # "own" | "teammate" | "goalie" | None
    decision: str          # "PASS" | "HOLD_REQUOTE" | "BLOCK_UNABSORBED" | "NOT_EVALUATED"
    reason: str
    release_after_s: Optional[float]
    mid_c: float
    book_move_c: Optional[float]
    kalshi_move_c: Optional[float]


def norm(s: str) -> str:
    return re.sub(r"[^a-z]", "", s.lower())


def mentions(text: str, name: Optional[str]) -> bool:
    if not name:
        return False
    surname = name.split()[-1]
    return norm(surname) in norm(text)


def route_post(post: Post, channels: dict) -> str:
    """Methodology posts go to the research queue (Maya audit) and never reach legs."""
    ch = channels.get(post.channel)
    if post.tracked_tier != "news" or not GLN_RE.search(post.text or ""):
        return "research_only"
    if ch is None or ch.p90_lag_min > CHANNEL_P90_MAX_MIN:
        return "ignored_channel"
    return "gate"


def relation(post: Post, leg: Leg) -> Optional[str]:
    if mentions(post.text, leg.player):
        return "own"
    if leg.sport in ("NBA", "NCAAB", "NFL", "NCAAF") and any(mentions(post.text, t) for t in leg.teammates_rot):
        return "teammate"
    # Goalie holds only on team-goals / total / spread legs (CLA-653: player points are priced before 14:30 PT).
    if leg.sport == "NHL" and leg.market in ("team_total", "game_total", "spread", "moneyline"):
        if any(mentions(post.text, g) for g in leg.goalies):
            return "goalie"
    return None


def evaluate(leg: Leg, posts: Iterable[Post], channels: dict, now_s: float,
             confirmed_ids: frozenset = frozenset()) -> list:
    """Return one ShadowRow per (leg, relevant post), or a single PASS row."""
    rows = []
    if leg.sport not in CORE_SPORTS:
        return rows
    for p in posts:
        r = route_post(p, channels)
        age_min = (now_s - snowflake_to_epoch_s(p.post_id)) / 60.0
        if r != "gate":
            continue
        rel = relation(p, leg)
        if rel is None:
            continue
        base = dict(leg_id=leg.leg_id, post_id=p.post_id, handle=p.handle, channel=p.channel,
                    post_age_min=round(age_min, 1), relation=rel, mid_c=leg.mid_c,
                    book_move_c=None, kalshi_move_c=None, release_after_s=None)
        if leg.in_play:
            rows.append(ShadowRow(route="gate", decision="NOT_EVALUATED",
                                  reason="in_play: X never acts in-game (CLA-644, XRES-LIVE lead-lag)", **base))
            continue
        if age_min > POST_MAX_AGE_MIN:
            rows.append(ShadowRow(route="ignored_stale", decision="PASS", reason="post older than 6 h", **base))
            continue
        if age_min > CONFIRM_WINDOW_MIN and p.post_id not in confirmed_ids:
            rows.append(ShadowRow(route="gate", decision="PASS",
                                  reason="unconfirmed after 30 min; hold lapsed", **base))
            continue
        release = snowflake_to_epoch_s(p.post_id) + ABSORB_WAIT_MIN * 60
        bm = km = None
        if leg.book_fair_c is not None and leg.book_fair_at_post_c is not None:
            bm = leg.book_fair_c - leg.book_fair_at_post_c
        if leg.mid_at_post_c is not None:
            km = leg.mid_c - leg.mid_at_post_c
        base.update(book_move_c=bm, kalshi_move_c=km, release_after_s=release)
        if bm is not None and km is not None and bm <= -UNABSORBED_STEAM_C and abs(km) < KALSHI_ABSORBED_C:
            rows.append(ShadowRow(route="gate", decision="BLOCK_UNABSORBED",
                                  reason="book moved >=4c against leg, Kalshi mid flat", **base))
        elif now_s < release or leg.quote_age_min > QUOTE_MAX_AGE_MIN:
            rows.append(ShadowRow(route="gate", decision="HOLD_REQUOTE",
                                  reason="inside 20-min absorption window or stale quote", **base))
        else:
            rows.append(ShadowRow(route="gate", decision="PASS",
                                  reason="re-quoted after absorption window; use current mid unchanged", **base))
    if not rows:
        rows.append(ShadowRow(leg_id=leg.leg_id, post_id=None, handle=None, channel=None, post_age_min=None,
                              route="gate", relation=None, decision="PASS", reason="no relevant X news",
                              release_after_s=None, mid_c=leg.mid_c, book_move_c=None, kalshi_move_c=None))
    return rows


def to_dicts(rows: Iterable[ShadowRow]) -> list:
    return [asdict(r) for r in rows]


if __name__ == "__main__":
    # Self-check with synthetic rows only (no real data, no network).
    t0 = 1_798_000_000.0
    fake_id = str(((int(t0 * 1000) - SNOWFLAKE_EPOCH_MS) << 22) | 1)
    chans = {"live_list_listener": Channel("live_list_listener", 8.0), "daily_scan": Channel("daily_scan", 2205.0)}
    post = Post(fake_id, "beatwriter", "Star guard ruled out tonight", t0 + 60, "live_list_listener", "news")
    leg = Leg("KXNBAPTS-TEST-STARG-10:yes", "NBA", "player_prop", "yes", "Sam Teammate", "AAA", "BBB",
              ("star guard",), (), 93.0, 92.0, None, None, 5.0, False, t0 + 7200)
    for row in to_dicts(evaluate(leg, [post], chans, now_s=t0 + 300)):
        print(row["decision"], row["relation"], row["reason"])
