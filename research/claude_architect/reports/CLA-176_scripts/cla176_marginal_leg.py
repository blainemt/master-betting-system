#!/usr/bin/env python3
"""CLA-176 prototype: marginal effect of adding one leg to a Kalshi combo.

STATUS: NOT EXECUTED. The research runner refuses python3, so this file was
written by hand from the jq passes documented in README.md. Run
`python3 -I cla176_marginal_leg.py selftest` before any use; the golden values
in selftest() come from the report tables.

Shadow only. Reads nothing, writes nothing, calls no API, places no order.
Input is a dict per leg taken from ONE book read (same second):
    {"ticker", "side", "ask", "bid", "game", "series"}
"""
import json
import math
import sys

LN20, LN300, LN3000 = math.log(20.0), math.log(300.0), math.log(3000.0)

# Marginal credit = share of ln(1/ask) that the best quote paid, by the posted
# multiple of the ticket BEFORE the leg is added. Walk-forward OLS slopes,
# last fold (fit on dates before 2026-12-26). Report section 3.3.
CREDIT = [
    ("R1_lt20x", -1e9, LN20, 1.000),      # measured 0.957-0.983; full-credit rule beat the fit
    ("R2_20_300x", LN20, LN300, 0.946),   # fold range 0.852-0.983
    ("R3_300_3000x", LN300, LN3000, 0.579),  # fold range 0.559-0.680
    ("R4_3000x_plus", LN3000, 1e9, 0.187),   # fold range 0.187-0.241
]
KNEE_STEP_LN = 0.17        # level drop when a ticket crosses 20x posted (report 3.3)
# GB-145 same-second control, one game, n = 8. Shadow marker for the ONE leg
# being evaluated. Do not sum it over the legs of a ticket: real stacked tickets
# below 20x were quoted 4.4% under posted in total (report 3.4, CLA-175).
SAME_GAME_SURCHARGE_LN = 0.057
KAPPA_OK, KAPPA_POOR = 0.85, 0.60
MAX_WIDTH = 0.05           # quote-width trap (CLA-125): wider quotes overstate hits
PROT_YES_OFFSET = None     # stays None until promotion rule P4 passes (report 7.6)


def region(u):
    for name, lo, hi, c in CREDIT:
        if lo <= u < hi:
            return name, c
    return CREDIT[-1][0], CREDIT[-1][3]


def mid(leg):
    return 0.5 * (leg["ask"] + leg["bid"])


def p_hat(leg):
    """Hit probability used for the marginal record: the mid, never above the ask.

    A *PROT YES ask prices a different contract (CLA-171: 2.3-3.2c above the
    standard twin's mid, same outcome in 123 of 123 ledger pairs). When the
    caller supplies the twin's mid from the same read as "twin_mid", use it.
    """
    p = min(mid(leg), leg["ask"])
    is_prot_yes = leg["series"].endswith("PROT") and leg["side"] == "yes"
    if is_prot_yes and leg.get("twin_mid") is not None:
        p = min(p, leg["twin_mid"])
    if PROT_YES_OFFSET is not None and is_prot_yes:
        p = min(p, leg["ask"] + PROT_YES_OFFSET)
    return min(max(p, 0.005), 0.995)


def kappa_mid(leg):
    """ln(1/ask) / ln(1/mid): log-multiple bought per unit of log-survival spent."""
    m = p_hat(leg)
    a = leg["ask"]
    if a >= 1.0 or m >= 1.0:
        return 0.0
    return math.log(a) / math.log(m)


def lambda_one_miss(ticket_legs):
    """Share of one-miss survival that has already used the free miss.

    S1 = P(M <= 1) = prod(p) * (1 + s), s = sum(q/p). Adding a leg with miss
    probability q multiplies S1 by (1 - q * lambda), lambda = s / (1 + s).
    """
    s = 0.0
    for leg in ticket_legs:
        p = p_hat(leg)
        s += (1.0 - p) / p
    return s / (1.0 + s)


def marginal_record(ticket_legs, cand):
    """Shadow record for adding `cand` to `ticket_legs`. No leg is refused here."""
    u = -sum(math.log(l["ask"]) for l in ticket_legs)
    du = -math.log(cand["ask"])
    reg, c = region(u)
    same_game = any(l["game"] == cand["game"] for l in ticket_legs)
    crosses_knee = u < LN20 <= u + du
    dln_quote = c * du
    if same_game:
        dln_quote -= SAME_GAME_SURCHARGE_LN
    if crosses_knee:
        dln_quote -= KNEE_STEP_LN
    p = p_hat(cand)
    lam = lambda_one_miss(ticket_legs)
    width = cand["ask"] - cand["bid"]
    k = kappa_mid(cand)
    if width > MAX_WIDTH:
        label = "WIDE_QUOTE"
    elif cand["ask"] >= 0.99:
        label = "MAKER_CHECK"
    elif k < KAPPA_POOR:
        label = "ADD_INEFFICIENT"
    elif k < KAPPA_OK:
        label = "ADD_REVIEW"
    else:
        label = "ADD_OK"
    return {
        "schema": "marginal_leg_shadow.v1",
        "ticker": cand["ticker"],
        "side": cand["side"],
        "series": cand["series"],
        "game": cand["game"],
        "ask": cand["ask"],
        "bid": cand["bid"],
        "mid": round(mid(cand), 4),
        "width": round(width, 4),
        "base_posted": round(math.exp(u), 3),
        "base_legs": len(ticket_legs),
        "region": reg,
        "credit_hat": c,
        "same_game": same_game,
        "crosses_knee": crosses_knee,
        "dln_posted": round(du, 5),
        "dln_quote_hat": round(dln_quote, 5),
        "naive_gain_pct": round(100.0 * (1.0 / cand["ask"] - 1.0), 2),
        "gain_hat_pct": round(100.0 * (math.exp(dln_quote) - 1.0), 2),
        "p_hat": round(p, 4),
        "breakeven_p": round(math.exp(-dln_quote), 4),
        "margin_pp": round(100.0 * (p - math.exp(-dln_quote)), 2),
        "kappa_mid": round(k, 3),
        "lambda_one_miss": round(lam, 4),
        "dln_surv_std": round(math.log(p), 5),
        "dln_surv_one_miss": round(math.log(1.0 - (1.0 - p) * lam), 5),
        "label": label,
    }


def build_order(candidates, target_posted, is_eligible=lambda leg: True):
    """Order eligible legs by kappa_mid (best first) and stop at the posted target.

    `is_eligible` is where the standing rules live (the caller supplies it):
    *PROT on every YES player prop, exposure caps (a capped safer rung means a
    different player, never a tighter rung), no NCAAB on Kalshi tickets.
    """
    pool = [l for l in candidates if is_eligible(l) and (l["ask"] - l["bid"]) <= MAX_WIDTH]
    pool.sort(key=lambda l: (-kappa_mid(l), -l["ask"]))
    out, u, goal = [], 0.0, math.log(target_posted)
    for leg in pool:
        if u >= goal:
            break
        out.append(leg)
        u += -math.log(leg["ask"])
    return out


def selftest():
    def leg(a, b, g="G1", s="KXNBAREB"):
        return {"ticker": "T", "side": "no", "ask": a, "bid": b, "game": g, "series": s}

    # kappa: ask 0.985 / mid 0.968 is about 0.47 (report 4.6, lowest bucket)
    assert abs(kappa_mid(leg(0.985, 0.951)) - 0.465) < 0.01
    # break-even for a 92c leg on a 500x ticket = 0.92 ** 0.579 = 0.9529 (report 3.3)
    base = [leg(0.5, 0.49, "G%d" % i) for i in range(9)]  # 512x posted
    rec = marginal_record(base, leg(0.92, 0.91, "NEW"))
    assert rec["region"] == "R3_300_3000x", rec["region"]
    assert abs(rec["breakeven_p"] - 0.9529) < 0.0005, rec["breakeven_p"]
    # one-miss lambda: 16 legs at p = 0.90 gives 0.64 (report 5.3)
    sixteen = [leg(0.90, 0.90, "G%d" % i) for i in range(16)]
    assert abs(lambda_one_miss(sixteen) - 0.64) < 0.001
    print("selftest ok")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "selftest":
        selftest()
    else:
        payload = json.load(sys.stdin)
        print(json.dumps(marginal_record(payload["ticket"], payload["candidate"]), indent=1))
