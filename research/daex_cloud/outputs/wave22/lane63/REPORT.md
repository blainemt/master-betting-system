# Lane 63 — Synthetic placement-path tests for timing and pre-bet guards

**All cases and every metric in this report are SYNTHETIC.** Research only. No real market data is used. No bets, no live database access, and no real out-of-sample edge is claimed. This synthetic suite cannot establish a real out-of-sample edge. Nothing goes live without Blaine's approval.

## Live placement path check

**No live placement path exists.** `placement_path_timing.py` is paper-only (`PLACEMENT_MODE = "PAPER_ONLY"`, `LIVE_PLACEMENT_PATH = False`), has no network, database, subprocess, or order-placement calls, and returns only PAPER_PASS or PAPER_REJECT. It does not import earlier lane files and uses no real market data.

## Suite checks: **PASS**

| Check | Result | Detail |
|---|---|---|
| core_six_valid_controls_pass | PASS | core_sports=6 |
| reject_soccer_tennis_ufc | PASS | SOC/TENNIS/UFC rejected |
| reject_holdout_dates | PASS | 2026-12-28..2027-02-25 rejected |
| reject_post_ceiling_dates_allow_dec26 | PASS | Dec27+ rejected; Dec26 passes |
| feature_strictly_before_quote_only | PASS | 1us-before passes; equal and later rejected |
| feature_missing_or_invalid_rejected | PASS | missing/invalid feature timestamps rejected |
| cross_cases_timing_only_and_guard_only | PASS | timing-fail/all-else-pass and timing-pass/guard-fail both isolated |
| reject_stake_nan_inf | PASS | NaN/inf rejected |
| reject_stake_zero_negative | PASS | zero/negative rejected |
| reject_stake_bool | PASS | bool stakes rejected |
| reject_stake_missing | PASS | missing stakes rejected |
| reject_stake_non_numeric | PASS | non-numeric stakes rejected |
| positive_finite_numeric_stake_passes | PASS | positive dollar stakes pass |
| reject_side_lowercase | PASS | yes/no rejected |
| reject_side_missing | PASS | missing side rejected |
| reject_side_mixed | PASS | mixed-case side rejected |
| reject_side_whitespace | PASS | whitespace side rejected |
| exact_uppercase_yes_no_only | PASS | YES/NO pass; unknown side fails |
| reject_yes_player_prop_missing_prot | PASS | missing *PROT rejected |
| reject_yes_player_prop_inexact_prot | PASS | non-exact *PROT rejected |
| prot_only_required_for_yes_player_props | PASS | exact *PROT passes; not required for NO/non-player |
| fill_fair_060_inclusive_passes | PASS | 0.60 inclusive passes |
| reject_fill_fair_below_060 | PASS | below 0.60 rejected |
| reject_fill_fair_missing | PASS | missing fill/fair rejected |
| reject_fill_fair_invalid | PASS | invalid fill/fair rejected |
| dabble_exactly_16_legs | PASS | 16 pass; other counts rejected |
| reject_kalshi_over16_in_dabble_context | PASS | context-only Kalshi >16 guard |
| kalshi_requires_protected_picks_enabled | PASS | disabled Protected Picks rejected |
| capped_safer_rung_same_tier_different_player | PASS | same-tier switch passes; same-player, tighter, tier-change rejected |
| reject_invalid_route_legs_non_synthetic | PASS | route/legs/label guards |
| no_live_placement_path | PASS | paper-only checker; no order path |
| grid_passes_have_no_reasons_and_obey_timing_guards | PASS | pass_reason_violations=0; guard_violations=0 |
| grid_rejects_have_reasons | PASS | missing_reason_violations=0 |
| grid_has_timing_fail_and_timing_pass_guard_fail_cases | PASS | timing_only=True; guard_only=True |
| grid_per_sport_partition_no_pooling | PASS | violations=0 |

## Timing and pre-bet guards enforced

- Feature timing: usable only when `feature_timestamp < quote_timestamp` strictly. Equal timestamps, later timestamps, missing timestamps, and invalid timestamps are rejected.
- Stakes must be positive finite numeric dollars; NaN, inf, zero, negative, bool, missing, and non-numeric stakes are rejected.
- Side must be exactly uppercase `YES` or `NO`; lowercase, missing, mixed, whitespace, and invalid sides are rejected. Every valid YES player prop requires the exact tag `*PROT`.
- Fill/fair must be present, finite, valid, and at least 0.60; 0.60 inclusive passes and below 0.60 is rejected.
- Dabble slips must be exactly 16 legs; Kalshi routes require Protected Picks enabled; Kalshi over 16 legs is rejected in the Dabble-16 context.
- If a safer ceiling rung is at its exposure cap, switch to a different player at the same ladder tier; same-player selection and dropping to a tighter rung are rejected.
- Core six sports only, separately analyzed with no pooling: NBA, NFL, NHL, NCAAB, NCAAF, MLB. Soccer, tennis, and UFC are rejected. Synthetic dates stay on/before 2026-12-26; dates inside 2026-12-28..2027-02-25 or after 2026-12-26 are rejected.
- The shelved slow-price idea is skipped. No actual bets, Kalshi combo tickets, or Dabble slips are constructed or submitted; no network or database is called.

## Counts overall and by sport (synthetic)

| Scope | Total cases | PAPER_PASS | PAPER_REJECT | Pass rate |
|---|---:|---:|---:|---:|
| **Overall** | 66 | 24 | 42 | 36.4% |
| NBA | 11 | 4 | 7 | 36.4% |
| NFL | 11 | 4 | 7 | 36.4% |
| NHL | 11 | 4 | 7 | 36.4% |
| NCAAB | 11 | 4 | 7 | 36.4% |
| NCAAF | 11 | 4 | 7 | 36.4% |
| MLB | 11 | 4 | 7 | 36.4% |

Each sport has 11 synthetic cases: 4 valid controls, 3 timing-fail cases where all other guards pass, and 4 timing-pass cases where a guard fails. Timing-fail cases are equal, after, and missing feature timestamps; guard-fail cases cover the pre-bet guards and date ceilings.

## Rejection reasons observed in the synthetic grid

| Reason code | Count |
|---|---:|
| capped_safer_rung_same_player | 1 |
| capped_safer_rung_tier_changed | 1 |
| dabble_legs_not_16 | 1 |
| dropped_to_tighter_rung | 1 |
| feature_after_quote | 6 |
| feature_equal_to_quote | 6 |
| feature_timestamp_missing | 6 |
| fill_fair_below_0.60 | 1 |
| fill_fair_invalid | 1 |
| fill_fair_missing | 1 |
| kalshi_over_16_legs_in_dabble16_context | 1 |
| post_synthetic_ceiling_date | 1 |
| prohibited_holdout_date | 1 |
| prot_missing | 1 |
| prot_not_exact | 1 |
| protected_picks_disabled | 1 |
| side_lowercase | 1 |
| side_missing | 1 |
| side_mixed | 1 |
| side_whitespace | 1 |
| stake_bool | 1 |
| stake_missing | 1 |
| stake_nan_inf | 2 |
| stake_non_numeric | 1 |
| stake_non_positive | 2 |

## Method and scope

`guard_cases.csv` records every synthetic case with quote/feature timestamps, all guard inputs, row status, and rejection reasons. `placement_path_timing.py` never places a bet or calls a network or database. This is a synthetic guard and timing regression only; it cannot establish a real out-of-sample edge, and any live change requires Blaine's approval.
