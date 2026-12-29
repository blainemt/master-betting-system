#!/usr/bin/env python3
"""Tests for cla735_postmortem_audit.py. NOT EXECUTED in the CLA-735 session (python3 refused).
Run: python3 -I test_cla735_postmortem_audit.py  (from this folder)."""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cla735_postmortem_audit as m  # noqa: E402


class StrictG7(unittest.TestCase):
    def test_fixtures_match_jq(self):
        for line in open(os.path.join(HERE, "g735_fixtures.jsonl")):
            f = json.loads(line)
            self.assertEqual(m.strict_g7(f["leg"]), f["want"], f)


class PriorCopies(unittest.TestCase):
    def test_counts_strictly_earlier_same_slate(self):
        rows = [dict(d="2026-12-25", leg="A:yes", ts="2026-12-25T10:00:00", ticket=t) for t in "abc"]
        rows[1]["ts"] = "2026-12-25T09:00:00"
        rows.append(dict(d="2026-12-26", leg="A:yes", ts="2026-12-26T09:00:00", ticket="z"))
        out = {r["ticket"]: r["prior_copies"] for r in m.prior_copies(rows)}
        self.assertEqual(out["b"], 0)
        self.assertEqual(out["z"], 0)
        self.assertEqual(sorted([out["a"], out["c"]]), [1, 2])


class TicketAudit(unittest.TestCase):
    def test_blocks_below_floor_tail_and_flags_prot(self):
        legs = [dict(leg="KXNBATOTAL-26DEC21CHIMIA-240:no", p=0.84, ask=0.85),
                dict(leg="KXNBAREBPROT-26DEC21CHIMIA-MIAX7-8:yes", p=0.875, ask=0.90, prior_copies=6)]
        r = m.ticket_audit(legs, 2.50)
        self.assertEqual(r["action"], "BLOCK")
        self.assertIn("KXNBATOTAL-26DEC21CHIMIA-240:no", r["g7"])
        self.assertTrue(any(f.startswith("PROT_LT96_MID") for f in r["flags"]))
        self.assertTrue(any(f.startswith("S735_1_PRIOR_COPIES") for f in r["flags"]))

    def test_protected_picks_off_blocks(self):
        r = m.ticket_audit([dict(leg="KXNFLGAME-26DEC21NEKC-KC:yes", p=0.84, ask=0.85)], 1.0, protected_picks=False)
        self.assertEqual(r["action"], "BLOCK")

    def test_clean_ticket_ok_and_dollars(self):
        legs = [dict(leg="KXNBAREBPROT-26DEC21CHIMIA-MIAX7-8:yes", p=0.97, ask=0.98),
                dict(leg="KXNHLTOTAL-26DEC21CARVGK-10:no", p=0.90, ask=0.91)]
        r = m.ticket_audit(legs, 2.50)
        self.assertEqual(r["action"], "OK")
        self.assertAlmostEqual(r["expected_return_dollars_posted"], 2.50 * (0.97 / 0.98) * (0.90 / 0.91), places=9)


class Kappa(unittest.TestCase):
    def test_prot96_needs_hundreds_of_legs(self):
        k = m.kappa_family(37, 37, 0.985)
        self.assertGreater(k["legs_for_100x"], 300)

    def test_overpriced_family_loses(self):
        k = m.kappa_family(548, 656, 0.883)   # PROT < 96c on fills, sec 4.4
        self.assertGreater(k["kappa"], 1.0)
        self.assertLess(k["ev_per_dollar_100x"], 0.5)


if __name__ == "__main__":
    unittest.main()
