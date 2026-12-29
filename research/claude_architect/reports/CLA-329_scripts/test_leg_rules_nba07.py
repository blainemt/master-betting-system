#!/usr/bin/env python3
"""Tests for leg_rules_nba07.py against the jq outputs saved under tests/.

NEVER EXECUTED in the CLA-329 session (python3 was refused). Run with:
    python3 -m unittest test_leg_rules_nba07 -v
from this folder. The expected_* files are jq outputs, so a failure here means
the port differs from the jq prototype of record.
"""
import os
import unittest

import leg_rules_nba07 as lr

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "tests")


def p(name):
    return os.path.join(T, name)


def same(a, b, tol=1e-6, path="$"):
    """Recursive equality; numbers compared to tol, int 5 equals float 5.0."""
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None:
        return (a is b), path
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= tol, path
    if isinstance(a, dict) and isinstance(b, dict):
        if list(a.keys()) != list(b.keys()):
            return False, path + " keys " + repr(list(a.keys())) + " vs " + repr(list(b.keys()))
        for k in a:
            ok, where = same(a[k], b[k], tol, path + "." + k)
            if not ok:
                return False, where
        return True, path
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return False, path + " length %d vs %d" % (len(a), len(b))
        for i, (x, y) in enumerate(zip(a, b)):
            ok, where = same(x, y, tol, path + "[%d]" % i)
            if not ok:
                return False, where
        return True, path
    return a == b, path


class Base(unittest.TestCase):
    def assertSame(self, got, want):
        ok, where = same(got, want)
        self.assertTrue(ok, "differs at " + where)

    @classmethod
    def setUpClass(cls):
        cls.pool = lr.read_json(p("fixture_pool.json"))
        cls.edge = lr.read_json(p("fixture_pool_edge.json"))
        cls.shadow = lr.read_jsonl(p("fixture_shadow.jsonl"))
        cls.state = lr.read_jsonl(p("fixture_state.jsonl"))


class TestRound(unittest.TestCase):
    def test_half_away_from_zero(self):
        self.assertEqual(lr.jq_round(0.5), 1)
        self.assertEqual(lr.jq_round(2.5), 3)
        self.assertEqual(lr.jq_round(-0.5), -1)
        self.assertEqual(lr.jq_round(-77.38), -77)
        self.assertEqual(lr.jq_round(283.33), 283)


class TestS0(Base):
    def test_state_matches_jq(self):
        got = lr.state_from_player_games(lr.read_jsonl(p("fixture_pg.jsonl")))
        self.assertSame(got, lr.read_jsonl(p("expected_state.jsonl")))

    def test_hand_values(self):
        got = {r["id"]: r for r in lr.state_from_player_games(lr.read_jsonl(p("fixture_pg.jsonl")))}
        self.assertEqual(got["9001"]["ps"], None)            # one game: no SD
        self.assertEqual(got["9002"]["nw"], 20)              # 23 games, window of 20
        self.assertAlmostEqual(got["9002"]["pm"], 15.0)      # the three 50s fall outside
        self.assertAlmostEqual(got["9002"]["ps"], 5.13)      # sqrt(500 / 19)
        self.assertAlmostEqual(got["9003"]["ps"], 3.61)      # sqrt(26 / 2)
        self.assertEqual(got["9003"]["ta"], "DDD")           # latest game by date, not file order


class TestS1(Base):
    def test_original_matches_jq(self):
        got = lr.classify_legs(self.pool, self.shadow, self.state, fixed=False)
        self.assertSame(got, lr.read_jsonl(p("expected_legrules.jsonl")))

    def test_fixed_matches_jq(self):
        got = lr.classify_legs(self.pool, self.shadow, self.state, fixed=True)
        self.assertSame(got, lr.read_jsonl(p("expected_legrules_fixed.jsonl")))

    def test_edge_fixed_matches_jq(self):
        got = lr.classify_legs(self.edge, self.shadow, self.state, fixed=True)
        self.assertSame(got, lr.read_jsonl(p("expected_legrules_edge_fixed.jsonl")))

    def test_original_stops_on_zero_sd(self):
        with self.assertRaises(ZeroDivisionError):
            lr.classify_legs(self.edge, self.shadow, self.state, fixed=False)

    def test_hand_checked_cushions(self):
        rows = lr.classify_legs(self.pool, self.shadow, self.state, fixed=True)
        by = {(r["player"], r["k"]): r for r in rows}
        want = {
            ("Al Anchor", 5): (2.83, "ANCHOR"),      # 25.5 / max(6, 9)
            ("Stan Strong", 5): (2.44, "STRONG"),    # 19.5 / 8
            ("Stan Strong", 10): (1.81, "SOLID"),    # 14.5 / 8, rung read from the ticker
            ("Sol Solid", 10): (1.89, "SOLID"),      # 12.5 / 6.6
            ("Ben Bench", 5): (1.79, "THIN"),        # 7.5 / 4.2, no role lock
            ("Ted Thin", 10): (1.42, "THIN"),        # 8.5 / 6
            ("Eve Edge", 10): (1.5, "SOLID"),        # 10.5 / 7 exactly on the cut
            ("Ned Notfloor", 10): (0.75, "NOT_FLOOR"),
            ("Jay Twin", 5): (2.8, "ANCHOR"),        # 23.5 / 8.4, name resolves the shared token
            ("Sam Star", 35): (-0.77, "NO_SIDE"),
        }
        for key, (z, cl) in want.items():
            self.assertAlmostEqual(by[key]["z_cushion"], z, places=6, msg=str(key))
            self.assertEqual(by[key]["class"], cl, msg=str(key))

    def test_dropped_legs_and_controls(self):
        rows = lr.classify_legs(self.pool, self.shadow, self.state, fixed=True)
        self.assertEqual(len(rows), 24)              # live leg and rebound leg dropped
        for r in rows:
            self.assertIs(r["promoted"], False)
            self.assertEqual(r["action"], "NONE")
            self.assertEqual(r["leg_adjust_pp"], 0)
            self.assertEqual(r["max_stake_change_usd"], 0)

    def test_original_token_collision_picks_last_feed_row(self):
        rows = lr.classify_legs(self.pool, self.shadow, self.state, fixed=False)
        twin = [r for r in rows if r["player"] == "Jay Twin"][0]
        self.assertEqual(twin["athlete_id"], "7002")  # the documented defect
        self.assertEqual(twin["class"], "NOT_FLOOR")


class TestS2(Base):
    def test_original_matches_jq_on_tagged_rows(self):
        rows = lr.read_jsonl(p("expected_legrules_tagged.jsonl"))
        self.assertSame(lr.lint_tickets(rows, fixed=False), lr.read_json(p("expected_ticketlint.json")))

    def test_fixed_matches_jq_on_all_rows(self):
        rows = lr.read_jsonl(p("expected_legrules_fixed.jsonl"))
        self.assertSame(lr.lint_tickets(rows, fixed=True), lr.read_json(p("expected_ticketlint_fixed.json")))

    def test_original_rejects_untagged_rows(self):
        with self.assertRaises(ValueError):
            lr.lint_tickets(lr.read_jsonl(p("expected_legrules.jsonl")), fixed=False)

    def test_fixed_empty_input(self):
        out = lr.lint_tickets([], fixed=True)
        self.assertEqual(out["wave_stake_usd"], 0)
        self.assertEqual(out["tickets"], [])
        self.assertEqual(out["untagged_rows"], 0)

    def test_hand_values(self):
        out = lr.lint_tickets(lr.read_jsonl(p("expected_legrules_fixed.jsonl")), fixed=True)
        self.assertAlmostEqual(out["wave_stake_usd"], 8.0)         # 2.5 + 3.5 + 2.0
        t = {x["tag"]: x for x in out["tickets"]}
        self.assertAlmostEqual(t["T1"]["p_all_mid"], 0.712)        # .98 * .96 * .935 * .915 * .885
        self.assertAlmostEqual(t["T3"]["p_all_mid"], 0.762)        # .98 * .845 * .92 (null bid -> ask)
        self.assertAlmostEqual(t["T3"]["p_all_ask"], 0.783)        # .99 * .86 * .92
        self.assertEqual(out["exposure"][0]["leg"], "Al Anchor 5+ yes")
        self.assertAlmostEqual(out["exposure"][0]["share"], 100.0)
        self.assertAlmostEqual(out["exposure"][1]["usd"], 6.0)     # Sol Solid on T1 and T2


if __name__ == "__main__":
    unittest.main()
