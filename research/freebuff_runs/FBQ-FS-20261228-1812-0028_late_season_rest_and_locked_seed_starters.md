# FBQ-FS-20261228-1812-0028 — NFL late-season rest and locked-seed starters: player prop hit rates, near-miss lines, and inverse side

**Verdict: NO EDGE / NOT DEPLOYABLE** (EDGE=false, deployable=false; high confidence for NO EDGE).
**Date:** 2026-12-28 (queued PT 18:12). **Holdout max for fitting:** 2026-12-26.
Research only: no bets/orders, no trading APIs, no SQLite database opened (master.db, pm.db, snapshots.db and WAL/SHM untouched), no live model edits, no git commit/push. This run independently rebuilds and extends the NFL locked-seed starter-rest question and adds the near-miss / inverse-side check requested in the brief; it does not overwrite any existing study report.

**Strongest counterargument first:** the core mechanism is real and large. Locked-seed starters lose **34.4 percentage points** of snap share and **28.9 pp** of played rate in weeks 17–18 (game-cluster p<0.001), with collapses in receptions (−1.20), targets (−1.81), receiving yards (−16.3), rushing yards (−10.4), carries (−2.09), passing yards (−20.4) and anytime TD (−0.088). The broader testable prop cells point in the expected direction (`clinched_not_locked` starter-under: 58.3% hit, +7.9 pp vs fair, +4.3% post-fee ROI, n=120). But the core `seed_locked` class has only **4 prop legs** in 2023–2025 real-vig consensus (3 in the registered hypothesis cells: n=2 starter-under, n=1 backup-over), no cell survives Benjamini-Hochberg or the price-matched placebo, and walk-forward models do not beat the market. Near-miss losses are common (22.1% of legs) and the inverse side wins 100% of them by construction, but that is a post-game-selected mechanical diagnostic, not a tradable edge; every pregame-observable inverse rule loses after the real ask and taker fee.

## 1. Data, coverage, and fixed splits

- **Schedules / lock states (2012–2026):** REG games from `data/raw/nfl_games.csv`; pre-kickoff clinch / seed-lock / eliminated state built by scenario enumeration over remaining games in weeks 17–18 (672 team-weeks; 322 `nothing_to_play`; 28 `seed_locked`; 294 eliminated). Week 18 exists only from 2021; 2012–2020 had 17 weeks. Tiebreakers: win% + division% + conference% + point differential (approximate NFL rules, not full league tiebreakers).
- **Snap/stat panel (2013–2026, strictly-prior features):** 138,115 player-weeks (70 columns); 11,168 W17–18 locked-state player-weeks with snap data. Weekly player-stats asset for 2019 is season-level only on nflverse, so 2019 is skipped; all other seasons 2013–2026 are present. Roles come from strictly prior 5-week snap share (starter, backup, other).
- **Historical prop lines (2023–2025):** real-vig `consensus_main` main lines from the research feature-mart NFL prop-lines partition (median of ≥4 books, vig 1%–15%), joined to outcomes by ET `slate_date_et` and `game_id`; **11,737 matched legs** (2023: 4,007; 2024: 3,865; 2025: 3,865; receptions 5,630; reception yards 4,278; rush yards 1,829). No `translated_main_fair` / synthetic-ask rows. Lines are 99.97% half-point (4 integer-line legs reported separately; pushes excluded).
- **W17–18 locked-state prop legs:** 851 legs in 2023–2025 real-vig consensus (starter/backup/other); `seed_locked` subset is tiny (4 legs: 2 starter, 1 backup, 1 other).
- **Kalshi / F3 coverage audit (derived files only, read-only):** `quote_time_log` has 596 snapshots and **18 ET dates** 2026-12-03..2026-12-26 with **565,138** matched pregame leg rows (global 15+ dates / 23k+ legs gate = **True**). NFL series seen are only KXNFLSPREAD (86,724 rows), KXNFLTOTAL (64,258), KXNFLGAME (6,764); **Kalshi NFL prop rows in quote_time_log = 0**. `results.jsonl` has 34,399 lines, 33,925 settled yes/no, **32,063 finalized Dec-2026 rows over 23 settled dates**, and **0 settled KXNFL rows**. `snapshots.db` was not opened per the hard no-SQLite rule. NFL-prop F3 is therefore **INCONCLUSIVE**; historical pricing uses real-vig book consensus ask plus the exact Kalshi taker fee `ceil(7*p*(1-p))/100` as a conservative fee sensitivity (not a real Kalshi-ask claim).
- **Strict walk-forward splits:** season expanding window 2023 → 2024 and 2023–24 → 2025. Train/test game overlap = 0; all train kickoffs strictly before test kickoffs. Features are strictly prior (rolling stats use `shift(1)`; lock state uses only pre-week results; no future information). All joins use ET `slate_date_et` / `game_id`; no raw UTC slicing. Fitting data are dated ≤ 2026-12-26.

## 2. Mechanism: snap share and stats collapse only for seed-locked starters

Weeks 17–18, 2013–2025 (season baseline: W10–16 starters mean snap share 0.688, played rate 0.906):

| Lock class | Starter n | Starter snap share | Starter played | Starter snap ≤50% | Backup n | Backup snap share | Other snap share |
|---|---:|---:|---:|---:|---:|---:|---:|
| seed_locked | 110 | **0.326** | **0.609** | **70.9%** | 88 | 0.412 | **0.240** |
| clinched_not_locked | 670 | 0.628 | 0.875 | 29.1% | 527 | 0.380 | 0.117 |
| eliminated | 1,134 | 0.630 | 0.843 | 27.2% | 991 | 0.367 | 0.098 |
| alive | 788 | 0.670 | 0.898 | 24.0% | 653 | 0.392 | 0.091 |

- Starter `seed_locked` vs `alive`: snap share difference **−34.4 pp** (game-cluster 95% CI [−46.5, −22.6], p<0.001); vs W10–16 baseline **−36.2 pp** (CI [−47.8, −24.3]). Played rate difference −28.9 pp (CI [−43.6, −15.8]).
- Starter stat collapse (`seed_locked` vs `alive` means; game-cluster 95% CI): receptions 1.30 vs 2.50 (−1.20 [−1.67, −0.71]); targets 1.89 vs 3.70 (−1.81 [−2.55, −1.11]); receiving yards 12.6 vs 28.9 (−16.3 [−21.2, −11.3]); rushing yards 4.03 vs 14.41 (−10.4 [−13.2, −7.5]); carries 0.96 vs 3.04 (−2.09 [−2.72, −1.50]); passing yards 17.4 vs 37.8 (−20.4 [−30.0, −10.0]); anytime TD 0.136 vs 0.225 (−0.088 [−0.150, −0.025]).
- **Backup volume does not rise:** backup snap share +2.0 pp (CI [−4.1, +7.7], p=0.51). The deep-depth "other" role absorbs the snaps: 0.091 → 0.240 (+14.9 pp). This is why backup-over legs miss.
- **Rest flag caveat:** injury-report "rest" text exists only 2021–2025 (timing 2021–2024) and flags practice rest, not game-day inactive/Out. Among `seed_locked` starters, rest-flag n=7 (snap 0.131) vs no-flag n=53 (0.239); among alive starters, late-rest n=14 still averages 0.716 snap share. Late-rest prop cells are thin (starter-under n=13, backup-over n=7) and negative.
- Expanding-window walk-forward predicts the tiny per-season `seed_locked` mean poorly (mean absolute error 0.226; e.g. 2020 predicted 0.448 vs observed 0.000), because each season has only 5–20 `seed_locked` starter rows.

## 3. Registered prop-leg looks (10 looks, BH family)

W17–18, 2023–2025 real-vig consensus ask in 0.35–0.70 band. Hypothesis legs: starter-under and backup-over. Fee-adjusted ROI uses exact Kalshi taker fee schedule on the consensus ask (sensitivity, not a real Kalshi ask). Game-cluster bootstrap; n<30 flagged insufficient and given p_bh=1.0. Price-matched placebo permutes the lock/rest label within market × price-bin strata (1,000 permutations).

| Look | n | Hit | B1 fair | Ask | Hit−fair (pp) | ROI post-fee | Game-cluster 95% CI | p (ROI≤0) | BH q | Placebo diff (pp) | Placebo p |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|
| seed_locked_starter_under | 2 | 0.500 | 0.506 | 0.540 | −0.6 | −9.2% | degenerate (n=2, insufficient) | 1.0 | 1.0 | −5.0 | 0.578 |
| seed_locked_backup_over | 1 | 1.000 | 0.500 | 0.535 | +50.0 | +79.8% | degenerate (n=1, insufficient) | 1.0 | 1.0 | +53.7 | 0.324 |
| clinched_not_locked_starter_under | 120 | 0.583 | 0.504 | 0.537 | +7.9 | +4.3% | [−10.9%, +20.6%] | 0.291 | 1.0 | +4.6 | 0.399 |
| clinched_not_locked_backup_over | 66 | 0.561 | 0.491 | 0.524 | +7.0 | +2.6% | [−22.1%, +33.8%] | 0.397 | 1.0 | +7.3 | 0.337 |
| eliminated_starter_under | 219 | 0.530 | 0.503 | 0.536 | +2.7 | −4.8% | [−18.5%, +9.9%] | 0.751 | 1.0 | −1.9 | 0.671 |
| eliminated_backup_over | 97 | 0.412 | 0.494 | 0.527 | −8.2 | −24.7% | [−46.1%, −2.4%] | 0.986 | 1.0 | −14.0 | 0.035 |
| alive_starter_under | 171 | 0.544 | 0.508 | 0.543 | +3.5 | −2.1% | [−14.3%, +9.6%] | 0.639 | 1.0 | −1.5 | 0.736 |
| alive_backup_over | 105 | 0.514 | 0.493 | 0.526 | +2.2 | −5.7% | [−21.4%, +8.7%] | 0.784 | 1.0 | +4.1 | 0.507 |
| late_rest_starter_under | 13 | 0.385 | 0.498 | 0.531 | −11.3 | −31.9% | [−100.0%, +27.9%] | 1.0 | 1.0 | −18.0 | 0.149 |
| late_rest_backup_over | 7 | 0.286 | 0.508 | 0.542 | −22.2 | −53.1% | [−100.0%, +23.5%] | 1.0 | 1.0 | −18.4 | 0.417 |

- No registered cell survives BH (min q=1.0). `eliminated_backup_over` is negative with a placebo p of 0.035 (wrong direction).
- The core `seed_locked` class has only 4 prop legs total in 2023–2025 consensus because books only list backups/other or pull starter lines; there is no statistical power to certify the mechanism in props.

## 4. Near-miss lines and inverse side (diagnostic + pregame rule)

Half-point lines: over-loss near-miss = `actual = line − 0.5` (`y=0`); under-loss near-miss = `actual = line + 0.5` (`y=1`). Pushes are excluded in prep. The inverse side at the same line wins 100% of near-miss rows by construction; these rows are selected after the final stat is known and are **diagnostics only**, excluded from EDGE claims and from the formal BH family.

| Scope | n | Near-miss any | Over-loss near-miss | Under-loss near-miss | Inverse cond. n | Mean inverse ask | Inverse cond. post-fee ROI |
|---|---:|---:|---:|---:|---:|---:|---:|
| all_hist_2023_2025 | 11,737 | **22.08%** | 23.19% | 20.93% | 2,592 | 0.538 | **+82.16%** |
| season_2023 | 4,007 | 19.57% | 19.59% | 19.54% | 784 | 0.538 | +82.28% |
| season_2024 | 3,865 | 24.94% | 27.85% | 21.91% | 964 | 0.538 | +82.45% |
| season_2025 | 3,865 | 21.84% | 22.14% | 21.49% | 844 | 0.538 | +81.71% |
| W17–18 locked-state all | 851 | 21.62% | 20.79% | 22.59% | 184 | 0.535 | +83.39% |

- By market near-miss share: receptions **41.44%** (2,333 inverse rows), reception yards 4.11% (176), rush yards 4.54% (83). Near-miss share in W17–18 locked-state by lockclass/role ranges from 0% (seed_locked, n≤2 per cell) to 25.1% (`eliminated` starter) and 23.6% (`alive` backup); none differs materially by late-season rest status.
- **Pregame-observable inverse rule R1** (strictly prior played-game stat = today's line − 0.5 → bet under; = today's line + 0.5 → bet over; real ask; price band 0.10–0.90; cluster bootstrap):

| Cell | n | Hit | B1 fair | Ask | Hit−fair (pp) | ROI post-fee | Game-cluster 95% CI | p (ROI≤0) | BH q |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|
| prior_game_nm_inverse_all_hist | 2,589 | 0.519 | 0.506 | 0.540 | +1.3 | −7.4% | [−10.7%, −4.2%] | 1.0 | 1.0 |
| prior_game_nm_inverse_w17_18 | 208 | 0.505 | 0.510 | 0.545 | −0.6 | −9.6% | [−20.9%, +1.4%] | 0.958 | 1.0 |
| prior_game_nm_inverse_w17_18_locked | 135 | 0.519 | 0.512 | 0.547 | +0.6 | −8.2% | [−23.8%, +8.7%] | 0.829 | 1.0 |
| prior_game_nm_inverse_w17_18_starter_locked | 80 | 0.525 | 0.508 | 0.542 | +1.7 | −5.6% | [−25.3%, +15.8%] | 0.678 | 1.0 |
| prior_game_nm_inverse_late_rest_news | 42 | 0.548 | 0.499 | 0.533 | +4.8 | +1.1% | [−29.3%, +29.7%] | 0.469 | 1.0 |

- The raw inverse tilt is small and the ask premium plus taker fee absorbs it; no inverse rule cell is BH-significant (min q=1.0). The 100% inverse-conditional diagnostic must not be read as an exploitable signal.

## 5. Walk-forward models, calibration, and OOS results

Platt-calibrated OOS probabilities (no raw probabilities). B1 = real-vig consensus close no-vig fair; B1 ask shown for fee context; B2 = Kalshi mid unavailable historically (0 Kalshi NFL prop rows in quote_time_log; 0 settled KXNFL outcomes). Features: line, strictly prior 5-week usage/stat averages, prior-game stat minus line, spread, total, week, rest flags, role, position, market, lock class.

| Scope | Model | OOS n | Brier model | Brier B1 fair | Brier B1 ask | Skill vs fair | Skill vs ask | ECE(10) | Cal slope |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| W17–18 | GLM | 687 | 0.25127 | 0.24719 | 0.25093 | −1.65% | −0.13% | 0.0540 | −0.00 |
| W17–18 | LightGBM | 687 | 0.25042 | 0.24719 | 0.25093 | −1.31% | +0.20% | 0.0534 | 0.64 |
| W17–18 | NB2 count | 687 | 0.24863 | 0.24719 | 0.25093 | −0.58% | +0.92% | 0.0510 | 0.41 |
| All legs | GLM | 7,730 | 0.25041 | 0.24677 | 0.24904 | −1.48% | −0.55% | 0.0277 | 0.04 |
| All legs | LightGBM | 7,730 | 0.25028 | 0.24677 | 0.24904 | −1.42% | −0.50% | 0.0279 | 0.18 |
| All legs | NB2 count | 7,730 | 0.25046 | 0.24677 | 0.24904 | −1.49% | −0.57% | 0.0267 | 0.09 |

- Models do not beat the market close fair; NB2 is slightly better than the consensus ask on W17–18 (+0.92% skill) but its ROI is still negative. Calibration slope on W17–18 is near 0 for GLM and below 1 for LightGBM/NB (shrunk predictions), ECE ≈ 0.05–0.07 vs market fair 0.041.
- OOS strategy looks on W17–18 (3 models × 3 strategies = 9 cells): no BH-significant look (min q=0.55). Best cell: LightGBM `hyp_side_edge5`, n=32, hit 56.2%, ROI +23.6%, game CI [−6.4%, +54.0%], q=0.55 (small n, wide CI). GLM `hyp_side_any_edge` n=90 ROI −9.3%, CI [−26.5%, +10.3%], q=0.83.
- **Frozen evaluator + blind gate (canonical OOS hypothesis slice, n=450 rows / 40 games / 11 ET dates 2024-12-25..2026-01-04):** hit 53.56%, Brier model 0.25316 (GLM) / 0.25035 (LightGBM) / 0.24937 (NB2) vs market ask 0.24511 (skill −3.28% / −2.14% / −1.74%); pre-fee ROI +0.38%, post-fee ROI **−3.34%**, game-cluster 95% CI [−12.19%, +5.88%], one-sided p=0.760. Blind recompute returns **REPRO_OK_NO_EDGE**, promotion_edge **FAIL** for all three models. Three discard rows logged to `research/freebuff_runs/experiment_log.jsonl` (`oos_hyp_side_glm`, `oos_hyp_side_lgbm`, `oos_hyp_side_nb`).

## 6. Live 2026 week 17/18 context (descriptive; not used for fitting)

- Schedule data on disk: W16 slate 2026-12-24..2026-12-28 (includes games after the 2026-12-26 fitting cutoff); W17 slate 2026-12-31..2027-01-04 (16 games); W18 slate 2027-01-10 (16 games).
- 2026 W17 pre-kickoff lock classes (schedule snapshot): 9 `clinched_not_locked` (BUF, DEN, JAX, CAR, CHI, DET, MIN, SEA, SF), 16 eliminated, 7 alive, 0 `seed_locked`.
- 2026 W18 lock classes are provisional because W17 games are unplayed: 2 `seed_locked` (BUF, SF), 10 `clinched_not_locked`, 17 eliminated, 3 alive (CLE, NE, PIT).
- No Kalshi NFL prop asks exist on disk for 2026 W17/W18 (0 NFL prop rows in quote_time_log; `snapshots.db` not opened; 0 settled KXNFL outcomes).

## 7. Leakage checks, multiplicity, and guardrails

- **Leakage checks:** strictly prior rolling features (`shift(1)`); lock states from pre-week standings only; chronological season folds with zero shared game IDs and all train kickoffs < test kickoffs; pregame-only consensus lines (hours_before_commence ≥ 0); ET slate dates; holdout max 2026-12-26 for fitting; 2026 context descriptive only; 0 synthetic-ask rows.
- **Multiple testing:** `multiple_testing_ledger.csv` has **60 rows** across 6 families: 10 registered prop looks, 10 price-matched placebo tests, 5 near-miss inverse pregame rule cells, 9 walk-forward model strategy cells, 6 model calibration/Brier rows, and 20 near-miss diagnostic blocks. **Formal family size = 34** (diagnostic and calibration rows listed with blank p and excluded from BH); global BH q ≤ 0.05 count = **0**; min BH q = 1.0, min Holm p = 1.0. Every tested variant is counted.
- **Guardrails:** no synthetic-ask ROI claim (real-vig consensus ask + Kalshi taker fee sensitivity only); no maker claim (taker/consensus only, so maker fill simulator not required); no SQLite opened; no bets/RFQs/trading APIs/secrets; no git commit/push.
- **F3 coverage:** quote_time_log global gate True (18 ET dates, 565,138 matched pregame legs); NFL prop rows = 0; results.jsonl Dec-2026 finalized = 32,063 over 23 dates; settled KXNFL = 0. NFL prop F3 is inconclusive; historical real-vig consensus is the pricing test.

## 8. Limitations and next branch

- The core `seed_locked` starter-under / backup-over leg class is nearly unobservable in historical player-prop markets (books pull resting-starter lines; only 4 `seed_locked` prop legs in 2023–2025 consensus). The mechanism is real, but prop-market mispricing cannot be certified from this data.
- Backup volume does not absorb the vacated snaps; deep-depth "other" does, so backup-over misses. Injury-report "rest" text is practice rest, not game-day inactive/Out status.
- Near-miss inverse-conditional ROI is 100% by construction and post-game selected; pregame-observable inverse rules fail fees. No tradable near-miss edge.
- **Next branch:** capture live W17/W18 Kalshi NFL prop ladders (KXNFLRECYDS/KXNFLREC/KXNFLRSHYDS) plus official game-day inactive/Out rest news for 2026 W17 (Dec 31–Jan 4) and W18 (Jan 10), pre-register seed_locked starter-under / backup-over and deep-depth alt-line YES; alternatively test team-level locked-seed lines (spread/total) where real asks exist.

## 9. Artifacts

- Report: `research/freebuff_runs/FBQ-FS-20261228-1812-0028_late_season_rest_and_locked_seed_starters.md`
- Report JSON: `research/freebuff_runs/FBQ-FS-20261228-1812-0028_late_season_rest_and_locked_seed_starters.json`
- Prep script: `research/freebuff_runs/fbq_fs_20261228_1812_0028_prep.py`
- Compute script: `research/freebuff_runs/fbq_fs_20261228_1812_0028_compute.py`
- Full results JSON: `research/freebuff_runs/fbq_fs_20261228_1812_0028_work/results.json`
- Multiple-testing ledger: `research/freebuff_runs/fbq_fs_20261228_1812_0028_work/multiple_testing_ledger.csv`
- Calibration summary: `research/freebuff_runs/fbq_fs_20261228_1812_0028_work/calibration_summary.csv`
- Calibration bins: `research/freebuff_runs/fbq_fs_20261228_1812_0028_work/calibration_bins.csv`
- Frozen evaluator evals: `research/freebuff_runs/fbq_fs_20261228_1812_0028_work/evals/eval_glm.json`, `research/freebuff_runs/fbq_fs_20261228_1812_0028_work/evals/eval_lgbm.json`, `research/freebuff_runs/fbq_fs_20261228_1812_0028_work/evals/eval_nb.json`
- Blind recompute: `research/freebuff_runs/fbq_fs_20261228_1812_0028_work/evals/blind_result_glm.json`, `research/freebuff_runs/fbq_fs_20261228_1812_0028_work/evals/blind_result_lgbm.json`, `research/freebuff_runs/fbq_fs_20261228_1812_0028_work/evals/blind_result_nb.json`, claims `research/freebuff_runs/fbq_fs_20261228_1812_0028_work/evals/blind_claims_glm.json`, `research/freebuff_runs/fbq_fs_20261228_1812_0028_work/evals/blind_claims_lgbm.json`, `research/freebuff_runs/fbq_fs_20261228_1812_0028_work/evals/blind_claims_nb.json`
- Coverage audit: `research/freebuff_runs/fbq_fs_20261228_1812_0028_work/inputs/coverage_audit.json`
- Live 2026 context: `research/freebuff_runs/fbq_fs_20261228_1812_0028_work/inputs/live_2026_context.json`
- Run logs: `research/freebuff_runs/fbq_fs_20261228_1812_0028_work/prep.log`, `research/freebuff_runs/fbq_fs_20261228_1812_0028_work/agent37_run.log`
- Experiment log (append-only): `research/freebuff_runs/experiment_log.jsonl`

**Disk hygiene:** raw OOS prediction parquets, Agent37 payload copies, raw nflverse downloads, and intermediate study input parquets were deleted after frozen_evaluator and blind_recompute finished (NO EDGE; no winner raw dumps kept). Shared input parquets were not modified or deleted. Existing git-tracked reports were not overwritten.
