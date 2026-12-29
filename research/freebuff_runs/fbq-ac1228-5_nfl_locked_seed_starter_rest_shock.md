# FBQ-AC1228-5 — NFL clinched/locked-seed starter-rest snap-share shock

**Verdict: NO EDGE** (EDGE=false, deployable=false, confidence high for NO EDGE).
Date: 2026-12-28. Holdout max: 2026-12-26. Research only: no bets, no APIs, no SQLite, no git commit/push.

**Strongest counterargument first:** the core mechanism is real and large (locked-seed starters lose about 36 percentage points of snap share and 31 points of played rate in weeks 17-18), and the broader `clinched_not_locked` prop cells point in the expected direction (starter-under 58.3% hit, backup-over 56.1% hit in 2023-2025). But neither cell survives BH or the price-matched placebo, the core `seed_locked` class has only 4 prop legs in 2023-2025 real-vig consensus, and walk-forward models do not beat the market Brier.

## 1. Data, coverage, and fixed split

- **Lock states (2012-2025; 2026 context):** pre-kickoff clinch/seed-lock/eliminated state built by scenario enumeration over all remaining games in weeks 17-18 (672 team-weeks; 323 `nothing_to_play`; 29 `seed_locked`; 294 eliminated). Week 18 exists only from 2021; 2012-2020 had 17 weeks. Tiebreakers: win% + division% + conference% + point differential (approximate NFL rules, not full league tiebreakers).
- **Snap/stat panel (2013-2025, expanding window):** 11,815 W17-18 locked-state player-weeks with snap data (all games have snap data); roles from strictly prior 5-week snap share (starter, backup, other).
- **Historical prop lines (2023-2025):** real-vig `consensus_main` closing lines from shared feature mart, 11,771 matched legs (11,771 rows: 5,657 receptions, 4,285 reception yards, 1,829 rush yards). No `translated_main_fair` rows. W17-18 locked-state legs: 857 legs in 52 games (starter 515, backup 157, other 185; seed_locked 4 legs).
- **Kalshi coverage gap:** quote_time_log Dec-2026 has 0 NFL prop rows (only KXNFLSPREAD/KXNFLTOTAL/KXNFLGAME); Kalshi ladder snapshot covers 2026 week 16 only (slate Dec 24-28); 0 settled KXNFL outcomes. No 2025 W17-18 or 2026 W17-18 Kalshi NFL prop asks exist on disk. So the pricing test uses real-vig book consensus ask + exact Kalshi taker fee `ceil(7*p*(1-p))/100` as a conservative fee sensitivity; this is not a real Kalshi ask claim.
- **Walk-forward:** strict season expanding window. Mechanism: 2016-2025 test seasons with prior seasons as train. Models: 2023 to 2024 and 2023-24 to 2025 (OOS n=7,744 legs; W17-18 OOS n=691 legs). All joins use ET `slate_date_et` and `game_id`; no raw UTC slicing.
- **Rest timing:** injury-report `rest` text flag exists only 2021-2025, timing 2021-2024. It flags practice rest, not game-day inactive/Out status.

## 2. Mechanism: snap share and stats collapse only for seed-locked starters

Weeks 17-18, 2013-2025 (season baseline: W10-16 starters mean snap share 0.689, played rate 0.906):

| Lock class | Starter n | Starter snap share | Starter played | Starter snap <=50% | Backup n | Backup snap share | Other snap share |
|---|---:|---:|---:|---:|---:|---:|---:|
| seed_locked | 115 | **0.313** | **0.591** | **72.2%** | 92 | 0.421 | **0.245** |
| clinched_not_locked | 714 | 0.625 | 0.868 | 29.4% | 563 | 0.377 | 0.120 |
| eliminated | 1,214 | 0.636 | 0.848 | 26.4% | 1,054 | 0.368 | 0.096 |
| alive | 818 | 0.672 | 0.901 | 23.7% | 678 | 0.389 | 0.091 |

- Starter seed_locked vs alive: snap share difference **-35.9 pp** (game-cluster bootstrap 95% CI [-47.4, -23.8], p<0.001); vs W10-16 baseline **-37.6 pp** (CI [-49.2, -25.7]).
- Played rate difference -31.0 pp. Clinched_not_locked (-4.7 pp) and eliminated (-3.6 pp) are small.
- Starter stat collapse (seed_locked vs alive means, difference and 95% CI): receptions 1.24 vs 2.49 (-1.24 [-1.70, -0.77]); targets 1.81 vs 3.69 (-1.88 [-2.61, -1.16]); receiving yards 12.1 vs 28.8 (-16.7 [-21.4, -11.5]); rushing yards 3.9 vs 14.6 (-10.8 [-13.5, -7.8]); carries 0.91 vs 3.06 (-2.14 [-2.70, -1.53]); passing yards 16.7 vs 38.1 (-21.5 [-30.8, -10.2]); anytime TD 0.13 vs 0.22 (-0.09 [-0.15, -0.02]).
- **Backup volume does not rise materially:** backup snap share +3.2 pp (CI [-3.5, +8.5], not significant). Deep-depth "other" role absorbs the snaps: 0.091 to 0.245 (+15.4 pp), receptions 0.24 to 0.67, receiving yards 2.4 to 6.6. This is why the backup-over leg class misses.
- **Seed-locked starter effect by season (n per season 5-20):** 2013 0.194, 2015 0.518, 2016 0.592, 2017 0.212, 2018 0.646, 2019 0.022, 2020 0.000, 2022 0.343, 2023 0.143, 2024 0.133, 2025 0.364. Expanding-window walk-forward predicts the seed_locked mean poorly in single seasons (mean absolute error of predicted vs observed seed_locked snap share 0.240; e.g. 2019 predicted 0.495 vs observed 0.022, 2020 predicted 0.448 vs observed 0.000) because per-season sample is tiny.
- **Rest timing flag does not identify the shock:** among seed_locked starters, late-rest-flag n=5 (snap 0.112) vs non-flag n=55 (0.237); among nothing_to_play "other", late-rest n=21 snap 0.711 vs non-flag 0.960; among alive, late-rest n=14 snap 0.716 vs non-flag 0.649. The "rest" text is a practice-rest designation and starters usually still play. Late-rest props are n=20 legs total (13 starter, 7 backup).

## 3. Registered prop-leg looks (10 looks, BH family)

W17-18, 2023-2025 real-vig consensus ask in 0.35-0.70 band. Hypothesis legs: starter-under and backup-over. Fee-adjusted ROI uses exact Kalshi taker fee schedule on the consensus ask (sensitivity, not a real Kalshi ask). Cluster bootstrap by game; n<30 flagged insufficient and given p_bh=1.0.

| Look | n | Hit | B1 fair | Ask | Hit-fair (pp) | ROI post-fee | Game-cluster 95% CI | p (ROI<=0) | BH q |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|
| seed_locked_starter_under | 2 | 0.500 | 0.506 | 0.540 | -0.6 | -9.2% | degenerate (n=2, insufficient) | 1.0 | 1.0 |
| seed_locked_backup_over | 1 | 1.000 | 0.500 | 0.535 | +50.0 | +79.8% | degenerate (n=1, insufficient) | 1.0 | 1.0 |
| clinched_not_locked_starter_under | 120 | 0.583 | 0.504 | 0.537 | +7.9 | +4.3% | [-10.9%, +20.6%] | 0.291 | 1.0 |
| clinched_not_locked_backup_over | 66 | 0.561 | 0.491 | 0.524 | +7.0 | +2.6% | [-22.1%, +33.8%] | 0.397 | 1.0 |
| eliminated_starter_under | 222 | 0.527 | 0.502 | 0.535 | +2.5 | -5.3% | [-18.5%, +8.5%] | 0.783 | 1.0 |
| eliminated_backup_over | 97 | 0.412 | 0.494 | 0.527 | -8.2 | -24.7% | [-46.1%, -2.4%] | 0.986 | 1.0 |
| alive_starter_under | 173 | 0.543 | 0.508 | 0.542 | +3.5 | -2.2% | [-14.2%, +9.6%] | 0.644 | 1.0 |
| alive_backup_over | 105 | 0.514 | 0.493 | 0.526 | +2.2 | -5.7% | [-21.4%, +8.7%] | 0.784 | 1.0 |
| late_rest_starter_under | 13 | 0.385 | 0.498 | 0.531 | -11.3 | -31.9% | [-100%, +27.9%] | 1.0 | 1.0 |
| late_rest_backup_over | 7 | 0.286 | 0.508 | 0.542 | -22.2 | -53.1% | [-100%, +23.5%] | 1.0 | 1.0 |

No look is BH-significant (min q_ROI = 1.0; min q_hit_fair = 0.75). The core `seed_locked` class has only 6 starter/backup side-rows total (registered looks n=2 and n=1); historical books de-list resting starters or list only backups/other (4 legs: Nelson Agholor, Tyler Huntley, Puka Nacua x2).

**Price-matched placebo** (permute lock/rest label within market x price-bin strata, 1,000 perms): clinched_not_locked starter-under diff +4.8 pp, perm p=0.36; backup-over +7.3 pp, p=0.34; eliminated backup-over -14.0 pp, p=0.035 (opposite sign, nominal only, not a positive edge); late-rest cells p=0.16 / 0.42. No positive placebo-significant cell.

## 4. Walk-forward models and dual baseline

Platt-calibrated OOS probabilities (no raw probabilities). B1 = real-vig consensus close fair; B1 ask shown for fee context; B2 = Kalshi mid unavailable historically (no NFL prop rows in quote_time_log; ladder snapshot 2026 W16 only; 0 settled KXNFL outcomes).

| Model | OOS W17-18 n | Brier model | Brier B1 fair | Brier B1 ask | Skill vs B1 fair | Skill vs B1 ask | AUC |
|---|---:|---:|---:|---:|---:|---:|---:|
| Logistic GLM | 691 | 0.24992 | 0.24697 | 0.25071 | -1.19% | +0.32% | 0.552 |
| LightGBM | 691 | 0.25063 | 0.24697 | 0.25071 | -1.48% | +0.03% | 0.524 |
| NB2 count (Poisson mean) | 691 | 0.24864 | 0.24697 | 0.25071 | -0.68% | +0.83% | 0.548 |

All-legs OOS (n=7,744): skill vs B1 fair is -1.39% (GLM), -1.44% (LightGBM), -1.50% (NB); skill vs B1 ask is negative for all three. Models do not beat the market close.

OOS strategy looks on W17-18 (hypothesis sides, nothing_to_play, price band): 9 looks across 3 models x 3 strategies; no BH-significant look (min q=0.58). Best cell: LightGBM edge>5c n=30, ROI +24.5%, game CI [-6.8%, +57.0%], q=0.58 (insufficient/wide); GLM hypothesis any-edge n=89, ROI -8.3%, CI [-25.5%, +8.8%], q=0.94.

**Frozen evaluator + blind gate (canonical OOS hypothesis slice, n=453 rows, 40 games, 11 dates):** hit 53.42%, Brier model 0.25109 vs market ask 0.24476 (skill -2.58%), pre-fee ROI +0.13%, post-fee ROI **-3.58%**, game-cluster 95% CI [-11.97%, +4.99%], one-sided p=0.788. Blind recompute result: **REPRO_OK_NO_EDGE**, split status CLEAN, promotion_edge FAIL. Three discard rows logged to `research/freebuff_runs/experiment_log.jsonl` (oos_hyp_side_glm / lgbm / nb).

## 5. Live 2026 week 17/18 context

- Actual schedule on disk: W17 slate 2026-12-31 to 2027-01-04 (16 games); W18 slate 2027-01-10 (16 games). This differs from the prompt assumption of Dec 27-28 and Jan 2-3.
- 2026 W17 pre-kickoff lock classes (as of 2026-12-28): 9 clinched_not_locked, 16 eliminated, 7 alive, 0 seed_locked. Clinched-not-locked teams: BUF, DEN, JAX, CAR, CHI, DET, MIN, SEA, SF.
- 2026 W18 lock classes are provisional because W17 games are unplayed: 3 seed_locked (BUF, CIN, SF), 9 clinched_not_locked, 17 eliminated, 3 alive.
- No Kalshi NFL prop asks on disk for 2026 W17/W18; live ladder snapshot is W16 only.

## 6. Verdict, missing leg class, next branch

- **Verdict:** NO EDGE. The snap-share/stat shock is real for seed-locked starters, but the tradable prop-leg mispricing is not certified.
- **Which leg class misses:** the core **seed_locked starter-under / backup-over in W17-18, especially late rest news**. It misses because (1) historical real-vig consensus has only 4 seed_locked prop legs (books pull starter lines); (2) no Kalshi NFL prop asks exist on disk for any W17-18; (3) the testable `clinched_not_locked` cells are not BH or placebo significant; (4) backup role does not absorb the snaps (deep-depth "other" does, +15.4 pp vs backup +3.2 pp); (5) the injury-report "rest" flag is practice rest, not game-day inactive, so late-rest starter snap share stays near 0.64.
- **Next branch:** capture live W17/W18 Kalshi NFL prop ladders (KXNFLRECYDS/KXNFLREC/KXNFLRSHYDS) plus official game-day inactive/Out rest news for 2026 W17 and W18; pre-register seed_locked starter-under / backup-over and deep-depth alt-line YES. Alternative: test team-level locked-seed lines (spread/total) where real asks exist, because player-prop markets already de-list resting starters.
- **Bet Placer pre-check:** not deployed (NO EDGE). Required flags if a future live replay proves an edge: `lock_state.seed_locked==True` or `nothing_to_play==True`, plus `late_rest_news==1` using game-day inactive/Out status, not practice "rest".

## 7. Guardrails and artifacts

- Read-only inputs; no SQLite opened by the study script; no bets/RFQs/trading APIs/secrets; no git commit/push; ET slate dates; no synthetic-ask (`translated_main_fair`) rows; no maker-claim (taker/consensus only).
- Agent37 Tier 2 offload used for all heavy compute (main script, models, bootstraps); local Python only lightweight formatting and harness gates.
- Disk hygiene: raw OOS prediction parquet dumps, Agent37 payload copies, and intermediate study parquet inputs deleted after eval (NO EDGE; no winner raw dumps kept). Compact eval JSONs and scripts kept. Shared feature-mart inputs untouched. No existing git-tracked report overwritten (target reports were untracked).
- Artifacts: `research/freebuff_runs/fbq-ac1228-5_nfl_locked_seed_starter_rest_shock.py`, `research/freebuff_runs/fbq-ac1228-5_nfl_locked_seed_starter_rest_shock.json`, `research/freebuff_runs/fbq-ac1228-5_nfl_locked_seed_starter_rest_shock.md`, `research/freebuff_runs/fbq_ac1228_5_work/evals/eval_glm.json`, `research/freebuff_runs/fbq_ac1228_5_work/evals/eval_lgbm.json`, `research/freebuff_runs/fbq_ac1228_5_work/evals/eval_nb.json`, `research/freebuff_runs/fbq_ac1228_5_work/evals/blind_result.json`, `research/freebuff_runs/fbq_ac1228_5_work/evals/blind_claims.json`, `research/freebuff_runs/experiment_log.jsonl`.
