import sqlite3
import unders_tracking as u


def db():
    c = sqlite3.connect(':memory:'); c.row_factory = sqlite3.Row
    c.execute('CREATE TABLE events(event_id TEXT, start_utc TEXT)')
    c.execute('CREATE TABLE pick_log(id INTEGER PRIMARY KEY, shown_at TEXT, league TEXT, event_id TEXT, player TEXT, market TEXT, selection TEXT, line REAL, venue TEXT, model_prob REAL, result TEXT, flags TEXT, start_utc TEXT)')
    c.execute("INSERT INTO events VALUES('e','2026-10-22T02:00:00+00:00')")
    rows = [('2026-10-21T20:00', 'A', 'under', .9, 'win', None), ('2026-10-21T21:00', 'A', 'under', .5, 'loss', None),  # dup contract: earliest kept
            ('2026-10-21T20:00', 'B', 'under', .7, 'loss', None), ('2026-10-22T03:00', 'C', 'under', .9, 'win', None),  # post-start dropped
            ('2026-10-21T20:00', 'D', 'over', .9, 'win', None), ('2026-10-21T20:00', 'E', 'under', .6, 'win', '["placed_in_game"]')]
    for t, pl, sel, p, res, fl in rows:
        c.execute("INSERT INTO pick_log(shown_at,league,event_id,player,market,selection,line,venue,model_prob,result,flags) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                  (t, 'nba', 'e', pl, 'PROP:player_threes', sel, 1.5, 'Dabble', p, res, fl))
    return c


def test_rows_pregame_unders_deduped():
    rs = u.rows(db())
    assert sorted((r['player'], r['p'], r['y']) for r in rs) == [('A', .9, 1), ('B', .7, 0)]


def test_report_and_qualify_threshold():
    r = u.report(db())
    assert r['overall']['n'] == 2 and r['overall']['hits'] == 1
    assert r['qualifies'] == {}  # far below QUALIFY_N
    assert u.wilson(0, 0) == (None, None)


def test_over_comparison_uses_same_pregame_contract_filters():
    rs = u.rows(db(), selection='over')
    assert [(r['player'], r['p'], r['y']) for r in rs] == [('D', .9, 1)]
