# SLQ-065 — FBQ-568 Strict-15 Discrete-Count Models: Kalshi Cross-Rung Vertical Middle Corridors & Dabble Fixed-Multiplier Low-Count Stacks

Generated: 2026-12-25T21:51:48Z | Seed: 65065 | B=2000 | block=5 days

## Verdict & Strongest Counterargument (tested head-on)
- **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False); confidence: **high**.
- Counterargument: Strongest counterargument CONFIRMED: on 0 of 13,184 settled F3 cross-rung pairs does ask(YES k+)+ask(NO (k+1)+)+exact fees < 1.00 (min corridor cost=1.03); BH-positive post-fee ROI hits=0, Holm-positive=0; XRES-033 noise-floor + BH + Holm passes=0.
- Head-on numbers: `100.0%` of pairs have `ask(YES k+)+ask(NO (k+1)+)+fees - 1 >= P_mkt(X in middle)` (min excess=0.030, median=0.050), `100.0%` have cost-1 >= FBQ-568 strict-15 P_model middle; model-positive corridors=0, max model edge=-1.343pp; corr(P_mkt, P_model)=0.9964. Realized mean corridor ROI=-3.15% (-4.54% at +1c slippage per leg).
- FBQ-568 strict B1-beating cells inherited: 15 across 12 distinct variants (HURDLE_BCE_FULL, HURDLE_BCE_MKT, HURDLE_KELLY_FULL, HURDLE_KELLY_MKT, NB2_BCE_FULL, NB2_BCE_MKT, NB2_KELLY_FULL, NB2_KELLY_MKT, ZIP_BCE_FULL, ZIP_BCE_MKT, ZIP_KELLY_FULL, ZIP_KELLY_MKT); strict chronological OOS, zero Nov 28-29 scoring, zero refit on F3.

## Coverage / Guardrails
- Full F3 coverage gate=True: 2,984,314 quote_time_log rows, 65,572 unique tickers, 24 ET slate dates; results.jsonl settled=30,437 / 30,802 rows / 23 ET dates.
- F3 real-ask panel: 18,957 sides, 18 ET dates (2026-12-03..2026-12-23), 207 games; zero `translated_main_fair`, zero synthetic asks, exact ceil taker fees, DNP excluded.
- F3 ladder panel: 15,715 YES-side rungs, 18 ET dates, T-60..T-15 min matched quotes, spread<=0.05, exact integer counts resolved=14,011 ({'nba_box': 9781, 'nhl_box': 4231, 'box_missing': 1621, 'dnp': 82}), results.jsonl mismatches dropped=1.
- Corridor pairs: 13,184 (step1=6601, step2=6583), 17 ET dates, 200 games; raw no-arb violations=0; min/mean corridor cost=1.03/1.3278.

## 1. Ladder Audit & Vertical Middle Corridors (exact 2-leg ceil fees)
| step | scope | sel | n | dates | mid_hit | P_mkt | P_model | cost | model_edge_pp | ROI | CI_date | ROI@1c-slip |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| 2 | KXNHLPTS | ALL | 684 | 14 | 0.531 | 0.511 | 0.501 | 1.5579 | -5.66 | -1.75% | [-3.48%, +0.81%] | -3.01% |
| 2 | KXNBA3PT | ALL | 3065 | 16 | 0.386 | 0.372 | 0.374 | 1.4227 | -4.85 | -2.58% | [-3.61%, -1.58%] | -3.93% |
| 2 | ALL | ALL | 6583 | 17 | 0.350 | 0.339 | 0.339 | 1.3891 | -4.97 | -2.81% | [-3.55%, -2.12%] | -4.22% |
| 1 | KXNHLPTS | ALL | 2418 | 14 | 0.284 | 0.274 | 0.268 | 1.3236 | -5.60 | -3.01% | [-4.15%, -1.73%] | -4.51% |
| 1 | ALL | ALL | 6601 | 17 | 0.224 | 0.216 | 0.215 | 1.2666 | -5.19 | -3.35% | [-3.93%, -2.71%] | -4.86% |
| 2 | KXNBAAST | ALL | 2834 | 16 | 0.268 | 0.262 | 0.263 | 1.3121 | -4.94 | -3.37% | [-3.93%, -2.86%] | -4.82% |
| 1 | KXNBA3PT | ALL | 4183 | 16 | 0.190 | 0.183 | 0.184 | 1.2336 | -4.96 | -3.55% | [-4.17%, -2.91%] | -5.07% |

## 2. Vehicle Comparison (F3 real Kalshi asks / real Dabble payout tables)
| vehicle | n | dates | ROI | CI_date | CI_gid | hit_rate |
|---|---:|---:|---:|---|---|---:|
| CORRIDOR_S2_ALL | 6583 | 17 | -2.81% | [-3.54%, -2.09%] | [-3.48%, -2.04%] | 0.350 |
| DABBLE_HEDGE8_SHADE0 | 15 | 15 | -3.33% | [-80.00%, +93.42%] | [-80.00%, +96.67%] | 5.267 |
| CORRIDOR_S1_ALL | 6601 | 17 | -3.35% | [-3.95%, -2.73%] | [-4.01%, -2.73%] | 0.224 |
| KALSHI_SINGLES_ALLPOS | 6619 | 18 | -3.76% | [-5.01%, -2.49%] | [-6.13%, -1.45%] | 0.675 |
| DABBLE_HEDGE8_SHADE2 | 15 | 15 | -5.27% | [-80.40%, +82.93%] | [-80.40%, +89.47%] | 5.267 |
| DABBLE_HEDGE8_SHADE5 | 15 | 15 | -8.17% | [-81.00%, +77.33%] | [-81.00%, +83.67%] | 5.267 |
| KALSHI_SINGLES_TOP1 | 18 | 18 | -28.12% | [-63.61%, +6.77%] | [-63.64%, +8.40%] | 0.444 |
| DABBLE_HEDGE12_SHADE0 | 14 | 14 | -39.29% | [-100.00%, +75.00%] | [-100.00%, +67.86%] | 7.643 |
| DABBLE_HEDGE12_SHADE2 | 14 | 14 | -40.50% | [-100.00%, +64.50%] | [-100.00%, +71.50%] | 7.643 |
| DABBLE_HEDGE12_SHADE5 | 14 | 14 | -42.32% | [-100.00%, +59.46%] | [-100.00%, +66.25%] | 7.643 |
| DABBLE_HEDGE6_SHADE0 | 18 | 18 | -51.11% | [-74.47%, -24.44%] | [-76.11%, -23.89%] | 3.778 |
| DABBLE_HEDGE6_SHADE2 | 18 | 18 | -52.09% | [-76.59%, -25.41%] | [-76.59%, -23.78%] | 3.778 |
| DABBLE_HEDGE6_SHADE5 | 18 | 18 | -53.56% | [-77.31%, -26.11%] | [-77.31%, -26.11%] | 3.778 |
| DABBLE_HEDGE16_SHADE0 | 12 | 12 | -54.17% | [-75.00%, -33.33%] | [-75.00%, -33.33%] | 9.917 |
| DABBLE_HEDGE16_SHADE2 | 12 | 12 | -55.08% | [-75.50%, -34.67%] | [-75.50%, -34.67%] | 9.917 |
| DABBLE_HEDGE16_SHADE5 | 12 | 12 | -56.46% | [-76.25%, -36.67%] | [-76.25%, -36.67%] | 9.917 |
| KALSHI_H29_RFQ_K2 | 18 | 18 | -61.42% | [-100.00%, -20.94%] | [-100.00%, -21.88%] | 0.778 |
| KALSHI_H29_RFQ_K3 | 18 | 18 | -61.46% | [-100.00%, -4.66%] | [-100.00%, -6.01%] | 1.500 |
| DABBLE_ALL_IN12_SHADE0 | 14 | 14 | -100.00% | [-100.00%, -100.00%] | [-100.00%, -100.00%] | 7.643 |
| DABBLE_ALL_IN12_SHADE2 | 14 | 14 | -100.00% | [-100.00%, -100.00%] | [-100.00%, -100.00%] | 7.643 |
| DABBLE_ALL_IN12_SHADE5 | 14 | 14 | -100.00% | [-100.00%, -100.00%] | [-100.00%, -100.00%] | 7.643 |
| DABBLE_ALL_IN6_SHADE0 | 18 | 18 | -100.00% | [-100.00%, -100.00%] | [-100.00%, -100.00%] | 3.778 |
| DABBLE_ALL_IN6_SHADE2 | 18 | 18 | -100.00% | [-100.00%, -100.00%] | [-100.00%, -100.00%] | 3.778 |
| DABBLE_ALL_IN6_SHADE5 | 18 | 18 | -100.00% | [-100.00%, -100.00%] | [-100.00%, -100.00%] | 3.778 |
| DABBLE_ALL_IN8_SHADE0 | 15 | 15 | -100.00% | [-100.00%, -100.00%] | [-100.00%, -100.00%] | 5.267 |
| DABBLE_ALL_IN8_SHADE2 | 15 | 15 | -100.00% | [-100.00%, -100.00%] | [-100.00%, -100.00%] | 5.267 |
| DABBLE_ALL_IN8_SHADE5 | 15 | 15 | -100.00% | [-100.00%, -100.00%] | [-100.00%, -100.00%] | 5.267 |

## 3. Historical F1/F2 OOS Dabble Stacks (real-vig close, shading stress test)
| fold | legs | shade | slips | dates | ROI | CI_date | E[EV rho=0] | E[EV rho=.15] | mean_edge |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| F1 | 16 | 0% | 18 | 18 | +1475.00% | [-58.33%, +4344.72%] | +314.65% | +9130.16% | +1.07% |
| F1 | 16 | 2% | 18 | 18 | +1443.50% | [-56.44%, +4239.29%] | +306.36% | +8945.56% | +1.07% |
| F1 | 16 | 5% | 18 | 18 | +1396.25% | [-55.14%, +4096.16%] | +293.92% | +8668.65% | +1.07% |
| F2 | 6 | 0% | 129 | 129 | +201.47% | [+75.76%, +332.17%] | +63.23% | +174.61% | +2.02% |
| F2 | 6 | 2% | 129 | 129 | +195.44% | [+80.34%, +327.89%] | +59.96% | +169.11% | +2.02% |
| F2 | 6 | 5% | 129 | 129 | +186.40% | [+75.92%, +312.72%] | +55.06% | +160.88% | +2.02% |
| F1 | 12 | 0% | 27 | 27 | +138.89% | [-64.81%, +462.96%] | +64.26% | +667.62% | +1.14% |
| F1 | 12 | 2% | 27 | 27 | +134.11% | [-69.15%, +451.79%] | +60.97% | +652.27% | +1.14% |
| F1 | 12 | 5% | 27 | 27 | +126.94% | [-70.09%, +461.20%] | +56.04% | +629.24% | +1.14% |
| F1 | 8 | 0% | 83 | 83 | +84.34% | [-48.80%, +257.23%] | +45.78% | +231.31% | +1.19% |
| F1 | 8 | 2% | 83 | 83 | +80.65% | [-50.41%, +260.16%] | +42.87% | +224.68% | +1.19% |
| F1 | 8 | 5% | 83 | 83 | +75.12% | [-51.37%, +246.81%] | +38.50% | +214.74% | +1.19% |
| F2 | 16 | 0% | 18 | 18 | +61.11% | [-38.96%, +194.44%] | +81.11% | +5607.59% | +1.71% |
| F2 | 16 | 2% | 18 | 18 | +57.89% | [-40.11%, +183.11%] | +77.49% | +5493.44% | +1.71% |
| F2 | 16 | 5% | 18 | 18 | +53.06% | [-44.58%, +174.44%] | +72.05% | +5322.21% | +1.71% |
| F2 | 8 | 0% | 84 | 84 | +51.79% | [-28.57%, +181.56%] | +57.42% | +245.13% | +1.99% |
| F2 | 8 | 2% | 84 | 84 | +48.75% | [-31.76%, +189.35%] | +54.27% | +238.22% | +1.99% |
| F2 | 8 | 5% | 84 | 84 | +44.20% | [-33.27%, +170.86%] | +49.55% | +227.87% | +1.99% |
| F1 | 6 | 0% | 132 | 132 | -0.76% | [-56.82%, +71.82%] | +39.11% | +148.41% | +1.21% |
| F1 | 6 | 2% | 132 | 132 | -2.74% | [-57.39%, +66.16%] | +36.32% | +143.44% | +1.21% |

Historical F1/F2 positive nominal All-In / Hedge-16 ROI cells are NOT deployable: they are priced off devigged real-vig closing probabilities (no real Dabble ask/shading quote), are driven by rare 40x/1500x/10000x full-hit jackpots far above model-implied tail probabilities, swing wildly with tail-correlation assumptions (rho=0 vs rho=0.15 column), and yield zero Holm-significant arms (min Holm p=0.137931). On F3 with real Kalshi asks and real Dabble payout tables, every Dabble Hedge/All-In arm is negative.

## 4. Discrete $1 Bankroll Compounding (10% of wealth, $1 increments)
| vehicle | B0=10 | B0=50 | B0=250 | boot median mult (B0=10) | P(final>=1) |
|---|---:|---:|---:|---:|---:|
| CORRIDOR_S2_ALL | 0.958x | 0.966x | 0.960x | 0.958x | 0.000 |
| DABBLE_HEDGE8_SHADE0 | 0.950x | 0.820x | 0.788x | 0.900x | 0.441 |
| CORRIDOR_S1_ALL | 0.942x | 0.953x | 0.944x | 0.942x | 0.000 |
| DABBLE_HEDGE8_SHADE2 | 0.921x | 0.825x | 0.770x | 0.874x | 0.422 |
| KALSHI_SINGLES_ALLPOS | 0.917x | 0.933x | 0.922x | 0.917x | 0.000 |
| DABBLE_HEDGE8_SHADE5 | 0.877x | 0.803x | 0.754x | 0.835x | 0.406 |
| KALSHI_SINGLES_TOP1 | 0.450x | 0.564x | 0.548x | 0.450x | 0.043 |
| DABBLE_HEDGE12_SHADE0 | 0.450x | 0.500x | 0.476x | 0.450x | 0.211 |
| DABBLE_HEDGE12_SHADE2 | 0.433x | 0.506x | 0.469x | 0.433x | 0.166 |
| DABBLE_HEDGE12_SHADE5 | 0.407x | 0.506x | 0.463x | 0.407x | 0.166 |
| DABBLE_HEDGE16_SHADE0 | 0.350x | 0.550x | 0.514x | 0.350x | 0.000 |
| DABBLE_HEDGE16_SHADE2 | 0.339x | 0.543x | 0.510x | 0.339x | 0.000 |
| DABBLE_HEDGE16_SHADE5 | 0.323x | 0.532x | 0.498x | 0.323x | 0.000 |
| DABBLE_HEDGE6_SHADE0 | 0.080x | 0.436x | 0.388x | 0.080x | 0.000 |
| KALSHI_H29_RFQ_K2 | 0.075x | 0.345x | 0.295x | 0.000x | 0.000 |
| DABBLE_HEDGE6_SHADE2 | 0.062x | 0.426x | 0.381x | 0.062x | 0.000 |
| DABBLE_HEDGE6_SHADE5 | 0.036x | 0.432x | 0.370x | 0.043x | 0.000 |
| DABBLE_ALL_IN12_SHADE0 | 0.000x | 0.300x | 0.240x | 0.000x | 0.000 |
| DABBLE_ALL_IN12_SHADE2 | 0.000x | 0.300x | 0.240x | 0.000x | 0.000 |
| DABBLE_ALL_IN12_SHADE5 | 0.000x | 0.300x | 0.240x | 0.000x | 0.000 |
| DABBLE_ALL_IN6_SHADE0 | 0.000x | 0.220x | 0.164x | 0.000x | 0.000 |
| DABBLE_ALL_IN6_SHADE2 | 0.000x | 0.220x | 0.164x | 0.000x | 0.000 |
| DABBLE_ALL_IN6_SHADE5 | 0.000x | 0.220x | 0.164x | 0.000x | 0.000 |
| DABBLE_ALL_IN8_SHADE0 | 0.000x | 0.280x | 0.216x | 0.000x | 0.000 |
| DABBLE_ALL_IN8_SHADE2 | 0.000x | 0.280x | 0.216x | 0.000x | 0.000 |

## 5. Multiplicity & XRES-033 Noise Floor
- Formal tests=138, BH q<=0.05=76, Holm p<=0.05=0, min_p=0.0009995, min_BH_q=0.00212202, min_Holm_p=0.137931.
- Control `KALSHI_SINGLES_TOP1` ROI=-0.28122, bootstrap SD=0.181976, XRES-033 threshold (2*SD)=0.363952; variants passing both BH and noise floor=0.

## 6. Maker Diagnostic (CoS-064 #3, no ROI/EDGE claim)
- `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`: 10 ET dates (<15-date gate -> diagnostic only), strict bid+1c fill rows=2508, E[y | fill]=0.510367, full-panel E[y]=0.505656.

## Artifacts
- `research/freebuff_runs/slq065_fbq568_discrete_count_ladder_middle_corridors_and_dabble_stacks.json`, `research/freebuff_runs/slq065_fbq568_discrete_count_ladder_middle_corridors_and_dabble_stacks.md`, `research/freebuff_runs/slq065_fbq568_discrete_count_ladder_middle_corridors_and_dabble_stacks.py`.
