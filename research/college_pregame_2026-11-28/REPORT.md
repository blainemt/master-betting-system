# College pregame game lines vs real Kalshi prices — Nov 28, 2026

**Decision: do not promote any market.** In the 2026 retrospective replay, both independent models lost to Kalshi midpoint on Brier and log loss in all six cells. The CBB blends failed at least one of those score tests; the CBB spread and total 75%+ pools lost money in the simulation. We wired nothing into the live model or ticket builder. The current season was already exposed in prior work, and no committed college R383 pre-quote ledger exists, so these are **not a sealed holdout or proof of a tradable edge**.

The 2026 model specification and price-free forecast files were fixed before this replay. Ratings and fits use only prior days/weeks. That protects chronological testing but cannot undo prior season exposure or replace prospective custody. The comparison uses actual Kalshi hourly closing offers before the retrospectively retrieved ESPN start; offer size and actual fills are unavailable. A NO ask is inferred as 1 minus the YES bid. One game may contribute many correlated strikes; all reported intervals resample games, but score and return averages weight every retained contract.

## Data and coverage

The six public Kalshi series returned **237,890 settled listings** across the recent and historical tiers. We fetched 88,046 matched, open-before-start market candle histories; 88,012 have at least one fully pregame candle, producing 323,341 retained open/T−24h/T−6h/last price rows. There are **111,596 additional matched eligible archived markets whose candles were not fetched**, mostly CBB alt rungs. Unmatched and ambiguous events were also excluded. Snapshot paging occurred while settlements continued, so the listings are not an atomic census. [Detailed inventory](INVENTORY.md); [price parquet](kalshi_pregame_prices.parquet); [event map](event_map.parquet).

| Series | Tier | Matched and open before start | Candles requested | Not requested |
|---|---|---:|---:|---:|
| KXNCAAFGAME | historical | 1,092 | 546 | 546 |
| KXNCAAFGAME | live | 1,692 | 1,692 | 0 |
| KXNCAAFSPREAD | historical | 11,283 | 525 | 10,758 |
| KXNCAAFSPREAD | live | 20,502 | 20,502 | 0 |
| KXNCAAFTOTAL | historical | 8,745 | 525 | 8,220 |
| KXNCAAFTOTAL | live | 14,490 | 14,490 | 0 |
| KXNCAAMBGAME | historical | 9,950 | 9,950 | 0 |
| KXNCAAMBGAME | live | 2,410 | 2,410 | 0 |
| KXNCAAMBSPREAD | historical | 47,386 | 959 | 46,427 |
| KXNCAAMBSPREAD | live | 16,000 | 16,000 | 0 |
| KXNCAAMBTOTAL | historical | 46,603 | 958 | 45,645 |
| KXNCAAMBTOTAL | live | 19,489 | 19,489 | 0 |

For older CBB winner markets we fetched every matched eligible contract. For older CBB spreads/totals, and older CFB markets, we fetched one rung per event chosen by ticker hash; the CBB sample stopped in chronological order because of the runtime limit. Every matched eligible live-tier contract was requested. This is not every settled contract on Kalshi. Full historical alt coverage requires more time and unmatched-team review.

The CFB free releases contain 5,513 schedule rows, 11,026 team-box rows and 10,774 advanced-team rows for 2021–26. Our stored CBB current-season derivative has 1,530 finals / 1,528 valid possession boxes as captured. Existing CBB explicit provider closes cover 5,445 / 5,763 / 5,748 games in the three completed seasons. CFB release lines do not provide verified closing timestamps and both-side odds. No Firecrawl credits or authenticated Kalshi calls were used. Source: [SportsDataverse college football releases](https://github.com/sportsdataverse/cfbfastR-cfb-data), [Kalshi historical-data documentation](https://docs.kalshi.com/getting_started/historical_data).

## What the models use

CBB v2 extends the existing opponent-adjusted offense, defense, tempo and returning-minute priors with last-3/5 scoring surprise, rest, a shrunk team home effect and neutral-site handling. CFB v2 estimates opponent-adjusted points per play, pace, past scoring surprise, rest, a shrunk home effect and a rivalry indicator. Ridge score models refit monthly for CBB and weekly for CFB; variance is separated for early games. The CBB market blend was fit on earlier-season actual Kalshi observations, separately for each market. There was no earlier CFB Kalshi season for fitting a blend, so CFB blend results are unavailable. [Exact features and cutoff rules](FEATURES.md); [protocol](PREREG.md).

Travel, time zones, altitude, injuries, missing rotation players, QB changes, measured CFB returning production, explicit conference strength and FBS/FCS flags are not implemented. CFB EPA is cached but excluded until the upstream model vintage is verified. Gaussian tails and retrospective start times remain assumptions. Additional Poisson GLM, XGBoost, LightGBM and ensemble diagnostics were run only on exposed earlier seasons; they did not change the fixed 2026 replay.

## 2026 retrospective probability scores

Lower Brier and log loss are better. Difference = midpoint loss minus candidate loss: positive favors the candidate. Intervals are paired 95% game-cluster bootstrap. The ask column scores the YES ask as a probability benchmark; it is not a no-vig forecast.

| Sport / market | Games | Contracts | Brier: model / mid / ask / blend | Log loss: model / mid / ask / blend | Mid − model Brier [95% CI] | Mid − model LL [95% CI] | Mid − blend Brier [95% CI] | Mid − blend LL [95% CI] |
|---|---:|---:|---|---|---|---|---|---|
| CFB winner | 660 | 1,036 | 0.19703 / 0.17295 / 0.17294 / — | 0.58591 / 0.51687 / 0.51676 / — | -0.02407 [-0.03257, -0.01612] | -0.06903 [-0.09266, -0.04803] | — | — |
| CFB spread | 819 | 14,528 | 0.18899 / 0.17466 / 0.17469 / — | 0.56224 / 0.52496 / 0.52505 / — | -0.01434 [-0.02077, -0.00798] | -0.03727 [-0.05421, -0.02067] | — | — |
| CFB total | 831 | 9,897 | 0.19733 / 0.18664 / 0.18680 / — | 0.57779 / 0.55187 / 0.55244 / — | -0.01069 [-0.01524, -0.00602] | -0.02591 [-0.03701, -0.01486] | — | — |
| CBB winner | 1,034 | 2,016 | 0.18170 / 0.16125 / 0.16130 / 0.16138 | 0.53801 / 0.47372 / 0.47377 / 0.47358 | -0.02046 [-0.02741, -0.01375] | -0.06430 [-0.08243, -0.04678] | -0.00013 [-0.00045, 0.00019] | 0.00013 [-0.00088, 0.00107] |
| CBB spread | 1,140 | 14,238 | 0.16634 / 0.14458 / 0.14541 / 0.14844 | 0.50553 / 0.44609 / 0.44959 / 0.45679 | -0.02176 [-0.02635, -0.01673] | -0.05944 [-0.07186, -0.04582] | -0.00386 [-0.00562, -0.00194] | -0.01070 [-0.01561, -0.00515] |
| CBB total | 1,145 | 19,008 | 0.17603 / 0.16846 / 0.16924 / 0.17119 | 0.52894 / 0.50933 / 0.51360 / 0.51990 | -0.00758 [-0.01073, -0.00442] | -0.01961 [-0.02801, -0.01137] | -0.00273 [-0.00446, -0.00112] | -0.01057 [-0.01600, -0.00550] |

The CBB winner blend’s log loss was slightly lower than midpoint, but its Brier was higher and both paired 90% intervals include zero. CBB spread and total blends were worse on both scores. All CFB model scores were worse than midpoint. The 90% intervals required by the gate are retained alongside the 95% intervals in [results.json](results.json).

## Calibration

ECE is row-weighted. In the bin tables, each cell is `contracts; mean predicted probability → observed YES rate`; bins are [lower, upper), with 1 included in the last bin. A dash means no observations or no CFB blend. These are descriptive on an already exposed season.

| Sport / market | Model ECE | Market ECE | Blend ECE |
|---|---:|---:|---:|
| CFB winner | 0.03027 | 0.03081 | — |
| CFB spread | 0.04660 | 0.00770 | — |
| CFB total | 0.03907 | 0.01352 | — |
| CBB winner | 0.01725 | 0.04215 | 0.04306 |
| CBB spread | 0.01751 | 0.01062 | 0.01806 |
| CBB total | 0.00772 | 0.00626 | 0.03555 |

### CFB winner

| Probability bin | Model | Market mid | Blend |
|---|---|---|---|
| 0.0–0.1 | 64; 0.060 → 0.172 | 81; 0.052 → 0.074 | — |
| 0.1–0.2 | 84; 0.155 → 0.155 | 90; 0.152 → 0.111 | — |
| 0.2–0.3 | 122; 0.254 → 0.295 | 104; 0.250 → 0.250 | — |
| 0.3–0.4 | 106; 0.349 → 0.349 | 110; 0.347 → 0.418 | — |
| 0.4–0.5 | 127; 0.450 → 0.465 | 111; 0.444 → 0.396 | — |
| 0.5–0.6 | 128; 0.551 → 0.531 | 126; 0.552 → 0.563 | — |
| 0.6–0.7 | 115; 0.650 → 0.678 | 106; 0.651 → 0.623 | — |
| 0.7–0.8 | 119; 0.751 → 0.731 | 112; 0.749 → 0.786 | — |
| 0.8–0.9 | 109; 0.846 → 0.862 | 98; 0.847 → 0.878 | — |
| 0.9–1.0 | 62; 0.940 → 0.823 | 98; 0.946 → 0.929 | — |

### CFB spread

| Probability bin | Model | Market mid | Blend |
|---|---|---|---|
| 0.0–0.1 | 1709; 0.063 → 0.086 | 1954; 0.070 → 0.072 | — |
| 0.1–0.2 | 2645; 0.150 → 0.154 | 3347; 0.148 → 0.158 | — |
| 0.2–0.3 | 2388; 0.249 → 0.259 | 2543; 0.247 → 0.255 | — |
| 0.3–0.4 | 2006; 0.349 → 0.303 | 1876; 0.347 → 0.343 | — |
| 0.4–0.5 | 1665; 0.449 → 0.365 | 1443; 0.445 → 0.434 | — |
| 0.5–0.6 | 1349; 0.549 → 0.459 | 1159; 0.549 → 0.537 | — |
| 0.6–0.7 | 1131; 0.648 → 0.571 | 958; 0.646 → 0.641 | — |
| 0.7–0.8 | 831; 0.748 → 0.697 | 706; 0.746 → 0.754 | — |
| 0.8–0.9 | 577; 0.846 → 0.718 | 443; 0.844 → 0.833 | — |
| 0.9–1.0 | 227; 0.933 → 0.731 | 99; 0.919 → 0.919 | — |

### CFB total

| Probability bin | Model | Market mid | Blend |
|---|---|---|---|
| 0.0–0.1 | 327; 0.078 → 0.086 | 605; 0.076 → 0.063 | — |
| 0.1–0.2 | 1125; 0.149 → 0.149 | 1205; 0.146 → 0.159 | — |
| 0.2–0.3 | 907; 0.248 → 0.221 | 954; 0.248 → 0.260 | — |
| 0.3–0.4 | 947; 0.352 → 0.329 | 1087; 0.353 → 0.329 | — |
| 0.4–0.5 | 1388; 0.453 → 0.437 | 1618; 0.448 → 0.441 | — |
| 0.5–0.6 | 1577; 0.548 → 0.464 | 1274; 0.548 → 0.532 | — |
| 0.6–0.7 | 1089; 0.646 → 0.560 | 763; 0.648 → 0.634 | — |
| 0.7–0.8 | 886; 0.752 → 0.698 | 792; 0.751 → 0.736 | — |
| 0.8–0.9 | 1176; 0.852 → 0.833 | 1046; 0.852 → 0.836 | — |
| 0.9–1.0 | 475; 0.922 → 0.886 | 553; 0.924 → 0.919 | — |

### CBB winner

| Probability bin | Model | Market mid | Blend |
|---|---|---|---|
| 0.0–0.1 | 115; 0.060 → 0.043 | 291; 0.043 → 0.024 | 304; 0.041 → 0.026 |
| 0.1–0.2 | 187; 0.154 → 0.134 | 138; 0.143 → 0.188 | 144; 0.148 → 0.222 |
| 0.2–0.3 | 236; 0.250 → 0.237 | 141; 0.245 → 0.277 | 130; 0.248 → 0.246 |
| 0.3–0.4 | 229; 0.350 → 0.371 | 187; 0.356 → 0.396 | 186; 0.356 → 0.414 |
| 0.4–0.5 | 235; 0.449 → 0.464 | 237; 0.456 → 0.519 | 236; 0.457 → 0.517 |
| 0.5–0.6 | 233; 0.551 → 0.541 | 246; 0.546 → 0.480 | 237; 0.545 → 0.473 |
| 0.6–0.7 | 230; 0.650 → 0.617 | 187; 0.644 → 0.583 | 186; 0.644 → 0.586 |
| 0.7–0.8 | 236; 0.751 → 0.763 | 144; 0.753 → 0.708 | 136; 0.753 → 0.713 |
| 0.8–0.9 | 196; 0.847 → 0.862 | 141; 0.857 → 0.816 | 141; 0.854 → 0.801 |
| 0.9–1.0 | 119; 0.939 → 0.958 | 304; 0.959 → 0.980 | 316; 0.960 → 0.978 |

### CBB spread

| Probability bin | Model | Market mid | Blend |
|---|---|---|---|
| 0.0–0.1 | 3298; 0.051 → 0.080 | 4093; 0.054 → 0.052 | 4546; 0.048 → 0.061 |
| 0.1–0.2 | 2628; 0.147 → 0.153 | 2143; 0.143 → 0.143 | 2019; 0.145 → 0.170 |
| 0.2–0.3 | 2024; 0.248 → 0.266 | 1582; 0.249 → 0.241 | 1462; 0.249 → 0.271 |
| 0.3–0.4 | 1700; 0.349 → 0.363 | 1411; 0.351 → 0.348 | 1363; 0.350 → 0.357 |
| 0.4–0.5 | 1423; 0.448 → 0.452 | 1350; 0.446 → 0.422 | 1280; 0.450 → 0.439 |
| 0.5–0.6 | 1153; 0.548 → 0.528 | 1040; 0.549 → 0.519 | 994; 0.548 → 0.515 |
| 0.6–0.7 | 823; 0.647 → 0.611 | 722; 0.643 → 0.604 | 751; 0.645 → 0.579 |
| 0.7–0.8 | 613; 0.746 → 0.768 | 584; 0.746 → 0.721 | 583; 0.749 → 0.739 |
| 0.8–0.9 | 377; 0.844 → 0.859 | 586; 0.850 → 0.869 | 625; 0.853 → 0.856 |
| 0.9–1.0 | 199; 0.945 → 0.940 | 727; 0.935 → 0.950 | 615; 0.941 → 0.946 |

### CBB total

| Probability bin | Model | Market mid | Blend |
|---|---|---|---|
| 0.0–0.1 | 1594; 0.066 → 0.098 | 1520; 0.071 → 0.070 | 2977; 0.057 → 0.100 |
| 0.1–0.2 | 2266; 0.148 → 0.153 | 2564; 0.141 → 0.137 | 1989; 0.147 → 0.189 |
| 0.2–0.3 | 1911; 0.249 → 0.246 | 1866; 0.246 → 0.243 | 1543; 0.249 → 0.279 |
| 0.3–0.4 | 1926; 0.350 → 0.340 | 1737; 0.349 → 0.336 | 1505; 0.351 → 0.357 |
| 0.4–0.5 | 2061; 0.449 → 0.443 | 1916; 0.448 → 0.443 | 1623; 0.451 → 0.456 |
| 0.5–0.6 | 1963; 0.549 → 0.543 | 1913; 0.549 → 0.542 | 1536; 0.550 → 0.528 |
| 0.6–0.7 | 1820; 0.650 → 0.639 | 1650; 0.648 → 0.642 | 1427; 0.649 → 0.614 |
| 0.7–0.8 | 1824; 0.750 → 0.746 | 1757; 0.749 → 0.738 | 1529; 0.751 → 0.692 |
| 0.8–0.9 | 2257; 0.853 → 0.854 | 2132; 0.853 → 0.848 | 1861; 0.854 → 0.795 |
| 0.9–1.0 | 1386; 0.929 → 0.927 | 1953; 0.926 → 0.919 | 3018; 0.945 → 0.907 |

## Simulated returns

Each selected YES or NO contract must exceed its ask plus the rounded per-contract 7% taker fee by the named edge. Cost is **ask + rounded fee + 1 cent**. We assume the displayed hourly offer could be filled for one contract; there is no depth or fill proof. This is not a ticket or a recommendation. The adjusted p value uses a one-sided game-cluster t test, Bonferroni ×24 for six markets and four thresholds. CFB rows use its **unvalidated nominal independent probability**, not an earlier-season Kalshi-calibrated blend, and cannot satisfy the calibrated-leg gate.

| Sport / market | Edge | Bets | Games | Hit rate | ROI | 95% game CI | Bonferroni p |
|---|---:|---:|---:|---:|---:|---|---:|
| CFB winner | 1¢ | 835 | 542 | 39.88% | -12.44% | [-20.66%, -4.41%] | 1.00000 |
| CFB winner | 3¢ | 676 | 450 | 39.50% | -9.78% | [-19.35%, -0.10%] | 1.00000 |
| CFB winner | 5¢ | 535 | 368 | 33.83% | -16.89% | [-27.99%, -5.46%] | 1.00000 |
| CFB winner | 8¢ | 383 | 275 | 29.50% | -20.61% | [-35.22%, -6.64%] | 1.00000 |
| CFB spread | 1¢ | 10,793 | 770 | 41.97% | -6.58% | [-12.85%, +0.13%] | 1.00000 |
| CFB spread | 3¢ | 8,699 | 735 | 40.57% | -5.85% | [-13.19%, +1.34%] | 1.00000 |
| CFB spread | 5¢ | 6,962 | 652 | 38.97% | -6.46% | [-14.79%, +2.18%] | 1.00000 |
| CFB spread | 8¢ | 4,903 | 533 | 36.71% | -8.33% | [-18.21%, +1.62%] | 1.00000 |
| CFB total | 1¢ | 6,233 | 678 | 37.01% | -15.64% | [-22.79%, -8.20%] | 1.00000 |
| CFB total | 3¢ | 4,455 | 502 | 36.81% | -13.66% | [-23.04%, -4.26%] | 1.00000 |
| CFB total | 5¢ | 3,216 | 388 | 36.54% | -12.24% | [-23.36%, -1.06%] | 1.00000 |
| CFB total | 8¢ | 1,833 | 247 | 34.04% | -16.58% | [-30.09%, -1.57%] | 1.00000 |
| CBB winner | 1¢ | 0 | 0 | — | — | — | — |
| CBB winner | 3¢ | 0 | 0 | — | — | — | — |
| CBB winner | 5¢ | 0 | 0 | — | — | — | — |
| CBB winner | 8¢ | 0 | 0 | — | — | — | — |
| CBB spread | 1¢ | 5,055 | 895 | 50.48% | -9.31% | [-14.20%, -4.72%] | 1.00000 |
| CBB spread | 3¢ | 3,105 | 628 | 49.89% | -8.86% | [-14.65%, -2.48%] | 1.00000 |
| CBB spread | 5¢ | 1,894 | 424 | 49.89% | -7.85% | [-15.69%, -0.03%] | 1.00000 |
| CBB spread | 8¢ | 836 | 223 | 49.28% | -7.75% | [-18.77%, +3.26%] | 1.00000 |
| CBB total | 1¢ | 9,092 | 1,124 | 70.88% | -4.23% | [-6.88%, -1.56%] | 1.00000 |
| CBB total | 3¢ | 4,786 | 883 | 67.86% | -4.60% | [-8.79%, -0.68%] | 1.00000 |
| CBB total | 5¢ | 2,248 | 474 | 64.15% | -4.68% | [-11.09%, +1.46%] | 1.00000 |
| CBB total | 8¢ | 595 | 145 | 56.64% | -9.12% | [-22.33%, +4.38%] | 1.00000 |

The CBB 75%+ pool below selects probability ≥75% and probability above ask + fee; ROI and forecast EV still charge the extra cent. The last column flags the standing-order condition where the selected-side blend exceeds midpoint by at least 8 points. These are correlated contract rows, not independent bets.

| CBB pool | Bets / games | Hit rate | ROI [95% game CI] | Model EV on cost | Also clears +1¢ | ≥8-point gaps |
|---|---:|---:|---|---:|---:|---:|
| winner | 0 / 0 | — | — | — | 0 | 0 |
| spread | 2,079 / 808 | 80.81% | -5.04% [-7.96%, -2.24%] | +2.78% | 1,513 | 481 |
| total | 7,186 / 1,133 | 83.04% | -4.42% [-6.18%, -2.75%] | +2.14% | 5,547 | 1,144 |

## Earlier development and ESPN context

On the 2025–26 native CBB winner development replay, 4,126 games / 7,977 contract rows had earlier-month blend training. Model / midpoint / blend Brier = 0.19281 / 0.18564 / 0.18609; log loss = 0.56560 / 0.54438 / 0.54541. At 1¢ the blend selected 440 contracts across 276 games and returned -7.43% [-13.73%, -0.72%]. This was development, not an untouched holdout.

The next table uses retrospective provider-labeled ESPN closes, with the book margin removed where both prices exist. It is context only, **not a Kalshi economic test**. The 2023–24 portion starts in December because earlier games warm up the monthly fit. CFB line data lack verified close timestamps and both-side prices, so the separate CFB table compares models at the observed line without pretending to know the market probability.

| CBB 2023–26 context | Games | V1 Brier / LL | V2 Brier / LL | ESPN no-vig Brier / LL |
|---|---:|---|---|---|
| winner | 15,524 | 0.18889 / 0.55854 | 0.18876 / 0.55700 | 0.17946 / 0.53128 |
| spread | 15,829 | 0.26876 / 0.73554 | 0.26774 / 0.73356 | 0.24995 / 0.69304 |
| total | 15,856 | 0.25896 / 0.71217 | 0.25682 / 0.70777 | 0.24997 / 0.69309 |

| CFB 2023–25 context | Games | V1 Brier / LL | V2 Brier / LL | Market probability |
|---|---:|---|---|---|
| winner | 2,834 | 0.18304 / 0.54039 | 0.17316 / 0.51715 | unavailable |
| spread | 2,804 | 0.28017 / 0.77075 | 0.27275 / 0.74807 | unavailable |
| total | 2,805 | 0.25543 / 0.70734 | 0.25614 / 0.70897 | unavailable |

The fixed CFB rivalry ablation had 72 rivalry games; its winner Brier difference (without minus with rivalry) was -0.00546 [-0.02037, 0.00901], with Bonferroni-adjusted p = 1.00000. No rivalry market passed the correction. The new CBB form-age discovery used 484 early and 472 regular games: Brier-gap interaction -0.01385, 95% CI [-0.03155, 0.00329], p = 0.12033. It remains OPEN; see [claim and forward falsifier](PLAYBOOK_CLAIM.md).

## Earlier-season model-family diagnostics

The fixed Poisson GLM, Poisson XGBoost, Poisson LightGBM and equal-weight score-mean ensemble were refit on expanding earlier weeks/months. Below is log loss on development games; winner uses all eligible outcomes, while spreads and totals use available ESPN-derived lines. Counts, Brier, calibration, MAE, marginal Poisson count log scores and paired game-bootstrap intervals versus v1 are in [family_diagnostics.json](family_diagnostics.json). These are exposed context, not Kalshi returns, a bivariate count model, or a second 2026 test. Residual variance is estimated on the training fold and may be optimistic for tree models.

| Sport / market | Games | V1 | GLM | XGBoost | LightGBM | Ensemble |
|---|---:|---:|---:|---:|---:|---:|
| CFB winner | 2,834 | 0.54039 | 0.51121 | 0.53548 | 0.52498 | 0.51778 |
| CFB spread | 2,804 | 0.77075 | 0.75003 | 0.77156 | 0.76437 | 0.75521 |
| CFB total | 2,805 | 0.70734 | 0.70843 | 0.72286 | 0.71948 | 0.71234 |
| CBB winner | 12,592 | 0.50089 | 0.49481 | 0.52424 | 0.51372 | 0.50307 |
| CBB spread | 11,476 | 0.73315 | 0.72637 | 0.74496 | 0.73882 | 0.72974 |
| CBB total | 11,497 | 0.71448 | 0.70725 | 0.73691 | 0.72895 | 0.71989 |

The simpler GLM had the lowest development log loss in five of six cells; the existing CFB total baseline was lowest in the sixth. None of these post-replay diagnostics changes the fixed v2 choice or the NOT_GO decision.

## Leakage, promotion and next step

Feature-date and train-cutoff assertions passed for every emitted development and replay row; CBB updates after the whole day and CFB after the whole week. The independent feature code reads no Kalshi prices or same-game box inputs. Shuffled-label CBB winner log loss was 0.63857 vs base-rate 0.63622; the shuffled CFB ridge score forecast was 0.66906 vs 0.65254. A separate shuffled CFB logistic diagnostic was worse at 0.69725; it does not show spurious predictive gain but is not particularly close to base rate. The top-feature-drop trigger (>0.03 log-loss gain vs baseline) was not reached in the independent development comparisons. Price audit: 323,341 rows before start, zero duplicate ticker/horizon rows, and all T−24h/T−6h rows before their cutoffs. Tests: 32 existing CBB and research tests passed; see [test source](test_research.py).

Promotion requires a CONFIRMED preregistered claim with validation and a genuinely sealed, game-clustered holdout; a probability feature must improve both midpoint Brier and log loss with a 90% game-cluster interval excluding zero and at least 20 sealed games. Edge cells additionally need positive ROI at ask + rounded fee + 1¢, Bonferroni p < 0.0083, Brier better than ask and at least 20 games. None passes: the statistical comparisons above fail, CFB has no eligible earlier-season blend, and the required custody/holdout evidence is absent. The user also forbade commits, so no integration commit was made. No production wiring changed. The shared CBB inputs and an existing CFB source file changed independently during this research; the saved outputs and post-run hashes are recorded, and the CBB v1 OOS input values match the recorded feature panel, but a fully version-frozen source checkout was not available.

The first local freeze is [Nov 28](shadow/2026-11-28.json); a later separately frozen [v2 addendum](shadow/2026-11-28-v2.json) contains both v2 models. Neither is an R383 commitment. Run `python3 research/college_pregame_2026-11-28/predict_shadow.py --date YYYY-MM-DD` for today or tomorrow; it fetches missing public ESPN inputs into the content-addressed cache, refuses to overwrite an existing daily freeze, skips games already started, and reports omitted sports. The best next step is to commit future price-free forecasts to the R383 custody path before looking at the market, capture synchronized quote sizes, and grade a fresh forward sample. Continue the unfinished archive retrieval without presenting sportsbook prices or selected samples as Kalshi fills.
