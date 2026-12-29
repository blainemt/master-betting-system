#!/usr/bin/env python3
"""Unit tests for en_toi_share.py (CLA-248 / NHL-10).

STATUS: NOT executed in the research runner (python3 is refused there). The
expected files under tests/ were produced by the jq stage programs, which did
run; these tests assert that the Python port reproduces them.

Run:  python3 -m unittest test_en_toi_share -v   (from this folder)
"""

import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TESTS = os.path.join(HERE, "tests")
sys.path.insert(0, HERE)

import en_toi_share as m  # noqa: E402


def load_one(name):
    with open(os.path.join(TESTS, name), "r", encoding="utf-8") as handle:
        return json.load(handle)


def load_stream(name):
    return m.read_json_stream(os.path.join(TESTS, name))


class DeepMixin:
    def assert_close(self, got, want, tol=1e-9, path="$"):
        if isinstance(want, dict):
            self.assertIsInstance(got, dict, path)
            self.assertEqual(sorted(got), sorted(want), path)
            for key in want:
                self.assert_close(got[key], want[key], tol, path + "." + str(key))
        elif isinstance(want, list):
            self.assertIsInstance(got, list, path)
            self.assertEqual(len(got), len(want), path)
            for i, (g, w) in enumerate(zip(got, want)):
                self.assert_close(g, w, tol, "%s[%d]" % (path, i))
        elif isinstance(want, bool) or want is None or isinstance(want, str):
            self.assertEqual(got, want, path)
        else:
            self.assertFalse(isinstance(got, bool), path)
            self.assertIsInstance(got, (int, float), path)
            self.assertLessEqual(abs(got - want), tol, path)


def keyed(rows):
    return {(r["kind"], r.get("team") or r.get("p") or ""): r for r in rows}


class Stage1Fixture(DeepMixin, unittest.TestCase):
    def setUp(self):
        self.got = m.stage1_game(load_one("fixture_pbp_game.json"))
        self.want = load_one("expected_stage1_fixture.json")

    def test_equals_jq_output(self):
        self.assert_close(self.got, self.want)

    def test_seconds(self):
        self.assertEqual(self.got["S"], {"apA": 110, "hpA": 5, "apL": 110, "hpL": 0})

    def test_parts(self):
        by_id = {r["p"]: r for r in self.got["P"]}
        self.assertEqual((by_id[103]["g_eo"], by_id[103]["s_eo"], by_id[101]["a_eo"],
                          by_id[102]["s_eo"]), (1, 1, 1, 1))
        self.assertEqual((by_id[205]["g_xo"], by_id[205]["s_xo"], by_id[201]["a_xo"],
                          by_id[202]["s_xo"]), (1, 1, 1, 1))

    def test_shootout_ignored(self):
        by_id = {r["p"]: r for r in self.got["P"]}
        self.assertEqual(by_id[201]["g"], 1)
        self.assertEqual((self.got["hg"], self.got["ag"], self.got["lpt"]), (4, 2, "SO"))
        self.assertEqual(self.got["m55"], [3, 1])

    def test_goalies_dropped(self):
        self.assertEqual(sorted(r["p"] for r in self.got["P"]),
                         [101, 102, 103, 104, 105, 106, 201, 202, 203, 204, 205, 206])


class Stage1bFixture(DeepMixin, unittest.TestCase):
    def setUp(self):
        self.got = m.stage1b_box(load_one("fixture_box_game.json"))

    def test_equals_jq_output(self):
        self.assert_close(self.got, load_one("expected_stage1b_fixture.json"))

    def test_box_matches_pbp(self):
        pbp = load_one("expected_stage1_fixture.json")
        self.assertEqual(self.got["B"]["ap"], pbp["S"]["apA"])
        self.assertEqual(self.got["B"]["hp"], pbp["S"]["hpA"])
        home_en_goals = sum(r.get("g_eo", 0) for r in pbp["P"] if r["sd"] == "h")
        self.assertEqual(self.got["B"]["heng"], home_en_goals)

    def test_seconds_formula(self):
        self.assertEqual(max(3600, 3595, 3490) - 3595, 5)
        self.assertEqual(max(3600, 3595, 3490) - 3490, 110)
        self.assertEqual(max(3600, 3764, 3729) - 3729, 35)  # overtime game


class Stage2Fixture(DeepMixin, unittest.TestCase):
    def setUp(self):
        self.games = [load_one("expected_stage1_fixture.json")]
        self.boxes = [load_one("expected_stage1b_fixture.json")]

    def test_equals_jq_output(self):
        got = keyed(m.stage2_asof(self.games, self.boxes, "2099-01-06"))
        want = keyed(load_stream("expected_stage2_fixture.jsonl"))
        self.assertEqual(sorted(got), sorted(want))
        for key in want:
            self.assert_close(got[key], want[key], path=str(key))

    def test_cutoff_is_strict(self):
        rows = m.stage2_asof(self.games, self.boxes, "2099-01-05")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["kind"], "league")
        self.assertEqual((rows[0]["n_pbp_games"], rows[0]["n_box_games"]), (0, 0))

    def test_box_only_game_updates_team_not_player(self):
        extra = json.loads(json.dumps(self.boxes[0]))
        extra["id"] = 2099020002
        extra["d"] = "2099-01-07"
        rows = keyed(m.stage2_asof(self.games, self.boxes + [extra], "2099-01-08"))
        self.assertEqual(rows[("team", "HOM")]["n"], 1)
        self.assertEqual(rows[("team", "HOM")]["nb"], 2)
        self.assertEqual(rows[("team", "HOM")]["bseo"], 220)
        self.assertEqual(rows[("player", "101")]["n"], 1)
        self.assertEqual(rows[("league", "")]["last_pbp_d"], "2099-01-05")
        self.assertEqual(rows[("league", "")]["last_box_d"], "2099-01-07")


class GoldenIndices(unittest.TestCase):
    def setUp(self):
        rows = load_stream("golden_state_20261128.jsonl")
        self.L = next(r for r in rows if r["kind"] == "league")
        self.A = next(r for r in rows if r["kind"] == "player")
        self.T = next(r for r in rows if r["kind"] == "team" and r["team"] == "DET")
        self.O = next(r for r in rows if r["kind"] == "team" and r["team"] == "NSH")

    def test_counts(self):
        A, T, O, L = self.A, self.T, self.O, self.L
        self.assertEqual((A["ev"], A["tev"], A["eo"], A["teo"], A["xo"], A["txo"]),
                         (306, 5223, 7, 63, 15, 122))
        self.assertEqual((T["n"], T["seo"], T["sxo"]), (25, 550, 1327))
        self.assertEqual((O["n"], O["seo"], O["sxo"]), (25, 970, 453))
        self.assertEqual((L["lg"]["seo"], L["lg"]["n"]), (25563, 828))

    def test_indices(self):
        f = m.compute_indices(self.A, self.T, self.O, self.L)
        for name, want in (("evsh", 0.058587), ("reo", 1.680487), ("rxo", 1.943869),
                           ("ceo", 0.560223), ("cxo", 1.791400), ("Fp", 1.018599)):
            self.assertAlmostEqual(f[name], want, delta=1e-6, msg=name)

    def test_status_ok(self):
        self.assertEqual(m.status_of({}, "NSH", "2026-11-28", "2026-11-28",
                                     self.A, self.T, self.O), "OK")


class Stage3Golden(DeepMixin, unittest.TestCase):
    def test_reproduces_jq_rows(self):
        got = m.stage3_shadow(load_stream("golden_shadow_inputs_20261221.jsonl"),
                              now_utc="2026-12-27T00:00:00Z")
        want = load_stream("golden_shadow_20261221.jsonl")
        self.assertEqual(len(got), len(want))
        for g, w in zip(got, want):
            self.assertEqual(g.pop("generated_at_utc"), "2026-12-27T00:00:00Z")
            self.assert_close(g, w, path=w["player"])

    def test_shadow_rows_never_apply(self):
        for row in m.stage3_shadow(load_stream("golden_shadow_inputs_20261221.jsonl")):
            self.assertIs(row["applied"], False)
            self.assertEqual((row["weight"], row["stake_usd_change"]), (0, 0))
            self.assertIs(row["prot_required_on_yes"], True)


class UnitCases(unittest.TestCase):
    PMF = [0.5, 0.3, 0.15, 0.05]

    def test_tilt(self):
        for a, b in zip(m.tilt(self.PMF, 1), self.PMF):
            self.assertAlmostEqual(a, b, delta=1e-12)
        self.assertAlmostEqual(sum(m.tilt(self.PMF, 1.05)), 1, delta=1e-12)
        self.assertAlmostEqual(sum(m.tilt(self.PMF, 0.95)), 1, delta=1e-12)
        self.assertGreater(m.ge(m.tilt(self.PMF, 1.05), 2), m.ge(self.PMF, 2))
        self.assertLess(m.ge(m.tilt(self.PMF, 0.95), 1), m.ge(self.PMF, 1))

    def test_ge(self):
        self.assertAlmostEqual(m.ge(self.PMF, 0), 1, delta=1e-12)
        self.assertEqual(m.ge(self.PMF, 9), 0)

    def test_moneyline(self):
        ih, ia = m.ml2p("-155"), m.ml2p("+130")
        self.assertAlmostEqual(ih, 155 / 255, delta=1e-12)
        self.assertAlmostEqual(ia, 100 / 230, delta=1e-12)
        self.assertEqual(m.ml2p("EVEN"), 0.5)
        self.assertIsNone(m.ml2p(None))
        self.assertAlmostEqual(ih / (ih + ia) + ia / (ih + ia), 1, delta=1e-12)
        self.assertGreater(ih + ia, 1)
        self.assertLess(ih / (ih + ia), ih)

    def test_flip_rule(self):
        self.assertTrue(m.flip_rule(2, 1, 0, 2))    # NO leg lost only to the state
        self.assertFalse(m.flip_rule(3, 1, 0, 2))   # ordinary loss
        self.assertFalse(m.flip_rule(1, 1, 0, 2))   # threshold not reached
        self.assertTrue(m.flip_rule(1, 0, 1, 1))    # YES hit that needed the state
        self.assertTrue(m.flip_rule(3, 1, 1, 2))    # both parts together
        self.assertFalse(m.flip_rule(2, 0, 0, 2))   # no pulled-goalie stat

    def test_bucket_edges(self):
        cuts = [0.6, 1.1]
        self.assertEqual(m.bucket(0.5, cuts), "low")
        self.assertEqual(m.bucket(0.6, cuts), "mid")
        self.assertEqual(m.bucket(1.0999, cuts), "mid")
        self.assertEqual(m.bucket(1.1, cuts), "high")
        self.assertIsNone(m.bucket(None, cuts))
        self.assertIsNone(m.bucket(1, None))

    def test_status_precedence(self):
        ok_a = {"n": 10, "tev": 100, "ttoi": 100, "ev": 10, "toi": 10}
        ok_t = {"n": 5}
        late, day = "2026-12-28", "2026-12-27"
        self.assertEqual(m.status_of(None, None, late, day, None, None, None), "NO_SCHEDULE")
        self.assertEqual(m.status_of({}, None, late, day, None, None, None), "TEAM_MISMATCH")
        self.assertEqual(m.status_of({}, "X", late, day, None, None, None), "LEAK_GUARD")
        self.assertEqual(m.status_of({}, "X", day, day, None, None, None), "NO_PLAYER_STATE")
        self.assertEqual(m.status_of({}, "X", day, day, dict(ok_a, n=9), ok_t, ok_t), "THIN_STATE")
        self.assertEqual(m.status_of({}, "X", day, day, ok_a, {"n": 4}, ok_t), "THIN_STATE")
        self.assertEqual(m.status_of({}, "X", day, day, ok_a, ok_t, ok_t), "OK")

    def test_team_codes_and_names(self):
        self.assertEqual([m.tc(x) for x in ("LA", "NJ", "SJ", "TB", "UTAH", "BOS")],
                         ["LAK", "NJD", "SJS", "TBL", "UTA", "BOS"])
        self.assertEqual(m.norm_name("Carter Verhaeghe"), "carterverhaeghe")
        self.assertEqual(m.norm_name("J.T. Miller"), "jtmiller")

    def test_ticker(self):
        parsed = m.parse_ticker("KXNHLPTS-26DEC26WPGMIN-WPGNPIONK4-2")
        self.assertEqual((parsed["series"], parsed["market"], parsed["threshold"]),
                         ("KXNHLPTS", "points", 2))

    def test_database_paths_refused(self):
        for path in ("master.db", "pm.db-wal", "snapshots.db-shm", "x.sqlite"):
            with self.assertRaises(ValueError):
                m.read_json_stream(path)


class AnnotateLeg(unittest.TestCase):
    def setUp(self):
        rows = load_stream("golden_shadow_20261221.jsonl")
        self.row = next(r for r in rows if r["player"] == "Carter Verhaeghe")
        self.lookup = m.index_shadow(rows)

    def leg(self, **over):
        base = {"d": "2026-12-21", "k": "KXNHLPTS-26DEC21STLFLA-FLACVERHAEGHE23-3",
                "pl": "Carter Verhaeghe", "tm": "FLA", "opp": "STL", "sd": "no",
                "th": 3, "ask": 0.93, "bid": 0.91, "cp": 0.94}
        base.update(over)
        return base

    def test_join_key(self):
        key = m.shadow_join_key("2026-12-21", "FLA", "Carter Verhaeghe")
        self.assertIs(self.lookup[key], self.row)

    def test_no_three_plus(self):
        out = m.annotate_leg(self.row, self.leg())
        rung = next(r for r in self.row["markets"]["points"]["rungs"] if r["k"] == 3)
        self.assertEqual((out["schema"], out["join"], out["market"]),
                         ("cla248.nhl10.leg.v1", "OK", "points"))
        self.assertAlmostEqual(out["p_prod_side"], 1 - rung["p_yes"], delta=1e-12)
        self.assertAlmostEqual(out["p_tilt_side"], 1 - rung["p_yes_tilt"], delta=1e-12)
        self.assertAlmostEqual(out["mid"], 0.92, delta=1e-12)
        self.assertEqual(out["flip_base_rate"], 0.0331)
        self.assertEqual(out["watch"], ["EN_NO3_WATCH"])
        self.assertIs(out["prot_required"], False)
        self.assertEqual((out["action"], out["applied"], out["weight"],
                          out["stake_usd_change"]), ("none", False, 0, 0))
        self.assertEqual(sorted(out["f"]), sorted(["reo", "rxo", "ceo", "cxo", "xeo",
                                                   "xxo", "sdif", "Fp"]))
        self.assertIn("EN_6V5_ROLE", out["flags"])

    def test_yes_one_plus_needs_prot(self):
        out = m.annotate_leg(self.row, self.leg(sd="yes", th=1,
                                                k="KXNHLPTS-26DEC21STLFLA-FLACVERHAEGHE23-1"))
        self.assertIs(out["prot_required"], True)
        self.assertEqual(out["flip_base_rate"], 0.039)
        self.assertEqual(out["watch"], [])
        self.assertEqual(out["action"], "none")

    def test_missing_shadow_row(self):
        out = m.annotate_leg(None, self.leg(pl="Nobody Known"))
        self.assertEqual(out["join"], "NO_SHADOW_ROW")
        self.assertIsNone(out["p_prod_side"])
        self.assertEqual((out["applied"], out["stake_usd_change"]), (False, 0))

    def test_annotate_legs_uses_lookup(self):
        rows = load_stream("golden_shadow_20261221.jsonl")
        out = m.annotate_legs(rows, [self.leg(), self.leg(pl="Nobody Known")])
        self.assertEqual([r["join"] for r in out], ["OK", "NO_SHADOW_ROW"])


class PostmortemLeg(unittest.TestCase):
    def setUp(self):
        self.game = load_one("expected_stage1_fixture.json")
        self.box = load_one("expected_stage1b_fixture.json")

    def leg(self, pid, team, market, side, th, result):
        return {"athlete_id": str(pid), "team": team, "market": market, "side": side,
                "threshold": th, "result": result, "game_id": "2099020001",
                "slate_date": "2099-01-05"}

    def test_no_leg_lost_to_empty_net_goal(self):
        out = m.postmortem_leg(self.leg(103, "HOM", "goals", "no", 2, 0), self.game, self.box)
        self.assertEqual((out["stat_total"], out["stat_en_for"], out["stat_6v5"]), (2, 1, 0))
        self.assertEqual(out["flip_status"], "FLIP")
        self.assertIs(out["grade_agrees"], True)
        self.assertEqual((out["team_sec_en_for_box"], out["team_sec_6v5_box"],
                          out["team_eng_for_box"]), (110, 5, 1))

    def test_yes_hit_needed_six_on_five(self):
        out = m.postmortem_leg(self.leg(205, "AWY", "points", "yes", 1, 1), self.game, self.box)
        self.assertEqual((out["stat_total"], out["stat_en_for"], out["stat_6v5"]), (1, 0, 1))
        self.assertEqual(out["flip_status"], "FLIP")
        self.assertIs(out["grade_agrees"], True)
        self.assertEqual((out["team_sec_en_for_box"], out["team_sec_6v5_box"],
                          out["team_eng_for_box"]), (5, 110, 0))

    def test_ordinary_loss_is_not_a_flip(self):
        out = m.postmortem_leg(self.leg(106, "HOM", "goals", "no", 1, 0), self.game, self.box)
        self.assertEqual(out["flip_status"], "NO_FLIP")
        out = m.postmortem_leg(self.leg(101, "HOM", "points", "no", 2, 0), self.game, self.box)
        self.assertEqual((out["stat_total"], out["stat_en_for"]), (3, 1))
        self.assertEqual(out["flip_status"], "NO_FLIP")

    def test_ledger_disagreement_is_reported(self):
        out = m.postmortem_leg(self.leg(105, "HOM", "points", "no", 1, 0), self.game, self.box)
        self.assertEqual(out["stat_total"], 0)
        self.assertIs(out["grade_agrees"], False)

    def test_without_play_by_play(self):
        out = m.postmortem_leg(self.leg(103, "HOM", "goals", "no", 2, 0), None, self.box)
        self.assertEqual(out["flip_status"], "UNKNOWN_NO_PBP")
        self.assertEqual(out["stat_total"], 2)
        self.assertIsNone(out["stat_en_for"])
        quiet = json.loads(json.dumps(self.box))
        quiet["B"].update({"hp": 0, "heng": 0})
        out = m.postmortem_leg(self.leg(103, "HOM", "goals", "no", 2, 0), None, quiet)
        self.assertEqual(out["flip_status"], "FLIP_IMPOSSIBLE_BOX")

    def test_no_sources(self):
        out = m.postmortem_leg(self.leg(103, "HOM", "goals", "no", 2, 0), None, None)
        self.assertEqual(out["flip_status"], "NO_BOX")
        self.assertIsNone(out["stat_total"])
        self.assertIsNone(out["grade_agrees"])
        self.assertEqual(out["schema"], "cla248.nhl10.pm.v1")

    def test_stat_below_threshold_is_no_flip_on_box_path(self):
        # stage4b_postmortem.jq precedence: a stat below k is NO_FLIP before
        # the box rule is consulted (player 106 has one goal in the fixture).
        out = m.postmortem_leg(self.leg(106, "HOM", "goals", "no", 2, 1), None, self.box)
        self.assertEqual(out["flip_status"], "NO_FLIP")
        self.assertEqual(out["src"], "box")
        self.assertIs(out["recount_hit"], True)
        self.assertIs(out["lost_to_flip"], False)

    def test_player_absent_is_dnp(self):
        out = m.postmortem_leg(self.leg(999, "HOM", "goals", "no", 1, None), self.game, self.box)
        self.assertEqual(out["flip_status"], "DNP")
        self.assertIsNone(out["recount_hit"])


if __name__ == "__main__":
    unittest.main()
