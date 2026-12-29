#!/usr/bin/env python3
"""Tests for leg_rules_nfl03.py (CLA-314).

NOT EXECUTED. python3 was refused in the runner that wrote this file (2026-12-27).
Expected values are the outputs of the jq stages that did run and are on disk in this
folder. A failure here is as likely to be a fault in the port or in a test as in the
rule; fix the Python, never the jq outputs.

  python3 -m pytest -q research/claude_architect/reports/CLA-314_scripts/test_leg_rules_nfl03.py
  python3 research/claude_architect/reports/CLA-314_scripts/test_leg_rules_nfl03.py
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import leg_rules_nfl03 as m  # noqa: E402

LEDGER = os.path.join(m.REPO, "research", "loss_autopsy", "legs_all.jsonl")
CORE = ["decision", "veto_codes", "review_codes", "tier", "q_vol", "margin", "p_book"]

T = {  # small lookup with the real 2023-2026 values
    "rec|0|g_10+": 0.955, "rec|0|f_8-10": 0.9222, "rec|0|d_6-7": 0.8717,
    "rec|1|g_10+": 0.8957, "recy|0|g_10+": 0.9455, "recy|0|f_8-10": 0.9189,
    "recy|0|a_3-4": 0.6081, "recy|1|c_5-6": 0.6551,
}


def leg(**kw):
    base = {"tk": "KXNFLRECPROT-26DEC27JACDAL-JACJMEYERS3-2", "gk": "26DEC27JACDAL",
            "pl": "Jakobi Meyers", "mk": "rec", "rung": 2.0, "side": "yes", "ask": 0.95,
            "bid": 0.92, "mid": 0.935, "start": "2026-12-28T01:20:00+00:00", "phase": "pregame",
            "sh": {"tm": "JAX", "opp": "DAL", "pos": "WR", "status": "OK", "vol4": 10,
                   "third": "cold", "prof": True, "qb": "Q", "ect": 8.1, "kick": "x"}}
    base.update(kw)
    return base


def path(name):
    return os.path.join(HERE, name)


class TestHelpers(unittest.TestCase):
    def test_round_half_away_from_zero(self):
        self.assertEqual([m.jq_round(x) for x in (0.5, 1.5, 2.5, -0.5, 2.4999)], [1, 2, 3, -1, 2])
        self.assertEqual(m.r4(0.955 - 0.93), 0.025)
        self.assertEqual(m.r4(0.6551 - 0.96), -0.3049)

    def test_vol_band_edges(self):
        self.assertEqual([m.vol_band(v) for v in (2.5, 3.99, 4, 6.5, 7.99, 8, 9.99, 10)],
                         ["a_3-4", "a_3-4", "b_4-5", "d_6-7", "e_7-8", "f_8-10", "f_8-10", "g_10+"])

    def test_rung_idx(self):
        self.assertEqual([m.rung_idx("rec", r) for r in (2, 3, 4, 5)], [0, 1, 2, None])
        self.assertEqual([m.rung_idx("recy", r) for r in (10, 15, 20, 25, 30, 40, 50)],
                         [0, 0, 1, 1, 2, 2, None])
        self.assertEqual(m.rung_idx("rec", None), 0)  # jq: null sorts below numbers

    def test_jq_add(self):
        self.assertIsNone(m.jq_add([]))
        self.assertEqual(m.jq_add([None, 2, 3]), 5)


class TestLegRuleUnit(unittest.TestCase):
    def test_include(self):
        r = m.leg_rule(leg(), T)
        self.assertEqual((r["decision"], r["tier"], r["veto_codes"]), ("INCLUDE", "ANCHOR", []))
        self.assertEqual(r["review_codes"], ["FLOOR_QB_UNCONFIRMED"])
        self.assertEqual((r["q_vol"], r["margin"], r["p_book"]), (0.955, 0.005, 0.935))
        self.assertEqual(r["exp_catchable_tgts"], 8.0689)
        self.assertFalse(r["promoted"])

    def test_review_wide_quote_is_the_dec27_meyers_row(self):
        r = m.leg_rule(leg(ask=0.93, bid=0.87, mid=0.9), T)
        self.assertEqual(r["decision"], "REVIEW")
        self.assertEqual(r["review_codes"], ["WIDE_QUOTE", "FLOOR_QB_UNCONFIRMED"])
        self.assertEqual((r["margin"], r["p_book"]), (0.025, 0.9))

    def test_five_cent_quote_is_not_wide(self):
        self.assertEqual(m.leg_rule(leg(ask=0.95, bid=0.90, mid=0.925), T)["decision"], "INCLUDE")

    def test_no_player_ceiling(self):
        r = m.leg_rule(leg(side="no"), T)
        self.assertEqual((r["decision"], r["veto_codes"]), ("VETO", ["NO_PLAYER_CEILING"]))

    def test_yes_not_prot(self):
        r = m.leg_rule(leg(tk="KXNFLREC-26DEC27JACDAL-JACJMEYERS3-2"), T)
        self.assertEqual((r["decision"], r["veto_codes"]), ("VETO", ["YES_NOT_PROT"]))

    def test_not_pregame(self):
        self.assertEqual(m.leg_rule(leg(phase="live"), T)["veto_codes"], ["NOT_PREGAME"])

    def test_out_of_scope_passes_through(self):
        r = m.leg_rule(leg(sh=None), T)
        self.assertEqual((r["decision"], r["veto_codes"], r["review_codes"]),
                         ("PASS_THROUGH", ["OUT_OF_SCOPE"], []))
        self.assertEqual((r["team"], r["q_vol"], r["tier"], r["p_book"]), (None, None, None, None))

    def test_out_of_scope_masks_other_vetoes(self):
        # Pinned behaviour of the jq precedence, listed as a defect in the README.
        r = m.leg_rule(leg(sh=None, side="no"), T)
        self.assertEqual(r["decision"], "PASS_THROUGH")
        self.assertEqual(r["veto_codes"], ["NO_PLAYER_CEILING", "OUT_OF_SCOPE"])

    def test_low_volume(self):
        sh = dict(leg()["sh"], status="LOW_VOLUME", vol4=2.5)
        r = m.leg_rule(leg(mk="recy", rung=10.0, sh=sh), T)
        self.assertEqual(r["veto_codes"], ["LOW_VOLUME", "VOLUME_BELOW_RUNG"])
        self.assertEqual(r["q_vol"], 0.6081)

    def test_empty_book(self):
        self.assertEqual(m.leg_rule(leg(bid=0.25), T)["veto_codes"], ["EMPTY_BOOK"])
        r = m.leg_rule(leg(bid=None, mid=0.95), T)
        self.assertEqual((r["veto_codes"], r["review_codes"]), (["EMPTY_BOOK"], ["FLOOR_QB_UNCONFIRMED"]))

    def test_not_a_floor_rung(self):
        r = m.leg_rule(leg(rung=5.0), T)
        self.assertEqual((r["veto_codes"], r["q_vol"], r["tier"]), (["NOT_A_FLOOR_RUNG"], None, None))

    def test_volume_below_rung(self):
        sh = dict(leg()["sh"], vol4=6.5)
        r = m.leg_rule(leg(sh=sh), T)
        self.assertEqual((r["veto_codes"], r["tier"], r["q_vol"]), (["VOLUME_BELOW_RUNG"], "NONE", 0.8717))
        self.assertEqual(r["margin"], -0.0783)

    def test_ask_above_base_rate(self):
        sh = dict(leg()["sh"], vol4=9)
        r = m.leg_rule(leg(sh=sh), T)  # q 0.9222 vs ask 0.95
        self.assertEqual((r["veto_codes"], r["tier"]), (["ASK_ABOVE_BASE_RATE"], "SUPPORT"))
        ok = m.leg_rule(leg(sh=sh, ask=0.93, bid=0.90, mid=0.915), T)  # margin -0.0078
        self.assertEqual((ok["decision"], ok["tier"]), ("INCLUDE", "SUPPORT"))

    def test_false_note_follows_compat_switch(self):
        sh = dict(leg()["sh"], prof=False)
        old = m.JQ_ALT_COMPAT
        try:
            m.JQ_ALT_COMPAT = True
            self.assertIsNone(m.leg_rule(leg(sh=sh), T)["notes"]["profile_cold_catch"])
            m.JQ_ALT_COMPAT = False
            self.assertIs(m.leg_rule(leg(sh=sh), T)["notes"]["profile_cold_catch"], False)
        finally:
            m.JQ_ALT_COMPAT = old


class TestLegRulesGolden(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.T = m.load_lookup(path("volume_lookup.json"))
        cls.pool = m.load_jsonl(path("pool_0805_join.jsonl"))
        cls.want = m.load_jsonl(path("shadow_legrules_dec27_0805.jsonl"))

    def test_row_for_row_core_fields(self):
        got = m.stage_legs(self.T, self.pool)
        self.assertEqual(len(got), 99)
        self.assertEqual(len(self.want), 99)
        for g, w in zip(got, self.want):
            self.assertEqual(g["ticker"], w["ticker"])
            for k in CORE:
                self.assertEqual(g[k], w[k], "%s %s" % (g["ticker"], k))

    def test_decision_counts(self):
        counts = {}
        for g in m.stage_legs(self.T, self.pool):
            counts[g["decision"]] = counts.get(g["decision"], 0) + 1
        self.assertEqual(counts, {"PASS_THROUGH": 8, "REVIEW": 1, "VETO": 90})

    def test_veto_code_counts(self):
        codes = {}
        for g in m.stage_legs(self.T, self.pool):
            for c in g["veto_codes"]:
                codes[c] = codes.get(c, 0) + 1
        self.assertEqual(codes, {"LOW_VOLUME": 2, "OUT_OF_SCOPE": 8, "VOLUME_BELOW_RUNG": 90})

    def test_only_survivor(self):
        keep = [g for g in m.stage_legs(self.T, self.pool) if g["decision"] in ("INCLUDE", "REVIEW")]
        self.assertEqual([(g["player"], g["market"], g["rung"], g["ask"], g["bid"], g["q_vol"],
                           g["margin"], g["p_book"], g["tier"], g["decision"]) for g in keep],
                         [("Jakobi Meyers", "rec", 2.0, 0.93, 0.87, 0.955, 0.025, 0.9, "ANCHOR", "REVIEW")])

    def test_full_rows_as_run_and_fixed(self):
        old = m.JQ_ALT_COMPAT
        try:
            m.JQ_ALT_COMPAT = True
            self.assertEqual(m.stage_legs(self.T, self.pool), self.want)
            m.JQ_ALT_COMPAT = False
            fixed = m.load_jsonl(path("shadow_legrules_dec27_0805_fixed.jsonl"))
            self.assertEqual(m.stage_legs(self.T, self.pool), fixed)
        finally:
            m.JQ_ALT_COMPAT = old


def row(pid, p2, tier="ANCHOR", g="G1", tm="AAA", mk="rec", y=1, wk=1):
    return {"pid": pid, "p2": p2, "tier": tier, "g": g, "tm": tm, "mk": mk, "y": y, "wk": wk,
            "nm": pid, "vol4": 10, "q": 0.95}


class TestAssembleUnit(unittest.TestCase):
    def test_last_max_wins_a_tie_inside_a_player(self):
        c = m.candidates([row("a", 0.97, mk="recy"), row("a", 0.97, mk="rec")])
        self.assertEqual([x["mk"] for x in c], ["rec"])

    def test_order_anchor_first_then_rating_then_player_id(self):
        c = m.candidates([row("c", 0.99, tier="SUPPORT"), row("b", 0.97), row("a", 0.97), row("d", 0.98)])
        self.assertEqual([x["pid"] for x in c], ["d", "a", "b", "c"])

    def test_player_once_per_wave_and_offense_caps(self):
        c = m.candidates([row("a", 0.99), row("b", 0.98), row("c", 0.97),
                          row("d", 0.965, tm="BBB"), row("e", 0.961, g="G2", tm="CCC")])
        tk = m.assemble(c)
        picks = [[l["pid"] for l in t["legs"]] for t in tk]
        # a -> 1000x, b -> 500x (second and last AAA slot of the wave), c is shut out,
        # 250x takes d and e, 100x has nobody left.
        self.assertEqual(picks, [["a"], ["b"], ["d", "e"], []])

    def test_one_leg_per_offense_inside_a_ticket(self):
        ladder = [{"m": 250, "n": 2, "tier": "ANCHOR", "p2": 0.96}]
        c = m.candidates([row("a", 0.99), row("b", 0.98), row("c", 0.97, tm="BBB")])
        self.assertEqual([l["pid"] for l in m.assemble(c, ladder)[0]["legs"]], ["a", "c"])

    def test_gates(self):
        c = m.candidates([row("a", 0.95), row("b", 0.94, tier="SUPPORT", tm="BBB")])
        tk = m.assemble(c)
        self.assertEqual([[l["pid"] for l in t["legs"]] for t in tk], [[], [], [], ["a", "b"]])


class TestAssembleGolden(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.got = m.stage_assemble(m.load_jsonl(path("wf_floor_tiers.jsonl")))
        with open(path("assembly_replay.json")) as fh:
            cls.want = json.load(fh)

    def test_caps_summary(self):
        self.assertEqual(self.got["caps"], self.want["caps"])

    def test_no_caps_summary(self):
        self.assertEqual(self.got["no_caps"], self.want["no_caps"])

    def test_week_202615_example(self):
        self.assertEqual(self.got["example_202615"], self.want["example_202615"])

    def test_headline_numbers(self):
        by = {x["m"]: x for x in self.got["caps"]["by_ladder"]}
        self.assertEqual((by[1000]["legs"], by[1000]["hit"]), (68, 0.9853))
        self.assertEqual((by[250]["legs"], by[250]["hit"], by[250]["block_all_hit"]), (113, 0.9469, 0.9016))
        self.assertEqual(self.got["caps"]["wave"],
                         {"legs": 385, "distinct_players": 385, "tickets_hurt_dist": [[0, 58], [1, 10], [2, 2]]})
        self.assertEqual(self.got["no_caps"]["wave"]["tickets_hurt_dist"], [[0, 66], [2, 3], [4, 1]])


class TestTickerParse(unittest.TestCase):
    def test_team_keys_seen_in_the_ledger(self):
        cases = {
            "KXNFLRECPROT-26DEC21NEKC-KCJDOWNS2-2": ("26DEC21NEKC", "KC", "KCJDOWNS2", True),
            "KXNFLRECYDS-26DEC25LARSEA-LARKMUMPFIELD4-40": ("26DEC25LARSEA", "LAR", "LARKMUMPFIELD4", False),
            "KXNFLREC-26DEC17SFLAC-SFGKITTLE85-3": ("26DEC17SFLAC", "SF", "SFGKITTLE85", False),
            "KXNFLRECYDSPROT-26DEC25BUFDEN-DENJWADDLE17-25": ("26DEC25BUFDEN", "DEN", "DENJWADDLE17", True),
            "KXNFLRECYDS-26DEC14PITJAC-JACBSTRANGE85-10": ("26DEC14PITJAC", "JAC", "JACBSTRANGE85", False),
        }
        for tk, want in cases.items():
            p = m.parse_ticker(tk)
            self.assertEqual((p["gm"], p["tm"], p["pl"], p["prot"]), want, tk)

    def test_latent_two_letter_team_fault_is_pinned(self):
        # A New England player whose initial is K in a NE-KC game reads as team "NEK".
        self.assertEqual(m.parse_ticker("KXNFLREC-26DEC21NEKC-NEKBOUTTE9-3")["tm"], "NEK")


@unittest.skipUnless(os.path.exists(LEDGER), "loss-autopsy ledger not on disk")
class TestLintGolden(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.got = m.stage_lint(m.load_jsonl(LEDGER, contains="NFLREC"))
        with open(path("ticket_lint.json")) as fh:
            cls.want = json.load(fh)

    def test_lint_counts(self):
        self.assertEqual(self.got["lint_counts"],
                         {"E1_same_player": 21, "E2_same_offense_yes": 15, "V1_yes_not_prot": 10,
                          "V2_no_ceiling": 24, "clean": 5})
        self.assertEqual(self.got["lint_counts"], self.want["lint_counts"])

    def test_ticket_totals(self):
        self.assertEqual((self.got["tickets"], self.got["won"], self.got["pnl_total"]), (34, 3, 435.27))

    def test_dec21_block(self):
        self.assertEqual((self.got["kc"]["tickets"], self.got["kc"]["pnl"],
                          self.got["kc"]["only_kc_rec_miss"]), (11, -17.18, 0))
        self.assertEqual(self.got["kc"], self.want["kc"])

    def test_whole_object(self):
        self.assertEqual(self.got, self.want)


class TestLintUnit(unittest.TestCase):
    def test_flags(self):
        def r(tk, side, result="hit"):
            return {"combo": "c1", "ticker": tk, "side": side, "result": result, "tag": "t",
                    "date": "d", "ticket_won": False, "ticket_pnl": -1.5, "ticket_n_legs": 9,
                    "ticket_n_missed": 1}
        t = m.lint_ticket([r("KXNFLRECPROT-26DEC21NEKC-KCJDOWNS2-2", "yes", "miss"),
                           r("KXNFLRECYDSPROT-26DEC21NEKC-KCJDOWNS2-15", "yes", "miss"),
                           r("KXNFLREC-26DEC21NEKC-KCTKELCE87-2", "yes"),
                           r("KXNFLRECYDS-26DEC21NEKC-NEHHENRY85-60", "no")])
        self.assertEqual(t["lint"], {"E1_same_player": True, "E2_same_offense_yes": True,
                                     "V1_yes_not_prot": True, "V2_no_ceiling": True})
        self.assertEqual((t["rec_legs"], t["rec_miss"], t["kc_yes_miss"]), (4, 2, 2))
        clean = m.lint_ticket([r("KXNFLRECPROT-26DEC21NEKC-KCTKELCE87-2", "yes")])
        self.assertFalse(any(clean["lint"].values()))


if __name__ == "__main__":
    unittest.main()
