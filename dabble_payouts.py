"""Single source of truth for Dabble (US) payout tables and per-leg break-evens.

Tables live in data/dabble_payouts.json (loaded via picks.load_dabble_payouts); edit the JSON if Dabble
changes its tables. Sources and feed-field audit: research/edge_lab/DABBLE_PAYOUT.md.

Standard/boost combinations multiply; observed shield combinations use saved slips.
There is no confirmed universal two-pick All-In payout floor.
Price bands are inferred from Oct 21 slips; only the 116-125 band has medium
confidence. Other leg-count floors and two-shield floor behavior are unconfirmed.
"""
import functools
import math

DEFAULT_LEGS = 2
DEFAULT_MODE = 'all_in'
DEFAULT = (DEFAULT_LEGS, DEFAULT_MODE)
# Ticket-style chips shown on the top lists (leg count, mode); any size in the table works in break_even().
CHIPS = ((2, 'all_in'), (3, 'all_in'), (4, 'all_in'), (5, 'all_in'), (6, 'all_in'),
         (5, 'hedge'), (6, 'hedge'), (8, 'hedge'), (13, 'hedge'), (16, 'hedge'))
STANDARD = 'standard'
BOOSTED = 'boosted (inferred 1.1x tier)'
SHIELDED = 'shielded (inferred 0.9x tier)'
TIERS = dict(boost={1.1: 'confirmed', 1.2: 'confirmed', 1.5: 'confirmed'},
             shield={0.9: 'confirmed', 0.7: 'confirmed',
                     0.6: 'confirmed-by-slip', 0.5: 'confirmed-by-slip'})
TIER_MULTIPLIERS = {120.0: 1.1, -120.0: 0.9}
STANDARD_MAX_ABS = 115
PAYOUT_FLOOR = {}  # withdrawn 1:38 PM PT: 0.5x+0.6x paid 1.6x, so no simple 2.1x floor
# Observed 2-pick All-In payouts (US slips, Oct 21 2026), keyed by sorted multipliers. Combos with a shield
# are payout-UNKNOWN unless listed here; boosts with a standard partner are confirmed multiplicative.
OBSERVED_2PICK = {(1.0, 1.0): 3.0, (0.5, 1.0): 2.1, (0.6, 1.0): 2.1, (0.7, 1.0): 2.1, (0.9, 1.0): 2.7,
                  (0.5, 0.6): 1.6, (1.0, 1.1): 3.3, (1.0, 1.2): 3.6, (1.0, 1.5): 4.5}
TIER_BANDS = ((116, 125, 1.1, .9, 'medium'), (126, 135, 1.1, .7, 'low'),
              (136, 199, 1.2, .7, 'low'), (200, 259, 1.2, .6, 'low'),
              (260, float('inf'), 1.5, .5, 'low'))
INFERRED_FLAG = 'inferred Dabble price-to-tier band (Oct 21 2026); low confidence except 116-125'
ADJUSTED = 'non-standard price (possible boost/shield; multiplier unknown)'
SOURCES = {
    'payout_tables': 'https://help.dabblefantasy.com/en/articles/12124973-payout-calculations-for-voided-or-adjusted-picks',
    'adjusted_picks': 'https://help.dabblefantasy.com/en/articles/12007118-adjusted-picks-boosts-and-shields',
    'standard_1x': 'https://help.dabblefantasy.com/en/articles/17182592-20-000x-payouts-faq',
}


def tables():
    import picks
    return picks.load_dabble_payouts()


@functools.lru_cache(maxsize=None)
def break_even(n=DEFAULT_LEGS, mode=DEFAULT_MODE):
    """Per-leg hit probability at which a standard n-leg entry returns its stake (independent legs)."""
    table = tables()[mode].get(n)
    if table is None: return None
    table = {0: table} if mode == 'all_in' else table
    lo, hi = 0., 1.
    for _ in range(60):
        p = (lo+hi)/2
        ev = sum(math.comb(n, k)*p**(n-k)*(1-p)**k*v for k, v in table.items())
        if ev < 1: lo = p
        else: hi = p
    return (lo+hi)/2


def all_in_break_evens(): return {n: break_even(n, 'all_in') for n in sorted(tables()['all_in'])}
def hedge_break_evens(): return {n: break_even(n, 'hedge') for n in sorted(tables()['hedge'])}
DEFAULT_BREAK_EVEN = break_even()


def label(n, mode):
    be = break_even(n, mode)
    if be is None:
        return f"Dabble {n}-pick {mode.replace('_', ' ')} (PLACEHOLDER — payout unknown)"
    return f"Dabble {n}-pick {'All-In' if mode == 'all_in' else 'Hedge'} ({be:.1%})"


def chip_styles():
    """{chip label: (n, mode, break_even)} for the ticket-style filter."""
    return {label(n, m): (n, m, break_even(n, m)) for n, m in CHIPS if break_even(n, m) is not None}


def leg_tier(price, opposite):
    """Inferred tier from the larger absolute two-sided price; bands are configurable."""
    unknown = dict(multiplier=None, status=ADJUSTED, confidence='low', band=None)
    if price is None or opposite is None:
        return unknown
    size = max(abs(price), abs(opposite))
    if size <= STANDARD_MAX_ABS:
        return dict(multiplier=1.0, status=STANDARD, confidence='low', band='<=115')
    if price * opposite >= 0:
        return unknown
    for lo, hi, boost, shield, confidence in TIER_BANDS:
        if lo <= size <= hi:
            return dict(multiplier=boost if price > 0 else shield,
                        status=BOOSTED if price > 0 else SHIELDED,
                        confidence=confidence, band=f'{lo}-{hi:g}' if math.isfinite(hi) else f'>={lo}')
    return unknown


def leg_multiplier(price, opposite):
    tier = leg_tier(price, opposite)
    return tier['multiplier'], tier['status']


def floor_lifted(n, multipliers):
    multipliers = tuple(multipliers)
    base = tables()['all_in'].get(n)
    return bool(base is not None and all(m is not None for m in multipliers)
                and base * math.prod(multipliers) < PAYOUT_FLOOR.get(n, 0))


def payout_flags(n, multipliers=()):
    """Unconfirmed floor assumptions, separate from the numeric payout API."""
    if n != 2:
        return ['floor unknown for n!=2']
    return ['two-shield floor unconfirmed'] if sum(m is not None and m < 1 for m in multipliers) >= 2 else []


def entry_payout(n, mode='all_in', multipliers=()):
    """All-in entry return multiplier, assuming no same-game reduction."""
    multipliers = tuple(multipliers)
    base = tables().get(mode, {}).get(n) if mode == 'all_in' else None
    if base is None or any(m is None for m in multipliers):
        return None
    if n == 2 and len(multipliers) == 2:
        key = tuple(sorted(round(float(m), 2) for m in multipliers))
        if key in OBSERVED_2PICK: return OBSERVED_2PICK[key]
    if any(m < 1 for m in multipliers):
        return None  # shielded combination without an observed payout: unknown (not simply multiplicative)
    # Standard/boost legs: multiplicative (std+boost confirmed; boost+boost assumed).
    return base * math.prod(multipliers)


def entry_break_even_product(n, multipliers):
    """Required joint hit probability for an all-in entry."""
    payout = entry_payout(n, multipliers=multipliers)
    return 1 / payout if payout else None


def entry_ev(probs, multipliers, mode='all_in'):
    """Net expected return per stake, assuming independent legs."""
    probs = tuple(probs)
    payout = entry_payout(len(probs), mode, multipliers)
    return math.prod(probs) * payout - 1 if payout is not None else None


def leg_break_even(n=DEFAULT_LEGS, mode=DEFAULT_MODE, multiplier=1.0, others=None):
    """Conditional all-in break-even when other (probability, multiplier) pairs are given.

    Otherwise use the reference partner approximation: partners are exactly at
    standard symmetric break-even. Dividing by multiplier for hedge is approximate.
    """
    if multiplier is None:
        return None
    if others is not None:
        others = tuple(others)
        payout = entry_payout(n, mode, (multiplier,) + tuple(m for _, m in others))
        if payout is None or any(p is None for p, _ in others):
            return None
        denominator = payout * math.prod(p for p, _ in others)
        return min(1.0, 1 / denominator) if denominator > 0 else 1.0
    be = break_even(n, mode)
    if mode == 'all_in' and be is not None:
        return leg_break_even(n, mode, multiplier, [(be, 1.0)] * (n - 1))
    return min(1.0, be / multiplier) if be is not None else None


def leg_is_positive(p, m, n=2, mode='all_in'):
    """Positive entry EV alongside standard break-even reference partners."""
    be = break_even(n, mode)
    if m is None or be is None:
        return False
    if mode == 'all_in':
        return entry_ev([p] + [be] * (n-1), [m] + [1.] * (n-1)) > 0
    return p * m > be


def classify(price, opposite):
    """Backward-compatible (status, per-leg break-even) classification."""
    multiplier, status = leg_multiplier(price, opposite)
    return status, DEFAULT_BREAK_EVEN if status == STANDARD else leg_break_even(multiplier=multiplier)


def payout_notice(n, mode='hedge'):
    """Display provenance without treating a saved table as venue confirmation."""
    if tables().get(mode, {}).get(n) is None:
        return (f'PLACEHOLDER — {n}-pick {mode.replace("_", " ")} official payout table '
                'unverified / missing from saved JSON. Payout unknown. '
                'Blaine must confirm in the Dabble app, including partial hits.')
    return (f'{n}-pick {mode.replace("_", " ")} multipliers come from the saved Help Center table; '
            'official current payouts are unverified. Blaine must confirm in the Dabble app '
            'before entry, especially partial-hit payouts, adjusted picks and voids. '
            'PLACEHOLDER verification status: Blaine has not confirmed this partial-hit table.')


def payout_text(payouts, misses, stake):
    """Missing entire table means unknown; omitted miss tiers in a known table pay zero."""
    if not payouts:
        return 'PLACEHOLDER — payout unknown'
    return f'${payouts.get(misses, 0) * stake:,.2f}'


def exact_leg_qualification(probability, other_probabilities, actual_payouts):
    """Paper-only exact Hedge/All-In check using a final HIT-count schedule.

    Unlike legacy leg_break_even's documented Hedge approximation, this never
    infers adjusted payouts from a leg multiplier. Unknown schedules fail closed.
    """
    from parlay_lab.payout_math import qualify_leg
    return qualify_leg(probability, other_probabilities, actual_payouts)
