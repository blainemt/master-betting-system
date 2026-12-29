# Head coach — a small signal is not a pass

Round 130 rejected both fixed CBB pressure adjustments, but it still did not establish news receipt, independent forecasts or executable prices. This round rotated to NHL and tested a different, preregistered interaction on five completed seasons. The positive interaction barely improved the two replay scores, but the uncertainty comfortably spans zero. Do not tune the coefficient on these exposed seasons or mistake a shot-volume proxy for goalie news. Next drill: build the expected-goalie → independently received confirmation → prequote committed forecast → sized native ask → verified settlement chain; test it prospectively.

**Verdict: NOT_GO** for both fixed shot-volume adjustments; **NEEDS_FORWARD_DATA** for actual NHL goalie news and priced economics. Confidence is high that the specified gate failed, low about the general hockey mechanism, and unknown about value at the ask. [Coaching](COACH_PROMPTS.md) and [preregistration](PREREG.md) were committed as `c9722ca27` before scoring. The chronology is a repeatedly exposed historical development replay, not independent OOS confirmation. No model, ticket, or trading rule was promoted.

## NHL away-team goals ≥3

The baseline already includes away shooting volume and home shots allowed as main effects, along with recent scoring and concession. Each shot rate is centered on the league's previous 200 games; their product receives a fixed +0.15 or −0.15 adjustment to a Poisson mean. The same games are scored in all three forecasts. History is date-batched and at least two calendar days old. Game state, schedule, opponent quality and shot quality can confound this association. This is a team proxy: it identifies neither goalie identity nor news, and historical source vintage, shootout/OT/empty-net conventions and contract settlement are not authenticated.

| Seasons starting / split | Games / dates | Signal − / 0 / + | Observed | Mean probability base / plus / minus | LL base / plus / minus | Brier base / plus / minus |
|---|---:|---|---:|---|---|---|
| 2021–23 discovery | 2,811 / 421 | 1,376 / 0 / 1,435 | 58.09% | 56.63 / 56.64 / 56.63% | .666210 / .666252 / .666195 | .236877 / .236906 / .236859 |
| 2024 replay | 928 / 131 | 461 / 1 / 466 | 53.77% | 54.23 / 54.23 / 54.23% | .690414 / .690391 / .690448 | .248291 / .248279 / .248308 |
| 2025 replay | 917 / 129 | 477 / 2 / 438 | 59.54% | 56.91 / 56.90 / 56.92% | .676463 / .676399 / .676540 | .241694 / .241665 / .241730 |

Aggregate forecast minus observed, base / plus / minus: discovery −1.460 / −1.457 / −1.465 percentage points; 2024 +0.455 / +0.455 / +0.456; 2025 −2.635 / −2.645 / −2.627. These aggregate differences are not probability-bucket calibration.

| Replay / direction | Baseline − challenger LL | 95% game-cluster CI | 95% date-cluster CI | Two-sided p / BH q / BY q |
|---|---:|---|---|---|
| 2024 plus | +.000023 | [−.000187, +.000235] | [−.000191, +.000234] | .8284 / 1 / 1 |
| 2024 minus | −.000034 | [−.000253, +.000181] | [−.000250, +.000180] | .7562 / 1 / 1 |
| 2025 plus | +.000064 | [−.000159, +.000294] | [−.000151, +.000285] | .5813 / 1 / 1 |
| 2025 minus | −.000077 | [−.000301, +.000149] | [−.000294, +.000140] | .5079 / 1 / 1 |

Positive LL differences favor the challenger. All **4/4** predictive comparisons and **0/2** economic comparisons were estimable. BH and BY use all six planned tests, with unavailable slots assigned p=1; they do not correct the broader adaptive search. Resampling dates and games does not eliminate repeated-team dependence. Of 6,418 valid games, 210 lacked 200 prior league games and 1,552 lacked sufficient team history; 4,656 were scored. Source rows were restricted to seasons 2021–25 before feature work. The initial script inherited a 20-nonzero threshold from round 128; it was corrected to the preregistered 30 before final results were regenerated. Every replay had over 900 nonzero signals, so this correction does not change eligibility or results.

[Study](study.py), [bounded source slice](source_slice.csv), [scored rows](scored.csv) and [results](results.json) preserve calculations. [Independent verification](verification.json) recomputed replay metrics and reconstructed 40 sampled games from source rows, maximum numerical difference 2.22e−16. It did not independently audit all exclusions, bootstrap, source vintage, custody, venue settlement or execution.

## Market scoreboard and parlay readiness

No Firecrawl credits were spent; no fresh news receipt was verified. The round 128 bounded audit found 31 pregame-flagged validation mentions with source timestamps before tip but stored scrape times after tip. This does not prove earlier possession was impossible; it leaves the chain unauthenticated.

| Sport / market | Independent model vs native ask LL, Brier and calibration | Paper ROI at sized ask / +1¢ after specified fee |
|---|---|---|
| NHL away team goals ≥3 / this interaction | Unknown: no custodied post-news forecast, sized exact-side ask or verified settlement | Unknown / unknown |
| NFL, CBB, CFB, NBA, MLB and other markets | Not newly assessed | Not newly assessed |

New independently graded 75–<85% / 85–<95% legs: **0 / 0**. Round-built ≥750x paper combinations / authenticated maker-priced / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day counts, fill haircut, actual maker payout, calibrated joint chance and joint EV remain unknown. Gross 750x and 1000x break even at **0.133333%** and **0.100000%** before fees; a validated joint-forecast gap is unknown. No 99%-versus-50% executable edge was demonstrated. The previously exposed Nov 13–15 selected mixed-sport reference remains n=473, model/ask LL .375/.313 and observed/model/ask 89.6%/79.8%/90.6%; it is not this NHL sample.

**New original claim [OURS, OPEN]:** A confirmed unexpected backup may affect an opponent's expected scoring more when the opponent creates many shots against that team's defensive shell; an adaptive low-event defense could reverse it. Falsifier: after preregistered independent expected-lineup and first-receipt capture, the interaction has no consistent positive held-out effect or reverses with an interval excluding positive improvement. A prospective test must specify main effects, both signs, chronological splits, clustered uncertainty, all comparison counts, native asks, fee and +1¢ stress before outcomes. The present team-only replay cannot adjudicate that claim.
