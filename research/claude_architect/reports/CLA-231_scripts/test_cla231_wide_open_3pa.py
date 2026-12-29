#!/usr/bin/env python3
"""Unit tests for cla231_wide_open_3pa.py.

NEVER EXECUTED in the authoring session (python3 was refused). The golden values are
the outputs of the jq programs that did run: tests/expected_{a,b,c,d}.jsonl.

    cd research/claude_architect/reports/CLA-231_scripts
    python3 -m unittest test_cla231_wide_open_3pa -v
"""
import json
import os
import unittest

import cla231_wide_open_3pa as m

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tests")


def jl(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def same(test, got, want, path=""):
    """Deep equality with a 1e-9 tolerance on numbers (bools compared exactly)."""
    if isinstance(want, bool) or isinstance(got, bool):
        test.assertIs(got, want, path)
    elif isinstance(want, (int, float)) and isinstance(got, (int, float)):
        test.assertAlmostEqual(got, want, delta=1e-9, msg=path)
    elif isinstance(want, dict):
        test.assertEqual(sorted(got), sorted(want), path)
        for k in want:
            same(test, got[k], want[k], path + "." + k)
    elif isinstance(want, list):
        test.assertEqual(len(got), len(want), path)
        for i, (g, w) in enumerate(zip(got, want)):
            same(test, g, w, f"{path}[{i}]")
    else:
        test.assertEqual(got, want, path)


class StageA(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(HERE, "fixture_a_summary.json"), encoding="utf-8") as fh:
            self.row = m.stage_a(json.load(fh))
        self.P = {p["id"]: p for p in self.row["P"]}

    def test_matches_jq(self):
        same(self, self.row, jl("expected_a.jsonl")[0])

    def test_pacific_date_and_tip(self):
        self.assertEqual((self.row["date"], self.row["tip"]), ("2026-11-01", 1793579400))

    def test_shot_classes(self):
        a1 = self.P["a1"]
        self.assertEqual([a1[k] for k in ("t3", "m3", "s3", "s3m", "o3", "pu3", "c3")], [4, 2, 3, 1, 2, 1, 1])

    def test_heave_dropped_and_pullup_not_open(self):
        b1 = self.P["b1"]
        self.assertEqual((b1["t3"], b1["o3"], b1["pu3"], b1["tpa"]), (2, 0, 1, 3))

    def test_dnp_and_zero_minutes_excluded(self):
        self.assertNotIn("a3", self.P)
        self.assertNotIn("b2", self.P)

    def test_allowed_mirrors_for(self):
        self.assertEqual(self.row["T"][1]["al"], self.row["T"][0]["f"])

    def test_not_final_returns_none(self):
        with open(os.path.join(HERE, "fixture_a_summary.json"), encoding="utf-8") as fh:
            s = json.load(fh)
        s["header"]["competitions"][0]["status"]["type"]["name"] = "STATUS_IN_PROGRESS"
        self.assertIsNone(m.stage_a(s))


class StageB(unittest.TestCase):
    def setUp(self):
        rows = jl("fixture_b_inputs.jsonl")
        self.games = [r for r in rows if "gid" in r]
        self.sbs = [r for r in rows if "events" in r]
        self.inj = next(r for r in rows if "injuries" in r)
        self.clock = next(r for r in rows if "now" in r)
        self.out = m.stage_b_upcoming(self.games, self.sbs, self.inj, self.clock["now"], self.clock["horizon_s"])
        self.P = {r["id"]: r for r in self.out}

    def test_matches_jq(self):
        want = {r["id"]: r for r in jl("expected_b.jsonl")}
        self.assertEqual(sorted(self.P), sorted(want))
        for k in want:
            same(self, self.P[k], want[k], k)

    def test_future_game_never_read(self):
        a1 = self.P["a1"]
        self.assertEqual((a1["hg"], a1["pm"], a1["pmin"]), (2, 30, 60))

    def test_hand_values(self):
        a1 = self.P["a1"]
        for k, v in (("mu3", 1.9602273), ("wosh", 0.7928571), ("wo36", 4.05), ("t36", 5.1136364),
                     ("o36", 1.2886364), ("das", 0.0151515), ("dat", 0.0238095), ("dash", -0.0013736)):
            self.assertAlmostEqual(a1[k], v, delta=1e-6, msg=k)

    def test_only_slate_game_and_tip_guard(self):
        self.assertEqual({r["gid"] for r in self.out}, {"e1"})
        self.assertTrue(all(r["last_tip"] < r["now"] < r["tip"] for r in self.out))

    def test_coverage_counts_skip_preseason(self):
        self.assertEqual(self.P["a1"]["miss_t"], {"sched": 3, "missing": 1, "last_missing": True})
        self.assertEqual(self.P["a1"]["miss_o"], {"sched": 1, "missing": 0, "last_missing": False})

    def test_injury_join(self):
        self.assertEqual((self.P["a1"]["inj"], self.P["b1"]["inj"]), ("Out", "Not listed"))

    def test_history_rows_are_strictly_prior(self):
        hist = m.stage_b_history(self.games)
        self.assertTrue(all(r["last"] < r["date"] for r in hist))
        self.assertEqual([(r["id"], r["date"], r["hg"]) for r in hist if r["id"] == "a1"][0], ("a1", "2026-11-03", 1))


class StageC(unittest.TestCase):
    def setUp(self):
        rows = jl("fixture_c_inputs.jsonl")
        coef = next(r for r in rows if "w1" in r)
        self.out = m.stage_c([r for r in rows if "slate" in r], coef, [r for r in rows if "ticker" in r])
        self.K = {r["leg_key"]: r for r in self.out}

    def row(self, pid, k, side):
        return self.K[f"NBA|player_threes|{pid}|{k}|{side}"]

    def test_matches_jq(self):
        want = {r["leg_key"]: r for r in jl("expected_c.jsonl")}
        self.assertEqual(sorted(self.K), sorted(want))
        for k in want:
            same(self, self.K[k], want[k], k)

    def test_zero_weight(self):
        self.assertTrue(all(r["p_shift"] == 0 and r["stake_delta_usd"] == 0 and r["action"] == "NONE"
                            and r["promoted"] is False for r in self.out))

    def test_yes_rows_require_protected_series(self):
        for r in self.out:
            self.assertEqual(r["kalshi_series"], "KXNBA3PTPROT" if r["side"] == "yes" else "KXNBA3PT")
            self.assertEqual(r["prot_required"], r["side"] == "yes")

    def test_probabilities(self):
        r = self.row("a1", 1, "yes")
        self.assertAlmostEqual(r["p_base"], 0.909282, delta=1e-4)
        self.assertAlmostEqual(r["p_opp"], 0.917200, delta=1e-4)
        self.assertAlmostEqual(r["p_wo"], 0.920919, delta=1e-4)
        self.assertAlmostEqual(r["p_opp"] + self.row("a1", 1, "no")["p_opp"], 1.0, delta=1e-4)

    def test_price_anchor(self):
        r = self.row("a1", 1, "yes")
        self.assertAlmostEqual(r["p_ref"], 0.915, delta=1e-9)       # min(p_opp, mid)
        self.assertAlmostEqual(r["gap_to_ask"], -0.0128, delta=1e-4)

    def test_wide_quote_and_bp59(self):
        r = self.row("a1", 4, "no")
        self.assertIn("WIDE_QUOTE", r["flags"])
        self.assertIn("BP59_NO_REFUSED", r["flags"])
        self.assertIsNone(r["p_ref"])

    def test_unrated_rows_carry_no_probability(self):
        for r in (self.row("a2", 1, "yes"), self.row("b3", 2, "no")):
            self.assertFalse(r["rated"])
            self.assertIsNone(r["p_opp"])

    def test_injury_out_blocks(self):
        self.assertTrue(all(r["audit_status"] == "BLOCK_INJ_OUT" for r in self.out if r["player_id"] == "b1"))

    def test_consumer_lookups(self):
        idx = m.ShadowIndex(self.out)
        self.assertIs(idx.for_tracker_leg("e1", "Al Able Jr.", 1, "yes"), self.row("a1", 1, "yes"))
        self.assertIs(idx.for_dabble_leg("2026-11-05", "Al Able Jr.", 2.5, "less"), self.row("a1", 3, "no"))
        self.assertIs(idx.for_kalshi_ticker("KXNBA3PTPROT-26NOV05BBBAAA-AAAAABLE1-1", "yes"), self.row("a1", 1, "yes"))
        self.assertIsNone(idx.for_kalshi_ticker("KXNBA3PT-26NOV05BBBAAA-AAAAABLE1-1", "yes"))  # YES needs *PROT
        self.assertIsNone(idx.for_dabble_leg("2026-11-05", "Nobody Here", 1.5, "more"))
        self.assertEqual(m.audit_line(None)["status"], "NO_ROW")
        self.assertEqual(m.audit_line(self.row("a1", 1, "yes"))["stake_delta_usd"], 0)

    def test_swap_is_another_player_never_another_rung(self):
        idx = m.ShadowIndex(self.out)
        capped = self.row("b3", 1, "no")
        alts = idx.swap_candidates(capped["leg_key"])
        self.assertTrue(all(a["player_id"] != "b3" and a["side"] == "no" and a["p_opp"] >= capped["p_opp"] for a in alts))


class StageD(unittest.TestCase):
    def setUp(self):
        self.out = m.stage_d(jl("expected_c.jsonl"), jl("fixture_d_snapshots.jsonl"))

    def test_matches_jq(self):
        want = {r["leg_key"]: r for r in jl("expected_d.jsonl")}
        for r in self.out:
            same(self, r, want[r["leg_key"]], r["leg_key"])

    def test_exact_fields_and_leak_guard(self):
        a1 = [r for r in self.out if r["player_id"] == "a1"]
        self.assertTrue(all(abs(r["wo3a_freq_exact"] - 0.4) < 1e-9 and abs(r["wo3a_per36_exact"] - 2.88) < 1e-9
                            and r["opp_wo3a_allowed_exact"] == 18 and r["is_true_tracking"]
                            and "EXACT_SNAPSHOT_NOT_ASOF" in r["flags"] for r in a1))
        a2 = [r for r in self.out if r["player_id"] == "a2"]
        self.assertTrue(all(r["wo3a_freq_exact"] is None and "EXACT_MISSING" in r["flags"] for r in a2))


class Helpers(unittest.TestCase):
    def test_poisson_tail(self):
        self.assertAlmostEqual(m.pge(2.4, 1), 0.909282, delta=1e-6)
        self.assertAlmostEqual(m.pge(2.4, 2), 0.691559, delta=1e-6)
        self.assertEqual(m.pge(1.0, 0), 1.0)

    def test_name_keys(self):
        self.assertEqual(m.name_key("Al Able Jr."), "alablejr")
        self.assertEqual(m.name_key_folded("Luka Dončić"), "lukadoncic")
        self.assertEqual(m.kalshi_player_code("LaMelo Ball"), "LBALL")
        self.assertEqual(m.kalshi_player_code("Trey Murphy III"), "TMURPHY")
        self.assertEqual(m.kalshi_player_code("Shai Gilgeous-Alexander"), "SGILGEOUSALEXANDER")

    def test_rounding_is_half_away_from_zero(self):
        self.assertEqual(m._r5(0.000005), 0.00001)
        self.assertEqual(m._r5(-0.000005), -0.00001)


if __name__ == "__main__":
    unittest.main()
