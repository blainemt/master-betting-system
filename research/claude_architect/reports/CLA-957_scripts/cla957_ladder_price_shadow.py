"""CLA-957 shadow layer: leg probability from a Kalshi quote, with a ladder cross-check.

Schema: cla957.pricing_ladder_shadow.v1

UNEXECUTED. The research runner refused python3, so this file was written against the jq
programs in README.md and has not been run. Before anything reads its output, run
    python3 cla957_ladder_price_shadow.py
and confirm the self-test prints "ok" (golden values come from the jq run on
KXNBA1HTOTAL-26DEC01ATLMIA, quoted in the report, section 9.3).

Research and shadow only. It reads quotes handed to it, writes nothing but the rows it returns,
places no order, sends no RFQ and opens no database.

Rules encoded (report section 9):
  R1  p_leg = mid of a two-sided own-side quote. Never the ask, never a devig of the two asks.
  R2  A one-sided book (bid under 0.30, or no bid) has no leg probability: UNPRICED.
  R3  A quote 6c or wider keeps p_leg = mid, logs the 4-neighbour ladder value beside it,
      and is marked WIDE_QUOTE (shadow lead S957-1: nothing acts on the ladder value).
  R4  Flags only: TOP_BAND_96, RICH_VS_LADDER, CHEAP_VS_LADDER.
  R5  Ticket row: spread retention = prod(mid) / prod(ask), and its dollar cost.
"""

from __future__ import annotations

import math
from statistics import NormalDist

SCHEMA = "cla957.pricing_ladder_shadow.v1"
CORE_SPORTS = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
TIGHT_MAX_C = 5          # cents; a quote this wide or tighter is "tight"
FIT_MAX_C = 6            # cents; neighbours wider than this are not used in a ladder fit
ONE_SIDED_BID = 0.30     # own-side bid under this is an empty book (CLA-470, CLA-637)
LADDER_GAP = 0.015       # |p_leg - p_ladder4| that raises a ladder flag
_N = NormalDist()


def _clip(x: float, lo: float, hi: float) -> float:
    return lo if x < lo else hi if x > hi else x


def _ols(points: list[tuple[float, float]]) -> tuple[float, float] | None:
    """Least-squares line z = a + b*x. None when fewer than 2 points or no spread in x."""
    n = len(points)
    if n < 2:
        return None
    xb = sum(p[0] for p in points) / n
    zb = sum(p[1] for p in points) / n
    sxx = sum((p[0] - xb) ** 2 for p in points)
    if sxx <= 0:
        return None
    b = sum((p[0] - xb) * (p[1] - zb) for p in points) / sxx
    return zb - b * xb, b


def ladder_p_over(target_strike: float, others: list[dict], k: int = 4) -> float | None:
    """P(stat > target_strike) from the k nearest other rungs of the same ladder.

    others: rungs of the SAME ladder at the SAME snapshot, excluding the target, each
            {"strike": float, "p_over_bid": float, "p_over_ask": float}.
    A rung is usable when it is two-sided, at most FIT_MAX_C wide and its mid is in [0.02, 0.98].
    Needs at least 3 usable rungs (the walk-forward test used the 4 nearest).
    """
    cand = []
    for r in others:
        bid, ask = r["p_over_bid"], r["p_over_ask"]
        if bid <= 0.001 or ask >= 0.999:
            continue
        if round((ask - bid) * 100) > FIT_MAX_C:
            continue
        mid = (bid + ask) / 2
        if not 0.02 <= mid <= 0.98:
            continue
        cand.append((r["strike"], _N.inv_cdf(mid)))
    if len(cand) < 3:
        return None
    cand.sort(key=lambda p: abs(p[0] - target_strike))
    fit = _ols(cand[:k])
    if fit is None:
        return None
    a, b = fit
    return _clip(_N.cdf(a + b * target_strike), 0.003, 0.997)


def price_leg(leg: dict, ladder_others: list[dict] | None = None) -> dict:
    """One shadow row for one candidate leg.

    leg: {"ticker", "sport", "side" ("yes"/"no"), "ask", "bid" (own side, None if absent),
          "strike" (optional), "is_yes_player_prop" (bool), "is_prot" (bool)}
    ladder_others: see ladder_p_over; pass None when the market has no ladder.
    """
    if leg["sport"] not in CORE_SPORTS:
        raise ValueError("out of scope sport: %s" % leg["sport"])
    flags: list[str] = []
    ask, bid = leg["ask"], leg.get("bid")
    row = {"schema": SCHEMA, "ticker": leg["ticker"], "sport": leg["sport"], "side": leg["side"],
           "ask": ask, "bid": bid, "p_leg": None, "p_ladder4": None, "width_c": None,
           "quote_class": None, "flags": flags, "action": "shadow_only", "result": None}

    # Standing rule: every YES player prop must be a *PROT market.
    if leg.get("is_yes_player_prop") and not leg.get("is_prot"):
        flags.append("YES_PROP_NOT_PROT")

    if bid is None or bid < ONE_SIDED_BID:
        row["quote_class"] = "one_sided"
        flags.append("UNPRICED_ONE_SIDED")        # R2: no probability, never the ask
        return row

    width_c = round((ask - bid) * 100)
    p_leg = (ask + bid) / 2                        # R1
    row.update(width_c=width_c, p_leg=round(p_leg, 4),
               quote_class="tight" if width_c <= TIGHT_MAX_C else "wide")
    if width_c > TIGHT_MAX_C:
        flags.append("WIDE_QUOTE")                 # R3
    if p_leg >= 0.96:
        flags.append("TOP_BAND_96")                # watch item W957-2, log only

    if ladder_others is not None and leg.get("strike") is not None:
        p_over = ladder_p_over(leg["strike"], ladder_others)
        if p_over is not None:
            p_lad = p_over if leg["side"] == "yes" else 1 - p_over
            row["p_ladder4"] = round(p_lad, 4)
            if p_leg - p_lad >= LADDER_GAP:
                flags.append("RICH_VS_LADDER")
            elif p_leg - p_lad <= -LADDER_GAP:
                flags.append("CHEAP_VS_LADDER")
    return row


def ticket_row(ticket_id: str, stake_dollars: float, legs: list[dict]) -> dict:
    """Spread retention of a ticket. Reported, never acted on.

    legs: rows from price_leg. Legs with no p_leg are counted but left out of the products.
    """
    priced = [l for l in legs if l["p_leg"] is not None]
    ln_ret = sum(math.log(l["p_leg"] / l["ask"]) for l in priced)
    mult_ask = math.exp(-sum(math.log(l["ask"]) for l in priced)) if priced else None
    mult_mid = math.exp(-sum(math.log(l["p_leg"]) for l in priced)) if priced else None
    return {"schema": SCHEMA, "ticket_id": ticket_id, "stake_dollars": stake_dollars,
            "n_legs": len(legs), "n_priced": len(priced),
            "n_wide": sum(1 for l in legs if "WIDE_QUOTE" in l["flags"]),
            "n_unpriced": sum(1 for l in legs if "UNPRICED_ONE_SIDED" in l["flags"]),
            "yes_prop_not_prot": any("YES_PROP_NOT_PROT" in l["flags"] for l in legs),
            "p_all_hit_at_mid": math.exp(sum(math.log(l["p_leg"]) for l in priced)) if priced else None,
            "spread_retention": math.exp(ln_ret) if priced else None,
            "spread_cost_dollars": (stake_dollars * (mult_mid - mult_ask)) if priced else None,
            "action": "shadow_only"}


def dabble_slip_ok(legs: list[dict]) -> bool:
    """A Dabble slip is always exactly 16 legs."""
    return len(legs) == 16


def _selftest() -> None:
    # KXNBA1HTOTAL-26DEC01ATLMIA, YES bid/ask per strike (report 9.3). Target: NO Over 137.5.
    ladder = {103.5: (0.91, 0.95), 105.5: (0.89, 0.91), 107.5: (0.85, 0.87), 109.5: (0.81, 0.82),
              111.5: (0.77, 0.80), 113.5: (0.72, 0.74), 115.5: (0.67, 0.69), 117.5: (0.61, 0.62),
              119.5: (0.54, 0.56), 121.5: (0.49, 0.50), 123.5: (0.41, 0.43), 125.5: (0.35, 0.37),
              127.5: (0.29, 0.32), 129.5: (0.23, 0.26), 131.5: (0.18, 0.21), 133.5: (0.13, 0.17),
              135.5: (0.07, 0.12), 137.5: (0.06, 0.10), 139.5: (0.03, 0.08)}
    others = [{"strike": k, "p_over_bid": b, "p_over_ask": a} for k, (b, a) in ladder.items() if k != 137.5]
    leg = {"ticker": "KXNBA1HTOTAL-26DEC01ATLMIA-138", "sport": "nba", "side": "no",
           "ask": 0.94, "bid": 0.90, "strike": 137.5}
    row = price_leg(leg, others)
    assert row["p_leg"] == 0.92 and row["width_c"] == 4 and row["quote_class"] == "tight", row
    assert abs(row["p_ladder4"] - 0.9245) < 0.002, row          # jq value 0.92447
    assert row["flags"] == [], row
    one = price_leg({"ticker": "X", "sport": "nba", "side": "yes", "ask": 0.95, "bid": 0.05,
                     "is_yes_player_prop": True, "is_prot": True})
    assert one["p_leg"] is None and "UNPRICED_ONE_SIDED" in one["flags"], one
    t = ticket_row("T", 10.0, [dict(row) for _ in range(16)])
    assert abs(t["spread_retention"] - (0.92 / 0.94) ** 16) < 1e-9, t
    assert dabble_slip_ok([0] * 16) and not dabble_slip_ok([0] * 15)
    print("ok")


if __name__ == "__main__":
    _selftest()
