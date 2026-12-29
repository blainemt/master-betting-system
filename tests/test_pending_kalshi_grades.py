import json
import sqlite3
from types import SimpleNamespace

from scripts import daily_kalshi_pending_20261103 as pending


def test_exact_captured_binary_grade_abstains_on_ambiguous_scalar_and_other_venue(tmp_path,monkeypatch):
    data=tmp_path/'data';data.mkdir();out=data/'iteration';out.mkdir()
    monkeypatch.setattr(pending,'ROOT',tmp_path);monkeypatch.setattr(pending,'OUT',out)
    def no_network(*args,**kwargs):raise AssertionError('Cached evidence must suffice')
    monkeypatch.setattr(pending,'Client',lambda **kw:SimpleNamespace(json=no_network,errors={}))
    rows=[dict(event_id='e',player=p,market='PROP:player_rebounds',line=line,selection=side,venue=venue)
          for p,line,side,venue in [('A',1.5,'over','Kalshi'),('A',1.5,'over','Dabble'),
                                   ('B',1.5,'over','Kalshi'),('C',2.5,'over','Kalshi'),
                                   ('A',3.5,'over','Kalshi'),('A',1.5,'under','Kalshi')]]
    with sqlite3.connect(data/'master.db') as c:
        c.executescript('''CREATE TABLE events(event_id,completed,start_utc);
            INSERT INTO events VALUES('e',1,'2026-11-03T01:00:00+00:00');
            CREATE TABLE pick_log(id INTEGER PRIMARY KEY,event_id,player,market,line,selection,venue,result,graded_at);
            CREATE TABLE list_snapshots(id,version,list_date,rows_json);
            CREATE TABLE list_grades(snapshot_id,idx,result,graded_at,PRIMARY KEY(snapshot_id,idx));
            CREATE TABLE list_row_voids(snapshot_id,row_key);''')
        for r in rows:c.execute('INSERT INTO pick_log(event_id,player,market,line,selection,venue) VALUES(?,?,?,?,?,?)',tuple(r.values()))
        c.execute('INSERT INTO list_snapshots VALUES(1,1,?,?)',('2026-11-02',json.dumps([rows[5],rows[1]])))
    with sqlite3.connect(data/'snapshots.db') as c:
        c.executescript('''CREATE TABLE kalshi_ladder_snapshot(event_id,player,market,line,ticker,fetched_at,start_utc);
            CREATE TABLE kalshi_alt_cache(key PRIMARY KEY,body,fetched_at);''')
        for player,line,ticker in [('A',1.5,'a'),('B',1.5,'b1'),('B',1.5,'b2'),('C',2.5,'c')]:
            c.execute('INSERT INTO kalshi_ladder_snapshot VALUES(?,?,?,?,?,?,?)',('e',player,'PROP:player_rebounds',line,ticker,'2026-11-02T23:00:00+00:00','2026-11-03T01:00:00+00:00'))
        for ticker,result in [('a','yes'),('c','scalar')]:
            c.execute('INSERT INTO kalshi_alt_cache VALUES(?,?,?)',('settlement:'+ticker,json.dumps(dict(ticker=ticker,status='finalized',result=result)),'now'))
    pending.main()
    with sqlite3.connect(data/'master.db') as c:
        assert [r[0] for r in c.execute('SELECT result FROM pick_log ORDER BY id')]==['win',None,None,None,None,'loss']
        assert c.execute('SELECT idx,result FROM list_grades').fetchall()==[(0,'loss')]
        assert json.loads(c.execute('SELECT rows_json FROM list_snapshots').fetchone()[0])==[rows[5],rows[1]]
    evidence=json.loads((out/'pending_kalshi_2026-11-03.json').read_text())
    assert len(evidence['changes'])==3
