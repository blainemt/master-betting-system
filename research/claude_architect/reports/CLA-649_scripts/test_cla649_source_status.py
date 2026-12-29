"""Unit tests for the CLA-649 shadow source-status prototype (synthetic legs only)."""
import os, sys, unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cla649_source_status as c  # noqa: E402

NOW = datetime(2026, 12, 26, 3, 0, tzinfo=timezone.utc)


def leg(**kw):
    base = {"ticker": "KXNBAPTSPROT-26DEC26DETCHI-DETCCUNN2-20", "side": "yes", "sport": "NBA",
            "kind": "prot_prop", "series": "KXNBAPTSPROT", "player": "Cade Cunningham",
            "game_key": "26DEC26DETCHI", "side_ask": 0.97, "side_bid": 0.96, "spread": 0.01,
            "start_utc": (NOW + timedelta(minutes=90)).isoformat(), "start_source": "odds_api_commence",
            "phase": "pregame", "model_generated": (NOW - timedelta(minutes=30)).isoformat(),
            "injury_status": "Not listed"}
    base.update(kw)
    return base


def row(l, **kw):
    return c.status_row(l, now=NOW, pool_generated=NOW.isoformat(), model_files={}, espn={}, **kw)


class T(unittest.TestCase):
    def test_clean_leg_only_drift_unverified(self):
        r = row(leg())
        self.assertEqual(r["action"], "UNVERIFIED")
        self.assertEqual([x["gate"] for x in r["checks"]], ["G5_drift"])

    def test_started_game_blocks_even_if_pool_says_pregame(self):
        r = row(leg(start_utc=(NOW - timedelta(minutes=5)).isoformat()))
        self.assertEqual(r["action"], "BLOCK")
        self.assertTrue(r["clock"]["pool_phase_disagrees"])

    def test_kalshi_occurrence_is_shifted_back_three_hours(self):
        # occurrence 2 h ahead means true start 1 h ago -> BLOCK
        r = row(leg(start_source="kalshi_occurrence_datetime(unreliable)",
                    start_utc=(NOW + timedelta(minutes=120)).isoformat()))
        self.assertEqual(r["clock"]["start_source"], "kalshi_occurrence_minus_180")
        self.assertEqual(r["action"], "BLOCK")

    def test_espn_fallback_plus_ten(self):
        espn = {"26DEC26DETCHI": NOW - timedelta(minutes=5)}  # scheduled 5 min ago -> tip in 5 min
        l = leg(start_source=None, start_utc=None)
        r = c.status_row(l, now=NOW, pool_generated=NOW.isoformat(), model_files={}, espn=espn)
        self.assertEqual(r["clock"]["start_source"], "espn_scheduled_plus_10")
        self.assertAlmostEqual(r["clock"]["min_to_start"], 5.0)
        self.assertNotEqual(r["action"], "BLOCK")

    def test_doubtful_forces_swap(self):
        self.assertEqual(row(leg(injury_status="Doubtful"))["action"], "BLOCK_SWAP")

    def test_questionable_confirm(self):
        self.assertEqual(row(leg(injury_status="Questionable"))["action"], "CONFIRM")

    def test_old_label_unverified_avail(self):
        r = row(leg(model_generated=(NOW - timedelta(hours=10)).isoformat()))
        self.assertIn("UNVERIFIED_AVAIL", [x["action"] for x in r["checks"]])

    def test_wide_and_one_sided_block(self):
        self.assertEqual(row(leg(spread=0.06, side_bid=0.91))["action"], "BLOCK")
        self.assertEqual(row(leg(side_bid=0.20, spread=0.01))["action"], "BLOCK")

    def test_direct_sharp_veto_but_derived_is_telemetry(self):
        r = row(leg(kind="moneyline", player=None, series="KXNBAGAME", side_ask=0.90, side_bid=0.89,
                    sharp_p=0.80, sharp_source="odds_api_h2h", sharp_age_min=5.0))
        self.assertEqual(r["action"], "FLAG_REQUOTE")
        r2 = row(leg(kind="spread", player=None, series="KXNBASPREAD", side="no", side_ask=0.90,
                     side_bid=0.89, sharp_p=0.70, sharp_source="odds_api_spreads:ml_margin_model",
                     sharp_age_min=5.0))
        self.assertIn("TELEMETRY", [x["action"] for x in r2["checks"]])
        self.assertNotIn("FLAG_REQUOTE", [x["action"] for x in r2["checks"]])

    def test_stale_direct_sharp_no_veto(self):
        r = row(leg(kind="moneyline", player=None, series="KXNBAGAME", side_ask=0.90, side_bid=0.89,
                    sharp_p=0.80, sharp_source="odds_api_h2h", sharp_age_min=45.0))
        self.assertNotIn("FLAG_REQUOTE", [x["action"] for x in r["checks"]])

    def test_drift_block(self):
        r = row(leg(), refreshed={"side_ask": 0.92})
        self.assertEqual(r["action"], "BLOCK")

    def test_prot_rules(self):
        self.assertEqual(row(leg(series="KXNBAPTS", ticker="KXNBAPTS-26DEC26DETCHI-X"))["action"], "BLOCK")
        self.assertIn("FLAG", [x["action"] for x in row(leg(side_ask=0.90, side_bid=0.89))["checks"]])

    def test_blocked_leg_gets_no_ranking_p(self):
        self.assertIsNone(row(leg(injury_status="Out"))["leg_p_for_ranking"])

    def test_kalshi_code(self):
        st = datetime(2026, 12, 27, 3, 30, tzinfo=timezone.utc)
        self.assertEqual(c.kalshi_code(st, "MEM", "LAC"), "26DEC26MEMLAC")
        self.assertEqual(c.kalshi_code(st, "NO", "GS"), "26DEC26NOPGSW")


if __name__ == "__main__":
    unittest.main()
