"""Unit tests for nhl_shot_conversion.py (CLA-239).

NOT EXECUTED in the research worker session (python3 is refused there). The
expected_* files in tests/ are outputs of the jq stage programs, which did run;
tests/assertions_result.json records 46 of 46 jq assertions passing on them.

Run from this folder:  python3 -m unittest test_nhl_shot_conversion -v
"""
import json
import os
import unittest

import nhl_shot_conversion as m

T = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tests")


def rows(name):
    return m._read([os.path.join(T, name)])


class StageA(unittest.TestCase):
    def setUp(self):
        self.g = m.stage_a(rows("fixture_pbp_game.json")[0])
        self.p = {p["id"]: p for p in self.g["P"]}

    def test_matches_jq_output(self):
        self.assertEqual([self.g], rows("expected_stage_a.jsonl"))

    def test_shot_classes(self):
        # one SOG + one goal, one miss, one opponent block, one teammate block
        self.assertEqual({k: self.p["101"][k] for k in ("s", "m", "b", "tb", "g")},
                         {"s": 2, "m": 1, "b": 1, "tb": 1, "g": 1})

    def test_shootout_excluded_overtime_kept(self):
        self.assertEqual(self.g["so_ev"], 2)
        self.assertEqual(self.p["101"]["g"], 1)      # the shootout goal is not a goal or a SOG
        self.assertEqual(self.p["201"]["s"], 1)      # the overtime shot counts, the shootout attempt does not

    def test_unknown_shooter_and_goalie(self):
        self.assertEqual(self.g["unk"], 1)
        self.assertNotIn("230", self.p)              # goalies are dropped from the skater list

    def test_block_without_reason_is_opponent_block(self):
        self.assertEqual((self.p["202"]["b"], self.p["202"]["tb"]), (1, 0))


class StageB(unittest.TestCase):
    def setUp(self):
        self.out = m.stage_b(rows("fixture_stage_b_inputs.jsonl"))
        self.t = {r["id"]: r for r in self.out if r["tg"] == 1}

    def test_matches_jq_output(self):
        self.assertTrue(m._close(self.out, rows("expected_stage_b.jsonl")))

    def test_hand_computed_features(self):
        f = self.t["11"]["f"]
        self.assertEqual(self.t["11"]["c"], [2, 5, 1, 2, 0])
        self.assertAlmostEqual(f["lb"], (15 * ((200 + 20 * 1.685) / 100) + 5) / 17, places=12)
        self.assertAlmostEqual(f["ah"], (8 * ((360 + 20 * 3.301) / 100) + 8) / 10, places=12)
        b150 = (150 * ((70 + 150 * 0.2205) / 510) + 2) / 158
        m300 = (300 * ((90 + 300 * 0.269) / 660) + 1) / 308
        self.assertAlmostEqual(f["cr"], (1 - b150 - m300) / (1 - 0.2205 - 0.269), places=12)

    def test_opponent_index_uses_opponent_blocks_only(self):
        f = self.t["11"]["f"]
        lb = 12 / 45                                  # 12 opponent blocks of 45 attempts; 2 teammate blocks excluded
        self.assertAlmostEqual(f["Lb"], lb, places=12)
        self.assertAlmostEqual(f["rb"], ((2 + 600 * lb) / (9 + 600)) / lb, places=12)

    def test_no_look_ahead(self):
        self.assertTrue(all(r["gmax"] is None or r["gmax"] < r["d"] for r in self.out))
        self.assertTrue(all(r["last"] is None or r["last"] < r["d"] for r in self.out))

    def test_leak_canary_future_games_change_nothing(self):
        fut = m.stage_b(rows("fixture_stage_b_inputs.jsonl") + rows("fixture_future_games.jsonl"))
        a = sorted((r for r in self.out if r["tg"] == 1), key=lambda r: r["id"])
        b = sorted((r for r in fut if r["tg"] == 1), key=lambda r: r["id"])
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))
        self.assertTrue(m._close(fut, rows("expected_stage_b_future.jsonl")))

    def test_missing_games_and_classes(self):
        self.assertEqual((self.t["11"]["miss_t"], self.t["11"]["miss_o"]), (1, 0))
        self.assertEqual(self.t["31"]["miss_o"], 1)
        self.assertTrue(all(r["tg"] == 2 for r in self.out if r["g"] == "9005"))

    def test_priors(self):
        self.assertEqual(self.t["41"]["f"]["cr"], 1)                       # no history: exactly the position prior
        self.assertAlmostEqual(self.t["41"]["f"]["lb"], 1.685, places=12)
        self.assertAlmostEqual(self.t["99"]["f"]["lb"], (90 + 20 * 1.685) / 60, places=12)


class StageC(unittest.TestCase):
    def setUp(self):
        self.out = m.stage_c(rows("expected_stage_b.jsonl") + rows("fixture_stage_b_inputs.jsonl"))
        self.t = {r["player_id"]: r for r in self.out if r["slate_date"] == "2099-01-07"}

    def test_matches_jq_output(self):
        # Exact: every float in a shadow row is rounded to 4 decimals. Cy Charlie's ceiling
        # sits on the 0.90 boundary (pmf prefix sums to 0.90), so the port must add left to right.
        self.assertEqual(self.out, rows("expected_stage_c.jsonl"))

    def test_every_row_validates(self):
        for r in self.out:
            self.assertEqual(m.validate_player_row(r), [], r["player_id"])

    def test_floor_and_ceiling(self):
        s = self.t["11"]["sog"]
        self.assertEqual(s["yes_floor90"], {"k": 1, "p_ref": 0.91, "p_blend": 0.8948})
        self.assertEqual((s["no_ceil90"]["k"], s["no_ceil90"]["dabble_line"], s["no_ceil90"]["p_ref"]), (6, 5.5, 0.96))
        self.assertIsNone(self.t["41"]["sog"]["yes_floor90"])

    def test_flags_and_status(self):
        self.assertIn("TEAM_CHANGED", self.t["21"]["flags"])
        self.assertIn("NO_PROD_PMF", self.t["99"]["flags"])
        self.assertEqual(self.t["99"]["sog"]["ref"], "twin")
        self.assertNotIn("HICONV_FLOOR", self.t["11"]["flags"])            # cr 1.058 but volume 2.36 < 2.4
        self.assertEqual([self.t[k]["status"] for k in ("41", "31", "11", "99")],
                         ["NO_HISTORY", "THIN_SAMPLE", "OK_STALE", "OK_STALE"])

    def test_flag_thresholds_are_strict(self):
        base = rows("expected_stage_b.jsonl")[-1]
        for cr, lb, want in ((0.986, 3.0, []), (0.9859, 3.0, ["LOWCONV_CEILING"]),
                             (1.030, 3.0, []), (1.0301, 2.4, ["HICONV_FLOOR"]), (1.0301, 2.39, [])):
            b = json.loads(json.dumps(base))
            b["f"].update({"cr": cr, "lb": lb, "rb": 1.0})
            b["miss_t"] = b["miss_o"] = 0
            got = [f for f in m.stage_c([b])[0]["flags"] if f in ("LOWCONV_CEILING", "HICONV_FLOOR")]
            self.assertEqual(got, want, (cr, lb))

    def test_shadow_constants(self):
        for r in self.out:
            self.assertEqual((r["promoted"], r["action"], r["leg_adjust_pp"], r["max_stake_change_usd"]),
                             (False, "NONE", 0.0, 0.0))

    def test_validator_rejects_look_ahead_and_actions(self):
        r = dict(self.t["11"])
        r["feature_max_game_date"] = r["slate_date"]
        self.assertIn("features use a game on or after the slate date", m.validate_player_row(r))
        r = dict(self.t["11"])
        r["action"] = "VETO"
        self.assertIn("shadow rows must not carry an action", m.validate_player_row(r))


class StageD(unittest.TestCase):
    def setUp(self):
        self.out = m.stage_d(rows("expected_stage_c.jsonl") + rows("fixture_legs.jsonl"))
        self.t = {r["player_name"]: r for r in self.out}

    def test_matches_jq_output(self):
        self.assertEqual(self.out, rows("expected_stage_d.jsonl"))

    def test_latest_quote_and_join(self):
        self.assertEqual(len(self.out), 3)
        self.assertEqual(self.t["Al Alpha"]["ask"], 0.94)
        self.assertFalse(self.t["Zed Unknown"]["joined"])
        self.assertEqual(self.t["Zed Unknown"]["conv_class"], "NA")
        self.assertFalse(self.t["Zed Unknown"]["quote_before_tip"])

    def test_legs_never_carry_an_action(self):
        for r in self.out:
            self.assertEqual((r["action"], r["gate_decision_changed"], r["max_stake_change_usd"]), ("NONE", False, 0.0))


class Helpers(unittest.TestCase):
    def test_kalshi_codes_and_keys(self):
        self.assertEqual([m.kalshi_code(c) for c in ("LAK", "NJD", "SJS", "TBL", "COL")], ["LA", "NJ", "SJ", "TB", "COL"])
        self.assertEqual(m.pkey("T.J. O'Brien-Smith"), "tjobriensmith")

    def test_negative_binomial(self):
        pmf = m.nb_pmf(2.5)
        self.assertAlmostEqual(sum(pmf), 1.0, places=9)
        self.assertAlmostEqual(sum(i * p for i, p in enumerate(pmf)), 2.5, places=6)
        self.assertEqual(m.p_ge(pmf, 0), 1)

    def test_r4_rounds_half_away_from_zero(self):
        self.assertEqual(m.r4(0.00005), 0.0001)
        self.assertIsNone(m.r4(None))


if __name__ == "__main__":
    unittest.main()
