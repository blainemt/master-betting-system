"""GB-210 Round 3 application tests: alt leg-type ranking adjustments and 3PM hybrid blend."""
import copy
import math
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from research.live_snipe import leg_policy_v2 as v2  # noqa: E402
from research.live_snipe import promoted_mainline_models as pm  # noqa: E402


def leg(ticker, side, ask, p, gate=None):
    d = {"ticker": ticker, "side": side, "side_ask": ask, "model_p": p}
    if gate is not None:
        d["model_gate"] = {"ok": True, "model_p": gate}
    return d


class AltLegTypeRankingTest(unittest.TestCase):
    def setUp(self):
        self.cfg = v2.load_cfg()

    def test_flag_defaults_on(self):
        self.assertTrue(self.cfg.get("alt_legtype_ranking", True))
        self.assertTrue(v2.alt_legtype_ranking_enabled({}))
        self.assertFalse(v2.alt_legtype_ranking_enabled({"alt_legtype_ranking": False}))

    def test_adjustments_are_confirmed_values(self):
        adj = v2._alt_legtype_adjustments()
        self.assertAlmostEqual(adj["ncaab_total_penalty"], -0.03)
        self.assertAlmostEqual(adj["nba_spread_top10_boost"], 0.0297)

    def test_ncaab_total_penalised_every_tier_and_only_game_totals(self):
        cfg = dict(self.cfg)
        for p in (0.88, 0.93, 0.97):
            l = leg("KXNCAAMBTOTAL-26DEC30TOLMICH-188", "no", 0.90, p)
            self.assertAlmostEqual(v2.alt_legtype_adjustment(l, cfg), -0.03)
        self.assertEqual(v2.alt_legtype_adjustment(leg("KXNBATEAMTOTAL-26DEC30NYKUTA-NYK135", "no", 0.9, 0.95), cfg), 0.0)
        self.assertEqual(v2.alt_legtype_adjustment(leg("KXNCAAMBSPREAD-26DEC30GBOAK-OAK25", "no", 0.9, 0.95), cfg), 0.0)

    def test_nba_spread_boost_only_top10_confidence(self):
        cfg = dict(self.cfg)
        legs = [leg("KXNBASPREAD-26DEC30A%d-AAA%d" % (i, i), "no", 0.90, 0.88 + 0.005 * i) for i in range(10)]
        v2.alt_legtype_prepare(legs, cfg)
        boosted = [l for l in legs if l.get("_alt_legtype_top10")]
        self.assertEqual(len(boosted), 1)
        self.assertAlmostEqual(boosted[0]["model_p"], 0.88 + 0.005 * 9)
        self.assertAlmostEqual(v2.alt_legtype_adjustment(boosted[0], cfg), 0.0297)
        self.assertEqual(v2.alt_legtype_adjustment(legs[0], cfg), 0.0)

    def test_flag_off_disables_adjustments(self):
        cfg = dict(self.cfg, alt_legtype_ranking=False)
        legs = [leg("KXNBASPREAD-26DEC30A%d-AAA%d" % (i, i), "no", 0.90, 0.88 + 0.005 * i) for i in range(10)]
        v2.alt_legtype_prepare(legs, cfg)
        self.assertFalse(any(l.get("_alt_legtype_top10") for l in legs))
        self.assertEqual(v2.alt_legtype_adjustment(leg("KXNCAAMBTOTAL-26DEC30TOLMICH-188", "no", 0.9, 0.95), cfg), 0.0)

    def test_score_changes_by_adjustment_only(self):
        cfg = dict(self.cfg)
        l = leg("KXNCAAMBTOTAL-26DEC30TOLMICH-188", "no", 0.90, 0.93, gate=0.93)
        on = v2.sweet_spot_score(l, cfg)["score"]
        off = v2.sweet_spot_score(l, dict(cfg, alt_legtype_ranking=False))["score"]
        self.assertAlmostEqual(on - off, -0.03, places=5)

    def test_eligibility_unchanged(self):
        cfg = dict(self.cfg)
        cases = [
            leg("KXNCAAMBTOTAL-26DEC30TOLMICH-188", "no", 0.90, 0.84),   # below 85% floor
            leg("KXNCAAMBTOTAL-26DEC30TOLMICH-188", "no", 0.96, 0.97),   # above 0.95 max ask
            leg("KXNCAAMBTOTAL-26DEC30TOLMICH-188", "no", 0.84, 0.93),   # below 85% ask
            leg("KXNCAAMBTOTAL-26DEC30TOLMICH-188", "no", 0.90, 0.93, gate=0.89),  # model_p < ask
            leg("KXNCAAMBTOTAL-26DEC30TOLMICH-188", "yes", 0.90, 0.93),  # existing NCAAB total YES veto
            leg("KXNCAAMBTOTAL-26DEC30TOLMICH-188", "no", 0.90, 0.93, gate=0.93),
            leg("KXNBASPREAD-26DEC30AAA-AAA3", "no", 0.90, 0.93, gate=0.93),
        ]
        for l in cases:
            a = v2.sweet_spot_eligible(copy.deepcopy(l), cfg)
            b = v2.sweet_spot_eligible(copy.deepcopy(l), dict(cfg, alt_legtype_ranking=False))
            self.assertEqual(a, b, l)
        self.assertFalse(v2.sweet_spot_eligible(cases[0], cfg))
        self.assertFalse(v2.sweet_spot_eligible(cases[1], cfg))


class Hybrid3PMBlendTest(unittest.TestCase):
    def _out(self, p=0.90):
        pmf = [0.25, 0.30, 0.22, 0.13, 0.06, 0.03, 0.01]
        return {"model_p": p, "source": "forecast", "player_rec": {"markets": {"player_threes": {"pmf": pmf}}}}

    def test_fallback_when_unavailable(self):
        leg_ = {"ticker": "KXNBA3PTPROT-26DEC30NOPDET-DETDROBINSON55-1", "side": "yes", "player": "Nobody Here"}
        out = self._out()
        res = pm.blend_3pm_hybrid(leg_, out)
        self.assertEqual(res["model_p"], out["model_p"])

    def test_bounded_and_directional(self):
        orig = pm.hybrid_3pm_main_p
        try:
            pm.hybrid_3pm_main_p = lambda player, slate: {"p_over_main": 0.95, "main_line": 1.5, "market_p": 0.5,
                                                         "coverage": 0.7, "line_source": "test", "version": "test"}
            yes = pm.blend_3pm_hybrid({"ticker": "KXNBA3PTPROT-26DEC30NOPDET-X-1", "side": "yes", "player": "A"}, self._out(0.90))
            no = pm.blend_3pm_hybrid({"ticker": "KXNBA3PTPROT-26DEC30NOPDET-X-1", "side": "no", "player": "A"}, self._out(0.90))
            self.assertGreater(yes["model_p"], 0.90)
            self.assertLessEqual(yes["model_p"] - 0.90, pm.HYBRID_3PM_MAX_SHIFT_P + 1e-9)
            self.assertLess(no["model_p"], 0.90)
            self.assertLessEqual(0.90 - no["model_p"], pm.HYBRID_3PM_MAX_SHIFT_P + 1e-9)
            pm.hybrid_3pm_main_p = lambda player, slate: {"p_over_main": 0.01, "main_line": 1.5, "market_p": 0.5,
                                                         "coverage": 0.7, "line_source": "test", "version": "test"}
            yes2 = pm.blend_3pm_hybrid({"ticker": "KXNBA3PTPROT-26DEC30NOPDET-X-1", "side": "yes", "player": "A"}, self._out(0.90))
            self.assertAlmostEqual(0.90 - yes2["model_p"], pm.HYBRID_3PM_MAX_SHIFT_P, places=4)
        finally:
            pm.hybrid_3pm_main_p = orig

    def test_flag_off(self):
        old = os.environ.get(pm.HYBRID_3PM_FLAG_ENV)
        os.environ[pm.HYBRID_3PM_FLAG_ENV] = "0"
        try:
            res = pm.blend_3pm_hybrid({"ticker": "KXNBA3PTPROT-26DEC30NOPDET-X-1", "side": "yes", "player": "A"}, self._out())
            self.assertEqual(res["model_p"], 0.90)
        finally:
            if old is None:
                os.environ.pop(pm.HYBRID_3PM_FLAG_ENV, None)
            else:
                os.environ[pm.HYBRID_3PM_FLAG_ENV] = old

    def test_slate_parse(self):
        self.assertEqual(pm._leg_slate({"ticker": "KXNBA3PTPROT-26DEC30NOPDET-X-1"}), "2026-12-30")

    def test_gate_rule_still_model_ge_ask(self):
        # The blend never bypasses the gate: a blended value below the ask must still fail model_p >= ask.
        orig = pm.hybrid_3pm_main_p
        try:
            pm.hybrid_3pm_main_p = lambda player, slate: {"p_over_main": 0.01, "main_line": 1.5, "market_p": 0.5,
                                                         "coverage": 0.7, "line_source": "test", "version": "test"}
            res = pm.blend_3pm_hybrid({"ticker": "KXNBA3PTPROT-26DEC30NOPDET-X-1", "side": "yes", "player": "A"}, self._out(0.905))
            self.assertLess(res["model_p"], 0.90)
        finally:
            pm.hybrid_3pm_main_p = orig


if __name__ == "__main__":
    unittest.main()
