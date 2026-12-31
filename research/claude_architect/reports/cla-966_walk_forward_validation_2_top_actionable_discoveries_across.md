# CLA-966 — Walk-forward validation, pass 4: "2. Top actionable discoveries across the harvest"

Written 2026-12-30 (from 07:29 AM PT) by Claude Architect, Worker 8. Reference input: `research/discovery/reddit_alpha/catalog.md:56-96` (section 2 of the Reddit alpha catalog, a 35-row index of threads).

Research and shadow specification only. I placed no bets, created or accepted no RFQs, edited no production code, restarted nothing and ran no git command. No SQLite database, `-wal`/`-shm` file or parquet file was opened. No result for a game dated Dec 27, 2026 or later was read. $0 at risk.

Every number marked [M] was measured in this session with inline `jq` programs (Python needs approval in this runner). [V] means read from an earlier report or its memory note and not re-derived. The Python file in the scripts folder is an unexecuted port.

## 1. Verdict

**Reject. Nothing is promoted. One new shadow lead (S966-1) is registered with a sealed forward test.**

Earlier passes on this topic (CLA-200, 290, 388, 479, 571, 664) scored all 35 catalog rows and found no row that improves leg hit rate or calibration against the Kalshi mid. Nine rows were left open for lack of data. This pass uses two panels that did not exist then and closes three of those rows, extends two, and tests the catalog's "market baseline plus residual model" pattern at the entity level for the first time.

| # | New in this pass | Result | Status |
|---|---|---|---|
| 1 | Rows 18, 19 (pitcher suppression ranking, player form rating) on 25,995 MLB strikeout rungs, 4,075 starts, 184 dates | A pitcher's record against his own ladder does not carry. Lag-1 correlation of start residuals 0.010. Spread of pitcher means 0.0625 against 0.0663 expected from noise alone. None of 25 rating, form and dispersion walk-forward arms beats a recalibrated mid (best −0.1 ×10⁻⁵, z −0.01) | OPEN → **REJECT** |
| 2 | Row 22 (pitcher fatigue index) as pre-start workload proxies | Previous pitch count, three-start pitch load, pitch-count spike, days of rest: 0 of 20 arms beat a recalibrated mid; five are worse at z above 2 | OPEN → **REJECT** |
| 3 | Row 4 (bet only the top-3 consensus; hindsight selection) at the entity level | The three best-rated pitchers on each slate ran −2.26 pp against the mid on 85c+ floors (SE 1.76); the three worst ran +0.31 | KEEP as audit rule, extended |
| 4 | Row 5's method (market baseline + residual) as a team rating on 59,423 Kalshi period-market legs, 49 dates | Totals: sign differs between the two tails, no lead. NHL: null. **NBA period spread and winner markets: a team's record against its own same-period ladder carries** (S966-1 below) | **SHADOW**, sealed test |
| 5 | Favourite status on NBA late-period spreads (found while red-teaming item 4) | Pre-game favourites' 4Q and 2H "wins the period by more than X" legs hit 23.7% against a 31.5% mid (−7.78 pp, SE 3.13, 1,956 legs) | Explains the earlier 4Q lead S939-1; shadow |

**S966-1 in one paragraph.** For each NBA team and period type (1Q, 2Q, 3Q, 4Q, 1H, 2H), take the mean of (result − mid) over the team's earlier games on its spread and winner rungs, shrunk with a five-game prior. The feature is the team's value minus its opponent's. On NO-side tail legs (YES mid 15c or less), legs where the named team's lean is high hit less often than the mid says, and legs where it is low hit more often:

| As-of flag (tercile cuts from training folds) | Legs | NO hit | NO mid | Gap (SE) |
|---|---:|---:|---:|---:|
| HI lean: skip | 1,886 | 88.1% | 90.9% | −2.83 (1.52) |
| Middle | 1,850 | 90.2% | 90.9% | −0.73 (1.03) |
| LO lean: prefer | 1,893 | 92.7% | 90.8% | +1.88 (1.14) |

The HI-minus-LO difference with fixed cuts is 4.58 pp (date-clustered SE 1.85, z 2.47). It is positive after removing any one of the 30 teams (range 3.74 to 5.17), positive in all six favourite-by-period strata, monotone across quintiles, and mostly specific to the same period type (a lean built from the team's other periods gives a tercile difference of 0.9 pp against 4.4). The walk-forward offset model improves Brier against the mid by 0.00070 (z −1.71).

**Why it is not promoted.** The z is about 2.5 after about 520 cells and 86 walk-forward arms in this session; the Bonferroni bar for 86 arms is |z| 3.4 and the standing rule is a forward t of 3.0. The first weekly fold has the wrong sign. The panel is 49 dates of quotes taken two hours before the start. Period legs are not on live tickets. The forward test needs about 65 game dates (section 7.4).

**Standing rules are unchanged.** The tight mid is the leg probability. `*PROT` stays mandatory on every YES player prop and Protected Picks stays on. Dabble slips stay at exactly 16 legs. When a safer ceiling rung is capped, switch players. No stake, live rule or live market changes; everything here is $0 shadow.

## 2. Scope, data and method

**Panels.**

| Panel | Rows | Dates | Source | New to this topic |
|---|---:|---|---|---|
| MLB strikeout rungs, tight two-sided quotes | 25,995 (4,075 starts, 252 pitchers) | Mar 25–Sep 27, 2026 (184 dates) | `CLA-934_scripts/p934_legs.jsonl` | Yes |
| Kalshi period markets, tight two-sided quotes, with team lean | 59,423 (52,043 with 3+ prior games per team) | Nov 6–Dec 26, 2026 (49 dates) | `CLA-939_scripts/per939_raw.jsonl` | Yes |
| NBA and NHL period spread and winner legs with three lean variants | 24,719 NBA legs with 3+ prior game dates | same | built here, `f966_s2.jsonl`, `f966_s3.jsonl` | Yes |
| Sealed forward period legs, prices only | 1,103 NBA side legs | Dec 27–29, 2026 | `CLA-957_scripts/shadow_fwd_dec27_29.jsonl` | Flags only, no results |

**Definitions.** "Tight" means bid above 0.1c, ask below 99.9c and a width under 5.01c. "Mid" is (bid + ask) / 2 of the YES side. "Gap" is hit rate minus mid in percentage points (pp). A floor is a YES leg at a mid of 85c+ or 90c+ (F85, F90). A ceiling or tail is a leg whose NO side is favoured: YES mid at or below 15c or 10c (C85, C90). Period markets: `S` = spread and winner markets ("team wins the period by more than X", "team wins the period"); `T` = period totals.

**Leak controls.** Every feature uses only dates strictly before the date it predicts. Both source panels filtered on the game date before results were joined (their builders' READMEs). MLB walk-forward folds are calendar months (test May to September, train on all earlier months). Period folds are four weekly blocks from Nov 27, each trained on all earlier dates. Period quotes are hourly candle closes at or before start minus 2 hours [V, CLA-939], so every price is pre-game.

**Statistics.** Standard errors are clustered by date. "Brier difference" is the paired difference against the raw mid in units of 10⁻⁵; negative is better than the mid. The walk-forward model is `p = sigmoid(logit(mid) + a + b·z)`, `z` the feature standardised on the training fold, fitted by seven Newton steps with a ridge of 1 on `b`. "vs recal" compares with the same model without the feature, so it isolates the feature from any intercept drift.

**Not testable here.** No new unsealed graded Dabble legs exist [V, CLA-939, CLA-957], so Dabble 16-leg accuracy is not re-measured. NFL, NCAAF, NCAAB and MLB have no period markets on disk. RFQ combo prices for period legs were not observed (research workers may not send RFQs). Pitch-level MLB inputs were archived on Dec 30 [V, CLA-935], so rows 2, 20, 21 and 25 stay open.

## 3. Scorecard changes since CLA-200

Rows not listed keep their CLA-200 verdict.

| # | Catalog row | CLA-200 | Now | Evidence |
|---|---|---|---|---|
| 1 | MLB umpire skill | SHADOW | REJECT | [V] CLA-936: ninth null; in-season index inside its variance bound |
| 3 | NBA crew chief O/U | REJECT | REJECT, closed | [V] CLA-914 |
| 4 | Top-3 consensus, hindsight selection | KEEP (audit) | KEEP, extended | [M] §4.5 entity picking; [V] CLA-961 cell shifts lose in 25 of 28 arms |
| 5 | Market baseline + residual model (method) | KEEP | KEEP; one SHADOW lead | [M] §4 null on pitchers; §5 S966-1 on NBA period sides |
| 8 | Isotonic calibration (method) | method only | REJECT | [V] CLA-952: conformal, Venn-Abers, certificates rejected on four panels |
| 9 | NBA rolling windows | REJECT | REJECT | [V] CLA-956: rate half-life about 20 games on two seasons, no leg gain against the mid |
| 15 | Kalshi longshots | KEEP (pricing fact) | KEEP | [V] CLA-961: taker return negative in all 32 side × band cells on both new panels |
| 16, 33 | Cross-venue fair price, power devig | KEEP mid | KEEP mid | [V] CLA-957: own tight mid beats power and proportional devig on period ladders |
| 18 | MLB pitcher suppression ranking | OPEN | **REJECT** | [M] §4 |
| 19 | MLB player Elo (as a pitcher form rating) | OPEN | **REJECT** for pitcher legs; batter legs untested | [M] §4 |
| 22 | MLB pitcher fatigue index | OPEN | **REJECT** (pre-start workload proxies) | [M] §4; [V] CLA-935 velocity decline, CLA-934 quick hook |
| 29 | How much one game tells us | REJECT | REJECT, quantified | [M] §4.2: one start adds nothing to the mid |
| 2, 20, 21, 25 | MLB pitch-level rows | OPEN | OPEN, inputs archived | — |
| 27, 28 | Player impact models | OPEN | OPEN | The metrics have no leg mapping; §5 tests a team-level analogue only |

## 4. MLB: pitcher form rating, dispersion and workload (rows 18, 19, 22, 29)

### 4.1 Feature definitions

One row per start: `r` = mean of (y − mid) over the start's tight rungs. For each pitcher, from starts on strictly earlier dates (`c` = count):

| Feature | Definition | Catalog row |
|---|---|---|
| `R5` | Σ r ÷ (c + 5): shrunk career-to-date rating against the market | 18, 19 |
| `ew` | Exponential average of r, weight 0.25 on the latest start (an Elo-style update) | 19 |
| `l1`, `l3` | r of the last start; mean r of the last three | 29 |
| `dk3` | Strikeouts per batter over the last three starts minus season to date (c ≥ 6) | 22 |
| `sdr`, `sdk` | SD of earlier r; SD of earlier strikeout counts (c ≥ 5): the "uncertainty" in row 18 | 18 |
| `w3`, `cp` | Pitches over the last three starts; season pitches to date | 22 |
| `dnp` | Last start's pitch count minus the pitcher's earlier mean | 22 |
| `pnp`, `rest` | Previous start's pitch count; days since the last start | 22, 9 |

All tables require c ≥ 3 (20,622 walk-forward test legs).

### 4.2 How much does one start tell us? [M]

| Measure | Value |
|---|---|
| Starts | 4,075 |
| Mean start residual; SD | +0.0001; 0.296 |
| Correlation of r with the previous start's r (3,823 pairs) | +0.010 |
| Correlation with the last-three mean (3,356) | +0.011 |
| Correlation with `R5`; with `ew` (3,356) | −0.005; +0.009 |
| Pitchers with 10+ starts | 166 |
| SD of pitcher mean residuals, observed | 0.0625 |
| SD expected from noise alone | 0.0663 |
| Split-half correlation (odd against even starts) | −0.07 |
| Lowest and highest pitcher mean | −0.201 / +0.139 |

The observed spread of pitcher means is smaller than chance produces. There is no pitcher-level residual for any rating, Elo or suppression index to find once the ladder is known. The extremes (−0.20, +0.14) are what 166 draws of noise give.

### 4.3 Class baselines and bucket tables [M]

Full tight panel, favoured side:

| Class | Legs | Hit | Mid | Ask | Brier (mid) | Brier (ask) |
|---|---:|---:|---:|---:|---:|---:|
| F90 YES floors | 1,543 | 93.00% | 92.12% | 93.28% | 0.06518 | 0.06511 |
| F85 YES floors 85–90c | 1,456 | 87.29% | 87.45% | 88.43% | 0.11076 | 0.11092 |
| C85 NO ceilings 85–90c | 2,026 | 87.22% | 87.60% | 88.42% | 0.11118 | 0.11141 |
| C90 NO ceilings | 4,502 | 92.63% | 93.52% | 94.49% | 0.06784 | 0.06814 |

Floors sit at the mid. NO ceilings at 90c+ sit 0.89 pp under it, which is the S961-1 veto-direction lead already on file [V]. A sibling brief that finished during this session (CLA-964) reads the same asymmetry as the ladder pricing the mean while results follow the median [V]; nothing in this pass depends on that reading.

YES gap against the mid in pp (SE) by feature tercile, legs with c ≥ 3. For C90 a positive number means the NO ceiling missed more often than priced. Tercile cuts are full-sample (the features themselves are as-of).

| Feature | F90 low | F90 mid | F90 high | C90 low | C90 mid | C90 high |
|---|---:|---:|---:|---:|---:|---:|
| `R5` | +1.68 (1.09) | +0.33 (1.25) | −0.43 (1.17) | +0.20 (0.82) | +0.54 (0.77) | +2.35 (0.97) |
| `l3` | +0.96 (1.20) | −0.51 (1.33) | +1.13 (1.12) | +0.45 (0.82) | +2.52 (0.92) | +0.13 (0.83) |
| `dk3` | −0.41 (1.33) | −0.15 (1.34) | +1.84 (1.12) | +1.77 (1.12) | +2.52 (0.90) | −0.90 (0.84) |
| `sdr` | +0.50 (1.30) | +1.00 (1.28) | −0.26 (1.19) | +0.42 (0.85) | +0.77 (0.95) | +1.96 (0.94) |
| `w3` | +1.25 (1.15) | −0.66 (1.31) | +1.00 (1.20) | +0.74 (0.77) | +1.39 (0.80) | +0.96 (0.86) |
| `dnp` | +1.16 (1.20) | +0.35 (1.09) | +0.07 (1.27) | +1.44 (0.85) | +0.10 (0.69) | +1.56 (0.87) |
| `pnp` | +1.46 (1.15) | +0.33 (1.13) | −0.21 (1.23) | +1.10 (0.77) | +0.20 (0.76) | +1.80 (0.97) |
| `rest` | −0.07 (1.21) | +1.15 (1.12) | +0.50 (1.12) | +2.72 (0.96) | −0.10 (0.67) | +0.47 (0.76) |

Class totals (c ≥ 3): F90 1,387 legs, 92.6% against 92.1% (+0.53, SE 0.64); C90 3,856 legs, YES 7.5% against 6.5% (+1.03, SE 0.48). Of the 180 tercile cells computed (5 classes × 12 features × 3), eight exceed |z| 2, which is what chance gives (8.2), and the largest is 2.83. No F90 row is monotone with a z above 2.

### 4.4 Walk-forward against the mid [M]

Brier difference ×10⁻⁵ against the recalibrated mid (z); slopes by fold in brackets where the sign is worth seeing.

| Feature | F90 (1,107) | F85+ (2,150) | C90 (3,482) | C85− (5,182) | All rungs (20,622) |
|---|---:|---:|---:|---:|---:|
| `R5` | +8.6 (1.08) | +3.3 (0.36) | +2.8 (0.38) | +6.9 (1.31) | +1.4 (0.43) |
| `ew` | −0.1 (−0.01) | +1.9 (0.15) | +15.1 (1.82) | +13.7 (2.01) | +3.5 (0.92) |
| `l3` | +2.9 (0.25) | +7.4 (0.86) | +9.2 (0.99) | +13.1 (1.39) | +12.2 (1.37) |
| `dk3` | +17.4 (0.65) | +39.6 (1.96) | +6.7 (0.40) | +21.1 (1.38) | +4.8 (0.76) |
| `sdr` | +10.1 (0.77) | +3.8 (0.58) | +6.1 (1.55) | +13.5 (1.81) | +1.2 (0.29) |
| `w3` | +11.1 (0.88) | +27.7 (2.04) | +36.3 (2.37) | +22.8 (1.25) | +7.5 (1.07) |
| `dnp` | +1.1 (0.16) | +10.2 (1.35) | +125.9 (2.27) | +72.7 (2.14) | +65.5 (2.30) |
| `pnp` | +4.8 (0.44) | +21.7 (1.96) | +6.7 (1.10) | +5.6 (1.16) | +9.4 (1.18) |
| `rest` | +29.1 (1.77) | +15.0 (0.57) | +13.9 (0.71) | +7.7 (0.54) | +9.7 (1.27) |

- 44 of 45 arms are worse than the recalibrated mid; the one exception is −0.1 (z −0.01).
- Against the raw mid, 41 of 45 are worse. The four that are better are all C90 arms, and the gain is the intercept (the recalibrated mid alone is −10.5 there, the S961-1 direction), not the feature.
- Slopes change sign across folds: `R5` on C90 runs −0.128, −0.133, +0.026, +0.111, +0.096; `R5` on F90 runs +0.168, +0.017, −0.010, −0.074.
- Recalibrating the intercept alone is worse than the raw mid on floors (+10.2 on F90, +11.0 on F85+) and on all rungs (+17.3).

### 4.5 Picking the top three (row 4) and pre-set workload groups [M]

On each of 131 dates with eight or more rated starts (c ≥ 8), the three highest and three lowest `R5` pitchers:

| Group | 85c+ floors: legs | Hit | Mid | Gap (SE) | 15c− tails: legs | YES gap (SE) |
|---|---:|---:|---:|---:|---:|---:|
| Top 3 by rating | 389 | 87.9% | 90.2% | −2.26 (1.76) | 695 | +2.53 (1.47) |
| Rest | 1,338 | 89.7% | 89.9% | −0.17 (0.91) | 2,633 | +0.65 (0.72) |
| Bottom 3 | 316 | 89.9% | 89.6% | +0.31 (1.71) | 661 | −1.58 (1.16) |

The best-rated pitchers do worse on floors, not better. On the high-strikeout tail they show a small excess (z 1.7) that the walk-forward slopes in 4.4 do not confirm. Betting "the three best" is a selection on noise.

Pre-set groups (c ≥ 8):

| Group | C90 legs | YES gap (SE) | F90 legs | Gap (SE) |
|---|---:|---:|---:|---:|
| Rest 5 days or fewer | 866 | +2.34 (1.16) | 329 | +0.32 (1.48) |
| Rest 6 days | 1,323 | +0.39 (0.73) | 527 | +0.23 (1.08) |
| Rest 7+ days | 521 | +0.96 (1.26) | 205 | +1.03 (1.55) |
| Previous pitch count under 85 | 670 | +0.38 (1.13) | 238 | +1.19 (1.68) |
| 85–99 | 1,568 | +1.40 (0.78) | 630 | +0.54 (0.95) |
| 100+ | 472 | +1.24 (1.54) | 193 | −0.94 (1.96) |

No workload group moves a floor. The short-rest NO-ceiling cell (+2.34, z 2.0) is one of 12 pre-set cells and its walk-forward arm does not gain (4.4, `rest`), so it is noted and not registered.

**Reading.** For strikeout ladders the market already holds everything a pitcher's own history says. Rows 18, 19 and 22 are closed for pitcher legs. Re-open only if 2027 pitch-level inputs return and a pre-registered feature is available before the first pitch.

## 5. Period markets: a team rating against the market (row 5's method; rows 26–29 by analogy)

### 5.1 Feature definitions

- Game-period residual, side markets: for team t in game g and period type P, `rg` = mean of (y − mid) over t's tight SPREAD and WIN rungs.
- Game-period residual, totals: mean of (y − mid) over the tight TOTAL rungs of g and P, credited to both teams.
- As-of lean: `L(t, P, date)` = Σ rg over strictly earlier dates ÷ (games + 5).
- Side feature `x` = L(own) − L(opponent). Totals feature = L(home) + L(away).
- Variants for the red team: `xa` pools all period types (prior 15 game-periods); `xo` uses only the other period types.
- Rows need three or more earlier game dates for both teams.

### 5.2 Totals and NHL: no lead [M]

YES gap in pp (SE) by lean tercile:

| Cell | Legs | All | Low lean | Middle | High lean |
|---|---:|---:|---:|---:|---:|
| NBA totals, YES floors 90c+ | 1,961 | −0.37 (1.02) | −1.86 (1.74) | −1.07 (1.53) | +1.82 (1.29) |
| NBA totals, YES floors 85–90c | 1,374 | +0.86 (1.16) | −0.77 (2.03) | +0.10 (1.99) | +3.26 (1.77) |
| NBA totals, NO Over tails 90c+ (YES gap) | 2,001 | −0.80 (0.62) | −0.46 (1.23) | −0.09 (1.03) | −1.85 (1.24) |
| NBA totals, NO Over tails 85–90c (YES gap) | 1,449 | −0.44 (1.07) | +0.76 (2.02) | −2.54 (1.59) | +0.47 (1.53) |
| NHL totals, YES floors 90c+ | 389 | −0.97 (1.40) | +0.67 (2.16) | −3.31 (2.80) | −0.27 (2.49) |
| NHL spreads, NO tails 90c+ (YES gap) | 588 | +1.99 (1.34) | +1.05 (1.96) | +3.96 (2.56) | +0.96 (1.95) |

Walk-forward: NBA totals, all rungs, +71.2 against the mid (z 1.18, 15,424 legs); NHL totals +81.4 (z 1.35); NHL sides +18.2 (z 0.98), slopes negative in all four folds. On NBA total floors the slope is positive in every fold (0.11 to 0.16) and the arm is −31.8 against the recalibrated mid (z −1.83), but on the over tail a high lean goes the other way (YES 5.3% against 7.7%). A lean that raises floors and lowers tails is not a mean shift. I treat totals as no lead. NBA period NO-Over tails at 90c+ hit 93.19% against a 92.37% mid on 2,204 legs, in line with the independence result in CLA-939 [V].

### 5.3 NBA spread and winner markets: lead S966-1 [M]

**Tercile and dose-response.** NBA side legs with YES mid ≤ 15c: 7,559 legs, 292 games.

| Lean quintile (lower bound of x) | Legs | YES hit | YES mid | YES gap (SE) |
|---|---:|---:|---:|---:|
| 1 (−0.404) | 1,511 | 7.4% | 9.3% | −1.85 (1.13) |
| 2 (−0.090) | 1,512 | 8.0% | 9.0% | −1.04 (1.12) |
| 3 (−0.027) | 1,512 | 9.5% | 9.1% | +0.41 (1.16) |
| 4 (+0.028) | 1,512 | 9.9% | 9.1% | +0.79 (1.09) |
| 5 (+0.091) | 1,512 | 13.6% | 9.2% | +4.44 (1.74) |

The mid is the same in every quintile, so this is not a price-band effect.

**Walk-forward offset model** (paired Brier ×10⁻⁵ against the raw mid):

| Arm | Test legs | Slope by fold | Brier diff | z |
|---|---:|---|---:|---:|
| Same-period lean `x`, all NBA side rungs | 17,717 | +0.119, +0.061, +0.066, +0.132 | −70.3 | −1.71 |
| `x`, late periods (4Q, 2H) | 5,628 | +0.341, +0.194, +0.212, +0.298 | −272.7 | −1.34 |
| `x`, early periods (1Q, 2Q, 3Q, 1H) | 12,089 | +0.054, +0.021, +0.016, +0.065 | −9.0 | −0.48 |
| `x`, YES mid ≤ 15c (slope only, no intercept) | 5,629 | +0.222, +0.129, +0.152, +0.213 | −33.9 | −1.49 |
| `x`, YES mid ≤ 10c (slope only) | 3,481 | +0.184, +0.110, +0.123, +0.200 | −17.1 | −1.37 |
| All-period lean `xa`, all rungs | 17,717 | +0.003, −0.063, −0.032, +0.026 | +11.0 | 0.65 |
| Other-period lean `xo`, all rungs | 17,717 | −0.034, −0.094, −0.058, −0.017 | +18.9 | 0.80 |
| Other-period lean `xo`, late periods | 5,628 | +0.142, +0.156, +0.155, +0.243 | −6.2 | −0.06 |
| `x`, NHL sides | 2,531 | −0.010, −0.059, −0.016, −0.054 | +17.2 | 0.96 |

The same arm with the first build's row filter (17,682 legs) gives −76.0, z −1.86. The slope is positive in every fold in every NBA arm that uses the same-period lean, and its size (0.06–0.13 per SD on all rungs, 0.19–0.34 in late periods) is stable. No arm reaches z −2.

**As-of flag replay.** HI and LO are the upper and lower thirds of x, with cuts taken from each fold's training dates only. YES mid ≤ 15c:

| Flag | Legs | YES hit | YES mid | YES gap (SE) |
|---|---:|---:|---:|---:|
| HI | 1,886 | 11.9% | 9.1% | +2.83 (1.52) |
| Middle | 1,850 | 9.8% | 9.1% | +0.73 (1.03) |
| LO | 1,893 | 7.3% | 9.2% | −1.88 (1.14) |

HI minus LO by weekly fold: −1.57, +4.31, +9.72, +3.56. At YES mid ≤ 10c: HI +2.62 (1.49) on 1,167 legs, LO −1.20 (1.06) on 1,178; by fold −2.54, +2.90, +8.92, +2.57. Late periods: HI +3.28 (1.94), LO −3.22 (1.94). Early periods: HI +2.58 (1.79), LO −1.07 (1.14).

**HI minus LO with a proper clustered error** (fixed cuts x > +0.05 and x < −0.045; the difference is computed per date so mirrored legs in one game are handled):

| Scope | HI legs | LO legs | Difference (SE) | z |
|---|---:|---:|---:|---:|
| YES mid ≤ 15c | 2,459 | 2,548 | +4.58 (1.85) | 2.47 |
| YES mid ≤ 10c | 1,518 | 1,553 | +4.04 (1.79) | 2.25 |
| All rungs | 8,303 | 8,249 | +6.07 (2.23) | 2.72 |
| All rungs, late periods | 2,510 | 2,666 | +13.64 (4.38) | 3.11 |
| All rungs, early periods | 5,793 | 5,583 | +2.59 (2.23) | 1.16 |
| YES mid ≤ 15c, late | 793 | 843 | +6.09 (2.74) | 2.22 |
| YES mid ≤ 15c, early | 1,666 | 1,705 | +3.83 (2.08) | 1.84 |

**By period type** (terciles within each period type, YES mid ≤ 15c; low lean / high lean YES gap): 1Q −1.51 / +3.05; 2Q −3.62 / +2.32; 3Q −0.50 / −1.34; 4Q −5.21 / +2.11; 1H −0.65 / +4.27; 2H −1.55 / +2.30. Five of six have the expected order; the third quarter does not. On all rungs the fourth quarter is the largest: −10.73 (3.09) against +6.37 (2.82).

### 5.4 Red-team checks (Maya) [M]

| Attack | Test | Result |
|---|---|---|
| One or two teams drive it | Drop every leg involving one team, 30 times (tercile version, full value 4.36) | HI − LO stays between +3.74 (without MIA) and +5.17 (without DET); positive 30 of 30 |
| It is generic team strength the market is slow on | Lean from the team's other period types (`xo`) | HI +0.88, LO −0.05: a 0.9 pp difference against 4.4 for the same-period lean. All-period `xa`: HI +1.56, LO −0.63. In late periods the other-period slope has the same sign (0.14–0.24) but adds no accuracy (Brier −6.2, z −0.06); in early periods it is negative. The carry is mostly specific to the period type |
| Shared team codes across sports | Found by the packaging check: eight codes (BOS, CHI, DAL, DET, MIN, PHI, TOR, UTA) exist in both NBA and NHL, and the first build pooled them in `xa`, `xo` and the prior-game count | Panel rebuilt keyed by sport and team; every number in this report is from the corrected build. The same-period `x` was never pooled (period types differ by sport); 239 early rows left the three-game filter |
| It is favourite status in disguise | Mean pre-game period WIN mid by flag | HI 0.500, middle 0.491, LO 0.477: the flag is not a favourite proxy |
| Same, within strata | HI against LO inside favourite / even / underdog × early / late | HI above LO in 6 of 6 strata on tail legs and 6 of 6 on all rungs |
| Price-band artefact | Mean mid by quintile | 9.0–9.3% in all five |
| Look-ahead in cuts | Cuts from training folds only | +2.77 / −1.88, the same picture as fixed cuts |
| Mirrored legs inflate n | Both teams' legs in a game are near mirror images | The difference is computed per date and clustered by date, so a game's two sides sit in one cluster: +4.58 (SE 1.85) |
| Multiple testing | Count | About 520 cells and 86 walk-forward arms this session. Best walk-forward z −1.86; best cell z 3.11 (a post hoc subset). Bonferroni bar for 86 arms: 3.4 |
| Stability | Folds | First fold has the wrong sign (−1.57); in the first build the last fold's HI gap alone was near zero (−0.47) while its LO gap was −4.2 |
| Second sport | NHL | Opposite sign, null |
| Price realism | Quote time | Hourly candle two hours before the start, not a ticket-time price; no RFQ price for a period combo is known |

Favourite strata, tail legs (YES gap, HI lean against LO lean): early underdog +6.14 (3.06) / +0.70 (1.70); early even +0.28 / −1.97; early favourite +3.26 (2.75) / −3.78 (2.89); late underdog +3.53 (2.34) / −4.33 (2.25); late even +2.82 / +0.44; late favourite +2.31 (5.09) / −6.47 (2.79). The period WIN market is three-way (a tie is possible), so the 0.55 / 0.45 bands are not symmetric; they are used only as strata.

### 5.5 Side finding: favourites in late periods [M]

YES gap on all NBA side rungs by the team's pre-game status (mean period WIN mid above 0.55 = favourite, below 0.45 = underdog):

| Period group | Favourite | Even | Underdog |
|---|---:|---:|---:|
| Early (1Q, 2Q, 3Q, 1H) | −1.84 (1.74), 5,016 legs | −0.93 (1.06), 6,427 | +2.40 (1.52), 6,159 |
| Late (4Q, 2H) | **−7.78 (3.13), 1,956** | +0.26 (1.89), 2,673 | +1.08 (1.71), 2,488 |

A pre-game favourite's "wins the fourth quarter or second half by more than X" legs hit 23.7% against a 31.5% mid. On tail legs (YES mid ≤ 15c, 539 legs) the NO side hits 94.1% against 90.8%. This is the mechanism behind S939-1 (NBA fourth-quarter spread NO, +2.91 pp) [V]: the excess sits on favourites, which is what bench minutes in decided games would produce. z is 2.5 on one of six cells, so it is logged as a refinement of S939-1 and not as a new rule.

### 5.6 Ticket replay: multiplier efficiency and the 16-leg question [M]

One NO leg per game, NO mid 90–97c, highest mid first, up to eight per slate, 43 slates. Cuts are the fixed ones, so this is in-sample for the flag.

| Selection | Legs | NO hit | NO mid | NO ask | Slates with every leg hitting | Expected from mids | Expected from asks |
|---|---:|---:|---:|---:|---:|---:|---:|
| A. No flag | 247 | 92.31% | 96.20% | 97.74% | 29 | 34.6 | 37.8 |
| B. Skip HI | 247 | 93.93% | 95.95% | 97.44% | 31 | 34.1 | 37.1 |
| C. LO only | 241 | 95.85% | 95.32% | 96.85% | 33 | 33.1 | 36.1 |
| D. HI only | 237 | 91.14% | 95.20% | 96.73% | 26 | 33.0 | 35.9 |

- Ranking period spread NO legs by mid picks the worst-calibrated ones: selection A runs 3.9 pp under its mid. The mean YES quote on these legs is about 2.3c bid and 5.4c ask, so the mid rests on a bid near the price floor. CLA-939 saw the same on its top-16 set (−2.31 pp) [V]. **Audit rule:** do not rank period legs by mid above 95c; a 96c period mid is not a 96% leg.
- LO-only tickets hit at their mid (95.9% against 95.3%) and won 33 of 43 slates against 26 for HI-only. The per-leg difference C − D is 4.7 pp (unclustered SE about 2.3).
- Even selection C is 1.0 pp under its ask, so a ticket built at the product of asks is still over-priced by about 6% at six legs. The flag improves accuracy; it does not create a positive-EV taker ticket.
- Dabble: period markets are not Dabble legs and no new graded Dabble legs are on disk, so 16-leg accuracy is unchanged from CLA-664 (ranking by clean last mid) [V].

## 6. What this means for each leg type

| Leg type | Sample this pass | Hit vs mid | Did any feature help out of sample? |
|---|---|---|---|
| 90%+ YES floors (MLB strikeout floors as the pitcher analogue of protected star floors) | 1,543 | 93.00% vs 92.12% | No (0 of 9 arms). Floors are calibrated to the mid; rating, form, dispersion and workload add nothing |
| Protected (`*PROT`) player floors | none new | — | Not touched by any feature here. Standing rule holds: `*PROT` YES needs 96c+ [V] |
| NO ceilings 90c+ (MLB strikeout) | 4,502 | 92.63% vs 93.52% | No. The 0.9 pp shortfall is a class-level haircut (S961-1), not a feature |
| Right-tail breakouts (YES ≤ 10c strikeout rungs) | 4,502 | 7.37% vs 6.48% | No. Top-rated pitchers +2.5 pp in sample, slopes flip sign across folds |
| Tail-total boosters (NBA period NO Over 90c+) | 2,204 | 93.19% vs 92.37% | No. Team lean is sign-inconsistent on totals |
| Tail-spread boosters (NBA period spread NO 90c+) | 5,103 | 92.00% vs 93.03% | **Lead S966-1**: LO-lean legs 94.1% vs 92.9%; HI-lean legs 90.4% vs 93.0% (as-of flags) |
| Dabble 16 | none new | — | Not measurable; no change |
| Combo multiplier efficiency | 43 slates | product of asks over-claims all-hit slates by 9–38% | Flag moves realized all-hit slates from 26 (HI) to 33 (LO) of 43; asks still over-claim |
| Pre-bet and post-mortem audit | — | — | Three rules in 7.1 |

## 7. Implementable output

### 7.1 Rules and thresholds

Audit rules (shadow lint output only; no live price, stake or ticket effect):

1. **Entity-record lint.** Any justification of a leg by a player's, pitcher's or team's past record against the line is flagged `ENTITY_RECORD_UNSUPPORTED` unless it cites a walk-forward arm. Basis: 4.2, 4.4, 4.5.
2. **Top-of-board lint for period legs.** A period spread NO leg with a NO mid above 95c is flagged `PERIOD_TOP_MID_OVERSTATED`, and the shadow record carries 0.93 beside the mid as the conservative probability until a forward sample says otherwise. Basis: 5.6 selection A (92.3% realized at a 96.2% mid).
3. **Selection audit stays mandatory** (CLA-200 §6.2) and now covers entity picks as well as cells.

Shadow lead S966-1 (NBA period spread and winner markets only):

| Item | Value |
|---|---|
| Residual | `rg(t, P, g)` = mean (y − mid) over team t's tight SPREAD and WIN rungs for period type P in game g |
| Lean | `L(t, P)` = Σ rg over strictly earlier dates ÷ (games + 5) |
| Feature | `x` = L(named team) − L(opponent); needs 3+ earlier game dates for both |
| Flags | HI if x > +0.05; LO if x < −0.045; otherwise MD |
| Shadow action on legs with YES mid ≤ 0.15 | HI: `SHADOW_VETO_NO`. LO: `SHADOW_PREFER_NO`. MD: none |
| Frozen offset model (all NBA side rungs, fitted through Dec 26) | `p = sigmoid(logit(mid) − 0.0335 + 0.1608 · (x − 0.0023) / 0.10965)` |
| Frozen table | `CLA-966_scripts/frozen_team_lean_dec26.jsonl` (180 NBA side rows: 30 teams × 6 period types) |
| Live effect | None |

### 7.2 Pseudocode

```python
# Research prototype. Unexecuted port: CLA-966_scripts/cla966_period_lean_shadow.py
def tight(q):                 # q: one period-market quote
    return q.bid > 0.001 and q.ask < 0.999 and (q.ask - q.bid) < 0.0501

def game_residuals(graded):   # graded: side-market rows before the as-of date
    out = {}                  # (team, period_type, date) -> mean(y - mid)
    for (team, per, date), rows in group(graded, key=("team", "per", "date")):
        out[(team, per, date)] = mean(r.y - r.mid for r in rows if tight(r))
    return out

def lean(res, team, per, asof):
    prior = [v for (t, p, d), v in res.items() if t == team and p == per and d < asof]
    return sum(prior) / (len(prior) + 5), len(prior)

def tag(leg, res):            # leg: an NBA period SPREAD or WIN market, not TIE
    own, n1 = lean(res, leg.team, leg.per, leg.date)
    opp, n2 = lean(res, leg.opp, leg.per, leg.date)
    if min(n1, n2) < 3:
        return {"flag": "NA", "action": "NONE"}
    x = own - opp
    flag = "HI" if x > 0.05 else "LO" if x < -0.045 else "MD"
    action = "NONE"
    if leg.yes_mid <= 0.15:
        action = {"HI": "SHADOW_VETO_NO", "LO": "SHADOW_PREFER_NO"}.get(flag, "NONE")
    return {"x": round(x, 5), "flag": flag, "action": action, "live_effect": "none"}
```

### 7.3 Shadow-output schema `cla966.period_team_lean.v1`

One JSON line per leg. The Dec 27–29 file is already written from prices only (`sealed_fwd_flags_dec27_29.jsonl`, 1,103 rows, every `result` null).

| Field | Type | Meaning |
|---|---|---|
| `schema`, `asof` | string | Schema name; date of the lean table used |
| `ticker`, `slate`, `per`, `mt` | string | Market, game date, period type, SPREAD or WIN |
| `team`, `opp` | string | Named team and opponent |
| `side`, `p_leg`, `yes_mid` | string, number | High side of the quote, its mid, and the YES mid |
| `x`, `g` | number | Lean difference; smaller of the two teams' prior game counts |
| `flag` | HI / MD / LO | Section 7.1 cuts |
| `late` | boolean | Period type is 4Q or 2H |
| `action` | string | `shadow_only` in the forward file; the tagger emits the 7.1 actions |
| `result` | null until unsealed | Filled only by a brief authorised to open Dec 27+ results |

### 7.4 Promotion criteria and sealed tests

Outcome-free counts for Dec 27–29: 1,103 NBA side legs flagged with the frozen Dec 26 table (HI 337, MD 430, LO 336); on YES mid ≤ 15c: HI 256, MD 336, LO 256; late periods 95 / 123 / 94.

| Test | Population | Statistic and in-sample value | Pass | Kill |
|---|---|---|---|---|
| RT-966-1 (primary) | NBA period SPREAD and WIN legs, tight, YES mid ≤ 0.15, dated Dec 27, 2026 onward; lean table refreshed daily from strictly earlier dates | HI − LO YES gap, date-clustered; +4.58 pp (SE 1.85) | z ≥ 3.0 at a single look after 65 new game dates, difference ≥ +2.0 pp, positive in at least 60% of weekly blocks | Difference ≤ 0 at the one futility look after 30 dates |
| RT-966-2 | All tight NBA side rungs, same dates | Paired Brier of the frozen offset model against the mid; −70.3 ×10⁻⁵ (z −1.71) | z ≤ −3.0 at the 65-date look | Brier difference ≥ 0 at 30 dates |
| RT-966-3 | Pre-game favourites (mean period WIN mid > 0.55), 4Q and 2H side rungs | YES gap against the mid; −7.78 pp (SE 3.13) | z ≤ −3.0 at the 65-date look | Gap ≥ 0 at 30 dates |
| RT-966-4 (null registered) | MLB strikeout rungs, 2027 season, `R5` | Walk-forward Brier against the recalibrated mid; +1.4 (z 0.43) | Family stays closed unless z ≤ −3.0 on 2027 | — |

Why 65 dates: the per-date SD of the HI − LO difference is about 12 pp (1.85 × √43), so a true 4.5 pp difference reaches z 3.0 at about 65 dates, and has about a 2% chance of being at or below zero at 30. If the true effect is half the in-sample value, the test fails, which is the intended outcome for an effect that small.

Promotion also needs, per the standing orders: paper-testing on single contracts first, every version counted in the ledger below, one untouched holdout, Maya's sign-off, and Blaine's explicit yes. Until then no live ticket, pool or model changes.

### 7.5 Multiple-testing ledger

| Family | Looks | At or past the bar |
|---|---:|---:|
| MLB walk-forward arms (5 classes × 9 features) | 45 | 0 |
| MLB tercile cells (5 × 12 × 3) | 180 | 0 |
| MLB persistence statistics | 6 | 0 |
| MLB top-3 and pre-set workload cells | 21 | 0 |
| Period lean walk-forward arms, first build | 14 | 0 |
| Period tercile, by-period and flag cells, first build | 138 | 0 |
| Side-market variants walk-forward (x, xa, xo) | 27 | 0 |
| Dose-response, leave-one-team-out, flag replay | 45 | 0 |
| Favourite control cells and clustered differences | 37 | 0 (one post hoc cell at z 3.11) |
| Ticket replay selections | 4 | 0 |
| **Total** | **about 520** | **0 promoted; 1 shadow lead** |

Machine-readable copy: `CLA-966_scripts/multiple_testing_ledger.jsonl`.

## 8. Limits

- **One sport, one product, 49 dates.** S966-1 exists only on NBA period spread and winner markets from Nov 6 to Dec 26. NHL shows the opposite sign.
- **Post hoc.** The lean was the fourth entity feature family tried in this session and the late-period split was chosen after seeing the by-period table.
- **Quote time.** Prices are two hours before the start. Whether the gap survives to ticket time is unknown; CLA-953 found asks on some NO classes fall toward the start [V].
- **No combo price.** The ticket replay uses single-leg asks. What an RFQ maker pays for period legs in a combo was not observed.
- **Fixed cuts.** The clustered differences in 5.3 and the ticket replay use cuts taken from full-sample terciles; the as-of flag replay and the walk-forward model do not.
- **MLB scope.** The pitcher tests cover strikeout ladders only. Outs, hits-allowed and batter legs were not on the panel.
- **Tooling.** All measurements are single-line `jq` programs; the Python port is unexecuted. Programs and golden checks: `CLA-966_scripts/README.md`.

## 9. Files

`research/claude_architect/reports/CLA-966_scripts/`: `f966_mlb.jsonl` (MLB legs with as-of pitcher features), `f966_per.jsonl`, `f966_s2.jsonl`, `f966_s3.jsonl` (period legs with lean variants and favourite status), `wf966_mlb.jsonl`, `wf966_per.jsonl`, `wf966_s2.jsonl` (walk-forward arms), `res_*.json(l)` (bucket tables), `frozen_team_lean_dec26.jsonl`, `frozen_coef_dec26.jsonl`, `sealed_fwd_flags_dec27_29.jsonl`, `sealed_forecast_rt966.json`, `multiple_testing_ledger.jsonl`, `cla966_period_lean_shadow.py` (unexecuted), `README.md`.
