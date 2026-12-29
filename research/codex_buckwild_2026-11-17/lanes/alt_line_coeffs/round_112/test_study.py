import unittest
import numpy as np
import pandas as pd
import study

class StudyTests(unittest.TestCase):
    def row(self, day, rebounds, pid='a', b2b=False):
        return {'gid':f'g{day}-{pid}', 'tip':pd.Timestamp(f'2026-10-{day:02d}T01:00:00Z'),
                'pid':pid, 'rebounds':rebounds, 'b2b':b2b}

    def test_history_excludes_target_and_previous_date(self):
        rows=[self.row(i, i) for i in (1,3,5,6,7)]
        a=study.assemble(rows); target=a[a.gid=='g7-a']
        expected=study.hist_features([1,3,5])
        np.testing.assert_allclose(target.p.to_numpy(),expected[0])
        self.assertAlmostEqual(target.form.iloc[0],expected[1])
        changed=[dict(r,rebounds=90 if r['gid'] in ('g6-a','g7-a') else r['rebounds']) for r in rows]
        b=study.assemble(changed); t=b[b.gid=='g7-a']
        np.testing.assert_allclose(t.p.to_numpy(),target.p.to_numpy())
        np.testing.assert_allclose(t.form.to_numpy(),target.form.to_numpy())

    def test_fold_embargo(self):
        tips = pd.to_datetime(['2026-10-29T23:00:00Z','2026-10-30T00:00:00Z','2026-10-31T23:00:00Z','2026-11-01T00:00:00Z'])
        self.assertEqual(list(tips < study.TRAIN_END), [True, False, False, False])
        self.assertEqual(list(tips >= study.FOLD), [False, False, False, True])

    def test_complement_and_metric(self):
        y=np.array([0,1,1]);p=np.array([.2,.7,.8]);
        a=study.losses(y,p); b=study.losses(1-y,1-p)
        for k in a: np.testing.assert_allclose(a[k],b[k])
        self.assertAlmostEqual(a['brier'].mean(),(.04+.09+.04)/3)

    def test_holm_and_cluster_draws(self):
        np.testing.assert_allclose(study.holm([.01,.03,.04,.50]),[.04,.09,.09,.5])
        f=pd.DataFrame({'gid':['a','a','b','b'],'y':[0,1,0,1],'p':[.3,.7,.4,.6]})
        p=np.array([.2,.8,.3,.7]); q=f.p.to_numpy()
        result=study.bootstrap_deltas(f,p,q,draws=50,seed=7)
        self.assertEqual(len(result),4)
        self.assertTrue(all(0 <= r['holm_p'] <= 1 for r in result))
        self.assertEqual(result,study.bootstrap_deltas(f,p,q,draws=50,seed=7))

    def test_model_fit_sign_and_degenerate_rejection(self):
        rng=np.random.default_rng(9);n=300
        b=rng.integers(0,2,n);f=rng.normal(0,.3,n);y=rng.integers(0,2,n)
        d=pd.DataFrame({'b2b':b,'form':f,'y':y,'p':np.full(n,.5)})
        coef=study.fit(d);pred=study.predict(d,coef)
        self.assertEqual(len(coef),3)
        self.assertTrue(((pred>0)&(pred<1)).all())
        with self.assertRaises(ValueError): study.fit(d.assign(b2b=0))

if __name__=='__main__': unittest.main()
