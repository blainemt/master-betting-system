# Quant equation tests, round 2

**Status: forward preregistration frozen; no round-2 outcome was scored.** The historical archive did not meet the joint data requirements for these two tests, so both equations are registered on new single-contract captures tipping on or after Dec 12, 2026 PT.

## Historical sample eligibility

Round 1 established that `k_legs` did not authenticate the reconstructed `model_p` as the model probability served at the historical decision. I followed the instruction to use the archived field instead: the current parquet has `model_p_raw`, game/event IDs, side-specific asks, and binary labels. A read-only schema pass found 59,874 rows outside the barred Nov 28–29 dates, including 12,046 with archived raw p in [0.70, 0.90). I did not read the `y` values.

That archive is not eligible for this paired test. The build script applies a later `serve_p_or_nan` function to `model_p_raw`; it does not establish that the result matches the historical served p. The archived raw field can be used as recorded, but its calibration as the served probability remains unverified. More importantly, `k_legs` does not retain a per-row settlement-availability timestamp, quote size/depth, or the NHL game score history required by the Skellam equation. The separate grade archives are batch-timestamped, with some grades arriving after a later day's freeze. The ask field therefore supports a descriptive ask baseline, but not an authenticated executable-ask ROI. This does not satisfy both equations' inputs and time-safe scoring requirements.

I also excluded player props because the look ledger already has a protected forward 70–90% player-prop recalibration cohort. The NBA team-total rows before Dec 18 PT and NCAAB team-total rows before Dec 17 PT are excluded to avoid known sealed windows. No output from a sealed cohort is used.

## Frozen equations and samples

| Equation | Target | Frozen sample | Family registration |
| --- | --- | --- | --- |
| Team hit-rate beta-binomial, prior mean = exact-side ask, fixed prior strength 20 | Team-total alternate contracts in NBA, NCAAB, NHL, NFL | New single-contract captures tipping on/after Dec 12 PT | Four sport-specific `team_total_alt` family IDs in `FROZEN_LOOKS.jsonl` |
| Independent Poisson score difference (Skellam) | NHL game-spread alternate contracts | New single-contract captures tipping on/after Dec 12 PT | `nhl|game_spread_alt|skellam_score_difference` |

These are separate equation families. Player props are out of scope. The negative-binomial player-tail idea is reserved under B6, and log-odds model/ask pooling was already tested; neither is reused. Full hypotheses, source fields, folds, gates, metrics, Holm family, fee treatment, and decision rule are in [PREREG_BETA_BINOMIAL.md](PREREG_BETA_BINOMIAL.md) and [PREREG_SKELLAM.md](PREREG_SKELLAM.md).

## Walk-forward scorer and gates

[score_forward.py](score_forward.py) accepts only the two declared CSV inputs and a closed manifest. It uses the archived `model_p_asof` value directly and never reconstructs it with a later serving function. It refuses missing or oversized inputs, non-round-2 or protected rows, parlay legs, late model/quote timestamps, ungraded/future settlements, rows inside known embargo windows, and incomplete manifests. It also requires strictly earlier PT tip dates and a settlement-availability timestamp before each decision; same-date outcomes cannot train that date's predictions.

Before any score is emitted, the team-total sample needs at least 500 paired legs, 100 games, and 30 PT dates; the NHL spread sample needs at least 300 paired legs, 75 games, and 30 PT dates. Both need complete settlement/exclusion manifests. ROI additionally needs at least 100 executable one-contract asks across 30 games. The frozen fee is `0.07*a*(1-a)`. If executable asks are absent, ROI is unavailable; no mid or opposite-side quote is substituted.

The scorer reports candidate-minus-model and candidate-minus-ask log-loss and Brier deltas with 10,000 game-cluster bootstrap intervals, game-cluster sign-flip p-values, and a single Holm family of 10 tests (eight proper-score comparisons plus two ROI tests). No sample CSV or closed manifest exists yet, so the scorer correctly refuses to score.

## Verification and freeze

Fourteen unit tests use fabricated rows only. They verify prior-date-only training, settlement-time gates, same-date non-leakage, same-game deduplication, exact-side beta-binomial arithmetic, Skellam side complements, sealed-cohort refusal, and gate refusal. `python3 score_forward.py --team-totals team_totals.csv --nhl-spreads nhl_spreads.csv --manifest manifest.json` returned `REFUSED: manifest is not present; forward sample is not closed`.

The preregistrations, scorer, tests, and five look registrations were committed before any round-2 settlement outcome was opened (`59f1fa75e`). A follow-up commit hardened the future-settlement gate and refreshed the registered scorer/test hashes (`59c6386f3`). This report is also committed with `--only`; nothing was pushed.

