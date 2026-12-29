import hashlib
import unittest
import numpy as np
import pandas as pd
import study

class StudyTests(unittest.TestCase):
    def test_component_validation(self):
        x=pd.DataFrame({'points':[10,10,10,10], 'rebounds':[4,-1,None,4], 'assists':[5,5,5,1.5]})
        y=study.components(x)
        self.assertEqual(y.field_made.tolist(),[19])

    def test_lag_and_current_outcome_isolation(self):
        rows=[]
        for i,day in enumerate(pd.date_range('2005-01-01',periods=16,tz='UTC')):
            for team,opp in [('A','B'),('B','A')]:
                rows.append({'gid':str(i),'pid':team,'team':team,'opp':opp,'date':day,'season':2005,'dnp':0,'min':30,'field_made':10+i%5})
        data=pd.DataFrame(rows)
        first,_=study.assemble(data)
        data.loc[data.gid.isin(['14','15']),'field_made']=1000
        second,_=study.assemble(data)
        a=first[first.gid.eq('15')];b=second[second.gid.eq('15')]
        self.assertGreater(len(a),0)
        for col in ('p','b2b','form','matchup'):
            np.testing.assert_allclose(a[col],b[col])
        self.assertTrue((a.y!=b.y).any())

    def test_mapping_and_duplicates(self):
        data=pd.DataFrame([{'gid':'1','pid':'a','team':'A','opp':'B','date':'2005-01-01','season':2005,'dnp':0,'min':30,'field_made':3}, {'gid':'1','pid':'b','team':'B','opp':'A','date':'2005-01-01','season':2005,'dnp':0,'min':30,'field_made':4}])
        x,c=study.prepare(data);self.assertEqual(len(x),2)
        x,c=study.prepare(pd.concat([data,data.iloc[[0]]],ignore_index=True));self.assertEqual(len(x),0)

    def test_fold_boundary_and_complements(self):
        rows=pd.to_datetime(['2005-01-30','2005-01-31','2005-02-01'],utc=True)
        first=pd.Timestamp('2005-02-01',tz='UTC')
        self.assertEqual((rows<first-pd.Timedelta(days=1)).tolist(),[True,False,False])
        p=np.array([.1,.35,.8]);y=np.array([0,1,1])
        np.testing.assert_allclose((p-y)**2,((1-p)-(1-y))**2)
        np.testing.assert_allclose(-y*np.log(p)-(1-y)*np.log1p(-p),-(1-y)*np.log1p(-p)-y*np.log(p))

    def test_ledger_and_holm(self):
        initial={'record_type':'planned_look','lane':'alt_line_coeffs','round':144,'sample_id':'NBA-PRA-2004-05-R144','family_ids':list(study.FAMILIES)}
        abort={'record_type':'aborted_look','sample_id':'NBA-PRA-2004-05-R144'}
        plan={'record_type':'planned_look','status':'PLANNED_EXPLORATORY','lane':'alt_line_coeffs','round':144,'sample_id':study.SAMPLE,'family_ids':list(study.FAMILIES),'prereg_sha256':hashlib.sha256((study.HERE/'PREREG_CORRECTED.md').read_bytes()).hexdigest()}
        prior=[{'record_type':'scored_look','round':i,'sample_id':study.OVERLAP} for i in (142,143)]
        study.check_ledger([initial,abort,plan,*prior])
        with self.assertRaises(RuntimeError):study.check_ledger([initial,abort,plan,*prior,{'record_type':'sample_closure','sample_id':study.OVERLAP}])
        with self.assertRaises(RuntimeError):study.check_ledger([initial,abort,plan,*prior,{'record_type':'scored_look','family_ids':[study.FAMILIES[0]]}])
        np.testing.assert_allclose(study.holm([.01,.04,.03,.2]),[.04,.09,.09,.2])

if __name__=='__main__': unittest.main()
