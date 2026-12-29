import json
import sqlite3

import pytest

from research.cal89.nhl_unders import joint_price, load_rows, summarize, target


def test_target_and_numeric_boundaries():
    assert target(dict(league='nhl', market='PROP:player_points', selection='under'))
    assert not target(dict(league='nba', market='PROP:player_points', selection='under'))
    assert not target(dict(league='nhl', market='PROP:player_goals', selection='under'))
    assert joint_price(dict(p=.89, ask=.74))
    assert joint_price(dict(p=1, ask=.90))
    for row in [dict(p=.889, ask=.8), dict(p=.95, ask=None), dict(p=.96, ask=.8), dict(p=.95, ask=.91)]:
        assert not joint_price(row)


def test_paired_market_comparison_and_empty_ci():
    assert summarize([])['wilson95'] is None
    b = summarize([dict(p=.95, ask=.8, y=1, start_utc='2026-10-21', event_id='a'),
                   dict(p=.95, ask=None, y=0, start_utc='2026-10-21', event_id='a')])
    assert b['hit_rate'] == .5
    assert b['mean_ask'] == .8
    assert b['priced_hit_rate'] == 1
    assert b['hit_minus_ask'] == pytest.approx(.2)
    assert b['model_minus_hit'] == pytest.approx(.45)
    assert b['overconfidence_point_estimate']
    assert b['games'] == 1


def test_freeze_dedup_precedes_threshold_and_grade_filtering():
    c = sqlite3.connect(':memory:'); c.row_factory = sqlite3.Row
    c.executescript('''CREATE TABLE events(event_id TEXT,start_utc TEXT);
    CREATE TABLE pick_log(id INTEGER,shown_at TEXT,start_utc TEXT,flags TEXT,league TEXT,event_id TEXT,player TEXT,market TEXT,selection TEXT,line REAL,result TEXT,model_prob REAL,venue TEXT,venue_implied REAL);
    CREATE TABLE list_snapshots(id INTEGER,created_at TEXT,rows_json TEXT);
    CREATE TABLE list_grades(snapshot_id INTEGER,idx INTEGER,result TEXT);''')
    base = dict(league='nhl', event_id='a', player='Player', market='PROP:player_points', selection='under', line=1.5,
                start_utc='2026-10-21T23:00:00Z', venue='Kalshi')
    for i, p in [(1,.7),(2,.99)]:
        c.execute('INSERT INTO list_snapshots VALUES(?,?,?)', (i, f'2026-10-21T1{i}:00:00Z', json.dumps([dict(base,hit_prob=p,yes_ask=80)])))
    c.execute("INSERT INTO list_grades VALUES(2,0,'win')")
    rows, _, _ = load_rows(c)
    r, = rows['list_snapshots']
    assert r['p'] == .7 and r['y'] == 1 and r['ask'] == .8
    assert not joint_price(r)
    c.execute("INSERT INTO list_grades VALUES(1,0,'loss')")
    rows, coverage, _ = load_rows(c)
    assert rows['list_snapshots'] == []
    assert coverage['list_snapshots']['conflicting_contracts'] == 1
