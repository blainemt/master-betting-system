"""BUG-052: the BUG-051 planner NHL name-collision guard must fail closed when the roster cache is unusable.

Run: python3 -m pytest -q tests/test_slate_planner_nhl_guard_failclosed_bug052.py
Temp fixtures only; the repo's data/ is not read or written."""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def write_roster(d, team, players, date='2026-12-16'):
    d.mkdir(parents=True, exist_ok=True)
    r = {'forwards': [], 'defensemen': []}
    for pid, first, last, grp in players:
        r[grp].append({'id': pid, 'firstName': {'default': first}, 'lastName': {'default': last}})
    (d / f'{team}_2026_{date}.json').write_text(json.dumps(r))


def write_pred(root, teams=('VAN', 'ANA')):
    p = root / 'data' / 'predictions'
    p.mkdir(parents=True, exist_ok=True)
    players = {}
    for i, t in enumerate(teams):
        players[f'p{i}'] = {'display': f'Player {i}', 'team': t, 'athlete_id': str(100 + i), 'markets': {}}
    players['elias pettersson'] = {'display': 'Elias Pettersson', 'team': 'VAN', 'athlete_id': '8480012', 'markets': {}}
    (p / 'nhl_2026-12-16.json').write_text(json.dumps({'players': players}))


@pytest.fixture
def sp(tmp_path):
    spec = importlib.util.spec_from_file_location('sp052', ROOT / 'scripts' / 'slate_planner.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.ROOT = tmp_path
    m._NHL_DUP_CACHE.clear()
    return m


VAN = [(8480012, 'Elias', 'Pettersson', 'forwards'), (8483678, 'Elias', 'Pettersson', 'defensemen')]


def test_active_guard_blocks_only_shared_name(sp, tmp_path):
    ros = tmp_path / 'data' / 'raw' / 'nhl_v2' / 'rosters'
    write_roster(ros, 'VAN', VAN)
    write_roster(ros, 'ANA', [(1, 'Other', 'Player', 'forwards')])
    write_pred(tmp_path)
    meta = {}
    assert sp.nhl_collision_guard_state('2026-12-16')[0] == 'ACTIVE'
    assert sp.nhl_collision_blocked('2026-12-16', 'Elias Pettersson (#40)', meta) is True
    assert sp.nhl_collision_blocked('2026-12-16', 'Other Player', meta) is False
    assert meta['excluded_nhl_name_collision'] == 1
    assert meta['nhl_collision_guard'].startswith('ACTIVE')
    assert 'excluded_nhl_collision_guard_inactive' not in meta


def test_no_roster_cache_fails_closed(sp, tmp_path):
    write_pred(tmp_path)
    meta = {}
    assert sp.nhl_duplicate_names('2026-12-16') == {}  # the old guard silently saw no duplicates
    assert sp.nhl_collision_blocked('2026-12-16', 'Other Player', meta) is True
    assert sp.nhl_collision_blocked('2026-12-16', 'Elias Pettersson (#40)', meta) is True
    assert meta['nhl_collision_guard'].startswith('INACTIVE')
    assert meta['excluded_nhl_collision_guard_inactive'] == 2
    assert any('INACTIVE' in n for n in meta['notes'])


def test_unreadable_roster_files_fail_closed(sp, tmp_path):
    ros = tmp_path / 'data' / 'raw' / 'nhl_v2' / 'rosters'
    ros.mkdir(parents=True)
    (ros / 'VAN_2026_2026-12-16.json').write_text('{not json')
    write_pred(tmp_path)
    meta = {}
    assert sp.nhl_collision_blocked('2026-12-16', 'Other Player', meta) is True
    assert meta['nhl_collision_guard'].startswith('INACTIVE')


def test_missing_slate_team_roster_fails_closed(sp, tmp_path):
    ros = tmp_path / 'data' / 'raw' / 'nhl_v2' / 'rosters'
    write_roster(ros, 'ANA', [(1, 'Other', 'Player', 'forwards')])  # VAN roster absent
    write_pred(tmp_path)
    meta = {}
    assert sp.nhl_duplicate_names('2026-12-16') == {}
    state, detail = sp.nhl_collision_guard_state('2026-12-16')
    assert state == 'INACTIVE' and 'VAN' in detail
    assert sp.nhl_collision_blocked('2026-12-16', 'Elias Pettersson (#40)', meta) is True


def test_missing_prediction_file_fails_closed(sp, tmp_path):
    ros = tmp_path / 'data' / 'raw' / 'nhl_v2' / 'rosters'
    write_roster(ros, 'VAN', VAN)
    meta = {}
    assert sp.nhl_collision_guard_state('2026-12-16')[0] == 'INACTIVE'
    assert sp.nhl_collision_blocked('2026-12-16', 'Other Player', meta) is True


def test_both_pool_builders_use_failclosed_guard():
    src = (ROOT / 'scripts' / 'slate_planner.py').read_text()
    assert src.count("if nhl_collision_blocked(date,") + src.count("and nhl_collision_blocked(date,") == 2
    assert "if norm_name(v.get('display', key)) in nhl_duplicate_names(date)" not in src
    assert "sport == 'NHL' and norm_name(r.player or '') in nhl_duplicate_names(date)" not in src
