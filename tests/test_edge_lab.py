import unittest
from unittest.mock import patch
import numpy as np
from edge_lab.stats import bh, clustered, earlier, profit
from edge_lab.__main__ import bet
from edge_lab.context import season


class LabStatsTests(unittest.TestCase):
    def test_actual_price_and_push(self):
        self.assertAlmostEqual(profit(8,7.5,'over',2.2),1.2)
        self.assertEqual(profit(8,7.5,'under',1.8),-1)
        self.assertEqual(profit(8,8,'under',1.8),0)
        self.assertAlmostEqual(profit(7,7.5,'under',1.8),.8)

    def test_bh_includes_empty_tests(self):
        np.testing.assert_allclose(bh([.01,.04,.03,1]),[.04,.053333333,.053333333,1])
        self.assertEqual(bh([]),[])

    def test_walk_forward(self):
        self.assertTrue(earlier(2024,2025))
        self.assertFalse(earlier(2025,2025))
        self.assertFalse(earlier(2026,2025))
        self.assertEqual(season('2026-04-01','nba'),2025)
        self.assertEqual(season('2026-01-01','nfl'),2025)

    def test_game_clusters_do_not_become_independent_bets(self):
        a=clustered([1,-1],['g1','g2'],reps=1999)
        b=clustered([1]*20+[-1]*20,['g1']*20+['g2']*20,reps=1999)
        self.assertEqual(a,b)
        self.assertEqual(a['ci'],[-1,1])
        self.assertEqual(clustered([],[])['p'],1)
        self.assertEqual(clustered([1,1],['one','one'])['p'],1)

    def test_best_and_median_same_strike_and_book_price(self):
        r=dict(event_id='g',season=2025,actual=9,line=8.5,y=1,quotes=[
            dict(book='a',over_price=120,under_price=-140),
            dict(book='b',over_price=-110,under_price=-110),
            dict(book='c',over_price=100,under_price=-120)])
        b=bet(r,'over')
        self.assertAlmostEqual(b['best'],1.2)
        self.assertAlmostEqual(b['median'],1.)
        self.assertAlmostEqual(bet(r,'over','b')['best'],100/110)
        self.assertIsNone(bet(r,'over','missing'))
        r['actual']=r['line']
        self.assertEqual(bet(r,'under')['best'],0)
        self.assertIsNone(bet(r,'under')['effect'])

    def test_positive_return_null_is_one_sided(self):
        a=clustered([1,.8,.9,.5],['a','b','c','d'],reps=999)
        self.assertLess(a['p'],.01)
        self.assertGreater(a['ci'][0],0)
        b=clustered([-1,-.8,-.9,-.5],['a','b','c','d'],reps=999)
        self.assertGreater(b['p'],.99)
        self.assertLess(b['p_two'],.01)

class ContractAdapterTests(unittest.TestCase):
    def test_optional_quote_retention_and_push_refund(self):
        import sqlite3
        from pathlib import Path
        from odds_hist.eval import contracts
        db=sqlite3.connect(':memory:')
        db.execute('CREATE TABLE prop_lines(sport,event_id,commence_time,home,away,snapshot_ts,book,market,player,line,over_price,under_price)')
        for book,price in [('a',120),('b',-110)]:
            db.execute('INSERT INTO prop_lines VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(
                'basketball_nba','event','2025-10-23T23:30:00Z','home','away',
                '2025-10-23T23:20:00Z',book,'player_points','Player',20,price,-110))
        outcome=dict(gid='game',pid='p',name='Player',start='2025-10-23T23:30:00Z',date='2025-10-23',points=20)
        with patch('odds_hist.eval.outcomes',return_value=[outcome]):
            old,_,_=contracts(db,Path('/unused'),'basketball_nba',['player_points'])
            self.assertEqual(old,[])
            rows,modal,cov=contracts(db,Path('/unused'),'basketball_nba',['player_points'],include_pushes=True,include_quotes=True)
        self.assertEqual(len(modal),1)
        self.assertEqual(len(modal[0]['quotes']),2)
        self.assertEqual(cov['pushes'],1)
        modal[0]['season']=2025
        self.assertEqual(bet(modal[0],'over')['best'],0)
        db.close()

class WalkForwardRuleTests(unittest.TestCase):
    def test_book_selection_never_trains_on_test_or_future_seasons(self):
        from edge_lab.__main__ import tests as lab_tests
        rows=[]
        for year,actual in [(2023,1),(2024,0),(2025,0)]:
            for i in range(100):
                rows.append(dict(lg='nfl',market='player_receptions',pid='p',
                    event_id=f'{year}-{i}',season=year,date=f'{year}-09-15',
                    actual=actual,line=.5,y=actual,line_change=None,
                    quotes=[dict(book='test',over_price=-110,under_price=-110)]))
        def selected():
            return next(t for t in lab_tests(rows) if t['id']=='G1' and t['side']=='over')
        self.assertEqual({b['season'] for b in selected()['bets']},{2024})
        for row in rows:
            if row['season']==2025:row['actual']=row['y']=1
        self.assertEqual({b['season'] for b in selected()['bets']},{2024})
