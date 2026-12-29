# Head coach: round 79 repaired its baseline but still did not beat it

The rink-blocks forecast from round 79 looked promising only because its first baseline was badly wrong. The corrected forecast still did not prove useful and had no matched player price. This round tested a different question: do some NHL rinks consistently show a bigger difference between hits credited to the home and visiting teams? The answer is **not established**. Next drill: obtain dated scorer and physical-rink changes, complete player participation histories and genuinely pregame forecasts; do not keep retuning these exposed seasons.

## NHL hit asymmetry: NOT_GO for this fixed developmental gate

The first [plan](PREREG.md) was committed as `f01f7867f` before the historical test. Before reading its output, we noticed that subtracting each home team's home average can remove the very home-side difference being measured. We kept that test and separately committed the [sensitivity plan](PREREG_v2.md), `e34bda0d4`, before looking at either result. The sensitivity uses each team's overall home-and-away average instead. It retains home/away variation but cannot separate an arena from its usual home team.

The table shows how strongly each rink's earlier-season difference matched its later-season difference. Positive means persistence; negative means reversal. Seasons had already been examined elsewhere, so 2025–26 is out of sample by date but is **not a fresh blind test**. Intervals resample whole arenas, keeping games together, but repeated teams, rink changes and shared dates still complicate uncertainty. BY adjusts all **four** comparisons, not the wider research program.

| Method / later season | Rinks / games | Correlation [95% arena interval] | Two-sided p / four-test BY q |
|---|---:|---:|---:|
| Original, 2024–25 | 29 / 1,151 | +0.362 [+0.097, +0.613] | .0531 / .2213 |
| Original, 2025–26 | 26 / 1,035 | +0.194 [−0.138, +0.529] | .3370 / .7021 |
| Sensitivity, 2024–25 | 29 / 1,151 | +0.394 [+0.033, +0.713] | .0322 / .2213 |
| Sensitivity, 2025–26 | 26 / 1,035 | +0.324 [−0.031, +0.654] | .1048 / .2911 |

The sensitivity's 2025–26 interval includes no relationship and its adjusted result misses the fixed gate. The apparent direction is a reason to design a better independent test, not a scorer-bias finding. Arena label matching excluded 125 and 234 evaluation games respectively; the modal-name rule is not independent verification of a physical building. Full-season team averages define the retrospective outcome; they are not pregame features. The home rink and home team remain tangled together, and permutation exchangeability across arenas is uncertain. Confidence is **moderate** that this particular rule failed its fixed gate; confidence that the pattern is caused by scorers or can beat a price is **unknown**.

The [code](study.py), [sensitivity code](study_v2.py), arena tables and [results](results_v2.json) are retained. A [separate arithmetic check](verification.json) reproduced correlations and game counts from the saved tables and calculated the combined correction; it did not independently rebuild the source, residuals, permutations or intervals. No player forecast, native ask, executable size or fill was matched. Model-versus-ask log loss, calibration, ROI and +1¢ stress for this NHL test are **unknown**. No model or feature was promoted.

## Existing forward paper: NEEDS_FORWARD_DATA

The [local status refresh](results/STATUS.md) still has zero internally graded entries. We reran the prior frozen-cohort reconciliation using the same saved settlement receipts, with no new market requests; the [results](reconciliation.json) overlap earlier rounds. Ticker and settlement matching do not independently verify game identity, displayed depth, price freshness or execution. These are fee-proxy paper returns at saved prices, not fills. The sample ends at the old Nov 29 3:55 AM PT cohort cutoff; later entries were not graded.

| Frozen wind test | NFL matched wins / games | CFB matched wins / games | Saved-ask ROI / +1¢, NFL then CFB |
|---|---:|---:|---|
| W1 late under | 2/2 | 9/13 | +98.50% / +94.57%; +33.94% / +31.33% |
| W1e early under | 2/2 | 10/19 | +81.97% / +78.67%; −0.64% / −2.53% |
| W1a2 adjusted wind | 1/1 | 9/13 | +85.39% / +81.97%; +33.94% / +31.33% |
| W1m model rungs | 27/32 entries, 2 games | 115/212 entries, 13 games | +58.82% / +55.85%; +9.29% / +7.08% |

CFB W1 late ROI's game-clustered 95% interval is −13.32% to +80.84%; multiple rungs in one game are dependent. Each sport needs at least 40 qualifying windy games and the other frozen conditions. NFL's two games are insufficient for a useful interval.

NBA **S1L**: 2,611 binary rungs in 25 games, model versus market-mid log loss .460480 versus .460415, difference +.000065 [−.001107, +.001187] by game. Actual / model / midpoint average was 42.05% / 41.82% / 41.94%; 74 final nonbinary records were excluded. Mid is not the ask. Its raw count exceeds 150, but complete eligibility, game identity and scalar settlement checks remain unresolved. **S1P**: 10 wins in 23 picks from 12 games, saved-ask ROI −10.70% [−38.67%, +25.30%], or −12.57% at +1¢; below the 150-pick threshold. Prior saved-receipt model / ask log loss was .61848 / .60004. **N1b** has zero qualifying signals and verified 30-minute follow-ups versus 100 required. **N1c** was not revalidated; the prior audit had no authenticated first-public confirmation paired to an exact-side quote, versus 60 required. CLV is unknown. No forward test is promoted.

## Parlay readiness, ideas and operations

This round built **0** paper 750x+ combinations, obtained **0** maker prices and had **0/0** settled priced-ticket hits. Day-wide counts, actual payout, fill haircut and calibrated joint probability are unknown. Gross break-even is **0.133333% at 750x** and **0.100000% at 1000x**; the model-to-break-even gap and EV are unknown. New independently graded 75–85% and 85–95% legs: zero each. A sport/market [scoreboard entry](SCOREBOARD_ENTRY.md) and [five ranked ideas plus an open claim](IDEAS_AND_CLAIM.md) are retained locally. The shared catalog, feature universe, playbook and shadow tables are outside this round's explicit write boundary.

Firecrawl spent **0 credits** this round; live balance was **58,008** at 4:18 AM PT, above the 15,000 reserve and subject to concurrent use. The off-feed collector was alive and left alone. The initially requested `report_status.py` also refreshed its shared `research/offfeed_edges/results/STATUS.md` output before the round-local read-only wrapper was used; this was an unintended write outside the round folder. No other shared file was intentionally changed except the permitted scoreboard append. No bets, orders, RFQs, exchange tickets or pushes; no protected holdout, frozen test, recorder, watchdog or app was changed.
