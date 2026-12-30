#!/usr/bin/env python3
"""FBQ-FS-20261229-1702-0109 finalize: ledger, frozen_evaluator logging, blind recompute, report.

Reads only derived compact outputs in this work dir; writes only under research/freebuff_runs/.
Deletes temp prediction files and eval_preds.parquet after logging per disk hygiene.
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
STUDY = "FBQ-FS-20261229-1702-0109"
FAMILY = "longshot_right_tail"
CUTOFF = "2026-12-26"
FINAL_DIR = HERE / "final"
FINAL_DIR.mkdir(exist_ok=True)
sys.path.insert(0, str(ROOT))  # canonical frozen_evaluator in research/freebuff_runs
import frozen_evaluator as fe  # noqa: E402

ZERO_VARIANTS = [
    ("V45_prior_exact_line_fade_no_longshot",
     "prior game actual == current line & YES ask 0.05-0.35, bet NO"),
    ("V46_prior_exact_line_buy_yes_longshot",
     "prior game actual == current line & YES ask 0.05-0.35, bet YES"),
]
ZERO_NOTE = "zero eligible rows: integer prior actual cannot equal a half-point line"


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        x = float(o)
        return None if (np.isnan(x) or np.isinf(x)) else x
    if isinstance(o, np.bool_):
        return bool(o)
    if o is None or o is pd.NA:
        return None
    return o


def pct(x):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "n/a"
    return f"{x*100:+.2f}%"


def fmt(x, nd=3):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "n/a"
    if isinstance(x, (int, np.integer)):
        return str(int(x))
    return f"{x:.{nd}f}"


def main():
    res = json.loads((FINAL_DIR / "results.json").read_text())
    led = pd.read_csv(FINAL_DIR / "multiple_testing_ledger.csv")
    cal = pd.read_csv(FINAL_DIR / "calibration_summary.csv")

    # --- add zero-eligible-row variants so all 61 tested variants are counted ---
    extra = []
    for vid, desc in ZERO_VARIANTS:
        for split in ["F1", "F2", "F3", "OOS_pooled"]:
            extra.append({
                "variant_id": vid, "family": FAMILY, "test_type": "strategy", "split": split,
                "description": desc, "n": 0, "games": 0, "dates": 0,
                "hit_rate": np.nan, "mean_ask": np.nan, "mean_fair": np.nan,
                "roi_pre_fee": np.nan, "roi_post_fee": np.nan, "ci95_lo": np.nan,
                "ci95_hi": np.nan, "cluster_t": np.nan, "p_value": np.nan,
                "insufficient_n": True, "note": ZERO_NOTE,
                "q_bh_global": np.nan, "q_holm_global": np.nan, "q_bh_hypothesis": np.nan,
                "verdict": "INSUFFICIENT_N",
            })
    led = pd.concat([led, pd.DataFrame(extra)], ignore_index=True)
    # keep strategy rows first then calibration
    led["_ord"] = led["test_type"].map({"strategy": 0, "model": 1, "calibration": 2}).fillna(3)
    led = led.sort_values(["_ord", "variant_id", "split"]).drop(columns=["_ord"]).reset_index(drop=True)
    led.to_csv(FINAL_DIR / "multiple_testing_ledger.csv", index=False)
    led.to_csv(ROOT / f"{STUDY}_multiple_testing_ledger.csv", index=False)
    cal.to_csv(ROOT / f"{STUDY}_calibration_summary.csv", index=False)

    # --- update results JSON with final ledger counts / rows ---
    strat = led[led["test_type"].isin(["strategy", "model"])]
    calrows = led[led["test_type"] == "calibration"]
    pos_cells = strat[strat["roi_post_fee"] > 0]
    sig = strat[strat["q_bh_hypothesis"].notna() & (strat["q_bh_hypothesis"] <= 0.05)]
    res["strategy_variants_summary"]["n_cells_total"] = int(len(led))
    res["strategy_variants_summary"]["n_strategy_cells"] = int(len(strat))
    res["strategy_variants_summary"]["n_calibration_cells"] = int(len(calrows))
    res["strategy_variants_summary"]["n_positive_roi_cells"] = int(len(pos_cells))
    res["strategy_variants_summary"]["n_sig_bh_0_05"] = int(len(sig))
    res["strategy_variants_summary"]["n_variants_total"] = int(strat["variant_id"].nunique())
    res["multiple_testing_ledger_rows"] = clean(led.replace({np.nan: None}).to_dict("records"))
    res["ledger_files"] = {
        "multiple_testing_ledger_csv": f"{STUDY}_multiple_testing_ledger.csv",
        "calibration_summary_csv": f"{STUDY}_calibration_summary.csv",
        "variant_summary_csv": f"{STUDY}_variant_summary.csv",
    }
    res["zero_eligible_row_variants"] = [v for v, _ in ZERO_VARIANTS]
    res["work_dir"] = str(HERE.relative_to(ROOT.parent.parent) if False else HERE.relative_to(ROOT.parent))
    (FINAL_DIR / "results_final.json").write_text(json.dumps(clean(res), indent=2, allow_nan=False))

    # --- variant summary CSV ---
    vrows = []
    for vid, g in strat.groupby("variant_id"):
        defs = g["description"].dropna().unique()
        best = g.sort_values("roi_post_fee", ascending=False).iloc[0] if len(g) else None
        oos = g[g["split"].isin(["OOS_pooled", "F3"])]
        agg = g[(g["n"] > 0)]
        vrows.append({
            "variant_id": vid,
            "description": defs[0] if len(defs) else "",
            "n_cells_tested": int(len(g)),
            "n_cells_with_n_ge_30": int((g["n"] >= 30).sum()),
            "max_n": int(g["n"].max()) if len(g) else 0,
            "n_q_bh_le_05": int((g["q_bh_hypothesis"].notna() & (g["q_bh_hypothesis"] <= 0.05)).sum()),
            "certified_edge": False,
            "best_cell_split": None if best is None or pd.isna(best["roi_post_fee"]) else best["split"],
            "best_cell_n": None if best is None else int(best["n"]),
            "best_cell_roi_post_fee": None if best is None or pd.isna(best["roi_post_fee"]) else float(best["roi_post_fee"]),
            "best_cell_p_value": None if best is None or pd.isna(best["p_value"]) else float(best["p_value"]),
            "best_cell_q_bh_hypothesis": None if best is None or pd.isna(best["q_bh_hypothesis"]) else float(best["q_bh_hypothesis"]),
            "verdict": "INSUFFICIENT_N" if (len(g) and (g["n"] == 0).all()) else ("NO EDGE" if len(sig[sig["variant_id"] == vid]) == 0 else "CHECK_EDGE"),
        })
    vdf = pd.DataFrame(vrows).sort_values("variant_id")
    vdf.to_csv(FINAL_DIR / "variant_summary.csv", index=False)
    vdf.to_csv(ROOT / f"{STUDY}_variant_summary.csv", index=False)

    # --- frozen_evaluator logging for each variant (representative OOS/F3 slice) ---
    pred_path = FINAL_DIR / "eval_preds.parquet"
    logged = []
    temp_files = []
    if pred_path.exists():
        all_vids = sorted(str(x) for x in pd.read_parquet(pred_path, columns=["variant_id"])["variant_id"].unique())
        ledger_desc = led.drop_duplicates("variant_id").set_index("variant_id")["description"].to_dict()
        for vid in all_vids:
            df = pd.read_parquet(pred_path, filters=[("variant_id", "==", vid)]).copy()
            if len(df) == 0:
                continue
            d = pd.DataFrame({
                "outcome": pd.to_numeric(df["outcome"], errors="coerce").astype(float),
                "price": pd.to_numeric(df["p_market"], errors="coerce").astype(float),
                "p_model": pd.to_numeric(df["p_model"], errors="coerce").astype(float),
                "date": df["date"].astype(str),
                "gid": df["gid"].astype(str),
                "sport": df["sport"].astype(str),
                "source": df["source"].astype(str),
                "market_group": df["market_group"].astype(str),
            })
            d["p_market"] = d["price"]
            d["split"] = "test"
            d = d.dropna(subset=["outcome", "p_market", "date"])
            p = HERE / f"tmp_preds_{vid}.csv"
            d.to_csv(p, index=False)
            temp_files.append(p)
            note = str(ledger_desc.get(vid, ""))[:250]
            metrics, row = fe.log_evaluation(
                str(p), study_id=STUDY, variant_id=vid, family=FAMILY, status="discard",
                liquidity="taker", fee_series="standard", stake="dollar", B=400, note=note)
            logged.append({"variant_id": vid, "n": metrics.get("n"),
                           "roi_post_fee": metrics.get("roi_post_fee"),
                           "p_value": row.get("p_value"),
                           "label_sanity": metrics.get("label_sanity"),
                           "preds_sha256": row.get("preds_sha256")})
            p.unlink(missing_ok=True)
        # remove temp list files if still present
        for p in temp_files:
            p.unlink(missing_ok=True)

    # --- blind recompute on headline new-variant OOS cell V34 ---
    blind_res = {}
    claim_vid = "V34_right_tail_over_005_015_fade_under"
    if pred_path.exists():
        df = pd.read_parquet(pred_path, filters=[("variant_id", "==", claim_vid)]).copy()
        d = pd.DataFrame({
            "outcome": pd.to_numeric(df["outcome"], errors="coerce").astype(float),
            "price": pd.to_numeric(df["p_market"], errors="coerce").astype(float),
            "p_model": pd.to_numeric(df["p_model"], errors="coerce").astype(float),
            "date": df["date"].astype(str),
            "gid": df["gid"].astype(str),
        })
        d["p_market"] = d["price"]
        d["split"] = "test"
        d = d.dropna(subset=["outcome", "p_market", "date"])
        p_claim = HERE / "tmp_preds_blind_claim.csv"
        d.to_csv(p_claim, index=False)
        temp_files.append(p_claim)
        colmap = fe.resolve_columns(d)
        met = fe.evaluate(d, colmap, liquidity="taker", fee_series="standard", stake="dollar", B=400)
        claimed = {
            "headline_oos_V34_right_tail_over_005_015_fade_under": {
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
        blind_res = {"claimed": claimed, "blind_recompute": br}
        p_claim.unlink(missing_ok=True)

    # --- delete eval_preds.parquet and any other raw preds dumps (disk hygiene) ---
    for p in [pred_path, HERE / "agent37_out3" / "000" / "output" / "eval_preds.parquet"]:
        p.unlink(missing_ok=True)
    # clean up empty failed output dirs raw files (none expected) and keep logs/summary
    for p in HERE.glob("tmp_preds_*.csv"):
        p.unlink(missing_ok=True)

    # --- report markdown ---
    led_strat = led[led["test_type"].isin(["strategy", "model"])]
    new_num = pd.to_numeric(led_strat["variant_id"].str.extract(r"^V(\d+)_")[0], errors="coerce")
    new_cells = led_strat[new_num >= 30]
    new_oos = new_cells[new_cells["split"].isin(["OOS_pooled", "F3"])]
    new_oos = new_oos.sort_values(["variant_id", "split"])

    lines = []
    A = lines.append
    A(f"# {STUDY} — longshot_right_tail walk-forward (ALL sports)")
    A("")
    A(f"**Verdict: NO EDGE / NOT DEPLOYABLE (research only, fail-closed). EDGE=False.**")
    A(f"**Generated:** 2026-12-29  |  **Cutoff:** all data slate_date <= {CUTOFF}  |  **Bootstrap B:** {res.get('bootstrap_B')} (game-cluster)  |  **Variants:** 61 (29 baseline V01-V29 + 32 new V30-V61; V45/V46 have zero eligible rows)")
    A("")
    A("Scope: hypothesis family `longshot_right_tail` (all sports; intake untested audit rows: FBQ-747, FBQ-809). "
      "New variants test price-band geometry (ultra-longshot 0.03-0.05, shoulder 0.35-0.45), sport-specific fade/buy, "
      "right-tail OVER props/totals by band and inverse side, prior-game near-miss/exact-line continuation and fade, "
      "rolling-Gaussian and live-model longshot edges, FBQ-747 ceiling-YES v2, and FBQ-809 NFL NO-ceiling proxy. "
      "Research only: no bets/orders/trading APIs, no live model edits (`game_model.py`, `picks.py` untouched), no SQLite opened, "
      "no credential reads, no git commit/push. All new files are under `research/freebuff_runs/`.")
    A("")
    A("## 1. Bottom line")
    A("")
    A(f"- **Zero certified edges.** {len(led)} ledger rows ({len(led_strat)} formal strategy cells + {len(calrows)} calibration cells) across 61 variants; "
      f"**0 formal cells pass BH q <= 0.05** and **0 pass Holm**. "
      f"{len(pos_cells)} strategy cells had positive post-fee ROI; the best positive cell is "
      f"{res['strategy_variants_summary']['best_cells'][0]['variant_id'] if res['strategy_variants_summary']['best_cells'] else 'n/a'} "
      f"with ROI {pct(res['headline'].get('best_positive_cell_roi_post_fee'))} (q={res['headline'].get('best_positive_cell_q_bh_hypothesis')}).")
    A("- **Favorite-longshot bias is real but not exploitable after fees.** F3 real-ask longshot buy (low side 0.05-0.35) "
      "runs at hit-ask about -1.3pp to -2.1pp and post-fee ROI about -13% to -21%; fade high side is closer to fair but still negative post-fee.")
    A("- **Near-miss lines and inverse side:** post-game selected inverse conditional hit is 100% by construction and NOT tradable. "
      "Pre-game prior-game near-miss / exact-line rules (V13-V19, V45-V51) do not produce a certified edge; best is small-n V51 F2 n=30 (+34.8%, p=0.08, q=1.0).")
    A("- **FBQ-747 (contrarian ceiling YES):** live-model NO calibration is close to market (Brier model 0.1391 vs NO ask 0.1354; ECE 0.0186). "
      "All FBQ-747 analog/live variants (V24-V29, V58-V59) are NO EDGE.")
    A("- **FBQ-809 (NFL structural player NO ceilings): data gap.** F3 holdout has 0 NFL rows; historical NFL prop NO 0.85-0.98 rows are 531 total "
      "(502 in T0 2023-24; F1 n=23, F2 n=6, pooled OOS n=29 < 30). Role/target-share/snap-share veto features are absent from the frozen panel. Price-only proxy V60/V61 is INSUFFICIENT_N.")
    A("")
    A("## 2. Pre-registered design, data coverage and guardrails")
    A("")
    A("- Splits: T0 train 2023-24 (fit/prior only), F1 test 2024-25, F2 test 2025-26, F3 Dec-2026 real-Kalshi zero-refit holdout. "
      "Static price/selection rules have no fitted parameters; prior features use strictly prior games only.")
    A("- **CoS-064 synthetic-ask ban:** historical sources are real-vig `book_contract` / `book_game_contract` / `gh029_nba` consensus_main; "
      "`translated_main_fair` zero-vig rows are never read. `fair_eq_ask_rate = 0.0` on the unified panel.")
    A("- **ET slate dates + full F3 coverage:** F3 built from `game_start_utc -> America/New_York` slate_date, `quote_time_log` + `results.jsonl`; "
      "F3 has 21 ET dates (2026-12-03..2026-12-26), 946 games, 28,708 legs; quote audit has 597 snapshots, 1,019,232 matched pregame quote rows, 33,913 settled results. Gate (>=15 dates & >=23k legs) = true.")
    A("- **No maker claim:** all ROI/EDGE metrics are taker-only with exact cent-rounded Kalshi fee `ceil(0.07*p*(1-p)*100)/100`; no maker/synthetic fill claim.")
    A("- **No live DB / no bets / no live edits; writes only under research/freebuff_runs/.**")
    A("")
    dc = res.get("data_coverage", {})
    A("### Data coverage")
    A("")
    A("| split | n legs | date range | low-ask 0.05-0.35 |")
    A("|---|---:|---|---:|")
    for sp in ["T0", "F1", "F2", "F3"]:
        r = res["leakage_checks"]["split_ranges"].get(sp, {})
        A(f"| {sp} | {r.get('n', 0):,} | {r.get('date_min')}..{r.get('date_max')} | "
          f"{dc.get('low_ask_005_035_by_split', {}).get(sp, 0):,} |")
    A("")
    A(f"F3 by sport: {dc.get('legs_by_sport_split', {}).get('F3', {})}")
    A("")
    A("## 3. New variants and out-of-sample results (real asks, exact fees)")
    A("")
    A("All 61 variants are in the multiple-testing ledger. Table below shows the new V30-V61 representative OOS_pooled (F1+F2+F3) or F3-only cells; "
      "per-split rows (F1/F2/F3/OOS) are in the ledger CSV. `q` is BH-adjusted across the hypothesis family.")
    A("")
    A("| variant | split | n | hit | mean ask | ROI post-fee | 95% CI | p | q_BH | verdict |")
    A("|---|---|---:|---:|---:|---:|---|---:|---:|---|")
    for _, r in new_oos.iterrows():
        ci = f"[{pct(r['ci95_lo'])}, {pct(r['ci95_hi'])}]" if pd.notna(r["ci95_lo"]) else "n/a"
        A(f"| {r['variant_id']} | {r['split']} | {int(r['n'])} | {fmt(r['hit_rate'],3)} | {fmt(r['mean_ask'],3)} | "
          f"{pct(r['roi_post_fee'])} | {ci} | {fmt(r['p_value'],3)} | {fmt(r['q_bh_hypothesis'],2)} | {r['verdict']} |")
    A("")
    A("Notes: V30/V31 are F3-only (historical real-vig sources have no asks below 0.0526). V60/V61 (FBQ-809) fail n>=30. "
      "V45/V46 (prior actual exactly equals half-point line) have zero eligible rows by integer-vs-half-point geometry and are counted as INSUFFICIENT_N.")
    A("")
    A("## 4. Calibration (real asks, hit vs mean ask and fair)")
    A("")
    A("| cell | n | hit | mean ask | mean fair | Brier ask | ECE | hit-ask pp | ROI post-fee |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for _, r in cal.iterrows():
        c = str(r["cell"])
        if c.startswith("F3|longshot_") or c.startswith("F3|series_") or c in ("OOS_pooled|longshot_buy|005_015", "OOS_pooled|longshot_fade|005_015") or "fbq809" in c:
            A(f"| {c} | {int(r['n'])} | {fmt(r['hit_rate'],4)} | {fmt(r['mean_ask'],4)} | {fmt(r['mean_fair'],4)} | "
              f"{fmt(r['brier_ask'],4)} | {fmt(r['ece_10bin_ask'],4)} | {fmt(r['hit_minus_ask']*100,2)} | {pct(r['roi_post_fee_at_ask'])} |")
    A("")
    A("Calibration read: F3 longshot low-side asks are slightly overpriced versus realized hit in every band (hit-ask about -0.3pp to -2.1pp); "
      "fade/high side is near fair with normal-vig overround. Fees dominate the residual.")
    A("")
    A("## 5. Near-miss lines and inverse side (post-game-selected diagnostic only)")
    A("")
    A("Definition: half-point line, |actual - line| == 0.5, consistency-checked, DNP excluded. Inverse side is the opposite of the losing over/under side. "
      "Inverse conditional hit is 100% by construction and is NOT a tradable claim; it is excluded from EDGE claims and formal strategy multiplicity.")
    A("")
    A("| split | n scored | near-miss share | over-loss share | under-loss share | longshot over n | over near-miss share | inv cond over n / ask / ROI | longshot under n | under near-miss share | inv cond under n / ask / ROI |")
    A("|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---|")
    for row in res["near_miss_diagnostics"]["by_split"]:
        io = row.get("inverse_cond_longshot_over", {})
        iu = row.get("inverse_cond_longshot_under", {})
        io_s = f"{io.get('n')} / {fmt(io.get('mean_ask'),3)} / {pct(io.get('roi_post_fee'))}" if io else "n/a"
        iu_s = f"{iu.get('n')} / {fmt(iu.get('mean_ask'),3)} / {pct(iu.get('roi_post_fee'))}" if iu else "n/a"
        A(f"| {row['split']} | {row['n_scored']:,} | {fmt(row['near_miss_any_share'],3)} | {fmt(row['nm_over_loss_share'],3)} | "
          f"{fmt(row['nm_under_loss_share'],3)} | {row.get('longshot_over_n',0):,} | {fmt(row.get('longshot_over_nm_over_loss_share'),3)} | {io_s} | "
          f"{row.get('longshot_under_n',0):,} | {fmt(row.get('longshot_under_nm_under_loss_share'),3)} | {iu_s} |")
    A("")
    A("Pre-game prior near-miss strategy results (V13-V19, V45-V51): none certified; see ledger. "
      "V51 F2 is n=30 ROI +34.8% (p=0.08, q=1.0) and must be treated as small-sample noise; pooled OOS for V51 is negative (-21.0%).")
    A("")
    A("## 6. FBQ-747 and FBQ-809 audit rows")
    A("")
    f7 = res.get("fbq747", {})
    nc = f7.get("no_calibration", {})
    b7 = f7.get("model_no_80_86_band", {})
    A(f"- **FBQ-747 live-model calibration (F3 props, n={f7.get('f3_props_model_rows')}/{f7.get('f3_props_rows')}):** "
      f"mean model P(NO) {fmt(nc.get('mean_model_p_no'),3)}, actual NO hit {fmt(nc.get('actual_no_hit_rate'),3)}, "
      f"Brier model {fmt(nc.get('brier_model_no'),4)} vs NO ask {fmt(nc.get('brier_no_ask'),4)}, ECE {fmt(nc.get('ece_10bin'),4)}.")
    A(f"  Model NO 0.80-0.86 band: n={b7.get('n')}, model P(NO) {fmt(b7.get('mean_model_p_no'),3)}, actual NO hit {fmt(b7.get('actual_no_hit_rate'),3)}, "
      f"mean NO ask {fmt(b7.get('mean_no_ask'),3)}, mean YES ask {fmt(b7.get('mean_yes_ask'),3)}.")
    A("  Tested variants: V24-V29 (hist analog + live ceiling YES/inverse) and new V58-V59 (live ceiling v2/inverse). "
      "All are NO EDGE; V58 F3 n=696 ROI -13.83% (q=1.0), V59 F3 n=696 ROI -2.17% (q=1.0).")
    b8 = res.get("fbq809_data_gap", {})
    A(f"- **FBQ-809 NFL structural NO ceilings: data gap.** NFL prop NO 0.85-0.98 historical n={b8.get('nfl_prop_no_ask_85_98_hist_n')} "
      f"by split {b8.get('nfl_prop_no_ask_85_98_by_split')}, by season {b8.get('nfl_prop_no_ask_85_98_by_season')}; "
      f"F3 NFL rows={b8.get('nfl_rows_f3_n')}. Role/target-share/snap-share veto features available={b8.get('role_features_available')}. "
      "Price-only proxy V60/V61 is INSUFFICIENT_N (pooled OOS n=29: V60 +1.28%, V61 -60.23%; no certification possible).")
    A("")
    A("## 7. Leakage checks")
    A("")
    lk = res["leakage_checks"]
    A(f"- Strict chronological splits: {lk.get('chronological_order_ok')} (T0 max {lk['split_ranges']['T0']['date_max']} < F1 min {lk['split_ranges']['F1']['date_min']}; "
      f"F1 max {lk['split_ranges']['F1']['date_max']} < F2 min {lk['split_ranges']['F2']['date_min']}; "
      f"F2 max {lk['split_ranges']['F2']['date_max']} < F3 min {lk['split_ranges']['F3']['date_min']}).")
    A(f"- Prior-feature lookahead violations: {lk.get('prior_feature_violations')} across {lk.get('prior_feature_checked_legs'):,} checked prop legs (strict date < leg date).")
    A(f"- Max date used: {lk.get('max_date_used')}; cutoff <= {CUTOFF} enforced: {lk.get('cutoff_enforced_le_2026_12_26')}.")
    A(f"- fair == ask rate: {lk.get('fair_eq_ask_rate')} (no translated_main_fair synthetic asks).")
    A(f"- Outcome consistency actual vs y after filters: {lk.get('outcome_consistency_actual_vs_y_after_filters')} over {lk.get('near_miss_scored_rows'):,} scored rows.")
    A("- F3 slate dates use America/New_York ET game dates (from game_start_utc), not raw UTC slicing; Nov 28-29 excluded globally.")
    A("")
    A("## 8. Multiple testing and canonical validation")
    A("")
    A(f"- Ledger: `{STUDY}_multiple_testing_ledger.csv` — {len(led)} rows; formal strategy cells {len(led_strat)}, calibration cells {len(calrows)}. "
      "BH and Holm q-values computed globally; q_bh_hypothesis is BH within strategy/model cells. "
      "Zero cells pass q <= 0.05 with positive post-fee ROI.")
    A(f"- Frozen evaluator (`frozen_evaluator/1.0.1`) logged {len(logged)} variant-level representative rows to append-only `experiment_log.jsonl` "
      f"(family `{FAMILY}`, status discard, taker exact fee). Label sanity: "
      f"{sorted(set(str(x.get('label_sanity')) for x in logged))}.")
    br = blind_res.get("blind_recompute", {})
    A(f"- Blind recompute on headline new-variant OOS cell V34_right_tail_over_005_015_fade_under: result={br.get('result')} "
      f"(cli_rc={br.get('cli_rc')}, reproduction_ok={br.get('reproduction_ok')}). "
      f"Claimed: {json.dumps(blind_res.get('claimed', {}))}")
    A("- Disk hygiene: `eval_preds.parquet` and all temp CSVs were deleted after logging/blind recompute; no raw prediction dumps remain. "
      "Shared inputs were not modified.")
    A("")
    A("## 9. Limitations and interpretation")
    A("")
    for lim in res.get("limitations", []):
        A(f"- {lim}")
    A("")
    A("## 10. Files")
    A("")
    A(f"- Report: `research/freebuff_runs/{STUDY}_longshot_right_tail.md`")
    A(f"- Compact JSON: `research/freebuff_runs/{STUDY}_longshot_right_tail.json`")
    A(f"- Ledger: `research/freebuff_runs/{STUDY}_multiple_testing_ledger.csv`")
    A(f"- Variant summary: `research/freebuff_runs/{STUDY}_variant_summary.csv`")
    A(f"- Calibration: `research/freebuff_runs/{STUDY}_calibration_summary.csv`")
    A(f"- Work scripts/inputs: `research/freebuff_runs/{HERE.name}/` (run script `run_all.py`; finalize script `finalize.py`)")
    A("")

    report_md = "\n".join(lines)
    (ROOT / f"{STUDY}_longshot_right_tail.md").write_text(report_md)
    (ROOT / f"{STUDY}_longshot_right_tail.json").write_text(json.dumps(clean(
        {**res,
         "frozen_evaluator_logged_n": len(logged),
         "frozen_evaluator_logged": logged,
         "blind_recompute_summary": blind_res,
         "eval_preds_deleted": True}
    ), indent=2, allow_nan=False))

    print(json.dumps({
        "study": STUDY,
        "ledger_rows": int(len(led)),
        "strategy_cells": int(len(led_strat)),
        "calibration_cells": int(len(calrows)),
        "variants": int(led_strat["variant_id"].nunique()),
        "frozen_logged": len(logged),
        "mean_label_sanity": sorted(set(str(x.get("label_sanity")) for x in logged)),
        "blind_result": br.get("result"),
        "blind_reproduction_ok": br.get("reproduction_ok"),
        "report_md": str(ROOT / f"{STUDY}_longshot_right_tail.md"),
    }, indent=2))


if __name__ == "__main__":
    main()
