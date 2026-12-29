#!/usr/bin/env python3
"""Upgrade #3: validate that a research queue brief contains the 5 required harness sections.

Usage
  python3 validate_queue_brief.py <prompt.txt> [more.txt ...] [--strict] [--json] [--queued-only]
  python3 validate_queue_brief.py --all [--strict] [--json] [--include-launched]

Required brief sections / signals
  1. Objective / Hypothesis      - what is being tested and the expected direction
  2. Data & Fixed Split          - named data sources AND a fixed chronological/walk-forward OOS split
  3. Output Artifacts            - report/metrics paths the worker must write
  4. Pass/Fail Gate              - verdict labels or an explicit metric + threshold / CI rule for done
  5. Hard Limits                 - read-only DBs, no live orders, no secrets, local commits only

Default mode accepts equivalent wording used by existing briefs (e.g. "## Concrete Research Plan",
"## Deliverables", "Verdict: EDGE / NO EDGE", "walk-forward OOS"). --strict requires an explicit
heading for each of the 5 sections.

Exit 0 = every checked brief passes; 1 = at least one brief fails (fix hints printed); 2 = usage error.
Read-only: never modifies prompts or queue.json.
"""
import argparse
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
QUEUE_DIR = os.path.join(HERE, "queue")

HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})\s*(.+?)\s*#*\s*$")

SECTIONS = [
    {
        "id": "objective_hypothesis",
        "name": "Objective / Hypothesis",
        "strict": r"\b(objective|hypothesis|hypotheses|goal|question)\b",
        "heading": r"\b(objective|hypothesis|hypotheses|goal|problem|parent findings|motivation|question|source)\b",
        "body": r"(^|\n)\s*(GOAL|OBJECTIVE|HYPOTHESIS)\s*:|\b(hypothes[ie]s|objective|test whether|whether|goal is|aims? to|we test|evaluate whether)\b",
        "hint": "add '## Objective' or '## Hypothesis' stating exactly what is tested and the expected direction "
                "(e.g. 'Hypothesis: X improves OOS Brier vs the market by >= 0.002').",
    },
    {
        "id": "data_fixed_split",
        "name": "Data & Fixed Split",
        "strict": r"\bdata\b.*\b(split|walk[- ]forward|oos|out[- ]of[- ]sample)\b|\b(split|walk[- ]forward)\b.*\bdata\b",
        "heading": r"\bdata\b",
        "body": r"(\.db\b|data/|research/|\.parquet|\.csv|\.jsonl|dataset|odds_hist|kalshi)",
        "extra": r"(walk[- ]forward|chronolog|out[- ]of[- ]sample|\boos\b|hold[- ]?out|held[- ]out|forward test|"
                 r"season[- ]by[- ]season|train(ing)? (on|seasons?)|prior seasons|test (season|period|fold))",
        "hint": "add '## Data & Fixed Split' naming the input files/DBs (read-only) and the FIXED chronological "
                "split, e.g. 'train 2023-24 + 2024-25 -> test 2025-26; hold out Dec 2026; walk-forward by season'.",
    },
    {
        "id": "output_artifacts",
        "name": "Output Artifacts",
        "strict": r"\b(output|outputs|artifacts?|deliverables?)\b",
        "heading": r"\b(output|outputs|artifacts?|deliverables?)\b",
        "body": r"(research/freebuff_runs/[\w./-]+\.(md|json|csv|parquet)|\bdeliverables?\b|output_report)",
        "hint": "add '## Output Artifacts' listing exact paths: report research/freebuff_runs/<id>_<slug>.md, "
                "metrics research/freebuff_runs/<id>_<slug>.json, and the per-row predictions CSV/parquet "
                "(p_model, p_market, outcome, date) so frozen_evaluator.py / blind_recompute.py can re-grade it.",
    },
    {
        "id": "pass_fail_gate",
        "name": "Pass/Fail Gate",
        "strict": r"\b(pass\s*/\s*fail|pass[- ]fail|acceptance|success criteri|gate|evaluation|verdict)\b",
        "heading": r"\b(pass\s*/\s*fail|acceptance|success criteri|gate|evaluation|verdict)\b",
        "body": r"(verdict\s*:?\s*.*(EDGE|DEPLOYABLE|NO EDGE|INCONCLUSIVE)|\b(EDGE|DEPLOYABLE FIX|NO EDGE|INCONCLUSIVE)\b.*\b(EDGE|NO EDGE|INCONCLUSIVE)\b|"
                r"pass\s*/\s*fail|passes if|fails if|acceptance criteri|success criteri|95\s*%\s*(bootstrap\s*)?ci|"
                r"bh[- ]correct|benjamini|holm|n\s*>=?\s*\d+)",
        "hint": "add '## Pass/Fail Gate' with the rule for done, e.g. 'PASS (EDGE) only if OOS fee-adjusted ROI > 0 "
                "with 95% CI lower bound > 0, BH q <= 0.05, n >= 50, and blind_recompute.py exits PROMOTE_OK; "
                "otherwise NO EDGE / INCONCLUSIVE'.",
    },
    {
        "id": "hard_limits",
        "name": "Hard Limits",
        "strict": r"\b(hard limits|limits|constraints|non[- ]negotiable|rules)\b",
        "heading": r"\b(hard limits|limits|constraints|non[- ]negotiable|must obey)\b",
        "body": r"\bnever\b",
        "extra": r"(master\.db|read[- ]only|mode=ro|live (kalshi|orders?)|secrets?|api keys?|git push|local git commits)",
        "hint": "add '## NON-NEGOTIABLE HARD LIMITS (MUST OBEY)': read-only SQLite only; never touch master.db, pm.db, "
                "snapshots.db or WAL files; never place/modify live orders or RFQs; never print secrets; "
                "local git commits only (never push).",
    },
]



COS064_GUARDRAILS = [
    {
        "id": "cos064_no_translated_main_fair",
        "name": "CoS-064 Guardrail 1 (No translated_main_fair synthetic-ask ROI)",
        "pattern": r"translated_main_fair",
        "hint": "explicitly ban translated_main_fair (fair == ask zero-vig synthetic rows) from ROI/EDGE claims; require real-vig consensus_main or real Kalshi asks.",
    },
    {
        "id": "cos064_et_slate_date_f3",
        "name": "CoS-064 Guardrail 2 (ET slate_date join + multi-date Dec-2026 F3)",
        "pattern": r"slate_date.*quote_time_log|quote_time_log.*slate_date",
        "hint": "explicitly require ET slate_date vs UTC box-score date joins and full multi-date quote_time_log + results.jsonl (15+ dates) Dec-2026 F3.",
    },
    {
        "id": "cos064_shadow_quotes_maker_sim",
        "name": "CoS-064 Guardrail 3 (shadow_quotes.db fill-conditional maker sim)",
        "pattern": r"shadow_quotes\.db.*(ask_crosses_bid_pretip|adverse[- ]selection|fill[- ]conditional)|(ask_crosses_bid_pretip|adverse[- ]selection|fill[- ]conditional).*shadow_quotes\.db",
        "hint": "explicitly require shadow_quotes.db fill-conditional maker simulation (E[y | ask_crosses_bid_pretip]) for any maker-ROI claim.",
    },
]

def parse_headings(text):
    heads = []
    for i, line in enumerate(text.splitlines()):
        m = HEADING_RE.match(line)
        if m:
            heads.append((i, m.group(2).strip()))
    return heads


def check_brief(path, strict=False):
    with open(path, errors="replace") as f:
        text = f.read()
    heads = parse_headings(text)
    head_text = " | ".join(h for _, h in heads)
    results = []
    for s in SECTIONS:
        ok = False
        how = None
        if strict:
            if re.search(s["strict"], head_text, re.I):
                ok, how = True, "explicit heading"
        else:
            if re.search(s["heading"], head_text, re.I):
                if "extra" in s:
                    if re.search(s["extra"], text, re.I) and (s["id"] != "data_fixed_split" or re.search(s["body"], text, re.I)):
                        ok, how = True, "heading + content"
                else:
                    ok, how = True, "heading"
            if not ok:
                body_ok = re.search(s["body"], text, re.I) is not None
                if "extra" in s:
                    body_ok = body_ok and re.search(s["extra"], text, re.I) is not None
                if body_ok:
                    ok, how = True, "content signal"
        missing_detail = None
        if not ok and not strict and s["id"] == "data_fixed_split":
            has_data = re.search(s["body"], text, re.I) is not None
            has_split = re.search(s["extra"], text, re.I) is not None
            if has_data and not has_split:
                missing_detail = "data sources named, but no fixed chronological/walk-forward OOS split stated"
            elif has_split and not has_data:
                missing_detail = "split stated, but no data sources/files named"
        results.append({"section": s["name"], "ok": ok, "how": how,
                        "hint": None if ok else (missing_detail + ". " if missing_detail else "") + s["hint"]})
    if strict:
        for g in COS064_GUARDRAILS:
            g_ok = re.search(g["pattern"], text, re.I | re.S) is not None
            results.append({"section": g["name"], "ok": g_ok, "how": "CoS-064 guardrail" if g_ok else None,
                            "hint": None if g_ok else g["hint"]})
    if len(text.strip()) < 200:
        results.append({"section": "Brief length", "ok": False, "how": None,
                        "hint": "brief is under 200 characters; write a complete brief."})
    return {"file": path, "strict": strict, "result": "PASS" if all(r["ok"] for r in results) else "FAIL",
            "sections": results, "headings": [h for _, h in heads]}


def queued_prompt_files(include_launched=False):
    files = sorted(glob.glob(os.path.join(QUEUE_DIR, "*.txt")))
    if include_launched:
        files += sorted(glob.glob(os.path.join(QUEUE_DIR, "launched", "*.txt")))
    return files


def main(argv=None):
    ap = argparse.ArgumentParser(description="Validate research queue briefs (5 required harness sections).")
    ap.add_argument("prompts", nargs="*")
    ap.add_argument("--all", action="store_true", help="check every queue/*.txt")
    ap.add_argument("--include-launched", action="store_true", help="with --all, also check queue/launched/*.txt")
    ap.add_argument("--strict", action="store_true", help="require explicit headings for all 5 sections")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    files = list(a.prompts)
    if a.all:
        files += queued_prompt_files(a.include_launched)
    if not files:
        ap.print_help()
        return 2
    reports = []
    for p in files:
        if not os.path.isfile(p):
            reports.append({"file": p, "result": "FAIL", "sections": [{"section": "file", "ok": False, "hint": "file not found"}]})
            continue
        reports.append(check_brief(p, a.strict))
    if a.json:
        print(json.dumps(reports, indent=2))
    else:
        for r in reports:
            miss = [s["section"] for s in r["sections"] if not s["ok"]]
            print("%s %s%s" % (r["result"], os.path.relpath(r["file"], os.path.dirname(HERE)) if os.path.isabs(r["file"]) else r["file"],
                               ("  missing: " + ", ".join(miss)) if miss else ""))
            for s in r["sections"]:
                if not s["ok"]:
                    print("   FIX [%s]: %s" % (s["section"], s["hint"]))
        n_fail = sum(1 for r in reports if r["result"] != "PASS")
        print("summary: %d checked, %d pass, %d fail%s" % (len(reports), len(reports) - n_fail, n_fail,
                                                        " (strict)" if a.strict else ""))
    return 0 if all(r["result"] == "PASS" for r in reports) else 1


if __name__ == "__main__":
    sys.exit(main())

