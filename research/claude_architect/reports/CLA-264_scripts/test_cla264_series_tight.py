#!/usr/bin/env python3
"""Unit tests for cla264_series_tight.py. NOT EXECUTED in the research runner.

Run from this folder:  python3 -m unittest test_cla264_series_tight -v

The classifier vectors and the nine picker cases are the ones the jq reference passed
(40 of 40 and 9 of 9). The parity test compares the port with the jq shadow file.
"""
import json
import os
import unittest

import cla264_series_tight as m

HERE = os.path.dirname(os.path.abspath(__file__))


def _c(ticker, p, entity, game, **extra):
    row = {"ticker": ticker, "side": "no", "p_use": p, "entity_key": entity, "game_key": game, "eligible": True}
    row.update(extra)
    return row


def _mk(n, n_games):
    return [_c("T%02d" % i, 0.98 - i * 0.001, "e%d" % i, "g%d" % (i % n_games)) for i in range(n)]


def _tickers(res):
    return [x["ticker"] for x in res["legs"]]


def _skips(res):
    return ["%s:%s" % (s["ticker"], s["why"]) for s in res["skipped"]]


class ClassifierVectors(unittest.TestCase):
    def test_vectors(self):
        with open(os.path.join(HERE, "tests", "vectors.json"), encoding="utf-8") as fh:
            vectors = json.load(fh)
        self.assertEqual(len(vectors), 40)
        for v in vectors:
            got = m.classify(v["in"])
            for key, want in v["exp"].items():
                with self.subTest(vector=v["id"], field=key):
                    self.assertEqual(got.get(key), want)

    def test_rounding_matches_jq(self):
        self.assertEqual(m.jq_round(2.5), 3)
        self.assertEqual(m.jq_round(-2.5), -3)
        self.assertEqual(m.r4((0.92 + 0.89) / 2), 0.905)


class Picker(unittest.TestCase):
    def test_p1_one_per_entity_two_per_game(self):
        rows = [_c("A1", 0.97, "e1", "g1"), _c("A2", 0.96, "e1", "g1"), _c("B1", 0.95, "e2", "g1"),
                _c("C1", 0.94, "e3", "g1"), _c("D1", 0.93, "e4", "g2")]
        res = m.pick(rows, 3, 2, False)
        self.assertEqual(_tickers(res), ["A1", "B1", "D1"])
        self.assertEqual(_skips(res), ["A2:entity_already_used", "C1:game_cap"])

    def test_p2_exposure_cap_switches_player(self):
        rows = [_c("A1", 0.98, "e1", "g1", at_cap=True), _c("A2", 0.95, "e1", "g1"),
                _c("B1", 0.94, "e2", "g1"), _c("C1", 0.93, "e3", "g2")]
        res = m.pick(rows, 2, 4, False)
        self.assertEqual(_tickers(res), ["B1", "C1"])
        self.assertEqual(_skips(res), ["A1:exposure_cap", "A2:cap_switch_entity"])

    def test_p3_fifteen_legs_is_no_slip(self):
        res = m.pick(_mk(15, 5), 16, 4, True)
        self.assertEqual((res["status"], res["reason"], res["n"], res["legs"]), ("NO_SLIP", "eligible_legs_short", 15, []))

    def test_p4_twenty_legs_gives_exactly_sixteen(self):
        res = m.pick(_mk(20, 5), 16, 4, True)
        self.assertEqual((res["status"], res["n"]), ("OK", 16))
        self.assertEqual((_tickers(res)[0], _tickers(res)[-1]), ("T00", "T15"))

    def test_p5_one_per_game(self):
        res = m.pick([_c("A1", 0.97, "e1", "g1"), _c("B1", 0.96, "e2", "g1"), _c("C1", 0.95, "e3", "g2")], 2, 1, False)
        self.assertEqual(_tickers(res), ["A1", "C1"])
        self.assertEqual(_skips(res), ["B1:game_cap"])

    def test_p6_ineligible_row_ignored(self):
        res = m.pick([_c("X", 0.99, "e0", "g0", eligible=False), _c("A1", 0.9, "e1", "g1")], 1, 1, False)
        self.assertEqual((_tickers(res), _skips(res)), (["A1"], []))

    def test_p7_tie_breaks_on_ticker(self):
        res = m.pick([_c("B", 0.95, "e2", "g2"), _c("A", 0.95, "e1", "g1")], 1, 1, False)
        self.assertEqual(_tickers(res), ["A"])

    def test_p8_game_cap_can_make_sixteen_impossible(self):
        res = m.pick(_mk(30, 3), 16, 4, True)
        self.assertEqual((res["status"], res["n"]), ("NO_SLIP", 12))

    def test_p9_sixteen_across_six_games(self):
        res = m.pick(_mk(30, 6), 16, 4, True)
        self.assertEqual((res["status"], res["n"]), ("OK", 16))
        counts = {}
        for leg in res["legs"]:
            counts[leg["game_key"]] = counts.get(leg["game_key"], 0) + 1
        self.assertEqual([counts[g] for g in sorted(counts)], [3, 3, 3, 3, 2, 2])


class Monitor(unittest.TestCase):
    def test_statuses(self):
        def legs(n_dates, per_date, hit_every, mid):
            return [{"d": "2026-12-%02d" % (d + 1), "se": "KXNBAPTS", "sd": "no", "mid": mid,
                     "y": 0 if (i % hit_every == 0) else 1}
                    for d in range(n_dates) for i in range(per_date)]
        self.assertEqual(m.monitor_cells(legs(4, 100, 10, 0.9))["KXNBAPTS|no"]["status"], "INSUFFICIENT")
        self.assertEqual(m.monitor_cells(legs(6, 40, 10, 0.9))["KXNBAPTS|no"]["status"], "INSUFFICIENT")
        cell = m.monitor_cells(legs(6, 100, 10, 0.9))["KXNBAPTS|no"]
        self.assertEqual((cell["n"], cell["dates"], cell["hit"], cell["gap"]), (600, 6, 0.9, 0.0))


class RawMarketAdapter(unittest.TestCase):
    def test_no_side_uses_yes_bid_size(self):
        mk = {"ticker": "KXNFLTOTAL-26DEC26WASMIN-65", "status": "active", "yes_bid_dollars": "0.0400",
              "yes_ask_dollars": "0.0600", "no_bid_dollars": "0.9400", "no_ask_dollars": "0.9600",
              "yes_ask_size_fp": "120.00", "yes_bid_size_fp": "3.00"}
        yes, no = m.kalshi_market_to_sides(mk, lead_min=400)
        self.assertEqual((no["ask"], no["bid"], no["ask_size"]), (0.96, 0.94, 3.0))
        self.assertEqual(m.classify(no)["quote_class"], "THIN")
        self.assertEqual(m.classify(yes)["quote_class"], "OUT_OF_BAND")


class ParityWithJq(unittest.TestCase):
    """The port must reproduce the jq shadow file for Dec 27 field by field."""

    def test_shadow_rows(self):
        quotes = os.path.join(HERE, "stage_a_quotes_2026-12-27.jsonl")
        shadow = os.path.join(HERE, "shadow_series_tight_2026-12-27.jsonl")
        monitor = os.path.join(HERE, "series_monitor_asof_2026-12-27.json")
        if not all(os.path.exists(p) for p in (quotes, shadow, monitor)):
            self.skipTest("jq outputs not present")
        with open(monitor, encoding="utf-8") as fh:
            mon = json.load(fh)
        got = {(r["ticker"], r["side"]): r for r in m.build_shadow_rows(m._read_jsonl(quotes), mon, "2026-12-27T08:15:00")}
        want = m._read_jsonl(shadow)
        self.assertEqual(len(got), len(want))
        self.assertEqual(len(want), 1295)
        for w in want:
            g = got[(w["ticker"], w["side"])]
            for key, value in w.items():
                with self.subTest(ticker=w["ticker"], side=w["side"], field=key):
                    self.assertEqual(g.get(key), value)


if __name__ == "__main__":
    unittest.main()
