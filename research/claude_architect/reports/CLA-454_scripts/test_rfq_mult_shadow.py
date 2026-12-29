"""Unit tests for rfq_mult_shadow (synthetic fixtures; no repo data needed)."""
import math, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rfq_mult_shadow as R  # noqa: E402


def synthetic_fills():
    # true curve: credit 1.0 below 20x, slope 1 to 300x at 0.7 level, slope 0.6 to 3000x, flat after
    out = []
    for i in range(400):
        M = math.exp(0.2 + i * 0.026)  # 1.2x .. ~40,000x
        u = math.log(M)
        lg = u if M < 20 else (math.log(0.7) + u if M < 300 else (math.log(0.7 * 300) + 0.6 * (u - math.log(300)) if M < 3000 else math.log(0.7 * 300) + 0.6 * math.log(10)))
        out.append({"ld": "2026-12-01", "M": M, "Fn": math.exp(lg)})
    return out


def leg(m, a, cls="NO_CEIL", k=1, rg=1, sp="nba"):
    return {"m": m, "s": "no", "a": a, "cls": cls, "g": m, "k": k, "rg": rg, "sp": sp}


class T(unittest.TestCase):
    def setUp(self):
        self.beta = R.fit_curve(synthetic_fills())

    def test_curve_monotone_and_plateau(self):
        vals = [R.g(self.beta, M) for M in (2, 10, 50, 200, 1000, 5000, 20000)]
        self.assertTrue(all(b >= a - 1e-9 for a, b in zip(vals, vals[1:])))
        self.assertAlmostEqual(R.g_max(self.beta), 0.7 * 300 * 10 ** 0.6, delta=150)

    def test_inverse(self):
        for F in (5, 50, 300):
            M = R.g_inv(self.beta, F)
            self.assertGreaterEqual(R.g(self.beta, M), F)
            self.assertLess(R.g(self.beta, M / 1.03), F + 1e-9)
        self.assertIsNone(R.g_inv(self.beta, 1e6))

    def test_slope_regions(self):
        self.assertGreater(R.local_slope(self.beta, 100), 0.85)
        self.assertLess(abs(R.local_slope(self.beta, 1000) - 0.6), 0.12)
        self.assertLess(R.local_slope(self.beta, 20000), 0.1)

    def test_dominated_and_trim(self):
        legs = [leg("L%d" % i, 0.80) for i in range(40)]  # posted ~7,500x
        a = R.audit_ticket(legs, 1000.0, self.beta, {})
        self.assertTrue(a["flags"]["DOMINATED_TARGET"])
        self.assertLess(a["n_keep"], 40)
        self.assertGreater(a["p_win_after"], a["p_win_before"])
        self.assertGreaterEqual(a["e_back_per_1_after"], a["e_back_per_1_before"] - 1e-9)

    def test_on_target_no_trim(self):
        legs = [leg("L%d" % i, 0.90) for i in range(10)]  # posted ~2.87x
        a = R.audit_ticket(legs, 2.0, self.beta, {})
        self.assertFalse(a["flags"]["DOMINATED_TARGET"])
        self.assertTrue(a["flags"]["OVER_BUILT"])
        a2 = R.audit_ticket(legs, 3.0, self.beta, {})
        self.assertFalse(a2["flags"]["OVER_BUILT"])
        self.assertEqual(a2["n_keep"], 10)

    def test_leg_flags(self):
        legs = [leg("P", 0.93, cls="PROT_YES", k=2, rg=2), leg("Q", 0.99, cls="PROT_YES", k=2, rg=1),
                leg("B", 0.85, cls="TAIL"), leg("C", 0.95, sp="cbb")]
        a = R.audit_ticket(legs, None, self.beta, {})
        f = {l["m"]: l["flags"] for l in a["legs"]}
        self.assertIn("PROT_LT96", f["P"])
        self.assertIn("SG_PROT_ADDED", f["P"])
        self.assertIn("NC_FILLER", f["Q"])
        self.assertNotIn("PROT_LT96", f["Q"])
        self.assertIn("BOOSTER_LT90", f["B"])
        self.assertIn("NCAAB_LEG", f["C"])

    def test_waste_order_uses_offsets(self):
        off = {("PROT_YES", "IND", "90-94"): [-30.0, 300]}  # -6 pp after shrink
        legs = [leg("P", 0.92, cls="PROT_YES"), leg("N", 0.92)]
        self.assertGreater(R.waste(legs[0], off), R.waste(legs[1], off))

    def test_breakeven(self):
        self.assertAlmostEqual(R.breakeven_q(0.92, 0.607), 0.92 ** 0.607)
        self.assertAlmostEqual(R.breakeven_q(0.92, 0.0), 1.0)


if __name__ == "__main__":
    unittest.main()
