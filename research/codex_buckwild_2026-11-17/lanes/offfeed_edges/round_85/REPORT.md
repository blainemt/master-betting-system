# Head coach: the easier NHL baseline made round 84 look better than it was

Round 84 showed that a league correction improved a stale team baseline. It did not show that rink information helps once each team's baseline is already recent. That was the weak spot. The tougher drill failed its fixed gate. Next, stop tuning shot fractions on these exposed seasons: build a pregame player forecast from complete participation and shot-volume history, archive actual scorer or recording changes, and compare a prospectively frozen forecast with an independently timestamped native ask. A real price is the missing link.

## NHL rink residual: NOT_GO for this fixed historical test

The [preregistration](PREREG.md) was committed as `800f793719bf97edf37382d322b7619967a1aa0a` before the calculations. It compared the previous season's away-team shot-on-goal rate against the same baseline with a prior-season rink adjustment, plus its opposite. The arena adjustment excludes that team's visits to the rink when estimating the team rate. The two evaluation seasons were seen in earlier research; they are chronological historical replays, not independent confirmation. The numbers below are per unblocked away shot attempt, **conditional on knowing the number of attempts after the game**.

| Season / rink adjustment | Games / attempts | Baseline → adjusted log loss | Gain [95% game interval] | BY q |
|---|---:|---:|---:|---:|
| 2024–25 / same direction | 1,152 / 48,641 | .642091 → .641993 | +.000098 [−.000243, +.000430] | 1.000 |
| 2024–25 / opposite | 1,152 / 48,641 | .642091 → .643179 | −.001088 [−.001443, −.000733] | .00167 |
| 2025–26 / same direction | 1,148 / 48,157 | .647313 → .647585 | −.000273 [−.000619, +.000078] | .381 |
| 2025–26 / opposite | 1,148 / 48,157 | .647313 → .648573 | −.001260 [−.001661, −.000876] | .00167 |

Positive gain means the adjustment improved prediction. It did not improve both seasons and its 2025–26 interval crosses zero. The opposite adjustment did worse. Observed / baseline / same-direction forecast for 2025–26 were **65.06% / 66.17% / 65.92%**; Brier was **.227423 / .227539**. Four tests were planned and run; BY covers these four, not the much wider adaptive research history. The minimum two-sided p from 5,000 draws was .000400. Resampling games does not fully account for shared dates, teams or rinks.

The fixed team/arena/venue gates excluded **40 / 40 / 44** games in 2024–25 and **0 / 0 / 121** in 2025–26, respectively. A modal venue label is not an independently verified physical-building history. Home defense, shot selection and source changes remain possible explanations. The [independent reconstruction](verification.json) reproduced all four game and attempt counts and point estimates from the same source, not the source's provenance, intervals or causal interpretation. Confidence is **moderate** that this specific historical rule failed its gate; confidence in a market edge is **unknown**.

There was no independently frozen player probability, matching executable Kalshi ask and size, or eligible settlement. Market log loss, fee-adjusted ROI and +1¢ stress for this NHL idea are **unknown**. This round did not complete the requested real-ask economic test; it cannot promote or wire a model feature. A historical conditional classification comparison is not an economic test.

## Existing forward paper: NEEDS_FORWARD_DATA

The [read-only local status refresh](results/STATUS.md) at 8:39 AM PT shows no internally graded entries: W1 16, W1e 22, W1a2 15, W1m 261, S1P 23 and N1b 0. These are rows, not verified fills. The following **reuses round 80's settlement reconciliation**, with its Nov 29 3:55 AM PT cutoff; it is not a new grade and does not authenticate timing, depth, identity or scalar settlement. No new settlement receipts were requested.

| Frozen wind test | NFL wins / games | CFB wins / games | Saved-ask ROI after fee / +1¢, NFL then CFB |
|---|---:|---:|---|
| W1 late under | 2/2 | 9/13 | +98.50% / +94.57%; +33.94% / +31.33% |
| W1e early under | 2/2 | 10/19 | +81.97% / +78.67%; −0.64% / −2.53% |
| W1a2 adjusted | 1/1 | 9/13 | +85.39% / +81.97%; +33.94% / +31.33% |
| W1m rungs | 27/32 in 2 games | 115/212 in 13 games | +58.82% / +55.85%; +9.29% / +7.08% |

CFB W1 late-under ROI's 95% game-cluster interval is −13.32% to +80.84%. Repeated rungs share games. Each sport needs at least 40 qualifying windy games plus the other frozen gates. **S1L** has 2,611 binary rungs in 25 games: model / midpoint log loss .460480 / .460415, difference +.000065 [−.001107, +.001187]; actual / model / midpoint 42.05% / 41.82% / 41.94%. Its raw count exceeds 150 but eligibility and settlement checks are unresolved; midpoint is not an ask. **S1P** has 10 wins in 23 picks across 12 games: saved-ask fee-proxy ROI −10.70% [−38.67%, +25.30%], −12.57% at +1¢, model / ask log loss .61848 / .60004. Its 150-pick gate is unmet. **N1b** has zero signals and completed 30-minute follow-ups versus 100 required; CLV is unknown. **N1c** still lacks an authenticated first-public goalie signal matched to an exact-side quote; 60 are required. No verdict beyond NEEDS_FORWARD_DATA and no promotion.

## Parlay readiness and next work

This round built **0** paper 750x+ combinations, obtained **0** maker prices and settled **0/0** priced combinations. Full-day totals, model joint chance and fill haircut are unknown. Before fees, 750x / 1000x require **.133333% / .100000%** joint hit probability; the model-to-break-even gap is unknown. Newly independently graded 75–85% / 85–95% legs: **0 / 0**. The [scoreboard entry](SCOREBOARD_ENTRY.md) reports available sport and market splits; the [idea handoff](IDEAS_AND_CLAIM.md) has five ranked research leads and a falsifiable open claim. The catalog, playbook and shadow tables are outside this round's explicit write boundary.

Firecrawl used **0 credits** this round; live balance was **57,529** at 8:39 AM PT, above the 15,000 reserve, subject to concurrent use. The off-feed collector was alive and untouched. The status script was run through a round-local wrapper using a read-only DB connection, so its report was written only in this round. No bets, orders, RFQs, venue tickets or pushes. No 2026–27 historical holdout or named sealed pool was opened; no prior preregistration, frozen list, real-bet data, recorder, watchdog or app was changed. Local commits only.
