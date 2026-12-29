"""Unit tests for cla703_booster_count_v22.py.

NOT EXECUTED IN THIS RUNNER (python3 needed approval on 2026-12-28). The
expected files were produced by the jq stages that did run; see README.md.

Run on a box that allows Python:
    python3 -m unittest research/claude_architect/reports/CLA-703_scripts/test_cla703_v22.py
"""

import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import cla703_booster_count_v22 as m  # noqa: E402

TOL = 1e-9


def _jsonl(name):
    with open(os.path.join(HERE, name)) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _json(name):
    with open(os.path.join(HERE, name)) as fh:
        return json.load(fh)


def same(a, b, path="$"):
    """Recursive equality; numbers within TOL, bools never equal to numbers."""
    if isinstance(a, bool) or isinstance(b, bool):
        if a is not b:
            raise AssertionError("%s: %r != %r" % (path, a, b))
        return
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if abs(float(a) - float(b)) > TOL:
            raise AssertionError("%s: %r != %r" % (path, a, b))
        return
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            raise AssertionError("%s: keys differ %s" % (path, sorted(set(a) ^ set(b))))
        for k in a:
            same(a[k], b[k], path + "." + k)
        return
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            raise AssertionError("%s: lengths %d != %d" % (path, len(a), len(b)))
        for i, (x, y) in enumerate(zip(a, b)):
            same(x, y, "%s[%d]" % (path, i))
        return
    if a != b:
        raise AssertionError("%s: %r != %r" % (path, a, b))


class LegFeatures(unittest.TestCase):
    def test_fixtures_match_jq(self):
        rows = _jsonl("fixtures_legs.jsonl")
        exp = _jsonl("expected_leg_features.jsonl")
        self.assertEqual(len(rows), len(exp))
        for r, e in zip(rows, exp):
            with self.subTest(fx=r["fx"]):
                same(m.leg_features(r), e)

    def _by_fx(self):
        return {e["fx"]: e for e in _jsonl("expected_leg_features.jsonl")}

    def test_standing_rules_on_kalshi(self):
        e = self._by_fx()
        self.assertEqual(e["f01_ncaab_on_kalshi"]["decision"], "BLOCK")
        self.assertEqual(e["f02_cbb_label_on_kalshi"]["kalshi_block"], ["NCAAB"])
        self.assertIn("NCAAB", e["f03_kxncaamb_ticker_odd_label"]["kalshi_block"])
        self.assertEqual(e["f04_unprot_nba_yes_prop_kalshi"]["kalshi_block"], ["UNPROT_YES_PROP"])
        self.assertEqual(e["f05_prot_yes_095_kalshi"]["kalshi_block"], ["PROT_FLOOR_96"])
        self.assertEqual(e["f06_prot_yes_097_kalshi"]["decision"], "KEEP")
        self.assertEqual(e["f07_player_no_kalshi"]["kalshi_block"], ["PLAYER_NO_CEILING"])
        self.assertEqual(e["f13_soccer_kalshi"]["decision"], "BLOCK")
        self.assertEqual(e["f14_soccer_dabble"]["decision"], "BLOCK")
        self.assertEqual(e["f26_prot_yes_exact_096"]["decision"], "KEEP")
        self.assertEqual(e["f27_venue_missing_ncaab"]["decision"], "BLOCK")

    def test_freshness_and_shadow_tags(self):
        e = self._by_fx()
        for fx in ("f09_stale_age_120", "f10_width_6", "f11_missing_now_mid"):
            self.assertEqual(e[fx]["decision"], "REQUOTE")
            self.assertIsNone(e[fx]["p_fresh"])
        self.assertEqual(e["f11_missing_now_mid"]["requote_status"], "MISSING")
        self.assertEqual(e["f29_booster_exact_085_age_60"]["requote_status"], "FRESH")
        self.assertEqual(e["f15_ncaab_dn2_dabble"]["decision"], "DROP_SHADOW_DN2")
        self.assertEqual(e["f16_ncaab_dn2_exact_2c"]["decision"], "DROP_SHADOW_DN2")
        self.assertEqual(e["f25_ncaab_dn2_wide_first"]["decision"], "KEEP")
        self.assertIn("NCAAB_TOP_TAIL", e["f17_ncaab_top_tail_dabble"]["tags"])
        self.assertEqual(e["f18_nhl_no_over_9_5_kalshi"]["decision"], "KEEP")
        self.assertEqual(e["f19_floor_090_below"]["decision"], "DROP_BAND")
        self.assertEqual(e["f20_floor_090_above"]["decision"], "KEEP")
        self.assertEqual(e["f22_booster_above_097"]["decision"], "DROP_BAND")
        self.assertEqual(e["f28_booster_exact_097"]["decision"], "KEEP")

    def test_idempotent_on_replay(self):
        path = os.path.join(HERE, "replay_dec26_leg_features.jsonl")
        if not os.path.exists(path):
            self.skipTest("replay file absent")
        for row in _jsonl("replay_dec26_leg_features.jsonl"):
            same(m.leg_features(row), row)


class TicketCount(unittest.TestCase):
    def test_fixtures_match_jq(self):
        fx = _json("fixtures_tickets.json")
        exp = _jsonl("expected_tickets.jsonl")
        self.assertEqual(len(fx), len(exp))
        for t, e in zip(fx, exp):
            with self.subTest(tx=t["tx"]):
                obj = dict(t, legs=[m.leg_features(x) for x in t["legs"]])
                got = dict({"tx": t["tx"]}, **m.ticket_count(obj))
                same(got, e)

    def test_protected_picks_required(self):
        out = m.ticket_count({"ticket_meta": {"protected_picks": None}, "legs": []})
        self.assertEqual(out["error"], "PROTECTED_PICKS_REQUIRED")


class Dabble16(unittest.TestCase):
    def test_fixtures_match_jq(self):
        fx = _json("fixtures_dabble.json")
        exp = _jsonl("expected_dabble.jsonl")
        for d, e in zip(fx, exp):
            with self.subTest(dx=d["dx"]):
                obj = dict(d, legs=[m.leg_features(x) for x in d["legs"]])
                got = dict({"dx": d["dx"]}, **m.dabble16(obj))
                same(got, e)

    def test_exactly_sixteen_or_nothing(self):
        for e in _jsonl("expected_dabble.jsonl"):
            self.assertIn(len(e["legs"]), (0, 16))
            if e["status"] == "OK":
                self.assertEqual(len(set(e["legs"])), 16)

    def test_replay_slip(self):
        path = os.path.join(HERE, "replay_dec26_dabble16.json")
        if not os.path.exists(path):
            self.skipTest("replay slip absent")
        rows = _jsonl("replay_dec26_leg_features.jsonl")
        exp = _json("replay_dec26_dabble16.json")
        got = m.dabble16({"ticket_meta": exp["ticket_meta"], "legs": rows})
        same(got, exp)


if __name__ == "__main__":
    unittest.main()
