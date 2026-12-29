# Negative result: CBB schedule density and market anchor
Written 2026-12-09T01:21:43-08:00.

Freeze: 3ce2f6d84. Fit seasons 2023–24, 2024–25, 2025–26 only; no 2026–27 outcome fitted a factor coefficient. Rest and schedule features use completed games on earlier UTC calendar dates; neutral event round is a same-venue, recent-neutral-game proxy. No travel distance or timezone variable was included because usable historical geocoordinates and a defensible pregame timezone mapping were not established. Historical event labels and the anchor itself were already exposed to other research, so this is not an untouched organization-wide holdout.

| Outcome | Sides / games / dates | Treatment − baseline Brier or MSE [95% date CI] | Treatment − baseline log loss [95% date CI] | Holm p values |
|---|---:|---:|---:|---:|
| Closing total residual, squared error | 1663 games / 38 dates | +2.77173 [+0.58783, +5.17684] | — | 0.0354 |
| Closing margin residual, squared error | 1663 games / 38 dates | -0.11072 [-0.46561, +0.27396] | — | 1.0000 |
| Recorded total asks | 5468 / 328 / 8 | +0.00004 [-0.00034, +0.00038] | +0.00022 [-0.00064, +0.00095] | 1.0000, 1.0000 |
| Recorded spread asks | 8117 / 319 / 8 | +0.00001 [-0.00011, +0.00010] | +0.00006 [-0.00027, +0.00031] | 1.0000, 1.0000 |

For totals, Brier was 0.16248 before vs 0.16252 after, recorded ask 0.15780; log loss 0.49388 vs 0.49410, ask 0.48610. For spreads, Brier 0.17319 vs 0.17320, ask 0.13873; log loss 0.54449 vs 0.54455, ask 0.43008. Game-cluster sensitivities are in fatigue_results.json.

The fixed selection dropped 10 total sides / 10 games, hit 0.800, with mean illustrative per-contract return -0.04749 [-0.63988, +0.15133] by date; fee uses 0.07·ask·(1−ask) per contract before actual order-level rounding. No spread sides dropped. Quotes do not prove executions or ticket returns.

Exclusions: 596 side prices invalid, 5485 lacked the required calibration bucket, and 159 quote rows lacked usable line, direction or model. 161 recorded ticker-sides across 38 games overlap latest December 8 ticket-grade rows; the ticket cohort has exceeded its prior look limit. The Holm correction covers only this six-test family and does not erase earlier looks, so these exposed results cannot certify a factor. Same-run ladder quotes are not guaranteed simultaneously executable, and the regular-season bucket/line reconstruction may differ from an actual production builder. No promotion: neither priced comparison has both loss intervals below zero and qualifying post-freeze issuance is absent.
