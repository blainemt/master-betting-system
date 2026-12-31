#!/usr/bin/env python3
"""Score GB200-015 R3 FROZEN rules once on the untouched holdout.

Holdout rows (is_holdout == 1, placed 2026-12-28/29) are read ONLY here after
frozen_rules_r3.json exists. Research only; no writes outside this work dir.
"""
import json
import numpy as np
import pandas as pd
import scan_family1_real_r3 as F1
import common_r3 as C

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
        v = cl["value"]
        if cl["op"] == "==":
            m &= (s.astype(str).values == str(v))
        else:
            m &= False
    return m


def main():
    manifest = json.load(open(f"{WORK}/frozen_rules_r3.json"))
    B = build_holdout()
    base = C.cluster_stats(B, "y", "game_key")
    summary = {
        "lane": "GB200-015-R3", "sport": "nhl", "band": [0.80, 0.95],
        "holdout_scored_once": True,
        "holdout_dates": sorted(B.placed_date.unique().tolist()),
        "holdout_n": int(len(B)), "holdout_games": int(B.game_key.nunique()),
        "holdout_market_mix": B.mtype2.fillna("na").value_counts().to_dict(),
        "holdout_p_blowout_nonnull": int(B.g_p_blowout.notna().sum()),
        "baseline_holdout": base,
        "n_frozen_rules": len(manifest["rules"]),
        "rules": [],
    }
    pvals = []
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
                st = C.cluster_stats(g, "y", "game_key")
                h = {k: st.get(k) for k in ("n", "hits", "hit", "price", "edge",
                                            "p_cons", "p_binom", "p2", "games")}
            scorable = True
        else:
            h = {"n": 0, "hits": 0, "hit": None, "price": None, "edge": None,
                 "games": 0, "p_cons": None}
            scorable = False
        disc = x["discovery"]
        if not scorable:
            verdict = "INCONCLUSIVE"
            reason = "not holdout-scorable (role_probe / hist-only / unmapped)"
        elif h["n"] < 10 or h["games"] < 3:
            verdict = "INCONCLUSIVE"
            reason = f"holdout n={h['n']}, games={h['games']} below evaluable threshold"
        else:
            same_sign = (h["edge"] > 0 and disc["edge"] > 0) or (h["edge"] < 0 and disc["edge"] < 0)
            confirmed = (bool(disc.get("bh_pass")) and bool(disc.get("fold_stable")) and
                         same_sign and abs(h["edge"]) >= 0.005)
            verdict = "CONFIRMED" if confirmed else "NOT CONFIRMED"
            if not disc.get("bh_pass"):
                reason = "discovery BH on p_cons not passed (0/2265); CONFIRMED impossible"
            elif not disc.get("fold_stable"):
                reason = "discovery not fold-stable"
            elif not same_sign:
                reason = "holdout sign opposite"
            elif abs(h["edge"]) < 0.005:
                reason = "holdout |edge| < 0.5c"
            else:
                reason = "confirmed"
        if scorable and h["n"] > 0 and h["p_cons"] is not None:
            pvals.append(h["p_cons"])
        summary["rules"].append({
            "variant_id": x["variant_id"], "role": x["role"], "family": x["family"],
            "rule": x["rule"], "discovery_edge": disc["edge"],
            "discovery_n": disc["n"], "discovery_hit": disc["hit"],
            "discovery_price": disc["price"], "discovery_p_cons": disc["p_cons"],
            "discovery_fold_stable": disc["fold_stable"],
            "discovery_bh_pass": disc["bh_pass"],
            "holdout": h, "verdict": verdict, "reason": reason,
        })
    if pvals:
        arr = np.array(pvals, float)
        summary["holdout_bh_q10_pass"] = int(C.bh_pass(arr, q=0.10).sum())
        summary["holdout_bonf_pass"] = int((arr < 0.05 / len(arr)).sum())
    vc = pd.Series([r["verdict"] for r in summary["rules"]]).value_counts().to_dict()
    summary["verdict_counts"] = vc
    json.dump(summary, open(f"{WORK}/holdout_eval_r3.json", "w"), indent=1, default=str)
    print(json.dumps({k: v for k, v in summary.items() if k != "rules"}, indent=1, default=str))
    rows = []
    for r in summary["rules"]:
        h = r["holdout"]
        rows.append({"id": r["variant_id"], "family": r["family"], "rule": r["rule"],
                     "role": r["role"], "disc_n": r["discovery_n"],
                     "disc_hit": r["discovery_hit"], "disc_edge": r["discovery_edge"],
                     "disc_p_cons": r["discovery_p_cons"],
                     "hold_n": h["n"], "hold_hit": h["hit"], "hold_price": h["price"],
                     "hold_edge": h["edge"], "verdict": r["verdict"]})
    R = pd.DataFrame(rows)
    R.to_csv(f"{WORK}/holdout_eval_r3_table.csv", index=False)
    print(R.to_string(index=False))


if __name__ == "__main__":
    main()
