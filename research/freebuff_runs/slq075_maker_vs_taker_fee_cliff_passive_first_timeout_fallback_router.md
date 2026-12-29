# SLQ-075 - Fixed-selection maker-vs-taker fee-cliff execution router

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False); **confidence: low**

## Strongest counterargument tested head-on
Outside Z3 (35-65c), resting passive orders have no 1c fee advantage (Z1/Z5) and suffer adverse selection: they fill preferentially on losing legs that drift down while missing winning legs that drift up. Even inside Z3, once missed-winner opportunity cost (R1) or timeout adverse-chase slippage (R2/R3) is charged on the full 18-ET-date panel, R2/R3 fail to beat R0 immediate taker after clustered CIs and BH+Holm correction. The data below tests this directly.

## Method & guardrails
- F3 real Kalshi quote panel (NBA/NCAAB/NHL, no zero-vig/translated_main_fair, ET slate_date from UTC, Nov 28-29 excluded, DNP/scalar/void excluded): global settled valid legs=61,868 over 20 ET dates (2026-12-03..2026-12-25); main trajectory panel legs=57,416 over 18 ET dates (2026-12-03..2026-12-25), games=849.
- Coverage gate (>=15 ET dates, >=23k legs): pass=True; translated_main_fair rows used=0; exact taker fee ceil(0.07*p*(1-p)*100)/100, exact maker fee ceil(0.0175*p*(1-p)*100)/100.
- Entry selection fixed: nearest snapshot to T-60m inside T-90m..T-30m (entry legs=57,786; 370 legs had no future pre-tip quote and are excluded from the paired trajectory panel). Trajectory cadence is ~30 min, so 97.8% of legs have exactly ONE future pre-tip snapshot (f1 only=56,138 of 57,416; 2 snapshots=1,278). This bounds R2 timeout resolution: W=15m usually crosses at the next ~T-30m snapshot, W=30m uses that snapshot as the passive/fill-or-cross decision point, and W=60m is eligible only when entry is at T>=65m (174 legs with a future pre-tip snapshot).
- Passive fill rules: primary `ask <= L` (bounded touch), conservative queue-priority haircut `ask <= L - 1c` (needs one cent through the limit), optimistic sensitivity `ask <= L + 1c`. Limit L=bid or passive-capped bid+1c=min(bid+1c, ask-1c).
- Routers: R0 immediate taker; R1 passive-only (bid or bid+1c until T-5m, unfilled=no position); R2 passive-first-then-cross at bid+1c for W in {15,30,60}m (cross observed pre-tip ask at/after timeout as taker; 100% completion among eligible legs); R3 regime-gated hybrid (Z1/Z5/tight<=1c/high-velocity -> R0; Z3 wide-spread calm-book -> R2 or R1).
- Inference: paired game- and ET-date-clustered bootstrap (B=2000, 95% CIs); 5-day circular block bootstrap for multi-slate wealth paths; BH and Holm applied across the FULL tested grid; n_days<14 or n<30 flagged TOO SHORT.
- Walk-forward: no model fitting; rules predeclared; velocity terciles use causal trailing 120-minute window and walk-forward thresholds from strictly earlier ET dates only; zero evaluation on Nov 28-29.

## Router summary (ALL eligible legs, primary `ask <= L` fill rule)
| router | n | n_fill | completion | fill_rate | portfolio ROI | passive-fill ROI | dROI vs R0 | CI_gid dROI | all-in delta c (completed) | adverse gap pp | BH q | Holm p |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R0_immediate_taker | 57416 | 57416 | 1.0000 | 1.0000 | -0.1077 | -0.1077 | baseline |  | 0.000 | NA |  |  |
| R1_passive_bid | 57416 | 3565 | 0.0621 | 0.0621 | -0.0077 | -0.1234 | 0.1001 | [0.0844, 0.1151] | 1.983 | -4.50 | 0.0037 | 1.0000 |
| R1_passive_bid1c | 57416 | 7072 | 0.1232 | 0.1232 | -0.0145 | -0.1177 | 0.0933 | [0.0789, 0.1077] | 1.700 | -4.16 | 0.0037 | 1.0000 |
| R2_W15_passive_bid1c | 57416 | 61 | 1.0000 | 0.0011 | -0.1094 | -0.4236 | -0.0016 | [-0.0033, 0.0001] | -0.069 | -9.03 | 0.2349 | 1.0000 |
| R2_W30_passive_bid1c | 57414 | 3096 | 1.0000 | 0.0539 | -0.1092 | -0.1211 | -0.0014 | [-0.0032, 0.0002] | -0.057 | -4.34 | 0.3129 | 1.0000 |
| R2_W60_passive_bid1c | 174 | 38 | 1.0000 | 0.2184 | -0.3884 | -0.3687 | 0.0006 | [-0.0039, 0.0038] | 0.121 | 3.37 | 1.0000 | 1.0000 |
| R3_A_Z3_sp3_velmid_R2W30 | 57416 | 57255 | 1.0000 | 0.9972 | -0.1076 | -0.1075 | 0.0001 | [-0.0000, 0.0004] | 0.007 | 10.28 | 0.2262 | 1.0000 |
| R3_B_Z3_sp3_velmid_R1bid1c | 57416 | 57262 | 0.9973 | 0.9973 | -0.1072 | -0.1075 | 0.0006 | [0.0001, 0.0010] | 0.002 | 10.42 | 0.0662 | 1.0000 |
| R3_C_Z3_sp2_velmid_R2W30 | 57416 | 56888 | 1.0000 | 0.9908 | -0.1076 | -0.1080 | 0.0002 | [0.0000, 0.0004] | 0.010 | 3.25 | 0.0099 | 1.0000 |
| R3_D_Z3_sp3_vellow_R2W30 | 57416 | 57302 | 1.0000 | 0.9980 | -0.1076 | -0.1075 | 0.0001 | [-0.0000, 0.0004] | 0.006 | 11.43 | 0.3674 | 1.0000 |

Reading note: R1 unfilled legs carry ROI=0 (no position), so its positive dROI vs R0 comes from SKIPPING ~88-94% of a negative-EV candidate book (idle capital), NOT from fee-cliff execution savings. Its passive-fill ROI (deployed capital) is still negative. R2/R3 complete ~100% of eligible legs, so their dROI is the clean execution-router comparison. Adverse gap = E[y | passive fill] - E[y | unfilled] (pp); negative = adverse selection.

## Fee-cliff verification by entry-ask zone
| zone | n | mean ask c | mean spread c | taker fee c | maker@bid c | maker@bid1c c | fee diff bid c | fee diff bid1c c | share diff>=1c (bid) |
|---|---|---|---|---|---|---|---|---|---|
| Z1 | 19070 | 11.9 | 2.06 | 1.170 | 1.000 | 1.000 | 0.170 | 0.170 | 0.170 |
| Z2 | 7346 | 27.2 | 1.84 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| Z3 | 3900 | 48.4 | 1.97 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| Z4 | 6704 | 72.8 | 1.75 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| Z5 | 20396 | 89.6 | 2.29 | 1.140 | 1.000 | 1.000 | 0.140 | 0.140 | 0.140 |

- Exact ceil fee equality boundary: prices with equal 1c fee = [0.17, 0.83] (low side <= 0.17, high side >= 0.83). Exact ceil boundary is P<=0.17 and P>=0.83 (parent XRES-038 text said ~0.22/~0.78; exact schedule is tighter). Empirically, 17% of Z1 legs and 14% of Z5 legs still carry a 1c taker-minus-maker fee diff; Z2-Z4 carry 1c on 100% of legs.

## Paired execution-cost results by price zone (dROI vs R0, primary rule)
| router | zone | n | fill | ROI router | ROI R0 | dROI | CI_gid | BH q | Holm p | allin d c | adv gap pp | status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R1_passive_bid | Z1 | 19070 | 0.047 | -0.0129 | -0.2220 | 0.2091 | [0.1643, 0.2594] | 0.0037 | 1.0000 | 1.52 | 0.1 | OK |
| R1_passive_bid | Z2 | 7346 | 0.091 | -0.0172 | -0.1528 | 0.1356 | [0.0998, 0.1716] | 0.0037 | 1.0000 | 2.29 | -3.0 | OK |
| R1_passive_bid | Z3 | 3900 | 0.142 | -0.0102 | -0.0674 | 0.0573 | [0.0356, 0.0781] | 0.0037 | 1.0000 | 2.40 | -2.4 | OK |
| R1_passive_bid | Z4 | 6704 | 0.096 | -0.0033 | -0.0174 | 0.0141 | [-0.0006, 0.0287] | 0.1580 | 1.0000 | 2.33 | -4.2 | OK |
| R1_passive_bid | Z5 | 20396 | 0.040 | -0.0003 | -0.0221 | 0.0218 | [0.0155, 0.0279] | 0.0037 | 1.0000 | 1.68 | -3.1 | OK |
| R1_passive_bid1c | Z1 | 19070 | 0.110 | -0.0266 | -0.2220 | 0.1954 | [0.1484, 0.2413] | 0.0037 | 1.0000 | 1.36 | -0.3 | OK |
| R1_passive_bid1c | Z2 | 7346 | 0.159 | -0.0262 | -0.1528 | 0.1266 | [0.0913, 0.1595] | 0.0037 | 1.0000 | 2.14 | -2.5 | OK |
| R1_passive_bid1c | Z3 | 3900 | 0.200 | -0.0172 | -0.0674 | 0.0502 | [0.0282, 0.0726] | 0.0037 | 1.0000 | 2.21 | -3.3 | OK |
| R1_passive_bid1c | Z4 | 6704 | 0.152 | -0.0051 | -0.0174 | 0.0123 | [-0.0016, 0.0264] | 0.1932 | 1.0000 | 2.14 | -3.8 | OK |
| R1_passive_bid1c | Z5 | 20396 | 0.098 | -0.0015 | -0.0221 | 0.0206 | [0.0148, 0.0262] | 0.0037 | 1.0000 | 1.38 | -2.3 | OK |
| R2_W15_passive_bid1c | Z1 | 19070 | 0.001 | -0.2239 | -0.2220 | -0.0019 | [-0.0061, 0.0024] | 0.7761 | 1.0000 | -0.05 | -10.6 | OK |
| R2_W15_passive_bid1c | Z2 | 7346 | 0.001 | -0.1562 | -0.1528 | -0.0034 | [-0.0056, -0.0012] | 0.0184 | 1.0000 | -0.10 | -6.6 | OK |
| R2_W15_passive_bid1c | Z3 | 3900 | 0.002 | -0.0669 | -0.0674 | 0.0005 | [-0.0029, 0.0052] | 1.0000 | 1.0000 | 0.14 | 2.7 | OK |
| R2_W15_passive_bid1c | Z4 | 6704 | 0.001 | -0.0198 | -0.0174 | -0.0024 | [-0.0036, -0.0013] | 0.0037 | 1.0000 | -0.16 | -11.0 | OK |
| R2_W15_passive_bid1c | Z5 | 20396 | 0.001 | -0.0230 | -0.0221 | -0.0009 | [-0.0016, -0.0000] | 0.3178 | 1.0000 | -0.09 | -17.3 | OK |
| R2_W30_passive_bid1c | Z1 | 19069 | 0.050 | -0.2240 | -0.2220 | -0.0020 | [-0.0063, 0.0023] | 0.7139 | 1.0000 | -0.05 | -0.8 | OK |
| R2_W30_passive_bid1c | Z2 | 7346 | 0.073 | -0.1548 | -0.1528 | -0.0021 | [-0.0046, 0.0004] | 0.2134 | 1.0000 | -0.05 | -2.5 | OK |
| R2_W30_passive_bid1c | Z3 | 3900 | 0.083 | -0.0667 | -0.0674 | 0.0007 | [-0.0022, 0.0046] | 1.0000 | 1.0000 | 0.17 | -0.8 | OK |
| R2_W30_passive_bid1c | Z4 | 6704 | 0.064 | -0.0194 | -0.0174 | -0.0020 | [-0.0032, -0.0009] | 0.0099 | 1.0000 | -0.13 | -4.2 | OK |
| R2_W30_passive_bid1c | Z5 | 20395 | 0.042 | -0.0230 | -0.0221 | -0.0009 | [-0.0016, -0.0000] | 0.3069 | 1.0000 | -0.09 | -0.9 | OK |
| R3_A_Z3_sp3_velmid_R2W30 | Z1 | 19070 | 1.000 | -0.2220 | -0.2220 | 0.0000 | [0.0000, 0.0000] | 1.0000 | 1.0000 | 0.00 | NA | OK |
| R3_A_Z3_sp3_velmid_R2W30 | Z2 | 7346 | 1.000 | -0.1528 | -0.1528 | 0.0000 | [0.0000, 0.0000] | 1.0000 | 1.0000 | 0.00 | NA | OK |
| R3_A_Z3_sp3_velmid_R2W30 | Z3 | 3900 | 0.959 | -0.0655 | -0.0674 | 0.0019 | [-0.0002, 0.0053] | 0.2438 | 1.0000 | 0.10 | 7.9 | OK |
| R3_A_Z3_sp3_velmid_R2W30 | Z4 | 6704 | 1.000 | -0.0174 | -0.0174 | 0.0000 | [0.0000, 0.0000] | 1.0000 | 1.0000 | 0.00 | NA | OK |
| R3_A_Z3_sp3_velmid_R2W30 | Z5 | 20396 | 1.000 | -0.0221 | -0.0221 | 0.0000 | [0.0000, 0.0000] | 1.0000 | 1.0000 | 0.00 | NA | OK |

## Spread-tier and velocity-tercile results (dROI vs R0)
| router | stratum | n | fill | ROI router | ROI R0 | dROI | CI_gid | BH q | Holm p | adv gap pp | status |
|---|---|---|---|---|---|---|---|---|---|---|---|
| R1_passive_bid1c | SPREAD|1-2c | 44468 | 0.143 | -0.0179 | -0.0905 | 0.0726 | [0.0575, 0.0869] | 0.0037 | 1.0000 | -4.8 | OK |
| R1_passive_bid1c | SPREAD|3-4c | 10368 | 0.065 | -0.0036 | -0.1499 | 0.1463 | [0.1126, 0.1786] | 0.0037 | 1.0000 | 0.2 | OK |
| R1_passive_bid1c | SPREAD|>=5c | 2580 | 0.022 | 0.0007 | -0.2351 | 0.2357 | [0.1752, 0.2895] | 0.0037 | 1.0000 | 0.9 | OK |
| R1_passive_bid1c | VEL|low | 23150 | 0.108 | -0.0149 | -0.1194 | 0.1045 | [0.0854, 0.1249] | 0.0037 | 1.0000 | -4.9 | OK |
| R1_passive_bid1c | VEL|mid | 14858 | 0.133 | -0.0124 | -0.0951 | 0.0827 | [0.0559, 0.1077] | 0.0037 | 1.0000 | -3.4 | OK |
| R1_passive_bid1c | VEL|high | 19408 | 0.134 | -0.0157 | -0.1036 | 0.0879 | [0.0660, 0.1093] | 0.0037 | 1.0000 | -4.0 | OK |
| R2_W30_passive_bid1c | SPREAD|1-2c | 44468 | 0.064 | -0.0966 | -0.0905 | -0.0061 | [-0.0076, -0.0046] | 0.0037 | 1.0000 | -4.8 | OK |
| R2_W30_passive_bid1c | SPREAD|3-4c | 10366 | 0.022 | -0.1378 | -0.1499 | 0.0121 | [0.0084, 0.0160] | 0.0037 | 1.0000 | -1.8 | OK |
| R2_W30_passive_bid1c | SPREAD|>=5c | 2580 | 0.006 | -0.2107 | -0.2351 | 0.0244 | [0.0121, 0.0384] | 0.0037 | 1.0000 | 25.2 | OK |
| R2_W30_passive_bid1c | VEL|low | 23148 | 0.053 | -0.1193 | -0.1193 | 0.0000 | [-0.0022, 0.0023] | 1.0000 | 1.0000 | -6.3 | OK |
| R2_W30_passive_bid1c | VEL|mid | 14858 | 0.059 | -0.0977 | -0.0951 | -0.0026 | [-0.0056, 0.0003] | 0.1843 | 1.0000 | -2.6 | OK |
| R2_W30_passive_bid1c | VEL|high | 19408 | 0.051 | -0.1059 | -0.1036 | -0.0023 | [-0.0049, 0.0003] | 0.2654 | 1.0000 | -3.5 | OK |
| R3_A_Z3_sp3_velmid_R2W30 | SPREAD|1-2c | 44468 | 1.000 | -0.0905 | -0.0905 | 0.0000 | [0.0000, 0.0000] | 1.0000 | 1.0000 | NA | OK |
| R3_A_Z3_sp3_velmid_R2W30 | SPREAD|3-4c | 10368 | 0.991 | -0.1498 | -0.1499 | 0.0001 | [0.0001, 0.0002] | 0.0037 | 1.0000 | 5.1 | OK |
| R3_A_Z3_sp3_velmid_R2W30 | SPREAD|>=5c | 2580 | 0.972 | -0.2327 | -0.2351 | 0.0024 | [-0.0008, 0.0075] | 0.5785 | 1.0000 | 17.1 | OK |
| R3_A_Z3_sp3_velmid_R2W30 | VEL|low | 23150 | 0.995 | -0.1191 | -0.1194 | 0.0003 | [-0.0000, 0.0009] | 0.3604 | 1.0000 | 11.5 | OK |
| R3_A_Z3_sp3_velmid_R2W30 | VEL|mid | 14858 | 0.997 | -0.0950 | -0.0951 | 0.0000 | [-0.0000, 0.0001] | 0.5770 | 1.0000 | 7.5 | OK |
| R3_A_Z3_sp3_velmid_R2W30 | VEL|high | 19408 | 1.000 | -0.1036 | -0.1036 | 0.0000 | [0.0000, 0.0000] | 1.0000 | 1.0000 | NA | OK |

## Z3 (35-65c) wide-spread calm-book cells (zone x spread x velocity)
| router | stratum | n | fill | ROI router | ROI R0 | dROI | CI_gid | BH q | Holm p | allin d c | adv gap pp | status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R1_passive_bid | ZONE_SPREAD|Z3|3-4c | 153 | 0.072 | 0.0024 | -0.0801 | 0.0825 | [-0.0658, 0.2276] | 0.5284 | 1.0000 | 4.18 | 3.2 | OK |
| R1_passive_bid | ZONE_SPREAD|Z3|>=5c | 164 | 0.067 | 0.0266 | -0.1812 | 0.2078 | [0.0359, 0.3552] | 0.1237 | 1.0000 | 14.36 | 14.0 | OK |
| R1_passive_bid | ZONE_SPREAD_VEL|Z3|3-4c|low | 51 | 0.020 | -0.0196 | 0.0294 | -0.0490 | [-0.3178, 0.2059] | 1.0000 | 1.0000 | 4.00 | -50.0 | TOO SHORT |
| R1_passive_bid | ZONE_SPREAD_VEL|Z3|3-4c|mid | 42 | 0.095 | 0.0614 | -0.1399 | 0.2012 | [-0.0401, 0.4526] | 0.4832 | 1.0000 | 4.00 | 38.2 | TOO SHORT |
| R1_passive_bid | ZONE_SPREAD_VEL|Z3|>=5c|low | 71 | 0.099 | 0.1177 | -0.3296 | 0.4473 | [0.3154, 0.5978] | 0.0037 | 1.0000 | 10.43 | 56.0 | TOO SHORT |
| R1_passive_bid | ZONE_SPREAD_VEL|Z3|>=5c|mid | 8 | 0.125 | -0.1250 | 0.3726 | -0.4976 | [-0.6325, 0.0000] | 0.2457 | 1.0000 | 6.00 | -71.4 | TOO SHORT |
| R1_passive_bid1c | ZONE_SPREAD|Z3|3-4c | 153 | 0.150 | 0.0253 | -0.0801 | 0.1054 | [-0.0357, 0.2450] | 0.2971 | 1.0000 | 3.09 | 11.4 | OK |
| R1_passive_bid1c | ZONE_SPREAD|Z3|>=5c | 164 | 0.079 | 0.0259 | -0.1812 | 0.2071 | [0.0462, 0.3612] | 0.1626 | 1.0000 | 12.54 | 13.4 | OK |
| R1_passive_bid1c | ZONE_SPREAD_VEL|Z3|3-4c|low | 51 | 0.078 | -0.0282 | 0.0294 | -0.0575 | [-0.3283, 0.1934] | 1.0000 | 1.0000 | 3.00 | -26.1 | TOO SHORT |
| R1_passive_bid1c | ZONE_SPREAD_VEL|Z3|3-4c|mid | 42 | 0.119 | 0.0730 | -0.1399 | 0.2129 | [-0.0448, 0.4528] | 0.4240 | 1.0000 | 3.00 | 44.9 | TOO SHORT |
| R1_passive_bid1c | ZONE_SPREAD_VEL|Z3|>=5c|low | 71 | 0.113 | 0.0982 | -0.3296 | 0.4278 | [0.3022, 0.5793] | 0.0157 | 1.0000 | 9.25 | 44.8 | TOO SHORT |
| R1_passive_bid1c | ZONE_SPREAD_VEL|Z3|>=5c|mid | 8 | 0.125 | -0.1250 | 0.3726 | -0.4976 | [-0.6325, 0.0000] | 0.2472 | 1.0000 | 5.00 | -71.4 | TOO SHORT |
| R2_W15_passive_bid1c | ZONE_SPREAD|Z3|3-4c | 153 | 0.000 | -0.0684 | -0.0801 | 0.0117 | [0.0033, 0.0200] | 0.0184 | 1.0000 | 0.52 | NA | OK |
| R2_W15_passive_bid1c | ZONE_SPREAD|Z3|>=5c | 164 | 0.000 | -0.1329 | -0.1812 | 0.0483 | [-0.0211, 0.1391] | 0.5807 | 1.0000 | 3.59 | NA | OK |
| R2_W15_passive_bid1c | ZONE_SPREAD_VEL|Z3|3-4c|low | 51 | 0.000 | 0.0388 | 0.0294 | 0.0094 | [0.0024, 0.0170] | 0.0438 | 1.0000 | 0.37 | NA | TOO SHORT |
| R2_W15_passive_bid1c | ZONE_SPREAD_VEL|Z3|3-4c|mid | 42 | 0.000 | -0.1204 | -0.1399 | 0.0195 | [0.0089, 0.0343] | 0.0037 | 1.0000 | 0.60 | NA | TOO SHORT |
| R2_W15_passive_bid1c | ZONE_SPREAD_VEL|Z3|>=5c|low | 71 | 0.000 | -0.2176 | -0.3296 | 0.1121 | [-0.0248, 0.2694] | 0.5137 | 1.0000 | 5.30 | NA | TOO SHORT |
| R2_W15_passive_bid1c | ZONE_SPREAD_VEL|Z3|>=5c|mid | 8 | 0.000 | 0.3450 | 0.3726 | -0.0276 | [-0.1709, 0.0853] | 1.0000 | 1.0000 | 0.13 | NA | TOO SHORT |
| R2_W30_passive_bid1c | ZONE_SPREAD|Z3|3-4c | 153 | 0.052 | -0.0685 | -0.0801 | 0.0116 | [0.0039, 0.0198] | 0.0069 | 1.0000 | 0.54 | 7.9 | OK |
| R2_W30_passive_bid1c | ZONE_SPREAD|Z3|>=5c | 164 | 0.049 | -0.1426 | -0.1812 | 0.0386 | [-0.0212, 0.1096] | 0.5650 | 1.0000 | 3.45 | 48.4 | OK |
| R2_W30_passive_bid1c | ZONE_SPREAD_VEL|Z3|3-4c|low | 51 | 0.020 | 0.0388 | 0.0294 | 0.0094 | [0.0020, 0.0171] | 0.0438 | 1.0000 | 0.39 | -50.0 | TOO SHORT |
| R2_W30_passive_bid1c | ZONE_SPREAD_VEL|Z3|3-4c|mid | 42 | 0.071 | -0.1204 | -0.1399 | 0.0195 | [0.0086, 0.0335] | 0.0037 | 1.0000 | 0.60 | 28.2 | TOO SHORT |
| R2_W30_passive_bid1c | ZONE_SPREAD_VEL|Z3|>=5c|low | 71 | 0.099 | -0.2406 | -0.3296 | 0.0891 | [-0.0242, 0.2099] | 0.5275 | 1.0000 | 4.97 | 56.0 | TOO SHORT |
| R2_W30_passive_bid1c | ZONE_SPREAD_VEL|Z3|>=5c|mid | 8 | 0.000 | 0.3450 | 0.3726 | -0.0276 | [-0.1709, 0.0853] | 1.0000 | 1.0000 | 0.13 | NA | TOO SHORT |
| R3_A_Z3_sp3_velmid_R2W30 | ZONE_SPREAD|Z3|3-4c | 153 | 0.418 | -0.0716 | -0.0801 | 0.0085 | [0.0042, 0.0134] | 0.0037 | 1.0000 | 0.29 | -5.9 | OK |
| R3_A_Z3_sp3_velmid_R2W30 | ZONE_SPREAD|Z3|>=5c | 164 | 0.561 | -0.1440 | -0.1812 | 0.0372 | [-0.0123, 0.1059] | 0.5488 | 1.0000 | 2.16 | 14.5 | OK |
| R3_A_Z3_sp3_velmid_R2W30 | ZONE_SPREAD_VEL|Z3|3-4c|low | 51 | 0.020 | 0.0388 | 0.0294 | 0.0094 | [0.0021, 0.0168] | 0.0393 | 1.0000 | 0.39 | -50.0 | TOO SHORT |
| R3_A_Z3_sp3_velmid_R2W30 | ZONE_SPREAD_VEL|Z3|3-4c|mid | 42 | 0.071 | -0.1204 | -0.1399 | 0.0195 | [0.0086, 0.0343] | 0.0037 | 1.0000 | 0.60 | 28.2 | TOO SHORT |
| R3_A_Z3_sp3_velmid_R2W30 | ZONE_SPREAD_VEL|Z3|>=5c|low | 71 | 0.099 | -0.2406 | -0.3296 | 0.0891 | [-0.0243, 0.2208] | 0.4855 | 1.0000 | 4.97 | 56.0 | TOO SHORT |
| R3_A_Z3_sp3_velmid_R2W30 | ZONE_SPREAD_VEL|Z3|>=5c|mid | 8 | 0.000 | 0.3450 | 0.3726 | -0.0276 | [-0.1709, 0.0853] | 1.0000 | 1.0000 | 0.13 | NA | TOO SHORT |
| R3_B_Z3_sp3_velmid_R1bid1c | ZONE_SPREAD|Z3|3-4c | 153 | 0.451 | -0.0408 | -0.0801 | 0.0393 | [-0.0732, 0.1481] | 0.9111 | 1.0000 | 0.39 | -3.5 | OK |
| R3_B_Z3_sp3_velmid_R1bid1c | ZONE_SPREAD|Z3|>=5c | 164 | 0.573 | -0.0203 | -0.1812 | 0.1609 | [0.0570, 0.2580] | 0.0662 | 1.0000 | 0.84 | 12.5 | OK |
| R3_B_Z3_sp3_velmid_R1bid1c | ZONE_SPREAD_VEL|Z3|3-4c|low | 51 | 0.078 | -0.0282 | 0.0294 | -0.0575 | [-0.3310, 0.1977] | 1.0000 | 1.0000 | 3.00 | -26.1 | TOO SHORT |
| R3_B_Z3_sp3_velmid_R1bid1c | ZONE_SPREAD_VEL|Z3|3-4c|mid | 42 | 0.119 | 0.0730 | -0.1399 | 0.2129 | [-0.0330, 0.4809] | 0.4596 | 1.0000 | 3.00 | 44.9 | TOO SHORT |
| R3_B_Z3_sp3_velmid_R1bid1c | ZONE_SPREAD_VEL|Z3|>=5c|low | 71 | 0.113 | 0.0982 | -0.3296 | 0.4278 | [0.2982, 0.5716] | 0.0037 | 1.0000 | 9.25 | 44.8 | TOO SHORT |
| R3_B_Z3_sp3_velmid_R1bid1c | ZONE_SPREAD_VEL|Z3|>=5c|mid | 8 | 0.125 | -0.1250 | 0.3726 | -0.4976 | [-0.6325, 0.0000] | 0.2115 | 1.0000 | 5.00 | -71.4 | TOO SHORT |
| R3_C_Z3_sp2_velmid_R2W30 | ZONE_SPREAD|Z3|3-4c | 153 | 0.418 | -0.0716 | -0.0801 | 0.0085 | [0.0043, 0.0136] | 0.0037 | 1.0000 | 0.29 | -5.9 | OK |
| R3_C_Z3_sp2_velmid_R2W30 | ZONE_SPREAD|Z3|>=5c | 164 | 0.561 | -0.1440 | -0.1812 | 0.0372 | [-0.0121, 0.1034] | 0.5770 | 1.0000 | 2.16 | 14.5 | OK |
| R3_C_Z3_sp2_velmid_R2W30 | ZONE_SPREAD_VEL|Z3|3-4c|low | 51 | 0.020 | 0.0388 | 0.0294 | 0.0094 | [0.0027, 0.0168] | 0.0319 | 1.0000 | 0.39 | -50.0 | TOO SHORT |
| R3_C_Z3_sp2_velmid_R2W30 | ZONE_SPREAD_VEL|Z3|3-4c|mid | 42 | 0.071 | -0.1204 | -0.1399 | 0.0195 | [0.0081, 0.0340] | 0.0037 | 1.0000 | 0.60 | 28.2 | TOO SHORT |
| R3_C_Z3_sp2_velmid_R2W30 | ZONE_SPREAD_VEL|Z3|>=5c|low | 71 | 0.099 | -0.2406 | -0.3296 | 0.0891 | [-0.0252, 0.2109] | 0.5137 | 1.0000 | 4.97 | 56.0 | TOO SHORT |
| R3_C_Z3_sp2_velmid_R2W30 | ZONE_SPREAD_VEL|Z3|>=5c|mid | 8 | 0.000 | 0.3450 | 0.3726 | -0.0276 | [-0.1709, 0.0853] | 1.0000 | 1.0000 | 0.13 | NA | TOO SHORT |
| R3_D_Z3_sp3_vellow_R2W30 | ZONE_SPREAD|Z3|3-4c | 153 | 0.673 | -0.0769 | -0.0801 | 0.0031 | [0.0006, 0.0060] | 0.0438 | 1.0000 | 0.13 | -11.2 | OK |
| R3_D_Z3_sp3_vellow_R2W30 | ZONE_SPREAD|Z3|>=5c | 164 | 0.610 | -0.1427 | -0.1812 | 0.0386 | [-0.0088, 0.1073] | 0.4865 | 1.0000 | 2.15 | 19.3 | OK |
| R3_D_Z3_sp3_vellow_R2W30 | ZONE_SPREAD_VEL|Z3|3-4c|low | 51 | 0.020 | 0.0388 | 0.0294 | 0.0094 | [0.0023, 0.0168] | 0.0292 | 1.0000 | 0.39 | -50.0 | TOO SHORT |
| R3_D_Z3_sp3_vellow_R2W30 | ZONE_SPREAD_VEL|Z3|3-4c|mid | 42 | 1.000 | -0.1399 | -0.1399 | 0.0000 | [0.0000, 0.0000] | 1.0000 | 1.0000 | 0.00 | NA | TOO SHORT |
| R3_D_Z3_sp3_vellow_R2W30 | ZONE_SPREAD_VEL|Z3|>=5c|low | 71 | 0.099 | -0.2406 | -0.3296 | 0.0891 | [-0.0250, 0.2129] | 0.4865 | 1.0000 | 4.97 | 56.0 | TOO SHORT |
| R3_D_Z3_sp3_vellow_R2W30 | ZONE_SPREAD_VEL|Z3|>=5c|mid | 8 | 1.000 | 0.3726 | 0.3726 | 0.0000 | [0.0000, 0.0000] | 1.0000 | 1.0000 | 0.00 | NA | TOO SHORT |

## Conservative queue-priority haircut (`ask <= L - 1c`) & optimistic (`ask <= L + 1c`)
| rule | router | stratum | n | fill | ROI router | dROI | CI_gid | BH q | Holm p | status |
|---|---|---|---|---|---|---|---|---|---|---|
| conservative_lt (ask<=L-1c) | R1_passive_bid1c | ALL | 57416 | 0.025 | -0.0032 | 0.1046 | [0.0893, 0.1194] | 0.0045 | 0.3468 | OK |
| conservative_lt (ask<=L-1c) | R1_passive_bid1c | ZONE|Z3 | 3900 | 0.064 | -0.0094 | 0.0581 | [0.0379, 0.0783] | 0.0045 | 0.3468 | OK |
| conservative_lt (ask<=L-1c) | R1_passive_bid1c | ZONE_SPREAD|Z3|3-4c | 153 | 0.072 | 0.0006 | 0.0807 | [-0.0633, 0.2296] | 0.5737 | 1.0000 | OK |
| conservative_lt (ask<=L-1c) | R1_passive_bid1c | ZONE_SPREAD|Z3|>=5c | 164 | 0.067 | 0.0242 | 0.2054 | [0.0391, 0.3604] | 0.1884 | 1.0000 | OK |
| conservative_lt (ask<=L-1c) | R2_W30_passive_bid1c | ALL | 57414 | 0.010 | -0.1096 | -0.0019 | [-0.0035, -0.0003] | 0.1635 | 1.0000 | OK |
| conservative_lt (ask<=L-1c) | R2_W30_passive_bid1c | ZONE|Z3 | 3900 | 0.025 | -0.0678 | -0.0004 | [-0.0032, 0.0034] | 1.0000 | 1.0000 | OK |
| conservative_lt (ask<=L-1c) | R2_W30_passive_bid1c | ZONE_SPREAD|Z3|3-4c | 153 | 0.033 | -0.0690 | 0.0111 | [0.0036, 0.0192] | 0.0175 | 1.0000 | OK |
| conservative_lt (ask<=L-1c) | R2_W30_passive_bid1c | ZONE_SPREAD|Z3|>=5c | 164 | 0.043 | -0.1429 | 0.0383 | [-0.0208, 0.1104] | 0.5795 | 1.0000 | OK |
| conservative_lt (ask<=L-1c) | R3_A_Z3_sp3_velmid_R2W30 | ALL | 57416 | 0.997 | -0.1076 | 0.0001 | [-0.0000, 0.0004] | 0.2466 | 1.0000 | OK |
| conservative_lt (ask<=L-1c) | R3_A_Z3_sp3_velmid_R2W30 | ZONE|Z3 | 3900 | 0.958 | -0.0655 | 0.0019 | [-0.0001, 0.0054] | 0.2474 | 1.0000 | OK |
| conservative_lt (ask<=L-1c) | R3_A_Z3_sp3_velmid_R2W30 | ZONE_SPREAD|Z3|3-4c | 153 | 0.412 | -0.0716 | 0.0085 | [0.0043, 0.0133] | 0.0045 | 0.3468 | OK |
| conservative_lt (ask<=L-1c) | R3_A_Z3_sp3_velmid_R2W30 | ZONE_SPREAD|Z3|>=5c | 164 | 0.561 | -0.1440 | 0.0372 | [-0.0115, 0.1062] | 0.5536 | 1.0000 | OK |
| conservative_lt (ask<=L-1c) | R3_C_Z3_sp2_velmid_R2W30 | ALL | 57416 | 0.990 | -0.1076 | 0.0002 | [0.0000, 0.0004] | 0.0175 | 1.0000 | OK |
| conservative_lt (ask<=L-1c) | R3_C_Z3_sp2_velmid_R2W30 | ZONE|Z3 | 3900 | 0.848 | -0.0649 | 0.0026 | [0.0005, 0.0061] | 0.0145 | 1.0000 | OK |
| conservative_lt (ask<=L-1c) | R3_C_Z3_sp2_velmid_R2W30 | ZONE_SPREAD|Z3|3-4c | 153 | 0.412 | -0.0716 | 0.0085 | [0.0042, 0.0130] | 0.0045 | 0.3468 | OK |
| conservative_lt (ask<=L-1c) | R3_C_Z3_sp2_velmid_R2W30 | ZONE_SPREAD|Z3|>=5c | 164 | 0.561 | -0.1440 | 0.0372 | [-0.0124, 0.1009] | 0.6038 | 1.0000 | OK |
| optimistic_le_plus1c (ask<=L+1c) | R1_passive_bid1c | ALL | 57416 | 0.630 | -0.0334 | 0.0743 | [0.0647, 0.0839] | 0.0035 | 0.3468 | OK |
| optimistic_le_plus1c (ask<=L+1c) | R1_passive_bid1c | ZONE|Z3 | 3900 | 0.735 | -0.0230 | 0.0444 | [0.0256, 0.0627] | 0.0035 | 0.3468 | OK |
| optimistic_le_plus1c (ask<=L+1c) | R1_passive_bid1c | ZONE_SPREAD|Z3|3-4c | 153 | 0.412 | 0.0753 | 0.1554 | [0.0356, 0.2707] | 0.0310 | 1.0000 | OK |
| optimistic_le_plus1c (ask<=L+1c) | R1_passive_bid1c | ZONE_SPREAD|Z3|>=5c | 164 | 0.110 | 0.0128 | 0.1940 | [0.0259, 0.3503] | 0.2003 | 1.0000 | OK |
| optimistic_le_plus1c (ask<=L+1c) | R2_W30_passive_bid1c | ALL | 57414 | 0.318 | -0.0960 | 0.0117 | [0.0094, 0.0144] | 0.0035 | 0.3468 | OK |
| optimistic_le_plus1c (ask<=L+1c) | R2_W30_passive_bid1c | ZONE|Z3 | 3900 | 0.340 | -0.0562 | 0.0113 | [0.0080, 0.0152] | 0.0035 | 0.3468 | OK |
| optimistic_le_plus1c (ask<=L+1c) | R2_W30_passive_bid1c | ZONE_SPREAD|Z3|3-4c | 153 | 0.150 | -0.0620 | 0.0181 | [0.0084, 0.0286] | 0.0035 | 0.3468 | OK |
| optimistic_le_plus1c (ask<=L+1c) | R2_W30_passive_bid1c | ZONE_SPREAD|Z3|>=5c | 164 | 0.067 | -0.1416 | 0.0396 | [-0.0199, 0.1140] | 0.5222 | 1.0000 | OK |
| optimistic_le_plus1c (ask<=L+1c) | R3_A_Z3_sp3_velmid_R2W30 | ALL | 57416 | 0.997 | -0.1076 | 0.0001 | [0.0000, 0.0004] | 0.1294 | 1.0000 | OK |
| optimistic_le_plus1c (ask<=L+1c) | R3_A_Z3_sp3_velmid_R2W30 | ZONE|Z3 | 3900 | 0.962 | -0.0653 | 0.0021 | [0.0000, 0.0055] | 0.1278 | 1.0000 | OK |
| optimistic_le_plus1c (ask<=L+1c) | R3_A_Z3_sp3_velmid_R2W30 | ZONE_SPREAD|Z3|3-4c | 153 | 0.497 | -0.0673 | 0.0128 | [0.0068, 0.0193] | 0.0035 | 0.3468 | OK |
| optimistic_le_plus1c (ask<=L+1c) | R3_A_Z3_sp3_velmid_R2W30 | ZONE_SPREAD|Z3|>=5c | 164 | 0.573 | -0.1431 | 0.0381 | [-0.0131, 0.1057] | 0.5289 | 1.0000 | OK |
| optimistic_le_plus1c (ask<=L+1c) | R3_C_Z3_sp2_velmid_R2W30 | ALL | 57416 | 0.993 | -0.1074 | 0.0003 | [0.0001, 0.0005] | 0.0035 | 0.3468 | OK |
| optimistic_le_plus1c (ask<=L+1c) | R3_C_Z3_sp2_velmid_R2W30 | ZONE|Z3 | 3900 | 0.903 | -0.0630 | 0.0044 | [0.0021, 0.0080] | 0.0035 | 0.3468 | OK |
| optimistic_le_plus1c (ask<=L+1c) | R3_C_Z3_sp2_velmid_R2W30 | ZONE_SPREAD|Z3|3-4c | 153 | 0.497 | -0.0673 | 0.0128 | [0.0069, 0.0196] | 0.0035 | 0.3468 | OK |
| optimistic_le_plus1c (ask<=L+1c) | R3_C_Z3_sp2_velmid_R2W30 | ZONE_SPREAD|Z3|>=5c | 164 | 0.573 | -0.1431 | 0.0381 | [-0.0123, 0.1060] | 0.5317 | 1.0000 | OK |

## Multi-slate wealth path (5-day circular block bootstrap, 1% daily bankroll budget split across that day's eligible candidate legs)
| router | final wealth (x) | max DD | total logW (log) | dMean daily | CI | dTotal logW | CI | p block |
|---|---|---|---|---|---|---|---|---|
| R0_immediate_taker | 0.9809 | 0.0177 | -0.0193 | 0.000000 | [0.000000, 0.000000] | 0.0000 | [0.0000, 0.0000] | 1.0000 |
| R1_passive_bid | 0.9988 | 0.0011 | -0.0012 | 0.001004 | [0.000926, 0.001078] | 0.0181 | [0.0167, 0.0194] | 0.0010 |
| R1_passive_bid1c | 0.9975 | 0.0023 | -0.0025 | 0.000935 | [0.000856, 0.001021] | 0.0168 | [0.0154, 0.0184] | 0.0010 |
| R2_W15_passive_bid1c | 0.9807 | 0.0179 | -0.0195 | -0.000011 | [-0.000037, 0.000013] | -0.0002 | [-0.0007, 0.0002] | 0.3938 |
| R2_W30_passive_bid1c | 0.9807 | 0.0179 | -0.0194 | -0.000008 | [-0.000035, 0.000016] | -0.0002 | [-0.0006, 0.0003] | 0.5437 |
| R2_W60_passive_bid1c | 0.9731 | 0.0269 | -0.0272 | -0.000441 | [-0.001555, 0.000718] | -0.0079 | [-0.0280, 0.0129] | 0.4528 |
| R3_A_Z3_sp3_velmid_R2W30 | 0.9809 | 0.0177 | -0.0193 | 0.000002 | [0.000000, 0.000004] | 0.0000 | [0.0000, 0.0001] | 0.0020 |
| R3_B_Z3_sp3_velmid_R1bid1c | 0.9809 | 0.0177 | -0.0192 | 0.000002 | [-0.000002, 0.000008] | 0.0000 | [-0.0000, 0.0001] | 0.3428 |
| R3_C_Z3_sp2_velmid_R2W30 | 0.9809 | 0.0177 | -0.0192 | 0.000002 | [0.000001, 0.000004] | 0.0000 | [0.0000, 0.0001] | 0.0010 |
| R3_D_Z3_sp3_vellow_R2W30 | 0.9809 | 0.0177 | -0.0193 | 0.000002 | [0.000000, 0.000003] | 0.0000 | [0.0000, 0.0001] | 0.0060 |

## Shadow-sim diagnostic cross-check (LABELED DIAGNOSTIC-ONLY, <15 ET dates)
- Input shadow_sim.parquet rows=9989, ET dates=10 (2026-12-08..2026-12-21); maker_claim_allowed=False. shadow_sim has <15 ET dates and no timeout fallback; strictly diagnostic sanity check, never a maker ROI/EDGE claim.
| subset | limit | n | n_dates | n_games | fill_rate | y_fill | y_unfilled | adverse pp | ROI fill (diagnostic only) | status |
|---|---|---|---|---|---|---|---|---|---|---|
| Z3_35_65c | L_bid | 1714 | 10 | 324 | 0.2042 | 0.4771 | 0.4787 | -0.16 | -0.0234 | TOO SHORT |
| Z3_35_65c | L_1c | 1714 | 10 | 324 | 0.3022 | 0.4691 | 0.4824 | -1.33 | -0.0378 | TOO SHORT |
| Z3_wide_3c | L_bid | 91 | 8 | 40 | 0.0989 | 0.3333 | 0.4634 | -13.01 | -0.2021 | TOO SHORT |
| Z3_wide_3c | L_1c | 91 | 8 | 40 | 0.2198 | 0.3500 | 0.4789 | -12.89 | -0.2358 | TOO SHORT |
| Z3_tight_1_2c | L_bid | 1623 | 10 | 316 | 0.2101 | 0.4809 | 0.4797 | 0.12 | -0.0194 | TOO SHORT |
| Z3_tight_1_2c | L_1c | 1623 | 10 | 316 | 0.3068 | 0.4739 | 0.4827 | -0.88 | -0.0303 | TOO SHORT |

Shadow_sim is <15 ET dates and has no timeout fallback. It is not used for any maker ROI/EDGE claim; it only sanity-checks the sign/magnitude of fill-conditional adverse selection in the Z3 band.

## Verdict, why it missed, next hypothesis
- **Verdict:** NO EDGE; **EDGE=False** (standalone positive ROI after fees/gates); **DEPLOYABLE_FIX=False** (pure execution-cost reduction vs R0 with ~100% completion, i.e. R2/R3, surviving clustered CI + BH/Holm + conservative haircut + coverage gates). R1 skip-optionality is reported but excluded from the deployable-fix gate.
- **Gates:** formal tests=2801 (delta_roi/dlogW/allin tests=2535); BH q<=0.05=972; Holm p<=0.05=0; passing delta_roi cells=0; passing standalone ROI cells=0; best non-skip (R2/R3) delta cell=best R2/R3 point dROI=0.4278 (R3_B_Z3_sp3_velmid_R1bid1c / ZONE_SPREAD_VEL|Z3|>=5c|low, n=71, days=10, BH q=0.0037, Holm=1.0000).
- **Why it missed:** Passive maker fills inside Z3 save ~1c fee and the spread on filled contracts, but fill-conditional adverse selection (filled legs hit less often than unfilled: adverse gap -4.16pp ALL for R1_bid1c) plus timeout cross slippage (R2) erase the gain. R1's positive delta_roi vs R0 comes from skipping ~88% of a negative-EV candidate book (idle capital), NOT from execution savings; its passive-fill ROI is still negative. R2/R3 100%-completion routers show dROI ~0 or negative for ALL and every zone. The ~30-minute quote cadence also leaves one future pre-tip snapshot per leg, so 15m/60m timeout structure cannot be resolved cleanly.
- **Next hypothesis:** Use 1-minute or 5-minute quote capture (shadow_quotes stream) around T-60m..T-5m to resolve sub-30m queue position, fill probability and timeout slippage on the same fixed-selection Z3 wide-spread cells; and separate selection improvement (model-vs-consensus edge) from execution routing, because execution-only cost reduction cannot rescue a negative-gross-selection book.

## Artifacts & verification
- Script: `research/freebuff_runs/slq075_maker_vs_taker_fee_cliff_passive_first_timeout_fallback_router.py`
- JSON: `research/freebuff_runs/slq075_maker_vs_taker_fee_cliff_passive_first_timeout_fallback_router.json`
- Markdown: `research/freebuff_runs/slq075_maker_vs_taker_fee_cliff_passive_first_timeout_fallback_router.md`
- Read-only quote_time_log parquet + results.jsonl + diagnostic shadow_sim.parquet via maker_fill_simulator.py; no SQLite opened/written; no live orders/RFQs/API; no secrets; no git commit/push; no translated_main_fair rows; ET slate_date joins; Nov 28-29 excluded; no intermediate prediction dumps created or left behind.
