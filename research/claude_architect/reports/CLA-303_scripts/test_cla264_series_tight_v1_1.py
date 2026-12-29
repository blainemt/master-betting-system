#!/usr/bin/env python3
"""Unit tests for cla264_series_tight_v1_1.py. NOT EXECUTED (python3 is refused in the research runner).

Run from the repository root, one command per call:
    python3 research/claude_architect/reports/CLA-303_scripts/test_cla264_series_tight_v1_1.py
    python3 -I research/claude_architect/reports/CLA-303_scripts/test_cla264_series_tight_v1_1.py

Where the expected values come from:
- 40 classifier vectors and nine picker cases: the ones the jq reference passed in CLA-264.
- Monitor statuses, st/cdiff numbers, degenerate keys and rounding edges: jq runs made during the
  CLA-303 desk-check (the jq definitions pasted inline on generated data).
- Parity tests: the files the jq pipeline wrote in ../CLA-264_scripts on Dec 27.
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)  # fix T1: the bare import fails under `python3 -I` or `-m unittest` from the root

import cla264_series_tight_v1_1 as m  # noqa: E402

REF = os.path.normpath(os.path.join(HERE, "..", "CLA-264_scripts"))  # fix T2: jq outputs and vectors live there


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
        with open(os.path.join(REF, "tests", "vectors.json"), encoding="utf-8") as fh:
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
        self.assertEqual(m.jq_round(0.5), 1)
        self.assertEqual(m.jq_round(1.5), 2)
        # jq: (0.49999999999999994|round) is 0; the v1 helper returned 1 (defect D6).
        self.assertEqual(m.jq_round(0.49999999999999994), 0)
        self.assertEqual(m.jq_round(-862.4999999999999), -862)
        self.assertEqual(m.r4((0.92 + 0.89) / 2), 0.905)

    def test_degenerate_tickers_match_jq(self):
        # jq output for the same three rows: game_key null, string + null leaves the string (defect D4).
        a = m.classify({"ticker": "KXNBAGAME", "ask": 0.9, "bid": 0.88})
        self.assertEqual((a["game_key"], a["entity_key"], a["ladder_key"]), (None, "|MONEYLINE", "KXNBAGAME:"))
        b = m.classify({"ticker": "KXNBAPTS-26DEC26PHXDAL", "side": "no", "ask": 0.9, "bid": 0.88})
        self.assertEqual((b["game_key"], b["entity_key"], b["ladder_key"]),
                         ("26DEC26PHXDAL", "26DEC26PHXDAL|", "KXNBAPTS-26DEC26PHXDAL:no"))
        c = m.classify({"ticker": "KXNBAPTS", "side": "yes"})
        self.assertEqual((c["game_key"], c["entity_key"], c["ladder_key"], c["quote_class"]),
                         (None, "|", "KXNBAPTS:yes", "NO_ASK"))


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

    def test_picks_shadow_empty_and_short(self):
        # 15 reference legs cannot make a Dabble slip: NO_SLIP, no legs, no product.
        rows = [dict(_c("T%02d" % i, 0.97, "e%d" % i, "g%d" % (i % 5)), ask=0.98, dabble_ref_ok=True,
                     kalshi_parlay_ok=False, slate_date="2026-12-26", asof_ts="x") for i in range(15)]
        out = m.picks_shadow(rows)
        d16 = out["dabble16_reference"]
        self.assertEqual((d16["status"], d16["n"], d16["legs"], d16["product_p_use"]), ("NO_SLIP", 15, [], None))
        self.assertEqual(out["kalshi_no_one_per_game"]["n"], 0)


class Monitor(unittest.TestCase):
    @staticmethod
    def _legs(n_dates, per_date, hit_every, mid):
        return [{"d": "2026-12-%02d" % (d + 1), "se": "KXNBAPTS", "sd": "no", "mid": mid,
                 "y": 0 if (i % hit_every == 0) else 1}
                for d in range(n_dates) for i in range(per_date)]

    @staticmethod
    def _exact(mid, hits_first3, hits_last3):
        # Six dates of 100 legs; the first three dates have hits_first3 winners, the rest hits_last3.
        return [{"d": "2026-12-0%d" % (d + 1), "se": "KXNBAPTS", "sd": "no", "mid": mid,
                 "y": 1 if i < (hits_first3 if d < 3 else hits_last3) else 0}
                for d in range(6) for i in range(100)]

    def test_insufficient(self):
        self.assertEqual(m.monitor_cells(self._legs(4, 100, 10, 0.9))["KXNBAPTS|no"]["status"], "INSUFFICIENT")
        self.assertEqual(m.monitor_cells(self._legs(6, 40, 10, 0.9))["KXNBAPTS|no"]["status"], "INSUFFICIENT")
        cell = m.monitor_cells(self._legs(6, 100, 10, 0.9))["KXNBAPTS|no"]
        self.assertEqual((cell["n"], cell["dates"], cell["hit"], cell["gap"]), (600, 6, 0.9, 0.0))

    def test_watch_statuses_match_jq(self):
        # Expected values are the jq monitor_cells output on the same generated legs.
        low = m.monitor_cells(self._exact(0.9, 84, 86))["KXNBAPTS|no"]
        self.assertEqual(low, {"n": 600, "dates": 6, "hit": 0.85, "mid": 0.9, "gap": -0.05,
                               "se": 0.0045, "z": -11.18, "status": "WATCH_LOW"})
        high = m.monitor_cells(self._exact(0.85, 91, 93))["KXNBAPTS|no"]
        self.assertEqual(high, {"n": 600, "dates": 6, "hit": 0.92, "mid": 0.85, "gap": 0.07,
                                "se": 0.0045, "z": 15.65, "status": "WATCH_HIGH"})
        ok = m.monitor_cells(self._exact(0.9, 89, 91))["KXNBAPTS|no"]
        self.assertEqual((ok["status"], ok["hit"], ok["gap"], ok["se"]), ("OK", 0.9, 0.0, 0.0045))
        # z of -4.47 but a gap of only -2 points: the 3-point bar keeps it OK.
        small = m.monitor_cells(self._exact(0.9, 87, 89))["KXNBAPTS|no"]
        self.assertEqual((small["status"], small["hit"], small["gap"], small["z"]), ("OK", 0.88, -0.02, -4.47))


class RawMarketAdapter(unittest.TestCase):
    MK = {"ticker": "KXNFLTOTAL-26DEC26WASMIN-65", "status": "active", "yes_bid_dollars": "0.0400",
          "yes_ask_dollars": "0.0600", "no_bid_dollars": "0.9400", "no_ask_dollars": "0.9600",
          "yes_ask_size_fp": "120.00", "yes_bid_size_fp": "3.00"}

    def test_no_side_uses_yes_bid_size(self):
        yes, no = m.kalshi_market_to_sides(self.MK, lead_min=400)
        self.assertEqual((no["ask"], no["bid"], no["ask_size"]), (0.96, 0.94, 3.0))
        self.assertEqual(m.classify(no)["quote_class"], "THIN")
        self.assertEqual(m.classify(yes)["quote_class"], "OUT_OF_BAND")

    def test_status_handling(self):
        _, no_final = m.kalshi_market_to_sides(dict(self.MK, status="finalized", yes_bid_size_fp="50.00"), lead_min=400)
        self.assertEqual(m.classify(no_final)["quote_class"], "IN_PLAY_OR_AT_START")
        _, no_open = m.kalshi_market_to_sides(dict(self.MK, status="open", yes_bid_size_fp="50.00"), lead_min=400)
        self.assertEqual(m.classify(no_open)["quote_class"], "TIGHT")


class PostMortem(unittest.TestCase):
    ROWS = [{"d": "d1", "y": 1, "a": 0.9, "m": 0.88}, {"d": "d1", "y": 0, "a": 0.9, "m": 0.85},
            {"d": "d1", "y": 1, "a": 0.95, "m": 0.94}, {"d": "d2", "y": 1, "a": 0.85, "m": 0.84},
            {"d": "d2", "y": 1, "a": 0.92, "m": 0.9}, {"d": "d3", "y": 0, "a": 0.97, "m": 0.6},
            {"d": "d3", "y": 1, "a": 0.8, "m": 0.79}, {"d": "d3", "y": 1, "a": 0.9, "m": 0.89}]

    def test_st_matches_jq(self):
        # jq st(.m) and st(.a) on the same rows. Two of these means sit on a rounding boundary
        # (0.83625, 0.89875), so the test also checks that sums are taken in jq order (defect D7).
        got = m.postmortem(self.ROWS, price="m", cluster="d")
        self.assertEqual({k: got[k] for k in ("n", "D", "hit", "p", "gap", "se", "brier")},
                         {"n": 8, "D": 3, "hit": 0.75, "p": 0.8363, "gap": -0.0862, "se": 0.0914, "brier": 0.149})
        got = m.postmortem(self.ROWS, price="a", cluster="d")
        self.assertEqual({k: got[k] for k in ("n", "D", "hit", "p", "gap", "se", "brier")},
                         {"n": 8, "D": 3, "hit": 0.75, "p": 0.8988, "gap": -0.1488, "se": 0.0993, "brier": 0.2303})

    def test_cdiff_matches_jq(self):
        got = m.cdiff(self.ROWS, "a", "m", cluster="d")
        self.assertEqual(got["D"], 3)
        self.assertAlmostEqual(got["diff"], 0.08125000000000002, places=12)
        self.assertAlmostEqual(got["se"], 0.06205836561002472, places=12)
        one = m.cdiff([r for r in self.ROWS if r["d"] == "d1"], "a", "m", cluster="d")
        self.assertEqual((one["D"], one["se"]), (1, None))
        self.assertAlmostEqual(one["diff"], 0.027333333333333376, places=12)


class ParityWithJq(unittest.TestCase):
    """The port must reproduce the files the jq pipeline wrote for Dec 27, field by field.
    These read quotes and pre-game fields only; no result of a Dec 27 game is involved."""

    def _need(self, *names):
        paths = [os.path.join(REF, n) for n in names]
        if not all(os.path.exists(p) for p in paths):
            self.skipTest("jq outputs not present in " + REF)
        return paths

    def test_shadow_rows(self):
        quotes, shadow, monitor = self._need("stage_a_quotes_2026-12-27.jsonl",
                                             "shadow_series_tight_2026-12-27.jsonl",
                                             "series_monitor_asof_2026-12-27.json")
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

    def test_series_table(self):
        shadow, table = self._need("shadow_series_tight_2026-12-27.jsonl", "series_table_2026-12-27.json")
        with open(table, encoding="utf-8") as fh:
            want = json.load(fh)
        got = {t["series"]: t for t in m.series_table(m._read_jsonl(shadow))}
        self.assertEqual(sorted(got), sorted(w["series"] for w in want))
        for w in want:
            for key, value in w.items():          # 24 fields, five of them missing from v1 (defect D3)
                with self.subTest(series=w["series"], field=key):
                    self.assertEqual(got[w["series"]].get(key), value)

    def test_picks(self):
        shadow, picks = self._need("shadow_series_tight_2026-12-27.jsonl", "picks_shadow_2026-12-27.json")
        with open(picks, encoding="utf-8") as fh:
            want = json.load(fh)
        got = m.picks_shadow(m._read_jsonl(shadow))
        for key in ("schema", "slate_date", "asof_ts", "note"):
            self.assertEqual(got[key], want[key])
        for name in ("dabble16_reference", "kalshi_no_one_per_game"):
            g, w = got[name], want[name]
            for key in ("status", "n", "skipped_n"):
                with self.subTest(list=name, field=key):
                    self.assertEqual(g[key], w[key])
            self.assertEqual(g["legs"], w["legs"])
            for key in w:
                if key.startswith("product_"):
                    with self.subTest(list=name, field=key):
                        self.assertAlmostEqual(g[key], w[key], places=12)

    def test_monitor_file(self):
        panel, monitor = self._need("panel_cls.jsonl", "series_monitor_asof_2026-12-27.json")
        with open(monitor, encoding="utf-8") as fh:
            want = json.load(fh)
        got = m.monitor_file(m._read_jsonl(panel), "2026-12-27")
        for key in ("schema", "asof_slate", "train_first", "train_last", "rule"):
            self.assertEqual(got[key], want[key])
        self.assertEqual(sorted(got["cells"]), sorted(want["cells"]))
        for cell, w in want["cells"].items():
            for key, value in w.items():
                with self.subTest(cell=cell, field=key):
                    self.assertEqual(got["cells"][cell].get(key), value)

    def test_panel_row(self):
        (panel,) = self._need("panel_cls.jsonl")
        with open(panel, encoding="utf-8") as fh:
            rows = [json.loads(next(fh)) for _ in range(200)]
        for w in rows:
            src = {k: w.get(k) for k in ("l", "se", "sd", "sp", "d", "g", "a", "b", "c", "y", "lead")}
            g = m.classify_panel_row(src)
            for key in ("qc", "w", "mid", "p", "ent"):
                with self.subTest(leg=w["l"], field=key):
                    self.assertEqual(g[key], w[key])


if __name__ == "__main__":
    unittest.main()
