import unittest
import numpy as np
import pandas as pd
import study

class TestStudy(unittest.TestCase):
    def game(self,w,h='A',a='B',ha=10,na=60,nb=60):
        return {'id':str(w),'season':2024,'week':w,'date':f'2024-09-{w:02}','home':h,'away':a,'plays':{h:na,a:nb},'hurry':{h:ha,a:0}}
    def test_history_and_no_same_week_leak(self):
        games=[self.game(w) for w in range(1,5)]
        before=study.features(games)
        games[-1]['plays']['A']=100
        after=study.features(games)
        self.assertEqual(before[0]['x'],after[0]['x'])
        self.assertEqual(before[0]['hurry'],after[0]['hurry'])
        self.assertEqual(before[0]['y'],0)
        self.assertEqual(after[0]['y'],1)
        self.assertAlmostEqual(before[0]['hurry'],31/182)
    def test_season_resets(self):
        games=[self.game(w) for w in range(1,4)]
        g=self.game(4); g['season']=2025; games.append(g)
        self.assertEqual(study.features(games),[])
    def test_parsing_rejects_invalid_label(self):
        rows=[]
        for team,opp in [('A','B'),('B','A')]:
            for i in range(20): rows.append(dict(game_id='g',season=2024,season_type='REG',week=1,game_date='2024-09-01',home_team='A',away_team='B',posteam=team,defteam=opp,play_type='run',down=1,no_huddle=0))
        f=pd.DataFrame(rows); self.assertEqual(len(study.parse(f,2024,min_games=1)),1)
        f.loc[0,'no_huddle']=np.nan
        with self.assertRaises(ValueError): study.parse(f,2024,min_games=1)
    def test_holm(self):
        np.testing.assert_allclose(study.holm([.01,.04]),[.02,.04])
    def test_cluster_scoring_zero(self):
        rows=[dict(id=str(i//2),y=i%2,base=.5,candidate=.5) for i in range(300)]
        r,n=study.score(rows,draws=50)
        self.assertEqual(n,150); self.assertEqual(r['brier']['difference'],0); self.assertEqual(r['log_loss']['holm_p'],1)
if __name__=='__main__': unittest.main()
