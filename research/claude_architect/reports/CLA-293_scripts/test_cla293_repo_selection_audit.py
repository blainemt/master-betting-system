"""unittest for cla293_repo_selection_audit.py.

NOT EXECUTED in the session that wrote it (python3 was refused). Expected
fixture outputs under tests/ are real jq outputs of the saved stage programs.
Run: python3 -I -m unittest <this file>
"""

import json
import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cla293_repo_selection_audit as M  # noqa: E402

FX = os.path.join(HERE, "tests")


def jl(name):
    with open(os.path.join(FX, name)) as f:
        return [json.loads(l) for l in f if l.strip()]


def js(name):
    with open(os.path.join(FX, name)) as f:
        return json.load(f)


def same(a, b, tol=1e-9):
    """Deep equality; numbers (int/float, not bool) compared to tol; dict keys order-free."""
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b or a == b and type(a) == type(b)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return math.isclose(a, b, rel_tol=0, abs_tol=tol)
    if isinstance(a, dict) and isinstance(b, dict):
        return sorted(a) == sorted(b) and all(same(a[k], b[k], tol) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y, tol) for x, y in zip(a, b))
    return a == b


class Parity(unittest.TestCase):
    def check(self, got, exp):
        self.assertTrue(same(got, exp), msg="\nGOT %s\nEXP %s" % (json.dumps(got)[:2000], json.dumps(exp)[:2000]))

    def test_s1_small(self):
        self.check(M.s1_wf_legs(jl("fx_s1_in.jsonl")), jl("fx_s1_expected.jsonl"))

    def test_s1_big(self):
        self.check(M.s1_wf_legs(jl("fx_s1_big_in.jsonl")), jl("fx_s1_big_expected.jsonl"))

    def test_s2(self):
        self.check(M.s2_audit_tracked(jl("fx_s1_big_expected.jsonl")), js("fx_s2_expected.json"))

    def test_s3_20_draws(self):
        got = M.s3_null_sim(jl("fx_s1_big_expected.jsonl"), draws=20, seed=203, raw=True)
        self.check(got, js("fx_s3_expected.json"))

    def test_s4(self):
        self.check(M.s4_dup_placed(jl("fx_s4_in.jsonl")), js("fx_s4_expected.json"))

    def test_s5(self):
        self.check(M.s5_shadow_writer(jl("fx_s1_big_expected.jsonl"), jl("fx_s5_in.jsonl")),
                   jl("fx_s5_expected.jsonl"))

    def test_s6(self):
        self.check(M.s6_wave_dup_replay(jl("fx_s4_in.jsonl")), js("fx_s6_expected.json"))

    def test_s7(self):
        self.check(M.wave_dup_audit(jl("fx_s4_in.jsonl")), jl("fx_s7_expected.jsonl"))


class Semantics(unittest.TestCase):
    def test_band_edges(self):
        self.assertEqual(M.band(0.90), "90.0-92.4")
        self.assertEqual(M.band(0.9249), "90.0-92.4")
        self.assertEqual(M.band(0.925), "92.5-94.9")
        self.assertEqual(M.band(0.95), "95.0-97.4")
        self.assertEqual(M.band(0.975), "97.5+")

    def test_jq_round(self):
        self.assertEqual(M.jround(2.5), 3)
        self.assertEqual(M.jround(-2.5), -3)
        self.assertEqual(M.jround(0.125 * 100), 13)
        self.assertEqual(M.jround(0.49999999999999994), 0)

    def test_lcg_seed_203(self):
        x, seq = 203, []
        for _ in range(3):
            x = M.lcg_next(x)
            seq.append(x)
        self.assertEqual(seq, [1351802798, 2969674549, 3501742864])  # from jq limit(4; recurse(nx))

    def test_max_by_last_on_tie(self):
        # jq: [{k:"a",v:2},{k:"b",v:2},{k:"c",v:1}] | max_by(.v) | .k == "b"
        self.assertEqual(M._last_max(["a", "b", "c"], {"a": 2, "b": 2, "c": 1}.get), "b")

    def test_add_empty_is_null(self):
        self.assertIsNone(M.jadd([]))

    def test_width_filter(self):
        rows = [{"d": "2026-12-01", "sp": "nba", "fam": "f", "sd": "no", "a": 0.93, "m": 0.905, "c": None, "y": 1, "g": "x"},
                {"d": "2026-12-01", "sp": "nba", "fam": "f", "sd": "no", "a": 0.93, "m": 0.90, "c": None, "y": 1, "g": "x"},
                {"d": "2026-12-01", "sp": "nba", "fam": "f", "sd": "no", "a": 0.899, "m": 0.895, "c": None, "y": 1, "g": "x"}]
        out = M.s1_wf_legs(rows)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["m"], 0.905)

    def test_player_key(self):
        self.assertEqual(M.player_key("KXNBAPTS-26NOV10DALSAC-DALLDONCIC77-30:no"),
                         "KXNBAPTS-26NOV10DALSAC-DALLDONCIC77")
        self.assertIsNone(M.player_key("KXNCAABTOTAL-26NOV11DUKEUNC-T180:no"))
        self.assertEqual(M.player_key("A-B-2.5:yes"), "A-B")


def _wave(n_tickets, n_with_x, slate="2026-12-20"):
    out = []
    for i in range(n_tickets):
        legs = [{"leg": "SOLO-%d-1:no" % i, "y": 1, "ask": 0.9, "cls": "NO_CEIL"}]
        if i < n_with_x:
            legs.append({"leg": "SHARED-X-1:no", "y": 1, "ask": 0.9, "cls": "NO_CEIL"})
        out.append({"ticket_id": "t%d" % i, "slate": slate, "stake_usd": 1.0, "legs": legs})
    return out


class WaveDup(unittest.TestCase):
    def flag(self, n, k):
        return M.wave_dup_audit(_wave(n, k))[0]["DUP_CONCENTRATION"]

    def test_share_exactly_half_flags(self):
        self.assertTrue(self.flag(4, 2))
        self.assertTrue(self.flag(100, 50))

    def test_share_049_does_not_flag(self):
        self.assertFalse(self.flag(100, 49))

    def test_three_tickets_never_flag(self):
        self.assertFalse(self.flag(3, 3))
        self.assertFalse(self.flag(3, 2))

    def test_top_leg_fields(self):
        r = M.wave_dup_audit(_wave(4, 3))[0]
        self.assertEqual(r["top_leg_id"], "SHARED-X-1:no")
        self.assertEqual(r["top_leg_nt"], 3)
        self.assertEqual(r["top_leg_stake_usd"], 3.0)
        self.assertEqual(r["p_wave_all_lose_given_top_miss"], 0.75)

    def test_exact_id_collapse(self):
        tickets = [{"ticket_id": "t%d" % i, "slate": "2026-12-20", "stake_usd": 1,
                    "legs": [{"leg": "L-1:no", "sport": "nba", "cls": "NO_CEIL", "ask": 0.92, "y": 0}]}
                   for i in range(3)]
        U = M.unique_legs(M.ticket_rows(tickets))
        self.assertEqual(len(U), 1)
        self.assertEqual(U[0]["nt"], 3)


def _cert_rows(n_dates, sel_hits_even=19, sel_hits_odd=20):
    rows = []
    for di in range(n_dates):
        d = "2026-%02d-%02d" % (1 + di // 28, 1 + di % 28)
        hs = sel_hits_even if di % 2 == 0 else sel_hits_odd
        for i in range(20):
            rows.append({"d": d, "m": 0.90, "y": 1 if i < hs else 0, "s": True})
        for i in range(20):
            rows.append({"d": d, "m": 0.90, "y": 1 if i < 18 else 0, "s": False})
    return rows


class Certificate(unittest.TestCase):
    def test_pass_hand_example(self):
        c = M.selection_audit("HAND", _cert_rows(30), "s", hindsight_gap_pp=3.0, null_p95_pp=2.68)
        self.assertEqual(c["diff"]["diff_pp"], 7.5)
        self.assertEqual(c["verdict"], "PASS", c)

    def test_fail_on_null(self):
        c = M.selection_audit("HAND", _cert_rows(30), "s", hindsight_gap_pp=2.0, null_p95_pp=2.68)
        self.assertEqual(c["failed"], ["hindsight_above_null_p95"])

    def test_fail_small_panel(self):
        c = M.selection_audit("HAND", _cert_rows(20), "s", hindsight_gap_pp=3.0, null_p95_pp=2.68)
        self.assertEqual(c["verdict"], "FAIL")
        self.assertIn("dates_ge_min", c["failed"])
        self.assertIn("unique_ge_min", c["failed"])

    def test_zero_se_fails_not_crashes(self):
        c = M.selection_audit("HAND", _cert_rows(30, 20, 20), "s", hindsight_gap_pp=3.0, null_p95_pp=2.68)
        self.assertIsNone(c["diff"]["z"])
        self.assertEqual(c["verdict"], "FAIL")


class Safety(unittest.TestCase):
    def test_no_network_or_db_imports(self):
        src = open(os.path.join(HERE, "cla293_repo_selection_audit.py")).read()
        for bad in ("import requests", "urllib", "sqlite3", "import socket", "subprocess", "http.client"):
            self.assertNotIn(bad, src)

    def test_shadow_rows_never_select(self):
        for r in jl("fx_s5_expected.jsonl"):
            self.assertTrue(r["shadow_only"])
            self.assertEqual(r["selection_effect"], "none")
            self.assertEqual(set(r["rule_cert"].values()), {"FAIL"})


if __name__ == "__main__":
    unittest.main()
