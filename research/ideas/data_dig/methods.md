# Quant methods and paper experiments

Run timestamp: 2026-12-01T05:30:22Z (Pacific: 2026-11-30 9:30 PM PT). Paper only. No bets. No live DBs. No Kalshi calls. Did not use 2026-11-29 or 2026-11-30 settlements to fit or choose a rule.

Scripts and outputs live in `experiments/`. Source files used (read-only):

- `research/grok_work/alt_ladder_2026-11-23/rungs_scored.parquet` — NBA game-family rungs, 9,804 rows, 121 games, dates 2026-10-21..2026-11-22, n_days=21. Model column used: `p_model` (`model_prob` is empty on game-family rows).
- `research/quirky_edges/data/nba_joined.parquet` — historical book lines/scores, 23,773 rows, dates 2007-10-30..2026-11-23.

Fee used throughout (copied from `engine/alt_ladder.py`, also used in Strategy Lab exp43/exp44):

```
fee(ask) = 0.07 * ask * (1 - ask)
cost     = ask + fee(ask)
```

This is the continuous 7% taker fee, not the rounded-cents + 1¢ variant sometimes mentioned in idea text. Sensitivity to the +1¢ variant was not run.

IDEA-56 labels are on every window: `date_min`, `date_max`, `n_days`, `n_games`. `n_days < 14` is flagged TOO SHORT. Nothing was promoted.

## E1 — shrinkage to the ask

Sources: Kelly is not involved here. This is a probability calibration blend, sometimes called shrinkage toward the market.

Formula (predeclared weights w ∈ {0.00, 0.13, 0.25, 0.50, 1.00}):

```
p_w = w * p_model + (1 - w) * ask
```

w=0.13 is the blend weight used in some `R_prod` settings; production `nba|game` currently uses the ask (w=0.0). All weights are reported. We do not pick a winner from the same y and ship it.

Scores: Brier and log loss vs binary `y`.

**Verdict (do not promote). Confidence 6/10 on the measurement, 3/10 that any weight should be shipped.**

Full window 2026-10-21..2026-11-22, n_days=21 (ok), n_games=121, n=9,804, hit rate 0.42972, mean ask 0.44959, mean p_model 0.43408:

| w | Brier | log loss |
|---|------:|---------:|
| 0.00 (ask only) | 0.17010 | **0.51490** |
| 0.13 | 0.17083 | 0.51663 |
| 0.25 | 0.17176 | 0.51893 |
| 0.50 | 0.17454 | 0.52592 |
| 1.00 (model only) | 0.18347 | 0.55088 |

Train split n_days=12 (TOO SHORT) and test split n_days=9 (TOO SHORT) show the same ranking: ask beats every positive w. Test ask logloss 0.51936 vs model 0.53766. Lowest logloss among preregistered weights on the full window is w=0.0. The predeclared test split is 2026-11-09..11-22, n_days=9, TOO SHORT; ask still beat the model there (0.51936 vs 0.53766). This agrees with production using the ask for `nba|game`. It is descriptive, not a new rule.

## E2 — fractional Kelly vs flat $1

Sources: Kelly (1956); Thorp; the usual sports-bet form for a contract that pays $1 and costs c is

```
f* = (p - c) / (1 - c)     if p > c, else 0
stake = fraction * f* * bankroll
```

with fractions in {0.25, 0.50, 1.00}, start bankroll <redacted>. Flat $1 bets $1 on every +EV opportunity and does not compound.

Two stake rules were preregistered:

- **one rung per game**, the rung with the largest (p_model − cost). This is the path used for the verdict.
- **independent rungs** on every +EV rung. Diagnostic only: many rungs in the same game are correlated, so this overbets.

**Verdict (do not promote). Confidence 5/10 on the paper path, 2/10 as a live sizing rule.**

Full window, one-rung-per-game, 121 +EV games (every game had at least one rung with p_model > cost — itself a warning that “edge” is being found by a miscalibrated model):

- flat $1: 121 bets, pnl=**−6.72**, roi=**−0.0556**
- quarter Kelly: terminal bankroll **176.18** (start 1,000)
- half Kelly: terminal **19.33**
- full Kelly: terminal **0.04** (almost ruined)

The model loses to the ask on logloss (E1). Kelly then treats leftover “edge” as real and compounds it into a wipeout. **Do not Kelly-size `p_model` on these NBA game alts.** The test split (n_days=9, TOO SHORT) was also negative: flat $1 pnl=−0.56 on 42 bets; half Kelly ended at 504.41.

## E3 — de-vig method comparison

Two-way American odds are converted to raw implied probabilities:

```
if o > 0:  p = 100 / (o + 100)
if o < 0:  p = (-o) / ((-o) + 100)
```

Then, per market, one of four parameter-free methods (no global fit):

1. **Multiplicative** (proportional): q_i = p_i / Σ p.
2. **Additive**: q_i = p_i − (Σ p − 1)/n; falls back to multiplicative if any q would be negative (big favorites).
3. **Power**: solve k>0 such that Σ p_i^k = 1, then renormalize.
4. **Shin** (Shin 1993): find z ∈ (0,1) such that

```
q_i(z) = (sqrt(z^2 + 4(1-z) p_i^2 / Σp) − z) / (2(1-z))
```

sums to 1 (binary search on z), then renormalize.

Prior window: dates ≤ 2026-04-20 (moneyline n=23,508, n_games=4,350, n_days=3,632, 2007-10-30..2026-04-12, flag ok, mean overround 1.0385). Current window: 2026-10-21..2026-11-22, n=245, n_games=245 (date+away+home; `game_id` was null on these rows), n_days=32, flag ok, src=espn, mean ML overround 1.0419. Totals two-way odds exist mainly on the ESPN subset (prior totals n=3,691).

**Verdict (do not promote). Confidence 7/10 on prior-season ML, 4/10 on method ranking in 2026-27 (tiny gaps).**

Prior ML logloss (home win): multiplicative 0.58746, additive 0.58758, Shin 0.58758, power 0.58796. The four methods are tied for practical purposes; multiplicative is barely first. Current-season ML logloss: power 0.56413, additive/Shin 0.56513, multiplicative 0.56712 — ranking flips, gaps are small. Raw (no de-vig) is worse, as it should be, because the overround is still in the probabilities. Totals are close to a coin flip after de-vig (logloss ≈ 0.6925–0.6926 vs raw 0.69317). No method is a trading edge by itself.

## E4 — Gaussian copula vs independence

Question: for the joint event (home win and over), does a Gaussian copula beat independence?

- Margins: multiplicative-devigged home-win and over probabilities, ESPN two-way ML+totals only.
- rho estimated **only** on dates ≤ 2026-04-20 (prior: n=3,687, n_games=3,684, n_days=490, 2023-10-24..2026-04-12). Pearson correlation of the two binary outcomes = **0.0118**. rho inverted from empirical P11 vs the Gaussian copula at empirical margins = **0.0**.
- Holdout: 2026-10-21..2026-11-22, n=245, n_games=245, n_days=32 (ok). Four-way logloss independence=**1.25984**, copula with rho=0 is identical, copula with Pearson rho is slightly worse (1.25990). Empirical P11=0.249 vs independence mean P11=0.269.

**Verdict (do not promote). Confidence 4/10** (holdout is a short ESPN-odds subset; binary Pearson is a rough copula parameter). Home-win and over are essentially uncorrelated in this book sample. Independence is enough here. A follow-up on Kalshi same-game joints is logged as IDEA-94; it does not refit rho on the Kalshi window.

## What this does not show

- A production sizing or pricing change.
- That “the model has an edge if we just Kelly it.” It does not, on this file.
- That Shin or power de-vig unlocks a Kalshi bet. The methods barely differ on two-way books.


## Teammate corrections (read 2026-11-30 ~10:10 PM PT) — do not treat as positives

These were scored by other lanes on a legal sample that excludes Nov 28–29. They supersede any older 1.465× or “alts are mispriced by distance” talk.

1. **Same-game miss clustering / copula (quant_models_2026-11-30/REPORT.md).** Legal k_legs: 59,874 legs, 261 games, train Nov 6–21 / eval Nov 22–27. Recomputed dispersion, one 0.70–0.85 YES rung per game: pooled D **1.1787**, p **0.0925** (not 1.465). Locked train rho **0.015**. Joint C1/C2 failed: log-loss Δ vs independence 0.000777 and 0.002536, CIs cross 0. Shrinkage S1–S4, ensemble, minutes, and Kelly shadow all failed or were non-evidence. Recommendation: promote nothing. The evaluation window is six days even if something had won.
2. **Exp 51 (IDEA-82/83).** 2026-10-21..11-27 PT, n_days=29 (ok), 212 games, 24,956 legs. Shape ≈ Gaussian (tail CIs include the Gaussian reference). Fee-adjusted hit−ask ALL SPREAD **−3.28 [−3.42, −3.12]**, TOTAL **−3.45 [−3.52, −3.36]**; no distance bucket has a CI above 0. IDEA-83 far−near **−0.38 [−4.59, +4.26], NOT CONFIRMED**.

E1–E4 in this folder used rungs_scored through 2026-11-22 and nba_joined through 2026-11-22 (no Nov 28–29 fit). They are consistent with the above: ask beats `p_model` on those NBA game rungs; Kelly of that `p_model` wipes a paper bankroll; de-vig methods are tied; book home-win and over are essentially uncorrelated. None of E1–E4 is a promotion, and none of them revives 1.465× or a distance edge.
