# Lane 74 — Independent synthetic audit of Lane 71 NCAAF findings

**All rows and every metric in this report are SYNTHETIC.** Research only. No real market data is used, no bets are placed, and no live database or network is accessed. This synthetic audit cannot establish a real out-of-sample edge. Nothing goes live without Blaine's approval.

## Verdict against sport-level pattern: **REPRODUCED**

The independent grid reproduces the reported sport-level pattern: NBA, NFL, NCAAB, and MLB nominate; NHL is KILL; NCAAF is KILL with positive full-train and first-half net profit but a negative second train half; and NCAAF spread <= $0.02 variants do not change the NCAAF verdict.

## Rule-check results (synthetic)

| Check | Result | Detail |
|---|---|---|
| sport_level_pattern_matches_reported | PASS | NBA=NOMINATE_FOR_FORWARD_PAPER_TEST, NFL=NOMINATE_FOR_FORWARD_PAPER_TEST, NHL=KILL, NCAAB=NOMINATE_FOR_FORWARD_PAPER_TEST, NCAAF=KILL, MLB=NOMINATE_FOR_FORWARD_PAPER_TEST |
| ncaaf_p090_full_train_positive_after_fees | PASS | net=12.26 |
| ncaaf_p090_first_half_positive | PASS | net=60.50 |
| ncaaf_p090_second_half_negative | PASS | net=-48.24 |
| ncaaf_sport_verdict_still_kill | PASS | KILL |
| ncaaf_spread_le_002_variants_do_not_change_verdict | PASS | p>=0.90:KILL; p>=0.93:KILL; p>=0.95:KILL |
| oct15_check_period_test_defect_reproduces | PASS | defective check n=0, net=0.00; corrected check n=100, net=9.37 |

## October 15 check-period test defect

**The October 15 check-period test defect reproduces: YES.** In the harvested Lane 68/Lane 71 test pattern, the supposed good check-period rows are dated 2026-10-15. Those dates are in the first train half (`<= 2026-10-31`), not in the 2026-12-01..2026-12-26 check period, so rebuilding that pattern gives check n=0 and check net profit $0.00; the assertion `check net_profit > 0` fails while the second-half KILL assertion still passes. With corrected 2026-12-05 check rows, check n=100 and check net profit $9.37, and the assertion passes. This is a test-authoring defect in the harvested test, not a defect in the fee/profit formula, split logic, or stability rule; the sport-level pattern still reproduces.

## Method and scope

- Deterministic synthetic single-leg rows for NBA, NFL, NHL, NCAAB, NCAAF, and MLB separately, dated on/before 2026-12-26; dates on/after 2026-12-27 are rejected. Train rows end 2026-11-30; first half `<= 2026-10-31`, second half 2026-11-01..2026-11-30; 2026-12-01..2026-12-26 is historical check only.
- Each row has predicted probability P in dollars, bid, ask, spread_width = ask - bid, and a 0/1 outcome. Taker fee is `0.07 * P * (1 - P)` per $1-notional contract, not multiplied by 100. YES profit is `outcome_hit - P - fee`.
- Preregistered variants: P >= 0.90, >= 0.93, >= 0.95, each with any spread and with spread_width <= $0.02 (6 per sport, 36 total). Stable requires both train halves n >= 80 and net profit > 0 AND full train n >= 200 and net profit > 0; otherwise KILL. Sport verdict is NOMINATE if any variant is stable, else KILL.
- The shelved slow-price idea is skipped. No Kalshi combo tickets or Dabble slips are constructed or submitted; *PROT marking, Protected Picks, 16-leg Dabble slips, dollar stakes, and ceiling-rung switching are not exercised in this single-leg diagnostic.

## Independent Lane 74 sport-level verdicts (synthetic)

| Sport | Reported | Lane 74 synthetic | Stable variants |
|---|---|---|---|
| NBA | NOMINATE_FOR_FORWARD_PAPER_TEST | NOMINATE_FOR_FORWARD_PAPER_TEST | NBA|p>=0.90|any, NBA|p>=0.90|narrow_le_0.02, NBA|p>=0.93|any, NBA|p>=0.93|narrow_le_0.02, NBA|p>=0.95|any, NBA|p>=0.95|narrow_le_0.02 |
| NFL | NOMINATE_FOR_FORWARD_PAPER_TEST | NOMINATE_FOR_FORWARD_PAPER_TEST | NFL|p>=0.90|any, NFL|p>=0.90|narrow_le_0.02, NFL|p>=0.93|any, NFL|p>=0.93|narrow_le_0.02, NFL|p>=0.95|any, NFL|p>=0.95|narrow_le_0.02 |
| NHL | KILL | KILL | none |
| NCAAB | NOMINATE_FOR_FORWARD_PAPER_TEST | NOMINATE_FOR_FORWARD_PAPER_TEST | NCAAB|p>=0.90|any, NCAAB|p>=0.90|narrow_le_0.02, NCAAB|p>=0.93|any, NCAAB|p>=0.93|narrow_le_0.02, NCAAB|p>=0.95|any, NCAAB|p>=0.95|narrow_le_0.02 |
| NCAAF | KILL | KILL | none |
| MLB | NOMINATE_FOR_FORWARD_PAPER_TEST | NOMINATE_FOR_FORWARD_PAPER_TEST | MLB|p>=0.90|any, MLB|p>=0.90|narrow_le_0.02, MLB|p>=0.93|any, MLB|p>=0.93|narrow_le_0.02, MLB|p>=0.95|any, MLB|p>=0.95|narrow_le_0.02 |

## NCAAF second-half result (synthetic)

| Variant | First n | First net $ | Second n | Second net $ | Full n | Full net $ | Check n | Check net $ (historical only) | Stability |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| P>=0.90, any spread | 2209 | 60.50 | 2247 | -48.24 | 4456 | 12.26 | 1936 | -77.36 | KILL |
| P>=0.90, spread<=$0.02 | 1293 | 31.25 | 1253 | -27.21 | 2546 | 4.04 | 1024 | -48.39 | KILL |
| P>=0.93, any spread | 1474 | 38.91 | 1504 | -31.33 | 2978 | 7.58 | 1273 | -51.98 | KILL |
| P>=0.93, spread<=$0.02 | 849 | 18.86 | 832 | -19.79 | 1681 | -0.93 | 680 | -37.69 | KILL |
| P>=0.95, any spread | 920 | 19.71 | 951 | -23.41 | 1871 | -3.71 | 846 | -25.94 | KILL |
| P>=0.95, spread<=$0.02 | 525 | 9.65 | 518 | -12.51 | 1043 | -2.86 | 444 | -17.92 | KILL |

**NCAAF P>=0.90 any-spread:** full-train net $12.26 (ROI +0.29%), first-half net $60.50, second-half net $-48.24. NCAAF is still killed by the negative second train half: YES.

**Spread <= $0.02 variants change the NCAAF sport verdict:** NO. All three NCAAF narrow-spread variants are KILL and the sport remains KILL.

## All sport variants (synthetic)

| Sport | Variant | First n | First net $ | Second n | Second net $ | Full n | Full net $ | Check n | Check net $ | Stability |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| NBA | p>=0.90|any | 1627 | 31.46 | 1602 | 11.65 | 3229 | 43.11 | 1405 | 28.71 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NBA | p>=0.90|narrow_le_0.02 | 887 | 15.33 | 871 | 5.47 | 1758 | 20.80 | 814 | 19.29 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NBA | p>=0.93|any | 1020 | 11.80 | 1049 | 15.76 | 2069 | 27.55 | 915 | 16.76 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NBA | p>=0.93|narrow_le_0.02 | 563 | 5.37 | 581 | 9.35 | 1144 | 14.71 | 540 | 9.58 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NBA | p>=0.95|any | 646 | 9.80 | 664 | 11.26 | 1310 | 21.06 | 591 | 11.63 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NBA | p>=0.95|narrow_le_0.02 | 341 | 5.94 | 383 | 5.24 | 724 | 11.18 | 354 | 6.20 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NFL | p>=0.90|any | 1372 | 30.60 | 1365 | 15.05 | 2737 | 45.65 | 1126 | 16.84 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NFL | p>=0.90|narrow_le_0.02 | 752 | 18.45 | 783 | 12.58 | 1535 | 31.04 | 641 | 10.60 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NFL | p>=0.93|any | 929 | 23.21 | 847 | 6.98 | 1776 | 30.19 | 747 | 10.59 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NFL | p>=0.93|narrow_le_0.02 | 502 | 12.45 | 468 | 6.62 | 970 | 19.07 | 427 | 4.60 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NFL | p>=0.95|any | 587 | 17.04 | 535 | 6.40 | 1122 | 23.44 | 482 | 8.51 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NFL | p>=0.95|narrow_le_0.02 | 324 | 9.51 | 288 | 4.45 | 612 | 13.95 | 272 | 5.79 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NHL | p>=0.90|any | 1262 | -30.21 | 1248 | -32.36 | 2510 | -62.57 | 1052 | -25.82 | KILL |
| NHL | p>=0.90|narrow_le_0.02 | 703 | -24.93 | 697 | -16.41 | 1400 | -41.34 | 579 | -7.97 | KILL |
| NHL | p>=0.93|any | 842 | -26.75 | 822 | -17.17 | 1664 | -43.93 | 687 | -9.94 | KILL |
| NHL | p>=0.93|narrow_le_0.02 | 472 | -18.31 | 467 | -8.70 | 939 | -27.01 | 372 | -1.62 | KILL |
| NHL | p>=0.95|any | 513 | -17.28 | 533 | -9.54 | 1046 | -26.81 | 445 | -5.67 | KILL |
| NHL | p>=0.95|narrow_le_0.02 | 284 | -11.86 | 309 | -5.72 | 593 | -17.58 | 240 | -1.13 | KILL |
| NCAAB | p>=0.90|any | 1772 | 14.05 | 1821 | 19.73 | 3593 | 33.78 | 1513 | 27.61 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NCAAB | p>=0.90|narrow_le_0.02 | 1002 | 10.90 | 1023 | 8.71 | 2025 | 19.60 | 848 | 8.84 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NCAAB | p>=0.93|any | 1138 | 11.54 | 1176 | 16.78 | 2314 | 28.32 | 1022 | 18.57 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NCAAB | p>=0.93|narrow_le_0.02 | 660 | 5.55 | 655 | 10.66 | 1315 | 16.22 | 576 | 9.27 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NCAAB | p>=0.95|any | 724 | 4.35 | 749 | 9.87 | 1473 | 14.22 | 655 | 9.01 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NCAAB | p>=0.95|narrow_le_0.02 | 431 | 0.77 | 412 | 6.07 | 843 | 6.84 | 379 | 5.17 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NCAAF | p>=0.90|any | 2209 | 60.50 | 2247 | -48.24 | 4456 | 12.26 | 1936 | -77.36 | KILL |
| NCAAF | p>=0.90|narrow_le_0.02 | 1293 | 31.25 | 1253 | -27.21 | 2546 | 4.04 | 1024 | -48.39 | KILL |
| NCAAF | p>=0.93|any | 1474 | 38.91 | 1504 | -31.33 | 2978 | 7.58 | 1273 | -51.98 | KILL |
| NCAAF | p>=0.93|narrow_le_0.02 | 849 | 18.86 | 832 | -19.79 | 1681 | -0.93 | 680 | -37.69 | KILL |
| NCAAF | p>=0.95|any | 920 | 19.71 | 951 | -23.41 | 1871 | -3.71 | 846 | -25.94 | KILL |
| NCAAF | p>=0.95|narrow_le_0.02 | 525 | 9.65 | 518 | -12.51 | 1043 | -2.86 | 444 | -17.92 | KILL |
| MLB | p>=0.90|any | 1385 | 25.42 | 1317 | 15.06 | 2702 | 40.48 | 1132 | 9.83 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| MLB | p>=0.90|narrow_le_0.02 | 773 | 9.50 | 771 | 13.66 | 1544 | 23.17 | 633 | 2.37 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| MLB | p>=0.93|any | 899 | 21.86 | 868 | 7.20 | 1767 | 29.06 | 754 | 9.90 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| MLB | p>=0.93|narrow_le_0.02 | 489 | 11.91 | 501 | 6.11 | 990 | 18.02 | 417 | 3.23 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| MLB | p>=0.95|any | 567 | 15.25 | 565 | 14.16 | 1132 | 29.41 | 500 | 7.51 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| MLB | p>=0.95|narrow_le_0.02 | 309 | 8.89 | 336 | 7.87 | 645 | 16.76 | 266 | 3.73 | NOMINATE_FOR_FORWARD_PAPER_TEST |

## Scope

`variant_ledger.csv` records all 36 variants with first-half, second-half, full-train, and historical-check metrics, stability verdicts, and failure reasons. Historical check rows never enter selection or sport verdicts. `audit_lane71.py` is self-contained and does not import or depend on Lane 71 files. Every metric is synthetic; this audit cannot establish a real out-of-sample edge, and any live change requires Blaine's approval.
