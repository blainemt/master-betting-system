#!/usr/bin/env python3
"""Unit tests for recipe_audit_engine.py (CLA-273).

NOT EXECUTED: the research runner refused Python on 2026-12-27. The goldens under tests/
were produced by the jq stages, which did run. Run from this folder:

    python3 -m unittest test_recipe_audit_engine -v

A failure here means the Python port disagrees with the executed jq reference.
"""
import json
import math
import os
import unittest

import recipe_audit_engine as eng

HERE = os.path.dirname(os.path.abspath(__file__))
FX = os.path.join(HERE, "tests")


def read_jsonl(name):
    rows = []
    with open(os.path.join(FX, name)) as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def same(a, b, path="$"):
    """Recursive equality with a 1e-6 tolerance on numbers. Returns a list of differences."""
    if isinstance(a, bool) or isinstance(b, bool):
        return [] if a is b else ["%s: %r != %r" % (path, a, b)]
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return [] if math.isclose(a, b, rel_tol=0, abs_tol=1e-6) else ["%s: %r != %r" % (path, a, b)]
    if isinstance(a, dict) and isinstance(b, dict):
        diffs = []
        for key in sorted(set(a) | set(b)):
            if key not in a or key not in b:
                diffs.append("%s.%s: missing on one side" % (path, key))
            else:
                diffs.extend(same(a[key], b[key], path + "." + key))
        return diffs
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return ["%s: length %d != %d" % (path, len(a), len(b))]
        diffs = []
        for i, (x, y) in enumerate(zip(a, b)):
            diffs.extend(same(x, y, "%s[%d]" % (path, i)))
        return diffs
    return [] if a == b else ["%s: %r != %r" % (path, a, b)]


class GoldenParity(unittest.TestCase):
    """The port must reproduce every jq golden row: 18 legs, 13 tickets, 4 sets."""

    def test_leg_fixtures_match_jq_goldens(self):
        raw = read_jsonl("fx_legs_in.jsonl")
        gold = read_jsonl("fx_legs_golden.jsonl")
        self.assertEqual(len(raw), 18)
        for x, g in zip(raw, gold):
            self.assertEqual(same(eng.leg_row(x), g), [], msg=x["id"])

    def test_ticket_fixtures_match_jq_goldens(self):
        legs = read_jsonl("fx_tickets_in.jsonl")
        gold = read_jsonl("fx_tickets_golden.jsonl")
        got = eng.ticket_rows(legs)
        self.assertEqual(len(got), 13)
        for a, g in zip(got, gold):
            self.assertEqual(same(a, g), [], msg=g["ticket_id"])

    def test_set_fixtures_match_jq_goldens(self):
        raw = read_jsonl("fx_set_in.jsonl")
        legs = [eng.leg_row(x) for x in raw]
        self.assertEqual(same(legs, read_jsonl("fx_set_legs.jsonl")), [])
        got = eng.sixteen_sets(legs, read_jsonl("fx_set_cfgs.jsonl"))
        gold = read_jsonl("fx_set_golden.jsonl")
        self.assertEqual(len(got), 4)
        for a, g in zip(got, gold):
            self.assertEqual(same(a, g), [], msg=g["cfg_id"])


class LegExamples(unittest.TestCase):
    def setUp(self):
        self.rows = {x["id"]: eng.leg_row(x) for x in read_jsonl("fx_legs_in.jsonl")}

    def test_tight_mid_is_the_anchor(self):
        r = self.rows["L01"]
        self.assertEqual((r["anchor_src"], r["p_leg"]), ("mid", 0.94))
        self.assertFalse(r["flag_over_anchor_5pp"] or r["flag_97_unanchored"])

    def test_model_far_above_mid_is_flagged_and_not_used(self):
        r = self.rows["L02"]          # cal_p 0.985 against a 0.93 mid
        self.assertTrue(r["flag_over_anchor_5pp"] and r["flag_97_unanchored"])
        self.assertEqual(r["p_leg"], 0.93)
        self.assertEqual(r["p_sharp97"], 0.999)   # computed for audit only, never used

    def test_wide_quote_falls_back_to_capped_model(self):
        r = self.rows["L03"]          # 10c wide, no table
        self.assertEqual((r["anchor_src"], r["p_leg_src"], r["p_leg"]), ("none", "model_cap95", 0.95))
        self.assertTrue(r["flag_97_unanchored"])

    def test_table_and_ledger_fallbacks(self):
        self.assertEqual(self.rows["L04"]["anchor_src"], "table")
        self.assertEqual((self.rows["L11"]["anchor_src"], self.rows["L11"]["p_anchor"]), ("ask_px", 0.93))

    def test_protected_leg_uses_standard_twin_mid(self):
        r = self.rows["L05"]          # *PROT ask 0.97, standard twin 0.95 / 0.93
        self.assertEqual((r["anchor_src"], r["p_anchor"], r["prot_route"]), ("twin_mid", 0.94, "IS_PROT"))
        self.assertEqual(self.rows["L06"]["anchor_src"], "prot_mid")

    def test_prot_is_mandatory_on_yes_player_props(self):
        r = self.rows["L07"]          # standard NBA YES prop: route to the *PROT twin
        self.assertEqual(r["prot_route"], "ROUTE_PROT_TWIN")
        self.assertEqual(r["kalshi_ticker"], "KXNBAPTSPROT-26DEC27DENLAC-LACKLEONARD2-10")
        nhl = self.rows["L08"]        # NHL has no protected twin: not allowed on Kalshi
        self.assertEqual((nhl["prot_route"], nhl["kalshi_ok"]), ("NO_PROT_TWIN", False))

    def test_scope_is_six_core_sports(self):
        self.assertFalse(self.rows["L09"]["scope_ok"])
        self.assertEqual(self.rows["L12"]["sport"], "ncaab")
        self.assertEqual(self.rows["L16"]["sport"], "ncaaf")

    def test_sharpening_guard(self):
        self.assertTrue(self.rows["L10"]["flag_sharpen_violation"])     # p_used 0.999 > 0.975
        self.assertAlmostEqual(eng.sharpen_breakeven(0.9765), 0.98775, places=9)

    def test_bad_quotes_give_no_mid(self):
        self.assertIsNone(eng.mid_of(1.0, 0.98))
        self.assertIsNone(eng.mid_of(0.93, 0.95))
        self.assertIsNone(eng.mid_of(0.95, None))
        self.assertIsNone(eng.mid_of(0.95, 0.85))


class TicketExamples(unittest.TestCase):
    def setUp(self):
        self.t = {r["ticket_id"]: r for r in eng.ticket_rows(read_jsonl("fx_tickets_in.jsonl"))}

    def test_overclaimed_sixteen_leg_ticket_in_dollars(self):
        t = self.t["T02"]             # 16 legs, model 0.985 against a 0.93 mid, $10 stake
        self.assertEqual(t["audit_verdict"], "WARN_OVERCLAIM")
        self.assertAlmostEqual(t["joint_ratio"], 2.5076, places=4)
        self.assertAlmostEqual(t["fair_payout_usd_model"], 12.7356, places=4)
        self.assertAlmostEqual(t["fair_payout_usd_leg"], 31.9354, places=4)

    def test_hard_failures(self):
        self.assertEqual(self.t["T03"]["audit_fail"], ["SHARPEN"])
        self.assertEqual(self.t["T04"]["audit_fail"], ["PROT"])
        self.assertEqual(self.t["T07"]["audit_fail"], ["SCOPE"])

    def test_dabble_slip_must_be_exactly_sixteen_legs(self):
        self.assertEqual(self.t["T05"]["audit_fail"], ["LEGCOUNT"])     # 15 legs
        self.assertEqual(self.t["T06"]["audit_fail"], [])               # 16 legs

    def test_postmortem_tags(self):
        self.assertEqual(self.t["T08"]["postmortem_tag"], "OVERCLAIM")
        self.assertEqual(self.t["T09"]["postmortem_tag"], "WON")
        self.assertEqual(self.t["T10"]["postmortem_tag"], "AT_PRICE")
        self.assertEqual(self.t["T11"]["postmortem_tag"], "EXCESS_MISS")

    def test_unanchored_leg_still_prices_the_ticket(self):
        t = self.t["T12"]
        self.assertIsNone(t["joint_anchor"])
        self.assertAlmostEqual(t["joint_leg"], 0.893, places=6)


class SetExamples(unittest.TestCase):
    def setUp(self):
        legs = [eng.leg_row(x) for x in read_jsonl("fx_set_in.jsonl")]
        self.s = {r["cfg_id"]: r for r in eng.sixteen_sets(legs, read_jsonl("fx_set_cfgs.jsonl"))}

    def test_kalshi_set_is_one_leg_per_game(self):
        s = self.s["K_nocap"]
        self.assertEqual((s["status"], s["n_legs"], s["max_per_game"]), ("OK", 16, 1))
        self.assertEqual(len(set(l["game"] for l in s["legs"])), 16)

    def test_capped_rung_switches_to_a_different_player(self):
        s = self.s["K_cap_top"]
        self.assertEqual(s["capped_units"], ["GM1|Player 1-0"])
        self.assertEqual(s["cap_action"], "SWITCH_PLAYER")
        gm1 = [l for l in s["legs"] if l["game"] == "GM1"]
        self.assertEqual([l["player"] for l in gm1], ["Player 1-2"])
        self.assertFalse(any(l["player"] == "Player 1-0" for l in s["legs"]))  # no tighter rung either

    def test_dabble_set_is_exactly_sixteen(self):
        s = self.s["D_6games"]
        self.assertEqual((s["status"], s["n_legs"], s["max_per_game"]), ("OK", 16, 3))
        self.assertEqual(len(set(l["player"] for l in s["legs"])), 16)

    def test_short_slate_never_yields_a_kalshi_set(self):
        s = self.s["K_10games"]
        self.assertEqual((s["status"], s["slip_ok"], s["n_legs"]), ("INSUFFICIENT_GAMES", False, 10))


if __name__ == "__main__":
    unittest.main()
