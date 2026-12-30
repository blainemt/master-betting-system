# FBQ-966 — Realized RFQ correlation tax on real Kalshi combo fills, by leg structure

**Verdict: INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False; generated 2026-12-30T05:09:38.108329+00:00; research only)

## 1. Strongest counterargument first
- **Real fills do not contain the tested structure classes.** After field verification, 676 unique Kalshi combo tickets exist; the only class with usable settled prices and complete leg asks is cross-game lottery-style tickets (99% of the panel). Real same-player multi-leg combo fills = 0, real same-game multi-leg fills with complete asks and price = 5. So the by-class hypothesis (same-player vs same-game vs cross-game tax) cannot be answered with real fills; only within-cross-game composition and diagnostic lifts can be tested.
- **`posted_mult` is not a market quote.** In `data/real_kalshi_combos.jsonl`, `posted_mult * product(leg side_ask)` has median 1.0000 and 89.9% of tickets within 1% of 1 (n=388). The literal ratio `product_ask / (1/posted_mult)` is ~1 by construction and cannot differ by structure. The executable price used here is the recorded gross combo fill price; the real tax measure is `h_real = fill_price / product(leg side_ask)`.
- **The market may already price the dependence, and fees/spread can exceed any remaining edge.** Median `h_real` on real fills is 1.3989 (cross-game > independence fair 1); after the mandated exact ceil taker fee, median all-in ratio is 3.7119. Realized P&L on Blaine's recorded fills is negative: -31.90% on 665 settled tickets ($-596.26 on $1869.16 stake).
- **Multi-season / F3 baseline limits.** Real combo fills exist only in the 2026-27 fall window (70 ET placement dates, 2026-09-26..2026-12-29; 66 after reserve-holdout exclusions). No 2023-24..2025-26 real Kalshi combo fill history exists, and combo-level B1_market_close / Kalshi mid closing quotes do not exist locally; the EDGE gate therefore cannot be met or fully evaluated.

## 2. Data, coverage and guardrails
- **Raw file:** `data/real_kalshi_combos.jsonl` read-only, 2606 rows, 676 unique ticket tickers. Row classes: {"fill_row": 375, "settlement": 676, "close": 19, "other": 15, "accept_fill": 77, "accept_fill_reconstructed": 47, "ev_correction": 7, "combo_group": 3, "correction": 3, "missed_legs_final_regrade": 193, "leg_grades": 955, "ticket_dead_unsettled": 1, "combo_fill": 195, "combo_placed": 3, "fill_reconciliation": 3, "leg_grades_update": 34}.
- **Dedupe:** leg_grades rows=955 over 660 tickers; duplicate rows=295, duplicate ref_ids=36; complete-result conflicts across duplicate complete rows=0. Latest complete grade per ticker chosen (prefer graded_complete, then latest graded_at; ref_id duplicates removed).
- **Field verification:** `posted_mult` identity median=1.0000, share within 1%=0.8994845360824743; gross fill price sources = {"allin_solve": {"n": 1, "median_h": 1.1642233844289231}, "chosen_quote_no_bid": {"n": 38, "median_h": 1.208708772635367}, "cost/contracts": {"n": 83, "median_h": 1.6188080253345432}, "yes_price/fill_yes_price": {"n": 219, "median_h": 1.397306026346831}}.
- **ET dates:** timestamps converted to America/New_York; panel dates=41 ET, games=156, date range=2026-10-21..2026-12-27. Holdout rule: Nov 28-29, 2026 never used for fit or eval; Dec 28-29 reserve holdout excluded too; excluded ET dates 2026-11-28/29 and 2026-12-28/29.
- **Primary panel flow:** settled complete tickets=617; no-void=518; complete leg asks=527; primary (asks+price+settled+no-void+n>=2+non-holdout)=341; wins=8 (hit rate 0.0235).
- **F3 guardrail audit:** derived F3 panel `research/freebuff_runs/fbq945_work/f3_dec2026_legs.parquet` rows=37485, ET dates=20, unique tickers=19101, ask nonnull=37485, coverage gate(15+ dates,23k+ legs)=True; quote_time_log parquet files=626, results.jsonl lines=35508.
- **Guardrails obeyed:** no SQLite opened; no translated_main_fair/synthetic-ask rows; real recorded Kalshi asks/fills only; no maker-ROI claim; no bets/orders/APIs; no secrets; no live/recorder edits; no git push; exact ceil taker fee per contract = ceil(0.07*p*(1-p)*100)/100 applied to all modeled ROI; recorded actual fees reported separately. Single-leg products of asks are described as independence diagnostics, never as executable combo ROI.

## 3. Implied tax h_real = fill_price / product(leg side_asks), by leg structure
Primary panel: settled real Kalshi combo fills, complete leg side_asks, recorded gross fill price, no void, n_legs>=2, ET-date holdouts excluded.

| metric | n | value | 95% CI (ticket cluster) | 95% CI (ET-date cluster) |
|---|---:|---:|---|---|
| median h_gross | 341 | 1.3989 | [1.3250904791128966, 1.5440578817305475] | [1.229831219369279, 1.6130087573837706] |
| mean log h_gross (vs 0) | 341 | 0.6059 | [0.5181367137063065, 0.7014663141548609] | [0.457574432887801, 0.7779516279350722] |
| median h_allin (rule fee) | 341 | 3.7119 | - | - |
| mean price / median price | 341 | 0.0458 / 0.0088 | - | - |
| mean product ask / median | 341 | 0.0385 / 0.0056 | - | - |
| share h_gross>1 | 341 | 0.848 | - | - |

By ticket structure class (real fills):

| class | n | dates | wins | median h_gross | CI ticket | CI date | mean log h | p(log h vs 0) |
|---|---:|---:|---:|---:|---|---|---:|---:|
| same_player | 0 | - | - | - | - | - | - | - |
| same_game | 5 | 3 | 1 | 1.0409 | [1.0027335516410723, 1.0950080515297906] | [1.0027335516410723, 1.0540674603174605] | 0.0407 | 0.0013 |
| cross_game | 336 | 39 | 7 | 1.4293 | [1.3314876404352867, 1.54999963365875] | [1.229831219369279, 1.6171572160408239] | 0.6143 | 0.0013 |

- Class comparison note: same_player real fills=0, same_game multi-leg with full price+asks=5, cross_game=336. Direct class tax comparison is INCONCLUSIVE (required same-player and same-game fills missing).

Composition regression inside real fills: `log(h_gross) ~ 1 + same_game_pair_share + same_player_pair_share + log(n_legs) + protected_leg_share` (OLS; ticket- and ET-date-clustered bootstrap):

| term | coef | 95% CI ticket | 95% CI date | p |
|---|---:|---|---|---:|
| intercept | -1.0473 | [-1.5487902371530065, -0.5866162826543584] | [-1.7977894233754494, -0.3197429782610808] | 0.0013 |
| sg_pair_share | +0.6327 | [0.057459372657938955, 1.0994490459712727] | [-0.28705987072724026, 1.4824093772668079] | 0.0375 |
| sp_pair_share | +4.3873 | [-1.7096659525434954, 16.123772869278252] | [-6.746997730713424, 23.364232160556547] | 0.1950 |
| log_n_legs | +0.4766 | [0.33919520558378957, 0.6337663146406082] | [0.2726014924659113, 0.6966903962699617] | 0.0013 |
| protected_share | -0.2796 | [-0.7945898989044196, 0.27458018445829613] | [-1.4984333817155209, 0.16718660726814408] | 0.2750 |

- Pure cross-game (no same-game pairs) vs mixed tickets: pure n=25, median h=1.1193; mixed n=316, median h=1.4517; difference in mean log h (pure - mixed)=-0.1084, CI=[-0.5216624249858011, 0.5713150670735955], p=0.7025.
- n_legs bucket table (shows leg-count/price-quantization confounding; h rises with leg count):

| n_legs | n | median h | mean log h | hit rate | mean price | mean prod ask |
|---|---:|---:|---:|---:|---:|---:|
| 2-4 | 10 | 1.0292 | 0.0540 | 0.2000 | 0.2584 | 0.2511 |
| 5-10 | 19 | 1.0429 | -0.0353 | 0.1053 | 0.2129 | 0.2160 |
| 11-20 | 81 | 1.2407 | 0.3106 | 0.0000 | 0.0500 | 0.0427 |
| 21-40 | 132 | 1.6003 | 0.7175 | 0.0152 | 0.0259 | 0.0198 |
| 41-200 | 99 | 1.6188 | 0.8774 | 0.0202 | 0.0154 | 0.0045 |

Comparison to FBQ-940 published lifts (same-player under/over stacks, real-vig consensus / F3 product diagnostic) and box-score lifts below:

| FBQ-940 variant | lift |
|---|---:|
| Q12_PRT3_UUU_hist_2024-25 | 1.790 |
| Q12_PRT3_UUU_hist_2025-26 | 1.857 |
| Q18_PRAT4_UUUU_hist_2024-25 | 2.149 |
| Q18_PRAT4_UUUU_hist_2025-26 | 2.311 |
| Q11_PRT3_OOO_hist_2024-25 | 1.583 |
| Q11_PRT3_OOO_hist_2025-26 | 1.591 |
| Q17_PRAT4_OOOO_hist_2024-25 | 1.704 |
| Q17_PRAT4_OOOO_hist_2025-26 | 1.730 |
| Q12_PRT3_UUU_F3_dec2026 | 1.635 |
| Q18_PRAT4_UUUU_F3_dec2026 | 2.093 |
| Q11_PRT3_OOO_F3_dec2026 | 1.457 |
| Q17_PRAT4_OOOO_F3_dec2026 | 1.806 |

## 4. Empirical lifts (diagnostic): settled real-ticket leg pairs and box-score joint hit rates
- Real-ticket leg calibration (out-of-fold logistic on ask): n_legs=11560, mean ask=0.8624, mean hit=0.8575, mean p_cal=0.8575, Brier ask=0.1136, Brier p_cal OOF=0.1136.

| pair class | n pairs | both-hit rate | mean prod ask | lift vs prod ask | CI ticket | CI date | lift vs calibrated marginals | CI ticket | p (vs 1) |
|---|---:|---:|---:|---:|---|---|---:|---|---:|---:|
| same_player | 1102 | 0.7396 | 0.7847 | 0.9424 | [0.9059999629416953, 0.9800154929004269] | [0.8995719445243219, 0.9984901465125126] | 0.9493 | [0.9094657198837828, 0.9935359474652405] | 0.0050 |
| same_game | 34310 | 0.7806 | 0.7890 | 0.9894 | [0.9700777812578478, 1.0091689404909279] | [0.9552023378237718, 1.0321775751469051] | 0.9961 | [0.9763574139051036, 1.0173338711283761] | 0.3350 |
| cross_game | 239800 | 0.7953 | 0.7937 | 1.0021 | [0.9847200728162111, 1.0211051838437202] | [0.9636183151309327, 1.041086411428219] | 1.0087 | [0.9900619035594843, 1.0272259987419463] | 0.8075 |

Box-score joint-hit lifts (single season only; fixed round-number thresholds, not real prop lines; holdout dates excluded):

- NBA box: {'rows_player_games': 5208, 'dates': 34, 'games': 241, 'holdout_rows_excluded': 313, 'date_min': '2026-11-18', 'date_max': '2026-12-26'}
- NHL box: {'rows_player_games': 17172, 'dates': 65, 'games': 477, 'holdout_rows_excluded': 540, 'date_min': '2026-10-16', 'date_max': '2026-12-26'}

| cell | n events | joint rate | independent expected | lift | CI game | CI date | p game |
|---|---:|---:|---:|---:|---|---|---:|

## 5. OOS model and fee-adjusted ROI
- Expanding chronological ET-date walk-forward (min 5 prior dates and 30 prior tickets; strict earlier dates; holdouts excluded): tickets=341, dates=41, features=['sg_pair_share', 'sp_pair_share', 'log_n', 'protected_share']; OOS M_PROD n=308 over 35 dates (7 wins); OOS M_MKT n=308 over 35 dates (7 wins).
- M_PROD = logistic offset logit(product leg asks); M_MKT = logistic offset logit(gross fill price). Model ticker probability uses only structure composition features; no synthetic prices, no market-close/B1 combo baseline exists locally (B1/Kalshi mid gate unavailable).

### M_PROD OOS metrics (n=308, dates=35, wins=7)

| predictor | Brier | logloss | mean p |
|---|---:|---:|---:|
| p_fill | 0.0190 | 0.0689 | 0.0468 |
| p_prod | 0.0228 | 0.0970 | 0.0394 |
| p_allin | 0.0197 | 0.0790 | 0.0576 |
| p_model | 0.0231 | 0.1189 | 0.0246 |

| contrast | delta Brier | CI ticket | CI date | p | delta logloss | p logloss |
|---|---:|---|---|---:|---:|---:|
| model - p_fill | 0.0041 | [-0.0032347987556495313, 0.012505339756995883] | [-0.0038765909675799065, 0.014861450991912568] | 0.3100 | 0.0500 | 0.1750 |
| model - p_prod | 0.0003 | [-0.004704773927986493, 0.005438552056222114] | [-0.004724926115653065, 0.0064726445465153526] | 0.9225 | 0.0219 | 0.2425 |
| model - p_allin | 0.0034 | [-0.004401662575498119, 0.012117792210394142] | [-0.005218924445072443, 0.014709374305122404] | 0.4200 | 0.0399 | 0.3150 |

| ROI strategy | n bets | dates | wins | ROI (pool) | CI date | CI game | CI ticket | p (ticket) |
|---|---:|---:|---:|---:|---|---|---|---:|
| S1_primary_model_prod_gt_allin | 6 | 4 | 1 | -40.86% | [-1.0, -0.20634920634920637] | [-1.0, 0.447178002894356] | [-1.0, 0.4104372355430182] | 0.3775 |
| S2_model_prod_gt_fill | 7 | 4 | 1 | -41.41% | [-1.0, -0.20963195194562267] | [-1.0, 0.4255844896407527] | [-1.0, 0.38150169233957293] | 0.3400 |
| S3_model_mkt_gt_allin | 6 | 4 | 1 | -40.86% | [-1.0, -0.20634920634920637] | [-1.0, 0.447178002894356] | [-1.0, 0.4104372355430182] | 0.3775 |
| S4_all_oos_tickets | 308 | 35 | 7 | -60.52% | [-0.8780595801382722, -0.27849673716745366] | [-0.832987948739779, -0.3479238703446799] | [-0.8636633861061576, -0.3639428740228911] | 0.0013 |
| S5_fill_below_prod_ask | 48 | 21 | 2 | -72.66% | [-1.0, -0.43491789430939176] | [-1.0, -0.32001366494334477] | [-1.0, -0.29794872841215053] | 0.0075 |
| S6_model_mkt_edge_gt_1pct | 5 | 3 | 1 | -39.65% | [-1.0, -0.19484702093397746] | [-1.0, 0.41043723554301825] | [-1.0, 0.43781452192667136] | 0.3550 |

- Price-matched placebo (outcomes redrawn ~ Bernoulli(fill price)): primary={"n": 6, "observed_roi": -0.40863394441159084, "placebo_mean": -0.05972797161442935, "placebo_p95": 0.7740981667652277, "p_placebo_ge_observed": 0.90625}; all-tickets={"n": 308, "observed_roi": -0.6051608660079619, "placebo_mean": -0.18924014254027713, "placebo_p95": 0.12811181140582364, "p_placebo_ge_observed": 0.99625}.

### M_MKT OOS metrics (n=308, dates=35, wins=7)

| predictor | Brier | logloss | mean p |
|---|---:|---:|---:|
| p_fill | 0.0190 | 0.0689 | 0.0468 |
| p_prod | 0.0228 | 0.0970 | 0.0394 |
| p_allin | 0.0197 | 0.0790 | 0.0576 |
| p_model | 0.0224 | 0.0856 | 0.0236 |

| contrast | delta Brier | CI ticket | CI date | p | delta logloss | p logloss |
|---|---:|---|---|---:|---:|---:|
| model - p_fill | 0.0034 | [-0.003477308489556663, 0.011236278325643615] | [-0.004373358090537165, 0.013572386390897577] | 0.3800 | 0.0167 | 0.4150 |
| model - p_prod | -0.0005 | [-0.005601509390898094, 0.004623374721492844] | [-0.005617323870161055, 0.005764164027715285] | 0.8575 | -0.0113 | 0.4975 |
| model - p_allin | 0.0026 | [-0.004580097102468286, 0.01067602849205751] | [-0.005606301928285444, 0.013543567501529869] | 0.5275 | 0.0066 | 0.7950 |

| ROI strategy | n bets | dates | wins | ROI (pool) | CI date | CI game | CI ticket | p (ticket) |
|---|---:|---:|---:|---:|---|---|---|---:|
| S1_primary_model_prod_gt_allin | 3 | 2 | 1 | -37.62% | [-1.0, -0.19484702093397746] | [-1.0, 0.5267175572519084] | [-1.0, 0.5267175572519084] | 0.5925 |
| S2_model_prod_gt_fill | 6 | 3 | 1 | -40.22% | [-1.0, -0.19484702093397746] | [-1.0, 0.3798813302056023] | [-1.0, 0.4335733176862962] | 0.3775 |
| S3_model_mkt_gt_allin | 3 | 2 | 1 | -37.62% | [-1.0, -0.19484702093397746] | [-1.0, 0.5267175572519084] | [-1.0, 0.5267175572519084] | 0.5925 |
| S4_all_oos_tickets | 308 | 35 | 7 | -60.52% | [-0.8780595801382722, -0.27849673716745366] | [-0.832987948739779, -0.3479238703446799] | [-0.8636633861061576, -0.3639428740228911] | 0.0013 |
| S5_fill_below_prod_ask | 48 | 21 | 2 | -72.66% | [-1.0, -0.43491789430939176] | [-1.0, -0.32001366494334477] | [-1.0, -0.29794872841215053] | 0.0075 |
| S6_model_mkt_edge_gt_1pct | 3 | 2 | 1 | -37.62% | [-1.0, -0.19484702093397746] | [-1.0, 0.5267175572519084] | [-1.0, 0.5267175572519084] | 0.5925 |

- Price-matched placebo (outcomes redrawn ~ Bernoulli(fill price)): primary={"n": 3, "observed_roi": -0.3761696818465377, "placebo_mean": -0.04709918902058639, "placebo_p95": 0.8714909544603868, "p_placebo_ge_observed": 0.905}; all-tickets={"n": 308, "observed_roi": -0.6051608660079619, "placebo_mean": -0.18924014254027713, "placebo_p95": 0.12811181140582364, "p_placebo_ge_observed": 0.99625}.

### Canonical FBQ-911 Design B Dec-2026 folds (secondary)
- Dec panel tickets=200 over 16 dates, wins=3; folds are small (underpowered).

| fold | train dates | test dates | n_train | n_test | test wins | M_PROD Brier | vs fill | M_MKT Brier | vs fill |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 2026-12-03..2026-12-06 | 2026-12-07..2026-12-13 | 34 | 37 | 0 | 0.0229 | 0.0151 | 0.0125 | 0.0047 |
| 2 | 2026-12-03..2026-12-13 | 2026-12-14..2026-12-19 | 71 | 34 | 1 | 0.0139 | 0.0004 | 0.0166 | 0.0031 |
| 3 | 2026-12-03..2026-12-19 | 2026-12-21..2026-12-27 | 105 | 95 | 2 | 0.0230 | 0.0110 | 0.0197 | 0.0077 |

- Combined Design B test: n=166, dates=14, wins=3, Brier model=0.0211 vs fill=0.0114; ROI primary={"n_bets": 18, "n_dates": 5, "wins": 0, "roi": -1.0, "roi_equal_dollar_stake": -1.0, "ci_ticket": [-1.0, -1.0], "ci_date": [-1.0, -1.0], "ci_game": [-1.0, -1.0], "p_ticket": 0.00125, "p_date": 0.00125, "p_game": 0.00125, "mean_cost": 0.0828222222222222, "mean_price": 0.07226666666666666, "date_min": "2026-12-08", "date_max": "2026-12-12"}; ROI all={"n_bets": 166, "n_dates": 14, "wins": 3, "roi": -0.6060078609797983, "roi_equal_dollar_stake": -0.9525596768816633, "ci_ticket": [-1.0, -0.1745544016888411], "ci_date": [-1.0, -0.13067941481692866], "ci_game": [-1.0, -0.20483442418986647], "p_ticket": 0.0075, "p_date": 0.0075, "p_game": 0.0025, "mean_cost": 0.045869669383682435, "mean_price": 0.03538774167283907, "date_min": "2026-12-08", "date_max": "2026-12-27"}.

## 6. Mandatory feature discovery (strict WF OOS; all included in BH/Holm)
- Leg-level feature panel: rows=12286, dates=43, usable settled no-void tickets=474. PBP NBA PBP tables cover only 2026-12-20..12-26 (6 ET dates); NHL shifts/TOI cover only 2026-03-28..29; NBA/NHL box tables are single-season. All joins use ET dates and strictly earlier games; Nov 28-29 excluded.

| candidate | verified source columns | coverage legs/dates | n_test | dates | delta Brier | CI game | CI date | p |
|---|---|---|---:|---:|---:|---|---|---:|
| pbp_prior_stint_minutes_gap | research/feature_mart/pbp/nba_player_box.parquet:stint_minutes,minutes_box (prior game, ET) | 2586/6 | 2128 | 4 | 0.0046 | [0.0012569831155103586, 0.010517745375536342] | [0.0002666488625467854, 0.017541932075961508] | 0.0025 |
| pbp_prior_q1_minutes_share | research/feature_mart/pbp/nba_player_box.parquet:q1_minutes,minutes_box (prior game) | 2586/6 | 2128 | 4 | -0.0002 | [-0.0018886765559209325, 0.0013334018648597191] | [-0.002983838280254156, 0.0024275217237296064] | 0.8250 |
| pbp_prior_q4_minutes_share | research/feature_mart/pbp/nba_player_box.parquet:q4_minutes,minutes_box (prior game) | 2586/6 | 2128 | 4 | -0.0001 | [-0.0002551163502172421, 1.505917744077874e-05] | [-0.0001664319806866306, -4.56027966311502e-05] | 0.1000 |
| pbp_prior_usage_proxy_per_min | research/feature_mart/pbp/nba_player_box.parquet:usage_proxy_per_min (prior game) | 2586/6 | 2128 | 4 | -0.0002 | [-0.0009510286789617002, 0.0008680277334003418] | [-0.00046828094523648545, 0.0006058929605225852] | 0.6850 |
| pbp_prior_rotation_stint_cv | research/feature_mart/pbp/nba_stints.parquet:duration_sec (prior game, std/mean) | 2586/6 | 2128 | 4 | 0.0005 | [7.498748490289207e-05, 0.0011425578689405146] | [3.20871528290418e-05, 0.0014825704579412033] | 0.0250 |
| pbp_prior_game_play_count | research/feature_mart/pbp/nba_plays.parquet:game_id count (prior game) | 2586/6 | 2128 | 4 | 0.0063 | [0.0006163934078241248, 0.013217479093088496] | [-0.0025137526152170654, 0.020582496604168478] | 0.0150 |
| box_prior3_minutes_mean | nba_box_player_games.parquet:minutes (prior 3 games, strict ET date) | 4918/21 | 4812 | 19 | 0.0002 | [-1.3761375771675074e-05, 0.00035190636685611] | [-5.896850907889569e-05, 0.0004845708560001583] | 0.0950 |
| box_prior5_starter_share | nba_box_player_games.parquet:starter (prior 5 games) | 4918/21 | 4812 | 19 | 0.0004 | [2.0195601378526627e-05, 0.00088222997949792] | [-0.00021955079013802909, 0.0014183506317170245] | 0.0450 |
| box_rest_days | nba_box_player_games.parquet:date (days since prior game) | 4918/21 | 4812 | 19 | 0.0002 | [-0.00022309592748344075, 0.0006465728084242656] | [-0.00031435538420650547, 0.0006381038276034038] | 0.4350 |
| box_stat_vol5 | nba_box_player_games.parquet:{pts,reb,ast,tpm} std prior 5 games | 4578/20 | 4448 | 17 | 0.0001 | [-0.00023536180724882677, 0.000556833107823009] | [-0.0005222353606947849, 0.0006546216800967703] | 0.3800 |
| box_team_total_vol5 | nba_box_player_games.parquet:team_pts+opp_pts team prior 5 games | 4833/20 | 4676 | 17 | -0.0002 | [-0.0015609389852354444, 0.000759403140498946] | [-0.001901399399457869, 0.0009951894023146396] | 0.7750 |
| ms_ask_dispersion | real_kalshi_combos.jsonl legs side_ask log-std within ticket | 12286/43 | 12085 | 40 | 0.0000 | [-0.00014793150550444043, 0.00020794580618687633] | [-0.0001553158743307379, 0.00020519785410761748] | 0.9150 |
| ms_same_game_pair_share | real_kalshi_combos.jsonl leg events same-game pair share | 12286/43 | 12085 | 40 | 0.0003 | [-1.0344085660514687e-05, 0.0005733983384832488] | [-4.7241228821867653e-05, 0.0008392664345768395] | 0.0650 |
| ms_protected_leg_share | real_kalshi_combos.jsonl leg series PROT share | 12286/43 | 12085 | 40 | 0.0004 | [-0.00029814526670488, 0.0010634525579207472] | [-0.00016498242250060247, 0.0008569050465763394] | 0.2950 |
| ms_log_n_legs | real_kalshi_combos.jsonl ticket n_legs log | 12286/43 | 12085 | 40 | 0.0001 | [-3.5843819084946837e-06, 0.00022039116268242099] | [-2.0892374267344217e-05, 0.0002693567596085103] | 0.0650 |

PBP candidates are very underpowered because PBP covers only 6 NBA ET dates; no candidate is promoted. Every candidate (including untestable coverage) is in the global ledger with p=1 for untestable cells.

## 7. Multiple testing and price-matched placebo
- Global ledger rows=53; BH q<=0.05: 12; Holm q<=0.05: 0; families: {"tax_h": 6, "pair_lift": 6, "model_metric": 12, "roi": 14, "feature_candidate": 15}.

| id | family | n | stat | p | q_BH | q_Holm |
|---|---|---:|---:|---:|---:|---:|
| cross_game_log_h_vs_0 | tax_h | 341 | 0.6059 | 0.0013 | 0.0110 | 0.0663 |
| realized_panel_log_h_allin_vs_0 | tax_h | 341 | 1.6102 | 0.0013 | 0.0110 | 0.0663 |
| tax_class_same_game_minus_cross_game | tax_h | 341 | -0.5736 | 0.0013 | 0.0110 | 0.0663 |
| M_PROD_S4_all_oos_tickets | roi | 308 | -0.6052 | 0.0013 | 0.0110 | 0.0663 |
| M_MKT_S4_all_oos_tickets | roi | 308 | -0.6052 | 0.0013 | 0.0110 | 0.0663 |
| F3B_combined_M_PROD_edge_gt0 | roi | 18 | -1.0000 | 0.0013 | 0.0110 | 0.0663 |
| feat_pbp_prior_stint_minutes_gap | feature_candidate | 2128 | 0.0046 | 0.0025 | 0.0189 | 0.1175 |
| leg_pair_lift_ask_same_player | pair_lift | 1102 | 0.9424 | 0.0050 | 0.0331 | 0.2300 |
| M_PROD_S5_fill_below_prod_ask | roi | 48 | -0.7266 | 0.0075 | 0.0361 | 0.3375 |
| M_MKT_S5_fill_below_prod_ask | roi | 48 | -0.7266 | 0.0075 | 0.0361 | 0.3375 |
| F3B_combined_all | roi | 166 | -0.6060 | 0.0075 | 0.0361 | 0.3375 |
| leg_pair_lift_cal_same_player | pair_lift | 1102 | 0.9493 | 0.0100 | 0.0442 | 0.4200 |
| feat_pbp_prior_game_play_count | feature_candidate | 2128 | 0.0063 | 0.0150 | 0.0612 | 0.6150 |
| feat_pbp_prior_rotation_stint_cv | feature_candidate | 2128 | 0.0005 | 0.0250 | 0.0946 | 1.0000 |
| reg_log_h_sg_pair_share | tax_h | 341 | 0.6327 | 0.0375 | 0.1325 | 1.0000 |
| feat_box_prior5_starter_share | feature_candidate | 4812 | 0.0004 | 0.0450 | 0.1491 | 1.0000 |
| feat_ms_same_game_pair_share | feature_candidate | 12085 | 0.0003 | 0.0650 | 0.1914 | 1.0000 |
| feat_ms_log_n_legs | feature_candidate | 12085 | 0.0001 | 0.0650 | 0.1914 | 1.0000 |
| feat_box_prior3_minutes_mean | feature_candidate | 4812 | 0.0002 | 0.0950 | 0.2650 | 1.0000 |
| feat_pbp_prior_q4_minutes_share | feature_candidate | 2128 | -0.0001 | 0.1000 | 0.2650 | 1.0000 |
| M_PROD_logloss_vs_p_fill | model_metric | 308 | 0.0500 | 0.1750 | 0.4417 | 1.0000 |
| reg_log_h_sp_pair_share | tax_h | 341 | 4.3873 | 0.1950 | 0.4698 | 1.0000 |
| M_PROD_logloss_vs_p_prod | model_metric | 308 | 0.0219 | 0.2425 | 0.5588 | 1.0000 |
| feat_ms_protected_leg_share | feature_candidate | 12085 | 0.0004 | 0.2950 | 0.5754 | 1.0000 |
| M_PROD_brier_vs_p_fill | model_metric | 308 | 0.0041 | 0.3100 | 0.5754 | 1.0000 |

## 8. Gate checks and verdict
| Gate | Required | Observed | Pass |
|---|---|---|---|
| Real fills in all three structure classes (n>=20 each) | same_player/same_game/cross_game each n>=20 | same_player=0, same_game=5, cross_game=336 | False |
| Primary ROI positive with both clustered CI lowers >0 | ROI>0, game CI lo>0, ET-date CI lo>0 | ROI=-40.86% n=6 dates=4 CI_game=[-1.0, 0.447178002894356] CI_date=[-1.0, -0.20634920634920637] | False |
| n>=50 bets over >=15 ET dates | n>=50 and dates>=15 | n=6, dates=4 | False |
| Global BH q<=0.05 and Holm<=0.05 (primary ROI) | both <=0.05 | BH=0.5754, Holm=1.0000 | False |
| Model beats real fill-price baseline on Brier and log-loss | delta Brier<0 and delta logloss<0 | dBrier=0.0041 p=0.3100, dLL=0.0500 p=0.1750 | False |
| Model beats B1_market_close on Brier and log-loss | combo-level B1 close quotes available | unavailable: no combo-level closing consensus quotes in local data | False |
| Model beats Kalshi combo mid on Brier and log-loss | combo-level Kalshi mid available | unavailable: real_kalshi_combos has accepted fills/chosen quote, not a combo bid/ask mid panel | False |
| Consistent direction across full-season folds | multi-season real combo fills 2023-24..2026-27 | unavailable: real combo fills start 2026-09-26 (single 2026-27 fall window) | False |
| Price-matched placebo | observed ROI above placebo at p<=0.05 | placebo_primary={"n": 6, "observed_roi": -0.40863394441159084, "placebo_mean": -0.05972797161442935, "placebo_p95": 0.7740981667652277, "p_placebo_ge_observed": 0.90625} | False |
| No synthetic ask ROI / real Kalshi asks only | translated_main_fair rows=0 | 0 synthetic/fair==ask rows; real recorded side_asks and fill prices only | True |
| F3 Dec-2026 coverage (15+ ET dates, 23k+ legs) | 15+ dates and 23k+ legs from quote_time_log+results.jsonl | rows=37485, dates=20, tickers=19101 | True |

**Verdict: INCONCLUSIVE.** On the available settled real combo fills (n=341, 41 ET dates), the fee-adjusted OOS ROI gate fails (primary strategy n=6, ROI=-40.86%); realized recorded P&L is -31.90%. The by-structure tax hypothesis cannot be tested because real same-player fills=0 and priced same-game multi-leg fills=5, and multi-season combo fills / combo-level B1 / Kalshi mid are missing. Verdict is INCONCLUSIVE for the by-structure claim; NO EDGE on the available cross-game real fills. Confidence: high on the data limitation; moderate on the negative cross-game evidence (n=341, wins=8).

**Named next branches:**
1. Collect >=15 ET dates of real same-player and same-game multi-leg combo/RFQ fills with per-leg side asks and recorded fill prices (with outcomes), so the tax can be estimated directly for the classes that have positive empirical lift.
2. Test the structure-composition tax on live RFQ quotes (including skipped quotes and bid/ask mid) rather than accepted fills, and add combo-level closing/mid baselines to test the EDGE gate without the B1/Kalshi-mid gap.

## 9. Files and hygiene
- Script: `research/freebuff_runs/fbq966_corr_realized_rfq_correlation_tax_by_leg_structure.py`
- Metrics JSON: `research/freebuff_runs/fbq966_corr_realized_rfq_correlation_tax_by_leg_structure.json`
- Report: `research/freebuff_runs/fbq966_corr_realized_rfq_correlation_tax_by_leg_structure.md`
- Preregistration: `research/freebuff_runs/fbq966_preregistration.json`
- OOS predictions CSV: not retained because verdict is not EDGE or DEPLOYABLE FIX.
- Intermediate files: none left; no raw prediction dumps created.
