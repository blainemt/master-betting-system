#!/usr/bin/env python3
"""CLA-943 shadow prototype S943-1: expected combo fill price from the ask product and legs per game.

SHADOW ONLY. Reads a ticket's legs (ticker, side, ask, bid, game key), writes one JSON line.
It never places, quotes, or blocks anything, and imports nothing from production code.

Frozen coefficients (fit on pregame fills placed Dec 23-26 2026 whose legs all carried a bid, n = 55):
    ln(P / A) = 0.106 * max(u - ln 20, 0) * ln(lpg) + 1.287 * max(u - ln 3000, 0)
with A = product of leg asks, u = ln(1 / A), lpg = legs / distinct games.
Comparison model kept in the log: CLA-177 zone curve 0.149*h1 + 0.284*h2 + 0.407*h3.
"""
import json
import math
import sys

L20, L300, L3000 = math.log(20), math.log(300), math.log(3000)
STACK_COEF, TAIL_COEF = 0.106, 1.287          # frozen 2026-12-30, do not refit in place
ZONE_COEF = (0.149, 0.284, 0.407)             # CLA-177 section 6.3
CAP_ASK = 0.985                               # CLA-206 R3
FEE_RATE = 0.07                               # inferred from fills (CLA-884), not checked against Kalshi terms


def tick(price):
    return 0.0001 if price < 0.00995 else 0.001


def stack_markup(u, lpg):
    return STACK_COEF * max(u - L20, 0.0) * math.log(max(lpg, 1.0)) + TAIL_COEF * max(u - L3000, 0.0)


def zone_markup(u):
    return ZONE_COEF[0] * max(u - L20, 0.0) + ZONE_COEF[1] * max(u - L300, 0.0) + ZONE_COEF[2] * max(u - L3000, 0.0)


def shadow_row(ticket_id, legs, phase="pre", fill_price=None, rung=None):
    """legs: list of dicts with keys ticker, side, ask, bid (may be None), game."""
    flags = []
    asks = [l.get("ask") for l in legs]
    if any(a is None or not (0.0 < a <= 1.0) for a in asks):
        return {"schema": "cla943_stack_price_shadow.v1", "ticket_id": ticket_id, "status": "NO_PRICE", "flags": ["LEG_WITHOUT_ASK"]}
    if any(l.get("bid") is None for l in legs):
        flags.append("LEG_WITHOUT_BID")           # ask cannot be width-checked; excluded from scoring
    games = {}
    for l in legs:
        games[l["game"]] = games.get(l["game"], 0) + 1
    n, ng = len(legs), len(games)
    A = math.exp(sum(math.log(a) for a in asks))
    u = -math.log(A)
    lpg = n / ng
    m_stack, m_zone = stack_markup(u, lpg), zone_markup(u)
    p_stack, p_zone = min(A * math.exp(m_stack), 0.999), min(A * math.exp(m_zone), 0.999)
    if phase != "pre":
        flags.append("IN_PLAY_LEGS_MODEL_NOT_VALID")
    n985 = sum(1 for a in asks if a >= CAP_ASK)
    if n985:
        flags.append("LEGS_AT_985_PLUS")
    need = math.log(1.0 + tick(p_stack) / p_stack)
    subtick_985 = sum(1 for a in asks if a >= CAP_ASK and -math.log(a) < need)
    mids = [((l["ask"] + l["bid"]) / 2.0 if l.get("bid") is not None else l["ask"]) for l in legs]
    joint_mid = math.exp(sum(math.log(max(m, 1e-4)) for m in mids))

    def net_mult(p):
        return 1.0 / (p * (1.0 + FEE_RATE * (1.0 - p)))

    row = {"schema": "cla943_stack_price_shadow.v1", "ticket_id": ticket_id, "status": "OK", "phase": phase,
           "n_legs": n, "n_games": ng, "lpg": round(lpg, 3), "max_legs_one_game": max(games.values()),
           "ask_product": A, "posted_mult": round(1.0 / A, 2), "u": round(u, 4),
           "markup_stack": round(m_stack, 4), "markup_zone": round(m_zone, 4),
           "price_hat_stack": p_stack, "price_hat_zone": p_zone,
           "net_mult_hat_stack": round(net_mult(p_stack), 2), "net_mult_hat_zone": round(net_mult(p_zone), 2),
           "eff_hat_stack": round(math.exp(-m_stack), 4), "joint_mid": joint_mid,
           "value_per_usd_mid_hat": round(net_mult(p_stack) * joint_mid, 4),
           "n_legs_985": n985, "n_legs_985_subtick": subtick_985, "rung": rung, "flags": flags}
    if fill_price:
        y = math.log(fill_price / A)
        row.update({"fill_price": fill_price, "y": round(y, 4), "resid_stack": round(y - m_stack, 4), "resid_zone": round(y - m_zone, 4)})
    return row


def _selftest():
    def mk(n_games, per_game, ask):
        return [{"ticker": "T%d_%d" % (g, k), "side": "no", "ask": ask, "bid": ask - 0.01, "game": "G%d" % g} for g in range(n_games) for k in range(per_game)]
    out = []
    for name, legs in (("one_per_game_83legs_92c", mk(83, 1, 0.92)), ("five_per_game_83legs_92c", mk(16, 5, 0.92) + mk(1, 3, 0.92)),
                       ("two_per_game_66legs_92c", mk(33, 2, 0.92)), ("short_10legs_85c", mk(10, 1, 0.85))):
        r = shadow_row(name, legs)
        out.append({k: r[k] for k in ("ticket_id", "n_legs", "n_games", "lpg", "posted_mult", "markup_stack", "markup_zone", "eff_hat_stack", "net_mult_hat_stack", "net_mult_hat_zone", "value_per_usd_mid_hat")})
    assert abs(stack_markup(math.log(1000), 5) - 0.106 * math.log(50) * math.log(5)) < 1e-12
    assert stack_markup(math.log(1000), 1) == 0.0 and stack_markup(math.log(10), 9) == 0.0
    assert abs(zone_markup(math.log(1000)) - 0.925) < 0.001          # CLA-177 golden value
    r = shadow_row("cap", mk(40, 2, 0.92) + [{"ticker": "X", "side": "yes", "ask": 0.99, "bid": 0.97, "game": "G0"}])
    assert r["n_legs_985"] == 1 and r["n_legs_985_subtick"] == 1 and "LEGS_AT_985_PLUS" in r["flags"]
    assert shadow_row("bad", [{"ticker": "X", "side": "yes", "ask": None, "bid": None, "game": "G"}])["status"] == "NO_PRICE"
    return out


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--selftest":
        for r in _selftest():
            print(json.dumps(r))
        print("selftest ok")
    else:
        t = json.load(sys.stdin)
        print(json.dumps(shadow_row(t.get("ticket_id"), t["legs"], t.get("phase", "pre"), t.get("fill_price"), t.get("rung"))))
