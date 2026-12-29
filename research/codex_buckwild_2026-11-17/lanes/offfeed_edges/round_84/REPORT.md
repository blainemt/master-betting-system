# Head coach: the rink drill missed the obvious baseline

Round 83's rink correction missed its test, and its old forecast was far too high. This round fixed the question: does the league's recent shot-recording rate help the old baseline? **Yes in this exposed historical replay. That is a diagnostic lead, not a betting edge.** Next drill: test this correction against an equally recent team baseline and build an independently frozen pregame player forecast before comparing it with a real, sized Kalshi ask. Obtain independently timed goalie or practice news in parallel; a page receipt alone is not the first public announcement.

## NHL shot classification: developmental lead; market verdict NEEDS_FORWARD_DATA

The [plan](PREREG.md) was committed as `a76d11b0653bce4d17ebb0e2e3089f15df8d2de4` before these results. It compared an old away-team shot-on-goal fraction against the same forecast adjusted by the previous season's league-wide difference; the reverse adjustment was tested too. The season labels below have already been exposed in other research, so neither is a fresh blind test. A positive gain means lower log loss. All 4 planned tests were run; the local BY correction covers these 4, not earlier adaptive research.

| Exposed season / adjustment | Games / unblocked attempts | Old → adjusted log loss | Gain [95% game interval] | BY q |
|---|---:|---:|---:|---:|
| 2024–25 / recent pattern | 1,236 / 51,893 | .646709 → .641752 | +.004958 [+.004441, +.005473] | .000833 |
| 2024–25 / reversed | 1,236 / 51,893 | .646709 → .654856 | −.008147 [−.008690, −.007603] | .000833 |
| 2025–26 / recent pattern | 1,269 / 53,030 | .652530 → .646802 | +.005728 [+.004886, +.006562] | .000833 |
| 2025–26 / reversed | 1,269 / 53,030 | .652530 → .667490 | −.014960 [−.015862, −.014049] | .000833 |

For 2025–26, the observed / old forecast / adjusted fraction was **65.17% / 70.18% / 66.01%**; Brier was **.229619 / .227176**. The last-season correction met the fixed developmental gate, while reversing it made the forecast worse. The 5,000 bootstrap draws set a minimum reported two-sided p of .000400; this is simulation resolution, not exact certainty. A [separate reconstruction](verification.json) reproduced 2025–26 point estimates and counts from the same source; it did not verify the underlying data, confidence intervals or causation.

**Limits:** the number of attempts is known after the game, so this is not an actionable pregame shot or player-prop probability. It compares with a stale baseline, not a well-calibrated recent-team model or the market. Strategy, event definitions, source changes and scorer behavior can all create the observed drift; we did not identify the cause. Game resampling does not fully account for shared teams, dates and arenas. From eligible two-sided games, the prior-team-history rule excluded 40 games in 2024–25 and none in 2025–26. Confidence is **moderate** that this specific historical baseline benefited, **unknown** that a market edge exists. There is no verified pregame model, exact-side ask, displayed size or settlement here; ask-based log loss, ROI and +1¢ ROI are unknown. No model, shadow feature or rule was promoted.

## Forward paper: NEEDS_FORWARD_DATA

The [read-only local status](results/STATUS.md) at 8:16 AM PT reports zero internally graded paper entries: W1 16, W1e 22, W1a2 15, W1m 261, S1P 23 and N1b 0 rows. Rows are not verified fills. The following **reuses round 80's older settlement reconciliation**, not new independent outcomes; quote timing, depth, game identity and scalar settlement remain unverified.

| Frozen wind test | NFL wins / games | CFB wins / games | Saved-ask ROI after fee / +1¢, NFL then CFB |
|---|---:|---:|---|
| W1 late under | 2/2 | 9/13 | +98.50% / +94.57%; +33.94% / +31.33% |
| W1e early under | 2/2 | 10/19 | +81.97% / +78.67%; −0.64% / −2.53% |
| W1a2 adjusted | 1/1 | 9/13 | +85.39% / +81.97%; +33.94% / +31.33% |
| W1m rungs | 27/32 in 2 games | 115/212 in 13 games | +58.82% / +55.85%; +9.29% / +7.08% |

CFB W1 late-under ROI's game-cluster 95% interval is −13.32% to +80.84%; rungs in one game are dependent. Each sport needs 40 eligible windy games and the other fixed gates. **S1L:** 2,611 binary rungs in 25 games; adjusted / midpoint log loss .460480 / .460415, difference +.000065 [−.001107, +.001187]; actual / model / midpoint 42.05% / 41.82% / 41.94%. The 150-rung count is met but eligibility, game identity and scalar settlement still need verification before a verdict; midpoint is not an ask. **S1P:** 10 wins in 23 picks across 12 games, saved-ask ROI −10.70% [−38.67%, +25.30%], or −12.57% at +1¢; model / ask log loss .61848 / .60004. Its 150-pick gate is unmet. **N1b:** 0 signals and 0 completed 30-minute follow-ups versus 100 required; CLV is unknown. **N1c:** no newly authenticated first-public goalie signal with matched exact-side quote; 60 required. No forward strategy is promoted.

## Readiness and operations

This round constructed **0** paper 750x+ combinations, obtained **0** maker prices and settled **0/0** priced combinations. Day-wide totals, joint chance, fill haircut and model-to-break-even gap are unknown. Before fees, 750x requires .133333% and 1000x .100000% probability. Newly independently graded 75–85% / 85–95% legs: 0 / 0. [Scoreboard details](SCOREBOARD_ENTRY.md) and [five ranked ideas and an open claim](IDEAS_AND_CLAIM.md) stay local; the shared catalog, playbook and shadow tables are outside this round's write boundary.

Firecrawl used **0 credits** for this round; the [live balance](credit_balance.json) was **57,577** at 8:16 AM PT, above the 15,000 reserve and subject to concurrent use. The collector was alive and left untouched. The initial requested status-script invocation also refreshed the shared `research/offfeed_edges/results/STATUS.md` before the round-local read-only wrapper was used; that was an unintended write outside the round folder. No bets, orders, RFQs, exchange tickets or pushes. No named sealed pool or 2026–27 historical outcome was opened.
