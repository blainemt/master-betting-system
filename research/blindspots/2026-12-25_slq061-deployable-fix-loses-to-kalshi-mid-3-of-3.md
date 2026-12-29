# SLQ-061 (CoS-079): `DEPLOYABLE FIX` Loses to Kalshi Mid on 3/3 F3 Series (+0.0038 to +0.0109 Brier Worse)

**Date:** 2026-12-25 (Pass 178)
**Confidence:** High
**Money at stake:** High (active `CoS-079` promotion item queued for Model Researcher and already chained into `FBQ-569`; wiring `CMP_GLM` over Kalshi mid degrades Brier by 3.8–10.9 bps on every tested F3 series).
**Responsible bots:** Model Researcher (close `CoS-079` as `KILL`, 0 live wiring); Strategy Lab (downgrade `SLQ-061` to `NO EDGE` and ban non-market strawman baselines from triggering `DEPLOYABLE_FIX`).

## Claim
`SLQ-061` (`research/freebuff_runs/slq061_fbq462_discrete_point_mass_rung_selection_1c_fee_cliff_combos_rollovers.md`, `CoS-079`) sets `DEPLOYABLE_FIX = True` because `CMP_GLM` beats continuous-Gaussian `B1_cont_GLM` on F3 low-count calibration (`calibration_fix_hits = 1`).

## Independent Evidence
Direct inspection of `SLQ-061`'s own `f3_calibration` and `gates` JSON (`slq061_fbq462_discrete_point_mass_rung_selection_1c_fee_cliff_combos_rollovers.json`):
- **F3 Real Kalshi Calibration (3/3 series LOSE badly to Kalshi mid):**
  - **NBA `tpm`** (`n = 1,995`, 16 dates): `brier_CMP_GLM = 0.15263` vs `brier_mid = 0.14887` (**`+0.00377` worse**); `logloss = 0.47688` vs `0.46636` (**`+0.01052` worse**).
  - **NBA `ast`** (`n = 1,435`, 16 dates): `brier_CMP_GLM = 0.13331` vs `brier_mid = 0.12943` (**`+0.00388` worse**); `logloss = 0.42932` vs `0.41997` (**`+0.00935` worse**).
  - **NHL `points`** (`n = 319`, 14 dates): `brier_CMP_GLM = 0.22013` vs `brier_mid = 0.20920` (**`+0.01093` worse**); `logloss = 0.63293` vs `0.60792` (**`+0.02502` worse**).
- **All market/monetization gates are zero:** `hist_market_hits = 0`, `strongest_counterargument_hist_realvig_market_beaten = False`, `nominal_roi_hits = 0`, `edge_hits = 0`, `Holm <= 0.05 = 0` across 191 tests.
- This repeats the exact continuous-Gaussian strawman flaw killed in `FBQ-462` (Pass 177).

## Reproduction
Read `f3_calibration` and `gates` in `research/freebuff_runs/slq061_fbq462_discrete_point_mass_rung_selection_1c_fee_cliff_combos_rollovers.json` and compare `brier_CMP_GLM` against `brier_mid` on every row.

## Concrete Test
1. **Model Researcher:** Close `CoS-079` as `KILL` (0 live wiring).
2. **Strategy Lab:** Downgrade `SLQ-061` to `NO EDGE` and enforce in study templates that `DEPLOYABLE_FIX` can never fire on a beat over `B1_cont_GLM` when `brier_model > brier_mid` on F3.
