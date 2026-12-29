#!/usr/bin/env python3
"""Unit tests for cla297_gap_context_v2.py and prot_haircut_wf.py. Run: python3 test_cla297_gap_context_v2.py"""
import json
import math
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cla297_gap_context_v2 as v2          # noqa: E402
import prot_haircut_wf as ph                # noqa: E402

AS_OF = v2.parse_utc("2026-12-26T12:00:00-08:00")


def leg(**kw):
    base = {"ticker": "KXNBAREBPROT-26DEC26MEMLAC-MEMJJACKSON13-6", "side": "yes", "sport": "NBA",
            "series": "KXNBAREBPROT", "kind": "prot_prop", "side_ask": 0.93, "side_bid": 0.89,
            "model_p": 0.97, "start_utc": "2026-12-27T03:00:00+00:00", "phase": "pregame",
            "protected": True, "player": "Jaren Jackson Jr.", "rung": 6.0, "leg_type": "prot_yes_floor"}
    base.update(kw)
    return base


class PoolLeg(unittest.TestCase):
    def test_prot_floor_wide_quote_reads_mid(self):
        r = v2.pool_leg_row(leg(), AS_OF, "2026-12-26")
        self.assertEqual(r["leg_class"], "PROT_YES")
        self.assertEqual(r["prot_band"], "90to96c")
        self.assertAlmostEqual(r["audit_est"], 0.91)          # width 4c: the mid, not the ask
        self.assertAlmostEqual(r["p_shadow"], 0.91)
        self.assertEqual(r["p_shadow_rule"], "price_only")
        self.assertTrue(r["counts_as_90_shadow"])
        self.assertIn("prot_yes_under_96c", r["flags"])
        self.assertIn("no_calibrated_p", r["flags"])
        self.assertEqual(r["game"], "26DEC26MEMLAC")
        self.assertEqual(r["ticker"], "KXNBAREBPROT-26DEC26MEMLAC-MEMJJACKSON13-6:yes")

    def test_protected_class_haircut_is_a_shadow_field(self):
        r = v2.pool_leg_row(leg(), AS_OF, "2026-12-26", prot_haircut=0.0645)
        self.assertAlmostEqual(r["prot_floor_est"], 0.8655)
        self.assertAlmostEqual(r["p_shadow"], 0.8655)
        self.assertEqual(r["p_shadow_rule"], "prot_class_haircut")
        self.assertFalse(r["counts_as_90_shadow"])
        self.assertAlmostEqual(r["audit_est"], 0.91)                  # the price estimate is unchanged
        safe = v2.pool_leg_row(leg(side_ask=0.97, side_bid=0.96), AS_OF, None, prot_haircut=0.0645)
        self.assertIsNone(safe["prot_floor_est"])                     # 96c+ floors take no haircut
        self.assertAlmostEqual(safe["p_shadow"], 0.97)
        no = v2.pool_leg_row(leg(side="no"), AS_OF, None, prot_haircut=0.0645)
        self.assertIsNone(no["prot_floor_est"])                       # NO side is not a protected floor

    def test_raw_model_p_is_never_the_probability(self):
        r = v2.pool_leg_row(leg(model_p=0.99, side_ask=0.91, side_bid=0.85), AS_OF)
        self.assertIsNone(r["cal_p"])
        self.assertAlmostEqual(r["raw_model_p"], 0.99)
        self.assertAlmostEqual(r["p_shadow"], 0.88)           # mid; fails the 0.90 screen
        self.assertFalse(r["counts_as_90_shadow"])
        self.assertAlmostEqual(r["raw_model_minus_ask"], 0.08)

    def test_tight_quote_reads_ask(self):
        r = v2.pool_leg_row(leg(side_ask=0.97, side_bid=0.95), AS_OF)
        self.assertAlmostEqual(r["audit_est"], 0.97)
        self.assertEqual(r["prot_band"], "ge96c")
        self.assertNotIn("prot_yes_under_96c", r["flags"])

    def test_calibrated_field_feeds_the_ncaab_cap(self):
        r = v2.pool_leg_row({"ticker": "KXNCAAMBSPREAD-26DEC26AAABBB-AAA9", "side": "no", "sport": "NCAAB",
                             "series": "KXNCAAMBSPREAD", "kind": "spread", "side_ask": 0.91, "side_bid": 0.90,
                             "p_cal": 0.96}, AS_OF)
        self.assertEqual(r["p_shadow_rule"], "min_calp_ask")
        self.assertAlmostEqual(r["p_shadow"], 0.91)
        self.assertNotIn("no_calibrated_p", r["flags"])

    def test_in_play_quote_flag(self):
        r = v2.pool_leg_row(leg(start_utc="2026-12-26T19:00:00+00:00"), AS_OF)
        self.assertFalse(r["pregame"])
        self.assertIn("in_play_quote", r["flags"])
        r2 = v2.pool_leg_row(leg(phase="live"), AS_OF)
        self.assertIn("in_play_quote", r2["flags"])

    def test_unprotected_yes_prop_and_scope(self):
        r = v2.pool_leg_row(leg(ticker="KXNBAREB-26DEC26MEMLAC-X-6", series="KXNBAREB", kind="prop"), AS_OF)
        self.assertIn("prot_missing", r["flags"])
        r2 = v2.pool_leg_row(leg(sport="soccer"), AS_OF)
        self.assertFalse(r2["in_scope"])
        self.assertEqual(r2["kalshi_action"], "BLOCK_SCOPE")

    def test_no_side_on_prot_series_is_a_ceiling(self):
        r = v2.pool_leg_row(leg(side="no", side_ask=0.92, side_bid=0.90), AS_OF)
        self.assertEqual(r["leg_class"], "NO_CEIL")
        self.assertIsNone(r["prot_band"])

    def test_short_start_time_format(self):
        self.assertIsNotNone(v2.parse_utc("2026-12-27T23:00Z"))
        self.assertIsNone(v2.parse_utc("not a time"))


class Ticket(unittest.TestCase):
    def fill(self):
        legs = [leg(ticker="KXNBAREBPROT-26DEC26MEMLAC-P%d-6" % i, side_ask=0.90, side_bid=0.88) for i in range(50)]
        return {"event": "combo_fill", "ticket_id": "T1", "slate_date": "2026-12-26", "stake": 3.5,
                "protected_picks": True, "prebet_audit_verdict": "BLOCK", "fill_multiple": 125.0,
                "ts_pt": "2026-12-26T12:00:00-08:00", "legs": legs}

    def test_ticket_row(self):
        t, legs = v2.ledger_ticket_row(self.fill(), 0.001, AS_OF)
        prod = 0.9 ** 50
        self.assertEqual(t["n_legs"], 50)
        self.assertAlmostEqual(t["product_of_asks"], prod)
        self.assertAlmostEqual(t["price_hat"], prod + 0.001)          # fair multiple 194x: floor applies
        self.assertAlmostEqual(t["price_hat_0006"], prod + 0.0006)
        self.assertAlmostEqual(t["log_error"], math.log(0.008 / (prod + 0.001)))
        self.assertAlmostEqual(t["expected_misses_ask"], 5.0)
        self.assertAlmostEqual(t["expected_misses_audit"], 5.0)       # width 2c: ask is the estimate
        self.assertEqual(t["n_prot_yes_under_96c"], 50)
        self.assertEqual(t["n_no_calibrated_p"], 50)
        self.assertFalse(t["three_sport_flag"])
        self.assertEqual(t["n_games"], 1)

    def test_rfq_forward(self):
        t, _ = v2.ledger_ticket_row(self.fill(), 0.001, AS_OF)
        s = v2.rfq_forward([t, t])
        self.assertEqual(s["n"], 2)
        self.assertAlmostEqual(s["mae_k100"], abs(t["log_error"]))
        self.assertAlmostEqual(s["stake_usd"], 7.0)
        self.assertEqual(v2.rfq_forward([])["n"], 0)


class Graded(unittest.TestCase):
    def test_sealed_slates_are_never_joined(self):
        rows = []
        for d, tk in (("2026-12-26", "MVE-A"), ("2026-12-27", "MVE-B"), ("2026-12-28", "MVE-C")):
            rows.append({"event": "combo_fill", "slate_date": d, "ticker": tk, "ts_pt": d + "T10:00:00-08:00",
                         "legs": [dict(leg(), market_ticker=leg()["ticker"])]})
            rows.append({"row_type": "leg_grades", "ticker": tk, "graded_complete": True,
                         "legs": [{"market_ticker": leg()["ticker"], "side": "yes", "outcome": "hit"}]})
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as fh:
            for r in rows:
                fh.write(json.dumps(r) + "\n")
            path = fh.name
        try:
            legs, stats = v2.graded_panel(path)
        finally:
            os.unlink(path)
        self.assertEqual(stats["fills"], 1)
        self.assertEqual(len(legs), 1)
        self.assertEqual(legs[0]["slate_date"], "2026-12-26")
        self.assertEqual(legs[0]["result"], 1)

    def test_cell_and_cluster(self):
        rows = [dict(v2.pool_leg_row(leg(ticker="KXNBAREBPROT-G%d-P-6" % (i % 4)), AS_OF, "2026-12-26"),
                     result=1 if i % 5 else 0) for i in range(20)]
        c = v2.cell(rows)
        self.assertEqual(c["n"], 20)
        self.assertEqual(c["games"], 4)
        self.assertAlmostEqual(c["hit"], 0.8)
        self.assertAlmostEqual(c["gap_ask"], 0.8 - 0.93)
        self.assertAlmostEqual(c["gap_audit"], 0.8 - 0.91)
        self.assertTrue(c["brier_audit_minus_ask"] < 0)               # 0.91 is nearer 0.8 than 0.93
        self.assertEqual(v2.cell([])["n"], 0)

    def test_database_paths_refused(self):
        with self.assertRaises(ValueError):
            list(v2.read_jsonl("/tmp/master.db"))


class Haircut(unittest.TestCase):
    def test_walk_forward_uses_prior_dates_only(self):
        legs = []
        for d, hits in (("2026-12-21", 80), ("2026-12-22", 90), ("2026-12-23", 85)):
            legs += [{"d": d, "a": 0.90, "y": 1 if i < hits else 0} for i in range(100)]
        rows = ph.walk_forward(legs, min_prior=100)
        self.assertFalse(rows[0]["scored"])
        self.assertEqual(rows[0]["haircut"], 0.0)
        self.assertAlmostEqual(rows[1]["haircut"], 0.10)              # Dec 21 only: 0.90 - 0.80
        self.assertAlmostEqual(rows[2]["haircut"], 0.05)              # Dec 21-22: 0.90 - 0.85
        self.assertAlmostEqual(rows[2]["gap_haircut"], 0.0)
        p = ph.pooled(rows)
        self.assertEqual(p["n"], 200)
        self.assertEqual(p["dates"], 2)

    def test_sealed_dates_refused(self):
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as fh:
            for d in ("2026-12-26", "2026-12-27"):
                fh.write(json.dumps({"cls": "PROT_YES", "a": 0.9, "y": 1, "d": d, "m": "M" + d, "s": "yes"}) + "\n")
            path = fh.name
        try:
            legs = ph.unique_prot_legs(path)
        finally:
            os.unlink(path)
        self.assertEqual([r["d"] for r in legs], ["2026-12-26"])


if __name__ == "__main__":
    unittest.main(verbosity=1)
