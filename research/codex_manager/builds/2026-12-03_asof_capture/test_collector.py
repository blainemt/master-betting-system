import datetime as dt
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

p = Path(__file__).with_name('collector.py')
spec = importlib.util.spec_from_file_location('asof_collector', p)
c = importlib.util.module_from_spec(spec); spec.loader.exec_module(c)
UTC = dt.timezone.utc

class GuardTests(unittest.TestCase):
    def test_writer_refuses_at_or_after_first_tip_and_requires_url(self):
        with tempfile.TemporaryDirectory() as d:
            tip = dt.datetime(2026,12,3,23,tzinfo=UTC)
            w = c.Writer(Path(d)/'x.jsonl', 'nba', '2026-12-03', 't45m', tip)
            with patch.object(c, 'now', return_value=tip-dt.timedelta(microseconds=1)):
                self.assertTrue(w.emit('a', 'test', 'https://example.com', {'known_at':'2099-01-01T00:00:00Z', 'first_tip':'2099-01-01T00:00:00Z'}))
                self.assertFalse(w.emit('a', 'test', 'https://example.com', {}))
                with self.assertRaises(ValueError): w.emit('b','test','',{})
            with patch.object(c, 'now', return_value=tip):
                with self.assertRaises(TimeoutError): w.emit('c','test','https://example.com',{})
            rows = [json.loads(x) for x in w.path.read_text().splitlines()]
            self.assertEqual(len(rows), 1)
            self.assertTrue(all(c.stamp(r['known_at']) < c.stamp(r['first_tip']) for r in rows))
            self.assertIn('a', c.Writer(w.path, 'nba', '2026-12-03', 't45m', tip).keys)

    def test_future_game_and_unfinished_game_never_enter_form(self):
        asof=dt.datetime(2026,12,3,12,tzinfo=UTC)
        log={'labels':['MIN','PTS','REB','AST','3PT'], 'events':{
             '1':{'gameDate':'2026-12-02T01:00:00Z','score':'1-1','gameResult':'W'},
             '2':{'gameDate':'2026-12-04T01:00:00Z','score':'2-2','gameResult':'W'},
             '3':{'gameDate':'2026-12-03T01:00:00Z'}},
             'seasonTypes':[{'displayName':'2026-27 Regular Season','categories':[{'events':[
                 {'eventId':'1','stats':['20','10','4','3','2-5']},
                 {'eventId':'2','stats':['30','100','8','8','7-9']},
                 {'eventId':'3','stats':['30','99','8','8','7-9']}]}]}]}
        rows=c.rolling(log,asof)
        self.assertEqual(rows[0]['games_available'],1)
        self.assertEqual(rows[0]['averages']['PTS'],10)
        self.assertFalse(rows[0]['complete_window'])

    def test_college_regular_season_is_nested_in_category(self):
        log={'labels':['MIN','PTS','REB','AST','3PT'], 'events':{'1':{'gameDate':'2026-12-02T01:00Z','score':'77-61','gameResult':'W'}},
             'seasonTypes':[{'displayName':'2026-27 Season','categories':[{'displayName':'Regular Season Stats','events':[{'eventId':'1','stats':['16','8','3','1','0-0']}]}]}]}
        row=c.rolling(log,dt.datetime(2026,12,3,12,tzinfo=UTC))[0]
        self.assertEqual(row['games_available'],1)
        self.assertEqual(row['averages']['PTS'],8)

    def test_form_can_use_prior_season_without_backdating(self):
        asof=dt.datetime(2026,12,3,12,tzinfo=UTC)
        def log(eid,date,points):
            return {'labels':['MIN','PTS','REB','AST','3PT'], 'events':{eid:{'gameDate':date,'score':'1-1','gameResult':'W'}},
                    'seasonTypes':[{'displayName':'Regular Season','categories':[{'events':[{'eventId':eid,'stats':['20',str(points),'4','3','2-5']}]}]}]}
        current=log('1','2026-12-02T00:00Z',10)
        older=log('2','2026-04-01T00:00Z',20)
        rows=c.rolling(current,asof,older)
        self.assertEqual(rows[2]['games_available'],2)
        self.assertEqual(rows[2]['averages']['PTS'],15)
        self.assertFalse(rows[2]['complete_window'])

    def test_historical_archive_rejects_observations_after_capture(self):
        import gzip
        asof=dt.datetime(2026,12,3,12,tzinfo=UTC)
        def record(eid,known,game):
            return {'known_at':known,'url':'https://example.com/summary', 'payload':{'header':{'id':eid,'season':{'year':2027},'competitions':[{'date':game,'status':{'type':{'completed':True}},'competitors':[{'id':'1','score':'100'},{'id':'2','score':'90'}]}]},'boxscore':{}}}
        with tempfile.TemporaryDirectory() as d:
            for name, rec in [('ok',record('1','2026-12-03T10:00Z','2026-12-02T01:00Z')),('future_observation',record('2','2026-12-03T13:00Z','2026-12-02T01:00Z')),('future_game',record('3','2026-12-03T10:00Z','2026-12-04T01:00Z'))]:
                with gzip.open(Path(d)/(name+'.json.gz'),'wt') as f: json.dump(rec,f)
            with patch.object(c,'ARCHIVE',Path(d)):
                games=c.historical_games(asof,2027)
                college=c.historical_games(asof,2027,[record('4','2026-12-03T10:00Z','2026-12-02T01:00Z')], include_archive=False)
        self.assertEqual([g['id'] for g in games],['1'])
        self.assertEqual([g['id'] for g in college],['4'])

    def test_box_windows_cross_seasons_but_ratings_do_not(self):
        def game(year, days_ago):
            return {'season_year':year, 'date':dt.datetime(2026,12,3,tzinfo=UTC)-dt.timedelta(days=days_ago),
                    'score':{'1':100,'2':98}, 'players':{'1':[{'id':'a','starter':True,'values':{'MIN':30}}], '2':[]},
                    'teamstats':{'1':{'fieldGoalsMade-fieldGoalsAttempted':'40-80','freeThrowsMade-freeThrowsAttempted':'15-20','offensiveRebounds':'10','turnovers':'12'},
                                 '2':{'fieldGoalsMade-fieldGoalsAttempted':'39-80','freeThrowsMade-freeThrowsAttempted':'15-20','offensiveRebounds':'10','turnovers':'12'}}, 'url':'https://example.com/game'}
        matching, close, rotation, allowed, ratings=c.historical_features([game(2027,2),game(2026,200)],'1',2027)
        self.assertEqual(len(close),2)
        self.assertEqual(rotation[0]['starts_observed'],2)
        self.assertEqual(len(ratings),1)

    def test_slates_and_slot_boundaries(self):
        tip=dt.datetime(2026,12,4,0,30,tzinfo=UTC)
        self.assertEqual(c.slot_for(tip-dt.timedelta(hours=4),tip,False),'bootstrap')
        self.assertIsNone(c.slot_for(tip-dt.timedelta(hours=4),tip,True))
        self.assertEqual(c.slot_for(tip-dt.timedelta(hours=3),tip,True),'t3h')
        self.assertEqual(c.slot_for(tip-dt.timedelta(minutes=45),tip,True),'t45m')
        self.assertIsNone(c.slot_for(tip,tip,True))

    def test_slate_first_tip_stays_earliest_after_started(self):
        day=dt.date(2026,12,3)
        def event(id, date, state):
            return {'id':id, 'date':date, 'competitions':[{'status':{'type':{'state':state,'name':'STATUS_IN_PROGRESS' if state=='in' else 'STATUS_SCHEDULED'}},'competitors':[{'team':{'id':'1','displayName':'A'}},{'team':{'id':'2','displayName':'B'}}]}]}
        with patch.object(c,'get',return_value={'events':[event('1','2026-12-03T23:00Z','in'),event('2','2026-12-04T01:00Z','pre')]}):
            _, events=c.scoreboard('nba',day)
        self.assertEqual(events[0]['id'],'1')
        self.assertIsNone(c.slot_for(c.stamp('2026-12-03T23:10Z'), c.stamp(events[0]['tip']), False))

if __name__ == '__main__': unittest.main()
