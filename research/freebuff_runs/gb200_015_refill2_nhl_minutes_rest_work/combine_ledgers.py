#!/usr/bin/env python3
"""Combine refill2 family ledgers; apply combined BH q=0.10 and Bonferroni on p_cons."""
import json
import numpy as np
import pandas as pd
import common2 as C

WORK = C.WORK
files = {
    "real_new2": "ledger_family1_real.csv",
    "role_probe2": "ledger_family2_role.csv",
    "hist_realvig2": "ledger_family3_fs.csv",
    "kalshi_new2": "ledger_family4_kalshi.csv",
}
frames = []
for fam, fn in files.items():
    L = pd.read_csv(f"{WORK}/{fn}")
    L["family"] = fam
    frames.append(L)
A = pd.concat(frames, ignore_index=True)
valid = A.p_cons.notna()
A["bh_pass_combined"] = False
A.loc[valid, "bh_pass_combined"] = C.bh_pass(A.loc[valid, "p_cons"].values, q=0.10)
A["bonf_pass_combined"] = A.p_cons < (0.05 / max(int(valid.sum()), 1))
A.to_csv(f"{WORK}/multiple_testing_ledger_refill2.csv", index=False)
A.to_json(f"{WORK}/multiple_testing_ledger_refill2.jsonl", orient="records", lines=True)

out = {"n_variants_total": int(len(A)), "n_valid_p": int(valid.sum()),
       "combined_bh_p_cons": int(A.bh_pass_combined.sum()),
       "combined_bonf_p_cons": int(A.bonf_pass_combined.sum()),
       "combined_bonf_alpha": 0.05 / max(int(valid.sum()), 1),
       "combined_bh_cluster_only": int(C.bh_pass(A.p2.fillna(1).values, q=0.10).sum()),
       "families": {}}
for fam, g in A.groupby("family"):
    out["families"][fam] = {
        "n_variants": int(len(g)),
        "bh_p_cons": int(g.bh_pass.sum()),
        "bonf_p_cons": int(g.bonf_pass.sum()),
        "bh_cluster_only": int(C.bh_pass(g.p2.fillna(1).values, q=0.10).sum()),
        "fold_stable": int(g.fold_stable.fillna(False).sum()),
        "fold_stable_big": int(((g.fold_stable == True) & (g.edge.abs() >= 0.015) &
                                (g.n >= 40) & (g.games >= 8)).sum()),
        "min_p_cons": float(g.p_cons.min()),
        "min_p_cons_rule": str(g.loc[g.p_cons.idxmin(), "rule"]),
    }
json.dump(out, open(f"{WORK}/combined_summary_refill2.json", "w"), indent=2, default=str)
print(json.dumps(out, indent=2, default=str))
