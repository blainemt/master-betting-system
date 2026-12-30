#!/usr/bin/env python3
"""GB200-007 discovery scan on NBA 80-95% real Kalshi ticket legs (discovery only).

No holdout outcome is read or used here. Writes discovery_variants_ledger.jsonl,
discovery_ledger.csv and discovery_summary.json in this work directory.
"""
import json
import numpy as np
import pandas as pd

import common as C
from variants import build_variants

OUT = C.WORK


def main():
    df = C.load_real()
    band = df[C.in_band(df)].copy()
    disc = band[band["is_holdout"] == 0].copy()

    # --- schedule validation on discovery band prop legs ---
    p = disc[(disc["is_prop"]) & (disc["rest_days"].notna())]
    rest_match = float((p["rest_s"] == p["rest_days"]).mean())
    b2b_match = float((p["b2b"].astype(int) == p["b2b_s"]).mean())

    n_sched_games = int(pd.read_parquet(C.SCHED)["season_type"].eq(2).sum())
    meta = {
        "sport": "nba",
        "band": [C.BAND_LO, C.BAND_HI],
        "n_total_nba_all": int(len(df)),
        "n_total_nba_band": int(len(band)),
        "n_discovery_band": int(len(disc)),
        "n_holdout_band": int((band["is_holdout"] == 1).sum()),
        "n_discovery_games": int(disc["game_key"].nunique()),
        "n_discovery_dates": int(disc["placed_date"].nunique()),
        "price_eq_095_nba": {"discovery": int(((df["price"] == 0.95) & (df["is_holdout"] == 0) & (df["sport"] == "nba")).sum()),
                              "holdout": int(((df["price"] == 0.95) & (df["is_holdout"] == 1)).sum())},
        "fold_cuts": list(C.FOLD_CUTS),
        "fold_counts": {str(k): int(v) for k, v in disc["fold"].value_counts().sort_index().to_dict().items()},
        "fold_date_ranges": {
            "1": [disc.loc[disc.fold == 1, "placed_date"].min(), disc.loc[disc.fold == 1, "placed_date"].max()],
            "2": [disc.loc[disc.fold == 2, "placed_date"].min(), disc.loc[disc.fold == 2, "placed_date"].max()],
            "3": [disc.loc[disc.fold == 3, "placed_date"].min(), disc.loc[disc.fold == 3, "placed_date"].max()],
        },
        "schedule_source": C.SCHED,
        "schedule_validation_prop_band_discovery": {
            "rest_days_match_rate": rest_match,
            "b2b_match_rate": b2b_match,
            "n_prop_rest_checked": int(len(p)),
            "n_schedule_regular_games_loaded": n_sched_games,
        },
        "three_in_four_definition": "team has >=3 regular-season games in the 4-day window ending on the ET game slate date (today + prior 3 days)",
        "holdout_untouched": True,
    }

    base = C.summarize(disc, pd.Series(True, index=disc.index))
    variants = build_variants(disc)
    rows = []
    for i, v in enumerate(variants, 1):
        s = C.summarize(disc, v["mask"])
        if s["n"] == 0:
            continue
        rows.append({
            "variant_id": f"D{i:03d}",
            "sport": "nba",
            "rule": v["rule"],
            "family": v["family"],
            **{k: s[k] for k in ("n", "games", "dates", "hits", "hit", "price", "edge",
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

    # save ledgers
    led.to_csv(f"{OUT}/discovery_ledger.csv", index=False)
    with open(f"{OUT}/discovery_variants_ledger.jsonl", "w") as f:
        for rec in led.to_dict("records"):
            f.write(json.dumps(C.clean_json(rec)) + "\n")

    # pre-declared candidate selection preview (discovery only; no holdout)
    cand_pool = led[(led["n"] >= 30) & (led["games"] >= 8) & (led["edge"].abs() >= 0.01) &
                    (led["fold_stable"])].copy()
    cand_pool = cand_pool.sort_values("p_cons").head(20)

    # top summaries
    top_p = led.sort_values("p_cons").head(25)
    summary = {
        "meta": meta,
        "baseline_discovery_band": {k: base[k] for k in
                                    ("n", "games", "dates", "hits", "hit", "price", "edge",
                                     "wilson_lo", "p_game", "p_date", "p_binom", "p_cons")},
        "variants_tested": int(m),
        "bh_q10_pass_count": int(led["bh_pass_q10"].sum()),
        "bonferroni_pass_count": int(led["bonferroni_pass"].sum()),
        "bonferroni_alpha": 0.05 / m if m else None,
        "bh_pass_rules": led.loc[led["bh_pass_q10"], ["variant_id", "rule", "family", "n", "games",
                                                       "hit", "price", "edge", "p_cons", "bh_q",
                                                       "fold_stable"]].to_dict("records"),
        "fold_stable_count": int(led["fold_stable"].sum()),
        "top25_by_p_cons": top_p[["variant_id", "rule", "family", "n", "games", "hit", "price",
                                  "edge", "p_cons", "bh_q", "fold_stable", "fold_same_sign",
                                  "fold_n_valid"]].to_dict("records"),
        "candidate_pool_criteria": {
            "n_min": 30, "games_min": 8, "abs_edge_min": 0.01, "fold_stable": True,
            "max_candidates": 20, "rank": "p_cons ascending",
        },
        "candidate_pool_preview_ids": cand_pool["variant_id"].tolist(),
    }
    with open(f"{OUT}/discovery_summary.json", "w") as f:
        json.dump(C.clean_json(summary), f, indent=1)

    print(f"baseline n={base['n']} hit={base['hit']:.4f} price={base['price']:.4f} edge={base['edge']*100:+.2f}c p_cons={base['p_cons']:.3f}")
    print(f"variants tested={m} BH_pass={int(led['bh_pass_q10'].sum())} Bonf_pass={int(led['bonferroni_pass'].sum())} fold_stable={int(led['fold_stable'].sum())}")
    print("\nTop 15 by conservative p:")
    print(top_p.head(15)[["variant_id", "rule", "n", "games", "hit", "price", "edge", "p_cons", "fold_stable", "fold_same_sign"]].to_string(index=False))
    print("\nCandidate pool preview (n>=30, games>=8, |edge|>=1pp, fold stable; top 20 by p_cons):")
    print(cand_pool[["variant_id", "rule", "n", "games", "hit", "price", "edge", "p_cons", "bh_q"]].to_string(index=False))


if __name__ == "__main__":
    main()
