# Time-series forecasting study

## Preregistered before holdout outcomes

Only games strictly before the target game date may enter a forecast, residual distribution, calibration or blend fit. Duplicate player-stat-game events are one observation; paired comparisons use identical observations. For a chronological evaluation, reserve the last 20% of eligible game dates as a sealed holdout; all choices and any blend weights are fit on preceding dates only. Use game-clustered bootstrap, 90% percentile intervals, with a fixed seed; report candidate minus baseline, so improvement is negative. Measure log loss and Brier as co-primary outcomes. A probability feature can be promoted only if the playbook's full claim-confirmation and multiplicity requirements hold, and its addition to the existing Kalshi-price-based Benter blend improves both metrics with both game-clustered 90% intervals excluding zero on at least 20 distinct sealed-holdout games. No substitution of an unpriced or unsealed sample for that gate. All remaining results are exploratory; no live wiring without the full gate.

The exploratory historical sample is fixed before scoring: up to 160 rows per available sport/stat, chosen by SHA-256 of sport, stat, game, player and line from the existing scored caches, dated 2025 onward and with an earlier as-of field. These are historical sportsbook main lines, converted to integer over thresholds; they are not Kalshi ladder observations or evidence of a current production baseline. Existing cache C1 is an older projection, not current model_p or cal_p. A 10-game minimum history applies; historical no-play rows are excluded from the player's training series. A past-only player residual distribution estimates forecast probabilities. Logit-blend weights are chosen from 0, 0.25, 0.5, 0.75, 1 on strictly earlier dates, with at least 100 earlier rows; weight is zero until then. No market promotion claim may be drawn from this exploratory sample.
A separate synthetic ladder exercise uses the same fixed sampled player-games, two thresholds determined solely by the prior 10-game mean: YES at max(1, round(0.6×mean)) and NO at max(YES threshold + 1, ceil(1.6×mean)). These simulated rungs are not observed markets, prices, tickets, or current-model forecasts. They cannot be used for promotion.

## Results

**Decision: SHADOW; no promotion.** No eligible, genuinely sealed, Kalshi-priced, current-model comparison establishes the playbook gate. The claim has not met the playbook confirmation and multiplicity requirements either. No production code or integration table was changed.

The historical diagnostic covers 948 unique player-stat-games from 2025 onward; 290 rows in 157 games fall on or after 2026-03-03. The later period uses weights fixed on earlier dates; the all-period table uses expanding earlier-date weights. This later period is a chronological diagnostic, not an eligible sealed Kalshi holdout. Three duplicated player-stat-games were removed before final scoring; no replacement rows were selected. Preliminary results had already been viewed when the frozen-weight implementation was corrected, so this period is not represented as a sealed test.

**No current-model comparison is available:** the forward-tracker results have 146 finalized tickers, none matching the tracker snapshot log; real-ticket leg files yield 20 unique settled ticker matches (25 occurrences), with no saved matching model probability on those occurrences. Therefore current `cal_p`, current `model_p`, and Kalshi ask scorecards and their CIs are unavailable, rather than zero. The old C1 projection is not the currently served model. The cached `market_p` is historical sportsbook consensus, not a Kalshi executable ask; it is shown only for context. Saved C1 provenance does not prove equivalence to a current, strictly pre-tip production model.

The player histories use only rows on earlier dates. Each classical forecast uses AutoETS, AutoTheta or AutoARIMA, falling back to the last-ten mean on failure or short history; probabilities use earlier one-step rolling-mean residuals, Jeffreys-smoothed. Chronos quantile probabilities interpolate a continuous CDF at k−0.5; with only 10th–90th percentiles, tail probabilities are capped at 10% and 90%. The residual variant shifts the same past-only residuals by the Chronos point forecast. The quantile and residual variants are separate forecasts. Quantile weights are selected from the prespecified grid; comparisons use 2,000 game-cluster bootstrap resamples (seed 4043), candidate minus old C1. Pretraining exposure of foundation models to historical games is unknown; retrospective Chronos results cannot establish full temporal independence.

The synthetic ladder sample has 1896 YES/NO legs derived from the same player-games, without market prices or historical current-model forecasts. It is not a separate live-market holdout. Results are conditional on playing; no player-availability model is included. High-probability buckets can be tiny, and multiple rows from a game are correlated.

### Historical sportsbook main lines: chronological later period

All deltas and confidence intervals below compare with the same older C1 projection, not current `cal_p`. Negative differences favor the candidate. Hit rates show hits/legs; — means no observations.

| Forecast | Legs / games | Log loss | Brier | Δ log loss, 90% CI | Δ Brier, 90% CI | ≥75% hits / n | ≥80% hits / n | ≥85% hits / n |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| C1 | 290 / 157 | 0.7068 | 0.2516 | [+0.0000, +0.0000] | [+0.0000, +0.0000] | — | — | — |
| market_p | 290 / 157 | 0.6694 | 0.2386 | [-0.0669, -0.0086] | [-0.0244, -0.0023] | — | — | — |
| autoets | 290 / 157 | 0.7043 | 0.2527 | [-0.0316, +0.0274] | [-0.0103, +0.0131] | 1/1 | — | — |
| blend_autoets | 290 / 157 | 0.6984 | 0.2489 | [-0.0159, -0.0008] | [-0.0058, +0.0004] | — | — | — |
| autotheta | 290 / 157 | 0.6985 | 0.2494 | [-0.0407, +0.0240] | [-0.0150, +0.0104] | 1/1 | 1/1 | 1/1 |
| blend_autotheta | 290 / 157 | 0.6967 | 0.2482 | [-0.0184, -0.0020] | [-0.0069, -0.0002] | — | — | — |
| autoarima | 290 / 157 | 0.7001 | 0.2507 | [-0.0373, +0.0253] | [-0.0132, +0.0115] | 1/1 | 1/1 | 1/1 |
| blend_autoarima | 290 / 157 | 0.6969 | 0.2485 | [-0.0178, -0.0016] | [-0.0064, +0.0001] | — | — | — |
| chronos-bolt-small_quantile | 290 / 157 | 0.6843 | 0.2455 | [-0.0511, +0.0056] | [-0.0178, +0.0053] | 1/1 | — | — |
| blend_chronos-bolt-small_quantile | 290 / 157 | 0.6873 | 0.2457 | [-0.0340, -0.0051] | [-0.0118, -0.0002] | — | — | — |
| chronos-bolt-small_residual | 290 / 157 | 0.7611 | 0.2702 | [+0.0060, +0.1028] | [+0.0009, +0.0359] | 1/1 | — | — |
| blend_chronos-bolt-small_residual | 290 / 157 | 0.7020 | 0.2507 | [-0.0166, +0.0069] | [-0.0059, +0.0041] | — | — | — |
| chronos-bolt-base_quantile | 290 / 157 | 0.6837 | 0.2458 | [-0.0513, +0.0040] | [-0.0171, +0.0054] | 2/2 | — | — |
| blend_chronos-bolt-base_quantile | 290 / 157 | 0.6835 | 0.2451 | [-0.0444, -0.0024] | [-0.0150, +0.0019] | — | — | — |
| chronos-bolt-base_residual | 290 / 157 | 0.7634 | 0.2717 | [+0.0097, +0.1040] | [+0.0030, +0.0371] | — | — | — |
| blend_chronos-bolt-base_residual | 290 / 157 | 0.7028 | 0.2510 | [-0.0157, +0.0077] | [-0.0057, +0.0043] | — | — | — |
| chronos-2_quantile | 290 / 157 | 0.6739 | 0.2409 | [-0.0602, -0.0062] | [-0.0215, +0.0002] | 2/2 | — | — |
| blend_chronos-2_quantile | 290 / 157 | 0.6761 | 0.2414 | [-0.0513, -0.0103] | [-0.0182, -0.0022] | 1/1 | — | — |
| chronos-2_residual | 290 / 157 | 0.7750 | 0.2739 | [+0.0178, +0.1221] | [+0.0042, +0.0406] | 1/1 | — | — |
| blend_chronos-2_residual | 290 / 157 | 0.7030 | 0.2510 | [-0.0159, +0.0087] | [-0.0060, +0.0048] | — | — | — |

Bucket hit rates (hits/legs), same later period:

| Forecast | 70–75% | 75–80% | 80–85% | 85%+ |
|---|---:|---:|---:|---:|
| C1 | — | — | — | — |
| market_p | — | — | — | — |
| autoets | — | 1/1 | — | — |
| blend_autoets | — | — | — | — |
| autotheta | — | — | — | 1/1 |
| blend_autotheta | — | — | — | — |
| autoarima | — | — | — | 1/1 |
| blend_autoarima | — | — | — | — |
| chronos-bolt-small_quantile | 6/7 | 1/1 | — | — |
| blend_chronos-bolt-small_quantile | 1/1 | — | — | — |
| chronos-bolt-small_residual | 1/1 | 1/1 | — | — |
| blend_chronos-bolt-small_residual | — | — | — | — |
| chronos-bolt-base_quantile | 3/6 | 2/2 | — | — |
| blend_chronos-bolt-base_quantile | 4/4 | — | — | — |
| chronos-bolt-base_residual | — | — | — | — |
| blend_chronos-bolt-base_residual | — | — | — | — |
| chronos-2_quantile | 3/3 | 2/2 | — | — |
| blend_chronos-2_quantile | 2/2 | 1/1 | — | — |
| chronos-2_residual | — | 1/1 | — | — |
| blend_chronos-2_residual | — | — | — | — |

Calibration by probability decile, later period (hits/legs; mean forecast within each populated decile is in results.json):

| Forecast | 0–10 | 10–20 | 20–30 | 30–40 | 40–50 | 50–60 | 60–70 | 70–80 | 80–90 | 90–100 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| C1 | 3/8 | 4/12 | 24/50 | 29/79 | 32/71 | 25/51 | 13/19 | — | — | — |
| market_p | — | 0/2 | 3/9 | 30/83 | 46/99 | 41/81 | 10/16 | — | — | — |
| autoets | 1/5 | 11/41 | 32/70 | 39/83 | 30/64 | 14/24 | 2/2 | 1/1 | — | — |
| blend_autoets | 2/5 | 6/19 | 22/54 | 39/87 | 32/76 | 21/41 | 8/8 | — | — | — |
| autotheta | 2/7 | 11/40 | 31/74 | 42/91 | 20/46 | 15/20 | 8/11 | — | 1/1 | — |
| blend_autotheta | 2/5 | 6/21 | 22/53 | 40/88 | 31/74 | 19/38 | 10/11 | — | — | — |
| autoarima | 2/5 | 10/38 | 31/70 | 41/86 | 24/60 | 17/21 | 4/9 | — | 1/1 | — |
| blend_autoarima | 2/5 | 6/16 | 21/56 | 41/91 | 29/70 | 22/43 | 9/9 | — | — | — |
| chronos-bolt-small_quantile | 0/4 | 7/20 | 16/52 | 33/57 | 29/71 | 17/40 | 21/38 | 7/8 | — | — |
| blend_chronos-bolt-small_quantile | 1/1 | 5/19 | 15/45 | 35/77 | 35/76 | 22/44 | 16/27 | 1/1 | — | — |
| chronos-bolt-small_residual | 7/38 | 31/57 | 27/58 | 27/75 | 19/37 | 15/19 | 2/4 | 2/2 | — | — |
| blend_chronos-bolt-small_residual | 2/5 | 6/25 | 29/67 | 36/77 | 34/76 | 15/32 | 8/8 | — | — | — |
| chronos-bolt-base_quantile | 0/3 | 4/22 | 17/45 | 32/58 | 31/74 | 24/51 | 17/29 | 5/8 | — | — |
| blend_chronos-bolt-base_quantile | — | 4/17 | 15/48 | 34/68 | 37/79 | 21/49 | 15/25 | 4/4 | — | — |
| chronos-bolt-base_residual | 7/39 | 29/55 | 31/67 | 26/68 | 19/38 | 13/17 | 5/6 | — | — | — |
| blend_chronos-bolt-base_residual | 2/5 | 6/24 | 30/70 | 35/76 | 36/77 | 12/29 | 9/9 | — | — | — |
| chronos-2_quantile | 0/2 | 3/11 | 10/40 | 33/67 | 37/85 | 29/53 | 13/27 | 5/5 | — | — |
| blend_chronos-2_quantile | 1/1 | 1/10 | 11/46 | 38/69 | 39/90 | 24/46 | 13/25 | 3/3 | — | — |
| chronos-2_residual | 12/48 | 25/51 | 32/65 | 27/70 | 19/35 | 10/14 | 4/6 | 1/1 | — | — |
| blend_chronos-2_residual | 2/5 | 7/26 | 29/68 | 36/82 | 34/71 | 15/31 | 7/7 | — | — | — |

### Full expanding-window diagnostic

These include the later dates and use expanding weights; they are descriptive and not a sealed holdout. Complete deciles, buckets and clustered intervals are in results.json.

| Forecast | Legs / games | Log loss | Brier | Δ log loss, 90% CI | Δ Brier, 90% CI |
|---|---:|---:|---:|---:|---:|
| C1 | 948 / 576 | 0.7034 | 0.2513 | [+0.0000, +0.0000] | [+0.0000, +0.0000] |
| market_p | 948 / 576 | 0.6694 | 0.2385 | [-0.0520, -0.0168] | [-0.0197, -0.0064] |
| autoets | 948 / 576 | 0.7146 | 0.2556 | [-0.0089, +0.0322] | [-0.0029, +0.0117] |
| blend_autoets | 948 / 576 | 0.7000 | 0.2508 | [-0.0103, +0.0038] | [-0.0033, +0.0024] |
| autotheta | 948 / 576 | 0.7094 | 0.2538 | [-0.0126, +0.0268] | [-0.0043, +0.0099] |
| blend_autotheta | 948 / 576 | 0.6989 | 0.2503 | [-0.0113, +0.0024] | [-0.0036, +0.0017] |
| autoarima | 948 / 576 | 0.7168 | 0.2564 | [-0.0067, +0.0336] | [-0.0026, +0.0125] |
| blend_autoarima | 948 / 576 | 0.7015 | 0.2513 | [-0.0084, +0.0047] | [-0.0026, +0.0026] |
| chronos-bolt-small_quantile | 948 / 576 | 0.6911 | 0.2485 | [-0.0289, +0.0037] | [-0.0095, +0.0037] |
| blend_chronos-bolt-small_quantile | 948 / 576 | 0.6899 | 0.2478 | [-0.0232, -0.0043] | [-0.0072, +0.0001] |
| chronos-bolt-small_residual | 948 / 576 | 0.7442 | 0.2667 | [+0.0155, +0.0656] | [+0.0058, +0.0251] |
| blend_chronos-bolt-small_residual | 948 / 576 | 0.7006 | 0.2510 | [-0.0082, +0.0024] | [-0.0026, +0.0020] |
| chronos-bolt-base_quantile | 948 / 576 | 0.6882 | 0.2472 | [-0.0316, +0.0006] | [-0.0107, +0.0024] |
| blend_chronos-bolt-base_quantile | 948 / 576 | 0.6877 | 0.2468 | [-0.0254, -0.0063] | [-0.0083, -0.0008] |
| chronos-bolt-base_residual | 948 / 576 | 0.7444 | 0.2664 | [+0.0156, +0.0666] | [+0.0053, +0.0247] |
| blend_chronos-bolt-base_residual | 948 / 576 | 0.7009 | 0.2510 | [-0.0080, +0.0031] | [-0.0027, +0.0022] |
| chronos-2_quantile | 948 / 576 | 0.6876 | 0.2467 | [-0.0312, -0.0004] | [-0.0106, +0.0015] |
| blend_chronos-2_quantile | 948 / 576 | 0.6873 | 0.2464 | [-0.0247, -0.0080] | [-0.0080, -0.0019] |
| chronos-2_residual | 948 / 576 | 0.7528 | 0.2685 | [+0.0225, +0.0762] | [+0.0071, +0.0274] |
| blend_chronos-2_residual | 948 / 576 | 0.7000 | 0.2506 | [-0.0090, +0.0021] | [-0.0031, +0.0017] |

### Synthetic ladder rungs

No current model or price exists for these generated thresholds; CIs against such a baseline are unavailable. The complete calibration tables and probability buckets are in results.json and ladder_results.json.

| Forecast | Legs / games | Log loss | Brier | ≥75% hits / n | ≥80% hits / n | ≥85% hits / n |
|---|---:|---:|---:|---:|---:|---:|
| autoets | 1896 / 576 | 0.4851 | 0.1537 | 1027/1185 | 841/959 | 649/731 |
| autotheta | 1896 / 576 | 0.4872 | 0.1555 | 1070/1250 | 900/1041 | 670/759 |
| autoarima | 1896 / 576 | 0.4822 | 0.1531 | 1031/1185 | 855/974 | 662/740 |
| chronos-bolt-small_quantile | 1896 / 576 | 0.4629 | 0.1469 | 1139/1332 | 959/1099 | 672/752 |
| chronos-bolt-small_residual | 1896 / 576 | 0.5130 | 0.1642 | 994/1160 | 856/987 | 689/787 |
| chronos-bolt-base_quantile | 1896 / 576 | 0.4618 | 0.1466 | 1125/1317 | 944/1087 | 647/721 |
| chronos-bolt-base_residual | 1896 / 576 | 0.5129 | 0.1643 | 1000/1170 | 862/1000 | 694/794 |
| chronos-2_quantile | 1896 / 576 | 0.4625 | 0.1467 | 1072/1250 | 886/1003 | 606/670 |
| chronos-2_residual | 1896 / 576 | 0.5175 | 0.1650 | 1006/1174 | 870/1003 | 692/788 |

### Shadow operation and limits

The append-only shadow log contains 243 pre-tip forecasts for 2 NBA games on Dec 4. Latest available player histories are 17–236 days old (median 19); treat these as research observations, not betting inputs. The cache ends Oct 20 and is supplemented only by locally available completed game boxes; missing recent boxes are not silently invented. NHL goals and assists use available final box scores; the old NHL cache itself only contains points and shots on goal.

Refresh and grade: `python3 research/timeseries_2026-12-03/prepare_data.py`, then `/workspace/envs/chronosenv/bin/python research/timeseries_2026-12-03/shadow_log.py`; use the same environment to run `grade_shadow.py`. The logger appends only when the snapshot and final write both precede tip. Grading requires a finalized ticker in the tracker results; it does not promote automatically. For future promotion, first preregister and freeze a new confirmed claim and its multiplicity-adjusted validation and a distinct sealed sample, fit the actual existing market-anchored Benter blend and feature weight before that sample, then apply the full gate on at least 20 games.

### Reproducibility

`prepare_data.py` exports the permitted raw and scored cache files to /tmp with the system pandas; `backtest.py` runs forecasts and scoring; `rescore.py` regenerates deduplicated metrics; `ladder_backtest.py` runs the synthetic rungs; `write_report.py` renders this report. The game-log pickles are read, never modified. Local tests cover date exclusion, residual construction, quantile complements, and earlier-only blend fitting.
