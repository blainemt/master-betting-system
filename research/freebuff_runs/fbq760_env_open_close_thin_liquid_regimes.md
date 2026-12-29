# FBQ-760: Opening, closing and live prices in thin versus liquid markets

**Verdict: NO EDGE.** Conditional hypotheses did not improve OOS Brier/log-loss over parent and market baselines in both F1 and F2 with the required CIs, and/or no fee-adjusted ROI arm cleared CI/BH/Holm/n>=50.

Research-only audit. No live APIs, no orders, no secrets, no database writes, no git commit/push. All study files were written only inside `research/freebuff_runs/`.

## 1. Executive summary and promotion gate

- FBQ-719 H1: historical opening-to-closing moves made while many books agree (low cross-book dispersion) should be more informative than moves made while books disagree; tested on real-vig historical odds in F1/F2 and separately with a Kalshi-internal cross-alt-line analogue in F3.
- FBQ-719 H2: within Kalshi, disagreement across adjacent alternate lines at the first quote should predict later convergence of the main line toward the ladder-implied level; tested on the Dec-2026 quote_time_log panel.
- DISC-007 H1: thin markets whose quoted depth repeatedly disappears before tip should have larger calibration error than thin markets defined only by low volume; tested with train-only thresholds on the F3 OOS window.
- DISC-007 H2: liquid live markets should overreact less than thin live markets to a single scoring run; tested with candle mids around extracted scoring runs, with pregame vs live calibration reported separately.
- Final verdict from all predeclared gates: **NO EDGE**.

### Predeclared gates
- `hist_h1_F1_beats_parent_and_market`: `False`
- `hist_h1_F2_beats_parent_and_market`: `False`
- `hist_h1_both_folds_pred_pass`: `False`
- `f3_h1h2_beats_parent_and_mid_ask`: `False`
- `f3_coverage_ok`: `True`
- `f3_n_tickers`: `65131`
- `f3_n_dates`: `24`
- `roi_kalshi_executable_pass`: `False`
- `guardrail1_no_synthetic_ask_roi`: `True`
- `guardrail2_et_and_full_f3_coverage`: `True`
- `guardrail3_no_maker_claim`: `True`
- `maker_claim_allowed`: `False`
- `feat_disc_tests`: `10`
- `feat_disc_bh_sig`: `0`
- `live_rows`: `7002`
- `depth_tests`: `4`
- `edge_eligible_all`: `False`

Gate detail for the predeclared Kalshi-executable ROI arms:
- `F3_H1_AGREE_STEAM_T2_30`: ROI=-0.0548, CI gid=[-0.1175, 0.0062], CI date=[-0.0928, -0.0138], p=0.9935, q_bh=1.0000, q_holm=1.0000, n=816, pass=False
- `F3_H2_CONV_T2_30`: ROI=-0.0476, CI gid=[-0.0778, -0.0189], CI date=[-0.0709, -0.0225], p=1.0000, q_bh=1.0000, q_holm=1.0000, n=2443, pass=False
- `F3_MODEL_EDGE_H1H2_T2_30`: ROI=-0.3097, CI gid=[-0.5392, -0.0970], CI date=[-0.4844, -0.0126], p=0.9965, q_bh=1.0000, q_holm=1.0000, n=58, pass=False

## 2. Data, ET alignment, excluded dates and fee convention

- All calendar/date joins convert UTC timestamps to `America/New_York` ET slate date before grouping. `2026-11-28` and `2026-11-29` are excluded everywhere.
- Exact fee convention: taker rate `0.07`; per-contract fee = `ceil(7 * p * (1 - p)) / 100` dollars. Every Kalshi ROI arm is post-fee at the real ask and requires spread <= 0.03 for execution arms and <= 0.05 for panels.
- CoS-064 guardrail 1: the banned `fs_parlay_legs.parquet` `translated_main_fair` rows were never used (audit count `631,421`, used `0`); F1/F2 ROI uses real-vig `consensus_main`/`book_contract` asks, F3 ROI uses real Kalshi asks.
- Historical odds panel audit: `{'raw_rows': 689912, 'used_book_rows': 669410, 'snapshot_rows': 195568, 'seasons': {'2023-24': 60667, '2024-25': 57401, '2025-26': 77500}, 'sports': {'NBA': 129309, 'NFL': 53923, 'NHL': 12336}, 'excluded_nov28_29': True, 'et_slate_date_joins': True, 'source': 'gh018_work/odds_quotes.parquet (derived from data/odds_hist.db)'}`.
- Historical real-vig outcomes: rows `123963`, by sport `{'NBA': 73146, 'NFL': 40766, 'NHL': 10051}`, by season `{'2023-24': 41187, '2024-25': 41586, '2025-26': 41190}`, by price source `{'consensus_main': 73146, 'book_contract': 50817}`; `translated_main_fair_used=0`.
- Historical fold panels (train->test, chronology asserted, zero event_id overlap): `[('F1', 38369, 38338, 0), ('F2', 76707, 37926, 0)]`.
- F3 coverage: raw quote_time_log+results.jsonl panel tickers `65131`, ET dates `24`; entry-panel tickers `28854`, ET dates `19`, panel rows `102273`, OOS rows `31281`.
- F3 train dates `['2026-12-03', '2026-12-04', '2026-12-05', '2026-12-06', '2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-14', '2026-12-16', '2026-12-17']`; F3 OOS dates `['2026-12-18', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25']` (final five ET dates, no Nov 28-29 fitting).
- F3 coverage by sport: `{'NBA': {'rows': 52211, 'tickers': 14119, 'games': 109, 'dates': 17, 'primary_rows': 13996}, 'NCAAB': {'rows': 42228, 'tickers': 12614, 'games': 655, 'dates': 18, 'primary_rows': 12282}, 'NHL': {'rows': 7834, 'tickers': 2121, 'games': 99, 'dates': 14, 'primary_rows': 2098}}`.
- Lead-time windows: `T12_6`=[360,720] min, `T6_2`=[120,360], `T2_30`=[30,120] (primary), `T30_0`=[0,30]; bid/ask valid and spread <= 0.05.

## 3. Methods

- Historical legs are built per `(sport, ET date, event, market, line, player)`: `open` = last pre-tip snapshot (max `mt`), `close` = first pre-tip snapshot (min `mt`), `entry` = last snapshot with `mt>60` when present else close.
- H1 features: `oc_move_e, oc_agree, disp_open, log_n_books_open` added to core `logit_entry, disp_std, disp_iqr, ovr, ovr_std, ss_gap, abs_ss_gap, has_prev, cons_move_prev, sharp_move_prev, soft_move_prev, has_soft, log_n_books, log_mt, abs_d50, disp_x_absd50, ssgap_x_absd50`; `oc_agree` is the open->entry consensus move zeroed unless open cross-book dispersion is at or below the train-fold q33.
- Models are `OffsetLogit` (fixed logit offset on the entry/close mid, L2) fit only on the training fold; thresholds (q33 dispersion, q60 move, q66 ladder residual, q75 depth gap, q25 open volume) are always train-derived.
- F3 models: `spread, log_mt, abs_d50, overround, kal_steam, kal_move_open, has_prev_snap, has_model, model_resid, has_xline, log_n_snap` core, plus `xline_open_std, oc_agree_kal, log_n_books_open_kal` for H1, `h2_resid_open, h2_resid_high` for H2, and `depth_gap_share, log_open_vol` for the depth regime.
- H2 uses a leave-one-out linear `mid ~ line` residual per `(series,gid,player,ts)` group with >=3 distinct alternate lines; `h2_resid_open` is the residual at the first quote, `h2_resid_close` at the last.
- Live H2/DISC-007: scoring runs are extracted from ESPN summaries (consecutive same-side scoring plays within 60s), candle mids are read at run end, +15s..+150s, and +150s; pregame liquidity thresholds use the train window (`<= 2026-12-16`) medians of open volume and depth gap.
- Feature discovery (t2735u): `FD3_EFG_LUCK, FD4_OPP_PF, FD5_BREADTH, FD1_Q1SUB, FD2_3PAR, FD3_EFG_LUCK, FD4_OPP_PF` tested walk-forward and BH/Holm-corrected inside the `feat_disc` family.
- Inference: `B=2000` bootstrap, clustered by game and by ET date; global and family BH/Holm across all finite-p tests; no claim without CI + multiplicity control.

## 4. Results

### 4.1 Historical F1/F2 open/close H1 models (real-vig, OOS)

| id | n | games | dates | Brier | dBr parent | CI gid dBr | CI date dBr | dLL parent | CI gid dLL | p | q_bh | q_holm |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| H1/ALL/F1/M_HIST_CORE | 38338 | 720 | 190 | 0.2438 | 0.0000 | [-0.0002, 0.0003] | [-0.0002, 0.0003] | 0.0001 | [-0.0005, 0.0007] | 0.6352 | 1.0000 | 1.0000 |
| H1/ALL/F1/M_HIST_H1 | 38338 | 720 | 190 | 0.2441 | 0.0004 | [0.0002, 0.0006] | [0.0002, 0.0006] | 0.0009 | [0.0005, 0.0015] | 1.0000 | 1.0000 | 1.0000 |
| H1/NBA/F1/M_HIST_CORE | 23580 | 435 | 161 | 0.2449 | -0.0000 | [-0.0004, 0.0004] | [-0.0004, 0.0003] | -0.0001 | [-0.0008, 0.0007] | 0.5017 | 1.0000 | 1.0000 |
| H1/NBA/F1/M_HIST_H1 | 23580 | 435 | 161 | 0.2465 | 0.0015 | [0.0009, 0.0023] | [0.0009, 0.0023] | 0.0069 | [0.0039, 0.0106] | 1.0000 | 1.0000 | 1.0000 |
| H1/NFL/F1/M_HIST_CORE | 11899 | 190 | 49 | 0.2416 | 0.0003 | [0.0000, 0.0005] | [0.0001, 0.0005] | 0.0006 | [0.0001, 0.0011] | 0.9970 | 1.0000 | 1.0000 |
| H1/NFL/F1/M_HIST_H1 | 11899 | 190 | 49 | 0.2416 | -0.0000 | [-0.0001, 0.0000] | [-0.0001, 0.0000] | 0.0001 | [-0.0001, 0.0004] | 0.9980 | 1.0000 | 1.0000 |
| H1/NHL/F1/M_HIST_CORE | 2859 | 95 | 95 | 0.2623 | 0.0185 | [0.0101, 0.0277] | [0.0102, 0.0275] | 0.0556 | [0.0315, 0.0828] | 1.0000 | 1.0000 | 1.0000 |
| H1/NHL/F1/M_HIST_H1 | 2859 | 95 | 95 | 0.2618 | -0.0005 | [-0.0008, -0.0003] | [-0.0007, -0.0003] | -0.0026 | [-0.0038, -0.0016] | 1.0000 | 1.0000 | 1.0000 |
| H1/ALL/F2/M_HIST_CORE | 37926 | 713 | 188 | 0.2459 | -0.0000 | [-0.0003, 0.0002] | [-0.0003, 0.0002] | -0.0000 | [-0.0005, 0.0005] | 0.4948 | 1.0000 | 1.0000 |
| H1/ALL/F2/M_HIST_H1 | 37926 | 713 | 188 | 0.2459 | -0.0000 | [-0.0001, 0.0001] | [-0.0001, 0.0001] | -0.0000 | [-0.0002, 0.0001] | 0.4313 | 1.0000 | 1.0000 |
| H1/NBA/F2/M_HIST_CORE | 22137 | 428 | 159 | 0.2457 | 0.0001 | [-0.0003, 0.0005] | [-0.0003, 0.0005] | 0.0002 | [-0.0006, 0.0010] | 0.7266 | 1.0000 | 1.0000 |
| H1/NBA/F2/M_HIST_H1 | 22137 | 428 | 159 | 0.2457 | 0.0000 | [-0.0000, 0.0001] | [-0.0000, 0.0001] | 0.0001 | [-0.0001, 0.0002] | 0.7511 | 1.0000 | 1.0000 |
| H1/NFL/F2/M_HIST_CORE | 12848 | 194 | 48 | 0.2479 | 0.0001 | [-0.0004, 0.0007] | [-0.0004, 0.0007] | 0.0003 | [-0.0008, 0.0014] | 0.7271 | 1.0000 | 1.0000 |
| H1/NFL/F2/M_HIST_H1 | 12848 | 194 | 48 | 0.2495 | 0.0016 | [0.0008, 0.0026] | [0.0007, 0.0026] | 0.0041 | [0.0019, 0.0062] | 1.0000 | 1.0000 | 1.0000 |
| H1/NHL/F2/M_HIST_CORE | 2941 | 91 | 91 | 0.2396 | -0.0011 | [-0.0023, 0.0000] | [-0.0023, 0.0001] | -0.0025 | [-0.0050, -0.0001] | 0.0330 | 0.2639 | 1.0000 |
| H1/NHL/F2/M_HIST_H1 | 2941 | 91 | 91 | 0.2402 | 0.0006 | [-0.0001, 0.0012] | [-0.0000, 0.0012] | 0.0012 | [-0.0002, 0.0025] | 0.9665 | 1.0000 | 1.0000 |

### 4.2 Historical H1 information tests (is the move informative?)

| id | n | dates | d brier | CI date | d logloss | CI date ll | diff | CI date | p | q_bh |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| H1INFO/ALL/F1/low_disp | 11477 | 190 | 0.0000 | [-0.0001, 0.0001] | 0.0001 | [-0.0001, 0.0002] | n/a | n/a | 0.7321 | 1.0000 |
| H1INFO/ALL/F1/high_disp | 16813 | 189 | -0.0000 | [-0.0001, 0.0000] | -0.0000 | [-0.0001, 0.0001] | n/a | n/a | 0.2554 | 1.0000 |
| H1INFO/ALL/F1/contrast | 28290 | None | 0.0000 | [-0.0001, 0.0001] | n/a | n/a | n/a | n/a | 0.7751 | 1.0000 |
| H1INFO/NBA/F1/low_disp | 3799 | 161 | -0.0000 | [-0.0002, 0.0002] | -0.0000 | [-0.0004, 0.0004] | n/a | n/a | 0.4588 | 1.0000 |
| H1INFO/NBA/F1/high_disp | 13498 | 161 | -0.0000 | [-0.0001, 0.0000] | -0.0000 | [-0.0001, 0.0001] | n/a | n/a | 0.3333 | 1.0000 |
| H1INFO/NBA/F1/contrast | 17297 | None | -0.0000 | [-0.0002, 0.0002] | n/a | n/a | n/a | n/a | 0.4643 | 1.0000 |
| H1INFO/NFL/F1/low_disp | 6734 | 49 | -0.0000 | [-0.0001, 0.0000] | -0.0000 | [-0.0001, 0.0000] | n/a | n/a | 0.3908 | 1.0000 |
| H1INFO/NFL/F1/high_disp | 2603 | 49 | -0.0000 | [-0.0000, 0.0000] | -0.0000 | [-0.0001, 0.0000] | n/a | n/a | 0.4588 | 1.0000 |
| H1INFO/NFL/F1/contrast | 9337 | None | -0.0000 | [-0.0001, 0.0000] | n/a | n/a | n/a | n/a | 0.4698 | 1.0000 |
| H1INFO/NHL/F1/low_disp | 944 | 95 | 0.0005 | [-0.0001, 0.0011] | 0.0009 | [-0.0002, 0.0022] | n/a | n/a | 0.9360 | 1.0000 |
| H1INFO/NHL/F1/high_disp | 712 | 94 | -0.0001 | [-0.0004, 0.0001] | -0.0002 | [-0.0009, 0.0003] | n/a | n/a | 0.2359 | 1.0000 |
| H1INFO/NHL/F1/contrast | 1656 | None | 0.0006 | [0.0000, 0.0013] | n/a | n/a | n/a | n/a | 0.9795 | 1.0000 |
| H1INFO/ALL/F2/low_disp | 12841 | 188 | -0.0003 | [-0.0006, -0.0001] | -0.0007 | [-0.0012, -0.0002] | n/a | n/a | 0.0020 | 0.0228 |
| H1INFO/ALL/F2/high_disp | 12364 | 187 | -0.0002 | [-0.0003, -0.0001] | -0.0004 | [-0.0007, -0.0001] | n/a | n/a | 0.0015 | 0.0228 |
| H1INFO/ALL/F2/contrast | 25205 | None | -0.0001 | [-0.0004, 0.0001] | n/a | n/a | n/a | n/a | 0.1379 | 0.9195 |
| H1INFO/NBA/F2/low_disp | 3896 | 159 | -0.0008 | [-0.0014, -0.0003] | -0.0017 | [-0.0029, -0.0007] | n/a | n/a | 0.0010 | 0.0200 |
| H1INFO/NBA/F2/high_disp | 9705 | 158 | -0.0001 | [-0.0002, 0.0000] | -0.0002 | [-0.0004, 0.0000] | n/a | n/a | 0.0385 | 0.2799 |
| H1INFO/NBA/F2/contrast | 13601 | None | -0.0007 | [-0.0013, -0.0002] | n/a | n/a | n/a | n/a | 0.0010 | 0.0200 |
| H1INFO/NFL/F2/low_disp | 7602 | 48 | -0.0001 | [-0.0005, 0.0001] | -0.0003 | [-0.0009, 0.0003] | n/a | n/a | 0.1674 | 1.0000 |
| H1INFO/NFL/F2/high_disp | 2333 | 48 | -0.0006 | [-0.0012, -0.0001] | -0.0013 | [-0.0024, -0.0002] | n/a | n/a | 0.0160 | 0.1422 |
| H1INFO/NFL/F2/contrast | 9935 | None | 0.0005 | [0.0000, 0.0010] | n/a | n/a | n/a | n/a | 0.9755 | 1.0000 |
| H1INFO/NHL/F2/low_disp | 1343 | 91 | 0.0000 | [-0.0004, 0.0005] | 0.0001 | [-0.0008, 0.0009] | n/a | n/a | 0.5797 | 1.0000 |
| H1INFO/NHL/F2/high_disp | 326 | 81 | -0.0004 | [-0.0009, -0.0000] | -0.0008 | [-0.0019, -0.0001] | n/a | n/a | 0.0160 | 0.1422 |
| H1INFO/NHL/F2/contrast | 1669 | None | 0.0005 | [-0.0001, 0.0011] | n/a | n/a | n/a | n/a | 0.9430 | 1.0000 |

Negative `d` means close beats open (the move carried information); for `contrast`, negative means agreed moves (low dispersion) are more informative than high-dispersion moves, which is the FBQ-719 H1 claim.

### 4.3 Historical H1 post-fee ROI proxy (real-vig consensus_main ask)

| id | n | games | dates | ROI | CI gid | CI date | hit | avg price | p | q_bh | q_holm | price_is_kalshi |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| H1_ROI/ALL/F1/AGREE_STEAM | 3799 | 435 | 161 | -0.0368 | [-0.0657, -0.0041] | [-0.0658, -0.0084] | 0.5293 | 0.5296 | 0.9940 | 1.0000 | 1.0000 | False |
| H1_ROI/NBA/F1/AGREE_STEAM | 3799 | 435 | 161 | -0.0368 | [-0.0656, -0.0059] | [-0.0670, -0.0090] | 0.5293 | 0.5296 | 0.9925 | 1.0000 | 1.0000 | False |
| H1_ROI/ALL/F2/AGREE_STEAM | 3896 | 428 | 159 | -0.0686 | [-0.1003, -0.0370] | [-0.1032, -0.0349] | 0.5144 | 0.5323 | 1.0000 | 1.0000 | 1.0000 | False |
| H1_ROI/NBA/F2/AGREE_STEAM | 3896 | 428 | 159 | -0.0686 | [-0.0993, -0.0378] | [-0.1024, -0.0349] | 0.5144 | 0.5323 | 1.0000 | 1.0000 | 1.0000 | False |

This arm is a real-vig book-ask proxy with the exact Kalshi fee formula; it is **not** Kalshi-executable and is never used for the EDGE gate.

### 4.4 F3 Kalshi OOS models (H1 / H2 / depth)

| id | n | games | dates | Brier | dBr mid | CI gid dBr mid | CI date dBr mid | dLL mid | CI gid dLL mid | p | q_bh | q_holm |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F3/ALL/T2_30/M_KAL_CORE | 8777 | 210 | 5 | 0.1270 | 0.0000 | [-0.0002, 0.0002] | [-0.0004, 0.0003] | -0.0000 | [-0.0006, 0.0006] | 0.5482 | 1.0000 | 1.0000 |
| F3/ALL/T2_30/M_KAL_DEPTH | 8777 | 210 | 5 | 0.1270 | 0.0000 | [-0.0002, 0.0003] | [-0.0005, 0.0004] | 0.0001 | [-0.0007, 0.0008] | 0.7191 | 1.0000 | 1.0000 |
| F3/ALL/T2_30/M_KAL_H1 | 8777 | 210 | 5 | 0.1272 | 0.0002 | [-0.0001, 0.0005] | [-0.0001, 0.0005] | 0.0006 | [-0.0002, 0.0014] | 0.9920 | 1.0000 | 1.0000 |
| F3/ALL/T2_30/M_KAL_H1H2 | 8777 | 210 | 5 | 0.1273 | 0.0003 | [0.0000, 0.0006] | [-0.0000, 0.0006] | 0.0008 | [-0.0001, 0.0017] | 1.0000 | 1.0000 | 1.0000 |
| F3/ALL/T2_30/M_KAL_H2 | 8777 | 210 | 5 | 0.1271 | 0.0001 | [-0.0001, 0.0004] | [-0.0003, 0.0004] | 0.0003 | [-0.0004, 0.0010] | 1.0000 | 1.0000 | 1.0000 |
| F3/NBA/T2_30/M_KAL_CORE | 5586 | 45 | 5 | 0.1321 | 0.0002 | [-0.0000, 0.0005] | [-0.0001, 0.0004] | 0.0006 | [-0.0001, 0.0013] | 0.9655 | 1.0000 | 1.0000 |
| F3/NBA/T2_30/M_KAL_DEPTH | 5586 | 45 | 5 | 0.1322 | 0.0003 | [-0.0000, 0.0006] | [-0.0003, 0.0006] | 0.0008 | [-0.0002, 0.0017] | 0.9495 | 1.0000 | 1.0000 |
| F3/NBA/T2_30/M_KAL_H1 | 5586 | 45 | 5 | 0.1324 | 0.0005 | [0.0002, 0.0009] | [0.0001, 0.0008] | 0.0014 | [0.0004, 0.0024] | 1.0000 | 1.0000 | 1.0000 |
| F3/NBA/T2_30/M_KAL_H1H2 | 5586 | 45 | 5 | 0.1324 | 0.0005 | [0.0001, 0.0009] | [0.0001, 0.0007] | 0.0014 | [0.0004, 0.0024] | 1.0000 | 1.0000 | 1.0000 |
| F3/NBA/T2_30/M_KAL_H2 | 5586 | 45 | 5 | 0.1321 | 0.0002 | [-0.0000, 0.0005] | [-0.0001, 0.0004] | 0.0007 | [-0.0001, 0.0014] | 0.9665 | 1.0000 | 1.0000 |

Same rows vs the executable ask baseline:
| id | n | games | dates | Brier | dBr ask | CI gid dBr ask | CI date dBr ask | dLL ask | CI gid dLL ask | p | q_bh | q_holm |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F3/ALL/T2_30/M_KAL_CORE | 8777 | 210 | 5 | 0.1270 | -0.0001 | [-0.0005, 0.0003] | [-0.0007, 0.0003] | -0.0006 | [-0.0022, 0.0010] | 0.5482 | 1.0000 | 1.0000 |
| F3/ALL/T2_30/M_KAL_DEPTH | 8777 | 210 | 5 | 0.1270 | -0.0001 | [-0.0005, 0.0003] | [-0.0008, 0.0003] | -0.0005 | [-0.0021, 0.0010] | 0.7191 | 1.0000 | 1.0000 |
| F3/ALL/T2_30/M_KAL_H1 | 8777 | 210 | 5 | 0.1272 | 0.0001 | [-0.0003, 0.0005] | [-0.0004, 0.0005] | -0.0000 | [-0.0016, 0.0015] | 0.9920 | 1.0000 | 1.0000 |
| F3/ALL/T2_30/M_KAL_H1H2 | 8777 | 210 | 5 | 0.1273 | 0.0002 | [-0.0002, 0.0006] | [-0.0003, 0.0006] | 0.0002 | [-0.0013, 0.0018] | 1.0000 | 1.0000 | 1.0000 |
| F3/ALL/T2_30/M_KAL_H2 | 8777 | 210 | 5 | 0.1271 | -0.0000 | [-0.0004, 0.0004] | [-0.0006, 0.0004] | -0.0003 | [-0.0019, 0.0012] | 1.0000 | 1.0000 | 1.0000 |
| F3/NBA/T2_30/M_KAL_CORE | 5586 | 45 | 5 | 0.1321 | -0.0000 | [-0.0004, 0.0004] | [-0.0004, 0.0003] | -0.0004 | [-0.0017, 0.0011] | 0.9655 | 1.0000 | 1.0000 |
| F3/NBA/T2_30/M_KAL_DEPTH | 5586 | 45 | 5 | 0.1322 | 0.0000 | [-0.0004, 0.0005] | [-0.0005, 0.0004] | -0.0002 | [-0.0018, 0.0013] | 0.9495 | 1.0000 | 1.0000 |
| F3/NBA/T2_30/M_KAL_H1 | 5586 | 45 | 5 | 0.1324 | 0.0003 | [-0.0002, 0.0008] | [-0.0002, 0.0007] | 0.0004 | [-0.0012, 0.0021] | 1.0000 | 1.0000 | 1.0000 |
| F3/NBA/T2_30/M_KAL_H1H2 | 5586 | 45 | 5 | 0.1324 | 0.0003 | [-0.0002, 0.0008] | [-0.0002, 0.0007] | 0.0004 | [-0.0012, 0.0022] | 1.0000 | 1.0000 | 1.0000 |
| F3/NBA/T2_30/M_KAL_H2 | 5586 | 45 | 5 | 0.1321 | -0.0000 | [-0.0004, 0.0004] | [-0.0004, 0.0002] | -0.0003 | [-0.0017, 0.0011] | 0.9665 | 1.0000 | 1.0000 |

### 4.5 F3 H1/H2 mechanism tests and post-fee ROI arms

| id | n | dates | d brier | CI date | d logloss | CI date ll | diff | CI date | p | q_bh |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| H2/ALL/F3/convergence | 2670 | 5 | n/a | n/a | n/a | n/a | n/a | [-0.0573, -0.0054] | 0.0020 | 0.0228 |
| H2/ALL/F3/move_predict | 1342 | None | n/a | n/a | n/a | n/a | n/a | [0.4627, 0.5265] | 1.0000 | 1.0000 |

| id | n | games | dates | ROI | CI gid | CI date | hit | avg price | p | q_bh | q_holm | price_is_kalshi |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F3_H1_AGREE_STEAM_T2_30 | 816 | 158 | 5 | -0.0548 | [-0.1175, 0.0062] | [-0.0928, -0.0138] | 0.5527 | 0.5684 | 0.9935 | 1.0000 | 1.0000 | True |
| F3_H2_CONV_T2_30 | 2443 | 177 | 5 | -0.0476 | [-0.0778, -0.0189] | [-0.0709, -0.0225] | 0.4351 | 0.4430 | 1.0000 | 1.0000 | 1.0000 | True |
| F3_MODEL_EDGE_H1H2_T2_30 | 58 | 24 | 5 | -0.3097 | [-0.5392, -0.0970] | [-0.4844, -0.0126] | 0.3621 | 0.5048 | 0.9965 | 1.0000 | 1.0000 | True |

### 4.6 DISC-007 H1: depth-thin vs volume-thin calibration (F3 OOS)

| id | n1 | n0 | dates | d brier | CI date | p | q_bh |
| --- | --- | --- | --- | --- | --- | --- | --- |
| DEPTH/ALL/F3/mid/depth_vs_vol | 350 | 2908 | 5 | 0.0423 | [0.0155, 0.0719] | 0.9915 | 1.0000 |
| DEPTH/ALL/F3/mid/depth_vs_liquid | 350 | 5035 | 5 | 0.0064 | [-0.0210, 0.0248] | 0.7306 | 1.0000 |
| DEPTH/ALL/F3/ask/depth_vs_vol | 350 | 2908 | 5 | 0.0426 | [0.0168, 0.0756] | 0.9980 | 1.0000 |
| DEPTH/ALL/F3/ask/depth_vs_liquid | 350 | 5035 | 5 | 0.0067 | [-0.0212, 0.0273] | 0.7341 | 1.0000 |

Positive `d brier` means the depth-disappearing thin group is worse calibrated than the volume-thin group (DISC-007 H1).

### 4.7 DISC-007 H2: live scoring-run reaction, thin vs liquid

- Live run rows `8240` (thin/liquid `7002`), NBA games `63`, NCAAB games `431`, ET dates `10`, missing ticker `26`; regime counts `{'liquid': 6821, 'unknown': 1238, 'thin': 181}`; by sport `{'NCAAB': 4297, 'NBA': 2705}`.
| id | n | dates | d brier | CI date | d logloss | CI date ll | diff | CI date | p | q_bh |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| LIVE/abs_reaction/thin_vs_liquid | None | 10 | n/a | n/a | n/a | n/a | 0.0142 | [0.0117, 0.0156] | 0.6592 | 1.0000 |
| LIVE/rev_against/thin_vs_liquid | None | 10 | n/a | n/a | n/a | n/a | 0.0114 | [0.0107, 0.0121] | 0.6592 | 1.0000 |
| LIVE/brier_post/thin_vs_liquid | None | 10 | n/a | n/a | n/a | n/a | -0.0428 | [-0.0556, -0.0325] | 0.0005 | 0.0200 |
| LIVE/brier_rev/thin_vs_liquid | None | 10 | n/a | n/a | n/a | n/a | -0.0418 | [-0.0527, -0.0319] | 0.0005 | 0.0200 |
| LIVE/pregame_vs_live/thin | 181 | 1 | n/a | n/a | n/a | n/a | -0.1219 | n/a | 1.0000 | 1.0000 |
| LIVE/pregame_vs_live/liquid | 6821 | 10 | n/a | n/a | n/a | n/a | -0.0616 | [-0.0801, -0.0503] | 1.0000 | 1.0000 |
| LIVE/pregame_brier/thin_vs_liquid | None | 10 | n/a | n/a | n/a | n/a | 0.0176 | [0.0050, 0.0307] | 0.6527 | 1.0000 |

Positive `diff` means the thin regime is worse (larger |reaction|, larger reversal-against, larger brier). `LIVE|pregame_vs_live|*` compares pregame T2_30 mid brier with post-run live mid brier inside each regime.

### 4.8 Feature discovery (t2735u)

| id | fold | n | games | dates | Brier | dBr parent | CI gid dBr | CI date dBr | dLL parent | CI gid dLL | p | q_bh | q_holm |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| FD/NBA/F1/FD3_EFG_LUCK | 23580 | 435 | 161 | 0.2450 | 0.0000 | [-0.0000, 0.0001] | [-0.0000, 0.0001] | 0.0001 | [-0.0001, 0.0003] | 0.8841 | 1.0000 | 1.0000 |
| FD/NBA/F1/FD4_OPP_PF | 23580 | 435 | 161 | 0.2449 | 0.0000 | [-0.0001, 0.0001] | [-0.0001, 0.0001] | 0.0000 | [-0.0002, 0.0003] | 0.5387 | 1.0000 | 1.0000 |
| FD/NBA/F1/FD5_BREADTH | 23580 | 435 | 161 | 0.2450 | 0.0001 | [-0.0001, 0.0002] | [-0.0001, 0.0002] | 0.0001 | [-0.0002, 0.0004] | 0.7911 | 1.0000 | 1.0000 |
| FD/NBA/F2/FD3_EFG_LUCK | 22137 | 428 | 159 | 0.2457 | -0.0000 | [-0.0000, 0.0000] | [-0.0000, 0.0000] | -0.0000 | [-0.0001, 0.0000] | 0.7036 | 1.0000 | 1.0000 |
| FD/NBA/F2/FD4_OPP_PF | 22137 | 428 | 159 | 0.2458 | 0.0001 | [-0.0000, 0.0002] | [-0.0000, 0.0002] | 0.0002 | [-0.0000, 0.0004] | 0.9635 | 1.0000 | 1.0000 |
| FD/NBA/F2/FD5_BREADTH | 22137 | 428 | 159 | 0.2457 | -0.0000 | [-0.0000, 0.0000] | [-0.0000, 0.0000] | -0.0000 | [-0.0000, 0.0001] | 0.7271 | 1.0000 | 1.0000 |
| FD/NBA_F3/FD1_Q1SUB | 5586 | 45 | 5 | 0.1324 | -0.0000 | [-0.0002, 0.0002] | [-0.0001, 0.0001] | -0.0001 | [-0.0007, 0.0006] | 0.9565 | 1.0000 | 1.0000 |
| FD/NBA_F3/FD2_3PAR | 5586 | 45 | 5 | 0.1325 | 0.0001 | [-0.0001, 0.0003] | [-0.0000, 0.0003] | 0.0003 | [-0.0001, 0.0008] | 0.9990 | 1.0000 | 1.0000 |
| FD/NBA_F3/FD3_EFG_LUCK | 5586 | 45 | 5 | 0.1324 | -0.0000 | [-0.0000, 0.0000] | [-0.0000, 0.0000] | -0.0000 | [-0.0001, 0.0000] | 0.9610 | 1.0000 | 1.0000 |
| FD/NBA_F3/FD4_OPP_PF | 5586 | 45 | 5 | 0.1324 | -0.0000 | [-0.0002, 0.0001] | [-0.0002, 0.0001] | -0.0000 | [-0.0005, 0.0005] | 0.9565 | 1.0000 | 1.0000 |

Feature-discovery BH-significant candidates (family q<=0.05): `[]`.

### 4.9 Maker diagnostic (no maker claim)

- `maker_claim_allowed=False`; shadow cache rows `9989`, ET dates `10`, cells `2`, error `None`.
- Note: maker_fill_simulator.standardize_shadow_cache + cell_stats on fbq404_work/shadow_sim.parquet; strict min ask<=L at bid and bid+1c; diagnostic only, no maker ROI claim.
- No maker-priced ROI is claimed anywhere in this study.

## 5. Interpretation, strongest counterargument and limitations

- Strongest counterargument: cross-alt-line disagreement on Kalshi is not cross-book dispersion; any apparent H1/H2 signal could be Kalshi microstructure (ladder spacing, wide alt books) rather than informed agreement. The historical cross-book H1 test is therefore the primary evidence, and F3 is a Kalshi-internal analogue only.
- The historical H1 ROI arm is a real-vig book-ask proxy with Kalshi fees, not an executable Kalshi price; it can never satisfy the EDGE gate by itself.
- Depth (quoted size disappearing) and volume are correlated; the depth-vs-volume contrast is identified only in cells where the two definitions disagree (`depth_only` vs `vol_only`), so those cells are the binding sample.
- Live scoring-run reactions are measured on candle mids, not executable prices, and are used only for the calibration/overreaction mechanism test.
- All OOS tests use global BH and Holm control; nominal p-values without that control are not claimed as discoveries.

## 6. Reproducibility and artifacts

Run from repository root:

```bash
python3 research/freebuff_runs/fbq760_env_open_close_thin_liquid_regimes.py
python3 research/freebuff_runs/verify_study_evidence.py research/freebuff_runs/fbq760_env_open_close_thin_liquid_regimes.md
```

Artifacts:
- `fbq760_env_open_close_thin_liquid_regimes.py` (reproducible study script)
- `fbq760_env_open_close_thin_liquid_regimes.json` (machine-readable metrics, gates and audits)
- `fbq760_env_open_close_thin_liquid_regimes_preds.csv` (OOS predictions with `p_model,p_market,outcome,date,gid`)
- `fbq760_env_open_close_thin_liquid_regimes.md` (this report)
- `MASTER_FINDINGS.md` (append-only verified summary, written only after the verifier exits 0)

Runtime 153s; multiplicity applied to 80 finite-p tests; the verifier is run by `fbq760_env_open_close_thin_liquid_regimes.py` after this report is written and must exit 0 before the `MASTER_FINDINGS.md` append.
