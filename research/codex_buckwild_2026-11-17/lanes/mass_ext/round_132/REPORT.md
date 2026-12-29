# Head coach: a good guard is not a working edge search

Round 131 caught a real weakness in a legacy admission loader and correctly refused to call market metadata executable. But synthetic checks and a census still produced no predictive or economic result. This round tested a new, fixed NBA schedule-density feature. The lesson is blunt: adding simple congestion counts did not improve these game-total forecasts; the next drill needs accurate schedule and lineup context and an authenticated native-ask cohort, not more slices of the same unpriced replay.

**Verdict: NOT_GO** for all four preregistered historical predictive comparisons; **NEEDS_FORWARD_DATA** for feature-matched native-ask economics and any promotion. The [preregistration](PREREG.md) was committed as `efec9a115` before the analysis. No model, rule, bet, ticket or survivor was promoted. This is chronological development on repeatedly exposed old seasons, not fresh independent OOS proof.

## The drill and its results

For each team, the challenger added indicators for at least two prior games in the preceding three days and at least three in the preceding five days. The baseline already knew each team's prior-ten scoring, scoring allowed, win rate, latest margin and back-to-back status. Separate models predicted synthetic full-game scores above 240.5 or below 210.5. Both teams needed ten eligible prior games and at least two home and two away games in those ten. Discovery fit used **2,096 games** in 2022–24; validation had **1,054 games over 144 dates** in 2024–25 and **1,053 games over 144 dates** in 2025–26. In the respective validation years, the home three-in-four indicator appeared in 273/292 games and away in 278/274; home four-in-six in 328/322 and away in 313/323. These counts are game appearances, not independent market opportunities.

Log-loss gain means baseline loss minus challenger loss, so positive favors the challenger. The four two-sided tests below were adjusted using BH and BY over six preregistered slots, including two unavailable economic slots fixed to p=1. The intervals are conditional on the fitted models. Date sign flips require a symmetry assumption; repeated-team dependence, model-fit uncertainty and adaptive past research are not fully captured.

| Synthetic outcome / fit | 2024–25 gain | 2025–26 gain | Pooled gain | Game-cluster 95% CI | Date-cluster 95% CI | Two-sided p | BH / BY q |
|---|---:|---:|---:|---|---|---:|---|
| >240.5 / ridge | −.001717 | −.003748 | −.002732 | [−.005692, +.000186] | [−.005563, +.000079] | .06015 | .18044 / .44208 |
| >240.5 / unpenalized | −.001744 | −.003775 | −.002759 | [−.005746, +.000154] | [−.005625, +.000064] | .05625 | .18044 / .44208 |
| <210.5 / ridge | −.001604 | +.000429 | −.000588 | [−.001947, +.000766] | [−.001982, +.000800] | .41163 | .61744 / 1.00000 |
| <210.5 / unpenalized | −.001624 | +.000431 | −.000597 | [−.001972, +.000754] | [−.002003, +.000851] | .40953 | .61744 / 1.00000 |

All four gates failed, including the required positive year-by-year gains, positive interval lower bounds and BY q≤.10. These results do not establish that fatigue never matters. For the ridge high tail, observed / baseline / challenger rates were **27.34% / 27.12% / 26.96%**, log losses **.559302 / .562034**, Brier **.188370 / .189380**. For the low tail they were **17.37% / 16.67% / 16.69%**, log losses **.435814 / .436402**, Brier **.134919 / .135272**. These are model-versus-model metrics, not market comparisons.

Source-hash, reconstruction and sample gates passed. As in round 130, source files and validity checks exclude 10, 8, 4 and 8 games across the four seasons; seven 2024–25 games were already absent from the source. These gaps can undercount congestion, and teams' true schedule, source publication timing, neutral sites, corrections and availability are not independently authenticated. Histories reset each season and update after whole dates, so early season prior games are unavailable and no same-day game can enter a feature. Travel, player minutes, injury status and game start times are absent. [Results](results.json) and [study](study.py) preserve the full calculation; [verification](verification.json) recomputes losses, CIs, p-values and BH/BY from saved forecasts but does not independently rebuild features or fit models.

## Economic search and parlay readiness

There were **4 predictive tests, 0 priced cells, 0 economic tests, 0 economic discoveries and 0 survivors**. The heterogeneous inherited lane tally is **11,386 → 11,390**; it is not a unique-cell count or a global FDR denominator. [Local counts](TEST_COUNTS.csv) record actual execution separately from six planned slots. A native side-specific ask, positive size, valid matching settlement, clock provenance and prior forecast custody were not established. Market log loss, fee-adjusted ROI, +1¢ ROI and their intervals are therefore unavailable. A synthetic total is not a Kalshi contract or a fill.

[Scoreboard](SCOREBOARD.md) carries previously exposed model-versus-ask comparisons with their source limitations. This round built **0** paper tickets at 750x or more and observed **0** maker prices and **0** newly settled ticket hits; system-wide daily totals are unknown. Gross payout-implied break-even is **0.133333% at 750x** and **0.100000% at 1000x**, before costs. The calibrated joint probability, actual fill and joint-to-payout edge gap remain unknown. There are no newly graded independent legs in either the 75–<85% or 85–<95% bucket.

## Next drill

Reconstruct a season-complete, independently verified NBA team schedule, including missing games, start times and travel; test a frozen travel × congestion interaction in both directions against an equally penalized baseline, using older seasons and leaving 2026–27 sealed. In parallel only within authorized scope, establish a timestamped, sized native-ask-to-final-settlement chain before freezing a full economic search family; report every tested cell and prospective custody and do not treat depth as a fill. A survivor requires independent confirmation, and any large-ticket edge additionally needs calibrated dependence and observed maker pricing.

**[OURS, OPEN; archive novelty unverified]** Missing schedule games could attenuate or reverse a congestion interaction more for traveling teams than home teams. Falsify with independently complete schedules, a prespecified two-sided missing-game sensitivity and game-clustered historical validation; this round did not measure that interaction.

Paper only. No orders, bets, RFQs, Kalshi/Dabble tickets or changes to protected services, data, sealed holdouts or models. Local commits only.
