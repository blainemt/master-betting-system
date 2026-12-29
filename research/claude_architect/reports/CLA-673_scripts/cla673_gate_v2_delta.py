#!/usr/bin/env python3
"""CLA-673 prototype: deltas to the CLA-648 gap/live gate (cla648.gap_live.v1 -> cla673.gap_live.v2).

Research prototype only. NOT executed in the parallel runner (python3 needed approval).
Pure functions, standard library only, no network, no database, no production imports.
Run first:  python3 -I cla673_gate_v2_delta.py --selftest   (expect "PASS")

What changes versus CLA-648 (see report section 4):
  D1  phase is recomputed at T_submit from a *verified* start time (best_start), never from the
      pool's `phase` string or a raw Kalshi occurrence time (CLA-649: Kalshi fallback is ~180 min late).
  D2  anchor search window: a missing *PROT anchor more than 720 min before start is NO_ANCHOR_YET
      (rebuild later), not "no anchor passes".
  D3  an anchor that widened past 4c at submit gets at most 2 re-quotes 5 min apart, then SWITCH_PLAYER
      (never a tighter rung on the same player).
  D4  NHL late in-game evidence is counted one side per game (S648-2 re-scope).
"""
from __future__ import annotations

import datetime as dt
import sys

CORE6 = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}
KALSHI_OCCURRENCE_SHIFT_MIN = -180.0   # CLA-649: 168-180 min late on 169/169 fallback rows
ESPN_SCHEDULED_PLUS_MIN = {"NBA": 10.0}  # CLA-649: Odds API commence = ESPN scheduled + 10 on 18/19 NBA games
PREGAME_MIN_LEAD = 2.0                  # minutes; inside this the leg is treated as started
ANCHOR_WINDOW_MAX_MIN = 720.0           # D2
ANCHOR_MIN_ASK = 0.96
MAX_WIDTH_C = 4
MIN_BID = 0.30
REQUOTE_MAX_AGE_S = 120
MAX_ANCHOR_REQUOTES = 2
REQUOTE_SPACING_MIN = 5


def _parse(ts):
    if ts is None:
        return None
    t = dt.datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def best_start(leg: dict):
    """Return (start_utc, source, flags). Order: Odds API commence > ESPN scheduled (+offset) > Kalshi-180."""
    flags = []
    if leg.get("odds_api_commence"):
        return _parse(leg["odds_api_commence"]), "odds_api_commence", flags
    if leg.get("espn_scheduled"):
        off = ESPN_SCHEDULED_PLUS_MIN.get(leg.get("sport"), 0.0)
        return _parse(leg["espn_scheduled"]) + dt.timedelta(minutes=off), "espn_scheduled_plus", flags
    if leg.get("kalshi_occurrence"):
        flags.append("START_SHIFTED_KALSHI_MINUS_180")
        return (_parse(leg["kalshi_occurrence"]) + dt.timedelta(minutes=KALSHI_OCCURRENCE_SHIFT_MIN),
                "kalshi_occurrence_minus_180", flags)
    flags.append("NO_CLOCK")
    return None, None, flags


def pool_says_live(leg: dict) -> bool:
    """Key alias (CLA-649 D2): pools write phase='live'; the old gate read only live/is_live."""
    return bool(leg.get("live") or leg.get("is_live") or str(leg.get("phase", "")).lower() in {"live", "inplay"})


def leg_gate_v2(leg: dict, now: dt.datetime, ticket_kind: str = "pregame") -> dict:
    flags = []
    sport = leg.get("sport")
    if sport not in CORE6:
        return {"action": "BLOCK", "flags": ["BLOCK_SPORT"]}
    if sport == "NCAAB":
        return {"action": "BLOCK", "flags": ["BLOCK_NCAAB"]}
    is_prop_yes = leg.get("is_player_prop") and leg.get("side") == "yes"
    is_prot_yes = bool(leg.get("protected")) and leg.get("side") == "yes"
    if is_prop_yes and not is_prot_yes:
        return {"action": "BLOCK", "flags": ["BLOCK_UNPROTECTED_YES_PROP"]}

    start, src, f = best_start(leg)
    flags += f
    if start is None:
        return {"action": "BLOCK", "flags": flags + ["BLOCK_NO_CLOCK"]}
    mts = (start - now).total_seconds() / 60.0
    if ticket_kind == "pregame" and (mts < PREGAME_MIN_LEAD or pool_says_live(leg)):
        return {"action": "BLOCK", "flags": flags + ["BLOCK_INPLAY"], "minutes_to_start": round(mts, 1),
                "start_source": src}

    ask, bid = leg.get("ask"), leg.get("bid")
    if ask is None or bid is None or bid < MIN_BID:
        return {"action": "BLOCK", "flags": flags + ["BLOCK_NO_TWO_SIDED_QUOTE"]}
    width_c = round(100 * (ask - bid))
    mid = (ask + bid) / 2
    age = leg.get("quote_age_s")
    if age is None or age > REQUOTE_MAX_AGE_S:
        return {"action": "HOLD_REQUOTE", "flags": flags + ["HOLD_REQUOTE_STALE"]}

    if is_prot_yes:
        if ask < ANCHOR_MIN_ASK:
            return {"action": "BLOCK", "flags": flags + ["BLOCK_PROT_UNDER_96"]}
        if width_c > MAX_WIDTH_C:
            n = int(leg.get("anchor_requotes", 0))
            if n < MAX_ANCHOR_REQUOTES:
                return {"action": "HOLD_REQUOTE", "flags": flags + ["ANCHOR_WIDE_REQUOTE"],
                        "retry_in_min": REQUOTE_SPACING_MIN}
            return {"action": "SWITCH_PLAYER", "flags": flags + ["ANCHOR_WIDE_AFTER_REQUOTES"]}
        return {"action": "ANCHOR_OK", "flags": flags, "p_leg": mid, "minutes_to_start": round(mts, 1),
                "start_source": src}

    if width_c > MAX_WIDTH_C:
        return {"action": "HOLD_REQUOTE", "flags": flags + ["HOLD_REQUOTE_WIDE"]}
    booster_types = {"spread_no", "tail_total_no", "game_total_no", "team_total_no"}
    if leg.get("leg_type") in booster_types and 0.85 <= mid < 0.90:
        return {"action": "BOOSTER_OK", "flags": flags, "p_leg": mid}
    if mid >= 0.90:
        return {"action": "CORE_OK", "flags": flags, "p_leg": mid}
    return {"action": "BOOSTER_ONLY", "flags": flags, "p_leg": mid}


def ticket_anchor_status(gated_legs: list, minutes_to_first_start: float) -> str:
    """D2: distinguish 'too early' from 'none passes'."""
    if any(g.get("action") == "ANCHOR_OK" for g in gated_legs):
        return "ANCHOR_PRESENT"
    if minutes_to_first_start > ANCHOR_WINDOW_MAX_MIN:
        return "NO_ANCHOR_YET_REBUILD_INSIDE_720"
    return "NO_PROTECTED_ANCHOR_PASSES"


def nhl_late_unit(sides: list) -> list:
    """D4: keep the first qualifying observation per game (not per side or bucket)."""
    first = {}
    for s in sorted(sides, key=lambda r: r["t"]):
        first.setdefault(s["g"], s)
    return list(first.values())


def _selftest() -> None:
    now = dt.datetime(2026, 12, 26, 19, 45, tzinfo=dt.timezone.utc)
    base = {"sport": "NBA", "side": "yes", "protected": True, "is_player_prop": True,
            "ask": 0.97, "bid": 0.95, "quote_age_s": 30}
    # Kalshi occurrence says 14 min to start; shifted start is ~166 min in the past -> BLOCK_INPLAY
    leg = dict(base, kalshi_occurrence="2026-12-26T19:59:00+00:00")
    r = leg_gate_v2(leg, now)
    assert r["action"] == "BLOCK" and "BLOCK_INPLAY" in r["flags"], r
    # Odds API commence 3 h ahead -> ANCHOR_OK
    leg = dict(base, odds_api_commence="2026-12-26T22:45:00+00:00")
    assert leg_gate_v2(leg, now)["action"] == "ANCHOR_OK"
    # pool phase 'live' wins even if clock says pregame
    leg = dict(base, odds_api_commence="2026-12-26T22:45:00+00:00", phase="live")
    assert leg_gate_v2(leg, now)["action"] == "BLOCK"
    # wide anchor: re-quote twice, then switch player
    leg = dict(base, odds_api_commence="2026-12-26T22:45:00+00:00", bid=0.91)
    assert leg_gate_v2(leg, now)["action"] == "HOLD_REQUOTE"
    assert leg_gate_v2(dict(leg, anchor_requotes=2), now)["action"] == "SWITCH_PLAYER"
    # under 96c protected -> BLOCK
    leg = dict(base, odds_api_commence="2026-12-26T22:45:00+00:00", ask=0.95, bid=0.94)
    assert "BLOCK_PROT_UNDER_96" in leg_gate_v2(leg, now)["flags"]
    # unprotected YES prop -> BLOCK
    leg = dict(base, protected=False, odds_api_commence="2026-12-26T22:45:00+00:00")
    assert leg_gate_v2(leg, now)["flags"] == ["BLOCK_UNPROTECTED_YES_PROP"]
    # no clock -> BLOCK
    assert "BLOCK_NO_CLOCK" in leg_gate_v2(dict(base), now)["flags"]
    # anchor status
    assert ticket_anchor_status([], 800) == "NO_ANCHOR_YET_REBUILD_INSIDE_720"
    assert ticket_anchor_status([], 300) == "NO_PROTECTED_ANCHOR_PASSES"
    # one side per game
    u = nhl_late_unit([{"g": "a", "t": 2}, {"g": "a", "t": 1}, {"g": "b", "t": 3}])
    assert sorted((x["g"], x["t"]) for x in u) == [("a", 1), ("b", 3)]
    print("PASS")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest()
