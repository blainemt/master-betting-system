# CLA-589 — Umpire called-strike tendency and core-6 analogs

Synthetic research prototype. Research only. No bets are placed. No real out-of-sample edge is claimed. Every rate, share, delta, and hit rate below is synthetic.

Schema `daex.shadow.official_tendency.v1`. Decision time is America/New_York. The last eligible synthetic date is 2026-12-26. 2026-12-27 is `after_synthetic_cutoff`. The holdout window 2026-12-28 through 2027-02-25 inclusive is not scored. Dates after 2027-02-25 are `not_pre_holdout`.

## Decision

The feature is a shadow diagnostic for all six sports. It is not a candidate leg filter, and it is never a veto.

Mapped |delta_hit| is capped by a sport ceiling, and every ceiling in this prototype is below the 0.01 filter floor (MLB 0.005, NHL and NCAAF 0.006, NFL and NCAAB 0.007, NBA 0.008). `filter_unlocked` stays false. MLB also sets `hard_never_veto`. An unassigned official returns a null feature and does not impute a rate and does not veto. A sample under 80 trials is `low_history` and is still returned.

`classify_feature` would return `candidate_filter` only if |delta_hit| is at least 0.01, `filter_unlocked` is true, and `hard_never_veto` is not set. The builder does not open that lock. With these ceilings the mapped shift cannot reach 0.01 anyway.

## Analog table

Same shrinkage object on every sport: `(strict_calls + prior * kappa) / (trials + kappa) - prior`, then a hit-probability clip. The marginal event differs. Priors, kappas, and ceilings are hypothesized.

| Sport | Official | Marginal event | Strict outcome | Prior | Kappa | Ceiling | Role |
| --- | --- | --- | --- | --- | --- | --- | --- |
| NBA | officiating crew | rim-attack foul vs play-on | shooting foul | 0.185 | 800 | 0.008 | shadow_diagnostic |
| NFL | officiating crew | borderline contact | DPI or holding (not roughing) | 0.11 | 400 | 0.007 | shadow_diagnostic |
| NHL | referee pair | marginal stick or holding | minor penalty | 0.22 | 500 | 0.006 | shadow_diagnostic |
| NCAAB | officiating crew | block/charge | offensive charge | 0.46 | 900 | 0.007 | shadow_diagnostic |
| NCAAF | officiating crew | borderline contact | DPI or holding (targeting excluded) | 0.10 | 500 | 0.006 | shadow_diagnostic |
| MLB | plate umpire | shadow-zone taken pitch | called strike | 0.47 | 250 | 0.005 | shadow_diagnostic |

NCAAB is not a copy of the NBA foul rate. NCAAF does not use targeting (rare, and an ejection rather than an ordinary hit-probability tendency). NFL roughing is not the primary event. NHL is scored on the referee pair. MLB zone composition uses heart, shadow, chase, and waste, including swings. Called-strike trials use only shadow-zone pitches with `swing is False` and a call of strike or ball.

Affected legs, if the feature were ever priced, would be: NBA player points, free throws, and team total; NFL pass yards and team total; NHL power-play points, goalie saves-against, and team total; NCAAB player points and team total; NCAAF pass yards and team total; MLB pitcher strikeouts and the under on the game total. This prototype does not price those legs.

## Verified

These checks are arithmetic or rule checks inside this prototype and its unit tests. They are not estimates from a market.

- Shrinkage. `k=8`, `n=10`, prior `0.47`, kappa `250` returns `0.482692`, closer to the prior than the raw rate `0.80`. `n=0` returns the prior `0.47`.
- Extreme clip. `k=6700`, `n=10000`, kappa `250` shrinks to `0.665122` (rate delta `0.195122`). The run shift clips to `-0.3`. The under-total `delta_hit` clips to `0.005`. The strikeout shift clips to `+0.15` and its hit-probability shift clips to `0.005`. `filter_candidate` stays false and `veto` stays false.
- Sign map. A positive called-strike delta lowers expected runs and raises the under-total hit probability, and it raises expected strikeouts. `+0.04` maps to `-0.30` runs and `+0.005` under-total hit probability before any further sample noise. The `0.30` run figure is the lane brief's stated ceiling for a fully unpriced umpire effect on a roughly 95.5% tail (half a point). This file checks the translation and the clip. It does not re-measure that 0.30-run magnitude.
- Filter comparison. All six ceilings are below `0.01`. Worked examples and the 26-day walk stay under the floor, so the emitted role is `shadow_diagnostic`.
- Predicate. `classify_feature(0.02, filter_unlocked=True, hard_never_veto=False)` is `candidate_filter`. The same call with the lock closed, with `hard_never_veto`, or with `|delta_hit| < 0.01`, stays `shadow_diagnostic`. MLB stays shadow even if the unlock flag is forced, because `hard_never_veto` is set and because the ceiling is `0.005`.
- Calendar. `2026-12-27T04:30:00Z` is still 2026-12-26 Eastern and is eligible. `2026-12-27T05:00:00Z` is 2026-12-27 00:00 Eastern and is `after_synthetic_cutoff`, which is not the holdout. Holdout rows and an `as_of` inside 2026-12-28 through 2027-02-25 are rejected. An `as_of` after 2027-02-25 is `as_of_not_pre_holdout`. Invalid `as_of` text raises. A rejected feature does not veto.
- Row hygiene. Unknown zones, swings that are not real bools, missing calls on taken shadow pitches, non-core sports (soccer, tennis, UFC), other officials, and non-MLB rows do not enter the MLB means. Swings stay in the zone composition. Rounded zone shares sum to 1. `strict_call` must be a bool. NCAAF `targeting` is `excluded_event`. NFL `roughing` is `wrong_event`.
- Slip and rung guards, also synthetic and unpriced. Kalshi keeps Protected Picks on, and every YES player prop ticker must contain case-sensitive `*PROT` (`*prot` fails; NO props do not need the marker). Stakes are positive USD with at most two decimal places. Contract, share, and non-USD stakes fail. A Dabble slip must have exactly 16 legs. If the selected player's safer-rung stake would pass the hypothesized `$50` exposure cap, the action switches to another eligible player on that same safer rung. If none is available, the action stops with `exposure_cap_no_substitute` and `do_not_drop_rung`. The tendency feature does not change the rung.

## Hypothesized

Not measured on games, officials, or prices:

- Called-strike prior `0.47` and kappa `250`. Zone priors `0.28 / 0.36 / 0.24 / 0.12` and zone kappa `200`.
- Run scale `7.5` runs per unit called-strike delta, run cap `±0.30`, strikeout scale `3.75`, strikeout cap `±0.15`, and the half-point tail cap `0.005`.
- Analog mechanisms, priors, kappas, and ceilings in the table above. A hypothesized full move is a `0.05` shrunk rate gap, scaled into that sport's ceiling.
- `low_history` below 80 trials. Exposure cap `$50`. Log-loss promotion threshold `0.002` per leg, four trailing weeks, and 30 officials with `n_eff >= kappa` (`n_eff` is the official's own trial count).
- The walk-forward data-generating process below. It is a fixed illustration, not a fit.

Worked synthetic examples of those formulas (not game samples):

| Sport | k | n | Shrunk rate | Rate delta | delta_hit |
| --- | --- | --- | --- | --- | --- |
| NBA | 20 | 40 | 0.2 | 0.015 | 0.0024 |
| NFL | 8 | 40 | 0.118182 | 0.008182 | 0.001145 |
| NHL | 15 | 50 | 0.227273 | 0.007273 | 0.000873 |
| NCAAB | 30 | 60 | 0.4625 | 0.0025 | 0.00035 |
| NCAAF | 6 | 40 | 0.103704 | 0.003704 | 0.000444 |
| MLB | 8 | 10 | 0.482692 | 0.012692 | 0.001587 |

## Synthetic pre-holdout walk-forward

This run is not the holdout test. It uses only 2026-12-01 through 2026-12-26 (26 days). Holdout rows, 2026-12-27 rows, and non-core rows are not generated (`leaked_rows_included` is 0).

For day index `i`, trials are `30 + (i % 5) * 40` and the raw called-strike rate is `0.47 + ((i % 6) - 2) * 0.03`. Pitches are shadow-zone taken pitches at 16:00 Eastern. `as_of` is 18:00 Eastern the same day. The lattice draw is `u = ((i * 17 + 3) % 100) / 100`. A quote-only baseline marks a hit when `u < 0.955`. The tendency marks a hit when `u < 0.955 + delta_hit`. The lattice was not tuned to separate.

Synthetic results:

- `n_days` 26, all `window=ok`, `filter_candidate_count` 0.
- `max_abs_delta_hit` `0.004219`. `mean_delta_hit` `0.000273`.
- 13 days have a positive `delta_hit` and 13 do not.
- `days_hit_changed_vs_quote` is 0. Every lattice `u` in this sequence is at most `0.94`, so both groups have synthetic hit rate `1.0`.
- `lattice_separates_hits` is false. The common hit rate is the lattice, not an umpire edge.

## Preregistered walk-forward plan

Status: `not_executed`. Do not score 2026-12-28 through 2027-02-25 in this prototype.

When a later study is allowed to open that window, score incremental log loss per leg against a quote-only baseline. The treatment adds the shrunk official delta as a logit offset capped at that sport's ceiling. Promote a sport from `shadow_diagnostic` to `candidate_filter` only if all of the following hold:

- Treatment log loss improves by at least `0.002` per leg.
- The improvement is positive in each of the last 4 weeks.
- The realized absolute mean residual does not exceed that sport's ceiling.
- At least 30 officials have `n_eff >= kappa`.

Otherwise the sport stays a shadow diagnostic and still does not veto. MLB keeps `hard_never_veto` even if the log-loss gate were passed. Thresholds in this plan are preregistered. They were not estimated from holdout rows, because those rows were not used.

## What this file will not do

It will not place a bet, print a secret, read a live database, or treat a synthetic hit rate as an edge. Kalshi combos in any downstream slip keep Protected Picks enabled. Dabble slips stay at exactly 16 legs. Stakes stay in dollars. A capped safer rung switches players instead of dropping to a tighter rung.
