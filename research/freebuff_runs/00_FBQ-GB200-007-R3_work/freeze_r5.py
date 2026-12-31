#!/usr/bin/env python3
"""Freeze pre-holdout candidate + reference rules for GB200-007-R3.

Selection uses discovery rows ONLY (is_holdout==0). Verdict criteria frozen here
before any holdout scoring in this R3 stream.
"""
import hashlib
import json

import numpy as np
import pandas as pd

import common_r5 as C

OUT = C.WORK


def ref_rules(d):
    R = {}

    def add(k, rule, mask):
        R[k] = {"rule": rule, "mask": mask.fillna(False).astype(bool)}

    sr = d["base_start_rate_l10"]
    l5 = d["base_l5_min"]
    l10 = d["base_l10_min"]
    seas = d["base_season_min"]
    sp = d["abs_spread"]
    ha = d["home_away"].astype(str)
    ss = (sr > 0) & (sr <= 0.5)
    home = ha == "home"
    is_prop = d["is_prop"] == True
    rest2 = d["rest_days"] == 2
    rest3p = d["rest_days"] >= 3
    t34 = d["three_in_four"] == 1
    b2b = d["b2b"] == True
    rdf = d["rest_diff"] >= 1
    tr10p = (l10 - seas) >= 3

    add("band_80_85", "price 0.80-0.85", d["price"] < 0.85)
    add("band_85_90", "price 0.85-0.90", (d["price"] >= 0.85) & (d["price"] < 0.90))
    add("band_90_95", "price 0.90-0.95", d["price"] >= 0.90)
    add("r2_start_strict", "R2: start_rate in (0,0.5] strict", ss)
    add("r2_p8085_home_ss", "R2: P8085 & home & start_sometimes", (d["price"] < 0.85) & home & ss)
    add("r2_p8085_ss_rest2", "R2: P8085 & start_sometimes & rest2", (d["price"] < 0.85) & ss & rest2)
    add("r2_props_ss_rest3p", "R2: props & start_sometimes & rest3+", is_prop & ss & rest3p)
    add("r2_rdf_ss", "R2: rest_diff>=1 & start_sometimes", rdf & ss)
    add("r2_abs4_ss", "R2: abs_spread<=4 & start_sometimes", (sp <= 4) & ss)
    add("r2_abs4_t34", "R2: abs_spread<=4 & three_in_four", (sp <= 4) & t34)
    add("r2_tr10p_b2b", "R2: min_trend_l10>=3 & b2b", tr10p & b2b)
    add("r3_ss_late_et", "R3: start_sometimes & late_et", ss & (d["late_et"] == 1))
    add("r3_side_no_t34", "R3: side=no & three_in_four",
        (d["side"].astype(str).str.lower() == "no") & t34)
    add("r3_p8590_t34_l5", "R3: P8590 & three_in_four & l5<25",
        (d["price"] >= 0.85) & (d["price"] < 0.90) & t34 & (l5 < 25))
    add("r3_lead6_dens", "R3: lead_h>=6 & density_diff<=-1",
        (d["lead_h"] >= 6) & (d["density_diff"] <= -1))
    add("b2b", "b2b (provided)", b2b)
    add("rest3p", "rest_days >= 3", rest3p)
    add("three_in_four", "three_in_four", t34)
    add("l5_lt25", "base_l5_min < 25", l5 < 25)
    add("props", "all props", is_prop)
    add("sweep_rest_b2b_ss", "sweep: rest_b=b2b|start_b=sometimes", b2b & ss)
    return R


def verdict(r):
    hn = r.get("holdout_n") or 0
    hg = r.get("holdout_games") or 0
    if hn < 10 or hg < 3:
        return "INCONCLUSIVE"
    de, he = r.get("discovery_edge"), r.get("holdout_edge")
    if de is None or he is None:
        return "INCONCLUSIVE"
    same_sign = np.sign(de) == np.sign(he)
    confirmed = (bool(r.get("discovery_bh_pass")) and bool(r.get("fold_stable"))
                 and same_sign and abs(he) >= 0.005)
    return "CONFIRMED" if confirmed else "NOT CONFIRMED"


def main():
    real, tg, glev = C.load_real()
    band = real[C.in_band(real)]
    disc = band[band["is_holdout"] == 0].copy()
    led = pd.read_csv(f"{OUT}/discovery_ledger.csv")

    crit = (led["n"] >= 30) & (led["games"] >= 8) & (led["edge"].abs() >= 0.01) & (led["fold_stable"])
    cand = led[crit].sort_values("p_cons").head(15).copy()

    frozen = {
        "lane": "GB200-007-R3 NBA G_minutes_rest",
        "band": [C.BAND_LO, C.BAND_HI],
        "sport": "nba",
        "selection_rule": {
            "discovery_n_min": 30, "discovery_games_min": 8, "abs_edge_min": 0.01,
            "fold_stable": True, "max_candidates": 15, "rank": "p_cons ascending",
        },
        "verdict_rule": {
            "holdout_inconclusive_if_n_lt": 10,
            "holdout_inconclusive_if_games_lt": 3,
            "confirmed_requires": [
                "discovery BH q<=0.10 pass",
                "discovery fold_stable",
                "holdout same sign as discovery edge",
                "holdout |edge|>=0.005",
                "holdout n>=10 and games>=3",
            ],
            "opposite_sign": "NOT CONFIRMED",
            "otherwise": "NOT CONFIRMED",
        },
        "holdout_look_disclosure": (
            "This is the 5th lane look at the Dec 28-29 holdout (GB200-007, R2, refill2, "
            "refill3, then R3); candidates frozen before this stream's single holdout scoring pass."),
        "discovery_family_size": int(len(led)),
        "bonferroni_alpha": 0.05 / max(len(led), 1),
        "candidates": [],
        "references": [],
    }
    for r in cand.itertuples():
        frozen["candidates"].append({
            "id": r.variant_id, "rule": r.rule, "family": r.family,
            "discovery_n": int(r.n), "discovery_hit": float(r.hit),
            "discovery_price": float(r.price), "discovery_edge": float(r.edge),
            "discovery_p_cons": float(r.p_cons), "discovery_bh_q": float(r.bh_q),
            "discovery_bh_pass": bool(r.bh_pass_q10), "fold_stable": bool(r.fold_stable),
        })

    for k, v in ref_rules(disc).items():
        s = C.summarize(disc, v["mask"])
        frozen["references"].append({
            "id": k, "rule": v["rule"], "discovery_n": s["n"], "discovery_hit": s["hit"],
            "discovery_price": s["price"], "discovery_edge": s["edge"],
            "discovery_p_cons": s["p_cons"], "discovery_bh_pass": False,
            "fold_stable": s["fold_stable"],
        })

    with open(f"{OUT}/frozen_rules.json", "w") as f:
        json.dump(C.clean_json(frozen), f, indent=1)
    raw = open(f"{OUT}/frozen_rules.json", "rb").read()
    sha = hashlib.sha256(raw).hexdigest()
    with open(f"{OUT}/frozen_rules.sha256", "w") as f:
        f.write(sha + "\n")
    print("frozen candidates:", len(frozen["candidates"]),
          "references:", len(frozen["references"]), "sha256:", sha)
    for c in frozen["candidates"]:
        print(" ", c["id"], c["rule"], "n=", c["discovery_n"],
              "edge=%.4f" % c["discovery_edge"], "p=%.4f" % c["discovery_p_cons"],
              "bh_q=%.3f" % c["discovery_bh_q"])


if __name__ == "__main__":
    main()
