#!/usr/bin/env python3
"""Zero-token cost-per-study report for research lanes.

Joins available per-study usage logs to queue items and verdicts:
  * OpenCode: research/freebuff_runs/logs/opencode_<id>.log (step-finish tokens and recorded cost,
    one "start" line per attempt, so retries are counted).
  * Spool shadow: research/spool_shadow/cost_log.jsonl (estimated dollars per call). This is a
    forecasting shadow test, not a queue study, so it is reported separately.
  * Freebuff: session logs under research/freebuff_runs/logs/ are checked for token or cost fields.
Freebuff subscription usage and Grok Bot credits are not recorded per study in these logs.

Writes research/ideas/cost_per_study.md unless --stdout is given. Reads text logs and queue.json only.
Never opens any database.
"""
import argparse
import collections
import glob
import json
import os
import re
import sys
from datetime import datetime

ROOT = "/workspace/master-betting"
LOGS = os.path.join(ROOT, "research/freebuff_runs/logs")
QUEUE = os.path.join(ROOT, "research/freebuff_runs/queue/queue.json")
SPOOL = os.path.join(ROOT, "research/spool_shadow/cost_log.jsonl")
OUT = os.path.join(ROOT, "research/ideas/cost_per_study.md")
DONE = {"completed", "done_opencode", "done"}
BT = chr(96)


def norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def verdict_of(item):
    for k in ("verified_verdict", "verdict"):
        v = item.get(k)
        if not v:
            continue
        raw = str(v).upper().replace("_", " ")
        # Drop "EDGE=FALSE" / "DEPLOYABLE FIX=FALSE" flags so they are not read as verdicts.
        u = re.sub(r"(DEPLOYABLE FIX|EDGE)\s*=\s*(TRUE|FALSE)", lambda m: m.group(0) if m.group(2) == "TRUE" else " ", raw)
        if re.search(r"DEPLOYABLE FIX\s*=\s*TRUE", u):
            return "DEPLOYABLE FIX"
        if re.search(r"EDGE\s*=\s*TRUE", u):
            return "EDGE"
        label = re.split(r"[(;|]", u, 1)[0]
        if "NO EDGE" in label or "NO CERTIFIED EDGE" in label:
            return "NO EDGE"
        if "INCONCLUSIVE" in label or "TOO SHORT" in label:
            return "INCONCLUSIVE"
        if "DEPLOYABLE FIX" in label:
            return "DEPLOYABLE FIX"
        if re.search(r"EDGE", label):
            return "EDGE"
        if "NO EDGE" in u:
            return "NO EDGE"
        if "INCONCLUSIVE" in u:
            return "INCONCLUSIVE"
        return "OTHER"
    return None


def report_verdict(path):
    if not path:
        return None
    p = path if os.path.isabs(path) else os.path.join(ROOT, path)
    if not os.path.isfile(p) or p.endswith((".db", "-wal", "-shm")):
        return None
    try:
        with open(p, errors="replace") as f:
            head = f.read(6000)
    except OSError:
        return None
    m = re.search(r"verdict\s*:?\s*\**\s*([^\n]{0,80})", head, re.I)
    if not m:
        return None
    return verdict_of({"verdict": m.group(1)})


def parse_opencode(path):
    attempts = 0
    steps = 0
    cost = 0.0
    tok = collections.Counter()
    with open(path, errors="replace") as f:
        for line in f:
            if line.startswith("=====") and " start " in line:
                attempts += 1
                continue
            if not line.startswith("{"):
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            part = d.get("part") or {}
            if part.get("type") != "step-finish":
                continue
            steps += 1
            cost += float(part.get("cost") or 0)
            t = part.get("tokens") or {}
            for k in ("input", "output", "reasoning"):
                tok[k] += t.get(k) or 0
            c = t.get("cache") or {}
            tok["cache_read"] += c.get("read") or 0
            tok["cache_write"] += c.get("write") or 0
    tok["total"] = tok["input"] + tok["output"] + tok["reasoning"] + tok["cache_read"] + tok["cache_write"]
    return {"attempts": attempts, "steps": steps, "cost": cost, "tokens": dict(tok)}


def freebuff_log_fields():
    files = [p for p in glob.glob(os.path.join(LOGS, "*.log")) if not os.path.basename(p).startswith("opencode_")]
    with_usage = 0
    for p in files:
        try:
            with open(p, "rb") as f:
                data = f.read().decode("utf-8", "replace")
        except OSError:
            continue
        if re.search(r'"(cost|tokens|total_tokens|prompt_tokens)"\s*:', data) or re.search(r"\b(tokens used|total tokens|cost_usd)\b", data, re.I):
            with_usage += 1
    return len(files), with_usage


def spool():
    if not os.path.isfile(SPOOL):
        return None
    calls = 0
    cost = 0.0
    tokens = 0
    with open(SPOOL) as f:
        for line in f:
            try:
                d = json.loads(line)
            except ValueError:
                continue
            calls += 1
            cost += float(d.get("est_cost_usd") or 0)
            tokens += (d.get("prompt_tokens") or 0) + (d.get("completion_tokens") or 0)
    saved = 0
    for p in glob.glob(os.path.join(ROOT, "research/spool_shadow/forecasts/*.jsonl")):
        with open(p) as f:
            saved += sum(1 for l in f if l.strip())
    return {"calls": calls, "cost": cost, "tokens": tokens, "saved_forecasts": saved}


def fmt_int(n):
    return "{:,}".format(int(round(n)))


def code(s):
    return BT + s + BT


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stdout", action="store_true", help="print instead of writing research/ideas/cost_per_study.md")
    a = ap.parse_args()

    q = json.load(open(QUEUE))
    items = q["items"] if isinstance(q, dict) else q
    by_norm = {}
    for it in items:
        by_norm.setdefault(norm(it.get("id")), it)

    rows = []
    unmatched = []
    for p in sorted(glob.glob(os.path.join(LOGS, "opencode_*.log"))):
        base = os.path.basename(p)[len("opencode_"):-4]
        if base in ("cron", "daemon"):
            continue
        u = parse_opencode(p)
        it = by_norm.get(norm(base))
        if it is None:
            unmatched.append((base, u))
            continue
        v = verdict_of(it) or report_verdict(it.get("output_report"))
        rows.append({"id": it.get("id"), "status": it.get("status"), "verdict": v, **u})

    completed = [r for r in rows if r["status"] in DONE]
    verified = [r for r in completed if r["verdict"] in ("EDGE", "DEPLOYABLE FIX")]
    vc = collections.Counter(r["verdict"] or "no verdict recorded" for r in completed)

    def sums(rs):
        return {"n": len(rs), "attempts": sum(r["attempts"] for r in rs),
                "tokens": sum(r["tokens"].get("total", 0) for r in rs), "cost": sum(r["cost"] for r in rs)}

    s_all, s_done, s_ver = sums(rows), sums(completed), sums(verified)
    retried = [r for r in rows if r["attempts"] > 1]
    fb_total, fb_usage = freebuff_log_fields()
    sp = spool()
    now = datetime.now().strftime("%b %d, %Y %I:%M %p PT")

    L = ["# Cost per verified study", "",
         "Generated %s by %s (zero tokens). Recorded values only; nothing is estimated from prices." % (now, code("research/ideas/cost_per_study.py")),
         "", "## Headline", ""]
    if s_done["n"]:
        L.append("- OpenCode studies with a log and a completed queue status: **%d**. Recorded cost: **$%.4f**. Tokens: **%s** (input + output + reasoning + cache read/write), including retries." % (s_done["n"], s_done["cost"], fmt_int(s_done["tokens"])))
        L.append("- Of those, verdict EDGE or DEPLOYABLE FIX: **%d**. Tokens spent on those studies alone: %s." % (s_ver["n"], fmt_int(s_ver["tokens"])))
        if s_ver["n"]:
            L.append("- Tokens per verified result (all completed-study tokens, including studies that found nothing, divided by verified results): **%s**." % fmt_int(s_done["tokens"] / s_ver["n"]))
            L.append("- Recorded dollars per verified result: **$%.4f**." % (s_done["cost"] / s_ver["n"]))
        else:
            L.append("- No completed logged study has an EDGE or DEPLOYABLE FIX verdict, so cost per verified result is undefined.")
        L.append("- Mean tokens per completed logged study: %s. Mean attempts per logged study: %.2f; %d of %d logged studies had more than one attempt." % (fmt_int(s_done["tokens"] / s_done["n"]), s_all["attempts"] / max(1, s_all["n"]), len(retried), s_all["n"]))
    else:
        L.append("- No completed OpenCode study could be joined to a log.")
    L.append("- Dollar cost is recorded as $0 in these OpenCode logs because the runs used free-tier models. That is the recorded value, not a claim that the work had no subscription cost. Freebuff and Grok Bot usage is not recorded per study here.")
    L.append("")
    L.append("## Verdicts of completed logged studies")
    L.append("")
    for k, n in vc.most_common():
        L.append("- %s: %d" % (k, n))
    L.append("")
    L.append("Verdict comes from queue.json verified_verdict or verdict, otherwise from the first verdict line of the study report. \"Verified\" here means the recorded verdict is EDGE or DEPLOYABLE FIX; blind_recompute.py is not re-run.")
    L.append("")
    L.append("## Per-study table (OpenCode logs)")
    L.append("")
    L.append("| Study | Status | Verdict | Attempts (log starts) | Steps | Tokens | Recorded cost |")
    L.append("|---|---|---|---|---|---|---|")
    for r in sorted(rows, key=lambda r: str(r["id"])):
        L.append("| %s | %s | %s | %d | %d | %s | $%.4f |" % (r["id"], r["status"], r["verdict"] or "-", r["attempts"], r["steps"], fmt_int(r["tokens"].get("total", 0)), r["cost"]))
    L.append("")
    if unmatched:
        L.append("OpenCode logs not matched to a queue id: " + ", ".join("%s (%s tokens)" % (b, fmt_int(u["tokens"].get("total", 0))) for b, u in unmatched) + ".")
        L.append("")
    L.append("## Sources and gaps")
    L.append("")
    L.append("- OpenCode logs matched to queue items: %d. Attempts are counted from each log's start lines, so retries and model fallbacks are included." % len(rows))
    L.append("- Freebuff session logs checked: %d; logs containing token or cost fields: %d. %s" % (fb_total, fb_usage, "No per-study Freebuff cost is available." if fb_usage == 0 else "Those matches are incidental (OpenCode-style .oc.log cron logs, or scripts quoting estimated_cost_usd), not a per-study Freebuff cost record. No per-study Freebuff cost is available."))
    if sp:
        per = sp["cost"] / sp["saved_forecasts"] if sp["saved_forecasts"] else 0
        L.append("- Spool shadow (not a queue study): %d recorded calls, %s tokens, estimated $%.4f, %d saved forecasts, about $%.6f estimated per saved forecast. Forecast accuracy is not graded here." % (sp["calls"], fmt_int(sp["tokens"]), sp["cost"], sp["saved_forecasts"], per))
    L.append("- Not opened: any database, including the OpenCode database, which has WAL/SHM files.")
    L.append("")
    text = "\n".join(L)
    if a.stdout:
        print(text)
    else:
        with open(OUT, "w") as f:
            f.write(text)
        print("wrote", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
