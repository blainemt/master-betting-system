# Is served model_p informative CONDITIONAL on the Kalshi ask? (paper only, descriptive, exposed)

Model Researcher, Dec 2, 2026 (America/Los_Angeles). Question: standing order faa18a30b says a calibrated model p >= 0.80 is enough per leg even when the ask is lower (e.g. 0.75).
Files: `PREREG.md` (commit ea479cced, written before scoring), `ask_conditional.py` (frozen script, commit fb486815e, dry-tested on synthetic outcomes only), CSVs: `strata.csv`, `regression.csv`, `oos_split.csv`, `calibrated_p_points.csv`, `floor_asks.csv`, `family_floor_recommendation.csv`, `barred_sanity.csv`, `results_meta.json`.
Data: k_legs Nov 6-27 (NBA + NHL), served model_p, saturated rows dropped, voids excluded, (ticker, side) unique, loaded by the same `load_universe()` as reliability_075_095 (9df27f079). NFL excluded (declared). Game-clustered bootstrap, 2000 draws, seed 20261203. THIN = n_games < 30. This is an EXPOSED look on a CLOSED sample; it is used only to make the floor more conservative.

## Bottom line (blunt)

1. **Conditional on the ask, the model's p adds nothing usable in the region the 80% rule uses (model_p >= 0.75).** Pooled NBA+NHL, n=9,069 legs, 247 games, 17 days: hit ~ a + b*logit(ask) + c*logit(model) gives **b = 0.91 [0.74, 1.07], c = -0.03 [-0.22, +0.18]**. c is indistinguishable from 0 and even its upper CI end converts to less than +1 point of probability at (model 0.80, ask 0.75). Not one of the 11 family x side models has a c CI that excludes 0 (CIs are wide, +/-0.5 to +/-1.3, so per-family "zero" is "cannot show it is informative", not proof).
2. **Answer to (C): a leg with model 0.80 and ask 0.75 has a calibrated p of 0.742 [0.725, 0.759] (pooled), not 0.80.** The ask-only fit gives the same 0.742. The empirical +/-0.02 window (184 legs, 104 games, 17 days): hit 0.734 [0.656, 0.804]. The CI excludes 0.80 on the model-based fit. Other points: (0.85, 0.80) -> 0.788 [0.771, 0.803]; (0.90, 0.85) -> 0.834 [0.815, 0.853]; (0.80, 0.70) -> 0.696 [0.669, 0.723]. In short, p* ~ ask minus 0.8 to 1.4 points; the model's extra 5 to 10 points of "edge" disappears.
3. **Gap strata (A): hit tracks the ask, not the model.** Pooled hit-ask is -1.4, -0.6, -1.7, -1.1, +1.6 points for d <= 0, 0-0.03, 0.03-0.05, > 0.05, > 0.10 (all CIs include 0 except d <= 0, -1.38 [-2.34, -0.42]). Hit-model falls monotonically: +2.5, -2.0, -5.6, -10.7, -13.9 points (every stratum's CI excludes 0). RULE case (model >= .80, ask < .80): n=824, 187 games, hit 0.734 vs ask 0.749 vs model 0.833 (hit-model -9.9 [-13.1, -6.6]); this reproduces Blindspots' numbers.
4. **OOS (B), train Nov 6-17 / test Nov 18-27 (pooled test n=5,124, 134 games, 9 dates):** adding model_p to an ask-only logistic does NOT improve log loss (dLL +0.00013 [-0.00023, +0.00051], positive = worse). The raw model is WORSE than the raw ask (dLL +0.0083 [+0.0031, +0.0134]). No family x side model improved by a CI-excluding margin; PRA YES (+0.0076 [+0.0006, +0.0152]) and NHL (+0.0008 [~0, +0.0015]) got worse.
5. **Floor (D):** by the pre-declared rule all 11 family x side models classify ASK_CONDITIONAL (c CI includes 0). Use the ask-based calibrated estimate, not the raw model and not a shrink-multiplied model. Pooled effective floor: **require ask >= 0.815 (point) / 0.825 (2.5th-percentile conservative)**. Per-family numbers are in section (D) below. The shrink-multiplied model fails because shrink multipliers are 0.93-1.02 yet legs with a large model-ask gap still hit at the ask (see strata), so the multiplied model would still admit ask ~0.70-0.75 legs at about 0.70-0.74 hit.

Confidence: **high** (about 90%) that the standing order's "model 0.80 with ask 0.75 counts as an 80% leg" is not supported on this data and that the model adds under about 1 point beyond the ask in the >= 0.75 region; **moderate** on the exact pooled floor (0.815 +/- 0.01, one month, 17 days, exposed, in-sample fit); **low** on any single family or NHL floor (wide CIs, thin strata); **unknown** for NCAAB (not in k_legs), forward data (none settled), and whether a future model with real conditional signal would behave differently.

## (A) Gap strata, S75 = served model_p >= 0.75, MAIN Nov 6-27

d = model_p - ask; strata s1 d<=0, s2 0<d<=0.03, s3 0.03<d<=0.05, s4 d>0.05, s5 d>0.10 (subset of s4), RULE = model>=.80 & ask<.80. Full 154-cell table in `strata.csv`.

| group | stratum | n | games | days | hit | ask | model | hit-ask pts [95% CI] | hit-model pts [95% CI] | THIN |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---|
| ALL_nba+nhl | s1_d<=0 | 4711 | 242 | 17 | 0.838 | 0.852 | 0.814 | -1.38 [-2.3, -0.4] | +2.48 [+1.5, +3.5] |  |
| ALL_nba+nhl | s2_0<d<=0.03 | 2061 | 243 | 17 | 0.827 | 0.833 | 0.847 | -0.61 [-2.3, +1.0] | -2.02 [-3.7, -0.4] |  |
| ALL_nba+nhl | s3_0.03<d<=0.05 | 935 | 225 | 17 | 0.793 | 0.809 | 0.848 | -1.66 [-4.4, +0.9] | -5.59 [-8.3, -3.0] |  |
| ALL_nba+nhl | s4_d>0.05 | 1362 | 203 | 17 | 0.729 | 0.740 | 0.836 | -1.12 [-4.1, +1.7] | -10.65 [-13.7, -7.8] |  |
| ALL_nba+nhl | s5_d>0.10 | 418 | 133 | 17 | 0.687 | 0.671 | 0.826 | +1.57 [-3.4, +6.4] | -13.89 [-19.0, -9.0] |  |
| ALL_nba+nhl | RULE_m>=.80&a<.80 | 824 | 187 | 17 | 0.734 | 0.749 | 0.833 | -1.45 [-4.6, +1.8] | -9.91 [-13.1, -6.6] |  |
| ALL_nba+nhl | ALL | 9069 | 247 | 17 | 0.815 | 0.827 | 0.828 | -1.19 [-2.1, -0.3] | -1.35 [-2.3, -0.4] |  |
| nba | s1_d<=0 | 4255 | 125 | 17 | 0.839 | 0.853 | 0.812 | -1.40 [-2.4, -0.4] | +2.63 [+1.7, +3.6] |  |
| nba | s2_0<d<=0.03 | 1546 | 125 | 17 | 0.818 | 0.830 | 0.843 | -1.13 [-3.2, +0.9] | -2.50 [-4.6, -0.5] |  |
| nba | s3_0.03<d<=0.05 | 703 | 124 | 17 | 0.775 | 0.801 | 0.840 | -2.54 [-6.0, +0.6] | -6.48 [-10.0, -3.3] |  |
| nba | s4_d>0.05 | 1180 | 122 | 17 | 0.719 | 0.735 | 0.833 | -1.62 [-4.7, +1.4] | -11.45 [-14.6, -8.3] |  |
| nba | s5_d>0.10 | 393 | 111 | 17 | 0.677 | 0.669 | 0.826 | +0.77 [-4.3, +5.8] | -14.88 [-20.1, -9.7] |  |
| nba | RULE_m>=.80&a<.80 | 731 | 124 | 17 | 0.732 | 0.747 | 0.834 | -1.47 [-4.9, +1.9] | -10.22 [-13.7, -6.8] |  |
| nba | ALL | 7684 | 125 | 17 | 0.810 | 0.825 | 0.824 | -1.49 [-2.5, -0.5] | -1.40 [-2.4, -0.4] |  |
| nhl | s1_d<=0 | 456 | 117 | 15 | 0.838 | 0.849 | 0.827 | -1.14 [-4.6, +2.3] | +1.09 [-2.4, +4.6] |  |
| nhl | s2_0<d<=0.03 | 515 | 118 | 16 | 0.854 | 0.845 | 0.860 | +0.95 [-2.0, +3.8] | -0.56 [-3.5, +2.3] |  |
| nhl | s3_0.03<d<=0.05 | 232 | 101 | 16 | 0.845 | 0.835 | 0.874 | +1.00 [-3.8, +5.4] | -2.87 [-7.7, +1.5] |  |
| nhl | s4_d>0.05 | 182 | 81 | 15 | 0.797 | 0.776 | 0.851 | +2.08 [-5.2, +8.4] | -5.44 [-12.6, +0.9] |  |
| nhl | s5_d>0.10 | 25 | 22 | 11 | 0.840 | 0.698 | 0.824 | +14.24 [-1.3, +26.7] | +1.62 [-14.1, +14.1] | THIN |
| nhl | RULE_m>=.80&a<.80 | 93 | 63 | 16 | 0.753 | 0.765 | 0.828 | -1.24 [-11.9, +8.2] | -7.50 [-17.8, +1.8] |  |
| nhl | ALL | 1385 | 122 | 16 | 0.840 | 0.836 | 0.850 | +0.42 [-1.7, +2.6] | -1.05 [-3.2, +1.1] |  |
| nba|yes | s1_d<=0 | 1755 | 125 | 17 | 0.831 | 0.852 | 0.805 | -2.07 [-3.8, -0.4] | +2.59 [+0.8, +4.2] |  |
| nba|yes | s2_0<d<=0.03 | 378 | 109 | 17 | 0.833 | 0.822 | 0.835 | +1.14 [-3.0, +4.8] | -0.18 [-4.3, +3.5] |  |
| nba|yes | s3_0.03<d<=0.05 | 151 | 82 | 16 | 0.762 | 0.792 | 0.831 | -3.03 [-10.3, +3.4] | -6.97 [-14.2, -0.6] |  |
| nba|yes | s4_d>0.05 | 229 | 89 | 17 | 0.690 | 0.737 | 0.832 | -4.69 [-11.0, +1.9] | -14.17 [-20.6, -7.4] |  |
| nba|yes | s5_d>0.10 | 70 | 42 | 16 | 0.700 | 0.682 | 0.834 | +1.83 [-10.9, +13.4] | -13.41 [-26.4, -1.8] |  |
| nba|yes | RULE_m>=.80&a<.80 | 151 | 73 | 17 | 0.755 | 0.752 | 0.832 | +0.26 [-6.9, +7.0] | -7.67 [-15.0, -0.8] |  |
| nba|yes | ALL | 2513 | 125 | 17 | 0.815 | 0.833 | 0.814 | -1.88 [-3.5, -0.3] | +0.07 [-1.6, +1.8] |  |
| nba|no | s1_d<=0 | 2500 | 125 | 17 | 0.844 | 0.853 | 0.817 | -0.94 [-2.5, +0.5] | +2.66 [+1.1, +4.2] |  |
| nba|no | s2_0<d<=0.03 | 1168 | 125 | 17 | 0.813 | 0.832 | 0.846 | -1.87 [-4.1, +0.2] | -3.25 [-5.5, -1.1] |  |
| nba|no | s3_0.03<d<=0.05 | 552 | 120 | 17 | 0.779 | 0.803 | 0.842 | -2.41 [-6.3, +1.2] | -6.35 [-10.3, -2.7] |  |
| nba|no | s4_d>0.05 | 951 | 121 | 17 | 0.726 | 0.734 | 0.834 | -0.88 [-4.6, +2.9] | -10.80 [-14.6, -7.0] |  |
| nba|no | s5_d>0.10 | 323 | 98 | 16 | 0.672 | 0.666 | 0.824 | +0.54 [-5.4, +6.4] | -15.20 [-21.3, -9.0] |  |
| nba|no | RULE_m>=.80&a<.80 | 580 | 117 | 17 | 0.726 | 0.745 | 0.835 | -1.93 [-6.0, +2.1] | -10.88 [-15.0, -6.7] |  |
| nba|no | ALL | 5171 | 125 | 17 | 0.808 | 0.821 | 0.829 | -1.29 [-2.8, +0.1] | -2.11 [-3.7, -0.6] |  |
| nhl|no | s1_d<=0 | 455 | 117 | 15 | 0.837 | 0.849 | 0.827 | -1.18 [-4.7, +2.2] | +1.04 [-2.5, +4.5] |  |
| nhl|no | s2_0<d<=0.03 | 513 | 118 | 16 | 0.854 | 0.845 | 0.860 | +0.86 [-2.1, +3.7] | -0.65 [-3.6, +2.2] |  |
| nhl|no | s3_0.03<d<=0.05 | 232 | 101 | 16 | 0.845 | 0.835 | 0.874 | +1.00 [-3.8, +5.4] | -2.87 [-7.7, +1.5] |  |
| nhl|no | s4_d>0.05 | 180 | 81 | 15 | 0.794 | 0.777 | 0.852 | +1.79 [-5.5, +8.2] | -5.75 [-13.0, +0.5] |  |
| nhl|no | s5_d>0.10 | 25 | 22 | 11 | 0.840 | 0.698 | 0.824 | +14.24 [-1.3, +26.7] | +1.62 [-14.1, +14.1] | THIN |
| nhl|no | RULE_m>=.80&a<.80 | 93 | 63 | 16 | 0.753 | 0.765 | 0.828 | -1.24 [-11.9, +8.2] | -7.50 [-17.8, +1.8] |  |
| nhl|no | ALL | 1380 | 122 | 16 | 0.839 | 0.836 | 0.850 | +0.33 [-1.8, +2.5] | -1.13 [-3.3, +1.1] |  |

NBA families pooled over sides (RULE, d>0.05 and ALL rows; every family x side row is in `strata.csv`):

| group | stratum | n | games | days | hit | ask | model | hit-ask pts [95% CI] | hit-model pts [95% CI] | THIN |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---|
| nba|player_assists|both | s4_d>0.05 | 178 | 94 | 17 | 0.708 | 0.740 | 0.831 | -3.20 [-9.6, +3.1] | -12.33 [-18.8, -6.0] |  |
| nba|player_assists|both | RULE_m>=.80&a<.80 | 120 | 74 | 17 | 0.700 | 0.749 | 0.832 | -4.93 [-13.0, +2.4] | -13.20 [-21.1, -5.7] |  |
| nba|player_assists|both | ALL | 1205 | 125 | 17 | 0.815 | 0.830 | 0.825 | -1.49 [-3.7, +0.6] | -0.96 [-3.1, +1.1] |  |
| nba|player_points|both | s4_d>0.05 | 236 | 97 | 17 | 0.737 | 0.746 | 0.840 | -0.90 [-6.7, +4.8] | -10.25 [-16.1, -4.3] |  |
| nba|player_points|both | RULE_m>=.80&a<.80 | 145 | 87 | 17 | 0.766 | 0.749 | 0.832 | +1.65 [-5.6, +8.5] | -6.65 [-13.9, +0.2] |  |
| nba|player_points|both | ALL | 1681 | 125 | 17 | 0.820 | 0.833 | 0.827 | -1.28 [-3.3, +0.5] | -0.67 [-2.7, +1.2] |  |
| nba|player_points_rebounds_assists|both | s4_d>0.05 | 352 | 109 | 17 | 0.665 | 0.704 | 0.827 | -3.93 [-9.3, +1.3] | -16.27 [-21.9, -10.7] |  |
| nba|player_points_rebounds_assists|both | RULE_m>=.80&a<.80 | 229 | 104 | 17 | 0.699 | 0.726 | 0.841 | -2.69 [-9.3, +3.7] | -14.26 [-20.9, -7.9] |  |
| nba|player_points_rebounds_assists|both | ALL | 974 | 125 | 17 | 0.761 | 0.778 | 0.811 | -1.69 [-4.7, +1.2] | -5.05 [-8.1, -2.1] |  |
| nba|player_rebounds|both | s4_d>0.05 | 197 | 92 | 17 | 0.761 | 0.751 | 0.838 | +1.04 [-5.7, +7.2] | -7.68 [-14.6, -1.4] |  |
| nba|player_rebounds|both | RULE_m>=.80&a<.80 | 112 | 76 | 17 | 0.804 | 0.763 | 0.830 | +4.10 [-3.7, +11.1] | -2.60 [-10.6, +4.4] |  |
| nba|player_rebounds|both | ALL | 1936 | 125 | 17 | 0.829 | 0.833 | 0.825 | -0.42 [-2.0, +1.1] | +0.38 [-1.2, +1.9] |  |
| nba|player_threes|both | s4_d>0.05 | 217 | 102 | 17 | 0.756 | 0.753 | 0.832 | +0.26 [-6.0, +6.6] | -7.67 [-13.9, -1.4] |  |
| nba|player_threes|both | RULE_m>=.80&a<.80 | 125 | 81 | 17 | 0.720 | 0.765 | 0.829 | -4.54 [-14.0, +3.6] | -10.92 [-20.4, -2.8] |  |
| nba|player_threes|both | ALL | 1888 | 125 | 17 | 0.805 | 0.832 | 0.828 | -2.65 [-4.4, -1.0] | -2.27 [-4.0, -0.6] |  |

NBA family x side, d > 0.05 and RULE rows:

| group | stratum | n | games | days | hit | ask | model | hit-ask pts [95% CI] | hit-model pts [95% CI] | THIN |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---|
| nba|player_assists|yes | s4_d>0.05 | 20 | 17 | 11 | 0.750 | 0.741 | 0.815 | +0.90 [-16.9, +17.2] | -6.54 [-24.0, +9.6] | THIN |
| nba|player_assists|yes | RULE_m>=.80&a<.80 | 15 | 14 | 10 | 0.800 | 0.761 | 0.819 | +3.87 [-16.2, +23.4] | -1.89 [-22.4, +18.0] | THIN |
| nba|player_assists|no | s4_d>0.05 | 158 | 85 | 17 | 0.703 | 0.740 | 0.833 | -3.72 [-10.6, +3.1] | -13.07 [-19.9, -6.1] |  |
| nba|player_assists|no | RULE_m>=.80&a<.80 | 105 | 66 | 17 | 0.686 | 0.748 | 0.834 | -6.18 [-15.6, +2.1] | -14.81 [-24.2, -6.7] |  |
| nba|player_points|yes | s4_d>0.05 | 15 | 10 | 7 | 0.533 | 0.757 | 0.850 | -22.33 [-40.4, -3.0] | -31.69 [-49.1, -13.1] | THIN |
| nba|player_points|yes | RULE_m>=.80&a<.80 | 11 | 10 | 8 | 0.909 | 0.770 | 0.834 | +13.91 [-7.3, +23.9] | +7.50 [-12.2, +17.7] | THIN |
| nba|player_points|no | s4_d>0.05 | 221 | 91 | 17 | 0.751 | 0.746 | 0.839 | +0.55 [-6.0, +6.6] | -8.79 [-15.5, -2.6] |  |
| nba|player_points|no | RULE_m>=.80&a<.80 | 134 | 82 | 17 | 0.754 | 0.747 | 0.832 | +0.64 [-7.0, +7.6] | -7.81 [-15.6, -0.7] |  |
| nba|player_points_rebounds_assists|yes | s4_d>0.05 | 134 | 65 | 17 | 0.664 | 0.717 | 0.826 | -5.30 [-13.6, +3.0] | -16.16 [-24.8, -7.6] |  |
| nba|player_points_rebounds_assists|yes | RULE_m>=.80&a<.80 | 77 | 51 | 16 | 0.701 | 0.737 | 0.839 | -3.56 [-13.8, +6.5] | -13.80 [-24.1, -3.5] |  |
| nba|player_points_rebounds_assists|no | s4_d>0.05 | 218 | 94 | 16 | 0.665 | 0.696 | 0.828 | -3.09 [-9.9, +3.6] | -16.33 [-22.9, -9.6] |  |
| nba|player_points_rebounds_assists|no | RULE_m>=.80&a<.80 | 152 | 81 | 17 | 0.697 | 0.720 | 0.842 | -2.26 [-10.3, +5.6] | -14.49 [-22.2, -6.5] |  |
| nba|player_rebounds|yes | s4_d>0.05 | 35 | 28 | 13 | 0.714 | 0.794 | 0.866 | -7.97 [-21.7, +6.1] | -15.21 [-29.0, -1.4] | THIN |
| nba|player_rebounds|yes | RULE_m>=.80&a<.80 | 24 | 21 | 11 | 0.708 | 0.773 | 0.824 | -6.46 [-25.7, +10.2] | -11.52 [-31.0, +5.2] | THIN |
| nba|player_rebounds|no | s4_d>0.05 | 162 | 79 | 17 | 0.772 | 0.742 | 0.832 | +2.98 [-4.3, +9.8] | -6.05 [-13.6, +1.1] |  |
| nba|player_rebounds|no | RULE_m>=.80&a<.80 | 88 | 67 | 17 | 0.830 | 0.760 | 0.831 | +6.98 [-1.6, +14.8] | -0.17 [-8.5, +7.6] |  |
| nba|player_threes|yes | s4_d>0.05 | 25 | 24 | 13 | 0.840 | 0.747 | 0.817 | +9.32 [-6.0, +22.5] | +2.33 [-13.0, +15.4] | THIN |
| nba|player_threes|yes | RULE_m>=.80&a<.80 | 24 | 23 | 12 | 0.875 | 0.768 | 0.822 | +10.71 [-3.3, +23.1] | +5.29 [-8.3, +17.5] | THIN |
| nba|player_threes|no | s4_d>0.05 | 192 | 91 | 17 | 0.745 | 0.754 | 0.835 | -0.92 [-8.2, +5.6] | -8.97 [-16.2, -2.5] |  |
| nba|player_threes|no | RULE_m>=.80&a<.80 | 101 | 69 | 17 | 0.683 | 0.765 | 0.831 | -8.17 [-18.4, +1.1] | -14.77 [-24.9, -5.5] |  |

Reading: in every NBA family the d>0.05 and RULE strata show hit far under the model (-6 to -32 points) and about at the ask. NBA YES families are THIN in s4/RULE for several cells. NHL (all points NO; YES has 5 legs) shows hit-ask +0.4 overall and no clear gap pattern, but its s5 stratum is THIN (25 legs, 22 games) and CIs are wide; NHL is "ask-conditional by default", not proven so.

Holm: my own bootstrap p-values are resolution-limited (2000 draws gives p >= 1/2001 per cell, x154 cells = Holm floor 0.077), so the in-script Holm cannot reject at 5% by construction; do not read that as "no effect". The shared ledger's CI-based Holm (546 looks on this sample after this round, split-normal reconstruction) is the usable one: of this round's 474 looks 46 reject zero. 7 of those are degenerate THIN artifacts (NHL YES, 5 legs all hit; NBA assists YES d>0.10, tiny n). The other 39 are 19 negative hit-model strata cells (s3/s4/s5/RULE, pooled and NBA, plus PRA) and 20 (C) rows where p* sits below the nominal model. **Zero non-THIN hit-ask cells reject** (the ask is about right, modestly high by ~1 point).

## (B) Regressions, hit ~ a + b*logit(ask) + c*logit(model_p), MAIN (R1 = model_p >= 0.75; R2 = all served p 0.05-0.95)

| model | n | games | b (ask) [95% CI] | c (model) [95% CI] | b+c | ask-only b0 [CI] | c boot p / Holm p |
|---|---:|---:|---|---|---|---|---|
| R1:P_ALL | 9069 | 247 | 0.91 [+0.74, +1.07] | -0.03 [-0.22, +0.18] | 0.88 [+0.74, +1.03] | 0.90 [+0.77, +1.02] | 0.810 / 1.000 |
| R1:P_YES | 2518 | 130 | 0.91 [+0.57, +1.23] | +0.03 [-0.36, +0.45] | 0.94 [+0.62, +1.29] | 0.92 [+0.66, +1.18] | 0.900 / 1.000 |
| R1:P_NO | 6551 | 247 | 0.93 [+0.73, +1.12] | -0.07 [-0.29, +0.17] | 0.86 [+0.70, +1.03] | 0.90 [+0.75, +1.04] | 0.565 / 1.000 |
| R1:L_NBA | 7684 | 125 | 0.93 [+0.75, +1.10] | -0.10 [-0.32, +0.14] | 0.83 [+0.67, +1.00] | 0.89 [+0.76, +1.02] | 0.381 / 1.000 |
| R1:L_NHL | 1385 | 122 | 0.65 [+0.04, +1.25] | +0.31 [-0.24, +0.87] | 0.96 [+0.62, +1.32] | 0.90 [+0.56, +1.25] | 0.286 / 1.000 |
| R1:nba|player_assists|yes | 354 | 119 | 0.38 [-0.58, +1.34] | +0.55 [-0.67, +1.97] | 0.92 [-0.13, +2.14] | 0.56 [-0.25, +1.36] | 0.386 / 1.000 |
| R1:nba|player_assists|no | 851 | 125 | 1.23 [+0.77, +1.81] | -0.46 [-1.07, +0.16] | 0.77 [+0.35, +1.23] | 1.04 [+0.67, +1.48] | 0.151 / 1.000 |
| R1:nba|player_points|yes | 443 | 123 | 1.74 [+0.88, +2.61] | -0.13 [-0.93, +0.80] | 1.62 [+0.65, +2.69] | 1.70 [+0.86, +2.56] | 0.765 / 1.000 |
| R1:nba|player_points|no | 1238 | 125 | 0.83 [+0.46, +1.20] | +0.01 [-0.44, +0.50] | 0.85 [+0.47, +1.23] | 0.84 [+0.54, +1.14] | 0.938 / 1.000 |
| R1:nba|player_points_rebounds_assists|yes | 425 | 117 | 0.89 [+0.30, +1.54] | -0.30 [-0.94, +0.44] | 0.60 [+0.01, +1.30] | 0.83 [+0.31, +1.41] | 0.431 / 1.000 |
| R1:nba|player_points_rebounds_assists|no | 549 | 121 | 1.02 [+0.65, +1.39] | -0.26 [-0.91, +0.37] | 0.76 [+0.19, +1.39] | 1.00 [+0.65, +1.32] | 0.443 / 1.000 |
| R1:nba|player_rebounds|yes | 698 | 124 | 0.71 [-0.08, +1.46] | +0.03 [-0.68, +0.77] | 0.74 [+0.05, +1.45] | 0.73 [+0.07, +1.37] | 0.942 / 1.000 |
| R1:nba|player_rebounds|no | 1238 | 125 | 0.97 [+0.48, +1.44] | -0.15 [-0.73, +0.52] | 0.82 [+0.42, +1.30] | 0.89 [+0.57, +1.25] | 0.656 / 1.000 |
| R1:nba|player_threes|yes | 593 | 125 | 0.39 [-0.46, +1.18] | +0.81 [-0.25, +1.97] | 1.21 [+0.40, +2.09] | 0.77 [+0.13, +1.36] | 0.145 / 1.000 |
| R1:nba|player_threes|no | 1295 | 125 | 0.84 [+0.38, +1.35] | -0.09 [-0.64, +0.46] | 0.75 [+0.45, +1.09] | 0.79 [+0.49, +1.10] | 0.700 / 1.000 |
| R1:P_FE | 9069 | 247 | 0.91 [+0.73, +1.08] | -0.04 [-0.25, +0.17] | 0.87 [+0.72, +1.02] | 0.89 [+0.76, +1.02] | 0.701 / 1.000 |
| R2:P_ALL | 51942 | 247 | 0.93 [+0.81, +1.04] | +0.09 [-0.02, +0.21] | 1.02 [+0.99, +1.05] | 1.01 [+0.98, +1.04] | 0.132 / 1.000 |
| R2:P_YES | 27115 | 247 | 0.95 [+0.83, +1.08] | +0.07 [-0.06, +0.19] | 1.02 [+0.99, +1.05] | 1.01 [+0.99, +1.04] | 0.308 / 1.000 |
| R2:P_NO | 24827 | 247 | 0.89 [+0.78, +1.01] | +0.13 [+0.01, +0.25] | 1.02 [+0.99, +1.06] | 1.01 [+0.98, +1.05] | 0.028 / 0.532 |

c bootstrap p is two-sided, floor 1/2001; Holm across all 19 models. b0 is the ask-only slope (b0 = 1 and a0 = 0 would mean the ask is exactly calibrated).
R1 pooled: b+c = 0.88 [0.74, 1.03]; ask-only b0 = 0.90 [0.77, 1.02], consistent with "ask minus about a point", slope near 1.
R2 (wide range, informational): c = +0.09 [-0.02, +0.21] pooled; NO side +0.13 [+0.01, +0.25] (Holm p 0.53). Across the whole range the model has a small positive weight (about 10%); it is not present in the 0.75+ region and is worth under 1 point at the rule's operating point.

OOS split (train Nov 6-17, test Nov 18-27; log loss, lower = better; dLL > 0 means the first predictor is worse):

| model | test n | test games | LL ask | LL model | LL ask-fit | LL ask+model | dLL(ask+model - ask-fit) [CI] | dLL(model - ask) [CI] |
|---|---:|---:|---:|---:|---:|---:|---|---|
| R1:P_ALL | 5124 | 134 | 0.4650 | 0.4733 | 0.4652 | 0.4653 | +0.0001 [-0.0002, +0.0005] | +0.0083 [+0.0031, +0.0134] |
| R1:P_YES | 1421 | 72 | 0.4540 | 0.4630 | 0.4566 | 0.4566 | +0.0001 [-0.0005, +0.0006] | +0.0089 [-0.0016, +0.0191] |
| R1:P_NO | 3703 | 134 | 0.4693 | 0.4773 | 0.4691 | 0.4697 | +0.0006 [-0.0004, +0.0016] | +0.0080 [+0.0018, +0.0139] |
| R1:L_NBA | 4338 | 69 | 0.4729 | 0.4826 | 0.4729 | 0.4729 | -0.0001 [-0.0005, +0.0003] | +0.0097 [+0.0038, +0.0158] |
| R1:L_NHL | 786 | 65 | 0.4216 | 0.4218 | 0.4227 | 0.4235 | +0.0008 [+0.0000, +0.0015] | +0.0002 [-0.0077, +0.0082] |
| R1:nba|player_assists|yes | 195 | 65 | 0.4767 | 0.4759 | 0.4801 | 0.4906 | +0.0105 [-0.0066, +0.0282] | -0.0008 [-0.0260, +0.0230] |
| R1:nba|player_assists|no | 489 | 69 | 0.4963 | 0.5106 | 0.5082 | 0.5063 | -0.0019 [-0.0066, +0.0022] | +0.0143 [-0.0017, +0.0323] |
| R1:nba|player_points|yes | 273 | 69 | 0.4140 | 0.4304 | 0.4136 | 0.4199 | +0.0063 [-0.0018, +0.0146] | +0.0163 [-0.0026, +0.0334] |
| R1:nba|player_points|no | 719 | 69 | 0.4509 | 0.4535 | 0.4540 | 0.4565 | +0.0025 [-0.0005, +0.0055] | +0.0026 [-0.0082, +0.0137] |
| R1:nba|player_points_rebounds_assists|yes | 248 | 65 | 0.4932 | 0.5259 | 0.5233 | 0.5310 | +0.0076 [+0.0006, +0.0152] | +0.0326 [-0.0003, +0.0721] |
| R1:nba|player_points_rebounds_assists|no | 306 | 69 | 0.5251 | 0.5652 | 0.5253 | 0.5261 | +0.0008 [-0.0004, +0.0020] | +0.0401 [+0.0071, +0.0760] |
| R1:nba|player_rebounds|yes | 384 | 68 | 0.4242 | 0.4283 | 0.4288 | 0.4290 | +0.0002 [-0.0008, +0.0012] | +0.0041 [-0.0093, +0.0163] |
| R1:nba|player_rebounds|no | 687 | 69 | 0.4690 | 0.4769 | 0.4708 | 0.4709 | +0.0000 [-0.0001, +0.0002] | +0.0079 [-0.0039, +0.0196] |
| R1:nba|player_threes|yes | 318 | 69 | 0.4817 | 0.4776 | 0.4820 | 0.4798 | -0.0021 [-0.0103, +0.0057] | -0.0041 [-0.0174, +0.0092] |
| R1:nba|player_threes|no | 719 | 69 | 0.4970 | 0.5011 | 0.4940 | 0.4969 | +0.0028 [-0.0005, +0.0062] | +0.0041 [-0.0061, +0.0140] |
| R1:P_FE | 5124 | 134 | 0.4650 | 0.4733 | 0.4673 | 0.4675 | +0.0002 [-0.0002, +0.0006] | +0.0083 [+0.0031, +0.0134] |
| R2:P_ALL | 28685 | 134 | 0.5459 | 0.5555 | 0.5454 | 0.5454 | -0.0000 [-0.0000, +0.0000] | +0.0095 [+0.0046, +0.0142] |
| R2:P_YES | 14909 | 134 | 0.5357 | 0.5451 | 0.5355 | 0.5359 | +0.0004 [+0.0001, +0.0008] | +0.0093 [+0.0042, +0.0143] |
| R2:P_NO | 13776 | 134 | 0.5570 | 0.5667 | 0.5563 | 0.5561 | -0.0002 [-0.0004, -0.0000] | +0.0097 [+0.0049, +0.0143] |

## (C) Ask-conditional calibrated p (full MAIN fit; CIs by refit per bootstrap draw)

| model | (model, ask) | p* ask+model [95% CI] | p* ask-only [95% CI] | empirical +/-0.02 window: n / games / hit [CI] |
|---|---|---|---|---|
| R1:P_ALL | (0.80, 0.75) | 0.742 [0.725, 0.759] | 0.742 [0.725, 0.759] | 184 / 104 / 0.734 [0.656, 0.804] |
| R1:P_ALL | (0.85, 0.80) | 0.788 [0.771, 0.803] | 0.789 [0.777, 0.800] | 388 / 168 / 0.758 [0.709, 0.806] |
| R1:P_ALL | (0.90, 0.85) | 0.834 [0.815, 0.853] | 0.836 [0.828, 0.845] | 272 / 154 / 0.849 [0.808, 0.891] |
| R1:P_ALL | (0.80, 0.70) | 0.696 [0.669, 0.723] | 0.697 [0.672, 0.721] | 80 / 63 / 0.613 [0.500, 0.716] |
| R1:P_YES | (0.80, 0.75) | 0.732 [0.698, 0.767] | 0.732 [0.699, 0.764] | 44 / 30 / 0.705 [0.558, 0.837] |
| R1:P_YES | (0.85, 0.80) | 0.782 [0.751, 0.816] | 0.781 [0.761, 0.801] | 62 / 48 / 0.790 [0.684, 0.881] |
| R1:P_YES | (0.90, 0.85) | 0.834 [0.792, 0.872] | 0.831 [0.815, 0.846] | 32 / 26 / 0.906 [0.800, 1.000] THIN |
| R1:P_YES | (0.80, 0.70) | 0.685 [0.633, 0.736] | 0.684 [0.636, 0.730] | 12 / 10 / 0.667 [0.385, 0.917] THIN |
| R1:P_NO | (0.80, 0.75) | 0.746 [0.725, 0.766] | 0.745 [0.724, 0.766] | 140 / 92 / 0.743 [0.652, 0.827] |
| R1:P_NO | (0.85, 0.80) | 0.789 [0.771, 0.807] | 0.791 [0.776, 0.806] | 326 / 157 / 0.752 [0.697, 0.802] |
| R1:P_NO | (0.90, 0.85) | 0.833 [0.812, 0.854] | 0.838 [0.826, 0.850] | 240 / 143 / 0.842 [0.794, 0.886] |
| R1:P_NO | (0.80, 0.70) | 0.699 [0.667, 0.729] | 0.700 [0.670, 0.729] | 68 / 54 / 0.603 [0.476, 0.714] |
| R1:L_NBA | (0.80, 0.75) | 0.739 [0.721, 0.757] | 0.739 [0.721, 0.757] | 166 / 87 / 0.729 [0.649, 0.804] |
| R1:L_NBA | (0.85, 0.80) | 0.781 [0.763, 0.799] | 0.785 [0.773, 0.798] | 312 / 114 / 0.772 [0.719, 0.822] |
| R1:L_NBA | (0.90, 0.85) | 0.825 [0.802, 0.848] | 0.833 [0.824, 0.842] | 180 / 92 / 0.828 [0.771, 0.879] |
| R1:L_NBA | (0.80, 0.70) | 0.692 [0.664, 0.719] | 0.693 [0.668, 0.719] | 71 / 54 / 0.620 [0.500, 0.732] |
| R1:L_NHL | (0.80, 0.75) | 0.769 [0.723, 0.812] | 0.765 [0.722, 0.807] | 18 / 17 / 0.778 [0.579, 0.947] THIN |
| R1:L_NHL | (0.85, 0.80) | 0.817 [0.783, 0.850] | 0.808 [0.779, 0.836] | 76 / 54 / 0.697 [0.573, 0.819] |
| R1:L_NHL | (0.90, 0.85) | 0.865 [0.831, 0.897] | 0.852 [0.832, 0.873] | 92 / 62 / 0.891 [0.826, 0.948] |
| R1:L_NHL | (0.80, 0.70) | 0.738 [0.662, 0.804] | 0.722 [0.659, 0.781] | 9 / 9 / 0.556 [0.222, 0.889] THIN |
| R1:P_FE | (0.80, 0.75) | 0.743 [0.726, 0.760] | 0.743 [0.726, 0.760] | 184 / 104 / 0.734 [0.656, 0.804] |
| R1:P_FE | (0.85, 0.80) | 0.787 [0.772, 0.802] | 0.789 [0.777, 0.800] | 388 / 168 / 0.758 [0.709, 0.806] |
| R1:P_FE | (0.90, 0.85) | 0.833 [0.814, 0.851] | 0.836 [0.827, 0.845] | 272 / 154 / 0.849 [0.808, 0.891] |
| R1:P_FE | (0.80, 0.70) | 0.696 [0.670, 0.723] | 0.698 [0.674, 0.721] | 80 / 63 / 0.613 [0.500, 0.716] |
| R2:P_ALL | (0.80, 0.75) | 0.745 [0.732, 0.757] | 0.737 [0.731, 0.743] | 184 / 104 / 0.734 [0.656, 0.804] |
| R2:P_ALL | (0.85, 0.80) | 0.797 [0.784, 0.810] | 0.790 [0.783, 0.796] | 388 / 168 / 0.758 [0.709, 0.806] |
| R2:P_ALL | (0.90, 0.85) | 0.850 [0.837, 0.862] | 0.842 [0.835, 0.849] | 272 / 154 / 0.849 [0.808, 0.891] |
| R2:P_ALL | (0.80, 0.70) | 0.698 [0.680, 0.716] | 0.685 [0.679, 0.690] | 80 / 63 / 0.613 [0.500, 0.716] |

(0.80, 0.75) by family x side (R1; windows are small, mostly THIN, descriptive only):

| family x side | p* ask+model [CI] | window n / games / hit | THIN |
|---|---|---|---|
| nba|player_assists|yes | 0.778 [0.673, 0.866] | 8 / 7 / 0.625 | THIN |
| nba|player_assists|no | 0.734 [0.690, 0.779] | 21 / 19 / 0.667 | THIN |
| nba|player_points|yes | 0.640 [0.530, 0.751] | 2 / 2 / 0.500 | THIN |
| nba|player_points|no | 0.748 [0.710, 0.788] | 22 / 19 / 0.682 | THIN |
| nba|player_points_rebounds_assists|yes | 0.716 [0.656, 0.771] | 17 / 14 / 0.765 | THIN |
| nba|player_points_rebounds_assists|no | 0.754 [0.716, 0.792] | 15 / 15 / 0.800 | THIN |
| nba|player_rebounds|yes | 0.763 [0.679, 0.841] | 7 / 5 / 0.571 | THIN |
| nba|player_rebounds|no | 0.757 [0.714, 0.800] | 31 / 26 / 0.839 | THIN |
| nba|player_threes|yes | 0.776 [0.689, 0.851] | 10 / 9 / 0.800 | THIN |
| nba|player_threes|no | 0.726 [0.678, 0.771] | 33 / 30 / 0.697 |  |

Model-based CIs for P_ALL / P_FE / NBA / NO exclude 0.80 and include the ask 0.75 only at the top. No eligible family has p*(0.80, 0.75) >= 0.80 (max 0.778, assists YES, CI [0.673, 0.866], THIN).

## (D) What to use for the 80% floor, per family

Mechanical rule (PREREG): ASK_CONDITIONAL if c's CI includes 0; else SHRINK if p*(0.80, 0.75) < 0.78 or s4 hit-model < -3 pts; else RAW. Result: **all 11 family x side models are ASK_CONDITIONAL.** For ASK_CONDITIONAL the number to use is the ask-only calibrated p (about ask - 0.8 to 1.4 points), and the effective floor on the ask is the smallest ask where that p reaches 0.80.

| family x side | c [CI] | p*(0.80,0.75) | s4 hit-model pts (games) | class | shrink mult | ask-only floor (point / conservative) | ask+model floor @m=.85 |
|---|---|---|---|---|---:|---|---|
| L_NHL | +0.31 [-0.24, +0.87] | 0.769 | -5.4 (81) | ASK_CONDITIONAL | 0.988 | 0.795 / 0.820 | 0.775 |
| nba|player_assists|yes | +0.55 [-0.67, +1.97] | 0.778 | -6.5 (17) | ASK_CONDITIONAL | 1.012 | 0.815 / NONE | 0.720 |
| nba|player_assists|no | -0.46 [-1.07, +0.16] | 0.734 | -13.1 (85) | ASK_CONDITIONAL | 0.979 | 0.815 / 0.840 | 0.825 |
| nba|player_points|yes | -0.13 [-0.93, +0.80] | 0.640 | -31.7 (10) | ASK_CONDITIONAL | 1.023 | 0.830 / 0.850 | 0.835 |
| nba|player_points|no | +0.01 [-0.44, +0.50] | 0.748 | -8.8 (91) | ASK_CONDITIONAL | 0.981 | 0.815 / 0.840 | 0.815 |
| nba|player_points_rebounds_assists|yes | -0.30 [-0.94, +0.44] | 0.716 | -16.2 (65) | ASK_CONDITIONAL | 0.928 | 0.845 / 0.915 | 0.850 |
| nba|player_points_rebounds_assists|no | -0.26 [-0.91, +0.37] | 0.754 | -16.3 (94) | ASK_CONDITIONAL | 0.945 | 0.805 / 0.840 | 0.815 |
| nba|player_rebounds|yes | +0.03 [-0.68, +0.77] | 0.763 | -15.2 (28) | ASK_CONDITIONAL | 1.017 | 0.805 / 0.845 | 0.805 |
| nba|player_rebounds|no | -0.15 [-0.73, +0.52] | 0.757 | -6.0 (79) | ASK_CONDITIONAL | 0.997 | 0.800 / 0.825 | 0.805 |
| nba|player_threes|yes | +0.81 [-0.25, +1.97] | 0.776 | +2.3 (24) | ASK_CONDITIONAL | 1.010 | 0.815 / 0.850 | 0.680 |
| nba|player_threes|no | -0.09 [-0.64, +0.46] | 0.726 | -9.0 (91) | ASK_CONDITIONAL | 0.956 | 0.835 / 0.860 | 0.840 |

Pooled floors (ask+model fit at reference model 0.80 / 0.85 / 0.90 and ask-only; point and 2.5th-percentile conservative):

| model | ref | floor point | floor conservative |
|---|---|---|---|
| R1:P_ALL | 0.8 | 0.815 | 0.825 |
| R1:P_ALL | 0.85 | 0.815 | 0.830 |
| R1:P_ALL | 0.9 | 0.820 | 0.840 |
| R1:P_ALL | askonly | 0.815 | 0.825 |
| R1:P_YES | 0.8 | 0.820 | 0.840 |
| R1:P_YES | 0.85 | 0.820 | 0.840 |
| R1:P_YES | 0.9 | 0.820 | 0.860 |
| R1:P_YES | askonly | 0.820 | 0.840 |
| R1:P_NO | 0.8 | 0.810 | 0.825 |
| R1:P_NO | 0.85 | 0.815 | 0.830 |
| R1:P_NO | 0.9 | 0.820 | 0.845 |
| R1:P_NO | askonly | 0.810 | 0.825 |
| R1:L_NBA | 0.8 | 0.815 | 0.825 |
| R1:L_NBA | 0.85 | 0.820 | 0.835 |
| R1:L_NBA | 0.9 | 0.830 | 0.850 |
| R1:L_NBA | askonly | 0.820 | 0.830 |
| R1:L_NHL | 0.8 | 0.800 | 0.890 |
| R1:L_NHL | 0.85 | 0.775 | 0.820 |
| R1:L_NHL | 0.9 | 0.735 | 0.825 |
| R1:L_NHL | askonly | 0.795 | 0.820 |
| R1:P_FE | 0.8 | 0.815 | 0.825 |
| R1:P_FE | 0.85 | 0.815 | 0.830 |
| R1:P_FE | 0.9 | 0.820 | 0.840 |
| R1:P_FE | askonly | 0.815 | 0.825 |

Recommended definition (the pre-declared outputs, then a judgment overlay that is NOT part of the prereg):
- Pre-declared: per family x side, the calibrated p for the 80% floor is the ask-only estimate; the effective rule is "require ask >= family ask-only floor" (column above; point 0.800-0.845, conservative 0.820-0.915). Do NOT use raw model_p, and do NOT use model_p x shrink multiplier, as the 80% test.
- Judgment overlay (use only to be more conservative, per-family CIs are wide): a single default of **ask >= 0.825** (pooled conservative) for every family, with PRA and NBA 3PM NO held to the stricter conservative figures in the table (PRA YES 0.915 is a wide-CI upper end; treat PRA as not 80%-eligible, consistent with the reliability report). Model_p can still be used as a tiebreaker or a veto (model below the ask is a bad sign: s1 stratum), never as a substitute for the ask.
- In practice this means the standing order's example (ask 0.75, model 0.80) should be treated as a ~0.74 leg, not an 0.80 leg.

## Nov 28-29 sanity check (BARRED, 2 dates, not used for fitting, not registered, mostly THIN)

| group | stratum | n | games | days | hit | ask | model | hit-ask pts [95% CI] | hit-model pts [95% CI] | THIN |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---|
| ALL_nba+nhl | s1_d<=0 | 553 | 28 | 2 | 0.857 | 0.852 | 0.815 | +0.53 [-2.5, +3.4] | +4.21 [+1.2, +7.1] | THIN |
| ALL_nba+nhl | s2_0<d<=0.03 | 245 | 30 | 2 | 0.849 | 0.835 | 0.850 | +1.44 [-3.7, +6.1] | -0.15 [-5.3, +4.5] |  |
| ALL_nba+nhl | s3_0.03<d<=0.05 | 105 | 28 | 2 | 0.838 | 0.812 | 0.853 | +2.61 [-5.6, +10.1] | -1.46 [-9.7, +6.0] | THIN |
| ALL_nba+nhl | s4_d>0.05 | 224 | 30 | 2 | 0.732 | 0.743 | 0.839 | -1.08 [-8.1, +6.0] | -10.65 [-17.7, -3.3] |  |
| ALL_nba+nhl | s5_d>0.10 | 67 | 19 | 2 | 0.731 | 0.670 | 0.830 | +6.09 [-5.3, +18.1] | -9.85 [-20.5, +2.5] | THIN |
| ALL_nba+nhl | RULE_m>=.80&a<.80 | 135 | 29 | 2 | 0.681 | 0.748 | 0.837 | -6.68 [-15.4, +1.2] | -15.55 [-23.9, -7.6] | THIN |
| ALL_nba+nhl | ALL | 1127 | 30 | 2 | 0.829 | 0.823 | 0.831 | +0.60 [-2.3, +3.8] | -0.22 [-3.3, +3.2] |  |
| nba | s1_d<=0 | 518 | 15 | 2 | 0.857 | 0.852 | 0.814 | +0.47 [-2.4, +3.2] | +4.28 [+1.4, +7.0] | THIN |
| nba | s2_0<d<=0.03 | 180 | 15 | 2 | 0.822 | 0.828 | 0.843 | -0.54 [-6.6, +5.1] | -2.09 [-8.2, +3.5] | THIN |
| nba | s3_0.03<d<=0.05 | 69 | 15 | 2 | 0.812 | 0.802 | 0.843 | +0.97 [-11.7, +10.8] | -3.10 [-15.7, +6.7] | THIN |
| nba | s4_d>0.05 | 174 | 15 | 2 | 0.701 | 0.735 | 0.837 | -3.39 [-11.5, +4.3] | -13.54 [-21.9, -5.4] | THIN |
| nba | s5_d>0.10 | 59 | 14 | 2 | 0.695 | 0.668 | 0.832 | +2.69 [-10.7, +16.4] | -13.69 [-26.3, -0.3] | THIN |
| nba | RULE_m>=.80&a<.80 | 107 | 15 | 2 | 0.654 | 0.745 | 0.839 | -9.08 [-19.1, -1.3] | -18.45 [-28.0, -10.7] | THIN |
| nba | ALL | 941 | 15 | 2 | 0.818 | 0.822 | 0.826 | -0.40 [-3.6, +3.1] | -0.77 [-4.2, +3.0] | THIN |
| nhl | s1_d<=0 | 35 | 13 | 2 | 0.857 | 0.843 | 0.826 | +1.46 [-12.2, +12.5] | +3.13 [-10.6, +14.2] | THIN |
| nhl | s2_0<d<=0.03 | 65 | 15 | 2 | 0.923 | 0.854 | 0.871 | +6.92 [-0.4, +13.4] | +5.22 [-2.0, +11.6] | THIN |
| nhl | s3_0.03<d<=0.05 | 36 | 13 | 2 | 0.889 | 0.831 | 0.872 | +5.75 [-3.5, +15.9] | +1.67 [-7.5, +11.8] | THIN |
| nhl | s4_d>0.05 | 50 | 15 | 2 | 0.840 | 0.770 | 0.846 | +6.96 [-10.3, +20.4] | -0.59 [-17.3, +12.7] | THIN |
| nhl | s5_d>0.10 | 8 | 5 | 2 | 1.000 | 0.689 | 0.815 | +31.13 [+29.4, +34.0] | +18.47 [+17.0, +21.4] | THIN |
| nhl | RULE_m>=.80&a<.80 | 28 | 14 | 2 | 0.786 | 0.761 | 0.830 | +2.50 [-21.3, +20.6] | -4.47 [-27.9, +13.2] | THIN |
| nhl | ALL | 186 | 15 | 2 | 0.882 | 0.825 | 0.856 | +5.68 [+0.3, +10.8] | +2.58 [-2.8, +7.5] | THIN |

`barred_sanity.csv` applies the main-window pooled fits to those legs: S75 hit 0.829 vs mean ask 0.823, predicted (ask-only) 0.811, predicted (ask+model) 0.811; RULE (n=135, 29 games THIN) hit 0.681 [0.597, 0.761] vs ask 0.748, pred 0.741 / 0.739, model 0.837; d>0.05 (n=224, 30 games) hit 0.732 vs ask 0.743, pred 0.736 / 0.735. Direction agrees with the main window (hit tracks the ask, far under the model). NHL is positive vs the ask in these two days, but every NHL cell is THIN. This is a sanity check only.

## Looks and ledger

474 looks registered in `look_ledger/LOOK_LEDGER.jsonl` under the same sample id as the reliability round (`klegs_reliability_075_095_nov6_27`, same data): 308 strata (154 cells x hit-ask, hit-model), 19 c, 19 dLL(ask+model - ask-fit), 128 (C) rows. The sample is now at 546 looks; summary in `look_ledger/2026-12-02_ask_conditional_floor.json`. No variants run after the real run.

## Caveats

Exposed, closed, one month, 17 dates; game clustering only (same-day, same-player and same-team dependence beyond game is not modeled). Selecting on model_p >= 0.75 restricts the model's range (sd 0.049), which limits power on c; the wide-range R2 fit and the OOS test are the cross-checks and agree. Family x side models are low-powered. The logistic fits are in-sample for p*/floors; OOS shows no benefit from the model term. Ask is the builder's quote-time ask; fees are not modeled here (descriptive calibration, not returns). Sealed NCAAB look and the quote-time logger are the forward tests; nothing here promotes anything.
