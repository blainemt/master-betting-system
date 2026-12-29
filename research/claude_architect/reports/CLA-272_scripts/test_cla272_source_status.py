#!/usr/bin/env python3
"""Parity tests for cla272_source_status.py against the jq stage outputs in tests/.

NOT RUN in the research runner (python3 is refused there). The expected files were
produced by the jq stages pasted inline; this file checks that the Python port gives
the same rows. Run from this folder:  python3 -m unittest test_cla272_source_status.py
"""
import json
import os
import unittest

import cla272_source_status as m

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tests")


def load(name):
    with open(os.path.join(HERE, name)) as fh:
        return [json.loads(x) for x in fh if x.strip()]


def strip_case(rows):
    return [{k: v for k, v in r.items() if k != "case"} for r in rows]


def same(a, b, path=""):
    """Deep equality with floats compared to 1e-9; returns a message or None."""
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None:
        return None if a is b else "%s: %r != %r" % (path, a, b)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return None if abs(a - b) <= 1e-9 else "%s: %r != %r" % (path, a, b)
    if isinstance(a, dict) and isinstance(b, dict):
        if list(a.keys()) != list(b.keys()):
            return "%s: keys %r != %r" % (path, list(a.keys()), list(b.keys()))
        for k in a:
            msg = same(a[k], b[k], path + "." + k)
            if msg:
                return msg
        return None
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return "%s: length %d != %d" % (path, len(a), len(b))
        for i, (x, y) in enumerate(zip(a, b)):
            msg = same(x, y, "%s[%d]" % (path, i))
            if msg:
                return msg
        return None
    return None if a == b else "%s: %r != %r" % (path, a, b)


def status_rows(a2_rows):
    return [x for x in (m.status_row(r) for r in a2_rows) if x is not None]


class Parity(unittest.TestCase):
    def assertSame(self, got, want):
        msg = same(got, want)
        self.assertIsNone(msg, msg)

    def test_a2_rollup_status(self):
        got = m.player_label_rollup(load("fixture_inputs.jsonl"))
        self.assertSame(got, load("fixture_inputs_a2.jsonl"))

    def test_b_status(self):
        got = status_rows(m.player_label_rollup(load("fixture_inputs.jsonl")))
        self.assertSame(got, load("fixture_expected_status.jsonl"))

    def test_b_ticket_legs(self):
        got = status_rows(m.player_label_rollup(load("fixture_ticket_inputs.jsonl")))
        self.assertSame(got, load("fixture_ticket_legs.jsonl"))

    def test_d_tickets(self):
        self.assertSame(m.ticket_rollup(load("fixture_ticket_legs.jsonl")), load("fixture_expected_tickets.jsonl"))

    def test_c_boards(self):
        st = status_rows(m.player_label_rollup(load("fixture_board_inputs.jsonl")))
        self.assertSame(st, load("fixture_board_status.jsonl"))
        self.assertSame(m.sport_board(st) + m.player_board(st), load("fixture_expected_boards.jsonl"))


class Cases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        inputs = load("fixture_inputs.jsonl")
        cls.case_of = {r["leg"]: r["case"] for r in inputs}
        cls.by_case = {}
        for r in status_rows(m.player_label_rollup(inputs)):
            cls.by_case[cls.case_of[r["leg"]]] = r

    def c(self, name):
        return self.by_case[name]

    def test_dropped_and_alias(self):
        self.assertNotIn("soccer_dropped", self.by_case)
        self.assertEqual(self.c("cbb_alias")["sport"], "ncaab")
        self.assertEqual(len(self.by_case), 32)

    def test_unchanged_quote_is_green(self):
        r = self.c("unchanged_watched")
        self.assertEqual((r["status"], r["telemetry"]), ("GREEN", ["QUOTE_UNCHANGED_90M"]))
        self.assertEqual(r["quote_change_age_min"], 105)
        self.assertEqual(r["look_age_min"], 15)

    def test_telemetry_never_changes_status(self):
        for name in ("recent_drop", "first_quote_recent", "wide_quote_px_up", "model_stale_6h", "px_flat_wide"):
            self.assertEqual(self.c(name)["status"], "GREEN", name)
            self.assertTrue(self.c(name)["telemetry"], name)
        self.assertEqual(self.c("recent_drop")["last_change_kind"], "px_dn")
        self.assertEqual(self.c("model_only")["last_change_kind"], "model_only")
        self.assertEqual(self.c("wide_quote_px_up")["last_change_kind"], "px_up")
        self.assertEqual(self.c("px_flat_wide")["last_change_kind"], "px_flat")

    def test_unverified_inputs(self):
        want = {"look_stale_90m": "LOOK_STALE_90M", "sport_not_tracked": "SPORT_NOT_TRACKED",
                "look_over_24h": "SPORT_NOT_TRACKED", "no_tracker_quote": "NO_TRACKER_QUOTE",
                "no_model_p": "NO_MODEL_P", "phase_unknown": "PHASE_UNKNOWN"}
        for name, flag in want.items():
            r = self.c(name)
            self.assertEqual((r["flags"], r["status"], r["audit_check"], r["builder_hint"]),
                             ([flag], "AMBER", "UNVERIFIED", "unverified"), name)

    def test_phase(self):
        r = self.c("live_no_live_p")
        self.assertEqual((r["status"], r["audit_check"], r["builder_hint"]), ("RED", "BLOCK", "exclude"))
        self.assertIsNone(r["p_use"])
        self.assertEqual(r["result"], 0)
        self.assertEqual(r["placed_stake_usd"], 5)
        self.assertEqual(self.c("live_with_live_p")["status"], "GREEN")
        self.assertEqual(self.c("live_with_label")["status"], "GREEN")
        t = self.c("tipping")
        self.assertEqual((t["flags"], t["audit_check"], t["builder_hint"]), (["PHASE_TIPPING"], "FLAG", "ok"))

    def test_player_label_rollup(self):
        for name in ("rollup_clear_old", "rollup_clear_new"):
            self.assertEqual((self.c(name)["inj_label"], self.c(name)["status"]), ("Not listed", "GREEN"), name)
        for name in ("rollup_flag_old", "rollup_flag_new"):
            r = self.c(name)
            self.assertEqual((r["inj_label"], r["void_p"], r["builder_hint"]), ("Questionable", 0.0785, "swap_player"))
        self.assertEqual(self.c("dtd_own_row")["void_p"], 0.2756)
        self.assertEqual(self.c("unknown_listed_label")["void_p"], 0.2756)
        self.assertIsNone(self.c("nhl_no_label")["void_p"])

    def test_own_row_label_without_rollup(self):
        raw = [r for r in load("fixture_inputs.jsonl") if r["case"] == "dtd_own_row"][0]
        r = m.status_row(raw)
        self.assertEqual((r["inj_label"], r["inj_label_src"], r["flags"]), ("Day-To-Day", "own_row", ["VOID_RISK_INJ"]))

    def test_classes_and_prot(self):
        self.assertEqual([self.c(n)["cls"] for n in ("spread", "total", "moneyline", "prot_yes", "recent_drop")],
                         ["spr", "tot", "ml", "floor", "ceil"])
        self.assertTrue(self.c("prot_yes")["prot"] and self.c("prot_yes")["prot_required"])
        self.assertFalse(self.c("sport_not_tracked")["prot"])
        self.assertTrue(self.c("sport_not_tracked")["prot_required"])

    def test_mid_rules(self):
        self.assertEqual((self.c("bid_null")["p_ref"], self.c("bid_null")["width"]), (0.95, None))
        self.assertEqual((self.c("bid_zero")["p_ref"], self.c("bid_zero")["width"]), (0.97, None))

    def test_shadow_only(self):
        for r in self.by_case.values():
            self.assertEqual((r["action"], r["stake_usd"]), ("none", 0))


class Tickets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = {r["ticket"]: r for r in m.ticket_rollup(load("fixture_ticket_legs.jsonl"))}

    def test_dabble_sixteen(self):
        a, b = self.t["DAB16_A"], self.t["DAB15_B"]
        self.assertEqual((a["dabble_16_ok"], a["rule_check"], a["n_void_risk"], a["audit_check"]), (True, "PASS", 1, "FLAG"))
        self.assertAlmostEqual(a["p_no_void"], 0.624, places=9)
        self.assertEqual((b["dabble_16_ok"], b["rule_check"]), (False, "BLOCK"))
        self.assertEqual(b["rule_flags"], ["DABBLE_NOT_16", "LEG_COUNT_MISMATCH"])

    def test_kalshi(self):
        c, d, e = self.t["KAL_RED_C"], self.t["KAL_NOPROT_D"], self.t["KAL_CLEAN_E"]
        self.assertEqual((c["worst_status"], c["audit_check"], c["won"], c["n_miss_red"]), ("RED", "BLOCK", False, 1))
        self.assertEqual((d["rule_flags"], d["audit_check"], d["won"]), (["YES_PROP_NOT_PROT"], "UNVERIFIED", True))
        self.assertEqual(d["n_players_void_p_unknown"], 1)
        self.assertEqual((e["rule_check"], e["audit_check"], e["won"], e["n_yes_prop_not_prot"]), ("PASS", "PASS", None, 0))


class Helpers(unittest.TestCase):
    def test_round_half_away_from_zero(self):
        self.assertEqual([m.jq_round(x) for x in (0.5, 1.5, 2.5, -0.5, -2.5, 2.4999)], [1, 2, 3, -1, -3, 2])

    def test_alt_keeps_zero(self):
        self.assertEqual((m.alt(0, 9), m.alt(False, 9), m.alt(None, 9)), (0, 9, 9))

    def test_time_parse(self):
        self.assertEqual(m.ep("2026-12-27T12:00:00-08:00"), 1798401600)
        self.assertEqual(m.ep("2026-12-27T20:00:00.119980+00:00"), 1798401600)
        self.assertEqual(m.iso(1798401600), "2026-12-27T20:00:00Z")

    def test_postmortem_shape(self):
        rows = []
        for i in range(40):
            rows.append({"slate": "2026-12-2%d" % (i % 3), "sport": "nba", "status": "GREEN", "flags": [],
                         "telemetry": [], "p_ref": 0.92, "p_model": 0.9, "result": 1 if i % 10 else 0, "void": None})
        out = m.postmortem(rows)
        self.assertEqual([(r["scope"], r["key"]) for r in out],
                         [("ALL|all", "any"), ("ALL|all", "GREEN"), ("ALL|nba", "any"), ("ALL|nba", "GREEN"),
                          ("HI|all", "any"), ("HI|all", "GREEN"), ("HI|nba", "any"), ("HI|nba", "GREEN")])
        self.assertEqual((out[0]["n_graded"], out[0]["hit"], out[0]["p_ref_mean"]), (40, 0.9, 0.92))


if __name__ == "__main__":
    unittest.main()
