# FBQ-766: Hierarchical Calibration for High-Probability Legs

## Verdict

**NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False, F3_ROI_PASS=False).

- Edge block reason: Real-vig F1/F2 90%+ coverage is insufficient for a fee-adjusted ROIs claim: NBA real-vig consensus_main has 15 rows at ask>=0.90; translated_main_fair (fair==ask, zero-vig) is calibration-shape only and banned from ROI claims; NCAAB real-vig book_game_contract has no 2023-24 season and no bid/spread field. F3 real Kalshi is the only executable ROI panel.

- Research-only output. No bets, no trading APIs, no live records/daemons touched, no git commit or push.

## Coverage and guardrails

- Historical NBA 90%+ zero-vig calibration proxy (translated_main_fair, ask>=0.90): 201145 rows, 467 ET dates, 1272 games; `translated_main_fair` used only for calibration shape, used for ROI claims=0.
- Historical NBA real-vig `consensus_main` at ask>=0.90: 15 rows / 15 dates (insufficient for F1/F2 real-vig 90%+ ROI).
- Historical NCAAB real-vig `book_game_contract` at ask>=0.90: 2331 rows, 256 dates, 2331 games (2024-25 and 2025-26 only; no 2023-24; no bid/spread field; diagnostic only, no ROI claim).
- Box-score ladder reconstruction: box match share=0.9940, box-vs-hit agreement=1.0000, pushes=0, ladders checked=122761, incoherent=0; F3 box-vs-results agreement=0.9998.
- New variables: DuckDB odds_hist `prop_lines` read-only aggregation (duck_nbooks, duck_line_std, duck_quote_lead_min; coverage=1.0000); PBP summary JSON lagged prior-game features (season coverage={'2023-24': 0.0, '2024-25': 0.0, '2025-26': 0.8291778774289985}; F3 NBA PBP match=0.7873).
- F3 Dec-2026 real Kalshi panel from `quote_time_log` + `results.jsonl`: full rows=52859, ET dates=20, games=808, gate_pass=True (required >=15 dates and >=23,000 legs); high-prob ask>=0.90 rows=9554, dates=20, games=760, sports={'NCAAB': 4626, 'NBA': 4292, 'NHL': 636}.
- ET slate dates converted from UTC via America/New_York; Nov 28-29 excluded; DNP removed=0 and NCAAB finalized binary results exclude DNP/voids; spread<=0.05 filter applied to F3; exact ceil fee `ceil(7*p*(1-p))/100`; no maker-ROI claim (shared shadow_sim cache dates=10 <15, diagnostic only).
- SQLite opened read-only only on `data/odds_hist.db?mode=ro`; no WAL/SHM touched; no database writes/checkpoints; intermediate prediction dumps deleted after frozen verification; required compact OOS predictions CSV kept.

## Walk-forward OOS results (F1: 2023-24 -> 2024-25; F2: 2023-24+2024-25 -> 2025-26; F3 frozen 2025-26 -> Dec-2026)

| Fold | Sport | Arm | n | Brier | Log-loss | ECE |
|---|---|---|---:|---:|---:|---:|
| F1 | ALL | raw_market | 71212 | 0.0533 | 0.2151 | 0.0139 |
| F1 | ALL | parent_model | 71212 | 0.0557 | 0.2390 | 0.0282 |
| F1 | ALL | temp_global | 71212 | 0.0533 | 0.2128 | 0.0107 |
| F1 | ALL | beta_hier | 71212 | 0.0531 | 0.2111 | 0.0061 |
| F1 | ALL | temp_liq | 70011 | 0.0533 | 0.2127 | 0.0103 |
| F1 | NBA | raw_market | 70011 | 0.0533 | 0.2152 | 0.0139 |
| F1 | NBA | parent_model | 70011 | 0.0556 | 0.2388 | 0.0277 |
| F1 | NBA | temp_global | 70011 | 0.0533 | 0.2128 | 0.0109 |
| F1 | NBA | beta_hier | 70011 | 0.0531 | 0.2111 | 0.0060 |
| F1 | NBA | temp_liq | 70011 | 0.0533 | 0.2127 | 0.0103 |
| F1 | NCAAB | raw_market | 1201 | 0.0549 | 0.2111 | 0.0172 |
| F1 | NCAAB | parent_model | 1201 | 0.0639 | 0.2499 | 0.0594 |
| F1 | NCAAB | temp_global | 1201 | 0.0548 | 0.2117 | 0.0123 |
| F1 | NCAAB | beta_hier | 1201 | 0.0550 | 0.2149 | 0.0129 |
| F2 | ALL | raw_market | 68030 | 0.0532 | 0.2152 | 0.0138 |
| F2 | ALL | parent_model | 68030 | 0.0555 | 0.2375 | 0.0282 |
| F2 | ALL | temp_global | 68030 | 0.0532 | 0.2124 | 0.0085 |
| F2 | ALL | beta_hier | 68030 | 0.0530 | 0.2110 | 0.0028 |
| F2 | ALL | temp_liq | 66900 | 0.0532 | 0.2124 | 0.0085 |
| F2 | NBA | raw_market | 66900 | 0.0533 | 0.2153 | 0.0139 |
| F2 | NBA | parent_model | 66900 | 0.0554 | 0.2374 | 0.0278 |
| F2 | NBA | temp_global | 66900 | 0.0532 | 0.2125 | 0.0085 |
| F2 | NBA | beta_hier | 66900 | 0.0530 | 0.2110 | 0.0028 |
| F2 | NBA | temp_liq | 66900 | 0.0532 | 0.2124 | 0.0085 |
| F2 | NCAAB | raw_market | 1130 | 0.0518 | 0.2066 | 0.0152 |
| F2 | NCAAB | parent_model | 1130 | 0.0597 | 0.2397 | 0.0571 |
| F2 | NCAAB | temp_global | 1130 | 0.0519 | 0.2068 | 0.0130 |
| F2 | NCAAB | beta_hier | 1130 | 0.0518 | 0.2062 | 0.0091 |
| F3 | ALL | raw_market | 9554 | 0.0632 | 0.2444 | 0.0100 |
| F3 | ALL | parent_model | 9554 | 0.0655 | 0.2550 | 0.0272 |
| F3 | ALL | temp_global | 9554 | 0.0632 | 0.2439 | 0.0102 |
| F3 | ALL | beta_hier | 9554 | 0.0632 | 0.2437 | 0.0047 |
| F3 | ALL | temp_liq | 9554 | 0.0633 | 0.2441 | 0.0138 |
| F3 | NBA | raw_market | 4292 | 0.0690 | 0.2636 | 0.0105 |
| F3 | NBA | parent_model | 4292 | 0.0704 | 0.2701 | 0.0289 |
| F3 | NBA | temp_global | 4292 | 0.0690 | 0.2630 | 0.0122 |
| F3 | NBA | beta_hier | 4292 | 0.0689 | 0.2624 | 0.0040 |
| F3 | NBA | temp_liq | 4292 | 0.0691 | 0.2637 | 0.0159 |
| F3 | NCAAB | raw_market | 4626 | 0.0561 | 0.2207 | 0.0108 |
| F3 | NCAAB | parent_model | 4626 | 0.0593 | 0.2362 | 0.0293 |
| F3 | NCAAB | temp_global | 4626 | 0.0561 | 0.2202 | 0.0081 |
| F3 | NCAAB | beta_hier | 4626 | 0.0561 | 0.2205 | 0.0081 |
| F3 | NCAAB | temp_liq | 4626 | 0.0560 | 0.2198 | 0.0115 |
| F3 | NHL | raw_market | 636 | 0.0764 | 0.2870 | 0.0196 |
| F3 | NHL | parent_model | 636 | 0.0766 | 0.2892 | 0.0323 |
| F3 | NHL | temp_global | 636 | 0.0766 | 0.2871 | 0.0229 |
| F3 | NHL | beta_hier | 636 | 0.0763 | 0.2858 | 0.0061 |
| F3 | NHL | temp_liq | 636 | 0.0767 | 0.2881 | 0.0210 |

### Key deltas (negative delta = candidate better than baseline)

| Fold | Test | n | delta Brier | CI game | CI date | p_used | q_BH | both CI neg |
|---|---|---:|---:|---|---|---:|---:|---|
| F1 | beta_hier_vs_raw_market | 71212 | -0.0002 | [-0.0004, -0.0001] | [-0.0004, -0.0001] | 0.0020 | 0.0073 | True |
| F1 | temp_liq_vs_temp_global_subset | 70011 | 0.0000 | [-0.0000, 0.0001] | [-0.0000, 0.0001] | 0.6680 | 1.0000 | False |
| F2 | beta_hier_vs_raw_market | 68030 | -0.0003 | [-0.0004, -0.0002] | [-0.0004, -0.0002] | 0.0000 | 0.0000 | True |
| F2 | temp_liq_vs_temp_global_subset | 66900 | -0.0000 | [-0.0000, 0.0000] | [-0.0000, 0.0000] | 0.9670 | 1.0000 | False |
| F3 | beta_hier_vs_raw_market | 9554 | -0.0001 | [-0.0002, 0.0001] | [-0.0002, 0.0000] | 0.4460 | 1.0000 | False |
| F3 | temp_liq_vs_temp_global_subset | 9554 | 0.0000 | [-0.0001, 0.0001] | [-0.0001, 0.0001] | 0.6970 | 1.0000 | False |

## Hypothesis tests separately

### H1-FBQ723: coherent alternate-rung multinomial calibration

- Ladder audit historical: {'ladders': 51547, 'raw_inversion_ladders': 0, 'outcome_incoherent_ladders': 0}; F3 NBA ladder audit: {'ladders': 4505, 'raw_inversion_ladders': 0, 'outcome_incoherent_ladders': 0}; F3 box/results agreement=0.9998.
- Raw market inversion baseline zero -> inversion-reduction claim cannot pass (inversion reduction possible=False); multinomial preserves zero inversions by construction. OOS Brier/log-loss and inversion rates by fold:
| Fold | Arm | n_all | Brier_all | Logloss_all | n_hi | Brier_hi | Logloss_hi | inversion_rate |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| F1 | raw_market | 78894 | 0.1600 | 0.4872 | 14595 | 0.0502 | 0.2034 | 0.0000 |
| F1 | temp_rung | 78894 | 0.1601 | 0.4875 | 14595 | 0.0503 | 0.2037 | 0.0000 |
| F1 | multinomial | 78894 | 0.1592 | 0.4833 | 14595 | 0.0493 | 0.1951 | 0.0000 |
| F2 | raw_market | 77197 | 0.1599 | 0.4868 | 14195 | 0.0486 | 0.1991 | 0.0000 |
| F2 | temp_rung | 77197 | 0.1599 | 0.4868 | 14195 | 0.0486 | 0.1990 | 0.0000 |
| F2 | multinomial | 77197 | 0.1592 | 0.4832 | 14195 | 0.0479 | 0.1922 | 0.0000 |
| F3 | raw_market | 12839 | 0.1354 | 0.4335 | 1077 | 0.0780 | 0.2916 | 0.0000 |
| F3 | temp_rung | 12839 | 0.1354 | 0.4333 | 1077 | 0.0782 | 0.2932 | 0.0000 |
| F3 | multinomial | 12839 | 0.1366 | 0.4398 | 1077 | 0.0786 | 0.2961 | 0.0000 |

### H2-FBQ723: Venn-Abers intervals and abstention ROI

- Venn-Abers diagnostics (OOS by fold):
| Fold | n | mean width | median width | Brier VA mid | Brier raw | corr(width, abs err) | corr(width, overpricing) |
|---|---:|---:|---:|---:|---:|---:|---:|
| F1 | 71212 | 0.0004 | 0.0003 | 0.0532 | 0.0533 | -0.0348 | 0.0031 |
| F2 | 68030 | 0.0004 | 0.0001 | 0.0531 | 0.0532 | 0.0063 | -0.0018 |
| F3 | 9554 | 0.0040 | 0.0032 | 0.0633 | 0.0632 | 0.0262 | 0.0099 |
- F3 real-ask ROI rules (dollar stakes, $1 per contract, exact fee, real Kalshi asks):
| Rule | n_bets | stake | P/L | ROI | CI game | CI date | p_used | both CI pos |
|---|---:|---:|---:|---:|---|---|---:|---|
| all_hi | 9554 | 9089.03 | -191.03 | -0.0210 | [-0.0278, -0.0149] | [-0.0248, -0.0163] | 1.0000 | False |
| parent_model_gt_cost | 1394 | 1303.54 | -13.54 | -0.0104 | [-0.0276, 0.0067] | [-0.0292, 0.0102] | 0.8700 | False |
| temp_global_gt_cost | 0 | 0.00 | 0.00 | n/a | n/a | n/a | 1.0000 | False |
| beta_hier_gt_cost | 0 | 0.00 | 0.00 | n/a | n/a | n/a | 1.0000 | False |
| temp_liq_gt_cost | 0 | 0.00 | 0.00 | n/a | n/a | n/a | 1.0000 | False |
| va_lo_gt_cost | 0 | 0.00 | 0.00 | n/a | n/a | n/a | 1.0000 | False |
| va_narrow_all | 5179 | 4945.10 | -102.10 | -0.0206 | [-0.0283, -0.0127] | [-0.0265, -0.0140] | 1.0000 | False |
| va_wide_all | 4375 | 4143.93 | -88.93 | -0.0215 | [-0.0305, -0.0126] | [-0.0292, -0.0124] | 1.0000 | False |
| va_narrow_and_lo_gt_cost | 0 | 0.00 | 0.00 | n/a | n/a | n/a | 1.0000 | False |
| beta_hier_gt_cost_and_narrow | 0 | 0.00 | 0.00 | n/a | n/a | n/a | 1.0000 | False |
- F3 narrow vs wide diagnostic: {'narrow': {'n': 5179, 'hit_rate': 0.9351226105425758, 'mean_ask': 0.9448368410890132, 'overpricing_ask_minus_hit': 0.009714230546437386, 'brier_raw': 0.06000924888974706, 'brier_va_mid': 0.060010077881477566, 'roi_all_bets': -0.020646700774504048}, 'wide': {'n': 4375, 'hit_rate': 0.9268571428571428, 'mean_ask': 0.937184, 'overpricing_ask_minus_hit': 0.010326857142857193, 'brier_raw': 0.06705732571428571, 'brier_va_mid': 0.06730249763540118, 'roi_all_bets': -0.021460304590087194}}
- NCAAB 2025-26 diagnostic ROI (no claim): {'note': 'real-vig book_game_contract diagnostic only; spread unavailable; no ROI/EDGE claim', 'all_hi': {'rule': 'all_hi', 'n_bets': 1130, 'stake_dollars': 1088.0442462444303, 'profit_dollars': -21.044246244430553, 'roi': -0.01934135152781548, 'ci_gid': [-0.033077354093253124, -0.0063430165118025725], 'ci_date': [-0.033453556449893576, -0.00563991420927129], 'p_one_gid': 0.999, 'p_one_date': 0.9975, 'p_used': 0.999, 'both_ci_pos': False}, 'beta_hier_gt_cost': {'rule': 'beta_hier_gt_cost', 'n_bets': 0, 'stake_dollars': 0.0, 'profit_dollars': 0.0, 'roi': None, 'ci_gid': None, 'ci_date': None, 'p_one_gid': None, 'p_one_date': None, 'p_used': 1.0}}

### H1-DISC006: beta calibration partially pooled across sport and market vs global temperature scaling

- F1 beta_hier beats raw market and parent: False; F2: False; pass_deployable=False.
- F3 beta_hier vs raw market: {'delta_brier': -6.319755637340966e-05, 'ci_gid': [-0.00023072881485692242, 9.655535903716934e-05], 'ci_date': [-0.00015339145711946965, 2.4752838880873335e-05], 'p_gid': 0.446, 'p_date': 0.162, 'p_used': 0.446, 'both_ci_neg': False}; vs temp_global: None.
- Fitted beta_hier parameters: see JSON `folds.*.fits.beta_hier` (lambda selected on training folds only; unseen sport/market groups fall back to global parameters).

### H2-DISC006: temperature scaling conditioned on quote liquidity and time to tip

- F1 temp_liq vs temp_global (thin/late rank-conditioned): {'n': 70011, 'delta_brier': 1.2772596302131281e-05, 'ci_gid': [-4.386129341961744e-05, 6.46677276063949e-05], 'ci_date': [-3.602849220406992e-05, 6.342080288768502e-05], 'p_gid': 0.668, 'p_date': 0.61, 'p_used': 0.668, 'both_ci_neg': False}
- F2 temp_liq vs temp_global (thin/late rank-conditioned): {'n': 66900, 'delta_brier': -1.0316115747604044e-06, 'ci_gid': [-3.936250319060949e-05, 3.549461440112782e-05], 'ci_date': [-4.072418745235147e-05, 3.735372270059488e-05], 'p_gid': 0.948, 'p_date': 0.967, 'p_used': 0.967, 'both_ci_neg': False}
- F3 temp_liq vs temp_global (thin/late rank-conditioned): {'n': 9554, 'delta_brier': 2.481287075145584e-05, 'ci_gid': [-7.200280161244067e-05, 0.0001217371839695327], 'ci_date': [-9.154647231758609e-05, 0.0001402854381770575], 'p_gid': 0.666, 'p_date': 0.697, 'p_used': 0.697, 'both_ci_neg': False}
- pass_deployable=False.

## Feature discovery (t2735u): PBP and DuckDB candidate variables

- Tests=12, BH<=0.05=2, Holm<=0.05=2 (strict walk-forward OOS; PBP lagged prior games; DuckDB prop_lines ET-date join).
| Fold | Panel | Feature | n_train | n_test | delta Brier vs temp | CI game | CI date | p_used | q_BH | q_Holm | both CI neg |
|---|---|---|---:|---:|---:|---|---|---:|---:|---:|---|
| F1 | duck_nba_hist | duck_nbooks | 64234 | 70011 | 0.0002 | [0.0002, 0.0003] | [0.0002, 0.0003] | 0.0000 | 0.0000 | 0.0000 | False |
| F1 | duck_nba_hist | duck_line_std | 64234 | 70011 | 0.0000 | [0.0000, 0.0000] | [0.0000, 0.0000] | 0.0000 | 0.0000 | 0.0000 | False |
| F1 | duck_nba_hist | duck_quote_lead_min | 64234 | 70011 | 0.0000 | [-0.0000, 0.0000] | [-0.0000, 0.0000] | 0.9120 | 0.9810 | 1.0000 | False |
| F2 | duck_nba_hist | duck_nbooks | 134245 | 66900 | -0.0000 | [-0.0000, 0.0000] | [-0.0000, 0.0000] | 0.1380 | 0.2760 | 1.0000 | False |
| F2 | duck_nba_hist | duck_line_std | 134245 | 66900 | 0.0000 | [-0.0000, 0.0000] | [-0.0000, 0.0000] | 0.1330 | 0.2760 | 1.0000 | False |
| F2 | duck_nba_hist | duck_quote_lead_min | 134245 | 66900 | 0.0000 | [-0.0000, 0.0000] | [-0.0000, 0.0000] | 0.9810 | 0.9810 | 1.0000 | False |
| F2_within_2025_26 | pbp_nba | pbp_fga_vol_prior10 | 31478 | 23994 | 0.0000 | [-0.0000, 0.0000] | [-0.0000, 0.0000] | 0.5680 | 0.6972 | 1.0000 | False |
| F2_within_2025_26 | pbp_nba | pbp_3pa_share_prior10 | 31478 | 23994 | -0.0000 | [-0.0000, -0.0000] | [-0.0000, -0.0000] | 0.0360 | 0.1080 | 0.3240 | True |
| F2_within_2025_26 | pbp_nba | pbp_shot_share_prior10 | 31478 | 23994 | -0.0000 | [-0.0000, 0.0000] | [-0.0000, 0.0000] | 0.5810 | 0.6972 | 1.0000 | False |
| F3 | pbp_nba_frozen_2025_26 | pbp_fga_vol_prior10 | 55472 | 3379 | 0.0000 | [-0.0000, 0.0000] | [-0.0000, 0.0000] | 0.1760 | 0.3017 | 1.0000 | False |
| F3 | pbp_nba_frozen_2025_26 | pbp_3pa_share_prior10 | 55472 | 3379 | 0.0001 | [0.0000, 0.0001] | [0.0000, 0.0002] | 0.0180 | 0.0720 | 0.1800 | False |
| F3 | pbp_nba_frozen_2025_26 | pbp_shot_share_prior10 | 55472 | 3379 | 0.0000 | [-0.0001, 0.0001] | [-0.0000, 0.0001] | 0.3370 | 0.5055 | 1.0000 | False |

## Strongest counterargument and verdict rationale

- Counterargument: the raw market price is already highly well calibrated and coherent at 90%+ (raw ladder inversion rate is 0% historical and 0% on F3 NBA ladders), so a monotone calibration map cannot remove inversions; global temperature/Platt scaling absorbs most first-order overconfidence, and any small beta/hierarchical or liquidity-conditioned gain must survive clustered CIs, BH/Holm, and exact fees.
- Fee-adjusted taker ROI at 90%+ prices is structurally hard: the exact Kalshi fee is 1 cent per contract around p=0.94 and the ask already includes vig, so a model must beat ask plus fee on at least 50 legs with both game- and date-clustered CIs above zero. The F3 rules above show whether any model clears that gate; the verdict is fail-closed.
- Formal primary-test multiplicity: 22 tests, BH<=0.05=6, Holm<=0.05=6.

## Verification and artifacts

- Frozen evaluator + blind recompute on F3 primary predictions: ran=True, returncode=0, blind={'returncode': 0, 'result': 'PROMOTE_OK', 'reproduction_ok': True}, tmp_deleted=True.
- Maker diagnostic only (no maker-ROI claim): {'available': True, 'rows': 9989, 'dates': 10, 'filled': 1260, 'adverse_selection_pp': 2.1327905140098524, 'fill_conditional_roi': -0.009738565015733835, 'maker_claim_allowed': False, 'note': 'shadow_sim cache <15 dates: diagnostic only; no maker-ROI claim'}.
- Required artifacts: `research/freebuff_runs/fbq766_ml_hierarchical_tail_calibration.md`, `research/freebuff_runs/fbq766_ml_hierarchical_tail_calibration.json`, `research/freebuff_runs/fbq766_ml_hierarchical_tail_calibration_preds.csv`, `research/freebuff_runs/fbq766_ml_hierarchical_tail_calibration.py`.

