import pytest
from engine import parlay_rules as rules
from engine.placeable import select, fields, build


def leg(p=.92, ask=.88, **kw):
    return dict(league='nba', player='Starter', event_id='e', market='PROP:PTS',
                venue='Kalshi', hit_prob=p, venue_price=ask,
                pregame_starter=True, in_lineup=True, **kw)


@pytest.mark.parametrize('p,ask,expected', [(.92,.88,True),(.92,.96,False),(.95,.70,False)])
def test_admission(p, ask, expected):
    result = select([leg(p, ask)])
    assert bool(result['rows']) is expected
    if expected:
        assert rules.admit(result['rows'][0]) == (True, [])
        assert result['rows'][0]['p_model'] == p
        assert result['rows'][0]['ask'] == ask
    else:
        assert result['excluded'] and result['empty_reason']


def test_filter_before_ranking_and_missing_lineup():
    missing = leg(); missing.pop('in_lineup')
    result = select([leg(.99,.98), leg(), missing, leg(b2b=True), leg(blowout_high=True)])
    assert len(result['rows']) == 1
    assert result['counts']['model89_and_ask90'] == 4
    assert 'Prop requires a starter in the confirmed lineup' in result['excluded']


def test_rules_unchanged():
    assert rules.MAX_MODEL_ASK_GAP == .15
    assert not rules.admit(fields(leg(.889,.88)))[0]
    assert rules.admit(fields(leg(.89,.90)))[0]
    assert not rules.admit(fields(leg(.92,.901)))[0]


def test_cached_ladder_model_fixture(monkeypatch):
    import top_lists as t
    from datetime import datetime, timezone
    from engine import blowout, injury_gate
    now = datetime(2026, 10, 28, 18, tzinfo=timezone.utc)
    # This cached-model test needs explicit fresh status, independent of live DB age.
    evidence = injury_gate.Evidence([dict(id=1, league='nba', player='Starter',
        status='Active', fetched_at=now.isoformat())], now=now)
    monkeypatch.setattr(injury_gate, 'load', lambda *a: evidence)
    row = leg(); row.pop('hit_prob'); row['shown_at'] = '2026-10-28T12:00:00+00:00'
    monkeypatch.setattr(t, 'kalshi_prop_rows', lambda *a: [row])
    monkeypatch.setattr(t, 'model_prob', lambda *a: {'prob': .92})
    monkeypatch.setattr(t, 'price_leg', lambda r: None)
    monkeypatch.setattr(t, '_row', lambda r, k, mp, price, date: dict(r, hit_prob=mp['prob']))
    monkeypatch.setattr(blowout, 'cached', lambda *a: {})
    monkeypatch.setattr(rules, 'core_status', lambda *a: {})
    result = build(None, None, '2026-10-28', now=now, sports=('nba',))
    assert len(result['rows']) == 1
    assert rules.admit(result['rows'][0])[0]


def test_near_miss_order_and_reasons():
    result = select([leg(.87, .88), leg(.91, .92), leg(.80, .85), leg()])
    near = result['near_misses']
    assert len(result['rows']) == 1
    assert result['near_miss_count'] == 3
    assert {r['p_model'] for r in near[:2]} == {.87, .91}
    assert near[-1]['p_model'] == .80
    assert all(not rules.admit(r)[0] and r['combo_rejection_reasons'] for r in near)
    assert near[0]['gate_margin'] == pytest.approx(-.02)


def test_near_miss_missing_and_nonfinite():
    assert select([leg(None, .88), leg(float('nan'), .88)])['near_misses'] == []


def test_captured_no_and_game_ladder(monkeypatch):
    import sqlite3
    from datetime import datetime, timezone
    import daily_top50 as d
    from engine.placeable import cached_extra_rows
    c = sqlite3.connect(':memory:'); c.row_factory = sqlite3.Row
    c.execute('CREATE TABLE events(event_id,league,start_utc,home,away,home_abbr,away_abbr)')
    c.execute("INSERT INTO events VALUES('e','nba','2026-10-29T02:00:00+00:00','Boston Celtics','New York Knicks','BOS','NYK')")
    s = sqlite3.connect(':memory:')
    s.execute('CREATE TABLE kalshi_ladder_snapshot(id INTEGER PRIMARY KEY,event_id,league,market,player,line,yes_ask,no_ask,fetched_at,ticker,raw_json)')
    for i, market, player, line, ya, na in [(1,'PROP:PTS','Starter',20.5,.4,.7), (2,'TOTAL',None,220.5,.3,.8), (3,'TOTAL',None,221,.3,.8), (4,'TOTAL',None,222.5,.4,None)]:
        s.execute('INSERT INTO kalshi_ladder_snapshot VALUES(?,?,?,?,?,?,?,?,?,?,?)', (i,'e','nba',market,player,line,ya,na,'2026-10-28T18:00:00+00:00',str(i),'{}'))
    monkeypatch.setattr(d, 'candidates', lambda *a: [])
    rows = cached_extra_rows(c,s,'nba','2026-10-28',datetime(2026,10,28,19,tzinfo=timezone.utc))
    assert [(r['kalshi_ticker'],r['contract_side'],r['selection']) for r in rows] == [('4','yes','over'),('2','yes','over'),('2','no','under'),('1','no','under')]
    assert rows[-1]['venue_price'] == .7  # observed NO, not 1-YES
    assert rows[2]['line'] == 220.5


def test_game_model_missing_fails_closed(monkeypatch):
    import top_lists as t
    import engine.placeable as p
    row = dict(leg(), player=None, market='ML', selection='home', shown_at='2026-10-28T12:00:00+00:00')
    monkeypatch.setattr(t, 'kalshi_prop_rows', lambda *a: [])
    monkeypatch.setattr(p, 'cached_extra_rows', lambda *a: [row])
    monkeypatch.setattr(t, 'model_prob', lambda *a: None)
    result = build(None,None,'2026-10-28',sports=('nba',))
    assert not result['rows']
    assert result['model_excluded'] == {'NBA/NHL game artifacts retired; no supported cached simulator result': 1}


def test_game_cached_model_admission(monkeypatch):
    import top_lists as t
    import engine.placeable as p
    from engine import blowout
    row = dict(leg(), player=None, market='ML', selection='home', shown_at='2026-10-28T12:00:00+00:00')
    monkeypatch.setattr(t, 'kalshi_prop_rows', lambda *a: [])
    monkeypatch.setattr(p, 'cached_extra_rows', lambda *a: [row])
    monkeypatch.setattr(t, 'model_prob', lambda *a: {'prob': .92})
    monkeypatch.setattr(t, 'price_leg', lambda r: None)
    kinds = []
    def display(r,k,mp,price,date):
        kinds.append(k)
        return dict(r, hit_prob=mp['prob'])
    monkeypatch.setattr(t, '_row', display)
    monkeypatch.setattr(blowout, 'cached', lambda *a: {})
    monkeypatch.setattr(rules, 'core_status', lambda *a: {})
    result = build(None,None,'2026-10-28',sports=('nba',))
    assert len(result['rows']) == 1 and kinds == ['game']
    assert rules.admit(result['rows'][0]) == (True, [])


def test_game_quotes_require_explicit_ask(monkeypatch):
    import sqlite3
    from datetime import datetime, timezone
    import daily_top50 as d
    from engine.placeable import cached_extra_rows
    c = sqlite3.connect(':memory:'); c.row_factory = sqlite3.Row
    c.execute('CREATE TABLE events(event_id,league,start_utc,home,away,home_abbr,away_abbr)')
    c.execute("INSERT INTO events VALUES('e','nfl','2026-10-29T02:00:00+00:00','Home','Away','H','A')")
    c.execute('CREATE TABLE quotes(id,event_id,league,book,market,selection,line,ask,fetched_at,pregame)')
    for i, market, selection, ask in [(1,'ML','home',.88), (2,'ML','away',None), (3,'TOTAL','under',.87)]:
        c.execute('INSERT INTO quotes VALUES(?,?,?,?,?,?,?,?,?,?)',(i,'e','nfl','Kalshi',market,selection,220.5 if market == 'TOTAL' else None,ask,'2026-10-28T18:00:00+00:00',1))
    monkeypatch.setattr(d, 'candidates', lambda *a: [])
    rows = cached_extra_rows(c,None,'nfl','2026-10-28',datetime(2026,10,28,19,tzinfo=timezone.utc))
    assert {(r['market'],r['selection']) for r in rows} == {('ML','home'),('TOTAL','under')}
    assert all(r['venue_price'] in (.88,.87) for r in rows)


def test_market_agreement_boundary_unchanged():
    assert rules.admit(fields(leg(.89, .74)))[0]
    assert not rules.admit(fields(leg(.89, .739)))[0]
    result = select([leg(.89, .74), leg(.89, .739)])
    assert len(result['rows']) == 1
    assert result['near_misses'][0]['disagreement_excess'] == pytest.approx(.001)


def test_cohort_counts_separate_numeric_and_lineup_admission():
    missing = leg(); missing['in_lineup'] = None
    result = select([leg(), missing, leg(.95, .70)])
    cell = result['cohorts']['nba|PROP:PTS']
    assert cell == dict(scored=3, model89=3, ask90=3,
                        model89_and_ask90=3, numeric_admitted=2, admitted=1)
    assert result['counts']['numeric_admitted'] == 2


@pytest.mark.parametrize('market,line,expected', [('TOTAL',220,220.5), ('SPREAD',-4,-4.5)])
def test_explicit_integer_contracts_use_equivalent_half_points(monkeypatch, market, line, expected):
    import json
    import sqlite3
    from datetime import datetime, timezone
    import daily_top50 as d
    from engine.placeable import cached_extra_rows
    c = sqlite3.connect(':memory:'); c.row_factory = sqlite3.Row
    c.execute('CREATE TABLE events(event_id,league,start_utc,home,away,home_abbr,away_abbr)')
    c.execute("INSERT INTO events VALUES('e','nba','2026-10-29T02:00:00+00:00','Boston Celtics','New York Knicks','BOS','NYK')")
    s = sqlite3.connect(':memory:')
    s.execute('CREATE TABLE kalshi_ladder_snapshot(id INTEGER PRIMARY KEY,event_id,league,market,player,line,yes_ask,no_ask,fetched_at,ticker,raw_json)')
    metadata = dict(strike_type='greater', floor_strike=abs(line), yes_sub_title='Boston wins by over 4 points')
    for i, raw in enumerate([metadata, dict(metadata, strike_type='less'), {}], 1):
        s.execute('INSERT INTO kalshi_ladder_snapshot VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                  (i,'e','nba',market,None,line,.2,.85,'2026-10-28T18:00:00+00:00',str(i),json.dumps(raw)))
    monkeypatch.setattr(d, 'candidates', lambda *a: [])
    rows = cached_extra_rows(c,s,'nba','2026-10-28',datetime(2026,10,28,19,tzinfo=timezone.utc))
    assert len(rows) == 2
    assert rows[0]['line'] == expected
    assert rows[1]['line'] == (-expected if market == 'SPREAD' else expected)
    assert all(r['captured_line'] == line for r in rows)
    assert rows[1]['venue_price'] == .85


def test_moneyline_ladder_accepts_only_explicit_team_metadata(monkeypatch):
    import sqlite3
    from datetime import datetime, timezone
    import daily_top50 as d
    from engine.placeable import cached_extra_rows
    c = sqlite3.connect(':memory:'); c.row_factory = sqlite3.Row
    c.execute('CREATE TABLE events(event_id,league,start_utc,home,away,home_abbr,away_abbr)')
    c.execute("INSERT INTO events VALUES('e','nba','2026-10-29T02:00:00+00:00','Boston Celtics','New York Knicks','BOS','NYK')")
    s = sqlite3.connect(':memory:')
    s.execute('CREATE TABLE kalshi_ladder_snapshot(id INTEGER PRIMARY KEY,event_id,league,market,player,line,yes_ask,no_ask,fetched_at,ticker,raw_json)')
    for i, raw in [(1,'{"yes_sub_title":"Boston Celtics"}'), (2,'{}')]:
        s.execute('INSERT INTO kalshi_ladder_snapshot VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                  (i,'e','nba','ML',None,None,.88,.15,'2026-10-28T18:00:00+00:00',str(i),raw))
    monkeypatch.setattr(d, 'candidates', lambda *a: [])
    rows = cached_extra_rows(c,s,'nba','2026-10-28',datetime(2026,10,28,19,tzinfo=timezone.utc))
    assert [(r['selection'],r['venue_price'],r['line']) for r in rows] == [('home',.88,None),('away',.15,None)]


def test_scheduled_kalshi_props_expand_pool_without_unpriced_rows(monkeypatch):
    import sqlite3
    from datetime import datetime, timezone
    import daily_top50 as d
    from engine.placeable import cached_extra_rows
    c = sqlite3.connect(':memory:'); c.row_factory = sqlite3.Row
    c.execute('CREATE TABLE events(event_id,league,start_utc)')
    base = dict(league='nfl', player='Receiver', market='PROP:player_receptions',
                venue='Kalshi', venue_price=.88, selection='under', line=5.5)
    monkeypatch.setattr(d, 'candidates', lambda *a: [base, dict(base, venue_price=None),
                                                   dict(base, venue='Dabble')])
    rows = cached_extra_rows(c, None, 'nfl', '2026-10-29', datetime(2026,10,28,tzinfo=timezone.utc))
    assert len(rows) == 1
    assert rows[0]['candidate_source'] == 'scheduled_pregame'
    assert rows[0]['selection'] == 'under' and rows[0]['venue_price'] == .88


def test_calibrated_display_probability_overrides_frozen_probability(monkeypatch):
    import top_lists as t
    import engine.placeable as p
    from engine import blowout
    row = dict(leg(), p_model=.99, shown_at='2026-10-28T12:00:00+00:00')
    monkeypatch.setattr(t, 'kalshi_prop_rows', lambda *a: [])
    monkeypatch.setattr(p, 'cached_extra_rows', lambda *a: [row])
    monkeypatch.setattr(t, 'model_prob', lambda *a: {'prob': .99})
    monkeypatch.setattr(t, 'price_leg', lambda r: None)
    monkeypatch.setattr(t, '_row', lambda *a: {'hit_prob': .87, 'model_prob': .87})
    monkeypatch.setattr(blowout, 'cached', lambda *a: {})
    monkeypatch.setattr(rules, 'core_status', lambda *a: {})
    result = build(None, None, '2026-10-28', sports=('nba',))
    assert result['counts']['model89'] == 0 and not result['rows']
    assert result['near_misses'][0]['p_model'] == .87


@pytest.mark.parametrize('sport', ['nba', 'nhl'])
def test_direct_prop_under_asks_are_scored_without_ladder(monkeypatch, sport):
    import sqlite3
    from datetime import datetime, timezone
    import daily_top50 as d
    import top_lists as t
    from engine import blowout
    c = sqlite3.connect(':memory:'); c.row_factory = sqlite3.Row
    c.execute('CREATE TABLE events(event_id,league,start_utc,home,away)')
    c.execute('INSERT INTO events VALUES(?,?,?,?,?)', ('e', sport, '2026-10-29T02:00:00+00:00', 'Home', 'Away'))
    c.execute('CREATE TABLE quotes(id,event_id,league,book,market,selection,line,ask,fetched_at,pregame,player)')
    for i, player, ask in [(1, 'Starter', .88), (2, 'Unpriced', None), (3, None, .88)]:
        c.execute('INSERT INTO quotes VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                  (i, 'e', sport, 'Kalshi', 'PROP:player_points', 'under', 20.5, ask, '2026-10-28T18:00:00+00:00', 1, player))
    monkeypatch.setattr(d, 'candidates', lambda *a: [])
    monkeypatch.setattr(t, 'model_prob', lambda r, date: {'prob': .89 if r['selection'] == 'under' else .11})
    monkeypatch.setattr(t, 'price_leg', lambda r: None)
    monkeypatch.setattr(t, '_row', lambda r, k, mp, price, date: dict(hit_prob=mp['prob']))
    monkeypatch.setattr(blowout, 'cached', lambda *a: {})
    monkeypatch.setattr(rules, 'core_status', lambda *a: dict(pregame_starter=True, in_lineup=True))
    result = build(c, None, '2026-10-28', datetime(2026,10,28,19,tzinfo=timezone.utc), sports=(sport,))
    assert result['counts']['considered'] == 1
    assert result['counts']['admitted'] == 1
    row = result['rows'][0]
    assert row['selection'] == 'under' and row['ask'] == .88
    assert row['candidate_source'] == 'master_quote'
    assert result['side_cohorts'][f'{sport}|PROP:player_points|under|unspecified']['model89_and_ask90'] == 1
