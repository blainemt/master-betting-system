#!/usr/bin/env python3
"""Parity and unit tests for sharp_recipes.py (CLA-284).

Every expected file under fixtures/ was produced by the jq programs in stages/
(the code that actually ran in the CLA-284 runner). These tests assert that the
Python port reproduces them.

Run:  python3 -m unittest /workspace/master-betting/research/claude_architect/reports/CLA-284_scripts/test_sharp_recipes.py
"""
import json
import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import sharp_recipes as sr  # noqa: E402

FX = os.path.join(HERE, "fixtures")
TOL = 1e-9


def load(name):
    with open(os.path.join(FX, name)) as f:
        return [json.loads(x) for x in f if x.strip()]


def same(a, b, path="$"):
    """Recursive equality with float tolerance; returns None or a difference message."""
    if isinstance(a, bool) or isinstance(b, bool):
        return None if a is b or a == b else "%s: %r != %r" % (path, a, b)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return None if math.isclose(a, b, rel_tol=0, abs_tol=TOL) else "%s: %r != %r" % (path, a, b)
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            return "%s: keys %s vs %s" % (path, sorted(set(a) ^ set(b)), "")
        for k in a:
            m = same(a[k], b[k], path + "." + k)
            if m:
                return m
        return None
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return "%s: len %d != %d" % (path, len(a), len(b))
        for i, (x, y) in enumerate(zip(a, b)):
            m = same(x, y, "%s[%d]" % (path, i))
            if m:
                return m
        return None
    return None if a == b else "%s: %r != %r" % (path, a, b)


class StageAParity(unittest.TestCase):
    def test_book_row_fair_matches_jq(self):
        rows, exp = load("fx_book_rows.jsonl"), load("fx_book_fair_expected.jsonl")
        self.assertEqual(len(rows), 12)
        self.assertEqual(len(rows), len(exp))
        for r, e in zip(rows, exp):
            got = sr.book_row_fair(r, r.get("sp", "nba"))
            self.assertIsNone(same(got, e), r.get("player"))

    def test_accented_and_suffix_codes(self):
        self.assertEqual(sr.name_codes("Alexis Lafrenière"), {"ALAFRENIERE"})
        self.assertEqual(sr.name_codes("Tim Stützle"), {"TSTUTZLE"})
        self.assertEqual(sr.name_codes("Michael Porter Jr."), {"MPORTER", "MPORTERJR"})
        self.assertEqual(sr.name_codes("Trey Murphy III"), {"TMURPHY", "TMURPHYIII"})
        self.assertEqual(sr.name_codes("Nemanja"), set())


class StageBParity(unittest.TestCase):
    def test_kalshi_codes_match_jq(self):
        for r in load("fx_kalshi_codes.jsonl"):
            self.assertEqual(sr.kalshi_player_code(r["ticker"]), r["code"], r["ticker"])

    def test_old_prefix_order_defect(self):
        # The first draft tried prefix length 4 first and returned "SIMONS".
        self.assertEqual(sr.kalshi_player_code("KXNBA3PT-26DEC04PHIATL-PHIASIMONS5-1:yes"), "ASIMONS")
        self.assertEqual(sr.kalshi_player_code("KXNHLPTS-26DEC03MINLA-LAAKEMPE9-2:no"), "AKEMPE")

    def test_join_book_matches_jq(self):
        legs, fair, exp = load("fx_join_legs.jsonl"), load("fx_join_fair.jsonl"), load("fx_join_expected.jsonl")
        got = list(sr.join_book(legs, fair))
        self.assertEqual(len(got), len(exp))
        for g, e in zip(got, exp):
            self.assertIsNone(same(g, e), e["l"])
        self.assertTrue(any(e["amb"] for e in exp))          # Thompson / Miller collisions

    def test_joined_to_leg_input_reproduces_fixture_inputs(self):
        joined = {r["l"]: r for r in load("fx_join_expected.jsonl")}
        drop = ("fx_id", "y", "d", "c", "amb", "rung_at_cap")
        n = 0
        for fx in load("fx_legs.jsonl"):
            if not fx["fx_id"].startswith("L"):
                continue
            j = joined[fx["leg_id"]]
            got = sr.joined_to_leg_input(j, kind=fx["book_kind"] or "close",
                                         amin=fx["min_ask_since_first"])
            want = {k: v for k, v in fx.items() if k not in drop}
            self.assertIsNone(same(got, want), fx["fx_id"])
            n += 1
        self.assertEqual(n, 26)


class LegRowParity(unittest.TestCase):
    def test_leg_row_matches_jq(self):
        legs, exp = load("fx_legs.jsonl"), load("fx_legs_expected.jsonl")
        self.assertEqual(len(legs), 35)
        for x, e in zip(legs, exp):
            self.assertEqual(x["fx_id"], e["fx_id"])
            self.assertIsNone(same(sr.leg_row(x), e["out"]), x["fx_id"])

    def test_look_ahead_book_is_flagged(self):
        e = {r["fx_id"]: r["out"] for r in load("fx_legs_expected.jsonl")}
        self.assertIn("BOOK_AFTER_QUOTE", e["L0"]["flags"])
        self.assertFalse(e["L0"]["book_scorable"])
        self.assertIsNone(e["S4"])                           # soccer is out of scope
        self.assertEqual(e["S6"]["sport"], "ncaab")          # cbb alias


class AuditParity(unittest.TestCase):
    def test_tickets_and_slips_match_jq(self):
        exp = load("fx_audits_expected.jsonl")
        items = load("fx_tickets.jsonl") + load("fx_slips.jsonl")
        self.assertEqual(len(items), len(exp))
        for it, e in zip(items, exp):
            got = sr.ticket_audit(it) if "ticket_id" in it else sr.slip_audit(it)
            self.assertIsNone(same(got, e), it.get("ticket_id") or it.get("slip_id"))

    def test_violation_labels(self):
        v = {(r.get("ticket_id") or r.get("slip_id")): r["standing_rule_violations"]
             for r in load("fx_audits_expected.jsonl")}
        self.assertEqual(v["T1_prot_off"], ["PROTECTED_PICKS_OFF"])
        self.assertEqual(v["T3_ncaab_leg"], ["NCAAB_LEG_ON_KALSHI_TICKET"])
        self.assertEqual(v["T4_soccer_leg"], ["NON_CORE_SPORT_LEG"])
        self.assertEqual(v["T5_clean_4leg"], [])
        self.assertEqual(v["SL15"], ["NOT_EXACTLY_16_LEGS"])
        self.assertEqual(v["SL16"], [])
        self.assertEqual(v["SL16_tennis"], ["NON_CORE_SPORT_LEG"])


class HandCases(unittest.TestCase):
    def test_devig_two_way_even(self):
        self.assertAlmostEqual(sr.devig_two_way(-110, -110), 0.5, places=12)

    def test_one_sided_shift(self):
        p = sr.devig_one_sided(0.5)
        self.assertLess(p, 0.5)
        # a 50/50 market with 7% overround posts 0.535 per side; the shift maps it back
        self.assertAlmostEqual(sr.devig_one_sided(0.535), 0.5, places=12)

    def test_rest_price(self):
        self.assertEqual(sr.rest_price(0.95, 0.92), 0.93)
        self.assertEqual(sr.rest_price(0.93, 0.92), 0.92)    # +1c would touch the ask
        self.assertIsNone(sr.rest_price(0.95, 0))
        self.assertIsNone(sr.rest_price(None, 0.9))

    def test_entry_band_edges(self):
        self.assertEqual(sr.entry_band(0.2999), "00-30")
        self.assertEqual(sr.entry_band(0.30), "30-50")
        self.assertEqual(sr.entry_band(0.50), "50-70")
        self.assertEqual(sr.entry_band(0.70), "70-90")
        self.assertEqual(sr.entry_band(0.90), "90-95")
        self.assertEqual(sr.entry_band(0.95), "95+")
        self.assertIsNone(sr.entry_band(None))

    def test_stake_concentration(self):
        self.assertAlmostEqual(sr.stake_concentration([10] + [1] * 19), 10 / 29, places=12)
        self.assertIsNone(sr.stake_concentration([0, None]))

    def test_jq_rounding(self):
        self.assertEqual(sr._r(0.125, 2), 0.13)              # built-in round gives 0.12
        self.assertEqual(sr._r(-2.5, 0), -3.0)

    def test_book_as_of(self):
        leg = {"leg_id": "X", "sport": "nba", "ask": 0.9, "bid": 0.89}
        y = sr.book_as_of(leg, {"p": 0.93, "snap": 1000, "nb": 5}, 400, "close")
        r = sr.leg_row(y)
        self.assertIn("BOOK_AFTER_QUOTE", r["flags"])
        y = sr.book_as_of(leg, {"p": 0.93, "snap": 1000, "nb": 5}, 1600, "close")
        r = sr.leg_row(y)
        self.assertTrue(r["book_scorable"])
        self.assertEqual(r["book_age_min"], 10.0)


if __name__ == "__main__":
    unittest.main()
