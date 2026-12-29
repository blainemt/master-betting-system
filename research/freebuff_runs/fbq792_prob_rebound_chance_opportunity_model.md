# FBQ-792: NBA rebound-chance opportunity model for high-rung NO legs

- As of: 2026-12-27T00:51:52.587940-05:00
- Primary model: `CHANCE_RESID_CREATIVE`
- Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)
- Edge cells: []; deployable-fix cells: []
- Coverage gate: True (quote_et_dates=26, quote_unique_legs=69646, featured_et_dates=17, featured_tickers=3992)

## Verdict and counterargument
The model is graded as **NO EDGE**. Hist score/ROI gate by population: `{"F1": {"all": false, "high_opp": false, "high_rung": false, "high_rung_high_opp": false, "no_35_70": false, "no_high": false, "no_high_35_70": false, "no_high_opp": false}, "F2": {"all": false, "high_opp": false, "high_rung": false, "high_rung_high_opp": false, "no_35_70": false, "no_high": false, "no_high_35_70": false, "no_high_opp": false}}`, `{"F1": {"all": false, "high_opp": false, "high_rung": false, "high_rung_high_opp": false, "no_35_70": false, "no_high": false, "no_high_35_70": false, "no_high_opp": false}, "F2": {"all": false, "high_opp": false, "high_rung": false, "high_rung_high_opp": false, "no_35_70": false, "no_high": false, "no_high_35_70": false, "no_high_opp": false}}`; F3 score/ROI gate: `{"all": false, "high_opp": false, "high_rung": false, "high_rung_high_opp": false, "no_35_70": false, "no_high": false, "no_high_35_70": false, "no_high_opp": false}`, `{"all": false, "high_opp": false, "high_rung": false, "high_rung_high_opp": false, "no_35_70": false, "no_high": false, "no_high_35_70": false, "no_high_opp": false}`. Strongest counterargument (first): the missed-shot pool was already used in FBQ-674 (OREB/DREB decomposition, NO EDGE) and FBQ-662 (contested-rebound cannibalization, NO EDGE); the only new content here is the NO-side high-rung tail, teammate absence and the chance-share split. That content adds nothing that survives walk-forward multiplicity (pass_bh=0 of 751 tests), and even a calibrated chance model loses to the negotiable Kalshi ask: only exact ceil taker-fee ROI with gid/date cluster CIs and BH q<=0.05 counts.

## Data, splits and guardrails
- F1 2023-24→2024-25; F2 2023-24+2024-25→2025-26; F3 box fit <2026-12-01, test Dec-2026 KXNBAREB entry quotes. Nov 28-29 excluded.
- Historical market: real-vig consensus_main fair (never translated_main_fair). F3 market: Kalshi mid; ROI uses real ask + exact ceil taker fee.
- Features strictly prior: rolling 10-game means/stds and prior-game roster transitions; F3 uses latest prior box state < game date (box through 2026-12-23).
- Coverage: {"entry_rows_resolved": 7989, "featured_et_dates": 17, "featured_rows": 3992, "featured_tickers": 3992, "quote_et_dates": 26, "quote_kxnbareb_rows": 261398, "quote_kxnbareb_tickers": 6790, "quote_unique_legs": 69646}
- High-opportunity definition: `opp_miss_e>=47.0 & pace_game>=112.0 & (teammate_out_prev>0 or freed_reb_share>=0.10)`.

## Primary-model OOS metrics
| Fold | Pop | n | dBrier | dLogLoss | p_Brier | p_LL | ROI | n_bets | ROI CI(gid) | p_ROI<=0 |
|---|---|---|---|---|---|---|---|---|---|---|
| F1 | all | 6386 | 0.00157 | 0.00323 | 0.9990 | 0.9990 | -0.0833 | 873 | [-0.1395, -0.0280] | 0.9990 |
| F1 | no_high | 5552 | 0.00085 | 0.00170 | 0.9930 | 0.9925 | -0.1041 | 229 | [-0.2212, 0.0181] | 0.9600 |
| F1 | high_rung | 834 | 0.00643 | 0.01343 | 0.9750 | 0.9750 | -0.0763 | 644 | [-0.1406, -0.0090] | 0.9885 |
| F1 | high_opp | 1562 | 0.00319 | 0.00655 | 0.9970 | 0.9970 | -0.1682 | 209 | [-0.2835, -0.0516] | 0.9970 |
| F1 | no_35_70 | 6383 | 0.00157 | 0.00322 | 0.9995 | 0.9990 | -0.0833 | 873 | [-0.1433, -0.0288] | 0.9990 |
| F1 | no_high_35_70 | 5549 | 0.00084 | 0.00168 | 0.9920 | 0.9920 | -0.1041 | 229 | [-0.2271, 0.0134] | 0.9565 |
| F1 | no_high_opp | 4188 | 0.00075 | 0.00151 | 0.9610 | 0.9600 | -0.0824 | 179 | [-0.2337, 0.0732] | 0.8471 |
| F1 | high_rung_high_opp | 198 | 0.01725 | 0.03603 | 0.9870 | 0.9870 | -0.1648 | 159 | [-0.2932, -0.0245] | 0.9900 |
| F2 | all | 6115 | 0.00063 | 0.00127 | 0.9645 | 0.9590 | -0.0594 | 197 | [-0.1824, 0.0719] | 0.8316 |
| F2 | no_high | 5437 | 0.00056 | 0.00112 | 0.9670 | 0.9635 | -0.0465 | 79 | [-0.2435, 0.1463] | 0.6957 |
| F2 | high_rung | 678 | 0.00124 | 0.00254 | 0.7361 | 0.7321 | -0.0678 | 118 | [-0.2338, 0.1067] | 0.7776 |
| F2 | high_opp | 2148 | 0.00081 | 0.00164 | 0.9050 | 0.9035 | -0.0314 | 88 | [-0.1992, 0.1372] | 0.6527 |
| F2 | no_35_70 | 6114 | 0.00064 | 0.00128 | 0.9600 | 0.9570 | -0.0594 | 197 | [-0.1921, 0.0751] | 0.8191 |
| F2 | no_high_35_70 | 5436 | 0.00056 | 0.00112 | 0.9590 | 0.9555 | -0.0465 | 79 | [-0.2463, 0.1462] | 0.6852 |
| F2 | no_high_opp | 3559 | 0.00034 | 0.00068 | 0.8091 | 0.8066 | -0.1022 | 40 | [-0.3858, 0.1952] | 0.7601 |
| F2 | high_rung_high_opp | 270 | -0.00026 | -0.00045 | 0.4883 | 0.4933 | -0.0643 | 49 | [-0.3124, 0.1743] | 0.6992 |
| F3 | all | 3992 | 0.00031 | 0.00169 | 0.8246 | 0.9055 | -0.0147 | 1455 | [-0.0408, 0.0105] | 0.9035 |
| F3 | no_high | 1898 | 0.00004 | -0.00016 | 0.5542 | 0.4483 | -0.0243 | 219 | [-0.0837, 0.0372] | 0.8001 |
| F3 | high_rung | 2094 | 0.00056 | 0.00337 | 0.8356 | 0.9615 | -0.0130 | 1236 | [-0.0411, 0.0160] | 0.8451 |
| F3 | high_opp | 555 | 0.00084 | 0.00248 | 0.7601 | 0.7196 | -0.0255 | 198 | [-0.0966, 0.0506] | 0.7641 |
| F3 | no_35_70 | 324 | 0.00038 | 0.00074 | 0.5722 | 0.5642 | -0.0109 | 160 | [-0.1407, 0.1064] | 0.5837 |
| F3 | no_high_35_70 | 153 | 0.00215 | 0.00467 | 0.8771 | 0.8741 | -0.1144 | 24 | [-0.4445, 0.1747] | 0.7691 |
| F3 | no_high_opp | 1630 | 0.00001 | -0.00012 | 0.5027 | 0.4523 | -0.0299 | 179 | [-0.1068, 0.0459] | 0.7906 |
| F3 | high_rung_high_opp | 287 | 0.00146 | 0.00519 | 0.7806 | 0.7471 | -0.0318 | 158 | [-0.1359, 0.0670] | 0.7581 |

## Stakes and P&L (USD, 1 contract per bet, stake = ask + exact ceil taker fee)
| Fold | Pop | n_bets | n_dates | Stake$ (ask+fee) | P&L$ (post-fee) | ROI |
|---|---|---|---|---|---|---|
| F1 | all | 873 | 153 | 496.35 | -41.35 | -0.0833 |
| F1 | no_high | 229 | 100 | 125.01 | -13.01 | -0.1041 |
| F1 | high_rung | 644 | 146 | 371.34 | -28.34 | -0.0763 |
| F1 | high_opp | 209 | 75 | 119.02 | -20.02 | -0.1682 |
| F1 | no_35_70 | 873 | 153 | 496.35 | -41.35 | -0.0833 |
| F1 | no_high_35_70 | 229 | 100 | 125.01 | -13.01 | -0.1041 |
| F1 | no_high_opp | 179 | 86 | 96.99 | -7.99 | -0.0824 |
| F1 | high_rung_high_opp | 159 | 69 | 91.00 | -15.00 | -0.1648 |
| F2 | all | 197 | 94 | 111.63 | -6.63 | -0.0594 |
| F2 | no_high | 79 | 48 | 44.05 | -2.05 | -0.0465 |
| F2 | high_rung | 118 | 68 | 67.58 | -4.58 | -0.0678 |
| F2 | high_opp | 88 | 49 | 49.56 | -1.56 | -0.0314 |
| F2 | no_35_70 | 197 | 94 | 111.63 | -6.63 | -0.0594 |
| F2 | no_high_35_70 | 79 | 48 | 44.05 | -2.05 | -0.0465 |
| F2 | no_high_opp | 40 | 31 | 22.28 | -2.28 | -0.1022 |
| F2 | high_rung_high_opp | 49 | 33 | 27.79 | -1.79 | -0.0643 |
| F3 | all | 1455 | 17 | 1198.60 | -17.60 | -0.0147 |
| F3 | no_high | 219 | 17 | 175.26 | -4.26 | -0.0243 |
| F3 | high_rung | 1236 | 17 | 1023.34 | -13.34 | -0.0130 |
| F3 | high_opp | 198 | 12 | 165.21 | -4.21 | -0.0255 |
| F3 | no_35_70 | 160 | 17 | 105.15 | -1.15 | -0.0109 |
| F3 | no_high_35_70 | 24 | 10 | 14.68 | -1.68 | -0.1144 |
| F3 | no_high_opp | 179 | 17 | 142.26 | -4.26 | -0.0299 |
| F3 | high_rung_high_opp | 158 | 12 | 132.21 | -4.21 | -0.0318 |
- F3 frozen evaluator (YES canonical, flat $1/leg notional): capital=$3992.00; pre-fee P&L=$-86.04; taker fees=$176.21; post-fee P&L=$-262.25; post-fee ROI=-0.0629.

## H1 gaps (NO hit minus market NO, cluster bootstrap)
| Fold | Cell | n | mean gap | CI(gid) | CI(date) | p(mean>=0) |
|---|---|---|---|---|---|---|
| F1 | high_rung | 834 | 0.01494 | [-0.0180, 0.0480] | [-0.0190, 0.0479] | 0.82159 |
| F1 | high_rung_high_opp | 198 | -0.01219 | [-0.0812, 0.0572] | [-0.0823, 0.0661] | 0.38781 |
| F1 | high_rung_no_high_opp | 636 | 0.02338 | [-0.0139, 0.0627] | [-0.0139, 0.0599] | 0.89055 |
| F1 | no_high | 5552 | 0.00908 | [-0.0020, 0.0214] | [-0.0025, 0.0209] | 0.94003 |
| F1 | high_opp | 1562 | -0.00716 | [-0.0294, 0.0145] | [-0.0286, 0.0150] | 0.26737 |
| F2 | high_rung | 678 | 0.03972 | [0.0008, 0.0780] | [0.0002, 0.0792] | 0.97651 |
| F2 | high_rung_high_opp | 270 | 0.04674 | [-0.0177, 0.1084] | [-0.0151, 0.1056] | 0.92854 |
| F2 | high_rung_no_high_opp | 408 | 0.03507 | [-0.0177, 0.0849] | [-0.0171, 0.0826] | 0.91304 |
| F2 | no_high | 5437 | 0.01231 | [-0.0009, 0.0257] | [-0.0012, 0.0254] | 0.96602 |
| F2 | high_opp | 2148 | 0.02379 | [0.0040, 0.0432] | [0.0033, 0.0444] | 0.99150 |
| F3 | high_rung | 2094 | 0.00724 | [-0.0107, 0.0253] | [-0.0091, 0.0194] | 0.82959 |
| F3 | high_rung_high_opp | 287 | -0.00080 | [-0.0656, 0.0548] | [-0.0586, 0.0479] | 0.49175 |
| F3 | high_rung_no_high_opp | 1807 | 0.00851 | [-0.0087, 0.0259] | [-0.0111, 0.0209] | 0.84808 |
| F3 | no_high | 1898 | 0.00737 | [-0.0100, 0.0244] | [-0.0068, 0.0216] | 0.83308 |
| F3 | high_opp | 555 | 0.00704 | [-0.0378, 0.0501] | [-0.0322, 0.0372] | 0.65217 |

## H2 comparisons (chance model vs season/FFT baselines)
| Fold | Candidate | Base | Pop | n | dBrier | dLogLoss | p_Brier | p_LL |
|---|---|---|---|---|---|---|---|---|
| F2 | CHANCE_NB2 | SEASON_AVG_NB2 | all | 6115 | 0.00324 | 0.00551 | 1.0000 | 0.9860 |
| F2 | CHANCE_NB2 | SEASON_AVG_NB2 | no_high | 5437 | 0.00466 | 0.01042 | 1.0000 | 1.0000 |
| F2 | CHANCE_NB2 | SEASON_AVG_NB2 | no_high_opp | 3559 | 0.00629 | 0.01422 | 1.0000 | 1.0000 |
| F2 | CHANCE_NB2 | SEASON_AVG_NB2 | high_rung_high_opp | 270 | -0.01528 | -0.05406 | 0.0085 | 0.0055 |
| F2 | CHANCE_NB2 | FBQ674_DECOMP | all | 6115 | 0.00137 | 0.00371 | 0.9635 | 0.9790 |
| F2 | CHANCE_NB2 | FBQ674_DECOMP | no_high | 5437 | 0.00128 | 0.00305 | 0.9435 | 0.9555 |
| F2 | CHANCE_NB2 | FBQ674_DECOMP | no_high_opp | 3559 | 0.00316 | 0.00757 | 0.9990 | 0.9995 |
| F2 | CHANCE_NB2 | FBQ674_DECOMP | high_rung_high_opp | 270 | -0.00069 | 0.00023 | 0.4148 | 0.5007 |
| F2 | CHANCE_NB2_FEAT | SEASON_AVG_NB2 | all | 6115 | -0.00141 | -0.00546 | 0.0650 | 0.0050 |
| F2 | CHANCE_NB2_FEAT | SEASON_AVG_NB2 | no_high | 5437 | -0.00062 | -0.00211 | 0.2544 | 0.1549 |
| F2 | CHANCE_NB2_FEAT | SEASON_AVG_NB2 | no_high_opp | 3559 | 0.00035 | -0.00008 | 0.6182 | 0.5017 |
| F2 | CHANCE_NB2_FEAT | SEASON_AVG_NB2 | high_rung_high_opp | 270 | -0.00600 | -0.02929 | 0.0910 | 0.0245 |
| F2 | CHANCE_NB2_FEAT | FBQ674_DECOMP | all | 6115 | -0.00328 | -0.00725 | 0.0015 | 0.0015 |
| F2 | CHANCE_NB2_FEAT | FBQ674_DECOMP | no_high | 5437 | -0.00401 | -0.00947 | 0.0015 | 0.0010 |
| F2 | CHANCE_NB2_FEAT | FBQ674_DECOMP | no_high_opp | 3559 | -0.00277 | -0.00673 | 0.0180 | 0.0090 |
| F2 | CHANCE_NB2_FEAT | FBQ674_DECOMP | high_rung_high_opp | 270 | 0.00859 | 0.02501 | 0.9760 | 0.9895 |
| F3 | CHANCE_NB2 | SEASON_AVG_NB2 | all | 3992 | 0.00285 | 0.00648 | 0.9975 | 0.9900 |
| F3 | CHANCE_NB2 | SEASON_AVG_NB2 | no_high | 1898 | 0.00849 | 0.02072 | 1.0000 | 1.0000 |
| F3 | CHANCE_NB2 | SEASON_AVG_NB2 | no_high_opp | 1630 | 0.00888 | 0.02167 | 1.0000 | 1.0000 |
| F3 | CHANCE_NB2 | SEASON_AVG_NB2 | high_rung_high_opp | 287 | -0.00048 | -0.00251 | 0.4393 | 0.4073 |
| F3 | CHANCE_NB2 | FBQ674_DECOMP | all | 3992 | 0.00344 | 0.00808 | 1.0000 | 1.0000 |
| F3 | CHANCE_NB2 | FBQ674_DECOMP | no_high | 1898 | 0.00800 | 0.01911 | 1.0000 | 1.0000 |
| F3 | CHANCE_NB2 | FBQ674_DECOMP | no_high_opp | 1630 | 0.00828 | 0.02003 | 1.0000 | 1.0000 |
| F3 | CHANCE_NB2 | FBQ674_DECOMP | high_rung_high_opp | 287 | 0.00198 | 0.00622 | 0.7676 | 0.7366 |
| F3 | CHANCE_NB2_FEAT | SEASON_AVG_NB2 | all | 3992 | -0.00209 | -0.00588 | 0.0010 | 0.0010 |
| F3 | CHANCE_NB2_FEAT | SEASON_AVG_NB2 | no_high | 1898 | -0.00174 | -0.00403 | 0.0320 | 0.0425 |
| F3 | CHANCE_NB2_FEAT | SEASON_AVG_NB2 | no_high_opp | 1630 | -0.00191 | -0.00446 | 0.0430 | 0.0450 |
| F3 | CHANCE_NB2_FEAT | SEASON_AVG_NB2 | high_rung_high_opp | 287 | -0.00324 | -0.00849 | 0.1174 | 0.1809 |
| F3 | CHANCE_NB2_FEAT | FBQ674_DECOMP | all | 3992 | -0.00149 | -0.00427 | 0.0440 | 0.0560 |
| F3 | CHANCE_NB2_FEAT | FBQ674_DECOMP | no_high | 1898 | -0.00223 | -0.00564 | 0.0240 | 0.0275 |
| F3 | CHANCE_NB2_FEAT | FBQ674_DECOMP | no_high_opp | 1630 | -0.00251 | -0.00610 | 0.0270 | 0.0320 |
| F3 | CHANCE_NB2_FEAT | FBQ674_DECOMP | high_rung_high_opp | 287 | -0.00078 | 0.00024 | 0.4038 | 0.5347 |

## Calibration (NO orientation, F3 primary / all)
| Model | Pop | n | ECE_NO | Brier_NO | LogLoss_NO | mean_p_NO | hit_NO |
|---|---|---|---|---|---|---|---|
| SEASON_AVG_NB2 | all | 3992 | 0.0430 | 0.1423 | 0.4530 | 0.5741 | 0.5676 |
| SEASON_AVG_NB2 | no_high | 1898 | 0.0621 | 0.1556 | 0.4842 | 0.2932 | 0.2624 |
| SEASON_AVG_NB2 | high_rung | 2094 | 0.0257 | 0.1302 | 0.4248 | 0.8287 | 0.8443 |
| SEASON_AVG_NB2 | high_opp | 555 | 0.0544 | 0.1445 | 0.4610 | 0.5663 | 0.5730 |
| SEASON_AVG_NB2 | no_35_70 | 324 | 0.0890 | 0.2416 | 0.6845 | 0.6521 | 0.6265 |
| SEASON_AVG_NB2 | no_high_35_70 | 153 | 0.0875 | 0.2457 | 0.6861 | 0.5358 | 0.5948 |
| SEASON_AVG_NB2 | no_high_opp | 1630 | 0.0617 | 0.1553 | 0.4834 | 0.2929 | 0.2589 |
| SEASON_AVG_NB2 | high_rung_high_opp | 287 | 0.0404 | 0.1324 | 0.4345 | 0.8198 | 0.8432 |
| FBQ674_DECOMP | all | 3992 | 0.0427 | 0.1417 | 0.4514 | 0.5865 | 0.5676 |
| FBQ674_DECOMP | no_high | 1898 | 0.0582 | 0.1561 | 0.4858 | 0.2923 | 0.2624 |
| FBQ674_DECOMP | high_rung | 2094 | 0.0309 | 0.1286 | 0.4202 | 0.8531 | 0.8443 |
| FBQ674_DECOMP | high_opp | 555 | 0.0438 | 0.1432 | 0.4572 | 0.5781 | 0.5730 |
| FBQ674_DECOMP | no_35_70 | 324 | 0.1045 | 0.2424 | 0.6854 | 0.6647 | 0.6265 |
| FBQ674_DECOMP | no_high_35_70 | 153 | 0.0977 | 0.2454 | 0.6859 | 0.5478 | 0.5948 |
| FBQ674_DECOMP | no_high_opp | 1630 | 0.0552 | 0.1559 | 0.4850 | 0.2923 | 0.2589 |
| FBQ674_DECOMP | high_rung_high_opp | 287 | 0.0174 | 0.1299 | 0.4258 | 0.8449 | 0.8432 |
| CHANCE_NB2 | all | 3992 | 0.0483 | 0.1451 | 0.4595 | 0.6066 | 0.5676 |
| CHANCE_NB2 | no_high | 1898 | 0.0885 | 0.1641 | 0.5050 | 0.3339 | 0.2624 |
| CHANCE_NB2 | high_rung | 2094 | 0.0202 | 0.1279 | 0.4183 | 0.8537 | 0.8443 |
| CHANCE_NB2 | high_opp | 555 | 0.0526 | 0.1472 | 0.4670 | 0.5923 | 0.5730 |
| CHANCE_NB2 | no_35_70 | 324 | 0.1144 | 0.2423 | 0.6858 | 0.6856 | 0.6265 |
| CHANCE_NB2 | no_high_35_70 | 153 | 0.1300 | 0.2468 | 0.6917 | 0.5765 | 0.5948 |
| CHANCE_NB2 | no_high_opp | 1630 | 0.0951 | 0.1642 | 0.5050 | 0.3348 | 0.2589 |
| CHANCE_NB2 | high_rung_high_opp | 287 | 0.0310 | 0.1319 | 0.4320 | 0.8387 | 0.8432 |
| CHANCE_NB2_FEAT | all | 3992 | 0.0337 | 0.1402 | 0.4472 | 0.5714 | 0.5676 |
| CHANCE_NB2_FEAT | no_high | 1898 | 0.0560 | 0.1539 | 0.4802 | 0.2880 | 0.2624 |
| CHANCE_NB2_FEAT | high_rung | 2094 | 0.0171 | 0.1278 | 0.4172 | 0.8283 | 0.8443 |
| CHANCE_NB2_FEAT | high_opp | 555 | 0.0397 | 0.1425 | 0.4560 | 0.5658 | 0.5730 |
| CHANCE_NB2_FEAT | no_35_70 | 324 | 0.0802 | 0.2372 | 0.6720 | 0.6568 | 0.6265 |
| CHANCE_NB2_FEAT | no_high_35_70 | 153 | 0.0789 | 0.2456 | 0.6863 | 0.5483 | 0.5948 |
| CHANCE_NB2_FEAT | no_high_opp | 1630 | 0.0564 | 0.1534 | 0.4789 | 0.2877 | 0.2589 |
| CHANCE_NB2_FEAT | high_rung_high_opp | 287 | 0.0400 | 0.1291 | 0.4260 | 0.8236 | 0.8432 |
| CHANCE_PLATT | all | 3992 | 0.2445 | 0.2001 | 0.5917 | 0.5305 | 0.5676 |
| CHANCE_PLATT | no_high | 1898 | 0.2452 | 0.2137 | 0.6198 | 0.4534 | 0.2624 |
| CHANCE_PLATT | high_rung | 2094 | 0.2439 | 0.1877 | 0.5663 | 0.6004 | 0.8443 |
| CHANCE_PLATT | high_opp | 555 | 0.2408 | 0.2016 | 0.5950 | 0.5284 | 0.5730 |
| CHANCE_PLATT | no_35_70 | 324 | 0.0789 | 0.2360 | 0.6650 | 0.5476 | 0.6265 |
| CHANCE_PLATT | no_high_35_70 | 153 | 0.0746 | 0.2424 | 0.6780 | 0.5202 | 0.5948 |
| CHANCE_PLATT | no_high_opp | 1630 | 0.2466 | 0.2136 | 0.6196 | 0.4533 | 0.2589 |
| CHANCE_PLATT | high_rung_high_opp | 287 | 0.2451 | 0.1899 | 0.5708 | 0.5981 | 0.8432 |
| CHANCE_RESID_CORE | all | 3992 | 0.0169 | 0.1337 | 0.4290 | 0.5694 | 0.5676 |
| CHANCE_RESID_CORE | no_high | 1898 | 0.0196 | 0.1437 | 0.4536 | 0.2475 | 0.2624 |
| CHANCE_RESID_CORE | high_rung | 2094 | 0.0178 | 0.1245 | 0.4067 | 0.8612 | 0.8443 |
| CHANCE_RESID_CORE | high_opp | 555 | 0.0265 | 0.1332 | 0.4284 | 0.5734 | 0.5730 |
| CHANCE_RESID_CORE | no_35_70 | 324 | 0.0149 | 0.2255 | 0.6430 | 0.6276 | 0.6265 |
| CHANCE_RESID_CORE | no_high_35_70 | 153 | 0.0440 | 0.2251 | 0.6424 | 0.5755 | 0.5948 |
| CHANCE_RESID_CORE | no_high_opp | 1630 | 0.0201 | 0.1438 | 0.4532 | 0.2456 | 0.2589 |
| CHANCE_RESID_CORE | high_rung_high_opp | 287 | 0.0361 | 0.1236 | 0.4028 | 0.8664 | 0.8432 |
| CHANCE_RESID_STRUCT | all | 3992 | 0.0175 | 0.1338 | 0.4294 | 0.5720 | 0.5676 |
| CHANCE_RESID_STRUCT | no_high | 1898 | 0.0226 | 0.1438 | 0.4539 | 0.2500 | 0.2624 |
| CHANCE_RESID_STRUCT | high_rung | 2094 | 0.0210 | 0.1247 | 0.4072 | 0.8639 | 0.8443 |
| CHANCE_RESID_STRUCT | high_opp | 555 | 0.0268 | 0.1333 | 0.4286 | 0.5732 | 0.5730 |
| CHANCE_RESID_STRUCT | no_35_70 | 324 | 0.0214 | 0.2259 | 0.6440 | 0.6326 | 0.6265 |
| CHANCE_RESID_STRUCT | no_high_35_70 | 153 | 0.0489 | 0.2252 | 0.6427 | 0.5796 | 0.5948 |
| CHANCE_RESID_STRUCT | no_high_opp | 1630 | 0.0217 | 0.1438 | 0.4535 | 0.2485 | 0.2589 |
| CHANCE_RESID_STRUCT | high_rung_high_opp | 287 | 0.0307 | 0.1237 | 0.4027 | 0.8665 | 0.8432 |
| CHANCE_RESID_CREATIVE | all | 3992 | 0.0221 | 0.1340 | 0.4306 | 0.5735 | 0.5676 |
| CHANCE_RESID_CREATIVE | no_high | 1898 | 0.0242 | 0.1440 | 0.4545 | 0.2440 | 0.2624 |
| CHANCE_RESID_CREATIVE | high_rung | 2094 | 0.0290 | 0.1250 | 0.4090 | 0.8722 | 0.8443 |
| CHANCE_RESID_CREATIVE | high_opp | 555 | 0.0253 | 0.1338 | 0.4304 | 0.5751 | 0.5730 |
| CHANCE_RESID_CREATIVE | no_35_70 | 324 | 0.0316 | 0.2260 | 0.6441 | 0.6380 | 0.6265 |
| CHANCE_RESID_CREATIVE | no_high_35_70 | 153 | 0.0511 | 0.2261 | 0.6446 | 0.5792 | 0.5948 |
| CHANCE_RESID_CREATIVE | no_high_opp | 1630 | 0.0210 | 0.1441 | 0.4541 | 0.2426 | 0.2589 |
| CHANCE_RESID_CREATIVE | high_rung_high_opp | 287 | 0.0328 | 0.1244 | 0.4057 | 0.8760 | 0.8432 |

## Feature discovery (invented rebound-opportunity variables, F1/F2 walk-forward)
| Fold | Candidate | Pop | n | dBrier | dLogLoss | p_Brier | p_LL |
|---|---|---|---|---|---|---|---|
| F1 | cand_opp_long3_miss_vol | all | 6386 | 0.00062 | 0.00124 | 0.9460 | 0.9460 |
| F1 | cand_opp_long3_miss_vol | no_high | 5552 | 0.00070 | 0.00141 | 0.9535 | 0.9525 |
| F1 | cand_opp_long3_miss_vol | no_high_opp | 4188 | 0.00030 | 0.00062 | 0.7271 | 0.7286 |
| F1 | cand_opp_long3_miss_vol | high_rung_high_opp | 198 | 0.00234 | 0.00475 | 0.7871 | 0.7856 |
| F1 | cand_lineup_conc | all | 6386 | 0.00042 | 0.00084 | 0.8726 | 0.8701 |
| F1 | cand_lineup_conc | no_high | 5552 | 0.00045 | 0.00090 | 0.8821 | 0.8801 |
| F1 | cand_lineup_conc | no_high_opp | 4188 | 0.00012 | 0.00025 | 0.6052 | 0.6072 |
| F1 | cand_lineup_conc | high_rung_high_opp | 198 | 0.00212 | 0.00431 | 0.8346 | 0.8336 |
| F1 | cand_freed_reb_share_x_expo | all | 6386 | 0.00038 | 0.00076 | 0.8686 | 0.8671 |
| F1 | cand_freed_reb_share_x_expo | no_high | 5552 | 0.00042 | 0.00083 | 0.8706 | 0.8686 |
| F1 | cand_freed_reb_share_x_expo | no_high_opp | 4188 | 0.00014 | 0.00029 | 0.6132 | 0.6177 |
| F1 | cand_freed_reb_share_x_expo | high_rung_high_opp | 198 | 0.00155 | 0.00313 | 0.7481 | 0.7471 |
| F1 | cand_opp_miss_pace_dshare | all | 6386 | 0.00045 | 0.00091 | 0.9035 | 0.8986 |
| F1 | cand_opp_miss_pace_dshare | no_high | 5552 | 0.00050 | 0.00100 | 0.8991 | 0.9000 |
| F1 | cand_opp_miss_pace_dshare | no_high_opp | 4188 | 0.00014 | 0.00030 | 0.6397 | 0.6417 |
| F1 | cand_opp_miss_pace_dshare | high_rung_high_opp | 198 | 0.00181 | 0.00367 | 0.7546 | 0.7546 |
| F1 | cand_conv_x_linez | all | 6386 | 0.00034 | 0.00067 | 0.8061 | 0.7996 |
| F1 | cand_conv_x_linez | no_high | 5552 | -0.00006 | -0.00014 | 0.4343 | 0.4313 |
| F1 | cand_conv_x_linez | no_high_opp | 4188 | -0.00040 | -0.00080 | 0.1964 | 0.1969 |
| F1 | cand_conv_x_linez | high_rung_high_opp | 198 | 0.00615 | 0.01255 | 0.9015 | 0.9020 |
| F2 | cand_opp_long3_miss_vol | all | 6115 | -0.00015 | -0.00031 | 0.2814 | 0.2799 |
| F2 | cand_opp_long3_miss_vol | no_high | 5437 | -0.00002 | -0.00005 | 0.4998 | 0.5022 |
| F2 | cand_opp_long3_miss_vol | no_high_opp | 3559 | 0.00012 | 0.00025 | 0.6607 | 0.6607 |
| F2 | cand_opp_long3_miss_vol | high_rung_high_opp | 270 | -0.00108 | -0.00217 | 0.1679 | 0.1674 |
| F2 | cand_lineup_conc | all | 6115 | -0.00022 | -0.00045 | 0.1929 | 0.1914 |
| F2 | cand_lineup_conc | no_high | 5437 | -0.00010 | -0.00020 | 0.3578 | 0.3573 |
| F2 | cand_lineup_conc | no_high_opp | 3559 | 0.00008 | 0.00016 | 0.5987 | 0.5957 |
| F2 | cand_lineup_conc | high_rung_high_opp | 270 | -0.00151 | -0.00303 | 0.1239 | 0.1289 |
| F2 | cand_freed_reb_share_x_expo | all | 6115 | -0.00010 | -0.00019 | 0.3633 | 0.3628 |
| F2 | cand_freed_reb_share_x_expo | no_high | 5437 | 0.00000 | 0.00000 | 0.5062 | 0.5062 |
| F2 | cand_freed_reb_share_x_expo | no_high_opp | 3559 | 0.00020 | 0.00040 | 0.7331 | 0.7316 |
| F2 | cand_freed_reb_share_x_expo | high_rung_high_opp | 270 | -0.00094 | -0.00188 | 0.2269 | 0.2319 |
| F2 | cand_opp_miss_pace_dshare | all | 6115 | -0.00026 | -0.00053 | 0.1734 | 0.1749 |
| F2 | cand_opp_miss_pace_dshare | no_high | 5437 | -0.00018 | -0.00037 | 0.2649 | 0.2629 |
| F2 | cand_opp_miss_pace_dshare | no_high_opp | 3559 | -0.00009 | -0.00018 | 0.4198 | 0.4183 |
| F2 | cand_opp_miss_pace_dshare | high_rung_high_opp | 270 | -0.00094 | -0.00188 | 0.2479 | 0.2514 |
| F2 | cand_conv_x_linez | all | 6115 | -0.00038 | -0.00078 | 0.1034 | 0.1009 |
| F2 | cand_conv_x_linez | no_high | 5437 | -0.00030 | -0.00060 | 0.1224 | 0.1209 |
| F2 | cand_conv_x_linez | no_high_opp | 3559 | -0.00019 | -0.00039 | 0.2814 | 0.2794 |
| F2 | cand_conv_x_linez | high_rung_high_opp | 270 | -0.00114 | -0.00227 | 0.3513 | 0.3523 |
- Candidates: `cand_opp_long3_miss_vol` (opponent long-3 miss volume), `cand_lineup_conc` (lineup rebound-chance concentration), `cand_freed_reb_share_x_expo` (freed share x exposure), `cand_opp_miss_pace_dshare` (opp misses x pace x share), `cand_conv_x_linez` (conversion x line z). p-values are one-sided vs B1 consensus_main; none pass local gate or BH q<=0.05.

## F3 side ROI at real Kalshi ask (exact ceil taker fee, 35-70c/real-ask filter)
| Pop|Side | n_bets | n_dates | Stake$ | P&L$ | ROI | ROI CI(gid) | p_ROI<=0 |
|---|---|---|---|---|---|---|---|
| all|yes | 192 | 17 | 157.93 | -5.93 | -0.0375 | [-0.1020, 0.0271] | 0.9545 |
| all|no | 1263 | 17 | 1040.67 | -11.67 | -0.0112 | [-0.0406, 0.0191] | 0.8171 |
| no_high|yes | 192 | 17 | 157.93 | -5.93 | -0.0375 | [-0.0970, 0.0239] | 0.9500 |
| no_high|no | 27 | 8 | 17.33 | 1.67 | 0.0964 | [-0.2157, 0.3239] | 0.2914 |
| high_rung|yes | 0 | 0 | 0.00 | 0.00 | - | - | - |
| high_rung|no | 1236 | 17 | 1023.34 | -13.34 | -0.0130 | [-0.0419, 0.0157] | 0.8436 |
| high_opp|yes | 39 | 11 | 32.52 | 0.48 | 0.0148 | [-0.1284, 0.1304] | 0.4138 |
| high_opp|no | 159 | 12 | 132.69 | -4.69 | -0.0353 | [-0.1407, 0.0632] | 0.7871 |
| no_35_70|yes | 8 | 6 | 4.52 | -1.52 | -0.3363 | [-0.7783, 0.1215] | 0.9245 |
| no_35_70|no | 152 | 16 | 100.63 | 0.37 | 0.0037 | [-0.1164, 0.1226] | 0.4818 |
| no_high_35_70|yes | 8 | 6 | 4.52 | -1.52 | -0.3363 | [-0.7845, 0.1339] | 0.9240 |
| no_high_35_70|no | 16 | 8 | 10.16 | -0.16 | -0.0157 | [-0.4071, 0.3251] | 0.5367 |
| no_high_opp|yes | 153 | 17 | 125.41 | -6.41 | -0.0511 | [-0.1312, 0.0299] | 0.9345 |
| no_high_opp|no | 26 | 8 | 16.85 | 2.15 | 0.1276 | [-0.1766, 0.3534] | 0.2239 |
| high_rung_high_opp|yes | 0 | 0 | 0.00 | 0.00 | - | - | - |
| high_rung_high_opp|no | 158 | 12 | 132.21 | -4.21 | -0.0318 | [-0.1384, 0.0611] | 0.7556 |

## Multiplicity and verification
- Tests: {'total': 751, 'pass_local': 13, 'pass_bh': 0, 'pass_holm': 0}
- Frozen evaluator (F3 primary, YES canonical): `{"brier": 0.1340237902233318, "log_loss": 0.43062413217591466, "n": 3992, "roi_post_fee": -0.06291700132399425}`; full metrics file kept in work output.
- Blind recompute: returncode=0, result=REPRO_OK_NO_EDGE
- Maker diagnostic: {"maker_claim": false, "note": "shadow_sim has 10 dates (<15 required); maker diagnostic only, no maker claim", "shadow_dates": 10, "shadow_exists": true, "shadow_rows": 9989}; NO maker claim.

## Case note: 2026-12-26 Dyson Daniels 12+ rebounds NO (not evidence)
- Leg `KXNBAREB-26DEC26CHAATL-ATLDDANIELS5-12` (NO under 11.5): 8 archived tickets placed 2026-12-26 (2026-12-26T09:18:11.626194-08:00 to 2026-12-26T11:23:37.122238-08:00) carried the NO side at ask 0.85-0.86 (coach AP-2026-12-26-1620 logged 7 sunk tickets; receipts show 8 placements carrying the leg); near tip (17.58 min to tip, 2026-12-26T12:12:25-08:00) the book was NO 0.86/0.87 (YES 0.13/0.14).
- Outcome: 12+ resolved YES with Daniels at 14 rebounds (box line captured in receipts regrade detail) -> the NO leg missed; regrade updates listed the leg in missed-legs detail for 8 of 8 tickets; 8 of 8 tickets carrying the leg are graded lost.
- Study context (latest archived prior box state through 2026-12-23, stale by one game): opp_miss_e=44.5, pace=110.3, teammate_out_prev=1.0, freed_reb_share=0.111, prior expected reb=9.1 -> high_rung_proxy=True, high_opp_proxy=False (fails the opp_miss_e>=47 & pace>=112 thresholds).
- Outside the F3 evaluation window (F3 quotes run through 2026-12-25): excluded from every metric; case note only, never evidence.

## Limitations
- F3 is a single December window; box_all ends 2026-12-23 and results finalize through 2026-12-25; F3 features use the last prior box state (slightly stale by one game) and ticker-derived opponent fallback to league means when unparsed.
- Injury reports are partially available; prior-game roster-absence proxy is used. No live wiring, bets, APIs, secrets, or git push.
- Artifacts: `research/freebuff_runs/fbq792_prob_rebound_chance_opportunity_model.py`, `.md`, `.json`, `_preds.csv`.
