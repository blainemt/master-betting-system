# Head coach: round 80 found no usable rink edge

Round 80's hit difference looked somewhat repeatable, but did not pass its fixed test, and home-team style remained tangled up with the rink. It also had no player price. This round drilled a different question: does the fraction of visiting unblocked attempts recorded as shots on goal repeat at a rink after adjusting for the visiting team? The answer is **not proven**. Next drill: get dated scorer or recording-system changes and a calibrated player forecast frozen before a real, sized ask. Do not keep polishing these exposed seasons to claim a market edge.

## NHL shot classification: NOT_GO for this fixed diagnostic

The [plan](PREREG.md) was committed as `0f37f8669e2d69eed9c9a32db4447f644c60a6c0` before calculation. We predicted the fraction recorded as shots on goal rather than misses using the visiting team's earlier rate, then added or reversed an earlier rink adjustment. Positive gain means the adjustment improved log loss. The game-clustered intervals resample whole games; repeated teams, arenas and dates may make them optimistic. BY adjusts the **four** planned comparisons, not the entire research program. Both evaluation seasons have been exposed in other research.

| Later season / direction | Games / unblocked attempts | Baseline → adjusted log loss | Gain, 95% game interval | BY q |
|---|---:|---:|---:|---:|
| 2024–25 / earlier pattern | 1,113 / 47,108 | .647195 → .646556 | +.000638 [+.000239, +.001045] | .00333 |
| 2024–25 / reversed | 1,113 / 47,108 | .647195 → .648710 | −.001515 [−.001973, −.001074] | below simulation resolution |
| 2025–26 / earlier pattern | 1,074 / 45,373 | .652978 → .652867 | +.000111 [−.000291, +.000537] | 1.000 |
| 2025–26 / reversed | 1,074 / 45,373 | .652978 → .654257 | −.001279 [−.001728, −.000827] | below simulation resolution |

The earlier pattern did not clear the 2025–26 confidence or multiplicity gate; the reversed direction **worsened** loss. The 5,000-draw bootstrap returned zero opposite-sign draws in the two reversed tests; its displayed zero p/q is finite-simulation resolution, not proof that a probability is literally zero. In 2025–26 the actual / baseline / earlier-pattern fractions were **65.12% / 70.18% / 69.91%**, and their baseline / adjusted Brier scores were **.229830 / .229763**. The baseline was badly high. The unfiltered-away descriptive fraction in the same saved source fell from 73.89% in 2021–22 to 65.17% in 2025–26; whether this is playing style, recording definitions, source changes or something else is unknown. That drift was examined only after the preregistered test and is not a separately validated result.

This is conditional on the number of attempts **after** the game, so it is not a pregame probability, player-prop forecast, or evidence of scorer causation. The fixed venue screen excluded 163 and 195 eligible games in the two seasons; home defense, shot locations and team styles remain confounded with rink. A [separate reconstruction](verification.json) reproduced the four game counts and loss pairs from the same source within 1e-10; it did not authenticate the source or independently check intervals. [Code](study.py) and [results](results.json) are saved. Confidence is **moderate** that the fixed diagnostic missed its gate; confidence in any trading edge is **unknown**. No model change or feature promotion.

## Existing forward paper: NEEDS_FORWARD_DATA

The [read-only status refresh](results/STATUS.md), run through the existing status script with a read-only connection and round-local output, still shows zero internally graded entries. No relevant new paper rows appeared after the prior reconciliation's Nov 29 3:55 AM PT cutoff at the time checked. The numbers below reuse [round 80's saved-receipt reconciliation](../round_80/reconciliation.json); they are **not** new independent outcomes or verified fills. Ticker and settlement matching alone do not establish game identity, quote freshness or displayed depth.

| Frozen wind test | NFL wins / games | CFB wins / games | Saved-ask ROI / +1¢, NFL then CFB |
|---|---:|---:|---|
| W1 late under | 2/2 | 9/13 | +98.50% / +94.57%; +33.94% / +31.33% |
| W1e early under | 2/2 | 10/19 | +81.97% / +78.67%; −0.64% / −2.53% |
| W1a2 adjusted wind | 1/1 | 9/13 | +85.39% / +81.97%; +33.94% / +31.33% |
| W1m model rungs | 27/32 entries in 2 games | 115/212 entries in 13 games | +58.82% / +55.85%; +9.29% / +7.08% |

CFB W1 late ROI's game-clustered 95% interval is −13.32% to +80.84%; W1m rungs in a game are dependent. Each sport needs at least 40 qualifying windy games and its other frozen gates. NFL has only two games.

NBA **S1L**: 2,611 binary rungs in 25 games, model / market-mid log loss .460480 / .460415, difference +.000065 [−.001107, +.001187] by game; actual / model / midpoint averages 42.05% / 41.82% / 41.94%. Mid is not ask. Although the count exceeds 150, full eligibility, game identity and scalar settlement need verification before applying its frozen verdict. **S1P**: 10 wins in 23 picks across 12 games; saved-ask ROI −10.70% [−38.67%, +25.30%], or −12.57% at +1¢; fewer than 150 picks. Prior saved-receipt model / ask log loss .61848 / .60004. **N1b:** zero qualifying signals and verified 30-minute follow-ups versus 100 required; CLV unknown. **N1c:** no newly verified first-public confirmation and exact-side quote, against 60 required. None is promoted.

## Parlay readiness and operations

This round built **0** 750x+ paper combinations, obtained **0** maker prices and settled **0/0** priced combinations. Whole-day counts, executable payout, fill haircut and joint chance are unknown. Gross break-even is **0.133333% at 750x** and **0.100000% at 1000x**; the model-to-break-even gap and EV are unknown. New independently graded legs in the 75–85% and 85–95% buckets: zero each. A [scoreboard entry](SCOREBOARD_ENTRY.md) and [five ranked source ideas plus an open claim](IDEAS_AND_CLAIM.md) are saved; the shared catalog, feature universe, playbook and shadow table are outside this round's explicit write boundary.

Firecrawl used **0 credits** this round; [live balance](credit_balance.json) was **57,947** at 5:10 AM PT, above the 15,000 reserve and subject to concurrent use. The off-feed collector was alive and left alone. Standard `report_status.py` would write the shared database and status; the local wrapper instead runs that script with a read-only database and local destination. No bets, orders, RFQs, exchange tickets or pushes; no named sealed pool or 2026–27 historical holdout was opened.
