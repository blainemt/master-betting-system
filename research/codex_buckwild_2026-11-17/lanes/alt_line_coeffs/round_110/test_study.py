import copy
import unittest
import numpy as np
import pandas as pd
import study

class TestStudy(unittest.TestCase):
    def games(self):
        games=[]
        for day in range(1,11):
            games.append({'gid':str(day),'tip':pd.Timestamp(f'2026-10-{day:02}T20:00Z'),
                          'teams':[{'team':'A','opp':'B','b2b':day%2,'players':[{'pid':'a','points':day+5}]},
                                   {'team':'B','opp':'A','b2b':0,'players':[{'pid':'b','points':day+9}]}]})
        return games

    def test_features_exclude_today_yesterday_and_future(self):
        games=self.games(); baseline=study.assemble(games)
        changed=copy.deepcopy(games)
        for game in changed:
            if game['gid'] in ('9','10'): game['teams'][1]['players'][0]['points']=1000
        variant=study.assemble(changed)
        before=baseline[(baseline.gid=='10') & (baseline.y==1)].iloc[0]
        after=variant[(variant.gid=='10') & (variant.y==1)].iloc[0]
        self.assertEqual(before.matchup,after.matchup)
        self.assertEqual(before.form,after.form)
        self.assertEqual(before.p,after.p)
        self.assertEqual(study.prior_values([(pd.Timestamp('2026-10-09').date(),5)],pd.Timestamp('2026-10-10T20:00Z')),[])

    def test_fit_and_holm(self):
        df=pd.DataFrame({'p':[.5]*8,'y':[1,0,1,0,1,0,1,0],'b2b':[1,0]*4})
        self.assertGreater(study.fit(df,'b2b'),0)
        np.testing.assert_allclose(study.holm([.01,.04,1,1]),[.04,.12,1,1])
        with self.assertRaises(ValueError): study.fit(df.assign(b2b=1),'b2b')

    def test_complement_and_game_bootstrap(self):
        y=np.array([0,1,1,0]);p=np.array([.2,.7,.4,.8]); a=study.losses(y,p); b=study.losses(1-y,1-p)
        np.testing.assert_allclose(a['log_loss'],b['log_loss']);np.testing.assert_allclose(a['brier'],b['brier'])
        df=pd.DataFrame({'y':y,'p':p,'gid':['a','a','b','b']})
        self.assertEqual(study.compare(df,np.array([.3,.8,.5,.7]),draws=20),study.compare(df,np.array([.3,.8,.5,.7]),draws=20))

if __name__=='__main__': unittest.main()
