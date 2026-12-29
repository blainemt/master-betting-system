"""Unit tests for cla704_inplay_start_anchor.py.

The expected outputs in fixtures704_expected.jsonl were produced by the executed jq program
gate704.jq. These tests assert that the Python port reproduces every field for all 18 cases,
plus a few rule-level checks. Not executed in the CLA-704 session (python3 refused there).
"""
import json
import os
import unittest

import cla704_inplay_start_anchor as g

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    with open(os.path.join(HERE, name)) as f:
        return [json.loads(l) for l in f if l.strip()]


FIX = {x["case"]: x for x in load("fixtures704.jsonl")}
EXP = {x["case"]: x for x in load("fixtures704_expected.jsonl")}


class TestParityWithJq(unittest.TestCase):
    def test_all_cases_match_jq(self):
        self.assertEqual(len(FIX), 18)
        for case, x in FIX.items():
            with self.subTest(case=case):
                out = g.gate704(x)
                exp = EXP[case]
                self.assertEqual(set(out), set(exp))
                for k, v in exp.items():
                    if isinstance(v, float):
                        self.assertAlmostEqual(out[k], v, places=9, msg=k)
                    else:
                        self.assertEqual(out[k], v, msg=k)


class TestRules(unittest.TestCase):
    def run_case(self, case, **over):
        x = dict(FIX[case])
        x.update(over)
        return g.gate704(x)

    def test_fallback_start_blocks_live_ticket(self):
        self.assertEqual(self.run_case("T05_fallback_3h_late_live_block")["reason"], "START_UNVERIFIED")

    def test_fallback_shifted_3h_in_shadow(self):
        o = self.run_case("T18_shadow_fallback_corrected_minus_3h")
        self.assertEqual(o["start_shift_h"], 3.0)
        self.assertTrue(o["in_play"])

    def test_game_commence_overrides_late_stamp(self):
        o = self.run_case("T06_fallback_rescued_by_game_oc_in_play")
        self.assertEqual(o["reason"], "PREGAME_ONLY")
        self.assertTrue(o["start_verified"])

    def test_dabble_pregame_only(self):
        self.assertEqual(self.run_case("T08_hist_min_start_earlier_in_play")["reason"], "PREGAME_ONLY")

    def test_inplay_anchor_floor_and_tag(self):
        o = self.run_case("T10_shadow_inplay_anchor_floor_block")
        self.assertEqual((o["reason"], o["p_floor"], o["chase_c"]), ("BELOW_FLOOR", 0.84, 9))
        self.assertIn("in_play_ask_rose", o["tags"])

    def test_stale_anchor_uses_flat_haircut(self):
        o = self.run_case("T13_shadow_inplay_stale_anchor_flat_haircut_pass")
        self.assertFalse(o["anchor_used"])
        self.assertAlmostEqual(o["p_floor"], 0.945 - 0.04, places=9)

    def test_pregame_ignores_earlier_quote(self):
        o = self.run_case("T15_pregame_riser_no_anchor_used")
        self.assertEqual(o["action"], "PASS")
        self.assertEqual(o["p_floor"], 0.915)
        self.assertIn("pregame_riser_info_only", o["tags"])

    def test_floor_on_mid_not_ask(self):
        self.assertEqual(self.run_case("T16_pregame_below_floor_on_mid")["reason"], "BELOW_FLOOR")

    def test_prot_yes_rule(self):
        self.assertEqual(self.run_case("T02_yes_prop_not_prot_block")["reason"], "YES_PROP_NOT_PROT")
        self.assertEqual(self.run_case("T02_yes_prop_not_prot_block", prot=True)["action"], "PASS")

    def test_scope(self):
        self.assertEqual(self.run_case("T04_soccer_block")["reason"], "SCOPE_SPORT")
        self.assertEqual(self.run_case("T03_ncaab_live_block")["reason"], "SCOPE_NCAAB_LIVE")

    def test_jround_half_away_from_zero(self):
        self.assertEqual(g.jround(2.5), 3.0)
        self.assertEqual(g.jround(-2.5), -3.0)

    def test_trailing_h_default_and_clip(self):
        self.assertEqual(g.trailing_h([], "2026-12-26"), g.H_DEFAULT)
        hist = [{"d": "2026-12-20", "lead": -10, "hit": 0, "a": 0.95}] * 25
        self.assertEqual(g.trailing_h(hist, "2026-12-26"), 0.08)

    def test_shadow_merge_stricter_wins(self):
        out = g.gate704(FIX["T10_shadow_inplay_anchor_floor_block"])
        row = g.to_shadow_row({"tk": "X"}, out, {"action": "PASS", "ticker": "X"})
        self.assertEqual(row["action_combined"], "BLOCK")
        self.assertIn("cla704", row)


if __name__ == "__main__":
    unittest.main()
