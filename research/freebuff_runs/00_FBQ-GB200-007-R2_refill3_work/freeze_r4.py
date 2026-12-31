#!/usr/bin/env python3
"""Freeze pre-holdout candidate + reference rules for GB200-007-R2 refill3.

Selection uses discovery rows ONLY (is_holdout==0). Verdict criteria frozen here
before any holdout scoring in this refill stream.
"""
import hashlib
import json

import pandas as pd

import common_r4 as C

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
    add("p2_start_strict", "P2: start_rate in (0,0.5] strict", ss)
    add("p2_p8085_start_strict", "P2: P08085 & start_rate in (0,0.5] strict", (d["price"] < 0.85) & ss)
    add("p2_spread612_pts", "P2: abs_spread [6,12) & prop_pts",
        ((sp >= 6) & (sp < 12)) & (d["mtype"] == "prop_pts"))
    add("p2_aws_b2b", "P2: away_streak_ge2 & b2b", (d["away_streak_ge2"] == 1) & (d["b2b_s"] == 1))
    add("p2_accel_m2", "P2: min_accel (l5-l10) <= -2", (l5 - l10) <= -2)
    add("r3_p8085_home_ss", "R3: P8085 & home & start_sometimes", (d["price"] < 0.85) & home & ss)
    add("r3_p8085_ss_rest2", "R3: P8085 & start_sometimes & rest2", (d["price"] < 0.85) & ss & rest2)
    add("r3_props_ss_rest3p", "R3: props & start_sometimes & rest3+", is_prop & ss & rest3p)
    add("r3_rdf_ss", "R3: rest_diff>=1 & start_sometimes", rdf & ss)
    add("r3_abs4_ss", "R3: abs_spread<=4 & start_sometimes", (sp <= 4) & ss)
    add("r3_abs4_t34", "R3: abs_spread<=4 & three_in_four", (sp <= 4) & t34)
    add("r3_tr10p_b2b", "R3: min_trend_l10>=3 & b2b", tr10p & b2b)
    add("p1_start05", "P1: base_start_rate_l10<=0.5", sr <= 0.5)
    add("p1_3in4_rest2", "P1: three_in_four & rest_days==2", t34 & rest2)
    add("p1_lowband_start05", "P1: price 0.80-0.85 & start_rate<=0.5", (d["price"] < 0.85) & (sr <= 0.5))
    add("b2b", "b2b (provided)", b2b)
    add("rest3p", "rest_days >= 3", rest3p)
    add("three_in_four", "three_in_four", t34)
    add("l5_lt25", "base_l5_min < 25", l5 < 25)
    add("min_abs_shift_ge5", "|l5-season| >= 5", (l5 - seas).abs() >= 5)
    add("away_streak_ge2", "away_streak_ge2", d["away_streak_ge2"] == 1)
    add("props", "all props", is_prop)
    return R


def main():
    real, tg, glev = C.load_real()
    band = real[C.in_band(real)]
    disc = band[band["is_holdout"] == 0].copy()
    led = pd.read_csv(f"{OUT}/discovery_ledger.csv")

    crit = (led["n"] >= 30) & (led["games"] >= 8) & (led["edge"].abs() >= 0.01) & (led["fold_stable"])
    cand = led[crit].sort_values("p_cons").head(15).copy()

    frozen = {
        "lane": "GB200-007-R2 refill3 NBA G_minutes_rest",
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
        "holdout_look_disclosure": ("This is the 4th lane look at the Dec 28-29 holdout "
                                   "(pass1, pass2, refill2, then refill3); candidates frozen before "
                                   "this stream's single holdout scoring pass."),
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
            "discovery_p_cons": s["p_cons"], "fold_stable": s["fold_stable"],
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
