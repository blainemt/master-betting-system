import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cla762_p2b_rules as R  # noqa: E402
from p2b_analysis_helpers import split_game, team_of  # noqa: E402


def leg(e, g="26DEC21NEKC", fam="PROT_FLOOR_YES", side="yes", p=0.92, sp="nfl"):
    return {"leg": f"X-{g}-{e}:{side}", "sp": sp, "fam": fam, "g": g, "e": e, "side": side, "p": p}


class T(unittest.TestCase):
    def test_split_two_letter_nhl(self):
        self.assertEqual(split_game("26DEC20NJTB", ["NJJHUGHES86", "TBNKUCHEROV86"]), ("NJ", "TB"))
        self.assertEqual(team_of("TBNKUCHEROV86", "NJ", "TB"), "TB")
        # first-3-letters rule would call NJJ.. and NJD.. different teams; split rule does not
        a, h = split_game("26DEC20NJTB", ["NJJHUGHES86", "NJDHAMILTON7"])
        self.assertEqual(team_of("NJJHUGHES86", a, h), team_of("NJDHAMILTON7", a, h))

    def test_split_single_entity_tie(self):
        # one entity only: DE|NLAC and DEN|LAC both cover it; known codes must win
        self.assertEqual(split_game("26DEC21DENLAC", ["DENJMURRAY27"]), ("DEN", "LAC"))
        self.assertEqual(split_game("26DEC25GBCHI", ["CHICWILLIAMS18"]), ("GB", "CHI"))

    def test_team_script_exposure(self):
        t = [[leg("KCPMAHOMES15")], [leg("KCJDOWNS2")], [leg("KCRRICE4")], [leg("NEDMAYE10")]]
        out = R.team_script_exposure(t, cap_share=0.25, cap_min=2)
        self.assertEqual(out["cap_tickets_per_unit"], 2)
        self.assertIn("26DEC21NEKC|KC|over", out["units_over_cap"])
        self.assertEqual(out["tickets_flagged"], [0, 1, 2])
        self.assertEqual(out["selection_effect"], "none")

    def test_game_legs_ignored(self):
        t = [[leg("KC", fam="MONEYLINE_YES")] for _ in range(5)]
        self.assertEqual(R.team_script_exposure(t)["units_over_cap"], {})

    def test_ticket_p_coupled_direction(self):
        ss = R.ticket_p_coupled([leg("KCPMAHOMES15"), leg("KCJDOWNS2")])
        so = R.ticket_p_coupled([leg("KCPMAHOMES15"), leg("KCJDOWNS2", fam="PROP_CEILING_NO", side="no")])
        xg = R.ticket_p_coupled([leg("KCPMAHOMES15"), leg("BUFJALLEN17", g="26DEC25BUFDEN")])
        self.assertGreater(ss["p_coupled"], ss["p_indep"])
        self.assertLess(so["p_coupled"], so["p_indep"])
        self.assertEqual(xg["p_coupled"], xg["p_indep"])
        self.assertEqual(ss["use"], "AUDIT_DISPLAY_ONLY")

    def test_dabble_v2_exact16_and_so_rule(self):
        rows = []
        for gi in range(10):
            g = f"26DEC2{gi}AAABBB"
            rows.append({"leg": f"{g}-a", "sport": "nba", "game": g, "entity": f"A{gi}", "team": "AAA",
                         "direction": "under", "p_use": 0.9 - gi / 100})
            rows.append({"leg": f"{g}-b", "sport": "nba", "game": g, "entity": f"B{gi}", "team": "AAA",
                         "direction": "over", "p_use": 0.89 - gi / 100})
            rows.append({"leg": f"{g}-c", "sport": "nba", "game": g, "entity": f"C{gi}", "team": "BBB",
                         "direction": "over", "p_use": 0.85 - gi / 100})
        out = R.dabble16_v2(rows)
        self.assertEqual(out["status"], "BUILT")
        self.assertEqual(out["n_legs"], 16)
        self.assertTrue(all(not l.endswith("-b") for l in out["legs"]))
        self.assertGreater(out["rejected_same_team_opp_dir"], 0)

    def test_dabble_v2_ncaab_excluded_not_buildable(self):
        rows = [{"leg": str(i), "sport": "ncaab", "game": str(i), "entity": str(i), "team": "X",
                 "direction": "over", "p_use": 0.9} for i in range(20)]
        out = R.dabble16_v2(rows)
        self.assertEqual((out["status"], out["n_legs"]), ("NOT_BUILDABLE", 0))

    def test_shrink(self):
        self.assertAlmostEqual(R.shrunk_r("mlb", "SS"), 1.0)
        self.assertTrue(1.0 < R.shrunk_r("nfl", "SS") < 2.27)


if __name__ == "__main__":
    unittest.main()
