# FBQ-977: One preregistered equal-weight composite of FBQ-921/965 BH survivors, forward-tested

Research run: 2026-12-30. Research only. Read-only derived inputs only (parquet/JSONL/parent JSONs); no SQLite database opened or changed; no bets, RFQs, trading APIs, recorders, live models/processes, or port 8787 touched. All new files are inside `research/freebuff_runs/`.

## 1. Verdict and strongest counterargument

- **Verdict: INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False). Confidence: high that no certifiable EDGE exists in the available sample; moderate-high for NO EDGE on the secondary F3/historical evaluations; primary forward test is **INCONCLUSIVE** because only 1 settled ET date after the parent's last scored date exists (needs >=15).
- **Strongest counterargument first:** the market likely already prices the three BH survivor mechanisms (near-tip calibration slope, tail-fade favorite, high-band favorite premium), and exact taker fees plus the bid-ask spread exceed any small remaining residual. Literally weighting 44 survivors makes the composite 77% a single high-band indicator (34/44 cells), so the composite cannot rescue weak within-band calibration and can only improve log-loss through a train-fitted intercept/slope recalibration. On F3 NCAAB-moneyline/results joined rows B1_market_close is unavailable (0 matched; book snapshots end 2026-12-26), so the B1 leg of the EDGE gate cannot be certified.
- **Global multiplicity:** 42 tests in this study's global ledger; BH q<=0.05: 0 (beneficial 0); Holm<=0.05: 0 (beneficial 0); min BH q=0.09302; min Holm q=0.41860.
- **EDGE cells meeting ALL gates:** 0 ([]); DEPLOYABLE score cells: 0 ([]). Primary forward dates: 1 (<15 -> INCONCLUSIVE).

## 2. Preregistration and frozen composite

- Preregistration JSON written before touching post-cutoff outcomes: `research/freebuff_runs/fbq977_preregistration.json`.
- Parent: FBQ-921/965 combined ledger **562 tests**, cumulative BH survivors **44**, Holm survivors **0**. The 44 survivors collapse into: **HB high-band** 34 row-selection cells (17 FBQ-904 + 17 FBQ-965 P2 versions; ask in [0.85,0.95]); **CAL model_edge** 8 FBQ-910 cells (mid/late/final30 calibration-edge and raw-edge rules on game moneylines); **TAIL tail_fade** 2 cells (FBQ-910 and FBQ-965 P1 favorite-side late-window T=0.20 rule).
- Frozen score: **S44(row) = (1/44) * sum of all 44 survivor row-selection indicators** (exact equal weight 1/44 per survivor). Frozen probability model: anchored 2-parameter logistic recalibration `logit(p_comp) = logit(p_market) + b0 + b1*(S44 - mean_train_S44)` fitted by Newton-Raphson on fold-train rows only; slope fixed to 0 when train support is <50 rows or S44 has no variance.
- Live windows use latest-pregame `minutes_to_tip`: mid [60,180), late (0,60), final30 (0,30); historical panels without mtt treat moneyline rows as late. Real executable asks for ROI, exact `ceil(0.07*p*(1-p)*100)/100` taker fee, spread<=0.05, DNP/void excluded, translated_main_fair never read.

## 3. Data audits and coverage

- F3 base panel (full): 67455 settled side rows / 33736 tickers; eligible after spread<=0.05 & ask 0.05..0.99: 61630 rows / 31651 tickers on 22 ET dates (2026-12-03..2026-12-27). Full F3 coverage gate = True.
- Post-cutoff extension from quote_time_log joined to results.jsonl: rows 6945 (valid 6945) on ET dates ['2026-12-28', '2026-12-29']; settled dates are only 2026-12-28 (reserve diagnostic) and 2026-12-29 (primary). 2026-12-30+ games are not yet settled in results.jsonl (latest fetched_at 2026-12-30T02:26:56-08:00).
- Historical real-vig panels (fs_parlay_legs; consensus_main NBA, book_contract NFL/NHL, book_game_contract NCAAB; spread proxy |ask-fair|<=0.05): 313850 rows, 590 dates; translated_main_fair rows=0; high-band rows mostly NCAAB 2024-25 (933) and 2025-26 (940).
- Candidate feature sources: `data/lake/lake.duckdb` tables `nba_player_box` (95,556 played rows seasons 2024..2027 extracted) and `nba_team_box` (8,904 rows); `research/feature_mart/pbp/nba_player_box.parquet` (1,306 rows, Dec-20..26) and `nba_stints.parquet` (3,890 rows). Columns recorded in JSON `feature_discovery.source_columns`.

## 4. Primary forward test (ET dates >= 2026-12-29)

- Training: F3 dates <= 2026-12-27 (61630 rows, 22 dates); calibration train ML rows=759; composite model params: {"label": "primary", "n_train": 61630, "mean_train_S": 0.1796715737613028, "sd_train_S": 0.32533873698036575, "train_S_support_rows": 30167, "b0": 0.0015906226045937378, "b1": 0.027723502458387513, "slope_fitted": true, "train_dates": 22}.
- Test window: ['2026-12-29'] -> **n_dates=1 (<15)**, n_rows=4934, n_games=79, S44 support rows=2461 (high-band 1079, tail 13, cal 2461).
- Primary paired log-loss delta (p_comp - mid, negative better): **-0.000042** (ET-date CI [-4.183831117899202e-05, -4.183831117899202e-05], game CI [-0.00015233730917933033, 6.876093519343685e-05], p_raw=1.0000); mean logloss p_comp=0.41023 vs mid=0.41027; Brier delta=-0.000008 (CI [-8.23919090364449e-06, -8.23919090364449e-06]).
- Primary ROI cell: {"n": 0, "roi": null, "ci_date": [null, null], "p_raw": 1.0}.
- Primary status: **INCONCLUSIVE** (preregistered rule: n_dates < 15 -> INCONCLUSIVE). Reserve 2026-12-28 diagnostic reported separately: rows=2011, S44 support=990, logloss delta=-0.000024.

## 5. Dec-2026 F3 canonical Design B execution check

Folds: train 12-03..06 -> test 12-07..13; train 12-03..13 -> test 12-14..19; train 12-03..19 -> test 12-21..27. Fit only on each fold's earlier training dates; no Nov 28-29 fit.

| fold | n_test | dates | delta logloss vs mid | delta Brier vs mid | b0 | b1 | S44 train support |
|---|---|---|---|---|---|---|---|
| fold1 | 19914 | 7 | 0.000001 | 0.000000 | 0.0001 | -0.0087 | 8473 |
| fold2 | 11593 | 5 | -0.000013 | -0.000003 | 0.0015 | 0.0203 | 15603 |
| fold3 | 18235 | 6 | 0.000002 | 0.000002 | 0.0024 | 0.0336 | 21196 |

- Pooled OOS: n_rows=49742, n_dates=18, n_games=738, S44 support=28335 (high-band 10769, tail 96, cal 23806).
- Pooled log-loss delta vs Kalshi mid: **-0.000002** (date CI [-1.3549190075357201e-05, 9.97871021791281e-06], game CI [-2.8808299284723512e-05, 2.6015307289243497e-05], p_raw=0.3908); Brier delta=-0.000000; mean logloss p_comp=0.42115 vs mid=0.42115; selected-subset (S44>0) logloss delta=0.000009.
- B1_market_close: 0 matched rows (B1_market_close not available for F3 NCAAB-moneyline/results joined rows (FBQ-910 audit: 0 NCAAB mid/late B1 matches; book snapshots end 2026-12-26).).
- ROI cell: n=0, roi=NA, date CI=[None, None], game CI=[None, None], p_raw=1.0000; placebo=null.
- Historical frozen transfer to F3 Design B OOS rows: model={"label": "F3_transfer_hist", "n_train": 313850, "mean_train_S": 0.005009920778600084, "sd_train_S": 0.06230117199043449, "train_S_support_rows": 3004, "b0": 0.001216252519684951, "b1": 0.24689960722882331, "slope_fitted": true, "train_dates": 590}; n_rows=49742, support=13826 (cal 12716, tail 96, hb 10769); logloss delta=0.000307 (CI [0.0001373055704509342, 0.0004608010850552245]); Brier delta=0.000058.

## 6. Historical multi-season expanding walk-forward

- Coverage: 313850 real-vig rows, 590 ET dates; by sport/season: {'NBA|2023-24': 49218, 'NBA|2024-25': 50293, 'NBA|2025-26': 47668, 'NCAAB|2024-25': 34261, 'NCAAB|2025-26': 33867, 'NFL|2023-24': 23473, 'NFL|2024-25': 26215, 'NFL|2025-26': 29029, 'NHL|2023-24': 7587, 'NHL|2024-25': 6057, 'NHL|2025-26': 6182}. Moneyline rows=22184, high-band rows=1894.

| fold | train seasons | test season | n_train | n_test | dates | S44 support (hb/cal/tail) | delta logloss vs fair | delta Brier vs fair | ROI n | ROI |
|---|---|---|---|---|---|---|---|---|---|---|
| F1_train2023-24_test2024-25 | ['2023-24'] | 2024-25 | 80278 | 116826 | 200 | 1522 (935/0/1154) | -0.000000 | 0.000000 | 0 | NA |
| F2_train2023-24_2024-25_test2025-26 | ['2023-24', '2024-25'] | 2025-26 | 197104 | 116746 | 198 | 1463 (940/0/1240) | -0.000018 | -0.000004 | 1 | 11.55% |

- F1_train2023-24_test2024-25 params: b0=0.0014, b1=0.0000, slope_fitted=False, ML train rows=0; by sport: {"NBA": {"n": 50293, "n_dates": 162, "delta_logloss_vs_fair": 3.2753875267651506e-07, "n_S44_support": 1, "n_hb": 1, "n_cal": 0, "n_tail": 0}, "NCAAB": {"n": 34261, "n_dates": 151, "delta_logloss_vs_fair": 1.7355390797408813e-07, "n_S44_support": 1520, "n_hb": 933, "n_cal": 0, "n_tail": 1154}, "NFL": {"n": 26215, "n_dates": 51, "delta_logloss_vs_fair": -1.0609353363729998e-06, "n_S44_support": 1, "n_hb": 1, "n_cal": 0, "n_tail": 0}, "NHL": {"n": 6057, "n_dates": 96, "delta_logloss_vs_fair": 4.808884740307534e-07, "n_S44_support": 0, "n_hb": 0, "n_cal": 0, "n_tail": 0}}.
- F2_train2023-24_2024-25_test2025-26 params: b0=0.0015, b1=0.2300, slope_fitted=True, ML train rows=11213; by sport: {"NBA": {"n": 47668, "n_dates": 161, "delta_logloss_vs_fair": 1.3224105498781357e-07, "n_S44_support": 0, "n_hb": 0, "n_cal": 0, "n_tail": 0}, "NCAAB": {"n": 33867, "n_dates": 147, "delta_logloss_vs_fair": -6.387359660007169e-05, "n_S44_support": 1463, "n_hb": 940, "n_cal": 0, "n_tail": 1240}, "NFL": {"n": 29029, "n_dates": 48, "delta_logloss_vs_fair": 1.1960210802784452e-07, "n_S44_support": 0, "n_hb": 0, "n_cal": 0, "n_tail": 0}, "NHL": {"n": 6182, "n_dates": 92, "delta_logloss_vs_fair": 1.543786177672596e-07, "n_S44_support": 0, "n_hb": 0, "n_cal": 0, "n_tail": 0}}.

## 7. Mandatory autonomous feature discovery (strict WF OOS, BH/Holm)

- Historical NBA props (fs_nba_base): audit {"fs_nba_base_rows": 73943, "feature_coverage": {"F_LAKE_MIN_CV10": 72692, "F_LAKE_3PA_SHARE10": 72692, "F_LAKE_USAGE_SHARE10": 72692, "F_LAKE_FT_RATE10": 72692, "F_LAKE_STARTER_RATE10": 72692, "F_LAKE_OPP_PACE10": 72841}, "rows_joined_lake": 73943, "baseline": "nv_over (real-vig fair) else po; y=over; ET date_et"}.

| candidate | fold | n_train | n_test | dates | b1 (per SD) | delta logloss vs nv_over | delta Brier |
|---|---|---|---|---|---|---|---|
| F_LAKE_MIN_CV10 | F1 | 23537 | 25228 | 162 | -0.01850 | -0.000426 | -0.000207 |
| F_LAKE_MIN_CV10 | F2 | 48765 | 23927 | 161 | -0.01251 | -0.000561 | -0.000275 |
| F_LAKE_3PA_SHARE10 | F1 | 23537 | 25228 | 162 | -0.00927 | -0.000470 | -0.000229 |
| F_LAKE_3PA_SHARE10 | F2 | 48765 | 23927 | 161 | -0.01397 | -0.000571 | -0.000280 |
| F_LAKE_USAGE_SHARE10 | F1 | 23537 | 25228 | 162 | -0.00574 | -0.000406 | -0.000196 |
| F_LAKE_USAGE_SHARE10 | F2 | 48765 | 23927 | 161 | 0.00862 | -0.000576 | -0.000282 |
| F_LAKE_FT_RATE10 | F1 | 23537 | 25228 | 162 | -0.02883 | -0.000342 | -0.000165 |
| F_LAKE_FT_RATE10 | F2 | 48765 | 23927 | 161 | -0.01383 | -0.000394 | -0.000191 |
| F_LAKE_STARTER_RATE10 | F1 | 23537 | 25228 | 162 | -0.00282 | -0.000425 | -0.000206 |
| F_LAKE_STARTER_RATE10 | F2 | 48765 | 23927 | 161 | 0.01004 | -0.000602 | -0.000294 |
| F_LAKE_OPP_PACE10 | F1 | 23610 | 25256 | 162 | -0.01723 | -0.000371 | -0.000181 |
| F_LAKE_OPP_PACE10 | F2 | 48866 | 23975 | 161 | -0.00330 | -0.000514 | -0.000250 |

- F3 PBP candidates audit: {"f3_nba_prop_rows": 31576, "overlap_dates": ["2026-12-21", "2026-12-22", "2026-12-23", "2026-12-25", "2026-12-26"], "coverage": {"F_PBP_Q4_SHARE": 8510, "F_PBP_STINT_AVG": 8510}}.
- F_PBP_Q4_SHARE: pooled n=7313, dates=4 ['2026-12-22', '2026-12-23', '2026-12-25', '2026-12-26'], delta logloss vs mid=0.000001 (date CI [-8.529224864248442e-08, 3.261672555416385e-06], p_raw=0.8870), delta Brier=0.000000; per-date [{"date": "2026-12-22", "n_test": 628, "n_train": 1197, "b0": 0.0019026840358612003, "b1_per_sd": -0.0018300251246414945, "delta_logloss_vs_mid": -3.863174947862387e-07}, {"date": "2026-12-23", "n_test": 3438, "n_train": 1825, "b0": 0.0020286236438839134, "b1_per_sd": -0.0015344608054578927, "delta_logloss_vs_mid": 1.1446555792480274e-07}, {"date": "2026-12-25", "n_test": 1388, "n_train": 5263, "b.
- F_PBP_STINT_AVG: pooled n=7313, dates=4 ['2026-12-22', '2026-12-23', '2026-12-25', '2026-12-26'], delta logloss vs mid=0.000001 (date CI [-1.1430140165156138e-07, 1.5697082636459225e-06], p_raw=0.9502), delta Brier=0.000000; per-date [{"date": "2026-12-22", "n_test": 628, "n_train": 1197, "b0": 0.0018999070551173323, "b1_per_sd": 0.0004466095992392567, "delta_logloss_vs_mid": -3.814714036836333e-07}, {"date": "2026-12-23", "n_test": 3438, "n_train": 1825, "b0": 0.0020432032195364324, "b1_per_sd": 0.0005695928479005955, "delta_logloss_vs_mid": 7.020066310671599e-07}, {"date": "2026-12-25", "n_test": 1388, "n_train": 5263, "b0":.

## 8. Multiplicity ledger and gate audit

- Global test ledger: **42** tests; families={"primary_forward": 2, "reserve_diagnostic": 1, "f3_designB": 2, "f3_designB_support": 1, "f3_transfer_hist": 2, "historical_wf": 5, "historical_wf_vs_placebo": 1, "feature_hist": 24, "feature_f3_pbp": 4}; BH q<=0.05=0 (beneficial 0); Holm<=0.05=0 (beneficial 0); min BH q=0.09302; min Holm q=0.41860.
- Gate booleans: {"primary_forward_dates_ge_15": false, "primary_forward_n_dates": 1, "primary_forward_status": "INCONCLUSIVE", "evaluated_secondary_f3_designB": true, "evaluated_historical_wf": true, "f3_full_coverage_15dates_23klegs": true, "f3_coverage_evidence": "f3_panel 67,455 settled side rows / 33,736 tickers / 22 ET dates 2026-12-03..27; FBQ-911 audit 22 dates, 33,724 joined legs", "design_B_folds_3": true, "no_nov28_29_fit": true, "translated_main_fair_used": 0, "exact_ceil_taker_fee": true, "spread_le_005": true, "et_slate_date_joins": true, "b1_market_close_available_for_f3_ncaab_results_join": false, "edge_cells": [], "deploy_cells": [], "EDGE": false, "DEPLOYABLE_FIX": false}.
- Positive point-estimate ROI/diff cells: 2.
  - FBQ-977|HIST|F2_train2023-24_2024-25_test2025-26|roi: est=11.55%, n=1, dates=1, ci_date=[0.11548894159710732, 0.11548894159710732], ci_game=[0.11548894159710732, 0.11548894159710732], p_raw=1.0000, q_bh=1.0000, q_holm=1.0000.
  - FBQ-977|HIST|F2_train2023-24_2024-25_test2025-26|roi|minus_placebo: est=111.55%, n=1, dates=1, ci_date=[1.1154889415971074, 1.1154889415971074], ci_game=[1.1154889415971074, 1.1154889415971074], p_raw=1.0000, q_bh=1.0000, q_holm=1.0000.
- Score delta tests: 40; beneficial BH score cells: 0.

## 9. Guardrails, artifacts, next branches

- Guardrails: research only; no SQLite opened; translated_main_fair_used=0; exact ceil taker fee; spread<=0.05; ET slate dates from America/New_York (no UTC date slicing); no Nov 28-29 fitting; no maker-ROI claim (no shadow-quote fill-conditional sim run; maker claims not made); no bets/trading APIs/live processes touched; no git commit/push; target reports untracked, no tracked report overwritten; preds CSV kept only if EDGE or DEPLOYABLE FIX (preds_csv_kept=False).
- Artifacts: `research/freebuff_runs/fbq977_ml_single_composite_of_bh_survivors_forward_test.{py,json,md}`, preregistration `research/freebuff_runs/fbq977_preregistration.json`; compact input extracts deleted or left only as small non-prediction work files.
- **Why no EDGE:** the primary forward window has only 1 settled ET date (<15 gate) so it is INCONCLUSIVE; secondary F3 Design B pooled log-loss delta and ROI/placebo results show no certifiable edge, historical WF has almost no composite support outside NCAAB high-band/moneyline rows, feature candidates fail BH/Holm, and B1 close is unavailable for the F3 NCAAB subset. The strongest counterargument against any residual edge remains fees + spread + market pricing.
- **Next branches (2):** (1) wait for >=15 new settled post-cutoff ET dates and run the frozen S44 primary test unchanged on those dates with full quote_time_log+results coverage and B1 close collection restored; (2) test a single executable high-ask favorite moneyline / NCAAB game-winner calibration cell on new untouched dates with a real-vig B1 close feed and a fill-conditional maker simulation before any ROI claim.
