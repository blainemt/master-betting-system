#!/usr/bin/env python3
"""Unit tests for csw_shadow.py (CLA-255).

NEVER EXECUTED in the research runner (Python is refused there). Run from the repo root:
    python3 -m unittest research/claude_architect/reports/CLA-255_scripts/test_csw_shadow.py -v
Goldens in tests/ were produced by the jq stages, which did run; expected values in
TestHandChecked were also worked by hand in the report (section 7).
"""
import json
import os
import unittest

import csw_shadow as cs

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "tests")


def read(path):
    with open(path) as fh:
        return [json.loads(x) for x in fh if x.strip()]


class TestHandChecked(unittest.TestCase):
    def setUp(self):
        self.rows = {r["game_pk"]: r for r in cs.asof_features(read(os.path.join(T, "fixture_starts.jsonl")))}

    def test_relief_rows_never_enter(self):
        self.assertNotIn(3, self.rows)                       # relief appearance is not a start
        self.assertAlmostEqual(self.rows[10]["lg_csw_prev"], 0.28, places=6)   # 56/200, relief row excluded

    def test_first_season_uses_constants(self):
        r = self.rows[1]
        self.assertEqual(r["lg_prior_src"], "constant")
        self.assertEqual((r["csw_c"], r["csw_s"], r["k_s"], r["bf_exp"]), (0.281, 0.281, 0.225, 22.5))

    def test_new_season_resets_season_sums_not_career(self):
        r = self.rows[10]                                    # 2025 debut, two 2024 starts behind him
        self.assertEqual((r["n_prior_starts"], r["n_season_starts"], r["pitches_s"]), (2, 0, 0))
        self.assertAlmostEqual(r["csw_c"], (56 + 500 * 0.28) / 700, places=6)   # 0.28
        self.assertAlmostEqual(r["k_c"], (12 + 110 * 0.24) / 160, places=6)     # 0.24
        self.assertAlmostEqual(r["bf_exp"], (50 + 2 * 25) / 4, places=6)        # 25

    def test_debut_pitcher_is_pure_prior(self):
        r = self.rows[11]
        self.assertEqual(r["n_prior_starts"], 0)
        self.assertEqual((r["csw_c"], r["csw_s"], r["csw_l5"], r["csw_trend"]), (0.28, 0.28, 0.28, 0))
        self.assertIsNone(r["last_prior_date"])

    def test_second_start_shrinkage_chain(self):
        r = self.rows[12]                                    # one prior start: 30 CSW on 100 pitches, 6 K on 24 PA
        self.assertAlmostEqual(r["csw_c"], 170 / 600, places=6)                 # 0.283333
        self.assertAlmostEqual(r["csw_s"], (30 + 500 * 170 / 600) / 600, places=6)   # 0.286111
        self.assertAlmostEqual(r["k_c"], 32.4 / 134, places=6)                  # 0.241791
        self.assertAlmostEqual(r["k_s"], 0.243261, places=6)

    def test_season_and_last_five(self):
        r = self.rows[13]
        self.assertAlmostEqual(r["csw_c"], 0.2875, places=6)
        self.assertAlmostEqual(r["csw_s"], 0.29625, places=6)
        self.assertAlmostEqual(r["csw_l5"], 0.297656, places=6)
        self.assertAlmostEqual(r["csw_trend"], 0.001406, places=6)

    def test_same_day_rows_do_not_leak(self):
        a, b = self.rows[13], self.rows[14]                  # doubleheader: game 14 must not see game 13
        for k in ("n_prior_starts", "csw_c", "csw_s", "csw_l5", "k_s", "bf_exp", "last_prior_date"):
            self.assertEqual(a[k], b[k])

    def test_actuals_never_feed_own_row(self):
        fx = read(os.path.join(T, "fixture_starts.jsonl"))
        bumped = [dict(r, k=r["k"] + 5, whiff=r["whiff"] + 9) if r["game_pk"] == 13 else r for r in fx]
        got = {r["game_pk"]: r for r in cs.asof_features(bumped)}[13]
        for k in ("csw_c", "csw_s", "csw_l5", "k_c", "k_s", "k_l5", "bf_exp"):
            self.assertEqual(got[k], self.rows[13][k])


class TestGoldens(unittest.TestCase):
    def test_stage_b_equals_jq(self):
        want = read(os.path.join(T, "golden_stageB.jsonl"))
        got = cs.asof_features(read(os.path.join(T, "fixture_starts.jsonl")))
        self.assertEqual(len(got), len(want))
        for g, w in zip(got, want):
            for k, v in w.items():
                if isinstance(v, float):
                    self.assertAlmostEqual(g[k], v, places=6, msg=f"{w['game_pk']} {k}")
                else:
                    self.assertEqual(g[k], v, msg=f"{w['game_pk']} {k}")

    def test_stage_a_equals_jq(self):
        src = os.path.join(HERE, "..", "CLA-070_scripts", "sc_slim.jsonl")
        if not os.path.exists(src):
            self.skipTest("one-day pitch extract not on disk")
        want = {(r["game_pk"], r["pitcher"]): r for r in read(os.path.join(HERE, "stageA_pg_20250704.jsonl"))}
        got = {(r["game_pk"], r["pitcher"]): r for r in cs.pitch_to_pg(read(src))}
        self.assertEqual(set(got), set(want))
        for key, w in want.items():
            for k, v in w.items():
                self.assertEqual(got[key][k], v, msg=f"{key} {k}")
        tot = lambda k: sum(r[k] for r in got.values())
        self.assertEqual((tot("pitches"), tot("called"), tot("swstr"), tot("swstr_blocked"), tot("foul_tip")),
                         (4424, 723, 454, 19, 47))
        self.assertEqual(sum(1 for r in got.values() if r["is_starter"]), 30)


class TestShadowRules(unittest.TestCase):
    CUTS = {"csw_lo": 0.27, "csw_hi": 0.29, "cs_share_hi": 0.62}
    BASE = {"n_prior_starts": 12, "n_season_starts": 6, "pitches_c": 1100, "pitches_s": 560, "csw_s": 0.295,
            "cs_s": 0.16, "csw_trend": 0.012, "lg_prior_src": "prev_season",
            "last_prior_date": "2026-06-01", "game_date": "2026-06-07"}

    def test_status_ladder(self):
        s = lambda **kw: cs.status_and_flags(dict(self.BASE, **kw), self.CUTS)[0]
        self.assertEqual(s(), "OK")
        self.assertEqual(s(n_prior_starts=0), "COLD")
        self.assertEqual(s(pitches_c=299), "THIN")
        self.assertEqual(s(last_prior_date="2026-04-01"), "STALE")

    def test_flags(self):
        f = cs.status_and_flags(self.BASE, self.CUTS)[1]
        self.assertIn("CSW_HIGH", f)
        self.assertIn("CSW_TREND_UP", f)
        self.assertNotIn("CS_RELIANT", f)
        f = cs.status_and_flags(dict(self.BASE, csw_s=0.26, cs_s=0.17, csw_trend=-0.012), self.CUTS)[1]
        self.assertEqual(sorted(f), ["CSW_LOW", "CSW_TREND_DOWN", "CS_RELIANT"])
        self.assertEqual(cs.status_and_flags(dict(self.BASE, pitches_c=100), self.CUTS)[1], [])   # THIN: no CSW flags

    def test_classes_and_bands(self):
        self.assertEqual(cs.leg_class(2, 0.93), "floor")
        self.assertEqual(cs.leg_class(9, 0.06), "ceiling")
        self.assertEqual(cs.leg_class(9, 0.15), "right_tail")
        self.assertEqual(cs.leg_class(5, 0.5), "mid")
        self.assertEqual([cs.band(x) for x in (0.985, 0.96, 0.91, 0.8)], ["98+", "95-98", "90-95", "under90"])

    def test_postmortem_tags(self):
        sh = {"slate_date": "2026-06-07", "game_pk": 1, "pitcher_id": 9, "csw_tercile": "high", "flags": [],
              "status": "OK", "f": {"csw_s": 0.30, "bf_exp": 24.0}}
        real = lambda **kw: dict({"pitches": 90, "called": 15, "whiff": 12, "k": 5, "pa": 24}, **kw)
        pm = lambda r, k, side: cs.postmortem_row(sh, r, k, side)["tag"]
        self.assertEqual(pm(real(), 4, "yes"), "HIT")
        self.assertEqual(pm(real(k=2, pa=17, pitches=60, called=9, whiff=9), 3, "yes"), "SHORT_OUTING")
        self.assertEqual(pm(real(k=2, called=9, whiff=8), 3, "yes"), "CSW_COLLAPSE")        # 17/90 = 0.189, z = -2.3
        self.assertEqual(pm(real(k=2, called=16, whiff=13), 3, "yes"), "CSW_HELD_K_SHORT")   # 29/90 = 0.322
        self.assertEqual(pm(real(k=9, pa=29, pitches=108, called=18, whiff=15), 8, "no"), "LONG_OUTING")
        self.assertEqual(pm(real(k=9, called=20, whiff=15), 8, "no"), "CSW_SPIKE")           # 35/90 = 0.389, z = +1.8


if __name__ == "__main__":
    unittest.main()
