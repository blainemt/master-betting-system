# SLQ-018: Exact Discrete Integer-Contract Bankroll-Compounding Ledger ($10 -> $1M) Under $1 Minimums, Cent-Rounded Fees & Liquidity Caps

**Verdict: NO EDGE.** Confidence: **high** that the discrete $1-minimum / cent-fee / integer-contract tax and ruin dynamics dominate small bankrolls; **moderate** for the conditional hypothetical-edge frontier; **unknown** for any live executable edge (the e_net grid is imposed, not estimated from a verified model).

## 1. Strongest counterargument (tested first)
At $10-$50 bankrolls on Kalshi, the $1 minimum stake, integer-contract rounding `floor(target/cost)`, cent-rounded fees, and finite per-market caps create a discrete tax that continuous fractional-Kelly formulas hide. Even with a genuine net per-leg edge, $10-start paths can ruin before reaching $100. In this exact ledger (F2, 3-year horizon, cap $250, H=1.0):
- At B0=$10, e_net=+2%, singles/frac_0.25: P(ruin < $1) = 69.5%, P($100) = 30.6%, P($1k) = 17.3%, median terminal = $0.00.
- At B0=$10, e_net=+5%, 2-leg combo with two-phase switch=$100: P(ruin) = 53.0%, P($100) = 47.9%, P($1M) = 0.0%, median terminal = $0.00.
- At B0=$25, e_net=+5%, 2-leg combo/frac_0.25: P(ruin) = 40.5%, P($100) = 70.2%, P($1M) = 0.0%.
- This supports the counterargument: the $1 floor and discrete contract granularity make small-bankroll compounding a ruin-dominated regime unless edge is large, the bankroll is higher, or a bootstrap switch policy is used.

## 2. What was built
- Exact discrete integer-contract dynamic ledger: daily chronological settlement with exact integer contract counts, $1 minimum stake, cent-rounded taker fees, and per-market liquidity caps; no continuous log-growth shortcut in the primary results.
- 10,000 date-block-bootstrap paths per cell (circular blocks of 5 active dates), with within-day cross-game correlation from a Gaussian copula using separate F1/F2 rho estimates.
- Full grid: 6 starting bankrolls x 6 ticket ladders x 7 e_net x 5 H x 4 per-market caps x 8 sizing policies, over 1-year and 3-year horizons (69,888 cells across both folds); every cell is in the JSON grid.
- Ladders: singles, 2-leg, 3-leg, 4-leg combos, 10x-50x barbell, 2-stage sequential rollover. Policies: flat $1, 0.10x/0.25x/0.50x fractional Kelly, drawdown-governor Kelly, two-phase bootstrap with switch $50/$100/$250.
- e_net is a true net per-leg edge after fee/spread: `p_leg = (ask_leg + fee(ask_leg)) * (1 + e_net)` clipped; combos additionally pay the RFQ haircut H via `cost = prod(ask)/H + fee(prod/H)`.

## 3. Empirical inputs, coverage, and calibration
| Fold | Season | n_days | date_min | date_max | calendar span | 1y active days | 3y active days | n_legs_input | rho (date-clustered 95% CI) |
|---|---|---:|---|---|---:|---:|---:|---:|---|
| F1 | 2024-25 | 198 | 2024-09-05 | 2025-04-17 | 225 | 198 | 594 | 325,396 | 0.00037 [0.00016, 0.00061] |
| F2 | 2025-26 | 196 | 2025-09-04 | 2026-04-16 | 225 | 196 | 588 | 315,681 | 0.00019 [0.00000, 0.00044] |

- Nov 28-29 excluded from all inputs and metrics. Real Kalshi combo calibration: 48 active dates, median 5.0 tickets/day (mean 6.5, p25 2.75, p75 9.0, max 28); we use 5 ticket opportunities per slate day.
- RFQ fills: 165 rows, fill/fair_a median 0.589 (IQR 0.435-0.821), median legs 34. The H stress grid spans 0.65-1.00.
- Exact fee table ($ per $1-payout contract): p=0.05: taker 0.01, maker 0.01; p=0.10: taker 0.01, maker 0.01; p=0.25: taker 0.02, maker 0.01; p=0.50: taker 0.02, maker 0.01; p=0.75: taker 0.02, maker 0.01; p=0.90: taker 0.01, maker 0.01; p=0.95: taker 0.01, maker 0.01.
- Horizon mapping: one empirical season covers one calendar year including off-season no-slate days, so a 365-day horizon uses one season of active slate dates (198/196) and a 1,095-day horizon uses three seasons (594/588) via date-block bootstrap. Date ranges per cell equal the fold ranges above; n_days >= 196 clears the 14-day TOO SHORT flag.
- The smallest cells have n_days >= 196 (well above the 14-day TOO SHORT flag); per-cell date ranges equal the fold ranges above.

## 4. Selected exact-ledger cells (F2, 3-year horizon, cap $250, e_net=+5%)
Columns: P(ruin) 1y/3y; P(reach $100/$1k/$10k) at 3y; P($1M) 1y/3y; terminal median/p10/p90 at 3y; conditional median days to $1M at 3y.

| Fold | Ladder | H | e_net | B0 | cap | Policy | P(ruin) 1y/3y | P($100) | P($1k) | P($10k) | P($1M) 1y/3y | Median | p10 | p90 | med days $1M |
|---|---|---:|---:|---:|---:|---|---|---|---|---|---|---|---|---|---|---|
| F2 | singles | 1.00 | +0.05 | $10 | $250 | flat_1 | 0.387/0.408 | 0.564 | 0.000 | 0.000 | 0.000/0.000 | $131.88 | $0.00 | $332.56 | n/a |
| F2 | singles | 1.00 | +0.05 | $10 | $250 | frac_0.25 | 0.399/0.445 | 0.552 | 0.422 | 0.274 | 0.000/0.000 | $85.70 | $0.00 | $33,281.20 | n/a |
| F2 | singles | 1.00 | +0.05 | $10 | $250 | twophase_sw100 | 0.387/0.408 | 0.564 | 0.343 | 0.203 | 0.000/0.000 | $88.97 | $0.00 | $24,067.90 | n/a |
| F2 | singles | 1.00 | +0.05 | $100 | $250 | flat_1 | 0.001/0.013 | 1.000 | 0.000 | 0.000 | 0.000/0.000 | $278.36 | $125.03 | $431.89 | n/a |
| F2 | singles | 1.00 | +0.05 | $100 | $250 | frac_0.25 | 0.031/0.116 | 1.000 | 0.706 | 0.493 | 0.000/0.000 | $7,531.77 | $0.00 | $48,077.70 | n/a |
| F2 | singles | 1.00 | +0.05 | $100 | $250 | twophase_sw100 | 0.002/0.023 | 1.000 | 0.631 | 0.426 | 0.000/0.000 | $2,624.32 | $70.13 | $45,782.80 | n/a |
| F2 | singles | 1.00 | +0.05 | $2500 | $250 | flat_1 | 0.000/0.000 | 1.000 | 1.000 | 0.000 | 0.000/0.000 | $2,678.36 | $2,525.03 | $2,831.89 | n/a |
| F2 | singles | 1.00 | +0.05 | $2500 | $250 | frac_0.25 | 0.001/0.024 | 1.000 | 1.000 | 0.805 | 0.000/0.000 | $34,714.70 | $211.83 | $69,838.20 | n/a |
| F2 | singles | 1.00 | +0.05 | $2500 | $250 | twophase_sw100 | 0.000/0.007 | 1.000 | 1.000 | 0.805 | 0.000/0.000 | $34,714.70 | $157.25 | $69,838.20 | n/a |
| F2 | combo2 | 1.00 | +0.05 | $10 | $250 | flat_1 | 0.515/0.522 | 0.479 | 0.003 | 0.000 | 0.000/0.000 | $0.00 | $0.00 | $618.16 | n/a |
| F2 | combo2 | 1.00 | +0.05 | $10 | $250 | frac_0.25 | 0.574/0.616 | 0.440 | 0.373 | 0.321 | 0.000/0.000 | $0.00 | $0.00 | $87,818.30 | n/a |
| F2 | combo2 | 1.00 | +0.05 | $10 | $250 | twophase_sw100 | 0.515/0.530 | 0.479 | 0.383 | 0.305 | 0.000/0.000 | $0.00 | $0.00 | $76,992.30 | n/a |
| F2 | combo2 | 1.00 | +0.05 | $100 | $250 | flat_1 | 0.007/0.023 | 1.000 | 0.009 | 0.000 | 0.000/0.000 | $467.13 | $201.77 | $752.97 | n/a |
| F2 | combo2 | 1.00 | +0.05 | $100 | $250 | frac_0.25 | 0.143/0.244 | 1.000 | 0.745 | 0.624 | 0.000/0.000 | $33,886.10 | $0.00 | $112,986.00 | n/a |
| F2 | combo2 | 1.00 | +0.05 | $100 | $250 | twophase_sw100 | 0.019/0.069 | 1.000 | 0.742 | 0.585 | 0.000/0.000 | $24,407.20 | $54.95 | $107,873.00 | n/a |
| F2 | combo2 | 1.00 | +0.05 | $2500 | $250 | flat_1 | 0.000/0.000 | 1.000 | 1.000 | 0.000 | 0.000/0.000 | $2,867.13 | $2,603.73 | $3,152.97 | n/a |
| F2 | combo2 | 1.00 | +0.05 | $2500 | $250 | frac_0.25 | 0.014/0.094 | 1.000 | 1.000 | 0.846 | 0.000/0.000 | $71,847.20 | $22.75 | $138,859.00 | n/a |
| F2 | combo2 | 1.00 | +0.05 | $2500 | $250 | twophase_sw100 | 0.001/0.031 | 1.000 | 1.000 | 0.839 | 0.000/0.000 | $71,832.20 | $85.38 | $138,859.00 | n/a |
| F2 | combo4 | 1.00 | +0.05 | $10 | $250 | flat_1 | 0.680/0.685 | 0.324 | 0.113 | 0.000 | 0.000/0.000 | $0.00 | $0.00 | $1,023.35 | n/a |
| F2 | combo4 | 1.00 | +0.05 | $10 | $250 | frac_0.25 | 0.841/0.868 | 0.265 | 0.163 | 0.130 | 0.000/0.000 | $0.00 | $0.00 | $114,769.00 | n/a |
| F2 | combo4 | 1.00 | +0.05 | $10 | $250 | twophase_sw100 | 0.688/0.708 | 0.324 | 0.260 | 0.199 | 0.000/0.000 | $0.00 | $0.00 | $54,331.70 | n/a |
| F2 | combo4 | 1.00 | +0.05 | $100 | $250 | flat_1 | 0.047/0.070 | 1.000 | 0.294 | 0.000 | 0.000/0.000 | $760.24 | $217.33 | $1,300.90 | n/a |
| F2 | combo4 | 1.00 | +0.05 | $100 | $250 | frac_0.25 | 0.535/0.631 | 1.000 | 0.502 | 0.374 | 0.000/0.000 | $0.00 | $0.00 | $226,638.00 | n/a |
| F2 | combo4 | 1.00 | +0.05 | $100 | $250 | twophase_sw100 | 0.095/0.164 | 1.000 | 0.767 | 0.603 | 0.000/0.000 | $27,507.70 | $0.00 | $107,759.00 | n/a |
| F2 | combo4 | 1.00 | +0.05 | $2500 | $250 | flat_1 | 0.000/0.000 | 1.000 | 1.000 | 0.000 | 0.000/0.000 | $3,161.93 | $2,672.40 | $3,700.90 | n/a |
| F2 | combo4 | 1.00 | +0.05 | $2500 | $250 | frac_0.25 | 0.233/0.348 | 1.000 | 1.000 | 0.707 | 0.000/0.000 | $118,141.00 | $0.00 | $274,166.00 | n/a |
| F2 | combo4 | 1.00 | +0.05 | $2500 | $250 | twophase_sw100 | 0.004/0.038 | 1.000 | 1.000 | 0.848 | 0.000/0.000 | $71,834.20 | $136.11 | $138,859.00 | n/a |
| F2 | barbell_10_50x | 1.00 | +0.05 | $10 | $250 | flat_1 | 0.593/0.600 | 0.403 | 0.019 | 0.000 | 0.000/0.000 | $0.00 | $0.00 | $716.71 | n/a |
| F2 | barbell_10_50x | 1.00 | +0.05 | $10 | $250 | frac_0.25 | 0.690/0.738 | 0.353 | 0.270 | 0.230 | 0.000/0.000 | $0.00 | $0.00 | $99,887.10 | n/a |
| F2 | barbell_10_50x | 1.00 | +0.05 | $10 | $250 | twophase_sw100 | 0.595/0.612 | 0.403 | 0.311 | 0.228 | 0.000/0.000 | $0.00 | $0.00 | $55,763.50 | n/a |
| F2 | barbell_10_50x | 1.00 | +0.05 | $100 | $250 | flat_1 | 0.019/0.043 | 1.000 | 0.053 | 0.000 | 0.000/0.000 | $525.78 | $191.35 | $894.01 | n/a |
| F2 | barbell_10_50x | 1.00 | +0.05 | $100 | $250 | frac_0.25 | 0.268/0.412 | 1.000 | 0.640 | 0.517 | 0.000/0.000 | $8,884.52 | $0.00 | $143,225.00 | n/a |
| F2 | barbell_10_50x | 1.00 | +0.05 | $100 | $250 | twophase_sw100 | 0.038/0.092 | 1.000 | 0.762 | 0.581 | 0.000/0.000 | $23,206.20 | $39.94 | $104,267.00 | n/a |
| F2 | barbell_10_50x | 1.00 | +0.05 | $2500 | $250 | flat_1 | 0.000/0.000 | 1.000 | 1.000 | 0.000 | 0.000/0.000 | $2,925.99 | $2,599.33 | $3,294.01 | n/a |
| F2 | barbell_10_50x | 1.00 | +0.05 | $2500 | $250 | frac_0.25 | 0.057/0.194 | 1.000 | 1.000 | 0.786 | 0.000/0.000 | $80,868.60 | $0.00 | $175,034.00 | n/a |
| F2 | barbell_10_50x | 1.00 | +0.05 | $2500 | $250 | twophase_sw100 | 0.002/0.018 | 1.000 | 1.000 | 0.844 | 0.000/0.000 | $71,597.70 | $105.75 | $138,859.00 | n/a |
| F2 | combo2 | 0.72 | +0.05 | $100 | $250 | frac_0.25 | 0.999/1.000 | 1.000 | 0.000 | 0.000 | 0.000/0.000 | $0.00 | $0.00 | $0.00 | n/a |
| F2 | combo2 | 0.72 | +0.05 | $100 | $250 | twophase_sw100 | 0.988/1.000 | 1.000 | 0.000 | 0.000 | 0.000/0.000 | $0.00 | $0.00 | $0.00 | n/a |
| F2 | combo4 | 0.72 | +0.05 | $100 | $250 | frac_0.25 | 0.978/0.996 | 1.000 | 0.035 | 0.006 | 0.000/0.000 | $0.00 | $0.00 | $0.00 | n/a |
| F2 | combo4 | 0.72 | +0.05 | $100 | $250 | twophase_sw100 | 0.808/0.974 | 1.000 | 0.000 | 0.000 | 0.000/0.000 | $0.00 | $0.00 | $0.00 | n/a |
| F2 | barbell_10_50x | 0.72 | +0.05 | $100 | $250 | frac_0.25 | 0.992/1.000 | 1.000 | 0.004 | 0.000 | 0.000/0.000 | $0.00 | $0.00 | $0.00 | n/a |
| F2 | barbell_10_50x | 0.72 | +0.05 | $100 | $250 | twophase_sw100 | 0.949/0.999 | 1.000 | 0.000 | 0.000 | 0.000/0.000 | $0.00 | $0.00 | $0.00 | n/a |

Selected H=0.72 RFQ-haircut rows are included above (B0=$100); all H levels and every cell are in the JSON grid.

## 5. Minimum true net edge e_min(B0)
Grid threshold: minimum tested e_net for which at least one configuration attains the stated condition. Null means no tested e reached it. Joint = P(ruin)<0.25 and P($1M)>=0.05.

| Fold | Horizon | B0 | e_min ruin<0.25 | e_min P($1M)>=0.05 | e_min joint | Example joint config (ladder, H, cap, policy, P ruin, P $1M, median) |
|---|---|---:|---:|---:|---:|---|
| F1 | 1y | $10 | 0.08 | 0.08 | None | n/a |
| F1 | 1y | $25 | 0.03 | 0.08 | None | n/a |
| F1 | 1y | $50 | 0.0 | 0.08 | 0.08 | combo3, H=1.00, cap=$5000, frac_0.25, ruin=0.152, P1M=0.095, med=$17,961.70 |
| F1 | 1y | $100 | -0.02 | 0.08 | 0.08 | combo3, H=1.00, cap=$5000, frac_0.25, ruin=0.099, P1M=0.123, med=$42,165.20 |
| F1 | 1y | $500 | -0.02 | 0.05 | 0.05 | combo3, H=1.00, cap=$5000, frac_0.25, ruin=0.168, P1M=0.050, med=$2,301.07 |
| F1 | 1y | $2500 | -0.02 | 0.03 | 0.05 | combo4, H=1.00, cap=$5000, frac_0.10, ruin=0.004, P1M=0.064, med=$20,567.60 |
| F1 | 3y | $10 | None | 0.03 | None | n/a |
| F1 | 3y | $25 | 0.05 | 0.02 | 0.05 | combo2, H=1.00, cap=$5000, twophase_sw250, ruin=0.210, P1M=0.066, med=$234.34 |
| F1 | 3y | $50 | 0.03 | 0.02 | 0.05 | combo2, H=1.00, cap=$5000, twophase_sw250, ruin=0.076, P1M=0.081, med=$245.65 |
| F1 | 3y | $100 | 0.01 | 0.02 | 0.03 | combo2, H=1.00, cap=$5000, twophase_sw100, ruin=0.190, P1M=0.087, med=$120.42 |
| F1 | 3y | $500 | -0.02 | 0.01 | 0.02 | rollover2stage, H=1.00, cap=$5000, twophase_sw250, ruin=0.018, P1M=0.067, med=$208.23 |
| F1 | 3y | $2500 | -0.02 | 0.0 | 0.01 | rollover2stage, H=1.00, cap=$5000, twophase_sw250, ruin=0.012, P1M=0.079, med=$210.49 |
| F2 | 1y | $10 | 0.08 | 0.08 | None | n/a |
| F2 | 1y | $25 | 0.03 | 0.08 | 0.08 | combo3, H=1.00, cap=$5000, frac_0.25, ruin=0.234, P1M=0.070, med=$8,206.88 |
| F2 | 1y | $50 | 0.0 | 0.08 | 0.08 | combo3, H=1.00, cap=$5000, frac_0.25, ruin=0.140, P1M=0.094, med=$22,581.80 |
| F2 | 1y | $100 | -0.02 | 0.08 | 0.08 | combo3, H=1.00, cap=$5000, frac_0.25, ruin=0.086, P1M=0.119, med=$52,836.90 |
| F2 | 1y | $500 | -0.02 | 0.05 | 0.05 | combo3, H=1.00, cap=$5000, frac_0.25, ruin=0.147, P1M=0.053, med=$2,892.31 |
| F2 | 1y | $2500 | -0.02 | 0.03 | 0.05 | combo4, H=1.00, cap=$5000, frac_0.10, ruin=0.004, P1M=0.056, med=$18,638.00 |
| F2 | 3y | $10 | 0.08 | 0.03 | 0.08 | singles, H=1.00, cap=$5000, frac_0.25, ruin=0.242, P1M=0.052, med=$21,648.30 |
| F2 | 3y | $25 | 0.05 | 0.02 | 0.05 | combo2, H=1.00, cap=$5000, twophase_sw250, ruin=0.229, P1M=0.064, med=$230.99 |
| F2 | 3y | $50 | 0.02 | 0.02 | 0.05 | combo2, H=1.00, cap=$5000, twophase_sw250, ruin=0.084, P1M=0.076, med=$242.51 |
| F2 | 3y | $100 | 0.0 | 0.02 | 0.03 | combo2, H=1.00, cap=$5000, twophase_sw100, ruin=0.191, P1M=0.089, med=$99.08 |
| F2 | 3y | $500 | -0.02 | 0.01 | 0.02 | rollover2stage, H=1.00, cap=$5000, twophase_sw250, ruin=0.019, P1M=0.069, med=$204.58 |
| F2 | 3y | $2500 | -0.02 | 0.0 | 0.01 | rollover2stage, H=1.00, cap=$5000, twophase_sw250, ruin=0.011, P1M=0.077, med=$207.70 |

## 6. Exact discrepancy vs SLQ-014 continuous approximation
SLQ-014 used a second-order continuous log-growth approximation with cap normalization at starting bankroll and produced non-physical terminal wealth at H>=0.75. Stored F2 five-season B0=$10 cap=$250 values:

| Policy | H | P($1M) | P($1k) | P(ruin) | Median terminal | p10 | p90 |
|---|---:|---:|---:|---:|---:|---:|---:|
| flat_1 | 0.65 | 0.0000 | 0.0006 | 0.5848 | 6.312e-01 | 3.886e-02 | 1.005e+01 |
| flat_1 | 0.75 | 1.0000 | 1.0000 | 0.0000 | 1.498e+27 | 7.636e+25 | 2.863e+28 |
| flat_1 | 0.80 | 1.0000 | 1.0000 | 0.0000 | 9.024e+39 | 4.286e+38 | 1.820e+41 |
| flat_1 | 0.90 | 1.0000 | 1.0000 | 0.0000 | 5.126e+63 | 2.276e+62 | 1.116e+65 |
| frac_0.25 | 0.65 | 0.0000 | 0.0000 | 0.0778 | 4.666e+00 | 1.144e+00 | 1.865e+01 |
| frac_0.25 | 0.75 | 1.0000 | 1.0000 | 0.0000 | 5.123e+14 | 1.085e+14 | 2.394e+15 |
| frac_0.25 | 0.80 | 1.0000 | 1.0000 | 0.0000 | 2.994e+21 | 5.873e+20 | 1.497e+22 |
| frac_0.25 | 0.90 | 1.0000 | 1.0000 | 0.0000 | 3.141e+34 | 5.438e+33 | 1.768e+35 |

On our own F2 empirical ticket stream (3-year horizon, e_net=+5%), the exact ledger vs the replicated SLQ-014-style continuous engine differs sharply:

| Ladder | H | B0 | Policy | Exact P(ruin) | Cont P(ruin) | Exact P($1M) | Cont P($1M) | Exact median | Cont median |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|
| singles | 1.00 | $10 | flat_1 | 0.408 | 0.370 | 0.000 | 0.132 | $131.88 | $2.639e+01 |
| singles | 1.00 | $10 | frac_0.25 | 0.445 | 0.114 | 0.000 | 0.059 | $85.70 | $4.920e+02 |
| singles | 1.00 | $100 | flat_1 | 0.013 | 0.000 | 0.000 | 0.000 | $278.36 | $3.747e+02 |
| singles | 1.00 | $100 | frac_0.25 | 0.116 | 0.046 | 0.000 | 0.140 | $7,531.77 | $4.920e+03 |
| combo2 | 1.00 | $10 | flat_1 | 0.522 | 0.772 | 0.000 | 0.049 | $0.00 | $1.006e-05 |
| combo2 | 1.00 | $10 | frac_0.25 | 0.616 | 0.208 | 0.000 | 0.193 | $0.00 | $7.457e+02 |
| combo2 | 1.00 | $100 | flat_1 | 0.023 | 0.000 | 0.000 | 0.000 | $467.13 | $1.415e+03 |
| combo2 | 1.00 | $100 | frac_0.25 | 0.244 | 0.134 | 0.000 | 0.275 | $33,886.10 | $7.457e+03 |
| combo4 | 1.00 | $10 | flat_1 | 0.685 | 1.000 | 0.000 | 0.000 | $0.00 | $6.406e-52 |
| combo4 | 1.00 | $10 | frac_0.25 | 0.868 | 0.832 | 0.000 | 0.022 | $0.00 | $2.737e-06 |
| combo4 | 1.00 | $100 | flat_1 | 0.070 | 0.003 | 0.000 | 0.091 | $760.24 | $7.751e+03 |
| combo4 | 1.00 | $100 | frac_0.25 | 0.631 | 0.783 | 0.000 | 0.034 | $0.00 | $2.737e-05 |
| barbell_10_50x | 1.00 | $10 | flat_1 | 0.600 | 0.991 | 0.000 | 0.001 | $0.00 | $7.779e-18 |
| barbell_10_50x | 1.00 | $10 | frac_0.25 | 0.738 | 0.449 | 0.000 | 0.105 | $0.00 | $3.108e+00 |
| barbell_10_50x | 1.00 | $100 | flat_1 | 0.043 | 0.000 | 0.000 | 0.007 | $525.78 | $1.900e+03 |
| barbell_10_50x | 1.00 | $100 | frac_0.25 | 0.412 | 0.353 | 0.000 | 0.151 | $8,884.52 | $3.108e+01 |
| combo2 | 0.72 | $10 | flat_1 | 1.000 | 1.000 | 0.000 | 0.000 | $0.00 | $5.356e-35 |
| combo2 | 0.72 | $10 | frac_0.25 | 1.000 | 1.000 | 0.000 | 0.000 | $0.00 | $1.707e-14 |
| combo2 | 0.72 | $100 | flat_1 | 1.000 | 0.793 | 0.000 | 0.000 | $0.00 | $3.199e-01 |
| combo2 | 0.72 | $100 | frac_0.25 | 1.000 | 1.000 | 0.000 | 0.000 | $0.00 | $1.707e-13 |
| combo4 | 0.72 | $10 | flat_1 | 0.984 | 1.000 | 0.000 | 0.000 | $0.00 | $4.749e-58 |
| combo4 | 0.72 | $10 | frac_0.25 | 0.999 | 1.000 | 0.000 | 0.000 | $0.00 | $1.141e-17 |
| combo4 | 0.72 | $100 | flat_1 | 0.856 | 0.428 | 0.000 | 0.000 | $0.00 | $1.663e+00 |
| combo4 | 0.72 | $100 | frac_0.25 | 0.996 | 1.000 | 0.000 | 0.000 | $0.00 | $1.141e-16 |
| barbell_10_50x | 0.72 | $10 | flat_1 | 0.999 | 1.000 | 0.000 | 0.000 | $0.00 | $1.102e-40 |
| barbell_10_50x | 0.72 | $10 | frac_0.25 | 1.000 | 1.000 | 0.000 | 0.000 | $0.00 | $2.829e-15 |
| barbell_10_50x | 0.72 | $100 | flat_1 | 0.992 | 0.652 | 0.000 | 0.000 | $0.00 | $4.823e-01 |
| barbell_10_50x | 0.72 | $100 | frac_0.25 | 1.000 | 1.000 | 0.000 | 0.000 | $0.00 | $2.829e-14 |

- The continuous engine reports materially different ruin and $1M reach probabilities on the same outcomes; SLQ-014 continuous approximations produced $1e21-$1e63 median terminals at H=0.80-0.90, while the exact integer ledger with the $1 floor and cap never produces those non-physical terminal paths. The discrepancy is driven by integer rounding, the $1 minimum, per-market cap, and log-approximation compounding.

## 7. Policy comparisons and multiplicity correction
Paired path-level comparisons vs flat_1 for the same (fold, ladder, H, e, B0, cap):

| Metric | tests | raw p<0.05 | BH q<0.05 | Holm q<0.05 | BH positive / negative | min BH q | min Holm q |
|---|---:|---:|---:|---:|---|---:|---:|
| p_diff_r1k_3 | 61152 | 35688 | 35127 | 30867 | 23941 / 0 | 0 | 0 |
| p_diff_ruin_3 | 61152 | 45663 | 45222 | 40827 | 24269 / 0 | 0 | 0 |
| p_diff_r1m_3 | 61152 | 5873 | 5071 | 4089 | 4210 / 0 | 0 | 0 |

- These are paired differences vs flat_1 in reach-$1k at 3y, ruin at 3y, and reach-$1M at 3y, corrected across all 61,152 non-flat cells. Significance shows sizing differences exist; it does not certify a real-market edge.

## 8. Statistical rigor, limitations, and confidence
- Date-clustered 95% CIs for cross-game rho: F1 0.00037 [0.00016, 0.00061], F2 0.00019 [0.00000, 0.00044] (1,000 date-bootstrap draws).
- Headline probability CIs are in JSON `headline_wilson_ci` as Wilson 95% intervals on 10,000 date-block-bootstrap paths; probabilities near 0.05-0.50 have Monte Carlo SE about 0.2-0.5 pp.
- Separate F1 (2024-25) and F2 (2025-26) streams; zero fitting on outcomes, zero Nov 28-29 inclusion, chronological block bootstrap preserving within-day cross-game correlation.
- Limitations: e_net is hypothetical and not a verified OOS model edge; historical asks are book/translated proxies; no same-game/player correlation is added because tickets sample distinct games; base ledger uses taker fees; rollover uses a two-day cycle and sizing applies to stage 1.
- Verdict: **NO EDGE**. The exact ledger quantifies a severe small-bankroll discrete tax and gives a conditional frontier; it does not verify any live edge. Confidence: high for the ruin-tax mechanism, moderate for the hypothetical frontier, unknown for live execution.

Artifacts: `slq018_exact_integer_ledger_compounding_rfq_drag_small_bankroll.py`, `.json`, `.md`, `slq018_sim.c`.
