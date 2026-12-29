import json
import sqlite3
from datetime import datetime, timezone

from scripts.freeze_status import report


def fixture_db(tmp_path, until):
    with sqlite3.connect(tmp_path / 'snapshots.db') as c:
        c.executescript('CREATE TABLE kalshi_ladder_snapshot(fetched_at TEXT); CREATE TABLE http_backoff(origin TEXT,blocked_until REAL);')
        c.execute('INSERT INTO kalshi_ladder_snapshot VALUES(?)', ('2026-10-22T17:01:04+00:00',))
        c.execute('INSERT INTO http_backoff VALUES(?,?)', ('https://api.elections.kalshi.com', until))
    with sqlite3.connect(tmp_path / 'master.db') as c:
        c.executescript('CREATE TABLE list_snapshots(tag TEXT,list_date TEXT,version INT,created_at TEXT,n INT);')
        c.executemany('INSERT INTO list_snapshots VALUES(?,?,?,?,?)', [('alt', '2026-10-28', 1, 'old', 0), ('alt', '2026-10-28', 2, 'new', 5)])


def test_readiness_expired_backoff_and_latest_version(tmp_path):
    fixture_db(tmp_path, 1)
    folder = tmp_path / 'predictions'
    folder.mkdir()
    (folder / 'nba_2026-10-28.json').write_text('{}')
    result = report('2026-10-28', tmp_path, datetime(2026, 10, 28, tzinfo=timezone.utc))
    assert result['backoff_active'] is False
    assert 'No fresh' in result['reason']
    assert result['lists'] == [dict(tag='alt', version=2, created_at='new', n=5)]
    assert result['predictions']['nba'] is True
    with sqlite3.connect(tmp_path / 'snapshots.db') as c:
        assert c.execute('SELECT blocked_until FROM http_backoff').fetchone()[0] == 1


def test_readiness_backoff_eta_and_missing_databases(tmp_path):
    assert 'snapshots_error' in report('2026-10-28', tmp_path)
    fixture_db(tmp_path, 2000000000)
    result = report('2026-10-28', tmp_path, datetime(2026, 10, 28, tzinfo=timezone.utc))
    assert result['backoff_active']
    assert result['backoff_until'] in result['reason']


def test_empty_alt_freeze_idempotent():
    import daily_top50 as d
    c = sqlite3.connect(':memory:')
    data = dict(tag='list:alt50:all', kind='alt50', date='2026-10-28', generated_at='2026-10-28T00:00:00+00:00', rows=[], rules={}, excluded={}, considered=0)
    first = d.freeze(c, data)
    assert first[2]
    assert d.freeze(c, data) == (first[0], first[1], False)


def test_cached_market_reader_rejects_old_captures(tmp_path, monkeypatch):
    import top_lists
    from scripts.rebuild_freezes import captured_markets
    path = tmp_path / 'captures.db'
    now = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(path) as c:
        c.execute('CREATE TABLE kalshi_ladder_snapshot(ticker TEXT,raw_json TEXT,fetched_at TEXT)')
        c.executemany('INSERT INTO kalshi_ladder_snapshot VALUES(?,?,?)', [('OLD', '{}', '2020-01-01T00:00:00+00:00'), ('NEW', json.dumps({'yes_ask': 50}), now)])
    monkeypatch.setattr(top_lists, 'snap_db', lambda: sqlite3.connect(path))
    assert captured_markets(['OLD', 'NEW']) == {'NEW': {'yes_ask': 50}}


def test_refresh_schedule_includes_tomorrow_and_nfl(tmp_path, monkeypatch):
    import app
    import recorder.kalshi_refresh as refresh
    from datetime import timedelta
    path = tmp_path / 'events.db'
    now = datetime.now(timezone.utc)
    with sqlite3.connect(path) as c:
        c.execute('CREATE TABLE events(league TEXT,start_utc TEXT)')
        c.executemany('INSERT INTO events VALUES(?,?)', [('nba', (now-timedelta(hours=1)).isoformat()), ('nfl', (now+timedelta(hours=1)).isoformat()), ('nhl', (now+timedelta(days=1)).isoformat()), ('nba', (now+timedelta(days=3)).isoformat())])
    def db():
        c = sqlite3.connect(path)
        c.row_factory = sqlite3.Row
        return c
    monkeypatch.setattr(app, 'db', db)
    assert {g['league'] for g in refresh.today_games()} == {'nfl', 'nhl'}


def test_stale_offline_retry_and_backoff_retain_board():
    from scripts.rebuild_freezes import retain_frozen
    data = dict(kind='alt50', rows=[])
    assert retain_frozen(data, dict(ladder_age_seconds=301, backoff_active=False))
    assert retain_frozen(data, dict(ladder_age_seconds=10, backoff_active=True))
    assert retain_frozen(data, dict(ladder_age_seconds=None))
    assert not retain_frozen(data, dict(ladder_age_seconds=10, backoff_active=False))
    assert not retain_frozen(dict(kind='unders', rows=[]), dict(ladder_age_seconds=301))


def test_missing_board_tickers_retained_even_when_other_ladders_fresh():
    from scripts.rebuild_freezes import retain_frozen
    data = dict(kind='alt50', rows=[], verification=dict(dropped={'missing ticker': 50}))
    fresh = dict(ladder_age_seconds=10, backoff_active=False)
    assert retain_frozen(data, fresh)
    assert not retain_frozen(dict(data, rows=[{}]), fresh)
    assert not retain_frozen(dict(data, verification=dict(dropped={'closed': 50})), fresh)
    assert not retain_frozen(dict(data, verification=dict(dropped={'game started': 50})), fresh)
    assert retain_frozen(data, dict(fresh, backoff_active=True))
    assert retain_frozen(dict(data, verification=dict(dropped={'verification unavailable': 50})), fresh)
    assert retain_frozen(dict(data, verification=dict(dropped={'missing ticker': 25, 'verification unavailable': 25})), fresh)
    assert not retain_frozen(dict(data, rows=[{}]), dict(fresh, backoff_active=True))
    assert not retain_frozen(dict(data, kind='unders'), dict(fresh, backoff_active=True))


def test_captured_ticker_exact_match_revalidates(tmp_path, monkeypatch):
    import top_lists
    import alt50
    from scripts.rebuild_freezes import captured_markets
    from datetime import timedelta
    path = tmp_path / 'captures.db'
    now = datetime.now(timezone.utc)
    with sqlite3.connect(path) as c:
        c.execute('CREATE TABLE kalshi_ladder_snapshot(ticker TEXT,raw_json TEXT,fetched_at TEXT)')
        c.executemany('INSERT INTO kalshi_ladder_snapshot VALUES(?,?,?)', [
            ('EXACT', json.dumps(dict(status='open', yes_ask=70)), now.isoformat()),
            ('EXACT', json.dumps(dict(status='closed', yes_ask=10)), (now-timedelta(minutes=1)).isoformat()),
            ('OTHER', json.dumps(dict(status='open', yes_ask=20)), now.isoformat())])
    monkeypatch.setattr(top_lists, 'snap_db', lambda: sqlite3.connect(path))
    markets = captured_markets()
    rows, counts = alt50.verify([dict(kalshi_ticker=t, hit_prob=.9, uncalibrated=False,
        start_utc=(now+timedelta(hours=2)).isoformat()) for t in ('EXACT', 'EXAC')], now, lambda ts: markets)
    assert counts == dict(candidates=2, verified=1, dropped={'missing ticker': 1})
    assert rows[0]['kalshi_ticker'] == 'EXACT'
    assert rows[0]['yes_ask'] == 70


def test_rebuild_skips_backoff_before_capture_or_build(monkeypatch):
    from scripts import rebuild_freezes, freeze_status
    monkeypatch.setattr(freeze_status, 'report', lambda date: dict(backoff_active=True, reason='Kalshi HTTP backoff until later'))
    def unexpected():
        raise AssertionError('must skip before reading captures')
    monkeypatch.setattr(rebuild_freezes, 'captured_markets', unexpected)
    assert rebuild_freezes.rebuild('2026-10-28') == [dict(date='2026-10-28', skipped='Rebuild skipped: Kalshi HTTP backoff until later')]


def test_rebuild_retains_good_snapshot_and_freezes_new_rows(tmp_path, monkeypatch):
    from contextlib import contextmanager
    import app
    import alt50
    import daily_top50 as d
    import top_lists
    import unders_list
    from scripts import rebuild_freezes, freeze_status

    c = sqlite3.connect(':memory:')
    c.execute('CREATE TABLE list_snapshots(id INT, tag TEXT, list_date TEXT, version INT, n INT)')
    c.executemany('INSERT INTO list_snapshots VALUES(?,?,?,?,?)', [
        (4, 'alt', '2026-10-28', 4, 50),
        (5, 'alt', '2026-10-28', 5, 0),
        (6, 'alt', '2026-10-28', 6, 50),
    ])
    @contextmanager
    def db():
        yield c
    monkeypatch.setattr(app, 'db', db)
    monkeypatch.setattr(freeze_status, 'report', lambda date: dict(backoff_active=False, ladder_age_seconds=10, reason='fresh'))
    monkeypatch.setattr(rebuild_freezes, 'captured_markets', lambda: {})
    monkeypatch.setattr(alt50, 'SPORTS', ())
    monkeypatch.setattr(alt50, 'candidates', lambda *a: [])
    data = dict(kind='alt50', tag='alt', rows=[], rules={}, verification=dict(dropped={'missing ticker': 50}))
    monkeypatch.setattr(alt50, 'build', lambda *a, **kw: data)
    monkeypatch.setattr(alt50, 'to_md', lambda *a: 'board')
    monkeypatch.setattr(d, 'ROOT', tmp_path)
    monkeypatch.setattr(d, 'build', lambda *a: dict(kind='top50', tag='top', rows=[], rules={}))
    monkeypatch.setattr(d, 'to_md', lambda *a: 'top')
    monkeypatch.setattr(top_lists, 'SPORTS', ())
    monkeypatch.setattr(unders_list, 'build', lambda *a: dict(kind='unders', tag='under', rows=[], rules={}))
    frozen = []
    def freeze(conn, board):
        frozen.append(board['tag'])
        return 10, 7, True
    monkeypatch.setattr(d, 'freeze', freeze)

    result = rebuild_freezes.rebuild('2026-10-28')
    assert result[0]['snapshot_id'] == 6  # Preserve a newer one-shot restore.
    assert result[0]['rows'] == 50
    assert frozen == ['top', 'under']  # Non-alt50 empty boards keep their behavior.
    assert c.execute('SELECT count(*) FROM list_snapshots').fetchone()[0] == 3

    c.execute('DELETE FROM list_snapshots WHERE id=6')
    assert rebuild_freezes.rebuild('2026-10-28')[0]['snapshot_id'] == 4
    frozen.clear()
    data['rows'] = [{'kalshi_ticker': 'existing-candidate'}]
    assert rebuild_freezes.rebuild('2026-10-28')[0]['created'] is True
    assert frozen == ['alt', 'top', 'under']
    c.close()


def test_retain_frozen_cutoff_is_not_unavailability():
    from scripts.rebuild_freezes import retain_frozen
    fresh = dict(ladder_age_seconds=10, backoff_active=False)
    data = dict(kind='alt50', rows=[], verification=dict(dropped={
        'missing ticker': 10, 'not verified (below cutoff)': 100}))
    assert not retain_frozen(data, fresh)
    assert not retain_frozen(dict(data, rows=[{}]), fresh)
