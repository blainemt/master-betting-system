# 01_NFL-03: Anytime TD (ATTD) full-season walk-forward — red-zone / inside-10 / inside-5 usage, Goal-Line Vulture Index, implied team total

Research only. Zero live wiring. Live DBs read-only (`file:...?mode=ro`). No bets, orders, external sends. Local `nice -n 15` run.

Generated: 2026-12-25T03:15:20.886052+00:00

**Verdict: NO EDGE**

- YES HIDDEN LOCK: FAIL
- NO ceiling: AVOID ATD NO stands
- Kalshi F3 real-ask coverage: 1 capture date (Dec 17 2026), 16 events over 4 slate dates (Dec 17-21), 297 player 1+ markets, 284 resolvable (spread<=0.05), n_band=53

## 1. Data, label rule and leakage guard

- Label: anytime TD = `rushing_tds + receiving_tds >= 1` (return and special-teams TDs excluded; matches `KXNFLTD` `rules_primary`: "scores at least 1+ touchdowns", fake-punt/FG special teams TD excluded).
- PBP: 2023-2025 nflverse `play_by_play_{2023,2024,2025}.csv.gz` (REG) from `research/nfl_specialist/ns9_cos028/raw/`; 2026 `/workspace/nfl_td_1217/pbp2026.csv` (REG weeks 1-14).
- Weekly stats: `data/raw/nfl_week_2023..2026.csv` (REG; 2026 through week 15). Games/spreads/totals: `data/raw/nfl_games.csv`. Snap counts: `data/raw/nfl_v2/snap_counts_2023..2026.csv`.
- All features strictly `week < target_week` (or prior season, weight `0.5^season_gap`). Same-game usage/snap/target shares are never used; pregame spread/total/implied total are the only current-game inputs. No 01_NFL-01 clean table existed at run time, so features were built directly from PBP + snap counts + games.
- Features (37): car_pg, tgt_pg, touch_pg, td_pg, snap_pct, rz_car_pg, rz_tgt_pg, i10_touch_pg, i5_car_pg, rz_carry_share, rz_tgt_share, rz_touch_share, i10_touch_share, gl_carry_share, td_share_prior, n_prior_games_log, is_qb, is_rb, is_wr, is_te, team_implied_total, team_spread, total_line, home_flag, abs_spread, off_td_pg, off_rz_td_rate, qb_i5_rush_share, qb_i5_rush_td_share, rb2_i5_share, def_td_allowed_pg, def_rush_td_allowed_pg, def_rec_td_allowed_pg, def_rz_td_allowed_rate, is_qb_x_qb_i5_rush_share, is_qb_x_qb_i5_td_share, is_rb_x_rb2_i5_share. Goal-Line Vulture Index cols: qb_i5_rush_share, qb_i5_rush_td_share, rb2_i5_share, is_qb_x_qb_i5_rush_share, is_qb_x_qb_i5_td_share, is_rb_x_rb2_i5_share, gl_carry_share, i5_car_pg.

## 2. Model

- Stage 1 (team TDs): Poisson GLM on train team-games only: `team_tds ~ implied_team_total + team_spread + total_line + home + abs_spread + prior team TD/g + prior team RZ TD rate + opponent prior RZ TD allowed rate + opponent prior rush/pass TD allowed + prior games`.
- Stage 2 (player share): Poisson GLM with `log(lambda_team)` offset on lagged player usage + red-zone/inside-10/inside-5 carry & target shares + goal-line vulture features + position + opponent defensive priors; `P(>=1)=1-exp(-lambda_p)`, Platt-calibrated on train rows only.

## 3. Walk-forward results (B=2000 game-clustered CIs)

| Fold | n | n_games | Hit rate | Base rate | Brier model | Brier market | Brier base | ΔBrier vs base [95% CI] | LogLoss model | LogLoss market | ECE model |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 test 2024 | 5785 | 272 | 0.1901 | 0.1840 | 0.1371 | n/a | 0.1540 | 0.0169 [0.0138, 0.0199] | 0.4332 | n/a | 0.0133 |
| F2 test 2025 | 5977 | 272 | 0.1834 | 0.1872 | 0.1362 | n/a | 0.1498 | 0.0135 [0.0106, 0.0164] | 0.4327 | n/a | 0.0129 |
| F3 Kalshi 2026 wk15 | 284 | 16 | 0.2465 | 0.1853 | 0.1736 | 0.1694 | 0.1895 | 0.0159 [0.0023, 0.0294] | 0.5294 | 0.5162 | 0.0549 |

- F1/F2 have no historical real ATTD market prices (Underdog quotes start 2026-10-21; `odds_hist.db` has no touchdown market), so ROI is not measurable on F1/F2; they score calibration vs base rate.
- F3 market comparison uses `p_mid=(yes_bid+yes_ask)/2`; vs ask: Brier model 0.1736 vs ask 0.1689; log-loss model 0.5294 vs ask 0.5146. ΔBrier vs market -0.0041 [-0.0106, 0.0024] (p_le0=0.8831); ΔLogLoss vs market -0.0132 [-0.0312, 0.0058] (p_le0=0.9090). ECE 0.0549 CI [0.0366, 0.0948] (bootstrap P(ECE>0.03)=0.9925).

## 4. F3 Kalshi real asks (Dec-17 capture, 2026 week 15)

- Coverage: `kalshi_td{,2,3,4}.json` are 4 snapshots on the same capture date (2026-12-17 09:44-09:59 UTC); latest `kalshi_td4.json` used. Price changes vs td4: {'kalshi_td.json': 77, 'kalshi_td2.json': 70, 'kalshi_td3.json': 52}. 16 events (all 16 week-15 games), 4 slate dates (Dec 17-21).
- 1+ markets: 329 total; 297 player markets + 32 D/ST markets excluded (team defense, not player ATTD).
- Outcomes: 269 matched to week-15 weekly stats rows (1 non-skill-position market excluded from skill features), 17 snap-count-only (played, 0 stats -> y=0), 11 DNP/unresolvable excluded (void). Spread>0.05 excluded: 1. Resolvable spread<=0.05: 284. Mapped to skill feature table: 285.
- **Recorder note**: `KXNFLTD` is NOT captured by `data/snapshots.db` or `quote_time_log`; `forward_tracker/results.jsonl` has 0 `KXNFLTD` rows. Real Kalshi ATTD asks exist only in the Dec-17 `/workspace/nfl_td_1217` captures. Flag the missing `KXNFLTD` recorder capture to Grok Bot.

### YES hidden lock — pre-registered subset: all player 1+ with 0.35 <= yes_ask <= 0.65 and spread <= 0.05

- n=53, games=16, hit rate 0.4717, mean yes_ask 0.4615, mean ceil fee 0.0200, mean(ask+fee) 0.4815.
- Hit rate − mean(ask+fee) = -0.0098, 95% CI [-0.1182, 0.0812], p_le0=0.5837. Post-fee ROI (taker, flat $1) = -0.0138, cluster CI [-0.2209, 0.1819], p_le0=0.5352.
- All resolvable YES (taker, flat $1, exact ceil fee): hit 0.2465, mean(ask+fee) 0.2407, ROI post-fee 0.0961, cluster CI [-0.1360, 0.3365], p_le0 0.2104.
- Model-selected band subset (p_model >= yes_ask+fee, secondary): {"n": 9}.
- F1/F2 band consistency proxy (model probability in 0.35-0.65; no real asks exist): F1 {"n": 643, "hit_rate": 0.4463452566096423, "mean_p_model": 0.454290236543919, "edge": -0.007944979934276692, "edge_ci95": [-0.04358002575901186, 0.029030135443557488], "p_edge_le0": 0.665167416291854, "n_games": 255}; F2 {"n": 669, "hit_rate": 0.37369207772795215, "mean_p_model": 0.45133957472645436, "edge": -0.07764749699850228, "edge_ci95": [-0.11470926336972455, -0.041809743354450625], "p_edge_le0": 1.0, "n_games": 258}.

### NO ceiling (real NO asks, taker, exact ceil fee)

- NO ask >= 0.80 subset: n=179, no hit rate 0.8268, mean no_ask 0.8975, mean(no_ask+fee) 0.9085, ROI post-fee -0.0916, cluster CI [-0.1574, -0.0396], p_le0 1.0000. Edge CI [-0.1369, -0.0328].
- Prior context: naive ATD NO at ask>=0.80 lost -5.33% (Wk12-15, n=9) and -5.39% full-2026 (n=26) (`N-D`, CoS-065). Here: AVOID ATD NO stands.

## 5. Underdog 2026 real-book supplementary walk-forward (weeks 8-15)

- Rows: 1853 (real two-sided Underdog quotes, vig included; no Kalshi ceil fee). Matched stats=1715, snap-only=214, excluded unmatched/DNP=122.
- Hit rate 0.1684 vs mean over-implied 0.2163. Brier model 0.1205 vs over-implied 0.1196 (Δ -0.0009, CI [-0.0037, 0.0019], p_le0 0.7256); log-loss model 0.3929 vs market 0.3905; ECE model 0.0211.
- Over ROI (post-vig, $1 flat): -0.3100 CI [-0.3976, -0.2275] p_le0 1.0000; band 0.35-0.65 implied: {"n": 279, "hit_rate": 0.4444444444444444, "mean_over_implied": 0.47304054797343975, "edge_hit_minus_implied": -0.028596103528995262, "edge_ci95": [-0.08601661084240203, 0.028590472968033676], "p_edge_le0": 0.8260869565217391, "over_roi": -0.054363213848474076, "over_roi_ci95": [-0.18238429938858816, 0.07318673328804691], "p_roi_le0": 0.783608195902049, "n_games": 80}.
- Under NO ceiling (under implied>=0.80, paired quotes only): {"n": 34, "hit_rate_no": 0.7941176470588235, "mean_under_implied": 0.8310192724813715, "under_roi": -0.046322870171154905, "under_roi_ci95": [-0.22562546253545726, 0.10442851172851536], "p_roi_le0": 0.712143928035982, "n_games": 26}.

## 6. Pre-registered cells (<=12) with BH/Holm

| Cell | Fold | n | Estimate | 95% CI | p (one-sided) | BH q | Holm p |
|---|---|---|---|---|---|---|---|
| C01_F1_brier_vs_base | F1 | 5785 | 0.0169 | [0.0138, 0.0199] | 0.00050 | 0.00300 | 0.00600 |
| C02_F2_brier_vs_base | F2 | 5977 | 0.0135 | [0.0106, 0.0164] | 0.00050 | 0.00300 | 0.00600 |
| C03_F3_brier_vs_market | F3 | 284 | -0.0041 | [-0.0106, 0.0024] | 0.88306 | 1.00000 | 1.00000 |
| C04_F3_logloss_vs_market | F3 | 284 | -0.0132 | [-0.0312, 0.0058] | 0.90905 | 1.00000 | 1.00000 |
| C05_F3_ece_le_0.03 | F3 | 284 | 0.0549 | [0.0366, 0.0948] | 0.99250 | 1.00000 | 1.00000 |
| C06_F3_yes_band_edge | F3 | 53 | -0.0098 | [-0.1182, 0.0812] | 0.58371 | 1.00000 | 1.00000 |
| C07_F3_no_ceiling_roi | F3 | 179 | -0.0916 | [-0.1574, -0.0396] | 1.00000 | 1.00000 | 1.00000 |
| C08_UD_brier_vs_market | UD2026 | 1853 | -0.0009 | [-0.0037, 0.0019] | 0.72564 | 1.00000 | 1.00000 |
| C09_UD_yes_band_edge | UD2026 | 279 | -0.0286 | [-0.0860, 0.0286] | 0.82609 | 1.00000 | 1.00000 |
| C10_UD_no_ceiling_roi | UD2026 | 34 | -0.0463 | [-0.2256, 0.1044] | 0.71214 | 1.00000 | 1.00000 |
| C11_vulture_ablation | F1+F2 | 11762 | 0.0001 | [-0.0003, 0.0005] | 0.32234 | 0.96702 | 1.00000 |
| C12_F3_brier_vs_base | F3 | 284 | 0.0159 | [0.0023, 0.0294] | 0.01199 | 0.04798 | 0.11994 |

## 7. Goal-Line Vulture ablation (F1+F2 pooled)

- Brier with vulture features 0.1367 vs without 0.1368; Δ(full − no-vulture) = 0.0001, CI [-0.0003, 0.0005], p_le0 0.3223.

## 8. Pass/fail gate

- `YES HIDDEN LOCK`: FAIL. Requirements: F3 n>=50=True, F3 edge>0=False, F3 CI lo>0=False, BH q<=0.05=False, F1 sign>0=False, F2 sign>0=False.
- `NO CEILING`: AVOID ATD NO stands (NO subset post-fee ROI CI > 0 required; otherwise `AVOID ATD NO` stands).

## 9. Why it missed

- Red-zone / inside-5 / vulture features do not add enough beyond the real market price; the F3 Kalshi band hit rate does not clear mean(ask+fee) with a positive cluster CI.
- F3 is a single Dec-17 capture of one week (16 games), so game-clustered CIs are wide and maker/multi-date recorder coverage for KXNFLTD does not exist.
- F1/F2 have no historical real ATTD book prices, so ROI cannot be measured on those folds; calibration vs base rate does not require market edge.
- Naive lagged usage overweights role volatility: backups/committee RBs and goal-line vultures change week to week.

## 10. Next hypothesis

- Add pregame injury/designation signals (rb1_out, practice participation) and team-level pass/run TD mix inside-10 to separate vulture vs lead roles; require multi-week KXNFLTD recorder capture (flag to Grok Bot) before re-testing the YES hidden lock with n>=50 over 15+ dates.
- Test hierarchical Bayesian shrinkage of player shares toward position/team prior with explicit DNP probability (inactive players excluded before pricing), and re-run maker fill-conditional sim only if KXNFLTD enters shadow_quotes.

## 11. Artifacts

- Script: `research/freebuff_runs/nfl-03_attd_walkforward_redzone_goal_line_vulture.py`
- Metrics: `research/freebuff_runs/nfl-03_attd_walkforward_redzone_goal_line_vulture.json`
- Report: `research/freebuff_runs/nfl-03_attd_walkforward_redzone_goal_line_vulture.md`
- OOS predictions parquet removed per DISK HYGIENE (NOT a certified EDGE winner).
