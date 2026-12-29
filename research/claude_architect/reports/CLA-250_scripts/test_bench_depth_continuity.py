"""Unit tests for bench_depth_continuity.py (CLA-250).

NOT EXECUTED in the worker session (python3 is refused there). The golden
files in tests/out_stage_*.jsonl are the outputs of the jq programs, which
did run; 44 checks on the same fixtures passed in jq (result in
tests/assertions_result.json, program in README.md). Run from this folder:

    python3 -m unittest test_bench_depth_continuity -v
"""

import json
import unittest
from pathlib import Path

import bench_depth_continuity as m

T = Path(__file__).parent / "tests"


def jl(name):
    with open(T / name) as fh:
        return [json.loads(line) for line in fh if line.strip()]


class Helpers(unittest.TestCase):
    def test_r4_rounds_half_away_from_zero(self):
        self.assertEqual(m.r4(0.33958), 0.3396)
        self.assertEqual(m.r4(0.125), 0.125)
        self.assertEqual(m.r4(2.5 / 10000 * 1.0), m.r4(0.00025))
        self.assertEqual(m.r4(-0.33958), -0.3396)
        self.assertIsNone(m.r4(None))

    def test_slate_is_tip_minus_ten_hours(self):
        self.assertEqual(m.slate_of("2026-11-03T05:30Z"), "2026-11-02")   # late-night tip
        self.assertEqual(m.slate_of("2026-12-27T20:30Z"), "2026-12-27")

    def test_name_key(self):
        self.assertEqual(m.name_key("A. Baker"), m.name_key("A Baker"))
        self.assertEqual(m.name_key("Shai Gilgeous-Alexander"), "shaigilgeousalexander")

    def test_continuity_runs_drops_zero_receipt_and_keeps_reverts(self):
        rc = [
            {"fetched_at": "2026-12-01T00:00", "sha256": "a", "teams": {"1": 0.5, "2": 0.6}},
            {"fetched_at": "2026-12-02T00:00", "sha256": "a", "teams": {"1": 0.5, "2": 0.6}},
            {"fetched_at": "2026-12-03T06:59", "sha256": "z", "teams": {"1": 0.0, "2": 0.0}},
            {"fetched_at": "2026-12-04T00:00", "sha256": "b", "teams": {"1": 0.7, "2": 0.6}},
            {"fetched_at": "2026-12-05T00:00", "sha256": "a", "teams": {"1": 0.5, "2": 0.6}},
        ]
        runs = m.continuity_runs(rc)
        self.assertEqual([r["sha"] for r in runs], ["a", "b", "a"])
        self.assertEqual((runs[0]["nr"], runs[0]["fl"]), (2, "2026-12-02T00:00"))


class StageA(unittest.TestCase):
    def setUp(self):
        self.rows = [r for s in jl("fixture_summaries.json") for r in m.stage_a(s)]

    def test_equals_jq_output(self):
        self.assertEqual(self.rows, jl("out_stage_a.jsonl"))

    def test_box_arithmetic(self):
        aaa = next(r for r in self.rows if r["g"] == "F1" and r["ab"] == "AAA")
        self.assertEqual((aaa["tm"], aaa["bm"], aaa["ns"], aaa["n10"], aaa["np"]), (240, 96, 5, 9, 10))
        self.assertTrue(aaa["comp"])
        self.assertNotIn("A11", [p[0] for p in aaa["pl"]])    # did not play
        self.assertNotIn("A13", [p[0] for p in aaa["pl"]])    # minutes "--"

    def test_non_d1_opponent_is_never_competitive(self):
        f2 = [r for r in self.rows if r["g"] == "F2"]
        self.assertEqual(len(f2), 2)
        self.assertTrue(all(r["d1"] is False and r["comp"] is False for r in f2))

    def test_unfinished_and_short_boxes_give_no_rows(self):
        self.assertFalse([r for r in self.rows if r["g"] in ("F3", "F4")])


class StageB(unittest.TestCase):
    def setUp(self):
        self.rows = m.stage_b(jl("fixture_stage_a_rows.jsonl") + jl("fixture_inputs_b.jsonl"))

    def tgt(self, g, ab):
        return next(r for r in self.rows if r.get("tg") == 1 and r["g"] == g and r["ab"] == ab)

    def test_equals_jq_output(self):
        self.assertEqual(self.rows, jl("out_stage_b.jsonl"))

    def test_deep_and_shallow_team_state(self):
        a = self.tgt("G9", "AAA")["a"]
        self.assertEqual((a["ng"], a["ngc"], a["bshc"], a["bsh"], a["bsh5"]), (8, 6, 0.4, 0.425, 0.44))
        self.assertEqual(self.tgt("G9", "BBB")["a"]["bshc"], 0.3)

    def test_missing_game_count(self):
        # GX has no box; PRE1 is before the first slate; G1 has a box; G9 is the target's own slate
        self.assertEqual(self.tgt("G9", "AAA")["a"]["miss"], 1)
        self.assertEqual(self.tgt("G9", "BBB")["a"]["miss"], 0)

    def test_thin_and_empty_history(self):
        c = self.tgt("H9", "CCC")["a"]
        self.assertIsNone(c["bsh"])
        self.assertIsNone(c["bshc"])
        self.assertEqual(self.tgt("H9", "DDD")["a"]["ng"], 0)

    def test_player_window(self):
        ps = {p["id"]: p for p in self.tgt("G9", "AAA")["ps"]}
        self.assertEqual((ps["A01"]["mm10"], ps["A02"]["mm10"], ps["A03"]["mm10"]), (34, 30.5, 27))
        self.assertIsNone(ps["Z99"]["mm10"])
        moved = {p["id"]: p for p in self.tgt("G9", "BBB")["ps"]}["A10"]
        self.assertEqual((moved["lt"], moved["mm10"]), ("AAA", 10.5))

    def test_continuity_uses_latest_version_before_the_cut(self):
        self.assertEqual(self.tgt("N9", "NCA")["cont"], 0.3)       # v2; v3 fetched 16:00 > 15:00 cut
        self.assertEqual(self.tgt("N10", "NCA")["cont"], 0.05)     # next day: v3 now usable
        self.assertIsNone(self.tgt("N10", "NCC")["cont"])          # prior minutes 200

    def test_no_row_sees_its_own_or_a_later_game(self):
        for r in self.rows:
            if r["a"]["ldt"] is not None:
                self.assertLess(r["a"]["ldt"], r["dt"])
        g8 = next(r for r in self.rows if not r.get("tg") and r["g"] == "G8" and r["ab"] == "AAA")
        self.assertEqual(g8["a"]["ng"], 7)


class StageC(unittest.TestCase):
    def setUp(self):
        self.rows = m.stage_c(m.stage_b(jl("fixture_stage_a_rows.jsonl") + jl("fixture_inputs_b.jsonl")))
        self.p = {r["player_id"]: r for r in self.rows if r["scope"] == "player"}
        self.g = {r["game_id"]: r for r in self.rows if r["scope"] == "game"}

    def test_equals_jq_output(self):
        self.assertEqual(self.rows, jl("out_stage_c.jsonl"))

    def test_every_row_validates_and_is_inert(self):
        for r in self.rows:
            self.assertEqual(m.validate_row(r), [])
            self.assertEqual(r["prob_adjustment"], 0)
            self.assertTrue(r["shadow_only"])

    def test_star_floor_flag(self):
        self.assertEqual(self.p["A01"]["flags"], ["DEEP_BENCH_TEAM", "STAR_MIN30", "DEEP_BENCH_STAR_FLOOR"])
        self.assertEqual(self.p["A01"]["applies_to"], ["player_points:yes", "player_rebounds:yes"])
        self.assertEqual(self.p["B01"]["flags"], ["STAR_MIN30"])          # star, shallow bench
        self.assertEqual(self.p["A03"]["applies_to"], [])                 # deep bench, 27 minutes

    def test_status_ladder(self):
        self.assertEqual(self.p["Z99"]["status"], "THIN_SAMPLE")
        self.assertEqual(self.p["D01"]["status"], "NO_HISTORY")
        self.assertEqual(self.g["G9"]["status"], "OK")
        self.assertEqual(self.g["N10"]["status"], "NON_D1_PAIR")

    def test_continuity_pair_flag(self):
        n9 = self.g["N9"]
        self.assertEqual(n9["continuity_min"], 0.25)
        self.assertIn("HI_CONTINUITY_PAIR", n9["flags"])
        self.assertEqual(n9["applies_to"], ["total:yes_over"])

    def test_thresholds_are_inclusive(self):
        b = m.stage_b(jl("fixture_stage_a_rows.jsonl") + jl("fixture_inputs_b.jsonl"))
        for r in b:
            if r.get("tg") == 1 and r["ab"] == "AAA" and r["g"] == "G9":
                r["a"]["bshc"] = 0.38
                r["ps"][0]["mm10"] = 30.0
        rows = {r["player_id"]: r for r in m.stage_c(b) if r["scope"] == "player"}
        self.assertIn("DEEP_BENCH_STAR_FLOOR", rows["A01"]["flags"])

    def test_validator_rejects_a_probability_change(self):
        bad = dict(self.p["A01"], prob_adjustment=-0.05)
        self.assertIn("prob_adjustment must be 0", m.validate_row(bad))

    def test_read_side(self):
        idx = m.index_rows(self.rows)
        hit = m.annotate_leg(idx, "player_points", "yes", game_id="G9", player_id="A01")
        self.assertTrue(hit["applies"])
        self.assertEqual(hit["prob_adjustment"], 0)
        self.assertFalse(m.annotate_leg(idx, "player_assists", "yes", game_id="G9", player_id="A01")["applies"])
        self.assertFalse(m.annotate_leg(idx, "player_points", "no", game_id="G9", player_id="A01")["applies"])
        by_name = m.annotate_leg(idx, "player_rebounds", "yes", slate="2026-11-10", player_name="A. Able")
        self.assertTrue(by_name["found"] and by_name["applies"])
        self.assertTrue(m.annotate_leg(idx, "total", "yes_over", game_id="N9")["applies"])
        self.assertFalse(m.annotate_leg(idx, "player_points", "yes", game_id="G9", player_id="nobody")["found"])

    def test_swap_pool_changes_player_never_rung(self):
        pool = m.swap_pool(self.rows, "2026-11-10", exclude_player_ids=["A01"])
        self.assertEqual([r["player_id"] for r in pool], ["B01"])


class StageD(unittest.TestCase):
    def setUp(self):
        self.rows = m.stage_d(jl("fixture_stage_a_rows.jsonl"), jl("fixture_legs.jsonl"))
        self.n = {r["n"]: r for r in self.rows}

    def test_equals_jq_output(self):
        self.assertEqual(self.rows, jl("out_stage_d.jsonl"))

    def test_causes(self):
        self.assertEqual(self.n[1]["cause"], "minutes_blowout")
        self.assertIsNone(self.n[2]["cause"])                 # hit
        self.assertEqual(self.n[5]["cause"], "no_side")
        self.assertEqual(self.n[6]["cause"], "unknown")
        self.assertEqual(self.n[8]["cause"], "rate")

    def test_flag_needs_market_side_and_history(self):
        self.assertTrue(self.n[1]["flag_a"])
        self.assertFalse(self.n[3]["flag_a"])                 # assists
        self.assertFalse(self.n[9]["flag_a"])                 # four prior games
        self.assertEqual(self.n[7]["pid"], "A02")             # resolved by name

    def test_pre_game_state_excludes_the_leg_game(self):
        self.assertEqual((self.n[1]["T"]["ng"], self.n[1]["T"]["ls"]), (7, "2026-11-07"))
        self.assertEqual(self.n[1]["P"]["mm10"], 34.8571)


if __name__ == "__main__":
    unittest.main()
