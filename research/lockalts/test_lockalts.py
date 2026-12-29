"""Meaningful regression checks for probability, evidence, timing, and tickets."""
from pathlib import Path
import math
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import wilson,devig
from tail import corrected,fit,certify
from scan import build_tickets
from audit import normalize,grade,ticker_info


class LockAltsTests(unittest.TestCase):
    def test_wilson_does_not_certify_small_perfect_sample(self):
        self.assertLess(wilson(100,100)[0],.97)
        self.assertGreater(wilson(125,125)[0],.97)
        self.assertLess(wilson(300,300)[0],.99)

    def test_fat_tail_correction_never_inflates_or_claims_certainty(self):
        params=dict(scale=1.5,df=4,risk=.03)
        vals=[corrected(p,params) for p in (.8,.95,.97,.99,1.)]
        self.assertEqual(vals,sorted(vals))
        self.assertTrue(all(q<=p for q,p in zip(vals,(.8,.95,.97,.99,1.))))
        self.assertLess(vals[-1],.97)
        self.assertLess(corrected(.99,params,True),corrected(.99,params))

    def test_no_vig_requires_opposite_real_prices(self):
        self.assertAlmostEqual(devig(-110,-110),.5)
        self.assertIsNone(devig(-900,None))
        self.assertIsNone(devig(.89,-110))

    def row(self,i,date,y=1):
        return dict(sport='nba',market='player_points',side='over',model_version='v',mode='pregame',
            timing='proven_pregame',independent_model=True,p=.99,y=y,date=date,
            game_key=f'g{i}',issued_at=date+'T00:00:00+00:00',contract_key=f'c{i}',
            distance_bin='2sd+',exact_ask=.89,context_certified=False,event_mapping_certified=True)

    def test_test_outcomes_cannot_change_fitted_parameters(self):
        rows=[self.row(i,'2026-10-'+str(21+i%7),int(i%8!=0)) for i in range(50)]
        rows += [self.row(80+i,'2026-11-02',1) for i in range(30)]
        first,_,_=fit([dict(r) for r in rows])
        for r in rows:
            if r['date']=='2026-11-02':r['y']=0
        second,_,_=fit([dict(r) for r in rows])
        self.assertEqual(first,second)

    def test_duplicate_lines_do_not_create_independent_games(self):
        rows=[self.row(i,'2026-11-02') for i in range(500)]
        for r in rows:r.update(game_key='same-game',corrected_p=.98,split='test')
        from tail import family
        fits={family(rows[0]):dict(fitted=True,params={})}
        cert=certify(rows,fits)
        self.assertEqual(cert['certified_count'],0)
        self.assertEqual(next(iter(cert['cells'].values()))['game_stats']['n'],1)

    def test_empty_pool_makes_blocked_executor_schema(self):
        tickets,exposure=build_tickets([])
        self.assertEqual(len(tickets),4)
        self.assertTrue(all(t['status']=='blocked' and not t['legs'] and t['prod_ask']==1 for t in tickets))
        self.assertEqual(exposure,{})

    def test_portfolio_caps_exposure_and_same_game(self):
        legs=[dict(ticker=f'T{i}',game_key=f'G{i//2}',p=.98,price=.85) for i in range(240)]
        tickets,exposure=build_tickets(legs,count=4,maxlegs=40,minlegs=20)
        self.assertTrue(all(t['status']=='paper_ready' for t in tickets))
        self.assertLessEqual(max(exposure.values()),3)
        for packet in tickets:
            self.assertEqual(len({r['game_key'] for r in packet['legs']}),len(packet['legs']))
            self.assertAlmostEqual(packet['prod_ask'],math.prod(r['price'] for r in packet['legs']))
            self.assertAlmostEqual(packet['illustrative_maker_multiplier'],.8/packet['prod_ask'])

    def test_large_multiplier_floor_cannot_be_padded_with_weak_legs(self):
        legs=[dict(ticker=f'T{i}',game_key=f'G{i}',p=.98,price=.93) for i in range(30)]
        tickets,_=build_tickets(legs,count=2,maxlegs=20,minlegs=20,minmult=250)
        self.assertTrue(all(t['status']=='blocked' for t in tickets))
        weak=[dict(ticker=f'T{i}',game_key=f'G{i}',p=.6,price=.85) for i in range(150)]
        tickets,_=build_tickets(weak)
        self.assertTrue(all(t['status']=='blocked' for t in tickets))

    def test_untimed_research_capture_is_not_issuance(self):
        raw=dict(sport='nba',market='TOTAL',selection='over',p=.99,line=200.5,
            captured_at='2026-11-04T00:00:00Z',start_utc='2026-11-05T00:00:00Z')
        row=normalize(raw,'research_candidate',{})
        self.assertEqual(row['timing'],'unproven')

    def test_exact_exchange_settlement_overrides_stale_saved_grade(self):
        row=normalize(dict(sport='nba',market='TOTAL',selection='yes',p=.99,ticker='KXNBATOTAL-26NOV04ATLWAS-200',line=199.5,y=1),'x',{})
        grade(row,{}, {},{row['ticker']:dict(status='finalized',result='no',settlement_value_dollars='0.0000')})
        self.assertEqual(row['y'],0)

    def test_source_db_access_is_read_only(self):
        from common import ro
        import sqlite3
        c=ro('data/master.db')
        with self.assertRaises(sqlite3.OperationalError):c.execute("create table lockalts_should_never_exist(x)")
        c.close()


if __name__=='__main__':unittest.main()
