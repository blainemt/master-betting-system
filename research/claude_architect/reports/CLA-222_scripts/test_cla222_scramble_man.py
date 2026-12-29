#!/usr/bin/env python3
"""Unit tests for the Python port of the CLA-222 prototype.

STATUS: NOT EXECUTED in the build session (Python was refused there). The expected files
in tests/ were produced by the jq programs, and the hand-derived values asserted below are
the same ones the jq assertion passes checked (56 assertions and one kickoff-guard run,
all passing). Run from any directory:

    python3 -m unittest research/claude_architect/reports/CLA-222_scripts/test_cla222_scramble_man.py
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cla222_scramble_man as m  # noqa: E402

T = os.path.join(HERE, "tests")
TOL = 1e-9


def load(name):
    return m.read_jsonl(os.path.join(T, name))


class Base(unittest.TestCase):
    def assertSame(self, got, exp, path=""):
        if isinstance(exp, bool) or exp is None or isinstance(exp, str):
            self.assertEqual(got, exp, path)
        elif isinstance(exp, (int, float)):
            self.assertIsNotNone(got, path)
            self.assertAlmostEqual(got, exp, delta=TOL, msg=path)
        elif isinstance(exp, list):
            self.assertEqual(len(got), len(exp), path)
            for i, (g, e) in enumerate(zip(got, exp)):
                self.assertSame(g, e, "%s[%d]" % (path, i))
        else:
            self.assertEqual(sorted(got), sorted(exp), path + " keys")
            for k in exp:
                self.assertSame(got[k], exp[k], path + "." + k)


class StageA(Base):
    def setUp(self):
        rows = load("fixture_a_pt_pg.jsonl")
        self.out = m.stage_a([r for r in rows if r.get("src") == "pt"],
                             [r for r in rows if r.get("src") != "pt"])

    def test_golden(self):
        self.assertSame(self.out, load("expected_a_qg.jsonl"))

    def test_identity_and_clip(self):
        self.assertEqual(len(self.out), 4)                 # idle QB and team without dropbacks dropped
        self.assertEqual((self.out[0]["raw"], self.out[0]["scr"]), (1, 1))      # 40 - 36 - 3
        self.assertEqual((self.out[1]["raw"], self.out[1]["scr"]), (-2, 0))     # spikes: clipped

    def test_split_by_share(self):
        self.assertEqual(self.out[2]["tatt"], 31)          # the receiver's pass counts
        self.assertAlmostEqual(self.out[2]["scr"] + self.out[3]["scr"], 12 * 33 / 34, delta=TOL)


class StageB(Base):
    def setUp(self):
        rows = load("fixture_b_qg_up.jsonl")
        self.qg = [r for r in rows if r.get("src") is None]
        self.up = [r for r in rows if r.get("src") == "up"]
        self.hist, self.upc = m.stage_b(self.qg, self.up, None)

    def test_golden(self):
        self.assertSame(self.hist + self.upc, load("expected_b_feat.jsonl"))

    def test_window_and_no_lookahead(self):
        p1 = [r for r in self.upc if r["pid"] == "P1"][0]
        self.assertEqual(p1["nh"], 7)                      # two-season-old game and partial game out
        self.assertAlmostEqual(p1["sr8"], 43 / 362, delta=TOL)
        self.assertEqual(p1["rymd"], 40)                   # median ignores the 200-yard game
        self.assertEqual((p1["nd"], p1["starter_t"]), (5, 202609))
        self.assertAlmostEqual(p1["oadj8"], 0.968115899297086, delta=TOL)
        own = [r for r in self.hist if r["g"] == "2026_06_AAA_YYY"][0]
        self.assertAlmostEqual(own["sr8"], 20 / 275, delta=TOL)   # its own 20 scrambles are absent

    def test_short_history_is_null(self):
        p6 = [r for r in self.upc if r["pid"] == "P6"][0]
        self.assertEqual((p6["nh"], p6["sr8"], p6["zs"], p6["oadj8"]), (2, None, None, None))

    def test_other_quarterback_rows(self):
        self.assertEqual([(r["pid"], r["qb_role"]) for r in self.upc],
                         [("P1", "prev_starter"), ("P8", "other_qb"), ("P6", "prev_starter")])
        p8 = self.upc[1]                                   # one 26-dropback game for the team
        self.assertEqual((p8["qb_last_team_t"], p8["nh"], p8["sr8"]), (202603, 1, None))
        self.assertNotIn("P7", [r["pid"] for r in self.upc])   # carry-only player: no row

    def test_kickoff_guard(self):
        self.assertEqual(self.upc[0]["kickoff_utc"], "2026-11-15T18:00:00Z")
        late = load("fixture_b2_meta_at_kickoff.jsonl")[0]
        _, upc = m.stage_b(self.qg, self.up, late)
        self.assertEqual(upc, [])                          # run time equal to kickoff: nothing emitted

    def test_kickoff_daylight_time(self):
        self.assertEqual(m.kickoff_utc("2026-10-25", "13:00"), "2026-10-25T17:00:00Z")
        self.assertEqual(m.kickoff_utc("2026-11-01", "13:00"), "2026-11-01T18:00:00Z")


class StageC(Base):
    def run_c(self, name):
        rows = load(name)
        coef = m.read_jsonl(os.path.join(HERE, "ladder_coef.json"))[0]["b"]
        meta = [r for r in rows if r.get("src") == "meta"][0]
        return m.stage_c([r for r in rows if r.get("kind") == "feat"], coef, meta,
                         [r for r in rows if r.get("src") == "kx"],
                         [r for r in rows if r.get("src") == "man"],
                         [r for r in rows if r.get("src") == "man_lg"])

    @staticmethod
    def pick(rows, name, rung, side):
        return [r for r in rows if r["player_name"] == name and r["rung"] == rung and r["side"] == side][0]

    def test_golden_c(self):
        self.assertSame(self.run_c("fixture_c_feat_kx_man.jsonl"), load("expected_c_shadow.jsonl"))

    def test_golden_d(self):
        self.assertSame(self.run_c("fixture_d_cap_stale_split.jsonl"), load("expected_d_shadow.jsonl"))

    def test_golden_e(self):
        self.assertSame(self.run_c("fixture_e_listed_mismatch.jsonl"), load("expected_e_shadow.jsonl"))

    def test_listed_quarterback_mismatch(self):
        rows = self.run_c("fixture_e_listed_mismatch.jsonl")
        by = {}
        for r in rows:
            by.setdefault(r["player_name"], []).append(r)
        self.assertEqual({k: len(v) for k, v in by.items()}, {"Old Starter": 16, "New Guy": 16, "Solo Qb": 16})
        self.assertTrue(all("QB_NOT_LISTED" in r["flags"] for r in by["Old Starter"]))
        self.assertTrue(all("QB_NOT_PREV_STARTER" in r["flags"] and r["qb_source"] == "kalshi_listed_other_qb"
                            for r in by["New Guy"]))
        self.assertTrue(all(not {"QB_NOT_LISTED", "QB_NOT_PREV_STARTER"} & set(r["flags"]) for r in by["Solo Qb"]))
        self.assertEqual(sorted({r["rung"] for r in by["New Guy"] if r["yes_ask"] is not None}), [20, 40])

    def test_ladder_prot_and_anchor(self):
        rows = self.run_c("fixture_c_feat_kx_man.jsonl")
        y, n = self.pick(rows, "Pat One", 25, "yes"), self.pick(rows, "Pat One", 25, "no")
        self.assertAlmostEqual(y["p_base"], 0.33234693444686647, delta=1e-6)
        self.assertAlmostEqual(y["p_base"] + n["p_base"], 1, delta=TOL)
        self.assertEqual((y["yes_ask"], n["ask"]), (0.34, 0.7))    # YES reads the protected twin
        self.assertEqual(y["p_ref"], 0.325)                        # lower of ladder and mid
        y35 = self.pick(rows, "Pat One", 35, "yes")
        self.assertEqual((y35["audit_status"], y35["kalshi_placeable"]), ("BLOCK_YES_NO_PROT", False))
        self.assertIn("WIDE_QUOTE", y35["flags"])

    def test_man_multiplier(self):
        rows = self.run_c("fixture_c_feat_kx_man.jsonl")
        y = self.pick(rows, "Pat One", 25, "yes")
        self.assertAlmostEqual(y["def_man_rate_shrunk"], 250 / 700, delta=TOL)
        self.assertAlmostEqual(y["man_mult"], 1.0559006211180126, delta=TOL)
        self.assertAlmostEqual(y["exp_scr_man_adj"], 2.2173913043478266, delta=TOL)
        r = self.pick(rows, "Ray Six Jr.", 10, "no")
        self.assertAlmostEqual(r["man_mult"], 1.009782608695652, delta=TOL)   # 120 plays shrink harder
        self.assertEqual(r["kalshi_ticker"], "KXNFLRSHYDS-26NOV15JACDDD-DDDRSIX3-10")

    def test_zero_weight_everywhere(self):
        for name in ("fixture_c_feat_kx_man.jsonl", "fixture_d_cap_stale_split.jsonl"):
            for r in self.run_c(name):
                self.assertEqual((r["promoted"], r["action"], r["p_shift"], r["stake_delta_usd"]),
                                 (False, "NONE", 0, 0))

    def test_cap_stale_split_missing_labels(self):
        rows = self.run_c("fixture_d_cap_stale_split.jsonl")
        y = self.pick(rows, "Max Cap", 10, "yes")
        self.assertGreater(y["p_base"], 0.9)
        self.assertEqual((y["p_cap"], y["p_ref"]), (0.9, 0.9))
        for flag in ("YES_FLOOR_CAPPED_90", "STALE_QUOTE", "QB_SPLIT_LAST_GAME", "MAN_LABELS_MISSING"):
            self.assertIn(flag, y["flags"])
        self.assertEqual((y["man_mult"], y["man_source"]), (None, "unavailable"))
        self.assertNotIn("NO_CEILING_LOW_RUNG", self.pick(rows, "Max Cap", 60, "no")["flags"])


class Consumers(unittest.TestCase):
    def setUp(self):
        self.idx = m.ShadowIndex(load("expected_c_shadow.jsonl"))

    def test_kalshi_lookup_and_prot_rule(self):
        prot = "KXNFLRSHYDSPROT-26NOV15JACDDD-JACPONE12-25"
        plain = "KXNFLRSHYDS-26NOV15JACDDD-JACPONE12-25"
        self.assertEqual(m.audit_line(self.idx.for_kalshi(prot, "yes"), prot)["status"], "INFO")
        self.assertEqual(m.audit_line(self.idx.for_kalshi(plain, "yes"), plain)["status"], "BLOCK_YES_NO_PROT")
        self.assertEqual(m.audit_line(self.idx.for_kalshi(plain, "no"), plain)["status"], "WARN")

    def test_dabble_lookup(self):
        over = self.idx.for_dabble("Pat One", 24.5, "over")
        under = self.idx.for_dabble("Ray Six", 9.5, "under")      # suffix on the board name is ignored
        self.assertEqual((over["rung"], over["side"]), (25, "yes"))
        self.assertEqual((under["rung"], under["side"]), (10, "no"))

    def test_missing_leg_is_not_a_pass(self):
        self.assertEqual(m.audit_line(self.idx.for_kalshi("KXNFLRSHYDS-X-Y-10", "no"))["status"], "NO_ROW")


if __name__ == "__main__":
    unittest.main()
