# FBQ-922 — Frozen k=3/6/9 mid-band builder on canonical Design B holdout

Research only. No bets, no RFQs, no trading API calls, no DB writes, no live/model changes, no git push. Read-only shared inputs; new files only inside `research/freebuff_runs/`. ET slate dates (`game_start_utc` -> America/New_York). Generated: 2026-12-29T05:11:33Z.

## Verdict — NO EDGE

- **Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Confidence: high that the frozen builder has no positive fee-adjusted ROI on the Design B holdout (18 OOS ET dates >= 15, all price-matched cells negative); high that it is a ticket ordering, not a predictive edge.
- **Strongest counterargument first:** All Design B OOS tickets lose money after exact taker fees at real asks; the frozen builder only orders legs inside the 35-65c mid-band with distinct games and does not predict outcomes, so ROI stays negative and p_model (Kalshi mid product) cannot beat Kalshi mid on Brier/log-loss; any drag advantage vs the all-band placebo does not turn ROI positive.
- **Design B holdout gate:** Design B pooled OOS = 18 ET dates (>=15: True), 48,031 canonical legs, 3 folds, each date OOS exactly once

## 1. Data audit and guardrails

- **F3 real-Kalshi settled panel:** `research/model_continuous/quote_time_log/log/*.parquet`, latest pregame snapshot per ticker+side (`min minutes_to_tip`), `pregame=true`, `ask_valid=true`, `minutes_to_tip>0`; `game_start_utc` converted to America/New_York ET `slate_date`; settled by `research/forward_tracker/results.jsonl` (`yes`/`no` only); core sports. **67,455 settled side-legs / 33,736 settled tickers (67,455 raw latest pregame rows) / 22 ET dates (2026-12-03..2026-12-27)**; sports {'NBA': 33131, 'NCAAB': 29166, 'NHL': 5158}. F3 coverage gate (>=15 dates and >=23k legs): **True**.
- **Canonical universe (FBQ-911 filters: spread<=0.05, ask 0.05..0.97):** 59,553 side-legs / 22 ET dates. **Design B pooled OOS:** 48,031 side-legs / **18 ET dates** / 737 games (2026-12-07..2026-12-27); dates >= 15 gate: **True**; sports {'NBA': 27455, 'NCAAB': 16914, 'NHL': 3662}.
- **Historical real-vig panel:** `research/runpod_gpu/batch03_build/data/fs_parlay_legs.parquet`, `price_source==consensus_main` only (NBA; `translated_main_fair` used = 0): **146,287 legs / 472 dates / seasons {'2024-25': 50028, '2023-24': 49163, '2025-26': 47096}**; mid 35-65c rows 138,993.
- **Guardrails:** exact taker fee `ceil(7*A*(1-A)*100)/100` per ticket; spread <= 0.05; ask in [0.05,0.97]; DNP/void excluded (settled yes/no only); ET slate-date joins only; no naive independent product used as an SGP *price* baseline; no nth-root smear; **no maker-ROI claim** so no maker simulator / SQLite needed; no `translated_main_fair`; no bets/APIs/secrets; no existing git-tracked report overwritten.

## 2. Frozen FBQ-880 builder rule and Design B split (no refit)

Rule as written: for target 10x -> k=3, 100x -> k=6, 1000x -> k=9 legs; each leg ask in [0.35, 0.65); one leg per game (distinct games) and distinct entities; sampled within each ET date; ticket outcome = all legs hit; exact ticket fee `ceil(7*A*(1-A)*100)/100`; stake fraction f=1% for log-growth (`E[log(1+f*roi)]`); ROI = `(hit - C)/C`, C=A+fee. The frozen rule is uniform sampling of mid-band distinct-game tickets; the placebo is the parent price-matched random-mix ticket (all ask bands, distinct games/entities, k chosen per date to match frozen product ask within 0.25 log units).

**Design B folds (FBQ-911 canonical):**

| fold | train | test | test legs | test dates | test date range |
|---|---|---|---|---|---|
| 1 | 2026-12-03..2026-12-06 | 2026-12-07..2026-12-13 | 19179 | 7 | 2026-12-07..2026-12-13 |
| 2 | 2026-12-03..2026-12-13 | 2026-12-14..2026-12-19 | 11173 | 5 | 2026-12-14..2026-12-19 |
| 3 | 2026-12-03..2026-12-19 | 2026-12-21..2026-12-27 | 17679 | 6 | 2026-12-21..2026-12-27 |

## 3. Design B holdout evaluation

**Pooled OOS analytic band-mean cells (each ET date OOS exactly once):**

| target | k | mid legs | dates | A | fee | drag $ | drag/$ | drag/L | ROI | log-growth(1%) | ROI CI(date) | p_date |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10x | 3 | 3,576 | 18 | 0.1082 | 0.0100 | 0.01510 | 0.12777 | 0.00707 | -12.78% | -0.16% | -19.14%..-7.51% | 0.0009 |
| 100x | 6 | 3,576 | 18 | 0.0117 | 0.0100 | 0.01108 | 0.51031 | 0.00289 | -51.03% | -0.60% | -58.83%..-43.99% | 0.0000 |
| 1000x | 9 | 3,576 | 18 | 0.0013 | 0.0100 | 0.01017 | 0.90272 | 0.00227 | -90.27% | -0.93% | -92.70%..-87.82% | 0.0000 |

**Pooled OOS empirical frozen tickets vs price-matched random-mix placebo:**

| target | k | n tickets | dates | A frozen / placebo | ROI frozen | ROI placebo | drag/$ frozen | drag/$ placebo | ROI diff | ROI diff CI | p |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 10x | 3 | 2700 | 18 | 0.1073 / 0.1023 | -22.27% | -22.58% | 0.18433 | 0.21515 | +0.31% | [-0.1445, 0.1552] | 0.9400 |
| 100x | 6 | 2550 | 17 | 0.0118 / 0.0105 | -51.63% | -50.30% | 0.51397 | 0.48381 | -1.33% | [-0.3051, 0.2568] | 0.9800 |
| 1000x | 9 | 2550 | 17 | 0.0013 / 0.0011 | -93.49% | -92.81% | 0.93070 | 0.92934 | -0.68% | [-0.1452, 0.1021] | 0.8067 |

**Pooled OOS ticket calibration vs placebo (mean hit, Brier(A), Brier(mid), ECE(A)):**

| target | k | hit frozen | A frozen | hit placebo | A placebo | BrierA frozen | BrierA placebo | BrierMid frozen | BrierMid placebo | ECE frozen | ECE placebo |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 10x | 3 | 0.0963 | 0.1073 | 0.0881 | 0.1023 | 0.08482 | 0.08007 | 0.08476 | 0.07990 | 0.0129 | 0.0142 |
| 100x | 6 | 0.0106 | 0.0118 | 0.0106 | 0.0105 | 0.01049 | 0.01046 | 0.01048 | n/a | 0.0012 | 0.0001 |
| 1000x | 9 | 0.0008 | 0.0013 | 0.0008 | 0.0011 | 0.00078 | 0.00078 | 0.00078 | n/a | 0.0005 | 0.0003 |

**Per-fold frozen vs placebo cells (target, n, ROI frozen / placebo, ROI diff):**

| fold | target | k | n frozen | A frozen / placebo | ROI frozen | ROI placebo | ROI diff | p |
|---|---|---|---|---|---|---|---|---|
| 1 | 10x | 3 | 1050 | 0.1121 / 0.1067 | -27.76% | -20.41% | -7.35% | 0.5267 |
| 1 | 100x | 6 | 1050 | 0.0128 / 0.0115 | -34.98% | -36.36% | +1.38% | 0.9933 |
| 1 | 1000x | 9 | 1050 | 0.0015 / 0.0013 | -100.00% | -91.36% | -8.64% | 0.6267 |
| 2 | 10x | 3 | 750 | 0.1066 / 0.1024 | -12.50% | -31.09% | +18.59% | 0.0400 |
| 2 | 100x | 6 | 750 | 0.0115 / 0.0104 | -64.45% | -61.91% | -2.54% | 0.9467 |
| 2 | 1000x | 9 | 750 | 0.0012 / 0.0010 | -89.73% | -87.65% | -2.07% | 0.9133 |
| 3 | 10x | 3 | 900 | 0.1024 / 0.0972 | -24.00% | -18.02% | -5.97% | 0.7800 |
| 3 | 100x | 6 | 750 | 0.0107 / 0.0093 | -62.13% | -58.20% | -3.93% | 0.8400 |
| 3 | 1000x | 9 | 750 | 0.0011 / 0.0009 | -88.13% | -100.00% | +11.87% | 0.6800 |

## 4. Historical real-vig NBA season walk-forward (consensus_main, 2023-24..2025-26)

WF test seasons are 2024-25 (train 2023-24) and 2025-26 (train 2023-24..2024-25); 2023-24 is pre-WF reference. Rule frozen (no refit). Historical max distinct games per date is 6, so k=9 is not evaluable and k=6 covers only 1-2 dates per season; k=3 is the evaluable ticket cell.

| season | target | k | mid dates | analytic ROI | n frozen | ROI frozen | n placebo | ROI placebo | ROI diff | p diff | BrierA frozen | BrierA placebo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2023-24 | 10x | 3 | 152 | -23.62% | 8500 | -26.84% | 8500 | -26.41% | -0.43% | 0.9933 | 0.10397 | 0.10508 |
| 2023-24 | 100x | 6 | 152 | -54.45% | 100 | -16.61% | 100 | -68.47% | +51.86% | n/a | 0.02887 | 0.01003 |
| 2023-24 | 1000x | 9 | 152 | -86.85% | 0 | n/a | 0 | n/a | n/a | n/a | n/a | n/a |
| 2024-25 | 10x | 3 | 161 | -23.47% | 9000 | -27.37% | 9000 | -26.22% | -1.15% | 0.6533 | 0.10309 | 0.10461 |
| 2024-25 | 100x | 6 | 161 | -54.30% | 200 | -49.68% | 200 | -83.38% | +33.70% | n/a | 0.01488 | 0.00526 |
| 2024-25 | 1000x | 9 | 161 | -86.81% | 0 | n/a | 0 | n/a | n/a | n/a | n/a | n/a |
| 2025-26 | 10x | 3 | 159 | -23.39% | 8900 | -26.79% | 8900 | -22.98% | -3.81% | 0.2267 | 0.10344 | 0.10815 |
| 2025-26 | 100x | 6 | 159 | -54.21% | 0 | n/a | 0 | n/a | n/a | n/a | n/a | n/a |
| 2025-26 | 1000x | 9 | 159 | -86.77% | 0 | n/a | 0 | n/a | n/a | n/a | n/a | n/a |

## 5. Feature discovery (new candidate variables, strict WF OOS + BH/Holm)

**Candidate variables tested: 10 total; 4 NEW in FBQ-922 (team_strength_adj_margin_form_5, nba_player_minutes_trend_3v10, nba_player_pts_per_min_form_3v10, team_injury_out_count_7d), plus 6 reused from FBQ-905.**
- `signed_ask_drift` [reused]: nonnull 63,933/67,455 (94.8%); mean -0.0716, p10 -0.1700, p90 0.0100.
- `team_rest_days` [reused]: nonnull 38,253/67,455 (56.7%); mean 2.2887, p10 1.0000, p90 4.0000.
- `team_b2b` [reused]: nonnull 38,253/67,455 (56.7%); mean 0.2297, p10 0.0000, p90 1.0000.
- `team_starter_min_share_5` [reused]: nonnull 34,287/67,455 (50.8%); mean 0.6258, p10 0.5640, p90 0.6756.
- `team_margin_form_5` [reused]: nonnull 38,253/67,455 (56.7%); mean 0.0449, p10 -9.0000, p90 7.4000.
- `nhl_pts_per_min_form` [reused]: nonnull 5,078/67,455 (7.5%); mean -0.0001, p10 -0.0275, p90 0.0284.
- `team_strength_adj_margin_form_5` [NEW]: nonnull 35,239/67,455 (52.2%); mean 0.2646, p10 -8.2800, p90 9.6400.
- `nba_player_minutes_trend_3v10` [NEW]: nonnull 31,863/67,455 (47.2%); mean 0.3720, p10 -2.7917, p90 3.6667.
- `nba_player_pts_per_min_form_3v10` [NEW]: nonnull 31,863/67,455 (47.2%); mean 0.0012, p10 -0.1098, p90 0.1151.
- `team_injury_out_count_7d` [NEW]: nonnull 34,047/67,455 (50.5%); mean 4.6613, p10 1.0000, p90 9.0000.
- New definitions: `team_strength_adj_margin_form_5` = trailing-5 mean (team game margin - opponent trailing-5 mean margin before that game) across NBA/NHL games strictly prior ET date; `nba_player_minutes_trend_3v10` = NBA player trailing-3 minus trailing-10 mean minutes (surname+team key, strictly prior ET date); `nba_player_pts_per_min_form_3v10` = NBA player trailing-3 minus trailing-10 points per minute (same key); `team_injury_out_count_7d` = distinct NBA players listed Out for the team in the prior 7 ET days (strictly prior, injury snapshots).
- Reused FBQ-905 definitions: `signed_ask_drift`, `team_rest_days`, `team_b2b`, `team_starter_min_share_5`, `team_margin_form_5`, `nhl_pts_per_min_form`.

**Feature tests (strict chronological WF on the 18-date Design B OOS window; expanding = train all prior dates, design_b_fixed = train to each date's fold train_end):**

| scheme | feature | sample | metric | n | dates | mean delta | t_date | p | BH q | Holm p |
|---|---|---|---|---|---|---|---|---|---|---|
| expanding | team_strength_adj_margin_form_5 | all | logloss_vs_recal | 28188 | 15 | 0.00000 | 2.30 | 0.0370 | 0.1908 | 1.0000 |
| expanding | team_b2b | all | brier_vs_recal | 31081 | 16 | 0.00000 | 2.02 | 0.0617 | 0.2902 | 1.0000 |
| design_b_fixed | team_injury_out_count_7d | mid | brier_vs_recal | 1257 | 16 | -0.00001 | -1.85 | 0.0837 | 0.3662 | 1.0000 |
| design_b_fixed | team_injury_out_count_7d | mid | logloss_vs_recal | 1257 | 16 | -0.00001 | -1.85 | 0.0845 | 0.3662 | 1.0000 |
| design_b_fixed | team_strength_adj_margin_form_5 | all | logloss_vs_recal | 28188 | 15 | 0.00000 | 1.85 | 0.0859 | 0.3662 | 1.0000 |
| expanding | team_strength_adj_margin_form_5 | high | logloss_vs_recal | 6285 | 15 | 0.00001 | 1.80 | 0.0937 | 0.3935 | 1.0000 |
| design_b_fixed | team_margin_form_5 | high | logloss_vs_recal | 6924 | 16 | 0.00001 | 1.78 | 0.0960 | 0.3973 | 1.0000 |
| expanding | team_injury_out_count_7d | mid | logloss_vs_recal | 1257 | 16 | -0.00002 | -1.69 | 0.1119 | 0.4431 | 1.0000 |
| expanding | team_injury_out_count_7d | mid | brier_vs_recal | 1257 | 16 | -0.00001 | -1.69 | 0.1125 | 0.4431 | 1.0000 |
| design_b_fixed | team_rest_days | all | brier_vs_recal | 31081 | 16 | 0.00000 | 1.68 | 0.1136 | 0.4431 | 1.0000 |
| expanding | team_strength_adj_margin_form_5 | high | brier_vs_recal | 6285 | 15 | 0.00000 | 1.66 | 0.1201 | 0.4553 | 1.0000 |
| design_b_fixed | team_margin_form_5 | all | logloss_vs_recal | 31081 | 16 | 0.00000 | 1.62 | 0.1263 | 0.4725 | 1.0000 |
| design_b_fixed | team_strength_adj_margin_form_5 | high | logloss_vs_recal | 6285 | 15 | 0.00001 | 1.59 | 0.1351 | 0.4916 | 1.0000 |
| expanding | nhl_pts_per_min_form | mid | brier_vs_recal | 173 | 12 | 0.00001 | 1.59 | 0.1407 | 0.5053 | 1.0000 |
| expanding | nhl_pts_per_min_form | mid | logloss_vs_recal | 173 | 12 | 0.00003 | 1.57 | 0.1454 | 0.5133 | 1.0000 |

**Feature-selection single-leg ROI tests (top-quartile feature vs price-matched placebo):**

| scheme | feature | band | n | dates | selected ROI | placebo ROI | p | BH q | Holm p |
|---|---|---|---|---|---|---|---|---|---|
| expanding | signed_ask_drift | mid | 1118 | 17 | -2.80% | -8.03% | 0.1067 | 0.4346 | 1.0000 |
| expanding | signed_ask_drift | high | 4294 | 17 | -1.34% | -1.99% | 0.1933 | 0.5843 | 1.0000 |
| expanding | team_rest_days | mid | 400 | 10 | -14.19% | -12.93% | 0.8200 | 0.9484 | 1.0000 |
| expanding | team_rest_days | high | 1532 | 11 | -1.31% | -1.94% | 0.4667 | 0.8777 | 1.0000 |
| expanding | team_b2b | mid | 1242 | 15 | -7.45% | -8.79% | 0.7333 | 0.9183 | 1.0000 |
| expanding | team_b2b | high | 6924 | 16 | -1.76% | -2.01% | 0.5533 | 0.8946 | 1.0000 |
| expanding | team_starter_min_share_5 | mid | 214 | 13 | -11.04% | -8.60% | 0.6867 | 0.9142 | 1.0000 |
| expanding | team_starter_min_share_5 | high | 1475 | 15 | -3.37% | -1.92% | 0.1200 | 0.4553 | 1.0000 |
| expanding | team_margin_form_5 | mid | 437 | 15 | -7.12% | -7.34% | 0.9933 | 0.9970 | 1.0000 |
| expanding | team_margin_form_5 | high | 2181 | 16 | -1.67% | -2.05% | 0.5800 | 0.8946 | 1.0000 |
| expanding | nhl_pts_per_min_form | mid | 51 | 11 | -20.37% | -12.06% | 0.5933 | 0.8999 | 1.0000 |
| expanding | nhl_pts_per_min_form | high | 214 | 12 | -0.85% | -1.72% | 0.7000 | 0.9142 | 1.0000 |
| expanding | team_strength_adj_margin_form_5 | mid | 372 | 15 | -3.85% | -8.22% | 0.4667 | 0.8777 | 1.0000 |
| expanding | team_strength_adj_margin_form_5 | high | 1990 | 15 | -1.84% | -1.94% | 0.9333 | 0.9838 | 1.0000 |
| expanding | nba_player_minutes_trend_3v10 | mid | 330 | 14 | -3.86% | -5.99% | 0.6933 | 0.9142 | 1.0000 |
| expanding | nba_player_minutes_trend_3v10 | high | 1614 | 15 | -2.57% | -2.07% | 0.5800 | 0.8946 | 1.0000 |
| expanding | nba_player_pts_per_min_form_3v10 | mid | 354 | 15 | -2.83% | -6.33% | 0.5133 | 0.8861 | 1.0000 |
| expanding | nba_player_pts_per_min_form_3v10 | high | 1656 | 15 | -2.33% | -1.96% | 0.6400 | 0.9142 | 1.0000 |
| expanding | team_injury_out_count_7d | mid | 423 | 14 | -3.80% | -6.56% | 0.5800 | 0.8946 | 1.0000 |
| expanding | team_injury_out_count_7d | high | 1936 | 15 | -1.65% | -2.18% | 0.5333 | 0.8861 | 1.0000 |
| design_b_fixed | signed_ask_drift | mid | 1120 | 17 | -3.09% | -8.05% | 0.1333 | 0.4916 | 1.0000 |
| design_b_fixed | signed_ask_drift | high | 4476 | 17 | -1.11% | -2.06% | 0.0533 | 0.2647 | 1.0000 |
| design_b_fixed | team_rest_days | mid | 428 | 12 | -12.85% | -11.54% | 0.7800 | 0.9381 | 1.0000 |
| design_b_fixed | team_rest_days | high | 2045 | 12 | -0.94% | -1.87% | 0.2533 | 0.6780 | 1.0000 |
| design_b_fixed | team_b2b | mid | 1433 | 16 | -7.52% | -8.24% | 0.8200 | 0.9484 | 1.0000 |
| design_b_fixed | team_b2b | high | 6924 | 16 | -1.76% | -2.03% | 0.5000 | 0.8861 | 1.0000 |
| design_b_fixed | team_starter_min_share_5 | mid | 196 | 12 | -12.29% | -9.20% | 0.6867 | 0.9142 | 1.0000 |
| design_b_fixed | team_starter_min_share_5 | high | 1475 | 15 | -3.37% | -2.00% | 0.1467 | 0.5133 | 1.0000 |
| design_b_fixed | team_margin_form_5 | mid | 385 | 15 | -5.32% | -6.49% | 0.8467 | 0.9535 | 1.0000 |
| design_b_fixed | team_margin_form_5 | high | 2222 | 16 | -1.55% | -2.02% | 0.5333 | 0.8861 | 1.0000 |
| design_b_fixed | nhl_pts_per_min_form | mid | 56 | 11 | -17.97% | -10.62% | 0.6133 | 0.9102 | 1.0000 |
| design_b_fixed | nhl_pts_per_min_form | high | 214 | 12 | -0.90% | -1.79% | 0.7267 | 0.9153 | 1.0000 |
| design_b_fixed | team_strength_adj_margin_form_5 | mid | 373 | 15 | -4.12% | -8.06% | 0.5133 | 0.8861 | 1.0000 |
| design_b_fixed | team_strength_adj_margin_form_5 | high | 2081 | 15 | -1.79% | -1.95% | 0.8600 | 0.9604 | 1.0000 |
| design_b_fixed | nba_player_minutes_trend_3v10 | mid | 333 | 14 | -5.35% | -5.76% | 0.9867 | 0.9970 | 1.0000 |
| design_b_fixed | nba_player_minutes_trend_3v10 | high | 1660 | 15 | -2.60% | -2.10% | 0.5533 | 0.8946 | 1.0000 |
| design_b_fixed | nba_player_pts_per_min_form_3v10 | mid | 377 | 15 | -2.69% | -7.02% | 0.4200 | 0.8497 | 1.0000 |
| design_b_fixed | nba_player_pts_per_min_form_3v10 | high | 1732 | 15 | -2.18% | -2.06% | 0.8333 | 0.9499 | 1.0000 |
| design_b_fixed | team_injury_out_count_7d | mid | 450 | 13 | -3.70% | -6.20% | 0.5867 | 0.8947 | 1.0000 |
| design_b_fixed | team_injury_out_count_7d | high | 1934 | 14 | -2.00% | -2.21% | 0.7067 | 0.9142 | 1.0000 |

## 6. Multiple-testing ledger and verdict logic

- **Ledger:** 275 tests (273 with finite p); global BH q<=0.05: **48**; global Holm: **37**; family-level BH q<=0.05: **52**; family-level Holm: **48**.
- Global BH significant tests (top 12 by q):
  - design_b_fold_vs_placebo | designB_fold1_M1000_dragL_minus_placebo (dragL): point 0.00028, p 0.00000, BH q 0.00000, Holm 0.00000
  - design_b_fold_vs_placebo | designB_fold2_M10_dragL_minus_placebo (dragL): point -0.01286, p 0.00000, BH q 0.00000, Holm 0.00000
  - design_b_fold_vs_placebo | designB_fold2_M10_brier_A_minus_placebo (brier_A): point 0.02174, p 0.00000, BH q 0.00000, Holm 0.00000
  - design_b_fold_vs_placebo | designB_fold3_M1000_brier_A_minus_placebo (brier_A): point 0.00133, p 0.00000, BH q 0.00000, Holm 0.00000
  - design_b_pooled_vs_placebo | designB_pooled_M10_feehsL_minus_placebo (feehsL): point -0.00114, p 0.00000, BH q 0.00000, Holm 0.00000
  - design_b_pooled_vs_placebo | designB_pooled_M100_feehsL_minus_placebo (feehsL): point -0.00018, p 0.00000, BH q 0.00000, Holm 0.00000
  - historical_analytic | hist_2024-25_M1000_analytic_roi (roi): point -0.86807, p 0.00000, BH q 0.00000, Holm 0.00000
  - historical_analytic | hist_2025-26_M1000_analytic_roi (roi): point -0.86769, p 0.00000, BH q 0.00000, Holm 0.00000
  - historical_analytic | hist_2023-24_M1000_analytic_roi (roi): point -0.86851, p 0.00000, BH q 0.00000, Holm 0.00000
  - historical_analytic | hist_2024-25_M100_analytic_roi (roi): point -0.54304, p 0.00000, BH q 0.00000, Holm 0.00000
  - historical_analytic | hist_2025-26_M100_analytic_roi (roi): point -0.54208, p 0.00000, BH q 0.00000, Holm 0.00000
  - historical_analytic | hist_2023-24_M100_analytic_roi (roi): point -0.54452, p 0.00000, BH q 0.00000, Holm 0.00000
- **EDGE gate:** requires OOS fee-adjusted ROI > 0 with game- and ET-date-clustered 95% CI lower bound > 0, BH q<=0.05 and Holm, n>=50 bets over >=15 ET dates, and model beats B1_market_close and Kalshi mid on Brier/log-loss. Design B pooled OOS has 18 ET dates (>=15) and 2700 10x frozen tickets, but all ROI cells are negative and p_model equals the Kalshi mid product (no Brier/log-loss win); **EDGE=False**.
- **DEPLOYABLE FIX gate:** calibration/process win requires a pooled OOS frozen-vs-placebo improvement surviving multiplicity with CI lower > 0; **DEPLOYABLE_FIX=False**.

## 7. Why it missed / next branches

- **Why NO EDGE:** the builder is a construction/ordering rule, not a predictive model. Every Design B pooled OOS cell has negative fee-adjusted ticket ROI; ticket hit rates track the product ask closely, and the exact fee plus overpay at real asks exceeds any edge. The frozen builder matches or only weakly improves on the price-matched random-mix placebo on drag, and no improvement survives global BH/Holm with a game/date-clustered CI lower > 0.
- **Next branch 1:** Stop optimizing drag: build and WF-test a predictive calibration/selection model (new box/PBP/injury features) against Kalshi mid and B1 close with game+ET-date cluster CIs and global BH/Holm.
- **Next branch 2:** Evaluate the same frozen mid-band builder under a fill-conditional maker simulation once a usable shadow quote panel is available, pricing in maker adverse selection rather than taker asks.

## 8. Evaluation gates, artifacts and hygiene

- frozen_evaluator + blind_recompute on Design B pooled frozen OOS tickets: ran=True frozen_rc=0 blind_rc=0; metrics={"n": 7800, "hit_rate": 0.03705128205128205, "brier": 0.03302359690173018, "log_loss": 0.12675638993266033, "brier_model": 0.03302359690173018, "brier_market": 0.03304533051765267, "brier_skill_vs_market": 0.0006576909833260203, "ece_10bin": 0.002900670583832118, "roi_pre_fee": -0.10595500988225777, "roi_post_fee": -0.2831807065984646, "p_value_roi_post_fee_le0": 1.0}
- OOS predictions kept: **False** (`/workspace/master-betting/research/freebuff_runs/fbq922_strat_min_leg_midband_builder_design_b_holdout_preds.csv` only if verdict is EDGE or DEPLOYABLE FIX; verdict is NO EDGE).
- Intermediate work directory and temporary evaluator files deleted; no shared input parquet deleted; no git-tracked report overwritten; no git commit/push.
- Script: `/workspace/master-betting/research/freebuff_runs/fbq922_strat_min_leg_midband_builder_design_b_holdout.py`; metrics: `/workspace/master-betting/research/freebuff_runs/fbq922_strat_min_leg_midband_builder_design_b_holdout.json`; report: `/workspace/master-betting/research/freebuff_runs/fbq922_strat_min_leg_midband_builder_design_b_holdout.md`.
