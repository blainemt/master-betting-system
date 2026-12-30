#!/usr/bin/env python3
"""Build versioned public report JSON/MD + copy ledger from compact work outputs."""
import json, os, shutil, datetime
import pandas as pd

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
W = os.path.join(HERE, "fbq_fs_20261229_1803_0132_work")
SID = "FBQ-FS-20261229-1803-0132"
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
pri_folds = led[(led.variant == "V01_mom_fade_drop08")].copy()

def fnum(x, nd=4, pct=False):
    if x is None or (isinstance(x, float) and (x != x)):
        return "n/a"
    v = float(x) * (100 if pct else 1)
    return f"{v:.{nd}f}{'%' if pct else ''}"

pri = res["primary_pooled_metrics"]
report = {
    "study_id": SID,
    "title": "In-game live markets: walk-forward test of live price-overreaction, near-miss half/inverse, favorite-band and Q4-close live NBA Kalshi variants",
    "family": "in_game_live_markets",
    "focus_sport": "ALL (live NBA real-ask panel only; non-NBA failed closed as state-only data gap)",
    "research_only": True,
    "data_cutoff": "2026-12-26",
    "generated_at_utc": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
    "verdict": "NO EDGE",
    "edge": False,
    "deployable": False,
    "summary": (
        "No new in-game live-market variant passes the promotion gate. The preregistered primary "
        "V01_mom_fade_drop08 (buy the side whose live mid fell >= 0.08 over the prior 5-min quote) "
        f"has pooled OOS n={pri['n']} over {pri['games']} games/15 ET dates with hit {pri['hit_rate']:.4f} vs mean ask {pri['mean_ask']:.4f}, "
        f"ROI post-fee {pri['roi_post_fee']*100:.2f}% (game-cluster 95% CI {pri['ci_lo']*100:.2f}% to {pri['ci_hi']*100:.2f}%, "
        f"one-sided p={pri['p_value']:.3f}, BH q=1.0). All 14 formal variants across A/B/C/pooled (56 formal cells) fail BH/Holm (min BH q=1.0). "
        "The only positive post-fee pooled cell, V13_q4_close_total_NO (+2.25%, n=664), is 14 dates (<15-date gate), CI spans zero and p=0.379. "
        "Frozen clock model remains worse than real ask on Brier and log loss; near-miss ex-post inverse is tautological. "
        "Maker claims not allowed (no target rows in shadow cache)."),
    "primary_variant": "V01_mom_fade_drop08",
    "primary_pooled_metrics": pri,
    "primary_folds": pri_folds[["split", "n", "games", "dates", "hit_rate", "mean_ask", "roi_pre_fee",
                                "roi_post_fee", "ci_lo", "ci_hi", "p_value"]].to_dict(orient="records"),
    "panel": res["panel"],
    "folds": res["folds"],
    "calibration": cal,
    "leakage_checks": leak,
    "f3_coverage_audit": cov,
    "cross_sport_gap": cross_sport,
    "multiple_testing": {
        "total_ledger_cells": res["ledger_summary"]["total_cells"],
        "formal_variants": 14,
        "diagnostic_variants": 4,
        "formal_cells_attempted": res["ledger_summary"]["formal_cells"],
        "formal_cells_with_p": int(((led.formal == True) & led.p_value.notna()).sum()),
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
        "lag_causality_nonpositive_rows": leak["checks"].get("lag_gap_nonpositive_rows"),
        "lag_prev_after_current_rows": leak["checks"].get("lag_prev_after_current_rows"),
        "full_f3_coverage_gate": cov.get("full_f3_coverage_gate"),
        "maker_claim_allowed": maker.get("maker_claim_allowed"),
        "compute_plane": "Agent37 Tier 2 run-batch (numpy/pandas/pyarrow, memory 8, ~12s job); local Python lightweight",
        "no_db_opened": True,
        "no_git_commit_push": True,
        "report_paths_untracked_before_write": True,
    },
    "artifacts": {
        "work_dir": "research/freebuff_runs/fbq_fs_20261229_1803_0132_work",
        "preregistration": f"research/freebuff_runs/{SID}_in_game_live_markets_preregistration.json",
        "eval_json": "research/freebuff_runs/fbq_fs_20261229_1803_0132_work/evals/eval_primary.json",
        "blind_result": "research/freebuff_runs/fbq_fs_20261229_1803_0132_work/evals/blind_result.json",
        "results_json": "research/freebuff_runs/fbq_fs_20261229_1803_0132_work/results.json",
        "calibration_json": "research/freebuff_runs/fbq_fs_20261229_1803_0132_work/calibration.json",
        "maker_sim_json": "research/freebuff_runs/fbq_fs_20261229_1803_0132_work/maker_sim.json",
    },
    "limitations": [
        "Live Kalshi quote rows exist only for NBA game SPREAD/TOTAL/ML in derived files through 2026-12-26; NCAAB/NHL/NFL capture is state-only -> focus sport ALL fails closed outside NBA.",
        "Forward quote panel covers 15 ET dates / 111 games (Dec 11-26); early v1 covers 7 ET dates / 33 games. Results are short-window.",
        "Capture-state join covers 13 of 15 OOS ET dates (268,688 rows) and is below the 15-date gate; D01-D04 are diagnostics only.",
        "No NBA game-line/spread/total/ML rows exist in shadow_sim.parquet; maker fill adverse-selection cannot be evaluated on target panel; only taker fees are reported.",
        "Frozen clock_emp_v1 model p is miscalibrated vs real ask (pooled Brier 0.1958 vs 0.1558, ECE 5.4%); primary rule's evaluator p_model uses this frozen model p (rule selection itself uses only causal quote changes).",
        "V13_q4_close_total_NO has n=664 and only 14 ET dates, below the 15-date gate.",
    ],
}
with open(os.path.join(HERE, f"{SID}_in_game_live_markets.json"), "w") as fh:
    json.dump(report, fh, indent=2, default=str)

# Markdown report
L = []
L.append(f"# {SID} - In-game live markets: walk-forward new variants (focus sport ALL)")
L.append("")
L.append("**Verdict: NO EDGE / NOT DEPLOYABLE** (research only; data cutoff 2026-12-26; no bets/orders; no DB touched; no git commit/push)")
L.append("")
L.append("## 1. Summary")
L.append(f"- Hypothesis family: `in_game_live_markets` (32 untested audit rows; prior study FBQ-FS-20261229-1455-0084 had no edge). This study proposes and tests new live variants walk-forward and checks near-miss lines plus their inverse side.")
L.append(f"- Real-ask live panel: NBA Kalshi 5-min candle-grid forward rows (SPREAD/TOTAL/ML, both YES/NO sides), 15 ET dates 2026-12-11..2026-12-26, {res['panel']['live_games']} games, {res['panel']['live_rows']:,} rows; base-filtered {res['panel']['live_base_rows']:,} rows; causal 5-min lag available on {res['panel']['lag_5m_rows_base']:,} base rows. Early v1 (2026-12-01..07, 7 ET dates, 33 games, 8,959 rows) is training/calibration only.")
L.append(f"- **Primary pre-registered variant `V01_mom_fade_drop08`**: buy the side whose live mid fell >= 0.08 over the previous 5-min quote (live overreaction fade). Pooled OOS n={pri['n']:,}, {pri['games']} games, 15 dates; hit rate {pri['hit_rate']:.4f} vs mean ask {pri['mean_ask']:.4f}; **ROI post-fee {pri['roi_post_fee']*100:.2f}%** (game-cluster 95% CI {pri['ci_lo']*100:.2f}% to {pri['ci_hi']*100:.2f}%, one-sided p={pri['p_value']:.3f}, BH q=1.0). No edge; in fact strongly negative after fees.")
L.append(f"- **Multiplicity**: 18 variants proposed (14 formal, 4 capture-state diagnostics); 72 ledger cells (56 formal cells attempted, 56 with n>0). All formal cells fail BH (min q=1.0) and Holm (min adjusted p=1.0).")
L.append(f"- **Calibration**: frozen `clock_emp_v1` model p is worse than real ask: pooled Brier {cal['OOS_POOLED']['brier_model']:.4f} vs {cal['OOS_POOLED']['brier_ask']:.4f}, log loss {cal['OOS_POOLED']['logloss_model']:.4f} vs {cal['OOS_POOLED']['logloss_ask']:.4f}, ECE(10-bin) {cal['OOS_POOLED']['ece_10bin_model']:.4f}.")
L.append("- **Near-miss + inverse side**: near-miss rung rank 2-5 NO/YES variants (late and early split) and main-line near-50 sides are all negative after taker fees. Ex-post near-miss loss share 1.79% of settled legs (TOTAL 1.55%, SPREAD 2.01%); conditional inverse hit rate 100% by construction (ex-post ROI +215% all rows), tautological and excluded from formal tests.")
L.append("- **Guardrails**: no synthetic/zero-vig ask used (all real Kalshi asks); ET slate-date join verified (0 mismatches); F3 Dec-2026 coverage gate PASS; causal lag checks pass (min gap 300s, 0 nonpositive, 0 prev after current); maker claim NOT allowed (shadow cache has zero target NBA game-line rows).")
L.append("")
L.append("## 2. Pre-registered walk-forward design")
L.append("- Base filters: real ask in [0.05, 0.95], ticker spread <= 0.06, non-anticipating state (play_wallclock <= quote timestamp), both sides paired; ET slate dates from `start_utc` -> America/New_York (never UTC `[:10]`).")
L.append("- Causal lag rule: previous quote of the same ticker strictly earlier (lag gap 300s; accepted 60-900s); side probability change = side_mid_t - side_mid_prev, where side_mid = ticker_mid for YES and 1 - ticker_mid for NO.")
L.append("- Folds (expanding, zero event overlap, strictly chronological):")
for k, v in res["folds"].items():
    L.append(f"  - {k}: test rows={v['rows']}, games={v['games']}, dates={v['dates']}.")
L.append("- Ledger: every variant x split counted; formal = V01..V14; diagnostics formal=false = D01..D04 (capture-state join covers 13/15 ET dates, below 15-date gate).")
L.append("")
L.append("## 3. Formal walk-forward results (pooled OOS; exact Kalshi taker fees, flat $1 stake)")
L.append("| Variant | n | Games | Dates | Hit | Mean ask | ROI pre-fee | ROI post-fee | Cluster 95% CI | one-sided p | BH q |")
L.append("|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|")
for _, r in formal_pool.iterrows():
    L.append(f"| {r['variant']} | {int(r['n'])} | {int(r['games'])} | {int(r['dates'])} | {fnum(r['hit_rate'])} | {fnum(r['mean_ask'])} | {fnum(r['roi_pre_fee'],2,True)} | {fnum(r['roi_post_fee'],2,True)} | [{fnum(r['ci_lo'],2,True)}, {fnum(r['ci_hi'],2,True)}] | {fnum(r['p_value'])} | {fnum(r['bh_q'])} |")
L.append("")
L.append("Primary V01_mom_fade_drop08 by fold:")
L.append("| Split | n | Games | Dates | Hit | Mean ask | ROI post-fee | Cluster 95% CI | p |")
L.append("|---|---:|---:|---:|---:|---:|---:|---|---:|")
for _, r in pri_folds.iterrows():
    L.append(f"| {r['split']} | {int(r['n'])} | {int(r['games'])} | {int(r['dates'])} | {fnum(r['hit_rate'])} | {fnum(r['mean_ask'])} | {fnum(r['roi_post_fee'],2,True)} | [{fnum(r['ci_lo'],2,True)}, {fnum(r['ci_hi'],2,True)}] | {fnum(r['p_value'])} |")
L.append("")
L.append("Diagnostic state-join variants (formal=false, not promotion candidates):")
L.append("| Variant | n | Games | Dates | Hit | Mean ask | ROI post-fee | Cluster 95% CI | p |")
L.append("|---|---:|---:|---:|---:|---:|---:|---|---:|")
for _, r in diag_pool.iterrows():
    L.append(f"| {r['variant']} | {int(r['n'])} | {int(r['games'])} | {int(r['dates'])} | {fnum(r['hit_rate'])} | {fnum(r['mean_ask'])} | {fnum(r['roi_post_fee'],2,True)} | [{fnum(r['ci_lo'],2,True)}, {fnum(r['ci_hi'],2,True)}] | {fnum(r['p_value'])} |")
L.append("")
L.append(f"**Multiplicity**: 56 formal cells attempted (14 variants x A/B/C/pooled), 56 with p-values; BH q<=0.05 count=0, Holm<=0.05 count=0, min BH q=1.0.")
L.append("")
L.append("## 4. Calibration (base-filtered OOS rows, both sides)")
L.append("| Split | Rows | Games | Dates | Hit | Mean ask | Mean model | Brier model | Brier ask | LogLoss model | LogLoss ask | ECE model |")
L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
for k in ["OOS_A", "OOS_B", "OOS_C", "OOS_POOLED"]:
    c = cal[k]
    L.append(f"| {k} | {c['n']} | {c['games']} | {c['dates']} | {c['hit_rate']:.4f} | {c['mean_ask']:.4f} | {c['mean_model']:.4f} | {c['brier_model']:.4f} | {c['brier_ask']:.4f} | {c['logloss_model']:.4f} | {c['logloss_ask']:.4f} | {c['ece_10bin_model']:.4f} |")
L.append("")
L.append("## 5. Leakage checks")
L.append(f"- Leakage all_pass = **{leak['all_pass']}**; label sanity 0 mismatches / {leak['checks']['label_sanity_rows_checked']} rows; paired y complement mismatches 0; paired model complement max abs err 0.0.")
L.append(f"- ET slate-date mismatches: {leak['checks']['et_slate_date_mismatch']} across {leak['checks']['et_slate_dates']} ET dates (UTC->America/New_York).")
L.append(f"- Future-state rows excluded: play_wallclock after quote = {leak['checks']['play_wallclock_after_quote_rows']} live rows (+{leak['checks']['play_wallclock_after_quote_v1_rows']} v1 rows).")
L.append(f"- Causal lag checks: lag_gap_min_s={leak['checks']['lag_gap_min_s']}, lag_gap_max_5m_valid_s={leak['checks']['lag_gap_max_5m_valid_s']}, nonpositive={leak['checks']['lag_gap_nonpositive_rows']}, prev_after_current={leak['checks']['lag_prev_after_current_rows']}, 5m_nonnull_rows={leak['checks']['lag_5m_nonnull_rows']}.")
L.append(f"- Fold chronology/overlap: all folds chronological=True, zero event overlap=True; has translated_main_fair column=False; ticker spread negative rows=0.")
L.append(f"- F3 coverage audit: quote_time_log <=2026-12-26 rows={cov['quote_time_log_le_2026_12_26']['rows']:,}, legs={cov['quote_time_log_le_2026_12_26']['legs']:,}, gids={cov['quote_time_log_le_2026_12_26']['gids']:,}, ET dates={cov['quote_time_log_le_2026_12_26']['et_dates']}; results.jsonl rows={cov['results_jsonl_all_rows']:,}, dates={cov['results_jsonl_le_2026_12_26']['unique_settled_dates']}; full_f3_coverage_gate={cov['full_f3_coverage_gate']}.")
L.append("")
L.append("## 6. Near-miss lines and inverse side")
L.append("- Ex-post near-miss loss share: ALL 1.79% (n=398038); TOTAL 1.55%; SPREAD 2.01%. Near-miss either direction share: 3.58%.")
L.append("- Conditional on near-miss loss (post-game selected, not tradable): inverse side hit rate = 1.000 (n=7134), ex-post inverse ROI post-fee = +215.2% (TOTAL +243.7%, SPREAD +195.6%). This is tautological settlement, excluded from formal tests.")
L.append("- Tradeable near-miss variants: late-half NO/YES and early-half NO/YES (rank 2-5) and main-line below/above-50 sides are all negative after taker fees (best post-fee V09 -2.04%, p=0.684). No near-miss/inverse edge after fees.")
L.append("")
L.append("## 7. Cross-sport coverage and data gap")
L.append("- Capture state rows through 2026-12-26 (no price fields): NCAAB 70,251 rows/594 events/15 dates; NHL 14,606/90/15; NBA 15,348/109/15; NFL 4,760/23/10; 24 malformed lines skipped.")
L.append("- Derived live Kalshi quote rows (real asks) exist only for NBA game SPREAD/TOTAL/ML; non-NBA live-price testing **fails closed** as a data gap. No non-NBA ROI claim is made despite focus sport ALL.")
L.append("")
L.append("## 8. Maker adverse-selection check (CoS-064)")
L.append("- Ran `fbq732_work/maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (n=9989; sports {'NBA': 5536, 'NCAAB': 3889, 'NHL': 564}).")
L.append(f"- Overlap with target panel tickers: {maker['overlap_rows_with_panel_tickers']}; **maker_claim_allowed = {maker['maker_claim_allowed']}**. No NBA game-line/spread/total/ML rows in shadow cache -> maker ROI/EDGE claims disallowed; only taker-fee results reported. NBA-prop fill diagnostic (not target panel): fill_rate 12.2%, adverse y_fill-y_all +3.58pp, roi_fill_ceil -3.6%.")
L.append("")
L.append("## 9. Canonical evaluator and blind recompute")
L.append(f"- `frozen_evaluator.py` primary OOS: n={ev['n']}, hit={ev['hit_rate']:.4f}, ROI pre-fee {ev['roi_pre_fee']*100:.4f}%, ROI post-fee {ev['roi_post_fee']*100:.2f}%, row-bootstrap 95% CI [{ev['roi_post_fee_boot95_row'][0]*100:.2f}%, {ev['roi_post_fee_boot95_row'][1]*100:.2f}%], game-cluster CI [{ev['roi_post_fee_boot95_cluster'][0]*100:.2f}%, {ev['roi_post_fee_boot95_cluster'][1]*100:.2f}%], p_cluster={ev['p_value_roi_post_fee_le0']:.3f}; Brier model {ev['brier_model']:.4f} vs market {ev['brier_market']:.4f}, skill {ev['brier_skill_vs_market']*100:.1f}%; label_sanity={ev['label_sanity']}.")
L.append(f"- `blind_recompute.py`: result={blind.get('result')}, reproduction_ok={blind.get('reproduction_ok')}, promotion_edge={blind.get('promotion_edge')}, label_sanity={blind.get('label_sanity')}. Numbers reproduce; promotion blocked by negative Brier skill vs market and negative post-fee ROI.")
L.append("")
L.append("## 10. Limitations")
for x in report["limitations"]:
    L.append(f"- {x}")
L.append("")
L.append("## 11. Artifacts")
L.append("- work_dir: `research/freebuff_runs/fbq_fs_20261229_1803_0132_work`")
L.append(f"- preregistration: `research/freebuff_runs/{SID}_in_game_live_markets_preregistration.json`")
L.append("- eval_json: `research/freebuff_runs/fbq_fs_20261229_1803_0132_work/evals/eval_primary.json`")
L.append("- blind_result: `research/freebuff_runs/fbq_fs_20261229_1803_0132_work/evals/blind_result.json`")
L.append("- results_json: `research/freebuff_runs/fbq_fs_20261229_1803_0132_work/results.json`")
L.append("- calibration_json: `research/freebuff_runs/fbq_fs_20261229_1803_0132_work/calibration.json`")
L.append("- maker_sim_json: `research/freebuff_runs/fbq_fs_20261229_1803_0132_work/maker_sim.json`")
L.append("- Disk hygiene: raw intermediate prediction dump `primary_preds.csv` and panel parquets removed after frozen_evaluator/blind_recompute; compact eval JSONs, ledger CSVs, scripts, and report remain.")
L.append("")
with open(os.path.join(HERE, f"{SID}_in_game_live_markets.md"), "w") as fh:
    fh.write("\n".join(L))
print("wrote report files:", os.path.join(HERE, f"{SID}_in_game_live_markets.json"),
      os.path.join(HERE, f"{SID}_in_game_live_markets.md"))
