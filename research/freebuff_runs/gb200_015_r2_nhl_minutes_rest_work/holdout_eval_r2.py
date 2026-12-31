#!/usr/bin/env python3
"""Score GB200-015 R2 (refill pass 3) FROZEN rules once on the untouched holdout.

Holdout rows (is_holdout == 1, placed 2026-12-28/29) are read ONLY here after
frozen_rules_r2.json exists.
"""
import json
import numpy as np
import pandas as pd
import scan_family1_real_r2 as F1
import common_r2 as C

WORK = C.WORK


def build_holdout():
    d = F1.enrich_real().reset_index(drop=True)
    F = F1.make_feats(d)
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
            m &= ((pd.to_numeric(s, errors="coerce") >= lo).values &
                  (pd.to_numeric(s, errors="coerce") < hi).values)
        else:
            m &= False
    return m


def main():
    manifest = json.load(open(f"{WORK}/frozen_rules_r2.json"))
    B = build_holdout()
    base = C.cluster_stats(B, "y", "game_key")
    summary = {
        "lane": "GB200-015-R2-refill3", "sport": "nhl", "band": [0.80, 0.95],
        "holdout_scored_once": True,
        "holdout_dates": sorted(B.placed_date.unique().tolist()),
        "holdout_n": int(len(B)),
        "holdout_games": int(B.game_key.nunique()),
        "holdout_market_mix": B.mtype2.fillna("na").value_counts().to_dict(),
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
        disc = x["discovery"]
        if not scorable:
            verdict = "INCONCLUSIVE"
            reason = "not holdout-scorable (role_probe / hist_only / unmapped)"
        elif h["n"] < 10 or h["games"] < 3:
            verdict = "INCONCLUSIVE"
            reason = f"holdout n={h['n']}, games={h['games']} below evaluable threshold"
        else:
            same_sign = (h["edge"] > 0 and disc["edge"] > 0) or (h["edge"] < 0 and disc["edge"] < 0)
            confirmed = (bool(disc.get("bh_pass")) and bool(disc.get("fold_stable")) and
                         same_sign and abs(h["edge"]) >= 0.005)
            verdict = "CONFIRMED" if confirmed else "NOT CONFIRMED"
            if not disc.get("bh_pass"):
                reason = "discovery BH on p_cons not passed (0/3957); CONFIRMED impossible"
            elif not disc.get("fold_stable"):
                reason = "discovery not fold-stable"
            elif not same_sign:
                reason = "holdout sign opposite"
            elif abs(h["edge"]) < 0.005:
                reason = "holdout |edge| < 0.5c"
            else:
                reason = "confirmed"
        if scorable and h["n"] > 0:
            pvals_valid.append((x["variant_id"], h["p_cons"]))
        summary["rules"].append({
            "variant_id": x["variant_id"], "role": x["role"], "family": x["family"],
            "rule": x["rule"], "note": x.get("note", ""),
            "discovery_edge": disc["edge"], "discovery_n": disc["n"],
            "discovery_hit": disc["hit"], "discovery_price": disc["price"],
            "discovery_p_cons": disc["p_cons"], "discovery_fold_stable": disc["fold_stable"],
            "discovery_bh_pass": disc["bh_pass"],
            "holdout": h, "scorable": scorable,
            "verdict": verdict, "reason": reason, "direction": x.get("direction"),
        })

    # holdout BH across scorable rules
    pv = [p for _, p in pvals_valid if p is not None and np.isfinite(p)]
    bh_hold = int(C.bh_pass(np.asarray(pv, float), q=0.10).sum()) if pv else 0
    summary["holdout_bh_pass_scorable"] = bh_hold
    summary["verdict_counts_candidates"] = pd.Series(
        [r["verdict"] for r in summary["rules"] if r["role"] == "candidate"]).value_counts().to_dict()
    summary["verdict_counts_all"] = pd.Series(
        [r["verdict"] for r in summary["rules"]]).value_counts().to_dict()
    json.dump(summary, open(f"{WORK}/holdout_eval_r2.json", "w"), indent=1, default=str)
    print(json.dumps({k: v for k, v in summary.items() if k != "rules"}, indent=1, default=str))
    for r in summary["rules"]:
        if r["role"] == "candidate":
            print(f"{r['variant_id']} [{r['family']}] {r['rule']} | disc n={r['discovery_n']} "
                  f"edge={r['discovery_edge']:+.4f} p={r['discovery_p_cons']} | hold n={r['holdout']['n']} "
                  f"hit={r['holdout']['hit']} edge={r['holdout']['edge']} | {r['verdict']}")


if __name__ == "__main__":
    main()
