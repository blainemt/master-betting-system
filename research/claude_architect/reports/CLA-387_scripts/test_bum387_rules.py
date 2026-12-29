#!/usr/bin/env python3
"""Unit tests for bum387_rules. Run: python3 -m unittest test_bum387_rules -v (from this folder)."""
import json, os, unittest
import bum387_rules as R

HERE = os.path.dirname(os.path.abspath(__file__))


class TierTests(unittest.TestCase):
    def test_unassigned(self):
        self.assertEqual(R.bum_tier({"hp_id": None}), ("U0", None))
        self.assertEqual(R.bum_tier(None), ("U0", None))

    def test_unqualified(self):
        self.assertEqual(R.bum_tier({"hp_id": 1, "bum_z": 0.9, "qualified": False}), ("U1", None))
        self.assertEqual(R.bum_tier({"hp_id": 1, "bum_z": None, "qualified": True}), ("U1", None))

    def test_cuts(self):
        self.assertEqual(R.bum_tier({"hp_id": 1, "bum_z": -0.4307, "qualified": True})[0], "L")
        self.assertEqual(R.bum_tier({"hp_id": 1, "bum_z": -0.43, "qualified": True})[0], "M")
        self.assertEqual(R.bum_tier({"hp_id": 1, "bum_z": 0.4307, "qualified": True})[0], "H")


class TagTests(unittest.TestCase):
    leg = {"leg_key": "k", "mid": 0.93, "ask": 0.94, "market": "pitcher_k", "side": "yes",
           "first_pitch_utc": "2026-09-23T23:05:00Z"}

    def test_constants(self):
        t = R.tag_leg(self.leg, {"hp_id": 5, "bum_z": -1.2, "qualified": True, "csae_z": 1.5},
                      "2026-09-23T20:00:00Z")
        self.assertEqual(t["p_leg"], 0.93)
        self.assertEqual((t["p_shift"], t["stake_delta_usd"], t["rank_weight"]), (0.0, 0.0, 0.0))
        self.assertEqual((t["action"], t["gate_effect"]), ("log", "none"))
        self.assertEqual(t["bum_ext"], "L1")
        self.assertEqual(t["csae_z"], 1.5)

    def test_late_and_no_clock(self):
        t = R.tag_leg(self.leg, {"hp_id": 5, "bum_z": 0, "qualified": True}, "2026-09-23T23:10:00Z")
        self.assertIn("TAG_AFTER_FIRST_PITCH", t["flags"])
        t2 = R.tag_leg(self.leg, {"hp_id": 5, "bum_z": 0, "qualified": True}, None)
        self.assertIn("NO_CLOCK", t2["flags"])

    def test_public_prebet(self):
        u = {"hp_id": 5, "bum_z": 0, "qualified": True, "first_seen_utc": "2026-09-22T18:00:00Z"}
        self.assertTrue(R.tag_leg(self.leg, u, "2026-09-23T20:00:00Z")["assignment_public_prebet"])
        self.assertIsNone(R.tag_leg(self.leg, {"hp_id": 5}, "x")["assignment_public_prebet"])


class LintGolden(unittest.TestCase):
    def test_golden(self):
        fx = [json.loads(l) for l in open(os.path.join(HERE, "fixture_tickets.jsonl"))]
        gold = [json.loads(l) for l in open(os.path.join(HERE, "golden_lint.jsonl"))]
        self.assertEqual(len(fx), len(gold))
        for t, g in zip(fx, gold):
            self.assertEqual(R.lint_ticket(t), g, t["ticket_id"])

    def test_expected_verdicts(self):
        fx = {json.loads(l)["ticket_id"]: json.loads(l) for l in open(os.path.join(HERE, "fixture_tickets.jsonl"))}
        exp = {"T1_kalshi_plain_k_floor": "BLOCK", "T2_kalshi_total_kept_by_bum_veto": "BLOCK",
               "T3_dabble16_prob_shift_for_L1": "BLOCK", "T4_dabble15": "BLOCK",
               "T5_dabble16_four_tagged_floors_log_only": "PASS", "T6_tighter_rung_after_cap": "BLOCK",
               "T7_rank_uses_bum": "BLOCK", "T8_live_kalshi_ncaab_leg": "BLOCK", "T9_mlb_leg_untagged": "WARN"}
        for k, v in exp.items():
            self.assertEqual(R.lint_ticket(fx[k])["verdict"], v, k)
        self.assertIn("BUM387_INFO_L1", R.lint_ticket(fx["T5_dabble16_four_tagged_floors_log_only"])["info"])

    def test_dabble_exactly_16(self):
        legs = [{"leg_key": str(i), "sport": "NBA", "market": "game", "mid": 0.9, "p_leg": 0.9} for i in range(16)]
        self.assertEqual(R.lint_ticket({"venue": "dabble", "legs": legs})["verdict"], "PASS")
        self.assertIn("BUM387_DABBLE_LEGS_NE_16", R.lint_ticket({"venue": "dabble", "legs": legs + legs[:1]})["block"])

    def test_non_core(self):
        legs = [{"leg_key": "s", "sport": "SOCCER", "market": "game", "mid": 0.9, "p_leg": 0.9}]
        self.assertIn("BUM387_NON_CORE_SPORT", R.lint_ticket({"venue": "kalshi", "legs": legs})["block"])

    def test_player_no_ceiling(self):
        legs = [{"leg_key": "c", "sport": "MLB", "market": "pitcher_k", "side": "no", "ticker": "KXMLBKS-X-8",
                 "player_id": 1, "rung": 8, "mid": 0.95, "p_leg": 0.95}]
        out = R.lint_ticket({"venue": "kalshi", "legs": legs, "tags": {}})
        self.assertIn("BUM387_PLAYER_NO_CEILING", out["block"])


if __name__ == "__main__":
    unittest.main()
