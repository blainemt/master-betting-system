#!/usr/bin/env python3
"""Sample launch script used only to demonstrate preflight_gates.py.

It contains no trading logic, no live calls, and uses the exact Kalshi fee formula
(ceil(rate * contracts * price * (1 - price) * 100) / 100). The date cutoff below
is the locked holdout boundary; nothing after 2026-12-26 is referenced.
"""
from __future__ import annotations

import math

HOLDOUT_MAX_DATE = "2026-12-26"
TAKER_RATE = 0.07


def taker_fee(contracts: int, price: float) -> float:
    cents = round(TAKER_RATE * contracts * price * (1.0 - price) * 100.0, 6)
    return math.ceil(cents - 1e-9) / 100.0


if __name__ == "__main__":
    # Smoke check: 10 contracts at 50c -> 18 cents.
    assert taker_fee(10, 0.50) == 0.18
    print("example_job ok")
