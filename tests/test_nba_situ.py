import unittest
import numpy as np
from models.nba_situ.features import pbp_game, clock
from models.nba_situ.geo import miles
from models.nba_situ.panel import nb_over
from models.nba_situ.analyze import profit


class NbaSituTests(unittest.TestCase):
    def test_clock(self):
        self.assertEqual(clock('11:22'), 682); self.assertAlmostEqual(clock('34.5'), 34.5)

    def test_pbp_trailing_and_garbage(self):
        plays = [(1, f'{12-i//60:02d}:00', 0, 0) for i in range(0, 1)]
        seq = []
        for q in range(1, 5):
            for k in range(24, 0, -1):
                m = k/2; h = (q-1)*30 + (12-m)*2.5; a = (q-1)*10 + (12-m)*0.8
                seq.append((q, f'{int(m)}:{int((m % 1)*60):02d}', h, a))
        r = pbp_game(seq)
        self.assertGreater(r['away']['secs_trail10'], 0)
        self.assertEqual(r['home']['secs_trail10'], 0)
        self.assertGreater(r['home']['garbage_secs'], 0)
        self.assertGreater(r['home']['margin_q3'], 0)

    def test_miles(self):
        self.assertAlmostEqual(miles('Boston', 'Los Angeles'), 2600, delta=60)
        self.assertIsNone(miles('Nowhere', 'Boston'))

    def test_nb_over_poisson_limit(self):
        p = nb_over(np.array([10.]), np.array([0.]), np.array([9.5]))
        self.assertAlmostEqual(p[0], 1 - 0.4579297, places=4)

    def test_profit(self):
        self.assertEqual(profit(10, 10, 'over', 1.9), 0.)
        self.assertAlmostEqual(profit(11, 10.5, 'over', 1.9), .9)
        self.assertEqual(profit(9, 10.5, 'over', 1.9), -1.)


if __name__ == '__main__':
    unittest.main()
