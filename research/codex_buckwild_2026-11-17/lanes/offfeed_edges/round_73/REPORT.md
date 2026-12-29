# Head coach: round 72 had a team forecast, not a player edge

Round 72's rink factor did not improve its team-shot forecast, and the small player test from round 55 covered only the first 20 games of each season. That was too narrow. This round built a season-wide player sample and tested the same basic rink idea without using future games. The rink-adjusted forecast was worse in both historical years, but the final slice missed its minimum game count. Next drill: fix dated rink identity and build complete player history, then test against genuinely fresh, timestamped native asks.

## NHL player shots: NEEDS_DATA for the fixed historical test

The [preregistered plan](PREREG.md) was committed as `18c981ce4acb00625bc0a08b90155c82d2721efc` before collecting this round's player outcomes. We selected 120 games spread across each completed season from 2021–22 through 2025–26: **600 of 600 games were obtained**, with **23,992 player rows**. Each game's player shots were checked against official play-by-play and team totals; the separate [file audit](verification.json) found no duplicate player-game IDs and kept **5,355 zero-shot skater rows**. The audit checks the extract, not the official source responses independently. The 2026–27 historical season remained sealed.

We estimated the rink factor using only earlier seasons, then added it to a player's own past sampled shots. Positive improvement would favor the rink adjustment. Each player's prior was updated only after a game date; we did not use that game's playing time as an input.

| Historical replay / shots floor | Appearances / games | Baseline → rink log loss | Improvement, 95% game interval | Validation BY q |
|---|---:|---:|---:|---:|
| 2024–25, 2+ | 1,865 / 111 | .63136 → .63201 | −.00065 [−.00184, +.00053] | — |
| 2024–25, 3+ | 1,865 / 111 | .47594 → .47642 | −.00047 [−.00156, +.00068] | — |
| 2025–26, 2+ | 1,621 / 97 | .64021 → .64183 | −.00162 [−.00318, −.00014] | .102 |
| 2025–26, 3+ | 1,621 / 97 | .50214 → .50354 | −.00139 [−.00292, +.00006] | .102 |

The preregistration required **at least 100 games in each replay year**; the 2025–26 slice has 97. Therefore **NEEDS_DATA**, not a passed or failed minimum-size test. The intervals and q values are descriptive under that missed gate; four calculations ran, with the two validation thresholds in the stated local BY family. In 2025–26 the 2+ forecast averaged **49.90% baseline / 49.82% rink**, but **43.12%** hit; Brier worsened **.22439 → .22504**. The direction does not support this fixed adjustment, but the sample shortfall and exposed seasons prevent a conclusive claim.

This was a deterministic sample, not all games. The replay includes skaters known after the fact to have played, so it does not predict who would play. Conservative venue-label matching excluded **162 / 414** visiting-skater rows in 2024–25 / 2025–26, and **133 / 124** more lacked three prior sampled appearances; rink names do not prove physical identity. Players and teams recur across games, so game-only intervals miss some dependence. Both years have been examined previously and are not fresh blind validation. [Independent baseline reconstruction](baseline_verification.json) matched counts and baseline scores, but did not independently rederive the rink factors, bootstrap or source data. There were **no historical matched native asks**, so price-based ROI, stress, market log loss and a player-prop edge are unknown. No feature was promoted.

## Forward paper: still collecting, no decision

The existing cohort was frozen at **5:24 PM PT Nov 28**; we refreshed its public exact-ticker settlements as of **12:16 AM PT Nov 29**, querying 139 additional markets and reusing 2,841 earlier receipts. It is an overlapping, previously examined cohort, not 2,980 fresh opportunities. [Results](reconciliation.json) and an [independent arithmetic check](forward_verification.json) use the same saved receipts. They do not prove actual execution, available size, game identity or source-response authenticity. The collector's read-only [status](results/STATUS.md) still shows zero internally graded records.

| Paper test | NFL results | College football results | Saved-ask ROI with fee; +1¢ stress |
|---|---|---|---|
| W1a late wind under | 2/2 games | 9/13 games | NFL +98.50%; +94.57%. College +33.94%; +31.33%. |
| W1e early wind under | 2/2 games | 10/19 games | NFL +81.97%; +78.67%. College −0.64%; −2.53%. |
| W1a2 venue-adjusted under | 1/1 game | 9/13 games | NFL +85.39%; +81.97%. College +33.94%; +31.33%. |
| W1m model rungs | 27/32 rungs, 2 games | 115/212 rungs, 13 games | NFL +58.82%; +55.85%. College +9.29%; +7.08%. |

These fee-proxy returns use the recorded price, not verified fills. The college W1a ROI interval is **−13.32% to +80.84%** and W1m is **−25.00% to +44.06%**. NFL has only two games, so its apparent precision is misleading. Rungs in one game are dependent. The original W1 gate requires **40 windy games per sport** plus its other conditions; all wind verdicts remain **NEEDS_FORWARD_DATA**.

For NBA **S1L**, 2,611 binary rungs in 25 games gave model / market **midpoint** log loss **.460480 / .460415**; model-minus-mid **+.000065 [−.001107, +.001187]**. Model / midpoint / hit averages were **41.82% / 41.94% / 42.05%**. Another **74 nonbinary settlements were excluded** rather than guessed. Midpoint is not an executable ask. **S1P** matched **10/23 picks in 12 games**, saved-ask ROI **−10.70% [−38.67%, +25.30%]**, and **−12.57%** at +1¢. Model / ask log loss was **.61848 / .60004**, model-minus-ask **+.01844 [−.01635, +.04478]**; model / ask / hit **51.51% / 46.87% / 43.48%**. S1P has fewer than 150 legs; S1L's rung count exceeds 150 but still has unresolved scalar, identity and full-cohort checks. Neither satisfies the complete original decision gates.

**N1b** has **0 signals and 0 verified 30-minute follow-ups**, versus 100 required; CLV is unknown. For **N1c**, earlier page changes still lack independently authenticated first-public confirmation, expected starter and matched current price; no verified signal against its 60-signal gate. Both remain **NEEDS_FORWARD_DATA**. The original status program's generic price-move output is not verified CLV.

## Next drill, score and resources

Collect complete recent-season player game history, authenticate physical-rink transitions and timestamped active lists, then freeze a new independent forecast before capturing exact native asks, size and final settlement. The current factor stays research-only. [Five ranked ideas and a falsifiable open claim](IDEAS_AND_CLAIM.md) are kept locally because the shared catalog, playbook and shadow tables are outside this round's permitted write scope.

The [scoreboard](SCOREBOARD_ENTRY.md) gives sport and market breakdowns. This round built **0** paper 750x+ combinations, received **0** maker prices and settled **0/0**. Cross-lane daily totals, actual payout and calibrated joint chance are unknown. Gross break-even is **0.1333% at 750x** and **0.1000% at 1000x**; no gap or EV is claimed. No newly verified independent 75–<85% or 85–<95% legs were added.

Firecrawl used **0 credits** this round; the live balance was **58,769** at 12:14 AM PT, above the 15,000 reserve and subject to other activity. No pages were fetched. The existing collector was running and was not edited. Paper only; no bets, orders, RFQs, exchange tickets or pushes.
