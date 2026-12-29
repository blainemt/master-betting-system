import unittest
import numpy as np
import pandas as pd
import study

class Tests(unittest.TestCase):
    def test_boundary(self):
        d=pd.DataFrame({'game_date':pd.to_datetime(['2022-01-30','2022-01-31','2022-02-01'])})
        self.assertEqual(study.training_mask(d,pd.Timestamp('2022-02-01')).tolist(),[True,False,False])

    def test_outcome_isolation_and_complements(self):
        data=[]
        for i,day in enumerate(pd.date_range('2021-11-01',periods=12)):
            for team,opp,score,allowed in [(1,2,60+i,70+i),(2,1,70+i,60+i)]:
                data.append(dict(game_id=i+1,season=2022,season_type=2,game_date=day,team_id=team,opponent_team_id=opp,team_score=score,opponent_team_score=allowed))
        raw=pd.DataFrame(data);a,_=study.r111.prepare(raw);a=study.r111.assemble(a)
        changed=raw.copy();mask=changed.game_id.isin([11,12]);changed.loc[mask,'team_score']+=50;changed.loc[mask,'opponent_team_score']+=50
        b,_=study.r111.prepare(changed);b=study.r111.assemble(b)
        a=a[a.game_id.eq(12)].sort_values(['team_id','threshold']);b=b[b.game_id.eq(12)].sort_values(['team_id','threshold'])
        self.assertGreater(len(a),0)
        for col in ['p','b2b','form','matchup']:np.testing.assert_allclose(a[col],b[col])
        p=a.p.to_numpy();y=a.y.to_numpy();np.testing.assert_allclose((p-y)**2,((1-p)-(1-y))**2)

    def test_fit_holm_and_clusters(self):
        rng=np.random.default_rng(9);n=600
        f=pd.DataFrame({'p':np.full(n,.5),'y':rng.integers(0,2,n),'form':rng.normal(size=n),'game_id':np.repeat(np.arange(150),4)})
        self.assertTrue(np.isfinite(study.r111.fit(f,'form')))
        np.testing.assert_allclose(study.r111.holm([.01,.04,1]),[.03,.08,1])
        f['candidate']=np.clip(.5+.03*f.form,.001,.999)
        results=study.bootstrap_comparisons(f,draws=100)
        self.assertEqual(len(results),2)
        self.assertTrue(all(len(x['ci95'])==2 for x in results))

if __name__=='__main__': unittest.main()
