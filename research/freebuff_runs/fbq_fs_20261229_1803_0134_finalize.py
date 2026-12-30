#!/usr/bin/env python3
"""FBQ-FS-20261229-1803-0134 finalize: compact JSON, ledger copy, markdown report."""
from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

ROOT = Path("/workspace/master-betting")
FR = ROOT / "research" / "freebuff_runs"
WORK = FR / "fbq_fs_20261229_1803_0134_work"
EV = WORK / "evals"

STUDY = "FBQ-FS-20261229-1803-0134"
JSON_OUT = FR / "fbq_fs_20261229_1803_0134_cross_sport_prop_near_miss.json"
MD_OUT = FR / "FBQ-FS-20261229-1803-0134_cross_sport_prop_near_miss.md"
LEDGER_OUT = FR / "FBQ-FS-20261229-1803-0134_multiple_testing_ledger.csv"


def fmt(x, pct=False, nd=2):
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return "n/a"
    if pct:
        return f"{100.0 * float(x):+.{nd}f}%"
    return f"{float(x):.{nd}f}"


def load_j(path):
    return json.loads(Path(path).read_text())


def main():
    for p in [JSON_OUT, MD_OUT, LEDGER_OUT]:
        if p.exists():
            raise SystemExit(f"NO-OVERWRITE GUARD: target exists: {p}")

    r = load_j(WORK / "results.json")
    cov = load_j(WORK / "inputs" / "coverage_audit.json")
    ev = {k: load_j(EV / f"eval_{k}.json") for k in
          ["canon_r1inv_hgb", "canon_r1inv_glm", "canon_ext_hgb", "canon_ext_glm"]}
    bl = {k: load_j(EV / f"blind_result_eval_{k}.json") for k in
          ["canon_r1inv_hgb", "canon_r1inv_glm", "canon_ext_hgb", "canon_ext_glm"]}
    shutil.copy2(WORK / "multiple_testing_ledger.csv", LEDGER_OUT)

    nm = r["near_miss_diagnostics"]
    f3_block = cov["f3_prop_panel"]
    hist_block = cov["hist_prop_panel"]
    mt = r["multiple_testing"]
    leak = r["leakage_checks"]

    # compact top-level results JSON
    compact = {
        "study_id": STUDY,
        "family": "other_research",
        "focus_sport": "ALL",
        "objective": r["objective"],
        "generated_pt": r["generated_pt"],
        "data_cutoff_et": r["data_cutoff_et"],
        "verdict": "NO EDGE",
        "verdict_reason": (
            "No pregame-observable player-prop near-miss follow/fade rule, GLM/HGB model, "
            "feature residual, model-edge rule or walk-forward gate has positive post-fee ROI "
            "and survives global BH-FDR 5%. Post-game near-miss inverse conditional returns "
            "are selection diagnostics only."),
        "new_variants_proposed_and_tested": r["new_variants_proposed_and_tested"],
        "sample": {
            "hist_main_used": r["sample"]["hist_main_used"],
            "hist_by_sport": r["sample"]["hist_by_sport"],
            "hist_by_sport_market": r["sample"]["hist_by_sport_market"],
            "f3_main_used": r["sample"]["f3_main_used"],
            "f3_all_rungs_used": r["sample"]["f3_all_rungs_used"],
            "f3_by_sport": r["sample"]["f3_by_sport"],
            "f3_main_by_sport_market": r["sample"]["f3_main_by_sport_market"],
            "prior_log": r["sample"]["prior_log"],
            "prior_features": r["sample"]["prior_features"],
        },
        "coverage_audit": cov,
        "fold_checks": r["fold_checks"],
        "near_miss_diagnostics": {
            "splits": nm["splits"],
            "by_sport": nm["by_sport"],
            "by_market": nm["by_market"],
        },
        "rule_summary": {
            "n_rule_cells": r["rule_count"],
            "top_positive_cells": r["rule_top_positive"][:12],
            "wf_rule_records": r["wf_rule_records"],
        },
        "model_summary_f3_main": [m for m in r["model_records"] if m["split"] == "F3_main"],
        "calibration_f3_main_pooled": r["calibration_f3_main"],
        "model_edge_records": r["model_edge_records"],
        "feature_residual_records": r["feature_residual_records"],
        "canonical_oos_slice": r["canonical_oos_slice"],
        "canonical_extended_slice": r["canonical_extended_slice"],
        "frozen_evaluator": {k: v["metrics"] for k, v in ev.items()},
        "frozen_evaluator_log_rows": {k: v.get("log_row") for k, v in ev.items()},
        "blind_recompute": {
            k: {kk: v.get(kk) for kk in
                ["result", "reproduction_ok", "promotion_edge", "n_recomputed",
                 "split", "preds_sha256", "brier_skill_vs_market"]}
            for k, v in bl.items()
        },
        "multiple_testing": mt,
        "leakage_checks": leak,
        "canonical_sha256": (WORK / "canonical_sha256.txt").read_text().strip().splitlines(),
        "artifacts": {
            "report": str(MD_OUT),
            "compact_json": str(JSON_OUT),
            "ledger": str(LEDGER_OUT),
            "work_dir": str(WORK),
            "results_json": str(WORK / "results.json"),
            "calibration": str(WORK / "calibration_summary.csv"),
            "diagnostics": str(WORK / "near_miss_diagnostics.csv"),
            "leakage": str(WORK / "leakage_checks.json"),
            "evals": str(EV),
            "coverage_audit": str(WORK / "inputs" / "coverage_audit.json"),
            "scripts": [
                str(FR / "fbq_fs_20261229_1803_0134_prep.py"),
                str(FR / "fbq_fs_20261229_1803_0134_compute.py"),
                str(FR / "fbq_fs_20261229_1803_0134_finalize.py"),
            ],
            "deleted_prediction_dumps": (
                "oos_canonical_r1inv_rows.parquet and "
                "oos_canonical_extended_inverse_rows.parquet deleted after frozen_evaluator + "
                "blind_recompute per disk hygiene (NOT EDGE winners); sha256 recorded."),
        },
        "limitations": [
            "F3 Dec-2026 holdout has 19 ET dates and 7,524 settled main-line rows (NBA 5,537, NHL 1,987); no NFL F3 prop panel exists, so NFL is historical-only (F1/F2).",
            "F3 prop ladder panel pre-filtered to real Kalshi bids/asks with spread <= 0.05 and asks 0.05-0.95; 56 unmatched rows and 6 outcome mismatches excluded (NHL box name match 98.3%).",
            "Historical panel has real-vig consensus asks (fair != ask; fair_eq_ask=0.0) but no bid/ask spread column, so no spread<=0.05 filter was applied; exact Kalshi taker fee applied as conservative sensitivity.",
            "Historical NHL 2023-24..2025-26 prior game logs come from hist main-line rows (games with a main prop line offered); NBA uses full box_compact/batch19 box scores.",
            "Near-miss inverse conditional returns select rows after the final stat is known; they are diagnostics only, excluded from alpha and multiplicity tests.",
            "No live execution, CLV, lineup/news/injury features, or maker fill simulation (taker-only study; no maker ROI/EDGE claim).",
        ],
    }
    JSON_OUT.write_text(json.dumps(compact, indent=2))

    # ---------------- markdown report ----------------
    lines = []
    A = lines.append
    A(f"# {STUDY} — other_research (ALL sports): cross-sport player-prop near-miss line inversion and inverse-side walk-forward study")
    A("")
    A("**Verdict: NO EDGE / NOT DEPLOYABLE** (`EDGE=false`, `deployable=false`).")
    A(f"**Study:** {STUDY} (family `other_research`; focus sport ALL).")
    A("**Date (PT):** 2026-12-29. **Data cutoff (ET):** 2026-12-26. Research only: no bets/orders, no trading APIs, no SQLite/DB opened, no live model edits, no git commit/push.")
    A("")
    A("**Strongest result first:** across NBA/NFL/NHL player-prop main lines, near-miss rows (`|actual − line| = 0.5`) are common — historical 37.95% overall (NBA 36.87%, NFL 19.77%, NHL 68.21%) and Dec-2026 F3 main 34.18% (NBA 26.73%, NHL 54.96%). By market on hist_all: 3PM 57.96%, SOG 48.97%, AST 45.43%, REC 42.79%, PTS 32.01%, REB 33.06%, rec_yds 4.39%, rush_yds 6.33%; F3 main: 3PM 46.89%, PTS 35.14%, AST 27.57%, REB 26.43%. The inverse side of a near-miss wins by construction, so its post-game conditional lookahead return is large (historical +82.05% post-fee; F3 main +123.47%; F3 all-rungs +155.66%), but that is a **post-game-selected diagnostic, not a tradable edge**. Every pregame-observable variant tested loses after vig and taker fees or is statistically insignificant: **418 hypothesis tests** across 16 near-miss follow/fade rules (x 6 splits x up to 4 sport scopes), GLM/HGB models (P(over) and P(near-miss)), 12 feature residuals, model-edge rules and 4 walk-forward direction gates. **Zero positive-ROI strategy rows survive global BH-FDR 5%** (7 positive-ROI rows; best q = 1.000). The 19 BH-significant rows are model/feature Brier degradations (worse than market/baseline), not positive edges. Canonical OOS `R1_inv` slice (n=27,986): post-fee **ROI −8.40%** (cluster 95% CI [−9.49%, −7.30%], p=1.0), Brier skill vs real ask **−0.29pp HGB / +0.10pp GLM / +0.31pp raw rule**. Extended inverse union (n=51,642): post-fee **ROI −8.77%** (CI [−9.55%, −7.93%]). Frozen evaluator logs all 4 canonical slices as `discard`; blind recompute returns **`REPRO_OK_NO_EDGE`** for all 4 (10/10 numeric claims reproduce, split CLEAN).")
    A("")
    A("## 1. Hypothesis, data, coverage, and validation")
    A("")
    A("- **Question:** for player-prop main lines that barely missed (`|actual − line| = 0.5`), is the inverse side (and its fade) predictable pregame across all sports? New vs prior studies: NFL and NHL props added (NBA re-checked); both inverse and fade directions tested; last-2 / both-last-2 / ±1.5 / short-rest / mean-reversion-vs-momentum / B2B variants; walk-forward folds + models.")
    A(f"- **Historical panel (`hist_alt_panel.parquet`, main rungs):** {r['sample']['hist_main_used']:,} rows, {hist_block['date_min']}..{hist_block['date_max']}; NBA {r['sample']['hist_by_sport']['NBA']:,}, NFL {r['sample']['hist_by_sport']['NFL']:,}, NHL {r['sample']['hist_by_sport']['NHL']:,}. Real-vig consensus prices: fair de-vig vs real asks; `fair_eq_ask_rate = {hist_block['fair_eq_ask_rate']:.4f}` (no zero-vig synthetic-ask rows). `y == (actual > line)` consistency **1.0000**.")
    A(f"- **Dec-2026 F3 real Kalshi prop panel (`f3_alt_panel.parquet`):** {f3_block['rows_all_rungs']:,} all-rungs rows / {f3_block['rows_main']:,} main rows; {f3_block['et_dates']} ET dates {f3_block['date_min']}..{f3_block['date_max']}; {f3_block['games']} games; ET `slate_date` from `game_start_utc` converted to America/New_York (no UTC[:10] slicing). After joining box actuals: {r['sample']['f3_all_rungs_used']:,} all-rungs / {r['sample']['f3_main_used']:,} main used (NBA 5,537 / NHL 1,987 main); excluded {leak['f3_outcome_checks']['unmatched_pid']} unmatched and {leak['f3_outcome_checks']['outcome_mismatch_excluded']} outcome mismatches. Real Kalshi yes/no asks, spread ≤ 0.05, asks 0.05–0.95 (prep filter); `fair_yes != ask_yes`.")
    A(f"- **F3 coverage gate (CoS-064):** quote_time_log Dec 3–26, 2026 filtered in ET: **{cov['quote_time_log']['rows']:,} pregame rows**, **{cov['quote_time_log']['legs']:,} unique legs**, **{cov['quote_time_log']['et_dates']} ET dates**; results.jsonl finalized **{cov['results_jsonl']['dec2026_finalized_le_2026-12-26']:,}** / {cov['results_jsonl']['settled_dates']} dates -> gate 15+ dates / 23k+ legs **{str(cov['multi_date_gate_15dates_23klegs']).upper()}**. Not a single-date slice.")
    A(f"- **Strictly-prior logs/features:** unified player-game log {r['sample']['prior_log']['log_rows']:,} rows / {r['sample']['prior_log']['log_keys']:,} keys from NBA box_compact+batch19, NHL box 2026-27 + hist NHL main rows (overlap agreement **{r['sample']['prior_log']['nhl_hist_box_agree_rate']:.4f}**), NFL hist main rows; prior features use strictly earlier ET date (`searchsorted(left)-1`, **{leak['prior_feature_violations']} violations**; coverage {r['sample']['prior_features']['prior_coverage']:.3f}).")
    A(f"- **Walk-forward folds (strictly chronological, zero train/test game overlap):** F1 train 2023-24 ({r['fold_checks']['F1']['n_train']:,}) -> test 2024-25 ({r['fold_checks']['F1']['test_gids']} games); F2 train 2023-24+2024-25 ({r['fold_checks']['F2']['n_train']:,}) -> test 2025-26; F3 train hist ≤ 2026-10-20 ({r['fold_checks']['F3']['n_train']:,}) -> test Dec-2026 F3 main/all. All `chronological_ok=true`, `gid_overlap=0`.")
    A("- **Validation guardrails:** no synthetic-ask (`translated_main_fair_used=false`, `fs_parlay_legs_used=false`); taker-only, no maker ROI/EDGE claim; real-vig consensus asks (hist) / real Kalshi asks (F3); exact Kalshi taker fee; data ≤ 2026-12-26; no SQLite opened; near-miss inverse diagnostics post-game selected and excluded from multiplicity.")
    A("")
    A("## 2. Near-miss and inverse-side diagnostics (descriptive; post-game selected)")
    A("")
    A("`near_miss_any` = `|actual − line| = 0.5`. Inverse conditional ROI: bet the inverse side of each near-miss loss at its real ask (post-game selected, hit=1 by construction; diagnostic only).")
    A("")
    A("| split | sport | n | near-miss share | over-loss near-miss share | under-loss near-miss share | inverse cond. n | inverse cond. post-fee ROI |")
    A("|---|---|---:|---:|---:|---:|---:|---:|")
    for split in ["hist_all", "hist_2023-24", "hist_2024-25", "hist_2025-26", "hist_oos", "f3_main", "f3_all"]:
        b = nm["splits"][split]
        inv = b.get("inverse_conditional_near_miss") or {}
        A(f"| {split} | ALL | {b.get('n', 0):,} | {100*b.get('near_miss_any_share', 0):.2f}% | {100*(b.get('over_loss_near_miss_share') or 0):.2f}% | {100*(b.get('under_loss_near_miss_share') or 0):.2f}% | {b.get('inverse_conditional_near_miss_n', 0):,} | {fmt(inv.get('roi_post_fee'), pct=True)} |")
    for split in ["hist_all", "hist_oos", "f3_main", "f3_all"]:
        for sp in ["NBA", "NFL", "NHL"]:
            if sp not in nm["by_sport"][split]:
                continue
            b = nm["by_sport"][split][sp]
            inv = b.get("inverse_conditional_near_miss") or {}
            A(f"| {split} | {sp} | {b.get('n', 0):,} | {100*b.get('near_miss_any_share', 0):.2f}% | {100*(b.get('over_loss_near_miss_share') or 0):.2f}% | {100*(b.get('under_loss_near_miss_share') or 0):.2f}% | {b.get('inverse_conditional_near_miss_n', 0):,} | {fmt(inv.get('roi_post_fee'), pct=True)} |")
    A("")
    A("- **Caveat:** inverse conditional numbers select rows after the final stat is known. They are diagnostics only, are excluded from EDGE claims and multiplicity testing, and cannot be traded.")
    A("")
    A("## 3. Pregame-observable near-miss rules (16 rules x 6 splits x sport scopes)")
    A("")
    A("All rules bet the selected side at the real ask, price band 0.10–0.90, flat-$1 exact Kalshi taker fee, cluster bootstrap by game. Rule definitions: `R1_inv` prior game stat = line − 0.5 -> under / + 0.5 -> over; `R1_fade` opposite; `R2_last2_inv/fade` any near-miss in last 2 games; `R3_both_inv/fade` both last 2 games near-miss same side; `R4_far15_inv/fade` prior at line ± 1.5; `R5_shortrest_inv/fade` prior near-miss and rest ≤ 4 days; `R6_meanrevert` prior near-miss against last-5 mean; `R6_momentum` prior near-miss with last-5 mean; `R7_b2b_inv/fade` prior near-miss and back-to-back; `ALWAYS_OVER/UNDER` baselines.")
    A("")
    A("| variant | split | n | hit | mean fair | ROI pre-fee | ROI post-fee | p(ROI<=0) | BH q |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    import pandas as pd
    led = pd.read_csv(WORK / "multiple_testing_ledger.csv")
    for vid in ["R1_inv_hist_oos_ALL", "R1_fade_hist_oos_ALL", "R1_inv_F3_main_ALL",
                "R1_inv_F3_main_NBA", "R1_inv_F3_main_NHL", "R1_fade_F3_main_ALL",
                "R1_inv_F3_all_ALL", "R2_last2_inv_F3_main_ALL", "R3_both_inv_F3_main_ALL",
                "R4_far15_inv_F3_main_ALL"]:
        row = led[led["variant_id"] == vid]
        if len(row) == 0:
            continue
        x = row.iloc[0]
        A(f"| {vid} | {x['split']} | {int(x['n']):,} | {100*float(x['hit_rate']):.2f}% | {100*float(x['mean_fair']):.2f}% | {fmt(x['roi_pre_fee'], pct=True)} | {fmt(x['roi_post_fee'], pct=True)} | {fmt(x['p_value'], nd=3)} | {fmt(x['q_bh_global'], nd=3)} |")
    A("")
    A("Top positive-ROI rule cells (all n ≥ 30, none significant or surviving BH): " + "; ".join(
        f"{x['variant_id']} n={x['n']} +{100*x['roi_post_fee']:.2f}% p={x['p_value']:.2f}" for x in r["rule_top_positive"][:6]) + ".")
    A(f"- **Walk-forward direction gates (4):** direction chosen from hist_oos ROI and applied to F3_main; all negative post-fee ("
      + "; ".join(f"{x['variant_id']} n={x['n']} {100*x['roi_post_fee']:.2f}%" for x in r["wf_rule_records"]) + ").")
    A("")
    A("## 4. Models, calibration, feature residuals, model-edge rules")
    A("")
    A("Features: market fair logit, line, prior-game stat/gap, prior/last-2/both near-miss flags, ±1.5 flags, last3/5/10 means and stds, rest days, B2B, games-in-7d, over-rate at line, line gap vs last-5, sport×market one-hots. F1/F2/F3 pooled + F3 by-sport.")
    A("")
    A("| fold/frame | target | model | n | Brier | baseline | ΔBrier | skill vs base | p(ΔBrier) | ECE |")
    A("|---|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for m in r["model_records"]:
        if m["scope"] == "POOLED" and m["split"] in ["F1", "F2", "F3_main", "F3_all"]:
            mname = "GLM" if "glm" in m["variant_id"] else "HGB"
            tgt = "P(over)" if "side_hit" in m["variant_id"] else "P(near-miss)"
            A(f"| {m['split']} | {tgt} | {mname} | {m['n']:,} | {m['brier']:.5f} | {m['brier_base']:.5f} | {m['dbrier']:+.6f} | {fmt(m['brier_skill_vs_base'], nd=4)} | {fmt(m['p_value'], nd=4)} | {fmt(m['ece_10bin'], nd=4)} |")
    A("")
    A("- **F3 pooled calibration:** market fair ECE 0.0144 / Brier 0.16909 (P(over)), near-miss market×line base ECE 0.0668 / Brier 0.19168. HGB P(over) degrades calibration (ECE 0.0604, Brier skill −4.99pp, p=0.002); GLM P(over) ties market (skill −0.02pp, p=0.97). Near-miss models are worse than the smoothed market×line base (skill −14.0pp GLM / −15.1pp HGB pooled; NHL −60.4pp / −51.2pp).")
    A("- **Feature residuals (36):** best dbrier is −0.000016 (`feat_line_gap5_F1`, p=0.18, q=1.0); no near-miss feature gives a meaningful residual gain. Two feature rows are BH-significant only because they degrade Brier (`feat_rest_days_F1` +0.001653, `feat_over_rate5_F3_main` +0.000005).")
    A("- **Model-edge rules (6, F3_main):** all post-fee ROI negative (GLM follow 2c −1.92%, GLM fade 2c −14.75%, HGB follow 2c −12.38%, HGB fade 2c −3.96%, HGB follow 5c −14.69%, HGB fade 5c −1.83%).")
    A("")
    A("## 5. Frozen evaluator and blind recompute (canonical OOS slices)")
    A("")
    A("Canonical slices: OOS F1 (2024-25) + F2 (2025-26) + F3_main (Dec-2026), real ask as `p_market`, exact taker fee, cluster by game. `p_model` = HGB probability of the chosen side; GLM variant uses `--col p_model=p_model_glm`; raw rule uses fair probability.")
    A("")
    A("| slice | model | n | hit [Wilson 95%] | Brier | Brier market | Brier skill vs market | ECE | ROI pre-fee | ROI post-fee [cluster 95%] | p(ROI<=0) |")
    A("|---|---|---:|---|---:|---:|---:|---:|---:|---|---:|")
    for key, label in [("canon_r1inv_hgb", "R1_inv HGB"), ("canon_r1inv_glm", "R1_inv GLM"),
                       ("canon_ext_hgb", "extended HGB"), ("canon_ext_glm", "extended GLM")]:
        m = ev[key]["metrics"]
        w = m.get("hit_rate_wilson95") or [None, None]
        ci = m.get("roi_post_fee_boot95_cluster") or [None, None]
        A(f"| {label.split()[0]} | {label.split()[1]} | {m['n']:,} | {100*m['hit_rate']:.2f}% [{100*w[0]:.2f}, {100*w[1]:.2f}] | {m['brier']:.5f} | {m['brier_market']:.5f} | {100*m['brier_skill_vs_market']:+.2f}pp | {m['ece_10bin']:.4f} | {fmt(m['roi_pre_fee'], pct=True)} | **{fmt(m['roi_post_fee'], pct=True)}** [{fmt(ci[0], pct=True)}, {fmt(ci[1], pct=True)}] | {fmt(m['p_value_roi_post_fee_le0'], nd=3)} |")
    A("")
    A("Raw-rule canonical metrics (fair probability): R1_inv n=27,986 hit 52.03%, Brier 0.23778 vs market 0.23853 (skill +0.31pp), post-fee ROI −8.40%; extended n=51,642 Brier 0.23752 vs 0.23836 (skill +0.35pp), post-fee ROI −8.77%.")
    A(f"- **Frozen evaluator (`frozen_evaluator/1.0.1`):** all 4 rows logged as `discard` to `experiment_log.jsonl`; label sanity OK; 0 unparseable dates. SHA-256: R1_inv `{(WORK/'canonical_sha256.txt').read_text().splitlines()[0].split()[0]}`, extended `{(WORK/'canonical_sha256.txt').read_text().splitlines()[1].split()[0]}`.")
    A("- **Blind recompute (`blind_recompute.py`):** all 4 **`REPRO_OK_NO_EDGE`**, `reproduction_ok=true`, `promotion_edge=FAIL`, 10/10 numeric claims MATCH, split CLEAN (dates 2024-09-05..2026-12-26).")
    A("- Raw canonical prediction parquet dumps were **deleted after frozen_evaluator and blind_recompute** per disk hygiene (not EDGE winners); hashes recorded in `fbq_fs_20261229_1803_0134_work/canonical_sha256.txt`.")
    A("")
    A("## 6. Multiple testing, calibration, and leakage checks")
    A("")
    A(f"- **Ledger:** `FBQ-FS-20261229-1803-0134_multiple_testing_ledger.csv` ({mt['n_ledger_rows']} rows; {mt['n_hypothesis_tests']} hypothesis tests, {mt['n_diagnostic_rows']} diagnostic rows excluded from multiplicity; {mt['n_insufficient_cells']} insufficient-n cells). Families: " + ", ".join(f"{k}={v['rows']}" for k, v in mt["families"].items()) + ".")
    A(f"- **Global BH-FDR / Holm:** {mt['global_bh_q_le_005']} rows BH q≤0.05, {mt['global_holm_q_le_005']} Holm p≤0.05. All 19 BH-significant rows are model/feature Brier degradations (no positive-ROI strategy row). Positive-ROI rows: {mt['positive_roi_rows']}, BH-significant positive: {mt['positive_roi_rows_bh_sig']}; best positive-ROI q = {fmt(mt['best_positive_roi_q'], nd=3)}.")
    A(f"- **Calibration:** F3 pooled market fair ECE 0.0144 (P(over)), near-miss market×line base ECE 0.0668; GLM P(over) ECE 0.0149, HGB P(over) ECE 0.0604. Canonical OOS calibration: R1_inv HGB ECE 0.0118 slope 1.200; GLM ECE 0.0101 slope 0.895.")
    A(f"- **Leakage / validation:** data ≤ 2026-12-26; ET `slate_date` via America/New_York; folds strictly chronological with 0 gid overlap; prior features strictly earlier date ({leak['prior_feature_violations']} violations); hist y consistency 1.0; F3 outcome mismatches excluded {leak['f3_outcome_checks']['outcome_mismatch_excluded']}; no synthetic ask (`fair_eq_ask_rate={leak['no_synthetic_ask']['hist_fair_eq_ask_rate']}`); taker-only (no maker claim); no SQLite opened.")
    A("")
    A("## 7. Artifacts and reproducibility")
    A("")
    A("All new files are inside `research/freebuff_runs/`:")
    A(f"- Report: `{MD_OUT.name}` (this file)")
    A(f"- Compact results: `{JSON_OUT.name}`")
    A(f"- Ledger: `{LEDGER_OUT.name}`")
    A(f"- Work dir: `fbq_fs_20261229_1803_0134_work/`")
    A("  - `results.json`, `multiple_testing_ledger.csv`, `calibration_summary.csv`, `near_miss_diagnostics.csv`, `leakage_checks.json`, `canonical_sha256.txt`, `agent37_run.log`, `agent37_out/` metadata")
    A("  - `evals/eval_{canon_r1inv,canon_ext}_{hgb,glm}.json`, `evals/blind_claims_*.json`, `evals/blind_result_*.json`")
    A("  - `inputs/` compact input copies + `coverage_audit.json`, `meta.json`")
    A("- Scripts: `fbq_fs_20261229_1803_0134_prep.py`, `fbq_fs_20261229_1803_0134_compute.py`, `fbq_fs_20261229_1803_0134_finalize.py`")
    A("- Commands run:")
    A("  - Prep: `python3 research/freebuff_runs/fbq_fs_20261229_1803_0134_prep.py`")
    A("  - Agent37 compute: `python3 research/agent37_fleet/agent37_runner.py run-batch --script research/freebuff_runs/fbq_fs_20261229_1803_0134_compute.py --input research/freebuff_runs/fbq_fs_20261229_1803_0134_work/inputs --pip numpy --pip pandas --pip scikit-learn --pip pyarrow --memory 8 --type performance --timeout 1800 --output-dir research/freebuff_runs/fbq_fs_20261229_1803_0134_work/agent37_out`")
    A("  - Frozen eval + blind recompute: commands in `fbq_fs_20261229_1803_0134_work/evals/` (canonical parquets deleted after certification; regenerate via compute script if needed)")
    A("  - Finalize: `python3 research/freebuff_runs/fbq_fs_20261229_1803_0134_finalize.py`")
    A("")
    A("## 8. Limitations")
    A("")
    for lim in compact["limitations"]:
        A(f"- {lim}")
    A("")
    A("## 9. Verdict")
    A("")
    A("**NO EDGE / NOT DEPLOYABLE.** Cross-sport player-prop near-miss line inversion and its inverse/fade side show no pregame-observable edge after vig and exact taker fees. All significant multiplicity-adjusted rows are Brier degradations; no positive-ROI strategy cell survives global BH-FDR 5%; canonical OOS slices lose post-fee and do not beat the market Brier; blind recompute confirms reproduction but `REPRO_OK_NO_EDGE` with promotion edge FAIL.")
    MD_OUT.write_text("\n".join(lines) + "\n")
    print("wrote:", JSON_OUT)
    print("wrote:", LEDGER_OUT)
    print("wrote:", MD_OUT)


if __name__ == "__main__":
    main()
