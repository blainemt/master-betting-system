"""Tests for cla887_live_sharp_inplay.py.

*** NOT EXECUTED. ***  python3 was refused in the runner that wrote CLA-887.
The fixtures in ``fixtures.jsonl`` are 15 real rows (one per action x steam
bucket x market that occurs in Dec 11-26): ``q`` is the f887 quote row, ``g``
the g887 game fields, ``exp`` the row the executed jq stage produced.

Run from the repo root once Python is available:
  PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover \
      -s research/claude_architect/reports/CLA-887_scripts -p "test_cla887.py"
"""
import json
import os
import unittest

import cla887_live_sharp_inplay as L

HERE = os.path.dirname(os.path.abspath(__file__))


def load_fixtures():
    with open(os.path.join(HERE, "fixtures.jsonl")) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def find(fx, action, align, mkt):
    for row in fx:
        if (row["exp"]["action"], row["exp"]["steam_align"], row["q"]["mkt"]) == (action, align, mkt):
            return row
    raise AssertionError("fixture not found: %s %s %s" % (action, align, mkt))


class ReplayParity(unittest.TestCase):
    def setUp(self):
        self.fx = load_fixtures()

    def test_fixture_count(self):
        self.assertEqual(len(self.fx), 15)

    def test_replay_matches_jq_stage(self):
        for row in self.fx:
            with self.subTest(ticker=row["q"]["tk"], side=row["q"]["side"], m=row["q"]["m"]):
                self.assertEqual(L.gate_row(row["q"], row["g"]), row["exp"])

    def test_stale_score_fixture(self):
        row = find(self.fx, "REQUOTE_STALE_SCORE", "AG", "SPREAD")
        out = L.gate_row(row["q"], row["g"])
        self.assertTrue(out["stale_vs_score"])
        self.assertEqual(out["steam_pts"], -2)
        self.assertEqual(out["shadow_flags"], ["STEAM_AGAINST"])


class SteamAlign(unittest.TestCase):
    def test_spread_home_yes_with(self):
        # home spread -3.5 -> -5.5: dsp = -2, line moved toward the home team
        self.assertEqual(L.steam_align("SPREAD", "YES", True, -2, 0), "WI")
        self.assertEqual(L.steam_align("SPREAD", "NO", True, -2, 0), "AG")
        self.assertEqual(L.steam_align("SPREAD", "YES", False, -2, 0), "AG")

    def test_total_thresholds(self):
        self.assertEqual(L.steam_align("TOTAL", "YES", False, 0, 1.5), "FL")
        self.assertEqual(L.steam_align("TOTAL", "YES", False, 0, 2), "WI")
        self.assertEqual(L.steam_align("TOTAL", "NO", False, 0, 2), "AG")

    def test_unmoved_line_is_flat_including_negative_zero(self):
        self.assertEqual(L.steam_pts("SPREAD", "NO", True, 0, 0), 0)
        self.assertEqual(L.steam_align("SPREAD", "NO", True, 0, 0), "FL")

    def test_missing_line_is_na(self):
        self.assertEqual(L.steam_align("SPREAD", "YES", True, None, None), "NA")


class LiveFreshness(unittest.TestCase):
    def setUp(self):
        self.row = find(load_fixtures(), "PASS", "AG", "SPREAD")

    def _live(self, q_extra=None, g_extra=None):
        q = dict(self.row["q"], quote_age_s=10, phase="in_play")
        g = dict(self.row["g"], sharp_age_s=120, inj_age_s=300)
        q.update(q_extra or {})
        g.update(g_extra or {})
        return L.gate_row(q, g, live=True)

    def test_fresh_inputs_pass(self):
        out = self._live()
        self.assertEqual(out["action"], "PASS")
        self.assertEqual(out["steam_align"], "AG")

    def test_sharp_stale_is_not_evaluated(self):
        out = self._live(g_extra={"sharp_age_s": 601})
        self.assertEqual(out["steam_align"], "NOT_EVALUATED")
        self.assertIsNone(out["steam_pts"])
        self.assertNotIn("STEAM_AGAINST", out["shadow_flags"])

    def test_sharp_age_missing_fails_closed(self):
        out = self._live(g_extra={"sharp_age_s": None})
        self.assertEqual(out["steam_align"], "NOT_EVALUATED")

    def test_injury_stale_pregame_holds(self):
        out = self._live(q_extra={"phase": "pregame"}, g_extra={"inj_age_s": 1801})
        self.assertEqual(out["action"], "HOLD_NEWS_STALE")
        self.assertIsNone(out["news_flag"])

    def test_quote_stale_in_play_requotes(self):
        out = self._live(q_extra={"quote_age_s": 91})
        self.assertEqual(out["action"], "REQUOTE_STALE_QUOTE")

    def test_width_block_comes_first_and_5c_is_allowed(self):
        self.assertEqual(self._live(q_extra={"wq": 0.06, "quote_age_s": 500})["action"], "BLOCK_WIDTH")
        self.assertEqual(self._live(q_extra={"wq": 0.05})["action"], "PASS")


class Helpers(unittest.TestCase):
    def test_stale_vs_score_needs_previous_point(self):
        self.assertFalse(L.stale_vs_score("SPREAD", False, 10, 20, 0.95, 0.95))
        self.assertTrue(L.stale_vs_score("SPREAD", True, 10, 20, 0.95, 0.95))
        self.assertFalse(L.stale_vs_score("TOTAL", True, 10, 20, 0.95, 0.95))
        self.assertFalse(L.stale_vs_score("SPREAD", True, 10, 20, 0.93, 0.95))

    def test_jq_round_is_half_away_from_zero(self):
        self.assertEqual(L.jq_round(2.5), 3)
        self.assertEqual(L.jq_round(-2.5), -3)
        self.assertEqual(L.r3(0.965 - 0.895), 0.07)

    def test_team_map(self):
        self.assertTrue(L.team_is_home("KXNBASPREAD-26DEC13LACSAS-SAS20", "SA"))
        self.assertFalse(L.team_is_home("KXNBASPREAD-26DEC13LACSAS-LAC5", "SA"))


if __name__ == "__main__":
    unittest.main()
