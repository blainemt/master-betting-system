#!/usr/bin/env python3
"""Unit tests for arena_sog_shadow.py (CLA-241).

STATUS: NOT EXECUTED. The research runner refused python3, so neither this
file nor the module has been run. The golden files in tests/expected_*.jsonl
are outputs of the jq stage bodies on the fixtures in tests/; these tests
assert that the Python port reproduces them. Run from this folder:

    python3 -m unittest test_arena_sog_shadow -v

Standard library only.
"""
import json
import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "tests")
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import arena_sog_shadow as m  # noqa: E402

NOW = "2030-12-01T09:00:00Z"
TOL = 1e-9


def load_json(name):
    with open(os.path.join(T, name), "r", encoding="utf-8") as fh:
        return json.load(fh)


def load_jsonl(name):
    rows = []
    with open(os.path.join(T, name), "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def diff(a, b, path="$"):
    """Return None when a and b match, else a message naming the first gap.

    Numbers match within TOL (int vs float allowed, -0.0 equals 0); None,
    bool and str must be identical; lists need the same length and order;
    dicts need the same key set.
    """
    if isinstance(a, bool) or isinstance(b, bool):
        if isinstance(a, bool) and isinstance(b, bool) and a == b:
            return None
        return "%s: %r != %r" % (path, a, b)
    if a is None or b is None:
        return None if (a is None and b is None) else "%s: %r != %r" % (path, a, b)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if abs(a - b) <= TOL:
            return None
        return "%s: %r != %r" % (path, a, b)
    if isinstance(a, str) and isinstance(b, str):
        return None if a == b else "%s: %r != %r" % (path, a, b)
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return "%s: list length %d != %d" % (path, len(a), len(b))
        for i, (x, y) in enumerate(zip(a, b)):
            msg = diff(x, y, "%s[%d]" % (path, i))
            if msg:
                return msg
        return None
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            return "%s: key sets differ: only got %s, only expected %s" % (
                path, sorted(set(a) - set(b)), sorted(set(b) - set(a)))
        for k in a:
            msg = diff(a[k], b[k], "%s.%s" % (path, k))
            if msg:
                return msg
        return None
    return "%s: type %s != %s" % (path, type(a).__name__, type(b).__name__)


def strip_generated(rows):
    out = []
    for r in rows:
        r2 = dict(r)
        r2.pop("generated_at_utc", None)
        out.append(r2)
    return out


def by_key(rows, field="player_key"):
    return {r[field]: r for r in rows}


class Base(unittest.TestCase):
    def assertMatches(self, got, exp):
        msg = diff(got, exp)
        self.assertIsNone(msg, msg)

    def assertKeyOrder(self, got_rows, exp_rows):
        self.assertEqual(len(got_rows), len(exp_rows))
        for g, e in zip(got_rows, exp_rows):
            self.assertEqual(list(g.keys()), list(e.keys()))


class Fixtures(object):
    @staticmethod
    def games():
        return load_jsonl("fixture_games.jsonl")

    @staticmethod
    def neutral():
        return load_json("fixture_neutral.json")["neutral_game_ids"]

    @staticmethod
    def cutoff():
        return load_json("fixture_cutoff.json")["cutoff"]

    @staticmethod
    def cutoff_leak():
        return load_json("fixture_cutoff_leak.json")["cutoff"]

    @staticmethod
    def boxes():
        return [load_json("fixture_box_2030020201.json"), load_json("fixture_box_2030020204.json")]

    @staticmethod
    def slate():
        return load_json("fixture_slate.json")

    @staticmethod
    def schedules():
        return [load_json("fixture_schedule.json")]


# --------------------------------------------------------------------------
# Stage 1
# --------------------------------------------------------------------------

class TestStage1Games(Base):
    def setUp(self):
        self.got = m.build_games(load_json("fixture_goalie_log.json"), Fixtures.boxes())
        self.exp = load_jsonl("expected_games.jsonl")

    def test_stage1_games_golden(self):
        self.assertMatches(self.got, self.exp)
        self.assertKeyOrder(self.got, self.exp)

    def test_stage1_goalie_log_beats_box_and_sums_goalies(self):
        rows = {r["g"]: r for r in self.got}
        self.assertEqual(sorted(rows), [2030020201, 2030020204, 2030020301])
        # game 204 is in both sources: the goalie log wins (box says away sog 29)
        self.assertEqual(rows[2030020204]["src"], "goalie_log")
        self.assertEqual((rows[2030020204]["sh"], rows[2030020204]["sa"]), (24, 28))
        # game 201 is only in a finished box
        self.assertEqual(rows[2030020201]["src"], "box")
        self.assertEqual((rows[2030020201]["sh"], rows[2030020201]["sa"]), (33, 30))
        # game 301: two home goalies (10 + 15) give the away team's shots
        self.assertEqual((rows[2030020301]["H"], rows[2030020301]["A"]), ("AAA", "BBB"))
        self.assertEqual((rows[2030020301]["sh"], rows[2030020301]["sa"]), (31, 25))

    def test_stage1_preseason_excluded(self):
        self.assertNotIn(2030010005, [r["g"] for r in self.got])

    def test_stage1_unfinished_box_ignored(self):
        box = dict(Fixtures.boxes()[0])
        box["gameState"] = "LIVE"
        rows = m.build_games([], [box])
        self.assertEqual(rows, [])


# --------------------------------------------------------------------------
# Stage 2
# --------------------------------------------------------------------------

class TestStage2State(Base):
    def test_stage2_state_golden(self):
        got = m.build_state(Fixtures.games(), Fixtures.neutral(), Fixtures.cutoff())
        exp = load_jsonl("expected_state.jsonl")
        self.assertMatches(got, exp)
        self.assertKeyOrder(got, exp)
        self.assertEqual(list(got[1]["raw_by_season"].keys()), list(exp[1]["raw_by_season"].keys()))

    def test_stage2_state_leak_golden(self):
        got = m.build_state(Fixtures.games(), Fixtures.neutral(), Fixtures.cutoff_leak())
        exp = load_jsonl("expected_state_leak.jsonl")
        self.assertMatches(got, exp)
        self.assertKeyOrder(got, exp)

    def test_shrink_formula_hand_values(self):
        raw = m.raw_effect(100, 5600, 100, 5400)
        self.assertAlmostEqual(raw, math.log(56.0 / 54.0), places=12)
        self.assertAlmostEqual(m.shrink(raw, 100, 100, 200), raw / 3.0, places=12)
        self.assertAlmostEqual(m.shrink(raw, 100, 100, 82), raw * 100.0 / 182.0, places=12)

    def test_shrink_formula_through_build_state(self):
        games = []
        for i in range(100):
            games.append({"g": 2031020001 + i, "s": 2031, "d": "2031-01-01",
                          "H": "XXX", "A": "YYY", "sh": 28, "sa": 28, "src": "t"})
        for i in range(100):
            games.append({"g": 2031020101 + i, "s": 2031, "d": "2031-01-02",
                          "H": "YYY", "A": "XXX", "sh": 27, "sa": 27, "src": "t"})
        rows = m.build_state(games, [], "2031-02-01")
        league = rows[0]
        rinks = by_key(rows[1:], "team")
        raw = math.log(56.0 / 54.0)
        x = rinks["XXX"]
        self.assertEqual((x["nh"], x["nr"]), (100, 100))
        self.assertAlmostEqual(x["home_mean"], 56.0, places=12)
        self.assertAlmostEqual(x["road_mean"], 54.0, places=12)
        self.assertAlmostEqual(x["raw"], raw, places=12)
        self.assertAlmostEqual(x["n_eff"], 100.0, places=12)
        self.assertAlmostEqual(x["e200"], raw / 3.0, places=12)
        self.assertAlmostEqual(x["e82"], raw * 100.0 / 182.0, places=12)
        self.assertFalse(x["thin"])
        self.assertEqual((x["seasons_same_sign"], x["seasons_rated"]), (1, 1))
        self.assertEqual((x["last_d"], x["cur_games"]), ("2031-01-02", 200))
        self.assertAlmostEqual(rinks["YYY"]["raw"], -raw, places=12)
        self.assertEqual(league["kind"], "league")
        self.assertEqual((league["n_games"], league["n_rinks"]), (200, 2))
        self.assertAlmostEqual(league["mean_T"], 55.0, places=12)

    def test_thin_rule(self):
        self.assertIsNone(m.raw_effect(4, 220, 100, 5400))
        self.assertIsNone(m.raw_effect(100, 5600, 4, 220))
        self.assertIsNotNone(m.raw_effect(5, 280, 5, 270))
        self.assertEqual(m.shrink(None, 4, 100, 200), 0)
        rows = m.build_state(Fixtures.games(), Fixtures.neutral(), Fixtures.cutoff())
        ddd = by_key(rows[1:], "team")["DDD"]
        self.assertEqual((ddd["nh"], ddd["nr"]), (3, 6))
        self.assertTrue(ddd["thin"])
        self.assertIsNone(ddd["raw"])
        self.assertEqual((ddd["e200"], ddd["e82"]), (0, 0))
        self.assertEqual((ddd["seasons_same_sign"], ddd["seasons_rated"]), (0, 0))

    def test_neutral_game_excluded_from_sums_only(self):
        with_n = m.build_state(Fixtures.games(), Fixtures.neutral(), Fixtures.cutoff())
        without = m.build_state(Fixtures.games(), [], Fixtures.cutoff())
        a1 = by_key(with_n[1:], "team")["AAA"]
        a0 = by_key(without[1:], "team")["AAA"]
        b1 = by_key(with_n[1:], "team")["BBB"]
        b0 = by_key(without[1:], "team")["BBB"]
        self.assertEqual((a1["nh"], a0["nh"]), (22, 23))
        self.assertEqual((b1["nr"], b0["nr"]), (21, 22))
        self.assertEqual((with_n[0]["n_neutral_excluded"], without[0]["n_neutral_excluded"]), (1, 0))
        self.assertEqual((with_n[0]["n_games"], without[0]["n_games"]), (69, 70))
        # the neutral game still counts as a played game for staleness
        self.assertEqual(a1["last_d"], "2030-11-15")
        self.assertEqual(a1["cur_games"], a0["cur_games"])

    def test_cutoff_is_strict(self):
        on_day = m.build_state(Fixtures.games(), Fixtures.neutral(), "2030-12-01")
        next_day = m.build_state(Fixtures.games(), Fixtures.neutral(), "2030-12-02")
        self.assertEqual(on_day[0]["last_d"], "2030-11-15")
        self.assertEqual(next_day[0]["last_d"], "2030-12-01")
        self.assertEqual((on_day[0]["n_games"], next_day[0]["n_games"]), (69, 70))
        c0 = by_key(on_day[1:], "team")["CCC"]
        c1 = by_key(next_day[1:], "team")["CCC"]
        self.assertEqual((c0["nh"], c1["nh"]), (22, 23))
        self.assertEqual(by_key(next_day[1:], "team")["AAA"]["nr"], 22)

    def test_state_needs_games(self):
        with self.assertRaises(ValueError):
            m.build_state(Fixtures.games(), [], "2000-01-01")


# --------------------------------------------------------------------------
# pmf helpers
# --------------------------------------------------------------------------

class TestPmfHelpers(Base):
    PMF = [0.4, 0.36, 0.17, 0.05, 0.015, 0.004, 0.001]

    def test_p_ge_and_mean_hand_values(self):
        p = [0.5, 0.25, 0.125, 0.125]
        self.assertEqual(m.p_ge(p, 1), 0.5)
        self.assertEqual(m.p_ge(p, 2), 0.25)
        self.assertEqual(m.p_ge(p, 3), 0.125)
        self.assertEqual(m.mean(p), 0.875)

    def test_tilt_identity_at_zero_exact_for_unit_mass(self):
        p = [0.5, 0.25, 0.125, 0.125]  # sums to exactly 1.0 in binary
        t = m.tilt(p, 0)
        self.assertEqual(t, p)
        for k in range(1, len(p)):
            self.assertEqual(m.p_ge(t, k), m.p_ge(p, k))

    def test_tilt_identity_at_zero_general_pmf(self):
        t = m.tilt(self.PMF, 0.0)
        for k in range(1, len(self.PMF)):
            self.assertAlmostEqual(m.p_ge(t, k), m.p_ge(self.PMF, k), places=12)

    def test_tilt_monotone(self):
        up = m.tilt(self.PMF, 0.03)
        down = m.tilt(self.PMF, -0.03)
        for k in range(1, len(self.PMF)):
            self.assertGreater(m.p_ge(up, k), m.p_ge(self.PMF, k))
            self.assertLess(m.p_ge(down, k), m.p_ge(self.PMF, k))
        self.assertGreater(m.mean(up), m.mean(self.PMF))
        self.assertLess(m.mean(down), m.mean(self.PMF))

    def test_tilt_preserves_mass(self):
        p = [0.4, 0.36, 0.17, 0.05, 0.015, 0.004]  # mass 0.999
        z0 = 0.0
        for x in p:
            z0 += x
        for v in (-0.05, -0.008, 0.0, 0.008, 0.05):
            z = 0.0
            for x in m.tilt(p, v):
                z += x
            self.assertAlmostEqual(z, z0, places=12)

    def test_bucket_thresholds_inclusive(self):
        self.assertEqual(m.bucket_of(0.008), "high")
        self.assertEqual(m.bucket_of(-0.008), "low")
        self.assertEqual(m.bucket_of(0.0079999), "mid")
        self.assertEqual(m.bucket_of(-0.0079999), "mid")
        self.assertEqual(m.bucket_of(0.0), "mid")
        self.assertEqual(m.bucket_of(0.5, used=False), "na")

    def test_band_and_verdict_thresholds(self):
        self.assertEqual(m.band_of(0.98), "98+")
        self.assertEqual(m.band_of(0.95), "95-98")
        self.assertEqual(m.band_of(0.90), "90-95")
        self.assertIsNone(m.band_of(0.8999))
        self.assertIsNone(m.verdict_of(None))
        self.assertEqual(m.verdict_of(0.0), "ARENA_NOT_MATERIAL")
        self.assertEqual(m.verdict_of(0.0999), "ARENA_NOT_MATERIAL")
        self.assertEqual(m.verdict_of(0.1), "ARENA_MINOR")
        self.assertEqual(m.verdict_of(0.2499), "ARENA_MINOR")
        self.assertEqual(m.verdict_of(0.25), "ARENA_POSSIBLE")
        self.assertEqual(m.verdict_of(1), "ARENA_POSSIBLE")


# --------------------------------------------------------------------------
# Stage 3
# --------------------------------------------------------------------------

class TestStage3Shadow(Base):
    def setUp(self):
        self.state = load_jsonl("expected_state.jsonl")
        self.got = m.build_shadow(self.state, Fixtures.slate(), Fixtures.schedules(),
                                  Fixtures.neutral(), now_utc=NOW)
        self.exp = load_jsonl("expected_shadow.jsonl")

    def test_stage3_shadow_golden(self):
        for r in self.got:
            keys = list(r.keys())
            self.assertEqual(keys[0], "schema")
            self.assertEqual(keys[1], "generated_at_utc")
            self.assertEqual(r["generated_at_utc"], NOW)
        got = strip_generated(self.got)
        self.assertMatches(got, self.exp)
        self.assertKeyOrder(got, self.exp)
        self.assertEqual(list(got[0]["rungs"][0].keys()), list(self.exp[0]["rungs"][0].keys()))
        self.assertEqual(list(got[0]["home_rink"].keys()), list(self.exp[0]["home_rink"].keys()))

    def test_stage3_row_order_and_skips(self):
        self.assertEqual([r["player_key"] for r in self.got],
                         ["ann home", "ben dnp", "bob road", "cat neutral", "fay mismatch",
                          "dan thin", "ivy lowrink", "hal late", "eve noschedule"])
        self.assertNotIn("gus nopmf", [r["player_key"] for r in self.got])

    def test_stage3_statuses_buckets_flags(self):
        rows = by_key(self.got)
        want = {
            "ann home": ("OK", "high", ["ARENA_CEILING_HIGH"], 0, 0),
            "ben dnp": ("OK", "high", ["ARENA_CEILING_HIGH"], 0, 0),
            "bob road": ("OK", "high", ["ARENA_CEILING_HIGH"], 0, 0),
            "cat neutral": ("NEUTRAL_SITE", "na", ["ARENA_NEUTRAL_SITE", "ARENA_STALE_STATE"], 1, 0),
            "fay mismatch": ("TEAM_MISMATCH", "na", ["ARENA_STALE_STATE"], 0, 1),
            "dan thin": ("THIN_STATE", "mid", ["ARENA_THIN_STATE", "ARENA_STALE_STATE"], 1, 1),
            "ivy lowrink": ("OK", "low", ["ARENA_STALE_STATE", "ARENA_FORECAST_AFTER_START"], 0, 1),
            "hal late": ("OK", "low", ["ARENA_STALE_STATE", "ARENA_FORECAST_AFTER_START"], 1, 0),
            "eve noschedule": ("NO_SCHEDULE", "na", [], None, None),
        }
        for key, (status, bucket, flags, tm, om) in want.items():
            r = rows[key]
            self.assertEqual(r["status"], status, key)
            self.assertEqual(r["arena_bucket"], bucket, key)
            self.assertEqual(r["flags"], flags, key)
            self.assertEqual(r["team_games_missing"], tm, key)
            self.assertEqual(r["opp_games_missing"], om, key)

    def test_stage3_postponed_game_not_counted_as_missing(self):
        # AAA at BBB on 2030-11-22 is PPD in the schedule; AAA's last game is 2030-11-15
        r = by_key(self.got)["ann home"]
        self.assertEqual((r["team_games_missing"], r["opp_games_missing"]), (0, 0))

    def test_stage3_neutral_and_unused_rows_carry_no_arena_terms(self):
        rows = by_key(self.got)
        for key in ("cat neutral", "fay mismatch", "eve noschedule"):
            r = rows[key]
            for f in ("arena_e_home", "arena_e_away", "arena_v_matchup", "arena_v_own",
                      "arena_v_matchup_k82", "arena_v_own_k82"):
                self.assertEqual(r[f], 0, "%s %s" % (key, f))
            for q in r["rungs"]:
                self.assertIsNone(q["shadow_flag"])
                self.assertIsNone(q["tilt_cross_90"])
                self.assertAlmostEqual(q["p_yes_tilt"], q["p_yes"], places=12)
        self.assertTrue(rows["cat neutral"]["neutral_site"])
        self.assertIsNone(rows["eve noschedule"]["home_rink"])
        self.assertIsNone(rows["eve noschedule"]["is_home"])

    def test_stage3_forms_and_flagged_rungs(self):
        rows = by_key(self.got)
        rink = by_key(self.state[1:], "team")
        e_h, e_a = rink["AAA"]["e200"], rink["BBB"]["e200"]
        e_h82, e_a82 = rink["AAA"]["e82"], rink["BBB"]["e82"]
        ann, bob = rows["ann home"], rows["bob road"]
        self.assertTrue(ann["is_home"])
        self.assertFalse(bob["is_home"])
        self.assertAlmostEqual(ann["arena_v_matchup"], 0.5 * (e_h - e_a), places=12)
        self.assertAlmostEqual(bob["arena_v_matchup"], 0.5 * (e_h - e_a), places=12)
        self.assertAlmostEqual(ann["arena_v_own"], 0.5 * e_h, places=12)
        self.assertAlmostEqual(bob["arena_v_own"], e_h - 0.5 * e_a, places=12)
        self.assertAlmostEqual(ann["arena_v_own_k82"], 0.5 * e_h82, places=12)
        self.assertAlmostEqual(bob["arena_v_own_k82"], e_h82 - 0.5 * e_a82, places=12)
        ann_non_mid = [(q["k"], q["class"], q["band"], q["shadow_flag"])
                       for q in ann["rungs"] if q["class"] != "mid"]
        self.assertEqual(ann_non_mid, [(1, "floor", "95-98", None),
                                       (6, "ceiling", "90-95", "ARENA_CEILING_HIGH")])
        bob_non_mid = [(q["k"], q["class"], q["band"], q["shadow_flag"])
                       for q in bob["rungs"] if q["class"] != "mid"]
        self.assertEqual(bob_non_mid, [(3, "ceiling", "90-95", "ARENA_CEILING_HIGH"),
                                       (4, "ceiling", "98+", None),
                                       (5, "ceiling", "98+", None),
                                       (6, "ceiling", "98+", None)])
        self.assertEqual([q["dabble_line"] for q in ann["rungs"]], [0.5, 1.5, 2.5, 3.5, 4.5, 5.5])
        # low-bucket ceilings are never flagged
        for q in rows["ivy lowrink"]["rungs"]:
            self.assertIsNone(q["shadow_flag"])

    def test_stage3_never_applied(self):
        leak = m.build_shadow(load_jsonl("expected_state_leak.jsonl"), Fixtures.slate(),
                              Fixtures.schedules(), Fixtures.neutral(), now_utc=NOW)
        for r in self.got + leak:
            self.assertIs(r["applied"], False)
            self.assertEqual(r["stake_usd_change"], 0)
            self.assertIs(r["prot_required_on_yes"], True)
            self.assertIs(r["kalshi_sog_series_seen"], False)
            self.assertEqual(r["schema"], m.SCHEMA_SHADOW)
            self.assertEqual(r["stat"], "shots_on_goal")

    def test_stage3_generated_stamp_defaults_to_utc_now(self):
        rows = m.build_shadow(self.state, Fixtures.slate(), Fixtures.schedules(), Fixtures.neutral())
        stamp = rows[0]["generated_at_utc"]
        self.assertEqual(len(stamp), 20)
        self.assertTrue(stamp.endswith("Z"))
        self.assertEqual(stamp[10], "T")


class TestStage3LeakGuard(Base):
    def setUp(self):
        self.state = load_jsonl("expected_state_leak.jsonl")
        self.got = m.build_shadow(self.state, Fixtures.slate(), Fixtures.schedules(),
                                  Fixtures.neutral(), now_utc=NOW)

    def test_stage3_leak_golden(self):
        exp = load_jsonl("expected_shadow_leak.jsonl")
        got = strip_generated(self.got)
        self.assertMatches(got, exp)
        self.assertKeyOrder(got, exp)

    def test_stage3_leak_guard_zeroes_everything(self):
        self.assertEqual(self.state[0]["cutoff"], "2030-12-02")
        statuses = [r["status"] for r in self.got]
        self.assertEqual(statuses.count("LEAK_GUARD"), 8)
        self.assertEqual(statuses.count("NO_SCHEDULE"), 1)
        for r in self.got:
            self.assertIn(r["status"], ("LEAK_GUARD", "NO_SCHEDULE"))
            self.assertEqual(r["state_cutoff"], "2030-12-02")
            self.assertEqual(r["arena_bucket"], "na")
            for f in ("arena_e_home", "arena_e_away", "arena_v_matchup", "arena_v_own",
                      "arena_v_matchup_k82", "arena_v_own_k82"):
                self.assertEqual(r[f], 0)
            self.assertNotIn("ARENA_CEILING_HIGH", r["flags"])
            self.assertNotIn("ARENA_SIGN_NOT_STEADY", r["flags"])
            self.assertNotIn("ARENA_THIN_STATE", r["flags"])
            for q in r["rungs"]:
                self.assertIsNone(q["shadow_flag"])
                self.assertIsNone(q["tilt_cross_90"])
                self.assertAlmostEqual(q["p_yes_tilt"], q["p_yes"], places=12)
                self.assertAlmostEqual(q["p_yes_tilt_own82"], q["p_yes"], places=12)


# --------------------------------------------------------------------------
# Stage 4
# --------------------------------------------------------------------------

class TestStage4Postmortem(Base):
    def setUp(self):
        self.state = load_jsonl("expected_state.jsonl")
        self.shadow = load_jsonl("expected_shadow.jsonl")
        self.got = m.build_postmortem(self.state, self.shadow, Fixtures.boxes())
        self.exp = load_jsonl("expected_postmortem.jsonl")

    def test_stage4_postmortem_golden(self):
        self.assertMatches(self.got, self.exp)
        self.assertKeyOrder(self.got, self.exp)
        self.assertEqual(list(self.got[0]["rungs"][0].keys()), list(self.exp[0]["rungs"][0].keys()))

    def test_stage4_statuses(self):
        rows = by_key(self.got, "athlete_id")
        want = {"1001": "GRADED", "2002": "DNP", "2001": "GRADED", "3001": "NO_BOX",
                "2003": "NO_BOX", "4001": "NO_BOX", "2004": "GRADED", "3002": "GRADED",
                "1002": "NO_BOX"}
        self.assertEqual({k: v["status"] for k, v in rows.items()}, want)
        for r in self.got:
            self.assertEqual(r["schema"], m.SCHEMA_PM)
            self.assertEqual(r["grade_feed"], "league_box")
            self.assertIs(r["applied"], False)

    def test_stage4_floor_miss_facts(self):
        ann = by_key(self.got, "athlete_id")["1001"]
        self.assertEqual((ann["player"], ann["actual_sog"], ann["toi_sec"]), ("Ann Home", 0, 1110))
        self.assertEqual((ann["n_floor_legs"], ann["n_floor_miss"]), (1, 1))
        self.assertEqual((ann["n_ceiling_legs"], ann["n_ceiling_miss"]), (1, 0))
        self.assertEqual(ann["game_sog_total"], 63)
        q = ann["rungs"][0]
        self.assertEqual((q["k"], q["class"]), (1, "floor"))
        self.assertIs(q["yes_hit"], False)
        self.assertIs(q["leg_hit"], False)
        self.assertEqual(q["miss_margin_shots"], 1)
        # a high-shot rink cannot explain a floor miss: the share is clipped at 0
        self.assertEqual(q["arena_share_of_miss"], 0)
        self.assertEqual(q["arena_verdict"], "ARENA_NOT_MATERIAL")
        self.assertGreater(ann["arena_shift_shots_k82"], 0)

    def test_stage4_ceiling_miss_facts(self):
        bob = by_key(self.got, "athlete_id")["2001"]
        self.assertEqual((bob["actual_sog"], bob["toi_sec"]), (3, 900))
        self.assertEqual((bob["n_ceiling_legs"], bob["n_ceiling_miss"]), (4, 1))
        self.assertEqual((bob["n_floor_legs"], bob["n_floor_miss"]), (0, 0))
        q = [x for x in bob["rungs"] if x["k"] == 3][0]
        self.assertEqual(q["class"], "ceiling")
        self.assertIs(q["yes_hit"], True)
        self.assertIs(q["leg_hit"], False)
        self.assertEqual(q["miss_margin_shots"], 1)
        self.assertAlmostEqual(q["arena_share_of_miss"], 0.04747702130734408, places=12)
        self.assertAlmostEqual(q["arena_share_of_miss"], bob["arena_shift_shots_k82"], places=12)
        self.assertEqual(q["arena_verdict"], "ARENA_NOT_MATERIAL")
        for k in (4, 5, 6):
            q = [x for x in bob["rungs"] if x["k"] == k][0]
            self.assertIs(q["leg_hit"], True)
            self.assertIsNone(q["miss_margin_shots"])
            self.assertIsNone(q["arena_verdict"])
        # mid rungs carry a YES result but no leg result
        q1 = bob["rungs"][0]
        self.assertEqual(q1["class"], "mid")
        self.assertIs(q1["yes_hit"], True)
        self.assertIsNone(q1["leg_hit"])

    def test_stage4_dnp_and_no_box_have_null_results(self):
        rows = by_key(self.got, "athlete_id")
        ben = rows["2002"]
        self.assertEqual((ben["status"], ben["toi_sec"]), ("DNP", 0))
        self.assertIsNone(ben["actual_sog"])
        self.assertEqual(ben["game_sog_total"], 63)
        cat = rows["3001"]
        self.assertEqual(cat["status"], "NO_BOX")
        self.assertIsNone(cat["toi_sec"])
        self.assertIsNone(cat["game_sog_total"])
        self.assertIsNone(cat["game_total_dev_shots"])
        for r in (ben, cat, rows["2003"], rows["4001"], rows["1002"]):
            self.assertIsNone(r["actual_sog"])
            self.assertEqual((r["n_floor_legs"], r["n_floor_miss"],
                              r["n_ceiling_legs"], r["n_ceiling_miss"]), (0, 0, 0, 0))
            for q in r["rungs"]:
                self.assertIsNone(q["yes_hit"])
                self.assertIsNone(q["leg_hit"])
                self.assertIsNone(q["miss_margin_shots"])
                self.assertIsNone(q["arena_share_of_miss"])
                self.assertIsNone(q["arena_verdict"])

    def test_stage4_hits_on_second_game(self):
        rows = by_key(self.got, "athlete_id")
        ivy, hal = rows["2004"], rows["3002"]
        self.assertEqual((ivy["actual_sog"], ivy["toi_sec"], ivy["game_sog_total"]), (1, 725, 53))
        self.assertEqual((ivy["n_ceiling_legs"], ivy["n_ceiling_miss"]), (4, 0))
        self.assertEqual((hal["actual_sog"], hal["toi_sec"]), (4, 1210))
        self.assertEqual((hal["n_floor_legs"], hal["n_floor_miss"]), (1, 0))
        self.assertEqual((hal["n_ceiling_legs"], hal["n_ceiling_miss"]), (1, 0))
        self.assertLess(hal["arena_shift_shots_k82"], 0)

    def test_stage4_unfinished_box_is_no_box(self):
        box = dict(Fixtures.boxes()[0])
        box["gameState"] = "LIVE"
        rows = m.build_postmortem(self.state, self.shadow, [box])
        ann = by_key(rows, "athlete_id")["1001"]
        self.assertEqual(ann["status"], "NO_BOX")
        self.assertIsNone(ann["actual_sog"])
        self.assertEqual(ann["game_sog_total"], 63)


# --------------------------------------------------------------------------
# End to end
# --------------------------------------------------------------------------

class TestEndToEnd(Base):
    def test_chain_from_raw_fixtures_matches_all_goldens(self):
        state = m.build_state(Fixtures.games(), Fixtures.neutral(), Fixtures.cutoff())
        self.assertMatches(state, load_jsonl("expected_state.jsonl"))
        shadow = m.build_shadow(state, Fixtures.slate(), Fixtures.schedules(),
                                Fixtures.neutral(), now_utc=NOW)
        self.assertMatches(strip_generated(shadow), load_jsonl("expected_shadow.jsonl"))
        pm = m.build_postmortem(state, shadow, Fixtures.boxes())
        self.assertMatches(pm, load_jsonl("expected_postmortem.jsonl"))

    def test_emitted_json_round_trips(self):
        state = m.build_state(Fixtures.games(), Fixtures.neutral(), Fixtures.cutoff())
        text = json.dumps(m._norm(state), separators=(",", ":"))
        self.assertMatches(json.loads(text), load_jsonl("expected_state.jsonl"))
        ddd = [r for r in m._norm(state) if r.get("team") == "DDD"][0]
        self.assertIsInstance(ddd["home_mean"], int)  # 57.0 printed as 57, like jq
        self.assertEqual(ddd["n_eff"], 4)


if __name__ == "__main__":
    unittest.main()
