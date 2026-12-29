#!/usr/bin/env python3
"""Unit tests for cla302_followthrough.py.

NOT EXECUTED. The research runner refuses python3. Expected values come from
the jq reference: tests/vectors_v2.json (core_v2.jq) and the stage outputs in
this folder. Run from this folder:

    python3 -I test_cla302_followthrough.py -v

Disk-parity tests skip when their input or output file is missing. They read
only pre-bet fields; no game result is opened.
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import cla302_followthrough as m  # noqa: E402

REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
VECTORS = os.path.join(HERE, "tests", "vectors_v2.json")
TICKETS = os.path.join(HERE, "stage_e_d27_tickets.jsonl")
TWINS = os.path.join(HERE, "twin_quotes_d27.jsonl")
LOO = os.path.join(HERE, "stage_f_d27_loo.jsonl")
AUDIT = os.path.join(HERE, "stage_f_d27_ticket_audit.jsonl")
PAIRS = os.path.join(HERE, "stage_e_rung_pairs.jsonl")
PRICE = os.path.join(HERE, "stage_e_price_forward.jsonl")
FEED = os.path.join(HERE, "stage_g_pool_feed_20261227T1411.jsonl")
POOL = os.path.join(REPO, "data", "prewarm_pool", "pool_20261227T1411.json")

TOL4 = 1.0e-4 + 1e-12   # one unit in the 4th decimal, for a rounding tie
LEG_KEYS = ("series", "mid", "width", "cls", "prot_yes", "twin_mid", "p_hat", "p_src",
            "kappa_mid", "label", "kalshi_block", "max_base_posted_eff60")


def read_jsonl(path):
    with open(path, "r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def load_vectors():
    with open(VECTORS, "r", encoding="utf-8") as fh:
        return json.load(fh)


class Base(unittest.TestCase):
    def same(self, got, want, tol=1e-9, msg=""):
        """Equal values; numbers within tol; None only equals None."""
        if isinstance(want, bool) or isinstance(got, bool) or want is None or got is None \
                or isinstance(want, str) or isinstance(got, str):
            self.assertEqual(got, want, msg)
        elif isinstance(want, (int, float)):
            self.assertAlmostEqual(got, want, delta=tol, msg=msg)
        else:
            self.assertEqual(got, want, msg)

    def same_keys(self, got, want, keys, tol=1e-9, tag=""):
        for k in keys:
            self.same(got.get(k), want.get(k), tol, "%s field %s" % (tag, k))


class TestRound(Base):
    def test_half_away_from_zero(self):
        self.assertEqual(m.jq_round(2.5), 3)
        self.assertEqual(m.jq_round(3.5), 4)
        self.assertEqual(m.jq_round(-2.5), -3)
        self.assertEqual(m.jq_round(0.125, 2), 0.13)
        self.assertEqual(m.jq_round(0.91, 4), 0.91)

    def test_left_to_right_sum(self):
        self.assertEqual(m._add([0.1, 0.2, 0.3]), (0.1 + 0.2) + 0.3)


class TestVectors(Base):
    @classmethod
    def setUpClass(cls):
        cls.v = load_vectors()

    def test_leg_features(self):
        self.assertGreaterEqual(len(self.v["legs"]), 12)
        for case in self.v["legs"]:
            got = m.leg_features_v2(case["in"], self.v["f"])
            self.same_keys(got, case["out"], LEG_KEYS, tag=case["in"]["leg"])

    def test_leg_examples(self):
        by = {c["in"]["leg"].split("-")[-1].split(":")[0]: c["out"] for c in self.v["legs"]}
        self.assertEqual(by["L1"]["label"], "ADD_OK")
        self.assertEqual(by["L2"]["label"], "WIDE_QUOTE")
        self.assertEqual(by["L3"]["label"], "MAKER_CHECK")
        self.assertEqual(by["L5"]["label"], "PROT_TWIN_LT90")
        self.assertEqual(by["L6"]["p_src"], "prot_mid")
        self.assertEqual(by["L7"]["label"], "WIDE_QUOTE")
        self.assertEqual(by["L8"]["label"], "PROT_MID_LT90")
        self.assertEqual(by["L9"]["cls"], "PLAYER_NO")
        self.assertEqual(by["L10"]["kalshi_block"], "NCAAB_EXCLUDED")
        self.assertEqual(by["L11"]["kalshi_block"], "OUT_OF_SCOPE")
        self.assertEqual(by["L12"]["kalshi_block"], "YES_PLAYER_NO_PROT_SERIES")
        self.assertEqual(by["L13"]["kalshi_block"], "YES_PLAYER_NEEDS_PROT")
        self.assertEqual(by["L16"]["cls"], "PLAYER_NO")   # NO leg on a *PROT series, series null

    def test_rung_plan(self):
        for case in self.v["rung_plan"]:
            got = m.rung_plan(case["targets"], case["f"])
            self.assertEqual(len(got), len(case["out"]))
            for g, w in zip(got, case["out"]):
                self.same_keys(g, w, ("target", "f_used", "paid_cap", "credit_at_target",
                                      "needed_posted", "posted_over_target", "verdict"),
                               tag="rung %s" % w["target"])

    def test_rung_plan_values(self):
        p = {r["target"]: r for r in m.rung_plan([50, 100, 250, 500, 1000], 0.001525)}
        self.assertEqual(p[250]["verdict"], "OK")
        self.assertEqual(p[500]["verdict"], "SIZE_INEFFICIENT")
        self.assertEqual(p[1000]["verdict"], "TARGET_ABOVE_CAP")
        self.assertIsNone(p[1000]["needed_posted"])
        self.assertAlmostEqual(p[500]["needed_posted"], 2105.3, delta=0.05)
        q = {r["target"]: r for r in m.rung_plan([250, 500], 0.0019)}
        self.assertEqual(q[250]["verdict"], "SIZE_INEFFICIENT")
        self.assertAlmostEqual(q[500]["needed_posted"], 10000, delta=0.5)

    def test_maxbase(self):
        for case in self.v["maxbase"]:
            self.same(m.max_base_posted_eff60(case["ask"], case["p"], case["f"]), case["out"],
                      0.05, "maxbase %s" % case["ask"])

    def test_floor_for_day(self):
        for case in self.v["fday"]:
            self.same(m.jq_round(m.floor_for_day(case["prior"], case["diffs"]), 6), case["out"])

    def test_dabble(self):
        for case in self.v["dabble"]:
            if "error" in case["out"]:
                with self.assertRaises(ValueError):
                    m.dabble_slip_audit(case["slip"])
            else:
                got = m.dabble_slip_audit(case["slip"])
                self.same_keys(got, case["out"], ("n_legs", "expected_hits", "p_all16", "weakest_leg",
                                                  "n_flagged", "action"), tag=case["name"])
                self.assertEqual(got["duplicate_players"], case["out"]["duplicate_players"])

    def test_dabble_always_16(self):
        slip = self.v["dabble"][0]["slip"]
        for n in (0, 15, 17):
            with self.assertRaises(ValueError):
                m.dabble_slip_audit((slip + slip)[:n])

    def _ticket(self, name):
        t = self.v[name]
        rows = m.loo_records(t["legs"], t["f"])
        self.assertEqual(len(rows), len(t["loo"]))
        for g, w in zip(rows, t["loo"]):
            self.same_keys(g, w, ("leg", "ask", "bid", "mid", "width", "twin_mid", "p_hat", "p_src",
                                  "label", "f_used", "base_posted", "credit_hat", "gain_hat_pct",
                                  "naive_gain_pct", "breakeven_p", "eff", "margin_pp", "size_label"),
                           tag=name + " " + w["leg"])
        a = m.ticket_audit(t["meta"], rows)
        self.same_keys(a, t["audit"], ("n_legs", "n_games", "stake_usd", "win_usd", "posted", "paid",
                                       "f_used", "paid_hat", "ln_err", "surv_ask", "surv_p", "exp_miss",
                                       "ev_per_usd", "n_size_ineff", "mean_credit", "mean_breakeven",
                                       "mean_p", "mean_ask", "mean_margin_pp", "n_twin", "n_prot_mid"),
                       tag=name + " audit")
        self.assertEqual(a["labels"], t["audit"]["labels"])

    def test_ticket_loo_and_audit(self):
        self._ticket("ticket")

    def test_ticket_big_floor_is_size_inefficient(self):
        self._ticket("ticket_big_f")
        rows = m.loo_records(self.v["ticket_big_f"]["legs"], self.v["ticket_big_f"]["f"])
        self.assertTrue(all(r["size_label"] == "SIZE_INEFFICIENT" for r in rows))

    def test_rung_pair(self):
        rp = self.v["rung_pair"]
        rows = m.rung_pairs([rp["hi"], rp["lo"]])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["pair"], "50->100")
        self.same_keys(rows[0], rp["out"], [k for k in rp["out"] if k != "schema"], tag="rung_pair")

    def test_price_forward(self):
        pf = self.v["price_forward"]
        rows = m.price_forward(pf["tickets"], pf["prior"])
        self.assertEqual([r["tag"] for r in rows], [w["tag"] for w in pf["out"]])
        for g, w in zip(rows, pf["out"]):
            self.same_keys(g, w, [k for k in w if k != "schema"], tag=w["tag"])


class TestDiskParity(Base):
    def test_stage_g_pool_feed(self):
        if not (os.path.exists(POOL) and os.path.exists(FEED)):
            self.skipTest("pool or feed file missing")
        with open(POOL, "r", encoding="utf-8") as fh:
            got = {r["leg"]: r for r in m.build_feed(json.load(fh))}
        want = read_jsonl(FEED)
        self.assertEqual(len(want), 426)
        self.assertEqual(len(got), len(want))
        for w in want:
            g = got[w["leg"]]
            self.same_keys(g, w, ("ask", "bid", "sport", "series", "cls", "prot_yes", "p_src",
                                  "label", "kalshi_block"), tag=w["leg"])
            self.same_keys(g, w, ("mid", "width", "p_hat", "kappa_mid"), TOL4, w["leg"])
            self.same(g["max_base_posted_eff60"], w["max_base_posted_eff60"], 0.1001, w["leg"])
            for gl, wl in zip(g["ladder"], w["ladder"]):
                self.same_keys(gl, wl, ("base_posted", "credit", "gain_hat_pct", "breakeven_p", "eff"),
                               TOL4, w["leg"] + " ladder")

    def _audit_day(self):
        if not (os.path.exists(TICKETS) and os.path.exists(TWINS)):
            self.skipTest("stage E tickets or twin quotes missing")
        return m.audit_day(read_jsonl(TICKETS), read_jsonl(TWINS))

    def test_stage_f_loo(self):
        loo, _ = self._audit_day()
        if not os.path.exists(LOO):
            self.skipTest("stage F leave-one-out file missing")
        want = read_jsonl(LOO)
        self.assertEqual(len(want), 1689)
        self.assertEqual(len(loo), len(want))
        got = {(r["tag"], r["leg"]): r for r in loo}
        for w in want:
            g = got[(w["tag"], w["leg"])]
            tag = w["tag"] + " " + w["leg"]
            self.assertEqual(g["label"], w["label_v2"], tag)          # v2 label
            self.assertEqual(g["p_src"], w["p_src"], tag)
            self.assertEqual(g["size_label"], w["size_label"], tag)
            self.same(g["p_hat"], w["p_audit"], TOL4, tag)            # v2 p_hat is stage F p_audit
            self.same_keys(g, w, ("twin_mid", "mid", "width", "credit_hat", "breakeven_p", "eff"),
                           TOL4, tag)
            self.same_keys(g, w, ("gain_hat_pct", "naive_gain_pct", "margin_pp"), 1.0e-3, tag)
            self.same(g["base_posted"], w["base_posted"], 0.0101, tag)
            self.same(g["f_used"], w["f_used"], 1.0e-6, tag)

    def test_stage_f_ticket_audit(self):
        _, audits = self._audit_day()
        if not os.path.exists(AUDIT):
            self.skipTest("stage F ticket audit file missing")
        want = read_jsonl(AUDIT)
        self.assertEqual(len(want), 23)
        got = {a["tag"]: a for a in audits}
        for w in want:
            g = got[w["tag"]]
            self.same_keys(g, w, ("n_legs", "n_games", "stake_usd", "win_usd", "n_size_ineff",
                                  "n_twin", "n_prot_mid"), tag=w["tag"])
            self.same_keys(g, w, ("ln_err", "ev_per_usd", "mean_credit", "mean_breakeven", "mean_p",
                                  "mean_ask"), TOL4, w["tag"])
            self.same_keys(g, w, ("surv_ask", "surv_p", "f_used"), 1.0e-6, w["tag"])
            self.same_keys(g, w, ("exp_miss", "mean_margin_pp"), 0.0101, w["tag"])
            self.same_keys(g, w, ("paid", "paid_hat"), 0.1001, w["tag"])
            self.same(g["posted"], w["posted"], 1.0001, w["tag"])
            # the file on disk was regenerated with v2 labels, so the counts must match exactly
            self.assertEqual(g["labels"], w["labels"], w["tag"])

    def test_stage_e_rung_pairs(self):
        if not (os.path.exists(TICKETS) and os.path.exists(PAIRS)):
            self.skipTest("tickets or rung pair file missing")
        got = {(r["fam"], r["pair"]): r for r in m.rung_pairs(read_jsonl(TICKETS))}
        want = read_jsonl(PAIRS)
        self.assertEqual(len(want), 18)
        self.assertEqual(len(got), 18)
        for w in want:
            g = got[(w["fam"], w["pair"])]
            self.same_keys(g, w, ("n_lo", "n_hi", "added", "dropped", "posted_lo", "posted_hi",
                                  "paid_lo", "paid_hi", "stake_hi", "win_lo_usd", "win_hi_usd"),
                           tag=w["fam"] + w["pair"])
            self.same_keys(g, w, ("dln_posted", "dln_paid", "credit"), 1.0e-3 + 1e-12, w["fam"] + w["pair"])
            self.same_keys(g, w, ("add_mean_ask", "add_surv_mid", "drop_surv_mid"), TOL4, w["fam"] + w["pair"])
        self.assertAlmostEqual(got[("D27_PROT_B", "500->1000")]["credit"], -0.071, delta=0.0011)
        self.assertAlmostEqual(got[("D27_PROT_A", "500->1000")]["credit"], 0.0, delta=0.0011)

    def test_stage_e_price_forward(self):
        if not (os.path.exists(TICKETS) and os.path.exists(PRICE)):
            self.skipTest("tickets or price forward file missing")
        got = m.price_forward(read_jsonl(TICKETS))
        want = read_jsonl(PRICE)
        self.assertEqual(len(want), 23)
        self.assertEqual([g["tag"] for g in got], [w["tag"] for w in want])
        for g, w in zip(got, want):
            self.same_keys(g, w, ("fam", "n", "posted", "paid", "mids_mult"), tag=w["tag"])
            self.same_keys(g, w, ("diff", "fd"), 1.0e-5 + 1e-12, w["tag"])
            self.same_keys(g, w, ("e_rule", "e_f", "e_fd", "e_c297", "e_mid_f"), 1.0e-3 + 1e-12, w["tag"])
        n = float(len(got))
        self.assertAlmostEqual(sum(abs(g["e_f"]) for g in got) / n, 0.243, delta=0.002)
        self.assertAlmostEqual(sum(abs(g["e_fd"]) for g in got) / n, 0.234, delta=0.002)
        self.assertAlmostEqual(sum(abs(g["e_rule"]) for g in got) / n, 1.167, delta=0.002)


if __name__ == "__main__":
    unittest.main()
