"""Offline venue arithmetic; no application dependencies or network access."""
from decimal import Decimal, ROUND_CEILING
import math


def kalshi_cost(ask):
    """One-contract general taker cost; PARLAY_MATH_DEEP.md § Kalshi.

    Matches models.lab.kalshi_alt.fee's ceil-to-cent rounding. Actual series
    fees may differ; separate contracts are not a combo ticket.
    """
    p = Decimal(str(ask))
    if not 0 < p < 1:
        raise ValueError('executable ask required')
    fee = (Decimal('.07') * p * (1-p) * 100).to_integral_value(rounding=ROUND_CEILING) / 100
    return float(p + fee)


def kalshi_break_even(ask):
    """P(win) required for a $1 settlement; § Kalshi."""
    return kalshi_cost(ask)


def kalshi_ev(p, ask):
    """Net EV per dollar of cash risked, including fees; § Kalshi."""
    if not 0 <= p <= 1:
        raise ValueError('probability outside [0, 1]')
    return p / kalshi_cost(ask) - 1


def dabble_leg_break_even(over, under):
    """No-vig Over proxy, or None; DABBLE_PRICING.md § Probability and
    conservative entry policy. This is NOT entry break-even: actual entry
    payout and dependence determine that separately (PARLAY_MATH § Dabble /
    PrizePicks). Eligibility remains conditional on actual standard 1.0x.
    """
    if over is None or under is None:
        return None
    over, under = float(over), float(under)
    if not all(math.isfinite(d) and d > 1 for d in (over, under)):
        return None
    p = (1/over) / (1/over + 1/under)
    return p if max(abs(over-2), abs(under-2)) <= .050001 and abs(p-.5) <= .020001 else None


def sportsbook_break_even(american):
    """American implied probability; PARLAY_MATH § Dabble / PrizePicks."""
    a = float(american)
    if not math.isfinite(a) or abs(a) < 100:
        raise ValueError('American odds must have magnitude >= 100')
    return 100/(a+100) if a > 0 else -a/(100-a)


def parlay_payout(decimals):
    """Gross all-hit return; § Dabble / PrizePicks; only multiplicative prices."""
    ds = list(map(float, decimals))
    if not ds or any(not math.isfinite(d) or d <= 1 for d in ds):
        raise ValueError('positive decimal prices > 1 required')
    return math.prod(ds)


def break_even_table():
    """Venue contracts; see PARLAY_MATH §§ Kalshi, Dabble / PrizePicks."""
    return {'kalshi': 'ask + rounded general taker fee, $1 settlement',
            'sportsbook': '1 / decimal return; parlay: 1 / actual gross payout',
            'dabble': 'leg function returns eligible no-vig Over proxy, not entry BE; '
                      'all-hit entry BE=1/D; equal independent leg BE=D**(-1/n)',
            'prizepicks': 'actual product schedule required; no long-ticket extrapolation'}
