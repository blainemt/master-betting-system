# SLQ-027: Regime-Conditioned Stress Test of FBQ-308/310 Shooting-Coupled Same-Player NO Clusters

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False; confidence: moderate)

Research only. Read-only SQLite on `data/odds_hist.db` via URI `file:...?mode=ro` (player_points prop lines only, used to build a team total proxy). No other DB opened; no recorders, live models, ports, bets, RFQ endpoints, or credential files touched; no raw prediction dumps kept.

## 1. Strongest counterargument (tested first)

Conditioning FBQ-308/310 shooting-coupled mid-band NO clusters on pre-game game-environment regimes (spread, team total, B2B, minutes volatility) may just slice an already-narrow mid-band 3PM-share tercile sample into small buckets, inflate variance, and fail full-family BH/Holm against the unconditioned FBQ-308 baseline - as FBQ-298 foul-trouble conditioning and SLQ-015 generic core environment regimes did (`NO EDGE`). Even if a regime raises raw lift L, volume loss can lower daily dLogW/day. This study prices that in: every cell is compared with its same-base-cell complement on ROI, h_crit, L and dLogW/day with date- and game-clustered CIs and full-family BH/Holm.

## 2. Reproduction of FBQ-308 mid-band universe

- Baseline cells matched FBQ-308 JSON n counts in 24/24 cases; max |ROI diff| = 0.000000 (injected ask-gap seed and tercile edges replicated from FBQ-308).
- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; Nov 28-29 excluded (rows=797); zero gid overlap: {'F1': {'n_train_gids': 421, 'n_test_gids': 435, 'gid_overlap': 0}, 'F2': {'n_train_gids': 856, 'n_test_gids': 428, 'gid_overlap': 0}}.
- Mid band = mean NO leg fair prob 0.45-0.65; tuples K=2 pts+tpm, K=3 pts+reb+tpm & pts+ast+tpm, K=4 pts+reb+ast+tpm; train-only 3PM-share tercile edges: F1 (0.2571428571428571, 0.4129746835443038), F2 (0.2727272727272727, 0.4249790933828897).

## 3. Pre-game causal regime features

- Spread proxy: fs_nba_base spread_proxy_home = rating_home - rating_away (pre-game rating proxy, corr 0.44 with realized home margin; NOT a closing Vegas spread).
- Pace: pre-game `pace_game` (mean of team and opponent pre-game pace); train-only tercile edges F1=(100.17480327170303, 101.39787731358864), F2=(99.90373472412136, 101.0475038516658).
- Team total proxy: odds_hist.db read-only player_points closing median lines summed by team (proxy; no team total_line in fs_nba_base / fs_parlay_legs); n=2524 team-games, corr with realized team points = 0.642.
- B2B / rest recomputed chronologically from prior team game dates: b2b mean=0.098, rest_disadv mean=0.412.
- All tercile edges (3PM-share, |spread|, team_total_proxy, roll_min_sd) fit on the TRAIN fold only; min-5-prior-game causal rolling share and rolling minutes std. Regime definitions are listed in the JSON `regime_definitions`.

## 4. Head-to-head OOS evaluation vs unconditioned baseline

- Tested regime x base-cell keys present in both folds: 208.
- Keys where the regime cell itself passes the FBQ-308-style ROI edge gate in BOTH folds (ROI>0, date & gid CI>0, full-family BH q<=0.05, n_days>=14): 71.
- Keys beating their own unconditioned complement on BOTH ROI AND h_crit in BOTH folds (clustered CI + full-family BH q<=0.05): 0.
- Keys also beating baseline on dLogW/day in BOTH folds: 0.

### Top gate rows (sorted by F1/F2 min ROI, best 15)

| K | tuple | tercile | regime | F1 n | F1 ROI [date/gid CI] | F1 h_crit | F1 dLogW | F2 n | F2 ROI [date/gid CI] | F2 h_crit | F2 dLogW | beat ROI+hcrit |
|---|---|---|---|---:|---|---:|---:|---:|---|---:|---:|---|
| 4 | pts+reb+ast+tpm | T2_mid | r3_b2b | 174 | +73.71% [+12.50%, +139.49%] [+22.10%, +132.35%] | 0.433 | +0.0074 | 146 | +105.97% [+35.71%, +181.09%] [+33.28%, +186.96%] | 0.366 | +0.0090 | False |
| 4 | pts+reb+ast+tpm | T3_high | r1_pace_slow | 1112 | +73.25% [+55.55%, +90.51%] [+52.50%, +92.21%] | 0.433 | +0.0463 | 366 | +75.34% [+38.03%, +118.65%] [+32.99%, +117.26%] | 0.427 | +0.0157 | False |
| 4 | pts+reb+ast+tpm | T3_high | r3_b2b | 178 | +67.39% [+15.80%, +122.05%] [+14.14%, +121.74%] | 0.449 | +0.0068 | 169 | +89.92% [+24.53%, +152.44%] [+29.18%, +152.63%] | 0.394 | +0.0091 | False |
| 4 | pts+reb+ast+tpm | T3_high | r5_t3_b2b | 178 | +67.39% [+16.76%, +121.64%] [+17.94%, +122.20%] | 0.449 | +0.0068 | 169 | +89.92% [+27.70%, +159.05%] [+27.35%, +152.03%] | 0.394 | +0.0091 | False |
| 4 | pts+reb+ast+tpm | T3_high | r2_total_low | 1078 | +62.80% [+39.93%, +85.36%] [+42.79%, +84.32%] | 0.461 | +0.0382 | 643 | +77.75% [+49.63%, +106.60%] [+46.94%, +108.89%] | 0.422 | +0.0278 | False |
| 4 | pts+reb+ast+tpm | T3_high | r5_t3_total_low | 1078 | +62.80% [+40.73%, +86.37%] [+41.12%, +83.68%] | 0.461 | +0.0382 | 643 | +77.75% [+49.46%, +108.33%] [+50.48%, +107.38%] | 0.422 | +0.0278 | False |
| 4 | pts+reb+ast+tpm | T3_high | r4_minvol_high | 1235 | +73.72% [+54.01%, +94.81%] [+53.38%, +94.68%] | 0.432 | +0.0504 | 970 | +55.40% [+33.82%, +77.56%] [+33.55%, +76.39%] | 0.483 | +0.0272 | False |
| 4 | pts+reb+ast+tpm | T3_high | r5_t3_minvol_high | 1235 | +73.72% [+52.16%, +95.28%] [+52.95%, +93.81%] | 0.432 | +0.0504 | 970 | +55.40% [+33.54%, +75.57%] [+32.87%, +75.54%] | 0.483 | +0.0272 | False |
| 4 | pts+reb+ast+tpm | T3_high | r3_rested | 1901 | +56.79% [+41.25%, +73.22%] [+41.32%, +71.49%] | 0.479 | +0.0604 | 1564 | +53.23% [+36.31%, +69.67%] [+36.65%, +70.26%] | 0.490 | +0.0445 | False |
| 4 | pts+reb+ast+tpm | T3_high | r1_underdog | 1004 | +52.93% [+29.90%, +76.22%] [+30.78%, +76.82%] | 0.491 | +0.0290 | 870 | +85.30% [+61.65%, +110.69%] [+59.55%, +113.61%] | 0.406 | +0.0424 | False |
| 4 | pts+reb+ast+tpm | T3_high | r1_blowout | 915 | +49.79% [+28.41%, +71.23%] [+28.47%, +71.35%] | 0.501 | +0.0244 | 667 | +75.20% [+48.06%, +102.72%] [+45.62%, +105.47%] | 0.429 | +0.0279 | False |
| 4 | pts+reb+ast+tpm | T3_high | r5_t3_blowout | 915 | +49.79% [+27.97%, +72.49%] [+28.76%, +72.62%] | 0.501 | +0.0244 | 667 | +75.20% [+49.59%, +103.15%] [+46.41%, +104.28%] | 0.429 | +0.0279 | False |
| 4 | pts+reb+ast+tpm | T3_high | r1_spread_high_terc | 733 | +49.17% [+24.96%, +73.25%] [+24.02%, +73.89%] | 0.503 | +0.0194 | 542 | +85.83% [+53.33%, +115.59%] [+53.94%, +121.68%] | 0.405 | +0.0264 | False |
| 4 | pts+reb+ast+tpm | T1_low | r3_b2b | 90 | +76.13% [-7.60%, +157.92%] [+0.66%, +154.47%] | 0.430 | +0.0043 | 120 | +46.65% [-10.75%, +106.71%] [-11.07%, +105.26%] | 0.513 | +0.0030 | False |
| 4 | pts+reb+ast+tpm | T2_mid | r4_minvol_high | 786 | +45.70% [+21.98%, +70.36%] [+22.00%, +70.59%] | 0.517 | +0.0188 | 580 | +77.42% [+47.13%, +108.15%] [+47.66%, +110.56%] | 0.424 | +0.0250 | False |

## 5. Multiplicity

- Full family size: 2496 tests (cell ROI & dLogW + paired comparison ROI/h_crit/L/dLogW across F1 & F2).
- BH q<=0.05: 404; Holm <=0.05: 0; min BH q=0.010521124445175077; min Holm p=1.0; min raw p=0.000999000999000999.

## 6. Mechanism: within-minutes shooting vs minutes-shock lift

FBQ-299 decomposition: L_within = population-weighted conditional lift by realized-minutes decile (prior dates only); L_minutes_shock = L - L_within.

| regime | fold | cells | rows | wmean L | wmean L_within | wmean L_shock | wmean ROI | wmean h_crit | wmean dLogW |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| r1_blowout | F1 | 12 | 8501 | 1.710 | 1.694 | +0.015 | +17.96% | 0.659 | +0.0087 |
| r1_blowout | F2 | 12 | 6763 | 1.838 | 1.820 | +0.018 | +26.85% | 0.619 | +0.0093 |
| r1_tight | F1 | 12 | 7059 | 1.785 | 1.759 | +0.026 | +23.28% | 0.630 | +0.0093 |
| r1_tight | F2 | 12 | 7290 | 1.833 | 1.822 | +0.011 | +26.56% | 0.611 | +0.0100 |
| r1_favorite | F1 | 12 | 10518 | 1.800 | 1.785 | +0.014 | +24.20% | 0.627 | +0.0148 |
| r1_favorite | F2 | 12 | 9644 | 1.798 | 1.787 | +0.011 | +24.12% | 0.624 | +0.0114 |
| r1_underdog | F1 | 12 | 9743 | 1.753 | 1.738 | +0.014 | +20.95% | 0.642 | +0.0108 |
| r1_underdog | F2 | 12 | 9190 | 1.920 | 1.903 | +0.016 | +32.42% | 0.592 | +0.0156 |
| r1_spread_high_terc | F1 | 12 | 6764 | 1.693 | 1.682 | +0.011 | +16.90% | 0.665 | +0.0064 |
| r1_spread_high_terc | F2 | 12 | 5254 | 1.888 | 1.872 | +0.017 | +30.36% | 0.603 | +0.0086 |
| r1_spread_low_terc | F1 | 12 | 7410 | 1.761 | 1.738 | +0.024 | +21.64% | 0.638 | +0.0091 |
| r1_spread_low_terc | F2 | 12 | 7290 | 1.833 | 1.822 | +0.011 | +26.56% | 0.611 | +0.0100 |
| r1_pace_slow | F1 | 12 | 9804 | 1.848 | 1.824 | +0.023 | +27.47% | 0.614 | +0.0160 |
| r1_pace_slow | F2 | 12 | 3482 | 1.935 | 1.919 | +0.016 | +33.57% | 0.586 | +0.0064 |
| r1_pace_fast | F1 | 12 | 3402 | 1.741 | 1.730 | +0.011 | +20.20% | 0.643 | +0.0035 |
| r1_pace_fast | F2 | 12 | 9025 | 1.806 | 1.788 | +0.018 | +24.57% | 0.624 | +0.0109 |
| r2_total_low | F1 | 12 | 9929 | 1.817 | 1.801 | +0.016 | +25.39% | 0.620 | +0.0142 |
| r2_total_low | F2 | 12 | 6446 | 1.924 | 1.903 | +0.021 | +32.78% | 0.593 | +0.0113 |
| r2_total_mid | F1 | 12 | 6949 | 1.777 | 1.762 | +0.015 | +22.69% | 0.637 | +0.0080 |
| r2_total_mid | F2 | 12 | 7141 | 1.756 | 1.747 | +0.009 | +21.23% | 0.638 | +0.0075 |
| r2_total_high | F1 | 12 | 3397 | 1.684 | 1.678 | +0.006 | +16.27% | 0.677 | +0.0038 |
| r2_total_high | F2 | 12 | 5092 | 1.897 | 1.888 | +0.009 | +30.82% | 0.594 | +0.0078 |
| r3_b2b | F1 | 12 | 1757 | 2.029 | 2.015 | +0.014 | +40.16% | 0.557 | +0.0038 |
| r3_b2b | F2 | 12 | 1740 | 2.099 | 2.101 | -0.002 | +44.50% | 0.550 | +0.0042 |
| r3_rest_disadv | F1 | 12 | 8106 | 1.778 | 1.763 | +0.015 | +22.70% | 0.634 | +0.0101 |
| r3_rest_disadv | F2 | 12 | 7170 | 1.764 | 1.758 | +0.006 | +21.80% | 0.635 | +0.0076 |
| r3_rested | F1 | 12 | 17928 | 1.753 | 1.737 | +0.016 | +21.02% | 0.643 | +0.0214 |
| r3_rested | F2 | 12 | 16406 | 1.833 | 1.819 | +0.015 | +26.55% | 0.613 | +0.0220 |
| r4_minvol_high | F1 | 12 | 9577 | 1.922 | 1.909 | +0.013 | +32.62% | 0.589 | +0.0197 |
| r4_minvol_high | F2 | 12 | 8293 | 1.886 | 1.873 | +0.013 | +30.19% | 0.600 | +0.0138 |
| r4_minvol_low | F1 | 12 | 3741 | 1.606 | 1.584 | +0.022 | +11.12% | 0.706 | +0.0016 |
| r4_minvol_low | F2 | 12 | 4221 | 1.859 | 1.858 | +0.002 | +28.17% | 0.609 | +0.0059 |
| r5_t3_minvol_high | F1 | 4 | 4870 | 2.091 | 2.076 | +0.015 | +44.25% | 0.536 | +0.0313 |
| r5_t3_minvol_high | F2 | 4 | 4008 | 1.938 | 1.916 | +0.022 | +33.85% | 0.576 | +0.0193 |
| r5_t3_b2b | F1 | 4 | 722 | 2.072 | 2.081 | -0.009 | +43.39% | 0.536 | +0.0046 |
| r5_t3_b2b | F2 | 4 | 688 | 2.156 | 2.167 | -0.011 | +48.12% | 0.531 | +0.0052 |
| r5_t3_blowout | F1 | 4 | 3620 | 1.887 | 1.869 | +0.018 | +30.19% | 0.592 | +0.0151 |
| r5_t3_blowout | F2 | 4 | 2740 | 2.031 | 2.013 | +0.018 | +39.92% | 0.559 | +0.0160 |
| r5_t3_total_low | F1 | 4 | 4209 | 1.984 | 1.961 | +0.023 | +36.80% | 0.565 | +0.0225 |
| r5_t3_total_low | F2 | 4 | 2637 | 2.057 | 2.027 | +0.030 | +41.66% | 0.552 | +0.0162 |

### Does blowout/B2B raise the minutes-shock term? (pooled weighted mean)

- blowout_ge85: F1 group L_shock=0.01540450500621348 vs other=0.016653456058048216; F2 group L_shock=0.018097972790064323 vs other=0.01329223526833652
- b2b: F1 group L_shock=0.01393100528972695 vs other=0.01661063749136731; F2 group L_shock=-0.0018371663822708015 vs other=0.01377135533456475
- minvol_high: F1 group L_shock=0.013126734625536918 vs other=0.01683377419700059; F2 group L_shock=0.012792835253741681 vs other=0.01360750389938163
- t3_high_minvol_high: F1 group L_shock=0.014887937868456044 vs other=0.016638289166235835; F2 group L_shock=0.02236902331788138 vs other=0.013260051223236194

## 7. F3 Dec-2026 zero-refit real-ask sanity check

F3 forward panel (fs_parlay_forward_legs.parquet) has no pre-game spread_proxy, team_total_proxy, b2b/rest, or minutes columns; R1-R3 subset evaluations are NOT COMPUTABLE. Only zero-refit share tercile (T3 via last causal base share) and R4 last-known minvol tercile mapping are computable; R5 interaction is share-only and flagged. All Dec-2026 mid-band cells are TOO SHORT / insufficient.

- F3 mid-band cells: 6; evaluated: 0; insufficient/TOO SHORT: 6.

## 8. Limitations & data notes

- Spread input is a pre-game team-rating proxy (`spread_proxy_home = rating_home - rating_away`), NOT a closing Vegas spread; its correlation with realized margin is ~0.44, so R1 bins are noisy relative to true closing spreads (same limitation as SLQ-015).
- Team implied total is a proxy: sum of closing median player_points prop lines per team from `odds_hist.db` (read-only); no team total_line exists in `fs_nba_base.parquet` or `fs_parlay_legs.parquet` (f_total is 100% null).
- Historical legs use the same injected NBA real-ask gap pool as FBQ-308/310 (synthetic-ask caveat applies; F3 uses real Kalshi asks but lacks regime features).
- dLogW/day uses a fixed 1% bankroll fraction per ticket at taker fee and H=0.7705, divided by all test-season NBA dates (volume loss penalized).
- No same-player multi-leg RFQ fills exist in the real Kalshi ledger; the H grid is a stress sweep, not an empirically calibrated same-player haircut.

## 9. Key observations

- **B2B raises raw ROI but loses on volume/compounding.** K=4 T3_high `r3_b2b`: F1 n=178 ROI +67.39% (h_crit 0.449), F2 n=169 ROI +89.92% (h_crit 0.394). Its paired comparison against the rested complement fails full-family significance (best F1 diff ROI BH q=0.75), and dLogW/day is +0.0068/+0.0091 versus +0.0604/+0.0445 for the rested complement (fewer betting days dominate). K=4 T2_mid `r3_b2b` is similar (F1 +73.71%, F2 +105.97%, n=146-174, diff ROI BH q=0.25 in F1).
- **Slow pace is the closest directional near-miss, not a pass.** 5 base-cell keys (`r1_pace_slow`) have favorable point direction on both ROI and h_crit in both folds (largest: K=4 pts+reb+ast+tpm T3_high diff ROI +31.9pp F1 / +23.4pp F2, diff h_crit -0.099 / -0.067), but none reaches both-cluster CI > 0 in BOTH folds or full-family BH q <= 0.05 (best q = 0.075 F1 / 0.450 F2), and F2 dLogW/day diff vs complement is negative (-0.0238) from volume loss. Treat as hypothesis only.
- **Minutes-shock mechanism is not boosted by game environment.** B2B `L_shock` = +0.014 F1 / -0.002 F2 vs other +0.017 / +0.014; blowout `L_shock` = +0.015 / +0.018 vs other +0.017 / +0.013 (sign flips across folds). B2B's higher total L comes from the within-minutes shooting term (`L_within` 2.02 / 2.10 vs 1.78 / 1.85), not from minutes shock. `r4_minvol_high` also does not raise `L_shock`.
- **No strict both-fold comparable winner.** Across 208 regime x base-cell keys present in both folds, 0 keys beat their own unconditioned complement on BOTH ROI and h_crit with clustered 95% CI > 0 and full-family BH q <= 0.05 in both F1 and F2; 0 also beat baseline on dLogW/day in both folds. The only 3 full-family dLogW 'wins' are `r3_rested` beating its small B2B complement by volume, with no ROI/h_crit win.
- **F3 Dec-2026 is entirely TOO SHORT.** 18/18 F3 cells are flagged TOO SHORT / insufficient (all 6 mid-band cells n=1-3; 12 high-band cells n=88-148 but n_days=10-12 < 14). R1-R3 cannot be evaluated in F3 because the forward panel has no spread/team-total/B2B features.

## 10. Conclusion

No pre-game game-environment or minutes-risk regime cell beats the unconditioned FBQ-308 mid-band shooting-coupled NO cluster baseline on both ROI and h_crit (and on dLogW/day) in BOTH F1 and F2 after date/game-clustered CIs and full-family BH/Holm correction. Consistent with FBQ-298 and SLQ-015, regime conditioning fragments an already narrow mid-band sample. The unconditioned FBQ-308 T3_high mid-band K=2..4 NO clusters remain the baseline structure.