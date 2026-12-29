**VERDICT: NO EDGE** (research only; no deployable rule nominated).

# FBQ-887: NHL Kalshi totals ask drift around starting-goalie confirmation

**Run date:** 2026-12-28. **Scope:** research only. No orders, RFQs, API calls, live edits, protected DB writes, or commits/pushes. All new files are in `research/freebuff_runs/`.

## 0. Bottom line

1. **Kill the hypothesis that pre-confirmation asks on NHL totals are biased when a backup starts.** The strongest counterargument wins: the market already carries the goalie information before the 10:00 ET cutoff, and the pre-confirmation-to-close move is tiny and **not different for backup vs No.1 starter games**.
   - Main-rung **test split** pre-confirmation→close mid drift: **all +0.11¢** (t=0.55, p=0.58; game-cluster 95% CI [-0.28, +0.48]¢, date-cluster [-0.06, +0.30]¢); clean **+0.07¢** (n=62) vs ≥1 backup **+0.48¢** (n=20). Difference **+0.12¢** (t=0.22, p=0.82).
   - Full sample (20 dates, 147 main-rung events): **+0.06¢** overall; clean **+0.03¢** vs ≥1 backup **+0.04¢**; difference **+0.11¢** (p=0.77).
   - Tail NO legs in test: NO ask tightened **−0.48¢** from pre-confirmation to close (t=−3.43, p=0.0006), but **identically in clean and backup games** (−0.48¢ vs −0.48¢; difference 0.00¢, p=0.998). This is a broad time effect, not goalie-news drift.
2. **Fee-adjusted ROI of pre-confirmation entry at real asks is not positive after the gate.** Across 28 test cells in 4 universes × 7 classes, **0 cells pass**. The only positive cells either have tiny n (dual-backup n=3, degenerate zero-variance p) or CIs that cross zero and fail dates/BH/Holm (best non-degenerate: TAIL_NO notn1_ge1 / btg1p **+4.32% ROI**, n=113, 12 dates, p=0.22, BH q=0.985, Holm 1.0, game ROI CI [-2.71, +9.79]%, date CI [-2.26, +9.95]%; TAIL_NO ≥1 backup **+4.64%**, n=44, p=0.285).
   - The test split has only **13 ET dates (12 with a pre-confirmation main quote)**, below the required 15 ET dates, so EDGE is impossible there on sample-size grounds alone.
   - Price-matched placebo: every conditioned cell has a same-price complement comparison in the JSON. The largest placebo deltas (e.g., TAIL_NO notn1 −5.52¢ placebo net vs cell +4.32% ROI, delta +9.18¢, p=0.006) still fail the cell's own cluster CI, BH/Holm, and the 15-date floor.
3. **No model beats the market baselines on Brier / log-loss.** On test main rungs (n=67 with both market baselines): **B1_market_close** Brier **0.24043** / logloss 0.67395; **Kalshi close mid** 0.24116 / 0.67547; **morning Kalshi mid** 0.24501 / 0.68318; best pre-specified model variant (`p_model_mkt`, morning mid only) 0.24865 / 0.69063; full goalie+box model `p_model_full` 0.26570 / 0.72643. Every model variant is **worse** than both B1_market_close and Kalshi close mid. On all test rungs (n=746): model 0.13355 vs morning mid 0.12876 and close mid 0.12841.
4. **Historical seasons agree.** Goalie-config WF test folds (2025-26 train 2024-25; 2026-27 train 2024-25+2025-26; n=1,915; no Nov 28-29 2026 rows) give base model Brier **0.24906** vs closing sportsbook consensus 6.5 **0.24468** (n=1,867). None of 10 new candidate variables improves OOS Brier; the combined new-feature model is **worse** by +0.00142 (p=0.011 worse; BH q=0.154, Holm 0.154). Backup total-goal effect is inconsistent by season (2024-25 +0.13 goals, 2025-26 −0.03, 2026-27 partial +0.23).
5. **Data limits:** the historical odds analog requested via `data/odds_hist.db` is **INCONCLUSIVE** for totals because that DB contains only NHL `player_points` (23,032 rows) and `player_shots_on_goal` (41,796 rows), **0 totals rows**. F3 totals is **INCONCLUSIVE** because `results.jsonl` has 0 `KXNHLTOTAL` joins (only `KXNHLPTS`), although the global 15+ date / 23k+ leg audit passes (72,108 tickers, 25 settled dates, 34,194 joined results). Primary outcomes therefore come from `nhl_games` / box scores (0 total mismatches vs Dec box).
6. **Confidence:** moderate. Direction is consistent across metrics and splits, but the test panel is small (13 ET dates, 12 with morning quotes; 24 test events with ≥1 backup; 3 dual-backup). The Kalshi recorder has an overnight gap (no quotes ~05:40Z–16:00Z), so the "10:00 ET" pre-confirmation quote is the last quote before 10:00 ET, at **00:00–01:00 ET** (median 1,105.6 minutes to tip; 125 observations at 00 ET, 12 at 01 ET, 10 at 23 ET). It is still pre-confirmation; DailyFaceoff confirmations update mostly 10–13 ET (56/76 updates).
7. **Why it missed and next branches:** (a) goalie-role information is already in the opening/ overnight price and the residual pre-confirmation movement is noise or a broad time effect; (b) true confirmation-status labels (`sc_sides`: 51 CONFIRMED / 19 LIKELY / 6 UNCONFIRMED on 5 dates) and backup-start counts are too thin in 21 days. Next branch 1: forward paper test on a ≥15 ET-date, ≥50-bet pre-registered panel with a pre-10:00 ET predictor of the backup starter (schedule/rest/prior-start share) and fixed timestamp sampling. Next branch 2: extend the event study to team totals/spreads or a state-conditional shot-quality (xG/PBP) total model that also prices the probability the starter is confirmed, evaluated against B1_market_close with real asks and maker-sim only if a maker claim is made.

## 1. Data verification and guardrails

| Input | Verified content |
|---|---|
| `research/runpod_gpu/batch19_build/data/nhl_games.parquet` | 4,547 games, 2023-10-10..2026-12-26. `date` is the ET slate date (100% match to `America/New_York` on the 493 rows with `start_utc`). 2026-12-27 games added from Dec raw box (7 games). |
| `nhl_box_player_games.parquet` | 17,712 rows, 492 games, 2026-10-16..2026-12-26. Positions are only D/C/R/L: **0 goalie rows**, so starting-goalie ID comes from CLA-060 `goalie_games.jsonl` (`gs==1`, 6,448 starter rows, 2024-10-04..2026-12-22) plus `box_dec.pkl` (171 games, Dec 3–27, goalie pid/SA/GA) and matches CLA-110 `gm.jsonl` starter IDs 306/306 where overlap. |
| `kalshi_pregame_snapshots.parquet` + `quote_time_log` Dec 27 | 1,359 `KXNHLTOTAL` rungs, 151 events, 21 ET dates (2026-12-03..2026-12-27). Train 2026-12-03..2026-12-10 (8 dates, 62 events); test 2026-12-11..2026-12-27 (13 dates, 89 events); disjoint dates/games. Test events: 65 clean / 21 one backup / 3 dual backup; morning-quote test main rungs: 62 / 20 / 3 (85 events over 12 dates; Dec 21 has no morning snapshot). Quote timing audit in JSON. |
| Master rebuilt chronologically | 3,242 games with starter features (seasons 2024:1,312; 2025:1,312; 2026:618). Goalie starts exist only from 2024-25 onward; 2023-24 has no `goalie_games` rows. Starts are classified starter vs backup by season share (`share_max <0.5` and ≥5 team games prior). |
| `data/odds_hist.db` (URI `mode=ro`, `PRAGMA query_only=ON`) | 2,633 NHL events, 2023-10-10..2026-10-21; markets only `player_points` (23,032), `player_shots_on_goal` (41,796); **0 NHL total rows** → historical totals open/close via odds_hist is **INCONCLUSIVE**. |
| Historical market substitute | `sharp_event_odds.parquet` (NHL totals 223,887 rows; close ≤0.5h covers 3,316 events 2024–2026; early ≥12h covers only 74 Dec-2026 events) and `book_game_snapshots_dec.parquet` (NHL totals 82,940 rows, 171 events, 26 books; open ≥12h 166 events). Consensus p_over is book-level de-vigged Over/(Over+Under) then averaged; closing 6.5 matched 3,131/3,227 games. |
| F3 (`quote_time_log` + `results.jsonl`, Dec 2026) | Settled ≤2026-12-27: all-sport 72,108 tickers, 25 dates, 34,194 joined results (global 15+ date / 23k+ leg audit passes); NHL 9,158 tickers / 23 dates / 2,610 joined results (all `KXNHLPTS`); **KXNHLTOTAL 1,359 tickers / 21 dates / 0 joined results → F3 totals INCONCLUSIVE** (outcomes from `nhl_games`, 0 total mismatches vs Dec box). |
| Confirmation timing (CLA-060 `sc_sides`, `dfo_pages`) | 76 sides on 5 dates: 51 CONFIRMED, 19 LIKELY, 6 UNCONFIRMED; update hour ET: 10 (16), 11 (18), 12 (13), 13 (9), 14 (4), 15 (1), 16 (2), 17 (6), 07 (1). Pre-10:00 ET snapshot precedes most announcements. |

**Guardrails applied:** real Kalshi bids/asks only; no `translated_main_fair`, no `fs_parlay_legs`, no synthetic zero-vig rows. Exact taker fee `ceil(0.07*p*(1-p)*100)/100` per contract (same as `frozen_evaluator.kalshi_fee`), spread ≤0.05 at entry, valid ask 0.01–0.99; DNP is not applicable to game totals. All UTC timestamps converted to `America/New_York` ET `et_date` before joins (Kalshi game start/ticker date, box `start`, PBP/CLAUDE dates); no raw UTC `[:10]` slicing for ET joins. No Nov 28-29 2026 rows used in fitting or evaluation; historical WF is season-by-season expanding (train seasons strictly < test season); Dec Kalshi uses train 12-03..12-10 and expanding test 12-11..12-27. 95% CIs are 600-draw cluster-bootstrap percentile intervals by game and by ET date with fixed seed 887; reported SE is the larger of game/date cluster SE; BH and Holm computed across all 28 test ROI cells (and separately across the feature sweep). **No maker-priced ROI/EDGE claim is made**, so `maker_fill_simulator.py` was not needed. SQLite was opened read-only only on `odds_hist.db`; no recorders/live processes/API calls.

## 2. Pre-confirmation → close ask drift by starter/backup class

**Main rung, test split (2026-12-11..12-27), YES mid in cents (`d_mc_ymid` = close mid − pre-confirmation mid):**

| Class | n | ET dates | Mean drift¢ | t | p | Game 95% CI | Date 95% CI |
|---|---:|---:|---:|---:|---:|---|---|
| all | 85 | 12 | +0.11 | 0.55 | 0.583 | [-0.28, 0.48] | [-0.06, 0.30] |
| n_backup_sharemax_0 | 62 | 11 | +0.07 | 0.39 | 0.696 | [-0.29, 0.41] | [-0.04, 0.20] |
| n_backup_sharemax_1 | 20 | 11 | +0.48 | 0.87 | 0.385 | [-0.60, 1.55] | [-0.13, 1.05] |
| n_backup_sharemax_2 | 3 | 3 | -1.67 | -1.39 | 0.166 | [-4.00, 0.00] | [-4.00, 0.00] |
| notn1_ge1 | 63 | 12 | +0.34 | 1.45 | 0.148 | [-0.11, 0.85] | [0.03, 0.67] |
| b2b_1 | 22 | 8 | -0.30 | -0.72 | 0.474 | [-1.07, 0.50] | [-0.88, 0.44] |

Difference ≥1 backup minus clean on main mid: **+0.12¢** test (t=0.22, p=0.82); **+0.11¢** all-sample (t=0.30, p=0.77). All-sample main mid levels: mean pre-confirmation mid 0.500, close mid 0.500 (test all 0.50→0.50).

**Tail NO legs (pre-confirmation NO ask 0.80–0.96), test split, NO ask change `d_mc_no`:**

| Class | n | ET dates | Mean drift¢ | t | p | Game 95% CI | Date 95% CI |
|---|---:|---:|---:|---:|---:|---|---|
| all | 157 | 12 | -0.48 | -3.43 | 0.0006 | [-0.68, -0.30] | [-0.74, -0.21] |
| b0 | 113 | 11 | -0.48 | -3.34 | 0.0008 | [-0.70, -0.27] | [-0.78, -0.22] |
| b1p | 44 | 12 | -0.48 | -2.41 | 0.0160 | [-0.85, -0.09] | [-0.76, -0.15] |
| notn1_ge1 | 113 | 12 | -0.65 | -3.57 | 0.0004 | [-0.90, -0.42] | [-1.03, -0.29] |
| b2b_1 | 39 | 8 | -0.49 | -1.50 | 0.1333 | [-1.00, -0.08] | [-1.16, 0.03] |

The tail NO tightening is identical in clean and backup games (difference 0.00¢, p=0.998; all-sample −0.11¢, p=0.54). The first post-10:00 ET snapshot (11:00 ET) and close show the same pattern: test main `d_ma_ymid` clean −0.02¢ vs backup +0.24¢, `d_ac_ymid` clean +0.09¢ vs backup +0.05¢; no class-conditional confirmation jump.

## 3. Fee-adjusted pre-confirmation entry ROI (test split, real asks)

`net¢ = 100·(win − ask − fee)`; `ROI% = mean net / mean cost`; `edge¢ = 100·(hit − ask)`. All classes: `all`, `b0` (both starters clear No.1 by share), `b1p` (≥1 backup), `b2` (dual backup), `notn1_ge1` (≥1 non-prior-No.1), `btg1p` (share by team-games), `b2b_1` (ex-ante schedule proxy). Placebo Δ is cell minus same-price complement pool (|Δask|≤0.02, widened to 0.05 if needed), with cluster delta p.

| Universe | Class | n | Dates | Hit% | Ask¢ | Edge¢ | Net¢ | ROI% | p | BH q | Holm | Game ROI CI | Date ROI CI | Placebo Δnet¢ (Δp) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| MAIN_OVER | all | 85 | 12 | 51.76 | 50.78 | +0.99 | -1.01 | -2.80 | 0.851 | 0.985 | 1.000 | [-23.01, 19.11] | [-15.85, 9.31] |  |
| MAIN_OVER | b0 | 62 | 11 | 51.61 | 50.81 | +0.81 | -1.19 | -3.78 | 0.849 | 0.985 | 1.000 | [-27.39, 18.25] | [-19.82, 12.63] | -9.48¢ (p=0.166) |
| MAIN_OVER | b1p | 23 | 12 | 52.17 | 50.70 | +1.48 | -0.52 | -0.16 | 0.964 | 0.985 | 1.000 | [-35.78, 37.25] | [-40.25, 36.63] | +3.25¢ (p=0.790) |
| MAIN_OVER | b2 | 3 | 3 | 100.00 | 51.33 | +48.67 | +46.67 | +88.89 | 0.000 | 0.000 | 0.000 | [66.67, 100.00] | [66.67, 100.00] | +57.71¢ (p=0.000) |
| MAIN_OVER | notn1_ge1 | 63 | 12 | 50.79 | 50.68 | +0.11 | -1.89 | -4.58 | 0.763 | 0.985 | 1.000 | [-26.88, 18.34] | [-19.89, 12.86] | -0.97¢ (p=0.886) |
| MAIN_OVER | btg1p | 63 | 12 | 50.79 | 50.68 | +0.11 | -1.89 | -4.58 | 0.763 | 0.985 | 1.000 | [-26.88, 18.34] | [-19.89, 12.86] | -0.97¢ (p=0.886) |
| MAIN_OVER | b2b_1 | 22 | 8 | 54.55 | 52.05 | +2.50 | +0.50 | -1.56 | 0.965 | 0.985 | 1.000 | [-41.01, 31.87] | [-38.07, 42.29] | +3.04¢ (p=0.784) |
| MAIN_UNDER | all | 85 | 12 | 48.24 | 50.34 | -2.11 | -4.11 | -8.62 | 0.446 | 0.985 | 1.000 | [-30.39, 12.27] | [-20.67, 4.18] |  |
| MAIN_UNDER | b0 | 62 | 11 | 48.39 | 50.32 | -1.94 | -3.94 | -8.99 | 0.530 | 0.985 | 1.000 | [-31.47, 15.87] | [-24.12, 5.77] | +10.01¢ (p=0.141) |
| MAIN_UNDER | b1p | 23 | 12 | 47.83 | 50.39 | -2.57 | -4.57 | -7.62 | 0.693 | 0.985 | 1.000 | [-43.95, 29.83] | [-44.81, 32.94] | -4.21¢ (p=0.715) |
| MAIN_UNDER | b2 | 3 | 3 | 0.00 | 49.67 | -49.67 | -51.67 | -100.00 | 0.000 | 0.000 | 0.000 | [-100.00, -100.00] | [-100.00, -100.00] | -65.41¢ (p=0.000) |
| MAIN_UNDER | notn1_ge1 | 63 | 12 | 49.21 | 50.44 | -1.24 | -3.24 | -7.08 | 0.605 | 0.985 | 1.000 | [-29.69, 15.59] | [-24.75, 8.57] | +2.04¢ (p=0.752) |
| MAIN_UNDER | btg1p | 63 | 12 | 49.21 | 50.44 | -1.24 | -3.24 | -7.08 | 0.605 | 0.985 | 1.000 | [-29.69, 15.59] | [-24.75, 8.57] | +2.04¢ (p=0.752) |
| MAIN_UNDER | b2b_1 | 22 | 8 | 45.45 | 49.18 | -3.73 | -5.73 | -13.82 | 0.609 | 0.985 | 1.000 | [-50.13, 25.08] | [-59.10, 22.33] | -7.79¢ (p=0.547) |
| TAIL_NO | all | 157 | 12 | 90.45 | 88.04 | +2.40 | +1.22 | +1.54 | 0.708 | 0.985 | 1.000 | [-6.58, 8.01] | [-2.95, 7.97] |  |
| TAIL_NO | b0 | 113 | 11 | 89.38 | 88.12 | +1.26 | +0.08 | +0.33 | 0.985 | 0.985 | 1.000 | [-9.17, 8.51] | [-5.37, 7.68] | -3.79¢ (p=0.381) |
| TAIL_NO | b1p | 44 | 12 | 93.18 | 87.84 | +5.34 | +4.14 | +4.64 | 0.285 | 0.985 | 1.000 | [-6.06, 12.75] | [-3.58, 12.67] | +3.30¢ (p=0.382) |
| TAIL_NO | b2 | 6 | 3 | 83.33 | 88.00 | -4.67 | -6.00 | -7.30 | 0.728 | 0.985 | 1.000 | [-47.92, 13.10] | [-47.92, 13.29] | -8.35¢ (p=0.580) |
| TAIL_NO | notn1_ge1 | 113 | 12 | 92.92 | 88.07 | +4.85 | +3.66 | +4.32 | 0.223 | 0.985 | 1.000 | [-2.71, 9.79] | [-2.26, 9.95] | +9.18¢ (p=0.006) |
| TAIL_NO | btg1p | 113 | 12 | 92.92 | 88.07 | +4.85 | +3.66 | +4.32 | 0.223 | 0.985 | 1.000 | [-2.71, 9.79] | [-2.26, 9.95] | +9.18¢ (p=0.006) |
| TAIL_NO | b2b_1 | 39 | 8 | 92.31 | 88.79 | +3.51 | +2.44 | +2.66 | 0.571 | 0.985 | 1.000 | [-8.41, 11.85] | [-4.01, 8.82] | +2.56¢ (p=0.520) |
| ALL_FAV | all | 758 | 12 | 81.93 | 80.80 | +1.12 | -0.35 | -0.39 | 0.863 | 0.985 | 1.000 | [-4.12, 3.63] | [-5.42, 4.60] |  |
| ALL_FAV | b0 | 554 | 11 | 81.77 | 80.81 | +0.96 | -0.51 | -0.33 | 0.824 | 0.985 | 1.000 | [-5.56, 4.88] | [-5.35, 6.29] | -0.96¢ (p=0.710) |
| ALL_FAV | b1p | 204 | 12 | 82.35 | 80.78 | +1.57 | +0.09 | -0.55 | 0.975 | 0.985 | 1.000 | [-7.87, 6.14] | [-7.43, 7.38] | +0.18¢ (p=0.954) |
| ALL_FAV | b2 | 27 | 3 | 77.78 | 80.96 | -3.19 | -4.70 | -7.98 | 0.477 | 0.985 | 1.000 | [-21.48, 6.37] | [-21.48, 6.37] | -4.81¢ (p=0.381) |
| ALL_FAV | notn1_ge1 | 561 | 12 | 83.07 | 80.78 | +2.29 | +0.81 | +0.93 | 0.653 | 0.985 | 1.000 | [-3.96, 5.61] | [-2.84, 5.07] | +5.13¢ (p=0.010) |
| ALL_FAV | btg1p | 561 | 12 | 83.07 | 80.78 | +2.29 | +0.81 | +0.93 | 0.653 | 0.985 | 1.000 | [-3.96, 5.61] | [-2.84, 5.07] | +5.13¢ (p=0.010) |
| ALL_FAV | b2b_1 | 198 | 8 | 81.82 | 81.06 | +0.76 | -0.70 | -0.82 | 0.796 | 0.985 | 1.000 | [-7.53, 6.51] | [-6.35, 4.76] | -0.50¢ (p=0.854) |

- **No test cell passes the gate**: `pass_cells = 0`. The only BH/Holm-small cells are the dual-backup n=3 cells (MAIN_OVER 3/3, MAIN_UNDER 0/3), which are degenerate zero-variance tiny cells and fail n≥50 and dates≥15.
- Largest non-degenerate positive cells: TAIL_NO notn1_ge1 / btg1p (+4.32% ROI, n=113, 12 dates, p=0.222, CI lower bounds −2.71% / −2.26%), TAIL_NO b1p (+4.64%, n=44, p=0.285, CI crosses zero). None meets n≥50 AND ≥15 dates AND positive clustered CI AND BH/Holm.
- **Close-entry comparator** (test): MAIN_OVER all −3.78% (n=89, 13 dates), MAIN_OVER b0 −6.04%, MAIN_UNDER all −8.76%, TAIL_NO all +2.04% (n=157, 12 dates, p=0.61), TAIL_NO b0 +0.82%. Pre-confirmation entry is not better than close entry; both are within noise of zero.

**Close comparator detail:**

| Universe | Class | n | Dates | Hit% | Ask¢ | Edge¢ | Net¢ | ROI% | p |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MAIN_OVER | all | 89 | 13 | 51.69 | 50.88 | +0.81 | -1.19 | -3.78 | 0.820 |
| MAIN_OVER | b0 | 65 | 12 | 50.77 | 50.83 | -0.06 | -2.06 | -6.04 | 0.735 |
| MAIN_UNDER | all | 89 | 13 | 48.31 | 50.15 | -1.83 | -3.83 | -8.76 | 0.464 |
| MAIN_UNDER | b0 | 65 | 12 | 49.23 | 50.18 | -0.95 | -2.95 | -7.75 | 0.627 |
| TAIL_NO | all | 157 | 12 | 90.45 | 87.57 | +2.88 | +1.66 | +2.04 | 0.610 |
| TAIL_NO | b0 | 113 | 11 | 89.38 | 87.65 | +1.73 | +0.52 | +0.82 | 0.902 |

## 4. Model vs market baselines (test split, expanding walk-forward)

| Model (main rungs, n=67) | n | Brier | Log loss |
|---|---:|---:|---:|
| p_model_full | 67 | 0.26570 | 0.72643 |
| p_model_mkt | 67 | 0.24865 | 0.69063 |
| p_model_mkt_backup | 67 | 0.25175 | 0.69762 |
| p_model_mkt_goalie | 67 | 0.26556 | 0.72741 |
| morning_kalshi_mid | 67 | 0.24501 | 0.68318 |
| kalshi_close_mid | 67 | 0.24116 | 0.67547 |
| B1_market_close | 67 | 0.24043 | 0.67395 |

| Model (all rungs, n=746) | n | Brier | Log loss |
|---|---:|---:|---:|
| p_model | 746 | 0.13355 | 0.42052 |
| morning_kalshi_mid | 746 | 0.12876 | 0.40723 |
| kalshi_close_mid | 746 | 0.12841 | 0.40746 |

None of `p_model_full`, `p_model_mkt`, `p_model_mkt_backup`, `p_model_mkt_goalie` beats `B1_market_close` or `kalshi_close_mid` on Brier or log-loss. Brier delta `p_model_full − B1_market_close` = +0.02528 (t=1.92, p=0.055; game CI [−0.00081, +0.05346], date [0.00112, 0.04906]); vs close mid +0.02454 (t=1.98, p=0.047). The market-only morning model is closest but still loses (+0.00823 vs B1, p=0.46).

## 5. Historical seasons WF and new candidate features

Fold design: goalie starter data starts 2024-25, so train 2024-25 → test 2025-26 and train 2024-25+2025-26 → test 2026-27 (games through 2026-12-27; Nov 28-29 2026 excluded from fitting/evaluation). Eval n=1,915 over-6.5 outcomes; 2023-24 has no goalie starts so serves only as baseline context.

**New candidate variables invented and WF-tested (from PBP/box/goalie tables):** `min_goalie_rest` (minimum starter rest days), `max_workload3` (max starter mean SA last 3 starts), `goalie_b2b_count`, `max_q_delta_n1` (starter save-rate decline vs prior No.1), `pbp_att_share10` (PBP 10-game shot-attempt share), `pbp_p3_goal_share10` (PBP 10-game 3rd-period goal share), `pbp_close_goal_share10` (PBP 10-game tied/1-goal goal share), `pbp_hit_rate10` (PBP 10-game hits/game), `box_sog_share5` and `box_top6_toi5` (box player 5-game SOG share / top-6 forward TOI share; available only from 2026-10, so not identifiable in 2025/2026 WF folds). Reused candidates: `n_backup_tg`, `n_notn1`, `a_q`, `h_q`, `shots5_sum`.

| Feature (added to base WF model) | n | Brier | Log loss | ΔBrier vs base | p | BH q | Holm | Note |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| BASE_reused | 1915 | 0.24906 | 0.69179 | +0.00000 |  |  |  |  |
| REUSED_n_backup_tg | 1915 | 0.24897 | 0.69165 | -0.00009 | 0.784 | 0.784 | 1.000 |  |
| REUSED_n_notn1 | 1915 | 0.24912 | 0.69190 | +0.00006 | 0.710 | 0.774 | 1.000 |  |
| REUSED_a_q | 1915 | 0.24912 | 0.69189 | +0.00006 | 0.640 | 0.774 | 1.000 |  |
| REUSED_h_q | 1915 | 0.24913 | 0.69191 | +0.00007 | 0.594 | 0.774 | 1.000 |  |
| REUSED_shots5_sum | 1915 | 0.24906 | 0.69178 | -0.00000 | 0.606 | 0.774 | 1.000 |  |
| NEW_min_goalie_rest | 1915 | 0.24909 | 0.69187 | +0.00003 | 0.617 | 0.774 | 1.000 |  |
| NEW_max_workload3 | 1915 | 0.24913 | 0.69194 | +0.00007 | 0.719 | 0.774 | 1.000 |  |
| NEW_goalie_b2b_count | 1915 | 0.24911 | 0.69189 | +0.00005 | 0.638 | 0.774 | 1.000 |  |
| NEW_max_q_delta_n1 | 1915 | 0.24974 | 0.69333 | +0.00068 | 0.138 | 0.774 | 1.000 |  |
| NEW_pbp_att_share10 | 1915 | 0.24929 | 0.69228 | +0.00024 | 0.181 | 0.774 | 1.000 |  |
| NEW_pbp_p3_goal_share10 | 1915 | 0.24921 | 0.69210 | +0.00016 | 0.286 | 0.774 | 1.000 |  |
| NEW_pbp_close_goal_share10 | 1915 | 0.24932 | 0.69231 | +0.00026 | 0.254 | 0.774 | 1.000 |  |
| NEW_pbp_hit_rate10 | 1915 | 0.24910 | 0.69187 | +0.00005 | 0.582 | 0.774 | 1.000 |  |
| NEW_box_sog_share5 | 1915 | 0.24906 | 0.69179 | +0.00000 |  |  |  | box feature unavailable before 2026-10; not identifiably tested in 2025/2026 WF folds |
| NEW_box_top6_toi5 | 1915 | 0.24906 | 0.69179 | +0.00000 |  |  |  | box feature unavailable before 2026-10; not identifiably tested in 2025/2026 WF folds |
| COMBINED_new_all | 1915 | 0.25048 | 0.69486 | +0.00142 | 0.011 | 0.154 | 0.154 |  |

Base WF model Brier 0.24906 / logloss 0.69179; combined new-feature model worsens to 0.25048 / 0.69486 (+0.00142, p=0.011 **worse**; BH 0.154, Holm 0.154). Market comparison (n=1,867): wf_base_p: Brier 0.24954 / logloss 0.69277 (n=1867), wf_new_all: Brier 0.25094 / logloss 0.69580 (n=1867), mkt_close_6.5: Brier 0.24468 / logloss 0.68244 (n=1867). Backup total effect by season: 2024-25 mean total 5.974 clean vs 6.100 backup, over6.5 39.95% vs 40.33%; 2025-26 6.172 vs 6.145, 43.80% vs 42.73%; 2026-27 partial 6.249 vs 6.475, 45.58% vs 52.54% — inconsistent sign.

## 6. Market open/close and F3 audit

- `odds_hist.db` has **0 NHL totals rows** → requested historical open/close analog is **INCONCLUSIVE**; no historical total lines were taken from it.
- Dec 2026 `book_game_snapshots_dec` consensus main line open (≥12h) → close (≤0.5h): **166 matched events**. Mean line change: clean −0.043 goals, ≥1 backup −0.071, dual backup +0.286; consensus P(over) change: clean +0.0026, ≥1 backup +0.0129, dual backup −0.0253. Tiny and not monotonic by backup status.
- `sharp_event_odds` early vs close (only 74 Dec-2026 events with ≥12h snapshot): line change clean −0.056, ≥1 backup 0.000; P(over) +0.0041 vs +0.0120. Small sample; consistent with no reliable class-conditional drift.
- F3 global: 72,108 all-sport tickers over 25 settled dates and 34,194 results joins passes the 15-date / 23k-leg global audit. NHL totals: 1,359 tickers, 21 dates, **0 results.jsonl joins** → **F3 totals INCONCLUSIVE**; primary Kalshi outcomes use `nhl_games` scores (0 mismatches vs Dec box).

## 7. Caveats

1. Test split has 13 ET dates (12 with pre-confirmation main quotes), below the 15-date EDGE requirement; backup-labelled events are few (21 one-backup + 3 dual-backup test events; 20 + 3 morning-main).
2. Kalshi recorder gap 05:40Z–16:00Z means the pre-10:00 ET quote is an overnight quote (~00:00–01:00 ET), not exactly 10:00 ET; first post-10am quote is 11:00 ET. Dec 21 has no morning quote; Dec 14/19/20 have no post-10am snapshot.
3. `nhl_box_player_games.parquet` has no goalie rows; goalie starts come from CLA-060 `goalie_games.jsonl` + Dec raw box, cross-checked 306/306 vs CLA-110. 2023-24 lacks goalie rows.
4. Real-vig B1 coverage at rung level is 185/1,359 (132/151 main) because sportsbook points are mostly half-points 3.5–8.5 while Kalshi lists 1.5–10.5; main-rung model comparison uses the 67 test main events with all baselines, all-rung comparison uses Kalshi morning/close mid.
5. No maker claim; if a future branch wants maker ROI it must run `maker_fill_simulator.py` against `fbq404_work/shadow_sim.parquet` (raw `shadow_quotes.db` offloaded).
6. Dates 2026-12-28/29 in quote_time_log are unsettled and excluded; no holdout beyond 2026-12-27 was opened.

## 8. Files written (all under `research/freebuff_runs/`)

- `fbq887_env_nhl_goalie_confirmation_ask_drift.md` (this report; target was not git-tracked)
- `fbq887_env_nhl_goalie_confirmation_ask_drift.json` (compact metrics, all cell ledgers)
- `fbq887_env_nhl_goalie_confirmation_ask_drift.py` (self-contained analysis script)
- `fbq887_work/` (intermediate pickles/log; no raw prediction dumps; no `*_preds.csv` because verdict is NO EDGE)
