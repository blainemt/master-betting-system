#!/usr/bin/env python3
"""Tests for cla969_repo_feature_audit.py. NOT RUN in the CLA-969 session (python3 refused).

fixture_starts.jsonl was generated with `jq -n` and fixture_expected_chk.jsonl is
the output of the jq feature stage (second half of pass S1) on that fixture, so
test_features_match_jq checks parity with the program that produced the report numbers.
"""
import json
import math
import os
import unittest

import cla969_repo_feature_audit as m

HERE = os.path.dirname(os.path.abspath(__file__))
FEATS = ("np", "cK", "cPA", "plg", "rt", "zk", "drc", "h2", "drm", "disp", "elo", "rmean")


def _load(name):
    with open(os.path.join(HERE, name), "r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


class FeatureParity(unittest.TestCase):
    def test_features_match_jq(self):
        got = m.asof_features(_load("fixture_starts.jsonl"))
        exp = _load("fixture_expected_chk.jsonl")
        self.assertEqual(len(got), 12)
        self.assertEqual(len(exp), 12)
        key = lambda r: (r["d"], r["pid"])
        for g, e in zip(sorted(got, key=key), sorted(exp, key=key)):
            self.assertEqual(key(g), key(e))
            for f in FEATS:
                if e[f] is None:
                    self.assertIsNone(g[f], (key(g), f))
                else:
                    self.assertAlmostEqual(g[f], e[f], places=9, msg=str((key(g), f)))

    def test_spot_values(self):
        got = {(r["d"], r["pid"]): r for r in m.asof_features(_load("fixture_starts.jsonl"))}
        r = got[("2026-04-16", 1001)]
        self.assertEqual((r["np"], r["cK"], r["cPA"]), (3, 21, 68))
        self.assertAlmostEqual(r["zk"], 1.0811438823266142, places=9)
        self.assertAlmostEqual(r["elo"], 3.5178082191780824, places=9)
        self.assertAlmostEqual(r["disp"], 0.2613087788306812, places=9)
        self.assertIsNone(got[("2026-04-11", 1001)]["zk"])  # only 2 prior starts
        self.assertIsNone(got[("2026-04-01", 1002)]["plg"])  # no earlier date

    def test_no_same_date_information(self):
        starts = _load("fixture_starts.jsonl")
        base = {(r["d"], r["pid"]): r for r in m.asof_features(starts)}
        changed = [dict(s, kk=0, hits=0) if s["d"] == "2026-04-26" else s for s in starts]
        alt = {(r["d"], r["pid"]): r for r in m.asof_features(changed)}
        for k in base:
            for f in ("zk", "elo", "disp", "drm", "plg"):
                self.assertEqual(base[k][f], alt[k][f], (k, f))


class Helpers(unittest.TestCase):
    def test_log2_choose_and_entropy(self):
        self.assertAlmostEqual(m.log2_choose(4, 2), math.log2(6), places=12)
        self.assertAlmostEqual(m.h2(0.5), 1.0, places=12)
        self.assertEqual(m.h2(0.0), 0.0)

    def test_tercile(self):
        cuts = (-0.5, 0.5)
        self.assertIsNone(m.tercile(None, cuts))
        self.assertEqual(m.tercile(-0.6, cuts), "L")
        self.assertEqual(m.tercile(-0.5, cuts), "M")
        self.assertEqual(m.tercile(0.5, cuts), "M")
        self.assertEqual(m.tercile(0.51, cuts), "H")

    def test_band_float_edge(self):
        self.assertEqual(m.band(1 - 0.07), "93-96")  # 0.9299999999999999 (defect D1)
        self.assertEqual(m.band(0.9), "90-93")
        self.assertEqual(m.band(0.85), "85-90")
        self.assertEqual(m.band(0.96), "96+")
        self.assertEqual(m.band(0.8499), "lt85")

    def test_fold(self):
        f = m.fold_leg({"m": 0.07, "bid": 0.06, "ask": 0.08, "y": 0})
        self.assertEqual((f["sd"], f["hit"], f["band"]), ("C", 1, "93-96"))
        self.assertAlmostEqual(f["q"], 0.94, places=12)
        g = m.fold_leg({"m": 0.5, "bid": 0.49, "ask": 0.51, "y": 1})
        self.assertEqual((g["sd"], g["band"]), ("F", "lt85"))


class WalkForward(unittest.TestCase):
    def _rows(self, n_first, e=0.1, p=0.9):
        rows = [{"d": "2026-05-01", "p": p, "e": e, "c": "A"} for _ in range(n_first)]
        rows.append({"d": "2026-05-02", "p": p, "e": e, "c": "A"})
        return rows

    def test_haircut(self):
        out = m.wf_cell_haircut(self._rows(100), lambda r: [r["c"]])
        self.assertEqual(out[0]["hc"], [0.0])
        self.assertAlmostEqual(out[-1]["hc"][0], 10.0 / 300.0, places=12)
        self.assertEqual(out[-1]["nn"], [100])

    def test_selector_adopts_at_30_legs_and_z2(self):
        res = m.selector_audit(self._rows(40), lambda r: [r["c"]])
        self.assertFalse(res["rows"][0]["wf_boost"])       # same-date legs see nothing
        self.assertTrue(res["rows"][-1]["wf_boost"])       # z = 4 / sqrt(3.6) = 2.11
        self.assertFalse(res["rows"][-1]["wf_veto"])
        self.assertEqual(res["hind_boost"], ["A"])
        few = m.selector_audit(self._rows(29), lambda r: [r["c"]])
        self.assertFalse(few["rows"][-1]["wf_boost"])      # 29 earlier legs: below the minimum

    def test_selector_veto_and_empty_cells(self):
        res = m.selector_audit(self._rows(40, e=-0.9), lambda r: [r["c"]])
        self.assertTrue(res["rows"][-1]["wf_veto"])
        none = m.selector_audit(self._rows(40, e=-0.9), lambda r: [])
        self.assertFalse(none["rows"][-1]["wf_veto"])      # no cell, no flag
        self.assertFalse(none["rows"][-1]["wf_boost"])

    def test_ungraded_rows_do_not_update_state(self):
        rows = [{"d": "2026-05-01", "p": 0.9, "e": None, "c": "A"} for _ in range(50)]
        rows.append({"d": "2026-05-02", "p": 0.9, "e": 0.1, "c": "A"})
        res = m.selector_audit(rows, lambda r: [r["c"]])
        self.assertFalse(res["rows"][-1]["wf_boost"])
        self.assertEqual(m.wf_cell_haircut(rows, lambda r: [r["c"]])[-1]["nn"], [0])

    def test_clustered_stat(self):
        rows = [{"d": "a", "e": 0.1}, {"d": "a", "e": 0.1}, {"d": "b", "e": -0.1}]
        s = m.clustered_stat(rows)
        self.assertEqual((s["n"], s["dates"]), (3, 2))
        self.assertAlmostEqual(s["ex_pp"], 3.33, places=2)
        self.assertAlmostEqual(s["z"], round(0.1 / math.sqrt(0.05), 2), places=2)


class Shadow(unittest.TestCase):
    def test_shadow_rows_are_flags_only(self):
        legs = [{"date": "2026-05-01", "gp": 1, "pid": 7, "r": 2, "m": 0.92, "bid": 0.91,
                 "ask": 0.93, "y": None},
                {"date": "2026-05-01", "gp": 1, "pid": 7, "r": 5, "m": 0.40, "bid": 0.39,
                 "ask": 0.41, "y": None}]
        out = m.shadow_rows(legs, [])
        self.assertEqual(len(out), 1)                       # the 60c NO side is under 85c
        row = out[0]
        self.assertEqual(row["schema"], "cla969.repo_feature_shadow.v1")
        self.assertEqual(row["action"], "shadow_only")
        self.assertIsNone(row["result"])
        self.assertEqual((row["side"], row["leg_class"]), ("yes", "YES_FLOOR_90-93"))
        self.assertFalse(row["wf_boost"] or row["wf_veto"])
        self.assertEqual(set(row), {"schema", "leg_key", "slate", "sport", "leg_class", "side",
                                    "mid", "ask", "features", "terciles", "wf_boost",
                                    "wf_veto", "action", "result"})


if __name__ == "__main__":
    unittest.main()
