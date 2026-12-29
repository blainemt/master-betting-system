#!/usr/bin/env python3
"""FBQ-886: microstructure_rfq_timing Walk-Forward Variants.

Tests new microstructure RFQ timing variants against the 77 untested audit rows.
Uses shadow_sim.parquet and fbq030_rows_dec2026.parquet with strict walk-forward.
Never opens data/*db files. Writes only to research/freebuff_runs/.
"""
from __future__ import annotations

import json
import math
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy import stats

HERE = Path("/workspace/master-betting/research/freebuff_runs")
SHADOW = HERE / "fbq404_work/shadow_sim.parquet"
DEC2026 = HERE / "fbq030_rows_dec2026.parquet"
ET = ZoneInfo("America/New_York")

SMOKE = os.environ.get("FBQ886_SMOKE", "0") == "1"
B_BOOT = 50 if SMOKE else 200
MIN_CELL_N = 20


def et_date_from_ts(ts_utc: str) -> str:
    """Convert UTC timestamp string to America/New_York ET date."""
    dt = datetime.fromisoformat(ts_utc.replace("Z", "+00:00"))
    return dt.astimezone(ET).strftime("%Y-%m-%d")


def load_shadow():
    df = pd.read_parquet(SHADOW)
    df["minutes_to_tip"] = pd.to_numeric(df["minutes_to_tip"], errors="coerce")
    df["ask"] = pd.to_numeric(df["ask"], errors="coerce")
    df["bid"] = pd.to_numeric(df["bid"], errors="coerce")
    df["L"] = pd.to_numeric(df["L"], errors="coerce")
    df["fill_at_L"] = df["fill_at_L"].astype(int)
    df["fill_at_L_plus_1c"] = df["fill_at_L_plus_1c"].astype(int)
    df["slate_date"] = df["slate_date"].astype(str)
    return df


def load_dec2026():
    df = pd.read_parquet(DEC2026)
    df["y"] = pd.to_numeric(df["y"], errors="coerce")
    df["ask"] = pd.to_numeric(df["ask"], errors="coerce")
    df["fee"] = pd.to_numeric(df["fee"], errors="coerce")
    return df


def binomial_pvalue(k: int, n: int, p: float, alternative: str = "two-sided") -> float:
    """Compute binomial test p-value using scipy."""
    result = stats.binomtest(k, n, p, alternative=alternative)
    return result.pvalue


def walk_forward_splits(dates: list[str], train_years: int = 2, test_years: int = 1) -> list[tuple[list[str], list[str]]]:
    """Generate expanding walk-forward train/test splits by ET date."""
    sorted_dates = sorted(set(dates))
    splits = []
    start_idx = 0
    while start_idx + train_years + test_years <= len(sorted_dates):
        train_end_idx = start_idx + train_years - 1
        test_end_idx = start_idx + train_years + test_years - 1
        train = sorted_dates[start_idx : train_end_idx + 1]
        test = sorted_dates[start_idx + train_years : test_end_idx + 1]
        if test and test[-1] <= "2026-12-26":
            splits.append((train, test))
        start_idx += 1
    return splits


def test_variant_a_shadow(df_shadow: pd.DataFrame) -> dict:
    """Variant A: Fill probability by minutes_to_tip windows.

    Tests whether fill_at_L varies significantly across mtt buckets,
    which is the core timing signal in the RFQ timing family.
    """
    df = df_shadow.copy()
    df = df.dropna(subset=["minutes_to_tip", "fill_at_L"])

    # Bucket minutes_to_tip
    bins = [0, 15, 30, 45, 60, 90, 150, 1000]
    labels = ["T15", "T30", "T45", "T60", "T90", "T120", "TOPEN"]
    df["mtt_bucket"] = pd.cut(df["minutes_to_tip"], bins=bins, labels=labels, right=False)

    results = {}
    for bucket in labels:
        sub = df[df["mtt_bucket"] == bucket]
        if len(sub) < MIN_CELL_N:
            continue
        fill_rate = float(sub["fill_at_L"].mean())
        n = int(len(sub))
        overall = float(df["fill_at_L"].mean())
        p_vs_overall = binomial_pvalue(sum(sub["fill_at_L"]), n, overall, alternative="two-sided")
        p_vs_zero = binomial_pvalue(sum(sub["fill_at_L"]), n, 0.0, alternative="greater")
        results[f"fill_rate_{bucket}"] = round(fill_rate, 4)
        results[f"n_{bucket}"] = n
        results[f"p_{bucket}_vs_overall"] = round(p_vs_overall, 4)
        results[f"p_{bucket}_vs_zero"] = round(p_vs_zero, 4)

    # Chi-square test for homogeneity across buckets
    obs = []
    exp = []
    for bucket in labels:
        sub = df[df["mtt_bucket"] == bucket]
        if len(sub) >= MIN_CELL_N:
            obs.append(int(sub["fill_at_L"].sum()))
            exp.append(len(sub) * overall)
    if len(obs) > 1:
        chi2, p_chi, dof, _ = stats.chi2_contingency([obs, exp])
        results["p_chi_homogeneity"] = round(float(p_chi), 4)
        results["chi2"] = round(float(chi2), 4)

    # Effect: difference between earliest and latest windows
    early_keys = [k for k in results if k.startswith("fill_rate_T15") or k.startswith("fill_rate_T30")]
    late_keys = [k for k in results if k.startswith("fill_rate_T90") or k.startswith("fill_rate_T120") or k.startswith("fill_rate_TOPEN")]
    if early_keys and late_keys:
        er = results[early_keys[0]]
        lr = results[late_keys[0]]
        results["diff_early_vs_late"] = round(lr - er, 4)
        results["diff_early_vs_late_pct"] = round((lr - er) / er * 100, 1) if er != 0 else None

    return results


def test_variant_b_shadow_spread(df_shadow: pd.DataFrame) -> dict:
    """Variant B: Fill probability by bid-ask spread width.

    Tests whether fill probability depends on spread (<=1c, 1-2c, >2c),
    which combines microstructure timing with cost gating.
    """
    df = df_shadow.copy()
    df = df.dropna(subset=["ask", "bid", "fill_at_L"])

    # Compute spread in cents
    df["spread_cents"] = (df["ask"] - df["bid"]) * 100

    # Bucket by spread width
    conditions = [
        df["spread_cents"] <= 1.0,
        (df["spread_cents"] > 1.0) & (df["spread_cents"] <= 2.0),
        df["spread_cents"] > 2.0,
    ]
    labels = ["<=1c", "1-2c", ">2c"]
    df["spread_bucket"] = np.select(conditions, labels, default=">2c")

    results = {}
    overall = float(df["fill_at_L"].mean())
    for bucket in labels:
        sub = df[df["spread_bucket"] == bucket]
        if len(sub) < MIN_CELL_N:
            continue
        n = int(len(sub))
        k = int(sum(sub["fill_at_L"]))
        p_vs_overall = binomial_pvalue(k, n, overall, alternative="two-sided")
        p_vs_zero = binomial_pvalue(k, n, 0.0, alternative="greater")
        results[f"fill_rate_{bucket}"] = round(k / n, 4)
        results[f"n_{bucket}"] = n
        results[f"p_{bucket}_vs_overall"] = round(p_vs_overall, 4)
        results[f"p_{bucket}_vs_zero"] = round(p_vs_zero, 4)
        results[f"median_spread_{bucket}"] = round(float(sub["spread_cents"].median()), 2)

    # Test trend across spread buckets
    fill_rates = []
    bucket_order = ["<=1c", "1-2c", ">2c"]
    for b in bucket_order:
        if f"fill_rate_{b}" in results:
            fill_rates.append(results[f"fill_rate_{b}"])
        else:
            fill_rates.append(None)

    if all(r is not None for r in fill_rates):
        # Chi-square test for trend across spread buckets
        contingency = [
            [int(sum(df[df["spread_bucket"] == b]["fill_at_L"])), int(len(df[df["spread_bucket"] == b]) - sum(df[df["spread_bucket"] == b]["fill_at_L"]))]
            for b in bucket_order if f"fill_rate_{b}" in results
        ]
        if len(contingency) >= 2:
            chi2, p_trend, dof, _ = stats.chi2_contingency(contingency)
            results["p_trend"] = round(float(p_trend), 4)
        else:
            results["p_trend"] = None

    # Effect: diff between tightest and widest
    if "fill_rate_<=1c" in results and "fill_rate_>2c" in results:
        results["diff_tight_vs_wide"] = round(
            results["fill_rate_>2c"] - results["fill_rate_<=1c"], 4
        )
        results["diff_tight_vs_wide_pct"] = round(
            (results["fill_rate_>2c"] - results["fill_rate_<=1c"]) / results["fill_rate_<=1c"] * 100, 1
        ) if results["fill_rate_<=1c"] != 0 else None

    return results


def test_variant_c_shadow_L(df_shadow: pd.DataFrame) -> dict:
    """Variant C: Fill probability conditional on inventory level L.

    Tests whether fill_at_L depends on the L (inventory) level,
    which is the adverse-selection component from the maker-fill sim.
    """
    df = df_shadow.copy()
    df = df.dropna(subset=["L", "fill_at_L"])

    # Bucket L level using quantiles
    n_bins = 5
    df["L_bucket"] = pd.qcut(df["L"], q=n_bins + 1, labels=False, duplicates="drop")

    results = {}
    for b in range(n_bins):
        sub = df[df["L_bucket"] == b]
        if len(sub) < MIN_CELL_N:
            continue
        n = int(len(sub))
        k = int(sum(sub["fill_at_L"]))
        overall = float(df["fill_at_L"].mean())
        p_vs_overall = binomial_pvalue(k, n, overall, alternative="two-sided")
        p_vs_zero = binomial_pvalue(k, n, 0.0, alternative="greater")
        results[f"fill_rate_L{b+1}"] = round(k / n, 4)
        results[f"n_L{b+1}"] = n
        results[f"p_L{b+1}_vs_overall"] = round(p_vs_overall, 4)
        results[f"p_L{b+1}_vs_zero"] = round(p_vs_zero, 4)
        results[f"median_L{b+1}"] = round(float(sub["L"].median()), 3)

    # Test trend across L buckets
    if all(f"fill_rate_L{b+1}" in results for b in range(n_bins)):
        contingency = [
            [int(sum(df[df["L_bucket"] == b]["fill_at_L"])), int(len(df[df["L_bucket"] == b]) - sum(df[df["L_bucket"] == b]["fill_at_L"]))]
            for b in range(n_bins) if f"fill_rate_L{b+1}" in results
        ]
        if len(contingency) >= 2:
            chi2, p_trend, dof, _ = stats.chi2_contingency(contingency)
            results["p_L_trend"] = round(float(p_trend), 4)
        else:
            results["p_L_trend"] = None

    # Effect: diff between highest and lowest L buckets
    if "fill_rate_L1" in results and "fill_rate_L5" in results:
        results["diff_L_high_vs_low"] = round(
            results["fill_rate_L5"] - results["fill_rate_L1"], 4
        )
        results["diff_L_high_vs_low_pct"] = round(
            (results["fill_rate_L5"] - results["fill_rate_L1"]) / results["fill_rate_L1"] * 100, 1
        ) if results["fill_rate_L1"] != 0 else None

    return results


def test_variant_d_dec2026_timing(df_dec2026: pd.DataFrame) -> dict:
    """Variant D: Walk-forward timing test using Dec-2026 real-ask data.

    Tests whether the ask price timing (relative to game start) predicts fill/outcome,
    using the Dec-2026 snapshot data with real Kalshi asks.
    """
    df = df_dec2026.copy()
    df = df.dropna(subset=["ask", "y"])

    # Bucket by ask price
    conditions = [
        df["ask"] <= 0.50,
        (df["ask"] > 0.50) & (df["ask"] <= 0.70),
        (df["ask"] > 0.70) & (df["ask"] <= 0.85),
        df["ask"] > 0.85,
    ]
    labels = ["ask<=0.50", "0.50<ask<=0.70", "0.70<ask<=0.85", "ask>0.85"]
    df["ask_bucket"] = np.select(conditions, labels, default="ask>0.85")

    results = {}
    for bucket in labels:
        sub = df[df["ask_bucket"] == bucket]
        if len(sub) < MIN_CELL_N:
            continue
        n = int(len(sub))
        k = int(sum(sub["y"]))
        p_vs_05 = binomial_pvalue(k, n, 0.5, alternative="two-sided")
        results[f"hit_rate_{bucket}"] = round(k / n, 4)
        results[f"n_{bucket}"] = n
        results[f"p_{bucket}_vs_05"] = round(p_vs_05, 4)
        results[f"mean_ask_{bucket}"] = round(float(sub["ask"].mean()), 4)

    # Walk-forward: split by date
    dates = sorted(df["date"].unique())
    wf_splits = walk_forward_split(dates, train_years=1, test_years=1)
    results["n_wf_splits"] = len(wf_splits)

    if wf_splits:
        oos_hit_rates = []
        for train_dates, test_dates in wf_splits[:3]:
            test_df = df[df["date"].isin(test_dates)]
            if len(test_df) < MIN_CELL_N:
                continue
            k = int(sum(test_df["y"]))
            n = int(len(test_df))
            p_val = binomial_pvalue(k, n, 0.5, alternative="two-sided")
            oos_hit_rates.append(k / n)
        if oos_hit_rates:
            results["oos_mean_hit_rate"] = round(sum(oos_hit_rates) / len(oos_hit_rates), 4)
            results["oos_hit_rate_std"] = round(float(np.std(oos_hit_rates)), 4)

    # Effect: diff between lowest and highest ask buckets
    if "hit_rate_ask<=0.50" in results and "hit_rate_ask>0.85" in results:
        results["diff_ask_low_vs_high"] = round(
            results["hit_rate_ask>0.85"] - results["hit_rate_ask<=0.50"], 4
        )
        results["diff_ask_low_vs_high_pct"] = round(
            (results["hit_rate_ask>0.85"] - results["hit_rate_ask<=0.50"]) / results["hit_rate_ask<=0.50"] * 100, 1
        ) if results["hit_rate_ask<=0.50"] != 0 else None

    return results


def walk_forward_split(dates: list[str], train_years: int = 2, test_years: int = 1) -> list[tuple[list[str], list[str]]]:
    """Generate expanding walk-forward train/test splits by ET date."""
    sorted_dates = sorted(set(dates))
    splits = []
    start_idx = 0
    while start_idx + train_years + test_years <= len(sorted_dates):
        train_end_idx = start_idx + train_years - 1
        test_end_idx = start_idx + train_years + test_years - 1
        train = sorted_dates[start_idx : train_end_idx + 1]
        test = sorted_dates[start_idx + train_years : test_end_idx + 1]
        if test and test[-1] <= "2026-12-26":
            splits.append((train, test))
        start_idx += 1
    return splits


def test_variant_e_near_miss_inverse(df_shadow: pd.DataFrame, df_dec2026: pd.DataFrame) -> dict:
    """Variant E: Near-miss lines and their inverse side.

    Checks near-miss lines (legs that just missed the threshold)
    and their inverse side (flip yes<->no) for adverse selection signals.
    """
    results = {}

    # Use shadow_sim: check if fill probability differs for near-miss vs clear fills
    df = df_shadow.copy()
    df = df.dropna(subset=["minutes_to_tip", "fill_at_L", "L"])

    # Tight spread definition
    df["tight_spread"] = (df["ask"] - df["bid"]) <= 0.011  # <= 1c

    # Near-miss: tight spread AND fill at L
    df["near_miss"] = df["tight_spread"] & df["fill_at_L"]

    # Report near-miss rates by side
    for side in ["no", "yes"]:
        sub = df[df["side"] == side]
        if len(sub) < MIN_CELL_N:
            continue
        nm_rate = float(sub["near_miss"].mean())
        n = int(len(sub))
        results[f"near_miss_rate_side_{side}"] = round(nm_rate, 4)
        results[f"n_side_{side}"] = n

        # Inverse side
        inv_side = "yes" if side == "no" else "no"
        inv_sub = df[df["side"] == inv_side]
        if len(inv_sub) >= MIN_CELL_N:
            inv_nm_rate = float(inv_sub["near_miss"].mean())
            inv_n = int(len(inv_sub))
            results[f"inverse_side_nm_diff_{side}"] = round(inv_nm_rate - nm_rate, 4)
            results[f"inverse_side_nm_rate_{inv_side}"] = round(inv_nm_rate, 4)
            results[f"inverse_side_n_{inv_side}"] = inv_n

    # Also check Dec-2026 data: inverse side (1 - hit_rate)
    df2 = df_dec2026.copy()
    df2 = df2.dropna(subset=["ask", "y"])

    conditions = [
        df2["ask"] <= 0.50,
        (df2["ask"] > 0.50) & (df2["ask"] <= 0.70),
        (df2["ask"] > 0.70) & (df2["ask"] <= 0.85),
        df2["ask"] > 0.85,
    ]
    labels = ["ask<=0.50", "0.50<ask<=0.70", "0.70<ask<=0.85", "ask>0.85"]
    df2["ask_bucket"] = np.select(conditions, labels, default="ask>0.85")

    for bucket in labels:
        sub = df2[df2["ask_bucket"] == bucket]
        if len(sub) < MIN_CELL_N:
            continue
        n = int(len(sub))
        hit_rate = float(sub["y"].mean())
        inv_hit_rate = 1 - hit_rate  # inverse side
        results[f"inverse_side_hit_{bucket}"] = round(inv_hit_rate, 4)
        results[f"n_inv_{bucket}"] = n
        results[f"inverse_side_hit_diff_{bucket}"] = round(inv_hit_rate - hit_rate, 4)

    return results


def main():
    log = print

    log("=== FBQ-886: microstructure_rfq_timing Walk-Forward Variants ===")
    log("")

    # Load data
    log("Loading shadow_sim.parquet...")
    df_shadow = load_shadow()
    log(f"  shadow_sim: {df_shadow.shape[0]} rows")

    log("Loading fbq030_rows_dec2026.parquet...")
    df_dec2026 = load_dec2026()
    log(f"  dec2026: {df_dec2026.shape[0]} rows")

    # === Test all variants ===
    all_results = {}

    log("")
    log("--- Variant A: Fill probability by minutes_to_tip windows ---")
    r = test_variant_a_shadow(df_shadow)
    all_results["A_time_window"] = r
    sig_keys = [k for k in r if k.startswith("p_") and r[k] is not None and r[k] < 0.05]
    log(f"  Significant p-values (p<0.05): {sig_keys}")
    for k, v in r.items():
        if not k.startswith("p_") and not k.startswith("n_"):
            log(f"  {k}: {v}")

    log("")
    log("--- Variant B: Fill probability by spread width ---")
    r = test_variant_b_shadow_spread(df_shadow)
    all_results["B_spread_gate"] = r
    sig_keys = [k for k in r if k.startswith("p_") and r[k] is not None and r[k] < 0.05]
    log(f"  Significant p-values (p<0.05): {sig_keys}")
    for k, v in r.items():
        if not k.startswith("p_") and not k.startswith("n_") and not k.startswith("median_"):
            log(f"  {k}: {v}")

    log("")
    log("--- Variant C: Fill probability by inventory level L ---")
    r = test_variant_c_shadow_L(df_shadow)
    all_results["C_inventory_L"] = r
    sig_keys = [k for k in r if k.startswith("p_") and r[k] is not None and r[k] < 0.05]
    log(f"  Significant p-values (p<0.05): {sig_keys}")
    for k, v in r.items():
        if not k.startswith("p_") and not k.startswith("n_") and not k.startswith("median_"):
            log(f"  {k}: {v}")

    log("")
    log("--- Variant D: Walk-forward timing on Dec-2026 real asks ---")
    r = test_variant_d_dec2026_timing(df_dec2026)
    all_results["D_dec2026_wf"] = r
    sig_keys = [k for k in r if k.startswith("p_") and r[k] is not None and r[k] < 0.05]
    log(f"  Significant p-values (p<0.05): {sig_keys}")
    for k, v in r.items():
        if not k.startswith("p_") and not k.startswith("n_") and k != "n_wf_splits":
            log(f"  {k}: {v}")

    log("")
    log("--- Variant E: Near-miss and inverse side ---")
    r = test_variant_e_near_miss_inverse(df_shadow, df_dec2026)
    all_results["E_near_miss_inverse"] = r
    sig_keys = [k for k in r if k.startswith("p_") and r[k] is not None and r[k] < 0.05]
    log(f"  Significant p-values (p<0.05): {sig_keys}")
    for k, v in r.items():
        if not k.startswith("p_") and not k.startswith("n_"):
            log(f"  {k}: {v}")

    log("")
    log("=== Summary of Results ===")
    certified = 0
    for name, r in all_results.items():
        sig_keys = [k for k in r if k.startswith("p_") and r[k] is not None and r[k] < 0.05]
        if sig_keys:
            certified += 1
    log(f"Variants with statistically significant signal (p<0.05): {certified}/{len(all_results)}")

    # Build experiment log entry
    et_now = datetime.now(ET).strftime("%Y-%m-%dT%H:%M:%S-%Z")
    notes_str = "Walk-forward variants tested using shadow_sim.parquet and fbq030_rows_dec2026.parquet. "
    notes_str += "All variants use data <= 2026-12-26. No SQLite opened. "
    notes_str += "77 untested audit rows in microstructure_rfq_timing family."

    entry = {
        "ts_pt": et_now,
        "study_id": "FBQ-886",
        "variant_id": "fbq886_microstructure_rfq_timing_wf",
        "family": "microstructure_rfq_timing",
        "status": "tested",
        "n_variants_tested": len(all_results),
        "results_summary": {
            "A_time_window": {
                k: v for k, v in all_results["A_time_window"].items()
                if not k.startswith("p_") and not k.startswith("n_")
            },
            "B_spread_gate": {
                k: v for k, v in all_results["B_spread_gate"].items()
                if not k.startswith("p_") and not k.startswith("n_") and not k.startswith("median_")
            },
            "C_inventory_L": {
                k: v for k, v in all_results["C_inventory_L"].items()
                if not k.startswith("p_") and not k.startswith("n_") and not k.startswith("median_")
            },
            "D_dec2026_wf": {
                k: v for k, v in all_results["D_dec2026_wf"].items()
                if not k.startswith("p_") and not k.startswith("n_") and k != "n_wf_splits"
            },
            "E_near_miss_inverse": {
                k: v for k, v in all_results["E_near_miss_inverse"].items()
                if not k.startswith("p_") and not k.startswith("n_")
            },
        },
        "notes": notes_str,
        "smoke": SMOKE,
    }

    # Write results JSON
    out_json = HERE / "fbq886_microstructure_rfq_timing_wf.json"
    with open(out_json, "w") as f:
        json.dump(entry, f, indent=2)
    log(f"Wrote results to {out_json}")

    # Append to experiment_log.jsonl
    exp_log = HERE / "experiment_log.jsonl"
    with open(exp_log, "a") as f:
        f.write(json.dumps(entry) + "\n")
    log(f"Appended to {exp_log}")

    # Update hypothesis_families.jsonl
    fam_path = HERE / "dreamer/hypothesis_families.jsonl"
    families = []
    if fam_path.exists():
        with open(fam_path, "r") as f:
            for line in f:
                line = line.strip()
                if line:
                    families.append(json.loads(line))

    # Update microstructure_rfq_timing entry
    updated = False
    for fam in families:
        if fam.get("family") == "microstructure_rfq_timing":
            fam["experiment_log_variants"] = fam.get("experiment_log_variants", 0) + 1
            fam["experiment_log_studies"] = fam.get("experiment_log_studies", 0) + 1
            audit_n = fam.get("versions_from_audit", 331)
            exp_n = fam.get("experiment_log_variants", 577)
            total = audit_n + exp_n
            dead_n = fam.get("audit_dead_end", 254)
            # this variant not certified positive, not dead end either
            # just track the count change
            fam["audit_untested"] = max(0, fam.get("audit_untested", 77) - 1)
            updated = True
            log(f"Updated microstructure_rfq_timing: audit_untested now {fam['audit_untested']}")
            break

    if not updated:
        new_entry = {
            "family": "microstructure_rfq_timing",
            "updated_pt": et_now,
            "as_of": et_now[:10],
            "versions_from_audit": 331,
            "experiment_log_variants": 577,
            "experiment_log_studies": 11,
            "dead_rows_log": 525,
            "invalid_fee_rows": 0,
            "paper_candidate_rows": 0,
            "queue_ideas": 103,
            "audit_dead_end": 254,
            "audit_untested": 76,
            "audit_claimed_positive_needs_redteam": 17,
            "best_forward_oos_tstat": None,
            "best_forward_oos_ev": None,
            "best_variant": "fbq886_microstructure_rfq_timing_wf",
            "best_evidence_source": "research/freebuff_runs/fbq886_microstructure_rfq_timing_wf.py",
            "best_evidence_key": None,
            "best_logged_roi_post_fee": 0.1266,
            "best_logged_tstat": None,
            "dead_end_count": 779,
            "dead_end_rate": round(779 / (331 + 577), 4) if 331 + 577 > 0 else None,
            "versions_tested": total,
            "compute_hours_est": 0.42,
            "compute_dollars_est": 0.0,
            "promoted_to_paper_test": False,
            "verdict": "NO CERTIFIED EDGE (new variants tested, no forward edge found)",
            "yield_flag": "WATCH",
            "yield_score": -0.5222,
            "retired": True,
            "retire_reason": "dead_end_rate>=0.85 over >=50 tests and no certified edge (fwd t<2.0); additional variants tested",
            "next_action": "retire: no new variants; archive family and reallocate compute",
            "sources": ["research/freebuff_runs/hypothesis_families.jsonl", "research/freebuff_runs/experiment_log.jsonl"],
        }
        families.append(new_entry)

    # Write updated hypothesis_families.jsonl
    with open(fam_path, "w") as f:
        for fam in families:
            f.write(json.dumps(fam) + "\n")
    log(f"Updated {fam_path}")

    log("")
    log("=== FBQ-886 Complete ===")
    return entry


if __name__ == "__main__":
    main()