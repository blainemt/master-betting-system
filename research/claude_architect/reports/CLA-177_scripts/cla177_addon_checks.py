"""cla177_addon_checks.py -- PROTOTYPE ONLY. Never executed (the research runner refuses Python).

Shadow checks for add-on legs on Kalshi combo tickets, from report
cla-177_walk_forward_validation_findings.md, section 6.

Reads nothing and writes nothing. Standard library only. Not wired to any
production module. Protected Picks stays on and *PROT stays mandatory on every
YES player prop; these checks only flag legs, they never loosen a rule.
"""
import math

KNOTS = (math.log(20), math.log(300), math.log(3000))
SLOPES_MARKUP = (0.149, 0.284, 0.407)   # refit on 344 real tickets, Oct 21 - Dec 26 2026
STACK_COEF = 0.058                      # shadow telemetry only (leave-one-day-out SE 0.015)


def zone_slope(u: float) -> float:
    """Marginal credit for one more unit of log posted multiple: 1.000 / 0.851 / 0.567 / 0.160."""
    s = 1.0
    for k, b in zip(KNOTS, SLOPES_MARKUP):
        if u >= k:
            s -= b
    return round(s, 3)


def curve_markup(u: float) -> float:
    """Expected ln(price / product of asks)."""
    return sum(b * max(u - k, 0.0) for k, b in zip(KNOTS, SLOPES_MARKUP))


def stack_term(u: float, n_legs: int, n_games: int) -> float:
    """Shadow-only extra markup for concentration on long tickets."""
    return STACK_COEF * max(u - KNOTS[0], 0.0) * math.log(n_legs / n_games)


def tick(price: float) -> float:
    return 0.0001 if price < 0.00995 else 0.001


def expected_price(asks: list[float]) -> float:
    u = -sum(math.log(a) for a in asks)
    p = math.exp(-u + curve_markup(u))
    t = tick(p)
    return math.ceil(p / t - 1e-9) * t


def stage_of(legs: list[dict]) -> None:
    """legs: dicts with 'ask' and 'game'. Adds 'rank' and 'stage' in place."""
    by_game: dict[str, list[dict]] = {}
    for leg in legs:
        by_game.setdefault(leg["game"], []).append(leg)
    for group in by_game.values():
        group.sort(key=lambda l: (-l["ask"], l.get("ticker", "")))
        for i, leg in enumerate(group, start=1):
            leg["rank"] = i
            leg["stage"] = "solo" if len(group) == 1 else ("first" if i == 1 else "added")


def check_addon(core_asks: list[float], leg: dict, price_before: float) -> dict:
    """leg: {'ask', 'p_hit', 'game', 'is_yes_prop', 'is_prot', 'cls', 'sport'}.

    core_asks are the legs already needed to reach the rung. The add-on is judged
    against the zone the ticket is in before it is added.
    """
    u = -sum(math.log(a) for a in core_asks)
    s = zone_slope(u)
    need = leg["ask"] ** s
    lift_ln = s * -math.log(leg["ask"])
    moved = math.floor((price_before - price_before * math.exp(-lift_ln)) / tick(price_before) + 1e-9)
    flags = []
    if leg["is_yes_prop"] and not leg["is_prot"]:
        flags.append("PROT_MISSING")
    if leg["sport"] == "NCAAB" and leg["cls"] == "game_total":
        flags.append("POOL_EXCLUDED")
    if leg["p_hit"] < need:
        flags.append("ADDON_BELOW_BREAKEVEN")
    if moved == 0:
        flags.append("ADDON_SUBTICK")
    if leg["ask"] >= 0.985:
        flags.append("ADDON_ASK_985")
    return {
        "zone_slope": s,
        "need_hit": round(need, 4),
        "lift_ln": round(lift_ln, 4),
        "ticks_moved": moved,
        "flags": flags,
        "shadow_decision": "drop" if flags else "keep",
    }


def surcharge(p_with: float, p_without: float, ask: float) -> float:
    """Log surcharge of one added leg from a bracketed re-quote; 0 means full credit."""
    return math.log(p_with / p_without) - math.log(ask)


def quote_sanity(quotes: list[float], asks: list[float]) -> dict:
    q = sorted(quotes)
    best = q[0]
    resid = math.log(best) - math.log(expected_price(asks))
    gap2 = math.log(q[1] / best) if len(q) > 1 else None
    thin = len(q) < 2 or resid > 0.30 or (gap2 is not None and gap2 > 0.50)
    return {"best": best, "resid": round(resid, 4), "gap2": gap2, "n_quotes": len(q), "QUOTE_THIN": thin}


# Golden values for whoever ports and runs this (computed with jq, not with this file):
#   zone_slope(ln 1000)            -> 0.567
#   curve_markup(ln 1000)          -> 0.925
#   0.92 ** 0.567                  -> 0.9538
#   0.94 ** 0.567                  -> 0.9655
#   expected_price([0.85] * 10)    -> 0.197
#   92c add-on at $0.0018, s=0.567 -> lift_ln 0.0473, ticks_moved 0
