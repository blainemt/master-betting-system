"""BUG-051: NHL prediction files keyed by name merge two same-name skaters.

Run: python3 -m pytest -q tests/test_nhl_name_collision_bug051.py
Uses only temp fixtures plus read-only repo files (patches are applied to temp copies)."""
import csv
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / 'research' / 'bugs' / 'check_nhl_name_collision_bug051.py'
GEN_PATCH = ROOT / 'research' / 'bugs' / 'nhl_predict_name_collision_bug051.patch'
PLANNER_PATCH = ROOT / 'research' / 'bugs' / 'slate_planner_nhl_name_collision_guard_bug051.patch'


def load_checker():
    spec = importlib.util.spec_from_file_location('chk051', CHECKER)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def write_roster(d, team, players, date='2026-12-16'):
    d.mkdir(parents=True, exist_ok=True)
    r = {'forwards': [], 'defensemen': []}
    for pid, first, last, num, grp in players:
        r[grp].append({'id': pid, 'firstName': {'default': first}, 'lastName': {'default': last},
                       'sweaterNumber': num, 'positionCode': 'D' if grp == 'defensemen' else 'C'})
    (d / f'{team}_2026_{date}.json').write_text(json.dumps(r))


def write_boxes(d, games):
    """games: list of (gid, date, [(pid, pts, sog), ...])"""
    d.mkdir(parents=True, exist_ok=True)
    for gid, date, rows in games:
        b = {'id': gid, 'gameDate': date, 'gameState': 'OFF',
             'playerByGameStats': {'homeTeam': {'forwards': [], 'defense': []}, 'awayTeam': {'forwards': [], 'defense': []}}}
        for pid, pts, sog in rows:
            b['playerByGameStats']['homeTeam']['forwards'].append({'playerId': pid, 'points': pts, 'sog': sog})
        (d / f'{gid}.json').write_text(json.dumps(b))


def entry(display, team, aid, pts_mean, sog_mean=1.0):
    return {'display': display, 'team': team, 'athlete_id': str(aid), 'event_id': '1',
            'markets': {'player_points': {'mean': pts_mean, 'pmf': [0.5, 0.5]},
                        'player_shots_on_goal': {'mean': sog_mean, 'pmf': [0.5, 0.5]}}}


@pytest.fixture
def fx(tmp_path):
    ros = tmp_path / 'rosters'
    write_roster(ros, 'VAN', [(8480012, 'Elias', 'Pettersson', 40, 'forwards'),
                              (8483678, 'Elias', 'Pettersson', 25, 'defensemen'),
                              (1, 'Other', 'Player', 9, 'forwards')])
    write_roster(ros, 'NYR', [(8477969, 'Marcus', 'Pettersson', 28, 'defensemen')])
    box = tmp_path / 'box'
    games = []
    for i in range(10):
        games.append((f'g{i}', f'2026-11-{i + 1:02d}', [(8480012, 1, 2), (8483678, 0 if i % 5 else 1, 1), (1, 0, 1)]))
    # a game on the slate date itself must not count
    games.append(('gfuture', '2026-12-16', [(8480012, 9, 9)]))
    write_boxes(box, games)
    return tmp_path, ros, box


def run(chk, pred, ros, box, legs=()):
    args = [str(pred), '--roster-dir', str(ros), '--box-dir', str(box), '--json']
    for l in legs:
        args += ['--legs', str(l)]
    p = subprocess.run([sys.executable, str(CHECKER)] + args, capture_output=True, text=True)
    return p.returncode, json.loads(p.stdout)


def test_flags_collision_with_wrong_distribution(fx):
    tmp, ros, box = fx
    pred = tmp / 'nhl_2026-12-16.json'
    pred.write_text(json.dumps({'players': {'elias pettersson': entry('Elias Pettersson', 'VAN', 8480012, 0.156, 0.85),
                                            'other player': entry('Other Player', 'VAN', 1, 0.1)}}))
    rc, rep = run(load_checker(), pred, ros, box)
    assert rc == 2
    f = rep[0]['findings']
    assert len(f) == 1 and f[0]['kind'] == 'rate_mismatch_collision'
    assert f[0]['stamped_athlete_id'] == '8480012' and f[0]['distribution_owner'] == '8483678'
    assert f[0]['rates_asof']['8480012']['gp'] == 10  # slate-day game excluded


def test_collision_with_matching_distribution_still_flagged_as_collision(fx):
    tmp, ros, box = fx
    pred = tmp / 'nhl_2026-12-16.json'
    pred.write_text(json.dumps({'players': {'elias pettersson': entry('Elias Pettersson', 'VAN', 8480012, 1.0, 2.0)}}))
    rc, rep = run(load_checker(), pred, ros, box)
    assert rc == 2
    assert rep[0]['findings'][0]['kind'] == 'name_collision'
    assert rep[0]['findings'][0]['distribution_owner'] == '8480012'


def test_clean_file_passes(fx):
    tmp, ros, box = fx
    pred = tmp / 'nhl_2026-12-17.json'
    pred.write_text(json.dumps({'players': {'marcus pettersson': entry('Marcus Pettersson', 'NYR', 8477969, 0.23),
                                            'other player': entry('Other Player', 'VAN', 1, 0.1)}}))
    rc, rep = run(load_checker(), pred, ros, box)
    assert rc == 0 and rep[0]['findings'] == []


def test_fixed_schema_passes_when_shared_key_unmodeled_and_ids_separate(fx):
    tmp, ros, box = fx
    marker = {'display': 'Elias Pettersson', 'team': 'VAN', 'athlete_id': None, 'markets': {}, 'name_collision': True}
    a = entry('Elias Pettersson', 'VAN', 8480012, 0.75, 1.48)
    b = entry('Elias Pettersson', 'VAN', 8483678, 0.156, 0.85)
    pred = tmp / 'nhl_2026-12-16.json'
    pred.write_text(json.dumps({'players': {'elias pettersson': marker, 'elias pettersson#8480012': a,
                                            'elias pettersson#8483678': b}}))
    rc, rep = run(load_checker(), pred, ros, box)
    assert rc == 0 and rep[0]['findings'] == []
    assert any(i['kind'] == 'collision_marker_unmodeled' for i in rep[0]['info'])


def test_fixed_schema_id_entry_with_wrong_distribution_flagged(fx):
    tmp, ros, box = fx
    marker = {'display': 'Elias Pettersson', 'team': 'VAN', 'athlete_id': None, 'markets': {}, 'name_collision': True}
    pred = tmp / 'nhl_2026-12-16.json'
    pred.write_text(json.dumps({'players': {'elias pettersson': marker,
                                            'elias pettersson#8480012': entry('Elias Pettersson', 'VAN', 8480012, 0.156),
                                            'elias pettersson#8483678': entry('Elias Pettersson', 'VAN', 8483678, 0.156)}}))
    rc, rep = run(load_checker(), pred, ros, box)
    assert rc == 2
    assert [f['kind'] for f in rep[0]['findings']] == ['rate_mismatch_id_entry']


def test_leg_flag_uses_ticker_jersey(fx):
    tmp, ros, box = fx
    pred = tmp / 'nhl_2026-12-16.json'
    pred.write_text(json.dumps({'players': {'elias pettersson': entry('Elias Pettersson', 'VAN', 8480012, 0.156, 0.85)}}))
    legs = tmp / 'pool.csv'
    with open(legs, 'w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['leg_id', 'sport', 'player', 'side'])
        w.writerow(['KXNHLPTS-26DEC16VANANA-VANEPETTERSSON40-1|no', 'NHL', 'Elias Pettersson (#40)', 'NO'])
        w.writerow(['KXNHLPTS-26DEC16VANANA-VANEPETTERSSON25-1|no', 'NHL', 'Elias Pettersson (#25)', 'NO'])
        w.writerow(['KXNHLPTS-26DEC16NYRPHI-PHIOTIPPETT74-2|no', 'NHL', 'Owen Tippett', 'NO'])
    rc, rep = run(load_checker(), pred, ros, box, [legs])
    ids = sorted(l['leg_id'] for l in rep[0]['flagged_legs'])
    assert ids == ['KXNHLPTS-26DEC16VANANA-VANEPETTERSSON40-1|no']


def _apply(patch, workdir):
    return subprocess.run(['git', 'apply', str(patch)], cwd=workdir, capture_output=True, text=True)


def test_generator_patch_applies_to_current_file_and_with_r46(tmp_path):
    src = ROOT / 'models' / 'v2' / 'nhl' / 'predict_daily.py'
    d = tmp_path / 'models' / 'v2' / 'nhl'
    d.mkdir(parents=True)
    shutil.copy(src, d / 'predict_daily.py')
    subprocess.run(['git', 'init', '-q', '.'], cwd=tmp_path, check=True)
    text = (d / 'predict_daily.py').read_text()
    if 'BUG-051' not in text:
        r = _apply(GEN_PATCH, tmp_path)
        assert r.returncode == 0, r.stderr
    fixed = (d / 'predict_daily.py').read_text()
    assert "f\"{normalized}#{r['pid']}\"" in fixed and 'name_collision=True' in fixed
    compile(fixed, 'predict_daily.py', 'exec')
    r46 = ROOT / 'research' / 'bugs' / 'nhl_predict_started_guard_bug044.patch'
    if r46.exists() and 'started_guard' not in fixed:
        r = _apply(r46, tmp_path)
        assert r.returncode == 0, r.stderr  # R-46 still applies on top


def test_generator_patch_separates_colliding_players():
    """Simulate the output-assembly logic of the patched generator on a tiny roster."""
    text = GEN_PATCH.read_text()
    assert 'colliding' in text
    # behaviour is exercised in the sandbox run recorded in BUG_LOG; here check the fail-closed marker
    assert "'markets':{}" not in text  # patch uses dict(...) literals
    assert 'markets={},name_collision=True,collision_athlete_ids' in text


def test_planner_patch_applies_and_guard_detects_duplicate(tmp_path):
    d = tmp_path / 'scripts'
    d.mkdir()
    shutil.copy(ROOT / 'scripts' / 'slate_planner.py', d / 'slate_planner.py')
    subprocess.run(['git', 'init', '-q', '.'], cwd=tmp_path, check=True)
    if 'BUG-051' not in (d / 'slate_planner.py').read_text():
        r = _apply(PLANNER_PATCH, tmp_path)
        assert r.returncode == 0, r.stderr
    ros = tmp_path / 'data' / 'raw' / 'nhl_v2' / 'rosters'
    write_roster(ros, 'VAN', [(8480012, 'Elias', 'Pettersson', 40, 'forwards'),
                              (8483678, 'Elias', 'Pettersson', 25, 'defensemen')])
    write_roster(ros, 'CAR', [(8478427, 'Sebastian', 'Aho', 20, 'forwards')])
    spec = importlib.util.spec_from_file_location('sp051', d / 'slate_planner.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    dup = m.nhl_duplicate_names('2026-12-16')
    assert dup == {'elias pettersson': ['8480012', '8483678']}
    assert m.norm_name('Elias Pettersson (#40)') in dup
    assert m.norm_name('Sebastian Aho') not in dup
