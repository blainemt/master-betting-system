"""CLA-084 prototype: NHL NO Over 9.5 / 10.5 / 11.5 booster candidates.

Research only. NOT EXECUTED in the worker session that wrote it (Python was refused there),
so treat it as a specification in code form until it has been run and tested.
No network, no database, no order or RFQ code. Thresholds are from the CLA-084 report, section 7.
"""
from __future__ import annotations

from typing import Any, Mapping, Optional, Sequence

SPEC_VERSION = "cla084-v1"

# Tercile cut points from all games through 2026-12-22 (report 7.1). Refit each July.
CUTS = {"sc10_hi": 6.45, "sc10_lo": 5.95, "gq_hi": 0.2051, "gq_lo": 0.1970, "gsax_lo": 0.0}
LG_GA_PER_SHOT = 0.1003  # half the training mean of gq

# Calibrated NO-side probability and Wilson lower bound by (tier, rung) (report 7.3).
P_CAL = {("ELIGIBLE", 9.5): 0.930, ("ELIGIBLE", 10.5): 0.958, ("ELIGIBLE", 11.5): 0.988,
         ("DEMOTED", 9.5): 0.917, ("DEMOTED", 10.5): 0.938, ("DEMOTED", 11.5): 0.980}
P_LB = {("ELIGIBLE", 9.5): 0.919, ("ELIGIBLE", 10.5): 0.948, ("ELIGIBLE", 11.5): 0.979,
        ("DEMOTED", 9.5): 0.881, ("DEMOTED", 10.5): 0.894, ("DEMOTED", 11.5): 0.954}
ASK_MAX = {9.5: 0.93, 10.5: 0.95, 11.5: 0.98}
ASK_MIN = {9.5: 0.88, 10.5: 0.91, 11.5: 0.95}
MAX_SPREAD = 0.04
GAME_STAKE_CAP_USD = 15.0
GAME_TICKET_CAP = 2
MAX_NHL_BOOSTERS_PER_TICKET = 4


def team_last10(totals: Sequence[float]) -> Optional[float]:
    """Mean game total of a team's last 10 games this season (oldest first), else None."""
    return sum(totals[-10:]) / 10.0 if len(totals) >= 10 else None


def sc10(home_totals: Sequence[float], away_totals: Sequence[float]) -> Optional[float]:
    h, a = team_last10(home_totals), team_last10(away_totals)
    return None if h is None or a is None else (h + a) / 2.0


def goalie_q(ga_before: float, sa_before: float) -> float:
    """Shrunk goals against per shot from all of the goalie's earlier games."""
    return (ga_before + 600.0 * LG_GA_PER_SHOT) / (sa_before + 600.0)


def gsax_prior(xg: Optional[float], goals: Optional[float], unblocked: Optional[float]) -> float:
    """Prior-season goals saved above expected per unblocked shot, shrunk; 0 when no prior season."""
    if xg is None or goals is None or unblocked is None:
        return 0.0
    return (xg - goals) / (unblocked + 4200.0)


def flags(sc10_v: Optional[float], gq: Optional[float], gsax: Optional[float], early: bool) -> dict:
    r1 = sc10_v is not None and sc10_v >= CUTS["sc10_hi"]
    r2 = gq is not None and gq >= CUTS["gq_hi"]
    r3 = gsax is not None and gsax < CUTS["gsax_lo"]
    return {"R1": r1, "R2": r2, "R3": r3, "R4": bool(early), "n_red": int(r1) + int(r2) + int(r3)}


def tier(f: Mapping[str, Any], sc10_v: Optional[float], gq: Optional[float]) -> str:
    if f["R4"] or f["n_red"] >= 2:
        return "DEMOTED"
    if (f["n_red"] == 0 and sc10_v is not None and sc10_v < CUTS["sc10_lo"]
            and gq is not None and gq < CUTS["gq_lo"]):
        return "A"
    return "ELIGIBLE"


def evaluate(game: Mapping[str, Any], quote: Mapping[str, Any], rung: float,
             minutes_to_start: float, fresh: bool) -> dict:
    """Gate one (game, rung). game needs: sc10, gq, gsax, early, away_status, home_status."""
    reasons = []
    if rung not in ASK_MAX:
        reasons.append("H1_rung_below_9.5")
    if minutes_to_start < 5:
        reasons.append("H2_not_pregame")
    confirmed = game.get("away_status") == "CONFIRMED" and game.get("home_status") == "CONFIRMED"
    if not confirmed or minutes_to_start > 90:
        reasons.append("H3_goalies_bp85")
    if not fresh:
        reasons.append("H8_stale_features")
    f = flags(game.get("sc10"), game.get("gq"), game.get("gsax"), bool(game.get("early")))
    t = tier(f, game.get("sc10"), game.get("gq"))
    key = ("DEMOTED" if t == "DEMOTED" else "ELIGIBLE", rung)
    p, lb = P_CAL.get(key), P_LB.get(key)
    if lb is None or lb < 0.90:
        reasons.append("H7_lower_bound_below_90")
    ask, bid = quote.get("ask"), quote.get("bid")
    if ask is None or rung not in ASK_MAX:
        reasons.append("H5_no_quote")
    else:
        if ask > ASK_MAX[rung] or (bid is not None and ask - bid > MAX_SPREAD):
            reasons.append("H5_ask_or_spread")
        if ask < ASK_MIN[rung]:
            reasons.append("H6_market_disagrees")
    return {
        "spec_version": SPEC_VERSION, "rung": rung, "tier": t, "flags": f,
        "p_cal": p, "p_lb": lb,
        "hit_minus_ask": None if (p is None or ask is None) else round(p - ask, 4),
        "status": "READY" if not reasons else "BLOCKED", "veto_reasons": reasons,
    }


def rank_key(c: Mapping[str, Any]) -> tuple:
    """Tier A first, then larger p_cal - ask, then lower ask."""
    return (0 if c.get("tier") == "A" else 1, -(c.get("hit_minus_ask") or -1.0), c.get("ask") or 1.0)


def pick_for_ticket(cands: Sequence[Mapping[str, Any]], ticket_games: Sequence[str],
                    exposure: Mapping[str, Mapping[str, float]], stake_usd: float) -> list:
    """Choose boosters for one ticket.

    cands: READY rows (each with game_id), any order. ticket_games: game ids already on the
    ticket from any other leg. exposure: {game_id: {"stake": usd, "tickets": n}} for the slate.
    A capped game is skipped for a different game; the rung is never lowered.
    """
    out, used = [], set(ticket_games)
    limit = 2 if stake_usd > 10 else MAX_NHL_BOOSTERS_PER_TICKET
    for c in sorted(cands, key=rank_key):
        g = c["game_id"]
        e = exposure.get(g, {"stake": 0.0, "tickets": 0})
        if g in used:
            continue
        if e.get("tickets", 0) >= GAME_TICKET_CAP or e.get("stake", 0.0) + stake_usd > GAME_STAKE_CAP_USD:
            continue
        out.append(c)
        used.add(g)
        if len(out) >= limit:
            break
    return out
