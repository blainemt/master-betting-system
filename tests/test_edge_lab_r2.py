"""Mocked R2 protocol regression tests; no shared data required."""
import unittest
from unittest.mock import patch
import numpy as np
from edge_lab import r2
from edge_lab.r2_data import position,prior
from edge_lab.r2_features import distribution
from odds_hist.edge_search import fit_residual


class R2Tests(unittest.TestCase):
    def row(self,**kw):
        r=dict(lg='nba',event_id='g',pid='p',season=2025,actual=2,line=1.5,y=1,market_p=.5,quotes=[dict(book='b',over_price=-100,under_price=-100),dict(book='a',over_price=-200,under_price=-200)],features={'R-DVP':[1.]})
        r.update(kw);return r

    def test_registry_exact(self):
        rows=r2.registry();self.assertEqual(len(rows),158);self.assertEqual(len({r['id'] for r in rows}),158)
        self.assertEqual(sum(r['family']=='R-JOINT' for r in rows),12)
        self.assertFalse(any(r['family']=='R-JOINT' and r['sport']=='nfl' for r in rows))

    def test_lower_actual_median_and_push(self):
        r=self.row();self.assertEqual(r2.price(r,'over'),1.5)
        self.assertEqual(r2.price(r,'over',True),2.)
        self.assertEqual(r2.settle(r,'over')['median'],.5)
        b=r2.settle(self.row(actual=1.5),'under');self.assertEqual(b['median'],0);self.assertIsNone(b['effect'])

    def test_valid_quotes(self):
        q=dict(commence_time='2025-01-01T20:00:00Z',snapshot_ts='2025-01-01T19:55:00Z',over_price=-110,under_price=100)
        self.assertTrue(r2.valid(q));q['snapshot_ts']='2025-01-01T19:56:00Z';self.assertFalse(r2.valid(q))
        q['over_price']=float('nan');self.assertFalse(r2.valid(q))

    def test_cluster_guard(self):
        with patch.object(r2,'clustered',return_value=dict(roi=.5,ci=[.5,.5],p=.0001)):
            b=r2.settle(self.row(),'over');z=r2.summary([dict(b,event_id=str(i)) for i in range(50)])
            self.assertEqual(z['p'],1);self.assertTrue(z['inference_safeguard'])

    def test_whole_day_and_unknown_position(self):
        self.assertEqual(prior([dict(date='2025-01-01'),dict(date='2025-01-02')],'2025-01-02'),[dict(date='2025-01-01')])
        self.assertIsNone(position('','nba'));self.assertIsNone(position('X','nhl'));self.assertEqual(position('F-C','nba'),'C')

    def test_distribution_push_and_yardage_atoms(self):
        d=distribution([-2,0,1,2,2,3,4,5,6,7],[-2,0,1,2,3],2,True)
        self.assertGreater(d['push'],0);self.assertLess(d['support'][0],0)
        self.assertAlmostEqual(d['mass'].sum(),1)
        n=distribution(list(range(10)),list(range(20)),2.5);self.assertEqual(n['push'],0);self.assertTrue(0<n['p']<1)
        self.assertIsNone(distribution([1]*9,[1,2],1.5))

    def test_forecast_prior_seasons_and_no_push_labels(self):
        train=[self.row(season=2023,event_id=str(i//10),actual=2) for i in range(500)]
        train += [self.row(season=2023,actual=1.5) for _ in range(100)]
        val=[self.row(season=2024)];future=[self.row(season=2025) for _ in range(3)]
        calls=[]
        def fit(x,y,p,v,q,penalty):
            calls.append((len(x),len(v),penalty));return np.repeat(.6,len(v))
        with patch.object(r2,'fit_residual',side_effect=fit):pp,folds=r2.forecast(train+val+future,'R-DVP')
        self.assertEqual(calls,[(500,1,20.),(501,3,20.)]);self.assertEqual(len(pp),4)

    def test_residual_fixed_offset(self):
        p=fit_residual([[1.]]*500,[0,1]*250,[.5]*500,[[1.],[1.]],[.3,.7])
        np.testing.assert_allclose(p,[.3,.7],atol=1e-6)

    def test_positive_ev_and_under_gate(self):
        t=next(t for t in r2.registry() if t['family']=='R-VOL')
        r=self.row(cv=.3)
        with patch.object(r2,'summary',return_value=dict(n=0)),patch.object(r2,'scores',return_value={}):
            with patch.object(r2,'settle',wraps=r2.settle) as settle:
                r2.evaluate(t,[(r,.46)],[],1);settle.assert_not_called() # .54*1.5 < 1
                r2.evaluate(t,[(r,.20)],[],1);self.assertEqual(settle.call_args.args[1],'under')

    def test_feature_state_excludes_quote_day_and_future_seasons(self):
        from edge_lab.r2_features import features
        history=[]
        for i in range(25):
            history.append(dict(pid='p',gid=str(i),name='P',date=f'2024-12-{i+1:02}',season=2024,team='A',pos='G',exposure=30.,points=float(i%5),usage=10.,team_usage=100.,starter=1.))
        row=self.row(gid='target',date='2025-10-04',season=2025,market='player_points',quotes=[dict(snapshot_ts='2025-10-03T18:00:00Z')])
        games={'target':dict(teams=['A','B'],home='A')}
        tg={'A':[],'B':[]}
        baseline=features([dict(row)],'nba',history,{'p':history},tg,games)[0]['features']
        future=dict(history[-1],date='2025-10-03',season=2025,points=99999.,exposure=99999.)
        changed=features([dict(row)],'nba',history+[future],{'p':history+[future]},tg,games)[0]['features']
        self.assertEqual(baseline,changed)
        self.assertIn('R-DIST',baseline)

    def test_nfl_distribution_does_not_require_snap_coverage(self):
        from edge_lab.r2_features import features
        history=[dict(pid='p',gid=str(i),name='P',date=f'2024-12-{i+1:02}',season=2024,team='A',pos='WR',exposure=None,receptions=i%5,carries=0,team_carries=10,target=.1) for i in range(10)]
        row=self.row(gid='target',date='2025-10-04',season=2025,market='player_receptions',quotes=[dict(snapshot_ts='2025-10-03T18:00:00Z')])
        z=features([row],'nfl',history,{'p':history},{'A':[],'B':[]},{'target':dict(teams=['A','B'],home='A')})[0]
        self.assertIn('R-DIST',z['features']);self.assertNotIn('R-NFL',z['features'])

    def test_dvp_missing_recent_box_cannot_use_older_replacement(self):
        from edge_lab.r2_features import features
        history=[dict(pid='p',gid=str(i),name='P',date=f'2024-12-{i+1:02}',season=2024,team='A',pos='G',exposure=30.,points=3.,usage=10.,team_usage=100.,starter=1.) for i in range(10)]
        tg={team:[dict(gid=team+str(i),date=f'2024-12-{i+1:02}',season=2024,complete=True,pace=100.,margin=0.,allowed={('G','points'):20.}) for i in range(20)] for team in ['A','B']}
        row=self.row(gid='target',date='2025-10-04',season=2025,market='player_points',quotes=[dict(snapshot_ts='2025-10-03T18:00:00Z')])
        games={'target':dict(teams=['A','B'],home='A')}
        baseline=features([dict(row)],'nba',history,{'p':history},tg,games)[0]
        self.assertIn('R-DVP',baseline['features'])
        tg['B'].append(dict(gid='missing',date='2025-10-02',season=2025,complete=False,pace=None,margin=0.))
        missing=features([dict(row)],'nba',history,{'p':history},tg,games)[0]
        self.assertNotIn('R-DVP',missing['features'])

    def test_zero_recent_exposure_only_abstains_role_rate(self):
        from edge_lab.r2_features import features
        history=[dict(pid='p',gid=str(i),name='P',date=f'2024-12-{i+1:02}',season=2024,team='A',pos='WR',exposure=.5 if i<7 else 0.,receptions=i%5,carries=0,team_carries=10,target=.1) for i in range(10)]
        row=self.row(gid='target',date='2025-10-04',season=2025,market='player_receptions',quotes=[dict(snapshot_ts='2025-10-03T18:00:00Z')])
        z=features([row],'nfl',history,{'p':history},{'A':[],'B':[]},{'target':dict(teams=['A','B'],home='A')})[0]
        self.assertNotIn('R-ROLE',z['features']);self.assertIn('R-VOL',z['features']);self.assertIn('R-NFL',z['features'])

    def test_ladder_uses_synchronized_nonmodal_strikes(self):
        class DB:
            def execute(self,*args):return self.rows
        db=DB();db.rows=[]
        for line,over,under in [(.5,-400,400),(1.5,-900,900),(2.5,400,-400)]:
            db.rows.append(dict(event_id='g',player='P',market='player_points',snapshot_ts='2025-01-01T18:00:00Z',commence_time='2025-01-01T20:00:00Z',line=line,over_price=over,under_price=under,book=str(line)))
        row=self.row(market='player_points',quotes=[dict(player='P',snapshot_ts='2025-01-01T19:00:00Z')])
        r2.ladder(db,'basketball_nba',[row]);self.assertAlmostEqual(row['features']['R-LADDER'][0],0,places=10)
        for q in db.rows:q['snapshot_ts']='2025-01-01T19:30:00Z'
        row['features']={};r2.ladder(db,'basketball_nba',[row]);self.assertNotIn('R-LADDER',row['features'])

    def test_unknown_identity_blocks_joint_repairing(self):
        row=self.row(market='player_points',gid='known',quotes=[dict(player='P')])
        q=dict(event_id='g',market='player_points',player='Unknown',line=1.5,book='a',over_price=-110,under_price=-110,snapshot_ts='2025-01-01T18:00:00Z',commence_time='2025-01-01T20:00:00Z')
        cov={};r2.restore_ungraded([row],{1:q},([],{},None,None),'nba',cov)
        self.assertTrue(row['joint_blocked']);self.assertEqual(cov['joint_unresolved_event_markets'],1)

    def test_joint_probability_is_frechet_bounded(self):
        def pair(season,event):
            a=self.row(season=season,market_p=.4,actual=2)
            b=self.row(season=season,market_p=.6,actual=2)
            return self.row(season=season,event_id=event,features={'R-JOINT':[1.,0.,.2]},legs=[a,b],market_p=.24,actual=1,line=.5)
        rows=[pair(2023,str(i//6)) for i in range(300)]+[pair(2024,'v')]
        with patch.object(r2,'fit_residual',return_value=np.array([.99])):pred,folds=r2.joint_forecast(rows)
        self.assertEqual(len(pred),1);self.assertEqual(pred[0][1],.4)

    def test_joint_push_refund(self):
        a=self.row(actual=1.5);b=self.row(pid='q');pair=dict(self.row(),legs=[a,b])
        z=r2.joint_settle(pair);self.assertEqual(z['median'],.5);self.assertTrue(z['push'])
        pair['legs'][1]=self.row(actual=0);self.assertEqual(r2.joint_settle(pair)['median'],-1)

if __name__=='__main__':unittest.main()
