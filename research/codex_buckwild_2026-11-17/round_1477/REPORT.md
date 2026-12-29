# R1477 — NBA offense and defense form

## Head-coach review

R1476 finally put the price-free model against an independent historical bookmaker reference, and the model lost. R1463 had already tested a related separation of offense and defense per possession on a different, now-closed modern sample and found no improvement. This round extends that work to an open earlier sample with separate per-game scoring and prevention and a historical market reference; it adds no authenticated injury or closing-price evidence. The new features did not improve the incumbent. Do not promote them. The next substantive drill needs timestamped pre-tip injuries and verified closes or native asks on an eligible forward cohort.

## Registered historical look

On the same **1,224 matched 2007–08 nonneutral games** as R1476, the candidate used trailing-20 points scored and allowed with five pseudo-games, alongside the incumbent's opponent-adjusted form, Elo, rest, back-to-backs and scheduled-city travel. Forecasts and regression fits use strictly earlier dates. Lower log loss and Brier are better.

| Candidate vs comparator | Log-loss difference [simultaneous 95% CI]; Holm p | Brier difference [simultaneous 95% CI]; Holm p |
|---|---|---|
| R1476 model | +0.00011 [−0.00109, +0.00134]; 1.000 | +0.00004 [−0.00049, +0.00058]; 1.000 |
| Elo | −0.00487 [−0.01421, +0.00512]; 0.876 | −0.00197 [−0.00609, +0.00204]; 0.876 |
| Historical market | +0.02110 [+0.00458, +0.03737]; 0.0040 | +0.00869 [+0.00179, +0.01536]; 0.0048 |

Candidate / incumbent / Elo / historical-market log loss was **0.58935 / 0.58924 / 0.59422 / 0.56825**; Brier was **0.20233 / 0.20228 / 0.20430 / 0.19364**. Both market comparisons favor the market. After accounting for all ten tests across the two looks, R1476 versus Elo has Holm p **0.876** for both scores, and R1476 versus market has Holm p **0.0048 / 0.0040** for log loss / Brier; these supersede that report's four-test adjustments. Bonferroni simultaneous intervals use 99.5% marginal bootstrap quantiles, not Holm inversion. Game resampling does not account for shared teams, dates or overlapping fit histories; the ten-test correction also cannot account for the wider adaptive research history. These are exposed historical development results, not a prospective holdout.

Descriptive calibration, both sides: 70–80% forecasts averaged **74.63%**, with **207/279 (74.19%)** hits; 80–90% averaged **84.27%**, with **159/179 (88.83%)** hits. These bins are not independent tests.

## Boundaries and custody

The benchmark uses normalized two-sided historical moneylines from R1476's archived workbook, whose book, observation time and closing status are not authenticated. It is not a verified close or an executable Kalshi price. `data/odds_hist.db` contains NBA player props but no verified game-moneyline closes. The model has no authenticated pre-tip injury inputs; points scored and allowed are not injury information. Travel is a scheduled-city approximation. These missing inputs mean the complete requested model and close comparison remain incomplete.

No native Kalshi ask, fee, depth or fill is available, so paper ROI, actual-fill joint probability and 750x/1000x EV are unavailable. New independent forward legs / 750x+ paper tickets / authenticated payouts / hits: **0 / 0 / 0 / 0**. No promotion, bets, orders or RFQs.

The [preregistration](PREREG.md) and second-look entry were committed before scoring; the sample is now open at **2/3 looks**. The [results](results.json) contain the family-wide adjusted comparisons and source hashes. The synthetic feature-direction and same-date isolation test passed, and the scorer validated the prior matched IDs, dates and outcomes one-to-one. Sealed forward samples and other closed samples were not graded. NHL v1's full 16-game look cannot be made before its registered Dec 5 7:45 AM PT gate; NHL v2 is no earlier than Dec 6 noon PT. College still requires 14 dates, 200 games and applicable seals lifted. The Dec 3 forward looks remain sealed until noon PT.

Free space was below 25 GiB at the start; this round produced only small files and no bulky derived artifacts of its own to compress. Later concurrent activity raised free space to about 25 GiB. No raw or other parties' files were removed or compressed.
