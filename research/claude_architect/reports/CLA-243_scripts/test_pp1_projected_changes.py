#!/usr/bin/env python3
"""Unit tests for pp1_projected_changes.py (CLA-243).

NOT EXECUTED in the session that wrote it (python3 was refused by the runner).
The same cases were run through the jq stage programs; their outputs are saved in
tests/out_*.jsonl and the parity tests below compare the Python port with them.

Run:  python3 -m unittest test_pp1_projected_changes -v   (from this folder)
"""
import json
import os
import unittest

import pp1_projected_changes as m

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "tests")


def rows(path):
    with open(path, "r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def strip_clock(r):
    r = dict(r)
    r.pop("generated_at_utc", None)
    return r


class Fixtures(unittest.TestCase):
    """Two synthetic teams over six games; see the report, section 6.4."""

    @classmethod
    def setUpClass(cls):
        mixed = rows(os.path.join(T, "fx_inputs_nodfo.jsonl"))
        cls.sched = [v for v in mixed if "id" in v and "h" in v]
        cls.forecast = [v for v in mixed if "model_version" in v][0]
        cls.runs = [v for v in mixed if "started_at" in v]
        cls.games = rows(os.path.join(T, "fx_stage_a_games.jsonl"))
        cls.dfo = rows(os.path.join(T, "fx_dfo.jsonl"))
        cls.states = m.build_asof(cls.games, cls.sched, "2026-12-27")
        cls.feed_dfo = m.shadow_rows(cls.sched, cls.states, cls.forecast, cls.runs, cls.dfo, "x")
        cls.feed_cf = m.shadow_rows(cls.sched, cls.states, cls.forecast, cls.runs, [], "x")
        cls.P = {r["player_key"]: r for r in cls.feed_dfo}
        cls.C = {r["player_key"]: r for r in cls.feed_cf}
        cls.legs = m.annotate_legs(cls.feed_dfo, rows(os.path.join(T, "fx_legs.jsonl")))
        cls.L = {r["player"]: r for r in cls.legs}

    # ---- stage B
    def test_state_units(self):
        cur = {r["t"]: r for r in self.states if r["cur"]}
        self.assertEqual(cur["AAA"]["lu"], ["alaaa", "albbb", "alccc", "alddd", "alfff"])
        self.assertEqual(cur["AAA"]["bu"], ["alaaa", "albbb", "alccc", "alddd", "aleee"])
        self.assertEqual((cur["AAA"]["gap"], cur["AAA"]["lua"]), (0, 1))
        self.assertEqual(cur["CCC"]["gap"], 2)          # two scheduled games with no summary

    def test_stage_b_parity_with_jq(self):
        want = rows(os.path.join(T, "out_stage_b.jsonl"))
        self.assertEqual(len(self.states), len(want))
        for got, exp in zip(self.states, want):
            self.assertEqual(got, exp)

    # ---- stage C with a projection page
    def test_promoted_by_projection(self):
        g = self.P["alggg"]
        self.assertEqual((g["status"], g["proj_pp1"], g["proj_change"]), ("OK_PROJECTED", True, "PROMOTED"))
        self.assertIn("PP1_PROJ_PROMOTED", g["flags"])

    def test_projection_overrides_vacancy_guess(self):
        self.assertEqual(self.P["aleee"]["proj_change"], "OFF")
        self.assertNotIn("PP1_VACANCY_FILL", self.P["aleee"]["flags"])
        self.assertEqual(self.P["albbb"]["team_vacancies"], ["alaaa"])

    def test_promoted_last_game_still_on_unit(self):
        self.assertEqual(self.P["alfff"]["proj_change"], "STAY")
        self.assertIn("PP1_PROMOTED_LAST_GAME", self.P["alfff"]["flags"])

    def test_late_capture_is_ignored(self):
        a = self.P["cyaaa"]
        self.assertEqual((a["unit_source"], a["status"]), ("carry_forward", "STALE_UNIT"))
        self.assertIn("PP1_PROJECTION_NOT_PREGAME", a["flags"])
        self.assertIn("PP1_STALE_REALIZED_UNIT", a["flags"])
        self.assertEqual(a["realized"]["games_since_unit"], 2)
        self.assertIsNone(a["projection"])

    def test_history_labels(self):
        self.assertEqual([self.P[k]["pp1_class"] for k in ("cyeee", "cyfff", "cyaaa")], ["DNL", "UPL", "STAY"])

    def test_nothing_applied_and_no_outcome_fields(self):
        self.assertEqual(len(self.feed_dfo), 19)
        for r in self.feed_dfo:
            self.assertFalse(r["applied"])
            self.assertEqual((r["stake_usd_change"], r["p_adjustment"]), (0, 0))
            self.assertTrue(r["prot_required_on_yes"])
            self.assertNotIn("tonight", json.dumps(r))

    def test_rung_bands(self):
        pts = [x for x in self.P["albbb"]["rungs"] if x["market"] == "points"]
        self.assertEqual([x["band"] for x in pts], [None, "90-95", "98+"])
        self.assertEqual([x["dabble_line"] for x in pts], [0.5, 1.5, 2.5])

    # ---- stage C without a page
    def test_vacancy_fill_guess_without_page(self):
        e = self.C["aleee"]
        self.assertEqual((e["pp1_class"], e["status"]), ("UPV", "OK_CARRY_FORWARD"))
        self.assertIn("PP1_VACANCY_FILL", e["flags"])
        self.assertEqual(self.C["albbb"]["pp1_class"], "INCV")
        self.assertEqual((self.C["alggg"]["proj_change"], self.C["alggg"]["pp1_class"]), ("OFF", "NONE"))
        for r in self.feed_cf:
            self.assertIn("PP1_NO_PREGAME_PROJECTION", r["flags"])

    def test_stage_c_parity_with_jq(self):
        for got, name in ((self.feed_dfo, "out_stage_c_dfo.jsonl"), (self.feed_cf, "out_stage_c_nodfo.jsonl")):
            want = rows(os.path.join(T, name))
            self.assertEqual([strip_clock(r) for r in got], [strip_clock(r) for r in want])

    # ---- stage D
    def test_leg_tags(self):
        self.assertEqual(self.L["Al Ggg"]["shadow_tag"], "NO_CEILING_ROLE_RISING_CAUTION")
        self.assertEqual(self.L["Al Bbb"]["shadow_tag"], "NO_CEILING_PP1_MEMBER_WATCH")
        self.assertIsNone(self.L["Al Eee"]["shadow_tag"])

    def test_yes_leg_needs_prot(self):
        a = self.L["Cy Fff"]["audit"]
        self.assertTrue(a["prot_required"] and a["yes_without_prot"])
        self.assertFalse(a["unit_source_fresh"])
        self.assertTrue(self.L["Al Ggg"]["audit"]["unit_source_fresh"])

    def test_name_guards(self):
        self.assertEqual(self.L["Cy Aaa (25)"]["join"], "AMBIGUOUS_NAME")
        self.assertEqual(self.L["Cy Aaa (25)"]["flags"], [])
        self.assertEqual(self.L["Zed Zzz"]["join"], "NO_SHADOW_ROW")
        for r in self.legs:
            self.assertEqual((r["action"], r["applied"], r["stake_usd_change"]), ("LOG_ONLY", False, 0))

    def test_stage_d_parity_with_jq(self):
        self.assertEqual(self.legs, rows(os.path.join(T, "out_stage_d.jsonl")))


class Helpers(unittest.TestCase):
    def test_name_key(self):
        self.assertEqual(m.name_key("Juraj Slafkovský"), "jurajslafkovsky")
        self.assertEqual(m.name_key("Tim Stützle"), "timstutzle")
        self.assertEqual(m.name_key("Michael Brandsegg-Nygård"), "michaelbrandseggnygard")
        self.assertEqual(m.name_key("J.T. Miller"), "jtmiller")

    def test_slate_date(self):
        self.assertEqual(m.slate_date("2026-12-28T00:00Z"), "2026-12-27")   # 4 PM PT start
        self.assertEqual(m.slate_date("2026-12-27T20:00Z"), "2026-12-27")   # noon PT start

    def test_unit_needs_two_minutes(self):
        sk = [{"k": c, "pp": 100, "toi": 900} for c in "abcde"]
        self.assertIsNone(m.unit(sk))                                     # 100 s of team power play
        sk = [{"k": c, "pp": 120, "toi": 900} for c in "abcdef"]
        self.assertEqual(m.unit(sk), ["a", "b", "c", "d", "e"])           # ties fall to the key

    def test_selftest(self):
        m._selftest()


class RealData(unittest.TestCase):
    """Parity with the full jq outputs, when they are present beside this file."""

    def _need(self, *names):
        paths = [os.path.join(HERE, n) for n in names]
        if not all(os.path.exists(p) for p in paths):
            self.skipTest("real-data extracts not present")
        return paths

    def test_stage_b_full(self):
        sched, games, want = self._need("sched243.jsonl", "stage_a_games.jsonl", "stage_b_asof.jsonl")
        got = m.build_asof(rows(games), rows(sched), "2026-12-27")
        exp = rows(want)
        self.assertEqual(len(got), len(exp))                              # 666 rows
        key = lambda r: (r["t"], r["i"])
        for a, b in zip(sorted(got, key=key), sorted(exp, key=key)):
            self.assertEqual(a, b)

    def test_panel_full(self):
        states, want = self._need("stage_b_asof.jsonl", "panel243.jsonl")
        got = m.panel_rows(rows(states))
        exp = rows(want)
        self.assertEqual(len(got), 11412)
        k = lambda r: (r["eid"], r["t"], r["k"])
        self.assertEqual(sorted(got, key=k), sorted(exp, key=k))


if __name__ == "__main__":
    unittest.main()
