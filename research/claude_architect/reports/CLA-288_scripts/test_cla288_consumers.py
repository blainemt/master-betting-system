#!/usr/bin/env python3
"""Unit tests for cla288_consumers.py (run with the engine selftest or python3 -m unittest)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cla288_ext_queue_engine as E  # noqa: E402
import cla288_consumers as C  # noqa: E402


def _row(ticker="KXNFLTOTAL-26DEC26CININD-37", side="yes", formula=0.88):
    eng = E.TailEngine.fit("nfl", "total", [-25, -12, -4, 0, 3, 8, 15, 24] * 300)
    return E.shadow_game_line_row(ts_utc="t", slate_date="2026-12-26", sport="nfl", market="total", ticker=ticker,
                                  side=side, leg_class="floor", line=36.5, center=54.0,
                                  center_source="kalshi_ladder_50pct", engine=eng, ask=0.92, bid=0.91, formula_p=formula)


class ConsumerTests(unittest.TestCase):
    def test_parlay_annotation_flags_model_p(self):
        r = _row()
        idx = C.index_rows([r])
        ann = C.parlay_builder_annotation({"ticker": r["ticker"], "side": "yes", "ask": 0.92,
                                           "model_p": r["p_engine"] - 0.03}, idx)
        self.assertEqual(ann["cla288"]["model_p_note"], "model_p_below_engine")
        self.assertEqual(ann["cla288"]["shadow_stake_usd"], 0.0)

    def test_unknown_leg_passes_through(self):
        ann = C.parlay_builder_annotation({"ticker": "KXNBAPTS-X", "side": "yes"}, {})
        self.assertIsNone(ann["cla288"])

    def test_dabble_size_rule(self):
        self.assertTrue(C.dabble_annotation([{}] * 16)["size_ok"])
        self.assertFalse(C.dabble_annotation([{}] * 15)["size_ok"])

    def test_prebet_rules(self):
        r = _row()
        idx = C.index_rows([r])
        legs = [{"ticker": r["ticker"], "side": "yes", "ask": 0.92, "bid": 0.91},
                {"ticker": "KXNBAPTS-26DEC26X-JOKIC25", "side": "yes", "ask": 0.93, "bid": 0.92, "kind": "player_prop"},
                {"ticker": "KXNBAPTS-26DEC26X-PROT-LBJ15", "side": "yes", "ask": 0.95, "bid": 0.94, "kind": "player_prop"}]
        a = C.prebet_audit(legs, idx, 5.0, protected_picks=False)
        self.assertIn("protected_picks_off", a["rule_issues"])
        self.assertIn("yes_player_prop_without_PROT:KXNBAPTS-26DEC26X-JOKIC25", a["rule_issues"])
        self.assertEqual(len([i for i in a["rule_issues"] if "PROT-LBJ" in i]), 0)
        self.assertEqual(a["ticket_value"]["stake_usd"], 5.0)
        self.assertEqual(a["shadow_stake_usd"], 0.0)

    def test_goalie_tag(self):
        legs = [{"ticker": "KXNHLPTS-X", "side": "no", "ask": 0.92, "bid": 0.91, "opp_team_nhlapi": "TBL",
                 "slate_date": "2026-12-20"}]
        a = C.prebet_audit(legs, {}, 5.0, True, goalie_p={("2026-12-20", "TBL"): 0.2})
        self.assertEqual(a["legs"][0]["goalie_start_bucket"], "backup_likely")


if __name__ == "__main__":
    unittest.main()
