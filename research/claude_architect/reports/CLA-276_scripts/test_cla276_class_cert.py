#!/usr/bin/env python3
"""Unit tests for cla276_class_cert.py.

NOT EXECUTED in the research runner (python3 was refused there). The golden files in
tests/ were produced by the jq stages, so a pass here means the Python port matches the
jq reference on the fixtures.

    python3 test_cla276_class_cert.py
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import cla276_class_cert as cc  # noqa: E402

ASOF = "2026-01-06"
TOL = 1e-9


def load(name):
    with open(os.path.join(HERE, "tests", name)) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


class Base(unittest.TestCase):
    def assert_same(self, got, want, path="$"):
        if isinstance(want, dict):
            self.assertIsInstance(got, dict, path)
            self.assertEqual(sorted(got.keys()), sorted(want.keys()), path)
            for k in want:
                self.assert_same(got[k], want[k], path + "." + k)
        elif isinstance(want, list):
            self.assertIsInstance(got, (list, tuple), path)
            self.assertEqual(len(got), len(want), path)
            for i, (g, w) in enumerate(zip(got, want)):
                self.assert_same(g, w, "%s[%d]" % (path, i))
        elif is_num(want):
            self.assertTrue(is_num(got), "%s: %r is not a number" % (path, got))
            self.assertLessEqual(abs(got - want), TOL, "%s: %r != %r" % (path, got, want))
        else:
            self.assertEqual(got, want, path)


class GoldenParity(Base):
    @classmethod
    def setUpClass(cls):
        cls.ledger = load("fx_ledger.jsonl")
        cls.cand = load("fx_cand.jsonl")
        cls.gold_state = load("golden_cert_state.jsonl")
        cls.gold_legs = load("golden_shadow_legs.jsonl")

    def test_fixture_sizes(self):
        self.assertEqual(len(self.ledger), 304)
        self.assertEqual(len(self.cand), 14)
        self.assertEqual(len(self.gold_state), 12)
        self.assertEqual(len(self.gold_legs), 12)

    def test_state_matches_jq(self):
        got = cc.cert_state(self.ledger, ASOF)
        self.assert_same(got, self.gold_state)

    def test_legs_match_jq(self):
        got = cc.leg_rows(self.gold_state, self.cand, ASOF)
        self.assert_same(got, self.gold_legs)

    def test_end_to_end_matches_jq(self):
        got = cc.leg_rows(cc.cert_state(self.ledger, ASOF), self.cand, ASOF)
        self.assert_same(got, self.gold_legs)

    def test_leg_row_key_order(self):
        got = cc.leg_rows(self.gold_state, self.cand, ASOF)
        self.assertEqual(list(got[0].keys()), list(self.gold_legs[0].keys()))


class DesignedCases(Base):
    @classmethod
    def setUpClass(cls):
        cls.state = {(r["src"], r["keying"], r["cls"]): r
                     for r in cc.cert_state(load("fx_ledger.jsonl"), ASOF) if r["keying"] != "va_hist"}
        cls.legs = {r["ticker"]: r
                    for r in cc.leg_rows(load("golden_cert_state.jsonl"), load("fx_cand.jsonl"), ASOF)}

    def test_certified_class(self):
        s = self.state[("plc", "cs", "nba|NO_PROP")]
        self.assertEqual((s["nd"], s["lam_w"], s["lam_c"]), (5, 87, 87))
        self.assertTrue(s["ok_w"] and s["ok_c"] and s["ok_d"])

    def test_prot_class_stops_at_95(self):
        s = self.state[("plc", "cs", "PROT_YES")]
        self.assertEqual((s["n90"], s["k90"], s["n95"], s["k95"]), (90, 80, 40, 40))
        self.assertEqual((s["lam_w"], s["lam_c"]), (95, 95))
        self.assertFalse(s["ok_w"] or s["ok_c"] or s["ok_d"])

    def test_sparse_class(self):
        s = self.state[("plc", "cs", "nfl|YES_PROP")]
        self.assertEqual(s["nd"], 2)
        self.assertIsNone(s["lam_c"])
        self.assertFalse(s["ok_d"])          # a clean 90c+ record on two dates is still sparse

    def test_no_97c_legs_gives_no_walk_down(self):
        s = self.state[("trk", "cs", "nhl|NO_PROP")]
        self.assertIsNone(s["lam_w"])
        self.assertIsNone(s["lam_c"])
        self.assertFalse(s["ok_c"])
        self.assertTrue(s["ok_d"])           # the direct bound at 90c+ still passes

    def test_core_sports_only_and_null_ask_dropped(self):
        self.assertNotIn("KXOTHER-FX06XXXYYY-XXX", self.legs)
        self.assertNotIn("KXNBAPTS-FX06AAABBB-AAAPNINE9-35", self.legs)
        self.assertEqual(len(self.legs), 12)

    def test_prot_flag_by_price(self):
        low = self.legs["KXNBAPTSPROT-FX06AAABBB-AAAPTWO2-10"]
        high = self.legs["KXNBAPTSPROT-FX06AAABBB-AAAPTHREE3-5"]
        self.assertTrue(low["flag_uncertified_sub95"])
        self.assertEqual(low["cert_reason"], "lb_below_target")
        self.assertEqual(low["consumers"]["prebet_audit"], "info_line")
        self.assertFalse(high["flag_uncertified_sub95"])
        self.assertEqual(high["min_price_c"], 95)

    def test_certified_two_sided_leg(self):
        r = self.legs["KXNBAPTS-FX06AAABBB-AAAPONE1-25"]
        self.assertEqual((r["score_type"], r["score_c"], r["state_src"]), ("mid", 92, "trk"))
        self.assertFalse(r["flag_uncertified_sub95"])
        self.assertEqual(r["min_price_c"], 90)
        self.assertIsNone(r["prot_twin"])
        self.assertEqual(r["dabble_key"], "nba|testplayerone|player_points|25|no")
        self.assertLessEqual(r["va_p0"], r["va_p1"])

    def test_yes_prop_carries_prot_twin(self):
        r = self.legs["KXNBAREB-FX06AAABBB-BBBPFOUR4-4"]
        self.assertEqual(r["leg_class"], "nba|YES_PROP")
        self.assertEqual(r["prot_twin"]["leg_class"], "PROT_YES")
        self.assertEqual(r["prot_twin"]["min_price_c"], 95)

    def test_variants_disagree_on_nhl(self):
        r = self.legs["KXNHLPTS-FX06CCCDDD-CCCPFIVE5-2"]
        self.assertTrue(r["flag_uncertified_sub95"] and r["flag_v0"])
        self.assertFalse(r["flag_v2"])

    def test_sparse_and_unknown_classes(self):
        self.assertEqual(self.legs["KXNFLRECYDS-FX06EEEFFF-EEEPSIX6-25"]["cert_reason"], "sparse")
        unknown = self.legs["KXNHLPTS-FX06CCCDDD-DDDPTEN10-1"]
        self.assertEqual((unknown["cert_reason"], unknown["n_class_dates"], unknown["state_src"]),
                         ("sparse", 0, None))
        line = self.legs["KXNBATOTAL-FX06AAABBB-245"]
        self.assertEqual(line["leg_class"], "nba|LINE_no")
        self.assertIsNone(line["dabble_key"])

    def test_quote_width_rule(self):
        wide = self.legs["KXNBAPTS-FX06AAABBB-AAAPSEVEN7-30"]
        self.assertEqual((wide["score_type"], wide["score_c"], wide["width_c"], wide["state_src"]),
                         ("ask", 95, 7, "plc"))
        self.assertIsNone(wide["mid"])
        self.assertAlmostEqual(wide["p_ref"], 0.94, places=9)
        edge = self.legs["KXNBAPTS-FX06AAABBB-BBBPTWELVE12-32"]
        self.assertEqual((edge["score_type"], edge["score_c"], edge["width_c"]), ("mid", 92, 5))

    def test_below_band_never_flagged(self):
        r = self.legs["KXNBAPTS-FX06AAABBB-AAAPEIGHT8-20"]
        self.assertEqual(r["score_c"], 89)
        self.assertFalse(r["flag_uncertified_sub95"] or r["flag_v0"] or r["flag_v2"])


class Units(unittest.TestCase):
    def test_wilson(self):
        self.assertAlmostEqual(cc.wilson_lb(90, 100), 0.8549, places=3)
        self.assertEqual(cc.wilson_lb(0, 0), 0.0)

    def test_cluster_lb(self):
        self.assertEqual(cc.cluster_lb([]), 0.0)
        self.assertEqual(cc.cluster_lb([(10, 9)]), 0.0)
        self.assertAlmostEqual(cc.cluster_lb([(100, 95), (100, 95), (100, 95)]), 0.95, places=12)
        self.assertLess(cc.cluster_lb([(10, 10), (10, 6), (10, 10)]), 26 / 30)

    def test_walk_down_stops_at_first_failure(self):
        rows = [{"d": d, "ct": ct, "y": 1} for d in ("a", "b", "c") for ct in (99, 98, 97, 96)]
        rows += [{"d": d, "ct": 95, "y": 0} for d in ("a", "b", "c") for _ in range(3)]
        rows += [{"d": d, "ct": 94, "y": 1} for d in ("a", "b", "c") for _ in range(200)]
        cum = cc.cum_by_date(rows)
        self.assertEqual(cc.walk_down(cum, sorted(cum), 0.90, "cl"), 96)
        self.assertIsNone(cc.walk_down(cc.cum_by_date([r for r in rows if r["ct"] < 97]), ["a", "b", "c"], 0.90, "cl"))

    def test_venn_abers(self):
        p0, p1 = cc.venn_abers({180: [100, 90], 190: [100, 95]}, 185)
        self.assertLessEqual(p0, p1)
        self.assertAlmostEqual(p0, 90 / 101, places=12)
        self.assertAlmostEqual(p1, 96 / 101, places=12)

    def test_pav_pools_violators(self):
        blocks = cc.pav([{"x": 1, "n": 10, "k": 9}, {"x": 2, "n": 10, "k": 7}, {"x": 3, "n": 10, "k": 10}])
        self.assertEqual(len(blocks), 2)
        self.assertAlmostEqual(blocks[0]["k"] / blocks[0]["n"], 0.8, places=12)

    def test_jq_round(self):
        self.assertEqual(cc.jq_round(0.5), 1)
        self.assertEqual(cc.jq_round(2.5), 3)
        self.assertEqual(cc.jq_round(-2.5), -3)
        self.assertEqual(cc.r3(0.9255), 0.926)
        self.assertIsNone(cc.r3(None))

    def test_classes(self):
        self.assertEqual(cc.k5(True, "KXNBAREBPROT", "yes"), "PROT_YES")
        self.assertEqual(cc.k5(False, "KXNHLTOTAL", "yes"), "LINE_yes")
        self.assertEqual(cc.k5(False, "KXNFLTD", "yes"), "YES_PROP")
        self.assertEqual(cc.class_cs("nba", "PROT_YES"), "PROT_YES")
        self.assertEqual(cc.class_cs("nhl", "NO_PROP"), "nhl|NO_PROP")

    def test_ledger_row_filters(self):
        self.assertIsNone(cc.ledger_row("plc", "2026-01-01", "nba", "no", "KXNBAPTS", False, 0.45, None, 1, "g"))
        self.assertIsNone(cc.ledger_row("trk", "2026-01-01", "nba", "no", "player_points", False, 0.95, 0.90, 1, "g"))
        row = cc.ledger_row("trk", "2026-01-01", "nba", "no", "player_points", False, 0.93, 0.925, 1, "g")
        self.assertEqual((row["p"], row["ct"], row["cs"]), (0.925, 92, "nba|NO_PROP"))

    def test_kelly(self):
        self.assertLess(cc.kelly_fraction(0.02, 40), 0)
        self.assertAlmostEqual(cc.kelly_fraction(0.05, 40), 1 / 39, places=12)
        self.assertIsNone(cc.kelly_fraction(0.5, 1))

    def test_ticket_kelly_audit_never_sizes_up(self):
        a = cc.ticket_kelly_audit([0.95] * 5, [0.94] * 5, 2.0)
        self.assertAlmostEqual(a["prod_ask"], 0.95 ** 5, places=12)
        self.assertTrue(a["kelly_positive_ask"])
        self.assertEqual(a["action"], "flat_stake_only")
        b = cc.ticket_kelly_audit([0.9] * 20, [0.89] * 20, 4.0)
        self.assertFalse(b["kelly_positive_ask"] or b["kelly_positive_p_ref"])
        self.assertEqual(b["action"], "flat_stake_only")

    def test_equal_count_shares_ties(self):
        rows = [{"p": 0.97, "y": 1}, {"p": 0.95, "y": 1}, {"p": 0.95, "y": 0}, {"p": 0.93, "y": 1}]
        self.assertEqual(cc.equal_count_top_n(rows, 0), 0)
        self.assertAlmostEqual(cc.equal_count_top_n(rows, 1), 1.0, places=12)
        self.assertAlmostEqual(cc.equal_count_top_n(rows, 2), 1.5, places=12)
        self.assertAlmostEqual(cc.equal_count_top_n(rows, 3), 2.0, places=12)
        self.assertAlmostEqual(cc.equal_count_top_n(rows, 4), 3.0, places=12)


if __name__ == "__main__":
    unittest.main()
