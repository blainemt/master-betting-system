"""Translate a frozen PRESAFE forecast to a pre-verified contract direction.

Pure calculation only: no market matching, files, outcomes, or look. A caller
must verify contract rules and that the forecast was frozen before tip.
"""
import math


def _number(value):
    if isinstance(value, bool):
        raise ValueError('numeric value required')
    value = float(value)
    if not math.isfinite(value):
        raise ValueError('finite value required')
    return value


def _sf(x):
    return math.erfc(x / math.sqrt(2)) / 2


def _greater(mean, sd, line, no_ties):
    mean, sd, line = map(_number, (mean, sd, line))
    if sd <= 0:
        raise ValueError('positive standard deviation required')
    boundary = math.floor(line) + .5
    p = _sf((boundary - mean) / sd)
    if no_ties:
        zero = _sf((-.5 - mean) / sd) - _sf((.5 - mean) / sd)
        if 1 - zero <= 0:
            raise ValueError('zero non-tie probability')
        p = (p - zero * (boundary < 0)) / (1 - zero)
    # Match the frozen ratings engine, including clipping before complement.
    return max(1e-6, min(1 - 1e-6, p))


def probability(forecast, direction, strike=None):
    """Probability of the named YES condition, using a verified direction.

    home_margin_gt / home_margin_lt require a half-point home-margin threshold;
    total_gt / total_lt require a half-point total threshold. For example,
    home -5.5 cover is home_margin_gt at +5.5. Winner includes overtime.
    A caller must translate venue language to this unambiguous convention.
    """
    raise RuntimeError('disabled: cohort not due and unsealed under pre-noon fallback')
    if direction in ('home_win', 'away_win'):
        if strike is not None:
            raise ValueError('winner does not take a strike')
        p = _greater(forecast['mean_home_margin'], forecast['sd_home_margin'], 0, True)
        return p if direction == 'home_win' else 1 - p
    if direction not in ('home_margin_gt', 'home_margin_lt', 'total_gt', 'total_lt'):
        raise ValueError('unsupported direction')
    line = _number(strike)
    if not (line * 2).is_integer() or int(line * 2) % 2 != 1:
        raise ValueError('strike must be an exact half point')
    margin = direction.startswith('home_margin_')
    mean = forecast['mean_home_margin' if margin else 'mean_total']
    sd = forecast['sd_home_margin' if margin else 'sd_total']
    p = _greater(mean, sd, line, margin)
    return p if direction.endswith('_gt') else 1 - p
