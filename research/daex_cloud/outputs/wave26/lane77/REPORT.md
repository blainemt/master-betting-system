# Lane 77 — Independent synthetic audit of Lane 74 NCAAF second-half audit

**All rows and every metric in this report are SYNTHETIC.** Research only. No real market data is used, no bets are placed, and no live database or network is accessed. This synthetic audit cannot establish a real out-of-sample edge. Nothing goes live without Blaine's approval.

## Verdict against sport-level pattern: **REPRODUCED**

The independent grid reproduces the reported sport-level pattern: NBA, NFL, NCAAB, and MLB nominate; NHL is KILL; NCAAF is KILL with positive full-train and first-half net profit but a negative second train half; and NCAAF spread <= $0.02 variants do not change the NCAAF verdict. This is measured synthetic progress toward the audit target, not evidence of any real-market edge.

## Rule-check results (synthetic)

| Check | Result | Detail |
|---|---|---|
| sport_level_pattern_matches_reported | PASS | NBA=NOMINATE_FOR_FORWARD_PAPER_TEST, NFL=NOMINATE_FOR_FORWARD_PAPER_TEST, NHL=KILL, NCAAB=NOMINATE_FOR_FORWARD_PAPER_TEST, NCAAF=KILL, MLB=NOMINATE_FOR_FORWARD_PAPER_TEST |
| ncaaf_p090_full_train_positive_after_fees | PASS | net=11.86 |
| ncaaf_p090_first_half_positive | PASS | net=63.99 |
| ncaaf_p090_second_half_negative | PASS | net=-52.14 |
| ncaaf_sport_verdict_still_kill | PASS | KILL |
| ncaaf_spread_le_002_variants_do_not_change_verdict | PASS | p>=0.90:KILL; p>=0.93:KILL; p>=0.95:KILL |
| oct15_check_period_test_defect_reproduces | PASS | defective check n=0, net=0.00; corrected check n=100, net=9.37 |

## October 15 check-period test defect

**The October 15 check-period test defect reproduces: YES.** The supposed good check-period rows are dated 2026-10-15, which belongs to the first train half (`<= 2026-10-31`), not the 2026-12-01..2026-12-26 check period. Rebuilding that pattern gives check n=0 and check net profit $0.00; the assertion `check net_profit > 0` fails while the second-half KILL assertion still passes. With corrected 2026-12-05 rows, check n=100 and check net profit $9.37, and the assertion passes. This is a harvested test-authoring defect, not a fee/profit, split-boundary, or stability-rule defect; the sport-level pattern still reproduces.

## Method and scope

- Deterministic synthetic single-leg rows for NBA, NFL, NHL, NCAAB, NCAAF, and MLB separately, dated on/before 2026-12-26; dates on/after 2026-12-27 are rejected. Train rows end 2026-11-30; first half `<= 2026-10-31`, second half 2026-11-01..2026-11-30; 2026-12-01..2026-12-26 is historical check only.
- Each row has predicted probability P in dollars, bid, ask, spread_width = ask - bid, and a 0/1 outcome. Taker fee is `0.07 * P * (1 - P)` per $1-notional contract, not multiplied by 100. YES profit is `outcome_hit - P - fee`.
- Preregistered variants: P >= 0.90, >= 0.93, >= 0.95, each with any spread and with spread_width <= $0.02 (6 per sport, 36 total). Stable requires both train halves n >= 80 and net profit > 0 AND full train n >= 200 and net profit > 0; otherwise KILL. Sport verdict is NOMINATE if any variant is stable, else KILL.
- The shelved slow-price idea is skipped. No Kalshi combo tickets or Dabble slips are constructed or submitted; *PROT marking, Protected Picks, 16-leg Dabble slips, dollar stakes, and ceiling-rung switching are not exercised in this single-leg diagnostic.

## Independent Lane 77 sport-level verdicts (synthetic)

| Sport | Reported | Lane 77 synthetic | Stable variants |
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
| P>=0.90, any spread | 2253 | 63.99 | 2283 | -52.14 | 4536 | 11.86 | 1958 | -44.13 | KILL |
| P>=0.90, spread<=$0.02 | 1259 | 35.18 | 1300 | -28.57 | 2559 | 6.62 | 1089 | -25.87 | KILL |
| P>=0.93, any spread | 1490 | 42.44 | 1470 | -40.87 | 2960 | 1.57 | 1258 | -24.87 | KILL |
| P>=0.93, spread<=$0.02 | 825 | 24.77 | 841 | -23.20 | 1666 | 1.57 | 691 | -11.66 | KILL |
| P>=0.95, any spread | 954 | 23.27 | 979 | -24.45 | 1933 | -1.17 | 840 | -14.31 | KILL |
| P>=0.95, spread<=$0.02 | 521 | 14.62 | 569 | -17.47 | 1090 | -2.85 | 470 | -6.99 | KILL |

**NCAAF P>=0.90 any-spread:** full-train net $11.86 (ROI +0.28%), first-half net $63.99, second-half net $-52.14. NCAAF is still killed by the negative second train half: YES.

**Spread <= $0.02 variants change the NCAAF sport verdict:** NO. All three NCAAF narrow-spread variants are KILL and the sport remains KILL.

## All sport variants (synthetic)

| Sport | Variant | First n | First net $ | Second n | Second net $ | Full n | Full net $ | Check n | Check net $ | Stability |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| NBA | p>=0.90|any | 1690 | 28.77 | 1666 | 43.59 | 3356 | 72.36 | 1444 | 28.57 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NBA | p>=0.90|narrow_le_0.02 | 953 | 17.22 | 931 | 28.41 | 1884 | 45.63 | 806 | 18.62 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NBA | p>=0.93|any | 1122 | 22.59 | 1110 | 26.40 | 2232 | 48.98 | 918 | 20.01 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NBA | p>=0.93|narrow_le_0.02 | 629 | 13.48 | 621 | 16.80 | 1250 | 30.28 | 522 | 15.07 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NBA | p>=0.95|any | 732 | 15.63 | 742 | 17.83 | 1474 | 33.46 | 601 | 14.18 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NBA | p>=0.95|narrow_le_0.02 | 409 | 8.15 | 423 | 10.70 | 832 | 18.85 | 338 | 7.73 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NFL | p>=0.90|any | 1365 | 26.58 | 1440 | 26.29 | 2805 | 52.87 | 1190 | 4.31 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NFL | p>=0.90|narrow_le_0.02 | 753 | 19.46 | 798 | 12.70 | 1551 | 32.16 | 658 | 1.48 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NFL | p>=0.93|any | 900 | 19.61 | 974 | 14.82 | 1874 | 34.43 | 779 | 3.59 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NFL | p>=0.93|narrow_le_0.02 | 501 | 12.27 | 538 | 7.88 | 1039 | 20.15 | 429 | 0.38 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NFL | p>=0.95|any | 578 | 11.67 | 630 | 10.46 | 1208 | 22.12 | 495 | 6.71 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NFL | p>=0.95|narrow_le_0.02 | 328 | 7.62 | 354 | 6.49 | 682 | 14.11 | 277 | 2.89 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NHL | p>=0.90|any | 1298 | -26.14 | 1280 | -30.77 | 2578 | -56.92 | 1101 | -28.83 | KILL |
| NHL | p>=0.90|narrow_le_0.02 | 729 | -14.75 | 691 | -17.75 | 1420 | -32.50 | 589 | -20.12 | KILL |
| NHL | p>=0.93|any | 834 | -18.11 | 823 | -21.92 | 1657 | -40.03 | 691 | -13.30 | KILL |
| NHL | p>=0.93|narrow_le_0.02 | 479 | -10.53 | 455 | -9.33 | 934 | -19.86 | 373 | -11.20 | KILL |
| NHL | p>=0.95|any | 540 | -15.41 | 500 | -13.11 | 1040 | -28.52 | 464 | -8.14 | KILL |
| NHL | p>=0.95|narrow_le_0.02 | 312 | -8.82 | 282 | -7.02 | 594 | -15.84 | 257 | -6.80 | KILL |
| NCAAB | p>=0.90|any | 1803 | 23.92 | 1837 | 19.77 | 3640 | 43.69 | 1551 | 28.05 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NCAAB | p>=0.90|narrow_le_0.02 | 1015 | 13.36 | 1039 | 12.61 | 2054 | 25.97 | 843 | 12.32 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NCAAB | p>=0.93|any | 1174 | 20.80 | 1200 | 3.14 | 2374 | 23.94 | 1012 | 19.05 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NCAAB | p>=0.93|narrow_le_0.02 | 655 | 11.65 | 660 | 3.30 | 1315 | 14.95 | 562 | 10.84 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NCAAB | p>=0.95|any | 760 | 13.66 | 797 | 11.53 | 1557 | 25.19 | 654 | 12.97 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NCAAB | p>=0.95|narrow_le_0.02 | 431 | 7.07 | 450 | 8.47 | 881 | 15.55 | 364 | 8.68 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| NCAAF | p>=0.90|any | 2253 | 63.99 | 2283 | -52.14 | 4536 | 11.86 | 1958 | -44.13 | KILL |
| NCAAF | p>=0.90|narrow_le_0.02 | 1259 | 35.18 | 1300 | -28.57 | 2559 | 6.62 | 1089 | -25.87 | KILL |
| NCAAF | p>=0.93|any | 1490 | 42.44 | 1470 | -40.87 | 2960 | 1.57 | 1258 | -24.87 | KILL |
| NCAAF | p>=0.93|narrow_le_0.02 | 825 | 24.77 | 841 | -23.20 | 1666 | 1.57 | 691 | -11.66 | KILL |
| NCAAF | p>=0.95|any | 954 | 23.27 | 979 | -24.45 | 1933 | -1.17 | 840 | -14.31 | KILL |
| NCAAF | p>=0.95|narrow_le_0.02 | 521 | 14.62 | 569 | -17.47 | 1090 | -2.85 | 470 | -6.99 | KILL |
| MLB | p>=0.90|any | 1323 | 15.89 | 1300 | 20.58 | 2623 | 36.47 | 1098 | 7.72 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| MLB | p>=0.90|narrow_le_0.02 | 732 | 13.49 | 715 | 11.70 | 1447 | 25.19 | 601 | 2.70 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| MLB | p>=0.93|any | 834 | 10.05 | 834 | 11.64 | 1668 | 21.70 | 724 | 11.77 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| MLB | p>=0.93|narrow_le_0.02 | 463 | 5.09 | 464 | 6.78 | 927 | 11.86 | 401 | 5.65 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| MLB | p>=0.95|any | 521 | 8.53 | 548 | 7.63 | 1069 | 16.16 | 465 | 7.15 | NOMINATE_FOR_FORWARD_PAPER_TEST |
| MLB | p>=0.95|narrow_le_0.02 | 279 | 5.79 | 299 | 3.54 | 578 | 9.33 | 256 | 4.47 | NOMINATE_FOR_FORWARD_PAPER_TEST |

## Scope

`variant_ledger.csv` records all 36 variants with first-half, second-half, full-train, and historical-check metrics, stability verdicts, and failure reasons. Historical check rows never enter selection or sport verdicts. `audit_lane74.py` is self-contained and does not import or depend on Lane 74 files. Every metric is synthetic; this audit cannot establish a real out-of-sample edge, and any live change requires Blaine's approval.
