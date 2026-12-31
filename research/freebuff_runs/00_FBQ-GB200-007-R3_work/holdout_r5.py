#!/usr/bin/env python3
"""Single frozen-rule holdout scoring pass for GB200-007-R3 (Dec 28-29 holdout).

Reads frozen_rules.json (SHA-256 verified) and scores each frozen candidate and
reference ONCE on is_holdout==1 rows. No tuning.
"""
import hashlib
import json

import numpy as np
import pandas as pd

import common_r5 as C
from variants_r5 import build_real_variants
from freeze_r5 import ref_rules, verdict

OUT = C.WORK


def main():
    raw = open(f"{OUT}/frozen_rules.json", "rb").read()
    sha = hashlib.sha256(raw).hexdigest()
    frozen = json.loads(raw)
    exp = open(f"{OUT}/frozen_rules.sha256").read().strip()
    assert sha == exp, "frozen_rules sha mismatch"

    real, tg, glev = C.load_real()
    band = real[C.in_band(real)]
    hold = band[band["is_holdout"] == 1].copy()

    # rebuild rule masks directly on holdout rows (aligned to hold.index)
    vs = {v["rule"]: v["mask"] for v in build_real_variants(hold)}
    refs = ref_rules(hold)

    rows = []
    missing = []
    for r in frozen["candidates"]:
        m = vs.get(r["rule"])
        if m is None:
            missing.append(r["rule"])
            continue
        s = C.summarize(hold, pd.Series(m, index=hold.index))
        rows.append({
            "group": "candidate", "id": r["id"], "sport": "nba", "rule": r["rule"],
            "discovery_n": r["discovery_n"], "discovery_hit": r["discovery_hit"],
            "discovery_price": r["discovery_price"], "discovery_edge": r["discovery_edge"],
            "discovery_p_cons": r["discovery_p_cons"], "discovery_bh_pass": r["discovery_bh_pass"],
            "fold_stable": r["fold_stable"],
            "holdout_n": s["n"], "holdout_games": s["games"], "holdout_hits": s["hits"],
            "holdout_hit": s["hit"], "holdout_price": s["price"], "holdout_edge": s["edge"],
            "holdout_p_cons": s["p_cons"],
        })
    for r in frozen["references"]:
        m = refs[r["id"]]["mask"]
        s = C.summarize(hold, pd.Series(m, index=hold.index))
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

    with open(f"{OUT}/multiple_testing_ledger_007r3.jsonl", "a") as f:
        for r in df.to_dict("records"):
            f.write(json.dumps(C.clean_json(
                {"lane": "GB200-007-R3", "group": f"holdout_{r['group']}", **r})) + "\n")

    print("holdout baseline:", {k: out["holdout_baseline"][k] for k in
                                ("n", "games", "hit", "price", "edge", "p_cons")})
    print("verdict counts:", out["verdict_counts"], "candidate:", out["candidate_verdict_counts"])
    print("holdout BH passes:", out["holdout_bh_pass_count"], "missing:", missing)
    print(df[["group", "id", "rule", "discovery_edge", "fold_stable", "holdout_n", "holdout_games",
              "holdout_hit", "holdout_price", "holdout_edge", "verdict"]].to_string(index=False))


if __name__ == "__main__":
    main()
