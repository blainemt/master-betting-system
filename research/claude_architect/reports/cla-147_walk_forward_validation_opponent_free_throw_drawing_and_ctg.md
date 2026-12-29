# CLA-147 — Walk-Forward Validation: Opponent Free-Throw Drawing and CTG Usage

**Catalog row:** NBA-10 in `research/discovery/niche_micro_stats_catalog.md` ("Interact player foul rate with opponent FT rate. Use CTG usage to stabilize scoring floors.")
**Author:** Claude Architect, Worker 3. **Written:** 2026-12-26, 11:25 PM to about midnight PT.
**Status:** research and shadow specification only. No production file, database, daemon, order or RFQ was touched.

---

## 1. Verdict

| Item | Verdict | One-line reason |
|---|---|---|
| Opponent free-throw allowance as a probability input for points floors, ceilings or any 90%+ leg | **REJECT** | Real in box scores, worth about 0.7 points for a heavy free-throw scorer, and it moves no leg against the Kalshi ask: 0 of 48 real-leg slope tests reach \|t\| = 2. |
| "Stingy opponent" veto on points YES floors (flag F1) | **REJECT for promotion, log in shadow** | Box-score floors hit 94.7% against stingy opponents and 97.5% otherwise (z about −2.7), but on real YES legs the sign flips between date halves and protected points legs show no difference. |
| Player foul rate × opponent free-throw drawing (foul-trouble matchup) | **REJECT** | The interaction costs 0.3 minutes per SD×SD (t −4.3) and does nothing to rung hit rates; set swaps go the wrong way for rebounds and assists. |
| Usage twin as a floor stabiliser | **REJECT** | Makes box-score points floors slightly worse (ΔBrier +1.5e-4, z 2.1); on real 90%+ YES legs the high-usage third under-hits the ask by 2.6 points. |
| Cleaning the Glass snapshot (Dec 26) as a backtest input | **DO NOT USE** | It leaks. Full-season sums inflate the opponent coefficient 1.8× and the player interaction 2.0×; the vendor usage column "improves" Brier three times more than its as-of twin. |
| Free-throw environment as a tail-total booster filter | **REJECT** | Total minus close on the four-term free-throw index: t = 0.44 on 220 games; no monotone tercile pattern on 2,352 walk-forward tail legs. |
| Player foul rate alone on points legs (found on the way; catalog row NBA-09, already rejected by CLA-146) | **REJECT at 90c+; value logged, no promotion path here** | −2.3 points of hit rate per SD against the ask on 3,185 real points legs (t −3.3, same sign in both halves), but it is not monotone, it is absent at 90c+ and a forward test adds nothing. CLA-146 reached the same answer at 90c+ from a different feature build. |

Nothing here changes a stake, a gate or a ticket. The only deliverable for the Bet Placer is a zero-dollar shadow log (section 10) with promotion criteria fixed in advance (section 11).

---

## 2. What was tested and on what

Scope is NBA only. Cleaning the Glass covers no other league; the NCAAB foul-drawing row (NCAAB-01, KenPom) is a separate brief. No soccer, tennis, UFC or other sport appears anywhere.

| Dataset | Rows | Dates | Use |
|---|---|---|---|
| ESPN NBA summaries, `data/raw/nba_v2/summary/` | 344 games, 7,606 player box rows | Oct 20 – Dec 25, 2026 | All features and box-score outcomes |
| Cleaning the Glass snapshot, `data/_guardian_paid_feeds/cleaning_the_glass/2026-12-26/` | 30 teams, 389 players | captured Dec 26, 9:25 AM PT | Twin validation and the leak arms only |
| Real Kalshi NBA legs, `CLA-053_scripts/nba_panel_box.jsonl` | 13,215 legs; 12,818 with features; 12,154 with quote width under 5c | 17 dates, Dec 3 – 25 | Hit rate against the ask |
| Protected YES legs, `CLA-102_scripts/prot_yes_joined.jsonl` | 376 legs; 351 graded with features | Dec 21, 22, 23, 25 | *PROT floors |
| Walk-forward tail-total legs, `CLA-085_scripts/nba_wf_legs.jsonl` | 2,352 legs on 147 games | Nov – Dec | Booster filter test |
| Graded Dabble NBA legs, `CLA-088_scripts/legs_u.jsonl` | 179 joined legs | 15 dates | 16-leg slip check |

Box-score integrity: player points sum to 77,786, equal to the sum of final scores. Player fouls sum to 14,851 against 14,847 in the team box. The summary folder holds 344 of the season's 457 games (only 13 between Nov 16 and Nov 30), so every local sum covers about 75% of games.

Tooling limits. Python and DuckDB were refused in this worker session. Every number comes from an inline `jq` program (logistic fits by Newton steps, OLS with a date-clustered sandwich). The programs are listed in `CLA-147_scripts/README.md`. The Python file in that folder is a prototype that was **not executed**.

Last season could not be added: `data/nba_factors/summary_slim/` has play text but no box score, and points rebuilt from play text match the box on only about 90% of player-games (CLA-033). All results are therefore one season.

---

## 3. Feature definitions

All sums are over games with a slate date strictly before the leg's slate date. Slate date = tip time (UTC) minus 10 hours.

**Team level** (needs 8+ prior games for the opponent)

| Name | Definition |
|---|---|
| `la` | League FTA / FGA over all team-games on earlier slate dates (mean 0.283) |
| `opp_ft_allow_idx` (iD) | (opponent's FTA allowed / FGA allowed) / `la`. Below 1 = stingy. log SD 0.136 |
| `opp_ft_allow_idx_l10` | Same over the opponent's last 10 games |
| `opp_ft_draw_idx` (iO) | (opponent's own FTA / FGA) / `la`. Above 1 = draws fouls. log SD 0.127 |
| `ft_env_idx` | Mean of four ratios to `la`: home offence, home defence allowed, away offence, away defence allowed |

FTA / FGA is used instead of the vendor's FTM per 100 FGA because makes add the opponent's free-throw shooting luck. The two correlate 0.978 across teams.

**Player level** (needs 8+ prior games played; window = last 20 games played)

| Name | Definition |
|---|---|
| `ft_dep` | (window FTM / window points) / 0.17. Mean share is 0.160, SD 0.075 |
| `pf36` | window fouls × 36 / window minutes. Mean 3.28, SD 0.99 |
| `usage_twin` | Σ(FGA + 0.44·FTA + TOV) / Σ(minutes × team (FGA + 0.44·FTA + TOV) / (team minutes / 5)). Mean 0.197, SD 0.058 |
| `usage_cv` | SD / mean of per-game usage in the window |
| `mean_pts_usage` | window (FGA + 0.44·FTA) per game × shrunk season points per shot attempt, (points + 114.9) / (shot attempts + 100) |
| `umu` | log((`mean_pts_usage` + 1) / (window mean points + 1)). Positive when the raw mean is depressed by cold shooting |

**Interactions tested**

| Name | Definition | Hypothesis |
|---|---|---|
| `ftx` | log(iD) × `ft_dep` | Free-throw scorers gain against opponents that foul |
| `fox` | (`pf36` − 2.9) × log(iO) | Foul-prone players lose minutes against teams that draw fouls |

**Leak arms** (never a model input; built to measure the damage): `dfls`, `ftxs` use the opponent's full-season sums; `usgv` is the vendor `Usage` column from the Dec 26 file joined to every earlier game.

---

## 4. Are the twins the vendor numbers?

| Vendor column | Local twin (full season on disk) | n | Pearson r | Vendor mean | Local mean |
|---|---|---|---|---|---|
| `OFFENSE: FT Rate` | FTM / FGA × 100 | 30 teams | 0.939 | 21.39 | 21.87 |
| `DEFENSE: FT Rate` | FTM allowed / FGA allowed × 100 | 30 teams | 0.958 | 21.41 | 21.89 |
| `Usage` | usage twin × 100 | 256 players with 300+ local minutes | 0.965 | 19.94 | 20.09 |
| `PSA` | points / (FGA + 0.44·FTA) × 100 | 256 | 0.901 | 115.4 | 115.1 |
| `TOV%` | TOV / possessions used × 100 | 256 | 0.893 | — | — |

The local files hold 688 team-games against the vendor's 914, and 137,253 player minutes against 176,261, so the gaps from r = 1 are mostly missing games. Mean absolute usage gap is 1.3 points.

**Garbage-time filter.** `manifest.json` records file names, row counts and hashes and nothing about filter settings. The local raw rate runs 0.48 above the vendor's. That fits a garbage-time filter and it also fits the missing quarter of games. It cannot be settled from disk. Label the snapshot "filter unverified".

No production module reads these columns today: the only readers are the COS-100 normalisers under `research/matchup_features/cos100_paid_feeds/`.

---

## 5. Does the signal exist in box scores?

Yes. OLS with standard errors clustered on slate date (35 dates).

### 5.1 Team level (440 team-games, both teams with 8+ prior games)

| Target tonight | Own as-of term | Opponent as-of term |
|---|---|---|
| FTA / FGA | 0.421 (t 4.75) | 0.474 (t 3.99) |
| — first half of dates (220) | 0.489 (t 5.14) | 0.614 (t 5.02) |
| — second half of dates (220) | 0.345 (t 1.92) | 0.300 (t 1.35) |
| FTM / FGA | 0.371 (t 3.60) | 0.508 (t 4.56) |
| FTA count | 0.445 (t 4.71) | 0.459 (t 4.45) |
| Fouls committed | 0.587 own foul mean (t 5.18) | 0.246 per opponent FTA per game (t 4.77) |
| **FTA / FGA with full-season sums (leak)** | **0.867 (t 6.74)** | **0.864 (t 6.36)** |

About half of an opponent's deviation in free throws allowed shows up tonight. One SD of that deviation (0.039 in FTA / FGA) is worth about 1.6 free-throw attempts, or 1.25 points, for a whole team. The effect weakens in the second half of the sample.

The leak row is the same regression with season totals that include tonight's game and later ones. The opponent coefficient rises from 0.474 to 0.864, **1.8 times**.

### 5.2 Player level (3,254 player-games, 305 players, mean minutes 15+)

| Target tonight | Term | Coefficient | t |
|---|---|---|---|
| FTA | own FTA mean | 0.889 | 29.6 |
| FTA | own mean × (iD − 1) | 0.418 | 2.75 |
| FTA, leak version | own mean × (iD season − 1) | 0.844 | 5.10 |
| Points − 20-game mean | FTM per game × (iD − 1) | 0.717 | 2.19 |
| Points − 20-game mean, leak | same with season iD | 1.106 | 3.06 |
| Fouls | own foul mean × (iO − 1) | 0.276 | 3.67 |
| Minutes − mean | `pf36` z × log(iO) z | −0.308 min | −4.31 |
| P(5+ fouls), base 7.2% | `pf36` z / log(iO) z / interaction | +2.9 / +0.9 / −0.5 points | 4.57 / 3.33 / −0.98 |
| P(minutes under 75% of mean), base 12.7% | `pf36` z / log(iO) z / interaction | +3.1 / −0.1 / +0.8 points | 3.99 / −0.27 / 2.37 |
| Points − mean | usage z | −0.07 | −0.54 |

Reading: a scorer who makes 7 free throws a game, against an opponent one SD soft (iD = 1.14), gains 7 × 0.14 × 0.717 = **0.7 points**. A foul-prone player against a foul-drawing team loses **0.3 minutes**. Both are real and both are about a tenth of a rung. The player-level leak inflation is **2.0 times**.

---

## 6. Walk-forward rung test on box scores

Design. Expanding window, five date blocks, four folds (train on blocks before B, score block B). Test dates Nov 11 – Dec 25, 28 slate dates. Logistic model per rung with ridge 0.5, seven Newton steps. Baseline `p0` uses only the player's 20-game mean: z = (rung − 0.5 − mean) / sqrt(mean + 1), z², log(mean + 1). Each arm adds standardised features (mean and SD taken from the training fold). Points rungs 5 to 45 by 5.

Sample: 13,538 rung rows from 2,776 player-games and 304 players. Training rows per fold 2,338 / 5,953 / 8,622 / 11,836; test rows 3,615 / 2,669 / 3,214 / 4,040.

Arms: `pD` + log iD; `pX` + log iD and `ftx`; `pT` + last-10 log iD; `pF` + `pf36`, log iO, `fox`; `pU` + usage, usage CV, `umu`; `pW` + usage only; `pA` all eight; **`pS` leak** (season iD and `ftxs`); **`pV` leak** (vendor usage).

### 6.1 Brier change against the baseline (units of 1e-4; negative is better; z clustered on date)

| Arm | All 13,538 | Floors, p0 ≥ 0.90 (1,539) | Ceilings, p0 ≤ 0.10 (3,108) | Middle (8,891) |
|---|---|---|---|---|
| Baseline Brier | 0.13707 | 0.03429 | 0.05038 | 0.18517 |
| `pD` opponent allowance | +0.1 (z 0.45) | −0.2 (−1.20) | +0.2 (1.51) | +0.2 (0.38) |
| `pX` + free-throw dependence | −0.3 (−0.30) | −0.3 (−0.68) | +0.1 (0.35) | −0.5 (−0.31) |
| `pT` last 10 | −0.0 (−0.11) | −0.1 (−0.92) | +0.2 (1.28) | −0.1 (−0.19) |
| `pF` foul matchup | +0.3 (0.23) | −1.0 (−1.35) | +0.4 (1.02) | +0.4 (0.26) |
| `pU` usage block | −3.3 (−1.24) | **+1.2 (1.43)** | +0.2 (0.25) | −5.3 (−1.35) |
| `pW` usage only | −1.9 (−1.16) | **+1.5 (2.10)** | +0.4 (0.66) | −3.2 (−1.36) |
| `pA` all | −2.9 (−1.03) | −0.0 (−0.06) | +0.6 (0.51) | −4.6 (−1.12) |
| `pS` leak, season allowance | −0.5 (−0.34) | −0.5 (−0.83) | +0.4 (0.51) | −0.8 (−0.38) |
| `pV` leak, vendor usage | **−10.4 (−2.96)** | +2.8 (2.44) | −0.3 (−0.18) | **−16.3 (−3.20)** |

No as-of arm reaches z = −2 in any region. Usage helps the middle of the ladder a little and **hurts floors**. The vendor usage column appears to help three times as much as its twin (−10.4 against −3.3); that gap is the snapshot knowing the season's outcome. Log-loss differences tell the same story.

Fitted coefficients on standardised features are stable across folds and small: log iD 0.01 to 0.04; `ftx` 0.12 to 0.24 (with log iD −0.08 to −0.18 alongside); `fox` −0.08 to −0.10; usage alone 0.18 to 0.22; vendor usage 0.39 to 0.41.

### 6.2 Calibration of 90%+ floors and ceilings (bins by each arm's own probability)

| Arm | 0.90–0.95: n / mean p / hit | 0.95–0.98 | 0.98+ |
|---|---|---|---|
| `p0` | 770 / 0.926 / 0.943 | 592 / 0.965 / 0.981 | 177 / 0.985 / 1.000 |
| `pX` | 764 / 0.926 / 0.944 | 603 / 0.965 / 0.983 | 174 / 0.985 / 0.994 |
| `pF` | 783 / 0.926 / 0.946 | 592 / 0.965 / 0.983 | 179 / 0.985 / 0.994 |
| `pU` | 773 / 0.926 / 0.942 | 575 / 0.965 / 0.983 | 198 / 0.985 / 0.995 |
| `pA` | 779 / 0.926 / 0.944 | 582 / 0.965 / 0.983 | 205 / 0.985 / 0.995 |

| Arm (YES probability of a ceiling rung) | 0.02–0.05: n / mean p / YES rate | 0.05–0.10 |
|---|---|---|
| `p0` | 1,108 / 0.041 / 0.032 | 2,012 / 0.071 / 0.067 |
| `pX` | 1,101 / 0.041 / 0.033 | 2,025 / 0.071 / 0.067 |
| `pF` | 1,121 / 0.041 / 0.034 | 2,000 / 0.071 / 0.070 |
| `pU` | 1,187 / 0.040 / 0.038 | 1,965 / 0.072 / 0.067 |
| `pA` | 1,193 / 0.040 / 0.038 | 1,961 / 0.072 / 0.072 |

The arms do not change calibration. The baseline is under-confident on floors by 1.7 points (96.4% hit against 94.7% predicted) and every arm inherits that.

### 6.3 Which legs enter and leave the 90% set

| Arm | Floors added (n, hit) | Floors dropped (n, hit) | Ceilings added (n, NO hit) | Ceilings dropped (n, NO hit) |
|---|---|---|---|---|
| Base set | 1,539 at 96.4% | | 3,108 at 94.6% | |
| `pX` | 33, 97.0% | 31, 93.5% | 57, 80.7% | 40, 85.0% |
| `pF` | 44, 97.7% | 29, 89.7% | 63, 79.4% | 52, 94.2% |
| `pU` | 61, 95.1% | 54, 96.3% | 147, 87.1% | 103, 91.3% |
| `pA` | 86, 96.5% | 59, 94.9% | 174, 83.9% | 131, 92.4% |
| `pS` leak | 57, 94.7% | 36, 91.7% | 76, 81.6% | 80, 90.0% |
| `pV` leak | 160, 93.1% | 98, 94.9% | 247, 90.7% | 195, 90.8% |

Floors: the free-throw and foul arms swap in slightly better legs than they swap out (`pF`: 97.7% against 89.7% on 44 and 29 legs, z about 1.3). Usage swaps the wrong way. **Ceilings: every as-of arm adds worse NO legs than it removes.** The features would damage NO-ceiling selection.

### 6.4 The one box-score pattern worth a second look: stingy opponents and points floors

Inside the floor region (baseline 0.90+), hit rate minus baseline by opponent allowance band:

| iD band | n | Hit | Hit − p0 (SE), points |
|---|---|---|---|
| under 0.85 | 136 | 94.1% | −0.3 (2.2) |
| 0.85–0.90 | 204 | 95.1% | +0.3 (1.4) |
| 0.90–0.95 | 269 | 94.8% | +0.1 (1.1) |
| 0.95–1.05 | 480 | 97.5% | +2.7 (0.7) |
| 1.05–1.10 | 86 | 100.0% | +5.4 (0.2) |
| 1.10–1.15 | 105 | 97.1% | +2.4 (2.1) |
| 1.15+ | 259 | 96.9% | +2.1 (0.9) |

Pooled: **iD under 0.95: 577 of 609 = 94.7%. iD 0.95+: 907 of 930 = 97.5%.** The gap is 2.8 points (date-clustered SE 1.0, z −2.72; 455 flagged player-games against 707). By half of the test dates the gap in hit minus baseline is −3.8 (SE 1.4) and then −1.8 (SE 1.4): the same sign, significant only in the first half. It is a step at 0.95, not a slope, which is why the logistic arm did not pick it up. Section 7.3 tests it on real legs, where it fails.

Ceilings show no matching pattern: the YES rate at ceiling rungs is 6.0%, 5.3%, 5.1%, 7.8% and 4.6% across five bands from stingy to soft.

Fixed flags written before looking: free-throw scorer against a stingy opponent (`ft_dep` ≥ 1.3 and iD ≤ 0.90): 99 floors at 93.9% against 96.6% for the other 1,440 (gap −3.1, SE 2.7). Free-throw scorer against a soft opponent on ceilings (`ft_dep` ≥ 1.3, iD ≥ 1.10): 155 legs, YES rate 6.5% against 5.3% (gap +1.1, SE 3.2). Neither is distinguishable from zero.

### 6.5 Rebounds and assists (foul-trouble and usage arms)

| Stat | Region | n | Hit / p0 | `pD` | `pF` foul matchup | `pU` usage | `pV` leak |
|---|---|---|---|---|---|---|---|
| Rebounds | all | 17,507 | — | +1.4 (1.78) | +0.4 (0.81) | +0.1 (0.24) | 0.0 (0.04) |
| Rebounds | floors | 1,311 | 96.0% / 94.7% | +0.5 (1.26) | −0.3 (−1.17) | −0.0 (−0.06) | −0.1 (−0.31) |
| Rebounds | ceilings | 7,443 | 3.3% / 3.1% | +0.2 (1.48) | +0.1 (0.62) | −0.1 (−0.81) | −0.1 (−0.84) |
| Assists | all | 13,330 | — | +0.7 (0.86) | +1.3 (0.68) | +2.0 (1.02) | −4.1 (−2.34) |
| Assists | floors | 576 | 96.4% / 94.5% | −0.8 (−1.11) | −0.3 (−0.22) | −1.4 (−1.70) | −1.4 (−1.64) |
| Assists | ceilings | 6,585 | 2.6% / 2.8% | −0.0 (−0.02) | +0.2 (0.45) | +0.1 (0.45) | −0.4 (−1.32) |

Set swaps for the foul arm at 0.90: rebounds add 27 floors at 88.9% and drop 16 at 100%; assists add 42 at 90.5% and drop 12 at 100%. **Wrong direction both times.** The fitted rebound interaction decays to zero as data accumulates (0.068, 0.044, 0.020, 0.002). Usage on assists floors is the only arm near significance (z −1.7 on Brier) and it is one of about 60 region tests.

---

## 7. Real Kalshi legs: does any of it beat the ask?

Outcome is hit minus ask. Quotes 5c or wider are dropped (CLA-125 trap). Features are z-scored inside each cell; slopes are points of hit rate per SD, with t clustered on date (17 dates). 2,505 of the legs come from games whose box score is not in the folder; their features were built by date from earlier games.

### 7.1 Slopes by market and side

| Cell | n | Hit | Ask | log iD | `ftx` | iD last 10 | log iO | `pf36` | `fox` | usage | vendor usage | `umu` |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Points YES, all | 1,102 | 78.8 | 81.0 | +1.7 (1.38) | +0.9 (0.67) | +1.5 (1.06) | −0.1 | **−2.8 (−2.96)** | +1.2 (1.18) | 0.0 | +0.6 | −0.6 |
| Points YES, 90c+ | 158 | 87.3 | 91.7 | −3.6 (−1.02) | −4.9 (−1.22) | −3.3 (−1.06) | −2.4 | −1.9 (−0.81) | +2.1 (0.92) | −2.6 (−1.08) | −0.8 | +0.3 |
| Points NO, all | 2,083 | 82.5 | 83.4 | −0.6 (−1.05) | −0.4 (−0.53) | −0.7 (−1.09) | −0.7 | **+1.7 (2.21)** | −0.3 | −0.4 | −1.0 | **+1.5 (2.53)** |
| Points NO, 90c+ | 673 | 92.1 | 93.4 | +0.7 (0.73) | +0.8 (0.66) | +0.2 | −1.1 | +0.8 (1.17) | −0.3 | −1.7 (−1.84) | **−2.3 (−2.08)** | +1.7 (1.74) |
| Rebounds YES, all | 1,389 | 82.1 | 83.4 | +1.2 (1.46) | +1.4 (1.50) | +1.4 (1.92) | +1.0 | +1.4 (1.28) | −1.3 (−1.36) | −0.2 | −0.5 | **−2.3 (−2.13)** |
| Rebounds YES, 90c+ | 409 | 92.9 | 92.5 | −1.2 | −0.9 | −1.1 | −0.5 | +1.1 (1.15) | −1.6 (−1.91) | −0.3 | −0.3 | −0.4 |
| Rebounds NO, all | 2,015 | 84.2 | 83.5 | +1.5 (1.15) | +1.3 | +1.2 | −1.2 | +0.8 | +0.5 | −0.8 | −0.5 | +1.1 |
| Rebounds NO, 90c+ | 648 | 94.0 | 93.9 | +0.5 | +0.3 | +0.5 | −0.4 | +0.2 | −0.6 | **−1.9 (−2.58)** | −1.4 (−1.82) | +0.1 |
| Assists YES, all | 846 | 84.8 | 83.7 | +0.3 | +0.6 | −0.9 | −0.6 | +0.3 | −1.0 | 0.0 | +0.5 | +0.5 |
| Assists YES, 90c+ | 277 | 92.4 | 93.6 | +0.9 | +0.9 | 0.0 | −0.6 | +0.9 | −1.0 | +1.2 (1.05) | +1.5 (1.39) | +0.8 |
| Assists NO, all | 1,530 | 83.5 | 85.0 | −1.0 | −0.9 | −0.6 | +0.1 | −0.5 | −0.2 | −0.6 | −1.0 | −1.8 (−1.63) |
| Assists NO, 90c+ | 571 | 92.8 | 94.3 | +1.2 (1.26) | +1.2 | +0.6 | +0.7 | −1.1 (−1.43) | −1.2 (−1.60) | −0.4 | −0.6 | **−1.7 (−2.28)** |
| Threes YES, all | 1,006 | 81.6 | 81.1 | +0.9 | +0.6 | +0.6 | +0.7 | −2.0 (−1.58) | −0.3 | −1.0 | −0.4 | **+2.1 (2.27)** |
| Threes YES, 90c+ | 167 | 91.6 | 91.5 | +1.5 | +1.5 | +1.5 | −1.9 | −1.9 | +3.3 (1.70) | −1.8 | −1.8 | +0.2 |
| Threes NO, all | 2,183 | 84.2 | 84.6 | 0.0 | −0.1 | +0.2 | 0.0 | +0.4 | +0.1 | +0.7 | +0.5 | +0.9 |
| Threes NO, 90c+ | 773 | 93.7 | 93.6 | −0.3 | −0.4 | −0.7 | −0.2 | −0.6 | −0.7 | +0.4 | +0.3 | +1.4 (1.79) |

Count: 160 slope tests (ten features including usage CV, not shown). **Eight reach \|t\| ≥ 2, which is 5.0%, the chance rate.** The three opponent free-throw features (48 tests) produce none; their largest t is 1.92, on rebounds, a market the feature has no reason to move. The `umu` hits carry opposite signs in different markets.

On the points YES 90c+ legs, the cell the catalog row was written for, a higher opponent allowance goes with a *lower* hit rate against the ask (−3.6 points per SD, t −1.02). That is the wrong sign.

### 7.2 Player foul rate on points legs

Signed outcome: +(hit − ask) for YES, −(hit − ask) for NO, so positive means the player scored more than the price implied. 3,185 points legs.

| Check | Result |
|---|---|
| Slope on `pf36`, controlling usage, mean minutes, mean points and ask | −2.3 points per SD (t −3.28) |
| First half of dates (Dec 3–11, 991 legs) | −2.4 (t −2.78) |
| Second half (2,194 legs) | −2.1 (t −2.09) |
| Quintiles of `pf36` (means 2.0 / 2.6 / 3.0 / 3.5 / 4.6) | +3.9 (1.9) / −0.1 (2.5) / −3.1 (1.4) / +0.4 (2.2) / −1.9 (1.3) |
| Ask under 80c (1,134) / 80–90c (1,220) / **90c+ (831)** | −3.6 (t −2.52) / −1.5 (−1.13) / **−0.4 (−0.53)** |
| Forward test: slope fitted on first half (−3.0, t −4.0), ask adjusted on second half | Brier change −0.3e-4 ± 4.9e-4 on 2,194 legs; **+2.6e-4 ± 3.6e-4 on the 579 legs at 90c+** |

The slope survives a date split and four controls. It is also not monotone (most of it is the lowest-foul fifth beating the price), it disappears at 90c+, and applying it forward does not lower Brier. The opponent interaction `fox`, which is this brief's hypothesis, is null in every cell. Foul rate alone is catalog row NBA-09. CLA-146 (`cla-146_walk_forward_validation_foul_trouble_rate.md`) tested it directly and rejected it as a pre-game input: flagged 90c+ YES floors hit 93.0% against 91.1% unflagged, and adding foul features to the ask worsened Brier in every leg class. The two briefs agree where we trade. The mid-priced slope found here is recorded in the shadow row as a value and goes no further.

### 7.3 The stingy-opponent step on real points YES legs

| iD band | Plain YES, ask 85c+: n / hit / ask / gap (SE) | Plain YES, ask 90c+ | *PROT points YES | Placebo: rebounds + assists YES 85c+ |
|---|---|---|---|---|
| under 0.90 | 78 / 84.6 / 88.8 / −4.2 (2.8) | 36 / 86.1 / 91.6 / −5.5 (5.3) | 16 / 62.5 / 86.3 / −23.8 | 248 / 89.9 / 90.3 / −0.4 (2.1) |
| 0.90–0.95 | 67 / 89.6 / 88.0 / +1.5 (3.5) | 21 / 100 / 91.3 / +8.7 | 15 / 86.7 / 84.5 / +2.1 | 177 / 91.0 / 90.8 / +0.2 (2.3) |
| 0.95–1.05 | 134 / 85.8 / 89.2 / −3.4 (3.1) | 66 / 87.9 / 91.8 / −3.9 (4.6) | 46 / 73.9 / 86.4 / −12.5 | 397 / 90.4 / 91.1 / −0.7 (1.2) |
| 1.05–1.10 | 27 / 100 / 88.7 / +11.3 | 8 / 100 / 92.3 / +7.8 | 0 | 69 / 97.1 / 90.8 / +6.3 (2.9) |
| 1.10+ | 76 / 85.5 / 88.6 / −3.1 (4.5) | 27 / 74.1 / 91.6 / −17.6 (7.0) | 14 / 85.7 / 89.5 / −3.8 | 241 / 90.0 / 90.3 / −0.3 (1.3) |

Split at 0.95, plain YES at 85c+: first half of dates, stingy 54 legs at +4.2 (2.7) against −3.9 (5.1) for the rest; second half, stingy 91 legs at −4.9 (2.7) against −1.0 (2.1). **The sign flips.** Protected points YES split at 0.95: 31 legs at 74.2% against 85.4% asked (−11.2) and 60 legs at 76.7% against 87.1% (−10.5). **No difference.**

The 1.05–1.10 band is perfect in the box table (86 of 86), on real points legs (27 of 27) and elevated in the placebo markets too (+6.3). A band that helps rebounds and assists as much as points is a few teams on a few nights, not free throws. This is the threshold-artefact pattern CLA-085 warned about.

On NO ceilings, soft opponents did no harm: points NO at 85c+ against iD ≥ 1.10 hit 91.4% against 91.3% asked (220 legs); the other 877 hit 89.3% against 90.9%.

### 7.4 Usage on 90%+ legs

| Group | n | Usage slope with controls | Low / middle / high usage third, hit − ask |
|---|---|---|---|
| All YES legs at 90c+ | 1,011 | −0.7 (t −0.71) | +0.5 (0.8) / −0.3 (1.4) / −2.6 (1.6) |
| All NO legs at 90c+ | 2,665 | −1.0 (t −2.44) | −0.3 (0.9) / −0.6 (1.0) / −0.9 (0.7) |
| — first half of dates | 851 | −2.0 (t −3.50) | |
| — second half | 1,814 | −0.5 (t −1.05) | |

High usage does not make a 90c+ YES floor safer against its price; the point estimate is the other way. For NO ceilings, high-usage players under-hit by about a point per SD in the first half and the effect fades in the second. Forward test (slope fitted on Dec 3–11, ask adjusted on Dec 12–25): Brier changes by +0.7e-4 ± 1.6e-4 on 1,814 NO legs at 90c+ and by −1.3e-4 ± 1.8e-4 on 728 YES legs at 90c+. Neither is distinguishable from zero.

---

## 8. Protected floors (*PROT)

351 graded protected YES legs with features, four dates. Asks here are not width-filtered and protected books run wider, so compare rows with each other, not with section 7.

| Group | n | Hit | Ask | Gap (SE) |
|---|---|---|---|---|
| Points | 91 | 75.8% | 86.6% | −10.7 (1.8) |
| Rebounds | 179 | 88.8% | 89.9% | −1.1 (1.9) |
| Assists | 81 | 87.7% | 89.4% | −1.7 (3.1) |
| Ask 90c+ | 184 | 88.0% | 93.3% | −5.3 (0.7) |
| Dec 21 / 22 / 23 / 25 | 187 / 17 / 112 / 35 | 82.4 / 88.2 / 87.5 / 91.4 | 87.0 / 86.7 / 92.2 / 89.6 | −4.7 / +1.5 / −4.7 / +1.8 |

| Split | Low half: n, gap (SE) | High half: n, gap (SE) |
|---|---|---|
| Points by `ftx` | 45, −8.5 (2.3) | 46, −12.9 (1.4) |
| Points by log iD | 45, −10.4 (2.7) | 46, −11.0 (2.4) |
| Points by usage | 45, −11.2 (3.4) | 46, −10.3 (1.6) |
| All by `pf36` | 175, −1.0 (2.6) | 176, −6.5 (2.8) |
| All by `fox` | 175, −2.7 (1.5) | 176, −4.7 (1.1) |
| 90c+ by `pf36` | 92, −3.3 (1.6) | 92, −7.3 (0.8) |
| 90c+ by usage | 92, −9.7 (3.0) | 92, −0.8 (1.9) |

Two rows look like something. Foul rate: the high half is worse, yet the fixed flag `pf36` ≥ 4.0 (46 legs) hit 93.5% against 89.9% asked, better than the rest. The pattern is not monotone. Usage at 90c+: the low-usage half under-hit by 9.7 points and the high half by 0.8, which would support "usage stabilises floors", but the plain-series 90c+ YES legs in section 7.4 point the other way on five times the sample. With four dates, one of which (Dec 21) is a known bad cluster, neither is evidence.

The finding that matters for protected tickets is not about this topic: **protected points YES legs hit 75.8% against an 86.6% ask.** No free-throw or usage split explains that gap; all halves sit near −10.

---

## 9. Tail-total boosters and Dabble

**Tail totals.** Total minus DraftKings close regressed on the four-term free-throw index (220 games): 6.5 ± 14.8 points per unit, t = 0.44. Total free-throw attempts on the same index: 41.7 (t 4.55). Free throws are predictable and the close already holds them.

Walk-forward tail legs from CLA-085, by tercile of `ft_env_idx` (cuts 0.972 and 1.018; 196 legs per cell):

| Family | Low: hit, hit − p0 (SE) | Middle | High |
|---|---|---|---|
| NO Over at close + k | 96.9%, +3.7 (1.4) | 90.3%, −2.9 (3.6) | 96.9%, +3.7 (1.6) |
| YES Over at close − k | 92.3%, −1.0 (3.2) | 97.4%, +4.1 (1.7) | 95.4%, +2.1 (2.6) |
| NO favourite alt spread | 95.4%, +3.4 (1.8) | 93.4%, +1.4 (3.2) | 94.9%, +2.9 (2.7) |
| NO underdog alt spread | 94.4%, +0.5 (1.7) | 91.8%, −2.4 (2.2) | 92.3%, −1.1 (3.1) |

Low and high free-throw environments give the same NO Over hit rate. There is no filter here. The snapshot version of the index produces the same table.

**Dabble.** 179 graded NBA legs join to a feature row, across 15 dates, at 59.8% hit. Points-family legs (35) split by signed free-throw index: 52.9% and 50.0%. All legs by signed opponent allowance: 58.4% and 61.1%. By signed foul rate: 56.2% and 63.3%. No cell has the sample to say anything, and nothing suggests a change to how a 16-leg slip is filled.

---

## 10. Shadow specification

Zero dollars at risk. The logger writes a row per candidate leg and changes nothing.

### 10.1 Flags

| Flag | Fires when | Legs | Status |
|---|---|---|---|
| `F1_stingy_ft_floor` | points YES (plain or *PROT) and `opp_ft_allow_idx` < 0.95 | floors | shadow, on topic |
| `F2_soft_ft_ceiling` | points NO, `opp_ft_allow_idx` ≥ 1.10 and `ft_dep` ≥ 1.3 | ceilings | shadow, expected null |
| `F3_high_foul_points` | any points leg and `pf36` ≥ 4.0 | both sides | logged for the record; NBA-09 was rejected by CLA-146 |
| `F4_foul_trouble_matchup` | any YES leg, `pf36` ≥ 4.0 and `opp_ft_draw_idx` ≥ 1.05 | floors | shadow, expected null |

Standing rules the logger respects: *PROT stays on every YES player prop, so F1 and F4 are logged on the protected ticker when one exists. If a flag is ever promoted to a veto, the builder replaces the leg with a different player; it never moves to a tighter rung of the same player. Points NO below 35+ and rebounds NO below 16+ are already refused by the BP-87 gate, so F2 will rarely see a placeable leg.

### 10.2 Pseudocode

```
for leg in candidate_legs(slate_date):
    hist      = player_games(leg.player)  where slate_date < leg.date      # strictly earlier
    opp_hist  = team_games(leg.opp)       where slate_date < leg.date
    if len(hist) < 8 or len(opp_hist) < 8: write row with features = null; continue
    la   = league FTA / FGA over team-games before leg.date
    iD   = (sum opp_hist FTA allowed / sum opp_hist FGA allowed) / la
    iO   = (sum opp_hist own FTA / sum opp_hist own FGA) / la
    w    = last 20 of hist
    ft_dep = (sum w.FTM / max(sum w.PTS, 1)) / 0.17
    pf36   = sum w.PF * 36 / sum w.MIN
    usage  = sum w.(FGA + 0.44 FTA + TOV) / sum w.(MIN * team_poss_used / (team_MIN / 5))
    flags  = F1..F4 from the table above
    write shadow row (action = "log_only")
after grading: fill result; never read the vendor snapshot
```

Prototype: `CLA-147_scripts/cla147_ft_usage_shadow.py` (standard library only, `--selftest` covers the index arithmetic, the strictly-earlier guard, the eight-game minimum and the row shape). **It has not been run.** Run the self-test before anything else.

### 10.3 Shadow row schema (`cla147.shadow.v1`, JSONL)

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla147.shadow.v1` |
| `logged_at` | ISO time, PT | when the row was written; must precede tip |
| `ticker`, `is_prot` | string, bool | Kalshi ticker; true when it contains `PROT` |
| `date`, `player`, `team`, `opp` | strings | slate date and ESPN team codes |
| `market`, `side`, `thr` | string, string, number | e.g. `player_points`, `yes`, 20 |
| `ask`, `bid`, `width`, `scoreable` | numbers, bool | `scoreable` only when width < 0.05 |
| `features.opp_ft_allow_idx`, `.opp_ft_draw_idx` | number | iD and iO |
| `features.ft_dep`, `.pf36`, `.usage_twin`, `.usage_cv` | number | player window features |
| `features.mean_pts_l20`, `.mean_pts_usage`, `.mean_min_l20` | number | means |
| `features.n_player_games`, `.n_opp_games` | integer | history depth |
| `flags.F1`…`F4` | bool | section 10.1 |
| `action` | string | always `log_only` |
| `result` | null, then `hit` / `miss` / `void` | filled after settlement |

Suggested path if the Bet Placer adopts it: `research/claude_architect/reports/CLA-147_scripts/shadow/cla147_shadow_YYYY-MM-DD.jsonl`.

---

## 11. Promotion criteria (fixed now, before any forward data)

A flag becomes a veto only if **all** of the following hold on legs logged from Dec 27, 2026 onward, with rows written before tip and quote width under 5c:

1. **Sample.** F1: at least 1,200 flagged points YES legs priced 70c or higher, of which at least 150 are *PROT, across at least 30 slate dates. At December's rate (419 flagged legs at 70c+ on 17 dates, about 25 a date) that is roughly seven weeks. The size comes from the standard error: a 3-point gap needs about 1,200 flagged legs to reach z = 2 once date clustering is allowed for.
2. **Effect.** Flagged minus unflagged (hit − ask) at or below −3.0 points, date-clustered z at or below −2.0.
3. **Stability.** Same sign in both halves of the forward dates, and at 90c+ taken alone.
4. **Placebo.** The same split on rebounds and assists YES legs shows a gap inside ±1.5 points. A band that moves the placebo is a team-night cluster.
5. **Shape.** Gap by band (under 0.90, 0.90–0.95, 0.95–1.05, 1.05+) is ordered, not a single hot band.
6. **Forward value.** An ask adjusted by the flag, fitted on the first half and scored on the second, lowers Brier by at least 2e-4 with z at or below −2.

F3 uses the same rules on all points legs with `pf36` as the split, and must additionally show an effect at 90c+, where it is currently absent. F2 and F4 are logged to close the question and retire after 60 days unless they meet rule 2.

Retire rule: any flag whose gap has the wrong sign after 600 flagged legs is dropped.

What does not qualify as evidence: any number computed with the Dec 26 vendor files joined to earlier games; any comparison against quotes 5c or wider; box-score hit rates without an ask.

---

## 12. What this means for each priority

| Priority | Finding |
|---|---|
| Protected star floors | No free-throw, foul or usage split separates good protected floors from bad. Protected points YES legs as a group hit 75.8% against 86.6% asked on 91 legs; that is the number to chase, in another brief. |
| Right-tail breakouts | Soft free-throw opponents do not raise the rate at which players clear ceiling rungs (6.0% stingy, 4.6% soft). No breakout flag. |
| Independent tail-total and spread boosters | Free-throw environment is in the close. No filter. |
| Dabble 16-leg accuracy | 179 joined legs, no pattern. No change to slip construction. |
| Combo multiplier efficiency | No leg-probability change, so no multiplier change. |
| Pre-bet audit | Add nothing to the audit. The shadow logger can run beside it at $0. |
| Post-mortem | When a points floor misses, opponent free-throw allowance is not an explanation worth recording: misses are no more common against stingy opponents on real legs. |

---

## 13. Limits

- One season, 344 of 457 games on disk, 17 real-leg dates, four protected dates.
- No last-season replication: last season's files carry no box score.
- The baseline rung model is deliberately simple and under-confident on floors by 1.7 points; a production pmf would leave less for any feature to add, not more.
- The real-leg panel is tracked legs, not placed tickets. It has plain-series tickers only; protected legs come from a separate 351-leg file whose asks are not width-filtered.
- The vendor garbage-time filter setting is unknown.
- 2,505 real legs use features built by date for games whose box score is missing; their outcomes come from the Kalshi settlement in the panel, not from a box score.
- About 400 hypothesis tests were run across sections 5 to 9. Results near \|t\| = 2 are expected by chance and are treated that way throughout.
- The Python prototype was written and not executed.

---

## 14. Files

All under `research/claude_architect/reports/CLA-147_scripts/`:

| File | Content |
|---|---|
| `g147.jsonl` | 344 games: team scores, team fouls, player box lines with FTM, FTA, TOV, PF |
| `feat147.jsonl` | 688 team-game rows and 3,965 player-game rows with as-of blocks (and the labelled leak blocks `DS`, `OS`) |
| `oof147_pts.jsonl` | 4 fold-weight rows + 13,538 out-of-fold points rung rows, ten arms |
| `oof147_rebast.jsonl` | 8 fold-weight rows + 30,837 out-of-fold rebounds and assists rung rows, five arms |
| `legs147.jsonl` | first real-leg join (games with a box score only); superseded by the next file |
| `legs147x.jsonl` | 13,215 plain legs and 376 protected legs with date-based as-of features |
| `prot147.jsonl` | first protected-leg join (211 legs); superseded by `legs147x.jsonl` |
| `cla147_ft_usage_shadow.py` | shadow logger prototype, not executed |
| `README.md` | field guide and the `jq` programs |
