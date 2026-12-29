# Round 27831 — college team scoring and tempo

## Head-coach review

R27830 filled a reliability-table boundary with one observation; that did not establish a calibrated haircut or tradable edge. Prior rounds too often recycled exposed data, selected weak comparators, or treated status reports as progress. A substantive individual critique of every prior round remains unfinished. The [preregistration](PREREG.md) considered six directions and selected the idea bank's college tempo/total-tail idea. The chosen possession approximation is a proposed proxy, not a measured possession count.

## Walk-forward result

For each team, the baseline logistic model uses its prior scoring average and its opponent's prior points allowed. The candidate adds both teams' prior possession proxies, each computed as `FGA − offensive rebounds + turnovers + 0.44 × FTA`. Histories contain at most ten earlier team-games, at least five, with same-date games excluded. Standardization and model parameters are learned on earlier encoded seasons only: 2023–24 train for 2025, then 2023–25 train for 2026. Earlier games within each evaluation season can update later histories. Each team's outcome is whether it scores **70 or more** points. The actual game lineup, data receipt and later stat corrections are not authenticated.

There were **23,184 team-games in 11,592 games**, comprising 11,518 team-games in encoded season 2025 and 11,666 in 2026. The two training folds contained 20,810 and 32,328 eligible team-games. Source files contained 50,090 rows; 43,994 rows remained eligible with sufficient histories across the four years, including training. Three games were excluded for ambiguous same-day team ordering. These seasons were exposed to earlier work: the folds are chronologically out of fit but **not an independently blinded holdout**.

| Score | No-tempo baseline | Tempo candidate | Candidate − baseline | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.206409 | 0.206045 | −0.000364 | [−0.000604, −0.000129] | 0.0032 |
| Log loss | 0.597990 | 0.597159 | −0.000831 | [−0.001378, −0.000286] | 0.0032 |

Both fixed comparisons meet the registered Holm-adjusted 5% improvement rule against this specific recent-score baseline. The differences are small and do not show that tempo beats a current production model or a market. The intervals are unadjusted, from 5,000 game-clustered bootstrap draws; p-values are Holm-adjusted over the two scores. Resampling whole games retains both teams but does not account separately for common dates, repeated teams, model refitting, the historical feed's uncertainty or the wider adaptive research program. The proxy is not actual tracked possession count, and the difference does not identify a causal effect.

The candidate averaged **63.38%** versus **61.96%** observed overall. Its descriptive 70–90% band contained **8,022 team-games**, averaging **78.61%** versus **77.25%** observed. This band is model-selected and correlated, not a separate corrected inference or a validated haircut. No contemporaneous Kalshi asks, venue settlement rules, fees, depth or fills were joined. Market log loss, ask-based paper ROI and executable value are unknown; no promotion or live wiring follows.

## Custody and verification

The [protocol](PREREG.md) and [planned look](../../codex_manager/look_ledger/NCAAB_R27831_TEAM_TEMPO_LOOK.jsonl) were committed as `823bd5188` before source outcomes were loaded. The [implementation](study.py) and synthetic tests were committed as `9129092cd`; two synthetic tests passed for strictly prior history, game integrity, game-cluster scoring and Holm bounds. Source hashes matched the registered values before and after analysis. The one-shot program refuses a second score once the result or scored ledger exists. The [result](results.json) and [scored record](../../codex_manager/look_ledger/NCAAB_R27831_TEAM_TEMPO_SCORED.jsonl) document the first identified look in the family and team-game sample; player-appearance studies share games, and older unindexed work cannot be ruled out. One baseline contains no explicitly measured lineup or market information.

The [scoreboard entry](SCOREBOARD_ENTRY.md) records the results. A short copy was appended to the shared scoreboard without staging its unrelated existing edits. No priced 750x+ paper ticket, joint probability, fill-adjusted EV or new paper hit was produced. Gross fair break-even chance before costs is 0.1333% at 750x and 0.1000% at 1000x. Broad regrading of settled real/paper legs was not performed in this single-item round.

The previously requested clock test, NHL v2/v3 work and player-line reliability proposal have prior reports. The existing A1/A3/A4 as-of coefficient protocol remains unfit and unscored under its unchanged 30-slate and coverage gates; no gate was waived or retired. No fwd_dec3 gate check, sealed outcomes, live database, real-bet file, placement code or protected process was accessed, and no bets or orders were placed. Free disk was below the 25 GB trigger; this round created no bulky derived artifact to compress, and no files were deleted.
