"""Outcome-blind adapter for the existing frozen NCAAB forward plan.

This has no cohort reader, collector, ledger writer or scoring entry point.
It does not verify the integrity of supplied forecasts, mapping evidence or
settlement terms. The caller must verify those and enforce all gates and seals.
"""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from math import isfinite
from pathlib import Path
import sys

ENGINE_PATH = (Path(__file__).resolve().parents[2] / 'codex_manager' / 'builds' /
               '2026-12-03_ncaab' / 'ratings_engine.py')
ENGINE_SHA256 = '1e0ab8c9d9f053223ececd9aa051f10f83c4baa8e1fd6c4ce10fa2a17302e6fa'


def load_engine():
    """Execute exactly the preregistered engine bytes, or fail closed."""
    source = ENGINE_PATH.read_bytes()
    if sha256(source).hexdigest() != ENGINE_SHA256:
        raise ValueError('frozen engine digest mismatch')
    name = '_r1485_ncaab_frozen_engine'
    spec = spec_from_file_location(name, ENGINE_PATH)
    module = module_from_spec(spec)
    sys.modules[name] = module  # dataclasses requires its defining module
    try:
        exec(compile(source, str(ENGINE_PATH), 'exec'), module.__dict__)
    except BaseException:
        del sys.modules[name]
        raise
    return module


def number(row, key):
    value = row.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
        raise ValueError('invalid number: ' + key)
    return float(value)


def yes_probability(forecast, quote, engine):
    """Probability for a verified YES contract; strike is signed home handicap.

    For spread YES, ``strike=-3.5`` means home score plus -3.5 exceeds
    away score. For total YES, strike means total points exceeded. Mapping
    and the sign convention require independent evidence from settlement terms.
    """
    if forecast.get('model_id') != 'cbb_eff_presafe_v1' or forecast.get('paper_only') is not True:
        raise ValueError('wrong forecast model')
    if forecast.get('rating_input_cutoff_et_exclusive') != '2026-11-26':
        raise ValueError('wrong historical cutoff')
    if str(forecast.get('game_id')) != str(quote.get('game_id')) or forecast.get('game_id') is None:
        raise ValueError('game mismatch')
    family, meaning = quote.get('family'), quote.get('yes_meaning')
    if family == 'winner' and meaning == 'home_win':
        mean, sd, line, no_ties = number(forecast, 'mean_home_margin'), number(forecast, 'sd_home_margin'), 0, True
    elif family == 'spread' and meaning == 'home_cover' and quote.get('strike_convention') == 'signed_home_handicap':
        mean, sd, line, no_ties = number(forecast, 'mean_home_margin'), number(forecast, 'sd_home_margin'), -number(quote, 'strike'), True
    elif family == 'total' and meaning == 'over' and quote.get('strike_convention') == 'total_points':
        mean, sd, line, no_ties = number(forecast, 'mean_total'), number(forecast, 'sd_total'), number(quote, 'strike'), False
    else:
        raise ValueError('unsupported or ambiguous contract')
    if sd <= 0:
        raise ValueError('nonpositive standard deviation')
    if family != 'winner' and not (line * 2).is_integer():
        raise ValueError('strike must be a half point')
    if family != 'winner' and (line * 2).is_integer() and int(line * 2) % 2 == 0:
        raise ValueError('integer strike may push')
    probability = float(engine.gt_probability(mean, sd, line, no_ties=no_ties))
    if not isfinite(probability) or not 0 < probability < 1:
        raise ValueError('invalid forecast probability')
    return probability
