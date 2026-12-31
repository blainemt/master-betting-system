#!/usr/bin/env python3
"""GB200-007-R2 discovery scan: NEW NBA 80-95% real-leg variants (discovery only).

Holdout outcomes are never read or used here. Writes ledgers/summary in work dir.
"""
import json
import hashlib
import numpy as np
import pandas as pd

import common_r2 as C
from variants_r2 import build_real_variants

OUT = C.WORK


def mask_key(m):
    return hashlib.sha256(np.packbits(m.astype(np.uint8).values).tobytes()).hexdigest()[:16]


def logo_lodo(sub, edge_sign=None, owner_col="game_key"):
    """Discover-only robustness: worst leave-one-cluster-out edge & top share."""
    r = sub["hit"].values - sub["price"].values
    n = len(r)
    if n < 10:
        return {"logo_worst": None, "lodo_worst": None, "top_game_share": None, "top_date_share": None}
    g = sub["game_key"].values
    d = sub["placed_date"].values
    # leave one game out
    sums = pd.Series(r).groupby(g).sum()
    cnts = pd.Series(r).groupby(g).size()
    edges_g = (sums.sum() - sums) / (n - cnts)
    edges_d = None
    sums_d = pd.Series(r).groupby(d).sum()
    cnts_d = pd.Series(r).groupby(d).size()
    edges_d = (sums_d.sum() - sums_d) / (n - cnts_d)
    topg = float(cnts.max() / n)
    topd = float(cnts_d.max() / n)
    if edge_sign is None:
        edge_sign = np.sign(r.mean())
    def worst(edges):
        e = np.asarray(edges, dtype=float)
        if edge_sign >= 0:
            return float(e.min())
        return float(e.max())
    return {"logo_worst": worst(edges_g), "lodo_worst": worst(edges_d),
            "top_game_share": topg, "top_date_share": topd}


def main():
    real, tg, glev = C.load_real()
    band = real[C.in_band(real)].copy()
    disc = band[band["is_holdout"] == 0].copy()

    p = disc[(disc["is_prop"]) & (disc["rest_days"].notna())]
    vmeta = {
        "rest_days_match_rate": float((p["rest_s"] == p["rest_days"]).mean()),
        "b2b_match_rate": float((p["b2b_s"] == p["b2b"].astype(int)).mean()),
        "n_prop_rest_checked": int(len(p)),
        "three_in_four_derived_count": int((disc["three_in_four"] == 1).sum()),
    }

    base = C.summarize(disc, pd.Series(True, index=disc.index))

    variants = build_real_variants(disc)
    seen = {}
    rows = []
    dup_skipped = []
    nonempty = 0
    for v in variants:
        k = mask_key(v["mask"])
        if k in seen:
            dup_skipped.append({"rule": v["rule"], "same_as": seen[k]})
            continue
        seen[k] = v["rule"]
        s = C.summarize(disc, v["mask"])
        if s["n"] == 0:
            continue
        nonempty += 1
        rows.append({
            "variant_id": f"R2D{len(rows)+1:03d}",
            "sport": "nba",
            "rule": v["rule"],
            "family": v["family"],
            "mask_key": k,
            **{k2: s[k2] for k2 in ("n", "games", "dates", "hits", "hit", "price", "edge",
                                    "wilson_lo", "p_game", "p_date", "p_binom", "p_cons",
                                    "fold_n_valid", "fold_same_sign", "fold_min_edge", "fold_stable")},
            "fold1_n": s["folds"][1]["n"], "fold1_edge": s["folds"][1]["edge"],
            "fold2_n": s["folds"][2]["n"], "fold2_edge": s["folds"][2]["edge"],
            "fold3_n": s["folds"][3]["n"], "fold3_edge": s["folds"][3]["edge"],
            "direction": "keep" if s["edge"] > 0 else ("avoid" if s["edge"] < 0 else "flat"),
        })

    led = pd.DataFrame(rows)
    m = len(led)
    qv, bh = C.bh_pass(led["p_cons"].values, q=0.10)
    led["bh_q"] = qv
    led["bh_pass_q10"] = bh
    led["bonferroni_pass"] = led["p_cons"].values <= (0.05 / m if m else 1.0)
    led["bonferroni_alpha"] = 0.05 / m if m else None

    led.to_csv(f"{OUT}/discovery_ledger.csv", index=False)
    with open(f"{OUT}/real_variants_ledger.jsonl", "w") as f:
        for rec in led.to_dict("records"):
            f.write(json.dumps(C.clean_json(rec)) + "\n")

    # pre-declared candidate pool: n>=30, games>=8, |edge|>=1pp, fold_stable; top 20 by p_cons
    crit = (led["n"] >= 30) & (led["games"] >= 8) & (led["edge"].abs() >= 0.01) & (led["fold_stable"])
    cand_pool = led[crit].sort_values("p_cons").head(20).copy()

    # red-team diagnostics on R1 top candidates + new top candidates (discovery only)
    rt_defs = [
        ("R1: price 0.80-0.85 & start_rate<=0.5", (disc["price"] < 0.85) & (disc["base_start_rate_l10"] <= 0.5)),
        ("R1: price 0.80-0.85 & base_l5_min<25", (disc["price"] < 0.85) & (disc["base_l5_min"] < 25)),
        ("R1: base_start_rate_l10<=0.5", disc["base_start_rate_l10"] <= 0.5),
        ("R1: three_in_four & rest_days==2", (disc["three_in_four"] == 1) & (disc["rest_days"] == 2)),
        ("R1: prot==True", disc["prot"] == True),
        ("R1: min_trend>=+5", disc["min_trend"] >= 5),
        ("R1: abs_spread>=12 & prop_pts", (disc["abs_spread"] >= 12) & (disc["mtype"] == "prop_pts")),
        ("R1: b2b & opp_b2b", (disc["b2b"] == True) & (disc["opp_b2b"] == True)),
    ]
    rt_rows = []
    for name, mask in rt_defs:
        sub = disc[mask.fillna(False).astype(bool)]
        s = C.summarize(disc, mask.fillna(False).astype(bool))
        rob = logo_lodo(sub, np.sign(s["edge"]) if s["edge"] else None)
        props = sub[sub["is_prop"] == True]
        games = sub[sub["is_prop"] != True]
        rt_rows.append({
            "rule": name, "n": s["n"], "games": s["games"], "dates": s["dates"],
            "hit": s["hit"], "price": s["price"], "edge": s["edge"], "p_cons": s["p_cons"],
            "fold_stable": s["fold_stable"], **rob,
            "prop_n": len(props), "prop_edge": None if len(props) == 0 else float(props["hit"].mean() - props["price"].mean()),
            "game_n": len(games), "game_edge": None if len(games) == 0 else float(games["hit"].mean() - games["price"].mean()),
            "date_min": sub["placed_date"].min() if len(sub) else None,
            "date_max": sub["placed_date"].max() if len(sub) else None,
        })
    rt = pd.DataFrame(rt_rows)
    rt.to_csv(f"{OUT}/redteam_r1_candidates_discovery.csv", index=False)

    top_p = led.sort_values("p_cons").head(30)
    summary = {
        "meta": {
            "sport": "nba", "band": [C.BAND_LO, C.BAND_HI],
            "n_discovery_band": int(len(disc)),
            "n_discovery_games": int(disc["game_key"].nunique()),
            "n_discovery_dates": int(disc["placed_date"].nunique()),
            "n_holdout_band": int((band["is_holdout"] == 1).sum()),
            "fold_cuts": list(C.FOLD_CUTS),
            "fold_counts": {str(k): int(v) for k, v in disc["fold"].value_counts().sort_index().items()},
            "schedule_validation": vmeta,
            "variants_defined": len(variants),
            "duplicate_masks_skipped": len(dup_skipped),
            "variants_nonempty_tested": int(m),
        },
        "baseline_discovery": {k: base[k] for k in
                               ("n", "games", "dates", "hits", "hit", "price", "edge",
                                "wilson_lo", "p_game", "p_date", "p_binom", "p_cons")},
        "bh_q10_pass_count": int(led["bh_pass_q10"].sum()),
        "bonferroni_pass_count": int(led["bonferroni_pass"].sum()),
        "bonferroni_alpha": 0.05 / m if m else None,
        "fold_stable_count": int(led["fold_stable"].sum()),
        "bh_pass_rules": led.loc[led["bh_pass_q10"], ["variant_id", "rule", "family", "n", "games",
                                                       "hit", "price", "edge", "p_cons", "bh_q",
                                                       "fold_stable"]].to_dict("records"),
        "candidate_pool_count": int(len(cand_pool)),
        "candidate_pool_ids": cand_pool["variant_id"].tolist(),
        "top30_by_p_cons": top_p[["variant_id", "rule", "family", "n", "games", "hit", "price",
                                  "edge", "p_cons", "bh_q", "fold_stable", "fold_same_sign",
                                  "fold_n_valid"]].to_dict("records"),
        "redteam_r1_discovery": rt_rows,
    }
    with open(f"{OUT}/discovery_summary.json", "w") as f:
        json.dump(C.clean_json(summary), f, indent=1)

    print(f"baseline disc n={base['n']} hit={base['hit']:.4f} price={base['price']:.4f} edge={base['edge']*100:+.2f}c p_cons={base['p_cons']:.3f}")
    print(f"defined={len(variants)} unique_nonempty={m} BH_pass={int(led['bh_pass_q10'].sum())} Bonf={int(led['bonferroni_pass'].sum())} fold_stable={int(led['fold_stable'].sum())}")
    print("\nTop 20 by p_cons:")
    print(top_p.head(20)[["variant_id", "rule", "n", "games", "hit", "price", "edge", "p_cons", "bh_q", "fold_stable", "fold_same_sign"]].to_string(index=False))
    print("\nCandidate pool (n>=30, games>=8, |edge|>=1pp, fold-stable):")
    print(cand_pool[["variant_id", "rule", "n", "games", "hit", "price", "edge", "p_cons", "bh_q"]].to_string(index=False))
    print("\nRed-team R1 discovery diagnostics:")
    print(rt[["rule", "n", "edge", "p_cons", "logo_worst", "lodo_worst", "prop_edge", "game_edge"]].to_string(index=False))


if __name__ == "__main__":
    main()
