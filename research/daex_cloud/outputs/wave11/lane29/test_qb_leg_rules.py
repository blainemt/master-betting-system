import json
import unittest
from pathlib import Path

import qb_leg_rules as q


def ctx(logs=None, **kw):
    return {"SynQB-H|G": q.synthetic_context(q.synthetic_logs(**(logs or {})), **kw)}


def leg(stat, p=0.75, position="QB", **kw):
    return q.synthetic_leg("L", "SynP", "H", "G", stat, p, position=position, **kw)


def vetoes(one_leg, contexts, platform="kalshi"):
    return q.evaluate_leg(one_leg, contexts, platform)["vetoes"]


class RuleModules(unittest.TestCase):
    def test_clean_qb_passes_and_record_matches_schema(self):
        record = q.evaluate_leg(leg("pass_yards"), ctx())
        self.assertEqual(record["decision"], "PASS")
        q.validate_shadow(record)

    def test_cla312_threshold_opponent_adjustment_and_floor(self):
        self.assertIn("CLA312_off_target_high", vetoes(leg("pass_tds"), ctx({"off_target": 9})))
        tough = ctx(opponent={"off_target_allowed": 0.22})
        self.assertIn("CLA312_off_target_high", vetoes(leg("pass_tds"), tough))
        under = leg("pass_tds", side="NO")
        self.assertNotIn("CLA312_off_target_high", vetoes(under, ctx({"off_target": 9})))
        few = ctx({"attempts": 16, "aimed": 16, "catchable": 12, "btt": 1, "twp": 0})  # 96 aimed
        self.assertIn("CLA312_insufficient_sample", vetoes(leg("pass_tds"), few))

    def test_cla313_overthrow_underthrow_and_air_yards(self):
        over = ctx({"deep_over": 2})
        self.assertIn("CLA313_deep_overthrow", vetoes(leg("longest_completion"), over))
        under = ctx({"deep_under": 2, "int_under": 2})
        self.assertIn("CLA313_interception_risk",
                      vetoes(leg("interceptions", side="NO"), under))
        air = ctx({"deep_completed_air": 50})
        self.assertIn("CLA313_air_yards_mismatch", vetoes(leg("longest_completion"), air))

    def test_cla314_shrinkage_and_small_sample(self):
        self.assertAlmostEqual(q.shrink(9, 10, 0.76, 120), (9 + 91.2) / 130)
        # raw 0.909 on 66 throws is pulled below the raw value by the prior
        hot = ctx({"attempts": 11, "aimed": 11, "catchable": 10, "off_target": 1,
                   "btt": 0, "twp": 0})
        record = q.evaluate_leg(leg("receptions", position="WR"), hot)
        self.assertAlmostEqual(record["metrics"]["catchable_shrunk"], (60 + 91.2) / 186, places=4)
        tiny = ctx({"attempts": 9, "aimed": 9, "catchable": 9, "off_target": 0,
                    "btt": 0, "twp": 0})  # 54 aimed
        self.assertIn("CLA314_insufficient_sample",
                      vetoes(leg("receptions", position="WR"), tiny))
        low = ctx({"catchable": 22})
        self.assertIn("CLA314_catchable_low", vetoes(leg("completions"), low))

    def test_cla315_pressure_and_ol_shock_are_direction_aware(self):
        opp = {"pressure_rate": 0.38}
        self.assertNotIn("CLA315_pressure", vetoes(leg("pass_tds"), ctx(opponent=opp)))
        shocked = ctx(opponent=opp, ol={"starters_out": 2, "tackles_out": 1})
        self.assertIn("CLA315_pressure", vetoes(leg("pass_tds"), shocked))
        self.assertNotIn("CLA315_pressure", vetoes(leg("pass_tds", side="NO"), shocked))

    def test_cla316_deep_veto_and_hot_read_boost_is_shadow_only(self):
        bad = ctx({"blitz_epa": -4.0}, opponent={"blitz_rate": 0.36})
        self.assertIn("CLA316_deep_shot_vs_blitz", vetoes(leg("longest_completion"), bad))
        good = ctx(opponent={"blitz_rate": 0.36})
        record = q.evaluate_leg(leg("receptions", position="TE", role="te"), good)
        self.assertIn("CLA316_hot_read", record["flags"])
        self.assertEqual((record["p_model"], record["p_shadow_boosted"]), (0.75, 0.77))

    def test_cla317_rush_boost_volume_cap_and_joint_penalty(self):
        man = ctx({"man_scrambles": 2}, opponent={"man_rate": 0.40})
        self.assertIn("CLA317_rush_boost",
                      q.evaluate_leg(leg("rush_yards"), man)["flags"])
        self.assertIn("CLA317_passing_volume_cap", vetoes(leg("pass_yards"), man))
        qb = leg("rush_yards")
        wr = q.synthetic_leg("W", "SynW", "H", "G", "rec_yards", 0.75)
        self.assertAlmostEqual(q.joint_probability([qb, wr]), 0.75 * 0.75 * 0.95)


class Guards(unittest.TestCase):
    def test_holdout_rejected_for_legs_logs_and_context(self):
        for day in ("2026-12-28", "2027-01-15", "2027-02-25", "2027-09-01"):
            with self.assertRaises(q.HoldoutViolation):
                q.evaluate_leg(leg("pass_tds", game_date=day), ctx())
        bad = ctx()
        bad["SynQB-H|G"]["logs"][0]["date"] = "2026-12-28"
        with self.assertRaises(q.HoldoutViolation):
            q.evaluate_leg(leg("pass_tds"), bad)
        with self.assertRaises(q.HoldoutViolation):
            q.evaluate_leg(leg("pass_tds"), ctx(opponent={"as_of": "2026-12-28"}))
        q.check_date("2026-12-27")

    def test_games_on_or_after_leg_date_are_not_used(self):
        logs = q.synthetic_logs()
        future = dict(logs[-1], date="2026-12-20")
        self.assertEqual(q.rolling(logs + [future], "2026-12-20"), q.rolling(logs, "2026-12-20"))

    def test_non_core_sports_rejected(self):
        for sport in ("SOCCER", "TENNIS", "UFC", "WNBA"):
            with self.assertRaises(q.SportRejected):
                q.evaluate_leg(leg("pass_tds", sport=sport), ctx())

    def test_prot_mandatory_on_yes_props_only(self):
        self.assertIn("PROT_missing", vetoes(leg("pass_tds", market="SYN-x"), ctx()))
        self.assertNotIn("PROT_missing",
                         vetoes(leg("pass_tds", market="SYN-x", side="NO"), ctx()))

    def test_missing_context_fails_closed(self):
        self.assertIn("missing_qb_context", vetoes(leg("pass_tds"), {}))


class Slips(unittest.TestCase):
    def setUp(self):
        self.pool, self.contexts = q.synthetic_pool()

    def test_every_ladder_reaches_its_fair_multiple(self):
        for ladder in q.LADDERS:
            combo = q.route_kalshi(self.pool, ladder, 5.0, self.contexts, {})
            self.assertGreaterEqual(combo["fair_multiple"], ladder)
            self.assertEqual(q.validate_kalshi(combo, self.contexts), [])

    def test_protected_picks_and_dollar_stakes_enforced(self):
        combo = q.route_kalshi(self.pool, 100, 5.0, self.contexts, {})
        off = dict(combo, protected_picks=False)
        self.assertIn("protected_picks_disabled", q.validate_kalshi(off, self.contexts))
        for broken in (dict(combo, units=1), dict(combo, stake_usd=True),
                       dict(combo, stake_usd=0)):
            with self.assertRaises(q.RuleError):
                q.validate_kalshi(broken, self.contexts)

    def test_exposure_cap_switches_player_and_keeps_ladder(self):
        other_rung = dict(self.pool[0], leg_id="Q00-alt", p_model=0.95)
        ledger = {"SynQB-H00": 22.0}
        combo = q.route_kalshi(self.pool + [other_rung], 250, 5.0, self.contexts, ledger)
        self.assertNotIn("SynQB-H00", [x["player"] for x in combo["legs"]])
        self.assertEqual(combo["ladder"], 250)
        self.assertEqual(combo["substitutions"][0]["capped_player"], "SynQB-H00")
        self.assertNotEqual(combo["substitutions"][0]["replacement_player"], "SynQB-H00")
        self.assertEqual(ledger["SynQB-H00"], 22.0)

    def test_infeasible_places_nothing_and_leaves_ledger(self):
        ledger = {}
        with self.assertRaises(q.ComboInfeasible):
            q.route_kalshi(self.pool[:8], 1000, 5.0, self.contexts, ledger)
        self.assertEqual(ledger, {})

    def test_dabble_requires_exactly_16(self):
        slip = q.build_dabble(self.pool, 5.0, self.contexts)
        self.assertEqual(len(slip["legs"]), 16)
        for n in (15, 17):
            legs = sorted(self.pool, key=lambda x: -x["p_model"])[:n]
            errors = q.validate_dabble(dict(slip, legs=legs), self.contexts)
            self.assertIn("dabble_requires_exactly_16_legs", errors)
        with self.assertRaises(q.ComboInfeasible):
            q.build_dabble(self.pool[:15], 5.0, self.contexts)

    def test_dabble_independence(self):
        qb = leg("pass_yards")
        same = q.synthetic_leg("W", "SynW", "H", "G", "rec_yards", 0.75)
        rival = q.synthetic_leg("O", "SynO", "A", "G", "pass_yards", 0.75, position="QB")
        self.assertEqual(q.dabble_conflict(qb, same), "qb_receiver_stack")
        self.assertEqual(q.dabble_conflict(qb, rival), "opposing_qb_passing")
        self.assertEqual(q.dabble_conflict(leg("rush_yards"), same), "qb_rush_with_receiver")


class Outputs(unittest.TestCase):
    def test_worked_examples_file_matches_engine(self):
        path = Path(q.__file__).with_name("worked_examples.json")
        saved = json.loads(path.read_text())
        self.assertEqual(saved, json.loads(json.dumps(q.build_worked_examples())))
        self.assertEqual([x["ladder"] for x in saved["kalshi"]],
                         ["100x", "250x", "500x", "1000x"])
        for entry in saved["kalshi"]:
            self.assertTrue(entry["veto"] and entry["substitute"]["swaps"])
        for record in saved["shadow_records"]:
            q.validate_shadow(record)

    def test_scoring_and_sample_size(self):
        result = q.score([(0.75, 1), (0.75, 1), (0.75, 1), (0.75, 0)])
        self.assertAlmostEqual(result["brier"], 0.1875)
        self.assertAlmostEqual(result["ece"], 0.0)
        self.assertEqual(q.n_per_arm(0.74, 0.69), 1276)


if __name__ == "__main__":
    unittest.main()
