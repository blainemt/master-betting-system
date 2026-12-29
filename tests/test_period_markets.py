"""Offline period scaffolding; no data purchases or fabricated forecasts."""
import sqlite3
from types import SimpleNamespace

import pytest
from period_markets import PERIODS, map_period_market, period_availability, tag_period_quote
from ui_games import game_detail, render_period_panel


@pytest.mark.parametrize('league,periods', list(PERIODS.items()))
def test_canonical_empty(league, periods):
    rows = period_availability(league)
    assert tuple(row['period'] for row in rows) == periods
    assert all(row['quote_count'] == 0 and row['model_probability'] is None for row in rows)
    assert {row['status'] for row in rows} == {'DEFERRED' if league == 'mlb' else 'UNSUPPORTED'}


@pytest.mark.parametrize('league', ['nfl', 'nba', 'nhl', 'mlb'])
def test_all_periods_map(league):
    for period in PERIODS[league]:
        for kind in ('ML', 'SPREAD', 'TOTAL'):
            assert map_period_market(league, f'{period}_{kind}')['period'] == period


@pytest.mark.parametrize('league,market,period,kind', [
    ('nfl', 'h2h_h1', '1H', 'ML'), ('nba', 'spreads_q4', 'Q4', 'SPREAD'),
    ('nhl', 'totals_p2', 'P2', 'TOTAL'), ('mlb', 'h2h_1st_5_innings', 'F5', 'ML'),
    ('nhl', 'h2h_3_way_p1', 'P1', 'ML_3_WAY'),
    ('nba', 'alternate_totals_h2', '2H', 'ALT_TOTAL'),
])
def test_feed_aliases(league, market, period, kind):
    tags = map_period_market(league, market)
    assert tags['period'] == period and tags['period_market'] == kind
    assert tags['period_model_probability'] is None


@pytest.mark.parametrize('league,market', [
    ('nba', 'totals'), ('nba', 'TOTAL'), ('nhl', 'totals_q1'),
    ('nfl', 'h2h_f5'), ('nba', 'player_points_q1'), ('unknown', 'totals_h1'),
    ('nba', 'made_up_h1'), ('nba', None),
])
def test_unsupported(league, market):
    assert map_period_market(league, market) is None


def test_tag_only_preserves_quote():
    quote = {'market': 'totals_h1', 'price': -110, 'line': 112.5, 'id': 42}
    tagged = tag_period_quote('nba', quote)
    assert all(tagged[k] == v for k, v in quote.items())
    assert 'period' not in quote
    assert tagged['period_model_probability'] is None
    assert tag_period_quote('nba', {'market': 'TOTAL'}) == {'market': 'TOTAL'}


@pytest.mark.parametrize('price', [None, 0, 1, float('nan'), float('inf'), 'bad'])
def test_missing_or_invalid_quote_not_available(price):
    assert period_availability('nba', [{'market': 'totals_h1', 'price': price}])[0]['status'] == 'UNSUPPORTED'


def test_quote_presence_and_deferred():
    quotes = [{'market': 'totals_h1', 'price': -110}, {'market': 'TOTAL', 'price': -110}]
    rows = period_availability('nba', quotes)
    assert rows[0]['status'] == 'QUOTE PRESENT' and rows[0]['quote_count'] == 1
    assert rows[0]['model_probability'] is None
    assert rows[1]['status'] == 'UNSUPPORTED'
    assert period_availability('mlb', [{'market': 'totals_f5', 'ask': .5}])[0]['status'] == 'DEFERRED'


def test_panel_empty_and_quoted():
    assert '1H · UNSUPPORTED' in render_period_panel('nba')
    assert '1H · QUOTE PRESENT' in render_period_panel('nba', [{'market': 'totals_h1', 'price': -110}])
    assert 'F5 · DEFERRED' in render_period_panel('mlb')
    assert 'Unsupported league' in render_period_panel('<script>')
    assert '<script>' not in render_period_panel('<script>')


def test_game_detail_reads_only_matching_cached_quotes():
    c = sqlite3.connect(':memory:')
    c.row_factory = sqlite3.Row
    c.executescript("CREATE TABLE events(event_id TEXT, league TEXT);"
                    "CREATE TABLE quotes(event_id TEXT, market TEXT, price REAL);"
                    "INSERT INTO events VALUES('game','nba');"
                    "INSERT INTO quotes VALUES('other','totals_h1',-110);")
    class DB:
        def __enter__(self): return c
        def __exit__(self, *args): pass
    app = SimpleNamespace(db=DB, page=lambda title, body, *args: body,
                          game_card=lambda *args, **kwargs: '<article>Game</article>')
    assert '1H · UNSUPPORTED' in game_detail(app, 'game')
    c.execute("INSERT INTO quotes VALUES('game','totals_h1',-110)")
    assert '1H · QUOTE PRESENT' in game_detail(app, 'game')
    assert 'Unknown game' in game_detail(app, 'missing')
    c.close()


def test_freeze_persists_scoped_period_coverage_and_versions():
    import json
    from daily_top50 import freeze
    c = sqlite3.connect(':memory:')
    c.executescript('''CREATE TABLE events(event_id TEXT, league TEXT, start_utc TEXT);
        CREATE TABLE quotes(event_id TEXT, market TEXT, price REAL, fetched_at TEXT, pregame INTEGER);
        INSERT INTO events VALUES('today','nba','2026-10-29T02:00:00+00:00');
        INSERT INTO events VALUES('tomorrow','nba','2026-10-30T02:00:00+00:00');
        INSERT INTO events VALUES('hockey','nhl','2026-10-29T02:00:00+00:00');''')
    data = dict(kind='props50', sport='nba', tag='list:top50_props:nba',
                date='2026-10-28', generated_at='2026-10-28T20:00:00+00:00',
                rows=[], rules={}, excluded={}, considered=0)
    sid, version, created = freeze(c, data)
    assert created and version == 1
    def coverage(snapshot_id):
        return json.loads(c.execute('SELECT params_json FROM list_snapshots WHERE id=?',
                                   (snapshot_id,)).fetchone()[0])['period_availability']
    assert set(coverage(sid)) == {'nba'}
    assert all(r['quote_count'] == 0 for r in coverage(sid)['nba'])
    # Other dates/sports, post-freeze captures, in-play and invalid prices stay absent.
    for event, market, price, at, pregame in [
        ('tomorrow', 'totals_h1', -110, '2026-10-28T19:00:00Z', 1),
        ('hockey', 'totals_p1', -110, '2026-10-28T19:00:00Z', 1),
        ('today', 'totals_h1', -110, '2026-10-28T21:00:00Z', 1),
        ('today', 'totals_h1', -110, '2026-10-28T19:00:00Z', 0),
        ('today', 'totals_h1', 0, '2026-10-28T19:00:00Z', 1),
        ('today', 'TOTAL', -110, '2026-10-28T19:00:00Z', 1),
    ]:
        c.execute('INSERT INTO quotes VALUES(?,?,?,?,?)', (event, market, price, at, pregame))
    assert freeze(c, data) == (sid, 1, False)
    c.execute("INSERT INTO quotes VALUES('today','totals_h1',-110,'2026-10-28T19:00:00Z',1)")
    sid2, version, created = freeze(c, data)
    assert created and version == 2
    row = coverage(sid2)['nba'][0]
    assert row['quote_count'] == 1 and row['status'] == 'QUOTE PRESENT'
    assert row['model_probability'] is None and row['model_status'] == 'UNAVAILABLE'
    assert coverage(sid)['nba'][0]['quote_count'] == 0
    assert freeze(c, data) == (sid2, 2, False)
    assert c.execute('SELECT rows_json FROM list_snapshots WHERE id=?', (sid2,)).fetchone()[0] == '[]'
    c.close()


def test_freeze_period_source_missing_fails_closed():
    from period_markets import freeze_period_availability
    c = sqlite3.connect(':memory:')
    rows = freeze_period_availability(c, '2026-10-28', '2026-10-29', '2026-10-28T20:00:00Z')
    assert set(rows) == set(PERIODS)
    assert all(r['quote_count'] == 0 and r['model_probability'] is None
               for league in rows.values() for r in league)
    c.close()
