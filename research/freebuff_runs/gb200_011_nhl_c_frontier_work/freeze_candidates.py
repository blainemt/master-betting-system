#!/usr/bin/env python3
"""Freeze GB200-011 candidate frontier shapes before reading holdout."""
import hashlib, json
from pathlib import Path

WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_011_nhl_c_frontier_work")
cands = json.load(open(WORK / "candidates_discovery.json"))
manifest = {
    "study": "GB200-011 C_frontier NHL",
    "frozen_utc": "2026-12-29",
    "holdout_start": "2026-12-28",
    "discovery_source": "real_distinct_legs NHL is_holdout==0 pregame live!=True",
    "candidate_count": len(cands),
    "candidates_sha256": hashlib.sha256(open(WORK / "candidates_discovery.json", "rb").read()).hexdigest(),
    "verdict_rule": {
        "CONFIRMED": "discovery BH q<=0.10 AND 3/3 folds edge+ AND holdout leg-level floor/band edge>=0 AND holdout independent-slate tickets n>=10 AND holdout P(zero miss)>=discovery-0.05",
        "NOT CONFIRMED": "holdout leg-level floor/band edge<-0.03 with n_legs>=20, OR holdout combo P0 < 0.5*discovery P0 with combo n>=10, OR holdout independent-slate tickets all miss (P0=0, n>=1, discovery P0>=0.5)",
        "INCONCLUSIVE": "otherwise (in particular, holdout has only 2 slates so independent-slate n<=2)",
    },
    "candidates": [
        {k: r.get(k) for k in ["candidate_bucket", "source", "policy", "rank", "floor", "band", "k",
                               "n_tickets", "p_zero_miss", "mean_implied", "median_payout", "edge",
                               "folds_tested", "folds_edge_pos", "p_cons", "q_bh_edge"]}
        for r in cands
    ],
}
with open(WORK / "frozen_manifest.json", "w") as f:
    json.dump(manifest, f, indent=1)
print("frozen", len(cands), "candidates sha", manifest["candidates_sha256"][:16])
