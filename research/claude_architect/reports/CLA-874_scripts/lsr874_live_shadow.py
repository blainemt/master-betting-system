#!/usr/bin/env python3
"""lsr874_v1: live / sharp-market shadow layer on top of CLA-812 `lsr812_v1`.

SHADOW ONLY. This module never gates, never places, never sends an RFQ and does
no network or database I/O. It is pure stdlib and side-effect free (inputs are
never mutated). UNEXECUTED: python3 was refused in the CLA-874 runner, so this
port and its tests were desk-checked only. Run `test_lsr874_live_shadow.py`
before trusting any row it prints.

Input leg (dict) fields read: ticker, series, side, sport, kind, leg_type,
game_key, player, protected, side_ask, side_bid, best_p, prob_source, start_utc,
start_source, phase, quote_ts, odds_fetched_at, injury_status,
injury_fetched_at, and for boosters: family, tail_side, strike, line_now,
line_build, sigma. `prev` is the previous shadow row (or raw leg) of the same
ticker, or None.
"""
from __future__ import annotations

import json
import math
import sys
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

SCHEMA = "cla874.live_lsr.v1"
FLOOR = 0.90
PROT_MIN_ASK = 0.96
WIDTH_BLOCK_C = 5
LEAD_MIN = 10            # minutes
LEAD_HOLD = 720          # minutes (12 h)
QUOTE_MAX_AGE_S = 15
ODDS_MAX_AGE_MIN = 10
INJ_NEAR_LEAD_MIN = 120  # inside this lead the injury fetch must be fresher
INJ_MAX_AGE_NEAR_MIN = 30
INJ_MAX_AGE_FAR_MIN = 120
TRUSTED_START_SOURCES = {"odds_api_commence", "espn_schedule"}
LIVE_SPORTS = {"NBA", "NFL", "NHL", "NCAAF", "MLB"}  # NCAAB stays off Kalshi tickets
# Walk-forward side-offset table, in probability points, on the Normal tail.
# Definition: offset = sum(y - p_normal) / (n + 300) over strictly earlier dates,
# legs with 1.5 <= k <= 2.25. The values below are the table as of 2026-12-30
# (NFL from the 27-season replication nflwf874.jsonl); refresh them walk-forward.
# Only NEGATIVE values enter p_use (via p_model). Positive values are reported in
# the shadow field p_model_side and never raise p_use. Every other key is 0.
SIDE_OFFSET = {
    ("NFL", "total", "up"): -0.0094, ("NFL", "total", "dn"): +0.0150,
    ("NFL", "team_total", "up"): -0.0074, ("NFL", "team_total", "dn"): +0.0102,
    ("NHL", "total", "up"): -0.014, ("NHL", "total", "dn"): +0.009,
    ("NHL", "team_total", "up"): -0.011, ("NHL", "team_total", "dn"): +0.017,
    ("NCAAB", "total", "up"): -0.003, ("NCAAB", "total", "dn"): +0.008,
}
# Minimum distance (sigma) below which a booster gets WARN_MIN_K_SIDE (shadow tag).
MIN_K = {("NFL", "total", "up"): 2.0, ("NFL", "team_total", "up"): 2.0,
         ("NHL", "total", "up"): 2.0, ("NHL", "team_total", "up"): 2.0}
DEFAULT_MIN_K = 1.5
STEAM_SIGMA = 0.15
ANCHOR_WAIT_REREADS = 2
INPLAY_EARLY_FRAC = 0.25
ASK_GAP_WARN = 0.025
MAX_LEGS_PER_GAME = 3
EPS = 1e-9

BOOSTER_FAMILY = {"spread": "margin", "team_total": "team_total",
                  "total": "total", "game_total": "total"}
PROP_KINDS = {"prot_prop", "prop", "player_prop"}
PRICED_SOURCES = {"model", "sharp", "model+sharp"}
OUT_STATUSES = {"out", "doubtful"}
LISTED_STATUSES = {"questionable", "day-to-day", "gtd", "game-time decision", "game time decision"}
SEVERITY = {"PASS": 0, "REQUOTE": 1, "HOLD": 2, "SWAP": 3, "SWITCH_PLAYER": 4, "BLOCK": 5}


def _ts(s: Optional[str]) -> Optional[datetime]:
    if not s:
        return None
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _age(now: datetime, s: Optional[str], unit_s: float) -> Optional[float]:
    t = _ts(s)
    return None if t is None else (now - t).total_seconds() / unit_s


def phi(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def cushion(side: str, strike: float, line_now: float, sigma: float) -> float:
    """Distance from the current line to the strike in sigma; side is the tail (up / dn)."""
    return (strike - line_now) / sigma if side == "up" else (line_now - strike) / sigma


def p_model(sport: str, family: str, side: str, c: float) -> float:
    """Normal tail plus the side offset ONLY when it is negative. This one enters p_use."""
    off = min(0.0, SIDE_OFFSET.get((sport, family, side), 0.0))
    return max(0.5, min(0.995, phi(c) + off))


def p_model_side(sport: str, family: str, side: str, c: float) -> float:
    """Normal tail plus the signed side offset. Shadow field only; never enters p_use."""
    return max(0.5, min(0.995, phi(c) + SIDE_OFFSET.get((sport, family, side), 0.0)))


def series_of(leg: Dict[str, Any]) -> str:
    return str(leg.get("series") or str(leg.get("ticker") or "").split("-")[0])


def is_protected(leg: Dict[str, Any]) -> bool:
    """Series suffix only. A ticker substring test matches the player name Protas."""
    return series_of(leg).endswith("PROT") and leg.get("protected") is True


def _anchor(ask: Optional[float], width_c: Optional[int]) -> bool:
    return ask is not None and width_c is not None and ask >= PROT_MIN_ASK - EPS and width_c < WIDTH_BLOCK_C


def _prev_view(prev: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not prev:
        return {"anchor": False, "mid": None, "inj": None, "waits": 0}
    ask = prev.get("ask_now", prev.get("side_ask"))
    bid = prev.get("bid_now", prev.get("side_bid"))
    w = prev.get("width_c")
    if w is None and ask is not None and bid is not None:
        w = round(100 * (ask - bid))
    mid = prev.get("mid_now")
    if mid is None and ask is not None and bid is not None:
        mid = (ask + bid) / 2
    waits = int(prev.get("wait_rereads") or 0)
    # A leg waiting out a width flicker keeps its anchor standing until the waits run out.
    return {"anchor": _anchor(ask, w) or waits > 0, "mid": mid,
            "inj": prev.get("injury_status"), "waits": waits}


def _swap_target(tside: str, strike: Optional[float], line_now: Optional[float],
                 sigma: Optional[float], k: float) -> Dict[str, Any]:
    """Same-k strike from the current line, only if FARTHER than the current strike."""
    other = {"same_game_strike": None, "action": "OTHER_GAME_BOOSTER", "k": k}
    if strike is None or line_now is None or sigma is None or sigma <= 0:
        return other
    if tside == "up":
        far = math.floor(line_now + k * sigma) + 0.5
        farther = far > strike
    else:
        far = math.ceil(line_now - k * sigma) - 0.5
        farther = far < strike
    return {"same_game_strike": far, "action": "SAME_GAME_FARTHER_STRIKE", "k": k} if farther else other


def evaluate_leg(leg: Dict[str, Any], now_utc: datetime,
                 prev: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    tags: List[str] = []
    verdicts: List[str] = []

    def warn(tag: str) -> None:
        if tag not in tags:
            tags.append(tag)

    def hit(verdict: str, tag: str) -> None:
        verdicts.append(verdict)
        warn(tag)

    sport = str(leg.get("sport") or "").upper()
    side = str(leg.get("side") or "yes").lower()
    kind = leg.get("kind")
    floor = float(leg.get("floor", FLOOR))
    ask, bid = leg.get("side_ask"), leg.get("side_bid")
    two_sided = ask is not None and bid is not None
    width_c = round(100 * (ask - bid)) if two_sided else None
    mid = (ask + bid) / 2 if two_sided else None
    pv = _prev_view(prev)
    if not two_sided:
        hit("BLOCK", "BLOCK_NO_TWO_SIDED_QUOTE")

    # S0 clock: trusted start source, lead recomputed from now, phase recomputed.
    start = _ts(leg.get("start_utc"))
    src = leg.get("start_source")
    lead = None if start is None else (start - now_utc).total_seconds() / 60.0
    if start is None or src not in TRUSTED_START_SOURCES:
        hit("BLOCK", "BLOCK_START_UNVERIFIED")
    live = leg.get("phase") == "live" or (lead is not None and lead <= 0)
    if live:
        hit("BLOCK", "BLOCK_INPLAY")
    elif lead is not None and lead < LEAD_MIN:
        hit("BLOCK", "BLOCK_LEAD_LT_10M")
    elif lead is not None and lead > LEAD_HOLD:
        hit("HOLD", "HOLD_LEAD_GT_12H")

    # L1 sport gate.
    if sport == "NCAAB":
        hit("BLOCK", "BLOCK_NCAAB")
    elif sport not in LIVE_SPORTS:
        hit("BLOCK", "BLOCK_NON_CORE_SPORT")

    # L2 *PROT mandatory on YES props; no player NO ceilings.
    prop = kind in PROP_KINDS or bool(leg.get("player"))
    if prop and side == "no":
        hit("BLOCK", "BLOCK_PLAYER_NO_CEILING")
    if prop and side == "yes" and not is_protected(leg):
        hit("BLOCK", "BLOCK_YES_PROP_NOT_PROT")

    # S1 staleness. None is never healthy.
    q_age = _age(now_utc, leg.get("quote_ts"), 1.0)
    if q_age is None or q_age < 0 or q_age > QUOTE_MAX_AGE_S:
        hit("REQUOTE", "REQUOTE_QUOTE_STALE")
    src_p = str(leg.get("prob_source") or "")
    o_age = _age(now_utc, leg.get("odds_fetched_at"), 60.0)
    if "sharp" in src_p and (o_age is None or o_age < 0 or o_age > ODDS_MAX_AGE_MIN):
        hit("HOLD", "HOLD_ODDS_REFETCH")
    inj_limit = INJ_MAX_AGE_NEAR_MIN if (lead is None or lead <= INJ_NEAR_LEAD_MIN) else INJ_MAX_AGE_FAR_MIN
    i_age = _age(now_utc, leg.get("injury_fetched_at"), 60.0)
    inj_fresh = i_age is not None and 0 <= i_age <= inj_limit
    if prop and not inj_fresh:
        hit("HOLD", "HOLD_INJURY_REFETCH")

    # S2 injury status.
    status = leg.get("injury_status")
    st = str(status or "").strip().lower()
    changed = pv["inj"] is not None and status is not None and pv["inj"] != status
    if prop:
        if st in OUT_STATUSES:
            hit("BLOCK", "BLOCK_INJURY_OUT")
        elif status is None:
            hit("HOLD", "HOLD_INJURY_REFETCH")
        elif st in LISTED_STATUSES or changed:
            if inj_fresh and not changed:
                warn("WARN_STATUS_LISTED")
            else:
                hit("HOLD", "HOLD_INJURY_REFETCH")

    # L3 *PROT price, S3 anchor lost on ask, L6 width (flicker waits, then switch player).
    waits = 0
    if two_sided and prop and side == "yes":
        if ask < PROT_MIN_ASK - EPS:
            if pv["anchor"]:
                warn("ANCHOR_LOST_ASK")
                if pv["mid"] is not None and round(200 * (mid - pv["mid"])) <= -4:
                    warn("STEAM_AGAINST")
                    warn("HOLD_INJURY_REFETCH")
                hit("SWITCH_PLAYER", "SWITCH_PLAYER_NOT_TIGHTER_RUNG")
            else:
                hit("BLOCK", "BLOCK_PROT_ASK_LT_96")
        elif width_c >= WIDTH_BLOCK_C:
            if pv["anchor"]:
                waits = pv["waits"] + 1
                if waits > ANCHOR_WAIT_REREADS:
                    warn("ANCHOR_WIDTH_NOT_REVERTED")
                    hit("SWITCH_PLAYER", "SWITCH_PLAYER_NOT_TIGHTER_RUNG")
                else:
                    hit("REQUOTE", "WAIT_REQUOTE")
            else:
                hit("BLOCK", "BLOCK_WIDTH_GE_5C")
    elif two_sided and width_c >= WIDTH_BLOCK_C:
        hit("BLOCK", "BLOCK_WIDTH_GE_5C")

    # S4 booster: side-aware Normal tail from the current line, steam tag, min distance.
    booster = kind in BOOSTER_FAMILY
    family = leg.get("family") or BOOSTER_FAMILY.get(kind)
    best_p = leg.get("best_p") if src_p in PRICED_SOURCES else None
    c = pm = pms = min_k = None
    off = 0.0  # signed table value; only its negative part is inside pm
    tside = None
    if booster:
        tside = leg.get("tail_side") or ("up" if side == "no" else "dn")
        min_k = MIN_K.get((sport, family, tside), DEFAULT_MIN_K)
        off = SIDE_OFFSET.get((sport, family, tside), 0.0)
        strike, line_now, sigma = leg.get("strike"), leg.get("line_now"), leg.get("sigma")
        if strike is not None and line_now is not None and sigma is not None and sigma > 0:
            c = cushion(tside, strike, line_now, sigma)
            pm = p_model(sport, family, tside, c)
            pms = p_model_side(sport, family, tside, c)
            line_build = leg.get("line_build")
            if line_build is not None and abs(line_now - line_build) / sigma >= STEAM_SIGMA:
                warn("STEAM_REREAD")
            if c < min_k:
                warn("WARN_MIN_K_SIDE")
        else:
            warn("WARN_NO_LINE_NOW")

    # L7 floor on p_use = min(mid, best_p, p_model). No class offset, no width haircut.
    cands = [x for x in (mid, best_p, pm) if x is not None]
    p_use = min(cands) if cands else None
    swap_to = None
    if p_use is not None and p_use < floor:
        if booster:
            hit("SWAP", "SWAP_P_USE_LT_FLOOR")
            swap_to = _swap_target(tside, leg.get("strike"), leg.get("line_now"), leg.get("sigma"),
                                   max(DEFAULT_MIN_K, min_k or DEFAULT_MIN_K))
        else:
            hit("BLOCK", "BLOCK_P_USE_LT_FLOOR")

    # L9 / L10 shadow warnings.
    if best_p is None and pm is None:
        warn("WARN_NO_MODEL_OR_SHARP_P")
    if ask and p_use and math.log(ask / p_use) > ASK_GAP_WARN:
        warn("WARN_ASK_ABOVE_P_USE")

    verdict = max(verdicts, key=lambda v: SEVERITY[v]) if verdicts else "PASS"
    return {
        "schema": SCHEMA, "mode": "shadow", "promotes": False,
        "ticker": leg.get("ticker"), "side": side, "sport": sport, "leg_type": leg.get("leg_type"),
        "game_key": leg.get("game_key"), "player": leg.get("player"),
        "ask_now": ask, "bid_now": bid, "width_c": width_c, "mid_now": mid,
        "best_p_now": best_p, "p_model_now": pm, "side_offset": off, "p_model_side": pms,
        "cushion_now_sigma": c, "min_k": min_k, "p_use": p_use, "floor": floor,
        "lead_min_now": None if lead is None else round(lead, 1), "start_source": src,
        "phase_now": "live" if live else "pregame",
        "quote_age_s": q_age, "odds_age_min": o_age,
        "injury_status": status, "injury_age_min": i_age,
        "was_anchor_prev": pv["anchor"], "verdict": verdict, "swap_to": swap_to, "tags": tags,
        # Extras beyond the report schema, needed to chain re-reads and apply caps:
        "is_anchor_now": bool(prop and side == "yes" and _anchor(ask, width_c)),
        "wait_rereads": waits, "is_booster": booster,
    }


def apply_caps(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Caps by p_use desc: <= 3 legs per game, <= 1 booster per game, 1 leg per player."""
    out = [dict(r, tags=list(r.get("tags") or [])) for r in rows]
    order = sorted((i for i, r in enumerate(out) if r.get("verdict") == "PASS"),
                   key=lambda i: -(out[i].get("p_use") or 0.0))
    per_game: Dict[str, int] = {}
    boost_game: Dict[str, int] = {}
    per_player: Dict[str, int] = {}
    for i in order:
        r = out[i]
        g = r.get("game_key") or "_"
        pl = r.get("player")
        cap = None
        if pl and per_player.get(pl, 0) >= 1:
            cap = "CAP_PLAYER_SWITCH_PLAYER_NOT_RUNG"
        elif per_game.get(g, 0) >= MAX_LEGS_PER_GAME:
            cap = "CAP_GAME_GT_3"
        elif r.get("is_booster") and boost_game.get(g, 0) >= 1:
            cap = "CAP_BOOSTER_PER_GAME"
        if cap:
            r["verdict"] = "CAP"
            r["tags"].append(cap)
            continue
        per_game[g] = per_game.get(g, 0) + 1
        if pl:
            per_player[pl] = 1
        if r.get("is_booster"):
            boost_game[g] = 1
    return out


def rung_feasibility(rows: List[Dict[str, Any]], rung: float, leg_cap: int = 26,
                     floor: float = FLOOR) -> Dict[str, Any]:
    """L0: reachable = 1 / prod(ask) over safest-first PASS legs. Never lowers the floor."""
    passing = sorted((r for r in rows if r.get("verdict") == "PASS"),
                     key=lambda r: -(r.get("p_use") or 0.0))
    used = passing[:leg_cap]
    prod_ask = prod_p = 1.0
    gap = 0.0
    for r in used:
        prod_ask *= r["ask_now"]
        prod_p *= r["p_use"]
        gap += math.log(r["ask_now"] / r["p_use"])
    reach = 1.0 / prod_ask
    return {"schema": "cla874.rung.v1", "mode": "shadow", "rung": rung, "floor": floor,
            "leg_cap": leg_cap, "passing_legs": len(passing), "legs_used": len(used),
            "reachable_mult": round(reach, 2),
            "verdict": "FEASIBLE" if reach >= rung else "RUNG_INFEASIBLE",
            "eff_floor": round(reach * prod_p, 4), "sum_ask_gap": round(gap, 4)}


def live_wave_ok(elapsed_frac: Optional[float]) -> bool:
    """In-play waves need Blaine's explicit request anyway; never inside the first quarter of a game."""
    return elapsed_frac is not None and elapsed_frac >= INPLAY_EARLY_FRAC


if __name__ == "__main__":
    now = _ts(sys.argv[2]) if len(sys.argv) > 2 else datetime.now(timezone.utc)
    with open(sys.argv[1]) as fh:
        legs = [json.loads(line) for line in fh if line.strip()]
    for row in apply_caps([evaluate_leg(leg, now) for leg in legs]):
        print(json.dumps(row))
