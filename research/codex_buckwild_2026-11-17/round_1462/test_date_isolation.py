"""Check that current-date outcomes cannot enter any current-date feature."""
import unittest
import pandas as pd
from score import ROOT, features_and_labels

class DateIsolation(unittest.TestCase):
    def test_same_day_scores_do_not_change_same_day_features(self):
        data=pd.read_pickle(ROOT/'data/nba_factors/team_games.pkl')
        data=data[(data.date>='2023-10-24') & (data.date<='2023-11-05')].copy()
        before=features_and_labels(data)
        day='2023-10-30'
        gid=data.loc[data.date.eq(day),'gid'].iloc[0]
        mask=data.gid.eq(gid)
        data.loc[mask,['pts','opp_pts']]=data.loc[mask,['opp_pts','pts']].to_numpy()
        after=features_and_labels(data)
        old={r['gid']:r for r in before}; new={r['gid']:r for r in after}
        for g in old:
            if old[g]['date']<=day:
                self.assertEqual(old[g]['x'],new[g]['x'])
                self.assertEqual(old[g]['elo'],new[g]['elo'])
        self.assertTrue(any(old[g]['x']!=new[g]['x'] for g in old if old[g]['date']>day))
    def test_future_games_are_excluded(self):
        data=pd.read_pickle(ROOT/'data/nba_factors/team_games.pkl')
        out=features_and_labels(data)
        self.assertLessEqual(max(r['date'] for r in out),'2026-04-12')
        self.assertEqual(len(out),len(set(r['gid'] for r in out)))

if __name__=='__main__': unittest.main()
