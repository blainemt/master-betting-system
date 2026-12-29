"""CLA-745 post-mortem tagger and ticket-level start/in-play audit (research prototype).

Port of the inline jq programs in README.md (the executed reference). NOT executed in the
CLA-745 session (python3 was refused); test_cla745_postmortem_audit.py asserts parity with
fixtures745_expected.json, which the jq program produced.

Research only: no network, no database, no order placement. Pure functions on dicts.

Leg dict fields (the stampjoin745 schema):
  tid   ticket id/label            sp    sport code (nba, nfl, nhl, ncaaf, cfb, mlb, cbb)
  m     market ticker              s     side ("yes"/"no")
  a     fill ask (0-1)             hit   1 / 0 / None
  lead  true minutes from fill to start (tracker/ESPN tip); negative = in play; None = unknown
  blead minutes from fill to the start stamp the placement path wrote on the leg; None = no stamp
"""
from __future__ import annotations

from typing import Iterable

EARLY_WINDOW_MIN = 20          # first 20 minutes of play: the toxic window (CLA-745 section 2)
SHADOW_EARLY_HAIRCUT = 0.10    # shadow-only floor haircut for early in-play legs (not a probability)
SUBMIT_GUARD_S = 60            # proposed: in play if now >= start_eff - 60 s (fixture F14 edge)

TAGS = (
    "PM_SCOPE_NCAAB",
    "PM_TRUE_START_UNKNOWN",
    "PM_INPLAY_STAMPED_LIVE",
    "PM_INPLAY_START_LATE",
    "PM_INPLAY_NO_STAMP",
    "PM_PREGAME_NO_STAMP",
    "PM_PREGAME_STAMPED",
)


def tag_leg(leg: dict) -> str:
    """Post-mortem cause tag. Order matches the jq def tag exactly."""
    lead = leg.get("lead")
    blead = leg.get("blead")
    if leg.get("sp") == "cbb":
        return "PM_SCOPE_NCAAB"
    if lead is None:
        return "PM_TRUE_START_UNKNOWN"
    if lead < 0 and blead is not None and blead < 0:
        return "PM_INPLAY_STAMPED_LIVE"
    if lead < 0 and blead is not None:
        return "PM_INPLAY_START_LATE"
    if lead < 0:
        return "PM_INPLAY_NO_STAMP"
    if blead is None:
        return "PM_PREGAME_NO_STAMP"
    return "PM_PREGAME_STAMPED"


def is_early(leg: dict) -> bool:
    lead = leg.get("lead")
    return lead is not None and lead < 0 and lead >= -EARLY_WINDOW_MIN


def ticket_verdict(legs: Iterable[dict]) -> str:
    """Pre-bet audit verdict for a whole ticket. Same precedence as the jq program."""
    tags = [tag_leg(x) for x in legs]
    if any(t == "PM_SCOPE_NCAAB" for t in tags):
        return "REFUSE_SCOPE"
    if any(t.startswith("PM_INPLAY") for t in tags):
        return "REFUSE_INPLAY"
    if any(t in ("PM_PREGAME_NO_STAMP", "PM_TRUE_START_UNKNOWN") for t in tags):
        return "REFUSE_NO_START"
    return "OK"


def run(legs: list[dict]) -> dict:
    """Mirror of the jq fixture program output: per-leg tags and per-ticket verdicts."""
    out_legs = [
        {"fx": x.get("fx"), "tid": x.get("tid"), "tag": tag_leg(x), "early": is_early(x)}
        for x in legs
    ]
    by_tid: dict[str, list[dict]] = {}
    for x in legs:
        by_tid.setdefault(x["tid"], []).append(x)
    tickets = []
    for tid in sorted(by_tid):           # jq group_by sorts by key
        grp = by_tid[tid]
        tickets.append({
            "tid": tid,
            "n": len(grp),
            "verdict": ticket_verdict(grp),
            "early": sum(1 for x in grp if is_early(x)),
        })
    return {"legs": out_legs, "tickets": tickets}


def excess_misses(legs: Iterable[dict]) -> dict:
    """Realised misses minus misses expected at the fill ask, on graded legs with an ask."""
    g = [x for x in legs if x.get("hit") is not None and x.get("a") is not None]
    miss = sum(1 for x in g if x["hit"] == 0)
    exp = sum(1 - x["a"] for x in g)
    return {"n": len(g), "miss": miss, "exp": round(exp, 1), "excess": round(miss - exp, 1)}


def shadow_floor_p(k_mid: float, min_in_play: float | None) -> float:
    """Shadow-only floor input. Pregame: the mid. Early in play: mid - 0.10. Later: mid.

    Live tickets never reach this (PREGAME_ONLY blocks them first). Never use for ranking.
    """
    if min_in_play is not None and 0 <= min_in_play <= EARLY_WINDOW_MIN:
        return round(k_mid - SHADOW_EARLY_HAIRCUT, 4)
    return k_mid


def in_play_at_submit(now_s: float, start_eff_s: float | None) -> bool | None:
    """Proposed submit-time recompute with a 60 s guard; None when the start is unknown."""
    if start_eff_s is None:
        return None
    return now_s >= start_eff_s - SUBMIT_GUARD_S
