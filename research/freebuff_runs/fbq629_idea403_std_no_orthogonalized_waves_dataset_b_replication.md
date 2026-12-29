# FBQ-629 — IDEA-403: Disjoint-Game & NBA+NHL STD NO Orthogonalized Waves vs CoS-085B Caps + Dataset B Replication

**Verdict: NO EDGE**

Research-only offline study. Zero live wiring. All bootstrap CIs are B=2000 gid- and ET-date-clustered; formal tests have BH and Holm multiplicity correction across all cells.

## 1. Coverage & guardrail audit
- F3 `quote_time_log` + `research/forward_tracker/results.jsonl` Dec-2026 real Kalshi bids/asks (spread<=0.05, pregame, valid): **57,456 ticker-sides**, 28,844 tickers, 933 games, **20 ET dates** (2026-12-03T00:00:00..2026-12-25T00:00:00). Gate >=15 dates & >=23k legs: **True**.
- F3 nearest-T-60 panel: 54,960 rows, 930 games, 20 ET dates, by sport {'NBA': 26294, 'NCAAB': 24446, 'NHL': 4220}. DNP/scalar excluded: results `scalar`=365, `results_scalar_sv` rows=92.
- Dataset A `data/real_kalshi_combos.jsonl` leg_grades dedup rows=7401; Dataset B `forward_tracker` dedup contracts=30378.
- `translated_main_fair` zero-vig rows excluded from all formal F1/F2 ROI claims (NBA uses real-vig `consensus_main` only; NHL/NFL/NCAAB use real-vig `book_contract` / `book_game_contract`).

## 2. Dataset B replication of CoS-085C cells
| Cell | A n | A dates | A hit | A ask | A ceil ROI | B n | B dates | B hit | B ask | B ceil ROI [date CI] | B LODO hit pass | B LODO ROI pass |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| nba|STD|no|0.85-0.90 | 647 | 21 | 88.72% | 87.25% | 0.53% | 1738 | 16 | 85.96% | 87.09% | -2.42% [-3.86%, -1.20%] | 100% | 0% |
| nhl|STD|no|0.90-0.95 | 321 | 15 | 93.15% | 91.97% | 0.19% | 510 | 14 | 91.18% | 91.89% | -1.84% [-4.19%, 0.57%] | 100% | 0% |
| nba|STD|no|0.90-0.95 | 854 | 21 | 92.39% | 92.13% | -0.79% | 1825 | 16 | 91.29% | 91.99% | -1.84% [-2.87%, -0.69%] | 100% | 0% |
| nhl|STD|no|0.85-0.90 | 380 | 19 | 88.16% | 87.18% | -0.03% | 471 | 14 | 86.20% | 87.06% | -2.11% [-7.25%, 3.11%] | 93% | 0% |

Replication read: Dataset A reproduces CoS-085C; Dataset B forward_tracker independently fails the +0.53% ceil ROI claim (negative date-clustered ceil ROI) and the NHL 0.90-0.95 +0.19% / 93.15% claim (negative ROI, hit below 93.15%).

## 3. Historical F1/F2 OOS vs B1_market_close (no Kalshi mid available historically)
| Sport | Fold | Variant | Cell | n | Brier delta | LL delta | p_Brier | p_LL |
|---|---|---|---|---:|---:|---:|---:|---:|
| NBA | F1 | MKT_CAL | ALL | 50032 | +0.00000 | -0.00000 | 1.0000 | 0.0390 |
| NBA | F1 | PMF_EXACT | ALL | 50032 | -0.00025 | -0.00052 | 0.0500 | 0.0510 |
| NBA | F1 | CREATIVE_T2735U | ALL | 50032 | -0.00025 | -0.00052 | 0.0530 | 0.0490 |
| NBA | F2 | MKT_CAL | ALL | 47096 | +0.00000 | -0.00000 | 1.0000 | 0.2229 |
| NBA | F2 | PMF_EXACT | ALL | 47096 | -0.00031 | -0.00064 | 0.0120 | 0.0145 |
| NBA | F2 | CREATIVE_T2735U | ALL | 47096 | -0.00031 | -0.00064 | 0.0195 | 0.0155 |
| NHL | F1 | MKT_CAL | ALL | 6016 | +0.00000 | +0.00000 | 0.5462 | 0.9970 |
| NHL | F1 | PMF_EXACT | ALL | 6016 | +0.00013 | +0.00038 | 0.5847 | 0.6012 |
| NHL | F1 | CREATIVE_T2735U | ALL | 6016 | +0.00013 | +0.00038 | 0.5822 | 0.6102 |
| NHL | F2 | MKT_CAL | ALL | 6124 | -0.00000 | +0.00000 | 0.0735 | 0.9720 |
| NHL | F2 | PMF_EXACT | ALL | 6124 | -0.00109 | -0.00230 | 0.0100 | 0.0080 |
| NHL | F2 | CREATIVE_T2735U | ALL | 6124 | -0.00109 | -0.00230 | 0.0095 | 0.0090 |
| NFL | F1 | MKT_CAL | ALL | 27136 | +0.00000 | -0.00000 | 1.0000 | 0.1504 |
| NFL | F1 | PMF_EXACT | ALL | 27136 | +0.00011 | +0.00023 | 0.9040 | 0.8491 |
| NFL | F1 | CREATIVE_T2735U | ALL | 27136 | +0.00011 | +0.00023 | 0.8856 | 0.8721 |
| NFL | F2 | MKT_CAL | ALL | 29168 | +0.00000 | -0.00000 | 1.0000 | 0.0005 |
| NFL | F2 | PMF_EXACT | ALL | 29168 | -0.00001 | -0.00003 | 0.2534 | 0.2554 |
| NFL | F2 | CREATIVE_T2735U | ALL | 29168 | -0.00001 | -0.00003 | 0.2484 | 0.2764 |
| NCAAB | F2 | MKT_CAL | ALL | 33432 | +0.00000 | -0.00000 | 1.0000 | 0.0005 |
| NCAAB | F2 | PMF_EXACT | ALL | 33432 | +0.00005 | -0.00010 | 0.7881 | 0.3593 |
| NCAAB | F2 | CREATIVE_T2735U | ALL | 33432 | +0.00005 | -0.00010 | 0.7866 | 0.3428 |

Strict dual-baseline gate note: historical legs carry close fair only; Kalshi mid is absent from F1/F2 (`kalshi_mid_available_f1f2=false`), so the required beat-BOTH-B1-and-Kalshi-mid gate cannot pass on F1/F2 regardless of B1 deltas.

## 4. F3 Dec-2026 real Kalshi asks: high-ask STD NO cells
| Cell | n | games | dates | mean ask | hit | Wilson lo | raw ceil ROI [date CI] | p_ROI | gated n | gated ROI |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| nba|STD|no|0.85-0.90 | 1700 | 104 | 16 | 0.8707 | 86.76% | 85.07% | -1.48% [-3.04%, -0.21%] | 0.9905 | 1699 | -1.49% |
| nba|STD|no|0.90-0.95 | 1734 | 104 | 16 | 0.9200 | 91.70% | 90.30% | -1.40% [-2.22%, -0.48%] | 0.9995 | 1158 | -1.66% |
| nhl|STD|no|0.85-0.90 | 469 | 99 | 14 | 0.8704 | 86.99% | 83.65% | -1.19% [-5.79%, +3.18%] | 0.7111 | 274 | -1.70% |
| nhl|STD|no|0.90-0.95 | 510 | 99 | 14 | 0.9188 | 90.98% | 88.18% | -2.05% [-4.64%, +0.14%] | 0.9680 | 244 | -1.08% |

## 5. F3 model score vs Kalshi mid (nearest T-60 unified 2025-26 -> Dec-2026 model)
### NBA (n_train=47096, n_test=26294, features=24)
- ALL_FEATURED brier: delta=+0.00179, gid CI [0.0008275448172131798, 0.0026636183534518893], date CI [0.0010872155916317198, 0.0025859431485575055], p=1.0000
- ALL_FEATURED ll: delta=+0.00716, gid CI [0.0042629610367417555, 0.010406102223895165], date CI [0.004899413745035987, 0.00982686141177903], p=1.0000
### NHL (n_train=6124, n_test=4220, features=29)
- ALL_FEATURED brier: delta=+0.00081, gid CI [-0.0014074178888199703, 0.0031731474518912075], date CI [-0.0013271634708321657, 0.0024689331974322173], p=0.8046
- ALL_FEATURED ll: delta=+0.00395, gid CI [-0.004347536241266122, 0.012707513128949171], date CI [-0.0037357055218309515, 0.010168373064372115], p=0.8646

F3 high-ask cells (NBA 0.85-0.90 n=1,700/16 dates; NBA 0.90-0.95 n=1,734/16 dates; NHL 14 dates each) fail the 15+ ET-date requirement for NHL and do not beat Kalshi mid with BH q<=0.05 in any formal cell.

## 6. Wave replay: orthogonalized disjoint-game vs CoS-085B caps
### Pool source: dataset_b
| Pool | Config | Policy | dates | mean tickets | total stake | ROI [date CI] | wave hit rate [CI] | zero-win nights | max DD | E[log W] | BP-64 pass | max legs/game |
|---|---|---|---:|---:|---:|---|---|---:|---:|---:|---:|---:|
| P90 | PRIMARY_L4_K12 | UNCONSTRAINED | 16 | 12.00 | 192 | -13.16% [-31.75%, -0.70%] | +87.50% [+68.75%, +100.00%] | 2 | 25.26 | -0.0182 | 100.0% | 2 |
| P90 | PRIMARY_L4_K12 | COS085B_CAPS | 16 | 12.00 | 192 | -29.92% [-37.11%, -22.89%] | +100.00% [+100.00%, +100.00%] | 0 | 57.45 | -0.0534 | 100.0% | 2 |
| P90 | PRIMARY_L4_K12 | DISJOINT_GAME | 16 | 11.88 | 190 | -26.85% [-32.29%, -21.27%] | +100.00% [+100.00%, +100.00%] | 0 | 51.02 | -0.0446 | 100.0% | 1 |
| P90 | PRIMARY_L4_K12 | ORTHO_CROSS_SPORT | 16 | 11.81 | 189 | -22.87% [-28.85%, -17.58%] | +100.00% [+100.00%, +100.00%] | 0 | 43.22 | -0.0354 | 100.0% | 1 |
| P90 | V403a_L4_K4x3 | UNCONSTRAINED | 16 | 4.00 | 64 | -13.16% [-31.75%, -0.70%] | +87.50% [+68.75%, +100.00%] | 2 | 8.42 | -0.0055 | 100.0% | 2 |
| P90 | V403a_L4_K4x3 | COS085B_CAPS | 16 | 4.00 | 64 | -31.65% [-50.25%, -16.02%] | +87.50% [+68.75%, +100.00%] | 2 | 20.26 | -0.0141 | 100.0% | 2 |
| P90 | V403a_L4_K4x3 | DISJOINT_GAME | 16 | 4.00 | 64 | -25.05% [-35.98%, -14.12%] | +100.00% [+100.00%, +100.00%] | 0 | 16.03 | -0.0109 | 100.0% | 1 |
| P90 | V403a_L4_K4x3 | ORTHO_CROSS_SPORT | 16 | 4.00 | 64 | -20.07% [-29.80%, -10.47%] | +100.00% [+100.00%, +100.00%] | 0 | 12.85 | -0.0086 | 100.0% | 1 |
| P90 | SENS_L2_K12 | UNCONSTRAINED | 16 | 12.00 | 192 | +3.19% [+3.19%, +3.19%] | +100.00% [+100.00%, +100.00%] | 0 | 0.00 | +0.0037 | 100.0% | 2 |
| P90 | SENS_L2_K12 | COS085B_CAPS | 16 | 12.00 | 192 | -9.48% [-16.01%, -3.15%] | +100.00% [+100.00%, +100.00%] | 0 | 18.58 | -0.0126 | 100.0% | 2 |
| P90 | SENS_L2_K12 | DISJOINT_GAME | 16 | 12.00 | 192 | -12.92% [-16.60%, -9.16%] | +100.00% [+100.00%, +100.00%] | 0 | 24.80 | -0.0178 | 100.0% | 1 |
| P90 | SENS_L2_K12 | ORTHO_CROSS_SPORT | 16 | 12.00 | 192 | -8.15% [-11.83%, -4.51%] | +100.00% [+100.00%, +100.00%] | 0 | 16.07 | -0.0106 | 100.0% | 1 |
| P90 | SENS_L6_K12 | UNCONSTRAINED | 16 | 12.00 | 192 | -19.47% [-38.06%, -0.89%] | +81.25% [+62.50%, +100.00%] | 3 | 37.39 | -0.0293 | 100.0% | 2 |
| P90 | SENS_L6_K12 | COS085B_CAPS | 16 | 12.00 | 192 | -36.96% [-44.95%, -28.10%] | +100.00% [+100.00%, +100.00%] | 0 | 70.96 | -0.0773 | 100.0% | 2 |
| P90 | SENS_L6_K12 | DISJOINT_GAME | 16 | 11.25 | 180 | -38.15% [-45.48%, -31.20%] | +100.00% [+100.00%, +100.00%] | 0 | 68.68 | -0.0725 | 100.0% | 1 |
| P90 | SENS_L6_K12 | ORTHO_CROSS_SPORT | 16 | 11.06 | 177 | -37.80% [-45.52%, -30.27%] | +100.00% [+100.00%, +100.00%] | 0 | 66.91 | -0.0691 | 100.0% | 1 |
| P85_95 | PRIMARY_L4_K12 | UNCONSTRAINED | 17 | 12.00 | 204 | -11.98% [-29.54%, +0.14%] | +88.24% [+70.59%, +100.00%] | 2 | 24.44 | -0.0165 | 100.0% | 3 |
| P85_95 | PRIMARY_L4_K12 | COS085B_CAPS | 17 | 12.00 | 204 | -27.95% [-35.75%, -20.01%] | +100.00% [+100.00%, +100.00%] | 0 | 57.01 | -0.0497 | 100.0% | 2 |
| P85_95 | PRIMARY_L4_K12 | DISJOINT_GAME | 16 | 12.00 | 192 | -26.98% [-32.30%, -21.50%] | +100.00% [+100.00%, +100.00%] | 0 | 51.80 | -0.0456 | 100.0% | 1 |
| P85_95 | PRIMARY_L4_K12 | ORTHO_CROSS_SPORT | 16 | 12.00 | 192 | -23.62% [-30.42%, -17.19%] | +100.00% [+100.00%, +100.00%] | 0 | 45.35 | -0.0378 | 100.0% | 1 |

### Pool source: f3_nearest_t60
| Pool | Config | Policy | dates | mean tickets | total stake | ROI [date CI] | wave hit rate [CI] | zero-win nights | max DD | E[log W] | BP-64 pass | max legs/game |
|---|---|---|---:|---:|---:|---|---|---:|---:|---:|---:|---:|
| P90 | PRIMARY_L4_K12 | UNCONSTRAINED | 16 | 12.00 | 192 | -15.47% [-35.44%, +3.79%] | +81.25% [+62.50%, +100.00%] | 3 | 29.71 | -0.0220 | 100.0% | 2 |
| P90 | PRIMARY_L4_K12 | COS085B_CAPS | 16 | 12.00 | 192 | -29.82% [-37.82%, -23.06%] | +100.00% [+100.00%, +100.00%] | 0 | 57.26 | -0.0531 | 100.0% | 2 |
| P90 | PRIMARY_L4_K12 | DISJOINT_GAME | 15 | 11.60 | 174 | -25.84% [-34.36%, -17.49%] | +100.00% [+100.00%, +100.00%] | 0 | 44.95 | -0.0398 | 100.0% | 1 |
| P90 | PRIMARY_L4_K12 | ORTHO_CROSS_SPORT | 15 | 11.60 | 174 | -29.42% [-36.67%, -22.35%] | +100.00% [+100.00%, +100.00%] | 0 | 51.18 | -0.0478 | 100.0% | 1 |
| P90 | V403a_L4_K4x3 | UNCONSTRAINED | 16 | 4.00 | 64 | -15.47% [-35.44%, +3.79%] | +81.25% [+62.50%, +100.00%] | 3 | 9.90 | -0.0065 | 100.0% | 2 |
| P90 | V403a_L4_K4x3 | COS085B_CAPS | 16 | 4.00 | 64 | -31.86% [-48.27%, -15.62%] | +87.50% [+68.75%, +100.00%] | 2 | 20.44 | -0.0143 | 100.0% | 2 |
| P90 | V403a_L4_K4x3 | DISJOINT_GAME | 15 | 4.00 | 60 | -30.06% [-38.62%, -21.22%] | +100.00% [+100.00%, +100.00%] | 0 | 18.11 | -0.0133 | 100.0% | 1 |
| P90 | V403a_L4_K4x3 | ORTHO_CROSS_SPORT | 15 | 4.00 | 60 | -30.33% [-42.30%, -18.41%] | +100.00% [+100.00%, +100.00%] | 0 | 18.27 | -0.0134 | 100.0% | 1 |
| P90 | SENS_L2_K12 | UNCONSTRAINED | 16 | 12.00 | 192 | -14.62% [-34.67%, +4.93%] | +81.25% [+62.50%, +100.00%] | 3 | 28.46 | -0.0206 | 100.0% | 2 |
| P90 | SENS_L2_K12 | COS085B_CAPS | 16 | 12.00 | 192 | -12.02% [-18.94%, -5.81%] | +100.00% [+100.00%, +100.00%] | 0 | 23.57 | -0.0164 | 100.0% | 2 |
| P90 | SENS_L2_K12 | DISJOINT_GAME | 16 | 12.00 | 192 | -13.07% [-17.39%, -8.81%] | +100.00% [+100.00%, +100.00%] | 0 | 25.10 | -0.0181 | 100.0% | 1 |
| P90 | SENS_L2_K12 | ORTHO_CROSS_SPORT | 16 | 12.00 | 192 | -14.74% [-20.25%, -9.81%] | +100.00% [+100.00%, +100.00%] | 0 | 28.29 | -0.0208 | 100.0% | 1 |
| P90 | SENS_L6_K12 | UNCONSTRAINED | 16 | 12.00 | 192 | -35.45% [-61.13%, -14.62%] | +62.50% [+37.50%, +87.50%] | 6 | 68.06 | -0.0713 | 100.0% | 4 |
| P90 | SENS_L6_K12 | COS085B_CAPS | 16 | 12.00 | 192 | -35.77% [-44.62%, -27.33%] | +100.00% [+100.00%, +100.00%] | 0 | 68.67 | -0.0725 | 100.0% | 2 |
| P90 | SENS_L6_K12 | DISJOINT_GAME | 14 | 10.64 | 149 | -37.26% [-44.30%, -28.64%] | +100.00% [+100.00%, +100.00%] | 0 | 55.51 | -0.0579 | 100.0% | 1 |
| P90 | SENS_L6_K12 | ORTHO_CROSS_SPORT | 14 | 10.79 | 151 | -40.87% [-46.97%, -33.67%] | +100.00% [+100.00%, +100.00%] | 0 | 61.71 | -0.0686 | 100.0% | 1 |
| P85_95 | PRIMARY_L4_K12 | UNCONSTRAINED | 17 | 12.00 | 204 | -19.20% [-43.56%, -0.14%] | +76.47% [+58.82%, +94.12%] | 4 | 39.17 | -0.0292 | 100.0% | 3 |
| P85_95 | PRIMARY_L4_K12 | COS085B_CAPS | 17 | 12.00 | 204 | -29.72% [-39.28%, -19.98%] | +100.00% [+100.00%, +100.00%] | 0 | 60.63 | -0.0548 | 100.0% | 2 |
| P85_95 | PRIMARY_L4_K12 | DISJOINT_GAME | 15 | 12.00 | 180 | -27.82% [-35.15%, -20.03%] | +100.00% [+100.00%, +100.00%] | 0 | 50.08 | -0.0463 | 100.0% | 1 |
| P85_95 | PRIMARY_L4_K12 | ORTHO_CROSS_SPORT | 15 | 12.00 | 180 | -30.53% [-37.79%, -23.03%] | +100.00% [+100.00%, +100.00%] | 0 | 54.95 | -0.0532 | 100.0% | 1 |

Wave construction uses exact ceil taker fees and H29 RFQ cut `prod(asks)*1.0854^(n_legs-1)`; BP-64 fill_multiple ratio = filled_mult/target = `prod(ask)/(combo_price+fee)` (pass >=0.50). `UNCONSTRAINED` repeats top score legs across tickets (Dec-25 failure mode); `COS085B_CAPS` = <=2 tickets/leg and <=2 legs/game/ticket; `DISJOINT_GAME` = <=1 ticket/leg and <=1 leg/game/ticket; `ORTHO_CROSS_SPORT` = disjoint + mix NBA & NHL on every ticket.

## 7. Maker adverse-selection simulation (diagnostic only: 10 shadow dates < 15)
- Cache rows=9989, dates=10 (2026-12-08..2026-12-21); diagnostic_only_lt15_dates=True.
- NO_85_95: n=677; n_dates=9; hit=0.8995568685376661; L_bid: n_fill=35, fill_rate=0.051698670605613, y_fill=0.9428571428571428, adverse_vs_all=0.043300274319476695, roi_fill_ceil=0.04995227489659557, ci_date=[-0.09912342147763317, 0.11607142857142853], p_pos=0.20889555222388806; L_1c: n_fill=147, fill_rate=0.2171344165435746, y_fill=0.9115646258503401, adverse_vs_all=0.012007757312674006, roi_fill_ceil=0.014075980021189635, ci_date=[-0.03232375075373852, 0.07403605580357939], p_pos=0.28085957021489255
- NO_85_90: n=313; n_dates=9; hit=0.8753993610223643; L_bid: n_fill=14, fill_rate=0.04472843450479233, y_fill=0.9285714285714286, adverse_vs_all=0.05317206754906434, roi_fill_ceil=0.05863192182410423, ci_date=[-0.1675338189386056, 0.14417666570625082], p_pos=0.24037981009495252; L_1c: n_fill=57, fill_rate=0.18210862619808307, y_fill=0.9122807017543859, adverse_vs_all=0.03688134073202165, roi_fill_ceil=0.045646491051679075, ci_date=[-0.009908646293023975, 0.14132503862282048], p_pos=0.062468765617191405
- NO_90_95: n=364; n_dates=8; hit=0.9203296703296703; L_bid: n_fill=21, fill_rate=0.057692307692307696, y_fill=0.9523809523809523, adverse_vs_all=0.03205128205128205, roi_fill_ceil=0.04438642297650127, ci_date=[-0.08343070006681375, 0.10132158590308366], p_pos=0.18990504747626186; L_1c: n_fill=90, fill_rate=0.24725274725274726, y_fill=0.9111111111111111, adverse_vs_all=-0.009218559218559186, roi_fill_ceil=-0.004975124378109475, ci_date=[-0.05982905982905984, 0.04941353141918889], p_pos=0.5882058970514743

## 8. PBP creative candidate variables (`t2735u`)
- Within-2025-26 NBA WF (cut 2026-02-09): base Brier delta vs market=-0.00029, PBP Brier delta=-0.00029; PBP vs base delta=-0.00000 (date CI [-1.342472888063536e-15, 1.0563556565077008e-15]); LL PBP vs base=-0.00000 (CI [-2.787105451253972e-15, 2.2997970585837124e-15]).
- Creative DuckDB/DuckDB ladder-slope features included in `CREATIVE_T2735U` and F3 unified model; all formal deltas and BH/Holm q are in the JSON.

## 9. Multiplicity, gates & verdict
- Formal tests: 78 total; pass BH q<=0.05 with direction+CI: 0; pass Holm: 0.
- Verdict: **NO EDGE**
  - F1/F2 historical panels lack Kalshi bid/ask mid (only B1_market_close fair), so strict dual-baseline (B1_market_close AND Kalshi mid) cannot pass.
  - Dataset B replication nba|STD|no|0.85-0.90: roi_ci_date=[-0.03858847236852702, -0.012011521316231209], LODO_hit_pass_rate=1.0, pass=False.
  - Dataset B replication nhl|STD|no|0.90-0.95: roi_ci_date=[-0.0418638862636201, 0.005696973649260107], pass=False.
  - F3 score pass vs Kalshi mid (BH q<=0.05)=False; F3 ROI pass (BH q<=0.05)=False.

## 10. Frozen evaluator / blind recompute
- Primary F3 slice: NBA|STD|no|0.85-0.95 nearest T-60 F3, n=3434, dates=16. frozen_evaluator ran=True rc=0; blind_recompute invoked=True rc=0; blind blocks=0, edge_notes=['brier_skill_vs_market -0.01505011 <= 0: claims reproduce but the model does not beat the market price on Brier; not promotable']. Intermediate prediction dumps deleted; compact JSON/MD/script remain.

## Output files
- `research/freebuff_runs/fbq629_idea403_std_no_orthogonalized_waves_dataset_b_replication.py`
- `research/freebuff_runs/fbq629_idea403_std_no_orthogonalized_waves_dataset_b_replication.json`
- `research/freebuff_runs/fbq629_idea403_std_no_orthogonalized_waves_dataset_b_replication.md`
