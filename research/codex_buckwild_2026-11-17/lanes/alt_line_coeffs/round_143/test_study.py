import hashlib
import unittest
import numpy as np
import pandas as pd
import study

class Tests(unittest.TestCase):
    def test_fold_boundary(self):
        d=pd.DataFrame({'date':pd.to_datetime(['2005-01-30','2005-01-31','2005-02-01'],utc=True)})
        self.assertEqual(study.training_mask(d,pd.Timestamp('2005-02-01',tz='UTC')).tolist(),[True,False,False])

    def test_future_outcomes_do_not_change_features(self):
        rows=[]
        for i,day in enumerate(pd.date_range('2005-01-01',periods=14,tz='UTC')):
            for team,opp in [('A','B'),('B','A')]:rows.append({'gid':str(i),'pid':team,'team':team,'opp':opp,'date':day,'season':2005,'dnp':0,'min':30,'field_made':(i+(team=='B'))%4})
        d=pd.DataFrame(rows);before,_=study.r142.assemble(d);d.loc[d.gid.isin(['12','13']),'field_made']=99;after,_=study.r142.assemble(d)
        for kind in ('fatigue_form','matchup_orientation'):
            a=study.features(before[before.gid.eq('13')],kind);b=study.features(after[after.gid.eq('13')],kind);self.assertGreater(len(a),0)
            for col in ['p','form','b2b','matchup','interaction']:np.testing.assert_allclose(a[col],b[col])

    def test_features_fit_and_complements(self):
        rng=np.random.default_rng(9);n=500
        data=pd.DataFrame({'p':rng.uniform(.1,.9,n),'b2b':rng.integers(0,2,n),'form':rng.normal(size=n),'matchup':rng.normal(size=n),'y':rng.integers(0,2,n)})
        for kind in ('fatigue_form','matchup_orientation'):
            d=study.features(data,kind); b0=study.fit(d,kind,False);b1=study.fit(d,kind,True); self.assertEqual((len(b0),len(b1)),(2,3))
            if kind=='matchup_orientation':np.testing.assert_allclose(d.interaction,d.matchup*np.sign(d.p-.5))
            else:np.testing.assert_allclose(d.interaction,d.b2b*d.form)
            q=study.predict(d,kind,b1);y=d.y.to_numpy();np.testing.assert_allclose(q+(1-q),1);np.testing.assert_allclose((q-y)**2,((1-q)-(1-y))**2)
            d['interaction']=0
            with self.assertRaises(ValueError):study.fit(d,kind,True)

    def test_holm_and_ledger(self):
        np.testing.assert_allclose(study.r142.holm([.01,.04,.03,.2]),[.04,.09,.09,.2])
        planned={'round':143,'lane':'alt_line_coeffs','record_type':'planned_look','status':'PLANNED_EXPLORATORY','sample_id':study.SAMPLE,'family_ids':list(study.FAMILIES),'prereg_sha256':hashlib.sha256((study.HERE/'PREREG.md').read_bytes()).hexdigest()}
        old={'record_type':'scored_look','round':142,'sample_id':study.SAMPLE};study.check_ledger([planned,old])
        with self.assertRaises(RuntimeError):study.check_ledger([planned,old,old])
        with self.assertRaises(RuntimeError):study.check_ledger([planned,old,{'record_type':'scored_look','family_id':study.FAMILIES[0]}])
        with self.assertRaises(RuntimeError):study.check_ledger([planned,old,{'status':'CLOSED','sample_id':study.SAMPLE}])

if __name__=='__main__':unittest.main()
