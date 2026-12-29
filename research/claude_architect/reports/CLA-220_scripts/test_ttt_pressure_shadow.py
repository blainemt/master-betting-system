#!/usr/bin/env python3
"""Unit tests for ttt_pressure_shadow.py (CLA-220).

NOT EXECUTED in the CLA-220 runner (python3 was refused). The same 17 fixture
assertions were executed there against the jq pipeline (tests/assertions.jq,
17 of 17 passed); this file re-states them for the Python port and adds parity
checks against the jq goldens.

Run from the repository root:
    python3 -m unittest research/claude_architect/reports/CLA-220_scripts/test_ttt_pressure_shadow.py
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True

import ttt_pressure_shadow as tp  # noqa: E402

T = os.path.join(HERE, "tests")


def jsonl(path):
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def near(a, b, tol=0.002):
    return abs(a - b) < tol


class StageBWindows(unittest.TestCase):
    """Fixture: tests/fixture_stage_a.json. Expected values derived by hand."""

    @classmethod
    def setUpClass(cls):
        with open(os.path.join(T, "fixture_stage_a.json"), encoding="utf-8") as fh:
            a = json.load(fh)
        cls.rows = {r["g"] + "|" + r["off"]: r for r in tp.build_windows(a, "2026-11-10T00:00:00Z")}
        cls.golden = {r["g"] + "|" + r["off"]: r for r in jsonl(os.path.join(T, "out_stage_b.jsonl"))}

    def test_b1_qb_window_strictly_prior_min15_last8(self):
        # The same-game row (60 attempts) and the 10-attempt game must both be excluded.
        w = self.rows["2026_10_AAA_DDD|AAA"]["W"]
        self.assertEqual([w["qn"], w["qatt"], w["qsk"], w["qcar"], w["qpay"]], [8, 240, 16, 24, 1920])

    def test_b2_offence_last8_excludes_old_outlier(self):
        # Week 1 opponent made 50 QB hits; it is the ninth-most-recent game and must drop out.
        w = self.rows["2026_10_AAA_DDD|AAA"]["W"]
        self.assertEqual([w["on"], w["oatt"], w["osk"], w["oqha"]], [8, 240, 16, 40])

    def test_b3_defence_season_bound_and_same_game_excluded(self):
        # The 2024 game (two seasons back) and the game being predicted must not count.
        w = self.rows["2026_10_AAA_DDD|AAA"]["W"]
        self.assertEqual([w["dn"], w["datt"], w["dsk"], w["dqha"]], [4, 131, 14, 27])

    def test_b4_thin_qb_two_season_bound(self):
        w = self.rows["2026_10_AAA_DDD|DDD"]["W"]
        self.assertEqual([w["qn"], w["qatt"]], [4, 80])

    def test_b5_missing_game_sets_gap(self):
        r = self.rows["2026_10_AAA_DDD|AAA"]
        self.assertTrue(r["gap"])
        self.assertEqual(r["missing"], ["2026_09_DDD_XXX"])

    def test_b6_blank_starter_is_null(self):
        r = self.rows["2026_10_EEE_FFF|EEE"]
        self.assertIsNone(r["qid"])
        self.assertEqual([r["W"]["qn"], r["W"]["on"]], [0, 0])

    def test_b7_defence_window_last8(self):
        w = self.rows["2026_10_AAA_DDD|DDD"]["W"]
        self.assertEqual([w["dn"], w["datt"], w["dsk"], w["dqha"]], [8, 200, 8, 24])

    def test_b8_kickoff_utc_est(self):
        self.assertEqual(self.rows["2026_10_AAA_DDD|AAA"]["kick_utc"], "2026-11-15T18:00:00Z")

    def test_b9_kicked_off_flag(self):
        self.assertTrue(self.rows["2026_09_DDD_XXX|DDD"]["played"])
        self.assertFalse(self.rows["2026_10_AAA_DDD|AAA"]["played"])

    def test_b_parity_with_jq_golden(self):
        self.assertEqual(set(self.rows), set(self.golden))
        for k, g in self.golden.items():
            r = self.rows[k]
            for f in ("W", "gap", "missing", "qid", "qnm", "kick_utc", "played", "asof", "t", "home"):
                self.assertEqual(r[f], g[f], "%s %s" % (k, f))


class StageCShadow(unittest.TestCase):
    """Fixture: tests/fixture_windows.jsonl. Expected values derived by hand."""

    @classmethod
    def setUpClass(cls):
        cls.rows = {x["g"]: tp.shadow_row(x) for x in jsonl(os.path.join(T, "fixture_windows.jsonl"))}
        cls.golden = {r["game_id"]: r for r in jsonl(os.path.join(T, "out_stage_c.jsonl"))}

    def test_c1_sack_prone(self):
        r = self.rows["T1_SACK_PRONE"]
        self.assertTrue(near(r["features"]["qsk_z"], 2.2363))
        self.assertTrue(near(r["features"]["hold_z"], 0.6639))
        self.assertTrue(near(r["features"]["def_qbhit_z"], -0.4154))
        self.assertEqual(r["sack_under_tag"], "RISK")
        self.assertEqual(r["tags"], ["OPP_QB_SACK_RISK"])
        self.assertTrue(near(r["sack_under_lo_delta"], -0.2729))
        self.assertEqual(r["status"], "OK")

    def test_c2_quick_clean(self):
        r = self.rows["T2_QUICK_CLEAN"]
        self.assertTrue(near(r["features"]["qsk_z"], -1.9320))
        self.assertTrue(near(r["features"]["hold_z"], -1.9789))
        self.assertEqual(r["sack_under_tag"], "CLEAN")
        self.assertEqual(r["tags"], ["OPP_QB_QUICK_CLEAN"])
        self.assertTrue(near(r["sack_under_lo_delta"], 0.3353))

    def test_c3_slow_vs_heat(self):
        r = self.rows["T3_SLOW_VS_HEAT"]
        self.assertTrue(near(r["features"]["hold_z"], 2.1435))
        self.assertTrue(near(r["features"]["def_qbhit_z"], 2.2660))
        self.assertEqual(r["tags"], ["OPP_QB_SACK_RISK", "QB_SLOW_HOLD_CEIL", "SLOW_VS_HEAT"])
        self.assertTrue(near(r["features"]["hxd"], 4.8572))

    def test_c4_five_games_no_history(self):
        r = self.rows["T4_FIVE_GAMES"]
        self.assertEqual(r["status"], "NO_QB_HISTORY")
        self.assertEqual(r["sack_under_tag"], "UNKNOWN")
        self.assertIsNone(r["sack_under_lo_delta"])
        self.assertNotIn("hold_z", r["features"])
        self.assertEqual(r["tags"], ["NO_QB_HISTORY"])

    def test_c5_thin_defence_stale(self):
        r = self.rows["T5_THIN_DEFENCE"]
        self.assertEqual(r["status"], "STALE_INPUTS")
        self.assertNotIn("def_qbhit_z", r["features"])
        self.assertNotIn("hxd", r["features"])
        self.assertEqual(r["tags"], ["THIN_DEFENCE_HISTORY", "STALE_INPUTS",
                                     "OPP_QB_SACK_RISK", "QB_SLOW_HOLD_CEIL"])

    def test_c6_never_promoted(self):
        self.assertFalse(tp.PROMOTED)
        for r in self.rows.values():
            self.assertIs(r["promoted"], False)
            self.assertIs(r["decision_used"], False)

    def test_c7_delta_within_clip(self):
        for r in self.rows.values():
            d = r["sack_under_lo_delta"]
            if d is not None:
                self.assertTrue(-0.5 <= d <= 0.5)

    def test_c8_no_event_id_gives_null_context_key(self):
        for r in self.rows.values():
            self.assertIsNone(r["context_key"])

    def test_c_parity_with_jq_golden(self):
        self.assertEqual(set(self.rows), set(self.golden))
        for k, g in self.golden.items():
            r = self.rows[k]
            for f in ("status", "tags", "sack_under_tag", "windows", "stale_inputs", "kalshi_teams"):
                self.assertEqual(r[f], g[f], "%s %s" % (k, f))
            self.assertEqual(set(r["features"]), set(g["features"]), k)
            for name, v in g["features"].items():
                self.assertAlmostEqual(r["features"][name], v, places=4, msg="%s %s" % (k, name))
            if g["sack_under_lo_delta"] is None:
                self.assertIsNone(r["sack_under_lo_delta"])
            else:
                self.assertAlmostEqual(r["sack_under_lo_delta"], g["sack_under_lo_delta"], places=4)


class Helpers(unittest.TestCase):
    def test_r4_rounds_half_away_from_zero(self):
        self.assertEqual(tp.r4(0.00005), 0.0001)
        self.assertEqual(tp.r4(-0.00005), -0.0001)
        self.assertEqual(tp.r4(1.23454), 1.2345)

    def test_kickoff_daylight_and_standard_time(self):
        self.assertEqual(tp._iso(tp.kickoff_utc("2026-09-13", "13:00")), "2026-09-13T17:00:00Z")
        self.assertEqual(tp._iso(tp.kickoff_utc("2026-12-27", "13:00")), "2026-12-27T18:00:00Z")
        self.assertEqual(tp._iso(tp.kickoff_utc("2026-12-27", "20:20")), "2026-12-28T01:20:00Z")

    def test_apply_lo_delta(self):
        # logit(0.96) = 3.1781; minus 0.2384 gives 0.9498
        self.assertTrue(near(tp.apply_lo_delta(0.96, -0.2384), 0.9498, 0.0005))
        self.assertEqual(tp.apply_lo_delta(0.96, None), 0.96)

    def test_usable_requires_ok_and_not_kicked_off(self):
        self.assertTrue(tp.usable({"kicked_off": False, "status": "OK"}))
        self.assertFalse(tp.usable({"kicked_off": True, "status": "OK"}))
        self.assertFalse(tp.usable({"kicked_off": False, "status": "STALE_INPUTS"}))


class FullSeasonParity(unittest.TestCase):
    """Rebuild every 2026 row from the raw CSVs and compare with the jq output (544 rows)."""

    GAMES = os.path.join(REPO, "data/_guardian_backfill/2026-12-26/nfl/nfl_games.csv")
    WEEKLY = [os.path.join(REPO, "data/raw/nfl_week_2025.csv"),
              os.path.join(REPO, "data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv")]
    GOLDEN = os.path.join(HERE, "shadow_offence_2026.jsonl")

    def test_parity(self):
        if not all(os.path.exists(p) for p in [self.GAMES, self.GOLDEN] + self.WEEKLY):
            self.skipTest("raw CSVs or golden file not present")
        rows = {r["game_id"] + "|" + r["offence"]: r
                for r in tp.build(self.GAMES, self.WEEKLY, 2026, "2026-12-27T13:45:00Z")}
        golden = {r["game_id"] + "|" + r["offence"]: r for r in jsonl(self.GOLDEN)}
        self.assertEqual(len(rows), 544)
        self.assertEqual(set(rows), set(golden))
        for k, g in golden.items():
            r = rows[k]
            for f in ("status", "tags", "sack_under_tag", "windows", "kicked_off", "kickoff_utc",
                      "starter_qb_id", "feature_asof_t", "stale_inputs", "missing_games",
                      "context_key", "kalshi_teams"):
                self.assertEqual(r[f], g[f], "%s %s" % (k, f))
            for name, v in g["features"].items():
                self.assertAlmostEqual(r["features"][name], v, places=4, msg="%s %s" % (k, name))


if __name__ == "__main__":
    unittest.main()
