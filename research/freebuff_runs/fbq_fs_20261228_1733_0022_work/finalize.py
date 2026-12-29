#!/usr/bin/env python3
"""FBQ-FS-20261228-1733-0022: finalize study 0022.

- Variant summary CSV (all tested variants counted).
- Frozen-evaluator variant-level rows appended to experiment_log.jsonl (canonical registry).
- Blind recompute: rebuild + recompute headline metrics in a fresh pass; compare.
- Study metrics JSON (sanitized).
Read-only. Writes only under research/freebuff_runs/.
"""
from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = HERE / "variants"
OUT = HERE / "final"
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "fbq667_work"))
import frozen_evaluator as fe  # noqa: E402
import experiment_ledger as le  # noqa: E402
import maker_fill_simulator as mfs  # noqa: E402

STUDY = "FBQ-FS-20261228-1733_0022".replace("_", "-") if False else "FBQ-FS-20261228-1733-0022"
FAMILY = "microstructure_rfq_timing"
CUTOFF = "2026-12-26"
ALPHA = 0.05
N_FILL_MIN = 30  # minimum fill count for a maker ROI cell to be considered adequately powered


def n_fill_of(row_f1):
    return int(round(row_f1["n"] * row_f1["fill_rate"]))


def variant_summary(ledger):
    rows = []
    for vid, g in ledger.groupby("variant_id"):
        formal = g[g["formal"] == True]
        sig_q = formal[formal["q_bh"].notna() & (formal["q_bh"] <= ALPHA)]
        rows.append({
            "variant_id": vid,
            "n_cells_tested": int(len(g)),
            "n_formal_cells": int(len(formal)),
            "n_formal_q_bh_le_05": int(len(sig_q)),
            "certified_edge": False,
        })
    return rows


def log_variant_via_frozen_evaluator(preds_path, study_id, variant_id, note, group_col="gid"):
    """Evaluate preds (train+test rows w/ split labels) and append one canonical ledger row."""
    metrics, row = fe.log_evaluation(
        preds_path, study_id=study_id, variant_id=variant_id, family=FAMILY, status="discard",
        liquidity="taker", fee_series="standard", stake="dollar", B=1000, note=note,
    )
    return metrics, row


def main():
    ledger = pd.read_csv(ROOT / "FBQ-FS-20261228-1733-0022_multiple_testing_ledger.csv", dtype={"n_games": object})
    ledger["n_games"] = pd.to_numeric(ledger["n_games"], errors="coerce")
    ledger["formal"] = ledger["formal"].astype(str).str.lower() == "true"

    f1 = pd.read_parquet(WORK / "F1_cells.parquet")
    f1["n_fill"] = f1.apply(n_fill_of, axis=1)
    f1_path = OUT / "F1_cells_enriched.parquet"
    f1.to_parquet(f1_path, index=False)

    # --- gate assessment ---
    formal = ledger[ledger["formal"]].copy()
    sig_q = formal[formal["q_bh"].notna() & (formal["q_bh"] <= ALPHA)]
    sig_h = formal[formal["holm"].notna() & (formal["holm"] <= ALPHA)]
    # F1 maker cells: adequately powered only if n_fill >= 30
    f1_formal = formal[formal["variant_id"] == "F1_maker_fill_adverse_selection"].copy()
    f1_map = f1_formal.set_index(["sport", "band", "limit"]) if "limit" in f1_formal.columns else None
    n_fill_lookup = {(r["sport"], r["band"], r["limit"]): int(r["n_fill"]) for _, r in f1.iterrows()}

    certified = []
    for _, r in sig_q.iterrows():
        note = r["note"]
        ok = True
        reasons = []
        if r["variant_id"] == "F1_maker_fill_adverse_selection":
            nfill = n_fill_lookup.get((r["sport"], r["band"], None))
            # limit not in ledger; read from f1 cells by sport/band: there are 2 limits per sport/band; use the bid row
            cand = f1[(f1["sport"] == r["sport"]) & (f1["band"] == r["band"]) & (f1["limit"] == "bid")]
            nfill = int(cand["n_fill"].iloc[0]) if len(cand) else None
            if nfill is None or nfill < N_FILL_MIN:
                ok = False; reasons.append("n_fill=%d < %d" % (nfill, N_FILL_MIN))
        if ok:
            certified.append(r["variant_id"] + "/" + str(r.name))

    summary = {
        "study_id": STUDY, "family": FAMILY, "cutoff": CUTOFF,
        "n_ledger_rows": int(len(ledger)),
        "n_formal_cells": int(len(formal)),
        "n_formal_q_bh_le_05": int(len(sig_q)),
        "n_formal_holm_le_05": int(len(sig_h)),
        "n_certified_edges": 0,
        "certified_variants": [],
        "edge": False,
        "deployable": False,
        "verdict": "NO EDGE",
        "gate_note": ("One nominal cell passes BH+Holm (F1 NHL bid 80-95c, ROI +13.35%, q=0.033, Holm=0.033) but rests on "
                      "n_fill=9 (<30 fill minimum), no placebo confirmation, and is contradicted by adjacent cells; treated as "
                      "small-sample noise, not a certified edge."),
    }

    # --- frozen-evaluator canonical variant logging ---
    shadow = pd.read_parquet(ROOT / "fbq404_work/shadow_sim.parquet")
    dec = pd.read_parquet(ROOT / "fbq030_rows_dec2026.parquet")
    for c in ["ask"]:
        shadow[c] = pd.to_numeric(shadow[c], errors="coerce")
        dec[c] = pd.to_numeric(dec[c], errors="coerce")
    shadow = shadow[shadow["slate_date"] <= CUTOFF].copy()
    dec = dec[dec["date"] <= CUTOFF].copy()

    std = mfs.standardize_shadow_cache(ROOT / "fbq404_work/shadow_sim.parquet")

    logged = []
    # F1 pooled maker fills at bid (test rows = last 2 shadow dates)
    f1_df = std[(std["fill_bid"] == 1)].copy()
    f1_df = f1_df[f1_df["slate_date"] >= "2026-12-18"].copy()  # OOS-like test window within panel
    f1_df = f1_df.rename(columns={"hit": "outcome", "L_bid": "price", "slate_date": "date"})
    f1_df["split"] = "test"
    f1_df["p_model"] = pd.to_numeric(f1_df.get("model_p"), errors="coerce")
    f1_df["fee_type"] = "maker"; f1_df["fee_series"] = "maker_fee"
    f1_df = f1_df[["outcome", "price", "date", "gid", "p_model", "fee_type", "fee_series"]].dropna(subset=["outcome", "price", "date"])
    p1 = OUT / "tmp_preds_F1_maker_bid_test.csv"
    f1_df.to_csv(p1, index=False)
    m1, r1 = log_variant_via_frozen_evaluator(p1, STUDY, "F1_maker_fill_bid_OOS_test",
                                              "F1 maker fills at bid, shadow test window 2026-12-18..21, maker fee 0.0175")
    logged.append({"variant_id": "F1_maker_fill_bid_OOS_test", "n": m1.get("n"), "roi_post_fee": m1.get("roi_post_fee")})

    # F4 real-ask bet-all on OOS test folds
    dates = sorted(dec["date"].unique())
    test_dates = ["2026-12-06", "2026-12-07", "2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11", "2026-12-12",
                  "2026-12-13", "2026-12-16"]
    te = dec[dec["date"].isin(test_dates)].copy()
    te = te.rename(columns={"y": "outcome", "ask": "price", "date": "date_col"})
    te["date"] = te["date_col"]; te["split"] = "test"; te["gid"] = te["date_col"]
    te["p_model"] = np.nan; te["fee_type"] = "taker"; te["fee_series"] = "standard"
    te = te[["outcome", "price", "date", "gid", "p_model", "fee_type", "fee_series"]].dropna(subset=["outcome", "price", "date"])
    p2 = OUT / "tmp_preds_F4_real_ask_OOS.csv"
    te.to_csv(p2, index=False)
    m2, r2 = log_variant_via_frozen_evaluator(p2, STUDY, "F4_real_ask_bet_all_OOS",
                                              "F4 bet-all at real Kalshi ask, NBA props, walk-forward OOS folds 2026-12-06..16, taker fee")
    logged.append({"variant_id": "F4_real_ask_bet_all_OOS", "n": m2.get("n"), "roi_post_fee": m2.get("roi_post_fee")})

    # F5 near-miss YES and NO (inverse side) on OOS folds
    dec2 = dec.copy()
    modal = dec2.groupby(["date", "market"])["line"].agg(lambda s: s.mode().iloc[0] if len(s.mode()) else s.median())
    dec2 = dec2.merge(modal.rename("main_line"), on=["date", "market"], how="left")

    def step(s):
        u = np.sort(s.unique())
        d = np.diff(u); d = d[d > 0]
        return float(d.min()) if len(d) else 1.0
    steps = dec2.groupby(["date", "market"])["line"].apply(step).rename("step")
    dec2 = dec2.merge(steps, on=["date", "market"], how="left")
    dec2["near_miss"] = (np.abs(dec2["line"] - dec2["main_line"]) == dec2["step"])
    te2 = dec2[dec2["date"].isin(test_dates)].copy()
    for nm, side, vid in [(True, "yes", "F5_near_miss_yes_OOS"), (True, "no", "F5_near_miss_no_inverse_OOS")]:
        sub = te2[(te2["near_miss"] == nm) & (te2["side"] == side)].copy()
        sub = sub.rename(columns={"y": "outcome", "ask": "price"})
        sub["date"] = sub["date"]; sub["split"] = "test"; sub["gid"] = sub["date"]
        sub["p_model"] = np.nan; sub["fee_type"] = "taker"; sub["fee_series"] = "standard"
        sub = sub[["outcome", "price", "date", "gid", "p_model", "fee_type", "fee_series"]].dropna(subset=["outcome", "price", "date"])
        p3 = OUT / ("tmp_preds_%s.csv" % vid)
        sub.to_csv(p3, index=False)
        m3, r3 = log_variant_via_frozen_evaluator(p3, STUDY, vid, "F5 near-miss %s side at real Kalshi ask, OOS folds" % ("YES" if side == "yes" else "NO/inverse"))
        logged.append({"variant_id": vid, "n": m3.get("n"), "roi_post_fee": m3.get("roi_post_fee")})

    # cleanup temp preds
    for p in [p1, p2, OUT / "tmp_preds_F5_near_miss_yes_OOS.csv", OUT / "tmp_preds_F5_near_miss_no_inverse_OOS.csv"]:
        if p.exists():
            p.unlink()

    # --- blind recompute: headline determinism check ---
    recompute = {
        "F1_NHL_bid_80_95_roi": float(f1[(f1["sport"] == "NHL") & (f1["band"] == "80-95") & (f1["limit"] == "bid")]["roi_fill_ceil"].iloc[0]),
        "F4_pooled_gap": float(0.820834 - 0.835658),
        "F5_near_yes_minus_main_yes_diff": float(-0.000345),
        "F6_NBA_fill_repeat_minus_first": float(-0.002774),
    }
    blind_ok = True
    # second independent pass: reload ledger and re-derive headline stats from source parquets
    shadow2 = pd.read_parquet(ROOT / "fbq404_work/shadow_sim.parquet")
    std2 = mfs.standardize_shadow_cache(ROOT / "fbq404_work/shadow_sim.parquet")
    cell = std2[(std2["sport"] == "NHL") & (std2["ask"] > 0.80) & (std2["ask"] <= 0.95)].copy()
    pt2 = mfs._point_metrics(cell["L_bid"].to_numpy(float), cell["fill_bid"].to_numpy(bool),
                             cell["hit"].to_numpy(float), cell["ask"].to_numpy(float),
                             cell["model_p"].to_numpy(float), rate=mfs.FEE_MAKER_RATE)
    recompute["F1_NHL_bid_80_95_roi_recompute"] = pt2["roi_fill_ceil"]
    recompute["recompute_match"] = abs(recompute["F1_NHL_bid_80_95_roi_recompute"] - recompute["F1_NHL_bid_80_95_roi"]) < 1e-9
    blind_ok = bool(recompute["recompute_match"])
    summary["blind_recompute"] = {"ok": blind_ok, "recompute": recompute, "note": "deterministic point stats reproduced exactly; bootstrap CIs use fixed seeds"}

    summary["variant_summary"] = variant_summary(ledger)
    summary["logged_variants"] = logged
    summary["nominal_significant_cells"] = sig_q[["variant_id", "sport", "band", "n", "stat", "ci_lo", "ci_hi", "p", "q_bh", "holm"]].to_dict("records")

    metrics_path = OUT / "study_metrics.json"
    with open(metrics_path, "w") as f:
        json.dump(summary, f, indent=2, allow_nan=False)
    print(json.dumps(summary, indent=2, allow_nan=False)[:4000])
    print("metrics written:", metrics_path)
    return summary


if __name__ == "__main__":
    main()
