# FBQ-AC1228-7 — Marginal-leg winner's curse on max-gap combo legs

Generated: 2026-12-29T07:29:16.462275+00:00 (research only; no live bets; holdout 2026-12-28+ excluded).

## Task 1 — Descriptives: max-gap leg vs the rest

- **All latest graded tickets since Nov 10 through Dec 27:** 470 tickets / 40 dates; eligible ≥2-leg universe: **301 tickets, 10356 legs, 29 dates** (2026-11-10..2026-12-27). Grade order is not build order.
- **Top-gap leg** (n=301 tickets): hit **74.09%** vs ask **79.98%** (Δ **-5.89pp**); model_p **87.53%** (hit−model **-13.45pp**).
- **Rest** (n=10055 legs): hit **87.41%** vs ask **87.58%** (Δ **-0.17pp**); model_p **86.72%** (hit−model **+0.69pp**).
- Bootstrap (ticket-clustered, B=2000): top−rest Δhit−ask **-5.73pp** (95% CI -10.41..-1.27pp, p=0.018); top−rest Δhit−model **-14.14pp** (95% CI -19.02..-9.25pp, p=0.001).
- Bootstrap (game_key-clustered, B=2000): top−rest Δhit−ask **-5.73pp** (95% CI -14.29..+1.61pp, p=0.138); top−rest Δhit−model **-14.14pp** (95% CI -22.66..-6.57pp, p=0.001).
- Bootstrap (date-clustered, B=2000): top−rest Δhit−ask **-5.73pp** (95% CI -11.76..+0.02pp, p=0.053); top−rest Δhit−model **-14.14pp** (95% CI -20.37..-8.16pp, p=0.001).
- Calibration: Brier model **0.1090** vs ask **0.1053**; raw model_p−hit **-0.28pp**; top-gap model_p−hit **+13.45pp**.
- Rank profile (all sports):

| gap rank | n | hit | ask | model_p | hit−ask | hit−model |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 301 | 74.09% | 79.98% | 87.53% | -5.89pp | -13.45pp |
| 2 | 301 | 84.05% | 80.60% | 86.39% | +3.46pp | -2.34pp |
| 3 | 295 | 84.41% | 81.71% | 86.64% | +2.70pp | -2.23pp |
| 4 | 288 | 83.68% | 82.65% | 86.81% | +1.03pp | -3.13pp |
| 5 | 283 | 81.98% | 82.48% | 86.07% | -0.50pp | -4.09pp |
| 6 | 281 | 76.51% | 83.01% | 86.08% | -6.49pp | -9.56pp |
| 7 | 277 | 82.31% | 83.30% | 85.97% | -0.99pp | -3.66pp |
| 8 | 269 | 82.90% | 83.81% | 86.15% | -0.91pp | -3.25pp |
| 9 | 265 | 81.51% | 83.13% | 85.04% | -1.62pp | -3.53pp |
| 10 | 261 | 81.61% | 84.23% | 85.84% | -2.62pp | -4.23pp |
| rest | 10055 | 87.41% | 87.58% | 86.72% | -0.17pp | +0.69pp |

- By sport (top-gap):

| sport | n | top hit | top ask | top model | top Δhit−ask | rest Δhit−ask |
|---|---:|---:|---:|---:|---:|---:|
| nba | 178 | 78.7% | 82.3% | 88.5% | -3.6pp | -0.2pp |
| nhl | 48 | 64.6% | 77.7% | 86.8% | -13.1pp | +1.3pp |
| nfl | 39 | 64.1% | 73.9% | 81.1% | -9.8pp | -1.5pp |
| cbb | 32 | 78.1% | 77.5% | 91.1% | +0.6pp | -1.5pp |
| ncaaf | 2 | 0.0% | 76.5% | 76.2% | -76.5pp | +11.5pp |
| ncaab | 1 | 100.0% | 92.0% | 98.2% | +8.0pp | +1.4pp |
| other | 1 | 100.0% | 91.0% | 97.0% | +9.0pp | -16.5pp |

### Build-order check (placement legs[] order)

- Matched placed tickets: 300; eligible ≥2-leg: **208 tickets / 7316 legs / 15 dates**.
- **Hypothesis “builder appends max-gap leg last” NOT supported:** top-gap leg is last placed in **7/208 = 3.37%** vs random expectation 3.77%; mean within-ticket corr(pos, gap) **-0.171** (median -0.157; 67.0% negative; n=206).
- Last placed leg (n=177): hit 88.14% vs ask 84.13% (Δ +4.01pp); rest Δ +0.55pp. Top-gap subset Δ -3.24pp vs rest Δ +0.75pp.
- Last build vs rest bootstrap (ticket cluster): Δ **+3.46pp** (95% CI -1.54..+8.20pp, p=0.156).
- Build profile:

| group | n | hit | ask | model_p | hit−ask |
|---|---:|---:|---:|---:|---:|
| first_placed | 186 | 85.48% | 82.54% | 87.17% | +2.94pp |
| last_placed | 177 | 88.14% | 84.13% | 86.15% | +4.01pp |
| from_end_1 | 208 | 87.02% | 84.82% | 86.44% | +2.20pp |
| from_end_2 | 208 | 87.98% | 85.02% | 86.43% | +2.96pp |
| from_end_3 | 203 | 83.74% | 83.54% | 85.43% | +0.20pp |
| middle | 6953 | 87.72% | 87.23% | 88.56% | +0.49pp |

## Task 2 — Walk-forward / empirical-Bayes shrinkage by selection rank

- **Historical NBA consensus_main (real-vig, never translated_main_fair):** 143784 rows / 1272 games / 467 dates across ['2023-24', '2024-25', '2025-26']; after one-per-player-per-game dedupe: 19175 candidates / 1272 games (15.1/game). Hit−ask -3.43pp; hit−fair -0.00pp; Brier model 0.2604 vs ask 0.2462.
- **F3 coverage gate (NBA):** 33131 ticker-sides / 16567 unique tickers / **19 ET dates** (2026-12-03..2026-12-27); coverage_gate_15_dates_23k_legs = **True**. Simulation selection pool after one-per-player-per-game dedupe: 1691 candidates / 129 games / 19 dates.
- All test-fold metrics use real asks; per-leg and joint exact taker fee = `ceil(0.07*p*(1-p)*100)/100` (bundle ROI exact; ticket ROI exact is primary); recorded combo fee `0.07*P*(1-P)` is shown only as a reference because the exact fee floor dominates tiny multi-leg ticket prices. Shrunk selection/ranking uses hierarchical-normal rank slopes EB fitted only on the training seasons; no synthetic translated_main_fair used.

### hist_wf_A_train_2023_24_test_2024_25

- EB fit: beta_global +0.1786, beta_bar +0.1909, tau2 0.1331, JS factor 0.000; beta_eb ranks 1–6: [0.496, -0.003, -0.054, 0.312, 0.184, 0.067]; beta_raw ranks 1–6: [0.679, -0.149, -0.3, 0.454, 0.175, -0.139].
- Test: seasons ['2024-25'], 439 games / 162 dates / 6594 selection rows.

| k | strategy | n tickets | joint hit | mean joint ask | ticket ROI exact | ticket ROI combo | bundle ROI exact |
|---:|---|---:|---:|---:|---:|---:|---:|
| 2 | raw | 439 | 26.42% | 26.957% | -8.67% | -6.70% | -8.70% |
| 2 | shrunk_topk | 439 | 25.06% | 26.937% | -13.35% | -11.46% | -7.00% |
| 2 | gate_blocked | 439 | 26.42% | 26.957% | -8.67% | -6.70% | -8.70% |
| 3 | raw | 439 | 11.85% | 14.232% | -22.87% | -21.45% | -10.12% |
| 3 | shrunk_topk | 439 | 12.53% | 14.190% | -18.23% | -16.68% | -8.87% |
| 3 | gate_blocked | 439 | 11.85% | 14.232% | -22.87% | -21.45% | -10.12% |
| 5 | raw | 437 | 3.20% | 3.884% | -34.40% | -22.69% | -8.38% |
| 5 | shrunk_topk | 437 | 2.97% | 3.890% | -39.17% | -28.34% | -9.38% |
| 5 | gate_pass | 437 | 3.20% | 3.884% | -34.40% | -22.69% | -8.38% |
| 8 | raw | 437 | 0.23% | 0.568% | -85.41% | -62.34% | -7.73% |
| 8 | shrunk_topk | 437 | 0.23% | 0.571% | -85.43% | -62.52% | -8.09% |
| 8 | gate_pass | 437 | 0.23% | 0.568% | -85.41% | -62.34% | -7.73% |
| 12 | raw | 423 | 0.00% | 0.044% | -100.00% | -100.00% | -9.14% |
| 12 | shrunk_topk | 423 | 0.00% | 0.045% | -100.00% | -100.00% | -8.96% |
| 12 | gate_pass | 421 | 0.00% | 0.044% | -100.00% | -100.00% | -9.22% |
| 12 | gate_blocked | 2 | 0.00% | 0.041% | -100.00% | -100.00% | +7.65% |
- k=2 paired shrunk−raw: Δjoint hit **-1.37pp** (date p=0.554); Δticket ROI **-4.68pp** (p=0.559); Δbundle ROI **+1.70pp** (p=0.578).
- k=3 paired shrunk−raw: Δjoint hit **+0.68pp** (date p=0.734); Δticket ROI **+4.64pp** (p=0.708); Δbundle ROI **+1.25pp** (p=0.629).
- k=5 paired shrunk−raw: Δjoint hit **-0.23pp** (date p=0.840); Δticket ROI **-4.77pp** (p=0.816); Δbundle ROI **-1.00pp** (p=0.570).
- k=8 paired shrunk−raw: Δjoint hit **+0.00pp** (date p=1.000); Δticket ROI **-0.03pp** (p=0.815); Δbundle ROI **-0.36pp** (p=0.772).
- k=12 paired shrunk−raw: Δjoint hit **+0.00pp** (date p=1.000); Δticket ROI **+0.00pp** (p=1.000); Δbundle ROI **+0.17pp** (p=0.834).

### hist_wf_B_train_2023_24_2024_25_test_2025_26

- EB fit: beta_global +0.1036, beta_bar +0.1072, tau2 0.0919, JS factor 0.000; beta_eb ranks 1–6: [0.203, 0.034, 0.041, 0.309, -0.017, 0.163]; beta_raw ranks 1–6: [0.244, -0.008, -0.008, 0.483, -0.152, 0.233].
- Test: seasons ['2025-26'], 435 games / 161 dates / 6401 selection rows.

| k | strategy | n tickets | joint hit | mean joint ask | ticket ROI exact | ticket ROI combo | bundle ROI exact |
|---:|---|---:|---:|---:|---:|---:|---:|
| 2 | raw | 435 | 22.30% | 26.935% | -22.93% | -21.21% | -10.19% |
| 2 | shrunk_topk | 435 | 23.91% | 27.011% | -17.57% | -15.76% | -11.42% |
| 2 | gate_pass | 435 | 22.30% | 26.935% | -22.93% | -21.21% | -10.19% |
| 3 | raw | 434 | 11.52% | 13.943% | -23.36% | -22.04% | -7.83% |
| 3 | shrunk_topk | 434 | 11.98% | 14.446% | -23.13% | -21.72% | -10.77% |
| 3 | gate_pass | 434 | 11.52% | 13.943% | -23.36% | -22.04% | -7.83% |
| 5 | raw | 431 | 4.41% | 3.860% | -9.29% | +7.02% | -7.95% |
| 5 | shrunk_topk | 431 | 3.02% | 4.052% | -40.30% | -30.24% | -9.89% |
| 5 | gate_blocked | 431 | 4.41% | 3.860% | -9.29% | +7.02% | -7.95% |
| 8 | raw | 430 | 0.23% | 0.569% | -85.17% | -61.76% | -9.26% |
| 8 | shrunk_topk | 430 | 0.23% | 0.574% | -85.22% | -62.10% | -8.95% |
| 8 | gate_pass | 430 | 0.23% | 0.569% | -85.17% | -61.76% | -9.26% |
| 12 | raw | 416 | 0.00% | 0.045% | -100.00% | -100.00% | -7.62% |
| 12 | shrunk_topk | 416 | 0.00% | 0.047% | -100.00% | -100.00% | -8.95% |
| 12 | gate_pass | 410 | 0.00% | 0.046% | -100.00% | -100.00% | -7.53% |
| 12 | gate_blocked | 6 | 0.00% | 0.044% | -100.00% | -100.00% | -13.28% |
- k=2 paired shrunk−raw: Δjoint hit **+1.61pp** (date p=0.465); Δticket ROI **+5.36pp** (p=0.456); Δbundle ROI **-1.23pp** (p=0.642).
- k=3 paired shrunk−raw: Δjoint hit **+0.46pp** (date p=0.824); Δticket ROI **+0.23pp** (p=0.982); Δbundle ROI **-2.93pp** (p=0.280).
- k=5 paired shrunk−raw: Δjoint hit **-1.39pp** (date p=0.246); Δticket ROI **-31.01pp** (p=0.181); Δbundle ROI **-1.94pp** (p=0.287).
- k=8 paired shrunk−raw: Δjoint hit **+0.00pp** (date p=1.000); Δticket ROI **-0.05pp** (p=0.397); Δbundle ROI **+0.31pp** (p=0.719).
- k=12 paired shrunk−raw: Δjoint hit **+0.00pp** (date p=1.000); Δticket ROI **+0.00pp** (p=1.000); Δbundle ROI **-1.33pp** (p=0.140).

### f3_nba_oos_hist_eb_all_19_dates

- EB fit: beta_global +0.0468, beta_bar +0.0793, tau2 0.1353, JS factor 0.000; beta_eb ranks 1–6: [0.182, -0.036, 0.157, 0.315, -0.052, 0.145]; beta_raw ranks 1–6: [0.202, -0.068, 0.184, 0.414, -0.122, 0.187].
- Test: 129 games / 19 dates / 1691 selection rows.

| k | strategy | n tickets | joint hit | mean joint ask | ticket ROI exact | ticket ROI combo | bundle ROI exact |
|---:|---|---:|---:|---:|---:|---:|---:|
| 2 | raw | 129 | 13.18% | 11.009% | +8.40% | +13.21% | -6.55% |
| 2 | shrunk_topk | 129 | 11.63% | 10.293% | +1.78% | +6.80% | -1.18% |
| 2 | gate_blocked | 129 | 13.18% | 11.009% | +8.40% | +13.21% | -6.55% |
| 3 | raw | 129 | 3.10% | 3.858% | -36.68% | -24.41% | -10.67% |
| 3 | shrunk_topk | 129 | 3.10% | 3.421% | -30.11% | -14.78% | +0.12% |
| 3 | gate_pass | 129 | 3.10% | 3.858% | -36.68% | -24.41% | -10.67% |
| 5 | raw | 129 | 0.78% | 0.378% | -43.77% | +91.63% | -7.86% |
| 5 | shrunk_topk | 129 | 0.00% | 0.329% | -100.00% | -100.00% | -6.45% |
| 5 | gate_blocked | 129 | 0.78% | 0.378% | -43.77% | +91.63% | -7.86% |
| 8 | raw | 129 | 0.78% | 0.010% | -23.26% | +7061.52% | -4.03% |
| 8 | shrunk_topk | 129 | 0.00% | 0.008% | -100.00% | -100.00% | -7.00% |
| 8 | gate_pass | 129 | 0.78% | 0.010% | -23.26% | +7061.52% | -4.03% |
| 12 | raw | 108 | 0.00% | 0.000% | -100.00% | -100.00% | -6.70% |
| 12 | shrunk_topk | 108 | 0.00% | 0.000% | -100.00% | -100.00% | -8.71% |
| 12 | gate_pass | 108 | 0.00% | 0.000% | -100.00% | -100.00% | -6.70% |
- k=2 paired shrunk−raw: Δjoint hit **-1.55pp** (date p=0.665); Δticket ROI **-6.62pp** (p=0.798); Δbundle ROI **+5.37pp** (p=0.509).
- k=3 paired shrunk−raw: Δjoint hit **+0.00pp** (date p=1.000); Δticket ROI **+6.57pp** (p=0.863); Δbundle ROI **+10.79pp** (p=0.043).
- k=5 paired shrunk−raw: Δjoint hit **-0.78pp** (date p=0.335); Δticket ROI **-56.23pp** (p=0.301); Δbundle ROI **+1.41pp** (p=0.701).
- k=8 paired shrunk−raw: Δjoint hit **-0.78pp** (date p=0.316); Δticket ROI **-76.74pp** (p=0.309); Δbundle ROI **-2.98pp** (p=0.055).
- k=12 paired shrunk−raw: Δjoint hit **+0.00pp** (date p=1.000); Δticket ROI **+0.00pp** (p=1.000); Δbundle ROI **-2.02pp** (p=0.192).

### f3_nba_internal_dec3_10_to_dec11_27

- EB fit: beta_global +0.2140, beta_bar +0.2140, tau2 0.0000, JS factor 0.087; beta_eb ranks 1–6: [0.214, 0.214, 0.214, 0.214, 0.214, 0.214]; beta_raw ranks 1–6: [0.134, 1.855, 0.635, -2.255, -0.825, 2.806].
- Test: 96 games / 12 dates / 1234 selection rows.

| k | strategy | n tickets | joint hit | mean joint ask | ticket ROI exact | ticket ROI combo | bundle ROI exact |
|---:|---|---:|---:|---:|---:|---:|---:|
| 2 | raw | 96 | 13.54% | 11.128% | +10.33% | +15.12% | -10.22% |
| 2 | shrunk_topk | 96 | 13.54% | 11.128% | +10.33% | +15.12% | -10.22% |
| 2 | gate_pass | 96 | 13.54% | 11.128% | +10.33% | +15.12% | -10.22% |
| 3 | raw | 96 | 3.12% | 4.145% | -39.87% | -29.04% | -13.16% |
| 3 | shrunk_topk | 96 | 3.12% | 4.145% | -39.87% | -29.04% | -13.16% |
| 3 | gate_pass | 96 | 3.12% | 4.145% | -39.87% | -29.04% | -13.16% |
| 5 | raw | 96 | 1.04% | 0.401% | -25.63% | +143.33% | -4.81% |
| 5 | shrunk_topk | 96 | 1.04% | 0.401% | -25.63% | +143.33% | -4.81% |
| 5 | gate_pass | 96 | 1.04% | 0.401% | -25.63% | +143.33% | -4.81% |
| 8 | raw | 96 | 1.04% | 0.011% | +3.01% | +8605.48% | -3.53% |
| 8 | shrunk_topk | 96 | 1.04% | 0.011% | +3.01% | +8605.48% | -3.53% |
| 8 | gate_pass | 96 | 1.04% | 0.011% | +3.01% | +8605.48% | -3.53% |
- k=2 paired shrunk−raw: Δjoint hit **+0.00pp** (date p=1.000); Δticket ROI **+0.00pp** (p=1.000); Δbundle ROI **+0.00pp** (p=1.000).
- k=3 paired shrunk−raw: Δjoint hit **+0.00pp** (date p=1.000); Δticket ROI **+0.00pp** (p=1.000); Δbundle ROI **+0.00pp** (p=1.000).
- k=5 paired shrunk−raw: Δjoint hit **+0.00pp** (date p=1.000); Δticket ROI **+0.00pp** (p=1.000); Δbundle ROI **+0.00pp** (p=1.000).
- k=8 paired shrunk−raw: Δjoint hit **+0.00pp** (date p=1.000); Δticket ROI **+0.00pp** (p=1.000); Δbundle ROI **+0.00pp** (p=1.000).

### hist_date_wf_A_train_2023_24_test_2024_25

- EB fit: beta_global +0.1619, beta_bar +0.1619, tau2 0.0000, JS factor 0.346; beta_eb ranks 1–6: [0.162, 0.162, 0.162, 0.162, 0.162, 0.162]; beta_raw ranks 1–6: [0.332, 0.895, -0.503, 0.081, 0.401, 0.122].
- Test: seasons ['2024-25'], NA games / 162 dates / 6594 selection rows.

| k | strategy | n tickets | joint hit | mean joint ask | ticket ROI exact | ticket ROI combo | bundle ROI exact |
|---:|---|---:|---:|---:|---:|---:|---:|
| 5 | raw | 162 | 3.70% | 3.818% | -23.13% | -9.11% | -8.18% |
| 5 | shrunk_topk | 162 | 3.70% | 3.818% | -23.13% | -9.11% | -8.18% |
| 5 | gate_pass | 162 | 3.70% | 3.818% | -23.13% | -9.11% | -8.18% |
| 10 | raw | 162 | 0.62% | 0.151% | -46.38% | +281.67% | -9.01% |
| 10 | shrunk_topk | 162 | 0.62% | 0.151% | -46.38% | +281.67% | -9.01% |
| 10 | gate_pass | 162 | 0.62% | 0.151% | -46.38% | +281.67% | -9.01% |
| 20 | raw | 135 | 0.00% | 0.000% | -100.00% | -100.00% | -7.83% |
| 20 | shrunk_topk | 135 | 0.00% | 0.000% | -100.00% | -100.00% | -7.83% |
| 20 | gate_pass | 135 | 0.00% | 0.000% | -100.00% | -100.00% | -7.83% |
- k=5 paired shrunk−raw: Δjoint hit **+0.00pp** (date p=1.000); Δticket ROI **+0.00pp** (p=1.000); Δbundle ROI **+0.00pp** (p=1.000).
- k=10 paired shrunk−raw: Δjoint hit **+0.00pp** (date p=1.000); Δticket ROI **+0.00pp** (p=1.000); Δbundle ROI **+0.00pp** (p=1.000).
- k=20 paired shrunk−raw: Δjoint hit **+0.00pp** (date p=1.000); Δticket ROI **+0.00pp** (p=1.000); Δbundle ROI **+0.00pp** (p=1.000).

### hist_date_wf_B_train_2023_24_2024_25_test_2025_26

- EB fit: beta_global +0.1018, beta_bar +0.1018, tau2 0.0000, JS factor 0.000; beta_eb ranks 1–6: [0.102, 0.102, 0.102, 0.102, 0.102, 0.102]; beta_raw ranks 1–6: [0.364, 0.73, 0.048, -0.078, -0.295, 0.383].
- Test: seasons ['2025-26'], NA games / 161 dates / 6401 selection rows.

| k | strategy | n tickets | joint hit | mean joint ask | ticket ROI exact | ticket ROI combo | bundle ROI exact |
|---:|---|---:|---:|---:|---:|---:|---:|
| 5 | raw | 161 | 2.48% | 3.773% | -47.95% | -38.30% | -8.48% |
| 5 | shrunk_topk | 161 | 2.48% | 3.773% | -47.95% | -38.30% | -8.48% |
| 5 | gate_pass | 161 | 2.48% | 3.773% | -47.95% | -38.30% | -8.48% |
| 10 | raw | 161 | 0.00% | 0.147% | -100.00% | -100.00% | -9.11% |
| 10 | shrunk_topk | 161 | 0.00% | 0.147% | -100.00% | -100.00% | -9.11% |
| 10 | gate_pass | 161 | 0.00% | 0.147% | -100.00% | -100.00% | -9.11% |
| 20 | raw | 140 | 0.00% | 0.000% | -100.00% | -100.00% | -9.56% |
| 20 | shrunk_topk | 140 | 0.00% | 0.000% | -100.00% | -100.00% | -9.56% |
| 20 | gate_pass | 140 | 0.00% | 0.000% | -100.00% | -100.00% | -9.56% |
- k=5 paired shrunk−raw: Δjoint hit **+0.00pp** (date p=1.000); Δticket ROI **+0.00pp** (p=1.000); Δbundle ROI **+0.00pp** (p=1.000).
- k=10 paired shrunk−raw: Δjoint hit **+0.00pp** (date p=1.000); Δticket ROI **+0.00pp** (p=1.000); Δbundle ROI **+0.00pp** (p=1.000).
- k=20 paired shrunk−raw: Δjoint hit **+0.00pp** (date p=1.000); Δticket ROI **+0.00pp** (p=1.000); Δbundle ROI **+0.00pp** (p=1.000).

### f3_nba_date_oos_hist_eb_all_19_dates

- EB fit: beta_global +0.0935, beta_bar +0.0935, tau2 0.0000, JS factor 0.041; beta_eb ranks 1–6: [0.093, 0.093, 0.093, 0.093, 0.093, 0.093]; beta_raw ranks 1–6: [0.24, 0.721, 0.049, 0.048, -0.338, 0.194].

| k | strategy | n tickets | joint hit | mean joint ask | ticket ROI exact | ticket ROI combo | bundle ROI exact |
|---:|---|---:|---:|---:|---:|---:|---:|
| 5 | raw | 19 | 0.00% | 0.627% | -100.00% | -100.00% | +6.02% |
| 5 | shrunk_topk | 19 | 0.00% | 0.627% | -100.00% | -100.00% | +6.02% |
| 5 | gate_pass | 19 | 0.00% | 0.627% | -100.00% | -100.00% | +6.02% |
| 10 | raw | 19 | 0.00% | 0.002% | -100.00% | -100.00% | +6.09% |
| 10 | shrunk_topk | 19 | 0.00% | 0.002% | -100.00% | -100.00% | +6.09% |
| 10 | gate_pass | 19 | 0.00% | 0.002% | -100.00% | -100.00% | +6.09% |
| 20 | raw | 18 | 0.00% | 0.000% | -100.00% | -100.00% | +0.32% |
| 20 | shrunk_topk | 18 | 0.00% | 0.000% | -100.00% | -100.00% | +0.32% |
| 20 | gate_pass | 18 | 0.00% | 0.000% | -100.00% | -100.00% | +0.32% |
- k=5 paired shrunk−raw: Δjoint hit **+0.00pp** (date p=1.000); Δticket ROI **+0.00pp** (p=1.000); Δbundle ROI **+0.00pp** (p=1.000).
- k=10 paired shrunk−raw: Δjoint hit **+0.00pp** (date p=1.000); Δticket ROI **+0.00pp** (p=1.000); Δbundle ROI **+0.00pp** (p=1.000).
- k=20 paired shrunk−raw: Δjoint hit **+0.00pp** (date p=1.000); Δticket ROI **+0.00pp** (p=1.000); Δbundle ROI **+0.00pp** (p=1.000).

- **Multiplicity across 84 formal looks** (88 recorded; 4 degenerate gate looks with <20 tickets on one side excluded): BH rejections at 0.05 = **0**, Holm rejections = **0**; min BH q **1.000**, min Holm p **1.000**, min conservative raw p **0.079**.
- **Verdict Task 2:** raw model_p is badly overconfident relative to realized hit, but rank-dependent EB slopes are noisy/sign-flipping and do not deliver a reliable, BH/Holm-surviving lift in joint hit or fee-adjusted ROI at real asks in walk-forward or on F3; no EDGE.

## Task 3 — Marginal-leg gate and D27 cards

- **D27 placed cards with order:** 28 tickets (2 won, 26 lost). Crossing-250 gate: pass 2, block 16; no crossing-250: 10; whitelist failures among crossings: 11; shrunk-edge failures: 16.
- Placed tickets since Nov 10 with crossing-250: 150 / 300; gate pass 2 (graded: won 0, lost 2), block 148 (graded: won 1, lost 108); unknown/ungraded outcomes 81.

### D27 cards (cross-250 gate and cap-before-250 counterfactual)

| tag | n legs | won | cross250 pos | cross250 series | whitelist | shrunk_edge | gate pass | cap-before-250 all hit |
|---|---:|---|---:|---|---|---:|---|---|
| D27_PROT_B_250X | 56 | False | 50 | KXNBAREBPROT | True | -0.0026 | False | False |
| D27_PROT_B_50X | 38 | False | None | None | None | None | None | None |
| D27_PROT_B_100X | 45 | False | None | None | None | None | None | None |
| D27_PROT_C90_250X | 77 | False | 65 | KXNBAREBPROT | True | -0.0026 | False | False |
| D27_PROT_A_50X | 39 | False | None | None | None | None | None | None |
| D27_NBA_NO90_100X | 49 | False | None | None | None | None | None | None |
| D27_PM_PROT_1000X | 114 | False | 86 | KXNBAREBPROT | True | 0.0001 | True | False |
| D27_PROT_A_500X | 68 | False | 42 | KXNFLRECPROT | False | -0.0016 | False | False |
| D27_PROT_B_500X | 76 | False | 53 | KXNBA3PTPROT | False | -0.0025 | False | False |
| D27_NBA_YES90_100X | 77 | True | None | None | None | None | None | None |
| D27_PM_PROT_500X | 103 | False | 92 | KXNBAREBPROT | True | 0.0001 | True | False |
| D27_NBA_NO90_500X | 73 | False | 65 | KXNBA1HSPREAD | False | None | False | False |
| D27_NBA_YES90_1000X | 129 | False | 94 | KXNBATEAMTOTAL | False | None | False | False |
| D27_PROT_A_250X | 59 | False | 52 | KXNBAREBPROT | True | -0.003 | False | False |
| D27_NBA_YES90_250X | 97 | True | 84 | KXNBATOTAL | False | None | False | True |
| D27_PROT_C90_50X | 46 | False | None | None | None | None | None | None |
| D27_NBA_NO90_250X | 59 | False | 58 | KXNBASPREAD | False | None | False | False |
| D27_PM_PROT_100X | 58 | False | None | None | None | None | None | None |
| D27_PROT_B_1000X | 88 | False | 50 | KXNBA3PTPROT | False | -0.0039 | False | False |
| D27_PROT_A_1000X | 73 | False | 36 | KXNBASPREAD | False | None | False | False |
| D27_PROT_A_100X | 45 | False | None | None | None | None | None | None |
| D27_PM_PROT_250X | 72 | False | 66 | KXNBAPTSPROT | True | -0.0017 | False | False |
| D27_PROT_C90_1000X | 124 | False | 64 | KXNBAREBPROT | True | -0.0026 | False | False |
| D27_NBA_YES90_500X | 110 | False | 85 | KXNBATEAMTOTAL | False | None | False | True |
| D27_PROT_C90_100X | 57 | False | None | None | None | None | None | None |
| D27_PROT_C90_500X | 116 | False | 65 | KXNFLRECPROT | False | None | False | False |
| D27_PM_PROT_50X | 49 | False | None | None | None | None | None | None |
| D27_NBA_NO90_1000X | 88 | False | 57 | KXNBA3PTPROT | False | -0.0001 | False | False |

### Actual D27 500X/1000X killer leg

- D27_NBA_YES90_500X pos 103/110: KXNBA3PTPROT-26DEC27BKNNYK-BKNTMURPHY25-1 ask 0.92 model_p 0.9113 gap -0.0087 shrunk_edge -0.0004; whitelist True (cushion -2.4, history_n 22); gate pass **False**.
- D27_NBA_YES90_1000X pos 20/129: KXNBA3PTPROT-26DEC27BKNNYK-BKNTMURPHY25-1 ask 0.92 model_p 0.9113 gap -0.0087 shrunk_edge -0.0004; whitelist True (cushion -2.4, history_n 22); gate pass **False**.

- **Deployable fix finding:** on D27 the crossing-250 gate passed only 2 of 18 crossing cards (both losers) and blocked 16, including the crossing legs of both NBA YES90 500X/1000X cards; it stops the 500X card at the leg crossing 250X, before the later Trey Murphy 3PT miss; but the D27 1000X killer (Trey 1+ threes) was added at pos 20/129 before the 250X crossing, and it passes the AC1228-6 winner whitelist (PROT, Not listed, history_n=22, cushion −2.40 ≤ −2). Therefore the whitelist alone does **not** catch it; the operational fix is (i) cap the card at the 250X/100X target rather than adding legs after reaching it, and (ii) require every added leg in the larger card to pass shrunk_edge>0 plus whitelist. Because the deeper cards have no positive real-ask edge, this is a risk-control rule, not a deployable EDGE.

## Verdict
- **NO EDGE** (no deployable positive-expectation strategy at real asks after exact fees and BH/Holm; the max-gap winner's-curse is a model-overconfidence phenomenon, not a tradable ask-edge).
- Strongest counterargument first: top-gap legs are indeed dramatically overestimated relative to raw model_p and underperform ask in the all-graded 301-ticket panel; a fade/no-top-gap selection could look attractive descriptively, but it does not survive fee-adjusted real-ask walk-forward/F3 testing or multiplicity.
- Next branch if NO EDGE: (1) build a real-ask PROT-series panel (F3 lacks PROT) to test protected-prop premium directly; (2) test the fade of positive model-gap legs at consensus_main/F3 real asks (NO-side or skip) with walk-forward EB and BH/Holm; (3) only use maker cash-out simulations via FBQ-400 `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` if considering maker exits; do not deploy a new live model on the strength of this descriptive result.
