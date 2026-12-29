"""Unit and parity tests for cla807_wave_gate.py (stdlib unittest; NOT EXECUTED in the
authoring runner, where python3 was refused). Run:

    python3 -m unittest /workspace/master-betting/research/claude_architect/reports/CLA-807_scripts/test_cla807_wave_gate.py
"""
import json
import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import cla807_wave_gate as g  # noqa: E402

FX = os.path.join(HERE, "fixtures")
L765 = os.path.join(HERE, "..", "CLA-765_scripts", "l765.jsonl")
HIST = os.path.join(HERE, "wave_audit_v3_hist.jsonl")
PG807 = os.path.join(HERE, "pg807.jsonl")


def _jsonl(path):
    with open(path) as fh:
        return [json.loads(l) for l in fh if l.strip()]


def leg(ticket, tk, cls, p2, y=1, d="2026-12-03", T=None, tag="t"):
    return {"ticket": ticket, "tag": tag, "d": d, "tk": tk, "cls": cls, "p2": p2, "y": y, "T": T}


def assert_rows_equal(tc, got, exp):
    tc.assertEqual(len(got), len(exp))
    for a, b in zip(got, exp):
        tc.assertEqual(set(a), set(b), msg=b.get("ticket"))
        for k in b:
            va, vb = a[k], b[k]
            if isinstance(vb, float) or isinstance(va, float):
                if va is None or vb is None:
                    tc.assertEqual(va, vb, msg=(b["ticket"], k))
                else:
                    tc.assertTrue(math.isclose(va, vb, rel_tol=1e-9, abs_tol=1e-12), msg=(b["ticket"], k, va, vb))
            else:
                tc.assertEqual(va, vb, msg=(b["ticket"], k))


class Parsing(unittest.TestCase):
    def test_entity_prop(self):
        self.assertEqual(g.entity({"tk": "KXNBAASTPROT-26DEC26MEMLAC-LACBINGRAM7-2", "cls": "PROT_FLOOR_YES"}),
                         "26DEC26MEMLAC|LACBINGRAM")

    def test_entity_ceiling_no(self):
        self.assertEqual(g.entity({"tk": "KXNBA3PT-26DEC03CLECHI-CHIIOKORO35-3", "cls": "PROP_CEILING_NO"}),
                         "26DEC03CLECHI|CHIIOKORO")

    def test_entity_game_line_is_ticker(self):
        tk = "KXNBATOTAL-26DEC03CLECHI-230"
        self.assertEqual(g.entity({"tk": tk, "cls": "TAIL_TOTAL_NO"}), tk)

    def test_family_strips_prot(self):
        self.assertEqual(g.family("KXNBAREBPROT-26DEC03CLECHI-CHIX1-4"), "KXNBAREB")
        self.assertEqual(g.family("KXNBAREB-26DEC03CLECHI-CHIX1-4"), "KXNBAREB")

    def test_family_protas_trap(self):
        # a player named Protas must not touch the family; only a trailing PROT on the series
        self.assertEqual(g.family("KXNHLPTS-26DEC03BOSDET-DETPROTAS21-1"), "KXNHLPTS")
        self.assertEqual(g.family("KXNHLPTSPROT-26DEC03BOSDET-DETPROTAS21-1"), "KXNHLPTS")

    def test_side(self):
        self.assertEqual(g.side("PROT_FLOOR_YES"), "Y")
        self.assertEqual(g.side("STD_PROP_YES"), "Y")
        self.assertEqual(g.side("PROP_CEILING_NO"), "N")
        self.assertEqual(g.side("TAIL_TOTAL_NO"), "X")

    def test_jq_alt_semantics(self):
        self.assertEqual(g.jq_alt(None, 0.9), 0.9)
        self.assertEqual(g.jq_alt(False, 0.9), 0.9)
        self.assertEqual(g.jq_alt(0, 0.9), 0)      # 0 is truthy in jq
        self.assertEqual(g.pv_of({"p2": None, "mid": None, "a": 0.85}), 0.85)


class PriceMemory(unittest.TestCase):
    def test_later_placement_takes_min(self):
        legs = [leg("A", "KXNBAPTS-26DEC03X-XP1-10", "STD_PROP_YES", 0.80, T=100),
                leg("B", "KXNBAPTS-26DEC03X-XP1-10", "STD_PROP_YES", 0.85, T=200)]
        pm = {r["ticket"]: r["pm"] for r in g.prepare_legs(legs)}
        self.assertEqual(pm, {"A": 0.80, "B": 0.80})

    def test_fall_keeps_current(self):
        legs = [leg("A", "KXNBAPTS-26DEC03X-XP1-10", "STD_PROP_YES", 0.85, T=100),
                leg("B", "KXNBAPTS-26DEC03X-XP1-10", "STD_PROP_YES", 0.80, T=200)]
        pm = {r["ticket"]: r["pm"] for r in g.prepare_legs(legs)}
        self.assertEqual(pm, {"A": 0.85, "B": 0.80})

    def test_null_T_untouched(self):
        legs = [leg("A", "KXNBAPTS-26DEC03X-XP1-10", "STD_PROP_YES", 0.80, T=100),
                leg("B", "KXNBAPTS-26DEC03X-XP1-10", "STD_PROP_YES", 0.85, T=None)]
        pm = {r["ticket"]: r["pm"] for r in g.prepare_legs(legs)}
        self.assertEqual(pm["B"], 0.85)

    def test_pm_cut_counted(self):
        legs = [leg("A", "KXNBAPTS-26DEC03X-XP1-10", "STD_PROP_YES", 0.80, T=100),
                leg("B", "KXNBAPTS-26DEC03X-XP1-10", "STD_PROP_YES", 0.85, T=200)]
        rows = {r["ticket"]: r for r in g.wave_audit_v3(legs)}
        self.assertEqual(rows["B"]["n_pm_cut"], 1)
        self.assertIn("L4_price_memory_cut", rows["B"]["notes"])


class TicketProbability(unittest.TestCase):
    def _two_slates(self, y_prior):
        prior = [leg("P%d" % i, "KXNBA3PT-26DEC03X-XP%d-3" % i, "PROP_CEILING_NO", 0.80, y=y_prior, d="2026-12-03")
                 for i in range(10)]
        now = [leg("N", "KXNBA3PT-26DEC04X-XQ1-3", "PROP_CEILING_NO", 0.80, d="2026-12-04")]
        return {r["ticket"]: r for r in g.wave_audit_v3(prior + now)}

    def test_haircut_only_never_raises(self):
        rows = self._two_slates(y_prior=1)       # prior shift negative (legs over-hit)
        self.assertAlmostEqual(rows["N"]["p_ticket_hc"], 0.80)

    def test_haircut_applies_when_overpriced(self):
        rows = self._two_slates(y_prior=0)       # prior shift = 10*0.8/60
        self.assertAlmostEqual(rows["N"]["p_ticket_hc"], 0.80 - 8.0 / 60)

    def test_first_slate_no_shift(self):
        rows = self._two_slates(y_prior=0)
        self.assertAlmostEqual(rows["P0"]["p_ticket_hc"], 0.80)

    def test_null_price_null_product(self):
        legs = [leg("A", "KXNBAPTS-26DEC03X-XP1-10", "STD_PROP_YES", None)]
        r = g.wave_audit_v3(legs)[0]
        self.assertIsNone(r["p_ticket_mid"])
        self.assertIsNone(r["p_ticket_hc"])
        self.assertIsNone(r["p_ticket_pair_diag"])


class PairCounts(unittest.TestCase):
    def test_yy_opp_band(self):
        legs = [leg("A", "KXNBAPTSPROT-26DEC03X-XP1-10", "PROT_FLOOR_YES", 0.97),
                leg("A", "KXNBAREBPROT-26DEC03X-XP1-4", "PROT_FLOOR_YES", 0.97),
                leg("A", "KXNBAREB-26DEC03X-XP1-12", "PROP_CEILING_NO", 0.90),
                leg("A", "KXNBAASTPROT-26DEC03X-XQ2-2", "PROT_FLOOR_YES", 0.97)]
        r = g.wave_audit_v3(legs)[0]
        self.assertEqual(r["n_yy_pairs"], 1)
        self.assertEqual(r["n_opp_pairs"], 2)
        self.assertEqual(r["n_band"], 1)
        self.assertEqual(r["n_nested"], 0)
        self.assertEqual(r["notes"], ["TOPP_opposite_side_same_player", "BAND_same_stat_yes_and_no",
                                      "STACK_PRICED_check_rfq"])

    def test_nested_rungs(self):
        legs = [leg("A", "KXNBAREBPROT-26DEC03X-XP1-4", "PROT_FLOOR_YES", 0.97),
                leg("A", "KXNBAREB-26DEC03X-XP1-8", "STD_PROP_YES", 0.80)]
        r = g.wave_audit_v3(legs)[0]
        self.assertEqual((r["n_yy_pairs"], r["n_nested"]), (0, 1))
        self.assertIn("NESTED_same_stat_rungs", r["notes"])

    def test_pair_diag_factor(self):
        legs = [leg("A", "KXNBAPTSPROT-26DEC03X-XP1-10", "PROT_FLOOR_YES", 0.97),
                leg("A", "KXNBAREBPROT-26DEC03X-XP1-4", "PROT_FLOOR_YES", 0.97)]
        r = g.wave_audit_v3(legs)[0]
        self.assertAlmostEqual(r["p_ticket_pair_diag"], 0.97 * 0.97 * 1.0515)
        self.assertEqual(r["decision"], "OK")


class W1E(unittest.TestCase):
    def _slate(self, n_t, shared_on):
        legs = []
        for i in range(n_t):
            # letters, not digits: entity() strips trailing digits, so XU0/XU1 would collapse to XU
            legs.append(leg("T%02d" % i, "KXNBAPTSPROT-26DEC03X-XU%s7-10" % chr(65 + i), "PROT_FLOOR_YES", 0.97))
            if i < shared_on:
                legs.append(leg("T%02d" % i, "KXNBAPTSPROT-26DEC03X-XSTAR1-10", "PROT_FLOOR_YES", 0.97))
        return {r["ticket"]: r for r in g.wave_audit_v3(legs)}

    def test_two_tickets_never(self):
        self.assertFalse(self._slate(2, 2)["T00"]["w1e"])

    def test_three_tickets_threshold_3(self):
        self.assertTrue(self._slate(3, 3)["T00"]["w1e"])
        self.assertFalse(self._slate(3, 2)["T00"]["w1e"])

    def test_six_tickets_threshold_3(self):
        rows = self._slate(6, 3)
        self.assertTrue(rows["T00"]["w1e"])
        self.assertEqual(rows["T00"]["decision"], "DIVERSIFY_W1E")
        self.assertFalse(rows["T05"]["w1e"])     # T05 does not carry the shared entity

    def test_r96_precedes_w1e(self):
        legs = []
        for i in range(3):
            legs.append(leg("T%d" % i, "KXNBAPTSPROT-26DEC03X-XSTAR1-10", "PROT_FLOOR_YES", 0.93))
        rows = g.wave_audit_v3(legs)
        self.assertTrue(all(r["decision"] == "REBUILD_R96" for r in rows))


class LiveChecks(unittest.TestCase):
    def test_cases_file(self):
        with open(os.path.join(FX, "live_cases.json")) as fh:
            cases = json.load(fh)
        self.assertGreaterEqual(len(cases), 10)
        for c in cases:
            out = g.live_leg_checks_v2(c["row"], c["ctx"])
            self.assertEqual(out["decision"], c["expect_decision"], msg=c["name"])
            self.assertAlmostEqual(out["p_leg"], c["expect_p_leg"], msg=c["name"])
            self.assertEqual(out["live807"]["schema"], "cla807.live_leg.v2")
            if "expect_note" in c:
                self.assertIn(c["expect_note"], out["live807"]["notes"], msg=c["name"])
            self.assertLessEqual(out["p_leg"], c["row"]["mid"] + 1e-12, msg=c["name"])

    def test_fix_a_hold_keeps_replace(self):
        row = {"ticker": "KXNBAASTPROT-26DEC21A-AX1-4", "cls": "PROT_FLOOR_YES", "sport": "nba",
               "team": "A", "mid": 0.93, "decision": "REPLACE", "minutes_to_start_corrected": 100}
        self.assertEqual(g.live_leg_checks_v2(row, {})["decision"], "REPLACE")

    def test_fix_b_requote_memory_replace(self):
        row = {"ticker": "KXNBAASTPROT-26DEC21A-AX1-4", "cls": "PROT_FLOOR_YES", "sport": "nba",
               "team": "A", "mid": 0.97, "decision": "PASS", "minutes_to_start_corrected": 100}
        out = g.live_leg_checks_v2(row, {"first_wave_mid": 0.955})
        self.assertEqual(out["decision"], "REPLACE")
        self.assertIn("R96_after_price_memory", out["live807"]["notes"])

    def test_fix_c_window_edges(self):
        base = {"ticker": "KXNBASPREAD-26DEC21A-A12", "cls": "ALT_SPREAD_NO", "sport": "nba", "mid": 0.9}
        f = lambda m: g.live_leg_checks_v2(dict(base, minutes_to_start_corrected=m), {})["decision"]
        self.assertEqual([f(1), f(0), f(-19.9), f(-20), f(-45)], ["PASS", "BLOCK", "BLOCK", "PASS", "PASS"])
        self.assertEqual(g.live_leg_checks_v2(dict(base, minutes_to_start_corrected=-5), {})["live807"]["minutes_live"], 5)


class Parity(unittest.TestCase):
    def test_fixture_parity(self):
        got = g.wave_audit_v3(_jsonl(os.path.join(FX, "audit_in.jsonl")))
        exp = _jsonl(os.path.join(FX, "audit_expected.jsonl"))
        self.assertEqual(len(exp), 80)
        assert_rows_equal(self, got, exp)

    @unittest.skipUnless(os.path.exists(L765) and os.path.exists(HIST), "full history not on disk")
    def test_full_history_parity(self):
        got = g.wave_audit_v3(_jsonl(L765))
        exp = _jsonl(HIST)
        self.assertEqual(len(exp), 277)
        assert_rows_equal(self, got, exp)

    @unittest.skipUnless(os.path.exists(PG807), "pg807 not on disk")
    def test_pair_coupling_matches_jq(self):
        res = g.pair_coupling(_jsonl(PG807))["all"]
        self.assertEqual((res["pairs"], res["games"], res["O"]), (828, 74, 52))
        self.assertEqual(round(res["Ewf"], 1), 19.8)
        self.assertEqual(round(res["z_wf"], 2), 2.81)

    @unittest.skipUnless(os.path.exists(PG807) and os.path.exists(L765), "inputs not on disk")
    def test_build_player_games_matches_jq(self):
        got = g.build_player_games(_jsonl(L765))
        exp = _jsonl(PG807)
        self.assertEqual(len(got), len(exp))
        self.assertEqual([r["ent"] for r in got], [r["ent"] for r in exp])
        self.assertEqual(sum(len(r["fams"]) > 1 for r in got), 352)


if __name__ == "__main__":
    unittest.main()
