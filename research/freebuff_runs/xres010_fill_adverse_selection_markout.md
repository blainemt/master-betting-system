# XRES-010: Adverse-selection markout of Kalshi fills by time-to-fill and news proximity

**Study ID:** XRES-010  
**Mode:** Research only; read-only inputs; no live orders; no database writes; no git commit/push.  
**Pass/Fail outcome:** **NO EDGE**

## Executive summary

- Primary full-season walk-forward OOS panel: n = 7064 paired player-prop snapshots (2024-25, 2025-26, 2026-27 YTD).
- Secondary forward fill panel: n = 137 filled combo orders (Dec 1-17 2026), 143 individual fills; 97 settled, 1 win.
- Close markout on fills with >=50% leg coverage: n = 118, mean -0.968 cents per leg (game-clustered 95% CI [-1.264, -0.756] cents); leg-mean log-odds markout -0.0835.
- +5m / +30m markout (ladder cache, Dec1-8 fills): n = 54 (>=50% leg coverage), means -0.829c / -1.014c.
- Injury event between fill and tip (player or teammate, union of news/ESPN/official/DK/guardian archive): 86/137 fills (45 player, 80 teammate).
- No rule passed the deployable gate on both the primary full-season walk-forward evidence and the forward fill check (game-clustered difference CIs include 0 or the point estimate does not improve).

## Data and method

### Primary full-season walk-forward window (required primary)

The fill log starts Nov 2026 by design, so the primary window is a multi-season walk-forward historical proxy built from full-season consensus snapshot history (`research/freebuff_runs/fbq137_book_time_to_tip_calibration_consensus_export.csv`) and cross-checked with `research/freebuff_runs/fs_nba_base.parquet` and `research/freebuff_runs/fs_parlay_legs.parquet`.

- Early snapshot: mtt >= 360 min (median ~364 min); late snapshot: median mtt ~9.4 min (close proxy).
- Markout proxy = late consensus probability minus early consensus probability, in probability points (pp), and log-odds; entry price proxy = implied probability `p_impl`.
- News proxy: NBA opening-to-closing line moves from `fs_nba_base.parquet` (`has_move`, `move`). No historical injury-report timestamps exist before Dec 2026, so actual pre-news timestamps cannot be used.
- Folds (strict chronological, no season overlap):

| Fold | Train seasons | Test season | n train paired | n test paired | Train max date | Test min date | Late-take T | Note |
|---|---|---|---:|---:|---|---|---:|---|
| 1 | 2023-24 | 2024-25 | 0 | 1068 | 2024-04-18 | 2025-01-01 | 60 | No early-bucket rows exist in 2023-24 training; pre-registered T=60 used. |
| 2 | 2023-24, 2024-25 | 2025-26 | 1068 | 5248 | 2025-04-17 | 2025-09-04 | 15 | T selected on train paired rows by late-entry post-fee ROI. |
| 3 | 2023-24, 2024-25, 2025-26 | 2026-27 | 6316 | 748 | 2026-04-16 | 2026-10-07 | 15 | T selected on train paired rows by late-entry post-fee ROI; 2026-27 YTD test. |

### Secondary forward execution window (Dec 1-17 2026 fills)

- Fill universe: all 137 orders in `data/real_kalshi_combos.jsonl` that have a non-empty `fills` list (143 individual fills), all taker YES buys of MVE combo tickers.
- Close markout: per leg, `close_prob` from `research/line_movement/clv/clv_ledger.csv` minus leg entry ask, ×100 cents; aggregated as leg-mean cents and sum/mean log-odds per fill.
- +5m/+30m markout: nearest snapshot within ±15 min / ±20 min of fill_time+offset from the Kalshi ladder cache (cache ends Dec 8 2026).
- Time-to-tip: `rfq_fills.time_to_tip_min` else parsed leg tip timestamps; time-to-fill: `rfq_fills.quote_age_s` else row quote age fields.
- Injury event between: status-change events from `research/line_movement/kalshi_lag/cache/news_event.parquet`, `injury_espn_events.csv`, `injury_official_events.csv`, `injury_dk_news_events.csv`, plus status changes derived from the guardian archive snapshots listed in `data/_guardian_injury_archive/index.csv`; matched by normalized player name and team (NBA/NHL team aliases; team-level legs use both teams).
- Concentration: HHI of legs per game and max game share; realized outcome from `slq012_fill_level.csv` (`settled_outcome`, `realized_roi_per_stake`) and `rfq_fills.csv` (`won`).
- Held-out forward split for the rule check: dates >= 2026-12-08 (76 fills; 57 with >=50% close coverage); Dec 1-4 used only for descriptive/early sanity.

## Primary full-season walk-forward results

### Baseline by test season (early snapshot -> late snapshot)

| Season | Sports | n | Mean markout (pp) | Median (pp) | Game-cluster 95% CI | Date-cluster 95% CI | Mean early mtt | Mean late mtt |
|---|---|---:|---:|---:|---|---|---:|---:|
| 2024-25 | NBA:681, NHL:333, NFL:54 | 1068 | 0.090 | 0.000 | [-0.111, 0.288] | [-0.101, 0.282] | 407.3 | 10.1 |
| 2025-26 | NFL:3527, NBA:1140, NHL:581 | 5248 | 0.082 | 0.000 | [-0.005, 0.171] | [-0.010, 0.184] | 729.0 | 10.8 |
| 2026-27 | NHL:748 | 748 | -0.244 | -0.024 | [-0.385, -0.109] | [-0.382, -0.092] | 366.3 | 9.4 |

### Primary variants (OOS test rows across all test seasons)

| Variant | Entry | n | Markout (pp) | Paired early markout (pp) | Improvement vs early (pp) | Game-cluster 95% CI | Date-cluster 95% CI | frozen_eval ROI post fee | frozen_eval avg CLV |
|---|---|---:|---:|---:|---:|---|---|---:|---:|
| primary_baseline_early | early consensus snapshot (mtt ~364+ min) | 7064 | 0.049 | n/a | n/a | n/a | n/a | -0.133 | 0.0002 |
| primary_late_take_T15 | late consensus snapshot (mtt < 15 min) | 6784 | 0.000 | 0.067 | -0.067 | [-0.137, 0.006] | [-0.152, 0.014] | -0.133 | 0.0000 |
| primary_late_take_T30 | late consensus snapshot (mtt < 30 min) | 7064 | 0.000 | 0.049 | -0.049 | [-0.122, 0.021] | [-0.134, 0.032] | -0.135 | 0.0000 |
| primary_late_take_T60 | late consensus snapshot (mtt < 60 min) | 7064 | 0.000 | 0.049 | -0.049 | [-0.122, 0.021] | [-0.134, 0.032] | -0.135 | 0.0000 |
| primary_late_take_T120 | late consensus snapshot (mtt < 120 min) | 7064 | 0.000 | 0.049 | -0.049 | [-0.122, 0.021] | [-0.134, 0.032] | -0.135 | 0.0000 |
| primary_late_take_wf | walk-forward-selected T per test season | 6847 | 0.000 | 0.067 | -0.067 | [-0.142, 0.004] | [-0.151, 0.013] | -0.135 | 0.0000 |
| primary_cancel_news_move_proxy | early consensus snapshot, excluding NBA adverse closing line-move proxy | 6966 | 0.000 | n/a | -0.048 | [-0.148, 0.053] | [-0.166, 0.057] | -0.136 | -0.0003 |

### Historical news-proxy direction check (full-season parquets)

NBA opening-to-closing line-move groups merged from `fs_nba_base.parquet` into the paired early-late NBA panel:

| Season | Move group | n | Mean markout (pp) |
|---|---|---:|---:|
| 2024-25 | adverse_up | 28 | 1.566 |
| 2024-25 | favorable_down | 57 | -0.956 |
| 2024-25 | other_move | 552 | 0.136 |
| 2024-25 | no_move_or_unmatched | 44 | 0.350 |
| 2025-26 | adverse_up | 70 | 4.260 |
| 2025-26 | favorable_down | 112 | -1.381 |
| 2025-26 | other_move | 899 | -0.084 |
| 2025-26 | no_move_or_unmatched | 59 | -0.133 |

Full-season `fs_parlay_legs.parquet` NBA main-line YES legs joined to `fs_nba_base.parquet` line moves (ask-based post-fee ROI):

| Season | Group | n | Hit rate | Mean ask | ROI post fee |
|---|---|---:|---:|---:|---:|
| 2023-24 | all | 24712 | 0.476 | 0.530 | -0.137 |
| 2023-24 | no_move_or_unmatched | 24712 | 0.476 | 0.530 | -0.137 |
| 2024-25 | all | 25256 | 0.477 | 0.526 | -0.129 |
| 2024-25 | adverse_up | 80 | 0.438 | 0.510 | -0.188 |
| 2024-25 | favorable_down | 104 | 0.490 | 0.554 | -0.145 |
| 2024-25 | no_move_or_unmatched | 24457 | 0.477 | 0.526 | -0.129 |
| 2025-26 | all | 23975 | 0.477 | 0.527 | -0.130 |
| 2025-26 | adverse_up | 159 | 0.560 | 0.516 | 0.053 |
| 2025-26 | favorable_down | 238 | 0.517 | 0.551 | -0.104 |
| 2025-26 | no_move_or_unmatched | 22562 | 0.477 | 0.527 | -0.130 |

The line-move groups do not show a stable adverse-selection direction across seasons: in the paired panel the adverse_up group has positive early-to-late markout in both 2024-25 and 2025-26, and the full-season ask-based ROI is not consistently worse in the adverse_up group across seasons. The paired early-late markout is also not stably negative across all seasons/sports. The line-move cancel variant uses an ex-post move classification and is a direction check only, not a deployable rule.

## Secondary forward fill results (Dec 1-17 2026)

### Coverage and markout

| Metric | n | Mean / value |
|---|---:|---:|
| Close markout, any leg coverage (cents) | 118 | -0.968 |
| Close markout, >=50% leg coverage (cents) | 118 | -0.968 |
| Close markout, >=80% leg coverage (cents) | 98 | -0.921 |
| +5m markout, >=50% coverage (cents) | 54 | -0.829 |
| +30m markout, >=50% coverage (cents) | 54 | -1.014 |
| Time-to-fill available | 109 | mean seconds 20.998 |
| Time-to-tip available | 119 | mean minutes 96.8 |
| Settled fills | 97 | wins 1 |

### Markout by time-to-tip bucket (>=50% close coverage)

| Time-to-tip | n (all) | n (cov50) | Mean close markout (cents) | Game-cluster 95% CI | Date-cluster 95% CI | Mean time-to-fill (s) | Injury-event share |
|---|---:|---:|---:|---|---|---:|---:|
| <15m | 33 | 33 | -1.115 | [-1.929, -0.404] | [-2.083, -0.466] | 12.1 | 0.758 |
| 15-30m | 23 | 23 | -1.139 | [-1.781, -0.725] | [-1.914, -0.685] | 19.2 | 0.739 |
| 30-60m | 18 | 18 | -0.692 | [-0.879, -0.488] | [-0.905, -0.513] | 40.8 | 0.722 |
| 60-120m | 8 | 8 | -0.909 | [-1.005, -0.847] | [-0.934, -0.825] | 19.5 | 0.375 |
| 120-240m | 10 | 9 | -0.944 | [-1.608, -0.528] | [-2.323, -0.618] | 23.2 | 0.600 |
| >240m | 27 | 27 | -0.854 | [-1.069, -0.732] | [-0.933, -0.700] | 17.1 | 0.815 |

Injury event between fill and tip: 86 fills with event, mean markout -1.092c vs -0.636c without event (difference -0.456c; game-cluster 95% CI for event-mean [-1.492, -0.807]).

### Regression: close markout (cents, leg mean) on time-to-tip, injury event, concentration

Cluster-robust OLS (normal/t approx. with G-1 df):

**model_A_markout_cents** (close markout cents (leg mean); n=118, game clusters=46; R2=0.116)

| Term | Coef (game-cluster SE) | Game-cluster 95% CI | p (game) | Coef (date-cluster SE) | Date-cluster 95% CI | p (date) |
|---|---:|---|---:|---:|---|---:|
| intercept | -0.1472 (0.2124) | [-0.5749, 0.2806] | 0.4920 | -0.1472 (0.2711) | [-0.7511, 0.4568] | 0.5991 |
| ttt_<15m | -0.2158 (0.4454) | [-1.1128, 0.6813] | 0.6304 | -0.2158 (0.4686) | [-1.2599, 0.8284] | 0.6551 |
| ttt_15-30m | -0.2442 (0.2156) | [-0.6783, 0.1900] | 0.2633 | -0.2442 (0.2124) | [-0.7175, 0.2291] | 0.2771 |
| ttt_30-60m | -0.0008 (0.1265) | [-0.2555, 0.2539] | 0.9950 | -0.0008 (0.1392) | [-0.3110, 0.3094] | 0.9955 |
| ttt_60-120m | -0.1400 (0.1986) | [-0.5401, 0.2600] | 0.4844 | -0.1400 (0.2428) | [-0.6811, 0.4010] | 0.5769 |
| ttt_120-240m | -0.1516 (0.2621) | [-0.6796, 0.3764] | 0.5659 | -0.1516 (0.3208) | [-0.8665, 0.5632] | 0.6467 |
| injury_event_between | -0.4858 (0.1876) | [-0.8636, -0.1080] | 0.0129 | -0.4858 (0.2084) | [-0.9502, -0.0214] | 0.0420 |
| hhi_game | -2.4858 (1.3883) | [-5.2820, 0.3104] | 0.0801 | -2.4858 (1.4500) | [-5.7166, 0.7450] | 0.1172 |

**model_B_markout_cents_with_ttf** (close markout cents (leg mean); n=91, game clusters=42; R2=0.089)

| Term | Coef (game-cluster SE) | Game-cluster 95% CI | p (game) | Coef (date-cluster SE) | Date-cluster 95% CI | p (date) |
|---|---:|---|---:|---:|---|---:|
| intercept | -1.1447 (0.3515) | [-1.8546, -0.4348] | 0.0023 | -1.1447 (0.4992) | [-2.2959, 0.0066] | 0.0510 |
| ttt_<15m | 0.0006 (0.4297) | [-0.8672, 0.8683] | 0.9989 | 0.0006 (0.3894) | [-0.8974, 0.8986] | 0.9989 |
| ttt_15-30m | 0.0876 (0.2002) | [-0.3168, 0.4919] | 0.6641 | 0.0876 (0.1756) | [-0.3175, 0.4926] | 0.6315 |
| ttt_30-60m | 0.1243 (0.1864) | [-0.2522, 0.5008] | 0.5085 | 0.1243 (0.1241) | [-0.1618, 0.4105] | 0.3457 |
| ttt_60-120m | -0.0393 (0.2018) | [-0.4468, 0.3683] | 0.8467 | -0.0393 (0.1942) | [-0.4870, 0.4085] | 0.8448 |
| ttt_120-240m | 0.2774 (0.1577) | [-0.0411, 0.5958] | 0.0860 | 0.2774 (0.1028) | [0.0404, 0.5144] | 0.0271 |
| injury_event_between | -0.4696 (0.1846) | [-0.8424, -0.0967] | 0.0148 | -0.4696 (0.1934) | [-0.9155, -0.0237] | 0.0413 |
| hhi_game | -0.9080 (1.5314) | [-4.0007, 2.1847] | 0.5565 | -0.9080 (1.1064) | [-3.4593, 1.6433] | 0.4356 |
| log1p_time_to_fill_s | 0.2120 (0.1214) | [-0.0332, 0.4573] | 0.0883 | 0.2120 (0.1712) | [-0.1828, 0.6069] | 0.2507 |

**model_C_markout_logodds_sum_with_ttf** (close markout log-odds (sum over covered legs); n=91, game clusters=42; R2=0.055)

| Term | Coef (game-cluster SE) | Game-cluster 95% CI | p (game) | Coef (date-cluster SE) | Date-cluster 95% CI | p (date) |
|---|---:|---|---:|---:|---|---:|
| intercept | -1.1577 (0.7988) | [-2.7709, 0.4555] | 0.1548 | -1.1577 (0.5032) | [-2.3180, 0.0026] | 0.0504 |
| ttt_<15m | -1.2024 (0.6912) | [-2.5984, 0.1935] | 0.0894 | -1.2024 (0.4229) | [-2.1777, -0.2272] | 0.0217 |
| ttt_15-30m | -0.8240 (0.5009) | [-1.8356, 0.1875] | 0.1076 | -0.8240 (0.3928) | [-1.7299, 0.0818] | 0.0692 |
| ttt_30-60m | -1.1236 (0.5601) | [-2.2548, 0.0075] | 0.0515 | -1.1236 (0.3802) | [-2.0004, -0.2468] | 0.0183 |
| ttt_60-120m | -0.6172 (0.5637) | [-1.7557, 0.5212] | 0.2799 | -0.6172 (0.5003) | [-1.7710, 0.5365] | 0.2523 |
| ttt_120-240m | -0.4829 (0.4607) | [-1.4133, 0.4475] | 0.3007 | -0.4829 (0.2013) | [-0.9470, -0.0188] | 0.0432 |
| injury_event_between | 0.5074 (0.3934) | [-0.2871, 1.3019] | 0.2044 | 0.5074 (0.4244) | [-0.4713, 1.4861] | 0.2661 |
| hhi_game | 1.5773 (2.5219) | [-3.5159, 6.6704] | 0.5352 | 1.5773 (2.3550) | [-3.8534, 7.0080] | 0.5219 |
| log1p_time_to_fill_s | -0.2155 (0.3102) | [-0.8420, 0.4109] | 0.4911 | -0.2155 (0.1842) | [-0.6403, 0.2092] | 0.2756 |

### Policy simulation on forward fills (historical only; no orders)

**Held-out test fills (date >= 2026-12-08)**

| Rule | n scope | n kept | n kept cov50 | Kept markout (c) | Markout diff vs all (c) | Game-cluster 95% CI diff | Date-cluster 95% CI diff | Kept realized ROI | ROI diff vs all | n settled kept |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|
| baseline | 76 | 76 | 57 | -0.624 | 0.000 | [-0.191, 0.195] | [-0.244, 0.245] | -1.000 | 0.000 | 36 |
| late_take_T15 | 76 | 17 | 17 | -0.454 | 0.170 | [-0.073, 0.436] | [-0.115, 0.453] | -1.000 | 0.000 | 12 |
| late_take_T30 | 76 | 26 | 26 | -0.493 | 0.131 | [-0.082, 0.301] | [-0.109, 0.333] | -1.000 | 0.000 | 19 |
| late_take_T60 | 76 | 36 | 36 | -0.504 | 0.120 | [-0.070, 0.277] | [-0.101, 0.315] | -1.000 | 0.000 | 28 |
| late_take_T120 | 76 | 38 | 38 | -0.523 | 0.101 | [-0.091, 0.250] | [-0.126, 0.296] | -1.000 | 0.000 | 30 |
| cancel_injury_event | 76 | 39 | 20 | -0.570 | 0.054 | [-0.131, 0.189] | [-0.260, 0.212] | -1.000 | 0.000 | 23 |
| cancel_window_15 | 76 | 39 | 21 | -0.811 | -0.187 | [-0.347, -0.001] | [-0.382, 0.056] | -1.000 | 0.000 | 9 |
| cancel_window_30 | 76 | 29 | 11 | -0.827 | -0.203 | [-0.403, -0.013] | [-0.401, 0.065] | -1.000 | 0.000 | 6 |
| cancel_window_60 | 76 | 19 | 1 | -0.611 | 0.013 | [-0.136, 0.133] | [-0.175, 0.157] | -1.000 | 0.000 | 5 |

**All fills (Dec 1-17)**

| Rule | n scope | n kept | n kept cov50 | Kept markout (c) | Markout diff vs all (c) | Game-cluster 95% CI diff | Date-cluster 95% CI diff | Kept realized ROI | ROI diff vs all | n settled kept |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|
| baseline | 137 | 137 | 118 | -0.968 | 0.000 | [-0.371, 0.366] | [-0.446, 0.462] | -0.981 | 0.000 | 97 |
| late_take_T15 | 137 | 33 | 33 | -1.115 | -0.147 | [-0.961, 0.616] | [-1.143, 0.592] | -1.000 | -0.019 | 28 |
| late_take_T30 | 137 | 56 | 56 | -1.125 | -0.157 | [-0.757, 0.367] | [-0.801, 0.438] | -0.962 | 0.019 | 49 |
| late_take_T60 | 137 | 74 | 74 | -1.019 | -0.051 | [-0.538, 0.423] | [-0.586, 0.490] | -0.972 | 0.009 | 66 |
| late_take_T120 | 137 | 82 | 82 | -1.009 | -0.040 | [-0.492, 0.388] | [-0.524, 0.477] | -0.975 | 0.006 | 74 |
| cancel_injury_event | 137 | 51 | 32 | -0.636 | 0.332 | [0.082, 0.631] | [-0.011, 0.692] | -1.000 | -0.019 | 35 |
| cancel_window_15 | 137 | 100 | 82 | -1.167 | -0.199 | [-0.677, 0.202] | [-0.949, 0.279] | -0.973 | 0.007 | 70 |
| cancel_window_30 | 137 | 90 | 72 | -1.219 | -0.251 | [-0.708, 0.166] | [-1.129, 0.239] | -0.972 | 0.009 | 67 |
| cancel_window_60 | 137 | 80 | 62 | -1.279 | -0.311 | [-0.864, 0.140] | [-1.506, 0.189] | -0.972 | 0.009 | 66 |

Realized ROI on the forward fills is dominated by longshot combo settlement: only 1 win among 97 settled fill orders; flat-$1 post-fee ROI is near -1 for almost every order when it loses. Policy differences are small relative to that variance.

## frozen_evaluator.py outputs (all variants)

| Variant | n | Hit rate | ROI post fee | Avg CLV | p (ROI<=0) | Holm p | BH p | Eval JSON |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| primary_baseline_early | 7064 | 0.477 | -0.133 | 0.0002 | 1.000 | 1.0000 | 1.0000 | research/freebuff_runs/xres010_work/xres010_eval_primary_baseline_early.json |
| primary_late_take_T15 | 6784 | 0.479 | -0.133 | 0.0000 | 1.000 | 1.0000 | 1.0000 | research/freebuff_runs/xres010_work/xres010_eval_primary_late_take_T15.json |
| primary_late_take_T30 | 7064 | 0.477 | -0.135 | 0.0000 | 1.000 | 1.0000 | 1.0000 | research/freebuff_runs/xres010_work/xres010_eval_primary_late_take_T30.json |
| primary_late_take_T60 | 7064 | 0.477 | -0.135 | 0.0000 | 1.000 | 1.0000 | 1.0000 | research/freebuff_runs/xres010_work/xres010_eval_primary_late_take_T60.json |
| primary_late_take_T120 | 7064 | 0.477 | -0.135 | 0.0000 | 1.000 | 1.0000 | 1.0000 | research/freebuff_runs/xres010_work/xres010_eval_primary_late_take_T120.json |
| primary_late_take_wf | 6847 | 0.478 | -0.135 | 0.0000 | 1.000 | 1.0000 | 1.0000 | research/freebuff_runs/xres010_work/xres010_eval_primary_late_take_wf.json |
| primary_cancel_news_move_proxy | 6966 | 0.477 | -0.136 | -0.0003 | 1.000 | 1.0000 | 1.0000 | research/freebuff_runs/xres010_work/xres010_eval_primary_cancel_news_move_proxy.json |
| forward_fills_baseline | 36 | 0.000 | -1.000 | -0.0040 | 1.000 | 1.0000 | 1.0000 | research/freebuff_runs/xres010_work/xres010_eval_forward_fills_baseline.json |
| forward_fills_late_take_T60 | 28 | 0.000 | -1.000 | -0.0043 | 1.000 | 1.0000 | 1.0000 | research/freebuff_runs/xres010_work/xres010_eval_forward_fills_late_take_T60.json |
| forward_fills_late_take_T30 | 19 | 0.000 | -1.000 | -0.0056 | 1.000 | 1.0000 | 1.0000 | research/freebuff_runs/xres010_work/xres010_eval_forward_fills_late_take_T30.json |
| forward_fills_cancel_injury_event | 23 | 0.000 | -1.000 | -0.0055 | 1.000 | 1.0000 | 1.0000 | research/freebuff_runs/xres010_work/xres010_eval_forward_fills_cancel_injury_event.json |
| forward_fills_cancel_window_30 | 6 | 0.000 | -1.000 | -0.0052 | 1.000 | 1.0000 | 1.0000 | research/freebuff_runs/xres010_work/xres010_eval_forward_fills_cancel_window_30.json |
| forward_ncaab_baseline | 16537 | 0.766 | -0.030 | n/a | 1.000 | 1.0000 | 1.0000 | research/freebuff_runs/xres010_work/xres010_eval_forward_ncaab_baseline.json |
| forward_ncaab_late_take_T60 | 13984 | 0.765 | -0.031 | n/a | 1.000 | 1.0000 | 1.0000 | research/freebuff_runs/xres010_work/xres010_eval_forward_ncaab_late_take_T60.json |

Multiplicity: 14 variants; Holm step-down and BH step-up applied to frozen_evaluator one-sided ROC p-values.

### blind_recompute.py on headline (`primary_baseline_early`)

- Command result: returncode 0; result: PROMOTE_OK; n_recomputed: 7064; split: CLEAN.
- Artifact: research/freebuff_runs/xres010_work/xres010_blind_recompute_headline.json

## Pass/Fail gate and interpretation

- Deployable rule hits on held-out forward fills (n>=50, game-clustered 95% CI of markout improvement > 0): none.
- Primary full-season walk-forward rule hits (game-clustered improvement CI excluding 0): none.
- Therefore the XRES-010 pass/fail outcome is **NO EDGE**. No live orders are proposed or placed.

## Reproduction and artifacts

- Script: `research/freebuff_runs/xres010_fill_adverse_selection_markout.py`
- Metrics JSON: `research/freebuff_runs/xres010_fill_adverse_selection_markout.json`
- Report: `research/freebuff_runs/xres010_fill_adverse_selection_markout.md`
- Headline OOS predictions CSV: `research/freebuff_runs/xres010_fill_adverse_selection_markout_preds.csv`
- Compact frozen_evaluator JSON outputs: directory `research/freebuff_runs/xres010_work/`
- Experiment log: `research/freebuff_runs/experiment_log.jsonl`
- Inputs are read-only; only derived parquet/csv/json exports and read-only snapshots were used.

## Limitations

- Fill logs start Nov 2026 by design; Dec 1-17 2026 fill analysis is a secondary forward execution check, not the primary full-season gate.
- Historical injury-report timestamps do not exist before Dec 2026; the primary historical panel uses early->late consensus probability moves and NBA opening->closing line moves as news proxies, not actual injury timestamps.
- The closed line-move NBA cancel proxy uses an ex-post move classification and is a direction-check only, not a deployable ex-ante rule.
- Fills are longshot multi-leg combos: only 1 win among 97 settled fill orders, so realized ROI is dominated by longshot settlement and has very wide uncertainty.
- Close markout uses leg-level close probabilities from clv_ledger; 118/137 filled orders have >=50% leg coverage; +5m/+30m ladder snapshots cover early-December fills only (ladder cache ends Dec 8 2026).
- Time-to-fill is available for 109/137 fills; date clusters are few (11 dates), so date-clustered CIs are wide.
- No live orders, no database writes, no git commits/pushes were performed.
