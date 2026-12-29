"""Settlement evidence regressions; all fixtures offline."""
import json
import os
import tempfile
import unittest
from unittest.mock import patch
import app
from feeds.parsers import parse
from models.grade_evidence import explicit_dnp, statistic


def box(stats, labels=('PTS', 'REB', 'AST'), **extra):
    row=dict(athlete=dict(id='1', displayName='Player'), stats=stats, **extra)
    return dict(boxscore=dict(players=[dict(statistics=[dict(labels=list(labels),athletes=[row])])]))


class EvidenceTests(unittest.TestCase):
    def test_combo_requires_every_component(self):
        self.assertIsNone(statistic(box(['12','4'], ['PTS','REB']), 'nba', 'Player', [('PTS',),('REB',),('AST',)]))
        self.assertEqual(statistic(box(['12','4','0']), 'nba', 'Player', [('PTS',),('REB',),('AST',)]),16)

    def test_dnp_zero_and_missing_are_distinct(self):
        dnp=box([],didNotPlay=True)
        self.assertTrue(explicit_dnp(dnp,'nba','Player'))
        self.assertFalse(explicit_dnp(dnp,'nba','Absent'))
        self.assertIsNone(statistic(dnp,'nba','Player',[('PTS',)]))
        self.assertEqual(statistic(box(['0','0','0']),'nba','Player',[('PTS',)]),0)
        self.assertIsNone(statistic(box(['-','0','0']),'nba','Player',[('PTS',)]))

    def test_alias_requires_verified_athlete_id(self):
        b=box(['18','4','2']);a=b['boxscore']['players'][0]['statistics'][0]['athletes'][0]['athlete']
        a.update(id='5160992',displayName='Alex Sarr')
        self.assertEqual(statistic(b,'nba','Alexandre Sarr',[('PTS',)]),18)
        a['id']='other'
        self.assertIsNone(statistic(b,'nba','Alexandre Sarr',[('PTS',)]))

    def test_grade_sides_push_and_dabble_void(self):
        e=dict(event_id='x2test',league='nba',completed=1,home_score=100,away_score=90)
        r=dict(market='PROP:player_points',player='Player',line=12,selection='under',manual_result=None,venue='Dabble')
        with patch.dict(app._box,{'x2test':box(['12','4','2'])}):
            self.assertEqual(app.grade(r,e),'push')
            self.assertEqual(app.grade(dict(r,line=13),e),'win')
            self.assertEqual(app.grade(dict(r,line=13,selection='over'),e),'loss')
        with patch.dict(app._box,{'x2test':box([],didNotPlay=True)}):
            self.assertEqual(app.grade(r,e),'void')
            self.assertIsNone(app.grade(dict(r,venue='Kalshi'),e))
            self.assertIsNone(app.grade(r,dict(e,completed=0)))

    def test_final_disk_cache_and_nonfinal_memory_refresh(self):
        e=dict(event_id='x2cache',league='nba',completed=1)
        b=box(['12','4','2']);b['header']=dict(competitions=[dict(id='x2cache',status=dict(type=dict(completed=True)))])
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,MB_DATA_DIR=tmp), patch.dict(app._box,clear=True):
            with patch('app.fetch',return_value=(b,1,'')) as fetch:
                app._box['x2cache']=dict(b,header=dict(competitions=[dict(id='x2cache',status=dict(type=dict(completed=False)))]))
                self.assertEqual(app.box_stat(e,'Player','player_points'),12)
                fetch.assert_called_once()
            app._box.clear()
            with patch('app.fetch',side_effect=AssertionError('network')):
                self.assertEqual(app.box_stat(e,'Player','player_points'),12)

    def test_dabble_specials_and_wrong_sport_rejected(self):
        def fixture(name,kind='points'):
            return {'data':[dict(id='g',name='Home v Away',markets=[dict(id='m',resultingType=kind)],
                selections=[dict(id='s',name=name+' 12.5 over')],prices=[dict(selectionId='s',marketId='m',price=1.9)])]}
        for name in ('Home','Away','Both Teams Total','Alternate Total','Player & Other'):
            self.assertEqual(parse('Dabble',fixture(name),'nba'),[])
        self.assertEqual(len(parse('Dabble',fixture('Player'),'nba')),1)
        self.assertEqual(parse('Dabble',fixture('Player','assists'),'nfl'),[])

    def test_partial_combo_adapter_cannot_write_a_grade(self):
        import sqlite3
        from types import SimpleNamespace
        from models.iterate import grade_pick_rows
        c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
        c.executescript('CREATE TABLE events(event_id TEXT,status TEXT,completed INT,home_score INT,away_score INT); CREATE TABLE pick_log(id INTEGER PRIMARY KEY,result TEXT,actual REAL,graded_at TEXT);')
        c.execute("INSERT INTO events VALUES('e','final',1,100,90)")
        c.execute('INSERT INTO pick_log(id) VALUES(1)')
        row=dict(id=1,event_id='e',market='PROP:player_points_rebounds',player='Player',selection='over',line=10,flags='[]')
        a=SimpleNamespace(db=lambda:c,grade=lambda d,e:'win',box_stat=lambda e,p,s:12 if s=='player_points' else None)
        grade_pick_rows(a,[row])
        self.assertIsNone(c.execute('SELECT result FROM pick_log').fetchone()[0])
        a.box_stat=lambda e,p,s:12 if s=='player_points' else 4
        grade_pick_rows(a,[row]);grade_pick_rows(a,[row])
        self.assertEqual(tuple(c.execute('SELECT result,actual FROM pick_log').fetchone()),('win',16))
        c.close()

    def test_real_slip_alias_is_not_an_absence_void(self):
        from types import SimpleNamespace
        from models.real_voids import grade_real
        b=box(['18','4','2'])
        b['boxscore']['players'][0]['statistics'][0]['athletes'][0]['athlete'].update(id='5160992',displayName='Alex Sarr')
        a=SimpleNamespace(_box={'alias_event':b})
        row=dict(venue='Dabble',ticket_key='ticket',market='PROP:player_points',player='Alexandre Sarr')
        event=dict(event_id='alias_event',league='nba',completed=1,status='final')
        self.assertEqual(grade_real(a,row,event,''),(False,None,None))

    def test_signed_stats_and_conflicting_duplicates(self):
        b=box(['-3'],['YDS']);b['boxscore']['players'][0]['statistics'][0]['name']='rushing'
        self.assertEqual(statistic(b,'nfl','Player',[('rushing','YDS')]),-3)
        cat=b['boxscore']['players'][0]['statistics'][0]
        cat['athletes'].append(dict(athlete=dict(id='1',displayName='Player'),stats=['2']))
        self.assertIsNone(statistic(b,'nfl','Player',[('rushing','YDS')]))
