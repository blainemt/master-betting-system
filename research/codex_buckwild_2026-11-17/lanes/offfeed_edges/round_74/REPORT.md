# Head coach: more games did not rescue the rink adjustment

Round 73's player test was too small under its own rule, and its rink names were not proof of building identity. This round added games without changing that old test. The new, larger replay still made the player-shot forecasts worse in 2025–26. Stop treating this particular rink multiplier as a player-prop edge. The next drill is a dated physical-rink identity and a forecast that knows who is expected to play; then freeze forecasts before checking real asks.

## NHL shots: NOT_GO for this fixed historical replay

The [plan](PREREG.md) was committed as `b7437c27f025fb39da7cf3fa1428fbf07afdcaac` before fetching the extra game outcomes. We added 299 of 300 requested recent-season games to round 73's 600 games. One request disconnected; there was no replacement. Each accepted game passed the collector's official boxscore versus play-by-play shot checks. The independent [extract audit](verification.json) found no duplicate player-game records and preserved 2,734 zero-shot skater rows in the extra sample; it did not authenticate the NHL responses independently.

| Exposed replay season / shots | Skater appearances / games | Baseline → rink log loss | Baseline minus rink loss, 95% game interval | Validation BY q |
|---|---:|---:|---:|---:|
| 2024–25, 2+ | 2,831 / 164 | .63237 → .63246 | −.00009 [−.00122, +.00106] | — |
| 2024–25, 3+ | 2,831 / 164 | .47214 → .47208 | +.00005 [−.00095, +.00110] | — |
| 2025–26, 2+ | 2,529 / 148 | .64194 → .64348 | −.00154 [−.00280, −.00030] | .0228 |
| 2025–26, 3+ | 2,529 / 148 | .49283 → .49429 | −.00147 [−.00264, −.00037] | .0228 |

Positive differences would favor the rink adjustment. The sample exceeded the new minimum of 1,000 appearances and 100 games in both replay years, but the required positive 2+ improvement in both years and positive validation interval failed. The four comparisons were run as registered; the two validation thresholds form this round's BY family. This adjustment did worse on both validation thresholds, but the same seasons and rink method were already examined in earlier rounds. These intervals and q values do not account for the wider history of exploration, so they are descriptive rather than fresh confirmatory evidence. Games were resampled; repeated players, teams, dates and arenas create additional dependence.

For 2025–26 2+ shots, the observed rate was **42.31%**, versus **49.59%** for both the baseline and adjusted forecast. Brier worsened **.22480 → .22544**. Both models were conditional on players actually appearing, which cannot select available players before a game. Strict name checks excluded **288 / 576 skater rows** in the two replay seasons; they did not establish that a rink name refers to the same physical building. More exclusions came from fewer than three prior appearances. The [separate baseline reconstruction](baseline_verification.json) matched counts and scores, but did not independently recalculate the rink factor, interval or source data. The current 2026–27 historical holdout was not opened.

There were **no matched historical Kalshi asks or confirmed fills**. Model-versus-market loss, fee-adjusted return, +1¢ stress and any trading edge are unknown. No feature was promoted.

## Forward paper: still collecting

The collector's locally sandboxed [status](results/STATUS.md), refreshed at 12:45 AM PT Nov 29, still reports **zero internally graded records**. The following outcomes are the **previous round's overlapping public-settlement reconciliation**, not newly authenticated fills or independent new cohorts. Scalar outcomes and unresolved identity/settlement cases remain caveats.

| Frozen paper test | NFL | College football |
|---|---|---|
| W1a late windy unders | 2/2 games; saved-ask ROI +98.50%, +1¢ +94.57% | 9/13; ROI +33.94% [−13.32%, +80.84%], +1¢ +31.33% |
| W1e early windy unders | 2/2; ROI +81.97%, +1¢ +78.67% | 10/19; ROI −0.64%, +1¢ −2.53% |
| W1a2 adjusted windy unders | 1/1; ROI +85.39%, +1¢ +81.97% | 9/13; ROI +33.94%, +1¢ +31.33% |
| W1m model rungs | 27/32 rungs, 2 games; ROI +58.82%, +1¢ +55.85% | 115/212 rungs, 13 games; ROI +9.29% [−25.00%, +44.06%], +1¢ +7.08% |

Rungs within a game are dependent. Each wind verdict remains **NEEDS_FORWARD_DATA**: the original threshold is 40 windy games per sport plus its other requirements. New entries in the collector inventory have not been reconciled here.

For NBA **S1L**, the prior reconciliation had 2,611 binary rungs in 25 games, adjusted model versus market **midpoint** log loss **.460480 / .460415**, difference **+.000065 [−.001107, +.001187]**. It excluded 74 nonbinary settlements. **S1P** had 10 wins from 23 picks in 12 games, saved-ask ROI **−10.70% [−38.67%, +25.30%]**, or **−12.57%** at +1¢. S1P model / ask loss was **.61848 / .60004**. S1P is below 150 legs, and S1L still needs full-cohort, identity and scalar checks. Both remain **NEEDS_FORWARD_DATA** under the complete decision rules; a midpoint is not an executable ask.

**N1b:** 0 signals and 0 verified 30-minute follow-ups versus 100 required, so CLV is unknown. **N1c:** the previously documented pages do not establish independently authenticated first-public confirmation, expected starter and matched timely price; no verified signal against its 60-signal gate. Both remain **NEEDS_FORWARD_DATA**. The status program's generic price-move calculation is not verified CLV.

## Next drill and resources

Build a separately sourced dated physical-rink map, especially where teams moved, and test the map against a frozen, participation-aware player model before any new prospective market screen. [Five ranked ideas and an original falsifiable claim](IDEAS_AND_CLAIM.md) are kept in this round; the explicitly narrower round write boundary prevents editing the shared catalog, playbook or integration tables. All features remain research-only.

The [scoreboard](SCOREBOARD_ENTRY.md) includes the available sport and market splits. This round built **0** paper 750x+ combinations, obtained **0** maker quotes and settled **0/0**. Daily cross-lane totals, actual payout, haircut and calibrated joint chance are unknown. Gross break-even is **0.133333% at 750x** and **0.100000% at 1000x**; no ticket EV or distance to break-even is claimed.

Firecrawl used **0 credits** this round; the live balance was **58,586** at 12:46 AM PT, above the 15,000 reserve, subject to other account activity. No Firecrawl pages were fetched. The existing collector was running and was not edited. No bets, orders, RFQs, exchange tickets or pushes were made. No protected holdout, frozen protocol, live model, recorder, watchdog or app was changed.
