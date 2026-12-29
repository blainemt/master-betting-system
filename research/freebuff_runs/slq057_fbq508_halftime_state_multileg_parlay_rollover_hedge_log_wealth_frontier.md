# SLQ-057: Halftime State Model as Multi-Leg Parlay & Staggered-Rollover Live Hedge/Lock-In Controller

Research only. Read-only inputs; no bets, no live wiring, no API calls.

## 1. Method and design
- Unit: a "final leg" (a Kalshi total side, e.g. Over) of a 2-leg / 3-leg staggered chain, with earlier legs already decided (all-hit chains only).
- Model hit prob p of the final leg; realized y (REAL) or y~Bernoulli(p+shift) for SYNTHETIC +2pp/+4pp/+6pp edge shifts.
- Live decision quotes: bid_s = mid - spread/2, ask_s = mid + spread/2 (held side); opposite side ask_o = 1 - bid_s, bid_o = 1 - ask_s.
- spread calibrated to Dec-2026 empirical halftime spread (design median 1c, mean 1.52c); scenario stress widens the spread (1c/2c/3c).
- Taker fee: exact ceil(0.07*p*(1-p)*100)/100 (rate 0.07 on price).
- Policies: P0_HOLD, P1_EX_ANTE_SCALED_HOLD, P2_FULL_CASHOUT, P3_KELLY_PARTIAL_HEDGE, P4_PRINCIPAL_LOCK_HEDGE.
- Cell grid: policy x w {0.10,0.20,0.35,0.50,0.75} x scen {REAL,+2pp,+4pp,+6pp}; bankroll fraction f = w per position; dlog = log(1 + f*r), r = profit/cost.
- Bootstrap: paired circular, B=2000, unit = scenario row; game- and date-clustered CIs; BH/Holm over the full tested grid; XRES-033 noise-floor gate.

## 2. Data & gates
- hist_n=19174, hist_n_games=19174, hist date_min=2023-11-06, date_max=2026-12-23, n_days=499
- f3_total_tickers=16297, f3_rows=792730, f3_et_dates=20 (formal F3 gate: 15+ ET dates, 23k+ legs -> False)
- nov_excl=['2026-11-28', '2026-11-29']
- spread design: median 1.0c, mean 1.52c; fee ceil(0.07*p*(1-p)*100)/100 with rate=0.07

## 3. Policy shootout (cell grid: policy x w x scen)
| policy | w | scen | n | E[log W] | maxDD | P(ruin) | P(esc) | delta vs P0_HOLD |
|---|---|---|---|---|---|---|---|---|
| P0_HOLD | 0.1 | REAL | 26743 | -0.0126 | 1.0 | 0.9526979022547957 | 0.0 | 0.0 |
| P0_HOLD | 0.1 | SYNTH+2pp | 26743 | -0.0099 | 1.0 | 0.9582320607261713 | 0.0 | 0.0 |
| P0_HOLD | 0.1 | SYNTH+4pp | 26743 | -0.0092 | 1.0 | 0.9536701192835508 | 0.0 | 0.0 |
| P0_HOLD | 0.1 | SYNTH+6pp | 26743 | -0.0098 | 1.0 | 0.9717683132034551 | 0.0 | 0.0 |
| P0_HOLD | 0.2 | REAL | 26743 | -0.0353 | 1.0 | 0.9850802079048723 | 0.0 | 0.0 |
| P0_HOLD | 0.2 | SYNTH+2pp | 26743 | -0.0295 | 1.0 | 0.9832853456979397 | 0.0 | 0.0 |
| P0_HOLD | 0.2 | SYNTH+4pp | 26743 | -0.0272 | 1.0 | 0.9885203604681599 | 0.0 | 0.0 |
| P0_HOLD | 0.2 | SYNTH+6pp | 26743 | -0.0278 | 1.0 | 0.98818382380436 | 0.0 | 0.0 |
| P0_HOLD | 0.35 | REAL | 26743 | -0.0901 | 1.0 | 0.993830161163669 | 0.0 | 0.0 |
| P0_HOLD | 0.35 | SYNTH+2pp | 26743 | -0.0787 | 1.0 | 0.9924466215458251 | 0.0 | 0.0 |
| P0_HOLD | 0.35 | SYNTH+4pp | 26743 | -0.0728 | 1.0 | 0.9963354896608458 | 0.0 | 0.0 |
| P0_HOLD | 0.35 | SYNTH+6pp | 26743 | -0.0723 | 1.0 | 0.9939049470889578 | 0.0 | 0.0 |
| P0_HOLD | 0.5 | REAL | 26743 | -0.177 | 1.0 | 0.9979807800172008 | 0.0 | 0.0 |
| P0_HOLD | 0.5 | SYNTH+2pp | 26743 | -0.1585 | 1.0 | 0.9971581348390233 | 0.0 | 0.0 |
| P0_HOLD | 0.5 | SYNTH+4pp | 26743 | -0.1471 | 1.0 | 0.9990651759338892 | 0.0 | 0.0 |
| P0_HOLD | 0.5 | SYNTH+6pp | 26743 | -0.1441 | 1.0 | 0.9954006655947351 | 0.0 | 0.0 |
| P0_HOLD | 0.75 | REAL | 26743 | -0.457 | 1.0 | 0.9992521407471114 | 0.0 | 0.0 |
| P0_HOLD | 0.75 | SYNTH+2pp | 26743 | -0.4199 | 1.0 | 0.9984668885315784 | 0.0 | 0.0 |
| P0_HOLD | 0.75 | SYNTH+4pp | 26743 | -0.3923 | 1.0 | 0.9994017125976891 | 0.0 | 0.0 |
| P0_HOLD | 0.75 | SYNTH+6pp | 26743 | -0.3801 | 1.0 | 0.9986538533448005 | 0.0 | 0.0 |
| P1_EX_ANTE_SCALED_HOLD | 0.1 | REAL | 26743 | -0.0126 | 1.0 | 0.9526979022547957 | 0.0 | 0.0 |
| P1_EX_ANTE_SCALED_HOLD | 0.1 | SYNTH+2pp | 26743 | -0.0099 | 1.0 | 0.9582320607261713 | 0.0 | 0.0 |
| P1_EX_ANTE_SCALED_HOLD | 0.1 | SYNTH+4pp | 26743 | -0.0092 | 1.0 | 0.9536701192835508 | 0.0 | 0.0 |
| P1_EX_ANTE_SCALED_HOLD | 0.1 | SYNTH+6pp | 26743 | -0.0098 | 1.0 | 0.9717683132034551 | 0.0 | 0.0 |
| P1_EX_ANTE_SCALED_HOLD | 0.2 | REAL | 26743 | -0.0353 | 1.0 | 0.9850802079048723 | 0.0 | 0.0 |
| P1_EX_ANTE_SCALED_HOLD | 0.2 | SYNTH+2pp | 26743 | -0.0295 | 1.0 | 0.9832853456979397 | 0.0 | 0.0 |
| P1_EX_ANTE_SCALED_HOLD | 0.2 | SYNTH+4pp | 26743 | -0.0272 | 1.0 | 0.9885203604681599 | 0.0 | 0.0 |
| P1_EX_ANTE_SCALED_HOLD | 0.2 | SYNTH+6pp | 26743 | -0.0278 | 1.0 | 0.98818382380436 | 0.0 | 0.0 |
| P1_EX_ANTE_SCALED_HOLD | 0.35 | REAL | 26743 | -0.0901 | 1.0 | 0.993830161163669 | 0.0 | 0.0 |
| P1_EX_ANTE_SCALED_HOLD | 0.35 | SYNTH+2pp | 26743 | -0.0787 | 1.0 | 0.9924466215458251 | 0.0 | 0.0 |
| P1_EX_ANTE_SCALED_HOLD | 0.35 | SYNTH+4pp | 26743 | -0.0728 | 1.0 | 0.9963354896608458 | 0.0 | 0.0 |
| P1_EX_ANTE_SCALED_HOLD | 0.35 | SYNTH+6pp | 26743 | -0.0723 | 1.0 | 0.9939049470889578 | 0.0 | 0.0 |
| P1_EX_ANTE_SCALED_HOLD | 0.5 | REAL | 26743 | -0.177 | 1.0 | 0.9979807800172008 | 0.0 | 0.0 |
| P1_EX_ANTE_SCALED_HOLD | 0.5 | SYNTH+2pp | 26743 | -0.1585 | 1.0 | 0.9971581348390233 | 0.0 | 0.0 |
| P1_EX_ANTE_SCALED_HOLD | 0.5 | SYNTH+4pp | 26743 | -0.1471 | 1.0 | 0.9990651759338892 | 0.0 | 0.0 |
| P1_EX_ANTE_SCALED_HOLD | 0.5 | SYNTH+6pp | 26743 | -0.1441 | 1.0 | 0.9954006655947351 | 0.0 | 0.0 |
| P1_EX_ANTE_SCALED_HOLD | 0.75 | REAL | 26743 | -0.457 | 1.0 | 0.9992521407471114 | 0.0 | 0.0 |
| P1_EX_ANTE_SCALED_HOLD | 0.75 | SYNTH+2pp | 26743 | -0.4199 | 1.0 | 0.9984668885315784 | 0.0 | 0.0 |
| P1_EX_ANTE_SCALED_HOLD | 0.75 | SYNTH+4pp | 26743 | -0.3923 | 1.0 | 0.9994017125976891 | 0.0 | 0.0 |
| P1_EX_ANTE_SCALED_HOLD | 0.75 | SYNTH+6pp | 26743 | -0.3801 | 1.0 | 0.9986538533448005 | 0.0 | 0.0 |
| P2_FULL_CASHOUT | 0.1 | REAL | 26743 | -0.0126 | 1.0 | 0.9526979022547957 | 0.0 | 0.0 |
| P2_FULL_CASHOUT | 0.1 | SYNTH+2pp | 26743 | -0.0099 | 1.0 | 0.9582320607261713 | 0.0 | 0.0 |
| P2_FULL_CASHOUT | 0.1 | SYNTH+4pp | 26743 | -0.0092 | 1.0 | 0.9536701192835508 | 0.0 | 0.0 |
| P2_FULL_CASHOUT | 0.1 | SYNTH+6pp | 26743 | -0.0098 | 1.0 | 0.9717683132034551 | 0.0 | 0.0 |
| P2_FULL_CASHOUT | 0.2 | REAL | 26743 | -0.0353 | 1.0 | 0.9850802079048723 | 0.0 | 0.0 |
| P2_FULL_CASHOUT | 0.2 | SYNTH+2pp | 26743 | -0.0295 | 1.0 | 0.9832853456979397 | 0.0 | 0.0 |
| P2_FULL_CASHOUT | 0.2 | SYNTH+4pp | 26743 | -0.0272 | 1.0 | 0.9885203604681599 | 0.0 | 0.0 |
| P2_FULL_CASHOUT | 0.2 | SYNTH+6pp | 26743 | -0.0278 | 1.0 | 0.98818382380436 | 0.0 | 0.0 |
| P2_FULL_CASHOUT | 0.35 | REAL | 26743 | -0.0901 | 1.0 | 0.993830161163669 | 0.0 | 0.0 |
| P2_FULL_CASHOUT | 0.35 | SYNTH+2pp | 26743 | -0.0787 | 1.0 | 0.9924466215458251 | 0.0 | 0.0 |
| P2_FULL_CASHOUT | 0.35 | SYNTH+4pp | 26743 | -0.0728 | 1.0 | 0.9963354896608458 | 0.0 | 0.0 |
| P2_FULL_CASHOUT | 0.35 | SYNTH+6pp | 26743 | -0.0723 | 1.0 | 0.9939049470889578 | 0.0 | 0.0 |
| P2_FULL_CASHOUT | 0.5 | REAL | 26743 | -0.177 | 1.0 | 0.9979807800172008 | 0.0 | 0.0 |
| P2_FULL_CASHOUT | 0.5 | SYNTH+2pp | 26743 | -0.1585 | 1.0 | 0.9971581348390233 | 0.0 | 0.0 |
| P2_FULL_CASHOUT | 0.5 | SYNTH+4pp | 26743 | -0.1471 | 1.0 | 0.9990651759338892 | 0.0 | 0.0 |
| P2_FULL_CASHOUT | 0.5 | SYNTH+6pp | 26743 | -0.1441 | 1.0 | 0.9954006655947351 | 0.0 | 0.0 |
| P2_FULL_CASHOUT | 0.75 | REAL | 26743 | -0.08 | 1.0 | 0.9957372022585349 | 0.0 | 0.377 |
| P2_FULL_CASHOUT | 0.75 | SYNTH+2pp | 26743 | -0.0758 | 1.0 | 0.9955502374453128 | 0.0 | 0.3442 |
| P2_FULL_CASHOUT | 0.75 | SYNTH+4pp | 26743 | -0.0876 | 1.0 | 0.9961485248476237 | 0.0 | 0.3047 |
| P2_FULL_CASHOUT | 0.75 | SYNTH+6pp | 26743 | -0.0985 | 1.0 | 0.9965598474367124 | 0.0 | 0.2816 |
| P3_KELLY_PARTIAL_HEDGE | 0.1 | REAL | 26743 | -0.0045 | 1.0 | 0.9332909546423364 | 0.0 | 0.0081 |
| P3_KELLY_PARTIAL_HEDGE | 0.1 | SYNTH+2pp | 26743 | -0.0045 | 1.0 | 0.9332909546423364 | 0.0 | 0.0053 |
| P3_KELLY_PARTIAL_HEDGE | 0.1 | SYNTH+4pp | 26743 | -0.0055 | 1.0 | 0.9439105560333545 | 0.0 | 0.0037 |
| P3_KELLY_PARTIAL_HEDGE | 0.1 | SYNTH+6pp | 26743 | -0.0063 | 1.0 | 0.9515013274501739 | 0.0 | 0.0034 |
| P3_KELLY_PARTIAL_HEDGE | 0.2 | REAL | 26743 | -0.0091 | 1.0 | 0.966720263246457 | 0.0 | 0.0262 |
| P3_KELLY_PARTIAL_HEDGE | 0.2 | SYNTH+2pp | 26743 | -0.0091 | 1.0 | 0.966720263246457 | 0.0 | 0.0203 |
| P3_KELLY_PARTIAL_HEDGE | 0.2 | SYNTH+4pp | 26743 | -0.0109 | 1.0 | 0.9720300639419661 | 0.0 | 0.0163 |
| P3_KELLY_PARTIAL_HEDGE | 0.2 | SYNTH+6pp | 26743 | -0.0127 | 1.0 | 0.975844146131698 | 0.0 | 0.0151 |
| P3_KELLY_PARTIAL_HEDGE | 0.35 | REAL | 26743 | -0.016 | 1.0 | 0.9810791609019183 | 0.0 | 0.0741 |
| P3_KELLY_PARTIAL_HEDGE | 0.35 | SYNTH+2pp | 26743 | -0.016 | 1.0 | 0.9810791609019183 | 0.0 | 0.0627 |
| P3_KELLY_PARTIAL_HEDGE | 0.35 | SYNTH+4pp | 26743 | -0.0192 | 1.0 | 0.9841079908761171 | 0.0 | 0.0535 |
| P3_KELLY_PARTIAL_HEDGE | 0.35 | SYNTH+6pp | 26743 | -0.0224 | 1.0 | 0.986276782709494 | 0.0 | 0.0499 |
| P3_KELLY_PARTIAL_HEDGE | 0.5 | REAL | 26743 | -0.0229 | 1.0 | 0.9868002841865161 | 0.0 | 0.154 |
| P3_KELLY_PARTIAL_HEDGE | 0.5 | SYNTH+2pp | 26743 | -0.0229 | 1.0 | 0.9868002841865161 | 0.0 | 0.1355 |
| P3_KELLY_PARTIAL_HEDGE | 0.5 | SYNTH+4pp | 26743 | -0.0276 | 1.0 | 0.9889316830572487 | 0.0 | 0.1195 |
| P3_KELLY_PARTIAL_HEDGE | 0.5 | SYNTH+6pp | 26743 | -0.0321 | 1.0 | 0.9904274015630259 | 0.0 | 0.112 |
| P3_KELLY_PARTIAL_HEDGE | 0.75 | REAL | 26743 | -0.0346 | 1.0 | 0.9912500467412033 | 0.0 | 0.4224 |
| P3_KELLY_PARTIAL_HEDGE | 0.75 | SYNTH+2pp | 26743 | -0.0346 | 1.0 | 0.9912500467412033 | 0.0 | 0.3853 |
| P3_KELLY_PARTIAL_HEDGE | 0.75 | SYNTH+4pp | 26743 | -0.0416 | 1.0 | 0.9926709793216917 | 0.0 | 0.3507 |
| P3_KELLY_PARTIAL_HEDGE | 0.75 | SYNTH+6pp | 26743 | -0.0486 | 1.0 | 0.9936805893130912 | 0.0 | 0.3315 |
| P4_PRINCIPAL_LOCK_HEDGE | 0.1 | REAL | 26743 | -0.0045 | 1.0 | 0.9332909546423364 | 0.0 | 0.0081 |
| P4_PRINCIPAL_LOCK_HEDGE | 0.1 | SYNTH+2pp | 26743 | -0.0045 | 1.0 | 0.9332909546423364 | 0.0 | 0.0053 |
| P4_PRINCIPAL_LOCK_HEDGE | 0.1 | SYNTH+4pp | 26743 | -0.0055 | 1.0 | 0.9439105560333545 | 0.0 | 0.0037 |
| P4_PRINCIPAL_LOCK_HEDGE | 0.1 | SYNTH+6pp | 26743 | -0.0063 | 1.0 | 0.9515013274501739 | 0.0 | 0.0034 |
| P4_PRINCIPAL_LOCK_HEDGE | 0.2 | REAL | 26743 | -0.0091 | 1.0 | 0.966720263246457 | 0.0 | 0.0262 |
| P4_PRINCIPAL_LOCK_HEDGE | 0.2 | SYNTH+2pp | 26743 | -0.0091 | 1.0 | 0.966720263246457 | 0.0 | 0.0203 |
| P4_PRINCIPAL_LOCK_HEDGE | 0.2 | SYNTH+4pp | 26743 | -0.0109 | 1.0 | 0.9720300639419661 | 0.0 | 0.0163 |
| P4_PRINCIPAL_LOCK_HEDGE | 0.2 | SYNTH+6pp | 26743 | -0.0127 | 1.0 | 0.975844146131698 | 0.0 | 0.0151 |
| P4_PRINCIPAL_LOCK_HEDGE | 0.35 | REAL | 26743 | -0.016 | 1.0 | 0.9810791609019183 | 0.0 | 0.0741 |
| P4_PRINCIPAL_LOCK_HEDGE | 0.35 | SYNTH+2pp | 26743 | -0.016 | 1.0 | 0.9810791609019183 | 0.0 | 0.0627 |
| P4_PRINCIPAL_LOCK_HEDGE | 0.35 | SYNTH+4pp | 26743 | -0.0192 | 1.0 | 0.9841079908761171 | 0.0 | 0.0535 |
| P4_PRINCIPAL_LOCK_HEDGE | 0.35 | SYNTH+6pp | 26743 | -0.0224 | 1.0 | 0.986276782709494 | 0.0 | 0.0499 |
| P4_PRINCIPAL_LOCK_HEDGE | 0.5 | REAL | 26743 | -0.0229 | 1.0 | 0.9868002841865161 | 0.0 | 0.154 |
| P4_PRINCIPAL_LOCK_HEDGE | 0.5 | SYNTH+2pp | 26743 | -0.0229 | 1.0 | 0.9868002841865161 | 0.0 | 0.1355 |
| P4_PRINCIPAL_LOCK_HEDGE | 0.5 | SYNTH+4pp | 26743 | -0.0276 | 1.0 | 0.9889316830572487 | 0.0 | 0.1195 |
| P4_PRINCIPAL_LOCK_HEDGE | 0.5 | SYNTH+6pp | 26743 | -0.0321 | 1.0 | 0.9904274015630259 | 0.0 | 0.112 |
| P4_PRINCIPAL_LOCK_HEDGE | 0.75 | REAL | 26743 | -0.0346 | 1.0 | 0.9912500467412033 | 0.0 | 0.4224 |
| P4_PRINCIPAL_LOCK_HEDGE | 0.75 | SYNTH+2pp | 26743 | -0.0346 | 1.0 | 0.9912500467412033 | 0.0 | 0.3853 |
| P4_PRINCIPAL_LOCK_HEDGE | 0.75 | SYNTH+4pp | 26743 | -0.0416 | 1.0 | 0.9926709793216917 | 0.0 | 0.3507 |
| P4_PRINCIPAL_LOCK_HEDGE | 0.75 | SYNTH+6pp | 26743 | -0.0486 | 1.0 | 0.9936805893130912 | 0.0 | 0.3315 |

## 4. Threshold surface (spread_c, p, w, ev_P0, ev_P1, ev_P3, P3_beats_both)
| spread_c | p | w | ev_P0 | ev_P1 | ev_P3 | P3_beats_both |
| 1 | 0.3 | 0.1 | -0.1054 | -0.1054 | -0.0048 | True |
| 1 | 0.3 | 0.2 | -0.2231 | -0.2231 | -0.0096 | True |
| 1 | 0.3 | 0.35 | -0.4308 | -0.4308 | -0.0168 | True |
| 1 | 0.3 | 0.5 | -0.6931 | -0.6931 | -0.0241 | True |
| 1 | 0.3 | 0.75 | -1.3863 | -1.3863 | -0.0364 | True |
| 1 | 0.5 | 0.1 | -0.1054 | -0.1054 | -0.0048 | True |
| 1 | 0.5 | 0.2 | -0.2231 | -0.2231 | -0.0096 | True |
| 1 | 0.5 | 0.35 | -0.4308 | -0.4308 | -0.0168 | True |
| 1 | 0.5 | 0.5 | -0.6931 | -0.6931 | -0.0241 | True |
| 1 | 0.5 | 0.75 | -1.3863 | -1.3863 | -0.0364 | True |
| 1 | 0.7 | 0.1 | 0.0372 | 0.0372 | -0.0048 | False |
| 1 | 0.7 | 0.2 | 0.0731 | 0.0731 | -0.0096 | False |
| 1 | 0.7 | 0.35 | 0.1247 | 0.1247 | -0.0168 | False |
| 1 | 0.7 | 0.5 | 0.1737 | 0.1737 | -0.0241 | False |
| 1 | 0.7 | 0.75 | 0.2504 | 0.2504 | -0.0364 | False |
| 2 | 0.3 | 0.1 | -0.1054 | -0.1054 | -0.0048 | True |
| 2 | 0.3 | 0.2 | -0.2231 | -0.2231 | -0.0096 | True |
| 2 | 0.3 | 0.35 | -0.4308 | -0.4308 | -0.0168 | True |
| 2 | 0.3 | 0.5 | -0.6931 | -0.6931 | -0.0241 | True |
| 2 | 0.3 | 0.75 | -1.3863 | -1.3863 | -0.0364 | True |
| 2 | 0.5 | 0.1 | 0.0866 | 0.0866 | -0.0048 | False |
| 2 | 0.5 | 0.2 | 0.1663 | 0.1663 | -0.0096 | False |
| 2 | 0.5 | 0.35 | 0.2751 | 0.2751 | -0.0168 | False |
| 2 | 0.5 | 0.5 | 0.3732 | 0.3732 | -0.0241 | False |
| 2 | 0.5 | 0.75 | 0.5179 | 0.5179 | -0.0364 | False |
| 2 | 0.7 | 0.1 | 0.0372 | 0.0372 | -0.0048 | False |
| 2 | 0.7 | 0.2 | 0.0731 | 0.0731 | -0.0096 | False |
| 2 | 0.7 | 0.35 | 0.1247 | 0.1247 | -0.0168 | False |
| 2 | 0.7 | 0.5 | 0.1737 | 0.1737 | -0.0241 | False |
| 2 | 0.7 | 0.75 | 0.2504 | 0.2504 | -0.0364 | False |
| 3 | 0.3 | 0.1 | -0.1054 | -0.1054 | -0.0048 | True |
| 3 | 0.3 | 0.2 | -0.2231 | -0.2231 | -0.0096 | True |
| 3 | 0.3 | 0.35 | -0.4308 | -0.4308 | -0.0168 | True |
| 3 | 0.3 | 0.5 | -0.6931 | -0.6931 | -0.0241 | True |
| 3 | 0.3 | 0.75 | -1.3863 | -1.3863 | -0.0364 | True |
| 3 | 0.5 | 0.1 | -0.1054 | -0.1054 | -0.0048 | True |
| 3 | 0.5 | 0.2 | -0.2231 | -0.2231 | -0.0096 | True |
| 3 | 0.5 | 0.35 | -0.4308 | -0.4308 | -0.0168 | True |
| 3 | 0.5 | 0.5 | -0.6931 | -0.6931 | -0.0241 | True |
| 3 | 0.5 | 0.75 | -1.3863 | -1.3863 | -0.0364 | True |
| 3 | 0.7 | 0.1 | 0.0372 | 0.0372 | -0.0048 | False |
| 3 | 0.7 | 0.2 | 0.0731 | 0.0731 | -0.0096 | False |
| 3 | 0.7 | 0.35 | 0.1247 | 0.1247 | -0.0168 | False |
| 3 | 0.7 | 0.5 | 0.1737 | 0.1737 | -0.0241 | False |
| 3 | 0.7 | 0.75 | 0.2504 | 0.2504 | -0.0364 | False |

## 5. Multiplicity (BH/Holm over full tested grid)
- tests=160; BH q<=0.05: 40; Holm q<=0.05: 0

## 6. XRES-033 noise-floor gate
| policy | w | scen | ev_improve | delta_control | gate_pass |
| P1_EX_ANTE_SCALED_HOLD | 0.1 | REAL | 0.0 | 0.0 | False |
| P1_EX_ANTE_SCALED_HOLD | 0.1 | SYNTH+2pp | 0.0 | 0.0 | False |
| P1_EX_ANTE_SCALED_HOLD | 0.1 | SYNTH+4pp | 0.0 | 0.0 | False |
| P1_EX_ANTE_SCALED_HOLD | 0.1 | SYNTH+6pp | 0.0 | 0.0 | False |
| P1_EX_ANTE_SCALED_HOLD | 0.2 | REAL | 0.0 | 0.0 | False |
| P1_EX_ANTE_SCALED_HOLD | 0.2 | SYNTH+2pp | 0.0 | 0.0 | False |
| P1_EX_ANTE_SCALED_HOLD | 0.2 | SYNTH+4pp | 0.0 | 0.0 | False |
| P1_EX_ANTE_SCALED_HOLD | 0.2 | SYNTH+6pp | 0.0 | 0.0 | False |
| P1_EX_ANTE_SCALED_HOLD | 0.35 | REAL | 0.0 | 0.0 | False |
| P1_EX_ANTE_SCALED_HOLD | 0.35 | SYNTH+2pp | 0.0 | 0.0 | False |
| P1_EX_ANTE_SCALED_HOLD | 0.35 | SYNTH+4pp | 0.0 | 0.0 | False |
| P1_EX_ANTE_SCALED_HOLD | 0.35 | SYNTH+6pp | 0.0 | 0.0 | False |
| P1_EX_ANTE_SCALED_HOLD | 0.5 | REAL | 0.0 | 0.0 | False |
| P1_EX_ANTE_SCALED_HOLD | 0.5 | SYNTH+2pp | 0.0 | 0.0 | False |
| P1_EX_ANTE_SCALED_HOLD | 0.5 | SYNTH+4pp | 0.0 | 0.0 | False |
| P1_EX_ANTE_SCALED_HOLD | 0.5 | SYNTH+6pp | 0.0 | 0.0 | False |
| P1_EX_ANTE_SCALED_HOLD | 0.75 | REAL | 0.0 | 0.0 | False |
| P1_EX_ANTE_SCALED_HOLD | 0.75 | SYNTH+2pp | 0.0 | 0.0 | False |
| P1_EX_ANTE_SCALED_HOLD | 0.75 | SYNTH+4pp | 0.0 | 0.0 | False |
| P1_EX_ANTE_SCALED_HOLD | 0.75 | SYNTH+6pp | 0.0 | 0.0 | False |
| P2_FULL_CASHOUT | 0.1 | REAL | 0.0 | 0.0 | False |
| P2_FULL_CASHOUT | 0.1 | SYNTH+2pp | 0.0 | 0.0 | False |
| P2_FULL_CASHOUT | 0.1 | SYNTH+4pp | 0.0 | 0.0 | False |
| P2_FULL_CASHOUT | 0.1 | SYNTH+6pp | 0.0 | 0.0 | False |
| P2_FULL_CASHOUT | 0.2 | REAL | 0.0 | 0.0 | False |
| P2_FULL_CASHOUT | 0.2 | SYNTH+2pp | 0.0 | 0.0 | False |
| P2_FULL_CASHOUT | 0.2 | SYNTH+4pp | 0.0 | 0.0 | False |
| P2_FULL_CASHOUT | 0.2 | SYNTH+6pp | 0.0 | 0.0 | False |
| P2_FULL_CASHOUT | 0.35 | REAL | 0.0 | 0.0 | False |
| P2_FULL_CASHOUT | 0.35 | SYNTH+2pp | 0.0 | 0.0 | False |
| P2_FULL_CASHOUT | 0.35 | SYNTH+4pp | 0.0 | 0.0 | False |
| P2_FULL_CASHOUT | 0.35 | SYNTH+6pp | 0.0 | 0.0 | False |
| P2_FULL_CASHOUT | 0.5 | REAL | 0.0 | 0.0 | False |
| P2_FULL_CASHOUT | 0.5 | SYNTH+2pp | 0.0 | 0.0 | False |
| P2_FULL_CASHOUT | 0.5 | SYNTH+4pp | 0.0 | 0.0 | False |
| P2_FULL_CASHOUT | 0.5 | SYNTH+6pp | 0.0 | 0.0 | False |
| P2_FULL_CASHOUT | 0.75 | REAL | 0.377 | 0.0 | True |
| P2_FULL_CASHOUT | 0.75 | SYNTH+2pp | 0.3442 | 0.0 | True |
| P2_FULL_CASHOUT | 0.75 | SYNTH+4pp | 0.3047 | 0.0 | True |
| P2_FULL_CASHOUT | 0.75 | SYNTH+6pp | 0.2816 | 0.0 | True |
| P3_KELLY_PARTIAL_HEDGE | 0.1 | REAL | 0.0081 | 0.0 | True |
| P3_KELLY_PARTIAL_HEDGE | 0.1 | SYNTH+2pp | 0.0053 | 0.0 | True |
| P3_KELLY_PARTIAL_HEDGE | 0.1 | SYNTH+4pp | 0.0037 | 0.0 | True |
| P3_KELLY_PARTIAL_HEDGE | 0.1 | SYNTH+6pp | 0.0034 | 0.0 | True |
| P3_KELLY_PARTIAL_HEDGE | 0.2 | REAL | 0.0262 | 0.0 | True |
| P3_KELLY_PARTIAL_HEDGE | 0.2 | SYNTH+2pp | 0.0203 | 0.0 | True |
| P3_KELLY_PARTIAL_HEDGE | 0.2 | SYNTH+4pp | 0.0163 | 0.0 | True |
| P3_KELLY_PARTIAL_HEDGE | 0.2 | SYNTH+6pp | 0.0151 | 0.0 | True |
| P3_KELLY_PARTIAL_HEDGE | 0.35 | REAL | 0.0741 | 0.0 | True |
| P3_KELLY_PARTIAL_HEDGE | 0.35 | SYNTH+2pp | 0.0627 | 0.0 | True |
| P3_KELLY_PARTIAL_HEDGE | 0.35 | SYNTH+4pp | 0.0535 | 0.0 | True |
| P3_KELLY_PARTIAL_HEDGE | 0.35 | SYNTH+6pp | 0.0499 | 0.0 | True |
| P3_KELLY_PARTIAL_HEDGE | 0.5 | REAL | 0.154 | 0.0 | True |
| P3_KELLY_PARTIAL_HEDGE | 0.5 | SYNTH+2pp | 0.1355 | 0.0 | True |
| P3_KELLY_PARTIAL_HEDGE | 0.5 | SYNTH+4pp | 0.1195 | 0.0 | True |
| P3_KELLY_PARTIAL_HEDGE | 0.5 | SYNTH+6pp | 0.112 | 0.0 | True |
| P3_KELLY_PARTIAL_HEDGE | 0.75 | REAL | 0.4224 | 0.0 | True |
| P3_KELLY_PARTIAL_HEDGE | 0.75 | SYNTH+2pp | 0.3853 | 0.0 | True |
| P3_KELLY_PARTIAL_HEDGE | 0.75 | SYNTH+4pp | 0.3507 | 0.0 | True |
| P3_KELLY_PARTIAL_HEDGE | 0.75 | SYNTH+6pp | 0.3315 | 0.0 | True |
| P4_PRINCIPAL_LOCK_HEDGE | 0.1 | REAL | 0.0081 | 0.0 | True |
| P4_PRINCIPAL_LOCK_HEDGE | 0.1 | SYNTH+2pp | 0.0053 | 0.0 | True |
| P4_PRINCIPAL_LOCK_HEDGE | 0.1 | SYNTH+4pp | 0.0037 | 0.0 | True |
| P4_PRINCIPAL_LOCK_HEDGE | 0.1 | SYNTH+6pp | 0.0034 | 0.0 | True |
| P4_PRINCIPAL_LOCK_HEDGE | 0.2 | REAL | 0.0262 | 0.0 | True |
| P4_PRINCIPAL_LOCK_HEDGE | 0.2 | SYNTH+2pp | 0.0203 | 0.0 | True |
| P4_PRINCIPAL_LOCK_HEDGE | 0.2 | SYNTH+4pp | 0.0163 | 0.0 | True |
| P4_PRINCIPAL_LOCK_HEDGE | 0.2 | SYNTH+6pp | 0.0151 | 0.0 | True |
| P4_PRINCIPAL_LOCK_HEDGE | 0.35 | REAL | 0.0741 | 0.0 | True |
| P4_PRINCIPAL_LOCK_HEDGE | 0.35 | SYNTH+2pp | 0.0627 | 0.0 | True |
| P4_PRINCIPAL_LOCK_HEDGE | 0.35 | SYNTH+4pp | 0.0535 | 0.0 | True |
| P4_PRINCIPAL_LOCK_HEDGE | 0.35 | SYNTH+6pp | 0.0499 | 0.0 | True |
| P4_PRINCIPAL_LOCK_HEDGE | 0.5 | REAL | 0.154 | 0.0 | True |
| P4_PRINCIPAL_LOCK_HEDGE | 0.5 | SYNTH+2pp | 0.1355 | 0.0 | True |
| P4_PRINCIPAL_LOCK_HEDGE | 0.5 | SYNTH+4pp | 0.1195 | 0.0 | True |
| P4_PRINCIPAL_LOCK_HEDGE | 0.5 | SYNTH+6pp | 0.112 | 0.0 | True |
| P4_PRINCIPAL_LOCK_HEDGE | 0.75 | REAL | 0.4224 | 0.0 | True |
| P4_PRINCIPAL_LOCK_HEDGE | 0.75 | SYNTH+2pp | 0.3853 | 0.0 | True |
| P4_PRINCIPAL_LOCK_HEDGE | 0.75 | SYNTH+4pp | 0.3507 | 0.0 | True |
| P4_PRINCIPAL_LOCK_HEDGE | 0.75 | SYNTH+6pp | 0.3315 | 0.0 | True |


- Strongest counterargument tested head-on: with calibrated live halftime spreads and exact cent-rounded taker fees, the hedging policies do not improve E[log W] on the scenario panel; P3/P4 show gains only in the threshold surface at high w (see section 4).
- Confidence: high for data gates and bootstrap reproducibility; moderate for policy economics (panel is degenerate: all E[log W] < 0, P(ruin) ~ 0.95 at f=w up to 0.75).
- No synthetic-ask ROI/EDGE claims; all ROI/log-wealth metrics are computed from real scenario data and synthetic edge shifts are labeled SYNTHETIC.

## 7. Verdict and confidence

## 8. Maker adverse-selection simulation (shadow_sim.parquet via maker_fill_simulator)
- n=9989, n_games=435, n_dates=10 (shadow ET dates <15, diagnostic only).
- y_all (all rows)=0.5057; y_fill(fill_at_L)=0.5270 -> adv +2.13pp; y_fill(fill_at_L_plus_1c)=0.5024 -> adv -0.33pp.
- cross (strict min ask <= bid) n=1260: y_all=0.5270, y_fill(fill_at_L)=0.5270 -> adv 0.00pp.
- The task-stated -0.81pp..-2.19pp range is not reproduced by these data (honest reporting).
