#!/usr/bin/env python3
"""CLA-188 shadow prototype: devig methods and count-tail anchors for 90%+ legs.

STATUS: NOT EXECUTED. Python was refused in the authoring run (2026-12-27), so this
file has never been run. Every number in the CLA-188 report came from the jq programs
in README.md. First action for whoever picks this up:

    python3 cla188_devig_tail_shadow.py selftest

which must print "selftest ok". The golden values in selftest() are jq outputs.

Research only. This module reads nothing and writes nothing by itself; it places no
orders, opens no database and is imported by no production code. It is meant to be
called by a shadow logger that appends rows (schema: report section 11.4) to a file
nothing else reads.

Standing rules carried in code: six core sports only; a YES player prop must be a
*PROT series; no stake fields.
"""
from __future__ import annotations

import math
import sys
from typing import Iterable, Mapping, Optional, Sequence, Tuple

CORE_SPORTS = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
WIDTH_CAP_C = 5          # quote usable as a probability only at this width or tighter
FAV_SIDE_MIN = 0.85      # power devig mandatory at or above this raw implied price
AUDIT_CAP = 0.07         # mirrors prebet_audit.SHARP_DISAGREE_CAP (read 2026-12-27)

# MLB parameters fit on 2021-2024 (the values that priced the 2025 test season).
MLB_BIAS_RUNS = 0.44
MLB_ALPHA = 0.127

# NHL league table from 3,935 games (2023-24 to 2025-26): P(total <= K).
NHL_LEAGUE_CDF = {2: 1 - 0.9708, 3: 1 - 0.8668, 7: 0.7515, 8: 0.8247, 9: 0.9263, 10: 0.9532}
NHL_MIN_CONDITIONAL_GAMES = 300


# ----------------------------------------------------------------------------- devig
def devig_prop(q1: float, q2: float) -> float:
    """Proportional (what prewarm_pool._devig_two_way does today)."""
    return q1 / (q1 + q2)


def devig_add(q1: float, q2: float) -> float:
    """Additive. On a Kalshi quote (q1 = ask, q2 = 1 - bid) this is the mid."""
    return q1 - (q1 + q2 - 1.0) / 2.0


def devig_power(q1: float, q2: float, steps: int = 40) -> float:
    """Power method: q1**k with k solving q1**k + q2**k = 1 (bisection on [1, 6])."""
    if q1 + q2 <= 1.0000001:
        return q1
    lo, hi = 1.0, 6.0
    for _ in range(steps):
        k = (lo + hi) / 2.0
        if q1 ** k + q2 ** k > 1.0:
            lo = k
        else:
            hi = k
    return q1 ** ((lo + hi) / 2.0)


def devig_shin(q1: float, q2: float) -> float:
    """Shin, two-outcome closed form. Equals devig_add to floating-point precision."""
    s = q1 + q2
    if s <= 1.0000001:
        return q1
    m = q1 - q2
    z = ((s - 1.0) * (m * m - s)) / (s * (m * m - 1.0))
    return (math.sqrt(z * z + 4.0 * (1.0 - z) * q1 * q1 / s) - z) / (2.0 * (1.0 - z))


def kalshi_mid(ask: Optional[float], bid: Optional[float]) -> Optional[float]:
    """Mid of the own-side quote, or None when the quote is not usable."""
    if ask is None or bid is None or bid <= 0:
        return None
    if round(100 * (ask - bid)) > WIDTH_CAP_C:
        return None
    return (ask + bid) / 2.0


def consensus(values: Sequence[float]) -> Optional[float]:
    """Median across books. Stand-in for the live consensus(); swap in the live one."""
    v = sorted(x for x in values if x is not None)
    if not v:
        return None
    n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2.0


# ------------------------------------------------------------------------ count tails
def nb2_cdf(k: int, mu: float, alpha: float) -> float:
    """P(X <= k) for a negative binomial with mean mu and variance mu + alpha*mu**2."""
    if k < 0:
        return 0.0
    r = 1.0 / alpha
    lr = math.log(r / (r + mu))
    lm = math.log(mu / (r + mu))
    total = 0.0
    for x in range(int(k) + 1):
        total += math.exp(math.lgamma(x + r) - math.lgamma(r) - math.lgamma(x + 1) + r * lr + x * lm)
    return min(1.0, total)


def fit_mlb_params(rows: Iterable[Tuple[float, float]]) -> Tuple[float, float]:
    """rows = (effective_closing_total, final_total) from seasons strictly before the
    one being priced. Returns (bias, alpha) by moments, as in report section 7.1."""
    rows = list(rows)
    if not rows:
        raise ValueError("no training rows")
    bias = sum(f - t for t, f in rows) / len(rows)
    num = sum((f - t - bias) ** 2 - (t + bias) for t, f in rows)
    den = sum((t + bias) ** 2 for t, f in rows)
    alpha = num / den
    if alpha <= 0:
        raise ValueError("variance at or below the mean: NB2 does not apply")
    return bias, alpha


def mlb_tail_prob(eff_total: float, alt_line: float, side: str,
                  bias: float = MLB_BIAS_RUNS, alpha: float = MLB_ALPHA) -> float:
    """Probability that the leg wins. The market is 'Over alt_line' (alt_line ends in .5);
    side 'yes' wins when the final total is above the line, side 'no' when at or below."""
    mu = eff_total + bias
    k = math.floor(alt_line)             # total <= k  <=>  not over
    p_not_over = nb2_cdf(k, mu, alpha)
    return 1.0 - p_not_over if side == "yes" else p_not_over


def nhl_tail_prob(alt_line: float, side: str,
                  market_total: Optional[float] = None,
                  history: Optional[Sequence[Tuple[float, int]]] = None) -> Optional[float]:
    """Empirical P(leg wins) for 'Over alt_line'. history = (market_total, final_total)
    for games strictly earlier than this one. Uses games whose market total is within
    0.5 of this game's when there are at least NHL_MIN_CONDITIONAL_GAMES of them,
    otherwise the league table (which ignores the market total)."""
    k = math.floor(alt_line)
    p_not_over = None
    if market_total is not None and history:
        near = [f for (t, f) in history if t is not None and abs(t - market_total) <= 0.5]
        if len(near) >= NHL_MIN_CONDITIONAL_GAMES:
            p_not_over = sum(1 for f in near if f <= k) / len(near)
    if p_not_over is None:
        p_not_over = NHL_LEAGUE_CDF.get(k)
    if p_not_over is None:
        return None
    return 1.0 - p_not_over if side == "yes" else p_not_over


# ------------------------------------------------------------------------- shadow row
def leg_class(leg: Mapping) -> str:
    series = str(leg.get("series") or "")
    side = str(leg.get("side") or "").lower()
    if leg.get("is_player_prop"):
        if side == "yes":
            return "PROT_YES_FLOOR" if "PROT" in series else "OTHER"
        return "NO_CEILING"
    if series.endswith("TOTAL"):
        return "TAIL_TOTAL"
    if series.endswith("SPREAD"):
        return "ALT_SPREAD"
    return "OTHER"


def shadow_row(leg: Mapping, books: Mapping[str, Tuple[float, float]],
               p_tail_live: Optional[float] = None, p_tail_cand: Optional[float] = None,
               tail_model_live: Optional[str] = None, tail_model_cand: Optional[str] = None) -> dict:
    """books = {book: (q_leg, q_opp)} raw implied prices for the leg side and the other
    side, all stamped before the leg's selection time. Returns one row of the schema in
    report section 11.4. Raises on a non-core sport or an unprotected YES player prop."""
    sport = str(leg.get("sport") or "").lower()
    if sport not in CORE_SPORTS:
        raise ValueError("sport outside the six core sports: %r" % sport)
    series = str(leg.get("series") or "")
    side = str(leg.get("side") or "").lower()
    if leg.get("is_player_prop") and side == "yes" and "PROT" not in series:
        raise ValueError("YES player prop without *PROT: %r" % leg.get("ticker"))
    ask, bid = leg.get("ask"), leg.get("bid")
    cal_p = leg.get("cal_p")
    prop = consensus([devig_prop(a, b) for a, b in books.values()])
    power = consensus([devig_power(a, b) for a, b in books.values()])
    add = consensus([devig_add(a, b) for a, b in books.values()])
    q_med = consensus([a for a, _ in books.values()])

    def diff(sharp):
        return None if (cal_p is None or sharp is None) else round(cal_p - sharp, 6)

    d_live, d_cand = diff(prop), diff(power)
    return {
        "ts_utc": leg.get("ts_utc"), "slate_date": leg.get("slate_date"), "sport": sport,
        "ticker": leg.get("ticker"), "side": side, "venue": leg.get("venue", "kalshi"),
        "leg_class": leg_class(leg), "is_prot": "PROT" in series,
        "ask": ask, "bid": bid,
        "width_c": None if (ask is None or bid is None) else round(100 * (ask - bid)),
        "p_mid": kalshi_mid(ask, bid), "cal_p": cal_p,
        "n_sharp_books": len(books),
        "sharp_p_prop": prop, "sharp_p_power": power, "sharp_p_add": add,
        "fav_side": bool(q_med is not None and q_med >= FAV_SIDE_MIN),
        "tail_model_live": tail_model_live, "tail_model_cand": tail_model_cand,
        "p_tail_live": p_tail_live, "p_tail_cand": p_tail_cand,
        "main_line": leg.get("main_line"), "alt_line": leg.get("alt_line"),
        "mu": leg.get("mu"), "alpha": leg.get("alpha"),
        "audit_diff_live": d_live, "audit_diff_cand": d_cand,
        "audit_block_live": bool(d_live is not None and abs(d_live) > AUDIT_CAP),
        "audit_block_cand": bool(d_cand is not None and abs(d_cand) > AUDIT_CAP),
        "selected_live": bool(leg.get("selected_live")),
        "result": None, "graded_at_utc": None,
    }


# --------------------------------------------------------------------------- selftest
def selftest() -> None:
    def close(a, b, tol=1e-5):
        assert abs(a - b) <= tol, (a, b)

    # Golden values from jq (dv_rows.jsonl, last two rows): ask, bid -> q1 = ask, q2 = 1 - bid
    close(devig_prop(0.82, 0.20), 0.8039215686)
    close(devig_power(0.82, 0.20), 0.8131514063)
    close(devig_shin(0.82, 0.20), 0.81)
    close(devig_prop(0.99, 0.07), 0.9339622642)
    close(devig_power(0.99, 0.07), 0.9843991557)
    close(devig_shin(0.99, 0.07), 0.96)
    # Shin equals additive for two outcomes.
    for q1, q2 in ((0.93, 0.09), (0.60, 0.45), (0.985, 0.04)):
        close(devig_shin(q1, q2), devig_add(q1, q2), 1e-9)
    # Ordering on a favourite: proportional < additive < power < raw.
    q1, q2 = 0.965, 0.066
    assert devig_prop(q1, q2) < devig_add(q1, q2) < devig_power(q1, q2) < q1
    # No overround: every method returns the raw price.
    close(devig_power(0.9, 0.1), 0.9)
    close(devig_shin(0.9, 0.1), 0.9)
    # Mid rules.
    assert kalshi_mid(0.93, 0.91) is not None and kalshi_mid(0.99, 0.93) is None
    assert kalshi_mid(0.93, 0.0) is None
    # NB2: monotone, bounded, heavier right tail than a Poisson of the same mean.
    mu, al = 8.9, MLB_ALPHA
    prev = 0.0
    for k in range(0, 40):
        c = nb2_cdf(k, mu, al)
        assert prev <= c <= 1.0
        prev = c
    assert nb2_cdf(60, mu, al) > 0.9999
    pois = sum(math.exp(-mu + x * math.log(mu) - math.lgamma(x + 1)) for x in range(0, 14))
    assert nb2_cdf(13, mu, al) < pois
    # Leg direction.
    close(mlb_tail_prob(8.5, 12.5, "no") + mlb_tail_prob(8.5, 12.5, "yes"), 1.0, 1e-12)
    close(nhl_tail_prob(9.5, "no"), 0.9263)
    close(nhl_tail_prob(2.5, "yes"), 0.9708)
    # Standing rules.
    try:
        shadow_row({"sport": "soccer"}, {})
        raise AssertionError("non-core sport accepted")
    except ValueError:
        pass
    try:
        shadow_row({"sport": "nba", "series": "KXNBAPTS", "side": "yes", "is_player_prop": True}, {})
        raise AssertionError("unprotected YES prop accepted")
    except ValueError:
        pass
    row = shadow_row({"sport": "ncaab", "series": "KXNCAAMBSPREAD", "side": "no", "ask": 0.95,
                      "bid": 0.93, "cal_p": 0.97}, {"pinnacle": (0.965, 0.066)})
    assert row["leg_class"] == "ALT_SPREAD" and row["fav_side"] is True
    assert row["sharp_p_power"] > row["sharp_p_prop"]
    print("selftest ok")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "selftest":
        selftest()
    else:
        print(__doc__)
