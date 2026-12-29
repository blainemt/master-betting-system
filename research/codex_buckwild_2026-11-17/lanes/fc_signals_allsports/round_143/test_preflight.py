#!/usr/bin/env python3
"""Synthetic adversarial tests only. Does not read cohort data or outcomes."""
import copy
import importlib.util
from pathlib import Path
import unittest
import preflight

P = Path(__file__).resolve().parent.parent / 'round_140' / 'grade_pilot.py'
spec = importlib.util.spec_from_file_location('old_pilot_grader', P)
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
X = {'ticker':'FAKE', 'game_id':'123', 'start_utc':'2026-12-01T20:00:00Z',
     'book_end_utc':'2026-12-01T16:00:00Z','rules_primary':'over 100.5','rules_secondary':'OT included'}
MARKET = {'market': {'ticker':'FAKE','status':'finalized','result':'yes',
    'settlement_time':'2026-12-02T02:00:00Z','rules_primary':'over 100.5','rules_secondary':'OT included'}}
META = {'market_retrieved_utc':'2026-12-02T03:00:00Z','game_retrieved_utc':'2026-12-02T03:00:00Z'}
GAME = {'header':{'id':'123','competitions':[{'date':'2026-12-01T20:00:00Z',
    'status':{'type':{'name':'STATUS_FINAL','state':'post','completed':True}},
    'competitors':[{'team':{'id':'1'}},{'team':{'id':'2'}}]}]}}
TEAMS = ['1','2']

class SyntheticTests(unittest.TestCase):
    def test_valid_control(self):
        self.assertEqual(old.validate_record(X, META, MARKET, GAME), 'yes')
        self.assertTrue(preflight.preflight(X, MARKET, GAME, TEAMS))

    def test_canceled_completed(self):
        game=copy.deepcopy(GAME)
        game['header']['competitions'][0]['status']['type'].update(name='STATUS_CANCELED', state='post', completed=True)
        self.assertEqual(old.validate_record(X, META, MARKET, game), 'yes')
        with self.assertRaisesRegex(ValueError,'normal final'): preflight.preflight(X,MARKET,game,TEAMS)

    def test_prestart_settlement(self):
        market=copy.deepcopy(MARKET)
        market['market']['settlement_time']='2026-12-01T19:00:00Z'
        self.assertEqual(old.validate_record(X, META, market, GAME), 'yes')
        with self.assertRaisesRegex(ValueError,'scheduled start'): preflight.preflight(X,market,GAME,TEAMS)

    def test_different_teams(self):
        game=copy.deepcopy(GAME)
        game['header']['competitions'][0]['competitors'][1]['team']['id']='3'
        self.assertEqual(old.validate_record(X, META, MARKET, game), 'yes')
        with self.assertRaisesRegex(ValueError,'team identities'): preflight.preflight(X,MARKET,game,TEAMS)

    def test_missing_malformed_or_duplicate_rejected(self):
        for teams in (None, [], ['1'], ['1','1'], ['1',None]):
            with self.subTest(teams=teams),self.assertRaises(ValueError): preflight.preflight(X,MARKET,GAME,teams)
        for value in (None, 'bogus', '2026-12-02T02:00:00'):
            market=copy.deepcopy(MARKET);market['market']['settlement_time']=value
            with self.subTest(value=value),self.assertRaises(ValueError): preflight.preflight(X,market,GAME,TEAMS)
        game=copy.deepcopy(GAME);del game['header']['competitions'][0]['competitors']
        with self.assertRaises(ValueError): preflight.preflight(X,MARKET,game,TEAMS)
        game=copy.deepcopy(GAME);del game['header']['competitions'][0]['status']['type']['name']
        with self.assertRaises(ValueError): preflight.preflight(X,MARKET,game,TEAMS)

if __name__=='__main__': unittest.main(verbosity=2)
