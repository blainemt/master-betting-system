import hashlib
import unittest
import numpy as np
import pandas as pd
import study

class StudyTests(unittest.TestCase):
    def test_component_validation(self):
        x=pd.DataFrame({'points':[10,10,10,10], 'rebounds':[4,-1,None,1.5]})
        self.assertEqual(study.components(x).field_made.tolist(),[14])

    def test_lag_current_and_previous_day_outcome_isolation(self):
        rows=[]
        for i,day in enumerate(pd.date_range('2004-01-01',periods=16,tz='UTC')):
            for team,opp in [('A','B'),('B','A')]:
                rows.append({'gid':str(i),'pid':team,'team':team,'opp':opp,'date':day,'season':2004,'dnp':0,'min':30,'field_made':10+i%5})
        data=pd.DataFrame(rows);first,_=study.assemble(data)
        data.loc[data.gid.isin(['14','15']),'field_made']=1000
        second,_=study.assemble(data);a=first[first.gid.eq('15')];b=second[second.gid.eq('15')]
        self.assertEqual(len(a),4)
        for col in ('p','b2b','form','matchup'): np.testing.assert_allclose(a[col],b[col])
        self.assertTrue((a.y!=b.y).any())

    def test_duplicate_mapping(self):
        d=pd.DataFrame([{'gid':'1','pid':'a','team':'A','opp':'B','date':'2004-01-01','season':2004,'dnp':0,'min':30,'field_made':3}, {'gid':'1','pid':'b','team':'B','opp':'A','date':'2004-01-01','season':2004,'dnp':0,'min':30,'field_made':4}])
        self.assertEqual(len(study.prepare(d)[0]),2)
        self.assertEqual(len(study.prepare(pd.concat([d,d.iloc[[0]]],ignore_index=True))[0]),0)

    def test_fold_complements_and_holm(self):
        rows=pd.to_datetime(['2004-01-30','2004-01-31','2004-02-01'],utc=True);first=pd.Timestamp('2004-02-01',tz='UTC')
        self.assertEqual((rows<first-pd.Timedelta(days=1)).tolist(),[True,False,False])
        p=np.array([.1,.35,.8]);y=np.array([0,1,1])
        np.testing.assert_allclose((p-y)**2,((1-p)-(1-y))**2)
        np.testing.assert_allclose(-y*np.log(p)-(1-y)*np.log1p(-p),-(1-y)*np.log1p(-p)-y*np.log(p))
        np.testing.assert_allclose(study.holm([.01,.04,.03,.2]),[.04,.09,.09,.2])

    def test_registration_and_caps(self):
        plan={'record_type':'planned_look','status':'PLANNED_EXPLORATORY','lane':'alt_line_coeffs','round':147,'sample_id':study.SAMPLE,'family_ids':list(study.FAMILIES),'prereg_sha256':hashlib.sha256((study.HERE/'PREREG.md').read_bytes()).hexdigest()}
        prior=[{'record_type':'scored_look','round':i,'sample_id':study.SAMPLE} for i in (145,146)]
        study.check_ledger([plan,*prior],[])
        with self.assertRaises(RuntimeError):study.check_ledger([plan,*prior,{'record_type':'sample_closure','sample_id':study.SAMPLE}],[])
        with self.assertRaises(RuntimeError):study.check_ledger([plan,*prior,{'record_type':'scored_look','family_ids':[study.FAMILIES[0]]}],[])
        with self.assertRaises(RuntimeError):study.check_ledger([plan,*prior],[{'sample_id':study.SAMPLE}])

if __name__=='__main__':unittest.main()
