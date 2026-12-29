import math, os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cla803_team_factor as F  # noqa: E402

T = {"nfl": {"lam": 0.5, "rho_ot": -0.25}, "nba": {"lam": 0.0, "rho_ot": 0.0}, "nhl": {"lam": 0.4, "rho_ot": -0.25}}


def leg(e, team, g="26DEC21NEKC", fam="PROT_FLOOR_YES", side="yes", p=0.92, sp="nfl"):
    return {"leg": f"X-{g}-{e}:{side}", "sp": sp, "fam": fam, "g": g, "e": e, "side": side, "p": p, "team": team}


class Normal(unittest.TestCase):
    def test_phi_inv_roundtrip(self):
        for p in (1e-6, 0.02, 0.08, 0.5, 0.92, 0.999):
            self.assertAlmostEqual(F.phi_cdf(F.phi_inv(p)), p, places=10)

    def test_both_miss(self):
        self.assertAlmostEqual(F.both_miss(0.1, 0.2, 0.0), 0.02, places=12)
        self.assertLess(F.both_miss(0.1, 0.1, -0.3), 0.01)
        self.assertGreater(F.both_miss(0.1, 0.1, 0.3), 0.01)
        self.assertAlmostEqual(F.both_miss(0.1, 0.25, 0.4), F.both_miss(0.25, 0.1, 0.4), places=9)

    def test_solve_rho_inverts(self):
        for r in (0.5, 1.0, 1.66, 2.27):
            rho = F.solve_rho(r, 0.1)
            self.assertAlmostEqual(F.both_miss(0.1, 0.1, rho) / 0.01, r, places=4)

    def test_fit_sport(self):
        self.assertEqual(F.fit_sport(0.9, 0.8)["lam"], 0.0)
        f = F.fit_sport(1.66, 0.85)
        self.assertGreater(f["lam"], 0.2)
        self.assertLess(f["rho_ot"], 0)


class Ticket(unittest.TestCase):
    def test_marginal_preserved(self):
        a = F.ticket_p_factor([leg("KCPMAHOMES15", "KC", p=0.87)], T)
        self.assertAlmostEqual(a["p_factor"], 0.87, places=5)

    def test_lam_zero_is_product(self):
        legs = [leg("BOSJTATUM0", "BOS", g="26DEC21BOSNYK", sp="nba", p=0.9),
                leg("BOSJBROWN7", "BOS", g="26DEC21BOSNYK", sp="nba", p=0.85)]
        a = F.ticket_p_factor(legs, T)
        self.assertAlmostEqual(a["p_factor"], 0.9 * 0.85, places=6)

    def test_direction_signs(self):
        ss = F.ticket_p_factor([leg("KCPMAHOMES15", "KC"), leg("KCJDOWNS2", "KC")], T)
        so = F.ticket_p_factor([leg("KCPMAHOMES15", "KC"), leg("KCJDOWNS2", "KC", fam="PROP_CEILING_NO", side="no")], T)
        xg = F.ticket_p_factor([leg("KCPMAHOMES15", "KC"), leg("BUFJALLEN17", "BUF", g="26DEC25BUFDEN")], T)
        self.assertGreater(ss["p_factor"], ss["p_indep"])
        self.assertLess(so["p_factor"], so["p_indep"])
        self.assertAlmostEqual(xg["p_factor"], xg["p_indep"], places=6)
        self.assertEqual((ss["same_team_same_dir_pairs"], so["same_team_opp_dir_pairs"]), (1, 1))

    def test_two_leg_exact_identity(self):
        # P(both hit) = 1 - m1 - m2 + P(both miss); same team rho = lam^2, opposite team rho = lam^2 * rho_ot
        lam, rot = 0.5, -0.25
        for team2, rho in (("KC", lam * lam), ("NE", lam * lam * rot)):
            a = F.ticket_p_factor([leg("KCPMAHOMES15", "KC", p=0.9), leg("X2", team2, p=0.8)], T)
            exact = 1 - 0.1 - 0.2 + F.both_miss(0.1, 0.2, rho)
            self.assertAlmostEqual(a["p_factor"], exact, places=4)

    def test_no_overshoot_many_same_unit(self):
        legs = [leg(f"KCP{i}", "KC", p=0.9) for i in range(12)]
        a = F.ticket_p_factor(legs, T)
        self.assertLessEqual(a["p_factor"], 0.9 + 1e-9)
        self.assertGreater(a["p_factor"], a["p_indep"])
        self.assertEqual(a["use"], "AUDIT_DISPLAY_ONLY")

    def test_game_level_legs_independent(self):
        a = F.ticket_p_factor([leg("KC", None, fam="ALT_SPREAD_NO", side="no", p=0.9), leg("KCPMAHOMES15", "KC")], T)
        self.assertAlmostEqual(a["p_factor"], 0.9 * 0.92, places=6)

    def test_cov_sign(self):
        self.assertGreater(F.leg_var_cov(leg("A1", "KC"), leg("A2", "KC"), T), 0)
        self.assertLess(F.leg_var_cov(leg("A1", "KC"), leg("A2", "KC", side="no", fam="PROP_CEILING_NO"), T), 0)
        self.assertEqual(F.leg_var_cov(leg("A1", "KC"), leg("A2", "BUF", g="26DEC25BUFDEN"), T), 0.0)


class Wave(unittest.TestCase):
    def test_exposure_cap_swaps_later_tickets(self):
        t = [[leg("KCPMAHOMES15", "KC")], [leg("KCJDOWNS2", "KC")], [leg("KCRRICE4", "KC")], [leg("NEDMAYE10", "NE")]]
        out = F.exposure_cap(t, cap_share=0.25, cap_min=2)
        self.assertEqual(out["cap_tickets_per_unit"], 2)
        self.assertEqual(out["tickets_touched"], [2])
        self.assertEqual(out["swaps"][0]["unit"], "26DEC21NEKC|KC|over")
        self.assertEqual(out["selection_effect"], "none")
        self.assertEqual(F.exposure_cap(t, 1.0, 0)["swaps"], [])

    def test_game_legs_not_capped(self):
        t = [[leg("KC", None, fam="MONEYLINE_YES")] for _ in range(6)]
        self.assertEqual(F.exposure_cap(t, 0.15, 2)["swaps"], [])

    def test_apply_swaps(self):
        t = [[leg("KCP1", "KC")], [leg("KCP2", "KC")], [leg("KCP3", "KC"), leg("NEP1", "NE")]]
        cap = F.exposure_cap(t, 0.25, 2)
        t2 = F.apply_swaps_synthetic(t, cap, 0.01)
        self.assertEqual(len(t2[2]), 2)
        self.assertEqual(t2[2][0]["fam"], "SYNTHETIC_INDEP")
        self.assertAlmostEqual(t2[2][0]["p"], 0.91, places=9)
        self.assertIsNone(F.leg_unit(t2[2][0]))
        self.assertEqual(t[2][0]["fam"], "PROT_FLOOR_YES")   # input untouched

    def test_simulate_shared_leg_one_event(self):
        l = leg("KCPMAHOMES15", "KC", p=0.7)
        sim = F.simulate_wave([[l], [dict(l)]], n_sims=4000, seed=1, table=T)
        self.assertAlmostEqual(sim["p_any_win"], 0.7, delta=0.03)
        self.assertAlmostEqual(sim["e_wins"], 1.4, delta=0.06)
        self.assertAlmostEqual(sim["sd_wins"], 2 * math.sqrt(0.21), delta=0.05)

    def test_simulate_independent_mean(self):
        tk = [[leg("A1", "KC", p=0.9), leg("B1", "BUF", g="26DEC25BUFDEN", p=0.8)],
              [leg("C1", "BOS", g="26DEC21BOSNYK", sp="nba", p=0.95)]]
        sim = F.simulate_wave(tk, n_sims=6000, seed=2, table=T)
        self.assertAlmostEqual(sim["e_wins"], 0.72 + 0.95, delta=0.03)


class Dabble(unittest.TestCase):
    def rows(self, n_games=10, so_first=True):
        out = []
        for g in range(n_games):
            out.append({"leg": f"g{g}a", "sport": "nhl", "game": f"G{g}", "entity": f"P{g}a", "team": "A",
                        "direction": "under", "p_use": 0.80 - g * 0.001})
            out.append({"leg": f"g{g}b", "sport": "nhl", "game": f"G{g}", "entity": f"P{g}b", "team": "A",
                        "direction": "over" if so_first else "under", "p_use": 0.79 - g * 0.001})
            out.append({"leg": f"g{g}c", "sport": "nhl", "game": f"G{g}", "entity": f"P{g}c", "team": "B",
                        "direction": "over", "p_use": 0.70 - g * 0.001})
        out.append({"leg": "cbb", "sport": "ncaab", "game": "C", "entity": "Q", "team": "Z", "direction": "under",
                    "p_use": 0.99})
        return out

    def test_exactly_16_and_so_rejected(self):
        d = F.dabble16_factor(self.rows(), table=T)
        self.assertEqual(d["status"], "BUILT")
        self.assertEqual(d["n_legs"], 16)
        self.assertNotIn("cbb", d["legs"])
        self.assertGreater(d["rejected_same_team_opp_dir"], 0)
        self.assertLessEqual(d["p_all16_factor"], 1.0)

    def test_not_buildable(self):
        d = F.dabble16_factor(self.rows(n_games=5), table=T)
        self.assertEqual(d["status"], "NOT_BUILDABLE")
        self.assertEqual(d["n_legs"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=1)
