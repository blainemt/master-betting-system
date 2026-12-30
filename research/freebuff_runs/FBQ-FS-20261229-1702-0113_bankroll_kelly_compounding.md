# FBQ-FS-20261229-1702-0113 — bankroll_kelly_compounding walk-forward (ALL sports)

**Verdict: NO EDGE / NOT DEPLOYABLE (research only, fail-closed). EDGE=False.**
**Generated:** 2026-12-29  |  **Cutoff:** all data slate_date <= 2026-12-26  |  **Bootstrap B:** 400 (date/game cluster)  |  **Variants:** 12 (11 strategy/selection + 1 calibration diagnostic)

Scope: hypothesis family `bankroll_kelly_compounding` (ALL sports; intake untested audit rows: 15; best variant so far: None). New predeclared variants test walk-forward calibrated fractional Kelly (G1), exact $1-integer two-phase/bold/fixed discrete bankroll (G2), drawdown hysteresis ratchet (G3), cross-sport daily co-movement/allocation (G4), epistemic-width shrunk / regime / CVaR-capped live-model Kelly (G5), block-diagonal game-cluster risk-unit cap across $25-$10k regimes (G6), near-miss rung lines and inverse NO side (G7), online bankroll-weighted ensemble with bankruptcy pruning (G8), venue-halt drawdown stress (G9), plus baselines B0/B1 and OOS ask-band calibration (CAL). Research only: no bets/orders/trading APIs, no live model edits (`game_model.py`, `picks.py` untouched), no SQLite/DB opened, no credential reads, no git commit/push. All new files are under `research/freebuff_runs/`.

## 1. Bottom line

- **Zero certified edges.** 325 ledger rows (268 formal strategy cells + 33 calibration/diagnostic cells) across 12 variants; **0 formal cells pass BH q <= 0.05** and **0 pass Holm**. 54 formal strategy cells had a positive point statistic; best positive cell: G2_two_phase_discrete ALL F3 bold_tp_B025 stat=0.0193 (n=21, p=0.002, q=0.111).
- **Real-ask taker environment is negative-EV.** Flat-$1 post-fee all-leg ROI (B0): F1 -9.88% (n=108366); F2 -9.82% (n=109252); F3 -8.66% (n=57416). Every Kelly/fixed/bold policy sizes or abstains against this negative post-fee drift.
- **G1 walk-forward calibrated Kelly:** binned-calibrated edge selection is OOS negative in every fold — SEL_ROI F1 -37.48% (n=1085); F2 -6.40% (n=1349); F3 -10.56% (n=9355); Kelly f=0.5 mean daily log wealth F1 -0.02488; F2 -0.00272; F3 -0.01468.
- **G2 discrete two-phase/bold play:** 24 ALL-sport policy x stake cells; 13 end ruined (terminal < $1). Best point cell F3 bold_tp_B025 stat=0.0193 (terminal=37.4700, q=0.111); no certified edge.
- **G3 drawdown hysteresis ratchet:** paired RATCHET-minus-STATIC mean daily log diffs ALL F1 0.00412 (p=0.005, q=0.111); ALL F2 0.00519 (p=0.005, q=0.111); ALL F3 0.00000 (p=1.000, q=1.000); NBA F3 0.00000 (p=1.000, q=1.000); NCAAB F3 0.00000 (p=1.000, q=1.000); NHL F3 0.00000 (p=1.000, q=1.000); F3 drawdown never reaches the 20% trigger on the 12/21-date test windows, and no ratchet cell survives BH/Holm.
- **G4 cross-sport allocation:** daily cross-sport return correlations are mixed (avg pairwise test corr 0.097 F1, -0.045 F2; see JSON). NEG_PRUNE falls back to cash when no sport has positive train return (stat 0); its paired diff vs POOL is +0.0049 in F1/F2/F3test (p=0.005, q=0.111, not certified after BH) and is cash avoidance, not an edge. INV_VOL/EQUAL do not beat POOL.
- **G5 epistemic/regime/CVaR live-model Kelly (F3test):** ALL-sport mean daily log wealth: E0_unshrunk -0.0082 (p=0.960); E1_shrink_l1 -0.0049 (p=0.805); E2_shrink_l5 -0.0070 (p=0.908); E3_regime_vol -0.0047 (p=0.796); E4_cvar_cap -0.0025 (p=0.868); no policy passes BH/Holm.
- **G6 game-cluster cap across bankroll regimes (F3test):** IND-minus-CLUSTER_CAP paired diffs IND_minus_CLUSTER_B025 0.0000 (p=0.713); IND_minus_CLUSTER_B0100 -0.0014 (p=0.603); IND_minus_CLUSTER_B01000 0.0021 (p=0.559); IND_minus_CLUSTER_B010000 0.0005 (p=0.893); IND_minus_CLUSTER_B0=1000 0.0011 (p=0.364); IND_minus_CLUSTER_B0=1000 0.0094 (p=0.040); IND_minus_CLUSTER_B0=1000 0.0010 (p=0.544); within-game F3fit outcome ICC=0.0909; no cell survives BH/Holm.
- **G7 near-miss lines and inverse side:** OOS real-ask post-fee ROI by rung role (main = YES ask closest to 0.5, near-miss = adjacent line): F1 main yes -12.13% (n=5759); F1 main no -7.14% (n=5759); F1 near_miss yes -10.71% (n=6895); F1 near_miss no -8.99% (n=6895); F2 main yes -16.17% (n=4821); F2 main no -4.12% (n=4821); F2 near_miss yes -13.67% (n=5922); F2 near_miss no -5.85% (n=5922); F3 main yes -8.78% (n=7034); F3 main no -5.80% (n=7034); F3 near_miss yes -10.36% (n=10581); F3 near_miss no -6.41% (n=10581). All negative; paired near-minus-main gap diffs F1 yes 0.0044 (p=0.190); F1 no -0.0098 (p=0.005); F2 yes 0.0061 (p=0.090); F2 no -0.0080 (p=0.035); F3 yes 0.0012 (p=0.778); F3 no -0.0032 (p=0.474). Exact same-ticker inverse YES/NO has hit sum = 1 by construction and both sides are post-fee negative (diagnostic only, not a tradable edge).
- **G8 online ensemble with bankruptcy pruning (F3test):** ALL-sport mean daily log ENS_equal 0.0051 (p=0.357); SINGLE_modelp -0.0082 (p=0.960); SINGLE_market 0.0000 (p=1.000); ENS_online_bankroll 0.0051 (p=0.319); no certified edge.
- **G9 venue-halt stress (diagnostic, F3test):** base terminal $1,000 start -> $951.08 (maxDD 0.0489); halt scenarios: NBA med terminal $946.28 (extra DD 0.0048); NCAAB med terminal $951.82 (extra DD -0.0007); NHL med terminal $954.11 (extra DD -0.0030); ALL med terminal $972.76 (extra DD -0.0115). Halt impact on median terminal wealth and drawdown is small and mixed in this 12-date test (positive median terminal delta = halt ends with more money); risk-governance diagnostic only, not an edge.

## 2. Pre-registered design, data coverage and guardrails

- Splits: T0 train 2023-24 (fit only), F1 test 2024-25, F2 test 2025-26, F3 Dec-2026 real-Kalshi holdout. Static rules have no fitted parameters; fitted variants use strictly prior seasons, and F3 fitted variants fit on F3fit dates <= 2026-12-11 (9 ET dates) and test on F3test dates >= 2026-12-12 (12 ET dates). F3 full-panel static diagnostics use all 21 ET dates.
- **CoS-064 synthetic-ask ban:** historical sources are real-vig `book_contract` / `book_game_contract` / `gh029_nba`; `translated_main_fair` zero-vig rows are never read. `fair_eq_ask_rate = 0.0` (yes) / 0.0` (no). F3 uses real Kalshi yes/no asks from quote_time_log-derived legs.
- **ET slate dates + full F3 coverage:** F3 dates are America/New_York game dates converted from UTC in staging; independent streaming audit of `quote_time_log` + `results.jsonl` gives gate `f3_global_gate_15dates_23klegs = true`.
- **No maker claim:** all ROI/EDGE metrics are taker-only with exact cent-rounded Kalshi fee `ceil(0.07*p*(1-p)*100)/100`; no maker/synthetic fill claim, so no `maker_fill_simulator` claim is made.
- **Compute offload (CoS-108):** full variant sweep ran on Agent37 Tier 2 via `agent37_runner.py run-batch` (memory 8 GB); local box only staged lightweight inputs, ran the streaming coverage audit, and finalized logs/report.
- **No DB / no bets / no live edits; new files only under research/freebuff_runs/.**

### Data coverage

| split | side rows | date range |
|---|---:|---|
| T0 | 77,530 | 2023-09-07..2024-04-18 |
| F1 | 108,366 | 2024-09-05..2025-04-17 |
| F2 | 109,252 | 2025-09-04..2026-04-16 |
| F3fit | 22,518 | 2026-12-03..2026-12-11 |
| F3test | 34,898 | 2026-12-12..2026-12-26 |

- Unified legs: 176,282; F3 panel: 28,708 legs, 21 ET dates, 946 games; F3 by sport {'NBA': 14484, 'NCAAB': 11828, 'NHL': 2396}; model_p coverage on F3 legs 0.9053.
- **Split coverage caveats:** NCAAB has no T0 (2023-24) rows — historical NCAAB coverage starts in F1 (2024-25) — so the F1 binned calibration falls back to the global 10c-bin phat for NCAAB while F2/F3 use sport-specific NCAAB bins. F3 model_p is absent on 2026-12-19 (0 rows), so F3test model_p variants use 11 active dates.
- Coverage audit: 35005 settled results; f3_global={'n_snapshots': 621, 'matched_pregame_leg_rows': 1019232, 'n_et_dates': 21, 'date_min': '2026-12-03', 'date_max': '2026-12-26', 'f3_global_gate_15dates_23klegs': True}.

## 3. Calibration (real asks; OOS hit vs ask, Brier, post-fee ROI)

| split | side | ask band | n | dates | mean ask | hit | hit-ask pp | Brier ask | ROI post-fee |
|---|---|---|---|---|---|---|---|---|---|
| F1 | yes | 001-20 | 26 | 16 | 0.1492 | 0.0385 | -11.08 | 0.0479 | -80.12% |
| F1 | yes | 20-35 | 1317 | 128 | 0.2882 | 0.2764 | -1.19 | 0.2010 | -8.09% |
| F1 | yes | 35-65 | 48102 | 198 | 0.5253 | 0.4861 | -3.92 | 0.2489 | -11.04% |
| F1 | yes | 65-80 | 2851 | 196 | 0.7098 | 0.6871 | -2.26 | 0.2130 | -5.67% |
| F1 | yes | 80-99 | 1887 | 155 | 0.8850 | 0.8659 | -1.91 | 0.1130 | -3.48% |
| F1 | no | 001-20 | 875 | 123 | 0.1481 | 0.0811 | -6.70 | 0.0781 | -50.51% |
| F1 | no | 20-35 | 2310 | 169 | 0.2819 | 0.2320 | -4.99 | 0.1774 | -23.33% |
| F1 | no | 35-65 | 47898 | 198 | 0.5259 | 0.5030 | -2.29 | 0.2480 | -8.02% |
| F1 | no | 65-80 | 2493 | 189 | 0.7019 | 0.6863 | -1.56 | 0.2137 | -4.75% |
| F1 | no | 80-99 | 607 | 85 | 0.8216 | 0.7183 | -10.33 | 0.2109 | -14.37% |
| F2 | yes | 001-20 | 7 | 7 | 0.1457 | 0.1429 | -0.29 | 0.1361 | +30.70% |
| F2 | yes | 20-35 | 206 | 103 | 0.3216 | 0.3010 | -2.06 | 0.2086 | -11.77% |
| F2 | yes | 35-65 | 50297 | 196 | 0.5257 | 0.4779 | -4.78 | 0.2493 | -12.65% |
| F2 | yes | 65-80 | 2468 | 189 | 0.7072 | 0.6633 | -4.39 | 0.2224 | -8.70% |
| F2 | yes | 80-99 | 1648 | 141 | 0.8912 | 0.8750 | -1.62 | 0.1062 | -3.12% |
| F2 | no | 001-20 | 972 | 131 | 0.1453 | 0.0854 | -5.99 | 0.0804 | -47.45% |
| F2 | no | 20-35 | 1713 | 144 | 0.2797 | 0.2370 | -4.27 | 0.1806 | -20.31% |
| F2 | no | 35-65 | 50006 | 196 | 0.5271 | 0.5132 | -1.39 | 0.2477 | -6.32% |
| F2 | no | 65-80 | 1920 | 188 | 0.6826 | 0.6682 | -1.43 | 0.2207 | -4.89% |
| F2 | no | 80-99 | 15 | 15 | 0.8633 | 0.8667 | 0.34 | 0.1269 | -0.23% |
| F3 | yes | 001-20 | 12597 | 21 | 0.1155 | 0.1034 | -1.21 | 0.0909 | -17.14% |
| F3 | yes | 20-35 | 5044 | 21 | 0.2687 | 0.2468 | -2.18 | 0.1847 | -13.16% |
| F3 | yes | 35-65 | 1996 | 21 | 0.4873 | 0.4860 | -0.13 | 0.2387 | -4.52% |
| F3 | yes | 65-80 | 3334 | 21 | 0.7419 | 0.7448 | 0.29 | 0.1887 | -1.83% |
| F3 | yes | 80-99 | 5737 | 21 | 0.8906 | 0.8792 | -1.14 | 0.1039 | -2.54% |
| F3 | no | 001-20 | 5427 | 21 | 0.1256 | 0.1163 | -0.93 | 0.1007 | -15.26% |
| F3 | no | 20-35 | 3584 | 21 | 0.2693 | 0.2497 | -1.96 | 0.1863 | -12.38% |
| F3 | no | 35-65 | 1984 | 21 | 0.5175 | 0.5035 | -1.40 | 0.2384 | -6.85% |
| F3 | no | 65-80 | 4687 | 21 | 0.7420 | 0.7480 | 0.61 | 0.1865 | -1.46% |
| F3 | no | 80-99 | 13026 | 21 | 0.9025 | 0.8930 | -0.95 | 0.0933 | -2.24% |

F3 live model_p calibration (real asks, exact fee):

| split | n | dates | mean ask | hit | hit-model pp | Brier ask | Brier model_p | ECE model_p |
|---|---|---|---|---|---|---|---|---|
| F3fit | 21294 | 9 | 0.5096 | 0.5000 | 0.00 | 0.1293 | 0.1347 | 0.0125 |
| F3test | 30684 | 11 | 0.5098 | 0.5000 | 0.00 | 0.1329 | 0.1384 | 0.0156 |
| F3 | 51978 | 20 | 0.5097 | 0.5000 | 0.00 | 0.1314 | 0.1369 | 0.0126 |

## 4. Variant summary (all tested variants counted)

| variant | cells | formal | q<=.05 | certified | best sport | best period | best type | best band | best stat | p |
|---|---|---|---|---|---|---|---|---|---|---|
| B0_all_legs_flat1 | 14 | 14 | 0 | False | NBA | F3 | TAKER_ROI | ALL01-99 | -0.0797 | 1.000 |
| B1_fixed2_bankroll | 14 | 14 | 0 | False | NFL | F1 | BANKROLL_LOGW | fixed2 | -0.0021 | 1.000 |
| CAL_oos_ask_band | 33 | 0 | 0 | False | ALL | F2 | CALIBRATION | 001-20 | 0.3070 | 0.382 |
| G1_calibrated_kelly | 56 | 56 | 0 | False | NBA | F2 | SEL_ROI | ALL01-99 | 0.0342 | 0.357 |
| G2_two_phase_discrete | 48 | 39 | 0 | False | ALL | F3 | BANKROLL_LOGW | bold_tp_B025 | 0.0193 | 0.002 |
| G3_drawdown_ratchet | 18 | 18 | 0 | False | ALL | F2 | RATCHET_DIFF | RATCHET_minus_STATIC | 0.0052 | 0.005 |
| G4_cross_sport_allocation | 24 | 21 | 0 | False | ALL | F2 | ALLOC_DIFF | NEG_PRUNE_minus_POOL | 0.0049 | 0.005 |
| G5_epistemic_shrunk_kelly | 24 | 24 | 0 | False | NHL | F3test | SEL_ROI | ALL01-99 | 0.0089 | 0.419 |
| G6_block_diagonal_regime | 22 | 21 | 0 | False | NCAAB | F3test | POLICY_DIFF | IND_minus_CLUSTER_B0=1000 | 0.0094 | 0.040 |
| G7_near_miss_inverse | 51 | 48 | 0 | False | ALL | F2 | PAIRED_HIT_DIFF | ALL01-99 | 0.0528 | 0.005 |
| G8_ensemble_bankruptcy | 17 | 13 | 0 | False | NCAAB | F3test | BANKROLL_LOGW | ENS_online_bankroll | 0.0114 | 0.120 |
| G9_venue_halt_stress | 4 | 0 | 0 | False | NBA | F3test | VENUE_HALT_STRESS | halt_from_date | 0.0048 | n/a |

## 5. Baselines (real asks, exact fees)

### B0_all_legs_flat1 — flat-$1 taker ROI post-fee on all real-ask leg sides

| sport | period | n | dates | ROI | CI lo | CI hi | p | q_BH | formal |
|---|---|---|---|---|---|---|---|---|---|
| ALL | F1 | 108366 | 198 | -0.0988 | -0.1006 | -0.0971 | 1.000 | 1.000 | True |
| NBA | F1 | 41964 | 161 | -0.0999 | -0.1013 | -0.0985 | 1.000 | 1.000 | True |
| NFL | F1 | 27134 | 49 | -0.0974 | -0.1005 | -0.0945 | 1.000 | 1.000 | True |
| NCAAB | F1 | 33252 | 149 | -0.0999 | -0.1047 | -0.0953 | 1.000 | 1.000 | True |
| NHL | F1 | 6016 | 95 | -0.0920 | -0.0972 | -0.0866 | 1.000 | 1.000 | True |
| ALL | F2 | 109252 | 196 | -0.0982 | -0.0996 | -0.0969 | 1.000 | 1.000 | True |
| NBA | F2 | 41164 | 157 | -0.0992 | -0.1007 | -0.0978 | 1.000 | 1.000 | True |
| NFL | F2 | 29168 | 48 | -0.0982 | -0.0997 | -0.0971 | 1.000 | 1.000 | True |
| NCAAB | F2 | 32796 | 145 | -0.0969 | -0.1003 | -0.0938 | 1.000 | 1.000 | True |
| NHL | F2 | 6124 | 91 | -0.0982 | -0.1042 | -0.0931 | 1.000 | 1.000 | True |
| ALL | F3 | 57416 | 21 | -0.0866 | -0.0976 | -0.0770 | 1.000 | 1.000 | True |
| NBA | F3 | 28968 | 18 | -0.0797 | -0.0980 | -0.0594 | 1.000 | 1.000 | True |
| NCAAB | F3 | 23656 | 19 | -0.0933 | -0.1134 | -0.0684 | 1.000 | 1.000 | True |
| NHL | F3 | 4792 | 15 | -0.0952 | -0.1419 | -0.0494 | 1.000 | 1.000 | True |

### B1_fixed2_bankroll — 2% fixed fraction, integer contracts, B0=$1000

| period | positions | dates | mean daily log | CI lo | CI hi | p | q_BH | note |
|---|---|---|---|---|---|---|---|---|
| F1 | 15125 | 198 | -0.0100 | -0.0119 | -0.0078 | 1.000 | 1.000 | terminal=139.2326 maxDD=0.8608 ruin=False reach100=True reach1000=True |
| F2 | 13781 | 196 | -0.0113 | -0.0138 | -0.0089 | 1.000 | 1.000 | terminal=108.7423 maxDD=0.8913 ruin=False reach100=True reach1000=True |
| F3 | 4658 | 21 | -0.0051 | -0.0093 | -0.0002 | 0.978 | 1.000 | terminal=899.0400 maxDD=0.1045 ruin=False reach100=True reach1000=True |

## 6. New variants — detailed OOS results

`mean_daily_log` is average daily log-wealth growth over the test dates (includes 0 on no-bet days); ROI stats are flat-$1 post-fee taker ROI unless noted. Full rows are in the ledger CSV.

### G1_calibrated_kelly — walk-forward binned-calibrated edge-gated fractional Kelly

| period | type | band | n | stat | CI lo | CI hi | p | q_BH | note |
|---|---|---|---|---|---|---|---|---|---|
| F1 | SEL_ROI | ALL01-99 | 1085 | -0.3748 | -0.4524 | -0.2747 | 1.000 | 1.000 | mean_ask=0.2869 hit=0.2359 gap_pp=-5.09 brier_ask=0.1115 roi_ci_date=[ |
| F1 | BANKROLL_LOGW | kelly_f0.25 | 1085 | -0.01238 | -0.01586 | -0.00888 | 1.000 | 1.000 | terminal=86.1351 maxDD=0.9176 ruin=False reach100=True reach1000=True  |
| F1 | BANKROLL_LOGW | kelly_f0.5 | 1002 | -0.02488 | -0.03340 | -0.01701 | 1.000 | 1.000 | terminal=7.2529 maxDD=0.9961 ruin=False reach100=True reach1000=True n |
| F1 | BANKROLL_LOGW | kelly_f1.0 | 594 | -0.03938 | -0.05033 | -0.02910 | 1.000 | 1.000 | terminal=0.4109 maxDD=0.9996 ruin=True reach100=True reach1000=True n_ |
| F2 | SEL_ROI | ALL01-99 | 1349 | -0.0640 | -0.1164 | -0.0167 | 0.998 | 1.000 | mean_ask=0.5944 hit=0.5789 gap_pp=-1.54 brier_ask=0.1993 roi_ci_date=[ |
| F2 | BANKROLL_LOGW | kelly_f0.25 | 1349 | -0.00141 | -0.00378 | 0.00128 | 0.870 | 1.000 | terminal=759.1088 maxDD=0.4381 ruin=False reach100=True reach1000=True |
| F2 | BANKROLL_LOGW | kelly_f0.5 | 1349 | -0.00272 | -0.00681 | 0.00164 | 0.890 | 1.000 | terminal=586.2833 maxDD=0.6455 ruin=False reach100=True reach1000=True |
| F2 | BANKROLL_LOGW | kelly_f1.0 | 1349 | -0.00454 | -0.00933 | 0.00036 | 0.953 | 1.000 | terminal=410.4783 maxDD=0.7654 ruin=False reach100=True reach1000=True |
| F3 | SEL_ROI | ALL01-99 | 9355 | -0.1056 | -0.1408 | -0.0811 | 1.000 | 1.000 | mean_ask=0.5203 hit=0.5059 gap_pp=-1.44 brier_ask=0.1353 roi_ci_date=[ |
| F3 | BANKROLL_LOGW | kelly_f0.25 | 5117 | -0.01402 | -0.01924 | -0.00918 | 1.000 | 1.000 | terminal=845.1300 maxDD=0.1549 ruin=False reach100=True reach1000=True |
| F3 | BANKROLL_LOGW | kelly_f0.5 | 5159 | -0.01468 | -0.02003 | -0.01090 | 1.000 | 1.000 | terminal=838.4500 maxDD=0.1616 ruin=False reach100=True reach1000=True |
| F3 | BANKROLL_LOGW | kelly_f1.0 | 5186 | -0.01586 | -0.02243 | -0.01066 | 1.000 | 1.000 | terminal=826.6500 maxDD=0.1734 ruin=False reach100=True reach1000=True |

### G2_two_phase_discrete — exact $1-integer discrete bankroll ($10/$25/$100)

| period | policy/B0 | positions | dates | mean daily log | CI lo | CI hi | p | q_BH | note |
|---|---|---|---|---|---|---|---|---|---|
| F1 | flat1_B010 | 50 | 28 | -0.0170 | -0.0283 | -0.0056 | 1.000 | 1.000 | terminal=0.3461 maxDD=0.9667 ruin=True reach100=False reach1000=False  |
| F1 | fixed2_B010 | 96 | 76 | -0.0118 | -0.0194 | -0.0035 | 0.998 | 1.000 | terminal=0.9716 maxDD=0.9126 ruin=True reach100=False reach1000=False  |
| F1 | bold_tp_B010 | 8 | 8 | -0.0150 | -0.0486 | 0.0077 | 0.800 | n/a | terminal=0.5113 maxDD=0.9489 ruin=True reach100=False reach1000=False  |
| F1 | flat1_B025 | 253 | 67 | -0.0210 | -0.0365 | -0.0067 | 0.998 | 1.000 | terminal=0.3896 maxDD=0.9844 ruin=True reach100=False reach1000=False  |
| F1 | fixed2_B025 | 245 | 133 | -0.0160 | -0.0266 | -0.0048 | 0.998 | 1.000 | terminal=1.0524 maxDD=0.9586 ruin=False reach100=False reach1000=False |
| F1 | bold_tp_B025 | 8 | 8 | -0.0205 | -0.0656 | 0.0083 | 0.800 | n/a | terminal=0.4348 maxDD=0.9826 ruin=True reach100=False reach1000=False  |
| F1 | flat1_B0100 | 1342 | 124 | -0.0290 | -0.0480 | -0.0102 | 0.998 | 1.000 | terminal=0.3194 maxDD=0.9968 ruin=True reach100=True reach1000=False n |
| F1 | fixed2_B0100 | 1133 | 198 | -0.0131 | -0.0197 | -0.0061 | 0.998 | 1.000 | terminal=7.5433 maxDD=0.9290 ruin=False reach100=True reach1000=False  |
| F2 | flat1_B010 | 433 | 139 | -0.0179 | -0.0406 | 0.0051 | 0.935 | 1.000 | terminal=0.2996 maxDD=0.9825 ruin=True reach100=False reach1000=False  |
| F2 | fixed2_B010 | 124 | 93 | -0.0124 | -0.0196 | -0.0053 | 1.000 | 1.000 | terminal=0.8753 maxDD=0.9197 ruin=True reach100=False reach1000=False  |
| F2 | bold_tp_B010 | 8 | 8 | -0.0195 | -0.0852 | 0.0171 | 0.621 | n/a | terminal=0.2177 maxDD=0.9972 ruin=True reach100=False reach1000=False  |
| F2 | flat1_B025 | 456 | 79 | -0.0218 | -0.0401 | -0.0040 | 0.995 | 1.000 | terminal=0.3465 maxDD=0.9892 ruin=True reach100=False reach1000=False  |
| F2 | fixed2_B025 | 387 | 155 | -0.0170 | -0.0255 | -0.0084 | 1.000 | 1.000 | terminal=0.8849 maxDD=0.9673 ruin=True reach100=False reach1000=False  |
| F2 | bold_tp_B025 | 390 | 33 | -0.0237 | -0.0891 | 0.0117 | 0.696 | 1.000 | terminal=0.2380 maxDD=0.9979 ruin=True reach100=True reach1000=False n |
| F2 | flat1_B0100 | 1868 | 154 | -0.0292 | -0.0463 | -0.0142 | 1.000 | 1.000 | terminal=0.3245 maxDD=0.9968 ruin=True reach100=True reach1000=False n |
| F2 | fixed2_B0100 | 1688 | 196 | -0.0108 | -0.0172 | -0.0049 | 1.000 | 1.000 | terminal=11.9811 maxDD=0.9099 ruin=False reach100=True reach1000=False |
| F3 | flat1_B010 | 146 | 21 | -0.0407 | -0.0778 | -0.0029 | 0.980 | 1.000 | terminal=4.2500 maxDD=0.6304 ruin=False reach100=False reach1000=False |
| F3 | fixed2_B010 | 101 | 21 | -0.0632 | -0.0891 | -0.0264 | 1.000 | 1.000 | terminal=2.6500 maxDD=0.7797 ruin=False reach100=False reach1000=False |
| F3 | bold_tp_B010 | 21 | 21 | 0.0186 | 0.0177 | 0.0199 | 0.002 | 0.111 | terminal=14.7900 maxDD=0.0000 ruin=False reach100=False reach1000=Fals |
| F3 | flat1_B025 | 364 | 21 | -0.0069 | -0.0310 | 0.0175 | 0.728 | 1.000 | terminal=21.6400 maxDD=0.2836 ruin=False reach100=False reach1000=Fals |
| F3 | fixed2_B025 | 177 | 21 | -0.0053 | -0.0237 | 0.0117 | 0.716 | 1.000 | terminal=22.3900 maxDD=0.2197 ruin=False reach100=False reach1000=Fals |
| F3 | bold_tp_B025 | 21 | 21 | 0.0193 | 0.0184 | 0.0206 | 0.002 | 0.111 | terminal=37.4700 maxDD=0.0000 ruin=False reach100=False reach1000=Fals |
| F3 | flat1_B0100 | 1179 | 21 | -0.0072 | -0.0209 | 0.0087 | 0.830 | 1.000 | terminal=85.8900 maxDD=0.1579 ruin=False reach100=True reach1000=False |
| F3 | fixed2_B0100 | 554 | 21 | -0.0011 | -0.0107 | 0.0082 | 0.601 | 1.000 | terminal=97.7900 maxDD=0.1097 ruin=False reach100=True reach1000=False |

### G3_drawdown_ratchet — fixed-2% vs 20%/10% drawdown hysteresis ratchet

| sport | period | type | band | stat | CI lo | CI hi | p | q_BH | formal |
|---|---|---|---|---|---|---|---|---|---|
| ALL | F1 | BANKROLL_LOGW | STATIC | -0.00996 | -0.01192 | -0.00776 | 1.000 | 1.000 | True |
| ALL | F1 | BANKROLL_LOGW | RATCHET | -0.00584 | -0.00719 | -0.00454 | 1.000 | 1.000 | True |
| ALL | F1 | RATCHET_DIFF | RATCHET_minus_STATIC | 0.00412 | 0.00312 | 0.00524 | 0.005 | 0.111 | True |
| ALL | F2 | BANKROLL_LOGW | STATIC | -0.01132 | -0.01378 | -0.00892 | 1.000 | 1.000 | True |
| ALL | F2 | BANKROLL_LOGW | RATCHET | -0.00613 | -0.00743 | -0.00478 | 1.000 | 1.000 | True |
| ALL | F2 | RATCHET_DIFF | RATCHET_minus_STATIC | 0.00519 | 0.00400 | 0.00634 | 0.005 | 0.111 | True |
| ALL | F3 | BANKROLL_LOGW | STATIC | -0.00507 | -0.00934 | -0.00019 | 0.978 | 1.000 | True |
| ALL | F3 | BANKROLL_LOGW | RATCHET | -0.00507 | -0.00934 | -0.00019 | 0.978 | 1.000 | True |
| ALL | F3 | RATCHET_DIFF | RATCHET_minus_STATIC | 0.00000 | 0.00000 | 0.00000 | 1.000 | 1.000 | True |
| NBA | F3 | BANKROLL_LOGW | STATIC | -0.00427 | -0.00648 | -0.00183 | 1.000 | 1.000 | True |
| NBA | F3 | BANKROLL_LOGW | RATCHET | -0.00427 | -0.00648 | -0.00183 | 1.000 | 1.000 | True |
| NBA | F3 | RATCHET_DIFF | RATCHET_minus_STATIC | 0.00000 | 0.00000 | 0.00000 | 1.000 | 1.000 | True |
| NCAAB | F3 | BANKROLL_LOGW | STATIC | -0.00499 | -0.00933 | -0.00029 | 0.983 | 1.000 | True |
| NCAAB | F3 | BANKROLL_LOGW | RATCHET | -0.00499 | -0.00933 | -0.00029 | 0.983 | 1.000 | True |
| NCAAB | F3 | RATCHET_DIFF | RATCHET_minus_STATIC | 0.00000 | 0.00000 | 0.00000 | 1.000 | 1.000 | True |
| NHL | F3 | BANKROLL_LOGW | STATIC | -0.00598 | -0.00933 | -0.00293 | 1.000 | 1.000 | True |
| NHL | F3 | BANKROLL_LOGW | RATCHET | -0.00598 | -0.00933 | -0.00293 | 1.000 | 1.000 | True |
| NHL | F3 | RATCHET_DIFF | RATCHET_minus_STATIC | 0.00000 | 0.00000 | 0.00000 | 1.000 | 1.000 | True |

### G4_cross_sport_allocation — daily multi-sport allocation and co-movement

| period | type | rule | n | stat | CI lo | CI hi | p | q_BH | formal |
|---|---|---|---|---|---|---|---|---|---|
| F1 | PORTFOLIO_LOGW | POOL | 108366 | -0.00489 | -0.00502 | -0.00476 | 1.000 | 1.000 | True |
| F1 | PORTFOLIO_LOGW | EQUAL | 108366 | -0.00489 | -0.00502 | -0.00475 | 1.000 | 1.000 | True |
| F1 | ALLOC_DIFF | EQUAL_minus_POOL | 198 | 0.00000 | -0.00005 | 0.00005 | 0.938 | 1.000 | True |
| F1 | PORTFOLIO_LOGW | INV_VOL | 108366 | -0.00489 | -0.00499 | -0.00475 | 1.000 | 1.000 | True |
| F1 | ALLOC_DIFF | INV_VOL_minus_POOL | 198 | 0.00000 | -0.00008 | 0.00007 | 0.988 | 1.000 | True |
| F1 | PORTFOLIO_LOGW | NEG_PRUNE | 108366 | 0.00000 | 0.00000 | 0.00000 | 1.000 | 1.000 | True |
| F1 | ALLOC_DIFF | NEG_PRUNE_minus_POOL | 198 | 0.00489 | 0.00474 | 0.00501 | 0.005 | 0.111 | True |
| F2 | PORTFOLIO_LOGW | POOL | 109252 | -0.00492 | -0.00500 | -0.00483 | 1.000 | 1.000 | True |
| F2 | PORTFOLIO_LOGW | EQUAL | 109252 | -0.00494 | -0.00505 | -0.00480 | 1.000 | 1.000 | True |
| F2 | ALLOC_DIFF | EQUAL_minus_POOL | 196 | -0.00002 | -0.00007 | 0.00004 | 0.539 | 1.000 | True |
| F2 | PORTFOLIO_LOGW | INV_VOL | 109252 | -0.00493 | -0.00501 | -0.00484 | 1.000 | 1.000 | True |
| F2 | ALLOC_DIFF | INV_VOL_minus_POOL | 196 | -0.00001 | -0.00005 | 0.00002 | 0.459 | 1.000 | True |
| F2 | PORTFOLIO_LOGW | NEG_PRUNE | 109252 | 0.00000 | 0.00000 | 0.00000 | 1.000 | 1.000 | True |
| F2 | ALLOC_DIFF | NEG_PRUNE_minus_POOL | 196 | 0.00492 | 0.00484 | 0.00500 | 0.005 | 0.111 | True |
| F3test | PORTFOLIO_LOGW | POOL | 34898 | -0.00484 | -0.00572 | -0.00397 | 1.000 | 1.000 | True |
| F3test | PORTFOLIO_LOGW | EQUAL | 34898 | -0.00516 | -0.00618 | -0.00430 | 1.000 | 1.000 | True |
| F3test | ALLOC_DIFF | EQUAL_minus_POOL | 12 | -0.00032 | -0.00083 | 0.00014 | 0.214 | 1.000 | True |
| F3test | PORTFOLIO_LOGW | INV_VOL | 34898 | -0.00499 | -0.00601 | -0.00411 | 1.000 | 1.000 | True |
| F3test | ALLOC_DIFF | INV_VOL_minus_POOL | 12 | -0.00016 | -0.00052 | 0.00018 | 0.419 | 1.000 | True |
| F3test | PORTFOLIO_LOGW | NEG_PRUNE | 34898 | 0.00000 | 0.00000 | 0.00000 | 1.000 | 1.000 | True |
| F3test | ALLOC_DIFF | NEG_PRUNE_minus_POOL | 12 | 0.00484 | 0.00396 | 0.00585 | 0.005 | 0.111 | True |

Cross-sport daily return correlations (test fold; train where available): {
 "F1": {
  "pairs": [
   {
    "pair": "NBA|NCAAB",
    "corr_test": -0.001468570449642371,
    "n_test_dates": 139,
    "corr_train": null
   },
   {
    "pair": "NBA|NFL",
    "corr_test": 0.1199979068962166,
    "n_test_dates": 29,
    "corr_train": -0.008752869469069568
   },
   {
    "pair": "NBA|NHL",
    "corr_test": -0.06447947706312078,
    "n_test_dates": 82,
    "corr_train": 0.10257068127890785
   },
   {
    "pair": "NCAAB|NFL",
    "corr_test": 0.10263686556698501,
    "n_test_dates": 24,
    "corr_train": null
   },
   {
    "pair": "NCAAB|NHL",
    "corr_test": 0.15114805440707577,
    "n_test_dates": 71,
    "corr_train": null
   },
   {
    "pair": "NFL|NHL",
    "corr_test": 0.27139291569640805,
    "n_test_dates": 18,
    "corr_train": -0.07616325519044055
   }
  ],
  "avg_pair_corr_test": 0.09653794917565373
 },
 "F2": {
  "pairs": [
   {
    "pair": "NBA|NCAAB",
    "corr_test": -0.07447458521863545,
    "n_test_dates": 133,
    "corr_train": -0.001468570449642371
   },
   {
    "pair": "NBA|NFL",
    "corr_test": -0.33379537722646024,
    "n_test_dates": 28,
    "corr_train": 0.053019798854170914
   },
   {
    "pair": "NBA|NHL",
    "corr_test": -0.07395818132209994,
    "n_test_dates": 78,
    "corr_train": 0.03486496229317879
   },
   {
    "pair": "NCAAB|NFL",
    "corr_test": 0.5220880579831528,
    "n_test_dates": 24,
    "corr_train": 0.10263686556698501
   },
   {
    "pair": "NCAAB|NHL",
    "corr_test": -0.1586758052448178,
    "n_test_dates

### G5_epistemic_shrunk_kelly — F3test model_p shrink/regime/CVaR Kelly

| sport | period | type | band | n | dates | stat | CI lo | CI hi | p | q_BH | formal |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | F3test | SEL_ROI | ALL01-99 | 10619 | 11 | -0.0742 | -0.1065 | -0.0484 | 1.000 | 1.000 | True |
| ALL | F3test | BANKROLL_LOGW | E0_unshrunk | 6290 | 11 | -0.00816 | -0.01676 | 0.00064 | 0.960 | 1.000 | True |
| ALL | F3test | BANKROLL_LOGW | E1_shrink_l1 | 6392 | 11 | -0.00493 | -0.01463 | 0.00605 | 0.805 | 1.000 | True |
| ALL | F3test | BANKROLL_LOGW | E2_shrink_l5 | 6176 | 11 | -0.00699 | -0.01549 | 0.00247 | 0.908 | 1.000 | True |
| ALL | F3test | BANKROLL_LOGW | E3_regime_vol | 6368 | 11 | -0.00469 | -0.01436 | 0.00661 | 0.796 | 1.000 | True |
| ALL | F3test | BANKROLL_LOGW | E4_cvar_cap | 2871 | 11 | -0.00251 | -0.00696 | 0.00236 | 0.868 | 1.000 | True |
| NBA | F3test | SEL_ROI | ALL01-99 | 6636 | 10 | -0.1029 | -0.1608 | -0.0603 | 1.000 | 1.000 | True |
| NBA | F3test | BANKROLL_LOGW | E0_unshrunk | 5431 | 10 | -0.01831 | -0.02655 | -0.00916 | 1.000 | 1.000 | True |
| NBA | F3test | BANKROLL_LOGW | E1_shrink_l1 | 5543 | 10 | -0.01715 | -0.02482 | -0.00937 | 1.000 | 1.000 | True |
| NBA | F3test | BANKROLL_LOGW | E2_shrink_l5 | 5565 | 10 | -0.01724 | -0.02443 | -0.01034 | 1.000 | 1.000 | True |
| NBA | F3test | BANKROLL_LOGW | E3_regime_vol | 5460 | 10 | -0.01525 | -0.02237 | -0.00782 | 1.000 | 1.000 | True |
| NBA | F3test | BANKROLL_LOGW | E4_cvar_cap | 3383 | 10 | -0.01090 | -0.01491 | -0.00621 | 1.000 | 1.000 | True |
| NCAAB | F3test | SEL_ROI | ALL01-99 | 3344 | 9 | -0.0322 | -0.0921 | 0.0800 | 0.736 | 1.000 | True |
| NCAAB | F3test | BANKROLL_LOGW | E0_unshrunk | 2762 | 9 | 0.00600 | -0.00542 | 0.01630 | 0.165 | 1.000 | True |
| NCAAB | F3test | BANKROLL_LOGW | E1_shrink_l1 | 2819 | 9 | 0.00574 | -0.00543 | 0.01688 | 0.187 | 1.000 | True |
| NCAAB | F3test | BANKROLL_LOGW | E2_shrink_l5 | 2822 | 9 | 0.00252 | -0.00654 | 0.01117 | 0.282 | 1.000 | True |
| NCAAB | F3test | BANKROLL_LOGW | E3_regime_vol | 2807 | 9 | 0.00693 | -0.00492 | 0.01823 | 0.160 | 1.000 | True |
| NCAAB | F3test | BANKROLL_LOGW | E4_cvar_cap | 1724 | 9 | 0.00226 | -0.00094 | 0.00610 | 0.122 | 1.000 | True |
| NHL | F3test | SEL_ROI | ALL01-99 | 639 | 6 | 0.0089 | -0.0460 | 0.0942 | 0.419 | 1.000 | True |
| NHL | F3test | BANKROLL_LOGW | E0_unshrunk | 639 | 6 | 0.00574 | -0.00106 | 0.01365 | 0.045 | 0.547 | True |
| NHL | F3test | BANKROLL_LOGW | E1_shrink_l1 | 639 | 6 | 0.00497 | -0.00147 | 0.01235 | 0.067 | 0.752 | True |
| NHL | F3test | BANKROLL_LOGW | E2_shrink_l5 | 639 | 6 | 0.00479 | -0.00057 | 0.01067 | 0.037 | 0.547 | True |
| NHL | F3test | BANKROLL_LOGW | E3_regime_vol | 639 | 6 | 0.00507 | -0.00171 | 0.01265 | 0.060 | 0.697 | True |
| NHL | F3test | BANKROLL_LOGW | E4_cvar_cap | 562 | 6 | 0.00211 | -0.00026 | 0.00480 | 0.042 | 0.547 | True |

### G6_block_diagonal_regime — game-cluster cap (8% per gid) across bankroll regimes (F3test)

| sport | period | type | band | n | dates | stat | CI lo | CI hi | p | q_BH | formal |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | F3fit | ICC_DIAG | game_cluster | 11259 | 9 | 0.0909 | n/a | n/a | n/a | n/a | False |
| ALL | F3test | BANKROLL_LOGW | IND_B025 | 195 | 11 | -0.00619 | -0.04751 | 0.04412 | 0.581 | 1.000 | True |
| ALL | F3test | BANKROLL_LOGW | CLUSTER_CAP_B025 | 195 | 11 | -0.00623 | -0.04773 | 0.04403 | 0.581 | 1.000 | True |
| ALL | F3test | POLICY_DIFF | IND_minus_CLUSTER_B025 | 12 | 12 | 0.00004 | -0.00015 | 0.00025 | 0.713 | 1.000 | True |
| ALL | F3test | BANKROLL_LOGW | IND_B0100 | 630 | 11 | -0.00759 | -0.02705 | 0.01474 | 0.723 | 1.000 | True |
| ALL | F3test | BANKROLL_LOGW | CLUSTER_CAP_B0100 | 649 | 11 | -0.00623 | -0.02602 | 0.01523 | 0.683 | 1.000 | True |
| ALL | F3test | POLICY_DIFF | IND_minus_CLUSTER_B0100 | 12 | 12 | -0.00137 | -0.00621 | 0.00333 | 0.603 | 1.000 | True |
| ALL | F3test | BANKROLL_LOGW | IND_B01000 | 6290 | 11 | -0.00816 | -0.01676 | 0.00064 | 0.960 | 1.000 | True |
| ALL | F3test | BANKROLL_LOGW | CLUSTER_CAP_B01000 | 5602 | 11 | -0.01029 | -0.01897 | -0.00161 | 0.990 | 1.000 | True |
| ALL | F3test | POLICY_DIFF | IND_minus_CLUSTER_B01000 | 12 | 12 | 0.00213 | -0.00497 | 0.00914 | 0.559 | 1.000 | True |
| ALL | F3test | BANKROLL_LOGW | IND_B010000 | 10577 | 11 | -0.00662 | -0.01435 | 0.00196 | 0.935 | 1.000 | True |
| ALL | F3test | BANKROLL_LOGW | CLUSTER_CAP_B010000 | 10577 | 11 | -0.00710 | -0.01593 | 0.00137 | 0.953 | 1.000 | True |
| ALL | F3test | POLICY_DIFF | IND_minus_CLUSTER_B010000 | 12 | 12 | 0.00047 | -0.00580 | 0.00733 | 0.893 | 1.000 | True |
| NBA | F3test | BANKROLL_LOGW | IND_B0=1000 | 5431 | 10 | -0.01831 | -0.02655 | -0.00916 | 1.000 | 1.000 | True |
| NBA | F3test | BANKROLL_LOGW | CLUSTER_CAP_B0=1000 | 5382 | 10 | -0.01939 | -0.02780 | -0.01056 | 1.000 | 1.000 | True |
| NBA | F3test | POLICY_DIFF | IND_minus_CLUSTER_B0=1000 | 12 | 12 | 0.00108 | -0.00145 | 0.00333 | 0.364 | 1.000 | True |
| NCAAB | F3test | BANKROLL_LOGW | IND_B0=1000 | 2762 | 9 | 0.00600 | -0.00542 | 0.01630 | 0.165 | 1.000 | True |
| NCAAB | F3test | BANKROLL_LOGW | CLUSTER_CAP_B0=1000 | 2642 | 9 | -0.00340 | -0.01334 | 0.00634 | 0.738 | 1.000 | True |
| NCAAB | F3test | POLICY_DIFF | IND_minus_CLUSTER_B0=1000 | 12 | 12 | 0.00939 | 0.00048 | 0.01884 | 0.040 | 0.547 | True |
| NHL | F3test | BANKROLL_LOGW | IND_B0=1000 | 639 | 6 | 0.00574 | -0.00106 | 0.01365 | 0.045 | 0.547 | True |
| NHL | F3test | BANKROLL_LOGW | CLUSTER_CAP_B0=1000 | 639 | 6 | 0.00473 | -0.00021 | 0.01037 | 0.040 | 0.547 | True |
| NHL | F3test | POLICY_DIFF | IND_minus_CLUSTER_B0=1000 | 12 | 12 | 0.00101 | -0.00236 | 0.00420 | 0.544 | 1.000 | True |

### G7_near_miss_inverse — near-miss rungs and inverse side (ALL required checks)

| sport | period | type | side | near_miss | inverse | n | ROI | CI lo | CI hi | p | q_BH | formal |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | F1 | TAKER_ROI | yes | False | False | 5759 | -0.1213 | -0.1568 | -0.0909 | 1.000 | 1.000 | True |
| ALL | F1 | TAKER_ROI | yes | True | False | 6895 | -0.1071 | -0.1413 | -0.0758 | 1.000 | 1.000 | True |
| ALL | F1 | TAKER_ROI | no | False | True | 5759 | -0.0714 | -0.1028 | -0.0396 | 1.000 | 1.000 | True |
| ALL | F1 | TAKER_ROI | no | True | True | 6895 | -0.0899 | -0.1291 | -0.0611 | 1.000 | 1.000 | True |
| ALL | F2 | TAKER_ROI | yes | False | False | 4821 | -0.1617 | -0.1828 | -0.1391 | 1.000 | 1.000 | True |
| ALL | F2 | TAKER_ROI | yes | True | False | 5922 | -0.1367 | -0.1603 | -0.1149 | 1.000 | 1.000 | True |
| ALL | F2 | TAKER_ROI | no | False | True | 4821 | -0.0412 | -0.0615 | -0.0210 | 1.000 | 1.000 | True |
| ALL | F2 | TAKER_ROI | no | True | True | 5922 | -0.0585 | -0.0832 | -0.0391 | 1.000 | 1.000 | True |
| ALL | F3 | TAKER_ROI | yes | False | False | 7034 | -0.0878 | -0.1199 | -0.0475 | 1.000 | 1.000 | True |
| ALL | F3 | TAKER_ROI | yes | True | False | 10581 | -0.1036 | -0.1400 | -0.0685 | 1.000 | 1.000 | True |
| ALL | F3 | TAKER_ROI | no | False | True | 7034 | -0.0580 | -0.0784 | -0.0363 | 1.000 | 1.000 | True |
| ALL | F3 | TAKER_ROI | no | True | True | 10581 | -0.0641 | -0.0924 | -0.0386 | 1.000 | 1.000 | True |
| NBA | F3 | TAKER_ROI | yes | False | False | 4862 | -0.0910 | -0.1327 | -0.0440 | 1.000 | 1.000 | True |
| NBA | F3 | TAKER_ROI | yes | True | False | 7452 | -0.1010 | -0.1436 | -0.0550 | 1.000 | 1.000 | True |
| NBA | F3 | TAKER_ROI | no | False | True | 4862 | -0.0619 | -0.0896 | -0.0369 | 1.000 | 1.000 | True |
| NBA | F3 | TAKER_ROI | no | True | True | 7452 | -0.0702 | -0.1065 | -0.0346 | 1.000 | 1.000 | True |
| NCAAB | F3 | TAKER_ROI | yes | False | False | 1838 | -0.0925 | -0.1449 | -0.0209 | 1.000 | 1.000 | True |
| NCAAB | F3 | TAKER_ROI | yes | True | False | 2771 | -0.1088 | -0.1717 | -0.0167 | 0.998 | 1.000 | True |
| NCAAB | F3 | TAKER_ROI | no | False | True | 1838 | -0.0419 | -0.0843 | -0.0111 | 0.995 | 1.000 | True |
| NCAAB | F3 | TAKER_ROI | no | True | True | 2771 | -0.0499 | -0.0999 | -0.0130 | 1.000 | 1.000 | True |
| NHL | F3 | TAKER_ROI | yes | False | False | 334 | -0.0159 | -0.1419 | 0.1499 | 0.589 | 1.000 | True |
| NHL | F3 | TAKER_ROI | yes | True | False | 358 | -0.1160 | -0.4074 | 0.2077 | 0.798 | 1.000 | True |
| NHL | F3 | TAKER_ROI | no | False | True | 334 | -0.0885 | -0.1693 | -0.0225 | 0.998 | 1.000 | True |
| NHL | F3 | TAKER_ROI | no | True | True | 358 | -0.0458 | -0.1176 | 0.0144 | 0.935 | 1.000 | True |

| period | paired diff | side | n | near-main diff | CI lo | CI hi | p | q_BH | formal |
|---|---|---|---|---|---|---|---|---|---|
| F1 | PAIRED_HIT_DIFF | yes | 12654 | 0.02459 | 0.01457 | 0.03657 | 0.005 | 0.111 | True |
| F1 | PAIRED_GAP_DIFF | yes | 12654 | 0.00437 | -0.00232 | 0.01074 | 0.190 | 1.000 | True |
| F1 | PAIRED_HIT_DIFF | no | 12654 | -0.02459 | -0.03616 | -0.01528 | 0.005 | 0.111 | True |
| F1 | PAIRED_GAP_DIFF | no | 12654 | -0.00975 | -0.01633 | -0.00275 | 0.005 | 0.111 | True |
| F2 | PAIRED_HIT_DIFF | yes | 10743 | 0.05279 | 0.04234 | 0.06549 | 0.005 | 0.111 | True |
| F2 | PAIRED_GAP_DIFF | yes | 10743 | 0.00610 | -0.00054 | 0.01294 | 0.090 | 0.962 | True |
| F2 | PAIRED_HIT_DIFF | no | 10743 | -0.05279 | -0.06642 | -0.04252 | 0.005 | 0.111 | True |
| F2 | PAIRED_GAP_DIFF | no | 10743 | -0.00801 | -0.01510 | -0.00140 | 0.035 | 0.547 | True |
| F3 | PAIRED_HIT_DIFF | yes | 17615 | -0.01464 | -0.02577 | -0.00359 | 0.020 | 0.382 | True |
| F3 | PAIRED_GAP_DIFF | yes | 17615 | 0.00116 | -0.00748 | 0.01030 | 0.778 | 1.000 | True |
| F3 | PAIRED_HIT_DIFF | no | 17615 | 0.01464 | 0.00470 | 0.02496 | 0.015 | 0.308 | True |
| F3 | PAIRED_GAP_DIFF | no | 17615 | -0.00315 | -0.01184 | 0.00501 | 0.474 | 1.000 | True |

- Exact same-ticker inverse F1: n=54183 pairs; paired_tickers=54183 mean_ask_yes=0.5415 mean_ask_no=0.5208 hit_yes=0.5045 hit_no=0.4955 roi_yes_flat1=-0.1011 roi_no_flat1=-0.0836 hit_sum_unique=1 (diagnostic only)
- Exact same-ticker inverse F2: n=54626 pairs; paired_tickers=54626 mean_ask_yes=0.5441 mean_ask_no=0.5181 hit_yes=0.4975 hit_no=0.5025 roi_yes_flat1=-0.1176 roi_no_flat1=-0.0660 hit_sum_unique=1 (diagnostic only)
- Exact same-ticker inverse F3: n=28708 pairs; paired_tickers=28708 mean_ask_yes=0.3959 mean_ask_no=0.6238 hit_yes=0.3847 hit_no=0.6153 roi_yes_flat1=-0.0623 roi_no_flat1=-0.0356 hit_sum_unique=1 (diagnostic only)

| period | near/inverse fixed2 | positions | dates | mean daily log | CI lo | CI hi | p | q_BH | formal |
|---|---|---|---|---|---|---|---|---|---|
| F1 | main_yes_fixed2 | 4447 | 186 | -0.0104 | -0.0141 | -0.0070 | 1.000 | 1.000 | True |
| F1 | near_miss_yes_fixed2 | 4883 | 186 | -0.0080 | -0.0110 | -0.0050 | 1.000 | 1.000 | True |
| F1 | main_no_fixed2 | 4864 | 186 | -0.0054 | -0.0083 | -0.0023 | 1.000 | 1.000 | True |
| F1 | near_miss_no_fixed2 | 4806 | 186 | -0.0076 | -0.0110 | -0.0041 | 1.000 | 1.000 | True |
| F2 | main_yes_fixed2 | 3723 | 182 | -0.0151 | -0.0191 | -0.0117 | 1.000 | 1.000 | True |
| F2 | near_miss_yes_fixed2 | 4134 | 182 | -0.0094 | -0.0130 | -0.0063 | 1.000 | 1.000 | True |
| F2 | main_no_fixed2 | 4426 | 182 | -0.0011 | -0.0041 | 0.0019 | 0.746 | 1.000 | True |
| F2 | near_miss_no_fixed2 | 4555 | 182 | -0.0057 | -0.0095 | -0.0012 | 0.988 | 1.000 | True |
| F3 | main_yes_fixed2 | 3989 | 21 | -0.0064 | -0.0115 | -0.0012 | 0.993 | 1.000 | True |
| F3 | near_miss_yes_fixed2 | 5336 | 21 | -0.0091 | -0.0131 | -0.0049 | 1.000 | 1.000 | True |
| F3 | main_no_fixed2 | 3075 | 21 | -0.0046 | -0.0076 | -0.0013 | 1.000 | 1.000 | True |
| F3 | near_miss_no_fixed2 | 3459 | 21 | -0.0079 | -0.0116 | -0.0047 | 1.000 | 1.000 | True |

### G8_ensemble_bankruptcy — online bankroll-weighted ensemble with bankruptcy pruning (F3test)

| sport | period | type | band | n | stat | CI lo | CI hi | p | q_BH | formal |
|---|---|---|---|---|---|---|---|---|---|---|
| ALL | F3test | BANKROLL_LOGW | ENS_equal | 4705 | 0.00507 | -0.01192 | 0.02669 | 0.357 | 1.000 | True |
| ALL | F3test | BANKROLL_LOGW | SINGLE_modelp | 6290 | -0.00816 | -0.01676 | 0.00064 | 0.960 | 1.000 | True |
| ALL | F3test | BANKROLL_LOGW | SINGLE_market | 0 | 0.00000 | 0.00000 | 0.00000 | 1.000 | n/a | False |
| ALL | F3test | BANKROLL_LOGW | ENS_online_bankroll | 4668 | 0.00508 | -0.01155 | 0.02840 | 0.319 | 1.000 | True |
| ALL | F3test | SEL_ROI | ALL01-99 | 5438 | -0.0438 | -0.0866 | 0.0067 | 0.955 | 1.000 | True |
| NBA | F3test | BANKROLL_LOGW | ENS_equal | 3015 | -0.00701 | -0.01869 | 0.00581 | 0.880 | 1.000 | True |
| NBA | F3test | BANKROLL_LOGW | SINGLE_modelp | 5431 | -0.01831 | -0.02655 | -0.00916 | 1.000 | 1.000 | True |
| NBA | F3test | BANKROLL_LOGW | SINGLE_market | 0 | 0.00000 | 0.00000 | 0.00000 | 1.000 | n/a | False |
| NBA | F3test | BANKROLL_LOGW | ENS_online_bankroll | 2939 | -0.00673 | -0.01905 | 0.01035 | 0.805 | 1.000 | True |
| NCAAB | F3test | BANKROLL_LOGW | ENS_equal | 2011 | 0.01093 | -0.00792 | 0.03383 | 0.170 | 1.000 | True |
| NCAAB | F3test | BANKROLL_LOGW | SINGLE_modelp | 2762 | 0.00600 | -0.00542 | 0.01630 | 0.165 | 1.000 | True |
| NCAAB | F3test | BANKROLL_LOGW | SINGLE_market | 0 | 0.00000 | 0.00000 | 0.00000 | 1.000 | n/a | False |
| NCAAB | F3test | BANKROLL_LOGW | ENS_online_bankroll | 2022 | 0.01141 | -0.00498 | 0.03229 | 0.120 | 1.000 | True |
| NHL | F3test | BANKROLL_LOGW | ENS_equal | 248 | 0.01112 | -0.00462 | 0.02737 | 0.095 | 0.977 | True |
| NHL | F3test | BANKROLL_LOGW | SINGLE_modelp | 639 | 0.00574 | -0.00106 | 0.01365 | 0.045 | 0.547 | True |
| NHL | F3test | BANKROLL_LOGW | SINGLE_market | 0 | 0.00000 | 0.00000 | 0.00000 | 1.000 | n/a | False |
| NHL | F3test | BANKROLL_LOGW | ENS_online_bankroll | 248 | 0.01111 | -0.00564 | 0.02562 | 0.105 | 1.000 | True |

### G9_venue_halt_stress — diagnostic venue/sport halt drawdown stress (F3test)

| halted | n halt starts | base terminal | median terminal | base maxDD | median maxDD | median extra DD | median terminal delta (halt-base) |
|---|---|---|---|---|---|---|---|
| NBA | 11 | 951.08 | 946.28 | 0.0489 | 0.0537 | 0.0048 | -4.80 |
| NCAAB | 11 | 951.08 | 951.82 | 0.0489 | 0.0482 | -0.0007 | 0.74 |
| NHL | 11 | 951.08 | 954.11 | 0.0489 | 0.0459 | -0.0030 | 3.03 |
| ALL | 11 | 951.08 | 972.76 | 0.0489 | 0.0374 | -0.0115 | 21.68 |

## 7. Intake untested audit-row coverage

- DISC-010 -> G9 venue-halt stress diagnostic; FBQ-239 -> G4 cross-sport allocation; FBQ-317 / FBQ-711 -> G2 two-phase/discrete crossover; FBQ-352 -> G3 drawdown hysteresis ratchet; FBQ-378 / FBQ-485 -> G1/G5 calibrated & epistemic/regime shrinking; FBQ-709 -> G1/G6 block-diagonal game-cluster regimes; XRES-35 -> G8 ensemble bankruptcy pruning.
- Out of scope for this bankroll-sizing panel (no variant tested; not counted as tested): FBQ-30, FBQ-340, FBQ-356, FBQ-567 (require external model/feature or objective redesign), and the 2 LANE report rows (lane artifacts, not testable hypotheses).

## 8. Multiple testing and canonical validation

- Ledger: `FBQ-FS-20261229-1702-0113_multiple_testing_ledger.csv` — 325 rows; formal strategy cells 268, calibration/diagnostic cells 33. BH and Holm q-values computed globally over formal strategy cells; every tested variant/cell is counted. Zero cells pass BH/Holm at 0.05 with positive CI-lower bound.
- Frozen evaluator (`frozen_evaluator/1.0.1`) logged 11 variant-level representative slices to append-only `research/freebuff_runs/experiment_log.jsonl` (family `bankroll_kelly_compounding`, status discard, liquidity taker, fee standard, stake dollar). Label sanity: ['OK'].
- Blind recompute on headline baseline cell `B0_all_legs_flat1` (F3 full, all legs/sports): result=REPRO_OK_NO_EDGE (cli_rc=0, reproduction_ok=True). Claimed: {"headline_B0_all_legs_flat1_F3": {"n": 57416, "hit_rate": 0.5, "brier": 0.1315840619339557, "roi_post_fee": -0.08659462153134413}}
- Disk hygiene: `eval_preds.parquet` and all temp CSVs were deleted after logging/blind recompute; no raw prediction dumps remain. Shared input parquets were not modified.

## 9. Leakage checks

- Cutoff 2026-12-26: max date used 2026-12-26; all dates <= cutoff True; F3 panel <= cutoff True.
- Historical sources real-vig only: ['book_contract', 'book_game_contract', 'gh029_nba']; translated_main_fair used=False; fair_eq_ask_rate yes/no = 0.0 / 0.0.
- Chronological folds: all=True; train/test gid overlap zero across folds=True.
  - F1: train ['T0'] max 2024-04-18 < test 2024-09-05..2025-04-17 (rows train=77,530 test=108,366; gid_overlap=0).
  - F2: train ['T0', 'F1'] max 2025-04-17 < test 2025-09-04..2026-04-16 (rows train=185,896 test=109,252; gid_overlap=0).
  - F3: train ['F3fit'] max 2026-12-11 < test 2026-12-12..2026-12-26 (rows train=22,518 test=34,898; gid_overlap=0).
- F3 coverage gate: {'n_snapshots': 621, 'matched_pregame_leg_rows': 1019232, 'n_et_dates': 21, 'date_min': '2026-12-03', 'date_max': '2026-12-26', 'f3_global_gate_15dates_23klegs': True}; panel {'legs': 28708, 'dates': 21, 'games': 946}.

## 10. Limitations and interpretation

- Historical prices are real-vig book consensus ask (no live bid series); F3 uses real Kalshi asks. No maker fill claim is made.
- F3 walk-forward fitted variants use 9 fit dates (<=2026-12-11) and 12 test dates (>=2026-12-11 next day to 2026-12-26); F3 full panel has 21 ET dates / 28,708 legs.
- Post-fee returns at real asks are negative on all-leg streams; Kelly sizing at delta_p=0 correctly bets zero or minimal size; no positive calibrated edge survives.
- Bankroll path metrics are deterministic on the historical chronological outcome sequence; date-bootstrap CIs quantify sampling uncertainty of daily log growth only.

## 11. Files

- Report: `research/freebuff_runs/FBQ-FS-20261229-1702-0113_bankroll_kelly_compounding.md`
- Compact JSON: `research/freebuff_runs/FBQ-FS-20261229-1702-0113_bankroll_kelly_compounding.json`
- Ledger: `research/freebuff_runs/FBQ-FS-20261229-1702-0113_multiple_testing_ledger.csv`
- Variant summary: `research/freebuff_runs/FBQ-FS-20261229-1702-0113_variant_summary.csv`
- Calibration: `research/freebuff_runs/FBQ-FS-20261229-1702-0113_calibration_summary.csv`
- Work scripts/inputs: `research/freebuff_runs/fbq_fs_20261229_1702_0113_bankroll_work/` (`run_all.py`, `finalize.py`, `coverage_audit.py`, compact inputs, final eval JSONs).
