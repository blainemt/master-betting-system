"""CLA-612 prototype: referee-crew x steam x injury x live-state shadow gate.

RESEARCH / SHADOW ONLY. Never imported by production code, never places
orders, never sends RFQs, never opens SQLite. It is NOT EXECUTED in the
CLA-612 run (python3 was unavailable to the worker); the inline jq programs
in README.md are the reference implementation of the measured numbers.

What it does: for each candidate leg, writes one shadow row
(schema cla612.crew_live.leg.v1) recording crew, steam, injury and live
state, and the action the gate WOULD take. Under the CLA-612 findings the
only actions that may change a ticket are re-quote and hold-for-requote,
both driven by steam/injury; crew never shifts p and never vetoes on its own.
"""
from __future__ import annotations

import datetime as dt
import json
import math
from dataclasses import dataclass, asdict, field
from typing import Optional

SCHEMA = "cla612.crew_live.leg.v1"

# ---------------- thresholds (frozen; see report section 5) ----------------
CREW_Z_HIGH = 1.0          # season-centred as-of crew z (CLA-238 zs)
CREW_MAX_AGE_MIN = 18 * 60  # crew snapshot must be from slate day
CREW_MIN_RATED_GAMES = 25   # sum of prior games across crew members (CLA-156 K)
STEAM_MOVE_PP = 2.0         # DK/sharp move against the leg, in leg-probability pp (CLA-113)
STEAM_MAX_AGE_MIN = 10      # Odds API 5M snapshot age before a move is trusted as fresh
KALSHI_REQUOTE_LAG_MIN = 20 # Kalshi fully reprices 10-20 min after an ESPN Out (CLA-114)
LIVE_STATE_MAX_AGE_S = 120  # live_state_v1 last_play_age_s / join lag cap
LIVE_FTA_Z_FLAG = 1.0       # in-game FTA Poisson excess (shadow tag only)
NBA_FTA_PER_SEC = 42.8 / 2880.0   # in-sample Dec 9-13 combined FTA rate
NBA_FOUL_PER_SEC = 38.6 / 2880.0


@dataclass
class CrewState:
    sport: str
    refs: list
    crew_z: Optional[float]        # season-centred, snapshot dated before slate
    rated_games: int
    fetched_at: Optional[str]      # ISO with offset
    snapshot_date: Optional[str]   # rating snapshot date (must be < slate date)
    source: str                    # official.nba.com | scoutingtherefs | espn_postgame | none


@dataclass
class SteamState:
    open_line: Optional[float]
    current_line: Optional[float]
    p_open: Optional[float]        # leg probability implied at open
    p_now: Optional[float]         # leg probability implied now (5M feed)
    snap_age_min: Optional[float]


@dataclass
class InjuryState:
    material_out_since_min: Optional[float]  # minutes since an ESPN/official Out stamp on either team (20+ min player)
    own_player_status: Optional[str]         # for player props


@dataclass
class LiveState:
    in_play: bool
    sec_remaining: Optional[float]
    period: Optional[int]
    fouls: Optional[int]
    fta: Optional[int]
    last_play_age_s: Optional[float]
    score_mismatch: Optional[bool]


@dataclass
class ShadowRow:
    schema: str
    leg_id: str
    ticker: str
    side: str
    sport: str
    leg_class: str               # prot_floor | right_tail | tail_total | spread | dabble
    ts_utc: str
    kalshi_mid: Optional[float]
    kalshi_ask: Optional[float]
    p_leg: Optional[float]        # = min(model, mid) per standing rule; crew never changes it
    crew_z: Optional[float]
    crew_bucket: str              # HIGH | MID | LOW | MISSING | STALE
    crew_direction: str           # headwind | tailwind | neutral | n/a
    steam_pp_against: Optional[float]
    steam_fresh: bool
    injury_requote_pending: bool
    live_fta_z: Optional[float]
    live_tag: str                 # LIVE_WHISTLE_HIGH | LIVE_WHISTLE_LOW | LIVE_NEUTRAL | PREGAME | LIVE_STALE
    action: str                   # PASS | REQUOTE | HOLD_REQUOTE | SHADOW_TAG_ONLY
    reasons: list = field(default_factory=list)


def _parse(ts: Optional[str]) -> Optional[dt.datetime]:
    if not ts:
        return None
    return dt.datetime.fromisoformat(ts.replace("Z", "+00:00"))


def crew_bucket(c: CrewState, slate_date: str, now: dt.datetime) -> str:
    if c.source == "none" or c.crew_z is None or not c.refs:
        return "MISSING"
    if c.source == "espn_postgame":
        return "MISSING"   # post-game identity is look-ahead; never usable pre-bet
    fa = _parse(c.fetched_at)
    if fa is None or (now - fa).total_seconds() / 60 > CREW_MAX_AGE_MIN:
        return "STALE"
    if c.snapshot_date is None or c.snapshot_date >= slate_date:
        return "STALE"     # rating must be frozen before the slate (CLA-238 trap)
    if c.rated_games < CREW_MIN_RATED_GAMES:
        return "MISSING"
    if c.crew_z >= CREW_Z_HIGH:
        return "HIGH"
    if c.crew_z <= -CREW_Z_HIGH:
        return "LOW"
    return "MID"


def crew_direction(bucket: str, leg_class: str, side: str) -> str:
    """More whistle = more points/PP time. Headwind for unders / NO-Over tails."""
    if bucket not in ("HIGH", "LOW"):
        return "n/a"
    more = bucket == "HIGH"
    if leg_class in ("tail_total",):
        wants_more = side == "yes"        # YES Over wants scoring
    elif leg_class in ("prot_floor", "right_tail", "dabble"):
        wants_more = side == "yes"        # floors / breakouts want volume
    else:
        return "neutral"
    return "tailwind" if more == wants_more else "headwind"


def live_fta_z(sport: str, live: LiveState) -> Optional[float]:
    if sport != "nba" or not live.in_play or live.fta is None or live.sec_remaining is None:
        return None
    if live.period is None or live.period > 4:
        return None
    el = 2880.0 - live.sec_remaining
    if el < 600:
        return None
    mu = NBA_FTA_PER_SEC * el
    return (live.fta - mu) / math.sqrt(mu)


def evaluate(leg: dict, crew: CrewState, steam: SteamState, inj: InjuryState,
             live: LiveState, slate_date: str, now: dt.datetime) -> ShadowRow:
    reasons: list = []
    b = crew_bucket(crew, slate_date, now)
    d = crew_direction(b, leg["leg_class"], leg["side"])

    s_against = None
    s_fresh = steam.snap_age_min is not None and steam.snap_age_min <= STEAM_MAX_AGE_MIN
    if steam.p_open is not None and steam.p_now is not None:
        s_against = round(100 * (steam.p_open - steam.p_now), 2)

    inj_pending = (inj.material_out_since_min is not None
                   and inj.material_out_since_min < KALSHI_REQUOTE_LAG_MIN)

    lz = live_fta_z(crew.sport, live)
    if live.in_play:
        if live.last_play_age_s is None or live.last_play_age_s > LIVE_STATE_MAX_AGE_S or live.score_mismatch:
            ltag = "LIVE_STALE"
        elif lz is not None and lz >= LIVE_FTA_Z_FLAG:
            ltag = "LIVE_WHISTLE_HIGH"
        elif lz is not None and lz <= -LIVE_FTA_Z_FLAG:
            ltag = "LIVE_WHISTLE_LOW"
        else:
            ltag = "LIVE_NEUTRAL"
    else:
        ltag = "PREGAME"

    # ---- action ladder: only steam and injury can change what is placed ----
    action = "PASS"
    if inj_pending:
        action = "HOLD_REQUOTE"
        reasons.append("injury Out < 20 min old: wait for Kalshi reprice, then re-quote")
    elif s_against is not None and s_against >= STEAM_MOVE_PP:
        action = "REQUOTE"
        reasons.append(f"sharp move {s_against} pp against leg: re-quote at current mid; do not shift p")
    elif s_against is not None and not s_fresh:
        reasons.append("steam snapshot older than 10 min: treat as unknown, re-pull 5M feed")
    if live.in_play:
        reasons.append("in-play leg: UNMODELED per LIVE_LEG_STATUS.md; shadow only")
        action = "SHADOW_TAG_ONLY" if action == "PASS" else action
    if b in ("HIGH", "LOW"):
        reasons.append(f"crew {b} ({d}): shadow tag only, no p shift, no veto (CLA-612 T1/T3, CLA-148/156/238/341/427)")
    if b in ("MISSING", "STALE"):
        reasons.append(f"crew {b}: no effect on action (crew is never a fail-closed input under CLA-612)")

    return ShadowRow(
        schema=SCHEMA, leg_id=leg["leg_id"], ticker=leg["ticker"], side=leg["side"],
        sport=crew.sport, leg_class=leg["leg_class"], ts_utc=now.astimezone(dt.timezone.utc).isoformat(),
        kalshi_mid=leg.get("mid"), kalshi_ask=leg.get("ask"),
        p_leg=(min(leg["model_p"], leg["mid"]) if leg.get("model_p") is not None and leg.get("mid") is not None else leg.get("mid")),
        crew_z=crew.crew_z, crew_bucket=b, crew_direction=d,
        steam_pp_against=s_against, steam_fresh=s_fresh, injury_requote_pending=inj_pending,
        live_fta_z=(round(lz, 3) if lz is not None else None), live_tag=ltag,
        action=action, reasons=reasons)


def to_jsonl(rows) -> str:
    return "\n".join(json.dumps(asdict(r), sort_keys=True) for r in rows)
