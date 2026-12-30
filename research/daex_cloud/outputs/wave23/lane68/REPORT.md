# Lane 68 — Synthetic NCAAF second-half right-tail failure check

**All rows and every metric in this report are SYNTHETIC.** Research only. No real market data is used, no bets are placed, and no live database or network is accessed. This synthetic check cannot establish a real out-of-sample edge. Nothing goes live without Blaine's approval.

## Verdict against Lane 61 sport-level pattern: **REPRODUCED**

Lane 61 reported NBA/NFL/NCAAB/MLB as NOMINATE_FOR_FORWARD_PAPER_TEST and NHL/NCAAF as KILL, with NCAAF full-train P>=0.90 positive after fees, first train half positive, and second train half negative. The independent synthetic grid here checks those sport-level and NCAAF second-half patterns; Dec 1-26 is a historical check only and never enters selection.

## Rule-check summary (synthetic)

| Check | Result | Detail |
|---|---|---|
| sport_level_pattern_matches_lane61 | PASS | NBA=NOMINATE_FOR_FORWARD_PAPER_TEST, NFL=NOMINATE_FOR_FORWARD_PAPER_TEST, NHL=KILL, NCAAB=NOMINATE_FOR_FORWARD_PAPER_TEST, NCAAF=KILL, MLB=NOMINATE_FOR_FORWARD_PAPER_TEST |
| ncaaf_p090_full_train_positive_after_fees | PASS | net=13.50 |
| ncaaf_p090_first_half_positive | PASS | net=45.05 |
| ncaaf_p090_second_half_negative | PASS | net=-31.54 |
| ncaaf_sport_verdict_still_kill | PASS | KILL |
| ncaaf_spread_le_002_variants_do_not_change_verdict | PASS | p>=0.90:KILL; p>=0.93:KILL; p>=0.95:KILL |

## Method

- Deterministic synthetic single-leg rows for each core sport separately, dated on/before 2026-12-26; dates on/after 2026-12-27 are rejected. Train rows end 2026-11-30; train halves split at 2026-10-31 (first half <= 2026-10-31, second half 2026-11-01..2026-11-30); 2026-12-01..2026-12-26 is historical check only.
- Each row has predicted probability P in dollars, bid, ask, spread_width = ask - bid, and a 0/1 outcome. Taker fee is `0.07 * P * (1 - P)` per $1-notional contract, not multiplied by 100. YES profit is `outcome_hit - P - fee`; net profit sums that across rows.
- Preregistered variants per sport: P >= 0.90, >= 0.93, >= 0.95, each with any spread and with spread_width <= $0.02 (6 per sport, 36 total).
- Stable breakout requires both train halves n >= 80 and fee-adjusted net profit > 0, AND full train window n >= 200 and net profit > 0. Otherwise KILL. Sport verdict is NOMINATE_FOR_FORWARD_PAPER_TEST if any variant is stable, else KILL.
- The shelved slow-price idea is skipped. No Kalshi combo tickets or Dabble slips are constructed or submitted; *PROT marking, Protected Picks, 16-leg Dabble slips, dollar stakes, and ceiling-rung switching are not exercised in this single-leg diagnostic.

## Sport-level verdicts (synthetic)

| Sport | Lane 61 reported | Lane 68 synthetic | Stable variants |
|---|---|---|---|
| NBA | NOMINATE_FOR_FORWARD_PAPER_TEST | NOMINATE_FOR_FORWARD_PAPER_TEST | NBA|p>=0.90|any, NBA|p>=0.90|narrow_le_0.02, NBA|p>=0.93|any, NBA|p>=0.93|narrow_le_0.02, NBA|p>=0.95|any, NBA|p>=0.95|narrow_le_0.02 |
| NFL | NOMINATE_FOR_FORWARD_PAPER_TEST | NOMINATE_FOR_FORWARD_PAPER_TEST | NFL|p>=0.90|any, NFL|p>=0.90|narrow_le_0.02, NFL|p>=0.93|any, NFL|p>=0.93|narrow_le_0.02, NFL|p>=0.95|any, NFL|p>=0.95|narrow_le_0.02 |
| NHL | KILL | KILL | none |
| NCAAB | NOMINATE_FOR_FORWARD_PAPER_TEST | NOMINATE_FOR_FORWARD_PAPER_TEST | NCAAB|p>=0.90|any, NCAAB|p>=0.90|narrow_le_0.02, NCAAB|p>=0.93|any, NCAAB|p>=0.93|narrow_le_0.02, NCAAB|p>=0.95|any, NCAAB|p>=0.95|narrow_le_0.02 |
| NCAAF | KILL | KILL | none |
| MLB | NOMINATE_FOR_FORWARD_PAPER_TEST | NOMINATE_FOR_FORWARD_PAPER_TEST | MLB|p>=0.90|any, MLB|p>=0.90|narrow_le_0.02, MLB|p>=0.93|any, MLB|p>=0.93|narrow_le_0.02, MLB|p>=0.95|any, MLB|p>=0.95|narrow_le_0.02 |

## NCAAF second-half failure detail (synthetic)

| Variant | First n | First net $ | Second n | Second net $ | Full train n | Full train net $ | Check net $ (historical only) | Stability |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| P>=0.90, any spread | 2074 | 45.05 | 2112 | -31.54 | 4186 | 13.50 | -15.21 | KILL |
| P>=0.90, spread<=$0.02 | 1106 | 22.33 | 1157 | -15.65 | 2263 | 6.68 | -13.09 | KILL |
| P>=0.93, any spread | 1346 | 24.77 | 1360 | -10.65 | 2706 | 14.12 | -6.47 | KILL |
| P>=0.93, spread<=$0.02 | 723 | 9.55 | 751 | -4.10 | 1474 | 5.45 | -8.05 | KILL |
| P>=0.95, any spread | 862 | 16.62 | 842 | -9.63 | 1704 | 6.99 | -10.06 | KILL |
| P>=0.95, spread<=$0.02 | 462 | 8.88 | 473 | -5.56 | 935 | 3.32 | -5.29 | KILL |

**NCAAF P>=0.90 any-spread:** full-train net profit $13.50 (ROI +0.34%), first-half net $45.05, second-half net $-31.54. NCAAF is still killed by the negative second train half: YES.

**Spread <= $0.02 variants change the NCAAF sport verdict:** NO. All three NCAAF narrow-spread variants are also KILL and the sport remains KILL.

## All sport variants (synthetic)

| Sport | Variant | First n | First net $ | Second n | Second net $ | Full n | Full net $ | Check n | Check net $ | Stability |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| NBA | p>=0.90|any | 1859 | 16.49 | 1900 | 18.14 | 3759 | 34.63 | 1616 | 12.05 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NBA | p>=0.90|narrow_le_0.02 | 1003 | 7.68 | 1058 | 9.60 | 2061 | 17.28 | 875 | 3.61 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NBA | p>=0.93|any | 1231 | 14.73 | 1255 | 7.52 | 2486 | 22.25 | 1036 | -1.28 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NBA | p>=0.93|narrow_le_0.02 | 673 | 7.40 | 706 | 2.32 | 1379 | 9.72 | 558 | -2.62 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NBA | p>=0.95|any | 770 | 12.83 | 800 | 2.74 | 1570 | 15.57 | 685 | 6.06 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NBA | p>=0.95|narrow_le_0.02 | 415 | 8.98 | 445 | 2.51 | 860 | 11.49 | 367 | 6.72 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NFL | p>=0.90|any | 1502 | 31.95 | 1472 | 16.25 | 2974 | 48.20 | 1279 | 31.32 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NFL | p>=0.90|narrow_le_0.02 | 822 | 15.57 | 825 | 12.95 | 1647 | 28.51 | 705 | 15.65 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NFL | p>=0.93|any | 987 | 25.47 | 945 | 10.38 | 1932 | 35.85 | 829 | 17.48 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NFL | p>=0.93|narrow_le_0.02 | 542 | 16.08 | 541 | 6.64 | 1083 | 22.72 | 451 | 7.57 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NFL | p>=0.95|any | 622 | 13.95 | 596 | 6.64 | 1218 | 20.59 | 519 | 8.99 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NFL | p>=0.95|narrow_le_0.02 | 345 | 9.04 | 334 | 2.96 | 679 | 12.00 | 283 | 4.07 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NHL | p>=0.90|any | 1317 | -34.65 | 1376 | -19.39 | 2693 | -54.04 | 1162 | -29.98 | KILL |
| NHL | p>=0.90|narrow_le_0.02 | 744 | -15.72 | 764 | -6.85 | 1508 | -22.57 | 685 | -15.41 | KILL |
| NHL | p>=0.93|any | 855 | -14.32 | 898 | -3.32 | 1753 | -17.64 | 773 | -16.67 | KILL |
| NHL | p>=0.93|narrow_le_0.02 | 487 | -8.05 | 502 | -2.61 | 989 | -10.66 | 461 | -13.19 | KILL |
| NHL | p>=0.95|any | 591 | -10.04 | 588 | -4.83 | 1179 | -14.87 | 541 | -10.58 | KILL |
| NHL | p>=0.95|narrow_le_0.02 | 341 | -4.18 | 325 | -3.59 | 666 | -7.77 | 331 | -6.37 | KILL |
| NCAAB | p>=0.90|any | 1868 | 22.46 | 1888 | 17.46 | 3756 | 39.93 | 1608 | -5.29 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NCAAB | p>=0.90|narrow_le_0.02 | 1023 | 12.56 | 987 | 9.74 | 2010 | 22.30 | 892 | 1.79 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NCAAB | p>=0.93|any | 1230 | 11.73 | 1223 | 14.80 | 2453 | 26.53 | 1052 | -2.90 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NCAAB | p>=0.93|narrow_le_0.02 | 684 | 7.60 | 634 | 1.78 | 1318 | 9.38 | 585 | 5.26 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NCAAB | p>=0.95|any | 791 | 10.32 | 778 | 6.85 | 1569 | 17.16 | 666 | -3.72 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NCAAB | p>=0.95|narrow_le_0.02 | 450 | 5.50 | 396 | 0.48 | 846 | 5.98 | 361 | 2.50 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NCAAF | p>=0.90|any | 2074 | 45.05 | 2112 | -31.54 | 4186 | 13.50 | 1878 | -15.21 | KILL |
| NCAAF | p>=0.90|narrow_le_0.02 | 1106 | 22.33 | 1157 | -15.65 | 2263 | 6.68 | 1040 | -13.09 | KILL |
| NCAAF | p>=0.93|any | 1346 | 24.77 | 1360 | -10.65 | 2706 | 14.12 | 1226 | -6.47 | KILL |
| NCAAF | p>=0.93|narrow_le_0.02 | 723 | 9.55 | 751 | -4.10 | 1474 | 5.45 | 680 | -8.05 | KILL |
| NCAAF | p>=0.95|any | 862 | 16.62 | 842 | -9.63 | 1704 | 6.99 | 773 | -10.06 | KILL |
| NCAAF | p>=0.95|narrow_le_0.02 | 462 | 8.88 | 473 | -5.56 | 935 | 3.32 | 428 | -5.29 | KILL |
| MLB | p>=0.90|any | 1460 | 20.71 | 1461 | 4.18 | 2921 | 24.89 | 1244 | 14.23 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| MLB | p>=0.90|narrow_le_0.02 | 809 | 8.64 | 756 | 1.00 | 1565 | 9.64 | 697 | 7.59 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| MLB | p>=0.93|any | 928 | 15.76 | 937 | 9.21 | 1865 | 24.96 | 830 | 3.05 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| MLB | p>=0.93|narrow_le_0.02 | 522 | 11.01 | 492 | 2.87 | 1014 | 13.87 | 458 | 3.37 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| MLB | p>=0.95|any | 602 | 13.45 | 596 | 7.10 | 1198 | 20.56 | 530 | -0.67 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| MLB | p>=0.95|narrow_le_0.02 | 349 | 7.27 | 317 | 1.05 | 666 | 8.32 | 308 | 0.01 | NOMINATE_FOR_FORWARD_PAPER_TEST |

## Historical check and scope

`variant_ledger.csv` records all 36 variants with both train halves, full train, historical check, stability verdict, and failure reasons. Dec 2026 rows are reported as a historical check only and never enter selection or sport verdicts. Every metric is synthetic; this check cannot establish a real out-of-sample edge, and any live change requires Blaine's approval.
