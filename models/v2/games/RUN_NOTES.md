# Execution audit

- Read CONTRACT.md before implementation. Used game-line targets/output as explicitly requested by the user rather than the contract's player-prop targets.
- Initial training attempt failed before any holdout evaluation because a feature table duplicated the neutral-site column. Removed duplicate column; no metrics or tuning decisions were drawn from that failed attempt.
- The full evaluation selected families, pooling coefficients and betting thresholds before each respective holdout evaluation. NFL, NBA and NHL moneyline holdouts were each scored in that pass only.
- Source inspection found grossly malformed NBA spread/total values and NHL spread placeholders. Corrected fixed domain validation (not score-dependent). Recomputed only NBA/NHL spread/total pre-holdout evaluations, whose 2025-26 holdout odds do not exist. Moneyline and NFL holdout results were preserved. Valid nonzero NHL puck lines, previously overlooked alongside zero placeholders, were added.
- CLI `--leagues nba nhl --markets spreads totals` is the exact restricted correction run. It preserves already saved other markets. Bootstrap coefficient refits were made more efficient without changing the statistical procedure.
- Daily CLI for 2026-10-21 exited zero, writing 13 forecasts (11 NBA, 2 NHL); no NFL games were scheduled. Forecast probabilities and strict feature dates were checked.
- Final report generation summarizes saved evaluations and performs a synthetic same-date result-perturbation leakage test; it does not rescore the holdout.
