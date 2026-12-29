#!/usr/bin/env python3
"""CLA-698 prototype: placement gate v3 (shadow only; never wired to live code without Blaine's sign-off).

Changes against CLA-675 gate v2 (cla675.gate_leg.v2), each from the CLA-698 walk-forward:
  * Qualifier is the placement MID for every class except *PROT YES (unchanged mid basis; v2 already had it).
  * NCAAB `min(cal_p, mid)` cap is REMOVED from the qualifier: on Dec 3-16 / Dec 17-26 the legs it removes
    hit 93.7% / 93.9% against mids of 93.0 / 93.0 (995 / 442 legs). NCAAB stays BLOCK_SPORT on live Kalshi.
  * *PROT YES keeps the 96c band on the ASK (Dec 26 placed legs: ask >= 96c hit 40/40, 24 of them with a
    mid under 96c). It must ALSO clear the requested floor on the mid.
  * Width cap 5c is kept as a price-quality rule (half-spread cost), not as an accuracy rule: on the mid
    basis it adds +0.06 / +0.21 pp of hit rate (train / test) at a 90% floor.
  * p_leg = mid. Ticket probability = product of p_leg (random one-per-game 16-leg slips: realized / stated
    1.07 train, 1.04 test on mids; 0.86 / 0.81 on asks).
"""
from dataclasses import dataclass, field
from typing import List, Optional
import math

SCHEMA = "cla698.gate_leg.v3"


@dataclass
class Quote:
    ask: float
    bid: float
    t: int


@dataclass
class Leg:
    leg: str                 # ticker:side
    sport: str               # nba nfl nhl ncaab ncaaf mlb
    leg_class: str           # prot_yes_floor | player_no | game_yes | game_no_booster
    tip: int                 # authoritative tip (ESPN/league)
    tip_source: str = "espn"
    screened: bool = True
    t_screen: Optional[int] = None
    m_screen: Optional[float] = None
    cal_p: Optional[float] = None
    news_age_min: Optional[float] = None
    sharp_move_pts: Optional[float] = None
    sharp_update_age_min: Optional[float] = None


CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}


def gate_leg(leg: Leg, q: Quote, now: int, floor: float = 0.90, live_kalshi: bool = True,
             max_width: float = 0.05, min_bid: float = 0.30, prot_band: float = 0.96) -> dict:
    m = (q.ask + q.bid) / 2.0
    width = q.ask - q.bid
    flags: List[str] = []
    quiet = leg.m_screen is not None and abs(m - leg.m_screen) < 0.02
    if leg.sport not in CORE6:
        action = "BLOCK_SPORT"
    elif leg.tip_source not in ("espn", "league"):
        action = "HOLD_TIP"
    elif now >= leg.tip:
        action = "BLOCK_LIVE"
    elif live_kalshi and leg.sport == "ncaab":
        action = "BLOCK_SPORT"
    elif now - q.t > 300:
        action = "HOLD_REQUOTE"
    elif leg.t_screen is not None and now - leg.t_screen > 120 * 60:
        action = "HOLD_RESCREEN"
    elif width > max_width + 1e-9 or q.bid < min_bid - 1e-9:
        action = "DROP_BOOK"
    elif leg.news_age_min is not None and leg.news_age_min <= 20 and quiet:
        action = "HOLD_NEWS"
    elif (leg.sharp_move_pts is not None and leg.sharp_move_pts >= 4 and leg.sharp_update_age_min is not None
          and leg.sharp_update_age_min <= 10 and quiet):
        action = "HOLD_SHARP"
    elif leg.leg_class == "prot_yes_floor" and q.ask < prot_band - 1e-9:
        action = "DROP_PROT_BAND"          # switch player; never step to a tighter rung
    elif m < floor - 1e-9:
        action = "DROP_REQUOTE"
    else:
        action = "KEEP" if leg.screened else "ADD_LATE"
    if leg.m_screen is not None and m - leg.m_screen <= -0.02:
        flags.append("STEAM_AGAINST")
    if q.ask >= floor and m < floor:
        flags.append("ASK_PASSES_MID_FAILS")   # what fast_parlay_placer.py admits today (line 378)
    if leg.sport == "ncaab" and leg.cal_p is not None and min(leg.cal_p, m) < floor <= m:
        flags.append("NCAAB_CALCAP_WOULD_DROP")  # v2 rule, kept as an audit flag only
    return {"schema": SCHEMA, "leg": leg.leg, "sport": leg.sport, "leg_class": leg.leg_class,
            "t_place": now, "ask_place": q.ask, "bid_place": q.bid, "mid_place": round(m, 4),
            "width_place": round(width, 4), "floor": floor, "p_leg": round(m, 4),
            "action": action, "flags": flags}


def gate_ticket(rows: List[dict], stake_usd: float) -> dict:
    keep = [r for r in rows if r["action"] in ("KEEP", "ADD_LATE")]
    blocked = [r for r in rows if r["action"].startswith(("HOLD", "BLOCK"))]
    p_all = math.prod(r["p_leg"] for r in keep) if keep else None
    ask_prod = math.prod(r["ask_place"] for r in keep) if keep else None
    return {"schema": "cla698.gate_ticket.v3", "n_legs": len(keep), "placeable": bool(keep) and not blocked,
            "p_all_mid": None if p_all is None else round(p_all, 5),
            "p_all_ask": None if ask_prod is None else round(ask_prod, 5),
            "exp_miss": round(sum(1 - r["p_leg"] for r in keep), 3),
            "stake_usd": round(stake_usd, 2)}


def dabble_finalize(rows: List[dict]) -> List[dict]:
    keep = sorted([r for r in rows if r["action"] in ("KEEP", "ADD_LATE")], key=lambda r: (-r["p_leg"], r["leg"]))
    if len(keep) < 16:
        raise ValueError("Dabble needs exactly 16 legs; only %d pass the gate. Do not pad." % len(keep))
    return keep[:16]


def _tests():
    now = 1_800_000_000
    base = dict(sport="nba", leg_class="player_no", tip=now + 3 * 3600, t_screen=now - 30 * 60, m_screen=0.93)
    # 1. the placer gap: ask 0.91 / bid 0.87 -> mid 0.89 fails a 0.90 floor, flagged
    r = gate_leg(Leg("A:no", **base), Quote(0.91, 0.87, now - 60), now)
    assert r["action"] == "DROP_REQUOTE" and "ASK_PASSES_MID_FAILS" in r["flags"], r
    # 2. clean 93/92 book keeps, p_leg = mid
    r = gate_leg(Leg("B:no", **base), Quote(0.93, 0.92, now - 60), now)
    assert r["action"] == "KEEP" and abs(r["p_leg"] - 0.925) < 1e-9, r
    # 3. *PROT YES 0.95 ask fails the band even though mid clears the floor
    b2 = dict(base, leg_class="prot_yes_floor")
    r = gate_leg(Leg("C:yes", **b2), Quote(0.95, 0.94, now - 60), now)
    assert r["action"] == "DROP_PROT_BAND", r
    # 4. *PROT YES ask 0.97 / bid 0.92: band passes on the ask, mid 0.945 clears 0.90 -> KEEP
    r = gate_leg(Leg("D:yes", **b2), Quote(0.97, 0.92, now - 60), now)
    assert r["action"] == "KEEP", r
    # 5. NCAAB never on a live Kalshi ticket; on Dabble (live_kalshi=False) the cal cap is audit-only
    b3 = dict(base, sport="ncaab", leg_class="game_no_booster", cal_p=0.88)
    assert gate_leg(Leg("E:no", **b3), Quote(0.95, 0.94, now - 60), now)["action"] == "BLOCK_SPORT"
    r = gate_leg(Leg("E:no", **b3), Quote(0.95, 0.94, now - 60), now, live_kalshi=False)
    assert r["action"] == "KEEP" and "NCAAB_CALCAP_WOULD_DROP" in r["flags"], r
    # 6. started game blocks; stale screen holds; stale quote holds; wide book drops
    assert gate_leg(Leg("F:no", **dict(base, tip=now - 1)), Quote(0.95, 0.94, now), now)["action"] == "BLOCK_LIVE"
    assert gate_leg(Leg("G:no", **dict(base, t_screen=now - 3 * 3600)), Quote(0.95, 0.94, now), now)["action"] == "HOLD_RESCREEN"
    assert gate_leg(Leg("H:no", **base), Quote(0.95, 0.94, now - 600), now)["action"] == "HOLD_REQUOTE"
    assert gate_leg(Leg("I:no", **base), Quote(0.97, 0.90, now), now)["action"] == "DROP_BOOK"
    # 7. soccer or any non-core sport is blocked
    assert gate_leg(Leg("J:yes", **dict(base, sport="soccer")), Quote(0.95, 0.94, now), now)["action"] == "BLOCK_SPORT"
    # 8. ticket math and Dabble exact-16 rule
    rows = [gate_leg(Leg("K%d:no" % i, **base), Quote(0.95, 0.94, now), now) for i in range(15)]
    t = gate_ticket(rows, stake_usd=2.50)
    assert t["n_legs"] == 15 and t["placeable"] and abs(t["p_all_mid"] - 0.945 ** 15) < 1e-4, t
    try:
        dabble_finalize(rows)
        raise AssertionError("15 legs must not finalize")
    except ValueError:
        pass
    rows.append(gate_leg(Leg("K15:no", **base), Quote(0.95, 0.94, now), now))
    assert len(dabble_finalize(rows)) == 16
    print("gate698: all 8 test groups passed")


if __name__ == "__main__":
    _tests()
