#!/usr/bin/env python3
"""Combine R3 family ledgers: BH q=0.10 and Bonferroni within family and combined."""
import json
import numpy as np
import pandas as pd
import common_r3 as C

WORK = C.WORK
fam_files = [("real_r3new", "ledger_family1_real_r3.csv"),
             ("role_r3new", "ledger_family2_role_r3.csv"),
             ("hist_realvig_r3new", "ledger_family3_fs_r3.csv"),
             ("kalshi_r3new", "ledger_family4_kalshi_r3.csv")]


def main():
    parts = []
    summ = {}
    for fam, fn in fam_files:
        try:
            d = pd.read_csv(f"{WORK}/{fn}")
        except Exception as e:
            print("skip", fn, e)
            continue
        d["family"] = fam
        parts.append(d)
        summ[fam] = {"n_variants": int(len(d)),
                     "bh_pass_p_cons": int(d.bh_pass.sum()) if "bh_pass" in d else 0,
                     "bonf_pass_p_cons": int(d.bonf_pass.sum()) if "bonf_pass" in d else 0,
                     "min_p_cons": float(d.p_cons.min()) if len(d) else None,
                     "min_p_rule": d.loc[d.p_cons.idxmin(), "rule"] if len(d) else None}
    L = pd.concat(parts, ignore_index=True)
    valid = L.p_cons.notna()
    L["combined_bh_p_cons"] = False
    L.loc[valid, "combined_bh_p_cons"] = C.bh_pass(L.loc[valid, "p_cons"].values, q=0.10)
    L["combined_bonf_p_cons"] = L.p_cons < (0.05 / max(int(valid.sum()), 1))
    L.to_csv(f"{WORK}/combined_ledger_r3.csv", index=False)
    summary = {
        "lane": "GB200-015-R3", "sport": "nhl", "band": [0.80, 0.95],
        "total_new_variants": int(len(L)), "valid_p": int(valid.sum()),
        "combined_bh_q10_pass": int(L.combined_bh_p_cons.sum()),
        "combined_bonf_pass": int(L.combined_bonf_p_cons.sum()),
        "combined_bonf_alpha": 0.05 / max(int(valid.sum()), 1),
        "families": summ,
        "top_combined": L.sort_values("p_cons").head(20)[
            ["family", "rule", "n", "hit", "price", "edge", "p_cons", "fold_stable",
             "bh_pass", "combined_bh_p_cons"]].to_dict("records"),
    }
    json.dump(summary, open(f"{WORK}/combined_summary_r3.json", "w"), indent=1, default=str)
    print(json.dumps({k: v for k, v in summary.items() if k != "top_combined"}, indent=1, default=str))
    print(L.sort_values("p_cons").head(12)[
        ["family", "rule", "n", "hit", "price", "edge", "p_cons", "fold_stable"]].to_string())


if __name__ == "__main__":
    main()
