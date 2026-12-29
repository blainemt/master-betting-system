# FBQ-594: NFL Play-Volume Engine — Neutral-Script Seconds-Per-Play x Opponent 3rd-Down Conversion Rate -> High-Volume QB/WR/RB Alt-Yards YES

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False; confidence=high; research only)

## Executive summary
- Built strictly causal neutral-script pace and 3rd-down conversion features from local nflverse PBP 2023-2025 plus team PBP plays 2020-2026.
- Real-vig historical prop panel: n=30,839 rows (561 games, 145 ET dates, seasons 2023-2025; markets ['player_reception_yds', 'player_rush_yds']), zero translated_main_fair rows.
- Team play-volume WF folds 2020/2021->2025: 3/5 improved MAE vs prior baseline, mean delta MAE=0.028.
- F1/F2 residual-logit tests vs B1_market_close: formal cells=72, BH q<=0.05=12, Holm q<=0.05=3; strict F1&F2 B1-beating variants={'PV_RESID': False, 'BASE_PLUS_PV': False, 'CREATIVE': False}.
- F3 Dec-2026 coverage: global quote_time_log 24 ET dates / 65,572 tickers; NFL only game-level series [('KXNFLSPREAD', 1002), ('KXNFLTOTAL', 741), ('KXNFLGAME', 78)]; 0 NFL player-prop series; results.jsonl NFL rows=0.
- Maker fill-conditional simulation ran via maker_fill_simulator.py on shadow_sim.parquet (rows=9,989); NFL rows=0 -> no maker ROI/adverse-selection claim possible.

## Pass/Fail gate
| Gate criterion | Result | Detail |
|---|---|---|
| Beats `B1_market_close` F1 & F2 OOS Brier/log-loss (CI, BH q<=0.05) | **False** | strict variants {'PV_RESID': False, 'BASE_PLUS_PV': False, 'CREATIVE': False}; BH q<=0.05 cells=12/72 |
| Beats `Kalshi mid` F1 & F2 OOS | **False** | no Kalshi mid in historical book panel; F3 has 0 NFL prop series |
| Positive net-of-fee real-ask taker or fill-conditional maker ROI on 15+ ET-date Dec-2026 F3 (CI>0, BH q<=0.05) | **False** | 0 NFL prop series/0 settled NFL results; shadow_sim NFL rows=0 |
| **Final verdict** | **NO EDGE** | mandatory Kalshi-mid + F3 gates cannot certify |

## Team play-volume WF folds (causal priors, 2020/2021-2025)
| Test season | n_train | n_test | games | MAE prior | MAE model | delta MAE | R2 model | corr |
|---|---|---|---|---|---|---|---|---|
| 2021 | 536 | 570 | 285 | 7.926 | 7.854 | 0.072 | 0.0092 | 0.1338 |
| 2022 | 1106 | 568 | 284 | 7.398 | 7.437 | -0.039 | 0.0087 | 0.1107 |
| 2023 | 1674 | 570 | 285 | 7.706 | 7.719 | -0.013 | -0.0185 | 0.0195 |
| 2024 | 2244 | 570 | 285 | 7.650 | 7.615 | 0.034 | 0.0018 | 0.0637 |
| 2025 | 2814 | 570 | 285 | 7.858 | 7.771 | 0.087 | -0.0196 | 0.0337 |

## F1/F2 OOS formal cells (top by Brier effect, gid cluster)
| Fold | Variant | Scope | Metric | n | baseline | model | effect | CI95 | p<=0 | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|
| F2 | PV_RESID | high | logloss | 3828 | 0.6901 | 0.6897 | 0.0004 | [0.0002, 0.0007] | 0.0005 | 0.012 |
| F2 | PV_RESID | all | logloss | 11578 | 0.6917 | 0.6914 | 0.0003 | [0.0001, 0.0005] | 0.0030 | 0.024 |
| F2 | BASE_PLUS_PV | all | logloss | 11578 | 0.6917 | 0.6914 | 0.0003 | [0.0000, 0.0005] | 0.0190 | 0.101 |
| F2 | BASE_PLUS_PV | main | logloss | 3607 | 0.6921 | 0.6918 | 0.0003 | [0.0000, 0.0005] | 0.0240 | 0.102 |
| F2 | BASE_PLUS_PV | high | logloss | 3828 | 0.6901 | 0.6899 | 0.0002 | [-0.0001, 0.0006] | 0.0665 | 0.160 |
| F2 | CREATIVE | main | logloss | 3607 | 0.6921 | 0.6919 | 0.0002 | [-0.0000, 0.0005] | 0.0370 | 0.130 |
| F2 | PV_RESID | main | logloss | 3607 | 0.6921 | 0.6919 | 0.0002 | [0.0001, 0.0004] | 0.0055 | 0.036 |
| F2 | CREATIVE | all | logloss | 11578 | 0.6917 | 0.6915 | 0.0002 | [-0.0001, 0.0005] | 0.0550 | 0.152 |
| F2 | CREATIVE | high | logloss | 3828 | 0.6901 | 0.6899 | 0.0002 | [-0.0002, 0.0006] | 0.1139 | 0.249 |
| F2 | PV_RESID | high | brier | 3828 | 0.2485 | 0.2483 | 0.0002 | [0.0001, 0.0003] | 0.0010 | 0.015 |
| F2 | PV_RESID | all | brier | 11578 | 0.2493 | 0.2491 | 0.0001 | [0.0001, 0.0002] | 0.0005 | 0.012 |
| F2 | BASE_PLUS_PV | all | brier | 11578 | 0.2493 | 0.2491 | 0.0001 | [0.0000, 0.0003] | 0.0225 | 0.101 |
| F2 | BASE_PLUS_PV | main | brier | 3607 | 0.2494 | 0.2493 | 0.0001 | [0.0000, 0.0002] | 0.0200 | 0.101 |
| F2 | BASE_PLUS_PV | high | brier | 3828 | 0.2485 | 0.2484 | 0.0001 | [-0.0000, 0.0003] | 0.0455 | 0.131 |
| F2 | CREATIVE | main | brier | 3607 | 0.2494 | 0.2493 | 0.0001 | [-0.0000, 0.0002] | 0.0295 | 0.112 |
| F2 | PV_RESID | main | brier | 3607 | 0.2494 | 0.2493 | 0.0001 | [0.0000, 0.0002] | 0.0055 | 0.036 |
| F2 | CREATIVE | all | brier | 11578 | 0.2493 | 0.2492 | 0.0001 | [-0.0000, 0.0003] | 0.0590 | 0.153 |
| F2 | CREATIVE | high | brier | 3828 | 0.2485 | 0.2484 | 0.0001 | [-0.0001, 0.0003] | 0.1249 | 0.265 |

## Feature sets used
- **PV_RESID** (16): own_neutral_sec_play_prior, opp_neutral_sec_play_prior, own_off_3rd_conv_prior, opp_off_3rd_conv_prior, own_def_3rd_allowed_prior, opp_def_3rd_allowed_prior, own_neutral_pass_rate_prior, opp_neutral_pass_rate_prior, own_plays_prior, opp_plays_prior, pace_x_opp_conv, exp_combined_plays, exp_player_volume, volume_resid, own_vs_opp_pace, conv_mismatch
- **BASE_PLUS_PV** (38): targets_ewm5, targets_ewm10, carries_ewm5, carries_ewm10, receptions_ewm5, receiving_yards_ewm5, rushing_yards_ewm5, snap_pct_ewm5, target_share_ewm5, route_proxy_ewm5, team_pass_rate_ewm5, team_implied_total, abs_spread, total_line, home_flag, dome, wind_mph, div_game, line, log_line, line_rel_stat, market_rush, own_neutral_sec_play_prior, opp_neutral_sec_play_prior, own_off_3rd_conv_prior, opp_off_3rd_conv_prior, own_def_3rd_allowed_prior, opp_def_3rd_allowed_prior, own_neutral_pass_rate_prior, opp_neutral_pass_rate_prior, own_plays_prior, opp_plays_prior, pace_x_opp_conv, exp_combined_plays, exp_player_volume, volume_resid, own_vs_opp_pace, conv_mismatch
- **CREATIVE** (48): targets_ewm5, targets_ewm10, carries_ewm5, carries_ewm10, receptions_ewm5, receiving_yards_ewm5, rushing_yards_ewm5, snap_pct_ewm5, target_share_ewm5, route_proxy_ewm5, team_pass_rate_ewm5, team_implied_total, abs_spread, total_line, home_flag, dome, wind_mph, div_game, line, log_line, line_rel_stat, market_rush, own_neutral_sec_play_prior, opp_neutral_sec_play_prior, own_off_3rd_conv_prior, opp_off_3rd_conv_prior, own_def_3rd_allowed_prior, opp_def_3rd_allowed_prior, own_neutral_pass_rate_prior, opp_neutral_pass_rate_prior, own_plays_prior, opp_plays_prior, pace_x_opp_conv, exp_combined_plays, exp_player_volume, volume_resid, own_vs_opp_pace, conv_mismatch, th_nfl_team_pace_prior6, th_nfl_opp_pace_prior6, ta_nfl_p_3rd4th_tgt_share, ta_nfl_p_tgt_share_neutral, team_epa_per_play_ewm5, opp_def_epa_per_play_ewm5, team_pass_epa_per_play_ewm5, rz_carry_share_ewm5, rz_target_share_ewm5, exp_targets_playvol

## Selection ROI diagnostic (F1/F2, real-vig ask, exact ceil taker fee)
| Fold | edge>= | n_selected | hit_rate | ROI pre-fee | CI95 pre | ROI post-fee | CI95 post |
|---|---|---|---|---|---|---|---|

## F3 Dec-2026 audit & maker simulation
- Global quote_time_log: 2,984,314 rows, 65,572 tickers, 24 ET dates (full 15+ date coverage=True).
- NFL series: [('KXNFLSPREAD', 'spread', 66764, 1002, 12), ('KXNFLTOTAL', 'total', 49362, 741, 12), ('KXNFLGAME', 'moneyline', 5196, 78, 12)]; NFL prop series count=0; NFL Nov 28-29 rows=0.
- results.jsonl: total rows=30,802; NFL rows=0.
- Derived kalshi_2026 diagnostic: rows=3725, gids=16, dates=5 (2026-12-24..2026-12-28), settled rows=0; diagnostic only.
- Maker sim: shadow_sim rows=9989, sport_counts={'NBA': 5536, 'NCAAB': 3889, 'NHL': 564}, NFL rows=0; simulator run=maker_fill_simulator.standardize_shadow_cache; no maker claim.

## Frozen evaluator + blind recompute
- `frozen_evaluator.py` on F1+F2 primary OOS panel (BASE_PLUS_PV, p_market=executable ask for ROI): n=21573, hit_rate=0.4798, brier_model=0.2474, log_loss=0.6877, ece_10bin=0.0148, roi_pre_fee=-8.70%, roi_post_fee=-12.05%, cluster95_gid=[-0.1416, -0.0990].
- `blind_recompute.py`: result=**PROMOTE_OK**, n_recomputed=21573, comparisons=[('n', 'MATCH'), ('hit_rate', 'MATCH'), ('brier_model', 'MATCH'), ('log_loss', 'MATCH'), ('roi_pre_fee', 'MATCH'), ('roi_post_fee', 'MATCH')]; temp prediction dumps deleted.

## Guardrails & data limitations
- Local full nflverse play-by-play is present for 2023-2025 seasons only; 2020-2022 play-level PBP is not local, so 2020-2022 contributes team offensive plays/pass rate from pbp_teams CSVs (used for causal play-volume priors and team WF folds).
- Historical real-vig book prop panel covers 2023-2025 seasons and markets player_reception_yds / player_rush_yds (QB pass_yds not in book panel).
- quote_time_log NFL series are game-level only (spread/total/moneyline); 0 NFL player-prop series and results.jsonl has 0 NFL rows.
- shadow_sim.parquet has 0 NFL rows, so no fill-conditional maker claim is possible.
- Zero translated_main_fair rows used (banned rows available=0); real-vig consensus_main and real ask only; ET slate dates; Nov 28-29 excluded; no SQLite opened; zero live wiring/API/secrets/bets/git push.
- Script: `fbq594_nfl_pace_play_volume_neutral_sec_per_play_props.py`; JSON: `fbq594_nfl_pace_play_volume_neutral_sec_per_play_props.json`; report: `fbq594_nfl_pace_play_volume_neutral_sec_per_play_props.md`; 5-line verified summary appended to `MASTER_FINDINGS.md`.
