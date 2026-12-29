"""CLA-601 prototype: NFL receiver-role x live sharp-market / injury-news / in-game gate.

RESEARCH PROTOTYPE - NOT EXECUTED (python3 was refused in the runner that wrote it).
Shadow-only: it never places, cancels or re-prices anything and never touches a
database. It reads a candidate pool (list of legs) plus already-fetched context dicts and
writes one shadow row per NFL receiving leg in schema ``cla601.nfl11_live.v1``.

Rules (see report section 6):
  R0 staleness        -> HOLD if Kalshi quote, sharp line or injury snapshot is stale
  R1 unresolved Q     -> HOLD if a >=8%-share teammate is Questionable and the T-90
                         inactives list is not out yet
  R2 starter alarm    -> REQUOTE if the team's implied total fell >= 2.5 since the open or
                         the expected QB changed
  R3 steam vs leg     -> REQUOTE if |ITT move since pool build| >= 1.5
  R4 fresh-vacancy tag-> TAG only (WR NO ceiling with fresh vacated share >= 0.05);
                         ranking tie-break, never a probability shift
  R5 role tags        -> TAG only (deep / part-time / low relative catch rate)
  R6 live state       -> for in-game legs only: halftime-state probability from the
                         frozen 2026 weeks <= 11 table, shrunk to the pregame probability
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

SCHEMA = "cla601.nfl11_live.v1"

# Thresholds (pre-registered; do not tune on forward data)
KALSHI_QUOTE_MAX_AGE_S = 60
SHARP_LINE_MAX_AGE_MIN = 20          # Pinnacle market_last_update age (CLA-591: 2 of 1,674 > 20)
INJURY_SNAPSHOT_MAX_AGE_MIN = 120    # matches BP-85 LATE_NEWS_MAX_REPORT_AGE_MIN
TEAMMATE_SHARE_MIN = 0.08            # CLA-081 vacancy definition
FRESH_VAC_TAG_MIN = 0.05
STARTER_ALARM_ITT_DROP = 2.5         # CLA-591: 22 of 32 drops >= 2.5 were starter changes
STEAM_REQUOTE_ITT = 1.5
FRESH_VAC_ITT_DROP = 1.0             # R4b: ITT fall since T-40h (CLA-601 section 4.2b)
HALFTIME_SHRINK_N = 20

# Role cuts per season from earlier seasons only (CLA-227 thresholds_wf.jsonl, season 2027 row
# applies to the 2026-27 slate; fill from that file at load time).
ROLE_CUTS: Dict[str, Dict[str, float]] = {}

RUNGS = {"rec": [2, 3, 4, 5, 6, 8, 10], "recy": [15, 25, 40, 50, 75, 100, 125]}


@dataclass
class ShadowRow:
    schema: str
    ts_utc: str
    ticker: str
    side: str
    player_id: Optional[str]
    team: Optional[str]
    pos: Optional[str]
    market: Optional[str]
    rung: Optional[float]
    mid: Optional[float]
    ask: Optional[float]
    quote_age_s: Optional[float]
    sharp_age_min: Optional[float]
    injury_age_min: Optional[float]
    itt_open: Optional[float]
    itt_now: Optional[float]
    itt_at_pool: Optional[float]
    itt_move_open: Optional[float]
    itt_move_pool: Optional[float]
    qb_changed: Optional[bool]
    vac_fresh: float
    vac_old: float
    vac_questionable: float
    inactives_out: bool
    role_deep: Optional[bool]
    role_part: Optional[bool]
    role_lowrel: Optional[bool]
    in_game: bool
    x1: Optional[float] = None
    x1_frac: Optional[float] = None
    ht_margin: Optional[int] = None
    p_live: Optional[float] = None
    itt_t40h: Optional[float] = None
    itt_move_t40h: Optional[float] = None
    action: str = "PASS"           # PASS | TAG | REQUOTE | HOLD
    reasons: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)


def _age_min(now: datetime, iso: Optional[str]) -> Optional[float]:
    if not iso:
        return None
    t = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return (now - t).total_seconds() / 60.0


def implied_team_total(total: float, home_spread_oddsapi: float, is_home: bool) -> float:
    """Odds API home spread is negative for a home favourite (opposite of nflverse)."""
    sg = 1.0 if is_home else -1.0
    return total / 2.0 - sg * home_spread_oddsapi / 2.0


def vacancy(team_l4_shares: Dict[str, float], played_last: Dict[str, bool],
            status: Dict[str, str], player_id: str) -> Dict[str, float]:
    """Vacated target share from teammates with >= 8% last-4 share.

    status values: ACTIVE, OUT, DOUBTFUL, QUESTIONABLE, INACTIVE (from the T-90 list).
    OUT / DOUBTFUL / INACTIVE count as absent. QUESTIONABLE is unresolved.
    """
    fresh = old = q = 0.0
    for pid, sh in team_l4_shares.items():
        if pid == player_id or sh < TEAMMATE_SHARE_MIN:
            continue
        st = (status.get(pid) or "ACTIVE").upper()
        if st in ("OUT", "DOUBTFUL", "INACTIVE"):
            if played_last.get(pid, False):
                fresh += sh
            else:
                old += sh
        elif st == "QUESTIONABLE":
            q += sh
    return {"vac_fresh": fresh, "vac_old": old, "vac_questionable": q}


def halftime_prob(leg: Dict[str, Any], table: Dict[str, Dict[str, float]]) -> Optional[float]:
    """Frozen halftime-state lookup (a6_live_half.json train table), shrunk to pregame p."""
    mk, i = leg.get("market"), leg.get("rung_index")
    x1 = leg.get("x1")
    if mk not in RUNGS or i is None or x1 is None:
        return None
    f = x1 / RUNGS[mk][i]
    fb = ("f100" if f >= 1 else "f75" if f >= 0.75 else "f50" if f >= 0.5
          else "f25" if f >= 0.25 else "f01" if f > 0 else "f0")
    cell = table.get(f"{leg['cls']}_{fb}")
    p = leg["p_pre"]
    if not cell:
        return p
    n, h = cell["n"], cell["h"]
    return (n * h + HALFTIME_SHRINK_N * p) / (n + HALFTIME_SHRINK_N)


def evaluate_leg(leg: Dict[str, Any], ctx: Dict[str, Any], now: Optional[datetime] = None,
                 half_table: Optional[Dict[str, Dict[str, float]]] = None) -> ShadowRow:
    now = now or datetime.now(timezone.utc)
    team = ctx.get("team", {})
    vac = vacancy(team.get("l4_shares", {}), team.get("played_last", {}),
                  team.get("status", {}), leg.get("player_id") or "")
    itt_open, itt_now, itt_pool = ctx.get("itt_open"), ctx.get("itt_now"), ctx.get("itt_at_pool")
    itt_t40h = ctx.get("itt_t40h")
    mv_open = None if itt_open is None or itt_now is None else itt_now - itt_open
    mv_t40h = None if itt_t40h is None or itt_now is None else itt_now - itt_t40h
    mv_pool = None if itt_pool is None or itt_now is None else itt_now - itt_pool
    cuts = ROLE_CUTS.get(leg.get("pos") or "", {})
    tw = leg.get("twins") or {}

    def ge(a, b):
        return None if a is None or b is None else a >= b

    def lt(a, b):
        return None if a is None or b is None else a < b

    row = ShadowRow(
        schema=SCHEMA, ts_utc=now.isoformat(), ticker=leg["ticker"], side=leg.get("side", "yes"),
        player_id=leg.get("player_id"), team=leg.get("team"), pos=leg.get("pos"),
        market=leg.get("market"), rung=leg.get("rung"), mid=leg.get("mid"), ask=leg.get("ask"),
        quote_age_s=leg.get("quote_age_s"),
        sharp_age_min=_age_min(now, ctx.get("pinnacle_last_update")),
        injury_age_min=_age_min(now, ctx.get("injury_reported_at")),
        itt_open=itt_open, itt_now=itt_now, itt_at_pool=itt_pool,
        itt_move_open=mv_open, itt_move_pool=mv_pool, qb_changed=ctx.get("qb_changed"),
        vac_fresh=vac["vac_fresh"], vac_old=vac["vac_old"], vac_questionable=vac["vac_questionable"],
        inactives_out=bool(team.get("inactives_out")),
        role_deep=ge(tw.get("adot"), cuts.get("adot_p67")),
        role_part=lt(tw.get("snsh"), cuts.get("snsh_p10")),
        role_lowrel=lt(tw.get("crel"), cuts.get("crel_p10")),
        in_game=bool(leg.get("in_game")),
    )

    row.itt_t40h, row.itt_move_t40h = itt_t40h, mv_t40h
    hold, requote = [], []
    # R0 staleness (fail closed)
    if row.quote_age_s is None or row.quote_age_s > KALSHI_QUOTE_MAX_AGE_S:
        hold.append("R0_kalshi_quote_stale")
    if row.sharp_age_min is None or row.sharp_age_min > SHARP_LINE_MAX_AGE_MIN:
        hold.append("R0_sharp_line_stale")
    if not row.in_game and (row.injury_age_min is None or row.injury_age_min > INJURY_SNAPSHOT_MAX_AGE_MIN):
        hold.append("R0_injury_snapshot_stale")
    # R1 unresolved Questionable teammate before inactives
    if not row.in_game and row.vac_questionable >= TEAMMATE_SHARE_MIN and not row.inactives_out:
        hold.append("R1_questionable_teammate_unresolved")
    # R2 starter alarm
    if (mv_open is not None and mv_open <= -STARTER_ALARM_ITT_DROP) or row.qb_changed:
        requote.append("R2_starter_alarm")
    # R3 steam since pool build
    if mv_pool is not None and abs(mv_pool) >= STEAM_REQUOTE_ITT:
        requote.append("R3_steam_since_pool")
    # R4 / R5 tags (never a probability shift)
    is_no_ceiling = row.side == "no" and leg.get("market") in ("rec", "recy")
    if is_no_ceiling and row.pos == "WR" and row.vac_fresh >= FRESH_VAC_TAG_MIN:
        row.tags.append("NFL11_FRESH_VAC_WR_NO")
    if is_no_ceiling and row.vac_fresh > 0 and mv_t40h is not None and mv_t40h <= -FRESH_VAC_ITT_DROP:
        row.tags.append("NFL11_FRESH_VAC_ITT_DROP")
    if is_no_ceiling and row.role_deep:
        row.tags.append("NFL11_DEEP_NO")
    if is_no_ceiling and row.role_part:
        row.tags.append("NFL11_PART_NO")
    if is_no_ceiling and row.role_lowrel:
        row.tags.append("NFL11_LOWREL_NO")
    # R6 live state (in-game legs only)
    if row.in_game and half_table is not None:
        row.x1 = leg.get("x1")
        row.ht_margin = leg.get("ht_margin")
        if row.x1 is not None and leg.get("market") in RUNGS and leg.get("rung_index") is not None:
            row.x1_frac = row.x1 / RUNGS[leg["market"]][leg["rung_index"]]
        row.p_live = halftime_prob(leg, half_table)

    if hold:
        row.action, row.reasons = "HOLD", hold + requote
    elif requote:
        row.action, row.reasons = "REQUOTE", requote
    elif row.tags:
        row.action = "TAG"
    return row


def tie_break_key(row: ShadowRow) -> tuple:
    """Rank candidates by mid first (mid is the leg probability); tags only break exact ties."""
    return (-(row.mid or 0.0), len(row.tags))


def run(pool: List[Dict[str, Any]], ctx_by_game: Dict[str, Dict[str, Any]],
        out_path: str, half_table: Optional[Dict[str, Dict[str, float]]] = None) -> int:
    n = 0
    with open(out_path, "a", encoding="utf-8") as fh:
        for leg in pool:
            if not str(leg.get("ticker", "")).startswith(("KXNFLREC", "KXNFLRECYDS")):
                continue
            ctx = ctx_by_game.get(leg.get("game_key", ""), {})
            fh.write(json.dumps(asdict(evaluate_leg(leg, ctx, half_table=half_table))) + "\n")
            n += 1
    return n
