"""CLA-930 possession-type feed guard and shadow row writer (research prototype).

NOT EXECUTED: the CLA-930 runner refuses python3. The logic that actually ran is the
inline jq saved in stage_a_slim.jq and stage_b_asof2.jq. This file is a port of the
guard described in section 12 of the report and of the row schema in section 13.
It reads nothing from disk, places nothing, and never changes a probability.

Inputs are plain dicts so the module can be tested without any data source.
"""
from __future__ import annotations

from typing import Iterable

SCHEMA = "cla930.ptype_wf4.v1"
SEAL_FROM = "2026-12-27"          # holdout: no game on or after this date while sealed
STAMP_SPLIT = 0.50                # share of rebounds stamped at the shot clock
LEVEL_DRIFT = 0.02                # allowed move in league transition share
CUTS = {                          # frozen from CLA-254 / CLA-443; centred values only
    "TR_DEP_HI": ("trp_c", 0.05, +1),
    "TR_TIER_HI": ("tr_c", 0.021, +1),
    "TR_TIER_LO": ("tr_c", -0.021, -1),
    "LATE_CLOCK_HI": ("hl_c", 0.045, +1),
    "OPP_TR_ALLOW_HI": ("opp_allow_c", 0.014, +1),
    "OPP_TR_DENY": ("opp_allow_c", -0.014, -1),
}


def stamp_share(events: Iterable[dict]) -> float | None:
    """Share of player defensive rebounds whose game clock equals the previous event's.

    Each event: {"kind": "S"|"F"|"T"|"O"|"D"|"d", "t": elapsed_seconds}. "D" is a player
    defensive rebound, "d" a team rebound (ignored). Measured: 0.047 in 2025-26, 1.00 in
    2026-27 (two games).
    """
    n = same = 0
    last_t = None
    for ev in events:
        if ev.get("kind") == "D":
            n += 1
            if last_t is not None and ev.get("t") == last_t:
                same += 1
        last_t = ev.get("t")
    return (same / n) if n else None


def regime(share: float | None) -> str:
    if share is None:
        return "unknown"
    return "rebound_at_shot" if share >= STAMP_SPLIT else "rebound_at_secure"


def feed_tags(share_now: float | None, league_tr_now: float,
              regime_ref: str, league_tr_ref: float) -> list[str]:
    """Tags that switch the flags off until the centring window is rebuilt."""
    tags = []
    if regime(share_now) != regime_ref:
        tags.append("PTYPE_FEED_STAMP_DRIFT")
    if abs(league_tr_now - league_tr_ref) > LEVEL_DRIFT:
        tags.append("PTYPE_LEVEL_DRIFT")
    return tags


def centred_flags(x: dict) -> list[str]:
    """Flags from centred features only. A raw share must never reach this function."""
    out = []
    for name, (key, cut, sign) in CUTS.items():
        v = x.get(key)
        if v is None:
            continue
        if (sign > 0 and v >= cut) or (sign < 0 and v <= cut):
            out.append(name)
    return out


def build_row(slate: str, game_id: str, team: str, opp: str, player_id: str,
              x: dict, feed: dict, input_dates: Iterable[str],
              regime_ref: str, league_tr_ref: float, sealed: bool = True) -> dict:
    """One shadow row per player-game. shift_logodds is always 0.0 and gate is NONE."""
    dates = list(input_dates)
    asof_ok = all(d < slate for d in dates)
    sealed_ok = (not sealed) or all(d < SEAL_FROM for d in dates)
    tags = feed_tags(feed.get("dreb_same_stamp_share"), feed.get("league_tr_asof", 0.0),
                     regime_ref, league_tr_ref)
    flags = [] if (tags or not asof_ok or not sealed_ok) else centred_flags(x)
    return {
        "schema": SCHEMA, "sport": "nba", "slate": slate, "game_id": game_id,
        "team": team, "opp": opp, "player_id": player_id,
        "feed": dict(feed, regime=regime(feed.get("dreb_same_stamp_share"))),
        "x": x, "flags": flags, "tags": tags,
        "shift_logodds": 0.0, "gate": "NONE", "veto": False,
        "evidence": "CLA-930 reject; S1 tag only",
        "asof_ok": asof_ok, "sealed_ok": sealed_ok,
    }
