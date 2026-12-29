"""CLA-485 shadow prototype: knee cap (R1'), like-for-like YES-floor swap (R4'),
placed-leg G1 regime gate, and the shadow row writer.

Research only. Pure functions, no I/O, no network, never quotes, RFQs or places.
NOTE: python3 was not permitted in the CLA-485 worker session, so this module was
NOT executed there. Every number in the report comes from the jq passes in
passes.md, which implement the same logic. Run test_ section before any use.

Inputs are plain dicts:
  leg = {"m": ticker, "s": "yes"|"no", "a": side ask (0-1), "cls": PROT_YES|NO_CEIL|
         YES_PROP|TAIL|ML, "sp": nba|nfl|nhl|cfb|mlb|cbb, "d": "YYYY-MM-DD",
         "y": 1|0|None (outcome; only for scoring after settlement)}
"""
from __future__ import annotations

import math
from typing import Iterable, Optional

SCHEMA = "cla485_rfq_followthrough_v1"

# CLA-454 full-sample net-fill curve (fills through Dec 26). Refit daily on earlier slates only.
BETA_CLA454 = (0.12943068335691782, 0.8465853562898658, 0.11750751572615353,
               -0.34353756867945245, -0.6245766134278312)
KNOTS = (20.0, 300.0, 3000.0)
FEE_GROSS_TO_NET = 1.07          # ledger fill_multiple on Dec 27 rows is gross (1/price)
KNEE_SLOPE = 0.25                # R1': stop adding legs where d ln g / d ln M falls below this
KNEE_DEFAULT = 3000.0            # posted multiple; replaced by knee_posted() when refit
SWAP_BANDS = (0.02, 0.04, 0.06)  # ask-matching half-widths, widen until >= SWAP_MIN_N candidates
SWAP_MIN_N = 5
G1_TRAIL_SLATES = 3
G1_MIN_N = 60
G1_GAP = -0.025                  # trailing YES-floor (85-96c) hit - ask at or below this => ON


def _pos(x: float) -> float:
    return x if x > 0 else 0.0


def ln_g(posted: float, beta=BETA_CLA454) -> float:
    """Net fill (log) at posted multiple; running-max envelope via the 3,000x cap
    (the fitted slope above 3,000x is -0.004, i.e. flat)."""
    u = math.log(min(posted, KNOTS[2]))
    b0, b1, b2, b3, b4 = beta
    return (b0 + b1 * u + b2 * _pos(u - math.log(KNOTS[0]))
            + b3 * _pos(u - math.log(KNOTS[1])) + b4 * _pos(u - math.log(KNOTS[2])))


def local_slope(posted: float, beta=BETA_CLA454) -> float:
    b0, b1, b2, b3, b4 = beta
    if posted >= KNOTS[2]:
        return max(0.0, b1 + b2 + b3 + b4)
    s = b1
    if posted > KNOTS[0]:
        s += b2
    if posted > KNOTS[1]:
        s += b3
    return s


def knee_posted(beta=BETA_CLA454, lo: float = 20.0, hi: float = 1e5) -> float:
    """Smallest posted multiple whose local slope is below KNEE_SLOPE."""
    m = lo
    while m < hi:
        if local_slope(m, beta) < KNEE_SLOPE:
            return m
        m *= 1.05
    return hi


def posted(legs: Iterable[dict]) -> float:
    p = 1.0
    for l in legs:
        p *= 1.0 / float(l["a"])
    return p


def build_rung_with_knee(ordered_legs: list, target_posted: Optional[float], knee: float,
                         min_legs: int = 2) -> dict:
    """R1': same safest-first growth as fast_parlay_placer.build_ladder, but the rung
    (including the top rung, which today takes every leg) stops before posted exceeds
    the knee. Returns the chosen legs and flags; never quotes."""
    chosen, flags = [], []
    for l in ordered_legs:
        nxt = posted(chosen + [l])
        if len(chosen) >= min_legs and nxt > knee:
            flags.append("KNEE_CAP")
            break
        chosen.append(l)
        if target_posted is not None and len(chosen) >= min_legs and nxt >= target_posted:
            break
    return {"legs": chosen, "posted": posted(chosen), "flags": flags}


def is_r4_leg(l: dict) -> bool:
    """The leg class R4 removes: YES player prop under 96c (PROT_YES < 0.96)."""
    return l["cls"] == "PROT_YES" and l.get("a") is not None and float(l["a"]) < 0.96 \
        and l["sp"] != "cbb"


def is_compliant_swap(l: dict) -> bool:
    """Swap-in candidates that pass today's standing rules on their own."""
    if l["sp"] == "cbb":
        return False
    if l["cls"] == "PROT_YES":
        return float(l["a"]) >= 0.96
    return l["cls"] in ("NO_CEIL", "TAIL", "ML")   # unprotected YES props never allowed


def swap_candidates(leg: dict, pool: list, ticket_markets: set, bands=SWAP_BANDS,
                    min_n: int = SWAP_MIN_N) -> list:
    """Same-slate compliant legs within the narrowest ask band holding >= min_n legs,
    excluding markets already on the ticket. Never a tighter rung on the same player:
    callers must also drop candidates whose player token matches `leg` (team+token key,
    CLA-438)."""
    for w in bands:
        c = [x for x in pool if is_compliant_swap(x) and abs(float(x["a"]) - float(leg["a"])) <= w + 1e-4
             and (x["m"] + x["s"]) not in ticket_markets]
        if len(c) >= min_n:
            return c
    return []


def g1_gate(slate_gaps: list, date: str) -> bool:
    """Placed-leg G1: slate_gaps = [(date, n, mean(hit - ask))] of unique YES floors at
    85-96c, sorted by date. ON if the previous 3 slates (strictly before `date`) have
    n >= 60 and pooled gap <= -2.5 pp."""
    prev = [g for g in slate_gaps if g[0] < date][-G1_TRAIL_SLATES:]
    n = sum(g[1] for g in prev)
    if n < G1_MIN_N:
        return False
    gap = sum(g[1] * g[2] for g in prev) / n
    return gap <= G1_GAP


def shadow_row(ticket_id: str, slate: str, legs: list, stake: float, knee: float,
               g1_on: bool, pool: list, q_wf: dict, quote_fill_gross: Optional[float] = None) -> dict:
    """One shadow row per candidate ticket. q_wf maps (m, s) -> walk-forward leg prob."""
    mk = {l["m"] + l["s"] for l in legs}
    p_before = 1.0
    for l in legs:
        p_before *= q_wf.get((l["m"], l["s"]), float(l["a"]))
    swaps = []
    if g1_on:
        for l in legs:
            if is_r4_leg(l):
                c = swap_candidates(l, pool, mk)
                swaps.append({"m": l["m"], "a": l["a"], "n_cand": len(c),
                              "best": (max(c, key=lambda x: q_wf.get((x["m"], x["s"]), x["a"]))["m"]
                                       if c else None)})
    M = posted(legs)
    return {
        "schema": SCHEMA, "ticket": ticket_id, "slate": slate, "n_legs": len(legs),
        "posted": M, "pred_fill_net": math.exp(ln_g(M)), "local_slope": local_slope(M),
        "knee": knee, "flags": {"KNEE_CAP": M > knee, "G1_ON": g1_on,
                                 "R4_LEGS": sum(is_r4_leg(l) for l in legs),
                                 "R4_UNSWAPPABLE": sum(1 for s in swaps if s["n_cand"] == 0)},
        "swaps": swaps, "p_win_before": p_before,
        "quote_fill_gross": quote_fill_gross, "stake": stake,
        "outcome": None,   # filled only after settlement: won_actual, legs_hit, swap_legs_hit
    }


if __name__ == "__main__":   # minimal self-checks on synthetic inputs
    assert abs(math.exp(ln_g(3000)) - 816.7) < 1.0
    assert abs(math.exp(ln_g(30000)) - math.exp(ln_g(3000))) < 1e-9
    k = knee_posted()
    assert 300 < k <= 3000 * 1.05, k
    legs = [{"m": "M%d" % i, "s": "no", "a": 0.9, "cls": "NO_CEIL", "sp": "nba"} for i in range(120)]
    r = build_rung_with_knee(legs, None, KNEE_DEFAULT)
    assert r["posted"] <= KNEE_DEFAULT and "KNEE_CAP" in r["flags"]
    assert g1_gate([("2026-12-20", 100, -0.04), ("2026-12-21", 50, -0.02)], "2026-12-22")
    assert not g1_gate([("2026-12-20", 30, -0.10)], "2026-12-22")
    print("ok")
