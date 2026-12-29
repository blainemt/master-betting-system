# Head coach: stop stacking rink factors on a bad baseline

Round 74 correctly rejected its rink adjustment, but the underlying player forecast was too high: for 2+ shots it predicted almost 50% when 42% happened. This round drills that basic error. A simple correction improves the replay, but the same season's results helped choose it, so this is a lead—not proof the model beats Kalshi. Next, use a roster known before puck drop, dated building identities and forecasts frozen before new games.

## NHL skater shots: NEEDS_FORWARD_DATA for any promotion

The [plan](PREREG.md) was committed as `12d90a43b` before this replay. It makes the same fixed downward adjustment to 2+ and 3+ probabilities, then compares it with round 74's unchanged player baseline. Both directions were tested. Players had to have appeared, which cannot be known with certainty before the game. The 2024–25 and 2025–26 seasons were already examined; the correction was motivated by the latter. These are exposed sensitivity checks, not fresh validation.

| Season / shots | Skater appearances / games | Baseline → corrected log loss | Improvement, 95% game interval | Validation BY q |
|---|---:|---:|---:|---:|
| 2024–25 / 2+ | 2,831 / 164 | .63237 → .62404 | +.00833 [+.00425, +.01250] | — |
| 2024–25 / 3+ | 2,831 / 164 | .47214 → .46664 | +.00550 [+.00201, +.00896] | — |
| 2025–26 / 2+ | 2,529 / 148 | .64194 → .63043 | +.01151 [+.00680, +.01639] | .00060 |
| 2025–26 / 3+ | 2,529 / 148 | .49283 → .48737 | +.00545 [+.00135, +.00937] | .01140 |

Positive improvement favors the correction. Four year/threshold comparisons were run; the two validation thresholds form the local BY family. The predeclared descriptive lead gate passed, but these intervals and q values cannot undo prior exposure or the much larger history of idea searches; repeated players, arenas and dates also mean game-only intervals can be too narrow. An independent player-history reconstruction and alternate correction formula matched all four baseline and corrected scores; it did not independently verify raw NHL responses or bootstrap intervals. The first verification attempt omitted the preregistered probability clipping, failed, and was fixed before the successful check.

In 2025–26, 2+ shots occurred 42.31% of the time; the baseline predicted 49.59% and the correction 44.25%. Brier improved .22480 → .21966. At 3+, observed / baseline / corrected were 22.22% / 26.40% / 22.47%; Brier improved .16090 → .15823. These are not estimates for all listed props: strict venue checks excluded 288 and 576 skater rows in the two years, and other exclusions applied for short player histories.

No matched native Kalshi asks, available depth, or independent forecast custody exist for this replay. Market log loss, paper ROI after fees, +1¢ stress, and actual edge are **unknown**. No model, shadow feature, or existing test was changed or promoted. Confidence that this fixed correction identifies a profitable edge: **unknown**.

## Physical rink source started

The new [small, dated rink identity seed](arena_identity_seed.csv) covers Arizona's Glendale and Tempe buildings and Utah's Salt Lake City building from the 2021–22 through 2025–26 historical windows. It requires matching both the reported arena name and the season and does not assume every nominal home game was at that venue. The Arizona team used Gila River Arena through 2021–22 and then Mullett Arena; [Associated Press](https://apnews.com/article/561f0f996d24e322e89daa21f05933e0) reports the transition, while the NHL documents [Mullett’s opening](https://www.nhl.com/news/arizona-coyotes-excited-for-opener-at-mullett-arena-336879718) and [Arizona’s final game there](https://www.nhl.com/oilers/news/game-recap-coyotes-5-oilers-2-04-17-24). Utah opened at Delta Center in October 2024, documented by [the team](https://www.nhl.com/utah/news/utah-hockey-club-to-host-chicago-blackhawks-in-home-opener-on-oct-8) and [Utah Public Radio](https://www.upr.org/utah-news/2024-10-08/daily-news-utah-hockey-club-to-open-season-with-face-off-against-chicago-blackhawks). Sources are linked per row. This is a deliberately partial identity seed, not a complete rink map, a scorer index, or proof of a profitable prop edge; the independent Utah source predates the 2025–26 season and that row needs another contemporaneous check. No historical predictive test used the seed.

## Forward paper: collecting, not certified

The [fresh local status](results/STATUS.md) at 1:05 AM PT Nov 29 reports zero internally graded rows. Its generic price-movement field is not verified closing-line value. The following are the **prior round's overlapping external public-settlement reconciliation**, not new fills or fresh independent samples; scalar settlement and identity caveats remain.

| Test | NFL | CFB |
|---|---|---|
| W1a late windy unders | 2/2 games; saved-ask ROI +98.50%, +1¢ +94.57% | 9/13; +33.94% [−13.32%, +80.84%], +1¢ +31.33% |
| W1e early windy unders | 2/2; +81.97%, +1¢ +78.67% | 10/19; −0.64%, +1¢ −2.53% |
| W1a2 adjusted windy unders | 1/1; +85.39%, +1¢ +81.97% | 9/13; +33.94%, +1¢ +31.33% |
| W1m model rungs | 27/32 rungs, 2 games; +58.82%, +1¢ +55.85% | 115/212 rungs, 13 games; +9.29% [−25.00%, +44.06%], +1¢ +7.08% |

Rungs on the same game are dependent. All wind results remain NEEDS_FORWARD_DATA: at least 40 qualifying windy games per sport and all other original gates are required. Some newer inventory has not been externally reconciled.

NBA S1L had 2,611 previously reconciled binary rungs in 25 games: adjusted / market midpoint log loss .460480 / .460415, difference +.000065 [−.001107, +.001187]; 74 nonbinary settlements were excluded. A midpoint is not an executable ask. S1P was 10/23 across 12 games, saved-ask ROI −10.70% [−38.67%, +25.30%], +1¢ −12.57%; model / ask log loss .61848 / .60004. S1P is under 150 legs; S1L needs full-cohort identity and scalar checks. Both remain NEEDS_FORWARD_DATA. N1b has zero signals and zero verified 30-minute follow-ups versus its 100-signal gate; N1c has no independently verified signal against its 60-signal gate. Neither has a CLV verdict.

The running collector is alive. Its code processes each unresolved ticker and commits the settlement batch only at the end; its loop places a 300-second timeout on that whole process. The latest collector summary in its own Kalshi log is from Nov 25, while recent loop cycles took around 300 seconds and the internal database still shows zero grades. A timeout before the final commit is a **plausible** cause, not a proved root cause. The loop and its files were not modified or restarted. Next round should benchmark the read-only settlement backlog and build a bounded, independently verifiable paper reconciliation within its authorized directory; do not silently update the live DB.

## Next drill, costs and parlay readiness

Complete and independently source the rink map, then combine it with a pregame-available roster baseline and a newly frozen prospective test. Collect actual native ask, size and settlement before claiming an economic edge. [Five ranked new ideas and a falsifiable claim](IDEAS_AND_CLAIM.md) and the [scoreboard entry](SCOREBOARD_ENTRY.md) are local to this round. The narrower round write boundary excludes editing the shared catalog, playbook and integration files.

This round built **0** paper 750x+ combinations, received **0** maker quotes and settled **0/0**; other lanes' daily totals are unknown. Gross joint break-even is **0.133333% at 750x** and **0.100000% at 1000x**. Actual fills, calibrated joint chance and distance from break-even are unknown.

Firecrawl credits used this round: **0**. Live balance was **58,561** at 1:05 AM PT, above the 15,000 reserve; the guard passed for a 10-credit estimate. The authorized Firecrawl collector scripts also write shared credit logs outside this round's explicit write boundary, so no billed scrape was run. Public arena sources were checked via web search instead. No bets, orders, RFQs, tickets or pushes were made; no sealed holdout, frozen protocol, live model or protected process was touched.
