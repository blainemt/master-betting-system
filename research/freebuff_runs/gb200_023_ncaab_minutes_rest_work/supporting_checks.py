#!/usr/bin/env python3
"""Supporting checks for GB200-023 (research only).

1) Post-game blowout diagnostic on real discovery legs (not a filter).
2) Kalshi 85-95 pre-holdout summary and key-atom table.
3) FS NCAAB 80-95 multi-season supporting summary (descriptive only, no edge/ROI claim).
"""
import json
import os
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C


def agg_block(df, mask=None):
    if mask is not None:
        df = df[mask]
    n = len(df)
    if n == 0:
        return {"n": 0, "games": 0, "hit": None, "price": None, "edge": None}
    hit = float(df["hit"].mean())
    price = float(df["price"].mean())
    return {"n": int(n), "games": int(df["game_key"].nunique()), "hit": hit,
            "price": price, "edge": hit - price}


def main():
    W = C.WORK
    real = pd.read_parquet(f"{W}/cache_real_cbb.parquet")
    real = real[(real["price"] >= C.BAND_LO) & (real["price"] < C.BAND_HI)].copy()
    disc = real[real["is_holdout"] == 0].copy()
    hold = real[real["is_holdout"] == 1].copy()
    kal = pd.read_csv(f"{W}/kalshi_discovery_ledger.csv")
    fs = pd.read_csv(f"{W}/fs_supporting_ledger.csv")
    kal_sum = json.load(open(f"{W}/kalshi_discovery_summary.json"))
    fs_sum = json.load(open(f"{W}/fs_supporting_summary.json"))

    out = {}

    # 1) baseline partitions (real discovery/holdout)
    base = {"discovery": {}, "holdout": {}}
    for name, df in [("discovery", disc), ("holdout", hold)]:
        base[name]["all"] = agg_block(df)
        for m in ("total", "spread", "moneyline"):
            base[name][f"mtype={m}"] = agg_block(df, df["mtype"] == m)
        for lo, hi, lab in [(0.80, 0.85, "price 0.80-0.85"), (0.85, 0.90, "price 0.85-0.90"),
                            (0.90, 0.95, "price 0.90-0.95")]:
            base[name][lab] = agg_block(df, (df["price"] >= lo) & (df["price"] < hi))
        if "fold" in df.columns and df["fold"].nunique() > 0 and name == "discovery":
            for f in (1, 2, 3):
                base[name][f"fold{f}"] = agg_block(df, df["fold"] == f)
    out["baselines"] = base

    # 2) post-game blowout diagnostic (discovery only; holdout schedule scores not populated)
    col = "blowout20_g" if "blowout20_g" in disc.columns else "blowout20"
    bd = {}
    for name, df in [("discovery", disc), ("holdout", hold)]:
        valid = df[df[col].notna()].copy()
        # schedule scores must be populated (home_score>0); holdout 12-29 snapshot is zero-filled
        if "home_score" in valid.columns:
            valid = valid[valid["home_score"].fillna(0) > 0].copy()
        blocks = {}
        if len(valid):
            for val, lab in [(0.0, "non-blowout (<20)"), (1.0, "blowout (>=20)")]:
                sub = valid[valid[col] == val]
                blocks[lab] = agg_block(sub)
                blocks[lab]["mean_actual_margin"] = float(sub["actual_margin"].mean()) if "actual_margin" in sub else None
            if "mtype" in valid.columns:
                for m in ("total", "spread", "moneyline"):
                    for val, lab in [(0.0, "non-blowout"), (1.0, "blowout")]:
                        sub = valid[(valid[col] == val) & (valid["mtype"] == m)]
                        if len(sub):
                            blocks[f"{m}|{lab}"] = agg_block(sub)
        bd[name] = {"n_scored": int(len(valid)), "n_unscored": int(len(df) - len(valid)), "blocks": blocks}
    out["postgame_blowout_diagnostic"] = bd

    # 3) Kalshi key atoms
    key_rules = [
        "price 0.85-0.90", "price 0.90-0.95", "market == total", "market == spread",
        "fav b2b", "dog b2b", "either team b2b", "both teams b2b",
        "fav rest_days >= 4", "dog rest_days >= 4", "rest edge fav >= +2 days",
        "fav three-in-four", "either team three-in-four", "both teams three-in-four",
        "fav four-in-six", "subject team b2b", "subject rest_days >= 4",
        "subject rest edge >= +2 days", "subject team is pregame favorite",
        "expected blowout proxy <= 3", "expected blowout proxy >= 9",
        "expected blowout proxy >= 12", "spread leg line >= 15", "total leg line >= 150",
        "fav starter minutes share l5 >= 0.65", "fav starter minutes share l5 <= 0.60",
        "avg rotation depth l5 >= 11", "fav rotation depth l5 >= 11",
        "fav rotation depth l5 <= 9.5", "fav starter-share volatility l5 >= 0.04",
        "any team core player absent in prior game", "no core player absent in prior game",
        "fav core player absent in prior game", "any team star absent in prior game",
        "min team rotation continuity < 0.85", "fav rotation continuity < 0.90",
        "non-conference game", "not neutral site", "quote <= 30 min before start",
    ]
    kcols = ["variant_id", "rule", "n", "games", "hit", "price", "edge", "diff_vs_rest",
             "p_diff", "diff_q", "p_cons", "bh_q", "bh_pass_q10", "fold_stable", "fold_same_sign"]
    out["kalshi"] = {
        "summary": {k: kal_sum[k] for k in ["n_rows", "n_games", "n_dates", "date_min", "date_max",
                                            "n_variants", "n_bh_pass_q10", "n_bonf_pass",
                                            "n_diff_bh_pass_q10", "n_diff_bonf_pass",
                                            "n_fold_stable", "n_candidate_pool", "baseline"]},
        "key_atoms": kal[kal["rule"].isin(key_rules)][kcols].to_dict("records"),
        "top_by_diff": kal.sort_values("p_diff").head(10)[kcols].to_dict("records"),
        "fold_baselines": kal_sum["baseline"]["folds"],
    }

    # 4) FS supporting
    out["fs"] = {
        "summary": {k: fs_sum[k] for k in ["n_rows", "n_games", "n_dates", "date_min", "date_max",
                                           "n_variants", "n_bh_pass_q10", "n_bonf_pass",
                                           "n_diff_bh_pass_q10", "n_diff_bonf_pass",
                                           "n_fold_stable", "n_candidate_pool", "baseline"]},
        "key_atoms": fs[fs["rule"].isin(key_rules)][kcols].to_dict("records"),
        "diff_bh_pass": fs[fs["diff_bh_pass_q10"]][kcols].to_dict("records"),
        "top_by_diff": fs.sort_values("p_diff").head(10)[kcols].to_dict("records"),
        "fold_baselines": fs_sum["baseline"]["folds"],
        "note": "fs_parlay_legs NCAAB band rows are price_source=book_game_contract (fair != ask; not translated_main_fair). Supporting descriptive hit-rate check only; no ROI/EDGE claim.",
    }

    with open(f"{W}/supporting_summary.json", "w") as f:
        json.dump(C.clean_json(out), f, indent=1)

    print("REAL baselines:", json.dumps(C.clean_json(base), indent=1)[:1500])
    print("\nPOSTGAME BLOWOUT (discovery):", json.dumps(C.clean_json(bd["discovery"]), indent=1))
    print("\nPOSTGAME BLOWOUT (holdout):", json.dumps(C.clean_json(bd["holdout"]), indent=1))
    print("\nKALSHI baseline:", kal_sum["baseline"]["hit"], kal_sum["baseline"]["price"], kal_sum["baseline"]["edge"])
    print("FS baseline:", fs_sum["baseline"]["hit"], fs_sum["baseline"]["price"], fs_sum["baseline"]["edge"])


if __name__ == "__main__":
    main()
