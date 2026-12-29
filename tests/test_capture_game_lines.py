import json
import sqlite3
from pathlib import Path

import pytest

from scripts.capture_game_lines import ingest, parse_event, parse_odds, Fetcher


@pytest.fixture
def db():
    # Match the production schema without opening any production database.
    c = sqlite3.connect(':memory:')
    c.executescript('''
    CREATE TABLE game_events(event_key TEXT PRIMARY KEY,sport TEXT,season INTEGER,game_date TEXT,home TEXT,away TEXT,source_event_id TEXT,completed INTEGER);
    CREATE TABLE game_lines(sport TEXT,season INTEGER,game_date TEXT,event_key TEXT,home TEXT,away TEXT,book_or_source TEXT,market TEXT,line REAL,home_price REAL,away_price REAL,over_price REAL,under_price REAL,is_open INTEGER,is_close INTEGER,source TEXT,source_url TEXT,fetched_at TEXT,sha256 TEXT,price_assumed INTEGER,closing_status TEXT,notes TEXT,UNIQUE(event_key,book_or_source,market,is_open,is_close,source));
    CREATE TABLE game_results(sport TEXT,event_key TEXT PRIMARY KEY,home_score REAL,away_score REAL,h1_home REAL,h1_away REAL,period_scores_json TEXT,ot INTEGER);
    CREATE TABLE provenance(source TEXT,url TEXT PRIMARY KEY,robots_status TEXT,terms_note TEXT,rows INTEGER,fetched_at TEXT,sha256 TEXT,price_note TEXT);
    CREATE TABLE raw_manifest(path TEXT PRIMARY KEY,url TEXT,fetched_at TEXT,sha256 TEXT,status INTEGER);
    ''')
    yield c
    c.close()


def event(sport='NBA', final=False, state=None, name=None):
    raw = dict(id='123', date='2026-10-30T02:00Z', season=dict(year=2027 if sport != 'NFL' else 2026), competitions=[dict(
        status=dict(type=dict(state=state or ('post' if final else 'pre'), completed=final, name=name or ('STATUS_FINAL' if final else 'STATUS_SCHEDULED')), period=5 if final else 0),
        competitors=[dict(homeAway=s, team=dict(displayName=n, abbreviation=a), score=score,
                          linescores=[dict(value=x) for x in values])
                     for s, n, a, score, values in [('home', 'Home Team', 'NJ', '105', [25, 25, 25, 20, 10]), ('away', 'Away Team', 'LA', '100', [25, 25, 25, 20, 5])]])])
    return parse_event(sport, raw)


def receipt(stamp='2026-10-30T01:55:00+00:00', sha='abc'):
    return dict(url='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=123', fetched_at=stamp, sha256=sha)


def odds():
    return [dict(provider=dict(name='DraftKings'), moneyline=dict(home=dict(close=dict(odds='-120'), open=dict(odds='EVEN')), away=dict(close=dict(odds='+100'), open=dict(odds='-110'))),
                 pointSpread=dict(home=dict(close=dict(line='+1.5', odds='-110')), away=dict(close=dict(line='-1.5', odds='-110'))),
                 total=dict(over=dict(close=dict(line='o220.5', odds='-105')), under=dict(close=dict(line='u220.5', odds='-115'))))]


def test_nested_odds_and_home_handicap():
    rows = parse_odds(odds())
    assert len(rows) == 4
    total = next(x for x in rows if x['market'] == 'total')
    assert (total['line'], total['over_price'], total['under_price']) == (220.5, -105, -115)
    assert next(x for x in rows if x['market'] == 'spread')['line'] == 1.5
    assert next(x for x in rows if x['phase'] == 'open')['home_price'] == 100


def test_legacy_away_favorite_missing_prices_and_mismatched_lines():
    rows = parse_odds([dict(provider=dict(name='Book'), spread=-3.5, homeTeamOdds=dict(favorite=False, moneyLine=120), awayTeamOdds=dict(favorite=True), overUnder=41.5)])
    assert next(x for x in rows if x['market'] == 'spread')['line'] == 3.5
    assert all(x['price_assumed'] for x in rows)
    assert all(x['away_price'] is None for x in rows)
    o = odds(); o[0]['total']['under']['close']['line'] = 'u221.5'
    assert not any(x['market'] == 'total' for x in parse_odds(o))


def test_event_dates_seasons_and_final_periods():
    e = event()
    assert (e['season'], e['game_date']) == (2026, '2026-10-29')
    e = event(final=True)
    assert e['result'][2:6] == (105, 100, 50, 50)
    assert e['result'][-1] == 1
    nhl = event('NHL', True)
    assert (nhl['home'], nhl['away']) == ('NJD', 'LAK')
    assert nhl['result'][4:6] == (None, None)
    assert event('NFL')['season'] == 2026


def test_append_only_idempotent_and_multiple_capture_times(db):
    e = event()
    assert ingest(db, e, odds(), receipt()) > 0
    assert ingest(db, e, odds(), receipt()) == 0
    count = db.execute('SELECT count(*) FROM game_lines').fetchone()[0]
    ingest(db, e, odds(), receipt('2026-10-30T01:56:00+00:00'))
    assert db.execute('SELECT count(*) FROM game_lines').fetchone()[0] == 2 * count
    assert db.execute('SELECT sum(is_close) FROM game_lines').fetchone()[0] == 0


def test_final_appends_close_only_for_latest_actual_pregame(db):
    e = event()
    ingest(db, e, odds(), receipt())
    changed = odds(); changed[0]['moneyline']['home']['close']['odds'] = '-140'
    ingest(db, e, changed, receipt('2026-10-30T01:59:00+00:00', 'new'))
    r = receipt('2026-10-30T05:00:00+00:00', 'final')
    ingest(db, event(final=True), odds(), r)
    assert db.execute('SELECT count(*) FROM game_results').fetchone()[0] == 1
    assert db.execute('SELECT count(*) FROM game_lines WHERE is_close=1').fetchone()[0] == 3
    assert db.execute("SELECT home_price,fetched_at FROM game_lines WHERE is_close=1 AND market='moneyline'").fetchone() == (-140, '2026-10-30T01:59:00+00:00')
    assert ingest(db, event(final=True), odds(), r) == 0
    # Prior event row is immutable. Results, not this legacy field, establish completion.
    assert db.execute('SELECT completed FROM game_events').fetchone()[0] == 0


def test_backfill_never_claims_asof_or_close_and_stale_pregame_not_close(db):
    ingest(db, event(), odds(), receipt('2026-10-30T01:00:00+00:00'))
    ingest(db, event(final=True), odds(), receipt('2026-10-31T01:00:00+00:00'))
    assert db.execute('SELECT sum(is_close) FROM game_lines').fetchone()[0] == 0
    assert db.execute("SELECT count(*) FROM game_lines WHERE closing_status='retrospective_close_timing_unverified'").fetchone()[0] == 3


@pytest.mark.parametrize('state,name,done', [('in', 'STATUS_IN_PROGRESS', False), ('pre', 'STATUS_POSTPONED', False), ('post', 'STATUS_CANCELED', True)])
def test_no_live_or_canceled_scores_or_quotes(db, state, name, done):
    e = event(final=done, state=state, name=name)
    ingest(db, e, odds(), receipt())
    assert db.execute('SELECT count(*) FROM game_results').fetchone()[0] == 0
    assert db.execute('SELECT count(*) FROM game_lines').fetchone()[0] == 0


def test_native_id_reuses_existing_key(db):
    e = event('NFL', True)
    db.execute('INSERT INTO game_events VALUES (?,?,?,?,?,?,?,?)', ('nfl:canonical', 'NFL', 2026, '2026-10-29', 'HOME', 'AWAY', '123', 1))
    ingest(db, e, odds(), receipt('2026-10-31T01:00:00+00:00'))
    assert db.execute('SELECT count(*) FROM game_events').fetchone()[0] == 1
    assert db.execute('SELECT event_key FROM game_results').fetchone()[0] == 'nfl:canonical'


def test_fetcher_allowlist(tmp_path):
    fetch = Fetcher(tmp_path)
    with pytest.raises(ValueError, match='only public ESPN'):
        fetch.get('https://api.elections.kalshi.com/trade-api/v2/markets')


def test_fetcher_receipt_hash_and_cache(tmp_path):
    import hashlib
    class Response:
        content = b'{"events": []}'
        def raise_for_status(self):
            pass
    class Session:
        calls = 0
        def get(self, url, timeout):
            self.calls += 1
            return Response()
    fetch = Fetcher(tmp_path)
    fetch.session = Session()
    url = 'https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard?dates=20261029'
    data, r = fetch.get(url)
    assert fetch.get(url) == (data, r)
    assert fetch.session.calls == 1
    assert r['sha256'] == hashlib.sha256(Response.content).hexdigest()
    assert Path(r['path']).read_bytes() == Response.content
    assert json.loads(Path(r['receipt_path']).read_text()) == r


def test_current_node_wins_over_old_close():
    o = odds()
    o[0]['moneyline']['home']['current'] = dict(odds='-150')
    assert next(r for r in parse_odds(o) if r['market'] == 'moneyline' and r['phase'] == 'close')['home_price'] == -150


def test_cbb_scoreboard_url_and_half_scores():
    from datetime import date
    from scripts.capture_game_lines import parse_event, regulation_periods, scoreboard_url
    assert 'CBB' in __import__('scripts.capture_game_lines', fromlist=['SPORTS']).SPORTS
    url = scoreboard_url('CBB', date(2026, 11, 30))
    assert url.endswith('/mens-college-basketball/scoreboard?dates=20261130&groups=50&limit=1000')
    assert 'limit=1000' in url and 'groups=50' in url
    assert scoreboard_url('NBA', date(2026, 11, 30)).endswith('limit=100')
    assert regulation_periods('CBB') == 2
    raw = dict(id='401900001', date='2026-11-04T02:00Z', season=dict(year=2027), competitions=[dict(
        status=dict(type=dict(state='post', completed=True, name='STATUS_FINAL'), period=2),
        competitors=[dict(homeAway=s, team=dict(displayName=n, abbreviation=a), score=score,
                          linescores=[dict(value=x) for x in values])
                     for s, n, a, score, values in [
                         ('home', "Saint Mary's Gaels", 'SMC', '78', [40, 38]),
                         ('away', 'North Dakota State Bison', 'NDSU', '61', [30, 31]),
                     ]])])
    parsed = parse_event('CBB', raw)
    assert parsed['season'] == 2027
    assert parsed['home'] == "Saint Mary's Gaels"
    assert parsed['result'][2:6] == (78, 61, 40, 30)
    assert parsed['result'][-1] == 0
    raw['competitions'][0]['status']['period'] = 3
    assert parse_event('CBB', raw)['result'][-1] == 1
