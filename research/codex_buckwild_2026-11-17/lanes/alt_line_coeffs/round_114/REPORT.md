# Round 114 — college player-point fatigue × form interaction

## Head-coach review

Round 113 found small historical improvements but allowed unmatched prior player records into features. That weakened the evidence and still said nothing about market profitability. This new interaction test validates every historical player appearance against a valid reciprocal team game before constructing history; it does not rescore or repair round 113's findings.

## Verdict: NEEDS_FORWARD_DATA

The interaction survived the preregistered Holm correction, but its predictive effect was **extremely small**. The exposed 2023–24 college season contained **207,344 manufactured threshold events across 6,119 games**, evaluated in five monthly folds. Every fold fit on earlier games with the two-day boundary embargo. Events represent player 10+ and 20+ points conditional on an appearance; NO is the exact complement and does not add independent observations.

| Score | Prior-only baseline | Fatigue + form | Plus interaction | Interaction minus main effects | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---:|---:|---:|
| Log loss | 0.344445803 | 0.344078500 | 0.344077890 | −0.000000609 | [−0.000000861, −0.000000362] | 0.000400 |
| Brier | 0.108437948 | 0.108311640 | 0.108311437 | −0.000000203 | [−0.000000290, −0.000000119] | 0.000400 |

Negative differences favor the interaction. The last fold's interaction coefficient was **+0.01026 on the logit scale**, with a training-game bootstrap 95% CI **[+0.00718, +0.01318]** (500 successful draws). The interaction modifies the form coefficient on consecutive-game days; it is not a 1.0 percentage-point change in probability. Monthly coefficients and counts are in [results.json](results.json). Game-bootstrap score intervals condition on fitted predictions and do not capture training uncertainty, repeated-player/team/date dependence, or the broader adaptive search.

## Limits and next drill

This is a second exploratory look on the exposed round-113 season, and the family is a distinct fatigue × form interaction. The retrospective archive cannot authenticate score publication times, corrections, actual rest, lineups, or when a player was known to be active. The model uses manufactured thresholds, a simple normal baseline, and no real Kalshi asks. **Market log loss, fees, +1-cent stress, paper ROI, and 750x+ ticket EV are unavailable**; zero tickets were built or graded. Do not promote or wire the result. The separately proposed matchup × side interaction was not scored; for complementary YES and NO forecasts, their proper losses are identical and a meaningful side-specific test needs an explicitly defined non-complementary, priced forecasting setup.

Five synthetic tests passed, including unmatched prior records, target/previous-day score exclusion, complementary probabilities and degenerate fitting. Three conflicting team games were excluded. The [preregistration](PREREG.md) was committed as `c91d3ee0e`, the look registered in the shared frozen ledger before scoring, and the [scorer](study.py) committed as `2da53d1fe` before the single run; [look records](LOOK_RECORDS.jsonl) preserve both registration and result. The shared ledger already contained unrelated uncommitted entries, so its additions are left in the working tree instead of committing other agents' changes. Next, use an eligible independent, timestamped, prospectively captured and priced cohort with established availability and an appropriate matchup-aware baseline; honor all seals and look caps.
