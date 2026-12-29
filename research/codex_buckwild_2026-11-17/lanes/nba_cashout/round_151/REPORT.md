# Head coach: round 150 protected the studies but still did not turn up for the game

Round 150 correctly refused to invent a bid, a score or another cohort. It left three overlapping forward studies without a scheduled observation and did not produce a conditional forecast. The next drill is to capture their original fixed slots, then score only when their own timing, finality and settlement gates are met. Another empty status report is not an edge.

**NEEDS_FORWARD_DATA** for sale versus hold; **NOT_GO** for a sell threshold or model promotion. Confidence is high that the documented local scheduling interfaces are unavailable; confidence in future bid availability and either economic direction is unknown. There are **zero** new economic preregs, new eligible cash-out observations, settled outcomes, scored tests, cohort retirements or promotions. This report formally reports three already-open preregs. [Coaching](COACH_PROMPTS.md) and the [administrative plan](PREREG.md) were committed as `a4dec71ce`; the user/system manager and common scheduler checks happened before that commit, as disclosed in the plan. No test is represented as prospective because of that commit.

| Frozen study | Original slot, Pacific | Status on Dec 1, about 8:28 AM PT |
|---|---|---|
| [R138 NBA](../round_138/PREREG.md) | Dec 1, 7:00 PM | WAITING, no observation or settlement yet |
| R138 NFL | Dec 6, 4:30 PM | WAITING, no observation or settlement yet |
| [R139 NBA](../round_139/PREREG.md) | Dec 1, 7:30 PM | WAITING, no observation or settlement yet |
| [R140 NBA](../round_140/PREREG.md) | Dec 1, 7:30 PM | WAITING, no observation or settlement yet |

R139's fixed combo is also in R140, so they are not independent replications. R138's NBA pregame capture exceeded its ten-second whole-set budget; NFL's two games were scheduled together, so whether there can be a partially finalized survivor at its later slot is uncertain. In the already exposed pregame samples, no combo YES bid appeared; that does not establish later or private liquidity. A missed observation is missing data, not a zero price or a losing sale.

Both system and user `systemctl is-system-running` returned `offline`; `/run/systemd/system` and the user manager socket were absent, and `cron`, `crond`, `atd`, `at` and `crontab` were not found. A process-list search found no command matching the known R144/R146 dispatchers or R138–R140 observers; it cannot exclude renamed, future or external runners. No scheduler or observer was started. A long-lived sleeper would violate the instruction to keep jobs under two hours. The existing [R146 handoff](../round_146/README.md) contains the fixed public-GET commands; its dispatcher writes in its own round, so a future run constrained to a different round must use a verified output-root redirection in that authorized round. Do not run multiple copies for a slot. Its 7:30 PM observers are sequential, so R140 can miss its start gate while R139 runs; original per-frame timing and finality rules still control. No network calls or protected-service changes were made in this round.

## The fee hurdle for a conditional sale

As a mathematical sensitivity only, suppose an independently calibrated remaining joint chance is `p`, holding pays one dollar on a win and zero otherwise, there are no hold-side fees, and sale at bid `B` pays the unrounded proxy fee `0.07 B (1-B)`. Incremental expected sale value exceeds hold exactly when `B - 0.07 B (1-B) > p`. The entry cost is sunk for this paired decision, although entry price and fees matter for total ROI. On a one-cent price grid, with strict inequality and all assumptions above:

| Hypothetical p | Continuous break-even bid | First qualifying bid | First bid still qualifying after 1¢ adverse sale stress |
|---:|---:|---:|---:|
| 10% | 10.6670¢ | 11¢ | 12¢ |
| 50% | 51.7479¢ | 52¢ | 53¢ |
| 90% | 90.5964¢ | 91¢ | 92¢ |

These are hypothetical thresholds, not observed prices, forecasts, profits, market tests or a validated `k`. The continuous `B/p` hurdle ranges from approximately 1.0667 at p=10% to 1.0066 at p=90%; therefore one constant ratio cannot exactly express this nonlinear fee-proxy break-even across probabilities. Actual exchange fees, rounding, quote size, settlement/void behavior, fill, correlation and a pre-issued calibrated joint probability remain unverified. The threshold does not cover risk preferences, taxes or settlement frictions.

Of the original preregistered directional economic tests, **0** were run; effect sizes, game-connected confidence intervals, actual p-values, BH/BY q-values, fee-adjusted sale-minus-hold, ROI and 1¢-stressed results are unknown. R138 specifies a planned family of two sports and R139/R140 each specify two directional slots, with unrun p=1 for bookkeeping; use their actual protocols rather than treating the studies as independent. No empirical estimate is promoted.

## Scoreboard

| Sport / market | New scored observations | Model versus ask log loss / calibration | Paper ROI at ask plus fee / +1¢ stress |
|---|---:|---|---|
| NBA combo exit and constituent game/prop legs | 0 | Unknown | Unknown / unknown |
| NFL combo exit and constituent spread/total legs | 0 | Unknown | Unknown / unknown |
| Other sports and markets | Not assessed | Unknown | Unknown |

The previously exposed Nov 13–15 selected mixed-sport reference is 473 legs / 48 games, hit/model/ask 89.6% / 79.8% / 90.6%, and model/ask log loss 0.375 / 0.313. It is not fresh OOS and cannot be split by sport here. Round-built ≥750x paper constructs / authenticated maker prices / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day counts, calibrated joint chance, actual maker payout and haircut are unknown. A gross 750x / 1000x payout requires **0.133333% / 0.100000%** success before costs. No executable 99%-versus-50% gap was established.

**[OURS, OPEN]** A fixed `sell_bid > k × fair_remaining` rule can misclassify borderline exits at different remaining probabilities even under the smooth fee proxy, because the break-even ratio changes with p. Falsify any claim of practical importance on a separately preregistered independent sample by comparing fixed-k and nonlinear thresholds using timed, sized bids, independently issued joint probabilities and final settlement, with game/date clustering, fees, one-cent stress and multiple-test correction. This round proves only the algebraic dependence under its explicit assumptions, not the practical effect.

Paper only: no bets, orders, RFQs, tickets, account calls, held-out outcomes, protected service changes, frozen-list/prereg changes, real-bet modifications, deletions or pushes. The global playbook and feature-universe paths are outside the authorized round/shared-log write scope.
