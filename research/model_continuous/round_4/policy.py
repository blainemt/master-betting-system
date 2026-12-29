"""Research-only adapter for a prospective, side-specific paper comparison.

No live caller imports this module. The ask must be the native ask for the
chosen side, not a fair probability or the other side's ask. Scores and
selection use the returned `probability`; ask-only fallback is explicitly
labelled. Never use as an admission or certification decision.
"""
import math

from engine.alt_ladder import cal_prob


def number(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        value = float(value)
    except (ValueError, TypeError):
        return None
    return value if math.isfinite(value) else None


def score(model_side, native_side_ask, sport, market, params, mode):
    """Return old or proposed score; invalid inputs abstain in both modes."""
    ask, model = number(native_side_ask), number(model_side)
    if ask is None or not 0 < ask < 1:
        return None
    if model is not None and not 0 <= model <= 1:
        return None
    if mode == 'legacy':
        return None if model is None else {'probability': model, 'source': 'legacy_model'}
    if mode != 'leg_prob':
        raise ValueError('unknown policy')
    family = 'prop' if str(market).startswith('PROP') else 'game'
    cell = params.get('leg_prob', {}).get(f'{sport}|{family}')
    if cell is None:
        return None
    cap = float(cell.get('model_cap', 0.95))
    p = cal_prob(model, ask, sport, market, params)
    return {'probability': p, 'source': 'ask_only' if model is None or model >= cap or float(cell['w']) <= 0 else 'model_ask_blend'}


def from_yes(raw_yes, side, yes_ask, no_ask, sport, market, params, mode):
    """NHL scorer emits YES model p; convert side before applying the cap."""
    if side not in ('yes', 'no'):
        return None
    raw = number(raw_yes)
    if raw is not None and not 0 <= raw <= 1:
        return None
    chosen = None if raw is None else (raw if side == 'yes' else 1 - raw)
    return score(chosen, yes_ask if side == 'yes' else no_ask, sport, market, params, mode)


def eligible(probability, ask, inclusion='include'):
    """v15 paper selection using the same score used for optimization."""
    p, a = number(probability), number(ask)
    return bool(inclusion == 'include' and p is not None and a is not None and
                0 < a < 1 and 0 <= p < .99 and p > a and p - a < .08 and p >= .75 and a >= .75)


def paper_candidate(candidate, params, mode):
    """Copy a v15-style chosen-side candidate for a prospective shadow builder.

    Both selection and downstream optimization must consume model_p from this
    returned copy. This module does not invoke or modify the builder.
    """
    result = score(candidate.get('model_p'), candidate.get('ask'), candidate.get('league'),
                   candidate.get('market'), params, mode)
    if result is None:
        return None
    out = dict(candidate)
    out['raw_model_p'] = candidate.get('model_p')
    out['model_p'] = result['probability']
    out['probability_source'] = result['source']
    out['policy_mode'] = mode
    out['policy_eligible'] = eligible(out['model_p'], out['ask'], out.get('inclusion', 'include'))
    return out
