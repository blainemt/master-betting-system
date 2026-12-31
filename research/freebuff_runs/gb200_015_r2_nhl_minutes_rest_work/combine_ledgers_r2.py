#!/usr/bin/env python3
"""Combine GB200-015 R2 (refill pass 3) family ledgers and apply BH/Bonferroni."""
import json
import numpy as np
import pandas as pd
import common_r2 as C

WORK = C.WORK
FILES = [
    ("real_r2new", "ledger_family1_real_r2.csv"),
    ("role_r2new", "ledger_family2_role_r2.csv"),
    ("hist_realvig_r2new", "ledger_family3_fs_r2.csv"),
    ("kalshi_r2new", "ledger_family4_kalshi_r2.csv"),
]


def main():
    frames = []
    per = {}
    for fam, fn in FILES:
        L = pd.read_csv(f"{WORK}/{fn}")
        L["family"] = fam
        frames.append(L)
        valid = L.p_cons.notna()
        per[fam] = {
            "n_variants": int(len(L)), "n_valid_p": int(valid.sum()),
            "bh_p_cons": int(C.bh_pass(L.loc[valid, "p_cons"].values, q=0.10).sum()),
            "bonf_p_cons": int((L.loc[valid, "p_cons"].values < 0.05 / max(int(valid.sum()), 1)).sum()),
            "bh_p2_cluster_only": int(C.bh_pass(L.loc[valid, "p2"].fillna(1.0).values, q=0.10).sum()),
        }
    Cmb = pd.concat(frames, ignore_index=True)
    valid = Cmb.p_cons.notna()
    m = int(valid.sum())
    Cmb["combined_bh_p_cons"] = False
    Cmb.loc[valid, "combined_bh_p_cons"] = C.bh_pass(Cmb.loc[valid, "p_cons"].values, q=0.10)
    Cmb["combined_bonf_p_cons"] = Cmb.p_cons < (0.05 / max(m, 1))
    Cmb["combined_bh_p2"] = False
    Cmb.loc[valid, "combined_bh_p2"] = C.bh_pass(Cmb.loc[valid, "p2"].fillna(1.0).values, q=0.10)
    Cmb.to_csv(f"{WORK}/combined_ledger_r2.csv", index=False)
    summary = {
        "lane": "GB200-015-R2-refill3",
        "total_variants": int(len(Cmb)),
        "n_valid_p": m,
        "combined": {
            "bh_p_cons": int(Cmb.combined_bh_p_cons.sum()),
            "bonf_p_cons": int(Cmb.combined_bonf_p_cons.sum()),
            "bonf_alpha": 0.05 / max(m, 1),
            "bh_p2_cluster_only": int(Cmb.combined_bh_p2.sum()),
        },
        "per_family": per,
    }
    json.dump(summary, open(f"{WORK}/combined_summary_r2.json", "w"), indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
