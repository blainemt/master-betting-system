# FBQ-845 — Market-anchored hierarchical logit blend per series for the Dec-2026 live model

Research only. Read-only shared inputs; new files only inside `research/freebuff_runs/`. No SQLite DB opened or written, no bets/RFQs/trading API calls, no recorder/live-model/daemon changes, no secrets read, no git commit/push. ET slate_date via `game_start_utc` -> America/New_York; outcomes from `research/forward_tracker/results.jsonl`; real Kalshi asks only (no `translated_main_fair`); spread<=0.05; exact taker fee ceil(0.07*p*(1-p)*100)/100. Generated: 2026-12-28T00:02:17+00:00

## Verdict — NO EDGE

- **Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Confidence: high that the hierarchical blend does not beat Kalshi mid in this Dec-2026 window; low for any ROI proof because the test window has 10 ET dates (<15 gate).
- **Strongest counterargument first:** The per-series train fit looks promising for NBA props (b_s ~ 0.15-0.41), which could suggest the model adds signal there; however train-to-test instability reverses it: model_p is worse than Kalshi mid in every series except KXNHLPTS in the OOS test window (test Brier model_p 0.1405 vs mid 0.1346 overall), the pooled b is ~0.003 (CI includes 0), the EB ridge shrinks b_s toward the pool, per-series OOS blend degrades Brier in 7 of 8 series on the expanding-WF test (and all 8 on the fixed-train holdout), and with only 10 test ET dates the ROI gate (n>=50 bets over >=15 ET dates) cannot be met.
- **Primary OOS panel (expanding WF by ET date):** n=22403 side-legs, 10 ET dates (2026-12-13..2026-12-25), 326 games, 8 series; train initial 2026-12-03..2026-12-12; zero train/test game overlap.
- **Why EDGE is false:** test ET dates=10 < 15 required; no blend ROI cell has both clustered CI lower bounds > 0; no ROI cell passes n>=50/>=15 dates with BH q<=0.05 and Holm. EDGE is unreachable by construction in this 10-date test window. (No ROI cell is BH- or Holm-significant; the only non-empty blend-rule cells are the per-series blend n=632 ROI -5.18% (both CI lower<0, p=0.93) and the price-matched placebo n=27-38 ROI -17.6% to -19.5%; pooled/EB/anchored cells are empty.)
- **Why DEPLOYABLE FIX is false:** the best pooled/EB blend changes test Brier by only tiny margins vs Kalshi mid and does not clear the clustered CI + BH/Holm calibration gate on both Brier and log-loss; BH-significant delta cells are dominated by blend vs raw model_p (re-anchoring to mid; placebo also beats model_p), the only vs-mid BH cell is per-series significantly worse in the fixed split, and feature BH cells are not Holm-significant.
- **Shrinkage result:** EB ridge CV selected the largest lambda in the grid (full lam3=100000.0, anchored lamp=10000.0); deviations shrink to the pool (pooled b=0.0028), so all series weights collapse to the pooled blend, confirming the counterargument.

## 1. Data audit and guardrails

- **Shared inputs (verified, read-only):** `kalshi_pregame_snapshots.parquet` 3,028,906 rows; `book_game_snapshots_dec.parquet` 1,515,041 rows; `sharp_event_odds.parquet` 5,442,994 rows; `results.jsonl` 31,540 lines; `nba_games.parquet` 3,904; `nhl_games.parquet` 4,547; `nfl_games.parquet` 1,127; `nba_box_player_games.parquet` 6,579; `nhl_box_player_games.parquet` 17,712; `nfl_box_player_games.parquet` exists=False; `kalshi_combo_legs.parquet` 17,881; `shadow_sim.parquet` 9,989; `quote_time_log` 560 files / 3,243,840 rows (metadata count).
- **F3 coverage gate:** full quote_time_log + results.jsonl settled panel = 61,911 side-legs, 30,964 tickers, 20 ET dates (2026-12-03..2026-12-25), sports {'NCAAB': 29166, 'NBA': 28499, 'NHL': 4246}; gate PASS=True (>=15 dates, >=23k legs). ET-vs-game_date_pt mismatches: 1.
- **Analysis universe:** spread<=0.05, 0.05<ask<0.99, served model_p, slate_date<=2026-12-26. n=48,959 (train 26,556, test 22,403); series {'KXNCAAMBTOTAL': 10082, 'KXNCAAMBSPREAD': 7469, 'KXNBAREB': 7465, 'KXNBAPTS': 7141, 'KXNBA3PT': 6935, 'KXNBAAST': 5099, 'KXNHLPTS': 4166, 'KXNCAAMBGAME': 602}; train/test game overlap=0; Nov 28-29 rows used=0.
- **Guardrails:** `translated_main_fair` rows used=0; real Kalshi asks only; exact taker fee; spread<=0.05; DNP/void excluded (only settled yes/no outcomes used); no SQLite DB opened; no maker-ROI claim; no naive independent product baseline; no nth-root smear; ET slate dates; chronological expanding WF; game- and date-clustered CIs; BH and Holm across every tested cell.

## 2. Methods

- **Target blend:** p = sigmoid(a_s*logit(mid) + b_s*logit(model_p) + c_s), where mid = (bid+ask)/2 (Kalshi latest pregame quote). Fitted variants: (1) pooled (a,b,c); (2) per-series (a_s,b_s,c_s); (3) empirical-Bayes hierarchical ridge shrinking (c_s,a_s,b_s) toward the pool, lambda chosen by 5-fold game-grouped CV on train; (4) anchored EB p=sigmoid(logit(mid)+b_s*logit(model_p)) with b_s shrunk to the pool; (5) price-matched placebo: game-block permuted model_p within series, same functional form.
- **Primary OOS:** expanding walk-forward by ET slate_date over the fixed test window 2026-12-13..2026-12-25 (initial train 2026-12-03..2026-12-12); CV lambda fixed from the initial train (full ridge lam3=100000.0, anchored lamp=10000.0). Also reported: fixed-train holdout (train Dec 3-12 only).
- **Inference:** paired Brier/log-loss deltas with ET-date- and game-clustered t p-values and cluster-bootstrap 95% CIs (B=2000 display / 1500 ledger cells); per-series b_s with cluster-robust sandwich SEs; train b heterogeneity Q and pooled-vs-series likelihood-ratio test; BH and Holm over every p-value cell.
- **ROI:** taker bets at real ask where blend p - ask - fee > 0 and p - mid >= {0, 0.5c, 1c, 2c, 3c}; profit = hit*(1-ask) - (1-hit)*ask - fee; ROI = profit/capital(cost at ask); game- and ET-date-cluster bootstrap CIs and p(ROI<=0); every blend cell compared to the same rule on the price-matched placebo blend.
- **B1_market_close:** book_game_snapshots_dec contains only game markets (no props) and no verified team-code map, so B1 book close is unavailable for Dec-2026 player props; Kalshi latest-pregame mid (median ~21 min to tip) is used as the closing-mid proxy and tested.

## 3. Train per-series blend weights (b_s CIs)

Pooled train weights: c=0.00119, a=1.01572, b=0.00277 (game SE 0.08427, date SE 0.07635, p_used=0.974, CI excludes 0 both=False). Series b heterogeneity Q=10.02 (df=7, p=0.1873); pooled-vs-series LRT=40.1 (df=21, p=0.0073).

Only series whose b_s 95% CI excludes 0 under BOTH game and date clustering are flagged in the last column. (All other series are listed for completeness; they do not qualify.)

| series | n_train | dates | c | a | b | b_se_game | b_SE_date | b_CI_game | b_CI_date | b CI excludes 0 (both) | p_used |
|---|---|---|---|---|---|---|---|---|---|---|---|
| KXNBA3PT | 2922 | 9 | -0.0020 | 0.6946 | 0.3166 | 0.2870 | 0.1827 | [-0.2631, 0.8963] | [-0.1047, 0.7379] | False | 0.2765 |
| KXNBAAST | 2111 | 9 | 0.0020 | 0.5965 | 0.4110 | 0.2691 | 0.3791 | [-0.1325, 0.9544] | [-0.4632, 1.2851] | False | 0.3099 |
| KXNBAPTS | 2895 | 9 | -0.0039 | 0.8904 | 0.1518 | 0.2428 | 0.1463 | [-0.3385, 0.6422] | [-0.1855, 0.4892] | False | 0.5352 |
| KXNBAREB | 3098 | 9 | 0.0002 | 0.7276 | 0.2906 | 0.2188 | 0.1443 | [-0.1513, 0.7324] | [-0.0422, 0.6233] | False | 0.1915 |
| KXNCAAMBGAME | 365 | 10 | 0.0084 | 1.5660 | -0.4328 | 0.2327 | 0.1958 | [-0.8917, 0.0262] | [-0.8758, 0.0103] | False | 0.0644 |
| KXNCAAMBSPREAD | 4950 | 10 | 0.0068 | 1.0704 | -0.0175 | 0.1268 | 0.0917 | [-0.2670, 0.2320] | [-0.2249, 0.1898] | False | 0.8903 |
| KXNCAAMBTOTAL | 6884 | 10 | 0.0011 | 1.1848 | -0.1393 | 0.2101 | 0.1656 | [-0.5525, 0.2739] | [-0.5140, 0.2354] | False | 0.5077 |
| KXNHLPTS | 3331 | 10 | 0.0002 | 1.1546 | -0.1364 | 0.2058 | 0.1771 | [-0.5461, 0.2733] | [-0.5370, 0.2642] | False | 0.5094 |

**Series with b_s CI excluding 0 on train:** none. **EB hierarchical train b_s (shrunk to pool):** c=0.0012, a=1.0158, b=0.0025; per-series EB b_s from the last fold in JSON `wf_folds`.

## 4. Primary OOS results (expanding WF by ET date, test Dec 13-25)

| subset | n | dates | hit | Brier mid | Brier model | Brier pooled | Brier series | Brier EB | Brier anchored | LL mid | LL pooled | LL EB |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | 22403 | 10 | 0.512 | 0.134582 | 0.140493 | 0.134529 | 0.134854 | 0.134529 | 0.134519 | 0.43085 | 0.43075 | 0.43075 |
| KXNBA3PT | 4013 | 8 | 0.508 | 0.130024 | 0.134873 | 0.129980 | 0.130272 | 0.129981 | 0.129996 | 0.41899 | 0.41869 | 0.41869 |
| KXNBAAST | 2988 | 8 | 0.513 | 0.123507 | 0.130545 | 0.123389 | 0.124301 | 0.123392 | 0.123420 | 0.40555 | 0.40527 | 0.40528 |
| KXNBAPTS | 4246 | 8 | 0.505 | 0.147671 | 0.154475 | 0.147752 | 0.147836 | 0.147750 | 0.147747 | 0.46433 | 0.46466 | 0.46465 |
| KXNBAREB | 4367 | 8 | 0.507 | 0.135261 | 0.139364 | 0.135230 | 0.135308 | 0.135231 | 0.135235 | 0.43254 | 0.43245 | 0.43246 |
| KXNCAAMBGAME | 237 | 9 | 0.549 | 0.160154 | 0.174202 | 0.160139 | 0.164578 | 0.160141 | 0.160189 | 0.48407 | 0.48409 | 0.48409 |
| KXNCAAMBSPREAD | 2519 | 8 | 0.546 | 0.136930 | 0.154572 | 0.137009 | 0.137216 | 0.137010 | 0.137069 | 0.43455 | 0.43537 | 0.43537 |
| KXNCAAMBTOTAL | 3198 | 8 | 0.507 | 0.134404 | 0.134722 | 0.134189 | 0.134322 | 0.134181 | 0.134027 | 0.42999 | 0.42941 | 0.42940 |
| KXNHLPTS | 835 | 4 | 0.502 | 0.112355 | 0.107966 | 0.111902 | 0.112728 | 0.111917 | 0.111878 | 0.37629 | 0.37454 | 0.37460 |

**Paired OOS deltas vs Kalshi mid and raw model_p (negative = better; CIs clustered; q/Holm global):**

| subset | model | baseline | metric | n | mean delta | CI date | CI game | p_date | p_game | p_used | q_BH | Holm |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | p_pooled | p_mid | brier | 22403 | -0.000053 | [-0.000090, 0.000001] | [-0.000148, 0.000046] | 0.050 | 0.272 | 0.272 | 0.526 | 1.000 |
| ALL | p_pooled | p_mid | logloss | 22403 | -0.000101 | [-0.000269, 0.000121] | [-0.000462, 0.000253] | 0.347 | 0.579 | 0.579 | 0.784 | 1.000 |
| ALL | p_pooled | p_model | brier | 22403 | -0.005964 | [-0.008291, -0.004167] | [-0.008652, -0.003552] | 0.000 | 0.000 | 0.000 | 0.005 | 0.135 |
| ALL | p_pooled | p_model | logloss | 22403 | -0.019730 | [-0.026509, -0.013766] | [-0.027716, -0.012222] | 0.000 | 0.000 | 0.000 | 0.005 | 0.135 |
| ALL | p_series | p_mid | brier | 22403 | 0.000272 | [0.000019, 0.000607] | [-0.000008, 0.000549] | 0.108 | 0.068 | 0.108 | 0.319 | 1.000 |
| ALL | p_series | p_mid | logloss | 22403 | 0.000816 | [0.000144, 0.001837] | [-0.000059, 0.001690] | 0.081 | 0.066 | 0.081 | 0.251 | 1.000 |
| ALL | p_series | p_model | brier | 22403 | -0.005639 | [-0.007801, -0.003851] | [-0.008179, -0.003257] | 0.000 | 0.000 | 0.000 | 0.005 | 0.160 |
| ALL | p_series | p_model | logloss | 22403 | -0.018813 | [-0.025882, -0.012934] | [-0.026833, -0.011088] | 0.000 | 0.000 | 0.000 | 0.005 | 0.146 |
| ALL | p_eb | p_mid | brier | 22403 | -0.000053 | [-0.000092, -0.000002] | [-0.000146, 0.000044] | 0.049 | 0.272 | 0.272 | 0.526 | 1.000 |
| ALL | p_eb | p_mid | logloss | 22403 | -0.000101 | [-0.000263, 0.000129] | [-0.000438, 0.000257] | 0.343 | 0.580 | 0.580 | 0.784 | 1.000 |
| ALL | p_eb | p_model | brier | 22403 | -0.005964 | [-0.008445, -0.004128] | [-0.008467, -0.003708] | 0.000 | 0.000 | 0.000 | 0.005 | 0.135 |
| ALL | p_eb | p_model | logloss | 22403 | -0.019729 | [-0.027092, -0.013506] | [-0.028136, -0.012439] | 0.000 | 0.000 | 0.000 | 0.005 | 0.135 |
| ALL | p_anchored | p_mid | brier | 22403 | -0.000063 | [-0.000130, 0.000001] | [-0.000169, 0.000039] | 0.092 | 0.243 | 0.243 | 0.502 | 1.000 |
| ALL | p_anchored | p_mid | logloss | 22403 | -0.000140 | [-0.000368, 0.000062] | [-0.000508, 0.000249] | 0.240 | 0.459 | 0.459 | 0.664 | 1.000 |
| ALL | p_anchored | p_model | brier | 22403 | -0.005974 | [-0.008041, -0.004071] | [-0.008364, -0.003635] | 0.000 | 0.000 | 0.000 | 0.005 | 0.122 |
| ALL | p_anchored | p_model | logloss | 22403 | -0.019768 | [-0.027296, -0.013388] | [-0.027627, -0.012261] | 0.000 | 0.000 | 0.000 | 0.005 | 0.129 |
| ALL | p_plac_pooled | p_mid | brier | 22403 | 0.000006 | [-0.000048, 0.000078] | [-0.000091, 0.000105] | 0.845 | 0.897 | 0.897 | 1.000 | 1.000 |
| ALL | p_plac_pooled | p_mid | logloss | 22403 | 0.000002 | [-0.000222, 0.000261] | [-0.000370, 0.000363] | 0.986 | 0.990 | 0.990 | 1.000 | 1.000 |
| ALL | p_plac_pooled | p_model | brier | 22403 | -0.005904 | [-0.008183, -0.003967] | [-0.008497, -0.003507] | 0.000 | 0.000 | 0.000 | 0.005 | 0.148 |
| ALL | p_plac_pooled | p_model | logloss | 22403 | -0.019626 | [-0.027137, -0.013471] | [-0.028666, -0.011948] | 0.000 | 0.000 | 0.000 | 0.005 | 0.143 |
| KXNBA3PT | p_pooled | p_mid | brier | 4013 | -0.000044 | [-0.000158, 0.000069] | [-0.000194, 0.000119] | 0.503 | 0.578 | 0.578 | 0.784 | 1.000 |
| KXNBA3PT | p_pooled | p_mid | logloss | 4013 | -0.000301 | [-0.000701, 0.000087] | [-0.000870, 0.000251] | 0.221 | 0.308 | 0.308 | 0.526 | 1.000 |
| KXNBA3PT | p_series | p_mid | brier | 4013 | 0.000248 | [-0.000051, 0.000794] | [-0.000193, 0.000686] | 0.252 | 0.265 | 0.265 | 0.517 | 1.000 |
| KXNBA3PT | p_series | p_mid | logloss | 4013 | 0.000591 | [-0.000218, 0.001694] | [-0.000753, 0.002011] | 0.257 | 0.402 | 0.402 | 0.597 | 1.000 |
| KXNBA3PT | p_eb | p_mid | brier | 4013 | -0.000043 | [-0.000151, 0.000079] | [-0.000196, 0.000118] | 0.509 | 0.588 | 0.588 | 0.788 | 1.000 |
| KXNBA3PT | p_eb | p_mid | logloss | 4013 | -0.000296 | [-0.000703, 0.000080] | [-0.000860, 0.000305] | 0.225 | 0.319 | 0.319 | 0.526 | 1.000 |
| KXNBA3PT | p_anchored | p_mid | brier | 4013 | -0.000028 | [-0.000136, 0.000111] | [-0.000188, 0.000132] | 0.679 | 0.732 | 0.732 | 0.920 | 1.000 |
| KXNBA3PT | p_anchored | p_mid | logloss | 4013 | -0.000220 | [-0.000606, 0.000182] | [-0.000750, 0.000365] | 0.336 | 0.463 | 0.463 | 0.668 | 1.000 |
| KXNBA3PT | p_plac_pooled | p_mid | brier | 4013 | -0.000081 | [-0.000220, 0.000064] | [-0.000228, 0.000068] | 0.343 | 0.305 | 0.343 | 0.541 | 1.000 |
| KXNBA3PT | p_plac_pooled | p_mid | logloss | 4013 | -0.000410 | [-0.000931, 0.000041] | [-0.001016, 0.000158] | 0.167 | 0.186 | 0.186 | 0.454 | 1.000 |
| KXNBAAST | p_pooled | p_mid | brier | 2988 | -0.000118 | [-0.000221, -0.000035] | [-0.000242, 0.000002] | 0.052 | 0.065 | 0.065 | 0.205 | 1.000 |
| KXNBAAST | p_pooled | p_mid | logloss | 2988 | -0.000280 | [-0.000762, 0.000068] | [-0.000819, 0.000241] | 0.267 | 0.309 | 0.309 | 0.526 | 1.000 |
| KXNBAAST | p_series | p_mid | brier | 2988 | 0.000794 | [-0.000019, 0.001852] | [-0.000222, 0.001881] | 0.149 | 0.144 | 0.149 | 0.395 | 1.000 |
| KXNBAAST | p_series | p_mid | logloss | 2988 | 0.001663 | [-0.000041, 0.004022] | [-0.001164, 0.004566] | 0.136 | 0.257 | 0.257 | 0.507 | 1.000 |
| KXNBAAST | p_eb | p_mid | brier | 2988 | -0.000115 | [-0.000214, -0.000030] | [-0.000230, 0.000006] | 0.051 | 0.065 | 0.065 | 0.205 | 1.000 |
| KXNBAAST | p_eb | p_mid | logloss | 2988 | -0.000272 | [-0.000703, 0.000064] | [-0.000743, 0.000250] | 0.264 | 0.309 | 0.309 | 0.526 | 1.000 |
| KXNBAAST | p_anchored | p_mid | brier | 2988 | -0.000087 | [-0.000171, -0.000009] | [-0.000201, 0.000031] | 0.100 | 0.148 | 0.148 | 0.395 | 1.000 |
| KXNBAAST | p_anchored | p_mid | logloss | 2988 | -0.000243 | [-0.000639, 0.000057] | [-0.000714, 0.000223] | 0.243 | 0.320 | 0.320 | 0.526 | 1.000 |
| KXNBAAST | p_plac_pooled | p_mid | brier | 2988 | -0.000107 | [-0.000261, 0.000024] | [-0.000260, 0.000071] | 0.220 | 0.211 | 0.220 | 0.471 | 1.000 |
| KXNBAAST | p_plac_pooled | p_mid | logloss | 2988 | -0.000214 | [-0.000907, 0.000483] | [-0.000876, 0.000496] | 0.587 | 0.561 | 0.587 | 0.788 | 1.000 |
| KXNBAPTS | p_pooled | p_mid | brier | 4246 | 0.000081 | [-0.000008, 0.000244] | [-0.000090, 0.000244] | 0.221 | 0.380 | 0.380 | 0.579 | 1.000 |
| KXNBAPTS | p_pooled | p_mid | logloss | 4246 | 0.000326 | [0.000034, 0.000802] | [-0.000289, 0.000977] | 0.130 | 0.316 | 0.316 | 0.526 | 1.000 |
| KXNBAPTS | p_series | p_mid | brier | 4246 | 0.000165 | [-0.000021, 0.000508] | [-0.000098, 0.000431] | 0.300 | 0.246 | 0.300 | 0.526 | 1.000 |
| KXNBAPTS | p_series | p_mid | logloss | 4246 | 0.000482 | [-0.000031, 0.001510] | [-0.000257, 0.001216] | 0.277 | 0.211 | 0.277 | 0.526 | 1.000 |
| KXNBAPTS | p_eb | p_mid | brier | 4246 | 0.000079 | [-0.000006, 0.000229] | [-0.000094, 0.000249] | 0.226 | 0.383 | 0.383 | 0.582 | 1.000 |
| KXNBAPTS | p_eb | p_mid | logloss | 4246 | 0.000318 | [0.000029, 0.000778] | [-0.000287, 0.000969] | 0.132 | 0.319 | 0.319 | 0.526 | 1.000 |
| KXNBAPTS | p_anchored | p_mid | brier | 4246 | 0.000075 | [-0.000013, 0.000220] | [-0.000083, 0.000237] | 0.235 | 0.364 | 0.364 | 0.563 | 1.000 |
| KXNBAPTS | p_anchored | p_mid | logloss | 4246 | 0.000296 | [0.000007, 0.000788] | [-0.000236, 0.000806] | 0.152 | 0.301 | 0.301 | 0.526 | 1.000 |
| KXNBAPTS | p_plac_pooled | p_mid | brier | 4246 | 0.000104 | [0.000021, 0.000231] | [-0.000093, 0.000307] | 0.092 | 0.304 | 0.304 | 0.526 | 1.000 |
| KXNBAPTS | p_plac_pooled | p_mid | logloss | 4246 | 0.000444 | [0.000120, 0.000902] | [-0.000281, 0.001218] | 0.061 | 0.246 | 0.246 | 0.502 | 1.000 |
| KXNBAREB | p_pooled | p_mid | brier | 4367 | -0.000031 | [-0.000136, 0.000085] | [-0.000175, 0.000100] | 0.617 | 0.662 | 0.662 | 0.862 | 1.000 |
| KXNBAREB | p_pooled | p_mid | logloss | 4367 | -0.000090 | [-0.000432, 0.000271] | [-0.000577, 0.000410] | 0.675 | 0.731 | 0.731 | 0.920 | 1.000 |
| KXNBAREB | p_series | p_mid | brier | 4367 | 0.000047 | [-0.000225, 0.000417] | [-0.000695, 0.000823] | 0.779 | 0.906 | 0.906 | 1.000 | 1.000 |
| KXNBAREB | p_series | p_mid | logloss | 4367 | 0.000312 | [-0.000507, 0.001276] | [-0.001742, 0.002267] | 0.520 | 0.763 | 0.763 | 0.937 | 1.000 |
| KXNBAREB | p_eb | p_mid | brier | 4367 | -0.000030 | [-0.000133, 0.000082] | [-0.000175, 0.000111] | 0.624 | 0.676 | 0.676 | 0.874 | 1.000 |
| KXNBAREB | p_eb | p_mid | logloss | 4367 | -0.000085 | [-0.000443, 0.000270] | [-0.000565, 0.000429] | 0.688 | 0.745 | 0.745 | 0.929 | 1.000 |
| KXNBAREB | p_anchored | p_mid | brier | 4367 | -0.000026 | [-0.000126, 0.000084] | [-0.000169, 0.000110] | 0.667 | 0.729 | 0.729 | 0.920 | 1.000 |
| KXNBAREB | p_anchored | p_mid | logloss | 4367 | -0.000074 | [-0.000455, 0.000325] | [-0.000557, 0.000457] | 0.737 | 0.778 | 0.778 | 0.952 | 1.000 |
| KXNBAREB | p_plac_pooled | p_mid | brier | 4367 | -0.000025 | [-0.000177, 0.000125] | [-0.000168, 0.000120] | 0.785 | 0.749 | 0.785 | 0.958 | 1.000 |
| KXNBAREB | p_plac_pooled | p_mid | logloss | 4367 | -0.000061 | [-0.000540, 0.000435] | [-0.000682, 0.000545] | 0.828 | 0.852 | 0.852 | 1.000 | 1.000 |
| KXNCAAMBGAME | p_pooled | p_mid | brier | 237 | -0.000016 | [-0.000747, 0.000702] | [-0.000651, 0.000670] | 0.971 | 0.965 | 0.971 | 1.000 | 1.000 |
| KXNCAAMBGAME | p_pooled | p_mid | logloss | 237 | 0.000020 | [-0.002211, 0.001904] | [-0.002310, 0.002810] | 0.987 | 0.988 | 0.988 | 1.000 | 1.000 |
| KXNCAAMBGAME | p_series | p_mid | brier | 237 | 0.004424 | [-0.000607, 0.011467] | [-0.002824, 0.011697] | 0.165 | 0.258 | 0.258 | 0.507 | 1.000 |
| KXNCAAMBGAME | p_series | p_mid | logloss | 237 | 0.010406 | [0.000880, 0.024968] | [-0.008653, 0.032108] | 0.116 | 0.312 | 0.312 | 0.526 | 1.000 |
| KXNCAAMBGAME | p_eb | p_mid | brier | 237 | -0.000013 | [-0.000746, 0.000658] | [-0.000700, 0.000674] | 0.975 | 0.970 | 0.975 | 1.000 | 1.000 |
| KXNCAAMBGAME | p_eb | p_mid | logloss | 237 | 0.000027 | [-0.002138, 0.001951] | [-0.002179, 0.002724] | 0.983 | 0.983 | 0.983 | 1.000 | 1.000 |
| KXNCAAMBGAME | p_anchored | p_mid | brier | 237 | 0.000034 | [-0.000687, 0.000764] | [-0.000739, 0.000816] | 0.940 | 0.931 | 0.940 | 1.000 | 1.000 |
| KXNCAAMBGAME | p_anchored | p_mid | logloss | 237 | 0.000076 | [-0.001983, 0.002032] | [-0.002228, 0.002569] | 0.951 | 0.950 | 0.951 | 1.000 | 1.000 |
| KXNCAAMBGAME | p_plac_pooled | p_mid | brier | 237 | 0.001139 | [0.000006, 0.003140] | [-0.000609, 0.002888] | 0.173 | 0.192 | 0.192 | 0.454 | 1.000 |
| KXNCAAMBGAME | p_plac_pooled | p_mid | logloss | 237 | 0.002755 | [-0.000568, 0.007155] | [-0.001831, 0.008318] | 0.194 | 0.283 | 0.283 | 0.526 | 1.000 |
| KXNCAAMBSPREAD | p_pooled | p_mid | brier | 2519 | 0.000079 | [-0.000158, 0.000397] | [-0.000340, 0.000525] | 0.574 | 0.719 | 0.719 | 0.919 | 1.000 |
| KXNCAAMBSPREAD | p_pooled | p_mid | logloss | 2519 | 0.000822 | [-0.000363, 0.002286] | [-0.000792, 0.002444] | 0.269 | 0.320 | 0.320 | 0.526 | 1.000 |
| KXNCAAMBSPREAD | p_series | p_mid | brier | 2519 | 0.000285 | [-0.000241, 0.001121] | [-0.000345, 0.000875] | 0.442 | 0.365 | 0.442 | 0.644 | 1.000 |
| KXNCAAMBSPREAD | p_series | p_mid | logloss | 2519 | 0.001468 | [-0.000503, 0.005488] | [-0.000704, 0.003864] | 0.340 | 0.212 | 0.340 | 0.541 | 1.000 |
| KXNCAAMBSPREAD | p_eb | p_mid | brier | 2519 | 0.000080 | [-0.000155, 0.000386] | [-0.000312, 0.000516] | 0.565 | 0.710 | 0.710 | 0.914 | 1.000 |
| KXNCAAMBSPREAD | p_eb | p_mid | logloss | 2519 | 0.000817 | [-0.000334, 0.002263] | [-0.000668, 0.002547] | 0.264 | 0.312 | 0.312 | 0.526 | 1.000 |
| KXNCAAMBSPREAD | p_anchored | p_mid | brier | 2519 | 0.000139 | [-0.000131, 0.000465] | [-0.000281, 0.000567] | 0.377 | 0.533 | 0.533 | 0.745 | 1.000 |
| KXNCAAMBSPREAD | p_anchored | p_mid | logloss | 2519 | 0.000826 | [-0.000176, 0.001970] | [-0.000607, 0.002329] | 0.171 | 0.286 | 0.286 | 0.526 | 1.000 |
| KXNCAAMBSPREAD | p_plac_pooled | p_mid | brier | 2519 | -0.000008 | [-0.000411, 0.000516] | [-0.000375, 0.000362] | 0.976 | 0.968 | 0.976 | 1.000 | 1.000 |
| KXNCAAMBSPREAD | p_plac_pooled | p_mid | logloss | 2519 | -0.000132 | [-0.001870, 0.001824] | [-0.001601, 0.001308] | 0.901 | 0.858 | 0.901 | 1.000 | 1.000 |
| KXNCAAMBTOTAL | p_pooled | p_mid | brier | 3198 | -0.000215 | [-0.000538, 0.000007] | [-0.000533, 0.000114] | 0.152 | 0.199 | 0.199 | 0.458 | 1.000 |
| KXNCAAMBTOTAL | p_pooled | p_mid | logloss | 3198 | -0.000575 | [-0.001810, 0.000429] | [-0.001672, 0.000460] | 0.321 | 0.318 | 0.321 | 0.526 | 1.000 |
| KXNCAAMBTOTAL | p_series | p_mid | brier | 3198 | -0.000082 | [-0.001034, 0.000902] | [-0.001002, 0.000888] | 0.860 | 0.867 | 0.867 | 1.000 | 1.000 |
| KXNCAAMBTOTAL | p_series | p_mid | logloss | 3198 | 0.000207 | [-0.002907, 0.003723] | [-0.002764, 0.003536] | 0.906 | 0.898 | 0.906 | 1.000 | 1.000 |
| KXNCAAMBTOTAL | p_eb | p_mid | brier | 3198 | -0.000223 | [-0.000538, 0.000016] | [-0.000565, 0.000115] | 0.154 | 0.200 | 0.200 | 0.458 | 1.000 |
| KXNCAAMBTOTAL | p_eb | p_mid | logloss | 3198 | -0.000591 | [-0.001862, 0.000406] | [-0.001714, 0.000570] | 0.326 | 0.324 | 0.326 | 0.532 | 1.000 |
| KXNCAAMBTOTAL | p_anchored | p_mid | brier | 3198 | -0.000377 | [-0.000862, -0.000060] | [-0.000831, 0.000088] | 0.104 | 0.097 | 0.104 | 0.311 | 1.000 |
| KXNCAAMBTOTAL | p_anchored | p_mid | logloss | 3198 | -0.000985 | [-0.002493, 0.000102] | [-0.002395, 0.000347] | 0.191 | 0.173 | 0.191 | 0.454 | 1.000 |
| KXNCAAMBTOTAL | p_plac_pooled | p_mid | brier | 3198 | 0.000118 | [-0.000269, 0.000475] | [-0.000200, 0.000449] | 0.593 | 0.477 | 0.593 | 0.788 | 1.000 |
| KXNCAAMBTOTAL | p_plac_pooled | p_mid | logloss | 3198 | 0.000380 | [-0.000870, 0.001449] | [-0.000734, 0.001578] | 0.556 | 0.517 | 0.556 | 0.764 | 1.000 |
| KXNHLPTS | p_pooled | p_mid | brier | 835 | -0.000453 | [-0.000804, 0.000093] | [-0.000832, -0.000012] | 0.152 | 0.057 | 0.152 | 0.401 | 1.000 |
| KXNHLPTS | p_pooled | p_mid | logloss | 835 | -0.001745 | [-0.003060, 0.000640] | [-0.003104, -0.000222] | 0.196 | 0.048 | 0.196 | 0.458 | 1.000 |
| KXNHLPTS | p_series | p_mid | brier | 835 | 0.000373 | [-0.000678, 0.001570] | [-0.000586, 0.001441] | 0.576 | 0.506 | 0.576 | 0.784 | 1.000 |
| KXNHLPTS | p_series | p_mid | logloss | 835 | 0.000834 | [-0.002073, 0.004186] | [-0.002346, 0.004338] | 0.672 | 0.634 | 0.672 | 0.872 | 1.000 |
| KXNHLPTS | p_eb | p_mid | brier | 835 | -0.000438 | [-0.000768, 0.000099] | [-0.000834, 0.000020] | 0.161 | 0.067 | 0.161 | 0.408 | 1.000 |
| KXNHLPTS | p_eb | p_mid | logloss | 835 | -0.001685 | [-0.003010, 0.000686] | [-0.003110, 0.000025] | 0.207 | 0.058 | 0.207 | 0.464 | 1.000 |
| KXNHLPTS | p_anchored | p_mid | brier | 835 | -0.000476 | [-0.000870, 0.000107] | [-0.000925, 0.000027] | 0.162 | 0.084 | 0.162 | 0.408 | 1.000 |
| KXNHLPTS | p_anchored | p_mid | logloss | 835 | -0.001674 | [-0.003153, 0.000757] | [-0.003180, 0.000350] | 0.219 | 0.089 | 0.219 | 0.471 | 1.000 |
| KXNHLPTS | p_plac_pooled | p_mid | brier | 835 | -0.000210 | [-0.000538, 0.000191] | [-0.000565, 0.000162] | 0.412 | 0.291 | 0.412 | 0.609 | 1.000 |
| KXNHLPTS | p_plac_pooled | p_mid | logloss | 835 | -0.000973 | [-0.002403, 0.000777] | [-0.002121, 0.000345] | 0.400 | 0.189 | 0.400 | 0.596 | 1.000 |

**Fixed-train holdout (train Dec 3-12 only) headline ALL cells:**

| model | baseline | metric | n | mean delta | CI date | CI game | p_used | q_BH | Holm |
|---|---|---|---|---|---|---|---|---|---|
| p_pooled | p_mid | brier | 22403 | -0.000039 | [-0.000078, 0.000007] | [-0.000102, 0.000027] | 0.242 | 0.502 | 1.000 |
| p_pooled | p_mid | logloss | 22403 | -0.000097 | [-0.000257, 0.000077] | [-0.000343, 0.000158] | 0.474 | 0.677 | 1.000 |
| p_series | p_mid | brier | 22403 | 0.000754 | [0.000490, 0.001221] | [0.000329, 0.001173] | 0.002 | 0.013 | 0.855 |
| p_series | p_mid | logloss | 22403 | 0.002192 | [0.001304, 0.003529] | [0.000976, 0.003493] | 0.005 | 0.022 | 1.000 |
| p_eb | p_mid | brier | 22403 | -0.000037 | [-0.000078, 0.000007] | [-0.000104, 0.000034] | 0.263 | 0.514 | 1.000 |
| p_eb | p_mid | logloss | 22403 | -0.000091 | [-0.000261, 0.000096] | [-0.000348, 0.000192] | 0.506 | 0.718 | 1.000 |
| p_anchored | p_mid | brier | 22403 | -0.000049 | [-0.000108, 0.000009] | [-0.000136, 0.000037] | 0.249 | 0.502 | 1.000 |
| p_anchored | p_mid | logloss | 22403 | -0.000114 | [-0.000308, 0.000072] | [-0.000395, 0.000170] | 0.439 | 0.643 | 1.000 |
| p_plac_pooled | p_mid | brier | 22403 | 0.000079 | [-0.000017, 0.000179] | [-0.000042, 0.000204] | 0.209 | 0.466 | 1.000 |
| p_plac_pooled | p_mid | logloss | 22403 | 0.000261 | [-0.000029, 0.000561] | [-0.000162, 0.000705] | 0.243 | 0.502 | 1.000 |

**Placebo blend ALL metrics:** pooled placebo Brier/LL vs mid are in JSON; deltas vs mid for placebo are brier=0.000006 (p=0.897), logloss=0.000002 (p=0.990).

## 5. ROI grid (primary expanding WF OOS, real asks, exact taker fee)

Every blend cell is compared to the same rule applied to the price-matched placebo blend (`p_plac_pooled`). No cell can pass the EDGE gate because the test window has only 10 ET dates (<15).

| cell | n | dates | games | hit | avg ask | ROI post-fee | ROI pre-fee | CI date | CI game | p_used | q_BH | Holm | placebo n | placebo ROI | delta vs placebo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| p_series|edge_gt_0 | 632 | 10 | 162 | 0.535 | 0.547 | -5.18% | -2.26% | [-0.1092, 0.0197] | [-0.1253, 0.0169] | 0.930 | 1.000 | 1.000 | 38 | -17.58% | +12.39% |
| p_series|mid_gap_ge_005 | 632 | 10 | 162 | 0.535 | 0.547 | -5.18% | -2.26% | [-0.1092, 0.0197] | [-0.1253, 0.0169] | 0.930 | 1.000 | 1.000 | 38 | -17.58% | +12.39% |
| p_series|mid_gap_ge_010 | 632 | 10 | 162 | 0.535 | 0.547 | -5.18% | -2.26% | [-0.1092, 0.0197] | [-0.1253, 0.0169] | 0.930 | 1.000 | 1.000 | 38 | -17.58% | +12.39% |
| p_series|mid_gap_ge_020 | 548 | 10 | 146 | 0.529 | 0.535 | -4.19% | -1.03% | [-0.1126, 0.0429] | [-0.1220, 0.0316] | 0.861 | 1.000 | 1.000 | 34 | -19.50% | +15.31% |
| p_series|mid_gap_ge_030 | 332 | 10 | 105 | 0.524 | 0.529 | -4.35% | -0.85% | [-0.1551, 0.0653] | [-0.1458, 0.0581] | 0.792 | 0.963 | 1.000 | 27 | -17.72% | +13.38% |
| p_plac_pooled|edge_gt_0 | 38 | 3 | 24 | 0.395 | 0.457 | -17.58% | -13.54% | [-0.4082, -0.0788] | [-0.4966, 0.1209] | 1.000 | 1.000 | 1.000 | None | NA | NA |
| p_plac_pooled|mid_gap_ge_005 | 38 | 3 | 24 | 0.395 | 0.457 | -17.58% | -13.54% | [-0.4082, -0.0788] | [-0.4966, 0.1209] | 1.000 | 1.000 | 1.000 | None | NA | NA |
| p_plac_pooled|mid_gap_ge_010 | 38 | 3 | 24 | 0.395 | 0.457 | -17.58% | -13.54% | [-0.4082, -0.0788] | [-0.4966, 0.1209] | 1.000 | 1.000 | 1.000 | None | NA | NA |
| p_plac_pooled|mid_gap_ge_020 | 34 | 3 | 22 | 0.382 | 0.451 | -19.50% | -15.20% | [-0.4082, -0.1099] | [-0.5375, 0.1508] | 1.000 | 1.000 | 1.000 | None | NA | NA |
| p_plac_pooled|mid_gap_ge_030 | 27 | 3 | 17 | 0.370 | 0.426 | -17.72% | -13.12% | [-0.3127, -0.1090] | [-0.6126, 0.2988] | 1.000 | 1.000 | 1.000 | None | NA | NA |
| p_plac_eb|edge_gt_0 | 38 | 3 | 24 | 0.395 | 0.457 | -17.58% | -13.54% | [-0.4082, -0.0788] | [-0.4966, 0.1209] | 1.000 | 1.000 | 1.000 | None | NA | NA |
| p_plac_eb|mid_gap_ge_005 | 38 | 3 | 24 | 0.395 | 0.457 | -17.58% | -13.54% | [-0.4082, -0.0788] | [-0.4966, 0.1209] | 1.000 | 1.000 | 1.000 | None | NA | NA |
| p_plac_eb|mid_gap_ge_010 | 38 | 3 | 24 | 0.395 | 0.457 | -17.58% | -13.54% | [-0.4082, -0.0788] | [-0.4966, 0.1209] | 1.000 | 1.000 | 1.000 | None | NA | NA |
| p_plac_eb|mid_gap_ge_020 | 34 | 3 | 22 | 0.382 | 0.451 | -19.50% | -15.20% | [-0.4082, -0.1099] | [-0.5375, 0.1508] | 1.000 | 1.000 | 1.000 | None | NA | NA |
| p_plac_eb|mid_gap_ge_030 | 27 | 3 | 17 | 0.370 | 0.426 | -17.72% | -13.12% | [-0.3127, -0.1090] | [-0.6126, 0.2988] | 1.000 | 1.000 | 1.000 | None | NA | NA |
| p_model|mid_gap_ge_020 | 7539 | 10 | 307 | 0.439 | 0.442 | -4.13% | -0.72% | [-0.0626, -0.0227] | [-0.0691, -0.0108] | 1.000 | 1.000 | 1.000 | None | NA | NA |
| p_model|mid_gap_ge_030 | 6776 | 10 | 306 | 0.436 | 0.439 | -4.25% | -0.71% | [-0.0653, -0.0224] | [-0.0762, -0.0116] | 1.000 | 1.000 | 1.000 | None | NA | NA |

## 6. Feature discovery (6 new candidate variables, expanding WF OOS)

Each candidate is added to the pooled market-anchored blend on train folds (dates < d) and scored on the held-out ET date against the same-date base pooled blend, with a within-series/date game-block permuted feature placebo. Deltas are feature model minus base (negative = better). Global BH/Holm include these 24 cells.

| feature | spec | test n | coverage | dBrier | CI date (Brier) | CI game (Brier) | p_used Brier | q_BH | Holm | dLL | p_used LL | q_BH | Holm | placebo dBrier | train coef (p_game) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ask_drift | additive_calibration | 22403 | 1.000 | -0.000013 | [-0.000066, 0.000023] | [-0.000046, 0.000020] | 0.591 | 0.788 | 1.000 | -0.000048 | 0.544 | 0.751 | 1.000 | 0.000001 | 0.0285 (0.162) |
| ask_drift | model_weight_mod | 22403 | 1.000 | 0.000042 | [0.000005, 0.000067] | [-0.000019, 0.000104] | 0.174 | 0.434 | 1.000 | 0.000097 | 0.296 | 0.526 | 1.000 | -0.000018 | -0.0253 (0.130) |
| model_age_min | additive_calibration | 22403 | 1.000 | 0.000000 | [-0.000000, 0.000000] | [-0.000000, 0.000000] | 0.190 | 0.454 | 1.000 | 0.000000 | 0.747 | 0.929 | 1.000 | 0.000000 | -0.0004 (0.425) |
| model_age_min | model_weight_mod | 22403 | 1.000 | -0.000013 | [-0.000070, 0.000050] | [-0.000130, 0.000092] | 0.815 | 0.980 | 1.000 | -0.000152 | 0.423 | 0.622 | 1.000 | -0.000022 | -0.0038 (0.852) |
| spread_cents | additive_calibration | 22403 | 1.000 | 0.000000 | [-0.000000, 0.000000] | [0.000000, 0.000000] | 0.109 | 0.319 | 1.000 | 0.000000 | 0.630 | 0.825 | 1.000 | 0.000006 | 0.0009 (0.459) |
| spread_cents | model_weight_mod | 22403 | 1.000 | -0.000016 | [-0.000122, 0.000068] | [-0.000101, 0.000070] | 0.748 | 0.929 | 1.000 | -0.000056 | 0.733 | 0.920 | 1.000 | 0.000027 | 0.0150 (0.378) |
| volume_log | additive_calibration | 22403 | 1.000 | 0.000000 | [-0.000000, 0.000000] | [-0.000000, 0.000000] | 0.293 | 0.526 | 1.000 | 0.000000 | 0.469 | 0.672 | 1.000 | -0.000001 | 0.0002 (0.855) |
| volume_log | model_weight_mod | 22403 | 1.000 | 0.000008 | [-0.000001, 0.000016] | [-0.000001, 0.000016] | 0.128 | 0.354 | 1.000 | 0.000029 | 0.050 | 0.165 | 1.000 | 0.000008 | 0.0033 (0.851) |
| rest_days | additive_calibration | 22403 | 0.732 | 0.000000 | [0.000000, 0.000000] | [-0.000000, 0.000000] | 0.328 | 0.533 | 1.000 | -0.000000 | 0.090 | 0.272 | 1.000 | 0.000005 | -0.0003 (0.846) |
| rest_days | model_weight_mod | 22403 | 0.732 | 0.000006 | [-0.000005, 0.000018] | [-0.000013, 0.000024] | 0.538 | 0.746 | 1.000 | 0.000033 | 0.341 | 0.541 | 1.000 | 0.000123 | 0.0118 (0.652) |
| usage_trend | additive_calibration | 22403 | 0.695 | 0.000000 | [0.000000, 0.000000] | [0.000000, 0.000000] | 0.002 | 0.012 | 0.581 | -0.000000 | 0.818 | 0.981 | 1.000 | -0.000004 | 0.0022 (0.250) |
| usage_trend | model_weight_mod | 22403 | 0.695 | -0.000160 | [-0.000258, -0.000065] | [-0.000296, -0.000027] | 0.027 | 0.092 | 1.000 | -0.000619 | 0.010 | 0.043 | 1.000 | 0.000017 | 0.0222 (0.456) |

## 7. Secondary validation panels

- **shadow_sim_xres042_proxy:** analysis n=9143; audit={"rows": 9989, "dates": 10, "date_min": "2026-12-08", "date_max": "2026-12-21", "series": {"KXNCAAMBTOTAL": 1758, "KXNCAAMBSPREAD": 1743, "KXNBAREB": 1693, "KXNBAPTS": 1480, "KXNBA3PT": 1383, "KXNBAAST": 980, "KXNHLPTS": 564, "KXNCAAMBGAME": 388}, "model_p_nonnull": 9362, "dup_ticker_side": 0}; train/test n=4359/4784, test dates ['2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21'], game overlap=0; ALL Brier/LL: mid=0.149296/0.46437, model=0.161764/0.50228, pooled=0.149261/0.46420, series=0.150630/0.46873, EB=0.149265/0.46421, anchored=0.149371/0.46468. Deltas vs mid (p_used): p_pooled_vs_p_mid_brier=-0.000035(0.956), p_pooled_vs_p_mid_logloss=-0.000167(0.918), p_series_vs_p_mid_brier=0.001334(0.468), p_series_vs_p_mid_logloss=0.004366(0.364), p_eb_vs_p_mid_brier=-0.000031(0.960), p_eb_vs_p_mid_logloss=-0.000158(0.922), p_anchored_vs_p_mid_brier=0.000075(0.404), p_anchored_vs_p_mid_logloss=0.000313(0.209), p_plac_pooled_vs_p_mid_brier=-0.000118(0.597), p_plac_pooled_vs_p_mid_logloss=-0.000339(0.563)
- **kalshi_combo_legs:** analysis n=1847; audit={"rows": 17881, "outcome_counts": {"hit": 14233, "miss": 2924, "unfinalized": 605, "void": 119}, "model_p_nonnull": 9097, "side_ask_nonnull": 14498}; train/test n=1229/618, test dates ['2026-12-16', '2026-12-23', '2026-12-25'], game overlap=0; ALL Brier/LL: mid=0.097457/0.34192, model=0.092244/0.33019, pooled=0.097097/0.34074, series=0.100049/0.35415, EB=0.097136/0.34085, anchored=0.097702/0.34277. ET event-date agreement vs F3=1.0000, matched F3 mid rows=4480. Deltas vs mid (p_used): p_pooled_vs_p_mid_brier=-0.000359(0.321), p_pooled_vs_p_mid_logloss=-0.001176(0.338), p_series_vs_p_mid_brier=0.002592(0.178), p_series_vs_p_mid_logloss=0.012233(0.115), p_eb_vs_p_mid_brier=-0.000321(0.340), p_eb_vs_p_mid_logloss=-0.001069(0.403), p_anchored_vs_p_mid_brier=0.000245(0.525), p_anchored_vs_p_mid_logloss=0.000857(0.645), p_plac_pooled_vs_p_mid_brier=0.001026(0.474), p_plac_pooled_vs_p_mid_logloss=0.004122(0.464)

## 8. Multiple testing, gate checklist and artifacts

- **Multiple-testing ledger (global BH/Holm):** 427 cells across families {'wf_delta': 180, 'fixed_delta': 180, 'roi_cells': 32, 'feature_discovery': 24, 'train_b_s': 9, 'train_b_heterogeneity': 2}; p<=0.05: 128; BH q<=0.05: 105; Holm<=0.05: 20. Almost all BH/Holm-significant cells are blend vs raw model_p (including the placebo blend); no cell is a significant improvement over Kalshi mid. Full cell list is in the JSON `multiple_testing.cells`; all cells are appended idempotently to `research/freebuff_runs/experiment_log.jsonl` via `frozen_evaluator.append_log`.
- **BH-significant cells:** pooled_vs_series_LRT (train_b_heterogeneity, est=40.064775, p=0.0073, q=0.0332); wf|ALL|p_pooled|vs_p_model|brier (wf_delta, est=-0.005964, p=0.0003, q=0.0046); wf|ALL|p_pooled|vs_p_model|logloss (wf_delta, est=-0.019730, p=0.0003, q=0.0046); wf|ALL|p_series|vs_p_model|brier (wf_delta, est=-0.005639, p=0.0004, q=0.0046); wf|ALL|p_series|vs_p_model|logloss (wf_delta, est=-0.018813, p=0.0004, q=0.0046); wf|ALL|p_eb|vs_p_model|brier (wf_delta, est=-0.005964, p=0.0003, q=0.0046); wf|ALL|p_eb|vs_p_model|logloss (wf_delta, est=-0.019729, p=0.0003, q=0.0046); wf|ALL|p_anchored|vs_p_model|brier (wf_delta, est=-0.005974, p=0.0003, q=0.0046); wf|ALL|p_anchored|vs_p_model|logloss (wf_delta, est=-0.019768, p=0.0003, q=0.0046); wf|ALL|p_plac_pooled|vs_p_model|brier (wf_delta, est=-0.005904, p=0.0004, q=0.0046); wf|ALL|p_plac_pooled|vs_p_model|logloss (wf_delta, est=-0.019626, p=0.0004, q=0.0046); wf|KXNBA3PT|p_pooled|vs_p_model|brier (wf_delta, est=-0.004893, p=0.0001, q=0.0015).
- **Holm-significant cells:** wf|KXNBA3PT|p_pooled|vs_p_model|brier (est=-0.004893, p=0.0001, holm=0.0249); wf|KXNBA3PT|p_pooled|vs_p_model|logloss (est=-0.015138, p=0.0001, holm=0.0222); wf|KXNBA3PT|p_series|vs_p_model|brier (est=-0.004601, p=0.0000, holm=0.0144); wf|KXNBA3PT|p_series|vs_p_model|logloss (est=-0.014246, p=0.0000, holm=0.0104); wf|KXNBA3PT|p_eb|vs_p_model|brier (est=-0.004892, p=0.0001, holm=0.0249); wf|KXNBA3PT|p_eb|vs_p_model|logloss (est=-0.015133, p=0.0001, holm=0.0222); wf|KXNBA3PT|p_anchored|vs_p_model|brier (est=-0.004877, p=0.0001, holm=0.0239); wf|KXNBA3PT|p_anchored|vs_p_model|logloss (est=-0.015057, p=0.0000, holm=0.0211); wf|KXNBA3PT|p_plac_pooled|vs_p_model|brier (est=-0.004930, p=0.0001, holm=0.0275); wf|KXNBA3PT|p_plac_pooled|vs_p_model|logloss (est=-0.015247, p=0.0001, holm=0.0243); fixed|KXNBA3PT|p_pooled|vs_p_model|brier (est=-0.004912, p=0.0001, holm=0.0277); fixed|KXNBA3PT|p_pooled|vs_p_model|logloss (est=-0.015161, p=0.0001, holm=0.0245).
- **EDGE gate checklist:** n>=50 bets=True; test ET dates>=15=False (test dates=10); positive ROI with both CI lower>0=False; BH q<=0.05 any=True; Holm<=0.05 any=True; beats Kalshi mid on Brier AND log-loss with clustered CI/BH/Holm any model=False; beats B1_market_close: B1 book-close unavailable for props; Kalshi latest-pregame mid close proxy tested (blend does not beat it significantly).
- **Per-model calibration gate evidence (WF vs mid):** {"p_pooled": {"brier": {"ok": false, "mean_delta": -5.31587473573422e-05, "ci_date": [-9.018869596654451e-05, 6.74479809161713e-07], "ci_game": [-0.00014839651154831154, 4.619070616603555e-05], "q_bh": 0.5263580449493831, "p_holm": 1.0, "p_used": 0.2724241871986269}, "logloss": {"ok": false, "mean_delta": -0.00010145167709599333, "ci_date": [-0.00026876838468458563, 0.00012107802813499635], "ci_game": [-0.00046176930930695516, 0.0002526764804826026], "q_bh": 0.7841016789422827, "p_holm": 1.0, "p_used": 0.5785454376963434}}, "p_series": {"brier": {"ok": false, "mean_delta": 0.00027204369633749214, "ci_date": [1.9282349670601077e-05, 0.0006073625877405768], "ci_game": [-8.206842256466827e-06, 0.0005493501887737683], "q_bh": 0.3185183892080787, "p_holm": 1.0, "p_used": 0.10847044986321229}, "logloss": {"ok": false, "mean_delta": 0.0008155242034741556, "ci_date": [0.00014390802715128878, 0.0018370833231227135], "ci_game": [-5.909482983950901e-05, 0.0016899747608082971], "q_bh": 0.2514900335483914, "p_holm": 1.0, "p_used": 0.08127780943718504}}, "p_eb": {"brier": {"ok": false, "mean_delta": -5.3192532406707935e-05, "ci_date": [-9.195718162696473e-05, -1.9761967313021616e-06], "ci_game": [-0.0001455321482625025, 4.4023344889085785e-05], "q_bh": 0.5263580449493831, "p_holm": 1.0, "p_used": 0.27186044416453803}, "logloss": {"ok": false, "mean_delta": -0.00010071683229260763, "ci_date": [-0.0002631840280217373, 0.00012853387955881192], "ci_game": [-0.00043778322906420507, 0.0002570421147266677], "q_bh": 0.7841016789422827, "p_holm": 1.0, "p_used": 0.5802719684912443}}, "p_anchored": {"brier": {"ok": false, "mean_delta": -6.306405635187296e-05, "ci_date": [-0.00013037681448168666, 9.710812734969939e-07], "ci_game": [-0.0001693610305020067, 3.946900291657542e-05], "q_bh": 0.5023034580349138, "p_holm": 1.0, "p_used": 0.24298504116326688}, "logloss": {"ok": false, "mean_delta": -0.0001395638080672059, "ci_date": [-0.0003677030497771036, 6.249267634368819e-05], "ci_game": [-0.0005083240670595842, 0.0002492057263348196], "q_bh": 0.6643685081549366, "p_holm": 1.0, "p_used": 0.4589899529407642}}}
- **Artifacts:** `research/freebuff_runs/fbq845_ml_market_anchored_logit_blend_dec2026.py` (this analysis; also builds the F3 panel if the work cache is absent), `.json`, `.md`. No `_preds.csv` is kept because verdict is NO EDGE (kept only for EDGE or DEPLOYABLE FIX). `fbq845_work/` intermediate panel parquet is removed after the run; no shared input parquet or other study file was modified/deleted; no git-tracked report overwritten.

## 9. Five-line summary
1. Verdict NO EDGE (EDGE=False, DEPLOYABLE_FIX=False); confidence: high that the hierarchical blend does not beat Kalshi mid in this Dec-2026 window; low for any ROI proof because the test window has 10 ET dates (<15 gate).
2. Primary F3 expanding-WF OOS n=22403 side-legs, 10 ET dates, 8 series; pooled train b=0.0028 (p=0.974); b_s CI excludes 0 only for none (train).
3. OOS vs Kalshi mid ALL: pooled dBrier=-0.000053, EB dBrier=-0.000053; per-series blend is worse than mid in 7/8 series on WF Brier (8/8 fixed split); EB shrinks b_s to the pool (CV grid max) and gives no significant calibration win.
4. ROI: 17 non-empty cells; none passes n>=50 over >=15 dates/both CI>0/BH/Holm; test window has only 10 ET dates so EDGE is unreachable; feature discovery 6 candidates, 0 Holm-significant OOS gains (2/24 cells BH q<=0.05 only: usage_trend model_weight_mod logloss q=0.042, additive Brier ~0 q=0.011).
5. Guardrails: translated_main_fair=0, real Kalshi asks, exact taker fee, spread<=0.05, ET dates, no SQLite/maker claim, BH+Holm global ledger, no bets/APIs/secrets/live changes, no git commit/push; artifacts ready and work parquet deleted.
