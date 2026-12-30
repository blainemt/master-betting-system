#!/usr/bin/env python3
"""FBQ-FS-20261229-0729-0062: build compact root results JSON and ledger copy."""
from __future__ import annotations

import json
import math
import shutil
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

FR = Path("/workspace/master-betting/research/freebuff_runs")
WORK = FR / "fbq_fs_20261229_0729_0062_work"
STUDY = "FBQ-FS-20261229-0729-0062"

res = json.load(open(WORK / "results.json"))
cover = json.load(open(WORK / "coverage_audit.json"))
led = pd.read_csv(WORK / "multiple_testing_ledger.csv")
cal = pd.read_csv(WORK / "calibration_summary.csv")
diag = pd.read_csv(WORK / "near_miss_diagnostics.csv")


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, list):
        return [clean(v) for v in o]
    if isinstance(o, float):
        if math.isnan(o) or math.isinf(o):
            return None
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return o


def recs(df, cols=None, limit=None):
    if cols:
        df = df[[c for c in cols if c in df.columns]]
    if limit:
        df = df.head(limit)
    return clean(json.loads(df.to_json(orient="records", default_handler=str)))


evals, blinds = {}, {}
for mdl in ["glm", "hgb"]:
    d = json.load(open(WORK / "evals" / f"eval_{mdl}.json"))
    m = d["metrics"]
    keys = ["n", "hit_rate", "hit_rate_wilson95", "brier_model", "brier_market",
            "brier_skill_vs_market", "log_loss", "log_loss_market", "ece_10bin",
            "roi_pre_fee", "roi_post_fee", "roi_post_fee_boot95_cluster",
            "p_value_roi_post_fee_le0", "n_clusters", "label_sanity"]
    evals[mdl] = clean({k: m.get(k) for k in keys})
    evals[mdl]["variant_id"] = f"oos_canonical_model_selected_{mdl}"
    evals[mdl]["status_logged"] = "discard"
    evals[mdl]["preds_sha256"] = d.get("log_row", {}).get("preds_sha256")
    b = json.load(open(WORK / "evals" / f"blind_result_{mdl}.json"))
    blinds[mdl] = clean({k: b.get(k) for k in ["result", "reproduction_ok", "promotion_edge",
                                               "brier_skill_vs_market", "n_recomputed",
                                               "split", "preds_sha256"]})
    blinds[mdl]["comparisons_all_match"] = all(c.get("status") == "MATCH" for c in b.get("comparisons", []))
    blinds[mdl]["n_comparisons"] = len(b.get("comparisons", []))

diag_key = diag[diag["split"].isin(["hist_all", "F1_test", "F2_test", "F3_test_main", "F3_test_all_rungs"])]
f3_cal = cal[cal["fold"] == "F3"]
f3_rules = led[(led["variant_type"] == "rule") & (led["fold"] == "F3") & (led["scope"] == "pooled")].sort_values("variant_id")
wf = led[led["variant_type"] == "wf_rule"]
me = led[led["variant_type"] == "model_edge"].sort_values("p_value")
feat = led[led["variant_type"] == "feature"].sort_values("p_value")
pos = led[pd.to_numeric(led["roi_post_fee"], errors="coerce") > 0].sort_values("q_bh_global")

compact = clean({
    "study_id": STUDY,
    "family": "other_research",
    "objective": res["objective"],
    "generated_pt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "verdict": res["verdict"],
    "verdict_reason": res["verdict_reason"],
    "data_cutoff_et": res["data_cutoff_et"],
    "new_variants_proposed_and_tested": {
        "near_miss_rules": "16 prior-game near-miss follow/fade rules (home/away/any/both for totals & spreads) x F1/F2/F3 x pooled/by-league",
        "models": "GLM + HistGradientBoosting walk-forward (F1/F2/F3, total/spread, pooled/by-league)",
        "feature_residuals": "GLM base market+league vs + each prior/rest/line-move feature (F2/F3, total/spread)",
        "model_edge_rules": "F3 final GLM/HGB follow/fade thresholds 2c/5c (total/spread)",
        "walk_forward_gates": "expanding-window F3 prior-date ROI gates (follow if prior ROI>0; inverse after prior ROI<0) for 4 primary near-miss rules",
    },
    "sample": {
        "hist_rows_used": res["hist_summary"]["rows"],
        "hist_by_league_market": res["hist_summary"]["by_league_market"],
        "hist_date_range": res["hist_summary"]["date_range"],
        "f3_analysis_rows": res["f3_panel_coverage"]["rows"],
        "f3_analysis_by_market": res["f3_panel_coverage"]["by_market"],
        "f3_analysis_by_sport_market": res["f3_panel_coverage"]["by_sport_market"],
        "f3_dates": res["f3_panel_coverage"]["dates"],
        "f3_n_dates": res["f3_panel_coverage"]["n_dates"],
        "f3_y_target_settled": res["f3_panel_coverage"]["y_target_settled"],
        "f3_prior_feature_coverage": res["f3_panel_coverage"]["prior_feature_coverage"],
        "f3_spread_book_line_match_le1": res["f3_panel_coverage"]["line_match_book_le1"],
    },
    "fold_sizes": res["fold_sizes"],
    "coverage_audit": {
        "results_total_settled": cover["results_total_settled"],
        "f3_global_gate": cover["f3_global"],
        "f3_game_lines_panel": cover["f3_game_lines_panel"],
        "f3_main_games": cover["f3_main_games"],
    },
    "near_miss_diagnostics": recs(diag_key),
    "hist_near_miss_share_by_league_market": res["hist_summary"]["near_miss_05_share_by_league_market"],
    "multiple_testing": {
        **res["multiple_testing"],
        "ledger_path": "research/freebuff_runs/FBQ-FS-20261229-0729-0062_multiple_testing_ledger.csv",
        "work_ledger_path": "research/freebuff_runs/fbq_fs_20261229_0729_0062_work/multiple_testing_ledger.csv",
        "note": "global BH-FDR/Holm across all finite-p hypothesis tests; diagnostics excluded from multiplicity",
    },
    "calibration_f3": recs(f3_cal),
    "calibration_f2_top": res["calibration_best"][:10],
    "rules_f3_pooled": recs(f3_rules),
    "walk_forward_gate_variants": recs(wf),
    "model_edge_top": recs(me, limit=10),
    "feature_residual_top": recs(feat, limit=8),
    "top_positive_roi_variants": recs(pos, limit=12),
    "frozen_evaluator": evals,
    "blind_recompute": blinds,
    "leakage_checks": res["leakage_checks"],
    "canonical_prediction_dumps": {
        "note": "canonical parquet prediction dumps deleted after frozen_evaluator + blind_recompute per disk hygiene (not an EDGE winner)",
        "sha256": {
            "glm": "c636271c8bf88dd0b7c2162240b9da1414970803dd83a188eb142e3ba2a379a1",
            "hgb": "3fcac12b8d147f6a8db614222ff8b69c50a2292cef70f17216c1fec0ec76c627",
        },
    },
    "artifacts": {
        "report": "research/freebuff_runs/FBQ-FS-20261229-0729-0062_other_research.md",
        "compact_results": "research/freebuff_runs/fbq_fs_20261229_0729_0062_other_research.json",
        "ledger": "research/freebuff_runs/FBQ-FS-20261229-0729-0062_multiple_testing_ledger.csv",
        "work_dir": "research/freebuff_runs/fbq_fs_20261229_0729_0062_work/",
        "compute_script": "research/freebuff_runs/fbq_fs_20261229_0729_0062_other_research_compute.py",
        "prep_check": "research/freebuff_runs/fbq_fs_20261229_0729_0062_prep_check.py",
        "hist_spread_odds_fix": "research/freebuff_runs/fbq_fs_20261229_0729_0062_fix_hist_spread_odds.py",
        "coverage_audit_script": "research/freebuff_runs/fbq_fs_20261229_0729_0062_coverage_audit.py",
        "finalize_script": "research/freebuff_runs/fbq_fs_20261229_0729_0062_finalize.py",
        "work_results": "research/freebuff_runs/fbq_fs_20261229_0729_0062_work/results.json",
        "work_evals": "research/freebuff_runs/fbq_fs_20261229_0729_0062_work/evals/",
        "coverage_audit": "research/freebuff_runs/fbq_fs_20261229_0729_0062_work/coverage_audit.json",
    },
    "limitations": [
        "F3 holdout is 20 ET dates (Dec 3-26 2026), 1,844 settled main game-market rows; by-league cells for NFL/NBA are tiny.",
        "Hist pro spread odds required correction from consensus spreads close_price; NCAAB spread/total odds are mostly standard -110 (little price variation).",
        "F3 spread main rows use favorite-side Kalshi ticker closest to 50c mid (910 rows); line match vs book close within 1.0 for 93%.",
        "Inverse-side conditional ROI on near-miss rows is post-game-selected and mechanically positive; diagnostic only, not tradable.",
        "Rules are taker at real Kalshi asks (F3) / real book odds minus fee-equivalent (hist); no maker claims and no maker adverse-selection simulator required.",
        "No live execution, no CLV/lag features, no lineup/news features beyond prior-game near-miss/rest.",
    ],
})

out_json = FR / "fbq_fs_20261229_0729_0062_other_research.json"
with open(out_json, "w") as fh:
    json.dump(compact, fh, indent=2, allow_nan=False)
shutil.copyfile(WORK / "multiple_testing_ledger.csv", FR / "FBQ-FS-20261229-0729-0062_multiple_testing_ledger.csv")
print("wrote", out_json, out_json.stat().st_size, "bytes; ledger copied")
