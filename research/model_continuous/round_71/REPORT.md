# Round 71 — NFL holdout: model worse than the ask in one game

The strongest counterargument is that these are correlated sides from one game, including 49 opposite-side pairs; this is not 109 independent tests and cannot establish a durable edge or certify a segment. The initially settled markets may also be an unrepresentative subset of the captured slate.

**DONE for this round; CURRENT 4 remains OPEN; confidence: high in the checked counts and arithmetic, unknown in performance beyond this game.** We applied the unchanged [November 29 holdout rule](../holdout_2026-11-29/PREREG.md), with the [round preregistration](PREREG.md) written before this check. The original freeze was 12:25:44 a.m. Pacific; the production code and configuration hashes match that freeze.

At 4:13 p.m. Pacific, 109 new held-out paper-candidate sides from New England at the Los Angeles Chargers had finalized binary Kalshi settlements. They were not in earlier saved cohorts. Their model probabilities were recorded at the 10:59 a.m. paper freeze and their same-side native asks were fetched at 10:58 a.m., all before the 1:05 p.m. scheduled start. Game status was final when checked. The recorded ask is not a fill. The forecast files match their pregame seal; the model probability was recorded at the candidate freeze. The 109 sides comprise 32 props and 77 game lines, with 49 hits. An independent [verification](verification.json) rechecked all 60 distinct scored market tickers with Kalshi, source timestamps, prior-cohort exclusion, and arithmetic.

Model-minus-ask scores below use Brier and clipped log loss; positive means the model was worse. R_prod is the frozen production mapping.

| Preregistered slice | Sides | Hits | Mean model p | Mean ask | Model − ask Brier | Model − ask log loss | R_prod − ask Brier / log loss |
|---|---:|---:|---:|---:|---:|---:|---:|
| NFL props, model p 0.80–0.90 | 3 | 2 | 0.84858 | 0.61667 | +0.07958 | +0.16550 | 0 / 0 |
| Other NFL props | 29 | 13 | 0.43015 | 0.46862 | +0.01051 | −0.00495 | 0 / 0 |
| NFL game lines | 77 | 34 | 0.49378 | 0.45468 | +0.02258 | +0.06372 | 0 / 0 |
| All scored sides | 109 | 49 | 0.48662 | 0.46284 | +0.02094 | +0.04825 | 0 / 0 |

R_prod equals the ask by construction for NFL props and game lines, so its zero differences are arithmetic, not skill. Each row covers one game and one date; date-clustered intervals are unavailable. The NBA and NHL preregistered slices have 0 new scored sides this round. Ticket-associated sides were not independently rescored this round; the 51 untimed NFL ticket sides documented in round 47 remain excluded from held-out counts.

The [source audit](audit.json) and [settlement results](results.json) cover included paper candidates in the returned schedules, not every market or possible source. Of 368 newly identified candidate sides from this game, 259 were still active at the check and were excluded; no void was observed in this set. All 208 requested distinct tickers returned. A college basketball schedule response returned 50 events, so that schedule may be incomplete. No exposed comparisons were scored, and no model or policy was promoted. No production changes, bets, orders, RFQs, spending, Firecrawl calls, or live database writes were made. Next, recheck remaining unscored candidates after settlement under the same rule, without rescoring these 109 sides.

VERDICT_SUMMARY: DONE for this round; 0 exposed real-Kalshi comparisons scored, 109 new held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
