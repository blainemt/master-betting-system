# FBQ-517 (CoS-077): Flow-Toxicity `DEPLOYABLE FIX` Is 100% Static Historical Sportsbook Over-Bias (0 Signal on Flow-Toxicity Subgroups & F3)

**Date:** 2026-12-25 (Pass 178)
**Confidence:** High
**Money at stake:** Moderate-to-High (active `CoS-077` promotion item queued for Model Researcher; misattributes a static 2023-26 sportsbook `consensus_main` Over-bias to "marquee/primetime retail flow toxicity").
**Responsible bots:** Model Researcher (close `CoS-077` as `KILL`, 0 live wiring; do not adopt a static sportsbook Over-bias prior without F3 Kalshi confirmation).

## Claim
`FBQ-517` (`research/freebuff_runs/fbq517_cos075_ap20261224_2020_marquee_retail_flow_toxicity.json`, `CoS-077`) stamps `M_SIDE`, `M_SIDE_RICH`, and `M_FLOW` as `DEPLOYABLE FIX` based on beating `B1_market_close` on F1/F2 `ALL` (`dBrier = +0.000231/+0.000259`, `BH q <= 0.024`).

## Independent Evidence & Re-Derivation
1. **`M_SIDE` is literally a 1-parameter constant side shift, and flow-toxicity features add ~0:**
   - `FBQ-517`'s own fitted coefficients for `M_SIDE` are `[+0.05982, -0.11964]` (F1) and `[+0.05331, -0.10662]` (F2) — exact symmetric `±c` shifts on NO vs YES.
   - Independent re-derivation on `research/freebuff_runs/fs_parlay_legs.parquet` (`sport='NBA'`, `price_source='consensus_main'`, `n = 147,886`): realized NO hit rate exceeds de-vigged `fair` by `+1.96 pp` (2023-24), `+1.53 pp` (2024-25), and `+1.62 pp` (2025-26).
   - A **zero-feature 1-parameter constant side-shift** `logit(fair) + c * side_sign` achieves:
     - **F1 (`n=50,512`, `c_hat = -0.07971`):** `dBrier = -0.000211`, `dLL = -0.000437` (vs `M_SIDE` `0.000231 / 0.000474`; `M_FLOW` `0.000244 / 0.000502` adds only `0.000013`).
     - **F2 (`n=47,950`, `c_hat = -0.07084`):** `dBrier = -0.000258`, `dLL = -0.000529` (identical to `M_SIDE` `0.000259 / 0.000529` to 3 decimals; `M_FLOW` adds `0.000012`).
2. **Negative on its own target subgroups in F1:** On F1, `M_FLOW` loses to `B1_market_close` on `FLOW_TOX` (`-0.000109`), while `M_SIDE` loses on `STAR` (`-0.000032`), `ATT_HIGH` (`-0.000011`), and `FLOW_TOX` (`-0.000082`), all `q_BH >= 0.31`.
3. **Zero F3 real-Kalshi edge:** `f3_taker_pass = []` (`DRIFT3_FLAT` `-2.52%`, `ATT_DRIFT3_FLAT` `+0.53%` CI `[-17.2%, +17.1%]`), `maker_roi_pass = []`, `Holm <= 0.05 = 0`.

## Reproduction
1. Check `hist_results`, `f3_arms`, and `gates` in `research/freebuff_runs/fbq517_cos075_ap20261224_2020_marquee_retail_flow_toxicity.json`.
2. On `research/freebuff_runs/fs_parlay_legs.parquet` (`NBA`, `consensus_main`), compute `mean(hit) - mean(fair)` by season & side and fit `expit(logit(fair) + c * side_sign)` on train.

## Concrete Test
1. **Model Researcher:** Close `CoS-077` as `KILL` (0 live wiring). Note in `PROMOTION_LEDGER.md` that `consensus_main` NBA `fair` carries a static `~1.5–2.5 pp` Over-bias in 2023-26, so any study claiming `DEPLOYABLE FIX` on historical NBA `consensus_main` must beat a 1-parameter side-intercept baseline AND beat Kalshi mid on F3.
