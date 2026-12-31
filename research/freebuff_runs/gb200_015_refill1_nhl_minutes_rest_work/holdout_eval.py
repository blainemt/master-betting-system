#!/usr/bin/env python3
"""Single holdout scoring pass for frozen GB200-015 refill1 rules.

Reads frozen_rules.json (discovery-only), evaluates each rule ONCE on is_holdout==1
NHL 80-95% real distinct legs, applies the pre-declared verdict rule, writes holdout_eval.json.
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd

import common_nhl as C
import scan_family1_real as F1

WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_015_refill1_nhl_minutes_rest_work")


def apply_clauses(B, clauses):
    m = np.ones(len(B), dtype=bool)
    for cl in clauses:
        f = cl["feature"]
        op = cl["op"]
        v = cl["value"]
        if f not in B.columns:
            return np.zeros(len(B), dtype=bool)
        s = B[f]
        if op == "==":
            m &= (s.astype(str).values == str(v))
        elif op == "in":
            m &= s.astype(str).isin([str(x) for x in v]).values
        elif op == "between":
            m &= ((s >= v[0]) & (s <= v[1])).values
        else:
            raise ValueError(op)
    return m


def main():
    manifest = json.loads((WORK / "frozen_rules.json").read_text())
    d = F1.enrich_real().reset_index(drop=True)
    F = F1.make_feats(d)
    B = pd.concat([d, F], axis=1)
    hold = B[B.is_holdout == 1].copy().reset_index(drop=True)
    disc = B[B.is_holdout == 0].copy().reset_index(drop=True)

    base_hold = C.cluster_stats(hold, "y", "game_key")
    base_disc = C.cluster_stats(disc, "y", "game_key")

    out_rules = []
    for r in manifest["rules"]:
        spec = r["holdout_spec"]
        typ = spec.get("type")
        if typ == "baseline":
            m = np.ones(len(hold), dtype=bool)
            md = np.ones(len(disc), dtype=bool)
        elif typ == "clauses":
            m = apply_clauses(hold, spec["clauses"])
            md = apply_clauses(disc, spec["clauses"])
        elif typ == "role_probe":
            m = np.zeros(len(hold), dtype=bool)
            md = np.zeros(len(disc), dtype=bool)
        else:
            raise ValueError(typ)
        h = C.cluster_stats(hold[m], "y", "game_key")
        dd = C.cluster_stats(disc[md], "y", "game_key")
        fd = r["discovery"]
        if h["n"] < 10 or h["games"] < 3:
            verdict = "INCONCLUSIVE"
        else:
            same_dir = (np.sign(h["edge"]) == np.sign(fd["edge"])) and (abs(h["edge"]) >= 0.005)
            if fd["bh_pass"] and fd["fold_stable"] and same_dir:
                verdict = "CONFIRMED"
            else:
                verdict = "NOT CONFIRMED"
        out_rules.append({
            **{k: r[k] for k in ("variant_id", "role", "family", "rule", "direction")},
            "discovery": fd, "discovery_recheck": {k: dd[k] for k in
                                                   ("n", "hits", "hit", "price", "edge", "p2", "games")},
            "holdout": {k: h[k] for k in ("n", "hits", "hit", "price", "edge", "p2", "p_cons", "p_binom", "games", "wilson_lo")},
            "verdict": verdict,
            "confirmed_requirements": {
                "discovery_bh_pass": bool(fd["bh_pass"]),
                "discovery_fold_stable": bool(fd["fold_stable"]),
                "holdout_evaluable": bool(h["n"] >= 10 and h["games"] >= 3),
                "holdout_same_dir_ge_0p5pp": bool(h["n"] > 0 and np.sign(h["edge"]) == np.sign(fd["edge"])
                                                   and abs(h["edge"]) >= 0.005),
            },
        })

    hp = [x["holdout"]["p_cons"] if x["holdout"]["p_cons"] is not None else np.nan for x in out_rules]
    bh = C.bh_pass(np.array([p if np.isfinite(p) else np.nan for p in hp], float), q=0.10)
    for x, b in zip(out_rules, bh):
        x["holdout_bh_pass_q10"] = bool(b)

    cands = [x for x in out_rules if x["role"] == "candidate"]
    vc = {}
    for x in cands:
        vc[x["verdict"]] = vc.get(x["verdict"], 0) + 1
    fam_vc = {}
    for x in cands:
        fam_vc.setdefault(x["family"], {})
        fam_vc[x["family"]][x["verdict"]] = fam_vc[x["family"]].get(x["verdict"], 0) + 1

    result = {
        "lane": "GB200-015-refill1", "sport": "nhl", "band": [0.80, 0.95],
        "holdout_scored_once": True,
        "baseline_discovery": {k: base_disc[k] for k in ("n", "games", "hit", "price", "edge", "p2")},
        "baseline_holdout": {k: base_hold[k] for k in
                             ("n", "games", "hit", "price", "edge", "p2", "wilson_lo")},
        "holdout_dates": sorted(hold.placed_date.unique().tolist()),
        "holdout_market_mix": hold.mtype2.value_counts().to_dict(),
        "n_frozen_rules": len(out_rules),
        "n_candidates": len(cands),
        "candidate_verdict_counts": vc,
        "candidate_verdict_counts_by_family": fam_vc,
        "holdout_bh_q10_pass_rules": [x["variant_id"] for x in out_rules if x["holdout_bh_pass_q10"]],
        "rules": out_rules,
    }
    (WORK / "holdout_eval.json").write_text(json.dumps(result, indent=1, default=str))
    print(f"baseline discovery n={base_disc['n']} hit={base_disc['hit']} price={base_disc['price']} edge={base_disc['edge']}")
    print(f"baseline holdout n={base_hold['n']} games={base_hold['games']} hit={base_hold['hit']} "
          f"price={base_hold['price']} edge={base_hold['edge']} p={base_hold['p2']}")
    print("holdout market mix:", result["holdout_market_mix"], "dates:", result["holdout_dates"])
    print("candidate verdict counts:", vc, "by family:", fam_vc)
    print("holdout BH q10 pass:", len(result["holdout_bh_q10_pass_rules"]), "of", len(out_rules))
    print("\nCandidates scored on holdout:")
    for x in cands:
        ddx, h = x["discovery"], x["holdout"]
        print(f"{x['variant_id']} {x['family']:12s} {x['direction']:5s} {x['rule'][:55]:55s} "
              f"| D n={ddx['n']:4d} hit={ddx['hit']:.4f} edge={ddx['edge']*100:+6.2f}c "
              f"| H n={h['n']:3d} g={h['games']:2d} hit={h['hit'] if h['hit'] is not None and h['hit']==h['hit'] else 'NA'} "
              f"edge={(h['edge']*100 if h['edge']==h['edge'] else float('nan')):+6.2f}c | {x['verdict']}")
    print("\nReferences scored on holdout:")
    for x in out_rules:
        if x["role"] != "reference":
            continue
        h = x["holdout"]
        print(f"{x['variant_id']} {x['family']:14s} {x['rule'][:48]:48s} "
              f"| D n={x['discovery']['n']:4d} edge={x['discovery']['edge']*100:+6.2f}c "
              f"| H n={h['n']:3d} g={h['games']:2d} edge={(h['edge']*100 if h['edge']==h['edge'] else float('nan')):+6.2f}c | {x['verdict']}")


if __name__ == "__main__":
    main()
