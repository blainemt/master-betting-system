#!/usr/bin/env python3
"""Unit tests for tt_shadow.py (CLA-285). Written against the jq stages; NEVER EXECUTED
in the runner (Python refused). Run: python3 test_tt_shadow.py"""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tt_shadow as T  # noqa: E402


def sig(x):
    return 1.0 / (1.0 + math.exp(-x))


def logit(p):
    return math.log(p / (1 - p))


class Pricing(unittest.TestCase):
    def test_american(self):
        self.assertAlmostEqual(T.american_to_implied(-110), 110 / 210, places=12)
        self.assertAlmostEqual(T.american_to_implied(150), 0.4, places=12)

    def test_power_symmetric(self):
        io = T.american_to_implied(-110)
        self.assertAlmostEqual(T.power_devig(io, io), 0.5, places=9)

    def test_power_vs_proportional_favourite(self):
        io, iu = T.american_to_implied(-400), T.american_to_implied(300)
        # power devig pushes more probability to the favourite than proportional
        self.assertGreater(T.power_devig(io, iu), T.proportional_devig(io, iu))
        self.assertLess(T.power_devig(io, iu), io)

    def test_book_prob_one_sided(self):
        p, src, n = T.book_prob_over({"fd": {"o": 150, "u": None}})
        self.assertAlmostEqual(p, 0.4 / 1.07, places=12)
        self.assertEqual((src, n), ("one_sided_raw", 1))

    def test_book_prob_two_way_median(self):
        books = {"a": {"o": -110, "u": -110}, "b": {"o": -110, "u": -110}, "c": {"o": 200, "u": None}}
        p, src, n = T.book_prob_over(books)
        self.assertAlmostEqual(p, 0.5, places=9)
        self.assertEqual((src, n), ("two_way_power", 2))

    def test_calibrate(self):
        ro = 0.95
        yes = T.calibrate_one_sided(ro, "yes")
        self.assertAlmostEqual(yes, sig(logit(0.95) + T.DELTA["yes"]), places=12)
        no = T.calibrate_one_sided(0.10, "no")
        self.assertAlmostEqual(no, 1 - sig(logit(0.10) + T.DELTA["no"]), places=12)
        # both deltas are negative: the raw one-sided Over price overstates the Over
        self.assertLess(yes, ro)
        self.assertGreater(no, 0.90)


class Names(unittest.TestCase):
    def test_ticker(self):
        P = T.parse_kalshi_prop_ticker("KXNBAREBPROT-26DEC21DENLAC-DENJMURRAY27-8")
        self.assertEqual(P, {"fam": "rebounds", "prot": True, "d": "2026-12-21",
                             "code": "denjmurray", "n": 8})
        P2 = T.parse_kalshi_prop_ticker("KXNBA3PT-26DEC26DETCHI-DETDJENKINS24-1")
        self.assertEqual((P2["fam"], P2["prot"], P2["n"]), ("threes", False, 1))
        self.assertIsNone(T.parse_kalshi_prop_ticker("KXNBASPREAD-26DEC21DENLAC-DEN5")["fam"])

    def test_name_keys(self):
        self.assertEqual(T.name_keys("Jaren Jackson Jr."), {"jjackson"})
        self.assertEqual(T.name_keys("Shai Gilgeous-Alexander"), {"sgilgeousalexander"})
        self.assertEqual(T.name_keys("Karl-Anthony Towns"), {"ktowns"})
        self.assertEqual(T.name_keys("Nene"), set())

    def _row(self, pl, kind="close", nb2=0, nb1=1):
        k = sorted(T.name_keys(pl))
        return {"d": "2026-12-16", "fam": "points", "n": 15, "kind": kind,
                "k1": k[0], "k2": k[-1], "pl": pl, "p2": None, "pw2": None,
                "nb2": nb2, "p1": 0.5, "nb1": nb1, "snap": 100, "tip": 200}

    def test_match_and_ambiguity(self):
        idx = T.BookIndex()
        idx.add(self._row("Jamal Murray"))
        hit, amb = T.match_book(idx, "KXNBAPTS-26DEC16DENLAC-DENJMURRAY27-15")
        self.assertFalse(amb)
        self.assertEqual(hit["close"]["pl"], "Jamal Murray")
        idx2 = T.BookIndex()
        idx2.add(self._row("Davion Mitchell"))
        idx2.add(self._row("Donovan Mitchell"))
        hit2, amb2 = T.match_book(idx2, "KXNBAPTS-26DEC16CLEORL-CLEDMITCHELL45-15")
        self.assertIsNone(hit2)
        self.assertTrue(amb2)

    def test_index_keeps_more_books(self):
        idx = T.BookIndex()
        idx.add(self._row("Jamal Murray", nb1=1))
        idx.add(self._row("Jamal Murray", nb1=3))
        self.assertEqual(idx.bk["2026-12-16|points|15|jmurray"]["close"]["nb1"], 3)


class Legs(unittest.TestCase):
    def test_prot_agree_and_warn(self):
        close = {"snap": 1000, "kind": "close", "nb2": 0, "pw2": None, "p1": 0.99 / 1.07, "nb1": 2}
        L = T.tt_leg({"ticker": "KXNBAASTPROT-26DEC23BOSIND-BOSDWHITE9-2", "side": "yes",
                      "ask": 0.92, "bid": None}, book_row_close=close)
        self.assertEqual(L["leg_class"], "prot_yes")
        self.assertAlmostEqual(L["tt_book_p"], T.calibrate_one_sided(0.99, "yes"), places=12)
        self.assertTrue(L["tt_prot_book_agree"])
        self.assertFalse(L["tt_prot_book_warn"])
        self.assertEqual(L["p_leg"], 0.92)
        close2 = dict(close, p1=0.90 / 1.07)
        L2 = T.tt_leg({"ticker": "KXNBAASTPROT-26DEC23BOSIND-BOSDWHITE9-2", "side": "yes",
                       "ask": 0.92, "bid": None}, book_row_close=close2)
        self.assertTrue(L2["tt_prot_book_warn"])
        self.assertTrue(L2["tt_book_disagree"] == (L2["tt_edge_pp"] <= -3))
        L3 = T.tt_leg({"ticker": "KXNBAASTPROT-26DEC23BOSIND-BOSDWHITE9-2", "side": "yes",
                       "ask": 0.97, "bid": None}, book_row_close=close2)
        self.assertFalse(L3["tt_prot_book_warn"])  # 96c+ is outside the warn band
        self.assertFalse(L3["tt_prot_book_agree"])

    def test_asof_choice(self):
        op = {"snap": 100, "kind": "open", "nb2": 1, "pw2": 0.40, "p1": None, "nb1": 0}
        cl = {"snap": 500, "kind": "close", "nb2": 1, "pw2": 0.30, "p1": None, "nb1": 0}
        leg = {"ticker": "KXNBAPTS-26DEC16DENLAC-DENJMURRAY27-25", "side": "no", "ask": 0.62, "bid": 0.60}
        L = T.tt_leg(leg, op, cl, quote_ts=300)
        self.assertEqual(L["tt_book_kind"], "open")
        self.assertTrue(L["tt_book_asof"])
        self.assertAlmostEqual(L["tt_book_p"], 0.60, places=12)
        self.assertAlmostEqual(L["tt_mid"], 0.61, places=12)
        self.assertAlmostEqual(L["tt_book_age_min"], 200 / 60.0, places=12)
        L2 = T.tt_leg(leg, None, cl, quote_ts=300, require_asof=True)
        self.assertIsNone(L2["tt_book_p"])

    def test_band(self):
        self.assertEqual([T.band(x) for x in (0.2, 0.3, 0.55, 0.85, 0.9, 0.95)],
                         ["lt30", "30-50", "50-70", "70-90", "90-95", "95+"])


class Ticket(unittest.TestCase):
    def test_lint(self):
        legs = [T.tt_leg({"ticker": "KXNBAPTS-26DEC26PHXDAL-DALMJOHNSON14-20", "side": "yes", "ask": 0.9, "bid": 0.88}),
                T.tt_leg({"ticker": "KXNCAAMBGAME-26DEC03CBUUCSD-UCSD", "side": "yes", "ask": 0.88, "bid": 0.87}),
                T.tt_leg({"ticker": "KXNBAREBPROT-26DEC21DENLAC-DENJMURRAY27-8", "side": "yes", "ask": 0.95, "bid": None})]
        tk = T.tt_ticket(legs, 2.5, protected_picks=False)
        lint = " ".join(tk["lint"])
        self.assertIn("PROTECTED_PICKS_OFF", lint)
        self.assertIn("YES_PROP_NOT_PROT:KXNBAPTS", lint)
        self.assertIn("NCAAB_ON_KALSHI:KXNCAAMBGAME", lint)
        self.assertNotIn("YES_PROP_NOT_PROT:KXNBAREBPROT", lint)
        self.assertAlmostEqual(tk["product_of_asks"], 0.9 * 0.88 * 0.95, places=12)
        self.assertAlmostEqual(tk["p_all_mid"], 0.89 * 0.875 * 0.95, places=12)
        self.assertEqual(tk["stake_usd"], 2.5)
        self.assertEqual(tk["verdict"], "SHADOW_ONLY")
        self.assertAlmostEqual(tk["kappa"][0], math.log(0.9) / math.log(0.89), places=12)
        self.assertAlmostEqual(tk["kappa"][2], 1.0, places=12)  # no bid: p_leg = ask


class Dabble(unittest.TestCase):
    def _c(self, k, g, p):
        return {"ticker": "L%02d" % k, "game_id": "G%02d" % g, "p_leg": p, "sport": "nba"}

    def test_no_slip(self):
        cands = [self._c(i, i, 0.9) for i in range(15)]
        self.assertEqual(T.tt_dabble16(cands)["status"], "NO_SLIP")

    def test_sixteen_one_per_game_first(self):
        cands = [self._c(2 * g + j, g, 0.80 + 0.01 * g + 0.001 * j) for g in range(10) for j in range(2)]
        s = T.tt_dabble16(cands)
        self.assertEqual(s["status"], "SLIP")
        self.assertEqual(s["n_legs"], 16)
        self.assertEqual(len({c["game_id"] for c in s["legs"][:10]}), 10)
        # the four left out are the second legs of the four lowest games
        out = {c["ticker"] for c in cands} - {c["ticker"] for c in s["legs"]}
        self.assertEqual(out, {"L00", "L02", "L04", "L06"})


class Score(unittest.TestCase):
    def test_scorecard(self):
        rows = [{"tt_book_agree": True, "result": y, "ask": 0.9, "p_leg": 0.9, "tt_book_p": 0.95,
                 "slate_date": d} for d, y in (("d1", 1), ("d1", 0), ("d2", 1), ("d2", 1))]
        sc = T.scorecard(rows)["flags"]["tt_book_agree"]
        self.assertEqual((sc["n"], sc["hits"], sc["dates"]), (4, 3, 2))
        self.assertAlmostEqual(sc["hit_minus_ask_pp"], -15.0, places=9)
        self.assertAlmostEqual(sc["se_pp"], 25.0, places=9)
        self.assertAlmostEqual(sc["brier_p_leg"], (3 * 0.01 + 0.81) / 4, places=12)
        self.assertAlmostEqual(sc["brier_book"], (3 * 0.0025 + 0.9025) / 4, places=12)
        self.assertEqual(T.scorecard(rows)["flags"]["tt_edge_buy"], {"n": 0})


if __name__ == "__main__":
    unittest.main()
