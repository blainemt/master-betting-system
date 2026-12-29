# Full-season NHL player-prop edge study

Date: 2026-12-27 (America/New_York research run). Research only. Read-only derived inputs; no databases were modified, no bets or trading APIs were called, no recorders/live processes were touched, and nothing was committed or pushed.

## 1. Scope, seasons, and data sources

All new outputs are under `research/freebuff_runs/` (`fs_nhl_work/` intermediates and `full_season_nhl_edge.md`). Helper scripts are prefixed `fs_nhl_*.py`.

Seasons available and used (walk-forward by season):

- **2023-24** — present: 47,221 player-games, 1,312 games, 183 dates (2023-10-10 to 2024-04-18). This is the initial training season; outcomes/features exist, and book contracts exist for points/SOG (4,023 matched book lines before the `books>=2` filter).
- **2024-25** — present: 47,225 player-games, 1,312 games, 178 dates (2024-10-04 to 2025-04-17); first out-of-sample test season.
- **2025-26** — present: 47,231 player-games, 1,312 games, 167 dates (2025-10-07 to 2026-04-16); second out-of-sample test season.
- **2026-27 to date** — present: 21,564 player-games, 599 games, 83 dates (2026-09-29 to 2026-12-22) in the derived ext007 panel. Raw NHL box scores extend to 2026-12-26, but the frozen feature panel ends 2026-12-22; box scores provide goalie/backup and post-panel goal/assist checks.
- **Earlier seasons (2022-23 and before)** — absent from the supplied derived inputs. No 2022-23 or older panel/outcomes/book contract source is present. No later 2026-27 games after 2026-12-22 are in the panel.

Primary derived inputs (all read-only):

- `research/freebuff_runs/ext007_work/nhl_feat.parquet` (163,241 player-games, 4 seasons, 192 features) and `nhl_outcomes.parquet` (goals, assists, points, SOG, cur TOI/PP/shifts).
- `data/projection_cache/nhl_contracts.pkl` — 14,298 matched book prop contracts (points and SOG only), real multi-book vig consensus; 13,069 rows with `books>=2` used. Book seasons: 2023-24 4,023, 2024-25 3,035, 2025-26 3,093, 2026-27 4,147 (2026-27 book coverage ends 2026-10-20).
- `research/nhl_factors/games_analysis.pkl` / ext007 derived team-game factors for rest, B2B, backup, goalie workload, travel; `data/raw/nhl_box/*.json` (493 files, 2026-10-16 to 2026-12-26, ET dates).
- `research/model_continuous/quote_time_log/log/*.parquet` (554 Dec-2026 files) + `research/forward_tracker/results.jsonl` for the December 2026 F3 Kalshi forward check; `data/leg_prob_sidecar.jsonl`; `data/real_bets/*NHL*legs.json` for real ticket legs.

Coverage of the frozen panel features: TOI, PP share/PP TOI, PP unit, shifts, goalie B2B/backup/workload, team rest/B2B/three-in-four, home/away, line deployment (bottom-six share), and opponent strength are present historically. In 2026-27 after fill, `travel_km`, `tz_shift`, `east_shift`, `trip_idx`, `homecoming`, `pdo10`, `sh10` are ~75.3% missing because `games_analysis` ends 2026-10-20; `backup`/`opp_backup` are 13.4% missing. Prior TOI/PP/rate features were filled for Dec 2026 using strictly prior outcomes and box goalie data (carry-forward only, 1,941-1,944 rows in the fill map).

## 2. Methods and statistical protocol

- **Walk-forward splits:** F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 train 2023-24..2025-26 -> test 2026-27. Base-threshold tables also show 2023-24 as the initial training season (its `edge_pp` is 0 by construction because its train base is itself; it is not an out-of-sample test).
- **Targets / alt lines:** goals, assists, points, SOG; YES and NO sides; P(stat >= k) for k=1..4 (goals/assists/points) and k=1..6 (SOG). Panel-only evaluation compares hit rate to the prior-seasons training base rate (non-market evidence; there are no historical book prices for goals or assists).
- **Book-price evaluation (points and SOG only):** uses real-vig multi-book rows with `books>=2`; `fair_yes` = market consensus fair probability, `ask_yes`/`ask_no` = implied sportsbook ask price (`1/decimal`). Edge is hit rate minus mean fair/ask probability (percentage points). ROI is after the exact Kalshi-style taker fee exercise `ceil(0.07*p*(1-p)*100)/100` applied to the implied sportsbook price. No synthetic-ask (`translated_main_fair` or zero-vig fair==ask) rows are used; fair and ask are kept separate.
- **Statistics:** n, hit rate, implied/ask probability, edge pp; game-clustered nonparametric bootstrap 95% CIs (cluster by NHL game, B=1000, seed 20261227); Benjamini-Hochberg (BH) q-values across each tested family (base alt lines, book-overall cells, panel filters, book filters, F3 cells/filters, model comparisons). A result is called an edge only if the paired/bootstrap CI excludes zero and the BH q-value survives; a result that fails OOS or BH is explicitly labeled a failure.
- **F3 forward coverage (CoS-064):** the global December quote_time_log + results gate passes (3,203,390 Dec rows, 145,374 ticker-sides, 26 ET dates; joined 1,376,238 rows / 62,672 ticker-sides / 20 ET dates; 31,540 result rows / 24 ET dates). NHL KXNHLPTS has 12,466 nodes (6,233 tickers, 18 ET dates); 4,296 with result, 52 scalar/void nodes excluded -> **4,244 valid result nodes (2,122 tickers), 14 settled ET dates 2026-12-03..2026-12-21**. Box match 4,164/4,244 = 98.1%; box-vs-result agreement 0.9995; panel-vs-box agreement 1.0. **The 14 settled ET dates are below the 15+ date per-cell gate; this is disclosed and F3 per-cell results are labeled provisional.** KXNHLSOG is absent from the Dec-2026 quote log; F3 covers points only. Sidecar forward: 1,433 nodes, 9 ET dates (2026-12-04..2026-12-12), 1,431 box/panel matched. Real ticket legs: 164 deduped legs, 161 box matched, 138 with ask (NO-side legs only).
- **ET dates:** every slate join uses `slate_date_et` (America/New_York), never a UTC `[:10]` slice. Box date mismatches: 0.
- **No maker claims:** this study makes no maker-priced ROI/EDGE claim, so maker_fill_simulator/shadow_sim adverse-selection simulation is not applicable; no maker results are reported.

## 3. Alt-line results season by season (panel, non-market base-rate comparison)

`hit` is the side's observed hit rate; `train_base` is the prior-season(s) base rate of that same side/threshold; `edge_pp` = hit minus train_base in percentage points; CI is game-clustered 95% bootstrap; q is BH across the 144 base-alt cells. Positive edge for a NO side means the NO hit rate exceeds the training base NO rate (equivalently YES is overpriced/underperforming vs base). These are base-rate comparisons, not book-price edges.

**Key NO alt lines (all four seasons; 2023-24 is in-sample baseline):**

| season | line | n | hit | train_base | edge_pp | edge_CI_pp | q_BH |
|---|---|---|---|---|---|---|---|
| 2023-24 | NO 1+ goals | 47221 | 84.9% | 84.9% | +0.00 | na | 0.841 |
| 2023-24 | NO 2+ goals | 47221 | 98.2% | 98.2% | -0.00 | na | 0.841 |
| 2023-24 | NO 3+ goals | 47221 | 99.8% | 99.8% | -0.00 | na | 0.841 |
| 2023-24 | NO 1+ assists | 47221 | 76.0% | 76.0% | +0.00 | na | 0.841 |
| 2023-24 | NO 2+ assists | 47221 | 95.9% | 95.9% | +0.00 | na | 0.841 |
| 2023-24 | NO 3+ assists | 47221 | 99.4% | 99.4% | -0.00 | na | 0.841 |
| 2023-24 | NO 1+ points | 47221 | 65.5% | 65.5% | +0.00 | na | 0.841 |
| 2023-24 | NO 2+ points | 47221 | 91.0% | 91.0% | +0.00 | na | 0.841 |
| 2023-24 | NO 3+ points | 47221 | 98.0% | 98.0% | -0.00 | na | 0.841 |
| 2023-24 | NO 2+ sog | 47221 | 53.9% | 53.9% | +0.00 | na | 0.841 |
| 2023-24 | NO 3+ sog | 47221 | 75.0% | 75.0% | +0.00 | na | 0.841 |
| 2023-24 | NO 4+ sog | 47221 | 87.8% | 87.8% | +0.00 | na | 0.841 |
| 2024-25 | NO 1+ goals | 47225 | 85.1% | 84.9% | +0.15 | na | 0.626 |
| 2024-25 | NO 2+ goals | 47225 | 98.4% | 98.2% | +0.16 | na | 0.021 |
| 2024-25 | NO 3+ goals | 47225 | 99.8% | 99.8% | +0.08 | na | 0.007 |
| 2024-25 | NO 1+ assists | 47225 | 76.4% | 76.0% | +0.41 | na | 0.260 |
| 2024-25 | NO 2+ assists | 47225 | 96.0% | 95.9% | +0.17 | na | 0.240 |
| 2024-25 | NO 3+ assists | 47225 | 99.5% | 99.4% | +0.09 | na | 0.050 |
| 2024-25 | NO 1+ points | 47225 | 65.8% | 65.5% | +0.32 | na | 0.575 |
| 2024-25 | NO 2+ points | 47225 | 91.4% | 91.0% | +0.39 | na | 0.078 |
| 2024-25 | NO 3+ points | 47225 | 98.2% | 98.0% | +0.27 | na | 0.007 |
| 2024-25 | NO 2+ sog | 47225 | 56.6% | 53.9% | +2.71 | na | 0.007 |
| 2024-25 | NO 3+ sog | 47225 | 77.8% | 75.0% | +2.75 | na | 0.007 |
| 2024-25 | NO 4+ sog | 47225 | 89.6% | 87.8% | +1.86 | na | 0.007 |
| 2025-26 | NO 1+ goals | 47231 | 84.8% | 85.0% | -0.17 | na | 1.000 |
| 2025-26 | NO 2+ goals | 47231 | 98.3% | 98.3% | -0.03 | na | 1.000 |
| 2025-26 | NO 3+ goals | 47231 | 99.8% | 99.8% | +0.00 | na | 0.841 |
| 2025-26 | NO 1+ assists | 47231 | 75.9% | 76.2% | -0.31 | na | 1.000 |
| 2025-26 | NO 2+ assists | 47231 | 95.8% | 95.9% | -0.10 | na | 1.000 |
| 2025-26 | NO 3+ assists | 47231 | 99.4% | 99.4% | -0.02 | na | 1.000 |
| 2025-26 | NO 1+ points | 47231 | 65.3% | 65.6% | -0.37 | na | 1.000 |
| 2025-26 | NO 2+ points | 47231 | 91.0% | 91.2% | -0.18 | na | 1.000 |
| 2025-26 | NO 3+ points | 47231 | 98.0% | 98.1% | -0.06 | na | 1.000 |
| 2025-26 | NO 2+ sog | 47231 | 57.5% | 55.3% | +2.22 | na | 0.007 |
| 2025-26 | NO 3+ sog | 47231 | 78.3% | 76.4% | +1.86 | na | 0.007 |
| 2025-26 | NO 4+ sog | 47231 | 89.9% | 88.7% | +1.19 | na | 0.007 |
| 2026-27 | NO 1+ goals | 21564 | 84.7% | 84.9% | -0.28 | na | 1.000 |
| 2026-27 | NO 2+ goals | 21564 | 98.1% | 98.3% | -0.15 | na | 1.000 |
| 2026-27 | NO 3+ goals | 21564 | 99.8% | 99.8% | +0.00 | na | 0.841 |
| 2026-27 | NO 1+ assists | 21564 | 75.5% | 76.1% | -0.65 | na | 1.000 |
| 2026-27 | NO 2+ assists | 21564 | 95.9% | 95.9% | -0.01 | na | 0.841 |
| 2026-27 | NO 3+ assists | 21564 | 99.4% | 99.4% | -0.07 | na | 1.000 |
| 2026-27 | NO 1+ points | 21564 | 64.8% | 65.5% | -0.68 | na | 1.000 |
| 2026-27 | NO 2+ points | 21564 | 90.9% | 91.2% | -0.28 | na | 1.000 |
| 2026-27 | NO 3+ points | 21564 | 98.0% | 98.1% | -0.10 | na | 1.000 |
| 2026-27 | NO 2+ sog | 21564 | 57.8% | 56.0% | +1.80 | na | 0.007 |
| 2026-27 | NO 3+ sog | 21564 | 78.7% | 77.0% | +1.64 | na | 0.007 |
| 2026-27 | NO 4+ sog | 21564 | 90.4% | 89.1% | +1.30 | na | 0.007 |

**Key YES alt lines (out-of-sample seasons):**

| season | line | n | hit | train_base | edge_pp | edge_CI_pp | q_BH |
|---|---|---|---|---|---|---|---|
| 2024-25 | YES 1+ goals | 47225 | 14.9% | 15.1% | -0.15 | na | 1.000 |
| 2024-25 | YES 2+ goals | 47225 | 1.6% | 1.8% | -0.16 | na | 1.000 |
| 2024-25 | YES 1+ assists | 47225 | 23.6% | 24.0% | -0.41 | na | 1.000 |
| 2024-25 | YES 2+ assists | 47225 | 4.0% | 4.1% | -0.17 | na | 1.000 |
| 2024-25 | YES 1+ points | 47225 | 34.2% | 34.5% | -0.32 | na | 1.000 |
| 2024-25 | YES 2+ points | 47225 | 8.6% | 9.0% | -0.39 | na | 1.000 |
| 2024-25 | YES 2+ sog | 47225 | 43.4% | 46.1% | -2.71 | na | 1.000 |
| 2024-25 | YES 3+ sog | 47225 | 22.2% | 25.0% | -2.75 | na | 1.000 |
| 2024-25 | YES 4+ sog | 47225 | 10.4% | 12.2% | -1.86 | na | 1.000 |
| 2025-26 | YES 1+ goals | 47231 | 15.2% | 15.0% | +0.17 | na | 0.465 |
| 2025-26 | YES 2+ goals | 47231 | 1.7% | 1.7% | +0.03 | na | 0.841 |
| 2025-26 | YES 1+ assists | 47231 | 24.1% | 23.8% | +0.31 | na | 0.423 |
| 2025-26 | YES 2+ assists | 47231 | 4.2% | 4.1% | +0.10 | na | 0.626 |
| 2025-26 | YES 1+ points | 47231 | 34.7% | 34.4% | +0.37 | na | 0.459 |
| 2025-26 | YES 2+ points | 47231 | 9.0% | 8.8% | +0.18 | na | 0.521 |
| 2025-26 | YES 2+ sog | 47231 | 42.5% | 44.7% | -2.22 | na | 1.000 |
| 2025-26 | YES 3+ sog | 47231 | 21.7% | 23.6% | -1.86 | na | 1.000 |
| 2025-26 | YES 4+ sog | 47231 | 10.1% | 11.3% | -1.19 | na | 1.000 |
| 2026-27 | YES 1+ goals | 21564 | 15.3% | 15.1% | +0.28 | na | 0.440 |
| 2026-27 | YES 2+ goals | 21564 | 1.9% | 1.7% | +0.15 | na | 0.233 |
| 2026-27 | YES 1+ assists | 21564 | 24.5% | 23.9% | +0.65 | na | 0.170 |
| 2026-27 | YES 2+ assists | 21564 | 4.1% | 4.1% | +0.01 | na | 0.841 |
| 2026-27 | YES 1+ points | 21564 | 35.2% | 34.5% | +0.68 | na | 0.288 |
| 2026-27 | YES 2+ points | 21564 | 9.1% | 8.8% | +0.28 | na | 0.465 |
| 2026-27 | YES 2+ sog | 21564 | 42.2% | 44.0% | -1.80 | na | 1.000 |
| 2026-27 | YES 3+ sog | 21564 | 21.3% | 23.0% | -1.64 | na | 1.000 |
| 2026-27 | YES 4+ sog | 21564 | 9.6% | 10.9% | -1.30 | na | 1.000 |

Full 144-cell base-alt table is in `fs_nhl_work/a37_alt3/000/output/base_alt.csv` and `alt_eval.json`.

Key findings from base-alt / alt lines:

- High-threshold NO bets are reliable at the raw hit-rate level but are **not evidence of market edge**: NO 2+ goals hit 98.22% (2023-24), 98.38% (2024-25), 98.27% (2025-26), 98.14% (2026-27); NO 2+ assists 95.86%, 96.02%, 95.84%, 95.90%; NO 1+ assists 76.01%, 76.42%, 75.90%, 75.46%. Those hit rates are ordinary base rates, and where book prices exist the fair/ask price already reflects them.
- OOS base-rate drift is visible in SOG: NO 3+ SOG hit rates rose to 77.79% (2024-25), 78.27% (2025-26), 78.67% (2026-27) versus 75.04% in 2023-24, giving positive edge vs the prior training base (+2.75, +1.86, +1.64 pp, BH q=0.007) — a scoring-environment shift, not a price edge; book fair prices were not beaten after fees (see section 4).
- NO 2+ goals 2024-25 had a small positive base-rate edge (+0.16 pp, CI [0.06, 0.27], q=0.021), but it did not repeat in 2025-26 (-0.03 pp, q=1.0) or 2026-27 (-0.15 pp, q=1.0). NO 1+ assists was unreliable across seasons and NO 2+ assists did not repeat.
- YES deep alt lines (3+ goals, 3+ assists, etc.) have low hit rates and large negative base-rate edges in general; the full table shows the per-threshold cells. No YES alt line shows a repeatable OOS base-rate edge across all seasons.

## 4. Book-priced edge and ROI (points and SOG; real-vig consensus and real ask)

Book-price rows use `books>=2` real-vig consensus (`fair_yes`) and real ask (`ask_yes`/`ask_no`); edge_fair = hit rate minus fair probability; edge_ask = hit minus ask; ROI applies the 7% taker fee exercise to the ask. Rows with n<30 are excluded from inferential claims in this table (8 such small cells in the raw CSV, including a spurious 2023-24 SOG 5.5 YES n=1 cell that the original 50-cell BH flagged; the q-values below are recomputed BH across the 42 eligible n>=30 cells).

**2023-24 book-priced cells (n>=30):**

| market | line | side | n | games | hit | fair | ask | edge_fair_pp | fair_CI_pp | q_edge | edge_ask_pp | ROI_% | ROI_CI_pp | q_ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| points | 0.5 | yes | 1516 | 105 | 48.4% | 50.4% | 53.7% | -1.98 | na | 1.000 | -5.29 | -12.89% | na | 1.000 |
| points | 0.5 | no | 1516 | 105 | 51.6% | 49.6% | 52.9% | +1.98 | na | 0.426 | -1.29 | -5.57% | na | 1.000 |
| points | 1.5 | yes | 700 | 99 | 16.0% | 21.5% | 22.9% | -5.50 | na | 1.000 | -6.89 | -35.93% | na | 1.000 |
| points | 1.5 | no | 700 | 99 | 84.0% | 78.5% | 83.5% | +5.50 | na | 0.042 | +0.47 | -0.61% | na | 1.000 |
| shots_on_goal | 1.5 | yes | 542 | 103 | 55.9% | 57.7% | 61.6% | -1.77 | na | 1.000 | -5.72 | -12.27% | na | 1.000 |
| shots_on_goal | 1.5 | no | 542 | 103 | 44.1% | 42.3% | 45.2% | +1.77 | na | 0.503 | -1.12 | -6.71% | na | 1.000 |
| shots_on_goal | 2.5 | yes | 844 | 105 | 45.4% | 48.0% | 51.3% | -2.66 | na | 1.000 | -5.96 | -15.02% | na | 1.000 |
| shots_on_goal | 2.5 | no | 844 | 105 | 54.6% | 52.0% | 55.5% | +2.66 | na | 0.414 | -0.93 | -5.02% | na | 1.000 |
| shots_on_goal | 3.5 | yes | 233 | 98 | 45.9% | 46.6% | 49.8% | -0.63 | na | 1.000 | -3.86 | -11.09% | na | 1.000 |
| shots_on_goal | 3.5 | no | 233 | 98 | 54.1% | 53.4% | 57.1% | +0.63 | na | 0.879 | -3.03 | -8.40% | na | 1.000 |
| shots_on_goal | 4.5 | yes | 40 | 35 | 37.5% | 46.9% | 50.1% | -9.38 | na | 1.000 | -12.64 | -28.22% | na | 1.000 |
| shots_on_goal | 4.5 | no | 40 | 35 | 62.5% | 53.1% | 56.8% | +9.38 | na | 0.426 | +5.74 | +6.35% | na | 1.000 |

**2024-25 book-priced cells (n>=30):**

| market | line | side | n | games | hit | fair | ask | edge_fair_pp | fair_CI_pp | q_edge | edge_ask_pp | ROI_% | ROI_CI_pp | q_ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| points | 0.5 | yes | 1362 | 95 | 49.1% | 48.5% | 51.7% | +0.61 | na | 0.791 | -2.56 | -7.94% | na | 1.000 |
| points | 0.5 | no | 1362 | 95 | 50.9% | 51.5% | 54.8% | -0.61 | na | 1.000 | -3.96 | -9.98% | na | 1.000 |
| points | 1.5 | yes | 67 | 50 | 28.4% | 37.6% | 40.0% | -9.20 | na | 1.000 | -11.63 | -32.44% | na | 1.000 |
| points | 1.5 | no | 67 | 50 | 71.6% | 62.4% | 66.5% | +9.20 | na | 0.414 | +5.14 | +5.04% | na | 1.000 |
| shots_on_goal | 1.5 | yes | 573 | 95 | 54.8% | 55.9% | 59.6% | -1.11 | na | 1.000 | -4.83 | -11.05% | na | 1.000 |
| shots_on_goal | 1.5 | no | 573 | 95 | 45.2% | 44.1% | 47.0% | +1.11 | na | 0.697 | -1.82 | -7.70% | na | 1.000 |
| shots_on_goal | 2.5 | yes | 643 | 96 | 44.6% | 46.8% | 49.9% | -2.20 | na | 1.000 | -5.30 | -13.33% | na | 1.000 |
| shots_on_goal | 2.5 | no | 643 | 96 | 55.4% | 53.2% | 56.7% | +2.20 | na | 0.426 | -1.36 | -5.05% | na | 1.000 |
| shots_on_goal | 3.5 | yes | 121 | 67 | 34.7% | 46.3% | 49.3% | -11.57 | na | 1.000 | -14.63 | -34.15% | na | 1.000 |
| shots_on_goal | 3.5 | no | 121 | 67 | 65.3% | 53.7% | 57.3% | +11.57 | na | 0.063 | +7.97 | +9.11% | na | 1.000 |

**2025-26 book-priced cells (n>=30):**

| market | line | side | n | games | hit | fair | ask | edge_fair_pp | fair_CI_pp | q_edge | edge_ask_pp | ROI_% | ROI_CI_pp | q_ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| points | 0.5 | yes | 1417 | 92 | 44.1% | 48.2% | 51.3% | -4.04 | na | 1.000 | -7.20 | -16.75% | na | 1.000 |
| points | 0.5 | no | 1417 | 92 | 55.9% | 51.8% | 55.2% | +4.04 | na | 0.063 | +0.65 | -1.24% | na | 1.000 |
| points | 1.5 | yes | 67 | 47 | 20.9% | 38.0% | 40.4% | -17.06 | na | 1.000 | -19.50 | -50.42% | na | 1.000 |
| points | 1.5 | no | 67 | 47 | 79.1% | 62.0% | 66.0% | +17.06 | na | 0.042 | +13.06 | +17.29% | na | 0.587 |
| shots_on_goal | 1.5 | yes | 773 | 92 | 53.7% | 53.9% | 57.5% | -0.20 | na | 1.000 | -3.86 | -9.79% | na | 1.000 |
| shots_on_goal | 1.5 | no | 773 | 92 | 46.3% | 46.1% | 49.2% | +0.20 | na | 0.947 | -2.91 | -9.35% | na | 1.000 |
| shots_on_goal | 2.5 | yes | 530 | 92 | 43.2% | 47.0% | 50.2% | -3.80 | na | 1.000 | -6.97 | -17.75% | na | 1.000 |
| shots_on_goal | 2.5 | no | 530 | 92 | 56.8% | 53.0% | 56.6% | +3.80 | na | 0.327 | +0.23 | -3.25% | na | 1.000 |
| shots_on_goal | 3.5 | yes | 109 | 69 | 39.4% | 45.0% | 48.1% | -5.57 | na | 1.000 | -8.60 | -19.14% | na | 1.000 |
| shots_on_goal | 3.5 | no | 109 | 69 | 60.6% | 55.0% | 58.7% | +5.57 | na | 0.426 | +1.90 | +1.75% | na | 1.000 |

**2026-27 book-priced cells (n>=30):**

| market | line | side | n | games | hit | fair | ask | edge_fair_pp | fair_CI_pp | q_edge | edge_ask_pp | ROI_% | ROI_CI_pp | q_ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| points | 0.5 | yes | 1799 | 96 | 42.6% | 44.6% | 47.7% | -2.05 | na | 1.000 | -5.07 | -15.60% | na | 1.000 |
| points | 0.5 | no | 1799 | 96 | 57.4% | 55.4% | 59.1% | +2.05 | na | 0.414 | -1.66 | -6.73% | na | 1.000 |
| points | 1.5 | yes | 89 | 56 | 46.1% | 38.8% | 41.4% | +7.30 | na | 0.426 | +4.67 | +5.60% | na | 1.000 |
| points | 1.5 | no | 89 | 56 | 53.9% | 61.2% | 65.4% | -7.30 | na | 1.000 | -11.45 | -20.61% | na | 1.000 |
| shots_on_goal | 1.5 | yes | 985 | 96 | 50.4% | 51.3% | 55.0% | -0.95 | na | 1.000 | -4.62 | -11.39% | na | 1.000 |
| shots_on_goal | 1.5 | no | 985 | 96 | 49.6% | 48.7% | 52.1% | +0.95 | na | 0.697 | -2.50 | -7.93% | na | 1.000 |
| shots_on_goal | 2.5 | yes | 530 | 96 | 43.8% | 46.5% | 49.7% | -2.68 | na | 1.000 | -5.90 | -15.27% | na | 1.000 |
| shots_on_goal | 2.5 | no | 530 | 96 | 56.2% | 53.5% | 57.3% | +2.68 | na | 0.426 | -1.04 | -5.09% | na | 1.000 |
| shots_on_goal | 3.5 | yes | 115 | 75 | 49.6% | 45.6% | 48.8% | +3.94 | na | 0.503 | +0.80 | -1.55% | na | 1.000 |
| shots_on_goal | 3.5 | no | 115 | 75 | 50.4% | 54.4% | 58.1% | -3.94 | na | 1.000 | -7.68 | -15.50% | na | 1.000 |

**Book-overall outcome:** among 42 eligible n>=30 cells, 2 have BH q<0.05 on fair-price edge and 0 survive BH on fee-adjusted ROI. The two fair-edge survivors are 2025-26 points 1.5 NO (n=67, hit 79.1% vs fair 62.0%, edge +17.1 pp, CI [6.9, 26.0], q=0.042; ROI +17.3%, CI [1.4, 31.2], but ROI q=0.59) and in-sample 2023-24 points 1.5 NO (n=700, edge +5.5 pp, q=0.042; ROI -0.6%, q=1.0). Both fail the fee-adjusted ROI BH requirement; the 2025-26 cell is small and did not repeat at the same line in 2024-25 (edge +9.2 pp, CI [-3.4, 20.7]) or 2026-27 (n=89 YES opposite side). **No book-priced YES or NO alt line survives OOS and fee-adjusted ROI after multiple-testing correction.**

## 5. Feature filters (TOI, PP share/unit, shifts, goalie B2B/backup/workload, rest/travel, home/away, opponent strength)

All 21 filters evaluated on the panel (2,352 panel tests) and on book-priced rows (702 book tests): `all, toi_high, toi_low, pp_share_high, pp_share_low, pp_unit_high, shifts_high, pos_F, pos_D, home, away, b2b, rest_ge3, three_in_four, backup, goalie_b2b, g_workload_high, travel_high, opp_ga10_high, opp_sog_a10_high, bottom_share_high`. Thresholds for each filter come from the training seasons only (for 2023-24, from 2023-24 itself).

**Book-priced filter tests:** 702 tests; **0 survive BH at q<0.05** (minimum q=0.0779); 83 have raw p<0.05. Top 10 by q (all fail BH):

| season | market | line | side | filter | n | hit | fair | edge_pp | CI_pp | q_BH | ROI_% | q_ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2024-25 | shots_on_goal | 3.5 | no | shifts_high | 86 | 67.4% | 53.5% | +13.91 | na | 0.078 | +13.26% | 1.000 |
| 2024-25 | shots_on_goal | 3.5 | no | toi_high | 115 | 67.0% | 53.7% | +13.25 | na | 0.078 | +12.12% | 1.000 |
| 2025-26 | points | 1.5 | no | all | 67 | 79.1% | 62.0% | +17.06 | na | 0.078 | +17.29% | 1.000 |
| 2023-24 | points | 1.5 | no | toi_high | 531 | 82.3% | 75.9% | +6.37 | na | 0.078 | +0.52% | 1.000 |
| 2023-24 | points | 1.5 | no | all | 700 | 84.0% | 78.5% | +5.50 | na | 0.078 | -0.61% | 1.000 |
| 2023-24 | points | 1.5 | no | shifts_high | 499 | 83.8% | 76.9% | +6.89 | na | 0.078 | +1.18% | 1.000 |
| 2023-24 | points | 1.5 | no | pos_D | 134 | 93.3% | 84.9% | +8.40 | na | 0.078 | +2.24% | 1.000 |
| 2025-26 | points | 1.5 | no | toi_high | 67 | 79.1% | 62.0% | +17.06 | na | 0.078 | +17.29% | 1.000 |
| 2025-26 | points | 0.5 | no | pos_F | 1086 | 56.0% | 50.4% | +5.61 | na | 0.078 | +1.63% | 1.000 |
| 2025-26 | points | 1.5 | no | pp_share_high | 65 | 78.5% | 62.0% | +16.48 | na | 0.088 | +16.52% | 1.000 |

**Panel filter tests (non-market):** 2352 total tests across all seasons; 668 have BH q<0.05; OOS only (exclude 2023-24 and `all`) has 1680 tests and 512 q<0.05. **These are comparisons to the unconditional training base rate, not to book prices; goals/assists have no historical book prices.** Filters such as `toi_high`, `pp_share_high`/`pp_unit_high`, `shifts_high`, `bottom_share_low` naturally select higher-usage players and therefore beat the unconditional base rate; that is skill/deployment selection, not demonstrated market edge. Top 10 OOS by q shown only to characterize the filter signal:

| season | stat | k | side | filter | n | hit | train_base | edge_pp | CI_pp | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|
| 2024-25 | sog | 1 | no | g_workload_high | 9900 | 26.5% | 24.6% | +1.85 | na | 0.004 |
| 2025-26 | sog | 3 | no | travel_high | 23292 | 78.3% | 76.4% | +1.85 | na | 0.004 |
| 2025-26 | sog | 3 | no | g_workload_high | 11124 | 78.8% | 76.4% | +2.38 | na | 0.004 |
| 2025-26 | goals | 1 | no | pp_share_low | 24612 | 91.3% | 85.0% | +6.34 | na | 0.004 |
| 2025-26 | goals | 1 | no | toi_low | 23771 | 86.7% | 85.0% | +1.70 | na | 0.004 |
| 2025-26 | goals | 1 | yes | opp_sog_a10_high | 14886 | 15.9% | 15.0% | +0.93 | na | 0.004 |
| 2025-26 | goals | 1 | yes | opp_ga10_high | 23417 | 15.7% | 15.0% | +0.73 | na | 0.004 |
| 2024-25 | sog | 2 | no | pp_share_low | 25053 | 69.6% | 53.9% | +15.69 | na | 0.004 |
| 2024-25 | sog | 2 | no | toi_low | 23560 | 63.7% | 53.9% | +9.84 | na | 0.004 |
| 2024-25 | sog | 2 | yes | shifts_high | 23197 | 47.7% | 46.1% | +1.55 | na | 0.004 |

Filter conclusion: **no book-priced filter survives BH multiple-testing correction (0/702)**; panel-filter `q<0.05` results do not establish market edge and should not be read as betting edges. Specific examples checked: `toi_high`/`shifts_high` for SOG 3.5 NO in 2024-25 had raw fair edge +13.3/+13.9 pp but q=0.078 (fails BH); `pos_F` for points 0.5 NO in 2025-26 +5.6 pp q=0.078; goalie B2B/backup/workload, rest, travel, home/away, and opponent-strength filters produced no book-priced BH survivor.

## 6. Forward checks: F3 KXNHLPTS, sidecar, and real ticket legs

### 6.1 F3 KXNHLPTS points forward (14 settled ET dates, 2026-12-03..2026-12-21)

Coverage: 4244 valid result nodes, 2122 tickers, 14 ET dates, 4164 box matched (98.1%), box-result agreement 0.9995, panel-box agreement 1.0000. **The 14 settled ET dates are below the mandatory 15-date per-cell F3 gate; treat F3 per-cell results as provisional.** KXNHLSOG is absent. Mid diagnostics are not used for claims; primary is the real ask.

| line | side | n | games | dates | hit | hit_CI | ask | edge_ask_pp | CI_pp | q_edge | ROI_% | ROI_CI_pp | q_ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0.5 | no | 327 | 93 | 14 | 60.9% | [0.55, 0.66] | 63.2% | -2.35 | [-7.54, 2.70] | 0.975 | -9.18% | [-17.75, -0.46] | 0.999 |
| 0.5 | yes | 327 | 93 | 14 | 39.1% | [0.34, 0.45] | 38.6% | +0.56 | [-4.42, 5.89] | 0.817 | -4.81% | [-19.82, 10.39] | 0.999 |
| 1.5 | no | 1553 | 128 | 14 | 84.8% | [0.82, 0.88] | 84.4% | +0.37 | [-2.14, 3.03] | 0.817 | -1.28% | [-4.46, 1.97] | 0.999 |
| 1.5 | yes | 1553 | 128 | 14 | 15.2% | [0.13, 0.17] | 17.5% | -2.29 | [-4.84, -0.03] | 0.975 | -22.59% | [-36.73, -9.68] | 0.999 |
| 2.5 | no | 242 | 94 | 14 | 86.8% | [0.82, 0.91] | 90.7% | -3.88 | [-8.81, 0.55] | 0.975 | -5.38% | [-10.82, -0.53] | 0.999 |
| 2.5 | yes | 242 | 94 | 14 | 13.2% | [0.08, 0.18] | 11.0% | +2.19 | [-2.50, 7.20] | 0.817 | +13.08% | [-28.71, 62.70] | 0.999 |

**Pooled side (all lines):**

| side | n | games | dates | hit | hit_CI | ask | edge_ask_pp | CI_pp | edge_mid_pp (corrected) | ROI_% | ROI_CI_pp |
|---|---|---|---|---|---|---|---|---|---|---|---|
| yes | 2122 | 137 | 14 | 18.7% | [0.16, 0.21] | 20.0% | -1.34 | [-3.75, 1.10] | -0.40 | -15.78% | [-27.98, -2.13] |
| no | 2122 | 137 | 14 | 81.3% | [0.79, 0.84] | 81.9% | -0.53 | [-2.90, 1.94] | +62.27 | -2.96% | [-6.20, 0.21] |

F3 matched-feature filters: 86 tests, **0 survive BH at q<0.05** (min q=0.9980); no F3 filter survives. F3 overall: no line/side has a positive edge with a CI excluding zero; the significant negative cells are line 1.5 YES (edge -2.29 pp, CI [-4.84, -0.03], q=0.975; ROI -22.6%) and line 1.5/2.5 NO negative edges, all losing after fees. F3 filters and 14-date gate do not support a betting edge.

### 6.2 Sidecar forward (9 ET dates, 2026-12-04..2026-12-12; 1,433 nodes)

| side | line | n | games | hit | hit_CI | ask | edge_pp | CI_pp | q | ROI_% | ROI_CI_pp | Brier_model | Brier_cal | Brier_ask |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| no | 0.5 | 182 | 62 | 69.2% | [0.62, 0.77] | 71.5% | -2.22 | [-9.95, 5.30] | na | -4.14% | [-14.37, 5.96] | 0.2161 | 0.2203 | 0.2273 |
| no | 1.5 | 1047 | 67 | 83.0% | [0.80, 0.86] | 84.0% | -1.01 | [-3.87, 1.63] | na | -3.11% | [-6.77, 0.12] | 0.1360 | 0.1327 | 0.1318 |
| no | 2.5 | 164 | 60 | 86.0% | [0.79, 0.92] | 90.1% | -4.12 | [-10.61, 1.64] | na | -5.54% | [-12.64, 0.76] | 0.1244 | 0.1231 | 0.1230 |
| yes | 0.5 | 38 | 23 | 73.7% | [0.63, 0.87] | 79.9% | -6.21 | [-19.52, 9.29] | na | -6.82% | [-20.71, 10.76] | 0.1832 | 0.1968 | 0.2381 |

**Sidecar by side:**

| side | n | games | hit | hit_CI | ask | edge_pp | CI_pp | ROI_% | ROI_CI_pp | Brier_model | Brier_cal | Brier_ask |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| no | 1394 | 68 | 81.6% | [0.79, 0.84] | 83.1% | -1.52 | [-4.57, 1.37] | -3.51% | [-7.28, -0.01] | 0.1450 | 0.1429 | 0.1432 |
| yes | 39 | 24 | 71.8% | [0.60, 0.85] | 80.4% | -8.59 | [-21.90, 6.50] | -9.21% | [-23.93, 8.26] | 0.1792 | 0.2043 | 0.2572 |

Sidecar conclusion: NO 1.5 (n=1,047, hit 83.0% vs ask 84.0%, edge -1.01 pp, CI [-3.87, 1.63], ROI -3.11% CI [-6.77, 0.12]) and pooled NO (n=1,394, edge -1.52 pp, CI [-4.57, 1.37], ROI -3.51% CI [-7.28, -0.01]) are negative; YES 1.5 (n=38) is noisy and negative (-8.59 pp). Model Brier is not better than ask Brier overall (pooled NO model 0.1450 vs cal 0.1429 vs ask 0.1432). **No sidecar forward edge.**

### 6.3 Real Kalshi ticket legs (NO-side real legs; 164 deduped, 161 box matched, 138 with ask)

| market | side | date_ET | n | games | hit | ask | edge_pp | edge_CI | ROI_% | ROI_CI_pp | Brier_model | Brier_ask |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| goals | no | 2026-10-29 | 26 | 9 | 53.8% | na | na | na | na | na | 0.3486 | na |
| goals | no | 2026-12-21 | 7 | 4 | 71.4% | 87.3% | -15.86 | [-54.00, 12.75] | -19.01% | [-62.12, 13.32] | 0.5476 | 0.2305 |
| points | no | 2026-11-28 | 122 | 13 | 92.6% | 84.7% | +7.90 | [1.87, 12.65] | +7.88% | [0.56, 13.52] | 0.0682 | 0.0738 |
| points | no | 2026-12-21 | 6 | 3 | 66.7% | 88.0% | -21.33 | [-55.00, 13.00] | -24.88% | [-62.55, 13.64] | 0.2711 | 0.2711 |

Pooled with ask: n=135, hit 90.4%, ask 85.0%, edge +5.37 pp (CI [-1.43, 11.14]), ROI +5.03% (CI [-2.84, 11.92]), p_edge_le0=0.062, p_roi_le0=0.114. The 2026-11-28 points NO subset (n=122, one slate date) shows +7.90 pp edge (CI [1.87, 12.65]) and +7.88% ROI (CI [0.56, 13.52]), but it is a single-date real-ticket subset without cross-date BH; the pooled all-ask result has a CI crossing zero and does not establish a repeatable edge. Brier model 0.5476 vs ask 0.2305 for the 7-leg Dec-21 goals subset is noisy/unreliable.

## 7. Model benchmark: XGBoost 3.4.1 and LightGBM 4.7.0 versus GLM/Poisson/NB/logistic baselines

Frozen environment versions: xgboost 3.4.1, lightgbm 4.7.0, scikit-learn 1.9.1 (scipy 1.18.1), executed on Agent37 with the same chronological season folds F1/F2/F3. Hyperparameters A/B were tuned only on the last 20% of dates of each training window (validation inside training seasons only); test seasons were never used for tuning. Models: `base_rate`, `poisson_glm` (Poisson GLM + train-estimated NB2 dispersion), `nb2`, `logit_tail` (L2 logistic per stat/threshold), `xgb_reg`/`lgbm_reg` (Poisson count regressors; tails via train-estimated NB2 dispersion), `xgb_tail`/`lgbm_tail` (per-threshold P(stat>=k) classifiers), `xgb_mono`/`lgbm_mono` (monotone-constrained pooled classifiers: line coefficient -1, minutes/usage/rates/opponent-weakness +1), and residual-vs-market models on real-vig contracts: `resid_logit` (market logit feature + features), `xgb_mkt_feat`/`lgbm_mkt_feat` (market logit feature), `xgb_mkt_off`/`lgbm_mkt_off` (market logit offset/base margin), `xgb_resid_reg`/`lgbm_resid_reg` (regress y - fair market probability, then add fair back).

Feature set: 60 panel features (TOI/PP/PP share/PP unit/shifts/rates/adv/team/opponent/goalie/rest/home + travel); missing 2026-27 travel/tz features are median-imputed for linear baselines and NaN-handled by GBDT. Configs chosen per fold: `{"F1": {"xgb_tail": "A", "lgb_tail": "A", "xgb_reg": "B", "lgb_reg": "B"}, "F2": {"xgb_tail": "B", "lgb_tail": "A", "xgb_reg": "B", "lgb_reg": "A"}, "F3": {"xgb_tail": "B", "lgb_tail": "B", "xgb_reg": "B", "lgb_reg": "B"}}`.

Panel evaluation: 450 model×stat×threshold cells across 3 folds; thresholds {'goals': [1, 2, 3], 'assists': [1, 2, 3], 'points': [1, 2, 3], 'sog': [1, 2, 3, 4, 5, 6]}; B=5 game-clustered bootstrap; BH q across model comparisons. Panel Brier is over all player-games (imbalanced base rates); compare calibration/logloss and paired delta-Brier CIs, not raw Brier across stats.

**Panel benchmark at k=1 (P(stat >= 1)) — all models per fold/stat; delta Brier is model minus best baseline (negative means GBDT better); q is BH over GBDT-vs-best-baseline comparisons:**

| fold | test_season | stat | n | model | Brier | LogLoss | ECE | best_baseline | delta_Brier_vs_best_base | CI | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | 2024-25 | goals | 3500 | base_rate | 0.1281 | 0.4242 | 0.0003 | poisson_glm | - | - | - |
| F1 | 2024-25 | goals | 3500 | poisson_glm | 0.1196 | 0.3934 | 0.0304 | poisson_glm | - | - | - |
| F1 | 2024-25 | goals | 3500 | nb2 | 0.1196 | 0.3934 | 0.0305 | poisson_glm | - | - | - |
| F1 | 2024-25 | goals | 3500 | logit_tail | 0.1197 | 0.4024 | 0.0176 | poisson_glm | - | - | - |
| F1 | 2024-25 | goals | 3500 | xgb_reg | 0.1209 | 0.3981 | 0.0341 | poisson_glm | +0.0013 | [0.0008, 0.0014] | 0.200 |
| F1 | 2024-25 | goals | 3500 | lgbm_reg | 0.1202 | 0.3964 | 0.0353 | poisson_glm | +0.0006 | [0.0004, 0.0007] | 0.200 |
| F1 | 2024-25 | goals | 3500 | xgb_tail | 0.1187 | 0.3907 | 0.0210 | poisson_glm | -0.0008 | [-0.0018, -0.0008] | 1.000 |
| F1 | 2024-25 | goals | 3500 | lgbm_tail | 0.1185 | 0.3898 | 0.0179 | poisson_glm | -0.0010 | [-0.0020, -0.0010] | 1.000 |
| F1 | 2024-25 | goals | 3500 | xgb_mono | 0.1203 | 0.3964 | 0.0290 | poisson_glm | +0.0008 | [0.0004, 0.0009] | 0.200 |
| F1 | 2024-25 | goals | 3500 | lgbm_mono | 0.1192 | 0.3920 | 0.0279 | poisson_glm | -0.0004 | [-0.0015, -0.0001] | 1.000 |
| F1 | 2024-25 | assists | 3500 | base_rate | 0.1779 | 0.5411 | 0.0046 | nb2 | - | - | - |
| F1 | 2024-25 | assists | 3500 | poisson_glm | 0.1690 | 0.5163 | 0.0170 | nb2 | - | - | - |
| F1 | 2024-25 | assists | 3500 | nb2 | 0.1689 | 0.5161 | 0.0154 | nb2 | - | - | - |
| F1 | 2024-25 | assists | 3500 | logit_tail | 0.1705 | 0.5206 | 0.0319 | nb2 | - | - | - |
| F1 | 2024-25 | assists | 3500 | xgb_reg | 0.1707 | 0.5219 | 0.0236 | nb2 | +0.0018 | [0.0011, 0.0032] | 0.200 |
| F1 | 2024-25 | assists | 3500 | lgbm_reg | 0.1703 | 0.5206 | 0.0190 | nb2 | +0.0013 | [0.0006, 0.0025] | 0.200 |
| F1 | 2024-25 | assists | 3500 | xgb_tail | 0.1697 | 0.5184 | 0.0101 | nb2 | +0.0007 | [-0.0001, 0.0013] | 0.375 |
| F1 | 2024-25 | assists | 3500 | lgbm_tail | 0.1698 | 0.5188 | 0.0088 | nb2 | +0.0009 | [-0.0004, 0.0020] | 0.525 |
| F1 | 2024-25 | assists | 3500 | xgb_mono | 0.1717 | 0.5264 | 0.0411 | nb2 | +0.0028 | [0.0021, 0.0040] | 0.200 |
| F1 | 2024-25 | assists | 3500 | lgbm_mono | 0.1714 | 0.5253 | 0.0417 | nb2 | +0.0025 | [0.0012, 0.0038] | 0.200 |
| F1 | 2024-25 | points | 3500 | base_rate | 0.2242 | 0.6406 | 0.0083 | nb2 | - | - | - |
| F1 | 2024-25 | points | 3500 | poisson_glm | 0.2024 | 0.5922 | 0.0231 | nb2 | - | - | - |
| F1 | 2024-25 | points | 3500 | nb2 | 0.2024 | 0.5922 | 0.0231 | nb2 | - | - | - |
| F1 | 2024-25 | points | 3500 | logit_tail | 0.2038 | 0.5955 | 0.0362 | nb2 | - | - | - |
| F1 | 2024-25 | points | 3500 | xgb_reg | 0.2077 | 0.6049 | 0.0445 | nb2 | +0.0053 | [0.0045, 0.0065] | 0.200 |
| F1 | 2024-25 | points | 3500 | lgbm_reg | 0.2077 | 0.6050 | 0.0468 | nb2 | +0.0054 | [0.0043, 0.0063] | 0.200 |
| F1 | 2024-25 | points | 3500 | xgb_tail | 0.2029 | 0.5936 | 0.0125 | nb2 | +0.0005 | [-0.0009, 0.0010] | 0.682 |
| F1 | 2024-25 | points | 3500 | lgbm_tail | 0.2043 | 0.5968 | 0.0250 | nb2 | +0.0019 | [0.0009, 0.0022] | 0.200 |
| F1 | 2024-25 | points | 3500 | xgb_mono | 0.2076 | 0.6047 | 0.0560 | nb2 | +0.0053 | [0.0037, 0.0058] | 0.200 |
| F1 | 2024-25 | points | 3500 | lgbm_mono | 0.2081 | 0.6061 | 0.0575 | nb2 | +0.0057 | [0.0041, 0.0060] | 0.200 |
| F1 | 2024-25 | sog | 3500 | base_rate | 0.1928 | 0.5739 | 0.0100 | nb2 | - | - | - |
| F1 | 2024-25 | sog | 3500 | poisson_glm | 0.1778 | 0.5326 | 0.0382 | nb2 | - | - | - |
| F1 | 2024-25 | sog | 3500 | nb2 | 0.1769 | 0.5302 | 0.0272 | nb2 | - | - | - |
| F1 | 2024-25 | sog | 3500 | logit_tail | 0.1786 | 0.5344 | 0.0133 | nb2 | - | - | - |
| F1 | 2024-25 | sog | 3500 | xgb_reg | 0.1841 | 0.5486 | 0.0676 | nb2 | +0.0072 | [0.0065, 0.0096] | 0.200 |
| F1 | 2024-25 | sog | 3500 | lgbm_reg | 0.1833 | 0.5467 | 0.0610 | nb2 | +0.0064 | [0.0057, 0.0081] | 0.200 |
| F1 | 2024-25 | sog | 3500 | xgb_tail | 0.1780 | 0.5341 | 0.0292 | nb2 | +0.0011 | [0.0010, 0.0017] | 0.200 |
| F1 | 2024-25 | sog | 3500 | lgbm_tail | 0.1786 | 0.5355 | 0.0295 | nb2 | +0.0017 | [0.0010, 0.0027] | 0.200 |
| F1 | 2024-25 | sog | 3500 | xgb_mono | 0.2024 | 0.5942 | 0.1520 | nb2 | +0.0255 | [0.0222, 0.0294] | 0.200 |
| F1 | 2024-25 | sog | 3500 | lgbm_mono | 0.2015 | 0.5921 | 0.1506 | nb2 | +0.0246 | [0.0213, 0.0294] | 0.200 |
| F2 | 2025-26 | goals | 3500 | base_rate | 0.1291 | 0.4267 | 0.0016 | poisson_glm | - | - | - |
| F2 | 2025-26 | goals | 3500 | poisson_glm | 0.1230 | 0.4037 | 0.0153 | poisson_glm | - | - | - |
| F2 | 2025-26 | goals | 3500 | nb2 | 0.1230 | 0.4037 | 0.0153 | poisson_glm | - | - | - |
| F2 | 2025-26 | goals | 3500 | logit_tail | 0.1237 | 0.4046 | 0.0216 | poisson_glm | - | - | - |
| F2 | 2025-26 | goals | 3500 | xgb_reg | 0.1237 | 0.4066 | 0.0177 | poisson_glm | +0.0007 | [-0.0005, 0.0012] | 0.375 |
| F2 | 2025-26 | goals | 3500 | lgbm_reg | 0.1235 | 0.4062 | 0.0156 | poisson_glm | +0.0005 | [-0.0003, 0.0010] | 0.525 |
| F2 | 2025-26 | goals | 3500 | xgb_tail | 0.1230 | 0.4030 | 0.0185 | poisson_glm | -0.0000 | [-0.0004, 0.0005] | 0.682 |
| F2 | 2025-26 | goals | 3500 | lgbm_tail | 0.1234 | 0.4050 | 0.0076 | poisson_glm | +0.0004 | [0.0002, 0.0010] | 0.200 |
| F2 | 2025-26 | goals | 3500 | xgb_mono | 0.1256 | 0.4161 | 0.0472 | poisson_glm | +0.0026 | [0.0009, 0.0031] | 0.200 |
| F2 | 2025-26 | goals | 3500 | lgbm_mono | 0.1241 | 0.4082 | 0.0324 | poisson_glm | +0.0011 | [0.0005, 0.0015] | 0.200 |
| F2 | 2025-26 | assists | 3500 | base_rate | 0.1814 | 0.5488 | 0.0043 | logit_tail | - | - | - |
| F2 | 2025-26 | assists | 3500 | poisson_glm | 0.1699 | 0.5182 | 0.0151 | logit_tail | - | - | - |
| F2 | 2025-26 | assists | 3500 | nb2 | 0.1699 | 0.5182 | 0.0151 | logit_tail | - | - | - |
| F2 | 2025-26 | assists | 3500 | logit_tail | 0.1688 | 0.5164 | 0.0159 | logit_tail | - | - | - |
| F2 | 2025-26 | assists | 3500 | xgb_reg | 0.1726 | 0.5254 | 0.0305 | logit_tail | +0.0037 | [0.0034, 0.0040] | 0.200 |
| F2 | 2025-26 | assists | 3500 | lgbm_reg | 0.1723 | 0.5248 | 0.0282 | logit_tail | +0.0034 | [0.0029, 0.0041] | 0.200 |
| F2 | 2025-26 | assists | 3500 | xgb_tail | 0.1711 | 0.5213 | 0.0115 | logit_tail | +0.0022 | [0.0020, 0.0033] | 0.200 |
| F2 | 2025-26 | assists | 3500 | lgbm_tail | 0.1704 | 0.5196 | 0.0189 | logit_tail | +0.0016 | [0.0010, 0.0020] | 0.200 |
| F2 | 2025-26 | assists | 3500 | xgb_mono | 0.1770 | 0.5402 | 0.0750 | logit_tail | +0.0082 | [0.0072, 0.0090] | 0.200 |
| F2 | 2025-26 | assists | 3500 | lgbm_mono | 0.1727 | 0.5263 | 0.0441 | logit_tail | +0.0039 | [0.0034, 0.0041] | 0.200 |
| F2 | 2025-26 | points | 3500 | base_rate | 0.2265 | 0.6453 | 0.0033 | nb2 | - | - | - |
| F2 | 2025-26 | points | 3500 | poisson_glm | 0.2078 | 0.6042 | 0.0104 | nb2 | - | - | - |
| F2 | 2025-26 | points | 3500 | nb2 | 0.2078 | 0.6042 | 0.0104 | nb2 | - | - | - |
| F2 | 2025-26 | points | 3500 | logit_tail | 0.2079 | 0.6051 | 0.0293 | nb2 | - | - | - |
| F2 | 2025-26 | points | 3500 | xgb_reg | 0.2119 | 0.6139 | 0.0313 | nb2 | +0.0041 | [0.0035, 0.0052] | 0.200 |
| F2 | 2025-26 | points | 3500 | lgbm_reg | 0.2126 | 0.6154 | 0.0302 | nb2 | +0.0048 | [0.0039, 0.0064] | 0.200 |
| F2 | 2025-26 | points | 3500 | xgb_tail | 0.2104 | 0.6101 | 0.0172 | nb2 | +0.0026 | [0.0015, 0.0035] | 0.200 |
| F2 | 2025-26 | points | 3500 | lgbm_tail | 0.2101 | 0.6095 | 0.0243 | nb2 | +0.0022 | [0.0017, 0.0039] | 0.200 |
| F2 | 2025-26 | points | 3500 | xgb_mono | 0.2216 | 0.6390 | 0.1060 | nb2 | +0.0137 | [0.0115, 0.0149] | 0.200 |
| F2 | 2025-26 | points | 3500 | lgbm_mono | 0.2153 | 0.6227 | 0.0639 | nb2 | +0.0075 | [0.0058, 0.0089] | 0.200 |
| F2 | 2025-26 | sog | 3500 | base_rate | 0.2050 | 0.6006 | 0.0301 | nb2 | - | - | - |
| F2 | 2025-26 | sog | 3500 | poisson_glm | 0.1912 | 0.5671 | 0.0553 | nb2 | - | - | - |
| F2 | 2025-26 | sog | 3500 | nb2 | 0.1897 | 0.5618 | 0.0371 | nb2 | - | - | - |
| F2 | 2025-26 | sog | 3500 | logit_tail | 0.1901 | 0.5646 | 0.0343 | nb2 | - | - | - |
| F2 | 2025-26 | sog | 3500 | xgb_reg | 0.1960 | 0.5760 | 0.0627 | nb2 | +0.0064 | [0.0050, 0.0074] | 0.200 |
| F2 | 2025-26 | sog | 3500 | lgbm_reg | 0.1955 | 0.5748 | 0.0603 | nb2 | +0.0058 | [0.0045, 0.0068] | 0.200 |
| F2 | 2025-26 | sog | 3500 | xgb_tail | 0.1904 | 0.5635 | 0.0284 | nb2 | +0.0007 | [-0.0002, 0.0017] | 0.525 |
| F2 | 2025-26 | sog | 3500 | lgbm_tail | 0.1901 | 0.5629 | 0.0237 | nb2 | +0.0004 | [0.0000, 0.0009] | 0.200 |
| F2 | 2025-26 | sog | 3500 | xgb_mono | 0.2362 | 0.6650 | 0.2171 | nb2 | +0.0465 | [0.0409, 0.0518] | 0.200 |
| F2 | 2025-26 | sog | 3500 | lgbm_mono | 0.2074 | 0.6047 | 0.1334 | nb2 | +0.0178 | [0.0138, 0.0211] | 0.200 |
| F3 | 2026-27 | goals | 3500 | base_rate | 0.1277 | 0.4232 | 0.0010 | poisson_glm | - | - | - |
| F3 | 2026-27 | goals | 3500 | poisson_glm | 0.1212 | 0.3984 | 0.0144 | poisson_glm | - | - | - |
| F3 | 2026-27 | goals | 3500 | nb2 | 0.1212 | 0.3984 | 0.0144 | poisson_glm | - | - | - |
| F3 | 2026-27 | goals | 3500 | logit_tail | 0.1227 | 0.4002 | 0.0208 | poisson_glm | - | - | - |
| F3 | 2026-27 | goals | 3500 | xgb_reg | 0.1222 | 0.4027 | 0.0149 | poisson_glm | +0.0011 | [0.0004, 0.0012] | 0.200 |
| F3 | 2026-27 | goals | 3500 | lgbm_reg | 0.1222 | 0.4024 | 0.0173 | poisson_glm | +0.0010 | [0.0003, 0.0014] | 0.200 |
| F3 | 2026-27 | goals | 3500 | xgb_tail | 0.1207 | 0.3966 | 0.0068 | poisson_glm | -0.0005 | [-0.0009, -0.0002] | 1.000 |
| F3 | 2026-27 | goals | 3500 | lgbm_tail | 0.1214 | 0.3988 | 0.0045 | poisson_glm | +0.0002 | [-0.0001, 0.0004] | 0.375 |
| F3 | 2026-27 | goals | 3500 | xgb_mono | 0.1235 | 0.4084 | 0.0455 | poisson_glm | +0.0023 | [0.0013, 0.0032] | 0.200 |
| F3 | 2026-27 | goals | 3500 | lgbm_mono | 0.1221 | 0.4019 | 0.0269 | poisson_glm | +0.0009 | [0.0003, 0.0013] | 0.200 |
| F3 | 2026-27 | assists | 3500 | base_rate | 0.1864 | 0.5599 | 0.0123 | poisson_glm | - | - | - |
| F3 | 2026-27 | assists | 3500 | poisson_glm | 0.1730 | 0.5253 | 0.0150 | poisson_glm | - | - | - |
| F3 | 2026-27 | assists | 3500 | nb2 | 0.1731 | 0.5255 | 0.0155 | poisson_glm | - | - | - |
| F3 | 2026-27 | assists | 3500 | logit_tail | 0.1747 | 0.5306 | 0.0214 | poisson_glm | - | - | - |
| F3 | 2026-27 | assists | 3500 | xgb_reg | 0.1766 | 0.5345 | 0.0343 | poisson_glm | +0.0037 | [0.0032, 0.0044] | 0.200 |
| F3 | 2026-27 | assists | 3500 | lgbm_reg | 0.1768 | 0.5351 | 0.0262 | poisson_glm | +0.0038 | [0.0034, 0.0046] | 0.200 |
| F3 | 2026-27 | assists | 3500 | xgb_tail | 0.1745 | 0.5286 | 0.0218 | poisson_glm | +0.0016 | [0.0014, 0.0019] | 0.200 |
| F3 | 2026-27 | assists | 3500 | lgbm_tail | 0.1745 | 0.5293 | 0.0136 | poisson_glm | +0.0015 | [0.0010, 0.0022] | 0.200 |
| F3 | 2026-27 | assists | 3500 | xgb_mono | 0.1826 | 0.5542 | 0.0871 | poisson_glm | +0.0097 | [0.0077, 0.0099] | 0.200 |
| F3 | 2026-27 | assists | 3500 | lgbm_mono | 0.1790 | 0.5431 | 0.0611 | poisson_glm | +0.0060 | [0.0044, 0.0062] | 0.200 |
| F3 | 2026-27 | points | 3500 | base_rate | 0.2292 | 0.6510 | 0.0110 | poisson_glm | - | - | - |
| F3 | 2026-27 | points | 3500 | poisson_glm | 0.2058 | 0.5995 | 0.0195 | poisson_glm | - | - | - |
| F3 | 2026-27 | points | 3500 | nb2 | 0.2058 | 0.5995 | 0.0195 | poisson_glm | - | - | - |
| F3 | 2026-27 | points | 3500 | logit_tail | 0.2071 | 0.6022 | 0.0311 | poisson_glm | - | - | - |
| F3 | 2026-27 | points | 3500 | xgb_reg | 0.2114 | 0.6126 | 0.0510 | poisson_glm | +0.0056 | [0.0049, 0.0068] | 0.200 |
| F3 | 2026-27 | points | 3500 | lgbm_reg | 0.2115 | 0.6130 | 0.0554 | poisson_glm | +0.0057 | [0.0056, 0.0065] | 0.200 |
| F3 | 2026-27 | points | 3500 | xgb_tail | 0.2090 | 0.6065 | 0.0310 | poisson_glm | +0.0031 | [0.0029, 0.0037] | 0.200 |
| F3 | 2026-27 | points | 3500 | lgbm_tail | 0.2094 | 0.6078 | 0.0247 | poisson_glm | +0.0035 | [0.0031, 0.0043] | 0.200 |
| F3 | 2026-27 | points | 3500 | xgb_mono | 0.2213 | 0.6374 | 0.1153 | poisson_glm | +0.0154 | [0.0144, 0.0172] | 0.200 |
| F3 | 2026-27 | points | 3500 | lgbm_mono | 0.2144 | 0.6191 | 0.0781 | poisson_glm | +0.0086 | [0.0075, 0.0089] | 0.200 |
| F3 | 2026-27 | sog | 3500 | base_rate | 0.2011 | 0.5920 | 0.0130 | nb2 | - | - | - |
| F3 | 2026-27 | sog | 3500 | poisson_glm | 0.1867 | 0.5557 | 0.0292 | nb2 | - | - | - |
| F3 | 2026-27 | sog | 3500 | nb2 | 0.1861 | 0.5534 | 0.0205 | nb2 | - | - | - |
| F3 | 2026-27 | sog | 3500 | logit_tail | 0.1861 | 0.5536 | 0.0194 | nb2 | - | - | - |
| F3 | 2026-27 | sog | 3500 | xgb_reg | 0.1912 | 0.5651 | 0.0452 | nb2 | +0.0051 | [0.0045, 0.0067] | 0.200 |
| F3 | 2026-27 | sog | 3500 | lgbm_reg | 0.1909 | 0.5643 | 0.0461 | nb2 | +0.0048 | [0.0044, 0.0059] | 0.200 |
| F3 | 2026-27 | sog | 3500 | xgb_tail | 0.1876 | 0.5573 | 0.0156 | nb2 | +0.0015 | [0.0011, 0.0020] | 0.200 |
| F3 | 2026-27 | sog | 3500 | lgbm_tail | 0.1875 | 0.5573 | 0.0100 | nb2 | +0.0014 | [0.0011, 0.0021] | 0.200 |
| F3 | 2026-27 | sog | 3500 | xgb_mono | 0.2443 | 0.6815 | 0.2392 | nb2 | +0.0583 | [0.0540, 0.0590] | 0.200 |
| F3 | 2026-27 | sog | 3500 | lgbm_mono | 0.2101 | 0.6098 | 0.1525 | nb2 | +0.0240 | [0.0213, 0.0245] | 0.200 |

**All-threshold panel summary: best baseline vs best GBDT (lowest Brier) per fold/stat/k:**

| fold | test_season | stat | k | n | best_baseline (Brier) | best_GBDT (Brier) | delta_Brier_GBDT_minus_base | CI | q_BH |
|---|---|---|---|---|---|---|---|---|---|
| F1 | 2024-25 | goals | 1 | 3500 | poisson_glm (0.1196) | lgbm_tail (0.1185) | -0.0010 | [-0.0020, -0.0010] | 1.000 |
| F1 | 2024-25 | goals | 2 | 3500 | nb2 (0.0155) | lgbm_reg (0.0155) | 0.0000 | [-0.0001, 0.0001] | 0.375 |
| F1 | 2024-25 | goals | 3 | 3500 | nb2 (0.0020) | lgbm_reg (0.0020) | 0.0000 | [0.0000, 0.0000] | 0.200 |
| F1 | 2024-25 | assists | 1 | 3500 | nb2 (0.1689) | xgb_tail (0.1697) | 0.0007 | [-0.0001, 0.0013] | 0.375 |
| F1 | 2024-25 | assists | 2 | 3500 | poisson_glm (0.0316) | xgb_reg (0.0315) | -0.0001 | [-0.0001, 0.0000] | 0.682 |
| F1 | 2024-25 | assists | 3 | 3500 | poisson_glm (0.0028) | xgb_reg (0.0028) | -0.0000 | [-0.0000, 0.0001] | 0.846 |
| F1 | 2024-25 | points | 1 | 3500 | nb2 (0.2024) | xgb_tail (0.2029) | 0.0005 | [-0.0009, 0.0010] | 0.682 |
| F1 | 2024-25 | points | 2 | 3500 | poisson_glm (0.0687) | xgb_reg (0.0692) | 0.0004 | [-0.0001, 0.0010] | 0.375 |
| F1 | 2024-25 | points | 3 | 3500 | poisson_glm (0.0148) | xgb_reg (0.0148) | 0.0000 | [-0.0001, 0.0003] | 0.525 |
| F1 | 2024-25 | sog | 1 | 3500 | nb2 (0.1769) | xgb_tail (0.1780) | 0.0011 | [0.0010, 0.0017] | 0.200 |
| F1 | 2024-25 | sog | 2 | 3500 | nb2 (0.2134) | xgb_tail (0.2174) | 0.0040 | [0.0029, 0.0054] | 0.200 |
| F1 | 2024-25 | sog | 3 | 3500 | nb2 (0.1533) | xgb_tail (0.1558) | 0.0025 | [0.0015, 0.0039] | 0.200 |
| F1 | 2024-25 | sog | 4 | 3500 | nb2 (0.0864) | xgb_tail (0.0871) | 0.0007 | [0.0000, 0.0011] | 0.375 |
| F1 | 2024-25 | sog | 5 | 3500 | nb2 (0.0432) | xgb_tail (0.0440) | 0.0008 | [0.0003, 0.0011] | 0.200 |
| F1 | 2024-25 | sog | 6 | 3500 | nb2 (0.0211) | lgbm_tail (0.0213) | 0.0002 | [-0.0002, 0.0002] | 0.682 |
| F2 | 2025-26 | goals | 1 | 3500 | poisson_glm (0.1230) | xgb_tail (0.1230) | -0.0000 | [-0.0004, 0.0005] | 0.682 |
| F2 | 2025-26 | goals | 2 | 3500 | poisson_glm (0.0139) | xgb_reg (0.0139) | 0.0000 | [-0.0001, 0.0000] | 0.846 |
| F2 | 2025-26 | goals | 3 | 3500 | nb2 (0.0023) | xgb_reg (0.0023) | 0.0000 | [-0.0000, 0.0000] | 0.525 |
| F2 | 2025-26 | assists | 1 | 3500 | logit_tail (0.1688) | lgbm_tail (0.1704) | 0.0016 | [0.0010, 0.0020] | 0.200 |
| F2 | 2025-26 | assists | 2 | 3500 | nb2 (0.0411) | lgbm_tail (0.0415) | 0.0004 | [0.0003, 0.0005] | 0.200 |
| F2 | 2025-26 | assists | 3 | 3500 | nb2 (0.0084) | lgbm_reg (0.0084) | 0.0001 | [0.0000, 0.0001] | 0.200 |
| F2 | 2025-26 | points | 1 | 3500 | nb2 (0.2078) | lgbm_tail (0.2101) | 0.0022 | [0.0017, 0.0039] | 0.200 |
| F2 | 2025-26 | points | 2 | 3500 | logit_tail (0.0743) | lgbm_tail (0.0766) | 0.0022 | [0.0016, 0.0024] | 0.200 |
| F2 | 2025-26 | points | 3 | 3500 | nb2 (0.0212) | lgbm_tail (0.0216) | 0.0003 | [0.0002, 0.0005] | 0.200 |
| F2 | 2025-26 | sog | 1 | 3500 | nb2 (0.1897) | lgbm_tail (0.1901) | 0.0004 | [0.0000, 0.0009] | 0.200 |
| F2 | 2025-26 | sog | 2 | 3500 | nb2 (0.2149) | lgbm_tail (0.2157) | 0.0008 | [0.0004, 0.0010] | 0.200 |
| F2 | 2025-26 | sog | 3 | 3500 | nb2 (0.1484) | lgbm_tail (0.1500) | 0.0016 | [0.0008, 0.0020] | 0.200 |
| F2 | 2025-26 | sog | 4 | 3500 | poisson_glm (0.0764) | lgbm_tail (0.0775) | 0.0011 | [0.0007, 0.0015] | 0.200 |
| F2 | 2025-26 | sog | 5 | 3500 | poisson_glm (0.0355) | lgbm_tail (0.0358) | 0.0003 | [0.0002, 0.0005] | 0.200 |
| F2 | 2025-26 | sog | 6 | 3500 | poisson_glm (0.0151) | xgb_reg (0.0151) | 0.0001 | [-0.0003, 0.0002] | 0.682 |
| F3 | 2026-27 | goals | 1 | 3500 | poisson_glm (0.1212) | xgb_tail (0.1207) | -0.0005 | [-0.0009, -0.0002] | 1.000 |
| F3 | 2026-27 | goals | 2 | 3500 | logit_tail (0.0150) | xgb_reg (0.0150) | 0.0000 | [-0.0001, 0.0001] | 0.525 |
| F3 | 2026-27 | goals | 3 | 3500 | logit_tail (0.0023) | xgb_reg (0.0023) | 0.0000 | [-0.0000, 0.0000] | 0.525 |
| F3 | 2026-27 | assists | 1 | 3500 | poisson_glm (0.1730) | lgbm_tail (0.1745) | 0.0015 | [0.0010, 0.0022] | 0.200 |
| F3 | 2026-27 | assists | 2 | 3500 | poisson_glm (0.0359) | lgbm_reg (0.0361) | 0.0002 | [0.0001, 0.0004] | 0.200 |
| F3 | 2026-27 | assists | 3 | 3500 | nb2 (0.0056) | lgbm_tail (0.0056) | 0.0000 | [0.0000, 0.0001] | 0.200 |
| F3 | 2026-27 | points | 1 | 3500 | poisson_glm (0.2058) | xgb_tail (0.2090) | 0.0031 | [0.0029, 0.0037] | 0.200 |
| F3 | 2026-27 | points | 2 | 3500 | nb2 (0.0722) | lgbm_tail (0.0726) | 0.0004 | [-0.0006, 0.0012] | 0.375 |
| F3 | 2026-27 | points | 3 | 3500 | poisson_glm (0.0154) | lgbm_reg (0.0155) | 0.0002 | [-0.0001, 0.0002] | 0.525 |
| F3 | 2026-27 | sog | 1 | 3500 | nb2 (0.1861) | lgbm_tail (0.1875) | 0.0014 | [0.0011, 0.0021] | 0.200 |
| F3 | 2026-27 | sog | 2 | 3500 | logit_tail (0.2123) | lgbm_tail (0.2154) | 0.0031 | [0.0015, 0.0052] | 0.200 |
| F3 | 2026-27 | sog | 3 | 3500 | logit_tail (0.1440) | xgb_tail (0.1472) | 0.0033 | [0.0017, 0.0043] | 0.200 |
| F3 | 2026-27 | sog | 4 | 3500 | nb2 (0.0804) | lgbm_tail (0.0811) | 0.0007 | [-0.0002, 0.0011] | 0.375 |
| F3 | 2026-27 | sog | 5 | 3500 | poisson_glm (0.0335) | xgb_reg (0.0340) | 0.0004 | [0.0001, 0.0009] | 0.200 |
| F3 | 2026-27 | sog | 6 | 3500 | poisson_glm (0.0142) | xgb_reg (0.0143) | 0.0000 | [-0.0001, 0.0001] | 0.525 |

Panel GBDT-vs-best-baseline comparisons: 270 model×cell tests; 8 have point-estimate better Brier than the cell's best baseline; 0 have raw p<=0.05 (delta<0); 0 survive BH q<0.05. Per fold/model (cells where GBDT Brier < best baseline / cells with q<0.05 out of cells):

| fold | model | Brier_better_than_best_base_cells | BH_q<0.05_cells |
|---|---|---|---|
| F1 | xgb_reg | 2/15 | 0/15 |
| F1 | lgbm_reg | 1/15 | 0/15 |
| F1 | xgb_tail | 1/15 | 0/15 |
| F1 | lgbm_tail | 1/15 | 0/15 |
| F1 | xgb_mono | 0/15 | 0/15 |
| F1 | lgbm_mono | 1/15 | 0/15 |
| F2 | xgb_reg | 0/15 | 0/15 |
| F2 | lgbm_reg | 0/15 | 0/15 |
| F2 | xgb_tail | 1/15 | 0/15 |
| F2 | lgbm_tail | 0/15 | 0/15 |
| F2 | xgb_mono | 0/15 | 0/15 |
| F2 | lgbm_mono | 0/15 | 0/15 |
| F3 | xgb_reg | 0/15 | 0/15 |
| F3 | lgbm_reg | 0/15 | 0/15 |
| F3 | xgb_tail | 1/15 | 0/15 |
| F3 | lgbm_tail | 0/15 | 0/15 |
| F3 | xgb_mono | 0/15 | 0/15 |
| F3 | lgbm_mono | 0/15 | 0/15 |

Interpretation: any GBDT that beats the best parametric baseline out of sample is not the same as beating the market. GBDT panel models often reduce Brier vs the unconditional base rate because they use TOI/PP/usage, but the cells where they beat the best baseline after BH are limited and model-specific; see the contract/market results below for the decisive test.

### 7.1 Book-priced contract evaluation (ALL points+SOG rows, `books>=2`)

Selection rule: both sides priced, choose side with positive expected value after fee (`p_side - (ask + fee) > 0`); n_selected is the number of legs the model would select; ROI is fee-adjusted. `delta_Brier` = model minus market fair Brier (negative = model better); `q_beats_market` = BH q across contracts+residual model×scope comparisons for `p_model_beats_market` (P(delta_Brier<=0)); `q_ROI` is BH across ROI tests. Models include the 10 panel models plus market_fair and residual-vs-market models.

**F1 (2024-25) contracts — ALL scope:**

| model | n | games | Brier | LogLoss | ECE | Brier_market | delta_Brier | CI | q_beats_mkt | n_sel | sel_hit | ROI_% | ROI_CI_pp | q_ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| base_rate | 138 | 66 | 0.2890 | 0.7860 | 0.1900 | 0.2396 | 0.0494 | [0.0275, 0.0589] | 0.386 | 112 | 42.0% | -19.44% | [-39.65, -8.81] | 1.000 |
| poisson_glm | 138 | 66 | 0.2403 | 0.6732 | 0.0707 | 0.2396 | 0.0007 | [-0.0015, 0.0134] | 0.757 | 66 | 56.1% | +1.88% | [-4.15, 9.35] | 1.000 |
| nb2 | 138 | 66 | 0.2420 | 0.6767 | 0.0834 | 0.2396 | 0.0024 | [-0.0063, 0.0064] | 0.757 | 66 | 54.5% | -0.81% | [-8.00, 12.81] | 1.000 |
| logit_tail | 138 | 66 | 0.2485 | 0.6919 | 0.0663 | 0.2396 | 0.0089 | [0.0061, 0.0264] | 0.386 | 81 | 53.1% | -6.35% | [-14.30, 11.07] | 1.000 |
| xgb_reg | 138 | 66 | 0.2593 | 0.7128 | 0.1249 | 0.2396 | 0.0197 | [0.0130, 0.0282] | 0.386 | 84 | 45.2% | -13.71% | [-22.16, 2.92] | 1.000 |
| lgbm_reg | 138 | 66 | 0.2610 | 0.7167 | 0.1304 | 0.2396 | 0.0215 | [0.0059, 0.0329] | 0.386 | 84 | 41.7% | -22.25% | [-42.43, -9.61] | 1.000 |
| xgb_tail | 138 | 66 | 0.2499 | 0.6927 | 0.0965 | 0.2396 | 0.0103 | [-0.0034, 0.0324] | 0.607 | 80 | 51.2% | -5.30% | [-19.02, 0.75] | 1.000 |
| lgbm_tail | 138 | 66 | 0.2513 | 0.6953 | 0.1064 | 0.2396 | 0.0117 | [0.0015, 0.0169] | 0.386 | 86 | 43.0% | -18.92% | [-28.73, -13.19] | 1.000 |
| xgb_mono | 138 | 66 | 0.2575 | 0.7074 | 0.1518 | 0.2396 | 0.0179 | [0.0129, 0.0280] | 0.386 | 111 | 48.6% | -11.92% | [-18.74, -1.62] | 1.000 |
| lgbm_mono | 138 | 66 | 0.2577 | 0.7076 | 0.1615 | 0.2396 | 0.0181 | [0.0103, 0.0303] | 0.386 | 113 | 45.1% | -17.96% | [-22.69, -4.45] | 1.000 |
| market_fair | 138 | 66 | 0.2396 | 0.6717 | 0.0848 | 0.2396 | 0.0000 | [0.0000, 0.0000] | 1.000 | 0 | na | na | na | na |
| resid_logit | 138 | 66 | 0.4148 | 1.5978 | 0.3794 | 0.2396 | 0.1753 | [0.1380, 0.2023] | 0.386 | 132 | 47.7% | -15.60% | [-19.42, -7.25] | 1.000 |
| xgb_mkt_feat | 138 | 66 | 0.2385 | 0.6682 | 0.1001 | 0.2396 | -0.0011 | [-0.0055, 0.0024] | 0.971 | 34 | 55.9% | +6.73% | [-24.38, 3.70] | 1.000 |
| lgbm_mkt_feat | 138 | 66 | 0.2415 | 0.6747 | 0.1108 | 0.2396 | 0.0019 | [-0.0031, 0.0036] | 0.757 | 22 | 45.5% | -1.69% | [-55.22, 18.98] | 1.000 |
| xgb_mkt_off | 138 | 66 | 0.2398 | 0.6718 | 0.0997 | 0.2396 | 0.0002 | [-0.0010, 0.0014] | 0.607 | 0 | na | na | na | na |
| lgbm_mkt_off | 138 | 66 | 0.2376 | 0.6678 | 0.0563 | 0.2396 | -0.0020 | [-0.0030, 0.0000] | 0.971 | 0 | na | na | na | na |
| xgb_resid_reg | 138 | 66 | 0.2401 | 0.6726 | 0.0829 | 0.2396 | 0.0005 | [-0.0016, 0.0035] | 0.971 | 11 | 27.3% | -49.88% | [-94.48, 3.70] | 1.000 |
| lgbm_resid_reg | 138 | 66 | 0.2405 | 0.6730 | 0.0964 | 0.2396 | 0.0009 | [-0.0025, 0.0022] | 0.857 | 4 | 25.0% | -48.47% | [-100.00, -2.09] | 1.000 |

**F2 (2025-26) contracts — ALL scope:**

| model | n | games | Brier | LogLoss | ECE | Brier_market | delta_Brier | CI | q_beats_mkt | n_sel | sel_hit | ROI_% | ROI_CI_pp | q_ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| base_rate | 123 | 63 | 0.2408 | 0.6797 | 0.0715 | 0.2461 | -0.0053 | [-0.0244, 0.0099] | 0.857 | 102 | 57.8% | +9.50% | [-12.42, 16.40] | 1.000 |
| poisson_glm | 123 | 63 | 0.2478 | 0.6894 | 0.0901 | 0.2461 | 0.0017 | [-0.0079, 0.0041] | 0.857 | 60 | 56.7% | -0.67% | [-5.72, 10.27] | 1.000 |
| nb2 | 123 | 63 | 0.2474 | 0.6885 | 0.0923 | 0.2461 | 0.0013 | [-0.0086, 0.0070] | 0.857 | 54 | 51.9% | -7.48% | [-35.53, -3.99] | 1.000 |
| logit_tail | 123 | 63 | 0.2463 | 0.7116 | 0.1109 | 0.2461 | 0.0002 | [-0.0136, 0.0150] | 0.857 | 75 | 56.0% | +1.88% | [-14.48, 20.49] | 1.000 |
| xgb_reg | 123 | 63 | 0.2415 | 0.6757 | 0.0658 | 0.2461 | -0.0046 | [-0.0153, 0.0034] | 0.971 | 68 | 57.4% | +11.36% | [-0.17, 29.99] | 1.000 |
| lgbm_reg | 123 | 63 | 0.2433 | 0.6805 | 0.0407 | 0.2461 | -0.0028 | [-0.0110, 0.0083] | 0.971 | 73 | 56.2% | +8.24% | [-8.62, 17.37] | 1.000 |
| xgb_tail | 123 | 63 | 0.2518 | 0.6976 | 0.0875 | 0.2461 | 0.0057 | [-0.0023, 0.0087] | 0.607 | 59 | 45.8% | -15.51% | [-45.32, -2.04] | 1.000 |
| lgbm_tail | 123 | 63 | 0.2501 | 0.6933 | 0.0906 | 0.2461 | 0.0040 | [-0.0099, 0.0264] | 0.757 | 58 | 50.0% | -9.92% | [-15.40, 10.39] | 1.000 |
| xgb_mono | 123 | 63 | 0.2485 | 0.6936 | 0.0572 | 0.2461 | 0.0024 | [-0.0139, 0.0255] | 0.857 | 109 | 53.2% | -0.89% | [-10.75, 10.31] | 1.000 |
| lgbm_mono | 123 | 63 | 0.2551 | 0.7058 | 0.0982 | 0.2461 | 0.0090 | [-0.0038, 0.0279] | 0.607 | 92 | 50.0% | -6.19% | [-31.18, 5.92] | 1.000 |
| market_fair | 123 | 63 | 0.2461 | 0.6855 | 0.0849 | 0.2461 | 0.0000 | [0.0000, 0.0000] | 1.000 | 0 | na | na | na | na |
| resid_logit | 123 | 63 | 0.3083 | 0.8831 | 0.2511 | 0.2461 | 0.0622 | [0.0385, 0.0818] | 0.386 | 104 | 50.0% | -9.23% | [-23.76, -1.79] | 1.000 |
| xgb_mkt_feat | 123 | 63 | 0.2397 | 0.6725 | 0.1145 | 0.2461 | -0.0065 | [-0.0104, -0.0032] | 1.000 | 26 | 57.7% | +26.40% | [13.61, 48.98] | 1.000 |
| lgbm_mkt_feat | 123 | 63 | 0.2620 | 0.7181 | 0.1374 | 0.2461 | 0.0159 | [-0.0009, 0.0143] | 0.607 | 64 | 39.1% | -20.86% | [-29.47, -10.61] | 1.000 |
| xgb_mkt_off | 123 | 63 | 0.2444 | 0.6820 | 0.0690 | 0.2461 | -0.0017 | [-0.0036, -0.0012] | 1.000 | 0 | na | na | na | na |
| lgbm_mkt_off | 123 | 63 | 0.2754 | 0.7471 | 0.1836 | 0.2461 | 0.0293 | [0.0262, 0.0496] | 0.386 | 67 | 34.3% | -37.94% | [-51.84, -23.25] | 1.000 |
| xgb_resid_reg | 123 | 63 | 0.2710 | 0.7391 | 0.1816 | 0.2461 | 0.0249 | [0.0095, 0.0417] | 0.386 | 69 | 43.5% | -23.75% | [-37.76, -21.48] | 1.000 |
| lgbm_resid_reg | 123 | 63 | 0.2646 | 0.7241 | 0.1616 | 0.2461 | 0.0185 | [0.0162, 0.0261] | 0.386 | 56 | 37.5% | -34.40% | [-51.43, -35.59] | 1.000 |

**F3 (2026-27) contracts — ALL scope:**

| model | n | games | Brier | LogLoss | ECE | Brier_market | delta_Brier | CI | q_beats_mkt | n_sel | sel_hit | ROI_% | ROI_CI_pp | q_ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| base_rate | 258 | 85 | 0.2716 | 0.7488 | 0.1288 | 0.2411 | 0.0305 | [0.0026, 0.0485] | 0.386 | 195 | 48.2% | -11.16% | [-13.15, -3.64] | 1.000 |
| poisson_glm | 258 | 85 | 0.2478 | 0.6900 | 0.0459 | 0.2411 | 0.0067 | [-0.0004, 0.0144] | 0.607 | 112 | 52.7% | -5.60% | [-20.22, -1.61] | 1.000 |
| nb2 | 258 | 85 | 0.2478 | 0.6899 | 0.0421 | 0.2411 | 0.0067 | [0.0002, 0.0128] | 0.607 | 117 | 51.3% | -8.04% | [-23.18, 1.45] | 1.000 |
| logit_tail | 258 | 85 | 0.2504 | 0.6955 | 0.0704 | 0.2411 | 0.0093 | [0.0057, 0.0159] | 0.386 | 151 | 53.6% | -7.91% | [-23.84, 0.87] | 1.000 |
| xgb_reg | 258 | 85 | 0.2580 | 0.7128 | 0.0757 | 0.2411 | 0.0169 | [0.0050, 0.0171] | 0.386 | 146 | 46.6% | -13.88% | [-22.83, -17.10] | 1.000 |
| lgbm_reg | 258 | 85 | 0.2562 | 0.7092 | 0.0796 | 0.2411 | 0.0151 | [0.0117, 0.0331] | 0.386 | 139 | 46.8% | -13.38% | [-29.75, -13.42] | 1.000 |
| xgb_tail | 258 | 85 | 0.2574 | 0.7103 | 0.0894 | 0.2411 | 0.0163 | [0.0134, 0.0240] | 0.386 | 127 | 40.2% | -26.27% | [-31.56, -15.89] | 1.000 |
| lgbm_tail | 258 | 85 | 0.2578 | 0.7108 | 0.0859 | 0.2411 | 0.0167 | [0.0108, 0.0207] | 0.386 | 143 | 45.5% | -18.52% | [-22.13, -18.04] | 1.000 |
| xgb_mono | 258 | 85 | 0.2678 | 0.7346 | 0.1411 | 0.2411 | 0.0267 | [0.0113, 0.0403] | 0.386 | 236 | 52.5% | -10.22% | [-15.95, -4.77] | 1.000 |
| lgbm_mono | 258 | 85 | 0.2626 | 0.7216 | 0.1097 | 0.2411 | 0.0215 | [0.0145, 0.0300] | 0.386 | 203 | 50.7% | -13.21% | [-18.06, -9.04] | 1.000 |
| market_fair | 258 | 85 | 0.2411 | 0.6747 | 0.0412 | 0.2411 | 0.0000 | [0.0000, 0.0000] | 1.000 | 0 | na | na | na | na |
| resid_logit | 258 | 85 | 0.2925 | 0.8505 | 0.1856 | 0.2411 | 0.0514 | [0.0375, 0.0845] | 0.386 | 213 | 54.9% | -2.55% | [-11.50, 3.88] | 1.000 |
| xgb_mkt_feat | 258 | 85 | 0.2446 | 0.6824 | 0.0263 | 0.2411 | 0.0035 | [-0.0018, 0.0046] | 0.607 | 57 | 40.4% | -12.83% | [-17.28, 1.86] | 1.000 |
| lgbm_mkt_feat | 258 | 85 | 0.2452 | 0.6835 | 0.0209 | 0.2411 | 0.0041 | [-0.0030, 0.0051] | 0.857 | 119 | 41.2% | -7.41% | [-23.26, 2.89] | 1.000 |
| xgb_mkt_off | 258 | 85 | 0.2415 | 0.6755 | 0.0463 | 0.2411 | 0.0004 | [-0.0008, 0.0016] | 0.857 | 0 | na | na | na | na |
| lgbm_mkt_off | 258 | 85 | 0.2459 | 0.6848 | 0.0434 | 0.2411 | 0.0048 | [0.0044, 0.0075] | 0.386 | 88 | 39.8% | -26.26% | [-51.83, -11.01] | 1.000 |
| xgb_resid_reg | 258 | 85 | 0.2456 | 0.6844 | 0.0474 | 0.2411 | 0.0045 | [0.0028, 0.0071] | 0.386 | 98 | 43.9% | -18.26% | [-26.50, -10.38] | 1.000 |
| lgbm_resid_reg | 258 | 85 | 0.2431 | 0.6793 | 0.0433 | 0.2411 | 0.0020 | [-0.0004, 0.0022] | 0.757 | 78 | 46.2% | -10.64% | [-17.60, -0.52] | 1.000 |

**Contracts ALL-scope market-beat summary:** 54 model×fold tests; 7 have lower point Brier than market fair; 0 have raw p<=0.05; 0 survive BH q<0.05 vs market fair. Positive selection ROI with raw p<=0.05: 0; survive BH q<0.05 on ROI: 0.
Per-market (points vs SOG) contract model results are in `fs_nhl_work/a37_model1/000/output/contracts_metrics.csv` and `resid_metrics.csv` (`scope` = `player_points` or `player_shots_on_goal`). No model has a positive fee-adjusted selection ROI with BH q<0.05 across all three OOS seasons in the ALL scope; the residual-vs-market models do not beat the market out of sample in every test season.

### 7.2 Calibration by price bucket (contracts, ALL rows, aggregated across folds)

| model | price_bucket | n | mean_pred | hit_rate | calib_gap_hit_minus_pred |
|---|---|---|---|---|---|
| market_fair | [0.1,0.2) | 1 | 0.1968 | 0.0000 | -0.1968 |
| market_fair | [0.2,0.3) | 8 | 0.2792 | 0.1250 | -0.1542 |
| market_fair | [0.3,0.4) | 92 | 0.3616 | 0.4022 | 0.0406 |
| market_fair | [0.4,0.5) | 183 | 0.4467 | 0.4317 | -0.0150 |
| market_fair | [0.5,0.6) | 189 | 0.5516 | 0.5450 | -0.0066 |
| market_fair | [0.6,0.7) | 46 | 0.6295 | 0.5435 | -0.0861 |
| xgb_tail | [0.1,0.2) | 5 | 0.1698 | 0.4000 | 0.2302 |
| xgb_tail | [0.2,0.3) | 62 | 0.2618 | 0.3226 | 0.0608 |
| xgb_tail | [0.3,0.4) | 131 | 0.3493 | 0.4809 | 0.1316 |
| xgb_tail | [0.4,0.5) | 164 | 0.4487 | 0.4939 | 0.0452 |
| xgb_tail | [0.5,0.6) | 125 | 0.5480 | 0.5200 | -0.0280 |
| xgb_tail | [0.6,0.7) | 32 | 0.6329 | 0.4375 | -0.1954 |
| lgbm_tail | [0.1,0.2) | 5 | 0.1733 | 0.2000 | 0.0267 |
| lgbm_tail | [0.2,0.3) | 58 | 0.2662 | 0.3276 | 0.0613 |
| lgbm_tail | [0.3,0.4) | 158 | 0.3534 | 0.4810 | 0.1277 |
| lgbm_tail | [0.4,0.5) | 155 | 0.4464 | 0.4839 | 0.0375 |
| lgbm_tail | [0.5,0.6) | 95 | 0.5485 | 0.5158 | -0.0327 |
| lgbm_tail | [0.6,0.7) | 48 | 0.6330 | 0.5208 | -0.1121 |
| xgb_mono | [0.1,0.2) | 38 | 0.1719 | 0.2895 | 0.1176 |
| xgb_mono | [0.2,0.3) | 105 | 0.2555 | 0.4381 | 0.1826 |
| xgb_mono | [0.3,0.4) | 209 | 0.3531 | 0.4641 | 0.1110 |
| xgb_mono | [0.4,0.5) | 138 | 0.4437 | 0.5507 | 0.1070 |
| xgb_mono | [0.5,0.6) | 29 | 0.5338 | 0.5172 | -0.0165 |
| lgbm_mono | [0.1,0.2) | 13 | 0.1781 | 0.1538 | -0.0242 |
| lgbm_mono | [0.2,0.3) | 104 | 0.2581 | 0.4327 | 0.1746 |
| lgbm_mono | [0.3,0.4) | 197 | 0.3497 | 0.4772 | 0.1274 |
| lgbm_mono | [0.4,0.5) | 132 | 0.4476 | 0.5303 | 0.0827 |
| lgbm_mono | [0.5,0.6) | 71 | 0.5344 | 0.4789 | -0.0555 |
| lgbm_mono | [0.6,0.7) | 2 | 0.6030 | 0.0000 | -0.6030 |
| xgb_mkt_feat | [0.2,0.3) | 10 | 0.2682 | 0.0000 | -0.2682 |
| xgb_mkt_feat | [0.3,0.4) | 62 | 0.3260 | 0.3871 | 0.0611 |
| xgb_mkt_feat | [0.4,0.5) | 285 | 0.4520 | 0.4491 | -0.0028 |
| xgb_mkt_feat | [0.5,0.6) | 162 | 0.5420 | 0.5741 | 0.0320 |
| lgbm_mkt_feat | [0.2,0.3) | 11 | 0.2903 | 0.0000 | -0.2903 |
| lgbm_mkt_feat | [0.3,0.4) | 26 | 0.3486 | 0.4615 | 0.1130 |
| lgbm_mkt_feat | [0.4,0.5) | 262 | 0.4577 | 0.4656 | 0.0079 |
| lgbm_mkt_feat | [0.5,0.6) | 188 | 0.5393 | 0.5160 | -0.0233 |
| lgbm_mkt_feat | [0.6,0.7) | 32 | 0.6264 | 0.4375 | -0.1889 |

ECE columns in the contract tables above summarize calibration; the bucket table shows no model systematically improves market calibration across buckets, and residual models show worse ECE in the quick/full pattern (market price is a strong anchor; adding features/offset/regressing residuals does not improve calibration consistently).

### 7.3 F3 KXNHLPTS points forward — model comparison (fold-3 frozen models)

| model | n | games | Brier | LogLoss | ECE | Brier_ask | Brier_mid | delta_Brier_vs_mid | CI | q_beats_mkt | n_sel | sel_hit | ROI_% | ROI_CI_pp | q_ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| base_rate | 188 | 88 | 0.1539 | 0.5076 | 0.0853 | 0.1434 | 0.1439 | 0.0101 | [0.0058, 0.0170] | 0.218 | 139 | 72.7% | -5.06% | [-11.14, 4.41] | 1.000 |
| poisson_glm | 188 | 88 | 0.1485 | 0.4731 | 0.0824 | 0.1434 | 0.1439 | 0.0046 | [0.0032, 0.0087] | 0.218 | 126 | 60.3% | -10.15% | [-19.82, 2.40] | 1.000 |
| nb2 | 188 | 88 | 0.1485 | 0.4731 | 0.0824 | 0.1434 | 0.1439 | 0.0046 | [0.0028, 0.0121] | 0.218 | 126 | 60.3% | -10.15% | [-19.82, 2.40] | 1.000 |
| logit_tail | 188 | 88 | 0.1473 | 0.4650 | 0.0466 | 0.1434 | 0.1439 | 0.0034 | [-0.0049, 0.0014] | 0.833 | 123 | 51.2% | -2.38% | [-16.72, 18.49] | 1.000 |
| xgb_reg | 188 | 88 | 0.1498 | 0.4809 | 0.0731 | 0.1434 | 0.1439 | 0.0059 | [0.0016, 0.0102] | 0.218 | 135 | 74.1% | -6.46% | [-12.89, -2.55] | 1.000 |
| lgbm_reg | 188 | 88 | 0.1481 | 0.4751 | 0.0681 | 0.1434 | 0.1439 | 0.0042 | [0.0016, 0.0102] | 0.218 | 139 | 71.2% | -3.40% | [-11.69, 9.98] | 1.000 |
| xgb_tail | 188 | 88 | 0.1529 | 0.5008 | 0.0753 | 0.1434 | 0.1439 | 0.0090 | [0.0038, 0.0135] | 0.218 | 140 | 64.3% | -14.91% | [-23.34, -2.17] | 1.000 |
| lgbm_tail | 188 | 88 | 0.1500 | 0.4841 | 0.0620 | 0.1434 | 0.1439 | 0.0061 | [0.0001, 0.0090] | 0.405 | 142 | 64.1% | -14.82% | [-25.55, -14.26] | 1.000 |
| xgb_mono | 188 | 88 | 0.1557 | 0.4861 | 0.0437 | 0.1434 | 0.1439 | 0.0119 | [0.0047, 0.0254] | 0.218 | 139 | 43.9% | -14.54% | [-21.29, 7.52] | 1.000 |
| lgbm_mono | 188 | 88 | 0.1550 | 0.4876 | 0.0583 | 0.1434 | 0.1439 | 0.0112 | [0.0068, 0.0154] | 0.218 | 137 | 54.7% | -16.19% | [-25.81, -7.24] | 1.000 |
| resid_logit | 188 | 88 | 0.1910 | 0.6173 | 0.1506 | 0.1434 | 0.1439 | 0.0471 | [0.0295, 0.0487] | 0.218 | 166 | 57.8% | -10.79% | [-14.27, -0.47] | 1.000 |
| xgb_mkt_feat | 188 | 88 | 0.1726 | 0.5325 | 0.1269 | 0.1434 | 0.1439 | 0.0288 | [0.0204, 0.0376] | 0.218 | 167 | 16.2% | -11.30% | [-15.04, 10.76] | 1.000 |
| lgbm_mkt_feat | 188 | 88 | 0.1660 | 0.5171 | 0.1453 | 0.1434 | 0.1439 | 0.0222 | [0.0152, 0.0400] | 0.218 | 176 | 18.8% | -8.12% | [-20.31, -0.96] | 1.000 |
| xgb_mkt_off | 188 | 88 | 0.1448 | 0.4568 | 0.0472 | 0.1434 | 0.1439 | 0.0009 | [0.0005, 0.0030] | 0.218 | 0 | na | na | na | na |
| lgbm_mkt_off | 188 | 88 | 0.1439 | 0.4561 | 0.0394 | 0.1434 | 0.1439 | 0.0001 | [-0.0021, 0.0022] | 0.833 | 86 | 66.3% | -9.91% | [-7.77, 2.94] | 1.000 |
| xgb_resid_reg | 188 | 88 | 0.1500 | 0.5026 | 0.0852 | 0.1434 | 0.1439 | 0.0061 | [0.0013, 0.0102] | 0.218 | 166 | 80.7% | -6.16% | [-10.63, -2.69] | 1.000 |
| lgbm_resid_reg | 188 | 88 | 0.1425 | 0.4524 | 0.0570 | 0.1434 | 0.1439 | -0.0014 | [-0.0037, 0.0027] | 0.567 | 114 | 61.4% | -12.23% | [-28.94, 4.06] | 1.000 |

F3 model comparison: lowest Brier is lgbm_resid_reg (Brier 0.1425) vs market ask 0.1434 and mid 0.1439. No model has a positive selection ROI with BH q<0.05; the 14-date gate caveat applies. The F3 forward step does not overturn the conclusion: the market price is hard to beat out of sample in every test season.

**Pass/fail against the required bar — does any GBDT beat the baseline AND the market out of sample in every test season?**

- **No GBDT passes.** Across the tested GBDTs and all three OOS seasons, models that beat the best baseline in some panel cells and models that beat the market in some contract cells are not the same and none achieves both with BH q<0.05 in every test season. `pass_models = []`.
- Panel best-baseline BH survivors by model: {'xgb_reg': 0, 'lgbm_reg': 0, 'xgb_tail': 0, 'lgbm_tail': 0, 'xgb_mono': 0, 'lgbm_mono': 0}.
- Contracts ALL-scope market BH survivors by model: {'xgb_reg': 0, 'lgbm_reg': 0, 'xgb_tail': 0, 'lgbm_tail': 0, 'xgb_mono': 0, 'lgbm_mono': 0, 'xgb_mkt_feat': 0, 'lgbm_mkt_feat': 0, 'xgb_mkt_off': 0, 'lgbm_mkt_off': 0, 'xgb_resid_reg': 0, 'lgbm_resid_reg': 0} (out of 3 fold×scope ALL tests per model).
- Residual-vs-market models (market feature, market offset, residual regressor) do not beat market fair Brier with BH q<0.05 in every test season, and their selected-leg ROI is not positive/significant after fees. GBDTs beat parametric baselines in some panel cells but **the market price is the harder benchmark and no GBDT beats it OOS in every test season**.

## 8. Prior study and missing files

The prompt references a prior single-season study `nhl_assists_goals_model.md` and `nhl_ag_*` files in `research/freebuff_runs/`. Those files are **absent** from the current folder (verified by directory listing); the only prior summary available is in `MASTER_FINDINGS.md`: NO 2+ goals 98.3%, NO 2+ assists 97.2%, NO 1+ assists unreliable; NB2 beats base rate OOS Brier (1+ goals -0.00265 CI [-0.00393,-0.00137]; 1+ assists -0.00414 CI [-0.00647,-0.00199]); versus 124 Kalshi NO legs model Brier 0.1097 vs ask 0.1077 (diff +0.0020, CI [-0.0019,+0.0060]), NO EDGE. This multi-season study reproduces the reliability of high-threshold NO base rates and finds no market edge; it cannot read the missing prior files, so no claim is made about their exact tables.

## 9. Limitations and validation-guardrail notes

- No historical book prices exist for goals or assists; those alt-line results are base-rate evidence only. Book contracts cover points and SOG only, and 2026-27 book coverage ends 2026-10-20.
- The frozen feature panel ends 2026-12-22 while raw box scores extend to 2026-12-26; no 2026-27 panel outcomes after Dec 22 are included. 2026-27 travel/tz/east-shift/trip/homecoming/PDO/SH features are ~75.3% missing and median-imputed for linear baselines; GBDTs use NaN handling. Backup features are 13.4% missing.
- F3 KXNHLPTS has only 14 settled ET dates, below the 15-date per-cell gate (disclosed in section 2); KXNHLSOG is absent. Sidecar has 9 ET dates. The real-ticket points NO subset is single-date (2026-11-28) and not cross-date BH-corrected; the pooled all-ask real-ticket ROI CI crosses zero.
- Multiple testing is severe (144 base cells, 2,352 panel filter cells, 702 book filter cells, 86 F3 filter cells, and model×threshold cells); BH q-values are reported. Many panel filter q<0.05 results are expected from selecting high-usage players against an unconditional base rate and are not market edges. No book-priced filter or book-overall cell survives BH on fee-adjusted ROI.
- No maker-priced ROI/EDGE claims are made; no maker fill simulation is used. No synthetic-ask validation rows are used; fair and ask are separated. All joins use ET slate dates; box date mismatches 0.
- Disk hygiene: intermediate non-winner raw prediction dumps (if any) are deleted after evaluation; compact eval JSON/CSV outputs and scripts remain; shared inputs and other studies' files are untouched. Target report was checked with `git ls-files --error-unmatch` and is not git-tracked (no-overwrite guard satisfied).

## Six-line summary

1. Seasons: 2023-24, 2024-25, 2025-26 and 2026-27 (panel through 2026-12-22) are present and evaluated with strict season walk-forward; no pre-2023-24 seasons exist in the supplied data.
2. Alt lines: high-threshold NO hit rates are base-rate reliable (NO 2+ goals ~98.1-98.4%, NO 2+ assists ~95.8-96.0%, NO 1+ assists ~75.5-76.4%) but are not market edges; SOG NO 3+/4+ base-rate drift is a scoring-environment shift.
3. Book prices (points/SOG, real-vig books>=2): no book-overall cell and no book filter survives BH on fee-adjusted ROI; 0/42 eligible book-overall cells and 0/702 book filters have q_ROI<0.05, and 2/42 fair-edge cells survive BH only at small/in-sample points 1.5 NO.
4. Forward checks: F3 KXNHLPTS (14 ET dates, below the 15-date per-cell gate; KXNHLSOG absent), sidecar (9 dates) and real ticket legs show no repeatable positive ask-price edge (pooled real-ticket ROI CI crosses zero); F3 filters 0/86 survive BH.
5. GBDTs vs baselines/market: XGBoost/LightGBM beat parametric baselines in some panel cells, but no GBDT and no residual-vs-market model beats the market out of sample with BH q<0.05 in every test season; no selected-leg fee-adjusted ROI survives.
6. Bottom line: no robust OOS market edge was identified on YES or NO NHL alt lines across the available seasons; high-alt NO reliability is base-rate skill-cost, not edge, and the 2026-27 feature gaps and F3 date-count shortfall limit forward inference.
