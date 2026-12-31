#!/usr/bin/env python3
"""Freeze GB200-015 refill1 candidate + reference rules from DISCOVERY outputs only.

Writes frozen_rules.json. Run before holdout_eval.py. Holdout outcomes are not read here.
"""
import json
from pathlib import Path
import pandas as pd
import numpy as np
import common_nhl as C

WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_015_refill1_nhl_minutes_rest_work")


def parse_feature_rule(rule):
    clauses = []
    for part in rule.split(" AND "):
        k, v = part.split("=", 1)
        clauses.append({"feature": "f_" + k, "op": "==", "value": v})
    return clauses


def disc_record(r):
    return {
        "n": int(r["n"]), "hits": int(r["hits"]), "hit": float(r["hit"]),
        "price": float(r["price"]), "edge": float(r["edge"]),
        "p2": None if pd.isna(r.get("p2")) else float(r["p2"]),
        "p_cons": None if (("p_cons" not in r) or pd.isna(r.get("p_cons"))) else float(r["p_cons"]),
        "games": int(r["games"]),
        "fold_stable": bool(r.get("fold_stable", False)),
        "folds_same_sign": int(r.get("folds_same_sign", 0)) if not pd.isna(r.get("folds_same_sign")) else 0,
        "folds_valid": int(r.get("folds_valid", 0)) if not pd.isna(r.get("folds_valid")) else 0,
        "bh_pass": bool(r.get("bh_pass", False)),
        "bonf_pass": bool(r.get("bonf_pass", False)),
        "candidate_pass": bool(r.get("candidate_pass", False)),
    }


def main():
    rules = []
    seen = set()

    def add(role, family, rule, rr, spec, direction=None):
        key = (role, rule, json.dumps(spec, sort_keys=True))
        if key in seen:
            return
        seen.add(key)
        rules.append({
            "variant_id": f"R1-{len(rules)+1:03d}", "role": role, "family": family,
            "rule": rule, "direction": direction or ("keep" if rr["edge"] > 0 else "avoid"),
            "discovery": rr, "holdout_spec": spec,
        })

    # ---- Family 1 real-leg candidates: top fold-stable cells by conservative p_cons ----
    # (BH on p_cons passes 0/680; selection follows GB200-007 style: fold-stable + n/games/edge,
    #  ranked by p_cons; CONFIRMED still requires a discovery BH pass, so none can be CONFIRMED)
    L1 = pd.read_csv(WORK / "ledger_family1_real.csv")
    pool1 = L1[(L1.fold_stable) & (L1.edge.abs() >= 0.015) & (L1.n >= 40) & (L1.games >= 10)]
    cand1 = pool1.sort_values("p_cons").head(20)
    for _, r in cand1.iterrows():
        add("candidate", "real_new", r["rule"], disc_record(r),
            {"type": "clauses", "clauses": parse_feature_rule(r["rule"])}, r["direction"])

    # ---- Family 2 role probe candidates: top fold-stable by p_cons (role cols absent on holdout) ----
    L2 = pd.read_csv(WORK / "ledger_family2_role.csv")
    pool2 = L2[(L2.fold_stable) & (L2.edge.abs() >= 0.015) & (L2.n >= 40) & (L2.games >= 8)]
    cand2 = pool2.sort_values("p_cons").head(10)
    for _, r in cand2.iterrows():
        add("candidate", "role_probe", r["rule"], disc_record(r),
            {"type": "role_probe"}, r["direction"])

    # ---- Family 4 Kalshi-universe top BH/Bonferroni rules mapped to real-leg predicates ----
    L4 = pd.read_csv(WORK / "ledger_family4_kalshi.csv")
    kalshi_winners = [
        ("any_b2b_game=yes AND stat=Spread",
         [{"feature": "f_any_b2b_game", "op": "==", "value": "yes"},
          {"feature": "f_market", "op": "in", "value": ["spread", "alt_spread"]}]),
        ("any_four6_game=yes AND stat=Spread",
         [{"feature": "f_any_four6_game", "op": "==", "value": "yes"},
          {"feature": "f_market", "op": "in", "value": ["spread", "alt_spread"]}]),
        ("stat=Spread AND any_b2b_game=yes AND band=85-88",
         [{"feature": "f_market", "op": "in", "value": ["spread", "alt_spread"]},
          {"feature": "f_any_b2b_game", "op": "==", "value": "yes"},
          {"feature": "price", "op": "between", "value": [0.85, 0.88]}]),
        ("stat=Spread AND any_three4_game=yes AND band=85-88",
         [{"feature": "f_market", "op": "in", "value": ["spread", "alt_spread"]},
          {"feature": "f_any_three4_game", "op": "==", "value": "yes"},
          {"feature": "price", "op": "between", "value": [0.85, 0.88]}]),
        ("stat=Spread AND any_four6_game=yes AND band=85-88",
         [{"feature": "f_market", "op": "in", "value": ["spread", "alt_spread"]},
          {"feature": "f_any_four6_game", "op": "==", "value": "yes"},
          {"feature": "price", "op": "between", "value": [0.85, 0.88]}]),
        ("stat=Total AND any_b2b_game=yes AND band=91-93",
         [{"feature": "f_market", "op": "==", "value": "total"},
          {"feature": "f_any_b2b_game", "op": "==", "value": "yes"},
          {"feature": "price", "op": "between", "value": [0.91, 0.93]}]),
        ("team_b2b=yes AND stat=Spread",
         [{"feature": "f_market", "op": "in", "value": ["spread", "alt_spread"]},
          {"feature": "f_b2b", "op": "==", "value": "b2b"}]),
        ("team_four6=yes AND stat=Spread",
         [{"feature": "f_market", "op": "in", "value": ["spread", "alt_spread"]},
          {"feature": "f_four6_own", "op": "==", "value": "yes"}]),
        ("opp_b2b_team=yes AND stat=Spread",
         [{"feature": "f_market", "op": "in", "value": ["spread", "alt_spread"]},
          {"feature": "f_opp_b2b", "op": "==", "value": "opp_b2b"}]),
    ]
    for krule, clauses in kalshi_winners:
        rr = L4[L4.rule == krule]
        if len(rr) == 0:
            continue
        r = rr.iloc[0]
        add("candidate", "kalshi_mapped", krule + " [mapped]", disc_record(r),
            {"type": "clauses", "clauses": clauses, "source_rule": krule}, r["direction"])

    # ---- References: baseline, 1-way new dims, prior rest rules ----
    base_mask = pd.Series(False, index=L1.index)
    base_rr = {
        "n": 1013, "hits": 901, "hit": 0.8894, "price": 0.8769, "edge": 0.0126, "p2": 0.2722, "p_cons": 0.4306,
        "games": 168, "fold_stable": False, "folds_same_sign": 0, "folds_valid": 0,
        "bh_pass": False, "bonf_pass": False, "candidate_pass": False,
    }
    add("reference", "baseline", "baseline_all_discovery", base_rr, {"type": "baseline"}, "neutral")
    oneway = L1[L1.depth == "1way"].copy()
    for _, r in oneway.iterrows():
        if r["rule"].endswith("=na") or r["rule"].endswith("=unk"):
            continue
        add("reference", "real_new_1way", r["rule"], disc_record(r),
            {"type": "clauses", "clauses": parse_feature_rule(r["rule"])}, r["direction"])
    # prior 009 rest/min rules (compute discovery stats from compact disc features if absent)
    disc = pd.read_parquet(WORK / "disc_real_features.parquet")
    def disc_from_rule(rule):
        clauses = parse_feature_rule(rule)
        m = np.ones(len(disc), dtype=bool)
        for cl in clauses:
            m &= (disc[cl["feature"]].astype(str).values == str(cl["value"]))
        g = disc[m]
        st = C.cluster_stats(g, "y", "game_key")
        fi = C.fold_info(g, min_n=10)
        return disc_record({**st, **fi})
    for rule in ["b2b=b2b", "opp_b2b=opp_b2b", "rest_prior=b2b", "rest_prior=3d+",
                 "band5=86-89 AND opp_b2b=opp_b2b", "band5=83-86 AND b2b=b2b"]:
        rr = L1[L1.rule == rule]
        if len(rr) == 0:
            rec = disc_from_rule(rule)
        else:
            rec = disc_record(rr.iloc[0])
        add("reference", "prior_rest", rule, rec,
            {"type": "clauses", "clauses": parse_feature_rule(rule)},
            "keep" if rec["edge"] > 0 else "avoid")
    # family2 prior role references (not holdout scorable)
    for rule in ["l10_mean=1.0+", "l10_rate=0.7-0.9", "l5_min=<15", "l5_min=20+"]:
        rr = L2[L2.rule == rule]
        if len(rr):
            r = rr.iloc[0]
            add("reference", "prior_role", rule, disc_record(r), {"type": "role_probe"}, r["direction"])

    manifest = {
        "lane": "GB200-015-refill1", "sport": "nhl", "band": [0.80, 0.95],
        "frozen_before_holdout": True,
        "candidate_criteria": {
            "real_new": "top-20 fold_stable cells ranked by conservative p_cons (max(cluster p, binomial p)) with |edge|>=1.5c + n>=40 + games>=10; BH on p_cons q<=0.10 passes 0/680",
            "role_probe": "top-10 fold_stable cells ranked by conservative p_cons with |edge|>=1.5c + n>=40 + games>=8; BH on p_cons q<=0.10 passes 0/827",
            "kalshi_mapped": "top fold-stable family4 (622 variants, BH on p_cons 0/622) rules mapped to real-leg predicates; supporting universe",
        },
        "verdict_rule": {
            "holdout_inconclusive_if": "holdout n < 10 OR holdout games < 3",
            "confirmed_requires": [
                "discovery BH q<=0.10 pass on conservative p_cons (within its family)",
                "discovery fold_stable",
                "holdout edge same sign as discovery with |holdout edge|>=0.005",
            ],
            "not_confirmed_if": "holdout evaluable (n>=10, games>=3) but any CONFIRMED requirement fails",
        },
        "n_rules": len(rules),
        "rules": rules,
    }
    (WORK / "frozen_rules.json").write_text(json.dumps(manifest, indent=1, default=str))
    print(f"frozen rules: {len(rules)} (candidates {sum(1 for x in rules if x['role']=='candidate')}, "
          f"references {sum(1 for x in rules if x['role']=='reference')})")
    for x in rules:
        if x["role"] == "candidate":
            print(x["variant_id"], x["family"], x["direction"], x["rule"], "| D n=", x["discovery"]["n"],
                  "edge=", x["discovery"]["edge"])


if __name__ == "__main__":
    main()
