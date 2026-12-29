import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cl795 import cell, paired_brier, win


class T(unittest.TestCase):
    def test_win_edges(self):
        self.assertEqual(win(0), "ip_0_20")
        self.assertEqual(win(19), "ip_0_20")
        self.assertEqual(win(20), "ip_20_60")
        self.assertEqual(win(59), "ip_20_60")
        self.assertEqual(win(60), "ip_60p")

    def test_cell_cluster(self):
        rows = [{"g": "a", "y": 1, "ask": 0.9}, {"g": "a", "y": 0, "ask": 0.9},
                {"g": "b", "y": 1, "ask": 0.9}, {"g": "b", "y": 1, "ask": 0.9}]
        c = cell(rows)
        self.assertEqual(c["n"], 4)
        self.assertEqual(c["games"], 2)
        self.assertAlmostEqual(c["res_pp"], -15.0, places=6)
        self.assertAlmostEqual(c["hit"], 0.75)
        # cluster residual sums: a = -0.8, b = 0.2; mean m = -0.15; n_g*m = -0.3
        # var = (-0.8+0.3)^2 + (0.2+0.3)^2 = 0.5; se = sqrt(0.5 * k/(k-1)) / N = 1/4
        self.assertAlmostEqual(c["se_pp"], 25.0)

    def test_paired_brier_sign(self):
        rows = [{"g": "a", "y": 1, "ask": 0.9, "mid": 0.95}, {"g": "b", "y": 1, "ask": 0.9, "mid": 0.95}]
        self.assertLess(paired_brier(rows, "ask", "mid")["dbrier"], 0)


if __name__ == "__main__":
    unittest.main()
