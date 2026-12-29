"""CLA-107 prototype: rung windows, knee state, re-quote decision and leg-mix builder.

Pure functions, standard library only. It never calls an API, never creates or accepts an RFQ
and never reads a database. Run: python3 -I knee_requote_proto.py selftest
All constants are the 2026-12-26 estimates from the CLA-107 report; freeze them before shadow scoring.
"""
import math, json, sys

FEE = 0.07
RUNG_PRICE_5USD = {100: 0.0093, 250: 0.0037, 500: 0.0018, 1000: 0.0009}   # highest price that still pays the rung on a $5 target
FLOOR_FILL_TO_FAIR = 0.60                                                   # production absolute floor (scripts/place_combo.py:113)
REACH = {100: (163.0, 3.65), 250: (550.0, 3.09), 500: (1922.0, 1.66), 1000: (16039.0, 1.15)}   # (posted at 50% reach, slope in ln posted)
SLOPE_BY_POSTED = ((20, 1.00), (100, 0.89), (300, 0.94), (1000, 0.77), (3000, 0.51), (float("inf"), 0.16))
PRICE_FLOOR = 0.0008
KAPPA = {  # test-period kappa by (class, band) with n; shrunk toward 1 with weight 1000 legs in kappa_shrunk()
    ("NO", "85-90"): (0.89, 1262), ("NO", "90-95"): (0.94, 1447), ("NO", "95-98"): (1.13, 351), ("NO", "80-85"): (1.13, 640),
    ("PROT_YES", "95-98"): (0.48, 58), ("PROT_YES", "85-90"): (1.23, 152), ("PROT_YES", "90-95"): (2.14, 198), ("PROT_YES", "80-85"): (1.44, 123),
    ("TEAM_YES", "85-90"): (1.03, 131), ("TEAM_YES", "90-95"): (1.80, 137), ("TEAM_YES", "80-85"): (1.09, 129),
}
MAX_LEGS_PER_GAME = 4
READ_AT_S = (8.0, 12.0)
ACCEPT_BY_S = 15.0
REASK_MIN_GAP_S = 60.0
REASK_MAX_GAP_S = 300.0
MAX_REASKS = 1


def allin_cost(p):
    return p * (1 + FEE * (1 - p))


def allin_mult(p):
    return 1.0 / allin_cost(p)


def contracts_for(stake, p):
    c = math.ceil(allin_cost(p) * 10000 - 1e-9) / 10000.0
    return math.floor(stake / c * 100) / 100.0


def band(a):
    if a < 0.80: return "lt80"
    if a < 0.85: return "80-85"
    if a < 0.90: return "85-90"
    if a < 0.95: return "90-95"
    if a <= 0.98: return "95-98"
    return "gt98"


def reach_prob(posted, rung):
    x50, b = REACH[rung]
    return 1.0 / (1.0 + math.exp(-b * math.log(posted / x50)))


def posted_window(rung):
    """Floor-compliant window: from the posted multiple with a 25% chance of reaching the rung up to rung / 0.60."""
    x50, b = REACH[rung]
    hi = rung / FLOOR_FILL_TO_FAIR
    lo = min(hi * 0.9, x50 * math.exp(math.log(1 / 3.0) / b))
    return lo, hi


def marginal_slope(posted, price=None):
    if price is not None and price <= PRICE_FLOOR + 1e-9:
        return 0.0
    for edge, s in SLOPE_BY_POSTED:
        if posted < edge:
            return s
    return 0.16


def knee_state(posted, price, in_game, legs_per_game):
    """EFFICIENT: added legs are credited at 85%+; TAPER: 50-80%; FLAT: under 50% or at the price floor; NO_GO: do not request."""
    if in_game:
        return "NO_GO_IN_GAME"
    if legs_per_game > 8:
        return "NO_GO_CONCENTRATED"
    if price is not None and price <= 0.0010 + 1e-9:
        return "FLAT_PRICE_FLOOR"
    s = marginal_slope(posted, price)
    return "EFFICIENT" if s >= 0.85 else ("TAPER" if s >= 0.60 else "FLAT")


def kappa_shrunk(cls, b, w=1000.0):
    k, n = KAPPA.get((cls, b), (1.0, 0))
    return 1.0 + (k - 1.0) * n / (n + w)


def leg_class(leg):
    if leg["side"] == "no":
        return "NO"
    if leg.get("is_player_prop"):
        return "PROT_YES" if leg.get("is_prot") else "ILLEGAL_UNPROTECTED_YES"
    return "TEAM_YES"


def build_mix(pool, rung, capped=frozenset()):
    """Greedy: lowest shrunk kappa first, at most MAX_LEGS_PER_GAME per game, stop inside the posted window.
    capped = set of (player, series, line, side) identities already at their exposure cap: skip them and move to
    another PLAYER (never to a tighter rung of the same player)."""
    lo, hi = posted_window(rung)
    cand = []
    for l in pool:
        cls = leg_class(l); b = band(l["side_ask"])
        if cls == "ILLEGAL_UNPROTECTED_YES" or b in ("lt80", "80-85", "gt98") or l.get("game_started") or l.get("sport") not in ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"):
            continue
        cand.append((kappa_shrunk(cls, b), -l["side_ask"], l))
    cand.sort(key=lambda z: (z[0], z[1]))
    ticket, per_game, capped_players, u = [], {}, set(), 0.0
    for k, _, l in cand:
        ident = (l.get("player"), l.get("series"), l.get("line"), l["side"])
        if ident in capped:
            capped_players.add(l.get("player"))
            continue
        if l.get("player") in capped_players or any(t.get("player") == l.get("player") and l.get("player") for t in ticket):
            continue
        if per_game.get(l["game_id"], 0) >= MAX_LEGS_PER_GAME:
            continue
        du = -math.log(l["side_ask"])
        if math.exp(u + du) > hi:
            continue
        ticket.append(l); per_game[l["game_id"]] = per_game.get(l["game_id"], 0) + 1; u += du
        if math.exp(u) >= lo and math.exp(u) >= 0.97 * hi:
            break
    posted = math.exp(u)
    kbar = sum(kappa_shrunk(leg_class(l), band(l["side_ask"])) * -math.log(l["side_ask"]) for l in ticket) / u if u else 1.0
    return {"ok": posted >= lo, "legs": ticket, "posted": posted, "n_legs": len(ticket), "n_games": len(per_game),
            "kappa_bar": kbar, "hit_prob_ask": 1 / posted if posted else None, "hit_prob_kappa": posted ** (-kbar) if posted else None,
            "reach_prob": reach_prob(posted, rung) if posted > 1 else 0.0, "window": (lo, hi)}


def requote_decision(rung, posted, quotes, age_s, n_reasks, last_ask_age_s=None, stake=5.0):
    """quotes = list of open YES prices read once. Returns the action for an order-authorised operator; this code places nothing."""
    if not quotes:
        return {"action": "DELETE_RFQ", "why": "no_quotes"}
    p = min(quotes)
    am = allin_mult(p)
    ftf = am / posted
    out = {"best_price": p, "allin": am, "fill_to_fair": ftf, "n_quotes": len(quotes), "n_competitive": sum(1 for x in quotes if x <= 1.25 * p),
           "payout": contracts_for(stake, p)}
    if age_s > ACCEPT_BY_S:
        out.update(action="DELETE_RFQ", why="quote_older_than_accept_window")
    elif p <= RUNG_PRICE_5USD[rung] + 1e-12 and ftf >= FLOOR_FILL_TO_FAIR:
        out.update(action="ELIGIBLE_TO_ACCEPT", why="rung_reached_inside_floor")
    elif p <= RUNG_PRICE_5USD[rung] + 1e-12:
        out.update(action="DELETE_RFQ", why="rung_reached_but_fill_to_fair_below_0.60: ticket was over-built, rebuild smaller")
    else:
        tick = 0.0001 if p < 0.01 else 0.001
        one_tick_short = p - tick <= RUNG_PRICE_5USD[rung] + 1e-12
        if one_tick_short and n_reasks < MAX_REASKS:
            out.update(action="REASK_ONCE", why="one_tick_short", wait_s=(REASK_MIN_GAP_S, REASK_MAX_GAP_S))
        else:
            out.update(action="DELETE_RFQ", why="short_quote: do not add legs; rebuild with other legs or wait for the next session")
    return out


def selftest():
    print("rung  price    all-in   payout($5)  window(posted)      reach@lo reach@hi")
    for r, p in RUNG_PRICE_5USD.items():
        lo, hi = posted_window(r)
        print("%5d $%.4f %7.1fx $%9.2f  %7.0f - %-7.0f   %.2f     %.2f" % (r, p, allin_mult(p), contracts_for(5.0, p), lo, hi, reach_prob(lo, r), reach_prob(hi, r)))
    print("knee:", knee_state(150, 0.0093, False, 3), knee_state(600, 0.0037, False, 3), knee_state(1500, 0.0017, False, 3), knee_state(6000, 0.0009, False, 3), knee_state(300, 0.017, True, 5))
    pool = []
    for g in range(16):
        for j in range(5):
            side = "no" if j < 4 else "yes"
            pool.append({"ticker": "T%d_%d" % (g, j), "side": side, "side_ask": [0.87, 0.89, 0.92, 0.93, 0.96][j], "game_id": "G%d" % g,
                         "player": "P%d_%d" % (g, j), "series": "KXNBAPTS" if side == "no" else "KXNBAREBPROT", "line": 35, "is_player_prop": True,
                         "is_prot": side == "yes", "sport": "NBA", "game_started": False})
    for r in (100, 250, 500, 1000):
        m = build_mix(pool, r, capped={("P0_0", "KXNBAPTS", 35, "no")})
        print("mix %5dx ok %s legs %d games %d posted %.0f kappa_bar %.3f hit(ask) %.4f%% hit(kappa) %.4f%% reach %.2f" % (r, m["ok"], m["n_legs"], m["n_games"], m["posted"], m["kappa_bar"], 100 * m["hit_prob_ask"], 100 * m["hit_prob_kappa"], m["reach_prob"]))
    print(json.dumps(requote_decision(250, 410, [0.0036, 0.0049, 0.02], 9.0, 0)))
    print(json.dumps(requote_decision(250, 410, [0.0038, 0.0049, 0.02], 9.0, 0)))
    print(json.dumps(requote_decision(500, 1900, [0.0017, 0.0024], 9.0, 0)))
    print(json.dumps(requote_decision(500, 830, [0.0024, 0.0031], 9.0, 1)))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "selftest":
        selftest()
