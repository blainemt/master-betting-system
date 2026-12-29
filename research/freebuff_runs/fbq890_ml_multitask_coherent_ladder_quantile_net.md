# FBQ-890 — Multi-task monotone quantile net for coherent PTS/REB/AST ladder distributions vs Kalshi ladder rung asks

Research only. Read-only shared inputs; new files only inside `research/freebuff_runs/`. No SQLite DB opened, no bets/RFQs/trading APIs, no live-model/daemon changes, no secrets read, no git commit/push. ET `slate_date` via `game_start_utc` -> America/New_York; real Kalshi asks only (no `translated_main_fair`); spread<=0.05, ask 0.05-0.99, DNP/void excluded; exact taker fee `ceil(round(7*p*(1-p),8))/100`; game- and ET-date-clustered bootstrap CIs; BH and Holm across every tested cell.
Generated: 2026-12-28T22:21:40.410860+00:00

## Verdict — NO EDGE

- **Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Confidence: high that the coherent quantile net does not beat Kalshi mid or B1 close on Brier/log-loss and has no positive fee-adjusted real-ask ROI; high that Kalshi ladders are already coherent (0/3541 mid/ask violations); moderate on the 15-ET-date EDGE gate because the fixed Dec-11..27 test window has 13 ET dates (<15), so EDGE is unreachable by construction.
- **Strongest counterargument first:** For the hypothesis, the coherent multi-task quantile net clearly beats the per-rung GBDT baseline on historical season-WF ladder Brier/log-loss (ALL Brier -0.0141, logloss -0.0325, BH/Holm significant) and keeps the same direction on Dec-2026 ladder rungs (Brier -0.0008, logloss -0.0023) with 0/3541 monotone violations, while the full 5-candidate feature set beats base (ALL logloss -0.0042, Holm significant). Against EDGE: Kalshi ladders are already coherent (mid and ask 0/3541 violations, isotonic mid deviation 0.0), so there is no rung-to-rung coherence mispricing to expose in this window; on Dec-2026 real asks the net is significantly WORSE than Kalshi mid (Brier +0.0056, logloss +0.0152; BH q<=0.001, Holm<=0.008) and B1 close (+0.0066/+0.0145), every fee-adjusted ROI cell is negative (-6.2% overall, -9.7% top-decile deviation; price-matched placebo -0.3% to -3.7%), no cell has both clustered CI lower bounds >0, and the test window has 13 ET dates (<15 gate).
- **Primary Dec-2026 panel:** 12271 real-ask ladder rungs over 13 ET dates (2026-12-11..2026-12-27), 100 games, stats pts/reb/ast; train fixed window 2026-12-03..2026-12-10 (4570 rungs; model train rows 79831 including historical seasons and 726 2026-27 Dec 3-10 games), zero train/test game overlap, no Nov 28-29 fitting.
- **Why EDGE is false:** test ET dates=13 (<15 gate); Dec ROI gate-pass cells=0; any positive ROI with both clustered CI lower bounds >0=0; the net is significantly worse than Kalshi mid on both Brier (0.00562, q_BH=0.0001, Holm=0.0056) and logloss (0.01516), and worse than B1 close (Brier 0.00656 / logloss 0.01446); all fee-adjusted ROI cells are negative (overall -6.2%, top-decile deviation -9.7%; price-matched placebos -0.3% to -3.7%).
- **Why DEPLOYABLE_FIX is false:** the net does not clear the market calibration gate (loses to Kalshi mid significantly on both Brier and log-loss) and the coherent-net-beats-GBDT point direction on Dec-2026 (-0.00081 Brier / -0.00232 logloss) is not BH/Holm-significant (p_used 0.105/0.074); historical season-WF does show a strong coherent-net-vs-GBDT calibration win (ALL Brier -0.0141, logloss -0.0325, Holm significant), but that is a baseline improvement, not a market or ROI fix.

## 1. Data audit, coverage and guardrails
- **Shared inputs (verified, read-only):** `kalshi_pregame_snapshots.parquet` 3,028,906 rows; `book_game_snapshots_dec.parquet` 1,515,041; `sharp_event_odds.parquet` 5,442,994; `kalshi_combo_legs.parquet` 17,881; `nba_games.parquet` 3,904; `nba_box_player_games.parquet` 6,579; `nba_injury_snapshots.parquet` 14,430; `nba_box_history.parquet` 89,048; `box_pg.parquet` 89,048; `nba_hist_legs.parquet` 147,886; `quote_time_log` 585 files; `results.jsonl` 34,399 lines; `shadow_sim.parquet` 9,989 rows.
- **Box feature universe:** 89,332 player-games 2023-24..2026-27 (2023-24 26,309; 2024-25 26,231; 2025-26 26,565; 2026-27 10,227), strictly causal lagged features (rolling windows shifted before each game; team context from `nba_games` prior team games).
- **Historical real-vig panel:** `nba_hist_legs` both sides 113,228 rows / 56,614 unique YES rungs (2023-24..2025-26; price_source=consensus_main, ask-fair mean 0.0343, ask==fair share=0.0); feat match 0.995.
- **F3 coverage gate (full multi-date quote_time_log + results.jsonl):** settled side-legs=33,734, tickers=33,734, ET dates=22 (2026-12-03..2026-12-27), games=849, sports={'NBA': 16567, 'NCAAB': 14588, 'NHL': 2579}, ET-vs-game_date_pt mismatches=0; gate >=15 dates & >=23k legs PASS=True. NBA PTS/REB/AST ladder test subset has 13 ET dates (<15), so the EDGE date gate is unreachable in this fixed window.
- **Dec-2026 ladder panel:** 16,841 rows after spread<=0.05, ask 0.05-0.99, DNP/void excluded, pid match (train 4,570 / test 12,271); outcomes: results.jsonl primary 8,177 test rungs, box-score fallback 4,094 (played box rows; Dec-14 missing results), box-vs-result agreement 0.99956 (5 mismatches); B1 close coverage 0.250 (8 ET dates); has_feat test frac 1.000.
- **Guardrails:** `translated_main_fair` rows used=0; real Kalshi asks only and real-vig consensus_main historical; exact taker fee; spread<=0.05; DNP/void excluded; no SQLite DB opened; no maker-ROI claim; no naive independent product baseline; no nth-root smear; ET slate dates (box_pg date_et == nba_games date on 83,391 matched rows = 100%); chronological WF; game- and ET-date-clustered CIs; BH and Holm across every tested cell; target report was untracked (no-overwrite guard).

## 2. Methods
- **Coherent multi-task quantile net:** shared 2x64 ReLU MLP trunk (dropout 0.10) + 3 task heads (PTS/REB/AST); K=15 quantiles tau=0.02..0.98 parameterized monotonically (softplus base + cumulative softplus increments, stat scales [10,5,4]) so the implied CDF is coherent by construction; pinball loss; 32 epochs Adam lr 1.2e-3 wd 1e-4 batch 1024 CPU; p_r=P(X>=line+0.5)=1-F(line) by quantile-CDF interpolation.
- **Per-rung GBDT baseline:** per-stat HistGradientBoostingClassifier (max_iter=90, lr=0.08, leaves=31, min_leaf=40, l2=1.0) on training player-games crossed with 3 sampled Kalshi stat line-grid rungs; features = same 25 features + line; single-rung predictions not constrained monotone.
- **Features:** base=20 (`games_prior, min_mean5, min_mean10, min_mean20, pts_mean5, pts_mean10, pts_mean20, reb_mean5, reb_mean10, reb_mean20, ast_mean5, ast_mean10, ast_mean20, starter_rate10, min_std10, rest_days, b2b, home, team_pace10, opp_def10`); candidates=5 (`shot_diet_3p_rate, shot_luck_resid, rotation_min_trend, fatigue_games_last7, usage_per_min10`); full=25.
- **Splits:** Historical expanding season WF: test 2024-25 (train 2023-24), test 2025-26 (train 2023-24+2024-25); Dec-2026 fixed split train 2026-12-03..12-10 (726 2026-27 rows + historical seasons = 79,831 train rows), test 2026-12-11..12-27 (13 ET dates, 100 games, 12,271 ladder rungs), zero train/test game overlap, no Nov 28-29 fitting.
- **Outcomes:** results.jsonl yes/no primary (8,177 Dec test rungs); box-score fallback from played box rows for missing results (4,094 test rungs, e.g. Dec-14); box-vs-result agreement 99.96% (5 mismatches); void/scalar and DNP excluded.
- **B1 close:** sharp_event_odds close consensus (main + alternate player_points/rebounds/assists markets, per-bookmaker devig then mean) matched on stat/player/line/ET date; covers 25.0% of Dec test rungs over 8 ET dates (3,062 rows).
- **ROI/inference:** both yes/no sides at real Kalshi ask/no_ask, exact taker fee, select p-ask-fee>0 and p-mid>=threshold or top-decile/quintile |p-mid|; profit=hit*(1-ask)-(1-hit)*ask-fee; capital=ask; 2000-rep ET-date and game-cluster bootstrap 95% CIs; price-matched placebo permutes p within series x 0.05 price bands (rungs). BH and Holm across every p-value cell (global ledger).

## 3. Results

### 3.1 Historical expanding season walk-forward (real-vig consensus_main; side YES calibration)

| subset | model | baseline | metric | n | loss model | loss base | mean delta | CI date | CI game | p_used |
|---|---|---|---|---|---|---|---|---|---|---|
| ALL | qnet_full | market_fair | brier | 37706 | 0.25699 | 0.24688 | 0.010102 | [0.00890, 0.01138] | [0.00890, 0.01137] | 0.00000 |
| ALL | qnet_full | market_fair | logloss | 37706 | 0.71031 | 0.68688 | 0.023431 | [0.02069, 0.02659] | [0.02053, 0.02637] | 0.00000 |
| ALL | qnet_base | market_fair | brier | 37706 | 0.25860 | 0.24688 | 0.011718 | [0.01046, 0.01313] | [0.01045, 0.01306] | 0.00000 |
| ALL | qnet_base | market_fair | logloss | 37706 | 0.71446 | 0.68688 | 0.027582 | [0.02458, 0.03093] | [0.02450, 0.03084] | 0.00000 |
| ALL | gbdt | market_fair | brier | 37706 | 0.27110 | 0.24688 | 0.024213 | [0.02249, 0.02576] | [0.02252, 0.02604] | 0.00000 |
| ALL | gbdt | market_fair | logloss | 37706 | 0.74283 | 0.68688 | 0.055951 | [0.05219, 0.05957] | [0.05215, 0.06015] | 0.00000 |
| ALL | qnet_full | gbdt | brier | 37706 | 0.25699 | 0.27110 | -0.014111 | [-0.01561, -0.01263] | [-0.01545, -0.01264] | 0.00000 |
| ALL | qnet_full | gbdt | logloss | 37706 | 0.71031 | 0.74283 | -0.032520 | [-0.03587, -0.02922] | [-0.03550, -0.02939] | 0.00000 |
| pts | qnet_full | market_fair | brier | 12951 | 0.26203 | 0.24928 | 0.012752 | [0.01067, 0.01498] | [0.01071, 0.01488] | 0.00000 |
| pts | qnet_full | market_fair | logloss | 12951 | 0.72107 | 0.69170 | 0.029369 | [0.02455, 0.03454] | [0.02459, 0.03440] | 0.00000 |
| reb | qnet_full | market_fair | brier | 12713 | 0.25572 | 0.24645 | 0.009271 | [0.00720, 0.01104] | [0.00757, 0.01110] | 0.00000 |
| reb | qnet_full | market_fair | logloss | 12713 | 0.70740 | 0.68602 | 0.021379 | [0.01668, 0.02551] | [0.01770, 0.02548] | 0.00000 |
| ast | qnet_full | market_fair | brier | 12042 | 0.25289 | 0.24476 | 0.008130 | [0.00614, 0.00993] | [0.00637, 0.01006] | 0.00000 |
| ast | qnet_full | market_fair | logloss | 12042 | 0.70181 | 0.68260 | 0.019211 | [0.01483, 0.02328] | [0.01518, 0.02344] | 0.00000 |
| 2024-25 | qnet_full | market_fair | brier | 19327 | 0.25831 | 0.24674 | 0.011572 | [0.00974, 0.01324] | [0.00999, 0.01330] | 0.00000 |
| 2024-25 | qnet_full | market_fair | logloss | 19327 | 0.71389 | 0.68658 | 0.027317 | [0.02320, 0.03157] | [0.02357, 0.03132] | 0.00000 |
| 2025-26 | qnet_full | market_fair | brier | 18379 | 0.25559 | 0.24704 | 0.008556 | [0.00695, 0.01019] | [0.00685, 0.01043] | 0.00000 |
| 2025-26 | qnet_full | market_fair | logloss | 18379 | 0.70654 | 0.68720 | 0.019345 | [0.01592, 0.02311] | [0.01553, 0.02333] | 0.00000 |

### 3.2 Dec-2026 ladder levels and paired metric deltas (real Kalshi asks/mid)

| subset | model | n | Brier | logloss | mean p |
|---|---|---|---|---|---|
| ALL | kalshi_mid | 12271 | 0.16200 | 0.49429 | 0.4471 |
| ALL | qnet | 12271 | 0.16762 | 0.50945 | 0.4371 |
| ALL | gbdt | 12271 | 0.16842 | 0.51177 | 0.4350 |
| ALL | served_model_p | 11576 | 0.16761 | 0.50947 | 0.4301 |
| ALL | b1_close | 3062 | 0.23715 | 0.66697 | 0.4969 |
| pts | kalshi_mid | 4395 | 0.17084 | 0.51645 | 0.4250 |
| pts | qnet | 4395 | 0.17692 | 0.53291 | 0.4157 |
| pts | gbdt | 4395 | 0.17806 | 0.53570 | 0.4165 |
| pts | served_model_p | 4165 | 0.17653 | 0.53143 | 0.3987 |
| pts | b1_close | 1139 | 0.23730 | 0.66729 | 0.4943 |
| reb | kalshi_mid | 4605 | 0.15927 | 0.48786 | 0.4795 |
| reb | qnet | 4605 | 0.16375 | 0.49995 | 0.4659 |
| reb | gbdt | 4605 | 0.16434 | 0.50233 | 0.4640 |
| reb | served_model_p | 4350 | 0.16323 | 0.49895 | 0.4683 |
| reb | b1_close | 1110 | 0.23721 | 0.66704 | 0.4948 |
| ast | kalshi_mid | 3271 | 0.15395 | 0.47355 | 0.4313 |
| ast | qnet | 3271 | 0.16055 | 0.49130 | 0.4251 |
| ast | gbdt | 3271 | 0.16122 | 0.49291 | 0.4191 |
| ast | served_model_p | 3061 | 0.16170 | 0.49452 | 0.4188 |
| ast | b1_close | 813 | 0.23688 | 0.66642 | 0.5033 |

| subset | model | baseline | metric | n | dates | games | mean delta | CI date | CI game | p_used |
|---|---|---|---|---|---|---|---|---|---|---|
| ALL | qnet | kalshi_mid | brier | 12271 | 13 | 100 | 0.005618 | [0.00415, 0.00734] | [0.00430, 0.00698] | 0.00004 |
| ALL | qnet | kalshi_mid | logloss | 12271 | 13 | 100 | 0.015161 | [0.01104, 0.01993] | [0.01162, 0.01897] | 0.00005 |
| ALL | gbdt | kalshi_mid | brier | 12271 | 13 | 100 | 0.006426 | [0.00510, 0.00809] | [0.00492, 0.00782] | 0.00000 |
| ALL | gbdt | kalshi_mid | logloss | 12271 | 13 | 100 | 0.017485 | [0.01377, 0.02227] | [0.01335, 0.02141] | 0.00000 |
| ALL | qnet | gbdt | brier | 12271 | 13 | 100 | -0.000808 | [-0.00154, 0.00000] | [-0.00175, 0.00019] | 0.10526 |
| ALL | qnet | gbdt | logloss | 12271 | 13 | 100 | -0.002325 | [-0.00421, -0.00031] | [-0.00478, 0.00019] | 0.07417 |
| pts | qnet | kalshi_mid | brier | 4395 | 13 | 100 | 0.006081 | [0.00320, 0.00966] | [0.00358, 0.00834] | 0.00521 |
| pts | qnet | kalshi_mid | logloss | 4395 | 13 | 100 | 0.016460 | [0.00875, 0.02548] | [0.00990, 0.02272] | 0.00415 |
| reb | qnet | kalshi_mid | brier | 4605 | 13 | 100 | 0.004481 | [0.00269, 0.00654] | [0.00208, 0.00704] | 0.00114 |
| reb | qnet | kalshi_mid | logloss | 4605 | 13 | 100 | 0.012083 | [0.00728, 0.01754] | [0.00551, 0.01870] | 0.00087 |
| ast | qnet | kalshi_mid | brier | 3271 | 13 | 100 | 0.006599 | [0.00420, 0.00897] | [0.00433, 0.00898] | 0.00020 |
| ast | qnet | kalshi_mid | logloss | 3271 | 13 | 100 | 0.017747 | [0.01082, 0.02514] | [0.01179, 0.02423] | 0.00048 |
| B1_MATCHED | qnet | b1_close | brier | 3062 | 8 | 69 | 0.006561 | [0.00412, 0.00967] | [0.00344, 0.01022] | 0.00333 |
| B1_MATCHED | qnet | b1_close | logloss | 3062 | 8 | 69 | 0.014456 | [0.00939, 0.02114] | [0.00745, 0.02240] | 0.00289 |
| B1_MATCHED | gbdt | b1_close | brier | 3062 | 8 | 69 | 0.007193 | [0.00464, 0.00975] | [0.00425, 0.01071] | 0.00089 |
| B1_MATCHED | gbdt | b1_close | logloss | 3062 | 8 | 69 | 0.016198 | [0.01123, 0.02197] | [0.00958, 0.02409] | 0.00067 |
| B1_MATCHED | kalshi_mid | b1_close | brier | 3062 | 8 | 69 | -0.000587 | [-0.00135, 0.00001] | [-0.00161, 0.00045] | 0.27719 |
| B1_MATCHED | kalshi_mid | b1_close | logloss | 3062 | 8 | 69 | -0.001306 | [-0.00309, 0.00005] | [-0.00353, 0.00090] | 0.26594 |
| B1_MATCHED | qnet | kalshi_mid | brier | 3062 | 8 | 69 | 0.007148 | [0.00465, 0.01052] | [0.00415, 0.01030] | 0.00270 |
| B1_MATCHED | qnet | kalshi_mid | logloss | 3062 | 8 | 69 | 0.015762 | [0.01024, 0.02323] | [0.00899, 0.02294] | 0.00253 |

### 3.3 Ladder coherence

- Ladders with >=2 rungs: **3541**.
- coherent qnet: violation ladders=0 (rate 0.00000), mean max violation=0.000000.
- per-rung GBDT: violation ladders=1 (rate 0.00028), mean max violation=0.000001.
- Kalshi mid: violation ladders=0 (rate 0.00000), mean max violation=0.000000.
- Kalshi ask monotonicity violations=0/3541 (rate 0.00000); isotonic mid mean abs deviation=0.00000.
- **Counterargument result:** Kalshi ladders are already coherent in this window; the coherence problem hypothesized by the parent diagnosis does not manifest in mid/ask, and the 1 GBDT violation is negligible (max 0.0019).

### 3.4 Fee-adjusted ROI at real asks (both sides) with price-matched placebo

| cell | n | dates | games | hit | avg ask | ROI post-fee | ROI pre-fee | CI date | CI game | p_used | placebo n | placebo ROI | delta vs placebo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| hist / qnet_full / edge_gt_0 / 0.000 | 22337 | 323 | 874 | 0.510 | 0.531 | -0.0778 | -0.0401 | [-0.090, -0.065] | [-0.090, -0.066] | 1.0000 | 22580 | -0.1084 | 0.0306 |
| hist / qnet_full / mid_gap / 0.005 | 22337 | 323 | 874 | 0.510 | 0.531 | -0.0778 | -0.0401 | [-0.090, -0.065] | [-0.090, -0.066] | 1.0000 | 22580 | -0.1084 | 0.0306 |
| hist / qnet_full / mid_gap / 0.010 | 22337 | 323 | 874 | 0.510 | 0.531 | -0.0778 | -0.0401 | [-0.090, -0.065] | [-0.090, -0.066] | 1.0000 | 22580 | -0.1084 | 0.0306 |
| hist / qnet_full / mid_gap / 0.020 | 22337 | 323 | 874 | 0.510 | 0.531 | -0.0778 | -0.0401 | [-0.090, -0.065] | [-0.090, -0.066] | 1.0000 | 22580 | -0.1084 | 0.0306 |
| hist / qnet_full / mid_gap / 0.030 | 22337 | 323 | 874 | 0.510 | 0.531 | -0.0778 | -0.0401 | [-0.090, -0.065] | [-0.090, -0.066] | 1.0000 | 22580 | -0.1084 | 0.0306 |
| hist / qnet_full / top_q / 0.100 | 3771 | 318 | 798 | 0.508 | 0.531 | -0.0802 | -0.0426 | [-0.109, -0.051] | [-0.113, -0.050] | 1.0000 | 3771 | -0.0924 | 0.0122 |
| hist / qnet_full / top_q / 0.200 | 7541 | 323 | 869 | 0.510 | 0.532 | -0.0779 | -0.0402 | [-0.099, -0.056] | [-0.099, -0.056] | 1.0000 | 7542 | -0.0950 | 0.0171 |
| hist / gbdt / edge_gt_0 / 0.000 | 27560 | 323 | 874 | 0.491 | 0.525 | -0.1034 | -0.0653 | [-0.114, -0.092] | [-0.115, -0.091] | 1.0000 | 27692 | -0.1145 | 0.0112 |
| hist / gbdt / mid_gap / 0.005 | 27560 | 323 | 874 | 0.491 | 0.525 | -0.1034 | -0.0653 | [-0.114, -0.092] | [-0.115, -0.091] | 1.0000 | 27692 | -0.1145 | 0.0112 |
| hist / gbdt / mid_gap / 0.010 | 27560 | 323 | 874 | 0.491 | 0.525 | -0.1034 | -0.0653 | [-0.114, -0.092] | [-0.115, -0.091] | 1.0000 | 27692 | -0.1145 | 0.0112 |
| hist / gbdt / mid_gap / 0.020 | 27560 | 323 | 874 | 0.491 | 0.525 | -0.1034 | -0.0653 | [-0.114, -0.092] | [-0.115, -0.091] | 1.0000 | 27692 | -0.1145 | 0.0112 |
| hist / gbdt / mid_gap / 0.030 | 27560 | 323 | 874 | 0.491 | 0.525 | -0.1034 | -0.0653 | [-0.114, -0.092] | [-0.115, -0.091] | 1.0000 | 27692 | -0.1145 | 0.0112 |
| hist / gbdt / top_q / 0.100 | 3771 | 322 | 848 | 0.466 | 0.506 | -0.1172 | -0.0777 | [-0.147, -0.087] | [-0.148, -0.084] | 1.0000 | 3771 | -0.0901 | -0.0271 |
| hist / gbdt / top_q / 0.200 | 7541 | 323 | 872 | 0.482 | 0.515 | -0.1032 | -0.0644 | [-0.125, -0.081] | [-0.125, -0.080] | 1.0000 | 7542 | -0.1012 | -0.0020 |
| dec / qnet / edge_gt_0 / 0.000 | 8164 | 13 | 100 | 0.417 | 0.428 | -0.0619 | -0.0238 | [-0.093, -0.035] | [-0.087, -0.036] | 1.0000 | 8460 | -0.0367 | -0.0252 |
| dec / qnet / mid_gap / 0.005 | 8164 | 13 | 100 | 0.417 | 0.428 | -0.0619 | -0.0238 | [-0.093, -0.035] | [-0.087, -0.036] | 1.0000 | 8460 | -0.0367 | -0.0252 |
| dec / qnet / mid_gap / 0.010 | 8164 | 13 | 100 | 0.417 | 0.428 | -0.0619 | -0.0238 | [-0.093, -0.035] | [-0.087, -0.036] | 1.0000 | 8460 | -0.0367 | -0.0252 |
| dec / qnet / mid_gap / 0.020 | 7984 | 13 | 100 | 0.415 | 0.426 | -0.0628 | -0.0242 | [-0.093, -0.038] | [-0.088, -0.037] | 1.0000 | 8311 | -0.0368 | -0.0260 |
| dec / qnet / mid_gap / 0.030 | 7217 | 13 | 100 | 0.411 | 0.423 | -0.0691 | -0.0292 | [-0.098, -0.047] | [-0.097, -0.042] | 1.0000 | 7534 | -0.0344 | -0.0347 |
| dec / qnet / top_q / 0.100 | 1226 | 13 | 100 | 0.383 | 0.403 | -0.0966 | -0.0504 | [-0.156, -0.038] | [-0.163, -0.029] | 0.9990 | 1226 | -0.0032 | -0.0934 |
| dec / qnet / top_q / 0.200 | 2452 | 13 | 100 | 0.400 | 0.415 | -0.0784 | -0.0343 | [-0.136, -0.033] | [-0.137, -0.026] | 1.0000 | 2452 | -0.0038 | -0.0746 |
| dec / gbdt / edge_gt_0 / 0.000 | 8259 | 13 | 100 | 0.434 | 0.448 | -0.0692 | -0.0327 | [-0.092, -0.052] | [-0.093, -0.044] | 1.0000 | 8515 | -0.0599 | -0.0094 |
| dec / gbdt / mid_gap / 0.010 | 8259 | 13 | 100 | 0.434 | 0.448 | -0.0692 | -0.0327 | [-0.092, -0.052] | [-0.093, -0.044] | 1.0000 | 8515 | -0.0599 | -0.0094 |
| dec / gbdt / top_q / 0.100 | 1226 | 13 | 100 | 0.380 | 0.403 | -0.1027 | -0.0564 | [-0.170, -0.039] | [-0.182, -0.026] | 1.0000 | 1226 | -0.1221 | 0.0193 |
| dec / iso_market / edge_gt_0 / 0.000 | 0 | 0 | 0 | NA | NA | NA | NA | [NA, NA] | [NA, NA] | NA | 3010 | -0.0414 | NA |

- No ROI cell is positive; no cell has both clustered CI lower bounds >0; every ROI p_value is ~1.0 (bootstrap P(ROI<=0)=1). The isotonic-market coherence cell is empty (n=0: no yes/no ask below the isotonic mid minus fee).

### 3.5 Feature discovery (strict historical season WF OOS)

- `shot_diet_3p_rate`: rolling 10-game 3PA proxy = tpm / max(fga,1), lagged strictly prior (scheme/shot-diet geometry)
- `shot_luck_resid`: rolling 10-game mean of pts - (2*fga + tpm + fta), lagged strictly prior (opportunity quality/hidden luck)
- `rotation_min_trend`: last-3 minus last-10 prior minutes mean (coach/rotation microstructure)
- `fatigue_games_last7`: count of prior games within 7 days (schedule/fatigue/physicality)
- `usage_per_min10`: rolling 10-game (fga + 0.44*fta + tov)/min, lagged strictly prior (opportunity quality)

| subset | model | baseline | metric | n | mean delta | p_used | q_BH | Holm | Holm sig |
|---|---|---|---|---|---|---|---|---|---|
| ALL | cand_shot_diet_3p_rate | base | brier | 37706 | 0.000165 | 0.57098 | 0.8320 | 1.0000 | False |
| ALL | cand_shot_diet_3p_rate | base | logloss | 37706 | 0.000469 | 0.46715 | 0.7279 | 1.0000 | False |
| ALL | cand_shot_luck_resid | base | brier | 37706 | 0.000286 | 0.32329 | 0.5507 | 1.0000 | False |
| ALL | cand_shot_luck_resid | base | logloss | 37706 | 0.000635 | 0.31726 | 0.5450 | 1.0000 | False |
| ALL | cand_rotation_min_trend | base | brier | 37706 | -0.000030 | 0.91538 | 1.0000 | 1.0000 | False |
| ALL | cand_rotation_min_trend | base | logloss | 37706 | -0.000252 | 0.68201 | 0.9454 | 1.0000 | False |
| ALL | cand_fatigue_games_last7 | base | brier | 37706 | 0.000164 | 0.53787 | 0.8008 | 1.0000 | False |
| ALL | cand_fatigue_games_last7 | base | logloss | 37706 | 0.000286 | 0.63339 | 0.8903 | 1.0000 | False |
| ALL | cand_usage_per_min10 | base | brier | 37706 | 0.000222 | 0.45413 | 0.7131 | 1.0000 | False |
| ALL | cand_usage_per_min10 | base | logloss | 37706 | 0.000363 | 0.58528 | 0.8349 | 1.0000 | False |
| ALL | qnet_full | base | brier | 37706 | -0.001616 | 0.00000 | 0.0000 | 0.0001 | True |
| ALL | qnet_full | base | logloss | 37706 | -0.004151 | 0.00000 | 0.0000 | 0.0000 | True |
| pts | qnet_full | base | brier | 12951 | -0.001817 | 0.00114 | 0.0030 | 0.1451 | False |
| pts | qnet_full | base | logloss | 12951 | -0.003859 | 0.00149 | 0.0038 | 0.1836 | False |
| reb | qnet_full | base | brier | 12713 | -0.001984 | 0.00101 | 0.0027 | 0.1294 | False |
| reb | qnet_full | base | logloss | 12713 | -0.005790 | 0.00004 | 0.0001 | 0.0056 | True |
| ast | qnet_full | base | brier | 12042 | -0.001011 | 0.03176 | 0.0665 | 1.0000 | False |
| ast | qnet_full | base | logloss | 12042 | -0.002736 | 0.00820 | 0.0187 | 0.9345 | False |
| 2024-25 | qnet_full | base | brier | 19327 | -0.002670 | 0.00000 | 0.0000 | 0.0000 | True |
| 2024-25 | qnet_full | base | logloss | 19327 | -0.006874 | 0.00000 | 0.0000 | 0.0000 | True |
| 2025-26 | qnet_full | base | brier | 18379 | -0.000507 | 0.18493 | 0.3474 | 1.0000 | False |
| 2025-26 | qnet_full | base | logloss | 18379 | -0.001288 | 0.12160 | 0.2328 | 1.0000 | False |

- Single candidates are unstable: in 2025-26 all 5 individually worsen base log-loss (deltas +0.0022 to +0.0034, p<=0.0024; BH-significant); in 2024-25 rotation_min_trend/fatigue_games_last7/usage_per_min10 improve log-loss modestly but fail Holm. The full 5-candidate combination beats base on pooled ALL (Brier -0.00162, logloss -0.00415, BH/Holm significant) and 2024-25 (Brier -0.00267, logloss -0.00687, Holm significant), but 2025-26 is not significant (p_used 0.185/0.122) — treat as unstable rather than a deployable feature win.

### 3.6 Multiplicity

- Global ledger: 201 p-value cells across {'hist_wf': 48, 'feature_discovery': 72, 'roi_hist': 14, 'roi_hist_placebo': 14, 'dec_ladder': 24, 'dec_ladder_b1': 8, 'roi_dec': 10, 'roi_dec_placebo': 11} families; p<=0.005=86; BH q<=0.05=94 (beneficial 24); Holm<=0.05=66 (beneficial 17).
- Family summary: {'hist_wf': {'n': 48, 'p_le_005': 48, 'bh': 48, 'holm': 48, 'bh_ben': 12, 'holm_ben': 12}, 'feature_discovery': {'n': 72, 'p_le_005': 17, 'bh': 24, 'holm': 10, 'bh_ben': 12, 'holm_ben': 5}, 'roi_hist': {'n': 14, 'p_le_005': 0, 'bh': 0, 'holm': 0, 'bh_ben': 0, 'holm_ben': 0}, 'roi_hist_placebo': {'n': 14, 'p_le_005': 0, 'bh': 0, 'holm': 0, 'bh_ben': 0, 'holm_ben': 0}, 'dec_ladder': {'n': 24, 'p_le_005': 15, 'bh': 16, 'holm': 8, 'bh_ben': 0, 'holm_ben': 0}, 'dec_ladder_b1': {'n': 8, 'p_le_005': 6, 'bh': 6, 'holm': 0, 'bh_ben': 0, 'holm_ben': 0}, 'roi_dec': {'n': 10, 'p_le_005': 0, 'bh': 0, 'holm': 0, 'bh_ben': 0, 'holm_ben': 0}, 'roi_dec_placebo': {'n': 11, 'p_le_005': 0, 'bh': 0, 'holm': 0, 'bh_ben': 0, 'holm_ben': 0}}.
- All ROI families (dec/hist/placebo) have 0 BH/Holm-significant cells. Dec ladder cells are BH/Holm-significant only as HARMFUL (qnet/GBDT worse than Kalshi mid); historical WF beneficial cells are qnet_full vs GBDT and qnet_full vs base calibration, not ROI or market beats.

## 4. Gate checks

- Test ET dates: 13 (`dates_ge_15_test=False`); test games: 100.
- Dec ROI gate-pass cells: []; historical ROI gate-pass cells: []; positive-ROI both-CI-lower>0 cells: dec [], hist [].
- qnet beats Kalshi mid on BOTH Brier & log-loss: False; beats B1 close on BOTH: False; beats GBDT on BOTH: False.
- `EDGE=False`, `DEPLOYABLE_FIX=False`. F3/EDGE certification status: **INCONCLUSIVE on the 15-date gate** (13 test ET dates), overall **NO EDGE** on calibration/ROI evidence.

## 5. Why it missed and next branches

1. **No coherence mispricing to expose:** Kalshi mid/ask ladders are already monotone in 3,541/3,541 test ladders and the isotonic mid deviation is 0.0; the hypothetical rung-to-rung incoherence is absent. The net has 0 violations by construction, but that did not create an edge.
2. **No incremental information over the market:** the net loses to Kalshi mid on Dec-2026 ladder Brier (+0.0056) and log-loss (+0.0152), and loses to real-vig consensus fair on historical WF (+0.0101 Brier / +0.0234 logloss). It only beats the per-rung GBDT baseline, which is itself much worse than market mid.
3. **Deviation selection is anti-predictive:** top-decile deviation rungs lose -9.66% post-fee vs price-matched placebo -0.32%; all ROI cells are negative and clustered CIs exclude 0 on the negative side. The fixed test window also has only 13 ET dates (<15) and B1 close covers 25% of rungs (8 dates).
4. **Next branch 1:** shrink the coherent distributional net toward Kalshi mid (market-anchored monotone quantile CDF or per-stat ladder logit blend with monotone constraints) and test only residual deviations; require Brier/log-loss improvement vs mid before ROI.
5. **Next branch 2:** rerun when the Dec-2026 test window reaches >=15 settled ET dates with full B1 coverage, and add player opportunity/availability features (active roster, teammate absences, projected minutes/injury status) to improve the player-game distribution before testing ladder deviations.

## 6. Artifacts and hygiene

- Script: `research/freebuff_runs/fbq890_ml_multitask_coherent_ladder_quantile_net.py`; metrics JSON: `research/freebuff_runs/fbq890_ml_multitask_coherent_ladder_quantile_net.json`; report: `research/freebuff_runs/fbq890_ml_multitask_coherent_ladder_quantile_net.md`.
- OOS predictions CSV kept: **False** (verdict not EDGE/DEPLOYABLE FIX); intermediate raw prediction/feature parquets and logs deleted after eval; compact eval JSON/report/script remain. No tracked report overwritten; read-only inputs only; no SQLite opened; no bets/RFQs/APIs/secrets; no git commit/push.
