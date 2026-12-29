# Head-coach review — round 138

Round 138 captured one early-clock total and scored no games. That is a useful custody pilot, not a model improvement or an economic result. The next drill needs a larger prespecified cohort, both directions, real asks, and later settlement—not another retrospective replay or a claimed edge from arbitrary forecast shifts.

**Verdict: NEEDS_FORWARD_DATA.** A fresh college-basketball total pilot captured 14 games against actual pregame Kalshi asks; none had settled. No economic test or hypothesis test has been run. Model-vs-ask log loss, calibration, paper ROI, effect sizes and CIs are **unknown**. The fixed forecast shifts are untrained scenarios, not a calibrated model. No model or strategy is promoted.

## Forward experiment

The [coaching prompts](COACH_PROMPTS.md) and [preregistration](PREREG.md) were committed as `ed8e9360a` before quote retrieval; the [capture procedure](capture.py) was committed as `679945604` before retrieval. The hypothesis is that lopsided college matchups, proxied by a favorite's YES ask of 80–99¢, could produce totals on either side of market expectations through changes in rotations, game pace or late fouling. Those mechanisms were not measured here, so causation cannot be inferred.

GET-only ESPN and Kalshi responses completed at **1:29:20 AM PT Dec 1**. Of 56 matching event suffixes and 65 pregame schedule events, five failed unique team identity, nine lacked two valid team quotes and 28 fell outside the favorite-ask band; 14 remained. One explicit over half-point total per game was selected by the fixed closest-to-50¢ rule. Selection was pregame, with a minimum **810.7 minutes** between completion and scheduled start. YES asks span **46–84¢**, NO asks **50–88¢**; one wide 84¢/88¢ book illustrates why normalized two-ask values are not automatically fair prices. YES displayed size was present on 14/14; NO size was absent on 14/14. A displayed quote or size does not establish an actual fill.

The [frozen receipts, forecast scenarios and exclusions](capture_summary.json), compressed raw public responses, and [row/hash checks](verification.json) are retained. The verifier independently checked three response hashes and the selected teams, quotes, threshold selection, timing and forecast arithmetic. It did not independently reconstruct all exclusions, confirm market completeness, verify schedule identity against another source, or establish quote persistence or execution. The complete contract rules, overtime, settlement and nonbinary resolution handling still need independent authentication.

Each selected market has q = YES ask / (YES ask + NO ask), and fixed plus/minus 0.10 log-odds scenarios. The pilot has **14 enrolled, 0 settled, and 0 statistical tests run**; two directional comparisons are planned, with BH/BY across both if they become eligible. A single date is descriptive only, irrespective of outcome. The minimum inferential gate is 30 settled games across 10 dates; promotion also requires a separately preregistered independent replication and the economic gates in the prereg. Selection on a favorite ask does not establish a measured rotation effect.

Do not inspect pilot outcomes until **noon PT Dec 5 and all eligible contracts have settled**. After that, independently authenticate all contract and payout evidence, record it in `settlements.json` in the format expected by [grade.py](grade.py), then run the local offline grader. Its embargo was checked. It reports both sides' fee-adjusted hypothetical ask ROI and +1¢ stress, binary forecast scores and nonbinary counts; it does not verify its inputs, establish fills or run inferential tests. Multiple dates require a separately registered continued cohort, rather than modifying this one.

## NFL09 forecast custody

Fresh ESPN schedules and NWS forecasts were captured after preregistration, with venue coordinates and response timestamps in [capture_results.json](capture_results.json). Cincinnati at Cleveland and LA Chargers at Tampa Bay were forecast **8 mph** and **7 mph**, respectively, at their Dec 6 kickoffs, both below the fixed 10 mph selection threshold. Six earlier-captured games were excluded, and four had neutral/indoor/uncertain venues. Dallas at Seattle's fresh schedule says **5:15 PM PT Dec 7**, but its NWS horizon ended at **1:00 PM PT** that day, before kickoff; the code recorded an assertion error because no forecast period covered kickoff. No wind-qualified ask or new economic leg was captured. The copied wind collector also wrote an `initial_schedule_failure` field inherited from round 133; it is stale metadata, not a request made in this round, and its named file is absent here. The four fresh schedule request receipts each show HTTP 200. Ten wind and schedule response hashes were independently checked. Forecasts days ahead can change; source publication and venue conditions require further checking. Continue the fixed NFL09 forecast test, and never substitute a nearby hour. The >=40 game, positive 90% lower confidence bound after fees and +1¢ remains unmet.

## Scoreboard and next work

| Sport / market | Settled n | Model / ask log loss | Calibration | Paper ROI at ask + fees |
|---|---:|---|---|---|
| NCAAB full-game totals, this forward cohort | 0 | Unknown / unknown | Unknown | Unknown |
| NFL wind totals, this round | 0 | Unknown / unknown | Unknown | Unknown |
| Other sports and markets | Not newly assessed | Unknown | Unknown | Unknown |

No 75–85¢ or 85–95¢ model-probability legs were graded. Round-built 750x+ paper tickets / maker-priced / positive-EV proven / settled / hits: **0 / 0 / 0 / 0 / 0**; day-wide totals, joint probabilities and fill prices are unknown. Gross payout-implied probabilities are **0.133333% at 750x** and **0.100000% at 1000x** before additional costs; the gap to a calibrated model joint is unknown.

Five new Firecrawl-sourced trends and mechanical era tests were not completed. The required shared Firecrawl credit accounting and catalog edits lie outside this round's explicit write scope, and no credits were spent. No historical-public-split, free sharp-close, MLB wind or archived forecast-wind gap was filled; no [LIT→OURS] claim was confirmed. An original OPEN idea and five proposed blind spots are in the local coaching board. The shared playbook and feature universe were not modified under the round-only scope. The earlier overall research reports were read programmatically: 720 files, path-and-content SHA256 `4b46e1b56e16bd2407f62b5354f146239968409f74f3616ab2322775ae85c387`; this is not a claim of individual critical review.

Paper only; no bets, orders, RFQs or venue tickets. No sealed outcomes were opened. Next round should collect new independent dates under a new preregistration, recheck the Seattle kickoff-hour forecast and its native Kalshi under ask if wind qualifies, and grade this pilot only after its embargo and settlement gates.
