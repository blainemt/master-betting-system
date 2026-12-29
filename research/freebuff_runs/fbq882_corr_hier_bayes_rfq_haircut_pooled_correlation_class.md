# FBQ-882 — Pooled hierarchical Bayesian RFQ haircut model (correlation-class, sport and leg-count random effects; staleness fixed effect)

Generated: 2026-12-28T18:13:56.738464+00:00. Research only. Read-only inputs. No bets, no RFQ/order APIs, no SQLite opened, no maker-ROI claim, no synthetic-ask ROI claim.

## Verdict: **NO EDGE**

- **EDGE = False. DEPLOYABLE_FIX = False.**
- **Strongest counterargument first:** Partial pooling can manufacture or erase a class gap from priors, and the same_game primary class has only n=14 fills (of 379); real fills are Blaine-selected RFQ tickets dominated by long cross-game/cross-sport lottery combos with 0-1 realized hits, and the fixed Dec test window has only 10 ET dates (<15 gate), so class gaps are observational associations on a selected sample and OOS ROI power is far below the gate.
- **Confidence:** high that no executable OOS fee-adjusted ROI rule passes the gate; low-to-moderate for fine same_game class claims (n=14) and staleness (time-matched n=99 over 11 ET dates)
- **Hypothesis:** same-game positive-correlation combos are taxed more than cross-game combos. Main panel gap same_game-cross_game = -0.1836 [-0.6262, +0.2523] (posterior two-sided p=0.42); cross_sport-cross_game = +0.0127 [-0.3158, +0.3435] (p=0.95). Time-matched panel: same_game-cross_game = +0.0822 [-0.6041, +0.7668] (p=0.8); cross_sport-cross_game = +0.1416 [-0.1761, +0.4452] (p=0.35). Partial pooling shrinks the small same-game class (n small) toward the overall mean; prior sensitivity is reported below.
- **F3 guardrail:** PASS — quote_time_log 577 files / 3299596 rows / 74742 unique tickers / 27 ET dates (2026-12-03..2026-12-29); results.jsonl rows=34399, joined tickers=34194.

## 1. Data audit and guardrails

Inputs verified read-only (parquet metadata / line counts):

| file | rows / lines | columns (first) |
|---|---:|---|
| kalshi_pregame_snapshots.parquet | 3028906 | snapshot_id, sport, series, ticker, game_start_utc, minutes_to_tip, pregame, side, bid, ask, market_status |
| book_game_snapshots_dec.parquet | 1515041 | sport, snapshot_ts, event_id, commence_time, home_team, away_team, bookmaker, market, outcome, point, price, lead_h |
| sharp_event_odds.parquet | 5442994 | sport, kind, snapshot_ts, commence_time, event_id, home_team, away_team, bookmaker, market, outcome, player, point |
| kalshi_combo_legs.parquet | 17881 | ticker, leg_idx, market_ticker, sport, side, series, outcome, side_ask, model_p, cal_p, placement_p_alt, builder_model_floor |
| nba_games.parquet | 3904 | sport, gid, date, start_utc, away, home, away_score, home_score, src |
| nhl_games.parquet | 4547 | sport, gid, date, start_utc, away, home, away_score, home_score, src, state |
| nfl_games.parquet | 1127 | game_id, gameday, away_team, home_team, away_score, home_score, location |
| nba_box_player_games.parquet | 6579 | sport, game_id, date, team, pid, player, jersey, dnp, reason, starter, minutes, pts |
| nhl_box_player_games.parquet | 17712 | sport, game_id, date, team, pid, player, jersey, position, minutes, goals, ast, pts |
| nba_injury_snapshots.parquet | 14430 | snap_ts, team, player, pid, status, item_date, src_file |
| real_kalshi_combos.jsonl | 2294 | — |
| results.jsonl | 34399 | — |

Guardrails: translated_main_fair_used=0; real_kalshi_asks_only=True; synthetic_ask_roi_claims=False; sqlite_opened=False; maker_roi_claim=False; nov2829_excluded_from_fit=True; ET conversion: all timestamps converted UTC -> America/New_York; fill_date_et and ticker ET datecode game dates.

## 2. Panel construction

- Combo panel: 555 combos; 528 have a fill price; 410 have complete leg asks; 451 settled.
- Fit panel (fill price + complete real leg asks, Nov 28-29 excluded): **n=379**, 40 ET dates (2026-10-21..2026-12-26), 144 games, settled n=296; class counts {'cross_game': 233, 'cross_sport': 132, 'same_game': 14}; kbin counts {'35-48': 92, '49+': 80, '25-34': 68, '17-24': 63, '9-16': 58, '2-8': 18}; y=log(fill/prod ask) mean=+0.6334 sd=+0.9208.
- Time-matched quote-log panel: fills extracted=489, drops={'nov2829_excluded': 39}; matched n=99 over 11 ET dates; class counts {'cross_game': 67, 'cross_sport': 31, 'same_game': 1}; median max-age=+14.67 min, max max-age=+34.43 min.

## 3. Hierarchical Bayesian model — extended real-ask panel

- Spec: `y ~ 1 + log_n_legs + mean_leg_ask + p_cross_sport + RE(class 3) + RE(sport shares 5) + RE(kbin 6)`; n=379; posterior draws=12000; prior: beta N(0,100^2); sigma2, tau2_j ~ IG(0.5,0.5).

### Fixed effects

| term | mean | sd | 95% CrI | split Rhat |
|---|---:|---:|---|---:|
| intercept | -0.2000 | +0.9492 | [-2.0816, +1.5699] | +1.000 |
| log_n_legs | +0.8957 | +0.1858 | [+0.5562, +1.2729] | +1.000 |
| mean_leg_ask | -2.7204 | +0.4913 | [-3.6734, -1.7582] | +1.000 |
| p_cross_sport | +0.3670 | +0.3521 | [-0.3348, +1.0574] | +1.000 |

Variance components: sigma2 mean=+0.5653 [+0.4889,+0.6525]; tau_class=+1.0873 [+0.1126,+4.9499]; tau_sport=+0.7579 [+0.1644,+2.7300]; tau_kbin=+0.3864 [+0.0958,+1.3431].

### Correlation-class random effects and gaps

| quantity | mean | 95% CrI | p(>0) | p two-sided |
|---|---:|---|---:|---:|
| RE cross_game | +0.0628 | [-1.0266, +1.2079] | +0.554 | 0.89 |
| RE cross_sport | +0.0755 | [-1.0051, +1.2332] | +0.566 | 0.87 |
| RE same_game | -0.1208 | [-1.2091, +1.0273] | +0.382 | 0.76 |
| gap same_game_minus_cross_game | -0.1836 | [-0.6262, +0.2523] | +0.211 | 0.42 |
| gap cross_sport_minus_cross_game | +0.0127 | [-0.3158, +0.3435] | +0.525 | 0.95 |
| gap same_game_minus_cross_sport | -0.1963 | [-0.6840, +0.2908] | +0.212 | 0.42 |

### Prior sensitivity (class gaps under different IG priors)

| prior | gap | mean | 95% CrI | p two-sided |
|---|---|---:|---|---:|
| IG05_05 | same_game_minus_cross_game | -0.1853 | [-0.6210, +0.2623] | 0.39 |
| IG05_05 | cross_sport_minus_cross_game | +0.0090 | [-0.3307, +0.3433] | 0.95 |
| IG1_1 | same_game_minus_cross_game | -0.1938 | [-0.6469, +0.2633] | 0.39 |
| IG1_1 | cross_sport_minus_cross_game | +0.0094 | [-0.3198, +0.3472] | 0.95 |
| IG2_1 | same_game_minus_cross_game | -0.1856 | [-0.6222, +0.2453] | 0.4 |
| IG2_1 | cross_sport_minus_cross_game | +0.0124 | [-0.3325, +0.3413] | 0.93 |

### Posterior predictive check (extended panel)

| stat | observed | rep mean | p(rep>=obs) | p two-sided |
|---|---:|---:|---:|---:|
| mean | +0.6334 | +0.6344 | +0.501 | 1 |
| sd | +0.9196 | +0.9362 | +0.626 | 0.75 |
| skew | +3.2584 | -0.1024 | +0.000 | 0.00e+00 |
| q10 | -0.0220 | -0.5599 | +0.000 | 0.00e+00 |
| q50 | +0.3961 | +0.6479 | +1.000 | 0.00e+00 |
| q90 | +1.6095 | +1.8118 | +0.992 | 0.016 |
| share_gt1 | +0.1873 | +0.3510 | +1.000 | 0.00e+00 |
| share_lt0 | +0.1398 | +0.2437 | +1.000 | 0.00e+00 |
| class cross_game (n=233) | +0.4793 | +0.4796 | +0.508 | 0.98 |
| class cross_sport (n=132) | +0.9226 | +0.9250 | +0.499 | 1 |
| class same_game (n=14) | +0.4718 | +0.4698 | +0.507 | 0.99 |

### Unpooled fixed-effects OLS comparison (date-cluster SE)

n=379, G=40 dates, R2=+0.268.

| term | beta | cluster SE | t | p |
|---|---:|---:|---:|---:|
| const | +0.3405 | +0.4731 | +0.720 | 0.48 |
| log_n_legs | +0.7829 | +0.1885 | +4.154 | 0.00017 |
| mean_leg_ask | -3.0538 | +0.9353 | -3.265 | 0.0023 |
| p_cross_sport | +0.5996 | +0.2940 | +2.040 | 0.048 |
| cls_cross_sport | +0.0674 | +0.1896 | +0.355 | 0.72 |
| cls_same_game | +0.2277 | +0.3114 | +0.731 | 0.47 |

### Class-gap validation: cluster bootstrap and permutation placebo

| method | gap | point | 95% interval | p |
|---|---|---:|---|---:|
| EB bootstrap date_cluster (G=40) | same_game_minus_cross_game | -0.0024 | [-0.6548, +0.1463] | 0.64 |
| EB bootstrap date_cluster (G=40) | cross_sport_minus_cross_game | +0.0006 | [-0.3048, +0.3301] | 0.98 |
| EB bootstrap game_cluster (G=144) | same_game_minus_cross_game | -0.0024 | [-0.7002, +0.1667] | 0.65 |
| EB bootstrap game_cluster (G=144) | cross_sport_minus_cross_game | +0.0006 | [-0.3490, +0.3399] | 0.99 |
| permutation within price x kbin strata (B=300) | same_game_minus_cross_game | -0.0024 | null p95 abs=+0.0853 | 0.66 |
| permutation within price x kbin strata (B=300) | cross_sport_minus_cross_game | +0.0006 | null p95 abs=+0.1280 | 0.94 |

## 4. Time-matched quote-log model (staleness included)

- Spec: `y_q ~ 1 + log_n_legs + mean_leg_ask + p_cross_sport + max_age_min + RE(class) + RE(sport) + RE(kbin)`; n=99, 11 ET dates, posterior draws=9000.

| term | mean | sd | 95% CrI | split Rhat |
|---|---:|---:|---|---:|
| intercept | +1.95166 | +1.07715 | [-0.05977, +3.99168] | +1.000 |
| log_n_legs | +0.18176 | +0.17541 | [-0.16785, +0.52063] | +1.000 |
| mean_leg_ask | -2.83404 | +0.84738 | [-4.52358, -1.17058] | +1.000 |
| p_cross_sport | +0.44703 | +0.38930 | [-0.30207, +1.21604] | +1.000 |
| max_age_min | -0.00162 | +0.00472 | [-0.01095, +0.00768] | +1.000 |

| quantity | mean | 95% CrI | p(>0) | p two-sided |
|---|---:|---|---:|---:|
| RE cross_game | -0.0721 | [-1.2401, +1.0553] | +0.436 | 0.87 |
| RE cross_sport | +0.0695 | [-1.0824, +1.2024] | +0.570 | 0.86 |
| RE same_game | +0.0101 | [-1.1820, +1.2017] | +0.503 | 0.99 |
| gap same_game_minus_cross_game | +0.0822 | [-0.6041, +0.7668] | +0.600 | 0.8 |
| gap cross_sport_minus_cross_game | +0.1416 | [-0.1761, +0.4452] | +0.823 | 0.35 |
| gap same_game_minus_cross_sport | -0.0594 | [-0.7130, +0.5971] | +0.427 | 0.85 |

PPC (time-matched): mean obs=+0.336 rep=+0.340 p2=0.99; sd obs=+0.444 rep=+0.483 p2=0.34; skew obs=+2.109 rep=-0.076 p2=0.00e+00; share_gt1 obs=+0.040 rep=+0.086 p2=0.076; share_lt0 obs=+0.253 rep=+0.240 p2=0.83

## 5. Chronological fixed split (train Dec 3-10, test Dec 11+)

- Extended panel: train fill ET 2026-12-03..2026-12-10; test fill ET >=2026-12-11..latest settled/fill date; train n=60 (5 dates, class {'cross_sport': 34, 'cross_game': 26}); test n=165 (10 dates, 2026-12-11..2026-12-26, class {'cross_game': 102, 'cross_sport': 60, 'same_game': 3}); anchor-game overlap dropped=0; leg-game overlap dropped=0.

| model | MAE | RMSE | R2 | corr |
|---|---:|---:|---:|---:|
| extended y_pred_model | +0.4704 | +0.6990 | +0.1712 | +0.534 |
| extended y_pred_base_ols | +0.4739 | +0.7248 | +0.1089 | +0.539 |
| extended y_pred_train_mean | +0.5158 | +0.7827 | -0.0393 | -0.000 |
| extended dMSE_model_vs_base | obs=+0.0367 | date CI [-0.0391, +0.1174] | p=0.37 | G=10 |
| extended dMAE_model_vs_base | obs=+0.0035 | date CI [-0.0689, +0.0778] | p=0.81 | G=10 |

- Time-matched fixed split: train n=54 (5 dates, mean y=+0.4576); test n=45 (6 dates, mean y=+0.1902, dates=['2026-12-12', '2026-12-16', '2026-12-17', '2026-12-25', '2026-12-26', '2026-12-27']).
  - y_pred_model: MAE=+0.3740, RMSE=+0.4609, R2=-2.6959, corr=+0.461.
  - y_pred_base_ols: MAE=+0.1837, RMSE=+0.2488, R2=-0.0768, corr=+0.511.
  - y_pred_train_mean: MAE=+0.3154, RMSE=+0.3591, R2=-1.2439, corr=+0.000.

## 6. Expanding ET-date walk-forward OOS (y target)

- n=335 over 33 ET dates (2026-11-03..2026-12-26), 120 games.

| model | MAE | RMSE | R2 | corr |
|---|---:|---:|---:|---:|
| model | +0.5679 | +0.8535 | +0.1691 | +0.448 |
| base_ols | +0.5633 | +0.8625 | +0.1515 | +0.417 |
| constant | +0.5822 | +0.9468 | -0.0224 | -0.082 |

| delta (positive = model better) | obs | date 95% CI | game 95% CI | p date |
|---|---:|---|---|---:|
| dMSE_model_vs_base | +0.0154 | [-0.0874, +0.0994] | [-0.0390, +0.0668] | 0.97 |
| dMAE_model_vs_base | -0.0045 | [-0.0631, +0.0163] | [-0.0250, +0.0268] | 0.28 |
| dMSE_model_vs_const | +0.1679 | [-0.2001, +0.4869] | [-0.0783, +0.2967] | 0.72 |
| dMAE_model_vs_const | +0.0144 | [-0.1508, +0.0503] | [-0.0649, +0.0657] | 0.38 |

## 7. WF outcome calibration and ROI gate cells

- Settled WF OOS rows: n=255 over 32 ET dates; hits=5 (rate=+0.020).
- Brier: model=+0.0158 vs ask product=+0.0195 (delta=-0.0037, date CI [-0.0301, +0.0035]); logloss: model=+0.0646 vs ask product=+0.0653 (delta=-0.0007, date CI [-0.0665, +0.0162]).
- B1_market_close available=False (book_game_snapshots_dec has only game h2h/spread/totals; combo prop close unavailable).
- Kalshi mid comparison (n=65, 8 dates): Brier model=+0.0024 vs mid=+0.0117 vs ask=+0.0130; logloss model=+0.0291 vs mid=+0.0386 vs ask=+0.0438.

| cell | n | dates | hits | ROI | date 95% CI | game 95% CI | placebo mean | p placebo |
|---|---:|---:|---:|---:|---|---|---:|---:|
| all_oos | 255 | 32 | 5 | -0.6656 | [-0.9367, -0.3348] | [-0.9232, -0.3881] | -0.6693 | 0.47 |
| class=cross_game | 127 | 28 | 3 | -0.6744 | [-1.0000, -0.2046] | [-1.0000, -0.2910] | -0.6155 | 0.62 |
| class=cross_sport | 116 | 18 | 1 | -0.7447 | [-1.0000, -0.2479] | [-1.0000, -0.2855] | -0.7717 | 0.43 |
| class=same_game | 12 | 6 | 1 | -0.4519 | [-1.0000, +0.2911] | [-1.0000, +0.2359] | -0.6559 | 0.34 |
| pres=same_player_present | 69 | 12 | 0 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] | -0.9222 | 1 |
| pres=same_game_only | 163 | 28 | 5 | -0.5555 | [-0.8962, -0.1562] | [-0.8974, -0.1877] | -0.6220 | 0.29 |
| pres=cross_sport_present | 19 | 5 | 0 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] | -0.8593 | 1 |
| n_legs=2-8 | 14 | 8 | 2 | -0.6209 | [-1.0000, -0.4010] | [-1.0000, -0.1345] | -0.6379 | 0.45 |
| n_legs=9-16 | 42 | 17 | 1 | -0.7114 | [-1.0000, -0.0749] | [-1.0000, -0.0765] | -0.6896 | 0.51 |
| n_legs=17-24 | 48 | 16 | 2 | -0.1599 | [-1.0000, +0.7665] | [-1.0000, +0.7210] | -0.1553 | 0.47 |
| n_legs=25-34 | 51 | 17 | 0 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] | -1.0000 | 1 |
| n_legs=35-48 | 50 | 18 | 0 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] | -1.0000 | 1 |
| n_legs=49+ | 50 | 17 | 0 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] | -1.0000 | 1 |
| yhat_le0 | 22 | 13 | 3 | -0.6105 | [-1.0000, -0.2855] | [-1.0000, -0.1701] | -0.6138 | 0.48 |
| yhat_gt0 | 233 | 30 | 2 | -0.7242 | [-1.0000, -0.1740] | [-1.0000, -0.3496] | -0.7197 | 0.43 |
| yhat_bottom_quartile | 64 | 23 | 5 | -0.5063 | [-0.8910, -0.0039] | [-0.8794, -0.1191] | -0.5717 | 0.36 |
| logit_edge_gt0 | 5 | 4 | 2 | -0.2019 | [-1.0000, +0.5113] | [-1.0000, +0.5157] | -0.6241 | 0.11 |
| logit_top_quartile | 64 | 24 | 2 | -0.4991 | [-1.0000, -0.2991] | [-1.0000, +0.0594] | -0.7035 | 0.24 |
| staleness_le10 | 23 | 6 | 0 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] | -1.0000 | 1 |
| staleness_le30 | 64 | 8 | 0 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] | -0.7794 | 1 |

**Gate rule:** OOS fee-adjusted ROI>0; game & ET-date clustered 95% CI lower>0; n>=50; >=15 ET dates; BH q<=0.05 and Holm<=0.05; model beats B1_market_close and Kalshi mid on Brier/logloss. Cells tested=20; any pass=False; B1 market close available=False.

Gate failures: all_oos(roi_gt_0,date_ci_lo_gt_0,game_ci_lo_gt_0,bh_q_le_05,holm_le_05,beats_b1_close); class=cross_game(roi_gt_0,date_ci_lo_gt_0,game_ci_lo_gt_0,bh_q_le_05,holm_le_05,beats_b1_close,beats_kalshi_mid_brier_logloss); class=cross_sport(roi_gt_0,date_ci_lo_gt_0,game_ci_lo_gt_0,bh_q_le_05,holm_le_05,beats_b1_close,beats_kalshi_mid_brier_logloss); class=same_game(n_ge_50,dates_ge_15,roi_gt_0,date_ci_lo_gt_0,game_ci_lo_gt_0,bh_q_le_05,holm_le_05,beats_b1_close,beats_kalshi_mid_brier_logloss); pres=same_player_present(dates_ge_15,roi_gt_0,date_ci_lo_gt_0,game_ci_lo_gt_0,bh_q_le_05,holm_le_05,beats_b1_close,beats_kalshi_mid_brier_logloss); pres=same_game_only(roi_gt_0,date_ci_lo_gt_0,game_ci_lo_gt_0,bh_q_le_05,holm_le_05,beats_b1_close,beats_kalshi_mid_brier_logloss); pres=cross_sport_present(n_ge_50,dates_ge_15,roi_gt_0,date_ci_lo_gt_0,game_ci_lo_gt_0,bh_q_le_05,holm_le_05,beats_b1_close,beats_kalshi_mid_brier_logloss); n_legs=2-8(n_ge_50,dates_ge_15,roi_gt_0,date_ci_lo_gt_0,game_ci_lo_gt_0,bh_q_le_05,holm_le_05,beats_b1_close,beats_kalshi_mid_brier_logloss); n_legs=9-16(n_ge_50,roi_gt_0,date_ci_lo_gt_0,game_ci_lo_gt_0,bh_q_le_05,holm_le_05,beats_b1_close,beats_kalshi_mid_brier_logloss); n_legs=17-24(n_ge_50,roi_gt_0,date_ci_lo_gt_0,game_ci_lo_gt_0,bh_q_le_05,holm_le_05,beats_b1_close,beats_kalshi_mid_brier_logloss); n_legs=25-34(roi_gt_0,date_ci_lo_gt_0,game_ci_lo_gt_0,bh_q_le_05,holm_le_05,beats_b1_close,beats_kalshi_mid_brier_logloss); n_legs=35-48(roi_gt_0,date_ci_lo_gt_0,game_ci_lo_gt_0,bh_q_le_05,holm_le_05,beats_b1_close,beats_kalshi_mid_brier_logloss) ...

## 8. Feature discovery (new local box/game/leg-ask variables, strict WF OOS + BH/Holm)

Base covariates: ['log_n_legs', 'mean_leg_ask', 'p_cross_sport'].

| feature | desc | coverage n | corr y | corr base resid | WF n / dates | base RMSE | feat RMSE | p dMSE | p dMAE | BH dMSE | Holm dMSE | passes all |
|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---|
| f_games_team_form_dev | games tables: prior-5 team total-points deviation from season mean (leg games) | 327 | +0.216 | +0.192 | 296 / 27 | +0.9144 | +0.9224 | 0.89 | 0.86 | 1 | 1 | False |
| f_games_rest_disparity | games tables: abs rest-days difference between opposing teams (leg games) | 327 | -0.022 | +0.005 | 296 / 27 | +0.9144 | +1.0588 | 0.96 | 0.94 | 1 | 1 | False |
| f_games_absmargin5 | games tables: prior-5 mean absolute margin (leg games) | 327 | -0.163 | -0.106 | 296 / 27 | +0.9144 | +0.9181 | 0.89 | 0.73 | 1 | 1 | False |
| f_box_top_share | box scores: prior-5 team top-scorer points share (NBA/NHL leg games) | 301 | +0.171 | +0.129 | 264 / 21 | +0.8424 | +0.8652 | 0.7 | 0.58 | 1 | 1 | False |
| f_leg_longshot_share | leg asks: share of combo legs with real side_ask <= 0.20 | 379 | -0.050 | -0.066 | 345 / 34 | +0.8563 | +0.8576 | 0.96 | 0.82 | 1 | 1 | False |

Note: strict expanding-ET-date WF OOS; Nov 28-29 excluded; BH/Holm global ledger; no feature claimed unless passes all gates

## 9. Multiplicity ledger (BH and Holm across every cell tested)

- Global tests=69; p<=0.05: 0; BH q<=0.05: 0; Holm<=0.05: 0; families={'hier_bayes_class_gap': 5, 'fixed_ols_class': 2, 'class_gap_bootstrap_date_cluster': 2, 'class_gap_bootstrap_game_cluster': 2, 'class_gap_perm_placebo': 2, 'hier_bayes_staleness': 1, 'fixed_split': 1, 'wf_oos': 2, 'wf_outcome_calib': 2, 'gate_cell_roi': 20, 'gate_cell_placebo': 20, 'feature_wf': 10}.

| family | id | p | BH q | Holm q | note |
|---|---|---:|---:|---:|---|
| gate_cell_placebo | logit_edge_gt0 | 0.11 | 1 | 1 | price/n_legs-matched donor placebo |
| wf_outcome_calib | brier_delta_model_minus_ask | 0.2 | 1 | 1 | WF OOS settled rows |
| gate_cell_placebo | logit_top_quartile | 0.24 | 1 | 1 | price/n_legs-matched donor placebo |
| wf_oos | dMAE_model_vs_base | 0.28 | 1 | 1 | expanding ET-date WF, extended panel |
| gate_cell_placebo | pres=same_game_only | 0.29 | 1 | 1 | price/n_legs-matched donor placebo |
| gate_cell_placebo | class=same_game | 0.34 | 1 | 1 | price/n_legs-matched donor placebo |
| hier_bayes_class_gap | timematched_cross_sport_minus_cross_game | 0.35 | 1 | 1 | time-matched quote-log panel, staleness included |
| gate_cell_placebo | yhat_bottom_quartile | 0.36 | 1 | 1 | price/n_legs-matched donor placebo |
| fixed_split | dMSE_model_vs_base | 0.37 | 1 | 1 | Dec-2026 fixed test window (9 dates < 15) |
| wf_outcome_calib | logloss_delta_model_minus_ask | 0.39 | 1 | 1 | WF OOS settled rows |
| hier_bayes_class_gap | main_same_game_minus_cross_game | 0.42 | 1 | 1 | posterior two-sided; extended real-ask panel |
| hier_bayes_class_gap | main_same_game_minus_cross_sport | 0.42 | 1 | 1 | posterior two-sided; extended real-ask panel |
| gate_cell_placebo | yhat_gt0 | 0.43 | 1 | 1 | price/n_legs-matched donor placebo |
| gate_cell_placebo | class=cross_sport | 0.43 | 1 | 1 | price/n_legs-matched donor placebo |
| gate_cell_placebo | n_legs=2-8 | 0.45 | 1 | 1 | price/n_legs-matched donor placebo |

## 10. Verdict, next branches, artifacts

- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).
- **Why:** partial pooling shrinks the small same_game class (n=14) toward the overall mean; prior sensitivity reported
- **Next branches:**
  1. Collect more same-game / same-player primary RFQ fills (same_game n=14) over >=15 ET dates with tight pre-fill quotes so class random effects are not prior-driven.
  1. Build a multi-month / cross-venue time-matched real-ask panel with exact quote timestamps for all fills and re-run the hierarchical model fixed-split test with >=15 ET dates; also add game B1 close prices for combo legs if available.

Artifacts: `fbq882_corr_hier_bayes_rfq_haircut_pooled_correlation_class.json` (metrics), `fbq882_corr_hier_bayes_rfq_haircut_pooled_correlation_class.py` (script); preds_csv_kept=False; runtime=951.7s; seed=882.

