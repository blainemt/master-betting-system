# Head coach: the referee drill missed; the next rink drill missed too

Round 82's referee interaction did not improve its fixed free-throw forecast. It still depended on knowing who played and had no genuine pregame prices. This round asked whether a rink consistently records home and visiting shots differently. **The proposed adjustment did not pass either season's fixed test.** Next round should secure dated lineup/goalie or practice-report information and a pregame forecast with a real sized quote; do not keep tuning these exposed rink results.

## NHL shot recording: NOT_GO for this diagnostic

We committed the [plan](PREREG.md) as `2f35832317204db3833cacb4cae8579866087841` before calculating results. We compared each team's earlier away shot-on-goal fraction with its later home and away shot classifications, then applied the old rink difference in both directions. A positive gain means the adjustment reduces log loss. These are attempts known only after the game, so this is not a player forecast, a market comparison, or proof of scorer behavior. The seasons have already been examined by earlier research.

| Exposed season | Direction | Games / attempts | Baseline → adjusted log loss | Gain [95% game interval] | BY q |
|---|---|---:|---:|---:|---:|
| 2024–25 | Earlier pattern | 1,113 / 95,041 | .646947 → .646954 | −.000007 [−.000103, +.000089] | 1.000 |
| 2024–25 | Reversed | 1,113 / 95,041 | .646947 → .647129 | −.000182 [−.000280, −.000082] | .00167 |
| 2025–26 | Earlier pattern | 1,074 / 91,711 | .652423 → .652408 | +.000016 [−.000076, +.000109] | 1.000 |
| 2025–26 | Reversed | 1,074 / 91,711 | .652423 → .652629 | −.000206 [−.000302, −.000114] | .00167 |

In 2025–26, observed / baseline / adjusted shot-on-goal fractions were **65.19% / 70.26% / 70.25%**; Brier was .229562 / .229555. The baseline was badly high and should be fixed using new, separately frozen data before interpreting tiny gains. The 2024–25 and 2025–26 filters excluded 163 and 195 otherwise eligible games; home tactics, opposition, repeat teams and venue changes can still confound the rink effect. The game bootstrap does not account for all shared dates and arenas. BY covers only the four planned tests, not the wider adaptive search. Confidence is **high** that this fixed test missed its own gates; confidence in economic value is **unknown**. [Results and code](results.json) retain full counts; [independent reconstruction](verification.json) checks 2025–26 point estimates, not the source, intervals or causality. No model or feature was promoted.

## Forward paper: NEEDS_FORWARD_DATA

The [status script](results/STATUS.md) was run through a read-only wrapper with its output confined to this round. At 7:29 AM PT it showed zero internally graded paper entries. Since round 80's reconciliation cutoff, the ledger added one W1 late under, one W1a2 adjusted under and 17 W1m rungs in one game; all were ungraded when checked. These are rows, not verified fills. The prior numbers below are **reused round 80 saved-receipt results**, not new independent outcomes, and their timing, depth, game identity and settlement still need verification.

| Frozen wind test | NFL wins / games | CFB wins / games | Saved-ask ROI after fee / +1¢, NFL then CFB |
|---|---:|---:|---|
| W1 late under | 2/2 | 9/13 | +98.50% / +94.57%; +33.94% / +31.33% |
| W1e early under | 2/2 | 10/19 | +81.97% / +78.67%; −0.64% / −2.53% |
| W1a2 adjusted wind | 1/1 | 9/13 | +85.39% / +81.97%; +33.94% / +31.33% |
| W1m model rungs | 27/32 entries in 2 games | 115/212 entries in 13 games | +58.82% / +55.85%; +9.29% / +7.08% |

Each sport needs 40 eligible windy games and the remaining fixed gates. The CFB late-under game-cluster 95% interval is −13.32% to +80.84%; multiple rungs in one game are dependent. The recent ungraded entries do not change those reconciled counts.

NBA **S1L** previously reconciled 2,611 rungs in 25 games: adjusted / market-mid log loss .460480 / .460415, difference +.000065 [−.001107, +.001187] by game; actual / model / midpoint averages 42.05% / 41.82% / 41.94%. The 150-rung threshold is met, but cohort eligibility, game identity and scalar settlement require verification before applying the fixed verdict. Midpoint is not an executable ask. **S1P**: 10 wins in 23 picks across 12 games, saved-ask ROI −10.70% [−38.67%, +25.30%], −12.57% at +1¢; model / ask log loss .61848 / .60004. Its 150-pick gate is unmet. **N1b**: zero signals and zero completed 30-minute follow-ups versus 100 required; CLV unknown. These estimates and limitations come from [round 80](../round_80/reconciliation.json), not a fresh reconciliation. No strategy is promoted. This round did not complete a new real-price economic test: the new wind entries remain ungraded and no matched NHL player quote exists.

## Parlay readiness and next work

This round built **0** paper 750x+ combinations, obtained **0** maker prices, and settled **0/0** priced combinations. Whole-day totals, actual fill haircut, calibrated joint chance and joint-minus-break-even gap are unknown. Gross break-even is **0.133333% at 750x** and **0.100000% at 1000x**, before fees. Newly independently graded legs in the 75–85% and 85–95% bands: zero each. The [scoreboard entry](SCOREBOARD_ENTRY.md) separates the diagnostic from market evidence. Five ranked [source ideas and an open claim](IDEAS_AND_CLAIM.md) remain in this round because the shared catalog, feature universe, playbook, integration table and collector database are outside the write boundary. No shadow feature was changed.

Firecrawl used **0 credits** in this round; the [live balance](credit_balance.json) was **57,652** at 7:29 AM PT, above the 15,000 reserve and subject to concurrent use. The off-feed collector was alive and left alone. No bets, orders, RFQs, exchange tickets, pushes, named sealed pools, or 2026–27 historical holdout rows were accessed. Forward ledger counts are the separately authorized prospective paper stream.
