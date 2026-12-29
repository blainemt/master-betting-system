import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cla633_velo_live_gate as G  # noqa: E402

FP = 1_790_000_000


def leg(**kw):
    base = {"sport": "MLB", "venue": "kalshi", "market": "K_FLOOR_YES", "side": "yes", "rung": 3,
            "bid": 0.89, "ask": 0.91, "mid_6h": 0.90, "quote_ts": FP - 600, "first_pitch_ts": FP, "prot": True}
    base.update(kw)
    return base


def velo(**kw):
    base = {"d_l3": 0.0, "d_last": 0.0, "last_drop": 0.0, "flag": "NONE", "missing_reason": None,
            "last_start_end_ts": FP - 5 * 86400, "feature_built_ts": FP - 4 * 86400, "slate_ts": FP}
    base.update(kw)
    return base


class T(unittest.TestCase):
    def test_pass_steady(self):
        r = G.evaluate(leg(), velo())
        self.assertEqual(r["verdict"], "PASS")
        self.assertEqual(r["action"], "none_shadow_only")
        self.assertEqual(r["stake_usd"], 0)

    def test_non_mlb_no_signal(self):
        r = G.evaluate(leg(sport="NBA"), velo())
        self.assertEqual(r["verdict"], "NO_SIGNAL")

    def test_prot_missing(self):
        r = G.evaluate(leg(prot=False), velo())
        self.assertIn("PROT_MISSING_ON_YES_PROP", r["tags"])
        self.assertEqual(r["verdict"], "SHADOW_VETO")

    def test_decliner_floor_veto(self):
        r = G.evaluate(leg(), velo(d_l3=-0.7))
        self.assertIn("FLOOR_DECLINER_SWITCH_PITCHER", r["tags"])
        self.assertEqual(r["verdict"], "SHADOW_VETO")
        self.assertLess(r["p_tilt"], r["p_mid"])

    def test_decliner_below_lock_zone_no_veto(self):
        r = G.evaluate(leg(bid=0.60, ask=0.62, mid_6h=0.61), velo(d_l3=-1.2))
        self.assertEqual(r["verdict"], "PASS")

    def test_gainer_no_ceiling_veto(self):
        r = G.evaluate(leg(market="K_CEIL_NO", side="no", bid=0.07, ask=0.09, mid_6h=0.08), velo(d_l3=0.8))
        self.assertIn("CEILING_GAINER", r["tags"])
        self.assertAlmostEqual(r["ask_side"], 0.93)
        self.assertLess(r["p_tilt"], r["p_mid"])

    def test_missing_floor_veto(self):
        r = G.evaluate(leg(), velo(d_l3=None, missing_reason="FEW_RECENT"))
        self.assertEqual(r["verdict"], "SHADOW_VETO")
        self.assertIsNone(r["p_tilt"])

    def test_path_unsettled(self):
        r = G.evaluate(leg(mid_6h=0.93), velo())
        self.assertIn("PATH_UNSETTLED_6H", r["tags"])
        self.assertEqual(r["verdict"], "SHADOW_WATCH")

    def test_il_precursor_hold_then_confirmed(self):
        r = G.evaluate(leg(), velo(last_drop=-1.4))
        self.assertEqual(r["verdict"], "SHADOW_HOLD")
        r2 = G.evaluate(leg(), velo(last_drop=-1.4), news={"probable_confirmed_ts": FP - 1800})
        self.assertIn("IL_PRECURSOR_CONFIRMED", r2["tags"])
        self.assertEqual(r2["verdict"], "INFO")

    def test_stale_velocity_feature(self):
        r = G.evaluate(leg(), velo(d_l3=-0.9, feature_built_ts=FP - 6 * 86400))
        self.assertIn("VELO_FEATURE_PREDATES_LAST_START", r["tags"])
        self.assertNotIn("FLOOR_DECLINER_SWITCH_PITCHER", r["tags"])
        self.assertIsNone(r["dv"])

    def test_quote_age(self):
        r = G.evaluate(leg(quote_ts=FP - 7200), velo())
        self.assertIn("QUOTE_OLDER_THAN_60M", r["tags"])

    def test_book_steam_levels(self):
        r = G.evaluate(leg(), velo(), book={"consensus_move_pp_against": 2.5})
        self.assertEqual(r["verdict"], "SHADOW_WATCH")
        r = G.evaluate(leg(), velo(), book={"consensus_move_pp_against": 4.0})
        self.assertEqual(r["verdict"], "SHADOW_VETO")

    def test_live_info_only(self):
        r = G.evaluate(leg(), velo(), live={"fb_pitches": 12, "fb_velo_live": 92.0, "v_base": 94.0})
        self.assertIn("LIVE_VELO_DOWN", r["tags"])
        self.assertEqual(r["verdict"], "INFO")

    def test_scratch(self):
        r = G.evaluate(leg(), velo(), news={"scratched": True})
        self.assertEqual(r["verdict"], "SHADOW_VETO")

    def test_tilt_cap(self):
        a = G.evaluate(leg(bid=0.49, ask=0.51), velo(d_l3=5.0))["p_tilt"]
        b = G.evaluate(leg(bid=0.49, ask=0.51), velo(d_l3=2.0))["p_tilt"]
        self.assertEqual(a, b)


if __name__ == "__main__":
    unittest.main()
