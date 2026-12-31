#!/usr/bin/env python3
"""Score GB200-015 refill2 FROZEN rules once on the untouched 2026-12-28/29 holdout.

Holdout rows (is_holdout == 1) are read ONLY here, after frozen_rules_refill2.json exists.
"""
import json
import numpy as np
import pandas as pd
import scan_family1_real as F1
import common2 as C

WORK = C.WORK


def build_holdout():
    d = F1.enrich_real().reset_index(drop=True)
    F = F1.make_feats(d)
    has = d.subject_team.notna()
    F["f_three4_own"] = np.where(~has, "na",
                                 np.where(pd.isna(d.s_three4), "na",
                                          np.where(d.s_three4 == 1, "yes", "no")))
    F["f_four6_own"] = np.where(~has, "na",
                                np.where(pd.isna(d.s_four6), "na",
                                         np.where(d.s_four6 == 1, "yes", "no")))
    F["f_three4_game"] = np.where(pd.isna(d.g_any_three4), "unk",
                                  np.where(d.g_any_three4 == 1, "yes", "no"))
    F["f_any_b2b_game"] = np.where(pd.isna(d.g_any_b2b), "unk",
                                   np.where(d.g_any_b2b == 1, "yes", "no"))
    B = pd.concat([d, F], axis=1)
    return B[B.is_holdout == 1].copy().reset_index(drop=True)


def resolve_col(B, feat):
    if feat in B.columns:
        return feat
    if ("f_" + feat) in B.columns:
        return "f_" + feat
    return None


def apply_clauses(B, clauses):
    if not clauses:
        return pd.Series(True, index=B.index)
    m = pd.Series(True, index=B.index)
    for cl in clauses:
        col = resolve_col(B, cl["feature"])
        if col is None:
            return pd.Series(False, index=B.index)
        s = B[col]
        op = cl["op"]
        v = cl["value"]
        if op == "==":
            m &= (s.astype(str).values == str(v))
        elif op == "in":
            m &= s.astype(str).isin([str(x) for x in v]).values
        elif op == "between":
            lo, hi = float(v[0]), float(v[1])
            m &= (pd.to_numeric(s, errors="coerce") >= lo).values & \
                 (pd.to_numeric(s, errors="coerce") < hi).values
        else:
            m &= False
    return m


def main():
    manifest = json.load(open(f"{WORK}/frozen_rules_refill2.json"))
    B = build_holdout()
    base = C.cluster_stats(B, "y", "game_key")
    summary = {
        "lane": "GB200-015-refill2", "sport": "nhl", "band": [0.80, 0.95],
        "holdout_scored_once": True,
        "holdout_dates": sorted(B.placed_date.unique().tolist()),
        "holdout_n": int(len(B)),
        "holdout_games": int(B.game_key.nunique()),
        "holdout_market_mix": B.mtype.fillna("na").value_counts().to_dict(),
        "holdout_subject_strength_nonnull": int(B.s_pre_win10.notna().sum()),
        "baseline_holdout": base,
        "n_frozen_rules": len(manifest["rules"]),
        "rules": [],
    }
    pvals_valid = []
    for x in manifest["rules"]:
        spec = x["holdout_spec"]
        typ = spec.get("type")
        if typ == "clauses":
            m = apply_clauses(B, spec.get("clauses", []))
            g = B[m]
            if len(g) == 0:
                h = {"n": 0, "hits": 0, "hit": None, "price": None, "edge": None,
                     "games": 0, "p_cons": None}
            else:
                h = C.cluster_stats(g, "y", "game_key")
                h = {k: h.get(k) for k in ("n", "hits", "hit", "price", "edge",
                                           "p_cons", "p_binom", "p2", "games")}
            scorable = True
        else:
            h = {"n": 0, "hits": 0, "hit": None, "price": None, "edge": None,
                 "games": 0, "p_cons": None}
            scorable = False
        # verdict
        disc = x["discovery"]
        if not scorable:
            verdict = "INCONCLUSIVE"
            reason = "not holdout-scorable (" + str(typ) + ")"
        elif h["n"] < 10 or h["games"] < 3:
            verdict = "INCONCLUSIVE"
            reason = f"holdout n={h['n']}, games={h['games']} below evaluable threshold"
        else:
            same_sign = (h["edge"] > 0 and disc["edge"] > 0) or (h["edge"] < 0 and disc["edge"] < 0)
            confirmed = (bool(disc.get("bh_pass")) and bool(disc.get("fold_stable")) and
                         same_sign and abs(h["edge"]) >= 0.005)
            verdict = "CONFIRMED" if confirmed else "NOT CONFIRMED"
            if not disc.get("bh_pass"):
                reason = "discovery BH on p_cons not passed (0/var); CONFIRMED impossible"
            elif not disc.get("fold_stable"):
                reason = "discovery not fold-stable"
            elif not same_sign:
                reason = "holdout sign opposite"
            elif abs(h["edge"]) < 0.005:
                reason = "holdout |edge| < 0.5c"
            else:
                reason = "confirmed"
        rec = {
            "variant_id": x["variant_id"], "role": x["role"], "family": x["family"],
            "rule": x["rule"], "direction": x["direction"],
            "discovery": disc, "holdout": h,
            "holdout_scorable": scorable, "verdict": verdict, "reason": reason,
        }
        summary["rules"].append(rec)
        if scorable and h["n"] >= 10 and h["p_cons"] is not None:
            pvals_valid.append((rec, h["p_cons"]))
    # holdout BH on p_cons among evaluable scorable rules
    if pvals_valid:
        pv = np.array([p for _, p in pvals_valid], float)
        passed = C.bh_pass(pv, q=0.10)
        pass_ids = [pvals_valid[i][0]["variant_id"] for i in range(len(pv)) if passed[i]]
    else:
        pass_ids = []
    summary["holdout_bh_q10_pass_rules"] = pass_ids
    cands = [r for r in summary["rules"] if r["role"] == "candidate"]
    summary["candidate_verdict_counts"] = pd.Series([r["verdict"] for r in cands]).value_counts().to_dict()
    summary["candidate_verdict_counts_by_family"] = {
        fam: pd.Series([r["verdict"] for r in cands if r["family"] == fam]).value_counts().to_dict()
        for fam in sorted(set(r["family"] for r in cands))
    }
    json.dump(summary, open(f"{WORK}/holdout_eval_refill2.json", "w"), indent=2, default=str)
    print(json.dumps({k: summary[k] for k in ["holdout_n", "holdout_games", "holdout_dates",
                                              "holdout_market_mix", "holdout_subject_strength_nonnull",
                                              "baseline_holdout", "n_frozen_rules",
                                              "candidate_verdict_counts",
                                              "candidate_verdict_counts_by_family",
                                              "holdout_bh_q10_pass_rules"]}, indent=2, default=str))
    print("\nEvaluable candidates:")
    for r in cands:
        if r["holdout_scorable"]:
            h = r["holdout"]
            print(f"{r['variant_id']} {r['family']:14s} {r['rule'][:58]:58s} disc n={r['discovery']['n']:4d} edge={r['discovery']['edge']:+.4f} | hold n={h['n']:3d} hit={h['hit']} edge={h['edge']} g={h['games']} -> {r['verdict']}")


if __name__ == "__main__":
    main()
