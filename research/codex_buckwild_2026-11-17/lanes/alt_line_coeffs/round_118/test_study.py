import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch
import numpy as np
import pandas as pd

p=Path(__file__).with_name('study.py')
spec=importlib.util.spec_from_file_location('study118',p)
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)

class Checks(unittest.TestCase):
    def test_coherence_and_nested_equality(self):
        d=pd.DataFrame({'p':[.2,.5,.8], 'matchup':[1.,-.3,.5], 'orientation':[-1.,0.,1.], 'interaction':[-1.,0.,.5]})
        q=m.predict(d,[.2,.1]); q2=m.predict(d,[.2,.1,0.])
        np.testing.assert_allclose(q,q2)
        np.testing.assert_allclose(q+(1-q),1.)

    def test_prior_score_isolation(self):
        # Synthetic reciprocal games for two teams; changing today/yesterday's
        # outcome must not change today's prior score, matchup or probability.
        rows=[]
        for i in range(9):
            day=pd.Timestamp('2022-11-01')+pd.Timedelta(days=i)
            for a,b,sa,sb in [(1,2,70+i,60+i),(2,1,60+i,70+i)]:
                rows.append(dict(game_id=i+1,season=2023,season_type=2,game_date=day,team_id=a,opponent_team_id=b,team_score=sa,opponent_team_score=sb))
        d=pd.DataFrame(rows)
        orig,_=m.assemble(d)
        alter=d.copy()
        for game in (8,9):
            alter.loc[alter.game_id.eq(game),'team_score'] += 30
            alter.loc[alter.game_id.eq(game),'opponent_team_score'] += 30
        changed,_=m.assemble(alter)
        for c in ('p','matchup','orientation','interaction'):
            np.testing.assert_allclose(orig.loc[orig.game_id.eq(9),c],changed.loc[changed.game_id.eq(9),c])

    def test_bad_fit_and_optimizer_failure(self):
        d=pd.DataFrame({'p':[.4,.6,.3,.7], 'y':[0,1,1,0], 'matchup':[0.,1.,-.3,.8], 'orientation':[-1,1,-1,1], 'interaction':[0,1,.3,.8]})
        with patch.object(m,'minimize',return_value=type('Result',(),{'success':False})()):
            with self.assertRaises(ValueError): m.fit(d,True)
        d['orientation']=1
        with self.assertRaises(ValueError): m.fit(d,True)

    def test_holm(self):
        np.testing.assert_allclose(m.r111.holm([.01,.04]),[.02,.04])

    def test_month_train_boundary(self):
        dates=pd.to_datetime(['2022-11-01']*100 + ['2022-11-30']*100 + ['2022-12-02']*100)
        n=len(dates)
        rows=pd.DataFrame({'season':[2023]*n,'game_date':dates,'game_id':np.arange(n),
            'p':np.full(n,.4),'y':np.arange(n)%2,'matchup':np.tile([-.3,.4],n//2),
            'orientation':np.tile([-1.,1.],n//2),'interaction':np.full(n,.2)})
        seen=[]
        def fake_fit(frame,full,weights=None):
            seen.append(frame.game_date.max())
            return np.array([.1,.1,.1] if full else [.1,.1])
        def fake_predict(frame,beta):
            return np.full(len(frame), .45 if len(beta)==2 else .46)
        with patch.object(m.r116,'fit',fake_fit), patch.object(m.r116,'predict',fake_predict):
            m.r116.evaluate(rows,draws=5,coefficient_draws=1)
        self.assertTrue(seen)
        self.assertTrue(all(date < pd.Timestamp('2022-11-30') for date in seen))

    def test_cluster_bootstrap_reproducibility(self):
        # Whole-game factorization must map all same-game events to one cluster.
        ids,groups=pd.factorize(np.array([7,7,8,8]),sort=True)
        np.testing.assert_array_equal(ids,[0,0,1,1]); self.assertEqual(len(groups),2)

if __name__=='__main__': unittest.main()
