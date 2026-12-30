"""GB200-031 — holdout scoring of frozen rules (single pass).

Reads frozen_rules.json written by gb200_031_discovery.py; scores every frozen rule
once on real_distinct_legs NFL is_holdout==1, 0.80<=price<0.95 (2026-12-28, NYG-DET).
"""
from __future__ import annotations

import json
import os
import sys
import numpy as np
import pandas as pd

HERE = os.path.join("/workspace/master-betting/research/freebuff_runs", "00_FBQ-GB200-031_work")
sys.path.insert(0, HERE)
import gb200_031_discovery as disc  # noqa: E402

QUANT = 0.10


def main():
    df = disc.load_all()
    df = disc.add_trailing(df)
    df["game"] = df["gfull"]
    HOLD = df[(df["source"] == "real_band") & (df["is_holdout"] == 1)].copy().reset_index(drop=True)
    frozen = json.load(open(os.path.join(HERE, "frozen_rules.json")))

    # also score all A/B variant definitions on holdout (reference, one pass)
    A_VAR = {}
    B_VAR = {}
    lA = pd.read_csv(os.path.join(HERE, "variant_ledger_real2026.csv"))
    # reconstruct expressions from frozen candidate rules + selected reference atoms
    # We re-declare the same variant expressions used in discovery by importing them:
    # simpler: read from discovery script's candidate rules and add fixed reference atoms.
    cand_expr = {c["variant"]: c["rule_expr"] for c in frozen["candidates"]}
    ref_names = ["short_rest_le5", "very_short_rest_le4", "long_rest_ge10",
                 "rest_diff_ge3", "rest_diff_le-3", "weekday_Thu", "weekday_Mon",
                 "weekday_WedSat", "abs_spread_ge7", "abs_spread_ge10", "abs_spread_le3",
                 "total_ge47", "total_le41", "fav_abs_spread_ge7", "dog_abs_spread_ge7",
                 "team_favorite", "team_underdog", "prop_favorite", "prop_underdog",
                 "prop_short_rest_le5", "prop_long_rest_ge10", "prop_abs_spread_ge7",
                 "prop_abs_spread_le3", "prop_total_ge47", "prop_total_le41",
                 "player_prop", "side_yes", "side_no", "prop_yes", "prop_no",
                 "protected", "price_80_85", "price_85_90", "price_90_95",
                 "prior_hit_lt85", "prior_hit_ge95", "line_rel_gt1.15", "line_rel_lt0.85"]
    ref_exprs = {
        "short_rest_le5": 'd["short_rest"]', "very_short_rest_le4": 'd["very_short_rest"]',
        "long_rest_ge10": 'd["long_rest"]', "rest_diff_ge3": 'd["rest_diff_hi"]',
        "rest_diff_le-3": 'd["rest_diff_lo"]', "weekday_Thu": 'd["thu"]',
        "weekday_Mon": 'd["mon"]', "weekday_WedSat": 'd["wed_sat"]',
        "abs_spread_ge7": 'd["spread_ge7"]', "abs_spread_ge10": 'd["spread_ge10"]',
        "abs_spread_le3": 'd["spread_le3"]', "total_ge47": 'd["total_ge47"]',
        "total_le41": 'd["total_le41"]', "fav_abs_spread_ge7": 'd["team_fav"] & d["spread_ge7"]',
        "dog_abs_spread_ge7": 'd["team_dog"] & d["spread_ge7"]',
        "team_favorite": 'd["team_fav"]', "team_underdog": 'd["team_dog"]',
        "prop_favorite": 'd["is_prop"] & d["team_fav"]',
        "prop_underdog": 'd["is_prop"] & d["team_dog"]',
        "prop_short_rest_le5": 'd["is_prop"] & d["short_rest"]',
        "prop_long_rest_ge10": 'd["is_prop"] & d["long_rest"]',
        "prop_abs_spread_ge7": 'd["is_prop"] & d["spread_ge7"]',
        "prop_abs_spread_le3": 'd["is_prop"] & d["spread_le3"]',
        "prop_total_ge47": 'd["is_prop"] & d["total_ge47"]',
        "prop_total_le41": 'd["is_prop"] & d["total_le41"]',
        "player_prop": 'd["is_prop"]', "side_yes": 'd["side"]=="yes"',
        "side_no": 'd["side"]=="no"', "prop_yes": 'd["is_prop"] & (d["side"]=="yes")',
        "prop_no": 'd["is_prop"] & (d["side"]=="no")', "protected": 'd["prot"]==True',
        "price_80_85": 'd["price_band"]=="80-85"', "price_85_90": 'd["price_band"]=="85-90"',
        "price_90_95": 'd["price_band"]=="90-95"',
        "prior_hit_lt85": 'd["prior_hit_low"]', "prior_hit_ge95": 'd["prior_hit_high"]',
        "line_rel_gt1.15": 'd["line_rel_hi"]', "line_rel_lt0.85": 'd["line_rel_lo"]',
    }

    def eval_hold(expr, name, family, disc_row):
        mask = eval(expr, {"np": np, "pd": pd, "d": HOLD}).fillna(False).astype(bool)
        sub = HOLD[mask]
        n = len(sub)
        if n == 0:
            hit = price = edge = np.nan
            hits = 0
            wlo = whi = np.nan
            p_bin = np.nan
        else:
            hits = float(sub["hit"].sum())
            hit = hits / n
            price = float(sub["price"].mean())
            edge = hit - price
            wlo, whi = disc.wilson(hits, n)
            direction = 1 if edge >= 0 else -1
            p_bin = disc.binom_p_dir(hits, n, price, direction) if 0 < price < 1 else np.nan
        d_edge = disc_row["discovery_edge"] if disc_row is not None else np.nan
        d_dir = disc_row["direction"] if disc_row is not None else ""
        same_sign = (np.isfinite(edge) and np.isfinite(d_edge) and ((edge >= 0) == (d_edge >= 0)))
        disc_bh_combined = bool(disc_row["bh_q_combined"] <= QUANT) if (disc_row is not None and disc_row.get("bh_q_combined") is not None) else False
        disc_bh_family = bool(disc_row["bh_pass_family"]) if disc_row is not None else False
        fold_stable = bool(disc_row["fold_stable"]) if disc_row is not None else False
        if n < 10:
            verdict = "INCONCLUSIVE"
        elif disc_bh_combined and fold_stable and same_sign and abs(edge) >= 0.005:
            verdict = "CONFIRMED"
        else:
            verdict = "NOT CONFIRMED"
        return dict(
            family=family, variant=name, discovery_n=int(disc_row["discovery_n"]) if disc_row is not None else None,
            discovery_hit=round(float(disc_row["discovery_hit"]), 4) if disc_row is not None else None,
            discovery_price=round(float(disc_row["discovery_price"]), 4) if disc_row is not None else None,
            discovery_edge_c=round(float(disc_row["discovery_edge"]) * 100, 2) if disc_row is not None else None,
            discovery_bh_family=round(float(disc_row["bh_q_family"]), 4) if (disc_row is not None and disc_row.get("bh_q_family") is not None) else None,
            discovery_bh_combined=round(float(disc_row["bh_q_combined"]), 4) if (disc_row is not None and disc_row.get("bh_q_combined") is not None) else None,
            fold_stable=fold_stable, direction=d_dir,
            holdout_n=int(n), holdout_hits=hits, holdout_hit=round(float(hit), 4) if np.isfinite(hit) else None,
            holdout_price=round(float(price), 4) if np.isfinite(price) else None,
            holdout_edge_c=round(float(edge) * 100, 2) if np.isfinite(edge) else None,
            holdout_wilson_lo=round(float(wlo), 4) if np.isfinite(wlo) else None,
            holdout_p_binom=round(float(p_bin), 4) if np.isfinite(p_bin) else None,
            same_sign=bool(same_sign), verdict=verdict,
        )

    cand_by_name = {c["variant"]: c for c in frozen["candidates"]}
    rows = []
    for name, expr in cand_expr.items():
        rows.append(eval_hold(expr, name, cand_by_name[name]["family"], cand_by_name[name]))
    ref_rows = []
    for name in ref_names:
        expr = ref_exprs[name]
        # attach discovery row from ledger if exists (A or B)
        dl = lA[lA["variant"] == name]
        drow = None
        if len(dl):
            r = dl.sort_values("n", ascending=False).iloc[0]
            drow = dict(discovery_n=r["n"], discovery_hit=r["hit"], discovery_price=r["price"],
                        discovery_edge=r["edge"], bh_q_family=r["bh_q_family"],
                        bh_q_combined=r["bh_q_combined"], bh_pass_family=bool(r["bh_q_family"] <= QUANT),
                        fold_stable=bool(r["fold_stable"]), direction="keep" if r["edge"] > 0 else "avoid")
        ref_rows.append(eval_hold(expr, name, drow["direction"] if False else "REF", drow))

    baseline = dict(
        n=int(len(HOLD)), hits=float(HOLD["hit"].sum()),
        hit=round(float(HOLD["hit"].mean()), 4), price=round(float(HOLD["price"].mean()), 4),
        edge_c=round(float(HOLD["hit"].mean() - HOLD["price"].mean()) * 100, 2),
        games=int(HOLD["game"].nunique()), dates=int(HOLD["date"].nunique()),
    )
    out = {"holdout_baseline": baseline, "candidates": rows, "reference": ref_rows,
           "candidate_verdict_counts": pd.Series([r["verdict"] for r in rows]).value_counts().to_dict()}
    with open(os.path.join(HERE, "holdout_eval.json"), "w") as f:
        json.dump(out, f, indent=1, default=str)

    print("HOLDOUT BASELINE", baseline)
    print("VERDICT COUNTS", out["candidate_verdict_counts"])
    print(pd.DataFrame(rows)[["family", "variant", "discovery_n", "discovery_hit", "discovery_price",
                              "discovery_edge_c", "fold_stable", "holdout_n", "holdout_hit",
                              "holdout_price", "holdout_edge_c", "verdict"]].to_string(index=False))
    print("REFERENCE holdout:")
    print(pd.DataFrame(ref_rows)[["variant", "discovery_n", "discovery_edge_c", "holdout_n",
                                  "holdout_hit", "holdout_price", "holdout_edge_c", "verdict"]].to_string(index=False))


if __name__ == "__main__":
    main()
