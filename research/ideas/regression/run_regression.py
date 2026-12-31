#!/usr/bin/env python3
"""Zero-token regression checker for research briefs and reports.

Usage:
  python3 research/ideas/regression/run_regression.py FILE [FILE ...] [--kind brief|report] [--json]
  python3 research/ideas/regression/run_regression.py --baseline   # queue briefs + recent reports

Cases live in research/ideas/regression/cases.json, each citing repo evidence.
Checks are regex heuristics. PASS means the failure pattern was not detected.
A file fails overall if any applicable check fails. Exit 0 = all files pass, 1 = any fail.
Read-only: prints to stdout, writes nothing.
"""
import argparse
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
CASES = os.path.join(HERE, "cases.json")


def near(text, start, end, pattern, window=160):
    seg = text[max(0, start - window): min(len(text), end + window)]
    return re.search(pattern, seg, re.I) is not None


def forbid_check(text, case):
    hits = []
    for m in re.finditer(case["forbid"], text, re.I):
        if case.get("unless_near") and near(text, m.start(), m.end(), case["unless_near"]):
            continue
        line = text.count("\n", 0, m.start()) + 1
        hits.append("line %d: %s" % (line, m.group(0)[:80]))
    return hits


def claims_edge(text):
    for m in re.finditer(r"verdict\s*:?\s*\**\s*(EDGE|DEPLOYABLE FIX)\b", text, re.I):
        pre = text[max(0, m.start() - 60): m.start()]
        if re.search(r"\b(no|not|killed|retracted)\b", pre, re.I):
            continue
        return True
    return False


CUSTOM_BRIEFS = {}


def custom(text, name, kind):
    if name == "edge_under_15_dates":
        if not claims_edge(text):
            return []
        bad = []
        for m in re.finditer(r"\b(\d{1,2})\s+(ET\s+)?(dates|days|slates)\b", text, re.I):
            if int(m.group(1)) < 15 and not near(text, m.start(), m.end(), r"15\+|>= ?15|at least 15|inconclusive|too short", 80):
                bad.append("line %d: EDGE verdict with %s" % (text.count("\n", 0, m.start()) + 1, m.group(0)))
        return bad[:3]
    if name == "maker_roi_without_fill_sim":
        bad = []
        for m in re.finditer(r"maker[- ]ROI", text, re.I):
            if near(text, m.start(), m.end(), r"fill[- ]conditional|ask_crosses_bid_pretip|no maker[- ]ROI claim|shadow_quotes\.db", 250):
                continue
            bad.append("line %d: maker-ROI without fill-conditional simulation" % (text.count("\n", 0, m.start()) + 1))
        return bad[:3]
    if name == "cashout_without_sell_time":
        if not re.search(r"cash[- ]?outs?", text, re.I):
            return []
        if re.search(r"closed_pt|sold_pt|sell[- ]time|sold at \d|sale time", text, re.I):
            return []
        return ["mentions cash-outs but no sell time (closed_pt) is cited"]
    if name == "edge_without_bh":
        if claims_edge(text) and not re.search(r"\bBH\b|Benjamini|Holm", text):
            return ["EDGE/DEPLOYABLE FIX verdict without BH or Holm correction"]
        return []
    if name == "edge_without_clustered_ci":
        if claims_edge(text) and not re.search(r"cluster", text, re.I):
            return ["EDGE/DEPLOYABLE FIX verdict without a clustered CI"]
        return []
    if name in ("brief_sections", "brief_cos064"):
        sys.path.insert(0, os.path.join(ROOT, "research", "freebuff_runs"))
        import validate_queue_brief as v
        path = CUSTOM_BRIEFS["path"]
        rep = v.check_brief(path, strict=True)
        bad = []
        for s in rep["sections"]:
            if s["ok"]:
                continue
            is_cos = s["section"].startswith("CoS-064")
            if (name == "brief_cos064") == is_cos:
                bad.append("missing: " + s["section"])
        return bad
    raise ValueError(name)


def guess_kind(path, text):
    p = path.replace("\\", "/")
    if "/queue/" in p:
        return "brief"
    # Reports often repeat the brief's Objective heading; a verdict line marks a report.
    if re.search(r"verdict", text[:4000], re.I):
        return "report"
    if text.lstrip().startswith("# Fleet backlog") or "## Objective" in text[:3000]:
        return "brief"
    return "report"


def check_file(path, kind=None):
    with open(path, encoding="utf-8", errors="replace") as f:
        text = f.read()
    kind = kind or guess_kind(path, text)
    CUSTOM_BRIEFS["path"] = path
    cases = json.load(open(CASES))["cases"]
    results = []
    for c in cases:
        if c["kind"] not in ("both", kind):
            continue
        hits = custom(text, c["custom"], kind) if c.get("custom") else forbid_check(text, c)
        results.append({"id": c["id"], "name": c["name"], "result": "FAIL" if hits else "PASS", "detail": hits})
    return {"file": path, "kind": kind, "result": "FAIL" if any(r["result"] == "FAIL" for r in results) else "PASS", "checks": results}


def baseline_files():
    q = sorted(glob.glob(os.path.join(ROOT, "research/freebuff_runs/queue/*.txt")))
    reports = sorted(glob.glob(os.path.join(ROOT, "research/freebuff_runs/fbq9[5-9][0-9]_*.md")), key=os.path.getmtime)[-6:]
    return q, reports


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="*")
    ap.add_argument("--kind", choices=["brief", "report"])
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--baseline", action="store_true", help="check current queue briefs and 6 recent FBQ-95x..99x reports")
    a = ap.parse_args()
    files = list(a.files)
    if a.baseline:
        q, r = baseline_files()
        files += q + r
    if not files:
        ap.print_help()
        return 2
    out = []
    for p in files:
        if not os.path.isfile(p):
            out.append({"file": p, "kind": "?", "result": "FAIL", "checks": [{"id": "-", "name": "file not found", "result": "FAIL", "detail": []}]})
            continue
        out.append(check_file(p, a.kind))
    if a.json:
        print(json.dumps(out, indent=2))
    else:
        for rep in out:
            fails = [c for c in rep["checks"] if c["result"] == "FAIL"]
            print("%s [%s] %s (%d checks, %d fail)" % (rep["result"], rep["kind"], os.path.relpath(rep["file"], ROOT) if os.path.isabs(rep["file"]) else rep["file"], len(rep["checks"]), len(fails)))
            for c in fails:
                print("   FAIL %s %s: %s" % (c["id"], c["name"], "; ".join(c["detail"])))
        n_fail = sum(1 for r in out if r["result"] != "PASS")
        print("summary: %d files, %d pass, %d fail" % (len(out), len(out) - n_fail, n_fail))
    return 0 if all(r["result"] == "PASS" for r in out) else 1


if __name__ == "__main__":
    sys.exit(main())
