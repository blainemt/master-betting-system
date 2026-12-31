#!/usr/bin/env python3
"""Freeze GB200-015 refill2 candidate + reference rules from DISCOVERY outputs only.

Writes frozen_rules_refill2.json. Run before holdout_eval_refill2.py.
Holdout outcomes are NOT read here.
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import common2 as C

WORK = Path(C.WORK)


def parse_feature_rule(rule):
    clauses = []
    for part in rule.split(" AND "):
        k, v = part.split("=", 1)
        clauses.append({"feature": "f_" + k, "op": "==", "value": v})
    return clauses


def disc_record(r):
    def nz(x):
        return None if x is None or (isinstance(x, float) and not np.isfinite(x)) or pd.isna(x) else float(x)
    return {
        "n": int(r["n"]), "hits": int(r["hits"]), "hit": float(r["hit"]),
        "price": float(r["price"]), "edge": float(r["edge"]),
        "p2": nz(r.get("p2")), "p_cons": nz(r.get("p_cons")),
        "games": int(r["games"]),
        "fold_stable": bool(r.get("fold_stable", False)),
        "folds_same_sign": int(r.get("folds_same_sign", 0)) if pd.notna(r.get("folds_same_sign", np.nan)) else 0,
        "folds_valid": int(r.get("folds_valid", 0)) if pd.notna(r.get("folds_valid", np.nan)) else 0,
        "bh_pass": bool(r.get("bh_pass", False)),
        "bonf_pass": bool(r.get("bonf_pass", False)),
        "candidate_pass": bool(r.get("candidate_pass", False)),
    }


def main():
    rules = []
    seen = set()
    skipped = []

    def add(role, family, rule, rr, spec, direction=None):
        key = (role, rule, json.dumps(spec, sort_keys=True))
        if key in seen:
            return
        seen.add(key)
        rules.append({
            "variant_id": f"R2-{len(rules)+1:03d}", "role": role, "family": family,
            "rule": rule, "direction": direction or ("keep" if rr["edge"] > 0 else "avoid"),
            "discovery": rr, "holdout_spec": spec,
        })

    # ---- Family 1 real-leg candidates: top-20 fold-stable by p_cons ----
    L1 = pd.read_csv(WORK / "ledger_family1_real.csv")
    pool1 = L1[(L1.fold_stable) & (L1.edge.abs() >= 0.015) & (L1.n >= 40) & (L1.games >= 10)]
    cand1 = pool1.sort_values("p_cons").head(20)
    for _, r in cand1.iterrows():
        add("candidate", "real_new2", r["rule"], disc_record(r),
            {"type": "clauses", "clauses": parse_feature_rule(r["rule"])}, r["direction"])

    # ---- Family 2 role probe candidates: top-10 fold-stable by p_cons (not holdout-scorable) ----
    L2 = pd.read_csv(WORK / "ledger_family2_role.csv")
    pool2 = L2[(L2.fold_stable) & (L2.edge.abs() >= 0.015) & (L2.n >= 40) & (L2.games >= 8)]
    cand2 = pool2.sort_values("p_cons").head(10)
    for _, r in cand2.iterrows():
        add("candidate", "role_probe2", r["rule"], disc_record(r),
            {"type": "role_probe"}, r["direction"])

    # ---- Family 3 historical real-vig candidates: top-10 fold-stable (historical only) ----
    L3 = pd.read_csv(WORK / "ledger_family3_fs.csv")
    pool3 = L3[(L3.fold_stable) & (L3.edge.abs() >= 0.015) & (L3.n >= 40) & (L3.games >= 8)]
    cand3 = pool3.sort_values("p_cons").head(10)
    for _, r in cand3.iterrows():
        add("candidate", "hist_realvig2", r["rule"], disc_record(r),
            {"type": "hist_only"}, r["direction"])

    # ---- Family 4 Kalshi new rules mapped to real-leg predicates (top fold-stable) ----
    L4 = pd.read_csv(WORK / "ledger_family4_kalshi.csv")
    pool4 = L4[(L4.fold_stable) & (L4.edge.abs() >= 0.015) & (L4.n >= 40) & (L4.games >= 10)]
    cand4 = pool4.sort_values("p_cons").head(14)
    k_map = {
        "team_last_result": ("last_result", "=="),
        "team_rest3": ("rest3_own", "=="),
        "team_hot_form": ("hot_form", "=="),
        "team_close_game": ("close_game", "=="),
        "team_strength_bin": ("subj_win10_bin", "=="),
        "team_rested3": ("rested3", "=="),
        "team_density14": ("density14", "=="),
        "team_density7": ("density7", "=="),
        "team_road_three4": ("road_three4", "=="),
        "team_tired2": ("tired2", "=="),
        "team_gd_gap_bin": ("gd_gap_bin", "=="),
        "team_heavy_fav": ("heavy_fav", "=="),
        "team_heavy_dog": ("heavy_dog", "=="),
        "game_blowout_prone": ("blowout_prone", "=="),
        "game_close": ("close_game", "=="),
    }
    for _, r in cand4.iterrows():
        rule = r["rule"]
        clauses, ok = [], True
        for part in rule.split(" AND "):
            k, v = part.split("=", 1)
            if k == "stat" and v == "Spread":
                clauses.append({"feature": "f_market", "op": "in", "value": ["spread", "alt_spread"]})
            elif k == "legtype" and v == "game_team":
                clauses.append({"feature": "f_market", "op": "in", "value": ["spread", "alt_spread"]})
            elif k == "band" and v == "85-88":
                clauses.append({"feature": "price", "op": "between", "value": [0.85, 0.88]})
            elif k == "side":
                clauses.append({"feature": "f_side", "op": "==", "value": v})
            elif k in k_map:
                clauses.append({"feature": "f_" + k_map[k][0], "op": "==", "value": v})
            else:
                ok = False
                break
        if not ok:
            skipped.append(rule)
            continue
        add("candidate", "kalshi_mapped2", rule + " [mapped]", disc_record(r),
            {"type": "clauses", "clauses": clauses, "source_rule": rule}, r["direction"])

    # ---- References: baseline + all 1-way new dims from family1 ----
    disc = pd.read_parquet(WORK / "disc_real_features.parquet") if (WORK / "disc_real_features.parquet").exists() else None
    base_rr = {
        "n": 1013, "hits": 901, "hit": 0.8894, "price": 0.8769, "edge": 0.0126,
        "p2": 0.2722, "p_cons": 0.2722, "games": 168, "fold_stable": False,
        "folds_same_sign": 0, "folds_valid": 0, "bh_pass": False, "bonf_pass": False,
        "candidate_pass": False,
    }
    add("reference", "baseline", "baseline_all_discovery", base_rr,
        {"type": "clauses", "clauses": []}, "keep")
    ref1 = L1[(L1.depth == "1way")].sort_values("p_cons")
    for _, r in ref1.iterrows():
        add("reference", "real_new2_1way", r["rule"], disc_record(r),
            {"type": "clauses", "clauses": parse_feature_rule(r["rule"])}, r["direction"])

    # ---- Extra references: key strength / last-result / density 1-way from family2 & fs ----
    for rule in ["strength_bin=hi", "strength_bin=lo", "gd_gap_bin=heavy_fav",
                 "gd_gap_bin=heavy_dog", "heavy_fav=yes", "heavy_dog=yes", "close_game=yes"]:
        rr = L2[L2.rule == rule]
        if len(rr):
            add("reference", "role_probe2_1way", rule, disc_record(rr.iloc[0]),
                {"type": "role_probe"})
    for rule in ["strongest_fs_three4_own=yes"]:
        pass

    manifest = {
        "lane": "GB200-015-refill2", "sport": "nhl", "band": [0.80, 0.95],
        "frozen_before_holdout": True,
        "candidate_criteria": {
            "real_new2": "top-20 fold_stable cells ranked by conservative p_cons (max(cluster p, binomial p)) with |edge|>=1.5c + n>=40 + games>=10; BH on p_cons q<=0.10 passes 0/1436",
            "role_probe2": "top-10 fold_stable cells ranked by conservative p_cons with |edge|>=1.5c + n>=40 + games>=8; BH on p_cons passes 0/731; role features absent on holdout",
            "hist_realvig2": "top-10 fold_stable cells ranked by p_cons; historical real-vig only (2023-24 carries 413/427 rows); no independent holdout",
            "kalshi_mapped2": "top-14 fold_stable family4 new rules (757 variants, BH on p_cons 0/757) mapped to real-leg predicates; width/time rules skipped as unmappable",
        },
        "verdict_rule": {
            "holdout_inconclusive_if": "holdout n < 10 OR holdout games < 3 OR rule not holdout-scorable (role_probe / hist_only)",
            "confirmed_requires": [
                "discovery BH q<=0.10 pass on conservative p_cons (within its family)",
                "discovery fold_stable",
                "holdout edge same sign as discovery with |holdout edge|>=0.005",
            ],
            "not_confirmed_if": "holdout evaluable (n>=10, games>=3) but any CONFIRMED requirement fails",
        },
        "skipped_unmappable_kalshi": skipped,
        "n_rules": len(rules),
        "rules": rules,
    }
    (WORK / "frozen_rules_refill2.json").write_text(json.dumps(manifest, indent=1, default=str))
    print(f"frozen rules: {len(rules)} (candidates {sum(1 for x in rules if x['role']=='candidate')}, "
          f"references {sum(1 for x in rules if x['role']=='reference')}), skipped {len(skipped)}")
    for x in rules:
        if x["role"] == "candidate":
            print(x["variant_id"], x["family"], x["rule"], "| edge", x["discovery"]["edge"])


if __name__ == "__main__":
    main()
