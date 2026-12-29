#!/usr/bin/env python3
"""Unit and golden tests for ozs_shadow.py (CLA-247, catalog NHL-09).

NOT EXECUTED in the research runner (python3 is refused there). The golden
files in tests/expected_*.jsonl were produced by the jq stage programs on the
fixtures in tests/, and every hand-computed number below was checked against
those jq outputs. Run from this folder:

    python3 -m unittest test_ozs_shadow -v
"""

import os
import unittest

import ozs_shadow as oz

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "tests")


def tp(name):
    return os.path.join(T, name)


def first_diff(a, b, path="$"):
    """Path of the first difference between two JSON values, or None."""
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                return "%s.%s missing on one side" % (path, k)
            d = first_diff(a[k], b[k], "%s.%s" % (path, k))
            if d:
                return d
        return None
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return "%s length %d != %d" % (path, len(a), len(b))
        for i, (x, y) in enumerate(zip(a, b)):
            d = first_diff(x, y, "%s[%d]" % (path, i))
            if d:
                return d
        return None
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None:
        return None if a is b else "%s: %r != %r" % (path, a, b)
    return None if a == b else "%s: %r != %r" % (path, a, b)


class PureFunctions(unittest.TestCase):

    def test_flip(self):
        self.assertEqual(oz.flip("O"), "D")
        self.assertEqual(oz.flip("D"), "O")
        self.assertEqual(oz.flip("N"), "N")

    def test_rounding_is_floor_half_up(self):
        self.assertEqual(oz.r4(0.227655), 0.2277)
        self.assertEqual(oz.r4(-0.0129032), -0.0129)
        self.assertEqual(oz.r4(-0.0875), -0.0875)
        self.assertIsNone(oz.r4(None))
        self.assertEqual(oz.r6(0.9299999), 0.93)

    def test_alt_matches_jq_alternative(self):
        self.assertEqual(oz.alt(None, 5), 5)
        self.assertEqual(oz.alt(False, 5), 5)
        self.assertEqual(oz.alt(0, 5), 0)
        self.assertEqual(oz.alt("", 5), "")

    def test_fmt_num(self):
        self.assertEqual(oz.fmt_num(0.2277), "0.2277")
        self.assertEqual(oz.fmt_num(-0.0129), "-0.0129")
        self.assertEqual(oz.fmt_num(0.0), "0")
        self.assertEqual(oz.fmt_num(4), "4")

    def test_window_credit_and_zone_flip(self):
        # Away side (team 2) wins a five-on-five draw in ITS offensive zone at t=60,
        # so the home side sees a defensive-zone start. A hit at t=100 (40 s) is
        # credited, a shot at t=101 (41 s) is not.
        pd = {"number": 1, "periodType": "REG"}
        g = {
            "id": 1, "gameDate": "2026-01-01", "startTimeUTC": "x", "gameState": "OFF",
            "homeTeam": {"id": 1, "abbrev": "AAA"}, "awayTeam": {"id": 2, "abbrev": "BBB"},
            "rosterSpots": [
                {"teamId": 1, "playerId": 11, "positionCode": "C"}, {"teamId": 1, "playerId": 12, "positionCode": "D"},
                {"teamId": 1, "playerId": 19, "positionCode": "G"},
                {"teamId": 2, "playerId": 21, "positionCode": "C"}, {"teamId": 2, "playerId": 22, "positionCode": "R"}],
            "plays": [
                {"typeDescKey": "faceoff", "periodDescriptor": pd, "timeInPeriod": "01:00", "situationCode": "1551",
                 "details": {"eventOwnerTeamId": 2, "zoneCode": "O", "winningPlayerId": 21, "losingPlayerId": 11}},
                {"typeDescKey": "hit", "periodDescriptor": pd, "timeInPeriod": "01:40", "situationCode": "1551",
                 "details": {"eventOwnerTeamId": 1, "zoneCode": "D", "hittingPlayerId": 12, "hitteePlayerId": 21}},
                {"typeDescKey": "shot-on-goal", "periodDescriptor": pd, "timeInPeriod": "01:41", "situationCode": "1551",
                 "details": {"eventOwnerTeamId": 2, "zoneCode": "O", "shootingPlayerId": 22}},
                {"typeDescKey": "giveaway", "periodDescriptor": pd, "timeInPeriod": "01:10", "situationCode": "1551",
                 "details": {"eventOwnerTeamId": 1, "zoneCode": "D", "playerId": 19}}],
        }
        row = oz.game_row(g)
        self.assertEqual(row["T"], {"eO": 0, "eD": 1, "eN": 0, "xO": 0, "xD": 0, "xN": 0})
        by = {q["p"]: q for q in row["P"]}
        self.assertEqual(sorted(by), [11, 12, 21, 22])                      # goalie 19 not emitted
        self.assertEqual((by[11]["o"], by[11]["d"], by[11]["fo"], by[11]["fd"]), (0, 1, 0, 1))
        self.assertEqual((by[12]["o"], by[12]["d"]), (0, 1))                 # hit at exactly 40 s
        self.assertEqual((by[21]["o"], by[21]["d"], by[21]["fo"], by[21]["fd"]), (1, 0, 1, 0))   # credited once
        self.assertEqual((by[22]["o"], by[22]["d"]), (0, 0))                 # 41 s: outside the window

    def test_index_hand_example(self):
        # Fixture skater 101: O=2, D=2, prior 80/20, forward means 7/11 (twin) and 110/210 (prior).
        # rel_twin = 0.5 - 0.636364 = -0.136364 ; rel_prior = 0.8 - 0.523810 = 0.276190
        # idx = 4/34 * -0.136364 + 30/34 * 0.276190 = -0.016043 + 0.243697 = 0.227655
        n, rt, rp, idx = oz.ozs_index(2, 2, [80, 20], 7 / 11, 110 / 210)
        self.assertEqual(n, 4)
        self.assertAlmostEqual(rt, -0.136364, places=6)
        self.assertAlmostEqual(rp, 0.276190, places=6)
        self.assertAlmostEqual(idx, 0.227655, places=6)
        self.assertEqual(oz.r4(idx), 0.2277)

    def test_index_prior_below_minimum_and_no_data(self):
        # 30 prior starts < 40: prior term is 0. idx = 2/32 * (1 - 7/11) = 0.022727
        n, rt, rp, idx = oz.ozs_index(2, 0, [10, 20], 7 / 11, 110 / 210)
        self.assertIsNone(rp)
        self.assertAlmostEqual(idx, 0.022727, places=6)
        # no counts and no usable prior: no index
        self.assertIsNone(oz.ozs_index(0, 0, None, 0.5, 0.5)[3])
        # prior only: idx equals rel_prior (0.6 - 0.2 = 0.4)
        self.assertAlmostEqual(oz.ozs_index(0, 0, [60, 40], 0.4, 0.2)[3], 0.4, places=12)
        # leak guard: no index even with data
        self.assertIsNone(oz.ozs_index(2, 2, [80, 20], 0.5, 0.5, leak=True)[3])

    def test_tercile_cuts(self):
        self.assertEqual(oz.tercile(-0.0331), 1)
        self.assertEqual(oz.tercile(-0.033), 1)          # the cut itself is middle (strict <)
        self.assertEqual(oz.tercile(-0.0875), 0)
        self.assertEqual(oz.tercile(0.0569), 1)
        self.assertEqual(oz.tercile(0.057), 2)
        self.assertIsNone(oz.tercile(None))
        self.assertEqual(oz.tercile_label(None), "na")

    def test_team_edge(self):
        self.assertAlmostEqual(oz.team_edge(0.55, 0.5), 0.05, places=12)
        self.assertIsNone(oz.team_edge(None, 0.5))
        self.assertIsNone(oz.team_edge(0.55, None))

    def test_missing_games(self):
        sch = [
            {"id": 1, "d": "2026-01-07", "h": "BBB", "a": "CCC", "ss": "OK"},
            {"id": 2, "d": "2026-01-07", "h": "AAA", "a": "CCC", "ss": "PPD"},     # postponed: ignored
            {"id": 3, "d": "2026-01-08", "h": "BBB", "a": "CCC", "ss": "OK"},      # the slate itself: ignored
            {"id": 4, "d": "2026-01-05", "h": "AAA", "a": "BBB", "ss": "OK"}]      # already in the state
        self.assertEqual(oz.missing_games(sch, "BBB", "2026-01-08", "2026-01-05"), 1)
        self.assertEqual(oz.missing_games(sch, "CCC", "2026-01-08", "2026-01-06"), 1)
        self.assertEqual(oz.missing_games(sch, "AAA", "2026-01-08", "2026-01-06"), 0)
        self.assertEqual(oz.missing_games(sch, "BBB", "2026-01-08", None), 2)      # team unknown to the state

    def test_rungs_and_hooks(self):
        sr = oz.rungs([0.02, 0.05, 0.13, 0.30, 0.25, 0.16, 0.06, 0.03], 1, 6)
        pr = oz.rungs([0.40, 0.40, 0.15, 0.05], 1, 3)
        self.assertEqual(sr, [[1, 0.98], [2, 0.93], [3, 0.8], [4, 0.5], [5, 0.25], [6, 0.09]])
        self.assertEqual(pr, [[1, 0.6], [2, 0.2], [3, 0.05]])
        h = oz.select_hooks(sr, pr)
        self.assertEqual(h["sog_floor"], {"rung": 2, "side": "YES", "prot": True, "p": 0.93})
        self.assertEqual(h["sog_no_ceiling"], {"rung": 6, "side": "NO", "prot": False, "p": 0.91})
        self.assertEqual(h["pts_floor"], {"rung": 1, "side": "YES", "prot": True, "p": 0.6})
        self.assertEqual(h["pts_no_ceiling"], {"rung": 3, "side": "NO", "prot": False, "p": 0.95})
        self.assertEqual(oz.rungs(None, 1, 3), [])
        self.assertEqual(oz.rungs([0.7, 0.3], 1, 3), [[1, 0.3], [2, 0], [3, 0]])   # short pmf: tail 0
        empty = oz.select_hooks([], [])
        self.assertEqual(empty, {"sog_floor": None, "sog_no_ceiling": None, "pts_floor": None, "pts_no_ceiling": None})

    def test_every_yes_hook_is_protected(self):
        h = oz.select_hooks(oz.rungs([0.02, 0.05, 0.93], 1, 6), oz.rungs([0.3, 0.7], 1, 3))
        for hook in h.values():
            if hook is not None:
                self.assertEqual(hook["prot"], hook["side"] == "YES")

    def test_sog_floor_rel_flag(self):
        floor = [[1, 0.95], [2, 0.91], [3, 0.7]]
        self.assertTrue(oz.sog_floor_rel_flag(floor, 0.0227))        # fixture "alpha two": 2+ at 91%, idx 0.0227 < 0.052
        self.assertFalse(oz.sog_floor_rel_flag(floor, 0.2277))       # sheltered skater
        self.assertFalse(oz.sog_floor_rel_flag(floor, 0.052))        # the cut itself is not below the cut
        self.assertFalse(oz.sog_floor_rel_flag(floor, None))         # no index (leak guard, no data)
        self.assertFalse(oz.sog_floor_rel_flag([[1, 0.7], [2, 0.35]], -0.2652))   # no rung at 90%+
        self.assertFalse(oz.sog_floor_rel_flag([], -0.2652))

    def test_c_round(self):
        self.assertEqual(oz.c_round((0.92 - 0.9) * 100), 2)
        self.assertEqual(oz.c_round(0.92 * 100), 92)
        self.assertEqual(oz.c_round(4.5), 5)
        self.assertEqual(oz.c_round(-2.5), -3)

    def test_fold_name_and_team_map(self):
        self.assertEqual(oz.fold_name("Brávo Öne"), "bravoone")       # accented spelling of "bravo one"
        self.assertEqual(oz.fold_name("bravo one"), "bravoone")
        self.assertEqual(oz.fold_name("Tomáš Hertl"), "tomashertl")
        self.assertEqual(oz.fold_name("O'Reilly-Smith Jr."), "oreillysmithjr")
        for short, full in (("LA", "LAK"), ("NJ", "NJD"), ("SJ", "SJS"), ("TB", "TBL"), ("UTAH", "UTA"), ("BOS", "BOS")):
            self.assertEqual(oz.map_team(short), full)

    def test_fold_d_caron_to_d(self):
        self.assertEqual(oz.fold_name("ďa"), "da")                         # lower-case d-caron
        self.assertEqual(oz.fold_name("Ďa"), "da")                         # upper-case d-caron
        self.assertEqual(oz.fold_name("ťa"), "ta")                         # t-caron still folds to t
        self.assertEqual(oz.fold_name("Ondřej Ďurko"), "ondrejdurko")

    def _join_shadow(self):
        def sh(name, team):
            return {"schema": oz.SHADOW_SCHEMA, "name_key": name, "team": team, "game_id": 1, "player_id": 7,
                    "pos_group": "F", "ozs_idx": 0.0, "ozs_tercile": 1, "ozs_label": "mid", "status": ["OK"],
                    "flag_low_ozs_points_no_watch": False, "audit_note": "note"}
        return [sh("sam twin", "AAA"), sh("sam twin", "BBB"), sh("solo guy", "CCC")]

    def _join_of(self, player, team):
        leg = {"market": "player_points", "side": "no", "ask": 0.92, "bid": 0.9, "ticker": "KXNHLPTS-X-1",
               "player": player, "team": team}
        return oz.annotate_legs(self._join_shadow(), [leg])[0]

    def test_join_name_team(self):
        r = self._join_of("Sam Twin", "BBB")
        self.assertEqual((r["joined"], r["join"]), (True, "name_team"))
        self.assertEqual(self._join_of("Solo Guy", "CCC")["join"], "name_team")

    def test_join_name_only(self):
        r = self._join_of("Solo Guy", "TB")                # team differs, exactly one row carries the name
        self.assertEqual((r["joined"], r["join"], r["team"]), (True, "name_only", "TBL"))

    def test_join_null(self):
        r = self._join_of("Sam Twin", "CCC")               # two candidates, neither on the leg team
        self.assertEqual((r["joined"], r["join"], r["status"]), (False, None, ["NO_JOIN"]))
        r = self._join_of("Zed Nobody", "AAA")             # unknown name
        self.assertEqual((r["joined"], r["join"]), (False, None))

    def test_annotate_join_paths(self):
        def sh(name, team, flag):
            return {"schema": oz.SHADOW_SCHEMA, "name_key": name, "team": team, "game_id": 1, "player_id": 7,
                    "pos_group": "F", "ozs_idx": -0.1, "ozs_tercile": 0, "ozs_label": "low", "status": ["OK"],
                    "flag_low_ozs_points_no_watch": flag, "audit_note": "note"}
        shadow = [sh("sam twin", "AAA", True), sh("sam twin", "BBB", False), sh("solo guy", "CCC", True)]
        leg = {"market": "player_points", "side": "no", "ask": 0.92, "bid": 0.9, "ticker": "KXNHLPTS-X-1"}
        rows = oz.annotate_legs(shadow, [
            dict(leg, player="Sam Twin", team="AAA"),      # name + team
            dict(leg, player="Sam Twin", team="CCC"),      # two candidates, no team match: no join
            dict(leg, player="Solo Guy", team="TB"),       # unique-name fallback, team code mapped
            dict(leg, player="Solo Guy", team="CCC", ask=0.93, bid=0.88),   # 5c wide: not tight
            dict(leg, player="Solo Guy", team="CCC", ask=0.894, bid=0.88),  # 89c after rounding: below 90c
            dict(leg, player="Solo Guy", team="CCC", market="player_shots_on_goal")])
        self.assertEqual([r["joined"] for r in rows], [True, False, True, True, True, True])
        self.assertEqual([r["watch_s1"] for r in rows], [True, False, True, False, False, False])
        self.assertEqual([r["watch_s1_out_of_scope"] for r in rows], [False, False, False, True, True, True])
        self.assertEqual(rows[1]["status"], ["NO_JOIN"])
        self.assertEqual(rows[2]["team"], "TBL")
        self.assertEqual(rows[0]["ozs_tercile"], 0)        # jq `0 // null` keeps 0
        for r in rows:
            self.assertEqual((r["prob_delta"], r["action"], r["shadow_only"]), (0, "none", True))

    def test_annotate_prot_rule(self):
        base = {"market": "player_points", "player": "Nobody", "team": "AAA", "ask": 0.6, "bid": 0.58}
        rows = oz.annotate_legs([], [
            dict(base, side="yes", ticker="KXNHLPTS-A-1"),
            dict(base, side="YES", ticker="KXNHLPTSPROT-A-1"),
            dict(base, side="no", ticker="KXNHLPTS-A-1"),
            dict(base, side="less")])
        self.assertEqual([r["prot_ok"] for r in rows], [False, True, True, True])
        self.assertEqual([r["yes_player_prop"] for r in rows], [True, True, False, False])
        self.assertIn("requires PROT", rows[0]["audit_note"])
        self.assertEqual(rows[3]["leg"], ":less")          # no ticker and no leg id: degenerate id, as in jq

    def test_grading(self):
        yes = {"rung": 2, "side": "YES", "prot": True, "p": 0.91}
        no = {"rung": 6, "side": "NO", "prot": False, "p": 0.95}
        self.assertEqual(oz.grade_hook(yes, 1, "GRADED")["hit"], 0)     # 1 shot misses a 2+ floor
        self.assertEqual(oz.grade_hook(yes, 2, "GRADED")["hit"], 1)
        self.assertEqual(oz.grade_hook(no, 5, "GRADED")["hit"], 1)      # NO on 6+ wins at 5
        self.assertEqual(oz.grade_hook(no, 6, "GRADED")["hit"], 0)
        self.assertIsNone(oz.grade_hook(yes, 9, "DNP")["hit"])
        self.assertIsNone(oz.grade_hook(None, 9, "GRADED"))


class Goldens(unittest.TestCase):
    """The port must reproduce the jq outputs on the fixtures exactly."""

    PBP = ["fixture_pbp_g1.json", "fixture_pbp_g2.json", "fixture_pbp_g3.json", "fixture_pbp_g4.json"]
    ASOF = "2026-01-08T17:00:00Z"

    def check(self, got, expected_file):
        want = oz.load_jsonl(tp(expected_file))
        self.assertEqual(len(got), len(want), expected_file)
        for i, (g, w) in enumerate(zip(got, want)):
            d = first_diff(g, w, "%s[%d]" % (expected_file, i))
            self.assertIsNone(d, d)

    def games(self):
        return [oz.game_row(oz.load_json(tp(f))) for f in self.PBP]

    def test_stage1_games(self):
        self.check(self.games(), "expected_games.jsonl")

    def test_stage2_state(self):
        rows = oz.build_state(oz.load_jsonl(tp("expected_games.jsonl")), oz.load_jsonl(tp("fixture_prior.jsonl")),
                              oz.load_json(tp("fixture_cutoff.json"))["cutoff"])
        self.check(rows, "expected_state.jsonl")
        league = rows[0]
        self.assertEqual(league["games"], 2)             # g3 is on the cutoff date, g4 is not final
        self.assertEqual(league["games_not_used"], 2)
        self.assertAlmostEqual(league["pos_mean_twin"]["F"], 7 / 11, places=12)
        self.assertAlmostEqual(league["pos_mean_twin"]["D"], 0.4, places=12)
        self.assertAlmostEqual(league["pos_mean_prior"]["F"], 110 / 210, places=12)
        self.assertAlmostEqual(league["pos_mean_prior"]["D"], 0.2, places=12)

    def test_stage2_state_late_cutoff(self):
        rows = oz.build_state(oz.load_jsonl(tp("expected_games.jsonl")), oz.load_jsonl(tp("fixture_prior.jsonl")),
                              oz.load_json(tp("fixture_cutoff_late.json"))["cutoff"])
        self.check(rows, "expected_state_late.jsonl")

    def shadow(self, state_file):
        return oz.shadow_rows(oz.load_jsonl(tp(state_file)), oz.load_json(tp("fixture_pred.json")),
                              [oz.load_json(tp("fixture_schedule.json"))], self.ASOF)

    def test_stage3_shadow(self):
        rows = self.shadow("expected_state.jsonl")
        self.check(rows, "expected_shadow.jsonl")
        by = {r["name_key"]: r for r in rows}
        self.assertEqual(by["alpha one"]["ozs_idx"], 0.2277)
        self.assertEqual(by["alpha one"]["ozs_label"], "high")
        self.assertEqual(by["alpha two"]["ozs_label"], "mid")
        self.assertEqual(by["bravo one"]["ozs_idx"], -0.2652)
        self.assertTrue(by["bravo one"]["flag_low_ozs_points_no_watch"])       # low forward
        self.assertFalse(by["bravo three"]["flag_low_ozs_points_no_watch"])    # low defenceman
        self.assertTrue(by["bravo three"]["flag_low_ozs_sog_floor_note"])
        self.assertEqual(by["bravo ghost"]["status"], ["NO_DATA", "STALE_STATE"])
        self.assertEqual(by["charlie one"]["status"], ["STALE_STATE", "THIN", "TEAM_CHANGED"])
        self.assertEqual(by["charlie two"]["status"], ["NO_SCHEDULE", "THIN"])
        self.assertEqual(sum(1 for r in rows if "STALE_STATE" in r["status"]), 5)
        self.assertEqual(by["alpha one"]["team_games_missing"], 0)             # postponed and preseason games ignored
        self.assertEqual([r["name_key"] for r in rows if r["flag_low_ozs_sog_floor_rel"]], ["alpha two"])
        self.assertFalse(by["alpha one"]["flag_low_ozs_sog_floor_rel"])        # floor rung but index 0.2277 >= 0.052
        self.assertFalse(by["bravo one"]["flag_low_ozs_sog_floor_rel"])        # low index but no rung at 90%+
        for r in rows:
            self.assertEqual(r["sog_floor_rel_cut"], 0.052)
            self.assertEqual((r["prob_delta"], r["action"], r["shadow_only"]), (0, "none", True))

    def test_stage3_leak_guard(self):
        rows = self.shadow("expected_state_late.jsonl")
        self.check(rows, "expected_shadow_leak.jsonl")
        for r in rows:
            self.assertIn("LEAK_GUARD", r["status"])
            self.assertIsNone(r["ozs_idx"])
            self.assertIsNone(r["ozs_tercile"])
            self.assertFalse(r["flag_low_ozs_points_no_watch"] or r["flag_low_ozs_sog_floor_note"]
                             or r["flag_low_ozs_sog_floor_rel"] or r["flag_home_edge_watch"])
            # no count from the leaked state may appear anywhere in the row
            self.assertEqual((r["games"], r["twin_oz"], r["twin_dz"], r["twin_nz"], r["n_twin"]), (0, 0, 0, 0, 0))
            self.assertEqual(r["pos_group"], "F")
            for key in ("prior_oz", "prior_dz", "rel_twin", "rel_prior", "fo_share", "team_oz_share", "team_edge"):
                self.assertIsNone(r[key], key)
            self.assertNotIn("TEAM_CHANGED", r["status"])
            self.assertIn(" n=0 ", r["audit_note"])

    def test_stage3_team_edge(self):
        rows = self.shadow("fixture_state_g5.jsonl")
        self.check(rows, "expected_shadow_g5.jsonl")
        by = {r["name_key"]: r for r in rows}
        self.assertEqual(by["bravo one"]["team_edge"], 0.05)                   # 0.55 - 0.50, home side
        self.assertTrue(by["bravo one"]["flag_home_edge_watch"])
        self.assertEqual(by["charlie three"]["team_edge"], -0.05)              # away side: never flagged
        self.assertFalse(by["charlie three"]["flag_home_edge_watch"])
        self.assertIsNone(by["alpha one"]["team_edge"])                        # opponent has no state

    def test_stage4_postmortem(self):
        rows = oz.postmortem_rows(oz.load_jsonl(tp("expected_shadow.jsonl")), [oz.load_json(tp("fixture_box.json"))],
                                  oz.load_jsonl(tp("expected_games.jsonl")))
        self.check(rows, "expected_pm.jsonl")
        by = {r["name_key"]: r for r in rows}
        self.assertEqual(by["alpha two"]["graded"]["sog_floor"]["hit"], 0)     # 1 shot against a 2+ floor
        self.assertEqual(by["alpha one"]["graded"]["sog_floor"]["hit"], 1)
        self.assertEqual(by["alpha one"]["toi_s"], 1110)
        self.assertEqual(by["alpha four"]["grade_status"], "DNP")              # ice time 00:00
        self.assertEqual(by["prior only"]["grade_status"], "DNP")              # absent from the box
        self.assertEqual(by["bravo one"]["grade_status"], "NO_BOX")
        self.assertEqual((by["bravo one"]["real_oz"], by["bravo one"]["real_dz"]), (1, 0))
        self.assertTrue(by["alpha two"]["flag_low_ozs_sog_floor_rel"])         # passed through from the shadow row
        self.assertFalse(by["alpha one"]["flag_low_ozs_sog_floor_rel"])

    def test_stage5_legs(self):
        rows = oz.annotate_legs(oz.load_jsonl(tp("expected_shadow.jsonl")), oz.load_jsonl(tp("fixture_legs.jsonl")))
        self.check(rows, "expected_legs.jsonl")
        self.assertEqual([r["watch_s1"] for r in rows], [True, False, False, False, False, False, False])
        self.assertEqual([r["watch_s1_out_of_scope"] for r in rows], [False, True, False, False, True, False, False])
        self.assertEqual([r["prot_ok"] for r in rows], [True, True, False, True, True, True, True])
        self.assertEqual([r["joined"] for r in rows], [True, True, True, True, True, False, True])
        self.assertEqual([r["join"] for r in rows], ["name_team", "name_team", "name_team", "name_team",
                                                     "name_team", None, "name_only"])
        self.assertEqual(rows[4]["player_id"], 201)        # accented Dabble spelling folds onto "bravo one"
        self.assertEqual(rows[5]["status"], ["NO_JOIN"])
        self.assertEqual((rows[6]["team"], rows[6]["player_id"]), ("TBL", 302))   # TB -> TBL, unique-name fallback

    def test_end_to_end_chain(self):
        games = self.games()
        state = oz.build_state(games, oz.load_jsonl(tp("fixture_prior.jsonl")), "2026-01-08")
        shadow = oz.shadow_rows(state, oz.load_json(tp("fixture_pred.json")),
                                [oz.load_json(tp("fixture_schedule.json"))], self.ASOF)
        pm = oz.postmortem_rows(shadow, [oz.load_json(tp("fixture_box.json"))], games)
        self.check(shadow, "expected_shadow.jsonl")
        self.check(pm, "expected_pm.jsonl")


if __name__ == "__main__":
    unittest.main()
