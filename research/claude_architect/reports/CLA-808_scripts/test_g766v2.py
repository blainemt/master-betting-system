"""Unit tests for g766v2.py against the executed jq reference (fixtures_expected.jsonl).
NOT EXECUTED in the CLA-808 runner (python3 refused). Run: python3 -m unittest test_g766v2 -v
"""
import json
import os
import unittest

import g766v2 as g

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name):
    with open(os.path.join(HERE, name)) as fh:
        return [json.loads(l) for l in fh if l.strip()]


class ParityWithJq(unittest.TestCase):
    def test_fixture_parity(self):
        cands = {r["fx"]: r for r in _load("fixtures_cand.jsonl")}
        exp = {r["fx"]: r for r in _load("fixtures_expected.jsonl")}
        self.assertEqual(set(cands), set(exp))
        keys = ["verdict", "reasons", "shadow", "p_use", "dabble_p", "prot_premium_c",
                "twin_mid_c", "prot_mid_c", "twin_fresh", "inplay", "start_verified"]
        for fx, c in cands.items():
            out = g.g766v2(c)
            for k in keys:
                if k in exp[fx]:
                    e, o = exp[fx][k], out.get(k)
                    if isinstance(e, float) or isinstance(o, float):
                        self.assertAlmostEqual(float(e or 0), float(o or 0), places=6, msg=(fx, k))
                        self.assertEqual(e is None, o is None, msg=(fx, k))
                    else:
                        self.assertEqual(e, o, msg=(fx, k))
            if "excess_premium_c" in exp[fx] and exp[fx]["excess_premium_c"] is not None:
                # jq prints -0 for negative zero; compare numerically
                self.assertAlmostEqual(exp[fx]["excess_premium_c"], out["excess_premium_c"], places=6)


class Rules(unittest.TestCase):
    base = {"stage": "S", "now": 1000, "leg": "KXNBAREBPROT-26DEC28AAABBB-AAAX1-2:yes",
            "sport": "NBA", "series": "KXNBAREBPROT", "side": "yes", "ask": 0.97, "bid": 0.95,
            "start": 5000, "start_src": "odds_api_commence", "inj_label": "Not listed",
            "inj_ts": 900, "inj_changed": False, "twin_src": "placer_get",
            "twin": {"t": 990, "a": 0.95, "b": 0.93}}

    def run_(self, **kw):
        x = dict(self.base)
        x.update(kw)
        return g.g766v2(x)

    def test_pass_96(self):
        self.assertEqual(self.run_()["verdict"], "PASS")

    def test_lt96_always_blocks_even_with_good_twin(self):
        o = self.run_(ask=0.94, bid=0.92, twin={"t": 990, "a": 0.94, "b": 0.92})
        self.assertEqual(o["verdict"], "BLOCK")
        self.assertIn("PROT_YES_LT_96", o["reasons"])
        self.assertIn("TWIN_FLOOR_WOULD_PASS", o["shadow"])

    def test_twin_age_cap_by_source(self):
        o = self.run_(ask=0.93, twin={"t": 900, "a": 0.93, "b": 0.91})  # 100 s > 60 s placer cap
        self.assertIn("NO_FRESH_TWIN", o["reasons"])
        o2 = self.run_(ask=0.93, twin_src="tracker", twin={"t": 900, "a": 0.93, "b": 0.91})
        self.assertNotIn("NO_FRESH_TWIN", o2["reasons"])

    def test_future_twin_quote_not_fresh(self):
        o = self.run_(ask=0.93, twin={"t": 1010, "a": 0.93, "b": 0.91})
        self.assertFalse(o["twin_fresh"])

    def test_inplay_blocks(self):
        self.assertIn("INPLAY_PROT_PRETIP_FAIR", self.run_(start=999)["reasons"])

    def test_unverified_start_blocks(self):
        o = self.run_(start_src="kalshi_occurrence_datetime(unreliable)")
        self.assertIn("START_UNVERIFIED", o["reasons"])

    def test_injury_future_stamp_is_stale(self):
        self.assertEqual(self.run_(inj_ts=2000)["reasons"], ["INJ_SOURCE_STALE"])

    def test_injury_missing_holds(self):
        self.assertEqual(self.run_(inj_ts=None)["verdict"], "HOLD")

    def test_designated_blocks(self):
        self.assertIn("INJURY_DESIGNATED", self.run_(inj_label="Day-To-Day")["reasons"])

    def test_protas_standard_series_is_na(self):
        o = self.run_(series="KXNBAPTS", leg="KXNBAPTS-26DEC28SASPHX-PHXPROTAS9-10:yes")
        self.assertEqual(o["verdict"], "N/A")

    def test_twin_ticker_series_only(self):
        self.assertEqual(g.twin_ticker("KXNBAPTSPROT-26DEC28SASPHX-PHXPROTAS9-10"),
                         "KXNBAPTS-26DEC28SASPHX-PHXPROTAS9-10")

    def test_integer_cent_mid(self):
        o = self.run_(twin={"t": 990, "a": 0.935, "b": 0.915})
        self.assertEqual(o["twin_mid_c"], 93.0)  # 94 + 92 (half-up) / 2

    def test_dabble_p_is_twin_mid_not_prot_ask(self):
        o = self.run_()
        self.assertAlmostEqual(o["dabble_p"], 0.94)
        self.assertAlmostEqual(o["p_use"], 0.97)

    def test_settle_value_scalar(self):
        self.assertEqual(g.settle_value("scalar", 0.9), 0.9)
        self.assertEqual(g.settle_value("no", 0.9), 0.0)


if __name__ == "__main__":
    unittest.main()
