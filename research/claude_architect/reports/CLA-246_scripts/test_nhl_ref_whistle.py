#!/usr/bin/env python3
"""Unit tests for nhl_ref_whistle.py (CLA-246).

NEVER EXECUTED in the research runner (Python is refused there). The golden files in tests/
were produced by the jq stages; these tests assert that the Python port reproduces them and
re-check the values worked by hand in report section 9.

    python3 -m unittest test_nhl_ref_whistle -v
"""
import json
import os
import unittest

import nhl_ref_whistle as m

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "tests")


def load(name):
    with open(os.path.join(T, name), encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def approx(a, b, tol=1e-9):
    """Recursive equality with a float tolerance; 7 == 7.0 and -0 == 0 count as equal."""
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= tol
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(approx(a[k], b[k], tol) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(approx(x, y, tol) for x, y in zip(a, b))
    return a == b


class GoldenParity(unittest.TestCase):
    """Python output equals the jq golden rows for every stage."""

    def assertRows(self, got, want):
        self.assertEqual(len(got), len(want))
        for g, w in zip(got, want):
            self.assertTrue(approx(g, w), "\n got %s\nwant %s" % (json.dumps(g), json.dumps(w)))

    def test_stage_a1(self):
        self.assertRows([m.parse_pbp(g) for g in load("fixture_a1_pbp.jsonl")], load("expected_a1.jsonl"))

    def test_stage_a2(self):
        self.assertRows([m.parse_rightrail(r) for r in load("fixture_a2_rightrail.jsonl")], load("expected_a2.jsonl"))

    def test_stage_b(self):
        self.assertRows(m.rate_games(load("fixture_b_games.jsonl")), load("expected_b.jsonl"))

    def test_stage_c(self):
        self.assertRows(m.shadow_games(load("fixture_c_inputs.jsonl")), load("expected_c.jsonl"))

    def test_stage_d(self):
        self.assertRows(m.shadow_legs(load("expected_c.jsonl") + load("fixture_d_legs.jsonl")), load("expected_d.jsonl"))


class PlayByPlay(unittest.TestCase):
    def setUp(self):
        self.rows = {r["gid"]: r for r in (m.parse_pbp(g) for g in load("fixture_a1_pbp.jsonl"))}

    def test_coincident_minors_and_fights_give_no_chance(self):
        r = self.rows["2026029001"]
        self.assertEqual((r["ppo_h"], r["ppo_a"], r["ppo_est"]), (1, 1, 2))

    def test_penalty_count_excludes_penalty_shot_and_pim_includes_misconduct(self):
        r = self.rows["2026029001"]
        self.assertEqual(r["pen"], 7)
        self.assertEqual(r["pim"], 30)

    def test_misconduct_beside_minor_still_one_chance(self):
        r = self.rows["2026029002"]
        self.assertEqual((r["ppo_h"], r["ppo_a"]), (2, 1))
        self.assertTrue(r["ot"])

    def test_uneven_stack_and_shootout_ignored(self):
        r = self.rows["2026029003"]
        self.assertEqual((r["ppo_h"], r["ppo_a"], r["pen"], r["pim"]), (1, 0, 3, 6))
        self.assertTrue(r["ot"])


class Names(unittest.TestCase):
    def test_normalise(self):
        self.assertEqual(m.norm_ref("Frederick L’Ecuyer"), "fredericklecuyer")
        self.assertEqual(m.norm_ref("Jordan Samuels-Thomas"), "jordansamuelsthomas")

    def test_alias(self):
        self.assertEqual(m.norm_ref("T.J. Luxmore"), "thomasjohnluxmore")
        self.assertEqual(m.norm_ref("Thomas John Luxmore"), "thomasjohnluxmore")

    def test_team_key(self):
        self.assertEqual(m.k2("TBL"), m.k2("TB"))
        self.assertEqual(m.k2("NJD"), m.k2("NJ"))
        self.assertNotEqual(m.k2("NYR"), m.k2("NYI"))
        self.assertNotEqual(m.k2("CAR"), m.k2("CGY"))


class Rater(unittest.TestCase):
    def setUp(self):
        self.rows = load("fixture_b_games.jsonl")
        self.out = m.rate_games(self.rows)
        self.games = {r["gid"]: r for r in self.out if r.get("kind") == "game"}

    def test_duplicate_and_unfinished_games_dropped(self):
        self.assertEqual(sorted(self.games), ["g1", "g2", "g3", "g4", "g5", "g6"])

    def test_same_date_games_do_not_inform_each_other(self):
        self.assertEqual(self.games["g1"]["idx"], 0)
        self.assertEqual(self.games["g2"]["idx"], 0)
        self.assertAlmostEqual(self.games["g1"]["e"], -1.0)
        self.assertAlmostEqual(self.games["g2"]["e"], 1.0)

    def test_team_baselines(self):
        g3 = self.games["g3"]
        self.assertAlmostEqual(g3["th"], -1 / 9)
        self.assertAlmostEqual(g3["ta"], 1 / 9)
        self.assertAlmostEqual(g3["e"], -3.0)

    def test_season_carry_and_prior_league_mean(self):
        g4 = self.games["g4"]
        self.assertAlmostEqual(g4["lg"], 6.0)                 # 30 prior games at last season's mean
        self.assertAlmostEqual(g4["idx"], -2.4 / 101.2)       # r1: 0, r2: -4 * 0.6 over 2 * 0.6 + 100
        self.assertAlmostEqual(g4["nmin"], 1.2)

    def test_game_without_crew_moves_baselines_only(self):
        g5 = self.games["g5"]
        self.assertIsNone(g5["idx"])
        self.assertAlmostEqual(g5["lg"], 187 / 31)
        snap = [r for r in self.out if r.get("kind") == "snap" and r["asof"] == "2026-10-02"][0]
        self.assertEqual(snap["ref_asof"], "2026-10-01")
        self.assertEqual((snap["games_season"], snap["games_with_crew"]), (2, 1))

    def test_unknown_referee_counts_zero(self):
        g6 = self.games["g6"]
        self.assertEqual(g6["nmin"], 0)
        self.assertAlmostEqual(g6["idx"], 1 / 102.2)
        self.assertAlmostEqual(g6["e"], 9 - 6 - 1 / 9 + (187 / 31 - 5) / 9, places=9)

    def test_as_of_property(self):
        """Adding later games never changes an earlier row."""
        extra = dict(self.rows[5], gid="g9", d="2026-10-09", y=12)
        later = {r["gid"]: r for r in m.rate_games(self.rows + [extra]) if r.get("kind") == "game"}
        for gid, row in self.games.items():
            self.assertTrue(approx(row, later[gid]))

    def test_input_order_does_not_matter(self):
        rev = {r["gid"]: r for r in m.rate_games(list(reversed(self.rows[:6]))) if r.get("kind") == "game"}
        for gid, row in self.games.items():
            self.assertTrue(approx(row, rev[gid]))


class ShadowGames(unittest.TestCase):
    def setUp(self):
        self.rows = {r["game_key"]: r for r in m.shadow_games(load("fixture_c_inputs.jsonl"))}

    def test_rated_values(self):
        r = self.rows["NHL:TB@FLA:2026-12-06"]
        self.assertEqual(r["status"], "RATED")
        self.assertAlmostEqual(r["ref_idx_pp60"], 0.0619)      # 20/150 - 10/140
        self.assertAlmostEqual(r["ref_z"], 0.2095)             # (0.0619 - 0.02) / 0.2
        self.assertAlmostEqual(r["ref_z_fixed"], 0.2945)       # 0.0619 / 0.2102
        self.assertAlmostEqual(r["exp_pp_chances_60"], 6.0619) # 5.8 - 0.1 + 0.3 + 0.0619
        self.assertTrue(r["usable_prebet"])

    def test_statuses(self):
        want = {"NHL:NYR@NYI:2026-12-06": "CREW_UNRATED", "NHL:SEA@VAN:2026-12-06": "CREW_MISSING",
                "NHL:DAL@STL:2026-12-06": "CREW_POSTTIP", "NHL:OTT@TOR:2026-11-30": "STATE_MISSING",
                "NHL:WPG@CHI:2026-12-06": "CREW_UNRATED", "NHL:EDM@CGY:2026-12-06": "RATED"}
        for k, v in want.items():
            self.assertEqual(self.rows[k]["status"], v, k)

    def test_snapshot_strictly_before_slate(self):
        r = self.rows["NHL:TB@FLA:2026-12-02"]
        self.assertEqual(r["baseline_asof"], "2026-12-01")
        self.assertAlmostEqual(r["ref_idx_pp60"], 0.1109)      # 26/148 - 9/139

    def test_flags(self):
        self.assertEqual(self.rows["NHL:EDM@CGY:2026-12-06"]["flags"], ["HIGH_WHISTLE", "BP88_NHL_REF_VETO"])
        self.assertEqual(self.rows["NHL:BOS@MTL:2026-12-06"]["flags"], ["LOW_WHISTLE", "PROD_INDEX_DISAGREES"])
        self.assertIn("UNKNOWN_REF", self.rows["NHL:WPG@CHI:2026-12-06"]["flags"])
        stale = self.rows["NHL:COL@MIN:2026-12-25"]
        self.assertEqual(stale["ref_state_age_days"], 21)
        self.assertIn("STATE_STALE", stale["flags"])
        self.assertIn("FETCH_TIME_UNKNOWN", stale["flags"])
        self.assertFalse(stale["usable_prebet"])

    def test_post_tip_crew_never_flags(self):
        r = self.rows["NHL:DAL@STL:2026-12-06"]
        self.assertLess(r["ref_z"], -1)
        self.assertFalse(r["flag_low_whistle"])
        self.assertFalse(r["usable_prebet"])

    def test_bp88_replica(self):
        self.assertIsNone(m.bp88_veto_replica(None))
        self.assertTrue(m.bp88_veto_replica({"pp_opp_z": 1.0}))
        self.assertTrue(m.bp88_veto_replica({"pp_opp_z": 0.9, "pim_idx_per_game": 0.8}))
        self.assertFalse(m.bp88_veto_replica({"pp_opp_z": 0.99, "pim_z": 0.5, "pp_opp_idx_per_game": 0.15}))

    def test_every_row_is_inert(self):
        for r in self.rows.values():
            self.assertEqual((r["promoted"], r["weight"], r["p_shift"], r["stake_delta_usd"], r["action"], r["gate_effect"]),
                             (False, 0, 0, 0, "NONE", "none"))


class ShadowLegs(unittest.TestCase):
    def setUp(self):
        self.rows = {r["leg_key"]: r for r in m.shadow_legs(load("expected_c.jsonl") + load("fixture_d_legs.jsonl"))}

    def test_signs(self):
        self.assertAlmostEqual(self.rows["L1"]["signed_z"], -1.8167)   # NO points, first unit, high-whistle crew
        self.assertAlmostEqual(self.rows["L2"]["signed_z"], 1.8167)    # YES points, same game
        self.assertEqual(self.rows["L3"]["signed_z"], 0)               # no power-play role
        self.assertAlmostEqual(self.rows["L4"]["signed_z"], 1.3946)    # Dabble Less under a low-whistle crew
        self.assertAlmostEqual(self.rows["L5"]["signed_z"], -1.8167)   # NO Over total
        self.assertEqual(self.rows["L7"]["signed_z"], 0)               # spread carries no sign
        self.assertAlmostEqual(self.rows["L8"]["signed_z"], 0.2095)    # unknown role keeps the sign

    def test_advisory_and_audit(self):
        self.assertEqual(self.rows["L1"]["advisory"], "WHISTLE_HEADWIND")
        self.assertEqual(self.rows["L1"]["audit_status"], "WARN")
        self.assertTrue(self.rows["L1"]["ref_aligned_against"])
        self.assertEqual(self.rows["L2"]["advisory"], "WHISTLE_TAILWIND")
        self.assertEqual(self.rows["L6"]["advisory"], "NONE")
        self.assertEqual(self.rows["L9"]["ref_status"], "NO_GAME_ROW")

    def test_prot_required_on_every_kalshi_yes_player_prop(self):
        self.assertTrue(self.rows["L2"]["prot_required"])
        self.assertTrue(self.rows["L8"]["prot_required"])
        for k in ("L1", "L3", "L4", "L5", "L7"):
            self.assertFalse(self.rows[k]["prot_required"], k)

    def test_same_game_count_is_per_ticket_and_skips_no_role(self):
        self.assertEqual(self.rows["L1"]["same_game_no_pts_legs"], 2)   # L1 and L10; L3 has no role
        self.assertEqual(self.rows["L10"]["same_game_no_pts_legs"], 2)
        self.assertEqual(self.rows["L5"]["same_game_no_pts_legs"], 0)   # other ticket

    def test_event_id_join(self):
        self.assertEqual(self.rows["L4"]["game_key"], "NHL:BOS@MTL:2026-12-06")

    def test_shadow_probability_equals_base_while_coef_is_zero(self):
        for r in self.rows.values():
            self.assertEqual(r["p_shadow"], r["p_base"])
            self.assertEqual((r["p_shift"], r["stake_delta_usd"], r["action"], r["promoted"]), (0, 0, "NONE", False))

    def test_nonzero_coef_moves_only_usable_signed_legs(self):
        rows = {r["leg_key"]: r for r in m.shadow_legs(load("expected_c.jsonl") + load("fixture_d_legs.jsonl"), coef=0.1)}
        self.assertLess(rows["L1"]["p_shadow"], rows["L1"]["p_base"])
        self.assertGreater(rows["L2"]["p_shadow"], rows["L2"]["p_base"])
        self.assertEqual(rows["L3"]["p_shadow"], rows["L3"]["p_base"])
        self.assertEqual(rows["L6"]["p_shadow"], rows["L6"]["p_base"])
        self.assertEqual(rows["L1"]["action"], "NONE")


class Rounding(unittest.TestCase):
    def test_half_away_from_zero(self):
        self.assertEqual(m.r4(0.00005), 0.0001)
        self.assertEqual(m.r4(-0.00005), -0.0001)
        self.assertIsNone(m.r4(None))


if __name__ == "__main__":
    unittest.main()
