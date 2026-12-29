# Engine R1 results

Plain-English summary

The frozen offline study evaluated all 25 registered primary tests.
0 tests passed every registered survivor condition.
Selections and thresholds follow the preregistration; no Odds API calls were made.
Returns use one unit per bet at the stated decimal price.
Confidence intervals resample entire games, with 5,000 draws.
One Benjamini–Hochberg adjustment covers all 25 primary tests.
Any survivors qualify only for forward paper evaluation, not direct promotion.
C1 gap-at-least-0.10 selections and E2 trust-blend selections had negative ROI in every sport.
Some outlier subsets were positive, but none met the full survivor rule.

| Test | N | Games | Hit | Implied | ROI [95% CI] | p | BH q | 2025+ N / ROI | Verdict |
|---|---:|---:|---:|---:|---|---:|---:|---|---|
| E3.nba.0.03 | 4032 | 1162 | 46.53% | 46.12% | 0.61% [-2.80%, 3.95%] | 0.3730 | 0.9477 | 1182 / -3.70% | NO GO |
| E3.nba.0.05 | 1579 | 798 | 44.59% | 44.61% | -0.38% [-5.72%, 4.82%] | 0.5680 | 0.9477 | 523 / -0.91% | NO GO |
| E3.nba.0.08 | 480 | 333 | 46.25% | 42.76% | 7.42% [-3.14%, 17.75%] | 0.0824 | 0.4458 | 187 / 0.74% | NO GO |
| E3.nhl.0.03 | 153 | 112 | 49.02% | 44.16% | 11.38% [-5.29%, 27.51%] | 0.0930 | 0.4458 | 94 / 13.43% | NO GO |
| E3.nhl.0.05 | 44 | 38 | 52.27% | 44.12% | 20.62% [-11.71%, 51.49%] | 0.1070 | 0.4458 | 30 / 19.85% | NO GO |
| E3.nhl.0.08 | 8 | 7 | 75.00% | 45.90% | 62.49% [-9.43%, 119.99%] | 0.0650 | 0.4458 | 6 / 77.65% | NO GO |
| E3.nfl.0.03 | 476 | 312 | 44.96% | 46.00% | -2.64% [-12.92%, 7.61%] | 0.7024 | 0.9655 | 120 / 3.46% | NO GO |
| E3.nfl.0.05 | 155 | 128 | 40.00% | 44.98% | -12.73% [-29.28%, 4.61%] | 0.9238 | 0.9960 | 36 / -13.75% | NO GO |
| E3.nfl.0.08 | 31 | 28 | 38.71% | 43.30% | -13.77% [-49.83%, 23.33%] | 0.7706 | 0.9655 | 15 / -12.45% | NO GO |
| E4.nba.0.03 | 1372 | 392 | 48.40% | 47.48% | -0.33% [-5.97%, 5.40%] | 0.5356 | 0.9477 | 1372 / -0.33% | NO GO |
| E4.nba.0.05 | 751 | 310 | 47.67% | 46.12% | 0.87% [-7.02%, 9.18%] | 0.4144 | 0.9477 | 751 / 0.87% | NO GO |
| E4.nba.0.08 | 344 | 187 | 47.09% | 44.16% | 4.54% [-7.87%, 16.91%] | 0.2352 | 0.8400 | 344 / 4.54% | NO GO |
| E4.nhl.0.03 | 49 | 42 | 75.51% | 63.45% | 19.06% [-1.84%, 37.33%] | 0.0368 | 0.4458 | 49 / 19.06% | NO GO |
| E4.nhl.0.05 | 19 | 18 | 68.42% | 63.32% | 8.10% [-27.45%, 41.15%] | 0.3210 | 0.9477 | 19 / 8.10% | NO GO |
| E4.nhl.0.08 | 2 | 2 | 50.00% | 60.72% | -15.52% [-100.00%, 68.97%] | 0.7476 | 0.9655 | 2 / -15.52% | NO GO |
| E1.nba | 9873 | 432 | 52.26% | 53.77% | -2.92% [-5.10%, -0.82%] | 0.9960 | 0.9960 | 9873 / -2.92% | NO GO |
| E2.nba | 18747 | 431 | 63.40% | 64.65% | -1.86% [-3.19%, -0.55%] | 0.9954 | 0.9960 | 18747 / -1.86% | NO GO |
| E5.nba | 1039 | 537 | 51.20% | 48.50% | 5.48% [-0.70%, 11.84%] | 0.0446 | 0.4458 | 391 / 4.39% | NO GO |
| E1.nhl | 1062 | 187 | 54.99% | 55.42% | -0.38% [-5.67%, 4.63%] | 0.5556 | 0.9477 | 1062 / -0.38% | NO GO |
| E2.nhl | 1603 | 188 | 57.33% | 58.98% | -2.87% [-6.54%, 0.84%] | 0.9346 | 0.9960 | 1603 / -2.87% | NO GO |
| E5.nhl | 37 | 30 | 48.65% | 46.84% | 1.93% [-35.98%, 38.37%] | 0.4672 | 0.9477 | 30 / 4.54% | NO GO |
| E1.nfl | 2528 | 195 | 53.12% | 53.24% | -0.41% [-4.77%, 3.84%] | 0.5686 | 0.9477 | 2528 / -0.41% | NO GO |
| E2.nfl | 2821 | 194 | 52.78% | 53.84% | -2.06% [-7.59%, 3.33%] | 0.7724 | 0.9655 | 2821 / -2.06% | NO GO |
| E5.nfl | 99 | 86 | 39.39% | 46.77% | -16.66% [-36.85%, 4.26%] | 0.9434 | 0.9960 | 47 / -11.14% | NO GO |
| E7.pooled | 1035 | 252 | 55.46% | 56.49% | -1.67% [-7.37%, 4.20%] | 0.7084 | 0.9655 | 868 / -0.76% | NO GO |

## E1 gap calibration

### nba.C1

| Gap | N | Model p | Hit | Market p | ROI |
|---|---:|---:|---:|---:|---:|
| [0.03,0.06) | 3537 | 57.31% | 54.54% | 52.84% | -3.12% |
| [0.06,0.10) | 4472 | 59.38% | 53.56% | 51.44% | -2.58% |
| [0.10,0.20) | 6472 | 64.64% | 51.84% | 50.48% | -3.98% |
| [0.20,inf) | 3401 | 79.55% | 53.07% | 50.13% | -0.90% |
### nba.C2

| Gap | N | Model p | Hit | Market p | ROI |
|---|---:|---:|---:|---:|---:|
| [0.03,0.06) | 1228 | 62.72% | 63.36% | 59.31% | 0.08% |
| [0.06,0.10) | 55 | 60.22% | 47.27% | 53.02% | -17.62% |
| [0.10,0.20) | 9 | 64.09% | 55.56% | 51.63% | 3.91% |
| [0.20,inf) | 1 | 69.62% | 0.00% | 46.69% | -100.00% |
### nhl.C1

| Gap | N | Model p | Hit | Market p | ROI |
|---|---:|---:|---:|---:|---:|
| [0.03,0.06) | 1174 | 60.66% | 58.69% | 56.22% | -2.34% |
| [0.06,0.10) | 1090 | 62.08% | 57.34% | 54.18% | -0.84% |
| [0.10,0.20) | 974 | 65.54% | 54.93% | 52.11% | -0.92% |
| [0.20,inf) | 88 | 71.42% | 55.68% | 48.87% | 5.63% |
### nhl.C2

| Gap | N | Model p | Hit | Market p | ROI |
|---|---:|---:|---:|---:|---:|
| [0.03,0.06) | 537 | 59.89% | 57.36% | 56.38% | -4.76% |
| [0.06,0.10) | 3 | 59.51% | 66.67% | 53.19% | 8.60% |
| [0.10,0.20) | 0 | — | — | — | — |
| [0.20,inf) | 0 | — | — | — | — |
### nfl.C1

| Gap | N | Model p | Hit | Market p | ROI |
|---|---:|---:|---:|---:|---:|
| [0.03,0.06) | 948 | 55.61% | 52.11% | 51.13% | -4.55% |
| [0.06,0.10) | 1184 | 58.50% | 52.79% | 50.58% | -2.02% |
| [0.10,0.20) | 1711 | 64.39% | 53.30% | 50.20% | -0.41% |
| [0.20,inf) | 817 | 77.45% | 52.75% | 49.41% | -0.39% |
### nfl.C2

| Gap | N | Model p | Hit | Market p | ROI |
|---|---:|---:|---:|---:|---:|
| [0.03,0.06) | 152 | 53.79% | 46.71% | 50.03% | -12.14% |
| [0.06,0.10) | 21 | 57.61% | 47.62% | 50.30% | -11.37% |
| [0.10,0.20) | 21 | 65.54% | 61.90% | 49.62% | 17.04% |
| [0.20,inf) | 0 | — | — | — | — |

## E2 fitted weights and proper scores

Gap buckets 0–4 use cutpoints .03, .06, .10, .20 on the C1-selected side. Bucket 0 includes negative gaps. Empty secondary cells use weight zero. Beta calibration is pooled within sport after per-market trust fitting; both stages use secondary rows only. These conventions resolve details not specified by the frozen text.

| Sport / market / bucket | Weight |
|---|---:|
| nba / player_assists|0 | 0.000000 |
| nba / player_assists|1 | 0.036037 |
| nba / player_assists|2 | 0.122322 |
| nba / player_assists|3 | 0.064952 |
| nba / player_assists|4 | 0.125751 |
| nba / player_points|0 | 0.000000 |
| nba / player_points|1 | 0.263751 |
| nba / player_points|2 | 0.333617 |
| nba / player_points|3 | 0.027749 |
| nba / player_points|4 | 0.000923 |
| nba / player_rebounds|0 | 0.165273 |
| nba / player_rebounds|1 | 0.402084 |
| nba / player_rebounds|2 | 0.415745 |
| nba / player_rebounds|3 | 0.253506 |
| nba / player_rebounds|4 | 0.000000 |
| nba / player_threes|0 | 0.000000 |
| nba / player_threes|1 | 0.142604 |
| nba / player_threes|2 | 0.229572 |
| nba / player_threes|3 | 0.000000 |
| nba / player_threes|4 | 0.021319 |
| nhl / player_points|0 | 0.304376 |
| nhl / player_points|1 | 0.000000 |
| nhl / player_points|2 | 0.940967 |
| nhl / player_points|3 | 0.299557 |
| nhl / player_points|4 | 0.029166 |
| nhl / player_shots_on_goal|0 | 0.273713 |
| nhl / player_shots_on_goal|1 | 0.685109 |
| nhl / player_shots_on_goal|2 | 0.482112 |
| nhl / player_shots_on_goal|3 | 0.156097 |
| nhl / player_shots_on_goal|4 | 0.703352 |
| nfl / player_reception_yds|0 | 0.691159 |
| nfl / player_reception_yds|1 | 0.745097 |
| nfl / player_reception_yds|2 | 0.189927 |
| nfl / player_reception_yds|3 | 0.000000 |
| nfl / player_reception_yds|4 | 0.009861 |
| nfl / player_receptions|0 | 0.000000 |
| nfl / player_receptions|1 | 0.000000 |
| nfl / player_receptions|2 | 0.000000 |
| nfl / player_receptions|3 | 0.000000 |
| nfl / player_receptions|4 | 0.056557 |
| nfl / player_rush_yds|0 | 0.000000 |
| nfl / player_rush_yds|1 | 0.022290 |
| nfl / player_rush_yds|2 | 0.000000 |
| nfl / player_rush_yds|3 | 0.005195 |
| nfl / player_rush_yds|4 | 0.151109 |

nba beta coefficients: [1.092019775356299, 1.0535532574671294, -0.018907293463834806]; secondary N=36843.


nhl beta coefficients: [1.1785224059216568, 0.537705326623758, 0.4475264220885579]; secondary N=3035.


nfl beta coefficients: [0.9253575689847352, 1.1365861790805094, -0.16739697593773523]; secondary N=13825.


Delta log loss is model minus market; negative favors the blend.

| Sport | N | Delta log loss | 95% CI |
|---|---:|---:|---|
| nba | 43754 | -0.0005654648713100363 | [-0.0013031124170569638, 0.00017591970781993593] |
| nhl | 7240 | 0.0008940488150800621 | [-0.0006252621974123912, 0.0024192748224537647] |
| nfl | 14584 | -0.00018893928379287714 | [-0.001484172048852465, 0.0010722304115301287] |

## E3 median-price control (descriptive)

| Test | N | Control ROI |
|---|---:|---:|
| E3.nba.0.03 | 4032 | -9.71% |
| E3.nba.0.05 | 1579 | -12.74% |
| E3.nba.0.08 | 480 | -9.52% |
| E3.nhl.0.03 | 153 | 0.79% |
| E3.nhl.0.05 | 44 | 6.68% |
| E3.nhl.0.08 | 8 | 39.26% |
| E3.nfl.0.03 | 476 | -11.84% |
| E3.nfl.0.05 | 155 | -22.53% |
| E3.nfl.0.08 | 31 | -26.28% |

## E3 selected-book breakdown (descriptive)

| Test / book | N | ROI |
|---|---:|---:|
| E3.nba.0.03 / betmgm | 701 | -4.35% |
| E3.nba.0.03 / betonlineag | 276 | 8.03% |
| E3.nba.0.03 / betrivers | 678 | 4.17% |
| E3.nba.0.03 / bovada | 656 | -0.36% |
| E3.nba.0.03 / draftkings | 356 | -1.10% |
| E3.nba.0.03 / fanatics | 4 | -5.00% |
| E3.nba.0.03 / fanduel | 1044 | 0.26% |
| E3.nba.0.03 / mybookieag | 34 | 21.15% |
| E3.nba.0.03 / pointsbetus | 31 | -12.70% |
| E3.nba.0.03 / unibet_us | 35 | 14.25% |
| E3.nba.0.03 / williamhill_us | 211 | -0.04% |
| E3.nba.0.03 / wynnbet | 6 | 1.83% |
| E3.nba.0.05 / betmgm | 252 | -15.34% |
| E3.nba.0.05 / betonlineag | 88 | 8.02% |
| E3.nba.0.05 / betrivers | 297 | 12.82% |
| E3.nba.0.05 / bovada | 368 | -0.26% |
| E3.nba.0.05 / draftkings | 115 | -3.74% |
| E3.nba.0.05 / fanatics | 2 | -100.00% |
| E3.nba.0.05 / fanduel | 332 | -0.14% |
| E3.nba.0.05 / mybookieag | 18 | 25.06% |
| E3.nba.0.05 / pointsbetus | 12 | -30.76% |
| E3.nba.0.05 / unibet_us | 23 | -0.07% |
| E3.nba.0.05 / williamhill_us | 70 | -11.02% |
| E3.nba.0.05 / wynnbet | 2 | 104.48% |
| E3.nba.0.08 / betmgm | 51 | -14.53% |
| E3.nba.0.08 / betonlineag | 15 | 63.20% |
| E3.nba.0.08 / betrivers | 115 | 14.38% |
| E3.nba.0.08 / bovada | 165 | 4.24% |
| E3.nba.0.08 / draftkings | 23 | 17.31% |
| E3.nba.0.08 / fanatics | 1 | -100.00% |
| E3.nba.0.08 / fanduel | 69 | 3.87% |
| E3.nba.0.08 / mybookieag | 10 | 23.59% |
| E3.nba.0.08 / pointsbetus | 3 | -100.00% |
| E3.nba.0.08 / unibet_us | 11 | 27.00% |
| E3.nba.0.08 / williamhill_us | 16 | 5.00% |
| E3.nba.0.08 / wynnbet | 1 | 122.00% |
| E3.nhl.0.03 / betmgm | 10 | 31.70% |
| E3.nhl.0.03 / betonlineag | 32 | 11.79% |
| E3.nhl.0.03 / betrivers | 22 | 5.55% |
| E3.nhl.0.03 / bovada | 18 | 60.99% |
| E3.nhl.0.03 / draftkings | 19 | 24.64% |
| E3.nhl.0.03 / fanduel | 49 | -21.70% |
| E3.nhl.0.03 / williamhill_us | 3 | 140.67% |
| E3.nhl.0.05 / betmgm | 4 | 3.75% |
| E3.nhl.0.05 / betonlineag | 9 | 25.70% |
| E3.nhl.0.05 / betrivers | 6 | -27.50% |
| E3.nhl.0.05 / bovada | 3 | -25.00% |
| E3.nhl.0.05 / draftkings | 7 | 53.74% |
| E3.nhl.0.05 / fanduel | 14 | 26.07% |
| E3.nhl.0.05 / williamhill_us | 1 | 160.00% |
| E3.nhl.0.08 / betonlineag | 1 | 134.00% |
| E3.nhl.0.08 / draftkings | 3 | 111.97% |
| E3.nhl.0.08 / fanduel | 4 | 7.50% |
| E3.nfl.0.03 / barstool | 3 | 40.00% |
| E3.nfl.0.03 / betmgm | 67 | 3.79% |
| E3.nfl.0.03 / betonlineag | 71 | -0.95% |
| E3.nfl.0.03 / betrivers | 43 | -15.53% |
| E3.nfl.0.03 / bovada | 129 | -6.58% |
| E3.nfl.0.03 / draftkings | 35 | 4.57% |
| E3.nfl.0.03 / fanatics | 9 | -0.56% |
| E3.nfl.0.03 / fanduel | 71 | -11.01% |
| E3.nfl.0.03 / pointsbetus | 2 | 10.00% |
| E3.nfl.0.03 / williamhill_us | 46 | 12.10% |
| E3.nfl.0.05 / betmgm | 22 | -9.95% |
| E3.nfl.0.05 / betonlineag | 25 | -15.42% |
| E3.nfl.0.05 / betrivers | 12 | 8.75% |
| E3.nfl.0.05 / bovada | 54 | -18.85% |
| E3.nfl.0.05 / draftkings | 9 | -7.44% |
| E3.nfl.0.05 / fanatics | 2 | -100.00% |
| E3.nfl.0.05 / fanduel | 17 | -3.05% |
| E3.nfl.0.05 / williamhill_us | 14 | -9.79% |
| E3.nfl.0.08 / betmgm | 7 | -39.29% |
| E3.nfl.0.08 / betonlineag | 2 | 7.50% |
| E3.nfl.0.08 / betrivers | 5 | 6.00% |
| E3.nfl.0.08 / bovada | 12 | 7.52% |
| E3.nfl.0.08 / draftkings | 1 | -100.00% |
| E3.nfl.0.08 / fanatics | 1 | -100.00% |
| E3.nfl.0.08 / fanduel | 2 | -100.00% |
| E3.nfl.0.08 / williamhill_us | 1 | 113.00% |

## Coverage and protocol notes

{
  "E4.nba": {
    "eligible_quotes": 21099,
    "missing_dispersion_quotes": 0
  },
  "E4.nhl": {
    "eligible_quotes": 494,
    "missing_dispersion_quotes": 0
  },
  "E7": {
    "nba": {
      "stable_book_series": 11752,
      "joined_contracts": 3394,
      "bets": 534
    },
    "nhl": {
      "stable_book_series": 7073,
      "joined_contracts": 1660,
      "bets": 95
    },
    "nfl": {
      "stable_book_series": 14754,
      "joined_contracts": 4806,
      "bets": 406
    }
  }
}

E4 uses the frozen artifact without refitting; missing parameter keys are skipped and counted above. E7 medians use books with distinct earliest/latest eligible snapshots and unchanged strike; prices use those books at the selected strike. E6 was optional and was not computed.

Every test’s season breakdown and the exact E2 primary forecasts are retained in r1_results.json. NBA/NHL seasons use year minus (month < 7); NFL seasons use game ID. Forecast hashes and fit parameters are stored in the append-only registry.
