#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests for qb_offtarget_shadow.py (CLA-217).

Run from any directory:
    python3 -m unittest research/claude_architect/reports/CLA-217_scripts/test_qb_offtarget_shadow.py -v
or, from this folder:
    python3 -m unittest test_qb_offtarget_shadow -v

Golden values in tests/golden_team_state.jsonl and the Mahomes row below were
produced on 2026-12-27 by the jq reference programs (README.md, J1 and J2)
from the same source files, and J1 was re-run in a second session with an
identical result.  tests/fixture_qb_rows.jsonl is a 183-row subset of the real
quarterback game rows (2025-2026; KC, IND, ARI, BAL, SF and five named
quarterbacks).

These tests were written but NOT executed in the authoring runner, which
refuses Python (both sessions).  Every expected value was traced by hand or
taken from the jq output.  Treat a first failure as a possible typo in the
test or the module, not as a data change.
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import qb_offtarget_shadow as q  # noqa: E402

FIXTURE = os.path.join(HERE, "tests", "fixture_qb_rows.jsonl")
GOLDEN = os.path.join(HERE, "tests", "golden_team_state.jsonl")

WEEK16_GAMES = [
    {"g": "2026_16_CIN_IND", "s": 2026, "gt": "REG", "w": 16, "d": "2026-12-26",
     "kt": "16:30", "a": "CIN", "h": "IND", "as": None, "hs": None,
     "sp": -9.5, "tl": 53.5},
    {"g": "2026_16_CLE_BAL", "s": 2026, "gt": "REG", "w": 16, "d": "2026-12-27",
     "kt": "13:00", "a": "CLE", "h": "BAL", "as": None, "hs": None,
     "sp": 3.0, "tl": 41.5},
    {"g": "2026_16_ARI_NO", "s": 2026, "gt": "REG", "w": 16, "d": "2026-12-27",
     "kt": "13:00", "a": "ARI", "h": "NO", "as": None, "hs": None,
     "sp": 6.5, "tl": 45.5},
    {"g": "2026_16_SF_KC", "s": 2026, "gt": "REG", "w": 16, "d": "2026-12-27",
     "kt": "16:25", "a": "SF", "h": "KC", "as": None, "hs": None,
     "sp": -2.5, "tl": 46.5},
]
WEEK15_NE_KC = {"g": "2026_15_NE_KC", "s": 2026, "gt": "REG", "w": 15,
                "d": "2026-12-21", "kt": "20:15", "a": "NE", "h": "KC",
                "as": 13.0, "hs": 20.0, "sp": 10.5, "tl": 36.5}


def synth_rows():
    """One quarterback, three games: 100 attempts, 60 completions."""
    base = {"pid": "X1", "nm": "Test Passer", "tm": "AAA"}
    return [
        dict(base, s=2026, w=1, g="2026_01_AAA_BBB", cmp=20.0, att=30.0,
             cpoe=2.0, pay=240.0),
        dict(base, s=2026, w=2, g="2026_02_AAA_CCC", cmp=18.0, att=30.0,
             cpoe=-4.0, pay=210.0),
        dict(base, s=2026, w=3, g="2026_03_AAA_DDD", cmp=22.0, att=40.0,
             cpoe=-6.0, pay=350.0),
    ]


class WindowMath(unittest.TestCase):
    def test_hand_computed_window(self):
        idx = q.PasserIndex(synth_rows())
        f = q.asof_features(idx, "X1", 2026, 4)
        # -(2*30 - 4*30 - 6*40) / (100 + 150) = 300 / 250
        self.assertAlmostEqual(f["qb_inacc8"], 1.2, places=12)
        # (40 + 150 * 0.349967341606793) / 250
        self.assertAlmostEqual(f["qb_incomp8"], 0.3699804049640758, places=12)
        self.assertAlmostEqual(f["qb_rawinc8"], 0.4, places=12)
        self.assertAlmostEqual(f["qb_adot8"], 8.0, places=12)
        self.assertEqual(f["qb_win_att"], 100)
        self.assertEqual(f["qb_win_games"], 3)
        self.assertEqual(f["qb_acc_bucket"], "inaccurate")
        self.assertEqual(f["qb_worst10"], 0)
        self.assertEqual(f["qb_nohist"], 0)

    def test_point_in_time(self):
        """The game being predicted and later games never enter the window."""
        rows = synth_rows()
        before = q.asof_features(q.PasserIndex(rows), "X1", 2026, 4)
        rows.append(dict(rows[0], w=4, g="2026_04_AAA_EEE", att=50.0,
                         cmp=5.0, cpoe=-40.0))
        rows.append(dict(rows[0], w=5, g="2026_05_AAA_FFF", att=50.0,
                         cmp=5.0, cpoe=-40.0))
        after = q.asof_features(q.PasserIndex(rows), "X1", 2026, 4)
        self.assertEqual(before, after)

    def test_nohist_under_80_attempts(self):
        idx = q.PasserIndex(synth_rows())
        f = q.asof_features(idx, "X1", 2026, 3)       # weeks 1-2: 60 attempts
        self.assertEqual(f["qb_nohist"], 1)
        self.assertEqual(f["qb_acc_bucket"], "nohist")
        self.assertIsNone(f["qb_inacc8"])
        self.assertEqual(f["qb_win_att"], 60)
        self.assertEqual(f["qb_worst10"], 0)

    def test_small_games_and_old_seasons_excluded(self):
        rows = synth_rows()
        rows.append(dict(rows[0], w=0, s=2024, g="2024_18_AAA_ZZZ", att=45.0,
                         cmp=10.0, cpoe=-30.0))       # two seasons back
        rows.append(dict(rows[0], w=2, s=2025, g="2025_02_AAA_YYY", att=9.0,
                         cmp=0.0, cpoe=-60.0))        # under 10 attempts
        f = q.asof_features(q.PasserIndex(rows), "X1", 2026, 4)
        self.assertEqual(f["qb_win_att"], 100)
        self.assertAlmostEqual(f["qb_inacc8"], 1.2, places=12)

    def test_missing_cpoe_counts_as_zero(self):
        rows = synth_rows()
        rows[2]["cpoe"] = None
        f = q.asof_features(q.PasserIndex(rows), "X1", 2026, 4)
        self.assertAlmostEqual(f["qb_inacc8"], 60.0 / 250.0, places=12)

    def test_window_keeps_last_eight(self):
        rows = [dict(pid="X2", nm="Long Run", tm="AAA", s=2026, w=w,
                     g="2026_%02d_AAA_BBB" % w, cmp=10.0, att=20.0,
                     cpoe=(10.0 if w <= 2 else 0.0), pay=100.0)
                for w in range(1, 11)]
        f = q.asof_features(q.PasserIndex(rows), "X2", 2026, 11)
        self.assertEqual(f["qb_win_games"], 8)
        self.assertEqual(f["qb_win_att"], 160)
        self.assertAlmostEqual(f["qb_inacc8"], 0.0, places=12)  # weeks 3-10

    def test_bucket_boundaries_2026(self):
        c1, c2, c9 = q.CUTS_BY_SEASON[2026]
        self.assertEqual((c1, c2, c9), (-1.536, 0.321, 2.224))

        def bucket(inacc):
            # 100 attempts in one game; cpoe chosen so inacc8 == inacc
            rows = [dict(pid="B", nm="B B", tm="AAA", s=2026, w=1,
                         g="2026_01_AAA_BBB", cmp=60.0, att=100.0,
                         cpoe=-inacc * 2.5, pay=700.0)]
            f = q.asof_features(q.PasserIndex(rows), "B", 2026, 2)
            return f["qb_acc_bucket"], f["qb_worst10"]

        self.assertEqual(bucket(-2.0), ("accurate", 0))
        self.assertEqual(bucket(0.0), ("mid", 0))
        self.assertEqual(bucket(1.0), ("inaccurate", 0))
        self.assertEqual(bucket(3.0), ("inaccurate", 1))

    def test_cuts_for_and_fit_cuts(self):
        self.assertIsNone(q.cuts_for(2021))
        self.assertEqual(q.cuts_for(2027), q.CUTS_BY_SEASON[2026])
        self.assertEqual(q.fit_cuts(list(range(10))), (3, 6, 9))


class Timing(unittest.TestCase):
    def test_eastern_offset(self):
        self.assertEqual(q.et_utc_offset_hours("2026-12-21"), -5)
        self.assertEqual(q.et_utc_offset_hours("2026-10-04"), -4)
        self.assertEqual(q.et_utc_offset_hours("2026-10-31"), -4)
        self.assertEqual(q.et_utc_offset_hours("2026-11-01"), -5)  # 1st Sunday
        self.assertEqual(q.et_utc_offset_hours("2027-01-03"), -5)

    def test_placed_in_game(self):
        # 20:15 ET on 2026-12-21 is 17:15 PT (real Mahomes leg, placed 16:39)
        self.assertEqual(
            q.placed_in_game("2026-12-21T16:39:38-08:00", "2026-12-21", "20:15"),
            (False, "derived_from_kickoff"))
        # real SF at LAC legs: placed 17:29 PT, 14 minutes after kickoff
        self.assertEqual(
            q.placed_in_game("2026-12-17T17:29:25-08:00", "2026-12-17", "20:15"),
            (True, "derived_from_kickoff"))
        # 13:00 EDT is 10:00 PDT; the kickoff second counts as in game
        self.assertEqual(
            q.placed_in_game("2026-10-04T10:00:00-07:00", "2026-10-04", "13:00"),
            (True, "derived_from_kickoff"))
        self.assertEqual(
            q.placed_in_game("2026-10-04T09:59:59-07:00", "2026-10-04", "13:00"),
            (False, "derived_from_kickoff"))
        # a bare date decides only when it is not the game day
        self.assertEqual(q.placed_in_game("2026-12-20", "2026-12-21", "20:15"),
                         (False, "derived_from_date"))
        self.assertEqual(q.placed_in_game("2026-12-22", "2026-12-21", "20:15"),
                         (True, "derived_from_date"))
        self.assertEqual(q.placed_in_game("2026-12-21", "2026-12-21", "20:15"),
                         (None, "unknown"))
        self.assertEqual(q.placed_in_game(None, "2026-12-21", "20:15"),
                         (None, "unknown"))


class ExpectedStarter(unittest.TestCase):
    def test_previous_game_primary_passer(self):
        rows = synth_rows()
        rows.append(dict(pid="X9", nm="Relief Arm", tm="AAA", s=2026, w=3,
                         g="2026_03_AAA_DDD", cmp=3.0, att=5.0, cpoe=0.0,
                         pay=20.0))
        idx = q.PasserIndex(rows)
        self.assertEqual(idx.expected_starter("AAA", 202604)["qb"], "X1")
        self.assertEqual(idx.expected_starter("AAA", 202604)["t"], 202603)
        self.assertIsNone(idx.expected_starter("AAA", 202601))
        self.assertIsNone(idx.expected_starter("ZZZ", 202604))

    def test_override_marks_source(self):
        idx = q.PasserIndex(synth_rows())
        gm = {"g": "2026_04_AAA_EEE", "s": 2026, "gt": "REG", "w": 4,
              "d": "2026-10-01", "kt": "13:00", "a": "AAA", "h": "EEE",
              "as": None, "hs": None, "sp": 3.0, "tl": 44.0}
        rows = q.team_state_rows(
            idx, [gm], starters={("2026_04_AAA_EEE", "AAA"):
                                 {"pid": "NEW", "name": "New Guy",
                                  "source": "announced"}})
        aaa = [r for r in rows if r["team"] == "AAA"][0]
        self.assertEqual(aaa["starter_source"], "announced")
        self.assertEqual(aaa["qb_nohist"], 1)
        self.assertAlmostEqual(aaa["implied_team_total"], 20.5)
        eee = [r for r in rows if r["team"] == "EEE"][0]
        self.assertAlmostEqual(eee["implied_team_total"], 23.5)
        self.assertEqual(eee["starter_source"], "none")


class TickerParsing(unittest.TestCase):
    def test_real_tickers(self):
        p = q.parse_kalshi_nfl_ticker(
            "KXNFLPASSYDSPROT-26DEC21NEKC-KCPMAHOMES15-150")
        self.assertEqual(p["series"], "KXNFLPASSYDSPROT")
        self.assertEqual(p["stat"], "PASSYDS")
        self.assertTrue(p["is_prot"])
        self.assertEqual(p["date"], "2026-12-21")
        self.assertEqual(p["game_code"], "26DEC21NEKC")
        self.assertEqual(p["threshold"], 150)
        self.assertTrue(p["is_player_prop"])

        s = q.parse_kalshi_nfl_ticker("KXNFLSPREAD-26DEC06BUFNE-BUF10")
        self.assertEqual((s["stat"], s["threshold"], s["is_player_prop"]),
                         ("SPREAD", 10, False))
        g = q.parse_kalshi_nfl_ticker("KXNFLGAME-26DEC21NEKC-KC")
        self.assertIsNone(g["threshold"])
        self.assertIsNone(q.parse_kalshi_nfl_ticker("KXNBAPTS-26DEC25LALGSW-X"))
        self.assertIsNone(q.parse_kalshi_nfl_ticker(""))

    def test_team_codes(self):
        self.assertEqual(q.kalshi_game_code("2026-12-14", "PIT", "JAX"),
                         "26DEC14PITJAC")
        self.assertEqual(q.kalshi_game_code("2026-12-25", "LA", "SEA"),
                         "26DEC25LARSEA")
        self.assertEqual(q.resolve_leg_team("LARMSTAFFORD9", "LA", "SEA"), "LA")
        self.assertEqual(q.resolve_leg_team("KCPMAHOMES15", "NE", "KC"), "KC")
        self.assertIsNone(q.resolve_leg_team("45", "NE", "KC"))

    def test_name_key(self):
        self.assertEqual(q.name_key("Patrick Mahomes"), "PMAHOMES")
        self.assertEqual(q.name_key("J.J. McCarthy"), "JMCCARTHY")
        self.assertEqual(q.name_key("Michael Penix Jr."), "MPENIX")
        self.assertEqual(q.name_key(None), "")

    def test_leg_family(self):
        prot = q.parse_kalshi_nfl_ticker(
            "KXNFLRECYDSPROT-26DEC25LARSEA-LARPNACUA17-40")
        std = q.parse_kalshi_nfl_ticker(
            "KXNFLRECYDS-26DEC25LARSEA-LARPNACUA17-100")
        tot = q.parse_kalshi_nfl_ticker("KXNFLTOTAL-26DEC25LARSEA-60")
        self.assertEqual(q.leg_family(prot, "yes"), "prot_floor")
        self.assertEqual(q.leg_family(std, "yes"), "yes_unprotected")
        self.assertEqual(q.leg_family(std, "no"), "no_ceiling")
        self.assertEqual(q.leg_family(tot, "no"), "tail_total_spread")
        self.assertEqual(q.stat_group("PASSTDS"), "qb_passing")
        self.assertEqual(q.stat_group("REC"), "receiving")


@unittest.skipUnless(os.path.exists(FIXTURE) and os.path.exists(GOLDEN),
                     "fixture files not found")
class GoldenRealData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = q.PasserIndex(q.load_passer_jsonl(FIXTURE))
        cls.golden = q.load_jsonl(GOLDEN)

    def test_week16_state_matches_jq_reference(self):
        rows = q.team_state_rows(self.index, WEEK16_GAMES, built="2026-12-27")
        by = {(r["game_id"], r["team"]): r for r in rows}
        self.assertEqual(len(self.golden), 5)
        for g in self.golden:
            r = by[(g["g"], g["tm"])]
            self.assertEqual(r["starter_id"], g["eqb"], g["tm"])
            self.assertEqual(r["starter_name"], g["eqn"], g["tm"])
            self.assertEqual(r["state_asof_t"], g["pt"], g["tm"])
            self.assertEqual(r["qb_win_att"], g["ha"], g["tm"])
            self.assertEqual(r["qb_win_games"], g["ng"], g["tm"])
            self.assertEqual(r["qb_acc_bucket"], g["bk"], g["tm"])
            self.assertEqual(r["qb_worst10"], g["w10"], g["tm"])
            self.assertEqual(r["qb_nohist"], g["nh"], g["tm"])
            for mine, ref in (("qb_inacc8", "inacc"), ("qb_incomp8", "incomp"),
                              ("qb_rawinc8", "rawinc"), ("qb_adot8", "adot")):
                if g[ref] is None:
                    self.assertIsNone(r[mine], g["tm"])
                else:
                    self.assertAlmostEqual(r[mine], g[ref], places=9,
                                           msg=g["tm"])

    def test_spot_values(self):
        rows = q.team_state_rows(self.index, WEEK16_GAMES)
        by = {r["team"]: r for r in rows}
        self.assertAlmostEqual(by["IND"]["qb_inacc8"], 2.120384994257732,
                               places=9)                 # Richardson, 88 att
        self.assertEqual(by["BAL"]["qb_worst10"], 1)     # Brissett 2.312
        self.assertEqual(by["ARI"]["qb_acc_bucket"], "nohist")   # Beck, 40 att
        self.assertEqual(by["SF"]["qb_acc_bucket"], "accurate")  # Purdy -4.911
        self.assertAlmostEqual(by["KC"]["implied_team_total"], 22.0)
        self.assertAlmostEqual(by["SF"]["implied_team_total"], 24.5)

    def test_placed_mahomes_leg_row(self):
        table = q.StateTable(q.team_state_rows(self.index, [WEEK15_NE_KC]))
        leg = {"ticker": "KXNFLPASSYDSPROT-26DEC21NEKC-KCPMAHOMES15-150",
               "side": "yes", "ask": 0.92, "cal_p": 0.92,
               "placed": "2026-12-21T14:05:52-08:00", "result": "miss",
               "kalshi_value": "109", "placed_in_game": False}
        r = q.shadow_row_kalshi(leg, table, leg_index=0)
        self.assertEqual(r["game_id"], "2026_15_NE_KC")
        self.assertEqual(r["team"], "KC")
        self.assertEqual(r["leg_family"], "prot_floor")
        self.assertTrue(r["prot_rule_ok"])
        self.assertEqual(r["qb_scope"], "self")
        self.assertTrue(r["starter_is_leg_player"])
        self.assertEqual(r["starter_name"], "Patrick Mahomes")
        self.assertEqual(r["state_asof_t"], 202614)
        self.assertEqual(r["qb_win_att"], 285)
        self.assertAlmostEqual(r["qb_inacc8"], -0.3666611504302368, places=9)
        self.assertAlmostEqual(r["qb_incomp8"], 0.3528623017034918, places=9)
        self.assertEqual(r["qb_acc_bucket"], "mid")
        self.assertEqual(r["result"], "miss")
        self.assertEqual(r["actual"], "109")
        self.assertEqual(r["placed_in_game_source"], "input")

    def test_in_game_flag_is_derived_from_kickoff(self):
        table = q.StateTable(q.team_state_rows(self.index, [WEEK15_NE_KC]))
        leg = {"ticker": "KXNFLPASSYDSPROT-26DEC21NEKC-KCPMAHOMES15-150",
               "side": "yes", "ask": 0.92, "result": "miss",
               "placed": "2026-12-21T16:39:38-08:00"}
        r = q.shadow_row_kalshi(leg, table)
        self.assertFalse(r["placed_in_game"])
        self.assertEqual(r["placed_in_game_source"], "derived_from_kickoff")
        self.assertEqual(q.score_rows([r])["mid"]["n"], 1)
        late = q.shadow_row_kalshi(
            dict(leg, placed="2026-12-21T17:30:00-08:00"), table)
        self.assertTrue(late["placed_in_game"])
        self.assertEqual(q.score_rows([late]), {})        # in game: not scored
        undated = q.shadow_row_kalshi(dict(leg, placed="2026-12-21"), table)
        self.assertFalse(undated["placed_in_game"])
        self.assertEqual(undated["placed_in_game_source"], "unknown")
        self.assertEqual(q.score_rows([undated]), {})     # timing unverified


class NeverActs(unittest.TestCase):
    def setUp(self):
        idx = q.PasserIndex(synth_rows())
        gm = {"g": "2026_04_AAA_EEE", "s": 2026, "gt": "REG", "w": 4,
              "d": "2026-12-27", "kt": "13:00", "a": "AAA", "h": "EEE",
              "as": None, "hs": None, "sp": 3.0, "tl": 44.0}
        self.table = q.StateTable(q.team_state_rows(idx, [gm]))

    def test_rows_carry_no_action(self):
        legs = [{"ticker": "KXNFLRECYDSPROT-26DEC27AAAEEE-AAAJDOE1-15",
                 "side": "yes", "ask": 0.93, "bid": 0.90},
                {"ticker": "KXNFLRECYDS-26DEC27AAAEEE-AAAJDOE1-15",
                 "side": "yes"},
                {"ticker": "KXNFLTOTAL-26DEC27AAAEEE-60", "side": "no"},
                {"ticker": "KXNBAPTS-26DEC27LALGSW-LALXX1-20", "side": "yes"},
                {"ticker": "KXNFLTOTAL-26DEC28QQQRRR-60", "side": "no"}]
        rows = q.annotate_legs(legs, self.table, "kalshi")
        self.assertEqual(len(rows), len(legs))
        for r in rows:
            self.assertEqual(r["p_shift"], 0.0)
            self.assertEqual(r["action"], "none")
            self.assertEqual(r["audit_status"], "PASS")
            self.assertEqual(q.audit_check(r)["status"], "PASS")
        self.assertEqual(rows[0]["qb_acc_bucket"], "inaccurate")
        self.assertAlmostEqual(rows[0]["quote_width"], 0.03)
        self.assertTrue(rows[0]["prot_rule_ok"])
        self.assertFalse(rows[1]["prot_rule_ok"])        # YES prop, no *PROT
        self.assertEqual(rows[2]["qb_scope"], "game_both")
        self.assertEqual(rows[2]["g_nohist"], 1)         # EEE has no passer rows
        self.assertFalse(rows[3]["in_scope"])            # NBA: no QB feature
        self.assertIn("game_not_in_state", rows[4]["shadow_reasons"])
        # the audit pillar name is one prebet_audit.py already rolls up
        self.assertEqual(q.audit_check(rows[0])["pillar"],
                         "availability_context")

    def test_dabble_event_join_and_defense_scope(self):
        idx = q.PasserIndex(synth_rows())
        games = [
            {"g": "2026_04_AAA_EEE", "s": 2026, "gt": "REG", "w": 4,
             "d": "2026-12-27", "kt": "13:00", "a": "AAA", "h": "EEE",
             "as": None, "hs": None, "sp": 3.0, "tl": 44.0,
             "espn": "401000001"},
            {"g": "2026_05_FFF_AAA", "s": 2026, "gt": "REG", "w": 5,
             "d": "2027-01-03", "kt": "13:00", "a": "FFF", "h": "AAA",
             "as": None, "hs": None, "sp": 1.0, "tl": 40.0,
             "espn": "401000002"},
        ]
        table = q.StateTable(q.team_state_rows(idx, games))
        leg = {"player": "D End", "team": "EEE", "league": "nfl",
               "stat": "sacks", "line": 0.5, "side": "less",
               "event_id": "401000001",
               "ts_quote": "2026-12-26T09:00:00-08:00"}
        r = q.shadow_row_dabble(leg, table, 0)
        self.assertEqual(r["join_method"], "event_id")
        self.assertTrue(r["join_date_rule_agrees"])
        self.assertEqual(r["stat_group"], "defense")
        self.assertEqual(r["qb_scope"], "opp_expected_starter")
        self.assertEqual(r["opp_qb_acc_bucket"], "inaccurate")  # AAA passer
        self.assertEqual(r["qb_acc_bucket"], "nohist")          # EEE: no rows
        self.assertEqual(r["slip_action"], "keep")
        # the event id wins over the date rule (a week-5 leg quoted early)
        r2 = q.shadow_row_dabble(
            dict(leg, team="AAA", stat="receptions", event_id="401000002"),
            table, 1)
        self.assertEqual(r2["game_id"], "2026_05_FFF_AAA")
        self.assertFalse(r2["join_date_rule_agrees"])
        self.assertEqual(r2["qb_scope"], "team_expected_starter")
        # no event id: first game on or after the quote date
        r3 = q.shadow_row_dabble(
            dict(leg, team="AAA", stat="receptions", event_id=None), table, 2)
        self.assertEqual(r3["game_id"], "2026_04_AAA_EEE")
        self.assertEqual(r3["join_method"], "first_game_on_or_after_date")
        self.assertEqual(q.dabble_stat_group("rush_rec_yds"),
                         "rushing_receiving")
        self.assertEqual(q.dabble_stat_group("rushing-touchdowns"), "rushing")
        self.assertEqual(q.dabble_stat_group("anytime_td"), "anytime_td")
        self.assertEqual(q.dabble_stat_group("pass_yds"), "qb_passing")
        self.assertEqual(q.dabble_stat_group("reception_yds"), "receiving")

    def test_dabble_slip_stays_16_in_order(self):
        legs = []
        for i in range(16):
            legs.append({"player": "P%d" % i, "team": "AAA" if i < 3 else "LAL",
                         "league": "nfl" if i < 3 else "nba",
                         "stat": "rec_yds", "line": 20.5 + i, "side": "more",
                         "ts_quote": "2026-12-27T09:00:00-08:00"})
        rows = q.annotate_legs(legs, self.table, "dabble")
        self.assertEqual(len(rows), 16)
        self.assertEqual([r["player"] for r in rows],
                         [l["player"] for l in legs])
        self.assertTrue(all(r["slip_action"] == "keep" for r in rows))
        self.assertEqual(sum(1 for r in rows if r["in_scope"]), 3)
        self.assertEqual(rows[0]["qb_acc_bucket"], "inaccurate")
        env = q.envelope(rows, "2026-12-27T09:00:00-08:00", venue="dabble")
        self.assertTrue(env["slip_len_ok"])
        self.assertFalse(env["order_ready"])
        self.assertEqual(env["mode"], "shadow")

    def test_pff_same_day_capture_is_refused(self):
        pff = {"capture_date": "2026-12-26", "league": 25.5,
               "players": {"Test Passer": {"adj_incomp": 30.0, "aimed": 50.0}}}
        self.assertIsNone(
            q.pff_fields(pff, "Test Passer", "2026-12-26")["pff_adj_incompletion"])
        f = q.pff_fields(pff, "Test Passer", "2026-12-27")
        self.assertEqual(f["pff_adj_incompletion"], 30.0)
        # (50*30 + 150*25.5) / 200
        self.assertAlmostEqual(f["pff_adj_incompletion_shrunk"], 26.62)
        self.assertEqual(f["provider_capture_ts"], "2026-12-26")
        self.assertIsNone(
            q.pff_fields(pff, "Nobody", "2026-12-27")["pff_adj_incompletion"])


class Scoring(unittest.TestCase):
    @staticmethod
    def _rows(flag_hits_by_day, rest_hits=18, n_flag=10, n_rest=20):
        rows = []
        for d, fh in enumerate(flag_hits_by_day):
            day = "2026-12-%02dT10:00:00-08:00" % (d + 1)
            for i in range(n_flag):
                rows.append({"decision_ts": day, "ask": 0.9, "qb_worst10": 1,
                             "qb_nohist": 0, "qb_acc_bucket": "inaccurate",
                             "result": "hit" if i < fh else "miss"})
            for i in range(n_rest):
                rows.append({"decision_ts": day, "ask": 0.9, "qb_worst10": 0,
                             "qb_nohist": 0, "qb_acc_bucket": "mid",
                             "result": "hit" if i < rest_hits else "miss"})
        return rows

    def test_score_rows(self):
        s = q.score_rows(self._rows([7, 9] * 5))
        self.assertEqual(s["inaccurate"]["n"], 100)
        self.assertAlmostEqual(s["inaccurate"]["hit_rate"], 0.8)
        self.assertAlmostEqual(s["inaccurate"]["gap"], -0.1)
        self.assertAlmostEqual(s["inaccurate"]["brier"], 0.8 * 0.01 + 0.2 * 0.81)
        self.assertAlmostEqual(s["mid"]["hit_rate"], 0.9)

    def test_filters(self):
        rows = [{"ask": 0.9, "result": "hit", "qb_acc_bucket": "mid",
                 "placed_in_game": True},
                {"ask": 0.9, "result": "hit", "qb_acc_bucket": "mid",
                 "quote_width": 0.08},
                {"ask": None, "result": "hit", "qb_acc_bucket": "mid"},
                {"ask": 0.9, "result": None, "qb_acc_bucket": "mid"},
                {"ask": 0.9, "result": "miss", "qb_acc_bucket": "mid",
                 "quote_width": 0.02}]
        s = q.score_rows(rows)
        self.assertEqual(s["mid"]["n"], 1)
        self.assertEqual(s["mid"]["hits"], 0)

    def test_gate_pass_with_clustered_error(self):
        g = q.promotion_gate(self._rows([7, 9] * 5))
        c = g["contrast"]
        self.assertEqual((c["n_flag"], c["n_rest"], c["clusters"]),
                         (100, 200, 10))
        self.assertAlmostEqual(c["diff"], -0.10, places=9)
        self.assertAlmostEqual(c["se"], 0.0333333333, places=6)
        self.assertAlmostEqual(c["z"], -3.0, places=5)
        self.assertEqual(g["status"], "pass_real_price_criterion")

    def test_gate_insufficient_and_fail(self):
        self.assertEqual(q.promotion_gate(self._rows([8]))["status"],
                         "insufficient_sample")
        # flagged legs hit 90 of 100 at ask 0.90, the same as the rest:
        # enough legs, a defined z, but no difference -> "fail"
        g = q.promotion_gate(self._rows([9, 9, 9, 9, 9, 9, 9, 9, 8, 10]))
        self.assertAlmostEqual(g["contrast"]["diff"], 0.0, places=9)
        self.assertEqual(g["status"], "fail")

    def test_game_clustering_option(self):
        rows = self._rows([7, 9] * 5)
        for i, r in enumerate(rows):
            r["game_id"] = "G%d" % (i % 2)
        c = q.flag_contrast(rows, q.default_flag, cluster_key="game_id")
        self.assertEqual(c["clusters"], 2)
        self.assertAlmostEqual(c["diff"], -0.10, places=9)
        g = q.promotion_gate(rows, cluster_key="game_id")
        self.assertEqual(g["contrast"]["clusters"], 2)

    def test_stop_rule(self):
        g = q.promotion_gate(self._rows([9, 9, 9, 9, 9, 9, 9, 9, 8, 10] * 3),
                             weeks_logged=8)
        self.assertEqual(g["contrast"]["n_flag"], 300)
        self.assertEqual(g["status"], "stop_logging")


if __name__ == "__main__":
    unittest.main(verbosity=2)
