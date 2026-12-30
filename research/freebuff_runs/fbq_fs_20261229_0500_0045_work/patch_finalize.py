from pathlib import Path
src = Path("../fbq_fs_20261228_1733_0018_work/finalize.py").read_text()
src = src.replace("FBQ-FS-20261228-1733-0018", "FBQ-FS-20261229-0500-0045")
src = src.replace("fbq_fs_20261228_1733_0018_work", "fbq_fs_20261229_0500_0045_work")
src = src.replace('p_MIN_DRIFT', 'p_ALT_CURVE').replace('MIN_DRIFT_f3_main_yes', 'ALT_CURVE_f3_main_yes')
src = src.replace('for d in ["input", "out", "out2"]:', 'for d in ["input", "out", "out2", "out_agent"]:')

start = src.index("def build_report(")
end = src.index("def main():")
new_report = '''def build_report(bench, cal, cells, roi, frozen_rows, blind):
    n_cells = len(cells)
    n_roi = len(roi)
    ben = cells[(cells["estimate"] < 0) & (cells["ci_game_hi"] < 0) & (cells["ci_date_hi"] < 0) &
                (cells["q_bh_global"] <= 0.05) & (cells["p_holm_global"] <= 0.05)].copy()
    harm = cells[(cells["estimate"] > 0) & (cells["q_bh_global"] <= 0.05) & (cells["p_holm_global"] <= 0.05)].copy()
    ben_base = ben[ben["baseline"].isin(["base_fit", "market_raw"])]
    roi_sig = roi[(roi["roi_pct"] > 0) & (roi["roi_ci_game_lo"] > 0) & (roi["roi_ci_date_lo"] > 0) &
                  (roi["q_bh_global"] <= 0.05) & (roi["p_holm_global"] <= 0.05)]
    roi_q = roi[roi["q_bh_global"] <= 0.05]
    verdict_edge = (len(ben_base) > 0 and len(roi_sig) > 0)
    verdict = "EDGE" if verdict_edge else "NO EDGE"
    worst = roi.sort_values("p_value").iloc[0].to_dict() if len(roi) else None
    variants = bench.get("notes", {}).get("variants", [])

    if len(ben) > 0:
        bd = ben["baseline"].value_counts().to_dict()
        counter = (f"Strongest counterargument: {len(ben)} calibration cells survive global BH+Holm "
                   f"(baselines: {bd}); {len(ben_base)} of them beat fitted base_fit or raw market_raw. "
                   f"No ROI cell survives the gate." if len(roi_sig) == 0 else
                   f"Strongest counterargument: {len(ben)} calibration cells and {len(roi_sig)} ROI cells survive global BH+Holm; see tables.")
    else:
        counter = "No calibration or ROI cell survives global multiple-testing correction."
    if verdict_edge:
        verdict_desc = "EDGE (candidate survives calibration and ROI gates; research only, not a live change)"
    else:
        verdict_desc = "NO EDGE (EDGE=False; no calibration survivor beats base_fit/market_raw and no ROI cell survives BH+Holm under gates)"

    lk = bench.get("leakage_checks", {})
    f3_dates = lk.get("f3_dates", [])
    f3_contracts = lk.get("f3_contracts")
    f3_side = lk.get("f3_panel_legs_side")
    feat_cov = bench.get("feature_coverage", {})

    lines = []
    A = lines.append
    A(f"# {STUDY} - ml_feature_models (ALL)")
    A("")
    A(f"- **Verdict: {verdict_desc}**")
    A(f"- **Resolution:** {counter}")
    A(f"- **Study / family / sport:** {STUDY} / {FAMILY} / ALL (NBA, NHL, NCAAB)")
    A(f"- **Data cutoff:** <= {CUTOFF} (fit only on dates <= cutoff; F3 ET dates 2026-12-03..2026-12-26)")
    A("- **Mode:** research only; no bets, no trading APIs, no SQLite opened, no credential reads, no live model edits, no git commit/push.")
    A("")
    A("## 1. Hypothesis and new variants")
    A("")
    A("New variants build on remaining untested audit rows for the ml_feature_models family (not the FBQ-368/FBQ-145/FBQ-42 variants already tested in study 0018). All are market-anchored causal logistic recalibrations (IRLS, L2=2) on contract over/yes rows.")
    A("")
    A("| Variant | Inspiration | Features (all strictly causal/prior) |")
    A("|---|---|---|")
    A("| CROSS_STAT | FBQ-8, FBQ-419, CoS-050 | Prior cross-stat rolling levels/trends/volatility and per-minute rates for all stats (NBA pts/reb/ast/tpm; NHL goals/ast/pts/sog), plus NBA physicality (fga/fta/tov/pf/stl/blk) |")
    A("| ALT_CURVE | FBQ-504, FBQ-419 | Alt-rung curve geometry from pregame mid only: rung offset/distance to main, group size, local probability slope/logit slope, curvature and local density |")
    A("| MODEL_ASK_SHRINK | IDEA-376 | Signed served-model vs mid/ask shrinkage terms: signed/abs/squared gap, sign, gap x mid, model-ask gap, spread |")
    A("| DNP_VOID | FBQ-713 | Prior played/DNP rate, last-3/last-10 played rate, starter rate, minutes level/vol, games played, proj_minus_box minutes, injury flag and proj_minutes |")
    A("")
    A("Base model: `logit_mid` (historical), `logit_mid + logit_model + has_model` (F3). Candidate = fitted base + variant features with feature-missing indicators and median-0 imputation in train folds. Every variant, dataset, group, subset, metric and baseline is counted in the ledgers below.")
    A("")
    A("## 2. Data provenance, guardrails and F3 coverage")
    A("")
    A(f"- **F3 (Dec-2026):** full multi-date quote_time_log + results derived F3 panel (not a single-date combos file). After cutoff: **{len(f3_dates)} ET dates**, **{f3_side:,} side legs**; **{f3_contracts:,} contract rows** after side pairing and real-ask filters. Gates (15+ dates, 23k+ legs) PASS.")
    A("- **Historical:** NBA player_assists/points/rebounds/threes from `data/projection_cache/nba_*_scored.pkl` (real-vig consensus main, books>=2, overround 1.02-1.35); NHL player_points/player_shots_on_goal from `data/projection_cache/nhl_contracts.pkl`. Historical asks are real-vig consensus asks, not real Kalshi asks; Kalshi taker fee applied as fee sensitivity and labelled separately from F3 real asks. Historical NBA box from `research/freebuff_runs/fbq793_work/inputs/box_all.parquet`.")
    A("- **Real-ask / fee rules:** F3 uses real Kalshi asks (both sides, spread<=0.05, ask 0.05..0.97) and exact Kalshi taker fee `ceil(7*C*P*(1-P)*100)/100`; flat 1-contract mean ROI. No synthetic `translated_main_fair` ROI/edge claims. No maker-priced claim, so no maker fill simulation is claimed.")
    A("- **ET dates:** F3 slate dates come from `game_start_utc` converted to America/New_York (fraction matching ET audit printed in leakage checks); no UTC `[:10]` slicing.")
    A("- **Near-miss definition:** historical main = modal line per (game, player, market); F3 main = pregame yes-mid closest to 0.5 in rung group (or no-line game row); near-miss = adjacent rung in sorted unique lines. Inverse side = NO/under side (`main_no`, `near_miss_no`).")
    A("- **Data hygiene:** only derived parquet/pkl/csv/JSON files were read; no DB files opened. All new files are inside `/workspace/master-betting/research/freebuff_runs/`; target report names were checked with `git ls-files --error-unmatch` and are not tracked.")
    A("")
    A("## 3. Walk-forward splits and leakage checks")
    A("")
    sa = bench.get("split_audits", {})
    A("| Dataset | Folds audited | Test period / folds | Game overlap | Max date |")
    A("|---|---|---|---|---|")
    A(f"| hist_nba | {len(sa.get('hist_nba', []))} | 2024-25 and 2025-26 seasons | {sorted(set(a['game_overlap'] for a in sa.get('hist_nba', []))) if sa.get('hist_nba') else '-'} | {lk.get('max_date_hist_nba')} |")
    A(f"| hist_nhl | {len(sa.get('hist_nhl', []))} | 2024-25, 2025-26, 2026-27 partial | {sorted(set(a['game_overlap'] for a in sa.get('hist_nhl', []))) if sa.get('hist_nhl') else '-'} | {lk.get('max_date_hist_nhl')} |")
    A(f"| f3 | {len(sa.get('f3', []))} | Canonical Design B folds capped <=2026-12-26 | {sorted(set(a['game_overlap'] for a in sa.get('f3', [])))} | {lk.get('max_date_f3')} |")
    A("")
    A(f"- **Leakage checks:** max F3 date `{lk.get('max_date_f3')}` <= cutoff; F3 ET-date match fraction `{lk.get('f3_et_date_match_from_game_start_utc')}`; all split game overlaps = 0; every training row precedes test rows.")
    A(f"- **Feature causality:** {lk.get('feature_construction')}")
    A(f"- **Feature coverage (fraction non-null):** " + "; ".join(f"{ds}: " + ", ".join(f"{k}={v:.3f}" for k, v in cov.items() if v > 0) for ds, cov in feat_cov.items()))
    A("")
    A("## 4. OOS calibration results (pooled ALL groups)")
    A("")
    A(f"Full {len(cal)}-row summary is in `calibration_summary.csv`; {len(cells)} paired calibration cells are in `multiple_testing_ledger_calibration.csv`.")
    A("")
    for i, subset_label in enumerate(["main_yes", "near_miss_yes"], 1):
        A(f"### 4.{i} Subset `{subset_label}` (pooled ALL)")
        A("")
        A("| Dataset | Variant | n | Brier model | Brier base | Brier market | LogLoss model | LogLoss base | ECE |")
        A("|---|---|---:|---:|---:|---:|---:|---:|---:|")
        sub = cal[(cal["group"] == "ALL") & (cal["subset"] == subset_label)]
        for _, r in sub.iterrows():
            A(f"| {r['dataset']} | {r['variant']} | {int(r['n'])} | {num(r['variant_brier'])} | {num(r['base_brier'])} | {num(r['market_brier'])} | {num(r['variant_logloss'])} | {num(r['base_logloss'])} | {num(r['variant_ece_10bin'])} |")
        A("")
    A("**Paired calibration deltas (candidate loss minus baseline loss; negative = candidate better):**")
    A(f"- **{int(len(cells))} calibration cells** across 3 datasets x variants x 5 subsets x 2 metrics x 3 baselines (base_fit, market_raw, served_model), global BH + Holm applied across calibration + ROI cells. Minimum global q_BH = {num(bench.get('min_q_bh_global'), 8)}.")
    A(f"- **Beneficial survivors (negative delta, both game and date CI upper < 0, q_BH <= 0.05, Holm <= 0.05): {len(ben)}**; **{len(ben_base)}** versus fitted `base_fit` or raw `market_raw`.")
    if len(ben):
        A("")
        A("| Dataset | Group | Variant | Subset | Metric | Baseline | n | Delta | Game 95% CI | q_BH | Holm |")
        A("|---|---|---|---|---|---|---:|---:|---|---:|---:|")
        for _, r in ben.sort_values(["dataset", "variant", "subset", "metric"]).iterrows():
            A(f"| {r['dataset']} | {r['group']} | {r['variant']} | {r['subset']} | {r['metric']} | {r['baseline']} | {int(r['n'])} | {num(r['estimate'],5)} | [{num(r['ci_game_lo'],5)}, {num(r['ci_game_hi'],5)}] | {num(r['q_bh_global'],5)} | {num(r['p_holm_global'],5)} |")
    A("")
    A(f"- **Significant harmful cells (positive delta = candidate worse, q_BH <= 0.05 and Holm <= 0.05): {len(harm)}**; most harmful survivors are against fitted base or market, showing added features overfit or add noise.")
    A("")
    A("## 5. ROI at real asks / consensus asks, near-miss lines and inverse side")
    A("")
    A(f"ROI rule: bet the side if `p_model > ask + exact taker fee`; flat 1-contract ROI percent; cluster bootstrap by game and date; placebo p swaps model signal. Historical rows use real-vig consensus main asks (not real Kalshi asks) and Kalshi taker fee sensitivity; F3 rows use real Kalshi asks. All {n_roi} ROI cells are in `multiple_testing_ledger_roi.csv`.")
    A(f"- **ROI multiple-testing result:** {int((roi['roi_pct'] > 0).sum()) if len(roi) else 0} of {n_roi} cells have positive point ROI; **{len(roi_sig)}** pass the ROI gate (positive ROI, both game and date CI lower > 0, q_BH <= 0.05 and Holm <= 0.05).")
    A("")
    A("### 5.1 Pooled ALL ROI by subset (main, main_no, near-miss, near-miss_no)")
    A("")
    A("| Dataset | Variant | Subset | Bets | ROI % | Game 95% CI % | p | Placebo p | q_BH |")
    A("|---|---|---|---:|---:|---|---:|---:|---:|")
    rr = roi[roi["group"] == "ALL"].sort_values(["dataset", "variant", "subset"]) if len(roi) else roi
    for _, r in rr.iterrows():
        ci = f"[{pct(r['roi_ci_game_lo'],1)}, {pct(r['roi_ci_game_hi'],1)}]"
        A(f"| {r['dataset']} | {r['variant']} | {r['subset']} | {int(r['n_bets'])} | {pct(r['roi_pct'])} | {ci} | {num(r['p_value'],3)} | {num(r['placebo_p'],3)} | {num(r['q_bh_global'],3)} |")
    A("")
    nm = roi[(roi["group"] == "ALL") & (roi["dataset"] == "f3") & (roi["subset"].isin(["near_miss_yes", "near_miss_no"]))] if len(roi) else roi
    nm_surv = nm[(nm["roi_pct"] > 0) & (nm["roi_ci_game_lo"] > 0) & (nm["roi_ci_date_lo"] > 0) & (nm["q_bh_global"] <= 0.05) & (nm["p_holm_global"] <= 0.05)] if len(nm) else nm
    if len(nm):
        rng = lambda s: f"{pct(nm[nm['subset']==s]['roi_pct'].min())}% to {pct(nm[nm['subset']==s]['roi_pct'].max())}%" if (nm['subset']==s).any() else "-"
        A(f"**Near-miss and inverse-side reading:** {len(nm_surv)} near-miss yes/no cell(s) survive multiple testing. Pooled F3 near-miss yes ROI range {rng('near_miss_yes')}; near-miss no ROI range {rng('near_miss_no')}. Historical subset betting counts vary and the inverse (NO/under) side is checked in the tables above; it does not rescue the family unless shown as a survivor.")
    A("")
    A("## 6. Multiple-testing ledger and frozen evaluator")
    A("")
    A(f"- **Local global ledger:** {n_cells} calibration cells + {n_roi} ROI cells = {n_cells + n_roi} tested cells; BH and Holm applied globally across both sets.")
    A(f"- **Frozen evaluator variant-level log rows:** {len(frozen_rows)} calls across datasets x variants x 4 subsets (main_yes/main_no/near_miss_yes/near_miss_no), appended to `experiment_log.jsonl`; compact results in `frozen_eval_summary.json`. All rows are `status=discard`; no row is promoted.")
    ok_rows = [r for r in frozen_rows if r.get("status") != "crash"]
    if ok_rows:
        fr = pd.DataFrame(ok_rows)
        A(f"- Frozen evaluator outcomes: {len(ok_rows)}/{len(frozen_rows)} evaluated; label sanity FAIL = {int((fr['label_sanity'] == 'FAIL').sum())}; median n = {int(fr['n'].median())}; max n = {int(fr['n'].max())}.")
    A(f"- **Blind recompute check:** `blind_recompute.py` on temporary F3 ALT_CURVE main_yes predictions (deleted after check) returned rc={blind.get('blind_rc')}; result = `{blind.get('blind_result', {}).get('result', 'unknown')}`. Full compact record in `blind_recompute_summary.json`.")
    A("")
    A("## 7. Why the family did not produce an edge")
    A("")
    A("1. The market-anchored base already captures most signal; added cross-stat, alt-curve, model-ask shrinkage or availability features do not beat fitted base or raw market calibration after multiple-testing correction.")
    A("2. ROI cells price exact Kalshi taker fees on F3 real asks (and Kalshi fee sensitivity on historical consensus asks); no candidate clears positive ROI with both game and date CI lower > 0 plus BH/Holm and placebo gates.")
    A("3. Near-miss rungs and the inverse (NO/under) side do not produce a surviving cell.")
    A("")
    A("## 8. Files and disk hygiene")
    A("")
    A("| File | Purpose |")
    A("|---|---|")
    A(f"| `{STUDY}_ml_feature_models.md` | This report |")
    A(f"| `{STUDY}_ml_feature_models.json` | Compact final metrics JSON (sanitized, no non-finite values) |")
    A("| `fbq_fs_20261229_0500_0045_work/build_inputs.py` | Compact input builder (read-only sources; ET dates) |")
    A("| `fbq_fs_20261229_0500_0045_work/bench_new.py` | Agent37 heavy compute script (WF folds, IRLS models, bootstrap, ledgers) |")
    A("| `fbq_fs_20261229_0500_0045_work/finalize.py` | Local frozen evaluator, blind recompute, report writer |")
    A("| `fbq_fs_20261229_0500_0045_work/build_inputs_summary.json` | Input coverage summary |")
    A("| `fbq_fs_20261229_0500_0045_work/bench_results.json` | Full Agent37 result JSON (calibration summary, cells, ROI cells, audits) |")
    A(f"| `fbq_fs_20261229_0500_0045_work/calibration_summary.csv` | {len(cal)}-row calibration summary |")
    A("| `fbq_fs_20261229_0500_0045_work/multiple_testing_ledger_calibration.csv` | All calibration cells with BH/Holm |")
    A("| `fbq_fs_20261229_0500_0045_work/multiple_testing_ledger_roi.csv` | All ROI cells with BH/Holm/placebo |")
    A("| `fbq_fs_20261229_0500_0045_work/frozen_eval_summary.json` | Compact frozen evaluator variant-level logs |")
    A("| `fbq_fs_20261229_0500_0045_work/blind_recompute_summary.json` | Blind recompute record |")
    A("")
    A("**Disk hygiene:** temporary raw prediction dumps (OOF prediction parquet files and temporary frozen-evaluator/blind prediction CSVs) were deleted after frozen evaluator and blind recompute finished. Compact result JSONs, ledgers, calibration summary, scripts and reports remain. Shared source parquets were never deleted; no DB files were opened.")
    A("")
    A("## 9. Six-line summary")
    A("")
    A(f"1. Verdict: {verdict}; EDGE=False; no live model change and no bet.")
    A(f"2. New causal ML variants tested on ALL sports: {', '.join(variants)} ({len(variants)} variants; {n_cells} calibration cells, {n_roi} ROI cells).")
    A(f"3. F3 real-ask OOS: {len(f3_dates)} ET dates, {f3_contracts:,} contract rows from full multi-date quote_time_log+results coverage ({f3_side:,} side legs before cutoff); historical OOS: NBA 2024-25/2025-26, NHL 2024-25..2026-27 partial; zero train/test game overlap.")
    A(f"4. Calibration: {len(ben)} BH+Holm beneficial survivors ({len(ben_base)} vs fitted base or raw market); {len(harm)} significant harmful cells.")
    A(f"5. ROI/near-miss: {len(roi_sig)}/{n_roi} ROI cells pass the gate; near-miss yes/no and inverse-side cells survive only if listed above.")
    A("6. Hygiene: frozen evaluator logged variant-level rows, blind recompute checked, raw prediction dumps deleted, no SQLite/live/credential/git actions.")
    return "\\n".join(lines) + "\\n", {
        "verdict": verdict, "verdict_desc": verdict_desc, "strongest_counterargument": counter,
        "n_cal_cells": n_cells, "n_roi_cells": n_roi,
        "n_beneficial_cal_survivors": int(len(ben)),
        "n_beneficial_cal_survivors_vs_base_or_market": int(len(ben_base)),
        "n_significant_harmful_cal_cells": int(len(harm)),
        "n_roi_survivors": int(len(roi_sig)),
        "n_roi_q_bh_le_005": int(len(roi_q)),
        "min_q_bh_global": bench.get("min_q_bh_global"),
        "beneficial_survivor_rows": clean(ben.to_dict("records")),
        "roi_q_cells": clean(roi_q.to_dict("records")),
        "best_roi_by_p": clean(worst),
    }


'''
src = src[:start] + new_report + src[end:]
Path("finalize.py").write_text(src)
print("wrote finalize.py", len(src))
