#!/usr/bin/env python3
"""Tests for lsr874_live_shadow.py (shadow gate lsr874_v1).

UNEXECUTED: python3 was refused in the CLA-874 runner. Every expected value
below was worked by hand against the port. Run `python3
test_lsr874_live_shadow.py` first and fix either side before using the port.
All legs are constructed; no pool file, database or network is touched.
"""
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lsr874_live_shadow as L  # noqa: E402

NOW = datetime(2026, 12, 28, 20, 0, 0, tzinfo=timezone.utc)


def iso(dt):
    return dt.isoformat()


def prot_leg(**kw):
    leg = {"ticker": "KXNBAREBPROT-26DEC28MINDEN-MINJMCDANIELS3-2", "series": "KXNBAREBPROT",
           "side": "yes", "sport": "NBA", "kind": "prot_prop", "leg_type": "prot_yes_floor",
           "game_key": "26DEC28MINDEN", "player": "Jaden McDaniels", "protected": True,
           "side_ask": 0.98, "side_bid": 0.95, "best_p": 0.9837, "prob_source": "model",
           "start_utc": iso(NOW + timedelta(hours=3)), "start_source": "odds_api_commence",
           "phase": "pregame", "quote_ts": iso(NOW - timedelta(seconds=5)),
           "injury_status": "Not listed", "injury_fetched_at": iso(NOW - timedelta(minutes=10))}
    leg.update(kw)
    return leg


def total_leg(**kw):
    leg = {"ticker": "KXNFLTOTAL-26DEC28AAABBB-70", "series": "KXNFLTOTAL", "side": "no",
           "sport": "NFL", "kind": "game_total", "leg_type": "tail_total_no", "game_key": "26DEC28AAABBB",
           "side_ask": 0.97, "side_bid": 0.95, "best_p": 0.975, "prob_source": "sharp",
           "start_utc": iso(NOW + timedelta(hours=3)), "start_source": "odds_api_commence",
           "phase": "pregame", "quote_ts": iso(NOW - timedelta(seconds=5)),
           "odds_fetched_at": iso(NOW - timedelta(minutes=2)),
           "strike": 70.5, "line_now": 44.5, "line_build": 44.5, "sigma": 13.0}
    leg.update(kw)
    return leg


class TestLsr874(unittest.TestCase):
    def test_trusted_pass_on_98_95_prot(self):
        r = L.evaluate_leg(prot_leg(), NOW)
        self.assertEqual(r["verdict"], "PASS")
        self.assertEqual(r["width_c"], 3)
        self.assertAlmostEqual(r["p_use"], 0.965, places=6)
        self.assertTrue(r["is_anchor_now"])
        self.assertEqual(r["tags"], [])

    def test_block_start_unverified_on_kalshi_occurrence(self):
        r = L.evaluate_leg(prot_leg(start_source="kalshi_occurrence_datetime(unreliable)"), NOW)
        self.assertEqual(r["verdict"], "BLOCK")
        self.assertIn("BLOCK_START_UNVERIFIED", r["tags"])

    def test_block_inplay_even_if_phase_says_pregame(self):
        r = L.evaluate_leg(prot_leg(start_utc=iso(NOW - timedelta(minutes=5)), phase="pregame"), NOW)
        self.assertEqual(r["verdict"], "BLOCK")
        self.assertIn("BLOCK_INPLAY", r["tags"])
        self.assertEqual(r["phase_now"], "live")

    def test_hold_injury_refetch_when_fetch_stamp_missing(self):
        r = L.evaluate_leg(prot_leg(injury_fetched_at=None), NOW)
        self.assertEqual(r["verdict"], "HOLD")
        self.assertIn("HOLD_INJURY_REFETCH", r["tags"])

    def test_width_flicker_waits_then_switches_player(self):
        r0 = L.evaluate_leg(prot_leg(), NOW)
        wide = prot_leg(side_bid=0.92)  # 98/92: ask still >= 96c, width 6c
        r1 = L.evaluate_leg(wide, NOW, prev=r0)
        self.assertEqual(r1["verdict"], "REQUOTE")
        self.assertIn("WAIT_REQUOTE", r1["tags"])
        self.assertEqual(r1["wait_rereads"], 1)
        r2 = L.evaluate_leg(wide, NOW, prev=r1)
        self.assertEqual(r2["verdict"], "REQUOTE")
        self.assertEqual(r2["wait_rereads"], 2)
        r3 = L.evaluate_leg(wide, NOW, prev=r2)
        self.assertEqual(r3["verdict"], "SWITCH_PLAYER")
        self.assertIn("ANCHOR_WIDTH_NOT_REVERTED", r3["tags"])

    def test_wide_quote_without_prior_anchor_is_blocked(self):
        r = L.evaluate_leg(prot_leg(side_bid=0.92), NOW)
        self.assertEqual(r["verdict"], "BLOCK")
        self.assertIn("BLOCK_WIDTH_GE_5C", r["tags"])

    def test_steam_against_on_2c_mid_drop_below_96(self):
        r0 = L.evaluate_leg(prot_leg(side_ask=0.97, side_bid=0.95), NOW)  # mid 0.96, anchor
        r1 = L.evaluate_leg(prot_leg(side_ask=0.95, side_bid=0.93), NOW, prev=r0)  # mid 0.94
        self.assertEqual(r1["verdict"], "SWITCH_PLAYER")
        for tag in ("ANCHOR_LOST_ASK", "STEAM_AGAINST", "HOLD_INJURY_REFETCH"):
            self.assertIn(tag, r1["tags"])
        r2 = L.evaluate_leg(prot_leg(side_ask=0.95, side_bid=0.94), NOW, prev=r0)  # 1.5c drop
        self.assertEqual(r2["verdict"], "SWITCH_PLAYER")
        self.assertNotIn("STEAM_AGAINST", r2["tags"])

    def test_protas_ticker_is_not_protected(self):
        leg = prot_leg(ticker="KXNHLPTS-26DEC28WSHFLA-WSHAPROTAS21-1", series=None, sport="NHL",
                       kind="prop", player="Aliaksei Protas", protected=True)
        self.assertFalse(L.is_protected(leg))
        r = L.evaluate_leg(leg, NOW)
        self.assertEqual(r["verdict"], "BLOCK")
        self.assertIn("BLOCK_YES_PROP_NOT_PROT", r["tags"])

    def test_nfl_total_up_at_2_sigma_carries_negative_offset_without_warning(self):
        r = L.evaluate_leg(total_leg(), NOW)  # (70.5 - 44.5) / 13.0 = 2.0 sigma
        self.assertAlmostEqual(r["cushion_now_sigma"], 2.0, places=9)
        self.assertAlmostEqual(r["p_model_now"], 0.9678, places=3)  # 0.9772 - 0.0094
        self.assertAlmostEqual(r["p_model_side"], r["p_model_now"], places=12)
        self.assertEqual(r["side_offset"], -0.0094)
        self.assertEqual(r["min_k"], 2.0)
        self.assertNotIn("WARN_MIN_K_SIDE", r["tags"])  # exactly 2.0 is not below 2.0
        self.assertEqual(r["verdict"], "PASS")
        self.assertAlmostEqual(r["p_use"], 0.96, places=9)  # the mid binds, not the model

    def test_nfl_total_up_at_1_8_sigma_gets_min_k_warning(self):
        r = L.evaluate_leg(total_leg(strike=62.5, sigma=10.0), NOW)  # (62.5 - 44.5) / 10.0 = 1.8
        self.assertAlmostEqual(r["cushion_now_sigma"], 1.8, places=9)
        self.assertIn("WARN_MIN_K_SIDE", r["tags"])
        self.assertAlmostEqual(r["p_model_now"], L.phi(1.8) - 0.0094, places=12)  # about 0.9547
        self.assertAlmostEqual(r["p_use"], r["p_model_now"], places=12)
        self.assertEqual(r["verdict"], "PASS")  # the min-distance tag is shadow only

    def test_nfl_total_dn_at_1_5_sigma_gets_no_positive_offset(self):
        r = L.evaluate_leg(total_leg(side="yes", leg_type="game_total_yes", strike=25.0, tail_side="dn"), NOW)
        self.assertAlmostEqual(r["cushion_now_sigma"], 1.5, places=9)
        self.assertEqual(r["side_offset"], 0.0150)  # the table value is reported
        self.assertAlmostEqual(r["p_model_now"], L.phi(1.5), places=12)  # but never applied upward
        self.assertAlmostEqual(r["p_model_side"], L.phi(1.5) + 0.0150, places=12)  # shadow field
        self.assertAlmostEqual(r["p_use"], L.phi(1.5), places=12)  # p_use is not raised
        self.assertNotIn("WARN_MIN_K_SIDE", r["tags"])

    def test_swap_never_returns_a_tighter_strike(self):
        base = dict(sport="NBA", ticker="KXNBATOTAL-26DEC28AAABBB-251", series="KXNBATOTAL",
                    best_p=None, prob_source="NO_MODEL_P", sigma=17.7)
        a = L.evaluate_leg(total_leg(strike=251.5, line_build=224.5, line_now=232.0,
                                     side_ask=0.93, side_bid=0.91, **base), NOW)
        self.assertEqual(a["verdict"], "SWAP")
        self.assertIn("STEAM_REREAD", a["tags"])
        self.assertEqual(a["swap_to"]["same_game_strike"], 258.5)  # farther than 251.5
        b = L.evaluate_leg(total_leg(strike=260.5, line_build=225.0, line_now=225.0,
                                     side_ask=0.89, side_bid=0.87, **base), NOW)
        self.assertEqual(b["verdict"], "SWAP")
        self.assertIsNone(b["swap_to"]["same_game_strike"])  # 251.5 would be tighter
        self.assertEqual(b["swap_to"]["action"], "OTHER_GAME_BOOSTER")

    def test_caps_switch_player_not_rung(self):
        r_safe = L.evaluate_leg(prot_leg(), NOW)  # p_use 0.965
        r_tight = L.evaluate_leg(prot_leg(ticker="KXNBAREBPROT-26DEC28MINDEN-MINJMCDANIELS3-4",
                                          side_ask=0.97, side_bid=0.95, best_p=0.97), NOW)  # p_use 0.96
        out = L.apply_caps([r_tight, r_safe])
        self.assertEqual(out[1]["verdict"], "PASS")
        self.assertEqual(out[0]["verdict"], "CAP")
        self.assertIn("CAP_PLAYER_SWITCH_PLAYER_NOT_RUNG", out[0]["tags"])
        self.assertEqual(r_tight["verdict"], "PASS")  # inputs are not mutated

    def test_rung_infeasible_at_100x_with_23_legs_at_97c(self):
        rows = [{"verdict": "PASS", "ask_now": 0.97, "p_use": 0.96} for _ in range(23)]
        f = L.rung_feasibility(rows, 100)
        self.assertEqual(f["verdict"], "RUNG_INFEASIBLE")
        self.assertTrue(1.9 < f["reachable_mult"] < 2.1)  # 0.97 ** -23 = 2.015
        self.assertEqual(f["legs_used"], 23)

    def test_ncaab_blocked_and_live_wave_window(self):
        r = L.evaluate_leg(total_leg(sport="NCAAB"), NOW)
        self.assertEqual(r["verdict"], "BLOCK")
        self.assertIn("BLOCK_NCAAB", r["tags"])
        self.assertFalse(L.live_wave_ok(0.10))
        self.assertFalse(L.live_wave_ok(None))
        self.assertTrue(L.live_wave_ok(0.30))


if __name__ == "__main__":
    unittest.main()
