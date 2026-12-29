import unittest
import numpy as np
import pandas as pd
from study import prepare, probabilities

class StudyTests(unittest.TestCase):
    def test_joint_bounds(self):
        p = np.array([.2, .8]); q = np.array([.4, .7])
        base, cand = probabilities(p, q)
        self.assertTrue(np.allclose(base, p*q))
        self.assertTrue(np.all((cand >= base) & (cand <= np.minimum(p, q))))

    def test_history_pair_and_duplicate_exclusion(self):
        rows = []
        for day in range(1, 8):
            for pid, team, opp, reb in [('1', 'A', 'B', 3), ('2', 'B', 'A', 11)]:
                rows.append(dict(gid=str(day), pid=pid, team=team, opp=opp,
                    date=f'2024-01-{day:02}', season=2024, posg='C', dnp=0, min=20, reb=reb))
        x, counts = prepare(pd.DataFrame(rows))
        self.assertEqual(len(x), 2)
        self.assertEqual(x.iloc[0].p_a, 6/7)
        self.assertEqual(x.iloc[0].p_b, 1/7)
        altered = pd.DataFrame(rows); altered.loc[(altered.gid == '6') & (altered.pid == '1'), 'reb'] = 20
        z, _ = prepare(altered)
        self.assertEqual(x.iloc[0].p_a, z.iloc[0].p_a)
        duplicate = pd.concat([pd.DataFrame(rows), pd.DataFrame(rows[-1:])], ignore_index=True)
        _, c = prepare(duplicate)
        self.assertEqual(c['duplicate_player_game_rows_removed'], 2)

if __name__ == '__main__': unittest.main()
