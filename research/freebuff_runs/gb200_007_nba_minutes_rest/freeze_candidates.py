#!/usr/bin/env python3
"""Freeze GB200-007 candidate + reference rules using DISCOVERY data only.

Selection rule (pre-declared in discovery_scan.py before any holdout scoring):
  candidate pool = discovery n>=30, games>=8, |edge|>=0.01, fold_stable=True;
  rank by conservative p_cons ascending; take up to 20.
Reference rules are key minutes/role/rest/blowout atoms frozen for a single
holdout scoring pass. No holdout outcome is read here.
"""
import json
import pandas as pd

import common as C

OUT = C.WORK

REF_RULES = [
    "price 0.80-0.85", "price 0.85-0.90", "price 0.90-0.95",
    "b2b (team on back-to-back)", "not b2b (rested team)",
    "opp_b2b (opponent on back-to-back)",
    "rest_days >= 3",
    "three_in_four (team 3 games in 4 days)",
    "not three_in_four (team not 3-in-4)",
    "four_in_six (team 4 games in 6 days)",
    "three_in_four & b2b (rest_days==1)",
    "three_in_four & rest_days==2",
    "base_l5_min >= 28", "base_l5_min < 25",
    "base_l10_min >= 28", "base_season_min >= 28",
    "min_trend (l5 - season) >= +5", "min_trend (l5 - season) <= -3",
    "base_start_rate_l10 == 1 (always starter)",
    "base_start_rate_l10 >= 0.8", "base_start_rate_l10 <= 0.5",
    "base_dnp_l5 >= 1 (recent DNP)",
    "abs_spread <= 3", "abs_spread >= 9", "abs_spread >= 12",
    "side == no", "home_away == home", "prot == True",
    "player prop leg (is_prop)",
    "mtype == prop_pts", "mtype == prop_reb", "mtype == prop_ast", "mtype == prop_3pt",
    "mtype == spread", "mtype == total",
]

VERDICT_RULE = {
    "holdout_inconclusive_if": "holdout n < 10 OR holdout games < 3",
    "confirmed_requires": [
        "discovery BH q<=0.10 pass (across all 146 discovery variants)",
        "discovery fold_stable (>=2 folds with n>=5, all valid fold edges same sign, min |fold edge|>=0.005)",
        "holdout edge same sign as discovery with |holdout edge|>=0.005",
    ],
    "not_confirmed_if": "holdout evaluable (n>=10, games>=3) but any CONFIRMED requirement fails",
    "note": "With 0 discovery BH-passing variants, no rule can be CONFIRMED on this holdout; evaluable rules that fail direction/MT are NOT CONFIRMED, small-holdout rules are INCONCLUSIVE.",
}


def main():
    led = pd.read_csv(f"{OUT}/discovery_ledger.csv")
    pool = led[(led["n"] >= 30) & (led["games"] >= 8) & (led["edge"].abs() >= 0.01) &
               (led["fold_stable"])].sort_values("p_cons").head(20).copy()
    refs = led[led["rule"].isin(REF_RULES)].copy()
    missing = sorted(set(REF_RULES) - set(refs["rule"]))
    if missing:
        raise SystemExit(f"Missing reference rules: {missing}")

    rules = []
    for _, r in pool.iterrows():
        rules.append({
            "variant_id": r["variant_id"], "role": "candidate", "rule": r["rule"],
            "family": r["family"],
            "direction": "keep" if r["edge"] > 0 else "avoid",
            "discovery": {
                "n": int(r["n"]), "games": int(r["games"]), "hits": int(r["hits"]),
                "hit": float(r["hit"]), "price": float(r["price"]), "edge": float(r["edge"]),
                "wilson_lo": float(r["wilson_lo"]), "p_game": float(r["p_game"]),
                "p_date": float(r["p_date"]), "p_binom": float(r["p_binom"]),
                "p_cons": float(r["p_cons"]), "bh_q": float(r["bh_q"]),
                "bh_pass_q10": bool(r["bh_pass_q10"]),
                "fold_stable": bool(r["fold_stable"]),
                "fold_same_sign": int(r["fold_same_sign"]),
                "fold_n_valid": int(r["fold_n_valid"]),
                "folds": {
                    "1": {"n": int(r["fold1_n"]), "edge": None if pd.isna(r["fold1_edge"]) else float(r["fold1_edge"])},
                    "2": {"n": int(r["fold2_n"]), "edge": None if pd.isna(r["fold2_edge"]) else float(r["fold2_edge"])},
                    "3": {"n": int(r["fold3_n"]), "edge": None if pd.isna(r["fold3_edge"]) else float(r["fold3_edge"])},
                },
            },
        })
    cand_names = set(pool["rule"])
    for _, r in refs.iterrows():
        if r["rule"] in cand_names:
            continue  # already frozen as a candidate
        rules.append({
            "variant_id": r["variant_id"], "role": "reference", "rule": r["rule"],
            "family": r["family"],
            "direction": "keep" if r["edge"] > 0 else "avoid",
            "discovery": {
                "n": int(r["n"]), "games": int(r["games"]), "hits": int(r["hits"]),
                "hit": float(r["hit"]), "price": float(r["price"]), "edge": float(r["edge"]),
                "wilson_lo": float(r["wilson_lo"]), "p_game": float(r["p_game"]),
                "p_date": float(r["p_date"]), "p_binom": float(r["p_binom"]),
                "p_cons": float(r["p_cons"]), "bh_q": float(r["bh_q"]),
                "bh_pass_q10": bool(r["bh_pass_q10"]),
                "fold_stable": bool(r["fold_stable"]),
                "fold_same_sign": int(r["fold_same_sign"]),
                "fold_n_valid": int(r["fold_n_valid"]),
                "folds": {
                    "1": {"n": int(r["fold1_n"]), "edge": None if pd.isna(r["fold1_edge"]) else float(r["fold1_edge"])},
                    "2": {"n": int(r["fold2_n"]), "edge": None if pd.isna(r["fold2_edge"]) else float(r["fold2_edge"])},
                    "3": {"n": int(r["fold3_n"]), "edge": None if pd.isna(r["fold3_edge"]) else float(r["fold3_edge"])},
                },
            },
        })

    manifest = {
        "lane": "GB200-007",
        "sport": "nba",
        "band": [C.BAND_LO, C.BAND_HI],
        "frozen_before_holdout": True,
        "candidate_criteria": {
            "n_min": 30, "games_min": 8, "abs_edge_min": 0.01, "fold_stable": True,
            "max_candidates": 20, "rank": "p_cons ascending",
        },
        "verdict_rule": VERDICT_RULE,
        "n_candidates": int(sum(1 for x in rules if x["role"] == "candidate")),
        "n_reference": int(sum(1 for x in rules if x["role"] == "reference")),
        "n_frozen_rules": len(rules),
        "rules": rules,
    }
    with open(f"{OUT}/frozen_rules.json", "w") as f:
        json.dump(C.clean_json(manifest), f, indent=1)
    print(f"frozen candidates={manifest['n_candidates']} reference={manifest['n_reference']} total={len(rules)}")
    for x in rules:
        if x["role"] == "candidate":
            d = x["discovery"]
            print(f"CAND {x['variant_id']} {x['direction']:5s} {x['rule']} | n={d['n']} hit={d['hit']:.4f} price={d['price']:.4f} edge={d['edge']*100:+.2f}c p={d['p_cons']:.4f}")


if __name__ == "__main__":
    main()
