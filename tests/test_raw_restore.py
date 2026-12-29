import hashlib
import io
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import importlib.util
import tarfile
from copy import deepcopy

import pytest

from research.ops import restore_raw


def archive(raw, paths, corrupt=False):
    folder = raw / '.ops_archives'
    folder.mkdir(parents=True)
    rows = []
    with tarfile.open(folder / 'captures-test.tar.gz', 'w:gz') as output:
        for name, body in paths.items():
            info = tarfile.TarInfo('captures/' + name)
            info.size = len(body)
            output.addfile(info, io.BytesIO(body))
            rows.append(dict(path=name, size=len(body), mtime_ns=123456789,
                             sha256='0'*64 if corrupt else hashlib.sha256(body).hexdigest()))
        body = json.dumps(dict(version=1, files=rows)).encode()
        info = tarfile.TarInfo('MANIFEST.json')
        info.size = len(body)
        output.addfile(info, io.BytesIO(body))


def test_restore_preserves_newer_data_and_is_repeatable(tmp_path):
    raw = tmp_path / 'raw'
    archive(raw, {'nhl_names.json': b'names', 'nfl_week_2020.csv': b'history'})
    (raw / 'nhl_names.json').write_bytes(b'newer names')
    rows = restore_raw.inventory(raw)
    assert sum(r['missing'] for r in rows) == 1
    result = restore_raw.restore(raw, rows)
    assert (raw / 'nhl_names.json').read_bytes() == b'newer names'
    assert (raw / 'nfl_week_2020.csv').read_bytes() == b'history'
    assert {r['status'] for r in result} == {'restored_verified', 'existing_preserved'}
    assert all(r['status'] == 'existing_preserved' for r in restore_raw.restore(raw, rows))


def test_corrupt_member_never_becomes_a_runtime_input(tmp_path):
    raw = tmp_path / 'raw'
    archive(raw, {'nhl_names.json': b'names'}, corrupt=True)
    with pytest.raises(ValueError, match='SHA256'):
        restore_raw.restore(raw, restore_raw.inventory(raw))
    assert not (raw / 'nhl_names.json').exists()
    assert list(raw.glob('.raw_restore_*.partial'))


@pytest.mark.parametrize('name', ['../outside', '/absolute', '.ops_archives/replace', 'x/../../outside'])
def test_unsafe_destinations_are_refused(tmp_path, name):
    with pytest.raises(ValueError, match='Unsafe'):
        restore_raw.destination(tmp_path, name)


def test_symlink_parent_is_refused(tmp_path):
    (tmp_path / 'linked').symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(ValueError, match='Symlink'):
        restore_raw.destination(tmp_path, 'linked/input.json')


def test_nhl_runtime_selects_season_from_usable_rows(tmp_path, monkeypatch):
    from models import nhl
    raw = tmp_path / 'raw'
    boxes = raw / 'nhl_box'
    boxes.mkdir(parents=True)
    (raw / 'nhl_names.json').write_text(json.dumps({'7': 'Test Skater'}))
    coef = tmp_path / 'coef.json'
    coef.write_text(json.dumps(dict(w=[0], mu=[], sd=[])))
    monkeypatch.setattr(nhl, 'RAW', str(raw))
    monkeypatch.setattr(nhl, 'COEF', str(coef))
    for gid, day in [('2025020001', '2025-10-10'), ('2026020001', '2026-10-10')]:
        box = dict(gameDate=day, startTimeUTC=day+'T23:00:00Z',
                   awayTeam=dict(abbrev='STL'), homeTeam=dict(abbrev='NJD'),
                   playerByGameStats=dict(awayTeam={}, homeTeam=dict(forwards=[
                       dict(playerId=7, name=dict(default='T. Skater'), toi='20:00', sog=2)])))
        (boxes / (gid + '.json')).write_text(json.dumps(box))
    (boxes / '401892563.json').write_text(json.dumps({'boxscore': {'teams': []}}))
    rt = nhl.Runtime()
    assert rt.ok and rt.by[7][0]['season'] == '2026'
    assert len(rt.by[7]) == 1
    assert 0 < rt.predict('Test Skater', '2026-11-05', 1.5) < 1


def test_game_predictor_skips_retired_artifacts(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setitem(sys.modules, 'fetch', SimpleNamespace(
        ROOT=tmp_path, get=lambda *a: pytest.fail('unexpected fetch'),
        espn=lambda league, day: calls.append(league) or {'events': []}))
    monkeypatch.setitem(sys.modules, 'train_eval', SimpleNamespace(
        load_games=lambda *a, **k: pytest.fail('unexpected history read'),
        features=None, ART=tmp_path, team=None))
    monkeypatch.setattr(sys, 'argv', ['predict_daily.py', '--date', '2026-11-05'])
    path = Path(__file__).resolve().parents[1] / 'models/v2/games/predict_daily.py'
    spec = importlib.util.spec_from_file_location('restore_games_predict', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with pytest.raises(RuntimeError, match='No scheduled games'):
        module.main()
    assert calls == ['nfl']


def test_nba_daily_state_matches_training_path(tmp_path, monkeypatch):
    root = Path(__file__).resolve().parents[1]
    monkeypatch.setitem(sys.modules, 'data', SimpleNamespace(ROOT=root, RAW=tmp_path))
    monkeypatch.syspath_prepend(str(root / 'models/v2/market'))
    path = root / 'models/v2/nba/features.py'
    spec = importlib.util.spec_from_file_location('restore_nba_features', path)
    features = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(features)
    monkeypatch.setitem(sys.modules, 'features', features)
    path = root / 'models/v2/nba/v3_features.py'
    spec = importlib.util.spec_from_file_location('restore_nba_v3', path)
    v3 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v3)
    games = []
    for n in range(1, 7):
        day = f'2026-10-{n:02}'
        rows = [dict(pid=pid, name=pid, team=team, opponent=opp, home=int(team=='BOS'),
                     date=day, gid=day, minutes=30., starter=1, position='G',
                     points=20., rebounds=5., assists=6., threes=2., three_attempts=5.,
                     fga=15., fta=4., turnovers=2., orb=1.)
                for pid, team, opp in [('1', 'BOS', 'NYK'), ('2', 'BOS', 'NYK'), ('3', 'NYK', 'BOS')]
                if not (n == 5 and pid == '2')]
        games.append(dict(date=day, gid=day, rows=rows, teams=[]))
    for builder in (features.build, v3.build3):
        panel, full = builder(deepcopy(games), until='2026-10-06')
        empty, lean = builder(deepcopy(games), until='2026-10-06', history_only=True)
        assert not panel.empty and empty.empty
        assert dict(full.players) == dict(lean.players)
        assert dict(full.teams) == dict(lean.teams)
        assert full.last_date == lean.last_date == '2026-10-05'
        assert full.make('1','BOS','NYK',1,'2026-10-06') == lean.make('1','BOS','NYK',1,'2026-10-06')
        if builder == v3.build3:
            assert full.make3('1','BOS','NYK',1,'2026-10-06',['2']) == lean.make3('1','BOS','NYK',1,'2026-10-06',['2'])


def test_nfl_future_only_preserves_forecasts_and_prior_histories():
    import pandas as pd
    path = Path(__file__).resolve().parents[1] / 'models/v2/nfl/core.py'
    spec = importlib.util.spec_from_file_location('restore_nfl_core', path)
    core = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(core)
    games = []
    rows = []
    for n in range(1, 6):
        day = f'2026-10-{n:02}'
        games.append(dict(game_id=str(n), gameday=day, home_team='A', away_team='B',
                          total_line=44., spread_line=3., roof='dome', temp=None, wind=None))
        if n == 5: continue
        for team in ('A', 'B'):
            rows.append(dict(player_id=team, player_display_name='Player '+team,
                             team=team, position='WR', season=2026, week=n,
                             game_id=str(n), date=day, **{s:float(n) for s in core.STATS}))
    d = pd.DataFrame(rows)
    g = pd.DataFrame(games).set_index('game_id', drop=False)
    future = [dict(player_id='A', player_display_name='Player A', team='A',
                   position='WR', season=2026, week=5, game_id='5', date='2026-10-05', future=True)]
    full = core.build(d, g, future=future)
    lean = core.build(d, g, future=future, future_only=True)
    expected = full[full.date == '2026-10-05'].reset_index(drop=True)
    pd.testing.assert_frame_equal(expected, lean.reset_index(drop=True))
    assert all(lean.features_asof < lean.date)
