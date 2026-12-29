#!/usr/bin/env python3
"""Unit tests for opp_block_rate.py (CLA-240, NHL opponent shot-blocking rate).

Written 2026-12-27. NOT executed in the research runner (python3 refused).
Two kinds of test:
  * golden parity: the Python stages must reproduce the outputs of the inline
    jq stages saved in tests/out_stage_a.jsonl, out_stage_b.jsonl and
    out_stage_c.jsonl (parsed JSON, floats within 1e-9, key order ignored);
  * hand-computed examples that do not read the goldens.

Run from this folder:  python3 -m unittest -v test_opp_block_rate
Stdlib only. Reads the fixture files under tests/ and nothing else.
"""

import copy
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import opp_block_rate as obr  # noqa: E402

TESTS = os.path.join(HERE, "tests")


def rows(name):
    return obr.read_rows(os.path.join(TESTS, name))


def run_a():
    return obr.stage_a(rows("fixture_pbp.json")[0])


def run_b():
    return obr.stage_b(rows("fixture_stage_a_rows.jsonl") + rows("fixture_targets.jsonl"))


def run_c():
    return [x for x in (obr.stage_c(r) for r in run_b()) if x is not None]


def pl(b_rows, d, pid, team):
    hits = [r for r in b_rows if r["k"] == "pl" and r["d"] == d and r["id"] == pid and r["t"] == team]
    assert len(hits) == 1, "expected one pl row for %s %s %s, got %d" % (d, pid, team, len(hits))
    return hits[0]


def shadow(c_rows, d, pid, team):
    hits = [r for r in c_rows
            if r["slate_date"] == d and r["player_id"] == pid and r["team"] == team]
    assert len(hits) == 1, "expected one shadow row for %s %s %s, got %d" % (d, pid, team, len(hits))
    return hits[0]


class TestHelpers(unittest.TestCase):

    def test_jq_round_halves_go_away_from_zero(self):
        self.assertEqual(obr.jq_round(0.5), 1.0)
        self.assertEqual(obr.jq_round(1.5), 2.0)
        self.assertEqual(obr.jq_round(2.5), 3.0)      # Python round(2.5) is 2
        self.assertEqual(obr.jq_round(-0.5), -1.0)
        self.assertEqual(obr.jq_round(-2.5), -3.0)
        self.assertEqual(obr.jq_round(2.4), 2.0)
        self.assertEqual(obr.jq_round(-2.4), -2.0)
        self.assertEqual(obr.jq_round(0.49999999999999994), 0.0)

    def test_r4(self):
        self.assertIsNone(obr.r4(None))
        self.assertEqual(obr.r4(2.5e-05), 0.0)        # 0.25 rounds down
        self.assertEqual(obr.r4(0.946009), 0.946)
        self.assertEqual(obr.r4(1.23456), 1.2346)
        self.assertEqual(obr.r4(-1.23456), -1.2346)
        self.assertEqual(obr.r4(1.125), 1.125)
        # 0.00005 * 10000 lands on exactly 0.5 on IEEE doubles; if it does, the
        # half must go up (banker rounding would give 0.0).
        if 0.00005 * 10000 == 0.5:
            self.assertEqual(obr.r4(0.00005), 0.0001)
            self.assertEqual(obr.r4(-0.00005), -0.0001)

    def test_alt_matches_jq_alternative(self):
        self.assertEqual(obr.alt(None, 7), 7)
        self.assertEqual(obr.alt(False, 7), 7)
        self.assertEqual(obr.alt(0, 7), 0)            # 0 is not missing in jq
        self.assertEqual(obr.alt("", "x"), "")
        self.assertEqual(obr.alt(None, None, 3), 3)

    def test_tostr(self):
        self.assertEqual(obr.tostr(8478569), "8478569")
        self.assertEqual(obr.tostr(8478569.0), "8478569")
        self.assertEqual(obr.tostr("f1"), "f1")

    def test_tilt_identity_and_normalisation(self):
        p = [0.2, 0.3, 0.3, 0.2]
        same = obr.tilt(p, 1.0)
        for a, b in zip(same, p):
            self.assertAlmostEqual(a, b, places=12)
        down = obr.tilt(p, 0.9)
        self.assertAlmostEqual(sum(down), 1.0, places=12)
        self.assertLess(obr.pmf_mean(down), obr.pmf_mean(p))
        up = obr.tilt(p, 1.1)
        self.assertAlmostEqual(sum(up), 1.0, places=12)
        self.assertGreater(obr.pmf_mean(up), obr.pmf_mean(p))

    def test_tilt_hand_value(self):
        # F = (1 - 0.2205 * 1.125 - 0.2690) / (1 - 0.2205 - 0.2690) = 0.946009...
        f = (1 - 0.2205 * 1.125 - 0.2690) / (1 - 0.2205 - 0.2690)
        self.assertAlmostEqual(f, 0.9460088, places=6)
        t = obr.tilt([0.2, 0.3, 0.3, 0.2], f)
        self.assertAlmostEqual(obr.ge(t, 1), 0.782987, places=5)

    def test_ge_and_mean(self):
        p = [0.5, 0.25, 0.25]
        self.assertAlmostEqual(obr.ge(p, 0), 1.0)
        self.assertAlmostEqual(obr.ge(p, 1), 0.5)
        self.assertAlmostEqual(obr.ge(p, 2), 0.25)
        self.assertEqual(obr.ge(p, 3), 0)             # beyond the pmf
        self.assertAlmostEqual(obr.pmf_mean(p), 0.75)

    def test_strength(self):
        self.assertEqual(obr.strength("h", "1551"), "ev")
        self.assertEqual(obr.strength("a", "1551"), "ev")
        self.assertEqual(obr.strength("a", "1541"), "pp")   # away 5 skaters, home 4
        self.assertEqual(obr.strength("h", "1541"), "sh")
        self.assertEqual(obr.strength("a", "1451"), "sh")   # away 4 skaters, home 5
        self.assertEqual(obr.strength("h", "1451"), "pp")
        self.assertEqual(obr.strength("a", "0651"), "ot")   # away net empty
        self.assertEqual(obr.strength("h", "0651"), "ot")

    def test_side_sums(self):
        x = obr.side({"ev_s": 20, "ev_m": 12, "ev_b": 18, "pp_s": 4, "pp_m": 2, "pp_b": 2,
                      "pp_tb": 2, "F_s": 16, "F_m": 10, "F_b": 10, "F_tb": 2,
                      "D_s": 8, "D_m": 4, "D_b": 10, "D_tb": 0})
        self.assertEqual((x["s"], x["m"], x["b"], x["tb"], x["att"]), (24, 14, 20, 2, 60))
        self.assertEqual((x["ev_att"], x["ev_b"]), (50, 18))
        self.assertEqual((x["F_att"], x["F_b"], x["D_att"], x["D_b"]), (38, 10, 22, 10))
        self.assertEqual(obr.side(None)["att"], 0)

    def test_read_rows_refuses_databases(self):
        for name in ("master.db", "pm.db-wal", "snapshots.db-shm", "x.sqlite"):
            with self.assertRaises(ValueError):
                obr.read_rows(os.path.join(TESTS, name))


class TestStageA(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.a = run_a()

    def test_header(self):
        a = self.a
        self.assertEqual((a["ga"], a["g"], a["d"], a["h"], a["a"]), (1, "9001", "2026-11-20", "AAA", "BBB"))
        self.assertEqual((a["hg"], a["ag"]), (1, 1))

    def test_unknown_shooter_and_shootout(self):
        # one roster-less shooter is counted; the shootout shot is dropped
        self.assertEqual(self.a["unk"], 1)

    def test_home_counts(self):
        self.assertEqual(self.a["H"], {"ev_s": 1, "F_s": 2, "evT_s": 1, "p12_s": 1, "ev_b": 1,
                                       "D_b": 1, "evR_b": 1, "p12_b": 1, "ev_m": 1, "F_m": 1,
                                       "evR_m": 1, "pp_s": 1})

    def test_away_counts(self):
        self.assertEqual(self.a["A"], {"pp_s": 1, "F_s": 1, "p12_s": 1, "ev_tb": 1, "F_tb": 1,
                                       "evL_tb": 1, "p12_tb": 1, "ot_s": 1, "D_s": 1, "ev_b": 1,
                                       "F_b": 1, "evT_b": 1, "sh_b": 1, "D_b": 1})

    def test_teammate_block_is_not_an_opponent_block(self):
        self.assertEqual(self.a["A"].get("ev_tb"), 1)
        self.assertEqual(self.a["A"].get("ev_b"), 1)

    def test_player_rows(self):
        p = self.a["P"]
        self.assertEqual([x["id"] for x in p], ["101", "102", "104", "201", "202"])
        by = dict((x["id"], x) for x in p)
        self.assertEqual(by["102"]["bm"], 1)
        self.assertEqual(by["202"]["bm"], 1)
        self.assertEqual(sum(x["bm"] for x in p), 2)   # missing blocker and teammate block earn none
        self.assertEqual((by["101"]["s"], by["101"]["m"], by["101"]["b"]), (2, 1, 0))
        self.assertEqual((by["201"]["s"], by["201"]["b"], by["201"]["tb"]), (1, 1, 1))
        self.assertEqual((by["104"]["s"], by["104"]["m"], by["104"]["b"], by["104"]["tb"]), (0, 0, 0, 0))
        self.assertEqual(by["102"]["pos"], "D")
        self.assertEqual(by["201"]["t"], "BBB")


class TestStageB(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.b = run_b()

    def test_row_counts(self):
        kinds = [r["k"] for r in self.b]
        self.assertEqual(kinds.count("td"), 26)
        self.assertEqual(kinds.count("def"), 24)
        self.assertEqual(kinds.count("pl"), 8)

    def test_first_date_has_no_state(self):
        first = [r for r in self.b if r["k"] == "def" and r["d"] == "2026-11-01"]
        self.assertEqual(len(first), 2)
        self.assertTrue(all(r["f"] is None for r in first))
        self.assertFalse([r for r in self.b if r["k"] == "td" and r["d"] == "2026-11-01"])

    def test_def_row_realised_counts(self):
        r = [x for x in self.b if x["k"] == "def" and x["def"] == "AAA"][0]["r"]
        self.assertEqual((r["att"], r["b"], r["tb"], r["s"], r["m"]), (60, 20, 2, 24, 14))
        first = [x for x in self.b if x["k"] == "def"][0]
        self.assertEqual((first["def"], first["sh"], first["sh_ha"]), ("BBB", "AAA", "home"))

    def test_index_after_ten_games(self):
        r = pl(self.b, "2026-11-11", "f1", "BBB")
        of = r["of"]
        self.assertEqual((of["n"], of["af"], of["bk"]), (10, 600, 200))
        self.assertAlmostEqual(of["idx"], 1.125, places=9)
        self.assertAlmostEqual(of["idx_cal"], 1.0833333333, places=9)
        self.assertAlmostEqual(of["idx_F"], 1.1217948718, places=9)
        self.assertAlmostEqual(of["sfa"], 0.9444444444, places=9)
        self.assertEqual((r["own"]["gp"], r["own"]["b"]), (10, 20))

    def test_low_block_defence(self):
        of = pl(self.b, "2026-11-11", "h1", "AAA")["of"]
        self.assertAlmostEqual(of["idx"], 0.875, places=9)
        self.assertAlmostEqual(of["idx_cal"], 0.9166666667, places=9)
        self.assertAlmostEqual(of["sfa"], 1.0555555556, places=9)

    def test_same_date_game_is_excluded(self):
        of = pl(self.b, "2026-11-12", "f1", "BBB")["of"]
        self.assertEqual((of["n"], of["af"]), (11, 660))
        self.assertAlmostEqual(of["idx"], 1.1309523810, places=9)

    def test_box_only_game_counted_once_and_moves_shots_allowed_only(self):
        of = pl(self.b, "2026-11-14", "h1", "AAA")["of"]
        self.assertEqual((of["n"], of["nb"], of["af"]), (12, 1, 720))
        self.assertAlmostEqual(of["sfa"], 1.0676328502, places=9)
        self.assertEqual((of["bkb"], of["sfb"]), (5, 33))

    def test_unknown_player_and_team(self):
        r = pl(self.b, "2026-11-14", "z9", "CCC")
        self.assertIsNone(r["own"])
        self.assertIsNone(r["of"])

    def test_player_state_follows_latest_team(self):
        r = pl(self.b, "2026-11-14", "f1", "AAA")
        self.assertEqual(r["own"]["t"], "BBB")
        self.assertEqual(r["own"]["gpb"], 1)
        self.assertEqual(r["own"]["gp"], 12)

    def test_input_rows_are_not_mutated(self):
        src = rows("fixture_stage_a_rows.jsonl") + rows("fixture_targets.jsonl")
        before = copy.deepcopy(src)
        obr.stage_b(src)
        self.assertEqual(src, before)

    def test_league_only_state_gives_neutral_index(self):
        lg = obr._zero()
        x = obr.side({"ev_s": 30, "ev_m": 14, "ev_b": 12, "ev_tb": 4, "F_s": 20, "F_m": 10,
                      "F_b": 6, "F_tb": 2, "D_s": 10, "D_m": 4, "D_b": 6, "D_tb": 2})
        obr._upd(lg, x, "2026-11-01")
        f = obr.feat(obr._zero(), lg)
        for key in ("idx", "idx_cal", "idx_ev", "idx_D", "idx_F", "idx_l10", "sfa", "afa"):
            self.assertAlmostEqual(f[key], 1.0, places=12)
        self.assertIsNone(obr.feat(None, lg))
        self.assertIsNone(obr.feat(obr._zero(), obr._zero()))


class TestStageC(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.c = run_c()

    def test_every_row_is_log_only_and_valid(self):
        self.assertEqual(len(self.c), 8)
        for row in self.c:
            self.assertEqual(row["action"], "log_only")
            self.assertEqual(row["schema"], "cla240.nhl02.v1")
            self.assertEqual(obr.validate_shadow_row(row), [])
            self.assertEqual(len(row), 25)

    def test_forward_against_high_block_defence(self):
        r = shadow(self.c, "2026-11-11", "f1", "BBB")
        self.assertEqual(r["status"], "OK")
        self.assertEqual(r["opp_def"]["block_label"], "high_block")
        self.assertEqual(r["opp_def"]["opp_block_idx"], 1.125)
        self.assertEqual(r["opp_def"]["opp_block_idx_cal"], 1.0833)
        self.assertEqual(r["opp_def"]["games_pbp"], 10)
        self.assertEqual(r["sog_tilt"], 0.946)
        self.assertEqual(r["sog_tilt_cal"], 0.964)
        rung = r["sog"]["rungs"][0]
        self.assertEqual((rung["k"], rung["p_prod"], rung["p_tilt"], rung["p_tilt_cal"]),
                         (1, 0.8, 0.783, 0.7888))
        self.assertEqual(r["player_profile"]["own_block_share"], 0.2769)
        self.assertEqual(r["flags"], ["HIGH_BLOCK_OPP"])
        self.assertEqual(r["consumers"]["dabble16"]["sog_lean"], "less")
        self.assertFalse(r["consumers"]["parlay_builder"]["s1_watch"])

    def test_defenceman_uses_defence_priors(self):
        r = shadow(self.c, "2026-11-11", "d1", "BBB")
        self.assertEqual(r["pos"], "D")
        self.assertEqual(r["sog_tilt"], 0.8884)
        self.assertEqual(r["sog_tilt_cal"], 0.9256)
        self.assertIsNone(r["sog"])
        self.assertEqual(r["flags"], ["HIGH_BLOCK_OPP", "FORECAST_MISSING"])

    def test_leaky_low_block_flag(self):
        r = shadow(self.c, "2026-11-11", "h1", "AAA")
        self.assertEqual(r["opp_def"]["block_label"], "low_block")
        self.assertTrue(r["opp_def"]["leaky_low_block"])
        self.assertEqual(r["sog_tilt"], 1.054)
        self.assertEqual(r["sog_tilt_cal"], 1.036)
        self.assertEqual(r["sog"]["rungs"][0]["p_tilt"], 0.5131)
        self.assertEqual(r["sog"]["rungs"][0]["p_tilt_cal"], 0.5088)
        self.assertEqual(r["flags"], ["LOW_BLOCK_OPP", "S1_LEAKY_LOW_BLOCK"])
        self.assertTrue(r["consumers"]["parlay_builder"]["s1_watch"])
        self.assertEqual(r["consumers"]["parlay_builder"]["if_promoted"],
                         "switch_to_player_in_other_game")
        self.assertEqual(r["consumers"]["parlay_builder"]["prot_yes_effect"], "none")
        self.assertEqual(r["consumers"]["dabble16"]["sog_lean"], "more")
        self.assertTrue(r["consumers"]["prebet_audit"]["leaky_low_block"])

    def test_thin_opponent_sample_gives_no_tilt(self):
        r = shadow(self.c, "2026-11-10", "f1", "BBB")
        self.assertEqual(r["status"], "THIN_OPP_SAMPLE")
        self.assertIsNone(r["sog_tilt"])
        self.assertIsNone(r["sog_tilt_cal"])
        self.assertIsNone(r["opp_def"]["block_label"])
        self.assertFalse(r["opp_def"]["leaky_low_block"])
        self.assertEqual(r["opp_def"]["games_pbp"], 9)
        self.assertEqual(r["flags"], ["THIN_OPP_SAMPLE", "FORECAST_MISSING"])
        self.assertIsNone(r["consumers"]["dabble16"]["sog_lean"])

    def test_same_date_exclusion_reaches_the_shadow_row(self):
        r = shadow(self.c, "2026-11-12", "f1", "BBB")
        self.assertEqual((r["opp_def"]["games_pbp"], r["opp_def"]["att_faced"]), (11, 660))

    def test_stale_window(self):
        r = shadow(self.c, "2026-11-14", "h1", "AAA")
        self.assertEqual(r["status"], "OK_STALE")
        self.assertEqual((r["opp_def"]["games_pbp"], r["opp_def"]["games_box_only"]), (12, 1))
        self.assertEqual(r["opp_def"]["opp_sog_allowed_idx"], 1.0676)
        self.assertEqual(r["flags"], ["LOW_BLOCK_OPP", "S1_LEAKY_LOW_BLOCK", "STALE_OPP_WINDOW",
                                      "STALE_PLAYER_WINDOW", "FORECAST_MISSING"])

    def test_no_history(self):
        r = shadow(self.c, "2026-11-14", "z9", "CCC")
        self.assertEqual(r["status"], "NO_OPP_HISTORY")
        self.assertIsNone(r["opp_def"])
        self.assertIsNone(r["player_profile"])
        self.assertEqual(r["pos"], "F")
        self.assertIs(r["pos_known"], False)
        self.assertEqual(r["flags"], ["NO_OPP_HISTORY", "NO_PLAYER_HISTORY", "POS_DEFAULTED",
                                      "FORECAST_MISSING"])
        self.assertIsNone(r["sog_tilt"])

    def test_team_changed(self):
        r = shadow(self.c, "2026-11-14", "f1", "AAA")
        self.assertIn("TEAM_CHANGED", r["flags"])
        self.assertIn("STALE_PLAYER_WINDOW", r["flags"])

    def test_non_target_rows_are_skipped(self):
        self.assertIsNone(obr.stage_c({"k": "td", "d": "2026-11-02", "t": "AAA", "f": None}))
        self.assertIsNone(obr.stage_c({"k": "def"}))


class TestValidator(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.good = shadow(run_c(), "2026-11-11", "f1", "BBB")

    def mutated(self, **changes):
        row = copy.deepcopy(self.good)
        row.update(changes)
        return row

    def test_good_row(self):
        self.assertEqual(obr.validate_shadow_row(self.good), [])

    def test_missing_key(self):
        row = copy.deepcopy(self.good)
        del row["opp_def"]
        self.assertTrue(obr.validate_shadow_row(row))

    def test_bad_status_action_and_flags(self):
        self.assertTrue(obr.validate_shadow_row(self.mutated(status="FINE")))
        self.assertTrue(obr.validate_shadow_row(self.mutated(action="apply")))
        self.assertTrue(obr.validate_shadow_row(self.mutated(flags=["MADE_UP"])))

    def test_tilt_must_be_null_exactly_when_not_ok(self):
        self.assertTrue(obr.validate_shadow_row(self.mutated(sog_tilt=None)))
        self.assertTrue(obr.validate_shadow_row(self.mutated(status="THIN_OPP_SAMPLE")))

    def test_rung_probabilities(self):
        row = copy.deepcopy(self.good)
        row["sog"]["rungs"][2]["p_prod"] = 0.99       # rises above rung 2
        self.assertTrue(obr.validate_shadow_row(row))
        row = copy.deepcopy(self.good)
        row["sog"]["rungs"][0]["p_tilt"] = 1.2
        self.assertTrue(obr.validate_shadow_row(row))


class TestTargetsAndBox(unittest.TestCase):

    SCHEDULE = {"gameWeek": [{"date": "2026-12-27", "games": [
        {"id": 2026020700, "startTimeUTC": "2026-12-28T00:00:00Z",
         "homeTeam": {"abbrev": "TBL"}, "awayTeam": {"abbrev": "NJD"}}]}]}
    PREDICTIONS = {"generated": "2026-12-27T08:00:00+00:00", "date": "2026-12-27", "players": {
        "a": {"display": "Home Skater", "team": "TB", "athlete_id": 11, "event_id": 2026020700,
              "markets": {"player_shots_on_goal": {"mean": 2.0, "pmf": [0.2, 0.3, 0.5],
                                                   "features_asof": "2026-12-22"},
                          "player_points": {"pmf": [0.6, 0.4]}}},
        "b": {"display": "Road Skater", "team": "NJ", "athlete_id": "12", "event_id": "2026020700",
              "markets": {}},
        "c": {"display": "Other Game", "team": "BOS", "athlete_id": 13, "event_id": 1, "markets": {}}}}

    def test_build_targets(self):
        t = obr.build_targets(self.SCHEDULE, self.PREDICTIONS)
        self.assertEqual(len(t), 2)                    # the player without a scheduled game is dropped
        home, road = t
        self.assertEqual((home["t"], home["opp"], home["ha"]), ("TBL", "NJD", "home"))
        self.assertEqual((road["t"], road["opp"], road["ha"]), ("NJD", "TBL", "away"))
        self.assertEqual((home["tg"], home["lt"], home["d"], home["g"], home["id"]),
                         (1, 0, "2026-12-27", "2026020700", "11"))
        self.assertEqual(home["sp"], [0.2, 0.3, 0.5])
        self.assertEqual(home["fa"], "2026-12-22")
        self.assertIsNone(road["sp"])
        self.assertEqual(home["pgen"], "2026-12-27T08:00:00+00:00")

    def test_box_lite(self):
        box = {"id": 2026020601, "gameDate": "2026-12-26", "gameState": "OFF",
               "startTimeUTC": "2026-12-26T23:00:00Z",
               "homeTeam": {"abbrev": "FLA", "score": 4, "sog": 42},
               "awayTeam": {"abbrev": "TBL", "score": 1, "sog": 16},
               "playerByGameStats": {
                   "homeTeam": {"forwards": [{"playerId": 1, "name": {"default": "A. One"},
                                              "position": "L", "sog": 7, "points": 1, "goals": 1,
                                              "assists": 0, "blockedShots": 0, "toi": "17:53"}],
                                "defense": [{"playerId": 2, "name": {"default": "B. Two"},
                                             "position": "D", "blockedShots": 3}], "goalies": []},
                   "awayTeam": {"forwards": [], "defense": [], "goalies": []}}}
        row = obr.box_lite(box)
        self.assertEqual((row["gb"], row["g"], row["h"], row["a"], row["hsog"], row["asog"]),
                         (1, "2026020601", "FLA", "TBL", 42, 16))
        self.assertEqual([p["id"] for p in row["P"]], ["1", "2"])
        self.assertEqual((row["P"][1]["pos"], row["P"][1]["blk"], row["P"][1]["sog"]), ("D", 3, 0))
        live = dict(box, gameState="LIVE")
        self.assertIsNone(obr.box_lite(live))


class TestGoldenParity(unittest.TestCase):
    """The jq stages are the executed reference; Python must reproduce them."""

    def test_stage_a(self):
        self.assertEqual(obr.json_diff([run_a()], rows("out_stage_a.jsonl")), [])

    def test_stage_b(self):
        self.assertEqual(obr.json_diff(run_b(), rows("out_stage_b.jsonl")), [])

    def test_stage_c(self):
        self.assertEqual(obr.json_diff(run_c(), rows("out_stage_c.jsonl")), [])

    def test_stage_c_on_jq_stage_b_rows(self):
        c = [x for x in (obr.stage_c(r) for r in rows("out_stage_b.jsonl")) if x is not None]
        self.assertEqual(obr.json_diff(c, rows("out_stage_c.jsonl")), [])

    def test_selftest_exit_code(self):
        self.assertEqual(obr.selftest(), 0)


if __name__ == "__main__":
    unittest.main()
