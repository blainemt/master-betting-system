import sqlite3
from research.cal89 import backfill, refresh


def box(minutes=0):
    return {'boxscore':{'players':[{'statistics':[{'labels':['MIN','PTS'], 'athletes':[{'athlete':{'displayName':'Test Player'},'stats':[str(minutes),'0']}]}]}]}}


def test_dnp_void_even_when_under_would_win(monkeypatch):
    monkeypatch.setitem(backfill.app._box,'test',box())
    monkeypatch.setattr(backfill.app,'grade',lambda *a: (_ for _ in ()).throw(AssertionError('must not grade DNP as zero')))
    row=dict(player='Test Player',market='PROP:player_points',venue='Dabble',selection='under',line=10)
    assert backfill.resolve(row,dict(event_id='test',league='nba',completed=1))==('void',None)


def test_unknown_not_void_from_injury_flag(monkeypatch):
    monkeypatch.setitem(backfill.app._box,'test',{})
    row=dict(player='Test Player',market='PROP:player_points',venue='Dabble',flags='injury: Out')
    assert backfill.resolve(row,dict(event_id='test',league='nba',completed=1))==(None,None)


def test_nfl_absence_is_not_full_roster_evidence(monkeypatch):
    b={'boxscore':{'players':[{'statistics':[{'labels':['REC'],'athletes':[{'athlete':{'displayName':'Other'},'stats':['1']}]}]}]*2}}
    monkeypatch.setitem(backfill.app._box,'test',b)
    row=dict(player='Test Player',market='PROP:player_receptions',venue='Dabble')
    assert backfill.resolve(row,dict(event_id='test',league='nfl',completed=1))==(None,None)


def test_earliest_probability_precedes_grade_and_threshold_filter():
    c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
    c.executescript('CREATE TABLE events(event_id TEXT,start_utc TEXT); CREATE TABLE pick_log(id INT,shown_at TEXT,start_utc TEXT,event_id TEXT,league TEXT,player TEXT,market TEXT,selection TEXT,line REAL,result TEXT,venue TEXT,model_prob REAL,venue_implied REAL,flags TEXT);')
    c.execute("INSERT INTO events VALUES('e','2026-10-22T01:00:00+00:00')")
    for ident,p,result in [(1,.8,None),(2,.95,'win')]:
        c.execute("INSERT INTO pick_log VALUES(?, ?, NULL,'e','nba','P','PROP:player_points','over',1,?,'Dabble',?,NULL,'')",(ident,f'2026-10-22T00:0{ident}:00+00:00',result,p))
    rows,conflicts=refresh.contracts(c)
    assert conflicts==0 and len(rows)==1
    assert rows[0]['model_p']==.8 and rows[0]['y']==1
    assert refresh.summary(rows,'model_p')['n']==0


def test_timezone_offsets_and_equal_start():
    assert refresh.timing('2026-10-21T18:00:00-07:00','2026-10-22T01:00:00+00:00')=='post_start'
    assert refresh.timing(None,'2026-10-22T01:00:00Z')=='unknown'
