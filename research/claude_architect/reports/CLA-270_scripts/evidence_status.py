#!/usr/bin/env python3
"""CLA-270 evidence-status prototype: Python port of the jq stages beside this file.

NEVER EXECUTED in the runner that wrote it (every python3 form was refused there).
The jq programs (*.jq) are the reference implementation and are the ones that
produced every output in this folder.  test_evidence_status.py asserts equality
with files those jq programs wrote, so the first real run of the tests is the
parity check for this port.

Research / shadow only.  Reads log files, JSON and JSONL; never opens a database,
never places an order, never sends an RFQ.

Stages
  A  parse_worker_line / parse_run_event / build_jobs   -> jobs.jsonl
  B  status_asof                                        -> job status at time T
  C  rule_status_asof / action_for                      -> rule evidence status
  D  leg_rules / leg_gate / leg_row / cell_status       -> leg shadow rows

All times are epoch seconds.  Log timestamps are Pacific Standard Time with a
literal -08:00 suffix; ep() mirrors the jq `.[0:19]+"Z"|fromdateiso8601 + 28800`.
"""
from __future__ import annotations

import argparse
import calendar
import json
import math
import re
import sys
import time
from typing import Any, Dict, Iterable, List, Optional

PST_OFFSET = 28800
OK_OUTCOMES = ("completed", "error_with_report")
JOB_SCHEMA = "cla270.evidence_status.job.v1"
RULE_SCHEMA = "cla270.evidence_status.rule.v1"
LEG_SCHEMA = "cla270.evidence_status.leg.v1"

_WORKER_RE = re.compile(
    r"^\[(?P<ts>[^\]]+)\] w(?P<w>[0-9]+) (?P<e>START|DONE|FAIL|RATE_LIMIT) (?P<id>CLA-[0-9]+)"
)
_WORKER_OUTCOME = {"DONE": "completed", "FAIL": "failed", "RATE_LIMIT": "lockout"}


# ---------------------------------------------------------------- helpers
def ep(ts: str) -> int:
    """Epoch seconds of a `YYYY-MM-DDTHH:MM:SS-08:00` stamp (first 19 chars used)."""
    return calendar.timegm(time.strptime(ts[:19], "%Y-%m-%dT%H:%M:%S")) + PST_OFFSET


def jq_alt(x: Any, default: Any) -> Any:
    """jq `x // default`: only null and false fall through (0 and "" do not)."""
    return default if x is None or x is False else x


def jq_lt(a: Any, b: Any) -> bool:
    """jq `a < b` for null and numbers: null sorts below every number."""
    if a is None:
        return b is not None
    if b is None:
        return False
    return a < b


def jq_round(x: float) -> float:
    """jq `round`: halves away from zero (Python round() is banker's rounding)."""
    return math.copysign(math.floor(abs(x) + 0.5), x)


def read_jsonl(path: str) -> List[dict]:
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


# ---------------------------------------------------------------- stage A
def parse_worker_line(line: str) -> Optional[dict]:
    """Parallel-runner log line -> event, or None for any other line."""
    m = _WORKER_RE.match(line)
    if not m:
        return None
    e = m.group("e")
    return {
        "id": m.group("id"),
        "runner": "parallel",
        "worker": int(m.group("w")),
        "ev": "start" if e == "START" else "end",
        "outcome": _WORKER_OUTCOME.get(e),
        "t": ep(m.group("ts")),
        "ts": m.group("ts"),
    }


def parse_run_event(line: str) -> Optional[dict]:
    """Serial-runner ledger line (runs.jsonl) -> event; hold/recover rows -> None."""
    obj = json.loads(line)
    ev = obj.get("event")
    if ev not in ("start", "end"):
        return None
    if ev == "start":
        outcome = None
    elif obj.get("outcome") == "rate_limited":
        outcome = "lockout"
    else:
        outcome = obj.get("outcome")
    return {
        "id": obj.get("id"),
        "runner": "serial",
        "worker": 0,
        "ev": ev,
        "outcome": outcome,
        "t": math.floor(obj["epoch"]),
        "ts": obj.get("ts_pt"),
    }


def parse_event_line(line: str) -> Optional[dict]:
    line = line.rstrip("\n")
    return parse_run_event(line) if line.startswith("{") else parse_worker_line(line)


def build_attempts(events: Iterable[dict]) -> Dict[str, List[dict]]:
    """Pair start and end events into attempts, per job id."""
    by_id: Dict[str, List[dict]] = {}
    for e in events:
        if e.get("q") == 1 or e.get("ev") == "added":
            continue
        by_id.setdefault(e["id"], []).append(e)
    out: Dict[str, List[dict]] = {}
    for jid, evs in by_id.items():
        attempts: List[dict] = []
        for e in sorted(evs, key=lambda r: r["t"]):  # stable, as jq sort_by
            if e["ev"] == "start":
                attempts.append({"start": e["t"], "end": None, "outcome": None,
                                 "runner": e["runner"], "worker": e["worker"]})
                continue
            idx = None
            for i, a in enumerate(attempts):  # last open attempt on that runner/worker
                if a["end"] is None and a["runner"] == e["runner"] and a["worker"] == e["worker"]:
                    idx = i
            if idx is None:
                attempts.append({"start": None, "end": e["t"], "outcome": e["outcome"],
                                 "runner": e["runner"], "worker": e["worker"]})
            else:
                attempts[idx]["end"] = e["t"]
                attempts[idx]["outcome"] = e["outcome"]
        out[jid] = attempts
    return out


def build_jobs(events: Iterable[dict], queue_items: Iterable[dict],
               report_files: Optional[Iterable[dict]] = None) -> List[dict]:
    """Job table: queue items (then Freebuff `added` events) with their attempts.

    With report_files (rows {id, mt, size}) each job also gets report_mt and
    report_size, as in the second line of stage_a_jobs.jq.
    """
    events = list(events)
    att = build_attempts(events)
    rows: List[dict] = []
    for q in queue_items:
        rows.append({
            "id": q.get("id"), "kind": q.get("kind"), "priority": q.get("priority"),
            "title": q.get("title"), "gen_key": q.get("gen_key"), "report": q.get("report"),
            "added_t": ep(q["added_pt"]) if q.get("added_pt") else None,
            "q_status": q.get("status"),
            "q_started_t": ep(q["started_pt"]) if q.get("started_pt") else None,
            "q_completed_t": ep(q["completed_pt"]) if q.get("completed_pt") else None,
            "q_worker": q.get("worker_id"),
        })
    for e in events:
        if e.get("q") != 1 and e.get("ev") == "added":
            rows.append({"id": e["id"], "kind": "freebuff", "priority": 0, "title": None,
                         "gen_key": None, "report": None, "added_t": e["t"], "q_status": None,
                         "q_started_t": None, "q_completed_t": None, "q_worker": None})
    for r in rows:
        r["attempts"] = jq_alt(att.get(r["id"]), [])
    if report_files is not None:
        best: Dict[str, dict] = {}
        for f in report_files:
            cur = best.get(f["id"])
            if cur is None or f["mt"] >= cur["mt"]:  # jq max_by keeps the last maximum
                best[f["id"]] = f
        for r in rows:
            f = best.get(r["id"]) or {}
            r["report_mt"] = jq_alt(f.get("mt"), None)
            r["report_size"] = jq_alt(f.get("size"), None)
    return rows


# ---------------------------------------------------------------- stage B
def _okout(attempt: dict) -> bool:
    return attempt.get("outcome") in OK_OUTCOMES


def status_asof(job: dict, T: float, detail: bool = False) -> dict:
    """Status of one job at epoch T, using only records stamped at or before T.

    st: not_queued | queued | running | reported | requeued.
    Report evidence, in order: a logged attempt that ended completed or
    error_with_report by T; else (no logged attempts) the queue file's completion
    time; else the report file's modification time.
    detail=True adds runner, worker, since (stage_b_status_asof.jq key order).
    """
    blank = {"runner": None, "worker": None, "since": None}
    added = job.get("added_t")
    if added is not None and added > T:
        out = {"st": "not_queued"}
        if detail:
            out.update(blank)
        out.update({"has_report": False, "report_t": None})
        return out
    attempts = job.get("attempts") or []
    started = [a for a in attempts if a.get("start") is not None and a["start"] <= T]
    ends = [a["end"] for a in attempts
            if a.get("end") is not None and a["end"] <= T and _okout(a)]
    qc, mt = job.get("q_completed_t"), job.get("report_mt")
    if ends:
        rt = max(ends)
    elif len(attempts) == 0 and qc is not None and qc <= T:
        rt = qc
    elif mt is not None and mt <= T:
        rt = mt
    else:
        rt = None
    det = dict(blank)
    if not started:
        st = "reported" if rt is not None else "queued"
    else:
        last = started[-1]
        if last.get("end") is None or last["end"] > T:
            st = "running"
            det = {"runner": last.get("runner"), "worker": last.get("worker"),
                   "since": last.get("start")}
        elif _okout(last) or rt is not None:
            st = "reported"
        else:
            st = "requeued"
    out = {"st": st}
    if detail:
        out.update(det)
    out.update({"has_report": rt is not None, "report_t": rt})
    return out


def job_status_rows(jobs: Iterable[dict], asofs: Iterable[str]) -> List[dict]:
    jobs = list(jobs)
    rows = []
    for ts in asofs:
        T = ep(ts)
        for j in jobs:
            row = {"v": 1, "schema": JOB_SCHEMA, "asof": ts, "asof_t": T,
                   "id": j.get("id"), "kind": j.get("kind")}
            row.update(status_asof(j, T, detail=True))
            rows.append(row)
    return rows


# ---------------------------------------------------------------- stage C
def action_for(standing: Any, evidence_status: str) -> str:
    """Builder action for a rule.  Standing (owner) rules are always enforced."""
    if standing:
        return "enforce"
    return {"SUPPORTED": "enforce", "CONDITIONAL": "enforce_with_condition",
            "NULL": "no_credit", "REJECTED": "do_not_use"}.get(evidence_status, "shadow_only")


def rule_status_asof(registry: dict, jobs_by_id: Dict[str, dict], ts: str) -> List[dict]:
    """One row per registry rule at time ts.  The latest reported non-design verdict wins."""
    T = ep(ts)
    rows = []
    for r in registry["rules"]:
        ev = []
        for e in r.get("evidence", []):
            j = jobs_by_id.get(e["job"])
            js = ({"st": "unknown", "has_report": False, "report_t": None}
                  if j is None else status_asof(j, T))
            ev.append({**e, "js": js})
        rep = sorted((e for e in ev if e["js"]["has_report"]),
                     key=lambda e: e["js"]["report_t"])  # stable on ties
        ver = [e for e in rep if e["verdict"] != "design"]
        if ver:
            evst = ver[-1]["verdict"]
        elif rep:
            evst = "DESIGN_ONLY"
        elif any(e["js"]["st"] in ("queued", "running", "requeued") for e in ev):
            evst = "PENDING"
        else:
            evst = "UNTESTED"
        standing = r.get("standing")
        rows.append({
            "v": 1, "schema": RULE_SCHEMA, "asof": ts, "rule_id": r.get("id"),
            "name": r.get("name"), "source": r.get("source"), "standing": standing,
            "evidence_status": evst,
            "status": "STANDING" if standing else evst,
            "action": action_for(standing, evst),
            "condition": r.get("condition") if evst in ("CONDITIONAL", "SUPPORTED", "REJECTED") else None,
            "n_jobs": len(ev), "n_reported": len(rep), "n_verdicts": len(ver),
            "last_verdict_job": ver[-1]["job"] if ver else None,
            "last_report_t": rep[-1]["js"]["report_t"] if rep else None,
            "contested": len({e["verdict"] for e in ver}) > 1,
            "jobs_open": [e["job"] for e in ev if not e["js"]["has_report"]],
        })
    return rows


# ---------------------------------------------------------------- stage D
def cell_status(n: float, nd: float, z: float) -> str:
    """Class-cell track-record label.  Informational only: it never moves p_leg."""
    if n < 100 or nd < 5:
        return "PENDING"
    if z <= -2:
        return "FAILING"
    if z <= -1:
        return "WATCH"
    return "CLEARED"


def build_cells(panel: Iterable[dict], built_through: str = "2026-12-26") -> List[dict]:
    """Port of cell_status.jq: one row per (sport, cls, band) over graded eligible legs."""
    groups: Dict[tuple, List[dict]] = {}
    for r in panel:
        if r.get("ok") and r.get("y") is not None:
            groups.setdefault((r["sport"], r["cls"], r["band"]), []).append(r)
    out = []
    for key in sorted(groups):
        g = groups[key]
        by_d: Dict[str, float] = {}
        for r in g:
            by_d[r["d"]] = by_d.get(r["d"], 0) + (r["y"] - r["mid"])
        s = [by_d[d] for d in sorted(by_d)]
        ss = sum(v * v for v in s)
        z = (sum(s) / math.sqrt(ss)) if ss > 0 else 0
        n = len(g)
        row = {
            "cell": "|".join(key), "sport": key[0], "cls": key[1], "band": key[2],
            "built_through": built_through, "n": n, "nd": len(s),
            "hits": sum(r["y"] for r in g),
            "hit": jq_round(sum(r["y"] for r in g) / n * 10000) / 10000,
            "mid": jq_round(sum(r["mid"] for r in g) / n * 10000) / 10000,
            "gap": jq_round(sum(s) / n * 10000) / 10000,
            "z": jq_round(z * 100) / 100,
        }
        row["cell_status"] = cell_status(row["n"], row["nd"], row["z"])  # on the rounded z, as the jq
        out.append(row)
    return out


def leg_rules(leg: dict) -> List[str]:
    """Registry rules that govern a leg (order as in stage_d_leg_status.jq)."""
    rules = ["G13", "G14"]
    if leg.get("sport") == "ncaab":
        rules.append("G12")
    if leg.get("is_prop") and leg.get("sd") == "yes":
        rules.append("G06")
    if leg.get("cls") == "PROP_CEILING_NO":
        rules.append("G08")
        if leg.get("a") is not None and leg["a"] >= 0.98:
            rules.append("G03")
    if re.search("TOTAL|SPREAD|MONEYLINE", leg.get("cls") or ""):
        rules.append("G07")
    return rules


def is_pregame(leg: dict, asof: str) -> bool:
    tip, t = leg.get("tip"), leg.get("t")
    return tip is not None and ep(tip) > ep(asof) and (t is None or ep(t) < ep(tip))


def leg_gate(leg: dict, R: Dict[str, dict], asof: str) -> Dict[str, Any]:
    """Status gate for one leg: {"g": allow|shadow|block, "why": reason or None}."""
    def cond(rid: str) -> Optional[dict]:
        return (R.get(rid) or {}).get("condition")

    if not leg.get("ok"):
        return {"g": "block", "why": "G13_definition:" + "+".join(jq_alt(leg.get("reasons"), []))}
    if not is_pregame(leg, asof):
        return {"g": "block", "why": "G13_not_pregame"}
    if leg.get("sport") == "ncaab":
        return {"g": "block", "why": "G12_ncaab_excluded_on_kalshi"}
    if (leg.get("is_prop") and leg.get("sd") == "yes" and leg.get("prot")
            and cond("G06") is not None
            and jq_lt(leg.get("a"), cond("G06").get("secure_min_ask"))):
        return {"g": "shadow", "why": "G06_prot_yes_below_secure_ask"}
    if (leg.get("cls") == "PROP_CEILING_NO" and cond("G03") is not None
            and not jq_lt(leg.get("a"), cond("G03").get("no_ceiling_max_ask"))):
        return {"g": "shadow", "why": "G03_no_ceiling_at_or_above_max_ask"}
    if (cond("G13") is not None and leg.get("b") is not None
            and jq_lt(leg["b"], cond("G13").get("min_bid"))):
        return {"g": "block", "why": "G13_empty_book"}
    if (R.get("G13") or {}).get("action") == "shadow_only":
        return {"g": "shadow", "why": "G13_definition_unvalidated"}
    return {"g": "allow", "why": None}


def leg_row(leg: dict, R: Dict[str, dict], C: Dict[str, dict], asof: str) -> dict:
    """Leg shadow row, schema cla270.evidence_status.leg.v1.  p_leg is the mid, always."""
    k = "%s|%s|%s" % (leg.get("sport"), leg.get("cls"), jq_alt(leg.get("band"), "na"))
    c = C.get(k) or {}
    rules = leg_rules(leg)
    act = {rid: (R.get(rid) or {}).get("action") for rid in rules}
    g = leg_gate(leg, R, asof)
    return {
        "v": 1, "schema": LEG_SCHEMA, "asof": asof, "ticker": leg.get("tk"),
        "side": leg.get("sd"), "sport": leg.get("sport"), "series": leg.get("series"),
        "cls": leg.get("cls"), "game": leg.get("game"), "unit": leg.get("unit"),
        "player": jq_alt(leg.get("pl"), None), "ask": leg.get("a"), "bid": leg.get("b"),
        "mid": leg.get("mid"), "width": leg.get("w"),
        "quote_ts": jq_alt(leg.get("t"), None), "tip": jq_alt(leg.get("tip"), None),
        "pregame": is_pregame(leg, asof), "rule_ids": rules, "rule_actions": act,
        "citeable_rules": [r for r in rules if act[r] in ("enforce", "enforce_with_condition")],
        "no_credit_rules": [r for r in rules if act[r] in ("do_not_use", "no_credit", "shadow_only")],
        "status_gate": g["g"], "gate_reason": g["why"], "cell": k,
        "cell_status": jq_alt(c.get("cell_status"), "PENDING"),
        "cell_n": jq_alt(c.get("n"), 0), "cell_z": jq_alt(c.get("z"), None),
        "p_leg": leg.get("mid"), "p_source": "mid", "status_p_shift": 0,
        "protected_picks_required": True, "stake_usd": None,
    }


def leg_rows(rule_rows: Iterable[dict], cell_rows: Iterable[dict],
             legs: Iterable[dict], asof: str) -> List[dict]:
    R = {r["rule_id"]: r for r in rule_rows if r.get("asof") == asof}
    C = {c["cell"]: c for c in cell_rows}
    return [leg_row(leg, R, C, asof) for leg in legs]


# ---------------------------------------------------------------- CLI
def _emit(rows: Iterable[dict]) -> None:
    for r in rows:
        sys.stdout.write(json.dumps(r, separators=(",", ":"), ensure_ascii=False) + "\n")


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="CLA-270 evidence-status prototype (shadow only)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("jobs", help="raw logs + queue items -> job table")
    p.add_argument("--logs", nargs="+", required=True, help="worker*.log and runs.jsonl")
    p.add_argument("--queue-items", required=True, help="JSONL from stage_a_queue_items.jq")
    p.add_argument("--extra-events", help="JSONL of already parsed events (Freebuff adapter)")
    p.add_argument("--report-files", help="JSONL from stage_a_report_files.jq")
    p = sub.add_parser("status", help="job table -> job status rows")
    p.add_argument("--jobs", required=True)
    p.add_argument("--asof", nargs="+", required=True)
    p = sub.add_parser("rules", help="registry + job table -> rule status rows")
    p.add_argument("--registry", required=True)
    p.add_argument("--jobs", required=True)
    p.add_argument("--asof", nargs="+", required=True)
    p = sub.add_parser("legs", help="rule rows + cell table + legs -> leg shadow rows")
    p.add_argument("--rules", required=True)
    p.add_argument("--cells", required=True)
    p.add_argument("--legs", required=True)
    p.add_argument("--asof", required=True)
    a = ap.parse_args(argv)

    if a.cmd == "jobs":
        events: List[dict] = []
        for path in a.logs:
            with open(path, encoding="utf-8") as fh:
                for line in fh:
                    e = parse_event_line(line)
                    if e is not None:
                        events.append(e)
        if a.extra_events:
            events.extend(read_jsonl(a.extra_events))
        reports = read_jsonl(a.report_files) if a.report_files else None
        _emit(build_jobs(events, read_jsonl(a.queue_items), reports))
    elif a.cmd == "status":
        _emit(job_status_rows(read_jsonl(a.jobs), a.asof))
    elif a.cmd == "rules":
        with open(a.registry, encoding="utf-8") as fh:
            registry = json.load(fh)
        jobs = {j["id"]: j for j in read_jsonl(a.jobs)}
        for ts in a.asof:
            _emit(rule_status_asof(registry, jobs, ts))
    elif a.cmd == "legs":
        _emit(leg_rows(read_jsonl(a.rules), read_jsonl(a.cells), read_jsonl(a.legs), a.asof))
    return 0


if __name__ == "__main__":
    sys.exit(main())
