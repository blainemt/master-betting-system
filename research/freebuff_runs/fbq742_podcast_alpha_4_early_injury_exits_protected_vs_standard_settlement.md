# FBQ-742 — Podcast Alpha #4: Early Injury Exits — Protected vs Standard Settlement Pricing Gap

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

- Run (PT): 2026-12-26T15:59:05.391782-05:00; 95% CIs use B=2000 and p-values use B_p=5000 independent cluster bootstrap resamples (game and ET-date clusters); global cells=51, BH<=0.05=33, Holm<=0.05=29, diagnostic sig+ pass=20, net-routing promotion pass=0.
- `sig+` (table last column) = positive clustered 95% CIs in both gid and ET-date clusters plus BH q<=0.05 and Holm p<=0.05; promotional pass additionally requires a net_routing_edge cell and all coverage/dual-baseline gates.
- Research only: zero API calls, zero SQLite opened, zero live wiring/bets; `translated_main_fair` used=0; exact ceil taker fee `ceil(0.07*p*(1-p)*100)/100`; Nov 28-29 excluded; ET slate_date joins; DNP/scalar excluded.

## 1. Strongest Counterargument First

- **Local *PROT quote coverage is only 4 ET dates** (Dec 21-25 placed legs). The strict 15+ ET-date F3 gate for trading *PROT against STD cannot be certified locally. Verdict is therefore fail-closed to NO EDGE unless PROT quote coverage reaches 15+ dates.
- **PBP-exact 1H-only exit coverage in F3 is 14 ET dates** (Dec 22-25 games have box scores only locally; box-proxy covers 17 ET dates). The PBP-exact F3 subset fails the 15-date coverage gate; box-proxy results are reported separately.
- **Protected only helps YES.** Under the verified Kalshi rule, STD already settles pure DNP to scalar; *PROT adds only 1H-only exit protection (enters 1H, does not enter 2H/OT, misses threshold -> scalar p0). For NO holders, a 1H exit and missed line converts a winning NO into p0_NO, so PROT NO is strictly dominated by STD NO before even considering PROT's wider spread.
- **No historical 2023-26 Kalshi mid exists locally**, so the strict dual-baseline F1/F2 gate (B1_market_close AND Kalshi mid) cannot be certified (same structural gap as FBQ-596/598/600/619/626).

## 2. Data & Coverage Audit

- **Player-game box/PBP panel:** rows=89,122, games=4,149; seasons={'2023-24': 26309, '2024-25': 26231, '2025-26': 26565, '2026-27': 10017}; team-margin NA rate=0.0000; age NA rate=0.0091.
- **PBP coverage:** 2025-26 summary_slim games=1,231 (played player-games=26,565); 2026-27 raw summaries games=342 (played player-games=10,017); clean 1H exits observed: 2025-26=723, 2026-27=217.
- **Box proxy validation vs PBP (2025-26 played):** n=26,565, sensitivity=0.426, precision=0.271, specificity=0.968; box rate=0.0427 vs PBP clean 1H rate=0.0272.
- **Historical F1/F2 panel:** rows=73,146, games=1,284, seasons=['2023-24', '2024-25', '2025-26'], date range=['2023-10-24', '2026-04-12']; real-vig `consensus_main` max |fair-nv_over|=0.000000; hit==over rate=1.0000; translated_main_fair used=0.
- **F3 real Kalshi standard legs:** quote_time_log NBA props=959,160 legs over 19 ET dates (2026-12-03..2026-12-26); settled close panel rows=28,233, tickers=14,126, ET dates=17, games=109; box match rate=0.980; hit vs box stat agreement=0.9996.
- **Paired *PROT vs STD local quotes:** n=506, dates=4 (['2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25']), games=30; observed ask basis=1.70c, fee diff=-0.08c, net surcharge=1.63c.
- **Exp 332 derived context (existing JSON, no API calls):** NBA finalized *PROT markets=60000 over 43 dates; P(void total)=5.182%, P(1H-only prot)=1.173%, P(DNP/scalar)=4.008%, expected 1H value @0.90=1.06c.

## 3. Injury-Exit Identification & Hazard Models

- **PBP 1H-only clean exit definition:** player appears in a Q1/Q2 play, never appears in Q3/Q4/OT, played >0 minutes, personal fouls <6, not ejected, and |score margin at last play| <15. This strips DNP, foul-outs, ejections and blowout benchings; PBP text has no injury tag, so it is a non-foul/non-blowout 1H-exit proxy, validated against Kalshi's own 1.173% 1H-prot void population.
- **Box early-exit proxy (all seasons):** prior min >=15, game min <= min(12, 0.65*prior_min_mean), PF<6, |team final margin|<15. Used for 2023-25 (no local PBP) and for 2026-27 games lacking PBP.
- **Causal pre-tip features:** age, age>=32, contact position, log prior minutes, minutes CV, prior share of games <15 min, prior foul rate per 36, prior-10 early-exit rate, prior-5 early-exit flag, rest days, B2B. No `_actual`, pace_game, or future-information features.

**Fold audit:**

| fold | train seasons | test season | n_train | n_test | games train/test | gid overlap | train base rate | test box rate | test PBP rate |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| F1 | ['2023-24'] | ['2024-25'] | 20,018 | 22,055 | 1162/1231 | 0 | 0.0335 | 0.0393 | 0.000% |
| F2 | ['2023-24', '2024-25'] | ['2025-26'] | 42,073 | 23,008 | 2393/1231 | 0 | 0.0365 | 0.0491 | 2.334% |
| F3 | ['2023-24', '2024-25', '2025-26'] | ['2026-27'] | 65,081 | 2,970 | 3624/153 | 0 | 0.0410 | 0.0684 | 1.886% |
| PBP-26->F3 | 2025-26 PBP | 2026-27 PBP | 23,008 | 2,557 | - | 0 | 0.0233 | 0.0219 | - |

**Hazard coefficients (last fold, standardized logit):** age=+0.045, age_ge32=+0.002, contact_pos=+0.046, log_prior_min=-0.850, min_cv=+0.264, prior_p_min_lt15=-0.705, prior_pf36=+0.003, recent_exit_rate_10=+0.326, recent_exit_5g=+0.405, rest_days_c=+0.072, b2b=-0.087

**Hazard model OOS Brier/log-loss improvement vs constant train base rate (positive = model better):**

| cell | n (g,d) | estimate | gid 95% CI | date 95% CI | p_raw | BH q | Holm p | sig+ |
|---|---:|---:|---|---|---:|---:|---:|---|
| H_BOX_F1|brier_improvement_vs_baserate | 22055 (1231,164) | 0.0025 | [0.0019, 0.0030] | [0.0019, 0.0031] | 0.0004 | 0.0008 | 0.0204 | Y |
| H_BOX_F1|logloss_improvement_vs_baserate | 22055 (1231,164) | 0.0243 | [0.0206, 0.0279] | [0.0206, 0.0280] | 0.0004 | 0.0008 | 0.0204 | Y |
| H_BOX_F2|brier_improvement_vs_baserate | 23008 (1231,165) | 0.0045 | [0.0038, 0.0053] | [0.0037, 0.0053] | 0.0004 | 0.0008 | 0.0204 | Y |
| H_BOX_F2|logloss_improvement_vs_baserate | 23008 (1231,165) | 0.0352 | [0.0311, 0.0395] | [0.0309, 0.0399] | 0.0004 | 0.0008 | 0.0204 | Y |
| H_BOX_F2_VS_PBP|brier_improvement_vs_baserate | 23008 (1231,165) | -0.0017 | [-0.0021, -0.0012] | [-0.0021, -0.0013] | 0.0004 | 0.0008 | 0.0204 | N |
| H_BOX_F2_VS_PBP|logloss_improvement_vs_baserate | 23008 (1231,165) | 0.0005 | [-0.0019, 0.0029] | [-0.0019, 0.0031] | 0.6995 | 0.8493 | 1.0000 | N |
| H_BOX_F3|brier_improvement_vs_baserate | 2970 (153,23) | 0.0066 | [0.0035, 0.0098] | [0.0034, 0.0100] | 0.0008 | 0.0014 | 0.0204 | Y |
| H_BOX_F3|logloss_improvement_vs_baserate | 2970 (153,23) | 0.0463 | [0.0327, 0.0613] | [0.0332, 0.0601] | 0.0004 | 0.0008 | 0.0204 | Y |
| H_BOX_F3_VS_PBP|brier_improvement_vs_baserate | 2557 (132,20) | -0.0044 | [-0.0062, -0.0025] | [-0.0059, -0.0029] | 0.0004 | 0.0008 | 0.0204 | N |
| H_BOX_F3_VS_PBP|logloss_improvement_vs_baserate | 2557 (132,20) | -0.0069 | [-0.0151, 0.0014] | [-0.0135, 0.0005] | 0.1060 | 0.1422 | 1.0000 | N |
| H_PBP26_F3|brier_improvement_vs_baserate | 2557 (132,20) | 0.0003 | [-0.0000, 0.0008] | [-0.0001, 0.0008] | 0.0984 | 0.1384 | 1.0000 | N |
| H_PBP26_F3|logloss_improvement_vs_baserate | 2557 (132,20) | 0.0057 | [0.0010, 0.0107] | [0.0010, 0.0107] | 0.0212 | 0.0328 | 0.4027 | N |
| CREATIVE_C1_AGE_CONTACT_F3_PBP_BRIER | 2557 (132,20) | -0.0000 | [-0.0001, 0.0000] | [-0.0001, 0.0000] | 0.3675 | 0.4686 | 1.0000 | N |
| CREATIVE_C2_RECENT_EXIT_F3_PBP_BRIER | 2557 (132,20) | -0.0000 | [-0.0000, 0.0000] | [-0.0000, 0.0000] | 0.7890 | 0.9146 | 1.0000 | N |
| CREATIVE_C3_FATIGUE_LOAD_F3_PBP_BRIER | 2557 (132,20) | 0.0000 | [-0.0000, 0.0000] | [-0.0000, 0.0000] | 0.4543 | 0.5651 | 1.0000 | N |

## 4. F1/F2 Protected vs Standard Settlement Differential (real-vig consensus_main)

- All F1/F2 values are per YES leg in cents: realized protected delta = `p0 * I(early_exit & miss)`, with p0 = real-vig consensus_main fair. Protected only pays on a missed line; rows whose line was already cleared before exit get zero. These are gross protected values and do NOT subtract a *PROT surcharge (no historical 2023-26 *PROT quotes exist locally), so they are not net-routing promotion cells.

| cell | n (g,d) | estimate | gid 95% CI | date 95% CI | p_raw | BH q | Holm p | sig+ |
|---|---:|---:|---|---|---:|---:|---:|---|
| F1_BOX_ALL_YES | 25016 (435,161) | 0.8587 | [0.7067, 1.0209] | [0.6990, 1.0436] | 0.0004 | 0.0008 | 0.0204 | Y |
| F1_BOX_C1_AGE_CONTACT | 1386 (266,145) | 0.6935 | [0.1735, 1.3033] | [0.1993, 1.2758] | 0.0072 | 0.0115 | 0.1440 | N |
| F1_BOX_C2_RECENT_EXIT | 2129 (319,147) | 3.1250 | [2.1496, 4.1989] | [2.1790, 4.1757] | 0.0004 | 0.0008 | 0.0204 | Y |
| F1_BOX_C3_FATIGUE | 371 (60,45) | 0.0000 | [0.0000, 0.0000] | [0.0000, 0.0000] | 1.0000 | 1.0000 | 1.0000 | N |
| F2_BOX_ALL_YES | 23548 (428,159) | 0.9337 | [0.7725, 1.1023] | [0.7682, 1.1139] | 0.0004 | 0.0008 | 0.0204 | Y |
| F2_BOX_C1_AGE_CONTACT | 1220 (226,137) | 1.2839 | [0.6296, 2.1002] | [0.5801, 2.0580] | 0.0004 | 0.0008 | 0.0204 | Y |
| F2_BOX_C2_RECENT_EXIT | 1857 (305,148) | 3.0754 | [2.1137, 4.1942] | [2.1885, 4.1173] | 0.0004 | 0.0008 | 0.0204 | Y |
| F2_BOX_C3_FATIGUE | 289 (54,46) | 0.0000 | [0.0000, 0.0000] | [0.0000, 0.0000] | 1.0000 | 1.0000 | 1.0000 | N |
| F2_BOX_HIGH_HAZARD | 1055 (223,125) | 3.9754 | [2.5852, 5.4327] | [2.6651, 5.4855] | 0.0004 | 0.0008 | 0.0204 | Y |
| F2_PBP_ALL_YES | 22802 (428,159) | 0.6089 | [0.4788, 0.7564] | [0.4724, 0.7521] | 0.0004 | 0.0008 | 0.0204 | Y |
| F2_PBP_C1_AGE_CONTACT | 1220 (226,137) | 0.8423 | [0.2720, 1.5355] | [0.2641, 1.5575] | 0.0032 | 0.0054 | 0.0704 | N |
| F2_PBP_C2_RECENT_EXIT | 1857 (305,148) | 1.2461 | [0.5823, 2.0059] | [0.5854, 2.0149] | 0.0004 | 0.0008 | 0.0204 | Y |
| F2_PBP_C3_FATIGUE | 289 (54,46) | 0.0000 | [0.0000, 0.0000] | [0.0000, 0.0000] | 1.0000 | 1.0000 | 1.0000 | N |
| F2_PBP_HIGH_HAZARD | 1055 (223,125) | 1.7400 | [0.8246, 2.8742] | [0.8371, 2.8099] | 0.0004 | 0.0008 | 0.0204 | Y |

## 5. F3 Real Kalshi Standard Legs — Protected vs Standard Settlement Payoffs

- All F3 values are per side leg in cents. Box-proxy panel: 17 ET dates, 14,126 tickers; PBP-exact panel: 14 ET dates.
- YES triggers (1H/non-foul/non-blowout box proxy & miss): 196 / 14,126 tickers = 1.388%; PBP-exact clean triggers: 118 / PBP-covered tickers = 0.836%.
- Observed local *PROT - STD net ask surcharge (all paired, incl. exact ceil fee diff): 1.63c; 0.80-0.95 band: 1.70c. Observed mean PROT spread=4.90c vs STD spread=2.29c.

| cell | n (g,d) | estimate | gid 95% CI | date 95% CI | p_raw | BH q | Holm p | sig+ |
|---|---:|---:|---|---|---:|---:|---:|---|
| F3_BOX_ALL_YES | 14118 (109,17) | 0.4337 | [0.2428, 0.6569] | [0.2432, 0.6757] | 0.0004 | 0.0008 | 0.0204 | Y |
| F3_BOX_C1_AGE_CONTACT | 822 (63,17) | 0.1101 | [0.0000, 0.3433] | [0.0000, 0.3970] | 0.7307 | 0.8666 | 1.0000 | N |
| F3_BOX_C2_RECENT_EXIT | 480 (45,15) | 0.7729 | [0.0950, 1.8273] | [0.0000, 1.6646] | 0.0764 | 0.1146 | 1.0000 | N |
| F3_BOX_C3_FATIGUE | 186 (10,4) | 0.0000 | [0.0000, 0.0000] | [0.0000, 0.0000] | 1.0000 | 1.0000 | 1.0000 | N |
| F3_BOX_Q_FLAG | 260 (18,12) | 0.0000 | [0.0000, 0.0000] | [0.0000, 0.0000] | 1.0000 | 1.0000 | 1.0000 | N |
| F3_BOX_HIGH_HAZARD | 195 (25,14) | 0.9256 | [0.0000, 1.9859] | [0.0000, 1.8478] | 0.0824 | 0.1200 | 1.0000 | N |
| F3_PBP_ALL_YES | 11182 (86,14) | 0.3456 | [0.1433, 0.5746] | [0.1212, 0.6477] | 0.0008 | 0.0014 | 0.0204 | Y |
| F3_PBP_HIGH_HAZARD | 63 (8,5) | 0.0000 | [0.0000, 0.0000] | [0.0000, 0.0000] | 1.0000 | 1.0000 | 1.0000 | N |
| F3_PBP_Q_FLAG | 189 (13,9) | 0.0000 | [0.0000, 0.0000] | [0.0000, 0.0000] | 1.0000 | 1.0000 | 1.0000 | N |
| F3_BOX_ALL_NO | 14115 (109,17) | -0.4352 | [-0.6736, -0.2336] | [-0.6631, -0.2588] | 0.0004 | 0.0008 | 0.0204 | N |
| F3_Q_FLAG_HAZARD_RATE_DIFF_PBP | 11182 (86,14) | -0.0117 | [-0.0186, -0.0057] | [-0.0206, -0.0041] | 0.0004 | 0.0008 | 0.0204 | N |
| F3_NET_EDGE_BOX_ALL | 14118 (109,17) | -1.1928 | [-1.3917, -0.9759] | [-1.3683, -0.9520] | 0.0004 | 0.0008 | 0.0204 | N |
| F3_NET_EDGE_BOX_C1_AGE_CONTACT | 822 (63,17) | -1.5164 | [-1.6265, -1.2734] | [-1.6265, -1.2386] | 0.0004 | 0.0008 | 0.0204 | N |
| F3_NET_EDGE_BOX_C2_RECENT_EXIT | 480 (45,15) | -0.8536 | [-1.5354, 0.2619] | [-1.6265, 0.0668] | 0.1004 | 0.1384 | 1.0000 | N |
| F3_NET_EDGE_BOX_C3_FATIGUE | 186 (10,4) | -1.6265 | [-1.6265, -1.6265] | [-1.6265, -1.6265] | 0.0004 | 0.0008 | 0.0204 | N |
| F3_NET_EDGE_BOX_Q_FLAG | 260 (18,12) | -1.6265 | [-1.6265, -1.6265] | [-1.6265, -1.6265] | 0.0004 | 0.0008 | 0.0204 | N |
| F3_NET_EDGE_BOX_HIGH_HAZARD | 195 (25,14) | -0.7008 | [-1.6265, 0.4934] | [-1.6265, 0.2709] | 0.1964 | 0.2568 | 1.0000 | N |
| F3_NET_EDGE_PBP_ALL | 11182 (86,14) | -1.2809 | [-1.4800, -1.0306] | [-1.5094, -0.9703] | 0.0004 | 0.0008 | 0.0204 | N |

**Sample F3 box-proxy YES triggers (missed threshold):**

| date | ticker | player | line | stat | min | PF | prior min | p0 YES |
|---|---|---|---:|---:|---:|---:|---:|---:|
| 2026-12-04 | KXNBA3PT-26DEC04PHIATL-ATLLDORT0-3 | Luguentz Dort | 2.5 | 1.0 | 4.0 | 0.0 | 28.0 | 0.275 |
| 2026-12-04 | KXNBA3PT-26DEC04PHIATL-ATLLDORT0-4 | Luguentz Dort | 3.5 | 1.0 | 4.0 | 0.0 | 28.0 | 0.110 |
| 2026-12-04 | KXNBA3PT-26DEC04PHIATL-ATLLDORT0-5 | Luguentz Dort | 4.5 | 1.0 | 4.0 | 0.0 | 28.0 | 0.040 |
| 2026-12-04 | KXNBA3PT-26DEC04SASDAL-DALNMARSHALL3-2 | Naji Marshall | 1.5 | 0.0 | 5.0 | 1.0 | 25.5 | 0.215 |
| 2026-12-04 | KXNBA3PT-26DEC04SASDAL-DALNMARSHALL3-3 | Naji Marshall | 2.5 | 0.0 | 5.0 | 1.0 | 25.5 | 0.070 |
| 2026-12-06 | KXNBA3PT-26DEC06LALOKC-OKCBSTIRTZ14-5 | Bennett Stirtz | 4.5 | 4.0 | 10.0 | 0.0 | 19.7 | 0.035 |
| 2026-12-06 | KXNBA3PT-26DEC06SACDEN-SACESHARP34-1 | Emanuel Sharp | 0.5 | 0.0 | 9.0 | 0.0 | 17.8 | 0.795 |
| 2026-12-06 | KXNBA3PT-26DEC06SACDEN-SACESHARP34-3 | Emanuel Sharp | 2.5 | 0.0 | 9.0 | 0.0 | 17.8 | 0.275 |
| 2026-12-06 | KXNBA3PT-26DEC06SACDEN-SACESHARP34-4 | Emanuel Sharp | 3.5 | 0.0 | 9.0 | 0.0 | 17.8 | 0.115 |
| 2026-12-07 | KXNBA3PT-26DEC07GSWNOP-GSWAHORFORD20-2 | Al Horford | 1.5 | 0.0 | 7.0 | 1.0 | 24.9 | 0.310 |

## 6. Paired *PROT vs STD Quote Basis

- Local placed NBA *PROT legs=524; paired with causal STD twin snapshot (latest at/before placement, else earliest after): n=506 over 4 dates.
- These quotes show the wide *PROT spread is the dominant cost; the 1H-protection break-even is about 1.0c at p0~0.90 (Exp 332: 1.173% void rate x 0.90), below observed ask surcharge.

| cell | n (g,d) | estimate | gid 95% CI | date 95% CI | p_raw | BH q | Holm p | sig+ |
|---|---:|---:|---|---|---:|---:|---:|---|
| A01_PAIRED_ASK_BASIS_ALL | 506 (30,4) | 0.0170 | [0.0132, 0.0233] | [0.0127, 0.0347] | 0.0004 | 0.0008 | 0.0204 | Y |
| A02_PAIRED_ASK_BASIS_80_95 | 418 (30,4) | 0.0179 | [0.0135, 0.0246] | [0.0119, 0.0384] | 0.0004 | 0.0008 | 0.0204 | Y |
| A03_PAIRED_MID_BASIS_80_95 | 418 (30,4) | 0.0053 | [0.0007, 0.0135] | [0.0015, 0.0288] | 0.0036 | 0.0059 | 0.0756 | N |
| A04_PAIRED_NET_ROUTING_BASIS_80_95 | 418 (30,4) | 0.0170 | [0.0128, 0.0232] | [0.0115, 0.0366] | 0.0004 | 0.0008 | 0.0204 | Y |

## 7. Creative Variable Expansion (walk-forward OOS)

- **C1_age_contact:** age >=32 and frontcourt/forward contact position (C/F/PF/SF).
- **C2_recent_exit:** any prior-5-game box-proxy early exit (soft-tissue/recurrence proxy).
- **C3_fatigue_load:** prior-3-game minutes / season prior mean >1.05 AND rest_days <=1 AND age >=28.
- Tested as slices in F1/F2/F3 settlement cells and as incremental predictors over the base hazard model on F3 PBP labels (zero refit), all under global BH + Holm.

## 8. Maker Fill-Conditional Diagnostic (Guardrail 3)

- available=True, shadow rows=9989, shadow dates=10 (<15), NBA props rows=5536, PROT rows in shadow cache=0; maker_claim_allowed=False.
- PROT series are absent from shadow_sim; fill-conditional maker results are STD-only diagnostic; shadow dates < 15 → no maker ROI claim.

## 9. Multiplicity, Dual-Baseline & Verdict

- Global formal cells=51: BH<=0.05=33, Holm<=0.05=29, diagnostic sig+ pass=20, net-routing promotion pass=0.
- `sig+` is a diagnostic significance flag (positive CIs + BH/Holm), not a promotion pass; net_routing_edge promotion pass=0.
- Coverage gates: standard F3 quote dates=17 (ok=True); PBP-exact F3 dates=14 (ok=False); box-proxy F3 dates=17; *PROT paired quote dates=4 (ok=False).
- Dual-baseline certifiable=False (no historical 2023-26 Kalshi mid); hist pass F1/F2 cannot be certified. Injury exits observed=940 (>=100 ok=True).

**Verdict: NO EDGE** — local *PROT quote coverage is 4 ET dates (<15 gate); PBP-exact 1H-exit coverage is 14 ET dates (<15 gate); historical 2023-26 Kalshi mid missing locally, so strict dual-baseline F1/F2 gate cannot be certified; no net-routing slice makes *PROT strictly beat STD after observed surcharge + exact ceil fees.

If a high-exit-hazard slice had beaten the *PROT surcharge, the missing 15+ ET-date *PROT quote coverage and dual-baseline gate would still fail closed. Observed evidence confirms the STD-always routing guardrail: *PROT only helps a narrow 1H-exit-and-miss event (Kalshi's own settled 1H-prot void rate is 1.173%), while the *PROT ask surcharge is ~1.7-1.9c and *PROT NO is structurally dominated.

## 10. Frozen Evaluator & Artifacts

- frozen_evaluator ran=True n=28228 metrics={'n': 28228, 'brier': 0.13886095984705474, 'brier_model': 0.13886095984705474, 'brier_market': 0.1347977150347173, 'brier_skill_vs_market': -0.030143276622240478, 'log_loss': 0.44333873327723344, 'ece_10bin': 0.018863117941148103, 'roi_pre_fee': -0.0478652203095796, 'roi_post_fee': -0.08395532938852375, 'hit_rate': 0.4997874450899816, 'p_value_roi_post_fee_le0': 1.0} blind_recompute={'result': 'REPRO_OK_NO_EDGE', 'label_sanity': 'OK', 'label_sanity_code': None, 'label_check': {'label_sanity': 'OK', 'label_sanity_code': None, 'promotion': None, 'n': 28228, 'checked': True, 'corr': 0.6791449441814615, 'brier': 0.1347977150347173, 'brier_inverse': 0.5913607021397195, 'std_p_mkt': 0.3361367524440003, 'diagnostic': 'label sanity OK: n=28228, corr(p_mkt, y)=0.679145, brier(p_mkt, y)=0.134798, brier(1 - p_mkt, y)=0.591361', 'groups': []}, 'reproduction_ok': True, 'promotion_edge': 'FAIL', 'brier_skill_vs_market': -0.030143276622240478, 'tol': 0.01, 'n_recomputed': 28228, 'split': {'status': 'CLEAN', 'checks': ['dates parseable (2026-12-03 .. 2026-12-25)']}, 'comparisons': [{'claim_path': 'n', 'metric': 'n', 'claimed_raw': 28228, 'claimed': 28228.0, 'units': 'count', 'recomputed': 28228, 'diff': 0.0, 'status': 'MATCH'}, {'claim_path': 'brier', 'metric': 'brier', 'claimed_raw': 0.13886095984705474, 'claimed': 0.13886095984705474, 'units': 'fraction', 'recomputed': 0.13886095984705474, 'diff': 0.0, 'status': 'MATCH'}, {'claim_path': 'log_loss', 'metric': 'log_loss', 'claimed_raw': 0.44333873327723344, 'claimed': 0.44333873327723344, 'units': 'fraction', 'recomputed': 0.44333873327723344, 'diff': 0.0, 'status': 'MATCH'}, {'claim_path': 'roi_post_fee', 'metric': 'roi_post_fee', 'claimed_raw': -0.08395532938852375, 'claimed': -0.08395532938852375, 'units': 'fraction', 'recomputed': -0.08395532938852375, 'diff': 0.0, 'status': 'MATCH'}], 'blocks': [], 'notes': ["split column 'split' has no recognizable train/test labels (labels seen: f3)"], 'edge_notes': ['brier_skill_vs_market -0.03014328 <= 0: claims reproduce but the model does not beat the market price on Brier; not promotable'], 'recomputed': {'harness_version': 'frozen_evaluator/1.0.1', 'n': 28228, 'columns_used': {'date': 'date', 'outcome': 'outcome', 'p_market': 'p_market', 'p_model': 'p_model', 'split': 'split', 'group': 'gid'}, 'hit_rate': 0.4997874450899816, 'hit_rate_wilson95': [0.49395505854668437, 0.5056198894772513], 'prob_source': 'p_model', 'n_prob': 28228, 'brier': 0.13886095984705474, 'log_loss': 0.44333873327723344, 'ece_10bin': 0.018863117941148103, 'brier_model': 0.13886095984705474, 'brier_market': 0.1347977150347173, 'brier_skill_vs_market': -0.030143276622240478, 'log_loss_market': 0.43176604503847665, 'stake': 'flat_$1', 'liquidity_default': 'taker', 'fee_series_default': 'standard', 'n_priced': 28228, 'fees_total_usd': 1112.1200000000001, 'capital_pre_fee_usd': 28228.0, 'pnl_pre_fee_usd': -1351.1394388988128, 'pnl_post_fee_usd': -2463.2594388988136, 'roi_pre_fee': -0.0478652203095796, 'roi_post_fee': -0.08395532938852375, 'roi_one_contract_pre_fee': -0.01916821181739621, 'roi_one_contract_post_fee': -0.046507431335085614, 'roi_post_fee_boot95_row': [-0.103176856644839, -0.06466737328290739], 'p_value_roi_post_fee_le0_row': 1.0, 'roi_post_fee_boot95_cluster': [-0.1032112778590994, -0.06434988947832478], 'cluster_col': 'gid', 'n_clusters': 109, 'n_effective_cluster': 107.51855134259884, 'p_value_roi_post_fee_le0': 1.0, 'dates_unparseable': 0, 'date_min': '2026-12-03 00:00:00+00:00', 'date_max': '2026-12-25 00:00:00+00:00', 'dropped_rows': {'outcome_missing': 0, 'price_invalid': 0}}, 'harness_version': 'frozen_evaluator/1.0.1'}.
- Temp frozen-eval files deleted=True; non-winner `_preds.csv` retained=False (deleted per disk hygiene when verdict is not EDGE/DEPLOYABLE FIX).
- Artifacts: `fbq742_podcast_alpha_4_early_injury_exits_protected_vs_standard_settlement.py`, `fbq742_podcast_alpha_4_early_injury_exits_protected_vs_standard_settlement.json`, `fbq742_podcast_alpha_4_early_injury_exits_protected_vs_standard_settlement.md`, 5-line append to `MASTER_FINDINGS.md`.
- Zero SQLite opened/written; zero API calls; zero live wiring/bets/secrets; no git commit/push.
