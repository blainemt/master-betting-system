#!/usr/bin/env python3
"""Tests for first_read_pair_flags.py (CLA-899).

STATUS: UNEXECUTED. Written in a runner that refuses Python. Run from this
folder with:

    python3 -m unittest test_first_read_pair_flags.py

The fixture tests/fixture_pair_rows.jsonl was built with inline jq from
a1_pair.jsonl (two rows per grp x g5 combination, plus the five rows whose
tilt is within 0.0001 of the 0.03 threshold). Its `grp` and `g5` fields are
the labels the jq definitions gave, so these tests check Python-to-jq parity.
"""

import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import first_read_pair_flags as m  # noqa: E402

FIXTURE = os.path.join(HERE, "tests", "fixture_pair_rows.jsonl")


def load_fixture():
    rows = []
    with open(FIXTURE, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


class TestLabelsAgainstJq(unittest.TestCase):
    def setUp(self):
        self.rows = load_fixture()

    def test_fixture_size_and_coverage(self):
        self.assertEqual(len(self.rows), 19)
        combos = {(r["grp"], r["g5"]) for r in self.rows}
        self.assertEqual(combos, {
            ("FAV", "KNOWN"), ("NEU", "KNOWN"), ("UNF", "KNOWN"),
            ("SAME", "KNOWN"), ("THIN", "KNOWN"),
            ("NEWQB", "NEWPAIR"), ("NEWQB", "NEWTEAM"),
        })

    def test_pair_group_matches_jq(self):
        for r in self.rows:
            self.assertEqual(m.pair_group(r), r["grp"],
                             msg="%s %s" % (r["pid"], r["g"]))

    def test_g5_matches_jq(self):
        for r in self.rows:
            self.assertEqual(m.g5(r), r["g5"],
                             msg="%s %s" % (r["pid"], r["g"]))

    def test_newteam_rows_have_no_pair_fields(self):
        for r in self.rows:
            if r["g5"] == "NEWTEAM":
                self.assertIsNone(r["t16"])
                self.assertEqual(r["nq"], 0)
                self.assertEqual(r["no"], 0)


class TestThresholdEdges(unittest.TestCase):
    def test_exact_threshold_is_neutral(self):
        # Strict inequality: a tilt of exactly thr is NEU. Use a threshold
        # that is exact in binary so the comparison is not a rounding test.
        base = {"nq": 2, "no": 2, "t16": 0.2}
        self.assertEqual(
            m.pair_group(dict(base, ps=0.5, po=0.25), thr=0.25), "NEU")
        self.assertEqual(
            m.pair_group(dict(base, ps=0.25, po=0.5), thr=0.25), "NEU")
        self.assertEqual(
            m.pair_group(dict(base, ps=0.5, po=0.125), thr=0.25), "FAV")
        self.assertEqual(
            m.pair_group(dict(base, ps=0.125, po=0.5), thr=0.25), "UNF")

    def test_count_thresholds(self):
        # nq == 1 is THIN whatever no is.
        self.assertEqual(
            m.pair_group({"nq": 1, "no": 15, "ps": 0.3, "po": 0.1}), "THIN")
        # nq 2-3 with no < 2 is THIN; nq >= 4 with no < 2 is SAME.
        self.assertEqual(
            m.pair_group({"nq": 3, "no": 1, "ps": 0.3, "po": 0.1}), "THIN")
        self.assertEqual(
            m.pair_group({"nq": 4, "no": 1, "ps": 0.3, "po": 0.1}), "SAME")
        self.assertEqual(
            m.pair_group({"nq": 4, "no": 0, "ps": 0.3, "po": None}), "SAME")
        # nq == 0 is NEWQB, with or without history.
        self.assertEqual(
            m.pair_group({"nq": 0, "no": 9, "ps": None, "po": 0.2}), "NEWQB")
        self.assertEqual(
            m.pair_group({"nq": 0, "no": 0, "ps": None, "po": None}), "NEWQB")

    def test_g5_edges(self):
        self.assertEqual(m.g5({"nq": 0, "no": 0, "t16": None}), "NEWTEAM")
        self.assertEqual(m.g5({"nq": 0, "no": 5, "t16": 0.2}), "NEWPAIR")
        self.assertEqual(m.g5({"nq": 1, "no": 5, "t16": 0.2}), "KNOWN")
        # A real zero share is not "null".
        self.assertEqual(m.g5({"nq": 0, "no": 3, "t16": 0.0}), "NEWPAIR")


class TestPairFields(unittest.TestCase):
    """Hand-built schedule: 4 prior team-games, then the game scored."""

    def setUp(self):
        # Deliberately out of date order to exercise the sort.
        self.sched = [
            {"g": "G5", "d": "2026-10-05", "qb": "QB_B"},
            {"g": "G1", "d": "2026-09-07", "qb": "QB_A"},
            {"g": "G3", "d": "2026-09-21", "qb": "QB_B"},
            {"g": "G2", "d": "2026-09-14", "qb": "QB_A"},
            {"g": "G4", "d": "2026-09-28", "qb": "QB_B"},
            {"g": "G6", "d": "2026-10-12", "qb": "QB_B"},  # later game
        ]
        self.ptg = {
            ("P1", "G1", "AAA"): 10,
            ("P1", "G2", "AAA"): 6,
            ("P1", "G3", "AAA"): 4,
            # P1 has no row in G4 (did not play)
            ("P1", "G5", "AAA"): 9,   # the game scored: must not be read
            ("P1", "G6", "AAA"): 20,  # later game: must not be read
            ("P1", "G4", "ZZZ"): 7,   # row for another team: must not count
            ("P2", "G3", "AAA"): 0,   # a real zero-target row
        }
        self.ttg = {("G1", "AAA"): 40, ("G2", "AAA"): 40,
                    ("G3", "AAA"): 32, ("G4", "AAA"): 30,
                    ("G5", "AAA"): 35, ("G6", "AAA"): 35}

    def test_mixed_history(self):
        f = m.pair_fields(self.sched, self.ptg, self.ttg, "G5", "AAA", "P1")
        self.assertEqual(f["q"], "QB_B")
        self.assertEqual(f["nq"], 1)          # G3 only (no row in G4)
        self.assertEqual(f["no"], 2)          # G1, G2
        self.assertAlmostEqual(f["ps"], 4 / 32)
        self.assertAlmostEqual(f["po"], 16 / 80)
        self.assertAlmostEqual(f["t16"], 20 / 112)
        self.assertEqual(m.pair_group(f), "THIN")
        self.assertEqual(m.g5(f), "KNOWN")

    def test_first_game_with_this_starter(self):
        f = m.pair_fields(self.sched, self.ptg, self.ttg, "G3", "AAA", "P1")
        self.assertEqual(f["q"], "QB_B")
        self.assertEqual((f["nq"], f["no"]), (0, 2))
        self.assertIsNone(f["ps"])
        self.assertAlmostEqual(f["po"], 16 / 80)
        self.assertEqual(m.pair_group(f), "NEWQB")
        self.assertEqual(m.g5(f), "NEWPAIR")

    def test_no_history_for_team(self):
        f = m.pair_fields(self.sched, self.ptg, self.ttg, "G5", "AAA", "P9")
        self.assertEqual((f["nq"], f["no"]), (0, 0))
        self.assertIsNone(f["t16"])
        self.assertEqual(m.g5(f), "NEWTEAM")

    def test_zero_target_row_counts_as_a_game(self):
        f = m.pair_fields(self.sched, self.ptg, self.ttg, "G5", "AAA", "P2")
        self.assertEqual((f["nq"], f["no"]), (1, 0))
        self.assertEqual(f["ps"], 0.0)
        self.assertEqual(f["t16"], 0.0)
        self.assertEqual(m.g5(f), "KNOWN")

    def test_first_schedule_game_and_unknown_game(self):
        f = m.pair_fields(self.sched, self.ptg, self.ttg, "G1", "AAA", "P1")
        self.assertEqual((f["nq"], f["no"]), (0, 0))
        self.assertIsNone(f["t16"])
        self.assertIsNone(
            m.pair_fields(self.sched, self.ptg, self.ttg, "GX", "AAA", "P1"))

    def test_window_length(self):
        sched = [{"g": "W%02d" % i, "d": "2026-01-%02d" % (i + 1),
                  "qb": "QB_A"} for i in range(20)]
        ptg = {("P1", "W%02d" % i, "AAA"): 1 for i in range(20)}
        ttg = {("W%02d" % i, "AAA"): 10 for i in range(20)}
        f = m.pair_fields(sched, ptg, ttg, "W19", "AAA", "P1")
        self.assertEqual(f["nq"], 16)         # W03..W18
        f = m.pair_fields(sched, ptg, ttg, "W19", "AAA", "P1", window=8)
        self.assertEqual(f["nq"], 8)


class TestShadowRow(unittest.TestCase):
    NEWPAIR = {"q": "QB_B", "nq": 0, "no": 6, "ps": None, "po": 0.24,
               "t16": 0.24}
    FAV = {"q": "QB_A", "nq": 5, "no": 4, "ps": 0.30, "po": 0.20,
           "t16": 0.26}
    NEWTEAM = {"q": "QB_A", "nq": 0, "no": 0, "ps": None, "po": None,
               "t16": None}

    def _row(self, fields, **kw):
        return m.shadow_row("2027-01-10", "2026_19_AAA_BBB", "AAA", "P1",
                            "Test Player", "WR", fields,
                            asof_utc="2027-01-10T12:00:00Z", **kw)

    def test_locks(self):
        for f in (self.NEWPAIR, self.FAV, self.NEWTEAM):
            r = self._row(f, p75=0.45, p100=0.25)
            self.assertEqual(r["schema"], "cla899.pair.v1")
            self.assertEqual(r["p_shift"], 0)
            self.assertEqual(r["stake_change_usd"], 0)
            self.assertIs(r["promoted"], False)
            for k in ("mid_yes_75", "mid_yes_100", "result_75",
                      "result_100"):
                self.assertIsNone(r[k])

    def test_newpair_breakout_is_shadow_veto(self):
        r = self._row(self.NEWPAIR, p75=0.30, p100=0.10)
        self.assertEqual(r["tags"], ["NEW_PAIR"])
        self.assertEqual(r["breakout_scope"],
                         {"yes_75": True, "yes_100": False})
        self.assertEqual(r["action"], "SHADOW_VETO_YES_BREAKOUT")
        self.assertIsNone(r["pair_tilt"])
        self.assertEqual(r["n_pair_games_16"], 0)
        self.assertEqual(r["n_other_games_16"], 6)

    def test_newpair_out_of_scope_is_none(self):
        r = self._row(self.NEWPAIR, p75=0.29, p100=0.14)
        self.assertEqual(r["tags"], ["NEW_PAIR"])
        self.assertEqual(r["action"], "NONE")
        r = self._row(self.NEWPAIR)  # no probabilities supplied
        self.assertEqual(r["breakout_scope"],
                         {"yes_75": False, "yes_100": False})
        self.assertEqual(r["action"], "NONE")

    def test_100_only_scope(self):
        r = self._row(self.NEWPAIR, p75=None, p100=0.15)
        self.assertEqual(r["action"], "SHADOW_VETO_YES_BREAKOUT")

    def test_fav_and_newteam_never_veto(self):
        r = self._row(self.FAV, p75=0.50, p100=0.30)
        self.assertEqual(r["tags"], ["PAIR_FAV"])
        self.assertEqual(r["action"], "NONE")
        self.assertAlmostEqual(r["pair_tilt"], 0.10)
        r = self._row(self.NEWTEAM, p75=0.50, p100=0.30)
        self.assertEqual(r["tags"], ["NEW_TEAM_DEBUT"])
        self.assertEqual(r["action"], "NONE")

    def test_unf_tag(self):
        f = dict(self.FAV, ps=0.15, po=0.25)
        self.assertEqual(self._row(f)["tags"], ["PAIR_UNF"])


class TestNoDatabase(unittest.TestCase):
    def test_refuses_database_paths(self):
        for p in ("/x/master.db", "/x/pm.db", "/x/snapshots.db",
                  "/x/a.sqlite", "/x/master.db-wal", "/x/master.db-shm"):
            with self.assertRaises(ValueError):
                m._refuse_db(p)
        self.assertEqual(m._refuse_db("/x/slate.jsonl"), "/x/slate.jsonl")


if __name__ == "__main__":
    unittest.main()
