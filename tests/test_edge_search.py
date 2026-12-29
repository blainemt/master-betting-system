import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from odds_hist.pull import Client, StopBudget, database, parse
from odds_hist.edge_pull import manifest
from odds_hist.edge_search import snapshot_db, fit_residual, cluster_stat, clv, disagreement


class EdgeTests(unittest.TestCase):
    def test_frozen_sample_and_budget(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=database(tmp)
            for i in range(120):
                db.execute('INSERT INTO prop_lines VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',('basketball_nba',str(i),'2025-01-01T23:00:00Z','a','b','2025-01-01T22:55:00Z','a','player_points','P',10.5,-110,-110))
            plan=manifest(db)
            self.assertEqual(sum(j['cap'] for j in plan['jobs']),10000)
            self.assertEqual(len(plan['jobs'][2]['events']),100)
            self.assertEqual(plan['jobs'][2]['events'],manifest(db)['jobs'][2]['events'])

    def test_floor_before_first_http_and_persistent_cap(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=database(tmp)
            c=Client(tmp,db,10000,10000,opener=lambda *a,**k:self.fail('must not request'),run_set='edge',sport_cap=4000,set_cap=10000)
            c.remaining=10019
            with self.assertRaises(StopBudget):c.get('nfl','/e/odds',{},20)
            db.execute('INSERT INTO runs VALUES(?,?,?)',('old','nfl','edge'))
            db.execute('INSERT INTO ledger VALUES(NULL,?,?,?,?,?,?,?,?)',('old','t','endpoint',4000,16439,4000,0,200));db.commit()
            c.remaining=16439
            with self.assertRaises(StopBudget):c.get('nfl','/e/odds',{},20)

    def test_synchronized_horizons_and_inplay_exclusion(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=database(tmp)
            for snap,book in [('2025-01-01T00:00:00Z','a'),('2025-01-01T18:00:00Z','a'),('2025-01-01T23:55:00Z','a'),('2025-01-01T23:50:00Z','b'),('2025-01-02T00:00:00Z','a')]:
                db.execute('INSERT INTO prop_lines VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',('basketball_nba','e','2025-01-02T00:00:00Z','a','b',snap,book,'player_points','P',10.5,-110,-110))
            for timing,stamp in [('close','2025-01-01T23:55:00Z'),('t6','2025-01-01T18:00:00Z'),('t24_open','2025-01-01T00:00:00Z')]:
                target=snapshot_db(db,tmp,'basketball_nba',timing)
                self.assertEqual(target.execute('SELECT snapshot_ts FROM prop_lines').fetchall(),[(stamp,)])

    def test_regularized_offset_and_prior_walkforward(self):
        import numpy as np
        from odds_hist.edge_search import residual_forecast
        x=np.zeros((240,2));y=np.array([0,1]*120)
        out=fit_residual(x,y,np.full(240,.7),np.zeros((2,2)),[.4,.6])
        self.assertTrue(out[0]<.4 and out[1]<.6)
        self.assertAlmostEqual(float(np.log(out[1]/(1-out[1]))-np.log(out[0]/(1-out[0]))),float(np.log(.6/.4)-np.log(.4/.6)),places=5)
        train=[dict(event_id=str(i//5),market='m',feature_date='2024-12-01',date='2024-12-02',x=[0,0],y=i%2,market_p=.5) for i in range(240)]
        val=dict(event_id='new',market='m',feature_date='2025-01-01',date='2025-01-02',x=[0,0],y=1,market_p=.5)
        residual_forecast(train,[val])
        self.assertEqual(val['residual_cutoff'],'2024-12-02')
        original=val['residual_p'];val['y']=0;residual_forecast(train,[val])
        self.assertEqual(val['residual_p'],original)

    def test_game_bootstrap_not_independent_contracts(self):
        a=[dict(event_id=str(i),profit=1 if i<10 else -1) for i in range(20)]
        b=[r.copy() for r in a for _ in range(10)]
        x=cluster_stat(a,'profit');y=cluster_stat(b,'profit')
        self.assertEqual(x['games'],20)
        self.assertEqual(x['ci95'],y['ci95'])
        self.assertEqual(x['p_value'],y['p_value'])

    def test_all_win_clv_boundary_is_not_certain(self):
        result=cluster_stat([dict(event_id=str(i),clv_win=1.) for i in range(10)],'clv_win',.5)
        self.assertLess(result['ci95'][0],1.)
        self.assertGreaterEqual(result['p_value'],2.**-9)

    def test_clv_sign_same_strike_and_ties(self):
        r=dict(line=10.5,market_p=.5)
        self.assertEqual(clv(r,dict(line=11.5,market_p=.5),True)['clv_win'],1)
        self.assertEqual(clv(r,dict(line=11.5,market_p=.5),False)['clv_win'],0)
        self.assertEqual(clv(r,dict(line=10.5,market_p=.55),True)['prob_clv_win'],1)
        self.assertEqual(clv(r,r,True)['clv_tie'],1)

    def test_best_price_leave_one_book_out(self):
        quotes=[dict(book=b,over_price=p,under_price=-110) for b,p in [('a',150),('b',-110),('c',-110)]]
        r=dict(event_id='e',pid='p',market='m',y=1,line=10.5,market_p=.5,over_decimal=2.,under_decimal=1.9,quotes=quotes)
        out=disagreement([r],.1,{})
        self.assertEqual(out['roi']['n'],1)
        self.assertAlmostEqual(out['roi']['effect'],1.5)
        self.assertEqual(disagreement([dict(r,quotes=quotes[:2])],.1,{})['roi']['n'],0)

    def test_close_benchmark_settles_close_strike(self):
        from odds_hist.edge_search import close_benchmark
        early=dict(line=18.5)
        close=dict(line=20.5,actual=19.,y=0,market_p=.5,over_decimal=1.9,under_decimal=1.9)
        result=close_benchmark(early,close,True,2.)
        self.assertEqual(result['close_consensus_profit'],-1.)
        self.assertNotIn('close_price_ev',result)
        equal=close_benchmark(dict(line=20.5),close,True,2.2)
        self.assertAlmostEqual(equal['close_price_ev'],.1)
        self.assertEqual(close_benchmark(early,dict(close,actual=20.5,y=None),True,2.)['close_consensus_profit'],0.)

    def test_line_outlier_selection_keeps_pushes(self):
        from odds_hist.edge_search import line_disagreement
        ref=dict(event_id='e',pid='p',market='player_points',books=3,line=20.5,actual=18.5,y=0,market_p=.5,over_decimal=1.91,under_decimal=1.91)
        q=dict(book='outlier',over_price=-110,under_price=-110)
        first=dict(ref,books=1,line=18.5,y=None,quotes=[q])
        second=dict(ref,books=1,line=19.5,y=0,quotes=[dict(q,book='other')])
        out=line_disagreement([first,second],[ref],{})
        self.assertEqual(out['roi']['n'],1)
        self.assertEqual(out['roi']['effect'],0.)
        self.assertEqual(out['hit_rate']['n'],0)
        self.assertAlmostEqual(out['consensus_roi']['effect'],-1.)

    def test_numeric_nhl_feature_ids_are_normalized(self):
        import pandas as pd
        from odds_hist.edge_search import attach_features, FEATURES
        feature={c:1. for c in FEATURES['nhl']}
        feature.update(gid=2025020001,pid=8479996,date='2025-10-10',asof='2025-10-05')
        row=dict(gid='2025020001',pid='8479996',quotes=[dict(snapshot_ts='2025-10-09T20:00:00Z')])
        with patch('pandas.read_pickle',return_value=pd.DataFrame([feature])):attach_features('nhl',[row])
        self.assertEqual(len(row['x']),len(FEATURES['nhl']))

    def test_features_predate_snapshot_and_vacated_lag(self):
        import pandas as pd
        from odds_hist.edge_search import attach_features, FEATURES
        records=[]
        for i,day in enumerate(['2025-01-01','2025-01-03','2025-01-05']):
            r={c:1. for c in FEATURES['nba'] if not c.startswith('prior_vacated')}
            r.update(date=day,asof='2024-12-31' if i==0 else ['2025-01-01','2025-01-03'][i-1],gid=str(i),pid='p',team='T',missing_minutes=[10,20,999][i],missing_usage=[.1,.2,.9][i])
            records.append(r)
        d=pd.DataFrame(records)
        row=dict(gid='2',pid='p',quotes=[dict(snapshot_ts='2025-01-04T00:00:00Z')])
        with patch('pandas.read_pickle',return_value=d):attach_features('nba',[row])
        self.assertEqual(row['x'][-2:],[20.,.2])
        early=dict(gid='2',pid='p',quotes=[dict(snapshot_ts='2025-01-03T23:00:00Z')])
        with patch('pandas.read_pickle',return_value=d):attach_features('nba',[early])
        self.assertNotIn('x',early)

    def test_http_mock_cache_and_no_listing(self):
        class Response(io.BytesIO):
            headers={'x-requests-last':'20','x-requests-remaining':'20419','x-requests-used':'20'}
            def getcode(self):return 200
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,ODDS_API_KEY='test-only'):
            db=database(tmp);calls=[]
            def get(url,**kw):
                calls.append(url);return Response(b'{"data": {}}')
            c=Client(tmp,db,10000,10000,get,run_set='test',sport_cap=4000,set_cap=10000);c.remaining=20439
            c.get('nfl','/known/odds',{'date':'t','markets':'a,b'},20)
            c.get('nfl','/known/odds',{'date':'t','markets':'a,b'},20)
            self.assertEqual(len(calls),1)
            self.assertTrue('/known/odds?' in calls[0])
            self.assertNotIn('test-only',db.execute('SELECT endpoint FROM ledger').fetchone()[0])

if __name__=='__main__':unittest.main()
