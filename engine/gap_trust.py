"""Pure, display-only gap diagnostics. No I/O or ranking/cal_p mutation.

AGREE describes a nonnegative <=8pp gap, not proof of an edge. TRUSTED
requires explicit validated evidence; an unvalidated large gap defaults to FADE.
"""
import math
from engine.cal_blend import _lg, _sg


def gap_features(model, market, stat='', variant='spline', context=None):
    """Sparse fixed-basis features; missing context gets an explicit indicator."""
    if market is None:
        return {}
    delta = _lg(model) - _lg(market)
    x = {'gap': delta}
    if variant in ('spline', 'context'):
        for knot in (0., .5, 1.):
            x[f'hinge:{knot}'] = max(0., delta - knot)
    if variant in ('stat', 'context'):
        x[f'stat:{stat}'] = 1.
        x[f'stat_gap:{stat}'] = delta
    if variant == 'context':
        context = context or {}
        for name, scale in (('line', 20), ('minutes_cv', 1), ('usage_change', 1),
                            ('n_books', 10), ('line_dispersion', 5),
                            ('dabble_diff', 5), ('hours_to_tip', 24)):
            v = context.get(name)
            if isinstance(v, (int, float)) and math.isfinite(v):
                x[name] = max(-5., min(5., v / scale))
                x[f'gap_x:{name}'] = delta * x[name]
            else:
                x[f'missing:{name}'] = 1.
    return x


def adjusted_probability(base, features, coefficients=None):
    """Apply supplied research coefficients as an offset to cal_blend."""
    if base is None:
        return None
    return _sg(_lg(base) + sum(v * (coefficients or {}).get(k, 0.) for k, v in features.items()))


def gap_trust(model, market=None, calibrated=None, *, coefficients=None,
              stat='', variant='spline', context=None, validated=False):
    """Return trust tier and probability; caller explicitly supplies calibration.

    Missing no-vig cannot establish agreement; it is MILD with gap=None.
    A big gap is TRUSTED only after validation and if adjusted p >=70% and
    retains at least half of the raw model's positive probability gap.
    """
    base = calibrated if calibrated is not None else model
    p = adjusted_probability(base, gap_features(model, market, stat, variant, context), coefficients)
    gap = model - market if market is not None else None
    tier = 'MILD'
    if gap is not None and 0 <= gap <= .08 + 1e-12:
        tier = 'AGREE'
    elif gap is not None and gap >= .15 - 1e-12:
        tier = ('BIG-GAP-TRUSTED' if validated and p >= .70 and p - market >= .5 * gap
                else 'BIG-GAP-FADE')
    return dict(tier=tier, adjusted_prob=p, gap=gap, validated=validated)
