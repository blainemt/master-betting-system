# Round 50 — waiting for additional held-out comparisons

The strongest counterargument is that this round provides no new evidence that the model beats Kalshi: no new comparisons were scored. Round 48's 62 sides came from one game, so they cannot establish an edge or certify a model.

CURRENT 4 uses the unchanged [holdout preregistration](../holdout_2026-11-29/PREREG.md), first committed at 12:25:44 a.m. Pacific on November 29. This round's [preregistration](PREREG.md) was written before the checks. The engine and configuration SHA-256 hashes match the freeze.

The [schedule check](schedule_check.json), completed between 3:04:06 and 3:04:09 p.m. Pacific, returned 43 final post-T0 games: 36 men's college basketball, six NFL and one NHL. The [paper candidate audit](audit.json) found no included candidate sides for 42 of those games; the remaining game was Minnesota–Chicago, whose 62 sides were already scored in round 48. The NBA games in the returned schedule had not yet been reported final. A final game does not by itself establish a settled Kalshi contract. These checks cover the returned schedule and the existing included paper capture, not all possible sources.

Round 47's [coverage check](../round_47/coverage_verified.json) found 51 unique settled ticket-associated NFL sides without individual probability or ask observation times; they remain untimed, excluded and unscored. This is not a census of all untimed sides. Our [ticket metadata check](ticket_metadata.json) examined the 12 November 29-named ticket files: the five college basketball legs in one ticket cover games now reported final, but that ticket was placed before T0 and its legs have no individual model or ask observation times. We did not treat ticket placement or injury checks as observation timestamps. Other ticket records may exist. A recorded ask is not a fill.

**This round: 0 exposed real-Kalshi comparisons scored, 0 new held-out OOS comparisons against recorded real Kalshi asks, and 0 models or policies promoted.** No new Brier or log-loss comparison was calculated. The 62 held-out comparisons from round 48 are prior-round results and are not counted again. CURRENT 4 stays OPEN / WAITING. No production changes, bets, orders, RFQs, spending, Firecrawl calls or live database writes were made.

Next, check additional final games and settled contracts against existing timestamped model probabilities and same-side asks; score only new eligible legs under the frozen rule, keeping ticket and paper sources separate. Confidence is **high** in the counts scored and in the recorded audit, and **moderate** in the completeness of the limited source search.

VERDICT_SUMMARY: WAITING for additional settlements; 0 exposed real-Kalshi comparisons scored, 0 new held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
