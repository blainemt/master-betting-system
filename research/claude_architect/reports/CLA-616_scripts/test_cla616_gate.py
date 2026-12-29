"""Unit tests for cla616_pp1_live_gate (run: python3 test_cla616_gate.py)."""
import json, os, sys, unittest
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
import cla616_pp1_live_gate as g

NOW = 1_800_000_000


def leg(**kw):
    base = {"sport": "nhl", "series": "KXNHLPTS", "ticker": "KXNHLPTS-X", "side": "no", "stat": "points", "k": 2,
            "team": "EDM", "game_id": "1", "player_id": "9", "slate_date": "2026-12-03",
            "pp": {"cls": "PP1", "sh10": 0.8, "unit_key": "EDM:1-2-3-4-9", "role_change": "none"},
            "quote": {"bid": 0.85, "ask": 0.88, "t_last": NOW - 600, "mid_t6": 0.865, "mid_first": 0.86},
            "books": None, "news": {"goalies_confirmed": True}}
    base.update(kw)
    return base


class T(unittest.TestCase):
    def test_class_rule(self):
        self.assertEqual(g.pp_class(0.50, 3, 10), "PP1")
        self.assertEqual(g.pp_class(0.50, 6, 10), "PP2")
        self.assertEqual(g.pp_class(0.10, 1, 10), "noPP")
        self.assertEqual(g.pp_class(0.50, 1, 1), "unknown")

    def test_no_ceiling_shadow_only(self):
        r = g.evaluate(leg(), NOW)
        self.assertEqual(r["verdict"], "SHADOW_ONLY")
        self.assertIn("EXPOSURE_GROUP", r["notes"])
        self.assertAlmostEqual(r["p_leg"], 0.865)

    def test_yes_not_prot_veto(self):
        r = g.evaluate(leg(side="yes"), NOW)
        self.assertEqual(r["verdict"], "VETO")
        self.assertIn("YES_PROP_NOT_PROT", r["flags"])

    def test_ncaab_and_non_core(self):
        self.assertIn("NCAAB_LIVE_EXCLUDED", g.evaluate(leg(sport="ncaab"), NOW)["flags"])
        self.assertIn("NOT_CORE6", g.evaluate(leg(sport="soccer"), NOW)["flags"])

    def test_wide_and_empty(self):
        self.assertIn("WIDE_QUOTE", g.evaluate(leg(quote={"bid": 0.80, "ask": 0.86, "t_last": NOW - 60}), NOW)["flags"])
        self.assertNotIn("WIDE_QUOTE", g.evaluate(leg(quote={"bid": 0.81, "ask": 0.86, "t_last": NOW - 60}), NOW)["flags"])
        self.assertIn("EMPTY_BOOK", g.evaluate(leg(quote={"bid": 0, "ask": 0.9, "t_last": NOW - 60}), NOW)["flags"])

    def test_stale_and_news(self):
        self.assertIn("STALE_QUOTE", g.evaluate(leg(quote={"bid": 0.85, "ask": 0.88, "t_last": NOW - 361 * 60}), NOW)["flags"])
        r = g.evaluate(leg(news={"goalies_confirmed": True, "scratch_utc": NOW - 600 - 19 * 60}), NOW)
        self.assertIn("NEWS_AFTER_QUOTE_SCRATCH", r["flags"])
        r = g.evaluate(leg(news={"goalies_confirmed": True, "scratch_utc": NOW - 600 - 21 * 60}), NOW)
        self.assertNotIn("NEWS_AFTER_QUOTE_SCRATCH", r["flags"])
        self.assertIn("GOALIES_NOT_CONFIRMED", g.evaluate(leg(news={}), NOW)["flags"])

    def test_dk_note_and_feed_staleness(self):
        bk = {"snap_utc": NOW - 120, "book_last_update_utc": NOW - 120, "total_open_eff": 6.2, "total_now_eff": 6.35,
              "home_p_open": 0.5, "home_p_now": 0.52, "is_home": True}
        r = g.evaluate(leg(books=bk), NOW)
        self.assertIn("DK_TOTAL_UP_KALSHI_FLAT_PP1_NO", r["notes"])
        self.assertAlmostEqual(r["dk_team_prob_move"], 0.02)
        bk2 = dict(bk, snap_utc=NOW - 11 * 60)
        r = g.evaluate(leg(books=bk2), NOW)
        self.assertIn("ODDS_FEED_STALE", r["notes"])
        self.assertNotIn("DK_TOTAL_UP_KALSHI_FLAT_PP1_NO", r["notes"])
        self.assertAlmostEqual(r["p_leg"], 0.865)   # never shifted

    def test_live_reprice(self):
        p = g.live_reprice_no(0.865, 2, 0, 2)
        self.assertTrue(0.865 < p < 1.0)
        self.assertEqual(g.live_reprice_no(0.865, 2, 2, 1), 0.0)
        lam = g.lam_from_no(0.865, 2)
        self.assertAlmostEqual(1 - g.pois_lt(lam, 2), 0.135, places=6)
        r = g.evaluate(leg(live={"checkpoint": 2, "pts_so_far": 1, "team_margin": -1, "carry_sec": 30}), NOW)
        self.assertIn("PP1_TRAIL1_P2", r["notes"]); self.assertIn("PP_CARRY_INTO_P3", r["notes"])
        self.assertAlmostEqual(r["p_leg"], 0.865)

    def test_slip_unit_lint(self):
        rows = [{"pp_class": "PP1", "pp1_unit_key": "A"}] * 3 + [{"pp_class": "PP1", "pp1_unit_key": "B"}] * 2
        self.assertEqual(g.slip_unit_lint(rows), ["A"])

    def test_replay_parity(self):
        """Replay outputs (p6) reproduce p3 live probabilities exactly and never shift p_leg."""
        path = os.path.join(D, "shadow_replay616.jsonl")
        if not os.path.exists(path):
            self.skipTest("run p6 first")
        rows = [json.loads(l) for l in open(path)]
        self.assertEqual(len(rows), 2166)
        self.assertTrue(all(r["p_leg"] == r["p_book"] for r in rows))
        res = json.load(open(os.path.join(D, "res616_replay.json")))
        self.assertEqual(res["live_parity_maxabs"], 0.0)


if __name__ == "__main__":
    unittest.main(verbosity=1)
