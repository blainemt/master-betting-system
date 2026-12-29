"""Unit tests for cla283_picks_site_features.py (NOT executed: python3 was refused in the runner).

Run from this folder:  python3 -m unittest test_cla283_picks_site_features -v
fixtures_expected.jsonl is the output of stage_a_cards.jq run on fixtures_in.jsonl.
"""
import json
import os
import unittest

import cla283_picks_site_features as m

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name):
    with open(os.path.join(HERE, name)) as f:
        return [json.loads(x) for x in f if x.strip()]


def _eq(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b or a == b and type(a) == type(b)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) < 1e-9
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    return a == b


class TestStageA(unittest.TestCase):
    def test_fixture_parity_with_jq(self):
        ins, exp = _load("fixtures_in.jsonl"), _load("fixtures_expected.jsonl")
        self.assertEqual(len(ins), len(exp))
        self.assertGreaterEqual(len(ins), 30)
        for i, (row, want) in enumerate(zip(ins, exp)):
            got = m.build_card(row)
            self.assertEqual(set(got), set(want), "row %d keys" % i)
            for k in want:
                self.assertTrue(_eq(got[k], want[k]), "row %d field %s: got %r want %r" % (i, k, got[k], want[k]))

    def test_branch_coverage(self):
        exp = _load("fixtures_expected.jsonl")
        tiers = {c["tier"] for c in exp}
        for t in ("A_SLOT", "B_PROT_BAND", "C_80S", "D_BELOW_80", "N_NO_CEIL_VETO", "X_NO_ANCHOR"):
            self.assertIn(t, tiers)
        classes = {c["cls"] for c in exp}
        for c in ("PROT_YES", "STD_YES", "NO_CEIL", "GAME_YES", "GAME_NO"):
            self.assertIn(c, classes)
        flags = {f for c in exp for f in c["flags"]}
        for f in ("WIDE_QUOTE", "ASK_ONLY", "INJ_LISTED", "LIGHT_RED", "PROT_BAND_UNDER_96",
                  "NO_CEIL_VETO", "MODEL_GAP_5", "ASK_ABOVE_WORST", "NCAAB_NOT_LIVE", "OUT_OF_SCOPE"):
            self.assertIn(f, flags)

    def test_game_leg_with_stat_is_not_a_prop(self):
        row = {"ticker": "KXNBATOTAL-26DEC25DENGSW-218", "side": "yes", "stat": "TOTAL",
               "sport": "nba", "ask": 0.86, "bid": None, "cal_p": 0.855, "game": "g1"}
        c = m.build_card(row)
        self.assertEqual(c["cls"], "GAME_YES")
        self.assertFalse(c["prot_required"])
        self.assertEqual(c["placement_ticker"], row["ticker"])

    def test_prot_twin_and_haircut(self):
        std = m.build_card({"ticker": "KXNBAREB-26DEC26CHAATL-ATLDDANIELS5-10", "side": "yes",
                            "stat": "reb", "sport": "nba", "ask": 0.93, "bid": 0.91, "unit": "u"})
        self.assertEqual(std["placement_ticker"], "KXNBAREBPROT-26DEC26CHAATL-ATLDDANIELS5-10")
        self.assertEqual(std["tier"], "B_PROT_BAND")
        self.assertAlmostEqual(std["card_p"], 0.92)          # no haircut on the standard mid
        prot = m.build_card({"ticker": "KXNBAREBPROT-26DEC26CHAATL-ATLDDANIELS5-10", "side": "yes",
                             "stat": None, "sport": "nba", "ask": 0.94, "bid": None})
        self.assertAlmostEqual(prot["anchor_p"], 0.93)
        self.assertAlmostEqual(prot["card_p"], 0.87)         # 6c haircut on the PROT quote
        self.assertEqual(prot["tier"], "B_PROT_BAND")

    def test_round_half_away_from_zero(self):
        self.assertEqual(m.jround(2.5), 3.0)
        self.assertEqual(m.jround(-2.5), -3.0)
        self.assertEqual(m.jround(0.5), 1.0)

    def test_max_ask(self):
        self.assertIsNone(m.max_ask_c(None))
        self.assertEqual(m.max_ask_c(0.93), 92)
        self.assertEqual(m.max_ask_c(0.005), 0)


class TestStageE(unittest.TestCase):
    def test_picker_fixture(self):
        with open(os.path.join(HERE, "fixtures_picker.json")) as f:
            fx = json.load(f)
        res = m.select_slots(fx["cards"], fx["caps"])
        self.assertEqual([p["leg"] for p in res["pick"]], fx["expected_pick_legs"])
        self.assertEqual(res["skipped"], fx["expected_skipped"])
        self.assertEqual([p["rank"] for p in res["pick"]], [1, 2, 3, 4])
        # the capped player is switched out entirely: no tighter P1 rung is taken
        self.assertFalse(any(p["leg"].startswith("P1-") for p in res["pick"]))


class TestStageC(unittest.TestCase):
    def test_three_leg_ticket(self):
        cards = [
            {"ticket_id": "T", "slate": "2026-12-20", "cls": "PROT_YES", "sport": "nba", "tier": "A_SLOT", "card_p": 0.97, "result": 1},
            {"ticket_id": "T", "slate": "2026-12-20", "cls": "NO_CEIL", "sport": "nhl", "tier": "N_NO_CEIL_VETO", "card_p": 0.75, "result": 0},
            {"ticket_id": "T", "slate": "2026-12-20", "cls": "GAME_NO", "sport": "nfl", "tier": "X_NO_ANCHOR", "card_p": None, "result": 1},
        ]
        a = m.audit_ticket(cards)
        self.assertEqual((a["n"], a["std"], a["noc"], a["cbb"], a["noslot"], a["low"], a["noanc"], a["miss"]),
                         (3, 0, 1, 0, 2, 1, 1, 1))
        self.assertAlmostEqual(a["pred"], 0.97 * 0.75 * 0.5)
        self.assertEqual((a["surv"], a["surv1"], a["verdict"]), (0, 1, "1_NO_CEIL"))
        cards[0]["sport"] = "cbb"
        self.assertEqual(m.audit_ticket(cards)["verdict"], "3_NCAAB")


class TestDabble(unittest.TestCase):
    def _legs(self, n):
        return [{"unit": "p%d" % i, "game": "g%d" % (i // 3), "p_builder": 0.5 + i / 100} for i in range(n)]

    def test_exactly_16(self):
        pick = m.dabble_rank(self._legs(30))
        self.assertEqual(len(pick), 16)
        self.assertEqual(pick[0]["unit"], "p29")

    def test_raises_on_15(self):
        with self.assertRaises(ValueError):
            m.dabble_rank(self._legs(15))


if __name__ == "__main__":
    unittest.main()
