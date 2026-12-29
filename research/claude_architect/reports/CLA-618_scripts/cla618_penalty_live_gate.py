#!/usr/bin/env python3
"""CLA-618 shadow gate: penalty-drawing rate x sharp steam x injury news x live state.

PROTOTYPE, NOT EXECUTED (python3 needed approval in the research runner on 2026-12-28).
Research and shadow only. This module never places orders, never sends or accepts RFQs,
never opens SQLite files, and never changes a leg probability. Its only output is one
JSONL shadow row per leg evaluation (schema cla618.pen_live.leg.v1).

The rule order follows CLA-618 section 5:
  1. price anchor  p = min(model_p, kalshi_mid); quote width must be <= 5c
  2. injury news   material Out under 20 min old -> HOLD_REQUOTE
  3. sharp steam   stale 5M snapshot (> 10 min) -> re-pull; move >= 2 pp against -> REQUOTE
  4. penalty index tags only (PP_INDEX_HIGH / LOW, LINEUP_DRAW_DROP); never shifts p
  5. live state    only if Blaine has approved in-game legs; LIVE_STALE and PP tags only
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any, Iterable

SCHEMA = "cla618.pen_live.leg.v1"

# Thresholds (fixed in advance; see report section 4)
MAX_WIDTH = 0.05            # CLA-125 quote-width trap
STEAM_FRESH_MIN = 10.0      # 5M snapshot age
STEAM_REQUOTE_PP = 2.0      # CLA-113: moves of 2 pp+ pass through about one for one
INJURY_HOLD_MIN = 20.0      # CLA-114: Kalshi props reprice 10-20 min after an ESPN Out
INJURY_MIN_TOI_MIN = 15.0   # NHL: a "material" skater averages 15+ min
PP_INDEX_HIGH = 1.08        # CLA-244 PP_CHANCES_HIGH cut (index = xo_team / league rolling mean)
PP_INDEX_LOW = 0.92
LINEUP_DROP = -0.15         # expected draws per game lost from the dressed lineup
LIVE_STATE_MAX_AGE_S = 120
PERIOD3_REVERSION = -0.16   # T5: third-period chance differential per unit of P1-P2 differential


@dataclass
class ShadowRow:
    schema: str
    leg_id: str
    ticker: str
    side: str
    sport: str
    leg_class: str
    ts_utc: str
    kalshi_mid: float | None
    kalshi_ask: float | None
    quote_width: float | None
    p_leg: float | None
    team_pp_index: float | None = None
    opp_pp_index: float | None = None
    pp_tailwind: float | None = None
    pp_bucket: str = "MISSING"
    lineup_draw_delta: float | None = None
    lineup_tag: str = "NONE"
    steam_pp_against: float | None = None
    steam_fresh: bool = False
    injury_requote_pending: bool = False
    live_tag: str = "PREGAME"
    live_pp_state: str | None = None
    live_chdiff_so_far: float | None = None
    live_expected_rest_chdiff: float | None = None
    action: str = "PASS"
    reasons: list[str] = field(default_factory=list)
    # appended at grading time
    outcome: int | None = None
    realised_own_chances: int | None = None
    miss_cause: str | None = None


def _parse_ts(s: str | None) -> datetime | None:
    if not s:
        return None
    s = s.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _age_min(stamp: str | None, now: datetime) -> float | None:
    dt = _parse_ts(stamp)
    return None if dt is None else (now - dt).total_seconds() / 60.0


def pp_index(state: dict, team: str, opp: str) -> float | None:
    """Expected own chances / rolling league mean, CLA-244 stage B form.

    state = CLA-244 state file: {"lo_r": float, "T": {team: {"n", "dr", "tk"}}}; dr/tk are season counts.
    Shrink each team's per-game draw and opponent take rate toward the league mean with 10 games of prior.
    """
    T = state.get("T", {})
    lo = state.get("lo_r")
    a, b = T.get(team), T.get(opp)
    if not lo or a is None or b is None or a.get("n", 0) < 8 or b.get("n", 0) < 8:
        return None
    k = 10.0
    dr = (a["dr"] + k * lo) / (a["n"] + k)
    tk = (b["tk"] + k * lo) / (b["n"] + k)
    xo = dr * tk / lo
    return xo / lo


def lineup_draw_delta(dressed: Iterable[dict], recent_ld: list[float]) -> float | None:
    """dressed: skaters with dr60 (per 60), ptoi (prior seconds), n (prior games). recent_ld: last <=10 team values."""
    ld = 0.0
    for s in dressed:
        if s.get("n", 0) >= 5 and s.get("dr60") is not None and s.get("ptoi"):
            ld += s["dr60"] * (s["ptoi"] / s["n"]) / 3600.0
    if len(recent_ld) < 5:
        return None
    return ld - sum(recent_ld[-10:]) / len(recent_ld[-10:])


def leg_direction(leg: dict) -> int:
    """+1 if more own-team power plays help the leg, -1 if they hurt, 0 if unrelated.

    YES player floors / breakouts on the team: +1. NO player ceilings: -1.
    Over totals: +1 (either team's PP). Under totals (NO Over): -1. Spreads: +1 for the covering side's PP.
    """
    cls, side = leg.get("leg_class"), leg.get("side", "yes")
    if cls in ("prot_floor", "right_tail", "player_floor"):
        return 1 if side == "yes" else -1
    if cls == "tail_total":
        return 1 if side == "yes" else -1
    if cls == "spread":
        return 1 if side == "yes" else -1
    return 0


def live_pp_state(penalties: list[dict], goals: list[dict], el: float) -> str:
    """penalties: {t, sd ('h'/'a' committing), dur (min), u (chance units), c (coincidental)}. Returns 'h','a','n'."""
    def active(sd: str, pp_side: str) -> bool:
        for p in penalties:
            if p.get("c") or not p.get("u") or p["sd"] != sd or p["t"] > el:
                continue
            if el >= p["t"] + 60 * p["dur"]:
                continue
            if p["dur"] == 2 and any(g["s"] == pp_side and p["t"] < g["t"] <= el for g in goals):
                continue
            return True
        return False
    h, a = active("a", "h"), active("h", "a")
    return "h" if h and not a else "a" if a and not h else "n"


def evaluate(leg: dict, ctx: dict, now: datetime) -> ShadowRow:
    mid, ask, bid = leg.get("mid"), leg.get("ask"), leg.get("bid")
    if mid is None and ask is not None and bid is not None:
        mid = (ask + bid) / 2
    width = (ask - bid) if ask is not None and bid is not None else None
    model_p = leg.get("model_p")
    p = min(x for x in (model_p, mid) if x is not None) if (model_p is not None or mid is not None) else None
    row = ShadowRow(SCHEMA, leg.get("leg_id", leg.get("ticker", "")), leg.get("ticker", ""), leg.get("side", "yes"),
                    leg.get("sport", "nhl"), leg.get("leg_class", "other"), now.isoformat(), mid, ask, width, p)
    if width is not None and width > MAX_WIDTH + 1e-9:
        row.reasons.append("WIDE_QUOTE")

    # 2. injury news
    for ev in ctx.get("injuries", []):
        if ev.get("team") in (leg.get("team"), leg.get("opp")) and ev.get("status") == "Out" \
                and (ev.get("avg_toi_min") or 0) >= INJURY_MIN_TOI_MIN:
            age = _age_min(ev.get("stamp_utc"), now)
            if age is not None and age < INJURY_HOLD_MIN:
                row.injury_requote_pending = True
                row.action = "HOLD_REQUOTE"
                row.reasons.append(f"INJURY_OUT_{age:.0f}MIN")

    # 3. sharp steam (5M feed); p_open / p_now are leg-side probabilities after line conversion
    st = ctx.get("steam", {}).get(row.ticker)
    if st:
        age = _age_min(st.get("fetched_at_utc"), now)
        row.steam_fresh = age is not None and age <= STEAM_FRESH_MIN
        if not row.steam_fresh:
            row.reasons.append("STEAM_STALE_REPULL")
        elif st.get("p_open") is not None and st.get("p_now") is not None:
            row.steam_pp_against = 100.0 * (st["p_open"] - st["p_now"])
            if row.steam_pp_against >= STEAM_REQUOTE_PP and row.action == "PASS":
                row.action = "REQUOTE"
                row.reasons.append("STEAM_AGAINST")

    # 4. penalty-drawing index: tags only
    state = ctx.get("pp_state")
    if state and leg.get("team") and leg.get("opp"):
        ti, oi = pp_index(state, leg["team"], leg["opp"]), pp_index(state, leg["opp"], leg["team"])
        row.team_pp_index, row.opp_pp_index = ti, oi
        d = leg_direction(leg)
        if ti is not None and d != 0:
            own = ti if row.leg_class != "tail_total" else (ti + (oi or 1.0)) / 2
            row.pp_tailwind = d * (own - 1.0)
            row.pp_bucket = "HIGH" if own >= PP_INDEX_HIGH else "LOW" if own <= PP_INDEX_LOW else "MID"
        snap = state.get("asof")
        if snap and leg.get("slate_date") and snap >= leg["slate_date"]:
            row.pp_bucket = "STALE"
            row.reasons.append("PP_STATE_NOT_BEFORE_SLATE")
    lu = ctx.get("lineup", {}).get(leg.get("team"))
    if lu:
        row.lineup_draw_delta = lineup_draw_delta(lu.get("dressed", []), lu.get("recent_ld", []))
        if row.lineup_draw_delta is not None and row.lineup_draw_delta <= LINEUP_DROP:
            row.lineup_tag = "LINEUP_DRAW_DROP"

    # 5. live state (tags only; LIVE_LEG_STATUS.md keeps every live leg UNMODELED)
    live = ctx.get("live", {}).get(leg.get("event_id"))
    if live:
        stale = (live.get("last_play_age_s") or 0) > LIVE_STATE_MAX_AGE_S or live.get("score_mismatch_sb_vs_pbp")
        if stale:
            row.live_tag = "LIVE_STALE"
        else:
            el = 3600 - float(live.get("sec_remaining", 3600))
            row.live_pp_state = live_pp_state(live.get("penalties", []), live.get("goals", []), el)
            chh = sum(p["u"] for p in live.get("penalties", []) if not p.get("c") and p["sd"] == "a" and p["t"] <= el)
            cha = sum(p["u"] for p in live.get("penalties", []) if not p.get("c") and p["sd"] == "h" and p["t"] <= el)
            sign = 1 if leg.get("is_home") else -1
            row.live_chdiff_so_far = sign * (chh - cha)
            if el >= 2400:
                row.live_expected_rest_chdiff = PERIOD3_REVERSION * row.live_chdiff_so_far
            row.live_tag = "LIVE_PP_FOR" if row.live_pp_state == ("h" if leg.get("is_home") else "a") else \
                "LIVE_PP_AGAINST" if row.live_pp_state in ("h", "a") else "LIVE_EVEN"
        if row.action == "PASS":
            row.action = "SHADOW_TAG_ONLY"

    if row.action == "PASS" and row.reasons == []:
        row.reasons.append("NO_PENALTY_ACTION")
    return row


def grade(row: dict, outcome: int, realised_own_chances: int | None) -> dict:
    row["outcome"] = outcome
    row["realised_own_chances"] = realised_own_chances
    if outcome == 0 and realised_own_chances is not None:
        hurts = (row.get("pp_tailwind") or 0) < 0 or row.get("side") == "no"
        row["miss_cause"] = "pp_chance_game" if hurts and realised_own_chances >= 4 else "other"
    return row


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pool", required=True, help="JSON list of legs or {'legs': [...]}")
    ap.add_argument("--context", required=True, help="JSON with pp_state, injuries, steam, lineup, live")
    ap.add_argument("--out", required=True, help="shadow JSONL path under research/claude_architect/reports/")
    ap.add_argument("--now", default=None, help="ISO UTC timestamp for replay")
    a = ap.parse_args(argv)
    if "/research/claude_architect/reports/" not in a.out:
        print("refusing: shadow output must live under research/claude_architect/reports/", file=sys.stderr)
        return 2
    pool = json.load(open(a.pool))
    legs = pool.get("legs", pool) if isinstance(pool, dict) else pool
    ctx = json.load(open(a.context))
    now = _parse_ts(a.now) or datetime.now(timezone.utc)
    with open(a.out, "a") as fh:
        for leg in legs:
            if isinstance(leg, str):
                leg = {"ticker": leg}
            if leg.get("sport", "nhl") not in ("nhl", "nba", "nfl", "ncaab", "ncaaf", "mlb"):
                continue
            fh.write(json.dumps(asdict(evaluate(leg, ctx, now))) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
