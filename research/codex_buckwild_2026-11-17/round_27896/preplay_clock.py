"""Pre-play score mapping for the R27893 football state adapter.

Inputs are caller-supplied; no IO or claims of historical timing are made.
"""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

_PATH = Path(__file__).resolve().parent.parent / 'round_27893' / 'live_state.py'
_SPEC = spec_from_file_location('live_state_27893', _PATH)
_BASE = module_from_spec(_SPEC)
_SPEC.loader.exec_module(_BASE)


def _preplay_row(row):
    home, away = row.get('home_team'), row.get('away_team')
    offense, defense = row.get('posteam'), row.get('defteam')
    if not home or not away or home == away or {offense, defense} != {home, away}:
        raise ValueError('ambiguous pre-play possession or defense')
    offense_score = row.get('posteam_score')
    defense_score = row.get('defteam_score')
    mapped = dict(row)
    if offense == home:
        mapped['total_home_score'], mapped['total_away_score'] = offense_score, defense_score
    else:
        mapped['total_home_score'], mapped['total_away_score'] = defense_score, offense_score
    return mapped


def pre_snap_state(row, *, home_spread, spread_is_pregame, spread_is_home_oriented):
    return _BASE.pre_snap_state(_preplay_row(row), home_spread=home_spread,
                                spread_is_pregame=spread_is_pregame,
                                spread_is_home_oriented=spread_is_home_oriented)


def select_states(rows, *, game_id, elapsed_boundaries, home_spread,
                  spread_is_pregame, spread_is_home_oriented):
    return _BASE.select_states([_preplay_row(row) for row in rows], game_id=game_id,
                               elapsed_boundaries=elapsed_boundaries,
                               home_spread=home_spread,
                               spread_is_pregame=spread_is_pregame,
                               spread_is_home_oriented=spread_is_home_oriented)
