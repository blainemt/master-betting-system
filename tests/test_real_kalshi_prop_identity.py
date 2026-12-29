"""Exact modern receipt metadata; all databases and receipts here are synthetic."""
import json
import sqlite3
from types import SimpleNamespace

import pytest

import edge_log
from models.real_kalshi import load_modern, normalized_leg


@pytest.fixture
def connection():
    c = sqlite3.connect(':memory:')
    c.row_factory = sqlite3.Row
    c.execute('CREATE TABLE events(event_id,league,start_utc,away_abbr,home_abbr)')
    c.execute("INSERT INTO events VALUES('e','nba','2026-10-30T02:00:00+00:00','MEM','POR')")
    yield c
    c.close()


def leg(**changes):
    return dict(ticker='KXNBAPTS-26OCT29MEMPOR-PORJMORANT1-25',
                player='Ja Morant', side='yes', p_raw=.91, ask=.86, **changes)


@pytest.mark.parametrize('strike', [None, 25, 25.0, '25+', '25+ Points'])
@pytest.mark.parametrize('side,selection', [('yes', 'over'), ('no', 'under')])
def test_consistent_prop_threshold_and_side(connection, strike, side, selection):
    row = normalized_leg(connection, dict(leg(), strike=strike, side=side))
    assert (row['line'], row['selection'], row['model_prob']) == (24.5, selection, .91)


@pytest.mark.parametrize('strike', [20, 20.0, '20+', '20+ Points', 25.9, -25,
                                    True, False, float('nan'), float('inf'),
                                    '25', '25+garbage', '25.5+', 'unresolved', [], {}])
def test_inconsistent_or_unsupported_strike_stays_unresolved(connection, strike):
    assert normalized_leg(connection, dict(leg(), strike=strike)) is None


@pytest.mark.parametrize('suffix', ['bad', '25extra', '25-1', '25.0', '', '-25'])
def test_explicit_strike_cannot_rescue_malformed_ticker(connection, suffix):
    ticker = leg()['ticker'].rsplit('-', 1)[0] + '-' + suffix
    assert normalized_leg(connection, dict(leg(), ticker=ticker, strike='25+')) is None


@pytest.mark.parametrize('side', ['YES', 'NO', 'over', 'under', '', None, True, 0])
def test_unknown_explicit_side_is_not_no(connection, side):
    assert normalized_leg(connection, dict(leg(), side=side)) is None


def test_missing_side_keeps_legacy_yes_convention(connection):
    receipt = leg()
    receipt.pop('side')
    assert normalized_leg(connection, receipt)['selection'] == 'over'


def test_conflicting_ticker_aliases_are_not_selected_by_precedence(connection):
    receipt = leg(kalshi_ticker=leg()['ticker'].rsplit('-', 1)[0] + '-20')
    assert normalized_leg(connection, receipt) is None
    receipt['kalshi_ticker'] = receipt['ticker']
    assert normalized_leg(connection, receipt)['line'] == 24.5


def test_invalid_calendar_date_is_unresolved(connection):
    assert normalized_leg(connection, dict(leg(), ticker=leg()['ticker'].replace('26OCT29', '26FEB30'))) is None


def test_conflicting_leg_never_partially_imports_ticket(connection, tmp_path):
    edge_log.init(connection)
    entry = dict(id='synthetic', venue='Kalshi', stake=2, contracts=100,
                 market_ticker='synthetic-combo', placed_at='2026-10-29T19:00:00-07:00',
                 legs=[leg(), dict(leg(), strike='20+')])
    path = tmp_path / 'synthetic.jsonl'
    path.write_text(json.dumps(entry) + '\n')
    app = SimpleNamespace(db=lambda: connection)
    load_modern(app, path)
    assert connection.execute('SELECT count(*) FROM pick_log').fetchone()[0] == 0
    assert connection.execute('SELECT count(*) FROM ticket_log').fetchone()[0] == 0
    entry['legs'][1]['strike'] = '25+ Points'
    path.write_text(json.dumps(entry) + '\n')
    load_modern(app, path)
    load_modern(app, path)
    rows = connection.execute('SELECT line,selection,model_prob,venue_price FROM pick_log').fetchall()
    assert [tuple(r) for r in rows] == [(24.5, 'over', .91, .86)] * 2
    assert connection.execute('SELECT count(*) FROM ticket_log').fetchone()[0] == 1
