#!/usr/bin/env python3
"""Unit tests for velo_spin_decline_v2.py (CLA-307 copy of the CLA-259 tests).

Changes from ../CLA-259_scripts/test_velo_spin_decline.py: imports the v2 module, reads the
fixtures and jq golden files from ../CLA-259_scripts/tests/ by a path relative to this file,
and adds the Hardening class (four tests for the v2 changes). Every other test is unchanged.

STATUS: NEVER EXECUTED (python3 refused by the runner in CLA-259 and in CLA-307).
Expected values in golden_*.jsonl are outputs of the jq stage files, which did run.
Run from this folder:  python3 -m unittest test_velo_spin_decline_v2 -v
"""
import copy
import json
import os
import random
import unittest

import velo_spin_decline_v2 as m

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURES = os.path.join(HERE, "..", "CLA-259_scripts", "tests")
TOL = 1.01e-4


def load(name):
    with open(os.path.join(FIXTURES, name)) as fh:
        return [json.loads(x) for x in fh if x.strip()]


def same(a, b):
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, (bool, str)) or isinstance(b, (bool, str)):
        return a == b
    return abs(a - b) <= TOL


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.starts = load("fixture_starts.jsonl")
        cls.targets = load("fixture_targets.jsonl")
        cls.gold_b = load("golden_stage_b.jsonl")
        cls.gold_c = load("golden_stage_c_shadow.jsonl")
        cls.feat = m.asof_features(cls.starts)
        cls.by = {(r["game_pk"], r["pitcher_id"]): r for r in cls.feat}
        cls.shadow = m.shadow_rows(cls.feat, cls.targets)
        cls.sh = {r["pitcher_id"]: r for r in cls.shadow}

    def last(self, pid):
        return max((r for r in self.feat if r["pitcher_id"] == pid), key=lambda r: r["slate_date"])


class GoldenParity(Base):
    def test_stage_b_every_key(self):
        self.assertEqual(len(self.feat), 116)
        self.assertEqual(len(self.gold_b), 116)
        for g in self.gold_b:
            r = self.by[(g["game_pk"], g["pitcher_id"])]
            for k, v in g.items():
                self.assertTrue(same(r[k], v), (g["game_pk"], k, r[k], v))

    def test_stage_b_row_order(self):
        self.assertEqual([(r["game_pk"], r["pitcher_id"]) for r in self.feat],
                         [(g["game_pk"], g["pitcher_id"]) for g in self.gold_b])

    def test_stage_c_scalars_features_legs(self):
        self.assertEqual(len(self.shadow), 9)
        for g in self.gold_c:
            r = self.sh[g["pitcher_id"]]
            for k, v in g.items():
                if k in ("features", "legs", "audit", "tilt", "rules", "result", "flags"):
                    continue
                self.assertTrue(same(r[k], v), (g["pitcher_id"], k, r[k], v))
            self.assertEqual(r["flags"], g["flags"])
            self.assertEqual(r["rules"], g["rules"])
            self.assertEqual(r["result"], g["result"])
            for k, v in g["features"].items():
                self.assertTrue(same(r["features"][k], v), (g["pitcher_id"], k))
            for k, v in g["tilt"].items():
                self.assertTrue(same(r["tilt"][k], v), (g["pitcher_id"], k))
            self.assertEqual(len(r["legs"]), 5)
            for lr, lg in zip(r["legs"], g["legs"]):
                for k, v in lg.items():
                    self.assertTrue(same(lr[k], v), (g["pitcher_id"], lg["market"], lg["rung"], k, lr[k], v))

    def test_stage_c_audit_text(self):
        for g in self.gold_c:
            self.assertEqual(self.sh[g["pitcher_id"]]["audit"], g["audit"])


class DesignedCases(Base):
    def test_three_start_decline(self):
        r = self.last(101)
        self.assertAlmostEqual(r["d_l3"], -1.6786, places=3)
        self.assertAlmostEqual(r["z_l3"], -3.3797, places=3)
        self.assertEqual(r["flag"], "VELO_DOWN")

    def test_one_start_decline(self):
        r = self.last(103)
        self.assertAlmostEqual(r["d_l3"], -0.6464, places=3)   # not enough on its own
        self.assertAlmostEqual(r["d_last"], -2.0799, places=3)
        self.assertAlmostEqual(r["z_last"], -3.0186, places=3)
        self.assertEqual(r["flag"], "VELO_DOWN")

    def test_gain_on_sinker_primary(self):
        r = self.last(104)
        self.assertEqual(r["primary_fb_type"], "SI")
        self.assertAlmostEqual(r["d_l3"], 1.3279, places=3)
        self.assertEqual(r["flag"], "VELO_UP")

    def test_spin_only(self):
        r = self.last(105)
        self.assertAlmostEqual(r["spin_d_l3"], -128.5617, places=2)
        self.assertLess(abs(r["d_l3"]), 0.5)
        self.assertEqual(r["flag"], "SPIN_DOWN")

    def test_short_history_is_missing(self):
        r = self.last(106)
        self.assertEqual((r["flag"], r["missing_reason"]), ("MISSING", "FEW_BASE"))
        self.assertIsNone(r["d_l3"])

    def test_first_start_ever(self):
        r = self.by[(1000, 101)]
        self.assertEqual((r["flag"], r["missing_reason"], r["n_prev_starts"]), ("MISSING", "NO_PRIOR_START", 0))
        self.assertIsNone(r["primary_fb_type"])

    def test_new_season_staleness(self):
        first, second, third = self.by[(7100, 107)], self.by[(7101, 107)], self.by[(7102, 107)]
        self.assertEqual((first["flag"], first["missing_reason"], first["n_recent_starts"]), ("MISSING", "FEW_RECENT", 0))
        self.assertIsNone(second["d_l3"])                       # one recent start only
        self.assertAlmostEqual(second["d_last"], -0.8, places=3)
        self.assertEqual(third["n_recent_starts"], 2)
        self.assertAlmostEqual(third["d_l3"], -0.65, places=3)

    def test_primary_type_ignores_secondary_fastball(self):
        r = self.last(108)   # 40 sinkers and 15 four-seamers per start; the four-seamer is falling
        self.assertEqual(r["primary_fb_type"], "SI")
        self.assertEqual(r["flag"], "NONE")

    def test_small_sample_start_dropped(self):
        r = self.last(109)   # start 9011 has 8 fastballs, under min_fb
        self.assertEqual(r["n_recent_starts"], 2)
        self.assertEqual(r["flag"], "NONE")


class Invariants(Base):
    def test_no_look_ahead(self):
        changed = copy.deepcopy(self.starts)
        target = next(r for r in changed if r["g"] == 1005)
        target["types"]["FF"]["v"] += 5.0
        cutoff = target["d"]
        after = {(r["game_pk"], r["pitcher_id"]): r for r in m.asof_features(changed)}
        for key, r in self.by.items():
            if r["slate_date"] <= cutoff:
                a = dict(after[key])
                b = dict(r)
                if key == (1005, 101):
                    a.pop("res_v_actual")
                    b.pop("res_v_actual")
                self.assertEqual(a, b, key)
        self.assertNotEqual(after[(1006, 101)]["v_last"], self.by[(1006, 101)]["v_last"])

    def test_order_independence(self):
        rows = list(self.starts)
        random.Random(7).shuffle(rows)
        self.assertEqual(m.asof_features(rows), self.feat)

    def test_same_day_start_is_not_prior(self):
        rows = [dict(g=1, p=1, d="2026-06-01", src="pv", types={"FF": dict(n=40, v=95.0)}),
                dict(g=2, p=1, d="2026-06-01", src="pv", types={"FF": dict(n=40, v=90.0)})]
        out = m.asof_features(rows)
        self.assertEqual([r["n_prev_starts"] for r in out], [0, 0])

    def test_standing_rules_and_no_action(self):
        for r in self.shadow:
            self.assertEqual(r["action"], "none_shadow_only")
            self.assertEqual(r["stake_usd"], 0)
            self.assertEqual(r["rules"]["dabble_slip_legs"], 16)
            self.assertTrue(r["rules"]["protected_picks"] and r["rules"]["prot_on_every_yes_prop"])
            self.assertEqual(r["rules"]["capped_ceiling_rung"], "switch_player")


class Formulas(unittest.TestCase):
    def test_own_sd_shrink(self):
        # sample variance of 94, 95, 96 is 1; (2*1 + 8*0.65^2) / 10 = 0.538
        self.assertAlmostEqual(m.own_sd([94.0, 95.0, 96.0]), 0.538 ** 0.5, places=9)
        self.assertEqual(m.own_sd([94.0, 95.0]), 0.65)

    def test_classify_rules(self):
        self.assertEqual(m.classify(None, None, None, None, None), "MISSING")
        self.assertEqual(m.classify(-1.0, -2.0, None, None, None), "VELO_DOWN")
        self.assertEqual(m.classify(-0.99, -5.0, -1.4, -5.0, None), "NONE")
        self.assertEqual(m.classify(-1.2, -1.9, None, None, None), "NONE")      # big but inside own noise
        self.assertEqual(m.classify(None, None, -1.5, -2.0, None), "VELO_DOWN")
        self.assertEqual(m.classify(1.0, 2.0, 0.0, 0.0, None), "VELO_UP")
        self.assertEqual(m.classify(0.2, 0.5, 0.0, 0.0, -100.0), "SPIN_DOWN")
        self.assertEqual(m.classify(0.6, 1.0, 0.0, 0.0, -150.0), "NONE")        # velocity moved too: not spin-only

    def test_tilt_and_cap(self):
        tl = m.k_tilt(-1.6786)
        self.assertAlmostEqual(tl, -0.41965, places=6)
        self.assertAlmostEqual(m.tilt_prob(0.94, "YES", tl), 0.9115, places=4)
        self.assertAlmostEqual(m.tilt_prob(0.95, "NO", tl), 0.9666, places=4)
        self.assertEqual(m.k_tilt(-3.0), -0.5)
        self.assertEqual(m.k_tilt(9.0), 0.5)
        self.assertEqual(m.k_tilt(None), 0)
        self.assertEqual(m.tilt_prob(0.94, "YES", 0), 0.94)
        self.assertIsNone(m.tilt_prob(None, "YES", 0.3))

    def test_leg_class(self):
        self.assertEqual(m.leg_class("YES", 0.9), "YES_FLOOR")
        self.assertEqual(m.leg_class("NO", 0.95), "NO_CEILING")
        self.assertEqual(m.leg_class("YES", 0.25), "RIGHT_TAIL_YES")
        self.assertEqual(m.leg_class("NO", 0.6), "OTHER")
        self.assertEqual(m.leg_class("YES", None), "UNRATED")

    def test_grading(self):
        def leg(rung, side, market="K"):
            return dict(market=market, rung=rung, side=side)
        self.assertIs(m.leg_hit(leg(3, "YES"), 5, 18), True)
        self.assertIs(m.leg_hit(leg(6, "YES"), 5, 18), False)
        self.assertIs(m.leg_hit(leg(9, "NO"), 5, 18), True)
        self.assertIs(m.leg_hit(leg(12, "YES", "OUTS"), 5, 11), False)


class ShadowRows(Base):
    def test_floor_risk_tag_and_gate_never_raises(self):
        legs = self.sh[101]["legs"]
        k3, no9, outs12 = legs[0], legs[1], legs[2]
        self.assertEqual((k3["leg_class"], k3["shadow_tag"], k3["would_veto_if_promoted"]), ("YES_FLOOR", "FLOOR_RISK", True))
        self.assertAlmostEqual(k3["p_shadow"], 0.9115, places=4)
        self.assertAlmostEqual(no9["p_shadow"], 0.9666, places=4)
        self.assertEqual(no9["p_gate"], 0.95)                 # a decline never raises a NO ceiling rating
        self.assertEqual((outs12["tilt_lo"], outs12["p_shadow"]), (0, 0.92))   # outs legs carry no tilt
        self.assertIs(outs12["quote_ok"], False)              # 7c wide
        for r in self.shadow:
            for l in r["legs"]:
                self.assertLessEqual(l["p_gate"], l["p_base"])

    def test_ceiling_risk_tag(self):
        no9 = self.sh[104]["legs"][1]
        self.assertEqual((no9["leg_class"], no9["shadow_tag"]), ("NO_CEILING", "CEILING_RISK"))
        self.assertLess(no9["p_shadow"], no9["p_base"])

    def test_prot_check(self):
        self.assertIn("PROT_MISSING_ON_YES_PROP", self.sh[102]["flags"])
        self.assertIs(self.sh[102]["legs"][0]["prot_ok"], False)
        self.assertIs(self.sh[101]["legs"][3]["prot_ok"], True)   # Dabble leg: *PROT does not apply
        self.assertNotIn("PROT_MISSING_ON_YES_PROP", self.sh[101]["flags"])

    def test_late_capture(self):
        self.assertEqual(self.sh[109]["minutes_before_first_pitch"], 30)
        self.assertIs(self.sh[109]["capture_ok"], False)
        self.assertIn("LATE_CAPTURE", self.sh[109]["flags"])
        self.assertIs(self.sh[101]["capture_ok"], True)

    def test_target_without_feature_row(self):
        t = dict(self.targets[0], game_pk=999999)
        r = m.shadow_rows(self.feat, [t])[0]
        self.assertEqual((r["flag"], r["missing_reason"]), ("MISSING", "NO_FEATURE_ROW"))
        self.assertTrue(all(l["tilt_lo"] == 0 and l["p_shadow"] == l["p_base"] for l in r["legs"]))

    def test_grade_fills_result_and_postmortem(self):
        f = self.sh[101]["features"]
        box = {(1013, 101): dict(k=2, outs=9, bf=20, pit=70, va=f["v_base"] - 1.4, v_base=f["v_base"], dr3=f["league_drift"])}
        g = m.grade([self.sh[101]], box)[0]
        self.assertEqual([l["hit"] for l in g["legs"]], [False, True, False, False, False])
        self.assertEqual(g["postmortem"]["floor_miss"], 3)
        self.assertEqual(g["postmortem"]["in_game_velo"], "DOWN_1MPH")
        self.assertEqual(g["result"]["k"], 2)


class StageA(unittest.TestCase):
    PITCHES = [
        dict(gp="1", dt="2026-06-01", pit="10", tb="Top", ab="1", pn="1", pt="FF", rs="95.0", spin="2300"),
        dict(gp="1", dt="2026-06-01", pit="10", tb="Top", ab="1", pn="2", pt="FF", rs="94.0", spin="2280"),
        dict(gp="1", dt="2026-06-01", pit="10", tb="Top", ab="1", pn="3", pt="SL", rs="85.0", spin="2500"),
        dict(gp="1", dt="2026-06-01", pit="10", tb="Top", ab="2", pn="1", pt="FF", rs="", spin=""),
        dict(gp="1", dt="2026-06-01", pit="10", tb="Top", ab="2", pn="2", pt="SL", rs="86.0", spin="2520"),
        dict(gp="1", dt="2026-06-01", pit="11", tb="Top", ab="3", pn="1", pt="FF", rs="97.0", spin="2400"),
    ]

    def test_counts_sums_and_starter(self):
        pv = {(r["pitcher"], r["pitch_type"]): r for r in m.pitch_rows_to_pv(self.PITCHES)}
        ff = pv[(10, "FF")]
        self.assertEqual((ff["n"], ff["v_n"], ff["v_sum"], ff["spin_n"], ff["spin_sum"]), (3, 2, 189.0, 2, 4580.0))
        self.assertEqual((ff["f_n"], ff["f_sum"], ff["l_sum"]), (1, 95.0, 94.0))
        self.assertEqual((ff["first_idx"], ff["last_idx"], ff["n_pitches_game"]), (1, 4, 5))
        self.assertTrue(ff["is_starter"])
        self.assertFalse(pv[(11, "FF")]["is_starter"])
        self.assertEqual((pv[(10, "SL")]["v_sum"], pv[(10, "SL")]["first_idx"]), (171.0, 3))

    def test_start_rows_keep_fastballs_only(self):
        rows = m.pv_to_start_rows(m.pitch_rows_to_pv(self.PITCHES))
        self.assertEqual(len(rows), 1)
        self.assertEqual(list(rows[0]["types"]), ["FF"])
        self.assertEqual((rows[0]["types"]["FF"]["v"], rows[0]["types"]["FF"]["spin"]), (94.5, 2290.0))
        self.assertIsNone(rows[0]["types"]["FF"]["f"])       # under 8 pitches a side: no fade reading

    def test_pooled_adapter_min_pitches(self):
        starts = [dict(g=1, p=10, d="2026-06-01"), dict(g=2, p=10, d="2026-06-06"), dict(g=3, p=10, d="2026-06-11")]
        pg = [dict(game_pk=1, pitcher=10, velo_fb=94.2, pitches=88), dict(game_pk=2, pitcher=10, velo_fb=95.0, pitches=22)]
        rows = m.pooled_to_start_rows(starts, pg)
        self.assertEqual([r["types"]["FB"]["v"] for r in rows], [94.2, None, None])
        self.assertEqual({r["src"] for r in rows}, {"pooled"})


class Hardening(unittest.TestCase):
    """CLA-307 additions: inputs outside the CLA-259 fixture that the jq stages tolerate."""

    def test_nsum_is_plain_left_to_right(self):
        xs = [93.2, 93.5, 93.3, 0.1, 0.2, 0.3]
        t = 0
        for x in xs:
            t = t + x
        self.assertEqual(m._nsum(xs), t)
        self.assertEqual(m._nsum([]), 0)

    def test_stage_a_null_pitch_type_sorts_first(self):
        rows = [dict(gp="1", dt="2026-06-01", pit="10", tb="Top", ab="1", pn="1", pt="FF", rs="95.0", spin="2300"),
                dict(gp="1", dt="2026-06-01", pit="10", tb="Top", ab="1", pn="2", pt=None, rs="", spin="")]
        pv = m.pitch_rows_to_pv(rows)
        self.assertEqual([r["pitch_type"] for r in pv], [None, "FF"])
        self.assertEqual((pv[0]["n"], pv[0]["v_n"], pv[0]["v_sum"]), (1, 0, 0))

    def test_stage_b_null_type_entry_is_skipped(self):
        rows = [dict(g=1, p=1, d="2026-06-01", src="pv", types={"FF": dict(n=40, v=95.0), "SI": None}),
                dict(g=2, p=1, d="2026-06-06", src="pv", types={"FF": dict(n=40, v=94.0), "SI": None})]
        out = m.asof_features(rows)
        self.assertEqual([r["n_prev_starts"] for r in out], [0, 1])
        self.assertEqual((out[1]["primary_fb_type"], out[1]["v_last"]), ("FF", 95.0))

    def test_pooled_adapter_null_pitch_count(self):
        rows = m.pooled_to_start_rows([dict(g=1, p=10, d="2026-06-01")],
                                      [dict(game_pk=1, pitcher=10, velo_fb=94.2, pitches=None)])
        self.assertIsNone(rows[0]["types"]["FB"]["v"])


if __name__ == "__main__":
    unittest.main()
