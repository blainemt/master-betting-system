"""Tests for conv_decomp_shadow.py. UNEXECUTED (python3 refused in the CLA-500 runner).

Expected values are hand-derived from the formulas; run these before any use.
"""
import math
import unittest

import conv_decomp_shadow as m


class T(unittest.TestCase):
    def test_shrunk_rate(self):
        a = m.AsOf(games=5, opps=40, conv=30, league_rate=0.6)
        # (30 + 20*0.6) / (40 + 20) = 42/60 = 0.7
        self.assertAlmostEqual(m.shrunk_rate(a, 20), 0.7)

    def test_decomposed_vs_raw(self):
        a = m.AsOf(games=5, opps=40, conv=30, league_rate=0.6)
        self.assertAlmostEqual(m.decomposed_mean(a, 20), 8 * 0.7)   # 5.6
        self.assertAlmostEqual(m.raw_rate_mean(a), 6.0)

    def test_luck_z_sign(self):
        hot = m.AsOf(games=10, opps=60, conv=30, league_rate=0.355)
        cold = m.AsOf(games=10, opps=60, conv=15, league_rate=0.355)
        self.assertGreater(m.conversion_luck_z(hot, 200), 0)
        self.assertLess(m.conversion_luck_z(cold, 200), 0)

    def test_tercile(self):
        lo, hi = m.CUTS[("nba", "threes")]
        self.assertEqual(m.tercile(0.30, lo, hi), "T1cold")
        self.assertEqual(m.tercile(0.35, lo, hi), "T2mid")
        self.assertEqual(m.tercile(0.40, lo, hi), "T3hot")

    def test_poisson_ge(self):
        self.assertAlmostEqual(m.poisson_ge(2.0, 1), 1 - math.exp(-2.0))
        self.assertAlmostEqual(m.poisson_ge(2.0, 0), 1.0)

    def test_miss_class(self):
        self.assertEqual(m.miss_class(8, 5, 0.62, 3, 5), "VOLUME")
        # volume held (8 of 8), 2 catches on 8 vs 0.62 expected: 0.25 < 0.62 - 0.17
        self.assertEqual(m.miss_class(8, 8, 0.62, 2, 8), "CONVERSION")
        self.assertEqual(m.miss_class(8, 8, 0.62, 5, 8), "OTHER")

    def test_shadow_row_gates_and_lint(self):
        a = m.AsOf(games=4, opps=40, conv=30, league_rate=0.6)
        self.assertIsNone(m.shadow_row("ncaaf", "receptions", "X", "g", "yes", 2,
                                       "2026-12-20T00:00:00Z", a, m.CUTS[("ncaaf", "receptions")]))
        a = m.AsOf(games=5, opps=40, conv=30, league_rate=0.6)
        r = m.shadow_row("ncaaf", "receptions", "X", "g", "yes", 2, "2026-12-20T00:00:00Z",
                         a, m.CUTS[("ncaaf", "receptions")], inhouse_mean=6.0)
        self.assertEqual(r.schema, "cla500.conv.v1")
        self.assertEqual(r.action, "SHADOW_ONLY")
        self.assertAlmostEqual(r.inhouse_rate_bias, 6.0 / 5.6 - 1)   # +7.1%
        self.assertFalse(r.lint_model_rate_bias)
        r2 = m.shadow_row("ncaaf", "receptions", "X", "g", "yes", 2, "2026-12-20T00:00:00Z",
                          a, m.CUTS[("ncaaf", "receptions")], inhouse_mean=6.5)
        self.assertTrue(r2.lint_model_rate_bias)                      # +16.1%
        self.assertIsNone(r2.result)

    def test_unknown_pair_raises(self):
        a = m.AsOf(games=9, opps=90, conv=30, league_rate=0.3)
        with self.assertRaises(ValueError):
            m.shadow_row("nba", "assists", "X", "g", "yes", 4, "t", a, (0.1, 0.2))


if __name__ == "__main__":
    unittest.main()
