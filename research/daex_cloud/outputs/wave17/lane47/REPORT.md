# Lane 47 — Independent synthetic regression of the Lane 46 pre-bet guard checklist

**Verdict: REPRODUCED** (all reported synthetic claims matched; **no disputed claim**).

All figures and examples below are **SYNTHETIC**. This is a research-only reimplementation and check. It does not use a live database, recorder, network, or real market data, does not place bets, and does not claim any real out-of-sample edge. Only `outputs/lane47/` was written. No dates were required; any synthetic date used would be on or before 2026-12-26, outside the holdout window.

## Method

- Reimplemented the checklist independently from the rules in the Lane 47 brief; no Lane 46 files were read or depended on.
- `guard_regression.py` implements:
  - `validate_stake` — finite positive numeric dollar stake; rejects bool, NaN, +/-inf, zero/negative, and non-numeric values including numeric and currency strings.
  - `validate_side` — YES player props require the exact string `YES *PROT`; plain `NO` is allowed; every near-miss is `REJECT_INVALID_SIDE`.
  - `validate_fill_fair` — both fill and fair must be present, numeric, finite, in `[0.60, 1.0]` with `.60` inclusive; below `.60` and missing values are rejected.
  - `validate_dabble_slip` — exactly 16 legs, each leg also validated.
  - `validate_kalshi_route` — validates legs and rejects routes over 16 legs in the Dabble-16 context.
  - `resolve_capped_player` — if the safer ceiling rung is at its exposure cap, chooses a different player's uncapped safer ceiling rung at the same ladder tier; if none exists returns `NO_BET`. Tighter rungs and other tiers are ignored.
- `guard_regression.py` builds deterministic synthetic cases and writes `results.json`.
- `test_guard_regression.py` contains 25 deterministic standard-library `unittest` tests.
- Python standard library only; LF endings; no `__pycache__` left behind.

### Assumptions recorded

1. `NO` legs do not require `*PROT`; the protection rule applies to YES player props.
2. Stakes are plain numeric dollar values: `25` passes, `"25"` / `"$25"` / `"25 USD"` are rejected as non-numeric types. No separate unit field is accepted.
3. Fill/fair are probabilities, so values above `1.0` are rejected as malformed; the specified floor is `.60` inclusive.
4. A "guard rejection matched" means the guard prevented the unsafe selection. Of the 27 guard cases, 25 return rejection codes and 2 are capped-player interventions (one same-tier player swap, one `NO_BET`); all 27 matched the intended guard behavior.

## Verified synthetic results

| Claim | Expected | Observed | Status |
|---|---|---|---|
| Valid Kalshi combos | 6/6 PASS | 6/6 PASS | Verified |
| Valid Dabble 16-leg slips | 6/6 PASS | 6/6 PASS | Verified |
| Guard rejections/interventions | 27/27 matched | 27/27 matched | Verified |
| Boundary cases (including all requested extras) | matched | 11/11 matched | Verified |
| Deterministic unit tests | 25 passing | 25/25 passing | Verified |
| Total synthetic case table | matched | 40/40 matched | Verified |

## Worked synthetic examples by sport

Each sport uses synthetic player names of the form `<SPORT> Synthetic Player NN`. No real players or games are referenced.

| Sport | Valid Kalshi combo example | Result | Valid Dabble slip example | Result |
|---|---|---|---|---|
| NBA | 2 legs: `NO` $10.00 fill/fair .60/.60; `YES *PROT` $11.00 .72/.72 | PASS | 16 legs: 6 `NO`, 10 `YES *PROT`; stakes $10–$25; leg 1 .60/.60, others .72/.72 | PASS |
| NFL | Same synthetic 2-leg pattern | PASS | Same synthetic 16-leg pattern | PASS |
| NHL | Same synthetic 2-leg pattern | PASS | Same synthetic 16-leg pattern | PASS |
| NCAAB | Same synthetic 2-leg pattern | PASS | Same synthetic 16-leg pattern | PASS |
| NCAAF | Same synthetic 2-leg pattern | PASS | Same synthetic 16-leg pattern | PASS |
| MLB | Same synthetic 2-leg pattern | PASS | Same synthetic 16-leg pattern | PASS |

## Requested boundary cases

| Boundary case | Expected | Observed | Match |
|---|---|---|---|
| Stake as numeric string `"25"` | Reject `REJECT_NON_NUMERIC_STAKE` | Rejected same code | Yes |
| Stake of `0` | Reject `REJECT_NONPOSITIVE_STAKE` | Rejected same code | Yes |
| Fill/fair exactly `.60` | Pass | Pass (`FILL_FAIR_OK` via leg) | Yes |
| Fill `.599` | Reject `REJECT_FILL_FAIR_BELOW_FLOOR` | Rejected same code | Yes |
| Fair `.599` | Reject `REJECT_FILL_FAIR_BELOW_FLOOR` | Rejected same code | Yes |
| Side `"YES "` with trailing space | Reject `REJECT_INVALID_SIDE` | Rejected same code | Yes |
| Lowercase suffix `"YES *prot"` | Reject `REJECT_INVALID_SIDE` | Rejected same code | Yes |
| Dabble 15 legs | Reject `REJECT_DABBLE_LEG_COUNT` | Rejected same code | Yes |
| Dabble 17 legs | Reject `REJECT_DABBLE_LEG_COUNT` | Rejected same code | Yes |
| Capped player, uncapped tighter-rung trap present | Switch to different player at same tier; never tighter rung | `SWITCH_PLAYER_SAME_TIER` to `NBA Synth Alternative`, tier `L2`, `safer_ceiling` | Yes |
| Dabble exactly 16 legs | Pass | Pass (NBA valid slip) | Yes |
| Missing fill or fair | Reject `REJECT_MISSING_FILL_FAIR` | Rejected same code | Yes |
| Capped player, no uncapped same-tier alternative | `NO_BET`, never tighter rung/tier | `NO_UNCAPPED_SAME_TIER_ALTERNATIVE` | Yes |

## Case table (synthetic)

| Case ID | Groups | Expected | Observed | Match |
|---|---|---|---|---|
| valid_kalshi_NBA | valid_kalshi | PASS | PASS | Yes |
| valid_kalshi_NFL | valid_kalshi | PASS | PASS | Yes |
| valid_kalshi_NHL | valid_kalshi | PASS | PASS | Yes |
| valid_kalshi_NCAAB | valid_kalshi | PASS | PASS | Yes |
| valid_kalshi_NCAAF | valid_kalshi | PASS | PASS | Yes |
| valid_kalshi_MLB | valid_kalshi | PASS | PASS | Yes |
| valid_dabble_NBA | valid_dabble, boundary | PASS | PASS | Yes |
| valid_dabble_NFL | valid_dabble | PASS | PASS | Yes |
| valid_dabble_NHL | valid_dabble | PASS | PASS | Yes |
| valid_dabble_NCAAB | valid_dabble | PASS | PASS | Yes |
| valid_dabble_NCAAF | valid_dabble | PASS | PASS | Yes |
| valid_dabble_MLB | valid_dabble | PASS | PASS | Yes |
| boundary_fill_fair_exactly_060_pass | boundary, valid | PASS | PASS | Yes |
| guard_stake_nan | guard | REJECT_NAN_STAKE | REJECT_NAN_STAKE | Yes |
| guard_stake_pos_inf | guard | REJECT_INF_STAKE | REJECT_INF_STAKE | Yes |
| guard_stake_neg_inf | guard | REJECT_INF_STAKE | REJECT_INF_STAKE | Yes |
| guard_stake_zero | guard, boundary | REJECT_NONPOSITIVE_STAKE | REJECT_NONPOSITIVE_STAKE | Yes |
| guard_stake_negative | guard | REJECT_NONPOSITIVE_STAKE | REJECT_NONPOSITIVE_STAKE | Yes |
| guard_stake_bool_true | guard | REJECT_BOOL_STAKE | REJECT_BOOL_STAKE | Yes |
| guard_stake_bool_false | guard | REJECT_BOOL_STAKE | REJECT_BOOL_STAKE | Yes |
| guard_stake_numeric_string | guard, boundary | REJECT_NON_NUMERIC_STAKE | REJECT_NON_NUMERIC_STAKE | Yes |
| guard_stake_none | guard | REJECT_NON_NUMERIC_STAKE | REJECT_NON_NUMERIC_STAKE | Yes |
| guard_stake_currency_string | guard | REJECT_NON_NUMERIC_STAKE | REJECT_NON_NUMERIC_STAKE | Yes |
| guard_side_lowercase_yes_prot | guard | REJECT_INVALID_SIDE | REJECT_INVALID_SIDE | Yes |
| guard_side_missing | guard | REJECT_INVALID_SIDE | REJECT_INVALID_SIDE | Yes |
| guard_side_mixed | guard | REJECT_INVALID_SIDE | REJECT_INVALID_SIDE | Yes |
| guard_side_trailing_ws_protected | guard | REJECT_INVALID_SIDE | REJECT_INVALID_SIDE | Yes |
| guard_side_unprotected_yes | guard | REJECT_INVALID_SIDE | REJECT_INVALID_SIDE | Yes |
| guard_side_lowercase_prot_suffix | guard, boundary | REJECT_INVALID_SIDE | REJECT_INVALID_SIDE | Yes |
| guard_side_yes_trailing_space | guard, boundary | REJECT_INVALID_SIDE | REJECT_INVALID_SIDE | Yes |
| guard_fill_missing | guard | REJECT_MISSING_FILL_FAIR | REJECT_MISSING_FILL_FAIR | Yes |
| guard_fair_missing | guard | REJECT_MISSING_FILL_FAIR | REJECT_MISSING_FILL_FAIR | Yes |
| guard_fill_599 | guard, boundary | REJECT_FILL_FAIR_BELOW_FLOOR | REJECT_FILL_FAIR_BELOW_FLOOR | Yes |
| guard_fair_599 | guard, boundary | REJECT_FILL_FAIR_BELOW_FLOOR | REJECT_FILL_FAIR_BELOW_FLOOR | Yes |
| guard_dabble_15_legs | guard, boundary | REJECT_DABBLE_LEG_COUNT | REJECT_DABBLE_LEG_COUNT | Yes |
| guard_dabble_17_legs | guard, boundary | REJECT_DABBLE_LEG_COUNT | REJECT_DABBLE_LEG_COUNT | Yes |
| guard_kalshi_route_17_dabble16_context | guard | REJECT_KALSHI_ROUTE_OVER_16_DABBLE_CONTEXT | REJECT_KALSHI_ROUTE_OVER_16_DABBLE_CONTEXT | Yes |
| guard_capped_player_swap_same_tier | guard, boundary | SWITCH_PLAYER same tier safer ceiling | `SWITCH_PLAYER_SAME_TIER` to NBA Synth Alternative, L2 | Yes |
| guard_capped_no_same_tier_alt_no_tighter_drop | guard | NO_BET | `NO_UNCAPPED_SAME_TIER_ALTERNATIVE` | Yes |
| guard_non_core_sport_soccer | guard | REJECT_UNSUPPORTED_SPORT | REJECT_UNSUPPORTED_SPORT | Yes |

## Verified vs hypothesized

- **Verified (synthetic):** the reimplemented checklist accepts the 6 synthetic valid Kalshi combos and 6 synthetic valid 16-leg Dabble slips, rejects or reroutes all 27 synthetic guard cases as specified, handles all 11 boundary cases, and passes 25 deterministic unit tests. `results.json` is reproducible byte-for-byte in content from the script.
- **Hypothesized / not tested:** that the real Lane 46 implementation is exactly the same internal logic or accepts the same edge representations (only its reported behavior was re-tested); that these rules prevent real-world losses or create positive expected value; that real market fill/fair distributions behave like `.60` synthetic fixtures. No claim of real out-of-sample performance is made.

## Preregistered next step (strictly out-of-sample scoring)

Before looking at any held-out results, freeze this checklist and score it on a later, **strictly out-of-sample synthetic holdout** generated after this report, with dates outside the current holdout window and without changing thresholds or rules. Primary endpoint: 100% match on a preregistered test set that includes at least 50 guard cases and 20 valid slips/combos per core-six sport, with every case labeled in advance. Any rule mismatch, any acceptance of malformed stake/side/fill-fair/Dabble leg count, or any capped-player fallback to a tighter rung counts as a failure; a single failure means the guard checklist is not deployable. This proposed holdout is descriptive synthetic validation only, not evidence of real betting edge, and nothing goes live without Blaine's approval.

## Deliverables

- `outputs/lane47/guard_regression.py`
- `outputs/lane47/test_guard_regression.py` — 25 deterministic tests, all passing
- `outputs/lane47/results.json`
- `outputs/lane47/REPORT.md`
