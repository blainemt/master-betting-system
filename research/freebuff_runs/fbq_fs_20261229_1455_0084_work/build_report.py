#!/usr/bin/env python3
"""Build versioned public report JSON/MD + copy ledger from compact work outputs."""
import json, os, shutil, datetime
import pandas as pd

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
W = os.path.join(HERE, "fbq_fs_20261229_1455_0084_work")
SID = "FBQ-FS-20261229-1455-0084"
res = json.load(open(os.path.join(W, "results.json")))
cal = json.load(open(os.path.join(W, "calibration.json")))
leak = json.load(open(os.path.join(W, "leakage_check.json")))
cov = json.load(open(os.path.join(W, "coverage_audit.json")))
maker = json.load(open(os.path.join(W, "maker_sim.json")))
ev = json.load(open(os.path.join(W, "evals", "eval_primary.json")))["metrics"]
blind = json.load(open(os.path.join(W, "evals", "blind_result.json")))
led = pd.read_csv(os.path.join(W, "multiple_testing_ledger.csv"))

# copy ledgers to public versioned names (untracked targets verified)
shutil.copyfile(os.path.join(W, "multiple_testing_ledger.csv"),
                os.path.join(HERE, f"{SID}_in_game_live_markets_ledger.csv"))
shutil.copyfile(os.path.join(W, "variant_summary.csv"),
                os.path.join(HERE, f"{SID}_in_game_live_markets_variant_summary.csv"))

cross_sport = {
    "capture_window": "2026-12-09..2026-12-26",
    "capture_state_rows_by_league": {"ncaab": 70251, "nhl": 14606, "nba": 15348, "nfl": 4760},
    "capture_events_by_league": {"ncaab": 594, "nhl": 90, "nba": 109, "nfl": 23},
    "capture_dates_by_league": {"ncaab": 15, "nhl": 15, "nba": 15, "nfl": 10},
    "capture_malformed_lines_skipped": 24,
    "capture_has_price_fields": False,
    "capture_state_fields": "scores/period/clock/status only (no ask/bid)",
    "forward_quote_files_available": "NBA KXNBA SPREAD/TOTAL/ML 5-min candle-grid rows only",
    "non_nba_live_price_test": "FAIL_CLOSED / DATA GAP: no live Kalshi price rows captured for NCAAB/NHL/NFL in derived forward files; no ROI claim possible outside NBA",
}

formal_pool = led[(led.formal == True) & (led.split == "OOS_POOLED")].copy()
diag_pool = led[(led.formal == False) & (led.split == "OOS_POOLED")].copy()
pri_folds = led[(led.variant == "V07_nearmiss_adjacent_NO")].copy()

def fnum(x, nd=4, pct=False):
    if x is None or (isinstance(x, float) and (x != x)):
        return "n/a"
    v = float(x) * (100 if pct else 1)
    return f"{v:.{nd}f}{'%' if pct else ''}"

# JSON report
report = {
    "study_id": SID,
    "title": "In-game live markets: walk-forward test of near-miss / inverse / model-edge live NBA Kalshi variants",
    "family": "in_game_live_markets",
    "focus_sport": "ALL (live NBA real-ask panel only; non-NBA failed closed as state-only data gap)",
    "research_only": True,
    "data_cutoff": "2026-12-26",
    "generated_at_utc": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
    "verdict": "NO EDGE",
    "edge": False,
    "deployable": False,
    "summary": ("No new in-game live-market variant passes the promotion gate. The preregistered primary "
                "V07_nearmiss_adjacent_NO (near-miss rung rank 2-5, buy NO at real Kalshi ask) has pooled OOS "
                "n=23,933 over 111 games/15 ET dates with ROI post-fee -3.71% (game-cluster 95% CI -11.99% to +5.07%, "
                "one-sided p=0.803, BH q=1.0). All 15 formal variants across A/B/C/pooled (60 attempted cells, 56 with n>0) "
                "fail BH/Holm (min BH q=1.0). Frozen clock model is worse than real ask on Brier and log loss; "
                "near-miss ex-post inverse settlement is tautological and not tradable. Maker claims not allowed (no target rows in shadow cache)."),
    "primary_variant": "V07_nearmiss_adjacent_NO",
    "primary_pooled_metrics": res["primary_pooled_metrics"],
    "primary_folds": pri_folds[["split", "n", "games", "dates", "hit_rate", "mean_ask", "roi_pre_fee",
                               "roi_post_fee", "ci_lo", "ci_hi", "p_value"]].to_dict(orient="records"),
    "panel": res["panel"],
    "folds": res["folds"],
    "calibration": cal,
    "leakage_checks": leak,
    "f3_coverage_audit": cov,
    "cross_sport_gap": cross_sport,
    "multiple_testing": {
        "total_ledger_cells": int(len(led)),
        "formal_variants": 15,
        "diagnostic_variants": 3,
        "formal_cells_attempted": 60,
        "formal_cells_with_p": res["ledger_summary"]["formal_cells"],
        "formal_cells_n_zero": int(((led.formal == True) & (led.n == 0)).sum()),
        "min_formal_bh_q": res["ledger_summary"]["min_formal_bh_q"],
        "formal_bh_q_le_005": res["ledger_summary"]["formal_bh_q_le_005"],
        "formal_holm_le_005": res["ledger_summary"]["formal_holm_le_005"],
        "ledger_csv": f"research/freebuff_runs/{SID}_in_game_live_markets_ledger.csv",
    },
    "formal_pooled_results": formal_pool[["variant", "n", "games", "dates", "hit_rate", "mean_ask",
                                          "roi_pre_fee", "roi_post_fee", "ci_lo", "ci_hi", "p_value", "bh_q", "holm_p"]].to_dict(orient="records"),
    "diagnostic_pooled_results": diag_pool[["variant", "n", "games", "dates", "hit_rate", "mean_ask",
                                            "roi_pre_fee", "roi_post_fee", "ci_lo", "ci_hi", "p_value"]].to_dict(orient="records"),
    "near_miss_inverse_diagnostic": res["ex_post_near_miss_diagnostic"],
    "platt_params": res["platt_params"],
    "maker_sim": maker,
    "frozen_evaluator_primary": {k: ev.get(k) for k in ["n", "hit_rate", "brier", "log_loss", "ece_10bin",
        "brier_model", "brier_market", "brier_skill_vs_market", "roi_pre_fee", "roi_post_fee",
        "roi_post_fee_boot95_row", "roi_post_fee_boot95_cluster", "p_value_roi_post_fee_le0",
        "p_value_roi_post_fee_le0_row", "n_clusters", "date_min", "date_max", "label_sanity"]},
    "blind_recompute": {k: blind.get(k) for k in ["result", "reproduction_ok", "promotion_edge",
        "brier_skill_vs_market", "label_sanity", "n_recomputed", "preds_sha256"]},
    "guardrails": {
        "synthetic_zero_vig_ask_used": False,
        "real_kalshi_ask_only": True,
        "et_slate_date_join": True,
        "et_slate_date_mismatch": leak["checks"]["et_slate_date_mismatch"],
        "play_wallclock_after_quote_excluded_rows": leak["checks"]["play_wallclock_after_quote_rows"],
        "play_wallclock_after_quote_excluded_v1_rows": leak["checks"]["play_wallclock_after_quote_v1_rows"],
        "full_f3_coverage_gate": cov.get("full_f3_coverage_gate"),
        "maker_claim_allowed": maker.get("maker_claim_allowed"),
        "compute_plane": "Agent37 Tier 2 run-batch (numpy/pandas/pyarrow, memory 8, ~9s job); local Python lightweight",
        "no_db_opened": True,
        "no_git_commit_push": True,
        "report_paths_untracked_before_write": True,
    },
    "artifacts": {
        "work_dir": "research/freebuff_runs/fbq_fs_20261229_1455_0084_work",
        "preregistration": f"research/freebuff_runs/{SID}_in_game_live_markets_preregistration.json",
        "eval_json": "research/freebuff_runs/fbq_fs_20261229_1455_0084_work/evals/eval_primary.json",
        "blind_result": "research/freebuff_runs/fbq_fs_20261229_1455_0084_work/evals/blind_result.json",
        "results_json": "research/freebuff_runs/fbq_fs_20261229_1455_0084_work/results.json",
        "calibration_json": "research/freebuff_runs/fbq_fs_20261229_1455_0084_work/calibration.json",
        "maker_sim_json": "research/freebuff_runs/fbq_fs_20261229_1455_0084_work/maker_sim.json",
    },
    "limitations": [
        "Live Kalshi quote rows exist only for NBA game SPREAD/TOTAL/ML in derived files through 2026-12-26; NCAAB/NHL/NFL capture is state-only -> focus sport ALL fails closed outside NBA.",
        "Forward quote panel covers 15 ET dates / 111 games (Dec 11-26); early v1 covers 7 ET dates / 33 games (Dec 1-7). Results are short-window.",
        "Capture-state join covers 13 of 15 OOS ET dates (268,688 rows) and is below the 15-date gate; V16-V18 are diagnostics only.",
        "No NBA game-line/spread/total/ML rows exist in shadow_sim.parquet; maker fill adverse-selection cannot be evaluated on target panel; only taker fees are reported.",
        "Frozen clock_emp_v1 model p is miscalibrated vs real ask (pooled Brier 0.1958 vs 0.1558, ECE 5.4%); model-edge variants are mostly negative post-fee.",
    ],
}
jpath = os.path.join(HERE, f"{SID}_in_game_live_markets.json")
json.dump(report, open(jpath, "w"), indent=2, default=str)

# Markdown report
lines = []
lines.append(f"# {SID} - In-game live markets: walk-forward new variants (focus sport ALL)")
lines.append("")
lines.append("**Verdict: NO EDGE / NOT DEPLOYABLE** (research only; data cutoff 2026-12-26; no bets/orders; no DB touched; no git commit/push)")
lines.append("")
lines.append("## 1. Summary")
lines.append("- Hypothesis family: `in_game_live_markets` (32 untested audit rows; no prior best variant). Propose/test new variants walk-forward, and check near-miss lines and their inverse side.")
lines.append("- Real-ask live panel: NBA Kalshi 5-min candle-grid forward rows (SPREAD/TOTAL/ML, both YES/NO sides), 15 ET dates 2026-12-11..2026-12-26, 111 games, 407,542 rows; base-filtered 248,961 rows. Early v1 (2026-12-01..07, 7 ET dates, 33 games, 8,959 rows) is training/calibration only.")
lines.append("- **Primary pre-registered variant `V07_nearmiss_adjacent_NO`**: near-miss rung (`main_line_rank` 2-5 by |mid-0.5|); buy **NO/inverse side** at real ask. Pooled OOS n=23,933, 111 games, 15 dates; hit rate 0.5159 vs mean ask 0.5132; **ROI post-fee -3.71%** (game-cluster 95% CI -11.99% to +5.07%, one-sided p=0.803, BH q=1.0). No edge.")
lines.append("- **Multiplicity**: 18 variants proposed (15 formal, 3 capture-state diagnostics); 72 ledger cells (60 formal attempted, 56 with n>0; V15 had n=0 all splits). All formal cells fail BH (min q=1.0) and Holm (min adjusted p=1.0).")
lines.append("- **Calibration**: frozen `clock_emp_v1` model p is worse than real ask: pooled Brier 0.1958 vs 0.1558 (skill -25.6%), log loss 0.5799 vs 0.4768, ECE(10-bin) 0.0540; model overconfident at high probabilities. Walk-forward Platt slopes b=0.58-0.73 (model) / 0.97-1.13 (ask) did not create a positive post-fee variant.")
lines.append("- **Near-miss + inverse side**: ex-post near-miss loss share 1.79% of settled legs (TOTAL 1.55%, SPREAD 2.01%); conditional inverse hit rate 100% by construction (ex-post ROI +215% all rows), tautological and excluded from formal tests. Live near-miss tradeable variants (NO/YES, below/above 50, inverse) are all negative after taker fees.")
lines.append("- **Guardrails**: no synthetic/zero-vig ask used (all real Kalshi asks); ET slate-date join verified (0 mismatches); F3 Dec-2026 coverage gate PASS; maker claim NOT allowed (shadow cache has zero target NBA game-line rows).")
lines.append("")
lines.append("## 2. Pre-registered walk-forward design")
lines.append("- Base filters: real ask in [0.05, 0.95], ticker spread <= 0.06, non-anticipating state (play_wallclock <= quote timestamp), both sides paired; ET slate dates from `start_utc` -> America/New_York (never UTC `[:10]`).")
lines.append("- Folds (expanding, zero event overlap, strictly chronological):")
for k, v in res["folds"].items():
    tr = {"OOS_A": "train 2026-12-01..07 (v1)", "OOS_B": "train <=2026-12-15", "OOS_C": "train <=2026-12-22"}[k]
    lines.append(f"  - {k}: test rows={v['rows']}, games={v['games']}, dates={v['dates']}; {tr}.")
lines.append("- Ledger: every variant x split counted; formal = V01..V15; diagnostics formal=false = V16..V18 (capture-state join covers 13/15 ET dates, below 15-date gate).")
lines.append("")
lines.append("## 3. Formal walk-forward results (pooled OOS; exact Kalshi taker fees, flat $1 stake)")
lines.append("| Variant | n | Games | Dates | Hit | Mean ask | ROI pre-fee | ROI post-fee | Cluster 95% CI | one-sided p | BH q |")
lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|")
for r in formal_pool.to_dict(orient="records"):
    ci = f"[{fnum(r['ci_lo'],4,True)}, {fnum(r['ci_hi'],4,True)}]" if r['ci_lo'] == r['ci_lo'] else "n/a"
    lines.append(f"| {r['variant']} | {int(r['n'])} | {int(r['games'])} | {int(r['dates'])} | {fnum(r['hit_rate'],4)} | {fnum(r['mean_ask'],4)} | {fnum(r['roi_pre_fee'],4,True)} | {fnum(r['roi_post_fee'],4,True)} | {ci} | {fnum(r['p_value'],4)} | {fnum(r['bh_q'],4)} |")
lines.append("")
lines.append("Primary V07 by fold:")
lines.append("| Split | n | Games | Dates | Hit | Mean ask | ROI post-fee | Cluster 95% CI | p |")
lines.append("|---|---:|---:|---:|---:|---:|---:|---|---:|")
for r in pri_folds.to_dict(orient="records"):
    lines.append(f"| {r['split']} | {int(r['n'])} | {int(r['games'])} | {int(r['dates'])} | {fnum(r['hit_rate'],4)} | {fnum(r['mean_ask'],4)} | {fnum(r['roi_post_fee'],4,True)} | [{fnum(r['ci_lo'],4,True)}, {fnum(r['ci_hi'],4,True)}] | {fnum(r['p_value'],4)} |")
lines.append("")
lines.append("Diagnostic state-join variants (formal=false, not promotion candidates):")
lines.append("| Variant | n | Games | Dates | Hit | Mean ask | ROI post-fee | Cluster 95% CI | p |")
lines.append("|---|---:|---:|---:|---:|---:|---:|---|---:|")
for r in diag_pool.to_dict(orient="records"):
    lines.append(f"| {r['variant']} | {int(r['n'])} | {int(r['games'])} | {int(r['dates'])} | {fnum(r['hit_rate'],4)} | {fnum(r['mean_ask'],4)} | {fnum(r['roi_post_fee'],4,True)} | [{fnum(r['ci_lo'],4,True)}, {fnum(r['ci_hi'],4,True)}] | {fnum(r['p_value'],4)} |")
lines.append("")
lines.append("**Multiplicity**: 60 formal cells attempted (15 variants x A/B/C/pooled), 56 with n>0/p-values; BH q<=0.05 count=0, Holm<=0.05 count=0, min BH q=1.0. V15 `platt_ask_cal_edge03` had n=0 in every split (calibrated ask never exceeded ask by +0.03 at the pre-registered threshold).")
lines.append("")
lines.append("## 4. Calibration (base-filtered OOS rows, both sides)")
lines.append("| Split | Rows | Games | Dates | Hit | Mean ask | Mean model | Brier model | Brier ask | LogLoss model | LogLoss ask | ECE model |")
lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
for k in ["OOS_A", "OOS_B", "OOS_C", "OOS_POOLED"]:
    c = cal[k]
    lines.append(f"| {k} | {c['n']} | {c['games']} | {c['dates']} | {fnum(c['hit_rate'],4)} | {fnum(c['mean_ask'],4)} | {fnum(c['mean_model'],4)} | {fnum(c['brier_model'],4)} | {fnum(c['brier_ask'],4)} | {fnum(c['logloss_model'],4)} | {fnum(c['logloss_ask'],4)} | {fnum(c['ece_10bin_model'],4)} |")
lines.append("")
lines.append("Pooled reliability bins (model p): " + "; ".join(f"{b['bin']} n={b['n']} pred={b['mean_model']:.3f} hit={b['hit_rate']:.3f}" for b in cal["OOS_POOLED"]["calibration_bins_model"]))
lines.append("")
lines.append("## 5. Leakage checks")
lc = leak["checks"]
lines.append(f"- Leakage all_pass = **{leak['all_pass']}**; label sanity 0 mismatches / {lc['label_sanity_rows_checked']} rows; paired y complement mismatches 0; paired model complement max abs err 0.0.")
lines.append(f"- ET slate-date mismatches: {lc['et_slate_date_mismatch']} across {lc['et_slate_dates']} ET dates (UTC->America/New_York).")
lines.append(f"- Future-state rows excluded: `play_wallclock` after quote = {lc['play_wallclock_after_quote_rows']} live rows (+{lc['play_wallclock_after_quote_v1_rows']} v1 rows); capture-state join strict cap_epoch <= quote_epoch with max age {lc['capture_state_max_age_s']:.1f}s.")
lines.append(f"- Fold chronology/overlap: all folds chronological={lc['all_folds_chronological']}, zero event overlap={lc['all_folds_zero_event_overlap']}; has translated_main_fair column={lc['has_translated_main_fair_col']}; ticker spread negative rows={lc['ticker_spread_negative']}.")
lines.append(f"- F3 coverage audit: quote_time_log <=2026-12-26 rows={cov['quote_time_log_le_2026_12_26']['rows']}, legs={cov['quote_time_log_le_2026_12_26']['legs']}, gids={cov['quote_time_log_le_2026_12_26']['gids']}, ET dates={cov['quote_time_log_le_2026_12_26']['et_dates']}; results.jsonl rows={cov['results_jsonl_le_2026_12_26']['n_rows']}, dates={cov['results_jsonl_le_2026_12_26']['unique_settled_dates']}; full_f3_coverage_gate={cov['full_f3_coverage_gate']}.")
lines.append("")
lines.append("## 6. Near-miss lines and inverse side")
exp = res["ex_post_near_miss_diagnostic"]
lines.append(f"- Ex-post near-miss loss share: ALL {exp['all_rows']['near_miss_loss_share']*100:.2f}% (n={exp['all_rows']['rows']}); TOTAL {exp['TOTAL']['near_miss_loss_share']*100:.2f}%; SPREAD {exp['SPREAD']['near_miss_loss_share']*100:.2f}%. Near-miss either direction share: {exp['all_rows']['near_miss_any_share']*100:.2f}%.")
lines.append(f"- Conditional on near-miss loss (post-game selected, not tradable): inverse side hit rate = {exp['all_rows']['inverse_cond_hit_rate']:.3f} (n={exp['all_rows']['inverse_cond_n']}), ex-post inverse ROI post-fee = +{exp['all_rows']['inverse_cond_roi_post_fee']*100:.1f}% (TOTAL +{exp['TOTAL']['inverse_cond_roi_post_fee']*100:.1f}%, SPREAD +{exp['SPREAD']['inverse_cond_roi_post_fee']*100:.1f}%). This is tautological settlement, excluded from formal tests.")
lines.append("- Tradeable near-miss variants: V07 NO ROI post-fee -3.71% (p=0.803), V08 YES -7.51%, V09 below50 YES -9.17%, V10 below50 NO -2.41%, V11 above50 NO -5.21%, V12 above50 YES -5.54%. Model-fade inverse V03 -4.98%. No near-miss/inverse edge after fees.")
lines.append("")
lines.append("## 7. Cross-sport coverage and data gap")
lines.append("- Capture state rows through 2026-12-26 (no price fields): NCAAB 70,251 rows/594 events/15 dates; NHL 14,606/90/15; NBA 15,348/109/15; NFL 4,760/23/10; 24 malformed lines skipped.")
lines.append("- Derived live Kalshi quote rows (real asks) exist only for NBA game SPREAD/TOTAL/ML; non-NBA live-price testing **fails closed** as a data gap. No non-NBA ROI claim is made despite focus sport ALL.")
lines.append("")
lines.append("## 8. Maker adverse-selection check (CoS-064)")
lines.append(f"- Ran `fbq732_work/maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (n={maker['n_rows_total']}; sports {maker['sport_counts']}; NBA series {maker['nba_series_counts']}).")
lines.append(f"- Overlap with target panel tickers: {maker['overlap_rows_with_panel_tickers']}; **maker_claim_allowed = {maker['maker_claim_allowed']}**. No NBA game-line/spread/total/ML rows in shadow cache -> maker ROI/EDGE claims disallowed; only taker-fee results reported. NBA-prop fill diagnostic (not target panel): fill_rate 12.2%, adverse y_fill-y_all +3.58pp, roi_fill_ceil -3.6%.")
lines.append("")
lines.append("## 9. Canonical evaluator and blind recompute")
lines.append(f"- `frozen_evaluator.py` primary OOS: n={ev['n']}, hit={ev['hit_rate']:.4f}, ROI pre-fee {ev['roi_pre_fee']*100:.4f}%, ROI post-fee {ev['roi_post_fee']*100:.2f}%, row-bootstrap 95% CI [{ev['roi_post_fee_boot95_row'][0]*100:.2f}%, {ev['roi_post_fee_boot95_row'][1]*100:.2f}%], game-cluster CI [{ev['roi_post_fee_boot95_cluster'][0]*100:.2f}%, {ev['roi_post_fee_boot95_cluster'][1]*100:.2f}%], p_cluster={ev['p_value_roi_post_fee_le0']:.3f}; Brier model {ev['brier_model']:.4f} vs market {ev['brier_market']:.4f}, skill {ev['brier_skill_vs_market']*100:.1f}%; label_sanity={ev['label_sanity']}.")
lines.append(f"- `blind_recompute.py`: result={blind.get('result')}, reproduction_ok={blind.get('reproduction_ok')}, promotion_edge={blind.get('promotion_edge')}, label_sanity={blind.get('label_sanity')}. Numbers reproduce; promotion blocked by negative Brier skill vs market.")
lines.append("")
lines.append("## 10. Limitations")
for x in report["limitations"]:
    lines.append(f"- {x}")
lines.append("")
lines.append("## 11. Artifacts")
for k, v in report["artifacts"].items():
    lines.append(f"- {k}: `{v}`")
lines.append("- Disk hygiene: raw intermediate prediction dump `primary_preds.csv` and panel parquets removed after frozen_evaluator/blind_recompute; compact eval JSONs, ledger CSVs, scripts, and report remain.")
lines.append("")
md = "\n".join(lines)
mpath = os.path.join(HERE, f"{SID}_in_game_live_markets.md")
open(mpath, "w").write(md + "\n")
print("wrote", jpath, os.path.getsize(jpath))
print("wrote", mpath, os.path.getsize(mpath))
print("formal_pool rows", len(formal_pool), "diag", len(diag_pool))
