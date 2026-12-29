# Head coach: the baseline needed a real drill, not another story

Round 75's correction looked better on the same data that inspired it. It did not prove a tradable edge and still assumed we knew who would play. This round tested whether recent sampled shots add anything to that corrected forecast. Both directions were worse in the exposed validation replay. Next drill: get complete prior player histories and a roster known before the game; freeze predictions before collecting native Kalshi asks.

## NHL shots: NOT_GO for these fixed historical adjustments

The [preregistration](PREREG.md) was committed as `6723d44ee` before scoring. We compared a corrected player forecast with two fixed alternatives: one leans toward the player's last three **sampled** appearances, the other leans away. Positive numbers in the table favor the alternative. Eight comparisons ran across two seasons; the four validation comparisons were adjusted together (BY). These seasons were previously examined, so this is a developmental replay, not independent proof.

| Exposed 2025–26 test | Appearances / games | Baseline → alternative log loss | Improvement, game-clustered 95% interval | Date-clustered 95% interval | BY q |
|---|---:|---:|---:|---:|---:|
| 2+ shots, persistence | 2,529 / 148 | .63043 → .63084 | −.00041 [−.00401, +.00321] | [−.00399, +.00315] | 1.0000 |
| 2+ shots, reversal | 2,529 / 148 | .63043 → .63704 | −.00661 [−.01020, −.00282] | [−.01025, −.00293] | .00333 |
| 3+ shots, persistence | 2,529 / 148 | .48737 → .48857 | −.00120 [−.00486, +.00242] | [−.00472, +.00205] | 1.0000 |
| 3+ shots, reversal | 2,529 / 148 | .48737 → .49371 | −.00633 [−.01008, −.00265] | [−.00969, −.00292] | .00500 |

All four alternatives also worsened log loss in exposed 2024–25, with 2,831 appearances across 164 games. Negative significant results indicate the fixed reversal was worse, not an opportunity to reverse trade. Game and date intervals do not fully account for repeated players or buildings, or the wider research search. The recent games are from a sampled dataset, not necessarily the player's actual three most recent games. The sample includes only players who actually appeared; a usable pregame roster was not available. Strict venue matching excluded 288 and 576 skater rows in the two years, with further exclusions for short player history.

In 2025–26, 2+ occurred **42.31%**, versus baseline **44.25%**, persistence **43.51%** and reversal **45.03%**; baseline/persistence/reversal Brier was **.219655/.219654/.222509**. For 3+, observed was **22.22%**; baseline/persistence/reversal **22.47%/21.84%/23.35%** and Brier **.158232/.158638/.160654**. The [baseline check](verification.json) matched the prior round's corrected scores and sample counts. Its first attempt compared against R75's *uncorrected* baseline and failed; mapping to that round's corrected challenger fixed the check. It does not independently verify the new formula, resampling or source responses.

No native matched ask or depth was available. Model-versus-market loss and calibration, executable return, fees and +1¢ stress are **unknown**. Confidence that either adjustment identifies a profitable edge is **unknown**. No feature was promoted or wired.

## Forward paper results: still too few for a verdict

The existing status program was run with a read-only database and its output redirected into [this round](results/STATUS.md); at 1:39 AM PT it showed zero internally graded rows. A bounded [public settlement reconciliation](reconciliation.json) reused all **2,980** already captured final ticker receipts from round 73 and queried **0** new tickers, for entries through 1:39 AM PT. This overlaps the prior results, does not establish an executable fill, and excludes future and nonbinary settlements. A generic price-movement field in the status script is not verified CLV.

| Frozen paper test | NFL | College football |
|---|---|---|
| W1a late windy under | 2/2 games, saved-ask ROI +98.50%; +1¢ +94.57% | 9/13 games, +33.94% [−13.32%, +80.84%]; +1¢ +31.33% |
| W1e early windy under | 2/2 games, +81.97%; +1¢ +78.67% | 10/19 games, −0.64% [−41.75%, +40.47%]; +1¢ −2.53% |
| W1a2 venue-adjusted under | 1/1 game, +85.39%; +1¢ +81.97% | 9/13 games, +33.94% [−13.32%, +80.85%]; +1¢ +31.33% |
| W1m model rungs | 27/32 rungs, 2 games, +58.82%; +1¢ +55.85% | 115/212 rungs, 13 games, +9.29% [−25.00%, +44.06%]; +1¢ +7.08% |

Intervals are game-clustered and fee-adjusted using the saved-ask proxy. The tiny NFL samples cannot support precision; multiple rungs in a game are dependent. Every wind verdict remains **NEEDS_FORWARD_DATA**: at least 40 qualifying windy games per sport and all other original gates are required.

For NBA **S1L**, 2,611 binary rungs in 25 games produced adjusted/market-mid log loss **.460480/.460415**, difference **+.000065 [−.001107, +.001187]**. Model/mid/hit averages were **41.82%/41.94%/42.05%**. Another 74 nonbinary settlements were excluded; a midpoint is not an executable ask. **S1P** had 10 wins in 23 picks across 12 games, saved-ask ROI **−10.70% [−38.67%, +25.30%]**, **−12.57%** at +1¢. Prior matched model/ask log loss was **.61848/.60004**. S1P is below 150 legs; S1L also needs full-cohort identity and settlement checks. Both remain **NEEDS_FORWARD_DATA**.

**N1b** has zero signals and zero verified 30-minute follow-ups versus 100 required. **N1c** was not newly reconciled; the prior round found no independently verified qualifying signal versus its 60-signal gate. CLV is unknown and both remain **NEEDS_FORWARD_DATA**.

## Physical rink source and the next drill

The [dated rink seed](arena_identity_seed.csv) retains the partial Arizona/Utah map and adds contemporaneous 2025–26 Utah evidence: an [NHL game recap](https://www.nhl.com/news/calgary-flames-utah-mammoth-game-recap-october-15-2025) and [team schedule](https://www.nhl.com/utah/news/utah-mammoth-announce-2025-26-regular-season-schedule-release-7-16-25) name Delta Center. These are related NHL sources, not an independently sourced full map; verify each game venue and find an independent contemporary source. No replay in this round used the updated seed. [Five ranked ideas and a falsifiable open claim](IDEAS_AND_CLAIM.md) remain local because the explicit write boundary excludes the shared catalog, playbook and model files.

**Holdout contamination:** a search for historical Utah arena evidence unexpectedly returned current-season Utah game-result snippets, and a historical NHL page displayed current-season news headlines. The sealed 2026–27 dataset was not opened and none of these results was used in the test, but this researcher was incidentally exposed to current-season Utah outcomes. Do not treat those Utah games as an untouched blind holdout for this line of research; document and independently adjudicate any later prospective evaluation. This was an error in source selection.

This round built **0** 750x+ paper combinations, obtained **0** maker prices, and settled **0/0**. Cross-lane daily totals, actual payout and calibrated joint chance are unknown. Gross break-even is **0.133333% at 750x** and **0.100000% at 1000x**; EV and the distance to break-even are unknown.

Firecrawl credits used this round: **0**; live balance was **58,414** at 2:04 AM PT, above the 15,000 reserve, subject to other activity. No billed scrape ran because its collector writes outside this round's allowed folder. The collector was alive at the status check and was not edited or restarted. No orders, RFQs, bets, exchange tickets or pushes were made.
