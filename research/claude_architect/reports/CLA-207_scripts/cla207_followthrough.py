"""CLA-207 shadow prototype: leg and ticket records for the marginal-leg follow-through.

NOT EXECUTED. The research runner refuses python3, so this file was written by hand.
Run `python3 -I cla207_followthrough.py selftest` before any other use.

Standard library only. Reads nothing, writes nothing, opens no database and no network.
Report: ../cla-207_walk_forward_validation_follow_through_on_report_cla_176_wal.md
"""
import math
import sys

WIDE = 0.05            # quote wider than this is the CLA-125 width trap
KAPPA_FLOOR = 0.60     # below this a leg buys little payout for the survival it costs
NEAR_CERTAIN = 0.97    # asks at or above this add almost no payout
PROT_LINE = 0.90       # a protected floor is a 90%+ leg only if its twin mid reaches this
RECHECK_HOURS = 3.0

# CLA-176 credit by posted multiple (upper bound of region, intercept, slope of ln quote on ln posted)
REGIONS = [
    (20.0, 0.031, 0.968),
    (300.0, -0.070, 0.946),
    (3000.0, 1.952, 0.579),
    (float("inf"), 4.995, 0.187),
]


def _mid(ask, bid):
    return (ask + bid) / 2.0 if bid and bid > 0 else ask


def leg_record(ask, bid, is_prot_yes=False, twin_ask=None, twin_bid=None, hours_to_start=None):
    """Efficiency fields for one candidate leg, from one book read taken at build time."""
    width = ask - (bid or 0.0)
    mid = _mid(ask, bid)
    rec = {
        "ask": ask, "bid": bid, "mid": mid, "width": width,
        "near_certain": ask >= NEAR_CERTAIN,
        "prot_twin_lt90": False, "prot_twin_missing": False,
        "twin_mid": None, "p_hat": None, "kappa_mid": None,
    }
    if is_prot_yes:
        twin_ok = (twin_ask is not None and twin_bid is not None and twin_bid > 0
                   and (twin_ask - twin_bid) <= WIDE + 1e-9)
        if not twin_ok:
            rec["prot_twin_missing"] = True
        else:
            twin_mid = (twin_ask + twin_bid) / 2.0
            rec["twin_mid"] = twin_mid
            rec["p_hat"] = min(twin_mid, ask)
            rec["prot_twin_lt90"] = ask >= PROT_LINE and twin_mid < PROT_LINE
    else:
        rec["p_hat"] = min(mid, ask)
    p = rec["p_hat"]
    if p is not None and 0.0 < p < 1.0 and 0.0 < ask < 1.0:
        rec["kappa_mid"] = math.log(ask) / math.log(p)
    wide = width > WIDE + 1e-9
    low = rec["kappa_mid"] is not None and rec["kappa_mid"] < KAPPA_FLOOR
    rec["label"] = "ADD_INEFFICIENT" if (wide or low) else "ADD_OK"
    rec["recheck_later"] = (rec["label"] == "ADD_INEFFICIENT"
                            and hours_to_start is not None and hours_to_start > RECHECK_HOURS)
    return rec


def region_of(posted):
    for i, (upper, _a, _b) in enumerate(REGIONS):
        if posted < upper:
            return i
    return len(REGIONS) - 1


def day_anchor(earlier_errors):
    """Shrunk mean of today's earlier pricing errors in the same region, other tickets only."""
    n = len(earlier_errors)
    return sum(earlier_errors) / (n + 1.0) if n else 0.0


def ticket_record(legs, earlier_errors=()):
    """legs: list of leg_record outputs. Legs with no p_hat are left out of survival fields."""
    posted = 1.0
    for leg in legs:
        posted /= leg["ask"]
    known = [leg for leg in legs if leg["p_hat"] is not None]
    sum_ln_ask = sum(math.log(leg["ask"]) for leg in known)
    sum_ln_p = sum(math.log(leg["p_hat"]) for leg in known)
    reg = region_of(posted)
    _upper, a, b = REGIONS[reg]
    u = math.log(posted)
    table = u if reg == 0 else a + b * u          # below 20x the full-credit rule wins
    anchor = day_anchor(list(earlier_errors))
    return {
        "posted": posted,
        "region": reg,
        "ticket_kappa": (sum_ln_ask / sum_ln_p) if sum_ln_p else None,
        "exp_survival": math.exp(sum_ln_p) if known else None,
        "legs_without_p_hat": len(legs) - len(known),
        "ln_quote_hat": table + anchor,
        "day_anchor": anchor,
        "day_anchor_n": len(list(earlier_errors)),
    }


def survival_at(posted, kappa):
    """Survival of a ticket built to a posted multiple from legs of efficiency kappa."""
    return posted ** (-1.0 / kappa)


def selftest():
    r = leg_record(0.985, 0.951)                       # mid 0.968
    assert abs(r["kappa_mid"] - 0.4647) < 0.0005, r
    assert r["label"] == "ADD_INEFFICIENT" and r["near_certain"]
    r = leg_record(0.91, 0.90)
    assert r["label"] == "ADD_OK" and abs(r["kappa_mid"] - 0.9450) < 0.001, r
    r = leg_record(0.92, 0.80)                         # 12c wide
    assert r["label"] == "ADD_INEFFICIENT"
    r = leg_record(0.92, 0.90, is_prot_yes=True, twin_ask=0.89, twin_bid=0.88)
    assert r["prot_twin_lt90"] and abs(r["p_hat"] - 0.885) < 1e-9, r
    r = leg_record(0.94, 0.92, is_prot_yes=True, twin_ask=0.93, twin_bid=0.91)
    assert not r["prot_twin_lt90"] and abs(r["p_hat"] - 0.92) < 1e-9, r
    r = leg_record(0.94, 0.92, is_prot_yes=True)
    assert r["prot_twin_missing"] and r["p_hat"] is None
    assert abs(day_anchor([0.2, 0.4]) - 0.2) < 1e-9
    assert abs(survival_at(20.0, 0.93) - 0.0399) < 0.0002
    t = ticket_record([leg_record(0.90, 0.89)] * 16)
    assert t["region"] == 0 and abs(t["posted"] - 0.90 ** -16) < 1e-6
    print("selftest ok")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "selftest":
        selftest()
    else:
        print("usage: python3 -I cla207_followthrough.py selftest")
