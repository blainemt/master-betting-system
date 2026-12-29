import picks
from research.model_shrink.evaluate import candidate


def test_bucket_uses_history_without_names():
    assert picks.shrink_bucket(dict(p_market=.5, history_n=4)) == 'main:low'
    assert picks.shrink_bucket(dict(p_market=.9, rookie=True)) == 'alt:low'
    assert picks.shrink_bucket(dict(p_market=.9)) == 'alt:unknown'


def test_candidate_selects_crossed_market_params(tmp_path, monkeypatch):
    import json
    v1 = {'params': {'prop': dict(shrink=.85, w=.35), 'game': dict(shrink=.85, w=.15)}}
    version = candidate(v1)
    (tmp_path/'registry.json').write_text(json.dumps(dict(current=version['version'], versions=[version])))
    monkeypatch.setenv('MB_ITERATION_DIR', str(tmp_path))
    leg = dict(player='any', market='PROP:player_points', p_market=.55, p_model=.65)
    assert picks.calibration_params(leg) == dict(shrink=.95, w=.175)
    leg['p_market'] = .8
    assert picks.calibration_params(leg) == v1['params']['prop']
    leg['history_n'] = 3
    assert picks.calibration_params(leg) == dict(shrink=.95, w=.175)


def test_history_counts_are_same_season_prior_distinct_games():
    from models.history_metadata import from_rows
    rows = [dict(gid=str(i), date='2026-10-20') for i in range(3)]
    rows += [rows[0], dict(gid='old', date='2025-10-20'),
             dict(gid='same', date='2026-10-28'), dict(gid='future', date='2026-10-29')]
    metadata = from_rows(rows, '2026-10-28', 'synthetic')
    assert metadata['history_n'] == metadata['sample_size'] == 3
    assert metadata['rookie'] is None
    assert picks.shrink_bucket(dict(p_market=.5, **metadata)) == 'main:low'
    assert picks.shrink_bucket(dict(p_market=.5, history_n=40)) == 'main:established'
    assert picks.shrink_bucket(dict(p_market=.5, **from_rows([], '2026-10-28', None))) == 'main:unknown'


def test_snapshot_reader_preserves_unknown():
    import json
    from research.model_shrink.evaluate import snapshot_history
    assert snapshot_history({}) == {}
    assert snapshot_history({'entry_snapshot_json': 'invalid'}) == {}
    assert snapshot_history({'entry_snapshot_json': json.dumps({'history_n': 3})}) == {'history_n': 3}


def test_freeze_writer_includes_immutable_history(tmp_path, monkeypatch):
    import json
    import sqlite3
    from contextlib import contextmanager
    from types import SimpleNamespace
    import edge_log
    from models.history_metadata import from_rows
    path = tmp_path / 'freeze.db'
    @contextmanager
    def db():
        with sqlite3.connect(path) as c:
            c.row_factory = sqlite3.Row
            yield c
    with db() as c:
        edge_log.init(c)
        c.execute('CREATE TABLE events(event_id TEXT, start_utc TEXT)')
    metadata = from_rows([dict(gid=str(i), date='2098-10-20') for i in range(3)],
                         '2098-10-28', 'synthetic')
    monkeypatch.setattr('models.history_metadata.for_leg', lambda leg: metadata)
    leg = dict(league='nba', event_id='test', player='Synthetic', market='PROP:player_points',
               selection='over', line=20.5, p=.6, p_model=.6, p_market=.5,
               start_utc='2098-10-28T20:00:00+00:00')
    edge_log.log_legs(SimpleNamespace(db=db), [leg])
    with db() as c:
        row = c.execute('SELECT * FROM pick_log').fetchone()
        saved = json.loads(row['entry_snapshot_json'])
        assert {key: saved[key] for key in metadata} == metadata
        assert saved['capture_probabilities']['raw_model_prob'] == .6
        import pytest
        with pytest.raises(sqlite3.IntegrityError):
            c.execute("UPDATE pick_log SET entry_snapshot_json='{}'")
