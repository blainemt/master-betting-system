#!/usr/bin/env python3
"""Build final GH-029 JSON and Markdown deliverables from raw results."""
import os
import json
import math

WORK = "/workspace/master-betting/research/freebuff_runs/gh029_work"
ROOT = "/workspace/master-betting/research/freebuff_runs"
RAW = os.path.join(WORK, "gh029_results_raw.json")
OUT_JSON = os.path.join(ROOT, "gh029_gh_028.json")
OUT_MD = os.path.join(ROOT, "gh029_gh_028.md")


def pct(x, d=2):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "—"
    return f"{100 * x:.{d}f}%"


def spct(x, d=2):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "—"
    return f"{100 * x:+.{d}f}%"


def pp(x, d=2):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "—"
    return f"{100 * x:+.{d}f} pp"


def num(x, d=4):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "—"
    return f"{x:.{d}f}"


def s(x, d=6):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "—"
    return f"{x:+.{d}f}"


def ci_pct(lo, hi):
    if lo is None or hi is None:
        return "—"
    return f"[{100*lo:+.2f}%, {100*hi:+.2f}%]"


def table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "| " + " | ".join(["---"] * len(headers)) + " |"]
    for r in rows:
        out.append("| " + " | ".join(str(v) for v in r) + " |")
    return "\n".join(out)


def main():
    R = json.load(open(RAW))
    H = R["historical"]
    K = R["kalshi_holdout"]
    M = R["multiplicity"]
    wb = H["by_sport"]
    pg = H["pooled_gates"]
    kv = K["coverage"]
    m_by_test = {r["test"]: r for r in M if r.get("test")}
    # Key exact tests
    def get_test(key):
        return m_by_test.get(key, {})
    key_cal_keys = [
        "scoring_30m|brier|model_minus_mid", "scoring_30m|brier|blend_minus_mid",
        "scoring_30m|brier|blend_minus_model",
        "early_120m|brier|model_minus_mid", "early_120m|brier|blend_minus_mid",
        "early_120m|brier|blend_minus_model",
    ]
    # Verdict metadata
    verdict = {
        "label": "DEPLOYABLE FIX",
        "edge_true": False,
        "deployable_fix_true": True,
        "not_a_trading_edge": True,
        "summary": (
            "Deployable only as probability-calibration/risk hygiene: anchor fair probabilities to "
            "multi-book consensus/market mid instead of raw single-book/model probabilities, cap model residual "
            "weight (historical walk-forward (~0.24 on book vs consensus), zero if a model is provably inferior as "
            "in Kalshi holdout), and do not treat unchanged/stale quotes as fresh evidence. Conflict-pair rejection "
            "is a safe hygiene check but too rare to validate; quote-age-specific weight decay is NOT supported; "
            "no after-fee ROI edge was found."
        ),
        "criteria": {
            "after_fee_roi_edge": False,
            "historical_consensus_anchor_calibration_improvement": True,
            "kalshi_raw_model_worse_than_mid": True,
            "fixed_historical_haircut_beats_kalshi_mid": False,
            "stale_quote_gate_after_fee_evidence": "inconclusive_or_negative_after_fees",
            "conflict_pair_gate_evidence": "untestable_rare",
            "quote_age_specific_decay_evidence": "not_supported",
        },
    }
    limitations = [
        "odds_hist.db prop snapshots have 3.9167h minimum and 23.9169h maximum adjacent snapshot gap; 0 rows in 1m, 5m, 15m, 30m or 60m lag bins, so short-lag quote-age decay cannot be identified.",
        "Historical multi-snapshot events exist only in 2024-25 and 2025-26 for NBA/NFL; 2023-24 has none. NHL has 40 multi-snapshot events in 2026-27 but zero matching outcomes in fs_parlay_base, so those rows are excluded from outcome analysis.",
        "Consensus (cons) requires at least 3 books at the same event/snapshot/market/player/line (peers = nb-1 >= 2); outcome-matched rows with no consensus are excluded from model/gate analyses (e.g., NBA 444,820 outcome-matched vs 376,468 outcome+consensus).",
        "quote_age_min and stale_cons flags are only defined on multi-snapshot trajectories; stale_cons_1pp means same line and prices as previous snapshot while consensus moved >=1pp. Conflict flags (dup/asym/line-change/hold) are rare (only 2 conflict_any candidates at edge>=2pp pooled), so rejection gates cannot be validated.",
        "CLV (clv_entry/clv_future) exists only for non-closing multi-snapshot rows with same-line closing consensus; candidate CLV sample sizes are tiny (e.g., 72 pooled at 2pp, 11-16 for haircut gates).",
        "Kalshi holdout has only a single venue (no multi-book consensus); mid = (yes_bid+yes_ask)/2 is a single-venue market anchor proxy, not cross-book consensus. Fixed historical transfer weights are NBA 0.2385, NFL 0.2504, NHL 0.2372; NCAAB uses pooled 0.2420; none fitted on holdout.",
        "Kalshi quote_age_min is minutes since the Kalshi yes bid or ask last changed between consecutive quote_time_log snapshots (first observed snapshot age=0; yes_bid OR yes_ask change resets age). stale_model_move_1pp = quote_age_min>0 and |model_p - previous snapshot model_p| >= 0.01.",
        "Historical candidate edge is consensus minus raw price; Kalshi candidate edge is model_p minus yes ask. Kalshi ask_valid rows only; Kalshi holdout settled sample spans 20 game ET dates Dec 3-25, 2026 (within the <=Dec 26 cap); Dec 27+ and future holdout are unopened.",
        "ROI figures are unit-stake per-contract proxy returns; fee ROI applies exact Kalshi cent-ceiling fee ceil(0.07*p*(1-p)*100)/100 on the ask cost, with no slippage/execution simulation. Candidate thresholds are ex-post selected slices, not randomized portfolios; 95% CIs are game/event and date-cluster bootstrap (B=1000) and BH/Holm cover the full test battery.",
        "Kalshi early positive cells (fresh+haircut fee +1.02% on n=486; scoring haircut threshold .03/.05 fee +2.0-2.4% on n=774/249) have wide CIs crossing zero, are not robust across thresholds/samples, and fail multiplicity; they are exploratory only.",
    ]
    recommendations = [
        "Use consensus/market-anchored fair probabilities for scoring/edges; do not surface raw single-book or raw model_p as fair probability. Historical walk-forward supports a small single-book residual weight ~0.24 against multi-book consensus; on the Dec-2026 Kalshi holdout the raw model is worse than mid, so the market anchor should dominate and residual model weight should be near zero until more model validation.",
        "Treat unchanged/stale quotes as stale evidence: when a book/Kalshi quote is unchanged while consensus/model moves, do not classify that stale deviation as a fresh actionable edge. This is a hygiene/calibration guard, not a demonstrated after-fee profit rule.",
        "Keep duplicate/asymmetric/line-change/overround conflict checks as hygiene only; do not claim a measured performance lift the data cannot support. Do not deploy quote-age-specific lead-decay weights (OOS Brier differences ~1e-7 and sign-inconsistent across sports).",
        "Do not deploy this study as an after-fee trading strategy: pooled historical threshold-2pp fee-proxy ROI is -2.38% (event CI [-6.10%, +1.76%]); Kalshi scoring threshold-2pp ungated fee ROI is -9.73%, fresh-only -14.90%, haircut -2.42% (all CIs include/worse than 0).",
        "Next research: capture high-frequency intraday snapshots (1-60m) and quote-update timestamps to test short-lag decay; accumulate more Kalshi dates and multi-book consensus to test stale-consensus haircuts directly; pre-register a small fixed-weight consensus-anchor rule before any live use.",
    ]
    artifacts = {
        "script": "research/freebuff_runs/gh029_gh_028.py",
        "module_dir": "research/freebuff_runs/gh029_work/",
        "panel_builder": "research/freebuff_runs/gh029_work/gh029_build_panel.py",
        "raw_results": "research/freebuff_runs/gh029_work/gh029_results_raw.json",
        "panels": ["panel_NBA.parquet", "panel_NFL.parquet", "panel_NHL.parquet",
                   "panel_multi_NBA.parquet", "panel_multi_NFL.parquet", "panel_multi_NHL.parquet"],
        "kalshi_extract": "research/freebuff_runs/gh029_work/kalshi_settled_with_quotes.parquet",
        "report_json": "research/freebuff_runs/gh029_gh_028.json",
        "report_md": "research/freebuff_runs/gh029_gh_028.md",
    }
    final = dict(R)
    final["verdict"] = verdict
    final["limitations"] = limitations
    final["recommendations"] = recommendations
    final["artifacts"] = artifacts
    final["key_calibration_tests"] = [get_test(k) for k in key_cal_keys if get_test(k)]
    with open(OUT_JSON, "w") as f:
        json.dump(final, f, indent=2, allow_nan=False)

    # ---------------- Markdown ----------------
    L = []
    L.append("# GH-029 — Quote-age decay, conflicting-pair rejection and stale-consensus haircut")
    L.append("")
    L.append("**Verdict: DEPLOYABLE FIX** — deployable only as fair-probability calibration/risk hygiene, **not an after-fee trading edge** (`EDGE=False`).")
    L.append("")
    L.append("Strongest counterargument first: the only positive Kalshi point estimates are small, threshold-sensitive slices with CIs crossing zero and high multiplicity-adjusted p-values; the fixed historical haircut does **not** beat Kalshi single-venue mid on holdout (Brier +0.000210, 95% CI [-0.000173, +0.000603], p=0.302), and conflict/quote-age decay gates are unsupported. What survives is a conservative calibration rule: anchor to multi-book consensus/market mid, never treat raw model/single-book probabilities as fair, and do not treat stale unchanged quotes as fresh evidence; conflict-pair rejection remains a safe hygiene check but is too rare to validate.")
    L.append("")
    L.append("## Data, scope and guardrails")
    L.append("- Source: read-only `data/odds_hist.db` multi-book prop snapshots 2023-2026 + `fs_parlay_base_*` outcomes; Kalshi `quote_time_log` as Dec-2026 holdout only, capped at ET game date <= 2026-12-26; future holdout and Dec 27+ unopened.")
    L.append("- No live model/production changes, no bets, no DB writes, no secrets, no push. All files under `research/freebuff_runs/`.")
    L.append("")
    L.append("### Historical panel coverage")
    rows = []
    for t in ["NBA", "NFL", "NHL"]:
        p = wb[t]["panel"]
        rows.append([t, f"{p['rows_pretip_after_price_filters']:,}", f"{p['events']:,}", f"{p['dates_et']:,}",
                     f"{p['rows_matched_outcome']:,} ({pct(p['matched_outcome_share'])})",
                     f"{p['rows_outcome_and_consensus']:,} ({pct(p['matched_outcome_and_consensus_share'])})",
                     f"{p['rows_multi_snapshot']:,}", f"{p['events_multi_snapshot']}", f"{p['matched_rows_multi']:,}"])
    L.append(table(["Sport", "Pre-tip rows", "Events", "ET dates", "Outcome matched", "Outcome+consensus", "Multi rows", "Multi events", "Matched multi rows"], rows))
    L.append("")
    L.append("- Multi-snapshot seasons: NBA `{2024-25: 37, 2025-26: 61}`; NFL `{2024-25: 5, 2025-26: 94}`; NHL `{2024-25: 22, 2025-26: 38, 2026-27: 40}`. 2023-24 has no multi-snapshot events; 2026-27 NHL has no matching outcomes in `fs_parlay_base` and is excluded.")
    L.append("- Consensus requires >=3 books at the same key (peers=nb-1>=2); the outcome+consensus column above is the model/gate analysis sample.")
    L.append("")
    L.append("## Historical results")
    L.append("### 1. Quote/deviation dynamics (multi-snapshot transitions)")
    pr = H["pooled_reversion"]
    L.append(f"- Pooled transitions: **{pr['n_transitions']:,}** rows, {pr['n_events']} events, {pr['n_dates']} ET dates; whole-sample deviation slope **{num(pr['slope_event']['slope'],3)}** (reversion **{pct(pr['slope_event']['reversion'])}**, event-cluster 95% CI [{pct(pr['slope_event']['reversion_ci_lo'])}, {pct(pr['slope_event']['reversion_ci_hi'])}]).")
    L.append("- By sport whole-sample reversion: " + "; ".join(f"{t} {pct(wb[t]['reversion_by_sport']['slope_event']['reversion'])}" for t in ["NBA", "NFL", "NHL"]) + ".")
    rows = []
    for c in pr["outlier_cells"]:
        rows.append([f"{c['threshold']*100:.0f}pp", c["sign"], f"{c['n']:,}", pp(c["mean_prev_dev"]), pp(c["mean_cur_dev"]),
                     num(c["mean_signed_ratio"], 3), num(c["mean_keep_abs"], 3), num(c["same_sign_share"], 3),
                     ci_pct(c["abs_reduction_ci_lo"], c["abs_reduction_ci_hi"])])
    L.append(table(["Threshold", "Side", "n", "Prev dev", "Next dev", "Signed ratio", "Keep abs", "Same sign", "Mean abs reduction CI (event)"], rows))
    L.append("")
    uc = pr["unchanged_vs_changed"]
    L.append(f"- **Stale vs changed books (|prev dev|>=2pp):** unchanged quote `same_all` n={uc['n_unchanged']:,}: mean abs dev {pp(uc['mean_prev_dev_abs_unchanged'],1)} -> {pp(uc['mean_cur_dev_abs_unchanged'],1)}, signed ratio **{num(uc['signed_ratio_unchanged'],3)}**; changed quote n={uc['n_changed']:,}: {pp(uc['mean_prev_dev_abs_changed'],1)} -> {pp(uc['mean_cur_dev_abs_changed'],1)}, signed ratio **{num(uc['signed_ratio_changed'],3)}**. Difference in next |dev| (unchanged - changed) = **{pp(uc['diff_abs_cur_unchanged_minus_changed_event']['diff'])}**, event CI ({ci_pct(uc['diff_abs_cur_unchanged_minus_changed_event']['ci_lo'], uc['diff_abs_cur_unchanged_minus_changed_event']['ci_hi'])}); a static quote's deviation persists much more than a changed quote's deviation.")
    L.append(f"- **Lag structure:** adjacent snapshot gap min **{pr['min_gap_h']:.2f}h**, max **{pr['max_gap_h']:.2f}h**; 1m/5m/15m/30m/60m bins all **0 rows** → quote-age decay at short lags is unidentifiable from `odds_hist.db`.")
    L.append("- Lag buckets (|prev dev|>=2pp): " + "; ".join(f"{b['bucket_h']} n={b['n']:,} slope {num(b['slope'],3)}" for b in pr["lag_buckets"]) + ".")
    L.append("")
    L.append("### 2. Walk-forward consensus/book blend and decay tests")
    L.append("- Strict chronological season walk-forward; logit blend `z = z_cons + w * (z_book - z_cons)` (or `w(lead)`), fit on prior seasons only, evaluated on next season.")
    rows = []
    for t in ["NBA", "NFL", "NHL"]:
        for f in wb[t]["decay_folds"]:
            om = f["oos_metrics"]
            rows.append([t, f["fold"].replace("F1_", "").replace("F2_", ""), f"{f['n_train']:,}", f"{f['n_test']:,}",
                         num(f["fit_const"]["w"], 4), num(om["book"]["brier"], 6), num(om["cons"]["brier"], 6),
                         num(om["const"]["brier"], 6), f"{om['const']['brier']-om['book']['brier']:+.7f}",
                         f"{om['const']['brier']-om['cons']['brier']:+.7f}"])
    L.append(table(["Sport", "OOS season", "Train n", "Test n", "w_const", "Book Brier", "Cons Brier", "Blend Brier", "Blend-Book", "Blend-Cons"], rows))
    L.append("")
    for t in ["NBA", "NFL", "NHL"]:
        fw = wb[t]["final_weights"]
        L.append(f"- **{t} all-train final weights:** w_book={num(fw['const']['w'],4)}; lead-w at 0.17h/6h/18h = {num(fw['w_at_lead_hours']['0.1667'],3)}/{num(fw['w_at_lead_hours']['6'],3)}/{num(fw['w_at_lead_hours']['18'],3)}; quote-age coefficient b={num(fw['age']['b'],3)} (n={fw['n_train']:,}).")
    L.append("- Lead-time weights vary substantially (book weight falls at longer leads), but OOS Brier improvement over constant w is only ~1e-7 to 2e-7 (effectively zero; sign inconsistent across sports). Quote-age-specific decay is not supported: age coefficient near 0/unstable, and stale-vs-fresh OOS Brier differences are ~1e-7 to 5e-7 with no robust practical gain. Consensus anchor is the robust term; lead/quote-age modulation adds no material OOS value.")
    L.append("")
    L.append("### 3. Historical candidate gates")
    L.append("- Candidates are consensus-vs-raw-price edges (`edge = fair side consensus - raw book price`) above a threshold. `G1` rejects `conflict_any` (dup/asym/line-change/hold), `G2` also rejects `stale_cons_1pp`, `G3` requires haircut-blend edge >= threshold, `G4` also rejects outlier8 (|book-cons|>=8pp). Fee-proxy ROI uses exact Kalshi cent ceiling fee per contract.")
    rows = []
    for g in ["G0_ungated", "G1_conflict", "G2_stale", "G3_haircut", "G4_haircut_out8", "Gout8"]:
        v = pg["0.02"][g]
        rows.append([g, f"{v['n']:,}", f"{v['n_events']}", pct(v["hit_rate"]), pct(v["mean_raw_p"]), pct(v["mean_edge"]),
                     spct(v["roi_raw"]), spct(v["roi_fee_proxy"]), pp(v["clv_future_mean"]), f"{v['clv_n']}"])
    L.append(table(["Gate (thr 2pp)", "n", "Events", "Hit", "Mean raw price", "Mean edge", "Raw ROI", "Fee-proxy ROI", "CLV", "CLV n"], rows))
    L.append("")
    L.append("- Pooled threshold-2pp fee-proxy ROI is **-2.38%** (event CI **[-6.10%, +1.76%]**, p=0.270, BH q=0.65); G3 haircut **-1.66%** (n=571, CI [-9.48%, +6.34%], p=0.712). No historical gate is profitable after fees with statistical certainty. Per-sport: NBA G0 -2.96% (n=1,905), G3 -1.09% (n=542); NFL G0 +4.49% (n=168, CI [-9.35%, +18.11%], p=0.55), G3 -15.87% (n=27); NHL G0 -4.66% (n=24), G3 +37.05% (n=2 only). NFL/NHL point estimates are tiny/noisy.")
    L.append("- Conflict gates are mostly untestable: at edge>=2pp pooled, `conflict_any` candidates = **2/2,097**, `stale1` = 6/2,097, `outlier8` = 173/2,097. G1 changes pooled fee ROI by ~0.00pp (p=0.94); G2 changes it by -0.22pp (not an improvement); outlier gates are not beneficial. Rejecting conflicts is reasonable hygiene, not an empirically supported alpha gate.")
    L.append("")
    L.append("## Kalshi Dec-2026 holdout")
    L.append(f"- Coverage: **{kv['settled_tickers']:,}** settled tickers, **{kv['settled_rows']:,}** snapshot rows ({kv['settled_rows_ask_valid']:,} ask_valid), **{kv['settled_dates_et']}** game ET dates ({kv['date_range_et'][0]}..{kv['date_range_et'][1]}), {kv['settled_games']} games; sports NBA {kv['sports'].get('NBA',0):,}, NHL {kv['sports'].get('NHL',0):,}, NCAAB {kv['sports'].get('NCAAB',0):,}.")
    L.append(f"- Scoring sample: closest-to-30m snapshot per ticker = **{kv['scoring_selected_n_all']:,}** selected; valid/saturated-free core = **{kv['scoring_core_n']:,}** rows, {kv['scoring_core_dates']} dates, {kv['scoring_core_games']} games. Core spread median {pct(kv['scoring_spread_quantiles']['0.5'])}; wide >5c {kv['scoring_core_wide5_gt5c_rows']:,}/{kv['scoring_core_n']:,} ({pct(kv['scoring_core_wide5_gt5c_share'])}); selected-all wide >5c {kv['scoring_selected_all_wide5_gt5c_rows']:,}/{kv['scoring_selected_n_all']:,} ({pct(kv['scoring_selected_all_wide5_gt5c_share'])}). All settled rows: wide >5c {kv['wide5_gt5c_all_rows']:,}/{kv['settled_rows_ask_valid']:,} ({pct(kv['wide5_gt5c_all_share'])}), >10c {kv['wide10_gt10c_all_rows']:,} ({pct(kv['wide10_gt10c_all_share'])}), crossed spreads {kv['crossed_spread_rows']}.")
    L.append(f"- Early sample (target 120m, window [60,240]): **{kv['early_core_n']:,}** core rows, {kv['early_core_dates']} dates, {kv['early_core_games']} games; wide >5c {kv['early_core_wide5_gt5c_rows']:,} ({pct(kv['early_core_wide5_gt5c_share'])}).")
    L.append("")
    L.append("### 1. Calibration")
    rows = []
    for r in K["scoring_calibration"]:
        if r["sample"] == "scoring_30m":
            rows.append([r["sample"], r["p"], num(r["brier"], 6), num(r["logloss"], 6), f"{r['n']:,}"])
    for r in K["scoring_calibration"]:
        if r["sample"] == "early_120m":
            rows.append([r["sample"], r["p"], num(r["brier"], 6), num(r["logloss"], 6), f"{r['n']:,}"])
    L.append(table(["Sample", "Predictor", "Brier", "Log loss", "n"], rows))
    L.append("")
    for key in key_cal_keys:
        r = get_test(key)
        if r:
            L.append(f"- `{key}`: ΔBrier **{r['mean_diff']:+.6f}**, 95% CI [{r['ci_lo']:+.6f}, {r['ci_hi']:+.6f}], p={r['p_event']:.3f}, BH q={r['q_bh']:.3f}.")
    L.append(f"- Fixed historical transfer weights: NBA {num(kv['w_transfer_by_sport']['NBA'],4)}, NFL {num(kv['w_transfer_by_sport']['NFL'],4)}, NHL {num(kv['w_transfer_by_sport']['NHL'],4)}; headline transfer w={num(kv['w_transfer_default_used_headline'],4)}. No holdout tuning.")
    L.append("- Raw `model_p` is significantly worse than Kalshi mid on both scoring and early samples (+0.0059/+0.0054 Brier, BH q=0). Haircut toward mid reduces the model's damage (blend minus model -0.0057 Brier) but does **not** beat mid (blend minus mid +0.000210 scoring, +0.000137 early; CIs cross 0). A holdout diagnostic optimum near w≈0.10 is not used for inference because it would be holdout fitting; it reinforces anchoring on mid with near-zero model residual.")
    L.append("")
    L.append("### 2. Quote staleness and model deviation persistence")
    L.append(f"- Quote age across all settled rows: q50={num(kv['quote_age_min_quantiles_all']['0.5'],1)}m, q75={num(kv['quote_age_min_quantiles_all']['0.75'],1)}m, q95={num(kv['quote_age_min_quantiles_all']['0.95'],1)}m, q99={num(kv['quote_age_min_quantiles_all']['0.99'],1)}m; quote_age=0 share {pct(kv['quote_age_zero_share_all'])}.")
    L.append(f"- Stale quote (quote_age>0) share: scoring {pct(kv['scoring_stale_share'])}, early {pct(kv['early_stale_share'])}. Stale+model move >=1pp rows: total **{kv['model_change_rates_all_transitions']['stale_model_move_1pp_rows']}** of {kv['settled_rows']:,} (model changes >=1pp in {pct(kv['model_change_rates_all_transitions']['ge_1pp'])} of transitions); scoring **{kv['scoring_stale_model_move_1pp_rows']}**, early **{kv['early_stale_model_move_1pp_rows']}**. Stale-vs-model-move is too rare to power a gate.")
    ed = K["early_to_late_deviation"]
    L.append(f"- Early→scoring `model_p - mid` persistence: n={ed['n_matched']:,} matched, slope **{num(ed['dev_late_on_dev_early']['slope'],3)}** (95% CI [{num(ed['dev_late_on_dev_early']['slope_ci_lo'],3)}, {num(ed['dev_late_on_dev_early']['slope_ci_hi'],3)}]); fresh early slope {num(ed['slope_fresh_early']['slope'],3)}, stale early slope {num(ed['slope_stale_early']['slope'],3)}; |dev|>=2pp (n={ed['conditional_ge2pp_n']:,}) signed ratio {num(ed['conditional_ge2pp_signed_ratio'],3)}. Deviations largely persist rather than revert early→30m; model_p moves only {pct(kv['model_change_rates_all_transitions']['ge_1pp'])} of transitions.")
    L.append("")
    L.append("### 3. Candidate gates on Kalshi (ask=m raw price, model=model_p, hedge/haircut=0.758*mid + 0.242*model; fee-proxy ROI)")
    for label, key, gates in [
        ("Scoring 30m, threshold 2pp", "scoring_candidates", ["G0_ungated", "G1_fresh_quote", "G2_fresh60", "G3_haircut", "G4_fresh_haircut", "G5_spread05", "G6_fresh_spread05", "G7_fresh_haircut_spread05", "G8_spread02", "G9_fresh_spread02"]),
        ("Early 120m, threshold 2pp", "early_candidates", ["G0_ungated", "G1_fresh_quote", "G2_fresh60", "G3_haircut", "G4_fresh_haircut", "G5_spread05", "G6_fresh_spread05", "G7_fresh_haircut_spread05", "G8_spread02", "G9_fresh_spread02"]),
    ]:
        L.append(f"**{label}**")
        rows = []
        for g in gates:
            v = K[key]["0.02"]["gates"][g]
            rows.append([g, f"{v['n']:,}", pct(v["hit_rate"]), spct(v["mean_edge"]), spct(v["mean_blend_edge"]),
                         spct(v["roi_raw"]), spct(v["roi_fee_proxy"]), pp(v["clv_mid_minus_ask_mean"]), f"{v['clv_n']}"])
        L.append(table(["Gate", "n", "Hit", "Mean ask edge", "Mean haircut edge", "Raw ROI", "Fee ROI", "CLV mid-ask", "CLV n"], rows))
        L.append("")
    L.append("- All Kalshi scoring gates at threshold 2pp have negative point-estimate fee ROI (ungated -9.73%, fresh-only -14.90%, haircut -2.42%, fresh+haircut -4.83%). Early fresh+haircut is +1.02% fee ROI on n=486, but event-cluster CI [-17.83%, +19.69%], p=0.932, BH q=0.962; early fresh-only is +3.52% raw but -4.65% fee. Scoring haircut point estimates turn positive only at thresholds 3pp/5pp (+2.04%/+2.39% fee, n=774/249), with CIs crossing zero and BH q>0.87; these are exploratory noise, not an edge.")
    L.append("- `clv_mid_minus_ask` (mid minus ask, not true multi-book CLV) is mostly small/negative for scoring recipients, reinforcing that model-ask > edge slices do not buy below mid; gate CLV n is often tiny.")
    L.append("")
    L.append("## Multiplicity and robustness")
    L.append(f"- Test battery: **{len(M):,}** records including reversion, walk-forward calibration, historical gate lifts/levels, Kalshi calibration and Kalshi gate lifts/levels; BH and Holm computed within each family; 95% CIs use event/game + date cluster bootstrap (B=1000, seed 20261227).")
    sig_bh = [r for r in M if r.get("q_bh") is not None and r["q_bh"] <= 0.05]
    sig_holm = [r for r in M if r.get("p_holm") is not None and r["p_holm"] <= 0.05]
    L.append(f"- Cells with BH q<=0.05: **{len(sig_bh)}**; Holm <=0.05: **{len(sig_holm)}**. Significant cells are concentrated in: (a) strong reversion mean/absolute-reduction tests, (b) calibration improvements of consensus/blend over raw book and of blend over raw model, and (c) Kalshi negative ROI for fresh-only/worse-than-mid slices. No positive after-fee candidate gate survives multiplicity with a positive CI.")
    L.append("")
    L.append("## Limitations and data constraints")
    for x in limitations:
        L.append(f"- {x}")
    L.append("")
    L.append("## Recommendations")
    for i, x in enumerate(recommendations, 1):
        L.append(f"{i}. {x}")
    L.append("")
    L.append("## Artifacts and reproducibility")
    L.append("- Final: `research/freebuff_runs/gh029_gh_028.md`, `research/freebuff_runs/gh029_gh_028.json`")
    L.append("- Code: `research/freebuff_runs/gh029_gh_028.py` (runner), modules `research/freebuff_runs/gh029_work/gh029_lib.py`, `gh029_hist.py`, `gh029_holdout.py`, `gh029_run.py`, `gh029_report.py`; panel builder `gh029_build_panel.py`.")
    L.append("- Intermediates: `gh029_work/panel_*.parquet`, `gh029_work/gh029_results_raw.json`, `gh029_work/kalshi_settled_with_quotes.parquet` (compiled quote-age extract from `quote_time_log`; no quote_time_log mutation).")
    L.append("- Run: `python3 research/freebuff_runs/gh029_gh_028.py` (rebuilds read-only analyses and final report).")
    with open(OUT_MD, "w") as f:
        f.write("\n".join(L) + "\n")
    print("wrote", OUT_JSON, OUT_MD)


if __name__ == "__main__":
    main()
