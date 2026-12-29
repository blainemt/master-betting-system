# Head coach: one good night is not a coaching model

Round 163 properly scored one eligible game, but a single winner market cannot establish a fatigue effect. R1208–R1211 scored the requested tail cap and exposed NFL fatigue, streak and coaching proxies; their candidates lost to the ask. This round scores an already-frozen NBA workload study with actual finals. **NEEDS_FORWARD_DATA; no model or policy promoted.**

## What was scored

The original [R140 preregistration](../round_140/PREREG.md), committed as `54aa6ba10` before capture, fixed a Dec 1 NBA validation cohort and two opposite three-percentage-point shifts from each game's bid/ask midpoint. The cohort was frozen as `f6ad092ab` before tip. It comprises five exact full-game total thresholds selected nearest an even YES ask, with sized native Kalshi asks. These are total-line contracts; the rung-selection rule did not specifically target a soft alternate rung. A means at least one team logged ≥170 starter minutes in its previous game; B means at least one logged ≤145, and C means both logged ≥165. These are workload proxies, not measured fatigue or coaching effects. The fixed ±3-point changes are hypothetical sensitivity coefficients, not fitted coaching, fatigue or hot-streak coefficients. This forward validation is not the sealed Dec 8–14 holdout; that holdout was not accessed. The requested fitted alt-line coefficients remain unresolved.

The original time gate passed at 4:00 a.m. Pacific Dec 2. All **five games, one date, five YES contracts and their five opposite NO sides** finalized binary. A has two games, B three, C none. For all five, the exact venue ticker and final result agree with the independently fetched ESPN final score and the frozen half-point threshold; selected team abbreviations and game IDs match. The two sides of a contract share the same game and do not represent independent observations. Captured asks and depth are snapshots, not verified fills; the original capture's remaining selection, historical terms and execution limitations still apply.

## Forecast score and calibration

| Condition; games | Over hits | YES ask log loss / Brier | Midpoint log loss / Brier | −3 pp log loss / Brier; hit minus p | +3 pp log loss / Brier; hit minus p |
|---|---:|---|---|---|---|
| A: ≥170 minutes; 2 | 1/2 | .68442 / .24565 | .68877 / .24781 | .68847 / .24766; +1.25 pp | .69265 / .24976; −4.75 pp |
| B: ≤145 minutes; 3 | 0/3 | .72051 / .26367 | .70699 / .25692 | .64791 / .22742; −47.67 pp | .76979 / .28822; −53.67 pp |
| C: both ≥165; 0 | — | — | — | — | — |

Hit minus YES ask is **−2.50 pp** in A and **−51.33 pp** in B. For the minus-shift forecast, the paired game-cluster 95% percentile interval for ask log loss minus candidate log loss is **[−.07847, +.07038]** in A and **[+.06899, +.07696]** in B. Each interval resamples only two or three fixed games; B's three outcomes are all unders, so its apparently positive interval does not capture the uncertainty of encountering a different date or regime. There is only one date, so no date-cluster interval is estimable. No forecast fell in the 70–<80% or 80–<90% buckets; both have **n=0**, not an inferred calibration result.

## Paper economics at frozen asks

| Condition / side | Hits / n | Profit / cost, dollars | ROI | +1¢ ROI |
|---|---:|---:|---:|---:|
| A over | 1/2 | −.08491 / 1.08491 | −7.83% | −9.49% |
| A under | 1/2 | −.01499 / 1.01499 | −1.48% | −3.38% |
| B over | 0/3 | −1.59243 / 1.59243 | −100.00% | −100.00% |
| B under | 3/3 | +1.44756 / 1.55244 | +93.24% | +89.58% |

These numbers assume one hypothetical contract per side, add the preregistered **unrounded** fee proxy `0.07 × ask × (1−ask)`, and recompute that proxy after adding one cent; actual fee rounding and execution are not established. The game-cluster 95% ROI interval for B under is **[+86.06%, +101.02%]**; its lower bound is an artifact of resampling three all-winning observations and is not a reliable prospective lower bound. Do not combine opposite sides as independent discoveries or interpret these paper amounts as realized dollars.

Of the original **12 family slots**, eight have observations (four economic and four forecast); four C slots have none. The original rule assigns **p=1 and BH/BY q=1 to all 12** because none meets the 30-game/10-date threshold; these are conservative placeholders, not observed significance tests. All data cover a single day and cannot meet the original promotion threshold of 100 games and 10 dates, nor support a fresh coefficient fit. Findings are not proof that either sign is beneficial. The earlier cap test used an exposed later-date split, and its 83.5% cap lost to the ask and incumbent; it was not independently validated or repeated here.

## Verification and next drill

[Grade and raw outcome receipts](grade_20261202T124009Z.json.gz) preserve hashes and results; [grading code](score_r140.py) is a copy of the pre-existing grader with source and output directories redirected. [Independent verification](verify_r140.py) rechecks all ten response hashes, game IDs, final team scores, venue result and threshold, forecasts, 12 slot counts, Brier/log loss, profit and stressed ROI. It does not independently reauthenticate all excluded markets, contemporaneous rule versions, displayed liquidity persistence or actual fills.

The Dec 2 college freeze still awaits finals after its 8:00 a.m. Pacific first tip and any applicable identity/seal gates. The next useful coefficient study needs an eligible multi-date, exact-side priced population with pregame coach identity, rest and recent-form features and enough games to fit on earlier dates and evaluate later dates. The R140 prospective validation above is a scored one-day cohort, not the untouched holdout. No new preregistration was opened, and protected cohorts were not read.

Parlay readiness: **0 new independent 70–90% legs, 0 new 750x+ paper constructions, 0 authenticated maker payouts, 0 proven positive-EV tickets, 0 newly settled ticket hits**; daily totals are unknown. Gross joint break-even at 750x/1000x is **0.1333%/0.1000%** before costs; calibrated joint probability and actual fill haircut are unknown. Paper only; no bets, orders, RFQs, tickets, protected-service changes or push.
