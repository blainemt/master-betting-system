#!/usr/bin/env python3
"""Freeze R3 candidate + reference rules from discovery ledgers BEFORE holdout scoring."""
import json
import pandas as pd
import numpy as np
import common_r3 as C

WORK = C.WORK

RULES = [
    # (family, rule, role, holdout_scorable)
    ("real_r3new", "p_blowout_bin=high AND three4_game=yes", "candidate", True),
    ("real_r3new", "next_b2b=no AND pre_close10_bin=high", "candidate", True),
    ("real_r3new", "market=prop_pts AND next_b2b=no AND band5=83-86", "candidate", True),
    ("real_r3new", "homestand=1 AND pre_close10_bin=high", "candidate", True),
    ("real_r3new", "model_edge_bin=pos0-2c AND pre_close10_bin=high", "candidate", True),
    ("real_r3new", "any_next_b2b_game=no AND three4_own=yes", "candidate", True),
    ("real_r3new", "next_g4=1 AND pre_close10_bin=high", "candidate", True),
    ("real_r3new", "three4_pos=3 AND home_away=away", "candidate", True),
    ("real_r3new", "p_blowout_bin=high AND any_b2b_game=yes", "candidate", True),
    ("real_r3new", "p_blowout_bin=high AND market=prop_pts", "candidate", True),
    ("real_r3new", "p_blowout_bin=high AND side=no", "candidate", True),
    ("real_r3new", "any_next_b2b_game=no AND pre_close10_bin=high", "candidate", True),
    ("real_r3new", "slate_size=big9+ AND any_b2b_game=yes", "candidate", True),
    ("real_r3new", "model_edge_bin=pos0-2c AND pre_close10_bin=low", "candidate_avoid", True),
    ("role_r3new", "toi_b2b_delta=steady AND strength_bin=hi", "candidate", False),
    ("role_r3new", "pre_close10_bin=high AND strength_bin=hi", "candidate", False),
    ("role_r3new", "homestand=1 AND strength_bin=hi", "candidate", False),
    ("role_r3new", "next_b2b=no AND l5_18=lt18", "candidate", False),
    ("role_r3new", "pre_close10_bin=low AND next_b2b=yes", "candidate_avoid", False),
    ("hist_realvig_r3new", "pre_close10_bin=high", "reference_mapped", True),
    ("hist_realvig_r3new", "pre_close10_bin=low", "reference_mapped", True),
    ("hist_realvig_r3new", "three4_pos=3", "reference_mapped", True),
    ("hist_realvig_r3new", "homestand=1 AND three4_own=yes", "reference_mapped", True),
    ("hist_realvig_r3new", "next_b2b=no AND close_ml_bin=<.45", "reference", False),
    ("kalshi_r3new", "team_next_g4=1 AND band=85-88", "candidate", False),
    ("kalshi_r3new", "p_blowout_bin=high AND band=85-88", "candidate", False),
    # 1-way reference dims in real legs
    ("real_r3new", "p_blowout_bin=high", "reference", True),
    ("real_r3new", "next_b2b=no", "reference", True),
    ("real_r3new", "next_b2b=yes", "reference", True),
    ("real_r3new", "three4_pos=3", "reference", True),
    ("real_r3new", "homestand=1", "reference", True),
    ("real_r3new", "slate_size=big9+", "reference", True),
    ("real_r3new", "weekend=weekend", "reference", True),
    ("real_r3new", "model_edge_bin=pos0-2c", "reference", True),
    ("real_r3new", "pre_close10_bin=high", "reference", True),
    ("real_r3new", "pre_close10_bin=low", "reference", True),
]


def parse_clauses(rule):
    cls = []
    for tok in rule.split(" AND "):
        k, v = tok.split("=", 1)
        cls.append({"feature": "f_" + k.strip(), "op": "==", "value": v.strip()})
    return cls


def main():
    L = pd.read_csv(f"{WORK}/combined_ledger_r3.csv")
    import os
    rt = json.load(open(f"{WORK}/redteam_r3.json")) if os.path.exists(f"{WORK}/redteam_r3.json") else {}
    fallback = {
        ("real_r3new", "pre_close10_bin=high"): rt.get("B_real_close10_high"),
        ("real_r3new", "pre_close10_bin=low"): None,
        ("hist_realvig_r3new", "pre_close10_bin=high"): rt.get("B_hist_close10_high"),
        ("hist_realvig_r3new", "pre_close10_bin=low"): None,
    }
    out = {"lane": "GB200-015-R3", "frozen_before_holdout": True,
           "band": [0.80, 0.95], "sport": "nhl", "rules": []}
    for i, (fam, rule, role, scorable) in enumerate(RULES, start=1):
        sub = L[(L.family == fam) & (L.rule == rule)]
        if len(sub) == 0:
            fb = fallback.get((fam, rule))
            if fb is None:
                print("MISSING", fam, rule)
                continue
            disc = {
                "n": int(fb["n"]), "hits": int(fb.get("hits", round(fb["hit"] * fb["n"]))),
                "hit": float(fb["hit"]), "price": float(fb["price"]),
                "edge": float(fb["edge"]), "p_cons": float(fb["p_cons"]),
                "games": int(fb.get("games", 0)), "fold_stable": True,
                "folds_same_sign": 0, "folds_valid": 0,
                "bh_pass": False, "bonf_pass": False,
                "source": "redteam_r3_discovery_only",
            }
        else:
            r = sub.iloc[0]
            disc = {
                "n": int(r.n), "hits": int(r.hits), "hit": float(r.hit),
                "price": float(r.price), "edge": float(r.edge),
                "p_cons": float(r.p_cons), "games": int(r.games),
                "fold_stable": bool(r.fold_stable), "folds_same_sign": int(r.folds_same_sign),
                "folds_valid": int(r.folds_valid), "bh_pass": bool(r.bh_pass),
                "bonf_pass": bool(r.bonf_pass),
            }
        out["rules"].append({
            "variant_id": f"R3-{i:03d}", "family": fam, "rule": rule, "role": role,
            "holdout_spec": {"type": "clauses", "clauses": parse_clauses(rule)}
            if scorable else {"type": "unscorable"},
            "discovery": disc,
        })
    json.dump(out, open(f"{WORK}/frozen_rules_r3.json", "w"), indent=1)
    print("frozen", len(out["rules"]), "rules; scorable:",
          sum(1 for x in out["rules"] if x["holdout_spec"]["type"] == "clauses"))


if __name__ == "__main__":
    main()
