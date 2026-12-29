#!/usr/bin/env python3
"""Unit tests for the frozen NBA YES .973 scorer. No December 4-17 peek."""
import math
import sys
import unittest
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import score

PT = ZoneInfo("America/Los_Angeles")


def leg(y, p_ask, game, event_date="2026-12-05", side="yes"):
    d = date.fromisoformat(event_date)
    return {
        "y": y,
        "p_ask": p_ask,
        "p_policy": score.policy_p(p_ask),
        "game": game,
        "event_date": d,
        "side": side,
        "sport": "nba",
        "mean_ask": p_ask,
        "ticker": f"KXNBAREB-26DEC{d.day:02d}{game}-X-1",
    }


class PolicyAndDates(unittest.TestCase):
    def test_policy_mult_is_literal(self):
        self.assertEqual(score.POLICY_MULT, 0.973)
        self.assertAlmostEqual(score.policy_p(0.80), 0.80 * 0.973)

    def test_event_date_from_ticker(self):
        self.assertEqual(
            score.event_date_from_ticker("KXNBAREB-26DEC04LACPHX-LACBINGRAMSF-2"),
            date(2026, 12, 4),
        )
        self.assertEqual(
            score.event_date_from_ticker("KXNBAPTS-26DEC17WASMIA-WASX-1"),
            date(2026, 12, 17),
        )

    def test_game_of_prefers_game_field(self):
        self.assertEqual(score.game_of({"game": "LACPHX", "ticker": "KXNBAREB-26DEC04LACPHX-X-1"}), "LACPHX")
        self.assertEqual(score.game_of({"game": "", "ticker": "KXNBAREB-26DEC04LACPHX-X-1"}), "LACPHX")

    def test_ask_of_prefers_side_ask(self):
        self.assertEqual(score.ask_of({"side_ask": 0.81, "ask": 0.9, "side": "yes"}), 0.81)
        self.assertEqual(score.ask_of({"ask_at_place": 0.77, "live_ask": 0.8, "side": "yes"}), 0.77)

    def test_sport_of(self):
        self.assertEqual(score.sport_of({"sport": "nba"}), "nba")
        self.assertEqual(score.sport_of({"ticker": "KXNBA3PT-26DEC01LACPHX-X-1"}), "nba")
        self.assertEqual(score.sport_of({"ticker": "KXNCAAMBTOTAL-26DEC01A-X"}), "cbb")


class ClusterAndDecision(unittest.TestCase):
    def test_clustered_z_matches_hand_calc(self):
        items = [
            leg(1, 0.8, "G1"), leg(1, 0.7, "G1"),
            leg(0, 0.6, "G2"),
        ]
        # game residuals: G1 (1-0.8)+(1-0.7)=0.5; G2 0-0.6=-0.6; sum=-0.1
        # sd = sqrt(((0.5+0.05)^2 + (-0.6+0.05)^2)/1) = sqrt(0.55^2 + 0.55^2)
        z = score.clustered_z(items, "p_ask")
        self.assertEqual(z["n_games"], 2)
        self.assertAlmostEqual(z["sum_d"], -0.1)
        self.assertAlmostEqual(z["z"], -0.1 / (z["sd"] * math.sqrt(2)))

    def test_gates_too_thin_and_short(self):
        items = [leg(1, 0.8, "G1")]
        summary, _, _ = score.summarize(items, "t", {})
        v, reason = score.verdict_from(summary, clock_ok=False)
        self.assertEqual(v, "TOO SHORT")
        self.assertIn("clock", reason)
        v, reason = score.verdict_from(summary, clock_ok=True)
        self.assertEqual(v, "TOO SHORT")
        self.assertIn("event dates", reason)

        # enough days, not enough legs/games
        items = []
        for d in range(4, 16):
            items.append(leg(1, 0.8, f"G{d}", event_date=f"2026-12-{d:02d}"))
        summary, _, _ = score.summarize(items, "t", {})
        self.assertGreaterEqual(summary["n_days"], 8)
        v, reason = score.verdict_from(summary, clock_ok=True)
        self.assertEqual(v, "TOO THIN")

    def test_retire_when_policy_ci_above_zero(self):
        # 50 games, 4 legs each, all hit, ask 0.70 so policy 0.6811, huge residual
        items = []
        for g in range(50):
            day = 4 + (g % 12)
            for k in range(4):
                items.append(leg(1, 0.70, f"G{g}", event_date=f"2026-12-{day:02d}"))
        summary, _, _ = score.summarize(items, "t", {})
        self.assertGreaterEqual(summary["n_legs"], 150)
        self.assertGreaterEqual(summary["n_games"], 40)
        v, reason = score.verdict_from(summary, clock_ok=True)
        self.assertEqual(v, "RETIRE")
        self.assertIn("Apply nothing live", reason)
        ci = summary["ci95_holm_policy"] or summary["ci95_unadj_policy"]
        self.assertGreater(ci[0], 0)

    def test_keep_when_hits_match_policy(self):
        # Construct residuals near zero vs policy: Y ~ p_policy is hard in a tiny
        # deterministic fixture; use y=1 with ask=1/0.973 so policy=1 and residual=0.
        ask = 1.0 / 0.973
        items = []
        for g in range(50):
            day = 4 + (g % 12)
            for k in range(4):
                items.append(leg(1, ask, f"G{g}", event_date=f"2026-12-{day:02d}"))
        summary, _, _ = score.summarize(items, "t", {})
        # delta_policy should be ~0, CI includes 0 (degenerate or tiny)
        v, _ = score.verdict_from(summary, clock_ok=True)
        self.assertEqual(v, "KEEP")


class ClockGuard(unittest.TestCase):
    def test_official_refuses_before_unseal(self):
        fake = datetime(2026, 12, 3, 23, 50, tzinfo=PT)
        with mock.patch.object(score, "now_pt", return_value=fake):
            with self.assertRaises(SystemExit) as ctx:
                score.official(do_fetch=False, do_register=False)
        self.assertIn("REFUSING official", str(ctx.exception))


class ReproduceDec13(unittest.TestCase):
    def test_blindspots_numbers_match(self):
        if not score.COMBOS.exists() or not score.EXP173.exists():
            self.skipTest("source files not present")
        result = score.reproduce()
        self.assertTrue(result["match_blindspots_pass63"], result)
        yes = result["table"]["NBA YES"]
        self.assertEqual(yes["hits"], 152)
        self.assertEqual(yes["n"], 189)
        self.assertEqual(yes["n_games"], 18)
        self.assertAlmostEqual(yes["expected_ask"], 146.1, places=1)
        self.assertAlmostEqual(yes["expected_policy"], 142.1, places=1)
        self.assertAlmostEqual(yes["z_ask"], 1.27, places=2)
        self.assertAlmostEqual(yes["z_policy"], 2.11, places=2)
        self.assertEqual(result["tickets"], 54)
        self.assertEqual(result["table"]["ALL"]["n"], 453)


if __name__ == "__main__":
    unittest.main()
