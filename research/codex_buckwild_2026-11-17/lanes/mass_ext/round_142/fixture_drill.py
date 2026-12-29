#!/usr/bin/env python3
"""Synthetic-only R141 arithmetic drill. No file/network access and no cohort loader.

Not a settlement authenticator or a production grader. Do not use on real or
sealed observations; release and all independent authentication gates still apply.
"""
import math
from decimal import Decimal, ROUND_CEILING

D = Decimal


def fee(ask, rounded=False):
    p = D(str(ask))
    if not D('0') <= p <= D('1'):
        raise ValueError('invalid ask')
    value = D('.07') * p * (1-p)
    return (value * 100).to_integral_value(rounding=ROUND_CEILING) / 100 if rounded else value


def pair(winner_yes, spread_yes, asks, direction, stress='0', rounded=False):
    """Return payoff, total cost, profit, ROI for a hypothetical binary game.

    A: winner YES + spread NO; B: winner NO + spread YES.
    None signals a hypothetical void and is excluded, not treated as a loss.
    """
    if winner_yes is None or spread_yes is None:
        return None
    if type(winner_yes) is not int or type(spread_yes) is not int or winner_yes not in (0, 1) or spread_yes not in (0, 1):
        raise ValueError('nonbinary')
    if spread_yes > winner_yes:
        raise ValueError('logical nesting failure')
    if direction not in ('A', 'B') or len(asks) != 2:
        raise ValueError('bad direction or asks')
    delta = D(str(stress))
    if not delta.is_finite() or delta < 0:
        raise ValueError('bad stress')
    ps = [D(str(a)) + delta for a in asks]
    if any(not p.is_finite() or p <= 0 or p > 1 for p in ps):
        raise ValueError('ineligible stressed ask')
    payoff = D(winner_yes + 1-spread_yes if direction == 'A' else 1-winner_yes+spread_yes)
    cost = sum((p + fee(p, rounded) for p in ps), D(0))
    profit = payoff - cost
    return payoff, cost, profit, profit/cost


def adjust_two(pvals):
    """BH and BY adjusted p-values for the two planned slots, including p=1."""
    if len(pvals) != 2 or any(not math.isfinite(p) or p < 0 or p > 1 for p in pvals):
        raise ValueError('exactly two valid p values required')
    order = sorted(range(2), key=lambda i:pvals[i])
    out = []
    for harmonic in (1, 1.5):
        q = [0.0, 0.0]
        q[order[1]] = min(1.0, pvals[order[1]] * harmonic)
        q[order[0]] = min(q[order[1]], pvals[order[0]] * 2 * harmonic)
        out.append(q)
    return tuple(out)
