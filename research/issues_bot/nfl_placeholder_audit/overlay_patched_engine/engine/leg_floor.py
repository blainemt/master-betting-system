"""Pregame builder risk policy. Call at final assembly; violations mean do not emit.

Probabilities are for the selected outcome (More/Less or Yes/No), in [0,1].
Never substitute market prices or live estimates. The caller alone can verify an
explicit user longshot request; do not derive allow_longshot from payout targets.
This guard neither certifies calibration nor replaces injury/correlation gates.
"""
import math
import os


def enabled():
    return os.getenv('LEG_FLOOR_GUARD', '1').strip().lower() not in {'0', 'false', 'off', 'no'}


def _platform(platform):
    name = str(platform).lower().replace(' ', '').replace('_', '').replace('-', '')
    aliases = {'dk': 'dk', 'draftkings': 'dk', 'draftkingspredictions': 'dk',
               'dkpredictions': 'dk', 'kalshi': 'kalshi', 'dabble': 'dabble',
               'prizepicks': 'prizepicks', 'pp': 'prizepicks'}
    if name not in aliases:
        raise ValueError('Unknown platform: ' + str(platform))
    return aliases[name]


def probability(leg):
    """Explicit model fields only; no ask/book/est fallback or percent guessing."""
    # picks.true_prob returns 0.5 tagged 'unknown_neutral' when a leg has neither a model nor a
    # market probability (e.g. Kalshi NFL alt spread/total). That is "no information", not a model p.
    if leg.get('source') == 'unknown_neutral':
        return None
    for key in ('model_probability', 'model_prob', 'model', 'model_p', 'hit_prob', 'p_model'):
        if key in leg:
            value = leg[key]
            if isinstance(value, bool):
                return None
            try:
                value = float(value)
            except (TypeError, ValueError):
                return None
            return value if math.isfinite(value) and 0 <= value <= 1 else None
    return None


def leg_floor(leg, platform, n=2):
    platform = _platform(platform)
    if platform in {'dk', 'kalshi'}:
        try:
            value = float(os.getenv('LEG_FLOOR_DK_KALSHI', '0.60'))
        except ValueError:
            return None
        return value if math.isfinite(value) and 0 <= value <= 1 else None
    if platform == 'prizepicks':
        value = leg.get('per_leg_break_even', .60)
    else:
        try:
            from dabble_payouts import leg_break_even
        except ImportError:
            return .60
        # Unknown payout/tier must not silently qualify at the fallback floor.
        try:
            value = leg_break_even(n=n, mode=leg.get('entry_mode', 'all_in'),
                                   multiplier=leg.get('multiplier', 1.0))
        except (TypeError, ValueError, KeyError, ZeroDivisionError, OverflowError):
            return None
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) and 0 <= value <= 1 else None


def check_slip(legs, platform, allow_longshot=False):
    """Return structured violations. Empty list means this policy passed.

    allow_longshot=True bypasses only the numeric floor, never missing model or
    payout provenance. LEG_FLOOR_GUARD=0 disables this policy for rollback.
    """
    platform = _platform(platform)
    if not enabled():
        return []
    if not isinstance(allow_longshot, bool):
        raise TypeError('allow_longshot must be an explicit bool')
    legs = list(legs)
    if not legs:
        return [{'index': None, 'reason': 'empty_slip'}]
    violations = []
    for index, leg in enumerate(legs):
        p = probability(leg)
        floor = leg_floor(leg, platform, len(legs))
        reason = ('missing_or_invalid_model_probability' if p is None else
                  'unknown_per_leg_break_even' if floor is None else
                  'below_leg_floor' if p < floor and not allow_longshot else None)
        if reason:
            violations.append(dict(index=index, reason=reason, model_probability=p, floor=floor))
    return violations


def prefer_game_lines(alternatives, platform, allow_longshot=False):
    """Return one highest-model eligible ML/spread (including alt) per game.

    Input must contain only available pregame game-line alternatives with a
    nonempty game key. Keep original dictionaries; never fabricate an opposite
    side or a market price. Ties retain input order. Missing game is an error.
    """
    if _platform(platform) not in {'dk', 'kalshi'}:
        raise ValueError('Game-line alternatives require DK Predictions or Kalshi')
    groups = {}
    for leg in alternatives:
        game = leg.get('game')
        if not game:
            raise ValueError('Each game-line alternative needs a game')
        groups.setdefault(game, []).append(leg)
    selected = []
    for options in groups.values():
        eligible = [leg for leg in options if probability(leg) is not None
                    and not check_slip([leg], platform, allow_longshot)]
        if eligible:
            selected.append(max(eligible, key=probability))
    return selected
