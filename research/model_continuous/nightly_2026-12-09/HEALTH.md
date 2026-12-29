# Walk-forward and tracked-model health
Written 2026-12-09T01:21:43-08:00.

All comparisons are model minus recorded same-side Kalshi ask; negative is better. Log loss clips probabilities to [.001,.999]. Percentile 95% CIs resample dates. Windows are the latest seven observed dates, not necessarily seven consecutive calendar days. Tracker records are pre-tip but selected, and their model/calibration inputs may have been fit or examined previously; they are not an independently frozen new-model walk-forward test. The CBB tracker uses its logged pre-anchor calibration, not the December 8 production market anchor. Native market results were refreshed read-only on 1,200 missing tickers: 1,111 binary finals, 88 scalar, one active; scalars and active markets are excluded. Some contemporaneous tracker results were also appended by its normal owner. A previously examined December 8 ticket population overlaps; these are monitoring diagnostics and do not certify a model.

| Selected tracker segment | Dates | Sides / games | Model / ask Brier | Model − ask Brier [95% date CI] | Model / ask LL | Model − ask LL [95% date CI] |
|---|---|---:|---:|---:|---:|---:|
| nba/player_assists | 2026-12-03–2026-12-08 (6) | 537 / 20 | 0.13557 / 0.13814 | -0.00257 [-0.00412, -0.00150] | 0.43211 / 0.44812 | -0.01601 [-0.03268, -0.00566] |
| nba/player_points | 2026-12-03–2026-12-08 (6) | 721 / 20 | 0.13973 / 0.14053 | -0.00080 [-0.00241, +0.00043] | 0.44442 / 0.45107 | -0.00664 [-0.02001, +0.00210] |
| nba/player_rebounds | 2026-12-03–2026-12-08 (6) | 788 / 20 | 0.14517 / 0.14746 | -0.00230 [-0.00491, -0.00052] | 0.45927 / 0.47615 | -0.01688 [-0.03701, -0.00303] |
| nba/player_threes | 2026-12-03–2026-12-08 (6) | 725 / 20 | 0.12731 / 0.12775 | -0.00044 [-0.00155, +0.00041] | 0.40926 / 0.41423 | -0.00497 [-0.01573, +0.00153] |
| ncaab/moneyline | 2026-12-03–2026-12-08 (6) | 149 / 148 | 0.17646 / 0.15767 | +0.01879 [+0.00890, +0.03263] | 0.53010 / 0.47177 | +0.05833 [+0.01884, +0.09083] |
| ncaab/spread | 2026-12-03–2026-12-08 (6) | 2024 / 243 | 0.11589 / 0.11364 | +0.00225 [-0.00236, +0.00835] | 0.38106 / 0.39754 | -0.01648 [-0.04021, +0.01683] |
| ncaab/total | 2026-12-03–2026-12-08 (6) | 2559 / 243 | 0.12902 / 0.14039 | -0.01138 [-0.01865, -0.00729] | 0.42606 / 0.57497 | -0.14891 [-0.20612, -0.10009] |
| nhl/player_points | 2026-12-03–2026-12-08 (6) | 1020 / 48 | 0.14900 / 0.15001 | -0.00101 [-0.00236, -0.00027] | 0.48081 / 0.50320 | -0.02239 [-0.02822, -0.01932] |

There are only six observed dates in every listed tracker segment and no prior seven-date window in this source. CBB moneyline is an unadjusted monitoring alert: both intervals are above zero, but the 32-test Holm-adjusted p values are 0.07439 (Brier) and 0.31967 (LL); it does not pass the .05 family gate. No other worsening clears that gate. These selected, repeated and partially overlapping records cannot establish an actionable edge.

## NBA/NHL game-line reconstruction versus recorded T−60 asks

These probabilities are a retrospective earlier-date-only reconstruction, not proof of the model probability issued at the time. Production mapping is ask-identical (model-minus-ask = 0 by construction); the diagnostic below tests the reconstructed model, not a promoted mapping. Games/quotes are only those located in the recorder. All family-adjusted p values in this 16-test monitoring family are 1.0.

| Segment | Window; sides / games | Model / ask Brier | Brier delta [date CI] | Model / ask LL | LL delta [date CI] |
|---|---|---:|---:|---:|---:|
| nba/SPREAD | latest 2026-12-02–2026-12-08; 2038 / 31 | 0.15427 / 0.13994 | +0.01433 [-0.00176, +0.03834] | 0.47595 / 0.43625 | +0.03970 [-0.00255, +0.10670] |
| nba/SPREAD | prior 2026-11-24–2026-12-01; 3486 / 53 | 0.15724 / 0.14461 | +0.01264 [-0.00642, +0.03079] | 0.47436 / 0.44289 | +0.03147 [-0.01646, +0.07729] |
| nba/TOTAL | latest 2026-12-02–2026-12-08; 1798 / 31 | 0.17295 / 0.15656 | +0.01639 [-0.01205, +0.04630] | 0.53102 / 0.47469 | +0.05633 [-0.02321, +0.13550] |
| nba/TOTAL | prior 2026-11-24–2026-12-01; 3074 / 53 | 0.16688 / 0.15951 | +0.00737 [-0.01054, +0.02010] | 0.50660 / 0.49121 | +0.01539 [-0.03523, +0.05156] |
| nhl/SPREAD | latest 2026-12-02–2026-12-08; 408 / 51 | 0.15964 / 0.15496 | +0.00469 [-0.00470, +0.01447] | 0.48903 / 0.47713 | +0.01190 [-0.01115, +0.03565] |
| nhl/SPREAD | prior 2026-11-24–2026-12-01; 480 / 60 | 0.16975 / 0.16390 | +0.00586 [-0.00062, +0.01302] | 0.51737 / 0.50271 | +0.01466 [-0.00249, +0.03282] |
| nhl/TOTAL | latest 2026-12-02–2026-12-08; 918 / 51 | 0.14282 / 0.14227 | +0.00055 [-0.00464, +0.00502] | 0.43440 / 0.43199 | +0.00241 [-0.01088, +0.01422] |
| nhl/TOTAL | prior 2026-11-24–2026-12-01; 1080 / 60 | 0.14083 / 0.14247 | -0.00164 [-0.00410, +0.00177] | 0.43638 / 0.44184 | -0.00546 [-0.01060, +0.00023] |

| Segment | Latest − prior, Brier delta [date CI] | Latest − prior, LL delta [date CI] |
|---|---:|---:|
| nba/SPREAD | +0.00169 [-0.02253, +0.03138] | +0.00822 [-0.05523, +0.08854] |
| nba/TOTAL | +0.00902 [-0.02297, +0.04240] | +0.04094 [-0.05003, +0.13301] |
| nhl/SPREAD | -0.00117 [-0.01270, +0.01061] | -0.00277 [-0.03210, +0.02691] |
| nhl/TOTAL | +0.00219 [-0.00391, +0.00739] | +0.00787 [-0.00666, +0.02094] |

The December 4 report had flagged reconstructed NBA totals against ask; the refreshed latest seven-date interval now crosses zero. No current reconstructed game-line interval establishes deterioration against ask or the prior window after Holm.

## NFL and CFB coverage

The checked current tracker has no NFL or CFB predictions. The December 4 earlier-only paper-blend walk-forward archive is the most recent located comparable NFL series and ends November 29, not December 8. NFL props: 1,098 sides on three dates, Brier delta +0.00235 [+0.00044, +0.00482], LL +0.00583 [+0.00193, +0.01246]; NFL game lines: 302 sides on three dates, Brier +0.00087 [0.00000, +0.00150], LL +0.00397 [0.00000, +0.00685]. No prior window was available. These are earlier-only fitted paper blends from an already examined, selected historical cohort, not the actual production mapping, and the intervals were not Holm-corrected for this pass; they are not a new degradation or rollback finding. See research/nightly_deep_2026-12-04/walkforward_results.json. CFB has no matched current data in the checked sources; that is not a claim that no CFB model or other archive exists.
