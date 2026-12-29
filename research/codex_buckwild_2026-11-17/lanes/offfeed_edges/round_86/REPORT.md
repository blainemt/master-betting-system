# Head coach: round 85 ran a cleaner test, but the market evidence was still weak

The last round showed that its rink adjustment failed against a recent team baseline. Good: it did not promote it. Weak: it repeated paper returns without checking whether saved prices matched the original snapshots. This round checked both the windy under and its over control. The saved numbers line up with captured quotes, but we still cannot prove a fill or the final payout. Next drill: record actual HTTP response receipt time, exact-side depth and settlement value in a separate prospective research collector, then freeze and score new paper decisions. Do not edit the running collector.

## Verdict: NEEDS_FORWARD_DATA

The [audit plan](PREREG.md) was locally committed as `67f7edd079fd4eb9b436abbf64f33656f0bb0232` before the calculations. It re-examines the already-frozen W1a/W1c cohort, so these are previously exposed results, not independent confirmation. For each result, ROI includes the approximate fee in the cost denominator; older reports divide by price alone. They are not directly comparable.

| Frozen paper side | Matched wins / games | Mean saved ask | ROI after fee [95% game interval] | At +1¢ |
|---|---:|---:|---:|---:|
| NFL under | 2/2 | 49.50¢ | +95.16% [+82.67%, +109.47%] | +91.42% |
| NFL over control | 0/2 | 52.00¢ | −100% [−100%, −100%] | −100% |
| CFB under | 9/13 | 50.38¢ | +32.80% [−12.88%, +78.12%] | +30.30% |
| CFB over control | 4/13 | 50.69¢ | −41.32% [−85.42%, +4.52%] | −42.42% |

These are saved-price **proxies**, not verified fills. Two NFL games cannot support the bootstrap uncertainty: resampling two wins or two losses produces misleadingly narrow intervals and spuriously tiny p-values. The preregistered four-cell bootstrap yielded NFL BY q=.000833 for both cells and CFB BY q=.322 for both; the NFL values are not credible evidence of an edge. BY covers only this round's four tests, not the wider adaptive research history. The original gate needs at least **40 qualifying windy games per sport**, plus its other conditions. All four cells are below that gate. Confidence in a profitable edge: **unknown**.

The [code and audit](audit.py) used the read-only DB and previously saved settlement receipts, through Nov 29 03:55 AM PT; [results](audit_results.json) and an [independent point-estimate recomputation](verification.json) are saved. Of 30 paper rows, all 30 have a matching exact-ticker, same-side saved price and active-status snapshot, recorded before the decision, with matching event ticker and final binary YES/NO result in the saved receipt. All 30 recorded forecast times precede the decision. Snapshot label age was 5.02–38.18 minutes. The 15 YES rows have positive saved YES-ask size; NO-ask size is not directly stored for the 15 NO rows, although the opposite YES-bid size is positive. A bid-size proxy is not independently authenticated NO-ask depth.

**Critical timing limitation:** the collector labels a whole market batch with a timestamp taken *before* its network requests, not the per-market HTTP response receipt. Its quote can also change between capture and paper decision. We cannot establish the ask and depth at decision time or claim a fill. The matching event string does not independently authenticate game identity; the settlement receipts omit actual settlement value and contract rules. The 30-row match therefore does not establish that all original W1 eligibility and settlement gates are satisfied. It excludes paper entries created after the old receipt cutoff. No new 2026–27 historical holdout was opened.

## Existing forward paper

The [local status refresh](results/STATUS.md) at 9:03 AM PT shows W1a 16, W1e 22, W1a2 15, W1m 261, S1P 23, and N1b 0 rows, with **zero internally graded**. This is not proof of zero settled markets. Below are the earlier round 80 matched-receipt estimates, with its older cutoff and ask-only ROI denominator, not new grades or fills:

- **Wind, early W1e:** NFL 2/2, +81.97% ROI, +78.67% at +1¢; CFB 10/19, −0.64%, −2.53%. **Adjusted W1a2:** NFL 1/1, +85.39%, +81.97%; CFB 9/13, +33.94%, +31.33%. **W1m:** NFL 27/32 rungs in 2 games, +58.82%, +55.85%; CFB 115/212 in 13 games, +9.29%, +7.08%. Repeated rungs are correlated; each sport needs at least 40 windy games and all original gates.
- **NBA scorekeeper S1L:** 2,611 matched binary rungs in 25 games, adjusted / market-mid log loss .460480 / .460415; difference +.000065 [−.001107, +.001187]. Actual / model / midpoint: 42.05% / 41.82% / 41.94%. Although the raw count exceeds 150, identity and settlement eligibility remain unresolved; the midpoint is not an ask. **S1P:** 10/23 picks across 12 games, saved-price ROI −10.70% [−38.67%, +25.30%], −12.57% at +1¢; model / ask log loss .61848 / .60004. Fewer than 150 picks.
- **News:** N1b has zero signals and completed 30-minute follow-ups versus 100 required; N1c has no independently authenticated first-public goalie signal with an exact-side quote versus 60 required. CLV is unknown.

The per-sport model, calibration and ROI [scoreboard](SCOREBOARD_ENTRY.md) separates new and reused figures. No model feature or rule was promoted. This round built **0** paper 750x+ combinations, priced **0**, and settled **0/0**. Day-wide totals, joint probability and maker haircut are unknown. Before fees, break-even is .133333% at 750x and .100000% at 1000x; model-to-break-even gap is unknown. New independently graded 75–85% / 85–95% legs: 0 / 0.

The [ideas handoff](IDEAS_AND_CLAIM.md) ranks five follow-ups, including a falsifiable forecast-revision versus depth claim. The shared catalog, playbook and shadow tables lie outside this round's permitted write boundary, so the handoff stays here. Firecrawl used **0** credits; a live balance check at 9:03 AM PT showed **57,498** remaining, above the 15,000 reserve; concurrent use may change it. No batch was needed for this local receipt audit. The off-feed collector was alive and untouched. No bets, orders, RFQs, exchange tickets or pushes.
