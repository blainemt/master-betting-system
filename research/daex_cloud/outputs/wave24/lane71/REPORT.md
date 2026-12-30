# Lane 71 — Independent synthetic audit of Lane 68 NCAAF stability

**All rows and every metric in this report are SYNTHETIC.** Research only. No real market data is used, no bets are placed, and no live database or network is accessed. This synthetic audit cannot establish a real out-of-sample edge. Nothing goes live without Blaine's approval.

## Verdict against sport-level pattern: **REPRODUCED**

The independent grid reproduces the sport-level pattern reported by Lane 68: NBA, NFL, NCAAB, and MLB nominate; NHL is KILL; NCAAF is KILL with a positive full train and first train half but a negative second train half; and NCAAF spread <= $0.02 variants do not change the NCAAF verdict.

## Rule-check results (synthetic)

| Check | Result | Detail |
|---|---|---|
| sport_level_pattern_matches_lane61 | PASS | NBA=NOMINATE_FOR_FORWARD_PAPER_TEST, NFL=NOMINATE_FOR_FORWARD_PAPER_TEST, NHL=KILL, NCAAB=NOMINATE_FOR_FORWARD_PAPER_TEST, NCAAF=KILL, MLB=NOMINATE_FOR_FORWARD_PAPER_TEST |
| ncaaf_p090_full_train_positive_after_fees | PASS | net=27.31 |
| ncaaf_p090_first_half_positive | PASS | net=59.85 |
| ncaaf_p090_second_half_negative | PASS | net=-32.54 |
| ncaaf_sport_verdict_still_kill | PASS | KILL |
| ncaaf_spread_le_002_variants_do_not_change_verdict | PASS | p>=0.90:KILL; p>=0.93:KILL; p>=0.95:KILL |
| lane68_check_period_test_defect_reproduces | PASS | defective check n=0, net=0.00; corrected check n=100, net=9.37 |

## Lane 68 harvested check-period test defect

**The Lane 68 check-period test defect reproduces: YES.** In the harvested Lane 68 test `test_check_period_never_affects_stability_verdict`, the supposed "good check period" was built with rows dated 2026-10-15. Those dates belong to the first train half (`<= 2026-10-31`), not the 2026-12-01..2026-12-26 check period. Rebuilding that test pattern gives check n=0 and check net profit $0.00, so the assertion `check net_profit > 0` fails while the second-half KILL assertion still passes. With the corrected date 2026-12-05, check n=100 and check net profit $9.37, and the assertion passes. This is a real test-authoring defect in the harvested test, not a defect in the fee/profit formula, split boundary logic, or stability rule; it does not change the sport-level verdicts or the NCAAF second-half failure.

## Method and scope

- Deterministic synthetic single-leg rows for NBA, NFL, NHL, NCAAB, NCAAF, and MLB separately, dated on/before 2026-12-26; dates on/after 2026-12-27 are rejected. Train rows end 2026-11-30; first half `<= 2026-10-31`, second half 2026-11-01..2026-11-30; 2026-12-01..2026-12-26 is historical check only.
- Each row has predicted probability P in dollars, bid, ask, spread_width = ask - bid, and a 0/1 outcome. Taker fee is `0.07 * P * (1 - P)` per $1-notional contract, not multiplied by 100. YES profit is `outcome_hit - P - fee`.
- Preregistered variants: P >= 0.90, >= 0.93, >= 0.95, each with any spread and with spread_width <= $0.02 (6 per sport, 36 total). Stable requires both train halves n >= 80 and net profit > 0 AND full train n >= 200 and net profit > 0; otherwise KILL. Sport verdict is NOMINATE if any variant is stable, else KILL.
- The shelved slow-price idea is skipped. No Kalshi combo tickets or Dabble slips are constructed or submitted; *PROT marking, Protected Picks, 16-leg Dabble slips, dollar stakes, and ceiling-rung switching are not exercised in this single-leg diagnostic.

## Independent Lane 71 sport-level verdicts (synthetic)

| Sport | Lane 68 / Lane 61 reported | Lane 71 synthetic | Stable variants |
|---|---|---|---|
| NBA | NOMINATE_FOR_FORWARD_PAPER_TEST | NOMINATE_FOR_FORWARD_PAPER_TEST | NBA|p>=0.90|any, NBA|p>=0.90|narrow_le_0.02, NBA|p>=0.93|any, NBA|p>=0.93|narrow_le_0.02, NBA|p>=0.95|any, NBA|p>=0.95|narrow_le_0.02 |
| NFL | NOMINATE_FOR_FORWARD_PAPER_TEST | NOMINATE_FOR_FORWARD_PAPER_TEST | NFL|p>=0.90|any, NFL|p>=0.90|narrow_le_0.02, NFL|p>=0.93|any, NFL|p>=0.93|narrow_le_0.02, NFL|p>=0.95|any, NFL|p>=0.95|narrow_le_0.02 |
| NHL | KILL | KILL | none |
| NCAAB | NOMINATE_FOR_FORWARD_PAPER_TEST | NOMINATE_FOR_FORWARD_PAPER_TEST | NCAAB|p>=0.90|any, NCAAB|p>=0.90|narrow_le_0.02, NCAAB|p>=0.93|narrow_le_0.02, NCAAB|p>=0.95|any, NCAAB|p>=0.95|narrow_le_0.02 |
| NCAAF | KILL | KILL | none |
| MLB | NOMINATE_FOR_FORWARD_PAPER_TEST | NOMINATE_FOR_FORWARD_PAPER_TEST | MLB|p>=0.90|any, MLB|p>=0.90|narrow_le_0.02, MLB|p>=0.93|any, MLB|p>=0.93|narrow_le_0.02, MLB|p>=0.95|any |

## NCAAF second-half result (synthetic)

| Variant | First n | First net $ | Second n | Second net $ | Full n | Full net $ | Check n | Check net $ (historical only) | Stability |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| P>=0.90, any spread | 2286 | 59.85 | 2374 | -32.54 | 4660 | 27.31 | 1962 | -32.56 | KILL |
| P>=0.90, spread<=$0.02 | 1232 | 31.38 | 1285 | -22.51 | 2517 | 8.87 | 1077 | -21.60 | KILL |
| P>=0.93, any spread | 1471 | 33.92 | 1549 | -26.93 | 3020 | 7.00 | 1287 | -22.32 | KILL |
| P>=0.93, spread<=$0.02 | 788 | 17.29 | 823 | -15.06 | 1611 | 2.23 | 681 | -14.11 | KILL |
| P>=0.95, any spread | 912 | 20.58 | 997 | -22.92 | 1909 | -2.34 | 825 | -12.30 | KILL |
| P>=0.95, spread<=$0.02 | 499 | 11.11 | 510 | -10.66 | 1009 | 0.45 | 425 | -6.55 | KILL |

**NCAAF P>=0.90 any-spread:** full-train net $27.31 (ROI +0.62%), first-half net $59.85, second-half net $-32.54. NCAAF is still killed by the negative second train half: YES.

**Spread <= $0.02 variants change the NCAAF sport verdict:** NO. All three NCAAF narrow-spread variants are KILL and the sport remains KILL.

## All sport variants (synthetic)

| Sport | Variant | First n | First net $ | Second n | Second net $ | Full n | Full net $ | Check n | Check net $ | Stability |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| NBA | p>=0.90|any | 1733 | 9.11 | 1750 | 20.92 | 3483 | 30.02 | 1492 | 6.64 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NBA | p>=0.90|narrow_le_0.02 | 969 | 8.41 | 920 | 20.27 | 1889 | 28.68 | 822 | 0.20 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NBA | p>=0.93|any | 1146 | 9.20 | 1130 | 11.63 | 2276 | 20.83 | 957 | 6.08 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NBA | p>=0.93|narrow_le_0.02 | 645 | 11.48 | 580 | 13.16 | 1225 | 24.63 | 542 | -0.06 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NBA | p>=0.95|any | 714 | 3.97 | 738 | 4.70 | 1452 | 8.66 | 617 | 7.82 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NBA | p>=0.95|narrow_le_0.02 | 399 | 1.68 | 378 | 5.84 | 777 | 7.52 | 357 | 2.43 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NFL | p>=0.90|any | 1406 | 25.66 | 1450 | 27.47 | 2856 | 53.14 | 1208 | 29.86 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NFL | p>=0.90|narrow_le_0.02 | 799 | 15.00 | 858 | 10.46 | 1657 | 25.46 | 662 | 15.91 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NFL | p>=0.93|any | 917 | 15.92 | 945 | 18.48 | 1862 | 34.40 | 811 | 19.88 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NFL | p>=0.93|narrow_le_0.02 | 525 | 11.31 | 561 | 8.89 | 1086 | 20.20 | 453 | 10.12 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NFL | p>=0.95|any | 605 | 11.42 | 619 | 6.08 | 1224 | 17.50 | 515 | 12.30 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NFL | p>=0.95|narrow_le_0.02 | 343 | 7.10 | 369 | 2.07 | 712 | 9.17 | 284 | 6.73 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NHL | p>=0.90|any | 1300 | -42.49 | 1317 | -34.83 | 2617 | -77.32 | 1103 | -33.64 | KILL |
| NHL | p>=0.90|narrow_le_0.02 | 713 | -25.71 | 743 | -13.38 | 1456 | -39.09 | 580 | -18.87 | KILL |
| NHL | p>=0.93|any | 850 | -35.60 | 820 | -25.35 | 1670 | -60.95 | 712 | -16.64 | KILL |
| NHL | p>=0.93|narrow_le_0.02 | 471 | -24.30 | 458 | -10.08 | 929 | -34.37 | 372 | -8.36 | KILL |
| NHL | p>=0.95|any | 552 | -20.44 | 512 | -15.49 | 1064 | -35.92 | 476 | -12.74 | KILL |
| NHL | p>=0.95|narrow_le_0.02 | 314 | -12.17 | 279 | -4.97 | 593 | -17.14 | 243 | -7.44 | KILL |
| NCAAB | p>=0.90|any | 1790 | 1.00 | 1819 | 8.13 | 3609 | 9.13 | 1563 | 6.22 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NCAAB | p>=0.90|narrow_le_0.02 | 985 | 0.73 | 1001 | 5.03 | 1986 | 5.76 | 838 | 2.53 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NCAAB | p>=0.93|any | 1157 | -1.25 | 1183 | 3.18 | 2340 | 1.92 | 1036 | 3.70 | KILL |
| NCAAB | p>=0.93|narrow_le_0.02 | 622 | 1.12 | 642 | 0.37 | 1264 | 1.49 | 569 | 0.31 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NCAAB | p>=0.95|any | 743 | 6.42 | 767 | 2.89 | 1510 | 9.31 | 646 | -1.16 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NCAAB | p>=0.95|narrow_le_0.02 | 398 | 5.61 | 406 | 1.19 | 804 | 6.80 | 361 | -3.27 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NCAAF | p>=0.90|any | 2286 | 59.85 | 2374 | -32.54 | 4660 | 27.31 | 1962 | -32.56 | KILL |
| NCAAF | p>=0.90|narrow_le_0.02 | 1232 | 31.38 | 1285 | -22.51 | 2517 | 8.87 | 1077 | -21.60 | KILL |
| NCAAF | p>=0.93|any | 1471 | 33.92 | 1549 | -26.93 | 3020 | 7.00 | 1287 | -22.32 | KILL |
| NCAAF | p>=0.93|narrow_le_0.02 | 788 | 17.29 | 823 | -15.06 | 1611 | 2.23 | 681 | -14.11 | KILL |
| NCAAF | p>=0.95|any | 912 | 20.58 | 997 | -22.92 | 1909 | -2.34 | 825 | -12.30 | KILL |
| NCAAF | p>=0.95|narrow_le_0.02 | 499 | 11.11 | 510 | -10.66 | 1009 | 0.45 | 425 | -6.55 | KILL |
| MLB | p>=0.90|any | 1435 | 17.17 | 1446 | 8.29 | 2881 | 25.47 | 1209 | -9.46 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| MLB | p>=0.90|narrow_le_0.02 | 771 | 12.04 | 804 | 11.37 | 1575 | 23.40 | 646 | -2.62 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| MLB | p>=0.93|any | 902 | 6.65 | 969 | 12.30 | 1871 | 18.95 | 798 | 5.00 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| MLB | p>=0.93|narrow_le_0.02 | 491 | 1.71 | 551 | 7.18 | 1042 | 8.89 | 417 | 5.28 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| MLB | p>=0.95|any | 576 | 1.41 | 593 | 10.15 | 1169 | 11.56 | 495 | -0.94 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| MLB | p>=0.95|narrow_le_0.02 | 313 | -0.24 | 328 | 2.63 | 641 | 2.39 | 259 | 0.47 | KILL |

## Scope

`variant_ledger.csv` records all 36 variants with first-half, second-half, full-train, and historical-check metrics, stability verdicts, and failure reasons. Historical check rows never enter selection or sport verdicts. `audit_lane68.py` is self-contained and does not import or depend on Lane 68 files. Every metric is synthetic; this audit cannot establish a real out-of-sample edge, and any live change requires Blaine's approval.
