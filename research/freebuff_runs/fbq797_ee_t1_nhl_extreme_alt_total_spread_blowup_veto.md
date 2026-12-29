# FBQ-797 — NHL extreme alt-total / alt-spread booster blowup veto (EE all-sport boosters T1)

## Verdict: **NO EDGE**

The strongest counterargument holds: high-probability NO legs pay little, the ceil fee is a large share of a 3–10c margin, and the market already prices goalie / pace / penalty regimes into the close. No veto or cell tested produces a fee-adjusted ROI with a positive clustered lower bound, so no EDGE or DEPLOYABLE FIX is claimed.

## Data & method
- Prices: real-vig Odds API NHL alternate_totals closes (Under = NO Over 8.5/9.5/10.5), best-of-ladder implied probability, `fee = ceil(7*p*(1-p))/100` per $1 contract. No translated_main_fair synthetic rows are used.
- Outcomes: fs_nhl_dataset team totals (2023-24 -> 2026-27 YTD), matched to odds events by ET slate_date + teams.
- Vetoes (thresholds fit on train seasons only): backup/unconfirmed starting goalie, goalie back-to-back, top-quartile combined shot pace, top-quartile penalty/PP regime.
- Folds: F1 train 2023-24 / test 2024-25; F2 train 2023-24+2024-25 / test 2025-26. Nov 28–29 excluded.

## Unconditional hit rate vs price (no veto), target band 85–98c
| rung | n | hit rate | mean ask | hit - ask |
|------|---|----------|----------|-----------|
| 8.5 | 1573 | 0.8487 | 0.8711 | -0.0224 |
| 9.5 | 3120 | 0.9263 | 0.9424 | -0.0161 |
| 10.5 | 1644 | 0.9483 | 0.9676 | -0.0193 |

## Walk-forward F1/F2 (fee-adjusted ROI, game/date-clustered CI; $1 per leg)
| fold | rung | veto | n | hit rate | mean ask | ROI | profit/$ | 95% CI | p(ROI<=0) | BH q |
|------|------|------|---|----------|----------|-----|--------|--------|-----------|------|
| F1 | 8.5 | unvetoed | 648 | 0.8534 | 0.8721 | -3.26% | -18.62 | [-5.49, -0.97] | 0.994 | 1.0 |
| F1 | 8.5 | goalie | 308 | 0.8669 | 0.8741 | -1.95% | -5.30 | [-5.34, +1.24] | 0.877 | 1.0 |
| F1 | 8.5 | pace | 629 | 0.8521 | 0.8723 | -3.42% | -19.00 | [-5.90, -1.10] | 0.993 | 1.0 |
| F1 | 8.5 | pen | 648 | 0.8534 | 0.8721 | -3.26% | -18.62 | [-5.53, -0.91] | 0.996 | 1.0 |
| F1 | 8.5 | any | 296 | 0.8615 | 0.8744 | -2.59% | -6.78 | [-5.86, +0.69] | 0.940 | 1.0 |
| F1 | 8.5 | shot_sym | 540 | 0.8463 | 0.8724 | -4.10% | -19.52 | [-6.73, -1.46] | 0.999 | 1.0 |
| F1 | 8.5 | pp_diff | 625 | 0.8560 | 0.8723 | -2.98% | -16.41 | [-5.34, -0.72] | 0.992 | 1.0 |
| F1 | 9.5 | unvetoed | 1289 | 0.9247 | 0.9425 | -2.92% | -35.81 | [-4.04, -1.76] | 1.000 | 1.0 |
| F1 | 9.5 | goalie | 509 | 0.9391 | 0.9467 | -1.84% | -8.97 | [-3.56, -0.21] | 0.987 | 1.0 |
| F1 | 9.5 | pace | 1211 | 0.9257 | 0.9433 | -2.90% | -33.50 | [-4.22, -1.66] | 1.000 | 1.0 |
| F1 | 9.5 | pen | 1289 | 0.9247 | 0.9425 | -2.92% | -35.81 | [-3.97, -1.69] | 1.000 | 1.0 |
| F1 | 9.5 | any | 477 | 0.9392 | 0.9474 | -1.90% | -8.67 | [-3.58, -0.20] | 0.988 | 1.0 |
| F1 | 9.5 | shot_sym | 1042 | 0.9232 | 0.9433 | -3.15% | -31.30 | [-4.46, -1.85] | 1.000 | 1.0 |
| F1 | 9.5 | pp_diff | 1242 | 0.9251 | 0.9424 | -2.86% | -33.86 | [-4.07, -1.57] | 1.000 | 1.0 |
| F2 | 8.5 | unvetoed | 723 | 0.8465 | 0.8705 | -3.86% | -24.58 | [-6.08, -1.55] | 1.000 | 1.0 |
| F2 | 8.5 | goalie | 340 | 0.8529 | 0.8724 | -3.34% | -10.01 | [-6.36, -0.06] | 0.978 | 1.0 |
| F2 | 8.5 | pace | 696 | 0.8477 | 0.8706 | -3.74% | -22.92 | [-6.07, -1.28] | 0.999 | 1.0 |
| F2 | 8.5 | pen | 708 | 0.8460 | 0.8707 | -3.93% | -24.51 | [-6.31, -1.78] | 1.000 | 1.0 |
| F2 | 8.5 | any | 322 | 0.8540 | 0.8731 | -3.29% | -9.35 | [-6.42, +0.23] | 0.967 | 1.0 |
| F2 | 8.5 | shot_sym | 558 | 0.8530 | 0.8714 | -3.21% | -15.81 | [-5.68, -0.93] | 0.997 | 1.0 |
| F2 | 8.5 | pp_diff | 640 | 0.8500 | 0.8706 | -3.47% | -19.58 | [-5.80, -1.02] | 0.998 | 1.0 |
| F2 | 9.5 | unvetoed | 1312 | 0.9291 | 0.9444 | -2.65% | -33.13 | [-3.63, -1.40] | 1.000 | 1.0 |
| F2 | 9.5 | goalie | 505 | 0.9327 | 0.9492 | -2.76% | -13.39 | [-4.45, -1.07] | 0.999 | 1.0 |
| F2 | 9.5 | pace | 1223 | 0.9313 | 0.9452 | -2.50% | -29.16 | [-3.58, -1.30] | 1.000 | 1.0 |
| F2 | 9.5 | pen | 1267 | 0.9282 | 0.9445 | -2.76% | -33.39 | [-3.94, -1.57] | 1.000 | 1.0 |
| F2 | 9.5 | any | 466 | 0.9335 | 0.9501 | -2.77% | -12.40 | [-4.46, -0.96] | 1.000 | 1.0 |
| F2 | 9.5 | shot_sym | 997 | 0.9358 | 0.9450 | -2.01% | -19.13 | [-3.23, -0.69] | 1.000 | 1.0 |
| F2 | 9.5 | pp_diff | 1150 | 0.9296 | 0.9442 | -2.58% | -28.36 | [-3.66, -1.39] | 1.000 | 1.0 |
| F2 | 10.5 | unvetoed | 1116 | 0.9489 | 0.9684 | -3.01% | -32.91 | [-3.93, -2.00] | 1.000 | 1.0 |
| F2 | 10.5 | goalie | 390 | 0.9590 | 0.9705 | -2.20% | -8.41 | [-3.60, -0.61] | 0.998 | 1.0 |
| F2 | 10.5 | pace | 1029 | 0.9475 | 0.9688 | -3.20% | -32.18 | [-4.20, -2.03] | 1.000 | 1.0 |
| F2 | 10.5 | pen | 1072 | 0.9478 | 0.9684 | -3.14% | -32.89 | [-4.19, -2.07] | 1.000 | 1.0 |
| F2 | 10.5 | any | 351 | 0.9544 | 0.9708 | -2.69% | -9.25 | [-4.35, -0.85] | 0.999 | 1.0 |
| F2 | 10.5 | shot_sym | 835 | 0.9509 | 0.9684 | -2.82% | -23.01 | [-3.95, -1.68] | 1.000 | 1.0 |
| F2 | 10.5 | pp_diff | 977 | 0.9478 | 0.9684 | -3.12% | -29.85 | [-4.18, -1.96] | 1.000 | 1.0 |

## F3 Dec-2026 Kalshi forward check (zero-refit)
- Dates: 20, legs: 162, hit rate: 0.9568, mean ask: 0.9131
- Fee-adjusted ROI: +3.64% (profit +5.45 on $150 staked; CI [+0.87, +7.07], p(ROI<=0)=0.004)
- F3 is positive in isolation, but the EDGE gate requires beating BOTH B1_market_close (F1/F2) and Kalshi mid; F1/F2 are negative, so F3 alone does not qualify.

## F3 loss causes (descriptive only; empty-net is not a candidate trigger)
- 7 of 162 F3 legs lost. Losses were genuine high-total games (totals: 10, 11, 11, 13, 12, 12, 10), i.e. the occasional blowout rather than a systematic vetoable pattern.
- Empty-net / goalie-pull state may be reported only as a descriptive cause of losses, never as a trigger.

## Feature discovery
- Prior-only candidates tested (train-fit top-quartile thresholds, BH/Holm across all cells): shot-diet symmetry (|home shot pace - away shot pace|) and special-teams differential (|home pens drawn - away pens drawn|).
- Neither survived BH/Holm correction with positive fee-adjusted ROI; reported as negative findings.

## Conclusion
- Unconditional hit rate is at or below the real ask for every rung; vetoes do not remove a disproportionate share of losses.
- No cell meets the EDGE gate (positive ROI, clustered CI lower > 0, BH q <= 0.05, n >= 50) versus both baselines.
- Verdict: **NO EDGE**. Not recommended for deployment.
