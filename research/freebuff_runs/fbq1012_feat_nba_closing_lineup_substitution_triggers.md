# FBQ-1012: NBA coach substitution triggers and closing-lineup trust

Generated: 2026-12-31T06:50:07.962927+00:00. Research only; no bets, no trading APIs, no live-model changes, no SQLite opened or written. All new files are inside `research/freebuff_runs/`.

## 1. Verdict and strongest counterargument

- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Confidence: moderate-high NO EDGE for multi-season box-trigger proxies; low-moderate/inconclusive for exact PBP timing triggers.
- **Strongest counterargument first:** PBP coverage is only 2026-12-20..2026-12-26 (51 games, 6 ET dates), so exact first-sub timing and run-response triggers cannot be priced over >=15 ET dates; the box multi-season triggers proxy for known starter status and aggregate minutes, which the market already prices, and the exact ceil taker fee plus spread erode any residual.
- **INCONCLUSIVE sub-part:** INCONCLUSIVE (PBP only covers 2026-12-20..26; max 5 next-game ET dates for pricing < 15-date gate; no multi-season PBP locally)
- **Multi-season box-trigger branch:** adequately_powered
- Primary multi-season cell (box_backup_x_early_pull, EV rule, historical pooled F1+F2): n=0 bets over 0 ET dates (model rarely clears ask+fee).
- Primary multi-season powered diagnostic (box_backup_x_early_pull, model-favored side, historical pooled F1+F2): n=48303 bets over 323 ET dates, fee-adjusted ROI=-9.423%, game CI [-10.43, -8.374]%, date CI [-10.46, -8.365]%, p_cell=1, placebo p=0.015.
- Primary F3 EV cell (box_backup_x_early_pull, Dec-2026 real Kalshi): n=0 bets over 0 ET dates.
- Primary F3 powered diagnostic (box_backup_x_early_pull, model-favored side, Dec-2026 real Kalshi): n=14610 bets over 18 ET dates, ROI=-8.748%, game CI [-12.34, -5.283]%, date CI [-11.77, -6.04]%, p_cell=1.
- Primary PBP direct cell (pbp_player_clutch, Dec-2026 F3 with prior PBP game only, EV rule): n=348 bets over 3 ET dates, ROI=-21.43%, p_cell=0.895 (underpowered).
- **Why no edge (adequately powered multi-season branch):** the prior-game early-pull, foul-loss and absence proxies add essentially zero OOS minutes accuracy over aggregate minute shares (delta MAE <= 0.006), never clear ask + exact fee under the EV rule, and the powered model-favored diagnostic loses 9-13% after vig/fee with no fold beating the market on Brier/log-loss. The market already prices starter status, minutes and inactive lists.
- **Next branches:** (1) obtain multi-season PBP or quarter-level box splits to test exact first-sub timing, run-response latency and closing-lineup presence over >=15 ET dates; (2) model minutes x per-minute rate with timestamped pregame inactive lists and test whether closing-lineup trust improves prop calibration without fee claims.
- Multiplicity: 139 formal tests; BH q<=0.05: 0; Holm<=0.05: 0.
- Frozen evaluator (primary F3 predictions): rows=29212 metrics={'n': 29212, 'hit_rate': 0.5001711625359442, 'brier': 0.134648924408962, 'log_loss': 0.4313242866212378, 'brier_market': 0.13465327605093796, 'brier_model': 0.134648924408962, 'brier_skill_vs_market': 3.231738657671901e-05, 'roi_pre_fee': -0.0020073464360385925, 'roi_post_fee': -0.040382203268366425, 'p_value_roi_post_fee_le0': 0.9995002498750625}; blind_recompute=PROMOTE_OK.

## 2. Preregistration, fixed split and guardrails

- Preregistered before scoring: `research/freebuff_runs/fbq1012_preregistration.json`.
- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train through 2024-25 -> test 2025-26; F3 train through 2025-26 -> test Dec-2026 real Kalshi props. Zero game overlap; strictly prior features; never fitted on Nov 28-29, 2026; holdout >=2026-12-28 excluded.
- Guardrails: translated_main_fair used=0; real-vig consensus_main (ask>fair, ask-fair<=0.05) and real Kalshi side bid/ask (0<ask-bid<=0.05) only; exact ceil taker fee; DNP/void excluded; ET dates converted from UTC via America/New_York; no maker-ROI claim; no same-game product-of-asks ROI.
- Two selection rules per candidate: EV rule bets only when p_model > ask + fee (often zero bets because the market is efficient); FAVORED diagnostic bets the model-favored side (p_model > p_market) to give a powered OOS ROI test at real prices with fee included. Both rules are in the multiplicity ledger.

## 3. Coverage and data verification

- Box lake (NBA regular season): 109161 player-rows, 4144 games, 30 teams, seasons ['2023-24', '2024-25', '2025-26', '2026-27'], ET dates 2023-10-24..2026-12-26.
- PBP mart: 102 team-games, 1114 player-games, 51 games, ET dates ['2026-12-20', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25', '2026-12-26'] (short window).
- Historical real-vig consensus_main: raw=147886, filtered+matched=141809, dates=470, games=1279, seasons=['2023-24', '2024-25', '2025-26'], ask>fair and ask-fair<=0.05 (mean ask 0.5333).
- F3 Dec-2026 real Kalshi props: matched rows=29212, ET dates=18, games=117, 2026-12-03..2026-12-26, 0 < ask-bid <= 0.05, coverage gate 15+ dates and 23k+ legs=True.

## 4. H1: trigger patterns vs aggregate minute shares (usage prediction)

### Multi-season box proxy (next-game minutes, season walk-forward)

| fold | n | dates | MAE base | MAE trigger | delta MAE | R2 base | R2 trigger | p |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | 26278 | 164 | 5.1058 | 5.1047 | -0.0011 | 0.6210 | 0.6215 | 0.74 |
| F2 | 26550 | 165 | 5.0772 | 5.0803 | 0.0031 | 0.5878 | 0.5877 | 0.112 |
| F3 | 9883 | 62 | 5.0293 | 5.0351 | 0.0059 | 0.5998 | 0.5991 | 0.082 |

- H1 direct bench contrast: n=16864, prior-game early-pull minus late mean next-game minutes diff=0.5220, p(adjusted over folds)=1.

### Direct PBP trigger usage test (Dec-2026 window, date-expanding)

- n=285, train dates=['2026-12-21', '2026-12-22', '2026-12-23'], test dates=['2026-12-25', '2026-12-26'], MAE base=4.6752, MAE trigger=4.6484, delta=-0.0268, p(paired game-cluster)=0.112; in-sample partial R2 base=0.6189 -> trigger=0.6225.

## 5. H2 and H3 descriptives

```json
{
 "H2_team_foul_loss": [
  {
   "summary": {
    "n_team_seasons": 90,
    "mean_foul_loss": 0.02999754,
    "sd_foul_loss": 0.01961807,
    "min_foul_loss": -0.01067606,
    "max_foul_loss": 0.07817491
   }
  },
  {
   "persistence": {
    "pair": "2023-24_vs_2024-25",
    "n_teams": 30,
    "pearson_r": 0.17192046,
    "ci_lo": -0.12999297,
    "ci_hi": 0.47513187
   }
  },
  {
   "persistence": {
    "pair": "2024-25_vs_2025-26",
    "n_teams": 30,
    "pearson_r": 0.05413995,
    "ci_lo": -0.259596,
    "ci_hi": 0.33417869
   }
  }
 ],
 "H2_player_foul_effect": {
  "n_player_seasons": 972,
  "mean_min_loss_when_4plus_fouls": 3.6448353,
  "median_min_loss": 2.76562699
 },
 "H3_absence_descriptive": {
  "starter_share_absent_vs_full": {
   "n_absent": 1030,
   "n_full": 6356,
   "mean_absent": 0.63705283,
   "mean_full": 0.62778058,
   "diff": 0.00927225,
   "ci_lo": 0.00470014,
   "ci_hi": 0.01366759
  },
  "next_game_starter_share_after_prior_absence": {
   "n_after_absent": 972,
   "n_after_full": 6384,
   "mean_next_after_absent": 0.63112938,
   "mean_next_after_full": 0.62854143,
   "diff": 0.00258796
  },
  "bench_min_share_absent_vs_full": {
   "n_absent": 1030,
   "n_full": 6356,
   "mean_absent": 0.4749047,
   "mean_full": 0.39504868,
   "diff": 0.07985602,
   "ci_lo": 0.07056223,
   "ci_hi": 0.08931868
  }
 }
}
```

## 6. Pricing cells (real-vig, fee-adjusted, expanding WF)

| cell | fold | bets | dates games | ROI% | game CI% | date CI% | p_cell | placebo p |
|---|---|---:|---|---:|---|---|---:|---:|
| box_player_min_last10_F1_FAVORED | F1 | 24777 | 162/439 | -11.42 | [-12.87, -9.92] | [-12.83, -10.02] | 1 | 0.95 |
| box_player_min_last10_F2_FAVORED | F2 | 23593 | 161/435 | -9.76 | [-11.20, -8.36] | [-11.33, -8.21] | 1 | 0.16 |
| box_player_min_last10_F3_FAVORED | F3 | 14605 | 18/117 | -9.72 | [-13.48, -5.82] | [-12.68, -6.46] | 1 | 0.425 |
| box_player_min_last10_HIST_POOL_FAVORED | HIST_POOL | 48370 | 323/874 | -10.61 | [-11.63, -9.60] | [-11.65, -9.54] | 1 | 0.715 |
| box_player_min_trend_F1_FAVORED | F1 | 24664 | 162/439 | -10.24 | [-11.68, -8.84] | [-11.64, -8.76] | 1 | 0.345 |
| box_player_min_trend_F2_FAVORED | F2 | 23517 | 161/435 | -10.53 | [-12.03, -9.03] | [-12.02, -8.97] | 1 | 0.645 |
| box_player_min_trend_F3_FAVORED | F3 | 14609 | 18/117 | -10.02 | [-13.99, -6.06] | [-13.78, -6.46] | 1 | 0.515 |
| box_player_min_trend_HIST_POOL_FAVORED | HIST_POOL | 48181 | 323/874 | -10.38 | [-11.37, -9.36] | [-11.38, -9.34] | 1 | 0.47 |
| box_player_starter_rate5_F1_FAVORED | F1 | 24753 | 162/439 | -10.39 | [-11.90, -8.90] | [-11.87, -8.92] | 1 | 0.475 |
| box_player_starter_rate5_F2_FAVORED | F2 | 23586 | 161/435 | -9.35 | [-10.83, -7.92] | [-10.81, -7.87] | 1 | 0.045 |
| box_player_starter_rate5_F3_FAVORED | F3 | 14604 | 18/117 | -8.51 | [-12.82, -4.22] | [-11.77, -4.86] | 1 | 0.13 |
| box_player_starter_rate5_HIST_POOL_FAVORED | HIST_POOL | 48339 | 323/874 | -9.88 | [-10.90, -8.82] | [-10.95, -8.89] | 1 | 0.125 |
| box_player_min_sd10_F1_FAVORED | F1 | 24733 | 162/439 | -10.60 | [-11.97, -9.28] | [-12.04, -9.26] | 1 | 0.57 |
| box_player_min_sd10_F2_FAVORED | F2 | 23572 | 161/435 | -9.71 | [-11.15, -8.21] | [-11.06, -8.39] | 1 | 0.12 |
| box_player_min_sd10_F3_FAVORED | F3 | 14603 | 18/117 | -8.20 | [-12.27, -4.19] | [-11.62, -4.80] | 1 | 0.07 |
| box_player_min_sd10_HIST_POOL_FAVORED | HIST_POOL | 48305 | 323/874 | -10.16 | [-11.18, -9.24] | [-11.16, -9.20] | 1 | 0.27 |
| box_player_fouls36_F1_FAVORED | F1 | 24752 | 162/439 | -10.32 | [-11.90, -8.80] | [-11.74, -8.90] | 1 | 0.425 |
| box_player_fouls36_F2_FAVORED | F2 | 23623 | 161/435 | -9.93 | [-11.26, -8.63] | [-11.09, -8.65] | 1 | 0.23 |
| box_player_fouls36_F3 | F3 | 23 | 7/7 | -72.10 | [-93.29, -43.63] | [-95.08, -45.77] | 1 | 0.885 |
| box_player_fouls36_F3_FAVORED | F3 | 14609 | 18/117 | -12.90 | [-17.00, -9.02] | [-15.83, -8.94] | 1 | 0.965 |
| box_player_fouls36_HIST_POOL_FAVORED | HIST_POOL | 48375 | 323/874 | -10.13 | [-11.17, -9.10] | [-11.09, -9.16] | 1 | 0.28 |
| box_team_starter_share_F1_FAVORED | F1 | 24731 | 162/439 | -9.98 | [-11.30, -8.73] | [-11.20, -8.80] | 1 | 0.185 |
| box_team_starter_share_F2_FAVORED | F2 | 23582 | 161/435 | -10.49 | [-11.93, -9.04] | [-11.91, -8.98] | 1 | 0.57 |
| box_team_starter_share_F3_FAVORED | F3 | 14604 | 18/117 | -13.45 | [-16.95, -9.88] | [-17.73, -9.70] | 1 | 0.99 |
| box_team_starter_share_HIST_POOL_FAVORED | HIST_POOL | 48313 | 323/874 | -10.23 | [-11.18, -9.32] | [-11.15, -9.28] | 1 | 0.405 |
| box_team_early_pull_dev_F1_FAVORED | F1 | 24733 | 162/439 | -10.74 | [-12.07, -9.35] | [-12.04, -9.53] | 1 | 0.67 |
| box_team_early_pull_dev_F2_FAVORED | F2 | 23585 | 161/435 | -9.00 | [-10.43, -7.55] | [-10.38, -7.60] | 1 | 0.01 |
| box_team_early_pull_dev_F3_FAVORED | F3 | 14609 | 18/117 | -13.72 | [-17.05, -10.30] | [-17.09, -10.39] | 1 | 1 |
| box_team_early_pull_dev_HIST_POOL_FAVORED | HIST_POOL | 48318 | 323/874 | -9.89 | [-10.86, -8.92] | [-10.86, -8.99] | 1 | 0.155 |
| box_backup_x_early_pull_F1_FAVORED | F1 | 24723 | 162/439 | -9.46 | [-10.89, -7.98] | [-10.84, -7.98] | 1 | 0.09 |
| box_backup_x_early_pull_F2_FAVORED | F2 | 23580 | 161/435 | -9.39 | [-10.95, -7.88] | [-10.93, -7.92] | 1 | 0.095 |
| box_backup_x_early_pull_F3_FAVORED | F3 | 14610 | 18/117 | -8.75 | [-12.34, -5.28] | [-11.77, -6.04] | 1 | 0.56 |
| box_backup_x_early_pull_HIST_POOL_FAVORED | HIST_POOL | 48303 | 323/874 | -9.42 | [-10.43, -8.37] | [-10.46, -8.36] | 1 | 0.015 |
| box_team_foul_loss_F1_FAVORED | F1 | 24628 | 162/439 | -9.07 | [-10.33, -7.72] | [-10.29, -7.81] | 1 | 0.02 |
| box_team_foul_loss_F2_FAVORED | F2 | 23584 | 161/435 | -9.78 | [-11.23, -8.47] | [-11.19, -8.34] | 1 | 0.165 |
| box_team_foul_loss_F3_FAVORED | F3 | 14606 | 18/117 | -8.87 | [-12.30, -5.02] | [-13.62, -4.56] | 1 | 0.26 |
| box_team_foul_loss_HIST_POOL_FAVORED | HIST_POOL | 48212 | 323/874 | -9.42 | [-10.37, -8.41] | [-10.33, -8.54] | 1 | 0.025 |
| box_team_regulars_out_prior_F1_FAVORED | F1 | 24697 | 162/439 | -8.89 | [-10.16, -7.62] | [-10.13, -7.66] | 1 | 0.015 |
| box_team_regulars_out_prior_F2_FAVORED | F2 | 23607 | 161/435 | -11.68 | [-13.19, -10.27] | [-13.15, -10.23] | 1 | 0.97 |
| box_team_regulars_out_prior_F3_FAVORED | F3 | 14601 | 18/117 | -11.45 | [-15.63, -7.43] | [-15.34, -7.18] | 1 | 0.385 |
| box_team_regulars_out_prior_HIST_POOL_FAVORED | HIST_POOL | 48304 | 323/874 | -10.25 | [-11.23, -9.29] | [-11.24, -9.25] | 1 | 0.44 |
| box_team_regulars_out_current_F1_FAVORED | F1 | 24699 | 162/439 | -8.76 | [-10.14, -7.50] | [-10.00, -7.46] | 1 | 0.005 |
| box_team_regulars_out_current_F2_FAVORED | F2 | 23581 | 161/435 | -9.07 | [-10.48, -7.72] | [-10.46, -7.63] | 1 | 0.015 |
| box_team_regulars_out_current_F3_FAVORED | F3 | 14610 | 18/117 | -7.18 | [-10.15, -4.43] | [-10.02, -4.36] | 1 | 0.265 |
| box_team_regulars_out_current_HIST_POOL_FAVORED | HIST_POOL | 48280 | 323/874 | -8.91 | [-9.82, -7.99] | [-9.82, -8.01] | 1 | 0.005 |
| box_team_rest_days_F1_FAVORED | F1 | 24461 | 160/434 | -12.31 | [-13.59, -11.01] | [-13.59, -10.95] | 1 | 1 |
| box_team_rest_days_F2_FAVORED | F2 | 23264 | 159/430 | -8.56 | [-9.94, -7.21] | [-9.87, -7.27] | 1 | 0 |
| box_team_rest_days_F3_FAVORED | F3 | 14605 | 18/117 | -7.82 | [-11.41, -4.13] | [-11.20, -4.69] | 1 | 0.085 |
| box_team_rest_days_HIST_POOL_FAVORED | HIST_POOL | 47725 | 319/864 | -10.48 | [-11.37, -9.54] | [-11.41, -9.54] | 1 | 0.555 |
| box_team_b2b_F1_FAVORED | F1 | 24486 | 160/434 | -11.85 | [-13.10, -10.55] | [-13.02, -10.62] | 1 | 0.975 |
| box_team_b2b_F2_FAVORED | F2 | 23296 | 159/430 | -11.88 | [-13.30, -10.49] | [-13.24, -10.57] | 1 | 1 |
| box_team_b2b_F3_FAVORED | F3 | 14601 | 18/117 | -11.53 | [-15.83, -7.36] | [-15.88, -6.91] | 1 | 0.385 |
| box_team_b2b_HIST_POOL_FAVORED | HIST_POOL | 47782 | 319/864 | -11.86 | [-12.82, -10.91] | [-12.79, -10.99] | 1 | 1 |
| box_player_last_dnp_F1_FAVORED | F1 | 24678 | 162/439 | -7.61 | [-8.87, -6.33] | [-8.80, -6.37] | 1 | 0 |
| box_player_last_dnp_F2_FAVORED | F2 | 23574 | 161/435 | -7.56 | [-8.91, -6.26] | [-8.93, -6.14] | 1 | 0 |
| box_player_last_dnp_F3_FAVORED | F3 | 14611 | 18/117 | -7.88 | [-10.72, -4.96] | [-10.85, -4.96] | 1 | 0.575 |
| box_player_last_dnp_HIST_POOL_FAVORED | HIST_POOL | 48252 | 323/874 | -7.58 | [-8.45, -6.64] | [-8.49, -6.68] | 1 | 0 |
| pbp_player_q4_min_sec_F3PBP | F3_PBP | 680 | 3/23 | -16.40 | [-32.93, 2.88] | [-44.33, -3.96] | 1 | 0.69 |
| pbp_player_q4_min_sec_F3PBP_FAVORED | F3_PBP | 3691 | 4/31 | -12.53 | [-19.91, -4.90] | [-26.80, -5.88] | 1 | 0.725 |
| pbp_player_clutch_F3PBP | F3_PBP | 348 | 3/20 | -21.43 | [-36.18, 18.87] | [-38.34, 33.11] | 0.895 | 0.72 |
| pbp_player_clutch_F3PBP_FAVORED | F3_PBP | 3691 | 4/31 | -8.47 | [-17.32, 0.94] | [-23.21, -1.74] | 1 | 0.3 |
| pbp_player_early_pull_F3PBP | F3_PBP | 305 | 3/25 | -2.15 | [-39.21, 44.82] | [-37.28, 83.35] | 0.615 | 0.215 |
| pbp_player_early_pull_F3PBP_FAVORED | F3_PBP | 3690 | 4/31 | -4.76 | [-11.80, 3.66] | [-8.42, 1.04] | 0.959 | 0.065 |
| pbp_player_foul_triggered_sub_F3PBP | F3_PBP | 1669 | 2/18 | -5.63 | [-15.27, 5.51] | [-7.50, -5.25] | 1 | 0.13 |
| pbp_player_foul_triggered_sub_F3PBP_FAVORED | F3_PBP | 3690 | 4/31 | -12.64 | [-19.51, -4.51] | [-19.16, -7.94] | 1 | 0.81 |
| pbp_team_first_sub_sec_F3PBP | F3_PBP | 1555 | 4/27 | -5.13 | [-15.57, 6.49] | [-17.14, -2.15] | 1 | 0.125 |
| pbp_team_first_sub_sec_F3PBP_FAVORED | F3_PBP | 3716 | 4/31 | -2.27 | [-10.00, 6.49] | [-8.01, 1.17] | 0.8675 | 0.01 |
| pbp_team_run_response_sec_F3PBP | F3_PBP | 588 | 2/11 | -30.65 | [-44.73, -15.39] | [-31.98, -28.41] | 1 | 1 |
| pbp_team_run_response_sec_F3PBP_FAVORED | F3_PBP | 3647 | 4/31 | -13.57 | [-19.92, -6.45] | [-17.93, -11.87] | 1 | 0.885 |
| pbp_team_q4_starter_share_F3PBP | F3_PBP | 1337 | 3/20 | -13.09 | [-24.51, -0.96] | [-34.08, -6.17] | 1 | 0.77 |
| pbp_team_q4_starter_share_F3PBP_FAVORED | F3_PBP | 3717 | 4/31 | -12.64 | [-19.54, -5.47] | [-20.12, -2.16] | 1 | 0.9 |

## 7. Multiplicity ledger (all formal tests)

| test | fold | family | n | p | BH q | Holm p |
|---|---|---|---:|---:|---:|---:|
| box_player_min_last10_F1_SCORE | F1 | baseline_reference | 49470 | 0.837 | 1 | 1 |
| box_player_min_last10_F1_FAVORED | F1 | baseline_reference | 24777 | 1 | 1 | 1 |
| box_player_min_last10_F2_SCORE | F2 | baseline_reference | 47191 | 0.444 | 1 | 1 |
| box_player_min_last10_F2_FAVORED | F2 | baseline_reference | 23593 | 1 | 1 | 1 |
| box_player_min_last10_F3_SCORE | F3 | baseline_reference | 29212 | 0.26 | 1 | 1 |
| box_player_min_last10_F3_FAVORED | F3 | baseline_reference | 14605 | 1 | 1 | 1 |
| box_player_min_last10_HIST_POOL_SCORE | HIST_POOL | baseline_reference | 96661 | 0.706 | 1 | 1 |
| box_player_min_last10_HIST_POOL_FAVORED | HIST_POOL | baseline_reference | 48370 | 1 | 1 | 1 |
| box_player_min_trend_F1_SCORE | F1 | invented_candidate | 49321 | 0.795 | 1 | 1 |
| box_player_min_trend_F1_FAVORED | F1 | invented_candidate | 24664 | 1 | 1 | 1 |
| box_player_min_trend_F2_SCORE | F2 | invented_candidate | 47038 | 0.592 | 1 | 1 |
| box_player_min_trend_F2_FAVORED | F2 | invented_candidate | 23517 | 1 | 1 | 1 |
| box_player_min_trend_F3_SCORE | F3 | invented_candidate | 29212 | 0.295 | 1 | 1 |
| box_player_min_trend_F3_FAVORED | F3 | invented_candidate | 14609 | 1 | 1 | 1 |
| box_player_min_trend_HIST_POOL_SCORE | HIST_POOL | invented_candidate | 96359 | 0.764 | 1 | 1 |
| box_player_min_trend_HIST_POOL_FAVORED | HIST_POOL | invented_candidate | 48181 | 1 | 1 | 1 |
| box_player_starter_rate5_F1_SCORE | F1 | invented_candidate | 49470 | 0.872 | 1 | 1 |
| box_player_starter_rate5_F1_FAVORED | F1 | invented_candidate | 24753 | 1 | 1 | 1 |
| box_player_starter_rate5_F2_SCORE | F2 | invented_candidate | 47191 | 0.235 | 1 | 1 |
| box_player_starter_rate5_F2_FAVORED | F2 | invented_candidate | 23586 | 1 | 1 | 1 |
| box_player_starter_rate5_F3_SCORE | F3 | invented_candidate | 29212 | 0.388 | 1 | 1 |
| box_player_starter_rate5_F3_FAVORED | F3 | invented_candidate | 14604 | 1 | 1 | 1 |
| box_player_starter_rate5_HIST_POOL_SCORE | HIST_POOL | invented_candidate | 96661 | 0.459 | 1 | 1 |
| box_player_starter_rate5_HIST_POOL_FAVORED | HIST_POOL | invented_candidate | 48339 | 1 | 1 | 1 |
| box_player_min_sd10_F1_SCORE | F1 | invented_candidate | 49424 | 0.358 | 1 | 1 |
| box_player_min_sd10_F1_FAVORED | F1 | invented_candidate | 24733 | 1 | 1 | 1 |
| box_player_min_sd10_F2_SCORE | F2 | invented_candidate | 47137 | 0.375 | 1 | 1 |
| box_player_min_sd10_F2_FAVORED | F2 | invented_candidate | 23572 | 1 | 1 | 1 |
| box_player_min_sd10_F3_SCORE | F3 | invented_candidate | 29212 | 0.594 | 1 | 1 |
| box_player_min_sd10_F3_FAVORED | F3 | invented_candidate | 14603 | 1 | 1 | 1 |
| box_player_min_sd10_HIST_POOL_SCORE | HIST_POOL | invented_candidate | 96561 | 0.288 | 1 | 1 |
| box_player_min_sd10_HIST_POOL_FAVORED | HIST_POOL | invented_candidate | 48305 | 1 | 1 | 1 |
| box_player_fouls36_F1_SCORE | F1 | H2_player | 49470 | 0.798 | 1 | 1 |
| box_player_fouls36_F1_FAVORED | F1 | H2_player | 24752 | 1 | 1 | 1 |
| box_player_fouls36_F2_SCORE | F2 | H2_player | 47191 | 0.243 | 1 | 1 |
| box_player_fouls36_F2_FAVORED | F2 | H2_player | 23623 | 1 | 1 | 1 |
| box_player_fouls36_F3 | F3 | H2_player | 23 | 1 | 1 | 1 |
| box_player_fouls36_F3_SCORE | F3 | H2_player | 29212 | 0.996 | 1 | 1 |
| box_player_fouls36_F3_FAVORED | F3 | H2_player | 14609 | 1 | 1 | 1 |
| box_player_fouls36_HIST_POOL_SCORE | HIST_POOL | H2_player | 96661 | 0.583 | 1 | 1 |
| box_player_fouls36_HIST_POOL_FAVORED | HIST_POOL | H2_player | 48375 | 1 | 1 | 1 |
| box_team_starter_share_F1_SCORE | F1 | baseline_reference | 49470 | 0.961 | 1 | 1 |
| box_team_starter_share_F1_FAVORED | F1 | baseline_reference | 24731 | 1 | 1 | 1 |
| box_team_starter_share_F2_SCORE | F2 | baseline_reference | 47191 | 0.369 | 1 | 1 |
| box_team_starter_share_F2_FAVORED | F2 | baseline_reference | 23582 | 1 | 1 | 1 |
| box_team_starter_share_F3_SCORE | F3 | baseline_reference | 29212 | 0.96 | 1 | 1 |
| box_team_starter_share_F3_FAVORED | F3 | baseline_reference | 14604 | 1 | 1 | 1 |
| box_team_starter_share_HIST_POOL_SCORE | HIST_POOL | baseline_reference | 96661 | 0.878 | 1 | 1 |
| box_team_starter_share_HIST_POOL_FAVORED | HIST_POOL | baseline_reference | 48313 | 1 | 1 | 1 |
| box_team_early_pull_dev_F1_SCORE | F1 | H1_proxy | 49470 | 0.895 | 1 | 1 |
| box_team_early_pull_dev_F1_FAVORED | F1 | H1_proxy | 24733 | 1 | 1 | 1 |
| box_team_early_pull_dev_F2_SCORE | F2 | H1_proxy | 47191 | 0.698 | 1 | 1 |
| box_team_early_pull_dev_F2_FAVORED | F2 | H1_proxy | 23585 | 1 | 1 | 1 |
| box_team_early_pull_dev_F3_SCORE | F3 | H1_proxy | 29212 | 0.99 | 1 | 1 |
| box_team_early_pull_dev_F3_FAVORED | F3 | H1_proxy | 14609 | 1 | 1 | 1 |
| box_team_early_pull_dev_HIST_POOL_SCORE | HIST_POOL | H1_proxy | 96661 | 0.901 | 1 | 1 |
| box_team_early_pull_dev_HIST_POOL_FAVORED | HIST_POOL | H1_proxy | 48318 | 1 | 1 | 1 |
| box_backup_x_early_pull_F1_SCORE | F1 | H1_primary_proxy | 49470 | 0.291 | 1 | 1 |
| box_backup_x_early_pull_F1_FAVORED | F1 | H1_primary_proxy | 24723 | 1 | 1 | 1 |
| box_backup_x_early_pull_F2_SCORE | F2 | H1_primary_proxy | 47191 | 0.732 | 1 | 1 |
| box_backup_x_early_pull_F2_FAVORED | F2 | H1_primary_proxy | 23580 | 1 | 1 | 1 |
| box_backup_x_early_pull_F3_SCORE | F3 | H1_primary_proxy | 29212 | 0.532 | 1 | 1 |
| box_backup_x_early_pull_F3_FAVORED | F3 | H1_primary_proxy | 14610 | 1 | 1 | 1 |
| box_backup_x_early_pull_HIST_POOL_SCORE | HIST_POOL | H1_primary_proxy | 96661 | 0.652 | 1 | 1 |
| box_backup_x_early_pull_HIST_POOL_FAVORED | HIST_POOL | H1_primary_proxy | 48303 | 1 | 1 | 1 |
| box_team_foul_loss_F1_SCORE | F1 | H2_team | 49236 | 0.687 | 1 | 1 |
| box_team_foul_loss_F1_FAVORED | F1 | H2_team | 24628 | 1 | 1 | 1 |
| box_team_foul_loss_F2_SCORE | F2 | H2_team | 47191 | 0.156 | 1 | 1 |
| box_team_foul_loss_F2_FAVORED | F2 | H2_team | 23584 | 1 | 1 | 1 |
| box_team_foul_loss_F3_SCORE | F3 | H2_team | 29212 | 0.321 | 1 | 1 |
| box_team_foul_loss_F3_FAVORED | F3 | H2_team | 14606 | 1 | 1 | 1 |
| box_team_foul_loss_HIST_POOL_SCORE | HIST_POOL | H2_team | 96427 | 0.402 | 1 | 1 |
| box_team_foul_loss_HIST_POOL_FAVORED | HIST_POOL | H2_team | 48212 | 1 | 1 | 1 |
| box_team_regulars_out_prior_F1_SCORE | F1 | H3_lagged | 49470 | 0.97 | 1 | 1 |
| box_team_regulars_out_prior_F1_FAVORED | F1 | H3_lagged | 24697 | 1 | 1 | 1 |
| box_team_regulars_out_prior_F2_SCORE | F2 | H3_lagged | 47191 | 0.898 | 1 | 1 |
| box_team_regulars_out_prior_F2_FAVORED | F2 | H3_lagged | 23607 | 1 | 1 | 1 |
| box_team_regulars_out_prior_F3_SCORE | F3 | H3_lagged | 29212 | 0.723 | 1 | 1 |
| box_team_regulars_out_prior_F3_FAVORED | F3 | H3_lagged | 14601 | 1 | 1 | 1 |
| box_team_regulars_out_prior_HIST_POOL_SCORE | HIST_POOL | H3_lagged | 96661 | 0.986 | 1 | 1 |
| box_team_regulars_out_prior_HIST_POOL_FAVORED | HIST_POOL | H3_lagged | 48304 | 1 | 1 | 1 |
| box_team_regulars_out_current_F1_SCORE | F1 | H3_pregame_inactive | 49470 | 0.851 | 1 | 1 |
| box_team_regulars_out_current_F1_FAVORED | F1 | H3_pregame_inactive | 24699 | 1 | 1 | 1 |
| box_team_regulars_out_current_F2_SCORE | F2 | H3_pregame_inactive | 47191 | 0.389 | 1 | 1 |
| box_team_regulars_out_current_F2_FAVORED | F2 | H3_pregame_inactive | 23581 | 1 | 1 | 1 |
| box_team_regulars_out_current_F3_SCORE | F3 | H3_pregame_inactive | 29212 | 0.357 | 1 | 1 |
| box_team_regulars_out_current_F3_FAVORED | F3 | H3_pregame_inactive | 14610 | 1 | 1 | 1 |
| box_team_regulars_out_current_HIST_POOL_SCORE | HIST_POOL | H3_pregame_inactive | 96661 | 0.799 | 1 | 1 |
| box_team_regulars_out_current_HIST_POOL_FAVORED | HIST_POOL | H3_pregame_inactive | 48280 | 1 | 1 | 1 |
| box_team_rest_days_F1_SCORE | F1 | invented_candidate | 48874 | 0.823 | 1 | 1 |
| box_team_rest_days_F1_FAVORED | F1 | invented_candidate | 24461 | 1 | 1 | 1 |
| box_team_rest_days_F2_SCORE | F2 | invented_candidate | 46561 | 0.695 | 1 | 1 |
| box_team_rest_days_F2_FAVORED | F2 | invented_candidate | 23264 | 1 | 1 | 1 |
| box_team_rest_days_F3_SCORE | F3 | invented_candidate | 29212 | 0.259 | 1 | 1 |
| box_team_rest_days_F3_FAVORED | F3 | invented_candidate | 14605 | 1 | 1 | 1 |
| box_team_rest_days_HIST_POOL_SCORE | HIST_POOL | invented_candidate | 95435 | 0.852 | 1 | 1 |
| box_team_rest_days_HIST_POOL_FAVORED | HIST_POOL | invented_candidate | 47725 | 1 | 1 | 1 |
| box_team_b2b_F1_SCORE | F1 | invented_candidate | 48874 | 0.404 | 1 | 1 |
| box_team_b2b_F1_FAVORED | F1 | invented_candidate | 24486 | 1 | 1 | 1 |
| box_team_b2b_F2_SCORE | F2 | invented_candidate | 46561 | 0.35 | 1 | 1 |
| box_team_b2b_F2_FAVORED | F2 | invented_candidate | 23296 | 1 | 1 | 1 |
| box_team_b2b_F3_SCORE | F3 | invented_candidate | 29212 | 0.5 | 1 | 1 |
| box_team_b2b_F3_FAVORED | F3 | invented_candidate | 14601 | 1 | 1 | 1 |
| box_team_b2b_HIST_POOL_SCORE | HIST_POOL | invented_candidate | 95435 | 0.33 | 1 | 1 |
| box_team_b2b_HIST_POOL_FAVORED | HIST_POOL | invented_candidate | 47782 | 1 | 1 | 1 |
| box_player_last_dnp_F1_SCORE | F1 | H3_player | 49470 | 0.818 | 1 | 1 |
| box_player_last_dnp_F1_FAVORED | F1 | H3_player | 24678 | 1 | 1 | 1 |
| box_player_last_dnp_F2_SCORE | F2 | H3_player | 47191 | 0.874 | 1 | 1 |
| box_player_last_dnp_F2_FAVORED | F2 | H3_player | 23574 | 1 | 1 | 1 |
| box_player_last_dnp_F3_SCORE | F3 | H3_player | 29212 | 0.962 | 1 | 1 |
| box_player_last_dnp_F3_FAVORED | F3 | H3_player | 14611 | 1 | 1 | 1 |
| box_player_last_dnp_HIST_POOL_SCORE | HIST_POOL | H3_player | 96661 | 0.897 | 1 | 1 |
| box_player_last_dnp_HIST_POOL_FAVORED | HIST_POOL | H3_player | 48252 | 1 | 1 | 1 |
| pbp_player_q4_min_sec_F3PBP | F3_PBP | PBP_trigger | 680 | 1 | 1 | 1 |
| pbp_player_q4_min_sec_F3PBP_SCORE | F3_PBP | PBP_trigger | 8589 | 0.988 | 1 | 1 |
| pbp_player_q4_min_sec_F3PBP_FAVORED | F3_PBP | PBP_trigger | 3691 | 1 | 1 | 1 |
| pbp_player_clutch_F3PBP | F3_PBP | PBP_trigger_primary | 348 | 0.895 | 1 | 1 |
| pbp_player_clutch_F3PBP_SCORE | F3_PBP | PBP_trigger_primary | 8589 | 0.741 | 1 | 1 |
| pbp_player_clutch_F3PBP_FAVORED | F3_PBP | PBP_trigger_primary | 3691 | 1 | 1 | 1 |
| pbp_player_early_pull_F3PBP | F3_PBP | PBP_trigger | 305 | 0.615 | 1 | 1 |
| pbp_player_early_pull_F3PBP_SCORE | F3_PBP | PBP_trigger | 8589 | 0.685 | 1 | 1 |
| pbp_player_early_pull_F3PBP_FAVORED | F3_PBP | PBP_trigger | 3690 | 0.959 | 1 | 1 |
| pbp_player_foul_triggered_sub_F3PBP | F3_PBP | PBP_trigger | 1669 | 1 | 1 | 1 |
| pbp_player_foul_triggered_sub_F3PBP_SCORE | F3_PBP | PBP_trigger | 8589 | 0.866 | 1 | 1 |
| pbp_player_foul_triggered_sub_F3PBP_FAVORED | F3_PBP | PBP_trigger | 3690 | 1 | 1 | 1 |
| pbp_team_first_sub_sec_F3PBP | F3_PBP | PBP_trigger | 1555 | 1 | 1 | 1 |
| pbp_team_first_sub_sec_F3PBP_SCORE | F3_PBP | PBP_trigger | 8689 | 0.97 | 1 | 1 |
| pbp_team_first_sub_sec_F3PBP_FAVORED | F3_PBP | PBP_trigger | 3716 | 0.8675 | 1 | 1 |
| pbp_team_run_response_sec_F3PBP | F3_PBP | PBP_trigger | 588 | 1 | 1 | 1 |
| pbp_team_run_response_sec_F3PBP_SCORE | F3_PBP | PBP_trigger | 8551 | 1 | 1 | 1 |
| pbp_team_run_response_sec_F3PBP_FAVORED | F3_PBP | PBP_trigger | 3647 | 1 | 1 | 1 |
| pbp_team_q4_starter_share_F3PBP | F3_PBP | PBP_trigger | 1337 | 1 | 1 | 1 |
| pbp_team_q4_starter_share_F3PBP_SCORE | F3_PBP | PBP_trigger | 8689 | 0.922 | 1 | 1 |
| pbp_team_q4_starter_share_F3PBP_FAVORED | F3_PBP | PBP_trigger | 3717 | 1 | 1 | 1 |
| USAGE_BOX_NEXT_MINUTES_F1 | F1 | primary_usage_prediction | 26278 | 0.74 | 1 | 1 |
| USAGE_BOX_NEXT_MINUTES_F2 | F2 | primary_usage_prediction | 26550 | 0.112 | 1 | 1 |
| USAGE_BOX_NEXT_MINUTES_F3 | F3 | primary_usage_prediction | 9883 | 0.082 | 1 | 1 |
| USAGE_PBP_DIRECT | F3_PBP | PBP_trigger_primary_usage | 285 | 0.112 | 1 | 1 |
| H1_BENCH_EARLY_PULL_CONTRAST | HIST_POOL | H1_direct_usage | 16864 | 1 | 1 | 1 |

## 8. Frozen evaluator and blind recompute

```json
{
 "frozen_evaluator": {
  "variant": "P1_box_backup_x_early_pull_F3",
  "rows": 29212,
  "metrics": {
   "n": 29212,
   "hit_rate": 0.50017116,
   "brier": 0.13464892,
   "log_loss": 0.43132429,
   "brier_market": 0.13465328,
   "brier_model": 0.13464892,
   "brier_skill_vs_market": 3.232e-05,
   "roi_pre_fee": -0.00200735,
   "roi_post_fee": -0.0403822,
   "p_value_roi_post_fee_le0": 0.99950025
  },
  "returncode": 0
 },
 "blind_recompute": {
  "returncode": 0,
  "result": "PROMOTE_OK",
  "stdout_tail": "OK   roi_post_fee                             roi_post_fee             claimed=-0.040382 recomputed=-0.040382 diff=-0.000000\n  OK   brier                                    brier                    claimed=0.134649 recomputed=0.134649 diff=+0.000000\n"
 }
}
```

## 9. Next branches

1. Add multi-season PBP (or quarter-level box splits) so exact first-sub timing, run-response latency and closing-lineup presence can be tested over >=15 ET dates with real prices.
2. Test closing-lineup trust as a player-role state variable inside a full prop-level distribution model (minutes x per-minute rate), gated on pregame inactive lists with timestamped quotes, and re-run physics/fee checks.

## 10. Verified 5-line summary (for findings owner; not appended here)

- OOS metric: primary box-trigger FAVORED ROI=-8.748% (F3) and -9.423% (hist pooled); usage delta MAE F1=-0.001128.
- 95% CI: game [-10.43, -8.374]%, date [-10.46, -8.365]%.
- n: largest cell 48375 bets; formal tests 139 (BH<=0.05 0, Holm<=0.05 0).
- Verdict: NO EDGE.
- Artifacts: `research/freebuff_runs/fbq1012_feat_nba_closing_lineup_substitution_triggers.md`, `research/freebuff_runs/fbq1012_feat_nba_closing_lineup_substitution_triggers.json`, `research/freebuff_runs/fbq1012_feat_nba_closing_lineup_substitution_triggers.py`, `research/freebuff_runs/fbq1012_preregistration.json`.
