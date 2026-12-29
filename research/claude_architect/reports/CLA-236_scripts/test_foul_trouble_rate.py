#!/usr/bin/env python3
"""Unit tests for foul_trouble_rate.py (CLA-236).

STATUS: NOT EXECUTED in the worker session (Python is refused there).
Run from this folder:  python3 -m unittest test_foul_trouble_rate -v

Every expected value below was produced by the jq programs that did run
(tests/out_stage_*.jsonl) or worked out by hand from the fixture
(tests/fixture_summary.json); the same 40 checks passed against the jq outputs
(tests/assertions.jq).
"""
import json
import os
import unittest

import foul_trouble_rate as ftr

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "tests")


def load(name):
    return ftr.read_jsonl(os.path.join(T, name))


def load_json(name):
    with open(os.path.join(T, name)) as fh:
        return json.load(fh)


def by(rows, key, value):
    hit = [r for r in rows if r.get(key) == value]
    assert len(hit) == 1, (key, value, len(hit))
    return hit[0]


class TestHelpers(unittest.TestCase):
    def test_clock_and_elapsed(self):
        self.assertEqual(ftr.clock_sec("8:00"), 480)
        self.assertAlmostEqual(ftr.clock_sec("45.2"), 45.2)
        self.assertEqual(ftr.clock_sec(None), 0)
        self.assertEqual(ftr.elapsed(1, 480), 240)
        self.assertEqual(ftr.elapsed(1, 0), 720)          # end of Q1
        self.assertEqual(ftr.elapsed(2, 700), 740)
        self.assertAlmostEqual(ftr.elapsed(5, 45.2), 3134.8)
        self.assertEqual(ftr.elapsed(6, 300), 3180)       # start of second overtime

    def test_personal_foul_types(self):
        for t in ("Personal Foul", "Shooting Foul", "Offensive Foul", "Loose Ball Foul", "Personal Take Foul",
                  "Transition Take Foul", "Away from Play Foul", "Clear Path Foul", "Flagrant Foul Type 1",
                  "Flagrant Foul Type 2", "Double Personal Foul"):
            self.assertTrue(ftr.is_personal_foul(t), t)
        for t in ("Offensive Foul Turnover", "Technical Foul", "Double Technical Foul", "Hanging Technical Foul",
                  "Defensive 3-Seconds Technical", "Flopping Technical", "Free Throw - Technical", "Substitution"):
            self.assertFalse(ftr.is_personal_foul(t), t)

    def test_event_definition(self):
        self.assertTrue(ftr.is_ft_event([2, 0, 0, 0, 0]))
        self.assertTrue(ftr.is_ft_event([1, 2, 0, 0, 0]))
        self.assertTrue(ftr.is_ft_event([0, 3, 0, 0, 0]))
        self.assertFalse(ftr.is_ft_event([1, 1, 3, 1, 0]))
        self.assertFalse(ftr.is_ft_event([0, 2, 4, 0, 0]))

    def test_r4_rounds_half_away_from_zero(self):
        self.assertEqual(ftr.r4(0.03125), 0.0313)          # 312.5 exactly; banker's rounding would give 0.0312
        self.assertEqual(ftr.r4(-0.03125), -0.0313)
        self.assertEqual(ftr.r4(0.09375), 0.0938)          # 937.5 exactly
        self.assertEqual(ftr.r4(0.12345), 0.1235)          # jq gives 1235 for 0.12345 * 10000 | round
        self.assertEqual(ftr.r4(0.27020833333333333), 0.2702)
        self.assertIsNone(ftr.r4(None))

    def test_slate_and_name_key(self):
        self.assertEqual(ftr.slate_of("2026-11-01T00:00Z"), "2026-10-31")
        self.assertEqual(ftr.slate_of("2026-12-27T20:30Z"), "2026-12-27")
        self.assertEqual(ftr.name_key("Tag O'One Jr."), "tagoonejr")
        self.assertEqual(ftr.name_key("Karl-Anthony Towns"), "karlanthonytowns")

    def test_live_label(self):
        self.assertEqual(ftr.live_foul_state([2, 0, 0, 0, 0], 1), "TWO_IN_Q1")
        self.assertEqual(ftr.live_foul_state([1, 2, 0, 0, 0], 2), "THREE_BY_HALF")
        self.assertEqual(ftr.live_foul_state([2, 2, 0, 0, 0], 2), "FOUR_BY_HALF")
        self.assertEqual(ftr.live_foul_state([1, 1, 2, 0, 0], 3), "FOUR_BY_Q3")
        self.assertEqual(ftr.live_foul_state([1, 1, 2, 1, 0], 4), "FIVE_FOULS")
        self.assertEqual(ftr.live_foul_state([1, 0, 0, 0, 0], 2), "NONE")


class TestStageA(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = ftr.stage_a(load_json("fixture_summary.json"))

    def test_matches_jq_output(self):
        got = self.rows + ftr.stage_a(load_json("fixture_summary_live.json"))
        self.assertTrue(ftr.same(got, load("out_stage_a.jsonl")))

    def test_row_selection(self):
        self.assertEqual([r["id"] for r in self.rows], ["a1", "a2", "a3", "a4", "b1", "b2", "b3", "b4"])
        self.assertEqual(ftr.stage_a(load_json("fixture_summary_live.json")), [])   # game not completed

    def test_two_in_first_quarter(self):
        r = by(self.rows, "id", "a1")
        self.assertEqual(r["q"], [2, 0, 0, 0, 0])
        self.assertEqual((r["tb"], r["sot"], r["o120"], r["bsec"]), (420, 450, True, 630))
        self.assertTrue(r["ev"]["q1"] and r["ev"]["f"])

    def test_foul_at_the_quarter_horn_is_first_quarter(self):
        r = by(self.rows, "id", "b2")
        self.assertEqual((r["tb"], r["sot"], r["o120"], r["bsec"]), (720, 740, True, 700))
        self.assertEqual(r["q"], [2, 0, 1, 0, 0])            # clear-path counts, defensive three seconds does not

    def test_third_foul_before_half_without_substitution(self):
        r = by(self.rows, "id", "a2")
        self.assertEqual(r["q"], [1, 2, 0, 0, 0])            # turnover duplicate and both technicals excluded
        self.assertEqual((r["tb"], r["sot"], r["o120"], r["bsec"]), (1320, None, False, None))
        self.assertTrue(r["ev"]["h1"] and not r["ev"]["q1"])

    def test_late_fouls_are_not_the_event(self):
        r = by(self.rows, "id", "a3")
        self.assertEqual(r["q"], [0, 1, 3, 2, 0])
        self.assertTrue(r["ev"]["q3"] and r["ev"]["p5"] and r["ev"]["fo"])
        self.assertFalse(r["ev"]["f"])
        self.assertIsNone(r["tb"])
        self.assertIsNone(r["o120"])

    def test_overtime_and_box_mismatch(self):
        r = by(self.rows, "id", "a4")
        self.assertEqual(r["q"], [0, 0, 0, 0, 1])
        self.assertFalse(r["hq"])                            # box says 2, play-by-play found 1
        self.assertTrue(r["ot"])

    def test_double_personal_credits_both(self):
        self.assertEqual(by(self.rows, "id", "b1")["q"], [1, 0, 0, 1, 0])
        self.assertEqual(by(self.rows, "id", "b3")["q"], [0, 0, 0, 0, 0])   # double technical excluded

    def test_half_production(self):
        self.assertEqual(by(self.rows, "id", "a1")["h"], {"p": [2, 0], "r": [1, 0], "a": [0, 0]})
        self.assertEqual(by(self.rows, "id", "a2")["h"], {"p": [1, 0], "r": [0, 0], "a": [1, 0]})
        self.assertEqual(by(self.rows, "id", "b3")["h"]["p"], [0, 3])
        self.assertEqual(by(self.rows, "id", "b2")["h"]["r"], [0, 1])


class TestStageB(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows = load("fixture_stage_a_rows.jsonl") + load("fixture_targets.jsonl") + load("fixture_prior.jsonl")
        cls.out = ftr.stage_b(rows)
        cls.idx = {ftr._bkey(r): r for r in cls.out}
        cls.want = load("out_stage_b.jsonl")

    def test_matches_jq_output(self):
        self.assertEqual(len(self.out), 728 + 9)
        for w in self.want:
            self.assertIn(ftr._bkey(w), self.idx)
            self.assertTrue(ftr.same(self.idx[ftr._bkey(w)], w), ftr._bkey(w))

    def test_prior_season_shrinkage(self):
        a = self.idx[(1, "F9000", "A00")]["a"]
        self.assertAlmostEqual(a["p0"], (12 + 20 * 0.0910) / 80, places=12)
        self.assertAlmostEqual(a["ftr"], 9.7275 / 36, places=12)
        self.assertEqual((a["n"], a["nft"]), (26, 8))

    def test_player_without_history(self):
        a = self.idx[(1, "F9000", "Z99")]["a"]
        self.assertEqual(a["n"], 0)
        self.assertIsNone(a["b10"])
        self.assertAlmostEqual(a["ftr"], 0.0910, places=12)
        self.assertIsNone(a["ldt"])

    def test_target_at_a_game_tip_sees_what_the_game_row_saw(self):
        tgt = self.idx[(1, "F1020", "A01")]
        hist = self.idx[(0, "F1020", "A01")]
        for k in ("a", "T", "O"):
            self.assertTrue(ftr.same(tgt[k], hist[k]), k)

    def test_targets_do_not_enter_history(self):
        hist = sorted((r for r in self.out if r["id"] == "A01" and not r.get("tg")), key=lambda r: r["dt"])
        self.assertEqual([r["a"]["n"] for r in hist], list(range(26)))

    def test_no_row_sees_its_own_or_a_later_game(self):
        for r in self.out:
            for last in (r["a"]["ldt"], r["T"]["ldt"], r["O"]["ldt"]):
                self.assertTrue(last is None or last < r["dt"])

    def test_fit_paths(self):
        early = self.idx[(1, "F1020", "A01")]["a"]
        self.assertEqual((early["fit"]["n"], early["fit"]["b"], early["fit"]["a0"]), (410, 1, 0))
        self.assertAlmostEqual(early["pft"], early["ftr"], places=12)
        late = self.idx[(1, "F9000", "A00")]["a"]
        self.assertEqual(late["fit"]["n"], 578)
        self.assertAlmostEqual(late["pft"], late["fit"]["a0"] + late["fit"]["b"] * late["ftr"], places=12)

    def test_probability_is_clipped(self):
        for r in self.out:
            self.assertTrue(0.02 <= r["a"]["pft"] <= 0.40)

    def test_league_sums_use_earlier_slates_only(self):
        self.assertEqual(self.idx[(1, "F1020", "A01")]["a"]["lgn"], 560)
        self.assertEqual(self.idx[(1, "F9000", "A00")]["a"]["lgn"], 728)

    def test_traded_player_keeps_last_team(self):
        r = self.idx[(1, "F9000", "B05")]
        self.assertEqual((r["a"]["lt"], r["t"]), ("BBB", "AAA"))


class TestStageC(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = [c for c in (ftr.stage_c(r) for r in load("out_stage_b.jsonl")) if c is not None]

    def test_matches_jq_output(self):
        self.assertTrue(ftr.same(self.rows, load("out_stage_c.jsonl")))

    def test_every_row_is_valid_and_shadow_only(self):
        self.assertEqual(len(self.rows), 9)
        for r in self.rows:
            self.assertEqual(ftr.validate_shadow_row(r), [])
            self.assertEqual(r["prob_adjustment"], 0)
            self.assertTrue(r["shadow_only"])
            self.assertEqual(len(r), 30)
            self.assertEqual(len(r["features"]), 16)

    def test_status_and_flags(self):
        self.assertEqual(by(self.rows, "player_id", "Z99")["status"], "NO_HISTORY")
        self.assertEqual(by(self.rows, "player_id", "B01")["status"], "OK_STALE")
        self.assertEqual(by(self.rows, "player_id", "A00")["flags"], ["FT_HI", "BIG_FT_HI", "OPP_DRAW_HI", "WHISTLE_HI"])
        self.assertIn("FT_LO", by(self.rows, "player_id", "A13")["flags"])
        self.assertIn("LISTED_OUT", by(self.rows, "player_id", "A07")["flags"])
        self.assertIn("TEAM_CHANGED", by(self.rows, "player_id", "B05")["flags"])
        self.assertIn("POS_DEFAULTED", by(self.rows, "player_id", "Z99")["flags"])

    def test_rounding(self):
        r = by(self.rows, "player_id", "A00")
        self.assertEqual((r["p_ft_tonight"], r["features"]["ftr"], r["features"]["prior_rate"]), (0.2342, 0.2702, 0.1728))

    def test_validator_rejects_tampering(self):
        r = dict(by(self.rows, "player_id", "A00"))
        for key, value in (("prob_adjustment", 0.01), ("shadow_only", False), ("leak_ok", False),
                           ("source_max_game_utc", "2027-01-01T00:00Z"), ("status", "GO"), ("p_ft_tonight", 0.9)):
            bad = dict(r)
            bad[key] = value
            self.assertNotEqual(ftr.validate_shadow_row(bad), [], key)
        self.assertIn("p_event=0.234", ftr.audit_note(r))
        self.assertIn("no shadow row", ftr.audit_note(None))


class TestStageD(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pm = load("fixture_pm.jsonl")
        cls.rows = ftr.stage_d([r for r in pm if "ticker" not in r], [r for r in pm if "ticker" in r])

    def test_matches_jq_output(self):
        self.assertTrue(ftr.same(self.rows, load("out_stage_d.jsonl")))

    def test_tags(self):
        self.assertEqual([r["pm_tag"] for r in self.rows],
                         ["foul_trouble", "foul_event_no_minutes_loss", "minutes_short_no_foul", "other_miss",
                          "no_side_miss", "hit", "unmatched", "foul_event_no_minutes_loss"])

    def test_edges(self):
        self.assertTrue(by(self.rows, "ticker", "L1")["matched"])              # punctuation differs in the name
        self.assertFalse(by(self.rows, "ticker", "L8")["min_short"])           # no minutes baseline yet
        self.assertFalse(by(self.rows, "ticker", "L4")["pre_flag_ft_hi"])      # seven games is below the flag floor
        self.assertNotIn("pf_final", by(self.rows, "ticker", "L7"))


class TestRealOutputs(unittest.TestCase):
    """Compares the port with the real jq outputs when they are present."""

    def test_shadow_file_reproduces(self):
        asof = os.path.join(HERE, "stage_b_asof.jsonl")
        shadow = os.path.join(HERE, "shadow_nba09_2026-12-27.jsonl")
        if not (os.path.exists(asof) and os.path.exists(shadow)):
            self.skipTest("real outputs not present")
        got = [c for c in (ftr.stage_c(r) for r in ftr.read_jsonl(asof)) if c is not None]
        want = ftr.read_jsonl(shadow)
        self.assertEqual(len(got), 424)
        self.assertTrue(ftr.same(got, want))
        self.assertTrue(all(ftr.validate_shadow_row(r) == [] for r in want))

    def test_asof_file_reproduces(self):
        paths = [os.path.join(HERE, n) for n in ("stage_a_pg.jsonl", "targets_2026-12-27.jsonl", "prior_2025_26.jsonl",
                                                 "stage_b_asof.jsonl")]
        if not all(os.path.exists(p) for p in paths):
            self.skipTest("real outputs not present")
        rows = ftr.read_jsonl(paths[0]) + ftr.read_jsonl(paths[1]) + ftr.read_jsonl(paths[2])
        got = {ftr._bkey(r): r for r in ftr.stage_b(rows)}
        want = ftr.read_jsonl(paths[3])
        self.assertEqual(len(got), 8002)
        self.assertTrue(all(ftr.same(got[ftr._bkey(w)], w) for w in want))


if __name__ == "__main__":
    unittest.main()
