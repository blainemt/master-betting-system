#!/usr/bin/env python3
"""Unit tests for combo_eligibility_v2.py (CLA-306).

NOT EXECUTED. The runner that wrote this file refuses python3. The expected files under
tests/ and the data files in this folder were produced by the jq stage programs, which did
run. Run from this folder:
    python3 -m unittest test_combo_eligibility_v2 -v

Three groups:
  TestFixtureParity  the port reproduces the jq outputs on the fixtures, row for row
  TestExamples       direct examples, one or more per v2 rule
  TestDataParity     the port reproduces the data files in this folder (skipped when a file
                     is missing)
"""
import json
import os
import unittest

import combo_eligibility_v2 as ce

HERE = os.path.dirname(os.path.abspath(__file__))


def P(*parts):
    return os.path.join(HERE, *parts)


def V1(*parts):
    return os.path.join(HERE, "..", "CLA-261_scripts", *parts)


def load(path):
    return ce.read_jsonl(path)


def reg_rows():
    return load(V1("registry_20261226.jsonl"))


_REG = None


def reg_map():
    global _REG
    if _REG is None:
        _REG = {r["series"]: r for r in reg_rows()}
    return _REG


def lint(ticker, side, ask=None, bid=None, **kw):
    leg = {"ticker": ticker, "side": side, "ask": ask, "bid": bid}
    leg.update(kw)
    return ce.lint_leg(leg, reg_map())


def lint_rows(legs):
    return [ce.lint_leg(x, reg_map()) for x in legs]


class RowsMixin(unittest.TestCase):
    def assertRowsEqual(self, got, exp, label):
        self.assertEqual(len(got), len(exp), label + ": row count")
        for i, (g, e) in enumerate(zip(got, exp)):
            self.assertEqual(list(g.keys()), list(e.keys()), "%s row %d: key order" % (label, i))
            for k in e:
                self.assertEqual(g[k], e[k], "%s row %d (%s): field %s"
                                 % (label, i, e.get("ticker", e.get("ticket", e.get("list"))), k))

    def needs(self, *paths):
        for p in paths:
            if not os.path.exists(p):
                self.skipTest("missing " + p)


class TestFixtureParity(RowsMixin):
    """The port reproduces the jq outputs on the fixtures, row for row and key for key."""

    def test_legs_v2(self):
        got = list(ce.lint_stream(reg_rows() + load(P("tests", "fixture_legs_v2.jsonl"))))
        self.assertRowsEqual(got, load(P("tests", "expected_legs_v2.jsonl")), "legs v2")
        self.assertEqual(len(got), 49)

    def test_ticket_legs_v2(self):
        got = list(ce.lint_stream(reg_rows() + load(P("tests", "fixture_ticket_v2.jsonl"))))
        self.assertRowsEqual(got, load(P("tests", "expected_ticket_legs_v2.jsonl")), "ticket legs v2")
        self.assertEqual(len(got), 33)

    def test_tickets_v2(self):
        rows = load(P("tests", "expected_ticket_legs_v2.jsonl")) + load(P("tests", "fixture_outcomes.jsonl"))
        got = ce.lint_tickets(rows)
        self.assertRowsEqual(got, load(P("tests", "expected_tickets_v2.jsonl")), "tickets v2")
        self.assertEqual([r["ticket"] for r in got], ["T_CLEAN", "T_BAD", "T_FRESH", "T_LONG"])

    def test_picks_fixture_legs(self):
        got = list(ce.lint_stream(reg_rows() + load(P("tests", "fixture_picks_legs.jsonl"))))
        self.assertRowsEqual(got, load(P("tests", "fixture_picks_in.jsonl")), "picks fixture legs")

    def _picks(self, cfg, expected):
        rows = load(P("tests", cfg)) + load(P("tests", "fixture_picks_in.jsonl"))
        self.assertRowsEqual(ce.build_picklists(rows), load(P("tests", expected)), expected)

    def test_picks_nocap(self):
        self._picks("cfg_nocap.json", "expected_picks_nocap.jsonl")

    def test_picks_cap(self):
        self._picks("cfg_cap.json", "expected_picks_cap.jsonl")

    def test_picks_p95(self):
        self._picks("cfg_p95.json", "expected_picks_p95.jsonl")

    def test_registry_unchanged_from_cla261(self):
        src = P("..", "..", "..", "discovery", "gb145_rfq_experiments", "series_table.json")
        self.needs(src)
        with open(src, "r", encoding="utf-8") as fh:
            got = ce.build_registry(json.load(fh))
        self.assertRowsEqual(got, reg_rows(), "registry")
        self.assertEqual(len(got), 167)
        self.assertEqual(sum(1 for r in got if r["core"]), 99)


class TestExamples(unittest.TestCase):
    """Direct examples. Expected values are the jq outputs in tests/expected_*.jsonl."""

    # -- rounding and the 0.90 line ------------------------------------------------------
    def test_jq_round_is_half_away_from_zero(self):
        self.assertEqual(ce.jq_round(0.5), 1)
        self.assertEqual(ce.jq_round(1.5), 2)
        self.assertEqual(ce.jq_round(2.5), 3)       # Python round(2.5) is 2
        self.assertEqual(ce.jq_round(-2.5), -3)
        self.assertEqual(ce.r4(0.89999), 0.9)
        self.assertIsNone(ce.r4(None))

    def test_alt_matches_jq_alternative_operator(self):
        self.assertIsNone(ce._alt(None))
        self.assertIsNone(ce._alt(False))            # jq: false // null is null
        self.assertEqual(ce._alt(0), 0)              # jq: 0 // null is 0
        self.assertEqual(ce._alt(None, 8), 8)
        self.assertEqual(ce._alt(0, 8), 0)

    def test_one_cent_quotes_have_no_double_precision_edge_at_090(self):
        # Probed in jq: none of these raw anchors is below 0.90, so the rounded comparison and
        # the CLA-261 raw comparison agree on every one-cent quote no wider than 5c.
        for ask, bid in ((0.91, 0.89), (0.92, 0.88), (0.905, 0.895), (0.915, 0.885), (0.925, 0.875), (0.9, 0.9)):
            self.assertFalse((ask + bid) / 2 < 0.9, (ask, bid))
            row = lint("KXNBAAST-26DEC27BKNNYK-NYKMBRIDGES25-8", "no", ask, bid)
            self.assertEqual((row["p_leg"], row["secure90"]), (0.9, True), (ask, bid))
        self.assertEqual(0.93 - 0.03, 0.9)
        self.assertEqual(0.91 - 0.01, 0.9)

    def test_rounded_anchor_decides_the_tier_on_a_sub_cent_quote(self):
        # Synthetic: sub-cent prices do not occur in the real rows. Raw mid 0.89999 rounds to 0.9.
        self.assertLess((0.90004 + 0.89994) / 2, 0.9)
        row = lint("KXNBAREB-26DEC27MINGSW-MINRGOBERT27-16", "no", 0.90004, 0.89994)
        self.assertEqual((row["p_anchor"], row["p_anchor_source"]), (0.9, "own_mid"))
        self.assertTrue(row["secure90_px"])
        self.assertTrue(row["secure90"])

    def test_wide_or_empty_book_is_anchored_at_ask_minus_3c_and_never_secure(self):
        wide = lint("KXNBAPTS-26DEC12MINPHX-MINTLYLES41-15", "no", 0.94, 0.86)
        self.assertEqual((wide["p_leg"], wide["p_anchor_source"], wide["struct_status"]), (0.91, "ask_minus_3c", "WARN"))
        self.assertTrue(wide["secure90_px"])
        self.assertFalse(wide["secure90"])
        empty = lint("KXNBAPTS-26DEC07GSWNOP-GSWYLENDEBORG1-10", "no", 0.97, 0.06)
        self.assertEqual((empty["p_leg"], empty["block_reasons"], empty["kalshi_action"]), (0.94, ["empty_book"], "drop"))
        self.assertTrue(empty["secure90_px"])       # price-only flag ignores the book
        self.assertFalse(empty["secure90"])
        self.assertFalse(empty["dabble_ok"])

    # -- game-event classes --------------------------------------------------------------
    def test_game_event_class_warns_and_is_not_secure(self):
        for tk, side, cl in (("KXNFLOT-26DEC27SFSEA", "no", "K_OTHER_NO"), ("KXNHLF10G-26DEC27BOSNJ-BOS", "yes", "J_OTHER_YES")):
            row = lint(tk, side, 0.95, 0.93)
            self.assertEqual(row["elig_class"], cl)
            self.assertEqual(row["warn_reasons"], ["class_unvalidated_for_tier"])
            self.assertEqual(row["struct_status"], "WARN")
            self.assertFalse(row["tier_class_ok"])
            self.assertTrue(row["secure90_px"])
            self.assertFalse(row["secure90"])
            self.assertEqual(row["kalshi_action"], "use")

    def test_classes_a_to_i_keep_tier_class_ok(self):
        self.assertTrue(lint("KXNBAPTS-26DEC27MEMLAL-MEMX-15", "no", 0.95, 0.94)["tier_class_ok"])
        self.assertTrue(lint("KXNHLTOTAL-26DEC27NYRSTL-9", "no", 0.95, 0.94)["tier_class_ok"])
        self.assertTrue(lint("KXNHLGAME-26DEC27BOSNJ-BOS", "no", 0.95, 0.94)["tier_class_ok"])

    # -- twin quote age ------------------------------------------------------------------
    def test_twin_quote_age_rule(self):
        tk = "KXNBAASTPROT-26DEC27INDDEN-DENNJOKIC15-8"
        fresh = lint(tk, "yes", 0.97, 0.94, twin_ask=0.9, twin_bid=0.88, twin_age_min=30)
        self.assertEqual((fresh["p_leg"], fresh["p_anchor_source"], fresh["secure90"]), (0.89, "twin_mid", False))
        stale = lint(tk, "yes", 0.97, 0.94, twin_ask=0.9, twin_bid=0.88, twin_age_min=200)
        self.assertEqual((stale["p_leg"], stale["p_anchor_source"], stale["secure90"]), (0.955, "own_mid", True))
        edge = lint("KXNBAREBPROT-26DEC27INDDEN-DENNJOKIC15-10", "yes", 0.97, 0.94, twin_ask=0.95, twin_bid=0.93, twin_age_min=180)
        self.assertEqual((edge["p_leg"], edge["p_anchor_source"], edge["secure90"]), (0.94, "twin_mid", True))
        no_age = lint(tk, "yes", 0.97, 0.94, twin_ask=0.9, twin_bid=0.88)
        self.assertEqual(no_age["p_anchor_source"], "twin_mid")   # a missing age does not disqualify

    def test_protected_floor_needs_ask_96(self):
        self.assertFalse(lint("KXNBAPTSPROT-26DEC27MEMLAL-MEMJMORANT12-15", "yes", 0.95, 0.92)["secure90_px"])
        self.assertTrue(lint("KXNBAREBPROT-26DEC27MEMLAL-LALDAYTON5-4", "yes", 0.96, 0.93)["secure90_px"])

    # -- route fields --------------------------------------------------------------------
    def test_route_fields(self):
        a = lint("KXNBAREB-26DEC27INDDEN-DENNJOKIC15-8", "yes", 0.94, 0.93, route_ask=0.96, route_bid=0.92)
        self.assertEqual((a["kalshi_action"], a["route_status"], a["route_secure_px"]), ("route_to_prot_twin", "route_quoted", True))
        self.assertEqual(a["route_ticker"], "KXNBAREBPROT-26DEC27INDDEN-DENNJOKIC15-8")
        self.assertFalse(a["secure90"])              # the standard leg itself stays blocked
        b = lint("KXNBAPTS-26DEC27INDDEN-DENNJOKIC15-15", "yes", 0.94, 0.93, route_ask=0.95, route_bid=0.91)
        self.assertEqual((b["route_status"], b["route_secure_px"]), ("route_quoted", False))
        c = lint("KXNBAAST-26DEC27INDDEN-DENJMURRAY27-4", "yes", 0.92, 0.91)
        self.assertEqual((c["route_status"], c["route_secure_px"], c["route_ask"]), ("route_not_quoted", False, None))
        d = lint("KXNBA3PT-26DEC27INDDEN-DENJMURRAY27-1", "yes", 0.97, 0.96, route_ask=1.0, route_bid=0.97)
        self.assertEqual((d["route_status"], d["route_secure_px"]), ("route_quoted", False))
        e = lint("KXNBAPTS-26DEC27INDDEN-INDTHALIBURTON0-10", "yes", 0.9, 0.88, route_ask=0.97, route_bid=0.93)
        self.assertEqual((e["p_leg"], e["route_secure_px"]), (0.89, False))
        f = lint("KXNBAPTS-26DEC27MEMLAL-MEMX-15", "no", 0.95, 0.94, route_ask=0.97)
        self.assertEqual((f["route_status"], f["route_secure_px"]), (None, False))

    # -- thresholds and ladders ----------------------------------------------------------
    def test_threshold_and_ladder_key(self):
        a = lint("KXNFLPASSYDSPROT-26DEC27DALNYG-DALDPRESCOTT4-200", "yes", 0.93, 0.9)
        self.assertEqual((a["threshold_tk"], a["ladder_key"]), (200, "26DEC27DALNYG|DALDPRESCOTT4|PASSYDS|yes"))
        b = lint("KXNBA2DPROT-26DEC27INDDEN-DENNJOKIC15", "yes", 0.8, 0.76)
        self.assertEqual((b["threshold_tk"], b["ladder_key"]), (None, None))
        c = lint("KXNFLFIRSTTD-26DEC27DALNYG-DALCLAMB88-A", "yes", 0.12, 0.1)
        self.assertEqual((c["threshold_tk"], c["ladder_key"], c["kalshi_action"]), (None, None, "drop"))
        d = lint("KXNBAREB-26DEC27INDDEN-INDMTURNER33-12.5", "no", 0.93, 0.92)
        self.assertEqual((d["threshold_tk"], d["ladder_key"]), (12.5, "26DEC27INDDEN|INDMTURNER33|REB|no"))
        e = lint("KXNBATOTAL-26DEC27UTASAC-250", "no", 0.95, 0.94)
        self.assertEqual((e["threshold_tk"], e["ladder_key"]), (None, None))   # ladders are props only
        std = lint("KXNBAPTS-27JAN05BOSNYK-BOSJTATUM0-40", "no", 0.98, 0.97)
        prot = lint("KXNBAPTSPROT-27JAN05BOSNYK-BOSJTATUM0-40", "no", 0.98, 0.95)
        self.assertEqual(std["ladder_key"], prot["ladder_key"])   # twin series share a ladder

    def test_cost_fields(self):
        row = lint("KXNBAPTS-26DEC03UTAPOR-PORJHOLIDAY5-25", "no", 0.95, 0.92)
        self.assertEqual((row["p_leg"], row["mult_naive"], row["fair_mult"], row["half_spread_cost"]), (0.935, 1.0526, 1.0695, 0.0159))
        self.assertIsNone(lint("KXNBASTL-26DEC27PORDET-DETACUNNINGHAM2-3", "no")["half_spread_cost"])

    # -- CLA-261 behaviour that must not move --------------------------------------------
    def test_v1_rules_kept(self):
        r = lint("KXNFLRECYDS-26DEC27DALNYG-DALCLAMB88-40", "yes", 0.93, 0.91)
        self.assertEqual((r["kalshi_action"], r["route_ticker"]), ("route_to_prot_twin", "KXNFLRECYDSPROT-26DEC27DALNYG-DALCLAMB88-40"))
        for tk in ("KXNHLPTS-26DEC27BOSNJ-BOSDPASTRNAK88-1", "KXNFLPASSATT-26DEC27DALNYG-DALDPRESCOTT4-25"):
            self.assertEqual(lint(tk, "yes", 0.9, 0.88)["kalshi_action"], "switch_leg")
        self.assertEqual(lint("KXNBAGAME-26DEC27OKCHOU-HOU", "no", 0.85, 0.84)["block_reasons"], ["no_side_on_yes_only_event"])
        n = lint("KXNCAAMBTOTAL-26DEC28DUKEUNC-150", "no", 0.92, 0.9)
        self.assertEqual((n["block_reasons"], n["dabble_ok"]), (["ncaab_excluded_on_kalshi"], True))
        two = lint("KXNBAPTS-26DEC27WASCLE-CLEDMITCHELL45-10", "yes", 1.0, 0.99)
        self.assertEqual((two["block_reasons"], two["kalshi_action"]), (["yes_prop_needs_prot:route_to_twin", "ask_at_100"], "drop"))
        p = lint("KXNBAREBPROT-26DEC27MEMLAL-MEMZEDEY14-12", "no", 0.94, 0.9)
        self.assertEqual((p["kalshi_action"], p["route_ticker"]), ("route_to_std_twin", "KXNBAREB-26DEC27MEMLAL-MEMZEDEY14-12"))
        late = lint("KXNBAPTS-26DEC27CHAMIA-MIABPORTIS95-15", "no", 0.95, 0.94, tip="2026-12-27T15:00:00-08:00", logged_at="2026-12-27T15:04:10-08:00")
        self.assertEqual((late["warn_reasons"], late["secure90"]), (["quote_at_or_after_tip"], False))

    def test_model_probability_never_moves_p_leg(self):
        lo = lint("KXNBAREB-26DEC27MINGSW-GSWSCURRY30-8", "no", 0.96, 0.95, cal_p=0.5)
        hi = lint("KXNBAREB-26DEC27MINGSW-GSWSCURRY30-8", "no", 0.96, 0.95, cal_p=0.999)
        self.assertEqual((lo["p_leg"], hi["p_leg"]), (0.955, 0.955))
        self.assertEqual((lo["secure90"], hi["secure90"]), (True, True))
        self.assertEqual((lo["cal_below_anchor"], hi["cal_below_anchor"]), (True, False))

    # -- stage D -------------------------------------------------------------------------
    def _slate(self):
        return load(P("tests", "fixture_picks_in.jsonl"))

    def test_rung_rank_no_side_safest_is_highest_threshold(self):
        ann = ce.annotate_caps([r for r in self._slate() if r["d"] == "2027-01-05"], [])
        rk = {(r["ticker"], r["side"]): r["rung_rank"] for r in ann}
        self.assertEqual(rk[("KXNBAPTS-27JAN05BOSNYK-BOSJTATUM0-40", "no")], 1)
        self.assertEqual(rk[("KXNBAPTSPROT-27JAN05BOSNYK-BOSJTATUM0-40", "no")], 1)
        self.assertEqual(rk[("KXNBAPTS-27JAN05BOSNYK-BOSJTATUM0-35", "no")], 2)
        self.assertEqual(rk[("KXNBAPTS-27JAN05BOSNYK-BOSJTATUM0-30", "no")], 3)
        self.assertIsNone(rk[("KXNBATOTAL-27JAN05BOSNYK-250", "no")])

    def test_rung_rank_yes_side_safest_is_lowest_threshold(self):
        legs = lint_rows([{"ticker": "KXNBAPTSPROT-27JAN05BOSNYK-BOSJTATUM0-%d" % t, "side": "yes", "ask": 0.9, "bid": 0.88, "d": "2027-01-05"} for t in (25, 15, 20)])
        ann = ce.annotate_caps(legs, ["KXNBAPTSPROT-27JAN05BOSNYK-BOSJTATUM0-20|yes"])
        self.assertEqual([r["rung_rank"] for r in ann], [3, 1, 2])
        self.assertEqual([r["cap_state"] for r in ann], ["tighter_rung_than_capped", None, "rung_at_exposure_cap"])
        self.assertEqual([r["subject_capped"] for r in ann], [True, True, True])

    def test_cap_states_switch_player_never_a_tighter_rung(self):
        ann = ce.annotate_caps([r for r in self._slate() if r["d"] == "2027-01-05"], ["KXNBAPTS-27JAN05BOSNYK-BOSJTATUM0-40|no"])
        st = {(r["ticker"], r["side"]): (r["cap_state"], r["subject_capped"]) for r in ann}
        self.assertEqual(st[("KXNBAPTS-27JAN05BOSNYK-BOSJTATUM0-40", "no")], ("rung_at_exposure_cap", True))
        self.assertEqual(st[("KXNBAPTSPROT-27JAN05BOSNYK-BOSJTATUM0-40", "no")], ("same_rung_as_capped", True))
        self.assertEqual(st[("KXNBAPTS-27JAN05BOSNYK-BOSJTATUM0-35", "no")], ("tighter_rung_than_capped", True))
        self.assertEqual(st[("KXNBAPTS-27JAN05BOSNYK-BOSJTATUM0-30", "no")], ("tighter_rung_than_capped", True))
        self.assertEqual(st[("KXNBAREB-27JAN05BOSNYK-BOSJTATUM0-14", "no")], (None, True))     # other stat, same player
        self.assertEqual(st[("KXNBAAST-27JAN05BOSNYK-NYKJBRUNSON11-12", "no")], (None, False))  # other player
        self.assertEqual(st[("KXNBATOTAL-27JAN05BOSNYK-250", "no")], (None, False))              # game line

    def test_capped_pick_moves_to_a_different_player(self):
        base = ce.build_picklists([{"cfg": True}] + self._slate())
        capd = ce.build_picklists([{"cfg": True, "capped": ["KXNBAPTS-27JAN05BOSNYK-BOSJTATUM0-40|no"]}] + self._slate())
        k0 = [x["ticker"] for x in base[0]["legs"]]
        k1 = [x["ticker"] for x in capd[0]["legs"]]
        self.assertIn("KXNBAPTS-27JAN05BOSNYK-BOSJTATUM0-40", k0)
        self.assertFalse(any("BOSJTATUM0" in t for t in k1))
        self.assertIn("KXNBAAST-27JAN05BOSNYK-NYKJBRUNSON11-12", k1)
        self.assertEqual((base[0]["n"], capd[0]["n"], capd[0]["status"]), (8, 8, "OK"))
        self.assertEqual(len([r for r in capd if r["schema"] == ce.CAP_SCHEMA]), 5)
        self.assertEqual(len([r for r in base if r["schema"] == ce.CAP_SCHEMA]), 0)

    def test_dabble_list_is_exactly_16_or_empty(self):
        out = ce.build_picklists([{"cfg": True}] + self._slate())
        dab = [r for r in out if r.get("list") == "dabble16"]
        self.assertEqual([(r["slate"], r["n"], r["status"]) for r in dab], [("2027-01-05", 16, "OK"), ("2027-01-06", 0, "DABBLE_NOT_16")])
        self.assertEqual(dab[1]["legs"], [])
        self.assertEqual(dab[1]["n_candidates"], 5)
        self.assertIsNone(dab[1]["p_all_hit"])
        self.assertEqual((dab[0]["p_all_hit"], dab[0]["exp_miss"], dab[0]["min_p_leg"], dab[0]["n_games"]), (0.4856, 0.705, 0.94, 10))
        subjects = [(x["game"], x["subject"]) for x in dab[0]["legs"] if x["subject"] is not None and x["elig_class"] in ("A_PROT_YES", "B_STD_YES", "C_NO_CEIL")]
        self.assertEqual(len(subjects), len(set(subjects)))            # one leg per player
        per_game = {}
        for x in dab[0]["legs"]:
            per_game[x["game"]] = per_game.get(x["game"], 0) + 1
        self.assertLessEqual(max(per_game.values()), 2)

    def test_kalshi_list_one_per_game_and_short_status(self):
        out = ce.build_picklists([{"cfg": True}] + self._slate())
        k = [r for r in out if r.get("list") == "kalshi_secure"]
        self.assertEqual([(r["slate"], r["n"], r["status"], r["n_games"]) for r in k], [("2027-01-05", 8, "OK", 8), ("2027-01-06", 3, "SHORT", 3)])
        self.assertEqual((k[0]["p_all_hit"], k[0]["n_graded"], k[0]["n_hit"]), (0.7171, 8, 7))
        self.assertTrue(all(x["elig_class"] not in ("B_STD_YES", "J_OTHER_YES", "K_OTHER_NO") for x in k[0]["legs"]))

    def test_p_max_filters_both_lists(self):
        out = ce.build_picklists([{"cfg": True, "p_max": 0.95}] + self._slate())
        k = out[0]
        self.assertEqual((k["n"], k["min_p_leg"], k["p_all_hit"]), (8, 0.92, 0.5964))
        self.assertTrue(all(x["p_leg"] <= 0.95 for x in k["legs"]))
        self.assertEqual((out[1]["status"], out[1]["n"], out[1]["n_candidates"]), ("DABBLE_NOT_16", 0, 18))

    def test_pick_order_is_deterministic_on_ties(self):
        legs = lint_rows([{"ticker": "KXNBAPTS-27JAN07AAABBB-%s-30" % s, "side": "no", "ask": 0.96, "bid": 0.95, "d": "2027-01-07"} for s in ("BBBZ9", "AAAX1")]
                         + [{"ticker": "KXNBAPTS-27JAN07CCCDDD-CCCY2-30", "side": "no", "ask": 0.96, "bid": 0.95, "d": "2027-01-07"}])
        out = ce.build_picklists([{"cfg": True, "kalshi_max_per_game": 2}] + legs)
        self.assertEqual([x["subject"] for x in out[0]["legs"]], ["AAAX1", "BBBZ9", "CCCY2"])

    # -- stage C v2 ----------------------------------------------------------------------
    def _tickets(self):
        rows = load(P("tests", "expected_ticket_legs_v2.jsonl")) + load(P("tests", "fixture_outcomes.jsonl"))
        return {r["ticket"]: r for r in ce.lint_tickets(rows)}

    def test_ticket_registry_stale_and_fresh(self):
        t = self._tickets()
        self.assertEqual((t["T_CLEAN"]["registry_stale"], t["T_CLEAN"]["ticket_status"], t["T_CLEAN"]["ticket_warn_reasons"]), (True, "WARN", ["registry_stale"]))
        self.assertEqual((t["T_FRESH"]["registry_stale"], t["T_FRESH"]["ticket_status"], t["T_FRESH"]["ticket_warn_reasons"]), (False, "PASS", []))
        self.assertEqual(t["T_FRESH"]["registry_snapshot"], "2026-12-26")

    def test_ticket_expected_misses_and_class_warning(self):
        t = self._tickets()["T_LONG"]
        self.assertEqual((t["n_legs"], t["exp_miss"], t["p_all_hit"], t["p_at_most_one_miss"]), (13, 2.22, 0.0869, 0.3213))
        self.assertEqual(t["ticket_warn_reasons"], ["class_unvalidated_leg", "exp_miss_ge_2"])
        self.assertEqual((t["n_secure90_px"], t["n_secure90"]), (1, 0))

    def test_ticket_cost_and_return_fields(self):
        t = self._tickets()
        self.assertEqual((t["T_CLEAN"]["half_spread_cost_sum"], t["T_CLEAN"]["ask_over_fair"], t["T_CLEAN"]["ret_per_dollar_clean"]), (0.058, 0.9436, 0.9702))
        self.assertEqual((t["T_BAD"]["fill_multiple"], t["T_BAD"]["ret_per_dollar_clean"]), (None, 0.9912))   # falls back to posted_mult
        self.assertEqual((t["T_BAD"]["n_secure90_px"], t["T_BAD"]["n_secure90"]), (7, 4))
        self.assertEqual((t["T_BAD"]["exp_miss"], t["T_BAD"]["exp_miss_graded"], t["T_BAD"]["n_graded"], t["T_BAD"]["n_miss"]), (0.4, 0.305, 5, 2))

    def test_ticket_block_rules_kept(self):
        t = self._tickets()["T_BAD"]
        self.assertEqual(t["ticket_status"], "BLOCK")
        self.assertEqual(t["ticket_block_reasons"], ["protected_picks_not_confirmed", "blocked_legs", "unprotected_yes_prop"])
        self.assertEqual((t["same_game_extra"], t["same_player_pairs"]), (2, 1))


class TestDataParity(RowsMixin):
    """The port reproduces the data files in this folder. Each test skips if a file is missing."""

    def _lint(self, legs_path, out_path, n):
        self.needs(legs_path, out_path)
        got = list(ce.lint_stream(reg_rows() + load(legs_path)))
        self.assertEqual(len(got), n)
        self.assertRowsEqual(got, load(out_path), os.path.basename(out_path))

    def test_tracker_candidates_dec27(self):
        self._lint(V1("cand_20261227.jsonl"), P("shadow_legs_20261227_v2.jsonl"), 1295)

    def test_asof_replay(self):
        self._lint(P("asof_in.jsonl"), P("replay_asof_v2.jsonl"), 18607)

    def test_pool_dec27(self):
        self._lint(P("pool_in_20261227.jsonl"), P("shadow_pool_legs_20261227.jsonl"), 733)

    def test_ticket_legs(self):
        self._lint(V1("tickets_in.jsonl"), P("shadow_ticket_legs_v2.jsonl"), 4030)

    def test_tickets(self):
        self.needs(P("shadow_ticket_legs_v2.jsonl"), V1("replay_placed.jsonl"), P("shadow_tickets_v2.jsonl"))
        got = ce.lint_tickets(load(P("shadow_ticket_legs_v2.jsonl")) + load(V1("replay_placed.jsonl")))
        self.assertEqual(len(got), 85)
        self.assertRowsEqual(got, load(P("shadow_tickets_v2.jsonl")), "shadow_tickets_v2")

    def _picks(self, cfg, legs, out):
        self.needs(P(cfg), P(legs), P(out))
        got = ce.build_picklists(load(P(cfg)) + load(P(legs)))
        self.assertRowsEqual(got, load(P(out)), out)

    def test_picks_asof_default(self):
        self._picks("cfg_default.json", "replay_asof_v2.jsonl", "picks_asof_p100.jsonl")

    def test_picks_asof_p95(self):
        self._picks("cfg_p95.json", "replay_asof_v2.jsonl", "picks_asof_p95.jsonl")

    def test_picks_asof_cap_experiment(self):
        self._picks("cfg_capexp.json", "replay_asof_v2.jsonl", "picks_asof_capexp.jsonl")

    def test_picks_pool_dec27(self):
        self._picks("cfg_default.json", "shadow_pool_legs_20261227.jsonl", "shadow_picks_pool_20261227.jsonl")


if __name__ == "__main__":
    unittest.main()
