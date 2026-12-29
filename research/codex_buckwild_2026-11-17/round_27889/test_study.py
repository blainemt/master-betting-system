import unittest
import numpy as np
import pandas as pd
import study

class TestStudy(unittest.TestCase):
    def frame(self):
        out=[]
        for week in range(1,8):
            for team,opp in [('A','B'),('B','A')]:
                for pos,stat in [('RB',14+week%2),('QB',29+week%2)]:
                    out.append(dict(player_id=team+pos,position=pos,season=2024,week=week,season_type='REG',
                        game_id=str(week),team=team,opponent_team=opp,carries=stat if pos=='RB' else 0,
                        attempts=stat if pos=='QB' else 0))
        return pd.DataFrame(out)
    def test_no_target_week_leakage(self):
        x=self.frame(); a=study.prepare(x); x.loc[x.week.eq(7),'carries']=99; x.loc[x.week.eq(7),'attempts']=99
        b=study.prepare(x)
        for c in ['p','q','baseline','candidate']:
            np.testing.assert_allclose(a.loc[a.week_rb.eq(7),c],b.loc[b.week_rb.eq(7),c])
    def test_direction_and_bounds(self):
        x=study.prepare(self.frame())
        self.assertEqual(len(x),4)
        self.assertTrue((x.candidate<=x.baseline).all())
        self.assertTrue((x.candidate>=np.maximum(0,x.p+x.q-1)).all())
    def test_nonreciprocal_excluded(self):
        x=self.frame();x.loc[x.week.eq(7)&x.team.eq('B'),'opponent_team']='C'
        self.assertFalse(study.prepare(x).week_rb.eq(7).any())
    def test_holm_and_games(self):
        d=pd.DataFrame({'game_id':list(range(20)), 'y':[0,1]*10,'baseline':[.4]*20,'candidate':[.35]*20,
          'p':[.5]*20,'q':[.8]*20,'event_rb':[0,1]*10,'event_qb':[1]*20,'season_rb':[2024]*20})
        r=study.score(d,draws=300)
        self.assertEqual(r['games'],20)
        self.assertTrue(all(0<=t['holm_p']<=1 and 'raw_p' not in t for t in r['metrics']))

if __name__=='__main__': unittest.main()
