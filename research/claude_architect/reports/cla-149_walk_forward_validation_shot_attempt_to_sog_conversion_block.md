# CLA-149: Walk-forward validation of NHL shot-attempt-to-SOG conversion (blocked and missed shots)

**Worker:** Claude Architect (Worker 7). **Date:** 2026-12-26. **Catalog item:** NHL-01 (with the opponent-block part of NHL-02). **Type:** chronological walk-forward backtest that was actually run, plus a shadow specification. Nothing in production was read, changed or placed.

## 0. Verdict

**Reject for promotion.** Splitting shots on goal (SOG) into attempts, blocked share and missed share does not raise the hit rate or improve the calibration of 90%+ legs beyond what a plain ensemble already gives, and it has no measurable effect on real Kalshi legs or on game-total tails. Two narrow findings are worth shadowing.

| Question | Result | Decision |
|---|---|---|
| Does the decomposition forecast SOG counts better than a rolling SOG rate? | Yes. Out-of-sample log loss −52.1 ± 8.0 (×10⁻⁴), better on 39 of 50 dates | Confirms CLA-068 |
| Which part earns it? | Attempt volume −34.0 ± 10.0; opponent block rate −12.7 ± 3.1; the player's own conversion −5.5 ± 5.2 (noise) | **Player conversion as a mean feature: reject** |
| Does a blend with production v3 help the full distribution? | Yes. −46.4 ± 9.3, negative in 4 of 4 folds | Shadow (unchanged from CLA-068) |
| Does it help 90%+ YES floors? | No. Production 93.02% hit on 960 legs; blend 92.93% on 934 | **Reject** |
| Does it help 90%+ NO ceilings? | Any blend fixes a small production overconfidence (93.58% → 94.08% hit at the same 93.9% claim). A blend with a plain rolling rate does the same (94.14%). The decomposition adds −0.06 ± 0.06 pp | **Reject as a conversion effect** |
| Opponent shot-blocking as a leg flag | Null against production on floors (+1.22 ± 1.35 pp) and ceilings (−0.60 ± 0.38 pp) | **Reject** |
| Low-conversion players' SOG ceilings | Production NO ceilings hit 93.12% against 94.65% claimed (−1.54 ± 0.40 pp, n = 5,275, negative in 4 of 4 folds) | **Shadow flag `LOWCONV_CEILING`** |
| High-conversion, high-volume shooters' 1+ SOG floors | Production floors hit 95.67% against 93.17% claimed (+2.51 ± 0.85 pp, n = 393, positive in 4 of 4 folds) | **Shadow flag `HICONV_FLOOR`** (ranking only) |
| Real Dabble SOG legs | 82 priced legs: the decomposition had the worst Brier score of five forecasts (0.2405 against 0.2368 for the Dabble price) | No support |
| Real Kalshi points, goals and assists NO legs | No conversion or block effect against the ask that holds across date blocks | **Reject** |
| Game-total tail boosters | No tercile of team conversion, block share or miss share shifts Over 8.5, Over 9.5, Under 3.5 or Under 4.5 reliably (369 games) | **Reject** |

Three limits on all of this:

- **One season.** The test covers 50 dates (2026-11-01 to 2026-12-22). Production predictions exist for 43 of them.
- **No priced 90%+ SOG leg exists on disk.** The placed-leg ledger and the forward tracker hold Kalshi NHL goals, assists, points, totals and spreads, but no shots market. Dabble SOG legs sit at main lines (1.5, 2.5, 3.5) near 60%. So both shadow flags are measured against the production model's own probability, never against an executable price.
- **Everything was computed with inline `jq`.** Python and DuckDB are refused in this runner. The prototype script in §12.3 was written but not executed.

## 1. What this adds to CLA-068

CLA-068 tested the same decomposition with shrinkage weights set a priori and one tune/test split. It reported a log-loss gain and "within noise" on protected floors. This brief:

1. Chooses every hyperparameter on earlier dates only, in four chronological folds.
2. Separates the three components (attempt volume, player conversion, opponent blocks).
3. Scores 90%+ floors and ceilings with calibration bands, paired Brier scores and veto/add sets.
4. Adds an attribution control (production blended with a plain rolling rate).
5. Tests conversion as a leg-level flag against production, with a dose-response table and a dispersion check.
6. Joins real Dabble SOG legs, real Kalshi points, goals and assists legs, and game totals.

## 2. Data

| Source | Use | Size |
|---|---|---|
| `CLA-068_scripts/feat.jsonl` (built from NHL play-by-play; every cumulative field uses strictly earlier dates) | Outcomes and as-of counts | 600 games, 21,600 skater-games, 2026-09-29 to 2026-12-22 |
| MoneyPuck 2025-26 skater totals (inside the same file) | Pre-season priors, known before the first 2026-27 game | Full prior season |
| `CLA-068_scripts/joined.jsonl` | Production v3 SOG pmf per skater-game (`features_asof` before the game date on every row) | 43 slates in the test window, 11,373 rows |
| `CLA-088_scripts/legs_u.jsonl` | Graded Dabble SOG legs | 148 legs; 106 inside the test window; 82 with a Dabble price |
| `CLA-060_scripts/ft_legs.jsonl` + `ft_results.jsonl` | Tracked Kalshi points legs with last pre-game quote | 2,136 graded legs, 14 dates |
| `research/loss_autopsy/legs_all.jsonl` | Placed Kalshi goals and assists NO legs (pre-game only) | 155 and 64 unique legs, 4 dates |
| `CLA-084_scripts/g_2026.jsonl` | Exact final totals | 600 games |

Definitions follow the catalog: SOG = `shot-on-goal` + `goal`; missed = `missed-shot`; blocked = `blocked-shot`, credited to the shooter and the shooter's roster team; shootouts excluded. CLA-068 checked the extract against MoneyPuck (SOG / blocked / missed shares 48.45% / 26.40% / 25.15% against 47.77% / 26.71% / 25.52%).

Not available, and therefore not tested: a closing total for most 2026-27 games (the ESPN odds extract covers 163 games), a Kalshi shots market, shot-location splits of blocks, and any earlier season of play-by-play in a readable format.

## 3. Method

### 3.1 Features

For player *i* before a game: *n* games dressed this season; *S*, *M*, *B* cumulative SOG, missed and blocked attempts; *A = S + M + B*. Subscript 0 is the 2025-26 total. Position priors (forwards / defence): SOG per game 1.685 / 1.273; attempts per game 3.301 / 3.113; blocked share 0.2205 / 0.365; missed share 0.2690 / 0.2261.

| Name | Formula |
|---|---|
| Pre-season rates | `r0 = (S0 + 20·pos_sog)/(GP0 + 20)`; `a0 = (A0 + 20·pos_att)/(GP0 + 20)`; `b0 = (B0 + 150·pos_blk)/(A0 + 150)`; `m0 = (M0 + 300·pos_mis)/(A0 + 300)` |
| **B0** rolling SOG | `λ_B0 = (k0·r0 + S)/(k0 + n)` |
| **ATT** volume only | `Â = (ka·a0 + A)/(ka + n)`; `λ_ATT = Â·(1 − pos_blk − pos_mis)` |
| **DEC0** decomposition | `b̂ = (kb·b0 + B)/(kb + A)`; `m̂ = (2kb·m0 + M)/(2kb + A)`; `λ_DEC0 = Â·(1 − b̂ − m̂)` |
| Opponent block index | `rb = [(opp_blocks + 600·b_lg)/(opp_attempts_faced + 600)] / b_lg`, with `b_lg` the as-of league blocked share |
| **DEC** with opponent | `λ_DEC = Â·(1 − b̂·rb^η − m̂)` |
| Conversion ratio (flag input) | `cr = (1 − b150 − m300)/(1 − pos_blk − pos_mis)`, with `b150 = (150·b0 + B)/(150 + A)` and `m300 = (300·m0 + M)/(300 + A)` |

ATT against DEC0 isolates the player's own conversion: both use the same attempt rate, and only DEC0 uses the player's blocked and missed shares.

SOG counts use a negative binomial with size 15 (CLA-068's tune-window choice, kept fixed).

### 3.2 Walk-forward folds

Hyperparameters come from a grid: `k0` and `ka` in {8, 15, 25}; `kb` in {60, 150, 400, prior-season only}; `η` in {0, 0.5, 1}. For each fold the configuration with the lowest mean log loss on all earlier dates (from 2026-10-10) is used on the fold.

| Fold | Test dates | Rows | Earlier dates used | Chosen `k0` | `ka` | `kb` | `η` |
|---|---|---|---|---|---|---|---|
| 1 | Nov 1 – Nov 13 | 3,060 | 22 | 15 | 8 | 400 | 1 |
| 2 | Nov 14 – Nov 25 | 3,168 | 35 | 15 | 8 | prior season only | 1 |
| 3 | Nov 27 – Dec 9 | 3,564 | 46 | 15 | 8 | 400 | 1 |
| 4 | Dec 10 – Dec 22 | 3,672 | 59 | 15 | 8 | 400 | 1 |

The selection is itself a finding. In every fold the data chose the heaviest available shrinkage of in-season conversion (400 attempts for the blocked share, 800 for the missed share) or dropped it entirely. A regular skater takes about 100 attempts in 30 games, so in-season conversion carries a weight near 20% for blocks and 11% for misses. Light shrinkage (60 / 120) was the worst option at every fold start (for example 1.53409 against 1.53261 at fold 4).

`ka = 8` is at the edge of the grid; a lighter prior on attempts might do slightly better and was not tried.

### 3.3 Legs

- **YES floor:** the highest rung *k* with `P(SOG ≥ k) ≥ 0.90`.
- **NO ceiling:** the lowest rung *k* with `P(SOG < k) ≥ 0.90` (a NO on "*k*+ shots").
- "All rungs" tables add every other rung at 0.90 or more, with NO legs above 0.995 dropped.
- Flag cuts are the terciles of fold-1 rows with baseline mean at least 1.0: `cr` 0.986 and 1.030; `rb` 0.987 and 1.028. Folds 2–4 are therefore out of sample for every flag table.
- Standard errors cluster by date. "±" is one standard error throughout.

## 4. Count forecasts: which component matters

Out-of-sample negative-binomial log loss per skater-game. Differences are ×10⁻⁴; negative is better.

| Fold | Rows | B0 | ATT | DEC0 | DEC | ATT − B0 | DEC0 − ATT | DEC − DEC0 | DEC − B0 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 3,060 | 1.53306 | 1.52748 | 1.52753 | 1.52746 | −55.7 ± 22.0 | +0.5 ± 9.4 | −0.7 ± 5.1 | −56.0 ± 22.8 |
| 2 | 3,168 | 1.53497 | 1.52770 | 1.52931 | 1.52724 | −72.8 ± 20.1 | +16.1 ± 10.8 | −20.7 ± 4.8 | −77.4 ± 13.7 |
| 3 | 3,564 | 1.53360 | 1.53294 | 1.53086 | 1.52994 | −6.6 ± 16.1 | −20.8 ± 7.1 | −9.2 ± 6.2 | −36.6 ± 14.3 |
| 4 | 3,672 | 1.53572 | 1.53482 | 1.53340 | 1.53149 | −9.1 ± 15.7 | −14.2 ± 8.6 | −19.0 ± 6.4 | −42.3 ± 12.3 |
| All | 13,464 | 1.53438 | 1.53098 | 1.53043 | 1.52916 | **−34.0 ± 10.0** | **−5.5 ± 5.2** | **−12.7 ± 3.1** | **−52.1 ± 8.0** |

- The full decomposition beats the rolling rate on 39 of 50 dates.
- **Attempt volume** is the largest part. Its gain is concentrated in folds 1 and 2 (early season, when the attempt count stabilises faster than the SOG count).
- **Opponent block rate** adds a small, steady gain (negative in all four folds).
- **The player's own conversion** adds nothing reliable: −5.5 ± 5.2, better on 25 of 50 dates, with the sign changing between the first two folds and the last two.

CLA-068's a-priori version without the opponent term (shrinkage 150 / 300, `ka` 15) scored −23.3 ± 5.2 against B0 on the same 50 dates. The walk-forward version without the opponent term scores −39.5 ± 7.4. On the training loss the lighter attempt prior accounts for most of that difference (about 0.0012 of log loss at the fold-4 start, against 0.0003 for the heavier conversion shrinkage).

## 5. 90%+ legs chosen by each model

### 5.1 What a 90% SOG leg looks like

No player reached 90% at "2+ SOG" under any arm, so every YES floor in this section is a "1+ SOG" leg for a shooter with a mean near 2.4 or more. NO ceilings exist for every skater-game (mean rung about "NO 4+").

### 5.2 Hit rate, calibration and Brier by arm (50 dates)

MIX is the geometric mean of the B0 and DEC means.

| Side | Arm | Legs | Hit | Claimed | Gap (pp) | Brier |
|---|---|---|---|---|---|---|
| YES floor | B0 | 1,106 | 93.58% | 92.92% | +0.66 ± 0.64 | 0.05964 |
| YES floor | ATT | 1,177 | 92.86% | 92.94% | −0.08 ± 0.85 | 0.06588 |
| YES floor | DEC0 | 1,167 | 92.80% | 92.93% | −0.13 ± 0.68 | 0.06615 |
| YES floor | DEC | 1,156 | 92.91% | 92.97% | −0.07 ± 0.78 | 0.06524 |
| YES floor | MIX | 1,121 | 93.22% | 92.92% | +0.30 ± 0.69 | 0.06261 |
| NO ceiling | B0 | 13,464 | 94.24% | 93.85% | +0.39 ± 0.22 | 0.05375 |
| NO ceiling | ATT | 13,464 | 94.14% | 93.91% | +0.23 ± 0.21 | 0.05469 |
| NO ceiling | DEC0 | 13,464 | 94.18% | 93.87% | +0.31 ± 0.21 | 0.05441 |
| NO ceiling | DEC | 13,464 | 94.24% | 93.87% | +0.36 ± 0.21 | 0.05392 |
| NO ceiling | MIX | 13,464 | 94.24% | 93.87% | +0.38 ± 0.22 | 0.05372 |

The plain rolling rate has the best floor hit rate and Brier score. On ceilings all five arms are within 0.10 pp of each other.

Calibration bands, all rungs from 0.90 to 0.995:

| Band | B0 NO legs | Hit | Claimed | DEC NO legs | Hit | Claimed | B0 YES legs | Hit | Claimed | DEC YES legs | Hit | Claimed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0.90–0.92 | 2,885 | 90.71% | 91.01% | 2,823 | 91.00% | 91.05% | 453 | 91.39% | 90.90% | 466 | 90.13% | 90.94% |
| 0.92–0.94 | 3,802 | 93.87% | 93.05% | 3,856 | 93.52% | 93.05% | 290 | 93.45% | 93.00% | 309 | 93.53% | 93.04% |
| 0.94–0.96 | 4,744 | 95.30% | 95.02% | 4,725 | 95.49% | 95.02% | 260 | 95.38% | 94.97% | 264 | 95.08% | 94.88% |
| 0.96–0.98 | 3,239 | 96.94% | 96.72% | 3,656 | 97.24% | 96.80% | 103 | 99.03% | 96.43% | 117 | 97.44% | 96.56% |
| 0.98–0.995 | 169 | 98.22% | 98.27% | 185 | 98.38% | 98.21% | 0 | — | — | 0 | — | — |

Both models are calibrated to within a point in every band. The decomposition does not change the picture.

### 5.3 Same legs, paired

Legs where the baseline probability is 0.85 or more, scored under every arm. Brier differences are against B0, ×10⁻⁴.

| Side | Legs | Hit | Brier B0 | ATT | DEC0 | DEC | MIX |
|---|---|---|---|---|---|---|---|
| YES | 2,873 | 90.22% | 0.08755 | +3.85 ± 2.60 | −0.53 ± 2.03 | −0.97 ± 2.47 | −1.01 ± 1.22 |
| NO | 20,356 | 92.86% | 0.06516 | −1.96 ± 0.83 | −2.04 ± 0.60 | −3.01 ± 0.65 | −2.22 ± 0.32 |

On NO legs the gain is statistically clear and tiny: 0.0003 on a Brier score of 0.065, or 0.5%.

Legs that change sides at the 0.90 threshold when DEC replaces B0:

| Side | Set | Legs | Hit | B0 said | DEC said |
|---|---|---|---|---|---|
| YES | Dropped by DEC | 140 | 90.71% | 90.71% | 89.03% |
| YES | Added by DEC | 190 | 87.37% | 89.01% | 90.82% |
| NO | Dropped by DEC | 859 | 86.50% | 91.01% | 88.68% |
| NO | Added by DEC | 1,265 | 91.23% | 88.69% | 91.24% |

- **YES floors:** the decomposition is wrong in both directions. It drops legs that hit as often as the baseline said and adds legs that hit 3.5 pp below its own claim.
- **NO ceilings:** the decomposition is right in both directions. The dropped legs hit 4.5 pp under the baseline's claim, and the added legs hit exactly as claimed.

The NO result does not survive the comparison with production in §7.

## 6. Flags against the rolling baseline

Legs with baseline probability 0.90 or more, split by the fixed fold-1 cuts. Gap is hit rate minus the baseline's claim, in points.

| Side | Flag | Level | Legs | Hit | Claimed | Gap | Gap by fold (1, 2, 3, 4) | Gap under DEC |
|---|---|---|---|---|---|---|---|---|
| YES | Conversion `cr` | low | 351 | 93.16% | 92.49% | +0.68 ± 1.41 | +1.47, −1.83, −0.66, +3.11 | +0.19 ± 1.41 |
| YES | Conversion `cr` | middle | 258 | 89.92% | 92.95% | −3.03 ± 1.50 | −2.10, −6.22, −4.16, −0.84 | −2.82 ± 1.50 |
| YES | Conversion `cr` | high | 497 | 95.77% | 93.21% | +2.56 ± 0.72 | +3.22, +3.25, +1.98, +1.80 | +2.97 ± 0.71 |
| NO | Conversion `cr` | low | 5,948 | 93.39% | 94.40% | −1.01 ± 0.36 | −0.34, −1.32, −1.40, −0.92 | −0.38 ± 0.36 |
| NO | Conversion `cr` | middle | 4,646 | 95.31% | 94.15% | +1.16 ± 0.30 | +0.64, +1.15, +1.37, +1.37 | +0.90 ± 0.31 |
| NO | Conversion `cr` | high | 4,245 | 94.94% | 93.78% | +1.15 ± 0.35 | +1.63, +1.72, +1.07, +0.36 | +0.41 ± 0.35 |
| YES | Opponent blocks `rb` | low | 362 | 93.65% | 92.94% | +0.71 ± 1.41 | +1.37, +0.98, −3.63, +4.60 | +0.22 ± 1.40 |
| YES | Opponent blocks `rb` | high | 382 | 93.98% | 92.91% | +1.07 ± 1.00 | +1.04, −1.76, +3.06, +1.09 | +1.60 ± 0.99 |
| NO | Opponent blocks `rb` | low | 5,185 | 93.85% | 94.17% | −0.33 ± 0.33 | +0.45, −0.90, −0.48, −0.26 | +0.20 ± 0.33 |
| NO | Opponent blocks `rb` | high | 4,902 | 95.14% | 94.15% | +1.00 ± 0.37 | +0.83, +0.57, +1.11, +1.37 | +0.47 ± 0.37 |

Two patterns hold in all four folds against the baseline: low-conversion players break ceilings more often than a rolling SOG rate expects, and ceilings against high-block opponents are about a point safer. A 1+ floor against a high-block opponent is **not** weaker (93.98% against 92.91% claimed). The idea "avoid shot floors against shot-blocking teams" has no support here.

## 7. Against the production v3 model

43 slates, 11,373 skater-games. Fold 4 has only 7 slates (1,895 rows).

### 7.1 Count log loss

Differences against production, ×10⁻⁴.

| Arm | Fold 1 | Fold 2 | Fold 3 | Fold 4 | All |
|---|---|---|---|---|---|
| Production log loss | 1.52700 | 1.52997 | 1.53299 | 1.54581 | 1.53281 |
| 50/50 blend with NB(DEC) | −33.0 ± 9.9 | −54.1 ± 26.9 | −43.4 ± 13.8 | −59.0 ± 21.6 | **−46.4 ± 9.3** |
| Production tilted by DEC/B0 | −6.4 ± 27.0 | −36.0 ± 15.5 | +7.5 ± 18.0 | +3.6 ± 21.0 | −8.6 ± 10.3 |
| NB(DEC) alone | −5.4 ± 20.5 | −28.1 ± 48.5 | −6.2 ± 27.6 | −28.8 ± 41.1 | −15.8 ± 17.4 |

The blend gain reported in CLA-068 (−41.8 ± 10.9) replicates with walk-forward hyperparameters and holds in every fold.

### 7.2 90%+ legs

| Side | Model | Legs | Hit | Claimed | Gap (pp) | Brier | Mean rung |
|---|---|---|---|---|---|---|---|
| YES floor | Production | 960 | 93.02% | 92.78% | +0.24 ± 0.80 | 0.06432 | 1 |
| YES floor | Blend with DEC | 934 | 92.93% | 92.85% | +0.08 ± 0.79 | 0.06504 | 1 |
| YES floor | Blend with B0 | 895 | 93.63% | 92.89% | — | — | 1 |
| YES floor | NB(DEC) alone | 991 | 92.33% | 92.95% | −0.62 ± 0.85 | 0.06999 | 1 |
| NO ceiling | Production | 11,373 | 93.58% | 93.87% | −0.29 ± 0.22 | 0.05956 | 4.174 |
| NO ceiling | Blend with DEC | 11,373 | 94.08% | 93.85% | +0.23 ± 0.22 | 0.05513 | 4.229 |
| NO ceiling | Blend with B0 | 11,373 | 94.14% | 93.87% | — | 0.05470 | 4.248 |
| NO ceiling | Blend with ATT | 11,373 | 94.07% | 93.84% | — | 0.05527 | 4.227 |

Production calibration bands, all rungs from 0.90 to 0.995:

| Band | NO legs | Hit | Claimed | Blend NO legs | Hit | Claimed | YES legs | Hit | Claimed |
|---|---|---|---|---|---|---|---|---|---|
| 0.90–0.92 | 2,558 | 90.54% | 91.01% | 2,548 | 90.42% | 91.03% | 407 | 91.40% | 90.92% |
| 0.92–0.94 | 3,029 | 92.18% | 93.04% | 3,056 | 93.78% | 93.04% | 281 | 91.46% | 92.96% |
| 0.94–0.96 | 3,970 | 95.14% | 95.05% | 4,039 | 95.10% | 95.05% | 197 | 96.95% | 94.96% |
| 0.96–0.98 | 3,627 | 96.47% | 96.88% | 3,583 | 97.29% | 96.78% | 75 | 97.33% | 96.51% |
| 0.98–0.995 | 706 | 97.03% | 98.49% | 58 | 100% | 98.20% | 0 | — | — |
| All | 13,890 | 94.09% | 94.52% | 13,284 | 94.51% | 94.30% | 960 | 93.02% | 92.78% |

Production is 0.43 ± 0.22 pp overconfident on SOG ceilings overall and 1.46 pp overconfident in the 0.98+ band (706 legs). Its floors are calibrated.

Paired on the same legs (production probability 0.85 or more): the blend changes the Brier score by −1.44 ± 1.81 on 2,368 YES legs and by −3.24 ± 0.97 on 18,460 NO legs (×10⁻⁴).

Legs that change sides at 0.90 when the blend replaces production:

| Side | Set | Legs | Hit | Production said | Blend said |
|---|---|---|---|---|---|
| YES | Dropped | 109 | 91.74% | 90.63% | 89.08% |
| YES | Added | 83 | 90.36% | 89.34% | 90.49% |
| NO | Dropped | 1,218 | 88.67% | 91.38% | 88.54% |
| NO | Added | 593 | 92.24% | 89.02% | 90.85% |

On ceilings the blend removes 1,218 legs that hit 2.7 pp under production's claim and adds 593 that hit above the blend's own claim.

### 7.3 Is that the decomposition, or just an ensemble?

Production was blended 50/50 with each arm in turn.

| Blend partner | Log loss vs production (×10⁻⁴) | NO-ceiling hit | NO-ceiling Brier |
|---|---|---|---|
| Rolling SOG (B0) | −17.7 ± 9.6 | 94.14% | 0.05470 |
| Attempts × position conversion (ATT) | −42.2 ± 8.6 | 94.07% | 0.05527 |
| Decomposition without opponent (DEC0) | −40.9 ± 9.3 | 94.00% | 0.05587 |
| Decomposition with opponent (DEC) | −46.4 ± 9.3 | 94.08% | 0.05513 |

Paired differences between blends:

| Contrast | Result |
|---|---|
| ATT blend − B0 blend, log loss | −24.5 ± 5.6 |
| DEC0 blend − ATT blend, log loss | +1.2 ± 2.8 |
| DEC blend − B0 blend, log loss | −28.7 ± 4.7 |
| DEC blend − production, NO-ceiling hit rate | +0.50 ± 0.09 pp |
| B0 blend − production, NO-ceiling hit rate | +0.56 ± 0.08 pp |
| DEC blend − B0 blend, NO-ceiling hit rate | −0.06 ± 0.06 pp |

- For the full count distribution, attempt volume is the useful new information (−24.5 ± 5.6 beyond a rolling-rate blend). The player's blocked and missed shares add nothing on top (+1.2 ± 2.8).
- For 90%+ ceilings, the improvement is an ensemble effect. A blend with the plain rolling rate has the best hit rate and the best Brier score. Part of every blend's hit-rate gain is a slightly looser rung (4.23 to 4.25 against 4.17).

**So the topic's central claim fails where it matters for this brief:** conversion, blocked share and missed share do not improve 90%+ SOG legs.

## 8. Conversion as a leg flag against production

The flags in §6 were re-tested against production's own probabilities.

### 8.1 Tercile table

Legs with production probability 0.90 or more (all rungs to 0.995). Gap is hit rate minus production's claim.

| Side | Flag | Level | Legs | Hit | Claimed | Gap (pp) | By fold (1, 2, 3, 4) | Folds 2–4 only |
|---|---|---|---|---|---|---|---|---|
| YES | `cr` | low | 336 | 90.18% | 92.35% | −2.17 ± 1.69 | +0.49, −2.56, −4.50, −2.12 | −3.29 ± 2.15 (236) |
| YES | `cr` | middle | 231 | 92.64% | 92.76% | −0.12 ± 1.63 | −0.56, −0.39, −2.55, +6.97 | +0.10 ± 2.21 (153) |
| YES | `cr` | high | 393 | 95.67% | 93.17% | **+2.51 ± 0.85** | +3.86, +2.24, +1.79, +2.03 | +2.02 ± 1.08 (289) |
| NO | `cr` | low | 5,275 | 93.12% | 94.65% | **−1.54 ± 0.40** | −0.83, −1.85, −1.67, −1.84 | −1.77 ± 0.49 (3,943) |
| NO | `cr` | middle | 4,561 | 94.85% | 94.65% | +0.20 ± 0.34 | +0.13, +0.54, +0.57, −0.89 | +0.22 ± 0.41 |
| NO | `cr` | high | 4,054 | 94.50% | 94.20% | +0.30 ± 0.35 | +0.77, +0.73, +0.60, −1.63 | +0.15 ± 0.38 |
| YES | `rb` | low | 378 | 92.86% | 92.76% | +0.10 ± 1.56 | +2.31, +0.99, −3.56, +1.23 | −0.79 ± 2.11 |
| YES | `rb` | high | 270 | 94.07% | 92.86% | +1.22 ± 1.35 | +1.46, −2.64, +2.06, +7.31 | +1.11 ± 1.73 |
| NO | `rb` | low | 4,810 | 94.01% | 94.58% | −0.57 ± 0.35 | +0.21, −0.91, −0.43, −1.42 | −0.81 ± 0.40 |
| NO | `rb` | high | 4,601 | 93.91% | 94.51% | −0.60 ± 0.38 | +0.14, −0.73, −0.32, −1.92 | −0.84 ± 0.49 |

- **Opponent blocks: null.** Both extremes sit at production's overall ceiling gap. Production already carries an opponent shot-suppression term.
- **Low-conversion ceilings: real against production.** Negative in every fold, and −1.77 ± 0.49 on the three folds that did not set the cut.
- **High-conversion floors: real against production**, on a small sample. Positive in every fold; +2.02 ± 1.08 on folds 2–4.

Twelve cells were examined. The two highlighted cells have |z| of 3.9 and 3.0, so the first survives a 12-way Bonferroni correction and the second is marginal.

### 8.2 Dose-response (six bins, tightest rung only)

| `cr` bin | NO legs | Hit | Claimed | Gap (pp) | Gap under blend | YES legs | Hit | Claimed | Gap (pp) |
|---|---|---|---|---|---|---|---|---|---|
| below 0.946 | 1,488 | 91.33% | 93.84% | −2.51 ± 0.59 | −1.06 ± 0.57 | 128 | 89.06% | 93.00% | −3.93 ± 3.35 |
| 0.946–0.986 | 2,697 | 92.99% | 93.96% | −0.97 ± 0.56 | −0.30 ± 0.52 | 208 | 90.87% | 91.94% | −1.08 ± 1.96 |
| 0.986–1.007 | 1,787 | 94.07% | 94.05% | +0.02 ± 0.52 | +0.62 ± 0.49 | 115 | 90.43% | 92.11% | −1.68 ± 3.01 |
| 1.007–1.030 | 1,908 | 94.55% | 93.85% | +0.69 ± 0.50 | +0.87 ± 0.52 | 116 | 94.83% | 93.41% | +1.42 ± 1.97 |
| 1.030–1.074 | 2,428 | 94.48% | 93.77% | +0.71 ± 0.39 | +1.09 ± 0.36 | 207 | 95.65% | 93.74% | +1.91 ± 1.39 |
| above 1.074 | 1,065 | 93.62% | 93.62% | −0.01 ± 0.72 | −0.39 ± 0.71 | 186 | 95.70% | 92.53% | +3.17 ± 1.46 |

The floor gap rises from the bottom bins to the top bins (bins two and three are out of order by less than one standard error). The ceiling gap rises across the first five bins and falls back to zero in the top bin. The low-conversion ceiling gap was negative on 28 of 43 slates.

By rung, the low-conversion ceiling shortfall sits in the low rungs:

| NO rung | Legs | Hit | Claimed |
|---|---|---|---|
| NO 3+ | 1,553 | 91.11% | 93.60% |
| NO 4+ | 1,317 | 92.79% | 94.50% |
| NO 5+ | 808 | 92.95% | 93.71% |
| NO 6+ | 396 | 94.70% | 93.97% |
| NO 7+ | 82 | 95.12% | 93.15% |

### 8.3 Why: a mean bias at the bottom and lower variance at the top

**Low conversion is a mean bias.** Observed SOG divided by the production mean, by bin: 1.108, 1.047, 0.981, 0.991, 0.979, 1.018. The lowest bin is above 1 in every fold (1.074, 1.192, 1.040, 1.145). Players whose attempts have been blocked or missed more than usual regress toward normal conversion, and production (like any SOG-based rate) under-predicts them by about 11%.

**High conversion among high-volume shooters is a variance effect.** For skater-games with baseline mean of 2.4 or more:

| `cr` group | Rows | Observed mean | DEC mean | Zero-SOG games | NB(15) predicts | Squared error ÷ NB variance | By fold |
|---|---|---|---|---|---|---|---|
| low | 421 | 2.834 | 2.894 | 8.79% | 7.48% | 0.957 | 0.923, 0.913, 0.851, 1.134 |
| middle | 361 | 2.693 | 2.815 | 9.97% | 8.20% | 0.898 | 0.959, 0.757, 0.903, 0.931 |
| high | 578 | 2.796 | 2.867 | 5.71% | 7.76% | 0.808 | 0.807, 0.827, 0.849, 0.747 |

The high group's mean is not under-predicted (2.80 observed against 2.87), yet it has fewer zero-shot games than the model expects in all four folds (−3.05, −2.71, −0.56, −1.90 pp). Its counts are close to Poisson. A size grid confirms it: log loss for this group falls from 1.88197 at size 15 to 1.87419 at size 400, and a large size wins in every fold. Using size 400 on folds 2–4 (chosen from earlier folds) improves log loss by 74 ×10⁻⁴ on 433 rows; no standard error was computed for that figure. For every other conversion-by-volume group the pooled optimum is size 15 or 30.

### 8.4 A conversion correction on the production mean does not validate

A one-parameter elasticity `E[SOG] = production mean × exp(α + β·ln cr)` was fitted on earlier folds and applied to the next.

| Fitted on | β (conversion) | β (opponent blocks) |
|---|---|---|
| Fold 1 | −0.70 ± 0.27 | −0.07 ± 0.30 |
| Folds 1–2 | −0.89 ± 0.19 | −0.50 ± 0.20 |
| Folds 1–3 | −0.60 ± 0.15 | −0.39 ± 0.16 |
| All (reference) | −0.56 ± 0.13 | −0.42 ± 0.14 |

Out of sample (folds 2–4, 8,564 rows, 31 slates):

| Metric | Production | Conversion-tilted |
|---|---|---|
| Log loss difference (×10⁻⁴) | — | −2.6 ± 6.8 (by fold −20.7 ± 12.1, +16.2 ± 7.8, −7.6 ± 9.5) |
| Observed ÷ predicted mean, low `cr` | 1.073 | 1.017 |
| Observed ÷ predicted mean, high `cr` | 1.003 | 1.050 |
| NO-ceiling gap, low `cr` (3,119 legs) | −1.66 ± 0.48 pp | −0.62 ± 0.47 pp |
| NO-ceiling gap, high `cr` (2,653 legs) | +0.25 ± 0.42 pp | −1.07 ± 0.50 pp |
| NO-ceiling gap, all (8,564 legs) | −0.38 ± 0.28 pp | −0.42 ± 0.28 pp |
| YES-floor gap, high `cr` | +2.02 ± 1.08 pp | +2.84 ± 0.87 pp |

An elasticity four standard errors from zero in-sample gave no out-of-sample gain. The relation is one-sided: the tilt repairs the low group and breaks the high group by the same amount. Applying the tilt only below `cr` 0.986 would bring the pooled ceiling hit rate to 93.92% against a 93.92% claim, but that rule was formed after seeing these folds. It is a hypothesis for the forward shadow, not a result.

## 9. Real legs

### 9.1 Dabble SOG legs

148 graded SOG legs exist (Oct 28 to Dec 17). 106 fall in the test window and all joined; the box-score SOG equals the graded value on 106 of 106. 82 carry a Dabble no-vig price, on 9 dates. Overall hit rate 63.2%.

| Forecast (82 priced legs) | Brier |
|---|---|
| NB at the rolling rate (B0) | 0.23474 |
| Production slip model | 0.23611 |
| Dabble no-vig price | 0.23682 |
| Average of price and NB(DEC) | 0.23757 |
| NB at the decomposition mean (DEC) | 0.24052 |

| Leg group (all 106) | Legs | Hit | DEC said |
|---|---|---|---|
| Less, low `cr` | 31 | 67.7% | 62.3% |
| Less, middle `cr` | 23 | 73.9% | 59.6% |
| Less, high `cr` | 20 | 45.0% | 60.3% |
| More, low `cr` | 11 | 63.6% | 57.5% |
| More, middle `cr` | 7 | 42.9% | 57.0% |
| More, high `cr` | 14 | 71.4% | 57.0% |

With 82 legs a Brier difference of 0.005 is far inside the noise, so this neither confirms nor refutes anything. It gives no support: the decomposition was the worst of the five, and "Less" legs on low-conversion players (the group the ceiling flag warns about) hit above their probability, not below.

### 9.2 Kalshi points NO legs (forward tracker, quotes under 5c wide)

2,041 legs on 14 dates. Blocks are Dec 3–8, Dec 9–14 and Dec 15 onward (988, 630 and 423 legs).

| Group | Legs | Hit | Ask | Hit − ask (pp) | By block | Ask ≥ 0.90: legs, hit − ask |
|---|---|---|---|---|---|---|
| All | 2,041 | 82.85% | 83.02% | −0.17 ± 1.09 | — | 597, −0.85 ± 0.99 |
| Low `cr` | 672 | 80.21% | 82.64% | −2.43 ± 1.68 | −3.70, −3.14, +2.13 | 196, −1.82 ± 2.32 |
| Middle `cr` | 596 | 84.40% | 83.32% | +1.07 ± 1.59 | −0.77, +3.46, +1.81 | 198, −0.45 ± 1.53 |
| High `cr` | 773 | 83.96% | 83.11% | +0.85 ± 1.20 | −1.96, +1.44, +6.42 | 203, −0.32 ± 2.06 |
| Low opponent blocks | 721 | 82.25% | 83.23% | −0.98 ± 2.10 | −0.98, −3.21, +2.46 | 226, −4.42 ± 2.09 |
| Middle opponent blocks | 656 | 81.86% | 83.33% | −1.47 ± 3.24 | −6.05, +4.01, +0.24 | 202, +0.60 ± 2.00 |
| High opponent blocks | 664 | 84.49% | 82.49% | +2.00 ± 1.57 | +0.12, +0.65, +7.49 | 169, +2.18 ± 1.20 |

- Conversion: the low group runs under the ask, in the same direction as the SOG ceiling flag, but at 1.4 standard errors and with the sign reversed in the last block. **Null.**
- Opponent blocks at ask 0.90+: 94.67% against 88.05% between the extreme terciles. The all-ask version of the same split is not significant and comes almost entirely from one block. This overlaps the opponent-defence flag that CLA-120 found and could not replicate across blocks. **Shadow note only; not a new signal.**

### 9.3 Placed Kalshi goals and assists NO legs

| Market | Group | Legs | Hit | Ask |
|---|---|---|---|---|
| Goals | All (4 dates) | 152 | 91.45% | 89.28% |
| Goals | Low `cr` | 56 | 92.86% | 90.05% |
| Goals | Middle `cr` | 51 | 96.08% | 88.69% |
| Goals | High `cr` | 45 | 84.44% | 88.98% |
| Goals | High opponent blocks | 45 | 86.67% | 88.32% |
| Assists | All (4 dates) | 64 | 85.94% | 91.43% |
| Assists | Low / middle / high `cr` | 26 / 17 / 21 | 84.62% / 88.24% / 85.71% | 90.47% / 92.33% / 91.88% |

Four dates and at most 56 legs per cell. The high-conversion goals cell is 0.8 standard errors under its ask. **No result.**

## 10. Game-total tails

Per-game features built from both teams' counts before the date (each team with at least 10 games): conversion index (mean of the two teams' SOG share of attempts, for and against), block-share index, miss-share index, and expected SOG. Tercile cuts for each game use only earlier games (at least 60). 369 games, Nov 2 to Dec 22. Base rates: Over 7.5 in 25.7%, Over 8.5 in 17.9%, Over 9.5 in 8.4%, Under 4.5 in 19.5%, Under 3.5 in 12.5%.

| Feature | Tercile | Games | Mean total | NO Over 8.5 hit | NO Over 9.5 hit | NO Under 4.5 hit | NO Under 3.5 hit |
|---|---|---|---|---|---|---|---|
| Conversion index | low | 83 | 6.31 | 80.7% | 86.7% | 80.7% | 88.0% |
| Conversion index | middle | 151 | 6.25 | 82.8% | 94.0% | 76.8% | 86.1% |
| Conversion index | high | 135 | 6.44 | 82.2% | 91.9% | 84.4% | 88.9% |
| Block-share index | low | 135 | 6.41 | 83.0% | 93.3% | 82.2% | 88.1% |
| Block-share index | middle | 146 | 6.51 | 78.8% | 89.0% | 83.6% | 89.0% |
| Block-share index | high | 88 | 5.91 | 86.4% | 93.2% | 72.7% | 84.1% |
| Miss-share index | low | 128 | 6.05 | 86.7% | 91.4% | 76.6% | 85.9% |
| Miss-share index | middle | 119 | 6.48 | 79.0% | 92.4% | 79.0% | 86.6% |
| Miss-share index | high | 122 | 6.48 | 80.3% | 91.0% | 86.1% | 90.2% |
| Expected SOG | low | 109 | 6.36 | 86.2% | 92.7% | 81.7% | 89.9% |
| Expected SOG | middle | 131 | 6.18 | 82.4% | 92.4% | 77.1% | 84.0% |
| Expected SOG | high | 129 | 6.47 | 78.3% | 89.9% | 82.9% | 89.1% |
| Goals form (control) | low | 105 | 6.35 | 83.8% | 89.5% | 81.0% | 85.7% |
| Goals form (control) | high | 107 | 6.46 | 79.4% | 94.4% | 85.0% | 92.5% |

- No feature moves NO Over 9.5 monotonically. With 31 ten-goal games, each tercile holds 6 to 16 events.
- The one visible contrast: high block-share games average 5.91 goals against 6.46 elsewhere, and NO Under 4.5 hit 72.7% there against 82.9% (difference about 1.9 standard errors, one of about 70 cells examined, not adjusted for the closing total). Expected attempts was also tested and looks like expected SOG; it is in the result file.
- No closing total is available for most of these games, so nothing here is measured against a line. A low-event matchup is exactly what a closing total already prices.

**Reject for tail-total boosters.** This agrees with CLA-120, where expected-goals and goalie features also failed on the same tails.

## 11. What this means for each priority

| Priority | Finding | Action |
|---|---|---|
| Protected star floors | Conversion does not improve floor selection. High-conversion, high-volume shooters' 1+ SOG floors out-hit production by 2.5 pp (393 legs) | Shadow `HICONV_FLOOR` as a ranking tie-break only. No Kalshi shots market is in our records; if one is used, *PROT stays mandatory on the YES prop |
| Right-tail breakouts | Low-conversion players exceed SOG ceilings 1.5 pp more often than production claims; the lowest bin 2.5 pp | Shadow `LOWCONV_CEILING` |
| Independent tail-total and spread boosters | No effect of team conversion, block or miss share on total tails | None |
| Dabble 16-leg accuracy | 82 priced SOG legs, no support. The 50/50 blend improves the whole SOG distribution (−46.4 ± 9.3), which is the relevant range for Dabble main lines | Keep the CLA-068 blend in shadow; score it against Dabble prices. Slips stay at exactly 16 legs |
| Combo multiplier efficiency | Blends choose a slightly looser ceiling rung (4.23 against 4.17) for the same claimed probability, so they trade a little multiplier for calibration | None until a priced venue exists |
| Pre-bet and post-mortem audit | `cr` below 0.986 on a SOG ceiling is a measurable caution; a SOG ceiling miss by a low-conversion player is expected more often than the model says | Add both flags to the shadow audit output (§12.4) |

Size of the ceiling effect in dollars, at production's claimed probability as the fair price: a flagged ceiling (93.12% true against 94.65% claimed) loses $1.62 per $100 staked, and a lowest-bin ceiling (91.33% against 93.84%) loses $2.67 per $100. Unflagged ceilings are at break-even or slightly better (+0.20 and +0.30 pp).

Standing rules are unchanged by anything here. When a flagged ceiling is skipped, or its safer rung is at the exposure cap, the replacement is a different player, never a tighter rung on the same player. Every Kalshi parlay keeps Protected Picks enabled.

## 12. Implementable specification (shadow only)

### 12.1 Features and thresholds

| Item | Value | Source |
|---|---|---|
| Inputs | NHL play-by-play for all games dated strictly before the slate; 2025-26 MoneyPuck skater totals | §2 |
| Attempt prior | 8 games | Chosen in 4 of 4 folds |
| SOG prior | 15 games | Chosen in 4 of 4 folds |
| Blocked / missed share prior (model) | 400 / 800 attempts | Chosen in 3 of 4 folds |
| Blocked / missed share prior (flag ratio `cr`) | 150 / 300 attempts | Fixed before testing |
| Opponent block prior and elasticity | 600 attempts; 1.0 | Elasticity chosen in 4 of 4 folds |
| Count distribution | Negative binomial, size 15 | CLA-068 |
| `LOWCONV_CEILING` | `cr < 0.986` on any SOG NO-ceiling leg at production probability ≥ 0.90 | §8.1 |
| `HICONV_FLOOR` | `cr > 1.030` and rolling mean ≥ 2.4 on a 1+ SOG YES floor at production probability ≥ 0.90 | §8.1, §8.3 |
| Blend | `0.5 × production pmf + 0.5 × NB(λ_DEC, 15)` | §7.1 |
| One-sided mean correction (hypothesis) | If `cr < 0.986`: production mean × `cr^(−0.60)`; otherwise unchanged | §8.4, not validated |

### 12.2 Pseudocode

```
for each slate date D:
    games  = play-by-play games with date < D            # same-day games excluded
    state  = cumulative per-player (n, S, M, B), per-team (attempts faced, blocks made), league blocked share
    for each skater on the slate with a production SOG pmf:
        A      = S + M + B
        att    = (8*a0 + A) / (8 + n)
        blk    = (400*b0 + B) / (400 + A);  mis = (800*m0 + M) / (800 + A)
        rb     = ((opp_blocks + 600*b_lg) / (opp_attempts_faced + 600)) / b_lg
        lam    = att * (1 - blk*rb - mis)
        cr     = (1 - (150*b0 + B)/(150 + A) - (300*m0 + M)/(300 + A)) / (1 - pos_blk - pos_mis)
        blend  = 0.5*pmf_prod + 0.5*NB(lam, 15)
        floor  = highest k with P_prod(SOG >= k) >= 0.90
        ceil   = lowest  k with P_prod(SOG <  k) >= 0.90
        flags  = [LOWCONV_CEILING if cr < 0.986] + [HICONV_FLOOR if cr > 1.030 and lam_base >= 2.4]
        write shadow row (never read by the builder, gate or placer)
after grading: fill outcome_sog; score flags and blend per §12.5
```

### 12.3 Prototype

`research/claude_architect/reports/CLA-149_scripts/cla149_nhl_shot_conversion_shadow.py` implements the extraction, the as-of state, the features, the blend, the tilt, the flags and a `--selftest` (which checks that a same-day game cannot enter the as-of state). **It has not been executed**: Python is refused in this runner. The field names it reads from the production prediction file are marked in the code as needing a check before first use.

### 12.4 Shadow output schema

One JSON line per skater per slate.

| Field | Type | Meaning |
|---|---|---|
| `slate_date`, `game_id`, `player_id`, `pos` | string, int, int, `F`/`D` | Keys |
| `features_asof` | date | Last game date used; must be before `slate_date` |
| `n_games`, `attempts_asof` | int | Sample behind the features |
| `att_rate`, `blk_share`, `mis_share` | float | Shrunk attempt rate and shares |
| `cr`, `rb` | float | Conversion ratio and opponent block index |
| `lam_base`, `lam_dec`, `prod_mean` | float | Rolling, decomposition and production means |
| `pmf_prod`, `pmf_blend`, `pmf_tilt` | float array | Production, blend and conversion-tilted pmfs |
| `yes_floor_prod`, `no_ceiling_prod`, `yes_floor_blend`, `no_ceiling_blend` | `{rung, p}` or null | Tightest 90% legs |
| `flags` | string array | `LOWCONV_CEILING`, `HICONV_FLOOR` |
| `model_version`, `shadow_only` | string, true | `cla149_v0` |
| `outcome_sog` | int or null | Filled by the grader |

### 12.5 Promotion criteria

Nothing is promoted now. Each item below needs forward data dated after 2026-12-22, scored with date-clustered errors.

| Item | Promote to | Required |
|---|---|---|
| `LOWCONV_CEILING` | Pre-bet audit caution on SOG ceilings (move to the safer rung; if that rung is at its exposure cap, switch player) | At least 3,000 flagged production 90%+ ceiling legs over at least 25 slates; gap ≤ −1.0 pp with z ≤ −2; negative in at least 3 of 4 consecutive blocks; unflagged ceilings not worse than −0.5 pp. If a priced SOG market exists by then: flagged legs must also hit under the executable ask on quotes less than 5c wide |
| `HICONV_FLOOR` | Ranking tie-break among 1+ SOG floors (never relaxes a gate, never replaces *PROT) | At least 400 flagged floors over at least 25 slates; gap ≥ +1.5 pp with z ≥ 2; positive in at least 3 of 4 blocks; low-`cr` floors not better than flagged floors |
| One-sided mean correction | Input to the SOG model | Forward log-loss gain against production with z ≤ −2 over at least 25 slates, and low-`cr` ceiling gap inside ±0.7 pp after correction |
| 50/50 blend | SOG pmf for Dabble main lines | CLA-068 §12 gates, plus: at least 300 priced Dabble SOG legs with blend Brier below the Dabble no-vig price by 0.002 or more (paired z ≤ −2), and better than a blend with the plain rolling rate |
| Player conversion as a mean feature; opponent-block flag; tail-total features; Kalshi points, goals and assists flags | — | Rejected. Re-open only with earlier seasons of play-by-play or a priced SOG market |

Kill rule for either flag in shadow: after 3,000 ceiling legs (400 floors), drop the flag if its gap has the wrong sign or |z| is below 1.

## 13. Limitations

- **Model-relative, not price-relative.** Every 90%+ SOG result compares outcomes with a model's own probability. Repo-wide evidence (CLA-088, CLA-103) is that market prices are better calibrated than our models, so a flag that corrects production may already be in a price.
- **One season, 43 to 50 dates.** The two flags are consistent across four folds, but the folds are consecutive months of one season with the same players.
- **Cuts from fold 1.** The tercile cuts were set on fold-1 rows; fold 1 is therefore in-sample for the flag tables. Folds 2–4 are reported separately.
- **Multiplicity.** Roughly 12 flag cells against production, 12 against the baseline, and about 60 tail-total cells were examined. Only the low-conversion ceiling result is comfortably clear of that.
- **Production coverage.** Production pmfs exist for 43 of 50 test dates and only 7 slates of fold 4.
- **Grid edge.** The attempt prior was chosen at the smallest grid value in every fold.
- **Not computed.** No standard error for the dispersion log-loss gain in §8.3; no block table for the ask ≥ 0.90 rows in §9.2; no line-adjusted tail test.
- **Tooling.** All numbers come from inline `jq`. The extracts, the result files and the formulas are in `research/claude_architect/reports/CLA-149_scripts/` (see its `README.md`); the long one-line programs themselves are summarised there, not all reproduced verbatim.
