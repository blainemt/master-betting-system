#!/usr/bin/env python3
"""Only synthetic inputs: no pilot data, source files, or network."""
import copy
import datetime as dt
import subprocess
import sys
import unittest
from unittest.mock import patch
from pathlib import Path
import guarded_pilot as guard

X = {'ticker':'FAKE', 'game_id':'123', 'start_utc':'2026-12-01T20:00:00Z',
     'book_end_utc':'2026-12-01T16:00:00Z','rules_primary':'over 100.5','rules_secondary':'OT included'}
MARKET = {'market': {'ticker':'FAKE','status':'finalized','result':'yes',
    'settlement_time':'2026-12-02T02:00:00Z','rules_primary':'over 100.5','rules_secondary':'OT included'}}
META = {'market_retrieved_utc':'2026-12-02T03:00:00Z',
        'game_retrieved_utc':'2026-12-02T03:00:00Z','expected_team_ids':['1','2']}
GAME = {'header':{'id':'123','competitions':[{'date':'2026-12-01T20:00:00Z',
    'status':{'type':{'name':'STATUS_FINAL','state':'post','completed':True}},
    'competitors':[{'team':{'id':'1'}},{'team':{'id':'2'}}]}]}}


class Safety(unittest.TestCase):
    def test_control(self):
        self.assertEqual(guard.validated_result(X,META,MARKET,GAME),'yes')

    def test_adversarial_finality_team_and_time(self):
        cases=[]
        game=copy.deepcopy(GAME); game['header']['competitions'][0]['status']['type']['name']='STATUS_CANCELED'; cases.append((META, MARKET, game))
        game=copy.deepcopy(GAME); game['header']['competitions'][0]['competitors'][1]['team']['id']='3'; cases.append((META, MARKET, game))
        market=copy.deepcopy(MARKET); market['market']['settlement_time']='2026-12-01T19:00:00Z'; cases.append((META, market, GAME))
        game=copy.deepcopy(GAME); game['header']['competitions'][0]['status']['type']['completed']=False; cases.append((META, MARKET, game))
        market=copy.deepcopy(MARKET); market['market']['rules_secondary']='OT excluded'; cases.append((META, market, GAME))
        for meta, market, game in cases:
            with self.subTest(market=market,game=game), self.assertRaises(ValueError):
                guard.validated_result(X, meta, market, game)

    def test_team_assertions(self):
        for ids in (None, [], ['1'], ['1','1'], ['1',None]):
            meta=dict(META,expected_team_ids=ids)
            with self.subTest(ids=ids), self.assertRaises(ValueError): guard.validated_result(X,meta,MARKET,GAME)

    def test_duplicate_and_missing_manifest(self):
        xs=[{'ticker':'A'},{'ticker':'B'}]
        for rows in ([{'ticker':'A'},{'ticker':'A'}], [{'ticker':'A'}], [{'ticker':'A'},{'ticker':'C'}]):
            with self.subTest(rows=rows), self.assertRaises(ValueError): guard.old.validate_manifest(xs,{'records':rows})

    def test_collect_runs_both_guards_before_returning(self):
        import json
        meta = dict(META, ticker='FAKE',
                    market_url='https://api.kalshi.com/trade-api/v2/markets/FAKE',
                    game_url='https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/summary?event=123',
                    market_file='market.json', game_file='game.json',
                    market_sha256='synthetic', game_sha256='synthetic')
        now=dt.datetime(2026,12,3,tzinfo=dt.timezone.utc)
        manifest=json.dumps({'records':[meta]}).encode()
        with patch.object(Path,'read_bytes',return_value=manifest), patch.object(guard.old,'checked_json',side_effect=[MARKET,GAME]):
            self.assertEqual(guard.collect([X],Path('/synthetic/manifest.json'),now),{'FAKE':'yes'})
        bad=copy.deepcopy(GAME)
        bad['header']['competitions'][0]['status']['type']['name']='STATUS_CANCELED'
        with patch.object(Path,'read_bytes',return_value=manifest), patch.object(guard.old,'checked_json',side_effect=[MARKET,bad]):
            with self.assertRaises(ValueError): guard.collect([X],Path('/synthetic/manifest.json'),now)

    def test_gate_boundary(self):
        before=dt.datetime(2026,12,2,19,59,59,tzinfo=dt.timezone.utc)
        at=dt.datetime(2026,12,2,20,0,0,tzinfo=dt.timezone.utc)
        with self.assertRaises(ValueError): guard.old.guard_time(before)
        guard.old.guard_time(at)
        with self.assertRaises(ValueError): guard.old.guard_time(dt.datetime(2026,12,2,20,0,0))

    def test_real_clock_blocks_before_missing_manifest_read(self):
        if dt.datetime.now(dt.timezone.utc) >= guard.old.GATE:
            self.skipTest('wall-clock gate already open; missing-file probe not applicable')
        p=subprocess.run([sys.executable,'-B',str(Path(guard.__file__)), '/nonexistent/synthetic-manifest.json'],
                         text=True,capture_output=True,check=False)
        self.assertNotEqual(p.returncode,0)
        self.assertIn('pilot settlement gate has not opened',p.stderr)
        self.assertNotIn('No such file',p.stderr)

if __name__=='__main__': unittest.main(verbosity=2)
