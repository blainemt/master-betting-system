# FBQ-719: Cross-book dispersion, overround and sharp-steam filter for tight Kalshi entry windows

**Verdict: NO EDGE.** Fail-closed NO EDGE: genuine F3 direct cross-book dispersion unavailable (odds history ends 2026-10-21; Dec-2026 NCAAB has only DraftKings variants).

Research-only audit. No live APIs, no orders, no secrets, no database writes, no git commit/push. All files were written only inside `research/freebuff_runs/`.

## 1. Executive summary and promotion gate

- The study asked whether conditioning entry on historical cross-book dispersion, overround and sharp-vs-soft steam, and then requiring tight Kalshi spreads, produces post-fee OOS ROI above market baselines.
- Historical real-vig F1/F2 models were trained chronologically and compared with the no-vig consensus closing baseline `B1_market_close`; F3 used real Dec-2026 Kalshi asks with exact taker fee and compared with both mid and ask baselines.
- The genuine F3 direct cross-book dispersion gate is unavailable: historical odds end at `2026-10-21`, while F3 starts at `2026-12-03`, and the 2027 NCAAB overlap has only DraftKings / DraftKings Live Odds variants rather than independent books. The study therefore fails closed to `NO EDGE`; the F3 cross-alt-line proxy is reported only as a Kalshi-internal substitute, not a substitute gate variable.
- The banned `fs_parlay_legs.parquet` `translated_main_fair` rows were not used (audit count `631,421`, used `0`).
- Final verdict from all predeclared gates: **NO EDGE**.

### Predeclared gates
- `hist_filter_F1_ALL_pass`: `False`
- `hist_filter_F2_ALL_pass`: `False`
- `hist_filter_ALL_pass`: `False`
- `hist_filter_NBA_both_pass_info`: `False`
- `ncaab_wf_beats_close_info`: `True`
- `f3_primary_M_KAL_CRE_T2_30_ALL_both_mid_ask_pass`: `False`
- `f3_primary_M_KAL_CORE_T2_30_ALL_both_mid_ask_pass_info`: `False`
- `f3_filtered_ROI_primary_pass`: `False`
- `f3_direct_cross_book_dispersion_available`: `False`
- `frozen_eval_ok`: `True`
- `blind_recompute_ok`: `True`
- `maker_claim_allowed`: `False`
- `edge_eligible_all`: `False`

Gate detail for primary F3 filtered ROI arms:
- `F3_STEAM_CONT_T2_30`: ROI=-0.0370, CI gid=[-0.0650, -0.0083], CI date=[-0.0533, -0.0227], p=1.0000, q_bh=1.0000, q_holm=1.0000, ci/p pass=False, global multiplicity pass=False
- `F3_XLINE_CONT_T2_30`: ROI=-0.0538, CI gid=[-0.0974, -0.0114], CI date=[-0.0710, -0.0420], p=1.0000, q_bh=1.0000, q_holm=1.0000, ci/p pass=False, global multiplicity pass=False

## 2. Data, ET alignment, excluded dates and fee convention

- All calendar/date joins were performed after converting UTC timestamps to `America/New_York` ET slate date. November 28-29, 2026 (`2026-11-28`, `2026-11-29`) were excluded.
- Exact fee convention: taker rate `0.07`; per-contract fee = `ceil(7 * p * (1 - p)) / 100` dollars. All Kalshi ROI is post-fee at real asks.
- `odds_quotes.parquet` audit: fast real-vig panel has 689,912 rows, zero duplicate rows on `(sport_s,event_id,market,line,player_l,st,book)`, `age_h<=0` rows=5,205, `age_h` null=0, 13 books; season `2026-27` rows (15,297) are excluded from historical folds.
- Historical real-vig outcomes by sport: `{'NBA': 73146, 'NFL': 40766, 'NHL': 10051}`; by season: `{'2023-24': 41187, '2024-25': 41586, '2025-26': 41190}`; by price source: `{'consensus_main': 73146, 'book_contract': 50817}`.
- Historical fold panels: `[('F1', 114528, 0.05505203967588712), ('F2', 114528, 0.05505203967588712)]`.
- The NBA market translation maps `ast->player_assists`, `pts->player_points`, `reb->player_rebounds`, `tpm->player_threes`; NFL/NHL market names already match. After translation NBA joins `73,146/73,146`, NFL `40,766/40,766`, NHL `10,051/10,051`.

### Causal sharp-book roles and overround ranking

- `F1` train seasons `['2023-24']`: sharp books `['fanduel', 'draftkings']`; lowest median overround `[('fanduel', 0.05041), ('draftkings', 0.06227), ('betonlineag', 0.06406), ('bovada', 0.06775)]`.
- `F2` train seasons `['2023-24', '2024-25']`: sharp books `['fanduel', 'betonlineag']`; lowest median overround `[('fanduel', 0.05109), ('betonlineag', 0.06406), ('draftkings', 0.06522), ('bovada', 0.06775)]`.

### F3 coverage and lead-time windows

- F3 quote_time_log panel: total entry rows `102273`, OOS rows `31281`, train dates `['2026-12-03', '2026-12-04', '2026-12-05', '2026-12-06', '2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-14', '2026-12-16', '2026-12-17']`, OOS dates `['2026-12-18', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25']`.
- F3 coverage by sport: `{'NBA': {'rows': 52211, 'tickers': 14119, 'games': 109, 'dates': 17, 'primary_rows': 13996}, 'NCAAB': {'rows': 42228, 'tickers': 12614, 'games': 655, 'dates': 18, 'primary_rows': 12282}, 'NHL': {'rows': 7834, 'tickers': 2121, 'games': 99, 'dates': 14, 'primary_rows': 2098}}`.
- F3 windows: `T12_6` = [360,720] min, `T6_2` = [120,360], `T2_30` = [30,120] (primary), `T30_0` = [0,30]; bid/ask valid and spread <= 0.05.
- F3 cross-alt-line dispersion is a Kalshi-internal proxy at exact shared snapshot timestamps; it is not independent cross-book dispersion.

## 3. Methods

- Historical models use `OffsetLogit` with fixed logit-offset and L2 regularization; folds are F1 train `2023-24` -> test `2024-25`, F2 train `2023-24..2024-25` -> test `2025-26`, chronological and zero event/gid overlap enforced.
- Historical entry = last pre-tip snapshot with `mt>60` if one exists, else last pre-tip snapshot; historical close = last pre-tip snapshot (`min mt`). This handles the 2023-24 sparse early-window limitation; the true entry/close lag share is reported above.
- Historical core features: `logit_entry, disp_std, disp_iqr, ovr, ovr_std, ss_gap, abs_ss_gap, has_prev, cons_move_prev, sharp_move_prev, soft_move_prev, has_soft, log_n_books, log_mt, abs_d50, disp_x_absd50, ssgap_x_absd50`.
- Creative historical variables: `xline_p_std` (CV1), `ss_ovr_gap` (CV2), `steam_recent` (CV3); each was added alone to `HIST_CORE` and evaluated OOS.
- `M_HIST_FILTER` filters on train-derived q70 thresholds for `disp_std` and `abs_ss_gap` with `has_soft>=1`; thresholds are fit only on the training fold.
- F3 core features: `spread, log_mt, abs_d50, overround, kal_steam, kal_move_open, has_prev_snap, has_model, model_resid, has_xline, log_n_snap`; CRE adds `xline_mid_std`, `overround_excess`, `steam_recent`.
- F3 models fit on all pre-tightening windows of chronological training dates and are scored OOS on the final five ET dates; all model tests use both mid and ask market baselines and both gid and date clustered bootstraps.
- F3 ROI arms use exact Kalshi ask, exact ceil fee, and chosen YES/NO side; `STEAM_CONT` bets the steam direction, `STEAM_FADE` fades it, `XLINE_CONT` requires cross-alt-line dispersion, and `MODEL_EDGE_3C` requires tight spread, steam, cross-alt-line dispersion and >=0.03 post-fee model edge. All primary-window filtered arms are in the global and family BH/Holm adjustments.
- Inference: `B=2000` clustered bootstrap by game and ET date; global BH and Holm across all finite-p tests; frozen evaluator and blind recomputation on the primary F3 OOS predictions. No claim is promoted without CI and multiplicity control.
- NCAAB secondary work uses chronological WF folds `2024->2025`, `2024-25->2026`, `2024-25-26->2027`, and reports coverage limitations.

## 4. Results

### 4.1 Historical F1/F2 OOS model results vs B1_market_close

| id | fold | sport | model | n | games | dates | Brier model | dBr close | CI gid dBr | CI date dBr | dLL close | CI gid dLL | p | q_bh |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| HIST/ALL/F1/M_HIST_CORE | F1 | ALL | M_HIST_CORE | 38317 | 720 | 190 | 0.2442 | 0.0005 | [0.0001, 0.0008] | [0.0001, 0.0008] | 0.0010 | [0.0003, 0.0018] | 0.9965 | 1.0000 |
| HIST/ALL/F1/M_HIST_CRE | F1 | ALL | M_HIST_CRE | 38317 | 720 | 190 | 0.2477 | 0.0039 | [0.0028, 0.0051] | [0.0028, 0.0053] | 0.0455 | [0.0337, 0.0580] | 1.0000 | 1.0000 |
| HIST/ALL/F1/M_HIST_FILTER | F1 | ALL | M_HIST_FILTER | 10120 | 712 | 188 | 0.2519 | 0.0052 | [0.0034, 0.0073] | [0.0033, 0.0073] | 0.0591 | [0.0402, 0.0805] | 1.0000 | 1.0000 |
| HCRE/ALL/F1/H_CV1_XLINE | F1 | ALL | H_CV1_XLINE | 38317 | 720 | 190 | 0.2442 | 0.0005 | [0.0001, 0.0008] | [0.0001, 0.0008] | 0.0010 | [0.0003, 0.0018] | 0.9965 | 1.0000 |
| HCRE/ALL/F1/H_CV2_OVRGAP | F1 | ALL | H_CV2_OVRGAP | 38317 | 720 | 190 | 0.2442 | 0.0005 | [0.0001, 0.0008] | [0.0001, 0.0008] | 0.0010 | [0.0002, 0.0019] | 0.9970 | 1.0000 |
| HCRE/ALL/F1/H_CV3_STEAMREC | F1 | ALL | H_CV3_STEAMREC | 38317 | 720 | 190 | 0.2476 | 0.0039 | [0.0028, 0.0051] | [0.0028, 0.0053] | 0.0455 | [0.0338, 0.0584] | 1.0000 | 1.0000 |
| HIST/NBA/F1/M_HIST_CORE | F1 | NBA | M_HIST_CORE | 23580 | 435 | 161 | 0.2459 | 0.0010 | [0.0004, 0.0016] | [0.0004, 0.0015] | 0.0024 | [0.0011, 0.0037] | 1.0000 | 1.0000 |
| HIST/NBA/F1/M_HIST_CRE | F1 | NBA | M_HIST_CRE | 23580 | 435 | 161 | 0.2492 | 0.0043 | [0.0028, 0.0058] | [0.0029, 0.0057] | 0.0506 | [0.0337, 0.0690] | 1.0000 | 1.0000 |
| HIST/NBA/F1/M_HIST_FILTER | F1 | NBA | M_HIST_FILTER | 7223 | 431 | 161 | 0.2505 | 0.0039 | [0.0022, 0.0057] | [0.0023, 0.0055] | 0.0162 | [0.0096, 0.0239] | 1.0000 | 1.0000 |
| HCRE/NBA/F1/H_CV1_XLINE | F1 | NBA | H_CV1_XLINE | 23580 | 435 | 161 | 0.2459 | 0.0010 | [0.0004, 0.0016] | [0.0004, 0.0016] | 0.0024 | [0.0011, 0.0037] | 1.0000 | 1.0000 |
| HCRE/NBA/F1/H_CV2_OVRGAP | F1 | NBA | H_CV2_OVRGAP | 23580 | 435 | 161 | 0.2459 | 0.0010 | [0.0004, 0.0016] | [0.0004, 0.0015] | 0.0024 | [0.0011, 0.0036] | 1.0000 | 1.0000 |
| HCRE/NBA/F1/H_CV3_STEAMREC | F1 | NBA | H_CV3_STEAMREC | 23580 | 435 | 161 | 0.2492 | 0.0043 | [0.0027, 0.0058] | [0.0029, 0.0057] | 0.0505 | [0.0332, 0.0678] | 1.0000 | 1.0000 |
| HIST/NFL/F1/M_HIST_CORE | F1 | NFL | M_HIST_CORE | 11887 | 190 | 49 | 0.2417 | 0.0004 | [0.0001, 0.0007] | [0.0001, 0.0007] | 0.0009 | [0.0002, 0.0016] | 0.9980 | 1.0000 |
| HIST/NFL/F1/M_HIST_CRE | F1 | NFL | M_HIST_CRE | 11887 | 190 | 49 | 0.2417 | 0.0005 | [0.0001, 0.0008] | [0.0002, 0.0008] | 0.0010 | [0.0002, 0.0017] | 0.9990 | 1.0000 |
| HIST/NFL/F1/M_HIST_FILTER | F1 | NFL | M_HIST_FILTER | 2039 | 190 | 49 | 0.2508 | 0.0030 | [0.0010, 0.0049] | [0.0009, 0.0049] | 0.0067 | [0.0024, 0.0110] | 0.9980 | 1.0000 |
| HIST/NHL/F1/M_HIST_CORE | F1 | NHL | M_HIST_CORE | 2850 | 95 | 95 | 0.2655 | 0.0216 | [0.0128, 0.0315] | [0.0129, 0.0311] | 0.0726 | [0.0438, 0.1036] | 1.0000 | 1.0000 |
| HIST/NHL/F1/M_HIST_CRE | F1 | NHL | M_HIST_CRE | 2850 | 95 | 95 | 0.2664 | 0.0225 | [0.0133, 0.0321] | [0.0132, 0.0324] | 0.0774 | [0.0474, 0.1094] | 1.0000 | 1.0000 |
| HIST/NHL/F1/M_HIST_FILTER | F1 | NHL | M_HIST_FILTER | 734 | 93 | 93 | 0.2675 | 0.0242 | [0.0081, 0.0429] | [0.0079, 0.0415] | 0.1313 | [0.0613, 0.2153] | 1.0000 | 1.0000 |
| HIST/ALL/F2/M_HIST_CORE | F2 | ALL | M_HIST_CORE | 37901 | 713 | 188 | 0.2460 | 0.0000 | [-0.0002, 0.0003] | [-0.0002, 0.0003] | 0.0001 | [-0.0005, 0.0007] | 0.6192 | 1.0000 |
| HIST/ALL/F2/M_HIST_CRE | F2 | ALL | M_HIST_CRE | 37901 | 713 | 188 | 0.2460 | 0.0001 | [-0.0002, 0.0004] | [-0.0002, 0.0004] | 0.0001 | [-0.0005, 0.0008] | 0.6772 | 1.0000 |
| HIST/ALL/F2/M_HIST_FILTER | F2 | ALL | M_HIST_FILTER | 5873 | 690 | 187 | 0.2471 | 0.0009 | [-0.0002, 0.0020] | [-0.0003, 0.0021] | 0.0018 | [-0.0004, 0.0042] | 0.9470 | 1.0000 |
| HCRE/ALL/F2/H_CV1_XLINE | F2 | ALL | H_CV1_XLINE | 37901 | 713 | 188 | 0.2460 | 0.0001 | [-0.0002, 0.0004] | [-0.0003, 0.0004] | 0.0001 | [-0.0004, 0.0007] | 0.6577 | 1.0000 |
| HCRE/ALL/F2/H_CV2_OVRGAP | F2 | ALL | H_CV2_OVRGAP | 37901 | 713 | 188 | 0.2460 | 0.0000 | [-0.0002, 0.0003] | [-0.0003, 0.0003] | 0.0001 | [-0.0005, 0.0006] | 0.6027 | 1.0000 |
| HCRE/ALL/F2/H_CV3_STEAMREC | F2 | ALL | H_CV3_STEAMREC | 37901 | 713 | 188 | 0.2460 | 0.0001 | [-0.0002, 0.0004] | [-0.0002, 0.0004] | 0.0001 | [-0.0005, 0.0007] | 0.6797 | 1.0000 |
| HIST/NBA/F2/M_HIST_CORE | F2 | NBA | M_HIST_CORE | 22137 | 428 | 159 | 0.2457 | 0.0001 | [-0.0003, 0.0005] | [-0.0003, 0.0005] | 0.0003 | [-0.0005, 0.0012] | 0.7586 | 1.0000 |
| HIST/NBA/F2/M_HIST_CRE | F2 | NBA | M_HIST_CRE | 22137 | 428 | 159 | 0.2457 | 0.0001 | [-0.0003, 0.0005] | [-0.0003, 0.0005] | 0.0002 | [-0.0005, 0.0011] | 0.7251 | 1.0000 |
| HIST/NBA/F2/M_HIST_FILTER | F2 | NBA | M_HIST_FILTER | 3554 | 422 | 158 | 0.2462 | 0.0006 | [-0.0011, 0.0022] | [-0.0009, 0.0022] | 0.0013 | [-0.0022, 0.0045] | 0.7751 | 1.0000 |
| HCRE/NBA/F2/H_CV1_XLINE | F2 | NBA | H_CV1_XLINE | 22137 | 428 | 159 | 0.2458 | 0.0001 | [-0.0003, 0.0006] | [-0.0003, 0.0006] | 0.0003 | [-0.0006, 0.0012] | 0.7636 | 1.0000 |
| HCRE/NBA/F2/H_CV2_OVRGAP | F2 | NBA | H_CV2_OVRGAP | 22137 | 428 | 159 | 0.2457 | 0.0001 | [-0.0003, 0.0005] | [-0.0003, 0.0005] | 0.0002 | [-0.0006, 0.0010] | 0.7056 | 1.0000 |
| HCRE/NBA/F2/H_CV3_STEAMREC | F2 | NBA | H_CV3_STEAMREC | 22137 | 428 | 159 | 0.2457 | 0.0001 | [-0.0003, 0.0006] | [-0.0003, 0.0006] | 0.0003 | [-0.0006, 0.0012] | 0.7671 | 1.0000 |
| HIST/NFL/F2/M_HIST_CORE | F2 | NFL | M_HIST_CORE | 12831 | 194 | 48 | 0.2488 | 0.0011 | [0.0004, 0.0018] | [0.0004, 0.0018] | 0.0026 | [0.0010, 0.0042] | 0.9995 | 1.0000 |
| HIST/NFL/F2/M_HIST_CRE | F2 | NFL | M_HIST_CRE | 12831 | 194 | 48 | 0.2484 | 0.0007 | [0.0001, 0.0013] | [0.0002, 0.0012] | 0.0016 | [0.0003, 0.0029] | 0.9945 | 1.0000 |
| HIST/NFL/F2/M_HIST_FILTER | F2 | NFL | M_HIST_FILTER | 1942 | 193 | 48 | 0.2647 | 0.0187 | [0.0118, 0.0256] | [0.0128, 0.0251] | 0.0433 | [0.0276, 0.0591] | 1.0000 | 1.0000 |
| HIST/NHL/F2/M_HIST_CORE | F2 | NHL | M_HIST_CORE | 2933 | 91 | 91 | 0.2402 | -0.0004 | [-0.0016, 0.0009] | [-0.0016, 0.0009] | -0.0010 | [-0.0036, 0.0017] | 0.2719 | 1.0000 |
| HIST/NHL/F2/M_HIST_CRE | F2 | NHL | M_HIST_CRE | 2933 | 91 | 91 | 0.2404 | -0.0002 | [-0.0016, 0.0012] | [-0.0016, 0.0013] | -0.0005 | [-0.0036, 0.0023] | 0.4098 | 1.0000 |
| HIST/NHL/F2/M_HIST_FILTER | F2 | NHL | M_HIST_FILTER | 483 | 89 | 89 | 0.2437 | 0.0004 | [-0.0059, 0.0068] | [-0.0063, 0.0071] | 0.0013 | [-0.0122, 0.0152] | 0.5727 | 1.0000 |

Historical post-fee YES-only ROI proxy (consensus_main/book_contract ask + exact Kalshi fee; descriptive only, never Kalshi-executable and never used for EDGE):
| id | sport | n | ROI | CI gid | CI date | p | price_is_kalshi |
| --- | --- | --- | --- | --- | --- | --- | --- |
| HIST_ROI_PROXY/ALL/F1 | None | ALL | YES_ONLY_EDGE>0 | 433 | -0.1150 | [-0.2124, -0.0212] | [-0.1996, -0.0312] | 0.9950 | 1.0000 | 1.0000 | False |
| HIST_ROI_PROXY/NBA/F1 | None | NBA | YES_ONLY_EDGE>0 | 194 | -0.0927 | [-0.2391, 0.0545] | [-0.2350, 0.0446] | 0.9060 | 1.0000 | 1.0000 | False |
| HIST_ROI_PROXY/ALL/F2 | None | ALL | YES_ONLY_EDGE>0 | 312 | -0.1271 | [-0.2450, -0.0065] | [-0.2397, -0.0109] | 0.9860 | 1.0000 | 1.0000 | False |
| HIST_ROI_PROXY/NBA/F2 | None | NBA | YES_ONLY_EDGE>0 | 76 | -0.2652 | [-0.4670, -0.0686] | [-0.4551, -0.0700] | 0.9960 | 1.0000 | 1.0000 | False |

### 4.2 NCAAB chronological WF secondary results

Coverage: `{'2024': {'rows': 16207, 'games': 5445, 'dates': 148, 'mean_books': 10.405256987721355, 'pstd_positive_share': 0.994261738754859}, '2025': {'rows': 17171, 'games': 5763, 'dates': 151, 'mean_books': 1.0, 'pstd_positive_share': 0.0}, '2026': {'rows': 17056, 'games': 5748, 'dates': 147, 'mean_books': 1.0469043151969981, 'pstd_positive_share': 0.039106472795497185}, '2027': {'rows': 5541, 'games': 1897, 'dates': 46, 'mean_books': 1.1887745894242916, 'pstd_positive_share': 0.18877458942429165}}`.
| id | fold | sport | n | games | dates | Brier model | dBr close | CI gid dBr | CI date dBr | dLL close | CI gid dLL | p | q_bh |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NCAAB/ALL/NCAAB_F1 | NCAAB_F1 | NCAAB | 17171 | 5763 | 151 | 0.2313 | -0.1489 | [-0.1546, -0.1433] | [-0.1547, -0.1429] | -0.5057 | [-0.5233, -0.4890] | 0.0005 | 0.0046 |
| NCAAB/total/NCAAB_F1 | NCAAB_F1 | NCAAB | 5762 | 5762 | 151 | 0.2548 | -0.1644 | [-0.1767, -0.1517] | [-0.1773, -0.1513] | -0.5608 | [-0.5947, -0.5264] | 0.0005 | 0.0046 |
| NCAAB/spread/NCAAB_F1 | NCAAB_F1 | NCAAB | 5762 | 5762 | 151 | 0.2716 | -0.1503 | [-0.1574, -0.1432] | [-0.1572, -0.1440] | -0.5346 | [-0.5579, -0.5112] | 0.0005 | 0.0046 |
| NCAAB/moneyline/NCAAB_F1 | NCAAB_F1 | NCAAB | 5647 | 5647 | 151 | 0.1875 | -0.1103 | [-0.1172, -0.1037] | [-0.1193, -0.1004] | -0.3708 | [-0.3911, -0.3506] | 0.0005 | 0.0046 |
| NCAAB/ALL/NCAAB_F2 | NCAAB_F2 | NCAAB | 17056 | 5748 | 147 | 0.2269 | -0.1613 | [-0.1683, -0.1545] | [-0.1683, -0.1545] | -0.5366 | [-0.5571, -0.5172] | 0.0005 | 0.0046 |
| NCAAB/total/NCAAB_F2 | NCAAB_F2 | NCAAB | 5746 | 5746 | 147 | 0.2498 | -0.1781 | [-0.1879, -0.1667] | [-0.1897, -0.1669] | -0.5957 | [-0.6235, -0.5631] | 0.0005 | 0.0046 |
| NCAAB/spread/NCAAB_F2 | NCAAB_F2 | NCAAB | 5740 | 5740 | 147 | 0.2507 | -0.1779 | [-0.1885, -0.1670] | [-0.1874, -0.1682] | -0.5990 | [-0.6292, -0.5676] | 0.0005 | 0.0046 |
| NCAAB/moneyline/NCAAB_F2 | NCAAB_F2 | NCAAB | 5570 | 5570 | 147 | 0.1806 | -0.1250 | [-0.1343, -0.1159] | [-0.1363, -0.1135] | -0.4031 | [-0.4299, -0.3759] | 0.0005 | 0.0046 |
| NCAAB/ALL/NCAAB_F3_WF | NCAAB_F3_WF | NCAAB | 5541 | 1897 | 46 | 0.2156 | -0.1570 | [-0.1686, -0.1453] | [-0.1693, -0.1447] | -0.5217 | [-0.5569, -0.4875] | 0.0005 | 0.0046 |
| NCAAB/total/NCAAB_F3_WF | NCAAB_F3_WF | NCAAB | 1892 | 1892 | 46 | 0.2514 | -0.1738 | [-0.1922, -0.1552] | [-0.1952, -0.1497] | -0.5768 | [-0.6287, -0.5247] | 0.0005 | 0.0046 |
| NCAAB/spread/NCAAB_F3_WF | NCAAB_F3_WF | NCAAB | 1878 | 1878 | 46 | 0.2532 | -0.1780 | [-0.1970, -0.1586] | [-0.1995, -0.1563] | -0.5939 | [-0.6482, -0.5385] | 0.0005 | 0.0046 |
| NCAAB/moneyline/NCAAB_F3_WF | NCAAB_F3_WF | NCAAB | 1771 | 1771 | 46 | 0.1407 | -0.1134 | [-0.1270, -0.0987] | [-0.1311, -0.0949] | -0.3791 | [-0.4291, -0.3274] | 0.0005 | 0.0046 |

### 4.3 F3 Kalshi OOS model results

| id | sport | window | model | n | games | dates | Brier model | dBr mid | CI gid dBr mid | dBr ask | CI gid dBr ask | p | q_bh |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F3/ALL/T2_30/M_KAL_CORE | ALL | T2_30 | M_KAL_CORE | 8777 | 210 | 5 | 0.1270 | 0.0001 | [-0.0002, 0.0003] | -0.0001 | [-0.0005, 0.0004] | 0.7091 | 1.0000 |
| F3/ALL/T2_30/M_KAL_CRE | ALL | T2_30 | M_KAL_CRE | 8777 | 210 | 5 | 0.1271 | 0.0001 | [-0.0003, 0.0005] | -0.0000 | [-0.0006, 0.0005] | 0.7586 | 1.0000 |
| F3/ALL/T2_30/M_KAL_CV1_XLINE | ALL | T2_30 | M_KAL_CV1_XLINE | 8777 | 210 | 5 | 0.1271 | 0.0001 | [-0.0003, 0.0005] | -0.0000 | [-0.0006, 0.0005] | 0.7816 | 1.0000 |
| F3/ALL/T2_30/M_KAL_CV2_OVRGAP | ALL | T2_30 | M_KAL_CV2_OVRGAP | 8777 | 210 | 5 | 0.1270 | 0.0001 | [-0.0003, 0.0004] | -0.0001 | [-0.0006, 0.0004] | 0.6952 | 1.0000 |
| F3/ALL/T2_30/M_KAL_CV3_STEAMREC | ALL | T2_30 | M_KAL_CV3_STEAMREC | 8777 | 210 | 5 | 0.1270 | 0.0000 | [-0.0003, 0.0003] | -0.0001 | [-0.0006, 0.0003] | 0.6957 | 1.0000 |
| F3/NBA/T2_30/M_KAL_CORE | NBA | T2_30 | M_KAL_CORE | 5586 | 45 | 5 | 0.1321 | 0.0002 | [-0.0000, 0.0005] | 0.0000 | [-0.0004, 0.0004] | 0.9845 | 1.0000 |
| F3/NBA/T2_30/M_KAL_CRE | NBA | T2_30 | M_KAL_CRE | 5586 | 45 | 5 | 0.1322 | 0.0003 | [-0.0001, 0.0007] | 0.0001 | [-0.0004, 0.0006] | 1.0000 | 1.0000 |
| F3/NBA/T2_30/M_KAL_CV1_XLINE | NBA | T2_30 | M_KAL_CV1_XLINE | 5586 | 45 | 5 | 0.1322 | 0.0003 | [-0.0001, 0.0007] | 0.0001 | [-0.0004, 0.0006] | 1.0000 | 1.0000 |
| F3/NBA/T2_30/M_KAL_CV2_OVRGAP | NBA | T2_30 | M_KAL_CV2_OVRGAP | 5586 | 45 | 5 | 0.1321 | 0.0002 | [-0.0000, 0.0005] | 0.0000 | [-0.0004, 0.0004] | 0.9885 | 1.0000 |
| F3/NBA/T2_30/M_KAL_CV3_STEAMREC | NBA | T2_30 | M_KAL_CV3_STEAMREC | 5586 | 45 | 5 | 0.1321 | 0.0002 | [-0.0000, 0.0005] | 0.0000 | [-0.0004, 0.0004] | 0.9890 | 1.0000 |
| F3/NCAAB/T2_30/M_KAL_CORE | NCAAB | T2_30 | M_KAL_CORE | 3040 | 158 | 4 | 0.1165 | -0.0002 | [-0.0009, 0.0004] | -0.0002 | [-0.0012, 0.0008] | 0.4468 | 1.0000 |
| F3/NCAAB/T2_30/M_KAL_CRE | NCAAB | T2_30 | M_KAL_CRE | 3040 | 158 | 4 | 0.1164 | -0.0003 | [-0.0012, 0.0006] | -0.0003 | [-0.0014, 0.0009] | 0.4148 | 1.0000 |
| F3/NCAAB/T2_30/M_KAL_CV1_XLINE | NCAAB | T2_30 | M_KAL_CV1_XLINE | 3040 | 158 | 4 | 0.1166 | -0.0002 | [-0.0011, 0.0007] | -0.0002 | [-0.0014, 0.0010] | 0.4593 | 1.0000 |
| F3/NCAAB/T2_30/M_KAL_CV2_OVRGAP | NCAAB | T2_30 | M_KAL_CV2_OVRGAP | 3040 | 158 | 4 | 0.1165 | -0.0002 | [-0.0009, 0.0004] | -0.0002 | [-0.0013, 0.0008] | 0.4263 | 1.0000 |
| F3/NCAAB/T2_30/M_KAL_CV3_STEAMREC | NCAAB | T2_30 | M_KAL_CV3_STEAMREC | 3040 | 158 | 4 | 0.1164 | -0.0003 | [-0.0010, 0.0003] | -0.0003 | [-0.0014, 0.0007] | 0.3853 | 1.0000 |
| F3/NHL/T2_30/M_KAL_CORE | NHL | T2_30 | M_KAL_CORE | 151 | 7 | 2 | 0.1504 | -0.0011 | [-0.0032, 0.0013] | -0.0007 | [-0.0041, 0.0036] | 0.7191 | 1.0000 |
| F3/NHL/T2_30/M_KAL_CRE | NHL | T2_30 | M_KAL_CRE | 151 | 7 | 2 | 0.1506 | -0.0010 | [-0.0026, 0.0009] | -0.0006 | [-0.0039, 0.0032] | 0.7511 | 1.0000 |
| F3/NHL/T2_30/M_KAL_CV1_XLINE | NHL | T2_30 | M_KAL_CV1_XLINE | 151 | 7 | 2 | 0.1505 | -0.0010 | [-0.0026, 0.0006] | -0.0006 | [-0.0038, 0.0029] | 0.7466 | 1.0000 |
| F3/NHL/T2_30/M_KAL_CV2_OVRGAP | NHL | T2_30 | M_KAL_CV2_OVRGAP | 151 | 7 | 2 | 0.1504 | -0.0011 | [-0.0032, 0.0012] | -0.0007 | [-0.0041, 0.0034] | 0.7421 | 1.0000 |
| F3/NHL/T2_30/M_KAL_CV3_STEAMREC | NHL | T2_30 | M_KAL_CV3_STEAMREC | 151 | 7 | 2 | 0.1505 | -0.0010 | [-0.0032, 0.0014] | -0.0007 | [-0.0042, 0.0034] | 0.7356 | 1.0000 |

### 4.4 F3 Kalshi post-fee ROI arms

| id | window | sport | arm | n | ROI | CI gid | CI date | p | q_bh | q_holm | price_is_kalshi |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F3_STEAM_CONT_T12_6 | T12_6 | ALL | STEAM_CONT | 1527 | -0.0750 | [-0.1200, -0.0325] | [-0.1365, -0.0368] | 1.0000 | 1.0000 | 1.0000 | True |
| F3_STEAM_FADE_T12_6 | T12_6 | ALL | STEAM_FADE | 1527 | -0.0151 | [-0.0578, 0.0282] | [-0.0527, 0.0484] | 0.7811 | 1.0000 | 1.0000 | True |
| F3_XLINE_CONT_T12_6 | T12_6 | ALL | XLINE_CONT | 471 | -0.0704 | [-0.1304, -0.0172] | [-0.1472, -0.0470] | 1.0000 | 1.0000 | 1.0000 | True |
| F3_STEAM_CONT_T6_2 | T6_2 | ALL | STEAM_CONT | 2183 | -0.0320 | [-0.0625, -0.0018] | [-0.0549, -0.0156] | 1.0000 | 1.0000 | 1.0000 | True |
| F3_STEAM_FADE_T6_2 | T6_2 | ALL | STEAM_FADE | 2183 | -0.0567 | [-0.0904, -0.0219] | [-0.0755, -0.0329] | 1.0000 | 1.0000 | 1.0000 | True |
| F3_XLINE_CONT_T6_2 | T6_2 | ALL | XLINE_CONT | 721 | -0.0520 | [-0.1077, -0.0038] | [-0.0881, -0.0217] | 1.0000 | 1.0000 | 1.0000 | True |
| F3_STEAM_CONT_T2_30 | T2_30 | ALL | STEAM_CONT | 3247 | -0.0370 | [-0.0650, -0.0083] | [-0.0533, -0.0227] | 1.0000 | 1.0000 | 1.0000 | True |
| F3_STEAM_FADE_T2_30 | T2_30 | ALL | STEAM_FADE | 3247 | -0.0513 | [-0.0820, -0.0200] | [-0.0667, -0.0320] | 1.0000 | 1.0000 | 1.0000 | True |
| F3_XLINE_CONT_T2_30 | T2_30 | ALL | XLINE_CONT | 1065 | -0.0538 | [-0.0974, -0.0114] | [-0.0710, -0.0420] | 1.0000 | 1.0000 | 1.0000 | True |
| F3_STEAM_CONT_T30_0 | T30_0 | ALL | STEAM_CONT | 3142 | -0.0366 | [-0.0678, -0.0081] | [-0.0565, -0.0243] | 1.0000 | 1.0000 | 1.0000 | True |
| F3_STEAM_FADE_T30_0 | T30_0 | ALL | STEAM_FADE | 3142 | -0.0540 | [-0.0878, -0.0215] | [-0.0697, -0.0298] | 1.0000 | 1.0000 | 1.0000 | True |
| F3_XLINE_CONT_T30_0 | T30_0 | ALL | XLINE_CONT | 1056 | -0.0484 | [-0.0914, -0.0073] | [-0.1060, -0.0055] | 0.9935 | 1.0000 | 1.0000 | True |
| F3_STEAM_CONT_T2_30_NBA | T2_30 | NBA | STEAM_CONT | 2185 | -0.0400 | [-0.0693, -0.0108] | [-0.0584, -0.0196] | 0.9995 | 1.0000 | 1.0000 | True |
| F3_STEAM_CONT_T2_30_NCAAB | T2_30 | NCAAB | STEAM_CONT | 1003 | -0.0335 | [-0.0969, 0.0252] | [-0.0582, 0.0022] | 0.8876 | 1.0000 | 1.0000 | True |
| F3_STEAM_CONT_T2_30_NHL | T2_30 | NHL | STEAM_CONT | 59 | 0.0144 | [-0.2017, 0.1884] | [-0.0854, 0.0577] | 0.4583 | 1.0000 | 1.0000 | True |
Skipped ROI arms (low n): `['F3_MODEL_EDGE_3C_T12_6', 'F3_MODEL_EDGE_3C_T6_2', 'F3_MODEL_EDGE_3C_T2_30', 'F3_MODEL_EDGE_3C_T30_0', 'F3_MODEL_EDGE_3C_T2_30_NBA', 'F3_MODEL_EDGE_3C_T2_30_NCAAB', 'F3_MODEL_EDGE_3C_T2_30_NHL', 'F3_STEAM_CONT_T2_30_NFL', 'F3_MODEL_EDGE_3C_T2_30_NFL']`.

### 4.5 Frozen evaluator and blind recomputation

- Frozen evaluator: `{'preds_rows': 8777, 'variant': 'F3_M_KAL_CRE_T2_30_ALL_OOS', 'guidance': 'F3 Dec-2026 real Kalshi yes asks at entry; p_model=M_KAL_CRE; p_market=real yes ask; p_close=quote mid; taker exact fee', 'metrics': {'n': 8777, 'brier': 0.12708187856370123, 'brier_model': 0.12708187856370123, 'brier_market': 0.1271258288709126, 'brier_skill_vs_market': 0.0003457228763164011, 'log_loss': 0.409945483782585, 'ece_10bin': 0.01165442450188956, 'roi_pre_fee': -0.07521078266082566, 'roi_post_fee': -0.11629496185802661, 'hit_rate': 0.395123618548479, 'p_value_roi_post_fee_le0': 0.9985007496251874}}`.
- Blind recomputation: `{'result': 'PROMOTE_OK', 'reproduction_ok': True, 'promotion_edge': 'PASS', 'brier_skill_vs_market': 0.0003457228763164011, 'tol': 0.01, 'n_recomputed': 8777, 'split': {'status': 'CLEAN', 'checks': ['dates parseable (2026-12-18 .. 2026-12-25)']}, 'comparisons': [{'claim_path': 'n', 'metric': 'n', 'claimed_raw': 8777, 'claimed': 8777.0, 'units': 'count', 'recomputed': 8777, 'diff': 0.0, 'status': 'MATCH'}, {'claim_path': 'brier', 'metric': 'brier', 'claimed_raw': 0.12708187856370123, 'claimed': 0.12708187856370123, 'units': 'fraction', 'recomputed': 0.12708187856370123, 'diff': 0.0, 'status': 'MATCH'}, {'claim_path': 'log_loss', 'metric': 'log_loss', 'claimed_raw': 0.409945483782585, 'claimed': 0.409945483782585, 'units': 'fraction', 'recomputed': 0.409945483782585, 'diff': 0.0, 'status': 'MATCH'}, {'claim_path': 'roi_post_fee', 'metric': 'roi_post_fee', 'claimed_raw': -0.11629496185802661, 'claimed': -0.11629496185802661, 'units': 'fraction', 'recomputed': -0.11629496185802661, 'diff': 0.0, 'status': 'MATCH'}], 'blocks': [], 'notes': ["split column 'split' has no recognizable train/test labels (labels seen: f3)"], 'edge_notes': [], 'recomputed': {'harness_version': 'frozen_evaluator/1.0.0', 'n': 8777, 'columns_used': {'date': 'date', 'outcome': 'outcome', 'p_market': 'p_market', 'p_model': 'p_model', 'p_close': 'p_close', 'split': 'split', 'group': 'gid'}, 'hit_rate': 0.395123618548479, 'hit_rate_wilson95': [0.3849440082892819, 0.405394991835741], 'prob_source': 'p_model', 'n_prob': 8777, 'brier': 0.12708187856370123, 'log_loss': 0.409945483782585, 'ece_10bin': 0.01165442450188956, 'brier_model': 0.12708187856370123, 'brier_market': 0.1271258288709126, 'brier_skill_vs_market': 0.0003457228763164011, 'log_loss_market': 0.4100876052988928, 'stake': 'flat_$1', 'liquidity_default': 'taker', 'fee_series_default': 'standard', 'n_priced': 8777, 'fees_total_usd': 408.05, 'capital_pre_fee_usd': 8777.0, 'pnl_pre_fee_usd': -660.1250394140668, 'pnl_post_fee_usd': -1068.1750394140672, 'roi_pre_fee': -0.07521078266082566, 'roi_post_fee': -0.11629496185802661, 'roi_one_contract_pre_fee': -0.02978351974843753, 'roi_one_contract_post_fee': -0.06256842196314608, 'roi_post_fee_boot95_row': [-0.15871243009515568, -0.06984338910097415], 'p_value_roi_post_fee_le0_row': 1.0, 'roi_post_fee_boot95_cluster': [-0.18821790787286305, -0.04094848384897237], 'cluster_col': 'gid', 'n_clusters': 210, 'n_effective_cluster': 100.2663361581443, 'p_value_roi_post_fee_le0': 0.998001998001998, 'n_clv': 8777, 'avg_clv': -0.008562151076677686, 'avg_clv_pct_of_price': -0.055889513038206905, 'clv_positive_frac': 0.0, 'dates_unparseable': 0, 'date_min': '2026-12-18 00:00:00+00:00', 'date_max': '2026-12-25 00:00:00+00:00', 'dropped_rows': {'outcome_missing': 0, 'price_invalid': 0}}, 'harness_version': 'frozen_evaluator/1.0.0'}`.

### 4.6 Maker diagnostic

- `maker_claim_allowed=False`; shadow dates `['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21']` (<15 dates) and cache rows `9989`; diagnostic cells `18`; note: maker_fill_simulator.standardize_shadow_cache + cell_stats on fbq404_work/shadow_sim.parquet; strict min ask<=L at bid and bid+1c; B=2000 gid/date bootstrap; maker fee 0.0175 ceil; shadow cache covers 10 ET dates (<15) -> diagnostic only, never sole basis for EDGE..
- No maker-priced claim is made and maker diagnostics cannot promote EDGE.

## 5. Interpretation, strongest counterargument and limitations

- Strongest counterargument: a Kalshi-internal cross-alt-line dispersion and steam proxy could appear to identify lag windows even without cross-book quotes. This is rejected as decisive evidence because the predeclared independent cross-book dispersion gate is absent for F3 and the historical entry-to-close window is a different microstructure than actual Kalshi quote-to-close trading.
- The historical models are real-vig `consensus_main` / `book_contract` tests, not Kalshi executable ROI: the post-fee historical ROI proxy is descriptive only and must not be presented as a Kalshi edge.
- F3 direct cross-book dispersion is unavailable after `2026-10-21`; only Kalshi-internal cross-alt-line dispersion is observed. Therefore this study is fail-closed for the full hypothesis.
- The NCAAB source has genuine multi-book closing quotes only in 2024; 2025 has one book, 2026 has DraftKings variants plus one ESPN book, and 2027 has only DraftKings variants. NCAAB WF is secondary and cannot rescue the primary gate.
- The maker simulator shadow cache has fewer than 15 ET dates; any maker result is diagnostic only and no maker claim or ROI is promoted.
- All OOS tests use global BH and Holm control; nominal p-values without that control are not claimed as discoveries.

## 6. Reproducibility and artifacts

Run from repository root:

```bash
python3 research/freebuff_runs/fbq719_fbq686_c1_cross_book_dispersion_overround_sharp_steam_kalshi_filter.py
python3 research/freebuff_runs/verify_study_evidence.py research/freebuff_runs/fbq719_fbq686_c1_cross_book_dispersion_overround_sharp_steam_kalshi_filter.md
```

Artifacts:
- `fbq719_fbq686_c1_cross_book_dispersion_overround_sharp_steam_kalshi_filter.py` (reproducible study script)
- `fbq719_fbq686_c1_cross_book_dispersion_overround_sharp_steam_kalshi_filter.json` (machine-readable metrics and audits)
- `fbq719_fbq686_c1_cross_book_dispersion_overround_sharp_steam_kalshi_filter_preds.csv` (OOS predictions with required columns `p_model,p_market,outcome,date,gid`)
- `fbq719_fbq686_c1_cross_book_dispersion_overround_sharp_steam_kalshi_filter.md` (this report)
- `MASTER_FINDINGS.md` (append-only verified summary)

