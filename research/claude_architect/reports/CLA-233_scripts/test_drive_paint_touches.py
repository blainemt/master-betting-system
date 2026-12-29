#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests for drive_paint_touches.py (CLA-233, NBA-06 shadow prototype).

STATUS: written 2026-12-27, NEVER EXECUTED (python3 is refused in the research
runner).  Expected values are either derived by hand from the synthetic fixtures
in tests/ or restated from the jq outputs tests/out_stage_*.jsonl.

Run from this folder:

    python3 -m unittest test_drive_paint_touches -v

Reads JSON only.  Opens no database, writes no file.
"""

import copy
import json
import math
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TESTS = os.path.join(HERE, "tests")
REPO = os.path.realpath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, HERE)

import drive_paint_touches as dpt  # noqa: E402

COUNT_ORDER = ["drv", "drvm", "pfa", "pfm", "ra", "ram", "apa", "sft", "sftp2", "trips"]


def _json(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _jsonl(path):
    rows = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _counts(c):
    return [c[k] for k in COUNT_ORDER]


def _fixture_rows():
    return _jsonl(os.path.join(TESTS, "fixture_stage_a_rows.jsonl"))


def _fixture_targets():
    return _jsonl(os.path.join(TESTS, "fixture_targets.jsonl"))


# ==============================================================================
# Stage A
# ==============================================================================

class TestStageA(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.summary = _json(os.path.join(TESTS, "fixture_summary.json"))
        cls.rows = dpt.stage_a(cls.summary)
        cls.by_id = {r["id"]: r for r in cls.rows}

    def test_a01_six_rows_dnp_and_zero_minute_dropped(self):
        self.assertEqual([r["id"] for r in self.rows],
                         ["101", "102", "103", "201", "202", "203"])
        self.assertNotIn("104", self.by_id)      # stats [] : did not play
        self.assertNotIn("105", self.by_id)      # "0" minutes

    def test_a02_slate_is_tip_minus_ten_hours(self):
        for r in self.rows:
            self.assertEqual(r["dt"], "2026-11-02T00:30Z")
            self.assertEqual(r["slate"], "2026-11-01")
        self.assertEqual(dpt.slate_of("2026-12-27T20:30Z"), "2026-12-27")
        self.assertEqual(dpt.slate_of("2026-12-04T03:00Z"), "2026-12-03")

    def test_a03_driver_with_paint_shooting_foul(self):
        # driving layup made at the rim, driving floater missed in the lane,
        # fouled in the paint on a 2-shot trip
        self.assertEqual(_counts(self.by_id["101"]["c"]), [2, 1, 2, 1, 1, 1, 0, 1, 1, 1])

    def test_a04_assist_on_paint_make_and_non_shooting_trip(self):
        # 102: assist on a paint make counts; a three inside the lane box is not a
        # paint attempt; a trip after a personal foul is not a shooting-foul trip;
        # the technical free throw is ignored; an assist on a non-paint make is not apa
        self.assertEqual(_counts(self.by_id["102"]["c"]), [0, 0, 0, 0, 0, 0, 1, 0, 0, 1])
        self.assertEqual(self.by_id["101"]["c"]["apa"], 0)

    def test_a05_and_one_and_blocked_drive(self):
        # 103: made layup + and-one (1 of 1: sft yes, sftp2 no), blocked driving
        # layup (the blocker in participants[1] earns nothing)
        self.assertEqual(_counts(self.by_id["103"]["c"]), [1, 0, 2, 1, 2, 1, 0, 1, 0, 1])

    def test_a06_three_shot_foul_outside_the_paint(self):
        self.assertEqual(_counts(self.by_id["201"]["c"]), [1, 1, 1, 1, 1, 1, 1, 1, 0, 1])

    def test_a07_lane_boundary_inclusive_and_foul_without_coordinate(self):
        # 202: make at (17, 14) is a paint attempt; miss at (33.5, 5) is not;
        # a shooting foul with no coordinate is not a paint foul
        self.assertEqual(_counts(self.by_id["202"]["c"]), [0, 0, 1, 1, 0, 0, 0, 1, 0, 1])

    def test_a08_rim_radius_inclusive(self):
        # 203: miss at (25, 6) is exactly 4.5 ft from the hoop
        self.assertEqual(_counts(self.by_id["203"]["c"]), [0, 0, 1, 0, 1, 0, 0, 0, 0, 0])

    def test_a09_team_totals_and_cross_reference(self):
        aaa = [3, 1, 4, 2, 3, 2, 1, 2, 1, 3]
        bbb = [1, 1, 3, 2, 2, 1, 1, 2, 0, 2]
        for pid in ("101", "102", "103"):
            self.assertEqual(_counts(self.by_id[pid]["tm"]), aaa)
            self.assertEqual(_counts(self.by_id[pid]["otm"]), bbb)
        for pid in ("201", "202", "203"):
            self.assertEqual(_counts(self.by_id[pid]["tm"]), bbb)
            self.assertEqual(_counts(self.by_id[pid]["otm"]), aaa)

    def test_a10_box_fields(self):
        r = self.by_id["101"]
        self.assertEqual((r["g"], r["t"], r["opp"], r["ha"], r["pos"], r["st"]),
                         ("900000001", "AAA", "BBB", "home", "G", 1))
        self.assertEqual((r["min"], r["pts"], r["fga"], r["ftm"], r["fta"], r["reb"], r["ast"]),
                         (30, 5, 2, 1, 2, 3, 0))
        r = self.by_id["203"]
        self.assertEqual((r["t"], r["opp"], r["ha"], r["pos"], r["st"], r["min"], r["fga"], r["fta"]),
                         ("BBB", "AAA", "away", "F", 0, 12, 1, 0))

    def test_a11_shot_without_participant_is_ignored(self):
        s = copy.deepcopy(self.summary)
        s["plays"] = [p for p in s["plays"] if p.get("text") != "shot clock heave"]
        self.assertEqual(len(s["plays"]), len(self.summary["plays"]) - 1)
        again = {r["id"]: r for r in dpt.stage_a(s)}
        self.assertEqual(_counts(again["201"]["tm"]), _counts(self.by_id["201"]["tm"]))

    def test_a12_game_not_completed_returns_nothing(self):
        s = copy.deepcopy(self.summary)
        s["header"]["competitions"][0]["status"]["type"]["completed"] = False
        self.assertEqual(dpt.stage_a(s), [])

    def test_a13_inpa_boundaries(self):
        self.assertTrue(dpt.inpa(17, 14))
        self.assertTrue(dpt.inpa(33, -6))
        self.assertFalse(dpt.inpa(16.99, 5))
        self.assertFalse(dpt.inpa(33.5, 5))
        self.assertFalse(dpt.inpa(25, 14.01))
        self.assertFalse(dpt.inpa(dpt.NO_COORD, dpt.NO_COORD))

    def test_a14_key_order(self):
        self.assertEqual(list(self.rows[0].keys()),
                         ["g", "dt", "slate", "id", "nm", "t", "opp", "ha", "pos", "st", "min",
                          "pts", "fga", "ftm", "fta", "reb", "ast", "c", "tm", "otm"])
        self.assertEqual(list(self.rows[0]["c"].keys()), COUNT_ORDER)

    def test_a15_golden_equals_jq_output(self):
        gold = _jsonl(os.path.join(TESTS, "out_stage_a.jsonl"))
        self.assertEqual(dpt._diff(self.rows, gold, 0.0), [])


# ==============================================================================
# Stage B
# ==============================================================================

class TestStageB(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.hist = _fixture_rows()
        cls.targets = _fixture_targets()
        cls.out = dpt.stage_b(cls.hist + cls.targets)
        cls.tg = {(r["id"], r["slate"]): r for r in cls.out if r["tg"] == 1}
        cls.hi = {(r["id"], r["slate"]): r for r in cls.out if r["tg"] == 0}

    def test_b01_row_counts(self):
        self.assertEqual(len(self.hist), 63)             # 12 games x 5 players + 3 x T1
        self.assertEqual(len(self.out), 71)
        self.assertEqual(len(self.tg), 8)

    def test_b02_first_slate_has_no_features(self):
        r = self.hi[("A1", "2026-11-01")]
        self.assertEqual((r["gms"], r["min"], r["lg_tg"], r["opp_gms"]), (0, 0, 0, 0))
        self.assertIsNone(r["f"])
        self.assertIsNone(r["o"])
        self.assertIsNone(r["lg"])
        self.assertIsNone(r["pmin"])
        self.assertIsNone(r["last"])

    def test_b03_second_game_sees_exactly_one_game(self):
        r = self.hi[("A1", "2026-11-03")]
        self.assertEqual((r["gms"], r["min"], r["lg_tg"], r["last"], r["last_t"]),
                         (1, 30, 2, "2026-11-01", "AAA"))
        self.assertEqual(r["n"]["drv"], 6)
        # league after one game: 10 driving shots in 2 team-games (480 minutes)
        self.assertAlmostEqual(r["f"]["drive36"], (6 + 100 * 10 / 480) / 130 * 36, places=12)
        self.assertAlmostEqual(r["f"]["drive36"], 2.2384615384615385, places=12)
        self.assertIsNone(r["o"])                        # opponent has 1 game, needs 5

    def test_b04_opponent_terms_need_five_games(self):
        self.assertEqual(self.hi[("A1", "2026-11-09")]["opp_gms"], 4)
        self.assertIsNone(self.hi[("A1", "2026-11-09")]["o"])
        r = self.hi[("A1", "2026-11-11")]
        self.assertEqual(r["opp_gms"], 5)
        # BBB allowed 5 x 15 paint attempts; league 12 per team-game; 5-game shrink
        self.assertAlmostEqual(r["o"]["opa"], math.log(((75 + 60) / 10) / 12), places=12)

    def test_b05_a1_target_per36_features(self):
        r = self.tg[("A1", "2026-11-25")]
        self.assertEqual((r["gms"], r["min"], r["pmin"], r["pm"]), (12, 360, 30, 30))
        self.assertEqual((r["last"], r["last_t"], r["lg_tg"]), ("2026-11-23", "AAA", 24))
        f = r["f"]
        self.assertAlmostEqual(f["drive36"], (72 + 100 * 120 / 5760) / 460 * 36, places=12)
        self.assertAlmostEqual(f["paint36"], (120 + 100 * 336 / 5760) / 460 * 36, places=12)
        self.assertAlmostEqual(f["sfd36"], (36 + 100 * 84 / 5760) / 460 * 36, places=12)
        self.assertAlmostEqual(f["rim36"], (60 + 100 * 192 / 5760) / 460 * 36, places=12)
        self.assertAlmostEqual(f["apa36"], (24 + 100 * 48 / 5760) / 460 * 36, places=12)
        self.assertAlmostEqual(f["drive36"], 5.797826086956521, places=10)

    def test_b06_a1_ratio_features(self):
        f = self.tg[("A1", "2026-11-25")]["f"]
        self.assertAlmostEqual(f["dfr"], (36 + 30 * (84 / (288 + 84))) / (96 + 36 + 30), places=12)
        self.assertAlmostEqual(f["ppd"], (2 * 36 + 20 * (2 * 60 / 120)) / (72 + 20), places=12)
        self.assertAlmostEqual(f["ppd"], 1.0, places=12)
        self.assertAlmostEqual(f["pshare"], (96 + 9.4) / (180 + 20), places=12)

    def test_b07_scoring_mean_control(self):
        f = self.tg[("A1", "2026-11-25")]["f"]
        # league points: 12 x (20 + 12 + 6 + 16 + 8) + 3 x 2 = 750
        self.assertAlmostEqual(f["mup"], ((240 + 100 * 750 / 5760) / 460) * 30, places=10)
        self.assertAlmostEqual(f["mup"], 16.501358695652176, places=10)

    def test_b08_last_ten_window(self):
        f = self.tg[("A1", "2026-11-25")]["f"]
        self.assertAlmostEqual(f["drive36_l10"], (60 + 100 * 120 / 5760) / 400 * 36, places=12)
        self.assertAlmostEqual(f["paint36_l10"], (100 + 100 * 336 / 5760) / 400 * 36, places=12)
        self.assertAlmostEqual(f["sfd36_l10"], (30 + 100 * 84 / 5760) / 400 * 36, places=12)
        self.assertAlmostEqual(f["drive36_l10"], 5.5875, places=10)

    def test_b09_opponent_allowance_both_directions(self):
        a = self.tg[("A1", "2026-11-25")]["o"]["opa"]
        b = self.tg[("B1", "2026-11-25")]["o"]["opa"]
        self.assertAlmostEqual(a, math.log(((180 + 60) / 17) / 12), places=12)
        self.assertAlmostEqual(b, math.log(((108 + 60) / 17) / 12), places=12)
        self.assertGreater(a, 0)
        self.assertLess(b, 0)

    def test_b10_league_rates(self):
        lg = self.tg[("A1", "2026-11-25")]["lg"]
        self.assertAlmostEqual(lg["drive36"], 0.75, places=12)
        self.assertAlmostEqual(lg["paint36"], 2.1, places=12)
        self.assertAlmostEqual(lg["sfd36"], 0.525, places=12)

    def test_b11_same_slate_target_sees_only_earlier_slates(self):
        r = self.tg[("A1", "2026-11-23")]
        self.assertEqual((r["gms"], r["min"], r["last"], r["lg_tg"], r["opp_gms"]),
                         (11, 330, "2026-11-21", 22, 11))
        self.assertEqual(r["n"]["drv"], 66)
        self.assertAlmostEqual(r["f"]["drive36"], 5.7, places=10)

    def test_b12_same_slate_history_row_does_not_leak_into_target(self):
        extra = copy.deepcopy(self.hist[0])              # A1, game F00
        extra["g"] = "F98X"
        extra["slate"] = "2026-11-25"
        extra["c"]["drv"] = 500
        extra["min"] = 48
        out = dpt.stage_b(self.hist + [extra] + self.targets)
        r = [x for x in out if x["tg"] == 1 and x["id"] == "A1" and x["slate"] == "2026-11-25"][0]
        base = self.tg[("A1", "2026-11-25")]
        self.assertEqual(r["gms"], 12)
        self.assertEqual(r["n"], base["n"])
        self.assertEqual(r["f"], base["f"])
        # ... but a later slate does see it
        later = [x for x in out if x["tg"] == 1 and x["id"] == "B2" and x["slate"] == "2026-12-05"][0]
        self.assertEqual(later["lg_tg"], 25)

    def test_b13_targets_do_not_update_state(self):
        without = dpt.stage_b(self.hist)
        self.assertEqual(len(without), 63)
        with_t = [r for r in self.out if r["tg"] == 0]
        self.assertEqual(dpt._diff(with_t, without, 0.0), [])
        # a wild target on an early slate changes nothing downstream
        wild = copy.deepcopy(self.targets[0])
        wild["slate"] = "2026-11-02"
        wild["g"] = "FXX"
        again = dpt.stage_b(self.hist + [wild] + self.targets)
        self.assertEqual(dpt._diff([r for r in again if r["tg"] == 0], without, 0.0), [])

    def test_b14_thin_traded_player(self):
        r = self.tg[("T1", "2026-11-25")]
        self.assertEqual((r["gms"], r["min"], r["last"], r["last_t"], r["t"]),
                         (3, 30, "2026-11-05", "BBB", "AAA"))
        self.assertIsNotNone(r["f"])                     # shrunk values exist; stage C masks them

    def test_b15_unknown_player(self):
        r = self.tg[("Z9", "2026-11-25")]
        self.assertEqual((r["gms"], r["min"]), (0, 0))
        self.assertIsNone(r["f"])
        self.assertIsNone(r["pmin"])
        self.assertIsNone(r["pm"])
        self.assertIsNone(r["last"])
        self.assertIsNotNone(r["o"])
        self.assertIsNotNone(r["lg"])

    def test_b16_pos_known_false_is_passed_through(self):
        self.assertIs(self.tg[("Z9", "2026-11-25")]["tgx"]["pos_known"], False)
        self.assertIs(self.tg[("A1", "2026-11-25")]["tgx"]["pos_known"], True)

    def test_b17_projected_minutes_zero_is_kept(self):
        tgx = self.tg[("A2", "2026-11-25")]["tgx"]
        self.assertEqual(tgx["inj"], "Out")
        self.assertEqual(tgx["pm"], 0)
        self.assertIsNotNone(tgx["pm"])
        self.assertEqual(tgx["forecast_generated"], "2026-11-25T08:00:00+00:00")
        self.assertEqual(tgx["dt"], "2026-11-25T23:30Z")

    def test_b18_minutes_blend_uses_last_five(self):
        rows = copy.deepcopy(self.hist)
        for r in rows:
            if r["id"] == "A3" and r["slate"] >= "2026-11-15":
                r["min"] = 40                            # the last five games
        out = dpt.stage_b(rows + self.targets)
        r = [x for x in out if x["tg"] == 1 and x["id"] == "A3"][0]
        self.assertEqual(r["min"], 7 * 20 + 5 * 40)
        self.assertAlmostEqual(r["pmin"], 340 / 12, places=12)
        self.assertAlmostEqual(r["pm"], 0.5 * 40 + 0.5 * (340 / 12), places=12)

    def test_b19_stale_target_keeps_last_dates(self):
        r = self.tg[("B2", "2026-12-05")]
        self.assertEqual((r["gms"], r["min"], r["last"], r["opp_last"]),
                         (12, 288, "2026-11-23", "2026-11-23"))

    def test_b20_act_on_history_rows_only(self):
        self.assertEqual(self.hi[("A1", "2026-11-03")]["act"],
                         {"min": 30, "pts": 20, "fta": 5, "ast": 6, "drv": 6, "ptt": 10, "sft": 3})
        self.assertIsNone(self.hi[("A1", "2026-11-03")]["tgx"])
        self.assertIsNone(self.tg[("A1", "2026-11-25")]["act"])

    def test_b21_stable_slate_order(self):
        slates = [r["slate"] for r in self.out]
        self.assertEqual(slates, sorted(slates))
        on23 = [(r["id"], r["tg"]) for r in self.out if r["slate"] == "2026-11-23"]
        self.assertEqual(on23, [("A1", 0), ("A2", 0), ("A3", 0), ("B1", 0), ("B2", 0), ("A1", 1)])

    def test_b22_input_is_not_mutated(self):
        rows = copy.deepcopy(self.hist)
        before = copy.deepcopy(rows)
        dpt.stage_b(rows + self.targets)
        self.assertEqual(rows, before)
        self.assertNotIn("ptt", rows[0])

    def test_b23_key_order(self):
        self.assertEqual(list(self.out[0].keys()),
                         ["g", "slate", "id", "nm", "t", "opp", "ha", "pos", "tg", "lt", "gms",
                          "min", "pmin", "pm", "last", "last_t", "opp_gms", "opp_last",
                          "team_gms", "lg_tg", "n", "f", "o", "lg", "act", "tgx"])
        self.assertEqual(list(self.tg[("A1", "2026-11-25")]["f"].keys()),
                         ["drive36", "paint36", "sfd36", "rim36", "apa36", "dfr", "ppd", "pshare",
                          "mup", "drive36_l10", "paint36_l10", "sfd36_l10"])

    def test_b24_golden_equals_jq_output(self):
        gold = _jsonl(os.path.join(TESTS, "out_stage_b.jsonl"))
        self.assertEqual(dpt._diff(self.out, gold, 1e-9), [])


# ==============================================================================
# Stage C
# ==============================================================================

class TestStageC(unittest.TestCase):

    NOW = "2026-12-27T14:31:29Z"

    @classmethod
    def setUpClass(cls):
        cls.asof = dpt.stage_b(_fixture_rows() + _fixture_targets())
        cls.rows = dpt.stage_c(cls.asof, now_utc=cls.NOW)
        cls.by = {(r["player_id"], r["slate_date"]): r for r in cls.rows}

    def _asof(self, pid, slate):
        return copy.deepcopy([r for r in self.asof
                              if r["tg"] == 1 and r["id"] == pid and r["slate"] == slate][0])

    def test_c01_rows_and_order(self):
        self.assertEqual([(r["player_id"], r["slate_date"]) for r in self.rows],
                         [("A1", "2026-11-23"), ("A1", "2026-11-25"), ("A2", "2026-11-25"),
                          ("A3", "2026-11-25"), ("B1", "2026-11-25"), ("T1", "2026-11-25"),
                          ("Z9", "2026-11-25"), ("B2", "2026-12-05")])

    def test_c02_driver_gets_all_high_flags_and_s1(self):
        r = self.by[("A1", "2026-11-25")]
        self.assertEqual(r["status"], "OK")
        self.assertEqual(r["tier"], "pbp_twin")
        self.assertEqual(r["terciles"], {"drive": 2, "paint": 2, "fouldraw": 2})
        self.assertEqual(r["flags"], ["DRIVER_HI", "PAINT_HI", "FOULDRAW_HI",
                                      "S1_NO_CEILING_WATCH", "OPP_PAINT_OPEN"])
        self.assertEqual((r["games_prior"], r["minutes_prior"]), (12, 360))
        self.assertEqual((r["days_since_player_game"], r["days_since_opp_game"]), (2, 2))

    def test_c03_stored_values_are_rounded_to_four_places(self):
        f = self.by[("A1", "2026-11-25")]["features"]
        self.assertEqual((f["drive36"], f["paint36"], f["sfd36"]), (5.7978, 9.8478, 2.9315))
        self.assertEqual((f["dfr"], f["ppd"], f["pshare"]), (0.264, 1, 0.527))
        self.assertEqual((f["lg_drive36"], f["lg_paint36"], f["lg_sfd36"]), (0.75, 2.1, 0.525))
        self.assertEqual(f["opp_paint_allow"], 0.1625)
        self.assertEqual((f["n_drive_shots_prior"], f["n_paint_touch_prior"],
                          f["n_sfoul_trips_prior"], f["opp_games_prior"]), (72, 120, 36, 12))
        self.assertEqual(self.by[("A1", "2026-11-23")]["features"]["drive36"], 5.7)

    def test_c04_listed_out_centre(self):
        r = self.by[("A2", "2026-11-25")]
        self.assertEqual(r["terciles"], {"drive": 0, "paint": 1, "fouldraw": 0})
        self.assertEqual(r["flags"], ["DRIVER_LO", "FOULDRAW_LO", "OPP_PAINT_OPEN", "LISTED_OUT"])
        self.assertEqual(r["context"], {"injury_status": "Out", "projected_minutes": 0,
                                        "forecast_generated": "2026-11-25T08:00:00+00:00"})

    def test_c05_low_usage_forward(self):
        r = self.by[("A3", "2026-11-25")]
        self.assertEqual(r["terciles"], {"drive": 0, "paint": 0, "fouldraw": 0})
        self.assertEqual(r["flags"], ["DRIVER_LO", "PAINT_LO", "FOULDRAW_LO", "OPP_PAINT_OPEN"])

    def test_c06_middle_tercile_just_under_the_cut_and_shut_opponent(self):
        r = self.by[("B1", "2026-11-25")]
        self.assertEqual(r["features"]["sfd36"], 1.7227)       # under 1.75
        self.assertEqual(r["terciles"], {"drive": 1, "paint": 0, "fouldraw": 1})
        self.assertEqual(r["flags"], ["PAINT_LO", "OPP_PAINT_SHUT"])
        self.assertEqual(r["features"]["opp_paint_allow"], -0.1942)
        self.assertEqual(r["home_away"], "away")
        self.assertEqual(r["kalshi_teams"], "BBBAAA")

    def test_c07_thin_sample_suppresses_player_flags(self):
        r = self.by[("T1", "2026-11-25")]
        self.assertEqual(r["status"], "THIN_SAMPLE")
        self.assertEqual(r["tier"], "pbp_twin")
        self.assertEqual(r["terciles"], {"drive": None, "paint": None, "fouldraw": None})
        self.assertEqual(r["flags"], ["OPP_PAINT_OPEN", "STALE_PLAYER_WINDOW", "TEAM_CHANGED"])
        self.assertEqual((r["days_since_player_game"], r["days_since_opp_game"]), (20, 2))
        self.assertEqual(r["features"]["drive36"], 0.5769)     # value kept, flags masked

    def test_c08_no_history_row(self):
        r = self.by[("Z9", "2026-11-25")]
        self.assertEqual((r["status"], r["tier"], r["games_prior"], r["minutes_prior"]),
                         ("NO_HISTORY", "none", 0, 0))
        self.assertEqual(r["flags"], ["OPP_PAINT_OPEN", "POS_DEFAULTED"])
        self.assertIsNone(r["days_since_player_game"])
        self.assertIsNone(r["asof_last_player_slate"])
        for k in ("drive36", "paint36", "sfd36", "rim36", "apa36", "dfr", "ppd", "pshare",
                  "drive36_l10", "paint36_l10", "sfd36_l10", "score_mean_ctrl"):
            self.assertIsNone(r["features"][k], k)
        self.assertEqual(r["features"]["lg_drive36"], 0.75)
        self.assertEqual(r["features"]["opp_paint_allow"], 0.1625)
        self.assertEqual(r["features"]["n_paint_touch_prior"], 0)

    def test_c09_stale_windows(self):
        r = self.by[("B2", "2026-12-05")]
        self.assertEqual(r["status"], "OK_STALE")
        self.assertEqual(r["terciles"], {"drive": 0, "paint": 0, "fouldraw": 1})
        self.assertEqual(r["flags"], ["DRIVER_LO", "PAINT_LO", "OPP_PAINT_SHUT",
                                      "STALE_PLAYER_WINDOW", "STALE_OPP_WINDOW"])
        self.assertEqual((r["days_since_player_game"], r["days_since_opp_game"]), (12, 12))
        self.assertEqual(r["kalshi_teams"], "AAABBB")          # away code first, home second

    def test_c10_join_keys_on_fixture(self):
        r = self.by[("Z9", "2026-11-25")]
        self.assertEqual(r["player_name"], "Zed O'Neal-Nine Jr.")
        self.assertEqual(r["player_key"], "zed oneal nine")
        self.assertEqual(r["kalshi_player_prefix"], "AAAZONEALNINE")
        r = self.by[("A1", "2026-11-25")]
        self.assertEqual((r["player_key"], r["kalshi_player_prefix"], r["kalshi_teams"]),
                         ("al one", "AAAAONE", "BBBAAA"))

    def test_c11_real_name_prefixes(self):
        self.assertEqual(dpt.kalshi_player_prefix("Karl-Anthony Towns", "NY"), "NYKKTOWNS")
        self.assertEqual(dpt.kalshi_player_prefix("Shai Gilgeous-Alexander", "OKC"),
                         "OKCSGILGEOUSALEXANDER")
        self.assertEqual(dpt.kalshi_player_prefix("Jaren Jackson Jr.", "UTAH"), "UTAJJACKSON")
        self.assertEqual(dpt.kalshi_player_prefix("Evan Mobley", "CLE"), "CLEEMOBLEY")
        self.assertEqual(dpt.kalshi_player_prefix("Victor Wembanyama", "SA"), "SASVWEMBANYAMA")
        self.assertEqual(dpt.kalshi_player_prefix("Josh Giddey", "CHI"), "CHIJGIDDEY")
        self.assertEqual(dpt.player_key("Shai Gilgeous-Alexander"), "shai gilgeous alexander")
        self.assertEqual(dpt.player_key("Jaren Jackson Jr."), "jaren jackson")
        for espn, kal in (("GS", "GSW"), ("NY", "NYK"), ("SA", "SAS"), ("UTAH", "UTA"),
                          ("NO", "NOP"), ("WSH", "WAS"), ("BOS", "BOS")):
            self.assertEqual(dpt.kalshi_team(espn), kal)

    def test_c12_inert_fields_and_key_layout(self):
        for r in self.rows:
            self.assertEqual(tuple(r.keys()), dpt.TOP_KEYS)
            self.assertEqual(len(r), 33)
            self.assertEqual(tuple(r["features"].keys()), dpt.FEATURE_KEYS)
            self.assertEqual(len(r["features"]), 27)
            self.assertIs(r["promoted"], False)
            self.assertEqual(r["action"], "NONE")
            self.assertEqual(r["leg_adjust_pp"], 0.0)
            self.assertEqual(r["max_stake_change_usd"], 0.0)
            self.assertEqual(r["schema_version"], "cla233.nba06.v1")
            self.assertEqual(r["sport"], "NBA")
            self.assertEqual(r["generated_at_utc"], self.NOW)
            self.assertEqual(len(r["applies_to"]), 15)
            for k in dpt.EXACT_KEYS:
                self.assertIsNone(r["features"][k])

    def test_c13_rounded_value_at_the_cut_does_not_raise_the_flag(self):
        a = self._asof("A1", "2026-11-25")
        a["f"]["sfd36"] = 1.74996                        # stores as 1.75, is under the cut
        r = dpt.stage_c([a], now_utc=self.NOW)[0]
        self.assertEqual(r["features"]["sfd36"], 1.75)
        self.assertEqual(r["terciles"]["fouldraw"], 1)
        self.assertNotIn("FOULDRAW_HI", r["flags"])
        self.assertNotIn("S1_NO_CEILING_WATCH", r["flags"])
        dpt.validate_row(r)

    def test_c14_cuts_are_inclusive_on_the_high_side(self):
        a = self._asof("A1", "2026-11-25")
        a["f"]["sfd36"] = 1.75
        a["f"]["drive36"] = 1.94
        a["f"]["paint36"] = 8.34
        a["o"]["opa"] = 0.0262
        r = dpt.stage_c([a], now_utc=self.NOW)[0]
        self.assertEqual(r["terciles"], {"drive": 1, "paint": 2, "fouldraw": 2})
        self.assertIn("S1_NO_CEILING_WATCH", r["flags"])
        self.assertIn("OPP_PAINT_OPEN", r["flags"])
        a["f"]["drive36"] = 3.08
        a["o"]["opa"] = -0.0214                          # needs to be strictly below
        r = dpt.stage_c([a], now_utc=self.NOW)[0]
        self.assertEqual(r["terciles"]["drive"], 2)
        self.assertNotIn("OPP_PAINT_SHUT", r["flags"])
        self.assertNotIn("OPP_PAINT_OPEN", r["flags"])

    def test_c15_rounding_is_half_away_from_zero(self):
        self.assertEqual(dpt._round_half_away(0.5), 1)
        self.assertEqual(dpt._round_half_away(-0.5), -1)
        self.assertEqual(dpt._round_half_away(2.5), 3)
        self.assertEqual(dpt._round_half_away(-2.5), -3)
        self.assertEqual(dpt._round_half_away(1.4999), 1)
        self.assertEqual(round(2.5), 2)                  # the built-in differs: do not use it
        self.assertIsNone(dpt.r4(None))
        self.assertEqual(dpt.r4(30), 30)
        self.assertEqual(dpt.r4(1.74996), 1.75)
        self.assertEqual(dpt.r4(-0.19415601444095737), -0.1942)
        self.assertEqual(dpt.r4(0.2640382317801673), 0.264)

    def test_c16_selection_rule(self):
        hist = [r for r in self.asof if r["tg"] == 0][:3]
        self.assertEqual(dpt.stage_c(hist, now_utc=self.NOW), [])
        leg = self._asof("A1", "2026-11-25")
        leg["lt"] = 1                                    # a backtest leg target
        self.assertEqual(dpt.stage_c([leg], now_utc=self.NOW), [])
        nofc = self._asof("A1", "2026-11-25")
        nofc["tgx"]["forecast_generated"] = None
        self.assertEqual(dpt.stage_c([nofc], now_utc=self.NOW), [])

    def test_c17_missing_opponent_date_counts_as_stale(self):
        a = self._asof("A1", "2026-11-25")
        a["opp_last"] = None
        r = dpt.stage_c([a], now_utc=self.NOW)[0]
        self.assertEqual(r["status"], "OK_STALE")
        self.assertIn("STALE_OPP_WINDOW", r["flags"])
        self.assertNotIn("STALE_PLAYER_WINDOW", r["flags"])
        self.assertIsNone(r["days_since_opp_game"])

    def test_c18_three_days_is_not_stale_four_is(self):
        a = self._asof("A1", "2026-11-25")
        a["last"] = "2026-11-22"
        self.assertEqual(dpt.stage_c([a], now_utc=self.NOW)[0]["status"], "OK")
        a["last"] = "2026-11-21"
        r = dpt.stage_c([a], now_utc=self.NOW)[0]
        self.assertEqual(r["status"], "OK_STALE")
        self.assertIn("STALE_PLAYER_WINDOW", r["flags"])

    def test_c19_default_timestamp_format(self):
        r = dpt.stage_c([self._asof("A1", "2026-11-25")])[0]
        self.assertTrue(re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$", r["generated_at_utc"]))

    def test_c20_golden_equals_jq_output(self):
        gold = _jsonl(os.path.join(TESTS, "out_stage_c.jsonl"))
        self.assertEqual(dpt._diff(dpt._strip_generated(self.rows),
                                   dpt._strip_generated(gold), 1e-9), [])


# ==============================================================================
# Validator
# ==============================================================================

class TestValidator(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        asof = dpt.stage_b(_fixture_rows() + _fixture_targets())
        cls.rows = dpt.stage_c(asof, now_utc="2026-12-27T14:31:29Z")
        cls.by = {(r["player_id"], r["slate_date"]): r for r in cls.rows}

    def _row(self, pid="A1", slate="2026-11-25"):
        return copy.deepcopy(self.by[(pid, slate)])

    def _rejects(self, row):
        with self.assertRaises(ValueError):
            dpt.validate_row(row)

    def test_v01_all_fixture_rows_pass(self):
        for r in self.rows:
            self.assertTrue(dpt.validate_row(r))

    def test_v02_rejects_promoted(self):
        r = self._row()
        r["promoted"] = True
        self._rejects(r)

    def test_v03_rejects_action_veto(self):
        r = self._row()
        r["action"] = "VETO"
        self._rejects(r)

    def test_v04_rejects_probability_adjustment(self):
        r = self._row()
        r["leg_adjust_pp"] = -3.0
        self._rejects(r)

    def test_v05_rejects_stake_change_in_dollars(self):
        r = self._row()
        r["max_stake_change_usd"] = 5.0
        self._rejects(r)

    def test_v06_rejects_sport_outside_scope(self):
        r = self._row()
        r["sport"] = "SOCCER"
        self._rejects(r)

    def test_v07_rejects_unknown_flag(self):
        r = self._row()
        r["flags"].append("VETO_LEG")
        self._rejects(r)

    def test_v08_rejects_extra_key(self):
        r = self._row()
        r["edge"] = 0.02
        self._rejects(r)

    def test_v09_rejects_exact_field_on_twin_row(self):
        r = self._row()
        r["features"]["drives_per36_exact"] = 12.3
        self._rejects(r)

    def test_v10_rejects_player_flag_on_thin_row(self):
        r = self._row("T1")
        r["flags"].insert(0, "DRIVER_HI")
        self._rejects(r)

    def test_v11_rejects_s1_without_fouldraw_hi(self):
        r = self._row("A3")
        r["flags"].append("S1_NO_CEILING_WATCH")
        self._rejects(r)

    def test_v12_rejects_fouldraw_hi_without_s1(self):
        r = self._row()
        r["flags"].remove("S1_NO_CEILING_WATCH")
        self._rejects(r)

    def test_v13_rejects_missing_feature_key(self):
        r = self._row()
        del r["features"]["sfd36"]
        self._rejects(r)

    def test_v14_rejects_wrong_schema_version(self):
        r = self._row()
        r["schema_version"] = "cla143_drive_paint_shadow_v1"
        self._rejects(r)


# ==============================================================================
# Exact tier (contract only; no tracking data on disk)
# ==============================================================================

class TestExactTier(unittest.TestCase):

    ROW = {"PLAYER_ID": "A1", "MIN": 360.0, "DRIVES": 120, "DRIVE_PTS": 90,
           "DRIVE_PF": 12, "PAINT_TOUCHES": 60, "date_to": "2026-11-24"}

    def test_x01_normal_row(self):
        ex = dpt.load_exact_tier([dict(self.ROW)], "2026-11-25")
        self.assertEqual(ex, {"A1": {"drives_per36_exact": 12,
                                     "paint_touches_per36_exact": 6,
                                     "drive_foul_pct_exact": 0.1,
                                     "pts_per_drive_exact": 0.75}})

    def test_x02_zero_denominators_give_null(self):
        row = dict(self.ROW, DRIVES=0, DRIVE_PTS=0, DRIVE_PF=0, PLAYER_ID=7)
        ex = dpt.load_exact_tier([row], "2026-11-25")["7"]
        self.assertEqual(ex["drives_per36_exact"], 0)
        self.assertIsNone(ex["drive_foul_pct_exact"])
        self.assertIsNone(ex["pts_per_drive_exact"])
        row = dict(self.ROW, MIN=0)
        ex = dpt.load_exact_tier([row], "2026-11-25")["A1"]
        self.assertIsNone(ex["drives_per36_exact"])
        self.assertIsNone(ex["paint_touches_per36_exact"])
        self.assertEqual(ex["drive_foul_pct_exact"], 0.1)

    def test_x03_snapshot_not_before_the_slate_is_rejected(self):
        with self.assertRaises(ValueError):
            dpt.load_exact_tier([dict(self.ROW, date_to="2026-11-25")], "2026-11-25")
        with self.assertRaises(ValueError):
            dpt.load_exact_tier([dict(self.ROW, date_to="2026-11-26")], "2026-11-25")
        with self.assertRaises(ValueError):
            dpt.load_exact_tier([dict(self.ROW, date_to=None)], "2026-11-25")

    def test_x04_apply_keeps_flags_and_inert_fields(self):
        asof = dpt.stage_b(_fixture_rows() + _fixture_targets())
        rows = dpt.stage_c(asof, now_utc="2026-12-27T14:31:29Z")
        base = [r for r in rows if r["player_id"] == "A1" and r["slate_date"] == "2026-11-25"][0]
        ex = dpt.load_exact_tier([dict(self.ROW)], "2026-11-25")
        new = dpt.apply_exact_tier(base, ex)
        self.assertEqual(new["tier"], "tracking_exact")
        self.assertEqual(new["features"]["drives_per36_exact"], 12)
        self.assertEqual(new["features"]["pts_per_drive_exact"], 0.75)
        self.assertEqual(new["flags"], base["flags"])
        self.assertEqual(new["terciles"], base["terciles"])
        self.assertEqual(new["status"], base["status"])
        self.assertIs(new["promoted"], False)
        self.assertEqual((new["action"], new["leg_adjust_pp"], new["max_stake_change_usd"]),
                         ("NONE", 0.0, 0.0))
        self.assertTrue(dpt.validate_row(new))
        self.assertEqual(base["tier"], "pbp_twin")               # input untouched
        self.assertIsNone(base["features"]["drives_per36_exact"])
        other = [r for r in rows if r["player_id"] == "A3"][0]
        self.assertEqual(dpt.apply_exact_tier(other, ex), other)  # player absent: unchanged


# ==============================================================================
# Target builder, guards, self-test
# ==============================================================================

class TestTargetsAndGuards(unittest.TestCase):

    def test_t01_build_slate_targets(self):
        scoreboard = {"events": [{"id": "E1", "date": "2026-11-26T00:30Z", "competitions": [
            {"competitors": [{"homeAway": "home", "team": {"abbreviation": "AAA"}},
                             {"homeAway": "away", "team": {"abbreviation": "BBB"}}]}]}]}
        predictions = {"generated": "2026-11-25T08:00:00+00:00",
                       "injuries_asof": "2026-11-25T08:00:30Z",
                       "players": {
                           "al one": {"athlete_id": "A1", "display": "Al One", "team": "AAA",
                                      "event_id": "E1", "injury_effective_status": "Not listed",
                                      "projected_minutes": 30.5},
                           "new guy": {"athlete_id": "N1", "display": "New Guy", "team": "BBB",
                                       "event_id": "E1", "injury_effective_status": "Out",
                                       "projected_minutes": 0.0},
                           "elsewhere": {"athlete_id": "Q1", "display": "Else Where", "team": "CCC",
                                         "event_id": "E2", "injury_effective_status": "Not listed",
                                         "projected_minutes": 20.0}}}
        t = dpt.build_slate_targets(scoreboard, predictions, _fixture_rows())
        self.assertEqual(len(t), 2)                       # E2 is not on the scoreboard
        self.assertEqual(t[0], {"tg": 1, "g": "E1", "dt": "2026-11-26T00:30Z",
                                "slate": "2026-11-25", "id": "A1", "nm": "Al One", "t": "AAA",
                                "opp": "BBB", "ha": "home", "pos": "G", "pos_known": True,
                                "inj": "Not listed", "pm": 30.5,
                                "forecast_generated": "2026-11-25T08:00:00+00:00"})
        self.assertEqual((t[1]["id"], t[1]["opp"], t[1]["ha"], t[1]["pos"], t[1]["pos_known"]),
                         ("N1", "AAA", "away", "F", False))
        self.assertEqual(list(t[0].keys()),
                         ["tg", "g", "dt", "slate", "id", "nm", "t", "opp", "ha", "pos",
                          "pos_known", "inj", "pm", "forecast_generated"])

    def test_t02_targets_flow_through_to_pos_defaulted(self):
        scoreboard = {"events": [{"id": "E1", "date": "2026-11-26T00:30Z", "competitions": [
            {"competitors": [{"homeAway": "home", "team": {"abbreviation": "AAA"}},
                             {"homeAway": "away", "team": {"abbreviation": "BBB"}}]}]}]}
        predictions = {"generated": "2026-11-25T08:00:00+00:00", "players": {
            "new guy": {"athlete_id": "N1", "display": "New Guy", "team": "BBB", "event_id": "E1",
                        "injury_effective_status": "Not listed", "projected_minutes": 9.0}}}
        hist = _fixture_rows()
        t = dpt.build_slate_targets(scoreboard, predictions, hist)
        rows = dpt.stage_c(dpt.stage_b(hist + t), now_utc="2026-11-25T09:00:00Z")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "NO_HISTORY")
        self.assertIn("POS_DEFAULTED", rows[0]["flags"])
        self.assertEqual(rows[0]["kalshi_teams"], "BBBAAA")
        self.assertTrue(dpt.validate_row(rows[0]))

    def test_t03_output_path_guard(self):
        with self.assertRaises(ValueError):
            dpt._check_out_path("/tmp/shadow.jsonl")
        with self.assertRaises(ValueError):
            dpt._check_out_path(os.path.join(HERE, "shadow.db"))
        ok = dpt._check_out_path(os.path.join(HERE, "shadow_test_never_written.jsonl"))
        self.assertTrue(ok.endswith("shadow_test_never_written.jsonl"))

    def test_t04_database_guard(self):
        for bad in ("/x/master.db", "/x/pm.db-wal", "/x/snapshots.db-shm", "/x/a.sqlite"):
            with self.assertRaises(ValueError):
                dpt._guard_input(bad)
        self.assertEqual(dpt._guard_input("a.json"), "a.json")

    def test_t05_module_never_imports_sqlite(self):
        with open(os.path.join(HERE, "drive_paint_touches.py"), "r", encoding="utf-8") as fh:
            src = fh.read()
        self.assertIsNone(re.search(r"^\s*(import|from)\s+sqlite3", src, flags=re.M))
        self.assertNotIn("sqlite3", sys.modules.get("drive_paint_touches").__dict__)

    def test_t06_jq_style_number_printing(self):
        line = dpt._dumps({"a": 30.0, "b": 1.5, "leg_adjust_pp": 0.0, "c": [2.0, None, True]})
        self.assertEqual(line, '{"a":30,"b":1.5,"leg_adjust_pp":0.0,"c":[2,null,true]}')

    def test_t07_diff_helper(self):
        self.assertEqual(dpt._diff({"a": 1, "b": [1.0, None]}, {"a": 1.0, "b": [1, None]}), [])
        self.assertEqual(len(dpt._diff({"a": True}, {"a": 1})), 1)       # bool is not a number
        self.assertEqual(len(dpt._diff({"a": 1, "b": 2}, {"b": 2, "a": 1})), 1)   # key order
        self.assertEqual(dpt._diff(1.0, 1.0 + 1e-12, 1e-9), [])
        self.assertEqual(len(dpt._diff(1.0, 1.1, 1e-9)), 1)

    def test_t08_selftest_returns_zero(self):
        self.assertEqual(dpt.selftest(), 0)


# ==============================================================================
# Real data (skipped when the files are not present)
# ==============================================================================

class TestRealData(unittest.TestCase):

    SUMMARY = os.path.join(REPO, "data", "raw", "nba_v2", "summary", "401910089.json")
    STAGE_A = os.path.join(HERE, "stage_a_pg.jsonl")
    TARGETS = os.path.join(HERE, "targets_2026-12-27.jsonl")
    SHADOW = os.path.join(HERE, "shadow_nba06_2026-12-27.jsonl")

    def test_r01_stage_a_matches_jq_on_a_real_game(self):
        if not (os.path.exists(self.SUMMARY) and os.path.exists(self.STAGE_A)):
            self.skipTest("real summary or stage_a_pg.jsonl not present")
        got = dpt.stage_a(_json(self.SUMMARY))
        gold = [r for r in _jsonl(self.STAGE_A) if r["g"] == "401910089"]
        self.assertGreater(len(gold), 15)
        self.assertEqual(dpt._diff(got, gold, 0.0), [])

    def test_r02_every_real_shadow_row_validates(self):
        if not os.path.exists(self.SHADOW):
            self.skipTest("shadow file not present")
        rows = _jsonl(self.SHADOW)
        self.assertEqual(len(rows), 424)
        for r in rows:
            self.assertTrue(dpt.validate_row(r))
        self.assertEqual(len({(r["espn_event_id"], r["player_id"]) for r in rows}), 424)
        self.assertEqual(sum(1 for r in rows if "POS_DEFAULTED" in r["flags"]), 32)

    def test_r03_stage_b_and_c_reproduce_the_real_shadow_file(self):
        if not (os.path.exists(self.STAGE_A) and os.path.exists(self.TARGETS)
                and os.path.exists(self.SHADOW)):
            self.skipTest("real extracts not present")
        asof = dpt.stage_b(_jsonl(self.STAGE_A) + _jsonl(self.TARGETS))
        got = dpt.stage_c(asof, now_utc="x")
        gold = _jsonl(self.SHADOW)
        self.assertEqual(len(got), len(gold))
        self.assertEqual(dpt._diff(dpt._strip_generated(got), dpt._strip_generated(gold), 1e-9), [])


if __name__ == "__main__":
    unittest.main()
