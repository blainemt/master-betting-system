"""Unit tests for live_pois_nhl_v1 model.py."""
from __future__ import annotations

import math
import unittest

import model as m


class TestLivePoisNHL(unittest.TestCase):
    def test_market_scope_rejects_teamtotal(self) -> None:
        st = {"period": 1, "clock_sec": 1200, "home_score": 0, "away_score": 0}
        with self.assertRaises(ValueError):
            m.live_p(st, "TEAMTOTAL", 3, "home")
        with self.assertRaises(ValueError):
            m.live_p(st, "PROPS", 1, "over")

    def test_bad_inputs_raise(self) -> None:
        with self.assertRaises(ValueError):
            m.live_p({"period": 0, "clock_sec": 600, "home_score": 0, "away_score": 0}, "ML", None, "home")
        with self.assertRaises(ValueError):
            m.live_p({"period": 1, "clock_sec": 600, "home_score": 0, "away_score": 0}, "ML", None, "over")
        with self.assertRaises(ValueError):
            m.live_p({"period": 1, "clock_sec": 600, "home_score": 0, "away_score": 0}, "TOTAL", None, "over")

    def test_seconds_remaining_reg(self) -> None:
        self.assertEqual(m.seconds_remaining_reg(1, 1200), 3600.0)
        self.assertEqual(m.seconds_remaining_reg(2, 600), 1800.0)
        self.assertEqual(m.seconds_remaining_reg(3, 0), 0.0)
        self.assertEqual(m.seconds_remaining_reg(4, 300), 0.0)
        self.assertEqual(m.seconds_remaining_reg(5, 0), 0.0)

    def test_reg_end_tied_ot_so_kalshi_rule(self) -> None:
        # Tied 2-2 at end of regulation: Kalshi awards +1 goal to winner (3-2 or 2-3).
        st = {"period": 3, "clock_sec": 0, "home_score": 2, "away_score": 2}
        self.assertAlmostEqual(m.live_p(st, "ML", None, "home"), m.P_HOME_OT_SO, places=12)
        self.assertAlmostEqual(m.live_p(st, "ML", None, "away"), 1.0 - m.P_HOME_OT_SO, places=12)
        self.assertAlmostEqual(m.live_p(st, "TOTAL", 5, "over"), 1.0, places=12)   # 5 > 4.5
        self.assertAlmostEqual(m.live_p(st, "TOTAL", 6, "over"), 0.0, places=12)   # 5 > 5.5 is False
        self.assertAlmostEqual(m.live_p(st, "SPREAD", 2, "home"), 0.0, places=12)  # diff is +1 or -1, never > 1.5
        self.assertAlmostEqual(m.live_p(st, "SPREAD", 1, "home"), m.P_HOME_OT_SO, places=12)
        # Same in OT period 4 tied
        st_ot = {"period": 4, "clock_sec": 180, "home_score": 2, "away_score": 2}
        self.assertAlmostEqual(m.live_p(st_ot, "ML", None, "home"), m.P_HOME_OT_SO, places=12)
        self.assertAlmostEqual(m.live_p(st_ot, "TOTAL", 5, "over"), 1.0, places=12)
        self.assertAlmostEqual(m.live_p(st_ot, "TOTAL", 6, "over"), 0.0, places=12)

    def test_reg_end_decided(self) -> None:
        st = {"period": 3, "clock_sec": 0, "home_score": 4, "away_score": 2}
        self.assertEqual(m.live_p(st, "ML", None, "home"), 1.0)
        self.assertEqual(m.live_p(st, "ML", None, "away"), 0.0)
        self.assertEqual(m.live_p(st, "SPREAD", 2, "home"), 1.0)
        self.assertEqual(m.live_p(st, "SPREAD", 3, "home"), 0.0)
        self.assertEqual(m.live_p(st, "TOTAL", 6, "over"), 1.0)
        self.assertEqual(m.live_p(st, "TOTAL", 7, "over"), 0.0)

    def test_complements_and_spread_line1_eq_ml(self) -> None:
        for st in (
            {"period": 1, "clock_sec": 1200, "home_score": 0, "away_score": 0},
            {"period": 2, "clock_sec": 500, "home_score": 1, "away_score": 2},
            {"period": 3, "clock_sec": 120, "home_score": 3, "away_score": 3},
        ):
            self.assertAlmostEqual(
                m.live_p(st, "ML", None, "home") + m.live_p(st, "ML", None, "away"), 1.0, places=11
            )
            self.assertAlmostEqual(
                m.live_p(st, "TOTAL", 6, "over") + m.live_p(st, "TOTAL", 6, "under"), 1.0, places=11
            )
            self.assertAlmostEqual(
                m.live_p(st, "SPREAD", 1, "home"), m.live_p(st, "ML", None, "home"), places=11
            )
            self.assertAlmostEqual(
                m.live_p(st, "SPREAD", 1, "away"), m.live_p(st, "ML", None, "away"), places=11
            )

    def test_monotonicity_and_bounds(self) -> None:
        p_t0 = m.live_p({"period": 2, "clock_sec": 600, "home_score": 1, "away_score": 1}, "ML", None, "home")
        p_lead = m.live_p({"period": 2, "clock_sec": 600, "home_score": 3, "away_score": 1}, "ML", None, "home")
        self.assertGreater(p_lead, p_t0)
        t5 = m.live_p({"period": 1, "clock_sec": 1200, "home_score": 0, "away_score": 0}, "TOTAL", 5, "over")
        t6 = m.live_p({"period": 1, "clock_sec": 1200, "home_score": 0, "away_score": 0}, "TOTAL", 6, "over")
        t7 = m.live_p({"period": 1, "clock_sec": 1200, "home_score": 0, "away_score": 0}, "TOTAL", 7, "over")
        self.assertGreater(t5, t6)
        self.assertGreater(t6, t7)
        for v in (p_t0, p_lead, t5, t6, t7):
            self.assertTrue(0.0 <= v <= 1.0 and math.isfinite(v))

    def test_ot_non_tied_finalized(self) -> None:
        st = {"period": 4, "clock_sec": 55, "home_score": 3, "away_score": 2}
        self.assertEqual(m.live_p(st, "ML", None, "home"), 1.0)
        self.assertEqual(m.live_p(st, "TOTAL", 5, "over"), 1.0)
        self.assertEqual(m.live_p(st, "TOTAL", 6, "over"), 0.0)


if __name__ == "__main__":
    unittest.main()
