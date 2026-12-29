"""Paper Dabble strike repricing. Probabilities condition on no push; masses stay explicit.

A tied Dabble leg reduces the active entry (see research/edge_lab/DABBLE_PAYOUT.md).
Conditional win probability alone is NOT a ticket EV calculation.
"""
import math
import os

from scipy.stats import nbinom, norm, poisson

# Fixed prior-season floor fits in ideas_2026-10-29/i_tests.py. NHL points is
# deliberately Poisson until a prior-season alternate-strike fit earns a change.
SIZES = {'points': 8., 'rebounds': 12., 'assists': 12., 'threes': 8., 'shots_on_goal': 8.}
LIVE_VALIDATED = False  # alternate-book tests do not validate saved live model/cal_blend


def enabled(date, environ=None):
    """Fail closed until an OOS comparison against the live incumbent passes."""
    env = os.environ if environ is None else environ
    return LIVE_VALIDATED and env.get('DABBLE_LINE_SHIFT', '1' if date >= '2026-10-30' else '0') == '1'


def market_size(league, stat):
    stat = stat.removeprefix('PROP:').removeprefix('player_')
    if league == 'nhl' and stat == 'points':
        return None
    if stat not in SIZES:
        raise ValueError('no validated count family for ' + stat)
    return SIZES[stat]


def distribution(mean, size=None, sd=None, continuous=False):
    if not math.isfinite(mean) or (not continuous and mean < 0):
        raise ValueError('invalid mean')
    if continuous:
        if sd is None or not math.isfinite(sd) or sd <= 0:
            raise ValueError('continuous distribution requires positive sd')
        return norm(loc=mean, scale=sd)
    if size is None:
        return poisson(mean)
    if not math.isfinite(size) or size <= 0:
        raise ValueError('size must be positive')
    return nbinom(size, size / (size + mean))


def probabilities(line, mean, size=None, sd=None, continuous=False):
    """Return strict over/under/push masses and win probabilities given no push."""
    if not math.isfinite(line):
        raise ValueError('invalid line')
    d = distribution(mean, size, sd, continuous)
    over = float(d.sf(line if continuous else math.floor(line)))
    under = float(d.cdf(line if continuous else math.ceil(line) - 1))
    push = 0. if continuous or not float(line).is_integer() else float(d.pmf(int(line)))
    active = over + under
    return dict(over=over, under=under, push=push,
                over_no_push=over / active if active else None,
                under_no_push=under / active if active else None)


def implied_mean(line, over_prob, size=None):
    """Invert conditional sportsbook no-vig P(over), including integer pushes."""
    if not math.isfinite(line) or line < 0 or not 0 < over_prob < 1:
        raise ValueError('invalid book anchor')
    if line == 0:
        raise ValueError('zero integer strike has no under support')
    lo, hi = 1e-8, max(120., line * 4 + 40)
    for _ in range(60):
        mid = (lo + hi) / 2
        p = probabilities(line, mid, size)['over_no_push']
        if p < over_prob:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def reprice(source_line, target_line, over_prob=None, mean=None, size=None,
            sd=None, continuous=False):
    """Prefer saved projected mean/dispersion; otherwise invert a book anchor."""
    if mean is None:
        if continuous:
            if sd is None or sd <= 0 or over_prob is None or not 0 < over_prob < 1:
                raise ValueError('continuous inversion requires sd and anchor')
            mean = source_line - sd * norm.isf(over_prob)
        else:
            mean = implied_mean(source_line, over_prob, size)
    return dict(probabilities(target_line, mean, size, sd, continuous), mean=float(mean))


def annotate(row, target_line=None):
    """Copy a captured row; add report fields only, never replace line or ranking p.

    Existing probability fields are selected-side probabilities, not P(over).
    No fallback from model probability to a supposed book probability is allowed.
    """
    r = dict(row)
    target = target_line if target_line is not None else r.get('dabble_line')
    source = r.get('line')
    if target is None or source is None or float(target) == float(source):
        return r
    r.update(dabble_line=float(target), dabble_line_prob_model=None, dabble_line_prob_book=None,
             dabble_line_shift_live=False,
             dabble_line_note=f'Paper repricing {source:g} → {target:g}; conditional on no push; captured ranking unchanged')
    try:
        stat = str(r.get('stat') or r.get('market', '')).removeprefix('PROP:').removeprefix('player_')
        size = market_size(r.get('league'), stat)
        side = r.get('selection')
        if side not in ('over', 'under'):
            raise ValueError('missing side')
        mu = r.get('projected_stat')
        saved_size = r.get('nb_r', r.get('dispersion'))
        sd = r.get('predictive_sd')
        if saved_size is None and mu is not None and sd is not None and sd * sd > mu > 0:
            saved_size = mu * mu / (sd * sd - mu)
        # A saved mean without a saved dispersion uses the explicit market prior.
        model_size = size if saved_size is None else saved_size
        if saved_size is None and mu is not None and sd is not None and 0 < sd * sd <= mu:
            model_size = None  # no positive NB overdispersion: Poisson limit
        if mu is not None:
            p = reprice(source, target, mean=mu, size=model_size)
            r.update(dabble_line_prob_model=p[side + '_no_push'], dabble_line_push_model=p['push'],
                     dabble_line_model_source='saved projected_stat; saved/moment dispersion or market prior')
        book = next((r[k] for k in ('market_nv', 'fair_prob', 'p_market')
                     if isinstance(r.get(k), (int, float)) and 0 < r[k] < 1), None)
        if book is not None:
            p = reprice(source, target, book if side == 'over' else 1 - book, size=size)
            r.update(dabble_line_prob_book=p[side + '_no_push'], dabble_line_push_book=p['push'],
                     dabble_line_book_source='captured selected-side no-vig; market-prior count inversion')
        if mu is None:
            r['dabble_line_note'] += '; model mean unavailable (book estimate is not model)'
    except (ValueError, TypeError, OverflowError) as exc:
        r['dabble_line_note'] += '; unavailable: ' + str(exc)
    return r
