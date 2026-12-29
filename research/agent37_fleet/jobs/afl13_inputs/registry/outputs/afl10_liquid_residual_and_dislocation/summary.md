# AFL-10 — Liquid residual bust models, passive execution, and cross-book dislocations

Research/paper only. No live models, parlay builders, or trading scripts were changed; no protected databases were opened; no git push; no real bets.

**0 candidates cleared the full promotion bar.** 5,441 tests are logged; 1,432 passed BH and 422 passed Bonferroni, including negative and diagnostic results.

## Batch telemetry

| Batch | Succeeded | Wall time | Estimated cost | Deleted | Cleanup errors |
|---|---|---|---|---|---|
| 67934eeccf174963bcdebe25f2a22e4d | 31/36 | 97.6 s | 0.00927 USD | 36/36 | [] |
| d5814495d8b84fb2a08507a32d4d12d3 | 5/5 | 102.4 s | 0.00162 USD | 5/5 | [] |

The initial batch used 36 parallel 2 vCPU / 4 GB sandboxes. Five Track 4 shards failed because of mixed timestamp formats and succeeded on retry after the parser fix. Total estimated cost: 0.01088 USD. Remaining balance: **55.572545 USD**. Auto top-up remains off.

Maximum game date: **2026-12-26**. Rows dated December 27 or later, including the final holdout: **0**. Recorded model folds: 88; overlapping training/test games: **0**. NCAAB is shadow-only. No confirmed-pregame MLB full-board data were available.

All dates through December 26 were examined in earlier batches. These forward splits are internal walk-forward evaluations, not an untouched holdout.

## Track 1 — Liquid market-anchored residual models

Liquid confirmed-pregame legs with ask ≥ 0.80 and spread ≤ 0.02: **48,436**. Models use logit(p_bust) = logit(base_p) + f(X), shrinking f toward zero. Primary models exclude sportsbook closing features. The prespecified downstream model is pooled, mid-anchored logistic regression with C = 0.02.

- **pregame:** 144 configurations; 2 beat raw mid Brier; 11 beat raw ask Brier; 1 beat both baselines on Brier, log-loss, and AUC.
- **closing_benchmark:** 144 configurations; 3 beat raw mid Brier; 10 beat raw ask Brier; 1 beat both baselines on Brier, log-loss, and AUC.

C = 0.02, pregame-only features. Positive improvement means the model is better.

| Scope | Anchor | Model | OOS legs | Brier model / mid / ask | Log-loss model / mid / ask | AUC model / mid / ask | t vs mid | t vs ask |
|---|---|---|---|---|---|---|---|---|
| POOLED | mid | logistic | 32680 | 0.10521 / 0.10138 / 0.10142 | 0.3633 / 0.3494 / 0.3498 | 0.604 / 0.642 / 0.642 | -6.34 / -4.36 | -6.26 / -4.27 |
| POOLED | mid | ridge | 32680 | 0.10751 / 0.10138 / 0.10142 | 0.3682 / 0.3494 / 0.3498 | 0.602 / 0.642 / 0.642 | -5.77 / -3.66 | -5.72 / -3.62 |
| POOLED | ask | logistic | 32680 | 0.10524 / 0.10138 / 0.10142 | 0.3636 / 0.3494 / 0.3498 | 0.606 / 0.642 / 0.642 | -6.43 / -4.43 | -6.34 / -4.34 |
| POOLED | ask | ridge | 32680 | 0.10807 / 0.10138 / 0.10142 | 0.3700 / 0.3494 / 0.3498 | 0.602 / 0.642 / 0.642 | -5.89 / -3.72 | -5.84 / -3.68 |
| POOLED | mid | gbdt | 32680 | 0.10144 / 0.10138 / 0.10142 | 0.3496 / 0.3494 / 0.3498 | 0.641 / 0.642 / 0.642 | -1.49 / -1.54 | -0.34 / -0.33 |
| POOLED | ask | gbdt | 32680 | 0.10144 / 0.10138 / 0.10142 | 0.3497 / 0.3494 / 0.3498 | 0.641 / 0.642 / 0.642 | -1.46 / -1.82 | -0.33 / -0.33 |
| NBA | mid | logistic | 11998 | 0.10350 / 0.10118 / 0.10123 | 0.3584 / 0.3489 / 0.3495 | 0.620 / 0.646 / 0.646 | -4.52 / -3.82 | -4.31 / -3.60 |
| NBA | mid | ridge | 11998 | 0.10411 / 0.10118 / 0.10123 | 0.3595 / 0.3489 / 0.3495 | 0.619 / 0.646 / 0.646 | -4.96 / -3.89 | -4.74 / -3.70 |
| NBA | mid | gbdt | 11998 | 0.10142 / 0.10118 / 0.10123 | 0.3501 / 0.3489 / 0.3495 | 0.640 / 0.646 / 0.646 | -2.44 / -1.89 | -1.65 / -1.33 |
| NBA | ask | logistic | 11998 | 0.10355 / 0.10118 / 0.10123 | 0.3587 / 0.3489 / 0.3495 | 0.622 / 0.646 / 0.646 | -4.60 / -3.88 | -4.39 / -3.65 |
| NBA | ask | ridge | 11998 | 0.10453 / 0.10118 / 0.10123 | 0.3610 / 0.3489 / 0.3495 | 0.619 / 0.646 / 0.646 | -5.32 / -4.09 | -5.10 / -3.92 |
| NBA | ask | gbdt | 11998 | 0.10141 / 0.10118 / 0.10123 | 0.3503 / 0.3489 / 0.3495 | 0.641 / 0.646 / 0.646 | -2.20 / -1.84 | -1.77 / -1.39 |
| NFL | mid | logistic | 5737 | 0.09120 / 0.08688 / 0.08676 | 0.3239 / 0.3095 / 0.3090 | 0.612 / 0.656 / 0.656 | -4.25 / -3.83 | -4.32 / -3.94 |
| NFL | mid | ridge | 5737 | 0.09185 / 0.08688 / 0.08676 | 0.3254 / 0.3095 / 0.3090 | 0.612 / 0.656 / 0.656 | -4.16 / -3.56 | -4.20 / -3.62 |
| NFL | mid | gbdt | 5737 | 0.08724 / 0.08688 / 0.08676 | 0.3111 / 0.3095 / 0.3090 | 0.647 / 0.656 / 0.656 | -2.81 / -2.85 | -2.94 / -3.16 |
| NFL | ask | logistic | 5737 | 0.09125 / 0.08688 / 0.08676 | 0.3238 / 0.3095 / 0.3090 | 0.615 / 0.656 / 0.656 | -4.28 / -3.85 | -4.35 / -3.95 |
| NFL | ask | ridge | 5737 | 0.09229 / 0.08688 / 0.08676 | 0.3264 / 0.3095 / 0.3090 | 0.613 / 0.656 / 0.656 | -4.23 / -3.56 | -4.27 / -3.62 |
| NFL | ask | gbdt | 5737 | 0.08716 / 0.08688 / 0.08676 | 0.3108 / 0.3095 / 0.3090 | 0.648 / 0.656 / 0.656 | -2.05 / -2.18 | -3.02 / -3.21 |
| NHL | mid | logistic | 2634 | 0.09548 / 0.09372 / 0.09361 | 0.3373 / 0.3304 / 0.3310 | 0.601 / 0.622 / 0.622 | -2.86 / -2.96 | -3.12 / -3.14 |
| NHL | mid | ridge | 2634 | 0.09552 / 0.09372 / 0.09361 | 0.3370 / 0.3304 / 0.3310 | 0.600 / 0.622 / 0.622 | -3.04 / -3.03 | -3.27 / -3.16 |
| NHL | mid | gbdt | 2634 | 0.09385 / 0.09372 / 0.09361 | 0.3313 / 0.3304 / 0.3310 | 0.614 / 0.622 / 0.622 | -0.85 / -0.88 | -1.67 / -1.94 |
| NHL | ask | logistic | 2634 | 0.09558 / 0.09372 / 0.09361 | 0.3387 / 0.3304 / 0.3310 | 0.601 / 0.622 / 0.622 | -2.94 / -3.09 | -3.22 / -3.28 |
| NHL | ask | ridge | 2634 | 0.09575 / 0.09372 / 0.09361 | 0.3388 / 0.3304 / 0.3310 | 0.600 / 0.622 / 0.622 | -3.24 / -3.25 | -3.48 / -3.38 |
| NHL | ask | gbdt | 2634 | 0.09382 / 0.09372 / 0.09361 | 0.3322 / 0.3304 / 0.3310 | 0.615 / 0.622 / 0.622 | -0.55 / -0.54 | -1.53 / -1.68 |
| NCAAF | mid | logistic | 10410 | 0.11335 / 0.11304 / 0.11318 | 0.3826 / 0.3811 / 0.3818 | 0.617 / 0.624 / 0.623 | -1.32 / -1.62 | -0.69 / -0.71 |
| NCAAF | mid | ridge | 10410 | 0.11334 / 0.11304 / 0.11318 | 0.3826 / 0.3811 / 0.3818 | 0.617 / 0.624 / 0.623 | -1.29 / -1.52 | -0.66 / -0.67 |
| NCAAF | mid | gbdt | 10410 | 0.11309 / 0.11304 / 0.11318 | 0.3813 / 0.3811 / 0.3818 | 0.624 / 0.624 / 0.623 | -0.29 / -0.33 | 0.49 / 0.49 |
| NCAAF | ask | logistic | 10410 | 0.11336 / 0.11304 / 0.11318 | 0.3828 / 0.3811 / 0.3818 | 0.617 / 0.624 / 0.623 | -1.37 / -1.70 | -0.74 / -0.77 |
| NCAAF | ask | ridge | 10410 | 0.11337 / 0.11304 / 0.11318 | 0.3828 / 0.3811 / 0.3818 | 0.617 / 0.624 / 0.623 | -1.38 / -1.63 | -0.77 / -0.78 |
| NCAAF | ask | gbdt | 10410 | 0.11316 / 0.11304 / 0.11318 | 0.3817 / 0.3811 / 0.3818 | 0.623 / 0.624 / 0.623 | -0.68 / -0.85 | 0.10 / 0.10 |
| NCAAB | mid | logistic | 10662 | 0.09560 / 0.09488 / 0.09504 | 0.3325 / 0.3288 / 0.3301 | 0.662 / 0.672 / 0.672 | -3.24 / -3.39 | -2.57 / -2.57 |
| NCAAB | mid | ridge | 10662 | 0.09565 / 0.09488 / 0.09504 | 0.3325 / 0.3288 / 0.3301 | 0.662 / 0.672 / 0.672 | -3.30 / -3.39 | -2.60 / -2.58 |
| NCAAB | mid | gbdt | 10662 | 0.09492 / 0.09488 / 0.09504 | 0.3290 / 0.3288 / 0.3301 | 0.673 / 0.672 / 0.672 | -0.58 / -0.64 | 1.23 / 1.44 |
| NCAAB | ask | logistic | 10662 | 0.09565 / 0.09488 / 0.09504 | 0.3332 / 0.3288 / 0.3301 | 0.663 / 0.672 / 0.672 | -3.35 / -3.44 | -2.71 / -2.68 |
| NCAAB | ask | ridge | 10662 | 0.09577 / 0.09488 / 0.09504 | 0.3334 / 0.3288 / 0.3301 | 0.662 / 0.672 / 0.672 | -3.54 / -3.53 | -2.90 / -2.82 |
| NCAAB | ask | gbdt | 10662 | 0.09503 / 0.09488 / 0.09504 | 0.3300 / 0.3288 / 0.3301 | 0.672 / 0.672 / 0.672 | -1.59 / -1.59 | 0.14 / 0.15 |

All pooled regularization values:

| Features | Anchor | Model | C | Brier | Log-loss | AUC | Δ Brier vs mid | t vs mid | Δ Brier vs ask | t vs ask |
|---|---|---|---|---|---|---|---|---|---|---|
| pregame | mid | logistic | 0.005 | 0.10380 | 0.35790 | 0.6144 | -0.002423 | -6.23 / -4.34 | -0.002381 | -6.05 / -4.19 |
| pregame | mid | logistic | 0.02 | 0.10521 | 0.36332 | 0.6044 | -0.003828 | -6.34 / -4.36 | -0.003785 | -6.26 / -4.27 |
| pregame | mid | logistic | 0.1 | 0.10661 | 0.37198 | 0.5938 | -0.005236 | -6.86 / -4.65 | -0.005194 | -6.80 / -4.59 |
| pregame | mid | logistic | 0.5 | 0.10751 | 0.38583 | 0.5892 | -0.006128 | -7.17 / -4.74 | -0.006086 | -7.13 / -4.69 |
| pregame | mid | ridge | 0.005 | 0.10483 | 0.36032 | 0.6118 | -0.003456 | -5.89 / -3.82 | -0.003414 | -5.78 / -3.74 |
| pregame | mid | ridge | 0.02 | 0.10751 | 0.36819 | 0.6020 | -0.006127 | -5.77 / -3.66 | -0.006085 | -5.72 / -3.62 |
| pregame | mid | ridge | 0.1 | 0.10983 | 0.37772 | 0.5923 | -0.008450 | -6.37 / -4.04 | -0.008408 | -6.33 / -4.00 |
| pregame | mid | ridge | 0.5 | 0.11112 | 0.38822 | 0.5877 | -0.009742 | -6.96 / -4.36 | -0.009700 | -6.93 / -4.32 |
| pregame | ask | logistic | 0.005 | 0.10381 | 0.35812 | 0.6159 | -0.002435 | -6.39 / -4.51 | -0.002392 | -6.22 / -4.35 |
| pregame | ask | logistic | 0.02 | 0.10524 | 0.36364 | 0.6064 | -0.003862 | -6.43 / -4.43 | -0.003820 | -6.34 / -4.34 |
| pregame | ask | logistic | 0.1 | 0.10665 | 0.37231 | 0.5962 | -0.005269 | -6.91 / -4.69 | -0.005227 | -6.86 / -4.63 |
| pregame | ask | logistic | 0.5 | 0.10753 | 0.38617 | 0.5913 | -0.006155 | -7.22 / -4.78 | -0.006113 | -7.17 / -4.72 |
| pregame | ask | ridge | 0.005 | 0.10506 | 0.36116 | 0.6121 | -0.003683 | -6.14 / -4.00 | -0.003641 | -6.02 / -3.92 |
| pregame | ask | ridge | 0.02 | 0.10807 | 0.36997 | 0.6022 | -0.006690 | -5.89 / -3.72 | -0.006648 | -5.84 / -3.68 |
| pregame | ask | ridge | 0.1 | 0.11063 | 0.38037 | 0.5927 | -0.009251 | -6.43 / -4.05 | -0.009209 | -6.39 / -4.02 |
| pregame | ask | ridge | 0.5 | 0.11202 | 0.39180 | 0.5879 | -0.010638 | -6.99 / -4.35 | -0.010596 | -6.96 / -4.32 |
| pregame | mid | gbdt | 0.005 | 0.10139 | 0.34941 | 0.6421 | -0.000012 | -0.67 / -0.70 | +0.000030 | 0.59 / 0.57 |
| pregame | mid | gbdt | 0.02 | 0.10144 | 0.34960 | 0.6410 | -0.000066 | -1.49 / -1.54 | -0.000024 | -0.34 / -0.33 |
| pregame | mid | gbdt | 0.1 | 0.10172 | 0.35050 | 0.6378 | -0.000337 | -2.99 / -2.39 | -0.000295 | -2.22 / -1.80 |
| pregame | mid | gbdt | 0.5 | 0.10237 | 0.35270 | 0.6306 | -0.000992 | -4.67 / -3.15 | -0.000950 | -4.20 / -2.86 |
| pregame | ask | gbdt | 0.005 | 0.10141 | 0.34968 | 0.6422 | -0.000029 | -0.92 / -1.10 | +0.000013 | 0.63 / 0.61 |
| pregame | ask | gbdt | 0.02 | 0.10144 | 0.34973 | 0.6413 | -0.000060 | -1.46 / -1.82 | -0.000018 | -0.33 / -0.33 |
| pregame | ask | gbdt | 0.1 | 0.10171 | 0.35056 | 0.6384 | -0.000334 | -3.07 / -2.61 | -0.000292 | -2.30 / -1.95 |
| pregame | ask | gbdt | 0.5 | 0.10244 | 0.35286 | 0.6320 | -0.001063 | -4.83 / -3.27 | -0.001021 | -4.36 / -2.99 |
| closing_benchmark | mid | logistic | 0.02 | 0.10538 | 0.36561 | 0.6033 | -0.004001 | -6.50 / -4.82 | -0.003959 | -6.42 / -4.75 |
| closing_benchmark | mid | ridge | 0.02 | 0.10828 | 0.37249 | 0.5999 | -0.006906 | -6.65 / -4.49 | -0.006864 | -6.59 / -4.45 |
| closing_benchmark | mid | gbdt | 0.02 | 0.10146 | 0.34967 | 0.6409 | -0.000078 | -1.36 / -1.26 | -0.000036 | -0.46 / -0.41 |
| closing_benchmark | ask | logistic | 0.02 | 0.10542 | 0.36596 | 0.6054 | -0.004045 | -6.59 / -4.90 | -0.004003 | -6.52 / -4.83 |
| closing_benchmark | ask | ridge | 0.02 | 0.10902 | 0.37479 | 0.6002 | -0.007640 | -6.88 / -4.61 | -0.007597 | -6.83 / -4.57 |
| closing_benchmark | ask | gbdt | 0.02 | 0.10145 | 0.34980 | 0.6412 | -0.000075 | -1.40 / -1.49 | -0.000033 | -0.52 / -0.48 |

Positive prediction tests with both clustered t ≥ 3 and BH q ≤ 0.05: 0; 0 also passed Bonferroni. These are diagnostic prediction tests.

## Track 2 — Full-board spread and passive maker economics

AFL-8 contained 290,091 confirmed-pregame legs. Staged 284,910 with valid two-sided quotes and ask ≥ 0.05; unknown-timing rows were excluded. Tables show forward dates. The main board is 0.05–0.95; 0.95+ is supplemental. Both YES and NO sides are included.

Passive ROI assumes every order fills; no passive fills were observed. Taker fee: 0.07 × p × (1 − p). Maker fee: 0.0175 × p × (1 − p), with a zero-fee sensitivity. Fees are unrounded per contract.

| Slice | Legs | Hit − ask pp | Hit − mid pp | Taker | Mid maker | Mid zero | Bid maker | Bid zero |
|---|---|---|---|---|---|---|---|---|
| all | 152644 | -1.22 | -0.03 | -4.7% | -0.7% | -0.1% | +1.8% | +2.4% |
| spread <=0.01\|all | 94083 | -0.50 | -0.00 | -3.4% | -0.6% | -0.0% | +0.4% | +1.0% |
| spread 0.01-0.02\|all | 32485 | -0.97 | +0.03 | -4.0% | -0.5% | +0.1% | +1.6% | +2.2% |
| spread 0.02-0.03\|all | 10170 | -1.49 | +0.01 | -5.1% | -0.5% | +0.0% | +2.9% | +3.4% |
| spread 0.03-0.05\|all | 5458 | -2.34 | -0.15 | -6.9% | -0.9% | -0.3% | +3.9% | +4.6% |
| spread >0.05\|all | 10448 | -7.58 | -0.40 | -16.4% | -1.5% | -0.9% | +17.2% | +18.0% |
| all\|ask 0.05-0.20 | 31992 | -1.11 | -0.10 | -14.4% | -2.4% | -0.9% | +7.4% | +9.0% |
| all\|ask 0.20-0.50 | 45258 | -1.60 | -0.18 | -8.9% | -1.7% | -0.6% | +2.9% | +4.1% |
| all\|ask 0.50-0.80 | 40490 | -0.78 | +0.08 | -3.4% | -0.5% | +0.1% | +0.9% | +1.5% |
| all\|ask 0.80-0.90 | 20539 | -1.22 | +0.04 | -2.5% | -0.2% | +0.0% | +1.3% | +1.6% |
| all\|ask 0.90-0.95 | 14365 | -1.52 | +0.19 | -2.1% | +0.0% | +0.2% | +1.9% | +2.1% |
| all\|ask 0.95+ | 6741 | -2.16 | +0.67 | -2.4% | +0.6% | +0.7% | +3.7% | +3.8% |

Taker ROI by ask band and bid-ask spread (legs):

| Ask band | <=0.01 | 0.01-0.02 | 0.02-0.03 | 0.03-0.05 | >0.05 |
|---|---|---|---|---|---|
| 0.05-0.20 | -9.7% (17,063) | -16.6% (8,700) | -15.1% (3,477) | -24.6% (1,374) | -42.0% (1,378) |
| 0.20-0.50 | -6.3% (29,275) | -6.5% (7,916) | -5.2% (2,098) | -14.0% (1,532) | -33.3% (4,437) |
| 0.50-0.80 | -2.7% (29,106) | -4.1% (7,100) | -6.6% (1,697) | -3.5% (1,231) | -10.5% (1,356) |
| 0.80-0.90 | -1.5% (11,881) | -1.7% (4,854) | -3.6% (1,425) | -4.4% (723) | -9.7% (1,656) |
| 0.90-0.95 | -1.5% (6,758) | -1.0% (3,915) | -2.3% (1,473) | -2.8% (598) | -7.1% (1,621) |
| 0.95+ | -0.6% (1,594) | -1.7% (1,883) | -1.5% (1,446) | -0.4% (406) | -6.8% (1,412) |

Hypothetical mid maker ROI by ask band and bid-ask spread (legs):

| Ask band | <=0.01 | 0.01-0.02 | 0.02-0.03 | 0.03-0.05 | >0.05 |
|---|---|---|---|---|---|
| 0.05-0.20 | -1.7% (17,063) | -4.7% (8,700) | +3.3% (3,477) | -3.4% (1,374) | -10.1% (1,378) |
| 0.20-0.50 | -1.8% (29,275) | -0.1% (7,916) | +3.2% (2,098) | -4.7% (1,532) | -6.6% (4,437) |
| 0.50-0.80 | -0.2% (29,106) | -1.1% (7,100) | -3.0% (1,697) | +1.3% (1,231) | -1.1% (1,356) |
| 0.80-0.90 | -0.1% (11,881) | +0.2% (4,854) | -1.1% (1,425) | -1.1% (723) | -1.1% (1,656) |
| 0.90-0.95 | -0.6% (6,758) | +0.4% (3,915) | -0.4% (1,473) | -0.1% (598) | +2.4% (1,621) |
| 0.95+ | +0.0% (1,594) | -0.6% (1,883) | +0.1% (1,446) | +1.9% (406) | +3.2% (1,412) |

Adverse-selection tolerance, pooled forward board:

| Execution | ROI | t game / date | Tolerable hit decline pp | Min winner/loser fill ratio | ROI at −1 pp | ROI at −2 pp |
|---|---|---|---|---|---|---|
| mid_maker | -0.7% | -26.02 / -21.10 | -0.32 | 1.019 | -2.7% | -4.7% |
| mid_zero | -0.1% | -2.35 / -2.14 | -0.03 | 1.002 | -2.1% | -4.2% |
| bid_maker | +1.8% | 29.35 / 8.19 | +0.87 | 0.949 | -0.3% | -2.4% |
| bid_zero | +2.4% | 38.68 / 10.60 | +1.16 | 0.932 | +0.3% | -1.8% |

With no fixed order cost, outcome-independent fill rates change total profit but not ROI. The fill-ratio column assumes every losing order fills and calculates the minimum fraction of winning orders that must fill to break even. A ratio above 1 means the strategy loses even with unbiased fills.

| Sport | Legs | Hit − ask pp | Hit − mid pp | Taker | Mid maker | Bid maker |
|---|---|---|---|---|---|---|
| NBA | 48326 | -0.88 | -0.00 | -3.9% | -0.5% | +1.3% |
| NFL | 24358 | -0.70 | -0.01 | -3.7% | -0.6% | +0.8% |
| NHL | 8913 | -0.69 | +0.01 | -3.5% | -0.5% | +0.9% |
| NCAAF | 71047 | -1.70 | -0.06 | -5.7% | -0.8% | +2.7% |
| NCAAB | 62996 | -1.22 | -0.01 | -4.7% | -0.6% | +2.0% |

Walk-forward selection of spread × ask cells that were profitable on earlier dates, pooled:

| Execution | Legs | ROI | t game / date | Excl. top payout |
|---|---|---|---|---|
| mid_maker | 47953 | -1.0% | -1.14 / -1.30 | -1.0% |
| bid_maker | 122034 | +2.5% | 8.96 / 5.80 | +2.5% |
| mid_zero | 85941 | +0.3% | 0.61 / 0.69 | +0.3% |
| bid_zero | 145328 | +2.6% | 23.14 / 10.34 | +2.6% |

## Track 3 — Liquid watchlists and 3-leg combos

### NHL Spread NO 0.85-0.90

| Test | Legs | Games | Hit | Net ROI | t game / date | BH q | Bonferroni | LODO range | Excl. top payout |
|---|---|---|---|---|---|---|---|---|---|
| forward | 140 | 140 | 90.7% | +3.7% | 1.33 / 1.32 | 0.408 | 1.000 | +2.9% to +5.6% | +3.6% |
| full_descriptive | 177 | 177 | 91.5% | +4.6% | 1.92 / 1.90 | 0.182 | 1.000 | +4.0% to +6.1% | +4.5% |
| forward\|spread<=0.01 | 131 | 131 | 90.8% | +3.9% | 1.34 / 1.38 | 0.389 | 1.000 | +3.2% to +5.9% | +3.8% |
| forward\|spread 0.01-0.02 | 9 | 9 | 88.9% | +2.0% | 0.16 / 0.15 | 1.000 | 1.000 | -1.5% to +14.5% | +0.2% |
| forward\|ask 0.85-0.875 | 99 | 99 | 89.9% | +3.6% | 1.03 / 0.97 | 0.597 | 1.000 | +2.6% to +5.6% | +3.5% |
| forward\|ask 0.875-0.90 | 41 | 41 | 92.7% | +4.1% | 0.88 / 0.88 | 0.645 | 1.000 | +3.1% to +6.5% | +3.9% |
| forward\|near<=90m | 112 | 112 | 92.9% | +6.2% | 2.21 / 2.54 | 0.095 | 1.000 | +5.6% to +7.8% | +6.1% |
| forward\|early>90m | 28 | 28 | 82.1% | -6.0% | -0.71 / -0.71 | 0.741 | 1.000 | -10.4% to +2.3% | -6.8% |
| forward\|one highest-ask leg per game | 140 | 140 | 90.7% | +3.7% | 1.33 / 1.32 | 0.408 | 1.000 | +2.9% to +5.6% | +3.6% |
| forward\|mid_maker | 140 | 140 | 90.7% | +5.1% | 1.80 / 1.78 | 0.224 | 1.000 | +4.3% to +7.0% | +5.0% |
| forward\|bid_maker | 140 | 140 | 90.7% | +5.7% | 2.01 / 2.00 | 0.163 | 1.000 | +4.9% to +7.6% | +5.6% |
| forward\|mid_zero | 140 | 140 | 90.7% | +5.4% | 1.88 / 1.87 | 0.197 | 1.000 | +4.5% to +7.2% | +5.3% |
| forward\|bid_zero | 140 | 140 | 90.7% | +6.0% | 2.10 / 2.08 | 0.141 | 1.000 | +5.2% to +7.9% | +5.9% |
| forward\|model-covered | 140 | 140 | 90.7% | +3.7% | 1.33 / 1.32 | 0.408 | 1.000 | +2.9% to +5.6% | +3.6% |
| forward\|veto predicted excess bust>0 | 6 | 6 | 100.0% | +14.1% | 28.45 / 27.71 | 0.000 | 0.055 | +13.7% to +14.4% | +13.7% |
| forward\|closing benchmark \|spread\|<1.5 | 131 | 131 | 90.1% | +3.1% | 1.04 / 1.03 | 0.560 | 1.000 | +2.3% to +5.1% | +3.0% |
| forward\|closing benchmark \|spread\|>=1.5 | 8 | 8 | 100.0% | +13.0% | 42.98 / 42.98 | 0.000 | 0.000 | +12.9% to +13.2% | +12.9% |

### NFL Passing YES 0.85-0.90

| Test | Legs | Games | Hit | Net ROI | t game / date | BH q | Bonferroni | LODO range | Excl. top payout |
|---|---|---|---|---|---|---|---|---|---|
| forward | 58 | 38 | 98.3% | +11.7% | 6.01 / 5.92 | 0.000 | 0.116 | +11.2% to +13.7% | +11.7% |
| full_descriptive | 84 | 55 | 94.0% | +7.0% | 2.01 / 1.96 | 0.175 | 1.000 | +6.1% to +9.3% | +6.9% |
| forward\|spread<=0.01 | 52 | 37 | 98.1% | +11.4% | 5.15 / 5.14 | 0.001 | 0.541 | +10.9% to +13.6% | +11.3% |
| forward\|spread 0.01-0.02 | 6 | 6 | 100.0% | +14.7% | 27.98 / 67.20 | 0.000 | 0.006 | +14.7% to +14.9% | +14.4% |
| forward\|ask 0.85-0.875 | 35 | 26 | 97.1% | +11.5% | 3.51 / 3.40 | 0.028 | 1.000 | +10.6% to +14.9% | +11.4% |
| forward\|ask 0.875-0.90 | 23 | 20 | 100.0% | +12.1% | 91.12 / 84.60 | 0.000 | 0.000 | +12.0% to +12.2% | +12.0% |
| forward\|near<=90m | 58 | 38 | 98.3% | +11.7% | 6.01 / 5.92 | 0.000 | 0.116 | +11.2% to +13.7% | +11.7% |
| forward\|early>90m | 0 | — | — | — | — | — | — | — | — |
| forward\|one highest-ask leg per game | 38 | 38 | 100.0% | +13.2% | 58.08 / 54.79 | 0.000 | 0.000 | +13.0% to +13.3% | +13.1% |
| forward\|mid_maker | 58 | 38 | 98.3% | +13.2% | 6.69 / 6.58 | 0.000 | 0.035 | +12.7% to +15.2% | +13.1% |
| forward\|bid_maker | 58 | 38 | 98.3% | +13.9% | 7.03 / 6.90 | 0.000 | 0.019 | +13.4% to +15.9% | +13.8% |
| forward\|mid_zero | 58 | 38 | 98.3% | +13.5% | 6.81 / 6.69 | 0.000 | 0.028 | +12.9% to +15.4% | +13.4% |
| forward\|bid_zero | 58 | 38 | 98.3% | +14.2% | 7.16 / 7.02 | 0.000 | 0.016 | +13.7% to +16.2% | +14.1% |
| forward\|model-covered | 58 | 38 | 98.3% | +11.7% | 6.01 / 5.92 | 0.000 | 0.116 | +11.2% to +13.7% | +11.7% |
| forward\|veto predicted excess bust>0 | 41 | 30 | 97.6% | +11.0% | 4.00 / 4.05 | 0.007 | 1.000 | +10.3% to +13.7% | +10.8% |
| forward\|closing benchmark \|spread\|<7.5 | 49 | 32 | 98.0% | +11.4% | 4.93 / 4.97 | 0.001 | 0.919 | +10.8% to +13.7% | +11.3% |
| forward\|closing benchmark \|spread\|>=7.5 | 9 | 6 | 100.0% | +13.8% | 17.76 / 16.00 | 0.001 | 0.486 | +13.1% to +14.4% | +13.4% |

### NBA Spread fades shard 22

| Test | Legs | Games | Hit | Net ROI | t game / date | BH q | Bonferroni | LODO range | Excl. top payout |
|---|---|---|---|---|---|---|---|---|---|
| POOLED\|mid\|logistic\|C=0.02\|all liquid NBA Spread fades | 1784 | 285 | 7.2% | +7.1% | 0.45 / 0.41 | 0.883 | 1.000 | -1.7% to +12.9% | +6.3% |
| POOLED\|mid\|logistic\|C=0.02\|top10\|opp<=0.10 | 149 | 99 | 10.1% | +41.6% | 0.98 / 1.06 | 0.581 | 1.000 | +25.2% to +54.2% | +32.6% |
| POOLED\|mid\|logistic\|C=0.02\|top10\|opp<=0.10\|direct only | 149 | 99 | 10.1% | +41.6% | 0.98 / 1.06 | 0.581 | 1.000 | +25.2% to +54.2% | +32.6% |
| POOLED\|mid\|logistic\|C=0.02\|top10\|opp<=0.10\|one per game | 99 | 99 | 10.1% | +34.6% | 0.86 / 0.92 | 0.652 | 1.000 | +16.5% to +43.9% | +21.7% |
| POOLED\|mid\|logistic\|C=0.02\|top10\|opp<=0.10\|mid_maker | 149 | 99 | 10.1% | +69.7% | 1.37 / 1.48 | 0.375 | 1.000 | +50.2% to +84.2% | +58.8% |
| POOLED\|mid\|logistic\|C=0.02\|top10\|opp<=0.10\|bid_maker | 149 | 99 | 10.1% | +98.4% | 1.65 / 1.78 | 0.256 | 1.000 | +75.7% to +114.2% | +85.4% |
| POOLED\|mid\|logistic\|C=0.02\|top10\|opp<=0.10\|favorite yes | 0 | — | — | — | — | — | — | — | — |
| POOLED\|mid\|logistic\|C=0.02\|top10\|opp<=0.10\|favorite no | 149 | 99 | 10.1% | +41.6% | 0.98 / 1.06 | 0.581 | 1.000 | +25.2% to +54.2% | +32.6% |
| POOLED\|mid\|logistic\|C=0.02\|top20\|opp<=0.10 | 327 | 169 | 7.3% | +8.3% | 0.31 / 0.32 | 0.934 | 1.000 | -2.9% to +16.6% | +3.9% |
| POOLED\|mid\|logistic\|C=0.02\|top20\|opp<=0.10\|direct only | 327 | 169 | 7.3% | +8.3% | 0.31 / 0.32 | 0.934 | 1.000 | -2.9% to +16.6% | +3.9% |
| POOLED\|mid\|logistic\|C=0.02\|top20\|opp<=0.10\|one per game | 169 | 169 | 8.3% | +10.7% | 0.38 / 0.38 | 0.899 | 1.000 | -2.3% to +16.7% | +3.1% |
| POOLED\|mid\|logistic\|C=0.02\|top20\|opp<=0.10\|mid_maker | 327 | 169 | 7.3% | +30.6% | 0.94 / 0.97 | 0.605 | 1.000 | +17.1% to +40.1% | +25.3% |
| POOLED\|mid\|logistic\|C=0.02\|top20\|opp<=0.10\|bid_maker | 327 | 169 | 7.3% | +53.9% | 1.40 / 1.45 | 0.361 | 1.000 | +38.0% to +64.2% | +47.6% |
| POOLED\|mid\|logistic\|C=0.02\|top20\|opp<=0.10\|favorite yes | 0 | — | — | — | — | — | — | — | — |
| POOLED\|mid\|logistic\|C=0.02\|top20\|opp<=0.10\|favorite no | 327 | 169 | 7.3% | +8.3% | 0.31 / 0.32 | 0.934 | 1.000 | -2.9% to +16.6% | +3.9% |
| POOLED\|mid\|logistic\|C=0.02\|positive model EV\|opp<=0.10 | 615 | 150 | 6.5% | -5.8% | -0.26 / -0.30 | 0.959 | 1.000 | -15.6% to +1.5% | -8.1% |

### NBA Spread fades shard 23

| Test | Legs | Games | Hit | Net ROI | t game / date | BH q | Bonferroni | LODO range | Excl. top payout |
|---|---|---|---|---|---|---|---|---|---|
| NBA\|ask\|logistic\|C=0.02\|top10\|opp<=0.10 | 52 | 37 | 5.8% | -36.5% | -1.02 / -1.06 | 0.563 | 1.000 | -55.8% to -29.3% | -56.8% |
| NBA\|ask\|logistic\|C=0.02\|top20\|opp<=0.10 | 142 | 77 | 6.3% | -25.3% | -0.88 / -0.79 | 0.690 | 1.000 | -47.9% to -16.8% | -33.2% |
| NBA\|mid\|ridge\|C=0.02\|top10\|opp<=0.10 | 60 | 39 | 5.0% | -41.5% | -1.26 / -1.30 | 0.436 | 1.000 | -59.4% to -36.4% | -60.3% |
| NBA\|mid\|ridge\|C=0.02\|top20\|opp<=0.10 | 156 | 78 | 5.1% | -37.3% | -1.43 / -1.30 | 0.420 | 1.000 | -58.7% to -30.6% | -44.8% |
| NBA\|mid\|gbdt\|C=0.02\|top10\|opp<=0.10 | 52 | 37 | 15.4% | +79.4% | 0.97 / 0.89 | 0.644 | 1.000 | +18.9% to +100.5% | +59.3% |
| NBA\|mid\|gbdt\|C=0.02\|top20\|opp<=0.10 | 115 | 70 | 7.8% | -6.8% | -0.16 / -0.14 | 1.000 | 1.000 | -34.7% to +3.3% | -16.6% |

### Cross-game 3-leg combos

One $1 paper ticket per date, distinct games, excluding NCAAB, posted multiplier ≥ 1.10, averaged over 200 tie-break draws. RFQ ratios use only earlier fills. Vetoes remove the highest 10% or 20% of predicted excess bust risk within sport and date.

| Variant | Dates | Hit | Median posted × | RFQ ROI | Date 95% CI | t game / date | Cross-game 0.983 | Posted | Excl. top date |
|---|---|---|---|---|---|---|---|---|---|
| unrestricted_baseline | 53 | 84.2% | 1.109 | -9.7% | -15.1% to -5.3% | -3.91 / -3.87 | -8.1% | -6.5% | -10.2% |
| liquid_unfiltered | 53 | 86.7% | 1.109 | -7.0% | -12.3% to -2.8% | -2.90 / -2.87 | -5.4% | -3.7% | -7.4% |
| liquid_veto_top10 | 53 | 86.8% | 1.109 | -6.9% | -12.2% to -2.9% | -2.88 / -2.85 | -5.2% | -3.6% | -7.3% |
| liquid_veto_top20 | 53 | 87.3% | 1.109 | -6.3% | -11.6% to -2.2% | -2.61 / -2.59 | -4.7% | -3.0% | -6.7% |

Paired comparisons on 53 common dates:

- liquid_unfiltered minus unrestricted_baseline: +2.71 pp ROI; date-clustered t = 1.62.
- liquid_veto_top10 minus liquid_unfiltered: +0.13 pp ROI; date-clustered t = 0.23.
- liquid_veto_top20 minus liquid_unfiltered: +0.70 pp ROI; date-clustered t = 0.79.
- liquid_veto_top10 minus unrestricted_baseline: +2.84 pp ROI; date-clustered t = 1.90.

## Track 4 — Kalshi versus sportsbook dislocations

Sportsbook fair probability is the median of within-book proportionally de-vigged two-sided quotes. Contracts match exact game, team, market, and line. Prediction markets and exchanges are excluded from consensus.

**Timestamp alignment.** Event-odds closing snapshots are generally a few minutes before tipoff, while most Kalshi quotes are earlier. Closing benchmarks can therefore contain information unavailable at the Kalshi quote. Event-odds data contained spreads and totals; separate game_snapshots exports supplied moneylines and additional contemporaneous quotes.

- **event_close:** event-odds closing benchmark; may postdate the Kalshi quote.
- **event_available_pregame:** latest event-odds snapshot at or before the Kalshi quote.
- **snapshot_available_pregame:** latest game-snapshot consensus in the 120 minutes at or before the Kalshi quote.
- **snapshot_last_pregame:** last pregame game-snapshot consensus; may postdate the Kalshi quote.

AFL-8 lacked NFL game lines and NBA/NHL moneylines. Supplemental real pregame Kalshi quotes were settled from safe final-score exports or inferred from settled Kalshi spreads. Scores were used only as outcomes.

Derived-score agreement with existing Kalshi settlements: NBA|Spread: 8,653/8,653; NBA|Total: 8,309/8,309; NHL|Spread: 1,166/1,167; NHL|Total: 2,607/2,628.

| Benchmark | Forward legs | Games | Median Kalshi min to tip | Median sportsbook − Kalshi min | Sportsbook at/before Kalshi | Within ±30 min |
|---|---|---|---|---|---|---|
| event_close | 37255 | 575 | 63.6 | 67.1 | 2 | 9351 |
| event_available_pregame | 6675 | 66 | 23.5 | -694.6 | 6675 | 2 |
| snapshot_available_pregame | 2582 | 330 | 25.7 | -29.4 | 2582 | 1320 |
| snapshot_last_pregame | 6032 | 579 | 61.2 | 30.3 | 1462 | 1614 |

| Benchmark | Timing | Gap | Legs | Games | Taker ROI | t game / date | BH q | Bonferroni | LODO range | Mid maker ROI |
|---|---|---|---|---|---|---|---|---|---|---|
| event_close | all | ≥0.02 | 4437 | 568 | +3.6% | 0.63 / 0.79 | 0.768 | 1.000 | +1.6% to +5.1% | +10.8% |
| event_close | all | ≥0.03 | 1561 | 358 | +7.2% | 0.79 / 0.85 | 0.681 | 1.000 | +1.5% to +9.2% | +13.9% |
| event_close | all | ≥0.04 | 569 | 118 | -2.5% | -0.20 / -0.18 | 0.996 | 1.000 | -12.7% to +3.8% | +2.8% |
| event_close | all | ≥0.05 | 271 | 42 | -13.5% | -0.80 / -0.76 | 0.709 | 1.000 | -24.4% to -3.6% | -9.3% |
| event_close | near_tipoff_<=90m | ≥0.02 | 3420 | 464 | +4.8% | 0.73 / 0.93 | 0.718 | 1.000 | +2.3% to +6.8% | +12.5% |
| event_close | near_tipoff_<=90m | ≥0.03 | 1064 | 285 | +17.0% | 1.51 / 1.63 | 0.311 | 1.000 | +9.0% to +20.0% | +25.1% |
| event_close | near_tipoff_<=90m | ≥0.04 | 296 | 82 | +14.1% | 0.77 / 0.63 | 0.771 | 1.000 | -7.2% to +20.0% | +21.1% |
| event_close | near_tipoff_<=90m | ≥0.05 | 93 | 25 | +15.1% | 0.48 / 0.43 | 0.877 | 1.000 | -16.3% to +32.0% | +21.7% |
| event_close | early_>180m | ≥0.02 | 473 | 57 | +11.2% | 0.70 / 1.49 | 0.737 | 1.000 | +6.5% to +16.2% | +17.5% |
| event_close | early_>180m | ≥0.03 | 225 | 42 | +0.3% | 0.01 / 0.02 | 1.000 | 1.000 | -8.8% to +9.5% | +5.4% |
| event_close | early_>180m | ≥0.04 | 128 | 24 | -11.7% | -0.50 / -0.79 | 0.839 | 1.000 | -18.7% to +2.4% | -7.3% |
| event_close | early_>180m | ≥0.05 | 75 | 11 | -21.0% | -0.74 / -1.22 | 0.725 | 1.000 | -44.3% to -9.4% | -17.4% |
| event_close | contemporaneous_abs30m | ≥0.02 | 819 | 107 | -1.9% | -0.14 / -0.21 | 1.000 | 1.000 | -5.4% to +4.9% | +5.8% |
| event_close | contemporaneous_abs30m | ≥0.03 | 178 | 57 | -3.2% | -0.11 / -0.13 | 1.000 | 1.000 | -13.6% to +14.3% | +4.1% |
| event_close | contemporaneous_abs30m | ≥0.04 | 24 | 10 | -79.3% | -3.49 / -3.14 | 0.086 | 1.000 | -100.0% to -61.2% | -77.9% |
| event_close | contemporaneous_abs30m | ≥0.05 | 3 | 1 | -100.0% | — / — | 1.000 | 1.000 | — to — | -100.0% |
| event_available_pregame | all | ≥0.02 | 1515 | 65 | -15.2% | -1.61 / -1.55 | 0.354 | 1.000 | -22.1% to -10.9% | -10.9% |
| event_available_pregame | all | ≥0.03 | 970 | 59 | -17.0% | -1.53 / -1.11 | 0.542 | 1.000 | -29.0% to -9.7% | -12.9% |
| event_available_pregame | all | ≥0.04 | 634 | 48 | -15.7% | -1.18 / -0.80 | 0.700 | 1.000 | -30.9% to -7.2% | -11.7% |
| event_available_pregame | all | ≥0.05 | 406 | 35 | -7.2% | -0.44 / -0.29 | 0.946 | 1.000 | -26.0% to +5.3% | -2.7% |
| event_available_pregame | near_tipoff_<=90m | ≥0.02 | 1476 | 63 | -14.3% | -1.49 / -1.43 | 0.408 | 1.000 | -21.2% to -9.6% | -10.0% |
| event_available_pregame | near_tipoff_<=90m | ≥0.03 | 944 | 58 | -15.9% | -1.40 / -1.01 | 0.600 | 1.000 | -28.0% to -8.3% | -11.7% |
| event_available_pregame | near_tipoff_<=90m | ≥0.04 | 621 | 47 | -14.3% | -1.07 / -0.72 | 0.742 | 1.000 | -29.7% to -5.7% | -10.3% |
| event_available_pregame | near_tipoff_<=90m | ≥0.05 | 402 | 34 | -6.6% | -0.40 / -0.26 | 0.961 | 1.000 | -25.4% to +6.1% | -2.1% |
| event_available_pregame | early_>180m | ≥0.02 | 32 | 7 | -53.3% | -9.32 / -25.24 | 0.001 | 0.469 | -100.0% to -52.7% | -50.8% |
| event_available_pregame | early_>180m | ≥0.03 | 21 | 3 | -56.5% | -36.69 / -36.69 | 0.005 | 1.000 | -100.0% to -55.8% | -54.4% |
| event_available_pregame | early_>180m | ≥0.04 | 8 | 2 | -100.0% | — / — | 1.000 | 1.000 | -100.0% to -100.0% | -100.0% |
| event_available_pregame | early_>180m | ≥0.05 | 2 | 2 | -100.0% | — / — | 1.000 | 1.000 | -100.0% to -100.0% | -100.0% |
| event_available_pregame | contemporaneous_abs30m | ≥0.02 | 0 | — | — | — | — | — | — | — |
| event_available_pregame | contemporaneous_abs30m | ≥0.03 | 0 | — | — | — | — | — | — | — |
| event_available_pregame | contemporaneous_abs30m | ≥0.04 | 0 | — | — | — | — | — | — | — |
| event_available_pregame | contemporaneous_abs30m | ≥0.05 | 0 | — | — | — | — | — | — | — |
| snapshot_available_pregame | all | ≥0.02 | 179 | 111 | +1.0% | 0.10 / 0.13 | 1.000 | 1.000 | -2.7% to +4.5% | +5.2% |
| snapshot_available_pregame | all | ≥0.03 | 97 | 63 | +4.0% | 0.28 / 0.33 | 0.947 | 1.000 | -1.7% to +9.1% | +8.4% |
| snapshot_available_pregame | all | ≥0.04 | 60 | 34 | +1.9% | 0.10 / 0.11 | 1.000 | 1.000 | -8.5% to +10.6% | +6.4% |
| snapshot_available_pregame | all | ≥0.05 | 44 | 27 | +0.2% | 0.01 / 0.01 | 1.000 | 1.000 | -11.9% to +8.2% | +4.7% |
| snapshot_available_pregame | near_tipoff_<=90m | ≥0.02 | 171 | 105 | +1.8% | 0.17 / 0.22 | 1.000 | 1.000 | -2.1% to +5.5% | +5.9% |
| snapshot_available_pregame | near_tipoff_<=90m | ≥0.03 | 92 | 59 | +5.0% | 0.34 / 0.41 | 0.921 | 1.000 | -1.0% to +10.7% | +9.4% |
| snapshot_available_pregame | near_tipoff_<=90m | ≥0.04 | 58 | 32 | +1.5% | 0.08 / 0.09 | 1.000 | 1.000 | -9.4% to +10.5% | +5.9% |
| snapshot_available_pregame | near_tipoff_<=90m | ≥0.05 | 43 | 26 | -3.0% | -0.14 / -0.15 | 1.000 | 1.000 | -16.1% to +4.9% | +1.3% |
| snapshot_available_pregame | early_>180m | ≥0.02 | 0 | — | — | — | — | — | — | — |
| snapshot_available_pregame | early_>180m | ≥0.03 | 0 | — | — | — | — | — | — | — |
| snapshot_available_pregame | early_>180m | ≥0.04 | 0 | — | — | — | — | — | — | — |
| snapshot_available_pregame | early_>180m | ≥0.05 | 0 | — | — | — | — | — | — | — |
| snapshot_available_pregame | contemporaneous_abs30m | ≥0.02 | 76 | 49 | -16.2% | -1.03 / -1.29 | 0.559 | 1.000 | -23.8% to -9.1% | -12.7% |
| snapshot_available_pregame | contemporaneous_abs30m | ≥0.03 | 37 | 25 | -18.6% | -0.79 / -0.69 | 0.749 | 1.000 | -39.5% to -6.9% | -15.2% |
| snapshot_available_pregame | contemporaneous_abs30m | ≥0.04 | 20 | 13 | -23.2% | -0.70 / -0.78 | 0.744 | 1.000 | -39.2% to -5.7% | -19.9% |
| snapshot_available_pregame | contemporaneous_abs30m | ≥0.05 | 13 | 10 | -31.3% | -0.82 / -0.81 | 0.700 | 1.000 | -59.4% to -9.7% | -28.3% |
| snapshot_last_pregame | all | ≥0.02 | 1051 | 386 | -2.7% | -0.67 / -0.55 | 0.808 | 1.000 | -4.3% to -0.3% | +1.5% |
| snapshot_last_pregame | all | ≥0.03 | 753 | 311 | -10.1% | -2.00 / -1.87 | 0.186 | 1.000 | -11.8% to -7.9% | -6.1% |
| snapshot_last_pregame | all | ≥0.04 | 556 | 254 | -14.2% | -2.36 / -2.53 | 0.068 | 1.000 | -16.4% to -12.4% | -10.3% |
| snapshot_last_pregame | all | ≥0.05 | 407 | 197 | -17.6% | -2.33 / -2.55 | 0.074 | 1.000 | -20.2% to -15.2% | -13.8% |
| snapshot_last_pregame | near_tipoff_<=90m | ≥0.02 | 853 | 321 | -0.9% | -0.20 / -0.16 | 1.000 | 1.000 | -2.8% to +2.4% | +3.4% |
| snapshot_last_pregame | near_tipoff_<=90m | ≥0.03 | 622 | 263 | -8.6% | -1.57 / -1.43 | 0.357 | 1.000 | -10.7% to -5.7% | -4.6% |
| snapshot_last_pregame | near_tipoff_<=90m | ≥0.04 | 455 | 212 | -12.1% | -1.82 / -1.81 | 0.206 | 1.000 | -14.8% to -9.7% | -8.2% |
| snapshot_last_pregame | near_tipoff_<=90m | ≥0.05 | 341 | 168 | -15.4% | -1.91 / -1.98 | 0.167 | 1.000 | -18.5% to -12.1% | -11.5% |
| snapshot_last_pregame | early_>180m | ≥0.02 | 105 | 36 | -3.6% | -0.22 / -0.18 | 0.997 | 1.000 | -24.6% to +10.9% | +0.7% |
| snapshot_last_pregame | early_>180m | ≥0.03 | 67 | 25 | -1.8% | -0.08 / -0.08 | 1.000 | 1.000 | -27.2% to +13.5% | +2.6% |
| snapshot_last_pregame | early_>180m | ≥0.04 | 51 | 22 | -14.7% | -0.59 / -0.63 | 0.792 | 1.000 | -40.6% to +0.2% | -11.0% |
| snapshot_last_pregame | early_>180m | ≥0.05 | 34 | 14 | -24.2% | -0.69 / -1.03 | 0.745 | 1.000 | -46.4% to -4.2% | -20.7% |
| snapshot_last_pregame | contemporaneous_abs30m | ≥0.02 | 120 | 84 | +12.2% | 1.09 / 1.11 | 0.521 | 1.000 | +7.2% to +17.4% | +17.0% |
| snapshot_last_pregame | contemporaneous_abs30m | ≥0.03 | 57 | 46 | +7.7% | 0.48 / 0.51 | 0.846 | 1.000 | -0.3% to +14.8% | +12.4% |
| snapshot_last_pregame | contemporaneous_abs30m | ≥0.04 | 27 | 22 | -16.0% | -0.65 / -0.78 | 0.766 | 1.000 | -27.0% to -9.1% | -12.3% |
| snapshot_last_pregame | contemporaneous_abs30m | ≥0.05 | 13 | 11 | -13.7% | -0.37 / -0.50 | 0.907 | 1.000 | -32.3% to +2.3% | -9.9% |

Sport and market breakdowns at the 2 pp threshold:

| Benchmark | Scope | Legs | Games | Taker ROI | t game / date | Mid maker ROI |
|---|---|---|---|---|---|---|
| event_close | POOLED Spread | 2476 | 531 | +4.2% | 0.50 / 0.62 | +11.9% |
| event_close | POOLED Total | 1961 | 490 | +3.1% | 0.38 / 0.35 | +9.7% |
| event_close | NBA | 3537 | 284 | +4.3% | 0.63 / 0.74 | +11.5% |
| event_close | NHL | 722 | 246 | +4.0% | 0.45 / 0.48 | +11.2% |
| event_close | NFL | 178 | 38 | -16.0% | -0.66 / -0.85 | -9.8% |
| event_close | NCAAB | 537 | 183 | -1.9% | -0.18 / -0.22 | +5.2% |
| event_available_pregame | POOLED Spread | 829 | 63 | -20.8% | -1.64 / -2.35 | -16.8% |
| event_available_pregame | POOLED Total | 686 | 63 | -8.9% | -0.63 / -0.49 | -4.3% |
| snapshot_available_pregame | POOLED ML | 14 | 8 | -35.4% | -0.93 / -0.93 | -32.7% |
| snapshot_available_pregame | POOLED Spread | 89 | 66 | -7.4% | -0.52 / -0.56 | -3.6% |
| snapshot_available_pregame | POOLED Total | 76 | 72 | +17.0% | 1.36 / 1.22 | +21.8% |
| snapshot_last_pregame | POOLED ML | 26 | 14 | +41.0% | 1.38 / 0.90 | +47.2% |
| snapshot_last_pregame | POOLED Spread | 499 | 288 | -5.3% | -0.93 / -0.80 | -1.2% |
| snapshot_last_pregame | POOLED Total | 526 | 326 | -2.4% | -0.44 / -0.53 | +1.8% |

Additional early and near-tipoff Kalshi snapshots, pooled:

| Benchmark | Timing | Gap | Legs | Taker ROI | t game / date | Mid maker ROI |
|---|---|---|---|---|---|---|
| event_close | all_snapshots\|near_tipoff_<=90m | ≥0.02 | 3482 | +4.4% | 0.67 / 0.83 | +12.3% |
| event_close | all_snapshots\|near_tipoff_<=90m | ≥0.05 | 87 | +19.7% | 0.58 / 0.52 | +26.6% |
| event_close | all_snapshots\|early_>180m | ≥0.02 | 2999 | +4.6% | 0.62 / 0.82 | +10.6% |
| event_close | all_snapshots\|early_>180m | ≥0.05 | 389 | +1.1% | 0.07 / 0.07 | +6.2% |
| event_available_pregame | all_snapshots\|near_tipoff_<=90m | ≥0.02 | 1476 | -14.3% | -1.49 / -1.43 | -10.0% |
| event_available_pregame | all_snapshots\|near_tipoff_<=90m | ≥0.05 | 402 | -6.6% | -0.40 / -0.26 | -2.1% |
| event_available_pregame | all_snapshots\|early_>180m | ≥0.02 | 1305 | -23.3% | -2.47 / -2.38 | -19.4% |
| event_available_pregame | all_snapshots\|early_>180m | ≥0.05 | 281 | -10.5% | -0.51 / -0.49 | -6.4% |
| snapshot_available_pregame | all_snapshots\|near_tipoff_<=90m | ≥0.02 | 183 | -2.4% | -0.25 / -0.29 | +1.6% |
| snapshot_available_pregame | all_snapshots\|near_tipoff_<=90m | ≥0.05 | 45 | -7.8% | -0.38 / -0.40 | -3.7% |
| snapshot_available_pregame | all_snapshots\|early_>180m | ≥0.02 | 7 | -44.9% | -1.05 / -2.29 | -42.9% |
| snapshot_available_pregame | all_snapshots\|early_>180m | ≥0.05 | 1 | -100.0% | — / — | -100.0% |
| snapshot_last_pregame | all_snapshots\|near_tipoff_<=90m | ≥0.02 | 849 | +0.0% | 0.01 / 0.00 | +4.4% |
| snapshot_last_pregame | all_snapshots\|near_tipoff_<=90m | ≥0.05 | 346 | -13.2% | -1.66 / -1.82 | -9.3% |
| snapshot_last_pregame | all_snapshots\|early_>180m | ≥0.02 | 681 | -4.5% | -0.82 / -0.77 | -0.3% |
| snapshot_last_pregame | all_snapshots\|early_>180m | ≥0.05 | 245 | -13.4% | -1.27 / -1.21 | -9.4% |

Walk-forward threshold selection using earlier dates only:

| Benchmark | Execution | Legs | ROI | t game / date | Excl. top payout |
|---|---|---|---|---|---|
| event_close | taker | 1900 | +6.6% | 0.77 / 0.84 | +6.4% |
| event_close | mid_maker | 2404 | +11.8% | 1.49 / 1.66 | +11.6% |
| event_available_pregame | taker | 108 | -18.9% | -0.69 / -0.45 | -21.3% |
| event_available_pregame | mid_maker | 134 | -31.7% | -1.12 / -1.01 | -33.8% |
| snapshot_available_pregame | taker | 57 | -1.7% | -0.08 / -0.11 | -4.3% |
| snapshot_available_pregame | mid_maker | 57 | +2.5% | 0.12 / 0.15 | -0.1% |
| snapshot_last_pregame | taker | 0 | — | — / — | — |
| snapshot_last_pregame | mid_maker | 1051 | +1.5% | 0.35 / 0.29 | +1.3% |

Sportsbook versus Kalshi Brier scores, pooled forward legs:

| Benchmark | Legs | Sportsbook Brier | Kalshi mid Brier | Kalshi ask Brier | t vs mid |
|---|---|---|---|---|---|
| event_close | 37255 | 0.17133 | 0.17158 | 0.17162 | 0.70 / 0.80 |
| event_available_pregame | 6675 | 0.17819 | 0.17497 | 0.17501 | -1.80 / -1.43 |
| snapshot_available_pregame | 2582 | 0.23734 | 0.23732 | 0.23735 | -0.03 / -0.03 |
| snapshot_last_pregame | 6032 | 0.24053 | 0.23807 | 0.23810 | -2.37 / -1.94 |

## Multiple testing and promotion

All 5,441 tests are in multiple_testing_ledger.csv and multiple_testing_ledger.jsonl. Corrections cover the full AFL-10 ledger; a cumulative Bonferroni column includes 9,143 earlier tests. Hypothetical passive fills and closing-line strategies with potentially later sportsbook information are excluded from promotion.

Positive forward non-shadow taker/combo strategy tests: 227. Promoted: **0**.

| Track | Hypothesis | N | Net ROI | t game / date | BH q | Bonferroni |
|---|---|---|---|---|---|---|
| T3 | NFL Passing YES 0.85-0.90\|forward\|ask 0.875-0.90 | 23 | +12.1% | 91.12 / 84.60 | 0.0000 | 0.0000 |
| T3 | NFL Passing YES 0.85-0.90\|forward\|one highest-ask leg per game | 38 | +13.2% | 58.08 / 54.79 | 0.0000 | 0.0000 |
| T3 | NHL Spread NO 0.85-0.90\|forward\|closing benchmark \|spread\|>=1.5 | 8 | +13.0% | 42.98 / 42.98 | 0.0000 | 0.0000 |
| T3 | NFL Passing YES 0.85-0.90\|forward\|spread 0.01-0.02 | 6 | +14.7% | 27.98 / 67.20 | 0.0000 | 0.0059 |
| T3 | NHL Spread NO 0.85-0.90\|forward\|veto predicted excess bust>0 | 6 | +14.1% | 28.45 / 27.71 | 0.0001 | 0.0549 |
| T3 | NFL Passing YES 0.85-0.90\|forward\|closing benchmark \|spread\|>=7.5 | 9 | +13.8% | 17.76 / 16.00 | 0.0008 | 0.4857 |
| T2 | POOLED\|YES\|spread 0.03-0.05\|ask 0.95+\|taker | 48 | +2.3% | 15.54 / 14.64 | 0.0000 | 0.0000 |
| T2 | NHL\|spread 0.03-0.05\|ask 0.95+\|taker | 15 | +2.7% | 10.90 / 16.32 | 0.0000 | 0.0183 |
| T2 | POOLED\|early_>90m\|spread 0.03-0.05\|ask 0.95+\|taker | 18 | +2.4% | 9.33 / 9.28 | 0.0000 | 0.0085 |
| T2 | NFL\|spread >0.05\|ask 0.50-0.80\|taker | 3 | +32.2% | 6.14 / 6.14 | 0.2570 | 1.0000 |
| T3 | NFL Passing YES 0.85-0.90\|forward\|near<=90m | 58 | +11.7% | 6.01 / 5.92 | 0.0002 | 0.1162 |
| T3 | NFL Passing YES 0.85-0.90\|forward\|model-covered | 58 | +11.7% | 6.01 / 5.92 | 0.0002 | 0.1162 |

Several NFL and NHL subsets won every contract, including NFL passing subsets that cleared Bonferroni. These are 100%-win artifacts and were not promoted. The primary NFL passing forward set won 57 of 58 legs but missed Bonferroni.

## Recommendation for AFL-11

Freeze a small paper-only watchlist and collect synchronized pregame Kalshi order books, sportsbook quotes, and passive-order fill outcomes. Keep the raw Kalshi midpoint as the default probability baseline, and evaluate passive execution with realistic adverse selection. Keep December 27 onward and the final holdout untouched.

AFL-11 was not launched.
