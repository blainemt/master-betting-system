#!/usr/bin/env python3
"""Synthetic-only tests: never read target outcomes or create data files."""
import copy
import datetime as dt
import unittest
import grade_pilot as g

X={'ticker':'SYNTHETIC','game_id':'123','start_utc':'2026-12-01T20:00:00+00:00',
   'book_end_utc':'2026-12-01T16:00:00+00:00','rules_primary':'over 100.5',
   'rules_secondary':'includes overtime','yes_ask':.40,'no_ask':.61,
   'scenario_plus':.55,'scenario_minus':.45,'yes_screen':True,'no_screen':True}
M={'ticker':'SYNTHETIC','status':'finalized','result':'yes','settlement_time':'2026-12-02T02:00:00Z',
   'rules_primary':'over 100.5','rules_secondary':'includes overtime'}
G={'header':{'id':'123','competitions':[{'date':'2026-12-01T20:00:00Z','status':{'type':{'completed':True}}}]}}
META={'market_retrieved_utc':'2026-12-02T03:00:00Z','game_retrieved_utc':'2026-12-02T03:00:00Z'}

class Tests(unittest.TestCase):
    def test_gate(self):
        with self.assertRaises(ValueError):g.guard_time(dt.datetime(2026,12,2,19,59,tzinfo=dt.timezone.utc))
        g.guard_time(dt.datetime(2026,12,2,20,0,tzinfo=dt.timezone.utc))
        with self.assertRaises(ValueError):g.guard_time(dt.datetime(2026,12,3))
    def test_final_yes_and_void(self):
        self.assertEqual(g.validate_record(X,META,{'market':M},G),'yes')
        m=dict(M,result='void')
        self.assertEqual(g.validate_record(X,META,{'market':m},G),'void')
    def test_missing_nonfinal_rule_and_scalar_block(self):
        for m in [dict(M,status='closed'),dict(M,result='scalar'),dict(M,ticker='OTHER'),
                  dict(M,rules_secondary='different'),dict(M,settlement_time=None),dict(M,settlement_time=X['book_end_utc'])]:
            with self.subTest(m=m),self.assertRaises(ValueError):g.validate_record(X,META,{'market':m},G)
        bad=copy.deepcopy(G);bad['header']['competitions'][0]['status']['type']['completed']=False
        with self.assertRaises(ValueError):g.validate_record(X,META,{'market':M},bad)
        bad=copy.deepcopy(G);bad['header']['competitions'][0]['date']='2026-12-01T21:00:00Z'
        with self.assertRaises(ValueError):g.validate_record(X,META,{'market':M},bad)
    def test_yes_no_fee_and_one_cent(self):
        rows=[dict(X,y=1)]
        yes=g.economics(rows,'yes');no=g.economics(rows,'no');stress=g.economics(rows,'yes',.01)
        self.assertAlmostEqual(yes['profit'],1-.4-.07*.4*.6)
        self.assertAlmostEqual(yes['roi'],(1-.4-.07*.4*.6)/(.4+.07*.4*.6))
        self.assertAlmostEqual(no['profit'],-.61-.07*.61*.39)
        self.assertAlmostEqual(stress['profit'],1-.41-.07*.41*.59)
    def test_void_and_scores(self):
        y=dict(X,ticker='Y');v=dict(X,ticker='V')
        result=g.score([y,v],{'Y':'yes','V':'void'})
        self.assertEqual(result['n_binary'],1);self.assertEqual(result['n_void'],1)
        self.assertAlmostEqual(result['scores']['yes_ask']['brier'],.36)
        self.assertAlmostEqual(result['scores']['scenario_plus']['calibration_hit_minus_forecast'],.45)
        self.assertEqual(result['inferential_tests_run'],0)
    def test_price_one_invalid(self):
        row=dict(X,y=1,yes_ask=.99)
        result=g.economics([row],'yes',.01)
        self.assertEqual(result['n'],0);self.assertEqual(result['stress_invalid_n'],1)
    def test_manifest_empty_and_duplicate_block_before_files(self):
        xs=[dict(X,ticker='A'),dict(X,ticker='B')]
        for manifest in ({'records':[]}, {'records':[{'ticker':'A'},{'ticker':'A'}]},
                         {'records':[{'ticker':'A'},{'ticker':'C'}]}):
            with self.assertRaises(ValueError):g.validate_manifest(xs,manifest)
        self.assertEqual(set(g.validate_manifest(xs,{'records':[{'ticker':'A'},{'ticker':'B'}]})),{'A','B'})
    def test_url_identity(self):
        g.validate_url('https://api.elections.kalshi.com/trade-api/v2/markets/SYNTHETIC','market','SYNTHETIC')
        g.validate_url('https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/summary?event=123','game','123')
        with self.assertRaises(ValueError):g.validate_url('https://example.org/markets/SYNTHETIC','market','SYNTHETIC')
        with self.assertRaises(ValueError):g.validate_url('https://api.elections.kalshi.com/trade-api/v2/markets/OTHER','market','SYNTHETIC')

if __name__=='__main__':unittest.main(verbosity=2)
