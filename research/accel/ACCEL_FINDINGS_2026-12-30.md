# GB-221: What drove the recent accuracy jump, and how to go faster and more accurate

Written Dec 30, 2026, ~10:40 PM PT. Blaine's ask (9:59 PM PT): "However you recently got exponentially better, extrapolate from that and see how you can go even faster and become even more accurate." Standing rule: always widen, never narrow.

Inputs (read-only): `data/real_kalshi_combos.jsonl` (latest complete `leg_grades` row per combo ticker, joined to placement rows for time, prob_source, side_first and sharp_p), `data/prewarm_pool/pool_*.json` candidate pools, public Kalshi settlement results (GET only, cached in `research/accel/market_results.json`; 13,785 of 13,785 overlapping graded legs agree, 0 disagree). No DB writes, no live changes, no bets.

Holdout: Dec 28, 2026 to Feb 25, 2027. Dec 28-30 live results are **described** here. No threshold or rule was selected or tuned on them. Every gate replayed below is a rule that already existed, replayed as-is.

Parallel lane: `research/leg_veto/FINDINGS_2026-12-30.md` covers miss forensics on 85%+ legs. This report does not repeat it and cites it where relevant.

## 0. Definitions
- **Unique leg** = one (market_ticker, side), counted once at its first placement. Ticket-legs repeat the same leg across ladder rungs, so ticket-leg rates over-weight popular legs.
- Bot tickets only for the main series. Blaine-manual, untracked and "rinser" tickets are excluded (sensitivity incl. them is in `changepoints.json`).
- Predicted = p_cal if present, else model_p. 85%+ = predicted >= 0.85.
- Periods: **P0** = Dec 15 to Dec 27 12:22 PM PT. **P1** = Dec 27 12:22 PM to Dec 30 4:41 AM PT. **D30** = Dec 30. **D30b** = Dec 30 placements from 8:45 AM PT on.
- CIs: Wilson for single rates; game-cluster bootstrap (legs in the same game resampled together) for differences.

## 1. The step-change

### Daily series (unique legs, bot tickets)
| Slate | Tickets | Leg-perfect tickets | Legs/ticket | Median fill | Unique legs | Hit | 85%+ legs | 85%+ hit | Pred | Ask | Actual-ask | Real-model share | NO share | P&L $ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Dec 16 | 20 | 1 | 41.2 | | 497 | 88.7% | 234 | 91.9% | 87.7% | 88.9% | +1.0pp | 63% | 85% | -72 |
| Dec 21 | 31 | 0 | 56.9 | | 827 | 85.6% | 595 | 88.6% | 87.6% | 87.8% | -2.6pp | 95% | 53% | -48 |
| Dec 23 | 29 | 0 | 47.7 | | 904 | 84.4% | 625 | 90.1% | 89.1% | 89.4% | -2.5pp | 91% | 56% | -38 |
| Dec 25 | 25 | 0 | 28.4 | | 284 | 88.7% | 166 | 90.4% | 86.7% | 86.1% | +3.2pp | 82% | 41% | -109 |
| Dec 26 | 41 | 0 | 44.2 | | 526 | 83.8% | 234 | 88.0% | 87.7% | 87.3% | -2.6pp | 54% | 38% | -210 |
| Dec 27 | 29 | 2 | 73.4 | | 475 | 90.5% | 178 | 95.5% | 87.1% | 91.1% | +0.5pp | 57% | 34% | +432 |
| Dec 28 | 31 | 1 | 60.9 | | 311 | 90.7% | 69 | 94.2% | 84.6% | 89.9% | +0.8pp | 45% | 41% | -148 |
| Dec 29 | 36 | 0 | 43.9 | | 770 | 88.4% | 271 | 87.5% | 91.1% | 89.9% | -0.8pp | 24% | 54% | -149 |
| Dec 30 | 20 | 13 | 19.4 | 12.7x | 96 | 95.8% | 96 | 95.8% | 90.4% | 89.1% | **+6.7pp** | 58% | 72% | +418 |

Full daily and per-batch series (every metric requested, including sport/market/side mix and side-first logging): `daily_series.json`, `batch_series.json`, `ticket_list.txt`.

### Change points (binary segmentation, Bernoulli likelihood, BIC penalty; Bayesian single change point)
| Series | Change point | 95% credible interval | Before -> after | Diff, game-bootstrap 95% CI |
|---|---|---|---|---|
| All unique legs, Dec 1 on | **Dec 27, 12:22 PM PT** (first D27_PROT ladder) | Dec 26 10:53 AM to Dec 27 1:39 PM PT | 85.1% -> 91.6% | +6.5pp [+4.0, +8.9] |
| All unique legs, Dec 15 on | Dec 27, 12:22 PM PT (plus two Dec 16-17 blips) | Dec 26 11:45 AM to Dec 27 1:39 PM PT | 85.3% -> 91.6% | +6.2pp [+3.5, +8.9] |
| 85%+ unique legs, Dec 15 on | **none passes BIC**; Bayes log BF -2.5 (no change favoured) | wide | 89.7% overall | n/a |

So the statistically clean step is **Dec 27 midday**, and it is an **all-legs** step. On 85%+ legs there is no detectable step until Dec 30, and Dec 30 is one slate.

### Period comparison
| Period | Unique legs | Hit (95% CI) | 85%+ legs | 85%+ hit (95% CI) | Pred | Ask | Actual-ask (game-boot CI) |
|---|---:|---|---:|---|---:|---:|---|
| P0 Dec 15 - Dec 27 12:22 | 3,956 | 85.4% [84.3, 86.5] | 2,177 | 89.7% [88.3, 90.9] | 87.6% | 87.7% | -1.3pp [-2.8, +0.3] |
| P1 Dec 27 12:22 - Dec 30 04:41 | 1,209 | 90.8% [89.1, 92.3] | 453 | 90.7% [87.7, 93.1] | 88.1% | 91.0% | +0.0pp [-2.0, +2.2] |
| Dec 29 only | 554 | 90.1% [87.3, 92.3] | 265 | 87.6% [83.0, 91.0] | 91.1% | 91.3% | -0.8pp |
| D30 all | 95 | 95.8% [89.7, 98.4] | 95 | 95.8% [89.7, 98.4] | 90.4% | 89.1% | **+6.7pp [+0.3, +10.8]** |
| D30 AM 4:41 AM | 24 | 87.5% [69.0, 95.7] | 24 | 87.5% | 92.6% | 90.7% | -3.2pp |
| D30b 8:45 AM on | 71 | **98.6% [92.4, 99.8]** | 71 | 98.6% | 89.6% | 88.6% | **+10.0pp [+7.4, +11.9]** |

Differences (game-cluster bootstrap):
- P0 -> P1, all legs: +5.4pp [+2.6, +8.2]. P0 -> P1, 85%+: +1.1pp [-3.0, +4.8] (not significant).
- P0 -> D30, all legs: +10.4pp [+3.7, +14.8]. P0 -> D30, 85%+: +6.1pp [-0.2, +10.3].
- P0 -> D30b: +13.2pp [+10.2, +15.8]; 85%+: +8.9pp [+6.0, +11.5].
- P1 -> D30b: +7.8pp [+4.3, +11.0]; 85%+: +7.9pp [+3.5, +12.2].
- Dec 27-28 -> Dec 29, 85%+: -7.7pp [-13.7, -1.5]. The Dec 27 gain did not hold on Dec 29.

### Tickets
| Period | Bot tickets | Leg-perfect | Legs/ticket | Median filled multiple |
|---|---:|---:|---:|---:|
| P0 | 186 | 4 (2.2%) | 40.7 | 146x |
| Dec 27-29 | 86 | 2 (2.3%) | ~55 | 132x |
| Dec 30 | 20 | 13 (65%) | 19.1 | **12.7x** (max 25x; none >= 50x) |

Counterfactual (independence approximation): at P0 leg accuracy (85.4%), Dec 30's 20 tickets would have produced ~1.8 leg-perfect tickets; at P1 accuracy (90.8%) ~3.9; at Dec 30's own 95.8% ~9.1 (13 observed). Conversely, P0 tickets at Dec 30 accuracy but P0 length (41 legs) would have produced ~45 leg-perfect out of 186. **Both** higher leg accuracy and shorter tickets produced the ticket-win jump, and the shorter tickets are why the filled multiples collapsed to 4-25x.

## 2. Attribution

### Step 1: Dec 27 12:22 PM PT = price mix, not skill
Shift-share (Kitagawa) decomposition of the P0 -> P1 change, all unique legs (+5.7pp):
- By ask band: **mix +5.1pp**, within-band +0.6pp. Share of legs with ask 0.90-0.95 went 30% -> 66%; legs under 0.85 went 21% -> 4%; legs with no recorded ask (hit 80%) went 16% -> 0%.
- By sport, market, side: mix about 0; the gain is within-cell, which is what a price shift looks like when cells are defined by sport/market.
- Actual minus ask: P0 -1.3pp, P1 +0.0pp. After Dec 27 our legs hit about what the market price implied, no more.

Commits/rules at that time: `521b3790b` (Dec 26 6:42 PM, fast ladder placer), `e074626de` (Dec 26 7:47 PM, prewarmed pool with model_p/sharp_p join), `04ab0ebb2`/`c1f2c529b` (Dec 26, Protected YES allowed / star-floor default). From Dec 27 12:21 PM every bot ticket came from `fast_parlay_placer.py` with minimum leg asks of 0.85-0.90. The placer switch moved the leg pool into higher-priced legs. Real, but it is selection by price.

### Step 2: Dec 30 = mix + selection + a one-slate beat of the market
Mix on Dec 30 vs P0 (unique legs): props 84% -> 6%; team totals 1% -> 31%; spreads 6% -> 26%; totals 6% -> 21%; period markets 1% -> 16%; NO side 53% -> 72%; sharp-sourced (market-derived model_p) 1% -> 41%; legs with no model 24% -> 0%.

Shift-share P0 -> D30, 85%+ legs (+6.1pp): by market group, mix +5.6pp, within +0.5pp. By ask band, mix -1.1pp (Dec 30 legs were priced *lower*, mostly 0.85-0.90), within +7.2pp. So the Dec 30 gain is **not** a price effect; it is a market-type shift plus better results inside those markets.

Expected vs actual, holding market type and ask band at P0+P1 placed-leg rates:
- D30 all: expected 85.1 hits, actual 91 of 95 (Poisson-binomial p = 0.026).
- D30b: expected 63.5, actual 70 of 71 (p = 0.003).

Placed vs not placed, same candidate pool, ask 0.85-0.95:
| Day | Placed unique legs | Pool legs not placed |
|---|---|---|
| Dec 27 | 89.0% (in-pool placed) | 89.7% |
| Dec 28 | 93.0% | 87.9% |
| Dec 29 | 94.0% | 88.1% |
| Dec 30 | **95.8%** (92/96) | 91.4% (956/1046) |

On Dec 30 every placed leg came from the prewarm pool, and the placed subset beat the unplaced pool by ~4pp. Selection added something on top of the pool.

### Counterfactual gate replay on the same candidate pools (Dec 27-30, graded with public results)
| Gate (existing rules, replayed as-is) | Dec 27 | Dec 28 | Dec 29 | Dec 30 | Pooled n | Pooled hit (game CI) |
|---|---|---|---|---|---:|---|
| Whole pool | 91.5% | 91.0% | 91.5% | 92.1% | 4,138 | 91.7% [90.3, 92.9] |
| Ask 0.85-0.95 | 88.6% | 90.8% | 89.0% | 91.8% | 2,150 | 90.6% [88.5, 92.2] |
| Ask 0.90-0.97 | 95.4% | 94.4% | 93.4% | 94.6% | 1,636 | 94.6% [93.0, 96.0] |
| best_p >= 0.85 (model or sharp) | 91.7% | 92.1% | 93.4% | 95.3% | 979 | 94.0% [91.0, 96.2] |
| Real model_p >= 0.85 | 91.6% | 94.3% | 95.1% | 93.8% | 600 | 93.3% [89.5, 96.3] |
| Real model, forward-recal >= 0.85, ask 0.85-0.95, recal >= ask+fee | 90.3% (31) | 88.9% (9) | 100% (11) | 86.3% (73) | 124 | 88.7% [79.3, 97.1] |
| Sharp-only, best_p >= 0.85, ask 0.85-0.95 | 91.9% | 89.4% | 91.7% | **98.5% (201)** | 358 | 95.3% [91.5, 97.6] |

Reading: on the pool, the forward-recalibrated real-model gate did **not** beat the pool on Dec 30 (86.3% on 73 legs). Sharp-sourced pool legs did very well on Dec 30 (98.5%). Caveat: the recal curve was fitted Dec 30 3:07 AM on forward-tracker legs, so replaying it on Dec 27-29 is not a true forward test; treat those rows as descriptive. Pool legs are alternate rungs of the same markets, so they are correlated; game CIs are shown.

### Side-first
Side-first status is logged only on Dec 30 tickets. Of logged Dec 30 ticket-legs, all are "aligned", including the 4:41 AM batch (87.5%) and all four misses (AUB team-total NO x2 rungs, OAK spread NO, Shamet 1+ threes YES). Side-first was enforced from `ec77f2004` (Dec 29 10:50 PM). It was already on for the AM batch that missed, so it cannot by itself explain the jump from the AM batch to the 8:45 AM+ batches. It is plausibly part of the market-type shift (team/period NO alts in the model's direction), but that cannot be separated with one day.

### Named commits vs timing
| Commit / rule | Time (PT) | Could it affect Dec 30 results? | Evidence |
|---|---|---|---|
| `ec77f2004` side-first gate enforced | Dec 29 10:50 PM | Yes, all Dec 30 | On for AM batch too; AM 87.5% |
| `a00a38293` forward recalibration, 87% floor | Dec 30 3:11 AM | Yes, AM batch | AM batch 87.5%, 3 misses |
| `6807efb01` floor back to 85% | Dec 30 8:41 AM | Yes, from 8:45 AM rerun | D30b 98.6%; widening the floor did not hurt |
| `901584553` GB-214 side-first multi-leg/game, NBA 1H/1Q + NCAAB 1H periods, non-model source gate fix | Dec 30 9:59 AM | Partly: period legs appear from 10:17 AM | Period legs 15/15 on Dec 30; P1 period legs 45/49 (92%) |
| `9adc870ee` best quote | Dec 30 10:09 AM | Fill price only, not leg accuracy | n/a |
| `2f4eb0f12` / `6b4c96890` NCAAF calibration gate, one rung per market | Dec 30 10:41-10:43 AM | After most morning tickets | NCAAF 6/8 unique on Dec 30 |
| `4f908f565` GRU sequence models | Dec 30 11:16 AM | Shadow only | No live effect |
| `8755b9790` ordered ladder | Dec 30 3:54 PM | After PM ladder placement (3:37 PM) | No |
| `d99f89ae4` NBA 2H/quarters, NCAAB 2H live | Dec 30 4:57 PM | After all Dec 30 placements | No |
| `17d6d3306` prewarm 0.85 alignment | Dec 30 7:05 PM | After all placements | No |

### Drivers ranked by evidence
1. **Leg-pool composition: team/period markets and NO alts instead of player props** (Dec 30). Strong descriptive evidence: market-group mix explains ~5.6pp of the +6.1pp on 85%+ legs vs P0. Placed team/period/total legs were already 90-94% in P0+P1, so this is a real, repeatable lever, not a one-day fluke.
2. **Price floor / higher-ask legs** (Dec 27). Strong evidence for the all-legs step (+5.1pp of +5.7pp is ask-band mix). It did not raise 85%+ accuracy and it did not beat the market.
3. **Selection within the pool plus side-first / model gate** (Dec 29 night - Dec 30). Moderate: placed beat unplaced pool legs by ~4-6pp on Dec 28-30, but Dec 29 placed 85%+ legs still hit only 87.5%.
4. **Shorter tickets** (Dec 30, ~19 legs vs ~41-73). This drives ticket wins, not leg accuracy, and it cut filled multiples to a median 12.7x.
5. **Period markets** (`901584553`). Promising, 15/15 on Dec 30, small n.
6. **Deep sequence models** (`4f908f565`), **ordered ladder** (`8755b9790`), **2H periods** (`d99f89ae4`), **prewarm alignment** (`17d6d3306`): no live effect on Dec 30 results by timing.

### How much is variance
- Dec 30 is **one slate, 95 unique legs, 28 games**. Wilson CI on 95.8% is [89.7, 98.4].
- It beat the ask by +6.7pp (game-bootstrap CI [+0.3, +10.8]); D30b +10.0pp [+7.4, +11.9]. No earlier slate since Dec 16 beat its ask by more than +3.2pp.
- After adjusting for market type and ask band, Dec 30 still beat history (p ~0.003-0.026, independence approximation).
- Best estimate: the mix shift toward team/period markets is real and should persist at roughly the historical 90-94% for those cells. The extra ~4-6pp above that on Dec 30 is **not yet distinguishable from a hot slate**. Treat ~92-94% as the repeatable level until more slates land, and expect some give-back.
- Ticket level: the 65% leg-perfect rate depends heavily on ~19-leg tickets. At 93% per leg and 19 legs, ~25% of tickets finish clean; at 40 legs, ~5%.

## 3. Extrapolation: go faster and more accurate, while widening

### Push the real drivers further and wider
1. **Team/period markets in every sport.** Dec 30 used NBA/NCAAB/NCAAF/NHL team totals, spreads, totals and NBA 1H/1Q spreads. Not yet used or thin: NHL/NFL/NCAAF period markets, MLB first-5-innings lines, NBA 2H/2Q-4Q (`d99f89ae4`, live after Dec 30 placements), NCAAB 2H. Build calibrated period models for NHL (periods) and MLB (F5), shadow first.
2. **Side-first on main lines, then alt in that direction, for every market.** Log side-first status and conviction on every placed leg in every sport so compliance can be measured (today only Dec 30 has it). Use conviction to rank, not to cut.
3. **Sharp-sourced legs are a widening source, not a weakness.** Sharp-only pool legs hit 95.3% pooled and 98.5% on Dec 30. Give them an in-house model so they pass the model gate on merit (leg_veto found 2,042 unmodeled high-ask legs hitting 89.9%, +62% pool).
4. **Model-market agreement as a ranking feature.** Dec 30 pool, ask 0.85-0.95: model legs with sharp >= ask hit 46/48 (96%) and 45/51 (88%); model legs with sharp < ask hit 59/69 (86%) and 227/248 (92%). Re-price disagreement legs (leg_veto recalibrator) instead of dropping them, so the pool stays wide.
5. **Ticket length vs payout.** Accuracy gains let tickets carry more legs at the same ticket-win probability. At 96% per leg, 40 legs finish clean ~20% of the time; at 93%, ~5%. Use accuracy gains to add legs back toward 250x-1000x filled payouts rather than keeping tickets short.

### Speed bottlenecks in research-to-live
- **Grading lag:** median hours from placement to first complete leg grade: Dec 20 66h, Dec 21 41h, Dec 23 17h, Dec 26 10h, Dec 27 9h, Dec 28 24h, Dec 29 8h, Dec 30 13h. Public Kalshi results are available right after final. An automatic grader pulling public results every 15-30 min would cut this to under 1h and give every lane same-night feedback.
- **Pool outcome coverage:** only ~4-30% of prewarm pool legs per day appear in placed-leg grades. Grading the whole pool from public results (done here for Dec 27-30) multiplies evaluation n by 5-15x, so shadow tests reach significance in days, not weeks.
- **Candidate pools exist only from Dec 26 7:19 PM.** Keep saving every pool snapshot plus dropped legs with prices, so counterfactual replays of old vs new gates are always possible.
- **Compute lanes idle:** `research/ops/PROGRESS_VELOCITY.md` (Dec 30 10:06 PM PT) marks agent37 and daex_cloud as ZOMBIE_ALIVE (no real output for 107 and 343 min) with 14 and 3 jobs waiting. Put pool-wide grading, gate replays and period-model calibration on Agent37 (Runpod is being retired per the Dec 30 11:24 AM rule).
- **Idea -> shadow -> live:** side-first went from study (`b945bafcb`, Dec 29 10:02 PM) to enforced (`ec77f2004`, 10:50 PM) in under an hour, but enforcement landed before a shadow grade. Standardize: every change ships with a shadow flag, is graded on the full pool automatically, and is promoted on pre-registered criteria.

### Prioritized build list
| # | Item | Expected impact | Owner lane |
|---|---|---|---|
| 1 | Auto-grade every placed leg and every prewarm-pool leg from public Kalshi results within 1h of final; store pool snapshots with dropped legs | 5-15x more graded legs per day; grading lag from 8-24h to <1h; faster shadow decisions | Results & Grading + Agent37 |
| 2 | Extend calibrated team/period markets to all six sports (NHL periods, MLB F5, NBA 2H/quarters, NCAAB 2H, NFL/NCAAF halves) | Widens pool with the market types that carried Dec 30 (period legs 15/15 Dec 30, 45/49 P1) | Model / GB-216 follow-on |
| 3 | In-house model for sharp-sourced legs so they qualify on model merit | Keeps the 41% sharp-sourced share that went 40/40 unique on Dec 30, and adds leg_veto's +62% unmodeled pool | Model Researcher |
| 4 | Model-market agreement / disagreement re-pricing (shadow), ranking by recalibrated p | leg_veto: disagreement legs hit 84.8% pre-holdout; re-pricing keeps them in the pool at honest probabilities | leg_veto lane |
| 5 | Log side-first status + conviction on every leg, all sports; measure compliance daily | Makes the side-first driver measurable; today only Dec 30 logs it | Placer / leg provenance |
| 6 | Convert accuracy into legs: ladder builder targets filled 250x+ by adding qualifying legs as per-leg accuracy rises | Dec 30 median fill 12.7x vs 132-146x before; needed for 1000x goal | Ladder builder |
| 7 | Restart idle Agent37 / DAEX lanes on replay and calibration jobs | Cuts research cycle time; both lanes flagged zombie at 10:06 PM PT | Ops / fleet supervisor |
| 8 | Forward shadow scoreboard: daily placed vs unplaced-pool hit rate, actual vs ask, by market group | Separates skill from hot slates within ~5-7 slates | Strategy Lab |

## 4. Multiple testing
Logged in `research/accel/multiple_testing_ledger.jsonl` (change-point scans, period comparisons, decompositions, gate replays, agreement splits). Nothing here changes a live default.

## Files
- `build_tickets.py`, `build_legs.py`: table builders.
- `analyze.py`: daily and batch series. `changepoint.py`: change points. `periods.py`: period comparisons. `decompose.py`: shift-share. `luck.py`: luck vs market, ticket counterfactual.
- `fetch_results.py`, `market_results.json`: public settlement results.
- `replay.py`, `replay_pools.json`: gate replays. `agreement.py`, `agreement.json`: model/sharp agreement.
