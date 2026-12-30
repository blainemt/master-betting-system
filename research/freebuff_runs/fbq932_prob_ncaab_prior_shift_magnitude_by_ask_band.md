# FBQ-932: NCAAB prior-shift magnitude by ask band and minutes_to_tip

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Confidence: high.

**Strongest counterargument first:** The NCAAB prior shift is a near-global ~1-2pp ask overpricing; mid-band fees are larger (2c exact taker fee on 20-80c asks) and spreads add 1-3c, so no ask band x minutes_to_tip cell clears fee+half-spread even before drawdown risk.

## Scope, data, and guardrails

- Research only; read-only inputs (parquet/JSONL); no SQLite opened, no bets/Trading API/RFQ, no live model/recorder/watchdog/port 8787/forever2.sh touched, no credentials read, no git commit/push.
- Primary real-ask panel: NCAAB legs from `research/model_continuous/quote_time_log/log/snap_*.parquet` at fixed pregame targets **T-120, T-60, T-30, T-15** (last pregame snapshot with `minutes_to_tip >= target`), both sides, real Kalshi ask `[0.03, 0.99)`, spread `<= 0.05`, outcomes joined from `research/forward_tracker/results.jsonl`; ET `slate_date` computed from `game_start_utc` with `America/New_York` (no UTC string slicing).
- Ask bands: `.03-.10, .10-.20, .20-.30, .30-.40, .40-.50, .50-.60, .60-.70, .70-.80, .80-.90, .90-.99`. Cell = ask band x snapshot target (40 cells).
- Prior shift: `shift = mean(y - ask)` per cell; empirical-Bayes shrinkage to the global shift using method-of-moments between-cell variance `tau^2` and cell sampling variance `mean(ask*(1-ask))/n`; `p_eb = clip(ask + shrunk_shift, 0.01, 0.99)`.
- Freeze rule on train: `|shrunk_shift| > fee(band midpoint) + 0.5*mean_spread(cell)`; exact taker fee `ceil(0.07*ask*(1-ask)*100)/100`; positive shift buys the side, negative shift fades by buying the opposite side (same ticker/target) at its real ask.
- Fixed split: Dec-2026 Kalshi train 2026-12-03..2026-12-10, test 2026-12-11..latest settled ET date (2026-12-23); zero game overlap; no Nov 28-29 rows. Canonical FBQ-911 **Design B** rolling-origin 3-fold expanding OOS also evaluated (each ET date OOS once, 15 NCAAB dates).
- Historical NCAAB season walk-forward uses `fs_parlay_legs.parquet` `book_game_contract` (real-vig book proxy; **not a Kalshi ask, no real-ask ROI claim**): train 2024-25 -> test 2025-26 (no 2023-24 rows exist).
- Guardrail 1: `translated_main_fair` rows used = 0. Guardrail 2: ET slate dates used; full F3 audit = 33,736 joined tickers / 22 ET dates (2026-12-03 -> 2026-12-27), full F3 gate = True. Guardrail 3: no maker-priced ROI/EDGE claim and no maker simulation run.

## 1. Coverage

| Panel | Rows | Games | ET dates | Date range |
|---|---:|---:|---:|---|
| Fixed-T target real Kalshi NCAAB legs (all asks, settled) | 99,661 | 727 | 19 | 2026-12-03 -> 2026-12-23 |
| Fixed train 2026-12-03..2026-12-10 | 42,041 | n/a | 8 | 2026-12-03 -> 2026-12-10 |
| Fixed test 2026-12-11..2026-12-23 | 57,620 | n/a | 11 | 2026-12-11 -> 2026-12-23 |
| Design B rolling-origin OOS pooled | 73,480 | 541 | 15 | 2026-12-07 -> 2026-12-23 |

- Train/test game overlap = 0; bad Nov 28-29 dates present = []; fixed test has **11 ET dates (<15)**; Design B OOS has **15 ET dates (>=15)**.
- Median actual minutes_to_tip by target: {"15": 21.3, "30": 52.2, "60": 81.1, "120": 141.0}; target reached fraction: {"15": 1.0, "30": 0.998, "60": 0.995, "120": 0.985}.
- Feature coverage (all targets): {"complement_overround": 1.0, "pre_tip_ask_range": 1.0, "prior_tp_rate_avg": 0.99, "prior_bench_share_avg": 0.99}; box table: {"team_abbrs": 622, "games": 1580, "game_keys_mapped": 840, "prior_tp_rate_avg_coverage": 0.9895846921062401, "prior_bench_share_avg_coverage": 0.9895846921062401, "prior_rot_entropy_avg_coverage": 0.9895846921062401}.

## 2. Historical season walk-forward (book_game_contract proxy)

- Train 2024-25 global shift = -2.599pp, `tau^2` = 0.000434; test 2025-26 raw Brier 0.228436 -> EB Brier 0.227730 (better=True); raw log-loss 0.644079 -> EB 0.641985 (better=True).
- 2025-26 proxy all-row gross shift = -2.556pp, fee-only proxy ROI = -0.1027 (book proxy only, no real-ask claim).

| Season | Band | n | Mean ask | Mean hit | Raw shift (pp) | EB shrunk shift (pp) | EB weight | Fee mid |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 2024-25 | .03-.10 | 284 | 0.0664 | 0.0035 | -6.285 | -5.057 | 0.67 | 0.01 |
| 2024-25 | .10-.20 | 930 | 0.1457 | 0.0785 | -6.724 | -5.757 | 0.77 | 0.01 |
| 2024-25 | .20-.30 | 1,198 | 0.2540 | 0.1853 | -6.873 | -5.735 | 0.73 | 0.02 |
| 2024-25 | .30-.40 | 1,332 | 0.3499 | 0.3086 | -4.130 | -3.699 | 0.72 | 0.02 |
| 2024-25 | .40-.50 | 1,602 | 0.4468 | 0.4295 | -1.737 | -1.962 | 0.74 | 0.02 |
| 2024-25 | .50-.60 | 24,492 | 0.5253 | 0.5018 | -2.354 | -2.360 | 0.98 | 0.02 |
| 2024-25 | .60-.70 | 1,410 | 0.6468 | 0.6298 | -1.700 | -1.944 | 0.73 | 0.02 |
| 2024-25 | .70-.80 | 1,044 | 0.7463 | 0.7251 | -2.120 | -2.261 | 0.71 | 0.02 |
| 2024-25 | .80-.90 | 944 | 0.8504 | 0.8411 | -0.928 | -1.321 | 0.76 | 0.01 |
| 2024-25 | .90-.99 | 922 | 0.9500 | 0.9382 | -1.179 | -1.328 | 0.90 | 0.01 |
| 2025-26 | .03-.10 | 361 | 0.0701 | 0.0222 | -4.791 | -5.057 | 0.67 | 0.01 |
| 2025-26 | .10-.20 | 947 | 0.1480 | 0.0876 | -6.037 | -5.757 | 0.77 | 0.01 |
| 2025-26 | .20-.30 | 1,102 | 0.2523 | 0.2114 | -4.091 | -5.735 | 0.73 | 0.02 |
| 2025-26 | .30-.40 | 1,277 | 0.3506 | 0.3132 | -3.741 | -3.699 | 0.72 | 0.02 |
| 2025-26 | .40-.50 | 1,601 | 0.4541 | 0.4372 | -1.692 | -1.962 | 0.74 | 0.02 |
| 2025-26 | .50-.60 | 24,313 | 0.5254 | 0.5011 | -2.430 | -2.360 | 0.98 | 0.02 |
| 2025-26 | .60-.70 | 1,213 | 0.6499 | 0.6298 | -2.010 | -1.944 | 0.73 | 0.02 |
| 2025-26 | .70-.80 | 1,121 | 0.7491 | 0.7270 | -2.208 | -2.261 | 0.71 | 0.02 |
| 2025-26 | .80-.90 | 914 | 0.8497 | 0.8249 | -2.475 | -1.321 | 0.76 | 0.01 |
| 2025-26 | .90-.99 | 938 | 0.9495 | 0.9424 | -0.706 | -1.328 | 0.90 | 0.01 |

## 3. Shift map by ask band x minutes_to_tip (fixed train, EB shrunk)

Threshold = exact taker fee at band midpoint + 0.5 x cell mean spread (pp). Frozen = |EB shift| > threshold.

| Target | Band | Train n | Mean ask | Mean spread | Raw shift (pp) | EB shrunk (pp) | Threshold (pp) | Frozen | Dir | Test n | Test hit | Test raw shift (pp) |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|
| T-120 | .03-.10 | 1,360 | 0.0626 | 0.0315 | -1.410 | -1.389 | 2.575 | False | -1 | 2,378 | 0.0416 | -1.700 |
| T-120 | .10-.20 | 1,816 | 0.1399 | 0.0320 | -1.492 | -1.451 | 2.602 | False | -1 | 2,191 | 0.1342 | -0.463 |
| T-120 | .20-.30 | 1,012 | 0.2437 | 0.0243 | -3.919 | -3.148 | 3.215 | False | -1 | 1,198 | 0.2262 | -1.624 |
| T-120 | .30-.40 | 513 | 0.3377 | 0.0175 | -2.390 | -1.797 | 2.874 | False | -1 | 763 | 0.3172 | -2.349 |
| T-120 | .40-.50 | 256 | 0.4419 | 0.0136 | +5.809 | +1.123 | 2.682 | False | +1 | 593 | 0.4148 | -2.831 |
| T-120 | .50-.60 | 227 | 0.5468 | 0.0119 | -5.339 | -2.416 | 2.593 | False | -1 | 530 | 0.5491 | +0.209 |
| T-120 | .60-.70 | 391 | 0.6501 | 0.0152 | -1.839 | -1.463 | 2.758 | False | -1 | 632 | 0.6598 | +1.299 |
| T-120 | .70-.80 | 842 | 0.7488 | 0.0203 | +2.200 | +1.117 | 3.017 | False | +1 | 1,040 | 0.7423 | -0.538 |
| T-120 | .80-.90 | 1,292 | 0.8514 | 0.0287 | -1.007 | -1.033 | 2.436 | False | -1 | 1,648 | 0.8307 | -1.954 |
| T-120 | .90-.99 | 2,054 | 0.9447 | 0.0329 | -1.478 | -1.462 | 2.643 | False | -1 | 2,971 | 0.9320 | -1.273 |
| T-60 | .03-.10 | 1,534 | 0.0631 | 0.0304 | -1.484 | -1.459 | 2.521 | False | -1 | 2,477 | 0.0412 | -1.714 |
| T-60 | .10-.20 | 1,983 | 0.1390 | 0.0301 | -2.045 | -1.945 | 2.505 | False | -1 | 2,271 | 0.1339 | -0.446 |
| T-60 | .20-.30 | 1,056 | 0.2425 | 0.0226 | -3.137 | -2.603 | 3.131 | False | -1 | 1,229 | 0.2246 | -1.754 |
| T-60 | .30-.40 | 513 | 0.3379 | 0.0156 | -1.435 | -1.302 | 2.782 | False | -1 | 766 | 0.3185 | -2.191 |
| T-60 | .40-.50 | 258 | 0.4414 | 0.0122 | +4.310 | +0.642 | 2.610 | False | +1 | 601 | 0.4260 | -1.764 |
| T-60 | .50-.60 | 228 | 0.5480 | 0.0112 | -6.118 | -2.655 | 2.561 | True | -1 | 527 | 0.5370 | -0.932 |
| T-60 | .60-.70 | 403 | 0.6507 | 0.0135 | -0.801 | -0.997 | 2.676 | False | -1 | 643 | 0.6547 | +0.830 |
| T-60 | .70-.80 | 851 | 0.7486 | 0.0183 | +1.288 | +0.504 | 2.914 | False | +1 | 1,054 | 0.7438 | -0.363 |
| T-60 | .80-.90 | 1,401 | 0.8510 | 0.0269 | -0.520 | -0.623 | 2.343 | False | -1 | 1,700 | 0.8335 | -1.679 |
| T-60 | .90-.99 | 2,271 | 0.9437 | 0.0315 | -1.104 | -1.107 | 2.573 | False | -1 | 3,069 | 0.9316 | -1.311 |
| T-30 | .03-.10 | 1,673 | 0.0631 | 0.0290 | -1.528 | -1.502 | 2.449 | False | -1 | 2,579 | 0.0407 | -1.697 |
| T-30 | .10-.20 | 2,031 | 0.1390 | 0.0265 | -1.392 | -1.366 | 2.327 | False | -1 | 2,331 | 0.1386 | +0.016 |
| T-30 | .20-.30 | 1,070 | 0.2425 | 0.0184 | -3.320 | -2.741 | 2.922 | False | -1 | 1,237 | 0.2264 | -1.627 |
| T-30 | .30-.40 | 502 | 0.3386 | 0.0134 | -1.785 | -1.480 | 2.668 | False | -1 | 759 | 0.3149 | -2.588 |
| T-30 | .40-.50 | 250 | 0.4400 | 0.0115 | +4.800 | +0.763 | 2.576 | False | +1 | 593 | 0.4283 | -1.464 |
| T-30 | .50-.60 | 231 | 0.5467 | 0.0112 | -6.619 | -2.821 | 2.558 | True | -1 | 528 | 0.5398 | -0.606 |
| T-30 | .60-.70 | 413 | 0.6506 | 0.0124 | +0.070 | -0.593 | 2.619 | False | -1 | 669 | 0.6592 | +1.284 |
| T-30 | .70-.80 | 887 | 0.7488 | 0.0148 | +1.558 | +0.713 | 2.742 | False | +1 | 1,083 | 0.7433 | -0.464 |
| T-30 | .80-.90 | 1,450 | 0.8511 | 0.0229 | -0.556 | -0.650 | 2.145 | False | -1 | 1,762 | 0.8365 | -1.421 |
| T-30 | .90-.99 | 2,338 | 0.9433 | 0.0292 | -1.129 | -1.131 | 2.462 | False | -1 | 3,090 | 0.9307 | -1.350 |
| T-15 | .03-.10 | 1,776 | 0.0624 | 0.0256 | -1.060 | -1.066 | 2.282 | False | -1 | 2,632 | 0.0429 | -1.458 |
| T-15 | .10-.20 | 1,995 | 0.1395 | 0.0223 | -1.820 | -1.745 | 2.116 | False | -1 | 2,331 | 0.1394 | +0.079 |
| T-15 | .20-.30 | 1,052 | 0.2425 | 0.0164 | -3.146 | -2.608 | 2.820 | False | -1 | 1,229 | 0.2197 | -2.304 |
| T-15 | .30-.40 | 496 | 0.3379 | 0.0127 | -1.333 | -1.248 | 2.633 | False | -1 | 762 | 0.3241 | -1.690 |
| T-15 | .40-.50 | 258 | 0.4397 | 0.0119 | +5.260 | +0.956 | 2.593 | False | +1 | 588 | 0.4201 | -2.306 |
| T-15 | .50-.60 | 235 | 0.5480 | 0.0114 | -7.140 | -3.002 | 2.572 | True | -1 | 525 | 0.5371 | -0.867 |
| T-15 | .60-.70 | 412 | 0.6508 | 0.0120 | -0.277 | -0.754 | 2.602 | False | -1 | 681 | 0.6652 | +1.897 |
| T-15 | .70-.80 | 889 | 0.7484 | 0.0138 | +1.647 | +0.774 | 2.689 | False | +1 | 1,084 | 0.7426 | -0.547 |
| T-15 | .80-.90 | 1,536 | 0.8515 | 0.0198 | +0.268 | +0.055 | 1.988 | False | +1 | 1,784 | 0.8397 | -1.136 |
| T-15 | .90-.99 | 2,286 | 0.9428 | 0.0250 | -1.147 | -1.147 | 2.250 | False | -1 | 3,092 | 0.9305 | -1.371 |

- Frozen cells on fixed train: 3 / 40: [{'target': 60, 'band': '.50-.60'}, {'target': 30, 'band': '.50-.60'}, {'target': 15, 'band': '.50-.60'}]

## 4. Frozen-cell selection OOS ROI on real Kalshi asks

| Split | Selected n | Direct / Fade | ET dates | Games | Mean ask | Mean hit | Gross edge (pp) | Post-fee ROI | 95% CI date | 95% CI game | p one-sided (date) | Placebo mean ROI | Placebo p | BH q | Holm p |
|---|---:|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|
| fixed_test | 1580 | 0/1580 | 11 | 248 | 0.4671 | 0.4620 | -0.510 | -0.0515 | [-0.1018, -0.0157] | [-0.1209, +0.0141] | 0.9996 | -0.0556 | 0.4463 | 1.0000 | 1.0000 |
| designB_oos | 548 | 0/548 | 5 | 84 | 0.4697 | 0.4325 | -3.723 | -0.1169 | [-0.2251, -0.0729] | [-0.2147, -0.0150] | 1.0000 | +0.0076 | 1.0000 | 1.0000 | 1.0000 |

Per-target frozen selection (Design B OOS):

| Target | n | Dates | Games | Post-fee ROI | 95% CI date | 95% CI game | p one-sided |
|---|---:|---:|---:|---:|---|---|---:|
| T-60 | 182 | 5 | 82 | -0.1134 | [-0.2288, -0.0656] | [-0.2182, -0.0124] | 1.0000 |
| T-30 | 184 | 5 | 83 | -0.1122 | [-0.2231, -0.0644] | [-0.2144, -0.0103] | 1.0000 |
| T-15 | 182 | 5 | 83 | -0.1251 | [-0.2304, -0.0801] | [-0.2277, -0.0235] | 1.0000 |

## 5. Ask-band x mtt cell ROI ledger (all 80 cells: fixed test 40 + Design B OOS 40)

- Tests = 80; BH q<=0.05 count = 0; Holm<=0.05 count = 0; min BH q = 1.0; min Holm p = 1.0.
- Every cell compared to a price-matched placebo (same market_type/side, ask within +/-0.005, excluding the cell); best cells in the table below.

| Split | Target | Band | n | Mean ask | Mean hit | Raw shift (pp) | Post-fee ROI | 95% CI date | p | Placebo ROI | Placebo p | BH q | Holm p |
|---|---:|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|
| designB_oos | T-15 | .60-.70 | 845 | 0.6468 | 0.6698 | +2.299 | +0.0045 | [-0.0563, +0.0511] | 0.4259 | -0.0060 | 0.3443 | 1.0000 | 1.0000 |
| fixed_test | T-15 | .60-.70 | 681 | 0.6462 | 0.6652 | +1.897 | -0.0015 | [-0.0669, +0.0410] | 0.5055 | -0.0141 | 0.3279 | 1.0000 | 1.0000 |
| designB_oos | T-30 | .60-.70 | 830 | 0.6468 | 0.6651 | +1.828 | -0.0026 | [-0.0651, +0.0483] | 0.5225 | -0.0153 | 0.2623 | 1.0000 | 1.0000 |
| fixed_test | T-30 | .60-.70 | 669 | 0.6464 | 0.6592 | +1.284 | -0.0107 | [-0.0798, +0.0342] | 0.6333 | -0.0164 | 0.4426 | 1.0000 | 1.0000 |
| fixed_test | T-120 | .60-.70 | 632 | 0.6468 | 0.6598 | +1.299 | -0.0105 | [-0.0803, +0.0410] | 0.6377 | -0.0106 | 0.4590 | 1.0000 | 1.0000 |
| designB_oos | T-120 | .60-.70 | 785 | 0.6468 | 0.6573 | +1.055 | -0.0142 | [-0.0839, +0.0394] | 0.6743 | -0.0026 | 0.6557 | 1.0000 | 1.0000 |
| designB_oos | T-60 | .60-.70 | 799 | 0.6470 | 0.6571 | +1.011 | -0.0148 | [-0.0762, +0.0369] | 0.6959 | -0.0068 | 0.6393 | 1.0000 | 1.0000 |
| fixed_test | T-60 | .60-.70 | 643 | 0.6464 | 0.6547 | +0.830 | -0.0175 | [-0.0785, +0.0247] | 0.7425 | +0.0002 | 0.7705 | 1.0000 | 1.0000 |
| fixed_test | T-120 | .50-.60 | 530 | 0.5470 | 0.5491 | +0.209 | -0.0316 | [-0.0679, +0.0210] | 0.8946 | -0.0553 | 0.2295 | 1.0000 | 1.0000 |
| fixed_test | T-15 | .10-.20 | 2,331 | 0.1386 | 0.1394 | +0.079 | -0.0711 | [-0.1714, +0.0349] | 0.9246 | -0.0995 | 0.3443 | 1.0000 | 1.0000 |
| fixed_test | T-30 | .10-.20 | 2,331 | 0.1384 | 0.1386 | +0.016 | -0.0749 | [-0.1733, +0.0372] | 0.9264 | -0.0948 | 0.3115 | 1.0000 | 1.0000 |
| designB_oos | T-60 | .70-.80 | 1,361 | 0.7478 | 0.7480 | +0.017 | -0.0258 | [-0.0533, +0.0045] | 0.9504 | -0.0268 | 0.5082 | 1.0000 | 1.0000 |

## 6. Prediction comparison: EB shift model vs Kalshi ask/mid/B1 close

| Split | Candidate vs baseline | Metric | n | Delta (positive = candidate better) | 95% CI date | p two (date) | Better? | BH q | Holm p |
|---|---|---|---:|---:|---|---:|---|---:|---:|
| fixed_test | p_eb vs ask_raw | brier | 57,620 | +0.000049 | [-0.000133, +0.000169] | 0.5307 | False | 0.5661 | 1.0000 |
| fixed_test | p_eb vs mid | brier | 57,620 | -0.000119 | [-0.000304, +0.000010] | 0.0684 | False | 0.0842 | 0.2735 |
| fixed_test | p_eb vs ask_raw | logloss | 57,620 | +0.000742 | [+0.000220, +0.001104] | 0.0096 | True | 0.0219 | 0.0960 |
| fixed_test | p_eb vs mid | logloss | 57,620 | -0.000505 | [-0.001053, -0.000092] | 0.0196 | False | 0.0348 | 0.1568 |
| designB_oos | p_eb vs ask_raw | brier | 73,480 | +0.000084 | [+0.000000, +0.000152] | 0.0496 | True | 0.0661 | 0.2480 |
| designB_oos | p_eb vs mid | brier | 73,480 | -0.000079 | [-0.000165, -0.000005] | 0.0392 | False | 0.0570 | 0.2352 |
| designB_oos | p_eb vs ask_raw | logloss | 73,480 | +0.000699 | [+0.000247, +0.001035] | 0.0060 | True | 0.0160 | 0.0660 |
| designB_oos | p_eb vs mid | logloss | 73,480 | -0.000437 | [-0.000772, -0.000183] | 0.0008 | False | 0.0026 | 0.0112 |
| fixed_test_b1_subset | p_eb vs b1_close | brier | 1,416 | +0.028464 | [+0.017368, +0.037019] | 0.0008 | True | 0.0026 | 0.0112 |
| fixed_test_b1_subset | p_eb vs mid | brier | 1,416 | -0.000424 | [-0.001515, +0.000616] | 0.4123 | False | 0.4712 | 1.0000 |
| fixed_test_b1_subset | p_eb vs b1_close | logloss | 1,416 | +0.085213 | [+0.049984, +0.114715] | 0.0004 | True | 0.0026 | 0.0064 |
| fixed_test_b1_subset | p_eb vs mid | logloss | 1,416 | -0.000564 | [-0.002744, +0.001529] | 0.5799 | False | 0.5799 | 1.0000 |
| designB_oos_b1_subset | p_eb vs b1_close | brier | 1,416 | +0.027818 | [+0.016791, +0.036283] | 0.0008 | True | 0.0026 | 0.0112 |
| designB_oos_b1_subset | p_eb vs mid | brier | 1,416 | -0.001070 | [-0.002056, -0.000228] | 0.0124 | False | 0.0248 | 0.1116 |
| designB_oos_b1_subset | p_eb vs b1_close | logloss | 1,416 | +0.083438 | [+0.047994, +0.113142] | 0.0004 | True | 0.0026 | 0.0064 |
| designB_oos_b1_subset | p_eb vs mid | logloss | 1,416 | -0.002338 | [-0.004368, -0.000382] | 0.0240 | False | 0.0384 | 0.1680 |

- B1_market_close coverage: {"note": "B1 mapping attempted", "coverage_fixed_test": 1416, "coverage_designB_oos": 1416} (partial; cannot certify the EDGE gate alone).

## 7. Feature discovery (4 new candidates, strict WF OOS + BH/Holm)

- `complement_overround`: yes_ask + no_ask - 1 at fixed snapshot (market microstructure / vig double-count).
- `pre_tip_ask_range`: max(ask) - min(ask) over all pregame snapshots for ticker-side (opportunity quality / path volatility).
- `prior_tp_rate_avg`: Nov-2026 NCAAB ESPN player-box team 3PA/FGA rate averaged over both teams (scheme / shot-diet geometry).
- `prior_bench_share_avg`: Nov-2026 NCAAB ESPN player-box non-starter minutes share averaged over both teams (coach / rotation microstructure).

| Feature | Split | Candidate vs baseline | Metric | n | Delta (positive better) | 95% CI date | p two (date) | Better? | BH q | Holm p |
|---|---|---|---|---:|---:|---|---:|---|---:|---:|
| complement_overround | fixed_test | p_feat vs ask_raw | brier | 14,337 | +0.000103 | [+0.000074, +0.000127] | 0.0004 | True | 0.0006 | 0.0128 |
| complement_overround | fixed_test | p_feat vs mid_calc | brier | 14,337 | -0.000084 | [-0.000134, -0.000053] | 0.0004 | False | 0.0006 | 0.0128 |
| complement_overround | fixed_test | p_feat vs ask_raw | logloss | 14,337 | +0.000806 | [+0.000603, +0.000988] | 0.0004 | True | 0.0006 | 0.0128 |
| complement_overround | fixed_test | p_feat vs mid_calc | logloss | 14,337 | -0.000530 | [-0.000830, -0.000256] | 0.0020 | False | 0.0021 | 0.0128 |
| complement_overround | designB_oos | p_feat vs ask_raw | brier | 18,277 | +0.000107 | [+0.000078, +0.000131] | 0.0004 | True | 0.0006 | 0.0128 |
| complement_overround | designB_oos | p_feat vs mid_calc | brier | 18,277 | -0.000076 | [-0.000116, -0.000046] | 0.0004 | False | 0.0006 | 0.0128 |
| complement_overround | designB_oos | p_feat vs ask_raw | logloss | 18,277 | +0.000821 | [+0.000632, +0.000982] | 0.0004 | True | 0.0006 | 0.0128 |
| complement_overround | designB_oos | p_feat vs mid_calc | logloss | 18,277 | -0.000432 | [-0.000709, -0.000103] | 0.0156 | False | 0.0156 | 0.0156 |
| pre_tip_ask_range | fixed_test | p_feat vs ask_raw | brier | 14,337 | +0.000090 | [+0.000050, +0.000145] | 0.0004 | True | 0.0006 | 0.0128 |
| pre_tip_ask_range | fixed_test | p_feat vs mid_calc | brier | 14,337 | -0.000097 | [-0.000155, -0.000035] | 0.0024 | False | 0.0025 | 0.0128 |
| pre_tip_ask_range | fixed_test | p_feat vs ask_raw | logloss | 14,337 | +0.000594 | [+0.000403, +0.000787] | 0.0004 | True | 0.0006 | 0.0128 |
| pre_tip_ask_range | fixed_test | p_feat vs mid_calc | logloss | 14,337 | -0.000742 | [-0.001155, -0.000350] | 0.0016 | False | 0.0018 | 0.0128 |
| pre_tip_ask_range | designB_oos | p_feat vs ask_raw | brier | 18,277 | +0.000090 | [+0.000041, +0.000146] | 0.0012 | True | 0.0015 | 0.0128 |
| pre_tip_ask_range | designB_oos | p_feat vs mid_calc | brier | 18,277 | -0.000093 | [-0.000148, -0.000035] | 0.0008 | False | 0.0010 | 0.0128 |
| pre_tip_ask_range | designB_oos | p_feat vs ask_raw | logloss | 18,277 | +0.000577 | [+0.000349, +0.000759] | 0.0004 | True | 0.0006 | 0.0128 |
| pre_tip_ask_range | designB_oos | p_feat vs mid_calc | logloss | 18,277 | -0.000677 | [-0.001000, -0.000334] | 0.0008 | False | 0.0010 | 0.0128 |
| prior_tp_rate_avg | fixed_test | p_feat vs ask_raw | brier | 14,210 | +0.000069 | [+0.000041, +0.000106] | 0.0004 | True | 0.0006 | 0.0128 |
| prior_tp_rate_avg | fixed_test | p_feat vs mid_calc | brier | 14,210 | -0.000117 | [-0.000144, -0.000089] | 0.0004 | False | 0.0006 | 0.0128 |
| prior_tp_rate_avg | fixed_test | p_feat vs ask_raw | logloss | 14,210 | +0.000582 | [+0.000444, +0.000712] | 0.0004 | True | 0.0006 | 0.0128 |
| prior_tp_rate_avg | fixed_test | p_feat vs mid_calc | logloss | 14,210 | -0.000756 | [-0.001085, -0.000421] | 0.0004 | False | 0.0006 | 0.0128 |
| prior_tp_rate_avg | designB_oos | p_feat vs ask_raw | brier | 18,089 | +0.000061 | [+0.000036, +0.000090] | 0.0004 | True | 0.0006 | 0.0128 |
| prior_tp_rate_avg | designB_oos | p_feat vs mid_calc | brier | 18,089 | -0.000121 | [-0.000143, -0.000095] | 0.0004 | False | 0.0006 | 0.0128 |
| prior_tp_rate_avg | designB_oos | p_feat vs ask_raw | logloss | 18,089 | +0.000563 | [+0.000431, +0.000673] | 0.0004 | True | 0.0006 | 0.0128 |
| prior_tp_rate_avg | designB_oos | p_feat vs mid_calc | logloss | 18,089 | -0.000692 | [-0.000992, -0.000320] | 0.0016 | False | 0.0018 | 0.0128 |
| prior_bench_share_avg | fixed_test | p_feat vs ask_raw | brier | 14,210 | +0.000069 | [+0.000041, +0.000106] | 0.0004 | True | 0.0006 | 0.0128 |
| prior_bench_share_avg | fixed_test | p_feat vs mid_calc | brier | 14,210 | -0.000117 | [-0.000143, -0.000089] | 0.0004 | False | 0.0006 | 0.0128 |
| prior_bench_share_avg | fixed_test | p_feat vs ask_raw | logloss | 14,210 | +0.000582 | [+0.000445, +0.000713] | 0.0004 | True | 0.0006 | 0.0128 |
| prior_bench_share_avg | fixed_test | p_feat vs mid_calc | logloss | 14,210 | -0.000756 | [-0.001085, -0.000420] | 0.0004 | False | 0.0006 | 0.0128 |
| prior_bench_share_avg | designB_oos | p_feat vs ask_raw | brier | 18,089 | +0.000061 | [+0.000037, +0.000090] | 0.0004 | True | 0.0006 | 0.0128 |
| prior_bench_share_avg | designB_oos | p_feat vs mid_calc | brier | 18,089 | -0.000121 | [-0.000144, -0.000095] | 0.0004 | False | 0.0006 | 0.0128 |
| prior_bench_share_avg | designB_oos | p_feat vs ask_raw | logloss | 18,089 | +0.000563 | [+0.000431, +0.000673] | 0.0004 | True | 0.0006 | 0.0128 |
| prior_bench_share_avg | designB_oos | p_feat vs mid_calc | logloss | 18,089 | -0.000693 | [-0.000994, -0.000319] | 0.0016 | False | 0.0018 | 0.0128 |

- Feature calibration family: tests = 32, BH q<=0.05 count = 32, Holm<=0.05 count = 32, min BH q = 0.000556410457039027, min Holm p = 0.01279744051189762. Positive-delta contrasts vs raw ask = 16/16; positive-delta vs Kalshi mid = 0/16 (CI lower >0 vs mid = 0/16).
- Interpretation: every feature improves on the raw ask by shrinking the overpriced ask downward, but every feature is worse than the Kalshi mid; none is a fee-clearing signal or a process win against the mid baseline.
- Feature take-cell ROI tests: 0; details in JSON.

## 8. Gate, interpretation, next branches

- Gate checks: ROI gate OOS=False, beats Kalshi mid Brier=False, beats B1 close Brier=True, Design B OOS dates >=15=True, fixed test dates >=15=False.
- Why it missed: Across the 40 ask-band x minutes_to_tip cells only 3/40 fixed-train cells satisfy |EB shrunk shift| > fee+half-spread (all .50-.60 at T-15/T-30/T-60, EB shift -2.65 to -3.00pp vs threshold ~2.56-2.57pp; max |EB shift| 3.15pp, cell thresholds 1.99-3.21pp); the other 37 cells do not clear their cell thresholds. On OOS real asks the frozen fade selection posts fixed-test ROI -0.0515 (n=1580, dates=11) and Design B OOS ROI -0.1169 (n=548, dates=5), with date-cluster 95% CI lower bounds below 0; no cell passes BH/Holm.
- Strongest counterargument confirmed before any ROI sweep: NCAAB prior shift is near-global ask overpricing of ~1-2.5pp across bands; mid-band exact taker fee is 2c and spreads add 1-3c, so fee+half-spread exceeds |shift| in almost every cell. Parent FBQ-914's frozen DISC-012 p_shift adjustment of -0.545pp is smaller still; no band x minutes_to_tip cell clears taker cost.
- Feature discovery: all four WF-tested new candidates improve vs raw ask but lose to Kalshi mid on Brier/log-loss (0/16 positive-mid contrasts) and produce 0 take cells because predicted edge never exceeds fee; no feature is a fee-clearing signal or a mid-beating process win.
- Two next branches: (i) extend the real-ask NCAAB panel to >=15 settled Dec ET dates and re-test frozen cells; (ii) test an independent fee-clearing signal overlay (book disagreement / line move / PBP rotation mismatch) rather than a constant band shift.

## 9. Reproduction and hygiene

- Script: `research/freebuff_runs/fbq932_prob_ncaab_prior_shift_magnitude_by_ask_band.py`; Metrics JSON: `research/freebuff_runs/fbq932_prob_ncaab_prior_shift_magnitude_by_ask_band.json`.
- No OOS prediction CSV kept unless verdict is EDGE or DEPLOYABLE FIX; intermediate panels in `fbq932_work/` deleted after run; shared input parquets untouched.
- No tracked report overwritten; no git commit or push; no SQLite opened; no live process or credential touched.
