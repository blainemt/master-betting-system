# Independent calibration board

**Zero audited segments are certified for real-money parlays.** Marker: calibaudit_round_13.
Unlisted combinations default to excluded. Models, selectors, stakes and operational admission gates remain unchanged.

Re-read 53 sealed sources and 5,296,047 source rows: 16,361 populated cells, 210 nominal and 21 stricter descriptive support passes; zero operational certificates.
The unchanged screen keeps one outcome-blind contract per physical game in each cell, requires 100 binary games and twenty dates, and tests Wilson against the probability band upper endpoint minus two percentage points. Stricter support combines full-family Bonferroni Wilson with 2,000 whole-date calibration-gap draws. Wilson uses games and is not a date-cluster interval; neither diagnostic certifies arbitrary dependence. Overlapping rows and cells are not independent bets.

| Source | Rows read | Cells | Nominal / stricter passes | Parlay use |
|---|---:|---:|---:|---|
| [game_nba](gamelines_rebuild_2026_11_04/nba_walkforward_contracts.parquet) | 221,726 | 226 | 4 / 0 | Excluded |
| [game_nhl](gamelines_rebuild_2026_11_04/nhl_walkforward_contracts.parquet) | 219,536 | 377 | 20 / 0 | Excluded |
| [game_cbb](gamelines_rebuild_2026_11_04/cbb_walkforward_contracts.parquet) | 1,528,993 | 545 | 56 / 20 | Excluded |
| [issued_games](gamelines_rebuild_2026_11_04/issued_forecasts.parquet) | 17,721 | 303 | 0 / 0 | Excluded |
| [cbb_retained](overnight_nov3/cbb_round_7/retained/retained_contracts.parquet) | 17,749 | 81 | 0 / 0 | Excluded |
| [props_mixture](overnight_nov3/props_round_1/evidence/scored.jsonl.gz) | 559,746 | 4097 | 59 / 0 | Excluded |
| [normal_nba](overnight_nov3/catchup_round_7/evaluation/predictions.json.gz) | 38,236 | 284 | 0 / 0 | Excluded |
| [dabble_delivered](overnight_nov3/dabble_round_1/ledger.csv) | 447 | 54 | 0 / 0 | Excluded |
| [dabble_displayed](overnight_nov3/dabble_round_1/displayed_normal_lines.json.gz) | 23,021 | 202 | 0 / 0 | Excluded |
| [nfl_props_v1](codex_nhl_fb_2026-11-03/nfl_oos.jsonl.gz) | 133,367 | 146 | 10 / 0 | Excluded |
| [nhl_props_v1](codex_nhl_fb_2026-11-03/nhl_oos.jsonl.gz) | 1,140,384 | 137 | 22 / 1 | Excluded |
| [nfl_games_v1](codex_nhl_fb_2026-11-03/nfl_game_oos.jsonl.gz) | 15,424 | 142 | 0 / 0 | Excluded |
| [nhl_games_v1](codex_nhl_fb_2026-11-03/nhl_game_oos.jsonl.gz) | 49,856 | 131 | 3 / 0 | Excluded |
| [cfb_games_v1](codex_nhl_fb_2026-11-03/cfb_game_oos.jsonl.gz) | 121,680 | 326 | 8 / 0 | Excluded |
| [cfb_games_v4](overnight_nov3/nhl_fb_round_4/oos_predictions.jsonl.gz) | 121,680 | 331 | 8 / 0 | Excluded |
| [dabble_board_v1](codex_nhl_fb_2026-11-03/dabble_replay.jsonl.gz) | 8,500 | 60 | 0 / 0 | Excluded |
| [nhl_board_v5](overnight_nov3/nhl_fb_round_5/dabble_board_replay.jsonl.gz) | 2,760 | 31 | 0 / 0 | Excluded |
| [nhl_v5_player_points_2025](overnight_nov3/nhl_fb_round_5/player_points_oos_2025.npz) | 188,920 | 28 | 8 / 0 | Excluded |
| [nhl_v5_player_points_2026](overnight_nov3/nhl_fb_round_5/player_points_oos_2026.npz) | 35,420 | 28 | 0 / 0 | Excluded |
| [nhl_v5_player_shots_on_goal_2025](overnight_nov3/nhl_fb_round_5/player_shots_on_goal_oos_2025.npz) | 283,380 | 34 | 8 / 0 | Excluded |
| [nhl_v5_player_shots_on_goal_2026](overnight_nov3/nhl_fb_round_5/player_shots_on_goal_oos_2026.npz) | 53,130 | 34 | 1 / 0 | Excluded |
| [live_historical_regular_2026](overnight_nov3/live_round_7/historical_regular_2026_predictions.csv.gz) | 221,676 | 39 | 3 / 0 | Excluded |
| [live_frozen_historical_regular_2026](overnight_nov3/live_round_7/historical_regular_2026_chosen.json) | 794 | 7 | 0 / 0 | Excluded |
| [live_reused_current_regular_2026](overnight_nov3/live_round_7/reused_current_regular_2026_predictions.csv.gz) | 62,154 | 39 | 0 / 0 | Excluded |
| [live_frozen_reused_current_regular_2026](overnight_nov3/live_round_7/reused_current_regular_2026_chosen.json) | 226 | 7 | 0 / 0 | Excluded |
| [live_reused_postseason_2026](overnight_nov3/live_round_7/reused_postseason_2026_predictions.csv.gz) | 57,542 | 39 | 0 / 0 | Excluded |
| [live_frozen_reused_postseason_2026](overnight_nov3/live_round_7/reused_postseason_2026_chosen.json) | 209 | 7 | 0 / 0 | Excluded |
| [live_reused_preseason_2026](overnight_nov3/live_round_7/reused_preseason_2026_predictions.csv.gz) | 45,066 | 39 | 0 / 0 | Excluded |
| [live_frozen_reused_preseason_2026](overnight_nov3/live_round_7/reused_preseason_2026_chosen.json) | 171 | 7 | 0 / 0 | Excluded |
| [live_reused_play_in_2026](overnight_nov3/live_round_7/reused_play_in_2026_predictions.csv.gz) | 4,228 | 39 | 0 / 0 | Excluded |
| [live_frozen_reused_play_in_2026](overnight_nov3/live_round_7/reused_play_in_2026_chosen.json) | 19 | 7 | 0 / 0 | Excluded |
| [live_new_nov4_2026](overnight_nov3/live_round_8/new_nov4_2026_predictions.csv.gz) | 9,628 | 39 | 0 / 0 | Excluded |
| [live_frozen_new_nov4_2026](overnight_nov3/live_round_8/new_nov4_2026_chosen.json) | 44 | 7 | 0 / 0 | Excluded |
| [props_book_r3](overnight_nov3/props_round_3/scored.jsonl.gz) | 32,441 | 3718 | 0 / 0 | Excluded |
| [normal_injury_r7](overnight_nov3/catchup_round_7/evaluation/predictions.json.gz) | 38,236 | 787 | 0 / 0 | Excluded |
| [dabble_strike_r4](overnight_nov3/dabble_round_4/study_v1/predictions.json.gz) | 5,172 | 974 | 0 / 0 | Excluded |
| [game_selected_r3](overnight_nov3/gamelines_round_3/evaluation/outer_selections.parquet) | 1,464 | 325 | 0 / 0 | Excluded |
| [dabble_origin_r6](overnight_nov3/dabble_round_6/study_v1/historical_predictions.json.gz) | 5,172 | 932 | 0 / 0 | Excluded |
| [dabble16_single_r5](overnight_nov3/dabble16_round_5/reconciled/predictions.parquet) | 2,080 | 180 | 0 / 0 | Excluded |
| [native_gap_veto_r5](overnight_nov3/backtest_round_5/evaluation_v1/scored_rows.json) | 253 | 234 | 0 / 0 | Excluded |
| [dabble_gap_guard_r7](overnight_nov3/dabble_round_7/audit_v1/historical_choices.json.gz) | 2,278 | 316 | 0 / 0 | Excluded |
| [cbb_context_r6](overnight_nov3/gamelines_round_6/evaluation/predictions.parquet) | 938 | 213 | 0 / 0 | Excluded |
| [dabble16_overlay_r6](overnight_nov3/dabble16_round_6/article_completion/labels.json.gz) | 2,080 | 180 | 0 / 0 | Excluded |
| [cbb_assisted_r9](overnight_nov3/gamelines_round_9/evaluation_release/predictions.parquet) | 938 | 269 | 0 / 0 | Excluded |
| [nhl_shots_normal_r11](overnight_nov3/dabble16_round_11/shots_evaluation/normal_predictions.parquet) | 4,556 | 38 | 0 / 0 | Excluded |
| [nhl_shots_book_r11](overnight_nov3/dabble16_round_11/shots_evaluation/proxy_predictions.parquet) | 6,110 | 34 | 0 / 0 | Excluded |
| [native_nba_cutoff_r10](overnight_nov3/backtest_round_10/evaluation_v1/native_scored.json) | 99 | 77 | 0 / 0 | Excluded |
| [nhl_recent_normal_r13](overnight_nov3/dabble16_round_13/evaluation/normal_predictions.parquet) | 4,556 | 34 | 0 / 0 | Excluded |
| [nhl_recent_book_r13](overnight_nov3/dabble16_round_13/evaluation/proxy_predictions.parquet) | 6,110 | 34 | 0 / 0 | Excluded |
| [native_nba_minutes_r12](overnight_nov3/backtest_round_12/evaluation_v1/native_scored.json) | 99 | 102 | 0 / 0 | Excluded |
| [selected_native_nov5_r13](overnight_nov3/calibaudit_round_13/panels_final/selected_nov5.json) | 16 | 17 | 0 / 0 | Excluded |
| [selected_native_nov7_9_r13](overnight_nov3/calibaudit_round_13/panels_final/selected_nov7_9.json) | 2 | 4 | 0 / 0 | Excluded |
| [selected_native_nov6_12_r13](overnight_nov3/calibaudit_round_13/panels_final/selected_nov6_12.json) | 14 | 20 | 0 / 0 | Excluded |

The new independently checked native paper-panel audit preserves all 32 first-choice policy records across three scopes, 15 physical games and four selected PT slates. Its historical saved observations contain two binary wins and thirty pending records. The wins are different total rungs in ONE McNeese–North Texas game on ONE PT slate. No new forecast or sports outcome was created by this later independent audit. Each policy has only one resolved game; descriptive 95% Wilson lower bound 20.65%. The two chosen contracts are different targets, so their proper scores are not a controlled model comparison.

The selected scopes cover 8, 1 and 7 games; Minnesota overlaps the latter two, leaving 15 unique games. Five of those selected games also occur in the twelve-game opposing-moneyline shadow, which is overlap context and supplies no selected-policy cells. Cross-stream duplication is not exhaustively enumerated. Scope, recipe, policy, family, side and probability band stay separate.

All choices independently replay from the original scored candidate populations. Forecast/protocol locks, exact native ticker/event/strike, pregame forecast clocks and saved native grades bind. Sixteen original November 5 rows retain null model-version fields and their later linked-recipe witnesses; those witnesses do not repair historical publication lineage. No raw challenger is invented for CBB. Future panel states are historical as-of observations, not a claim about current games.

All 50 predecessor primary source hashes and the 587 inherited NBA chronology exclusions remain. Earlier NHL playing-time and NBA minutes challengers remain rejected. Three earlier sportsbook NHL events retain conflicting exact starts; complete PT-cohort intervals/counts stay null without dropping contracts. Historical training/source dates are never rewritten. The new native-panel sources explicitly use checked PT game-start slates, retaining issuance dates separately.

The latest coach denominator audit recovers unmatched and composite quote targets; it supplies no new probabilities or player calibration outcomes. Dabble native bookmaker identity checks add no complete entry/close pairs or US app offer certificates. Those owning-stream handoffs are contextual findings, not additional independently scored board sources here.

No measured 100x+ ticket cash probability, executable edge, positive independent CLV, actual ROI or stake rise follows. Existing panel owners, capture windows, builder certificate files and honest-selected-20261105-v3 ownership remain unchanged. Continue exact first choices on genuinely new offered-contract dates. Operational allocation is zero.

[Round 13 report](overnight_nov3/calibaudit_round_13/REPORT.md), [protocol](overnight_nov3/calibaudit_round_13/PROTOCOL.md), [all cells](overnight_nov3/calibaudit_round_13/evaluation/calibration_cells.csv.gz), [selected native panels](overnight_nov3/calibaudit_round_13/panels_final/summary.json), [independent panel verifier](overnight_nov3/calibaudit_round_13/panel_verification.json).

Earlier evidence and limitations remain in [round 12](overnight_nov3/calibaudit_round_12/REPORT.md) and the [slate-clock review](overnight_nov3/coach_round_12/REPORT.md).
