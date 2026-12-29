# FBQ-897: First home game after a >=4-game road trip (NBA/NHL) -> totals and starter props

**Verdict: NO EDGE** | DEPLOYABLE FIX: False | Confidence: moderate that no large executable OOS edge exists; low power for <1pp effects; EDGE gate not met

## Strongest counterargument first
Homecoming spots are rare (NBA 306 team-games and NHL ~367 games in 2023-26; only ~14 F3 test homecoming games), so clustered CIs are wide and a modest effect could be missed; any small coefficient is likely already priced.

## What was tested
- Homecoming = first home game after >=4 consecutive away games. Hypothesis: lower first-half/total scoring and starter prop output vs market close.
- Historical: NBA/NHL 2023-24..2025-26, strict expanding season walk-forward (train seasons < test season), Nov 28-29 excluded.
- Dec-2026 F3: quote_time_log snapshot closest to 30 min pre-tip (5-240 min), both sides, real Kalshi asks, spread<=0.05, taker fee ceil(0.07*p*(1-p)*100)/100, DNP excluded. Train Dec 3-10, test Dec 11-26, zero game overlap. Results.jsonl props extend to Dec 27, but box scores end Dec 26, so Dec 27-28 are excluded to keep DNP exclusion and box-based starter proxies.
- Small F3 ROI cells skipped (n_bets<10, not an EDGE candidate): 2 cells: F3 props_NHL: HC starter_props bet NO band (0.35, 0.65) n=2 roi=60.5%; F3 props_NHL: HC starter_props bet YES band (0.35, 0.65) n=2 roi=-100.0%
- F3 coverage audit: 20 settled ET dates, 32246 settled tickers / 64492 ticker-side legs; 15+ dates & 23k+ legs gate = True (full quote_time_log+results, all sports).
- Study test window has only 11 totals ET dates and 11 starter-prop ET dates (<15; quote_time_log gaps Dec 14/15/19/20).

## Gate status
- EDGE pass: False | DEPLOYABLE FIX pass: False
- Min 50 bets by any F3 ROI cell: True | Min 15 ET dates by any F3 ROI cell: False
- Multiplicity: 97 cells; BH q<=0.05: 0; Holm<=0.05: 0.

## Historical walk-forward highlights
| Descriptive cell | n | n_hc | Diff hc-non | 95% CI game | 95% CI date | p_used | q_BH |
|---|---:|---:|---:|---|---|---:|---:|
| NBA totals: homecoming residual (actual - close line) | 3648 | 299 | -1.313 | [-3.121, 0.584] | [-3.142, 0.473] | 0.157 | 0.846 |
| NBA totals: homecoming over rate diff | 3648 | 299 | -0.049 | [-0.109, 0.011] | [-0.106, 0.004] | 0.108 | 0.769 |
| NBA 1H: homecoming residual (1H - 0.5*total) | 3648 | 299 | 1.041 | [-0.913, 2.922] | [-0.906, 2.906] | 0.308 | 1.000 |
| NHL totals: homecoming residual (actual - close total) | 3879 | 354 | -0.058 | [-0.300, 0.178] | [-0.303, 0.179] | 0.650 | 1.000 |
| NHL totals: homecoming over-rate diff | 3879 | 354 | 0.023 | [-0.029, 0.077] | [-0.031, 0.075] | 0.421 | 1.000 |
| NBA starter props: homecoming over-rate diff | 44553 | 1726 | 0.009 | [-0.018, 0.036] | [-0.018, 0.037] | 0.540 | 1.000 |
| NHL starter props: homecoming over-rate diff | 8009 | 277 | -0.033 | [-0.132, 0.058] | [-0.131, 0.058] | 0.508 | 1.000 |

| Historical model vs real-vig close (B1_market_close) | n | Brier model | Brier B1 | ΔBrier | ΔLogLoss | p_used | q_BH |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA totals WF model (homecoming) | 2432 | 0.24975 | 0.25000 | -0.0002 | -0.0005 | 0.377 | 1.000 |
| NBA 1H WF model (homecoming, vs train base rate at 0.5*total) | 2432 | 0.25263 | 0.25242 | 0.0002 | 0.0004 | 0.441 | 1.000 |
| NBA starter props WF model (homecoming) | 29748 | 0.24562 | 0.24568 | -0.0001 | -0.0001 | 0.711 | 1.000 |
| NHL starter props WF model (homecoming) | 4879 | 0.24277 | 0.24321 | -0.0004 | -0.0009 | 0.487 | 1.000 |

## Feature discovery (>=2 new candidate variables WF-tested)
Candidates: `homecoming_trip_len`, `homecoming_rest1`, `homecoming_long6`, `homecoming_east`, `homecoming_opp_b2b`, `homecoming_x_wear` (home workload during road trip minus prior baseline: NBA starter minutes and NHL top-6 TOI from box/PBP).

| Candidate cell | n | ΔBrier | ΔLogLoss | p_used | q_BH |
|---|---:|---:|---:|---:|---:|
| NBA totals WF candidate: homecoming_trip_len | 2432 | -0.0002 | -0.0005 | 0.386 | 1.000 |
| NBA totals WF candidate: homecoming_rest1 | 2432 | -0.0001 | -0.0001 | 0.695 | 1.000 |
| NBA totals WF candidate: homecoming_long6 | 2432 | -0.0000 | -0.0000 | 0.910 | 1.000 |
| NBA totals WF candidate: homecoming_east | 2432 | -0.0001 | -0.0002 | 0.737 | 1.000 |
| NBA totals WF candidate: homecoming_opp_b2b | 2432 | 0.0001 | 0.0002 | 0.664 | 1.000 |
| NBA totals WF candidate: homecoming_x_wear | 2432 | -0.0001 | -0.0003 | 0.625 | 1.000 |
| NBA starter props WF candidate: homecoming_trip_len | 29748 | -0.0001 | -0.0001 | 0.725 | 1.000 |
| NBA starter props WF candidate: homecoming_rest1 | 29748 | -0.0001 | -0.0001 | 0.725 | 1.000 |
| NBA starter props WF candidate: homecoming_long6 | 29748 | -0.0001 | -0.0001 | 0.731 | 1.000 |
| NBA starter props WF candidate: homecoming_east | 29748 | -0.0000 | -0.0001 | 0.895 | 1.000 |
| NBA starter props WF candidate: homecoming_opp_b2b | 29748 | -0.0000 | -0.0001 | 0.869 | 1.000 |
| NBA starter props WF candidate: homecoming_x_wear | 29748 | -0.0000 | -0.0001 | 0.822 | 1.000 |
| NHL starter props WF candidate: homecoming_trip_len | 4879 | -0.0005 | -0.0010 | 0.465 | 1.000 |
| NHL starter props WF candidate: homecoming_rest1 | 4879 | -0.0006 | -0.0013 | 0.220 | 0.887 |
| NHL starter props WF candidate: homecoming_long6 | 4879 | -0.0006 | -0.0013 | 0.238 | 0.887 |
| NHL starter props WF candidate: homecoming_east | 4879 | -0.0002 | -0.0003 | 0.780 | 1.000 |
| NHL starter props WF candidate: homecoming_opp_b2b | 4879 | -0.0006 | -0.0012 | 0.247 | 0.887 |
| NHL starter props WF candidate: homecoming_x_wear | 4879 | -0.0009 | -0.0019 | 0.145 | 0.846 |
| F3 totals_all candidate: homecoming_trip_len | 3027 | 0.0010 | 0.0031 | 0.532 | 1.000 |
| F3 totals_all candidate: homecoming_long6 | 3027 | 0.0009 | 0.0030 | 0.560 | 1.000 |
| F3 totals_all candidate: homecoming_opp_b2b | 3027 | 0.0041 | 0.0151 | 0.213 | 0.887 |
| F3 totals_all candidate: homecoming_x_wear | 3027 | 0.0004 | 0.0015 | 0.857 | 1.000 |
| F3 totals_NBA candidate: homecoming_trip_len | 2433 | 0.0020 | 0.0056 | 0.412 | 1.000 |
| F3 totals_NBA candidate: homecoming_long6 | 2433 | 0.0005 | 0.0019 | 0.753 | 1.000 |
| F3 totals_NBA candidate: homecoming_opp_b2b | 2433 | 0.0005 | 0.0019 | 0.753 | 1.000 |
| F3 totals_NBA candidate: homecoming_x_wear | 2433 | 0.0002 | 0.0003 | 0.982 | 1.000 |
| F3 totals_NHL candidate: homecoming_trip_len | 594 | 0.0064 | 0.0185 | 0.059 | 0.769 |
| F3 totals_NHL candidate: homecoming_long6 | 594 | 0.0025 | 0.0070 | 0.266 | 0.921 |
| F3 totals_NHL candidate: homecoming_opp_b2b | 594 | 0.0018 | 0.0053 | 0.313 | 1.000 |
| F3 totals_NHL candidate: homecoming_x_wear | 594 | 0.0104 | 0.0471 | 0.349 | 1.000 |
| F3 props_all candidate: homecoming_trip_len | 8274 | 0.0006 | 0.0017 | 0.023 | 0.769 |
| F3 props_all candidate: homecoming_long6 | 8274 | 0.0005 | 0.0015 | 0.041 | 0.769 |
| F3 props_all candidate: homecoming_opp_b2b | 8274 | 0.0018 | 0.0069 | 0.024 | 0.769 |
| F3 props_all candidate: homecoming_x_wear | 8274 | 0.0005 | 0.0014 | 0.081 | 0.769 |
| F3 props_NBA candidate: homecoming_trip_len | 7436 | 0.0005 | 0.0015 | 0.054 | 0.769 |
| F3 props_NBA candidate: homecoming_long6 | 7436 | 0.0004 | 0.0011 | 0.111 | 0.769 |
| F3 props_NBA candidate: homecoming_opp_b2b | 7436 | 0.0004 | 0.0011 | 0.111 | 0.769 |
| F3 props_NBA candidate: homecoming_x_wear | 7436 | 0.0003 | 0.0009 | 0.240 | 0.887 |
| F3 props_NHL candidate: homecoming_trip_len | 838 | 0.0014 | 0.0048 | 0.184 | 0.855 |
| F3 props_NHL candidate: homecoming_long6 | 838 | 0.0013 | 0.0046 | 0.156 | 0.846 |
| F3 props_NHL candidate: homecoming_opp_b2b | 838 | 0.0014 | 0.0050 | 0.146 | 0.846 |
| F3 props_NHL candidate: homecoming_x_wear | 838 | 0.0068 | 0.0167 | 0.185 | 0.855 |

## Dec-2026 F3 results
| Calibration vs Kalshi mid | n | Brier model | Brier mid | ΔBrier | ΔLogLoss | p_used | q_BH |
|---|---:|---:|---:|---:|---:|---:|---:|
| F3 totals_all: homecoming model vs Kalshi mid | 3027 | 0.15146 | 0.15046 | 0.0010 | 0.0031 | 0.542 | 1.000 |
| F3 totals_NBA: homecoming model vs Kalshi mid | 2433 | 0.15594 | 0.15389 | 0.0021 | 0.0056 | 0.450 | 1.000 |
| F3 totals_NHL: homecoming model vs Kalshi mid | 594 | 0.14211 | 0.13642 | 0.0057 | 0.0164 | 0.081 | 0.769 |
| F3 props_all: homecoming model vs Kalshi mid | 8274 | 0.13300 | 0.13245 | 0.0005 | 0.0016 | 0.027 | 0.769 |
| F3 props_NBA: homecoming model vs Kalshi mid | 7436 | 0.13371 | 0.13325 | 0.0005 | 0.0013 | 0.074 | 0.769 |
| F3 props_NHL: homecoming model vs Kalshi mid | 838 | 0.12665 | 0.12536 | 0.0013 | 0.0046 | 0.181 | 0.855 |

### Fee-adjusted ROI cells at real Kalshi asks (primary band 0.20-0.80 unless labeled; spread<=0.05)
| Cell | n bets | dates | ROI | CI game | CI date | p_used | q_BH | placebo ROI | p_placebo |
|---|---:|---:|---:|---|---|---:|---:|---:|---:|
| F3 totals_all: HC total bet NO | 120 | 6 | -7.88% | [-48.94%, 42.47%] | [-44.94%, 17.77%] | 0.684 | 1.000 | -6.21% | 0.558 |
| F3 totals_all: HC total bet YES | 122 | 6 | -6.92% | [-57.15%, 46.43%] | [-45.14%, 43.52%] | 0.615 | 1.000 | -7.36% | 0.516 |
| F3 totals_all: model rule (p-ask>=0.02) total YES | 1375 | 11 | -6.89% | [-22.96%, 9.70%] | [-20.79%, 3.38%] | 0.892 | 1.000 | -6.96% | 0.475 |
| F3 totals_all: HC total bet NO band (0.35, 0.65) | 55 | 6 | -7.53% | [-49.65%, 41.02%] | [-50.42%, 31.98%] | 0.626 | 1.000 | -3.63% | 0.588 |
| F3 totals_all: HC total bet YES band (0.35, 0.65) | 57 | 6 | -19.33% | [-64.92%, 26.84%] | [-60.09%, 22.79%] | 0.843 | 1.000 | -4.18% | 0.878 |
| F3 totals_all: model rule (p-ask>=0.02) total YES | 650 | 11 | -4.22% | [-20.59%, 13.43%] | [-17.31%, 5.34%] | 0.773 | 1.000 | -4.22% | 0.490 |
| F3 totals_NBA: HC total bet NO | 89 | 3 | -20.71% | [-72.80%, 46.66%] | [-100.00%, -5.03%] | 1.000 | 1.000 | -7.84% | 0.871 |
| F3 totals_NBA: model rule (p-ask>=0.02) total NO | 89 | 3 | -20.71% | [-72.80%, 46.66%] | [-100.00%, -5.03%] | 1.000 | 1.000 | -7.84% | 0.871 |
| F3 totals_NBA: HC total bet YES | 90 | 3 | 4.04% | [-59.86%, 70.17%] | [-42.32%, 133.08%] | 0.455 | 1.000 | -8.72% | 0.125 |
| F3 totals_NBA: model rule (p-ask>=0.02) total YES | 1150 | 11 | -5.57% | [-23.65%, 14.52%] | [-21.13%, 5.58%] | 0.804 | 1.000 | -5.52% | 0.505 |
| F3 totals_NBA: HC total bet NO band (0.35, 0.65) | 41 | 3 | -23.66% | [-76.04%, 39.32%] | [-100.00%, 3.38%] | 0.964 | 1.000 | -2.76% | 0.907 |
| F3 totals_NBA: model rule (p-ask>=0.02) total NO | 41 | 3 | -23.66% | [-76.04%, 39.32%] | [-100.00%, 3.38%] | 0.964 | 1.000 | -2.76% | 0.907 |
| F3 totals_NBA: HC total bet YES band (0.35, 0.65) | 41 | 3 | -4.73% | [-64.75%, 60.35%] | [-53.13%, 94.74%] | 0.644 | 1.000 | -7.60% | 0.445 |
| F3 totals_NBA: model rule (p-ask>=0.02) total YES | 534 | 11 | -4.74% | [-24.02%, 16.43%] | [-20.89%, 7.21%] | 0.757 | 1.000 | -4.74% | 0.501 |
| F3 totals_NHL: HC total bet NO | 31 | 5 | 28.95% | [-16.97%, 74.38%] | [-5.46%, 57.28%] | 0.103 | 0.769 | -9.55% | 0.010 |
| F3 totals_NHL: HC total bet YES | 32 | 5 | -37.74% | [-83.07%, 26.74%] | [-70.67%, -14.84%] | 1.000 | 1.000 | -17.94% | 0.906 |
| F3 totals_NHL: model rule (p-ask>=0.02) total YES | 259 | 9 | -17.30% | [-36.92%, 3.09%] | [-25.92%, -9.18%] | 1.000 | 1.000 | -14.41% | 0.676 |
| F3 totals_NHL: HC total bet NO band (0.35, 0.65) | 14 | 5 | 39.70% | [-21.62%, 90.40%] | [-1.02%, 71.89%] | 0.086 | 0.769 | -5.15% | 0.051 |
| F3 totals_NHL: HC total bet YES band (0.35, 0.65) | 16 | 5 | -56.75% | [-89.58%, -13.01%] | [-85.38%, -39.22%] | 1.000 | 1.000 | -10.65% | 0.997 |
| F3 totals_NHL: model rule (p-ask>=0.02) total YES | 132 | 9 | -8.51% | [-28.92%, 12.21%] | [-20.04%, 3.41%] | 0.925 | 1.000 | -2.92% | 0.777 |
| F3 props_all: HC starter_props bet NO | 138 | 6 | -2.99% | [-26.04%, 23.12%] | [-30.63%, 11.11%] | 0.644 | 1.000 | -3.59% | 0.447 |
| F3 props_all: HC starter_props bet YES | 138 | 6 | -18.68% | [-45.74%, 9.88%] | [-37.73%, 19.99%] | 0.897 | 1.000 | -12.77% | 0.700 |
| F3 props_all: model rule (p-ask>=0.02) starter_props YES | 922 | 11 | -12.48% | [-20.78%, -4.37%] | [-22.46%, 0.09%] | 0.998 | 1.000 | -13.16% | 0.419 |
| F3 props_all: HC starter_props bet NO band (0.35, 0.65) | 15 | 4 | -31.91% | [-65.75%, 36.55%] | [-65.71%, 32.02%] | 0.796 | 1.000 | 9.24% | 0.967 |
| F3 props_all: HC starter_props bet YES band (0.35, 0.65) | 17 | 4 | 16.22% | [-65.03%, 63.91%] | [-64.29%, 72.58%] | 0.406 | 1.000 | -16.82% | 0.093 |
| F3 props_all: model rule (p-ask>=0.02) starter_props YES | 240 | 11 | -17.49% | [-32.02%, -3.23%] | [-33.15%, 1.74%] | 0.993 | 1.000 | -14.02% | 0.665 |
| F3 props_NBA: HC starter_props bet NO | 106 | 3 | 1.17% | [-26.94%, 38.62%] | [-39.63%, 14.48%] | 0.475 | 1.000 | -3.99% | 0.309 |
| F3 props_NBA: model rule (p-ask>=0.02) starter_props NO | 96 | 3 | 4.77% | [-24.32%, 39.69%] | [-39.78%, 20.49%] | 0.374 | 1.000 | -3.31% | 0.220 |
| F3 props_NBA: HC starter_props bet YES | 103 | 3 | -24.05% | [-58.52%, 7.12%] | [-42.08%, 41.19%] | 0.928 | 1.000 | -11.83% | 0.848 |
| F3 props_NBA: model rule (p-ask>=0.02) starter_props YES | 687 | 11 | -12.64% | [-22.14%, -3.35%] | [-23.96%, 1.06%] | 0.994 | 1.000 | -14.47% | 0.374 |
| F3 props_NBA: HC starter_props bet NO band (0.35, 0.65) | 13 | 3 | -46.13% | [-72.82%, 14.09%] | [-76.96%, 13.03%] | 0.964 | 1.000 | 12.75% | 0.993 |
| F3 props_NBA: model rule (p-ask>=0.02) starter_props NO | 13 | 3 | -46.13% | [-72.82%, 14.09%] | [-76.96%, 13.03%] | 0.964 | 1.000 | 12.75% | 0.993 |
| F3 props_NBA: HC starter_props bet YES band (0.35, 0.65) | 15 | 3 | 31.72% | [-54.55%, 73.72%] | [-50.00%, 81.61%] | 0.243 | 0.887 | -21.19% | 0.032 |
| F3 props_NBA: model rule (p-ask>=0.02) starter_props YES | 182 | 11 | -18.07% | [-32.59%, -2.24%] | [-37.80%, 1.61%] | 0.992 | 1.000 | -15.09% | 0.648 |
| F3 props_NHL: HC starter_props bet NO | 32 | 4 | -16.74% | [-41.88%, 5.38%] | [-33.79%, 12.33%] | 0.919 | 1.000 | 3.82% | 0.993 |
| F3 props_NHL: HC starter_props bet YES | 35 | 4 | -2.90% | [-48.59%, 46.67%] | [-63.24%, 24.75%] | 0.594 | 1.000 | -12.94% | 0.340 |
| F3 props_NHL: model rule (p-ask>=0.02) starter_props YES | 177 | 7 | -2.05% | [-22.92%, 19.45%] | [-21.65%, 17.77%] | 0.606 | 1.000 | -7.24% | 0.295 |
| F3 props_NHL: model rule (p-ask>=0.02) starter_props YES | 35 | 7 | -32.20% | [-68.84%, 9.03%] | [-78.81%, 9.07%] | 0.936 | 1.000 | -15.37% | 0.800 |

## Why it missed / decision
- Historical WF: effects are small and cluster CIs include 0; no model beats real-vig close B1 or Kalshi mid after BH/Holm. NHL starter props 2023-24 under-rate did not replicate OOS.
- F3 Dec-2026: real-ask ROI cells are negative/tiny; none meets n>=50 over >=15 ET dates, CI lower bound >0, BH q<=0.05 and Holm; placebo not beaten.
- EDGE gate fails; no calibration/process win survives multiplicity, so no DEPLOYABLE FIX.

## Next branches
1. Recover the missing Dec-14/15/19/20 quote_time_log snapshots and rerun the fixed Dec-11..latest split with >=15 quote_time_log ET dates; current test window has 11 quote dates.
2. Prospective shadow logging of homecoming totals/starter props over 2-3 seasons with real asks, and a PBP shot-diet/rotation-wear feature (paint-touch and 3P-rate dip plus starter-minute load) to test whether the 2023-24 NHL starter under-rate is real.

## Evaluation gates / hygiene
- frozen_evaluator + blind_recompute: ran=True frozen_rc=0 blind_rc=0; metrics={"n": 662, "hit_rate": 0.48942598187311176, "brier": 0.1397189051982949, "log_loss": 0.4422550583457853, "brier_model": 0.1397189051982949, "brier_market": 0.13972145015105739, "brier_skill_vs_market": 1.82144742967294e-05, "ece_10bin": 0.07181421740409817, "roi_pre_fee": -0.01585565882996173, "roi_post_fee": -0.04427598005958527, "p_value_roi_post_fee_le0": 1.0}
- Work dir and transient files deleted; no _preds.csv unless EDGE/DEPLOYABLE FIX. No bets/RFQ/trading APIs/DB writes/maker-ROI claim/secrets; no git commit/push.
