# Head coach: round 71 proved we cannot trust old prices as fills

Round 71 exposed the central weakness: paper asks were saved 5–38 minutes before the decision, and goalie page changes were not independently timed news. Neither is evidence of an available trade. This round tested whether the NHL rink pattern can improve an actual pregame shot prediction, without using future shot attempts. It did not pass. Next, build player-level forecasts from complete historical data and collect truly simultaneous, depth-stamped native asks; do not retune this exposed sample.

## NHL visitor shots: NOT_GO for this historical model

The [plan](PREREG.md) was committed as `843246da2d892afce1066782d300c193441abef7` before scoring. We used earlier seasons to estimate each rink's visiting-shot rate, adjusted for each visiting team's rate at other rinks and shrunk toward zero. We added that factor to a simple prior-games-only team shot forecast, then checked whether 30+ or 35+ shots occurred. Lower log loss is better; the table's gain is baseline loss minus rink-model loss. Positive would favor the rink model.

| Completed season / visitor target | Games | Baseline → rink log loss | Gain, 95% game interval | BY q, two targets |
|---|---:|---:|---:|---:|
| 2024–25, 30+ | 1,151 | 0.66326 → 0.66462 | −0.00136 [−0.00770, +0.00527] | 1.000 |
| 2024–25, 35+ | 1,151 | 0.41115 → 0.40956 | +0.00159 [−0.00314, +0.00628] | 1.000 |
| 2025–26, 30+ | 1,074 | 0.64833 → 0.64860 | −0.00027 [−0.00723, +0.00639] | 1.000 |
| 2025–26, 35+ | 1,074 | 0.37601 → 0.38036 | −0.00435 [−0.00996, +0.00110] | 0.366 |

In 2025–26, for 30+ shots the baseline forecast 40.99%, the rink model 40.62%, and 35.85% occurred; Brier worsened from 0.22818 to 0.22835. For 35+ the forecasts were 13.76% and 13.73%, versus 13.04% observed; Brier worsened from 0.11059 to 0.11176. The two-sided tests were corrected within the two registered targets per season; four tests were run in total. These local corrections do not account for all earlier adaptive research.

The result is **NOT_GO for this fixed predictive model**, not proof there is no rink effect or player-prop edge. Both seasons were previously exposed, so this is a historical replay, not fresh validation. The prior game-average baseline is crude and resets each season; it excludes lineups and opponents. Earlier rink factors use recorded shot attempts only in training, not future attempts. We retained 29 and 27 prior-matched arenas, excluding 125 and 195 games respectively; arena naming changes or new venues can cause exclusions, so this is not a complete NHL population. Dependence across teams and dates, venue attribution and official source counts remain imperfectly checked. No Kalshi ask is in this historical slice, so market log loss, execution and ROI are unknown. The named sealed pools and current historical 2026–27 holdout stayed closed.

[Code and results](nhl_shots_results.json) include Brier and calibration; [an independent reconstruction](verification.json) matched all four game counts and baseline losses using only earlier dates. It did not independently authenticate raw data, the rink-factor formula, or the bootstrap. Round 4's earlier next-season rink-rate correlations of 0.35 for shots and 0.43 for hits are separate, already-exposed descriptive results, not proof of prices or scorekeeper causation.

## Forward tests: no new verdicts

The [local status refresh](results/STATUS.md) at 11:10 PM PT Nov 28 ran the existing `report_status.py` with a read-only database and local output path. The original program would write to a shared file and open its database for writes; it was not run unmodified. It shows W1a 15 entries, W1e 22, W1a2 14 and W1m 244 rung entries, all **zero internally graded**. S1P has 23 entries and zero internally graded; N1b has zero signals. Its displayed generic price moves are not verified closing-line value.

The following settlement matches are **reused** from round 70 through 5:24 PM PT; they are not new independent grades. Quote freshness, size and scalar settlement still need verification. W1m repeated rungs within a game are dependent.

| Forward test | NFL | College football | Decision gate |
|---|---|---|---|
| W1a late wind unders | 2/2, +98.50% at saved ask; +94.57% at +1¢ | 7/11, +22.66%; +20.28% at +1¢ | ≥40 windy games per sport plus original cost/accuracy tests |
| W1e early wind unders | 2/2, +81.97%; +78.67% at +1¢ | 10/18, +4.82%; +2.82% at +1¢ | Same original sport-specific gates |
| W1a2 venue-adjusted wind | 1/1, +85.39%; +81.97% at +1¢ | 7/11, +22.66%; +20.28% at +1¢ | ≥40 per sport for this exploratory variant |
| W1m wind model rungs | 27/32 in 2 games, +58.82%; +55.85% at +1¢ | 97/181 in 11 games, +6.12%; +4.00% at +1¢ | Original wind and proper-score gates |

For S1L, 2,505 matched rungs in 24 games gave model/midpoint log loss **0.459918 / 0.459574**, difference **+0.000344** with game interval **[−0.000740, +0.001392]**; model/midpoint/actual were 41.92% / 42.00% / 42.36%. This is a midpoint, not executable ask, comparison; 74 nonbinary scalar results and identity checks remain unresolved. S1P's 21 matched picks across 11 games were 8 wins, **−20.95%** at saved ask plus fee, **−22.63%** at +1¢; its model/ask log loss was **0.62461 / 0.59758** with difference interval **[−0.00547, +0.05008]**. S1 requires its full original gates, including 150 legs, before a decision; the rungs are not independent games.

N1b has **0 signals and 0 verified 30-minute follow-ups** against its ≥100-signal gate. CLV is unknown. N1c has no independently timed, identity-verified goalie signal; page changes alone do not satisfy its ≥60-signal test. All forward verdicts remain **NEEDS_FORWARD_DATA**. [Prior reconciliation](../round_70/reconciliation.json) and [round 71 audit](../round_71/REPORT.md) document the limits. Fee numbers use the proxy `0.07 × P × (1−P)` and are not proven fills or actual fee rounding.

## What to build next

The best follow-up is complete 2021–25 player-level NHL shot histories, prior-only team/arena mappings and separately recorded pregame active-status forecasts. Freeze predictions before capturing exact native asks and depth. Independently identify goalie confirmation time and the expected starter before testing a price response. Five ranked new off-feed hypotheses and a falsifiable open claim are in [the handoff](IDEAS_AND_CLAIM.md). Shared catalog, playbook and shadow tables are outside this round's write scope; no feature was promoted.

## Parlay readiness and resources

This round built **0** paper 750x+ combinations, received **0** actual fill quotes and settled **0/0**; cross-lane daily counts are unknown. Fair break-even before costs is **0.1333% at 750x** and **0.1000% at 1000x**; actual payout and the model-to-break-even gap are unknown. No newly verified independent 75–<85% or 85–<95% legs. [Scoreboard](SCOREBOARD_ENTRY.md) includes market and calibration comparisons where available.

Firecrawl used **0 credits** in this round; its live balance at the check was **59,076**, above the 15,000 reserve and subject to other processes. No external pages fetched or hidden instructions encountered. The collector was running and was not edited. No bets, orders, RFQs, exchange tickets or pushes.
