"""Unit tests for cla709_gate.py (not executed in the parallel runner; run with
`python3 -m unittest test_cla709_gate` from this folder). The same 18 fixtures passed
18/18 against lib709.jq, which was executed."""
import json
import os
import unittest

import cla709_gate as g

HERE = os.path.dirname(os.path.abspath(__file__))


def load_fixtures():
    with open(os.path.join(HERE, "fixtures_gate_v2.jsonl")) as f:
        return [json.loads(line) for line in f if line.strip()]


class FixtureTests(unittest.TestCase):
    def test_fixtures(self):
        for fx in load_fixtures():
            with self.subTest(fx["id"]):
                o = g.gate709(fx)
                self.assertEqual(o["action"], fx["want_action"])
                if "want_class" in fx:
                    self.assertEqual(o["rule_class"], fx["want_class"])
                if "want_flags" in fx:
                    self.assertEqual(sorted(o["flags"]), sorted(fx["want_flags"]))
                if "want_audit" in fx:
                    self.assertEqual(o["audit_verdict"], fx["want_audit"])


class TrapTests(unittest.TestCase):
    def test_float_width_trap(self):
        self.assertTrue(g.clean(0.96, 0.91))       # raw 0.96 - 0.91 = 0.04999..., so ">= 0.05" tests misfire; r4 fixes both directions
        self.assertFalse(g.clean(0.97, 0.91))      # 6c is wide

    def test_protas_is_not_prot(self):
        leg = {"ticker": "KXNHLPTS-26DEC03WSHEDM-WSHAPROTAS21-2", "sport": "nhl",
               "market": "player_points", "side": "yes"}
        self.assertEqual(g.rule_class(leg, 0.97), "UNPROT_YES_PROP")

    def test_prot_series(self):
        leg = {"ticker": "KXNBAPTSPROT-26DEC28LALSAC-LALLDONCIC77-15", "sport": "nba",
               "market": "player_points", "side": "yes"}
        self.assertEqual(g.rule_class(leg, 0.965), "PROT_YES_96")
        self.assertEqual(g.rule_class(leg, 0.955), "PROT_YES_SUB96")

    def test_no_boost_ever(self):
        fx = load_fixtures()[0]
        fx = dict(fx, model_p_raw=0.999)
        o = g.gate709(fx)
        self.assertEqual(o["p_leg"], o["mid_last"])  # the model never moves p_leg


class DabbleAndTicketTests(unittest.TestCase):
    def _row(self, i, game, mid):
        return {"ticker": "KXNBAREB-26DEC03G%02d-P%02dX-5" % (game, i), "game": game,
                "mid_last": mid, "ask_last": mid + 0.005, "dabble_eligible": True,
                "action": "PASS", "audit_verdict": "PASS", "in_play": False}

    def test_dabble_exactly_16_or_none(self):
        rows = [self._row(i, i // 2, 0.95 - i * 0.001) for i in range(40)]
        slip = g.dabble16(rows)
        self.assertEqual(len(slip), 16)
        self.assertIsNone(g.dabble16(rows[:15]))

    def test_dabble_game_cap(self):
        rows = [self._row(i, 1, 0.95) for i in range(10)] + \
               [self._row(i + 10, 100 + i, 0.91) for i in range(14)]
        slip = g.dabble16(rows)
        self.assertEqual(sum(1 for r in slip if r["game"] == 1), 2)

    def test_ticket_audit_leak(self):
        legs = [dict(self._row(i, i, 0.90), in_play=(i == 0)) for i in range(4)]
        t = g.ticket_audit(legs, fill_asks=[0.95, 0.95, 0.95, 0.95])
        self.assertTrue(t["clv_alarm"])
        self.assertAlmostEqual(t["p_ticket_mid"], 0.90 ** 4)
        self.assertGreater(t["survival_leak_pct"], 19)


if __name__ == "__main__":
    unittest.main()
