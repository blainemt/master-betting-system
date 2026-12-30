# Lane 49 — Synthetic calibration and right-tail breakout check

**All data and every metric in this report are SYNTHETIC.** Research only. No bets, no live database access, no real out-of-sample edge is claimed. Nothing goes live without Blaine's approval.

## Scope and preregistered rules

- Core six sports only, analyzed separately with no pooling: NBA, NFL, NHL, NCAAB, NCAAF, MLB. Soccer, tennis, and UFC are rejected.
- Synthetic dates run only through 2026-12-26. The Dec 28 2026 through Feb 25 2027 holdout window is untouched.
- Decisions use only rows dated on/before 2026-11-30. Rows dated 2026-12-01 through 2026-12-26 are a historical check only and are never used to select a sport, threshold, or spread filter.
- Predicted probability P is in dollars. Taker fee is `0.07 * P * (1 - P)` per $1-notional contract. YES profit is `outcome_hit - P - fee` (`1 - P - fee` on a hit, `-P - fee` on a miss). Net profit sums that across rows; ROI is net profit divided by `sum(P + fee)`.
- Calibration uses bins below; the 0.85-0.95 band is split into five 0.02-wide bins (0.85-0.87, 0.87-0.89, 0.89-0.91, 0.91-0.93, 0.93-0.95). ECE is sample-weighted mean absolute calibration gap; Brier is mean squared error of predicted probability against 0/1 outcomes.
- Preregistered right-tail breakout rules: predicted probability >= 0.90, >= 0.93, and >= 0.95, each tested without a spread filter and with a narrow-spread filter of `spread_width <= $0.02`. That is 6 variants per sport and 36 total; every variant is in `variant_ledger.csv`.
- Train-only nomination rule: NOMINATE_FOR_FORWARD_PAPER_TEST only when train n >= 200 and train fee-adjusted net profit > 0; otherwise KILL. The check-period result is descriptive and does not re-select anything.
- Historical results can only KILL an idea or NOMINATE it for a forward paper test. They cannot prove a real edge, and any surviving idea requires a strictly future preregistered paper test.
- This is a single-leg synthetic diagnostic only: no Kalshi combo tickets or Dabble slips are constructed. Any future ticket engine must still keep Protected Picks enabled, mark *PROT on every YES player prop, use exactly 16 legs on Dabble slips, use dollar-only stakes, and switch to a different player rather than dropping to a tighter rung when a safer ceiling rung is at its exposure cap.

## Per-sport summary (synthetic)

| Sport | Rows | Train n | Check n | Train ECE | Train Brier | 0.85-0.95 max abs gap | Train verdict | Check statuses |
|---|---:|---:|---:|---:|---:|---:|---|---|
| NBA | 7200 | 6389 | 811 | 0.0081 | 0.0943 | 0.0201 | NOMINATE_FOR_FORWARD_PAPER_TEST | CHECK_INSUFFICIENT_SAMPLE, CHECK_POSITIVE |
| NFL | 4200 | 3702 | 498 | 0.0121 | 0.0833 | 0.0115 | NOMINATE_FOR_FORWARD_PAPER_TEST | CHECK_INSUFFICIENT_SAMPLE, CHECK_NEGATIVE |
| NHL | 3600 | 3187 | 413 | 0.0181 | 0.1034 | 0.0331 | KILL | CHECK_INSUFFICIENT_SAMPLE, CHECK_POSITIVE |
| NCAAB | 8400 | 7338 | 1062 | 0.0055 | 0.0868 | 0.0062 | NOMINATE_FOR_FORWARD_PAPER_TEST | CHECK_INSUFFICIENT_SAMPLE, CHECK_NEGATIVE |
| NCAAF | 4800 | 4800 | 0 | 0.0076 | 0.0874 | 0.0136 | NOMINATE_FOR_FORWARD_PAPER_TEST | NO_CHECK_ROWS |
| MLB | 5400 | 5400 | 0 | 0.0065 | 0.0896 | 0.0135 | NOMINATE_FOR_FORWARD_PAPER_TEST | NO_CHECK_ROWS |

Train-only sport verdict is NOMINATE_FOR_FORWARD_PAPER_TEST if any of its six variants is nominated on rows through 2026-11-30, otherwise KILL. All rows and metrics are synthetic.

## Calibration bins — training rows through 2026-11-30 (synthetic)

### NBA

| Bin | n | Mean P | Hit rate | Gap (hit - P) | Mean fee | Net profit/contract | ROI after fee |
|---|---:|---:|---:|---:|---:|---:|---:|
| <0.80 | 269 | 0.7900 | 0.7881 | -0.0019 | 0.01161 | -0.01355 | -0.0169 |
| 0.80-0.85 | 628 | 0.8251 | 0.8201 | -0.0051 | 0.01009 | -0.01515 | -0.0181 |
| 0.85-0.87 | 888 | 0.8597 | 0.8502 | -0.0094 | 0.00844 | -0.01788 | -0.0206 |
| 0.87-0.89 | 924 | 0.8800 | 0.8766 | -0.0033 | 0.00739 | -0.01074 | -0.0121 |
| 0.89-0.91 | 926 | 0.8998 | 0.8974 | -0.0024 | 0.00631 | -0.00870 | -0.0096 |
| 0.91-0.93 | 890 | 0.9199 | 0.9101 | -0.0098 | 0.00516 | -0.01494 | -0.0162 |
| 0.93-0.95 | 912 | 0.9401 | 0.9200 | -0.0201 | 0.00394 | -0.02408 | -0.0255 |
| 0.95-0.97 | 527 | 0.9602 | 0.9564 | -0.0039 | 0.00267 | -0.00653 | -0.0068 |
| 0.97-1.00 | 425 | 0.9776 | 0.9906 | 0.0130 | 0.00153 | 0.01148 | 0.0117 |

### NFL

| Bin | n | Mean P | Hit rate | Gap (hit - P) | Mean fee | Net profit/contract | ROI after fee |
|---|---:|---:|---:|---:|---:|---:|---:|
| <0.80 | 161 | 0.7900 | 0.8509 | 0.0609 | 0.01161 | 0.04928 | 0.0615 |
| 0.80-0.85 | 400 | 0.8265 | 0.8425 | 0.0160 | 0.01002 | 0.00599 | 0.0072 |
| 0.85-0.87 | 509 | 0.8598 | 0.8703 | 0.0106 | 0.00844 | 0.00214 | 0.0025 |
| 0.87-0.89 | 532 | 0.8795 | 0.8910 | 0.0115 | 0.00742 | 0.00405 | 0.0046 |
| 0.89-0.91 | 533 | 0.9002 | 0.9062 | 0.0060 | 0.00629 | -0.00027 | -0.0003 |
| 0.91-0.93 | 518 | 0.9201 | 0.9286 | 0.0084 | 0.00514 | 0.00330 | 0.0036 |
| 0.93-0.95 | 508 | 0.9394 | 0.9331 | -0.0064 | 0.00398 | -0.01035 | -0.0110 |
| 0.95-0.97 | 315 | 0.9597 | 0.9556 | -0.0041 | 0.00271 | -0.00684 | -0.0071 |
| 0.97-1.00 | 226 | 0.9776 | 1.0000 | 0.0224 | 0.00153 | 0.02089 | 0.0213 |

### NHL

| Bin | n | Mean P | Hit rate | Gap (hit - P) | Mean fee | Net profit/contract | ROI after fee |
|---|---:|---:|---:|---:|---:|---:|---:|
| <0.80 | 136 | 0.7898 | 0.7426 | -0.0471 | 0.01162 | -0.05873 | -0.0733 |
| 0.80-0.85 | 324 | 0.8256 | 0.7963 | -0.0293 | 0.01006 | -0.03940 | -0.0471 |
| 0.85-0.87 | 464 | 0.8599 | 0.8556 | -0.0043 | 0.00843 | -0.01273 | -0.0147 |
| 0.87-0.89 | 475 | 0.8801 | 0.8611 | -0.0190 | 0.00738 | -0.02642 | -0.0298 |
| 0.89-0.91 | 436 | 0.9001 | 0.8670 | -0.0331 | 0.00629 | -0.03938 | -0.0434 |
| 0.91-0.93 | 433 | 0.9204 | 0.9122 | -0.0081 | 0.00513 | -0.01325 | -0.0143 |
| 0.93-0.95 | 437 | 0.9404 | 0.9176 | -0.0228 | 0.00392 | -0.02673 | -0.0283 |
| 0.95-0.97 | 257 | 0.9600 | 0.9533 | -0.0067 | 0.00269 | -0.00939 | -0.0098 |
| 0.97-1.00 | 225 | 0.9778 | 0.9733 | -0.0044 | 0.00152 | -0.00594 | -0.0061 |

### NCAAB

| Bin | n | Mean P | Hit rate | Gap (hit - P) | Mean fee | Net profit/contract | ROI after fee |
|---|---:|---:|---:|---:|---:|---:|---:|
| <0.80 | 313 | 0.7903 | 0.8275 | 0.0372 | 0.01160 | 0.02559 | 0.0319 |
| 0.80-0.85 | 811 | 0.8253 | 0.8212 | -0.0041 | 0.01008 | -0.01413 | -0.0169 |
| 0.85-0.87 | 1037 | 0.8601 | 0.8621 | 0.0020 | 0.00842 | -0.00643 | -0.0074 |
| 0.87-0.89 | 989 | 0.8802 | 0.8857 | 0.0056 | 0.00738 | -0.00182 | -0.0020 |
| 0.89-0.91 | 1026 | 0.9002 | 0.9064 | 0.0062 | 0.00628 | -0.00010 | -0.0001 |
| 0.91-0.93 | 1055 | 0.9199 | 0.9204 | 0.0005 | 0.00516 | -0.00467 | -0.0050 |
| 0.93-0.95 | 1009 | 0.9400 | 0.9376 | -0.0024 | 0.00395 | -0.00638 | -0.0068 |
| 0.95-0.97 | 614 | 0.9596 | 0.9691 | 0.0094 | 0.00271 | 0.00673 | 0.0070 |
| 0.97-1.00 | 484 | 0.9775 | 0.9835 | 0.0060 | 0.00154 | 0.00446 | 0.0046 |

### NCAAF

| Bin | n | Mean P | Hit rate | Gap (hit - P) | Mean fee | Net profit/contract | ROI after fee |
|---|---:|---:|---:|---:|---:|---:|---:|
| <0.80 | 221 | 0.7909 | 0.7602 | -0.0307 | 0.01158 | -0.04225 | -0.0527 |
| 0.80-0.85 | 487 | 0.8245 | 0.8337 | 0.0092 | 0.01012 | -0.00091 | -0.0011 |
| 0.85-0.87 | 630 | 0.8599 | 0.8587 | -0.0011 | 0.00843 | -0.00955 | -0.0110 |
| 0.87-0.89 | 689 | 0.8802 | 0.8810 | 0.0008 | 0.00738 | -0.00663 | -0.0075 |
| 0.89-0.91 | 684 | 0.9001 | 0.9137 | 0.0136 | 0.00629 | 0.00735 | 0.0081 |
| 0.91-0.93 | 647 | 0.9198 | 0.9134 | -0.0064 | 0.00516 | -0.01156 | -0.0125 |
| 0.93-0.95 | 718 | 0.9399 | 0.9457 | 0.0058 | 0.00395 | 0.00185 | 0.0020 |
| 0.95-0.97 | 414 | 0.9600 | 0.9541 | -0.0058 | 0.00269 | -0.00853 | -0.0089 |
| 0.97-1.00 | 310 | 0.9769 | 0.9903 | 0.0134 | 0.00158 | 0.01185 | 0.0121 |

### MLB

| Bin | n | Mean P | Hit rate | Gap (hit - P) | Mean fee | Net profit/contract | ROI after fee |
|---|---:|---:|---:|---:|---:|---:|---:|
| <0.80 | 216 | 0.7894 | 0.7454 | -0.0440 | 0.01164 | -0.05565 | -0.0695 |
| 0.80-0.85 | 574 | 0.8257 | 0.8188 | -0.0069 | 0.01006 | -0.01699 | -0.0203 |
| 0.85-0.87 | 803 | 0.8597 | 0.8630 | 0.0033 | 0.00844 | -0.00516 | -0.0059 |
| 0.87-0.89 | 755 | 0.8800 | 0.8781 | -0.0019 | 0.00739 | -0.00928 | -0.0105 |
| 0.89-0.91 | 741 | 0.8999 | 0.8988 | -0.0012 | 0.00630 | -0.00746 | -0.0082 |
| 0.91-0.93 | 792 | 0.9196 | 0.9331 | 0.0135 | 0.00518 | 0.00834 | 0.0090 |
| 0.93-0.95 | 791 | 0.9400 | 0.9444 | 0.0044 | 0.00395 | 0.00046 | 0.0005 |
| 0.95-0.97 | 399 | 0.9600 | 0.9624 | 0.0024 | 0.00268 | -0.00031 | -0.0003 |
| 0.97-1.00 | 329 | 0.9775 | 0.9726 | -0.0048 | 0.00154 | -0.00637 | -0.0065 |

## Preregistered right-tail variants (synthetic)

Decision uses only the train columns. Check columns are historical-check context only and never alter selection.

| Sport | Rule | Train n | Train hit | Train mean P | Train net $ | Train ROI | Train verdict | Check n | Check net $ | Check status |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|---|
| NBA | P>=0.90, none | 3205 | 0.9289 | 0.9378 | -41.63 | -0.0138 | KILL | 386 | 7.57 | CHECK_POSITIVE |
| NBA | P>=0.90, narrow | 1708 | 0.9315 | 0.9376 | -17.31 | -0.0108 | KILL | 190 | 6.01 | CHECK_INSUFFICIENT_SAMPLE |
| NBA | P>=0.93, none | 1864 | 0.9464 | 0.9543 | -20.53 | -0.0115 | KILL | 230 | 5.93 | CHECK_POSITIVE |
| NBA | P>=0.93, narrow | 979 | 0.9530 | 0.9544 | -4.32 | -0.0046 | KILL | 119 | 3.25 | CHECK_INSUFFICIENT_SAMPLE |
| NBA | P>=0.95, none | 952 | 0.9716 | 0.9680 | 1.43 | 0.0016 | NOMINATE_FOR_FORWARD_PAPER_TEST | 117 | 2.57 | CHECK_INSUFFICIENT_SAMPLE |
| NBA | P>=0.95, narrow | 504 | 0.9782 | 0.9677 | 4.16 | 0.0085 | NOMINATE_FOR_FORWARD_PAPER_TEST | 55 | 0.68 | CHECK_INSUFFICIENT_SAMPLE |
| NFL | P>=0.90, none | 1849 | 0.9394 | 0.9369 | -2.86 | -0.0016 | KILL | 255 | -0.91 | CHECK_NEGATIVE |
| NFL | P>=0.90, narrow | 966 | 0.9472 | 0.9368 | 6.09 | 0.0067 | NOMINATE_FOR_FORWARD_PAPER_TEST | 123 | -1.55 | CHECK_INSUFFICIENT_SAMPLE |
| NFL | P>=0.93, none | 1049 | 0.9542 | 0.9537 | -2.69 | -0.0027 | KILL | 149 | -2.38 | CHECK_INSUFFICIENT_SAMPLE |
| NFL | P>=0.93, narrow | 551 | 0.9583 | 0.9531 | 1.11 | 0.0021 | NOMINATE_FOR_FORWARD_PAPER_TEST | 66 | -0.08 | CHECK_INSUFFICIENT_SAMPLE |
| NFL | P>=0.95, none | 541 | 0.9741 | 0.9672 | 2.57 | 0.0049 | NOMINATE_FOR_FORWARD_PAPER_TEST | 66 | 1.02 | CHECK_INSUFFICIENT_SAMPLE |
| NFL | P>=0.95, narrow | 272 | 0.9816 | 0.9672 | 3.32 | 0.0126 | NOMINATE_FOR_FORWARD_PAPER_TEST | 29 | 0.87 | CHECK_INSUFFICIENT_SAMPLE |
| NHL | P>=0.90, none | 1570 | 0.9236 | 0.9385 | -29.77 | -0.0201 | KILL | 203 | 1.59 | CHECK_POSITIVE |
| NHL | P>=0.90, narrow | 830 | 0.9289 | 0.9386 | -11.32 | -0.0145 | KILL | 87 | -0.26 | CHECK_INSUFFICIENT_SAMPLE |
| NHL | P>=0.93, none | 919 | 0.9412 | 0.9550 | -15.43 | -0.0175 | KILL | 113 | -0.51 | CHECK_INSUFFICIENT_SAMPLE |
| NHL | P>=0.93, narrow | 484 | 0.9442 | 0.9555 | -6.89 | -0.0149 | KILL | 53 | -0.90 | CHECK_INSUFFICIENT_SAMPLE |
| NHL | P>=0.95, none | 482 | 0.9627 | 0.9683 | -3.75 | -0.0080 | KILL | 67 | -0.07 | CHECK_INSUFFICIENT_SAMPLE |
| NHL | P>=0.95, narrow | 255 | 0.9608 | 0.9686 | -2.54 | -0.0103 | KILL | 34 | 0.03 | CHECK_INSUFFICIENT_SAMPLE |
| NCAAB | P>=0.90, none | 3716 | 0.9411 | 0.9371 | -0.60 | -0.0002 | KILL | 522 | -12.97 | CHECK_NEGATIVE |
| NCAAB | P>=0.90, narrow | 1940 | 0.9387 | 0.9368 | -4.43 | -0.0024 | KILL | 257 | -10.54 | CHECK_NEGATIVE |
| NCAAB | P>=0.93, none | 2107 | 0.9573 | 0.9543 | -0.14 | -0.0001 | KILL | 319 | -5.20 | CHECK_NEGATIVE |
| NCAAB | P>=0.93, narrow | 1087 | 0.9558 | 0.9542 | -1.54 | -0.0015 | KILL | 160 | -4.26 | CHECK_INSUFFICIENT_SAMPLE |
| NCAAB | P>=0.95, none | 1098 | 0.9754 | 0.9675 | 6.29 | 0.0059 | NOMINATE_FOR_FORWARD_PAPER_TEST | 167 | -5.86 | CHECK_INSUFFICIENT_SAMPLE |
| NCAAB | P>=0.95, narrow | 567 | 0.9753 | 0.9673 | 3.28 | 0.0060 | NOMINATE_FOR_FORWARD_PAPER_TEST | 91 | -4.20 | CHECK_INSUFFICIENT_SAMPLE |
| NCAAF | P>=0.90, none | 2430 | 0.9416 | 0.9378 | -0.68 | -0.0003 | KILL | 0 | 0.00 | NO_CHECK_ROWS |
| NCAAF | P>=0.90, narrow | 1237 | 0.9418 | 0.9377 | 0.05 | 0.0000 | NOMINATE_FOR_FORWARD_PAPER_TEST | 0 | 0.00 | NO_CHECK_ROWS |
| NCAAF | P>=0.93, none | 1442 | 0.9577 | 0.9536 | 1.47 | 0.0011 | NOMINATE_FOR_FORWARD_PAPER_TEST | 0 | 0.00 | NO_CHECK_ROWS |
| NCAAF | P>=0.93, narrow | 733 | 0.9577 | 0.9536 | 0.74 | 0.0011 | NOMINATE_FOR_FORWARD_PAPER_TEST | 0 | 0.00 | NO_CHECK_ROWS |
| NCAAF | P>=0.95, none | 724 | 0.9696 | 0.9672 | 0.14 | 0.0002 | NOMINATE_FOR_FORWARD_PAPER_TEST | 0 | 0.00 | NO_CHECK_ROWS |
| NCAAF | P>=0.95, narrow | 359 | 0.9777 | 0.9680 | 2.72 | 0.0078 | NOMINATE_FOR_FORWARD_PAPER_TEST | 0 | 0.00 | NO_CHECK_ROWS |
| MLB | P>=0.90, none | 2675 | 0.9439 | 0.9368 | 8.10 | 0.0032 | NOMINATE_FOR_FORWARD_PAPER_TEST | 0 | 0.00 | NO_CHECK_ROWS |
| MLB | P>=0.90, narrow | 1412 | 0.9426 | 0.9373 | 1.82 | 0.0014 | NOMINATE_FOR_FORWARD_PAPER_TEST | 0 | 0.00 | NO_CHECK_ROWS |
| MLB | P>=0.93, none | 1519 | 0.9552 | 0.9534 | -1.86 | -0.0013 | KILL | 0 | 0.00 | NO_CHECK_ROWS |
| MLB | P>=0.93, narrow | 804 | 0.9602 | 0.9540 | 2.52 | 0.0033 | NOMINATE_FOR_FORWARD_PAPER_TEST | 0 | 0.00 | NO_CHECK_ROWS |
| MLB | P>=0.95, none | 728 | 0.9670 | 0.9679 | -2.22 | -0.0031 | KILL | 0 | 0.00 | NO_CHECK_ROWS |
| MLB | P>=0.95, narrow | 402 | 0.9726 | 0.9678 | 1.07 | 0.0027 | NOMINATE_FOR_FORWARD_PAPER_TEST | 0 | 0.00 | NO_CHECK_ROWS |

## Per-sport verdicts

- **NBA — NOMINATE_FOR_FORWARD_PAPER_TEST via NBA|p>=0.95|all_spreads; NBA|p>=0.95|narrow_le_0.02.** Synthetic train rows: 6389; synthetic check rows: 811. Historical check only (not used to select): p>=0.90|all_spreads=CHECK_POSITIVE, p>=0.90|narrow_le_0.02=CHECK_INSUFFICIENT_SAMPLE, p>=0.93|all_spreads=CHECK_POSITIVE, p>=0.93|narrow_le_0.02=CHECK_INSUFFICIENT_SAMPLE, p>=0.95|all_spreads=CHECK_INSUFFICIENT_SAMPLE, p>=0.95|narrow_le_0.02=CHECK_INSUFFICIENT_SAMPLE.
- **NFL — NOMINATE_FOR_FORWARD_PAPER_TEST via NFL|p>=0.90|narrow_le_0.02; NFL|p>=0.93|narrow_le_0.02; NFL|p>=0.95|all_spreads; NFL|p>=0.95|narrow_le_0.02.** Synthetic train rows: 3702; synthetic check rows: 498. Historical check only (not used to select): p>=0.90|all_spreads=CHECK_NEGATIVE, p>=0.90|narrow_le_0.02=CHECK_INSUFFICIENT_SAMPLE, p>=0.93|all_spreads=CHECK_INSUFFICIENT_SAMPLE, p>=0.93|narrow_le_0.02=CHECK_INSUFFICIENT_SAMPLE, p>=0.95|all_spreads=CHECK_INSUFFICIENT_SAMPLE, p>=0.95|narrow_le_0.02=CHECK_INSUFFICIENT_SAMPLE.
- **NHL — KILL (no preregistered variant had positive train net profit with sufficient sample).** Synthetic train rows: 3187; synthetic check rows: 413. Historical check only (not used to select): p>=0.90|all_spreads=CHECK_POSITIVE, p>=0.90|narrow_le_0.02=CHECK_INSUFFICIENT_SAMPLE, p>=0.93|all_spreads=CHECK_INSUFFICIENT_SAMPLE, p>=0.93|narrow_le_0.02=CHECK_INSUFFICIENT_SAMPLE, p>=0.95|all_spreads=CHECK_INSUFFICIENT_SAMPLE, p>=0.95|narrow_le_0.02=CHECK_INSUFFICIENT_SAMPLE.
- **NCAAB — NOMINATE_FOR_FORWARD_PAPER_TEST via NCAAB|p>=0.95|all_spreads; NCAAB|p>=0.95|narrow_le_0.02.** Synthetic train rows: 7338; synthetic check rows: 1062. Historical check only (not used to select): p>=0.90|all_spreads=CHECK_NEGATIVE, p>=0.90|narrow_le_0.02=CHECK_NEGATIVE, p>=0.93|all_spreads=CHECK_NEGATIVE, p>=0.93|narrow_le_0.02=CHECK_INSUFFICIENT_SAMPLE, p>=0.95|all_spreads=CHECK_INSUFFICIENT_SAMPLE, p>=0.95|narrow_le_0.02=CHECK_INSUFFICIENT_SAMPLE.
- **NCAAF — NOMINATE_FOR_FORWARD_PAPER_TEST via NCAAF|p>=0.90|narrow_le_0.02; NCAAF|p>=0.93|all_spreads; NCAAF|p>=0.93|narrow_le_0.02; NCAAF|p>=0.95|all_spreads; NCAAF|p>=0.95|narrow_le_0.02.** Synthetic train rows: 4800; synthetic check rows: 0. Historical check only (not used to select): p>=0.90|all_spreads=NO_CHECK_ROWS, p>=0.90|narrow_le_0.02=NO_CHECK_ROWS, p>=0.93|all_spreads=NO_CHECK_ROWS, p>=0.93|narrow_le_0.02=NO_CHECK_ROWS, p>=0.95|all_spreads=NO_CHECK_ROWS, p>=0.95|narrow_le_0.02=NO_CHECK_ROWS.
- **MLB — NOMINATE_FOR_FORWARD_PAPER_TEST via MLB|p>=0.90|all_spreads; MLB|p>=0.90|narrow_le_0.02; MLB|p>=0.93|narrow_le_0.02; MLB|p>=0.95|narrow_le_0.02.** Synthetic train rows: 5400; synthetic check rows: 0. Historical check only (not used to select): p>=0.90|all_spreads=NO_CHECK_ROWS, p>=0.90|narrow_le_0.02=NO_CHECK_ROWS, p>=0.93|all_spreads=NO_CHECK_ROWS, p>=0.93|narrow_le_0.02=NO_CHECK_ROWS, p>=0.95|all_spreads=NO_CHECK_ROWS, p>=0.95|narrow_le_0.02=NO_CHECK_ROWS.

## Interpretation

Every number above is a synthetic calibration check, not a market result. A KILL verdict means the synthetic train rows did not clear the preregistered fee-adjusted bar. A NOMINATE verdict only earns a forward paper test on strictly future, untouched dates; it is not evidence of a real edge. The synthetic historical check can only kill an idea or support nomination for that forward paper test. Nothing here should be traded or promoted without Blaine's approval.
