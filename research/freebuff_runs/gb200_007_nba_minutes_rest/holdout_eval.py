#!/usr/bin/env python3
"""Single holdout scoring pass for frozen GB200-007 rules.

Reads frozen_rules.json (created from discovery only), evaluates each frozen
rule on is_holdout==1 NBA 80-95% legs, applies the pre-declared verdict rule
and writes eval_frozen_holdout.json. Run once.
"""
import json
import numpy as np
import pandas as pd

import common as C
from variants import build_variants

OUT = C.WORK


def main():
    with open(f"{OUT}/frozen_rules.json") as f:
        manifest = json.load(f)
    df = C.load_real()
    band = df[C.in_band(df)].copy()
    hold = band[band["is_holdout"] == 1].copy()
    disc_df = band[band["is_holdout"] == 0].copy()

    h_vars = {v["rule"]: v["mask"] for v in build_variants(hold)}
    d_vars = {v["rule"]: v["mask"] for v in build_variants(disc_df)}
    base_hold = C.summarize(hold, pd.Series(True, index=hold.index))
    base_disc = C.summarize(disc_df, pd.Series(True, index=disc_df.index))

    out_rules = []
    for r in manifest["rules"]:
        rule = r["rule"]
        if rule not in h_vars:
            raise SystemExit(f"Rule not in grid: {rule}")
        h = C.summarize(hold, h_vars[rule])
        d = C.summarize(disc_df, d_vars[rule])
        fd = r["discovery"]
        if h["n"] < 10 or h["games"] < 3:
            verdict = "INCONCLUSIVE"
        else:
            same_dir = (np.sign(h["edge"]) == np.sign(fd["edge"])) and (abs(h["edge"]) >= 0.005)
            if fd["bh_pass_q10"] and fd["fold_stable"] and same_dir:
                verdict = "CONFIRMED"
            else:
                verdict = "NOT CONFIRMED"
        out_rules.append({
            "variant_id": r["variant_id"], "role": r["role"], "rule": rule,
            "family": r["family"], "direction": r["direction"],
            "discovery": fd,
            "discovery_recheck": d,
            "holdout": h,
            "verdict": verdict,
            "confirmed_requirements": {
                "discovery_bh_pass_q10": bool(fd["bh_pass_q10"]),
                "discovery_fold_stable": bool(fd["fold_stable"]),
                "holdout_n_ge_10_and_games_ge_3": bool(h["n"] >= 10 and h["games"] >= 3),
                "holdout_same_direction_ge_0p5pp": bool(
                    h["n"] > 0 and np.sign(h["edge"]) == np.sign(fd["edge"]) and abs(h["edge"]) >= 0.005),
            },
        })

    hp = [x["holdout"]["p_cons"] for x in out_rules]
    qv, bh = C.bh_pass(hp, q=0.10)
    for x, q, b in zip(out_rules, qv, bh):
        x["holdout_bh_q"] = float(q)
        x["holdout_bh_pass_q10"] = bool(b)

    cands = [x for x in out_rules if x["role"] == "candidate"]
    verdict_counts = {}
    for x in cands:
        verdict_counts[x["verdict"]] = verdict_counts.get(x["verdict"], 0) + 1

    result = {
        "lane": "GB200-007",
        "sport": "nba",
        "band": [C.BAND_LO, C.BAND_HI],
        "holdout_scored_once": True,
        "baseline_discovery": {k: base_disc[k] for k in ("n", "games", "hit", "price", "edge", "p_cons")},
        "baseline_holdout": {k: base_hold[k] for k in ("n", "games", "dates", "hit", "price", "edge",
                                                       "p_cons", "p_game", "p_date", "p_binom")},
        "n_frozen_rules": len(out_rules),
        "n_candidates": len(cands),
        "candidate_verdict_counts": verdict_counts,
        "holdout_bh_q10_pass_rules": [x["variant_id"] for x in out_rules if x["holdout_bh_pass_q10"]],
        "rules": out_rules,
    }
    with open(f"{OUT}/eval_frozen_holdout.json", "w") as f:
        json.dump(C.clean_json(result), f, indent=1)

    print(f"holdout band n={base_hold['n']} games={base_hold['games']} hit={base_hold['hit']:.4f} "
          f"price={base_hold['price']:.4f} edge={base_hold['edge']*100:+.2f}c p_cons={base_hold['p_cons']:.3f}")
    print(f"holdout BH q10 pass: {len(result['holdout_bh_q10_pass_rules'])} of {len(out_rules)} frozen rules")
    print("candidate verdict counts:", verdict_counts)
    print("\nFrozen candidates scored on holdout:")
    for x in cands:
        d, h = x["discovery"], x["holdout"]
        print(f"{x['variant_id']} {x['direction']:5s} {x['rule'][:48]:48s} "
              f"| D n={d['n']:4d} hit={d['hit']:.4f} edge={d['edge']*100:+6.2f}c "
              f"| H n={h['n']:3d} g={h['games']:2d} hit={h['hit'] if h['hit'] is None else round(h['hit'],4)} "
              f"price={h['price'] if h['price'] is None else round(h['price'],4)} "
              f"edge={None if h['edge'] is None else round(h['edge']*100,2)}c | {x['verdict']}")
    print("\nReference rules scored on holdout:")
    for x in out_rules:
        if x["role"] != "reference":
            continue
        d, h = x["discovery"], x["holdout"]
        print(f"{x['variant_id']} {x['rule'][:48]:48s} "
              f"| D n={d['n']:4d} hit={d['hit']:.4f} price={d['price']:.4f} edge={d['edge']*100:+6.2f}c "
              f"| H n={h['n']:3d} g={h['games']:2d} hit={None if h['hit'] is None else round(h['hit'],4)} "
              f"price={None if h['price'] is None else round(h['price'],4)} "
              f"edge={None if h['edge'] is None else round(h['edge']*100,2)}c | {x['verdict']}")


if __name__ == "__main__":
    main()
