#!/usr/bin/env python3
"""Single frozen-rule scoring pass on the untouched holdout (is_holdout==1).

Frozen in frozen_rules.json (sha256) before any holdout outcome was read in this
refill3 stream. Disclosure: this is the 4th lane look at the Dec 28-29 holdout.
"""
import json

import numpy as np
import pandas as pd

import common_r4 as C
from variants_r4 import build_real_variants
from freeze_r4 import ref_rules

OUT = C.WORK


def verdict(rec):
    hn = rec["holdout_n"]
    hg = rec["holdout_games"]
    if hn < 10 or hg < 3:
        return "INCONCLUSIVE"
    if (rec.get("discovery_bh_pass", False) and rec.get("fold_stable", False)
            and rec["holdout_edge"] is not None
            and np.sign(rec["holdout_edge"]) == np.sign(rec["discovery_edge"])
            and abs(rec["holdout_edge"]) >= 0.005):
        return "CONFIRMED"
    return "NOT CONFIRMED"


def main():
    real, tg, glev = C.load_real()
    band = real[C.in_band(real)]
    hold = band[band["is_holdout"] == 1].copy()
    frozen = json.load(open(f"{OUT}/frozen_rules.json"))
    variants = {v["rule"]: v["mask"] for v in build_real_variants(hold)}
    refs = ref_rules(hold)

    rows, missing = [], []
    for c in frozen["candidates"]:
        m = variants.get(c["rule"])
        if m is None:
            missing.append(c["rule"])
            continue
        s = C.summarize(hold, pd.Series(m, index=hold.index), min_fold_n=5)
        rows.append({
            "group": "candidate", "id": c["id"], "sport": "nba", "rule": c["rule"],
            "discovery_n": c["discovery_n"], "discovery_hit": c["discovery_hit"],
            "discovery_price": c["discovery_price"], "discovery_edge": c["discovery_edge"],
            "discovery_p_cons": c["discovery_p_cons"], "discovery_bh_pass": c["discovery_bh_pass"],
            "fold_stable": c["fold_stable"],
            "holdout_n": s["n"], "holdout_games": s["games"], "holdout_hits": s["hits"],
            "holdout_hit": s["hit"], "holdout_price": s["price"], "holdout_edge": s["edge"],
            "holdout_p_cons": s["p_cons"],
        })
    for r in frozen["references"]:
        m = refs[r["id"]]["mask"]
        s = C.summarize(hold, pd.Series(m, index=hold.index), min_fold_n=5)
        rows.append({
            "group": "reference", "id": r["id"], "sport": "nba", "rule": r["rule"],
            "discovery_n": r["discovery_n"], "discovery_hit": r["discovery_hit"],
            "discovery_price": r["discovery_price"], "discovery_edge": r["discovery_edge"],
            "discovery_p_cons": r["discovery_p_cons"], "discovery_bh_pass": False,
            "fold_stable": r["fold_stable"],
            "holdout_n": s["n"], "holdout_games": s["games"], "holdout_hits": s["hits"],
            "holdout_hit": s["hit"], "holdout_price": s["price"], "holdout_edge": s["edge"],
            "holdout_p_cons": s["p_cons"],
        })
    df = pd.DataFrame(rows)
    qv, ranked, bh = C.bh_pass(df["holdout_p_cons"].values, q=0.10)
    df["holdout_bh_q"] = qv
    df["holdout_bh_pass"] = bh
    df["verdict"] = [verdict(r) for r in df.to_dict("records")]
    df.to_csv(f"{OUT}/holdout_ledger.csv", index=False)

    hbase = C.summarize(hold, pd.Series(True, index=hold.index))
    out = {
        "holdout_date_range": [str(hold["placed_date"].min()), str(hold["placed_date"].max())],
        "holdout_n": int(len(hold)), "holdout_games": int(hold["game_key"].nunique()),
        "holdout_dates": int(hold["placed_date"].nunique()),
        "holdout_baseline": {k: hbase[k] for k in ("n", "games", "dates", "hits", "hit", "price",
                                                   "edge", "wilson_lo", "p_cons")},
        "holdout_bh_pass_count": int(df["holdout_bh_pass"].sum()),
        "verdict_counts": df["verdict"].value_counts().to_dict(),
        "candidate_verdict_counts": df[df.group == "candidate"]["verdict"].value_counts().to_dict(),
        "missing_candidate_rules": missing,
        "rules": df.to_dict("records"),
    }
    with open(f"{OUT}/eval_frozen_holdout.json", "w") as f:
        json.dump(C.clean_json(out), f, indent=1)

    with open(f"{OUT}/multiple_testing_ledger_007r2_refill3.jsonl", "a") as f:
        for r in df.to_dict("records"):
            f.write(json.dumps(C.clean_json(
                {"lane": "GB200-007-R2-refill3", "group": f"holdout_{r['group']}", **r})) + "\n")

    print("holdout baseline:", {k: out["holdout_baseline"][k] for k in
                                ("n", "games", "hit", "price", "edge", "p_cons")})
    print("verdict counts:", out["verdict_counts"], "candidate:", out["candidate_verdict_counts"])
    print("holdout BH passes:", out["holdout_bh_pass_count"], "missing:", missing)
    print(df[["group", "id", "rule", "discovery_edge", "fold_stable", "holdout_n", "holdout_games",
              "holdout_hit", "holdout_price", "holdout_edge", "verdict"]].to_string(index=False))


if __name__ == "__main__":
    main()
