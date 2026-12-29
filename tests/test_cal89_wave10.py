import json
import sqlite3

from research.cal89.wave10_backtest import build, filters, load, market, numeric, supply


def leg(**kw):
    return dict(dict(p=.94, ask=.80, y=1, date='2026-10-21', source='test', timing='pregame',
                     league='nba', market='PROP:player_points', player='A', selection='over'), **kw)


def test_filter_boundaries_and_confirmed_participation():
    assert numeric(leg(p=.89,ask=.74))
    assert not numeric(leg(p=.89,ask=.739))
    assert not numeric(leg(p=True))
    assert not numeric(leg(ask=None))
    b=filters([leg(),leg(starter=True),leg(starter=True,in_lineup=True),
               leg(starter=True,in_lineup=True,b2b=True)])
    assert b['joint_89_90_gap15']['n']==4
    assert b['joint_with_role']['n']==2
    assert b['full_admit']['n']==1
    assert b['all']['mean_model']==.94


def test_market_and_sources_are_separate():
    assert market(leg())=='nba_props_yes'
    assert market(leg(selection='under',contract_side='no'))=='nba_other_props'
    assert market(leg(league='nhl',selection='under'))=='nhl_points_under'
    assert market(leg(player=None,market='TOTAL'))=='nba_total'
    b=build([leg(),leg(source='other',y=0),leg(y=None)])
    assert b['cohorts']['test/pregame/all']['all']['n']==1
    assert b['cohorts']['other/pregame/all']['all']['wins']==0
    assert b['coverage']['test/pregame/nonbinary_ungraded']==1


def test_supply_counterfactuals_do_not_mutate_rules():
    from engine import parlay_rules
    before=parlay_rules.MAX_MODEL_ASK_GAP
    b=supply([leg(p_model=.875,ask=.90),leg(p_model=.94,ask=.76,league='nhl',selection='under')])
    assert b['nba_props_yes']['scenarios']['current']['numeric']==0
    assert b['nba_props_yes']['scenarios']['floor87']['numeric']==1
    assert b['nhl_points_under']['scenarios']['gap20']['numeric']==1
    assert parlay_rules.MAX_MODEL_ASK_GAP==before


def test_list_earliest_capture_keeps_metadata_and_joins_later_grade():
    c=sqlite3.connect(':memory:'); c.row_factory=sqlite3.Row
    c.executescript('''CREATE TABLE events(event_id TEXT,start_utc TEXT);
    CREATE TABLE pick_log(id INTEGER,shown_at TEXT,start_utc TEXT,flags TEXT,league TEXT,event_id TEXT,player TEXT,market TEXT,selection TEXT,line REAL,result TEXT,model_prob REAL,venue TEXT,venue_implied REAL);
    CREATE TABLE list_snapshots(id INTEGER,created_at TEXT,rows_json TEXT);
    CREATE TABLE list_grades(snapshot_id INTEGER,idx INTEGER,result TEXT);''')
    for i,p in [(1,.7),(2,.99)]:
        row=leg(hit_prob=p,start_utc='2026-10-22T02:00:00Z',event_id='a',line=.5)
        c.execute('INSERT INTO list_snapshots VALUES(?,?,?)',(i,f'2026-10-21T1{i}:00:00Z',json.dumps([row])))
    c.execute("INSERT INTO list_grades VALUES(2,0,'win')")
    rows,conflicts=load(c)
    assert len(rows)==1 and rows[0]['p']==.7 and rows[0]['y']==1
    assert rows[0]['date']=='2026-10-21'
    c.execute("INSERT INTO list_grades VALUES(1,0,'loss')")
    rows,conflicts=load(c)
    assert rows==[] and conflicts['list_snapshots']==1
