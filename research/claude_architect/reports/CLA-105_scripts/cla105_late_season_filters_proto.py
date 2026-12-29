"""CLA-105 late-season leg reliability filters: prototype.

NOT EXECUTED. The parallel runner refused python3, so this file has never been run or
imported. It is the specification of report sections 8 to 11 in code form. It reads no
database, places nothing and is not wired to any production module.

Every threshold below is tagged with the report section that measured it.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from typing import Any, Mapping, Optional, Sequence

# ----------------------------------------------------------------------------- periods

def nfl_period(season: int, week: int, game_type: str) -> str:
    """E = weeks 1-14, L = week 15 to the week before the last, F = last regular-season
    week (18 from 2021, 17 before), P = postseason."""
    if game_type != "REG":
        return "P"
    final_week = 18 if season >= 2021 else 17
    if week == final_week:
        return "F"
    return "L" if week >= 15 else "E"


def wins_bucket(wins_asof: Optional[int]) -> Optional[str]:
    """Regular-season wins before kickoff. hi >= 11, lo <= 6, else mid. Only meaningful in L and F."""
    if wins_asof is None:
        return None
    if wins_asof >= 11:
        return "hi"
    if wins_asof <= 6:
        return "lo"
    return "mid"


def floor_band(rung: float, median_prior8: float) -> Optional[str]:
    """Floor ratio = rung / median of the player's previous 8 games (current or previous
    season, at least 4 games)."""
    if not median_prior8 or median_prior8 <= 0:
        return None
    r = rung / median_prior8
    for cut, name in ((0.35, "a35"), (0.50, "b50"), (0.65, "c65"), (0.80, "d80"), (1.00, "e100")):
        if r <= cut:
            return name
    return None  # rung above the median is not a floor


# ----------------------------------------------------------------------------- constants

WIND_VETO_MPH = 15.0           # report section 4.5
PP = 0.01

# Haircuts in probability points, applied to p_base. Negative = less likely to hit.
# Section numbers refer to the CLA-105 report as written on 2026-12-26 (second pass).
HAIRCUT = {
    "LS1_FINALWK_QB_PASS": -8 * PP,       # section 4.1: 63.6% against 72.8%, 536 rows
    "LS2_LATE_QB_LOWWIN": -10 * PP,       # section 4.2: 62.1% against 72.8%, 735 rows
    "LS3_FINALWK_RB_TOPTEAM": -13 * PP,   # section 4.2: 52.7% against 66.2%, 222 rows
    "LS4_FINALWK_TOPTEAM_QBCHG": -13 * PP,  # section 4.4: 22-30 games per cell, shadow only
    "LS5A_WIND15_PASS": -15 * PP,         # section 4.5: 56.4% against 73.1%, 257 rows
    "LS5B_WIND15_RECV": -5 * PP,          # section 4.5: 77.8% against 83.1%, 652 rows
    "LS8_INDOOR_LATE_CEILING": -3 * PP,   # section 3.2: 90.6% against 93.3%, shadow only
    "LS9_LATE_LOWWIN_RB_CEILING": -3 * PP,  # section 5: 84.9% against 88.5% at 2x, shadow only
    "BWL1_BOWL_DOG_CUSHION": -6 * PP,     # section 6: 13 of 19 at 14 points, shadow only
}
VETO_FLAGS = {"LS1_FINALWK_QB_PASS", "LS2_LATE_QB_LOWWIN", "LS3_FINALWK_RB_TOPTEAM",
              "LS5A_WIND15_PASS"}
SHADOW_ONLY_FLAGS = {"LS4_FINALWK_TOPTEAM_QBCHG", "LS5B_WIND15_RECV", "LS8_INDOOR_LATE_CEILING",
                     "LS9_LATE_LOWWIN_RB_CEILING", "LS10_PLAYOFF_CLOSE_SPREAD",
                     "BWL1_BOWL_DOG_CUSHION", "LS6_POST_RB_CEILING_SAFE", "LS7_POST_QB_PASS_SAFE"}

MIN_P_YES_PROP = 0.90          # house floor for an anchor leg; not changed by this brief
FINALWK_QB_LE50_CAP = 0.93     # section 4.7: 40 of 43 at ratio <= 0.50 in the final week


def min_ceiling_multiple(market: str, period: str) -> float:
    """Smallest NO rung, as a multiple of the prior-8 median, that was a 90% leg (section 5)."""
    if market == "py":
        return 1.5
    if market == "ry":
        return 2.0 if period == "P" else 2.5
    return 2.5                 # rec, recy
NCAAF_BOWL_MIN_CUSHION = {0.80: 14.0, 0.85: 17.0, 0.90: 21.0}   # CLA-062, quoted


@dataclass
class Verdict:
    leg_id: str
    sport: str
    period: Optional[str]
    flags: list = field(default_factory=list)
    veto: bool = False
    p_base: Optional[float] = None
    p_adj: Optional[float] = None
    reasons: list = field(default_factory=list)
    details: dict = field(default_factory=dict)


def _clip(p: float) -> float:
    return max(0.01, min(0.99, p))


# ----------------------------------------------------------------------------- NFL props

def evaluate_nfl_prop(leg: Mapping[str, Any], ctx: Mapping[str, Any]) -> Verdict:
    """leg: {leg_id, market in (py, ry, recy, rec), side yes/no, rung, protected(bool), p_base}
    ctx: {season, week, game_type, team_wins_asof, qb_change(bool|None), qb_starter_confirmed(bool),
          player_active_confirmed(bool), median_prior8, indoor(bool), wind_mph(float|None), position}
    Every ctx field must be known before kickoff."""
    per = nfl_period(ctx["season"], ctx["week"], ctx["game_type"])
    v = Verdict(leg["leg_id"], "nfl", per, p_base=leg.get("p_base"))
    side, mkt = leg["side"], leg["market"]
    wb = wins_bucket(ctx.get("team_wins_asof")) if per in ("L", "F") else None
    band = floor_band(leg["rung"], ctx.get("median_prior8") or 0) if side == "yes" else None
    v.details.update(wins_bucket=wb, floor_band=band, wind_mph=ctx.get("wind_mph"))

    if side == "yes" and not leg.get("protected"):
        v.veto = True
        v.reasons.append("yes_player_prop_without_PROT")   # standing rule, not a CLA-105 finding

    if side == "yes":
        above_half = band in ("c65", "d80", "e100")
        if per == "F" and mkt == "py" and above_half:
            v.flags.append("LS1_FINALWK_QB_PASS")
        if per in ("L", "F") and mkt == "py" and wb == "lo":
            v.flags.append("LS2_LATE_QB_LOWWIN")
        if per == "F" and mkt == "ry" and wb == "hi":
            v.flags.append("LS3_FINALWK_RB_TOPTEAM")
        if per == "F" and wb == "hi" and ctx.get("qb_change") is True and mkt in ("py", "ry"):
            v.flags.append("LS4_FINALWK_TOPTEAM_QBCHG")
        if per == "F" and mkt == "py" and not ctx.get("qb_starter_confirmed"):
            v.veto = True
            v.reasons.append("final_week_qb_starter_unconfirmed")
        if per == "F" and wb == "hi" and not ctx.get("player_active_confirmed"):
            v.veto = True                                  # section 4.6: 20.9% of regulars sat
            v.reasons.append("final_week_rest_unconfirmed")
        outdoor_wind = (not ctx.get("indoor")) and (ctx.get("wind_mph") or 0) >= WIND_VETO_MPH
        if outdoor_wind:                                   # the wind effect holds in every period
            if mkt == "py" and above_half:
                v.flags.append("LS5A_WIND15_PASS")
            elif mkt in ("recy",):
                v.flags.append("LS5B_WIND15_RECV")
        if per == "P" and mkt == "py":
            v.flags.append("LS7_POST_QB_PASS_SAFE")
    else:
        if per == "P" and mkt == "ry":
            v.flags.append("LS6_POST_RB_CEILING_SAFE")
        if per in ("L", "F") and mkt == "ry" and wb == "lo":
            v.flags.append("LS9_LATE_LOWWIN_RB_CEILING")
        med = ctx.get("median_prior8") or 0
        ceil_ratio = (leg["rung"] / med) if med > 0 else None
        v.details["ceil_ratio"] = ceil_ratio
        if ceil_ratio is None or ceil_ratio < min_ceiling_multiple(mkt, per):
            v.veto = True
            v.reasons.append("ceiling_multiple_too_low")

    p = leg.get("p_base")
    if p is not None:
        cut = sum(HAIRCUT.get(f, 0.0) for f in v.flags)
        cut = max(cut, -0.20)                      # stacked haircuts are capped at 20 points
        p = _clip(p + cut)
        if per == "F" and mkt == "py" and side == "yes" and band in ("a35", "b50"):
            p = min(p, FINALWK_QB_LE50_CAP)
        v.p_adj = p
    if any(f in VETO_FLAGS for f in v.flags):
        v.veto = True
        v.reasons.extend(f for f in v.flags if f in VETO_FLAGS)
    if side == "yes" and v.p_adj is not None and v.p_adj < MIN_P_YES_PROP:
        v.veto = True
        v.reasons.append("p_adj_below_0.90")
    return v


# ----------------------------------------------------------------------------- game legs

def evaluate_nfl_game_leg(leg: Mapping[str, Any], ctx: Mapping[str, Any]) -> Verdict:
    """Tail totals and alternate spreads. No period haircut: section 3 found none.
    leg: {leg_id, cls in (total_ceiling, total_floor, fav_ceiling, dog_floor), offset_from_close, p_base}
          dog_floor = the favourite loses by no more than k (class SD in the report)
    ctx: {season, week, game_type, indoor, spread}"""
    per = nfl_period(ctx["season"], ctx["week"], ctx["game_type"])
    v = Verdict(leg["leg_id"], "nfl", per, p_base=leg.get("p_base"), p_adj=leg.get("p_base"))
    if per in ("L", "F", "P") and ctx.get("indoor") and leg["cls"] == "total_ceiling":
        v.flags.append("LS8_INDOOR_LATE_CEILING")
        if v.p_base is not None:
            v.p_adj = _clip(v.p_base + HAIRCUT["LS8_INDOOR_LATE_CEILING"])   # shadow value only
    if per == "P" and abs(ctx.get("spread") or 99) <= 3 and leg["cls"] == "dog_floor":
        v.flags.append("LS10_PLAYOFF_CLOSE_SPREAD")       # section 3.2: log only, no haircut
    return v


def evaluate_ncaaf_game_leg(leg: Mapping[str, Any], ctx: Mapping[str, Any]) -> Verdict:
    """ctx: {is_postseason, is_playoff, qb_status_resolved(bool), hours_to_kickoff, priced_from_mid(bool)}
    leg: {leg_id, cls, cushion_points, target_p, p_base}"""
    v = Verdict(leg["leg_id"], "ncaaf", "BOWL" if ctx.get("is_postseason") else "REG",
                p_base=leg.get("p_base"), p_adj=leg.get("p_base"))
    if not ctx.get("is_postseason") or ctx.get("is_playoff"):
        return v                                   # playoff games are treated as regular season
    if not ctx.get("qb_status_resolved"):
        v.veto = True
        v.reasons.append("bowl_qb_unresolved")     # CLA-062, quoted
    if (ctx.get("hours_to_kickoff") or 0) > 24:
        v.veto = True
        v.reasons.append("bowl_leg_more_than_24h_out")
    need = max((c for t, c in NCAAF_BOWL_MIN_CUSHION.items() if t <= (leg.get("target_p") or 0.8)), default=14.0)
    if (leg.get("cushion_points") or 0) < need:
        v.veto = True
        v.reasons.append(f"bowl_cushion_below_{need:g}")
    if leg["cls"] == "fav_ceiling":                       # underdog-side cushion leg
        v.flags.append("BWL1_BOWL_DOG_CUSHION")
        if v.p_base is not None:
            v.p_adj = _clip(v.p_base + HAIRCUT["BWL1_BOWL_DOG_CUSHION"])
    return v


# ----------------------------------------------------------------------------- selection

def pick_ceiling_leg(candidates: Sequence[Mapping[str, Any]], exposure_usd: Mapping[str, float],
                     cap_usd: float, stake_usd: float) -> Optional[Mapping[str, Any]]:
    """Standing rule: when the safer ceiling rung of a player is at its exposure cap, move to a
    different player. Never step down to a tighter rung of the same player.
    candidates: NO ceiling legs with {leg_id, player_id, market, period, ceil_ratio, p_adj};
    ceil_ratio = rung / median."""
    ok = [c for c in candidates
          if c["ceil_ratio"] >= min_ceiling_multiple(c["market"], c["period"])]   # tighter rungs are never eligible
    ok.sort(key=lambda c: (-(c.get("p_adj") or 0.0), -c["ceil_ratio"]))
    for c in ok:
        if exposure_usd.get(c["leg_id"], 0.0) + stake_usd <= cap_usd:
            return c                                                      # first uncapped leg, any player
    return None                                                           # nothing uncapped: leave the slot empty


def fill_dabble_16(candidates: Sequence[Verdict]) -> Optional[list]:
    """Dabble slips are exactly 16 legs. Vetoed legs are replaced, never relaxed; if fewer than
    16 legs survive, no slip is built."""
    keep = [v for v in candidates if not v.veto]
    keep.sort(key=lambda v: -(v.p_adj or 0.0))
    return keep[:16] if len(keep) >= 16 else None


# ----------------------------------------------------------------------------- shadow log

def shadow_row(v: Verdict, leg: Mapping[str, Any], ctx: Mapping[str, Any], asof_utc: str) -> str:
    row = {
        "schema": "cla105.late_season.v1",
        "asof_utc": asof_utc,
        "leg_id": v.leg_id,
        "venue": leg.get("venue"),                 # kalshi | dabble
        "sport": v.sport,
        "period": v.period,
        "market": leg.get("market") or leg.get("cls"),
        "side": leg.get("side"),
        "rung": leg.get("rung"),
        "protected": bool(leg.get("protected")),
        "ask": leg.get("ask"),
        "mid": leg.get("mid"),
        "p_base": v.p_base,
        "p_adj": v.p_adj,
        "flags": v.flags,
        "veto": v.veto,
        "reasons": v.reasons,
        "ctx": {k: ctx.get(k) for k in ("season", "week", "game_type", "team_wins_asof", "qb_change",
                                        "qb_starter_confirmed", "median_prior8", "indoor", "wind_mph",
                                        "is_postseason", "is_playoff", "hours_to_kickoff")},
        "details": v.details,
        "stake_usd_if_live": leg.get("stake_usd"),
        "result": None,                            # filled by the grader: 1, 0 or "void"
        "actual": None,
    }
    return json.dumps(row, sort_keys=True)


if __name__ == "__main__":
    raise SystemExit("Prototype only. Not executed in CLA-105; see the report.")
