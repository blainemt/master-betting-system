#!/usr/bin/env python3
"""CLA-556 cross-sport source-status shadow writer (prototype, NEVER EXECUTED).

Research only. This file reads JSONL extracts and writes shadow rows. It never
places orders, sends RFQs, opens SQLite or touches production code. Python was
refused in the CLA-556 runner; the logic mirrors the executed jq programs
Q4/Q5/Q10/Q14 in README.md and must be parity-checked against their outputs
(fb_phase2.jsonl, nhl_pg_prev.jsonl, bk_phase.jsonl) before any use.

Schema: cla556.source_status_xs.v1 (one row per ticket-leg or candidate leg).
"""
from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass, asdict, field
from datetime import datetime, timezone
from typing import Iterable

SCHEMA = "cla556.source_status_xs.v1"
MON = ["", "JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
DST_END_2026 = 1793512800  # 2026-11-01T06:00Z; ET offset -4 h before, -5 h after
TEAM_VARIANTS = {
    "nfl": {"LA": ["LA", "LAR"], "WAS": ["WAS", "WSH"], "JAX": ["JAX", "JAC"], "LV": ["LV", "LVR"]},
    "nba": {"GS": ["GS", "GSW"], "NY": ["NY", "NYK"], "SA": ["SA", "SAS"], "NO": ["NO", "NOP"],
            "UTAH": ["UTAH", "UTA"], "WSH": ["WSH", "WAS"]},
    "nhl": {},
    "ncaaf": {},
}
# Which availability feed exists per sport (as of 2026-12-28, see report section 2).
AVAIL_FEED = {
    "nba": "espn_injury_snapshot",      # data/raw/nba_v2/injuries/*.json, tiered (CLA-300)
    "nfl": "espn_injury_top25",         # data/raw/nfl_v4/injuries_current_*.json, 25 newest per team
    "nhl": None,                        # no readable same-day lineup source (DailyFaceoff html.gz 6:18 PM)
    "ncaab": None,                      # no player props on tickets; game lines only
    "ncaaf": None,
    "mlb": "statsapi_probable_pitcher",  # offseason; not on any December ticket
}
SNAP_MAX_AGE_MIN = 180   # CLA-300: tier only informative with snapshot <= 180 min old
KICK_WINDOW_MIN = 15     # (-15, 0] = kick/tipping, <= -15 = live


def et_date(ko_epoch: int) -> str:
    off = 14400 if ko_epoch < DST_END_2026 else 18000
    return datetime.fromtimestamp(ko_epoch - off, tz=timezone.utc).strftime("%Y-%m-%d")


def date_token(d: str) -> str:
    return d[2:4] + MON[int(d[5:7])] + d[8:10]


def uuid7_ms(order_id: str | None) -> int | None:
    if not order_id:
        return None
    h = order_id.split(",")[0].replace("-", "")
    if len(h) < 12:
        return None
    return int(h[:12], 16)


def build_kickoff_index(games: Iterable[dict], sport: str) -> dict[str, int]:
    """games: dicts with ko (epoch s) and ab (two team abbreviations). Mirrors Q4/Q14."""
    var = TEAM_VARIANTS.get(sport, {})
    idx: dict[str, int] = {}
    for g in games:
        ab = g.get("ab") or []
        if len(ab) != 2:
            continue
        tok = date_token(et_date(g["ko"]))
        for a in var.get(ab[0], [ab[0]]):
            for b in var.get(ab[1], [ab[1]]):
                idx[tok + a + b] = g["ko"]
                idx[tok + b + a] = g["ko"]
    return idx


def fuzzy_kickoff(game_code: str, games_by_tok: dict[str, list[dict]]) -> int | None:
    """Unique same-date game whose ESPN abbreviation starts or ends the Kalshi code (Q5)."""
    tok, code = game_code[:7], game_code[7:]
    hits = [g for g in games_by_tok.get(tok, [])
            if any(len(a) > 1 and (code.startswith(a) or code.endswith(a)) for a in g.get("ab", []))]
    return hits[0]["ko"] if len(hits) == 1 else None


def phase(ko: int | None, placed_ms: int | None) -> tuple[str, int | None]:
    if ko is None or placed_ms is None:
        return "unknown", None
    mtt = round((ko - placed_ms / 1000) / 60)
    if mtt > 0:
        return "pre", mtt
    if mtt > -KICK_WINDOW_MIN:
        return "kick", mtt
    return "live", mtt


def nhl_key(display_name: str) -> str:
    w = display_name.split(" ")
    return (w[0][:1] if w and w[0] else "") + re.sub("[^A-Z]", "", "".join(w[1:]).upper())


def ticker_player(mt: str) -> tuple[str | None, str | None]:
    parts = mt.split("-")
    if len(parts) < 3:
        return None, None
    gc, tok = parts[1][7:], re.sub(r"[0-9]+$", "", parts[2])
    for n in (3, 2):
        x = tok[:n]
        if gc.startswith(x) or gc.endswith(x):
            return x, tok[n:]
    return None, None


@dataclass
class SourceStatus:
    schema: str
    ticket_id: str | None
    leg: str
    sport: str
    leg_class: str                      # game_line | prop_yes | prop_no
    ask: float | None
    src_quote_tracked: bool
    src_ask_present: bool
    src_phase: str                      # v4 | box | schedule | none
    kickoff_utc: str | None
    min_to_start: int | None
    phase: str                          # pre | kick | live | unknown
    avail_feed: str | None
    avail_tier: str | None              # NBA tier / NFL status / None
    avail_snap_age_min: int | None
    prev_game_dressed: str | None       # DRESSED_LAST | MISSED_LAST | NO_PRIOR (NHL telemetry)
    flags: list[str] = field(default_factory=list)
    action: str = "TELEMETRY"           # TELEMETRY | SWAP | BLOCK_PHASE | BLOCK_UNKNOWN_PHASE
    coverage_score: int = 0             # count of the 4 sources present (quote, ask, phase, avail)


def classify(leg: dict, kickoff: int | None, kick_src: str, avail: dict | None,
             prev_dressed: str | None) -> SourceStatus:
    sport = leg["sp"]
    cls = "game_line" if leg.get("gl") else ("prop_yes" if leg.get("sd") == "yes" else "prop_no")
    ph, mtt = phase(kickoff, leg.get("oid_ms"))
    tier = (avail or {}).get("tier")
    snap_age = (avail or {}).get("snap_age_min")
    flags: list[str] = []
    action = "TELEMETRY"
    if ph == "unknown":
        flags.append("PHASE_UNKNOWN")
        action = "BLOCK_UNKNOWN_PHASE"           # SX-1b: process control, needs sign-off
    elif ph in ("kick", "live") and not leg.get("live_tag"):
        flags.append("AFTER_START_NO_LIVE_TAG")
        action = "BLOCK_PHASE"                   # SX-1a: process control (not an accuracy edge)
    if leg.get("a") is None:
        flags.append("ASK_MISSING")
    if not leg.get("inv4"):
        flags.append("QUOTE_UNTRACKED")          # telemetry only (section 5.2: null)
    if sport == "nba" and tier in ("OUT", "DOUBTFUL") and snap_age is not None and snap_age <= SNAP_MAX_AGE_MIN:
        flags.append("AVAIL_OUT_DOUBTFUL")
        action = "SWAP" if action == "TELEMETRY" else action   # existing SS-1 (CLA-370)
    if sport == "nba" and snap_age is not None and snap_age > SNAP_MAX_AGE_MIN:
        flags.append("AVAIL_SNAPSHOT_OLD")       # telemetry only
    if sport == "nfl" and tier in ("Out", "Doubtful", "Injured Reserve"):
        flags.append("AVAIL_OUT_DOUBTFUL")
        action = "SWAP" if action == "TELEMETRY" else action
    if AVAIL_FEED.get(sport) is None and cls != "game_line":
        flags.append("NO_AVAIL_FEED")            # NHL props: telemetry; prev_game_dressed is null (5.4)
    cov = sum([bool(leg.get("inv4")), leg.get("a") is not None, ph != "unknown",
               AVAIL_FEED.get(sport) is not None])
    return SourceStatus(
        schema=SCHEMA, ticket_id=leg.get("tk"), leg=f'{leg["mt"]}:{leg.get("sd", "yes")}', sport=sport,
        leg_class=cls, ask=leg.get("a"), src_quote_tracked=bool(leg.get("inv4")),
        src_ask_present=leg.get("a") is not None, src_phase=kick_src if kickoff else "none",
        kickoff_utc=(datetime.fromtimestamp(kickoff, tz=timezone.utc).isoformat() if kickoff else None),
        min_to_start=mtt, phase=ph, avail_feed=AVAIL_FEED.get(sport), avail_tier=tier,
        avail_snap_age_min=snap_age, prev_game_dressed=prev_dressed, flags=flags, action=action,
        coverage_score=cov)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--legs", required=True, help="JSONL of legs (tl3-like fields)")
    ap.add_argument("--kickoffs", required=True, help="JSONL of {k: sport, ko, ab}")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    games: dict[str, list[dict]] = {}
    with open(args.kickoffs) as fh:
        for line in fh:
            g = json.loads(line)
            games.setdefault(g["k"], []).append(g)
    idx = {sp: build_kickoff_index(gs, sp) for sp, gs in games.items()}
    by_tok = {sp: {} for sp in games}
    for sp, gs in games.items():
        for g in gs:
            by_tok[sp].setdefault(date_token(et_date(g["ko"])), []).append(g)
    with open(args.legs) as fh, open(args.out, "w") as out:
        for line in fh:
            leg = json.loads(line)
            sp = leg["sp"]
            key = {"ncaaf": "cfb"}.get(sp, sp)
            ko = idx.get(key, {}).get(leg["g"])
            src = "schedule" if ko else "none"
            if ko is None and sp == "ncaaf":
                ko = fuzzy_kickoff(leg["g"], by_tok.get(key, {}))
                src = "schedule_fuzzy" if ko else "none"
            row = classify(leg, ko, src, leg.get("avail"), leg.get("prev_game_dressed"))
            out.write(json.dumps(asdict(row)) + "\n")


if __name__ == "__main__":
    main()
