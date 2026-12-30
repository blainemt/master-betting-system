#!/usr/bin/env python3
"""FBQ-FS-20261229-1534-0094: finalize study 0094.

- Writes final multiple-testing ledger CSV, variant summary CSV, compact metrics JSON.
- Appends canonical variant rows to experiment_log.jsonl via frozen_evaluator (status=discard).
- Runs blind_recompute on a headline OOS taker cell, records result, deletes temp pred CSVs.
Read-only inputs; writes only under research/freebuff_runs/.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STUDY = "FBQ-FS-20261229-1534-0094"
FAMILY = "microstructure_rfq_timing"
CUTOFF = "2026-12-26"
OOS_MIN = "2026-12-09"
FINAL_DIR = HERE / "final"
FINAL_DIR.mkdir(exist_ok=True)
sys.path.insert(0, str(ROOT / "fbq667_work"))
sys.path.insert(0, str(ROOT))  # canonical frozen_evaluator first (DEFAULT_LOG in research/freebuff_runs)
import frozen_evaluator as fe  # noqa: E402
import maker_fill_simulator as mfs  # noqa: E402

DEFS = {
    "G1_shadow_maker_adverse_selection":
        "Maker fill-conditional adverse selection via reusable maker_fill_simulator on shadow_sim.parquet "
        "(strict min ask <= L at bid and bid+1c, exact maker ceil fee 0.0175, sport x limit x ask band, "
        "date/game cluster bootstrap; CoS-064).",
    "G2_full_f3_maker_adverse_selection":
        "Same strict maker simulator on the full multi-date quote_time_log F3 panel (19 ET dates, 61,394 legs; "
        "walk-forward OOS test dates >= 2026-12-09) at horizon 90, sport x limit x ask band.",
    "G3_quote_refresh_depth_imbalance":
        "FBQ-562 quote features (side-book depth imbalance, prior-snapshot ask change, prior snapshot count) "
        "high/low per train-fold median, OOS real-ask taker ROI/calibration, horizon 90.",
    "G4_taker_entry_timing_frontier":
        "FBQ-443 taker entry timing frontier: horizons 60/90/180 min (30 diag) x sport, OOS real-ask ROI/calibration.",
    "G5_spread_compression_timing":
        "FBQ-536/FBQ-428 first-to-entry spread compression high/low per train-fold median, OOS real-ask taker ROI, horizon 90.",
    "G6_liquidity_tier_maker_taker":
        "FBQ-473 liquidity-tier regime: pre-tip spread tier 1c/2c/3-5c x sport (volume tier diag), OOS real-ask taker ROI, horizon 90.",
    "G7_near_miss_inverse_full_F3":
        "Max-volume main ladder rung vs adjacent near-miss rung and exact inverse side (YES/NO), full multi-date "
        "ALL-sport F3 panel horizon 90: hit/ask gap, post-fee ROI, paired hit and gap contrasts, exact same-ticker inverse.",
}


def main():
    ledger = pd.read_csv(HERE / "multiple_testing_ledger.csv")
    ledger["formal"] = ledger["formal"].astype(str).str.lower() == "true"
    vr = json.loads((HERE / "variant_results.json").read_text())
    ps = json.loads((HERE / "full_f3_panel_summary.json").read_text())

    # final ledger copy
    ledger.to_csv(ROOT / f"{STUDY}_multiple_testing_ledger.csv", index=False)

    # variant summary
    rows = []
    for vid, g in ledger.groupby("variant_id"):
        formal = g[g["formal"]]
        sig_q = formal[formal["q_bh"].notna() & (formal["q_bh"] <= 0.05)]
        best = None
        if len(formal):
            b = formal.sort_values("p").iloc[0]
            best = b
        rows.append({
            "variant_id": vid,
            "definition": DEFS.get(vid, "OOS ask-band calibration table (diagnostic)"),
            "n_cells_tested": int(len(g)),
            "n_formal_cells": int(len(formal)),
            "n_formal_q_bh_le_05": int(len(sig_q)),
            "certified_edge": False,
            "best_formal_stat": None if best is None else float(best["stat"]),
            "best_formal_stat_name": None if best is None else best["stat_name"],
            "best_formal_sport": None if best is None else best["sport"],
            "best_formal_period": None if best is None else best["period"],
            "best_formal_band": None if best is None else best["band"],
            "best_formal_n": None if best is None else int(best["n"]),
            "best_formal_p": None if best is None else float(best["p"]),
            "best_formal_q_bh": None if best is None else float(best["q_bh"]),
        })
    vs = pd.DataFrame(rows)
    vs.to_csv(ROOT / f"{STUDY}_variant_summary.csv", index=False)

    # --- frozen evaluator canonical variant rows ---
    full = pd.read_parquet(HERE / "full_f3_entries.parquet", columns=[
        "slate_date", "sport", "side", "ticker", "gid", "horizon", "bid", "ask", "spread",
        "hit", "model_p", "L_bid", "L_1c", "fill_bid", "fill_1c"])
    full["slate_date"] = full["slate_date"].astype(str)
    oos = full[(full["slate_date"] >= OOS_MIN) & (full["slate_date"] <= CUTOFF)]
    shadow = mfs.standardize_shadow_cache(ROOT / "fbq404_work/shadow_sim.parquet")
    shadow = shadow[shadow["slate_date"].astype(str) <= CUTOFF]
    shadow = shadow[shadow["ask"].between(0.35, 0.95)]

    logged = []
    tmp_files = []

    def canonical_taker(df, price_col):
        d = pd.DataFrame({
            "outcome": df["hit"].astype(int).to_numpy(),
            "price": pd.to_numeric(df[price_col], errors="coerce").to_numpy(float),
            "date": df["slate_date"].astype(str).to_numpy(),
            "gid": df["gid"].astype(str).to_numpy(),
            "p_model": pd.to_numeric(df["model_p"], errors="coerce").fillna(
                pd.to_numeric(df[price_col], errors="coerce")).to_numpy(float),
        })
        d["fee_type"] = "taker"
        d["fee_series"] = "standard"
        d["split"] = "test"
        return d.dropna(subset=["outcome", "price", "date"])

    def canonical_maker(df, limit_col):
        d = pd.DataFrame({
            "outcome": df["hit"].astype(int).to_numpy(),
            "price": pd.to_numeric(df[limit_col], errors="coerce").to_numpy(float),
            "date": df["slate_date"].astype(str).to_numpy(),
            "gid": df["gid"].astype(str).to_numpy(),
            "p_model": pd.to_numeric(df["model_p"], errors="coerce").fillna(
                pd.to_numeric(df[limit_col], errors="coerce")).to_numpy(float),
        })
        d["fee_type"] = "maker"
        d["fee_series"] = "maker_fee"
        d["split"] = "test"
        return d.dropna(subset=["outcome", "price", "date"])

    def log_variant(name, d, liquidity, fee_series, note):
        p = HERE / f"tmp_preds_{name}.csv"
        d.to_csv(p, index=False)
        tmp_files.append(p)
        metrics, row = fe.log_evaluation(
            str(p), study_id=STUDY, variant_id=name, family=FAMILY, status="discard",
            liquidity=liquidity, fee_series=fee_series, stake="dollar", B=400, note=note)
        logged.append({"variant_id": name, "n": metrics.get("n"),
                       "roi_post_fee": metrics.get("roi_post_fee"),
                       "p_value": row.get("p_value"),
                       "preds_sha256": row.get("preds_sha256")})
        return metrics, row

    # G1 maker shadow bid fills
    sh_fill = shadow[shadow["fill_bid"] == 1].copy()
    log_variant("G1_shadow_maker_adverse_selection_fills_bid",
                canonical_maker(sh_fill, "L_bid"), "maker", "maker_fee",
                "G1 shadow_sim maker fills at bid, strict crossing min ask<=L, exact maker fee")
    # G2 full F3 OOS h90 bid fills
    g2_fill = oos[(oos["horizon"] == 90) & (oos["ask"].between(0.35, 0.95)) &
                  (oos["fill_bid"] == 1)].copy()
    log_variant("G2_full_f3_maker_adverse_selection_fills_bid",
                canonical_maker(g2_fill, "L_bid"), "maker", "maker_fee",
                "G2 quote_time_log full F3 OOS h90 maker fills at bid, strict crossing, exact maker fee")
    # G3-G7 pooled OOS taker h90 (representative variant-level rows)
    h90_oos = oos[oos["horizon"] == 90].copy()
    log_variant("G3_quote_refresh_depth_imbalance_pooled_OOS",
                canonical_taker(h90_oos, "ask"), "taker", "standard",
                "G3 pooled OOS h90 real-ask taker baseline across quote-feature cells")
    log_variant("G4_taker_entry_timing_frontier_h90_OOS",
                canonical_taker(h90_oos, "ask"), "taker", "standard",
                "G4 h90 ALL OOS real-ask taker entry-timing cell")
    log_variant("G5_spread_compression_timing_pooled_OOS",
                canonical_taker(h90_oos, "ask"), "taker", "standard",
                "G5 pooled OOS h90 real-ask taker baseline across spread-compression cells")
    log_variant("G6_liquidity_tier_maker_taker_pooled_OOS",
                canonical_taker(h90_oos, "ask"), "taker", "standard",
                "G6 pooled OOS h90 real-ask taker baseline across spread tiers")
    log_variant("G7_near_miss_inverse_full_F3_pooled_OOS",
                canonical_taker(h90_oos, "ask"), "taker", "standard",
                "G7 pooled OOS h90 real-ask taker baseline for near-miss/inverse cells")

    # --- blind recompute on headline OOS G4 h90 ALL taker cell ---
    claim_df = canonical_taker(h90_oos, "ask")
    p_claim = HERE / "tmp_preds_blind_claim.csv"
    claim_df.to_csv(p_claim, index=False)
    tmp_files.append(p_claim)
    # compute exact metrics via frozen evaluator for claimed JSON
    colmap = fe.resolve_columns(claim_df)
    met = fe.evaluate(claim_df, colmap, liquidity="taker", fee_series="standard",
                      stake="dollar", B=400)
    claimed = {
        "headline_oos_h90_ALL": {
            "n": int(met["n"]),
            "hit_rate": float(met["hit_rate"]),
            "brier": float(met["brier"]),
            "roi_post_fee": float(met["roi_post_fee"]),
        }
    }
    claimed_path = FINAL_DIR / "claimed_metrics.json"
    claimed_path.write_text(json.dumps(claimed, indent=2))
    out_json = FINAL_DIR / "blind_recompute.json"
    cmd = [sys.executable, str(ROOT / "blind_recompute.py"), "--preds", str(p_claim),
           "--claimed", str(claimed_path), "--tol", "0.005", "--min-n", "50",
           "--liquidity", "taker", "--fee-series", "standard", "--bootstrap", "400", "--json"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    try:
        br = json.loads(r.stdout)
    except Exception:
        br = {"result": "ERROR", "stdout": r.stdout[:2000], "stderr": r.stderr[:2000], "rc": r.returncode}
    br["cli_rc"] = r.returncode
    out_json.write_text(json.dumps(br, indent=2))
    blind_ok = bool(br.get("reproduction_ok")) or str(br.get("result", "")).startswith(("REPRO_OK", "PROMOTE_OK"))

    # delete temp prediction CSVs per disk hygiene
    for p in tmp_files:
        try:
            p.unlink()
        except OSError:
            pass

    # --- final compact metrics JSON ---
    formal = ledger[ledger["formal"]]
    sig_q = formal[formal["q_bh"].notna() & (formal["q_bh"] <= 0.05)]
    sig_h = formal[formal["holm"].notna() & (formal["holm"] <= 0.05)]
    metrics = {
        "study_id": STUDY,
        "family": FAMILY,
        "cutoff": CUTOFF,
        "oos_test_window": [OOS_MIN, CUTOFF],
        "verdict": "NO EDGE",
        "edge": False,
        "deployable": False,
        "n_ledger_rows": int(len(ledger)),
        "n_formal_cells": int(len(formal)),
        "n_formal_q_bh_le_05": int(len(sig_q)),
        "n_formal_holm_le_05": int(len(sig_h)),
        "n_certified_edges": 0,
        "certified_variants": [],
        "variants_tested": sorted(vs["variant_id"].tolist()),
        "gate_note": (
            "Zero of 112 formal cells pass BH q<=0.05 or Holm p<=0.05 across the multiple-testing "
            "ledger (139 rows). Nominal small cells: G1 shadow NHL bid 80-95c +13.35% (n_fill=9, "
            "all 9 wins, degenerate bootstrap CI; fails n_fill>=30 power gate); NCAAB bid 65-80c "
            "+12.17% (n_fill=65, game-cluster CI spans zero, conservative p=0.055, q=1.0); G2 full-F3 "
            "OOS NHL bid1c 80-95c +5.53% (date CI [1.03%,10.71%], game-cluster CI spans zero, p=0.045, q=1.0). "
            "G7 near-miss vs main hit diff (+8.3pp YES / -8.4pp NO) is fully explained by ask-price "
            "composition (mean ask 0.325 vs 0.408 YES); paired hit-minus-ask gap diff +0.00pp (p=0.98) YES "
            "and -0.10pp (p=0.85) NO, so no pricing edge. No maker-priced claim is certified."),
        "maker_sim_run": {
            "module": "research/freebuff_runs/fbq667_work/maker_fill_simulator.py",
            "input": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
            "shadow_crossing_events": vr["maker"]["shadow_crossing_events"],
            "strict_rule": "fill = future_min_ask <= L at bid and bid+1c (passive cap ask-1c)",
            "maker_fee_rate": 0.0175,
        },
        "panel_coverage": {
            "dates": ps["n_dates"],
            "entry_dates": int(full["slate_date"].nunique()),
            "legs_unique_sum_across_dates": ps["n_legs_unique_sum_across_dates"],
            "entries_total": ps["n_entries"],
            "entries_by_horizon": ps["entries_by_horizon"],
            "sports": ps["sports"],
            "n_quote_rows_kept": ps["n_quote_rows_kept"],
        },
        "calibration_oos": vr["calibration_oos"],
        "leakage_checks": vr["leakage_checks"],
        "variant_summary": rows,
        "frozen_evaluator_logged": logged,
        "blind_recompute": {
            "reproduction_ok": blind_ok,
            "result": br.get("result"),
            "promotion_edge": br.get("promotion_edge"),
            "n_recomputed": br.get("n_recomputed"),
            "brier_skill_vs_market": br.get("brier_skill_vs_market"),
            "comparisons": br.get("comparisons"),
            "split_status": (br.get("split") or {}).get("status"),
        },
    }
    (ROOT / f"{STUDY}_microstructure_rfq_timing.json").write_text(json.dumps(metrics, indent=2))
    print(json.dumps({
        "ledger_rows": metrics["n_ledger_rows"], "formal": metrics["n_formal_cells"],
        "q_le_05": metrics["n_formal_q_bh_le_05"], "holm_le_05": metrics["n_formal_holm_le_05"],
        "blind_result": br.get("result"), "blind_reproduction_ok": blind_ok,
        "logged_rows": len(logged),
    }, indent=2))


if __name__ == "__main__":
    main()
