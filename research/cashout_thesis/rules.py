#!/usr/bin/env python3
"""GB-218 candidate cash-out rules (preregistered in PREREG_ADDENDUM_1.md)."""
from __future__ import annotations

VETO_MARGIN = 0.05


def _veto(tp, ratio):
    return tp is not None and tp >= ratio + VETO_MARGIN


def _risk(tp, net, payout):
    return (1.0 - tp) * net > (payout - net)


def rule(name, tp, net, payout, stake, legs_remaining=None, min_left=None, dead_leg=False):
    """Return True if the rule says CASH_OUT. tp = our live ticket p."""
    if net is None or net <= 0 or tp is None or payout <= 0:
        return False
    ratio = net / payout
    v = _veto(tp, ratio)
    if name == "H1":
        return ratio >= 0.75 and not v
    if name == "H2":
        return ratio >= 0.80 and not v
    if name == "H3":
        return ratio >= 0.85 and not v
    if name == "H4":
        return ratio >= 0.90 and not v
    if name == "H5":
        if v:
            return False
        if ratio >= 0.85:
            return True
        return ratio >= 0.80 and _risk(tp, net, payout)
    if name == "H6":
        hold_ev = tp * payout
        r1 = net >= 1.10 * hold_ev and net > stake and tp < 0.85
        r2 = dead_leg and net > stake
        guard = (payout / stake >= 20 if stake > 0 else False) and tp >= 0.50 and not dead_leg
        return (r1 or r2) and not guard
    if name == "H7":
        return ratio >= 0.75 and _risk(tp, net, payout) and not v
    if name == "H8":
        floor = 0.75
        if (legs_remaining or 0) >= 3 or (min_left or 0) >= 20:
            floor = 0.70
        if (legs_remaining or 0) <= 1 and min_left is not None and min_left < 10:
            floor = 0.80
        return ratio >= floor and _risk(tp, net, payout) and not v
    raise ValueError(name)


RULES = ["H1", "H2", "H3", "H4", "H5", "H6", "H7", "H8"]
