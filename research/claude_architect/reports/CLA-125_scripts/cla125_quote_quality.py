"""CLA-125 prototype: quote-width reliability rule for Kalshi leg probabilities.

STATUS: written, NOT executed. The CLA-125 runner refused the Python interpreter, so the
expected values in ``_TEST_VECTORS`` were worked out by hand from the same formulas. Run
``python3 cla125_quote_quality.py`` once before any use; a failing vector is a transcription
error in this file.

Research / shadow use only. Standard library only. Nothing in ``engine/`` or
``research/live_snipe/`` imports this module, and it places no orders and sends no RFQs.

What it does
------------
1. Classifies the selected-side quote of a leg by bid-ask width.
2. Returns the probability the leg should be ranked on: the mid, never the ask.
3. For a Protected (*PROT) YES leg, anchors on the standard twin's mid when the Protected
   book is wider than the cap (Protected stays mandatory; only the anchor changes).
4. Emits one shadow row per candidate leg (schema in the CLA-125 report, section 6.1).

Evidence (CLA-125 report, section 4): on 13,215 real Kalshi NBA legs the ask of a quote
8c or wider overstated the hit rate by 31 points at ask >= 0.85, the mid by 5 points, and
inside 4c the mid and the production probability score the same.
"""
from __future__ import annotations

import json
import math
from typing import Any, Mapping, Optional

TIGHT_C = 2      # width <= 2c
CAP_C = 4        # production cap (preplacement_gate.OOS_MAX_SPREAD = 0.04)
WRAPPER_C = 8    # width >= 8c: the ask carries no usable probability
EPS = 1e-9


def _num(x: Any) -> Optional[float]:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def side_quote(leg: Mapping[str, Any]) -> tuple[Optional[float], Optional[float]]:
    """(bid, ask) for the side the leg buys, in dollars per $1 contract.

    Accepts either selected-side fields (``bid``/``ask``) or raw YES-book fields
    (``yes_bid``/``yes_ask``), converting for NO legs: NO ask = 1 - YES bid.
    """
    side = str(leg.get("side", "yes")).lower()
    bid, ask = _num(leg.get("bid")), _num(leg.get("ask"))
    if bid is None or ask is None:
        yb, ya = _num(leg.get("yes_bid")), _num(leg.get("yes_ask"))
        if side == "yes":
            bid = bid if bid is not None else yb
            ask = ask if ask is not None else ya
        else:
            bid = bid if bid is not None else (None if ya is None else 1.0 - ya)
            ask = ask if ask is not None else (None if yb is None else 1.0 - yb)
    return bid, ask


def width_cents(bid: Optional[float], ask: Optional[float]) -> Optional[int]:
    if bid is None or ask is None:
        return None
    return int(round((ask - bid) * 100.0))


def quote_class(bid: Optional[float], ask: Optional[float]) -> str:
    """tight | ok | wide | wrapper | unknown | bad."""
    if ask is None or bid is None:
        return "unknown"
    if not (0.0 < bid <= ask < 1.0):
        return "bad"
    w = width_cents(bid, ask)
    if w <= TIGHT_C:
        return "tight"
    if w <= CAP_C:
        return "ok"
    if w < WRAPPER_C:
        return "wide"
    return "wrapper"


def anchor_probability(bid: Optional[float], ask: Optional[float]) -> Optional[float]:
    """Mid of the selected-side quote; None when there is no two-sided quote."""
    if quote_class(bid, ask) in ("unknown", "bad"):
        return None
    return 0.5 * (bid + ask)


def standard_twin_ticker(ticker: str) -> Optional[str]:
    """KXNBAREBPROT-26DEC21...-4  ->  KXNBAREB-26DEC21...-4 (None if not a Protected series)."""
    series, sep, rest = ticker.partition("-")
    if not sep or not series.upper().endswith("PROT"):
        return None
    return series[: -len("PROT")] + "-" + rest


def evaluate_leg(
    leg: Mapping[str, Any],
    twin: Optional[Mapping[str, Any]] = None,
) -> dict[str, Any]:
    """One shadow row. ``twin`` is the standard-series quote for a Protected YES leg."""
    bid, ask = side_quote(leg)
    qc = quote_class(bid, ask)
    p_mid = anchor_probability(bid, ask)
    series = str(leg.get("ticker", "")).split("-")[0].upper()
    is_prot = series.endswith("PROT")
    side = str(leg.get("side", "yes")).lower()

    p_rank, anchor_src = p_mid, "own_mid"
    twin_class = None
    if is_prot and side == "yes" and twin is not None:
        tb, ta = side_quote(twin)
        twin_class = quote_class(tb, ta)
        p_twin = anchor_probability(tb, ta)
        if twin_class in ("tight", "ok") and p_twin is not None:
            if qc in ("tight", "ok") and p_mid is not None:
                # Both books usable: a Protected leg cannot be less likely to pay than its twin.
                p_rank, anchor_src = max(p_mid, p_twin), "max_own_twin"
            else:
                p_rank, anchor_src = p_twin, "std_twin_mid"

    if qc in ("tight", "ok"):
        action = "pass"
    elif anchor_src == "std_twin_mid":
        action = "shadow_only_prot_twin"   # stays blocked by the 4c cap until section 6.3 passes
    elif qc == "unknown":
        action = "block_missing_bid"
    else:
        action = "block_width"

    prod_p = _num(leg.get("cal_p"))
    return {
        "schema": "cla125.quote_quality.v1",
        "ticker": leg.get("ticker"),
        "side": side,
        "sport": leg.get("sport"),
        "is_prot": is_prot,
        "bid": bid,
        "ask": ask,
        "width_c": width_cents(bid, ask),
        "quote_class": qc,
        "twin_ticker": standard_twin_ticker(str(leg.get("ticker", ""))) if is_prot else None,
        "twin_class": twin_class,
        "p_prod": prod_p,
        "p_rank": p_rank,
        "anchor_src": anchor_src if p_rank is not None else None,
        "prod_minus_rank": None if (prod_p is None or p_rank is None) else prod_p - p_rank,
        "action": action,
        "replacement_rule": "different_player_same_rung_class" if action != "pass" else None,
    }


_TEST_VECTORS = [
    # (leg, twin, expected subset)
    ({"ticker": "KXNBAPTS-X-25", "side": "no", "bid": 0.92, "ask": 0.94}, None,
     {"quote_class": "tight", "width_c": 2, "p_rank": 0.93, "action": "pass"}),
    ({"ticker": "KXNBAPTS-X-25", "side": "yes", "bid": 0.90, "ask": 0.94}, None,
     {"quote_class": "ok", "width_c": 4, "p_rank": 0.92, "action": "pass"}),
    ({"ticker": "KXNBAREB-X-6", "side": "yes", "bid": 0.88, "ask": 0.94}, None,
     {"quote_class": "wide", "width_c": 6, "p_rank": 0.91, "action": "block_width"}),
    ({"ticker": "KXNBAAST-X-4", "side": "no", "bid": 0.42, "ask": 0.93}, None,
     {"quote_class": "wrapper", "width_c": 51, "action": "block_width"}),
    ({"ticker": "KXNBAAST-X-4", "side": "yes", "ask": 0.93}, None,
     {"quote_class": "unknown", "p_rank": None, "action": "block_missing_bid"}),
    # NO leg from raw YES book: YES 0.07 / 0.10  ->  NO bid 0.90, NO ask 0.93
    ({"ticker": "KXNBA3PT-X-5", "side": "no", "yes_bid": 0.07, "yes_ask": 0.10}, None,
     {"quote_class": "ok", "width_c": 3, "p_rank": 0.915, "action": "pass"}),
    # Protected YES, own book 7c wide, twin 2c wide -> anchored on twin mid, still blocked
    ({"ticker": "KXNBAREBPROT-X-6", "side": "yes", "bid": 0.86, "ask": 0.93},
     {"ticker": "KXNBAREB-X-6", "side": "yes", "bid": 0.88, "ask": 0.90},
     {"quote_class": "wide", "p_rank": 0.89, "anchor_src": "std_twin_mid",
      "action": "shadow_only_prot_twin"}),
    # Protected YES, both books usable -> max of the two mids
    ({"ticker": "KXNBAREBPROT-X-6", "side": "yes", "bid": 0.90, "ask": 0.93},
     {"ticker": "KXNBAREB-X-6", "side": "yes", "bid": 0.88, "ask": 0.90},
     {"quote_class": "ok", "p_rank": 0.915, "anchor_src": "max_own_twin", "action": "pass"}),
]


def _self_test() -> None:
    for i, (leg, twin, want) in enumerate(_TEST_VECTORS):
        got = evaluate_leg(leg, twin)
        for k, v in want.items():
            g = got[k]
            ok = (g is None and v is None) or (
                isinstance(v, float) and g is not None and abs(g - v) < 1e-9
            ) or (not isinstance(v, float) and g == v)
            assert ok, f"vector {i}: {k} = {g!r}, expected {v!r}"
    assert standard_twin_ticker("KXNBAREBPROT-26DEC21CHIMIA-CHIJGIDDEY3-4") == \
        "KXNBAREB-26DEC21CHIMIA-CHIJGIDDEY3-4"
    assert standard_twin_ticker("KXNBAREB-26DEC21CHIMIA-CHIJGIDDEY3-4") is None
    print(json.dumps({"vectors": len(_TEST_VECTORS), "status": "ok"}))


if __name__ == "__main__":
    _self_test()
