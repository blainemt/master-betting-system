"""Unit tests for cla796_findings_shadow.py. Run from CLA-796_scripts/:
    python3 -m unittest tests.test_cla796
Expected values were produced by the jq reference (cla796_stage.jq) on Dec 28, 2026.
NOT executed in the authoring runner (python3 refused)."""
import json
import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import cla796_findings_shadow as E  # noqa: E402


def load_jsonl(p):
    with open(p) as f:
        return [json.loads(x) for x in f if x.strip()]


class TestShadow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(HERE, "fixture_pool.json")) as f:
            cls.pool = json.load(f)
        cls.cert = load_jsonl(os.path.join(HERE, "fixture_cert.jsonl"))
        cls.rows = E.shadow(cls.pool, cls.cert)
        cls.by = {r["ticker"]: r for r in cls.rows}
        cls.exp = {r["ticker"]: r for r in load_jsonl(os.path.join(HERE, "expected_shadow.jsonl"))}
        with open(os.path.join(HERE, "expected_ticket_dabble.json")) as f:
            cls.exp_td = json.load(f)

    def test_01_parity_with_jq_all_fields(self):
        self.assertEqual(set(self.by), set(self.exp))
        for t, e in self.exp.items():
            got = self.by[t]
            for k, v in e.items():
                if isinstance(v, float):
                    self.assertAlmostEqual(got[k], v, places=6, msg=f"{t}.{k}")
                else:
                    self.assertEqual(got[k], v, msg=f"{t}.{k}")

    def test_02_prot96_tight_passes_at_mid(self):
        r = self.by["FX-PROT96-TIGHT"]
        self.assertEqual((r["audit"], r["p_source"]), ("PASS", "mid"))
        self.assertAlmostEqual(r["p_leg"], 0.965)
        self.assertAlmostEqual(r["model_clip"], 0.95)

    def test_03_prot_below_96_warns(self):
        self.assertIn("WARN_PROT_BELOW_96", self.by["FX-PROT93"]["flags"])
        self.assertAlmostEqual(self.by["FX-PROT93"]["p_ask_haircut"], 0.8894)

    def test_04_exact_5c_is_wide(self):
        self.assertIn("WARN_WIDE_QUOTE", self.by["FX-PROT99-WIDE"]["flags"])

    def test_05_ncaab_and_unprotected_yes_block(self):
        self.assertEqual(self.by["FX-TAIL-NCAAB"]["audit"], "BLOCK")
        self.assertEqual(self.by["FX-UNPROT-YES"]["flags"], ["BLOCK_UNPROT_YES_PROP"])

    def test_06_no_bid_uses_haircut_and_is_not_wide(self):
        r = self.by["FX-TAIL-NOBID"]
        self.assertIsNone(r["width"])
        self.assertEqual(r["flags"], ["WARN_NO_BID"])
        self.assertAlmostEqual(r["p_leg"], 1 - 1.13 * 0.07, places=4)

    def test_07_live_leg_is_info_only(self):
        self.assertEqual(self.by["FX-TAIL-LIVE"]["audit"], "PASS")

    def test_08_tickets(self):
        nb = [r for r in self.rows if r["audit"] != "BLOCK"]
        ps = [r for r in self.rows if r["audit"] == "PASS" and r["phase"] == "pregame"]
        self.assertEqual(E.ticket(nb), self.exp_td["ticket_all_nonblock"])
        self.assertEqual(E.ticket(ps), self.exp_td["ticket_pass"])
        self.assertEqual(E.ticket(self.rows)["verdict"], "BLOCK")

    def test_09_dabble_short_slate_no_slip(self):
        self.assertEqual(E.dabble16(self.rows), self.exp_td["dabble"])

    def test_10_dabble_exactly_16_and_caps(self):
        legs = [{"ticker": f"T{i}", "game_key": f"G{i % 8}", "player": f"P{i % 20}", "phase": "pregame",
                 "audit": "PASS", "p_leg": 0.99 - i * 0.001} for i in range(40)]
        out = E.dabble16(legs, gcap=3)
        self.assertEqual((out["status"], out["n_legs"], len(out["legs"])), ("OK", 16, 16))
        games = {}
        for t in out["legs"]:
            g = legs[int(t[1:])]["game_key"]
            games[g] = games.get(g, 0) + 1
        self.assertLessEqual(max(games.values()), 3)

    def test_11_wilson_all_hit(self):
        self.assertAlmostEqual(E.wilson_lb(1.0, 39), 39 / (39 + 1.645 ** 2), places=9)
        self.assertAlmostEqual(round(E.wilson_lb(1.0, 39), 3), 0.935)

    def test_12_cert_table_golden_cell(self):
        rows = [{"m": f"M{i}", "s": "yes", "a": 0.97, "y": 1, "g": f"g{i % 25}", "d": "2026-12-20",
                 "sp": "nba", "cls": "PROT_YES"} for i in range(44)]
        rows.append({"m": "M0", "s": "yes", "a": 0.97, "y": 0, "g": "g0", "d": "2026-12-20", "sp": "nba", "cls": "PROT_YES"})
        rows.append({"m": "LATE", "s": "yes", "a": 0.97, "y": 1, "g": "gx", "d": "2026-12-27", "sp": "nba", "cls": "PROT_YES"})
        ct = E.cert_table(rows)
        self.assertEqual(len(ct), 1)
        c = ct[0]
        self.assertEqual((c["n"], c["hit"], c["deff_used"]), (44, 1.0, 1.09))  # dup dropped, Dec 27 sealed
        self.assertAlmostEqual(c["cert_lb"], round(E.wilson_lb(1.0, 44 / 1.09), 3))

    def test_13_haircut_and_logloss(self):
        legs = [{"a": 0.9, "y": 1}, {"a": 0.9, "y": 0}, {"a": 0.8, "y": 1}, {"a": None, "y": 0}]
        self.assertAlmostEqual(E.haircut_fit(legs), 1 / 0.3)
        win = [{"a": 0.9, "y": 1}, {"a": 0.9, "y": 1}]
        self.assertAlmostEqual(E.ticket_clean_logloss(win, lambda l: l["a"]), -2 * math.log(0.9))
        lose = [{"a": 0.9, "y": 1}, {"a": 0.9, "y": 0}]
        self.assertAlmostEqual(E.ticket_clean_logloss(lose, lambda l: l["a"]), -math.log(1 - 0.81))

    def test_14_r4_matches_jq_rounding(self):
        self.assertEqual(E.r4(0.96 - 0.91), 0.05)
        self.assertEqual(E.r4((0.99 + 0.94) / 2), 0.965)


if __name__ == "__main__":
    unittest.main()
