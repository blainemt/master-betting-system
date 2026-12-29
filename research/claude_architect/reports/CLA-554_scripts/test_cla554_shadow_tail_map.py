import json, os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cla554_shadow_tail_map as m  # noqa: E402


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tab = m.build_tables("2026-12-26")

    def test_seal(self):
        t2 = m.build_tables("2027-03-01")          # clamps to the seal
        self.assertEqual(len(t2["mlb"]), len(self.tab["mlb"]))
        self.assertLessEqual(len(t2["nfl"]), len(self.tab["nfl"]) + 0)

    def test_monotone_in_strike(self):
        ps = [m.p_under_emp(self.tab, "mlb", 8.5, k, 0.5)[0] for k in (9.5, 10.5, 11.5, 12.5, 13.5)]
        self.assertEqual(ps, sorted(ps))

    def test_normal_matches_production_formula(self):
        # coin-flip main line: mu = main line, so p = Phi((alt - main)/sd)
        p = m.p_under_normal("nhl", 6.5, 9.5, 0.5)
        self.assertAlmostEqual(p, m._phi(3.0 / 2.2), places=4)

    def test_kept_sports_never_flag(self):
        for sp, L, k in (("nba", 229.5, 259.5), ("ncaab", 145.5, 170.5), ("ncaaf", 52.5, 74.5)):
            r = m.shadow_row(self.tab, {"sport": sp, "side": "no_over", "strike": k, "main_line": L, "p_under_main": 0.5}, "x")
            self.assertEqual(r["flag"], "normal_kept")
            self.assertEqual(r["p_blend"], r["p_normal"])

    def test_shadow_never_affects_selection(self):
        r = m.shadow_row(self.tab, m.FIXTURE[3], "x")
        self.assertTrue(r["shadow_only"])
        self.assertFalse(r["affects_selection"])
        self.assertEqual(r["schema"], "cla554.tailmap.v1")

    def test_mlb_ceiling_flag_direction(self):
        r = m.shadow_row(self.tab, m.FIXTURE[3], "x")       # MLB NO Over 13.5 at 8.5
        self.assertEqual(r["flag"], "normal_overstates")
        r = m.shadow_row(self.tab, m.FIXTURE[4], "x")       # MLB YES Over 4.5 at 8.5
        self.assertEqual(r["flag"], "normal_understates")


if __name__ == "__main__":
    unittest.main()
