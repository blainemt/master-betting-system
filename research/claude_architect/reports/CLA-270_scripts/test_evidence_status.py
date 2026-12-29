#!/usr/bin/env python3
"""Unit tests for evidence_status.py (CLA-270).

NEVER EXECUTED in the runner that wrote it (python3 was refused there).  Every
expected file under tests/ was produced by the jq stage programs, so a first run
of this file is the parity check of the Python port against the jq reference.

Run:  python3 -m unittest -v test_evidence_status.py   (from this folder)
"""
import json
import os
import unittest

import evidence_status as es

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "tests")
T1 = 1798334610  # 2026-12-26T17:23:30-08:00, the section 5 timestamp
T2 = 1798337640  # 2026-12-26T18:14:00-08:00, all wave-1 reports on disk
ASOF_NOW = "2026-12-27T09:09:00-08:00"
PANEL = os.path.join(HERE, "..", "CLA-262_scripts", "legs_panel.jsonl")


def jl(name):
    return es.read_jsonl(os.path.join(T, name))


def js(name):
    with open(os.path.join(T, name), encoding="utf-8") as fh:
        return json.load(fh)


class Helpers(unittest.TestCase):
    def test_ep(self):
        self.assertEqual(es.ep("2026-12-26T17:23:30-08:00"), T1)
        self.assertEqual(es.ep("2026-12-26T18:14:00-08:00"), T2)

    def test_jq_ordering_and_alt(self):
        self.assertTrue(es.jq_lt(None, 0.96))    # jq: null < 0.96 is true
        self.assertFalse(es.jq_lt(0.97, None))
        self.assertFalse(es.jq_lt(None, None))
        self.assertEqual(es.jq_alt(0, 5), 0)     # jq: 0 // 5 is 0
        self.assertEqual(es.jq_alt(None, 5), 5)
        self.assertEqual(es.jq_round(0.5), 1.0)
        self.assertEqual(es.jq_round(-0.5), -1.0)


class StageA(unittest.TestCase):
    def test_parse_lines_match_jq(self):
        with open(os.path.join(T, "fixture_events_raw.txt"), encoding="utf-8") as fh:
            got = [e for e in (es.parse_event_line(line) for line in fh) if e is not None]
        self.assertEqual(got, jl("expected_events.jsonl"))

    def test_worker_line_examples(self):
        e = es.parse_worker_line("[2026-12-26T17:23:06-08:00] w5 START CLA-073 (fable/xhigh) -> x.md")
        self.assertEqual((e["id"], e["worker"], e["ev"], e["outcome"], e["t"]),
                         ("CLA-073", 5, "start", None, 1798334586))
        e = es.parse_worker_line("[2026-12-26T21:55:06-08:00] w3 RATE_LIMIT CLA-124 (1733s)")
        self.assertEqual((e["ev"], e["outcome"]), ("end", "lockout"))
        e = es.parse_worker_line("[2026-12-26T14:00:30-08:00] w3 FAIL CLA-037 rc=1 (331s)")
        self.assertEqual(e["outcome"], "failed")
        self.assertIsNone(es.parse_worker_line("[2026-12-26T14:00:35-08:00] w2 queue empty, sleeping 60s"))

    def test_run_event_examples(self):
        self.assertIsNone(es.parse_run_event('{"event": "hold", "id": "CLA-1", "epoch": 1.5}'))
        e = es.parse_run_event('{"event": "end", "id": "CLA-9", "outcome": "rate_limited", '
                               '"epoch": 1798334567.8, "ts_pt": "2026-12-26T17:22:47-08:00"}')
        self.assertEqual((e["runner"], e["worker"], e["outcome"], e["t"]),
                         ("serial", 0, "lockout", 1798334567))

    def test_build_jobs_matches_jq(self):
        got = es.build_jobs(jl("expected_events.jsonl"), jl("fixture_queue_items.jsonl"))
        self.assertEqual(got, jl("expected_jobs_from_events.jsonl"))

    def test_report_file_attach(self):
        jobs = es.build_jobs([], [{"id": "CLA-9", "status": "queued"}],
                             [{"id": "CLA-9", "mt": 10, "size": 1}, {"id": "CLA-9", "mt": 20, "size": 2}])
        self.assertEqual((jobs[0]["report_mt"], jobs[0]["report_size"], jobs[0]["attempts"]), (20, 2, []))


class StageB(unittest.TestCase):
    def setUp(self):
        self.jobs = {j["id"]: j for j in jl("fixture_jobs.jsonl")}

    def test_fixture_matches_jq(self):
        exp = js("expected_status_asof.json")
        self.assertEqual(sorted(exp), [str(T1), str(T2)])
        for t_str, by_id in exp.items():
            self.assertEqual(sorted(by_id), sorted(self.jobs))
            for jid, want in by_id.items():
                self.assertEqual(es.status_asof(self.jobs[jid], int(t_str), detail=True), want,
                                 msg="%s at %s" % (jid, t_str))

    def test_section5_snapshot(self):
        """Reproduces GB-145 section 5: seven Claude briefs running, the Freebuff job waiting."""
        s = es.status_asof(self.jobs["CLA-072"], T1, detail=True)
        self.assertEqual((s["st"], s["runner"], s["worker"], s["since"]), ("running", "serial", 0, 1798334567))
        for jid, w in (("CLA-073", 5), ("CLA-074", 2), ("CLA-075", 3),
                       ("CLA-076", 4), ("CLA-077", 7), ("CLA-078", 8)):
            s = es.status_asof(self.jobs[jid], T1, detail=True)
            self.assertEqual((s["st"], s["runner"], s["worker"], s["since"], s["has_report"]),
                             ("running", "parallel", w, 1798334586, False), msg=jid)
        self.assertEqual(es.status_asof(self.jobs["FBQ-821"], T1),
                         {"st": "queued", "has_report": False, "report_t": None})
        for jid in ("CLA-072", "CLA-073", "CLA-074", "CLA-075", "CLA-076", "CLA-077", "CLA-078", "FBQ-821"):
            self.assertEqual(es.status_asof(self.jobs[jid], T2)["st"], "reported", msg=jid)
        self.assertEqual(es.status_asof(self.jobs["FBQ-821"], T2)["report_t"], 1798337638)

    def test_synthetic_jobs(self):
        st = lambda jid, t: es.status_asof(self.jobs[jid], t, detail=True)
        # SYN-1: a 6-second lockout, then a completed attempt that starts after T1
        self.assertEqual(st("SYN-1", T1), {"st": "requeued", "runner": None, "worker": None, "since": None,
                                           "has_report": False, "report_t": None})
        self.assertEqual((st("SYN-1", T2)["st"], st("SYN-1", T2)["report_t"]), ("reported", 1798336800))
        # SYN-2: a re-run is running, the earlier report still counts as evidence
        self.assertEqual(st("SYN-2", T1), {"st": "running", "runner": "parallel", "worker": 6,
                                           "since": 1798334000, "has_report": True, "report_t": 1798331500})
        self.assertEqual(st("SYN-2", T2)["st"], "running")
        # SYN-3: entered the queue between the two checkpoints
        self.assertEqual((st("SYN-3", T1)["st"], st("SYN-3", T2)["st"]), ("not_queued", "queued"))
        # SYN-4: no logged attempts; the queue file's completion time is the evidence
        self.assertEqual((st("SYN-4", T1)["st"], st("SYN-4", T1)["report_t"]), ("reported", 1798300000))
        # SYN-5: last attempt labelled lockout, report file already on disk
        self.assertEqual((st("SYN-5", T1)["st"], st("SYN-5", T1)["has_report"], st("SYN-5", T1)["report_t"]),
                         ("reported", True, 1798333890))
        # ... and before the file existed the same job reads as requeued
        self.assertEqual(st("SYN-5", 1798333895 - 10)["st"], "running")
        self.assertEqual(es.status_asof(dict(self.jobs["SYN-5"], report_mt=None), T1)["st"], "requeued")

    def test_no_look_ahead(self):
        """A status at T must not change when records after T are appended."""
        j = dict(self.jobs["CLA-073"])
        before = es.status_asof(j, T1, detail=True)
        j["attempts"] = j["attempts"] + [{"start": T2 + 100, "end": T2 + 900, "outcome": "completed",
                                          "runner": "parallel", "worker": 2}]
        j["report_mt"] = T2 + 900
        self.assertEqual(es.status_asof(j, T1, detail=True), before)


class StageC(unittest.TestCase):
    def test_action_mapping(self):
        self.assertEqual(es.action_for(True, "UNTESTED"), "enforce")       # standing rule
        self.assertEqual(es.action_for(True, "REJECTED"), "enforce")
        self.assertEqual(es.action_for(False, "SUPPORTED"), "enforce")
        self.assertEqual(es.action_for(False, "CONDITIONAL"), "enforce_with_condition")
        self.assertEqual(es.action_for(False, "NULL"), "no_credit")
        self.assertEqual(es.action_for(False, "REJECTED"), "do_not_use")
        for st in ("PENDING", "UNTESTED", "DESIGN_ONLY"):
            self.assertEqual(es.action_for(False, st), "shadow_only")

    def test_latest_non_design_verdict_wins(self):
        reg = {"rules": [{"id": "X1", "name": "x", "source": "s", "standing": False,
                          "condition": {"k": 1},
                          "evidence": [{"job": "A", "verdict": "design"},
                                       {"job": "B", "verdict": "SUPPORTED"},
                                       {"job": "C", "verdict": "REJECTED"},
                                       {"job": "D", "verdict": "NULL"}]}]}
        mk = lambda s, e: {"added_t": 0, "attempts": [{"start": s, "end": e, "outcome": "completed",
                                                       "runner": "parallel", "worker": 2}]}
        jobs = {"A": mk(10, 20), "B": mk(10, 40), "C": mk(10, 30), "D": mk(50, None)}
        fake = {5: "PENDING", 25: "DESIGN_ONLY", 35: "REJECTED", 45: "SUPPORTED"}
        for t, want in fake.items():
            ts = "1970-01-01T00:00:%02d" % t  # ep() adds 28800, so shift the jobs instead
            shifted = {k: {"added_t": 28800, "attempts": [dict(a, start=a["start"] + 28800,
                                                               end=None if a["end"] is None else a["end"] + 28800)
                                                          for a in v["attempts"]]} for k, v in jobs.items()}
            row = es.rule_status_asof(reg, shifted, ts)[0]
            self.assertEqual(row["evidence_status"], want, msg="t=%d" % t)
        row = es.rule_status_asof(reg, shifted, "1970-01-01T00:00:45")[0]
        self.assertEqual((row["action"], row["last_verdict_job"], row["contested"], row["jobs_open"],
                          row["condition"]), ("enforce", "B", True, ["D"], {"k": 1}))

    @unittest.skipUnless(os.path.exists(os.path.join(HERE, "jobs.jsonl")), "jobs.jsonl not present")
    def test_registry_matches_jq(self):
        with open(os.path.join(HERE, "rule_registry.json"), encoding="utf-8") as fh:
            reg = json.load(fh)
        jobs = {j["id"]: j for j in es.read_jsonl(os.path.join(HERE, "jobs.jsonl"))}
        exp = js("expected_rule_status.json")
        self.assertEqual(len(exp), 4)
        for ts, by_rule in exp.items():
            got = {r["rule_id"]: [r["evidence_status"], r["action"]]
                   for r in es.rule_status_asof(reg, jobs, ts)}
            self.assertEqual(got, by_rule, msg=ts)
        first = exp["2026-12-26T17:23:30-08:00"]
        self.assertEqual(sum(1 for v in first.values() if v[1] == "shadow_only"), 12)
        self.assertEqual(sum(1 for v in first.values() if v[1] == "enforce"), 4)


class StageD(unittest.TestCase):
    def setUp(self):
        self.R = {r["rule_id"]: r for r in jl("fixture_rule_rows.jsonl")}
        self.C = {c["cell"]: c for c in jl("fixture_cells.jsonl")}
        self.legs = jl("fixture_legs.jsonl")

    def test_rows_match_jq(self):
        want = jl("expected_leg_rows.jsonl")
        got = [es.leg_row(leg, self.R, self.C, ASOF_NOW) for leg in self.legs]
        self.assertEqual(len(got), 16)
        for g, w in zip(got, want):
            self.assertEqual(g, w, msg=w["ticker"])

    def test_gates_match_jq(self):
        want = jl("expected_leg_gate.jsonl")
        for leg, w in zip(self.legs, want):
            g = es.leg_gate(leg, self.R, ASOF_NOW)
            self.assertEqual((leg["tk"], g["g"], g["why"], es.leg_rules(leg)),
                             (w["ticker"], w["status_gate"], w["gate_reason"], w["rule_ids"]))
        counts = {}
        for w in want:
            counts[w["status_gate"]] = counts.get(w["status_gate"], 0) + 1
        self.assertEqual(counts, {"allow": 6, "shadow": 3, "block": 7})

    def test_gate_examples(self):
        by_tk = {leg["tk"]: leg for leg in self.legs}
        gate = lambda tk: es.leg_gate(by_tk[tk], self.R, ASOF_NOW)
        self.assertEqual(gate("KXNBAPTSPROT-26DEC27SYNASYNB-SYNPLAYER1-10"),
                         {"g": "shadow", "why": "G06_prot_yes_below_secure_ask"})   # 93c protected YES
        self.assertEqual(gate("KXNBAREBPROT-26DEC27SYNASYNB-SYNPLAYER2-2"),
                         {"g": "allow", "why": None})                               # 97c protected YES
        self.assertEqual(gate("KXNCAAMBTOTAL-26DEC27SYNASYNB-145")["why"], "G12_ncaab_excluded_on_kalshi")
        self.assertEqual(gate("KXNBAAST-26DEC27SYNCSYND-SYNPLAYER3-6")["why"], "G13_not_pregame")
        self.assertEqual(gate("KXNBA3PT-26DEC27PHILAC-LACBLOPEZ11-5")["why"],
                         "G03_no_ceiling_at_or_above_max_ask")

    def test_status_never_moves_probability(self):
        for leg in self.legs:
            row = es.leg_row(leg, self.R, self.C, ASOF_NOW)
            self.assertEqual((row["p_leg"], row["p_source"], row["status_p_shift"]), (leg["mid"], "mid", 0))
            self.assertTrue(row["protected_picks_required"])

    def test_pending_rules_shadow_everything(self):
        """Under the rule states of 5:23 PM PT Dec 26 no booster leg is allowed."""
        R = {rid: dict(r, action=("enforce" if r["standing"] else "shadow_only"), condition=None)
             for rid, r in self.R.items()}
        gates = {es.leg_gate(leg, R, ASOF_NOW)["g"] for leg in self.legs}
        self.assertNotIn("allow", gates)

    def test_cell_status_thresholds(self):
        self.assertEqual(es.cell_status(99, 10, -3.0), "PENDING")
        self.assertEqual(es.cell_status(500, 4, -3.0), "PENDING")
        self.assertEqual(es.cell_status(500, 10, -2.0), "FAILING")
        self.assertEqual(es.cell_status(500, 10, -1.0), "WATCH")
        self.assertEqual(es.cell_status(500, 10, -0.99), "CLEARED")

    @unittest.skipUnless(os.path.exists(PANEL), "CLA-262 leg panel not present")
    def test_cell_table_matches_jq(self):
        got = {c["cell"]: c for c in es.build_cells(es.read_jsonl(PANEL))}
        self.assertEqual(sorted(got), sorted(self.C))
        for k, w in self.C.items():
            g = got[k]
            self.assertEqual((g["n"], g["nd"], g["hits"], g["cell_status"]),
                             (w["n"], w["nd"], w["hits"], w["cell_status"]), msg=k)
            for f in ("hit", "mid", "gap", "z"):
                self.assertAlmostEqual(g[f], w[f], places=4, msg="%s %s" % (k, f))


if __name__ == "__main__":
    unittest.main()
