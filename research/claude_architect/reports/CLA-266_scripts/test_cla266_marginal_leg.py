#!/usr/bin/env python3
"""Unit tests for cla266_marginal_leg.py.

NOT EXECUTED in the research runner (python3 is refused there). The expected
values in tests/vectors.json and in the stage_*.jsonl files were produced by
the inline jq reference, so these tests check the Python port against it.

    python3 -I test_cla266_marginal_leg.py -v
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cla266_marginal_leg as m  # noqa: E402

TOL = 1e-4  # jq round and the port can differ in the last printed decimal


def _repo_root():
    d = HERE
    while True:
        if os.path.isdir(os.path.join(d, "research", "claude_architect")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def diff(exp, got, tol=TOL, path=""):
    """Mismatches between an expected and a computed value; floats within tol, the rest exact."""
    if _num(exp) and _num(got):
        return [] if abs(exp - got) <= tol else ["%s: expected %r, got %r" % (path, exp, got)]
    if isinstance(exp, dict) and isinstance(got, dict):
        out = []
        for k in exp:
            if k not in got:
                out.append("%s.%s: missing" % (path, k))
            else:
                out += diff(exp[k], got[k], tol, path + "." + k)
        return out
    if isinstance(exp, list) and isinstance(got, list):
        if len(exp) != len(got):
            return ["%s: length %d against %d" % (path, len(exp), len(got))]
        out = []
        for i, (e, g) in enumerate(zip(exp, got)):
            out += diff(e, g, tol, "%s[%d]" % (path, i))
        return out
    if exp is got or (type(exp) is type(got) and exp == got):
        return []
    return ["%s: expected %r, got %r" % (path, exp, got)]


def _jsonl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


class VectorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(HERE, "tests", "vectors.json")) as fh:
            cls.v = json.load(fh)

    def test_constants(self):
        c = self.v["constants"]
        self.assertEqual(c["f_prior"], m.F_PRIOR)
        self.assertEqual(c["wide"], m.WIDE)
        self.assertEqual(c["maker_check_ask"], m.MAKER_CHECK_ASK)
        self.assertEqual(c["near_certain"], m.NEAR_CERTAIN)
        self.assertEqual(c["kappa_floor"], m.KAPPA_FLOOR)
        self.assertEqual(c["eff_floor"], m.EFF_FLOOR)
        self.assertEqual(c["prot_line"], m.PROT_LINE)
        self.assertEqual(c["same_game_ln"], m.SAME_GAME_LN)
        self.assertEqual(c["p_clip"], [m.P_LO, m.P_HI])

    def test_leg_features(self):
        block = self.v["leg_features"]
        self.assertEqual(len(block["input"]), 15)
        for inp, exp in zip(block["input"], block["expect"]):
            got = m.leg_features(inp)
            self.assertEqual(diff(exp, got, path=inp["leg"]), [])
            self.assertEqual(got["ask"], inp["ask"])  # the input fields are carried through

    def test_mlb_series_are_not_all_team_legs(self):
        self.assertEqual(m.leg_class("KXMLBKS", "no"), "PLAYER_NO")
        self.assertEqual(m.leg_class("KXMLBHIT", "yes"), "PLAYER_YES_STD")
        self.assertEqual(m.leg_class("KXMLBGAME", "yes"), "TEAM_YES")
        self.assertEqual(m.leg_class("KXMLBTOTAL", "no"), "TAIL_NO")

    def test_marginal(self):
        self.assertEqual(len(self.v["marginal"]), 8)
        for case in self.v["marginal"]:
            got = m.marginal_record(case["base"], case["cand"], case["f"])
            self.assertEqual(set(got), set(case["expect"]), case["name"])
            self.assertEqual(diff(case["expect"], got, path=case["name"]), [])

    def test_marginal_accepts_raw_candidate(self):
        case = self.v["marginal"][0]
        raw = {k: case["cand"][k] for k in ("leg", "ask", "bid", "series", "side", "sport", "game", "player")}
        got = m.marginal_record(case["base"], raw, case["f"])
        self.assertEqual(diff(case["expect"], got, path="raw"), [])

    def test_credit_table(self):
        for row in self.v["credit"]:
            A = 1.0 / row["posted"]
            self.assertAlmostEqual(m.credit(A, row["f"]), row["credit"], delta=TOL)
            self.assertAlmostEqual(1.0 / (A + row["f"]), row["paid_hat"], delta=TOL)
            self.assertAlmostEqual(m.loo_leg(0.92, row["posted"], row["f"])["breakeven_p"], row["be_92c"], delta=TOL)

    def test_floor_for_day(self):
        for row in self.v["floor_for_day"]:
            self.assertAlmostEqual(m.floor_for_day(row["prior"], row["same_day"]), row["expect"], delta=1e-6)

    def test_dabble_swap(self):
        cases = {c["name"]: c for c in self.v["dabble_swap"]}
        for name in ("D1_swap", "D2_keep", "D3_same_player", "D4_weakest_same_player_ok"):
            c = cases[name]
            got = m.dabble_swap(c["slip"], c["cand"])
            self.assertEqual(set(got), set(c["expect"]), name)
            self.assertEqual(diff(c["expect"], got, tol=2e-6, path=name), [])
            self.assertEqual(got["n_legs"], 16)
        c = cases["D5_fifteen_legs"]
        self.assertEqual(len(c["slip"]), 15)
        with self.assertRaises(ValueError):
            m.dabble_swap(c["slip"], c["cand"])
        with self.assertRaises(ValueError):
            m.dabble_swap(cases["D1_swap"]["slip"] + [cases["D1_swap"]["cand"]], c["cand"])

    def test_loo_golden_row(self):
        # first row of stage_c_loo_2026-12-26.jsonl; base_posted is stored at 2 decimals
        got = m.loo_leg(0.93, 965.26, 0.001603)
        self.assertAlmostEqual(got["credit_hat"], 0.3839, delta=2e-3)
        self.assertAlmostEqual(got["gain_hat_pct"], 2.8255, delta=2e-3)
        self.assertAlmostEqual(got["naive_gain_pct"], 7.5269, delta=TOL)
        self.assertAlmostEqual(got["breakeven_p"], 0.9725, delta=2e-3)
        self.assertEqual(got["size_label"], "SIZE_INEFFICIENT")
        self.assertEqual(m.loo_leg(0.92, 5, m.F_PRIOR)["size_label"], "SIZE_OK")

    def test_label_precedence(self):
        base = {"leg": "x", "series": "KXNBAREB", "side": "no", "sport": "nba", "game": "g", "player": "p"}
        wide_and_99 = dict(base, ask=0.99, bid=0.90)
        self.assertEqual(m.leg_features(wide_and_99)["label"], "WIDE_QUOTE")
        prot_99 = dict(base, series="KXNBAREBPROT", side="yes", ask=0.99, bid=0.98)
        self.assertEqual(m.leg_features(prot_99)["label"], "MAKER_CHECK")
        prot_wide_twin = dict(base, series="KXNBAREBPROT", side="yes", ask=0.93, bid=0.92, twin_ask=0.95, twin_bid=0.80)
        self.assertEqual(m.leg_features(prot_wide_twin)["label"], "PROT_TWIN_MISSING")
        self.assertIsNone(m.leg_features(prot_wide_twin)["p_hat"])

    def test_ticket_summary(self):
        legs = [m.leg_features({"leg": "t%d" % i, "ask": 0.9, "bid": 0.89, "series": "KXNBAREB", "side": "no",
                                "sport": "nba", "game": "g%d" % i, "player": "p%d" % i}) for i in range(16)]
        s = m.ticket_summary(legs)
        self.assertEqual(s["n_legs"], 16)
        self.assertEqual(s["legs_without_p_hat"], 0)
        self.assertAlmostEqual(s["posted"], 0.9 ** -16, delta=TOL)
        self.assertAlmostEqual(s["exp_survival"], 0.895 ** 16, delta=2e-6)
        self.assertAlmostEqual(s["paid_cap_at_eff_floor"], 0.4 / m.F_PRIOR, delta=TOL)
        self.assertLess(s["paid_hat"], s["posted"])


class DiskParityTests(unittest.TestCase):
    def test_rfq_marginal_matches_stage_a(self):
        root = _repo_root()
        stage = os.path.join(HERE, "stage_a_rfq_marginal.jsonl")
        if root is None or not os.path.exists(stage):
            self.skipTest("stage A output or repo root not found")
        raw = os.path.join(root, "research", "discovery", "gb145_rfq_experiments")
        p1, p2 = os.path.join(raw, "rfq_round1_results.json"), os.path.join(raw, "rfq_round2_results.json")
        if not (os.path.exists(p1) and os.path.exists(p2)):
            self.skipTest("raw GB-145 RFQ files not found")
        with open(p1) as fa, open(p2) as fb:
            got = {r["name"]: r for r in m.rfq_marginal(json.load(fa), json.load(fb))}
        exp = _jsonl(stage)
        self.assertEqual(len(exp), 34)
        self.assertEqual(len(got), 34)
        for e in exp:
            g = got[e["name"]]
            for k in ("credit_time", "credit_drift", "best_px", "best_maker", "labels", "credit_ref",
                      "same_game", "in_scope", "marginal_ratio", "naive_ratio", "ref_present"):
                self.assertEqual(diff(e[k], g[k], path=e["name"] + "." + k), [])

    def test_leg_features_match_stage_b_feed(self):
        path = os.path.join(HERE, "stage_b_leg_feed_2026-12-27.jsonl")
        if not os.path.exists(path):
            self.skipTest("stage B feed not found")
        rows = _jsonl(path)
        self.assertEqual(len(rows), 787)
        for row in rows:
            feat = m.leg_features({k: row[k] for k in ("leg", "ask", "bid", "series", "side", "sport")})
            for k in ("mid", "width", "cls", "p_hat", "kappa_mid", "label", "kalshi_block", "near_certain"):
                self.assertEqual(diff(row[k], feat[k], path=row["leg"] + "." + k), [])
            self.assertEqual(diff(row["ladder"], m.ladder(feat, row["f_used"]), path=row["leg"] + ".ladder"), [])


if __name__ == "__main__":
    unittest.main()
