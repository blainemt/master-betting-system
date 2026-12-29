#!/usr/bin/env python3
"""Inspect u704 series and field coverage for in-play rows (no outcomes beyond Dec 26 exist in u704)."""
import json, collections
U = "/workspace/master-betting/research/claude_architect/reports/CLA-704_scripts/u704.jsonl"
R = [json.loads(l) for l in open(U)]
ip = [r for r in R if r["lead"] < 0]
print("in-play", len(ip), "with ask", sum(1 for r in ip if r["a"] is not None), "with hit", sum(1 for r in ip if r["hit"] is not None))
print("mnow cov ip", sum(1 for r in ip if r["mnow"] is not None), "pm_pre cov ip", sum(1 for r in ip if r["pm_pre"] is not None))
print(collections.Counter((r["ser"], r["s"]) for r in ip).most_common(40))
print(collections.Counter(r["ser"] for r in R).most_common(60))
ex = [r for r in ip if r["mnow"] is not None][:5]
for r in ex:
    print(r)
print(max(r["d"] for r in R))
