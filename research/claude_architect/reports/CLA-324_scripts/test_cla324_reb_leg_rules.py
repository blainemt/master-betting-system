"""Unit tests for cla324_reb_leg_rules.py. NEVER EXECUTED in the worker session
(python3 refused). Run: python3 -m unittest test_cla324_reb_leg_rules -v
from this folder. Goldens in tests/ were produced by the jq stages."""
import copy
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import cla324_reb_leg_rules as m  # noqa: E402

T = os.path.join(HERE, "tests")


def base_leg(**kw):
    leg = {"tk": "KXNBAREBPROT-26DEC27AAABBB-AAAPONE1-2:yes", "pre": True, "mts": 120,
           "prot": True, "side": "yes", "th": 2, "bid": 0.95, "ask": 0.98, "w": 0.03,
           "pos": "F", "st": "OK", "cz": 0.0, "orb": 0.27, "pm": 30,
           "inj": "Not listed", "fl": []}
    leg.update(kw)
    return leg


class Numerics(unittest.TestCase):
    def test_round_half_away_from_zero(self):
        self.assertEqual(m.jq_round(12.5), 13)     # Python round() gives 12
        self.assertEqual(m.jq_round(27.5), 28)
        self.assertEqual(m.jq_round(-2.5), -3)
        self.assertEqual(m.rn(1.25, 10), 1.3)

    def test_r4(self):
        self.assertEqual(m.r4(0.98 - 0.95), 0.03)
        self.assertEqual(m.r4((0.95 + 0.99) / 2), 0.97)


class PriceClass(unittest.TestCase):
    def test_boundaries(self):
        self.assertEqual(m.price_class(0.96), "A")
        self.assertEqual(m.price_class(0.9599), "B")
        self.assertEqual(m.price_class(0.9), "B")
        self.assertEqual(m.price_class(0.8999), "C")
        self.assertEqual(m.price_class(0.8), "C")
        self.assertEqual(m.price_class(0.7999), "D")
        self.assertEqual(m.price_class(None), "X")

    def test_p_rule(self):
        self.assertEqual(m.p_rule("A", 0.99), 0.97)
        self.assertEqual(m.p_rule("A", 0.96), 0.96)
        self.assertEqual(m.p_rule("B", 0.95), 0.86)
        self.assertEqual(m.p_rule("C", 0.85), 0.85)
        self.assertIsNone(m.p_rule("D", 0.7))
        self.assertIsNone(m.p_rule("X", None))


class ClassifyLeg(unittest.TestCase):
    def test_anchor(self):
        r = m.classify_leg(base_leg(fl=["CTW_LO", "OPP_SOFT"]))
        self.assertEqual((r["price_class"], r["role"], r["p_rule"]), ("A", "ANCHOR", 0.97))
        self.assertEqual(r["notes"], ["L_CTW_LO"])
        self.assertEqual(r["vetoes"], [])
        self.assertEqual((r["game"], r["team"], r["player_seg"]), ("AAABBB", "AAA", "AAAPONE1"))
        self.assertEqual((r["width"], r["mid"]), (0.03, 0.965))

    def test_width_boundary(self):
        self.assertEqual(m.classify_leg(base_leg(bid=0.92, ask=0.98))["vetoes"], [])
        self.assertEqual(m.classify_leg(base_leg(bid=0.9, ask=0.97))["vetoes"], ["V_WIDE_QUOTE"])

    def test_quote_vetoes(self):
        self.assertEqual(m.classify_leg(base_leg(bid=None))["vetoes"], ["V_NO_QUOTE"])
        r = m.classify_leg(base_leg(ask=None))
        self.assertEqual((r["price_class"], r["vetoes"], r["p_rule"]), ("X", ["V_NO_QUOTE"], None))
        self.assertEqual(m.classify_leg(base_leg(bid=0.25, ask=0.97))["vetoes"], ["V_EMPTY_BOOK"])

    def test_side_and_protection(self):
        self.assertEqual(m.classify_leg(base_leg(side="no", prot=False))["vetoes"], ["V_NO_CEILING"])
        self.assertEqual(m.classify_leg(base_leg(prot=False))["vetoes"], ["V_NOT_PROTECTED"])
        self.assertEqual(m.classify_leg(base_leg(prot=None))["vetoes"], ["V_NOT_PROTECTED"])

    def test_in_play(self):
        self.assertEqual(m.classify_leg(base_leg(pre=False, mts=30))["vetoes"], ["V_IN_PLAY"])
        self.assertEqual(m.classify_leg(base_leg(mts=0))["vetoes"], ["V_IN_PLAY"])
        self.assertEqual(m.classify_leg(base_leg(mts=None))["vetoes"], [])
        self.assertEqual(m.classify_leg(base_leg(pre=None))["vetoes"], ["V_IN_PLAY"])

    def test_listed_out(self):
        r = m.classify_leg(base_leg(inj="Out"))
        self.assertEqual(r["vetoes"], ["V_LISTED_OUT"])
        self.assertNotIn("C_INJURY_TAG", r["notes"])
        self.assertEqual(m.classify_leg(base_leg(fl=["LISTED_OUT"]))["vetoes"], ["V_LISTED_OUT"])

    def test_cautions(self):
        self.assertEqual(m.classify_leg(base_leg(pm=20))["role"], "ANCHOR")
        self.assertEqual(m.classify_leg(base_leg(pm=19.9))["role"], "ANCHOR_CHECK")
        self.assertEqual(m.classify_leg(base_leg(inj="Day-To-Day"))["role"], "ANCHOR_CHECK")
        self.assertEqual(m.classify_leg(base_leg(fl=["TEAM_CHANGED"]))["role"], "ANCHOR_CHECK")
        self.assertEqual(m.classify_leg(base_leg(bid=0.82, ask=0.85, inj="Questionable"))["role"],
                         "PRICED_FLOOR_CHECK")

    def test_feed_notes_do_not_demote(self):
        r = m.classify_leg(base_leg(st=None, pos=None, pm=None, inj=None))
        self.assertEqual((r["role"], r["notes"]), ("ANCHOR", ["N_NO_FEED"]))
        r = m.classify_leg(base_leg(bid=0.86, ask=0.89, st="THIN_SAMPLE"))
        self.assertEqual((r["role"], r["notes"]), ("PRICED_FLOOR", ["N_THIN_FEED"]))

    def test_b_band(self):
        r = m.classify_leg(base_leg(bid=0.87, ask=0.9))
        self.assertEqual((r["price_class"], r["p_rule"], r["role"], r["notes"]),
                         ("B", 0.86, "LAST_RESORT", ["C_B_BAND"]))
        r = m.classify_leg(base_leg(bid=0.92, ask=0.95, pm=10))
        self.assertEqual((r["role"], r["notes"]), ("LAST_RESORT", ["C_B_BAND", "C_LOW_MINUTES"]))

    def test_class_d(self):
        r = m.classify_leg(base_leg(bid=0.76, ask=0.79))
        self.assertEqual((r["price_class"], r["vetoes"], r["role"], r["p_rule"]),
                         ("D", ["V_BELOW_FLOOR_PRICE"], "EXCLUDE", None))

    def test_missing_flag_list(self):
        leg = base_leg(bid=0.85, ask=0.88)
        del leg["fl"]
        self.assertEqual(m.classify_leg(leg)["role"], "PRICED_FLOOR")

    def test_veto_order(self):
        r = m.classify_leg(base_leg(tk="KXNBAREB-26DEC27EEEFFF-EEEPX28-2:yes", pre=False, mts=-15,
                                    prot=False, bid=0.2, ask=0.7, inj="Out", pm=0,
                                    fl=["LISTED_OUT"]))
        self.assertEqual(r["vetoes"], ["V_NOT_PROTECTED", "V_IN_PLAY", "V_LISTED_OUT",
                                       "V_EMPTY_BOOK", "V_BELOW_FLOOR_PRICE"])


class FixtureParity(unittest.TestCase):
    def setUp(self):
        self.rows = m.classify_pool(m.read_json(os.path.join(T, "fixture_pool_joined.json")))

    def test_legrules_equal_jq_golden(self):
        gold = m.read_jsonl(os.path.join(T, "expected_legrules.jsonl"))
        self.assertEqual(len(self.rows), 28)
        self.assertEqual(len(gold), 28)
        for got, exp in zip(self.rows, gold):
            self.assertTrue(m.same(got, exp), exp["ticker"])

    def test_rank_ties_broken_by_width_then_ticker(self):
        rank = {r["player_seg"]: r["rank"] for r in self.rows}
        self.assertEqual((rank["AAAPONE1"], rank["AAAPTWO2"], rank["EEEPTWENTYFOUR24"]), (1, 2, 3))
        self.assertEqual((rank["FFFPTWENTYFIVESF"], rank["BBBPTHREE3"]), (5, 6))
        self.assertEqual((rank["AAAPNINETEEN19"], rank["DDDPSIXTEEN16"], rank["EEEPSEVENTEEN17"]),
                         (18, 19, 20))
        self.assertEqual(rank["CCCPTWENTYONE21"], 28)

    def test_role_counts(self):
        counts = {}
        for r in self.rows:
            counts[r["role"]] = counts.get(r["role"], 0) + 1
        self.assertEqual(counts, {"ANCHOR": 6, "ANCHOR_CHECK": 3, "PRICED_FLOOR": 3,
                                  "PRICED_FLOOR_CHECK": 1, "LAST_RESORT": 3, "EXCLUDE": 12})

    def test_every_row_validates(self):
        for r in self.rows:
            self.assertTrue(m.validate_row(r))

    def test_picks_equal_jq_golden(self):
        gold = m.read_jsonl(os.path.join(T, "expected_picks.jsonl"))
        picks = m.build_picks(self.rows)
        self.assertEqual(len(picks), 4)
        for got, exp in zip(picks, gold):
            self.assertTrue(m.same(got, exp), exp["ladder"])

    def test_picks_hand_values(self):
        p = {x["ladder"]: x for x in m.build_picks(self.rows)}
        self.assertEqual(p["100x"]["anchors"], ["AAAPONE1 2+ @0.98", "FFFPTWENTYFIVESF 2+ @0.96"])
        self.assertEqual((p["100x"]["block_p_rule"], p["100x"]["block_multiple"],
                          p["100x"]["exp_miss_rule"]), (0.829, 1.19, 0.18))
        self.assertEqual(p["250x"]["max_per_game"], 3)
        self.assertEqual(p["1000x"]["priced_floors"], [])


class Deal(unittest.TestCase):
    def test_ninth_same_team_anchor_is_dropped(self):
        rows = [{"team": "AAA", "game": "G%d" % i, "rank": i} for i in range(1, 10)]
        t = m.deal(rows, m.ANCHOR_CAPS)
        self.assertEqual([len(x) for x in t], [2, 2, 2, 2])

    def test_game_cap(self):
        rows = [{"team": "T%d" % i, "game": "G1", "rank": i} for i in range(1, 14)]
        t = m.deal(rows, m.ANCHOR_CAPS)
        self.assertEqual([len(x) for x in t], [3, 3, 3, 3])

    def test_empty_ladder_is_none_not_a_crash(self):
        rows = [{"role": "ANCHOR", "rank": 1, "team": "AAA", "game": "G1", "ask": 0.98,
                 "p_rule": 0.97, "ticker": "t1", "player_seg": "AAAP1", "threshold": 2}]
        p = m.build_picks(rows)
        self.assertEqual(p[0]["n_anchor"], 1)
        self.assertIsNone(p[1]["exp_miss_rule"])      # jq raises here
        self.assertIsNone(p[1]["max_per_team"])


class TicketLint(unittest.TestCase):
    def setUp(self):
        self.legs = m.read_jsonl(os.path.join(T, "fixture_ticket_legs.jsonl"))

    def test_filter_drops_null_ask_and_sealed_dates(self):
        kept = m.filter_ticket_legs(self.legs)
        self.assertEqual(len(kept), 18)
        self.assertTrue(all(r["ld"] <= "2026-12-26" for r in kept))
        self.assertTrue(all(r["a"] is not None for r in kept))

    def test_rows_equal_jq_golden(self):
        gold = m.read_jsonl(os.path.join(T, "expected_ticket_rows.jsonl"))
        got = m.lint_tickets(self.legs)
        self.assertEqual(len(got), 4)
        for g, e in zip(got, gold):
            self.assertTrue(m.same(g, e), e["tk"])

    def test_violations(self):
        v = {r["tk"]: r["violations"] for r in m.lint_tickets(self.legs)}
        self.assertEqual(v["FIX_T1_COMPLIANT"], [])
        self.assertEqual(v["FIX_T2_B_AND_NO"], ["HAS_B_BAND", "HAS_NO_CEILING", "HAS_UNPROTECTED_YES"])
        self.assertEqual(v["FIX_T3_C_OVER"], ["C_OVER_4", "TEAM_OVER_2"])
        self.assertEqual(v["FIX_T4_NULL_ASK"], ["HAS_BELOW_FLOOR_PRICE"])

    def test_summary_equals_jq_golden(self):
        gold = m.read_json(os.path.join(T, "expected_ticket_lint.json"))
        got = m.lint_summary(self.legs)
        self.assertTrue(m.same(got, gold))
        self.assertEqual(got["kept"]["meanA"], 1.3)   # 12.5 rounds up, not to even

    def test_summary_without_no_legs_does_not_crash(self):
        legs = [r for r in self.legs if r["tk"] == "FIX_T3_C_OVER"]
        s = m.lint_summary(legs)
        self.assertIsNone(s["no_legs"]["ask"])        # jq divides by zero here
        self.assertIsNone(s["kept_dec26"]["mean_kept"])


class Validator(unittest.TestCase):
    def setUp(self):
        self.row = m.classify_pool([base_leg()])[0]

    def bad(self, **kw):
        r = copy.deepcopy(self.row)
        r.update(kw)
        with self.assertRaises(ValueError):
            m.validate_row(r)

    def test_good_row(self):
        self.assertTrue(m.validate_row(self.row))

    def test_rejections(self):
        self.bad(promoted=True)
        self.bad(action="VETO")
        self.bad(leg_adjust_pp=-1.0)
        self.bad(max_stake_change_usd=2.5)
        self.bad(sport="SOCCER")
        self.bad(protected=False)
        self.bad(side="no")
        self.bad(role="BOOSTER")
        self.bad(price_class="B")
        self.bad(vetoes=["V_IN_PLAY"])
        self.bad(schema_version="x")
        r = copy.deepcopy(self.row)
        r["extra"] = 1
        with self.assertRaises(ValueError):
            m.validate_row(r)


class OutputPath(unittest.TestCase):
    def test_refuses_outside_reports(self):
        with self.assertRaises(ValueError):
            m.safe_out_path("/tmp/cla324_out.jsonl")

    def test_accepts_inside_reports(self):
        self.assertTrue(m.safe_out_path(os.path.join(HERE, "x.jsonl")).endswith("x.jsonl"))


if __name__ == "__main__":
    unittest.main()
