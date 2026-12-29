#!/usr/bin/env python3
"""Unit tests for cla305_booster_counts_v11.py.

STATUS: NOT EXECUTED. python3 was refused by the runner that wrote CLA-305.
The expected files in this folder are outputs of the executed jq stages, so
the parity tests below will show any divergence between the port and the jq
the first time they run:

    python3 tests/test_cla305_booster_counts_v11.py
"""

import os
import sys
import unittest

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
REPORTS = os.path.dirname(ROOT)
sys.path.insert(0, ROOT)

import cla305_booster_counts_v11 as m  # noqa: E402

PANEL = os.path.join(REPORTS, "CLA-262_scripts", "legs_panel.jsonl")
REPLAY = os.path.join(ROOT, "wave_alloc_replay.jsonl")
CAPPED = "26DEC26DETCHI|DETATHOMPSON9"


def fx(name):
    return m.read_jsonl(os.path.join(TESTS, name))


def by_ticket(rows):
    return {r["ticket"]: r for r in rows}


class Helpers(unittest.TestCase):
    def test_jq_round_is_half_away_from_zero(self):
        self.assertEqual(m.jq_round(0.5), 1)
        self.assertEqual(m.jq_round(2.5), 3)
        self.assertEqual(m.jq_round(-2.5), -3)
        self.assertEqual(m.jq_round(2.4999), 2)

    def test_min_by_first_and_max_by_last(self):
        rows = [{"k": 1, "n": "a"}, {"k": 1, "n": "b"}, {"k": 0, "n": "c"}, {"k": 0, "n": "d"}]
        self.assertEqual(m.min_by_first(rows, lambda r: r["k"])["n"], "c")
        self.assertEqual(m.max_by_last(rows, lambda r: r["k"])["n"], "b")
        self.assertIsNone(m.min_by_first([], lambda r: r))
        self.assertIsNone(m.max_by_last([], lambda r: r))

    def test_jq_order_null_before_numbers_before_strings(self):
        self.assertEqual(sorted([3, "a", None, 1], key=m.jq_key), [None, 1, 3, "a"])

    def test_hash(self):
        # fold 7; x*31 + code point; mod 1000003
        self.assertEqual(m.hsh(""), 7)
        self.assertEqual(m.hsh("A"), (7 * 31 + 65) % 1000003)
        self.assertEqual(m.hsh("AB"), (((7 * 31 + 65) % 1000003) * 31 + 66) % 1000003)

    def test_tonumber(self):
        self.assertEqual(m.tonumber_or_none("12"), 12)
        self.assertEqual(m.tonumber_or_none("12.5"), 12.5)
        self.assertIsNone(m.tonumber_or_none(""))
        self.assertIsNone(m.tonumber_or_none(None))
        self.assertIsNone(m.tonumber_or_none("1.2.3"))


class Stage1(unittest.TestCase):
    def test_parity_with_jq_on_28_quotes(self):
        quotes = fx("fixture_quotes_v11.jsonl")
        exp = fx("fixture_expected_vet_v11.jsonl")
        self.assertEqual(len(quotes), 28)
        self.assertEqual(len(exp), 28)
        for q, e in zip(quotes, exp):
            got = m.vet_v11(q)
            self.assertTrue(m.close(got, e), "%s differs on %s" % (q["tk"], m.diff_keys(got, e)))

    def test_parity_with_jq_on_timed_mlb_game_codes(self):
        quotes = fx("fixture_quotes_v11_timed.jsonl")
        exp = fx("fixture_expected_vet_v11_timed.jsonl")
        self.assertEqual(len(quotes), 3)
        self.assertEqual(len(exp), 3)
        for q, e in zip(quotes, exp):
            got = m.vet_v11(q)
            self.assertTrue(m.close(got, e), "%s differs on %s" % (q["tk"], m.diff_keys(got, e)))

    def test_timed_game_code_keeps_first_team_orientation(self):
        # MLB codes carry a start time after the date: 26SEP23 + 1905 + TBNYY.
        # Without stripping it both teams read as second-listed.
        tb = m.vet_v11({"tk": "KXMLBGAME-26SEP231905TBNYY-TB", "sd": "yes", "a": 0.60, "b": 0.58})
        ny = m.vet_v11({"tk": "KXMLBGAME-26SEP231905TBNYY-NYY", "sd": "yes", "a": 0.42, "b": 0.40})
        self.assertEqual(tb["unit"], ny["unit"])
        self.assertEqual(tb["var"], ny["var"])
        self.assertEqual(tb["dir"], 1)
        self.assertEqual(ny["dir"], -1)

    def test_moneyline_and_spread_share_one_margin_unit(self):
        ml = m.vet_v11({"tk": "KXNFLGAME-26DEC27BALGB-BAL", "sd": "yes", "a": 0.85, "b": 0.84})
        sp = m.vet_v11({"tk": "KXNFLSPREAD-26DEC27BALGB-GB7", "sd": "no", "a": 0.90, "b": 0.88})
        self.assertEqual(ml["unit"], "26DEC27BALGB|margin")
        self.assertEqual(sp["unit"], ml["unit"])
        self.assertEqual(sp["var"], ml["var"])
        # BAL to win and GB not to win by 7 both win as the BAL margin rises.
        self.assertEqual(ml["dir"], 1)
        self.assertEqual(sp["dir"], 1)
        self.assertEqual(ml["cls"], "MONEYLINE_YES")
        self.assertEqual(sp["cls"], "ALT_SPREAD_NO")

    def test_first_half_spread_is_another_variable(self):
        fg = m.vet_v11({"tk": "KXNFLGAME-26DEC27BALGB-BAL", "sd": "yes", "a": 0.85, "b": 0.84})
        h1 = m.vet_v11({"tk": "KXNFL1HSPREAD-26DEC27BALGB-BAL3", "sd": "no", "a": 0.88, "b": 0.86})
        self.assertEqual(fg["unit"], h1["unit"])
        self.assertNotEqual(fg["var"], h1["var"])
        self.assertEqual(h1["dir"], -1)
        self.assertEqual(h1["th"], 3)

    def test_team_totals_of_two_teams_are_two_variables_in_one_unit(self):
        a = m.vet_v11({"tk": "KXNFLTEAMTOTAL-26DEC27BALGB-BAL31", "sd": "no", "a": 0.91, "b": 0.90})
        b = m.vet_v11({"tk": "KXNFLTEAMTOTAL-26DEC27BALGB-GB28", "sd": "no", "a": 0.92, "b": 0.90})
        self.assertEqual(a["unit"], b["unit"])
        self.assertNotEqual(a["var"], b["var"])

    def test_standing_rules(self):
        yes_std = m.vet_v11({"tk": "KXNBAPTS-26DEC26DETCHI-CHINPOWELL24-10", "sd": "yes",
                             "a": 0.94, "b": 0.93})
        self.assertFalse(yes_std["ok"])
        self.assertIn("yes_prop_without_prot", yes_std["reasons"])
        soccer = m.vet_v11({"tk": "KXEPLTOTAL-26DEC27CRYARS-6", "sd": "no", "a": 0.97, "b": 0.96})
        self.assertIsNone(soccer["sport"])
        self.assertIn("non_core_sport", soccer["reasons"])
        wcbb = m.vet_v11({"tk": "KXNCAAWBGAME-26DEC27UCONNND-UCONN", "sd": "yes",
                          "a": 0.90, "b": 0.89})
        self.assertIn("non_core_sport", wcbb["reasons"])
        floor = m.vet_v11({"tk": "KXNBAPTSPROT-26DEC26DETCHI-CHINPOWELL24-10", "sd": "yes",
                           "a": 0.94, "b": 0.92})
        self.assertTrue(floor["ok"])
        self.assertIn("prot_floor_below_96c", floor["flags"])
        mlb = m.vet_v11({"tk": "KXMLBKS-26JUL04NYYBOS-NYYGCOLE45-9", "sd": "no",
                         "a": 0.93, "b": 0.92, "size": 12})
        self.assertEqual(mlb["sport"], "mlb")
        self.assertEqual(mlb["cls"], "PROP_CEILING_NO")
        self.assertTrue(mlb["ok"])


class Stage4(unittest.TestCase):
    def setUp(self):
        self.rows = by_ticket(m.ticket_budget_rows(fx("fixture_tickets_v11.jsonl")))

    def test_parity_with_jq_on_seven_tickets(self):
        exp = fx("fixture_expected_tickets_v11.jsonl")
        self.assertEqual(len(exp), 7)
        self.assertEqual(sorted(self.rows), ["F1", "F2", "F3", "F4", "F5", "F6", "F7"])
        for e in exp:
            got = self.rows[e["ticket"]]
            self.assertTrue(m.close(got, e), "%s differs on %s" % (e["ticket"], m.diff_keys(got, e)))

    def test_f1_reproduces_cla262_section_5_2(self):
        r = self.rows["F1"]
        self.assertEqual((r["n_legs"], r["n_units"], r["n_vars"]), (6, 3, 4))
        self.assertEqual((r["pairs_nested"], r["pairs_range"], r["pairs_same_side"],
                          r["pairs_opp_side"]), (1, 1, 1, 1))
        self.assertAlmostEqual(r["exp_miss"], 0.48, places=9)
        self.assertAlmostEqual(r["p_clean_indep"], 0.6052, places=4)
        self.assertAlmostEqual(r["p_clean_pair"], 0.6370, places=4)
        self.assertAlmostEqual(r["p_le1_indep"], 0.9235, places=4)
        self.assertAlmostEqual(r["posted_mult_at_ask"], 1.548, places=3)
        self.assertEqual(r["rule_blocks"], ["yes_prop_without_prot"])

    def test_f2_nested_margin_pair_and_total_range(self):
        r = self.rows["F2"]
        # margin: min(0.84, 0.89) = 0.84; total: 0.93 + 0.92 - 1 = 0.85
        self.assertAlmostEqual(r["p_clean_pair"], 0.84 * 0.85, places=9)
        self.assertAlmostEqual(r["p_clean_pair"], 0.714, places=9)
        self.assertEqual((r["n_units"], r["n_vars"], r["pairs_nested"], r["pairs_range"]),
                         (2, 2, 1, 1))
        self.assertIn("moneyline_with_spread_same_game", r["advisories"])
        self.assertIn("nested_redundant_leg", r["advisories"])
        # Two margin legs one way on one game: the pattern gate CoS-104 refuses.
        self.assertIn("gate_cos104_same_side_game_line_stack", r["advisories"])

    def test_parity_with_jq_on_timed_tickets(self):
        rows = by_ticket(m.ticket_budget_rows(fx("fixture_tickets_v11_timed.jsonl")))
        exp = fx("fixture_expected_tickets_v11_timed.jsonl")
        self.assertEqual(len(exp), 2)
        self.assertEqual(sorted(rows), ["F8", "F9"])
        for e in exp:
            got = rows[e["ticket"]]
            self.assertTrue(m.close(got, e), "%s differs on %s" % (e["ticket"], m.diff_keys(got, e)))
        # F8 is a nested margin pair on a timed code, F9 a range on the same game.
        self.assertIn("gate_cos104_same_side_game_line_stack", rows["F8"]["advisories"])
        self.assertNotIn("gate_cos104_same_side_game_line_stack", rows["F9"]["advisories"])
        self.assertEqual((rows["F8"]["pairs_nested"], rows["F8"]["pairs_range"]), (1, 0))
        self.assertEqual((rows["F9"]["pairs_nested"], rows["F9"]["pairs_range"]), (0, 1))

    def test_f3_two_team_totals_are_not_a_range(self):
        r = self.rows["F3"]
        self.assertEqual(r["pairs_range"], 0)
        self.assertEqual(r["pairs_unmeasured_line"], 1)
        self.assertAlmostEqual(r["p_clean_pair"], r["p_clean_indep"], places=12)
        self.assertIn("unmeasured_line_pair", r["advisories"])

    def test_f4_and_f5_margin_ranges(self):
        # F4: BAL to win (0.84) with BAL not to win by 21 (0.94)
        self.assertAlmostEqual(self.rows["F4"]["p_clean_pair"], 0.78, places=9)
        # F5: neither team to win big (0.89 and 0.89); both cannot miss
        self.assertAlmostEqual(self.rows["F5"]["p_clean_pair"], 0.78, places=9)
        self.assertEqual(self.rows["F5"]["pairs_range"], 1)
        self.assertNotIn("moneyline_with_spread_same_game", self.rows["F5"]["advisories"])

    def test_f6_cross_period_pair_left_at_independence(self):
        r = self.rows["F6"]
        self.assertEqual(r["pairs_unmeasured_line"], 1)
        self.assertAlmostEqual(r["p_clean_pair"], 0.84 * 0.87, places=9)

    def test_f7_contradictory_pair_is_blocked(self):
        r = self.rows["F7"]
        self.assertEqual(r["p_clean_pair"], 0)
        self.assertIn("contradictory_pair", r["rule_blocks"])

    def test_misses_null_until_every_leg_is_graded(self):
        legs = [{"m": "KXNBAPTS-26DEC26PHXDAL-DALKTHOMPSON31-25", "s": "no", "a": 0.93, "y": 1},
                {"m": "KXNBAAST-26DEC26PHXDAL-PHXDBOOKER1-10", "s": "no", "a": 0.95, "y": None}]
        self.assertIsNone(m.ticket_budget_v11(legs)["misses"])
        legs[1]["y"] = 0
        r = m.ticket_budget_v11(legs)
        self.assertEqual(r["misses"], 1)
        self.assertEqual(r["unit_misses"], 1)

    def test_same_stat_pair_is_never_given_rho(self):
        legs = [{"m": "KXNBAPTSPROT-26DEC27CHAMIA-MIABPORTIS95-10", "s": "yes", "a": 0.94},
                {"m": "KXNBAPTS-26DEC27CHAMIA-MIABPORTIS95-25", "s": "no", "a": 0.95}]
        r = m.ticket_budget_v11(legs)
        self.assertEqual((r["pairs_range"], r["pairs_same_side"], r["pairs_opp_side"]), (1, 0, 0))
        self.assertAlmostEqual(r["p_clean_pair"], 0.93 + 0.94 - 1, places=12)


def synthetic_rows(n_units=30, ladders=("PTS", "REB"), rungs=2):
    """Deterministic NO-ceiling rows: unit u, stat s, rung k."""
    rows = []
    for u in range(n_units):
        for si, stat in enumerate(ladders):
            for k in range(rungs):
                mid = 0.97 - 0.002 * u - 0.01 * si - 0.09 * k
                tk = "KXNBA%s-26DEC26AAABBB-AAAP%d-%d" % (stat, u, 30 - 5 * k)
                rows.append({
                    "tk": tk, "sd": "no", "sport": "nba", "cls": "PROP_CEILING_NO", "ok": True,
                    "unit": "26DEC26AAABBB|AAAP%d" % u,
                    "ladder": "26DEC26AAABBB|AAAP%d|%s|no" % (u, stat),
                    "mid": mid, "p": mid, "a": mid + 0.005, "d": "2026-12-26", "y": 1,
                })
    return rows


class Stage6(unittest.TestCase):
    def check_invariants(self, al, cap, ucap):
        tickets = al["tickets"]
        keys = [",".join(sorted(x["tk"] for x in t)) for t in tickets if t]
        self.assertEqual(len(keys), len(set(keys)), "duplicate tickets")
        copies, per_unit = {}, {}
        for t in tickets:
            units = [x["unit"] for x in t]
            self.assertEqual(len(units), len(set(units)), "two legs of one unit on a ticket")
            self.assertLessEqual(len(t), al["L"])
            for x in t:
                copies[x["tk"]] = copies.get(x["tk"], 0) + 1
                per_unit[x["unit"]] = per_unit.get(x["unit"], 0) + 1
        self.assertTrue(all(v <= cap for v in copies.values()))
        self.assertTrue(all(v <= ucap for v in per_unit.values()))

    def test_switch_player_never_offers_a_tighter_rung(self):
        al = m.wave_alloc(synthetic_rows(), 10, 10, 2, None, "switch_player", "hash")
        self.assertTrue(all(x["rr"] == 1 for t in al["tickets"] for x in t))
        # 60 safest rungs x 2 copies = 120 slots for 100 places; the exact
        # count depends on the deal order, so only a floor is asserted.
        self.assertGreaterEqual(sum(len(t) for t in al["tickets"]), 90)
        self.check_invariants(al, 2, 9999)

    def test_unit_cap_two_is_never_exceeded(self):
        al = m.wave_alloc(synthetic_rows(), 10, 10, 2, None, "switch_player_unit_cap2", "hash")
        self.check_invariants(al, 2, 2)
        # 30 units x 2 tickets = 60 slots: the wave comes out short, not tighter
        self.assertEqual(sum(len(t) for t in al["tickets"]), 60)
        meta = m.wave_meta(al, "2026-12-26", "nba")
        self.assertFalse(meta["fits"])
        self.assertEqual(meta["short_legs"], 40)
        self.assertEqual(meta["slots_unit_cap"], 60)
        self.assertEqual(meta["tighter_rungs_used"], 0)

    def test_drop_rung_is_the_only_policy_with_tighter_rungs(self):
        al = m.wave_alloc(synthetic_rows(), 10, 10, 2, None, "drop_rung", "hash")
        self.assertGreater(sum(1 for t in al["tickets"] for x in t if x["rr"] > 1), 0)
        self.check_invariants(al, 2, 9999)

    def test_tie_breaks_are_deterministic_and_all_valid(self):
        for tb in ("tk", "tkd", "hash"):
            a = m.wave_alloc(synthetic_rows(), 5, 6, 2, None, "switch_player", tb)
            b = m.wave_alloc(synthetic_rows(), 5, 6, 2, None, "switch_player", tb)
            self.assertEqual([[x["tk"] for x in t] for t in a["tickets"]],
                             [[x["tk"] for x in t] for t in b["tickets"]])
            self.check_invariants(a, 2, 9999)

    def test_unknown_policy_raises(self):
        with self.assertRaises(ValueError):
            m.wave_alloc(synthetic_rows(), 3, 2, 2, None, "tighter_rung_fallback", "hash")

    def test_hand_worked_three_tickets_of_two(self):
        rows = [r for r in fx("fixture_expected_vet_v11.jsonl")
                if r["ok"] and r["cls"] == "PROP_CEILING_NO" and r["sport"] == "nba"]
        al = m.wave_alloc(rows, 3, 2, 2, None, "switch_player", "hash")
        got = [[x["tk"] for x in t] for t in al["tickets"]]
        reb, ast, pts = ("KXNBAREB-26DEC26DETCHI-DETATHOMPSON9-10",
                         "KXNBAAST-26DEC26PHXDAL-PHXDBOOKER1-10",
                         "KXNBAPTS-26DEC26PHXDAL-DALKTHOMPSON31-25")
        self.assertEqual(got, [[reb, ast], [reb, pts], [ast, pts]])

    @unittest.skipUnless(os.path.exists(os.path.join(TESTS, "fixture_expected_alloc_v11.jsonl")),
                         "allocator fixture absent")
    def test_parity_with_jq_allocator_fixture(self):
        exp = fx("fixture_expected_alloc_v11.jsonl")
        got = m.forward_rows(fx("fixture_expected_vet_v11.jsonl"), asof=None, T=3, L=2, cap=2,
                             slate_field="slate")
        self.assertEqual(len(got), len(exp))
        for g, e in zip(got, exp):
            self.assertTrue(m.close(g, e), "%s differs on %s" % (e["schema"], m.diff_keys(g, e)))

    def test_forward_rows_are_never_graded(self):
        got = m.forward_rows(fx("fixture_expected_vet_v11.jsonl"), T=3, L=2, slate_field="slate")
        for r in got:
            if r["schema"] == "cla305_wave_alloc_v1":
                self.assertIsNone(r["misses"])
                self.assertEqual(r["n_tighter_rungs"], 0)
            else:
                self.assertFalse(r["graded"])
            self.assertIn(r["policy"], ("switch_player", "switch_player_unit_cap2"))


class Stage6b(unittest.TestCase):
    def test_parity_with_jq(self):
        exp = fx("fixture_expected_swap_v11.jsonl")
        got = m.swap_candidates_v11(fx("fixture_expected_vet_v11.jsonl"), CAPPED)
        self.assertEqual(len(got), len(exp))
        for g, e in zip(got, exp):
            self.assertTrue(m.close(g, e), "rank %s differs on %s" % (e["rank"], m.diff_keys(g, e)))

    def test_never_the_capped_unit_and_never_a_tighter_rung(self):
        got = m.swap_candidates_v11(fx("fixture_expected_vet_v11.jsonl"), CAPPED)
        self.assertEqual([r["unit_key"] for r in got],
                         ["26DEC26PHXDAL|PHXDBOOKER1", "26DEC26PHXDAL|DALKTHOMPSON31"])
        self.assertTrue(all(r["rung_rank"] == 1 and r["unit_key"] != CAPPED for r in got))

    def test_used_units_are_skipped_and_empty_pool_gives_empty_list(self):
        rows = fx("fixture_expected_vet_v11.jsonl")
        got = m.swap_candidates_v11(rows, CAPPED, used_units=["26DEC26PHXDAL|PHXDBOOKER1"])
        self.assertEqual([r["unit_key"] for r in got], ["26DEC26PHXDAL|DALKTHOMPSON31"])
        none = m.swap_candidates_v11(rows, CAPPED, used_units=["26DEC26PHXDAL|PHXDBOOKER1",
                                                               "26DEC26PHXDAL|DALKTHOMPSON31"])
        self.assertEqual(none, [])
        self.assertEqual(m.swap_candidates_v11(rows, "NO|SUCHUNIT"), [])

    def test_exposure_breaks_a_price_tie(self):
        rows = synthetic_rows(n_units=3, ladders=("PTS",), rungs=1)
        for r in rows:
            r["mid"] = 0.95
        cap = rows[0]["unit"]
        free = m.swap_candidates_v11(rows, cap)
        first = free[0]["unit_key"]
        loaded = m.swap_candidates_v11(rows, cap, exposure={first: 2})
        self.assertNotEqual(loaded[0]["unit_key"], first)
        self.assertEqual(loaded[-1]["unit_tickets_in_wave"], 2)


@unittest.skipUnless(os.path.exists(PANEL), "CLA-262 legs_panel.jsonl absent")
class GoldenReplay(unittest.TestCase):
    """Values printed by the executed jq (bt_alloc_summary.jq), NBA, ten
    tickets of ten legs, hash tie-break, 18 slates to Dec 26."""

    @classmethod
    def setUpClass(cls):
        panel = [r for r in m.read_jsonl(PANEL) if r.get("sport") == "nba"]
        cls.rows = m.replay_rows(panel, tie_breaks=("hash",), shapes=((10, 10),))
        cls.summ = m.replay_summary(cls.rows)

    def test_switch(self):
        s = self.summ[("nba", 10, "switch", "hash")]
        self.assertEqual((s["tickets"], s["legs"], s["tight"], s["clean"]), (180, 1740, 0, 113))
        self.assertAlmostEqual(s["hit"], 0.9546, places=4)

    def test_drop(self):
        s = self.summ[("nba", 10, "drop", "hash")]
        self.assertEqual((s["tickets"], s["legs"], s["clean"]), (180, 1762, 51))
        self.assertAlmostEqual(s["hit"], 0.8922, places=4)

    def test_switch_unit_cap2(self):
        s = self.summ[("nba", 10, "switch_ucap2", "hash")]
        self.assertEqual((s["tickets"], s["legs"], s["clean"]), (180, 1490, 122))

    @unittest.skipUnless(os.path.exists(REPLAY), "wave_alloc_replay.jsonl absent")
    def test_ticket_by_ticket_against_the_jq_replay_file(self):
        exp = {}
        for r in m.read_jsonl(REPLAY):
            if r["sport"] == "nba" and r["L"] == 10 and r["tb"] == "hash":
                exp[(r["d"], r["pol"], r["ix"])] = [x["tk"] for x in r["legs"]]
        got = {(r["d"], r["pol"], r["ix"]): [x["tk"] for x in r["legs"]] for r in self.rows}
        self.assertEqual(len(got), len(exp))
        self.assertEqual(got, exp)


if __name__ == "__main__":
    unittest.main()
