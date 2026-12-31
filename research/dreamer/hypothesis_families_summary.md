# ROI-per-Hypothesis-Family Ledger — Summary

Generated: 2026-12-30T02:45:44-0800 | as_of 2026-12-30 (holdout max_date <= 2026-12-26)
Read-only sources: experiment_log.jsonl, queue.json, master-audit seed, recent report JSONs. No SQLite opened.

Families: 14 | DOUBLE_DOWN: 0 | WATCH: 6 | DEPRIORITIZE: 4 | RETIRED: 4 | promoted to paper: 2
Experiment log rows (14d): 24518 across 284 studies (invalid_fee rows: 1798).
Agent37 tracked spend (recent run summaries): $0.0654 across 1 batches; local CPU cost $0.

| Family | Versions | Dead-end rate | Best fwd t | Best fwd EV | Flag | Promoted | Action |
|---|---:|---:|---:|---:|---|---|---|
| positive_correlation_stacks | 3157 | 0.97 | 2.14 | +0.071 | WATCH | no | watch: keep small; only test cheap variants that add new data |
| in_game_live_markets | 278 | 0.88 |  |  | DEPRIORITIZE_NOTHING_BURGER | yes | deprioritize: freeze routine variants; compute migrates to contrarian backlog |
| other_research | 19118 | 0.95 |  |  | DEPRIORITIZE_NOTHING_BURGER | yes | deprioritize: freeze routine variants; compute migrates to contrarian backlog |
| prop_markets_alt_lines | 292 | 0.77 |  | +0.042 | WATCH | no | watch: keep small; only test cheap variants that add new data |
| environment_injury_schedule | 631 | 0.48 |  |  | WATCH | no | watch: keep small; only test cheap variants that add new data |
| bankroll_kelly_compounding | 74 | 0.62 |  |  | WATCH | no | watch: keep small; only test cheap variants that add new data |
| longshot_right_tail | 44 | 0.68 |  |  | WATCH | no | watch: keep small; only test cheap variants that add new data |
| ml_feature_models | 220 | 0.72 |  |  | DEPRIORITIZE_NOTHING_BURGER | no | deprioritize: freeze routine variants; compute migrates to contrarian backlog |
| game_lines_spread_total | 36 | 0.83 |  |  | DEPRIORITIZE_NOTHING_BURGER | no | deprioritize: freeze routine variants; compute migrates to contrarian backlog |
| goalie_fatigue_alt_totals | 12 | 1.00 |  |  | WATCH | no | watch: keep small; only test cheap variants that add new data |
| 1q_1h_mispricing | 265 | 0.97 | 1.10 | +0.028 | RETIRED_DEAD_END | no | retire: no new variants; archive family and reallocate compute |
| microstructure_rfq_timing | 922 | 0.86 |  |  | RETIRED_DEAD_END | no | retire: no new variants; archive family and reallocate compute |
| matchup_dominant_side | 669 | 0.96 |  |  | RETIRED_DEAD_END | no | retire: no new variants; archive family and reallocate compute |
| calibration_probability_models | 1378 | 0.93 |  | -0.021 | RETIRED_DEAD_END | no | retire: no new variants; archive family and reallocate compute |
