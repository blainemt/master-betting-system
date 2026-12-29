#!/usr/bin/env python3
"""Tests for pa_cushion_rules.py (CLA-325).

STATUS: NOT EXECUTED IN THIS RUNNER. Python is refused for Claude Architect
parallel workers. The expected files under tests/ were produced by running the
jq stages inline (stage_a_class_tag_fixed.jq, stage_b1_leg_rows.jq,
stage_b_ticket_audit.jq); this file asserts that the Python port reproduces them.

Run from this folder:  python3 -m unittest test_pa_cushion_rules -v
"""

import json
import os
import unittest

import pa_cushion_rules as pa

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "tests")
TOL = 1e-9


def _load_json(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def deep_diff(a, b, path="$"):
    """Return a list of differences; numbers compare within TOL, key order is ignored."""
    if _is_num(a) and _is_num(b):
        return [] if abs(a - b) <= TOL else ["%s: %r != %r" % (path, a, b)]
    if type(a) != type(b):
        return ["%s: type %s != %s (%r vs %r)" % (path, type(a).__name__, type(b).__name__, a, b)]
    if isinstance(a, dict):
        out = []
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append("%s.%s: missing on one side" % (path, k))
            else:
                out.extend(deep_diff(a[k], b[k], "%s.%s" % (path, k)))
        return out
    if isinstance(a, list):
        if len(a) != len(b):
            return ["%s: length %d != %d" % (path, len(a), len(b))]
        out = []
        for i, (x, y) in enumerate(zip(a, b)):
            out.extend(deep_diff(x, y, "%s[%d]" % (path, i)))
        return out
    return [] if a == b else ["%s: %r != %r" % (path, a, b)]


class Helpers(unittest.TestCase):
    def test_c_round_half_away_from_zero(self):
        self.assertEqual(pa.c_round(2.5), 3)
        self.assertEqual(pa.c_round(3.5), 4)
        self.assertEqual(pa.c_round(-2.5), -3)
        self.assertEqual(pa.c_round(2.4999), 2)
        self.assertEqual(pa.c_round(0.0), 0)

    def test_r4_width_boundary(self):
        # raw float difference is 0.04999999999999993; it must read as a 5-cent quote
        self.assertLess(0.94 - 0.89, 0.05)
        self.assertEqual(pa.r4(0.94 - 0.89), 0.05)
        self.assertEqual(pa.r4(0.91 - 0.86), 0.05)
        self.assertEqual(pa.r4(0.90 - 0.86), 0.04)

    def test_jq_add(self):
        self.assertIsNone(pa.jq_add([]))
        self.assertEqual(pa.jq_add([None, 2.5, None, 2.5]), 5.0)

    def test_name_key(self):
        self.assertEqual(pa.name_key("Nikola Jokić"), "nikolajokic")
        self.assertEqual(pa.name_key("Nikola Jokic"), "nikolajokic")
        self.assertEqual(pa.name_key("Darius Acuff Jr."), "dariusacuffjr")
        self.assertEqual(pa.name_key("Karl-Anthony Towns"), "karlanthonytowns")
        # an accent outside the five handled ones is dropped, exactly as in the jq
        self.assertEqual(pa.name_key("Luka Dončić"), "lukadoncic")
        self.assertEqual(pa.name_key("Josè"), "jos")

    def test_slate_date(self):
        self.assertEqual(pa.slate_date("26DEC27"), "2026-12-27")
        self.assertEqual(pa.slate_date("27JAN05"), "2027-01-05")


class ClassBoundaries(unittest.TestCase):
    def f(self, m20, n20=20):
        return {"m20": m20, "n20": n20}

    def test_rung2(self):
        self.assertEqual(pa.cushion_class("yes", 2, self.f(5.0)), "CORE")
        self.assertEqual(pa.cushion_class("yes", 2, self.f(4.999)), "THIN")
        self.assertEqual(pa.cushion_class("yes", 2, self.f(4.0)), "THIN")
        self.assertEqual(pa.cushion_class("yes", 2, self.f(3.999)), "BARE")

    def test_rung4(self):
        self.assertEqual(pa.cushion_class("yes", 4, self.f(7.5)), "CORE")
        self.assertEqual(pa.cushion_class("yes", 4, self.f(7.49)), "THIN")
        self.assertEqual(pa.cushion_class("yes", 4, self.f(6.0)), "THIN")
        self.assertEqual(pa.cushion_class("yes", 4, self.f(5.99)), "BARE")

    def test_rung6_and_up(self):
        self.assertEqual(pa.cushion_class("yes", 6, self.f(9.0)), "THIN")
        self.assertEqual(pa.cushion_class("yes", 6, self.f(8.99)), "BARE")
        self.assertEqual(pa.cushion_class("yes", 6, self.f(14.0)), "THIN")  # no CORE class at 6+
        self.assertEqual(pa.cushion_class("yes", 8, self.f(12.0)), "BARE")
        self.assertEqual(pa.cushion_class("yes", 10, self.f(12.0)), "BARE")

    def test_float_rung(self):
        self.assertEqual(pa.cushion_class("yes", 2.0, self.f(6.0)), "CORE")
        self.assertEqual(pa.CLASS_RATE_REF.get(("CORE", 2.0)), 0.974)

    def test_unverified(self):
        self.assertEqual(pa.cushion_class("yes", 2, None), "UNVERIFIED")
        self.assertEqual(pa.cushion_class("yes", 2, {"m20": None, "n20": None}), "UNVERIFIED")
        self.assertEqual(pa.cushion_class("yes", 2, self.f(6.0, 7)), "UNVERIFIED")
        self.assertEqual(pa.cushion_class("yes", 2, self.f(6.0, 8)), "CORE")
        self.assertEqual(pa.cushion_class("yes", 2, {"m20": 6.0, "n20": None}), "UNVERIFIED")

    def test_no_side_is_checked_first(self):
        self.assertEqual(pa.cushion_class("no", 10, self.f(6.0)), "NO_CEILING")
        self.assertEqual(pa.cushion_class("no", 10, None), "NO_CEILING")
        self.assertEqual(pa.cushion_class("no", 10, self.f(6.0, 3)), "NO_CEILING")


class LegTags(unittest.TestCase):
    def test_each_tag(self):
        self.assertEqual(pa.leg_tags("no", True, 0.95, "NO_CEILING", 0, 30, 0.02), ["PA_NO_CEILING"])
        self.assertIn("PA_NOT_PROT", pa.leg_tags("yes", False, 0.97, "CORE", 0, 30, 0.02))
        self.assertNotIn("PA_NOT_PROT", pa.leg_tags("no", False, 0.97, "NO_CEILING", 0, 30, 0.02))
        self.assertIn("PA_PRICE_CUSHION_CONFLICT", pa.leg_tags("yes", True, 0.90, "BARE", 0, 30, 0.02))
        self.assertNotIn("PA_PRICE_CUSHION_CONFLICT", pa.leg_tags("yes", True, 0.89, "BARE", 0, 30, 0.02))
        self.assertNotIn("PA_PRICE_CUSHION_CONFLICT", pa.leg_tags("yes", True, 0.95, "THIN", 0, 30, 0.02))
        self.assertIn("PA_MARKET_DISCOUNT", pa.leg_tags("yes", True, 0.89, "CORE", 0, 30, 0.02))
        self.assertNotIn("PA_MARKET_DISCOUNT", pa.leg_tags("yes", True, 0.90, "CORE", 0, 30, 0.02))
        self.assertIn("PA_STALE_STATE", pa.leg_tags("yes", True, 0.97, "CORE", 1, 30, 0.02))
        self.assertNotIn("PA_STALE_STATE", pa.leg_tags("yes", True, 0.97, "CORE", None, 30, 0.02))
        self.assertIn("PA_LOW_MINUTES", pa.leg_tags("yes", True, 0.97, "CORE", 0, 25.9, 0.02))
        self.assertNotIn("PA_LOW_MINUTES", pa.leg_tags("yes", True, 0.97, "CORE", 0, 26, 0.02))
        self.assertNotIn("PA_LOW_MINUTES", pa.leg_tags("yes", True, 0.97, "CORE", 0, None, 0.02))
        self.assertIn("PA_WIDE_QUOTE", pa.leg_tags("yes", True, 0.97, "CORE", 0, 30, 0.05))
        self.assertNotIn("PA_WIDE_QUOTE", pa.leg_tags("yes", True, 0.97, "CORE", 0, 30, None))
        self.assertIn("PA_UNDER_PROT_FLOOR_96", pa.leg_tags("yes", True, 0.95, "CORE", 0, 30, 0.02))
        self.assertNotIn("PA_UNDER_PROT_FLOOR_96", pa.leg_tags("yes", True, 0.96, "CORE", 0, 30, 0.02))
        self.assertNotIn("PA_UNDER_PROT_FLOOR_96", pa.leg_tags("no", True, 0.91, "NO_CEILING", 0, 30, 0.02))

    def test_null_ask(self):
        self.assertEqual(pa.leg_tags("yes", True, None, "BARE", None, None, None), [])


class FixtureParity(unittest.TestCase):
    """The Python port against the jq outputs on the hand-built fixture."""

    @classmethod
    def setUpClass(cls):
        cls.feats = pa.load_features(pa.read_jsonl(os.path.join(T, "fixture_features.jsonl")))
        cls.legs = pa.read_jsonl(os.path.join(T, "fixture_legs.jsonl"))
        cls.tickets = pa.read_jsonl(os.path.join(T, "fixture_tickets.jsonl"))
        cls.tagged = pa.tag_legs(cls.legs, cls.feats)
        cls.rows = pa.build_rule_rows(cls.tagged)
        cls.audit = pa.audit(cls.rows, cls.tickets)

    def test_stage_a(self):
        exp = pa.read_jsonl(os.path.join(T, "expected_tagged.jsonl"))
        self.assertEqual(deep_diff(self.tagged, exp), [])

    def test_stage_a_differs_from_first_run_order_on_one_leg(self):
        old = pa.read_jsonl(os.path.join(T, "expected_tagged_verbatim_order.jsonl"))
        diff = [(a["pl"], a["cls"], b["cls"]) for a, b in zip(self.tagged, old) if a["cls"] != b["cls"]]
        self.assertEqual(diff, [("Gil Null", "NO_CEILING", "UNVERIFIED")])

    def test_stage_b1(self):
        exp = pa.read_jsonl(os.path.join(T, "expected_shadow_rules.jsonl"))
        self.assertEqual(deep_diff(self.rows, exp), [])

    def test_stage_b2(self):
        exp = _load_json(os.path.join(T, "expected_audit.json"))
        self.assertEqual(deep_diff(self.audit, exp), [])

    def test_every_class_and_tag_is_covered(self):
        self.assertEqual(set(r["cushion_class"] for r in self.rows), set(pa.CLASSES))
        self.assertEqual(set(t for r in self.rows for t in r["tags"]), set(pa.LEG_TAGS))
        self.assertEqual(set(t for k in self.audit["tickets"] for t in k["tags"]), set(pa.TICKET_TAGS))

    def test_ticket_tags(self):
        by = {k["tag"]: k["tags"] for k in self.audit["tickets"]}
        self.assertEqual(by["FX_T1"], ["PA_E2_WEAK_CAP", "PA_E3_TEAM_CAP"])
        self.assertEqual(by["FX_T2"], ["PA_V5_NESTED_RUNG", "PA_V4_BAND"])
        self.assertEqual(by["FX_T3"], [])
        self.assertEqual(by["FX_T4"], [])

    def test_day_cap_both_forms(self):
        by = {(p["player_token"], p["side"]): p for p in self.audit["players"]}
        # CORE-only player: tagged above half, not at exactly half
        self.assertEqual(by[("AAAACORE1", "yes")]["tags"], [pa.PLAYER_TAG])
        self.assertEqual(by[("EEEKHALF10", "yes")]["ticket_share"], 0.5)
        self.assertEqual(by[("EEEKHALF10", "yes")]["tags"], [])
        # any other class: tagged above a quarter of tickets or of dollars
        self.assertEqual(by[("EEEIFOUR11", "yes")]["tags"], [pa.PLAYER_TAG])
        self.assertEqual(by[("AAABTHIN2", "yes")]["ticket_share"], 0.25)
        self.assertEqual(by[("AAABTHIN2", "yes")]["dollar_share"], 0.4)
        self.assertEqual(by[("AAABTHIN2", "yes")]["tags"], [pa.PLAYER_TAG])
        self.assertEqual(by[("FFFHEIGHT9", "yes")]["tags"], [])
        # a player with a CORE leg and a THIN leg is capped as THIN
        self.assertEqual(by[("CCCNJOKIC15", "yes")]["worst_class"], "THIN")

    def test_shadow_only(self):
        for r in self.rows:
            self.assertEqual(r["action"], "NONE")
            self.assertFalse(r["promoted"])
            self.assertEqual(r["leg_adjust_pp"], 0)
            self.assertEqual(r["max_stake_change_usd"], 0)

    def test_wide_quote_float_case(self):
        eve = [r for r in self.rows if r["player"] == "Eve Ceiling" and r["side"] == "no"][0]
        self.assertEqual(eve["width"], 0.05)
        self.assertFalse(eve["tight"])
        self.assertIn("PA_WIDE_QUOTE", eve["tags"])


class RealSlateParity(unittest.TestCase):
    """Dec 27 pre-bet leg lists (no outcome fields exist in any of these files)."""

    FEED = os.path.join(HERE, "..", "CLA-230_scripts", "shadow_nba03_20261227.jsonl")
    LEGS = os.path.join(HERE, "d27_ast_legs.jsonl")
    TICKETS = os.path.join(HERE, "d27_tickets.jsonl")

    def setUp(self):
        for p in (self.FEED, self.LEGS, self.TICKETS):
            if not os.path.exists(p):
                self.skipTest("missing " + p)
        feats = pa.load_features(pa.read_jsonl(self.FEED))
        self.tagged = pa.tag_legs(pa.read_jsonl(self.LEGS), feats)
        self.rows = pa.build_rule_rows(self.tagged)
        self.audit = pa.audit(self.rows, pa.read_jsonl(self.TICKETS))

    def test_tagged(self):
        self.assertEqual(deep_diff(self.tagged, pa.read_jsonl(os.path.join(HERE, "d27_tagged.jsonl"))), [])

    def test_rule_rows(self):
        exp = pa.read_jsonl(os.path.join(HERE, "shadow_rules_2026-12-27.jsonl"))
        self.assertEqual(len(self.rows), 202)
        self.assertEqual(deep_diff(self.rows, exp), [])

    def test_audit(self):
        exp = _load_json(os.path.join(HERE, "audit_2026-12-27.json"))
        self.assertEqual(deep_diff(self.audit, exp), [])
        s = self.audit["summary"]
        self.assertEqual(s["slots_by_class"], {"CORE": 72, "THIN": 92, "BARE": 30, "UNVERIFIED": 0, "NO_CEILING": 8})
        self.assertEqual(s["ticket_tag_counts"], {"PA_E2_WEAK_CAP": 6, "PA_V5_NESTED_RUNG": 0, "PA_V4_BAND": 0, "PA_E3_TEAM_CAP": 4})
        self.assertEqual(s["player_day_cap"], 7)


if __name__ == "__main__":
    unittest.main()
