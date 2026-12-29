"""Unit tests for cla334_sog_leg_rules.py.

NOT EXECUTED (python3 is refused in the worker session, 2026-12-27). The expected files under
tests/ are jq outputs, so a failure here means the port is wrong, not the stage.
Run from this folder:  python3 -m unittest test_cla334_sog_leg_rules -v
"""
import os
import unittest

import cla334_sog_leg_rules as m

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "tests")
REPORTS = os.path.dirname(HERE)


def rd(name):
    return m.read_jsonl(os.path.join(T, name))


def by_id(rows):
    return {r["player_id"]: r for r in rows}


class RuleStageOriginal(unittest.TestCase):
    def setUp(self):
        self.got = m.rule_rows(rd("fixture_shadow_players.jsonl"), fixed=False)

    def test_parity_with_jq(self):
        self.assertTrue(m.same(self.got, rd("expected_stage_r.jsonl")))

    def test_row_count_and_drops(self):
        self.assertEqual(len(self.got), 15)
        ids = [r["player_id"] for r in self.got]
        for dropped in ("9006", "9008", "9014"):       # no production pmf, p_min 0.84, null blend
            self.assertNotIn(dropped, ids)

    def test_thresholds_are_inclusive(self):
        r = [x for x in self.got if x["player_id"] == "9002"][0]
        self.assertEqual((r["tier"], r["conv_class"], r["reasons"]), ("CORE", "MID", []))

    def test_known_defects_are_reproduced(self):
        ids = [r["player_id"] for r in self.got]
        self.assertEqual(ids.count("9012"), 2)                      # duplicate player kept twice
        self.assertIn("9018", ids)                                  # rungs[0] read without checking k
        watch_p = [x for x in self.got if x["player_id"] == "9004"][0]
        self.assertEqual((watch_p["game_rank"], watch_p["cap_ok"]), (4, False))   # game cap counts capped legs
        nullf = [x for x in self.got if x["player_id"] == "9017"][0]
        self.assertEqual(nullf["reasons"], ["ATT_PG_LT_5_5", "CONV_LO"])

    def test_empty_slate(self):
        self.assertEqual(m.rule_rows([], fixed=False), [])
        self.assertEqual(m.rule_rows([{"row_type": "other"}], fixed=False), [])


class RuleStageFixed(unittest.TestCase):
    def setUp(self):
        self.got = m.rule_rows(rd("fixture_shadow_players.jsonl"), fixed=True)
        self.d = by_id(self.got)

    def test_parity_with_jq(self):
        self.assertTrue(m.same(self.got, rd("expected_stage_r_fixed.jsonl")))

    def test_dedupe_keeps_lowest_p_min(self):
        self.assertEqual(len(self.got), 14)
        self.assertEqual([r["player_id"] for r in self.got].count("9012"), 1)
        self.assertEqual(self.d["9012"]["p_min"], 0.94)

    def test_tie_broken_by_player_id(self):
        self.assertEqual((self.d["9012"]["team_rank"], self.d["9013"]["team_rank"]), (1, 2))

    def test_game_cap_counts_only_team_cap_passers(self):
        self.assertEqual(self.d["9002"]["game_rank_capped"], None)
        self.assertFalse(self.d["9002"]["cap_ok"])
        self.assertEqual((self.d["9004"]["game_rank_capped"], self.d["9004"]["cap_ok"]), (3, True))
        self.assertEqual((self.d["9005"]["game_rank_capped"], self.d["9005"]["cap_ok"]), (4, False))

    def test_tiers(self):
        want = {"9001": "CORE", "9002": "CORE", "9003": "CORE", "9004": "WATCH", "9005": "WATCH",
                "9007": "BELOW_BAR", "9009": "HOLD", "9010": "HOLD", "9011": "HOLD", "9012": "CORE",
                "9013": "CORE", "9014": "HOLD", "9015": "HOLD", "9017": "WATCH"}
        self.assertEqual({k: v["tier"] for k, v in self.d.items()}, want)

    def test_reasons(self):
        self.assertEqual(self.d["9005"]["reasons"], ["P_MIN_LT_093", "ATT_PG_LT_5_5", "CONV_LO"])
        self.assertEqual(self.d["9014"]["reasons"], ["P_BLEND_MISSING"])
        self.assertEqual(self.d["9017"]["reasons"], ["ATT_PG_MISSING", "CONV_MISSING"])
        self.assertEqual(self.d["9011"]["reasons"], ["FORECAST_NOT_PREGAME"])
        self.assertEqual(self.d["9015"]["reasons"], ["STALE_OR_RETURNING"])

    def test_rung_two_first_is_dropped(self):
        self.assertNotIn("9018", self.d)

    def test_shadow_invariants(self):
        for r in self.got:
            self.assertEqual((r["action"], r["promoted"], r["gate_decision_changed"]), ("NONE", False, False))
            self.assertEqual((r["leg_adjust_pp"], r["max_stake_change_usd"], r["result"]), (0, 0, None))
            self.assertEqual((r["market"], r["side"], r["rung"]), (m.SOG, "yes", 1))

    def test_empty_slate(self):
        self.assertEqual(m.rule_rows([], fixed=True), [])


class RealSlateParity(unittest.TestCase):
    SRC = os.path.join(REPORTS, "CLA-239_scripts", "shadow_nhl01_2026-12-27.jsonl")

    def test_original_matches_stored_shadow(self):
        want_path = os.path.join(HERE, "shadow_rules_2026-12-27.jsonl")
        if not (os.path.exists(self.SRC) and os.path.exists(want_path)):
            self.skipTest("real slate files not present")
        got = m.rule_rows(m.read_jsonl(self.SRC), fixed=False)
        self.assertEqual(len(got), 48)
        self.assertTrue(m.same(got, m.read_jsonl(want_path)))

    def test_fixed_matches_stored_shadow(self):
        want_path = os.path.join(HERE, "shadow_rules_2026-12-27_fixed.jsonl")
        if not (os.path.exists(self.SRC) and os.path.exists(want_path)):
            self.skipTest("real slate files not present")
        got = m.rule_rows(m.read_jsonl(self.SRC), fixed=True)
        self.assertTrue(m.same(got, m.read_jsonl(want_path)))
        tiers = {}
        for r in got:
            tiers[r["tier"]] = tiers.get(r["tier"], 0) + 1
        self.assertEqual(tiers, {"BELOW_BAR": 31, "CORE": 6, "HOLD": 1, "WATCH": 10})
        self.assertEqual(sum(1 for r in got if r["cap_ok"]), 14)


class PostMortem(unittest.TestCase):
    def test_parity_with_jq(self):
        got = [m.pm_classify(r) for r in rd("fixture_pm.jsonl")]
        self.assertTrue(m.same(got, rd("expected_pm.jsonl")))

    def test_classes(self):
        got = {r["id"]: m.pm_classify(r) for r in rd("fixture_pm.jsonl")}
        want = {"pm01": "HIT", "pm02": "HIT", "pm03": "MISS_VOLUME", "pm04": "MISS_CONV_BLOCKED",
                "pm05": "MISS_CONV_MISSED", "pm06": "MISS_CONV_MIXED", "pm07": "MISS_VOLUME",
                "pm08": "MISS_CONV_MIXED", "pm09": "MISS_CONV_BLOCKED", "pm10": "MISS_CONV_MISSED"}
        self.assertEqual({k: v["pm_class"] for k, v in got.items()}, want)
        self.assertIsNone(got["pm05"]["toi_short"])
        self.assertTrue(got["pm02"]["toi_short"])
        self.assertTrue(got["pm09"]["pbp_sog_gt_box"])

    def test_real_table_counts(self):
        path = os.path.join(HERE, "floor_legs.jsonl")
        if not os.path.exists(path):
            self.skipTest("floor_legs.jsonl not present")
        counts = {}
        for r in m.read_jsonl(path):
            c = m.pm_classify(r)["pm_class"]
            counts[c] = counts.get(c, 0) + 1
        self.assertEqual(counts, {"HIT": 893, "MISS_VOLUME": 7, "MISS_CONV_BLOCKED": 9,
                                  "MISS_CONV_MISSED": 16, "MISS_CONV_MIXED": 36})


class TicketLint(unittest.TestCase):
    def setUp(self):
        rows = rd("expected_stage_r_fixed.jsonl") + rd("fixture_rule_rows_extra.jsonl") + rd("fixture_tickets.jsonl")
        self.got = m.ticket_lint(rows)
        self.d = {r["ticket_id"]: r for r in self.got}

    def test_parity_with_jq(self):
        self.assertTrue(m.same(self.got, rd("expected_tickets.jsonl")))

    def test_one_violation_per_fixture(self):
        want = {"T01_clean_kalshi": [], "T02_clean_dabble": [], "T03_same_player": ["SAME_PLAYER_STACK"],
                "T04_rung2": ["SOG_RUNG_GT_1"], "T05_not_in_rules": ["SOG_NOT_IN_RULES"],
                "T06_team_cap": ["SOG_TEAM_CAP"], "T07_game_cap": ["SOG_GAME_CAP"],
                "T08a_two_watch_100x": ["SOG_WATCH_CAP"], "T08b_watch_on_250x": ["SOG_WATCH_CAP"],
                "T08c_one_watch_100x_ok": [], "T09a_count_kalshi": ["SOG_COUNT_CAP"],
                "T09b_count_dabble": ["SOG_COUNT_CAP"], "T10_dabble_15": ["DABBLE_NOT_16"],
                "T11_sog_no_kalshi": ["SOG_NO_ON_KALSHI"], "T12_empty": []}
        self.assertEqual({k: v["violations"] for k, v in self.d.items()}, want)
        for r in self.got:
            self.assertEqual(r["verdict"], "FLAG" if r["violations"] else "PASS")

    def test_block_numbers(self):
        self.assertAlmostEqual(self.d["T01_clean_kalshi"]["sog_block_hit"], 0.9526, places=9)
        self.assertAlmostEqual(self.d["T01_clean_kalshi"]["sog_expected_misses"], 0.048, places=9)
        self.assertAlmostEqual(self.d["T05_not_in_rules"]["sog_block_hit"], 0.729, places=9)
        self.assertAlmostEqual(self.d["T05_not_in_rules"]["sog_expected_misses"], 0.3, places=9)
        self.assertEqual((self.d["T12_empty"]["sog_block_hit"], self.d["T12_empty"]["sog_expected_misses"]), (1, 0))

    def test_never_changes_a_bet(self):
        for r in self.got:
            self.assertEqual((r["action"], r["gate_decision_changed"], r["max_stake_change_usd"]), ("NONE", False, 0))


if __name__ == "__main__":
    unittest.main()
