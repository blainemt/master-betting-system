import sqlite3
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from nfl_factors import alt_paper

NOW = datetime(2026, 10, 21, 20, tzinfo=timezone.utc)


@pytest.fixture
def app(monkeypatch):
    c = sqlite3.connect(':memory:')
    c.executescript('''
        CREATE TABLE events(event_id TEXT, league TEXT, start_utc TEXT);
        CREATE TABLE quotes(event_id TEXT, league TEXT, book TEXT, market TEXT,
            selection TEXT, line REAL, price REAL, fetched_at TEXT, pregame INTEGER,
            ask REAL, spread REAL);
        CREATE TABLE pick_log(event_id TEXT, flags TEXT);
    ''')
    c.execute('INSERT INTO events VALUES (?,?,?)', ('game', 'nfl', (NOW + timedelta(minutes=60)).isoformat()))
    monkeypatch.setattr(alt_paper.alt_dist, 'prob', lambda *args, **kwargs: .8)
    yield SimpleNamespace(db=lambda: c)
    c.close()


def quote(app, book='Kalshi', market='SPREAD', selection='home', line=-3.5,
          price=-110, age=1, pregame=1, ask=.4, spread=.02):
    app.db().execute('INSERT INTO quotes VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                     ('game', 'nfl', book, market, selection, line, price,
                      (NOW - timedelta(minutes=age)).isoformat(), pregame, ask, spread))


def books(app):
    quote(app, book='Book', line=-3.5)
    quote(app, book='Book', selection='away', line=3.5)


def test_kalshi_edge(app, monkeypatch):
    calls = []
    def prob(*args, **kwargs):
        calls.append((args, kwargs))
        return .8
    monkeypatch.setattr(alt_paper.alt_dist, 'prob', prob)
    books(app)
    quote(app, line=-6.5)
    legs = alt_paper.freeze(app, NOW, dry=True)
    leg = next(l for l in legs if l['venue'] == 'Kalshi')
    assert leg['venue_implied'] == pytest.approx(.4 + alt_paper.fee(.4))
    assert leg['p_market'] == pytest.approx(.39)
    assert leg['abs_edge'] == pytest.approx(.8 - leg['venue_implied'])
    assert leg['leg_key'] == 'nfl:game:SPREAD:home:-6.5:nfl_alt_dist'
    assert {'paper:nfl_alt_dist', 'paper only', 'anchor:books', 'dist:3.0'} <= set(leg['flags'])
    assert (('SPREAD', 'home', -6.5, 3.5), {'asof': '2026-10-21'}) in calls


def test_integer_lines_skipped(app):
    books(app)
    quote(app, line=-6)
    assert all(l['line'] != -6 for l in alt_paper.freeze(app, NOW, dry=True))


@pytest.mark.parametrize('age,pregame', [(21, 1), (-1, 1), (1, 0)])
def test_stale_future_or_live_quotes_ignored(app, age, pregame):
    books(app)
    quote(app, age=age, pregame=pregame)
    assert all(l['venue'] != 'Kalshi' for l in alt_paper.freeze(app, NOW, dry=True))


def test_already_frozen_event_skipped(app):
    books(app)
    quote(app)
    app.db().execute('INSERT INTO pick_log VALUES (?,?)', ('game', '["paper:nfl_alt_dist"]'))
    assert alt_paper.freeze(app, NOW, dry=True) == []


def test_kalshi_fallback_crossing(app, monkeypatch):
    anchors = []
    monkeypatch.setattr(alt_paper.alt_dist, 'prob',
                        lambda market, side, line, anchor, **kw: anchors.append(anchor) or .8)
    quote(app, line=-2.5, ask=.61)
    quote(app, line=-4.5, ask=.41)
    legs = alt_paper.freeze(app, NOW, dry=True)
    assert legs and all('anchor:kalshi' in l['flags'] for l in legs)
    assert anchors == pytest.approx([3.5, 3.5])


def test_latest_snapshot_per_book_market(app):
    books(app)
    quote(app, line=-6.5, age=2)
    quote(app, line=-7.5, age=1)
    legs = alt_paper.freeze(app, NOW, dry=True)
    assert [l['line'] for l in legs if l['venue'] == 'Kalshi'] == [-7.5]


@pytest.mark.parametrize('minutes,eligible', [(5, False), (6, True), (90, True), (91, False)])
def test_decision_window(app, minutes, eligible):
    books(app)
    app.db().execute('UPDATE events SET start_utc=?', ((NOW + timedelta(minutes=minutes)).isoformat(),))
    assert bool(alt_paper.freeze(app, NOW, dry=True)) is eligible


def test_books_median_and_pairwise_no_vig(app):
    books(app)
    quote(app, book='Other', price=150)
    quote(app, book='Other', selection='away', line=3.5, price=-150)
    leg = next(l for l in alt_paper.freeze(app, NOW, dry=True) if l['selection'] == 'home')
    assert leg['venue'] == 'books-median'
    assert leg['venue_implied'] == pytest.approx((110/210 + .4)/2)
    assert leg['p_market'] == pytest.approx(.45)
    assert len(leg['book_prices']) == 2
