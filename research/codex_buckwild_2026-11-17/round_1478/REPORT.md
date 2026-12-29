# R1478 — NBA altitude transition replication

## Head-coach review
R1477 added offense/defense form but failed to improve the incumbent and lost to a historical price reference. R1476–77 still lack authenticated injury reports, verified game-close timing and executable Kalshi asks; the prior historical rounds and status loops have not proved a profitable ticket. R1475's altitude feature failed on the later 2008–13 sample; this final look tests the same definition on the open 2007–08 sample. It did not establish a model improvement. The next worthwhile drill is an eligible forward evaluation with authenticated injuries and timestamped prices, not another variant on this now-closed sample.

## Results: no promotion
On 1,224 matched, nonneutral 2007–08 NBA games, earlier-date walk-forward altitude model / R1476 incumbent / Elo / historical market log losses were **0.58812 / 0.58924 / 0.59422 / 0.56825**; Brier scores were **0.20185 / 0.20228 / 0.20430 / 0.19364**. Lower is better.

| Altitude candidate minus | Log-loss difference [simultaneous 95% interval]; Holm p | Brier difference [simultaneous 95% interval]; Holm p |
|---|---|---|
| R1476 incumbent | −0.00113 [−0.00313, +0.00112]; 1.000 | −0.00043 [−0.00130, +0.00047]; 1.000 |
| Elo | −0.00610 [−0.01656, +0.00426]; 0.783 | −0.00244 [−0.00688, +0.00204]; 1.000 |
| Historical market | +0.01987 [+0.00200, +0.03636]; 0.0084 | +0.00821 [+0.00093, +0.01503]; 0.0088 |

The candidate did not establish improvement over the incumbent or Elo; it performed worse than the historical market on both scores. Holm covers **all 16 tests across the three looks**, superseding earlier four- and ten-test adjustments; the R1476 incumbent versus market now has Holm p 0.0084 and 0.0064 for log loss and Brier. Intervals use Bonferroni simultaneous percentile bounds from 10,000 paired game resamples per comparison, not Holm inversion. Shared teams, dates and overlapping training fits are not captured by game resampling, and this family does not account for the wider adaptive research history. This is an exposed historical replication, not a prospective validation.

Both-side descriptive calibration: 70–80% forecasts averaged **74.63%**, with **207/275 (75.27%)** hits; 80–90% forecasts averaged **84.14%**, with **161/183 (87.98%)** hits. These are not independent tests.

## Data, custody and limits
The candidate adds R1475's four Denver/Utah scheduled-venue transition and back-to-back interaction features to R1476's Elo, opponent-adjusted form, rest and travel proxies. State updates occur after all predictions for each date; scaler and L2 logistic regression use only prior dates. The historical game and price records matched one-to-one on 1,224 games. Altitude, distance and schedule are approximations; actual travel, acclimatization and authentic pre-tip injury reports are unavailable.

`data/odds_hist.db` contains NBA player-prop prices but no verified game moneyline closes. The supplementary two-sided de-vigged historical market benchmark has unauthenticated bookmaker identity, timestamp and closing status; it is neither a verified close nor an executable Kalshi ask. Thus the complete requested injury model and database-close comparison remain incomplete. No matched Kalshi ask, fee, depth or actual fill exists: paper ROI, actual-fill joint chance and 750x/1000x expected value are unavailable. New independent forward legs / 750x+ paper tickets / authenticated payouts / hits: **0 / 0 / 0 / 0**. No bets, orders, RFQs or promotion.

The third look was registered before scoring and this sample is now **CLOSED**, including further variants and sensitivities. Other closed and sealed cohorts were not scored. The NHL v1 initial assessment requires all 16 games and its Dec 5 7:45 AM PT gate; v2 is no earlier than Dec 6 noon PT. College requires 14 dates, 200 games and applicable seals lifted. Dec 3 forward looks remain sealed until noon PT. No new prospective cohort was opened. See [preregistration](PREREG.md), [pre-score clarification](AMENDMENT.md), [results](results.json), and the registered manager look record.

The first execution stopped on an era assertion before producing predictions or scores. The adapted implementation's synthetic test verifies equivalence to R1475's features on its supported dates, altitude flag direction and same-date isolation; it does not authenticate historical data. The test passed and the fixed registered scorer ran successfully. Disk was about 9.8 GiB free, below the 25 GB threshold; this round created only small artifacts, with no bulky derived file of its own suitable for meaningful compression. No raw or other party's files were compressed or deleted.
