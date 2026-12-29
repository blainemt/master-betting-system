# GH-025: RFQ fill-quality decomposition, spread/fee/markout, and sign-flip sensitivity

**Verdict: NO EDGE** (edge=False, deployable_fix=False)

Research only. Read-only inputs; no bets, no APIs, no live processes, no live data touched. No synthetic `translated_main_fair` rows are used.

## 1. Coverage and guards
- F3 Kalshi quote_time_log + results.jsonl settled pregame panel: **1,340,176 valid quote rows**, **61,892 ticker-sides** across **20 ET dates** (2026-12-03..2026-12-25), 938 games, 30,946 tickers. Gate (>=15 dates and >=23,000 legs): **PASS**.
- ET slate dates come from `game_start_utc` converted to `America/New_York`; Nov 28-29 excluded; translated-source rows dropped = 0.
- Historical multi-season real-vig panel (odds_hist.db read-only multi-book + fbq137 consensus snapshots): **142,658 legs**, 2,247 games, 10 sport-season cells; 100% joined to odds_hist multi-book snapshots; 113,768 rows with >=2 books.
- `fs_parlay_legs.parquet` real-vig main-line cross-check (NBA/NCAAB/NFL/NHL, 2023-26): 11 sport-season cells; NCAAB YES-side rows=34,143.
- Real RFQ tickets: **226 tickets** (165 audited fills in rfq_fills.csv + 61 combo_fill Dec-2026 rows), 157 matched to quote_time_log leg snapshots (<=60 min staleness).

## 2. RFQ fill/fair decomposition (real tickets)
- Overall median all-in fill/fair = **0.625** (mean 0.662); audit fills median = 0.589; Dec-23-26 combo_fill median = 0.754.
- Median pre-fee fill/fair = 0.670; median exact-fee drag = 0.0429 of fair; median shortfall (1 - fill/fair) = 0.375.
- Audited fills with time-to-tip: in-game (<=0 min) n=1, median fill/fair=0.6690213124945646; pregame n=164, median=0.5885916595016649.
- Matched quote-log decomposition (n=157 tickets, <=60m leg quotes): median fill/fair=0.653, median pre-fee=0.697; median fee drag=0.04475041088934495; median compounded leg spread drag (1 - prod(mid/ask))=0.240; mean leg markout next snapshot=0.07c, to pregame close=0.14c; mean pre-fill leg OBI=0.136, mean leg spread=0.018, mean leg depth(log)=6.12.
- Decomposition identity used: all-in fill/fair = [fair/posted product] / [(fill price + fee)]; raw RFQ haircut = 1 - pre-fee fill/fair; exact-fee drag = pre-fee fill/fair - all-in fill/fair. Quote-log leg spread drag = 1 - prod(mid/ask) across matched legs; markout = leg mid change after fill.

## 3. F3 spread + markout + late-drift PnL decomposition (T-60 real Kalshi entries)
- Overall T-60 panel: n=58,049 ticker-sides, 20 ET dates, 934 games; mean spread=0.018, spread cost (mid-ask)=-0.92c, next-snapshot markout=0.00c (median gap 30.2 min), late drift to settlement (hit-mid_next)=-0.00c, exact fee=1.42c, net post-fee=-2.34c, post-fee ROI=-0.0462, hit rate=0.4986.
- Identity: hit - ask - fee = (mid - ask) + (mid_next - mid) + (hit - mid_next) - fee = spread cost + markout + late drift - fee.

| Sport x market | n | spread cost c | markout c | late drift c | fee c | net post c | ROI post |
|---|---:|---:|---:|---:|---:|---:|---:|
| NCAAB|total | 13,188 | -1.22 | -0.00 | -0.02 | 1.39 | -2.63 | -0.0517 |
| NCAAB|spread | 11,745 | -0.98 | -0.00 | -0.00 | 1.33 | -2.30 | -0.0454 |
| NBA|prop_rebounds | 7,925 | -0.79 | 0.00 | 0.02 | 1.46 | -2.23 | -0.0439 |
| NBA|prop_threes | 7,336 | -0.81 | 0.00 | -0.01 | 1.47 | -2.28 | -0.0449 |
| NBA|prop_points | 7,332 | -0.76 | 0.01 | -0.01 | 1.50 | -2.27 | -0.0446 |
| NBA|prop_assists | 5,439 | -0.79 | 0.00 | 0.02 | 1.41 | -2.18 | -0.0430 |
| NHL|prop_points | 4,236 | -0.83 | 0.00 | -0.03 | 1.45 | -2.31 | -0.0454 |
| NCAAB|moneyline | 848 | -0.53 | -0.00 | 0.00 | 1.51 | -2.04 | -0.0403 |

## 4. Feed-inferred trade-direction sign-flip sensitivity
- Signed-flow sample: n=27,481 T-60 entries with a prior snapshot tick-rule direction; observed mean flow_dir*markout_next = -0.127c.

| Sign agreement q (flip rate) | Observed/attenuated mean signed markout c (gid) | gid 95% CI | date 95% CI | sign-stable prob | p_two (gid) |
|---|---:|---|---|---:|---:|
| 1.00 (0%) | -0.127 | [-0.160, -0.092] | [-0.162, -0.093] | 1.000 | 0.0004 |
| 0.67 (33%) | -0.043 | [-0.062, -0.023] | [-0.063, -0.024] | 1.000 | 0.0004 |
| 0.59 (41%) | -0.023 | [-0.040, -0.005] | [-0.041, -0.005] | 0.995 | 0.0100 |
- Signed imbalance * markout signal: observed mean 0.002c (gid p=0.0812); after 41% flips q=0.59 mean 0.000c CI [-0.012, 0.013] p=0.9414; after 33% flips q=0.67 mean 0.001c CI [-0.011, 0.012] p=0.9066.

## 5. Multi-season expanding-season walk-forward (historical real-vig panel)
- OOS pooled test seasons 2024-25 + 2025-26: n=94,306 legs, 1,450 games, 382 dates. Brier model=0.24489 vs consensus mid=0.24495 (skill=0.0003); log loss 0.68274 vs 0.68285; late drift=-1.59c, spread cost=-3.33c, fee=2.00c, net post-fee=-6.93c, hold-all ROI=-0.1317; selected n=0, selected ROI=n/a.
- NCAAB fs_parlay_legs OOS (train 2024-25 -> test 2025-26): n=16,972, 5,748 games; Brier=0.22679 vs fair=0.22674; spread cost=-2.54c, fee=1.90c, net post-fee=-4.68c, hold-all ROI=-0.0789.

### Historical cross-check table (fs_parlay_legs real-vig main lines, YES side)
| Sport | Season | n | mean ask | mean fair | ask-fair | hit | net post-contract |
|---|---|---:|---:|---:|---:|---:|---:|
| NBA | 2023-24 | 24,712 | 0.5302 | 0.4960 | 0.0342 | 0.4764 | -0.0738 |
| NBA | 2024-25 | 25,256 | 0.5263 | 0.4926 | 0.0337 | 0.4774 | -0.0690 |
| NBA | 2025-26 | 23,975 | 0.5270 | 0.4933 | 0.0337 | 0.4771 | -0.0699 |
| NCAAB | 2024-25 | 17,171 | 0.5917 | 0.5658 | 0.0258 | 0.5726 | -0.0381 |
| NCAAB | 2025-26 | 16,972 | 0.5925 | 0.5671 | 0.0254 | 0.5647 | -0.0468 |
| NFL | 2023-24 | 4,826 | 0.5311 | 0.4974 | 0.0337 | 0.5081 | -0.0430 |
| NFL | 2024-25 | 5,590 | 0.5296 | 0.4962 | 0.0334 | 0.4839 | -0.0657 |
| NFL | 2025-26 | 5,980 | 0.5283 | 0.4957 | 0.0326 | 0.4761 | -0.0722 |
| NHL | 2023-24 | 2,399 | 0.5230 | 0.4900 | 0.0331 | 0.4610 | -0.0818 |
| NHL | 2024-25 | 2,745 | 0.5214 | 0.4892 | 0.0322 | 0.4776 | -0.0638 |
| NHL | 2025-26 | 2,755 | 0.5191 | 0.4867 | 0.0324 | 0.4508 | -0.0882 |

## 6. F3 forward OOS walk-forward and real-ticket replay baselines
- F3 expanding-date OOS (first 8 ET dates train-only; OOS dates 2026-12-11..2026-12-25): n=35,362, 12 dates, 540 games. Brier model=0.12745 vs mid=0.12746 (skill=0.0001), vs ask=0.12757; log loss model=0.40894 vs mid=0.40900.
- F3 hold-to-settlement post-fee: mean net=-2.33c/contract, ROI=-0.0459; model-selected (p_model-ask-fee>0) n=0, ROI=n/a.
- Real-ticket replay (audited settled fills): n=136 tickets / 14 ET dates; C (actual filled combo held to settlement) sum stake=$165.12, sum PnL=$-163.23, ROI=-0.9886 (mean ticket ROI=-0.9863); wins=1; HOLD (keep cash) ROI=0.0000, PnL=$0.
- Pre-registered pre-fill OBI >= 0 rule (matched settled subset n=69): kept=37, kept stake=$57.54, kept PnL=$-57.54, kept ROI=-1.0 vs C ROI -0.9886 and HOLD 0.

## 7. Pre-registered cells, cluster bootstrap B=5000, and multiplicity
- Formal cells evaluated: 42; with p-values: 39; BH q<=0.05: 9; Holm q<=0.05: 9. Cluster bootstrap: B=5000, by game (gid) and ET-date.

| Cell | Family | Source | Metric | Est | 95% CI | p_two | BH q | Holm q | n |
|---|---|---|---|---:|---|---:|---:|---:|---:|
| F3_cell_obi_markout | F3_cells | F3_kalshi_OOS | mean_obi_high_vs_low_markout_next | 0.00325 | [0.00271, 0.00378] | 0.0004 | 0.0026 | 0.0156 | 35362 |
| F3_cell_obi_markout_date | F3_cells | F3_kalshi_OOS | mean_obi_high_vs_low_markout_next | 0.00325 | [0.00274, 0.00381] | 0.0004 | 0.0026 | 0.0156 | 35362 |
| F3_cell_signed_flow_markout | F3_cells | F3_kalshi_OOS | uptick_vs_downtick_markout_next | -0.00275 | [-0.00356, -0.00188] | 0.0004 | 0.0026 | 0.0156 | 17313 |
| F3_roi_post_all_vs_zero | F3_model | F3_kalshi_OOS | roi_post | -0.04585 | [-0.04653, -0.04524] | 0.0004 | 0.0026 | 0.0156 | 35362 |
| HIST_roi_post_all_vs_zero | hist_model | real_vig_consensus_OOS | roi_post | -0.13166 | [-0.14226, -0.12116] | 0.0004 | 0.0026 | 0.0156 | 94306 |
| RFQ_C_actual_roi_vs_HOLD_zero | rfq_cells | real_rfq_tickets | roi_post_actual_combo | -0.98635 | [-1.00000, -0.94731] | 0.0004 | 0.0026 | 0.0156 | 136 |
| NCAAB_model_selected_roi_diff_vs_all | ncaab_model | fs_parlay_legs_real_vig_OOS | roi_post_diff | 0.88950 | [0.87593, 0.90270] | 0.0006 | 0.0035 | 0.0207 | 16972 |
| F3_signflip_q067_flow_markout | F3_signflip | F3_kalshi_OOS | signed_flow_markout_after_flip | -0.00047 | [-0.00072, -0.00022] | 0.0008 | 0.0039 | 0.0256 | 17313 |
| RFQ_cell_disp_shortfall | rfq_cells | real_rfq_tickets | shortfall_hi_minus_lo | 0.17437 | [0.07324, 0.28302] | 0.0012 | 0.0052 | 0.0372 | 157 |
| F3_cell_obi_net_roi | F3_cells | F3_kalshi_OOS | mean_obi_high_vs_low_net_post | 0.02640 | [0.00383, 0.04878] | 0.0196 | 0.0764 | 0.5879 | 35362 |
| HIST_cell_depth_books_late_drift | hist_cells | real_vig_consensus_OOS | late_drift_hi_minus_lo | 0.01024 | [0.00132, 0.01921] | 0.0260 | 0.0922 | 0.7538 | 94306 |
| F3_signflip_q059_flow_markout | F3_signflip | F3_kalshi_OOS | signed_flow_markout_after_flip | -0.00025 | [-0.00048, -0.00002] | 0.0332 | 0.1020 | 0.9294 | 17313 |
| HIST_cell_depth_books_net_roi | hist_cells | real_vig_consensus_OOS | net_roi_hi_minus_lo | 0.01888 | [0.00160, 0.03606] | 0.0340 | 0.1020 | 0.9294 | 94306 |
| HIST_cell_ask_edge_net_roi | hist_cells | real_vig_consensus_OOS | net_roi_hi_minus_lo | 0.01531 | [0.00043, 0.03032] | 0.0476 | 0.1326 | 1.0000 | 94306 |
| HIST_cell_dispersion_late_drift | hist_cells | real_vig_consensus_OOS | late_drift_hi_minus_lo | 0.00655 | [-0.00146, 0.01510] | 0.1112 | 0.2891 | 1.0000 | 73236 |
| HIST_cell_dispersion_net_roi | hist_cells | real_vig_consensus_OOS | net_roi_hi_minus_lo | 0.01191 | [-0.00332, 0.02791] | 0.1200 | 0.2924 | 1.0000 | 73236 |
| F3_cell_spread_markout | F3_cells | F3_kalshi_OOS | spread_high_vs_low_markout_next | -0.00006 | [-0.00014, 0.00002] | 0.1380 | 0.3165 | 1.0000 | 35362 |
| RFQ_cell_depth_shortfall | rfq_cells | real_rfq_tickets | shortfall_hi_minus_lo | 0.08694 | [-0.03204, 0.20930] | 0.1584 | 0.3431 | 1.0000 | 157 |
| HIST_cell_disp_range_late_drift | hist_cells | real_vig_consensus_OOS | late_drift_hi_minus_lo | 0.00509 | [-0.00247, 0.01316] | 0.2052 | 0.4211 | 1.0000 | 73236 |
| HIST_cell_disp_range_net_roi | hist_cells | real_vig_consensus_OOS | net_roi_hi_minus_lo | 0.00896 | [-0.00617, 0.02400] | 0.2356 | 0.4593 | 1.0000 | 73236 |
| RFQ_cell_obi_shortfall | rfq_cells | real_rfq_tickets | shortfall_hi_minus_lo | -0.05057 | [-0.12257, 0.04271] | 0.2675 | 0.4969 | 1.0000 | 157 |
| HIST_cell_ask_edge_late_drift | hist_cells | real_vig_consensus_OOS | late_drift_hi_minus_lo | 0.00332 | [-0.00517, 0.01181] | 0.4351 | 0.7405 | 1.0000 | 94306 |
| HIST_cell_mtt_net_roi | hist_cells | real_vig_consensus_OOS | net_roi_hi_minus_lo | 0.00730 | [-0.01177, 0.02715] | 0.4435 | 0.7405 | 1.0000 | 94306 |
| HIST_cell_mtt_late_drift | hist_cells | real_vig_consensus_OOS | late_drift_hi_minus_lo | 0.00369 | [-0.00676, 0.01408] | 0.4687 | 0.7405 | 1.0000 | 94306 |
| HIST_cell_bucket_mid_vs_late | hist_cells | real_vig_consensus_OOS | late_drift_hi_minus_lo | 0.01094 | [-0.02093, 0.04188] | 0.4747 | 0.7405 | 1.0000 | 94306 |
| HIST_cell_bucket_early_vs_late | hist_cells | real_vig_consensus_OOS | late_drift_hi_minus_lo | -0.00621 | [-0.02434, 0.01194] | 0.5119 | 0.7678 | 1.0000 | 94306 |
| NCAAB_model_dBrier_vs_fair | ncaab_model | fs_parlay_legs_real_vig_OOS | dBrier | -0.00005 | [-0.00021, 0.00012] | 0.5763 | 0.8324 | 1.0000 | 16972 |
| HIST_model_dBrier_vs_mid_date | hist_model | real_vig_consensus_OOS | dBrier | 0.00006 | [-0.00019, 0.00032] | 0.6507 | 0.8356 | 1.0000 | 94306 |
| HIST_model_dBrier_vs_mid | hist_model | real_vig_consensus_OOS | dBrier | 0.00006 | [-0.00021, 0.00032] | 0.6587 | 0.8356 | 1.0000 | 94306 |
| F3_model_dLogLoss_vs_mid | F3_model | F3_kalshi_OOS | dLogLoss | 0.00006 | [-0.00023, 0.00034] | 0.6691 | 0.8356 | 1.0000 | 35362 |
| HIST_model_dLogLoss_vs_mid | hist_model | real_vig_consensus_OOS | dLogLoss | 0.00012 | [-0.00043, 0.00064] | 0.6755 | 0.8356 | 1.0000 | 94306 |
| F3_model_dBrier_vs_mid_date | F3_model | F3_kalshi_OOS | dBrier | 0.00002 | [-0.00007, 0.00009] | 0.6967 | 0.8356 | 1.0000 | 35362 |
| F3_model_dBrier_vs_mid | F3_model | F3_kalshi_OOS | dBrier | 0.00002 | [-0.00007, 0.00010] | 0.7071 | 0.8356 | 1.0000 | 35362 |
| RFQ_cell_age_shortfall | rfq_cells | real_rfq_tickets | shortfall_hi_minus_lo | -0.00888 | [-0.14773, 0.09216] | 0.7395 | 0.8482 | 1.0000 | 157 |
| F3_cell_signed_obi_markout | F3_cells | F3_kalshi_OOS | signed_obb_high_vs_low_markout_next | 0.00001 | [-0.00007, 0.00008] | 0.8770 | 0.9570 | 1.0000 | 35362 |
| F3_cell_signed_obi_markout_date | F3_cells | F3_kalshi_OOS | signed_obb_high_vs_low_markout_next | 0.00001 | [-0.00007, 0.00010] | 0.8834 | 0.9570 | 1.0000 | 35362 |
| F3_cell_age_markout | F3_cells | F3_kalshi_OOS | age_high_vs_low_markout_next | 0.00000 | [-0.00026, 0.00021] | 0.9514 | 0.9925 | 1.0000 | 35362 |
| RFQ_cell_spread_shortfall | rfq_cells | real_rfq_tickets | shortfall_hi_minus_lo | 0.00488 | [-0.08440, 0.08913] | 0.9670 | 0.9925 | 1.0000 | 157 |
| RFQ_filter_obi_roi_diff_vs_all | rfq_cells | real_rfq_tickets | kept_minus_all_roi | 0.00000 | [0.00000, 0.00000] | 1.0000 | 1.0000 | 1.0000 | 69 |
| F3_cell_depth_markout | F3_cells | F3_kalshi_OOS | depth_high_vs_low_markout_next | - | - | - | - | - | 0 |
| F3_model_selected_roi_diff_vs_all | F3_model | F3_kalshi_OOS | roi_post_diff | - | - | - | - | - | 0 |
| HIST_model_selected_roi_diff_vs_all | hist_model | real_vig_consensus_OOS | roi_post_diff | - | - | - | - | - | 0 |

## 8. Frozen evaluator
- `research/freebuff_runs/gh025_frozen_eval.json`: n=35362, brier_model=0.12744639626056412, brier_market=0.1275691165658051, log_loss=0.4089430116188929, roi_post_fee_flat_dollar=-0.09707694089378119, roi_one_contract_post_fee=-0.04460203399968468, roi_post_fee_cluster95=[-0.11967502550254877, -0.07447523784134612].
- Frozen evaluator reports flat-$1/row stake ROI (roi_post_fee=-0.0971) and one-contract ROI (roi_one_contract_post_fee=-0.0446); the one-contract figure is comparable to the main-table per-contract F3 OOS ROI=-0.0459. Intermediate OOS prediction dump was deleted after evaluation.

## 9. Interpretation, limits, and why it missed
- No executable F3 or real-RFQ cell passes the pre-registered edge gate (post-fee ROI/edge CI lower > 0 with BH q<=0.05). The F3 T-60 taker hold-to-settlement post-fee ROI is negative with a 95% CI entirely below zero, and the real RFQ replay is dominated by hold/keep-cash (HOLD=0 vs C negative).
- Spread+markout+late-drift decomposition is descriptive and consistent with negative taker carry: spread cost and exact fees are known ex-ante; markout and late drift do not overcome them after fees.
- Why it missed: RFQ realization is sparse (226 tickets total; 136 settled audited fills; 69 settled tickets with quote-log leg matches) and near-all settled fills lost; the F3 Kalshi quote archive is snapshot-cadence (~30m) not a trade tape, so short-horizon adverse selection cannot be separated cleanly; the historical multi-season panel has multi-book dispersion/depth but only consensus odds (not executable Kalshi asks). OBI does predict next-snapshot markout in F3 OOS (+0.325c high-vs-low, BH q=0.0022), but its post-fee net ROI cell is not significant after BH (q=0.084).
- Next hypothesis: collect a real Kalshi trade tape / fill-level accepted RFQ quote log with pre-accept depth and quote ages across all of Dec-2026 and test the sign-robust imbalance signal on accepted-vs-skipped RFQs directly; require a positive absolute post-fee ROI CI against HOLD before any live claim.

## 10. Reproduce and artifacts
- Script: `research/freebuff_runs/gh025_rfq_microstructure_adverse_selection_sig.py`
- Metrics JSON: `research/freebuff_runs/gh025_rfq_microstructure_adverse_selection_sig.json`
- Frozen eval JSON (if present): `research/freebuff_runs/gh025_frozen_eval.json`
- Blind recompute: `research/freebuff_runs/gh025_blind_recompute.json` (21/21 headline checks matched, all_match=true; script `research/freebuff_runs/gh025_blind_recompute.py`).
- No git commit/push; no bets/APIs/secrets; all inputs read-only; written only under research/freebuff_runs/.
