"""CLA-754 lsr754_v1 re-read rules (shadow prototype, stdlib only, UNEXECUTED).

Layers on CLA-725 lsr725_v1. Pure functions; no network, no DB, no orders.
Run `python3 lsr754_reread.py --self-check` before any use.
"""
import json
import math
import sys

SIGMA = {"NBA": 17.67, "NCAAB": 16.86, "NCAAF": 14.9, "NFL": 12.94, "NHL": 2.45, "MLB": 4.4}  # MLB is a placeholder [H]
MOVE_MIN = {"NBA": 1.5, "NCAAB": 1.5, "NCAAF": 1.5, "NFL": 1.5, "NHL": 0.5, "MLB": 0.5}
FLOOR = 0.90
PROT_WIDE = 0.05
FOOTBALL_REREAD_MAX_LEAD_MIN = 75
FOOTBALL_BENCH_LEAD_MIN = 90
ANCHOR_SPARE_LEAD_MIN = 720


def mid(ask, bid):
    if ask is None or bid is None or bid <= 0:
        return None
    return round((ask + bid) / 2.0, 6)


def p_use(leg):
    m = mid(leg["ask_now"], leg["bid_now"])
    if m is None:
        return None
    if leg.get("prob_source") == "model" and leg.get("model_p") is not None:
        return min(m, leg["model_p"])
    return m


def cushion_sigma(strike, total, sport, over_no):
    """Distance from the current total to the booster strike, in sport sigmas.
    over_no=True: NO Over strike (safe side is below). False: NO Under strike."""
    d = (strike - total) if over_no else (total - strike)
    return round(d / SIGMA[sport], 6)


def toward_strike(total_build, total_now, sport, over_no):
    mv = total_now - total_build
    if over_no:
        return mv >= MOVE_MIN[sport]
    return (0 - mv) >= MOVE_MIN[sport]


def reread(leg, lead_now_min):
    """Return (verdict, reasons). Verdicts: KEEP, SWAP, HOLD_NOT_COUNTED, REREAD_LATER, NOT_EVALUATED."""
    reasons = []
    pu = p_use(leg)
    if pu is None:
        return "NOT_EVALUATED", ["NO_QUOTE"]
    sport = leg["sport"]
    if sport == "NCAAB" and leg.get("venue") == "kalshi":
        return "SWAP", ["X7_NCAAB_OFF_KALSHI"]
    if leg.get("is_booster"):
        tn = leg.get("total_now")
        if tn is None:
            reasons.append("X2_NO_TOTAL_NOW")
        else:
            leg["cushion_now_sigma"] = cushion_sigma(leg["strike"], tn, sport, leg["over_no"])
            if leg.get("total_build") is not None and toward_strike(leg["total_build"], tn, sport, leg["over_no"]):
                reasons.append("X2_TOWARD_STRIKE")
                if pu < FLOOR:
                    return "SWAP", reasons + ["X2_REPRICE_BELOW_FLOOR"]
    if leg.get("is_prot"):
        w = leg["ask_now"] - leg["bid_now"]
        if w >= PROT_WIDE - 1e-9:
            return "HOLD_NOT_COUNTED", reasons + ["X4_PROT_WIDE"]
    if sport in ("NFL", "NCAAF") and lead_now_min > FOOTBALL_REREAD_MAX_LEAD_MIN:
        reasons.append("X5_REREAD_AFTER_INACTIVES")
        if pu < FLOOR:
            return "SWAP", reasons + ["X1_BELOW_FLOOR"]
        return "REREAD_LATER", reasons
    if pu < FLOOR:
        return "SWAP", reasons + ["X1_BELOW_FLOOR"]
    return "KEEP", reasons


def bench_size(n_legs, sport, lead_build_min):
    """CLA-725 R4 plus X5: fraction of extra candidates to carry."""
    frac = 0.2 if lead_build_min > 480 else 0.1
    if sport in ("NFL", "NCAAF") and lead_build_min > FOOTBALL_BENCH_LEAD_MIN:
        frac = max(frac, 0.2)
    return int(math.ceil(round(n_legs * (1 + frac), 9)))  # round first: 20 * 1.1 = 22.000000000000004


def spare_anchors(n_anchors, lead_build_min):
    """X6: one spare different-player anchor per three anchors for builds > 12 h out."""
    if lead_build_min <= ANCHOR_SPARE_LEAD_MIN:
        return 0
    return int(math.ceil(n_anchors / 3.0))


def shadow_row(leg, lead_now_min, as_of_utc):
    v, r = reread(dict(leg), lead_now_min)
    return {
        "schema": "cla754.xsport_reread.v1", "mode": "shadow", "promotes": False,
        "as_of_utc": as_of_utc, "sport": leg["sport"], "ticker": leg.get("ticker"),
        "side": leg.get("side"), "lead_now_min": lead_now_min, "p_use": p_use(leg),
        "verdict": v, "reasons": r,
    }


def _self_check():
    assert abs(cushion_sigma(250.5, 224.5, "NBA", True) - 1.471420) < 1e-5
    assert abs(cushion_sigma(250.5, 228.5, "NBA", True) - 1.245048) < 1e-5
    assert abs(cushion_sigma(52.5, 47.0, "NFL", True) - 0.425039) < 1e-5
    assert toward_strike(224.5, 228.5, "NBA", True)
    assert not toward_strike(224.5, 225.5, "NBA", True)
    assert toward_strike(6.5, 5.5, "NHL", False)
    leg = {"sport": "NBA", "venue": "kalshi", "ask_now": 0.90, "bid_now": 0.87, "is_booster": True,
           "strike": 250.5, "total_build": 224.5, "total_now": 228.5, "over_no": True}
    assert reread(leg, 120)[0] == "SWAP"
    leg2 = {"sport": "NBA", "venue": "kalshi", "ask_now": 0.99, "bid_now": 0.93, "is_prot": True}
    assert reread(leg2, 120)[0] == "HOLD_NOT_COUNTED"
    leg3 = {"sport": "NFL", "venue": "kalshi", "ask_now": 0.95, "bid_now": 0.93}
    assert reread(leg3, 200)[0] == "REREAD_LATER"
    assert reread(leg3, 60)[0] == "KEEP"
    leg4 = {"sport": "NCAAB", "venue": "kalshi", "ask_now": 0.95, "bid_now": 0.93}
    assert reread(leg4, 60)[0] == "SWAP"
    assert bench_size(20, "NBA", 300) == 22
    assert bench_size(20, "NFL", 300) == 24
    assert spare_anchors(3, 800) == 1 and spare_anchors(3, 600) == 0
    print(json.dumps({"self_check": "ok"}))


if __name__ == "__main__":
    if "--self-check" in sys.argv:
        _self_check()
