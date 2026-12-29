# Strategy Lab v1: paper-money parlay-rule backtest (Nov 28 2026)

PAPER ONLY. Offline, read-only on repo files. No Kalshi calls, no orders, no live DB or daemon touched.
Reproduce: `python3 research/strategy_lab/backtest.py` (about 1 second; seed 20261128) -> `results.json`.

## 1. What the data actually is (read this first)

**`data/real_kalshi_combos.jsonl`** (98 rows, placements Oct 21 to Nov 28 2026):
- 80 placement rows, 16 settlement rows (`event: settlement`), 2 other row types. The schema is mixed and there is no single outcome column.
- **Graded outcomes: 16 settlement rows, all lost, 0 wins.** (Correction, Nov 28 v2: this file misses two real wins, Nov 22 T2 and T3. They are in LEDGER.md and reproduced by leg grading in EXP1_RESULTS.md: 97 graded tickets, 2 wins.) 14 are combo tickets matched to a placement; 2 are NO singles. Stake on settled rows $19.31, revenue $0.
- The 14 matched combos had a summed model joint probability of 0.825 expected wins, so 0 wins is not surprising (P(0 wins) is about 44%). Real combo history gives **no** basis to rank parlay rules: no variation in outcome, 14 tickets, median about 25 legs.
- Median placed combo has 25.5 legs. Only 52 of 80 placements carry a `joint_model`.

So a combo-level grid (leg buckets, thresholds, Kelly) cannot be run on that file alone. The data that CAN support a grid is the graded **leg** outcomes of those real combos, already collected in the repo:
`research/rules_eval_2026-11-12/history_legs.json` (Oct 21 to Nov 5) and `legs_graded_final.json` (Nov 10 to 12).
Each leg has our model probability for the side held, the Kalshi ask for that side, and a 0/1 result from Kalshi settlement.

**Leg pool used:** 810 unique legs (date, ticker, side), 13 nights (Oct 21, Oct 28 to Nov 5, Nov 10 to 12), 685 YES and 125 NO.
Chronological split by night, about 70/30: **train = Oct 21 to Nov 4 (9 nights, 606 legs); test = Nov 5, Nov 10, 11, 12 (4 nights, 204 legs).**

**Paper parlays are synthetic.** For each rule and night: take legs whose adjusted probability is at least the threshold, sort by adjusted probability, and greedily build disjoint k-leg parlays (at most N legs per game, one leg per player, at most 10 parlays per night). Price = product of leg asks x markup + fee (0.07 x c x (1-c) per contract). Settled on the real leg results. Primary markup is 1.00 (optimistic, no RFQ haircut); sensitivity is 1.30 (the real combo history showed 1.3x to 2.5x over product of asks). Joint probability assumes independent legs.

Grid: legs k in {2,3,4,5}; min per-leg adjusted p in {.70,.75,.80,.85}; legs per game in {1,2,no cap}; shrink weight w in {0, .5, 1} where adjusted p = (1-w) x model + w x ask (w=1 means pure market); staking = flat $1 on every candidate, flat $1 only if adjusted joint p beats cost ("flat_edge"), or 0.10 / 0.25 Kelly on edge only (sized off the start-of-night bankroll from <redacted>). 144 rule cells x 4 staking = 576 cells; 116 flat cells have at least 10 test bets.

## 2. Caveats that matter more than any ROI number

- The legs are **not a random sample**: they are the legs our pipeline and Blaine chose for real tickets (mostly 70%+ legs with model >= ask). That is selection on our own rules.
- 13 nights and 4 test nights. Nights are the independent unit; same-game legs are correlated. Per-parlay CIs are too narrow, night-cluster CIs (4 test nights) are very rough.
- Parlays within a night share legs' games, and overlapping rules reuse the same legs, so the 576 cells are far from 576 independent tests.
- Model p exists only where recorded. Legs without a recorded p or an outcome were dropped (e.g. 61 of 285 rows in the Nov 10 to 12 file).
- Fee, markup and independence are assumptions, not observed fills.
- Joint-probability Brier/log-loss below is over ALL candidate parlays of the rule, not just those bet.

## 3. Leg-level probability quality (plain-English: is the model better than the market price?)

| split | n | hit rate [Wilson 95%] | mean model p | mean ask | Brier model / ask / half-shrink | log-loss model / ask / half-shrink |
|---|---:|---|---:|---:|---|---|
| train | 606 | 85.3% [82.3, 87.9] | 80.8% | 83.1% | .1205 / .1152 / .1165 | .3983 / .3855 / .3867 |
| test | 204 | 73.0% [66.6, 78.7] | 76.6% | 74.7% | .1880 / .1796 / .1829 | .5612 / .5332 / .5442 |

The **market ask beats our model on Brier and log-loss in both splits**. Shrinking the model toward the market helps monotonically (w=1 is best). This repeats the earlier finding in `research/rules_eval_2026-11-12/REPORT.md` and `research/model_shrink/`. Hit rate dropped 12 points train to test, so regimes differ a lot between the early and late nights.

## 4. Rules picked on TRAIN (best train ROI per staking scheme; min 20 train / 10 test bets), then scored OOS

All numbers markup 1.00, $ paper. ROI = pnl / amount staked. CIs are 95% bootstrap; "nights" resamples nights, "parlays" resamples bets.

| rule (k legs, min p, legs/game cap, w) | staking | split | bets | wins | hit | ROI | ROI 95% CI (nights / parlays) | max drawdown | 
|---|---|---|---:|---:|---:|---:|---|---|
| k5, .70, no cap, w0 | flat $1 | train | 78 | 47 | 60.3% | +13.4% | [-16.2, +48.5] / [-10.6, +40.9] | $7.68 (31% of peak bankroll) |
| same | flat $1 | **test** | 21 | 6 | 28.6% | **-15.5%** | [-68.1, +37.4] / [-75.1, +61.9] | $5.95 (38.6%) |
| k4, .70, 1/game, w0 | flat if edge | train | 21 | 17 | 81.0% | +54.5% | [+24.9, +117.3] / [+10.7, +104.8] | $0 |
| same | flat if edge | **test** | 18 | 7 | 38.9% | **-20.3%** | [-48.7, +8.9] / [-68.0, +28.8] | $3.93 (30.8%) |
| k5, .70, 2/game, w0 | 0.10 Kelly | train | 23 | 14 | 60.9% | +33.3% | [-48.5, +96.4] / [-22.2, +91.5] | $0.14 (1.1%) |
| same | 0.10 Kelly | **test** | 14 | 3 | 21.4% | **-45.7%** | [-100, -7.3] / [-100, +32.3] | $1.26 (9.9%); end bank $11.47 |
| same | 0.25 Kelly | train | 23 | 14 | 60.9% | +33.2% | [-52.3, +99.4] / [-23.9, +91.8] | $0.34 (2.7%) |
| same | 0.25 Kelly | **test** | 14 | 3 | 21.4% | **-45.2%** | [-100, -7.3] / [-100, +31.0] | $3.06 (24.1%); end bank $9.67 |

At markup 1.30 the same OOS rules are worse: flat -34.1%, flat-edge -74.6% (6 bets), Kelly -76% (6 bets).

**Joint-probability scoring OOS for the flat rule (k5, .70, w0), 21 parlays:** adjusted-joint Brier .2390 / log-loss .6700 versus the market's product-of-asks Brier .1888 / log-loss .5619. Mean predicted win rate was 40.0% (model) vs 34.7% (price) vs 28.6% realised.

**Does train performance predict test performance across rules?** No.

| staking | rules compared | Spearman(train ROI, test ROI) | share with train ROI > 0 | share with test ROI > 0 | median test ROI |
|---|---:|---:|---:|---:|---:|
| flat | 137 | -0.23 | 64% | 15% | -18.9% |
| flat if edge | 85 | -0.12 | 93% | 1% | -40.3% |
| Kelly 0.10 | 85 | -0.34 | 97% | 4% | -30.4% |
| Kelly 0.25 | 85 | -0.32 | 97% | 2% | -30.5% |

Across all 116 flat rules with at least 10 test bets: mean test ROI -16.9%, only 11% positive. At markup 1.30: mean -33.2%, 3.4% positive, best +19.3%.

## 5. Best rule out-of-sample (descriptive only, selection-biased)

Picking the best of 116 on the test set is not an honest estimate, but for completeness:
**k5, min p .70, no per-game cap, w=1 (pure market probability, i.e. the model is not used at all), flat $1:** train 79 bets, 48 wins, ROI +6.9%; test **19 bets, 11 wins (57.9%, Wilson [36.3, 76.9]), ROI +53.2%**, bootstrap [-15.6, +127.0] over parlays / [+15.5, +112.1] over the 4 nights, max drawdown $0 in test; at markup 1.30 the same rule is +19.3%. The 2-per-game variant: 18 bets, 10 wins, +48.1%. This is the highest of 116 cells on 4 nights and 19 bets; train ROI for the same rule was +6.9% and negative for several siblings. Treat it as noise until it replicates on new nights.

## 6. Monte Carlo from $12.73 (EXTRAPOLATION, not a forecast)

Used the train-selected Kelly rule (k5, .70, 2/game, w0) and bootstrapped its 4 test nights for 30 nights, 5,000 paths. That rule lost in test, so this shows what happens if the test-period behaviour continues:
- 0.10 Kelly: median end bankroll <redacted> (5th to 95th pct $4.21 to $7.87); 65.5% of paths below half the start; 0% above 2x.
- 0.25 Kelly: median $1.64 (5th to 95th pct $0.70 to $3.65); 100% below half the start; 0% above 2x.
Only 4 nights are resampled, so these ranges understate real uncertainty. I did not run a Monte Carlo on the w=1 rule: it was picked after seeing test results.

## 7. Verdict

- **No evidence of a real edge.** Rules chosen on train lost money out-of-sample with every staking scheme (flat -15.5%, flat-edge -20.3%, Kelly -45%). Train ROI is negatively rank-correlated with test ROI across rules. Edge-gated rules look great in-sample (93 to 97% positive train ROI) and are 1 to 4% positive OOS: that is the pattern of our model's overconfidence, not of a rule that works.
- The market ask is a better forecast than our model in both splits. Pure-market selection was the only family with positive OOS ROI, and it is a small, selection-biased result.
- Sample is too small to conclude anything about stake sizing. Kelly cannot help without a probability better than the price.
- Sizes: the combo file has 0 wins out of 14 settled combos, 810 unique graded legs, 13 nights, 4 test nights.

## 8. Next experiments

1. **Replicate the pure-market-favorite family forward**: preregister "k=3..5 legs, ask >= .70 chosen by market price only, price all-in at real RFQ quotes", paper-log it for 2+ weeks, and grade it against the real Kalshi RFQ price (markup and fee observed, not assumed). This would also test the H-CEIL hypothesis already in `research/rules_eval_2026-11-12/PREREG_NEXT.md`.
2. **Collect graded legs for Nov 13 to Nov 28 tickets** (e.g. via `leg_hits` and `data/real_bets/*_legs.json` plus public Kalshi settlements, read only). The sample is currently only 13 nights; roughly doubling the nights is the single biggest improvement in power.
3. **Fit a leg-level correction with out-of-sample calibration (isotonic or logistic on model p and ask, blocked by night)** and only then rebuild the grid with an actual edge estimate; the current evidence says the best model is "ask minus a small constant", so test whether any model feature adds information beyond the ask at all.

Files: `backtest.py`, `results.json`, `RESULTS.md` in `research/strategy_lab/`.
