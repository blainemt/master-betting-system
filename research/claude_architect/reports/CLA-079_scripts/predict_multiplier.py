#!/usr/bin/env python3
"""CLA-079 prototype: predict the Kalshi combo (KXMVECROSSCATEGORY-R) RFQ multiple
for a candidate ticket from its leg asks.  Research prototype only: it reads no
database, calls no API, and places nothing.

Definitions
  a_i     side ask of leg i in dollars (YES ask for a YES leg, NO ask for a NO leg)
  A       product of a_i                    posted multiple = 1 / A
  u       ln(posted) = -sum ln a_i
  P       buyer YES price of the combo = 1 - maker no_bid
  quote   pre-fee multiple = 1 / P
  all-in  1 / (P * (1 + 0.07 * (1 - P)))    (7% fee on premium * (1 - P))
  keep    quote / posted = A / P

Curve (fitted on 380 core-sport observations, 21 days, 2026-10-21..2026-12-26):
  ln(quote) = u - 0.1491*max(0,u-ln 20) - 0.2844*max(0,u-ln 300) - 0.4073*max(0,u-ln 3000)
  slopes 1.00 | 0.851 | 0.566 | 0.159 ; residual SD 0.389 in ln units
Variant "lpg" (legs-per-game term, in-sample SD 0.363, walk-forward MAE 0.256 vs 0.259):
  ln(quote) = u - 0.0335*h20 - 0.3901*h300 - 0.3862*h3000 - 0.1924*ln(max(1,legs/games))*[posted>=25]
"""
import json
import math
import sys

FEE = 0.07
KNOTS = (20.0, 300.0, 3000.0)
C_BASE = (-0.1491, -0.2844, -0.4073)
C_LPG = (-0.0335, -0.3901, -0.3862)
G_LPG = -0.1924
RESID_Q10, RESID_Q50, RESID_Q90 = -0.590, 0.006, 0.460   # ln-units, in-sample residual quantiles
PRICE_FLOOR = 0.0008          # lowest price makers have shown with any regularity
SHORT_POSTED = 20.0           # below this the product-of-asks + 1 tick rule holds
SAME_GAME_SURCHARGE = 1.06    # short tickets with two legs from one game (GB-145: 1.0611)
FLOOR_ABS = 0.60              # scripts/place_combo.py:113
FLOOR_DEFAULT = 0.85          # research/live_snipe/preplacement_gate.py:119


def tick(p):
    return 0.0001 if p < 0.01 else 0.001


def ceil_tick(p):
    t = tick(p)
    return math.ceil(p / t - 1e-9) * t


def allin(p):
    return 1.0 / (p * (1.0 + FEE * (1.0 - p)))


def ln_quote(u, legs=None, games=None, variant="base"):
    h = [max(0.0, u - math.log(k)) for k in KNOTS]
    if variant == "lpg" and legs and games:
        v = u + sum(c * x for c, x in zip(C_LPG, h))
        if u >= math.log(25.0):
            v += G_LPG * math.log(max(1.0, legs / float(max(1, games))))
        return v
    return u + sum(c * x for c, x in zip(C_BASE, h))


def predict(asks, games=None, variant="base"):
    """asks: list of side asks in dollars. games: list of game ids, one per leg (optional)."""
    asks = [float(a) for a in asks]
    if not asks or any(a <= 0 or a >= 1 for a in asks):
        raise ValueError("every side ask must be strictly between 0 and 1 dollars")
    u = -sum(math.log(a) for a in asks)
    posted = math.exp(u)
    n_games = len(set(games)) if games else None
    stacked = bool(games) and n_games < len(asks)
    if posted < SHORT_POSTED:
        p = math.exp(-u) * (SAME_GAME_SURCHARGE if stacked else 1.0)
        p_mid = min(0.999, ceil_tick(p) + tick(p))
        p_lo = p_hi = p_mid
        regime = "short"
    else:
        v = ln_quote(u, len(asks), n_games, variant)
        p_mid = max(PRICE_FLOOR, ceil_tick(math.exp(-v)))
        p_hi = max(PRICE_FLOOR, ceil_tick(math.exp(-(v + RESID_Q10))))   # worse (pricier) quote
        p_lo = max(0.0004, ceil_tick(math.exp(-(v + RESID_Q90))))        # better (cheaper) quote
        regime = "k1" if posted < 300 else ("k2" if posted < 3000 else "k3")
    out = {
        "n_legs": len(asks), "n_games": n_games, "posted_mult": round(posted, 2), "regime": regime,
        "pred_price": round(p_mid, 4), "pred_price_p10": round(p_hi, 4), "pred_price_p90": round(p_lo, 4),
        "pred_quote_mult": round(1.0 / p_mid, 1),
        "pred_allin_mult": round(allin(p_mid), 1),
        "pred_allin_p10": round(allin(p_hi), 1), "pred_allin_p90": round(allin(p_lo), 1),
        "pred_keep": round(math.exp(-u) / p_mid, 3),
        "pred_fill_to_fair": round(allin(p_mid) / posted, 3),
        "marginal_elasticity": 1.0 if posted < 20 else (0.851 if posted < 300 else (0.566 if posted < 3000 else 0.159)),
    }
    out["passes_floor_060"] = out["pred_fill_to_fair"] >= FLOOR_ABS
    out["passes_floor_085"] = out["pred_fill_to_fair"] >= FLOOR_DEFAULT
    for rung in (100, 250, 500, 1000):
        out["rung_%d_at_median" % rung] = out["pred_allin_mult"] >= rung
    return out


def posted_needed(target_allin, variant="base", legs=None, games=None):
    """Posted multiple at which the median curve reaches an all-in target (bisection)."""
    lo, hi = math.log(2.0), math.log(1e7)
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if allin(math.exp(-ln_quote(mid, legs, games, variant))) >= target_allin:
            hi = mid
        else:
            lo = mid
    return math.exp(hi)


def legs_needed(posted, ask):
    return int(math.ceil(math.log(posted) / -math.log(ask) - 1e-9))


def win_prob(posted, kappa=1.0):
    """All-legs-hit probability if each leg hits at ask**kappa (kappa 1 = asks are fair)."""
    return posted ** (-kappa)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "table":
        print("posted | quote | all-in | keep | fill/fair")
        for m in (10, 20, 25, 50, 100, 150, 200, 300, 400, 500, 750, 1000, 1500, 2000, 3000, 4500, 6500, 10000):
            p = math.exp(-ln_quote(math.log(m)))
            print("%6d | %7.1f | %7.1f | %.3f | %.3f" % (m, 1 / p, allin(p), 1 / (m * p), allin(p) / m))
        for t in (100, 250, 500, 1000):
            pn = posted_needed(t)
            print("rung %4dx all-in: posted needed %8.0f | legs @0.825 %3d | @0.875 %3d | @0.925 %3d | @0.965 %3d | win prob kappa 1.00 %.4f%% kappa 1.05 %.4f%% kappa 1.15 %.4f%%" % (
                t, pn, legs_needed(pn, .825), legs_needed(pn, .875), legs_needed(pn, .925), legs_needed(pn, .965),
                100 * win_prob(pn, 1.0), 100 * win_prob(pn, 1.05), 100 * win_prob(pn, 1.15)))
    elif len(sys.argv) > 1 and sys.argv[1] == "selftest":
        ex = [0.875] * 37
        print(json.dumps(predict(ex, games=["g%d" % (i % 9) for i in range(37)]), indent=1))
        print(json.dumps(predict(ex, games=["g%d" % (i % 9) for i in range(37)], variant="lpg"), indent=1))
        print(json.dumps(predict([0.93, 0.95, 0.91], games=["a", "b", "c"]), indent=1))
        print(json.dumps(predict([0.875] * 47 + [0.96] * 6, games=["g%d" % (i % 12) for i in range(53)]), indent=1))
    else:
        d = json.load(sys.stdin)   # {"asks": [...], "games": [...], "variant": "base"|"lpg"}
        print(json.dumps(predict(d["asks"], d.get("games"), d.get("variant", "base")), indent=1))
