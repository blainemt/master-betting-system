"""Research-only adapter for a switchable, exact-side probability experiment.

The caller must supply the ask for the same binary side as model_p. This does
not establish contract, settlement, participation, or quote custody semantics.
It is not imported by a builder or an order path.
"""
import math
from engine.alt_ladder import cal_prob


def candidate_probability(model_p, ask, sport, market, params, *, enabled=False):
    """Return raw and proposed probability; no admission or production side effects."""
    def valid(v):
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and 0 <= v <= 1
    if not valid(model_p) or not valid(ask) or not 0 < ask < 1:
        return None
    if not enabled:
        return {'raw_model_p': model_p, 'probability': model_p, 'method': 'legacy_raw'}
    if not str(market).startswith('PROP') or f'{sport}|prop' not in params.get('leg_prob', {}):
        return None
    value = cal_prob(model_p, ask, sport, market, params)
    if not valid(value):
        return None
    return {'raw_model_p': model_p, 'probability': value,
            'method': 'ask_fallback' if model_p >= params['leg_prob'][f'{sport}|prop'].get('model_cap', .95) else 'leg_prob'}


def eligible(row, probability):
    """Mirror v15's eligibility after its inclusion decision, using this probability."""
    a = row['ask']
    return (row['inclusion'] == 'include' and probability > a and probability < .99
            and probability - a < .08 and probability >= .75 and a >= .75)
