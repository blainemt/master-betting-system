# Exp 325 Results: NFL Key-Number Dead-Zone & Alt-Spread Ladder Discontinuity (KXNFLSPREAD)

- **Spec SHA-256:** `306bc4d2c6237453301a54977eec16930ed7781af1f79da07d95727fbec68e4d`
- **OOS Games (2016-2025):** 2761 (expanding train 1999..t-1; `corr(spread_line, home-away) = 0.4274`)
- **Real Kalshi Half-Spread (75-92% band, snapshots.db):** mean `0.64c`, median `0.50c`
- **Real Settled Kalshi KXNFLSPREAD (Dec 2026 chalk_capture, ask 0.70-0.95):** 227 legs across 30 matched games (0 unmatched)

## Formal Pre-Registered Cells (N_cells = 16, B = 4,000, BH + Holm)

| Cell | Description | n | Clusters | Est | 95% CI | p | BH q | Holm p |
|---|---|---:|---:|---:|---|---:|---:|---:|
| C01 | OOS 2016-25 KEY_CUSHION_NO hit-p_gauss (pp) | 9036 | 215 | +3.683pp | [+2.768, +4.554] | 0.0003 | 0.0007 | 0.0040 |
| C02 | OOS 2016-25 SHORT_KEY_NO hit-p_gauss (pp) | 8327 | 215 | +2.626pp | [+1.640, +3.573] | 0.0003 | 0.0007 | 0.0040 |
| C03 | OOS 2016-25 KEY_CUSHION_NO minus SHORT_KEY_NO (pp) | 9036/8327 | 215 | +1.057pp | [+0.635, +1.493] | 0.0003 | 0.0007 | 0.0040 |
| C04 | OOS 2016-25 DEAD_ZONE_NO hit-p_gauss (pp) | 10768 | 215 | +3.472pp | [+2.487, +4.424] | 0.0003 | 0.0007 | 0.0040 |
| C05 | OOS 2016-25 KEY_HOOK_YES hit-p_gauss (pp) | 226 | 110 | +5.151pp | [-0.286, +10.129] | 0.0632 | 0.1265 | 0.6323 |
| C06 | OOS 2016-25 PAST_KEY_YES hit-p_gauss (pp) | 191 | 104 | +1.634pp | [-4.812, +7.629] | 0.6081 | 0.7484 | 1.0000 |
| C07 | OOS 2016-25 M_emp vs M_gauss Log-Loss gain (NO) | 49357 | 215 | -0.000 | [-0.001, +0.001] | 0.7955 | 0.8486 | 1.0000 |
| C08 | OOS 2016-25 M_emp vs M_gauss Log-Loss gain (YES) | 816 | 127 | -0.011 | [-0.025, +0.004] | 0.1322 | 0.2351 | 1.0000 |
| C09 | Sim Kalshi Taker ROI KEY_CUSHION_NO vs M_gauss (%) | 9036 | 215 | +2.499% | [+1.446, +3.552] | 0.0003 | 0.0007 | 0.0040 |
| C10 | Sim Kalshi Maker ROI KEY_CUSHION_NO vs M_gauss (%) | 9036 | 215 | +4.101% | [+3.056, +5.160] | 0.0003 | 0.0007 | 0.0040 |
| C11 | Real Kalshi Dec26 KEY_CUSHION_NO Taker ROI (%) | 52 | 24 | -8.487% | [-23.184, +4.120] | 0.2267 | 0.3297 | 1.0000 |
| C12 | Real Kalshi Dec26 SHORT_KEY_NO Taker ROI (%) | 51 | 25 | -8.974% | [-23.120, +3.831] | 0.2067 | 0.3297 | 1.0000 |
| C13 | Real Kalshi Dec26 DEAD_ZONE_NO Taker ROI (%) | 19 | 10 | +1.853% | [-7.978, +8.143] | 0.5611 | 0.7481 | 1.0000 |
| C14 | Real Kalshi Dec26 KEY_CUSHION_NO - SHORT_KEY_NO hit-ask (pp) | 52/51 | 26 | +0.477pp | [-7.366, +6.936] | 0.8895 | 0.8895 | 1.0000 |
| C15 | Real Kalshi Dec26 YES rungs Taker ROI (%) | 46 | 14 | -2.841% | [-23.978, +9.447] | 0.7845 | 0.8486 | 1.0000 |
| C16 | Real Kalshi Dec26 NO (p_emp-mid): KEY_CUSHION - SHORT_KEY (pp) | 52/51 | 26 | +2.960pp | [-0.123, +6.279] | 0.0632 | 0.1265 | 0.6323 |

## Season-by-Season Stability (2016-2025)
- **2016** (n=267, sigma=13.505): KEY_NO=+4.51pp, SHORT_NO=+4.36pp, diff=+0.15pp, LL_gain=-0.00039
- **2017** (n=267, sigma=13.413): KEY_NO=+3.51pp, SHORT_NO=+2.35pp, diff=+1.17pp, LL_gain=-0.00021
- **2018** (n=267, sigma=13.398): KEY_NO=+4.18pp, SHORT_NO=+3.31pp, diff=+0.87pp, LL_gain=-0.00027
- **2019** (n=267, sigma=13.378): KEY_NO=+1.60pp, SHORT_NO=-0.09pp, diff=+1.69pp, LL_gain=-0.00167
- **2020** (n=269, sigma=13.364): KEY_NO=+2.93pp, SHORT_NO=+1.25pp, diff=+1.68pp, LL_gain=-0.00261
- **2021** (n=285, sigma=13.334): KEY_NO=+1.46pp, SHORT_NO=+0.17pp, diff=+1.29pp, LL_gain=-0.00087
- **2022** (n=284, sigma=13.344): KEY_NO=+6.03pp, SHORT_NO=+5.13pp, diff=+0.90pp, LL_gain=+0.00144
- **2023** (n=285, sigma=13.267): KEY_NO=+3.16pp, SHORT_NO=+1.64pp, diff=+1.52pp, LL_gain=+0.00158
- **2024** (n=285, sigma=13.263): KEY_NO=+3.77pp, SHORT_NO=+4.09pp, diff=-0.32pp, LL_gain=+0.00084
- **2025** (n=285, sigma=13.242): KEY_NO=+5.30pp, SHORT_NO=+3.73pp, diff=+1.57pp, LL_gain=+0.00088
