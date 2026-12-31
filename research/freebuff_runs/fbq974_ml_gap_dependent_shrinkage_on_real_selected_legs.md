# FBQ-974: Gap-dependent shrinkage toward market on real selected Kalshi legs

Generated: 2026-12-31T02:02:23.552748+00:00. Research only; no bets, no trading APIs, no live changes, no SQLite writes.

## Verdict and strongest counterargument

- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Confidence: moderate-low.
- **Strongest counterargument first:** the market already prices the model gap; the recorded real selected legs sit at high asks (mean ~0.87) where p_cal is already ~equal to the ask, so any residual shrinkage gain on log-loss may be a tiny in-sample-style recalibration that does not beat fees, spread and selection costs on ROI. The Dec-2026 selected-leg panel also has only 15 ET dates and no recorded bid/spread, so the strict EDGE gate cannot be certified.

- Primary calibration gate (canonical Design B, shrink vs p_cal): passed=False (log-loss and Brier, date+game clustered CI upper < 0, BH/Holm <= 0.05).
- Historical NBA multi-season gate (shrink vs model_p): passed=True.
- Beats side_ask on both Brier and log-loss in F3 canonical: False.
- Fold direction consistency: True ([True, True, True]).
- ROI/EDGE gate: edge_possible=False, EDGE=False. B1_market_close and Kalshi mid closing benchmarks unavailable; spread<=0.05 unverifiable on the recorded panel; no maker-ROI claim (no maker_fill_simulator run).

## Data, coverage and guardrails

- **Real selected-leg panel** (`data/real_kalshi_combos.jsonl`, row_type=leg_grades, deduped across supersedes/corrects/regrade chains): 4478 graded legs, 15 ET dates (2026-12-01..2026-12-30), 2459 unique tickers, 173 unique tickets, 4478 rows linked to a placement timestamp. ET date parsed from Kalshi event ticker date code; 2026-11-28/29 excluded; void/unfinalized/DNP excluded. Rows carry recorded real Kalshi `side_ask`, `model_p`, `p_cal` and graded outcome.
- **Historical NBA multi-season panel** (`research/freebuff_runs/fs_parlay_legs.parquet`, NBA consensus_main, real-vig ask > fair, spread |ask-fair|<=0.05, one side per date/gid/player_key/market by larger model-minus-fair gap): 71891 rows, seasons ['2023-24', '2024-25', '2025-26'], 467 ET dates, 1272 games. model_p = norm.cdf(f_z) / 1-norm.cdf(f_z) per FBQ-952 because f_p_model is null for historical NBA. translated_main_fair used=0.
- **Historical NCAAB sensitivity** (book_game_contract real-vig proxy): 34130 rows, seasons ['2024-25', '2025-26'] (all candidate game lines, not selected tickets).
- **PBP feature source** (`research/feature_mart/pbp/`): NBA box 1111 played player-games over dates ['2026-12-20', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25', '2026-12-26']; matched 1645 real selected NBA legs on {'2026-12-23': 616, '2026-12-25': 508, '2026-12-26': 521}.
- **Guardrails:** zero-vig translated_main_fair not used; exact ceil taker fee = ceil(0.07*p*(1-p)*100)/100; ET dates from ticker/et_date columns; no Nov 28-29 fitting; same-game products not used as SGP ROI; no maker-ROI claim; odds_hist.db only verified read-only schema (events, prop_lines) and only the verified feature_mart parquet copies were read.

## Method

- **Primary test (preregistered):** canonical FBQ-911 Design B rolling-origin folds on the real selected-leg panel. Shrinkage model: g=|model_p - side_ask|, w(g)=sigmoid(a_sport + b*(g - train_mean_gap)), p_shrink = sigmoid(logit(ask) + w*(logit(p_cal) - logit(ask))). Parameters fitted by log-loss on each fold's earlier ET dates only. Compared with p_cal (primary), side_ask and model_p on Brier and log-loss with ET-date- and game-clustered 95% bootstrap CIs (2000 resamples).
- **Extended sensitivity:** expanding walk-forward over all 15 usable Dec-2026 dates (train strictly earlier dates, min 200 rows).
- **Historical folds:** NBA F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; frozen transfer fold train all 3 historical seasons -> test 2026-27 real selected NBA legs; NCAAB one fold train 2024-25 -> test 2025-26.
- **Multiple testing:** BH and Holm across all declared calibration cells plus all feature-discovery cells.

### F3 canonical Design B folds

| fold | train dates | test dates | train n | test n | b | mean w_model | p_cal logloss | shrink logloss | side_ask logloss |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 2026-12-03..2026-12-06 | 2026-12-07..2026-12-13 | 1039 | 468 | 16.493 | 0.183 | 0.5491 | 0.5130 | 0.4998 |
| 2 | 2026-12-03..2026-12-13 | 2026-12-14..2026-12-19 | 1507 | 521 | -0.436 | 0.006 | 0.3355 | 0.3353 | 0.3354 |
| 3 | 2026-12-03..2026-12-19 | 2026-12-21..2026-12-27 | 2028 | 1731 | -0.687 | 0.199 | 0.3781 | 0.3754 | 0.3761 |

### Canonical OOS calibration summary

n=2720, dates=9, games=405, hit=0.8625

| model | mean p | Brier | logloss | ECE |
|---|---:|---:|---:|---:|
| p_shrink | 0.8809 | 0.11598 | 0.39139 | 0.0184 |
| p_cal | 0.8767 | 0.11756 | 0.39933 | 0.0143 |
| model_p | 0.8892 | 0.11732 | 0.39603 | 0.0267 |
| side_ask | 0.8788 | 0.11564 | 0.38957 | 0.0191 |

### Canonical OOS paired differences (shrink minus baseline)

| contrast | n | delta | date CI | game CI | BH q | Holm |
|---|---:|---:|---|---|---:|---:|
| f3canonical_shrink_minus_p_cal_logloss | 2720 | -0.00794 | [-0.02283, -0.00007] | [-0.01706, +0.00063] | 0.14174730816409975 | 1.0 |
| f3canonical_shrink_minus_side_ask_logloss | 2720 | +0.00182 | [-0.00114, +0.00773] | [-0.00140, +0.00584] | 0.6174690432561497 | 1.0 |
| f3canonical_shrink_minus_model_p_logloss | 2720 | -0.00463 | [-0.01057, +0.00137] | [-0.01195, +0.00316] | 0.3225973220286409 | 1.0 |
| f3canonical_shrink_minus_p_cal_brier | 2720 | -0.00158 | [-0.00358, -0.00030] | [-0.00307, -0.00014] | 0.07154317578053078 | 0.7476261869065467 |
| f3canonical_shrink_minus_side_ask_brier | 2720 | +0.00034 | [-0.00031, +0.00150] | [-0.00040, +0.00111] | 0.6122652959234669 | 1.0 |
| f3canonical_shrink_minus_model_p_brier | 2720 | -0.00134 | [-0.00287, -0.00008] | [-0.00292, +0.00024] | 0.17824421122771947 | 1.0 |

- **Selection flips (canonical OOS):** 2720 legs; p_cal positive-edge=1565; shrink positive-edge=1585; flipped positive->nonpositive=0; flipped nonpositive->positive=20; mean |shift|=0.0222; mean w=0.159; corr(gap,w)=0.16976858461410207.

### Extended 15-date expanding WF (sensitivity)

n=4020, dates=13, games=582, hit=0.8510

| model | mean p | Brier | logloss | ECE |
|---|---:|---:|---:|---:|
| p_shrink | 0.8703 | 0.12181 | 0.40336 | 0.0193 |
| p_cal | 0.8649 | 0.12377 | 0.41196 | 0.0140 |
| model_p | 0.8831 | 0.12377 | 0.40935 | 0.0321 |
| side_ask | 0.8679 | 0.12122 | 0.40095 | 0.0197 |

| contrast | n | delta | date CI | game CI | BH q | Holm |
|---|---:|---:|---|---|---:|---:|
| extended_shrink_minus_p_cal_logloss | 4020 | -0.00860 | [-0.02071, -0.00199] | [-0.01657, -0.00144] | 0.03775889832861347 | 0.3908045977011494 |
| extended_shrink_minus_side_ask_logloss | 4020 | +0.00241 | [+0.00016, +0.00612] | [-0.00027, +0.00528] | 0.14601394954696564 | 1.0 |
| extended_shrink_minus_model_p_logloss | 4020 | -0.00599 | [-0.01106, -0.00118] | [-0.01405, +0.00162] | 0.2229654403567447 | 1.0 |
| extended_shrink_minus_p_cal_brier | 4020 | -0.00196 | [-0.00396, -0.00074] | [-0.00337, -0.00061] | 0.014110591762942059 | 0.14392803598200898 |
| extended_shrink_minus_side_ask_brier | 4020 | +0.00059 | [+0.00004, +0.00138] | [-0.00013, +0.00135] | 0.1791104447776112 | 1.0 |
| extended_shrink_minus_model_p_brier | 4020 | -0.00196 | [-0.00324, -0.00063] | [-0.00404, +0.00005] | 0.11994002998500748 | 1.0 |

- **Selection flips (extended 15 dates):** 4020 legs; p_cal positive-edge=2082; shrink positive-edge=2102; flipped positive->nonpositive=0; flipped nonpositive->positive=20; mean |shift|=0.0235.

### Fee-adjusted ROI diagnostics at real asks (diagnostic only; spread<=0.05 unverifiable)

| set | selection | n | dates | ROI | date CI | game CI | placebo ROI | diff CI(date) |
|---|---|---:|---:|---:|---|---|---:|---|
| canonical | shrink_edge_gt0 | 1585 | 8 | -0.0249 | [-0.0699, +0.0117] | [-0.0597, +0.0102] | -0.0595 | [-0.020183879436431733, 0.1304797308761887] |
| canonical | p_cal_edge_gt0 | 1565 | 7 | -0.0243 | [-0.0681, +0.0123] | [-0.0601, +0.0106] | -0.0564 | [-0.021821392265482496, 0.11711615082799841] |
| canonical | all_selected_legs_fee_adjusted | 2720 | 9 | -0.0311 | [-0.0636, -0.0035] | [-0.0558, -0.0072] | None | None |
| extended | shrink_edge_gt0 | 2102 | 12 | -0.0386 | [-0.0764, -0.0061] | [-0.0832, +0.0030] | -0.0461 | [-0.03843658641921251, 0.07517258129958196] |
| extended | p_cal_edge_gt0 | 2082 | 11 | -0.0383 | [-0.0814, -0.0051] | [-0.0804, +0.0023] | -0.0525 | [-0.030981327952955377, 0.0874690149926838] |
| extended | all_selected_legs_fee_adjusted | 4020 | 13 | -0.0330 | [-0.0539, -0.0137] | [-0.0591, -0.0070] | None | None |

## Historical NBA multi-season walk-forward

| fold | train n | test n | test dates | test games | b | mean w_model | model_p logloss | shrink logloss | ask logloss |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| hist_F1_train_2023-24_test_2024-25 | 22851 | 25166 | 162 | 439 | -0.227 | 0.881 | 0.72351 | 0.71594 | 0.68474 |
| hist_F2_train_2023-24_2024-25_test_2025-26 | 48017 | 23874 | 161 | 435 | -0.483 | 0.881 | 0.72101 | 0.71400 | 0.68577 |

Pooled OOS: n=49040, dates=323, games=874, hit=0.5013

| model | mean p | Brier | logloss | ECE |
|---|---:|---:|---:|---:|
| p_shrink | 0.5908 | 0.25818 | 0.71500 | 0.0899 |
| model_p | 0.5978 | 0.26068 | 0.72229 | 0.0973 |
| ask | 0.5334 | 0.24610 | 0.68524 | 0.0321 |
| fair | 0.4993 | 0.24512 | 0.68325 | 0.0050 |

| contrast | n | delta | date CI | game CI | BH q | Holm |
|---|---:|---:|---|---|---:|---:|
| hist_nba_shrink_minus_model_p_logloss | 49040 | -0.00729 | [-0.00800, -0.00668] | [-0.00788, -0.00675] | 0.002665333999666833 | 0.039980009995002494 |
| hist_nba_shrink_minus_ask_logloss | 49040 | +0.02976 | [+0.02655, +0.03343] | [+0.02679, +0.03306] | 0.002665333999666833 | 0.039980009995002494 |
| hist_nba_shrink_minus_fair_logloss | 49040 | +0.03175 | [+0.02815, +0.03575] | [+0.02845, +0.03548] | 0.002665333999666833 | 0.039980009995002494 |
| hist_nba_shrink_minus_model_p_brier | 49040 | -0.00250 | [-0.00265, -0.00236] | [-0.00263, -0.00236] | 0.002665333999666833 | 0.039980009995002494 |
| hist_nba_shrink_minus_ask_brier | 49040 | +0.01209 | [+0.01096, +0.01333] | [+0.01103, +0.01323] | 0.002665333999666833 | 0.039980009995002494 |
| hist_nba_shrink_minus_fair_brier | 49040 | +0.01306 | [+0.01173, +0.01451] | [+0.01180, +0.01440] | 0.002665333999666833 | 0.039980009995002494 |

### Frozen historical -> 2026-27 real selected NBA legs transfer

train n=71891, test n=3009, test dates=11, params a=2.000, b=-0.546

| contrast | n | delta | date CI | game CI | BH q | Holm |
|---|---:|---:|---|---|---:|---:|
| transfer2026_shrink_minus_p_cal_logloss | 3009 | +0.00099 | [-0.00208, +0.00393] | [-0.00350, +0.00579] | 0.7143796522791237 | 1.0 |
| transfer2026_shrink_minus_side_ask_logloss | 3009 | +0.00485 | [-0.00072, +0.01225] | [-0.00206, +0.01208] | 0.25987006496751625 | 1.0 |
| transfer2026_shrink_minus_model_p_logloss | 3009 | -0.00151 | [-0.00241, -0.00080] | [-0.00247, -0.00060] | 0.004997501249375312 | 0.04997501249375312 |
| transfer2026_shrink_minus_p_cal_brier | 3009 | +0.00060 | [-0.00028, +0.00185] | [-0.00049, +0.00174] | 0.3531567549558554 | 1.0 |
| transfer2026_shrink_minus_side_ask_brier | 3009 | +0.00181 | [+0.00020, +0.00436] | [-0.00001, +0.00380] | 0.10794602698650675 | 1.0 |
| transfer2026_shrink_minus_model_p_brier | 3009 | -0.00040 | [-0.00073, -0.00019] | [-0.00065, -0.00018] | 0.002665333999666833 | 0.039980009995002494 |

Flips: p_cal positive=1574, shrink positive=1787, positive->nonpositive=26; mean |shift|=0.0178.
ROI shrink edge>0: n=1787, dates=11, roi=-0.045392557958309.

## Historical NCAAB sensitivity (real-vig proxy, all candidate lines)

train 2024-25 n=17158 -> test 2025-26 n=16972; b=-0.494; mean w=0.880

| contrast | n | delta | date CI | game CI | BH q | Holm |
|---|---:|---:|---|---|---:|---:|
| hist_ncaab_shrink_minus_model_p_logloss | 16972 | -0.00638 | [-0.00721, -0.00564] | [-0.00690, -0.00588] | 0.002665333999666833 | 0.039980009995002494 |
| hist_ncaab_shrink_minus_ask_logloss | 16972 | +0.02645 | [+0.02231, +0.03098] | [+0.02314, +0.02987] | 0.002665333999666833 | 0.039980009995002494 |
| hist_ncaab_shrink_minus_fair_logloss | 16972 | +0.02850 | [+0.02362, +0.03382] | [+0.02446, +0.03256] | 0.002665333999666833 | 0.039980009995002494 |
| hist_ncaab_shrink_minus_model_p_brier | 16972 | -0.00245 | [-0.00275, -0.00219] | [-0.00265, -0.00227] | 0.002665333999666833 | 0.039980009995002494 |
| hist_ncaab_shrink_minus_ask_brier | 16972 | +0.01118 | [+0.00943, +0.01306] | [+0.00978, +0.01270] | 0.002665333999666833 | 0.039980009995002494 |
| hist_ncaab_shrink_minus_fair_brier | 16972 | +0.01214 | [+0.01008, +0.01434] | [+0.01042, +0.01391] | 0.002665333999666833 | 0.039980009995002494 |

## Mandatory autonomous feature discovery

All candidates invented from local PBP (`research/feature_mart/pbp/`) and locally verified feature_mart copies of read-only odds_hist.db tables; each WF-tested OOS and included in BH/Holm.

| candidate | family | status | n | dates | Brier delta | logloss delta | p_cons | BH q | Holm |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| pbp_starter_min_share_prior | pbp_nba_real_panel | tested | 1029 | 2 | +0.00410 | +0.01812 | 0.0010 | 0.002665333999666833 | 0.039980009995002494 |
| pbp_q1_share_prior | pbp_nba_real_panel | tested | 1029 | 2 | +0.00313 | +0.06327 | 0.4638 | 0.562143170838823 | 1.0 |
| pbp_bench_pts_share_prior | pbp_nba_real_panel | tested | 1029 | 2 | +0.00585 | +0.03121 | 0.0010 | 0.002665333999666833 | 0.039980009995002494 |
| pbp_usage_disp_prior | pbp_nba_real_panel | tested | 1029 | 2 | -0.00039 | -0.00176 | 0.5357 | 0.6122652959234669 | 1.0 |
| pbp_pace_plays_prior | pbp_nba_real_panel | tested | 1029 | 2 | -0.00084 | -0.00463 | 0.3058 | 0.3823088455772114 | 1.0 |
| pbp_stint_med_prior | pbp_nba_real_panel | tested | 1029 | 2 | -0.00035 | -0.00163 | 0.7136 | 0.7319417214469689 | 1.0 |
| odds_vig_mean | odds_hist_prop_lines_hist_nba | tested | 49040 | 323 | +0.00001 | +0.00002 | 0.5797 | 0.626713670191931 | 1.0 |
| odds_n_books | odds_hist_prop_lines_hist_nba | tested | 49040 | 323 | -0.00002 | -0.00005 | 0.2909 | 0.37529622285631375 | 1.0 |
| odds_line_sd | odds_hist_prop_lines_hist_nba | tested | 49040 | 323 | -0.00000 | -0.00000 | 0.9945 | 0.9945027486256871 | 1.0 |
| odds_snapshot_hrs | odds_hist_prop_lines_hist_nba | tested | 49040 | 323 | +0.00004 | +0.00008 | 0.1609 | 0.23839931885908897 | 1.0 |

Feature cells in BH/Holm family:
- pbp_starter_min_share_prior: p_cons=0.0010, BH q=0.002665333999666833, Holm=0.039980009995002494
- pbp_q1_share_prior: p_cons=0.4638, BH q=0.562143170838823, Holm=1.0
- pbp_bench_pts_share_prior: p_cons=0.0010, BH q=0.002665333999666833, Holm=0.039980009995002494
- pbp_usage_disp_prior: p_cons=0.5357, BH q=0.6122652959234669, Holm=1.0
- pbp_pace_plays_prior: p_cons=0.3058, BH q=0.3823088455772114, Holm=1.0
- pbp_stint_med_prior: p_cons=0.7136, BH q=0.7319417214469689, Holm=1.0
- odds_vig_mean: p_cons=0.5797, BH q=0.626713670191931, Holm=1.0
- odds_n_books: p_cons=0.2909, BH q=0.37529622285631375, Holm=1.0
- odds_line_sd: p_cons=0.9945, BH q=0.9945027486256871, Holm=1.0
- odds_snapshot_hrs: p_cons=0.1609, BH q=0.23839931885908897, Holm=1.0

Source columns recorded in metrics JSON under `prep_meta.pbp_features.feature_defs` and `prep_meta.hist_nba.odds_feature_defs`.

## Pass/fail gate and conclusion

- **Multiplicity:** 40 cells in BH/Holm family.
- **Verdict:** **NO EDGE**. EDGE requires positive fee-adjusted ROI with both clustered CI lower bounds > 0, BH/Holm <= 0.05, n >= 50 over >= 15 ET dates, consistent fold direction, beats B1_market_close and Kalshi mid, price-matched placebo, and verifiable spread<=0.05. B1_market_close/Kalshi mid and spread are unavailable on this real selected-leg panel, so no EDGE can be certified from this data.
- **Why no edge:** see the fold tables above; the primary log-loss/Brier gains do not clear both clustered CIs plus BH/Holm and/or do not beat the ask.
- **Next branches (2):** (1) capture bid/spread and closing mid for real selected legs to verify the spread<=0.05 gate and test against B1_market_close; (2) test an explicit selection-threshold variant (only take legs with positive shrunk edge above fee) on forward dates.

## Artifacts

- Script: `research/freebuff_runs/fbq974_ml_gap_dependent_shrinkage_on_real_selected_legs.py` (prep/run/finalize modes)
- Metrics JSON: `research/freebuff_runs/fbq974_ml_gap_dependent_shrinkage_on_real_selected_legs.json`
- Preregistration: `research/freebuff_runs/fbq974_preregistration.json`
- OOS predictions kept only if EDGE or DEPLOYABLE FIX (per brief); otherwise deleted.
- Intermediate compact panels and prediction dumps were deleted after finalization (rebuild with --prep).
