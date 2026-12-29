import unittest
import numpy as np
import pandas as pd
import study

class Tests(unittest.TestCase):
    def test_boundaries(self):
        rows=pd.DataFrame({'date':pd.to_datetime(['2023-01-30','2023-01-31','2023-02-01'],utc=True)})
        self.assertEqual(study.training_mask(rows,pd.Timestamp('2023-02-01',tz='UTC')).tolist(),[True,False,False])

    def test_no_lookahead(self):
        rows=[]
        for i,day in enumerate(pd.date_range('2023-01-01',periods=14,tz='UTC')):
            for team,opp in [('A','B'),('B','A')]:
                rows.append({'gid':str(i),'pid':team,'team':team,'opp':opp,'date':day,'season':2023,'dnp':0,'min':30,'pts':10+i+(team=='B')})
        data=pd.DataFrame(rows); before,_=study.r119.assemble(data); data.loc[data.gid.isin(['12','13']),'pts']=999;after,_=study.r119.assemble(data)
        a=study.features(before[before.gid.eq('13')]);b=study.features(after[after.gid.eq('13')])
        self.assertGreater(len(a),0)
        for col in ['p','matchup','orientation','interaction']:np.testing.assert_allclose(a[col],b[col])
        np.testing.assert_allclose(a.p + (1-a.p),1)

    def test_fit_and_complement(self):
        rng=np.random.default_rng(12);n=500
        f=pd.DataFrame({'p':rng.uniform(.2,.8,n),'matchup':rng.normal(size=n),'y':rng.integers(0,2,n)})
        f=study.features(f);a=study.fit(f,False);b=study.fit(f,True)
        self.assertEqual(len(a),2);self.assertEqual(len(b),3)
        q=study.predict(f,b);np.testing.assert_allclose(q+(1-q),1)
        np.testing.assert_array_equal(f.orientation,np.sign(f.p-.5))
        np.testing.assert_allclose(f.interaction,f.matchup*f.orientation)
        y=f.y.to_numpy();np.testing.assert_allclose((q-y)**2,((1-q)-(1-y))**2)
        f['interaction']=0
        with self.assertRaises(ValueError):study.fit(f,True)
        np.testing.assert_allclose(study.r119.holm([.01,.04]),[.02,.04])

if __name__=='__main__':unittest.main()
