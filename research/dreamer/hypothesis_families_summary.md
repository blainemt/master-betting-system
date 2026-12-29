# ROI-per-Hypothesis-Family Ledger — Summary

Generated: 2026-12-28T02:35:50-0800 | as_of 2026-12-28 (holdout max_date <= 2026-12-26)
Read-only sources: experiment_log.jsonl, queue.json, master-audit seed, recent report JSONs. No SQLite opened.

Families: 14 | DOUBLE_DOWN: 0 | WATCH: 7 | DEPRIORITIZE: 3 | RETIRED: 4 | promoted to paper: 2
Experiment log rows (14d): 23395 across 229 studies (invalid_fee rows: 1798).
Agent37 tracked spend (recent run summaries): $0.0654 across 1 batches; local CPU cost $0.

| Family | Versions | Dead-end rate | Best fwd t | Best fwd EV | Flag | Promoted | Action |
|---|---:|---:|---:|---:|---|---|---|
| positive_correlation_stacks | 2945 | 0.97 | 2.14 | +0.071 | WATCH | no | watch: keep small; only test cheap variants that add new data |
| in_game_live_markets | 274 | 0.88 |  |  | DEPRIORITIZE_NOTHING_BURGER | yes | deprioritize: freeze routine variants; compute migrates to contrarian backlog |
| longshot_right_tail | 21 | 0.33 |  |  | WATCH | no | watch: keep small; only test cheap variants that add new data |
| other_research | 19071 | 0.95 |  |  | DEPRIORITIZE_NOTHING_BURGER | yes | deprioritize: freeze routine variants; compute migrates to contrarian backlog |
| prop_markets_alt_lines | 266 | 0.74 |  | +0.042 | WATCH | no | watch: keep small; only test cheap variants that add new data |
| environment_injury_schedule | 616 | 0.47 |  |  | WATCH | no | watch: keep small; only test cheap variants that add new data |
| bankroll_kelly_compounding | 57 | 0.51 |  |  | WATCH | no | watch: keep small; only test cheap variants that add new data |
| ml_feature_models | 188 | 0.68 |  |  | WATCH | no | watch: keep small; only test cheap variants that add new data |
| game_lines_spread_total | 34 | 0.82 |  |  | DEPRIORITIZE_NOTHING_BURGER | no | deprioritize: freeze routine variants; compute migrates to contrarian backlog |
| goalie_fatigue_alt_totals | 5 | 1.00 |  |  | WATCH | no | watch: keep small; only test cheap variants that add new data |
| 1q_1h_mispricing | 227 | 0.97 | 1.10 | +0.028 | RETIRED_DEAD_END | no | retire: no new variants; archive family and reallocate compute |
| microstructure_rfq_timing | 907 | 0.86 |  |  | RETIRED_DEAD_END | no | retire: no new variants; archive family and reallocate compute |
| matchup_dominant_side | 282 | 0.89 |  |  | RETIRED_DEAD_END | no | retire: no new variants; archive family and reallocate compute |
| calibration_probability_models | 1048 | 0.90 |  | -0.021 | RETIRED_DEAD_END | no | retire: no new variants; archive family and reallocate compute |
