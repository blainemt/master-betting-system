"""Paper-only exact pick'em pricing from explicit gross-return schedules.

Schedules map number of HITS (not misses) to gross return/stake. Independence
is an explicit assumption; these functions do not certify model probabilities.
Adjusted/void/correlated slips require the displayed final payout schedule.
"""
import math

# Owner-supplied 16-pick Hedge schedule, distinct from cached Help Center table.
OWNER_HEDGE_16 = {10: .3, 11: .7, 12: 2.1, 13: 5.6, 14: 14., 15: 175., 16: 7000.}
# Retained research/library/PARLAY_MATH_DEEP.md minimum-guarantee Power table.
# These are product-specific historical references, not universal current offers.
PRIZEPICKS_POWER_REFERENCE = {2: 3., 3: 6., 4: 10., 5: 20., 6: 37.5}
PRIZEPICKS_FLEX_REFERENCE = {2: {2: 2., 1: .5}, 3: {3: 3., 2: 1.},
    4: {4: 6., 3: 1.5}, 5: {5: 10., 4: 2., 3: .4},
    6: {6: 25., 5: 2., 4: .4}}


def _prob(p):
    p = float(p)
    if not math.isfinite(p) or not 0 <= p <= 1:
        raise ValueError('probability must be finite in [0,1]')
    return p


def validate_schedule(n, payouts):
    if not isinstance(n, int) or isinstance(n, bool) or n < 1:
        raise ValueError('positive integer leg count required')
    if not payouts:
        raise ValueError('actual payout schedule required')
    result = {}
    for k, value in payouts.items():
        if isinstance(k, bool) or int(k) != k or not 0 <= k <= n:
            raise ValueError('payout keys must be integer hit counts')
        value = float(value)
        if not math.isfinite(value) or value < 0:
            raise ValueError('gross payouts must be finite and nonnegative')
        result[int(k)] = value
    return result


def hit_distribution(probabilities):
    """Poisson-binomial PMF, O(n²); permits unequal leg probabilities."""
    mass = [1.]
    for p in map(_prob, probabilities):
        new = [0.] * (len(mass)+1)
        for k, value in enumerate(mass):
            new[k] += value*(1-p)
            new[k+1] += value*p
        mass = new
    return mass


def gross_ev(probabilities, payouts):
    probs = tuple(probabilities)
    table = validate_schedule(len(probs), payouts)
    return sum(mass*table.get(k, 0.) for k, mass in enumerate(hit_distribution(probs)))


def symmetric_break_even(n, payouts):
    """Smallest iid p with gross EV >=1; requires monotone payouts.

    None means no probability can qualify, including an all-hit payout below1.
    """
    table = validate_schedule(n, payouts)
    values = [table.get(k, 0.) for k in range(n+1)]
    if any(a > b for a, b in zip(values, values[1:])):
        raise ValueError('monotone hit-count payouts required for symmetric root')
    if values[0] >= 1: return 0.
    if values[-1] < 1: return None
    lo, hi = 0., 1.
    for _ in range(70):
        p = (lo+hi)/2
        if gross_ev([p]*n, table) < 1: lo = p
        else: hi = p
    return (lo+hi)/2


def conditional_break_even(other_probabilities, payouts, target_ev=1.):
    """Exact marginal p: E(return | p)=A+B*p, holding partners fixed.

    Returns None if no p in [0,1] reaches target; never clamps impossible to1.
    Requires a nondecreasing schedule; unknown adjustments must not be inferred.
    """
    others = tuple(map(_prob, other_probabilities))
    table = validate_schedule(len(others)+1, payouts)
    if not math.isfinite(target_ev) or target_ev < 0:
        raise ValueError('finite nonnegative target EV required')
    mass = hit_distribution(others)
    a = sum(v*table.get(k, 0.) for k, v in enumerate(mass))
    b = sum(v*(table.get(k+1, 0.)-table.get(k, 0.)) for k, v in enumerate(mass))
    if any(table.get(k+1, 0.) < table.get(k, 0.) for k in range(len(others)+1)):
        raise ValueError('nondecreasing schedule required')
    if a >= target_ev: return 0.
    if b <= 0 or a+b < target_ev-1e-12: return None
    return min(1., (target_ev-a)/b)


def swap_break_even(other_probabilities, standard_p, standard_payouts, variant_payouts):
    """Variant p needed to match STANDARD leg EV, not necessarily stake EV1."""
    others = tuple(other_probabilities)
    target = gross_ev((_prob(standard_p),)+others, standard_payouts)
    return conditional_break_even(others, variant_payouts, target_ev=target)


def dabble_schedule(n, mode='all_in', source='cached'):
    if source == 'owner_16':
        if n != 16 or mode != 'hedge':
            raise ValueError('owner ladder applies only to 16-pick Hedge')
        return dict(OWNER_HEDGE_16)
    if source != 'cached': raise ValueError('unknown payout source')
    import dabble_payouts
    table = dabble_payouts.tables().get(mode, {}).get(n)
    if table is None: return None
    if mode == 'all_in': return {n: table}
    return {n-misses: value for misses, value in table.items()}


def dabble_adjusted_schedule(n, mode, multipliers):
    """Only existing observed/known all-in schedules; Hedge adjustments unknown."""
    import dabble_payouts
    multipliers = tuple(multipliers)
    if len(multipliers) != n: raise ValueError('one multiplier per leg required')
    if mode != 'all_in': return None
    payout = dabble_payouts.entry_payout(n, mode, multipliers)
    return {n: payout} if payout is not None else None


def dk_predictions_break_even(price, legs=1, nba_boost=False, boost_basis='profit',
                              selections=None, leagues=None, fee=0.):
    """Joint break-even for a Yes ticket costing price and returning1 on a hit.

    20% profit boost: gross multiple=1+1.2*(1/price-1); return boost is
    explicit alternative. A per-contract dollar fee is added to cost. Restrict
    Yes on N+ externally or via selections=[{'side':'yes','threshold_kind':'N+'}].
    Mixed/non-NBA slips require actual offer terms, not assumed NBA eligibility.
    """
    price = float(price); fee = float(fee)
    if not math.isfinite(price) or not 0 < price < 1: raise ValueError('price in (0,1) required')
    if not math.isfinite(fee) or fee < 0: raise ValueError('nonnegative finite fee required')
    if not isinstance(legs, int) or isinstance(legs, bool) or not 1 <= legs <= 8:
        raise ValueError('DK Predictions allows 1–8 legs')
    if selections is not None:
        if len(selections) != legs or any(s.get('side','').lower() != 'yes' or s.get('threshold_kind') != 'N+' for s in selections):
            raise ValueError('Yes on N+ selections required')
    if nba_boost and (leagues is None or len(leagues) != legs or any(str(s).lower() != 'nba' for s in leagues)):
        raise ValueError('NBA boost requires explicit eligible NBA legs')
    if boost_basis not in ('profit','return'): raise ValueError('unknown boost basis')
    payout = 1.
    if nba_boost: payout = price+1.2*(1-price) if boost_basis == 'profit' else 1.2
    joint = (price+fee)/payout
    return {'joint_break_even': joint if joint <= 1 else None,
            'symmetric_leg_break_even': joint**(1/legs) if joint <= 1 else None,
            'gross_payout': payout, 'cost': price+fee, 'boost_basis': boost_basis}


def prizepicks_schedule(n, mode='power', actual_payouts=None, adjusted=False):
    """Historical standard Power/Flex references; adjusted picks need actuals."""
    if mode not in ('power','flex'): raise ValueError('Power or Flex required')
    if actual_payouts is not None: return validate_schedule(n, actual_payouts)
    if adjusted: return None
    if mode == 'flex': return dict(PRIZEPICKS_FLEX_REFERENCE[n]) if n in PRIZEPICKS_FLEX_REFERENCE else None
    value = PRIZEPICKS_POWER_REFERENCE.get(n)
    return {n: value} if value is not None else None


def qualify_leg(probability, other_probabilities, actual_payouts):
    """Paper qualification against final schedule, under independence only.

    Unknown schedule fails closed; this adds no recommendation or list ranking.
    """
    if actual_payouts is None:
        return {'paper_only': True, 'qualified': False, 'break_even': None,
                'reason': 'actual final-slip payout schedule unknown'}
    p = _prob(probability)
    others = tuple(other_probabilities)
    threshold = conditional_break_even(others, actual_payouts)
    ev = gross_ev((p,)+others, actual_payouts)
    return {'paper_only': True, 'qualified': threshold is not None and ev > 1.,
            'break_even': threshold, 'probability': p, 'gross_ev': ev,
            'assumption': 'independent legs; fixed partner probabilities',
            'reason': 'EV > 1' if ev > 1 else 'EV <= 1; no positive edge'}
