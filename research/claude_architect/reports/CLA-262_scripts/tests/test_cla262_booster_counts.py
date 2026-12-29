#!/usr/bin/env python3
"""Unit tests for the CLA-262 booster-leg count prototype.

Part A: hand-checkable examples (no files needed).
Part B: parity with the jq stage-1 output on the fixture (skips if the file is absent).
Part C: golden values the jq stages produced on the real extracts (skip if an extract is absent).

Run: python3 -m unittest discover -s tests -p "test_cla262*.py"   (from CLA-262_scripts/)
 or: python3 cla262_booster_counts.py --selftest
NOT executed in the CLA-262 session (the runner refused python3); the golden values are the jq outputs.
"""
import json
import math
import os
import sys
import unittest

TESTS = os.path.dirname(os.path.abspath(__file__))
HERE = os.path.dirname(TESTS)
REPORTS = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import cla262_booster_counts as bc  # noqa: E402


def Q(tk, sd, a, b, size=None, state="pre"):
    return dict(tk=tk, sd=sd, a=a, b=b, size=size, state=state)


QUOTES = [
    Q("KXNBAREB-26DEC26DETCHI-DETATHOMPSON9-8", "no", 0.95, 0.93, 40),            # 0 tighter rung
    Q("KXNBAREB-26DEC26DETCHI-DETATHOMPSON9-10", "no", 0.98, 0.97, 40),           # 1 same ladder, safest, 98c flag
    Q("KXNBAPTS-26DEC26DETCHI-DETATHOMPSON9-20", "no", 0.92, 0.91, 12),           # 2 same player, other stat
    Q("KXNBAPTS-26DEC26DETCHI-CHITJONES30-20", "no", 0.96, 0.90, 12),             # 3 6c wide
    Q("KXNBAPTS-26DEC26DETCHI-CHINPOWELL24-10", "yes", 0.94, 0.93, 12),           # 4 YES prop without PROT
    Q("KXNBAPTSPROT-26DEC26DETCHI-CHINPOWELL24-10", "yes", 0.94, 0.92, 12),       # 5 PROT floor below 96c
    Q("KXNBAREBPROT-26DEC26PHXDAL-DALCFLAGG32-4", "yes", 0.97, 0.96, 12),         # 6 PROT floor at 97c
    Q("KXNBAPTSPROT-26DEC26DETCHI-CHINPOWELL24-25", "no", 0.90, 0.89, 12),        # 7 PROT NO twin
    Q("KXNHLTOTAL-26DEC26PITCAR-10", "no", 0.94, 0.93, 9, "live"),                # 8 in play
    Q("KXNHLTOTAL-26DEC26PITCAR-11", "no", 0.97, 0.96, 9, "live"),                # 9 in play, same ladder
    Q("KXNHLTOTAL-26DEC26NYIBOS-10", "no", 0.85, 0.84, 3),                        # 10 size 3
    Q("KXEPLTOTAL-26DEC27CRYARS-6", "no", 0.97, 0.96, 50),                        # 11 soccer
    Q("KXNCAAMBSPREAD-26DEC27DUKEUNC-UNC12", "no", 0.93, 0.92, 20),               # 12 NCAAB
    Q("KXNCAAWBGAME-26DEC27UCONNND-UCONN", "yes", 0.90, 0.89, 20),                # 13 women's college
    Q("KXNBAGAME-26DEC26DETCHI-CHI", "no", 0.90, 0.89, 20),                       # 14 YES-only event
    Q("KXNHLPTS-26DEC26PITCAR-PITSCROSBY87-2", "no", 0.88, None, 10),             # 15 no bid
    Q("KXNBAPTS-26DEC26PHXDAL-DALKTHOMPSON31-25", "no", 0.93, 0.91, None),        # 16 size unknown
    Q("KXNBAAST-26DEC26PHXDAL-PHXDBOOKER1-10", "no", 0.95, 0.94, 30),             # 17 another unit
]
ATH = "26DEC26DETCHI|DETATHOMPSON9"
BOOKER = "26DEC26PHXDAL|PHXDBOOKER1"
KLAY = "26DEC26PHXDAL|DALKTHOMPSON31"


def T(ticker, side, ask, bid=None, y=None):
    d = dict(ticker=ticker, side=side, ask=ask)
    if bid is not None:
        d["bid"] = bid
    if y is not None:
        d["y"] = y
    return d


class VetExamples(unittest.TestCase):
    def setUp(self):
        self.v = [bc.vet(q) for q in QUOTES]

    def test_classes(self):
        want = ["PROP_CEILING_NO", "PROP_CEILING_NO", "PROP_CEILING_NO", "PROP_CEILING_NO", "STD_PROP_YES",
                "PROT_FLOOR_YES", "PROT_FLOOR_YES", "PROT_NO_TWIN", "TAIL_TOTAL_NO", "TAIL_TOTAL_NO",
                "TAIL_TOTAL_NO", "OTHER", "ALT_SPREAD_NO", "MONEYLINE_YES", "MONEYLINE_NO", "PROP_CEILING_NO",
                "PROP_CEILING_NO", "PROP_CEILING_NO"]
        self.assertEqual([r["cls"] for r in self.v], want)

    def test_reasons(self):
        want = {3: ["width_over_4c"], 4: ["yes_prop_without_prot"], 7: ["prot_no_twin"], 10: ["size_under_5"],
                11: ["non_core_sport", "unknown_family"], 13: ["non_core_sport"],
                14: ["no_side_on_yes_only_event"], 15: ["no_two_sided_quote"]}
        for i, r in enumerate(self.v):
            self.assertEqual(r["reasons"], want.get(i, []), i)
            self.assertEqual(r["ok"], i not in want, i)

    def test_flags(self):
        self.assertEqual(self.v[1]["flags"], ["no_ceiling_98c_plus"])
        self.assertEqual(self.v[5]["flags"], ["prot_floor_below_96c"])
        self.assertEqual(self.v[6]["flags"], [])
        self.assertEqual(self.v[12]["flags"], ["ncaab_gate_refuses"])
        self.assertEqual(self.v[16]["flags"], ["size_not_checked"])

    def test_keys_and_prices(self):
        r = self.v[0]
        self.assertEqual((r["sport"], r["series"], r["base"], r["game"], r["slate"]),
                         ("nba", "KXNBAREB", "REB", "26DEC26DETCHI", "2026-12-26"))
        self.assertEqual(r["unit"], ATH)
        self.assertEqual(r["ladder"], ATH + "|REB|no")
        self.assertEqual(self.v[1]["ladder"], r["ladder"])
        self.assertEqual(self.v[2]["unit"], r["unit"])
        self.assertNotEqual(self.v[2]["ladder"], r["ladder"])
        self.assertAlmostEqual(r["mid"], 0.94, places=12)
        self.assertEqual(r["w"], 0.02)
        self.assertEqual(r["band"], "95-98")
        self.assertEqual(self.v[5]["base"], "PTS")
        self.assertTrue(self.v[5]["prot"])
        self.assertEqual(self.v[8]["unit"], "26DEC26PITCAR|game_total")
        self.assertEqual(self.v[8]["ladder"], "26DEC26PITCAR|game_total|TOTAL||no")
        self.assertEqual(self.v[8]["state"], "live")
        self.assertEqual(self.v[12]["ladder"], "26DEC27DUKEUNC|spread|SPREAD|UNC|no")
        self.assertEqual(self.v[12]["slate"], "2026-12-27")
        self.assertIsNone(self.v[13]["sport"])
        self.assertIsNone(self.v[15]["mid"])
        self.assertAlmostEqual(self.v[15]["p"], 0.87, places=12)
        self.assertEqual(self.v[15]["band"], "85-89")

    def test_clamp_and_bands(self):
        self.assertEqual(bc.clampp(0.999), 0.995)
        self.assertEqual(bc.clampp(0.001), 0.01)
        self.assertEqual([bc.band_of(x) for x in (0.79, 0.80, 0.85, 0.90, 0.95, 0.98, 0.99)],
                         ["lt80", "80-84", "85-89", "90-94", "95-98", "95-98", "gt98"])
        self.assertEqual(bc.jq_round(2.5), 3)
        self.assertEqual(bc.r4(0.123449), 0.1234)


class CountExamples(unittest.TestCase):
    def setUp(self):
        self.v = [bc.vet(q) for q in QUOTES]
        self.rows = {(r["slate"], r["sport"], r["state"], r["cls"]): r
                     for r in bc.count_rows(self.v, slate_field="slate")}

    def test_no_non_core_rows(self):
        self.assertTrue(all(k[1] is not None for k in self.rows))
        self.assertEqual(len(self.rows), 9)

    def test_nba_no_ceilings(self):
        c = self.rows[("2026-12-26", "nba", "pre", "PROP_CEILING_NO")]
        self.assertEqual(c["schema"], "cla262_booster_counts_v1")
        self.assertEqual((c["sides_quoted"], c["gb145_sides_80"], c["gb145_sides_85"], c["gb145_sides_90"],
                          c["gb145_sides_95"]), (6, 5, 5, 5, 3))
        self.assertEqual((c["eligible_sides"], c["ladders"], c["units"], c["games"]), (5, 4, 3, 2))
        self.assertEqual((c["units_90"], c["units_93"], c["units_95"], c["safe_rungs_90"]), (3, 2, 1, 4))
        self.assertEqual(c["wave_slots_cap2_units_90"], 6)
        self.assertEqual(c["rejected"], {"width_over_4c": 1})
        self.assertAlmostEqual(c["unit_exp_miss"], 0.16, places=4)
        self.assertTrue(c["kalshi_parlay_eligible"])
        self.assertEqual((c["graded_units"], c["unit_misses"]), (0, 0))

    def test_other_groups(self):
        live = self.rows[("2026-12-26", "nhl", "live", "TAIL_TOTAL_NO")]
        self.assertEqual((live["eligible_sides"], live["ladders"], live["units"]), (2, 1, 1))
        pre = self.rows[("2026-12-26", "nhl", "pre", "TAIL_TOTAL_NO")]
        self.assertEqual((pre["eligible_sides"], pre["rejected"]), (0, {"size_under_5": 1}))
        self.assertFalse(self.rows[("2026-12-27", "ncaab", "pre", "ALT_SPREAD_NO")]["kalshi_parlay_eligible"])
        self.assertEqual(self.rows[("2026-12-26", "nba", "pre", "PROT_FLOOR_YES")]["units"], 2)
        self.assertEqual(self.rows[("2026-12-26", "nba", "pre", "STD_PROP_YES")]["eligible_sides"], 0)
        self.assertEqual(self.rows[("2026-12-26", "nba", "pre", "PROT_NO_TWIN")]["eligible_sides"], 0)
        self.assertEqual(self.rows[("2026-12-26", "nba", "pre", "MONEYLINE_NO")]["rejected"],
                         {"no_side_on_yes_only_event": 1})
        self.assertEqual(self.rows[("2026-12-26", "nhl", "pre", "PROP_CEILING_NO")]["gb145_sides_80"], 0)

    def test_unit_z_with_outcomes(self):
        v = [dict(r, y=1) for r in self.v]
        for r in v:
            if r["tk"].endswith("PHXDBOOKER1-10"):
                r["y"] = 0
        z = {(r["sport"], r["cls"]): r for r in bc.unit_z(bc.count_rows(v, slate_field="slate"))}
        c = z[("nba", "PROP_CEILING_NO")]
        self.assertEqual((c["graded_units"], c["miss"]), (3, 1))
        self.assertAlmostEqual(c["exp"], 0.16, places=3)
        var = 0.975 * 0.025 + 0.92 * 0.08 + 0.945 * 0.055
        self.assertAlmostEqual(c["z"], (1 - 0.16) / math.sqrt(var), places=2)


class LegRowAndSwapExamples(unittest.TestCase):
    def setUp(self):
        self.rows = bc.leg_rows([bc.vet(q) for q in QUOTES])
        self.by = {(r["ticker"], r["side"]): r for r in self.rows}

    def test_rung_rank(self):
        safe = self.by[("KXNBAREB-26DEC26DETCHI-DETATHOMPSON9-10", "no")]
        tight = self.by[("KXNBAREB-26DEC26DETCHI-DETATHOMPSON9-8", "no")]
        self.assertEqual((safe["rung_rank"], safe["ladder_rungs"], safe["is_safest_rung"]), (1, 2, True))
        self.assertEqual((tight["rung_rank"], tight["is_safest_rung"]), (2, False))
        self.assertAlmostEqual(tight["unit_best_mid"], 0.975, places=12)
        self.assertEqual(len(self.rows), 10)           # only eligible legs are emitted
        self.assertTrue(all(r["schema"] == "cla262_booster_leg_v1" for r in self.rows))

    def test_swap_depth(self):
        self.assertEqual(self.by[("KXNBAREB-26DEC26DETCHI-DETATHOMPSON9-10", "no")]["swap_depth"], 0)
        self.assertEqual(self.by[("KXNBAAST-26DEC26PHXDAL-PHXDBOOKER1-10", "no")]["swap_depth"], 1)
        self.assertEqual(self.by[("KXNBAPTS-26DEC26PHXDAL-DALKTHOMPSON31-25", "no")]["swap_depth"], 2)

    def test_swap_candidates_switch_player_not_rung(self):
        out = bc.swap_candidates(self.rows, [ATH])
        c = out[ATH + "|PROP_CEILING_NO"]
        self.assertEqual([r["unit_key"] for r in c], [BOOKER, KLAY])
        self.assertTrue(all(r["unit_key"] != ATH for r in c))
        self.assertTrue(all(r["rung_rank"] == 1 for r in c))
        self.assertNotIn("KXNBAREB-26DEC26DETCHI-DETATHOMPSON9-8", [r["ticker"] for r in c])
        used = bc.swap_candidates(self.rows, [ATH], used_unit_keys=[BOOKER])
        self.assertEqual([r["unit_key"] for r in used[ATH + "|PROP_CEILING_NO"]], [KLAY])
        both = bc.swap_candidates(self.rows, [ATH, BOOKER])
        self.assertEqual([r["unit_key"] for r in both[ATH + "|PROP_CEILING_NO"]], [KLAY])


class TicketBudgetExamples(unittest.TestCase):
    def test_same_ladder_collapses_to_weakest_rung(self):
        b = bc.ticket_budget([T("KXNBAREB-26DEC26DETCHI-DETATHOMPSON9-8", "no", 0.95),
                              T("KXNBAREB-26DEC26DETCHI-DETATHOMPSON9-10", "no", 0.98)])
        self.assertEqual((b["n_legs"], b["n_units"], b["pairs_same_ladder"]), (2, 1, 1))
        self.assertAlmostEqual(b["p_clean_indep"], 0.94 * 0.97, places=12)
        self.assertAlmostEqual(b["p_clean_pair"], 0.94, places=12)
        self.assertAlmostEqual(b["exp_miss"], 0.09, places=12)
        self.assertEqual((b["advisories"], b["rule_blocks"], b["p_source"]), ([], [], "ask_minus_1c"))
        self.assertIsNone(b["misses"])

    def test_range_identity(self):
        b = bc.ticket_budget([T("KXNBAPTSPROT-26DEC26DETCHI-CHINPOWELL24-10", "yes", 0.94),
                              T("KXNBAPTS-26DEC26DETCHI-CHINPOWELL24-25", "no", 0.90)])
        self.assertEqual((b["pairs_range"], b["pairs_same_side"], b["pairs_opp_side"]), (1, 0, 0))
        self.assertAlmostEqual(b["p_clean_pair"], 0.93 + 0.89 - 1, places=12)   # both legs cannot miss
        self.assertEqual(b["advisories"], ["range_pair", "prot_floor_below_96c"])
        self.assertEqual((b["n_prot_yes"], b["n_prot_floor_below_96c"], b["rule_blocks"]), (1, 1, []))

    def test_same_side_and_opp_side(self):
        s = bc.ticket_budget([T("KXNBAREB-26DEC26DETCHI-DETATHOMPSON9-8", "no", 0.95),
                              T("KXNBAPTS-26DEC26DETCHI-DETATHOMPSON9-20", "no", 0.92)])
        self.assertEqual(s["pairs_same_side"], 1)
        f = 1 + 0.12 * math.sqrt(0.94 * 0.06 * 0.91 * 0.09) / (0.94 * 0.91)
        self.assertAlmostEqual(s["p_clean_pair"], 0.94 * 0.91 * f, places=12)
        self.assertGreater(s["p_clean_pair"], s["p_clean_indep"])
        o = bc.ticket_budget([T("KXNBAREBPROT-26DEC26PHXDAL-DALCFLAGG32-4", "yes", 0.97),
                              T("KXNBAPTS-26DEC26PHXDAL-DALCFLAGG32-25", "no", 0.93)])
        self.assertEqual(o["pairs_opp_side"], 1)
        self.assertLess(o["p_clean_pair"], o["p_clean_indep"])
        self.assertEqual(o["advisories"], ["yes_floor_with_no_ceiling_same_player"])

    def test_rule_block_and_stack(self):
        b = bc.ticket_budget([T("KXNBAPTS-26DEC26DETCHI-CHINPOWELL24-10", "yes", 0.94)])
        self.assertEqual(b["rule_blocks"], ["yes_prop_without_prot"])
        self.assertEqual(bc.ticket_budget([T("KXEPLTOTAL-26DEC27CRYARS-6", "no", 0.97)])["rule_blocks"],
                         ["non_core_sport"])
        st = bc.ticket_budget([T("KXNBAREB-26DEC26DETCHI-DETATHOMPSON9-8", "no", 0.95),
                               T("KXNBAPTS-26DEC26DETCHI-DETATHOMPSON9-20", "no", 0.92),
                               T("KXNBAAST-26DEC26DETCHI-DETATHOMPSON9-6", "no", 0.93)])
        self.assertEqual((st["max_same_side_legs_on_unit"], st["pairs_same_side"]), (3, 3))
        self.assertIn("same_side_stack_ge_3", st["advisories"])

    def test_exp_miss_advisories_and_grading(self):
        def legs(n):
            return [T("KXNBAPTS-26DEC26G%02dAAA-P%d-20" % (i, i), "no", 0.90, y=1) for i in range(n)]
        b20 = bc.ticket_budget(legs(20))
        self.assertAlmostEqual(b20["exp_miss"], 2.2, places=9)
        self.assertEqual(b20["advisories"], ["exp_miss_gt_1.68"])
        self.assertEqual((b20["n_units"], b20["n_games"], b20["misses"], b20["unit_misses"]), (20, 20, 0, 0))
        self.assertAlmostEqual(b20["p_le1_indep"], 0.89 ** 20 + 20 * 0.11 * 0.89 ** 19, places=12)
        self.assertEqual(bc.ticket_budget(legs(30))["advisories"], ["exp_miss_gt_3"])
        self.assertEqual(bc.ticket_budget(legs(10))["advisories"], [])
        m = legs(3)
        m[1]["y"] = 0
        self.assertEqual(bc.ticket_budget(m)["misses"], 1)

    def test_mid_when_bid_known(self):
        b = bc.ticket_budget([T("KXNBAREB-26DEC26DETCHI-DETATHOMPSON9-8", "no", 0.95, bid=0.93)])
        self.assertAlmostEqual(b["exp_miss"], 0.06, places=12)
        self.assertEqual(b["p_source"], "mid")


class DabbleExamples(unittest.TestCase):
    @staticmethod
    def slip(n, p=0.9, lg="nba", y=1):
        return dict(slip="t", date="2026-12-27", cohort="test",
                    legs=[dict(p=p, y=y, player="P%d" % i, ev="E%d" % (i // 2), lg=lg) for i in range(n)])

    def test_exactly_16(self):
        b = bc.dabble16_budget(self.slip(16))
        self.assertEqual((b["rule_blocks"], b["n_legs"], b["n_units"], b["n_games"], b["max_legs_per_game"]),
                         ([], 16, 16, 8, 2))
        self.assertAlmostEqual(b["exp_miss"], 1.6, places=4)
        self.assertEqual(b["p_16_of_16"], bc.r4(0.9 ** 16))
        self.assertEqual((b["n_p90"], b["n_p80"], b["graded"], b["misses"]), (16, 16, True, 0))
        self.assertAlmostEqual(sum(bc.poisson_binomial([0.9] * 16)), 1.0, places=12)
        self.assertAlmostEqual(bc.poisson_binomial([0.9, 0.8])[1], 0.9 * 0.2 + 0.1 * 0.8, places=12)

    def test_blocks(self):
        b = bc.dabble16_budget(self.slip(15))
        self.assertEqual(b["rule_blocks"], ["not_exactly_16_legs"])
        self.assertEqual((b["graded"], b["misses"]), (False, None))
        self.assertEqual(bc.dabble16_budget(self.slip(17))["rule_blocks"], ["not_exactly_16_legs"])
        s = self.slip(16)
        s["legs"][3]["p"] = None
        self.assertEqual(bc.dabble16_budget(s)["rule_blocks"], ["unpriced_legs"])
        self.assertEqual(bc.dabble16_budget(self.slip(16, lg="epl"))["rule_blocks"], ["non_core_sport"])


def _close(a, b):
    if isinstance(a, float) or isinstance(b, float):
        return a is not None and b is not None and abs(a - b) < 1e-9
    return a == b


class JqParity(unittest.TestCase):
    """Python vet against the jq stage-1 output on the same fixture."""

    def test_fixture_file_matches_inline_quotes(self):
        path = os.path.join(TESTS, "fixture_quotes.jsonl")
        if not os.path.exists(path):
            self.skipTest("fixture_quotes.jsonl absent")
        self.assertEqual(bc.read_jsonl(path), QUOTES)

    def test_vet_equals_jq(self):
        path = os.path.join(TESTS, "fixture_expected_vet.jsonl")
        if not os.path.exists(path):
            self.skipTest("fixture_expected_vet.jsonl absent")
        want = bc.read_jsonl(path)
        self.assertEqual(len(want), len(QUOTES))
        for i, (q, w) in enumerate(zip(QUOTES, want)):
            got = bc.vet(q)
            self.assertEqual(sorted(got), sorted(w), i)
            for k in w:
                self.assertTrue(_close(got[k], w[k]), (i, k, got[k], w[k]))


class GoldenValues(unittest.TestCase):
    """Values printed by the jq stages on 2026-12-27 (see README.md)."""

    def test_ticket_replay(self):
        path = os.path.join(REPORTS, "CLA-206_scripts", "tl2.jsonl")
        if not os.path.exists(path):
            self.skipTest("tl2.jsonl absent")
        rows = bc.ticket_replay(bc.read_jsonl(path))
        self.assertEqual(len(rows), 413)
        self.assertEqual(len({r["slate_date"] for r in rows}), 44)
        self.assertEqual(sum(r["n_legs"] for r in rows), 14598)
        self.assertEqual(sum(r["misses"] for r in rows), 2189)
        self.assertAlmostEqual(sum(r["exp_miss"] for r in rows), 2149.43, delta=0.01)
        self.assertAlmostEqual(sum(r["exp_miss_ask"] for r in rows), 2003.45, delta=0.01)
        self.assertEqual(sum(1 for r in rows if r["misses"] == 0), 7)
        self.assertEqual(sum(1 for r in rows if r["misses"] <= 1), 43)
        lo = [r for r in rows if r["exp_miss"] <= 1.68]
        self.assertEqual((len(lo), sum(1 for r in lo if r["misses"] == 0), sum(1 for r in lo if r["misses"] <= 1)),
                         (24, 7, 19))
        hi = [r for r in rows if r["exp_miss"] > 3.0]
        self.assertEqual((len(hi), sum(1 for r in hi if r["misses"] == 0), sum(1 for r in hi if r["misses"] <= 1)),
                         (350, 0, 13))
        self.assertEqual(sum(1 for r in rows if "yes_prop_without_prot" in r["rule_blocks"]), 253)
        self.assertEqual((sum(r["pairs_same_ladder"] for r in rows), sum(r["pairs_same_side"] for r in rows),
                          sum(r["pairs_range"] for r in rows), sum(r["pairs_opp_side"] for r in rows)),
                         (56, 1487, 99, 295))
        brier = sum((r["p_clean_indep"] - (1 if r["misses"] == 0 else 0)) ** 2 for r in rows) / len(rows)
        self.assertAlmostEqual(brier, 0.0157194, delta=1e-6)

    def test_panel_replay(self):
        path = os.path.join(HERE, "legs_panel.jsonl")
        if not os.path.exists(path):
            self.skipTest("legs_panel.jsonl absent")
        legs = bc.read_jsonl(path)
        self.assertEqual((len(legs), sum(1 for r in legs if r["ok"])), (34514, 16406))
        rows = bc.count_rows(legs, slate_field="d")
        self.assertEqual(len(rows), 167)
        z = {(r["sport"], r["cls"]): r for r in bc.unit_z(rows)}
        nba = z[("nba", "PROP_CEILING_NO")]
        self.assertEqual((nba["slates"], nba["eligible"], nba["ladders"], nba["units"], nba["graded_units"],
                          nba["miss"]), (18, 6570, 5285, 1555, 1525, 98))
        self.assertAlmostEqual(nba["exp"], 100.265, delta=0.01)
        self.assertAlmostEqual(nba["z"], -0.236, delta=0.005)
        nhl = z[("nhl", "PROP_CEILING_NO")]
        self.assertEqual((nhl["slates"], nhl["eligible"], nhl["units"], nhl["miss"]), (15, 1690, 1626, 169))
        self.assertAlmostEqual(nhl["exp"], 192.92, delta=0.01)
        self.assertAlmostEqual(nhl["disp"], 1.545, delta=0.005)

    def test_panel_vet_is_idempotent(self):
        path = os.path.join(HERE, "legs_panel.jsonl")
        if not os.path.exists(path):
            self.skipTest("legs_panel.jsonl absent")
        for w in bc.read_jsonl(path)[::97]:
            got = bc.vet(dict(tk=w["tk"], sd=w["sd"], a=w["a"], b=w["b"], size=None, state="pre"))
            for k in got:
                self.assertTrue(_close(got[k], w[k]), (w["tk"], k, got[k], w[k]))

    def test_swap_replay(self):
        path = os.path.join(HERE, "legs_panel.jsonl")
        if not os.path.exists(path):
            self.skipTest("legs_panel.jsonl absent")
        s = bc.swap_summary(bc.swap_replay(bc.read_jsonl(path)))
        self.assertEqual((s["n_ladders"], s["n_with_pool"], s["depth0"]), (1291, 1285, 1))
        self.assertEqual((s["tighter_hit"], s["swap_hit"], s["safe_hit"]), (0.8125, 0.9447, 0.9339))

    def test_dabble_replay(self):
        path = os.path.join(REPORTS, "CLA-111_scripts", "wf_slips.jsonl")
        if not os.path.exists(path):
            self.skipTest("wf_slips.jsonl absent")
        rows = [bc.dabble16_budget(s) for s in bc.read_jsonl(path)]
        self.assertEqual(len(rows), 78)
        self.assertEqual(sum(1 for r in rows if "unpriced_legs" in r["rule_blocks"]), 24)
        self.assertEqual(sum(1 for r in rows if "not_exactly_16_legs" in r["rule_blocks"]), 0)
        g = [r for r in rows if r["graded"]]
        self.assertEqual((len(g), sum(r["misses"] for r in g)), (54, 298))
        self.assertAlmostEqual(sum(r["exp_miss"] for r in g), 314.68, delta=0.01)
        self.assertEqual(sum(1 for r in g if r["misses"] <= 3), 14)


if __name__ == "__main__":
    unittest.main()
