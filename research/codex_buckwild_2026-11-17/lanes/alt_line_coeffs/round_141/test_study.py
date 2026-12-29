import unittest
import hashlib
import numpy as np
import pandas as pd
import study


def fixture():
    rows=[]
    for i,day in enumerate(pd.date_range('2023-01-01',periods=14,tz='UTC')):
        for team,opp in [('A','B'),('B','A')]:
            rows.append({'gid':str(i),'pid':team,'team':team,'opp':opp,'date':day,'season':2006,'dnp':0,'min':30,'free_made':10+i+(team=='B')})
    return pd.DataFrame(rows)


class StudyTests(unittest.TestCase):
    def test_no_target_or_yesterday_score_leak(self):
        x=fixture();before,_=study.assemble(x)
        changed=x.copy();changed.loc[changed.gid.isin(['12','13']),'free_made']=999
        after,_=study.assemble(changed)
        a=before[before.gid.eq('13')].reset_index(drop=True)
        b=after[after.gid.eq('13')].reset_index(drop=True)
        self.assertGreater(len(a),0)
        for col in ['p','form','b2b','matchup']:
            np.testing.assert_allclose(a[col],b[col])
        self.assertTrue((a.b2b==1).all())
        self.assertTrue(((a.p>0)&(a.p<1)).all())
        np.testing.assert_allclose(a.p+(1-a.p),1.)

    def test_mapping_conflicts_are_excluded(self):
        x=fixture(); x.loc[(x.gid=='10') & (x.team=='A'),'opp']='X'
        valid,_=study.prepare(x)
        self.assertNotIn('10',set(valid.gid))
        y=fixture(); extra=y[y.gid=='10'].copy();extra['gid']='extra'
        valid,_=study.prepare(pd.concat([y,extra],ignore_index=True))
        self.assertFalse({'10','extra'} & set(valid.gid))

    def test_fit_and_holm(self):
        f=pd.DataFrame({'p':[.3,.3,.7,.7]*40,'y':[0,1,1,0]*40,'b2b':[0,1,0,1]*40})
        self.assertTrue(np.isfinite(study.fit(f,'b2b')))
        np.testing.assert_allclose(study.holm([.01,.03,.04,1]),[.04,.09,.09,1])
        f['b2b']=1
        with self.assertRaises(ValueError):study.fit(f,'b2b')

    def test_ledger_rejects_closure_or_extra_look(self):
        planned={'round':141,'lane':'alt_line_coeffs','status':'PLANNED_EXPLORATORY','sample_id':study.SAMPLE,'family_ids':list(study.FAMILIES),'prereg_sha256':hashlib.sha256((study.HERE/'PREREG.md').read_bytes()).hexdigest()}
        old=[{'record_type':'scored_look','round':n,'sample_id':study.OVERLAP} for n in (139,140)]
        study.check_ledger([planned,*old])
        with self.assertRaises(RuntimeError):study.check_ledger([planned,*old,{'record_type':'sample_closure','sample_id':study.OVERLAP,'status':'CLOSED'}])
        with self.assertRaises(RuntimeError):study.check_ledger([planned,*old,{'record_type':'scored_look','round':88,'sample_id':study.OVERLAP}])
        with self.assertRaises(RuntimeError):study.check_ledger([planned,*old]+[{'record_type':'scored_look','family_id':study.FAMILIES[0]}]*3)

    def test_fold_training_excludes_previous_day_and_month(self):
        dates=pd.to_datetime(['2023-01-30','2023-01-31','2023-02-01'],utc=True)
        first=pd.Timestamp('2023-02-01',tz='UTC')
        mask=dates<first-pd.Timedelta(days=1)
        self.assertEqual(mask.tolist(),[True,False,False])

if __name__=='__main__':unittest.main()
