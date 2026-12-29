# Forward cohort: fwd_altcoef_ext

The prospective A1 coaching, A3 player-form and A4 matchup sample starts with the first captured slate, December 3, 2026. A snapshot is eligible only for decisions after its actual UTC `known_at` and before that slate's first tip. Bootstrap and later captures of the same slate are separate observations of inputs, not extra independent slates. Never backdate an observed value or fill missing fields from future observations. Preserve source and completeness checks.

Fit betas only after at least 30 distinct slates have been captured and the required inputs are adequately covered; freeze the fitted coefficients and feature definitions before scoring. The first look requires at least 150 eligible settled observations per test and prior registration in the look ledger. This note does not claim coverage, register a look, authorize an early fit, or change the frozen A2 experiment.
