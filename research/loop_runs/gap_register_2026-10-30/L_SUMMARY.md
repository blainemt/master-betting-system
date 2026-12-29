# Wave L — leg-probability floor guard, 2026-10-30

Implemented a reusable, default-ON builder risk policy. **No model or selection-rule promotion; no live builder wired.** Shared owners must review/apply `L_SHARED_HOOK.diff`; ad-hoc builders must import the guard. No existing frozen list or real bet was rewritten. No commit, push, network, authenticated/paid call, bet, routine edit or process action.

The 60% threshold is the owner-requested limit on payout chasing. It is **not validated as improving accuracy or profit**. On the held-out date it reduced retained leg hit rate. A probability floor cannot repair overconfident 60%+ legs, correlated games, missing injury inputs, wrong payouts or untested first-quarter projections.

| Item | n / games / PT dates | Metric and 95% game-cluster CI | ECE before → after | Decision/status |
|---|---|---|---|---|
| Immutable pregame list audit | 782/47/2026-10-21, 2026-10-22, 2026-10-28, 2026-10-29 | Overall hit 76.34% [71.71%, 80.38%] | 4.86% → 3.92% | Historical diagnostic; differing selected cohorts |
| Earlier development, 60% filter | 689/35/2026-10-21, 2026-10-22, 2026-10-28; retained 621 | Hit 78.37% → 80.52%; paired change CI [0.24%, 4.87%] | 4.73% → 4.05% | Development only |
| Later test, 60% filter | 93/12/2026-10-29; retained 78 | Hit 61.29% → 58.97%; paired change CI [-7.90%, 0.81%] | 14.93% → 12.78% | FAIL: selection noninferiority not established |
| Below 60%, pooled | 83/17/2026-10-21, 2026-10-22, 2026-10-28, 2026-10-29 | Hit 61.45% [47.83%, 76.06%] | 12.86% → excluded | Descriptive only |
| At least 60%, pooled | 699/44/2026-10-21, 2026-10-22, 2026-10-28, 2026-10-29 | Hit 78.11% [73.84%, 81.95%] | 3.92% → unchanged on same legs | Descriptive only |
| Same-cohort probability comparison | All retained rows above | Brier gain 0 [0, 0]; log-loss gain 0 [0, 0] | Unchanged on common cohort | FAIL: both improvement CIs include zero; incumbent unchanged |
| Guard library | 12 unit tests; no outcome promotion cohort | Rejects Clippers Model .30; default floor .60 DK/Kalshi; all tests pass | Not applicable | READY TO IMPORT; LEG_FLOOR_GUARD=0 rolls back |
| Removal counterfactual | 6 complete archived slips/recommendations, Oct29; one connected game cluster | All 6 lose before/after; 0 legs removed; hit gain 0pp [0, 0] | Not applicable | Descriptive, degenerate CI; no evidence of benefit |
| Replacement/payout counterfactual | No certified complete as-of replacement pool with contemporaneous repricing | Not identified | Not applicable | INCOMPLETE DATA: no payout or replacement ROI claim |

Chronological selection: preregistered candidates .50/.60/.70/.80, minimum 30 retained legs/5 development games. Development chose 0.8. Its test result is 9/11 across only two games (81.82%; CI 75.00–85.71%). This does not certify 80%, and the requested 60% policy was not retuned to that result. Archived outcomes were already exposed to prior repo research: this is a chronological diagnostic, not a newly untouched holdout. Exact current-served incumbent provenance/top-N noninferiority is not certified.

## Model buckets

| Cohort | Model bucket | n | Games | Hit rate | 95% game-cluster CI |
|---|---|---:|---:|---:|---|
| development | 0-0.6 | 68 | 13 | 58.82% | [43.55%, 75.86%] |
| development | 0.6-1.01 | 621 | 32 | 80.52% | [76.21%, 84.18%] |
| development | 0.6-0.7 | 198 | 24 | 62.12% | [55.20%, 69.77%] |
| development | 0.7-0.8 | 140 | 30 | 87.86% | [82.14%, 93.38%] |
| development | 0.8-0.85 | 83 | 22 | 86.75% | [78.95%, 95.00%] |
| development | 0.85-1.01 | 200 | 25 | 91.00% | [86.98%, 94.77%] |
| test | 0-0.6 | 15 | 4 | 73.33% | [50.00%, 90.91%] |
| test | 0.6-1.01 | 78 | 12 | 58.97% | [43.75%, 69.05%] |
| test | 0.6-0.7 | 34 | 9 | 47.06% | [21.74%, 68.29%] |
| test | 0.7-0.8 | 33 | 10 | 63.64% | [51.52%, 76.67%] |
| test | 0.8-0.85 | 6 | 2 | 66.67% | [50.00%, 75.00%] |
| test | 0.85-1.01 | 5 | 2 | 100.00% | [100.00%, 100.00%] |
| all | 0-0.6 | 83 | 17 | 61.45% | [47.83%, 76.06%] |
| all | 0.6-1.01 | 699 | 44 | 78.11% | [73.84%, 81.95%] |
| all | 0.6-0.7 | 232 | 33 | 59.91% | [52.75%, 67.11%] |
| all | 0.7-0.8 | 173 | 40 | 83.24% | [76.41%, 89.18%] |
| all | 0.8-0.85 | 89 | 24 | 85.39% | [77.78%, 93.33%] |
| all | 0.85-1.01 | 205 | 27 | 91.22% | [87.29%, 94.97%] |

## More/Less reliability

ECE values below are on the before/after selected populations, not a probability recalibration. All occupied deciles (including predictions, observations and n) are saved in `L_RESULTS.json` for development, test and pooled cohorts. Empty deciles contain no evidence.

| Sport / call, held-out Oct29 | n before → after | ECE before → after |
|---|---:|---:|
| nba More | 19 → 18 | 13.73% → 12.12% |
| nba Less | 13 → 9 | 12.00% → 10.29% |
| nfl More | 10 → 10 | 15.50% → 15.50% |
| nfl Less | 6 → 6 | 43.93% → 43.93% |
| nhl More | 6 → 0 | 37.45% → — |
| nhl Less | 39 → 35 | 27.40% → 28.78% |

CFB and NBA 1Q have zero qualifying rows in this cohort. Neither receives a calibration pass. The saved 1Q report labels its probabilities retrospective and its cited grades unresolved; it cannot validate a production floor. NFL shares the same standard and has only 16 held-out rows here.

## Coverage and counterfactual limitations

`L_INVENTORY.json` inventories 298 receipt, slip, grade and frozen-list files with hashes and outcome/model-field counts. Main analysis reads `data/master.db` using `file:...?mode=ro`, joins immutable snapshot rows to binary grades, excludes exact void-row indexes, requires explicit model source and snapshot creation before kickoff, and retains the earliest graded snapshot per date/game/player/market/line/side. Exclusions: `{'not_certified_model_source': 142, 'not_binary_final': 48, 'void_row': 237, 'duplicate_later_snapshot': 1015, 'slip_incomplete_or_no_model': 5}`. No grade or snapshot was changed. Historical snapshots use the model served then, not a replay of today's incumbent.

Coverage of other graded sources (kept separate from the primary list cohort):

| Source | Usable legs / games | Hit rate and 95% CI | Limitation |
|---|---:|---|---|
| Oct28 saved Kalshi entry-leg grades | 54 / 6 | 98.15% [94.34%, 100.00%] | Entry-leg repetitions retained; includes just-started receipt cohort, not certified strict pregame; missing-model/live rows excluded |
| Oct29 saved Model grades | 202 / 16 | 72.28% [60.49%, 81.44%] | Deduplicated within this legacy cohort; do not pool with list cohort; not current-incumbent certification |
| Oct21 Dabble grades joined by immutable entry ID and leg identity | 7 / 2 | 57.14% [0.00%, 100.00%] | Partial finals; entry-leg repetitions possible; two moved-line probabilities excluded; no complete slip/payout grade |

Public receipt/slip archives generally contain no machine-readable final grade. The two Dabble archived graded entries have only 9 final leg grades; 7 have unchanged-line model receipts, 23 are not final, and 2 moved-line probabilities are not certified. No graded DK or PrizePicks slip with a complete pregame Model receipt was found. Markdown previews and market-proxy percentages are not newly graded outcomes. Oct21 in-game Kalshi estimates and C5 live legs are excluded; missing Model values never become ask/book estimates. This is not an exhaustive payout replay of every receipt.

The six complete Oct29 archives are list slip1 plus Kalshi A1/B1/C1/C2/C3; five other groups lack complete final grades or model fields. The list slip is a recommendation, not proof of placement. All retained legs in these complete groups already clear 60%, so removal changes nothing. Shared-game slips are resampled by connected components of games (5,000 draws); with one component the [0,0] CI has no independent replication. Remaining legacy leg groups include a below-floor leg but incomplete slip probabilities prevent a valid whole-slip counterfactual.

Replacement requires the full eligible pool saved before the original decision, matching selected-outcome probabilities and final grades. A later graded board is not automatically that pool. Removing legs changes payout, entry size, hedge/flex tiers, boosts, fees and same-game adjustments; unknown reprice means unknown counterfactual payout. No independence multiplication is presented as realized return.

## how builders must use leg_floor

```python
from engine.leg_floor import check_slip, prefer_game_lines

# Keep the injury, pregame, calibration and correlation gates in force.
# model_probability is the probability of THIS selected outcome, in [0, 1].
legs = [dict(row, model_probability=row["saved_selected_outcome_model"])
        for row in selected_rows]
violations = check_slip(legs, "DK Predictions")
if violations:
    raise ValueError(f"Do not emit this slip: {violations}")

# Compare available favorite/underdog ML and main/alt spread candidates.
preferred = prefer_game_lines(available_game_line_rows, "kalshi")
```

Call `check_slip` at final assembly after every swap and before emitting a slip; violations must block emission. Do not silently drop failing legs and reuse the original payout. Rebuild/reprice or report no eligible slip. The proposed hooks block final output; builders should also filter candidate pools to find eligible replacements. `p`/`est`/ask/book fields are deliberately not inferred as Model: adapt verified saved model fields explicitly. Never complement a Yes/More probability without correctly defining the requested No/Less event and push rules.

DK/Kalshi default floor is .60. Dabble uses existing `dabble_payouts.leg_break_even(n, mode, multiplier)` with each leg's `entry_mode` and `multiplier` (defaults all_in/1.0). Missing function falls back to .60; present-but-unknown payout/tier fails closed. Its current hedge/reference-partner math is approximate and is not a guarantee of positive correlated entry EV. PrizePicks accepts `per_leg_break_even` for the actual Flex/Power/Goblin/Demon entry; otherwise .60. The existing Dabble-only payout function cannot correctly price PrizePicks, so its table is never substituted there.

Only an explicit user request for a long shot authorizes `allow_longshot=True`; a target multiplier, payout boost or desire for a bigger payer does not. The override bypasses the numerical floor but still rejects missing/invalid Model or unknown break-even. `LEG_FLOOR_GUARD` defaults ON; setting it to 0/false/off/no disables the library policy. The game-line helper is DK/Kalshi only, chooses the highest eligible model probability per game, retains first on ties and invents no missing market.

`L_SHARED_HOOK.diff` is an exact reviewable proposal against files as read, not applied. `picks.build_parlays` would require an explicit platform from callers; no sportsbook default is guessed, and its blended ranking `p` is not treated as Model. Shared owners must reconcile concurrent edits and date/promotion policy before activation; this wave makes no live selector change. Library passes through original leg dictionaries and never changes Model, so no fabricated `model_incumbent` probability is needed. No PROMOTED changelog line is appropriate.

## Verification

- Required baseline suite: 1,764 passed, 1 skipped, 58 subtests (88.07s).
- Required final suite: 1,783 passed, 1 skipped, 58 subtests (154.76s); concurrent waves added tests.
- Own focused tests: 12 passed. Covers Clippers ~30% ML, highest-probability alternatives, More/Less boundary, invalid/missing probabilities, Dabble function dispatch/unknown payout, PrizePicks own floor and rollback.
- Reproduce audit: `python3 research/loop_runs/gap_register_2026-10-30/l_audit.py`. All intervals use 5,000 deterministic game-cluster draws, seed 103030. Results, row-level receipts and inventory are new L artifacts only.

Incomplete evidence: whole-archive replacement/payout counterfactuals, complete Dabble finals and certified DK/PrizePicks grades. No sports model or 60% accuracy improvement is promoted.
