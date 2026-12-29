#!/usr/bin/env python3
"""Unit tests for the CLA-221 prototype (standard library only).

Run from this folder:  python3 -m unittest test_nfl05_blitz_qb_response -v

NOT EXECUTED in the session that wrote them (the research runner refuses Python). Every
expected number below was either derived by hand from the formula in the test, or printed
by the jq implementation on 2026-12-27 (marked "jq"). A failure on first run therefore
means the Python port and the jq programs disagree, and the jq value is the reference.
"""
import csv
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import nfl05_blitz_qb_response as m  # noqa: E402

FIX = os.path.join(HERE, "tests")
LGB = 0.011783323189287888   # jq: 484 defensive-back QB hits / 41,075 dropbacks, 2020-2021
LGP = 0.15038344491783323    # jq: 6,177 QB hits / 41,075 dropbacks


class TestBuckets(unittest.TestCase):
    def test_bucket3_edges(self):
        self.assertIsNone(m.bucket3(None))
        self.assertEqual(m.bucket3(0.0), "lo")
        self.assertEqual(m.bucket3(0.3333), "lo")
        self.assertEqual(m.bucket3(0.3334), "mid")
        self.assertEqual(m.bucket3(0.6666), "mid")
        self.assertEqual(m.bucket3(0.6667), "hi")
        self.assertEqual(m.bucket3(1.0), "hi")

    def test_game_bucket_edges(self):
        self.assertIsNone(m.game_bucket(None))
        self.assertEqual(m.game_bucket(0.407), "lo")
        self.assertEqual(m.game_bucket(0.408), "mid")
        self.assertEqual(m.game_bucket(0.591), "mid")
        self.assertEqual(m.game_bucket(0.592), "hi")

    def test_resp_bucket_edges(self):
        self.assertIsNone(m.resp_bucket(None))
        self.assertEqual(m.resp_bucket(-0.342), "bad")
        self.assertEqual(m.resp_bucket(-0.3419), "mid")
        self.assertEqual(m.resp_bucket(0.1269), "mid")
        self.assertEqual(m.resp_bucket(0.127), "good")


class TestKickoff(unittest.TestCase):
    def test_eastern_to_utc(self):
        self.assertEqual(m.iso_utc(m.kickoff_utc("2026-12-27", "13:00")), "2026-12-27T18:00:00Z")
        self.assertEqual(m.iso_utc(m.kickoff_utc("2026-09-13", "13:00")), "2026-09-13T17:00:00Z")
        # daylight time ends at 02:00 on the first Sunday of November (2026-11-01)
        self.assertEqual(m.iso_utc(m.kickoff_utc("2026-11-01", "13:00")), "2026-11-01T18:00:00Z")
        self.assertEqual(m.iso_utc(m.kickoff_utc("2026-10-25", "20:20")), "2026-10-26T00:20:00Z")
        self.assertIsNone(m.kickoff_utc("2026-12-27", ""))
        self.assertIsNone(m.kickoff_utc(None, "13:00"))


class TestCharted(unittest.TestCase):
    def setUp(self):
        self.plays = m.read_jsonl(os.path.join(FIX, "fixture_ftn_dropbacks.jsonl"))

    def test_sanitize_rejects_52_and_63(self):
        self.assertEqual(m.sanitize_ftn({"n_blitzers": 52, "n_pass_rushers": 4}), ("invalid", None, None))
        self.assertEqual(m.sanitize_ftn({"n_blitzers": 63, "n_pass_rushers": 63}), ("invalid", None, None))
        self.assertEqual(m.sanitize_ftn({"n_blitzers": 5, "n_pass_rushers": 4}), ("inconsistent", None, None))
        self.assertEqual(m.sanitize_ftn({"n_blitzers": None, "n_pass_rushers": 4}), ("missing", None, None))
        self.assertEqual(m.sanitize_ftn({"n_blitzers": "", "n_pass_rushers": 4}), ("missing", None, None))
        self.assertEqual(m.sanitize_ftn({"n_pass_rushers": 4}), ("missing", None, None))
        self.assertEqual(m.sanitize_ftn({"n_blitzers": 1, "n_pass_rushers": 5}), ("ok", 1, 1))
        self.assertEqual(m.sanitize_ftn({"n_blitzers": 0, "n_pass_rushers": 5}), ("ok", 0, 1))
        self.assertEqual(m.sanitize_ftn({"n_blitzers": 2, "n_pass_rushers": 4}), ("ok", 1, 0))
        self.assertEqual(m.sanitize_ftn({"n_blitzers": "1", "n_pass_rushers": "5"}), ("ok", 1, 1))

    def test_game_table_matches_jq(self):
        tab = {g["game_id"]: g for g in m.ftn_game_table(self.plays)}
        g1 = tab["2026_01_BBB_AAA"]            # jq: 12, 10, 4, 5, 2, 0, 0.1667, dropped
        self.assertEqual((g1["dropbacks"], g1["valid"], g1["blitz"], g1["rush5"]), (12, 10, 4, 5))
        self.assertEqual((g1["invalid"], g1["inconsistent"], g1["missing"]), (2, 0, 0))
        self.assertAlmostEqual(g1["invalid_share"], 1.0 / 6.0, places=12)
        self.assertTrue(g1["dropped"])
        g2 = tab["2026_02_AAA_CCC"]            # jq: 7, 6, 3, 2, 0, 1, 0, kept
        self.assertEqual((g2["dropbacks"], g2["valid"], g2["blitz"], g2["rush5"]), (7, 6, 3, 2))
        self.assertEqual((g2["invalid"], g2["inconsistent"]), (0, 1))
        self.assertFalse(g2["dropped"])

    def test_shrunk_rate(self):
        self.assertAlmostEqual(m.shrunk_rate(46, 150, 0.27, 150), 0.28833333333333333, places=12)

    @staticmethod
    def _games(extra=()):
        base = [(1, 40, 12, False), (2, 35, 7, False), (3, 30, 9, False), (4, 45, 18, False),
                (5, 10, 10, True)]
        rows = []
        for week, valid, blitz, dropped in list(base) + list(extra):
            rows.append({"game_id": "g%d" % week, "defteam": "AAA", "posteam": "X", "season": 2026,
                         "week": week, "t": 202600 + week, "dropbacks": valid, "valid": valid,
                         "blitz": blitz, "rush5": blitz, "invalid": valid if dropped else 0,
                         "inconsistent": 0, "missing": 0,
                         "invalid_share": 1.0 if dropped else 0.0, "dropped": dropped})
        return rows

    def test_defence_asof_window_drop_rule_and_no_lookahead(self):
        st = m.ftn_defence_asof(self._games(), "AAA", 202606, 2026, 0.27)
        self.assertEqual(st["games_8"], 5)
        self.assertEqual(st["valid_8"], 150)                 # the dropped game adds nothing
        self.assertEqual(st["dropped_games_16"], 1)
        self.assertAlmostEqual(st["rate_8"], 0.28833333333333333, places=12)
        self.assertAlmostEqual(st["rate_16"], 0.28833333333333333, places=12)
        future = self._games(extra=[(6, 50, 50, False), (7, 50, 50, False)])
        self.assertEqual(m.ftn_defence_asof(future, "AAA", 202606, 2026, 0.27), st)
        thin = m.ftn_defence_asof(self._games(), "AAA", 202604, 2026, 0.27)   # 3 prior games
        self.assertIsNone(thin["rate_8"])
        self.assertIsNone(m.ftn_defence_asof(self._games(), "ZZZ", 202606, 2026, 0.27)["rate_16"])

    def test_league_rate_falls_back_when_thin(self):
        self.assertEqual(m.ftn_league_rate(self._games(), 202606), m.FTN_LEAGUE_BLITZ_PRIOR)
        big = [{"t": 202601, "dropped": False, "blitz": 900, "valid": 3000}]
        self.assertAlmostEqual(m.ftn_league_rate(big, 202602), 0.30, places=12)
        self.assertEqual(m.ftn_league_rate(big, 202601), m.FTN_LEAGUE_BLITZ_PRIOR)   # not before

    def test_qb_response_formula(self):
        plays = []
        for i in range(60):       # blitzed: 5.0 yards per dropback, 6 sacks, 12 checkdowns
            plays.append({"passer_id": "q9", "game_id": "2026_03_X_Y", "season": 2026, "week": 3,
                          "n_blitzers": 1, "n_pass_rushers": 5, "yards_gained": 5,
                          "sack": 1 if i < 6 else 0, "read_thrown": "CHK" if i < 12 else "1",
                          "is_screen_pass": 0, "qb_scramble": 0})
        for i in range(140):      # not blitzed: 7.0 yards per dropback, 7 sacks, 14 checkdowns
            plays.append({"passer_id": "q9", "game_id": "2026_03_X_Y", "season": 2026, "week": 3,
                          "n_blitzers": 0, "n_pass_rushers": 4, "yards_gained": 7,
                          "sack": 1 if i < 7 else 0, "read_thrown": "CHK" if i < 14 else "1",
                          "is_screen_pass": 0, "qb_scramble": 0})
        r = m.ftn_qb_response(plays, "q9", m.tcode(2026, 4), 2026)
        self.assertEqual((r["blitzed_dropbacks"], r["other_dropbacks"]), (60, 140))
        self.assertAlmostEqual(r["ypd_vs_blitz"], -1.0, places=12)       # 0.5 * (5 - 7)
        self.assertAlmostEqual(r["sack_vs_blitz"], 0.025, places=12)     # 0.5 * (0.10 - 0.05)
        self.assertAlmostEqual(r["chk_shift"], 0.05, places=12)          # 0.5 * (0.20 - 0.10)
        same_week = m.ftn_qb_response(plays, "q9", m.tcode(2026, 3), 2026)   # nothing is prior
        self.assertEqual(same_week["blitzed_dropbacks"], 0)
        self.assertIsNone(same_week["ypd_vs_blitz"])

    def test_qb_response_too_thin_on_fixture(self):
        r = m.ftn_qb_response(self.plays, "q1", m.tcode(2026, 2), 2026)
        self.assertEqual((r["blitzed_dropbacks"], r["other_dropbacks"]), (4, 6))   # jq: 4 and 6
        self.assertIsNone(r["ypd_vs_blitz"])

    def test_matchup_shift(self):
        shift = m.matchup_ypd_shift(0.28833333333333333, 0.27, -1.0)
        self.assertAlmostEqual(shift, -0.018333333333333333, places=12)
        self.assertAlmostEqual(shift * 38, -0.6966666666666667, places=9)   # yards per game
        self.assertIsNone(m.matchup_ypd_shift(None, 0.27, -1.0))
        self.assertIsNone(m.matchup_ypd_shift(0.3, 0.27, None))


class TestBoxTwin(unittest.TestCase):
    def setUp(self):
        rows = m.read_jsonl(os.path.join(FIX, "fixture_dtg_phi_2026.jsonl"))
        self.rows = sorted(rows, key=lambda r: r["t"])

    def test_phi_week16_golden(self):
        prior = m.prior_games(self.rows, 202616, 2026)
        self.assertEqual(len(prior), 14)                       # weeks 1-9 and 11-15
        st = m.window_state(prior, LGB, LGP)
        self.assertEqual((st["n8"], st["db8"], st["dbqh8"], st["qh8"], st["sk8"]), (8, 262, 2, 43, 24))
        self.assertEqual(st["last_t"], 202615)
        self.assertAlmostEqual(st["bz"], 0.009144413782507726, places=12)    # jq
        self.assertAlmostEqual(st["pr"], 0.15912018625649268, places=12)     # jq
        self.assertAlmostEqual(st["dsk"], 0.0916030534351145, places=12)     # jq: 24 / 262
        # the fixture holds 2026 only, so the long window is 14 games (the real one is 16)
        self.assertEqual((st["n16"], st["db16"], st["dbqh16"]), (14, 487, 3))
        self.assertAlmostEqual(st["bz16"], (3 + 150 * LGB) / (487 + 150), places=15)
        self.assertAlmostEqual(st["bz16"], 0.007484299024165122, places=12)  # jq

    def test_no_lookahead(self):
        base = m.window_state(m.prior_games(self.rows, 202616, 2026), LGB, LGP)
        tampered = [dict(r) for r in self.rows]
        for r in tampered:
            if r["t"] >= 202616:
                r["dbqh"], r["qh"], r["att"] = 99, 99, 1
        tampered.append(dict(self.rows[-1], t=202617, w=17, g="later", dbqh=50, qh=50))
        again = m.window_state(m.prior_games(sorted(tampered, key=lambda r: r["t"]), 202616, 2026), LGB, LGP)
        self.assertEqual(base, again)

    def test_min_games_and_season_gap(self):
        self.assertIsNone(m.window_state(m.prior_games(self.rows, 202604, 2026), LGB, LGP)["bz"])
        self.assertIsNotNone(m.window_state(m.prior_games(self.rows, 202605, 2026), LGB, LGP)["bz"])
        self.assertEqual(m.prior_games(self.rows, 202816, 2028), [])    # two seasons later

    def test_ranks(self):
        states = [{"bz": i, "bz16": 10 - i, "pr": 5} for i in range(8)]
        m.add_ranks(states)
        for i, s in enumerate(states):
            self.assertAlmostEqual(s["bzr"], i / 7.0, places=12)
            self.assertAlmostEqual(s["bz16r"], (7 - i) / 7.0, places=12)
            self.assertEqual(s["prr"], 0.0)                     # ties: nobody is strictly lower
        few = [{"bz": i, "bz16": i, "pr": i} for i in range(7)]
        m.add_ranks(few)
        self.assertTrue(all("bzr" not in s for s in few))       # fewer than 8 rated defences

    def test_league_priors(self):
        rows = [{"s": 2021, "dbqh": 1, "qh": 10, "att": 90, "osk": 10},
                {"s": 2020, "dbqh": 1, "qh": 10, "att": 95, "osk": 5},
                {"s": 2022, "dbqh": 50, "qh": 50, "att": 10, "osk": 0}]
        lgb, lgp = m.league_priors(rows)
        self.assertAlmostEqual(lgb, 0.01, places=12)
        self.assertAlmostEqual(lgp, 0.10, places=12)

    def test_expected_qb(self):
        qb = [{"pid": "qA", "nm": "A", "s": 2026, "w": 1, "g": "g1", "tm": "AAA", "att": 30, "py": 200, "sk": 1},
              {"pid": "qA", "nm": "A", "s": 2026, "w": 2, "g": "g2", "tm": "AAA", "att": 5, "py": 20, "sk": 0},
              {"pid": "qB", "nm": "B", "s": 2026, "w": 2, "g": "g2", "tm": "AAA", "att": 25, "py": 180, "sk": 2}]
        self.assertEqual(m.expected_qb(qb, "AAA", 202603)["pid"], "qB")
        self.assertEqual(m.expected_qb(qb, "AAA", 202602)["pid"], "qA")
        self.assertIsNone(m.expected_qb(qb, "AAA", 202601))
        self.assertIsNone(m.expected_qb(qb, "ZZZ", 202603))

    def test_qb_response_twin_formula(self):
        def game(week, att, sk, py):
            return {"pid": "q", "s": 2026, "w": week, "g": "g%d" % week, "tm": "AAA",
                    "att": att, "sk": sk, "py": py}
        games = [game(1, 30, 2, 200), game(2, 28, 0, 160),                       # blitz-heavy
                 game(3, 35, 1, 280), game(4, 30, 2, 250), game(5, 40, 0, 280),  # the rest
                 game(6, 10, 0, 300),      # under 15 attempts: ignored
                 game(7, 30, 0, 300),      # opponent has no rank: ignored
                 game(9, 30, 9, 0)]        # not before the cutoff: ignored
        ranks = {("g1", "AAA"): 0.9, ("g2", "AAA"): 0.667, ("g3", "AAA"): 0.1,
                 ("g4", "AAA"): 0.5, ("g5", "AAA"): 0.666, ("g6", "AAA"): 0.9, ("g9", "AAA"): 0.9}
        r = m.qb_response_twin(games, 202609, 2026, ranks)
        self.assertEqual((r["nh"], r["nl"]), (2, 3))
        self.assertAlmostEqual(r["r_ypd"], (2.0 / 6.0) * (360.0 / 60.0 - 810.0 / 108.0), places=12)
        self.assertAlmostEqual(r["r_ypd"], -0.5, places=12)
        self.assertAlmostEqual(r["r_sk"], (2.0 / 6.0) * (2.0 / 60.0 - 3.0 / 108.0), places=12)
        thin = m.qb_response_twin(games, 202605, 2026, ranks)   # two "rest" games only
        self.assertEqual((thin["nh"], thin["nl"]), (2, 2))
        self.assertIsNone(thin["r_ypd"])

    def test_tables_from_weekly(self):
        cols = ["player_id", "player_display_name", "position", "position_group", "season", "week",
                "game_id", "team", "opponent_team", "completions", "attempts", "passing_yards",
                "sacks_suffered", "carries", "def_sacks", "def_qb_hits"]
        data = [["p1", "Passer One", "QB", "QB", 2026, 1, "2026_01_BBB_AAA", "BBB", "AAA", 20, 30, 210, 2, 3, "", ""],
                ["d1", "Safety", "SS", "DB", 2026, 1, "2026_01_BBB_AAA", "AAA", "BBB", "", "", "", "", "", 0, 1],
                ["d2", "End", "DE", "DL", 2026, 1, "2026_01_BBB_AAA", "AAA", "BBB", "", "", "", "", "", 1.5, 2]]
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "weekly.csv")
            with open(path, "w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                w.writerow(cols)
                w.writerows(data)
            dtg, qb = m.tables_from_weekly([path])
        self.assertEqual(len(dtg), 1)
        row = dtg[0]
        self.assertEqual((row["d"], row["o"], row["t"]), ("AAA", "BBB", 202601))
        self.assertEqual((row["qh"], row["dbqh"], row["sk"], row["att"], row["osk"]), (3.0, 1.0, 1.5, 30.0, 2.0))
        self.assertEqual((qb[0]["pid"], qb[0]["tm"], qb[0]["att"], qb[0]["sk"]), ("p1", "BBB", 30.0, 2.0))


def _synthetic_week():
    """Eight teams, five prior games each; defence i has more DB hits the larger i is."""
    dtg = [{"g": "old%d" % k, "d": "OLD", "o": "X", "s": 2021, "w": k, "t": 202100 + k,
            "qh": 10, "sk": 2, "dbqh": 1, "att": 90, "osk": 10} for k in (1, 2)]
    qb, sched = [], []
    for i in range(8):
        team = "T%d" % i
        for week in range(1, 6):
            dtg.append({"g": "2026_%02d_x_%s" % (week, team), "d": team, "o": "OPP", "s": 2026,
                        "w": week, "t": 202600 + week, "qh": 3 + i, "sk": 1, "dbqh": i,
                        "att": 30, "osk": 2})
        qb.append({"pid": "q%d" % i, "nm": "QB %d" % i, "s": 2026, "w": 5, "g": "p%d" % i,
                   "tm": team, "opp": "OPP", "att": 30, "cmp": 20, "py": 220, "sk": 2, "car": 3})
    for a, h in ((0, 7), (1, 6), (2, 5), (3, 4)):
        sched.append({"g": "2026_06_T%d_T%d" % (a, h), "s": 2026, "w": 6, "gameday": "2026-10-11",
                      "gametime_et": "13:00", "away": "T%d" % a, "home": "T%d" % h, "espn": "9%d" % a,
                      "away_qb_id": "q%d" % a, "away_qb_name": "QB %d" % a,
                      "home_qb_id": "q7x" if h == 7 else "q%d" % h, "home_qb_name": "QB %d" % h})
    return dtg, qb, sched


class TestShadowRows(unittest.TestCase):
    def setUp(self):
        dtg, qb, sched = _synthetic_week()
        self.rows = m.build_week(dtg, qb, sched, 2026, 6, "2026-10-11T12:00:00Z")
        self.by_team = {r["team"]: r for r in self.rows}
        self.inputs = (dtg, qb, sched)

    def test_shape_and_contract(self):
        self.assertEqual(len(self.rows), 8)
        for r in self.rows:
            self.assertEqual(m.validate_shadow_row(r), [])
            self.assertIs(r["promoted"], False)
            self.assertEqual(r["action"], "NONE")
            self.assertEqual(r["leg_adjust_pp"], 0.0)
            self.assertEqual(r["max_stake_change_usd"], 0.0)
            self.assertEqual(r["kickoff_utc"], "2026-10-11T17:00:00Z")
            self.assertTrue(r["pregame"])
            self.assertEqual(r["status"], "OK_TWIN")
            self.assertEqual(r["game_blitz_bucket"], "mid")     # every pair averages rank 0.5

    def test_buckets_follow_the_opponent(self):
        t0, t7 = self.by_team["T0"], self.by_team["T7"]
        self.assertEqual((t0["opponent"], t0["blitz_bucket"], t0["pressure_bucket"]), ("T7", "hi", "hi"))
        self.assertAlmostEqual(t0["features"]["def_blitz_rank"], 1.0, places=12)
        self.assertIn("HI_BLITZ", t0["flags"])
        self.assertEqual((t7["opponent"], t7["blitz_bucket"]), ("T0", "lo"))
        self.assertAlmostEqual(t7["features"]["def_blitz_rank"], 0.0, places=12)
        self.assertEqual(self.by_team["T2"]["blitz_bucket"], "hi")    # faces T5: rank 5/7
        self.assertEqual(self.by_team["T5"]["blitz_bucket"], "lo")    # faces T2: rank 2/7
        self.assertEqual(self.by_team["T3"]["blitz_bucket"], "mid")   # faces T4: rank 4/7
        # 5 games * i hits, 160 dropbacks, prior 0.01 with 150 pseudo-dropbacks
        self.assertAlmostEqual(t0["features"]["def_dbhit_rate_8"], (35 + 1.5) / 310.0, places=12)
        self.assertEqual(t0["kalshi_teams"], "T0T7")

    def test_qb_change_nulls_the_response(self):
        t7 = self.by_team["T7"]
        self.assertTrue(t7["qb_change"])
        self.assertIn("QB_CHANGE", t7["flags"])
        self.assertIsNone(t7["features"]["qb_resp_ypd"])
        self.assertFalse(self.by_team["T0"]["qb_change"])
        self.assertEqual(self.by_team["T0"]["expected_qb_id"], "q0")

    def test_pregame_is_false_after_kickoff(self):
        dtg, qb, sched = self.inputs
        late = m.build_week(dtg, qb, sched, 2026, 6, "2026-10-11T18:00:00Z")
        self.assertTrue(all(not r["pregame"] for r in late))

    def test_validator_rejects_any_action(self):
        base = self.by_team["T0"]
        for key, value, needle in (("promoted", True, "promoted"), ("action", "VETO", "action"),
                                   ("leg_adjust_pp", -1.0, "leg_adjust_pp"),
                                   ("max_stake_change_usd", 5.0, "max_stake_change_usd")):
            bad = dict(base)
            bad[key] = value
            self.assertTrue(any(needle in e for e in m.validate_shadow_row(bad)), key)
        short = dict(base)
        del short["flags"]
        self.assertEqual(m.validate_shadow_row(short), ["missing flags"])
        wrong = dict(base, flags=["LO_BLITZ"])
        self.assertTrue(m.validate_shadow_row(wrong))

    def test_consumer_lookup(self):
        row, game_rows = m.rows_for_leg(self.rows, "KXNFLRECYDSPROT-26OCT11T0T7-T0JDOE12-40")
        self.assertEqual(row["team"], "T0")
        self.assertEqual(len(game_rows), 2)
        none_row, game_rows = m.rows_for_leg(self.rows, "KXNFLTOTAL-26OCT11T0T7-45")
        self.assertIsNone(none_row)
        self.assertEqual(len(game_rows), 2)
        ctx = m.audit_context(self.rows, "KXNFLRECYDSPROT-26OCT11T0T7-T0JDOE12-40")
        self.assertEqual((ctx["status"], ctx["action"], ctx["leg_family"]), ("INFO", "NONE", "recv"))
        self.assertEqual(ctx["max_stake_change_usd"], 0.0)
        total = m.audit_context(self.rows, "KXNFLTOTAL-26OCT11T0T7-45")
        self.assertEqual((total["status"], total["leg_family"], total["team"]), ("INFO", "game", None))
        self.assertEqual(m.audit_context(self.rows, "KXNFLTOTAL-26OCT11AABB-45")["status"], "NO_ROW")

    def test_codes_and_families(self):
        self.assertEqual((m.kalshi_code("JAX"), m.kalshi_code("LA"), m.kalshi_code("KC")), ("JAC", "LAR", "KC"))
        self.assertEqual(m.leg_family("KXNFLPASSYDSPROT"), "qb")
        self.assertEqual(m.leg_family("KXNFLRECYDS"), "recv")
        self.assertEqual(m.leg_family("KXNFLRSHYDSPROT"), "rush")
        self.assertEqual(m.leg_family("KXNFLTD"), "td")
        self.assertEqual(m.leg_family("KXNFLTEAMTOTAL"), "game")
        self.assertEqual(m.leg_family("KXNFLSPREAD"), "game")
        self.assertEqual(m.parse_kalshi_leg("KXNFLSPREAD-26DEC06BUFNE-BUF10"), ("KXNFLSPREAD", "BUFNE", "BUF10"))


DTG = os.path.join(HERE, "..", "CLA-131_scripts", "dtg.jsonl")
QBF = os.path.join(HERE, "qb_pg.jsonl")
SCHED = os.path.join(HERE, "sched221.jsonl")
GOLD = os.path.join(HERE, "feat221_w16.jsonl")
SHADOW = os.path.join(HERE, "shadow_nfl05_2026w16.jsonl")
HAVE = all(os.path.exists(p) for p in (DTG, QBF, SCHED, GOLD, SHADOW))


@unittest.skipUnless(HAVE, "real extracts not present")
class TestParityWithJq(unittest.TestCase):
    """The Python port must reproduce the jq-built week-16 features for all 32 teams."""

    def test_week16(self):
        rows = m.build_week(m.read_jsonl(DTG), m.read_jsonl(QBF), m.read_jsonl(SCHED),
                            2026, 16, "2026-12-27T13:36:00Z")
        gold = {(r["g"], r["tm"]): r for r in m.read_jsonl(GOLD)}
        shadow = {(r["game_id"], r["team"]): r for r in m.read_jsonl(SHADOW)}
        self.assertEqual(len(rows), 32)
        for r in rows:
            key = (r["game_id"], r["team"])
            g, f = gold[key], r["features"]
            self.assertEqual(m.validate_shadow_row(r), [])
            self.assertAlmostEqual(f["def_dbhit_rate_8"], g["bz"], places=12)
            self.assertAlmostEqual(f["def_dbhit_rate_16"], g["bz16"], places=12)
            self.assertAlmostEqual(f["def_qbhit_rate_8"], g["pr"], places=12)
            self.assertAlmostEqual(f["def_blitz_rank"], g["bz16r"], places=12)
            self.assertAlmostEqual(f["def_blitz_rank_8"], g["bzr"], places=12)
            self.assertAlmostEqual(f["def_pressure_rank"], g["prr"], places=12)
            self.assertEqual(r["expected_qb_id"], g["eqb"])
            if not r["qb_change"] and g.get("r_ypd") is not None:
                self.assertAlmostEqual(f["qb_resp_ypd"], g["r_ypd"], places=9)
            s = shadow[key]
            for field in ("blitz_bucket", "pressure_bucket", "qb_resp_bucket", "game_blitz_bucket",
                          "game_pressure_bucket", "flags", "qb_change", "pregame", "kickoff_utc",
                          "kalshi_teams", "espn_event_id", "status"):
                self.assertEqual(r[field], s[field], (key, field))


if __name__ == "__main__":
    unittest.main()
