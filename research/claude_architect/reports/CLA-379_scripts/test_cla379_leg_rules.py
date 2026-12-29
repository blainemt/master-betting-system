import math
import sys
import unittest
from collections import Counter

sys.path.insert(0, "/workspace/master-betting/research/claude_architect/reports/CLA-379_scripts")
import cla379_leg_rules as R


def leg(**kw):
    base = {"leg_id": "L", "sport": "nba", "series": "KXNBAPTS", "side": "no", "kind": "prop",
            "player": "P", "game": "G", "ask": 0.90, "bid": 0.89, "is_prot": False}
    base.update(kw)
    return base


class TestProbabilities(unittest.TestCase):
    def test_mid_is_leg_probability(self):
        p, src, f = R.kalshi_leg_probability(0.90, 0.88)
        self.assertAlmostEqual(p, 0.89)
        self.assertEqual(src, "kalshi_mid_tight")
        self.assertEqual(f, [])

    def test_missing_bid_fails_closed(self):
        p, src, f = R.kalshi_leg_probability(0.90, None)
        self.assertIsNone(p)
        self.assertIn("V_NO_BID", f)

    def test_width_bands(self):
        self.assertIn("WIDE_4_5C", R.kalshi_leg_probability(0.92, 0.88)[2])
        self.assertIn("V_WIDTH_GT5", R.kalshi_leg_probability(0.92, 0.86)[2])

    def test_power_devig_between_raw_and_proportional_for_favourite(self):
        a, o = R.american_to_implied(-1000), R.american_to_implied(600)
        pw = R.power_devig_two_way(a, o)
        prop = a / (a + o)
        self.assertTrue(prop < pw < a)
        self.assertAlmostEqual(pw + R.power_devig_two_way(o, a), 1.0, places=6)

    def test_booster_mlb_ceiling_ignores_normal(self):
        p, f = R.booster_probability("mlb", "T_CEIL", 0.95, 0.91, 500)
        self.assertEqual(p, 0.91)
        p, f = R.booster_probability("mlb", "T_CEIL", 0.88, 0.91, 500)
        self.assertEqual(p, 0.91)

    def test_booster_nhl_haircut_and_thin_table(self):
        p, f = R.booster_probability("nhl", "T_CEIL", 0.93, 0.90, 60)
        self.assertAlmostEqual(p, 0.875)
        self.assertIn("NHL_CEIL_HAIRCUT", f)
        self.assertEqual(R.booster_probability("nhl", "T_CEIL", 0.93, 0.90, 10)[0], None)


class TestAdmission(unittest.TestCase):
    def test_tight_filler_admitted(self):
        s = R.admit_leg(leg())
        self.assertTrue(s["admit"], s["vetoes"])
        self.assertEqual(s["role"], "filler")

    def test_standard_yes_prop_vetoed(self):
        s = R.admit_leg(leg(side="yes"))
        self.assertIn("V_STD_YES_PROP", s["vetoes"])

    def test_prot_yes_under_96_vetoed_and_96_anchor(self):
        s = R.admit_leg(leg(side="yes", is_prot=True, series="KXNBAPTSPROT", ask=0.93, bid=0.92))
        self.assertIn("V_PROT_YES_LT96", s["vetoes"])
        s = R.admit_leg(leg(side="yes", is_prot=True, series="KXNBAPTSPROT", ask=0.97, bid=0.96))
        self.assertTrue(s["admit"], s["vetoes"])
        self.assertEqual(s["role"], "anchor")

    def test_prot_wide_vetoed(self):
        s = R.admit_leg(leg(side="yes", is_prot=True, series="KXNBAPTSPROT", ask=0.98, bid=0.94))
        self.assertIn("V_PROT_WIDE", s["vetoes"])

    def test_98c_filler_vetoed(self):
        s = R.admit_leg(leg(ask=0.98, bid=0.97))
        self.assertIn("V_98C", s["vetoes"])

    def test_kappa_veto_on_wide_quote(self):
        s = R.admit_leg(leg(ask=0.90, bid=0.86))
        self.assertIn("V_KAPPA", s["vetoes"])
        self.assertLess(s["kappa_est"], R.KAPPA_MIN)

    def test_ncaab_live_and_noncore(self):
        self.assertIn("V_NCAAB_LIVE", R.admit_leg(leg(sport="ncaab"))["vetoes"])
        self.assertNotIn("V_NCAAB_LIVE", R.admit_leg(leg(sport="ncaab"), live=False)["vetoes"])
        self.assertIn("V_NOT_CORE_SPORT", R.admit_leg(leg(sport="soccer"))["vetoes"])

    def test_floor(self):
        s = R.admit_leg(leg(ask=0.88, bid=0.87), p_floor=0.90)
        self.assertIn("V_BELOW_FLOOR", s["vetoes"])

    def test_booster_takes_lower_probability(self):
        s = R.admit_leg(leg(kind="tail", player=None, ask=0.92, bid=0.91, p_booster=0.89))
        self.assertAlmostEqual(s["p_leg"], 0.89)
        self.assertIn("BOOSTER_MODEL_BELOW_MID", s["flags"])
        self.assertIn("V_KAPPA", s["vetoes"])


class TestExecution(unittest.TestCase):
    def test_rung_map_monotone(self):
        f100, r100 = R.fair_needed_for_posted(100)
        f250, _ = R.fair_needed_for_posted(250)
        f500, _ = R.fair_needed_for_posted(500)
        f1000, _ = R.fair_needed_for_posted(1000)
        self.assertTrue(f100 < f250 < f500 < f1000)
        self.assertTrue(r100)
        self.assertFalse(R.fair_needed_for_posted(2000)[1])

    def test_worst_acceptable(self):
        self.assertAlmostEqual(R.worst_acceptable_posted(200), 200 * 0.78 * 0.85)

    def test_ticket_math(self):
        rows = [{"ask": 0.9, "p_leg": 0.895}] * 10
        m = R.ticket_math(rows, posted=2.5)
        self.assertAlmostEqual(m["p_win"], round(0.895 ** 10, 6))
        self.assertAlmostEqual(m["ev_per_dollar"], round(2.5 * 0.895 ** 10, 3))


def cand(i, player, game, ask=0.90, bid=0.89, role="filler", side="no"):
    s = R.admit_leg(leg(leg_id="L%d" % i, player=player, game=game, ask=ask, bid=bid, side=side,
                        is_prot=(role == "anchor"), series="KXNBAPTSPROT" if role == "anchor" else "KXNBAPTS"))
    return s


class TestTicket(unittest.TestCase):
    def test_lint_same_player_and_game_cap(self):
        rows = [cand(1, "A", "G1"), cand(2, "A", "G1")]
        self.assertIn("X1_SAME_PLAYER", R.lint_ticket(rows))
        rows = [cand(i, "P%d" % i, "G1") for i in range(4)]
        self.assertIn("X2_GAME_CAP", R.lint_ticket(rows))

    def test_booster_script_conflict(self):
        b = R.admit_leg(leg(leg_id="B", kind="tail", player=None, game="G1", ask=0.90, bid=0.89, p_booster=0.95))
        y = cand(1, "A", "G1", ask=0.97, bid=0.96, role="anchor", side="yes")
        self.assertIn("X3_BOOSTER_SCRIPT_CONFLICT", R.lint_ticket([b, y]))

    def test_builder_switches_player_when_safer_rung_capped(self):
        safe = cand(1, "A", "G1", ask=0.90, bid=0.89)
        tight = cand(2, "A", "G1", ask=0.86, bid=0.85)
        other = cand(3, "B", "G2", ask=0.88, bid=0.87)
        used = Counter({"L1": R.COPY_CAP_PER_SLATE})
        chosen, m, notes = R.build_ticket([safe, tight, other], 2, used_copies=used)
        ids = [c["leg_id"] for c in chosen]
        self.assertNotIn("L2", ids)
        self.assertIn("L3", ids)

    def test_builder_reaches_target_and_respects_caps(self):
        pool = [cand(i, "P%d" % i, "G%d" % (i // 3)) for i in range(120)]
        chosen, m, notes = R.build_ticket(pool, 100)
        self.assertNotIn("E1_POOL_SHORT", notes)
        self.assertGreaterEqual(m["fair_at_ask"], R.fair_needed_for_posted(100)[0])
        self.assertEqual(R.lint_ticket(chosen), [])

    def test_builder_pool_short(self):
        pool = [cand(i, "P%d" % i, "G%d" % i) for i in range(5)]
        chosen, m, notes = R.build_ticket(pool, 100)
        self.assertIn("E1_POOL_SHORT", notes)


class TestDabble(unittest.TestCase):
    def test_exactly_16_one_per_player_two_per_game(self):
        c = [{"leg_id": "D%d" % i, "sport": "nba", "player": "P%d" % (i // 2), "game": "G%d" % (i // 6),
              "p_leg": 0.99 - i * 0.002} for i in range(60)]
        out = R.dabble_select(c)
        self.assertEqual(out["n"], 16)
        self.assertEqual(out["status"], "OK")
        self.assertEqual(len({x["player"] for x in out["legs"]}), 16)
        self.assertTrue(all(v <= 2 for v in Counter(x["game"] for x in out["legs"]).values()))

    def test_short_pool_not_submitted(self):
        c = [{"leg_id": "D%d" % i, "sport": "nba", "player": "P%d" % i, "game": "G%d" % i, "p_leg": 0.9}
             for i in range(10)]
        self.assertEqual(R.dabble_select(c)["status"], "SHORT_POOL_DO_NOT_SUBMIT")

    def test_noncore_excluded_and_low_p16_flag(self):
        c = [{"leg_id": "D%d" % i, "sport": "tennis" if i < 5 else "nhl", "player": "P%d" % i, "game": "G%d" % i,
              "p_leg": 0.80} for i in range(30)]
        out = R.dabble_select(c)
        self.assertTrue(all(x["sport"] == "nhl" for x in out["legs"]))
        self.assertIn("LOW_P16", out["flags"])


if __name__ == "__main__":
    unittest.main()
