#!/usr/bin/env python3
"""Tests for by_sport_engine.py. NEVER EXECUTED (python3 was refused in both authoring sessions).

Expected values were produced by the jq stage programs on 2026-12-27. Run from this folder:
    python3 -m unittest test_by_sport_engine.py
The fixture tests need only the tests/ folder. The parity tests read extracts from this folder
and from sibling report folders and skip when a file is missing.
"""
import json
import os
import unittest

import by_sport_engine as e

HERE = os.path.dirname(os.path.abspath(__file__))
REPORTS = os.path.dirname(HERE)
FLOATS = ("m", "w")


def load(*parts):
    return e.read_jsonl(os.path.join(*parts))


def load_json(*parts):
    with open(os.path.join(*parts)) as fh:
        return json.load(fh)


class StageAFixture(unittest.TestCase):
    """Stage A against the rows jq produced for the hand-built legs."""

    def check(self, name_in, name_expected, n_rows):
        want = {r["t"] + "|" + r["sd"]: r for r in load(HERE, "tests", name_expected)}
        got = [x for x in (e.normalise(r) for r in load(HERE, "tests", name_in)) if x]
        self.assertEqual(len(got), n_rows)
        self.assertEqual(len(want), n_rows)
        for g in got:
            w = want[g["t"] + "|" + g["sd"]]
            self.assertEqual(set(g), set(w), g["t"])
            for k in w:
                if k in FLOATS:
                    self.assertAlmostEqual(g[k], w[k], places=9, msg=(g["t"], k))
                else:
                    self.assertEqual(g[k], w[k], (g["t"], k))
        return {x["t"] + "|" + x["sd"]: x for x in got}

    def test_original_legs(self):
        got = self.check("fixture_legs_in.jsonl", "fixture_stage_a_expected.jsonl", 15)
        self.assertEqual(got["KXNCAAMBSPREAD-26DEC27DUKEUNC-DUKE12|no"]["krec"], "ncaab_rule")
        self.assertEqual(got["KXNBAGAME-26DEC27BOSNYK-BOS|no"]["krec"], "yes_only_event")
        self.assertEqual(got["KXNBAPTS-26DEC27BOSNYK-NYKJBRUNSON11-20|yes"]["krec"], "yes_prop_use_prot_twin")
        self.assertEqual(got["KXNHLPTS-26DEC27TORMTL-TORAMATTHEWS34-1|yes"]["krec"], "yes_prop_no_prot_series")
        self.assertEqual(got["KXNBAPTSPROT-26DEC27BOSNYK-NYKJBRUNSON11-20|yes"]["krec"], "ok")

    def test_rule_cases(self):
        got = self.check("fixture_rule_cases_in.jsonl", "fixture_rule_cases_expected.jsonl", 22)
        # player markets the first-run regex called game lines
        self.assertEqual(got["KXNFL1HTD-26DEC27DALWAS-DALCLAMB88|yes"]["krec"], "yes_prop_no_prot_series")
        self.assertEqual(got["KXNHLFIRSTGOAL-26DEC27TORMTL-TORAMATTHEWS34|yes"]["cls"], "std_prop_yes")
        self.assertEqual(got["KXNHLFIRSTGOAL-26DEC27TORMTL-MTLJDOE99|no"]["pk"], "MTLJDOE99")
        # game-level series the first-run regex called player props
        self.assertEqual(got["KXNFLOT-26DEC27DALWAS|no"]["cls"], "game_line")
        # season futures, NO side of a protected series, displayed size under 5
        self.assertEqual(got["KXNCAAFSF-26-OSU|yes"]["krec"], "not_single_game")
        self.assertEqual(got["KXNBAPTSPROT-26DEC27BOSNYK-NYKJBRUNSON11-35|no"]["krec"], "no_side_use_std_series")
        self.assertFalse(got["KXNBAREB-26DEC27BOSNYK-BOSDWHITE9-8|no"]["elig"])
        self.assertTrue(got["KXNBAREB-26DEC27BOSNYK-BOSDWHITE9-9|no"]["elig"])

    def test_no_standard_yes_player_prop_is_ever_rec_ok(self):
        for name in ("fixture_legs_in.jsonl", "fixture_rule_cases_in.jsonl"):
            for x in (e.normalise(r) for r in load(HERE, "tests", name)):
                if x and x["cls"] == "std_prop_yes":
                    self.assertNotEqual(x["krec"], "ok", x["t"])

    def test_other_sports_are_dropped(self):
        for t in ("KXEPLTOTAL-26DEC27ARSCHE-5", "KXNCAAWBGAME-26DEC27UCONNSC-UCONN",
                  "KXATPMATCH-26DEC27AAABBB-AAA", "KXUFCFIGHT-26DEC27AAABBB-AAA"):
            self.assertIsNone(e.normalise({"t": t, "sd": "yes", "a": 0.9, "b": 0.88}))

    def test_universe_table(self):
        rows = (load(HERE, "tests", "fixture_stage_a_expected.jsonl")
                + load(HERE, "tests", "fixture_rule_cases_expected.jsonl"))
        got = e.universe_table(rows, "2026-12-27")
        self.assertEqual(got, load_json(HERE, "tests", "fixture_universe_expected.json"))
        nba = {s["sport"]: s for s in got["sports"]}["nba"]
        # 12 sides; the two NO sides on YES-only events are left out of the booster counts
        self.assertEqual((nba["sides_quoted"], nba["d80"], nba["d90"], nba["d95"]), (12, 7, 6, 4))
        self.assertEqual((nba["krec80"], nba["krec90"], nba["players_no90"]), (5, 4, 1))
        self.assertEqual(nba["by_krec"]["yes_only_event"], 2)


class Numerics(unittest.TestCase):
    def test_fit_shift(self):
        mids = [0.9, 0.92, 0.95, 0.85, 0.88, 0.97, 0.91, 0.83]
        ys = [1, 1, 1, 0, 1, 1, 0, 1]
        d = e.fit_shift([{"m": m, "y": y} for m, y in zip(mids, ys)])
        self.assertAlmostEqual(d, -1.1525138179934502, places=9)
        self.assertAlmostEqual(e.sigmoid(e.logit(0.9) + d), 0.7397579270375064, places=9)

    def test_prot_haircut_and_min_rule(self):
        leg = e.normalise({"t": "KXNBAREBPROT-26DEC27BOSNYK-NYKKTOWNS32-8", "sd": "yes", "a": 0.93, "b": 0.89})
        self.assertIsNone(leg["d"])                          # no tip and no date: null, as in jq
        row = e.shadow_row(leg, e.asof_table([], "2026-12-27"), "2026-12-27T16:45:00Z")
        self.assertEqual(row["p_class"], 0.8976)
        self.assertEqual(row["p_leg_shadow"], 0.8976)        # never above the mid
        self.assertFalse(row["prot_tier90_ok"])              # ask under 0.95
        self.assertEqual(row["stake_usd"], 0.00)
        self.assertEqual(row["evidence_grade"], "none")
        self.assertEqual(row["game_key"], "26DEC27BOSNYK")

    def test_dabble_guard(self):
        self.assertTrue(e.dabble_slip_ok(list(range(16))))
        self.assertFalse(e.dabble_slip_ok(list(range(15))))
        self.assertFalse(e.dabble_slip_ok(list(range(17))))

    def test_slate_plans_one_per_game(self):
        rows = [{"ticker": "T%d" % i, "side": "no", "sport": "nba" if i % 2 else "nhl",
                 "game_id": "G%02d" % (i // 2), "player_key": "P%d" % i, "leg_class": "prop_no_ceiling",
                 "p_mid": 0.90 + 0.005 * (i % 7), "p_leg_shadow": 0.90, "ask": 0.95,
                 "kalshi_rec_ok": i != 3} for i in range(24)]
        out = e.slate_plans(rows, "2026-12-27")
        top, rr = out["plans"]
        self.assertEqual(out["pool_legs"], 23)
        self.assertEqual((top["n_legs"], top["games"]), (8, 8))
        self.assertEqual(top["stake_usd"], 0.00)
        self.assertNotIn("T3", [x["ticker"] for x in top["legs"]])
        self.assertEqual((rr["n_legs"], rr["games"]), (8, 8))
        self.assertEqual(rr["sports"], {"nba": 4, "nhl": 4})


class AuditFixture(unittest.TestCase):
    """Stage G against the rows jq produced for seven hand-built tickets."""

    def setUp(self):
        self.tickets = load(HERE, "tests", "fixture_tickets_in.jsonl")
        self.want = {r["ticket"]: r for r in load(HERE, "tests", "fixture_tickets_expected.jsonl")}

    def test_rows_match_jq(self):
        self.assertEqual(len(self.tickets), 7)
        for t in self.tickets:
            self.assertEqual(e.prebet_audit(t), self.want[t["ticket"]], t["ticket"])

    def test_verdicts(self):
        got = {t["ticket"]: e.prebet_audit(t) for t in self.tickets}
        self.assertEqual(got["FX-K-PASS"]["verdict"], "PASS")
        self.assertEqual(got["FX-K-RULEFAIL"]["rule"]["n_fail"], 7)
        self.assertEqual(got["FX-K-RULEFAIL"]["rule"]["by_reason"]["no_side_use_std_series"], 1)
        self.assertEqual(got["FX-K-SCOPE"]["scope"]["n_dropped"], 2)      # soccer and women's basketball
        self.assertEqual(got["FX-K-SAMEGAME"]["verdict"], "WARN")
        self.assertEqual(got["FX-K-SAMEGAME"]["independence"]["same_game_extra_legs"], 2)
        self.assertEqual(got["FX-D-16"]["verdict"], "PASS")               # NCAAB is allowed on Dabble
        self.assertEqual(got["FX-D-15"]["dabble_len"], "FAIL")            # slips are exactly 16 legs
        self.assertEqual(got["FX-D-SOCCER"]["verdict"], "FAIL")
        for row in got.values():
            self.assertEqual(row["stake_usd"], 0.00)


class ParityWithJq(unittest.TestCase):
    """Golden values from the executed jq stages on the real extracts."""

    @classmethod
    def setUpClass(cls):
        need = [(HERE, "resid_panel.jsonl"), (HERE, "stage_a_dec27.jsonl"), (HERE, "in_trk_dec27.jsonl"),
                (HERE, "shadow_by_sport_2026-12-27.jsonl"), (HERE, "sport_class_table_2026-12-27.json"),
                (HERE, "universe_by_sport_2026-12-27.jsonl"), (HERE, "postmortem_by_sport_2026-12-26.json"),
                (HERE, "slate_plan_2026-12-27.json"),
                (REPORTS, "CLA-116_scripts", "panel_trk.jsonl"), (REPORTS, "CLA-173_scripts", "dec26.jsonl")]
        if not all(os.path.exists(os.path.join(*p)) for p in need):
            raise unittest.SkipTest("extracts not on disk")
        # same order as the jq call: tracked panel, residual panel, Dec 26 tracker slice, Dec 27 legs
        cls.rows = e.training_rows(load(REPORTS, "CLA-116_scripts", "panel_trk.jsonl")
                                   + load(HERE, "resid_panel.jsonl")
                                   + load(REPORTS, "CLA-173_scripts", "dec26.jsonl")
                                   + load(HERE, "stage_a_dec27.jsonl"))
        cls.table = e.asof_table(cls.rows, "2026-12-27")
        cls.jq_table = load_json(HERE, "sport_class_table_2026-12-27.json")

    def test_stage_a_on_dec27(self):
        want = {r["t"] + "|" + r["sd"]: r for r in load(HERE, "stage_a_dec27.jsonl")}
        got = [x for x in (e.normalise(r) for r in load(HERE, "in_trk_dec27.jsonl")) if x]
        self.assertEqual(len(got), 1295)
        self.assertEqual(sum(x["elig"] for x in got), 853)
        for g in got:
            for k in ("sp", "ser", "cls", "krec", "elig", "bd", "tier", "rung", "pk", "gk", "lead", "d"):
                self.assertEqual(g[k], want[g["t"] + "|" + g["sd"]][k], (g["t"], k))

    def test_stage_a_labels_on_residual_panel(self):
        rows = load(HERE, "resid_panel.jsonl")
        self.assertEqual(len(rows), 11036)
        for r in rows:                              # v2 labels equal the stored first-run labels
            g = e.normalise(r)
            for k in ("sp", "cls", "krec", "elig", "bd", "tier", "rung", "pk", "gk"):
                self.assertEqual(g[k], r[k], (r["t"], k))

    def test_universe_dec27(self):
        got = e.universe_table(load(HERE, "stage_a_dec27.jsonl"), "2026-12-27")
        self.assertEqual(got, load(HERE, "universe_by_sport_2026-12-27.jsonl")[0])

    def test_asof_table(self):
        self.assertEqual(self.table["n_train"], 18845)
        self.assertEqual(self.table["dates_train"], 22)
        self.assertEqual(e.r4(self.table["d_pool"]), 0.0128)
        for key, want in self.jq_table["cell"].items():
            got = self.table["cell"][key]
            self.assertEqual((got["n"], got["D"], got["G"]), (want["n"], want["D"], want["G"]), key)
            for k in ("hit", "mid", "ask", "gap", "se"):
                self.assertEqual(e.r4(got[k]), want[k], (key, k))
            self.assertEqual(e.r4(got["dl"]), want["shift"], key)
        self.assertEqual(e.r4(self.table["sport"]["nhl"]["dl"]), 0.1976)

    def test_shadow_rows(self):
        want = {r["ticker"] + "|" + r["side"]: r for r in load(HERE, "shadow_by_sport_2026-12-27.jsonl")}
        legs = [r for r in self.rows if r["d"] == "2026-12-27"]
        self.assertEqual(len(legs), 853)
        ok = 0
        for leg in legs:
            got = e.shadow_row(leg, self.table, "2026-12-27T16:45:00Z")
            w = want[got["ticker"] + "|" + got["side"]]
            self.assertEqual(set(got), set(w), got["ticker"])
            for k in w:
                self.assertEqual(got[k], w[k], (got["ticker"], k))
            ok += got["kalshi_rec_ok"]
        self.assertEqual(ok, 571)

    def test_postmortem_dec26(self):
        pm = e.postmortem(self.rows, "2026-12-26")
        self.assertEqual((pm["legs"], pm["misses"], pm["hit"]), (1043, 110, 0.8945))
        self.assertEqual(pm, load_json(HERE, "postmortem_by_sport_2026-12-26.json"))

    def test_slate_plans_dec27(self):
        got = e.slate_plans(load(HERE, "shadow_by_sport_2026-12-27.jsonl"), "2026-12-27")
        self.assertEqual(got, load_json(HERE, "slate_plan_2026-12-27.json"))

    def test_audit_on_graded_tickets(self):
        tickets_path = os.path.join(HERE, "tickets_graded.jsonl")
        if not os.path.exists(tickets_path):
            self.skipTest("ticket extract not on disk")
        want = {r["ticket"]: r for r in load(HERE, "audit_tickets_graded.jsonl")}
        tickets = load(HERE, "tickets_graded.jsonl")
        self.assertEqual(len(tickets), 568)
        fails = 0
        for t in tickets:
            got = e.prebet_audit(t)
            self.assertEqual(got, want[t["ticket"]], t["ticket"])
            fails += got["verdict"] == "FAIL"
        self.assertEqual(fails, 377)


if __name__ == "__main__":
    unittest.main()
