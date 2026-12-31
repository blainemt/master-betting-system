#!/usr/bin/env python3
"""Freeze pre-holdout rule set for GB200-007-R2 (discovery-only selection)."""
import json
import hashlib
import pandas as pd
import common_r2 as C


def ref_rules(d):
    """Reference rules (not selection-ranked; frozen before holdout pass)."""
    R = {}

    def add(k, rule, mask):
        R[k] = {"rule": rule, "mask": mask.fillna(False).astype(bool)}

    sr = d["base_start_rate_l10"]
    l5 = d["base_l5_min"]
    sp = d["abs_spread"]
    add("band_80_85", "price 0.80-0.85", d["price"] < 0.85)
    add("band_85_90", "price 0.85-0.90", (d["price"] >= 0.85) & (d["price"] < 0.90))
    add("band_90_95", "price 0.90-0.95", d["price"] >= 0.90)
    add("r1_lowband_start05", "R1: price 0.80-0.85 & start_rate<=0.5",
        (d["price"] < 0.85) & (sr <= 0.5))
    add("r1_lowband_l5lt25", "R1: price 0.80-0.85 & base_l5_min<25",
        (d["price"] < 0.85) & (l5 < 25))
    add("r1_start05", "R1: base_start_rate_l10<=0.5", sr <= 0.5)
    add("r1_3in4_rest2", "R1: three_in_four & rest_days==2",
        (d["three_in_four"] == 1) & (d["rest_days"] == 2))
    add("r1_mintrend5", "R1: min_trend (l5-season) >= +5", (d["base_l5_min"] - d["base_season_min"]) >= 5)
    add("r1_spread12_pts", "R1: abs_spread>=12 & prop_pts",
        (sp >= 12) & (d["mtype"] == "prop_pts"))
    add("start_strict_0_05", "new: start_rate in (0,0.5] strict", (sr > 0) & (sr <= 0.5))
    add("l5_lt25", "base_l5_min < 25", l5 < 25)
    add("l5_ge28", "base_l5_min >= 28", l5 >= 28)
    add("start_ge08", "base_start_rate_l10 >= 0.8", sr >= 0.8)
    add("min_accel_le_m2", "new: min_accel (l5-l10) <= -2", (d["base_l5_min"] - d["base_l10_min"]) <= -2)
    add("min_abs_shift_ge5", "new: |l5-season| >= 5", (d["base_l5_min"] - d["base_season_min"]).abs() >= 5)
    add("base_n_le5", "base_n <= 5", d["base_n"] <= 5)
    add("b2b", "b2b (provided)", d["b2b"] == True)
    add("three_in_four", "three_in_four (schedule-derived)", d["three_in_four"] == 1)
    add("three_in_five", "new: three_in_five", d["three_in_five"] == 1)
    add("four_in_six", "four_in_six", d["four_in_six"] == 1)
    add("next_short", "new: next_short (plays next day)", d["next_short"] == 1)
    add("next7_ge4", "new: next7_ge4", d["next7_ge4"] == 1)
    add("road5_ge3", "new: road5_ge3", d["road5_ge3"] == 1)
    add("rest_adv2", "new: rest_adv2", d["rest_adv2"] == 1)
    add("rest_disadv2", "new: rest_disadv2", d["rest_disadv2"] == 1)
    add("both_three_in_four", "new: both_three_in_four", d["both_three_in_four"] == 1)
    add("opp_rested3", "new: opp_rested3", d["opp_rested3"] == 1)
    add("rest_ge3", "rest_days >= 3 (provided)", d["rest_days"] >= 3)
    add("spread6_12_pts", "new: abs_spread [6,12) & prop_pts",
        (sp >= 6) & (sp < 12) & (d["mtype"] == "prop_pts"))
    add("spread9_12_ast", "new: abs_spread [9,12) & prop_ast",
        (sp >= 9) & (sp < 12) & (d["mtype"] == "prop_ast"))
    add("away_streak2_b2b", "new: away_streak_ge2 & b2b", (d["away_streak_ge2"] == 1) & (d["b2b_s"] == 1))
    add("props_next_short", "new: all props & next_short", (d["is_prop"] == True) & (d["next_short"] == 1))
    add("rs_lowband_combo", "new: price<0.85 & (start<=0.5 or l5<25)",
        (d["price"] < 0.85) & ((sr <= 0.5) | (l5 < 25)))
    return R


def main():
    real, tg, glev = C.load_real()
    band = real[C.in_band(real)]
    disc = band[band["is_holdout"] == 0].copy()
    led = pd.read_csv(f"{C.WORK}/discovery_ledger.csv")

    crit = (led["n"] >= 30) & (led["games"] >= 8) & (led["edge"].abs() >= 0.01) & (led["fold_stable"])
    cand = led[crit].sort_values("p_cons").head(20).copy()

    frozen = {
        "lane": "GB200-007-R2 NBA G_minutes_rest",
        "band": [C.BAND_LO, C.BAND_HI],
        "sport": "nba",
        "selection_rule": {
            "discovery_n_min": 30, "discovery_games_min": 8, "abs_edge_min": 0.01,
            "fold_stable": True, "max_candidates": 20, "rank": "p_cons ascending",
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

    refs = ref_rules(disc)
    for k, v in refs.items():
        s = C.summarize(disc, v["mask"])
        frozen["references"].append({
            "id": k, "rule": v["rule"], "discovery_n": s["n"], "discovery_hit": s["hit"],
            "discovery_price": s["price"], "discovery_edge": s["edge"],
            "discovery_p_cons": s["p_cons"], "fold_stable": s["fold_stable"],
        })

    with open(f"{C.WORK}/frozen_rules.json", "w") as f:
        json.dump(C.clean_json(frozen), f, indent=1)
    raw = open(f"{C.WORK}/frozen_rules.json", "rb").read()
    sha = hashlib.sha256(raw).hexdigest()
    with open(f"{C.WORK}/frozen_rules.sha256", "w") as f:
        f.write(sha + "\n")
    print("frozen candidates:", len(frozen["candidates"]), "references:", len(frozen["references"]), "sha256:", sha)
    print("candidate rules:")
    for c in frozen["candidates"]:
        print(" ", c["id"], c["rule"], "n=", c["discovery_n"], "edge=%.4f" % c["discovery_edge"], "p=%.4f" % c["discovery_p_cons"])


if __name__ == "__main__":
    main()
