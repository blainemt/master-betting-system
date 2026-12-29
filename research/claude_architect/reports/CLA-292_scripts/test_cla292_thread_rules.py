"""Unit tests for cla292_thread_rules.py (stdlib unittest).

NOT EXECUTED: python3 is refused in the Claude Architect parallel runner. Goldens in tests/
were produced by the jq stage programs in this folder; these tests assert the Python port
reproduces them. Run with:  python3 -m unittest test_cla292_thread_rules  (from this folder).
"""
import json
import math
import os
import unittest

import cla292_thread_rules as M

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "tests")
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))


def jl(path):
    with open(path, encoding="utf-8") as fh:
        return [json.loads(x) for x in fh if x.strip()]


def assert_same(tc, got, exp, path="$"):
    if isinstance(exp, dict):
        tc.assertIsInstance(got, dict, path)
        tc.assertEqual(sorted(got.keys()), sorted(exp.keys()), path)
        for k in exp:
            assert_same(tc, got[k], exp[k], path + "." + k)
    elif isinstance(exp, list):
        tc.assertEqual(len(got), len(exp), path)
        for i, (g, e) in enumerate(zip(got, exp)):
            assert_same(tc, g, e, "%s[%d]" % (path, i))
    elif isinstance(exp, bool) or exp is None or isinstance(exp, str):
        tc.assertEqual(got, exp, path)
    elif isinstance(exp, (int, float)):
        tc.assertIsInstance(got, (int, float), path)
        tc.assertFalse(isinstance(got, bool), path)
        tc.assertTrue(abs(got - exp) <= 1e-9, "%s: %r != %r" % (path, got, exp))
    else:
        raise TypeError(path)


class GoldenParity(unittest.TestCase):
    def test_stage2_golden(self):
        inp = jl(os.path.join(T, "stage2_input.jsonl"))
        exp = jl(os.path.join(T, "stage2_golden.jsonl"))
        self.assertEqual(len(inp), 16)
        for r, e in zip(inp, exp):
            assert_same(self, M.annotate_leg(r), e)

    def test_stage2_panel_adapter(self):
        raw = jl(os.path.join(T, "fx_fl_rows.jsonl"))
        exp = jl(os.path.join(T, "stage2_golden.jsonl"))[: len(raw)]
        for r, e in zip(raw, exp):
            assert_same(self, M.annotate_leg(M.panel_adapter(r)), e)

    def test_stage3_golden(self):
        s2 = jl(os.path.join(T, "stage2_golden.jsonl"))
        exp = jl(os.path.join(T, "stage3_golden.jsonl"))
        got = [x for x in (M.clv_record(r) for r in s2) if x is not None]
        self.assertEqual(len(got), 11)  # the 5 synthetic rows carry no fa/fm and drop out
        for g, e in zip(got, exp):
            assert_same(self, g, e)

    def test_stage4_golden(self):
        got = M.evidence_gate(jl(os.path.join(T, "stage4_input.jsonl")))
        assert_same(self, got, jl(os.path.join(T, "stage4_golden.jsonl")))

    @unittest.skipUnless(os.path.exists(os.path.join(REPO, "research/discovery/reddit_alpha/posts.jsonl")),
                         "repo inputs not present")
    def test_stage1_golden_head(self):
        with open(os.path.join(HERE, "catalog_top120_snapshot.md"), encoding="utf-8") as fh:
            lines = fh.read().split("\n")
        labels = jl(os.path.join(REPO, "research/claude_architect/reports/CLA-202_scripts/labels.jsonl"))
        posts = jl(os.path.join(REPO, "research/discovery/reddit_alpha/posts.jsonl"))
        got = M.thread_ledger(lines, labels, posts)
        self.assertEqual(len(got), 120)
        assert_same(self, got[:10], jl(os.path.join(T, "stage1_golden_head.jsonl")))
        self.assertEqual(sum(1 for x in got if x["hard_excluded"]), 13)
        self.assertEqual(sum(1 for x in got if x["triage_send"]), 24)
        self.assertEqual(sum(1 for x in got if x["rank"] != x["rank_cla202"]), 14)


class HandExamples(unittest.TestCase):
    def test_band_edges(self):
        self.assertEqual(M.band(0.8499), "lt85")
        self.assertEqual(M.band(0.85), "85-89")
        self.assertEqual(M.band(0.90), "90-94")
        self.assertEqual(M.band(0.95), "95+")

    def test_move_bucket_edges(self):
        self.assertEqual(M.move_bucket(-3), "down3")
        self.assertEqual(M.move_bucket(-2.99), "down1")
        self.assertEqual(M.move_bucket(-1), "down1")
        self.assertEqual(M.move_bucket(-0.99), "flat")
        self.assertEqual(M.move_bucket(1), "up1")
        self.assertEqual(M.move_bucket(2.99), "up1")
        self.assertEqual(M.move_bucket(3), "up3")
        self.assertIsNone(M.move_bucket(None))

    def test_prot_haircut(self):
        self.assertEqual(M.prot_haircut(True, "yes", 0.84), 0.09)
        self.assertEqual(M.prot_haircut(True, "yes", 0.88), 0.04)
        self.assertEqual(M.prot_haircut(True, "yes", 0.92), 0.07)
        self.assertEqual(M.prot_haircut(True, "yes", 0.96), 0)
        self.assertEqual(M.prot_haircut(True, "no", 0.92), 0)
        self.assertEqual(M.prot_haircut(False, "yes", 0.92), 0)

    def test_agree_cell(self):
        self.assertEqual(M.agree_cell(0.90, 0.90), "both")
        self.assertEqual(M.agree_cell(0.95, 0.85), "model_only")
        self.assertEqual(M.agree_cell(0.85, 0.95), "mid_only")
        self.assertEqual(M.agree_cell(0.85, 0.85), "neither")
        self.assertEqual(M.agree_cell(None, 0.95), "unknown")

    def test_jround_half_away(self):
        self.assertEqual(M.jround(2.5), 3)
        self.assertEqual(M.jround(-2.5), -3)
        self.assertEqual(M.r2(-1.665), M.jround(-166.5) / 100)

    def test_prot_leg_annotation(self):
        o = M.annotate_leg({"l": "KXNBAPTSPROT-26DEC20AAABBB-AAAPLAYER1-20:yes", "sp": "nba", "d": "2026-12-20",
                            "g": "SYN1", "fam": "player_points", "sd": "yes", "a": 0.92, "b": 0.90, "c": 0.93, "y": 1})
        self.assertTrue(o["prot"])
        self.assertEqual(o["flags"], ["PROT_YES_UNDER_96"])
        self.assertEqual(o["kalshi_action"], "WARN")
        self.assertAlmostEqual(o["p_anchor"], 0.91)
        self.assertAlmostEqual(o["p_audit"], 0.84)
        self.assertEqual(o["tier"], "BELOW85")

    def test_non_prot_yes_prop_excluded(self):
        o = M.annotate_leg({"l": "KXNBAREB-26DEC20AAABBB-AAAPLAYER2-8:yes", "sp": "nba", "fam": "player_rebounds",
                            "sd": "yes", "a": 0.91, "b": 0.90, "c": 0.95, "y": 0})
        self.assertIn("YES_PROP_NOT_PROT", o["flags"])
        self.assertEqual(o["kalshi_action"], "EXCLUDE")

    def test_no_bid_ticker_only(self):
        o = M.annotate_leg({"tk": "KXNHLTOTAL-26DEC20CCCDDD-9", "sd": "no", "sp": "nhl", "fam": "total",
                            "a": 0.93, "b": None, "c": None, "y": 1})
        self.assertEqual(o["leg_key"], "KXNHLTOTAL-26DEC20CCCDDD-9:no")
        self.assertFalse(o["is_prop"])
        self.assertEqual(o["anchor_src"], "ASK_MINUS_HALFSPREAD")
        self.assertAlmostEqual(o["p_anchor"], 0.915)
        self.assertEqual(o["flags"], ["NO_BID"])

    def test_gate_not_estimable_and_binomial_floor(self):
        # Expected values from the jq gate run on tests/stage4_edge_input.jsonl
        got = {g["claim"]: g for g in M.evidence_gate(jl(os.path.join(T, "stage4_edge_input.jsonl")))}
        cx, cy = got["CX_all_hit"], got["CY_few_games"]
        self.assertEqual(cx["se_kind"], "binomial_floor")
        self.assertAlmostEqual(cx["se_pp"], 5.48)
        self.assertAlmostEqual(cx["z"], 1.83)
        self.assertIsNone(cx["n_required_t3"])
        self.assertIs(cx["halves_agree"], True)
        self.assertEqual(cx["verdict"], "NULL")
        self.assertEqual(cy["n_games"], 9)
        self.assertEqual(cy["verdict"], "NOT_ESTIMABLE")
        self.assertIsNone(cy["halves_agree"])
        self.assertEqual(cy["n_required_t3"], 17895)
        self.assertAlmostEqual(cy["se_pp"], 5.56)

    def test_cse_single_cluster_is_none(self):
        self.assertIsNone(M.cse([{"g": "a", "v": 1}, {"g": "a", "v": 0}], lambda r: r["g"], lambda r: r["v"]))

    def test_jq_sort_order(self):
        self.assertEqual(sorted([None, "b", 2, False, "a"], key=M.jq_key), [None, False, 2, "a", "b"])


if __name__ == "__main__":
    unittest.main()
