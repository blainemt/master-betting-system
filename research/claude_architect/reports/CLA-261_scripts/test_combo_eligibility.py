#!/usr/bin/env python3
"""Unit tests for combo_eligibility.py (CLA-261).

NOT EXECUTED in the authoring run (the runner refuses python3). The expected files under
tests/ were produced by the jq stage programs, which did run. Run from this folder:
    python3 -m unittest test_combo_eligibility -v
"""
import json
import os
import unittest

import combo_eligibility as ce

HERE = os.path.dirname(os.path.abspath(__file__))


def P(*parts):
    return os.path.join(HERE, *parts)


def load(*parts):
    return ce.read_jsonl(P(*parts))


def reg_rows():
    return load("registry_20261226.jsonl")


def reg_map():
    return {r["series"]: r for r in reg_rows()}


def lint(ticker, side, ask=None, bid=None, **kw):
    leg = {"ticker": ticker, "side": side, "ask": ask, "bid": bid}
    leg.update(kw)
    return ce.lint_leg(leg, reg_map())


class RowsMixin(unittest.TestCase):
    def assertRowsEqual(self, got, exp, label):
        self.assertEqual(len(got), len(exp), label + ": row count")
        for i, (g, e) in enumerate(zip(got, exp)):
            self.assertEqual(list(g.keys()), list(e.keys()), "%s row %d: key order" % (label, i))
            for k in e:
                self.assertEqual(g[k], e[k], "%s row %d (%s): field %s"
                                 % (label, i, e.get("ticker", e.get("ticket", e.get("series"))), k))


class TestFixtureParity(RowsMixin):
    """(a) The port reproduces the jq outputs on the hand-built fixtures, row for row."""

    def test_legs(self):
        got = list(ce.lint_stream(reg_rows() + load("tests", "fixture_legs.jsonl")))
        self.assertRowsEqual(got, load("tests", "expected_legs.jsonl"), "legs")
        self.assertEqual(len(got), 32)

    def test_ticket_legs(self):
        got = list(ce.lint_stream(reg_rows() + load("tests", "fixture_ticket.jsonl")))
        self.assertRowsEqual(got, load("tests", "expected_ticket_legs.jsonl"), "ticket legs")

    def test_tickets(self):
        rows = load("tests", "expected_ticket_legs.jsonl") + load("tests", "fixture_outcomes.jsonl")
        self.assertRowsEqual(ce.lint_tickets(rows), load("tests", "expected_tickets.jsonl"), "tickets")

    def test_registry(self):
        src = P("..", "..", "..", "discovery", "gb145_rfq_experiments", "series_table.json")
        if not os.path.exists(src):
            self.skipTest("series_table.json not found")
        with open(src, "r", encoding="utf-8") as fh:
            got = ce.build_registry(json.load(fh))
        self.assertRowsEqual(got, reg_rows(), "registry")
        self.assertEqual(len(got), 167)
        self.assertEqual(sum(1 for r in got if r["core"]), 99)


class TestExamples(unittest.TestCase):
    """(b) Direct examples. Values are the jq outputs in tests/expected_*.jsonl."""

    def test_series_parsing(self):
        self.assertEqual(ce.parse_series("KXNBAREBPROT"), ("nba", "REB", True))
        self.assertEqual(ce.parse_series("KXNCAAMBTOTAL"), ("ncaab", "TOTAL", False))
        self.assertEqual(ce.parse_series("KXNCAAF"), ("ncaaf", "", False))
        self.assertEqual(ce.parse_series("KXEPLTOTAL"), ("other", "EPLTOTAL", False))
        self.assertEqual(ce.kind_of(""), "futures")
        self.assertEqual(ce.kind_of("WINMARGIN"), "spread")
        self.assertEqual(ce.kind_of("TEAMTOTAL"), "total")
        self.assertEqual(ce.kind_of("OT"), "game_event")

    def test_classes(self):
        self.assertEqual(lint("KXNBAPTSPROT-26DEC27MEMLAL-MEMX-15", "yes", 0.95, 0.92)["elig_class"], "A_PROT_YES")
        self.assertEqual(lint("KXNHLGOAL-26DEC27BOSNJ-BOSX-2", "no", 0.93, 0.92)["elig_class"], "C_NO_CEIL")
        self.assertEqual(lint("KXNHLTOTAL-26DEC27NYRSTL-2", "yes", 0.97, 0.96)["elig_class"], "D_TOT_YES")
        self.assertEqual(lint("KXNFLWINMARGIN-26DEC27DALNYG-DAL15", "no", 0.9, 0.88)["elig_class"], "G_SPR_NO")
        row = lint("KXNFLOT-26DEC27DALNYG", "no", 0.94, 0.93)
        self.assertEqual((row["elig_class"], row["kind"], row["subject"]), ("K_OTHER_NO", "game_event", None))
        self.assertEqual(lint("KXNHLGAME-26DEC27BOSNJ-BOS", "YES", 0.62, 0.6)["side"], "yes")

    def test_route_to_protected_twin(self):
        row = lint("KXNFLRECYDS-26DEC27DALNYG-DALCLAMB88-40", "yes", 0.93, 0.91)
        self.assertEqual(row["struct_status"], "BLOCK")
        self.assertEqual(row["block_reasons"], ["yes_prop_needs_prot:route_to_twin"])
        self.assertEqual(row["kalshi_action"], "route_to_prot_twin")
        self.assertEqual(row["route_ticker"], "KXNFLRECYDSPROT-26DEC27DALNYG-DALCLAMB88-40")
        self.assertFalse(row["kalshi_combo_ok"])
        self.assertTrue(row["dabble_ok"])

    def test_route_to_standard_twin(self):
        row = lint("KXNBAREBPROT-26DEC27MEMLAL-MEMZEDEY14-12", "no", 0.94, 0.9)
        self.assertEqual(row["struct_status"], "WARN")
        self.assertEqual(row["kalshi_action"], "route_to_std_twin")
        self.assertEqual(row["route_ticker"], "KXNBAREB-26DEC27MEMLAL-MEMZEDEY14-12")
        self.assertEqual(row["elig_class"], "C_NO_CEIL")

    def test_yes_prop_without_protected_series(self):
        for tk in ("KXNHLPTS-26DEC27BOSNJ-BOSDPASTRNAK88-1", "KXNFLPASSATT-26DEC27DALNYG-DALDPRESCOTT4-25"):
            row = lint(tk, "yes", 0.9, 0.88)
            self.assertEqual(row["kalshi_action"], "switch_leg")
            self.assertEqual(row["block_reasons"], ["yes_prop_no_prot_series:switch_leg"])
            self.assertIsNone(row["route_ticker"])

    def test_yes_only_and_scope_blocks(self):
        self.assertEqual(lint("KXNBAGAME-26DEC27OKCHOU-HOU", "no", 0.85, 0.84)["block_reasons"],
                         ["no_side_on_yes_only_event"])
        self.assertEqual(lint("KXNBAGAME-26DEC27OKCHOU-HOU", "yes", 0.88, 0.87)["struct_status"], "PASS")
        ncaab = lint("KXNCAAMBTOTAL-26DEC28DUKEUNC-150", "no", 0.92, 0.9)
        self.assertEqual(ncaab["block_reasons"], ["ncaab_excluded_on_kalshi"])
        self.assertTrue(ncaab["dabble_ok"])          # allowed on a Dabble slip, not on a Kalshi parlay
        epl = lint("KXEPLTOTAL-26DEC27CRYARS-5", "no", 0.97, 0.96)
        self.assertEqual(epl["block_reasons"], ["non_core_sport"])
        self.assertFalse(epl["dabble_ok"])
        self.assertEqual(lint("KXMLBGAME-26SEP231840MILPHI-MIL", "yes", 0.6, 0.58)["block_reasons"],
                         ["series_not_in_collection_snapshot"])
        self.assertEqual(lint("KXNCAAF-27-OSU", "yes", 0.4, 0.38)["block_reasons"], ["futures_series"])

    def test_anchor_sources(self):
        own = lint("KXNBAPTSPROT-26DEC27MEMLAL-MEMX-15", "yes", 0.95, 0.92)
        self.assertEqual((own["p_anchor"], own["p_anchor_source"]), (0.935, "own_mid"))
        twin = lint("KXNBAASTPROT-26DEC27BKNNYK-NYKX-4", "yes", 0.97, 0.92, twin_ask=0.95, twin_bid=0.94)
        self.assertEqual((twin["p_anchor"], twin["p_anchor_source"]), (0.945, "twin_mid"))
        wide_twin = lint("KXNBAPTSPROT-26DEC27BKNNYK-NYKX-20", "yes", 0.94, 0.9, twin_ask=0.95, twin_bid=0.86)
        self.assertEqual((wide_twin["p_anchor"], wide_twin["p_anchor_source"]), (0.92, "own_mid"))
        std_nobid = lint("KXNHLGOAL-26DEC27BOSNJ-BOSX-2", "no", 0.93)
        self.assertEqual((std_nobid["p_anchor"], std_nobid["p_anchor_source"]), (0.92, "ask_minus_1c"))
        prot_nobid = lint("KXNBA3PTPROT-26DEC27PHILAC-LACX-1", "yes", 0.97)
        self.assertEqual((prot_nobid["p_anchor"], prot_nobid["p_anchor_source"]), (0.94, "ask_minus_3c"))
        no_ask = lint("KXNBASTL-26DEC27PORDET-DETX-3", "no")
        self.assertEqual((no_ask["p_anchor"], no_ask["quote_status"], no_ask["mult_naive"]), (None, "no_ask", None))

    def test_secure_tier_boundaries(self):
        self.assertFalse(lint("KXNBAPTSPROT-26DEC27MEMLAL-MEMX-15", "yes", 0.95, 0.92)["secure90_px"])
        self.assertTrue(lint("KXNBAREBPROT-26DEC27MEMLAL-LALX-4", "yes", 0.96, 0.93)["secure90"])
        weak_twin = lint("KXNBAPTSPROT-26DEC27PORDET-DETX-15", "yes", 0.96, 0.95, twin_ask=0.9, twin_bid=0.88)
        self.assertEqual((weak_twin["p_anchor"], weak_twin["secure90_px"]), (0.89, False))
        self.assertTrue(lint("KXNBAAST-26DEC27BKNNYK-NYKX-8", "no", 0.91, 0.89)["secure90"])    # mid 0.90
        self.assertFalse(lint("KXNBAAST-26DEC27BKNNYK-NYKX-8", "no", 0.9, 0.89)["secure90_px"])  # mid 0.895

    def test_quote_width_and_empty_book(self):
        tight = lint("KXNHLTOTAL-26DEC27BOSNJ-9", "no", 0.93, 0.88)
        self.assertEqual((tight["quote_status"], tight["width"], tight["secure90"]), ("tight", 0.05, True))
        wide = lint("KXNHLTOTAL-26DEC27OTTNYI-9", "no", 0.93, 0.87)
        self.assertEqual((wide["quote_status"], wide["p_anchor_source"]), ("wide", "ask_minus_3c"))
        self.assertTrue(wide["secure90_px"])
        self.assertFalse(wide["secure90"])
        self.assertFalse(wide["booster_band"])
        empty = lint("KXNBASPREAD-26DEC27OKCHOU-OKC14", "no", 0.9, 0.29)
        self.assertEqual((empty["block_reasons"], empty["kalshi_action"], empty["dabble_ok"]),
                         (["empty_book"], "drop", False))

    def test_ask_ceiling_and_late_quote(self):
        self.assertEqual(lint("KXNBATOTAL-26DEC27UTASAC-250", "no", 0.99, 0.98)["warn_reasons"],
                         ["ask_99_plus_maker_risk"])
        self.assertEqual(lint("KXNBATEAMTOTAL-26DEC27UTASAC-SAC130", "no", 1.0, 0.99)["block_reasons"],
                         ["ask_at_100"])
        both = lint("KXNBAPTS-26DEC27WASCLE-CLEX-10", "yes", 1.0, 0.99)
        self.assertEqual(both["block_reasons"], ["yes_prop_needs_prot:route_to_twin", "ask_at_100"])
        self.assertEqual((both["kalshi_action"], both["route_ticker"]), ("drop", None))
        late = lint("KXNBAPTS-26DEC27CHAMIA-MIABPORTIS95-15", "no", 0.95, 0.94,
                    tip="2026-12-27T15:00:00-08:00", logged_at="2026-12-27T15:04:10-08:00")
        self.assertEqual(late["warn_reasons"], ["quote_at_or_after_tip"])
        self.assertTrue(late["secure90_px"])
        self.assertFalse(late["secure90"])

    def test_model_probability_never_moves_p_leg(self):
        row = lint("KXNBAREB-26DEC27MINGSW-GSWSCURRY30-8", "no", 0.96, 0.95, cal_p=0.93)
        self.assertTrue(row["cal_below_anchor"])
        self.assertEqual((row["p_anchor"], row["p_leg"], row["mult_naive"]), (0.955, 0.955, 1.0417))

    def test_rounding_matches_jq(self):
        self.assertEqual([ce.jq_round(x) for x in (0.5, 1.5, 2.5, -0.5, 2.4999)], [1, 2, 3, -1, 2])
        self.assertEqual(ce.r4(1 / 0.95), 1.0526)
        self.assertEqual(ce.r4(None), None)
        self.assertEqual(ce.r2(151.8349), 151.83)

    def test_ticket_verdicts(self):
        rows = load("tests", "expected_ticket_legs.jsonl") + load("tests", "fixture_outcomes.jsonl")
        clean, bad = ce.lint_tickets(rows)
        self.assertEqual((clean["ticket_status"], clean["n_games"], clean["same_game_extra"]), ("PASS", 6, 0))
        self.assertEqual((clean["p_all_hit"], clean["p_at_most_one_miss"]), (0.693, 0.9557))
        self.assertEqual((clean["mult_naive"], clean["fill_credit"]), (1.36, 1.0282))
        self.assertEqual(bad["ticket_status"], "BLOCK")
        self.assertEqual(bad["ticket_block_reasons"],
                         ["protected_picks_not_confirmed", "blocked_legs", "unprotected_yes_prop"])
        self.assertEqual(bad["ticket_warn_reasons"],
                         ["same_game_legs", "same_player_pairs", "ask_99_plus_leg", "wide_quote_leg",
                          "no_on_prot_series"])
        self.assertEqual((bad["max_legs_one_game"], bad["same_player_pairs"]), (3, 1))
        self.assertEqual((bad["n_graded"], bad["n_miss"], bad["n_graded_block"], bad["n_miss_block"]), (5, 2, 2, 1))

    def test_apply_outcomes(self):
        row = lint("KXNHLTOTAL-26DEC27NYRSTL-9", "no", 0.94, 0.93)
        out = ce.apply_outcomes([row], [{"ticker": row["ticker"], "side": "NO", "outcome": 1}],
                                graded_at="2026-12-28T06:00:00Z")
        self.assertEqual((out[0]["outcome"], out[0]["graded_at"]), (1, "2026-12-28T06:00:00Z"))
        self.assertIsNone(row["outcome"])            # input row is not mutated
        self.assertEqual(ce.apply_outcomes([row], [])[0], row)


class TestDataParity(RowsMixin):
    """(c) Parity with the jq outputs on real inputs. Each case skips when a file is missing."""

    def _lint_case(self, src, exp):
        if not (os.path.exists(P(src)) and os.path.exists(P(exp))):
            self.skipTest("missing " + src + " or " + exp)
        got = list(ce.lint_stream(reg_rows() + load(src)))
        self.assertRowsEqual(got, load(exp), exp)

    def test_shadow_legs_dec27(self):
        self._lint_case("cand_20261227.jsonl", "shadow_legs_20261227.jsonl")

    def test_replay_prot(self):
        self._lint_case("replay_in_prot.jsonl", "replay_prot.jsonl")

    def test_replay_placed(self):
        self._lint_case("replay_in_placed.jsonl", "replay_placed.jsonl")

    def test_shadow_ticket_legs(self):
        self._lint_case("tickets_in.jsonl", "shadow_ticket_legs.jsonl")

    def test_shadow_tickets(self):
        need = ("shadow_ticket_legs.jsonl", "replay_placed.jsonl", "shadow_tickets.jsonl")
        if not all(os.path.exists(P(f)) for f in need):
            self.skipTest("missing ticket files")
        got = ce.lint_tickets(load("shadow_ticket_legs.jsonl") + load("replay_placed.jsonl"))
        self.assertRowsEqual(got, load("shadow_tickets.jsonl"), "shadow_tickets")


if __name__ == "__main__":
    unittest.main()
