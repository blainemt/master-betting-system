"""Explicit ESPN starter evidence must survive capture without guessing."""
import json
from datetime import datetime, timezone
import pytest
from recorder.sources import Sources
from recorder.storage import connect

@pytest.mark.parametrize('n,flag,state,team,late,confirmed', [
    (5,True,'pre','Home',False,True),
    (4,True,'pre','Home',False,False),
    (6,True,'pre','Home',False,False),
    (5,'true','pre','Home',False,False),
    (5,True,'in','Home',False,False),
    (5,True,'pre','Other',False,False),
    (5,True,'pre','Home',True,False),
])
def test_espn_explicit_five(n,flag,state,team,late,confirmed):
    athletes=[dict(athlete={'displayName':f'Player {i}'},starter=flag) for i in range(n)]
    athletes.append(dict(athlete={'displayName':'Bench'},starter=False))
    group={'athletes':athletes}
    payload=dict(header={'competitions':[{'status':{'type':{'state':state}}}]},
                 boxscore={'players':[{'team':{'displayName':team},'statistics':[group,group]}]})
    class Client:
        def get(self,url):return json.dumps(payload).encode()
    c=connect(':memory:')
    now=datetime(2026,10,28,21 if late else 18,tzinfo=timezone.utc)
    Sources(c,Client(),now,'test').summary(dict(league='nba',event_id='g',home='Home',away='Away',start_utc='2026-10-28T20:00:00+00:00'))
    rows=c.execute('SELECT * FROM lineup_snapshot').fetchall()
    assert sum(r['status']=='confirmed' and r['starter']==1 for r in rows)==(5 if confirmed else 0)
    if confirmed:
        from engine.blowout import freeze_lineup
        row=dict(league='nba',event_id='g',team='Home',player='Player 0',shown_at='2026-10-28T19:00:00+00:00',start_utc='2026-10-28T20:00:00+00:00')
        assert freeze_lineup(row,c)['in_lineup'] is True
    c.close()


def test_espn_conflicting_duplicate_fails_closed():
    payload={'boxscore':{'players':[{'team':{'displayName':'Home'},'statistics':[
        {'athletes':[{'athlete':{'displayName':f'P{i}'},'starter':True} for i in range(5)]},
        {'athletes':[{'athlete':{'displayName':'P0'},'starter':False}]}]}]}}
    class Client:
        def get(self,url):return json.dumps(payload).encode()
    c=connect(':memory:')
    Sources(c,Client(),datetime(2026,10,28,18,tzinfo=timezone.utc),'test').summary(
        dict(league='nba',event_id='g',home='Home',away='Away',start_utc='2026-10-28T20:00:00+00:00'))
    assert c.execute("SELECT count(*) FROM lineup_snapshot WHERE status='confirmed'").fetchone()[0]==0
    c.close()
