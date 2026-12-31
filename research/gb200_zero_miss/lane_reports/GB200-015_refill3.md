# GB200-015 — NHL G_minutes_rest — Refill pass 3 (R2 launch)

**Lane:** G_minutes_rest (NHL only) · **Launch id:** `00_FBQ-GB200-015-R2_nhl_G_minute` · **Refill pass 3** · **Date:** 2026-12-30 PT · **Research only — no bets, no orders, no DB writes, no live changes, no git operations.**

New versioned report (`GB200-015_refill3.md`). Earlier `GB200-015_refill1.md` and `GB200-015_refill2.md` are untouched; no existing study file was overwritten. Read earlier lane reports (`GB200-015_refill1/2.md`, NHL lanes `00_FBQ-GB200-009-R2`, `00_FBQ-GB200-010-R2`) and prior sweep ledgers, then tested only NEW variants or new red-team checks. No identical tests were repeated.

## Summary

- **Universe:** distinct real NHL Kalshi ticket legs in the 80–95% price band (`0.80 <= price < 0.95`). **Discovery** (`is_holdout == 0`, 2026-10-29..2026-12-27): **1,013 legs, 168 games, 23 slate dates**. **Holdout** (`is_holdout == 1`, 2026-12-28 and 2026-12-29): **42 legs, 17 games, 2 dates** (team_total 17, alt_spread 15, total 9, spread 1; 33 subject-team rows with pregame strength). Holdout was read once, after 45 rules were frozen on discovery.

- **Variant count:** **3,957 NEW discovery variants** across four families — real NHL legs 1,541, role/minutes probe 538, historical real-vig NHL 803, Kalshi NHL 85–95c universe 1,075. Plus **45 frozen rules** (21 candidates + 24 references) scored once on the real-leg holdout. Combined ledger: `combined_ledger_r2.csv`, `combined_summary_r2.json`.

- **Multiple testing (BH q=0.10 and Bonferroni):** under conservative `p_cons = max(game-cluster t p, two-sided binomial p vs mean price)`, **0 of 3,957 variants pass BH q=0.10 and 0 pass Bonferroni in any family or combined** (combined Bonferroni alpha 1.26e-05). Cluster-p-only passes (not certified): 107 combined (real 90, role 19, hist 2, Kalshi 10), concentrated in small all-hit cells with near-zero cluster residual variance.

- **No candidate filter is CONFIRMED on the holdout.** Of 21 frozen candidates: **INCONCLUSIVE = 18, NOT CONFIRMED = 3, CONFIRMED = 0** (real 7 INCONCLUSIVE / 1 NOT CONFIRMED; role 4 INCONCLUSIVE; hist 4 INCONCLUSIVE; Kalshi 3 INCONCLUSIVE / 2 NOT CONFIRMED). Across all 45 frozen rules: 34 INCONCLUSIVE, 11 NOT CONFIRMED. Holdout BH q=0.10 on `p_cons` across scorable rules: **0 passes**.

- **Baseline (80–95% band):** discovery hit **88.94%** vs mean price **87.69%** (edge **+1.26c**, p_cons=0.2722, 168 games). Holdout hit **90.48%** vs price **90.31%** (edge **+0.17c**, p_cons=1.0, 17 games). Still no band-level mispricing.

- **NEW strongest discovery signal — prior-10 close-game rate `pre_close10_bin=high`: real legs n=399, hit 92.73% vs price 88.25% (+4.48c, p_cons=0.00395, 76 games, 3/3 folds: F1 +2.85c n=40, F2 +4.46c n=171, F3 +4.85c n=188).** Red-team: leave-one-date-out edges stay **+3.90c..+4.77c** (p_max 0.0197); excluding top date 2026-12-21 gives n=306 +4.36c p=0.0195; excluding 2026-11-28 gives n=362 +4.50c p=0.0067; excluding top team VGK (12.5% of rows) gives n=349 +5.12c p=0.0020; props-only n=370 +4.39c p=0.0074; game-only n=29 +5.62c p=0.573; adjusted OLS (price, win10, gd gap, prop, venue, rest) close_high = **+5.25c (p=0.0185, n=918, 134 clusters)**. Complementary cell `pre_close10_bin=low` n=284, 82.04%, **-5.55c** (p=0.044). **BUT** the independent Kalshi 85–95c universe does **not** corroborate: `team_pre_close10_bin=high` n=633 +0.50c (p=0.744); `game_pre_close10_bin=high` n=983 +0.90c (p=0.392). Holdout n=17, 94.12% vs 89.47% (+4.65c, 12 games, same sign); `pre_close10_bin=high AND home_away=away` holdout n=8 -1.75c. **NOT CONFIRMED** (discovery BH on `p_cons` not passed); forward-test only.

- **Other new discovery signals (all NOT CONFIRMED / forward-test):** away travel `tz_travel=none<=0 & market=prop_pts` n=224 +6.55c p=0.00156 (LOO +5.94c..+7.48c, ex top date +6.70c p=0.0032; holdout n=0); `subj_win_st_bin=mid & three4_game=yes` n=129 +8.26c p=0.00179 (holdout n=6 all hit; 40% of rows on 11-28, ex top date p=0.16); `both_short=yes & three4_own=yes` n=154 +7.29c p=0.00263 (63% on 11-28; ex top date p=0.060); `subj_gf10_bin=high & prop_pts` n=273 +5.78c p=0.00267 (LOO +4.75c..+6.89c; ex top date +5.07c p=0.026); `game_blowout10_bin=low & away` n=66 +10.59c p=0.00384 (2/2 folds, 19 games). Kalshi new top `team_win_st_bin=mid & stat=Spread` n=128 +7.50c p_cons=0.0064 (3/3 folds, 113 games, 43 dates, max date share 5.5%, LOO +7.26c..+9.05c, ex top date +7.27c p=0.0118) — but mapped holdout n=10 90.0% +0.70c, and in Kalshi NHL Points mid is -0.57c (n=472) → NOT CONFIRMED.

- **Red-team of refill2 strength candidate `subj_win10_bin=hi`:** rolling-10 hi n=193 +6.39c p_cons=0.0040 survives leave-one-team-out (+5.63c..+7.12c), ex-top-team CAR (+5.63c p=0.043), team fixed-effects OLS (hi +11.12c p=0.013, n=918, 134 clusters), and props-only n=183 +7.59c p=0.0006 (game-only n=10 -15.5c). **But the expanding-window replacement is weak:** `pre_win_st` hi n=209 only +1.78c (p=0.534), mid n=465 +1.77c (p=0.279), `gd_st` fav n=220 +1.84c (p=0.479); continuous win10 + hi are collinear (hi p=0.65 when win10 continuous is included); role-probe within-player FE hi +4.04c p=0.744 (n=31, 13 players); historical `subj_win_st_bin=hi` not positive; holdout from refill2 n=11 +1.45c. Still **NOT CONFIRMED**.

- **Rest / three4 / b2b red-team (within-team and within-player FE):** in 2026 real legs, `three4_own` survives team fixed effects (+6.71c p=0.0104, n=918, 134 clusters; adjusted OLS +6.32c p=0.0168), `b2b` +4.16c p=0.112, `four6_own` +3.64c p=0.213, `rest_sum<=4` +0.88c p=0.699. In the role probe with player fixed effects (only players having both states): `three4_own` +2.93c p=0.563 (n=125, 40 players), `b2b` +3.98c p=0.471 (n=130, 39 players), `toi_diff=steady` -2.28c p=0.623, `line_vs_l10=0.5-1.0` +7.41c p=0.111 (n=144, 46 players), `strength_hi` +4.04c p=0.744. Rest signals still rest on date-concentrated between-team variation (2026-11-28) and remain **NOT CONFIRMED**.

- **Blowout pregame proxies still do NOT validate:** prior-10 blowout rate (`pre_blowout10_bin`) actual share margin≥3 is **high 29.9% vs low 36.3% vs mid 47.6%** (non-monotonic); `game_blowout10` high 33.2% / low 37.3% / mid 37.2%; `gd_gap_strong` strong 45.2% / even 43.8% / mild 21.0%; `exp_total` high 45.2% / low 35.7% / mid 26.8%. None is a monotone blowout predictor. New `pre_blowout10_bin=high` leg edge is -2.43c (n=311, p=0.354) and `low` +3.97c (n=399, p=0.013, not fold-stable); holdout high -7.17c (n=12), low +10.50c (n=14). Historical real-vig `exp_total` is negative in all bins (-4.76c / -4.73c / -1.57c). The only robust blowout finding remains the prior pass's **post-game diagnostic** (legs on a team leading by ≥2 underperform); no pregame blowout filter is established from these inputs.

- **Role / minutes new dims:** `line_vs_l10=0.5-1.0` (prop threshold minus recent scoring mean) n=169 +3.76c p=0.146; with strength hi n=45 all hit +12.22c p=0.005 (role probe overlaps discovery, no holdout legs, n=13 games); `line_pos=0.5-1.0_C` n=58 98.28% +10.74c p=0.008; `toi_strength=steady_hi` n=92 +7.65c p=0.023 (subset of strength hi); signed TOI trend vs season mean is flat (`toi_diff=steady` +1.08c; falling/rising small). No fold-stable significant role edge beyond the strength subset.

- **Historical real-vig (427 rows, 413 from 2023-24):** baseline -3.79c. NEW top cells are avoidance/negative: `team_ga10_bin=mid & pp_share_bin=0.50+` n=44, 61.36% vs 85.30% (-23.93c, p_cons=0.0021, LOO -27.75c..-21.95c p_max 0.0053); `toi_trend=steady & three4_own=yes` n=47 -15.99c; `backup_g=no & close_ml<.45` n=52 -19.50c; `backup_g=yes` n=145 -1.04c (no backup-goalie edge); `toi_trend=falling` n=127 -1.57c. `three4_own=yes` n=71 -14.66c p=0.0091, LOO -16.41c..-12.00c, top player share 4.2%, but 60/71 rows are 2023-24 (2024-25 n=10 -6.05c; 2025-26 n=1) → single-season, opposite sign to 2026; not multi-season replicated.

- **Bottom line for the NHL 80–95% ladder:** no NHL minutes/role, rest, back-to-back, three-in-four or blowout filter is **CONFIRMED**. The band itself is fairly priced (+1.26c discovery, +0.17c holdout). New forward-test watch-list only: prior-10 close-game rate high (real 2026 +4.48c discovery, same-sign +4.65c on 17 holdout legs, but +0.5c in the independent Kalshi universe), away prop legs without eastward travel, expanding-strength-mid × 3-in-4 game, `line_vs_l10 0.5–1.0` props, and Kalshi `win_st_mid × Spread`. Do not deploy any as proven edges.

## Candidate filters (21 frozen candidates, scored once on holdout)

Verdict rule (pre-declared): **INCONCLUSIVE** if holdout n<10 or games<3 (or not holdout-scorable: role probe, historical-only, unmapped); **CONFIRMED** requires discovery BH q=0.10 on `p_cons` + discovery `fold_stable` + holdout same sign + |holdout edge|>=0.5c; otherwise **NOT CONFIRMED**. Since 0/3,957 discovery variants passed BH on `p_cons`, CONFIRMED was structurally impossible.

| Sport | Family | Rule | Discovery n / hit / price / edge | Fold stability | Holdout n / hit / price / edge | Verdict |
|---|---|---|---|---|---|---|
| NHL | real_r2new | `pre_close10_bin=high` | 399 / 92.73% / 88.25% / +4.48c (p_cons=0.00395) | 3/3 stable | 17 / 94.12% / 89.47% / +4.65c (g=12) | NOT CONFIRMED |
| NHL | real_r2new | `tz_travel=none<=0 AND market=prop_pts` | 224 / 94.20% / 87.64% / +6.55c (p_cons=0.001564) | 3/3 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | real_r2new | `subj_win_st_bin=mid AND three4_game=yes` | 129 / 96.12% / 87.86% / +8.26c (p_cons=0.001787) | 2/2 stable | 6 / 100.00% / 90.17% / +9.83c (g=6) | INCONCLUSIVE |
| NHL | real_r2new | `both_short=yes AND three4_own=yes` | 154 / 95.45% / 88.17% / +7.29c (p_cons=0.00263) | 3/3 stable | 3 / 100.00% / 90.00% / +10.00c (g=3) | INCONCLUSIVE |
| NHL | real_r2new | `subj_gf10_bin=high AND market=prop_pts` | 273 / 93.04% / 87.26% / +5.78c (p_cons=0.002668) | 3/3 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | real_r2new | `game_blowout10_bin=low AND home_away=away` | 66 / 98.48% / 87.89% / +10.59c (p_cons=0.00384) | 2/2 stable | 2 / 100.00% / 91.00% / +9.00c (g=2) | INCONCLUSIVE |
| NHL | real_r2new | `pre_close10_bin=high AND home_away=away` | 195 / 94.87% / 88.53% / +6.34c (p_cons=0.003306) | 3/3 stable | 8 / 87.50% / 89.25% / -1.75c (g=5) | INCONCLUSIVE |
| NHL | real_r2new | `tz_travel=none<=0 AND b2b=no_b2b AND market=prop_pts` | 165 / 95.15% / 88.03% / +7.12c (p_cons=0.002584) | 3/3 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | role_r2new | `line_vs_l10=0.5-1.0 AND strength_bin=hi` | 45 / 100.00% / 87.78% / +12.22c (p_cons=0.005038) | 3/3 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | role_r2new | `line_pos=0.5-1.0_C` | 58 / 98.28% / 87.53% / +10.74c (p_cons=0.008283) | 3/3 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | role_r2new | `toi_strength=steady_hi` | 92 / 95.65% / 88.00% / +7.65c (p_cons=0.023046) | 3/3 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | role_r2new | `l5_18=ge18 AND strength_bin=lo` | 47 / 74.47% / 89.11% / -14.64c (p_cons=0.016376) | 3/3 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | hist_realvig_r2new | `team_ga10_bin=mid AND pp_share_bin=0.50+` | 44 / 61.36% / 85.30% / -23.93c (p_cons=0.002084) | 3/3 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | hist_realvig_r2new | `toi_trend_bin=steady AND three4_own=yes` | 47 / 72.34% / 88.33% / -15.99c (p_cons=0.005183) | 2/2 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | hist_realvig_r2new | `team_ga10_bin=mid AND rate_prior_bin=2+` | 95 / 75.79% / 87.80% / -12.01c (p_cons=0.008521) | 2/2 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | hist_realvig_r2new | `backup_g=no AND close_ml_bin=<.45` | 52 / 69.23% / 88.73% / -19.50c (p_cons=0.012414) | 3/3 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | kalshi_r2new | `team_win_st_bin=mid AND stat=Spread` [mapped] | 128 / 95.31% / 87.81% / +7.50c (p_cons=0.00644) | 3/3 stable | 10 / 90.00% / 89.30% / +0.70c (g=7) | NOT CONFIRMED |
| NHL | kalshi_r2new | `team_gd_st_gap_bin=dog AND band=85-88` [mapped] | 154 / 92.86% / 85.90% / +6.95c (p_cons=0.010509) | 3/3 stable | 2 / 100.00% / 86.00% / +14.00c (g=2) | INCONCLUSIVE |
| NHL | kalshi_r2new | `game_rest_sum_bin=low<=4 AND stat=Spread` [mapped] | 188 / 94.15% / 88.49% / +5.65c (p_cons=0.011685) | 3/3 stable | 14 / 85.71% / 89.50% / -3.79c (g=9) | NOT CONFIRMED |
| NHL | kalshi_r2new | `stat=Spread AND team_tz_travel=home AND band=85-88` [mapped] | 69 / 95.65% / 85.78% / +9.87c (p_cons=0.014778) | 3/3 stable | 0 / — / — / — (g=0) | INCONCLUSIVE |
| NHL | kalshi_r2new | `stat=Total AND game_exp_total_bin=high AND band=88-91` [mapped] | 140 / 95.00% / 89.14% / +5.86c (p_cons=0.020793) | 3/3 stable | 1 / 100.00% / 90.00% / +10.00c (g=1) | INCONCLUSIVE |

- Candidate verdict counts: `INCONCLUSIVE = 18`, `NOT CONFIRMED = 3`, `CONFIRMED = 0`. By family: real 7 INCONCLUSIVE / 1 NOT CONFIRMED; role 4 INCONCLUSIVE; hist 4 INCONCLUSIVE; Kalshi 3 INCONCLUSIVE / 2 NOT CONFIRMED. The 3 NOT CONFIRMED candidates all had discovery BH on `p_cons` not passed (pre_close10 high holdout was same-sign positive but BH not passed; Kalshi win_st_mid×Spread holdout +0.70c; Kalshi rest_sum×Spread holdout -3.79c).

## Key new reference dims: holdout outcomes (scored once)

| Sport | Family | Rule | Discovery n / hit / price / edge | Holdout n / hit / price / edge (g) | Verdict |
|---|---|---|---|---|---|
| NHL | real_r2new | `pre_close10_bin=low` | 284 / 82.04% / 87.59% / -5.55c | 7 / 71.43% / 90.86% (-19.43c, g=4) | INCONCLUSIVE |
| NHL | real_r2new | `subj_win_st_bin=hi` | 209 / 89.00% / 87.22% / +1.78c | 7 / 100.00% / 90.43% (+9.57c, g=5) | INCONCLUSIVE |
| NHL | real_r2new | `subj_win_st_bin=lo` | 244 / 87.70% / 87.88% / -0.18c | 6 / 66.67% / 90.83% (-24.17c, g=4) | INCONCLUSIVE |
| NHL | real_r2new | `pre_blowout10_bin=high` | 311 / 85.21% / 87.64% / -2.43c | 12 / 83.33% / 90.50% (-7.17c, g=8) | NOT CONFIRMED |
| NHL | real_r2new | `pre_blowout10_bin=low` | 399 / 91.98% / 88.01% / +3.97c | 14 / 100.00% / 89.50% (+10.50c, g=9) | NOT CONFIRMED |
| NHL | real_r2new | `tz_travel=east2+` | 59 / 91.53% / 86.46% / +5.07c | 8 / 87.50% / 89.62% (-2.12c, g=4) | INCONCLUSIVE |
| NHL | real_r2new | `tz_travel=east1` | 58 / 82.76% / 87.52% / -4.76c | 2 / 100.00% / 89.50% (+10.50c, g=2) | INCONCLUSIVE |
| NHL | real_r2new | `start_slot=afternoon<17` | 68 / 91.18% / 86.84% / +4.34c | 2 / 100.00% / 89.50% (+10.50c, g=2) | INCONCLUSIVE |
| NHL | real_r2new | `exp_total_bin=high` | 387 / 90.18% / 87.31% / +2.87c | 16 / 81.25% / 91.13% (-9.88c, g=7) | NOT CONFIRMED |
| NHL | real_r2new | `exp_total_bin=low` | 249 / 86.35% / 88.20% / -1.86c | 9 / 100.00% / 90.44% (+9.56c, g=4) | INCONCLUSIVE |
| NHL | real_r2new | `rest_sum=low<=4` | 646 / 89.16% / 87.72% / +1.45c | 40 / 90.00% / 90.30% (-0.30c, g=15) | NOT CONFIRMED |
| NHL | real_r2new | `both_short=yes` | 553 / 88.79% / 87.58% / +1.21c | 34 / 91.18% / 90.35% (+0.82c, g=13) | NOT CONFIRMED |
| NHL | real_r2new | `max_rest=ge4` | 133 / 92.48% / 87.78% / +4.70c | 1 / 100.00% / 91.00% (+9.00c, g=1) | INCONCLUSIVE |
| NHL | real_r2new | `home_b2b=yes` | 85 / 90.59% / 88.01% / +2.58c | 1 / 100.00% / 92.00% (+8.00c, g=1) | INCONCLUSIVE |
| NHL | real_r2new | `roadtrip3=lt3` | 791 / 89.13% / 87.75% / +1.37c | 31 / 90.32% / 89.87% (+0.45c, g=15) | NOT CONFIRMED |
| NHL | real_r2new | `game_tz_shift=east2+` | 115 / 93.04% / 86.63% / +6.42c | 11 / 90.91% / 90.09% (+0.82c, g=4) | NOT CONFIRMED |
| NHL | real_r2new | `gd_gap_strong=strong` | 449 / 91.31% / 88.06% / +3.25c | 24 / 87.50% / 90.37% (-2.88c, g=10) | NOT CONFIRMED |
| NHL | real_r2new | `game_abs_st_gap=high` | 194 / 90.72% / 88.34% / +2.39c | 8 / 87.50% / 89.25% (-1.75c, g=2) | INCONCLUSIVE |
| NHL | role_r2new | `line_vs_l10=0.5-1.0` | 169 / 92.31% / 88.55% / +3.76c | 0 / — / — | INCONCLUSIVE |
| NHL | role_r2new | `win_st_bin=hi` | 116 / 93.10% / 87.97% / +5.13c | 0 / — / — | INCONCLUSIVE |
| NHL | hist_realvig_r2new | `backup_g=yes` | 145 / 86.90% / 87.94% / -1.04c | 0 / — / — | INCONCLUSIVE |
| NHL | hist_realvig_r2new | `toi_trend_bin=falling<-0.75` | 127 / 85.83% / 87.39% / -1.57c | 0 / — / — | INCONCLUSIVE |
| NHL | kalshi_r2new | `team_win_st_bin=mid` | 600 / 90.67% / 89.51% / +1.15c | 0 / — / — | INCONCLUSIVE |
| NHL | kalshi_r2new | `team_pre_close10_bin=high` | 633 / 90.21% / 89.70% / +0.50c | 0 / — / — | INCONCLUSIVE |

## Red-team summary (discovery only; holdout not used for tuning)

| Check | Result |
|---|---|
| `pre_close10_bin=high` LOO-date / ex top date / ex 11-28 / ex VGK | +3.90..+4.77c (p_max 0.0197) / +4.36c p=0.0195 / +4.50c p=0.0067 / +5.12c p=0.0020 |
| `pre_close10_bin=high` adjusted OLS (918 legs, 134 clusters) | coef +5.25c, p=0.0185 |
| `pre_close10_bin=high` Kalshi independent universe | +0.50c n=633 p=0.744 (NOT corroborated) |
| `tz_travel=none<=0 & prop_pts` LOO-date / ex top date | +5.94..+7.48c (p_max 0.0075) / +6.70c p=0.0032; Kalshi `team_tz_travel=east2+` +4.79c n=154 p=0.0438 (direction only) |
| `subj_win_st_bin=mid & three4_game=yes` | 40.3% of rows on 11-28; ex top date n=77 +5.70c p=0.161; LOO p_max 0.161 |
| `both_short=yes & three4_own=yes` | 63.0% of rows on 11-28; ex top date n=57 +8.09c p=0.060 |
| `subj_gf10_bin=high & prop_pts` | LOO +4.75..+6.89c (p_max 0.0321); ex top date 11-28 +5.07c p=0.026 |
| refill2 `subj_win10_bin=hi` | LOO-team +5.63..+7.12c; team-fe OLS +11.12c p=0.013; props +7.59c p=0.0006; expanding win_st hi +1.78c p=0.534; role within-player FE +4.04c p=0.744 |
| Rest within-team FE (real) | three4_own +6.71c p=0.0104; b2b +4.16c p=0.112; four6 +3.64c p=0.213; rest_sum +0.88c p=0.699 |
| Rest within-player FE (role) | three4_own +2.93c p=0.563 (40 players); b2b +3.98c p=0.471 (39 players); line_vs_l10 0.5-1.0 +7.41c p=0.111 (46 players) |
| Blowout proxy actual margin≥3 share | pre_blowout10 high 29.9% / low 36.3% / mid 47.6%; gd_gap strong 45.2% / mild 21.0% / even 43.8%; exp_total high 45.2% / mid 26.8% / low 35.7% (non-monotonic) |
| Kalshi `team_win_st_bin=mid & Spread` | LOO +7.26..+9.05c p_max 0.0120; ex top date +7.27c p=0.0118; 43 dates, max-date share 5.5%; NHL Points mid -0.57c n=472; mapped holdout n=10 +0.70c |
| Hist real-vig `three4_own=yes` | n=71 -14.66c p_cons=0.0091; LOO -16.41..-12.00c; 60/71 rows 2023-24; top player share 4.2% |

## Data, method and reproducibility

- **Sport filter:** `sport == "nhl"` only; never pooled with other sports. Real ticket, role probe, historical real-vig and Kalshi universes are reported separately. Historical real-vig = `price_source=book_contract` and `fair < ask` (427 rows: 2023-24 413, 2024-25 12, 2025-26 2) — no synthetic zero-vig fair==ask rows were used. Holdout (`is_holdout==1`, placed 2026-12-28/29) was scored once after `frozen_rules_r2.json` was written; no holdout row was used to choose, tune or drop a rule.

- **NEW schedule features (strict pregame, shift(1) inside team):** prior-10 close-game rate and blowout rate (share of prior 10 games with |margin|<=1 or >=3), expanding-window win% and goal differential, team game number of season, combined rest_sum / max_rest / both_short, home-b2b, long rest, roadtrip>=3, static team timezone map and away eastward travel shift, expected game total (sum of prior-10 GF+GA for both teams), opponent prior-10 GF/GA, ET start slot (afternoon <17 / 17–18 / 19–20 / 21+), game month. Validation: schedule rest matches supplied `rest_days` and `b2b` at 100% (918/918 discovery subject rows); 918/918 have pregame strength.

- **Work dir:** `research/freebuff_runs/gb200_015_r2_nhl_minutes_rest_work/` — scripts `common_r2.py`, `sched_r2.py`, `scan_family1_real_r2.py`, `scan_family2_role_r2.py`, `scan_family3_fs_r2.py`, `scan_family4_kalshi_r2.py`, `redteam_r2.py`, `freeze_rules_r2.py`, `holdout_eval_r2.py`, `combine_ledgers_r2.py`; compact outputs `ledger_family*_r2.csv`, `combined_ledger_r2.csv`, `combined_summary_r2.json`, `summary_family*_r2.json`, `redteam_r2.json`, `frozen_rules_r2.json`, `holdout_eval_r2.json`, run logs `.out/.err`. No raw prediction CSV/parquet dumps were created, so no dump deletion was needed; shared input parquets and other studies' files were not touched.

- No database files were opened; no credential files read; no git commit/push; no bets or trading APIs called; no recorders/live services touched.
