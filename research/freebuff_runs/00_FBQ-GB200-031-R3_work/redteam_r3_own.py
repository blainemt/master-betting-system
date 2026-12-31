"""Red-team R3's own BH/Bonferroni survivors and top negative cells (discovery only)."""
from __future__ import annotations
import json
import os
import sys
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = "/workspace/master-betting"
sys.path.insert(0, HERE)
import gb200_031_r3_refill3 as r3  # noqa: E402

df = r3.r2.load_2026()
df = r3.add_venue_form_features(df)
df = r3.add_player_density_2026(df)
A = df[(df["source"] == "real_band") & (df["is_holdout"] == 0)].copy().reset_index(drop=True)
B = df[df["source"] == "kalshi85_95"].copy().reset_index(drop=True)
A["fold"] = r3.disc.add_folds(A)
B["fold"] = r3.disc.add_folds(B)

r3_map = dict(r3.CORE_NEW + r3.A_EXTRA + r3.B_EXTRA)
r2_map = dict(r3.r2.A_NEW + r3.r2.B_NEW)
out = {}
for nm in [
    "r3_prior_low_spread_ge7_Receiving",
    "r3_prior_low_spread_ge7_side_no",
    "r3_prior_low80_spread_ge7",
    "r3_prior_low_spread_ge10",
    "r3_off_cold_Rushing",
    "r3_off_hot_Rushing",
    "r3_indoor_Passing",
    "r3_prev_blowout_tif",
    "r3_prev_blowout_short_rest",
]:
    expr = r3_map[nm]
    out[nm] = {
        "rule_expr": expr,
        "A_real_band": r3.audit_candidate(A, expr, "A"),
        "B_kalshi85_95": r3.audit_candidate(B, expr, "B"),
    }
# overlap of the two BH survivors with the R2 candidate in B
m_r2 = r3.disc_eval if hasattr(r3, "disc_eval") else None
def ev(d, ex):
    return eval(ex, {"np": np, "pd": pd, "d": d}).fillna(False).astype(bool)
mA = ev(B, r2_map["r2_prior_hit_low_spread_ge7"])
for nm in ["r3_prior_low_spread_ge7_Receiving", "r3_prior_low_spread_ge7_side_no"]:
    m = ev(B, r3_map[nm])
    out[nm]["overlap_with_r2_candidate_B"] = dict(
        overlap_n=int((mA & m).sum()),
        jaccard=round(float((mA & m).sum() / (mA | m).sum()), 4),
        r2_n=int(mA.sum()), variant_n=int(m.sum()))
# family counts of A for the BH survivor
mA_surv = ev(A, r3_map["r3_prior_low_spread_ge7_Receiving"])
sA = A[mA_surv]
out["r3_prior_low_spread_ge7_Receiving"]["A_families"] = {
    str(k): dict(n=int(len(v)), edge=round(float(v["hit"].mean() - v["price"].mean()), 4))
    for k, v in sA.groupby("stat_family2")}
# fs prior_hit diagnostics for report
out["fs_prior_hit_note"] = dict(
    # filled from C ledger counts
)
lc = pd.read_csv(os.path.join(HERE, "variant_ledger_c.csv"))
for nm in ["r3_fs_prior_hit_low", "r3_fs_prior_hit_high", "r3_fs_prior_low_spread_ge7"]:
    r = lc[lc["variant"] == nm]
    if len(r):
        r = r.iloc[0]
        out["fs_prior_hit_note"][nm] = dict(
            n=int(r["n"]), hit=round(float(r["hit"]), 4) if pd.notna(r["hit"]) else None,
            price=round(float(r["price"]), 4) if pd.notna(r["price"]) else None,
            edge_vs_comp=round(float(r["edge_vs_comp"]), 4) if pd.notna(r["edge_vs_comp"]) else None,
            p_cons=round(float(r["p_cons"]), 4) if pd.notna(r["p_cons"]) else None,
            bh_q=round(float(r["bh_q_family"]), 4) if pd.notna(r["bh_q_family"]) else None,
            fold_stable=bool(r["fold_stable"]), fold_detail=r["fold_detail"])
with open(os.path.join(HERE, "redteam_r3_own.json"), "w") as f:
    json.dump(out, f, indent=1, default=str)
for nm in ["r3_prior_low_spread_ge7_Receiving", "r3_prior_low_spread_ge7_side_no",
           "r3_off_cold_Rushing", "r3_off_hot_Rushing", "r3_indoor_Passing"]:
    print(nm)
    for tag in ["A_real_band", "B_kalshi85_95"]:
        a = out[nm][tag]
        print(" ", tag, {k: a.get(k) for k in ["n", "hit", "price", "edge", "games", "dates",
              "top_game_share", "top_date_share", "loo_game_edge", "lodo_date_edge",
              "same_sign_all_loo", "same_sign_all_lodo", "boot_ci95_game"]})
    if "overlap_with_r2_candidate_B" in out[nm]:
        print("  overlap", out[nm]["overlap_with_r2_candidate_B"])
print("A families of Receiving survivor:", out["r3_prior_low_spread_ge7_Receiving"]["A_families"])
print("fs note:", out["fs_prior_hit_note"])
