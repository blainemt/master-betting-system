#!/usr/bin/env python3
"""Unit tests for crew_whistle.py (CLA-238).

NEVER EXECUTED in the session that wrote them: Python is refused in that
runner. The expected_*.jsonl files in tests/ were produced by the jq programs
(the reference implementation), and the hand-computed values asserted below
were checked against those jq outputs. Run from this folder:

    python3 -m unittest test_crew_whistle -v
"""
import json
import os
import unittest

import crew_whistle as cw

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "tests")
TOL = 1e-9


def load(path):
    return cw.read_jsonl(path)


def load_concat(path):
    """tests/fixture_a_summaries.jsonl holds one summary per line."""
    return load(path)


class Close(unittest.TestCase):
    def assertClose(self, got, want, path="$"):
        if isinstance(want, bool) or want is None or isinstance(want, str):
            self.assertEqual(got, want, path)
        elif isinstance(want, (int, float)):
            self.assertIsInstance(got, (int, float), path)
            self.assertFalse(isinstance(got, bool), path)
            self.assertLessEqual(abs(got - want), TOL * max(1.0, abs(want)), "%s: %r != %r" % (path, got, want))
        elif isinstance(want, list):
            self.assertIsInstance(got, list, path)
            self.assertEqual(len(got), len(want), path)
            for i, (g, w) in enumerate(zip(got, want)):
                self.assertClose(g, w, "%s[%d]" % (path, i))
        elif isinstance(want, dict):
            self.assertIsInstance(got, dict, path)
            self.assertEqual(sorted(got.keys()), sorted(want.keys()), path)
            for k in want:
                self.assertClose(got[k], want[k], "%s.%s" % (path, k))
        else:
            self.fail("unexpected type at %s" % path)


class TestHelpers(unittest.TestCase):
    def test_norm_name(self):
        self.assertEqual(cw.norm_name("J.T. Orr"), "jtorr")
        self.assertEqual(cw.norm_name("Jordan Samuels-Thomas"), "jordansamuelsthomas")
        self.assertEqual(cw.norm_name(None), "")

    def test_jq_round_is_half_away_from_zero(self):
        self.assertEqual(cw.jq_round(0.5), 1.0)
        self.assertEqual(cw.jq_round(2.5), 3.0)
        self.assertEqual(cw.jq_round(-2.5), -3.0)
        self.assertEqual(cw.r4(1.33335), 1.3334)
        self.assertIsNone(cw.r4(None))

    def test_lt16(self):
        self.assertTrue(cw._lt16("2026-12-21T08:30:06-08:00", "2026-12-21T16:00-08:00"))
        self.assertFalse(cw._lt16("2026-12-21T16:05:00-08:00", "2026-12-21T16:00-08:00"))
        self.assertIsNone(cw._lt16(None, "2026-12-21T16:00-08:00"))
        self.assertIsNone(cw._lt16("2026-12-21T11:30:06-05:00", "2026-12-21T16:00-08:00"))


class TestStageA(Close):
    def test_golden(self):
        got = [r for r in (cw.stage_a_game_row(s) for s in load_concat(os.path.join(T, "fixture_a_summaries.jsonl"))) if r]
        want = load(os.path.join(T, "expected_a.jsonl"))
        self.assertClose(got, want)

    def test_overtime_minutes_and_local_date(self):
        row = cw.stage_a_game_row(load_concat(os.path.join(T, "fixture_a_summaries.jsonl"))[0])
        self.assertEqual(row["mins"], 53)               # five line scores = one overtime
        self.assertEqual(row["d"], "2026-12-20")        # 03:30 UTC is the previous Pacific evening
        self.assertAlmostEqual(row["w"], 48.0, places=12)   # 53 fouls in 53 minutes -> 48 per 48
        self.assertEqual(row["refs"], ["zachzarba", "jtorr", "cheflores"])

    def test_drops_unfinished_and_half_box(self):
        rows = load_concat(os.path.join(T, "fixture_a_summaries.jsonl"))
        self.assertIsNone(cw.stage_a_game_row(rows[1]))     # scheduled
        self.assertIsNone(cw.stage_a_game_row(rows[3]))     # one team's box only


class TestStageB(Close):
    def setUp(self):
        self.rows = load(os.path.join(T, "fixture_b_games.jsonl"))
        self.out, self.snaps, self.state = cw.stage_b(self.rows)
        self.by = {r["gid"]: r for r in self.out}

    def test_golden(self):
        want = load(os.path.join(T, "expected_b.jsonl"))
        self.assertClose(self.out, [r for r in want if r.get("kind") is None])
        self.assertClose(self.snaps, [r for r in want if r.get("kind") == "snap"])
        self.assertClose(self.state, [r for r in want if r.get("kind") == "state"][0])

    def test_row_filters(self):
        # duplicate g6 dropped (first wins), one-official g7 dropped, null-whistle g8 dropped
        self.assertEqual([r["gid"] for r in self.out], ["g1", "g2", "g3", "g4", "g5", "g6"])
        self.assertAlmostEqual(self.by["g6"]["w"], 48.0, places=12)

    def test_first_date_has_no_history(self):
        self.assertEqual(self.by["g1"]["cw"], 0)
        self.assertEqual(self.by["g1"]["nmin"], 0)
        self.assertAlmostEqual(self.by["g1"]["lgw"], 42.0, places=12)     # day mean, first date only

    def test_hand_values(self):
        # g3: r1 has one game at residual -2, r4 and r5 one game at +2; K = 100
        self.assertAlmostEqual(self.by["g3"]["cw"], 2.0 / 101.0, places=12)
        self.assertAlmostEqual(self.by["g3"]["ew"], 4.0, places=12)
        # season roll: history decays by 0.6 (r1 n 1.2 sum 1.2; r2 n 0.6 sum -1.2; r6 n 0.6 sum 1.2)
        self.assertAlmostEqual(self.by["g4"]["cw"], 1.2 / 101.2 - 1.2 / 100.6 + 1.2 / 100.6, places=12)
        self.assertAlmostEqual(self.by["g4"]["nmin"], 0.6, places=12)
        self.assertAlmostEqual(self.by["g4"]["lgw"], 130.0 / 3.0, places=12)   # prior-season mean
        self.assertAlmostEqual(self.by["g5"]["cw"], -1.2 / 100.6 + 2 * 3.6 / 101.2, places=12)
        # g6: league base (86 + 30 * 43.3333) / 32, crew r1 + r4 + new r7
        self.assertAlmostEqual(self.by["g6"]["lgw"], 43.3125, places=12)
        self.assertAlmostEqual(self.by["g6"]["cw"], (-4.0 - 2.0 / 15.0) / 102.2 + (8.0 + 4.0 / 15.0) / 102.2, places=12)
        self.assertAlmostEqual(self.by["g6"]["ew"], 4.6875 - (14.0 / 3.0) / 9.0 + (16.0 / 3.0) / 9.0, places=12)
        self.assertEqual(self.by["g6"]["nmin"], 0)

    def test_z_is_null_without_100_rated_games(self):
        self.assertTrue(all(r["zw"] is None for r in self.out))
        self.assertTrue(all(s["zs"] is None for s in self.snaps))

    def test_snapshots_only_latest_season(self):
        self.assertEqual([s["asof"] for s in self.snaps], ["2026-10-21", "2026-10-23"])
        self.assertNotIn("r7", self.snaps[0]["R"])
        self.assertIn("r7", self.snaps[1]["R"])

    def test_input_order_does_not_matter(self):
        rev = [r for r in reversed(self.rows) if not (r["gid"] == "g6" and r.get("w") == 99)]
        rev.append(self.rows[6])            # keep the duplicate after the real g6 row
        out2, snaps2, state2 = cw.stage_b(rev)
        self.assertClose(out2, self.out)
        self.assertClose(state2, self.state)

    def test_no_look_ahead(self):
        """Adding later games must not change any earlier row."""
        early = [r for r in self.rows if r["d"] <= "2026-10-21"]
        out_early, _, _ = cw.stage_b(early)
        self.assertClose(out_early, [r for r in self.out if r["d"] <= "2026-10-21"])

    def test_same_date_games_do_not_see_each_other(self):
        # g4 and g5 share a date; g5's crew index must not include g4's result
        only_g5 = [r for r in self.rows if r["gid"] != "g4"]
        out2, _, _ = cw.stage_b(only_g5)
        g5 = [r for r in out2 if r["gid"] == "g5"][0]
        self.assertAlmostEqual(g5["cw"], self.by["g5"]["cw"], places=12)


class TestStageC(Close):
    def setUp(self):
        rows = load(os.path.join(T, "fixture_c_inputs.jsonl"))
        self.snaps = [r for r in rows if r.get("kind") == "snap"]
        self.crews = [r for r in rows if r.get("src") == "ctx"]
        self.clock = [r for r in rows if r.get("kind") == "clock"][0]["generated_at_utc"]
        self.out = cw.stage_c(self.snaps, self.crews, self.clock)
        self.by = {r["event_id"]: r for r in self.out}

    def test_golden(self):
        self.assertClose(self.out, load(os.path.join(T, "expected_c.jsonl")))

    def test_statuses(self):
        want = {"900000101": "RATED", "900000102": "CREW_UNRATED", "900000103": "CREW_POSTTIP",
                "900000104": "CREW_MISSING", "900000105": "STATE_MISSING", "900000201": "RATED",
                "900000301": "CREW_MISSING", "900000106": "CREW_UNRATED", "900000302": "STATE_UNSCALED",
                "900000107": "RATED", "900000108": "RATED"}
        self.assertEqual({k: v["status"] for k, v in self.by.items()}, want)
        self.assertNotIn("900000401", self.by)          # MLB row: sport not covered

    def test_hand_values_nba(self):
        r = self.by["900000101"]
        self.assertEqual(r["cw_idx"], 0.5)              # 60/150 - 12/120 + 40/200
        self.assertEqual(r["cw_z"], 1.3333)             # (0.5 + 0.3) / 0.6
        self.assertEqual(r["cf_z"], 0.8125)             # (0.15 + 0.5) / 0.8
        self.assertEqual(r["crew_n_min"], 20)
        self.assertEqual(r["flags"], ["HIGH_WHISTLE", "PROD_INDEX_DISAGREES", "BP88_NBA_FAST_PACE_VETO"])
        self.assertTrue(r["usable_prebet"])
        self.assertEqual(r["audit_status"], "WARN")

    def test_hand_values_nhl(self):
        r = self.by["900000201"]
        self.assertEqual(r["cw_idx"], 0.3)              # 36/180 + 22/220
        self.assertEqual(r["cw_z"], 1.35)
        self.assertEqual(r["state_age_days"], 23)
        self.assertIn("STATE_STALE", r["flags"])
        self.assertTrue(r["bp88_nhl_ref_veto"])
        self.assertNotIn("note", r["prod_index"])

    def test_snapshot_must_predate_slate(self):
        self.assertEqual(self.by["900000108"]["state_asof"], "2026-12-18")   # slate Dec 19
        self.assertEqual(self.by["900000108"]["cw_z"], 1.2148)
        self.assertIsNone(self.by["900000105"]["state_asof"])                # slate Dec 18: nothing earlier
        for r in self.out:
            if r["state_asof"] is not None:
                self.assertLess(r["state_asof"], r["slate_date"])

    def test_not_usable_when_fetch_time_unknown_or_late(self):
        self.assertFalse(self.by["900000103"]["usable_prebet"])
        self.assertFalse(self.by["900000107"]["usable_prebet"])
        self.assertIn("FETCH_TIME_UNKNOWN", self.by["900000107"]["flags"])

    def test_unknown_referee(self):
        r = self.by["900000106"]
        self.assertEqual(r["status"], "CREW_UNRATED")
        self.assertIn("UNKNOWN_REF", r["flags"])
        self.assertEqual(r["ref_n"][-1], 0)

    def test_never_acts(self):
        for r in self.out:
            self.assertEqual((r["weight"], r["p_shift"], r["stake_delta_usd"], r["action"], r["promoted"]),
                             (0, 0, 0, "NONE", False))


class TestStageD(Close):
    def setUp(self):
        self.games = load(os.path.join(T, "expected_c.jsonl"))
        self.legs = load(os.path.join(T, "fixture_d_legs.jsonl"))
        self.out = cw.stage_d(self.games, self.legs)
        self.by = {r["leg_key"]: r for r in self.out}

    def test_golden(self):
        self.assertClose(self.out, load(os.path.join(T, "expected_d.jsonl")))

    def test_weight_zero_leaves_probability_alone(self):
        for r in self.out:
            self.assertEqual(r["p_shadow"], r["p_base"])
            self.assertEqual((r["p_shift"], r["stake_delta_usd"], r["action"]), (0, 0, "NONE"))

    def test_signs_and_advisories(self):
        self.assertEqual(self.by["NBA|points|stara|25|yes"]["x_signed"], 1.3333)
        self.assertEqual(self.by["NBA|points|stara|25|yes"]["advisory"], "WHISTLE_TAILWIND")
        self.assertEqual(self.by["NBA|points|starb|35|no"]["x_signed"], -1.3333)
        self.assertEqual(self.by["NBA|points|starb|35|no"]["advisory"], "WHISTLE_HEADWIND")
        self.assertEqual(self.by["NBA|rebounds|bigc|6|yes"]["x_signed"], 0)
        self.assertEqual(self.by["NHL|total|900000201|9.5|no"]["advisory"], "WHISTLE_HEADWIND")

    def test_prot_only_on_kalshi_yes_player_props(self):
        self.assertTrue(self.by["NBA|points|stara|25|yes"]["prot_required"])
        self.assertFalse(self.by["NBA|points|starb|35|no"]["prot_required"])
        self.assertFalse(self.by["DAB|NBA|points|stara|24.5|more"]["prot_required"])
        self.assertFalse(self.by["NHL|total|900000201|8.5|over"]["prot_required"])

    def test_unusable_crews_give_no_signal(self):
        for key in ("NBA|points|stard|20|yes", "NBA|points|stare|20|yes", "NBA|points|starf|22|yes"):
            self.assertFalse(self.by[key]["crew_usable_prebet"])
            self.assertIsNone(self.by[key]["x_signed"])
            self.assertEqual(self.by[key]["advisory"], "NONE")
        self.assertEqual(self.by["NBA|points|stare|20|yes"]["crew_status"], "NO_GAME_ROW")

    def test_nonzero_coef_moves_in_the_stated_direction(self):
        moved = {r["leg_key"]: r for r in cw.stage_d(self.games, self.legs, coef=0.2)}
        self.assertGreater(moved["NBA|points|stara|25|yes"]["p_shadow"], 0.93)
        self.assertLess(moved["NBA|points|starb|35|no"]["p_shadow"], 0.95)
        self.assertEqual(moved["NBA|rebounds|bigc|6|yes"]["p_shadow"], 0.91)
        self.assertEqual(moved["NBA|points|stard|20|yes"]["p_shadow"], 0.92)


class TestRealParity(Close):
    """Compare the port with the jq outputs on the real December files."""

    def test_stage_b_nba(self):
        hist = os.path.join(HERE, "..", "CLA-148_scripts", "nba_hist.jsonl")
        cur = os.path.join(HERE, "ga_nba_2026.jsonl")
        ref = os.path.join(HERE, "crew_nba.jsonl")
        if not all(os.path.exists(p) for p in (hist, cur, ref)):
            self.skipTest("real NBA files not present")
        out, snaps, state = cw.stage_b(load(hist) + load(cur))
        want = load(ref)
        self.assertEqual(len(out), 4004)
        self.assertClose(out, [r for r in want if r.get("kind") is None])
        self.assertClose(snaps, [r for r in want if r.get("kind") == "snap"])
        self.assertClose(state, [r for r in want if r.get("kind") == "state"][0])

    def test_stage_c_december(self):
        files = [os.path.join(HERE, n) for n in ("crew_nba.jsonl", "crew_nhl.jsonl", "pregame_crews.jsonl",
                                                 "clock_run.json", "shadow_crew_games_dec2026.jsonl")]
        if not all(os.path.exists(p) for p in files):
            self.skipTest("real December files not present")
        snaps = [r for r in load(files[0]) + load(files[1]) if r.get("kind") == "snap"]
        with open(files[3], "r", encoding="utf-8") as fh:
            stamp = json.load(fh)["generated_at_utc"]
        got = cw.stage_c(snaps, load(files[2]), stamp)
        self.assertEqual(len(got), 613)
        self.assertClose(got, load(files[4]))

    def test_stage_d_december(self):
        files = [os.path.join(HERE, n) for n in ("shadow_crew_games_dec2026.jsonl", "leg_requests_dec2026.jsonl",
                                                 "shadow_crew_legs_dec2026.jsonl")]
        if not all(os.path.exists(p) for p in files):
            self.skipTest("real December leg files not present")
        got = cw.stage_d(load(files[0]), load(files[1]))
        self.assertEqual(len(got), 3782)
        self.assertClose(got, load(files[2]))


if __name__ == "__main__":
    unittest.main()
