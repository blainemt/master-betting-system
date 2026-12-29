# FBQ-905 — Frozen minimal-leg mid-band builder (k=3/6/9, 35-65c, distinct games) late-window holdout

Research only. No bets, no RFQs, no trading API calls, no DB writes, no live/model changes, no git push. Read-only shared inputs; new files only inside `research/freebuff_runs/`. ET slate dates (`game_start_utc` -> America/New_York). Generated: 2026-12-29T00:28:48Z.

## Verdict — INCONCLUSIVE

- **Verdict: INCONCLUSIVE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Confidence: high that the pre-registered fresh holdout is unevaluable today (0 settled ET dates after 2026-12-27, 0 unused earlier settled dates, need >=15); high that no positive-ROI edge exists in the supplementary F3 and historical real-vig cells (all negative fee-adjusted ROI).
- **Strongest counterargument first:** FBQ-880 already used all 22 settled ET dates, and results.jsonl has zero settled tickers for ET dates after 2026-12-27, so the pre-registered fresh holdout is empty (0/15 dates -> INCONCLUSIVE); drag minimization is only loss ordering, not edge, and the supplementary/historical evidence shows the frozen builder still loses money after exact fees and does not beat price-matched random-mix tickets.
- **Fresh holdout gate:** 0 settled ET dates after 2026-12-27 or unused earlier dates (post-cutoff settled dates: 0, unused earlier settled dates: 0); pre-registered <15 dates -> INCONCLUSIVE

## 1. Data audit and guardrails

- **F3 real-Kalshi settled panel:** `research/model_continuous/quote_time_log/log/*.parquet`, latest pregame snapshot per ticker+side (`min minutes_to_tip`), `pregame=true`, `ask_valid=true`, `minutes_to_tip>0`; `game_start_utc` converted to America/New_York ET `slate_date`; settled by `research/forward_tracker/results.jsonl` (`yes`/`no` only); core sports. **67,455 settled side-legs / 33,736 settled tickers (151,751 raw latest pregame rows) / 22 ET dates (2026-12-03..2026-12-27)**; sports {'NBA': 33131, 'NCAAB': 29166, 'NHL': 5158}. F3 coverage gate (>=15 dates and >=23k legs): **True**.
- **Analysis universe (spread<=0.05, ask 0.05..0.99):** 60,654 side-legs; train 21,843 / 8 ET dates (2026-12-03..2026-12-10); test 38,811 / 14 ET dates (2026-12-11..2026-12-27); train/test game overlap = 0; Nov 28-29 rows = 0.
- **Fresh holdout verification (the pre-registered question):** ET dates after 2026-12-27 with settled rows = **0** ({'2026-12-28': {'rows': 4560, 'settled': 0}, '2026-12-29': {'rows': 3867, 'settled': 0}}); earlier ET dates not used by FBQ-880 (FBQ-880 used 22 dates, 2026-12-03..2026-12-27) = **0 settled** ({'2026-12-15': {'rows': 6, 'settled': 0}, '2026-12-20': {'rows': 30, 'settled': 0}, '2026-12-24': {'rows': 96, 'settled': 0}}); total fresh settled ET dates = **0** (< 15 gate). Because FBQ-880 used every settled ET date, no unseen settled ET date exists yet.
- **Historical real-vig panel:** `research/runpod_gpu/batch03_build/data/fs_parlay_legs.parquet`, `price_source==consensus_main` only (NBA; `translated_main_fair` used = 0): **146,287 legs / 472 dates / seasons {'2024-25': 50028, '2023-24': 49163, '2025-26': 47096}**; mid 35-65c rows 138,993.
- **Guardrails:** exact taker fee `ceil(7*A*(1-A)*100)/100` per ticket; spread <= 0.05 (F3); DNP/void excluded (settled yes/no only); ET slate-date joins only; no naive independent product used as an SGP *price* baseline (ticket outcomes evaluated from realized leg outcomes); no nth-root smear; **no maker-ROI claim** so no maker simulator / SQLite needed; no `translated_main_fair`; no bets/APIs/secrets; no existing git-tracked report overwritten.

## 2. Frozen FBQ-880 builder rule (no refit)

Rule as written: for target 10x -> k=3, 100x -> k=6, 1000x -> k=9 legs; each leg ask in [0.35, 0.65); one leg per game (distinct games) and distinct entities; sampled within each ET date; ticket outcome = all legs hit; exact ticket fee `ceil(7*A*(1-A)*100)/100`; stake fraction f=1% for log-growth (`E[log(1+f*roi)]`); ROI = `(hit - C)/C`, C=A+fee.

**Fresh holdout (dates > 2026-12-27 + unused earlier settled dates):** 0 settled ET dates after 2026-12-27 or unused earlier dates (post-cutoff settled dates: 0, unused earlier settled dates: 0); pre-registered <15 dates -> INCONCLUSIVE

**Supplementary F3 windows (NOT a fresh holdout: all 22 dates were used by FBQ-880) — analytic band-mean cells:**

| window | target | k | mid legs | dates | A | fee | ROI | log-growth(1%) | drag/L | ROI CI(date) | p_date |
|---|---|---|---|---|---|---|---|---|---|---|---|
| train | 10x | 3 | 1,424 | 8 | 0.1050 | 0.0100 | -13.93% | -0.17% | 0.00740 | -24.15%..-1.36% | 0.1948 |
| train | 100x | 6 | 1,424 | 8 | 0.0110 | 0.0100 | -53.41% | -0.62% | 0.00291 | -65.26%..-35.78% | 0.0017 |
| train | 1000x | 9 | 1,424 | 8 | 0.0012 | 0.0100 | -91.31% | -0.94% | 0.00227 | -94.36%..-86.16% | 0.0000 |
| test | 10x | 3 | 2,865 | 14 | 0.1082 | 0.0100 | -11.41% | -0.15% | 0.00632 | -16.89%..-6.94% | 0.0030 |
| test | 100x | 6 | 2,865 | 14 | 0.0117 | 0.0100 | -49.50% | -0.59% | 0.00280 | -56.28%..-43.85% | 0.0000 |
| test | 1000x | 9 | 2,865 | 14 | 0.0013 | 0.0100 | -89.81% | -0.93% | 0.00226 | -91.98%..-87.56% | 0.0000 |
| full | 10x | 3 | 4,289 | 22 | 0.1070 | 0.0100 | -12.35% | -0.16% | 0.00673 | -17.96%..-6.94% | 0.0021 |
| full | 100x | 6 | 4,289 | 22 | 0.0114 | 0.0100 | -50.98% | -0.60% | 0.00285 | -57.35%..-44.09% | 0.0000 |
| full | 1000x | 9 | 4,289 | 22 | 0.0012 | 0.0100 | -90.40% | -0.94% | 0.00226 | -92.36%..-87.92% | 0.0000 |

**Supplementary F3 windows — empirical frozen tickets vs price-matched random-mix placebo:**

| window | target | k | n tickets | dates | A frozen / placebo | ROI frozen | ROI placebo | log-growth frozen | log-growth placebo | ROI diff (frozen-placebo) | p |
|---|---|---|---|---|---|---|---|---|---|---|---|
| train | 10x | 3 | 1200 | 8 | 0.1062 / 0.0990 | -12.49% | -31.88% | -0.16% | -0.35% | +19.40% [0.0587, 0.3131] | 0.0067 |
| train | 100x | 6 | 1200 | 8 | 0.0115 / 0.0101 | -27.50% | -60.00% | -0.41% | -0.68% | +32.50% [-0.1337, 0.8042] | 0.1800 |
| train | 1000x | 9 | 1200 | 8 | 0.0012 / 0.0010 | -100.00% | -84.91% | -1.01% | -0.90% | -15.09% [-0.3036, 0.0] | 0.2133 |
| test | 10x | 3 | 2100 | 14 | 0.1078 / 0.1018 | -16.38% | -21.94% | -0.20% | -0.25% | +5.57% [-0.0382, 0.164] | 0.2800 |
| test | 100x | 6 | 1950 | 13 | 0.0114 / 0.0103 | -68.42% | -53.58% | -0.74% | -0.62% | -14.84% [-0.4671, 0.1401] | 0.4133 |
| test | 1000x | 9 | 1950 | 13 | 0.0012 / 0.0010 | -83.57% | -90.64% | -0.88% | -0.94% | +7.07% [-0.1008, 0.2648] | 0.5600 |
| full | 10x | 3 | 3300 | 22 | 0.1067 / 0.1011 | -20.34% | -22.54% | -0.24% | -0.26% | +2.20% [-0.0892, 0.1458] | 0.7400 |
| full | 100x | 6 | 3150 | 21 | 0.0115 / 0.0102 | -56.73% | -56.59% | -0.64% | -0.65% | -0.14% [-0.2152, 0.2052] | 0.9867 |
| full | 1000x | 9 | 3150 | 21 | 0.0012 / 0.0011 | -100.00% | -91.44% | -1.01% | -0.94% | -8.56% [-0.1715, 0.0] | 0.0867 |

**Ticket calibration vs placebo (mean hit, Brier(A), Brier(mid), ECE(A)):**

| window | target | k | hit frozen | A frozen | hit placebo | A placebo | BrierA frozen | BrierA placebo | BrierMid frozen | BrierMid placebo | ECE frozen | ECE placebo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| train | 10x | 3 | 0.1050 | 0.1062 | 0.0750 | 0.0990 | 0.09207 | 0.06969 | 0.09207 | 0.06910 | 0.0012 | 0.0240 |
| train | 100x | 6 | 0.0150 | 0.0115 | 0.0083 | 0.0101 | 0.01480 | 0.00826 | 0.01480 | 0.00825 | 0.0035 | 0.0018 |
| train | 1000x | 9 | 0.0000 | 0.0012 | 0.0017 | 0.0010 | 0.00000 | 0.00166 | 0.00000 | 0.00166 | 0.0012 | 0.0007 |
| test | 10x | 3 | 0.1010 | 0.1078 | 0.0881 | 0.1018 | 0.08938 | 0.08017 | 0.08937 | 0.07994 | 0.0069 | 0.0137 |
| test | 100x | 6 | 0.0077 | 0.0114 | 0.0097 | 0.0103 | 0.00762 | 0.00964 | 0.00761 | 0.00964 | 0.0038 | 0.0005 |
| test | 1000x | 9 | 0.0021 | 0.0012 | 0.0010 | 0.0010 | 0.00204 | 0.00102 | 0.00204 | 0.00102 | 0.0008 | 0.0000 |
| full | 10x | 3 | 0.0952 | 0.1067 | 0.0870 | 0.1011 | 0.08507 | 0.07927 | 0.08498 | 0.07902 | 0.0116 | 0.0142 |
| full | 100x | 6 | 0.0105 | 0.0115 | 0.0092 | 0.0102 | 0.01030 | 0.00911 | 0.01030 | 0.00911 | 0.0010 | 0.0010 |
| full | 1000x | 9 | 0.0000 | 0.0012 | 0.0010 | 0.0011 | 0.00000 | 0.00095 | 0.00000 | 0.00095 | 0.0012 | 0.0001 |

## 3. Historical real-vig NBA season walk-forward (consensus_main, 2023-24..2025-26)

WF test seasons are 2024-25 (train 2023-24) and 2025-26 (train 2023-24..2024-25); 2023-24 is shown as pre-WF reference. Rule frozen (no refit). Historical max distinct games per date is 6, so k=9 is not evaluable (0 dates) and k=6 only covers 1-2 dates per season (100-200 tickets, not evaluable); `mid dates` is all dates with mid-band legs, and `n frozen` reflects only dates with >=k distinct games. k=3 is the evaluable ticket cell.

| season | target | k | mid dates | analytic ROI | n frozen | ROI frozen | n placebo | ROI placebo | lg frozen | lg placebo | ROI diff | p diff | BrierA frozen | BrierA placebo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2023-24 | 10x | 3 | 152 | -23.62% | 8500 | -26.84% | 8500 | -26.41% | -0.29% | -0.28% | -0.43% | 0.9933 | 0.10397 | 0.10508 |
| 2023-24 | 100x | 6 | 152 | -54.45% | 100 | -16.61% | 100 | -68.47% | -0.26% | -0.73% | +51.86% | n/a | 0.02887 | 0.01003 |
| 2023-24 | 1000x | 9 | 152 | -86.85% | 0 | n/a | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| 2024-25 | 10x | 3 | 161 | -23.47% | 9000 | -27.37% | 9000 | -26.22% | -0.29% | -0.28% | -1.15% | 0.6533 | 0.10309 | 0.10461 |
| 2024-25 | 100x | 6 | 161 | -54.30% | 200 | -49.68% | 200 | -83.38% | -0.57% | -0.86% | +33.70% | n/a | 0.01488 | 0.00526 |
| 2024-25 | 1000x | 9 | 161 | -86.81% | 0 | n/a | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| 2025-26 | 10x | 3 | 159 | -23.39% | 8900 | -26.79% | 8900 | -22.98% | -0.29% | -0.25% | -3.81% | 0.2267 | 0.10344 | 0.10815 |
| 2025-26 | 100x | 6 | 159 | -54.21% | 0 | n/a | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| 2025-26 | 1000x | 9 | 159 | -86.77% | 0 | n/a | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a |

## 4. Feature discovery (new candidate variables, strict WF OOS + BH/Holm)

**New candidate variables (6 >= 2), built from local box/game/market tables (no leakage; strictly prior ET dates):**
- `signed_ask_drift`: nonnull 63,933/67,455 (94.8%); mean -0.0716, p10 -0.1700, p90 0.0100.
- `team_rest_days`: nonnull 38,253/67,455 (56.7%); mean 2.2887, p10 1.0000, p90 4.0000.
- `team_b2b`: nonnull 38,253/67,455 (56.7%); mean 0.2297, p10 0.0000, p90 1.0000.
- `team_starter_min_share_5`: nonnull 34,287/67,455 (50.8%); mean 0.6258, p10 0.5640, p90 0.6756.
- `team_margin_form_5`: nonnull 38,253/67,455 (56.7%); mean 0.0449, p10 -9.0000, p90 7.4000.
- `nhl_pts_per_min_form`: nonnull 5,078/67,455 (7.5%); mean -0.0001, p10 -0.0275, p90 0.0284.
- Definitions: `signed_ask_drift` = latest pregame ask - earliest pregame ask per ticker+side (nsnap>=2); `team_rest_days` = days since the team last played (NBA/NHL games, strictly prior ET date, cap 14); `team_b2b` = 1 if rest_days <= 1; `team_starter_min_share_5` = NBA trailing-5 mean share of team minutes played by starters; `team_margin_form_5` = NBA/NHL trailing-5 mean team scoring margin; `nhl_pts_per_min_form` = NHL player trailing-3 minus trailing-10 points/min (surname+team key).

**Feature tests (strict chronological WF on the 14-date 2026-12-11..12-27 test window; expanding = train all prior dates, fixed = train 2026-12-03..10):**

Formal calibration tests isolate the feature increment against a recalibrated `hit ~ logit(ask)` baseline (`brier_vs_recal`, `logloss_vs_recal`; delta < 0 beats baseline). Informational deltas vs raw ask/mid are also stored in the JSON. Table shows the 15 smallest formal p-values; none is a positive-ROI selection edge.
| scheme | feature | sample | metric | n | dates | mean delta | t_date | p | BH q | Holm p |
|---|---|---|---|---|---|---|---|---|---|---|
| fixed | team_rest_days | mid | brier_vs_recal | 1088 | 12 | -0.00002 | -2.52 | 0.0284 | 0.1087 | 1.0000 |
| fixed | team_rest_days | mid | logloss_vs_recal | 1088 | 12 | -0.00004 | -2.41 | 0.0347 | 0.1279 | 1.0000 |
| fixed | team_rest_days | all | brier_vs_recal | 24900 | 12 | -0.00000 | -2.17 | 0.0531 | 0.1878 | 1.0000 |
| fixed | team_rest_days | all | logloss_vs_recal | 24900 | 12 | 0.00000 | 1.98 | 0.0730 | 0.2499 | 1.0000 |
| fixed | signed_ask_drift | mid | logloss_vs_recal | 2720 | 13 | -0.00024 | -1.93 | 0.0777 | 0.2600 | 1.0000 |
| fixed | signed_ask_drift | mid | brier_vs_recal | 2720 | 13 | -0.00011 | -1.83 | 0.0918 | 0.2835 | 1.0000 |
| expanding | signed_ask_drift | mid | logloss_vs_recal | 2720 | 13 | -0.00030 | -1.81 | 0.0955 | 0.2835 | 1.0000 |
| expanding | signed_ask_drift | high | logloss_vs_recal | 7839 | 13 | -0.00005 | -1.76 | 0.1036 | 0.3026 | 1.0000 |
| expanding | signed_ask_drift | mid | brier_vs_recal | 2720 | 13 | -0.00014 | -1.73 | 0.1088 | 0.3081 | 1.0000 |
| expanding | signed_ask_drift | high | brier_vs_recal | 7839 | 13 | -0.00001 | -1.70 | 0.1143 | 0.3187 | 1.0000 |
| fixed | team_b2b | high | logloss_vs_recal | 5570 | 12 | 0.00002 | 1.64 | 0.1284 | 0.3525 | 1.0000 |
| fixed | team_starter_min_share_5 | mid | brier_vs_recal | 970 | 12 | -0.00001 | -1.64 | 0.1303 | 0.3526 | 1.0000 |
| fixed | team_starter_min_share_5 | mid | logloss_vs_recal | 970 | 12 | -0.00002 | -1.62 | 0.1335 | 0.3560 | 1.0000 |
| fixed | team_starter_min_share_5 | all | logloss_vs_recal | 23026 | 12 | 0.00000 | 1.57 | 0.1450 | 0.3748 | 1.0000 |
| fixed | team_b2b | high | brier_vs_recal | 5570 | 12 | 0.00000 | 1.54 | 0.1528 | 0.3813 | 1.0000 |

**Feature-selection single-leg ROI tests (top-quartile feature vs price-matched placebo):**

| scheme | feature | band | n | dates | selected ROI | placebo ROI | p | BH q | Holm p |
|---|---|---|---|---|---|---|---|---|---|
| expanding | signed_ask_drift | mid | 939 | 13 | -0.93% | -7.19% | 0.0933 | 0.2835 | 1.0000 |
| expanding | signed_ask_drift | high | 3609 | 13 | -1.53% | -2.15% | 0.2667 | 0.4973 | 1.0000 |
| expanding | team_rest_days | mid | 160 | 6 | -11.86% | -10.85% | 0.9267 | 0.9579 | 1.0000 |
| expanding | team_rest_days | high | 889 | 7 | -1.71% | -2.34% | 0.5933 | 0.7581 | 1.0000 |
| expanding | team_b2b | mid | 897 | 11 | -4.42% | -6.74% | 0.5400 | 0.7253 | 1.0000 |
| expanding | team_b2b | high | 5570 | 12 | -1.88% | -2.26% | 0.3733 | 0.5724 | 1.0000 |
| expanding | team_starter_min_share_5 | mid | 176 | 10 | -7.16% | -7.84% | 0.9267 | 0.9579 | 1.0000 |
| expanding | team_starter_min_share_5 | high | 1144 | 11 | -3.68% | -2.08% | 0.1400 | 0.3680 | 1.0000 |
| expanding | team_margin_form_5 | mid | 361 | 12 | -4.03% | -5.77% | 0.7267 | 0.8202 | 1.0000 |
| expanding | team_margin_form_5 | high | 1876 | 12 | -1.80% | -2.25% | 0.6133 | 0.7783 | 1.0000 |
| expanding | nhl_pts_per_min_form | high | 134 | 8 | -1.55% | -2.74% | 0.6600 | 0.7937 | 1.0000 |
| fixed | signed_ask_drift | mid | 1005 | 13 | -0.59% | -7.15% | 0.0733 | 0.2499 | 1.0000 |
| fixed | signed_ask_drift | high | 4250 | 13 | -1.47% | -2.20% | 0.1467 | 0.3748 | 1.0000 |
| fixed | team_rest_days | mid | 60 | 4 | -23.77% | -15.56% | 0.5933 | 0.7581 | 1.0000 |
| fixed | team_rest_days | high | 302 | 4 | -0.53% | -2.07% | 0.4667 | 0.6619 | 1.0000 |
| fixed | team_b2b | mid | 1088 | 12 | -5.05% | -6.75% | 0.6200 | 0.7814 | 1.0000 |
| fixed | team_b2b | high | 5570 | 12 | -1.88% | -2.19% | 0.5067 | 0.7010 | 1.0000 |
| fixed | team_starter_min_share_5 | mid | 159 | 10 | -6.86% | -7.92% | 0.8800 | 0.9253 | 1.0000 |
| fixed | team_starter_min_share_5 | high | 1094 | 11 | -3.31% | -1.98% | 0.2133 | 0.4361 | 1.0000 |
| fixed | team_margin_form_5 | mid | 372 | 12 | -3.98% | -6.34% | 0.6467 | 0.7930 | 1.0000 |
| fixed | team_margin_form_5 | high | 2060 | 12 | -1.84% | -2.15% | 0.6733 | 0.7967 | 1.0000 |
| fixed | nhl_pts_per_min_form | mid | 33 | 7 | -12.45% | -6.26% | 0.7800 | 0.8442 | 1.0000 |
| fixed | nhl_pts_per_min_form | high | 133 | 8 | -1.68% | -1.99% | 0.8933 | 0.9339 | 1.0000 |

## 5. Multiple-testing ledger and verdict logic

- **Ledger:** 186 tests (184 with finite p); global BH q<=0.05: **46**; global Holm: **37**; family-level BH q<=0.05: **46**; family-level Holm: **45**.
- Global BH significant tests (top 12 by q):
  - frozen_f3_vs_placebo | f3_train_M10_log_growth_1pct_minus_placebo (log_growth_1pct): point 0.00187, p 0.00000, BH q 0.00000, Holm 0.00000
  - frozen_f3_vs_placebo | f3_train_M10_brier_A_minus_placebo (brier_A): point 0.02238, p 0.00000, BH q 0.00000, Holm 0.00000
  - historical_analytic | hist_2024-25_M1000_analytic_roi (roi): point -0.86807, p 0.00000, BH q 0.00000, Holm 0.00000
  - historical_analytic | hist_2025-26_M1000_analytic_roi (roi): point -0.86769, p 0.00000, BH q 0.00000, Holm 0.00000
  - historical_analytic | hist_2023-24_M1000_analytic_roi (roi): point -0.86851, p 0.00000, BH q 0.00000, Holm 0.00000
  - historical_analytic | hist_2024-25_M100_analytic_roi (roi): point -0.54304, p 0.00000, BH q 0.00000, Holm 0.00000
  - historical_analytic | hist_2025-26_M100_analytic_roi (roi): point -0.54208, p 0.00000, BH q 0.00000, Holm 0.00000
  - historical_analytic | hist_2023-24_M100_analytic_roi (roi): point -0.54452, p 0.00000, BH q 0.00000, Holm 0.00000
  - frozen_f3_empirical | f3_full_M1000_ticket_roi (roi): point -1.00000, p 0.00000, BH q 0.00000, Holm 0.00000
  - historical_analytic | hist_2024-25_M10_analytic_roi (roi): point -0.23470, p 0.00000, BH q 0.00000, Holm 0.00000
  - historical_analytic | hist_2025-26_M10_analytic_roi (roi): point -0.23386, p 0.00000, BH q 0.00000, Holm 0.00000
  - historical_analytic | hist_2023-24_M10_analytic_roi (roi): point -0.23617, p 0.00000, BH q 0.00000, Holm 0.00000
- **EDGE gate:** requires OOS fee-adjusted ROI > 0 with game- and ET-date-clustered 95% CI lower bound > 0, BH q<=0.05 and Holm, n>=50 bets over >=15 ET dates, and model beats B1_market_close and Kalshi mid on Brier/log-loss. Fresh holdout has **0 settled ET dates (<15)**; **EDGE=False**.
- **DEPLOYABLE FIX gate:** no calibration/process win survives multiplicity on the fresh holdout (none available); **DEPLOYABLE_FIX=False**.
- **Primary verdict = INCONCLUSIVE** (pre-registered rule: <15 fresh ET dates). Supplementary F3 and historical real-vig cells all show negative fee-adjusted ROI. In the supplementary F3 windows the frozen builder often loses less than the price-matched placebo at 10x (test -16.4% vs -21.9%, diff CI spans 0), but in the only historical real-vig WF OOS ticket cells with >=15 dates (k=3, 2024-25 and 2025-26) it is no better than the placebo (-27.4% vs -26.2% and -26.8% vs -23.0%, both diff CIs span 0).

## 6. Why it missed / next branches

- **Why NO EDGE is the current reading:** the frozen builder is a drag-minimization ordering, not a predictive edge: all supplementary F3 cells (train/test/full) and historical NBA real-vig WF cells have negative fee-adjusted ticket ROI (analytic 10x -11.4%..-23.9%, 100x -49.5%..-54.5%, 1000x -86.8%..-89.8%); mean ticket hit rate tracks the product ask within ~1c; and on the historical WF OOS k=3 ticket cells the frozen builder is slightly worse than the price-matched random-mix placebo (2024-25 -27.4% vs -26.2%, 2025-26 -26.8% vs -23.0%). The fresh holdout itself cannot be evaluated yet because results.jsonl has no settled tickers for ET dates after 2026-12-27 and no unused earlier settled ET dates exist. A supplementary caveat: in the F3 windows the frozen builder often loses less than placebo at 10x (drag ordering works), but ROI stays deeply negative; the only significant frozen-vs-placebo calibration test is a 1000x test Brier term (frozen 2.1% hit vs placebo 0 hits on 1,950 tickets at ~0.12% price; ROI still -83.6%).
- **Next branch 1:** Re-run this frozen k=3/6/9 mid-band builder as a true fresh holdout once forward_tracker/results.jsonl has >=15 settled ET dates after 2026-12-27 (currently 0).
- **Next branch 2:** If a fresh-window edge is sought, stop optimizing drag and test predictive calibration/selection (e.g., new microstructure/fatigue features in section 4) against Kalshi mid with game+date cluster CIs and BH/Holm.

## 7. Evaluation gates, artifacts and hygiene

- frozen_evaluator + blind_recompute on supplementary F3 frozen test tickets: ran=True frozen_rc=0 blind_rc=0; metrics={"n": 6000, "hit_rate": 0.0385, "brier": 0.034415932960723664, "log_loss": 0.1303698490230637, "brier_model": 0.034415932960723664, "brier_market": 0.03442235298272692, "brier_skill_vs_market": 0.00018650735487124592, "ece_10bin": 0.0014133308277525783, "roi_pre_fee": -0.08021380696437952, "roi_post_fee": -0.26085989379284924, "p_value_roi_post_fee_le0": 1.0}
- OOS predictions kept: **False** (`/workspace/master-betting/research/freebuff_runs/fbq905_strat_min_leg_midband_builder_late_window_holdout_preds.csv` only if verdict is EDGE or DEPLOYABLE FIX; verdict is INCONCLUSIVE).
- Intermediate work directory deleted; no shared input parquet deleted; no git-tracked report overwritten; no git commit/push.
- Script: `/workspace/master-betting/research/freebuff_runs/fbq905_strat_min_leg_midband_builder_late_window_holdout.py`; metrics: `/workspace/master-betting/research/freebuff_runs/fbq905_strat_min_leg_midband_builder_late_window_holdout.json`; report: `/workspace/master-betting/research/freebuff_runs/fbq905_strat_min_leg_midband_builder_late_window_holdout.md`.
