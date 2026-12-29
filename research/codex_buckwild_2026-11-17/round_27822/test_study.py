import unittest
import numpy as np
import pandas as pd
import study

class StudyTests(unittest.TestCase):
    def test_prior_histories_and_same_date_exclusion(self):
        dates = pd.date_range('2023-04-01', periods=8).strftime('%Y-%m-%d')
        games = pd.DataFrame([dict(game_pk=i+1,season=2023,official_date=d,game_type='R',status='Final') for i,d in enumerate(dates)])
        bats = pd.DataFrame([dict(game_pk=i+1,player_id=1,starter=0,plateAppearances=1,strikeOuts=i%2) for i in range(8)])
        first, _ = study.prepare(games,bats)
        self.assertEqual(len(first),3)
        self.assertEqual(first.iloc[0].n_prior,5)
        bats.loc[bats.game_pk.eq(6),'strikeOuts'] = 0
        second, _ = study.prepare(games,bats)
        self.assertEqual(first.iloc[0].k_prior,second.iloc[0].k_prior)
        self.assertNotEqual(first.iloc[1].k_prior,second.iloc[1].k_prior)
        duplicate = pd.concat([games, pd.DataFrame([dict(game_pk=9,season=2023,official_date=dates[-1],game_type='R',status='Final')])],ignore_index=True)
        more = pd.concat([bats,pd.DataFrame([dict(game_pk=9,player_id=1,starter=0,plateAppearances=1,strikeOuts=1)])],ignore_index=True)
        out, counts = study.prepare(duplicate,more)
        self.assertEqual(counts['duplicate_player_date_rows'],2)
        self.assertFalse(out.game_pk.isin([8,9]).any())

    def test_fit_excludes_later_seasons_and_scores_are_finite(self):
        rng=np.random.default_rng(92)
        rows=[]
        for player in range(150):
            rate=rng.beta(2,5)
            for j in range(20):
                rows.append(dict(player_id=player,season=2023,success=int(rng.random()<rate)))
        rows.extend(dict(player_id=i,season=2025,success=1) for i in range(200))
        frame=pd.DataFrame(rows)
        a, count, _=study.fit_prior(frame)
        frame.loc[frame.season.eq(2025),'success']=0
        b, _, _=study.fit_prior(frame)
        np.testing.assert_allclose(a,b)
        self.assertEqual(count,150)
        z=pd.DataFrame(dict(game_pk=[1,1,2,2],player_id=[1,2,1,2],season=[2025]*4,
                            n_prior=[5,10,10,6],k_prior=[1,4,2,3],success=[0,1,0,1]))
        result=study.calculate(z,a,draws=100)
        self.assertEqual(result['n_games'],2)
        for score in result['scores']:
            self.assertTrue(np.isfinite(score['difference']))
            self.assertTrue(0 <= score['holm_p'] <= 1)

if __name__ == '__main__': unittest.main()
