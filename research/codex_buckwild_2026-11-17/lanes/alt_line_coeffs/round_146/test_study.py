import hashlib
import unittest
import numpy as np
import pandas as pd
import study

class StudyTests(unittest.TestCase):
    def test_history_lags_future_and_current_outcomes(self):
        rows = []
        for i,day in enumerate(pd.date_range('2004-01-01',periods=14,tz='UTC')):
            for team,opp in [('A','B'),('B','A')]:
                rows.append(dict(game_id=str(i),athlete_id=team,team_id=team,opponent_team_id=opp,game_date=day,season=2004,season_type=2,did_not_play=0,minutes=30,blocks=(i+(team=='B'))%4))
        data = pd.DataFrame(rows)
        before,_ = study.assemble(data)
        data.loc[data.game_id.isin(['12','13']),'blocks'] = 99
        after,_ = study.assemble(data)
        for kind in ('fatigue_form','matchup_orientation'):
            a = study.interactions.features(before[before.gid.eq('13')],kind)
            b = study.interactions.features(after[after.gid.eq('13')],kind)
            self.assertGreater(len(a),0)
            for col in ['p','form','b2b','matchup','interaction']:
                np.testing.assert_allclose(a[col],b[col])
        data.loc[0,'season']=2005
        with self.assertRaises(ValueError): study.assemble(data)

    def test_fold_and_nested_complement(self):
        dates = pd.DataFrame({'date':pd.to_datetime(['2004-01-30','2004-01-31','2004-02-01'],utc=True)})
        self.assertEqual(study.interactions.training_mask(dates,pd.Timestamp('2004-02-01',tz='UTC')).tolist(),[True,False,False])
        rng=np.random.default_rng(9); n=500
        rows=pd.DataFrame({'p':rng.uniform(.1,.9,n),'b2b':rng.integers(0,2,n),'form':rng.normal(size=n),'matchup':rng.normal(size=n),'y':rng.integers(0,2,n)})
        for kind in ('fatigue_form','matchup_orientation'):
            x=study.interactions.features(rows,kind)
            b0=study.interactions.fit(x,kind,False); b1=study.interactions.fit(x,kind,True)
            self.assertEqual((len(b0),len(b1)),(2,3))
            q=study.interactions.predict(x,kind,b1); y=x.y.to_numpy()
            np.testing.assert_allclose((q-y)**2,((1-q)-(1-y))**2)
            np.testing.assert_allclose(-y*np.log(q)-(1-y)*np.log1p(-q),-(1-y)*np.log1p(-q)-y*np.log(q))
            x['interaction']=0
            with self.assertRaises(ValueError): study.interactions.fit(x,kind,True)
        np.testing.assert_allclose(study.blocks.holm([.01,.04,.03,.2]),[.04,.09,.09,.2])

    def test_guard_rejects_repeated_or_closed_look(self):
        planned={'round':146,'lane':'alt_line_coeffs','record_type':'planned_look','status':'PLANNED_EXPLORATORY','sample_id':study.SAMPLE,'family_ids':list(study.FAMILIES),'prereg_sha256':hashlib.sha256((study.HERE/'PREREG.md').read_bytes()).hexdigest()}
        old={'record_type':'scored_look','round':145,'sample_id':study.SAMPLE}
        study.check_ledger([planned,old],[])
        for bad in [old,{'record_type':'scored_look','family_id':study.FAMILIES[0]}, {'record_type':'sample_closure','sample_id':study.SAMPLE}]:
            with self.assertRaises(RuntimeError): study.check_ledger([planned,old,bad],[])

if __name__ == '__main__': unittest.main()
