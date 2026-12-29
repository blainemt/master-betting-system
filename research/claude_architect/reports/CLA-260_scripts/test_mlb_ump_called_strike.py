"""Unit tests for mlb_ump_called_strike.py (CLA-260, MLB umpire called-strike tendency).

NEVER EXECUTED in the build session: Python is refused in that runner. The expected files under
tests/ were produced by the jq stage programs (stage_*.jq pasted inline). These tests assert that
the Python port reproduces them: floats to 1e-6, everything else exactly, generated_at_utc ignored.
Run from this folder:  python3 -m unittest test_mlb_ump_called_strike -v
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mlb_ump_called_strike as m  # noqa: E402

T = os.path.join(HERE, "tests")
IGNORE = {"generated_at_utc"}


def load(*parts):
    with open(os.path.join(*parts)) as f:
        return [json.loads(x) for x in f if x.strip()]


def is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


class Base(unittest.TestCase):
    def same(self, got, exp, path="$"):
        if is_num(got) and is_num(exp):
            self.assertLessEqual(abs(got - exp), 1e-6, "%s: %r != %r" % (path, got, exp))
        elif isinstance(exp, dict):
            self.assertIsInstance(got, dict, path)
            self.assertEqual(sorted(k for k in got if k not in IGNORE), sorted(k for k in exp if k not in IGNORE), path)
            for k in exp:
                if k not in IGNORE:
                    self.same(got[k], exp[k], path + "." + k)
        elif isinstance(exp, list):
            self.assertIsInstance(got, list, path)
            self.assertEqual(len(got), len(exp), path)
            for i, (a, b) in enumerate(zip(got, exp)):
                self.same(a, b, "%s[%d]" % (path, i))
        else:
            self.assertEqual(got, exp, path)
            self.assertIs(type(got), type(exp), path)


class TestStageB(Base):
    @classmethod
    def setUpClass(cls):
        cls.fix = load(T, "fixture_b_games.jsonl")
        cls.out = m.stage_b(cls.fix)
        cls.exp = load(T, "expected_b.jsonl")

    def test_shape(self):
        self.assertEqual(len(self.fix), 723)            # 720 games + duplicate pk + null hp_id + null cells
        self.assertEqual(len(self.out), 721)
        self.assertEqual([r["kind"] for r in self.out[:720]], ["g"] * 720)
        self.assertEqual(self.out[-1]["kind"], "state")
        self.assertEqual(len([r for r in self.out[:720] if r["z_pre"] is not None]), 240)
        self.assertEqual(self.out[-1]["games"], {"2025": 360, "2026": 360})

    def test_equals_jq(self):
        self.same(self.out, self.exp)

    def test_centred_and_recovers_planted_bias(self):
        umps = self.out[-1]["umps"]
        self.assertEqual(len(umps), 24)
        self.assertLess(abs(sum(u["idx"] for u in umps.values()) / 24), 0.05)
        by = {}
        for u in umps.values():
            by.setdefault((u["hp_id"] - 9000) % 5 - 2, []).append(u["idx"])
        means = [sum(by[s]) / len(by[s]) for s in (-2, -1, 0, 1, 2)]
        self.assertEqual(means, sorted(means))
        self.assertLess(means[0], -1.5)
        self.assertGreater(means[4], 1.5)

    def test_no_look_ahead_first_game_of_each_umpire(self):
        seen = set()
        for r in self.out[:720]:
            if r["hp_id"] not in seen:
                self.assertEqual((r["n_pre"], r["idx_pre"]), (0, 0))
                seen.add(r["hp_id"])


class TestStageC(Base):
    @classmethod
    def setUpClass(cls):
        cls.out = m.stage_c(load(T, "expected_b.jsonl") + load(T, "fixture_c_assign.jsonl"))
        cls.exp = load(T, "expected_c.jsonl")

    def test_statuses_and_flags(self):
        self.assertEqual([r["game_pk"] for r in self.out], list(range(1, 14)))
        self.assertEqual([r["status"] for r in self.out], [
            "RATED", "RATED", "RATED", "NO_ASSIGNMENT", "ROTATION_GUESS", "LATE_ASSIGNMENT", "STALE_STATE",
            "UNRATED_FEW_GAMES", "RATED", "BACKFILL_ONLY", "RATED", "LATE_ASSIGNMENT", "UNRATED_FEW_GAMES"])
        by = {r["game_pk"]: r for r in self.out}
        self.assertEqual(by[1]["flags"], ["UMP_WIDE"])
        self.assertEqual(by[2]["flags"], ["UMP_TIGHT"])
        self.assertEqual(by[11]["flags"], ["OFFSEASON_CARRY"])
        self.assertEqual(by[9]["idx_src"], "public_seed")
        self.assertAlmostEqual(by[9]["ump_idx_cs_pg"], 1.0, places=6)     # 60 * 1.5 / (60 + 30)
        self.assertEqual(by[13]["ump_seed_n"], 8)
        self.assertEqual(by[7]["state_age_days"], 13)
        self.assertEqual([r["usable_prebet"] for r in self.out], [r["status"] == "RATED" for r in self.out])
        self.assertTrue(all(len(r) == 53 for r in self.out))

    def test_equals_jq(self):
        self.same(self.out, self.exp)


class TestStageD(Base):
    @classmethod
    def setUpClass(cls):
        cls.out = m.stage_d(load(T, "expected_c.jsonl") + load(T, "fixture_d_legs.jsonl"))
        cls.by = {r["leg_key"]: r for r in cls.out}

    def check(self, key, **want):
        for k, v in want.items():
            self.assertEqual(self.by[key][k], v, "%s.%s" % (key, k))

    def test_by_construction(self):
        self.assertEqual(len(self.out), 12)
        self.check("L01", advisory="INFO_UMP_FAVOURS", role="yes_floor", prot_required=True, mech_sign=1)
        self.check("L02", advisory="INFO_UMP_AGAINST", role="no_ceiling", prot_required=False, mech_sign=-1)
        self.check("L03", advisory="INFO_UMP_AGAINST", role="right_tail_yes", prot_required=True)
        self.check("L04", advisory="INFO_UMP_AGAINST", market="pitcher_bb", mech_sign=1, sign_evidence="supported_2024_2026")
        self.check("L05", advisory="INFO_UMP_FAVOURS", role="tail_total_no_over", sign_evidence="failed_mean_shift_check")
        self.check("L06", advisory="NONE", role="dabble_more", prot_required=False)
        self.check("L07", advisory="INFO_UMP_FAVOURS", role="dabble_less")
        self.check("L08", advisory="NONE", mech_sign=0, signed_z=None, sign_evidence="no_mechanism")
        self.check("L09", advisory="NONE", ump_status="NO_ASSIGNMENT", ump_usable_prebet=False)
        self.check("L10", advisory="NONE", ump_status="NO_GAME_ROW", game_flags=[])
        self.check("L11", advisory="NONE", ump_status="LATE_ASSIGNMENT", ump_usable_prebet=False)
        self.check("L12", advisory="INFO_UMP_AGAINST", role="total_over_floor", prot_required=False)
        self.assertAlmostEqual(self.by["L01"]["width"], 0.02, places=6)
        self.assertGreater(self.by["L01"]["p_cand"], self.by["L01"]["p_base"])     # scoring-only field
        self.assertIsNone(self.by["L02"]["p_cand"])
        self.assertTrue(all(len(r) == 47 for r in self.out))

    def test_equals_jq(self):
        path = os.path.join(T, "expected_d.jsonl")
        if not os.path.exists(path):
            self.skipTest("tests/expected_d.jsonl not on disk")
        self.same(self.out, load(path))


class TestStageAReal(Base):
    def test_one_day_parity(self):
        sc = os.path.join(HERE, "..", "CLA-070_scripts", "sc_slim.jsonl")
        um = os.path.join(HERE, "..", "CLA-095_scripts", "ump_games_20250704.jsonl")
        ex = os.path.join(HERE, "games_20250704.jsonl")
        if not all(os.path.exists(p) for p in (sc, um, ex)):
            self.skipTest("one-day Statcast extract not on disk")
        out = m.stage_a(load(sc), load(um))
        self.assertEqual(len(out), 15)
        self.assertEqual(sum(g["takes"] for g in out), 2267)
        self.assertEqual(sum(g["called"] for g in out), 723)
        self.assertEqual(sum(g["bt"] for g in out), 769)
        self.assertEqual(sum(g["bc"] for g in out), 314)
        self.assertTrue(all(g["hp_id"] is not None for g in out))
        self.same(out, load(ex))


class TestInvariants(Base):
    def test_rows_are_inert(self):
        games = m.stage_c(load(T, "expected_b.jsonl") + load(T, "fixture_c_assign.jsonl"))
        legs = m.stage_d(games + load(T, "fixture_d_legs.jsonl"))
        for r in games:
            self.assertIs(r["promoted"], False)
            self.assertEqual((r["weight"], r["p_shift"], r["stake_delta_usd"], r["action"], r["gate_effect"]),
                             (0, 0, 0, "NONE", "none"))
        for r in legs:
            self.assertIs(r["promoted"], False)
            self.assertEqual((r["coef"], r["p_shift"], r["stake_delta_usd"], r["action"], r["gate_effect"]),
                             (0, 0, 0, "NONE", "none"))
            self.assertEqual(r["p_shadow"], r["p_base"])
            player_prop = r["market"].startswith("pitcher_") or r["market"].startswith("batter_")
            if r["platform"] == "kalshi" and r["side"] == "yes" and player_prop:
                self.assertIs(r["prot_required"], True, r["leg_key"])     # *PROT on every Kalshi YES player prop
            else:
                self.assertIs(r["prot_required"], False, r["leg_key"])


class TestHandCases(Base):
    def test_round_half_away_from_zero(self):
        self.assertEqual([m.round_half_away(v) for v in (0.5, 1.5, 2.5, -0.5, -2.5, 1.4, -1.4)], [1, 2, 3, -1, -3, 1, -1])
        self.assertAlmostEqual(m.r6(1.2345674), 1.234567, places=9)
        self.assertAlmostEqual(m.r6(-1.2345676), -1.234568, places=9)
        self.assertEqual(m.r6(3), 3)

    def test_two_games_same_umpire(self):
        g1 = {"kind": "game", "pk": 1, "d": "2031-04-01", "hp_id": 5, "hp": "A B", "bt": 10, "bc": 8, "cells": {"oth|in": [10, 8]}}
        g2 = {"kind": "game", "pk": 2, "d": "2031-04-02", "hp_id": 5, "hp": "A B", "bt": 10, "bc": 6, "cells": {"oth|in": [10, 6]}}
        a, b, st = m.stage_b([g2, g1])                              # input order must not matter
        self.assertAlmostEqual(a["exp"], 7.372, places=6)           # no league history: default 0.7372 per take
        self.assertAlmostEqual(a["csae"], 0.628, places=6)
        self.assertEqual((a["n_pre"], a["idx_pre"]), (0, 0))
        self.assertEqual(b["n_pre"], 1)
        self.assertAlmostEqual(b["idx_pre"], 0.020258, places=6)    # csae_1 / (1 + 30) = 0.628 / 31
        self.assertAlmostEqual(b["exp"], 8.0, places=6)             # league rate 8/10 from day 1 only
        self.assertIsNone(b["z_pre"])
        self.assertAlmostEqual(st["umps"]["5"]["idx"], (0.628 - 2.0) / 32, places=6)
        self.assertEqual(st["state_asof"], "2031-04-02")

    def test_count_class_and_band(self):
        base = {"gp": "1", "dt": "2031-04-01", "d": "ball", "pz": "2.5", "szt": "3.5", "szb": "1.5", "b": "3", "s": "2", "px": "0.83"}
        self.assertEqual(m.classify_take(base)["cc"], "s2")                       # 3-2 is two-strike, not three-ball
        self.assertEqual(m.classify_take(dict(base, s="1"))["cc"], "b3")
        self.assertEqual(m.classify_take(dict(base, b="1", s="1"))["cc"], "oth")
        self.assertEqual(m.classify_take(dict(base, d="called_strike"))["cs"], 1)
        self.assertIsNone(m.classify_take(dict(base, d="foul")))
        self.assertIsNone(m.classify_take(dict(base, px="")))
        bands = [m.classify_take(dict(base, px=px))["band"] for px in ("0.57", "0.59", "0.83", "-1.07", "1.09")]
        self.assertEqual(bands, ["far", "in", "in", "out", "far"])
        self.assertEqual([m.band_of(d) for d in (-0.2500001, -0.25, 0.0, 0.25, 0.2500001)], ["far", "in", "in", "out", "far"])


if __name__ == "__main__":
    unittest.main()
