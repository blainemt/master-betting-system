import sqlite3
from models.real_kalshi import normalized_leg


def test_receipt_without_strike_uses_exact_ticker_threshold():
    c = sqlite3.connect(':memory:')
    c.row_factory = sqlite3.Row
    c.execute('CREATE TABLE events(event_id,league,start_utc,away_abbr,home_abbr)')
    c.execute("INSERT INTO events VALUES('e','nba','2026-10-30T02:00:00+00:00','MEM','POR')")
    leg = dict(ticker='KXNBAPTS-26OCT29MEMPOR-PORJMORANT1-25', player='Ja Morant', side='no', ask=.86)
    r = normalized_leg(c, leg)
    assert (r['line'], r['selection'], r['player']) == (24.5, 'under', 'Ja Morant')
    assert r['model_prob'] is None
    assert normalized_leg(c, dict(leg, ticker=leg['ticker'].rsplit('-', 1)[0]+'-bad')) is None
    # An explicit unsupported strike must not silently fall back to the ticker.
    assert normalized_leg(c, dict(leg, strike='unresolved')) is None


def test_recorded_raw_probability_aliases_exclude_adjusted_and_market_values():
    c = sqlite3.connect(':memory:')
    c.row_factory = sqlite3.Row
    c.execute('CREATE TABLE events(event_id,league,start_utc,away_abbr,home_abbr)')
    c.execute("INSERT INTO events VALUES('e','nfl','2026-11-03T01:15:00+00:00','CHI','SEA')")
    leg = dict(ticker='KXNFLRECYDS-26NOV02CHISEA-SEACKUPP10-10', player='Cooper Kupp',
               side='yes', p_raw=.815, p_cal=.79, p=.78, ask_now=.82, book_nb=.75)
    r = normalized_leg(c, leg)
    assert r['model_prob'] == .815
    assert r['venue_price'] == .82
    assert r['line'] == 9.5
    assert normalized_leg(c, dict(leg, model=.83))['model_prob'] == .83
    assert normalized_leg(c, dict(leg, model=.83, hit_prob=.84))['model_prob'] == .84
    no_raw = {k:v for k,v in leg.items() if k != 'p_raw'}
    assert normalized_leg(c, no_raw)['model_prob'] is None


def test_nfl_passing_yards_and_jacksonville_contract_alias():
    c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
    c.execute('CREATE TABLE events(event_id,league,start_utc,away_abbr,home_abbr)')
    c.execute("INSERT INTO events VALUES('jax','nfl','2026-11-01T18:00:00+00:00','IND','JAX')")
    r=normalized_leg(c,dict(ticker='KXNFLPASSYDS-26NOV01INDJAC-JACTLAWRENCE16-175',
                            player='Trevor Lawrence',p_raw=.9,ask_now=.85))
    assert (r['event_id'],r['market'],r['line']) == ('jax','PROP:player_pass_yds',174.5)
    r=normalized_leg(c,dict(ticker='KXNFLRECYDS-26NOV01INDJAC-INDJDOWNS2-15',
                            player='Josh Downs',p_raw=.9))
    assert r['event_id']=='jax' and r['market']=='PROP:player_reception_yds'


def test_nfl_touchdown_receipt_keeps_exact_contract_without_inventing_stats():
    c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
    c.execute('CREATE TABLE events(event_id,league,start_utc,away_abbr,home_abbr)')
    c.execute("INSERT INTO events VALUES('e','nfl','2026-11-01T18:00:00+00:00','IND','JAX')")
    r=normalized_leg(c,dict(ticker='KXNFLTD-26NOV01INDJAC-INDJTAYLOR28-1',player='Jonathan Taylor'))
    assert (r['event_id'],r['market'],r['line']) == ('e','PROP:player_touchdowns',.5)
    assert r['model_prob'] is None
