import unittest
import numpy as np
import pandas as pd
import study


def fixture():
    rows = []
    for i in range(12):
        day = pd.Timestamp('2023-01-01') + pd.Timedelta(days=i)
        for team, opp, score, allowed in ((1, 2, 70 + i, 60 + i % 4), (2, 1, 60 + i % 4, 70 + i)):
            rows.append(dict(game_id=i+1, season=2023, season_type=2, game_date=day,
                             team_id=team, opponent_team_id=opp, team_score=score, opponent_team_score=allowed))
    return pd.DataFrame(rows)


class StudyTest(unittest.TestCase):
    def test_target_and_previous_day_score_isolation(self):
        raw = fixture()
        original, _ = study.assemble(raw)
        altered = raw.copy()
        for game in (11, 12):
            altered.loc[(altered.game_id == game) & (altered.team_id == 1), 'team_score'] += 30
            altered.loc[(altered.game_id == game) & (altered.team_id == 2), 'opponent_team_score'] += 30
        changed, _ = study.assemble(altered)
        columns = ['p', 'b2b', 'form', 'matchup', 'mu', 'sigma']
        np.testing.assert_allclose(original[original.game_id == 12][columns], changed[changed.game_id == 12][columns])

    def test_team_reversal_and_complement(self):
        raw = fixture()
        original, _ = study.assemble(raw)
        swapped = raw.copy()
        swapped['team_id'] = 3 - raw.team_id
        swapped['opponent_team_id'] = 3 - raw.opponent_team_id
        reverse, _ = study.assemble(swapped)
        a = original[(original.game_id == 12) & (original.line == -10.5)].iloc[0]
        b = reverse[(reverse.game_id == 12) & (reverse.line == 10.5)].iloc[0]
        self.assertAlmostEqual(a.p, 1 - b.p)
        self.assertEqual(a.y, 1 - b.y)
        for term in ('b2b', 'form', 'matchup', 'mu'):
            self.assertAlmostEqual(a[term], -b[term])

    def test_invalid_reciprocal_game_is_removed(self):
        raw = fixture()
        raw.loc[(raw.game_id == 12) & (raw.team_id == 2), 'team_score'] = 999
        result, _ = study.assemble(raw)
        self.assertNotIn(12, result.game_id.values)

    def test_holm_includes_unavailable(self):
        np.testing.assert_allclose(study.r111.holm([.01, .04, 1, 1]), [.04, .12, 1, 1])

    def test_fit_uses_both_signs(self):
        x = pd.DataFrame({'p': [.5]*100, 'y': [0]*40+[1]*10+[1]*40+[0]*10, 'feature': [-1]*50+[1]*50})
        self.assertGreater(study.r111.fit(x, 'feature'), 0)
        x.feature *= -1
        self.assertLess(study.r111.fit(x, 'feature'), 0)


if __name__ == '__main__':
    unittest.main()
