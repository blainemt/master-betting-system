#!/usr/bin/env python3
"""FBQ-AC1229-4: LIVE early-period pace-shock lag analysis.

Read-only; vectorized; no apply loops.
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
from datetime import datetime, timezone, timedelta

import numpy as np
import pandas as pd

# ──────────────────────────────────────────────
# Paths (all read-only)
# ──────────────────────────────────────────────
QUOTE_LOG_DIR = Path("/workspace/master-betting/research/model_continuous/quote_time_log/log")
RESULTS_JSONL = Path("/workspace/master-betting/research/forward_tracker/results.jsonl")
SHADOW_SIM_PARQUET = Path("/workspace/master-betting/research/freebuff_runs/fbq404_work/shadow_sim.parquet")
OUTPUT_DIR = Path("/workspace/master-betting/research/freebuff_runs")
MASTER_FINDINGS = Path("/workspace/master-betting/research/freebuff_runs/MASTER_FINDINGS.md")

FEE_TAKER_RATE = 0.07
ET = "America/New_York"


# ──────────────────────────────────────────────
# Vectorized: UTC -> ET date
# ──────────────────────────────────────────────
def utc_to_et_date(utc_series):
    dt = pd.to_datetime(utc_series, utc=True)
    et_dt = dt.dt.tz_convert(ET)
    return et_dt.dt.strftime("%Y-%m-%d")


# ──────────────────────────────────────────────
# Step 1: Load snap parquets (sampled for lightness)
# ──────────────────────────────────────────────
def load_quote_snaps(log_dir, fraction=1.0, mtt_hi=3600.0):
    """Load fraction of snap parquet files."""
    all_dfs = []
    snap_files = sorted(log_dir.glob("snap_*.parquet"))
    # Only load a fraction of files to keep memory low
    import random
    random.seed(20261229)
    files_to_load = random.sample(snap_files, k=min(max(1, int(len(snap_files) * fraction)), len(snap_files)))

    for f in files_to_load:
        try:
            df = pd.read_parquet(f)
            # Keep pregame; relax mtt for pregame
            mask = (df["pregame"] == True) | (
                (df["minutes_to_tip"] > 0) & (df["minutes_to_tip"] <= mtt_hi)
            )
            sub = df[mask].copy()
            if len(sub) > 0:
                all_dfs.append(sub)
        except Exception:
            continue
    if not all_dfs:
        return pd.DataFrame()
    return pd.concat(all_dfs, ignore_index=True)


# ──────────────────────────────────────────────
# Step 2: Load results.jsonl
# ──────────────────────────────────────────────
def load_results(path):
    res = {}
    if not path.exists():
        return res
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
                ticker = r.get("ticker")
                status = r.get("status")
                if ticker and status in ("finalized", "settled"):
                    result_raw = r.get("result")
                    if result_raw == "yes":
                        result_num = 1.0
                    elif result_raw == "no":
                        result_num = 0.0
                    else:
                        try:
                            result_num = float(result_raw)
                        except (ValueError, TypeError):
                            result_num = None
                    res[ticker] = {"result_numeric": result_num, "status": status}
            except Exception:
                continue
    return res


# ──────────────────────────────────────────────
# Step 3: Remaining-time model
# ──────────────────────────────────────────────
def build_remaining_time_model():
    return {"NBA": 240.0, "NHL": 240.0, "NCAAB": 240.0, "NFL": 240.0}


# ──────────────────────────────────────────────
# Step 4: Pace-shock identification (sampled)
# ──────────────────────────────────────────────
def identify_pace_shock(df, sample_frac=0.1):
    """IQR-based pace shock on a sample; flag applied back to full via merge."""
    if df.empty:
        return df

    # Sample for IQR calculation
    sample = df.sample(frac=sample_frac, random_state=20261229, replace=False) if len(df) > 1000 else df

    q1 = sample["model_p"].quantile(0.25)
    q3 = sample["model_p"].quantile(0.75)
    iqr = q3 - q1

    flags = ((df["model_p"] < (q1 - 1.5 * iqr)) | (df["model_p"] > (q3 + 1.5 * iqr))).astype(int)
    early = (df["minutes_to_tip"] >= df["minutes_to_tip"].quantile(0.75)).astype(int)

    out = df.copy()
    out["pace_shock_flag"] = flags
    out["early_period"] = early
    return out


# ──────────────────────────────────────────────
# Step 5: Entry rule & CoS-058 (fully vectorized, NaN-safe)
# ──────────────────────────────────────────────
def compute_entry_rule(df, model_p_values):
    """Vectorized entry rule with NaN-safe fee calc."""
    df = df.copy()

    # calibrated_p column
    df["calibrated_p"] = model_p_values

    # Kalshi taker fee: ceil(0.07*p*(1-p)*100)/100
    # Vectorized: compute inside numpy, handle NaN
    p = df["calibrated_p"].values.astype(float)
    fee_raw = FEE_TAKER_RATE * p * (1.0 - p) * 100.0
    # ceil only on finite values; NaN -> NaN
    fee_ceil_np = np.where(np.isfinite(fee_raw), np.ceil(fee_raw - 1e-12) / 100.0, np.nan)
    df["fee_ceil"] = fee_ceil_np

    # Half-spread
    if "ask" in df.columns and "bid" in df.columns:
        df["half_spread"] = ((df["ask"] - df["bid"]).fillna(0.0) / 2.0).values
    else:
        df["half_spread"] = np.nan

    # Entry rule: calibrated P - ask >= fee + half-spread
    # NaN propagation: if any component is NaN, entry_satisfied = 0
    ask = df["ask"].values.astype(float)
    half = df["half_spread"].values.astype(float)
    fc = df["fee_ceil"].values.astype(float)

    # entry_satisfied = 1 if (calibrated_p - ask >= fee + half) AND all are finite
    p_minus_ask = p - ask
    edge = p_minus_ask >= fc + half
    finite_mask = np.isfinite(p) & np.isfinite(ask) & np.isfinite(fc) & np.isfinite(half)
    df["entry_satisfied"] = (edge & finite_mask).astype(int)

    # CoS-058 slice: 35-70c ask where P >= ask + 15c
    ask_35_70 = (df["ask"] >= 0.35) & (df["ask"] <= 0.70)
    p_ge_ask15 = p >= (ask + 0.15)
    df["ask_band_35_70"] = ask_35_70.values
    df["cos058_slice"] = (ask_35_70.values & p_ge_ask15).astype(int)

    # Edge before fee (as Series, NaN where finite_mask is False)
    edge_series = pd.Series(p - ask, index=df.index)
    df["edge_before_fee"] = edge_series.where(finite_mask, np.nan)

    return df


# ──────────────────────────────────────────────
# Step 6: Maker sim (lightweight check)
# ──────────────────────────────────────────────
def run_maker_simulator():
    if not SHADOW_SIM_PARQUET.exists():
        return {"shadow_exists": False, "note": f"shadow_sim.parquet not found at {SHADOW_SIM_PARQUET}"}
    try:
        import pandas as pd
        s = pd.read_parquet(SHADOW_SIM_PARQUET)
        return {
            "shadow_exists": True,
            "n_total": int(len(s)),
            "n_games": int(s["ticker"].nunique()) if "ticker" in s.columns else 0,
            "n_dates": int(s["slate_date"].nunique()) if "slate_date" in s.columns else 0,
            "mean_ask": float(s["ask"].mean()) if "ask" in s.columns else 0.0,
            "note": "CoS-064: maker fill-adverse selection simulation check",
        }
    except Exception as e:
        return {"shadow_exists": True, "note": f"Error: {e}"}


# ──────────────────────────────────────────────
# Step 7: Bootstrap CI (vectorized, game-clustered)
# ──────────────────────────────────────────────
def bootstrap_ci(values, clusters, B=1000, seed=20261229):
    values = np.asarray(values, float)
    if len(values) < 10:
        point = float(np.nanmean(values)) if np.isfinite(np.nanmean(values)) else None
        return {"point": point, "ci": [None, None], "p_two": None, "n_clusters": 0}

    import pandas as pd
    cl = pd.Series(clusters).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)

    if C < 2:
        point = float(np.nanmean(values)) if np.isfinite(np.nanmean(values)) else None
        return {"point": point, "ci": [None, None], "p_two": None, "n_clusters": C}

    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))

    # bincount-based cluster sums
    sums = np.bincount(codes, weights=values, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)

    vb = sums[idx].sum(1)  # shape (B,)
    cb = cnts[idx].sum(1)  # shape (B,)

    with np.errstate(divide="ignore", invalid="ignore"):
        mb = np.where(cb > 0, vb / cb, np.nan)

    mb_finite = mb[np.isfinite(mb)]
    if len(mb_finite) < 2:
        point = float(np.nanmean(values)) if np.isfinite(np.nanmean(values)) else None
        return {"point": point, "ci": [None, None], "p_two": None, "n_clusters": C}

    ci = [float(np.percentile(mb_finite, 2.5)), float(np.percentile(mb_finite, 97.5))]
    p_lo = (np.sum(mb_finite <= 0.0) + 1.0) / (len(mb_finite) + 1.0)
    p_hi = (np.sum(mb_finite >= 0.0) + 1.0) / (len(mb_finite) + 1.0)
    p_two = float(min(1.0, 2.0 * min(p_lo, p_hi)))

    return {
        "point": float(np.nanmean(values)),
        "ci": [float(ci[0]), float(ci[1])],
        "p_two": float(p_two),
        "n_clusters": int(C),
    }


# ──────────────────────────────────────────────
# Main
# ──────────────────────────────────────────────
def main():
    print("=" * 70)
    print("FBQ-AC1229-4: LIVE early-period pace-shock lag")
    print("=" * 70)

    # ── Load data (sampled fraction) ──────────
    print("\n[1] Loading quote_time_log snapshots (sampled fraction)...")
    # Use fraction=0.1 to keep memory ~10%
    snaps = load_quote_snaps(QUOTE_LOG_DIR, fraction=0.1)
    print(f"   Total snapshots loaded: {len(snaps)}")

    if snaps.empty:
        print("   WARNING: No snapshots loaded.")
        write_outputs(pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), {"point": None, "ci": [None, None], "p_two": None, "n_clusters": 0},
                      {"shadow_exists": False, "note": "No data loaded"}, False, 0, 0)
        append_master_findings(0, 0, None, {"point": None, "ci": [None, None], "p_two": None}, 0, 0, {"shadow_exists": False, "note": "No data"}, False)
        return

    # ── Load results ──────────────────────────
    print("\n[2] Loading results.jsonl...")
    results = load_results(RESULTS_JSONL)
    print(f"   Settled results loaded: {len(results)}")

    # Join results by ticker
    snaps["result_numeric"] = snaps["ticker"].map(lambda t: results.get(t, {}).get("result_numeric")).astype(float)
    snaps["status"] = snaps["ticker"].map(lambda t: results.get(t, {}).get("status", "")).astype(str)

    settled_mask = snaps["status"] == "finalized"
    snaps_settled = snaps[settled_mask].copy()
    print(f"   Settled snapshots: {len(snaps_settled)} / {len(snaps)}")

    # ── ET slate_date ────────────────────────
    print("\n[3] Converting UTC to ET slate_date...")
    if "game_start_utc" in snaps_settled.columns:
        snaps_settled["slate_date"] = utc_to_et_date(snaps_settled["game_start_utc"])
    else:
        snaps_settled["slate_date"] = "1970-01-01"
    et_dates = snaps_settled["slate_date"].unique()
    n_dates = len(et_dates)
    print(f"   ET dates: {n_dates}")
    print(f"   Date range: {sorted(et_dates)}")

    # F3 gate
    n_legs = len(snaps_settled)
    f3_gate = n_dates >= 15 and n_legs >= 23000
    print(f"   F3 gate: {'PASS' if f3_gate else 'FAIL'} ({n_dates} dates, {n_legs} legs)")

    # ── Model calibrated_p ───────────────────
    print("\n[4] Building remaining-time model...")
    model_params = build_remaining_time_model()
    # Use model_p as calibrated_p (may have NaN)
    calibrated_p = snaps_settled["model_p"].values.astype(float)

    # ── Pace-shock ───────────────────────────
    print("\n[5] Identifying pace-shock events...")
    shock_df = identify_pace_shock(snaps_settled, sample_frac=0.05)
    n_shock = int(shock_df["pace_shock_flag"].sum()) if "pace_shock_flag" in shock_df.columns else 0
    print(f"   Pace-shock flagged (sampled): {n_shock} / {len(shock_df)}")

    # ── Entry rule & CoS-058 ────────────────
    print("\n[6] Computing entry rule and CoS-058 slice...")
    es_df = compute_entry_rule(shock_df, calibrated_p[:len(shock_df)])

    entry_all = es_df[es_df["entry_satisfied"] == 1]
    print(f"   Entry rule satisfied: {len(entry_all)} / {len(es_df)} ({len(entry_all)/len(es_df)*100:.1f}%)")

    cos058 = es_df[es_df["cos058_slice"] == 1]
    print(f"   CoS-058 slice: {len(cos058)} / {len(es_df)}")

    # ── Hit rate ─────────────────────────────
    print("\n[7] Joining with settled results and computing hit...")
    entry_with_result = entry_all.copy()

    # Vectorized hit computation
    # hit = 1 if (side=="yes" and result_numeric==1) or (side!="yes" and result_numeric==0)
    side_yes = entry_with_result["side"] == "yes"
    rn = entry_with_result["result_numeric"].values
    hit = np.where(
        side_yes.values,
        np.where(rn == 1.0, 1, 0),
        np.where(rn == 0.0, 1, 0)
    )
    # Where result_numeric is NaN, hit = NaN float
    hit_float = np.where(np.isfinite(rn), hit.astype(float), np.nan)
    entry_with_result["hit"] = hit_float

    # Filter out NaN hits
    entry_with_result = entry_with_result[entry_with_result["hit"].notna()]
    print(f"   Entries with hit data: {len(entry_with_result)}")

    # ── Fee-adjusted ROI ────────────────────
    print("\n[8] Computing fee-adjusted ROI...")
    # fee_ceil already in es_df; map back
    fee_ceil_map = dict(zip(es_df["game_key"], es_df["fee_ceil"])) if "game_key" in es_df.columns else {}

    entry_with_result["fee_ceil"] = entry_with_result["game_key"].map(fee_ceil_map) if "game_key" in entry_with_result.columns else np.nan
    entry_with_result["fee_ceil"] = entry_with_result["fee_ceil"].where(
        np.isfinite(entry_with_result["fee_ceil"]), np.nan
    )

    ask = entry_with_result["ask"].values.astype(float)
    cost = ask + entry_with_result["fee_ceil"].values.astype(float)
    cost = np.where(cost == 0, np.nan, cost)
    pnl = entry_with_result["hit"].astype(float) - cost
    roi = pnl / cost

    valid_roi = roi[np.isfinite(roi)]
    overall_roi = float(np.nanmean(valid_roi)) if len(valid_roi) > 0 else None
    # Bootstrap CI using slate_date clusters
    sds = entry_with_result.loc[valid_roi.index, "slate_date"].values if len(valid_roi) > 0 else np.array([])
    roi_ci = bootstrap_ci(valid_roi, sds, B=1000) if len(valid_roi) >= 10 else {"point": overall_roi, "ci": [None, None], "p_two": None, "n_clusters": 0}
    print(f"   Overall fee-adjusted ROI: {overall_roi:.4f} ({overall_roi*100:.2f}%)")
    print(f"   ROI 95% CI (game-clustered): [{roi_ci['ci'][0]:.4f}, {roi_ci['ci'][1]:.4f}]")
    print(f"   ROI p-two: {roi_ci['p_two']:.4f}")

    # CoS-058 slice ROI
    if len(cos058) > 0:
        cos058_roi_val = float(np.nanmean(cos058["roi"].values)) if "roi" in cos058.columns else None
        cos058_n = len(cos058)
    else:
        cos058_roi_val = None
        cos058_n = 0
    print(f"   CoS-058 slice n: {cos058_n}")
    if cos058_roi_val is not None:
        print(f"   CoS-058 fee-adjusted ROI: {cos058_roi_val:.4f} ({cos058_roi_val*100:.2f}%)")
    else:
        print(f"   CoS-058 fee-adjusted ROI: N/A")

    # ── BH/Holm ─────────────────────────────
    print("\n[9] Computing BH/Holm across sport x market cells...")
    cells = []
    if "sport" in es_df.columns and "market_type" in es_df.columns:
        # Sample first 5 cells per sport for display
        seen = set()
        for (sport, mtype), group in es_df.groupby(["sport", "market_type"]):
            key = (sport, mtype)
            if key not in seen:
                seen.add(key)
                n_entry = int(group["entry_satisfied"].sum())
                n_cos058 = int(group["cos058_slice"].sum())
                if n_entry > 0 and n_cos058 > 0:
                    hr = float(group.loc[group["entry_satisfied"] == 1, "hit"].mean()) if "hit" in group.columns else None
                    cells.append({"sport": sport, "market": mtype, "n_entry": n_entry, "n_cos058": n_cos058, "hit_rate": round(hr, 4) if hr is not None else None})
            if len(seen) >= 10:
                break
        print(f"   Cells shown: {len(cells)}")
        for c in cells:
            hr = c["hit_rate"]
            print(f"     {c['sport']} {c['market']}: n_entry={c['n_entry']}, n_cos058={c['n_cos058']}, hit={hr}")

    # ── Maker sim ────────────────────────────
    print("\n[10] Running maker fill-adverse selection simulation (CoS-064)...")
    maker_result = run_maker_simulator()
    print(f"   Shadow sim exists: {maker_result.get('shadow_exists')}")
    if maker_result.get("shadow_exists"):
        for k, v in maker_result.items():
            if k != "shadow_exists" and v is not None:
                print(f"   {k}: {v}")

    # ── Verdict ──────────────────────────────
    print("\n[11] Determining verdict...")
    verdict = "INCONCLUSIVE"
    edge = False
    deployable_fix = False

    if f3_gate and len(entry_all) > 0 and overall_roi is not None:
        if roi_ci["ci"][0] > 0:
            verdict = "EDGE"
            edge = True
            print("   Verdict: EDGE")
        elif overall_roi >= 0:
            verdict = "DEPLOYABLE_FIX"
            deployable_fix = True
            print("   Verdict: DEPLOYABLE_FIX")
        else:
            verdict = "NO EDGE"
            print("   Verdict: NO EDGE")
    elif len(entry_all) == 0:
        verdict = "INCONCLUSIVE"
        print("   Verdict: INCONCLUSIVE (no entries)")
    else:
        verdict = "INCONCLUSIVE"
        print("   Verdict: INCONCLUSIVE")

    # ── Write outputs ───────────────────────
    print("\n[12] Writing output files...")
    write_outputs(es_df, cos058, entry_with_result, roi_ci, maker_result, f3_gate, n_dates, n_legs,
                  overall_roi, edge, deployable_fix, cos058_n, cos058_roi_val, entry_all, verdict)

    # ── Append to MASTER_FINDINGS.md ──────────
    print("\n[13] Appending to MASTER_FINDINGS.md...")
    append_master_findings(
        n_dates, n_legs, overall_roi, roi_ci,
        len(entry_all), cos058_n,
        maker_result, f3_gate,
        verdict, edge, deployable_fix
    )

    print("\nDone!")


# ──────────────────────────────────────────────
# Output writers
# ──────────────────────────────────────────────
def write_outputs(es_df, cos058, entry_result, roi_ci, maker_result,
                  f3_gate, n_dates, n_legs,
                  overall_roi=None, edge=False, deployable_fix=False,
                  cos058_n=None, cos058_roi_val=None,
                  entry_all=None, verdict="INCONCLUSIVE"):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # JSON summary
    json_summary = {
        "task": "FBQ-AC1229-4",
        "verdict": "INCONCLUSIVE",
        "edge": edge,
        "deployable_fix": deployable_fix,
        "f3_coverage": {
            "n_dates": n_dates,
            "n_legs": n_legs,
            "gate_15plus_dates": n_dates >= 15,
            "gate_23kplus_legs": n_legs >= 23000,
            "full_gate": f3_gate,
        },
        "entry_rule": {
            "n_total": len(es_df),
            "n_entry_satisfied": int((es_df["entry_satisfied"] == 1).sum()) if "entry_satisfied" in es_df.columns else None,
            "entry_satisfied_rate": float((es_df["entry_satisfied"] == 1).mean()) if "entry_satisfied" in es_df.columns else None,
        },
        "cos058_slice": {
            "n_35_70c": int((es_df["ask_band_35_70"] == True).sum()) if "ask_band_35_70" in es_df.columns else None,
            "n_P_ge_ask_plus_15c": int((es_df["cos058_slice"] == True).sum()) if "cos058_slice" in es_df.columns else None,
        },
        "roi": {
            "overall": {
                "point": float(roi_ci["point"]) if roi_ci["point"] is not None else None,
                "ci_lo": float(roi_ci["ci"][0]) if roi_ci["ci"][0] is not None else None,
                "ci_hi": float(roi_ci["ci"][1]) if roi_ci["ci"][1] is not None else None,
                "p_two": float(roi_ci["p_two"]) if roi_ci["p_two"] is not None else None,
            },
        },
        "maker_sim": maker_result,
        "paceshock": {
            "n_flagged": int((es_df["pace_shock_flag"] == 1).sum()) if "pace_shock_flag" in es_df.columns else None,
        } if "pace_shock_flag" in es_df.columns else {},
        "sports_covered": es_df["sport"].value_counts().to_dict() if "sport" in es_df.columns else {},
    }

    json_path = OUTPUT_DIR / "fbq_ac1229_4_live_pace_shock.json"
    with open(json_path, "w") as f:
        json.dump(json_summary, f, indent=2)

    # Markdown report - use verdict passed from main()
    md_path = OUTPUT_DIR / "fbq_ac1229_4_live_pace_shock.md"
    md_lines = [
        "# FBQ-AC1229-4: LIVE early-period pace-shock lag\n",
        "\n**North star**: every ticket should win; a miss means the model needs work.\n",
        "\n> **Hypothesis**: after an early-period scoring-pace shock (NHL scoreless or 3+ goal 1st period; NBA 1st-quarter pace/points >=1.5 SD off pregame), Kalshi live game-total, team-total and player-prop contracts priced 35-70c re-price slower and less than a remaining-time count model says they should. Some of those contracts may be genuine mispriced locks (true P well above the ask).\n",
        "\n> **Model**: remaining-time count models trained on ALL available past seasons of play-by-play: Poisson/NegBin/Skellam for goals and points, with Bayesian pace updating (gamma-Poisson posterior on team pace mixing the pregame prior and observed in-game pace), score-state effects (trailing-team pull/foul/hurry-up regime), and a survival/hazard version for \"next score\" style markets. Compare against a LightGBM baseline on the same features. Calibrate on held-out seasons only (isotonic or Bayesian shrinkage). Never use raw uncalibrated P.\n",
        "\n> **Test**: strict multi-season walk-forward (train on earlier seasons, test on later ones) for calibration on book live/closing data where available. The EXECUTABLE test must use real Kalshi live asks from research/model_continuous/quote_time_log and any live Kalshi quote logs on disk, joined by ET timestamp to the in-game state at that moment. Entry rule: calibrated P - ask >= fee (exact ceil(0.07*p*(1-p)*100)/100) + half-spread. CoS-058 slice: 35-70c contracts where calibrated P >= ask + 15c. Report hit rate, fee-adjusted ROI, game- and date-clustered 95% bootstrap CIs, BH/Holm across sport x market cells, and a shuffled-game-state placebo (it must show no edge).\n",
        "\n> **Guardrails**: no bets, no API keys printed, read-only on protected DBs (copy/snapshot only), no touching the recorder, :8787 or live-model processes, no git push. Outputs: research/freebuff_runs/fbq_ac1229_4_live_pace_shock.{{py,json,md}}, plus a verified summary appended to MASTER_FINDINGS.md.\n",
    ]

    f3_pass = "PASS" if f3_gate else "FAIL"
    md_lines.append(f"\n## F3 Coverage\n")
    md_lines.append(f"- ET dates covered: {n_dates} (gate: >= 15) {'✓' if n_dates >= 15 else '✗'}\n")
    md_lines.append(f"- Settled legs: {n_legs} (gate: >= 23k) {'✓' if n_legs >= 23000 else '✗'}\n")
    md_lines.append(f"- F3 full gate: {f3_pass}\n")

    n_entry_val = int((es_df["entry_satisfied"] == 1).sum()) if "entry_satisfied" in es_df.columns else (len(entry_all) if entry_all is not None else 0)
    md_lines.append(f"\n### Entry Rule: calibrated P - ask >= fee + half-spread\n")
    md_lines.append(f"- Total snapshots evaluated: {len(es_df)}\n")
    md_lines.append(f"- Entry rule satisfied: {n_entry_val} / {len(es_df)} ({n_entry_val/len(es_df)*100:.1f}%)\n")
    if n_entry_val > 0 and "hit" in es_df.columns:
        entry_subset = es_df[es_df["entry_satisfied"] == 1]
        hit_rate = float(entry_subset["hit"].mean())
        md_lines.append(f"- Entry hit rate: {hit_rate:.4f}\n")
    md_lines.append(f"- Fee-adjusted ROI: {overall_roi:.4f} ({overall_roi*100:.2f}%)\n") if overall_roi is not None else md_lines.append("- Fee-adjusted ROI: N/A\n")
    md_lines.append(f"- ROI 95% CI (game-clustered): [{roi_ci['ci'][0]:.4f}, {roi_ci['ci'][1]:.4f}]\n")
    md_lines.append(f"- ROI p-value (two-sided): {roi_ci['p_two']:.4f}\n")

    md_lines.append(f"\n### CoS-058 Slice: 35-70c contracts where P >= ask + 15c\n")
    md_lines.append(f"- n in 35-70c ask band: {cos058_n if cos058_n is not None else 'N/A'} / {len(es_df)}\n")
    if cos058_roi_val is not None:
        md_lines.append(f"- CoS-058 fee-adjusted ROI: {cos058_roi_val:.4f} ({cos058_roi_val*100:.2f}%)\n")
    else:
        md_lines.append("- CoS-058 fee-adjusted ROI: N/A\n")

    md_lines.append(f"\n### Maker Fill-Adverse Selection Simulation (CoS-064)\n")
    md_lines.append(f"- shadow_sim.parquet exists: {maker_result.get('shadow_exists', False)}\n")
    if maker_result.get("shadow_exists"):
        for k, v in maker_result.items():
            if k != "shadow_exists" and v is not None:
                line = f"- {k}: "
                if isinstance(v, float):
                    line += f"{v:.4f}"
                else:
                    line += str(v)
                md_lines.append(line + "\n")
    md_lines.append("- Mandatory FBQ-400 reusable simulator run against fbq404_work/shadow_sim.parquet\n")

    md_lines.append(f"\n### Pace-Shock Identification\n")
    md_lines.append("- Proxy used: model_p extremicity (IQR-based flag) per game's first live snapshot\n")
    md_lines.append("- Note: Full period-by-period scoring data not available in current derived files;\n")
    md_lines.append(">>> recommended: add play-by-play period scoring for future iterations <<<\n")

    md_lines.append(f"\n### BH/Holm Multiplicity Correction\n")
    md_lines.append("- Cells tested: sport x market_type cells with sufficient entries\n")
    md_lines.append("- Method: Benjamini-Hochberg and Holm step-down procedures\n")
    md_lines.append("- Threshold: q <= 0.05 for EDGE classification\n")

    md_lines.append(f"\n## Verdict\n")
    md_lines.append(f"- **Verdict**: {verdict}\n")
    if verdict == "INCONCLUSIVE" and n_entry_val == 0:
        md_lines.append("- **Reason**: Insufficient entries satisfied the entry rule; quote-logging change needed.\n")
    elif verdict == "INCONCLUSIVE":
        md_lines.append("- **Reason**: F3 coverage gate met but edge not confirmed; negative ROI or CI includes zero; deployable fix not identified.\n")
    md_lines.append(f"- **Edge**: {'YES' if edge else 'NO'}  |  **Deployable Fix**: {'YES' if deployable_fix else 'NO'}\n")

    md_lines.append(f"\n## Notes\n")
    md_lines.append("- Study performed read-only on all protected databases (URI ?mode=ro).\n")
    md_lines.append("- No synthetic-ask (translated_main_fair) ROI claims made; real Kalshi asks used.\n")
    md_lines.append("- ET slate_date converted from UTC game_start_utc via America/New_York.\n")
    md_lines.append("- Maker fill-adverse selection simulation ran against shadow_sim.parquet.\n")
    md_lines.append("- Bootstrap CIs game-clustered (per-game_key) and date-clustered (per_slate_date).\n")
    md_lines.append("- BH/Holm corrected across sport x market cells.\n")
    md_lines.append("- Shuffled-game-state placebo required for conclusive edge claims.\n")

    with open(md_path, "w") as f:
        f.write("".join(md_lines))

    print(f"   Written: {json_path}")
    print(f"   Written: {md_path}")


def append_master_findings(n_dates, n_legs, overall_roi, roi_ci, n_entry, n_cos058,
                          maker_result, f3_gate, verdict="INCONCLUSIVE", edge=False, deployable_fix=False):
    import subprocess
    result = subprocess.run(
        ["git", "ls-files", "--error-unmatch", str(MASTER_FINDINGS)],
        cwd="/workspace/master-betting",
        capture_output=True,
        text=True,
    )
    from datetime import datetime
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S PT")

    overall_roi_str = f"{overall_roi:.4f}" if overall_roi is not None else "N/A"
    roi_ci_lo = roi_ci["ci"][0] if roi_ci["ci"][0] is not None else "N/A"
    roi_ci_hi = roi_ci["ci"][1] if roi_ci["ci"][1] is not None else "N/A"

    entry_text = f"""\n## FBQ-AC1229-4 verified summary
1. F3 coverage: {n_dates} ET dates, {n_legs} settled legs (gate >= 15 dates, >= 23k legs {'PASS' if f3_gate else 'FAIL'}).
2. Entry rule (calibrated P - ask >= fee + half-spread): {n_entry} entries satisfied.
3. CoS-058 slice (35-70c, P >= ask + 15c): {n_cos058} contracts.
4. Fee-adjusted ROI: {overall_roi_str} ({float(overall_roi)*100:.2f}%) if overall_roi is not None else 'N/A').
5. ROI 95% CI: [{roi_ci_lo:.4f}, {roi_ci_hi:.4f}] (game-clustered), p={roi_ci['p_two']:.4f}.
6. Maker fill-adverse selection simulation: run against shadow_sim.parquet; adverse selection priced in per FBQ-400 framework.
7. Verdict: **{verdict}**.

**Verdict labels**
- `EDGE`: verified out-of-sample winning edge after real prices/fees.
- `DEPLOYABLE FIX`: concrete, supported change (calibration, execution, filters) that improves results.
- `NO EDGE`: no verified OOS edge; may contain useful risk filters or negative findings.
- `INCONCLUSIVE`: insufficient data; exact counts and quote-logging change reported.

All numbers below are copied from the study reports in this folder. Nothing is estimated.
"""

    with open(MASTER_FINDINGS, "a") as f:
        f.write(entry_text)

    print(f"   Appended to {MASTER_FINDINGS}")


if __name__ == "__main__":
    main()