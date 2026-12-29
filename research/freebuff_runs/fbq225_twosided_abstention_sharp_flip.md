# FBQ-225 - Two-sided abstention & sharp-outlier flip gate in extreme cross-book dispersion

## Hypothesis
In extreme cross-book dispersion regimes, retail books lag sharp books on late information. Selectively flipping high-dispersion high-probability legs to the sharp-book side (or to NO against overconfident retail YES) should outperform pure abstention on out-of-sample Brier and post-fee ROI.

## Data and method
- Read-only sources: `sharp_legs.parquet`, `fs_nba_base.parquet`, `fs_nhl_dataset.parquet`, `fs_nfl_dataset.parquet` (listed; the derived parlay scored/contracts panels supply the alt-line panels exactly as in FBQ-197), and `data/odds_hist.db` opened only with URI `?mode=ro`.
- The FBQ-197 panel is rebuilt: one row per (sport, gid, player, market, line) high-probability side, pools p>=0.80 and p>=0.90; Venn-Abers IVAP width fitted strictly on train seasons.
- Tails use the dropped high-dispersion shares: `DISP20` = test `std_p` above the train-fold q80; `DISP40` = above train q60. Thresholds are fixed on train rows only.
- Four actions on each tail: (a) abstain (0), (b) bet the original high-probability panel side (`ORIG`; most panel legs are NO alt rungs), (c) flip to the opposite side at the same line (`FLIP`; `hit=1-hit`, `ask=1-ask`, so a retail YES leg flips to NO and a retail NO leg flips to YES), (d) follow the sharp-book direction when `|p_sharp - p_retail| >= delta` (`SHARP`; buy YES contract if sharp leans over, NO if under; `delta` = train q75 of `|sr|`; NBA from `sharp_legs.parquet`, NHL/NFL from the same book pools in `odds_hist`; Pinnacle/Circa are absent).
- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26. Nov 28-29 excluded; zero `gid` overlap asserted.
- Fees: taker `ceil(0.07*p*(1-p)*100)/100`, maker `ceil(0.0175*p*(1-p)*100)/100`; ROI = sum(hit - ask - fee)/sum(ask + fee). CIs: date- and gid-clustered bootstrap (B=1000). Multiplicity: BH and Holm across all action cells and both clusters.

## Panel counts
| sport | season | n (p>=0.80) | n (p>=0.90) | sr coverage |
|---|---|---|---|---|
| NBA | 2023-24 | 179843 | 136219 | 0.840 |
| NBA | 2024-25 | 193966 | 147781 | 0.811 |
| NBA | 2025-26 | 182442 | 138085 | 0.862 |
| NHL | 2023-24 | 631 | 242 | 0.850 |
| NHL | 2024-25 | 76 | 3 | 0.929 |
| NHL | 2025-26 | 71 | 3 | 0.947 |
| NFL | 2023-24 | 1897 | 741 | 0.924 |
| NFL | 2024-25 | 1826 | 666 | 0.940 |
| NFL | 2025-26 | 1807 | 642 | 0.866 |

## Tail sizes (test folds)
| tag | pool | fold | n | DISP20 | DISP40 |
|---|---|---|---|---|---|
| NBA | 0.80 | F1 | 193966 | 20899 | 66281 |
| NHL | 0.80 | F1 | 76 | 0 | 1 |
| NFL | 0.80 | F1 | 1826 | 16 | 160 |
| POOLED | 0.80 | F1 | 195868 | 20915 | 66442 |
| NBA | 0.80 | F2 | 182442 | 65225 | 105602 |
| NHL | 0.80 | F2 | 71 | 10 | 11 |
| NFL | 0.80 | F2 | 1807 | 35 | 114 |
| POOLED | 0.80 | F2 | 184320 | 65270 | 105727 |
| NBA | 0.90 | F1 | 147781 | 18088 | 58573 |
| NHL | 0.90 | F1 | 3 | 0 | 0 |
| NFL | 0.90 | F1 | 666 | 3 | 36 |
| POOLED | 0.90 | F1 | 148450 | 18091 | 58609 |
| NBA | 0.90 | F2 | 138085 | 47476 | 77083 |
| NHL | 0.90 | F2 | 3 | 0 | 0 |
| NFL | 0.90 | F2 | 642 | 10 | 32 |
| POOLED | 0.90 | F2 | 138730 | 47486 | 77115 |

## Action results (pool 0.80, pooled and per sport)
| tag | fold | tail | action | n | hit | hit CI date | taker ROI% | taker CI date | taker CI gid | BH q (min cluster) | maker ROI% date |
|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | F1 | DISP20 | ORIG | 20899 | 0.9226 | +91.91..+92.67 | -2.18 | -2.50..-1.82 | -2.51..-1.82 | 1.0000 | -2.04 |
| NBA | F1 | DISP20 | FLIP | 20899 | 0.0774 | +7.33..+8.09 | -2.76 | -7.00..+1.13 | -6.98..+1.11 | 1.0000 | -1.06 |
| NBA | F1 | DISP20 | SHARP | 14375 | 0.5326 | +52.19..+54.25 | -1.68 | -2.36..-0.93 | -2.39..-0.92 | 1.0000 | -1.45 |
| NBA | F1 | DISP40 | ORIG | 66281 | 0.8955 | +89.30..+89.79 | -2.18 | -2.44..-1.95 | -2.43..-1.95 | 1.0000 | -1.95 |
| NBA | F1 | DISP40 | FLIP | 66281 | 0.1045 | +10.21..+10.70 | -4.05 | -6.02..-1.90 | -5.99..-1.94 | 1.0000 | -2.09 |
| NBA | F1 | DISP40 | SHARP | 42287 | 0.5250 | +52.02..+53.02 | -2.21 | -2.76..-1.69 | -2.79..-1.66 | 1.0000 | -1.83 |
| NHL | F1 | DISP40 | ORIG | 1 | 0.0000 | +0.00..+0.00 | -100.00 | +0.00..+0.00 | +0.00..+0.00 | 1.0000 | -100.00 |
| NHL | F1 | DISP40 | FLIP | 1 | 1.0000 | +0.00..+0.00 | +227.10 | +0.00..+0.00 | +0.00..+0.00 | 1.0000 | +238.16 |
| NHL | F1 | DISP40 | SHARP | 1 | 0.0000 | +0.00..+0.00 | -100.00 | +0.00..+0.00 | +0.00..+0.00 | 1.0000 | -100.00 |
| NFL | F1 | DISP20 | ORIG | 16 | 0.5000 | +27.26..+77.36 | -34.77 | -64.37..+0.70 | -57.54..-10.95 | 1.0000 | -34.07 |
| NFL | F1 | DISP20 | FLIP | 16 | 0.5000 | +22.64..+72.74 | +85.36 | -14.53..+169.12 | +18.68..+153.49 | 0.1369 | +91.12 |
| NFL | F1 | DISP20 | SHARP | 13 | 0.4615 | +25.00..+64.72 | -25.36 | -62.05..+5.68 | -60.69..+13.03 | 1.0000 | -24.22 |
| NFL | F1 | DISP40 | ORIG | 160 | 0.6375 | +58.73..+68.28 | -13.74 | -21.10..-6.97 | -20.98..-7.40 | 1.0000 | -12.75 |
| NFL | F1 | DISP40 | FLIP | 160 | 0.3625 | +31.72..+41.27 | +21.78 | +4.27..+42.58 | +5.82..+40.70 | 0.1369 | +25.30 |
| NFL | F1 | DISP40 | SHARP | 73 | 0.4658 | +40.13..+52.41 | -6.37 | -19.21..+7.04 | -20.58..+8.07 | 1.0000 | -4.59 |
| POOLED | F1 | DISP20 | ORIG | 20915 | 0.9223 | +91.86..+92.61 | -2.20 | -2.55..-1.86 | -2.53..-1.85 | 1.0000 | -2.06 |
| POOLED | F1 | DISP20 | FLIP | 20915 | 0.0777 | +7.39..+8.14 | -2.53 | -6.47..+1.75 | -6.69..+1.48 | 1.0000 | -0.83 |
| POOLED | F1 | DISP20 | SHARP | 14389 | 0.5325 | +52.31..+54.22 | -1.71 | -2.46..-0.98 | -2.45..-0.88 | 1.0000 | -1.48 |
| POOLED | F1 | DISP40 | ORIG | 66442 | 0.8949 | +89.24..+89.72 | -2.20 | -2.46..-1.96 | -2.44..-1.96 | 1.0000 | -1.97 |
| POOLED | F1 | DISP40 | FLIP | 66442 | 0.1051 | +10.28..+10.76 | -3.87 | -5.92..-1.74 | -5.85..-1.88 | 1.0000 | -1.91 |
| POOLED | F1 | DISP40 | SHARP | 42368 | 0.5249 | +52.01..+52.99 | -2.22 | -2.75..-1.71 | -2.76..-1.69 | 1.0000 | -1.84 |
| NBA | F2 | DISP20 | ORIG | 65225 | 0.8981 | +89.54..+90.07 | -1.45 | -1.73..-1.19 | -1.70..-1.20 | 1.0000 | -1.19 |
| NBA | F2 | DISP20 | FLIP | 65225 | 0.1019 | +9.93..+10.46 | -10.17 | -12.21..-7.88 | -12.14..-8.11 | 1.0000 | -8.26 |
| NBA | F2 | DISP20 | SHARP | 62159 | 0.6804 | +67.63..+68.47 | -2.93 | -3.31..-2.54 | -3.30..-2.57 | 1.0000 | -2.59 |
| NBA | F2 | DISP40 | ORIG | 105602 | 0.9007 | +89.88..+90.27 | -1.63 | -1.83..-1.43 | -1.82..-1.45 | 1.0000 | -1.40 |
| NBA | F2 | DISP40 | FLIP | 105602 | 0.0993 | +9.73..+10.12 | -8.65 | -10.36..-6.95 | -10.21..-7.08 | 1.0000 | -6.79 |
| NBA | F2 | DISP40 | SHARP | 97218 | 0.6570 | +65.33..+66.04 | -3.42 | -3.75..-3.10 | -3.74..-3.10 | 1.0000 | -3.10 |
| NHL | F2 | DISP20 | ORIG | 10 | 0.9000 | +78.05..+100.00 | +18.97 | +3.26..+32.45 | +3.26..+32.45 | 0.1369 | +20.56 |
| NHL | F2 | DISP20 | FLIP | 10 | 0.1000 | +0.00..+21.95 | -64.73 | -100.00..-22.86 | -100.00..-22.86 | 1.0000 | -63.44 |
| NHL | F2 | DISP20 | SHARP | 10 | 0.9000 | +78.05..+100.00 | +18.97 | +3.26..+32.45 | +3.26..+32.45 | 0.1369 | +20.56 |
| NHL | F2 | DISP40 | ORIG | 11 | 0.9091 | +80.39..+100.00 | +20.49 | +6.24..+32.77 | +6.24..+32.77 | 0.1349 | +22.11 |
| NHL | F2 | DISP40 | FLIP | 11 | 0.0909 | +0.00..+19.61 | -68.16 | -100.00..-30.75 | -100.00..-30.75 | 1.0000 | -67.00 |
| NHL | F2 | DISP40 | SHARP | 11 | 0.9091 | +80.39..+100.00 | +20.49 | +6.24..+32.77 | +6.24..+32.77 | 0.1349 | +22.11 |
| NFL | F2 | DISP20 | ORIG | 35 | 0.6571 | +55.24..+75.00 | -4.89 | -20.11..+8.99 | -18.60..+7.49 | 1.0000 | -3.57 |
| NFL | F2 | DISP20 | FLIP | 35 | 0.3429 | +25.00..+44.76 | -1.47 | -28.87..+28.82 | -26.94..+25.30 | 1.0000 | +1.28 |
| NFL | F2 | DISP20 | SHARP | 16 | 0.6250 | +45.83..+76.53 | +27.51 | +0.48..+53.82 | -2.02..+53.53 | 0.2774 | +30.17 |
| NFL | F2 | DISP40 | ORIG | 114 | 0.6228 | +56.80..+67.55 | -5.27 | -13.46..+2.84 | -13.40..+3.41 | 1.0000 | -3.83 |
| NFL | F2 | DISP40 | FLIP | 114 | 0.3772 | +32.45..+43.20 | -1.32 | -15.56..+12.88 | -16.23..+12.59 | 1.0000 | +1.29 |
| NFL | F2 | DISP40 | SHARP | 69 | 0.5217 | +41.52..+62.92 | +3.70 | -16.05..+23.49 | -12.24..+18.37 | 1.0000 | +5.80 |
| POOLED | F2 | DISP20 | ORIG | 65270 | 0.8980 | +89.56..+90.06 | -1.45 | -1.69..-1.18 | -1.70..-1.19 | 1.0000 | -1.19 |
| POOLED | F2 | DISP20 | FLIP | 65270 | 0.1020 | +9.94..+10.44 | -10.17 | -12.35..-8.23 | -12.24..-8.16 | 1.0000 | -8.26 |
| POOLED | F2 | DISP20 | SHARP | 62185 | 0.6804 | +67.61..+68.48 | -2.92 | -3.29..-2.51 | -3.32..-2.54 | 1.0000 | -2.58 |
| POOLED | F2 | DISP40 | ORIG | 105727 | 0.9004 | +89.85..+90.24 | -1.63 | -1.83..-1.42 | -1.83..-1.43 | 1.0000 | -1.40 |
| POOLED | F2 | DISP40 | FLIP | 105727 | 0.0996 | +9.76..+10.15 | -8.64 | -10.44..-6.97 | -10.34..-6.99 | 1.0000 | -6.78 |
| POOLED | F2 | DISP40 | SHARP | 97297 | 0.6570 | +65.38..+66.03 | -3.41 | -3.74..-3.06 | -3.73..-3.12 | 1.0000 | -3.10 |

## Multiplicity and gates
- Tests in BH/Holm family: 162; BH q<=0.05: 0; Holm q<=0.05: 0; min BH q=0.13486513486513488; min Holm q=0.4855144855144855.
- EDGE gate: False; cells: []
- DEPLOYABLE FIX gate: False; cells: []
- Frozen evaluator headline cell POOLED|pool0.80|F2|DISP20|FLIP: n=65270, hit=0.1020223686226444, one-contract post-fee ROI=-0.10174023189194106.
- Blind recompute: PROMOTE_OK (split CLEAN).

## Verdict
**NO EDGE**

## Limitations
- Historical asks are stored market-implied price proxies, not executable Kalshi asks.
- The NO contract price is the complement 1 - ask_yes at the same line; real bid/ask spreads are not available.
- Pinnacle/Circa are absent from available quotes; the sharp pool is betonlineag+bovada as in sharp_legs.parquet and the parent sharp-line study.
- NHL/NFL test folds are small (tens to low thousands of legs); wide CIs are expected.
- F3 (2026-27 forward real-ask panel) is not present in the derived alt-line panels.
- Cross-book dispersion is the player-market main-line dispersion in odds_hist attached to alt-rung legs.
- No raw prediction dumps are retained; the frozen-evaluator temporary cell file was deleted after recomputation.
