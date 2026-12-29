# FBQ-603 ZINB/hurdle equation for zero-heavy props (NBA 3PM, NHL points, NFL WR/TE yards)

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## Verdict reasons
- Kalshi-mid arm NOT_ESTIMABLE on F1/F2 (no historical Kalshi quotes); EDGE and DEPLOYABLE_FIX require beating Kalshi mid OOS, so gate cannot pass.
- Formal B1 cells beating real-vig close after BH q<=0.05: 0/24.
- F3 (Dec-2026) model scoring skipped: conjunctive gate already fails on F1/F2 Kalshi mid.
- NFL WR/TE yards has NO Dec-2026 F3 prop Kalshi quotes (only NFL game/spread/total series).
- Maker arm not claimed; shadow_sim.parquet has no NFL rows, so no maker-ROI/EDGE claim.

## Data and guardrails
- Source: fs_parlay_legs.parquet (YES side, consensus_main/book_contract); real-vig legs=35,556; translated_main_fair used=0; synthetic fair==ask used=0; Nov 28-29 excluded.
- Over semantics check: hit == (actual > line) agrees on 1.0000 of rows.
- Kalshi mid historical: NOT_ESTIMABLE.
- Features: prior-game-only windows (ROWS ... PRECEDING, current game excluded) from fs_nba_base / fs_nhl_dataset / fs_nfl_dataset; legs = fs_parlay_legs YES side real-vig; min prior games=3.
- Spec v2: zero-part now includes the prior-window scoring rate (v1 zero-part used only availability/ice-time features and was miscalibrated: NBA AUC 0.52, logloss worse than constant).
- Join NBA: legs=17,073 feature-matched=17,073 (rate 1.0); legs actual agrees with source stat on 1.0.
- Join NHL: legs=5,277 feature-matched=5,277 (rate 1.0); legs actual agrees with source stat on 1.0.
- Join NFL: legs=16,359 feature-matched=16,359 (rate 1.0); legs actual agrees with source stat on 1.0.

## Walk-forward, OOS mean loss delta vs B1 (fair), clustered 95% CI

| cell | fold | variant | metric | model | B1 | delta | 95% CI | p (1s) | BH q | beats B1 |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA_tpm_3PM | F1 | HURDLE | logloss | 0.7059 | 0.6696 | +0.03625 | [+0.02962, +0.04323] | 1.000 | 1.000 | False |
| NBA_tpm_3PM | F1 | HURDLE | brier | 0.2551 | 0.2386 | +0.01645 | [+0.01342, +0.01951] | 1.000 | 1.000 | False |
| NBA_tpm_3PM | F1 | STACK_RESID | logloss | 0.6696 | 0.6696 | -0.00000 | [-0.00000, +0.00000] | 0.108 | 0.686 | False |
| NBA_tpm_3PM | F1 | STACK_RESID | brier | 0.2386 | 0.2386 | +0.00000 | [-0.00000, +0.00000] | 0.736 | 1.000 | False |
| NBA_tpm_3PM | F2 | HURDLE | logloss | 0.6950 | 0.6730 | +0.02205 | [+0.01605, +0.02815] | 1.000 | 1.000 | False |
| NBA_tpm_3PM | F2 | HURDLE | brier | 0.2502 | 0.2401 | +0.01012 | [+0.00699, +0.01320] | 1.000 | 1.000 | False |
| NBA_tpm_3PM | F2 | STACK_RESID | logloss | 0.6730 | 0.6730 | -0.00000 | [-0.00000, +0.00000] | 0.483 | 1.000 | False |
| NBA_tpm_3PM | F2 | STACK_RESID | brier | 0.2401 | 0.2401 | +0.00000 | [-0.00000, +0.00000] | 0.958 | 1.000 | False |
| NHL_points | F1 | HURDLE | logloss | 0.6838 | 0.6788 | +0.00501 | [-0.00471, +0.01482] | 0.854 | 1.000 | False |
| NHL_points | F1 | HURDLE | brier | 0.2453 | 0.2429 | +0.00232 | [-0.00212, +0.00710] | 0.848 | 1.000 | False |
| NHL_points | F1 | STACK_RESID | logloss | 0.6779 | 0.6788 | -0.00085 | [-0.00535, +0.00333] | 0.352 | 1.000 | False |
| NHL_points | F1 | STACK_RESID | brier | 0.2425 | 0.2429 | -0.00041 | [-0.00242, +0.00166] | 0.353 | 1.000 | False |
| NHL_points | F2 | HURDLE | logloss | 0.6794 | 0.6769 | +0.00252 | [-0.00820, +0.01295] | 0.685 | 1.000 | False |
| NHL_points | F2 | HURDLE | brier | 0.2434 | 0.2420 | +0.00143 | [-0.00379, +0.00625] | 0.718 | 1.000 | False |
| NHL_points | F2 | STACK_RESID | logloss | 0.6745 | 0.6769 | -0.00238 | [-0.00662, +0.00175] | 0.119 | 0.686 | False |
| NHL_points | F2 | STACK_RESID | brier | 0.2409 | 0.2420 | -0.00109 | [-0.00315, +0.00092] | 0.143 | 0.686 | False |
| NFL_rec_yds_WRTE | F1 | HURDLE | logloss | 0.7236 | 0.6850 | +0.03858 | [+0.02453, +0.05286] | 1.000 | 1.000 | False |
| NFL_rec_yds_WRTE | F1 | HURDLE | brier | 0.2632 | 0.2460 | +0.01720 | [+0.01039, +0.02375] | 1.000 | 1.000 | False |
| NFL_rec_yds_WRTE | F1 | STACK_RESID | logloss | 0.6860 | 0.6850 | +0.00102 | [-0.00119, +0.00304] | 0.848 | 1.000 | False |
| NFL_rec_yds_WRTE | F1 | STACK_RESID | brier | 0.2465 | 0.2460 | +0.00050 | [-0.00059, +0.00155] | 0.842 | 1.000 | False |
| NFL_rec_yds_WRTE | F2 | HURDLE | logloss | 0.7161 | 0.6923 | +0.02384 | [+0.01056, +0.03762] | 1.000 | 1.000 | False |
| NFL_rec_yds_WRTE | F2 | HURDLE | brier | 0.2602 | 0.2496 | +0.01063 | [+0.00392, +0.01691] | 1.000 | 1.000 | False |
| NFL_rec_yds_WRTE | F2 | STACK_RESID | logloss | 0.6917 | 0.6923 | -0.00056 | [-0.00128, +0.00014] | 0.059 | 0.686 | False |
| NFL_rec_yds_WRTE | F2 | STACK_RESID | brier | 0.2493 | 0.2496 | -0.00028 | [-0.00063, +0.00005] | 0.057 | 0.686 | False |

## Fold sizes and stack weights

| cell | fold | train legs | train games (dedup) | test legs | test games | test dates | pos train n | stack g | fit ok |
|---|---|---|---|---|---|---|---|---|---|
| NBA_tpm_3PM | F1 | 4703 | 4703 | 5613 | 429 | 158 | 3455 | 0.0 | True |
| NBA_tpm_3PM | F2 | 10316 | 10316 | 5263 | 423 | 157 | 7531 | 0.0 | True |
| NHL_points | F1 | 1161 | 832 | 1325 | 95 | 95 | 437 | 0.45 | True |
| NHL_points | F2 | 2486 | 2145 | 1399 | 91 | 91 | 1089 | 0.4 | True |
| NFL_rec_yds_WRTE | F1 | 4819 | 1436 | 5159 | 190 | 49 | 1324 | 0.15 | True |
| NFL_rec_yds_WRTE | F2 | 9978 | 3089 | 5973 | 195 | 48 | 2822 | 0.05 | True |

## F3 (Dec-2026) coverage audit (no model scoring)

| sport | series | tickers quoted | tickers settled | ET dates (all) | ET dates (settled) | legs spread<=0.05 |
|---|---|---|---|---|---|---|
| NBA | KXNBA3PT | 6558 | 3539 | 18 | 16 | 3511 |
| NBA | KXNBAAST | 5002 | 2625 | 18 | 17 | 2603 |
| NBA | KXNBAGAME | 264 | 0 | 20 | 0 | 0 |
| NBA | KXNBAPTS | 5806 | 3535 | 18 | 16 | 3505 |
| NBA | KXNBAREB | 6343 | 3840 | 18 | 17 | 3793 |
| NBA | KXNBASPREAD | 4059 | 0 | 19 | 0 | 0 |
| NBA | KXNBATOTAL | 3567 | 0 | 19 | 0 | 0 |
| NCAAB | KXNCAAMBGAME | 1554 | 426 | 20 | 19 | 427 |
| NCAAB | KXNCAAMBSPREAD | 10371 | 6595 | 19 | 19 | 6140 |
| NCAAB | KXNCAAMBTOTAL | 12730 | 7558 | 19 | 19 | 6791 |
| NFL | KXNFLGAME | 78 | 0 | 12 | 0 | 0 |
| NFL | KXNFLSPREAD | 1002 | 0 | 12 | 0 | 0 |
| NFL | KXNFLTOTAL | 741 | 0 | 12 | 0 | 0 |
| NHL | KXNHLGAME | 288 | 0 | 20 | 0 | 0 |
| NHL | KXNHLPTS | 5356 | 2123 | 16 | 14 | 2121 |
| NHL | KXNHLSPREAD | 576 | 0 | 20 | 0 | 0 |
| NHL | KXNHLTOTAL | 1296 | 0 | 20 | 0 | 0 |

## Not executed / limits
- Kalshi mid on F1/F2 and F3 ZINB scoring: not run (see verdict reasons).
- No maker-priced ROI/EDGE claim; shadow_sim fill-conditional sim not run (no NFL rows; no claim to price).
- NFL 2020-2025 folds not available: priced legs cover 2023-24..2025-26 only.
- Hurdle form (logistic zero + truncated NB2/gamma); no separate structural-zero ZINB fit.
- Creative candidate-variable invention (t2735u) not executed beyond pre-registered feature sets.
- Standalone hurdle probabilities are miscalibrated (NBA/NFL logloss worse than a constant predictor); only the residual-stacked variant is near B1, and its weight g shrinks to ~0 on NBA.
- Forking-path caveat: spec v1 (zero-part without scoring rate) was run first and showed the same F1/F2 pattern; v2 was chosen after diagnosing v1 miscalibration on F1 test (2024-25). F2 results were visible in the v1 run, so no F2-based selection was intended but it is not a clean holdout.
- NFL WR3/TE2 depth-chart filter not available: universe is all WR/TE real-vig legs.
- Leakage audit: v1 NFL f_route was verified equal to the same-game route_proxy (100% of legs) and f_target_share/f_snap were of unverified provenance; v2 rebuilds all features from prior-game windows only.
