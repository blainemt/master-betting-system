# FBQ-912: Learned per-ask-band blend weight w(band) of model logit vs market logit (shrink to market)

Research run: 2026-12-28. Research only. Read-only derived files. No SQLite database was opened or changed. No recorder, live model, port, trading API, running process, secrets or git push was touched. All new files are inside `/workspace/master-betting/research/freebuff_runs/`. Heavy CatBoost training and walk-forward sweeps ran in Agent37 Tier 2 cloud sandboxes; local Python built compact panels, ran the global BH/Holm rollup and formatted this report.

## 1. Verdict and strongest counterargument

- **Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`); confidence: high that band-wise shrinkage to pure market does not beat mid/close on Brier/log-loss; low for any F3 ROI claim because the fixed test window has 14 ET dates (<15 required).

- **F3 status: INCONCLUSIVE** — Dec-2026 fixed test window 2026-12-11..2026-12-27 has 14 ET dates vs 15 required; full multi-date quote_time_log+results coverage is 58,711 legs / 22 ET dates (audit {'tickers': 33736, 'rows_quote': 1429137, 'legs_latest': 58711, 'et_dates': 22, 'test_et_dates': 14}).

- **Strongest counterargument first:** Optimal w(band) is ~0 nearly everywhere (pure market): the market mid already dominates the served model in F3 and CatBoost in historical folds on Brier/log-loss, so the ridge-selected F3 weights collapse to exactly 0 (lam=1e6) and the blend equals Kalshi mid. The only positive calibration signal is a tiny BH-only cell in one historical fold (NBA player_threes 2025, ask band 0.45-0.60, w=+0.136, dBrier -0.00058, n=2,613), which fails Holm (p_holm=1.0), is economically negligible, is non-significant in the 2024 fold (p=0.118), and does not appear in F3; the fixed F3 test window also has only 14 ET dates (<15 required), so EDGE is unreachable by construction.

- **Gate check:** blend-beats-mid significant calibration cells (F3) = 0; historical band/blend-beats-market significant cells = 0; ROI cells tested (only where calibration won) = 2; gate-passing ROI cells = 0; global beneficial BH = 46, beneficial Holm = 28.

## 2. Objective / hypothesis

- Parent diagnosis (FBQ-884/889, XRES-028): the model is overconfident in low/mid ask bands and does not beat the market mid globally; a band-wise blend weight might help where the model has band-specific skill.

- Hypothesis: a band-wise logit blend `logit(p)=logit(market)+w(band)*(logit(model)-logit(market))`, with w(band) fit on train seasons/dates and ridge-shrunk toward 0 (pure market), beats both mid and model on Brier/log-loss in at least one band OOS.

- Counterargument tested first: optimal w ~ 0 everywhere (pure market); XRES-028 segment blends may already cover this; we extend only to ask-band x sport x stat cells not covered and apply ridge toward 0.

## 3. Data, fixed splits and guardrails

- **Historical panels (rebuilt from parent verified inputs; read-only):** NBA assists/threes 44,817 contract rows (seasons 2023-24..2025-26); NHL points 7,572 rows (2023-24..2026-27 partial). Real-vig consensus `market_p`/`market price` (books>=2, overround>1.02); `translated_main_fair` used=0; no Nov 28-29 rows fit.

- **Historical walk-forward:** expanding seasons (train < test); test folds NBA 2024-25, 2025-26; NHL 2024-25, 2025-26, 2026-27 partial. Model = CatBoost log-loss (FBQ-846/889 features; depth 4, 350 iters, lr 0.05); OOF game-grouped 4-fold train predictions used to fit band weights honestly; no test information in weights.

- **F3 Dec-2026 real Kalshi panel:** built from the full multi-date `quote_time_log` (latest pregame snapshot per ticker-side) joined to `results.jsonl`: 58,711 target legs / 22 ET dates; fixed split train 2026-12-03..2026-12-10 (21,578 rows) and test 2026-12-11..2026-12-27 (37,133 rows, 14 ET dates), zero game overlap; spread<=0.05, ask in [0.05,0.97]. ET dates from `game_start_utc` in America/New_York; box date-vs-ET verification {'NBA': {'box_games': 256, 'matched': 256, 'date_eq_et_frac': 1.0}, 'NHL': {'box_games': 492, 'matched': 492, 'date_eq_et_frac': 1.0}}. B1 close from `sharp_event_odds` exact-line close (partial: 1038 test rows).

- **Guardrails:** real Kalshi asks (F3) or real-vig consensus (historical) only; exact taker fee `ceil(7*p*(1-p)*100)/100`; spread<=0.05; DNP/void excluded; no maker-ROI claim; no naive independent product; no nth-root smear; game- and ET-date-clustered 95% CIs; BH and Holm across every tested cell; no SQLite opened/written.

## 4. Methods

- **Blend form:** `p = sigmoid(logit(m) + w * (logit(model) - logit(m)))`; w=0 is pure market, w=1 pure model. Bands are 7 ask/price bands (0.00-0.15 ... 0.90-1.00). Ridge penalty `lam*w^2` toward 0, `lam` chosen by 4-fold game-grouped CV on train from grid [0,1e-4,...,1e6]; bands with n_train<30 fixed at w=0. Variants: band-only, band x sport x stat cells (fallback to band if n_train<100), pooled w, and pure model baseline.

- **Comparisons:** paired Brier/log-loss deltas (candidate - baseline; negative = candidate better) with game- and ET-date-clustered bootstrap 95% CIs and two-sided cluster-t p; p_value = max(p_game,p_date). Global BH and Holm over every tested cell. ROI computed only for bands where the blend beat mid on both Brier and log-loss point estimates (task rule: ROI only if calibration wins), with price-matched placebo.

- **Feature discovery (new candidates, strictly prior):** NBA `cand_stat_trend3_10` (prior 3- vs 10-game actual stat mean), `cand_stat_vol8` (prior 8-game actual stat std), `cand_team_totvol5` (team prior 5-game total-points std); NHL `cand_pts_trend3_10`, `cand_pts_vol8`, `cand_team_totvol5`; F3 `box_stat_trend3_10`, `box_stat_vol8` (box-score prior 3- vs 10-game stat trend and prior 8-game stat std), `box_team_totvol5` (team prior 5-game total-points std from local games tables). Historical: added alone to CatBoost and WF-tested by season; F3: expanding-date WF logistic calibration (intercept + logit(mid) + logit(model) +/- z-scored candidate).

## 5. Dec-2026 F3 real Kalshi results (primary)

Train rows 21,578; test rows 37,133; test ET dates 14 (<15 required -> F3 INCONCLUSIVE for EDGE); game overlap 0.

### 5.1 Fitted band weights (fixed split, ridge toward 0)

| band | n_train | w_band | w_pooled | lam |
| --- | --- | --- | --- | --- |
| 0.00-0.15 | 4294 | 0.0000 | 0.0000 | 1000000.0000 |
| 0.15-0.30 | 4243 | 0.0000 | 0.0000 | 1000000.0000 |
| 0.30-0.45 | 1476 | -0.0000 | 0.0000 | 1000000.0000 |
| 0.45-0.60 | 389 | -0.0000 | 0.0000 | 1000000.0000 |
| 0.60-0.75 | 1965 | -0.0000 | 0.0000 | 1000000.0000 |
| 0.75-0.90 | 4478 | 0.0000 | 0.0000 | 1000000.0000 |
| 0.90-1.00 | 3250 | 0.0000 | 0.0000 | 1000000.0000 |

### 5.2 Blend vs Kalshi mid and B1 close (Brier/log-loss, fixed test)

| family | model | baseline | metric | estimate | ci_game_lo | ci_date_lo | p_value | q_bh_global | p_holm_global | n | dates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| f3_blend_vs_mid | blend_band | kalshi_mid | brier | 0.00000 | -0.00000 | -0.00000 | 0.65522 | 0.93019 | 1.00000 | 33682 | 14 |
| f3_blend_vs_mid | blend_band | kalshi_mid | logloss | 0.00000 | -0.00000 | -0.00000 | 0.79709 | 0.94874 | 1.00000 | 33682 | 14 |
| f3_blend_vs_b1 | blend_band | b1_close | brier | 0.00000 | -0.00159 | -0.00142 | 0.99573 | 0.99779 | 1.00000 | 1005 | 8 |
| f3_blend_vs_b1 | blend_band | b1_close | logloss | -0.00025 | -0.00404 | -0.00337 | 0.90038 | 0.95695 | 1.00000 | 1005 | 8 |
| f3_blend_vs_mid | blend_cell | kalshi_mid | brier | 0.00000 | -0.00000 | -0.00000 | 0.47175 | 0.85537 | 1.00000 | 33682 | 14 |
| f3_blend_vs_mid | blend_cell | kalshi_mid | logloss | 0.00000 | -0.00000 | -0.00000 | 0.47852 | 0.85537 | 1.00000 | 33682 | 14 |
| f3_blend_vs_b1 | blend_cell | b1_close | brier | 0.00000 | -0.00159 | -0.00142 | 0.99573 | 0.99779 | 1.00000 | 1005 | 8 |
| f3_blend_vs_b1 | blend_cell | b1_close | logloss | -0.00025 | -0.00404 | -0.00337 | 0.90038 | 0.95695 | 1.00000 | 1005 | 8 |
| f3_blend_vs_mid | blend_pool | kalshi_mid | brier | -0.00000 | -0.00000 | -0.00000 | 0.67815 | 0.93019 | 1.00000 | 33682 | 14 |
| f3_blend_vs_mid | blend_pool | kalshi_mid | logloss | -0.00000 | -0.00000 | -0.00000 | 0.69376 | 0.93019 | 1.00000 | 33682 | 14 |
| f3_blend_vs_b1 | blend_pool | b1_close | brier | 0.00000 | -0.00159 | -0.00142 | 0.99573 | 0.99779 | 1.00000 | 1005 | 8 |
| f3_blend_vs_b1 | blend_pool | b1_close | logloss | -0.00025 | -0.00404 | -0.00337 | 0.90038 | 0.95695 | 1.00000 | 1005 | 8 |
| f3_blend_vs_mid | model | kalshi_mid | brier | 0.00625 | 0.00442 | 0.00461 | 0.00000 | 0.00000 | 0.00000 | 33682 | 14 |
| f3_blend_vs_mid | model | kalshi_mid | logloss | 0.02110 | 0.01490 | 0.01533 | 0.00000 | 0.00000 | 0.00000 | 33682 | 14 |
| f3_blend_vs_b1 | model | b1_close | brier | 0.00908 | -0.00091 | 0.00196 | 0.07304 | 0.29181 | 1.00000 | 1005 | 8 |
| f3_blend_vs_b1 | model | b1_close | logloss | 0.02235 | -0.00168 | 0.00494 | 0.06725 | 0.28098 | 1.00000 | 1005 | 8 |

### 5.3 Per-ask-band blend vs mid (fixed test)

| band | metric | estimate | ci_game_lo | ci_date_lo | p_value | q_bh_global | p_holm_global | n | dates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0.00-0.15 | brier | -0.00000 | -0.00000 | -0.00000 | 0.59366 | 0.93019 | 1.00000 | 6919 | 14 |
| 0.00-0.15 | logloss | -0.00000 | -0.00000 | -0.00000 | 0.57580 | 0.92872 | 1.00000 | 6919 | 14 |
| 0.15-0.30 | brier | 0.00000 | -0.00000 | -0.00000 | 0.83956 | 0.94874 | 1.00000 | 7367 | 14 |
| 0.15-0.30 | logloss | 0.00000 | -0.00000 | -0.00000 | 0.88441 | 0.95695 | 1.00000 | 7367 | 14 |
| 0.30-0.45 | brier | 0.00000 | -0.00000 | -0.00000 | 0.76639 | 0.94633 | 1.00000 | 2375 | 14 |
| 0.30-0.45 | logloss | 0.00000 | -0.00000 | -0.00000 | 0.77441 | 0.94702 | 1.00000 | 2375 | 14 |
| 0.45-0.60 | brier | 0.00000 | -0.00000 | -0.00000 | 0.61547 | 0.93019 | 1.00000 | 838 | 14 |
| 0.45-0.60 | logloss | 0.00000 | -0.00000 | -0.00000 | 0.61900 | 0.93019 | 1.00000 | 838 | 14 |
| 0.60-0.75 | brier | 0.00000 | -0.00000 | -0.00000 | 0.73631 | 0.94056 | 1.00000 | 3078 | 14 |
| 0.60-0.75 | logloss | 0.00000 | -0.00000 | -0.00000 | 0.77907 | 0.94732 | 1.00000 | 3078 | 14 |
| 0.75-0.90 | brier | -0.00000 | -0.00000 | -0.00000 | 0.81853 | 0.94874 | 1.00000 | 7800 | 14 |
| 0.75-0.90 | logloss | -0.00000 | -0.00000 | -0.00000 | 0.76577 | 0.94633 | 1.00000 | 7800 | 14 |
| 0.90-1.00 | brier | -0.00000 | -0.00000 | -0.00000 | 0.95479 | 0.98336 | 1.00000 | 5305 | 14 |
| 0.90-1.00 | logloss | -0.00000 | -0.00000 | -0.00000 | 0.99236 | 0.99779 | 1.00000 | 5305 | 14 |

### 5.4 Band x sport x stat cell results (XRES-028 extension, cells with n>=50)

| cell | metric | estimate | ci_game_lo | ci_date_lo | p_value | q_bh_global | p_holm_global | n | dates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NBA|player_assists|0.00-0.15 | brier | -0.00000 | -0.00000 | -0.00000 | 0.71139 | 0.93019 | 1.00000 | 942 | 12 |
| NBA|player_assists|0.00-0.15 | logloss | -0.00000 | -0.00000 | -0.00000 | 0.95600 | 0.98336 | 1.00000 | 942 | 12 |
| NBA|player_assists|0.90-1.00 | brier | -0.00000 | -0.00000 | -0.00000 | 0.76860 | 0.94633 | 1.00000 | 690 | 12 |
| NBA|player_assists|0.90-1.00 | logloss | -0.00000 | -0.00000 | -0.00000 | 0.96983 | 0.99432 | 1.00000 | 690 | 12 |
| NBA|player_assists|0.15-0.30 | brier | 0.00000 | -0.00000 | -0.00000 | 0.20067 | 0.58938 | 1.00000 | 929 | 12 |
| NBA|player_assists|0.15-0.30 | logloss | 0.00000 | -0.00000 | -0.00000 | 0.30955 | 0.71409 | 1.00000 | 929 | 12 |
| NBA|player_assists|0.75-0.90 | brier | 0.00000 | -0.00000 | -0.00000 | 0.49107 | 0.86310 | 1.00000 | 1041 | 12 |
| NBA|player_assists|0.75-0.90 | logloss | 0.00000 | -0.00000 | -0.00000 | 0.65224 | 0.93019 | 1.00000 | 1041 | 12 |
| NBA|player_assists|0.60-0.75 | brier | 0.00000 | -0.00000 | -0.00000 | 0.18521 | 0.58880 | 1.00000 | 331 | 12 |
| NBA|player_assists|0.60-0.75 | logloss | 0.00000 | -0.00000 | -0.00000 | 0.18110 | 0.58355 | 1.00000 | 331 | 12 |
| NBA|player_assists|0.30-0.45 | brier | 0.00000 | -0.00000 | -0.00000 | 0.30057 | 0.71409 | 1.00000 | 255 | 12 |
| NBA|player_assists|0.30-0.45 | logloss | 0.00000 | -0.00000 | -0.00000 | 0.29779 | 0.71409 | 1.00000 | 255 | 12 |
| NBA|player_points|0.75-0.90 | brier | -0.00000 | -0.00000 | -0.00000 | 0.65122 | 0.93019 | 1.00000 | 1564 | 12 |
| NBA|player_points|0.75-0.90 | logloss | -0.00000 | -0.00000 | -0.00000 | 0.62453 | 0.93019 | 1.00000 | 1564 | 12 |
| NBA|player_points|0.00-0.15 | brier | -0.00000 | -0.00000 | -0.00000 | 0.89203 | 0.95695 | 1.00000 | 1064 | 12 |
| NBA|player_points|0.00-0.15 | logloss | 0.00000 | -0.00000 | -0.00000 | 0.95672 | 0.98336 | 1.00000 | 1064 | 12 |
| NBA|player_points|0.90-1.00 | brier | 0.00000 | -0.00000 | -0.00000 | 0.68498 | 0.93019 | 1.00000 | 787 | 12 |
| NBA|player_points|0.90-1.00 | logloss | 0.00000 | -0.00000 | -0.00000 | 0.82966 | 0.94874 | 1.00000 | 787 | 12 |
| NBA|player_points|0.15-0.30 | brier | -0.00000 | -0.00000 | -0.00000 | 0.58787 | 0.93019 | 1.00000 | 1512 | 12 |
| NBA|player_points|0.15-0.30 | logloss | -0.00000 | -0.00000 | -0.00000 | 0.59769 | 0.93019 | 1.00000 | 1512 | 12 |
| NBA|player_points|0.30-0.45 | brier | 0.00000 | -0.00000 | -0.00000 | 0.37820 | 0.78744 | 1.00000 | 407 | 12 |
| NBA|player_points|0.30-0.45 | logloss | 0.00000 | -0.00000 | -0.00000 | 0.39126 | 0.80636 | 1.00000 | 407 | 12 |
| NBA|player_points|0.60-0.75 | brier | 0.00000 | -0.00000 | -0.00000 | 0.70765 | 0.93019 | 1.00000 | 575 | 12 |
| NBA|player_points|0.60-0.75 | logloss | 0.00000 | -0.00000 | -0.00000 | 0.78168 | 0.94732 | 1.00000 | 575 | 12 |
| NBA|player_points|0.45-0.60 | brier | 0.00000 | -0.00000 | -0.00000 | 0.88338 | 0.95695 | 1.00000 | 99 | 11 |
| NBA|player_points|0.45-0.60 | logloss | 0.00000 | -0.00000 | -0.00000 | 0.88558 | 0.95695 | 1.00000 | 99 | 11 |
| NBA|player_rebounds|0.15-0.30 | brier | -0.00000 | -0.00000 | -0.00000 | 0.62239 | 0.93019 | 1.00000 | 1466 | 12 |
| NBA|player_rebounds|0.15-0.30 | logloss | -0.00000 | -0.00000 | -0.00000 | 0.54635 | 0.89804 | 1.00000 | 1466 | 12 |
| NBA|player_rebounds|0.75-0.90 | brier | -0.00000 | -0.00000 | -0.00000 | 0.58870 | 0.93019 | 1.00000 | 1487 | 12 |
| NBA|player_rebounds|0.75-0.90 | logloss | -0.00000 | -0.00000 | -0.00000 | 0.51285 | 0.87897 | 1.00000 | 1487 | 12 |
| NBA|player_rebounds|0.90-1.00 | brier | 0.00000 | -0.00000 | -0.00000 | 0.85701 | 0.94874 | 1.00000 | 948 | 12 |
| NBA|player_rebounds|0.90-1.00 | logloss | 0.00000 | -0.00000 | -0.00000 | 0.84914 | 0.94874 | 1.00000 | 948 | 12 |
| NBA|player_rebounds|0.00-0.15 | brier | 0.00000 | -0.00000 | -0.00000 | 0.79185 | 0.94835 | 1.00000 | 1225 | 12 |
| NBA|player_rebounds|0.00-0.15 | logloss | 0.00000 | -0.00000 | -0.00000 | 0.74023 | 0.94056 | 1.00000 | 1225 | 12 |
| NBA|player_rebounds|0.60-0.75 | brier | 0.00000 | -0.00000 | 0.00000 | 0.17234 | 0.55975 | 1.00000 | 558 | 12 |
| NBA|player_rebounds|0.60-0.75 | logloss | 0.00000 | -0.00000 | 0.00000 | 0.19231 | 0.58938 | 1.00000 | 558 | 12 |
| NBA|player_rebounds|0.30-0.45 | brier | 0.00000 | -0.00000 | -0.00000 | 0.20157 | 0.58938 | 1.00000 | 404 | 12 |
| NBA|player_rebounds|0.30-0.45 | logloss | 0.00000 | -0.00000 | -0.00000 | 0.20299 | 0.58938 | 1.00000 | 404 | 12 |
| NBA|player_rebounds|0.45-0.60 | brier | -0.00000 | -0.00000 | -0.00000 | 0.63617 | 0.93019 | 1.00000 | 76 | 11 |
| NBA|player_rebounds|0.45-0.60 | logloss | -0.00000 | -0.00000 | -0.00000 | 0.63229 | 0.93019 | 1.00000 | 76 | 11 |
| NBA|player_threes|0.60-0.75 | brier | -0.00000 | -0.00000 | -0.00000 | 0.51936 | 0.88597 | 1.00000 | 516 | 12 |
| NBA|player_threes|0.60-0.75 | logloss | -0.00000 | -0.00000 | -0.00000 | 0.48139 | 0.85537 | 1.00000 | 516 | 12 |
| NBA|player_threes|0.15-0.30 | brier | -0.00000 | -0.00000 | -0.00000 | 0.32020 | 0.72626 | 1.00000 | 1401 | 12 |
| NBA|player_threes|0.15-0.30 | logloss | -0.00000 | -0.00000 | -0.00000 | 0.26652 | 0.69092 | 1.00000 | 1401 | 12 |
| NBA|player_threes|0.90-1.00 | brier | 0.00000 | -0.00000 | -0.00000 | 0.70794 | 0.93019 | 1.00000 | 809 | 12 |
| NBA|player_threes|0.90-1.00 | logloss | 0.00000 | -0.00000 | -0.00000 | 0.61331 | 0.93019 | 1.00000 | 809 | 12 |
| NBA|player_threes|0.00-0.15 | brier | -0.00000 | -0.00000 | -0.00000 | 0.84149 | 0.94874 | 1.00000 | 1102 | 12 |
| NBA|player_threes|0.00-0.15 | logloss | -0.00000 | -0.00000 | -0.00000 | 0.95000 | 0.98336 | 1.00000 | 1102 | 12 |
| NBA|player_threes|0.75-0.90 | brier | -0.00000 | -0.00000 | -0.00000 | 0.64186 | 0.93019 | 1.00000 | 1470 | 12 |
| NBA|player_threes|0.75-0.90 | logloss | -0.00000 | -0.00000 | -0.00000 | 0.62115 | 0.93019 | 1.00000 | 1470 | 12 |
| NBA|player_threes|0.30-0.45 | brier | -0.00000 | -0.00000 | -0.00000 | 0.87367 | 0.95695 | 1.00000 | 357 | 12 |
| NBA|player_threes|0.30-0.45 | logloss | -0.00000 | -0.00000 | -0.00000 | 0.92702 | 0.96997 | 1.00000 | 357 | 12 |
| NCAAB|ncaab_game|0.60-0.75 | brier | -0.00000 | -0.00000 | -0.00000 | 0.73498 | 0.94056 | 1.00000 | 55 | 11 |
| NCAAB|ncaab_game|0.60-0.75 | logloss | -0.00000 | -0.00000 | -0.00000 | 0.64016 | 0.93019 | 1.00000 | 55 | 11 |
| NCAAB|ncaab_game|0.30-0.45 | brier | -0.00000 | -0.00000 | -0.00000 | 0.98108 | 0.99779 | 1.00000 | 50 | 10 |
| NCAAB|ncaab_game|0.30-0.45 | logloss | -0.00000 | -0.00000 | -0.00000 | 0.93304 | 0.97132 | 1.00000 | 50 | 10 |
| NCAAB|ncaab_spread|0.90-1.00 | brier | 0.00000 | -0.00000 | -0.00000 | 0.30783 | 0.71409 | 1.00000 | 770 | 10 |
| NCAAB|ncaab_spread|0.90-1.00 | logloss | 0.00000 | -0.00000 | -0.00000 | 0.41117 | 0.83053 | 1.00000 | 770 | 10 |
| NCAAB|ncaab_spread|0.00-0.15 | brier | 0.00000 | -0.00000 | -0.00000 | 0.70039 | 0.93019 | 1.00000 | 960 | 10 |
| NCAAB|ncaab_spread|0.00-0.15 | logloss | 0.00000 | -0.00000 | -0.00000 | 0.92936 | 0.96997 | 1.00000 | 960 | 10 |
| NCAAB|ncaab_spread|0.75-0.90 | brier | 0.00000 | -0.00000 | -0.00000 | 0.60247 | 0.93019 | 1.00000 | 598 | 10 |
| NCAAB|ncaab_spread|0.75-0.90 | logloss | 0.00000 | -0.00000 | -0.00000 | 0.60971 | 0.93019 | 1.00000 | 598 | 10 |
| NCAAB|ncaab_spread|0.15-0.30 | brier | -0.00000 | -0.00000 | -0.00000 | 0.23845 | 0.66150 | 1.00000 | 553 | 10 |
| NCAAB|ncaab_spread|0.15-0.30 | logloss | -0.00000 | -0.00000 | -0.00000 | 0.25061 | 0.67831 | 1.00000 | 553 | 10 |
| NCAAB|ncaab_spread|0.30-0.45 | brier | -0.00000 | -0.00000 | -0.00000 | 0.45744 | 0.85537 | 1.00000 | 309 | 10 |
| NCAAB|ncaab_spread|0.30-0.45 | logloss | -0.00000 | -0.00000 | -0.00000 | 0.46146 | 0.85537 | 1.00000 | 309 | 10 |
| NCAAB|ncaab_spread|0.60-0.75 | brier | -0.00000 | -0.00000 | -0.00000 | 0.45756 | 0.85537 | 1.00000 | 335 | 10 |
| NCAAB|ncaab_spread|0.60-0.75 | logloss | -0.00000 | -0.00000 | -0.00000 | 0.43255 | 0.84839 | 1.00000 | 335 | 10 |
| NCAAB|ncaab_spread|0.45-0.60 | brier | -0.00000 | -0.00000 | -0.00000 | 0.61177 | 0.93019 | 1.00000 | 297 | 10 |
| NCAAB|ncaab_spread|0.45-0.60 | logloss | -0.00000 | -0.00000 | -0.00000 | 0.61523 | 0.93019 | 1.00000 | 297 | 10 |
| NCAAB|ncaab_total|0.00-0.15 | brier | -0.00000 | -0.00000 | -0.00000 | 0.48886 | 0.86294 | 1.00000 | 1099 | 10 |
| NCAAB|ncaab_total|0.00-0.15 | logloss | -0.00000 | -0.00000 | -0.00000 | 0.36706 | 0.77618 | 1.00000 | 1099 | 10 |
| NCAAB|ncaab_total|0.90-1.00 | brier | -0.00000 | -0.00000 | -0.00000 | 0.28362 | 0.70643 | 1.00000 | 892 | 10 |
| NCAAB|ncaab_total|0.90-1.00 | logloss | -0.00000 | -0.00000 | -0.00000 | 0.26701 | 0.69092 | 1.00000 | 892 | 10 |
| NCAAB|ncaab_total|0.75-0.90 | brier | 0.00000 | -0.00000 | -0.00000 | 0.76392 | 0.94633 | 1.00000 | 998 | 10 |
| NCAAB|ncaab_total|0.75-0.90 | logloss | 0.00000 | -0.00000 | -0.00000 | 0.83336 | 0.94874 | 1.00000 | 998 | 10 |
| NCAAB|ncaab_total|0.15-0.30 | brier | 0.00000 | -0.00000 | -0.00000 | 0.39489 | 0.80972 | 1.00000 | 918 | 10 |
| NCAAB|ncaab_total|0.15-0.30 | logloss | 0.00000 | -0.00000 | -0.00000 | 0.50072 | 0.86877 | 1.00000 | 918 | 10 |
| NCAAB|ncaab_total|0.60-0.75 | brier | 0.00000 | -0.00000 | 0.00000 | 0.08490 | 0.32520 | 1.00000 | 451 | 10 |
| NCAAB|ncaab_total|0.60-0.75 | logloss | 0.00000 | -0.00000 | 0.00000 | 0.08593 | 0.32607 | 1.00000 | 451 | 10 |
| NCAAB|ncaab_total|0.30-0.45 | brier | 0.00000 | -0.00000 | 0.00000 | 0.13315 | 0.45813 | 1.00000 | 389 | 10 |
| NCAAB|ncaab_total|0.30-0.45 | logloss | 0.00000 | -0.00000 | 0.00000 | 0.14257 | 0.48142 | 1.00000 | 389 | 10 |
| NCAAB|ncaab_total|0.45-0.60 | brier | 0.00000 | -0.00000 | -0.00000 | 0.37090 | 0.78001 | 1.00000 | 249 | 10 |
| NCAAB|ncaab_total|0.45-0.60 | logloss | 0.00000 | -0.00000 | -0.00000 | 0.37271 | 0.78001 | 1.00000 | 249 | 10 |
| NHL|player_points_nhl|0.75-0.90 | brier | -0.00000 | -0.00000 | -0.00000 | 0.19080 | 0.58938 | 1.00000 | 594 | 8 |
| NHL|player_points_nhl|0.75-0.90 | logloss | -0.00000 | -0.00000 | -0.00000 | 0.14348 | 0.48142 | 1.00000 | 594 | 8 |
| NHL|player_points_nhl|0.15-0.30 | brier | 0.00000 | -0.00000 | -0.00000 | 0.36435 | 0.77449 | 1.00000 | 543 | 8 |
| NHL|player_points_nhl|0.15-0.30 | logloss | 0.00000 | -0.00000 | -0.00000 | 0.33869 | 0.75078 | 1.00000 | 543 | 8 |
| NHL|player_points_nhl|0.90-1.00 | brier | 0.00000 | -0.00000 | 0.00000 | 0.15561 | 0.51660 | 1.00000 | 365 | 8 |
| NHL|player_points_nhl|0.90-1.00 | logloss | 0.00000 | -0.00000 | 0.00000 | 0.18717 | 0.58909 | 1.00000 | 365 | 8 |
| NHL|player_points_nhl|0.00-0.15 | brier | 0.00000 | 0.00000 | 0.00000 | 0.01719 | 0.09005 | 1.00000 | 478 | 8 |
| NHL|player_points_nhl|0.00-0.15 | logloss | 0.00000 | 0.00000 | 0.00000 | 0.02871 | 0.13716 | 1.00000 | 478 | 8 |
| NHL|player_points_nhl|0.60-0.75 | brier | 0.00000 | -0.00000 | -0.00000 | 0.59732 | 0.93019 | 1.00000 | 257 | 8 |
| NHL|player_points_nhl|0.60-0.75 | logloss | 0.00000 | -0.00000 | -0.00000 | 0.58503 | 0.93019 | 1.00000 | 257 | 8 |
| NHL|player_points_nhl|0.30-0.45 | brier | 0.00000 | -0.00000 | -0.00000 | 0.70258 | 0.93019 | 1.00000 | 204 | 8 |
| NHL|player_points_nhl|0.30-0.45 | logloss | 0.00000 | -0.00000 | -0.00000 | 0.67331 | 0.93019 | 1.00000 | 204 | 8 |

### 5.5 Expanding WF by ET date (sensitivity)

| model | metric | cells | median_delta | positive_cells | min_p |
| --- | --- | --- | --- | --- | --- |
| blend_band | brier | 14.00000 | 0.00000 | 3.00000 | 0.02714 |
| blend_band | logloss | 14.00000 | 0.00000 | 3.00000 | 0.02422 |
| blend_cell | brier | 14.00000 | 0.00000 | 3.00000 | 0.00229 |
| blend_cell | logloss | 14.00000 | 0.00000 | 3.00000 | 0.00253 |
| blend_pool | brier | 14.00000 | 0.00000 | 2.00000 | 0.01748 |
| blend_pool | logloss | 14.00000 | 0.00000 | 2.00000 | 0.01553 |

### 5.6 ROI cells (only where calibration won)

_No F3 ROI cells: the band-wise blend did not beat Kalshi mid on both Brier and log-loss in any band (calibration gate failed everywhere; F3 weights collapsed to 0), so the task rule suppresses F3 ROI. Historical calibration-winning-band ROI cells are listed in section 6.4._

## 6. Historical season walk-forward results

### 6.1 Fitted band weights by fold (ridge toward 0)

| panel | market | fold | side | lam | w_pooled | w_0.00-0.15 | w_0.15-0.30 | w_0.30-0.45 | w_0.45-0.60 | w_0.60-0.75 | w_0.75-0.90 | w_0.90-1.00 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| nba | player_assists | season_2024 | primary | 0.0100 | 0.0063 | 0.0000 | 0.0000 | -0.0646 | -0.0679 | 0.1608 | 0.0000 | 0.0000 |
| nba | player_assists | season_2024 | secondary | 0.0300 | 0.0038 | 0.0000 | 0.0000 | 0.0885 | 0.0036 | -0.0547 | 0.0000 | 0.0000 |
| nba | player_assists | season_2025 | primary | 0.0300 | 0.0312 | 0.0000 | 0.0000 | -0.0034 | 0.0184 | 0.0795 | 0.0000 | 0.0000 |
| nba | player_assists | season_2025 | secondary | 0.0100 | 0.0565 | 0.0000 | 0.0000 | 0.0933 | 0.0915 | -0.0353 | 0.0000 | 0.0000 |
| nba | player_threes | season_2024 | primary | 0.0100 | -0.0011 | 0.0000 | 0.0946 | -0.2511 | 0.0740 | 0.0900 | 0.0590 | 0.0000 |
| nba | player_threes | season_2024 | secondary | 0.0010 | -0.0008 | 0.0000 | 0.0000 | 0.0925 | 0.2030 | -0.4166 | 0.0153 | 0.0000 |
| nba | player_threes | season_2025 | primary | 0.0030 | 0.0483 | 0.0000 | -0.2265 | -0.2408 | 0.1356 | 0.1412 | 0.4280 | 0.0000 |
| nba | player_threes | season_2025 | secondary | 0.0030 | 0.0498 | 0.0000 | 0.0000 | 0.1741 | 0.1727 | -0.2527 | -0.2302 | 0.0000 |
| nhl | player_points | season_2024 | primary | 0.1000 | 0.0418 | -0.0015 | 0.0743 | 0.1242 | -0.0146 | 0.0466 | 0.0000 | 0.0000 |
| nhl | player_points | season_2024 | secondary | 1000000.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| nhl | player_points | season_2025 | primary | 0.0300 | 0.0304 | -0.1405 | 0.0921 | 0.1485 | 0.0147 | -0.0653 | -0.0330 | 0.0000 |
| nhl | player_points | season_2025 | secondary | 0.1000 | 0.0148 | 0.0000 | 0.0000 | -0.0273 | 0.0106 | 0.0433 | 0.0436 | -0.0137 |
| nhl | player_points | season_2026 | primary | 0.3000 | 0.0006 | -0.0025 | 0.0163 | 0.0064 | -0.0093 | 0.0080 | -0.0178 | 0.0000 |
| nhl | player_points | season_2026 | secondary | 0.3000 | 0.0011 | 0.0000 | 0.0000 | 0.0131 | -0.0060 | -0.0017 | 0.0272 | 0.0052 |

### 6.2 Blend vs market / model (Brier/log-loss, main)

| panel | sport | market | season | side | model | baseline | metric | estimate | ci_game_lo | ci_date_lo | p_value | q_bh_global | p_holm_global | n |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| nba | NBA | player_assists | 2024.00000 | primary | blend_band | market_p | brier | 0.00003 | -0.00016 | -0.00017 | 0.74364 | 0.94056 | 1.00000 | 6499 |
| nba | NBA | player_assists | 2024.00000 | primary | blend_band | market_p | logloss | 0.00008 | -0.00031 | -0.00035 | 0.70730 | 0.93019 | 1.00000 | 6499 |
| nba | NBA | player_assists | 2024.00000 | primary | blend_cell | market_p | brier | 0.00003 | -0.00016 | -0.00017 | 0.74364 | 0.94056 | 1.00000 | 6499 |
| nba | NBA | player_assists | 2024.00000 | primary | blend_cell | market_p | logloss | 0.00008 | -0.00031 | -0.00035 | 0.70730 | 0.93019 | 1.00000 | 6499 |
| nba | NBA | player_assists | 2024.00000 | primary | blend_pool | market_p | brier | -0.00001 | -0.00002 | -0.00002 | 0.19483 | 0.58938 | 1.00000 | 6499 |
| nba | NBA | player_assists | 2024.00000 | primary | blend_pool | market_p | logloss | -0.00002 | -0.00004 | -0.00004 | 0.20712 | 0.59219 | 1.00000 | 6499 |
| nba | NBA | player_assists | 2024.00000 | primary | blend_model | market_p | brier | 0.00526 | 0.00333 | 0.00338 | 0.00000 | 0.00000 | 0.00002 | 6499 |
| nba | NBA | player_assists | 2024.00000 | primary | blend_model | market_p | logloss | 0.01072 | 0.00680 | 0.00690 | 0.00000 | 0.00000 | 0.00002 | 6499 |
| nba | NBA | player_assists | 2024.00000 | primary | blend_band | p_model | brier | -0.00523 | -0.00723 | -0.00713 | 0.00000 | 0.00000 | 0.00003 | 6499 |
| nba | NBA | player_assists | 2024.00000 | primary | blend_band | p_model | logloss | -0.01064 | -0.01470 | -0.01449 | 0.00000 | 0.00000 | 0.00004 | 6499 |
| nba | NBA | player_assists | 2024.00000 | primary | blend_cell | p_model | brier | -0.00523 | -0.00723 | -0.00713 | 0.00000 | 0.00000 | 0.00003 | 6499 |
| nba | NBA | player_assists | 2024.00000 | primary | blend_cell | p_model | logloss | -0.01064 | -0.01470 | -0.01449 | 0.00000 | 0.00000 | 0.00004 | 6499 |
| nba | NBA | player_assists | 2024.00000 | primary | blend_pool | p_model | brier | -0.00527 | -0.00710 | -0.00715 | 0.00000 | 0.00000 | 0.00001 | 6499 |
| nba | NBA | player_assists | 2024.00000 | primary | blend_pool | p_model | logloss | -0.01073 | -0.01449 | -0.01448 | 0.00000 | 0.00000 | 0.00001 | 6499 |
| nba | NBA | player_assists | 2025.00000 | primary | blend_band | market_p | brier | -0.00005 | -0.00014 | -0.00014 | 0.26888 | 0.69092 | 1.00000 | 5913 |
| nba | NBA | player_assists | 2025.00000 | primary | blend_band | market_p | logloss | -0.00010 | -0.00028 | -0.00028 | 0.27517 | 0.69390 | 1.00000 | 5913 |
| nba | NBA | player_assists | 2025.00000 | primary | blend_cell | market_p | brier | -0.00005 | -0.00014 | -0.00014 | 0.26888 | 0.69092 | 1.00000 | 5913 |
| nba | NBA | player_assists | 2025.00000 | primary | blend_cell | market_p | logloss | -0.00010 | -0.00028 | -0.00028 | 0.27517 | 0.69390 | 1.00000 | 5913 |
| nba | NBA | player_assists | 2025.00000 | primary | blend_pool | market_p | brier | -0.00007 | -0.00013 | -0.00014 | 0.01347 | 0.07390 | 1.00000 | 5913 |
| nba | NBA | player_assists | 2025.00000 | primary | blend_pool | market_p | logloss | -0.00015 | -0.00027 | -0.00028 | 0.01328 | 0.07385 | 1.00000 | 5913 |
| nba | NBA | player_assists | 2025.00000 | primary | blend_model | market_p | brier | 0.00276 | 0.00095 | 0.00088 | 0.00337 | 0.02172 | 1.00000 | 5913 |
| nba | NBA | player_assists | 2025.00000 | primary | blend_model | market_p | logloss | 0.00555 | 0.00186 | 0.00176 | 0.00372 | 0.02286 | 1.00000 | 5913 |
| nba | NBA | player_assists | 2025.00000 | primary | blend_band | p_model | brier | -0.00281 | -0.00445 | -0.00436 | 0.00202 | 0.01493 | 0.71374 | 5913 |
| nba | NBA | player_assists | 2025.00000 | primary | blend_band | p_model | logloss | -0.00565 | -0.00899 | -0.00878 | 0.00225 | 0.01545 | 0.78376 | 5913 |
| nba | NBA | player_assists | 2025.00000 | primary | blend_cell | p_model | brier | -0.00281 | -0.00445 | -0.00436 | 0.00202 | 0.01493 | 0.71374 | 5913 |
| nba | NBA | player_assists | 2025.00000 | primary | blend_cell | p_model | logloss | -0.00565 | -0.00899 | -0.00878 | 0.00225 | 0.01545 | 0.78376 | 5913 |
| nba | NBA | player_assists | 2025.00000 | primary | blend_pool | p_model | brier | -0.00284 | -0.00449 | -0.00441 | 0.00189 | 0.01447 | 0.66865 | 5913 |
| nba | NBA | player_assists | 2025.00000 | primary | blend_pool | p_model | logloss | -0.00571 | -0.00906 | -0.00887 | 0.00209 | 0.01519 | 0.73531 | 5913 |
| nba | NBA | player_threes | 2024.00000 | primary | blend_band | market_p | brier | -0.00010 | -0.00038 | -0.00037 | 0.48195 | 0.85537 | 1.00000 | 6099 |
| nba | NBA | player_threes | 2024.00000 | primary | blend_band | market_p | logloss | -0.00022 | -0.00080 | -0.00080 | 0.46713 | 0.85537 | 1.00000 | 6099 |
| nba | NBA | player_threes | 2024.00000 | primary | blend_cell | market_p | brier | -0.00010 | -0.00038 | -0.00037 | 0.48195 | 0.85537 | 1.00000 | 6099 |
| nba | NBA | player_threes | 2024.00000 | primary | blend_cell | market_p | logloss | -0.00022 | -0.00080 | -0.00080 | 0.46713 | 0.85537 | 1.00000 | 6099 |
| nba | NBA | player_threes | 2024.00000 | primary | blend_pool | market_p | brier | 0.00000 | -0.00000 | -0.00000 | 0.45284 | 0.85537 | 1.00000 | 6099 |
| nba | NBA | player_threes | 2024.00000 | primary | blend_pool | market_p | logloss | 0.00000 | -0.00000 | -0.00000 | 0.59162 | 0.93019 | 1.00000 | 6099 |
| nba | NBA | player_threes | 2024.00000 | primary | blend_model | market_p | brier | 0.00835 | 0.00635 | 0.00611 | 0.00000 | 0.00000 | 0.00000 | 6099 |
| nba | NBA | player_threes | 2024.00000 | primary | blend_model | market_p | logloss | 0.01781 | 0.01366 | 0.01306 | 0.00000 | 0.00000 | 0.00000 | 6099 |
| nba | NBA | player_threes | 2024.00000 | primary | blend_band | p_model | brier | -0.00845 | -0.01063 | -0.01078 | 0.00000 | 0.00000 | 0.00000 | 6099 |
| nba | NBA | player_threes | 2024.00000 | primary | blend_band | p_model | logloss | -0.01804 | -0.02252 | -0.02304 | 0.00000 | 0.00000 | 0.00000 | 6099 |
| nba | NBA | player_threes | 2024.00000 | primary | blend_cell | p_model | brier | -0.00845 | -0.01063 | -0.01078 | 0.00000 | 0.00000 | 0.00000 | 6099 |
| nba | NBA | player_threes | 2024.00000 | primary | blend_cell | p_model | logloss | -0.01804 | -0.02252 | -0.02304 | 0.00000 | 0.00000 | 0.00000 | 6099 |
| nba | NBA | player_threes | 2024.00000 | primary | blend_pool | p_model | brier | -0.00835 | -0.01046 | -0.01078 | 0.00000 | 0.00000 | 0.00000 | 6099 |
| nba | NBA | player_threes | 2024.00000 | primary | blend_pool | p_model | logloss | -0.01781 | -0.02224 | -0.02282 | 0.00000 | 0.00000 | 0.00000 | 6099 |
| nba | NBA | player_threes | 2025.00000 | primary | blend_band | market_p | brier | -0.00036 | -0.00068 | -0.00066 | 0.03249 | 0.14990 | 1.00000 | 5736 |
| nba | NBA | player_threes | 2025.00000 | primary | blend_band | market_p | logloss | -0.00074 | -0.00139 | -0.00137 | 0.03660 | 0.16511 | 1.00000 | 5736 |
| nba | NBA | player_threes | 2025.00000 | primary | blend_cell | market_p | brier | -0.00036 | -0.00068 | -0.00066 | 0.03249 | 0.14990 | 1.00000 | 5736 |
| nba | NBA | player_threes | 2025.00000 | primary | blend_cell | market_p | logloss | -0.00074 | -0.00139 | -0.00137 | 0.03660 | 0.16511 | 1.00000 | 5736 |
| nba | NBA | player_threes | 2025.00000 | primary | blend_pool | market_p | brier | -0.00014 | -0.00024 | -0.00023 | 0.00489 | 0.02880 | 1.00000 | 5736 |
| nba | NBA | player_threes | 2025.00000 | primary | blend_pool | market_p | logloss | -0.00028 | -0.00050 | -0.00046 | 0.00642 | 0.03724 | 1.00000 | 5736 |
| nba | NBA | player_threes | 2025.00000 | primary | blend_model | market_p | brier | 0.00348 | 0.00145 | 0.00175 | 0.00071 | 0.00587 | 0.25382 | 5736 |
| nba | NBA | player_threes | 2025.00000 | primary | blend_model | market_p | logloss | 0.00713 | 0.00285 | 0.00365 | 0.00074 | 0.00602 | 0.26465 | 5736 |
| nba | NBA | player_threes | 2025.00000 | primary | blend_band | p_model | brier | -0.00384 | -0.00588 | -0.00564 | 0.00008 | 0.00095 | 0.03147 | 5736 |
| nba | NBA | player_threes | 2025.00000 | primary | blend_band | p_model | logloss | -0.00787 | -0.01215 | -0.01157 | 0.00010 | 0.00106 | 0.03684 | 5736 |
| nba | NBA | player_threes | 2025.00000 | primary | blend_cell | p_model | brier | -0.00384 | -0.00588 | -0.00564 | 0.00008 | 0.00095 | 0.03147 | 5736 |
| nba | NBA | player_threes | 2025.00000 | primary | blend_cell | p_model | logloss | -0.00787 | -0.01215 | -0.01157 | 0.00010 | 0.00106 | 0.03684 | 5736 |
| nba | NBA | player_threes | 2025.00000 | primary | blend_pool | p_model | brier | -0.00362 | -0.00574 | -0.00541 | 0.00022 | 0.00224 | 0.07933 | 5736 |
| nba | NBA | player_threes | 2025.00000 | primary | blend_pool | p_model | logloss | -0.00741 | -0.01172 | -0.01111 | 0.00023 | 0.00233 | 0.08425 | 5736 |
| nhl | NHL | player_points | 2024.00000 | primary | blend_band | market_p | brier | -0.00004 | -0.00051 | -0.00051 | 0.85786 | 0.94874 | 1.00000 | 1498 |
| nhl | NHL | player_points | 2024.00000 | primary | blend_band | market_p | logloss | -0.00010 | -0.00111 | -0.00111 | 0.82635 | 0.94874 | 1.00000 | 1498 |
| nhl | NHL | player_points | 2024.00000 | primary | blend_cell | market_p | brier | -0.00004 | -0.00051 | -0.00051 | 0.85786 | 0.94874 | 1.00000 | 1498 |
| nhl | NHL | player_points | 2024.00000 | primary | blend_cell | market_p | logloss | -0.00010 | -0.00111 | -0.00111 | 0.82635 | 0.94874 | 1.00000 | 1498 |
| nhl | NHL | player_points | 2024.00000 | primary | blend_pool | market_p | brier | 0.00007 | -0.00020 | -0.00020 | 0.64333 | 0.93019 | 1.00000 | 1498 |
| nhl | NHL | player_points | 2024.00000 | primary | blend_pool | market_p | logloss | 0.00014 | -0.00044 | -0.00044 | 0.64744 | 0.93019 | 1.00000 | 1498 |
| nhl | NHL | player_points | 2024.00000 | primary | blend_model | market_p | brier | 0.01571 | 0.00868 | 0.00868 | 0.00000 | 0.00005 | 0.00145 | 1498 |
| nhl | NHL | player_points | 2024.00000 | primary | blend_model | market_p | logloss | 0.03419 | 0.01922 | 0.01922 | 0.00000 | 0.00004 | 0.00108 | 1498 |
| nhl | NHL | player_points | 2024.00000 | primary | blend_band | p_model | brier | -0.01575 | -0.02203 | -0.02203 | 0.00000 | 0.00002 | 0.00060 | 1498 |
| nhl | NHL | player_points | 2024.00000 | primary | blend_band | p_model | logloss | -0.03430 | -0.04791 | -0.04791 | 0.00000 | 0.00002 | 0.00043 | 1498 |
| nhl | NHL | player_points | 2024.00000 | primary | blend_cell | p_model | brier | -0.01575 | -0.02203 | -0.02203 | 0.00000 | 0.00002 | 0.00060 | 1498 |
| nhl | NHL | player_points | 2024.00000 | primary | blend_cell | p_model | logloss | -0.03430 | -0.04791 | -0.04791 | 0.00000 | 0.00002 | 0.00043 | 1498 |
| nhl | NHL | player_points | 2024.00000 | primary | blend_pool | p_model | brier | -0.01564 | -0.02188 | -0.02188 | 0.00000 | 0.00002 | 0.00062 | 1498 |
| nhl | NHL | player_points | 2024.00000 | primary | blend_pool | p_model | logloss | -0.03406 | -0.04761 | -0.04761 | 0.00000 | 0.00002 | 0.00047 | 1498 |
| nhl | NHL | player_points | 2025.00000 | primary | blend_band | market_p | brier | 0.00023 | -0.00024 | -0.00024 | 0.34099 | 0.75078 | 1.00000 | 1537 |
| nhl | NHL | player_points | 2025.00000 | primary | blend_band | market_p | logloss | 0.00047 | -0.00053 | -0.00053 | 0.35967 | 0.77444 | 1.00000 | 1537 |
| nhl | NHL | player_points | 2025.00000 | primary | blend_cell | market_p | brier | 0.00023 | -0.00024 | -0.00024 | 0.34099 | 0.75078 | 1.00000 | 1537 |
| nhl | NHL | player_points | 2025.00000 | primary | blend_cell | market_p | logloss | 0.00047 | -0.00053 | -0.00053 | 0.35967 | 0.77444 | 1.00000 | 1537 |
| nhl | NHL | player_points | 2025.00000 | primary | blend_pool | market_p | brier | 0.00001 | -0.00020 | -0.00020 | 0.89793 | 0.95695 | 1.00000 | 1537 |
| nhl | NHL | player_points | 2025.00000 | primary | blend_pool | market_p | logloss | 0.00002 | -0.00042 | -0.00042 | 0.90806 | 0.96137 | 1.00000 | 1537 |
| nhl | NHL | player_points | 2025.00000 | primary | blend_model | market_p | brier | 0.01057 | 0.00413 | 0.00413 | 0.00041 | 0.00356 | 0.14708 | 1537 |
| nhl | NHL | player_points | 2025.00000 | primary | blend_model | market_p | logloss | 0.02192 | 0.00825 | 0.00825 | 0.00053 | 0.00447 | 0.18954 | 1537 |
| nhl | NHL | player_points | 2025.00000 | primary | blend_band | p_model | brier | -0.01034 | -0.01547 | -0.01547 | 0.00032 | 0.00298 | 0.11502 | 1537 |
| nhl | NHL | player_points | 2025.00000 | primary | blend_band | p_model | logloss | -0.02145 | -0.03210 | -0.03210 | 0.00041 | 0.00356 | 0.14881 | 1537 |
| nhl | NHL | player_points | 2025.00000 | primary | blend_cell | p_model | brier | -0.01034 | -0.01547 | -0.01547 | 0.00032 | 0.00298 | 0.11502 | 1537 |
| nhl | NHL | player_points | 2025.00000 | primary | blend_cell | p_model | logloss | -0.02145 | -0.03210 | -0.03210 | 0.00041 | 0.00356 | 0.14881 | 1537 |
| nhl | NHL | player_points | 2025.00000 | primary | blend_pool | p_model | brier | -0.01055 | -0.01572 | -0.01572 | 0.00027 | 0.00265 | 0.09806 | 1537 |
| nhl | NHL | player_points | 2025.00000 | primary | blend_pool | p_model | logloss | -0.02190 | -0.03261 | -0.03261 | 0.00036 | 0.00328 | 0.12897 | 1537 |
| nhl | NHL | player_points | 2026.00000 | primary | blend_band | market_p | brier | 0.00001 | -0.00004 | -0.00003 | 0.78632 | 0.94732 | 1.00000 | 2178 |
| nhl | NHL | player_points | 2026.00000 | primary | blend_band | market_p | logloss | 0.00003 | -0.00007 | -0.00006 | 0.54405 | 0.89791 | 1.00000 | 2178 |
| nhl | NHL | player_points | 2026.00000 | primary | blend_cell | market_p | brier | 0.00001 | -0.00004 | -0.00003 | 0.78632 | 0.94732 | 1.00000 | 2178 |
| nhl | NHL | player_points | 2026.00000 | primary | blend_cell | market_p | logloss | 0.00003 | -0.00007 | -0.00006 | 0.54405 | 0.89791 | 1.00000 | 2178 |
| nhl | NHL | player_points | 2026.00000 | primary | blend_pool | market_p | brier | 0.00000 | -0.00000 | -0.00000 | 0.28639 | 0.70899 | 1.00000 | 2178 |
| nhl | NHL | player_points | 2026.00000 | primary | blend_pool | market_p | logloss | 0.00000 | -0.00000 | -0.00000 | 0.21605 | 0.60915 | 1.00000 | 2178 |
| nhl | NHL | player_points | 2026.00000 | primary | blend_model | market_p | brier | 0.01256 | 0.00771 | 0.00886 | 0.00000 | 0.00000 | 0.00005 | 2178 |
| nhl | NHL | player_points | 2026.00000 | primary | blend_model | market_p | logloss | 0.02803 | 0.01730 | 0.01984 | 0.00000 | 0.00000 | 0.00004 | 2178 |
| nhl | NHL | player_points | 2026.00000 | primary | blend_band | p_model | brier | -0.01256 | -0.01738 | -0.01603 | 0.00000 | 0.00000 | 0.00004 | 2178 |
| nhl | NHL | player_points | 2026.00000 | primary | blend_band | p_model | logloss | -0.02800 | -0.03847 | -0.03595 | 0.00000 | 0.00000 | 0.00004 | 2178 |
| nhl | NHL | player_points | 2026.00000 | primary | blend_cell | p_model | brier | -0.01256 | -0.01738 | -0.01603 | 0.00000 | 0.00000 | 0.00004 | 2178 |
| nhl | NHL | player_points | 2026.00000 | primary | blend_cell | p_model | logloss | -0.02800 | -0.03847 | -0.03595 | 0.00000 | 0.00000 | 0.00004 | 2178 |
| nhl | NHL | player_points | 2026.00000 | primary | blend_pool | p_model | brier | -0.01256 | -0.01736 | -0.01605 | 0.00000 | 0.00000 | 0.00005 | 2178 |
| nhl | NHL | player_points | 2026.00000 | primary | blend_pool | p_model | logloss | -0.02803 | -0.03845 | -0.03602 | 0.00000 | 0.00000 | 0.00004 | 2178 |

### 6.3 Per-ask-band blend vs market (main, primary side)

| panel | sport | market | season | band | metric | estimate | ci_game_lo | ci_date_lo | p_value | q_bh_global | p_holm_global | n |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| nba | NBA | player_assists | 2024.00000 | 0.30-0.45 | brier | 0.00011 | -0.00018 | -0.00014 | 0.48033 | 0.85537 | 1.00000 | 1030 |
| nba | NBA | player_assists | 2024.00000 | 0.30-0.45 | logloss | 0.00024 | -0.00038 | -0.00030 | 0.47440 | 0.85537 | 1.00000 | 1030 |
| nba | NBA | player_assists | 2024.00000 | 0.45-0.60 | brier | 0.00008 | -0.00008 | -0.00007 | 0.30072 | 0.71409 | 1.00000 | 4246 |
| nba | NBA | player_assists | 2024.00000 | 0.45-0.60 | logloss | 0.00017 | -0.00016 | -0.00014 | 0.30477 | 0.71409 | 1.00000 | 4246 |
| nba | NBA | player_assists | 2024.00000 | 0.60-0.75 | brier | -0.00021 | -0.00104 | -0.00100 | 0.62786 | 0.93019 | 1.00000 | 1223 |
| nba | NBA | player_assists | 2024.00000 | 0.60-0.75 | logloss | -0.00036 | -0.00207 | -0.00199 | 0.67817 | 0.93019 | 1.00000 | 1223 |
| nba | NBA | player_assists | 2025.00000 | 0.30-0.45 | brier | 0.00001 | -0.00001 | -0.00001 | 0.42828 | 0.84408 | 1.00000 | 851 |
| nba | NBA | player_assists | 2025.00000 | 0.30-0.45 | logloss | 0.00002 | -0.00002 | -0.00002 | 0.41461 | 0.83321 | 1.00000 | 851 |
| nba | NBA | player_assists | 2025.00000 | 0.45-0.60 | brier | -0.00005 | -0.00009 | -0.00010 | 0.01755 | 0.09005 | 1.00000 | 3955 |
| nba | NBA | player_assists | 2025.00000 | 0.45-0.60 | logloss | -0.00010 | -0.00018 | -0.00020 | 0.01774 | 0.09005 | 1.00000 | 3955 |
| nba | NBA | player_assists | 2025.00000 | 0.60-0.75 | brier | -0.00009 | -0.00051 | -0.00050 | 0.70055 | 0.93019 | 1.00000 | 1107 |
| nba | NBA | player_assists | 2025.00000 | 0.60-0.75 | logloss | -0.00017 | -0.00103 | -0.00102 | 0.70119 | 0.93019 | 1.00000 | 1107 |
| nba | NBA | player_threes | 2024.00000 | 0.15-0.30 | brier | 0.00107 | -0.00016 | -0.00023 | 0.07961 | 0.30784 | 1.00000 | 157 |
| nba | NBA | player_threes | 2024.00000 | 0.15-0.30 | logloss | 0.00300 | -0.00028 | -0.00072 | 0.07331 | 0.29181 | 1.00000 | 157 |
| nba | NBA | player_threes | 2024.00000 | 0.30-0.45 | brier | -0.00016 | -0.00105 | -0.00092 | 0.72662 | 0.93952 | 1.00000 | 1572 |
| nba | NBA | player_threes | 2024.00000 | 0.30-0.45 | logloss | -0.00047 | -0.00238 | -0.00214 | 0.63616 | 0.93019 | 1.00000 | 1572 |
| nba | NBA | player_threes | 2024.00000 | 0.45-0.60 | brier | -0.00020 | -0.00044 | -0.00042 | 0.11832 | 0.41412 | 1.00000 | 2990 |
| nba | NBA | player_threes | 2024.00000 | 0.45-0.60 | logloss | -0.00039 | -0.00088 | -0.00086 | 0.11760 | 0.41412 | 1.00000 | 2990 |
| nba | NBA | player_threes | 2024.00000 | 0.60-0.75 | brier | 0.00003 | -0.00046 | -0.00051 | 0.91186 | 0.96160 | 1.00000 | 1366 |
| nba | NBA | player_threes | 2024.00000 | 0.60-0.75 | logloss | 0.00006 | -0.00098 | -0.00107 | 0.92647 | 0.96997 | 1.00000 | 1366 |
| nba | NBA | player_threes | 2025.00000 | 0.15-0.30 | brier | -0.00088 | -0.00328 | -0.00365 | 0.54257 | 0.89791 | 1.00000 | 68 |
| nba | NBA | player_threes | 2025.00000 | 0.15-0.30 | logloss | -0.00230 | -0.00889 | -0.01002 | 0.56984 | 0.92645 | 1.00000 | 68 |
| nba | NBA | player_threes | 2025.00000 | 0.30-0.45 | brier | 0.00011 | -0.00068 | -0.00058 | 0.76803 | 0.94633 | 1.00000 | 1641 |
| nba | NBA | player_threes | 2025.00000 | 0.30-0.45 | logloss | 0.00021 | -0.00151 | -0.00127 | 0.79793 | 0.94874 | 1.00000 | 1641 |
| nba | NBA | player_threes | 2025.00000 | 0.45-0.60 | brier | -0.00058 | -0.00091 | -0.00095 | 0.00367 | 0.02286 | 1.00000 | 2613 |
| nba | NBA | player_threes | 2025.00000 | 0.45-0.60 | logloss | -0.00116 | -0.00183 | -0.00191 | 0.00371 | 0.02286 | 1.00000 | 2613 |
| nba | NBA | player_threes | 2025.00000 | 0.60-0.75 | brier | -0.00048 | -0.00122 | -0.00119 | 0.19494 | 0.58938 | 1.00000 | 1414 |
| nba | NBA | player_threes | 2025.00000 | 0.60-0.75 | logloss | -0.00098 | -0.00251 | -0.00244 | 0.20052 | 0.58938 | 1.00000 | 1414 |
| nhl | NHL | player_points | 2024.00000 | 0.30-0.45 | brier | -0.00029 | -0.00153 | -0.00153 | 0.65631 | 0.93019 | 1.00000 | 499 |
| nhl | NHL | player_points | 2024.00000 | 0.30-0.45 | logloss | -0.00070 | -0.00342 | -0.00342 | 0.61108 | 0.93019 | 1.00000 | 499 |
| nhl | NHL | player_points | 2024.00000 | 0.45-0.60 | brier | -0.00003 | -0.00018 | -0.00018 | 0.69120 | 0.93019 | 1.00000 | 656 |
| nhl | NHL | player_points | 2024.00000 | 0.45-0.60 | logloss | -0.00006 | -0.00037 | -0.00037 | 0.69079 | 0.93019 | 1.00000 | 656 |
| nhl | NHL | player_points | 2024.00000 | 0.60-0.75 | brier | 0.00026 | -0.00043 | -0.00043 | 0.44229 | 0.85509 | 1.00000 | 330 |
| nhl | NHL | player_points | 2024.00000 | 0.60-0.75 | logloss | 0.00055 | -0.00089 | -0.00089 | 0.43864 | 0.85210 | 1.00000 | 330 |
| nhl | NHL | player_points | 2025.00000 | 0.30-0.45 | brier | 0.00055 | -0.00076 | -0.00076 | 0.38797 | 0.80365 | 1.00000 | 551 |
| nhl | NHL | player_points | 2025.00000 | 0.30-0.45 | logloss | 0.00112 | -0.00175 | -0.00175 | 0.41660 | 0.83321 | 1.00000 | 551 |
| nhl | NHL | player_points | 2025.00000 | 0.45-0.60 | brier | -0.00001 | -0.00015 | -0.00015 | 0.85964 | 0.94874 | 1.00000 | 627 |
| nhl | NHL | player_points | 2025.00000 | 0.45-0.60 | logloss | -0.00002 | -0.00030 | -0.00030 | 0.85640 | 0.94874 | 1.00000 | 627 |
| nhl | NHL | player_points | 2025.00000 | 0.60-0.75 | brier | 0.00012 | -0.00052 | -0.00052 | 0.72147 | 0.93583 | 1.00000 | 357 |
| nhl | NHL | player_points | 2025.00000 | 0.60-0.75 | logloss | 0.00028 | -0.00111 | -0.00111 | 0.70153 | 0.93019 | 1.00000 | 357 |
| nhl | NHL | player_points | 2026.00000 | 0.15-0.30 | brier | 0.00015 | -0.00003 | -0.00005 | 0.11373 | 0.40505 | 1.00000 | 208 |
| nhl | NHL | player_points | 2026.00000 | 0.15-0.30 | logloss | 0.00046 | -0.00006 | -0.00021 | 0.10755 | 0.39339 | 1.00000 | 208 |
| nhl | NHL | player_points | 2026.00000 | 0.30-0.45 | brier | -0.00000 | -0.00004 | -0.00002 | 0.93659 | 0.97252 | 1.00000 | 971 |
| nhl | NHL | player_points | 2026.00000 | 0.30-0.45 | logloss | -0.00000 | -0.00009 | -0.00005 | 0.98072 | 0.99779 | 1.00000 | 971 |
| nhl | NHL | player_points | 2026.00000 | 0.45-0.60 | brier | -0.00004 | -0.00012 | -0.00011 | 0.31522 | 0.71898 | 1.00000 | 677 |
| nhl | NHL | player_points | 2026.00000 | 0.45-0.60 | logloss | -0.00008 | -0.00025 | -0.00022 | 0.31478 | 0.71898 | 1.00000 | 677 |
| nhl | NHL | player_points | 2026.00000 | 0.60-0.75 | brier | 0.00003 | -0.00011 | -0.00009 | 0.68766 | 0.93019 | 1.00000 | 322 |
| nhl | NHL | player_points | 2026.00000 | 0.60-0.75 | logloss | 0.00006 | -0.00023 | -0.00018 | 0.65299 | 0.93019 | 1.00000 | 322 |

### 6.4 ROI cells for historical calibration-winning bands (real-vig, exact taker fee, placebo)

| panel | market | season | band | label | n_bets | dates | mean_ask | hit_rate | roi_pct | roi_ci_game_lo | roi_ci_game_hi | roi_ci_date_lo | roi_ci_date_hi | p_roi_le0_game | placebo_mean_roi_pct | placebo_p | q_bh_global | p_holm_global |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| nba | player_threes | 2024.0000 | 0.30-0.45 | NBA|player_threes|2024|0.30-0.45|blend_band | 78.0000 | 52 | 0.4077 | 0.3846 | -9.7574 | -37.4326 | 17.1355 | -33.7590 | 13.8533 | 0.7608 | -22.3654 | 0.1528 | 0.9463 | 1.0000 |
| nhl | player_points | 2024.0000 | 0.30-0.45 | NHL|player_points|2024|0.30-0.45|blend_band | 47.0000 | 33 | 0.3929 | 0.3404 | -15.3839 | -42.8621 | 15.8822 | -42.8621 | 15.8822 | 0.8405 | -9.6215 | 0.6246 | 0.9487 | 1.0000 |

## 7. Multiplicity and feature discovery

- Formal ledger: **406** tests; global BH q<=0.05: 72 (beneficial 46); global Holm<=0.05: 38 (beneficial 28).

| family | tests | bh_sig | holm_sig | beneficial_bh | beneficial_holm |
| --- | --- | --- | --- | --- | --- |
| f3_band_vs_mid | 14 | 0 | 0 | 0 | 0 |
| f3_blend_vs_b1 | 8 | 0 | 0 | 0 | 0 |
| f3_blend_vs_mid | 8 | 2 | 2 | 0 | 0 |
| f3_cell_vs_mid | 96 | 0 | 0 | 0 | 0 |
| f3_wf_blend_vs_mid | 84 | 4 | 0 | 0 | 0 |
| feature_discovery | 48 | 6 | 0 | 0 | 0 |
| hist_band_vs_market | 48 | 2 | 0 | 2 | 0 |
| hist_blend_vs_market | 56 | 16 | 8 | 2 | 0 |
| hist_blend_vs_model | 42 | 42 | 28 | 42 | 28 |
| roi_cells | 2 | 0 | 0 | 0 | 0 |

### 7.1 New candidate-variable WF tests (negative delta = improvement)

| panel | sport | market | season | candidate | metric | estimate | ci_game_lo | ci_game_hi | p_value | q_bh_global | p_holm_global | n |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| nba | NBA | player_assists | 2024 | cand_stat_trend3_10 | brier | -0.00056 | -0.00145 | 0.00026 | 0.27372 | 0.69390 | 1.00000 | 6499 |
| nba | NBA | player_assists | 2024 | cand_stat_trend3_10 | logloss | -0.00113 | -0.00295 | 0.00053 | 0.27815 | 0.69710 | 1.00000 | 6499 |
| nba | NBA | player_assists | 2024 | cand_stat_vol8 | brier | -0.00037 | -0.00105 | 0.00053 | 0.35651 | 0.77444 | 1.00000 | 6499 |
| nba | NBA | player_assists | 2024 | cand_stat_vol8 | logloss | -0.00076 | -0.00219 | 0.00111 | 0.36052 | 0.77444 | 1.00000 | 6499 |
| nba | NBA | player_assists | 2024 | cand_team_totvol5 | brier | -0.00000 | -0.00073 | 0.00084 | 0.99643 | 0.99779 | 1.00000 | 6499 |
| nba | NBA | player_assists | 2024 | cand_team_totvol5 | logloss | 0.00001 | -0.00153 | 0.00175 | 0.99380 | 0.99779 | 1.00000 | 6499 |
| nba | NBA | player_assists | 2025 | cand_stat_trend3_10 | brier | 0.00026 | -0.00037 | 0.00086 | 0.44715 | 0.85537 | 1.00000 | 5913 |
| nba | NBA | player_assists | 2025 | cand_stat_trend3_10 | logloss | 0.00057 | -0.00073 | 0.00179 | 0.40764 | 0.83053 | 1.00000 | 5913 |
| nba | NBA | player_assists | 2025 | cand_stat_vol8 | brier | 0.00062 | -0.00002 | 0.00124 | 0.07812 | 0.30784 | 1.00000 | 5913 |
| nba | NBA | player_assists | 2025 | cand_stat_vol8 | logloss | 0.00132 | -0.00004 | 0.00262 | 0.07116 | 0.28892 | 1.00000 | 5913 |
| nba | NBA | player_assists | 2025 | cand_team_totvol5 | brier | 0.00005 | -0.00052 | 0.00066 | 0.87668 | 0.95695 | 1.00000 | 5913 |
| nba | NBA | player_assists | 2025 | cand_team_totvol5 | logloss | 0.00015 | -0.00100 | 0.00139 | 0.82787 | 0.94874 | 1.00000 | 5913 |
| nba | NBA | player_threes | 2024 | cand_stat_trend3_10 | brier | -0.00046 | -0.00130 | 0.00038 | 0.29723 | 0.71409 | 1.00000 | 6099 |
| nba | NBA | player_threes | 2024 | cand_stat_trend3_10 | logloss | -0.00113 | -0.00295 | 0.00067 | 0.22697 | 0.63551 | 1.00000 | 6099 |
| nba | NBA | player_threes | 2024 | cand_stat_vol8 | brier | 0.00001 | -0.00101 | 0.00087 | 0.97945 | 0.99779 | 1.00000 | 6099 |
| nba | NBA | player_threes | 2024 | cand_stat_vol8 | logloss | 0.00000 | -0.00222 | 0.00179 | 0.99779 | 0.99779 | 1.00000 | 6099 |
| nba | NBA | player_threes | 2024 | cand_team_totvol5 | brier | -0.00016 | -0.00106 | 0.00084 | 0.74155 | 0.94056 | 1.00000 | 6099 |
| nba | NBA | player_threes | 2024 | cand_team_totvol5 | logloss | -0.00041 | -0.00232 | 0.00176 | 0.68994 | 0.93019 | 1.00000 | 6099 |
| nba | NBA | player_threes | 2025 | cand_stat_trend3_10 | brier | 0.00009 | -0.00051 | 0.00069 | 0.77982 | 0.94732 | 1.00000 | 5736 |
| nba | NBA | player_threes | 2025 | cand_stat_trend3_10 | logloss | 0.00014 | -0.00114 | 0.00139 | 0.83351 | 0.94874 | 1.00000 | 5736 |
| nba | NBA | player_threes | 2025 | cand_stat_vol8 | brier | -0.00024 | -0.00091 | 0.00047 | 0.47867 | 0.85537 | 1.00000 | 5736 |
| nba | NBA | player_threes | 2025 | cand_stat_vol8 | logloss | -0.00047 | -0.00182 | 0.00099 | 0.51309 | 0.87897 | 1.00000 | 5736 |
| nba | NBA | player_threes | 2025 | cand_team_totvol5 | brier | -0.00006 | -0.00065 | 0.00057 | 0.85225 | 0.94874 | 1.00000 | 5736 |
| nba | NBA | player_threes | 2025 | cand_team_totvol5 | logloss | -0.00012 | -0.00134 | 0.00120 | 0.86839 | 0.95547 | 1.00000 | 5736 |
| nhl | NHL | player_points | 2024 | cand_pts_trend3_10 | brier | -0.00236 | -0.00670 | 0.00159 | 0.24660 | 0.67195 | 1.00000 | 1498 |
| nhl | NHL | player_points | 2024 | cand_pts_trend3_10 | logloss | -0.00512 | -0.01448 | 0.00334 | 0.24114 | 0.66150 | 1.00000 | 1498 |
| nhl | NHL | player_points | 2024 | cand_pts_vol8 | brier | -0.00135 | -0.00566 | 0.00285 | 0.54394 | 0.89791 | 1.00000 | 1498 |
| nhl | NHL | player_points | 2024 | cand_pts_vol8 | logloss | -0.00289 | -0.01253 | 0.00612 | 0.54248 | 0.89791 | 1.00000 | 1498 |
| nhl | NHL | player_points | 2024 | cand_team_totvol5 | brier | -0.00246 | -0.00657 | 0.00113 | 0.20324 | 0.58938 | 1.00000 | 1498 |
| nhl | NHL | player_points | 2024 | cand_team_totvol5 | logloss | -0.00531 | -0.01404 | 0.00192 | 0.19946 | 0.58938 | 1.00000 | 1498 |
| nhl | NHL | player_points | 2025 | cand_pts_trend3_10 | brier | -0.00076 | -0.00438 | 0.00340 | 0.70559 | 0.93019 | 1.00000 | 1537 |
| nhl | NHL | player_points | 2025 | cand_pts_trend3_10 | logloss | -0.00155 | -0.00949 | 0.00728 | 0.71562 | 0.93122 | 1.00000 | 1537 |
| nhl | NHL | player_points | 2025 | cand_pts_vol8 | brier | 0.00023 | -0.00316 | 0.00305 | 0.88499 | 0.95695 | 1.00000 | 1537 |
| nhl | NHL | player_points | 2025 | cand_pts_vol8 | logloss | 0.00072 | -0.00614 | 0.00687 | 0.83554 | 0.94874 | 1.00000 | 1537 |
| nhl | NHL | player_points | 2025 | cand_team_totvol5 | brier | 0.00130 | -0.00215 | 0.00484 | 0.49698 | 0.86599 | 1.00000 | 1537 |
| nhl | NHL | player_points | 2025 | cand_team_totvol5 | logloss | 0.00278 | -0.00472 | 0.01013 | 0.49329 | 0.86325 | 1.00000 | 1537 |
| nhl | NHL | player_points | 2026 | cand_pts_trend3_10 | brier | 0.00427 | 0.00206 | 0.00685 | 0.00133 | 0.01055 | 0.47176 | 2178 |
| nhl | NHL | player_points | 2026 | cand_pts_trend3_10 | logloss | 0.00929 | 0.00443 | 0.01482 | 0.00139 | 0.01086 | 0.49401 | 2178 |
| nhl | NHL | player_points | 2026 | cand_pts_vol8 | brier | 0.00368 | 0.00119 | 0.00636 | 0.00692 | 0.03959 | 1.00000 | 2178 |
| nhl | NHL | player_points | 2026 | cand_pts_vol8 | logloss | 0.00811 | 0.00253 | 0.01394 | 0.00713 | 0.04022 | 1.00000 | 2178 |
| nhl | NHL | player_points | 2026 | cand_team_totvol5 | brier | 0.00271 | 0.00057 | 0.00504 | 0.03084 | 0.14559 | 1.00000 | 2178 |
| nhl | NHL | player_points | 2026 | cand_team_totvol5 | logloss | 0.00551 | 0.00089 | 0.01034 | 0.04261 | 0.18404 | 1.00000 | 2178 |
| f3 | F3 | all | 2026 | box_stat_trend3_10 | brier | 0.00000 | -0.00000 | 0.00000 | 0.55609 | 0.91037 | 1.00000 | 10798 |
| f3 | F3 | all | 2026 | box_stat_trend3_10 | logloss | 0.00000 | -0.00000 | 0.00000 | 0.09792 | 0.36474 | 1.00000 | 10798 |
| f3 | F3 | all | 2026 | box_stat_vol8 | brier | 0.00000 | 0.00000 | 0.00000 | 0.00222 | 0.01545 | 0.77580 | 10798 |
| f3 | F3 | all | 2026 | box_stat_vol8 | logloss | 0.00000 | 0.00000 | 0.00000 | 0.00483 | 0.02880 | 1.00000 | 10798 |
| f3 | F3 | all | 2026 | box_team_totvol5 | brier | 0.00000 | -0.00000 | 0.00000 | 0.47876 | 0.85537 | 1.00000 | 21683 |
| f3 | F3 | all | 2026 | box_team_totvol5 | logloss | 0.00000 | -0.00000 | 0.00000 | 0.26743 | 0.69092 | 1.00000 | 21683 |

## 8. Frozen evaluator and blind recompute

| eval | n | hit_rate | brier | log_loss | roi_pre_fee | roi_post_fee | ci_lo | ci_hi | p_roi_le0 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| nba/season_wf/blend_band | 30852 | 0.4571 | 0.2387 | 0.6700 | -0.1068 | -0.1405 | -0.1532 | -0.1285 | 1.0000 |
| nhl/season_wf/blend_band | 5317 | 0.4324 | 0.2331 | 0.6580 | -0.1130 | -0.1481 | -0.1853 | -0.1077 | 1.0000 |
| f3/fixed_test/blend_band | 33682 | 0.4960 | 0.1355 | 0.4325 | -0.0524 | -0.0885 | -0.1053 | -0.0671 | 1.0000 |

- `blind_recompute.py` historical: result=PROMOTE_OK, reproduction_ok=True, promotion_edge=PASS, brier_skill_vs_market=0.01002218, n=36169, blocks=[].

- `blind_recompute.py` F3: result=PROMOTE_OK, reproduction_ok=True, promotion_edge=PASS, brier_skill_vs_market=0.00096384, n=33682, blocks=[].

## 9. Why it missed and next branches

- The counterargument was largely confirmed: with ridge toward 0, the F3 fixed-split weights collapse to exactly 0 (CV chose lam=1e6), so the blend equals Kalshi mid and never beats it on either proper score; the raw served model is significantly worse than mid (dBrier +0.00625, dLogLoss +0.02110, p<0.001). Historical fitted weights are small and mostly near 0; across all folds and bands, 0 cells beat market on both Brier and log-loss with clustered CIs entirely below 0 AND both BH and Holm significance. One tiny BH-only exception exists: NBA player_threes 2025 ask band 0.45-0.60 (w=+0.136, dBrier -0.00058, dLogLoss -0.00116, n=2,613, BH q=0.0229) plus the pooled threes blend (dBrier -0.00014, q=0.0288); both fail Holm globally (p_holm=1.0), are economically negligible, are not significant in the 2024 fold (p=0.118), and do not replicate in F3. ROI cells tested where calibration won point estimates (NBA threes 2024 band 0.30-0.45, NHL points 2024 band 0.30-0.45) are negative (-9.8%, -15.4%) with CIs spanning 0 and placebo p>0.15. The fixed F3 test window has only 14 ET dates (<15), so F3 is INCONCLUSIVE for EDGE.
- Next branch 1: obtain a model that independently beats market mid on Brier/log-loss in a band (e.g., add sharper player-role/market-microstructure state with genuinely incremental signal) before fitting band weights; a blend cannot create skill where w~0 is optimal.

- Next branch 2: rerun band x sport x stat shrinkage once the Dec-2026 forward tracker reaches >=15 test ET dates with complete B1 close coverage and a longer train window, with a pre-registered band grid and frozen cells.

## 10. Files produced and disk hygiene

- Report `/workspace/master-betting/research/freebuff_runs/fbq912_ml_ask_band_blend_weight_shrink_to_market.md`; metrics `/workspace/master-betting/research/freebuff_runs/fbq912_ml_ask_band_blend_weight_shrink_to_market.json`; script `/workspace/master-betting/research/freebuff_runs/fbq912_ml_ask_band_blend_weight_shrink_to_market.py`; OOS preds CSV kept only if EDGE or DEPLOYABLE FIX -> `preds_csv_kept=False`. Intermediate panels and temporary prediction dumps were deleted after frozen evaluator/blind recompute; no shared input parquet or existing study report was overwritten; no SQLite opened; no git push.

## 11. Six-line summary

1. Verdict: NO EDGE (EDGE=False, DEPLOYABLE_FIX=False); strongest counterargument first: Optimal w(band) is ~0 nearly everywhere (pure market): the market mid already dominates the served model in F3 and CatBoost in historical folds on Brier/log-loss, so the ridge-selected F3 weights collapse to exactly 0 (lam=1e6) and the blend equals Kalshi mid. The only positive calibration signal is a tiny BH-only cell in one historical fold (NBA player_threes 2025, ask band 0.45-0.60, w=+0.136, dBrier -0.00058, n=2,613), which fails Holm (p_holm=1.0), is economically negligible, is non-significant in the 2024 fold (p=0.118), and does not appear in F3; the fixed F3 test window also has only 14 ET dates (<15 required), so EDGE is unreachable by construction.

2. F3 Dec-2026 real Kalshi: train 2026-12-03..2026-12-10, test 2026-12-11..2026-12-27 (14 ET dates <15 required -> F3 INCONCLUSIVE); blend-beats-mid significant calibration cells = 0; blend-beats-B1 significant cells = 0.

3. Historical season WF: blend/band beats-market cells (both cluster CI uppers<0, BH and Holm) = 0 of 104 tested (BH-only tiny cells = 2, all failing Holm); F3 weights shrink to 0.

4. ROI cells tested only where calibration won = 2; gate-passing = 0; global beneficial BH 46, beneficial Holm 28.

5. Feature discovery: 48 WF tests of new prior-only candidates; see table for any BH/Holm survivor; candidates did not produce a consistent blend improvement.

6. Guardrails/hygiene: real Kalshi asks + real-vig consensus only, translated_main_fair=0, ET dates via America/New_York, exact taker fee, no maker claim, no SQLite, no bets/APIs/secrets/live wiring/git push; shared inputs untouched.
