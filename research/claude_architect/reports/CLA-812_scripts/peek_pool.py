#!/usr/bin/env python3
"""Peek at pool and rung structure (prices only, no outcomes)."""
import glob
import json
import os

POOL = "/workspace/master-betting/data/prewarm_pool"
p = json.load(open(os.path.join(POOL, "pool_20261228T1155.json")))
pp = [l for l in p["legs"] if l["kind"] == "prot_prop"]
print(json.dumps(pp[0])[:1800])
tt = [l for l in p["legs"] if l["kind"] == "team_total"]
print(json.dumps(tt[0])[:1500])
for k in ["generated_pt", "slate_dates", "date_tokens", "pool_by_type", "prob_source_counts", "tail_vet_dropped", "dropped"]:
    print(k, json.dumps(p.get(k))[:600])
for f in sorted(glob.glob(os.path.join(POOL, "pool_202612*.json")))[-26:]:
    q = json.load(open(f))
    print(os.path.basename(f), q["generated_pt"], q.get("date_tokens"), len(q["legs"]))
for r in ("100X", "250X", "500X", "1000X"):
    q = json.load(open(os.path.join(POOL, "rung_%s.json" % r)))
    print(r, q["generated_pt"], q["n_legs"], q["posted_mult"], q["joint_best_p"], q["protected_picks"], q["paper_only"])
