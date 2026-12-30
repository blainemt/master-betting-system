#!/usr/bin/env python3
"""Score frozen GB200-023 rules once on the untouched NCAAB holdout (2026-12-29)."""
import json
import os
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C
from variants import build_variants


def verdict_for(x, h, holdout_diff, holdout_n_rest, kal_led):
    d = x["discovery"]
    h_n = h["n"]
    h_games = h["games"]
    if h_n < 10 or h_games < 3:
        return "INCONCLUSIVE", {"reason": "holdout n<10 or games<3"}
    disc_ok = bool(d["fold_stable"]) and bool(d["diff_bh_pass_q10"])
    h_edge = h["edge"]
    d_edge = d["edge"]
    h_dir_ok = (h_edge is not None and d_edge is not None and
                np.sign(h_edge) == np.sign(d_edge) and abs(h_edge) >= 0.005)
    # kalshi replication: rule exists n>=30 and contrast diff same sign as discovery diff
    kk = kal_led[kal_led["rule"] == x["rule"]]
    k_ok = False
    k_detail = {"exists": len(kk) > 0}
    if len(kk):
        kr = kk.iloc[0]
        k_detail.update({"n": int(kr["n"]), "diff_vs_rest": None if pd.isna(kr["diff_vs_rest"]) else float(kr["diff_vs_rest"]),
                         "p_diff": None if pd.isna(kr["p_diff"]) else float(kr["p_diff"])})
        k_ok = bool(kr["n"] >= 30 and pd.notna(kr["diff_vs_rest"]) and
                    np.sign(kr["diff_vs_rest"]) == np.sign(d["diff_vs_rest"]) and
                    kr["diff_vs_rest"] != 0)
    checks = {"discovery_fold_stable": bool(d["fold_stable"]),
              "discovery_diff_bh_q10": bool(d["diff_bh_pass_q10"]),
              "holdout_same_sign_abs_edge_ge_0p5c": bool(h_dir_ok),
              "kalshi_same_sign_contrast": bool(k_ok)}
    if disc_ok and h_dir_ok and k_ok:
        return "CONFIRMED", {"checks": checks, "kalshi": k_detail}
    return "NOT CONFIRMED", {"checks": checks, "kalshi": k_detail}


def main():
    real = pd.read_parquet(f"{C.WORK}/cache_real_cbb.parquet")
    hold = real[(real["price"] >= C.BAND_LO) & (real["price"] < C.BAND_HI) &
                (real["is_holdout"] == 1)].copy()
    hold["mkt"] = hold["mtype"].astype(str)
    manifest = json.load(open(f"{C.WORK}/frozen_rules.json"))
    kal = pd.read_csv(f"{C.WORK}/kalshi_discovery_ledger.csv")
    fs = pd.read_csv(f"{C.WORK}/fs_supporting_ledger.csv")

    V = {v["rule"]: v["mask"] for v in build_variants(hold, universe="real")}
    missing = [x["rule"] for x in manifest["rules"] if x["rule"] not in V]
    if missing:
        raise SystemExit(f"Missing rules in holdout variant grid: {missing}")

    base = C.summarize(hold, pd.Series(True, index=hold.index), cluster_game="game_key",
                       cluster_date="slate_date", folds=())
    out_rules = []
    for x in manifest["rules"]:
        mask = V[x["rule"]]
        h = C.summarize(hold, mask, cluster_game="game_key", cluster_date="slate_date", folds=())
        hd, hpd = C.cluster_p_diff(hold, mask, cluster="game_key")
        n1 = h["n"]
        n0 = len(hold) - n1
        r_all = hold["hit"].values - hold["price"].values
        edge_rest = float((r_all.sum() - h["edge"] * n1) / n0) if (n0 > 0 and n1 > 0 and h["edge"] is not None) else None
        rec = dict(x)
        rec["holdout"] = {
            "n": h["n"], "games": h["games"], "dates": h["dates"], "hits": h["hits"],
            "hit": h["hit"], "price": h["price"], "edge": h["edge"],
            "wilson_lo": h["wilson_lo"], "p_game": h["p_game"], "p_date": h["p_date"],
            "p_binom": h["p_binom"], "p_cons": h["p_cons"],
            "edge_rest": edge_rest, "diff_vs_rest": hd, "p_diff": hpd,
        }
        # kalshi + fs supporting comparisons
        kk = kal[kal["rule"] == x["rule"]]
        if len(kk):
            kr = kk.iloc[0]
            rec["kalshi_support"] = {
                "n": int(kr["n"]), "games": int(kr["games"]), "hit": None if pd.isna(kr["hit"]) else float(kr["hit"]),
                "price": None if pd.isna(kr["price"]) else float(kr["price"]),
                "edge": None if pd.isna(kr["edge"]) else float(kr["edge"]),
                "diff_vs_rest": None if pd.isna(kr["diff_vs_rest"]) else float(kr["diff_vs_rest"]),
                "p_diff": None if pd.isna(kr["p_diff"]) else float(kr["p_diff"]),
                "diff_q": None if pd.isna(kr["diff_q"]) else float(kr["diff_q"]),
                "fold_stable": bool(kr["fold_stable"]),
            }
        else:
            rec["kalshi_support"] = None
        ff = fs[fs["rule"] == x["rule"]]
        if len(ff):
            fr = ff.iloc[0]
            rec["fs_support"] = {
                "n": int(fr["n"]), "hit": None if pd.isna(fr["hit"]) else float(fr["hit"]),
                "price": None if pd.isna(fr["price"]) else float(fr["price"]),
                "edge": None if pd.isna(fr["edge"]) else float(fr["edge"]),
                "diff_vs_rest": None if pd.isna(fr["diff_vs_rest"]) else float(fr["diff_vs_rest"]),
                "p_diff": None if pd.isna(fr["p_diff"]) else float(fr["p_diff"]),
                "fold_stable": bool(fr["fold_stable"]),
            }
        else:
            rec["fs_support"] = None
        if x["role"] == "candidate":
            v, detail = verdict_for(x, h, hd, n0, kal)
            rec["verdict"] = v
            rec["verdict_detail"] = detail
        else:
            rec["verdict"] = None
        out_rules.append(rec)

    # BH within frozen rules on holdout (report only)
    for key, pkey, qkey, bkey in [("p_cons", "p_cons", "holdout_bh_q", "holdout_bh_pass_q10"),
                                  ("p_diff", "p_diff", "holdout_diff_q", "holdout_diff_bh_pass_q10")]:
        pv = [x["holdout"][pkey] for x in out_rules]
        qv, bv = C.bh_pass(pv, q=0.10)
        for x, q, b in zip(out_rules, qv, bv):
            x[qkey] = float(q)
            x[bkey] = bool(b)

    cands = [x for x in out_rules if x["role"] == "candidate"]
    vc = {}
    for x in cands:
        vc[x["verdict"]] = vc.get(x["verdict"], 0) + 1
    result = {
        "lane": "GB200-023", "sport": "NCAAB", "band": [C.BAND_LO, C.BAND_HI],
        "holdout_scored_once": True,
        "baseline_discovery": {k: manifest.get("baseline", {}).get(k) for k in ()},
        "baseline_holdout": {k: base[k] for k in ("n", "games", "dates", "hit", "price", "edge",
                                                  "p_cons", "p_game", "p_date", "p_binom")},
        "n_frozen_rules": len(out_rules), "n_candidates": len(cands),
        "candidate_verdict_counts": vc,
        "candidates": cands,
        "reference_rules": [x for x in out_rules if x["role"] == "reference"],
    }
    with open(f"{C.WORK}/eval_frozen_holdout.json", "w") as f:
        json.dump(C.clean_json(result), f, indent=1)

    print(f"holdout band n={base['n']} games={base['games']} hit={base['hit']:.4f} "
          f"price={base['price']:.4f} edge={base['edge']*100:+.2f}c p_cons={base['p_cons']:.3f}")
    print("candidate verdict counts:", vc)
    print("\nFrozen candidates scored on holdout:")
    for x in cands:
        d, h = x["discovery"], x["holdout"]
        print(f"{x['variant_id']} {x['direction']:5s} {x['rule'][:48]:48s} | "
              f"D n={d['n']:4d} hit={d['hit']:.4f} edge={d['edge']*100:+6.2f}c qD={d['diff_q']:.3f} | "
              f"H n={h['n']:3d} g={h['games']:2d} hit={h['hit'] if h['hit'] is None else round(h['hit'],4)} "
              f"price={h['price'] if h['price'] is None else round(h['price'],4)} "
              f"edge={None if h['edge'] is None else round(h['edge']*100,2)}c | "
              f"K n={None if x['kalshi_support'] is None else x['kalshi_support']['n']} "
              f"dK={None if x['kalshi_support'] is None or x['kalshi_support']['diff_vs_rest'] is None else round(x['kalshi_support']['diff_vs_rest']*100,2)}c "
              f"| {x['verdict']}")
    print("\nReference rules scored on holdout:")
    for x in out_rules:
        if x["role"] != "reference":
            continue
        d, h = x["discovery"], x["holdout"]
        print(f"{x['variant_id']} {x['rule'][:48]:48s} | D n={d['n']:4d} hit={None if d['hit'] is None else round(d['hit'],4)} "
              f"edge={None if d['edge'] is None else round(d['edge']*100,2)}c | "
              f"H n={h['n']:3d} g={h['games']:2d} hit={None if h['hit'] is None else round(h['hit'],4)} "
              f"price={None if h['price'] is None else round(h['price'],4)} "
              f"edge={None if h['edge'] is None else round(h['edge']*100,2)}c")


if __name__ == "__main__":
    main()
