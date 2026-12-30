#!/usr/bin/env python3
"""GB200-023 discovery scan across NCAAB universes (research only)."""
import json
import os
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C
from variants import build_variants


def verdict_pool_row(r):
    return bool((r["n"] >= 30) and (r["games"] >= 8) and
                (abs(r["edge"]) >= 0.01) and bool(r["fold_stable"]))


def run_universe(df, universe, label, out_prefix, mint_games=8):
    V = build_variants(df, universe=universe)
    rows = []
    for i, v in enumerate(V, 1):
        s = C.summarize(df, v["mask"], cluster_game="game_key", cluster_date="slate_date",
                        folds=(1, 2, 3) if universe != "fs" else (1, 2))
        diff, p_diff = C.cluster_p_diff(df, v["mask"], cluster="game_key")
        r_all = df["hit"].values - df["price"].values
        n1 = s["n"]
        n0 = len(df) - n1
        edge_rest = float((r_all.sum() - s["edge"] * n1) / n0) if (n0 > 0 and n1 > 0 and s["edge"] is not None) else np.nan
        # fold-level contrast vs rest (same fold): count folds where sign matches overall diff
        fold_diff_same = 0
        fold_diff_valid = 0
        fold_diffs = {}
        for f in ((1, 2, 3) if universe != "fs" else (1, 2)):
            m = v["mask"].fillna(False) & (df["fold"] == f)
            nf = int(m.sum())
            nr = int((df["fold"] == f).sum()) - nf
            if nf >= 5 and nr >= 5:
                ef = r_all[m.values].mean() - r_all[(~v["mask"].fillna(False)) & (df["fold"] == f)].mean()
                fold_diffs[str(f)] = ef
                fold_diff_valid += 1
                if np.sign(ef) == np.sign(diff) and ef != 0:
                    fold_diff_same += 1
            else:
                fold_diffs[str(f)] = None
        row = {"variant_id": f"{universe}_{i:03d}", "universe": universe, "sport": "NCAAB",
               "rule": v["rule"], "family": v["family"],
               "n": s["n"], "games": s["games"], "dates": s["dates"], "hits": s["hits"],
               "hit": s["hit"], "price": s["price"], "edge": s["edge"],
               "wilson_lo": s["wilson_lo"], "p_game": s["p_game"], "p_date": s["p_date"],
               "p_binom": s["p_binom"], "p_cons": s["p_cons"],
               "edge_rest": edge_rest, "diff_vs_rest": diff, "p_diff": p_diff,
               "fold_diff_valid": fold_diff_valid, "fold_diff_same_sign": fold_diff_same,
               "fold_diff_same": (fold_diff_valid >= 2 and fold_diff_same == fold_diff_valid),
               "fold1_diff": fold_diffs.get("1"), "fold2_diff": fold_diffs.get("2"),
               "fold3_diff": fold_diffs.get("3"),
               "fold_stable": s["fold_stable"], "fold_n_valid": s["fold_n_valid"],
               "fold_same_sign": s["fold_same_sign"], "fold_min_edge": s["fold_min_edge"]}
        for f in ((1, 2, 3) if universe != "fs" else (1, 2)):
            fd = s["folds"].get(str(f), {})
            row[f"fold{f}_n"] = fd.get("n", 0)
            row[f"fold{f}_hit"] = fd.get("hit")
            row[f"fold{f}_price"] = fd.get("price")
            row[f"fold{f}_edge"] = fd.get("edge")
        rows.append(row)
    led = pd.DataFrame(rows)
    qv, bh = C.bh_pass(led["p_cons"].values, q=0.10)
    led["bh_q"] = qv
    led["bh_pass_q10"] = bh
    led["bonf_pass_05"] = led["p_cons"] <= (0.05 / max(len(led), 1))
    qd, bhd = C.bh_pass(led["p_diff"].values, q=0.10)
    led["diff_q"] = qd
    led["diff_bh_pass_q10"] = bhd
    led["diff_bonf_pass_05"] = led["p_diff"] <= (0.05 / max(len(led), 1))
    # rank by contrast p for output ordering
    led = led.sort_values("p_diff").reset_index(drop=True)
    led["candidate_pool"] = led.apply(verdict_pool_row, axis=1)
    led.to_csv(f"{C.WORK}/{out_prefix}_ledger.csv", index=False)
    # jsonl
    with open(f"{C.WORK}/{out_prefix}_variants_ledger.jsonl", "w") as f:
        for rec in led.to_dict("records"):
            f.write(json.dumps(C.clean_json(rec)) + "\n")

    base = C.summarize(df, pd.Series(True, index=df.index), cluster_game="game_key",
                       cluster_date="slate_date", folds=(1, 2, 3) if universe != "fs" else (1, 2))
    summary = {
        "universe": universe, "label": label, "n_rows": int(len(df)),
        "n_games": int(df["game_key"].nunique()), "n_dates": int(df["slate_date"].nunique()),
        "date_min": str(df["slate_date"].min()), "date_max": str(df["slate_date"].max()),
        "n_variants": int(len(led)), "n_bh_pass_q10": int(bh.sum()),
        "n_bonf_pass": int(led["bonf_pass_05"].sum()),
        "n_diff_bh_pass_q10": int(led["diff_bh_pass_q10"].sum()),
        "n_diff_bonf_pass": int(led["diff_bonf_pass_05"].sum()),
        "n_fold_stable": int(led["fold_stable"].sum()),
        "n_candidate_pool": int(led["candidate_pool"].sum()),
        "baseline": base,
        "top15_by_p_diff": led.sort_values("p_diff").head(15)[
            ["variant_id", "rule", "family", "n", "games", "hit", "price", "edge",
             "diff_vs_rest", "p_diff", "diff_q", "diff_bh_pass_q10", "fold_stable"]].to_dict("records"),
        "top15_by_p_cons": led.sort_values("p_cons").head(15)[
            ["variant_id", "rule", "family", "n", "games", "hit", "price", "edge",
             "p_cons", "bh_q", "bh_pass_q10", "fold_stable"]].to_dict("records"),
        "bh_pass_rules": led[led["bh_pass_q10"]][
            ["variant_id", "rule", "n", "hit", "price", "edge", "p_cons", "bh_q"]].to_dict("records"),
        "diff_bh_pass_rules": led[led["diff_bh_pass_q10"]][
            ["variant_id", "rule", "n", "hit", "price", "edge", "diff_vs_rest", "p_diff", "diff_q"]].to_dict("records"),
        "candidate_pool_rules": led[led["candidate_pool"]][
            ["variant_id", "rule", "n", "games", "hit", "price", "edge", "p_cons", "bh_q",
             "fold_stable", "fold_same_sign", "fold_n_valid"]].to_dict("records"),
    }
    with open(f"{C.WORK}/{out_prefix}_summary.json", "w") as f:
        json.dump(C.clean_json(summary), f, indent=1)

    print(f"\n===== {label} ({universe}) n={len(df)} games={df['game_key'].nunique()} dates={df['slate_date'].nunique()} =====")
    print(f"baseline: hit={base['hit']:.4f} price={base['price']:.4f} edge={base['edge']*100:+.2f}c "
          f"p_cons={base['p_cons']:.3f} games={base['games']}")
    print(f"variants={len(led)} edgeBH_q10={int(bh.sum())} edgeBonf={int(led['bonf_pass_05'].sum())} "
          f"diffBH_q10={int(bhd.sum())} diffBonf={int(led['diff_bonf_pass_05'].sum())} "
          f"fold_stable={int(led['fold_stable'].sum())} pool={int(led['candidate_pool'].sum())}")
    print("-- top by contrast p_diff --")
    cols = ["variant_id", "rule", "n", "games", "hit", "price", "edge", "diff_vs_rest", "p_diff",
            "diff_q", "diff_bh_pass_q10", "fold_stable"]
    print(led.sort_values("p_diff")[cols].head(12).to_string(index=False))
    print("-- top by p_cons (edge vs 0) --")
    cols2 = ["variant_id", "rule", "n", "hit", "price", "edge", "p_cons", "bh_q",
             "bh_pass_q10", "fold_stable"]
    print(led.sort_values("p_cons")[cols2].head(8).to_string(index=False))
    if summary["candidate_pool_rules"]:
        print("candidate pool:")
        print(pd.DataFrame(summary["candidate_pool_rules"]).to_string(index=False))
    return led, summary


def main():
    real = pd.read_parquet(f"{C.WORK}/cache_real_cbb.parquet")
    real = real[(real["price"] >= C.BAND_LO) & (real["price"] < C.BAND_HI) & (real["is_holdout"] == 0)].copy()
    real["mkt"] = real["mtype"].astype(str)
    real_led, real_sum = run_universe(real, "real", "REAL 80-95 discovery", "discovery")

    kal = pd.read_parquet(f"{C.WORK}/cache_kalshi_cbb.parquet").copy()
    kal["mkt"] = kal["stat_family"].astype(str).str.lower().replace({"ml": "moneyline"})
    kal_led, kal_sum = run_universe(kal, "kalshi", "KALSHI 85-95 pre-holdout", "kalshi_discovery")

    fs = pd.read_parquet(f"{C.WORK}/cache_fs_cbb.parquet").copy()
    fs_led, fs_sum = run_universe(fs, "fs", "FS NCAAB 80-95 multi-season (supporting descriptive)", "fs_supporting")

    # per-universe compact summary table for report
    for name, led in [("real", real_led), ("kalshi", kal_led), ("fs", fs_led)]:
        print(f"\n{name}: top fold-stable atoms (n>=30, |edge|>=1c):")
        sub = led[(led["n"] >= 30) & (led["edge"].abs() >= 0.01) & (led["fold_stable"])].head(15)
        print(sub[["variant_id", "rule", "n", "games", "hit", "price", "edge", "p_cons", "fold_same_sign"]].to_string(index=False))


if __name__ == "__main__":
    main()
