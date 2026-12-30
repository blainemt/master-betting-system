# FBQ-FS-20261229-1735-0124 — NFL late-season rest and locked-seed starters: player prop hit rates, market line adjustment, near-miss lines, and inverse side

**Verdict: NO EDGE / NOT DEPLOYABLE** (EDGE=false, deployable=false; high confidence for NO EDGE).
**Date:** 2026-12-29 (queued PT 17:35). **Holdout max for fitting:** 2026-12-26. **Focus sport:** NFL.
Research only: no bets/orders, no trading APIs, no SQLite opened (master.db, pm.db, snapshots.db and WAL/SHM untouched), no live model edits, no git commit/push. This run is an independent rebuild and extension of the NFL locked-seed starter-rest question with a new study ID; it does not overwrite earlier studies (2026-12-28 0028, 2026-12-29 1353-0076).

**Strongest counterargument first:** the mechanism is real and large. In weeks 17–18, `seed_locked` starters lose **35.9 pp** of snap share and **31.0 pp** of played rate versus alive starters (game-cluster p<0.001; baseline W10–16 starter snap share 0.689), with large drops in receptions (−1.24), targets (−1.88), receiving yards (−16.7), rushing yards (−10.8), carries (−2.14), passing yards (−21.5) and anytime TD (−0.091). The official injury-report `Out` flag is an exact absence marker (Out starters play 0 snaps) and confirms these players are removed from the game-day roster. But the testable prop cells do not survive multiple testing or the price-matched placebo, and the core `seed_locked` class has only **4 prop legs** in 2023–2025 real-vig consensus main lines (6 side-rows in the 35–70c band). Official `Out` players have **0 prop legs**: books pull the lines before listing. Walk-forward models do not beat the market price. The broader `clinched_not_locked` / `eliminated` / `alive` cells are null after BH, and auxiliary real-vig alt-line cells are also non-significant (nothing_to_play starter-under n=936, ROI −7.6%, CI [−19.4%, +4.5%]; backup-over n=451, ROI −17.6%, CI [−29.6%, −5.3%], wrong direction).

## 1. Data, coverage, and fixed splits

- **Schedules / lock states (2012–2026):** REG games from nflverse schedules (`games.parquet`); pre-kickoff clinch / seed-lock / eliminated state built by scenario enumeration over remaining games in weeks 17–18 (2012–2026). Lock states: nothing_to_play=322 team-weeks, seed_locked=29. Week 18 exists only from 2021; 2012–2020 had 17 weeks. Tiebreakers: win% + division% + conference% + point differential (approximate NFL rules, not full league tiebreakers).
- **Snap/stat panel (2013–2026, strictly-prior features):** **148,481** player-weeks; 11,815 W17–18 locked-state player-weeks with snap data. Weekly stats/snaps cover all seasons 2013–2026 (2019 included from the `stats_player` release). Roles come from strictly prior 5-week snap share (starter, backup, other).
- **Historical prop lines (2023–2025):** real-vig `consensus_main` main lines from `research/feature_mart/prop_lines/sport=americanfootball_nfl/part-0.parquet` (median of ≥4 books, vig 1%–15%), joined to outcomes by ET `slate_date_et` and `game_id`; **11,737 matched legs** (2023: 4,007; 2024: 3,865; 2025: 3,865; receptions 5,630; reception yards 4,278; rush yards 1,829). No `translated_main_fair` / synthetic-ask rows. Pushes excluded; half-point lines.
- **W17–18 locked-state prop legs:** 851 legs in 2023–2025 real-vig consensus main lines; `seed_locked` subset is tiny (4 legs: 2 starter, 1 backup, 1 other; all 4 fell in the 35–70c band on both sides, giving 8 side-rows). **Official `Out` prop legs: 0** — the market removes lines for ruled-out players; `out_or_rest` prop legs = 40 (all from practice-rest text).
- **Auxiliary alt-line panel (real-vig book asks):** `research/freebuff_runs/fbq834_work/nfl_panel.parquet` (book_2023_2025; ask > fair on 100% of rows; over/under decimal implied probs sum > 1; 30,667 rows, 2 markets: reception yards 20,769 and rush yards 9,898; main 9,927, high 11,057, low 9,683; W17–18 locked-state rows 2,381; seed_locked starter rows 5). Used only as an auxiliary near-miss / inverse power check and sensitivity; not mixed into main claims.
- **Kalshi / F3 coverage audit (derived files only, read-only):** `quote_time_log` has 621 snapshot files and **18 ET dates** 2026-12-03..2026-12-26 with **565,138** matched pregame leg rows (global 15+ dates / 23k+ legs gate = **True**). NFL series seen are only {'KXNFLGAME': 6764, 'KXNFLSPREAD': 86724, 'KXNFLTOTAL': 64258}; **Kalshi NFL prop rows in quote_time_log = 0**. `results.jsonl` has 35,508 lines, 35,017 settled, **32,063 finalized Dec-2026 rows over 23 settled dates**, and **0 settled KXNFL rows**. `snapshots.db` was not opened per the hard no-SQLite rule. NFL-prop F3 is therefore **INCONCLUSIVE**; historical pricing uses real-vig book consensus ask plus the exact Kalshi taker fee `ceil(7*p*(1-p))/100` as a conservative fee sensitivity (not a real Kalshi-ask claim).
- **Strict walk-forward splits:** season expanding window 2023 → 2024 and 2023–24 → 2025. Train/test game overlap = 0; all train kickoffs strictly before test kickoffs. Features are strictly prior (rolling stats use `shift(1)`; lock state uses only pre-week results; no future information). All joins use ET `slate_date_et` / `game_id`; no raw UTC slicing. Fitting data are dated ≤ 2026-12-26; 2026 week 17/18 context is descriptive only and uses the schedule snapshot on the run date.

## 2. Mechanism: snap share and stats collapse only for seed-locked starters

Weeks 17–18, 2013–2025 (season baseline: W10–16 starters mean snap share 0.689, played rate 0.906):

| Lock class | Starter n | Starter snap share | Starter played | Starter snap ≤50% | Backup n | Backup snap share | Other snap share |
|---|---:|---:|---:|---:|---:|---:|---:|
| seed_locked | 115 | **0.313** | 0.591 | 72.2% | 92 | 0.421 | 0.245 |
| clinched_not_locked | 714 | 0.625 | 0.868 | 29.4% | 563 | 0.377 | 0.120 |
| eliminated | 1,214 | 0.636 | 0.848 | 26.4% | 1,054 | 0.368 | 0.096 |
| alive | 818 | 0.672 | 0.901 | 23.7% | 678 | 0.389 | 0.091 |

- Starter `seed_locked` vs `alive`: snap share difference **-35.9 pp** (game-cluster 95% CI [-47.5%, -24.0%], p<0.001); vs W10–16 baseline **-37.6 pp** (CI [-49.1%, -25.6%]). Played rate difference -31.0 pp (CI [-45.2%, -17.5%]).
- **Backup volume does not rise:** backup snap share +3.2 pp (CI [-3.1%, +9.2%], p=0.333), and backup played rate falls -9.5 pp (p=0.021). The deep-depth "other" role absorbs the snaps: 0.091 → 0.245. This is why backup-over legs miss and why deep-depth other-over was a pre-registered extension (it also misses; see §3).
- Starter stat collapse (`seed_locked` vs `alive` means; game-cluster 95% CI): receptions 1.24 vs 2.49 (-1.24 [-1.70, -0.74]); targets 1.81 vs 3.69 (-1.88 [-2.54, -1.15]); receiving_yards 12.09 vs 28.79 (-16.70 [-21.59, -11.37]); rushing_yards 3.85 vs 14.62 (-10.76 [-13.63, -7.50]); carries 0.91 vs 3.06 (-2.14 [-2.70, -1.49]); passing_yards 16.68 vs 38.13 (-21.45 [-30.67, -11.29]); anytime_td 0.13 vs 0.22 (-0.09 [-0.15, -0.02]).
- **Official Out vs rest text:** `out_flag` (report_status Out, available 2013–2025) is an exact absence marker: Out starters play 0% snaps (seed_locked n=3, nothing_to_play other n=49, alive n=19 in 2021–2025). `rest_flag` (injury-report text containing "rest") is practice rest and does not identify the locked-seed rest shock (seed_locked starters with rest_flag=1 still average 0.102 snaps in 2021–2025 vs 0.248 without). `out_or_rest_flag` combines both: seed_locked starters flagged 1 have 0.102 snaps / 33.3% played (n=9) vs 0.248 / 54.9% (n=51); nothing_to_play_other flagged 1 have 0.283 / 36.9% (n=84) vs 0.650 / 88.9% (n=897). Timing (`date_modified` report hours before kickoff) is only available 2021–2024.
- Expanding-window walk-forward predicts the tiny per-season `seed_locked` mean poorly (mean absolute error 0.240), because each season has only 5–20 `seed_locked` starter rows.

## 3. Registered prop-leg looks (31 looks, BH family)

W17–18, 2023–2025 real-vig consensus main-line ask in 0.35–0.70 band. Hypothesis legs: starter-under and backup-over; extensions add deep-depth other-over, starter-under conditional on the market line at/above the strictly-prior 5-week average (`line_minus_prior >= 0`), and new official Out / rest-or-out / late-Out-news cells. Fee-adjusted ROI uses exact Kalshi taker fee schedule on the consensus ask (sensitivity, not a real Kalshi ask). Game-cluster bootstrap; n<30 flagged insufficient and given p_bh=1.0. Price-matched placebo permutes the lock/rest label within market × price-bin strata (1,000 permutations).

| Look | n | Games | Hit | B1 fair | Ask | Hit−fair (pp) | ROI post-fee | Game-cluster 95% CI | p (ROI≤0) | BH q |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| seed_locked_starter_under | 2 | 1 | 0.500 | 0.506 | 0.540 | -0.6 | -9.2% | [-9.2%, -9.2%] | 1.000 | 1.00 |
| seed_locked_backup_over | 1 | 1 | 1.000 | 0.500 | 0.535 | +50.0 | 79.8% | [+79.8%, +79.8%] | 1.000 | 1.00 |
| clinched_not_locked_starter_under | 120 | 19 | 0.583 | 0.504 | 0.537 | +7.9 | 4.3% | [-11.6%, +20.0%] | 0.303 | 1.00 |
| clinched_not_locked_backup_over | 66 | 15 | 0.561 | 0.491 | 0.524 | +7.0 | 2.6% | [-21.4%, +34.2%] | 0.398 | 1.00 |
| eliminated_starter_under | 219 | 36 | 0.530 | 0.503 | 0.536 | +2.7 | -4.8% | [-18.6%, +10.4%] | 0.733 | 1.00 |
| eliminated_backup_over | 97 | 32 | 0.412 | 0.494 | 0.527 | -8.2 | -24.7% | [-47.4%, -2.8%] | 0.986 | 1.00 |
| alive_starter_under | 171 | 24 | 0.544 | 0.508 | 0.543 | +3.5 | -2.1% | [-14.0%, +8.9%] | 0.651 | 1.00 |
| alive_backup_over | 105 | 24 | 0.514 | 0.493 | 0.526 | +2.2 | -5.7% | [-20.2%, +9.7%] | 0.773 | 1.00 |
| late_rest_starter_under | 13 | 9 | 0.385 | 0.498 | 0.531 | -11.3 | -31.9% | [-100.0%, +25.1%] | 1.000 | 1.00 |
| late_rest_backup_over | 7 | 4 | 0.286 | 0.508 | 0.542 | -22.2 | -53.1% | [-100.0%, +23.5%] | 1.000 | 1.00 |
| seed_locked_other_over | 1 | 1 | 1.000 | 0.497 | 0.533 | +50.3 | 80.5% | [+80.5%, +80.5%] | 1.000 | 1.00 |
| clinched_not_locked_other_over | 12 | 6 | 0.583 | 0.470 | 0.501 | +11.4 | 12.6% | [-27.7%, +54.2%] | 1.000 | 1.00 |
| eliminated_other_over | 31 | 10 | 0.323 | 0.479 | 0.511 | -15.7 | -40.7% | [-74.6%, -1.1%] | 0.980 | 1.00 |
| alive_other_over | 25 | 11 | 0.480 | 0.486 | 0.518 | -0.6 | -12.1% | [-52.0%, +32.5%] | 1.000 | 1.00 |
| late_rest_other_over | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | 1.00 |
| seed_locked_starter_under_line_ge_prior | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | 1.00 |
| clinched_not_locked_starter_under_line_ge_prior | 60 | 17 | 0.583 | 0.511 | 0.545 | +7.2 | 3.5% | [-22.9%, +29.5%] | 0.394 | 1.00 |
| eliminated_starter_under_line_ge_prior | 96 | 31 | 0.594 | 0.512 | 0.546 | +8.1 | 4.7% | [-15.0%, +24.6%] | 0.339 | 1.00 |
| alive_starter_under_line_ge_prior | 71 | 21 | 0.479 | 0.525 | 0.560 | -4.6 | -16.5% | [-33.4%, +1.8%] | 0.962 | 1.00 |
| nothing_to_play_starter_under_line_ge_prior | 156 | 41 | 0.590 | 0.512 | 0.546 | +7.8 | 4.2% | [-12.2%, +19.9%] | 0.295 | 1.00 |
| nothing_to_play_starter_under_line_dropped_ge1 | 110 | 38 | 0.500 | 0.494 | 0.527 | +0.6 | -9.2% | [-24.2%, +7.4%] | 0.861 | 1.00 |
| official_out_starter_under | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | 1.00 |
| official_out_backup_over | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | 1.00 |
| official_out_other_over | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | 1.00 |
| out_or_rest_starter_under | 25 | 13 | 0.480 | 0.509 | 0.543 | -2.9 | -15.1% | [-69.3%, +34.5%] | 1.000 | 1.00 |
| out_or_rest_backup_over | 11 | 7 | 0.182 | 0.497 | 0.531 | -31.5 | -70.2% | [-100.0%, -10.4%] | 1.000 | 1.00 |
| out_or_rest_other_over | 4 | 1 | 0.000 | 0.481 | 0.512 | -48.1 | -100.0% | [-100.0%, -100.0%] | 1.000 | 1.00 |
| late_out_news_starter_under | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | 1.00 |
| late_out_news_backup_over | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | 1.00 |
| late_news_any_starter_under | 13 | 9 | 0.385 | 0.498 | 0.531 | -11.3 | -31.9% | [-100.0%, +25.1%] | 1.000 | 1.00 |
| late_news_any_backup_over | 7 | 4 | 0.286 | 0.508 | 0.542 | -22.2 | -53.1% | [-100.0%, +23.5%] | 1.000 | 1.00 |

- No registered cell survives BH (min q=1.0). `eliminated_backup_over` and `eliminated_other_over` are negative (wrong direction), with placebo p=0.043 and p=0.101 respectively. `out_or_rest_backup_over` is also negative (n=11, ROI −70.2%, placebo p=0.049).
- **Official Out prop coverage is zero:** `official_out_*` and `late_out_news_*` cells have n=0 because no official-Out player has a prop leg; `late_news_any_*` and `out_or_rest_*` cells therefore reduce to the practice-rest legs (n=25 starter-under, n=11 backup-over), both negative. Books effectively de-list ruled-out players.
- The core `seed_locked` class has only 4 prop legs total in 2023–2025 consensus (Puka Nacua W18 2025 reception yds/receptions; Nelson Agholor W18 2023 reception yds; Tyler Huntley W18 2023 rush yds). Books effectively de-list resting-seed starters, leaving no statistical power to certify the mechanism in props.
- **Market line adjustment diagnostic (table below, §3b):** the market already lowers starter lines relative to prior 5-week production for eliminated (−1.96) and alive (−1.85) starters; the seed_locked starter mean is −21.6 but n=2 in one game, so no test is performed. Conditioning starter-under on `line_minus_prior >= 0` does not produce a BH or placebo-significant edge (best pooled cell n=156, ROI +4.2%, CI crosses 0, q=1.0; the subset where the line already dropped ≥1 point has n=110, ROI −9.2%).

### 3b. Market line adjustment (descriptive mechanism diagnostic)

Consensus main line minus strictly-prior 5-week average stat, W17–18 2023–2025 (negative = market already lowered the line relative to recent production). Baseline W10–16 all starters (no lock state): n=2,780, mean -1.99, median -0.30, share ≥0 = 40.5%. `seed_locked` starter n=2 is insufficient for inference.

| Lock class | Role | n | Mean line−prior5 | Game-cluster 95% CI | Median | Share ≥0 | Mean line |
|---|---|---:|---:|---|---:|---:|---:|
| seed_locked | starter | 2 | -21.60 | [-21.60, -21.60] | -21.60 | 0.0% | 51.50 |
| seed_locked | backup | 1 | +20.30 | [+20.30, +20.30] | +20.30 | 100.0% | 36.50 |
| seed_locked | other | 1 | +35.70 | [+35.70, +35.70] | +35.70 | 100.0% | 35.50 |
| clinched_not_locked | starter | 120 | -0.64 | [-1.96, +0.43] | +0.00 | 50.0% | 16.61 |
| clinched_not_locked | backup | 66 | -0.20 | [-2.03, +1.59] | +0.00 | 50.0% | 13.59 |
| clinched_not_locked | other | 12 | +6.47 | [+1.14, +13.88] | +2.60 | 91.7% | 15.08 |
| eliminated | starter | 219 | -1.96 | [-2.88, -0.98] | -0.30 | 43.8% | 17.15 |
| eliminated | backup | 97 | +0.76 | [-0.82, +2.30] | +0.90 | 64.9% | 13.15 |
| eliminated | other | 31 | +5.38 | [+2.45, +9.32] | +2.10 | 83.9% | 13.21 |
| alive | starter | 171 | -1.85 | [-2.87, -0.97] | -0.30 | 41.5% | 17.24 |
| alive | backup | 106 | +1.59 | [-1.01, +4.76] | +0.50 | 60.4% | 16.50 |
| alive | other | 25 | +8.60 | [+3.91, +13.88] | +2.10 | 76.0% | 14.26 |

### 3c. Auxiliary real-vig alt-line extension (main + high + low lines)

- Alt-line panel: 30,667 rows, 558 games, {'high': 11057, 'main': 9927, 'low': 9683}; W17–18 locked-state rows 2,381 ({'main': 824, 'high': 800, 'low': 757}); seed_locked starter rows 5, backup 2, other 3; ask>fair on 100.0% of rows (real vig; books ≥4 on 19.6%).

| Alt-line look | n | Games | Hit | Ask | ROI post-fee | Game-cluster 95% CI |
|---|---:|---:|---:|---:|---:|---|
| alt_seed_locked_starter_under | 5 | 1 | 1.000 | 0.541 | 78.1% | [+78.1%, +78.1%] |
| alt_seed_locked_backup_over | 2 | 1 | 1.000 | 0.532 | 80.9% | [+80.9%, +80.9%] |
| alt_nothing_to_play_starter_under | 936 | 47 | 0.510 | 0.531 | -7.6% | [-19.4%, +4.5%] |
| alt_nothing_to_play_backup_over | 451 | 46 | 0.455 | 0.530 | -17.6% | [-29.6%, -5.3%] |
| alt_official_out_starter_under | 0 | 0 | n/a | n/a | n/a | n/a |
| alt_official_out_backup_over | 0 | 0 | n/a | n/a | n/a | n/a |

- Auxiliary alt-line hypothesis cells are also null/negative: `alt_nothing_to_play_starter_under` n=936, hit 51.0%, ROI −7.6% (CI [−19.4%, +4.5%]); `alt_nothing_to_play_backup_over` n=451, hit 45.5%, ROI −17.6% (CI [−29.6%, −5.3%]); `alt_seed_locked_starter_under` n=5 (one game, degenerate). The alt-line panel adds only 5 seed_locked starter legs, so it does not resolve the core sample-size limitation.

## 4. Near-miss lines and inverse side (diagnostic + pregame rule)

Half-point lines: near-miss loss = `actual = line − 0.5` (`y=0`) or `actual = line + 0.5` (`y=1`). Pushes are excluded in prep. The inverse side at the same line wins 100% of near-miss rows by construction; these rows are selected after the final stat is known and are **diagnostics only**, excluded from EDGE claims and from the formal BH family.

| Scope | n | Near-miss any | Over-loss near-miss | Under-loss near-miss | Inverse cond. n | Mean inverse ask | Inverse cond. post-fee ROI |
|---|---:|---:|---:|---:|---:|---:|---:|
| all_hist_2023_2025 | 11,737 | **22.08%** | 23.19% | 20.93% | 2,592 | 0.538 | **82.16%** |
| season_2023 | 4,007 | 19.57% | 19.59% | 19.54% | 784 | 0.538 | 82.28% |
| season_2024 | 3,865 | 24.94% | 27.85% | 21.91% | 964 | 0.538 | 82.45% |
| season_2025 | 3,865 | 21.84% | 22.14% | 21.49% | 844 | 0.538 | 81.71% |
| W17–18 locked-state all | 851 | 21.62% | 20.79% | 22.59% | 184 | 0.535 | 83.39% |
| alt_all_hist_2023_2025 | 30,667 | 3.72% | 3.86% | 3.56% | 1,140 | 0.545 | 80.22% |
| alt_dir_main | 9,927 | 5.02% | 5.66% | 4.34% | 498 | 0.562 | 74.53% |
| alt_dir_high | 11,057 | 2.98% | 2.76% | 3.25% | 329 | 0.532 | 87.91% |
| alt_dir_low | 9,683 | 3.23% | 3.37% | 3.10% | 313 | 0.532 | 81.16% |
| alt_W17–18 locked-state all | 2,381 | 3.02% | 3.51% | 2.49% | 72 | 0.540 | 80.92% |

- By market near-miss share (main lines): receptions **41.44%** (n=5,630), reception yards 4.11% (n=4,278), rush yards 4.54% (n=1,829). Alt-line near-miss share is lower (3.72% overall), as expected for wider-spaced ladders.
- **Pregame-observable inverse rule R1** (strictly prior played-game stat = today's line − 0.5 → bet under; = today's line + 0.5 → bet over; real ask; price band 0.10–0.90; cluster bootstrap):

| Cell | n | Hit | B1 fair | Ask | Hit−fair (pp) | ROI post-fee | Game-cluster 95% CI | BH q |
|---|---:|---:|---:|---:|---:|---:|---|---:|
| prior_game_nm_inverse_all_hist | 2589 | 0.519 | 0.506 | 0.540 | +1.3 | -7.4% | [-10.7%, -4.2%] | 1.00 |
| prior_game_nm_inverse_w17_18 | 208 | 0.505 | 0.510 | 0.545 | -0.6 | -9.6% | [-21.1%, +1.7%] | 1.00 |
| prior_game_nm_inverse_w17_18_locked | 135 | 0.519 | 0.512 | 0.547 | +0.6 | -8.2% | [-23.2%, +8.0%] | 1.00 |
| prior_game_nm_inverse_w17_18_starter_locked | 80 | 0.525 | 0.508 | 0.542 | +1.7 | -5.6% | [-25.5%, +16.3%] | 1.00 |
| prior_game_nm_inverse_w17_18_clinched_starter | 25 | 0.400 | 0.496 | 0.530 | -9.6 | -29.2% | [-59.0%, +4.5%] | 1.00 |
| prior_game_nm_inverse_w17_18_other_locked | 12 | 0.417 | 0.540 | 0.576 | -12.3 | -37.0% | [-85.3%, +5.0%] | 1.00 |
| prior_game_nm_inverse_late_rest_news | 42 | 0.548 | 0.499 | 0.533 | +4.8 | 1.1% | [-30.3%, +31.0%] | 1.00 |
| prior_game_nm_inverse_official_out | 0 | n/a | n/a | n/a | n/a | n/a | n/a | 1.00 |
| prior_game_nm_inverse_late_out_news | 0 | n/a | n/a | n/a | n/a | n/a | n/a | 1.00 |
| prior_game_nm_inverse_out_or_rest_w17_18_starter_locked | 1 | 0.000 | 0.558 | 0.593 | -55.8 | -100.0% | [-100.0%, -100.0%] | 1.00 |
| prior_game_nm_inverse_alt_all_hist | 1112 | 0.540 | 0.509 | 0.542 | +3.1 | -4.0% | [-8.5%, +0.3%] | 1.00 |
| prior_game_nm_inverse_alt_main_only | 454 | 0.557 | 0.517 | 0.552 | +4.0 | -2.8% | [-10.8%, +5.1%] | 1.00 |
| prior_game_nm_inverse_alt_high_low | 658 | 0.527 | 0.503 | 0.536 | +2.5 | -4.8% | [-10.9%, +1.5%] | 1.00 |
| prior_game_nm_inverse_alt_w17_18_locked | 97 | 0.515 | 0.501 | 0.535 | +1.4 | -8.7% | [-22.8%, +6.8%] | 1.00 |
| prior_game_nm_inverse_alt_w17_18_starter_locked | 53 | 0.604 | 0.501 | 0.534 | +10.3 | 7.5% | [-10.8%, +26.5%] | 1.00 |
| prior_game_nm_inverse_alt_official_out | 0 | n/a | n/a | n/a | n/a | n/a | n/a | 1.00 |

- The raw inverse tilt is small and the ask premium plus taker fee absorbs it; no inverse rule cell is BH-significant (min q=1.0). The 100% inverse-conditional diagnostic must not be read as an exploitable signal. The alt-line inverse sensitivity cells are also non-significant (e.g., alt W17–18 starter-locked n=53, hit 60.4%, ROI +7.5%, q=1.0).

## 5. Walk-forward models, calibration, and OOS results

Platt-calibrated OOS probabilities (no raw probabilities). B1 = real-vig consensus close no-vig fair; B1 ask shown for fee context; B2 = Kalshi mid unavailable historically (0 Kalshi NFL prop rows in quote_time_log; 0 settled KXNFL outcomes). Features: line, strictly prior 5-week usage/stat averages, prior-game stat minus line, spread, total, week, rest flags (including official Out / late-news flags), role, position, market, lock class.

| Scope | Model | OOS n | Brier model | Brier B1 fair | Brier B1 ask | Skill vs fair | ECE(10) | Cal slope |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| W17–18 | GLM | 687 | 0.25126 | 0.24719 | 0.25093 | -1.6% | 0.0540 | 0.00 |
| W17–18 | LightGBM | 687 | 0.25035 | 0.24719 | 0.25093 | -1.3% | 0.0534 | 1.03 |
| W17–18 | NB2 count | 687 | 0.24867 | 0.24719 | 0.25093 | -0.6% | 0.0514 | 0.41 |
| All legs | GLM | 7,730 | 0.25041 | 0.24677 | 0.24904 | -1.5% | 0.0276 | 0.04 |
| All legs | LightGBM | 7,730 | 0.25024 | 0.24677 | 0.24904 | -1.4% | 0.0279 | 0.32 |
| All legs | NB2 count | 7,730 | 0.25045 | 0.24677 | 0.24904 | -1.5% | 0.0268 | 0.09 |

- Models do not beat the market close fair; ECE ≈ 0.051–0.054 on W17–18 vs market fair 0.041. GLM and NB2 calibration slopes are far below 1 (shrunk predictions); the LightGBM W17–18 slope 1.03 is noise on small n (all-legs slope 0.32).
- OOS strategy looks on W17–18 (3 models × 3 strategies = 9 cells): no BH-significant look (min q=0.83).
  - p_glm|hyp_side_any_edge: n=90, hit=0.433, ROI=-9.3%, CI=[-26.6%, +10.0%], p=0.831, q=0.93
  - p_glm|hyp_side_edge5: n=36, hit=0.500, ROI=9.2%, CI=[-18.2%, +36.8%], p=0.247, q=0.93
  - p_glm|all_sides_edge5: n=112, hit=0.429, ROI=-6.0%, CI=[-28.5%, +16.5%], p=0.686, q=0.93
  - p_lgbm|hyp_side_any_edge: n=84, hit=0.440, ROI=-7.3%, CI=[-25.3%, +13.1%], p=0.778, q=0.93
  - p_lgbm|hyp_side_edge5: n=31, hit=0.548, ROI=20.5%, CI=[-9.7%, +51.0%], p=0.092, q=0.83
  - p_lgbm|all_sides_edge5: n=106, hit=0.443, ROI=-1.9%, CI=[-23.3%, +20.4%], p=0.575, q=0.93
  - p_nb|hyp_side_any_edge: n=91, hit=0.484, ROI=-1.0%, CI=[-17.5%, +18.6%], p=0.519, q=0.93
  - p_nb|hyp_side_edge5: n=28, hit=0.464, ROI=-0.3%, CI=[-37.4%, +33.1%], p=1.000, q=1.00
  - p_nb|all_sides_edge5: n=87, hit=0.425, ROI=-8.5%, CI=[-32.7%, +16.6%], p=0.742, q=0.93

- **Frozen evaluator + blind gate (canonical OOS hypothesis slice, n=450 rows / 40 games / 11 ET dates 2024-12-25..2026-01-04):** hit 53.56%, mean ask 0.532. Per model:
  - GLM: Brier model 0.25316 vs market ask 0.24511 (skill -3.3%); pre-fee ROI 0.38%, post-fee ROI **-3.34%**, game-cluster 95% CI [-12.2%, +5.9%], ECE 0.0440; blind recompute **REPRO_OK_NO_EDGE**, promotion_edge **FAIL**.
  - LightGBM: Brier model 0.25030 vs market ask 0.24511 (skill -2.1%); pre-fee ROI 0.38%, post-fee ROI **-3.34%**, game-cluster 95% CI [-12.2%, +5.9%], ECE 0.0371; blind recompute **REPRO_OK_NO_EDGE**, promotion_edge **FAIL**.
  - NB2 count: Brier model 0.24942 vs market ask 0.24511 (skill -1.8%); pre-fee ROI 0.38%, post-fee ROI **-3.34%**, game-cluster 95% CI [-12.2%, +5.9%], ECE 0.0435; blind recompute **REPRO_OK_NO_EDGE**, promotion_edge **FAIL**.
  - Three discard rows logged to `research/freebuff_runs/experiment_log.jsonl` (`oos_hyp_side_glm`, `oos_hyp_side_lgbm`, `oos_hyp_side_nb`).

## 6. Live 2026 week 17/18 context (descriptive; not used for fitting)

- Schedule data on disk: W16 slate 2026-12-24..2026-12-28 (includes games after the 2026-12-26 fitting cutoff); W17 slate 2026-12-31..2027-01-04 (16 games); W18 slate 2027-01-10 (16 games).
- 2026 W17 pre-kickoff lock classes (run-date schedule snapshot): {'W17|alive': 7, 'W17|clinched_not_locked': 9, 'W17|eliminated': 16, 'W18|alive': 5, 'W18|clinched_not_locked': 8, 'W18|eliminated': 16, 'W18|seed_locked': 3} team-weeks. 2026 W18 lock classes are provisional because W17 games are unplayed: 3 `seed_locked` (BUF, CIN, SF), 8 `clinched_not_locked`, 16 eliminated, 5 alive (CLE, NE, PIT, NYG, WAS). Live context only, not fitting.
- 2026 injury reports through W16+: rest flags 1, official Out flags 10 (includes practice/other players; no 2026 W17/W18 reports yet).
- No Kalshi NFL prop asks exist on disk for 2026 W17/W18 (0 NFL prop rows in quote_time_log; `snapshots.db` not opened; 0 settled KXNFL outcomes).

## 7. Leakage checks, multiplicity, and guardrails

- **Leakage checks:** strictly prior rolling features (`shift(1)`); lock states from pre-week standings only; chronological season folds with zero shared game IDs and all train kickoffs < test kickoffs; pregame-only consensus lines (hours_before_commence ≥ 0); ET slate dates; holdout max 2026-12-26 for fitting; 2026 context descriptive only; 0 synthetic-ask rows. Official-Out / late-news flags use only injury-report status and report timestamps before kickoff (no post-game information).
- **Multiple testing:** `multiple_testing_ledger.csv` has **141 rows** across 8 families: 31 registered prop looks, 24 price-matched placebo tests, 16 near-miss inverse pregame rule cells, 9 walk-forward model strategy cells, 6 model calibration/Brier rows, 37 near-miss diagnostic blocks, 12 market-line adjustment diagnostic rows, and 6 auxiliary alt-line extension cells. **Formal family size = 82** (diagnostic and calibration rows listed with blank p and excluded from BH); global BH q ≤ 0.05 count = **0**; min BH q = 1.00, min Holm p = 1.00. Every tested variant is counted (including 0-row and n<30 extension cells).
- **Guardrails:** no synthetic-ask ROI claim (real-vig consensus ask + Kalshi taker fee sensitivity only); no maker claim (taker/consensus only, so maker fill simulator not required); no SQLite opened; no bets/RFQs/trading APIs/secrets; no git commit/push.
- **F3 coverage:** quote_time_log global gate True (18 ET dates, 565,138 matched pregame legs); NFL prop rows = 0; results.jsonl Dec-2026 finalized = 32,063 over 23 dates; settled KXNFL = 0. NFL prop F3 is inconclusive; historical real-vig consensus is the pricing test.

## 8. Limitations and next branch

- The core `seed_locked` starter-under / backup-over leg class is nearly unobservable in historical player-prop markets (books pull resting-starter lines; only 4 `seed_locked` prop legs in 2023–2025 main-line consensus, 5 starter rows in the alt-line panel). The mechanism is real, but prop-market mispricing cannot be certified from this data. Official `Out` players have zero prop legs for the same reason.
- Backup volume does not absorb the vacated snaps; deep-depth "other" does, but after the real ask and taker fee other-over is not profitable (`eliminated_other_over` is strongly negative). Rest-text flags are practice rest, not game-day inactive; official Out is game-day absence but lines are already removed.
- Near-miss inverse-conditional ROI is 100% by construction and post-game selected; pregame-observable inverse rules fail fees. No tradable near-miss edge (main lines and auxiliary alt lines both fail).
- **Next branch:** capture live W17/W18 Kalshi NFL prop ladders (KXNFLRECYDS/KXNFLREC/KXNFLRSHYDS) plus official game-day inactive/Out rest news for 2026 W17 (Dec 31–Jan 4) and W18 (Jan 10), pre-register seed_locked starter-under / backup-over / deep-depth alt-line YES; alternatively test team-level locked-seed lines (spread/total) where real asks exist, since player-prop markets already de-list resting starters.

## 9. Artifacts

- Report: `research/freebuff_runs/fbq_fs_20261229_1735_0124_late_season_rest_and_locked_seed_starters.md`
- Report JSON: `research/freebuff_runs/fbq_fs_20261229_1735_0124_late_season_rest_and_locked_seed_starters.json`
- Multiple-testing ledger: `research/freebuff_runs/fbq_fs_20261229_1735_0124_late_season_rest_and_locked_seed_starters_ledger.csv` (also `research/freebuff_runs/fbq_fs_20261229_1735_0124_work/multiple_testing_ledger.csv`)
- Prep script: `research/freebuff_runs/fbq_fs_20261229_1735_0124_prep.py`
- Compute script: `research/freebuff_runs/fbq_fs_20261229_1735_0124_compute.py`
- Full results JSON: `research/freebuff_runs/fbq_fs_20261229_1735_0124_work/results.json`
- Calibration summary: `research/freebuff_runs/fbq_fs_20261229_1735_0124_work/calibration_summary.csv`
- Calibration bins: `research/freebuff_runs/fbq_fs_20261229_1735_0124_work/calibration_bins.csv`
- Frozen evaluator evals: `research/freebuff_runs/fbq_fs_20261229_1735_0124_work/evals/eval_glm.json`, `eval_lgbm.json`, `eval_nb.json`
- Blind recompute: `research/freebuff_runs/fbq_fs_20261229_1735_0124_work/evals/blind_result_glm.json`, `blind_result_lgbm.json`, `blind_result_nb.json`, claims `blind_claims_glm.json`, `blind_claims_lgbm.json`, `blind_claims_nb.json`
- Coverage audit: `research/freebuff_runs/fbq_fs_20261229_1735_0124_work/inputs/coverage_audit.json`
- Live 2026 context: `research/freebuff_runs/fbq_fs_20261229_1735_0124_work/inputs/live_2026_context.json`
- Run logs: `research/freebuff_runs/fbq_fs_20261229_1735_0124_work/prep.log`, `agent37_run.log`, `compute_stdout.log`
- Experiment log (append-only): `research/freebuff_runs/experiment_log.jsonl`

**Disk hygiene:** raw nflverse downloads, intermediate study input parquets, Agent37 payload/output copies, and non-winner OOS prediction parquets were deleted after frozen_evaluator and blind_recompute finished (NO EDGE; no winner raw dumps kept). Shared input parquets were not modified or deleted. Existing git-tracked reports were not overwritten.
