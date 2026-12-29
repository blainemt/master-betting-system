"""Unit tests for evidence_status_v2.py. NEVER EXECUTED (python3 was refused
in the runner that wrote this file). Expected values were produced by the jq
programs saved in this folder; run with:

    python3 -m unittest -v test_evidence_status_v2.py
"""
import json
import os
import unittest

import evidence_status_v2 as es

S = os.path.dirname(os.path.abspath(__file__))
T_DIR = os.path.join(S, "tests")
LEDGER_276 = os.path.join(S, "..", "CLA-276_scripts", "ledger.jsonl")


def jl(*parts):
    return es.read_jsonl(os.path.join(*parts))


def js(*parts):
    with open(os.path.join(*parts)) as fh:
        return json.load(fh)


RULES = {"G06": {"action": "enforce", "condition": {"secure_min_ask": 0.96}},
         "G03": {"action": "enforce_with_condition", "condition": {"no_ceiling_max_ask": 0.98}},
         "G13": {"action": "enforce_with_condition", "condition": {"require_pregame": True, "min_bid": 0.30}}}
ASOF = "2026-12-27T09:09:00-08:00"


def cand(**kw):
    """A candidate leg in the CLA-262 shape; pregame and inside the definition by default."""
    leg = {"tk": "X", "sd": "yes", "sport": "nba", "cls": "PROT_FLOOR_YES", "is_prop": True,
           "prot": True, "a": 0.93, "b": 0.91, "ok": True, "reasons": [],
           "t": "2026-12-27T07:00:00-08:00", "tip": "2026-12-27T16:00:00-08:00"}
    leg.update(kw)
    return leg


class ParserTest(unittest.TestCase):
    def test_events_fixture(self):
        with open(os.path.join(T_DIR, "fixture_events_raw_v2.txt")) as fh:
            got = [e for e in (es.parse_event(line) for line in fh) if e is not None]
        self.assertEqual(got, jl(T_DIR, "expected_events_v2.jsonl"))

    def test_timeout_carries_report_written(self):
        exp = [e for e in jl(T_DIR, "expected_events_v2.jsonl") if e["outcome"] == "timeout"]
        self.assertEqual(len(exp), 2)
        self.assertTrue(all(e["rw"] is True for e in exp))


class StatusTest(unittest.TestCase):
    def test_status_asof_fixture(self):
        jobs = {j["id"]: j for j in jl(T_DIR, "fixture_jobs_v2.jsonl")}
        for row in jl(T_DIR, "expected_status_asof_v2.jsonl"):
            got = es.status_asof(jobs[row["id"]], es.ep(row["asof"]))
            for k in ("st", "runner", "worker", "since", "has_report", "report_t", "report_src"):
                self.assertEqual(got[k], row[k], (row["id"], row["asof"], k))

    def test_synthetic_timeout_with_report_is_reported(self):
        job = {"added_t": 0, "attempts": [{"start": 10, "end": 20, "outcome": "timeout", "rw": True,
                                           "runner": "serial", "worker": 0}]}
        got = es.status_asof(job, 30)
        self.assertEqual((got["st"], got["has_report"], got["report_t"], got["report_src"]),
                         ("reported", True, 20, "log"))
        job["attempts"][0]["rw"] = None
        got = es.status_asof(job, 30)
        self.assertEqual((got["st"], got["has_report"]), ("requeued", False))


class RuleTest(unittest.TestCase):
    def test_rule_matrix(self):
        reg = js(S, "rule_registry_v2.json")
        jobs = {j["id"]: j for j in jl(S, "jobs_v2.jsonl")}
        exp = js(T_DIR, "expected_rule_status_v2.json")
        self.assertEqual(sorted(exp), sorted(es.CHECKPOINTS))
        for ts in es.CHECKPOINTS:
            for rule in reg["rules"]:
                row = es.rule_status(rule, jobs, es.ep(ts), ts)
                self.assertEqual([row["evidence_status"], row["action"], row["contested_last2"]],
                                 exp[ts][rule["id"]], (ts, rule["id"]))

    def test_synthetic_supported_then_rejected(self):
        def job(t):
            return {"added_t": 0, "attempts": [{"start": t - 5, "end": t, "outcome": "completed",
                                                "rw": True, "runner": "parallel", "worker": 2}]}
        jobs = {"J1": job(100), "J2": job(200)}
        rule = {"id": "S01", "standing": False, "condition": {"x": 1},
                "evidence": [{"job": "J1", "verdict": "SUPPORTED"}, {"job": "J2", "verdict": "REJECTED"}]}
        row = es.rule_status(rule, jobs, 300)
        self.assertEqual((row["evidence_status"], row["action"], row["contested_last2"], row["latest_verdict"]),
                         ("REJECTED", "do_not_use", True, "REJECTED"))
        self.assertEqual(row["condition"], {"x": 1})
        # before the second report only the first verdict counts
        row = es.rule_status(rule, jobs, 150)
        self.assertEqual((row["evidence_status"], row["action"], row["contested_last2"]),
                         ("SUPPORTED", "enforce", False))
        # reverse order: the cautious verdict still governs, the latest is SUPPORTED
        rule["evidence"] = [{"job": "J1", "verdict": "REJECTED"}, {"job": "J2", "verdict": "SUPPORTED"}]
        row = es.rule_status(rule, jobs, 300)
        self.assertEqual((row["evidence_status"], row["latest_verdict"]), ("REJECTED", "SUPPORTED"))


class CandidateGateTest(unittest.TestCase):
    def test_null_ask_blocks(self):
        self.assertEqual(es.leg_gate_v2(cand(a=None), RULES, ASOF), ("block", "G13_no_quote"))

    def test_unprotected_yes_prop_blocks_under_g06(self):
        leg = cand(prot=False, cls="STD_PROP_YES", ok=False, reasons=["yes_prop_without_prot"])
        self.assertEqual(es.leg_gate_v2(leg, RULES, ASOF), ("block", "G06_yes_prop_without_prot"))

    def test_protected_yes_at_93_shadows(self):
        self.assertEqual(es.leg_gate_v2(cand(a=0.93, b=0.91), RULES, ASOF),
                         ("shadow", "G06_prot_yes_below_secure_ask"))

    def test_protected_yes_at_97_allows(self):
        self.assertEqual(es.leg_gate_v2(cand(a=0.97, b=0.95), RULES, ASOF), ("allow", None))

    def test_dec27_candidate_counts(self):
        path = os.path.join(S, "shadow_leg_status_v2_2026-12-27.jsonl")
        rows = es.read_jsonl(path)
        counts = {}
        for r in rows:
            counts[r["status_gate"]] = counts.get(r["status_gate"], 0) + 1
        self.assertEqual(counts, {"allow": 547, "shadow": 16, "block": 732})
        self.assertEqual(sum(1 for r in rows if r["gate_reason"] == "G06_yes_prop_without_prot"), 445)


class TicketTest(unittest.TestCase):
    def test_ticket_leg_gate_fixture(self):
        legs = jl(T_DIR, "fixture_ticket_legs.jsonl")
        exp = jl(T_DIR, "expected_ticket_leg_gate.jsonl")
        self.assertEqual(len(legs), 12)
        for leg, e in zip(legs, exp):
            g, why = es.ticket_leg_gate(leg, es.ep(leg["asof"]))
            self.assertEqual((leg["ticker"], leg["side"], g, why),
                             (e["ticker"], e["side"], e["status_gate"], e["gate_reason"]))

    def test_ticket_leg_gate_all_rows(self):
        legs = jl(S, "shadow_ticket_leg_status_2026-12-27.jsonl")
        self.assertEqual(len(legs), 1689)
        counts = {}
        for leg in legs:
            g, why = es.ticket_leg_gate(leg, es.ep(leg["asof"]))
            self.assertEqual((g, why), (leg["status_gate"], leg["gate_reason"]), leg["ticker"])
            p, pa = es.leg_probabilities(leg)
            self.assertAlmostEqual(p, leg["p_leg"], places=9)
            self.assertAlmostEqual(pa, leg["p_leg_prot_adj"], places=9)
            counts[why] = counts.get(why, 0) + 1
        self.assertEqual(counts, {None: 675, "G06_prot_yes_below_secure_ask": 858,
                                  "G13_definition:width_over_4c": 147, "G13_definition:ask_over_98c": 9})

    def test_ticket_status(self):
        legs = jl(S, "shadow_ticket_leg_status_2026-12-27.jsonl")
        meta = {m["tag"]: m for m in jl(S, "ticket_meta_2026-12-27.jsonl")}
        by_tag = {}
        for leg in legs:
            by_tag.setdefault(leg["tag"], []).append(leg)
        exp = jl(T_DIR, "expected_ticket_status.jsonl")
        self.assertEqual(len(exp), 23)
        for e in exp:
            row = es.ticket_status(by_tag[e["tag"]], meta[e["tag"]])
            for k in ("n_legs", "n_allow", "n_shadow_g06"):
                self.assertEqual(row[k], e[k], (e["tag"], k))
            self.assertAlmostEqual(row["exp_miss_mid"], e["exp_miss_mid"], places=2)
            self.assertAlmostEqual(row["p_clean_mid"], e["p_clean_mid"], places=5)
            self.assertAlmostEqual(row["p_le1_mid"], e["p_le1_mid"], places=5)
        self.assertAlmostEqual(sum(m["stake"] for m in meta.values()), 68.73, places=2)

    def test_miss_dist_small(self):
        p0, p1 = es.miss_dist([0.9, 0.8])
        self.assertAlmostEqual(p0, 0.72, places=12)
        self.assertAlmostEqual(p1, 0.9 * 0.2 + 0.1 * 0.8, places=12)


class WalkForwardTest(unittest.TestCase):
    @unittest.skipUnless(os.path.exists(LEDGER_276), "CLA-276 ledger not on disk")
    def test_g06_walkforward(self):
        got = es.g06_walkforward(es.read_jsonl(LEDGER_276))
        exp = js(T_DIR, "expected_g06_walkforward.json")
        self.assertEqual(len(got), len(exp))
        for g, e in zip(got, exp):
            self.assertEqual((g["d"], g["n_train"], g["cut"]), (e["d"], e["n_train"], e["cut"]))
            self.assertAlmostEqual(g["h"], e["h"], places=4)
            for grp in ("allow", "shadow", "below80"):
                if e[grp] is None:
                    self.assertIsNone(g[grp], (e["d"], grp))
                    continue
                self.assertEqual((g[grp]["n"], g[grp]["hit"]), (e[grp]["n"], e[grp]["hit"]))
                for k in ("ask", "res", "b_ask", "b_adj", "b_adj3"):
                    self.assertAlmostEqual(g[grp][k], e[grp][k], places=6, msg=(e["d"], grp, k))

    def test_cut_needs_thirty_legs_without_shortfall(self):
        rows = [{"src": "plc", "prot": True, "sd": "yes", "d": "2026-12-21", "p": 0.97, "y": 1}] * 29
        out = es.g06_walkforward(rows, dates=["2026-12-22"])
        self.assertIsNone(out[0]["cut"])
        out = es.g06_walkforward(rows + rows[:1], dates=["2026-12-22"])
        self.assertEqual(out[0]["cut"], 0.90)


if __name__ == "__main__":
    unittest.main()
