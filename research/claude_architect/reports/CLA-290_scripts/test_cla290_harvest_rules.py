"""unittest for cla290_harvest_rules.py. NOT EXECUTED in the parallel runner (python3 refused).

Run from this folder:  python3 -m unittest test_cla290_harvest_rules -v
Fixtures were produced by running the jq stages inline (see README).
"""
import json
import os
import unittest

import cla290_harvest_rules as H

HERE = os.path.dirname(os.path.abspath(__file__))


def jl(name):
    with open(os.path.join(HERE, name)) as f:
        return [json.loads(x) for x in f if x.strip()]


def row(**kw):
    base = {"l": "KXNBAPTS-26DEC20AAABBB-AAAX1-10:yes", "se": "KXNBAPTS", "sd": "yes", "sp": "nba",
            "d": "2026-12-20", "g": "26DEC20AAABBB", "a": 0.93, "b": 0.92, "c": 0.95, "y": 1, "w": 1, "m": 0.925}
    base.update(kw)
    return base


class StageAParity(unittest.TestCase):
    def test_fixture_parity(self):
        fin, fexp = jl("fixtures_in.jsonl"), jl("fixtures_expected.jsonl")
        self.assertEqual(len(fin), len(fexp))
        for r, e in zip(fin, fexp):
            got = H.leg_shadow(r)
            self.assertEqual(list(got.keys()), list(e.keys()), r["l"])
            for k, v in e.items():
                g = got[k]
                if isinstance(v, float) or isinstance(g, float):
                    self.assertIsNotNone(g, (r["l"], k))
                    self.assertIsNotNone(v, (r["l"], k))
                    self.assertAlmostEqual(g, v, delta=1e-9, msg=(r["l"], k))
                else:
                    self.assertEqual(g, v, (r["l"], k))

    def test_prot_haircut_below_96(self):
        s = H.leg_shadow(row(se="KXNBAPTSPROT", a=0.93, b=0.92, m=0.925))
        self.assertAlmostEqual(s["p_fair"], 0.925 - 0.06, delta=1e-12)
        self.assertEqual(s["placement_series"], "KXNBAPTSPROT")

    def test_prot_no_haircut_at_96(self):
        s = H.leg_shadow(row(se="KXNBAREBPROT", a=0.97, b=0.96, m=0.965, c=0.99))
        self.assertAlmostEqual(s["p_fair"], 0.965, delta=1e-12)
        self.assertAlmostEqual(s["p_price"], 0.965, delta=1e-12)

    def test_std_yes_gets_prot_placement_and_no_haircut(self):
        s = H.leg_shadow(row())
        self.assertEqual(s["placement_series"], "KXNBAPTSPROT")
        self.assertAlmostEqual(s["p_fair"], 0.925, delta=1e-12)
        self.assertTrue(s["s3_cell"])

    def test_ask_only_anchor(self):
        s = H.leg_shadow(row(b=None, w=None, m=None))
        self.assertFalse(s["tight"])
        self.assertEqual(s["anchor_src"], "ask_minus_1c")
        self.assertAlmostEqual(s["anchor"], 0.92, delta=1e-12)
        self.assertIsNone(s["ask_haircut_pp"])

    def test_wide_quote_uses_ask_minus_1c(self):
        s = H.leg_shadow(row(a=0.88, b=0.83, w=5, m=0.855))
        self.assertFalse(s["tight"])
        self.assertAlmostEqual(s["anchor"], 0.87, delta=1e-12)

    def test_null_width_with_bid_is_tight_like_jq(self):
        s = H.leg_shadow(row(w=None))
        self.assertTrue(s["tight"])  # jq: null < 5 is true (documented quirk)

    def test_cal_null_p_price_is_anchor(self):
        s = H.leg_shadow(row(c=None))
        self.assertAlmostEqual(s["p_price"], 0.925, delta=1e-12)

    def test_soccer_out_of_scope(self):
        s = H.leg_shadow(row(se="KXEPLGAME", sp="soccer", l="KXEPLGAME-26DEC20ARSCHE-ARS:yes"))
        self.assertFalse(s["scope_ok"])
        self.assertFalse(s["live_ok"])

    def test_ncaab_and_no_ceiling_not_live(self):
        self.assertFalse(H.leg_shadow(row(se="KXNCAAMBTOTAL", sp="ncaab"))["live_ok"])
        s = H.leg_shadow(row(sd="no"))
        self.assertEqual(s["leg_class"], "no_ceiling")
        self.assertFalse(s["live_ok"])

    def test_jround_half_away_from_zero(self):
        self.assertEqual(H.jround(2.5), 3)
        self.assertEqual(H.jround(-2.5), -3)
        self.assertEqual(H.band7(0.955), "96")

    def test_shadow_record_zero_stake(self):
        r = H.shadow_record(row(), {"stake_usd": 5.0, "ticket_id": "T1"})
        self.assertEqual(r["stake_usd"], 0.0)
        self.assertFalse(r["acted_on"])
        self.assertEqual(r["ticket_id"], "T1")


class StageBAndScoring(unittest.TestCase):
    def synth(self):
        rows = []
        for di in range(10):
            d = "2026-12-%02d" % (di + 1)
            for j in range(20):
                rows.append(row(l="L%d_%d:yes" % (di, j), d=d, a=0.92, b=0.91, m=0.915, c=0.93,
                                y=0 if j < 2 else 1))
        return rows

    def test_asof_map_uses_only_earlier_dates(self):
        out = H.asof_haircut_map(self.synth(), burn_in=7, min_n=100)
        self.assertEqual(len(out), 60)  # dates 8-10, 20 rows each
        for o in out:
            self.assertEqual(o["nb"], 20 * int(o["d"][-2:]) - 20)
            self.assertAlmostEqual(o["hb"], 0.92 - 0.9, delta=1e-12)
            self.assertAlmostEqual(o["p_wf"], 0.9, delta=1e-12)

    def test_score_and_paired_diff(self):
        rows = [{"d": "a", "y": 1, "p": 0.9, "q": 0.8}, {"d": "b", "y": 0, "p": 0.9, "q": 0.8}]
        s = H.score(rows, "p")
        self.assertEqual(s["n"], 2)
        self.assertEqual(s["hit"], 50.0)
        self.assertEqual(s["bias_pp"], -40.0)
        self.assertAlmostEqual(s["brier"], 0.41, delta=1e-12)
        d = H.paired_brier_diff(rows, "p", "q")
        # x = (0.01-0.04, 0.81-0.64) = (-0.03, 0.17); mean 0.07 -> +700 x1e-4; cluster devs -0.1, +0.1
        self.assertAlmostEqual(d["d_brier_x1e4"], 700.0, delta=1e-6)
        self.assertAlmostEqual(d["se_x1e4"], 1000.0, delta=1e-6)

    def test_paired_diff_value(self):
        rows = [{"d": "a", "y": 1, "p": 0.9, "q": 0.8}, {"d": "b", "y": 1, "p": 0.9, "q": 0.8}]
        d = H.paired_brier_diff(rows, "p", "q")
        self.assertAlmostEqual(d["d_brier_x1e4"], -300.0, delta=1e-6)
        self.assertEqual(d["se_x1e4"], 0.0)


class StageCSelectionAudit(unittest.TestCase):
    def test_known_answer(self):
        rows = []
        for di in range(9):
            d = "2026-12-%02d" % (di + 1)
            for se, y_fn in (("KXA", lambda j: 1), ("KXB", lambda j: 0 if j % 2 else 1),
                             ("KXC", lambda j: 1), ("KXD", lambda j: 0)):
                for j in range(20):
                    rows.append({"d": d, "se": se, "sd": "yes", "a": 0.9, "w": 1, "y": y_fn(j)})
        out = H.selection_audit(rows, top_k=1, min_n=100, burn_in=7)
        self.assertEqual(out["folds"], 2)
        self.assertEqual(out["top_fwd"]["n"], 40)
        self.assertEqual(out["top_fwd"]["pp"], 10.0)    # best cell (KXA or KXC, tie keeps key order -> KXC last)
        self.assertEqual(out["bot_fwd"]["pp"], -90.0)   # KXD
        self.assertEqual(out["all_fwd"]["n"], 160)

    def test_gate(self):
        self.assertTrue(H.selection_audit_pass(1.0, -0.8, 0.8, 0.7))
        self.assertFalse(H.selection_audit_pass(-0.8, -0.8, 1.9, 0.5))


class StageDTicketAudit(unittest.TestCase):
    def test_fixture(self):
        with open(os.path.join(HERE, "fixtures_ticket.json")) as f:
            ft = json.load(f)
        t = H.ticket_audit(jl(ft["legs_in"]), ft["fill"])
        for k, v in ft["expected"].items():
            if isinstance(v, list):
                for a, b in zip(t[k], v):
                    self.assertAlmostEqual(a, b, delta=1e-9)
            elif isinstance(v, float):
                self.assertAlmostEqual(t[k], v, delta=1e-9, msg=k)
            else:
                self.assertEqual(t[k], v, k)
        self.assertIn("BLOCK_PROT_MISSING", t["verdict_flags"])
        self.assertIn("FLAG_NO_CEILING", t["verdict_flags"])
        self.assertEqual(t["stake_usd"], 0.0)

    def test_uses_p_fair_not_p_price(self):
        legs = [row(c=0.5)]  # p_price would be 0.5, p_fair is the mid
        t = H.ticket_audit(legs)
        self.assertAlmostEqual(t["p_ticket_fair"], 0.925, delta=1e-12)


class StageEDabble(unittest.TestCase):
    def load(self):
        with open(os.path.join(HERE, "fixtures_dabble.json")) as f:
            return json.load(f)

    def test_fixture_exactly_16(self):
        fd = self.load()
        picks = H.dabble16(fd["candidates"], per_game=fd["per_game"])
        self.assertEqual(len(picks), 16)
        self.assertEqual([c["leg"] for c in picks], fd["expected_picks"])
        self.assertEqual(len({H._pk(c) for c in picks}), 16)

    def test_fifteen_raises(self):
        fd = self.load()
        with self.assertRaises(ValueError):
            H.dabble16(fd["candidates"][:15], per_game=99)

    def test_capped_player_skipped_not_tighter_rung(self):
        fd = self.load()
        picks = [c["leg"] for c in H.dabble16(fd["candidates"], per_game=fd["per_game"], caps={"P00": True})]
        self.assertFalse(any("-P00-" in p for p in picks))
        self.assertIn("KXNBAPTS-26DEC20G1-P3-13:yes", picks)


if __name__ == "__main__":
    unittest.main()
