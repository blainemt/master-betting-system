#!/usr/bin/env python3
"""CLA-016 read-only: summarize claude_architect queue.json + runs.jsonl.

NEVER RUN. python3 was denied in the authoring session (see report finding B4-b #1), so this
script is untested. The report's numbers were produced with jq/grep/wc and hand arithmetic
(Appendix B). Run this only to cross-check the Claude-tier counts; it opens no database.
"""
import json, sys, collections, statistics as st
BASE = "/workspace/master-betting/research/claude_architect/"
q = json.load(open(BASE + "queue.json"))
print("queue meta:", dict((k, v) for k, v in q.items() if k != "items"))
items = q["items"]
print("n items:", len(items))
print("status:", collections.Counter(i.get("status") for i in items))
print("kind:", collections.Counter(i.get("kind") for i in items))
for it in sorted(items, key=lambda x: x["id"]):
    print(it["id"], "p%s" % it.get("priority"), it.get("kind"), it.get("status"),
          "att=%s" % it.get("attempts"), it.get("model"), it.get("effort"),
          "mt=%s" % it.get("max_turns"), it.get("last_outcome"), it.get("last_duration_s"),
          it.get("completed_pt") or it.get("updated_pt"), "|", (it.get("title") or "")[:80])
print()
print("=== runs.jsonl ===")
runs = []
for line in open(BASE + "runs.jsonl"):
    line = line.strip()
    if line:
        runs.append(json.loads(line))
print("n records:", len(runs), collections.Counter(r.get("event") for r in runs))
for r in runs:
    keep = dict((k, r.get(k)) for k in ("ts_pt", "event", "id", "model", "effort", "outcome", "rc", "duration_s",
                                        "num_turns", "total_cost_usd", "report_written", "salvaged_from_final_text",
                                        "models_used", "permission_denials", "reason", "timed_out", "stop_reason",
                                        "backoff_until_pt", "worker") if r.get(k) is not None)
    print(json.dumps(keep))
