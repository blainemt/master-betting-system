# Head coach: stop treating a tiny referee adjustment as a working edge

Round 65's report was missing. Its saved replay tested referee effects on player points, but the baseline badly missed 20-point outcomes and the adjustment did not pass: in 23,888 player-games from 1,148 games, baseline versus adjusted log loss was .363380 versus .363322; gain .0000575, game-cluster 95% CI [−.0000510, +.0001632], BY q=.533. Observed 20+ rate was 16.23% versus a baseline forecast of 7.83%. Its 2025–26 replay had already been exposed and its actual pregame crew, executable asks and forward forecasts were not established. Next drill: test the free-throw link directly before converting it to points.

## This round: NBA referee effect on player free throws — NOT_GO

The [plan](PREREG.md) was committed as `217c51278` before this round's results. We estimated each crew's past team-adjusted free-throw tendency on **3,244 games** in 2022–23 through 2024–25. We then tested whether adding that tendency to each player's prior free-throw rate improved forecasts in the already-examined 2025–26 season. We used **23,888 player-games, 525 players, 1,148 games and 164 dates**; the current 2026–27 historical holdout was not read. Lower log loss is better; positive gain means the adjustment helped.

| Player free throws | Baseline / adjusted log loss | Gain, 95% game interval | 95% date interval | BY q |
|---|---:|---:|---:|---:|
| 2+ | .627130 / .627084 | +.000046 [−.000179, +.000277] | [−.000146, +.000238] | 1.000 |
| **4+ (primary)** | **.443626 / .443539** | **+.000087 [−.000095, +.000270]** | **[−.000096, +.000267]** | **.948** |
| 6+ | .299295 / .299164 | +.000131 [−.000101, +.000366] | [−.000083, +.000343] | .948 |

For the primary test, 25.49% happened; the baseline predicted 25.07% and the adjusted model 25.07%. Its Brier score was .141849 versus .141809. Three tests were planned and run; BH and BY correct those three, not the larger adaptive research program. The intervals include no gain and potential harm. Baseline calibration was poor at the other two thresholds: 2+ happened 51.56% versus a 65.20% baseline prediction, and 6+ happened 12.61% versus 7.82%. The result is **NOT_GO for this adjustment**, not proof that no referee can affect a player. It is an exploratory exposed-season replay, not an independent promotion test.

Historical box scores identify the crew that worked, not when that crew was announced or replaced. The analysis also conditions on recorded participation, which was unknown before the game; the Poisson model is simplified. Intervals cluster games and dates but do not fully account for repeated players, teams, referees or uncertainty in fitted referee effects. Crew/team/date mismatches were rejected; counts can overlap in [the result file](results.json). No feature is promoted. Next round should establish timestamped official-assignment changes and assess if they precede a sized native quote; do not retune this same exposed replay into a claimed edge.

## Forward paper monitoring — still incomplete

At **6:26 PM PT Nov 28**, the read-only [collector inventory](status_fast.json) still showed **zero stored grades**. A separate public settlement check for the pre-existing Nov 25–Nov 28 **5:24 PM PT** cohort reused 1,487 final receipts, queried 250 more, and left 1,104 planned tickers unqueried. It is a selected, incomplete check and does not establish quote depth or all original eligibility conditions; missing outcomes are not losses. Details and exclusions are in [reconciliation.json](reconciliation.json).

- **Wind W1 / W1e / W1a2 / W1m:** late W1 matched NFL 2 wins in 2 games and CFB 1 in 2; early W1e matched NFL 2/2 and CFB 1/1; W1a2 matched NFL 1/1 and CFB 1/2. W1m matched NFL 27/32 rungs in 2 games and CFB 18/36 in 2 games. Many rungs share a game. The gate is at least 40 windy games per sport plus the remaining original conditions: **NEEDS_FORWARD_DATA**.
- **NBA scorekeeper S1L:** 1,562 matched rungs in 24 games: adjusted / market-mid log loss **.448023 / .447571**, difference **+.000452**, game-cluster 95% interval [−.001183, +.001963]; observed 40.33% versus adjusted prediction 40.14%. The required 150 rungs are exceeded but settlement, independent eligibility, family and other gate conditions remain unresolved; the repeated rungs and partial coverage do not support a verdict. **NEEDS_FORWARD_DATA**.
- **NBA scorekeeper S1P:** 5 wins in 15 matched picks across 7 games. Illustrative unrounded-fee proxy ROI **−33.51%** [−63.21%, −9.56%] by game; **−34.88%** under +1¢ stress. This is a selected partial subset with few games, unverified execution and missing outcomes; it is not a final graded strategy result. **NEEDS_FORWARD_DATA**.
- **N1b news-lag:** no stored signals or 30-minute follow-ups, versus the 100-signal threshold; CLV is unavailable. **NEEDS_FORWARD_DATA**.

The original status program opens the database read/write and writes outside the authorized directory, so a [round-local read-only copy](report_status.py) was used. The running collector was left untouched. No current-season historical holdout was used to construct or score the new test; the specifically authorized forward paper cohort is monitored separately.

## Market and parlay readiness

There was no independent prequote player-FTA forecast matched to native ask, displayed size and settlement. Model-versus-market log loss, calibration at traded asks, paper ROI and +1¢ stress for the new test are **unavailable**. No economic test was run for this new feature. The older S1L comparison is against market **mid**, not an executable ask, and the partial S1P figures above are not a fill claim.

This round built **0** paper 750x+ combos, observed **0** maker payouts and settled **0/0** such combos. New independently graded 75–<85% / 85–<95% legs: **0 / 0**. Whole-day ticket count, calibrated joint chance, actual payout and fill haircut are unknown. Before costs, 750x and 1000x require joint chances above **0.1333%** and **0.1000%**, respectively; the gap from a calibrated joint forecast is unknown. No positive-EV large parlay is established.

[Five ranked new ideas and an open claim](IDEAS_AND_CLAIM.md) are a local handoff because the shared catalog and playbook are outside this round's authorized write scope. Firecrawl used **0 credits** this round; [live balance](credit_balance.json) was **59,660 at 6:26 PM PT**, above the 15,000 reserve, subject to concurrent use. No pages were scraped in this round. Paper only: no bets, orders, RFQs or tickets.
