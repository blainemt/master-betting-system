#!/usr/bin/env python3
"""Freeze GB200-023 candidate + reference rules using DISCOVERY data only.

Selection rule (pre-declared before any holdout scoring):
  candidate pool = real discovery n>=30, games>=8, complement n>=30,
                   |edge|>=0.01, fold_stable=True;
  rank by contrast p_diff ascending; take up to 20.
Reference rules are key rest/role/blowout/market atoms frozen for one holdout
scoring pass. No holdout outcome is read here.
"""
import json
import os
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

VERDICT_RULE = {
    "holdout_inconclusive_if": "holdout n < 10 OR holdout games < 3",
    "confirmed_requires": [
        "discovery real n>=30, games>=8, complement n>=30, |edge|>=0.01, fold_stable=True",
        "discovery BH q<=0.10 pass on the contrast-vs-rest family (p_diff, 123 variants)",
        "holdout edge same sign as discovery edge with |holdout edge| >= 0.005",
        "kalshi 85-95 pre-holdout supporting rule exists with n>=30 and contrast diff same sign as discovery",
    ],
    "not_confirmed_if": "holdout evaluable (n>=10, games>=3) but any CONFIRMED requirement fails",
    "note": "Holdout is scored once after this manifest is written. With no real edge-vs-0 BH passes, CONFIRMED requires the contrast BH pass plus holdout and Kalshi replication.",
}

REF_RULES = [
    "price 0.80-0.85", "price 0.85-0.90", "price 0.90-0.95",
    "market == total", "market == spread", "market == moneyline",
    "side == yes", "side == no",
    "live leg (placed after start)", "pregame leg (not live)",
    "fav b2b", "dog b2b", "either team b2b", "both teams b2b",
    "fav rest_days <= 2", "fav rest_days >= 4", "dog rest_days <= 2", "dog rest_days >= 4",
    "rest edge fav >= +2 days", "rest edge fav <= -2 days", "rest equal (fav == dog)",
    "fav three-in-four", "dog three-in-four", "either team three-in-four",
    "both teams three-in-four", "fav four-in-six", "either team four-in-six",
    "either team >=3 games in last 7d",
    "subject team b2b", "subject rest_days <= 2", "subject rest_days >= 4",
    "subject rest edge >= +2 days", "subject rest edge <= -2 days",
    "expected blowout proxy <= 3", "expected blowout proxy >= 6",
    "expected blowout proxy >= 9", "expected blowout proxy >= 12",
    "expected blowout proxy >= 15",
    "expected total proxy >= 155", "expected total proxy >= 160", "expected total proxy <= 140",
    "spread leg line >= 10", "spread leg line >= 15", "spread leg line >= 20",
    "total leg line >= 150", "total leg line >= 160", "total leg line <= 130",
    "fav starter minutes share l5 >= 0.65", "fav starter minutes share l5 >= 0.70",
    "fav starter minutes share l5 <= 0.60", "dog starter minutes share l5 >= 0.65",
    "dog starter minutes share l5 <= 0.60", "avg starter minutes share l5 >= 0.68",
    "avg starter minutes share l5 <= 0.62", "fav rotation depth l5 >= 11",
    "fav rotation depth l5 <= 9.5", "avg rotation depth l5 >= 11", "avg rotation depth l5 <= 10",
    "fav starter-share volatility l5 >= 0.04", "fav starter-share volatility l5 <= 0.02",
    "any team core player absent in prior game", "no core player absent in prior game",
    "fav core player absent in prior game", "dog core player absent in prior game",
    "any team star absent in prior game",
    "fav rotation continuity < 0.90", "min team rotation continuity < 0.85",
    "subject starter minutes share l5 >= 0.65", "subject starter minutes share l5 <= 0.60",
    "subject core player absent in prior game", "subject rotation continuity < 0.85",
    "subject starter-share volatility l5 >= 0.04",
    "subject team is pregame favorite", "subject team is pregame underdog",
]


def main():
    led = pd.read_csv(f"{C.WORK}/discovery_ledger.csv")
    n_total = int(led["n"].max())  # not used; compute from summary
    summary = json.load(open(f"{C.WORK}/discovery_summary.json"))
    disc_n = int(summary["n_rows"])
    led["comp_n"] = disc_n - led["n"]
    pool = led[(led["n"] >= 30) & (led["games"] >= 8) & (led["comp_n"] >= 30) &
               (led["edge"].abs() >= 0.01) & (led["fold_stable"])].sort_values("p_diff").head(20).copy()
    missing = sorted(set(REF_RULES) - set(led["rule"]))
    if missing:
        raise SystemExit(f"Missing reference rules: {missing}")

    rules = []
    for _, r in pool.iterrows():
        rules.append({
            "variant_id": r["variant_id"], "role": "candidate", "rule": r["rule"],
            "family": r["family"], "direction": "keep" if r["edge"] > 0 else "avoid",
            "discovery": {
                "n": int(r["n"]), "games": int(r["games"]), "dates": int(r["dates"]),
                "hits": int(r["hits"]), "hit": float(r["hit"]), "price": float(r["price"]),
                "edge": float(r["edge"]), "wilson_lo": float(r["wilson_lo"]),
                "p_game": float(r["p_game"]), "p_date": float(r["p_date"]),
                "p_binom": float(r["p_binom"]), "p_cons": float(r["p_cons"]),
                "bh_q": float(r["bh_q"]), "bh_pass_q10": bool(r["bh_pass_q10"]),
                "edge_rest": float(r["edge_rest"]), "diff_vs_rest": float(r["diff_vs_rest"]),
                "p_diff": float(r["p_diff"]), "diff_q": float(r["diff_q"]),
                "diff_bh_pass_q10": bool(r["diff_bh_pass_q10"]),
                "fold_stable": bool(r["fold_stable"]), "fold_same_sign": int(r["fold_same_sign"]),
                "fold_n_valid": int(r["fold_n_valid"]),
                "folds": {str(f): {"n": int(r[f"fold{f}_n"]),
                                   "edge": None if pd.isna(r[f"fold{f}_edge"]) else float(r[f"fold{f}_edge"]),
                                   "hit": None if pd.isna(r[f"fold{f}_hit"]) else float(r[f"fold{f}_hit"]),
                                   "price": None if pd.isna(r[f"fold{f}_price"]) else float(r[f"fold{f}_price"])}
                          for f in (1, 2, 3)},
            },
        })
    cand_names = set(pool["rule"])
    for _, r in led[led["rule"].isin(REF_RULES)].iterrows():
        if r["rule"] in cand_names:
            continue
        rules.append({
            "variant_id": r["variant_id"], "role": "reference", "rule": r["rule"],
            "family": r["family"], "direction": "keep" if r["edge"] > 0 else "avoid",
            "discovery": {
                "n": int(r["n"]), "games": int(r["games"]), "dates": int(r["dates"]),
                "hits": int(r["hits"]), "hit": None if pd.isna(r["hit"]) else float(r["hit"]),
                "price": None if pd.isna(r["price"]) else float(r["price"]),
                "edge": None if pd.isna(r["edge"]) else float(r["edge"]),
                "p_cons": None if pd.isna(r["p_cons"]) else float(r["p_cons"]),
                "bh_q": None if pd.isna(r["bh_q"]) else float(r["bh_q"]),
                "bh_pass_q10": bool(r["bh_pass_q10"]),
                "diff_vs_rest": None if pd.isna(r["diff_vs_rest"]) else float(r["diff_vs_rest"]),
                "p_diff": None if pd.isna(r["p_diff"]) else float(r["p_diff"]),
                "diff_q": None if pd.isna(r["diff_q"]) else float(r["diff_q"]),
                "diff_bh_pass_q10": bool(r["diff_bh_pass_q10"]),
                "fold_stable": bool(r["fold_stable"]), "fold_same_sign": int(r["fold_same_sign"]),
                "fold_n_valid": int(r["fold_n_valid"]),
                "folds": {str(f): {"n": int(r[f"fold{f}_n"]),
                                   "edge": None if pd.isna(r[f"fold{f}_edge"]) else float(r[f"fold{f}_edge"]),
                                   "hit": None if pd.isna(r[f"fold{f}_hit"]) else float(r[f"fold{f}_hit"]),
                                   "price": None if pd.isna(r[f"fold{f}_price"]) else float(r[f"fold{f}_price"])}
                          for f in (1, 2, 3)},
            },
        })

    manifest = {
        "lane": "GB200-023", "sport": "NCAAB", "band": [C.BAND_LO, C.BAND_HI],
        "frozen_before_holdout": True,
        "candidate_criteria": {
            "n_min": 30, "games_min": 8, "complement_n_min": 30, "abs_edge_min": 0.01,
            "fold_stable": True, "max_candidates": 20, "rank": "p_diff (contrast vs rest) ascending",
        },
        "verdict_rule": VERDICT_RULE,
        "n_candidates": int(sum(1 for x in rules if x["role"] == "candidate")),
        "n_reference": int(sum(1 for x in rules if x["role"] == "reference")),
        "n_frozen_rules": len(rules),
        "rules": rules,
    }
    with open(f"{C.WORK}/frozen_rules.json", "w") as f:
        json.dump(C.clean_json(manifest), f, indent=1)
    print(f"frozen candidates={manifest['n_candidates']} reference={manifest['n_reference']} total={len(rules)}")
    for x in rules:
        if x["role"] == "candidate":
            d = x["discovery"]
            print(f"CAND {x['variant_id']} {x['direction']:5s} {x['rule']} | n={d['n']} hit={d['hit']:.4f} "
                  f"price={d['price']:.4f} edge={d['edge']*100:+.2f}c diff={d['diff_vs_rest']*100:+.2f}c "
                  f"p_diff={d['p_diff']:.4f} diff_q={d['diff_q']:.3f} fold_stable={d['fold_stable']}")


if __name__ == "__main__":
    main()
