# SLQ-078 — Pure Orderbook Multi-Asset Markowitz-Kelly Slate Portfolio Construction

**Verdict: NO PORTFOLIO-OPTIMIZER EDGE (EDGE=False, DEPLOYABLE=False).** Strongest counterargument CONFIRMED=True: P3 covariance-Kelly beat P1 max-1-leg/game singles in 0 discrete cells after BH+Holm; at delta_p=0 there were 0 BH-significant positive-E[log W] cells (6 positive point cells before correction).

## Strongest counterargument tested head-on
> With $25-$500 bankrolls and $1 discrete stake quantization, a multi-asset covariance-penalized Kelly solver overfits noisy trailing 14-day correlation estimates and delivers ZERO OOS E[log W] or CVaR95 improvement over simple max-1-leg-per-game flat/quarter-Kelly singles; and at delta_p=0 no optimizer can overcome the 1.6-1.75c taker fee drag.

**Result:** The counterargument holds on this grid. The covariance-penalized Kelly solver uses strictly causal trailing 14-date game/sport correlations shrunk toward diagonal, but after paired 5-day circular block bootstrap (B=5000) and BH+Holm across the FULL grid, P3 does not deliver a significant OOS E[log W]/slate improvement over simple max-1-leg-per-game quarter-Kelly singles (P1). At delta_p=0 all F1/F2 cells bleed and most F3 cells bleed (P2 shows a small non-significant positive point estimate from structural sport-cap under-deployment): the taker fee schedule (ceil(0.07*p*(1-p)*100)/100) creates a negative fee drag that no slate optimizer removes. $1 stake quantization further hurts small bankrolls.

## Coverage and guardrails
- F3 real Kalshi ask panel: rows=25794, ET dates=20 (2026-12-03..2026-12-25), games=806, sports={'NBA': 13519, 'NCAAB': 10192, 'NHL': 2083}; full F3 coverage gate (>=15 dates, >=23k legs) = PASS.
- F1 test=2024-25: rows=33900, dates=149 (2024-11-04..2025-04-07); F2 test=2025-26: rows=33432, dates=145 (2025-11-03..2026-04-06). F1/F2 usable real-vig panels are NCAAB-only because fs_parlay_legs has f_p_model only for NCAAB; 2023-24 real-vig rows=57119 with usable p_model rows=0, so F1 has no 2023-24 training model rows (fallback: strictly prior 2024-25 test dates only).
- translated_main_fair rows used = 0 (excluded 631421 rows); ET slate_date from game_start_utc -> America/New_York; Nov 28-29, Out/DNP, void/scalar excluded; no SQLite opened; all taker fees exact ceil(0.07*p*(1-p)*100)/100.
- Bootstrap: B=5000, 5-day circular block; formal tests in full grid=1296, BH<=0.05=328, Holm<=0.05=0.

## Walk-forward correlation structure (residual = hit - p_model)
Descriptive full-sample raw pooled residual correlations:

| Fold | rho same-game same-side | rho same-game opp-side | rho within-sport cross-game | rho cross-sport | pair counts same/opp/ws/xs |
|---|---|---|---|---|---|
| F1 | 0.1152 | -0.4117 | -0.0146 | NA | 33672/303732/195112/0 |
| F2 | 0.1341 | -0.4254 | -0.0147 | NA | 33004/298320/190503/0 |
| F3 | 0.0254 | 0.5367 | -0.0145 | -0.0026 | 965189/21804/14836/7394 |

Strictly causal trailing-14-date shrunken components (mean over test dates):

| Fold | same | opp | within-sport | cross-sport | prior-window dates / test dates |
|---|---|---|---|---|---|
| F1 | 0.0678 | -0.2610 | -0.0135 | 0.0000 | 148/149 |
| F2 | 0.0838 | -0.2803 | -0.0149 | 0.0000 | 145/145 |
| F3 | 0.0212 | 0.1407 | -0.0230 | -0.0027 | 20/20 |

Reference SLQ-069 descriptive residual corr: {"rho_same_game_same_side": 0.115854, "rho_cross_game": 0.000991, "per_fold": {"F1": {"rho_same_game_same_side": 0.115854, "n_same_game_same_side_pairs": 33672, "rho_same_game_all_pairs": -0.196502, "n_same_game_all_pairs": 84294, "rho_cross_game": 0.000991, "n_cross_game_pairs": 195112}, "F2": {"rho_same_game_same_side": 0.134726, "n_same_game_same_side_pairs": 33004, "rho_same_game_all_pairs": -0.194439, "n_same_game_all_pairs": 82724, "rho_cross_game": -0.001595, "n_cross_game_pairs": 190503}, "F3": {"rho_same_game_same_side": 0.026054, "n_same_game_same_side_pairs": 915842, "rho_same_game_all_pairs": 0.026373, "n_same_game_all_pairs": 917142, "rho_cross_game": 0.017788, "n_cross_game_pairs": 22220}}}

## Main results by fold (discrete $1 quantization, selected deltas)
### F1
**delta_p = +0.00**

| W0 | Policy | E[log W]/slate | ROI | CVaR95 | Sharpe/slate | Sortino | P(ruin) boot | turnover | fee drag | BH q(logW) |
|---|---|---|---|---|---|---|---|---|---|---|
| 25 | P0_unconstrained_top5 | -0.0125 | -12.5676% | -0.1592 | -0.171 | -0.213 | 0.107 | 0.079 | 0.0396 | 0.148 |
| 25 | P1_orthogonal_singles | -0.0124 | -10.4169% | -0.1534 | -0.174 | -0.223 | 0.088 | 0.082 | 0.0404 | 0.149 |
| 25 | P2_cross_sport_parity | -0.0062 | -17.2420% | -0.0691 | -0.166 | -0.217 | 0.000 | 0.032 | 0.0412 | 0.125 |
| 25 | P3_markowitz_kelly_cvar | -0.0129 | -47.0481% | -0.2047 | -0.162 | -0.211 | 0.114 | 0.030 | 0.0702 | 0.140 |
| 25 | P4_rr_combo_sub25x | -0.0131 | -41.7183% | -0.2303 | -0.186 | -0.219 | 0.161 | 0.022 | 0.0762 | 0.211 |
| 100 | P0_unconstrained_top5 | -0.0225 | -17.0022% | -0.2035 | -0.262 | -0.303 | 0.141 | 0.116 | 0.0396 | 0.017 |
| 100 | P1_orthogonal_singles | -0.0217 | -15.6669% | -0.1868 | -0.277 | -0.318 | 0.098 | 0.111 | 0.0399 | 0.009 |
| 100 | P2_cross_sport_parity | -0.0097 | -16.4278% | -0.0953 | -0.195 | -0.239 | 0.000 | 0.064 | 0.0407 | 0.057 |
| 100 | P3_markowitz_kelly_cvar | -0.0219 | -42.8969% | -0.2583 | -0.209 | -0.247 | 0.184 | 0.083 | 0.0505 | 0.058 |
| 100 | P4_rr_combo_sub25x | -0.0217 | -21.1039% | -0.2563 | -0.157 | -0.223 | 0.283 | 0.075 | 0.0789 | 0.234 |
| 500 | P0_unconstrained_top5 | -0.0259 | -16.7289% | -0.2575 | -0.250 | -0.288 | 0.042 | 0.174 | 0.0385 | 0.014 |
| 500 | P1_orthogonal_singles | -0.0276 | -14.2356% | -0.2394 | -0.288 | -0.325 | 0.052 | 0.172 | 0.0391 | 0.006 |
| 500 | P2_cross_sport_parity | -0.0140 | -16.8981% | -0.1037 | -0.221 | -0.263 | 0.000 | 0.092 | 0.0404 | 0.012 |
| 500 | P3_markowitz_kelly_cvar | -0.0284 | -53.2824% | -0.2786 | -0.202 | -0.247 | 0.150 | 0.141 | 0.0455 | 0.052 |
| 500 | P4_rr_combo_sub25x | -0.0331 | -18.2335% | -0.2792 | -0.206 | -0.274 | 0.303 | 0.126 | 0.0775 | 0.073 |

**delta_p = +0.04**

| W0 | Policy | E[log W]/slate | ROI | CVaR95 | Sharpe/slate | Sortino | P(ruin) boot | turnover | fee drag | BH q(logW) |
|---|---|---|---|---|---|---|---|---|---|---|
| 25 | P0_unconstrained_top5 | -0.0124 | -15.7222% | -0.1600 | -0.180 | -0.218 | 0.083 | 0.068 | 0.0392 | 0.118 |
| 25 | P1_orthogonal_singles | -0.0125 | -10.5560% | -0.1656 | -0.170 | -0.216 | 0.116 | 0.084 | 0.0402 | 0.184 |
| 25 | P2_cross_sport_parity | -0.0062 | -16.7290% | -0.0717 | -0.165 | -0.216 | 0.000 | 0.033 | 0.0410 | 0.135 |
| 25 | P3_markowitz_kelly_cvar | -0.0123 | -95.4585% | -0.2035 | -0.255 | -0.248 | 0.114 | 0.012 | 0.0968 | 0.258 |
| 25 | P4_rr_combo_sub25x | -0.0130 | -41.6500% | -0.2297 | -0.185 | -0.218 | 0.156 | 0.022 | 0.0770 | 0.211 |
| 100 | P0_unconstrained_top5 | -0.0225 | -17.4007% | -0.2114 | -0.257 | -0.299 | 0.141 | 0.113 | 0.0396 | 0.021 |
| 100 | P1_orthogonal_singles | -0.0224 | -14.7597% | -0.2094 | -0.271 | -0.307 | 0.135 | 0.115 | 0.0398 | 0.012 |
| 100 | P2_cross_sport_parity | -0.0099 | -16.4689% | -0.0959 | -0.196 | -0.239 | 0.000 | 0.065 | 0.0407 | 0.054 |
| 100 | P3_markowitz_kelly_cvar | -0.0216 | -71.1121% | -0.2583 | -0.258 | -0.284 | 0.149 | 0.034 | 0.0725 | 0.022 |
| 100 | P4_rr_combo_sub25x | -0.0229 | -21.6478% | -0.2613 | -0.165 | -0.232 | 0.315 | 0.075 | 0.0786 | 0.205 |
| 500 | P0_unconstrained_top5 | -0.0268 | -17.1981% | -0.2636 | -0.260 | -0.298 | 0.050 | 0.171 | 0.0383 | 0.006 |
| 500 | P1_orthogonal_singles | -0.0274 | -14.2045% | -0.2505 | -0.285 | -0.322 | 0.051 | 0.173 | 0.0391 | 0.012 |
| 500 | P2_cross_sport_parity | -0.0138 | -16.9321% | -0.1038 | -0.217 | -0.258 | 0.000 | 0.092 | 0.0403 | 0.012 |
| 500 | P3_markowitz_kelly_cvar | -0.0326 | -71.4756% | -0.2780 | -0.276 | -0.320 | 0.224 | 0.073 | 0.0581 | 0.017 |
| 500 | P4_rr_combo_sub25x | -0.0327 | -18.1807% | -0.2794 | -0.208 | -0.274 | 0.293 | 0.125 | 0.0773 | 0.071 |

### F2
**delta_p = +0.00**

| W0 | Policy | E[log W]/slate | ROI | CVaR95 | Sharpe/slate | Sortino | P(ruin) boot | turnover | fee drag | BH q(logW) |
|---|---|---|---|---|---|---|---|---|---|---|
| 25 | P0_unconstrained_top5 | -0.0132 | -29.4636% | -0.1398 | -0.263 | -0.282 | 0.032 | 0.041 | 0.0379 | 0.009 |
| 25 | P1_orthogonal_singles | -0.0109 | -12.1029% | -0.1360 | -0.147 | -0.183 | 0.045 | 0.105 | 0.0374 | 0.197 |
| 25 | P2_cross_sport_parity | -0.0028 | -8.7063% | -0.0609 | -0.091 | -0.115 | 0.000 | 0.034 | 0.0379 | 0.521 |
| 25 | P3_markowitz_kelly_cvar | -0.0134 | -45.1600% | -0.2085 | -0.141 | -0.208 | 0.152 | 0.031 | 0.0591 | 0.097 |
| 25 | P4_rr_combo_sub25x | -0.0128 | -58.4382% | -0.2059 | -0.237 | -0.245 | 0.121 | 0.016 | 0.0729 | 0.177 |
| 100 | P0_unconstrained_top5 | -0.0184 | -18.4915% | -0.1734 | -0.244 | -0.280 | 0.024 | 0.133 | 0.0373 | 0.036 |
| 100 | P1_orthogonal_singles | -0.0185 | -14.0628% | -0.1847 | -0.235 | -0.270 | 0.015 | 0.146 | 0.0379 | 0.019 |
| 100 | P2_cross_sport_parity | -0.0067 | -7.6772% | -0.0942 | -0.123 | -0.157 | 0.000 | 0.082 | 0.0380 | 0.257 |
| 100 | P3_markowitz_kelly_cvar | -0.0223 | -58.1909% | -0.2427 | -0.247 | -0.287 | 0.161 | 0.047 | 0.0535 | 0.004 |
| 100 | P4_rr_combo_sub25x | -0.0223 | -59.6358% | -0.2340 | -0.257 | -0.286 | 0.167 | 0.040 | 0.0749 | 0.021 |
| 500 | P0_unconstrained_top5 | -0.0251 | -20.1936% | -0.2227 | -0.300 | -0.329 | 0.005 | 0.178 | 0.0374 | 0.004 |
| 500 | P1_orthogonal_singles | -0.0251 | -14.3907% | -0.2642 | -0.242 | -0.273 | 0.018 | 0.209 | 0.0378 | 0.019 |
| 500 | P2_cross_sport_parity | -0.0083 | -8.6860% | -0.1034 | -0.132 | -0.167 | 0.000 | 0.095 | 0.0379 | 0.237 |
| 500 | P3_markowitz_kelly_cvar | -0.0339 | -54.2234% | -0.2785 | -0.272 | -0.325 | 0.208 | 0.098 | 0.0463 | 0.004 |
| 500 | P4_rr_combo_sub25x | -0.0333 | -45.2563% | -0.2630 | -0.237 | -0.301 | 0.259 | 0.119 | 0.0767 | 0.048 |

**delta_p = +0.04**

| W0 | Policy | E[log W]/slate | ROI | CVaR95 | Sharpe/slate | Sortino | P(ruin) boot | turnover | fee drag | BH q(logW) |
|---|---|---|---|---|---|---|---|---|---|---|
| 25 | P0_unconstrained_top5 | -0.0131 | -23.2770% | -0.1392 | -0.211 | -0.241 | 0.059 | 0.061 | 0.0365 | 0.071 |
| 25 | P1_orthogonal_singles | -0.0104 | -10.0698% | -0.1315 | -0.156 | -0.194 | 0.038 | 0.111 | 0.0374 | 0.194 |
| 25 | P2_cross_sport_parity | -0.0032 | -9.7469% | -0.0616 | -0.103 | -0.129 | 0.000 | 0.035 | 0.0379 | 0.436 |
| 25 | P3_markowitz_kelly_cvar | -0.0133 | -49.2412% | -0.2299 | -0.128 | -0.190 | 0.155 | 0.031 | 0.0689 | 0.093 |
| 25 | P4_rr_combo_sub25x | -0.0128 | -58.4382% | -0.2059 | -0.237 | -0.245 | 0.121 | 0.016 | 0.0729 | 0.177 |
| 100 | P0_unconstrained_top5 | -0.0178 | -18.9590% | -0.1794 | -0.236 | -0.271 | 0.023 | 0.134 | 0.0370 | 0.037 |
| 100 | P1_orthogonal_singles | -0.0158 | -11.0049% | -0.2046 | -0.184 | -0.221 | 0.013 | 0.165 | 0.0380 | 0.071 |
| 100 | P2_cross_sport_parity | -0.0057 | -6.6741% | -0.0971 | -0.104 | -0.134 | 0.000 | 0.083 | 0.0380 | 0.412 |
| 100 | P3_markowitz_kelly_cvar | -0.0231 | -62.8670% | -0.2670 | -0.240 | -0.274 | 0.193 | 0.038 | 0.0637 | 0.004 |
| 100 | P4_rr_combo_sub25x | -0.0228 | -57.5765% | -0.2279 | -0.271 | -0.300 | 0.175 | 0.041 | 0.0748 | 0.012 |
| 500 | P0_unconstrained_top5 | -0.0247 | -20.0770% | -0.2246 | -0.286 | -0.319 | 0.006 | 0.182 | 0.0374 | 0.006 |
| 500 | P1_orthogonal_singles | -0.0227 | -12.6238% | -0.2635 | -0.212 | -0.242 | 0.009 | 0.223 | 0.0378 | 0.037 |
| 500 | P2_cross_sport_parity | -0.0072 | -7.4757% | -0.1029 | -0.116 | -0.149 | 0.000 | 0.096 | 0.0379 | 0.318 |
| 500 | P3_markowitz_kelly_cvar | -0.0285 | -47.3495% | -0.2844 | -0.180 | -0.238 | 0.165 | 0.142 | 0.0434 | 0.069 |
| 500 | P4_rr_combo_sub25x | -0.0336 | -41.4457% | -0.2682 | -0.238 | -0.299 | 0.288 | 0.126 | 0.0765 | 0.071 |

### F3
**delta_p = +0.00**

| W0 | Policy | E[log W]/slate | ROI | CVaR95 | Sharpe/slate | Sortino | P(ruin) boot | turnover | fee drag | BH q(logW) |
|---|---|---|---|---|---|---|---|---|---|---|
| 25 | P0_unconstrained_top5 | -0.0534 | -22.3539% | -0.2349 | -0.320 | -0.387 | 0.000 | 0.166 | 0.0461 | 0.087 |
| 25 | P1_orthogonal_singles | -0.0230 | -14.8321% | -0.2348 | -0.146 | -0.200 | 0.000 | 0.167 | 0.0508 | 0.851 |
| 25 | P2_cross_sport_parity | 0.0357 | 14.3836% | -0.2738 | 0.198 | 0.323 | 0.000 | 0.189 | 0.0630 | 0.669 |
| 25 | P3_markowitz_kelly_cvar | -0.0292 | -13.1573% | -0.2818 | -0.101 | -0.165 | 0.004 | 0.201 | 0.0751 | 0.842 |
| 25 | P4_rr_combo_sub25x | -0.0478 | -16.1349% | -0.2717 | -0.176 | -0.268 | 0.054 | 0.196 | 0.0827 | 0.734 |
| 100 | P0_unconstrained_top5 | -0.0350 | -13.6992% | -0.2687 | -0.170 | -0.223 | 0.000 | 0.227 | 0.0482 | 0.689 |
| 100 | P1_orthogonal_singles | -0.0160 | -8.8382% | -0.2731 | -0.088 | -0.121 | 0.000 | 0.221 | 0.0527 | 0.923 |
| 100 | P2_cross_sport_parity | 0.0265 | 9.6455% | -0.2806 | 0.138 | 0.228 | 0.000 | 0.206 | 0.0620 | 0.753 |
| 100 | P3_markowitz_kelly_cvar | -0.0413 | -15.6506% | -0.2849 | -0.132 | -0.208 | 0.000 | 0.234 | 0.0754 | 0.725 |
| 100 | P4_rr_combo_sub25x | -0.0504 | -17.4271% | -0.2819 | -0.178 | -0.261 | 0.006 | 0.228 | 0.0906 | 0.751 |
| 500 | P0_unconstrained_top5 | -0.0425 | -15.3114% | -0.2849 | -0.196 | -0.249 | 0.000 | 0.245 | 0.0479 | 0.632 |
| 500 | P1_orthogonal_singles | -0.0250 | -12.0646% | -0.2855 | -0.135 | -0.176 | 0.000 | 0.244 | 0.0518 | 0.852 |
| 500 | P2_cross_sport_parity | 0.0252 | 9.0572% | -0.2869 | 0.130 | 0.213 | 0.000 | 0.211 | 0.0619 | 0.777 |
| 500 | P3_markowitz_kelly_cvar | -0.0444 | -16.3886% | -0.2870 | -0.134 | -0.210 | 0.000 | 0.246 | 0.0758 | 0.725 |
| 500 | P4_rr_combo_sub25x | -0.0596 | -18.3547% | -0.2869 | -0.215 | -0.298 | 0.000 | 0.245 | 0.0891 | 0.705 |

**delta_p = +0.04**

| W0 | Policy | E[log W]/slate | ROI | CVaR95 | Sharpe/slate | Sortino | P(ruin) boot | turnover | fee drag | BH q(logW) |
|---|---|---|---|---|---|---|---|---|---|---|
| 25 | P0_unconstrained_top5 | -0.0534 | -22.0430% | -0.2349 | -0.317 | -0.383 | 0.000 | 0.169 | 0.0462 | 0.058 |
| 25 | P1_orthogonal_singles | -0.0042 | -3.1746% | -0.2363 | -0.022 | -0.037 | 0.000 | 0.168 | 0.0515 | 0.999 |
| 25 | P2_cross_sport_parity | 0.0351 | 13.9476% | -0.2612 | 0.191 | 0.311 | 0.000 | 0.194 | 0.0633 | 0.680 |
| 25 | P3_markowitz_kelly_cvar | -0.0229 | -10.7772% | -0.2830 | -0.078 | -0.128 | 0.008 | 0.208 | 0.0760 | 0.859 |
| 25 | P4_rr_combo_sub25x | -0.0083 | -3.5117% | -0.2717 | -0.028 | -0.048 | 0.046 | 0.204 | 0.0845 | 0.999 |
| 100 | P0_unconstrained_top5 | -0.0280 | -11.6926% | -0.2673 | -0.131 | -0.180 | 0.000 | 0.225 | 0.0481 | 0.807 |
| 100 | P1_orthogonal_singles | -0.0160 | -8.8411% | -0.2692 | -0.088 | -0.120 | 0.000 | 0.221 | 0.0528 | 0.923 |
| 100 | P2_cross_sport_parity | 0.0211 | 7.6002% | -0.2817 | 0.109 | 0.174 | 0.000 | 0.210 | 0.0623 | 0.852 |
| 100 | P3_markowitz_kelly_cvar | -0.0277 | -11.8599% | -0.2842 | -0.085 | -0.142 | 0.001 | 0.234 | 0.0770 | 0.852 |
| 100 | P4_rr_combo_sub25x | -0.0502 | -17.6387% | -0.2810 | -0.180 | -0.262 | 0.006 | 0.226 | 0.0902 | 0.746 |
| 500 | P0_unconstrained_top5 | -0.0389 | -14.2815% | -0.2838 | -0.179 | -0.231 | 0.000 | 0.245 | 0.0477 | 0.685 |
| 500 | P1_orthogonal_singles | -0.0243 | -12.0493% | -0.2845 | -0.130 | -0.169 | 0.000 | 0.245 | 0.0521 | 0.853 |
| 500 | P2_cross_sport_parity | 0.0198 | 6.9433% | -0.2867 | 0.100 | 0.159 | 0.000 | 0.216 | 0.0622 | 0.852 |
| 500 | P3_markowitz_kelly_cvar | -0.0420 | -15.8968% | -0.2874 | -0.125 | -0.201 | 0.000 | 0.247 | 0.0773 | 0.734 |
| 500 | P4_rr_combo_sub25x | -0.0609 | -19.0810% | -0.2870 | -0.222 | -0.304 | 0.000 | 0.244 | 0.0898 | 0.687 |

## P3 (covariance Kelly) vs P1 (max-1-leg/game quarter-Kelly singles) paired contrasts
| Fold | delta_p | Sizing | mean diff E[log W]/slate (across W0) | mean diff ROI | min p diff logW | min p diff ROI |
|---|---|---|---|---|---|---|
| F1 | +0.00 | discrete_1usd | -0.00048 | -34.3027% | 0.9852 | 0.0360 |
| F1 | +0.00 | continuous_diag | -0.00009 | -49.7317% | 0.9592 | 0.0108 |
| F1 | +0.02 | discrete_1usd | -0.00173 | -33.5549% | 0.6136 | 0.0188 |
| F1 | +0.02 | continuous_diag | -0.00075 | -48.3231% | 0.9712 | 0.0080 |
| F1 | +0.04 | discrete_1usd | -0.00143 | -66.1754% | 0.7016 | 0.0002 |
| F1 | +0.04 | continuous_diag | -0.00016 | -62.4470% | 0.9340 | 0.0002 |
| F1 | +0.06 | discrete_1usd | -0.00193 | -51.9949% | 0.6564 | 0.0002 |
| F1 | +0.06 | continuous_diag | -0.00042 | -55.8679% | 0.9316 | 0.0002 |
| F2 | +0.00 | discrete_1usd | -0.00504 | -39.0060% | 0.4136 | 0.0036 |
| F2 | +0.00 | continuous_diag | -0.00663 | -41.8620% | 0.2644 | 0.0060 |
| F2 | +0.02 | discrete_1usd | -0.00767 | -34.0653% | 0.2376 | 0.0084 |
| F2 | +0.02 | continuous_diag | -0.00534 | -31.7705% | 0.4484 | 0.0152 |
| F2 | +0.04 | discrete_1usd | -0.00530 | -41.9197% | 0.4124 | 0.0002 |
| F2 | +0.04 | continuous_diag | -0.00780 | -38.3900% | 0.2452 | 0.0032 |
| F2 | +0.06 | discrete_1usd | -0.00592 | -44.4192% | 0.4512 | 0.0002 |
| F2 | +0.06 | continuous_diag | -0.00805 | -45.6110% | 0.1972 | 0.0004 |
| F3 | +0.00 | discrete_1usd | -0.01695 | -3.1539% | 0.5212 | 0.6600 |
| F3 | +0.00 | continuous_diag | -0.01975 | -4.5722% | 0.6460 | 0.7500 |
| F3 | +0.02 | discrete_1usd | -0.01089 | -0.2937% | 0.6148 | 0.7976 |
| F3 | +0.02 | continuous_diag | -0.01835 | -3.4248% | 0.6440 | 0.8168 |
| F3 | +0.04 | discrete_1usd | -0.01602 | -4.8229% | 0.6084 | 0.6916 |
| F3 | +0.04 | continuous_diag | -0.01700 | -3.3581% | 0.6616 | 0.7956 |
| F3 | +0.06 | discrete_1usd | -0.02015 | -4.6324% | 0.5252 | 0.6852 |
| F3 | +0.06 | continuous_diag | -0.01638 | -1.2343% | 0.7152 | 0.9136 |

## Bleed compression at delta_p = 0
- Cells with positive point E[log W]/slate at delta_p=0: 6 of 90.
  - best point: `F3|W0=25|dp=0.00|P2_cross_sport_parity|discrete_1usd` logW=0.03568, ROI=14.3836%, fee_drag=0.0630, BH_q=0.669
  - best point: `F3|W0=100|dp=0.00|P2_cross_sport_parity|discrete_1usd` logW=0.02646, ROI=9.6455%, fee_drag=0.0620, BH_q=0.753
  - best point: `F3|W0=500|dp=0.00|P2_cross_sport_parity|discrete_1usd` logW=0.02524, ROI=9.0572%, fee_drag=0.0619, BH_q=0.777
  - best point: `F3|W0=25|dp=0.00|P2_cross_sport_parity|continuous_diag` logW=0.02486, ROI=8.8414%, fee_drag=0.0619, BH_q=0.785
  - best point: `F3|W0=100|dp=0.00|P2_cross_sport_parity|continuous_diag` logW=0.02486, ROI=8.8414%, fee_drag=0.0619, BH_q=0.785
- Turnover is matched at tau=0.25 of current bankroll per ET slate for P0/P1/P3/P4; P2 is structurally capped at 40% of budget per sport (so fewer than 3 sports present deploys less). Fee drag is the fee share of ticket cost; at delta_p=0 it dominates selection edge.

## $1 discrete quantization diagnostic
- Discrete minus continuous E[log W]/slate summary: {"W0=25": {"mean_discrete_minus_continuous_log_w": 0.010596, "median": 0.009756, "n": 60}, "W0=100": {"mean_discrete_minus_continuous_log_w": 0.008282, "median": 0.009396, "n": 60}, "W0=500": {"mean_discrete_minus_continuous_log_w": 0.005484, "median": 0.003469, "n": 60}}
- Small-bankroll W0=25 suffers the largest quantization drag; continuous cells are diagnostic only and do not allow real $1 tickets.

## Maker adverse-selection diagnostic (diagnostic only, no maker claim)
- status=ok, rows=9989, dates=10 (2026-12-08..2026-12-21), maker_claim_allowed=False.
  - Z3_35_65c L_bid: fill_rate=0.204, y_fill=0.477, y_unfilled=0.479, adverse_vs_unfilled=-0.16pp, ROI_fill_diagnostic_only=-2.3449%
  - Z3_35_65c L_1c: fill_rate=0.302, y_fill=0.469, y_unfilled=0.482, adverse_vs_unfilled=-1.33pp, ROI_fill_diagnostic_only=-3.7776%
  - ALL35_95c L_bid: fill_rate=0.155, y_fill=0.665, y_unfilled=0.722, adverse_vs_unfilled=-5.73pp, ROI_fill_diagnostic_only=-0.4802%
  - ALL35_95c L_1c: fill_rate=0.276, y_fill=0.696, y_unfilled=0.720, adverse_vs_unfilled=-2.38pp, ROI_fill_diagnostic_only=-0.8252%
- Note: SLQ-078 is a pure orderbook taker study at real asks; shadow_sim has <15 ET dates and is used only to sanity-check fill-conditional adverse selection. No maker ROI/EDGE claim.

## Limitations and confidence
- F1/F2 are NCAAB-only real-vig panels; cross-sport parity and cross-sport covariance are only identified in F3 (20 ET dates).
- 2023-24 real-vig rows exist for NBA/NHL but carry zero usable model probabilities; F1 train has no real-vig model rows, so its early-date causal covariance falls back to identity/diagonal.
- F3 has 20 ET dates (gate passes); sparse dates (e.g. 34 legs) can make P2/P4 infeasible or structurally under-deployed.
- Confidence: fee-drag negative bleed at delta_p=0 = HIGH; zero optimizer improvement after full-grid BH+Holm = MODERATE (grid/fold-dependent); causal correlation structure = MODERATE (short trailing windows, NCAAB-heavy training); maker adverse selection = UNKNOWN (diagnostic only, shadow_sim <15 ET dates).

## Artifacts
- Script: `research/freebuff_runs/slq078_pure_orderbook_multi_asset_markowitz_kelly_slate_portfolio_covariance_sizing.py`
- JSON: `research/freebuff_runs/slq078_pure_orderbook_multi_asset_markowitz_kelly_slate_portfolio_covariance_sizing.json`
- Report: `research/freebuff_runs/slq078_pure_orderbook_multi_asset_markowitz_kelly_slate_portfolio_covariance_sizing.md`
- No intermediate prediction dumps were written; only compact JSON/MD/script. No git commit/push.
