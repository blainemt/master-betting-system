# FBQ-191 - Inverse adverse-selection screen on large positive (p_model - p_market) gaps

Generated: 2026-12-22T01:10:24.584391+00:00  |  Runtime: 10.1s  |  Verdict: **DEPLOYABLE FIX**

## Bottom line

**DEPLOYABLE FIX (calibration only)** for pooled veto variants: veto_gap_gt_0.00, veto_gap_gt_0.05, veto_gap_gt_0.10. They improve the model's Brier score and reduce the loss rate in both F1 and F2 with date-clustered 95% CIs excluding zero and BH q<=0.05. **No EDGE:** post-fee ROI is negative for every variant and fold, the policy Brier is still slightly worse than the plain market Brier, and the gain is entirely NCAAB: NBA contributes essentially nothing (slightly negative at tau=0.02 in both folds). Across the full per-sport test family Holm rejects nothing.

## Data and fixed split

| source | rows raw | rows used | note |
|---|---:|---:|---|
| nba_sharp | 73,943 | 69,880 |  |
| nhl_nfl_fbq014 | 38,972 | 5,042 | model_all strategy, NHL+NFL only |
| ncaab_fs_parlay | 68,286 | 34,143 | YES/NO pair collapsed to model-preferred side |

Folds: **F1** = 2024-25 test season (NFL 2024), **F2** = 2025-26 test season (NFL 2025), **PRE** = NBA 2023-24 (pre-fold, NBA only), **FWD** = Dec 1-16 2026 Kalshi real-ask panel (zero refit). Rows on calendar Nov 28-29 were excluded (1,336 historical rows). Zero gid overlap between folds: NBA {'F1-F2': 0, 'F1-PRE': 0, 'F2-PRE': 0}, NCAAB {'F1-F2': 0}, NFL {'F1-F2': 0}, NHL {'F1-F2': 0}.

One row per market: NCAAB YES/NO pairs are collapsed to the model-preferred side; NBA main lines use the model-preferred side; NHL/NFL fbq014 rows are already one side per prop. `p_market` is the no-vig market probability (NV consensus, fair, or fbq014 p_nv). `price` is the executable proxy (best book price or Kalshi ask).

Data note: the four listed full-season feature panels were inspected first. `fs_nba_base` has 73,943 NBA main-line props but no per-leg model probability (`sharp_legs.parquet` is its scored derivative); `fs_nhl_dataset` and `fs_nfl_dataset` carry player-game features with only game-level closing prices; `fs_ncaab_features` is game-level with no prices. Per-leg `(p_model, p_market, hit)` triples therefore come from existing out-of-sample scored panels - `sharp_legs` (NBA), `fbq014_oos_selected` (NHL/NFL walk-forward cascade) and `fs_parlay_legs` (NCAAB) - and `data/real_kalshi_combos.jsonl` is read read-only for the Exp 305 reproduction. No SQLite database was opened.

## Panel summary

| sport|fold | n | games | dates | hit | p_mkt | p_mod | gap pp | gap sd pp | Brier mkt | Brier mod | ROI taker |
|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA|F1 | 24,800 | 435 | 161 | 0.5540 | 0.5458 | 0.5570 | +1.12pp | 1.78 | 0.2448 | 0.2445 | -5.71% |
| NBA|F2 | 23,272 | 428 | 159 | 0.5529 | 0.5451 | 0.5558 | +1.06pp | 1.72 | 0.2454 | 0.2452 | -5.84% |
| NBA|PRE | 21,018 | 370 | 133 | 0.5574 | 0.5449 | 0.5558 | +1.08pp | 1.84 | 0.2452 | 0.2446 | -5.38% |
| NCAAB|F1 | 16,950 | 5688 | 149 | 0.5731 | 0.5660 | 0.6364 | +7.05pp | 7.99 | 0.2257 | 0.2370 | -6.17% |
| NCAAB|F2 | 16,716 | 5646 | 145 | 0.5640 | 0.5671 | 0.6450 | +7.80pp | 8.29 | 0.2268 | 0.2416 | -7.77% |
| NFL|F1 | 1,637 | 112 | 29 | 0.4808 | 0.4972 | 0.5342 | +3.70pp | 2.96 | 0.2470 | 0.2490 | -10.62% |
| NFL|F2 | 1,655 | 116 | 29 | 0.5045 | 0.4998 | 0.5213 | +2.15pp | 1.66 | 0.2463 | 0.2467 | -6.54% |
| NHL|F1 | 826 | 85 | 85 | 0.5291 | 0.5052 | 0.5617 | +5.64pp | 3.01 | 0.2432 | 0.2448 | -3.68% |
| NHL|F2 | 855 | 84 | 84 | 0.5322 | 0.5079 | 0.5508 | +4.29pp | 2.45 | 0.2450 | 0.2461 | -3.79% |

## Gap bins (pooled across sports)

### PRE

| bin | n | gap | p_mkt | hit | hit-p_mkt | date CI | Brier mkt | Brier mod | ROI taker | ROI date CI |
|---|---|---|---|---|---|---|---|---|---|---|
| <-5pp | 5 | -5.25pp | 0.578 | 0.600 | +2.20pp | n/a | 0.2468 | 0.2506 | -4.49% | n/a |
| -5..-2pp | 833 | -2.55pp | 0.550 | 0.523 | -2.70pp | [-5.01, -0.51] | 0.2501 | 0.2493 | -11.99% | [-15.9, -8.3] |
| -2..0pp | 5,903 | -0.96pp | 0.554 | 0.543 | -1.13pp | [-1.94, -0.34] | 0.2473 | 0.2470 | -9.33% | [-10.7, -8.0] |
| 0..+2pp | 6,949 | +1.30pp | 0.535 | 0.549 | +1.39pp | [+0.65, +2.10] | 0.2460 | 0.2458 | -5.06% | [-6.3, -3.9] |
| +2..+5pp | 7,093 | +2.83pp | 0.547 | 0.581 | +3.40pp | [+2.67, +4.13] | 0.2423 | 0.2412 | -1.82% | [-3.1, -0.6] |
| >+5pp | 235 | +6.14pp | 0.543 | 0.600 | +5.68pp | [+2.08, +10.36] | 0.2426 | 0.2394 | +1.89% | [-4.2, +9.8] |

### F1

| bin | n | gap | p_mkt | hit | hit-p_mkt | date CI | Brier mkt | Brier mod | ROI taker | ROI date CI |
|---|---|---|---|---|---|---|---|---|---|---|
| <-5pp | 882 | -11.41pp | 0.785 | 0.790 | +0.56pp | [-0.89, +1.83] | 0.1452 | 0.1616 | -5.16% | [-6.9, -3.6] |
| -5..-2pp | 1,238 | -2.84pp | 0.606 | 0.597 | -0.95pp | [-2.67, +0.86] | 0.2209 | 0.2212 | -8.33% | [-11.0, -5.5] |
| -2..0pp | 7,488 | -0.93pp | 0.560 | 0.551 | -0.89pp | [-1.60, -0.22] | 0.2433 | 0.2431 | -8.51% | [-9.7, -7.4] |
| 0..+2pp | 11,012 | +1.24pp | 0.536 | 0.548 | +1.11pp | [+0.55, +1.73] | 0.2432 | 0.2431 | -5.22% | [-6.2, -4.2] |
| +2..+5pp | 12,420 | +3.04pp | 0.553 | 0.566 | +1.37pp | [+0.83, +1.94] | 0.2370 | 0.2371 | -4.92% | [-5.8, -4.0] |
| >+5pp | 11,173 | +11.37pp | 0.533 | 0.542 | +0.87pp | [+0.26, +1.45] | 0.2379 | 0.2535 | -6.15% | [-7.2, -5.1] |

### F2

| bin | n | gap | p_mkt | hit | hit-p_mkt | date CI | Brier mkt | Brier mod | ROI taker | ROI date CI |
|---|---|---|---|---|---|---|---|---|---|---|
| <-5pp | 749 | -11.70pp | 0.807 | 0.824 | +1.64pp | [+0.11, +3.02] | 0.1301 | 0.1499 | -3.61% | [-5.5, -2.0] |
| -5..-2pp | 1,062 | -2.81pp | 0.600 | 0.605 | +0.57pp | [-1.01, +2.18] | 0.2257 | 0.2268 | -5.93% | [-8.4, -3.4] |
| -2..0pp | 7,155 | -0.91pp | 0.558 | 0.546 | -1.11pp | [-1.70, -0.51] | 0.2446 | 0.2445 | -9.12% | [-10.1, -8.1] |
| 0..+2pp | 11,071 | +1.21pp | 0.535 | 0.542 | +0.65pp | [+0.07, +1.19] | 0.2439 | 0.2438 | -5.99% | [-7.0, -5.1] |
| +2..+5pp | 11,615 | +3.05pp | 0.552 | 0.572 | +1.98pp | [+1.40, +2.64] | 0.2372 | 0.2370 | -3.89% | [-4.9, -2.8] |
| >+5pp | 10,846 | +12.15pp | 0.540 | 0.532 | -0.77pp | [-1.36, -0.16] | 0.2376 | 0.2588 | -8.87% | [-9.9, -7.8] |

### hit - p_market (pp) by sport and bin

**PRE**

| sport | <-5pp | -5..-2pp | -2..0pp | 0..+2pp | +2..+5pp | >+5pp | n |
|---|---|---|---|---|---|---|---|
| NBA | - | -2.70pp | -1.13pp | +1.39pp | +3.40pp | +5.68pp | 21018 |

**F1**

| sport | <-5pp | -5..-2pp | -2..0pp | 0..+2pp | +2..+5pp | >+5pp | n |
|---|---|---|---|---|---|---|---|
| NBA | - | -2.75pp | -1.33pp | +1.76pp | +1.77pp | +6.62pp | 24800 |
| NHL | - | - | - | +5.71pp | +1.16pp | +2.38pp | 826 |
| NCAAB | +0.69pp | +2.56pp | +3.45pp | -0.49pp | +1.11pp | +0.54pp | 16950 |
| NFL | - | - | - | -4.35pp | -2.80pp | +3.23pp | 1637 |

**F2**

| sport | <-5pp | -5..-2pp | -2..0pp | 0..+2pp | +2..+5pp | >+5pp | n |
|---|---|---|---|---|---|---|---|
| NBA | - | -0.07pp | -1.41pp | +0.97pp | +2.65pp | -5.25pp | 23272 |
| NHL | - | - | - | +2.03pp | +4.05pp | +0.59pp | 855 |
| NCAAB | +1.52pp | +1.83pp | +2.36pp | -0.49pp | -0.14pp | -0.69pp | 16716 |
| NFL | - | - | - | -0.25pp | +2.86pp | -8.09pp | 1655 |

## Policy tests (pooled)

Veto: keep legs with `gap <= tau`; the policy probability is the model on kept legs and the market on vetoed legs. Shrink: `p_post = p_market + w*gap`, `w = 1/(1+(|gap|/g0)^2)`; bet when `p_post >= price`. `dBrier` is the Brier improvement of the policy over the unfiltered model (positive = better); `dLoss` is the reduction in loss rate (positive = fewer losses); ROI is post-fee at the executable proxy. CIs are date-clustered 95% bootstrap (B=1,000); q is BH across all pooled+sport tests.

### F1

| variant | n_sel | share | dBrier | dBrier CI | q | dLoss | dLoss CI | q(loss) | ROI | ROI CI | ROI maker |
|---|---|---|---|---|---|---|---|---|---|---|---|
| veto_gap_gt_0.00 | 9,608 | 0.217 | +0.00395 | [+0.00351, +0.00441] | 0.005 | +0.0209 | [+0.0140, +0.0273] | 0.005 | -8.08% | [-9.0, -7.2] | -5.17% |
| veto_gap_gt_0.02 | 20,620 | 0.466 | +0.00397 | [+0.00355, +0.00443] | 0.005 | +0.0041 | [+0.0005, +0.0076] | 0.050 | -6.61% | [-7.3, -5.9] | -3.47% |
| veto_gap_gt_0.05 | 33,040 | 0.747 | +0.00392 | [+0.00350, +0.00438] | 0.005 | +0.0056 | [+0.0037, +0.0075] | 0.005 | -5.98% | [-6.6, -5.4] | -2.80% |
| veto_gap_gt_0.10 | 38,743 | 0.876 | +0.00363 | [+0.00321, +0.00405] | 0.005 | +0.0068 | [+0.0054, +0.0081] | 0.005 | -5.65% | [-6.2, -5.1] | -2.46% |
| shrink_g0_0.02 | 3,070 | 0.069 | +0.00437 | [+0.00393, +0.00486] | 0.005 | -0.0353 | [-0.0448, -0.0259] | 1.000 | -3.48% | [-5.4, -1.6] | +0.22% |
| shrink_g0_0.05 | 10,014 | 0.226 | +0.00435 | [+0.00393, +0.00480] | 0.005 | -0.0337 | [-0.0389, -0.0280] | 1.000 | -4.40% | [-5.6, -3.2] | -0.78% |
| shrink_g0_0.10 | 21,446 | 0.485 | +0.00391 | [+0.00355, +0.00430] | 0.005 | -0.0232 | [-0.0262, -0.0199] | 1.000 | -5.67% | [-6.4, -5.0] | -2.25% |
| shrink_g0_0.20 | 22,349 | 0.505 | +0.00275 | [+0.00249, +0.00301] | 0.005 | -0.0191 | [-0.0220, -0.0160] | 1.000 | -5.61% | [-6.3, -4.9] | -2.24% |

### F2

| variant | n_sel | share | dBrier | dBrier CI | q | dLoss | dLoss CI | q(loss) | ROI | ROI CI | ROI maker |
|---|---|---|---|---|---|---|---|---|---|---|---|
| veto_gap_gt_0.00 | 8,966 | 0.211 | +0.00534 | [+0.00473, +0.00594] | 0.005 | +0.0217 | [+0.0139, +0.0296] | 0.005 | -8.10% | [-9.0, -7.2] | -5.18% |
| veto_gap_gt_0.02 | 20,037 | 0.471 | +0.00537 | [+0.00475, +0.00596] | 0.005 | +0.0025 | [-0.0012, +0.0060] | 0.312 | -6.98% | [-7.6, -6.4] | -3.83% |
| veto_gap_gt_0.05 | 31,652 | 0.745 | +0.00542 | [+0.00482, +0.00601] | 0.005 | +0.0077 | [+0.0057, +0.0097] | 0.005 | -5.85% | [-6.4, -5.3] | -2.65% |
| veto_gap_gt_0.10 | 36,709 | 0.864 | +0.00477 | [+0.00422, +0.00532] | 0.005 | +0.0069 | [+0.0055, +0.0084] | 0.005 | -6.09% | [-6.6, -5.5] | -2.92% |
| shrink_g0_0.02 | 2,494 | 0.059 | +0.00579 | [+0.00513, +0.00644] | 0.005 | -0.0161 | [-0.0270, -0.0044] | 1.000 | -1.39% | [-3.3, +0.8] | +2.35% |
| shrink_g0_0.05 | 8,699 | 0.205 | +0.00566 | [+0.00505, +0.00628] | 0.005 | -0.0298 | [-0.0350, -0.0243] | 1.000 | -4.42% | [-5.6, -3.2] | -0.81% |
| shrink_g0_0.10 | 20,658 | 0.486 | +0.00505 | [+0.00452, +0.00558] | 0.005 | -0.0148 | [-0.0185, -0.0114] | 1.000 | -6.21% | [-7.0, -5.4] | -2.90% |
| shrink_g0_0.20 | 21,314 | 0.502 | +0.00362 | [+0.00324, +0.00399] | 0.005 | -0.0125 | [-0.0161, -0.0090] | 1.000 | -6.07% | [-6.8, -5.3] | -2.76% |

### Per-sport policy snapshot (date-clustered, descriptive)

| sport | fold | variant | n_sel | dBrier | dBrier CI | dLoss | dLoss CI | ROI |
|---|---|---|---|---|---|---|---|---|
| NBA | F1 | veto_gap_gt_0.02 | 16,176 | -0.00012 | [-0.00024, +0.00003] | -0.0084 | [-0.0112, -0.0055] | -6.68% |
| NBA | F1 | veto_gap_gt_0.05 | 24,534 | -0.00004 | [-0.00009, +0.00001] | -0.0006 | [-0.0010, -0.0003] | -5.81% |
| NBA | F1 | shrink_g0_0.02 | 2,838 | -0.00008 | [-0.00017, +0.00003] | -0.0279 | [-0.0376, -0.0184] | -3.56% |
| NBA | F1 | shrink_g0_0.05 | 6,043 | +0.00001 | [-0.00004, +0.00006] | -0.0178 | [-0.0238, -0.0113] | -3.58% |
| NBA | F2 | veto_gap_gt_0.02 | 15,536 | -0.00017 | [-0.00031, -0.00003] | -0.0112 | [-0.0136, -0.0086] | -7.31% |
| NBA | F2 | veto_gap_gt_0.05 | 23,130 | +0.00007 | [+0.00003, +0.00011] | +0.0004 | [+0.0001, +0.0007] | -5.78% |
| NBA | F2 | shrink_g0_0.02 | 2,250 | -0.00003 | [-0.00014, +0.00007] | -0.0063 | [-0.0165, +0.0053] | -0.49% |
| NBA | F2 | shrink_g0_0.05 | 5,203 | +0.00005 | [-0.00000, +0.00010] | +0.0002 | [-0.0061, +0.0072] | -1.02% |
| NCAAB | F1 | veto_gap_gt_0.02 | 3,761 | +0.01029 | [+0.00932, +0.01128] | +0.0775 | [+0.0677, +0.0883] | -5.47% |
| NCAAB | F1 | veto_gap_gt_0.05 | 6,973 | +0.01015 | [+0.00918, +0.01116] | +0.0457 | [+0.0397, +0.0517] | -5.48% |
| NCAAB | F1 | shrink_g0_0.05 | 3,066 | +0.01109 | [+0.01013, +0.01212] | -0.0623 | [-0.0729, -0.0517] | -6.43% |
| NCAAB | F2 | veto_gap_gt_0.02 | 3,370 | +0.01378 | [+0.01254, +0.01499] | +0.0835 | [+0.0679, +0.0978] | -5.60% |
| NCAAB | F2 | veto_gap_gt_0.05 | 6,405 | +0.01352 | [+0.01229, +0.01472] | +0.0467 | [+0.0384, +0.0550] | -6.41% |
| NCAAB | F2 | shrink_g0_0.05 | 2,680 | +0.01419 | [+0.01293, +0.01545] | -0.0785 | [-0.0884, -0.0677] | -10.83% |
| NFL | F1 | veto_gap_gt_0.02 | 586 | +0.00170 | [-0.00048, +0.00397] | -0.0268 | [-0.0448, -0.0093] | -15.56% |
| NFL | F1 | veto_gap_gt_0.05 | 1,173 | +0.00061 | [-0.00120, +0.00244] | -0.0195 | [-0.0294, -0.0107] | -14.15% |
| NFL | F1 | shrink_g0_0.02 | 173 | +0.00167 | [-0.00030, +0.00369] | -0.0357 | [-0.0833, +0.0117] | -9.57% |
| NFL | F1 | shrink_g0_0.05 | 603 | +0.00139 | [+0.00001, +0.00283] | +0.0085 | [-0.0079, +0.0251] | -5.32% |
| NFL | F2 | veto_gap_gt_0.02 | 980 | +0.00039 | [-0.00057, +0.00133] | -0.0086 | [-0.0250, +0.0081] | -7.82% |
| NFL | F2 | veto_gap_gt_0.05 | 1,573 | +0.00065 | [+0.00022, +0.00101] | +0.0047 | [+0.0009, +0.0080] | -5.71% |
| NFL | F2 | shrink_g0_0.02 | 176 | +0.00046 | [-0.00029, +0.00121] | -0.0443 | [-0.0927, +0.0024] | -8.97% |
| NFL | F2 | shrink_g0_0.05 | 509 | +0.00045 | [+0.00007, +0.00083] | -0.0252 | [-0.0435, -0.0038] | -8.26% |
| NHL | F1 | veto_gap_gt_0.02 | 97 | +0.00177 | [-0.00098, +0.00458] | +0.0276 | [-0.0324, +0.0845] | +2.74% |
| NHL | F1 | veto_gap_gt_0.05 | 360 | +0.00165 | [-0.00089, +0.00409] | +0.0098 | [-0.0157, +0.0342] | -3.61% |
| NHL | F1 | shrink_g0_0.02 | 58 | +0.00190 | [-0.00064, +0.00449] | +0.0744 | [+0.0004, +0.1501] | +20.60% |
| NHL | F1 | shrink_g0_0.05 | 302 | +0.00211 | [+0.00021, +0.00396] | -0.0291 | [-0.0544, -0.0036] | +1.98% |
| NHL | F2 | veto_gap_gt_0.02 | 151 | +0.00129 | [-0.00049, +0.00320] | +0.0241 | [-0.0138, +0.0651] | -4.71% |
| NHL | F2 | veto_gap_gt_0.05 | 544 | +0.00168 | [-0.00002, +0.00346] | +0.0193 | [+0.0009, +0.0366] | -2.00% |
| NHL | F2 | shrink_g0_0.02 | 60 | +0.00152 | [-0.00003, +0.00323] | -0.1155 | [-0.1975, -0.0348] | -16.52% |
| NHL | F2 | shrink_g0_0.05 | 307 | +0.00172 | [+0.00065, +0.00283] | -0.0599 | [-0.0865, -0.0322] | -1.13% |

## Multiplicity

552 policy tests (pooled and per-sport; 8 variants, 3 folds [PRE included], 3 metrics, date- and gid-clustered; cells with no selected legs are dropped). BH q<=0.05: 144; Holm<=0.05: 0. The per-sport family is included in the correction, which is conservative. Restricting the family to the 48 pooled date-clustered gate tests, the veto dBrier p=0.001 would give Holm 0.048; across all tests Holm rejects nothing.

## Forward real-ask check (Dec 1-16 2026, Kalshi asks, zero refit)

For Kalshi ask rows `fair == ask`, so the two forward bin tables coincide (shown for completeness).

n=23,807 legs, 663 games, 16 dates, hit=0.7826, mean ask=0.7917, hit-ask=-0.91pp, Brier market/model=0.1455/0.1526, post-fee ROI=-2.92%. By sport: {'NBA': 7146, 'NCAAB': 16294, 'NHL': 367}.

| bin (p_mod - fair) | n | gap | p_mkt | hit | hit-p_mkt | date CI | ROI taker | ROI date CI |
|---|---|---|---|---|---|---|---|---|
| <-5pp | 4,230 | -11.30pp | 0.838 | 0.822 | -1.60pp | [-3.73, +0.23] | -3.50% | [-6.0, -1.4] |
| -5..-2pp | 2,841 | -3.36pp | 0.856 | 0.841 | -1.54pp | [-2.78, -0.39] | -3.18% | [-4.6, -1.9] |
| -2..0pp | 7,123 | -0.77pp | 0.858 | 0.851 | -0.70pp | [-1.14, -0.19] | -2.26% | [-2.8, -1.6] |
| 0..+2pp | 3,663 | +0.70pp | 0.808 | 0.809 | +0.09pp | [-1.02, +1.23] | -1.70% | [-3.0, -0.3] |
| +2..+5pp | 1,797 | +3.36pp | 0.751 | 0.741 | -0.95pp | [-2.85, +1.36] | -3.30% | [-5.8, -0.2] |
| >+5pp | 4,153 | +13.92pp | 0.590 | 0.581 | -0.99pp | [-3.00, +0.77] | -4.72% | [-8.0, -1.8] |

Forward policy tests (date-clustered 95% CI, zero refit):

| variant | n_sel | dBrier | dBrier CI | dLoss | dLoss CI | ROI | ROI CI |
|---|---|---|---|---|---|---|---|
| veto_gap_gt_0.00 | 14,312 | +0.00518 | [+0.00407, +0.00617] | +0.0580 | [+0.0485, +0.0666] | -2.80% | [-3.7, -1.9] |
| veto_gap_gt_0.02 | 17,857 | +0.00519 | [+0.00407, +0.00616] | +0.0511 | [+0.0433, +0.0589] | -2.59% | [-3.3, -1.9] |
| veto_gap_gt_0.05 | 19,654 | +0.00506 | [+0.00396, +0.00601] | +0.0427 | [+0.0375, +0.0479] | -2.65% | [-3.2, -2.1] |
| veto_gap_gt_0.10 | 21,400 | +0.00447 | [+0.00339, +0.00542] | +0.0294 | [+0.0248, +0.0332] | -2.79% | [-3.2, -2.4] |
| shrink_g0_0.02 | 9,613 | +0.00712 | [+0.00540, +0.00861] | -0.0851 | [-0.0953, -0.0739] | -3.12% | [-4.6, -1.6] |
| shrink_g0_0.05 | 9,613 | +0.00695 | [+0.00538, +0.00829] | -0.0851 | [-0.0953, -0.0739] | -3.12% | [-4.6, -1.6] |

## Real combo legs (Exp 305 / IDEA-369 reproduction, real Kalshi asks)

Parsed `data/real_kalshi_combos.jsonl` read-only: 1,484 JSONL records, 9,053 graded leg instances, 5,376 unique legs after dedup (arm conflicts 47). Arm A = p_cal >= ask, B = p_cal < ask, C = fallback/unmodeled. Nov 28-29 excluded by date window; the baseline window is Nov 11 - Dec 16 2026 PT.

### baseline_nov11_dec16 (n=3,792, 2026-11-11..2026-12-16, 22 days, 421 games)

| arm | n | hit | ask | hit-ask | ROI taker | ROI maker0 | ROI maker-fee |
|---|---|---|---|---|---|---|---|
| A | 1333 | 0.7967 | 0.8204 | -2.37pp | -4.54% | -2.89% | -4.06% |
| B | 2025 | 0.8864 | 0.8755 | +1.09pp | -0.09% | +1.25% | +0.10% |
| C | 434 | 0.8917 | 0.8820 | +0.97pp | -0.16% | +1.11% | -0.03% |

Gap bins (arms A+B only, gap = p_cal - ask):

| bin | n | gap | ask | hit | hit-ask | date CI | gid CI | ROI taker | ROI maker0 |
|---|---|---|---|---|---|---|---|---|---|
| <-5pp | 876 | -11.73pp | 0.913 | 0.911 | -0.22pp | [-1.31, +0.98] | [-1.29, +0.79] | -1.36% | -0.24% |
| -5..-2pp | 469 | -3.24pp | 0.871 | 0.885 | +1.38pp | [-0.21, +3.00] | [-0.28, +3.11] | +0.22% | +1.58% |
| -2..0pp | 680 | -0.84pp | 0.830 | 0.856 | +2.58pp | [+1.06, +4.12] | [+1.14, +4.12] | +1.48% | +3.11% |
| 0..+2pp | 637 | +0.91pp | 0.836 | 0.818 | -1.84pp | [-3.44, -0.59] | [-3.76, +0.16] | -3.71% | -2.20% |
| +2..+5pp | 438 | +3.31pp | 0.829 | 0.797 | -3.23pp | [-5.37, -0.99] | [-5.50, -0.87] | -5.46% | -3.89% |
| >+5pp | 258 | +8.24pp | 0.767 | 0.744 | -2.24pp | [-9.27, +3.35] | [-6.45, +1.88] | -5.08% | -2.93% |

Policy tests (date-clustered 95% CI). On these legs `fair == ask`, so the shrinkage bet rule `p_post >= ask` selects exactly arm A for every g0 (the curve only changes the probability, not the set):

| variant | n_sel | dBrier | dBrier CI | dLoss | dLoss CI | ROI | ROI CI | ROI maker0 |
|---|---|---|---|---|---|---|---|---|
| veto_gap_gt_0.00 | 2046 | +0.00143 | [+0.00063, +0.00246] | +0.0343 | [+0.0210, +0.0483] | -0.23% | [-1.1, +0.7] | +1.10% |
| veto_gap_gt_0.02 | 2662 | +0.00134 | [+0.00054, +0.00235] | +0.0192 | [+0.0120, +0.0271] | -0.93% | [-1.5, -0.4] | +0.45% |
| veto_gap_gt_0.05 | 3100 | +0.00088 | [+0.00015, +0.00181] | +0.0089 | [+0.0044, +0.0135] | -1.55% | [-2.2, -1.0] | -0.14% |
| veto_gap_gt_0.10 | 3311 | +0.00035 | [+0.00002, +0.00074] | +0.0021 | [+0.0010, +0.0033] | -1.76% | [-2.6, -1.0] | -0.32% |
| shrink_g0_0.02 | 1333 | +0.00594 | [+0.00413, +0.00807] | -0.0541 | [-0.0718, -0.0377] | -4.54% | [-6.9, -2.5] | -2.89% |
| shrink_g0_0.05 | 1333 | +0.00547 | [+0.00375, +0.00752] | -0.0541 | [-0.0718, -0.0377] | -4.54% | [-6.9, -2.5] | -2.89% |
| shrink_g0_0.10 | 1333 | +0.00461 | [+0.00307, +0.00638] | -0.0541 | [-0.0718, -0.0377] | -4.54% | [-6.9, -2.5] | -2.89% |
| shrink_g0_0.20 | 1333 | +0.00300 | [+0.00194, +0.00420] | -0.0541 | [-0.0718, -0.0377] | -4.54% | [-6.9, -2.5] | -2.89% |

H1_nov11_dec01 (n=1419): veto_gap_gt_0.02 dBrier +0.00117 [+0.00041, +0.00224], ROI -0.76%; shrink_g0_0.02 dBrier +0.01077 [+0.00846, +0.01277], ROI -4.40%

H2_dec02_dec16 (n=1939): veto_gap_gt_0.02 dBrier +0.00146 [+0.00005, +0.00322], ROI -1.05%; shrink_g0_0.02 dBrier +0.00241 [+0.00081, +0.00451], ROI -4.62%

### forward_ge_dec17: no graded legs

Chronological shrink fit (g0 chosen on one half, scored on the other):

| fit | g0 | n_test | Brier mkt | Brier mod | Brier post | dBrier vs mod | dBrier vs mkt |
|---|---|---|---|---|---|---|---|
| fit_H1_test_H2 | 0.01 | 1939 | 0.11985 | 0.12250 | 0.11995 | +0.00255 | -0.00011 |
| fit_H2_test_H1 | 0.01 | 1419 | 0.11585 | 0.12689 | 0.11597 | +0.01092 | -0.00012 |

## Mechanism

The Exp 305 adverse-selection sign is reproduced exactly on real Kalshi asks (Nov 11 - Dec 16 2026): arm A (p_cal >= ask) hit 2.37pp below ask while arm B (p_cal < ask) hit 1.09pp above. It is not monotone in the gap, however: the worst real-combo bins are 0..+2pp (-1.84pp) and +2..+5pp (-3.23pp), while >+5pp is -2.24pp with a date CI spanning zero. In the multi-season panel the >+5pp bin was +0.87pp in F1 and -0.77pp in F2, and per sport it is positive for NBA/NHL/NFL in F1 and mixed in F2 - no consistent adverse selection. The one robust miscalibration is NCAAB, where p_model averages 0.64 against a 0.57 hit rate and 0.57 market: positive gaps there are model overconfidence, not a market trap, and that is what a pooled veto fixes. The cap therefore improves pooled Brier by discarding NCAAB overconfidence, while post-fee ROI stays negative everywhere and loss rate does not fall in NBA.

## Limitations

- Historical prices are sportsbook/no-vig proxies, not executable Kalshi asks; only the forward panel and real combo legs have real asks.
- `p_model` comes from three different pre-existing OOS panels with different calibration quality; the pooled gap scale is not comparable across sports.
- NCAAB legs are game contracts (moneyline/spread/total), not player props; the NCAAB model dominates the positive-gap bins.
- NFL/NHL legs from fbq014 have only non-negative gaps by construction (the model always picks the side it likes vs market), so negative bins for those sports are empty.
- The real-combo baseline window is a single Nov 11 - Dec 16 2026 period, not a full season; its OOS split is chronological halves with modest cluster counts.
- No database was opened; all inputs are derived parquet/JSONL panels.

## Verdict

**DEPLOYABLE FIX** (calibration-only) / **NO EDGE** on post-fee ROI.

The literal pooled gate for DEPLOYABLE FIX is met by the veto variants, but the effect is a NCAAB model-overconfidence correction, not an adverse-selection edge: it does not replicate in NBA, does not survive Holm across the full family, and every variant still loses money after fees in both folds and in the Dec 2026 real-ask window.

## Artifacts

- `fbq191_adverse_selection_gap_filter.py` (this script)
- `fbq191_panel.csv` (compact leg panel, 107,729 rows)
- `fbq191_exp305_unique_legs.csv` (unique real combo legs)
- `fbq191_adverse_selection_gap_filter.json`
- `fbq191_adverse_selection_gap_filter.md`
