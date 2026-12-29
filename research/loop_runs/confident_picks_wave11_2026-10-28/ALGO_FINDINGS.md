# Wave11 W3 algorithm findings — NOT-READY

Production rules retained. Offline research only; no orders, push, or threshold edits.

## Evidence and calendar limit

The refreshed read-only database still supplies pregame pick nights October 21–23, post-start pick nights October 20–21, pregame list nights October 21–22, and one original live-estimator night October 21. No additional locally graded nights exist. Thus the requested calendar extension remains unavailable; rerunning older contracts is not new validation. Binary counts remain 6,099 pregame picks, 669 post-start picks, 482 list contracts and 818 live contracts. Sources overlap and must not be pooled. Forty-five conflicting list outcomes are excluded.

Wave10's night-level `all` summaries were empty because `filters` consumed a generator before its all-row summary. Wave11 materializes each night, restores all night counts and compares dates against Wave10 audit rows rather than those empty summaries. Existing Wave10 artifacts remain untouched. By-market model≥89, numeric joint, full admission, Wilson intervals, model means, games, calibration buckets and Brier scores are in `research/cal89/W11_BACKTEST.md` and `w11_backtest.json`.

## Blaine decision sheet

Keep 89% model floor, 90¢ ask cap and gap15. Report no admitted pregame supply, capture confirmed participation and frozen executable quotes, then grade future nights. An unlocked numeric leg is neither an admitted leg nor a feasible ticket.

| Single numeric change; other settings retained | Archived NBA numeric candidates | Captured role candidates | Decision |
|---|---:|---:|---|
| Keep rules | 0 | 0 | Retain policy; no supply claim |
| Floor 85% | 3 | 0 | More supply; selected calibration unproven |
| Floor 87% | 1 | 0 | Unlocks Klay threes over 0.5 at 90¢ |
| Cap 92¢ | 0 | 0 | Does not unlock supply |
| Cap 93¢ | 1 | 0 | Unlocks cheapest ≥89% candidate |
| Gap20 | 0 | 0 | Does not unlock NBA supply |

These counts use the frozen W10/W8 reconstruction, not current executable quotes. Its affordable NBA model maximum is 87.5106%; every ≥89% NBA candidate costs at least 93¢. Floor87 or cap93 can each unlock numeric supply with a single change, but neither resolves role evidence or establishes reliability. No single tested numeric change establishes full NBA readiness. Gap20 does not help any NBA cell in this snapshot. The full 3×3×2 grid, including combined changes, is in JSON. NHL points-under numeric supply already exists at current rules (28), but captured participation remains absent and raw tail calibration is unvalidated for that priced cohort.

## Live versus pregame calibration appendix

| Separate cohort | Model≥89 wins/n | Numeric joint wins/n | Full admission wins/n |
|---|---:|---:|---:|
| Pregame pick log | 36/50 | 0/0 | 0/0 |
| Pregame list captures | 109/119 | 19/22 | 0/0 |
| Earliest live v1 ticker | 37/39 | 9/10 | 5/5 |
| Post-start pick log | 0/0 | 0/0 | 0/0 |

Snipe stays NOT-READY. Five admitted live observations are game lines (three spreads, two totals), not player props; 5/5 Wilson 95% is 56.6–100%. Live NBA props YES model≥89 are 12/14, numeric joint 0/1, with no full admissions. Pregame NBA props YES model≥89 are 3/7 in picks and 12/15 in lists. These distinct model/timing/source populations cannot validate one another. Post-start captures of pregame probabilities are not live forecasts. Live finals exist for one date only; the original v1 estimator is used without refitting, and earliest ticker capture precedes filtering. No threshold-crossing selection or final-box role inference is introduced.

The 18 historical counterfactual cells report wins/n, model mean, Brier, game/date support, role subsets and Wilson intervals per source/timing/market. Empty cells are no evidence. Multiple comparisons, correlated players/games, overlapping sources, proxy execution prices and missing role evidence prevent a confidence or profitability claim. Wilson intervals are descriptive independent-trial intervals; no ticket hit rate, EV or order readiness is established.

Reproduce: `python3 -m research.cal89.wave11_backtest`. Frozen supply SHA256 and exact input rows are retained in the JSON audit. No external outcomes or market probabilities were substituted for missing model predictions.
