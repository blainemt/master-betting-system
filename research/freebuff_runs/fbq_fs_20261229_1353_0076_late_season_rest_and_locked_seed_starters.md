# FBQ-FS-20261229-1353-0076 — NFL late-season rest and locked-seed starters: player prop hit rates, market line adjustment, near-miss lines, and inverse side

**Verdict: NO EDGE / NOT DEPLOYABLE** (EDGE=false, deployable=false; high confidence for NO EDGE).
**Date:** 2026-12-29 (queued PT 13:53). **Holdout max for fitting:** 2026-12-26. **Focus sport:** NFL.
Research only: no bets/orders, no trading APIs, no SQLite opened (master.db, pm.db, snapshots.db and WAL/SHM untouched), no live model edits, no git commit/push. This run is an independent rebuild and extension of the NFL locked-seed starter-rest question with a new study ID; it does not overwrite the earlier 2026-12-28 study (0028).

**Strongest counterargument first:** the mechanism is real and large. In weeks 17–18, `seed_locked` starters lose **35.9 pp** of snap share and **31.0 pp** of played rate versus alive starters (game-cluster p<0.001; baseline W10–16 starter snap share 0.689), with large drops in receptions (−1.24), targets (−1.88), receiving yards (−16.7), rushing yards (−10.8), carries (−2.14), passing yards (−21.5) and anytime TD (−0.091). The broader testable prop cells point in the expected direction (`clinched_not_locked` starter-under: 58.3% hit, +7.9 pp vs fair, +4.3% post-fee ROI, n=120; even stronger among starter-under legs where the market line is at/above the prior 5-week average: n=156, 59.0% hit, +7.8 pp vs fair, +4.2% post-fee ROI). But none survives multiple testing or the price-matched placebo, the core `seed_locked` class has only **4 prop legs** in 2023–2025 real-vig consensus (8 side-rows in the 35–70c band), and walk-forward models do not beat the market. The market line already adjusts downward for starters: line minus prior 5-week average is −2.05 for eliminated starters, −1.85 for alive starters, and −21.6 on the tiny `seed_locked` starter sample (n=2, insufficient to test). Deep-depth "other" over cells are also not an edge (`eliminated_other_over`: n=31, 32.3% hit, −40.7% post-fee ROI, game CI [−74.6%, −1.1%]).

## 1. Data, coverage, and fixed splits

- **Schedules / lock states (2012–2026):** REG games from nflverse schedules (`games.parquet` from nflverse-data releases); pre-kickoff clinch / seed-lock / eliminated state built by scenario enumeration over remaining games in weeks 17–18 (672 team-weeks; 322 `nothing_to_play`; 29 `seed_locked`; 293 eliminated). Week 18 exists only from 2021; 2012–2020 had 17 weeks. Tiebreakers: win% + division% + conference% + point differential (approximate NFL rules, not full league tiebreakers).
- **Snap/stat panel (2013–2026, strictly-prior features):** **148,481** player-weeks (70 columns); 11,815 W17–18 locked-state player-weeks with snap data. Unlike the prior 2026-12-28 run, **2019 is now included** (weekly player stats/snaps were available); all seasons 2013–2026 are present. Roles come from strictly prior 5-week snap share (starter, backup, other).
- **Historical prop lines (2023–2025):** real-vig `consensus_main` main lines from `research/feature_mart/prop_lines/sport=americanfootball_nfl/part-0.parquet` (median of ≥4 books, vig 1%–15%), joined to outcomes by ET `slate_date_et` and `game_id`; **11,771 matched legs** (2023: 4,027; 2024: 3,879; 2025: 3,865; receptions 5,657; reception yards 4,285; rush yards 1,829). No `translated_main_fair` / synthetic-ask rows. All lines are half-point (0 integer-line legs; pushes excluded).
- **W17–18 locked-state prop legs:** 857 legs in 2023–2025 real-vig consensus (starter/backup/other); `seed_locked` subset is tiny (**4 legs**: 2 starter, 1 backup, 1 other; all 4 fell in the 35–70c band on both sides, giving 8 side-rows).
- **Kalshi / F3 coverage audit (derived files only, read-only):** `quote_time_log` has 613 snapshot files and **18 ET dates** 2026-12-03..2026-12-26 with **565,138** matched pregame leg rows (global 15+ dates / 23k+ legs gate = **True**). NFL series seen are only KXNFLSPREAD (86,724 rows), KXNFLTOTAL (64,258), KXNFLGAME (6,764); **Kalshi NFL prop rows in quote_time_log = 0**. `results.jsonl` has 35,508 lines, 35,017 settled, **32,063 finalized Dec-2026 rows over 23 settled dates**, and **0 settled KXNFL rows**. `snapshots.db` was not opened per the hard no-SQLite rule. NFL-prop F3 is therefore **INCONCLUSIVE**; historical pricing uses real-vig book consensus ask plus the exact Kalshi taker fee `ceil(7*p*(1-p))/100` as a conservative fee sensitivity (not a real Kalshi-ask claim).
- **Strict walk-forward splits:** season expanding window 2023 → 2024 and 2023–24 → 2025. Train/test game overlap = 0; all train kickoffs strictly before test kickoffs. Features are strictly prior (rolling stats use `shift(1)`; lock state uses only pre-week results; no future information). All joins use ET `slate_date_et` / `game_id`; no raw UTC slicing. Fitting data are dated ≤ 2026-12-26; 2026 week 17/18 context is descriptive only (and its lock states reflect the schedule snapshot on the run date).

## 2. Mechanism: snap share and stats collapse only for seed-locked starters

Weeks 17–18, 2013–2025 (season baseline: W10–16 starters mean snap share 0.688, played rate 0.906):

| Lock class | Starter n | Starter snap share | Starter played | Starter snap ≤50% | Backup n | Backup snap share | Other snap share |
|---|---:|---:|---:|---:|---:|---:|---:|
| seed_locked | 115 | **0.313** | **0.591** | **72.2%** | 92 | 0.421 | **0.245** |
| clinched_not_locked | 714 | 0.625 | 0.868 | 29.4% | 563 | 0.377 | 0.120 |
| eliminated | 1,214 | 0.636 | 0.848 | 26.4% | 1,054 | 0.368 | 0.096 |
| alive | 818 | 0.672 | 0.901 | 23.7% | 678 | 0.389 | 0.091 |

- Starter `seed_locked` vs `alive`: snap share difference **−35.9 pp** (game-cluster 95% CI [−47.5, −24.0], p<0.001); vs W10–16 baseline **−37.6 pp** (CI [−49.1, −25.6]). Played rate difference −31.0 pp (CI [−45.2, −17.5]).
- Starter stat collapse (`seed_locked` vs `alive` means; game-cluster 95% CI): receptions 1.24 vs 2.49 (−1.24 [−1.70, −0.74]); targets 1.81 vs 3.69 (−1.88 [−2.54, −1.15]); receiving yards 12.1 vs 28.8 (−16.7 [−21.6, −11.4]); rushing yards 3.85 vs 14.62 (−10.8 [−13.6, −7.5]); carries 0.91 vs 3.06 (−2.14 [−2.70, −1.49]); passing yards 16.7 vs 38.1 (−21.5 [−30.7, −11.3]); anytime TD 0.130 vs 0.221 (−0.091 [−0.153, −0.020]).
- **Backup volume does not rise:** backup snap share +3.2 pp (CI [−3.1, +9.2], p=0.33), and backup played rate actually falls (−9.5 pp, p=0.021). The deep-depth "other" role absorbs the snaps: 0.091 → 0.245. This is why backup-over legs miss and why deep-depth other-over was a pre-registered extension (it also misses; see §3).
- **Rest flag caveat:** injury-report "rest" text exists only 2021–2025 (timing 2021–2024) and flags practice rest, not game-day inactive/Out. Among `seed_locked` starters, rest-flag n=7 (snap 0.131) vs no-flag n=53 (0.239); among alive starters, late-rest n=14 still averages 0.716 snap share. Late-rest prop cells are thin (starter-under n=13, backup-over n=7) and negative.
- Expanding-window walk-forward predicts the tiny per-season `seed_locked` mean poorly (mean absolute error 0.240), because each season has only 5–20 `seed_locked` starter rows.

## 3. Registered prop-leg looks (21 looks, BH family)

W17–18, 2023–2025 real-vig consensus ask in 0.35–0.70 band. Hypothesis legs: starter-under and backup-over; extensions add deep-depth other-over and starter-under conditional on the market line being at/above the strictly-prior 5-week average (`line_minus_prior >= 0`). Fee-adjusted ROI uses exact Kalshi taker fee schedule on the consensus ask (sensitivity, not a real Kalshi ask). Game-cluster bootstrap; n<30 flagged insufficient and given p_bh=1.0. Price-matched placebo permutes the lock/rest label within market × price-bin strata (1,000 permutations).

| Look | n | Games | Hit | B1 fair | Ask | Hit−fair (pp) | ROI post-fee | Game-cluster 95% CI | p (ROI≤0) | BH q |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| seed_locked_starter_under | 2 | 1 | 0.500 | 0.506 | 0.540 | −0.6 | −9.2% | degenerate (n=2, insufficient) | 1.000 | 1.00 |
| seed_locked_backup_over | 1 | 1 | 1.000 | 0.500 | 0.535 | +50.0 | +79.8% | degenerate (n=1, insufficient) | 1.000 | 1.00 |
| clinched_not_locked_starter_under | 120 | 19 | 0.583 | 0.504 | 0.537 | +7.9 | +4.3% | [−11.6%, +20.0%] | 0.303 | 1.00 |
| clinched_not_locked_backup_over | 66 | 15 | 0.561 | 0.491 | 0.524 | +7.0 | +2.6% | [−21.4%, +34.2%] | 0.398 | 1.00 |
| eliminated_starter_under | 222 | 36 | 0.527 | 0.502 | 0.535 | +2.5 | −5.3% | [−18.4%, +9.4%] | 0.767 | 1.00 |
| eliminated_backup_over | 97 | 32 | 0.412 | 0.494 | 0.527 | −8.2 | −24.7% | [−47.4%, −2.8%] | 0.986 | 1.00 |
| alive_starter_under | 173 | 24 | 0.543 | 0.508 | 0.542 | +3.5 | −2.2% | [−14.3%, +9.1%] | 0.649 | 1.00 |
| alive_backup_over | 105 | 24 | 0.514 | 0.493 | 0.526 | +2.2 | −5.7% | [−20.2%, +9.7%] | 0.773 | 1.00 |
| late_rest_starter_under | 13 | 9 | 0.385 | 0.498 | 0.531 | −11.3 | −31.9% | [−100.0%, +25.1%] | 1.000 | 1.00 |
| late_rest_backup_over | 7 | 4 | 0.286 | 0.508 | 0.542 | −22.2 | −53.1% | [−100.0%, +23.5%] | 1.000 | 1.00 |
| seed_locked_other_over | 1 | 1 | 1.000 | 0.497 | 0.533 | +50.3 | +80.5% | degenerate (n=1, insufficient) | 1.000 | 1.00 |
| clinched_not_locked_other_over | 13 | 6 | 0.538 | 0.471 | 0.503 | +6.8 | +4.0% | [−36.9%, +53.8%] | 1.000 | 1.00 |
| eliminated_other_over | 31 | 10 | 0.323 | 0.479 | 0.511 | −15.7 | −40.7% | [−74.6%, −1.1%] | 0.980 | 1.00 |
| alive_other_over | 25 | 11 | 0.480 | 0.486 | 0.518 | −0.6 | −12.1% | [−52.0%, +32.5%] | 1.000 | 1.00 |
| late_rest_other_over | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | 1.00 |
| seed_locked_starter_under_line_ge_prior | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | 1.00 |
| clinched_not_locked_starter_under_line_ge_prior | 60 | 17 | 0.583 | 0.511 | 0.545 | +7.2 | +3.5% | [−22.9%, +29.5%] | 0.394 | 1.00 |
| eliminated_starter_under_line_ge_prior | 96 | 31 | 0.594 | 0.512 | 0.546 | +8.1 | +4.7% | [−15.0%, +24.6%] | 0.339 | 1.00 |
| alive_starter_under_line_ge_prior | 71 | 21 | 0.479 | 0.525 | 0.560 | −4.6 | −16.5% | [−33.4%, +1.8%] | 0.962 | 1.00 |
| nothing_to_play_starter_under_line_ge_prior | 156 | 41 | 0.590 | 0.512 | 0.546 | +7.8 | +4.2% | [−12.2%, +19.9%] | 0.295 | 1.00 |
| nothing_to_play_starter_under_line_dropped_ge1 | 114 | 38 | 0.491 | 0.494 | 0.526 | −0.2 | −10.7% | [−25.4%, +5.1%] | 0.905 | 1.00 |

- No registered cell survives BH (min q=1.0). `eliminated_backup_over` and `eliminated_other_over` are negative (wrong direction), with placebo p=0.043 and p=0.141 respectively.
- The core `seed_locked` class has only 4 prop legs total in 2023–2025 consensus (Puka Nacua W18 2025 reception yds/receptions; Nelson Agholor W18 2023 reception yds; Tyler Huntley W18 2023 rush yds). Books effectively de-list resting-seed starters, leaving no statistical power to certify the mechanism in props.
- **Market line adjustment diagnostic (table below, §3b):** the market already lowers starter lines relative to prior 5-week production for eliminated (−2.05) and alive (−1.85) starters; the seed_locked starter mean is −21.6 but n=2 in one game, so no test is performed. Conditioning starter-under on `line_minus_prior >= 0` does not produce a BH or placebo-significant edge (best pooled cell n=156, ROI +4.2%, CI crosses 0, q=1.0; the subset where the line already dropped ≥1 point has ROI −10.7%).

### 3b. Market line adjustment (descriptive mechanism diagnostic)

Consensus main line minus strictly-prior 5-week average stat, W17–18 2023–2025 (negative = market already lowered the line relative to recent production). Baseline W10–16 all starters (no lock state): n=2,800, mean −1.99, median −0.30, share ≥0 = 40.3%. `seed_locked` starter n=2 is insufficient for inference.

| Lock class | Role | n | Mean line−prior5 | Game-cluster 95% CI | Median | Share ≥0 | Mean line |
|---|---|---:|---:|---|---:|---:|---:|
| seed_locked | starter | 2 | −21.60 | degenerate (n=2) | −21.60 | 0.0% | 51.50 |
| seed_locked | backup | 1 | +20.30 | degenerate (n=1) | +20.30 | 100.0% | 36.50 |
| seed_locked | other | 1 | +35.70 | degenerate (n=1) | +35.70 | 100.0% | 35.50 |
| clinched_not_locked | starter | 120 | −0.64 | [−1.96, +0.43] | 0.00 | 50.0% | 16.61 |
| clinched_not_locked | backup | 66 | −0.20 | [−2.03, +1.59] | 0.00 | 50.0% | 13.59 |
| clinched_not_locked | other | 13 | +6.65 | [+2.26, +13.88] | +3.10 | 92.3% | 16.04 |
| eliminated | starter | 222 | −2.05 | [−2.99, −1.08] | −0.30 | 43.2% | 17.46 |
| eliminated | backup | 97 | +0.76 | [−0.82, +2.30] | +0.90 | 64.9% | 13.15 |
| eliminated | other | 31 | +5.38 | [+2.45, +9.32] | +2.10 | 83.9% | 13.21 |
| alive | starter | 173 | −1.85 | [−2.86, −0.97] | −0.30 | 41.0% | 17.09 |
| alive | backup | 106 | +1.59 | [−1.01, +4.76] | +0.50 | 60.4% | 16.50 |
| alive | other | 25 | +8.60 | [+3.91, +13.88] | +2.10 | 76.0% | 14.26 |

## 4. Near-miss lines and inverse side (diagnostic + pregame rule)

Half-point lines: over-loss near-miss = `actual = line − 0.5` (`y=0`); under-loss near-miss = `actual = line + 0.5` (`y=1`). Pushes are excluded in prep. The inverse side at the same line wins 100% of near-miss rows by construction; these rows are selected after the final stat is known and are **diagnostics only**, excluded from EDGE claims and from the formal BH family.

| Scope | n | Near-miss any | Over-loss near-miss | Under-loss near-miss | Inverse cond. n | Mean inverse ask | Inverse cond. post-fee ROI |
|---|---:|---:|---:|---:|---:|---:|---:|
| all_hist_2023_2025 | 11,771 | **22.09%** | 23.22% | 20.91% | 2,600 | 0.538 | **+82.18%** |
| season_2023 | 4,027 | 19.62% | 19.61% | 19.62% | 790 | 0.537 | +82.43% |
| season_2024 | 3,879 | 24.90% | 27.93% | 21.75% | 966 | 0.538 | +82.38% |
| season_2025 | 3,865 | 21.84% | 22.14% | 21.49% | 844 | 0.538 | +81.71% |
| W17–18 locked-state all | 857 | 21.47% | 20.65% | 22.42% | 184 | 0.536 | +83.10% |

- By market near-miss share: receptions **41.38%** (5,657 legs), reception yards 4.08% (4,285), rush yards 4.59% (1,829). Near-miss share in W17–18 locked-state by lockclass/role ranges from 7.7% (clinched other) to 24.8% (`eliminated` starter); none differs materially by late-season rest status.
- **Pregame-observable inverse rule R1** (strictly prior played-game stat = today's line − 0.5 → bet under; = today's line + 0.5 → bet over; real ask; price band 0.10–0.90; cluster bootstrap):

| Cell | n | Hit | B1 fair | Ask | Hit−fair (pp) | ROI post-fee | Game-cluster 95% CI | BH q |
|---|---:|---:|---:|---:|---:|---:|---|---:|
| prior_game_nm_inverse_all_hist | 2,602 | 0.519 | 0.506 | 0.539 | +1.4 | −7.3% | [−10.5%, −4.0%] | 1.00 |
| prior_game_nm_inverse_w17_18 | 209 | 0.507 | 0.510 | 0.545 | −0.3 | −9.2% | [−20.6%, +2.0%] | 1.00 |
| prior_game_nm_inverse_w17_18_locked | 136 | 0.522 | 0.512 | 0.547 | +1.0 | −7.7% | [−22.5%, +9.0%] | 1.00 |
| prior_game_nm_inverse_w17_18_starter_locked | 81 | 0.531 | 0.508 | 0.542 | +2.3 | −4.7% | [−24.4%, +17.3%] | 1.00 |
| prior_game_nm_inverse_w17_18_clinched_starter | 25 | 0.400 | 0.496 | 0.530 | −9.6 | −29.2% | [−59.0%, +4.5%] | 1.00 |
| prior_game_nm_inverse_w17_18_other_locked | 12 | 0.417 | 0.540 | 0.576 | −12.3 | −37.0% | [−85.3%, +5.0%] | 1.00 |
| prior_game_nm_inverse_late_rest_news | 42 | 0.548 | 0.499 | 0.533 | +4.8 | +1.1% | [−30.3%, +31.0%] | 1.00 |

- The raw inverse tilt is small and the ask premium plus taker fee absorbs it; no inverse rule cell is BH-significant (min q=1.0). The 100% inverse-conditional diagnostic must not be read as an exploitable signal.

## 5. Walk-forward models, calibration, and OOS results

Platt-calibrated OOS probabilities (no raw probabilities). B1 = real-vig consensus close no-vig fair; B1 ask shown for fee context; B2 = Kalshi mid unavailable historically (0 Kalshi NFL prop rows in quote_time_log; 0 settled KXNFL outcomes). Features: line, strictly prior 5-week usage/stat averages, prior-game stat minus line, spread, total, week, rest flags, role, position, market, lock class.

| Scope | Model | OOS n | Brier model | Brier B1 fair | Brier B1 ask | Skill vs fair | ECE(10) | Cal slope |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| W17–18 | GLM | 691 | 0.24991 | 0.24697 | 0.25071 | −1.19% | 0.0537 | 0.26 |
| W17–18 | LightGBM | 691 | 0.25046 | 0.24697 | 0.25071 | −1.41% | 0.0541 | 0.77 |
| W17–18 | NB2 count | 691 | 0.24882 | 0.24697 | 0.25071 | −0.75% | 0.0527 | 0.43 |
| All legs | GLM | 7,744 | 0.25022 | 0.24680 | 0.24910 | −1.38% | 0.0288 | 0.21 |
| All legs | LightGBM | 7,744 | 0.25031 | 0.24680 | 0.24910 | −1.42% | 0.0293 | 0.29 |
| All legs | NB2 count | 7,744 | 0.25046 | 0.24680 | 0.24910 | −1.48% | 0.0284 | 0.10 |

- Models do not beat the market close fair; NB2 is slightly better than the consensus ask on W17–18 (Brier 0.24882 vs ask 0.25071) but its ROI is still negative. Calibration slopes are well below 1 (shrunk predictions), ECE ≈ 0.053–0.054 on W17–18 vs market fair 0.041.
- OOS strategy looks on W17–18 (3 models × 3 strategies = 9 cells): no BH-significant look (min q=0.81). Best cells: GLM `hyp_side_edge5`, n=35, hit 51.4%, ROI +12.4%, game CI [−13.3%, +39.5%], q=0.81; LightGBM `hyp_side_edge5`, n=31, hit 51.6%, ROI +13.5%, CI [−14.2%, +41.8%], q=0.81 (small n). GLM `hyp_side_any_edge` n=90 ROI −9.3%, CI [−26.4%, +8.7%], q=0.96.
- **Frozen evaluator + blind gate (canonical OOS hypothesis slice, n=453 rows / 40 games / 11 ET dates 2024-12-25..2026-01-04):** hit 53.42%, Brier model 0.25100 (GLM) / 0.25049 (LightGBM) / 0.24948 (NB2) vs market ask 0.24476 (skill −2.55% / −2.34% / −1.93%); pre-fee ROI +0.13%, post-fee ROI **−3.58%**, game-cluster 95% CI [−12.30%, +5.72%], one-sided p=0.776, ECE 0.0447 / 0.0365 / 0.0420. Blind recompute returns **REPRO_OK_NO_EDGE**, promotion_edge **FAIL** for all three models. Three discard rows logged to `research/freebuff_runs/experiment_log.jsonl` (`oos_hyp_side_glm`, `oos_hyp_side_lgbm`, `oos_hyp_side_nb`).

## 6. Live 2026 week 17/18 context (descriptive; not used for fitting)

- Schedule data on disk: W16 slate 2026-12-24..2026-12-28 (includes games after the 2026-12-26 fitting cutoff); W17 slate 2026-12-31..2027-01-04 (16 games); W18 slate 2027-01-10 (16 games).
- 2026 W17 pre-kickoff lock classes (run-date schedule snapshot): 9 `clinched_not_locked` (BUF, DEN, JAX, CAR, CHI, DET, MIN, SEA, SF), 16 eliminated, 7 alive (CIN, CLE, KC, NE, PIT, NYG, WAS), 0 `seed_locked`.
- 2026 W18 lock classes are provisional because W17 games are unplayed: 3 `seed_locked` (BUF, CIN, SF), 8 `clinched_not_locked`, 16 eliminated, 5 alive (CLE, NE, PIT, NYG, WAS). The W18 seed_locked set differs from the prior 2026-12-28 run (which had BUF, SF only) because W16 results completed after that run; live context only, not fitting.
- No Kalshi NFL prop asks exist on disk for 2026 W17/W18 (0 NFL prop rows in quote_time_log; `snapshots.db` not opened; 0 settled KXNFL outcomes).

## 7. Leakage checks, multiplicity, and guardrails

- **Leakage checks:** strictly prior rolling features (`shift(1)`); lock states from pre-week standings only; chronological season folds with zero shared game IDs and all train kickoffs < test kickoffs; pregame-only consensus lines (hours_before_commence ≥ 0); ET slate dates; holdout max 2026-12-26 for fitting; 2026 context descriptive only; 0 synthetic-ask rows.
- **Multiple testing:** `multiple_testing_ledger.csv` has **94 rows** across 7 families: 21 registered prop looks, 19 price-matched placebo tests, 7 near-miss inverse pregame rule cells, 9 walk-forward model strategy cells, 6 model calibration/Brier rows, 20 near-miss diagnostic blocks, and 12 market-line adjustment diagnostic rows. **Formal family size = 56** (diagnostic and calibration rows listed with blank p and excluded from BH); global BH q ≤ 0.05 count = **0**; min BH q = 1.0, min Holm p = 1.0. Every tested variant is counted (including the 0-row and n<30 extension cells).
- **Guardrails:** no synthetic-ask ROI claim (real-vig consensus ask + Kalshi taker fee sensitivity only); no maker claim (taker/consensus only, so maker fill simulator not required); no SQLite opened; no bets/RFQs/trading APIs/secrets; no git commit/push.
- **F3 coverage:** quote_time_log global gate True (18 ET dates, 565,138 matched pregame legs); NFL prop rows = 0; results.jsonl Dec-2026 finalized = 32,063 over 23 dates; settled KXNFL = 0. NFL prop F3 is inconclusive; historical real-vig consensus is the pricing test.

## 8. Limitations and next branch

- The core `seed_locked` starter-under / backup-over leg class is nearly unobservable in historical player-prop markets (books pull resting-starter lines; only 4 `seed_locked` prop legs in 2023–2025 consensus). The mechanism is real, but prop-market mispricing cannot be certified from this data.
- Backup volume does not absorb the vacated snaps; deep-depth "other" does, but after the real ask and taker fee other-over is not profitable (`eliminated_other_over` is strongly negative). Injury-report "rest" text is practice rest, not game-day inactive/Out status.
- Near-miss inverse-conditional ROI is 100% by construction and post-game selected; pregame-observable inverse rules fail fees. No tradable near-miss edge.
- **Next branch:** capture live W17/W18 Kalshi NFL prop ladders (KXNFLRECYDS/KXNFLREC/KXNFLRSHYDS) plus official game-day inactive/Out rest news for 2026 W17 (Dec 31–Jan 4) and W18 (Jan 10), pre-register seed_locked starter-under / backup-over / deep-depth alt-line YES; alternatively test team-level locked-seed lines (spread/total) where real asks exist.

## 9. Artifacts

- Report: `research/freebuff_runs/fbq_fs_20261229_1353_0076_late_season_rest_and_locked_seed_starters.md`
- Report JSON: `research/freebuff_runs/fbq_fs_20261229_1353_0076_late_season_rest_and_locked_seed_starters.json`
- Multiple-testing ledger: `research/freebuff_runs/fbq_fs_20261229_1353_0076_late_season_rest_and_locked_seed_starters_ledger.csv` (also `research/freebuff_runs/fbq_fs_20261229_1353_0076_work/multiple_testing_ledger.csv`)
- Prep script: `research/freebuff_runs/fbq_fs_20261229_1353_0076_prep.py`
- Compute script: `research/freebuff_runs/fbq_fs_20261229_1353_0076_compute.py`
- Full results JSON: `research/freebuff_runs/fbq_fs_20261229_1353_0076_work/results.json`
- Calibration summary: `research/freebuff_runs/fbq_fs_20261229_1353_0076_work/calibration_summary.csv`
- Calibration bins: `research/freebuff_runs/fbq_fs_20261229_1353_0076_work/calibration_bins.csv`
- Frozen evaluator evals: `research/freebuff_runs/fbq_fs_20261229_1353_0076_work/evals/eval_glm.json`, `eval_lgbm.json`, `eval_nb.json`
- Blind recompute: `research/freebuff_runs/fbq_fs_20261229_1353_0076_work/evals/blind_result_glm.json`, `blind_result_lgbm.json`, `blind_result_nb.json`, claims `blind_claims_glm.json`, `blind_claims_lgbm.json`, `blind_claims_nb.json`
- Coverage audit: `research/freebuff_runs/fbq_fs_20261229_1353_0076_work/inputs/coverage_audit.json`
- Live 2026 context: `research/freebuff_runs/fbq_fs_20261229_1353_0076_work/inputs/live_2026_context.json`
- Run logs: `research/freebuff_runs/fbq_fs_20261229_1353_0076_work/prep.log`, `agent37_run.log`, `compute_stdout.log`
- Experiment log (append-only): `research/freebuff_runs/experiment_log.jsonl`

**Disk hygiene:** raw nflverse downloads, intermediate study input parquets, Agent37 payload/output copies, and non-winner OOS prediction parquets (`oos_w17_18_legs.parquet`, `canonical_oos_side_rows.parquet`) were deleted after frozen_evaluator and blind_recompute finished (NO EDGE; no winner raw dumps kept). Shared input parquets were not modified or deleted. Existing git-tracked reports were not overwritten.
