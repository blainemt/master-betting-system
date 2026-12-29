#!/usr/bin/env python3
"""CLA-630 prototype: MLB-02 chase x live/sharp steam gate (SHADOW ONLY).

Research prototype. Never imported by production code. Never places orders,
never sends RFQs, never opens any SQLite database. Not executed in the CLA-630
session (the parallel runner refuses `python3 script.py`); every number in the
report came from the inline jq passes in README.md. Treat this file as the
reference implementation of the feature definitions in report section 3.

Input: one dict per Kalshi strikeout rung quote with keys
    date (YYYY-MM-DD PT slate), gp (game_pk), pid (pitcher id), r (rung, K >= r),
    b, a (final pre-game YES bid/ask, dollars), a60 (YES ask 60 min pre-tip),
    a6h, b6h (YES ask/bid 6 h pre-tip; None if the market had no 6 h history),
    ch, fp, fo (CLA-166 as-of chase twin: ch_sum, pitcher term, opponent term),
    age_min (minutes from last quote to first pitch), tip_ts (epoch s),
    plus optional live/news fields documented in SHADOW_SCHEMA.
Output: one shadow row per leg (schema cla630.mlb02.steam_gate.v1).
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass, asdict
from typing import Optional

SCHEMA = "cla630.mlb02.steam_gate.v1"

# Thresholds (report section 3). Frozen before any 2027 data is seen.
FLOOR_ASK_MIN = 0.90          # YES floor population
CEIL_NO_ASK_MIN = 0.90        # NO ceiling population (research / Dabble only)
EARLY_STEAM_AGAINST = -0.025  # sE <= -2.5c on the leg's own side -> shadow veto
STEAM_FLAT = 0.025
MAX_KALSHI_QUOTE_AGE_MIN = 15
MAX_ODDS_SNAPSHOT_AGE_MIN = 10   # Odds API 5-minute feed: two missed pulls
PROT_YES_MIN_ASK = 0.96          # standing *PROT YES floor (CLA-276/296)
CHASE_CUTS = (0.0000226, 0.0972614)  # H1-2026 starter terciles of ch_sum


@dataclass
class ShadowRow:
    schema: str
    date: str
    gp: int
    pid: int
    rung: int
    side: str                 # "YES_FLOOR" or "NO_CEIL"
    leg_ask: float            # ask on our side, dollars
    leg_mid: float            # mid on our side = leg probability (house rule)
    mid_6h: Optional[float]
    mid_60m: Optional[float]
    s_total: Optional[float]  # mid - mid_6h on our side, dollars
    s_early: Optional[float]  # mid_60m - mid_6h on our side
    s_late: Optional[float]   # mid - mid_60m on our side
    no_6h_history: bool
    chase_ch: float
    chase_tercile: int
    kalshi_age_min: Optional[float]
    odds_age_min: Optional[float]
    lineup_confirmed: Optional[bool]
    starter_matches_probable: Optional[bool]
    flags: list
    action: str               # "pass", "shadow_veto", "hard_block"
    p_shadow: float           # leg probability used for ranking (== leg_mid)


def _side_mid(bid: float, ask: float, side: str) -> float:
    m = (bid + ask) / 2.0
    return m if side == "YES_FLOOR" else 1.0 - m


def _tercile(ch: float) -> int:
    lo, hi = CHASE_CUTS
    return 0 if ch < lo else (1 if ch < hi else 2)


def build_row(q: dict, side: str) -> Optional[ShadowRow]:
    b, a = q["b"], q["a"]
    leg_ask = a if side == "YES_FLOOR" else 1.0 - b
    if side == "YES_FLOOR" and leg_ask < FLOOR_ASK_MIN:
        return None
    if side == "NO_CEIL" and leg_ask < CEIL_NO_ASK_MIN:
        return None
    half = (a - b) / 2.0
    m = _side_mid(b, a, side)
    m6 = None
    if q.get("a6h") is not None and q.get("b6h") is not None:
        m6 = _side_mid(q["b6h"], q["a6h"], side)
    m60 = None
    if q.get("a60") is not None:
        # 60-min mid approximated as ask_60m minus the final half-spread
        yes_m60 = q["a60"] - half
        m60 = yes_m60 if side == "YES_FLOOR" else 1.0 - yes_m60
    s_total = None if m6 is None else m - m6
    s_early = None if (m6 is None or m60 is None) else m60 - m6
    s_late = None if m60 is None else m - m60

    flags = []
    action = "pass"
    # Hard blocks: data integrity, never a model opinion.
    if q.get("starter_matches_probable") is False:
        flags.append("STARTER_CHANGED")
        action = "hard_block"
    age = q.get("age_min")
    if age is not None and age > MAX_KALSHI_QUOTE_AGE_MIN:
        flags.append("KALSHI_QUOTE_STALE")
        action = "hard_block"
    oage = q.get("odds_age_min")
    if oage is not None and oage > MAX_ODDS_SNAPSHOT_AGE_MIN:
        flags.append("ODDS_SNAPSHOT_STALE")  # informational; mid still rules
    if side == "YES_FLOOR" and leg_ask < PROT_YES_MIN_ASK:
        flags.append("BELOW_PROT_96C")       # not placeable on Kalshi tickets
    if side == "NO_CEIL":
        flags.append("NO_CEILING_RESEARCH_ONLY")  # standing order: no player NO ceilings on Kalshi
    # Shadow veto (lead only, not promoted): early steam against a NO ceiling.
    if action == "pass" and side == "NO_CEIL" and s_early is not None and s_early <= EARLY_STEAM_AGAINST:
        flags.append("EARLY_STEAM_AGAINST")
        action = "shadow_veto"
    if m6 is None:
        flags.append("NO_6H_HISTORY")
    # Chase never changes the action (five briefs null): logged only.
    return ShadowRow(
        schema=SCHEMA, date=q["date"], gp=int(q["gp"]), pid=int(q["pid"]), rung=int(q["r"]),
        side=side, leg_ask=round(leg_ask, 4), leg_mid=round(m, 4),
        mid_6h=None if m6 is None else round(m6, 4),
        mid_60m=None if m60 is None else round(m60, 4),
        s_total=None if s_total is None else round(s_total, 4),
        s_early=None if s_early is None else round(s_early, 4),
        s_late=None if s_late is None else round(s_late, 4),
        no_6h_history=m6 is None, chase_ch=float(q.get("ch", 0.0)),
        chase_tercile=_tercile(float(q.get("ch", 0.0))),
        kalshi_age_min=age, odds_age_min=oage,
        lineup_confirmed=q.get("lineup_confirmed"),
        starter_matches_probable=q.get("starter_matches_probable"),
        flags=flags, action=action, p_shadow=round(m, 4),
    )


def main(path_in: str, path_out: str) -> None:
    n = 0
    with open(path_in) as fi, open(path_out, "w") as fo:
        for line in fi:
            q = json.loads(line)
            for side in ("YES_FLOOR", "NO_CEIL"):
                row = build_row(q, side)
                if row is not None:
                    fo.write(json.dumps(asdict(row)) + "\n")
                    n += 1
    print(f"wrote {n} shadow rows", file=sys.stderr)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: cla630_mlb02_steam_gate.py IN.jsonl OUT.jsonl")
    main(sys.argv[1], sys.argv[2])
