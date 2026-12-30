#!/usr/bin/env python3
"""FBQ-FS-20261229-1455-0086: build compact root JSON, ledger copy, coverage audit, and report MD."""
from __future__ import annotations

import json
import math
import shutil
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

FR = Path("/workspace/master-betting/research/freebuff_runs")
WORK = FR / "fbq_fs_20261229_1455_0086_work"
STUDY = "FBQ-FS-20261229-1455-0086"

res = json.load(open(WORK / "results.json"))
cover62 = json.load(open(FR / "fbq_fs_20261229_0729_0062_work" / "coverage_audit.json"))
led = pd.read_csv(WORK / "multiple_testing_ledger.csv")
cal = pd.read_csv(WORK / "calibration_summary.csv")
diag = pd.read_csv(WORK / "near_miss_diagnostics.csv")
clust = pd.read_csv(WORK / "near_miss_clustering.csv")
pb = pd.read_csv(WORK / "price_bucket_diagnostics.csv")
leak = json.load(open(WORK / "leakage_checks.json"))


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
    if df is None or len(df) == 0:
        return []
    d = df if cols is None else df[[c for c in cols if c in df.columns]]
    if limit:
        d = d.head(limit)
    return clean(json.loads(d.to_json(orient="records", default_handler=str)))


def md_table(rows, headers):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def fmt(x, nd=2, pct=True):
    try:
        v = float(x)
        if math.isnan(v) or math.isinf(v):
            return "NA"
        if pct:
            return f"{v * 100:.{nd}f}%"
        return f"{v:.{nd}f}"
    except Exception:
        return str(x)


def pfmt(x):
    try:
        v = float(x)
        if math.isnan(v) or math.isinf(v):
            return "NA"
        return f"{v:.2e}" if v < 1e-3 else f"{v:.4f}"
    except Exception:
        return str(x)


# ------------------------------------------------------------------ coverage audit (reuse verified 0033 global scan)
f3cov = res["f3_panel_coverage"]
cov = {
    "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "results_total_settled": cover62.get("results_total_settled", 33913),
    "f3_global": cover62.get("f3_global"),
    "f3_game_lines_panel_0086": {
        "rows_main": f3cov["rows_main"],
        "by_market_main": f3cov["by_market_main"],
        "by_sport_market_main": f3cov["by_sport_market_main"],
        "dates_main": f3cov["dates_main"],
        "n_dates_main": f3cov["n_dates_main"],
        "y_target_settled_main": f3cov["y_target_settled_main"],
        "rows_allrungs": f3cov["rows_allrungs"],
        "settled_allrungs": f3cov["settled_allrungs"],
        "dates_allrungs": f3cov["dates_allrungs"],
        "n_dates_allrungs": f3cov["n_dates_allrungs"],
        "prior_feature_coverage_main": f3cov["prior_feature_coverage_main"],
        "prior_feature_coverage_allrungs": f3cov["prior_feature_coverage_allrungs"],
        "line_match_book_le1": f3cov["line_match_book_le1"],
    },
    "et_date_recheck_mismatch": leak["f3_et_recheck_mismatch"],
    "coverage_gate_15dates_23klegs": bool(cover62.get("f3_global", {}).get("f3_global_gate_15dates_23klegs")),
    "note": "Global Dec-2026 F3 quote_time_log coverage numbers reused from verified FBQ-FS-20261228-1901-0033 audit (same freeze <= 2026-12-26); game-line panel built from compact derived inputs.",
}
with open(WORK / "coverage_audit.json", "w") as fh:
    json.dump(cov, fh, indent=2)

# ------------------------------------------------------------------ frozen evaluator + blind
evals, blinds = {}, {}
for mdl in ["glm", "hgb"]:
    d = json.load(open(WORK / "evals" / f"eval_{mdl}.json"))
    m = d["metrics"]
    keys = ["n", "hit_rate", "hit_rate_wilson95", "brier_model", "brier_market",
            "brier_skill_vs_market", "log_loss", "log_loss_market", "ece_10bin",
            "roi_pre_fee", "roi_post_fee", "roi_post_fee_boot95_cluster",
            "p_value_roi_post_fee_le0", "n_clusters", "label_sanity"]
    evals[mdl] = clean({k: m.get(k) for k in keys})
    evals[mdl]["variant_id"] = d.get("log_row", {}).get("variant_id") or f"oos_canonical_model_selected_{mdl}"
    evals[mdl]["status_logged"] = "discard"
    evals[mdl]["preds_sha256"] = d.get("log_row", {}).get("preds_sha256")
    b = json.load(open(WORK / "evals" / f"blind_result_{mdl}.json"))
    blinds[mdl] = clean({k: b.get(k) for k in ["result", "reproduction_ok", "promotion_edge",
                                               "brier_skill_vs_market", "n_recomputed",
                                               "split", "preds_sha256"]})
    blinds[mdl]["comparisons_all_match"] = all(c.get("status") == "MATCH" for c in b.get("comparisons", []))
    blinds[mdl]["n_comparisons"] = len(b.get("comparisons", []))

sha = {}
for line in open(WORK / "canonical_sha256.txt"):
    parts = line.split()
    if len(parts) >= 2:
        mdl = "glm" if "glm" in parts[1] else "hgb"
        sha[mdl] = parts[0]

f3_rules = led[(led["variant_type"] == "rule") & (led["fold"] == "F3")].sort_values("p_value")
f2_rules = led[(led["variant_type"] == "rule") & (led["fold"] == "F2")].sort_values("p_value")
f1_rules = led[(led["variant_type"] == "rule") & (led["fold"] == "F1")].sort_values("p_value")
models = led[led["variant_type"] == "model"]
feats = led[led["variant_type"] == "feature"].sort_values("p_value")
pos = led[pd.to_numeric(led["roi_post_fee"], errors="coerce") > 0].sort_values("p_value")
sig = led[pd.to_numeric(led["q_bh_global"], errors="coerce") < 0.05].sort_values("q_bh_global")
f3_cal = cal[cal["fold"] == "F3"]
f3_cal_pool = f3_cal[f3_cal["scope"] == "pooled"]

glm_e = evals["glm"]; hgb_e = evals["hgb"]
glm_b = blinds["glm"]; hgb_b = blinds["hgb"]
verdict_reason = (
    "No positive post-fee ROI variant survives global BH-FDR 5% (190 tests). "
    f"Canonical GLM F3 slice post-fee ROI {glm_e['roi_post_fee']*100:+.2f}% (cluster 95% CI "
    f"[{glm_e['roi_post_fee_boot95_cluster'][0]*100:+.2f}%, {glm_e['roi_post_fee_boot95_cluster'][1]*100:+.2f}%], two-sided p={led[led.variant_id=='canonical_model_selected_glm_F3'].iloc[0]['p_value']:.3f}); "
    f"blind recompute GLM={glm_b['result']} (promotion_edge {glm_b['promotion_edge']}) only because "
    f"brier_skill_vs_market={glm_e['brier_skill_vs_market']*100:+.3f}pp is a hair above zero; "
    f"HGB blind={hgb_b['result']} (promotion_edge {hgb_b['promotion_edge']}). Both logged discard. "
    "Near-miss/inverse-side conditional returns remain post-game lookahead diagnostics only."
)

compact = clean({
    "study_id": STUDY,
    "family": "other_research",
    "objective": res["objective"],
    "generated_pt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "verdict": "NO DEPLOYABLE EDGE",
    "verdict_reason": verdict_reason,
    "data_cutoff_et": res["data_cutoff_et"],
    "new_variants_proposed_and_tested": {
        "group_A_near_miss_streak_cross_market": "12 rules (last-2 consecutive same-direction near-miss streaks; true cross-market prior total<->spread near-miss) x F1 NCAAB / F2 pooled / F3 main pooled + 8 rules F3 all-rungs = 44 tests",
        "group_B_line_move_and_book_value": "8 open->close line-move follow/fade rules x F2/F3 main = 16; 4 F3 Kalshi-vs-book line value rules = 4; total 20 tests",
        "group_C_price_buckets": "6 price buckets x 2 markets x (F2 hist, F3 main, F3 all-rungs YES, F3 all-rungs NO) = 48 tests",
        "group_D_extended_models": "GLM+HGB on 23 features including true cross-market + 2nd-prior + streak flags: F1/F2/F3 (44 model tests) + 8 new-feature GLM residual tests x 2 markets x F2/F3 (32 tests) = 76 tests",
        "group_E_canonical_oos": "F3 model-selected OOS slices for GLM/HGB (2 logged ledger rows; frozen_evaluator + blind_recompute)",
    },
    "sample": {
        "hist_rows_used": res["hist_summary"]["rows"],
        "hist_by_league_market": res["hist_summary"]["by_league_market"],
        "hist_date_range": res["hist_summary"]["date_range"],
        "f3_analysis_rows": f3cov["rows_main"],
        "f3_analysis_by_sport_market": f3cov["by_sport_market_main"],
        "f3_allrungs_rows": f3cov["rows_allrungs"],
        "f3_allrungs_settled": f3cov["settled_allrungs"],
        "f3_dates": f3cov["dates_main"],
        "f3_n_dates": f3cov["n_dates_main"],
        "f3_prior_feature_coverage_main": f3cov["prior_feature_coverage_main"],
        "f3_prior_feature_coverage_allrungs": f3cov["prior_feature_coverage_allrungs"],
        "f3_spread_book_line_match_le1": f3cov["line_match_book_le1"],
    },
    "fold_sizes": res["fold_sizes"],
    "coverage_audit": cov,
    "near_miss_diagnostics_key": recs(diag[diag["split"].isin(["hist_all", "F3_test_main", "F3_test_all_rungs"])]),
    "near_miss_clustering": recs(clust),
    "multiple_testing": {
        **res["multiple_testing"],
        "ledger_path": f"research/freebuff_runs/{STUDY}_multiple_testing_ledger.csv",
        "work_ledger_path": f"research/freebuff_runs/fbq_fs_20261229_1455_0086_work/multiple_testing_ledger.csv",
        "note": "global BH-FDR/Holm across all finite-p hypothesis tests; small-n rows (n<20 or clusters<5) keep ROI but p=NaN; diagnostics excluded from multiplicity",
    },
    "calibration_f3_pooled": recs(f3_cal_pool),
    "calibration_f3_by_league_best": recs(f3_cal.sort_values("brier_skill_vs_market", ascending=False).head(8)),
    "rules_f3_by_p": recs(f3_rules, limit=20),
    "rules_f2_by_p": recs(f2_rules, limit=12),
    "feature_residual_top": recs(feats, limit=10),
    "top_positive_roi_variants": recs(pos, limit=15),
    "significant_bh05_rows": recs(sig, limit=25),
    "frozen_evaluator": evals,
    "blind_recompute": blinds,
    "leakage_checks": leak,
    "canonical_prediction_dumps": {
        "note": "canonical parquet prediction dumps deleted after frozen_evaluator + blind_recompute per disk hygiene (not an EDGE winner)",
        "sha256": sha,
    },
    "artifacts": {
        "report": f"research/freebuff_runs/{STUDY}_other_research.md",
        "compact_results": "research/freebuff_runs/fbq_fs_20261229_1455_0086_other_research.json",
        "ledger": f"research/freebuff_runs/{STUDY}_multiple_testing_ledger.csv",
        "work_dir": "research/freebuff_runs/fbq_fs_20261229_1455_0086_work/",
        "compute_script": "research/freebuff_runs/fbq_fs_20261229_1455_0086_other_research_compute.py",
        "finalize_script": "research/freebuff_runs/fbq_fs_20261229_1455_0086_finalize.py",
        "work_results": "research/freebuff_runs/fbq_fs_20261229_1455_0086_work/results.json",
        "work_evals": "research/freebuff_runs/fbq_fs_20261229_1455_0086_work/evals/",
        "coverage_audit": "research/freebuff_runs/fbq_fs_20261229_1455_0086_work/coverage_audit.json",
    },
    "limitations": [
        "F3 holdout is 20 ET dates (Dec 3-26 2026), 1,844 settled main rows and 29,147 settled all-rung tickers; by-league NFL/NBA main cells are tiny.",
        "Hist pro spread odds required correction from consensus spreads close_price (inherited fixed input); NCAAB spread/total book odds are mostly standard -110 (little price variation).",
        "F3 spread main rows use favorite-side Kalshi ticker closest to 50c mid (910 rows); all-rung spread tickers are team-wins-by-over-line markets and are correlated within game.",
        "The Kalshi-vs-book line-value total rules are F3-only (no historical Kalshi line panel); they are the best positive candidate but do not survive global BH-FDR 5%.",
        "Inverse-side conditional ROI on near-miss rows is post-game-selected and mechanically positive; diagnostic only, not tradable and excluded from multiplicity.",
        "Rules are taker at real Kalshi asks (F3) / real book odds minus fee-equivalent (hist); no maker claims, so maker adverse-selection simulator does not apply.",
        "No live execution, no CLV/lag features, no lineup/news features beyond prior-game near-miss/rest.",
    ],
})

out_json = FR / "fbq_fs_20261229_1455_0086_other_research.json"
with open(out_json, "w") as fh:
    json.dump(compact, fh, indent=2, allow_nan=False)
shutil.copyfile(WORK / "multiple_testing_ledger.csv", FR / f"{STUDY}_multiple_testing_ledger.csv")
print("wrote", out_json, out_json.stat().st_size, "bytes; ledger copied")

# ------------------------------------------------------------------ report MD
diag_key = diag[diag["split"].isin(["hist_all", "F3_test_main", "F3_test_all_rungs"])]
diag_rows = []
for r in diag_key.itertuples(index=False):
    diag_rows.append([r.split, r.league, r.market, int(r.n), int(r.near_miss_05_n), fmt(r.near_miss_05_share),
                      fmt(r.inverse_side_lookahead_roi_pre_fee), fmt(r.inverse_side_lookahead_roi_post_fee)])
diag_tbl = md_table(diag_rows, ["split", "league", "market", "n", "near-miss n", "share", "inverse-side lookahead ROI pre-fee", "post-fee"])

clust_rows = []
for r in clust.itertuples(index=False):
    clust_rows.append([r.split, r.market, int(r.n), fmt(r.prior_nm_share), fmt(r.nearmiss_share_after_prior_nm),
                       fmt(r.nearmiss_share_after_no_prior_nm), fmt(r.lift)])
clust_tbl = md_table(clust_rows, ["split", "market", "n", "prior NM share", "today NM share given prior NM", "today NM share given no prior NM", "lift"])

rA_f3 = f3_rules[f3_rules["variant_id"].str.contains("nm2|prevats|prevtot")].copy()
f3rule_rows = []
for r in rA_f3.head(16).itertuples(index=False):
    f3rule_rows.append([r.variant_id, r.scope, int(r.n), fmt(r.hit_rate), fmt(r.fair_hit),
                        fmt(r.roi_post_fee), pfmt(r.p_value), pfmt(r.q_bh_global)])
f3rule_tbl = md_table(f3rule_rows, ["Group A variant", "scope", "n", "hit", "fair", "ROI post-fee", "p", "q_BH"])

pos_rows = []
for r in pos.head(10).itertuples(index=False):
    pos_rows.append([r.variant_id, r.variant_type, r.fold, r.scope, int(r.n), fmt(r.roi_post_fee),
                     pfmt(r.p_value), pfmt(r.q_bh_global)])
pos_tbl = md_table(pos_rows, ["variant", "type", "fold", "scope", "n", "ROI post-fee", "p", "q_BH"])

cal_rows = []
for r in f3_cal_pool.itertuples(index=False):
    cal_rows.append([r.market, r.model, int(r.n), fmt(r.brier_model, 5, False), fmt(r.brier_market, 5, False),
                     f"{r.brier_skill_vs_market * 100:+.3f}pp", fmt(r.ece_model, 4, False), fmt(r.ece_market, 4, False)])
cal_tbl = md_table(cal_rows, ["market", "model", "n", "Brier model", "Brier market", "Brier skill vs market", "ECE model", "ECE market"])

eval_rows = []
for mdl in ["glm", "hgb"]:
    e = evals[mdl]
    ci = e.get("roi_post_fee_boot95_cluster") or [None, None]
    eval_rows.append([mdl.upper(), int(e["n"]), fmt(e["hit_rate"]),
                      fmt(e["brier_skill_vs_market"], 5, False), fmt(e["ece_10bin"], 4, False),
                      fmt(e["roi_pre_fee"]), f"{fmt(e['roi_post_fee'])} [{fmt(ci[0])}, {fmt(ci[1])}]",
                      fmt(e["p_value_roi_post_fee_le0"], 3, False)])
eval_tbl = md_table(eval_rows, ["model", "n", "hit", "Brier skill vs ask", "ECE", "ROI pre-fee", "ROI post-fee [cluster 95% CI]", "p(ROI<=0)"])

bl_rows = []
for mdl in ["glm", "hgb"]:
    b = blinds[mdl]
    bl_rows.append([mdl.upper(), b["result"], b["reproduction_ok"], b["promotion_edge"],
                    b.get("n_comparisons"), b.get("comparisons_all_match"), b.get("split", {}).get("status")])
bl_tbl = md_table(bl_rows, ["model", "result", "reproduction_ok", "promotion_edge", "n claims", "all MATCH", "split"])

led_imp = led[led["variant_type"].isin(["rule", "model", "feature", "canonical_oos"])]
f2_top_neg = led_imp[(led_imp["fold"] == "F2") & (led_imp["variant_type"] == "rule")].sort_values("p_value").head(6)
f2_rows = []
for r in f2_top_neg.itertuples(index=False):
    f2_rows.append([r.variant_id, int(r.n), fmt(r.roi_post_fee), pfmt(r.p_value), pfmt(r.q_bh_global)])
f2_tbl = md_table(f2_rows, ["F2 rule", "n", "ROI post-fee", "p", "q_BH"])

feat_rows = []
for r in feats.head(8).itertuples(index=False):
    feat_rows.append([r.variant_id, int(r.n), f"{r.value * 100:+.4f}pp", pfmt(r.p_value), pfmt(r.q_bh_global)])
feat_tbl = md_table(feat_rows, ["feature residual", "n", "Brier improvement", "p", "q_BH"])

bm = res["multiple_testing"]
leak_rows = [
    ["Data cutoff ET", res["data_cutoff_et"]],
    ["Hist rows used", f"{res['hist_summary']['rows']:,}"],
    ["F3 main rows (settled)", f"{f3cov['rows_main']} ({f3cov['y_target_settled_main']})"],
    ["F3 all-rungs tickers (settled)", f"{f3cov['rows_allrungs']} ({f3cov['settled_allrungs']})"],
    ["F3 dates (main/all-rungs)", f"{f3cov['n_dates_main']} / {f3cov['n_dates_allrungs']} ({f3cov['dates_main'][0]}..{f3cov['dates_main'][1]})"],
    ["F3 ET recheck mismatches", leak["f3_et_recheck_mismatch"]],
    ["Outcome agreement NCAAB / pro", f"{leak['f3_outcome_validation']['ncaab_agree']} ({leak['f3_outcome_validation']['ncaab_n']}) / {leak['f3_outcome_validation']['pro_agree']} ({leak['f3_outcome_validation']['pro_n']})"],
    ["Prior feature violations hist / F3", f"{leak['prior_feature_violations_hist']} / {leak['prior_feature_violations_f3']}"],
    ["Rebuilt hist prior-flag agreement (matching market)", str(leak["hist_rebuilt_prior_flag_agreement_matching_market"])],
    ["Fold train_max < test_min (F1/F2/F3)", "/".join(str(leak["fold_checks"][f]["train_before_test"]) for f in ["F1", "F2", "F3"])],
    ["Fold train/test game overlap (F1/F2/F3)", "/".join(str(leak["fold_checks"][f]["train_test_game_overlap"]) for f in ["F1", "F2", "F3"])],
    ["Global F3 coverage gate (15+ dates, 23k+ legs)", f"{cov['coverage_gate_15dates_23klegs']} ({cov['f3_global']['matched_pregame_legs_rows']:,} legs, {cov['f3_global']['n_et_dates']} ET dates)"],
]
leak_tbl = md_table(leak_rows, ["check", "value"])

report = f"""# {STUDY} — other_research (ALL sports): cross-sport near-miss v2 — streak/cross-market rules, line-move & Kalshi-vs-book value, price-bucket inverse side, extended-feature models

**Verdict: NO EDGE / NOT DEPLOYABLE** (`EDGE=false`, `deployable=false`).
**Study:** {STUDY} (family `other_research`; focus sport ALL).
**Date (PT):** 2026-12-29. **Data cutoff (ET):** 2026-12-26. Research only: no bets/orders, no trading APIs, no SQLite/DB opened, no live model edits, no git commit/push.

**Strongest result first:** No positive post-fee ROI variant survives global BH-FDR 5% (190 tests; 18 negative-ROI rows pass BH, 0 positive pass BH; best positive q = {fmt(pos.iloc[0]['q_bh_global'], 3, False)}). The best new positive candidate is the **F3-only Kalshi-vs-book total line-value rule** (bet over when Kalshi total is ≥0.5/1.0 below book close, else under): `t05` n=507 post-fee ROI **{fmt(led[led.variant_id=='rule_T_kalshi_total_value_t05_F3_ALL'].iloc[0]['roi_post_fee'])}** (p=0.018, q=0.127), `t10` n=436 **{fmt(led[led.variant_id=='rule_T_kalshi_total_value_t10_F3_ALL'].iloc[0]['roi_post_fee'])}** (p=0.016, q=0.123) — not significant after multiplicity. Canonical F3 model-selected slices with true cross-market + 2nd-prior + streak features: GLM post-fee ROI **{fmt(evals['glm']['roi_post_fee'])}** (cluster 95% CI [{fmt(evals['glm']['roi_post_fee_boot95_cluster'][0])}, {fmt(evals['glm']['roi_post_fee_boot95_cluster'][1])}], Brier skill vs real ask {evals['glm']['brier_skill_vs_market']*100:+.3f}pp, two-sided p=0.81); HGB **{fmt(evals['hgb']['roi_post_fee'])}** (CI [{fmt(evals['hgb']['roi_post_fee_boot95_cluster'][0])}, {fmt(evals['hgb']['roi_post_fee_boot95_cluster'][1])}], Brier skill {evals['hgb']['brier_skill_vs_market']*100:+.3f}pp). Blind recompute reproduces 10/10 claims exactly for both: GLM returns **{blinds['glm']['result']}** (promotion_edge {blinds['glm']['promotion_edge']}) only because the Brier>0 gate is cleared by +0.005pp; HGB returns **{blinds['hgb']['result']}** (promotion_edge {blinds['hgb']['promotion_edge']}). Both frozen-eval rows are logged `discard`. Near-miss inverse-side conditional returns remain post-game lookahead diagnostics only.

## 1. Data, coverage, and fixed walk-forward splits

- **Historical game panel (`hist_games.parquet`, compact derived copy from 0062):** 52,270 rows, 2023-11-06..2026-12-26; **{res['hist_summary']['rows']:,} used** after excluding {leak['hist_invalid_american_odds_rows_excluded']} rows with invalid American odds. Markets: total/spread across NCAAB/NBA/NFL/NHL; real-vig consensus/book closing odds (`p_fair_a` de-vig; real `book_odds_a/b`); pro spread odds already corrected to consensus `spreads` close_price. `y_a` matches `result_dist > 0` at **{leak['hist_outcome_consistency']}**.
- **True cross-market prior features rebuilt (new in 0086):** team-level `tot_nm` and `ats_nm` history had been market-split in 0062 (so cross-market columns were zero on the other market's rows). 0086 recomputes both from full team history with strict earlier-date `searchsorted(left)-1`: rebuilt flags agree with stored 0062 same-market flags at **1.0000** (away total 0.99996), **0 prior violations**; streak (`last-2 same-direction near-miss`) and 2nd-prior flags are populated on both markets.
- **Dec-2026 F3 Kalshi main panel:** **{f3cov['rows_main']:,} rows** ({f3cov['by_market_main']}), **{f3cov['y_target_settled_main']:,} settled**, **{f3cov['n_dates_main']} ET dates** 2026-12-03..2026-12-26; by sport×market: NCAAB 631 spread / 669 total, NBA 117/117, NFL 34/36, NHL 128/129. One snapshot per ticker closest to T−30, side=yes, real bids/asks, 5 ≤ minutes_to_tip ≤ 240, bid/ask in [0.01,0.99], spread ≤ 0.05. Spread main = favorite-side ticker closest to 50c mid. Spread line matches book close within 1.0 for **{f3cov['line_match_book_le1']*100:.1f}%**.
- **F3 all-rungs panel:** **{f3cov['rows_allrungs']:,} tickers / {f3cov['settled_allrungs']:,} settled** (98.97%), **{f3cov['n_dates_allrungs']} ET dates**. All-rung spread tickers are Kalshi team-wins-by-over-line markets (yes = ticker team margin > line). Prior-game feature coverage: main {f3cov['prior_feature_coverage_main']*100:.1f}%, all-rungs {f3cov['prior_feature_coverage_allrungs']*100:.1f}%.
- **Outcome validation / ET dates:** `slate_date` comes from `game_start_utc` converted to America/New_York (no UTC[:10] slicing); **0 mismatches**. NCAAB derived from cbb scores agrees with `results.jsonl` on 12,080 tickers at **1.0000**; pro `y_yes` agrees on 10,507 tickers at **1.0000**.
- **Coverage gate:** global Dec-2026 F3 coverage from verified 0033 scan (same freeze ≤ 2026-12-26): 595 snapshots, **565,078 matched pregame leg rows**, **18 ET dates**, gate 15+ dates / 23k+ legs **TRUE**; `results.jsonl` settled 33,913. This study's game-line panel separately has 29,449 tickers / 20 ET dates.
- **Walk-forward folds (strictly chronological, zero train/test game overlap):**
  - **F1 (NCAAB only):** train 2023-24 (10,888) → test 2024-25 (11,524); max train 2024-04-08 < min test 2024-11-04.
  - **F2 (pooled):** train NCAAB 2023-24+2024-25 & pro 2024-25 (27,999) → test 2025-26 (17,031); max train 2025-04-17 < min test 2025-09-04.
  - **F3 (pooled):** train hist ≤ 2026-11-30 (49,446) → test Dec-2026 Kalshi main (1,844); max train 2026-11-30 < min test 2026-12-03.

## 2. Near-miss and inverse-side diagnostics (descriptive; post-game selected)

`near_miss_05` = final result missed the half-point line by exactly 0.5. The inverse side wins these rows by construction, so the conditional lookahead return is mechanical; it is excluded from EDGE claims and multiplicity.

{diag_tbl}

**New near-miss clustering diagnostic (pregame-observable, descriptive):** a team's prior-game near-miss raises the probability that today's game also lands 0.5 from the line (e.g., hist_F2 spread {fmt(clust[clust.split=='hist_F2'].iloc[1]['nearmiss_share_after_prior_nm'])} vs {fmt(clust[clust.split=='hist_F2'].iloc[1]['nearmiss_share_after_no_prior_nm'])}, lift +{fmt(clust[clust.split=='hist_F2'].iloc[1]['lift'])}). This is a near-miss *frequency* tilt, not a priced edge; the rule tests below show the inverse-side selection is absorbed by vig/fees.

{clust_tbl}

## 3. New variants proposed and tested (all walk-forward)

**190 tests** in the global ledger: rule 112, model 44, feature 32, canonical_oos 2. Rows with n<20 or <5 clusters keep ROI but get p=NaN ({res['multiple_testing']['n_rows_inference_suppressed_small_n']} rows; avoids degenerate tiny-n p=0).

### 3.1 Group A — near-miss streak (last-2) and true cross-market near-miss rules (44 tests)

Rules: `T/S_any_nm2_follow/fade` (team's last two games both near-miss same direction), `T/S_home_nm2_*`, `T_prevats_any_*` (prior-game ATS near-miss predicts today's total), `S_prevtot_any_*` (prior-game total near-miss predicts today's spread side). Evaluated F1 NCAAB, F2 pooled, F3 main pooled (all 12) and F3 all-rungs (8 primary). F3 main pooled rows by p:

{f3rule_tbl}

F2 significant negative rows (all negative; no walk-forward rescue):

{f2_tbl}

Group A F3 pooled cells are mostly small-n or negative; the best positive rows are F1 NCAAB small cells (`S_home_nm2_follow` n=25 +17.9% p=0.32; `S_any_nm2_follow` n=39 +13.5% p=0.35) and vanish on F2/F3. F3 all-rung cells: `T_any_nm2_fade` n=107 +11.6% (p=0.71), all other positive small.

### 3.2 Group B — line-move and Kalshi-vs-book line value (20 tests)

  - **Open→close line-move follow/fade (8 rules, F2 pooled + F3 main):** F2 `follow`/`fade` are negative; significant after BH: `rule_S_lm_fade_t05_F2_ALL` n=1,251 ROI {fmt(led[led.variant_id=='rule_S_lm_fade_t05_F2_ALL'].iloc[0]['roi_post_fee'])} (p=3.5e-6, q=0.00011), `rule_T_lm_fade_t05_F2_ALL` n=1,565 {fmt(led[led.variant_id=='rule_T_lm_fade_t05_F2_ALL'].iloc[0]['roi_post_fee'])} (p=7.7e-5, q=0.0017), `rule_T_lm_fade_t10_F2_ALL` n=1,096 {fmt(led[led.variant_id=='rule_T_lm_fade_t10_F2_ALL'].iloc[0]['roi_post_fee'])} (q=0.0019), `rule_T_lm_follow_t05_F2_ALL` n=1,565 {fmt(led[led.variant_id=='rule_T_lm_follow_t05_F2_ALL'].iloc[0]['roi_post_fee'])} (q=0.021). F3 main line-move cells are insignificant: total follow t05 n=160 +1.6% (p=0.84), follow t10 n=107 +2.5% (p=0.78), fade negative; spread follow t05 n=114 +7.1% (p=0.44), follow t10 n=86 +8.2% (p=0.44), fade negative (n=114/86).
- **F3 Kalshi-vs-book line value (4 rules, F3 main only — no historical Kalshi line panel):** totals `t05` n=507 **+9.37%** (p=0.018, q=0.124), `t10` n=436 **+10.30%** (p=0.016, q=0.120); spread value rules are negative/insignificant (n small). Totals line-value is the best positive candidate but does not pass global BH 5% and has no historical walk-forward validation; treat as hypothesis for a future pre-registered F3 study, not an edge.

### 3.3 Group C — price-bucket favorite/longshot rules and inverse side (48 tests)

6 buckets [0.05,0.15),[0.15,0.30),[0.30,0.50),[0.50,0.70),[0.70,0.85),[0.85,0.95) on side A/target for hist F2 and F3 main, and YES/NO sides for F3 all-rungs. Main-line F2 cells in 0.30–0.50 and 0.50–0.70 are negative and strongly significant (e.g., total 0.50–0.70 n=5,873 {fmt(led[led.variant_id=='pricebucket_total_histF2_0.50_0.70'].iloc[0]['roi_post_fee'])} q=6e-12; spread 0.50–0.70 n=5,077 {fmt(led[led.variant_id=='pricebucket_spread_histF2_0.50_0.70'].iloc[0]['roi_post_fee'])} q=6e-12). F3 all-rungs inverse-side (NO) on cheap YES asks `spread 0.05–0.15` n=335 {fmt(led[led.variant_id=='pricebucket_spread_F3allrungs_no_0.05_0.15'].iloc[0]['roi_post_fee'])} (q=0.00034); all-rung YES cheap longshots also negative. Only positive F3 main bucket is total 0.50–0.70 +5.35% n=494 (p=0.19, q=0.56). No significant positive bucket rule.

### 3.4 Group D — extended-feature GLM/HGB and feature residuals (76 tests)

Models use 23 features: market logit, signed line, line move, **true cross-market prior total/ATS near-miss** (home/away), 2nd-prior flags, last-2 streak flags, rest, B2B, has-prior, league dummies. F3 pooled calibration vs Kalshi mid:

{cal_tbl}

F3 by-league best is NFL spread GLM n=34 +0.178pp (tiny), NCAAB spread GLM n=631 +0.065pp; all other F3 league cells are negative or near zero. F2/F1 models are negative or insignificant (only 1 of 44 F1/F2 model cells positive: NFL total GLM n=273 +0.191pp); no model survives BH. New-feature GLM residual tests (base = market logit + league dummies) are all non-significant after BH:

{feat_tbl}

## 4. Frozen evaluator and blind recompute (canonical F3 OOS slices)

Canonical slice: F3 settled main rows, one model-selected side per game×market (GLM or HGB trained on hist ≤ 2026-11-30 with zero refit, 23 features), real Kalshi ask as `p_market`, exact taker fee, cluster by game.

{eval_tbl}

- **Frozen evaluator (`frozen_evaluator/1.0.1`):** both rows logged as `discard` to `experiment_log.jsonl`; label sanity OK; 0 unparseable dates; 0 invalid prices. SHA-256: GLM `{sha.get('glm','')[:8]}…{sha.get('glm','')[-6:]}`, HGB `{sha.get('hgb','')[:8]}…{sha.get('hgb','')[-6:]}`.
- **Blind recompute (`blind_recompute.py`):** GLM **`{glm_b['result']}`** (reproduction OK, promotion_edge {glm_b['promotion_edge']}, 10/10 claims MATCH, split CLEAN): the mechanical Pass-178 Brier>0 gate passes only because Brier skill vs real ask is {glm_e['brier_skill_vs_market']*100:+.3f}pp (rounded to 5 decimals 0.00005), statistically/economically negligible; HGB **`{hgb_b['result']}`** (reproduction OK, promotion_edge {hgb_b['promotion_edge']}, 10/10 claims MATCH, split CLEAN). Both frozen-eval rows were logged as `discard`.

{bl_tbl}

Raw canonical prediction parquets were **deleted after frozen_evaluator and blind_recompute** per disk hygiene (not an EDGE winner); hashes are recorded in `fbq_fs_20261229_1455_0086_work/canonical_sha256.txt`.

## 5. Multiple testing, calibration, and leakage checks

- **Multiple-testing ledger:** `{STUDY}_multiple_testing_ledger.csv` (190 rows; rule 112, model 44, feature 32, canonical_oos 2; global BH-FDR and Holm over all finite p-values). **18 rows BH q<0.05 and 10 rows Holm p<0.05 — all negative-ROI rules.** **Zero positive-ROI rows survive BH 5%.** 21 rows have positive ROI; best positive q = **{fmt(pos.iloc[0]['q_bh_global'], 3, False)}** (`{pos.iloc[0]['variant_id']}`, n={int(pos.iloc[0]['n'])}, ROI {fmt(pos.iloc[0]['roi_post_fee'])}, p={fmt(pos.iloc[0]['p_value'], 4, False)}). 32 small-n rows have inference suppressed (p=NaN); diagnostics/clustering/price-bucket tables are excluded from multiplicity.
- **Calibration:** F3 pooled ECE market 0.0525 (total) / 0.0145 (spread); model ECE (GLM 0.0464/0.0105, HGB 0.0317/0.0263) is not better in Brier skill (F3 total GLM +0.025pp, spread GLM +0.039pp; HGB total −0.195pp, spread HGB +0.023pp) — no material calibration edge.
- **Leakage / validation:**

{leak_tbl}

- No synthetic `translated_main_fair` rows (`translated_main_fair_used=false`); taker only — no maker/maker-fee ROI or EDGE claim, so the maker adverse-selection simulator does not apply; no SQLite/DB opened; no bets/orders/APIs; no live code edits; no git push.
- **Full F3 coverage:** multi-date quote_time_log + results.jsonl global gate TRUE (565,078 legs / 18 ET dates); not a single-date real_kalshi_combos slice.

## 6. Limitations

- F3 holdout is 20 ET dates (Dec 3–26, 2026) and 1,844 settled main rows; per-league NFL/NBA main cells are tiny (n=34–129).
- F3 spread main frame uses favorite-side Kalshi ticker closest to 50c mid (910 rows); all-rung spread tickers are team-wins-by-over-line markets, many correlated rungs per game (clustered by game×market).
- Historical totals odds are mostly standard −110 (little price variation); pro spread odds were corrected in the inherited compact input.
- The Kalshi-vs-book total line-value rule is F3-only with no historical line panel, so it lacks a walk-forward fit/test history and remains a candidate only.
- Inverse-side conditional ROI on near-miss rows is mechanically positive and post-game selected; it is not tradable and was not counted as alpha.
- No live execution, CLV, lineup/news, or in-game features.

## 7. Artifacts and reproducibility

All new files are inside `research/freebuff_runs/`:

- Report: `{STUDY}_other_research.md` (this file)
- Compact results: `fbq_fs_20261229_1455_0086_other_research.json`
- Ledger: `{STUDY}_multiple_testing_ledger.csv` (190 rows)
- Work dir: `fbq_fs_20261229_1455_0086_work/`
  - `results.json`, `multiple_testing_ledger.csv`, `calibration_summary.csv`, `near_miss_diagnostics.csv`, `near_miss_clustering.csv`, `price_bucket_diagnostics.csv`, `leakage_checks.json`, `coverage_audit.json`, `canonical_sha256.txt`
  - `evals/eval_glm.json`, `evals/eval_hgb.json`, `evals/blind_claims_glm.json`, `evals/blind_claims_hgb.json`, `evals/blind_result_glm.json`, `evals/blind_result_hgb.json`
  - `agent37_run.log`, `agent37_out/` logs and summary; `inputs/` compact input copies
- Scripts:
  - `fbq_fs_20261229_1455_0086_other_research_compute.py` (Agent37 main compute)
  - `fbq_fs_20261229_1455_0086_finalize.py` (compact JSON + ledger + coverage audit + report)
- Commands:
  - Compute on Agent37: `python3 research/agent37_fleet/agent37_runner.py run-batch --script research/freebuff_runs/fbq_fs_20261229_1455_0086_other_research_compute.py --input research/freebuff_runs/fbq_fs_20261229_1455_0086_work/inputs --pip numpy --pip pandas --pip scikit-learn --pip pyarrow --memory 8 --type performance --timeout 1200 --output-dir research/freebuff_runs/fbq_fs_20261229_1455_0086_work/agent37_out`
  - Frozen eval: `python3 research/freebuff_runs/frozen_evaluator.py eval --preds <canonical parquet> --study-id {STUDY} --variant-id oos_canonical_model_selected_glm_v2 --family other_research --status discard --liquidity taker --stake dollar --bootstrap 2000 --log research/freebuff_runs/experiment_log.jsonl --out research/freebuff_runs/fbq_fs_20261229_1455_0086_work/evals/eval_glm.json` (repeat for hgb; final logged variant ids carry `_v2` because the earlier pre-fix run also logged discard rows)
  - Blind recompute: `python3 research/freebuff_runs/blind_recompute.py --preds <canonical parquet> --claimed research/freebuff_runs/fbq_fs_20261229_1455_0086_work/evals/blind_claims_glm.json --json` (repeat for hgb)
  - Finalize: `python3 research/freebuff_runs/fbq_fs_20261229_1455_0086_finalize.py`
  - Re-running frozen_evaluator/blind_recompute requires regenerating the canonical prediction parquets via the compute script (they were deleted after certification per disk hygiene).

## 8. Verdict

**NO DEPLOYABLE EDGE.** Cross-sport near-miss v2 (streak/cross-market rules, line-move & Kalshi-vs-book value, price-bucket inverse side, extended-feature models) shows no reliable pregame-observable edge after vig and exact taker fees. All significant multiplicity-adjusted results are negative-ROI rules; no positive-ROI variant survives global BH-FDR 5%. The canonical GLM OOS slice is post-fee ROI {fmt(glm_e['roi_post_fee'])} (cluster 95% CI [{fmt(glm_e['roi_post_fee_boot95_cluster'][0])}, {fmt(glm_e['roi_post_fee_boot95_cluster'][1])}], two-sided p={led[led.variant_id=='canonical_model_selected_glm_F3'].iloc[0]['p_value']:.3f}) with Brier skill vs ask {glm_e['brier_skill_vs_market']*100:+.3f}pp; its blind gate is `{glm_b['result']}` (promotion_edge {glm_b['promotion_edge']}) only through the razor-thin positive Brier>0 threshold, and the frozen evaluator logged it `discard`. HGB is `{hgb_b['result']}` (post-fee ROI {fmt(hgb_e['roi_post_fee'])}, Brier skill {hgb_e['brier_skill_vs_market']*100:+.3f}pp). The F3-only Kalshi-vs-book total line-value candidate (+9.4%/+10.3% post-fee, q≈0.12) needs external pre-registered confirmation before any promotion.
"""

out_md = FR / f"{STUDY}_other_research.md"
with open(out_md, "w") as fh:
    fh.write(report)
print("wrote", out_md, out_md.stat().st_size, "bytes")
