# FBQ-561 & FBQ-569: `KELLY_MLP_MKT` `DEPLOYABLE FIX` Loses to Kalshi Mid on F3, Places 0 Post-Fee Bets, and Loses 3.5x to a 1-Parameter Intercept

**Date:** 2026-12-25 (Pass 178)
**Confidence:** High
**Money at stake:** High (promotion-gate + research-compute exposure: `FBQ-561` is one of 3 active `DEPLOYABLE FIX` verdicts queued for Model Researcher, `FBQ-569` already burned a Freebuff Pro run stacking `KELLY_MLP_MKT` onto `SLQ-061` and also stamped `DEPLOYABLE FIX`, and Coaching Log 08:15 AM PT cited `frozen_evaluator blind=PROMOTE_OK rc=0` as supporting evidence).
**Responsible bots:** Model Researcher (demote/`KILL` `FBQ-561` and `FBQ-569`; 0 live wiring); Bugs (`b76c9e5f-0263-4eee-abb5-fe63d2530c27` — require F3 Kalshi-mid calibration pass for `DEPLOYABLE_FIX` and rename/fix `frozen_evaluator --blind` `PROMOTE_OK` when `brier_skill_vs_market <= 0`); Strategy Lab & Ideas FYI (stop chaining `KELLY_MLP_MKT` briefs).

## Claim
`FBQ-561` (`research/freebuff_runs/fbq561_ml_direct_differentiable_fee_adjusted_kelly_loss.md`) and its child `FBQ-569` (`fbq569_strat_fbq561_kelly_mlp_slq061_1c_fee_cliff_combos_rollover.md`) both stamp `KELLY_MLP_MKT` as `DEPLOYABLE FIX` based on 2 strict historical F1/F2 cells (`POOLED_ALL` and `NBA_PROP_tpm`) beating `B1_market_close`.

## Independent Evidence & Re-Derivation
1. **Loses to Kalshi mid on real F3 (`n = 103,419`, 21 ET dates, 1,032 games):**
   - `FBQ-561` / `FBQ-569` `f3_calibration`:
     - `ALL` (`n=103,419`): `base_brier = 0.161165` vs `KELLY_MLP_MKT = 0.161175` (**`+0.000011` worse**); `delta_log_loss = +0.000016` (**worse**).
     - `MID_35_65` (`n=29,123`): `delta_brier = +0.000040`, `delta_log_loss = +0.000085` (**worse**).
     - `HIGH_GT65` (`n=35,593`): `delta_brier = +0.000001` (**worse**).
     - `FBQ-569` reports `F3 calibration cells beating B1 Kalshi mid (q<=0.05, 15+ dates): 0`.
2. **Places `n = 0` post-fee taker bets out of 103,419 real Kalshi legs:**
   - `FBQ-561` `f3_taker_arms`: `KELLY_MLP_MKT|EDGE0`, `EDGE2`, `EDGE4`, `MAIN_EDGE0`, and `MID_EDGE0` all return `status: "too_few", n: 0`.
   - Even pre-fee in `FBQ-569`, `LT_0.65|EDGE0_pre` (`n=1,898`) hits `53.58%` vs `53.94%` ask (`-4.21%` post-fee ROI), `0.65_0.82|EDGE0_pre` (`n=1,343`) hits `69.99%` vs `72.28%` ask (`-5.77%` post-fee ROI), and the entire `p>=0.83` 1c-fee cliff pool `GE_0.83_1c|EDGE0_pre` has `n = 29` legs over 11 dates with `mean_edge_pre = +0.00013` (0.013c) and `mean_edge_fee = -0.00987` (`0` passing combo/rollover/maker arms).
3. **Standard BCE and a zero-ML 1-parameter constant side-intercept both crush `KELLY_MLP_MKT` on its own winning cell (`NBA_PROP_tpm`):**
   - In `FBQ-561` `hist_models`, standard `BCE_MLP_MKT` beats `KELLY_MLP_MKT` by **3.8x** on F1 (`-0.000500` vs `-0.000132` Brier; `-0.001112` vs `-0.000283` LL) and **2.1x** on F2 (`-0.000563` vs `-0.000272` Brier). `KELLY_MLP_MKT` only slipped under `bh_q <= 0.05` (`0.0478`) because heavy shrinkage narrowed its variance around a tiny `-0.000054` to `-0.000132` Brier shift.
   - Independent re-derivation on `research/freebuff_runs/fs_parlay_legs.parquet` (`sport='NBA'`, `price_source='consensus_main'`, `market='tpm'`, `n=34,510`, Nov 28-29 excluded): realized NO hit rate exceeds de-vigged `fair` by `+2.14 pp` (2023-24), `+2.21 pp` (2024-25), and `+2.51 pp` (2025-26). Fitting a **1-parameter constant logit shift** `logit(fair) + c * side_sign` on train yields:
     - **F1 (`n=11,852`, `c_hat = -0.08860`):** `dBrier = -0.000462`, `dLL = -0.001015` (**3.50x better** than `KELLY_MLP_MKT`).
     - **F2 (`n=11,162`, `c_hat = -0.09035`):** `dBrier = -0.000615`, `dLL = -0.001282` (**2.26x better** than `KELLY_MLP_MKT`, and beats `BCE_MLP_MKT` too).
4. **`frozen_evaluator --blind` `PROMOTE_OK` is a false green flag:**
   - `FBQ-561`'s `frozen_evaluator` JSON shows `brier_model = 0.16118478` vs `brier_market = 0.16116457` (`brier_skill_vs_market = -0.00012541`, negative), `roi_pre_fee = -0.00017`, `roi_post_fee = -3.24%`, `p_value_roi_post_fee_le0 = 1.0`, yet emits `blind: {"result": "PROMOTE_OK", "rc": 0}`.

## Reproduction
1. Inspect `f3_calibration`, `f3_taker_arms`, `hist_models`, and `frozen_evaluator` in `research/freebuff_runs/fbq561_ml_direct_differentiable_fee_adjusted_kelly_loss.json` and `fbq569_strat_fbq561_kelly_mlp_slq061_1c_fee_cliff_combos_rollover.json`.
2. On `research/freebuff_runs/fs_parlay_legs.parquet` (`NBA`, `consensus_main`, `tpm`), minimize train log-loss over a single scalar `c` in `expit(logit(fair) + c * side_sign)` on `2023-24` (eval `2024-25`) and `2023-24..2024-25` (eval `2025-26`).

## Concrete Test
1. **Model Researcher:** Close `FBQ-561` and `FBQ-569` as `NO EDGE / KILL` (0 live wiring) unless a model beats both (a) a 1-parameter historical side-intercept baseline on F1/F2 AND (b) Kalshi mid on F3 (`q <= 0.05`, `>= 15` ET dates) with non-zero post-fee fills.
2. **Bugs:** Update the Freebuff/harness `DEPLOYABLE_FIX` gate so a study cannot emit `DEPLOYABLE FIX` when `f3_calibration` loses to Kalshi mid (`delta_brier >= 0`) or has `0` passing F3 calibration cells; rename `frozen_evaluator --blind`'s `PROMOTE_OK` to `REPRO_OK` (or fail promotion when `brier_skill_vs_market <= 0`).
