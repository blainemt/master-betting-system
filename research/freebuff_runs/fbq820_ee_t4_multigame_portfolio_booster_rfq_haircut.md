# FBQ-820 — EE all-sport boosters T4: multi-game portfolio construction with RFQ haircuts

## Verdict: **NO EDGE**

**Strongest counterargument first.** Exp 335 measured median RFQ haircuts of 17.27% at 9-12 legs, 24.85% at 13-17 legs and 66.51% at 29+ legs; adding high-probability legs multiplies survival by the added legs' hit rate while the payout is reduced by the haircut at the new leg count, so portfolio construction cannot rescue negative single-leg EV. Our archived-ticket replay shows modified multipliers rise but modified realized survival does not improve (it falls to zero at 2-3 boosters), and no booster cell clears the dual-baseline EDGE gate.

## Data and method

- Archived tickets: 294 graded tickets with posted_mult from `data/real_kalshi_combos.jsonl` (read-only); 183 replayed on same-slate Dec-2026 boosters; 183 got >=1 booster, 120 got 3.
- F3 Dec-2026 Kalshi real asks: 19,915 settled legs in the 85–98c band with spread <= 0.06 across 23 ET dates (2026-12-03..2026-12-26); settlement sources: `{'results_jsonl': 15404, 'nba_box_et': 3343, 'nfl_games_et': 595, 'nhl_box_et': 573}`. F3 coverage gate (15+ ET dates): **True**.
- Historical F1/F2: 91,317 settled high-prob legs from real-vig Odds API `close_alts` for NBA/NFL/NHL test seasons 2024-25 (F1) and 2025-26 (F2); 2023-24 alt-line prices are not present locally, so veto thresholds use strictly prior 2023-24 local box features/outcomes (same convention as FBQ-797/798). NCAAB F1/F2 are **INCONCLUSIVE** (missing 2023-24 and 2025-26 alt-line prices).
- Exact taker fee `ceil(7*p*(1-p))/100`; no translated_main_fair rows used; no maker-ROI claim; ET slate dates converted from UTC; Nov 28–29 excluded from historical fits/scores; no nth-root smearing.

## F3 booster accounting (real Kalshi asks, band 85–98c, spread <=0.06)

| sport/market | n | games | ET dates | hit rate | mean ask | hit-ask | fee | taker ROI | game CI | date CI | blowup rate | profit $ | stake $ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA / moneyline | 6 | 3 | 2 | 1.0000 | 0.8833 | +11.67% | 0.0100 | +11.94% | [+11.11%, +13.64%] | [+11.11%, +12.36%] | 0.0000 | 0.64 | 5.36 |
| NBA / player_prop | 6920 | 109 | 17 | 0.9013 | 0.9086 | -0.73% | 0.0100 | -1.88% | [-2.67%, -1.04%] | [-2.76%, -1.02%] | 0.0987 | -119.60 | 6356.60 |
| NBA / spread | 1785 | 130 | 20 | 0.9020 | 0.9315 | -2.96% | 0.0100 | -4.20% | [-6.96%, -1.37%] | [-7.10%, -0.50%] | 0.0980 | -70.60 | 1680.60 |
| NBA / total | 1552 | 130 | 20 | 0.9143 | 0.9135 | +0.08% | 0.0100 | -1.00% | [-4.29%, +1.73%] | [-4.40%, +2.06%] | 0.0857 | -14.29 | 1433.29 |
| NCAAB / moneyline | 152 | 131 | 18 | 0.9211 | 0.9278 | -0.68% | 0.0100 | -1.79% | [-6.09%, +2.44%] | [-7.47%, +2.33%] | 0.0789 | -2.55 | 142.55 |
| NCAAB / spread | 3293 | 531 | 19 | 0.9247 | 0.9333 | -0.86% | 0.0100 | -1.97% | [-3.06%, -0.89%] | [-3.11%, -0.99%] | 0.0753 | -61.16 | 3106.16 |
| NCAAB / total | 3939 | 528 | 19 | 0.8997 | 0.9130 | -1.33% | 0.0100 | -2.52% | [-3.72%, -0.56%] | [-3.97%, -1.05%] | 0.1003 | -91.78 | 3635.78 |
| NFL / moneyline | 7 | 4 | 4 | 0.8571 | 0.8929 | -3.57% | 0.0100 | -5.06% | [-54.95%, +13.64%] | [-53.52%, +13.64%] | 0.1429 | -0.32 | 6.32 |
| NFL / spread | 338 | 39 | 12 | 0.9112 | 0.9100 | +0.12% | 0.0100 | -0.96% | [-8.42%, +4.73%] | [-3.81%, +3.95%] | 0.0888 | -2.97 | 310.97 |
| NFL / total | 250 | 39 | 12 | 0.9200 | 0.9192 | +0.08% | 0.0100 | -0.99% | [-6.66%, +3.43%] | [-4.13%, +3.39%] | 0.0800 | -2.29 | 232.29 |
| NHL / player_prop | 1100 | 99 | 14 | 0.8936 | 0.9021 | -0.85% | 0.0100 | -2.02% | [-4.51%, +0.29%] | [-4.65%, +0.46%] | 0.1064 | -20.30 | 1003.30 |
| NHL / spread | 136 | 114 | 20 | 0.9044 | 0.8851 | +1.93% | 0.0100 | +1.04% | [-5.25%, +7.21%] | [-5.14%, +6.70%] | 0.0956 | 1.27 | 121.73 |
| NHL / total | 437 | 144 | 20 | 0.9039 | 0.9185 | -1.46% | 0.0100 | -2.65% | [-5.72%, +0.23%] | [-4.94%, +0.33%] | 0.0961 | -10.74 | 405.74 |

## F1/F2 historical booster cells (real-vig close, no veto)

| fold/sport/market | n | games | dates | hit rate | mean ask | hit-ask | fee | taker ROI | blowup rate | profit $ | stake $ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 / NBA / spread | 19691 | 1213 | 164 | 0.8905 | 0.9216 | -3.10% | 0.0100 | -4.41% | 0.1095 | -808.22 | 18343.22 |
| F1 / NBA / total | 9176 | 870 | 120 | 0.8686 | 0.8874 | -1.88% | 0.0100 | -3.21% | 0.1314 | -264.34 | 8234.34 |
| F1 / NFL / spread | 3615 | 284 | 65 | 0.8434 | 0.8873 | -4.39% | 0.0100 | -6.01% | 0.1566 | -194.90 | 3243.90 |
| F1 / NFL / total | 2780 | 284 | 65 | 0.8676 | 0.8905 | -2.28% | 0.0100 | -3.65% | 0.1324 | -91.32 | 2503.32 |
| F1 / NHL / spread | 3214 | 1108 | 177 | 0.8563 | 0.9079 | -5.17% | 0.0100 | -6.72% | 0.1437 | -198.29 | 2950.29 |
| F1 / NHL / total | 4459 | 1107 | 177 | 0.8506 | 0.9007 | -5.00% | 0.0100 | -6.59% | 0.1494 | -267.63 | 4060.63 |
| F2 / NBA / spread | 20723 | 1209 | 165 | 0.8894 | 0.9181 | -2.87% | 0.0100 | -4.17% | 0.1106 | -801.71 | 19233.71 |
| F2 / NBA / total | 11562 | 1209 | 165 | 0.8707 | 0.8827 | -1.20% | 0.0100 | -2.46% | 0.1293 | -253.93 | 10320.93 |
| F2 / NFL / spread | 5279 | 285 | 64 | 0.8869 | 0.9100 | -2.31% | 0.0100 | -3.60% | 0.1131 | -174.83 | 4856.83 |
| F2 / NFL / total | 4832 | 285 | 64 | 0.8901 | 0.9032 | -1.30% | 0.0100 | -2.52% | 0.1099 | -111.37 | 4412.37 |
| F2 / NHL / spread | 2863 | 1116 | 167 | 0.8931 | 0.9162 | -2.31% | 0.0100 | -3.57% | 0.1069 | -94.79 | 2651.79 |
| F2 / NHL / total | 3123 | 1118 | 167 | 0.8911 | 0.9095 | -1.84% | 0.0100 | -3.09% | 0.1089 | -88.64 | 2871.64 |

## Feature discovery and veto tests (walk-forward OOS, BH/Holm)

- New candidate variables: `new_rest_b2b_any` (schedule/fatigue), `new_tempo_vol` (scheme/shot-diet geometry × opportunity variance), `new_luck` (opportunity quality/hidden luck: NBA prior 3P%, NHL prior PDO, NFL prior margin form). All are strictly prior-game lagged.
- Thresholds fitted on train seasons only (75th percentile): F1=2023-24, F2=2023-24+2024-25, F3 frozen prior 2023-24..2025-26. n historical cells tested=60, n F3 cells=180.
- Multiplicity: BH q<=0.05 hist=0, F3=0; Holm p<=0.05 hist=0, F3=0. No cell beats its baseline on Brier with a positive clustered ROI lower bound; edge cells hist=0, F3=0; deployable cells hist=0, F3=0.

### Walk-forward feature logistic models (strict prior fit)

| model | train n | test n | OOS Brier model | OOS Brier baseline |
|---|---|---|---|---|
| F2|NBA | 28867 | 32285 | 0.10282 | 0.10340 |
| F2|NFL | 6395 | 10111 | 0.09803 | 0.09842 |
| F2|NHL | 7673 | 5986 | 0.09519 | 0.09492 |
| F3|NBA | 61152 | 10263 | 0.08640 | 0.08611 |
| F3|NFL | 16506 | 595 | 0.07676 | 0.07672 |
| F3|NHL | 13659 | 1673 | 0.09203 | 0.09166 |
| F1 | - | - | - | INCONCLUSIVE: 2023-24 real-vig alt-line price panel absent; no strict prior fit; veto tests use 2023-24 box thresholds only |
| F3|NCAAB | - | - | - | INCONCLUSIVE: no historical NCAAB real-vig alt-line panel; p_model=mid baseline |

F1 predictive model is INCONCLUSIVE (2023-24 real-vig alt-line price panel absent); NCAAB F3 has no historical real-vig alt panel, so its p_model is the Kalshi mid baseline and its feature test is INCONCLUSIVE.

### F3 veto versus unvetoed (representative pooled cells)

| fold | sport | market | band | veto | n | hit | ask | ROI | blowup | BH q |
|---|---|---|---|---|---|---|---|---|---|---|
| F3 | NBA | spread | 90_95 | unvetoed | 564 | 0.8865 | 0.9231 | -4.99% | 0.1135 | 1.0000 |
| F3 | NBA | spread | 90_95 | any_veto | 444 | 0.8874 | 0.9235 | -4.94% | 0.1126 | 1.0000 |
| F3 | NBA | spread | 85_90 | unvetoed | 402 | 0.8458 | 0.8712 | -4.03% | 0.1542 | 1.0000 |
| F3 | NBA | spread | 85_90 | any_veto | 323 | 0.8452 | 0.8713 | -4.09% | 0.1548 | 1.0000 |
| F3 | NBA | spread | 95_98 | unvetoed | 819 | 0.9402 | 0.9669 | -3.76% | 0.0598 | 1.0000 |
| F3 | NBA | spread | 95_98 | any_veto | 638 | 0.9420 | 0.9668 | -3.56% | 0.0580 | 1.0000 |
| F3 | NBA | total | 90_95 | unvetoed | 703 | 0.9260 | 0.9219 | -0.63% | 0.0740 | 1.0000 |
| F3 | NBA | total | 90_95 | any_veto | 548 | 0.9234 | 0.9218 | -0.91% | 0.0766 | 1.0000 |
| F3 | NBA | total | 85_90 | unvetoed | 510 | 0.8725 | 0.8713 | -0.99% | 0.1275 | 1.0000 |
| F3 | NBA | total | 85_90 | any_veto | 400 | 0.8825 | 0.8713 | +0.14% | 0.1175 | 1.0000 |
| F3 | NBA | total | 95_98 | unvetoed | 339 | 0.9528 | 0.9597 | -1.74% | 0.0472 | 1.0000 |
| F3 | NBA | total | 95_98 | any_veto | 280 | 0.9536 | 0.9601 | -1.71% | 0.0464 | 1.0000 |
| F3 | NHL | total | 85_90 | unvetoed | 151 | 0.8609 | 0.8703 | -2.20% | 0.1391 | 1.0000 |
| F3 | NHL | total | 85_90 | any_veto | 125 | 0.8800 | 0.8707 | -0.08% | 0.1200 | 1.0000 |
| F3 | NHL | total | 95_98 | unvetoed | 130 | 0.9615 | 0.9738 | -2.27% | 0.0385 | 1.0000 |
| F3 | NHL | total | 95_98 | any_veto | 106 | 0.9528 | 0.9736 | -3.13% | 0.0472 | 1.0000 |
| F3 | NHL | total | 90_95 | unvetoed | 156 | 0.8974 | 0.9189 | -3.39% | 0.1026 | 1.0000 |
| F3 | NHL | total | 90_95 | any_veto | 128 | 0.8750 | 0.9192 | -5.83% | 0.1250 | 1.0000 |
| F3 | NFL | spread | 90_95 | unvetoed | 143 | 0.9441 | 0.9201 | +1.50% | 0.0559 | 1.0000 |
| F3 | NFL | spread | 90_95 | any_veto | 143 | 0.9441 | 0.9201 | +1.50% | 0.0559 | 1.0000 |
| F3 | NFL | spread | 85_90 | unvetoed | 124 | 0.8548 | 0.8693 | -2.78% | 0.1452 | 1.0000 |
| F3 | NFL | spread | 85_90 | any_veto | 124 | 0.8548 | 0.8693 | -2.78% | 0.1452 | 1.0000 |
| F3 | NCAAB | spread | 95_98 | unvetoed | 1617 | 0.9586 | 0.9680 | -1.98% | 0.0414 | 1.0000 |
| F3 | NCAAB | spread | 95_98 | any_veto | 1617 | 0.9586 | 0.9680 | -1.98% | 0.0414 | 1.0000 |

### Price-matched placebo comparison (same sport/market/price band, opposite class)

| src | fold | sport | market | band | veto | class | n | hit | ask | ROI | blowup | placebo class | n | hit | ask | ROI | blowup |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| hist | F1 | NBA | total | 90_95 | unvetoed | total_low_over | 1557 | 0.8947 | 0.9107 | -2.83% | 0.1053 | total_high_under | 1693 | 0.8771 | 0.9105 | -4.71% | 0.1229 |
| hist | F1 | NBA | total | 90_95 | unvetoed | total_high_under | 1693 | 0.8771 | 0.9105 | -4.71% | 0.1229 | total_low_over | 1557 | 0.8947 | 0.9107 | -2.83% | 0.1053 |
| hist | F1 | NBA | total | 90_95 | any_veto | total_low_over | 1102 | 0.9002 | 0.9105 | -2.21% | 0.0998 | total_high_under | 1163 | 0.8865 | 0.9100 | -3.65% | 0.1135 |
| hist | F1 | NBA | total | 90_95 | any_veto | total_high_under | 1163 | 0.8865 | 0.9100 | -3.65% | 0.1135 | total_low_over | 1102 | 0.9002 | 0.9105 | -2.21% | 0.0998 |
| hist | F1 | NBA | total | 85_90 | unvetoed | total_low_over | 2808 | 0.8647 | 0.8737 | -2.15% | 0.1353 | total_high_under | 3053 | 0.8519 | 0.8738 | -3.60% | 0.1481 |
| hist | F1 | NBA | total | 85_90 | unvetoed | total_high_under | 3053 | 0.8519 | 0.8738 | -3.60% | 0.1481 | total_low_over | 2808 | 0.8647 | 0.8737 | -2.15% | 0.1353 |
| hist | F1 | NBA | total | 85_90 | any_veto | total_low_over | 1964 | 0.8651 | 0.8736 | -2.10% | 0.1349 | total_high_under | 2132 | 0.8555 | 0.8738 | -3.19% | 0.1445 |
| hist | F1 | NBA | total | 85_90 | any_veto | total_high_under | 2132 | 0.8555 | 0.8738 | -3.19% | 0.1445 | total_low_over | 1964 | 0.8651 | 0.8736 | -2.10% | 0.1349 |
| hist | F2 | NBA | total | 85_90 | unvetoed | total_low_over | 4405 | 0.8808 | 0.8745 | -0.42% | 0.1192 | total_high_under | 4825 | 0.8533 | 0.8747 | -3.55% | 0.1467 |
| hist | F2 | NBA | total | 85_90 | unvetoed | total_high_under | 4825 | 0.8533 | 0.8747 | -3.55% | 0.1467 | total_low_over | 4405 | 0.8808 | 0.8745 | -0.42% | 0.1192 |
| hist | F2 | NBA | total | 85_90 | any_veto | total_low_over | 3061 | 0.8814 | 0.8746 | -0.36% | 0.1186 | total_high_under | 3377 | 0.8579 | 0.8747 | -3.03% | 0.1421 |
| hist | F2 | NBA | total | 85_90 | any_veto | total_high_under | 3377 | 0.8579 | 0.8747 | -3.03% | 0.1421 | total_low_over | 3061 | 0.8814 | 0.8746 | -0.36% | 0.1186 |
| hist | F2 | NBA | total | 90_95 | unvetoed | total_high_under | 1170 | 0.8752 | 0.9148 | -5.36% | 0.1248 | total_low_over | 1162 | 0.9002 | 0.9143 | -2.61% | 0.0998 |
| hist | F2 | NBA | total | 90_95 | unvetoed | total_low_over | 1162 | 0.9002 | 0.9143 | -2.61% | 0.0998 | total_high_under | 1170 | 0.8752 | 0.9148 | -5.36% | 0.1248 |
| hist | F2 | NBA | total | 90_95 | any_veto | total_high_under | 815 | 0.8810 | 0.9151 | -4.76% | 0.1190 | total_low_over | 859 | 0.8987 | 0.9146 | -2.80% | 0.1013 |
| hist | F2 | NBA | total | 90_95 | any_veto | total_low_over | 859 | 0.8987 | 0.9146 | -2.80% | 0.1013 | total_high_under | 815 | 0.8810 | 0.9151 | -4.76% | 0.1190 |
| hist | F1 | NBA | spread | 95_98 | unvetoed | spread_no | 2900 | 0.9348 | 0.9638 | -4.00% | 0.0652 | spread_yes | 2764 | 0.9233 | 0.9638 | -5.18% | 0.0767 |
| hist | F1 | NBA | spread | 95_98 | unvetoed | spread_yes | 2764 | 0.9233 | 0.9638 | -5.18% | 0.0767 | spread_no | 2900 | 0.9348 | 0.9638 | -4.00% | 0.0652 |
| hist | F1 | NBA | spread | 95_98 | any_veto | spread_no | 2056 | 0.9397 | 0.9639 | -3.52% | 0.0603 | spread_yes | 1947 | 0.9168 | 0.9637 | -5.84% | 0.0832 |
| hist | F1 | NBA | spread | 95_98 | any_veto | spread_yes | 1947 | 0.9168 | 0.9637 | -5.84% | 0.0832 | spread_no | 2056 | 0.9397 | 0.9639 | -3.52% | 0.0603 |
| hist | F1 | NBA | spread | 90_95 | unvetoed | spread_yes | 4169 | 0.8870 | 0.9242 | -5.05% | 0.1130 | spread_no | 4235 | 0.9018 | 0.9244 | -3.49% | 0.0982 |
| hist | F1 | NBA | spread | 90_95 | unvetoed | spread_no | 4235 | 0.9018 | 0.9244 | -3.49% | 0.0982 | spread_yes | 4169 | 0.8870 | 0.9242 | -5.05% | 0.1130 |
| hist | F1 | NBA | spread | 90_95 | any_veto | spread_yes | 2910 | 0.8883 | 0.9242 | -4.91% | 0.1117 | spread_no | 2951 | 0.9055 | 0.9245 | -3.10% | 0.0945 |
| hist | F1 | NBA | spread | 90_95 | any_veto | spread_no | 2951 | 0.9055 | 0.9245 | -3.10% | 0.0945 | spread_yes | 2910 | 0.8883 | 0.9242 | -4.91% | 0.1117 |

## Archived-ticket portfolio replay (adding 1–3 cross-game boosters)

- Caps: max 3 boosters/ticket, max 10 uses per booster ticker; boosters must be from a different game event and quoted on the same ET slate before the ticket timestamp.
| boosters | split | n tickets | base surv | mod surv | base med mult | mod med mult | base E[payout]/$1 | mod E[payout]/$1 | base EV/$1 | mod EV/$1 | Δ realized P&L $ | stake $ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| k1 | overall | 183 | 0.0055 | 0.0055 | 218.22 | 247.98 | 1.0023 | 1.0550 | +0.23% | -1.47% | 0.52 | 300.28 |
| k1 | first_half | 91 | 0.0110 | 0.0110 | 182.53 | 214.74 | 1.0047 | 1.1042 | +0.47% | -1.60% | 0.52 | 91.00 |
| k1 | second_half | 92 | 0.0000 | 0.0000 | 250.85 | 295.11 | 1.0000 | 1.0064 | +0.00% | -1.34% | 0.00 | 209.28 |
| k2 | overall | 162 | 0.0062 | 0.0000 | 206.28 | 272.26 | 1.0025 | 1.2019 | +0.25% | -2.34% | -2.93 | 231.72 |
| k2 | first_half | 83 | 0.0120 | 0.0000 | 180.21 | 249.43 | 1.0049 | 1.1377 | +0.49% | -2.48% | -2.93 | 83.00 |
| k2 | second_half | 79 | 0.0000 | 0.0000 | 277.26 | 383.76 | 1.0000 | 1.2693 | +0.00% | -2.18% | 0.00 | 148.72 |
| k3 | overall | 120 | 0.0083 | 0.0000 | 288.13 | 455.84 | 1.0032 | 1.3121 | +0.32% | -3.83% | -2.93 | 175.80 |
| k3 | first_half | 56 | 0.0179 | 0.0000 | 185.12 | 292.35 | 1.0068 | 1.2774 | +0.68% | -3.52% | -2.93 | 56.00 |
| k3 | second_half | 64 | 0.0000 | 0.0000 | 349.16 | 568.55 | 1.0000 | 1.3425 | +0.00% | -4.10% | 0.00 | 119.80 |

- Repricing: `M_mod = M_base × Π(1/booster_ask) × (1-H(n+k))/(1-H(n))` using Exp 335 bucket haircuts `{'1-4': 0.08, '5-8': 0.12, '9-12': 0.1727, '13-17': 0.2485, '18-24': 0.4, '25-28': 0.55, '29+': 0.6651}` (9–12/13–17/29+ from Exp 335; other buckets labelled interpolated estimates). Archived posted multiples by leg bucket are reported in JSON for audit; no nth-root smearing.
- Correlation: same-game pairs mean phi=-0.0363 (n=21150), cross-game same-date pairs mean phi=0.0111 (n=2007). Same-game additions are excluded from the independence claim (0 in replay).

## Pass/fail gate

- EDGE requires beating B1_market_close (F1/F2) and Kalshi mid (F3) OOS on Brier/log-loss, fee-adjusted taker ROI > 0, game- and date-clustered 95% CI lower bounds > 0, BH q <= 0.05, n >= 50. No cell satisfies all conditions.
- DEPLOYABLE FIX requires a significant risk/calibration improvement under the same rules; none survives.
- Verdict: **NO EDGE**. NCAAB F1/F2 are INCONCLUSIVE; F3 has 23 ET dates (gate met=True).

## Artifacts and hygiene

- Script, report, metrics JSON, and compact OOS preds CSV are under `research/freebuff_runs/`. No existing git-tracked report was overwritten; no bets/RFQs/APIs/SQLite/secrets; no git push.
