"""Paper-only composition of pre-snap states and the timed clock harness.

The caller must establish source, spread and timestamp custody independently.
"""
from importlib.util import module_from_spec, spec_from_file_location
from math import isfinite
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent

def _load(name, path):
    spec = spec_from_file_location(name, path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

_PREPLAY = _load('clock_preplay_27896', _ROOT / 'round_27896' / 'preplay_clock.py')
_TIMED = _load('clock_timed_27895', _ROOT / 'round_27895' / 'timed_clock.py')


def game_states(rows, *, game_id, kickoff_at, final_available_at, home_win,
                home_spread, spread_is_pregame, spread_is_home_oriented,
                elapsed_boundaries):
    """Create timed rows for one game from caller-verified pre-snap records."""
    if not isinstance(game_id, str) or not game_id:
        raise ValueError('invalid game identity')
    if isinstance(home_win, bool) or home_win not in (0, 1):
        raise ValueError('outcome must be binary')
    kickoff = _TIMED._utc(kickoff_at, 'kickoff')
    final = _TIMED._utc(final_available_at, 'final availability')
    if kickoff >= final:
        raise ValueError('final must follow kickoff')
    boundaries = list(elapsed_boundaries)
    if any(isinstance(x, bool) or not isinstance(x, (int, float)) or
           not isfinite(x) or not 0 <= x < 3600 for x in boundaries):
        raise ValueError('invalid boundary')
    if boundaries != sorted(set(boundaries)):
        raise ValueError('boundaries must be strictly increasing')
    source = list(rows)
    mapped = []
    identity = None
    previous_at = None
    previous_clock = float('inf')
    previous_period = 1
    for row in source:
        if row.get('game_id') != game_id:
            raise ValueError('missing or mixed game identity')
        teams = (row.get('home_team'), row.get('away_team'))
        if identity is not None and teams != identity:
            raise ValueError('inconsistent team identity')
        identity = teams
        observed = _TIMED._utc(row.get('observed_at'), 'observation')
        if not kickoff <= observed < final or (previous_at is not None and observed <= previous_at):
            raise ValueError('invalid observation time or ordering')
        state = _PREPLAY.pre_snap_state(row, home_spread=home_spread,
            spread_is_pregame=spread_is_pregame,
            spread_is_home_oriented=spread_is_home_oriented)
        if state['seconds_remaining'] > previous_clock or state['period'] < previous_period:
            raise ValueError('nonchronological regulation clock')
        previous_at, previous_clock, previous_period = observed, state['seconds_remaining'], state['period']
        mapped.append((observed, state))
    result, used = [], set()
    for boundary in boundaries:
        choice = next(((i, at, state) for i, (at, state) in enumerate(mapped)
                       if 3600 - state['seconds_remaining'] >= boundary), None)
        if choice is None:
            continue
        i, at, state = choice
        if i in used:
            raise ValueError('one snap selected by multiple boundaries')
        used.add(i)
        result.append({'game_id': game_id, 'state_id': f'boundary:{boundary}',
                       'date': kickoff.date().isoformat(), 'home_win': home_win,
                       'kickoff_at': kickoff.isoformat(), 'observed_at': at.isoformat(),
                       'final_available_at': final.isoformat(), **state})
    return result


def walk_forward(rows, **kwargs):
    return _TIMED.walk_forward(rows, **kwargs)


compare = _TIMED.compare
