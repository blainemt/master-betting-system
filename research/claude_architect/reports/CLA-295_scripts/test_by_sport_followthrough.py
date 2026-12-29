#!/usr/bin/env python3
"""Unit and parity tests for by_sport_followthrough.py (CLA-295).

STATUS: NEVER EXECUTED. python3 is refused in the research runner. Every expected value
below was produced by the inline jq programs saved in this folder (or read from their
stored outputs), not by Python. Run on a box where Python is allowed:

    python3 -m unittest -v test_by_sport_followthrough.py

Fixture parity needs only the files in tests/. The larger parity tests skip themselves when
their inputs are absent. No test reads an outcome for a game dated 2026-12-27 or later: the
Dec 27 parity test reads pre-bet ticket legs and quotes only.
"""

import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import by_sport_followthrough as e  # noqa: E402

TESTS = os.path.join(HERE, "tests")
CLA263 = os.path.join(os.path.dirname(HERE), "CLA-263_scripts")


def here(name):
    return os.path.join(HERE, name)


def close(tc, got, exp, path="$", tol=1e-9):
    """Recursive equality with a relative tolerance on numbers (jq prints 17 digits)."""
    if isinstance(exp, dict):
        tc.assertIsInstance(got, dict, path)
        tc.assertEqual(sorted(got), sorted(exp), path)
        for k in exp:
            close(tc, got[k], exp[k], path + "." + k, tol)
    elif isinstance(exp, list):
        tc.assertIsInstance(got, list, path)
        tc.assertEqual(len(got), len(exp), path)
        for i, (g, x) in enumerate(zip(got, exp)):
            close(tc, g, x, "%s[%d]" % (path, i), tol)
    elif exp is None or isinstance(exp, (bool, str)):
        tc.assertEqual(got, exp, path)
        tc.assertEqual(type(got), type(exp), path)
    else:
        tc.assertNotIsInstance(got, bool, path)
        tc.assertIsInstance(got, (int, float), path)
        tc.assertLessEqual(abs(got - exp), tol * max(1.0, abs(exp)), "%s: %r != %r" % (path, got, exp))


def need(*paths):
    missing = [p for p in paths if not os.path.exists(p)]
    return unittest.skipIf(bool(missing), "missing input: " + ", ".join(missing))


class JqSemantics(unittest.TestCase):
    """Reference values printed by jq on 2026-12-27 (see README, 'jq semantics check')."""

    def test_round_half_away_from_zero(self):
        self.assertEqual(e.jround(2.5), 3)
        self.assertEqual(e.jround(-2.5), -3)
        self.assertEqual(e.r4(0.00005), 0.0001)
        self.assertEqual(e.r4(0.12345), 0.1235)

    def test_alternative_operator(self):
        self.assertIsNone(e.alt(False, None))        # false // null -> null
        self.assertEqual(e.alt(0, 7), 0)              # 0 is truthy in jq
        self.assertEqual(e.alt(None, 1), 1)
        self.assertEqual(e.alt(None, False, "x"), "x")

    def test_min_of_empty_then_default(self):
        self.assertIsNone(e.jmin([]))
        self.assertEqual(e.alt(e.jmin([]), 1), 1)

    def test_null_ordering(self):
        self.assertTrue(e.jlt(None, 1))               # null < 1
        self.assertFalse(e.jge(None, 1))              # null >= 1 is false

    def test_string_plus_null(self):
        self.assertEqual(e.sadd("a", None, "b"), "ab")

    def test_group_by_sorts_and_is_stable(self):
        rows = [{"k": "b", "v": 1}, {"k": "a", "v": 2}, {"k": "b", "v": 3}]
        got = [[r["v"] for r in g] for g in e.group_by(rows, lambda r: r["k"])]
        self.assertEqual(got, [[2], [1, 3]])

    def test_left_to_right_sum_and_product(self):
        self.assertIsNone(e.jsum([]))
        self.assertEqual(e.prod([]), 1)
        self.assertEqual(e.jsum([0.1, 0.2, 0.3]), (0.1 + 0.2) + 0.3)

    def test_to_number(self):
        self.assertEqual(e.to_number("15"), 15)
        self.assertEqual(e.to_number("1.5"), 1.5)
        self.assertIsNone(e.to_number("FXG3"))
        self.assertIsNone(e.to_number("KXNBAGAME"))


class Numerics(unittest.TestCase):
    def test_fit_shift_golden(self):
        asks = [0.9, 0.92, 0.95, 0.85, 0.88, 0.97, 0.91, 0.83]
        ys = [1, 1, 1, 0, 1, 1, 0, 1]
        d = e.fit_shift([{"l": e.logit(e.clip(a)), "y": y} for a, y in zip(asks, ys)])
        self.assertAlmostEqual(d, -1.1525138179934502, places=9)
        self.assertAlmostEqual(e.sigmoid(e.logit(0.9) + d), 0.7397579270375064, places=9)

    def test_fit_shift_edges(self):
        self.assertEqual(e.fit_shift([]), 0)
        self.assertEqual(e.fit_shift([{"l": 2, "y": 1}, {"l": 1, "y": 1}]), 8)   # clipped

    def test_shadow_haircut_values(self):
        # NBA protected YES cell of the fixture table: shift -0.3961 on the ask
        self.assertEqual(e.r4(e.sigmoid(e.logit(e.clip(0.96)) - 0.3961)), 0.9417)
        self.assertEqual(e.r4(e.sigmoid(e.logit(e.clip(0.86)) - 0.3961)), 0.8052)

    def test_grade(self):
        self.assertEqual(e.grade_of(None), "none")
        self.assertEqual(e.grade_of({"n": 2055, "D": 23}), "A")
        self.assertEqual(e.grade_of({"n": 705, "D": 7}), "B")
        self.assertEqual(e.grade_of({"n": 156, "D": 15}), "C")
        self.assertEqual(e.grade_of({"n": 84, "D": 4}), "none")
        self.assertEqual(e.grade_of({"n": 5000}), "none")      # missing D compares as null


class Labels(unittest.TestCase):
    def lab(self, ticker, side):
        parts = ticker.split("-")
        ser = parts[0]
        sp = e.sport_of(ser)
        cls = e.leg_class(ser, side)
        return sp, cls, e.kalshi_rec(sp, ser, cls, side, parts)

    def test_classes_and_rule(self):
        self.assertEqual(self.lab("KXNBAPTSPROT-26DEC20FXAFXB-FXAPLAYER1-15", "yes"),
                         ("nba", "prot_floor_yes", "ok"))
        self.assertEqual(self.lab("KXNBAPTSPROT-26DEC20FXAFXB-FXBPLAYER6-35", "no"),
                         ("nba", "prop_no_ceiling", "no_side_use_std_series"))
        self.assertEqual(self.lab("KXNBAPTS-26DEC20FXCFXD-FXCPLAYER2-10", "yes"),
                         ("nba", "std_prop_yes", "yes_prop_use_prot_twin"))
        self.assertEqual(self.lab("KXNBAREB-26DEC20FXCFXD-FXCPLAYER2-14", "no"),
                         ("nba", "prop_no_ceiling", "ok"))
        self.assertEqual(self.lab("KXNHLTOTAL-26DEC20FXGFXH-9", "no"), ("nhl", "game_line", "ok"))
        self.assertEqual(self.lab("KXNCAAMBSPREAD-26DEC20FXKFXL-FXK12", "no"),
                         ("ncaab", "game_line", "ncaab_rule"))
        self.assertEqual(self.lab("KXNBAGAME-26DEC20FXAFXB-FXA", "no"), ("nba", "game_line", "yes_only_event"))
        self.assertEqual(self.lab("KXNBAGAME-26DEC20FXAFXB-FXA", "yes"), ("nba", "game_line", "ok"))
        self.assertEqual(self.lab("KXNBAPTSPROT-SEASON-FXAPLAYER1-15", "yes")[2], "not_single_game")
        self.assertEqual(e.sport_of("KXEPLTOTAL"), "out")

    def test_stat_and_suffix(self):
        self.assertEqual(e.stat_of("KXNFLRECYDSPROT"), "RECYDS")
        self.assertEqual(e.stat_of("KXNFLRECPROT"), "REC")
        self.assertEqual(e.stat_of("KXNBAPTS"), "PTS")
        self.assertEqual(e.suffix_of("KXNCAAMBSPREAD"), "SPREAD")
        self.assertEqual(e.suffix_of("KXNCAAFSPREAD"), "SPREAD")

    def test_token_date(self):
        self.assertEqual(e.token_date("26DEC20FXAFXB"), "2026-12-20")
        self.assertIsNone(e.token_date("SEASON"))
        self.assertIsNone(e.token_date(None))

    def test_label_pool_row(self):
        # same numbers as a row of stage_a_pool_dec27.jsonl (three-part protected ticker)
        row = e.label_pool_row({"t": "KXNBA2DPROT-26DEC20FXAFXB-FXAPLAYER15", "sd": "yes", "a": 0.8, "b": 0.76,
                                "tip": "2026-12-21T01:10:00Z", "lt": "2026-12-20T21:52:08Z", "d": "2026-12-20"})
        self.assertAlmostEqual(row["m"], 0.78, places=12)
        self.assertEqual(row["w"], 0.04)
        self.assertEqual(row["lead"], 198)
        self.assertEqual((row["sp"], row["cls"], row["krec"]), ("nba", "prot_floor_yes", "ok"))
        self.assertEqual(row["pk"], "FXAPLAYER15")     # Stage A keeps the player key on 3-part props
        self.assertIsNone(row["rung"])
        self.assertEqual(row["bd"], "a80_85")
        self.assertTrue(row["elig"])
        self.assertIsNone(row["tier"])
        self.assertIsNone(e.label_pool_row({"t": "KXEPLTOTAL-26DEC20FXMFXN-2", "sd": "no", "a": 0.9, "b": 0.88}))
        self.assertIsNone(e.label_pool_row({"t": "KXNHLTOTAL-26DEC20FXGFXH-9", "sd": "no", "a": 0.9, "b": None}))


class StageH(unittest.TestCase):
    def snap(self, stamp, ask):
        return {"generated_pt": stamp, "legs": [
            {"ticker": "KXNBAREBPROT-26DEC20FXCFXD-FXCPLAYER2-4", "side": "yes", "side_ask": ask,
             "side_bid": ask - 0.02, "start_utc": "2026-12-21T01:10Z", "model_p": None}]}

    def test_pool_legs_clock_and_date(self):
        row = e.pool_legs(self.snap("2026-12-20T13:52:08.123456", 0.93))[0]
        self.assertEqual(row["lt"], "2026-12-20T21:52:08Z")        # Pacific standard time + 8 h
        self.assertEqual(row["tip"], "2026-12-21T01:10:00Z")
        self.assertEqual(row["d"], "2026-12-20")
        self.assertEqual(row["src"], "pool")

    def test_last_pregame_quote(self):
        rows = []
        for stamp, ask in (("2026-12-20T08:05:23", 0.91), ("2026-12-20T13:52:08", 0.93),
                           ("2026-12-20T17:30:00", 0.99)):          # the last one is after the start
            rows.extend(e.pool_legs(self.snap(stamp, ask)))
        out = e.last_pregame(rows)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["a"], 0.93)
        self.assertEqual(out[0]["n_snap"], 2)
        self.assertEqual(out[0]["lt0"], "2026-12-20T16:05:23Z")
        self.assertEqual(out[0]["a0"], 0.91)


class Fixtures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.table = e.read_json(os.path.join(TESTS, "fixture_table.json"))
        cls.pool = e.read_jsonl(os.path.join(TESTS, "fixture_pool.jsonl"))
        cls.tickets = e.read_jsonl(os.path.join(TESTS, "fixture_tickets_in.jsonl"))
        cls.expected = e.read_jsonl(os.path.join(TESTS, "fixture_tickets_expected.jsonl"))
        cls.expected_bare = e.read_jsonl(os.path.join(TESTS, "fixture_tickets_expected_notable.jsonl"))
        cls.got = {r["ticket"]: r for r in e.audit_tickets(cls.tickets, cls.table, cls.pool)}

    def test_parity_with_table_and_pool(self):
        self.assertEqual(len(self.expected), 8)
        for exp in self.expected:
            close(self, self.got[exp["ticket"]], exp, exp["ticket"])

    def test_parity_without_table_or_pool(self):
        self.assertEqual(len(self.expected_bare), 8)
        for ticket, exp in zip(self.tickets, self.expected_bare):
            close(self, e.full_audit(ticket), exp, exp["ticket"])

    def test_verdicts_and_warn_reasons(self):
        want = {
            "FX-I-1-CLEAN": ("PASS", []),
            "FX-I-2-NO-ON-PROT": ("WARN", ["no_on_prot"]),
            "FX-I-3-NESTED-CORRIDOR": ("WARN", ["same_game_legs", "cell_warn"]),
            "FX-I-4-NFL-PROT-YDS": ("WARN", ["nfl_prot_yds_under90"]),
            "FX-I-5-STD-YES-NCAAB": ("FAIL", []),
            "FX-I-6-SOCCER": ("FAIL", []),
            "FX-I-7-NULL-ASK": ("PASS", []),
            "FX-I-8-FILL-UNDER-FAIR": ("WARN", ["fill_under_60pct_of_fair"]),
        }
        for k, (verdict, warns) in want.items():
            self.assertEqual((self.got[k]["verdict"], self.got[k]["warn_reasons"]), (verdict, warns), k)

    def test_no_on_protected_is_a_warn_not_a_fail(self):
        r = self.got["FX-I-2-NO-ON-PROT"]
        self.assertEqual(r["rule"], {"status": "PASS", "n_fail": 0, "by_reason": {}, "n_no_on_prot": 1})
        self.assertEqual(r["legs"][0]["krec"], "no_side_use_std_series")
        self.assertEqual(r["legs"][0]["fl"], ["no_on_prot"])

    def test_nested_rungs_and_corridor(self):
        r = self.got["FX-I-3-NESTED-CORRIDOR"]
        # YES rungs mid 0.95 and 0.85, NO rungs mid 0.92 and 0.97 on one player-stat:
        # corridor probability = min(yes) + min(no) - 1 = 0.85 + 0.92 - 1 = 0.77
        self.assertEqual(r["by_sport"]["nba"]["p_allhit"], 0.77)
        self.assertAlmostEqual(r["value"]["p_all_collapsed"], 0.77 * 0.90, places=12)
        self.assertAlmostEqual(r["value"]["p_all_product"], 0.6485517, places=12)
        self.assertAlmostEqual(r["value"]["p_all_shadow"], 0.65268, places=12)   # (0.8052 + 0.92 - 1) * 0.90
        self.assertEqual(r["value"]["groups"], 2)
        sw = r["switch"]
        self.assertEqual((sw["multi_rung_groups"], sw["nested_redundant_legs"], sw["corridor_groups"]), (1, 3, 1))
        self.assertEqual(sw["tighter_while_safer_quoted"], 2)      # rung 10 is quoted in the pool and unused
        self.assertEqual(sw["pool_prot_rows"], 8)
        self.assertEqual(sw["depth_prot90_unused"], {"nba": 2, "nfl": 2})
        self.assertEqual([l["pc"] for l in r["legs"]], [0.9417, 0.8052, 0.92, 0.97, 0.9])
        self.assertEqual(r["independence"]["max_legs_per_game"], 4)

    def test_nfl_protected_yards_flag(self):
        r = self.got["FX-I-4-NFL-PROT-YDS"]
        self.assertEqual(r["legs"][0]["fl"], ["prot_under95", "nfl_prot_yds_under90", "cell_none"])
        self.assertEqual(r["legs"][1]["fl"], ["prot_under95", "cell_none"])       # receptions: not flagged
        self.assertEqual(r["prot"], {"n": 2, "under95": 2, "under90": 2, "nfl_under95": 2,
                                     "nfl_yds_under90": 1, "tier95": 0})
        self.assertEqual(r["legs"][0]["saf"], 1)

    def test_rule_and_scope_failures(self):
        r = self.got["FX-I-5-STD-YES-NCAAB"]
        self.assertEqual(r["rule"]["by_reason"], {"ncaab_rule": 1, "yes_prop_use_prot_twin": 1})
        s = self.got["FX-I-6-SOCCER"]
        self.assertEqual(s["scope"], {"status": "FAIL", "n_dropped": 1})
        self.assertEqual(s["rule"]["status"], "PASS")
        self.assertEqual(s["legs"][0]["krec"], "out_of_scope")
        self.assertEqual(s["value"]["groups"], 2)     # as run: the out-of-scope leg stays in the product

    def test_null_ask_leg_is_unpriced(self):
        r = self.got["FX-I-7-NULL-ASK"]
        self.assertEqual((r["n_legs"], r["n_priced"], r["price_basis"]), (2, 1, "ask"))
        self.assertIsNone(r["legs"][0]["m"])
        self.assertIsNone(r["legs"][0]["pc"])
        self.assertEqual(r["verdict"], "PASS")       # as run: no warn for an unpriced leg

    def test_fill_under_fair(self):
        r = self.got["FX-I-8-FILL-UNDER-FAIR"]
        self.assertEqual(r["value"]["net_multiple"], 400)
        self.assertEqual(r["value"]["fill_to_fair"], 0.45)
        self.assertEqual(r["value"]["value_ratio_mid"], 325.128)
        self.assertIs(r["value"]["under_target"], True)

    def test_false_flags_come_out_null(self):
        # as run: `$tk.under_target // null` turns false into null (16 of 23 Dec 27 tickets)
        t = dict(self.tickets[0], under_target=False, complete=False)
        r = e.full_audit(t)
        self.assertIsNone(r["value"]["under_target"])
        self.assertIsNone(r["complete"])

    def test_stake_is_always_zero(self):
        for r in self.got.values():
            self.assertEqual(r["stake_usd"], 0)
            self.assertEqual(r["schema"], "cla295.by_sport_full_audit.v1")


class StoredOutputParity(unittest.TestCase):
    """Parity with the outputs the jq programs wrote on 2026-12-27. Skipped when files are absent."""

    @need(here("tickets_dec27.jsonl"), here("placed_cell_table_2026-12-27.json"),
          here("stage_a_pool_dec27.jsonl"), here("full_audit_2026-12-27.jsonl"))
    def test_dec27_tickets(self):
        table = e.read_json(here("placed_cell_table_2026-12-27.json"))
        pool = e.read_jsonl(here("stage_a_pool_dec27.jsonl"))
        got = e.audit_tickets(e.read_jsonl(here("tickets_dec27.jsonl")), table, pool)
        exp = e.read_jsonl(here("full_audit_2026-12-27.jsonl"))
        self.assertEqual(len(exp), 23)
        self.assertEqual(len(got), 23)
        for g, x in zip(got, exp):
            close(self, g, x, x["ticket"])
        self.assertEqual(set(r["verdict"] for r in got), {"WARN"})

    @need(os.path.join(CLA263, "tickets_graded.jsonl"), here("full_audit_graded.jsonl"))
    def test_graded_tickets(self):
        got = e.audit_tickets(e.read_jsonl(os.path.join(CLA263, "tickets_graded.jsonl")))
        exp = e.read_jsonl(here("full_audit_graded.jsonl"))
        self.assertEqual(len(exp), 568)
        self.assertEqual(len(got), 568)
        for g, x in zip(got, exp):
            close(self, g, x, str(x["ticket"]))
        tally = {}
        for r in got:
            tally[r["verdict"]] = tally.get(r["verdict"], 0) + 1
        self.assertEqual(tally, {"FAIL": 377, "WARN": 127, "PASS": 64})

    @need(os.path.join(CLA263, "audit_tickets_graded.jsonl"), here("placed_cell_table_2026-12-27.json"))
    def test_placed_cell_table(self):
        got = e.placed_cell_table(e.read_jsonl(os.path.join(CLA263, "audit_tickets_graded.jsonl")), "2026-12-27")
        exp = e.read_json(here("placed_cell_table_2026-12-27.json"))
        close(self, got, exp, "table")
        self.assertEqual(got["max_leg_date"], "2026-12-26")
        self.assertEqual(got["n_train"], 8027)
        self.assertEqual(got["cell"]["nba|prot_floor_yes|yes"]["grade"], "B")
        self.assertEqual(got["cell"]["nba|prot_floor_yes|yes"]["z"], -2.8)

    @need(here("in_pool_dec27.jsonl"), here("stage_a_pool_dec27.jsonl"))
    def test_pool_labels(self):
        got = [r for r in (e.label_pool_row(x) for x in e.read_jsonl(here("in_pool_dec27.jsonl"))) if r is not None]
        exp = e.read_jsonl(here("stage_a_pool_dec27.jsonl"))
        self.assertEqual(len(exp), 733)
        self.assertEqual(len(got), 733)
        for g, x in zip(got, exp):
            close(self, g, x, x["t"])

    @need(os.path.join(CLA263, "audit_tickets_graded.jsonl"), here("wf_plc.jsonl"))
    def test_walk_forward_rows(self):
        got = e.walk_forward_placed(e.read_jsonl(os.path.join(CLA263, "audit_tickets_graded.jsonl")))
        exp = e.read_jsonl(here("wf_plc.jsonl"))
        self.assertEqual(sum(1 for r in exp if r["kind"] == "tab"), 36)
        self.assertEqual(sum(1 for r in exp if r["kind"] == "leg"), 7272)
        self.assertEqual(len(got), len(exp))
        for g, x in zip(got, exp):
            close(self, g, x, "%s|%s" % (x["kind"], x.get("t", x["d"])))
        self.assertLess(max(r["d"] for r in got), e.HOLDOUT_FIRST_DATE)

    @need(here("wf_plc.jsonl"), here("full_audit_graded.jsonl"), here("res_wf_tickets.json"))
    def test_ticket_forecasts(self):
        got = e.ticket_forecasts(e.read_jsonl(here("wf_plc.jsonl")), e.read_jsonl(here("full_audit_graded.jsonl")))
        exp = e.read_json(here("res_wf_tickets.json"))
        close(self, got, exp, "tickets")
        self.assertEqual(got["all"]["tickets"], 353)
        self.assertEqual(got["all"]["wins"], 5)


class Holdout(unittest.TestCase):
    def test_table_never_uses_holdout_dates(self):
        legs = [{"t": "KXNHLTOTAL-26DEC%02dFXGFXH-9" % day, "sd": "no", "sp": "nhl", "cls": "game_line",
                 "gk": "26DEC%02dFXGFXH" % day, "a": 0.9, "o": "hit"} for day in (24, 25, 26, 27, 28)]
        table = e.placed_cell_table([{"legs": legs}], "2026-12-30")
        self.assertEqual(table["max_leg_date"], "2026-12-26")
        self.assertEqual(table["n_train"], 3)
        early = e.placed_cell_table([{"legs": legs}], "2026-12-26")
        self.assertEqual(early["max_leg_date"], "2026-12-25")


if __name__ == "__main__":
    unittest.main()
