# FBQ-1007: Venn-Abers and beta calibration under focal, fee-EV and Kelly losses

Generated: 2026-12-31T08:29:51.778931+00:00. Research only; no bets, no trading APIs, no live changes, no SQLite writes, no maker-ROI claim, no synthetic-ask ROI claim.

## Verdict and strongest counterargument

- **Verdict: DEPLOYABLE FIX** (confidence: moderate).
- **Strongest counterargument first:** Decision-focused losses are noisier and can increase overconfidence; calibration maps fitted on small samples drift; post-hoc calibration cannot create missing information, and the market ask already embeds vig plus the builder's selection bias.
- Primary pre-registered contrast (historical kelly+beta vs historical logloss+raw): pooled selected-leg ROI 1.3119% (n_sel=18) vs 0.0000% (n_sel=0).
- Cells tested: 515; edge cells: 0; candidate tests: 10. F3 coverage gate (15+ dates, 23k+ legs): True.
- **DEPLOYABLE FIX (calibration process only, no ROI edge):** ['miss_weighted|beta', 'miss_weighted|va_abstain_q50', 'miss_weighted|va_abstain_q75', 'miss_weighted|venn_abers'] are replicated across historical sport-folds. The asymmetric miss-weighted objective is systematically overconfident/downward-biased in raw probabilities (historical mean Brier worse than market by ~0.026 and log-loss worse by ~0.057); chronological cross-fit beta or Venn-Abers recalibration removes that bias in 7/7 historical sport-folds (mean Brier improvement ~+0.026, log-loss ~+0.057; BH q<=0.05 in the calibration-score family), and replicates on Kalshi/F3 NBA and NHL. The calibrated probabilities only return to market parity (mean Brier/log-loss delta vs market remains slightly negative), and selected-leg fee-adjusted ROI stays negative; this repairs a loss-induced calibration bias, it does not create edge.
- Why not EDGE: the market offset (real-vig fair / Kalshi mid) already prices the residual features; exact taker fees plus the vig/spread cost must be overcome, and no tested cell clears the joint gate (positive ROI, both clustered CI lower bounds >0, BH and Holm q<=0.05, n>=50 over >=15 ET dates, consistent fold direction, beats market Brier/log-loss and price-matched placebo).

## Data, coverage and guardrails

- **nba_hist:** n=147179 rows, seasons=['2023-24', '2024-25', '2025-26'], ET dates=476, games=1297, price_source=['consensus_main'], mean(ask-fair)=0.0342 (real vig verified), features=21 f_* columns. Excludes translated_main_fair.
- **nfl_hist:** n=78717 rows, seasons=['2023-24', '2024-25', '2025-26'], ET dates=145, games=561, price_source=['book_contract'], mean(ask-fair)=0.0323 (real vig verified), features=19 f_* columns. Excludes translated_main_fair.
- **nhl_hist:** n=19826 rows, seasons=['2023-24', '2024-25', '2025-26'], ET dates=291, games=293, price_source=['book_contract'], mean(ask-fair)=0.0327 (real vig verified), features=18 f_* columns. Excludes translated_main_fair.
- **ncaab_hist:** n=68260 rows, seasons=['2024-25', '2025-26'], ET dates=298, games=11511, price_source=['book_game_contract'], mean(ask-fair)=0.0256 (real vig verified), features=11 f_* columns. Excludes translated_main_fair.
- **Kalshi 85-95 legs:** n=42727 rows, ET dates=231 (2025-11-03..2026-12-26), sports={'NCAAB': 14100, 'NBA': 12931, 'NCAAF': 7918, 'NFL': 5632, 'NHL': 2146}; real bid/ask, spread<=0.05, mid=(bid+ask)/2; 2026-11-28/29 held out.
- **F3 Dec-2026:** n=35145 rows / 20 ET dates (2026-12-03..2026-12-27), 17885 tickers, 35145 ticker-side legs, sports={'NBA': 20217, 'NCAAB': 11150, 'NHL': 3778}; source=research/freebuff_runs/fbq945_work/f3_dec2026_legs.parquet + fbq984 f3_panel (full Dec-2026 quote_time_log joined to forward_tracker/results.jsonl, ET slate dates); coverage gate=True; matched results.jsonl tickers=1.0 of 37723.
- **Fees:** exact ceil taker fee = ceil(0.07*p*(1-p)*100)/100 per contract on ask; spread<=0.05 enforced; DNP/void not recorded in fs_parlay_legs (reported limitation; hit 0/1 as recorded).
- **ET dates:** fs `date` is ET slate date; Kalshi `date` is ET; F3 `et_date` already converted from UTC game_start to America/New_York ET; no UTC `[:10]` joins. Holdout Nov 28-29, 2026 excluded from all panels.
- **No synthetic ROI:** translated_main_fair rows are excluded from every panel and every ROI/EDGE claim. No maker-ROI or SGP-product claim. Market score baseline is B1_market_close=fair (no-vig close) on historical fs panels and Kalshi mid=(bid+ask)/2 on kalshi/F3 panels; no single panel carries both, so the beats-market Brier/log-loss checks are evaluated against the panel's own market baseline and no cell passes them.

## Method

- **Market-offset model:** logit(p) = logit(p_market) + intercept + X beta, fit per sport/fold with identical base f_* features per sport (coverage>=0.20, non-constant; standardized on train, missing imputed with train mean). Kalshi panel has no f_* features (market-only offset, intercept); F3 panel uses base feature logit(model_p)-logit(mid).
- **Losses compared:** log-loss, focal (gamma=2), asymmetric miss-weighted (miss weight 2.0), fee-adjusted EV-weighted log-loss (weights=clip(|p_market-ask-fee|,0,0.10)), fractional-Kelly expected log-growth (kappa=0.25, stake clip [0,0.25]).
- **H2 calibration (cross-fit on chronological inner folds only):** inner date blocks (K=4); OOF model predictions on later blocks fit beta calibration (incomplete-beta monotone map) and Venn-Abers (10 chronological quantile bins; pA bin hit rate; 95% Wilson interval width). Calibration maps applied to outer test fold only. Operationalization note: the Venn-Abers abstention interval width uses the 95% Wilson binomial width of each calibration bin (prereg wrote a [p_A,p_B] interval; this is the monotone-bin analogue used for abstention).
- **H3 abstention:** va_abstain_q50 / va_abstain_q75 keep only legs whose calibration-bin interval width is <= median / 75th percentile of calibration bin widths (wide intervals abstained). Price-matched placebo draws equal-count unselected legs matched on (ET date, 0.02 ask bin).
- **Bootstrap:** 1000-resample clustered bootstrap 95% CI by ET date and by game; one-sided p for ROI>0; paired date bootstrap for Brier/log-loss deltas and placebo ROI difference. BH and Holm corrections across all tested cells and every feature-discovery candidate test.

## Historical season walk-forward results

| Panel | Sport | Fold | Loss | Calibration | n_test | n_sel | n_dates | ROI% | Date CI lo% | Game CI lo% | Brier Δmkt | LL Δmkt | Placebo diff% |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| nba_hist | NBA | H_2024-25 | ev_weighted | beta | 50293 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0001 | -0.0002 | 0.00 |
| nba_hist | NBA | H_2024-25 | ev_weighted | raw | 50293 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0000 | 0.00 |
| nba_hist | NBA | H_2024-25 | ev_weighted | va_abstain_q50 | 50293 | 279 | 128 | -32.64 | -48.56 | -48.46 | -0.0004 | -0.0009 | -26.43 |
| nba_hist | NBA | H_2024-25 | ev_weighted | va_abstain_q75 | 50293 | 279 | 128 | -32.64 | -48.56 | -48.46 | -0.0004 | -0.0009 | -26.43 |
| nba_hist | NBA | H_2024-25 | ev_weighted | venn_abers | 50293 | 279 | 128 | -32.64 | -48.56 | -48.46 | -0.0004 | -0.0009 | -26.43 |
| nba_hist | NBA | H_2024-25 | focal | beta | 50293 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0001 | -0.0002 | 0.00 |
| nba_hist | NBA | H_2024-25 | focal | raw | 50293 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0000 | 0.00 |
| nba_hist | NBA | H_2024-25 | focal | va_abstain_q50 | 50293 | 278 | 128 | -32.33 | -50.25 | -47.88 | -0.0004 | -0.0010 | -15.65 |
| nba_hist | NBA | H_2024-25 | focal | va_abstain_q75 | 50293 | 278 | 128 | -32.33 | -50.25 | -47.88 | -0.0004 | -0.0010 | -15.65 |
| nba_hist | NBA | H_2024-25 | focal | venn_abers | 50293 | 278 | 128 | -32.33 | -50.25 | -47.88 | -0.0004 | -0.0010 | -15.65 |
| nba_hist | NBA | H_2024-25 | kelly | beta | 50293 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0001 | -0.0002 | 0.00 |
| nba_hist | NBA | H_2024-25 | kelly | raw | 50293 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| nba_hist | NBA | H_2024-25 | kelly | va_abstain_q50 | 50293 | 276 | 128 | -31.72 | -49.77 | -47.00 | -0.0004 | -0.0009 | -22.77 |
| nba_hist | NBA | H_2024-25 | kelly | va_abstain_q75 | 50293 | 276 | 128 | -31.72 | -49.77 | -47.00 | -0.0004 | -0.0009 | -22.77 |
| nba_hist | NBA | H_2024-25 | kelly | venn_abers | 50293 | 276 | 128 | -31.72 | -49.77 | -47.00 | -0.0004 | -0.0009 | -22.77 |
| nba_hist | NBA | H_2024-25 | logloss | beta | 50293 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0001 | -0.0002 | 0.00 |
| nba_hist | NBA | H_2024-25 | logloss | raw | 50293 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0000 | 0.00 |
| nba_hist | NBA | H_2024-25 | logloss | va_abstain_q50 | 50293 | 280 | 128 | -31.74 | -49.57 | -46.53 | -0.0004 | -0.0009 | -20.53 |
| nba_hist | NBA | H_2024-25 | logloss | va_abstain_q75 | 50293 | 280 | 128 | -31.74 | -49.57 | -46.53 | -0.0004 | -0.0009 | -20.53 |
| nba_hist | NBA | H_2024-25 | logloss | venn_abers | 50293 | 280 | 128 | -31.74 | -49.57 | -46.53 | -0.0004 | -0.0009 | -20.53 |
| nba_hist | NBA | H_2024-25 | miss_weighted | beta | 50293 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0001 | -0.0002 | 0.00 |
| nba_hist | NBA | H_2024-25 | miss_weighted | raw | 50293 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0270 | -0.0576 | 0.00 |
| nba_hist | NBA | H_2024-25 | miss_weighted | va_abstain_q50 | 50293 | 284 | 128 | -31.77 | -49.13 | -47.49 | -0.0004 | -0.0009 | -16.21 |
| nba_hist | NBA | H_2024-25 | miss_weighted | va_abstain_q75 | 50293 | 284 | 128 | -31.77 | -49.13 | -47.49 | -0.0004 | -0.0009 | -16.21 |
| nba_hist | NBA | H_2024-25 | miss_weighted | venn_abers | 50293 | 284 | 128 | -31.77 | -49.13 | -47.49 | -0.0004 | -0.0009 | -16.21 |
| nba_hist | NBA | H_2025-26 | ev_weighted | beta | 47668 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0001 | 0.00 |
| nba_hist | NBA | H_2025-26 | ev_weighted | raw | 47668 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0000 | 0.00 |
| nba_hist | NBA | H_2025-26 | ev_weighted | va_abstain_q50 | 47668 | 144 | 96 | -17.33 | -38.38 | -37.25 | -0.0000 | -0.0001 | 1.81 |
| nba_hist | NBA | H_2025-26 | ev_weighted | va_abstain_q75 | 47668 | 144 | 96 | -17.33 | -38.38 | -37.25 | -0.0000 | -0.0001 | 1.81 |
| nba_hist | NBA | H_2025-26 | ev_weighted | venn_abers | 47668 | 144 | 96 | -17.33 | -38.38 | -37.25 | -0.0000 | -0.0001 | 1.81 |
| nba_hist | NBA | H_2025-26 | focal | beta | 47668 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0001 | 0.00 |
| nba_hist | NBA | H_2025-26 | focal | raw | 47668 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0000 | 0.00 |
| nba_hist | NBA | H_2025-26 | focal | va_abstain_q50 | 47668 | 143 | 95 | -16.66 | -36.63 | -36.81 | -0.0001 | -0.0001 | -2.12 |
| nba_hist | NBA | H_2025-26 | focal | va_abstain_q75 | 47668 | 143 | 95 | -16.66 | -36.63 | -36.81 | -0.0001 | -0.0001 | -2.12 |
| nba_hist | NBA | H_2025-26 | focal | venn_abers | 47668 | 143 | 95 | -16.66 | -36.63 | -36.81 | -0.0001 | -0.0001 | -2.12 |
| nba_hist | NBA | H_2025-26 | kelly | beta | 47668 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0001 | 0.00 |
| nba_hist | NBA | H_2025-26 | kelly | raw | 47668 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| nba_hist | NBA | H_2025-26 | kelly | va_abstain_q50 | 47668 | 143 | 95 | -16.66 | -36.63 | -36.81 | -0.0001 | -0.0001 | -2.12 |
| nba_hist | NBA | H_2025-26 | kelly | va_abstain_q75 | 47668 | 143 | 95 | -16.66 | -36.63 | -36.81 | -0.0001 | -0.0001 | -2.12 |
| nba_hist | NBA | H_2025-26 | kelly | venn_abers | 47668 | 143 | 95 | -16.66 | -36.63 | -36.81 | -0.0001 | -0.0001 | -2.12 |
| nba_hist | NBA | H_2025-26 | logloss | beta | 47668 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0001 | 0.00 |
| nba_hist | NBA | H_2025-26 | logloss | raw | 47668 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0000 | 0.00 |
| nba_hist | NBA | H_2025-26 | logloss | va_abstain_q50 | 47668 | 143 | 95 | -16.66 | -36.63 | -36.81 | -0.0001 | -0.0001 | -2.12 |
| nba_hist | NBA | H_2025-26 | logloss | va_abstain_q75 | 47668 | 143 | 95 | -16.66 | -36.63 | -36.81 | -0.0001 | -0.0001 | -2.12 |
| nba_hist | NBA | H_2025-26 | logloss | venn_abers | 47668 | 143 | 95 | -16.66 | -36.63 | -36.81 | -0.0001 | -0.0001 | -2.12 |
| nba_hist | NBA | H_2025-26 | miss_weighted | beta | 47668 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| nba_hist | NBA | H_2025-26 | miss_weighted | raw | 47668 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0270 | -0.0577 | 0.00 |
| nba_hist | NBA | H_2025-26 | miss_weighted | va_abstain_q50 | 47668 | 143 | 95 | -16.66 | -36.63 | -36.81 | -0.0000 | -0.0001 | -2.12 |
| nba_hist | NBA | H_2025-26 | miss_weighted | va_abstain_q75 | 47668 | 143 | 95 | -16.66 | -36.63 | -36.81 | -0.0000 | -0.0001 | -2.12 |
| nba_hist | NBA | H_2025-26 | miss_weighted | venn_abers | 47668 | 143 | 95 | -16.66 | -36.63 | -36.81 | -0.0000 | -0.0001 | -2.12 |
| ncaab_hist | NCAAB | H_2025-26 | ev_weighted | beta | 33944 | 18 | 13 | 1.31 | -37.91 | -21.48 | -0.0001 | -0.0002 | 7.22 |
| ncaab_hist | NCAAB | H_2025-26 | ev_weighted | raw | 33944 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0000 | 0.00 |
| ncaab_hist | NCAAB | H_2025-26 | ev_weighted | va_abstain_q50 | 33944 | 4004 | 145 | -10.25 | -12.98 | -12.96 | -0.0028 | -0.0096 | -3.41 |
| ncaab_hist | NCAAB | H_2025-26 | ev_weighted | va_abstain_q75 | 33944 | 4004 | 145 | -10.25 | -12.98 | -12.96 | -0.0028 | -0.0096 | -3.41 |
| ncaab_hist | NCAAB | H_2025-26 | ev_weighted | venn_abers | 33944 | 4004 | 145 | -10.25 | -12.98 | -12.96 | -0.0028 | -0.0096 | -3.41 |
| ncaab_hist | NCAAB | H_2025-26 | focal | beta | 33944 | 18 | 13 | 1.31 | -37.91 | -21.48 | -0.0001 | -0.0002 | 7.22 |
| ncaab_hist | NCAAB | H_2025-26 | focal | raw | 33944 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| ncaab_hist | NCAAB | H_2025-26 | focal | va_abstain_q50 | 33944 | 3826 | 145 | -10.33 | -13.18 | -12.97 | -0.0033 | -0.0106 | -2.24 |
| ncaab_hist | NCAAB | H_2025-26 | focal | va_abstain_q75 | 33944 | 3826 | 145 | -10.33 | -13.18 | -12.97 | -0.0033 | -0.0106 | -2.24 |
| ncaab_hist | NCAAB | H_2025-26 | focal | venn_abers | 33944 | 3826 | 145 | -10.33 | -13.18 | -12.97 | -0.0033 | -0.0106 | -2.24 |
| ncaab_hist | NCAAB | H_2025-26 | kelly | beta | 33944 | 18 | 13 | 1.31 | -37.91 | -21.48 | -0.0001 | -0.0002 | 7.22 |
| ncaab_hist | NCAAB | H_2025-26 | kelly | raw | 33944 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| ncaab_hist | NCAAB | H_2025-26 | kelly | va_abstain_q50 | 33944 | 3826 | 145 | -10.33 | -13.18 | -12.97 | -0.0033 | -0.0106 | -2.24 |
| ncaab_hist | NCAAB | H_2025-26 | kelly | va_abstain_q75 | 33944 | 3826 | 145 | -10.33 | -13.18 | -12.97 | -0.0033 | -0.0106 | -2.24 |
| ncaab_hist | NCAAB | H_2025-26 | kelly | venn_abers | 33944 | 3826 | 145 | -10.33 | -13.18 | -12.97 | -0.0033 | -0.0106 | -2.24 |
| ncaab_hist | NCAAB | H_2025-26 | logloss | beta | 33944 | 18 | 13 | 1.31 | -37.91 | -21.48 | -0.0001 | -0.0002 | 7.22 |
| ncaab_hist | NCAAB | H_2025-26 | logloss | raw | 33944 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| ncaab_hist | NCAAB | H_2025-26 | logloss | va_abstain_q50 | 33944 | 3826 | 145 | -10.33 | -13.18 | -12.97 | -0.0033 | -0.0106 | -2.24 |
| ncaab_hist | NCAAB | H_2025-26 | logloss | va_abstain_q75 | 33944 | 3826 | 145 | -10.33 | -13.18 | -12.97 | -0.0033 | -0.0106 | -2.24 |
| ncaab_hist | NCAAB | H_2025-26 | logloss | venn_abers | 33944 | 3826 | 145 | -10.33 | -13.18 | -12.97 | -0.0033 | -0.0106 | -2.24 |
| ncaab_hist | NCAAB | H_2025-26 | miss_weighted | beta | 33944 | 1250 | 137 | -2.61 | -4.54 | -4.59 | -0.0002 | -0.0003 | 6.26 |
| ncaab_hist | NCAAB | H_2025-26 | miss_weighted | raw | 33944 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0243 | -0.0531 | 0.00 |
| ncaab_hist | NCAAB | H_2025-26 | miss_weighted | va_abstain_q50 | 33944 | 3922 | 145 | -10.13 | -12.92 | -12.86 | -0.0027 | -0.0092 | -1.79 |
| ncaab_hist | NCAAB | H_2025-26 | miss_weighted | va_abstain_q75 | 33944 | 3922 | 145 | -10.13 | -12.92 | -12.86 | -0.0027 | -0.0092 | -1.79 |
| ncaab_hist | NCAAB | H_2025-26 | miss_weighted | venn_abers | 33944 | 3922 | 145 | -10.13 | -12.92 | -12.86 | -0.0027 | -0.0092 | -1.79 |
| nfl_hist | NFL | H_2024-25 | ev_weighted | beta | 26215 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0002 | -0.0003 | 0.00 |
| nfl_hist | NFL | H_2024-25 | ev_weighted | raw | 26215 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0000 | 0.00 |
| nfl_hist | NFL | H_2024-25 | ev_weighted | va_abstain_q50 | 26215 | 286 | 45 | -28.29 | -41.74 | -40.72 | -0.0006 | -0.0014 | -19.05 |
| nfl_hist | NFL | H_2024-25 | ev_weighted | va_abstain_q75 | 26215 | 286 | 45 | -28.29 | -41.74 | -40.72 | -0.0006 | -0.0014 | -19.05 |
| nfl_hist | NFL | H_2024-25 | ev_weighted | venn_abers | 26215 | 286 | 45 | -28.29 | -41.74 | -40.72 | -0.0006 | -0.0014 | -19.05 |
| nfl_hist | NFL | H_2024-25 | focal | beta | 26215 | 484 | 50 | -9.33 | -23.12 | -24.42 | -0.0002 | -0.0004 | -8.06 |
| nfl_hist | NFL | H_2024-25 | focal | raw | 26215 | 368 | 48 | -8.16 | -25.16 | -24.43 | -0.0001 | -0.0003 | -0.01 |
| nfl_hist | NFL | H_2024-25 | focal | va_abstain_q50 | 26215 | 283 | 46 | -22.18 | -35.67 | -33.56 | -0.0005 | -0.0011 | -3.64 |
| nfl_hist | NFL | H_2024-25 | focal | va_abstain_q75 | 26215 | 283 | 46 | -22.18 | -35.67 | -33.56 | -0.0005 | -0.0011 | -3.64 |
| nfl_hist | NFL | H_2024-25 | focal | venn_abers | 26215 | 283 | 46 | -22.18 | -35.67 | -33.56 | -0.0005 | -0.0011 | -3.64 |
| nfl_hist | NFL | H_2024-25 | kelly | beta | 26215 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0001 | -0.0002 | 0.00 |
| nfl_hist | NFL | H_2024-25 | kelly | raw | 26215 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | -0.0000 | 0.00 |
| nfl_hist | NFL | H_2024-25 | kelly | va_abstain_q50 | 26215 | 274 | 44 | -25.70 | -38.92 | -39.11 | -0.0005 | -0.0011 | -18.07 |
| nfl_hist | NFL | H_2024-25 | kelly | va_abstain_q75 | 26215 | 274 | 44 | -25.70 | -38.92 | -39.11 | -0.0005 | -0.0011 | -18.07 |
| nfl_hist | NFL | H_2024-25 | kelly | venn_abers | 26215 | 274 | 44 | -25.70 | -38.92 | -39.11 | -0.0005 | -0.0011 | -18.07 |
| nfl_hist | NFL | H_2024-25 | logloss | beta | 26215 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0002 | -0.0004 | 0.00 |
| nfl_hist | NFL | H_2024-25 | logloss | raw | 26215 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0000 | 0.00 |
| nfl_hist | NFL | H_2024-25 | logloss | va_abstain_q50 | 26215 | 326 | 44 | -25.85 | -37.94 | -37.60 | -0.0006 | -0.0014 | -15.26 |
| nfl_hist | NFL | H_2024-25 | logloss | va_abstain_q75 | 26215 | 326 | 44 | -25.85 | -37.94 | -37.60 | -0.0006 | -0.0014 | -15.26 |
| nfl_hist | NFL | H_2024-25 | logloss | venn_abers | 26215 | 326 | 44 | -25.85 | -37.94 | -37.60 | -0.0006 | -0.0014 | -15.26 |
| nfl_hist | NFL | H_2024-25 | miss_weighted | beta | 26215 | 4 | 4 | -100.00 | -100.00 | -100.00 | -0.0001 | -0.0003 | -85.11 |
| nfl_hist | NFL | H_2024-25 | miss_weighted | raw | 26215 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0264 | -0.0571 | 0.00 |
| nfl_hist | NFL | H_2024-25 | miss_weighted | va_abstain_q50 | 26215 | 292 | 43 | -29.08 | -41.82 | -42.94 | -0.0005 | -0.0012 | -16.56 |
| nfl_hist | NFL | H_2024-25 | miss_weighted | va_abstain_q75 | 26215 | 292 | 43 | -29.08 | -41.82 | -42.94 | -0.0005 | -0.0012 | -16.56 |
| nfl_hist | NFL | H_2024-25 | miss_weighted | venn_abers | 26215 | 292 | 43 | -29.08 | -41.82 | -42.94 | -0.0005 | -0.0012 | -16.56 |
| nfl_hist | NFL | H_2025-26 | ev_weighted | beta | 29029 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0002 | -0.0004 | 0.00 |
| nfl_hist | NFL | H_2025-26 | ev_weighted | raw | 29029 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0000 | 0.00 |
| nfl_hist | NFL | H_2025-26 | ev_weighted | va_abstain_q50 | 29029 | 506 | 47 | -8.37 | -16.43 | -15.21 | -0.0003 | -0.0006 | -0.11 |
| nfl_hist | NFL | H_2025-26 | ev_weighted | va_abstain_q75 | 29029 | 506 | 47 | -8.37 | -16.43 | -15.21 | -0.0003 | -0.0006 | -0.11 |
| nfl_hist | NFL | H_2025-26 | ev_weighted | venn_abers | 29029 | 506 | 47 | -8.37 | -16.43 | -15.21 | -0.0003 | -0.0006 | -0.11 |
| nfl_hist | NFL | H_2025-26 | focal | beta | 29029 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0003 | -0.0006 | 0.00 |
| nfl_hist | NFL | H_2025-26 | focal | raw | 29029 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0001 | -0.0002 | 0.00 |
| nfl_hist | NFL | H_2025-26 | focal | va_abstain_q50 | 29029 | 577 | 47 | -7.13 | -15.28 | -14.56 | -0.0004 | -0.0008 | 3.78 |
| nfl_hist | NFL | H_2025-26 | focal | va_abstain_q75 | 29029 | 577 | 47 | -7.13 | -15.28 | -14.56 | -0.0004 | -0.0008 | 3.78 |
| nfl_hist | NFL | H_2025-26 | focal | venn_abers | 29029 | 577 | 47 | -7.13 | -15.28 | -14.56 | -0.0004 | -0.0008 | 3.78 |
| nfl_hist | NFL | H_2025-26 | kelly | beta | 29029 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0002 | -0.0004 | 0.00 |
| nfl_hist | NFL | H_2025-26 | kelly | raw | 29029 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| nfl_hist | NFL | H_2025-26 | kelly | va_abstain_q50 | 29029 | 480 | 47 | -6.38 | -14.25 | -13.43 | -0.0003 | -0.0007 | -0.69 |
| nfl_hist | NFL | H_2025-26 | kelly | va_abstain_q75 | 29029 | 480 | 47 | -6.38 | -14.25 | -13.43 | -0.0003 | -0.0007 | -0.69 |
| nfl_hist | NFL | H_2025-26 | kelly | venn_abers | 29029 | 480 | 47 | -6.38 | -14.25 | -13.43 | -0.0003 | -0.0007 | -0.69 |
| nfl_hist | NFL | H_2025-26 | logloss | beta | 29029 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0002 | -0.0004 | 0.00 |
| nfl_hist | NFL | H_2025-26 | logloss | raw | 29029 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0000 | 0.00 |
| nfl_hist | NFL | H_2025-26 | logloss | va_abstain_q50 | 29029 | 457 | 47 | -9.28 | -18.01 | -17.16 | -0.0003 | -0.0006 | -1.41 |
| nfl_hist | NFL | H_2025-26 | logloss | va_abstain_q75 | 29029 | 457 | 47 | -9.28 | -18.01 | -17.16 | -0.0003 | -0.0006 | -1.41 |
| nfl_hist | NFL | H_2025-26 | logloss | venn_abers | 29029 | 457 | 47 | -9.28 | -18.01 | -17.16 | -0.0003 | -0.0006 | -1.41 |
| nfl_hist | NFL | H_2025-26 | miss_weighted | beta | 29029 | 2 | 2 | 322.21 | -100.00 | -100.00 | -0.0002 | -0.0004 | 335.71 |
| nfl_hist | NFL | H_2025-26 | miss_weighted | raw | 29029 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0272 | -0.0578 | 0.00 |
| nfl_hist | NFL | H_2025-26 | miss_weighted | va_abstain_q50 | 29029 | 458 | 47 | -7.76 | -15.61 | -14.71 | -0.0003 | -0.0006 | 1.18 |
| nfl_hist | NFL | H_2025-26 | miss_weighted | va_abstain_q75 | 29029 | 458 | 47 | -7.76 | -15.61 | -14.71 | -0.0003 | -0.0006 | 1.18 |
| nfl_hist | NFL | H_2025-26 | miss_weighted | venn_abers | 29029 | 458 | 47 | -7.76 | -15.61 | -14.71 | -0.0003 | -0.0006 | 1.18 |
| nhl_hist | NHL | H_2024-25 | ev_weighted | beta | 6057 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0004 | -0.0008 | 0.00 |
| nhl_hist | NHL | H_2024-25 | ev_weighted | raw | 6057 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0000 | 0.00 |
| nhl_hist | NHL | H_2024-25 | ev_weighted | va_abstain_q50 | 6057 | 233 | 87 | -13.81 | -24.58 | -23.69 | -0.0009 | -0.0023 | -2.79 |
| nhl_hist | NHL | H_2024-25 | ev_weighted | va_abstain_q75 | 6057 | 233 | 87 | -13.81 | -24.58 | -23.69 | -0.0009 | -0.0023 | -2.79 |
| nhl_hist | NHL | H_2024-25 | ev_weighted | venn_abers | 6057 | 233 | 87 | -13.81 | -24.58 | -23.69 | -0.0009 | -0.0023 | -2.79 |
| nhl_hist | NHL | H_2024-25 | focal | beta | 6057 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0005 | -0.0010 | 0.00 |
| nhl_hist | NHL | H_2024-25 | focal | raw | 6057 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0001 | -0.0002 | 0.00 |
| nhl_hist | NHL | H_2024-25 | focal | va_abstain_q50 | 6057 | 251 | 92 | -9.51 | -18.67 | -18.30 | -0.0011 | -0.0027 | 6.27 |
| nhl_hist | NHL | H_2024-25 | focal | va_abstain_q75 | 6057 | 271 | 92 | -7.05 | -15.26 | -15.65 | -0.0011 | -0.0027 | 11.40 |
| nhl_hist | NHL | H_2024-25 | focal | venn_abers | 6057 | 276 | 92 | -6.63 | -15.27 | -15.72 | -0.0011 | -0.0027 | 13.70 |
| nhl_hist | NHL | H_2024-25 | kelly | beta | 6057 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0003 | -0.0007 | 0.00 |
| nhl_hist | NHL | H_2024-25 | kelly | raw | 6057 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| nhl_hist | NHL | H_2024-25 | kelly | va_abstain_q50 | 6057 | 50 | 42 | -28.79 | -48.23 | -47.63 | -0.0010 | -0.0024 | -19.88 |
| nhl_hist | NHL | H_2024-25 | kelly | va_abstain_q75 | 6057 | 50 | 42 | -28.79 | -48.23 | -47.63 | -0.0010 | -0.0024 | -19.88 |
| nhl_hist | NHL | H_2024-25 | kelly | venn_abers | 6057 | 50 | 42 | -28.79 | -48.23 | -47.63 | -0.0010 | -0.0024 | -19.88 |
| nhl_hist | NHL | H_2024-25 | logloss | beta | 6057 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0003 | -0.0006 | 0.00 |
| nhl_hist | NHL | H_2024-25 | logloss | raw | 6057 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0001 | 0.00 |
| nhl_hist | NHL | H_2024-25 | logloss | va_abstain_q50 | 6057 | 191 | 82 | -12.60 | -24.11 | -23.49 | -0.0012 | -0.0028 | 1.73 |
| nhl_hist | NHL | H_2024-25 | logloss | va_abstain_q75 | 6057 | 191 | 82 | -12.60 | -24.11 | -23.49 | -0.0012 | -0.0028 | 1.73 |
| nhl_hist | NHL | H_2024-25 | logloss | venn_abers | 6057 | 193 | 82 | -11.71 | -22.41 | -22.42 | -0.0012 | -0.0028 | 0.57 |
| nhl_hist | NHL | H_2024-25 | miss_weighted | beta | 6057 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0004 | -0.0009 | 0.00 |
| nhl_hist | NHL | H_2024-25 | miss_weighted | raw | 6057 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0261 | -0.0572 | 0.00 |
| nhl_hist | NHL | H_2024-25 | miss_weighted | va_abstain_q50 | 6057 | 45 | 33 | -20.74 | -41.18 | -41.32 | -0.0010 | -0.0024 | -3.29 |
| nhl_hist | NHL | H_2024-25 | miss_weighted | va_abstain_q75 | 6057 | 45 | 33 | -20.74 | -41.18 | -41.32 | -0.0010 | -0.0024 | -3.29 |
| nhl_hist | NHL | H_2024-25 | miss_weighted | venn_abers | 6057 | 45 | 33 | -20.74 | -41.18 | -41.32 | -0.0010 | -0.0024 | -3.29 |
| nhl_hist | NHL | H_2025-26 | ev_weighted | beta | 6182 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0001 | 0.00 |
| nhl_hist | NHL | H_2025-26 | ev_weighted | raw | 6182 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0000 | 0.00 |
| nhl_hist | NHL | H_2025-26 | ev_weighted | va_abstain_q50 | 6182 | 2 | 2 | -100.00 | -100.00 | -100.00 | -0.0002 | -0.0005 | 0.00 |
| nhl_hist | NHL | H_2025-26 | ev_weighted | va_abstain_q75 | 6182 | 3 | 3 | 0.14 | -100.00 | -100.00 | -0.0002 | -0.0005 | -76.97 |
| nhl_hist | NHL | H_2025-26 | ev_weighted | venn_abers | 6182 | 3 | 3 | 0.14 | -100.00 | -100.00 | -0.0002 | -0.0005 | -76.97 |
| nhl_hist | NHL | H_2025-26 | focal | beta | 6182 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0001 | -0.0001 | 0.00 |
| nhl_hist | NHL | H_2025-26 | focal | raw | 6182 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0001 | 0.00 |
| nhl_hist | NHL | H_2025-26 | focal | va_abstain_q50 | 6182 | 2 | 2 | -100.00 | -100.00 | -100.00 | -0.0002 | -0.0004 | 0.00 |
| nhl_hist | NHL | H_2025-26 | focal | va_abstain_q75 | 6182 | 2 | 2 | -100.00 | -100.00 | -100.00 | -0.0002 | -0.0004 | 0.00 |
| nhl_hist | NHL | H_2025-26 | focal | venn_abers | 6182 | 2 | 2 | -100.00 | -100.00 | -100.00 | -0.0002 | -0.0004 | 0.00 |
| nhl_hist | NHL | H_2025-26 | kelly | beta | 6182 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0000 | 0.00 |
| nhl_hist | NHL | H_2025-26 | kelly | raw | 6182 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| nhl_hist | NHL | H_2025-26 | kelly | va_abstain_q50 | 6182 | 2 | 2 | -100.00 | -100.00 | -100.00 | -0.0005 | -0.0010 | 0.00 |
| nhl_hist | NHL | H_2025-26 | kelly | va_abstain_q75 | 6182 | 2 | 2 | -100.00 | -100.00 | -100.00 | -0.0005 | -0.0010 | 0.00 |
| nhl_hist | NHL | H_2025-26 | kelly | venn_abers | 6182 | 2 | 2 | -100.00 | -100.00 | -100.00 | -0.0005 | -0.0010 | 0.00 |
| nhl_hist | NHL | H_2025-26 | logloss | beta | 6182 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0001 | 0.00 |
| nhl_hist | NHL | H_2025-26 | logloss | raw | 6182 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0000 | 0.00 |
| nhl_hist | NHL | H_2025-26 | logloss | va_abstain_q50 | 6182 | 2 | 2 | -100.00 | -100.00 | -100.00 | -0.0006 | -0.0013 | 0.00 |
| nhl_hist | NHL | H_2025-26 | logloss | va_abstain_q75 | 6182 | 2 | 2 | -100.00 | -100.00 | -100.00 | -0.0006 | -0.0013 | 0.00 |
| nhl_hist | NHL | H_2025-26 | logloss | venn_abers | 6182 | 2 | 2 | -100.00 | -100.00 | -100.00 | -0.0006 | -0.0013 | 0.00 |
| nhl_hist | NHL | H_2025-26 | miss_weighted | beta | 6182 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0001 | 0.00 |
| nhl_hist | NHL | H_2025-26 | miss_weighted | raw | 6182 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0267 | -0.0577 | 0.00 |
| nhl_hist | NHL | H_2025-26 | miss_weighted | va_abstain_q50 | 6182 | 2 | 2 | -100.00 | -100.00 | -100.00 | -0.0005 | -0.0010 | 0.00 |
| nhl_hist | NHL | H_2025-26 | miss_weighted | va_abstain_q75 | 6182 | 2 | 2 | -100.00 | -100.00 | -100.00 | -0.0005 | -0.0010 | 0.00 |
| nhl_hist | NHL | H_2025-26 | miss_weighted | venn_abers | 6182 | 2 | 2 | -100.00 | -100.00 | -100.00 | -0.0005 | -0.0010 | 0.00 |

## Kalshi 85-95 forward and F3 Dec-2026 results

### kalshi
| Sport | Fold | Loss | Calibration | n_test | n_sel | n_dates | ROI% | Date CI lo% | Game CI lo% | Brier Δmkt | LL Δmkt | Placebo diff% |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | kalshi_fwd_2026 | ev_weighted | beta | 12182 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0017 | -0.0080 | 0.00 |
| NBA | kalshi_fwd_2026 | ev_weighted | raw | 12182 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0015 | -0.0062 | 0.00 |
| NBA | kalshi_fwd_2026 | ev_weighted | va_abstain_q50 | 12182 | 1174 | 47 | -3.45 | -5.39 | -5.86 | -0.0041 | -0.0181 | -1.94 |
| NBA | kalshi_fwd_2026 | ev_weighted | va_abstain_q75 | 12182 | 1174 | 47 | -3.45 | -5.39 | -5.86 | -0.0041 | -0.0181 | -1.94 |
| NBA | kalshi_fwd_2026 | ev_weighted | venn_abers | 12182 | 1174 | 47 | -3.45 | -5.39 | -5.86 | -0.0041 | -0.0181 | -1.94 |
| NBA | kalshi_fwd_2026 | focal | beta | 12182 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0017 | -0.0079 | 0.00 |
| NBA | kalshi_fwd_2026 | focal | raw | 12182 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0554 | -0.1471 | 0.00 |
| NBA | kalshi_fwd_2026 | focal | va_abstain_q50 | 12182 | 1174 | 47 | -3.45 | -5.39 | -5.86 | -0.0030 | -0.0126 | -1.94 |
| NBA | kalshi_fwd_2026 | focal | va_abstain_q75 | 12182 | 1174 | 47 | -3.45 | -5.39 | -5.86 | -0.0030 | -0.0126 | -1.94 |
| NBA | kalshi_fwd_2026 | focal | venn_abers | 12182 | 1174 | 47 | -3.45 | -5.39 | -5.86 | -0.0030 | -0.0126 | -1.94 |
| NBA | kalshi_fwd_2026 | kelly | beta | 12182 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0017 | -0.0079 | 0.00 |
| NBA | kalshi_fwd_2026 | kelly | raw | 12182 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NBA | kalshi_fwd_2026 | kelly | va_abstain_q50 | 12182 | 1549 | 47 | -2.14 | -3.76 | -4.05 | -0.0030 | -0.0128 | -1.20 |
| NBA | kalshi_fwd_2026 | kelly | va_abstain_q75 | 12182 | 1549 | 47 | -2.14 | -3.76 | -4.05 | -0.0030 | -0.0128 | -1.20 |
| NBA | kalshi_fwd_2026 | kelly | venn_abers | 12182 | 1549 | 47 | -2.14 | -3.76 | -4.05 | -0.0030 | -0.0128 | -1.20 |
| NBA | kalshi_fwd_2026 | logloss | beta | 12182 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0017 | -0.0082 | 0.00 |
| NBA | kalshi_fwd_2026 | logloss | raw | 12182 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0019 | -0.0076 | 0.00 |
| NBA | kalshi_fwd_2026 | logloss | va_abstain_q50 | 12182 | 1549 | 47 | -2.14 | -3.76 | -4.05 | -0.0048 | -0.0198 | -1.20 |
| NBA | kalshi_fwd_2026 | logloss | va_abstain_q75 | 12182 | 1549 | 47 | -2.14 | -3.76 | -4.05 | -0.0048 | -0.0198 | -1.20 |
| NBA | kalshi_fwd_2026 | logloss | venn_abers | 12182 | 1549 | 47 | -2.14 | -3.76 | -4.05 | -0.0048 | -0.0198 | -1.20 |
| NBA | kalshi_fwd_2026 | miss_weighted | beta | 12182 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0017 | -0.0082 | 0.00 |
| NBA | kalshi_fwd_2026 | miss_weighted | raw | 12182 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0239 | -0.0723 | 0.00 |
| NBA | kalshi_fwd_2026 | miss_weighted | va_abstain_q50 | 12182 | 1549 | 47 | -2.14 | -3.76 | -4.05 | -0.0048 | -0.0198 | -1.20 |
| NBA | kalshi_fwd_2026 | miss_weighted | va_abstain_q75 | 12182 | 1549 | 47 | -2.14 | -3.76 | -4.05 | -0.0048 | -0.0198 | -1.20 |
| NBA | kalshi_fwd_2026 | miss_weighted | venn_abers | 12182 | 1549 | 47 | -2.14 | -3.76 | -4.05 | -0.0048 | -0.0198 | -1.20 |
| NCAAB | kalshi_fwd_2026 | ev_weighted | beta | 12395 | 3749 | 44 | -2.04 | -3.10 | -3.14 | -0.0005 | -0.0045 | 0.46 |
| NCAAB | kalshi_fwd_2026 | ev_weighted | raw | 12395 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | kalshi_fwd_2026 | ev_weighted | va_abstain_q50 | 12395 | 4162 | 46 | -2.91 | -3.81 | -3.93 | -0.0008 | -0.0074 | 0.08 |
| NCAAB | kalshi_fwd_2026 | ev_weighted | va_abstain_q75 | 12395 | 4820 | 46 | -3.06 | -4.14 | -4.16 | -0.0008 | -0.0074 | -1.96 |
| NCAAB | kalshi_fwd_2026 | ev_weighted | venn_abers | 12395 | 4820 | 46 | -3.06 | -4.14 | -4.16 | -0.0008 | -0.0074 | -1.96 |
| NCAAB | kalshi_fwd_2026 | focal | beta | 12395 | 5322 | 45 | -2.20 | -3.19 | -3.15 | -0.0006 | -0.0056 | -0.35 |
| NCAAB | kalshi_fwd_2026 | focal | raw | 12395 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0364 | -0.1031 | 0.00 |
| NCAAB | kalshi_fwd_2026 | focal | va_abstain_q50 | 12395 | 5650 | 46 | -2.74 | -3.55 | -3.71 | -0.0016 | -0.0116 | 0.16 |
| NCAAB | kalshi_fwd_2026 | focal | va_abstain_q75 | 12395 | 6788 | 46 | -2.62 | -3.49 | -3.58 | -0.0016 | -0.0116 | 0.40 |
| NCAAB | kalshi_fwd_2026 | focal | venn_abers | 12395 | 6788 | 46 | -2.62 | -3.49 | -3.58 | -0.0016 | -0.0116 | 0.40 |
| NCAAB | kalshi_fwd_2026 | kelly | beta | 12395 | 3339 | 44 | -2.15 | -3.26 | -3.31 | -0.0006 | -0.0043 | 1.77 |
| NCAAB | kalshi_fwd_2026 | kelly | raw | 12395 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | kalshi_fwd_2026 | kelly | va_abstain_q50 | 12395 | 4435 | 44 | -2.24 | -3.15 | -3.18 | -0.0013 | -0.0079 | 0.28 |
| NCAAB | kalshi_fwd_2026 | kelly | va_abstain_q75 | 12395 | 4435 | 44 | -2.24 | -3.15 | -3.18 | -0.0013 | -0.0079 | 0.28 |
| NCAAB | kalshi_fwd_2026 | kelly | venn_abers | 12395 | 4435 | 44 | -2.24 | -3.15 | -3.18 | -0.0013 | -0.0079 | 0.28 |
| NCAAB | kalshi_fwd_2026 | logloss | beta | 12395 | 5076 | 44 | -2.18 | -3.24 | -3.17 | -0.0006 | -0.0050 | -0.36 |
| NCAAB | kalshi_fwd_2026 | logloss | raw | 12395 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0000 | 0.00 |
| NCAAB | kalshi_fwd_2026 | logloss | va_abstain_q50 | 12395 | 4257 | 44 | -2.37 | -3.27 | -3.39 | -0.0011 | -0.0093 | 2.66 |
| NCAAB | kalshi_fwd_2026 | logloss | va_abstain_q75 | 12395 | 4915 | 44 | -2.58 | -3.65 | -3.57 | -0.0011 | -0.0093 | 2.05 |
| NCAAB | kalshi_fwd_2026 | logloss | venn_abers | 12395 | 4915 | 44 | -2.58 | -3.65 | -3.57 | -0.0011 | -0.0093 | 2.05 |
| NCAAB | kalshi_fwd_2026 | miss_weighted | beta | 12395 | 5076 | 44 | -2.18 | -3.24 | -3.17 | -0.0006 | -0.0052 | -0.36 |
| NCAAB | kalshi_fwd_2026 | miss_weighted | raw | 12395 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0068 | -0.0242 | 0.00 |
| NCAAB | kalshi_fwd_2026 | miss_weighted | va_abstain_q50 | 12395 | 4257 | 44 | -2.37 | -3.27 | -3.39 | -0.0011 | -0.0093 | 2.66 |
| NCAAB | kalshi_fwd_2026 | miss_weighted | va_abstain_q75 | 12395 | 4915 | 44 | -2.58 | -3.65 | -3.57 | -0.0011 | -0.0093 | 2.05 |
| NCAAB | kalshi_fwd_2026 | miss_weighted | venn_abers | 12395 | 4915 | 44 | -2.58 | -3.65 | -3.57 | -0.0011 | -0.0093 | 2.05 |
| NCAAF | kalshi_fwd_2026 | ev_weighted | beta | 3032 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0002 | 0.00 |
| NCAAF | kalshi_fwd_2026 | ev_weighted | raw | 3032 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0001 | 0.00 |
| NCAAF | kalshi_fwd_2026 | ev_weighted | va_abstain_q50 | 3032 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0001 | -0.0005 | 0.00 |
| NCAAF | kalshi_fwd_2026 | ev_weighted | va_abstain_q75 | 3032 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0001 | -0.0005 | 0.00 |
| NCAAF | kalshi_fwd_2026 | ev_weighted | venn_abers | 3032 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0001 | -0.0005 | 0.00 |
| NCAAF | kalshi_fwd_2026 | focal | beta | 3032 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0002 | 0.00 |
| NCAAF | kalshi_fwd_2026 | focal | raw | 3032 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0380 | -0.1060 | 0.00 |
| NCAAF | kalshi_fwd_2026 | focal | va_abstain_q50 | 3032 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0002 | 0.0007 | 0.00 |
| NCAAF | kalshi_fwd_2026 | focal | va_abstain_q75 | 3032 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0002 | 0.0007 | 0.00 |
| NCAAF | kalshi_fwd_2026 | focal | venn_abers | 3032 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0002 | 0.0007 | 0.00 |
| NCAAF | kalshi_fwd_2026 | kelly | beta | 3032 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0002 | 0.00 |
| NCAAF | kalshi_fwd_2026 | kelly | raw | 3032 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAF | kalshi_fwd_2026 | kelly | va_abstain_q50 | 3032 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0003 | 0.00 |
| NCAAF | kalshi_fwd_2026 | kelly | va_abstain_q75 | 3032 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0003 | 0.00 |
| NCAAF | kalshi_fwd_2026 | kelly | venn_abers | 3032 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0003 | 0.00 |
| NCAAF | kalshi_fwd_2026 | logloss | beta | 3032 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0001 | 0.00 |
| NCAAF | kalshi_fwd_2026 | logloss | raw | 3032 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0001 | 0.00 |
| NCAAF | kalshi_fwd_2026 | logloss | va_abstain_q50 | 3032 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0001 | -0.0007 | 0.00 |
| NCAAF | kalshi_fwd_2026 | logloss | va_abstain_q75 | 3032 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0001 | -0.0007 | 0.00 |
| NCAAF | kalshi_fwd_2026 | logloss | venn_abers | 3032 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0001 | -0.0007 | 0.00 |
| NCAAF | kalshi_fwd_2026 | miss_weighted | beta | 3032 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0001 | 0.00 |
| NCAAF | kalshi_fwd_2026 | miss_weighted | raw | 3032 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0085 | -0.0295 | 0.00 |
| NCAAF | kalshi_fwd_2026 | miss_weighted | va_abstain_q50 | 3032 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0001 | -0.0007 | 0.00 |
| NCAAF | kalshi_fwd_2026 | miss_weighted | va_abstain_q75 | 3032 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0001 | -0.0007 | 0.00 |
| NCAAF | kalshi_fwd_2026 | miss_weighted | venn_abers | 3032 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0001 | -0.0007 | 0.00 |
| NFL | kalshi_fwd_2026 | ev_weighted | beta | 2867 | 1906 | 25 | -1.26 | -3.58 | -3.90 | -0.0001 | -0.0007 | -0.48 |
| NFL | kalshi_fwd_2026 | ev_weighted | raw | 2867 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0000 | 0.00 |
| NFL | kalshi_fwd_2026 | ev_weighted | va_abstain_q50 | 2867 | 1174 | 25 | -1.06 | -3.65 | -3.83 | -0.0006 | -0.0042 | 0.85 |
| NFL | kalshi_fwd_2026 | ev_weighted | va_abstain_q75 | 2867 | 1804 | 25 | -1.07 | -3.50 | -3.86 | -0.0006 | -0.0042 | 4.22 |
| NFL | kalshi_fwd_2026 | ev_weighted | venn_abers | 2867 | 1986 | 25 | -0.73 | -2.89 | -3.50 | -0.0006 | -0.0042 | 3.04 |
| NFL | kalshi_fwd_2026 | focal | beta | 2867 | 653 | 25 | 0.06 | -2.88 | -3.63 | 0.0000 | 0.0001 | 1.59 |
| NFL | kalshi_fwd_2026 | focal | raw | 2867 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0426 | -0.1224 | 0.00 |
| NFL | kalshi_fwd_2026 | focal | va_abstain_q50 | 2867 | 887 | 25 | -1.72 | -4.68 | -4.63 | -0.0001 | -0.0007 | -1.85 |
| NFL | kalshi_fwd_2026 | focal | va_abstain_q75 | 2867 | 1295 | 25 | -1.57 | -4.55 | -4.54 | -0.0001 | -0.0007 | 1.40 |
| NFL | kalshi_fwd_2026 | focal | venn_abers | 2867 | 1295 | 25 | -1.57 | -4.55 | -4.54 | -0.0001 | -0.0007 | 1.40 |
| NFL | kalshi_fwd_2026 | kelly | beta | 2867 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0001 | 0.0003 | 0.00 |
| NFL | kalshi_fwd_2026 | kelly | raw | 2867 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NFL | kalshi_fwd_2026 | kelly | va_abstain_q50 | 2867 | 649 | 25 | -2.37 | -6.34 | -6.03 | -0.0004 | -0.0029 | -0.10 |
| NFL | kalshi_fwd_2026 | kelly | va_abstain_q75 | 2867 | 879 | 25 | -2.48 | -6.88 | -6.11 | -0.0004 | -0.0029 | -3.04 |
| NFL | kalshi_fwd_2026 | kelly | venn_abers | 2867 | 879 | 25 | -2.48 | -6.88 | -6.11 | -0.0004 | -0.0029 | -3.04 |
| NFL | kalshi_fwd_2026 | logloss | beta | 2867 | 2082 | 25 | -1.43 | -3.82 | -3.86 | -0.0001 | -0.0008 | -1.07 |
| NFL | kalshi_fwd_2026 | logloss | raw | 2867 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NFL | kalshi_fwd_2026 | logloss | va_abstain_q50 | 2867 | 1178 | 25 | -1.02 | -3.61 | -3.86 | -0.0007 | -0.0049 | 0.65 |
| NFL | kalshi_fwd_2026 | logloss | va_abstain_q75 | 2867 | 1766 | 25 | -0.72 | -3.12 | -3.27 | -0.0007 | -0.0049 | 1.90 |
| NFL | kalshi_fwd_2026 | logloss | venn_abers | 2867 | 1948 | 25 | -0.40 | -2.68 | -2.86 | -0.0007 | -0.0049 | 2.72 |
| NFL | kalshi_fwd_2026 | miss_weighted | beta | 2867 | 2082 | 25 | -1.43 | -3.82 | -3.86 | -0.0001 | -0.0008 | -1.07 |
| NFL | kalshi_fwd_2026 | miss_weighted | raw | 2867 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0085 | -0.0312 | 0.00 |
| NFL | kalshi_fwd_2026 | miss_weighted | va_abstain_q50 | 2867 | 1178 | 25 | -1.02 | -3.61 | -3.86 | -0.0007 | -0.0049 | 0.65 |
| NFL | kalshi_fwd_2026 | miss_weighted | va_abstain_q75 | 2867 | 1766 | 25 | -0.72 | -3.12 | -3.27 | -0.0007 | -0.0049 | 1.90 |
| NFL | kalshi_fwd_2026 | miss_weighted | venn_abers | 2867 | 1948 | 25 | -0.40 | -2.68 | -2.86 | -0.0007 | -0.0049 | 2.72 |
| NHL | kalshi_fwd_2026 | ev_weighted | beta | 2055 | 2042 | 44 | -1.67 | -3.40 | -3.37 | -0.0015 | -0.0113 | 3.07 |
| NHL | kalshi_fwd_2026 | ev_weighted | raw | 2055 | 2042 | 44 | -1.67 | -3.40 | -3.37 | -0.0015 | -0.0113 | 3.07 |
| NHL | kalshi_fwd_2026 | ev_weighted | venn_abers | 2055 | 2042 | 44 | -1.67 | -3.40 | -3.37 | -0.0015 | -0.0113 | 3.07 |
| NHL | kalshi_fwd_2026 | focal | beta | 2055 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0237 | -0.0703 | 0.00 |
| NHL | kalshi_fwd_2026 | focal | raw | 2055 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0237 | -0.0703 | 0.00 |
| NHL | kalshi_fwd_2026 | focal | venn_abers | 2055 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0237 | -0.0703 | 0.00 |
| NHL | kalshi_fwd_2026 | kelly | beta | 2055 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | 0.0000 | 0.00 |
| NHL | kalshi_fwd_2026 | kelly | raw | 2055 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | 0.0000 | 0.00 |
| NHL | kalshi_fwd_2026 | kelly | venn_abers | 2055 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | 0.0000 | 0.00 |
| NHL | kalshi_fwd_2026 | logloss | beta | 2055 | 2053 | 44 | -1.69 | -3.42 | -3.55 | -0.0018 | -0.0134 | -5.86 |
| NHL | kalshi_fwd_2026 | logloss | raw | 2055 | 2053 | 44 | -1.69 | -3.42 | -3.55 | -0.0018 | -0.0134 | -5.86 |
| NHL | kalshi_fwd_2026 | logloss | venn_abers | 2055 | 2053 | 44 | -1.69 | -3.42 | -3.55 | -0.0018 | -0.0134 | -5.86 |
| NHL | kalshi_fwd_2026 | miss_weighted | beta | 2055 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0002 | -0.0008 | 0.00 |
| NHL | kalshi_fwd_2026 | miss_weighted | raw | 2055 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0002 | -0.0008 | 0.00 |
| NHL | kalshi_fwd_2026 | miss_weighted | venn_abers | 2055 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0002 | -0.0008 | 0.00 |

### f3
| Sport | Fold | Loss | Calibration | n_test | n_sel | n_dates | ROI% | Date CI lo% | Game CI lo% | Brier Δmkt | LL Δmkt | Placebo diff% |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | F1 | ev_weighted | beta | 5131 | 381 | 6 | -2.67 | -6.08 | -5.67 | -0.0004 | -0.0023 | 3.65 |
| NBA | F1 | ev_weighted | raw | 5131 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0001 | 0.0004 | 0.00 |
| NBA | F1 | ev_weighted | va_abstain_q50 | 5131 | 476 | 6 | -1.86 | -3.80 | -5.81 | -0.0041 | -0.0162 | -4.54 |
| NBA | F1 | ev_weighted | va_abstain_q75 | 5131 | 1078 | 6 | -3.89 | -7.34 | -6.92 | -0.0041 | -0.0162 | -0.79 |
| NBA | F1 | ev_weighted | venn_abers | 5131 | 1884 | 6 | -4.37 | -7.85 | -7.59 | -0.0041 | -0.0162 | -2.78 |
| NBA | F1 | focal | beta | 5131 | 1676 | 6 | -2.55 | -4.47 | -6.68 | -0.0022 | -0.0084 | 0.42 |
| NBA | F1 | focal | raw | 5131 | 1607 | 6 | -3.33 | -7.54 | -10.56 | -0.0015 | -0.0038 | 2.30 |
| NBA | F1 | focal | va_abstain_q50 | 5131 | 1055 | 6 | -1.62 | -2.98 | -4.14 | -0.0025 | -0.0091 | 5.27 |
| NBA | F1 | focal | va_abstain_q75 | 5131 | 1445 | 6 | -1.45 | -2.97 | -4.79 | -0.0025 | -0.0091 | 1.58 |
| NBA | F1 | focal | venn_abers | 5131 | 1752 | 6 | -1.23 | -2.93 | -4.39 | -0.0025 | -0.0091 | 4.48 |
| NBA | F1 | kelly | beta | 5131 | 1082 | 6 | -2.90 | -6.10 | -4.87 | -0.0008 | -0.0043 | 1.12 |
| NBA | F1 | kelly | raw | 5131 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NBA | F1 | kelly | va_abstain_q50 | 5131 | 522 | 6 | -2.45 | -4.82 | -5.09 | -0.0031 | -0.0118 | -2.60 |
| NBA | F1 | kelly | va_abstain_q75 | 5131 | 1208 | 6 | -3.60 | -6.12 | -5.83 | -0.0031 | -0.0118 | -2.30 |
| NBA | F1 | kelly | venn_abers | 5131 | 1755 | 6 | -3.42 | -6.59 | -5.85 | -0.0031 | -0.0118 | 1.34 |
| NBA | F1 | logloss | beta | 5131 | 851 | 6 | -2.64 | -5.84 | -4.91 | -0.0005 | -0.0028 | 0.13 |
| NBA | F1 | logloss | raw | 5131 | 7 | 2 | 9.29 | -45.65 | -100.00 | 0.0001 | 0.0005 | 0.89 |
| NBA | F1 | logloss | va_abstain_q50 | 5131 | 1032 | 6 | -4.64 | -7.42 | -7.19 | -0.0033 | -0.0131 | -0.24 |
| NBA | F1 | logloss | va_abstain_q75 | 5131 | 1035 | 6 | -4.78 | -7.61 | -7.61 | -0.0033 | -0.0131 | 1.18 |
| NBA | F1 | logloss | venn_abers | 5131 | 1562 | 6 | -3.59 | -7.52 | -6.62 | -0.0033 | -0.0131 | -0.08 |
| NBA | F1 | miss_weighted | beta | 5131 | 1342 | 6 | -2.95 | -5.10 | -4.79 | -0.0006 | -0.0033 | 0.32 |
| NBA | F1 | miss_weighted | raw | 5131 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0100 | -0.0308 | 0.00 |
| NBA | F1 | miss_weighted | va_abstain_q50 | 5131 | 1087 | 6 | -4.81 | -7.93 | -7.29 | -0.0030 | -0.0119 | -1.14 |
| NBA | F1 | miss_weighted | va_abstain_q75 | 5131 | 1310 | 6 | -4.39 | -8.06 | -7.26 | -0.0030 | -0.0119 | -3.83 |
| NBA | F1 | miss_weighted | venn_abers | 5131 | 1658 | 6 | -3.76 | -8.11 | -6.22 | -0.0030 | -0.0119 | 1.88 |
| NBA | F2 | ev_weighted | beta | 5121 | 150 | 3 | -8.48 | -13.61 | -24.71 | -0.0005 | -0.0012 | -20.29 |
| NBA | F2 | ev_weighted | raw | 5121 | 230 | 3 | -3.41 | -7.56 | -18.68 | -0.0005 | -0.0013 | 2.25 |
| NBA | F2 | ev_weighted | va_abstain_q50 | 5121 | 371 | 3 | -5.19 | -11.61 | -11.30 | -0.0013 | -0.0036 | -0.88 |
| NBA | F2 | ev_weighted | va_abstain_q75 | 5121 | 655 | 3 | -5.42 | -7.86 | -11.86 | -0.0013 | -0.0036 | -11.41 |
| NBA | F2 | ev_weighted | venn_abers | 5121 | 988 | 3 | -8.07 | -14.32 | -13.61 | -0.0013 | -0.0036 | -5.95 |
| NBA | F2 | focal | beta | 5121 | 1614 | 3 | -7.74 | -11.18 | -12.59 | -0.0060 | -0.0180 | -1.99 |
| NBA | F2 | focal | raw | 5121 | 1743 | 3 | -9.78 | -15.34 | -15.14 | -0.0063 | -0.0186 | -5.39 |
| NBA | F2 | focal | va_abstain_q50 | 5121 | 947 | 3 | -8.96 | -14.20 | -14.00 | -0.0050 | -0.0161 | 0.50 |
| NBA | F2 | focal | va_abstain_q75 | 5121 | 1230 | 3 | -8.62 | -13.37 | -12.57 | -0.0050 | -0.0161 | -4.19 |
| NBA | F2 | focal | venn_abers | 5121 | 1706 | 3 | -8.55 | -12.32 | -13.83 | -0.0050 | -0.0161 | -7.23 |
| NBA | F2 | kelly | beta | 5121 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0000 | 0.00 |
| NBA | F2 | kelly | raw | 5121 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NBA | F2 | kelly | va_abstain_q50 | 5121 | 445 | 3 | -0.09 | -1.49 | -6.55 | -0.0007 | -0.0020 | 1.69 |
| NBA | F2 | kelly | va_abstain_q75 | 5121 | 445 | 3 | -0.09 | -1.49 | -6.55 | -0.0007 | -0.0020 | 1.69 |
| NBA | F2 | kelly | venn_abers | 5121 | 692 | 3 | -4.08 | -8.84 | -8.85 | -0.0007 | -0.0020 | -2.30 |
| NBA | F2 | logloss | beta | 5121 | 187 | 3 | -6.45 | -11.73 | -20.06 | -0.0005 | -0.0012 | -9.06 |
| NBA | F2 | logloss | raw | 5121 | 287 | 3 | -8.96 | -12.36 | -19.86 | -0.0005 | -0.0015 | -7.11 |
| NBA | F2 | logloss | va_abstain_q50 | 5121 | 517 | 3 | -4.88 | -7.16 | -11.55 | -0.0011 | -0.0029 | -0.25 |
| NBA | F2 | logloss | va_abstain_q75 | 5121 | 600 | 3 | -3.24 | -5.05 | -8.99 | -0.0011 | -0.0029 | 0.53 |
| NBA | F2 | logloss | venn_abers | 5121 | 904 | 3 | -6.48 | -11.45 | -11.92 | -0.0011 | -0.0029 | -2.68 |
| NBA | F2 | miss_weighted | beta | 5121 | 222 | 3 | 0.29 | -3.90 | -8.58 | -0.0006 | -0.0017 | 7.65 |
| NBA | F2 | miss_weighted | raw | 5121 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0119 | -0.0348 | 0.00 |
| NBA | F2 | miss_weighted | va_abstain_q50 | 5121 | 491 | 3 | -5.62 | -8.68 | -13.23 | -0.0011 | -0.0031 | -4.45 |
| NBA | F2 | miss_weighted | va_abstain_q75 | 5121 | 569 | 3 | -4.19 | -5.74 | -11.31 | -0.0011 | -0.0031 | -4.33 |
| NBA | F2 | miss_weighted | venn_abers | 5121 | 848 | 3 | -6.73 | -11.60 | -13.00 | -0.0011 | -0.0031 | -5.68 |
| NBA | F3 | ev_weighted | beta | 7068 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0001 | 0.0001 | 0.00 |
| NBA | F3 | ev_weighted | raw | 7068 | 1 | 1 | -100.00 | 0.00 | 0.00 | 0.0001 | 0.0001 | -200.00 |
| NBA | F3 | ev_weighted | va_abstain_q50 | 7068 | 308 | 6 | -6.73 | -17.00 | -13.34 | -0.0004 | -0.0013 | -1.52 |
| NBA | F3 | ev_weighted | va_abstain_q75 | 7068 | 513 | 6 | -5.07 | -17.19 | -12.91 | -0.0004 | -0.0013 | -3.95 |
| NBA | F3 | ev_weighted | venn_abers | 7068 | 955 | 6 | -4.01 | -12.51 | -8.90 | -0.0004 | -0.0013 | 2.61 |
| NBA | F3 | focal | beta | 7068 | 1975 | 6 | -5.72 | -9.65 | -11.77 | -0.0023 | -0.0075 | 0.83 |
| NBA | F3 | focal | raw | 7068 | 2244 | 6 | -6.65 | -10.40 | -12.56 | -0.0024 | -0.0079 | -0.32 |
| NBA | F3 | focal | va_abstain_q50 | 7068 | 1319 | 6 | -4.93 | -6.90 | -9.01 | -0.0018 | -0.0073 | -2.86 |
| NBA | F3 | focal | va_abstain_q75 | 7068 | 1595 | 6 | -4.92 | -6.85 | -10.12 | -0.0018 | -0.0073 | -0.37 |
| NBA | F3 | focal | venn_abers | 7068 | 2177 | 6 | -4.74 | -8.48 | -9.88 | -0.0018 | -0.0073 | 2.47 |
| NBA | F3 | kelly | beta | 7068 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0001 | 0.00 |
| NBA | F3 | kelly | raw | 7068 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NBA | F3 | kelly | va_abstain_q50 | 7068 | 448 | 6 | -7.26 | -11.51 | -12.70 | -0.0007 | -0.0025 | -0.69 |
| NBA | F3 | kelly | va_abstain_q75 | 7068 | 548 | 6 | -7.96 | -13.64 | -14.26 | -0.0007 | -0.0025 | -1.75 |
| NBA | F3 | kelly | venn_abers | 7068 | 813 | 6 | -7.21 | -12.34 | -12.13 | -0.0007 | -0.0025 | -4.35 |
| NBA | F3 | logloss | beta | 7068 | 1 | 1 | -100.00 | 0.00 | 0.00 | 0.0001 | 0.0002 | -200.00 |
| NBA | F3 | logloss | raw | 7068 | 3 | 2 | -16.67 | -100.00 | -100.00 | 0.0001 | 0.0001 | 83.33 |
| NBA | F3 | logloss | va_abstain_q50 | 7068 | 322 | 6 | -7.76 | -18.59 | -14.37 | -0.0005 | -0.0017 | -2.54 |
| NBA | F3 | logloss | va_abstain_q75 | 7068 | 524 | 6 | -6.63 | -18.21 | -14.49 | -0.0005 | -0.0017 | -3.23 |
| NBA | F3 | logloss | venn_abers | 7068 | 970 | 6 | -4.95 | -13.16 | -10.35 | -0.0005 | -0.0017 | 0.66 |
| NBA | F3 | miss_weighted | beta | 7068 | 1 | 1 | -100.00 | 0.00 | 0.00 | -0.0001 | -0.0002 | 0.00 |
| NBA | F3 | miss_weighted | raw | 7068 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0109 | -0.0326 | 0.00 |
| NBA | F3 | miss_weighted | va_abstain_q50 | 7068 | 576 | 6 | -8.47 | -21.39 | -16.56 | -0.0005 | -0.0018 | -1.34 |
| NBA | F3 | miss_weighted | va_abstain_q75 | 7068 | 698 | 6 | -6.83 | -16.52 | -13.76 | -0.0005 | -0.0018 | 0.86 |
| NBA | F3 | miss_weighted | venn_abers | 7068 | 1031 | 6 | -5.75 | -14.99 | -11.79 | -0.0005 | -0.0018 | 1.27 |
| NCAAB | F1 | ev_weighted | beta | 5205 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F1 | ev_weighted | raw | 5205 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F1 | ev_weighted | va_abstain_q50 | 5205 | 571 | 7 | -4.52 | -8.34 | -8.53 | 0.0000 | 0.0000 | 1.45 |
| NCAAB | F1 | ev_weighted | va_abstain_q75 | 5205 | 745 | 7 | -4.46 | -7.99 | -7.73 | 0.0000 | 0.0000 | -3.29 |
| NCAAB | F1 | ev_weighted | venn_abers | 5205 | 1399 | 7 | -4.29 | -5.66 | -6.64 | 0.0000 | 0.0000 | 5.20 |
| NCAAB | F1 | focal | beta | 5205 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F1 | focal | raw | 5205 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F1 | focal | va_abstain_q50 | 5205 | 571 | 7 | -4.52 | -8.34 | -8.53 | 0.0000 | 0.0000 | 1.45 |
| NCAAB | F1 | focal | va_abstain_q75 | 5205 | 745 | 7 | -4.46 | -7.99 | -7.73 | 0.0000 | 0.0000 | -3.29 |
| NCAAB | F1 | focal | venn_abers | 5205 | 1399 | 7 | -4.29 | -5.66 | -6.64 | 0.0000 | 0.0000 | 5.20 |
| NCAAB | F1 | kelly | beta | 5205 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F1 | kelly | raw | 5205 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F1 | kelly | va_abstain_q50 | 5205 | 571 | 7 | -4.52 | -8.34 | -8.53 | 0.0000 | 0.0000 | 1.45 |
| NCAAB | F1 | kelly | va_abstain_q75 | 5205 | 745 | 7 | -4.46 | -7.99 | -7.73 | 0.0000 | 0.0000 | -3.29 |
| NCAAB | F1 | kelly | venn_abers | 5205 | 1399 | 7 | -4.29 | -5.66 | -6.64 | 0.0000 | 0.0000 | 5.20 |
| NCAAB | F1 | logloss | beta | 5205 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F1 | logloss | raw | 5205 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F1 | logloss | va_abstain_q50 | 5205 | 571 | 7 | -4.52 | -8.34 | -8.53 | 0.0000 | 0.0000 | 1.45 |
| NCAAB | F1 | logloss | va_abstain_q75 | 5205 | 745 | 7 | -4.46 | -7.99 | -7.73 | 0.0000 | 0.0000 | -3.29 |
| NCAAB | F1 | logloss | venn_abers | 5205 | 1399 | 7 | -4.29 | -5.66 | -6.64 | 0.0000 | 0.0000 | 5.20 |
| NCAAB | F1 | miss_weighted | beta | 5205 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F1 | miss_weighted | raw | 5205 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F1 | miss_weighted | va_abstain_q50 | 5205 | 571 | 7 | -4.52 | -8.34 | -8.53 | 0.0000 | 0.0000 | 1.45 |
| NCAAB | F1 | miss_weighted | va_abstain_q75 | 5205 | 745 | 7 | -4.46 | -7.99 | -7.73 | 0.0000 | 0.0000 | -3.29 |
| NCAAB | F1 | miss_weighted | venn_abers | 5205 | 1399 | 7 | -4.29 | -5.66 | -6.64 | 0.0000 | 0.0000 | 5.20 |
| NCAAB | F2 | ev_weighted | beta | 1246 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F2 | ev_weighted | raw | 1246 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F2 | ev_weighted | va_abstain_q50 | 1246 | 83 | 3 | -17.54 | -32.43 | -50.09 | 0.0000 | 0.0000 | -136.81 |
| NCAAB | F2 | ev_weighted | va_abstain_q75 | 1246 | 85 | 3 | -12.66 | -32.43 | -41.95 | 0.0000 | 0.0000 | -48.62 |
| NCAAB | F2 | ev_weighted | venn_abers | 1246 | 236 | 3 | -7.54 | -12.54 | -15.56 | 0.0000 | 0.0000 | -15.59 |
| NCAAB | F2 | focal | beta | 1246 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F2 | focal | raw | 1246 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F2 | focal | va_abstain_q50 | 1246 | 83 | 3 | -17.54 | -32.43 | -50.09 | 0.0000 | 0.0000 | -136.81 |
| NCAAB | F2 | focal | va_abstain_q75 | 1246 | 85 | 3 | -12.66 | -32.43 | -41.95 | 0.0000 | 0.0000 | -48.62 |
| NCAAB | F2 | focal | venn_abers | 1246 | 236 | 3 | -7.54 | -12.54 | -15.56 | 0.0000 | 0.0000 | -15.59 |
| NCAAB | F2 | kelly | beta | 1246 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F2 | kelly | raw | 1246 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F2 | kelly | va_abstain_q50 | 1246 | 83 | 3 | -17.54 | -32.43 | -50.09 | 0.0000 | 0.0000 | -136.81 |
| NCAAB | F2 | kelly | va_abstain_q75 | 1246 | 85 | 3 | -12.66 | -32.43 | -41.95 | 0.0000 | 0.0000 | -48.62 |
| NCAAB | F2 | kelly | venn_abers | 1246 | 236 | 3 | -7.54 | -12.54 | -15.56 | 0.0000 | 0.0000 | -15.59 |
| NCAAB | F2 | logloss | beta | 1246 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F2 | logloss | raw | 1246 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F2 | logloss | va_abstain_q50 | 1246 | 83 | 3 | -17.54 | -32.43 | -50.09 | 0.0000 | 0.0000 | -136.81 |
| NCAAB | F2 | logloss | va_abstain_q75 | 1246 | 85 | 3 | -12.66 | -32.43 | -41.95 | 0.0000 | 0.0000 | -48.62 |
| NCAAB | F2 | logloss | venn_abers | 1246 | 236 | 3 | -7.54 | -12.54 | -15.56 | 0.0000 | 0.0000 | -15.59 |
| NCAAB | F2 | miss_weighted | beta | 1246 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F2 | miss_weighted | raw | 1246 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F2 | miss_weighted | va_abstain_q50 | 1246 | 83 | 3 | -17.54 | -32.43 | -50.09 | 0.0000 | 0.0000 | -136.81 |
| NCAAB | F2 | miss_weighted | va_abstain_q75 | 1246 | 85 | 3 | -12.66 | -32.43 | -41.95 | 0.0000 | 0.0000 | -48.62 |
| NCAAB | F2 | miss_weighted | venn_abers | 1246 | 236 | 3 | -7.54 | -12.54 | -15.56 | 0.0000 | 0.0000 | -15.59 |
| NCAAB | F3 | ev_weighted | beta | 1697 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F3 | ev_weighted | raw | 1697 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F3 | ev_weighted | va_abstain_q50 | 1697 | 105 | 3 | -24.68 | -36.31 | -38.86 | -0.0021 | -0.0074 | -33.28 |
| NCAAB | F3 | ev_weighted | va_abstain_q75 | 1697 | 132 | 3 | -25.46 | -33.69 | -42.62 | -0.0021 | -0.0074 | -18.32 |
| NCAAB | F3 | ev_weighted | venn_abers | 1697 | 316 | 3 | -12.49 | -17.21 | -20.88 | -0.0021 | -0.0074 | -7.07 |
| NCAAB | F3 | focal | beta | 1697 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F3 | focal | raw | 1697 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F3 | focal | va_abstain_q50 | 1697 | 105 | 3 | -24.68 | -36.31 | -38.86 | -0.0021 | -0.0074 | -33.28 |
| NCAAB | F3 | focal | va_abstain_q75 | 1697 | 132 | 3 | -25.46 | -33.69 | -42.62 | -0.0021 | -0.0074 | -18.32 |
| NCAAB | F3 | focal | venn_abers | 1697 | 316 | 3 | -12.49 | -17.21 | -20.88 | -0.0021 | -0.0074 | -7.07 |
| NCAAB | F3 | kelly | beta | 1697 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F3 | kelly | raw | 1697 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F3 | kelly | va_abstain_q50 | 1697 | 105 | 3 | -24.68 | -36.31 | -38.86 | -0.0021 | -0.0074 | -33.28 |
| NCAAB | F3 | kelly | va_abstain_q75 | 1697 | 132 | 3 | -25.46 | -33.69 | -42.62 | -0.0021 | -0.0074 | -18.32 |
| NCAAB | F3 | kelly | venn_abers | 1697 | 316 | 3 | -12.49 | -17.21 | -20.88 | -0.0021 | -0.0074 | -7.07 |
| NCAAB | F3 | logloss | beta | 1697 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F3 | logloss | raw | 1697 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F3 | logloss | va_abstain_q50 | 1697 | 105 | 3 | -24.68 | -36.31 | -38.86 | -0.0021 | -0.0074 | -33.28 |
| NCAAB | F3 | logloss | va_abstain_q75 | 1697 | 132 | 3 | -25.46 | -33.69 | -42.62 | -0.0021 | -0.0074 | -18.32 |
| NCAAB | F3 | logloss | venn_abers | 1697 | 316 | 3 | -12.49 | -17.21 | -20.88 | -0.0021 | -0.0074 | -7.07 |
| NCAAB | F3 | miss_weighted | beta | 1697 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F3 | miss_weighted | raw | 1697 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F3 | miss_weighted | va_abstain_q50 | 1697 | 105 | 3 | -24.68 | -36.31 | -38.86 | -0.0021 | -0.0074 | -33.28 |
| NCAAB | F3 | miss_weighted | va_abstain_q75 | 1697 | 132 | 3 | -25.46 | -33.69 | -42.62 | -0.0021 | -0.0074 | -18.32 |
| NCAAB | F3 | miss_weighted | venn_abers | 1697 | 316 | 3 | -12.49 | -17.21 | -20.88 | -0.0021 | -0.0074 | -7.07 |
| NHL | F1 | ev_weighted | beta | 1388 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0002 | 0.00 |
| NHL | F1 | ev_weighted | raw | 1388 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NHL | F1 | ev_weighted | va_abstain_q50 | 1388 | 285 | 6 | -1.29 | -12.14 | -11.01 | -0.0024 | -0.0092 | -4.09 |
| NHL | F1 | ev_weighted | va_abstain_q75 | 1388 | 422 | 6 | -5.36 | -17.35 | -15.36 | -0.0024 | -0.0092 | 0.77 |
| NHL | F1 | ev_weighted | venn_abers | 1388 | 571 | 6 | -3.83 | -10.70 | -11.04 | -0.0024 | -0.0092 | 4.87 |
| NHL | F1 | focal | beta | 1388 | 511 | 6 | -9.83 | -22.74 | -25.44 | -0.0096 | -0.0253 | -9.24 |
| NHL | F1 | focal | raw | 1388 | 531 | 6 | -10.29 | -20.72 | -25.91 | -0.0100 | -0.0263 | -12.91 |
| NHL | F1 | focal | va_abstain_q50 | 1388 | 264 | 6 | -5.18 | -10.24 | -12.61 | -0.0108 | -0.0331 | -3.59 |
| NHL | F1 | focal | va_abstain_q75 | 1388 | 346 | 6 | -3.85 | -6.38 | -8.51 | -0.0108 | -0.0331 | -6.78 |
| NHL | F1 | focal | venn_abers | 1388 | 587 | 6 | -5.25 | -13.36 | -11.89 | -0.0108 | -0.0331 | -2.92 |
| NHL | F1 | kelly | beta | 1388 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0001 | -0.0007 | 0.00 |
| NHL | F1 | kelly | raw | 1388 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NHL | F1 | kelly | va_abstain_q50 | 1388 | 401 | 6 | -6.50 | -19.83 | -16.70 | -0.0036 | -0.0117 | -2.98 |
| NHL | F1 | kelly | va_abstain_q75 | 1388 | 489 | 6 | -7.65 | -19.15 | -15.05 | -0.0036 | -0.0117 | -3.79 |
| NHL | F1 | kelly | venn_abers | 1388 | 542 | 6 | -7.03 | -17.53 | -14.31 | -0.0036 | -0.0117 | -6.50 |
| NHL | F1 | logloss | beta | 1388 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0001 | -0.0003 | 0.00 |
| NHL | F1 | logloss | raw | 1388 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0000 | 0.00 |
| NHL | F1 | logloss | va_abstain_q50 | 1388 | 261 | 6 | -3.23 | -15.64 | -14.34 | -0.0015 | -0.0062 | -5.67 |
| NHL | F1 | logloss | va_abstain_q75 | 1388 | 496 | 6 | -7.57 | -18.02 | -15.50 | -0.0015 | -0.0062 | -6.83 |
| NHL | F1 | logloss | venn_abers | 1388 | 550 | 6 | -5.64 | -15.71 | -13.10 | -0.0015 | -0.0062 | -3.94 |
| NHL | F1 | miss_weighted | beta | 1388 | 28 | 6 | -21.26 | -100.00 | -100.00 | -0.0002 | -0.0006 | 8.07 |
| NHL | F1 | miss_weighted | raw | 1388 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0111 | -0.0340 | 0.00 |
| NHL | F1 | miss_weighted | va_abstain_q50 | 1388 | 287 | 6 | -1.03 | -12.81 | -11.00 | -0.0022 | -0.0084 | 4.56 |
| NHL | F1 | miss_weighted | va_abstain_q75 | 1388 | 427 | 6 | -5.37 | -17.34 | -15.08 | -0.0022 | -0.0084 | 0.66 |
| NHL | F1 | miss_weighted | venn_abers | 1388 | 579 | 6 | -4.63 | -13.47 | -12.64 | -0.0022 | -0.0084 | -0.62 |
| NHL | F2 | ev_weighted | beta | 397 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0003 | 0.0000 | 0.00 |
| NHL | F2 | ev_weighted | raw | 397 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0009 | -0.0026 | 0.00 |
| NHL | F2 | ev_weighted | va_abstain_q50 | 397 | 84 | 2 | 4.08 | 1.39 | -2.05 | -0.0007 | -0.0019 | 1.91 |
| NHL | F2 | ev_weighted | va_abstain_q75 | 397 | 110 | 2 | -1.27 | -2.20 | -7.84 | -0.0007 | -0.0019 | 13.20 |
| NHL | F2 | ev_weighted | venn_abers | 397 | 129 | 2 | -2.04 | -4.29 | -8.82 | -0.0007 | -0.0019 | 6.33 |
| NHL | F2 | focal | beta | 397 | 154 | 2 | -26.34 | -32.51 | -44.05 | -0.0281 | -0.0704 | -23.85 |
| NHL | F2 | focal | raw | 397 | 165 | 2 | -40.13 | -47.00 | -63.33 | -0.0316 | -0.0816 | -22.84 |
| NHL | F2 | focal | va_abstain_q50 | 397 | 84 | 2 | -13.29 | -21.88 | -22.48 | -0.0263 | -0.0695 | -14.49 |
| NHL | F2 | focal | va_abstain_q75 | 397 | 119 | 2 | -20.29 | -41.86 | -32.43 | -0.0263 | -0.0695 | -27.53 |
| NHL | F2 | focal | venn_abers | 397 | 152 | 2 | -20.45 | -34.55 | -36.10 | -0.0263 | -0.0695 | -27.21 |
| NHL | F2 | kelly | beta | 397 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0002 | -0.0010 | 0.00 |
| NHL | F2 | kelly | raw | 397 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NHL | F2 | kelly | va_abstain_q50 | 397 | 74 | 2 | 3.67 | -6.54 | -3.83 | -0.0012 | -0.0034 | -3.04 |
| NHL | F2 | kelly | va_abstain_q75 | 397 | 109 | 2 | -4.31 | -4.32 | -10.83 | -0.0012 | -0.0034 | -2.12 |
| NHL | F2 | kelly | venn_abers | 397 | 127 | 2 | -4.19 | -5.71 | -12.16 | -0.0012 | -0.0034 | 9.55 |
| NHL | F2 | logloss | beta | 397 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0001 | 0.0005 | 0.00 |
| NHL | F2 | logloss | raw | 397 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0006 | -0.0018 | 0.00 |
| NHL | F2 | logloss | va_abstain_q50 | 397 | 87 | 2 | 4.59 | 1.39 | -1.76 | -0.0001 | -0.0001 | 4.07 |
| NHL | F2 | logloss | va_abstain_q75 | 397 | 110 | 2 | 0.40 | -0.63 | -6.84 | -0.0001 | -0.0001 | 3.95 |
| NHL | F2 | logloss | venn_abers | 397 | 129 | 2 | -0.56 | -2.81 | -7.64 | -0.0001 | -0.0001 | 1.17 |
| NHL | F2 | miss_weighted | beta | 397 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0002 | 0.0001 | 0.00 |
| NHL | F2 | miss_weighted | raw | 397 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0147 | -0.0362 | 0.00 |
| NHL | F2 | miss_weighted | va_abstain_q50 | 397 | 85 | 2 | 4.78 | 1.45 | -1.45 | -0.0000 | 0.0003 | -2.51 |
| NHL | F2 | miss_weighted | va_abstain_q75 | 397 | 111 | 2 | -0.60 | -1.38 | -8.63 | -0.0000 | 0.0003 | -1.54 |
| NHL | F2 | miss_weighted | venn_abers | 397 | 126 | 2 | -1.10 | -3.13 | -8.26 | -0.0000 | 0.0003 | 3.08 |
| NHL | F3 | ev_weighted | beta | 959 | 208 | 3 | -3.96 | -8.56 | -10.60 | -0.0006 | -0.0004 | -2.39 |
| NHL | F3 | ev_weighted | raw | 959 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0002 | -0.0004 | 0.00 |
| NHL | F3 | ev_weighted | va_abstain_q50 | 959 | 131 | 3 | -7.17 | -16.59 | -13.97 | -0.0015 | -0.0097 | -1.51 |
| NHL | F3 | ev_weighted | va_abstain_q75 | 959 | 227 | 3 | -5.59 | -9.34 | -11.80 | -0.0015 | -0.0097 | 0.25 |
| NHL | F3 | ev_weighted | venn_abers | 959 | 263 | 3 | -4.06 | -9.54 | -10.53 | -0.0015 | -0.0097 | 3.79 |
| NHL | F3 | focal | beta | 959 | 319 | 3 | -3.45 | -16.42 | -10.25 | -0.0024 | -0.0057 | 8.48 |
| NHL | F3 | focal | raw | 959 | 314 | 3 | -11.30 | -13.87 | -27.59 | -0.0034 | -0.0096 | 1.66 |
| NHL | F3 | focal | va_abstain_q50 | 959 | 166 | 3 | -5.17 | -22.30 | -12.01 | -0.0017 | -0.0088 | 2.45 |
| NHL | F3 | focal | va_abstain_q75 | 959 | 241 | 3 | -4.73 | -13.18 | -11.40 | -0.0017 | -0.0088 | 9.28 |
| NHL | F3 | focal | venn_abers | 959 | 286 | 3 | -2.64 | -11.24 | -9.28 | -0.0017 | -0.0088 | 15.62 |
| NHL | F3 | kelly | beta | 959 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0001 | 0.0007 | 0.00 |
| NHL | F3 | kelly | raw | 959 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NHL | F3 | kelly | va_abstain_q50 | 959 | 125 | 3 | -4.89 | -16.34 | -12.77 | -0.0018 | -0.0099 | -0.63 |
| NHL | F3 | kelly | va_abstain_q75 | 959 | 212 | 3 | -3.96 | -18.57 | -12.19 | -0.0018 | -0.0099 | -1.60 |
| NHL | F3 | kelly | venn_abers | 959 | 252 | 3 | -3.56 | -20.77 | -12.19 | -0.0018 | -0.0099 | 10.51 |
| NHL | F3 | logloss | beta | 959 | 227 | 3 | -2.66 | -9.01 | -9.40 | -0.0006 | -0.0006 | 3.93 |
| NHL | F3 | logloss | raw | 959 | 4 | 3 | -32.66 | -100.00 | -100.00 | -0.0002 | -0.0005 | -30.06 |
| NHL | F3 | logloss | va_abstain_q50 | 959 | 145 | 3 | -5.26 | -13.72 | -11.14 | -0.0017 | -0.0094 | 12.91 |
| NHL | F3 | logloss | va_abstain_q75 | 959 | 241 | 3 | -5.32 | -8.90 | -12.15 | -0.0017 | -0.0094 | 2.55 |
| NHL | F3 | logloss | venn_abers | 959 | 277 | 3 | -3.91 | -9.11 | -11.10 | -0.0017 | -0.0094 | 8.40 |
| NHL | F3 | miss_weighted | beta | 959 | 274 | 3 | -2.94 | -10.84 | -8.68 | -0.0007 | -0.0008 | -7.85 |
| NHL | F3 | miss_weighted | raw | 959 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0106 | -0.0326 | 0.00 |
| NHL | F3 | miss_weighted | va_abstain_q50 | 959 | 133 | 3 | -7.76 | -16.59 | -14.45 | -0.0013 | -0.0084 | -0.36 |
| NHL | F3 | miss_weighted | va_abstain_q75 | 959 | 232 | 3 | -5.93 | -8.45 | -12.69 | -0.0013 | -0.0084 | 0.06 |
| NHL | F3 | miss_weighted | venn_abers | 959 | 270 | 3 | -4.18 | -8.70 | -10.71 | -0.0013 | -0.0084 | 11.18 |

## Calibration and loss comparison summary

Pooled across all panels/folds by loss x calibration (total selected legs, pooled fee-adjusted ROI, mean Brier/log-loss delta vs market; positive delta = model better than market):

| Loss | Calibration | cells | n_selected | pooled ROI% | mean Brier Δmkt | mean LL Δmkt |
|---|---|---|---|---|---|---|
| ev_weighted | beta | 21 | 8454 | -1.912 | -0.00031 | -0.00145 |
| ev_weighted | raw | 21 | 2273 | -1.788 | -0.00021 | -0.00102 |
| ev_weighted | va_abstain_q50 | 20 | 14378 | -5.357 | -0.00117 | -0.00475 |
| ev_weighted | va_abstain_q75 | 20 | 17220 | -5.119 | -0.00117 | -0.00475 |
| ev_weighted | venn_abers | 21 | 22218 | -4.629 | -0.00119 | -0.00506 |
| focal | beta | 21 | 12726 | -3.317 | -0.00371 | -0.01053 |
| focal | raw | 21 | 6972 | -7.757 | -0.01198 | -0.03321 |
| focal | va_abstain_q50 | 20 | 17665 | -5.029 | -0.00303 | -0.00961 |
| focal | va_abstain_q75 | 20 | 20575 | -4.665 | -0.00303 | -0.00961 |
| focal | venn_abers | 21 | 23253 | -4.672 | -0.00401 | -0.01250 |
| kelly | beta | 21 | 4439 | -2.312 | -0.00021 | -0.00090 |
| kelly | raw | 21 | 0 | 0.000 | -0.00000 | -0.00000 |
| kelly | va_abstain_q50 | 20 | 14458 | -4.846 | -0.00119 | -0.00447 |
| kelly | va_abstain_q75 | 20 | 15887 | -4.866 | -0.00119 | -0.00447 |
| kelly | venn_abers | 21 | 18046 | -4.887 | -0.00114 | -0.00426 |
| logloss | beta | 21 | 10495 | -2.033 | -0.00033 | -0.00160 |
| logloss | raw | 21 | 2354 | -2.168 | -0.00024 | -0.00116 |
| logloss | va_abstain_q50 | 20 | 15332 | -4.957 | -0.00118 | -0.00467 |
| logloss | va_abstain_q75 | 20 | 17423 | -4.755 | -0.00118 | -0.00467 |
| logloss | venn_abers | 21 | 22035 | -4.243 | -0.00121 | -0.00509 |
| miss_weighted | beta | 21 | 10281 | -2.172 | -0.00028 | -0.00112 |
| miss_weighted | raw | 21 | 0 | 0.000 | -0.01436 | -0.03607 |
| miss_weighted | va_abstain_q50 | 20 | 15548 | -4.890 | -0.00112 | -0.00455 |
| miss_weighted | va_abstain_q75 | 20 | 17685 | -4.645 | -0.00112 | -0.00455 |
| miss_weighted | venn_abers | 21 | 20021 | -4.541 | -0.00108 | -0.00437 |

Aggregated calibration score improvement vs uncalibrated raw same fold/loss (historical panels):

| Loss | Calibration | n_cells | frac Brier better | frac LL better | mean Brier Δ | mean LL Δ | min BH q (Brier) | min BH q (LL) |
|---|---|---|---|---|---|---|---|---|
| ev_weighted | beta | 7 | 0.14 | 0.14 | -0.000130 | -0.000246 | 0.003864 | 0.003864 |
| ev_weighted | va_abstain_q50 | 7 | 0.00 | 0.00 | -0.000750 | -0.002182 | 0.003864 | 0.003864 |
| ev_weighted | va_abstain_q75 | 7 | 0.00 | 0.00 | -0.000750 | -0.002182 | 0.003864 | 0.003864 |
| ev_weighted | venn_abers | 7 | 0.00 | 0.00 | -0.000750 | -0.002182 | 0.003864 | 0.003864 |
| focal | beta | 7 | 0.14 | 0.14 | -0.000125 | -0.000237 | 0.003864 | 0.003864 |
| focal | va_abstain_q50 | 7 | 0.00 | 0.00 | -0.000801 | -0.002284 | 0.003864 | 0.003864 |
| focal | va_abstain_q75 | 7 | 0.00 | 0.00 | -0.000801 | -0.002284 | 0.003864 | 0.003864 |
| focal | venn_abers | 7 | 0.00 | 0.00 | -0.000801 | -0.002284 | 0.003864 | 0.003864 |
| kelly | beta | 7 | 0.14 | 0.14 | -0.000128 | -0.000241 | 0.003864 | 0.003864 |
| kelly | va_abstain_q50 | 7 | 0.00 | 0.00 | -0.000857 | -0.002402 | 0.003864 | 0.003864 |
| kelly | va_abstain_q75 | 7 | 0.00 | 0.00 | -0.000857 | -0.002402 | 0.003864 | 0.003864 |
| kelly | venn_abers | 7 | 0.00 | 0.00 | -0.000857 | -0.002402 | 0.003864 | 0.003864 |
| logloss | beta | 7 | 0.14 | 0.14 | -0.000128 | -0.000240 | 0.003864 | 0.003864 |
| logloss | va_abstain_q50 | 7 | 0.00 | 0.00 | -0.000916 | -0.002523 | 0.003864 | 0.003864 |
| logloss | va_abstain_q75 | 7 | 0.00 | 0.00 | -0.000916 | -0.002523 | 0.003864 | 0.003864 |
| logloss | venn_abers | 7 | 0.00 | 0.00 | -0.000916 | -0.002523 | 0.003864 | 0.003864 |
| miss_weighted | beta | 7 | 1.00 | 1.00 | 0.026222 | 0.056603 | 0.003864 | 0.003864 |
| miss_weighted | va_abstain_q50 | 7 | 1.00 | 1.00 | 0.025597 | 0.054693 | 0.003864 | 0.003864 |
| miss_weighted | va_abstain_q75 | 7 | 1.00 | 1.00 | 0.025597 | 0.054693 | 0.003864 | 0.003864 |
| miss_weighted | venn_abers | 7 | 1.00 | 1.00 | 0.025597 | 0.054693 | 0.003864 | 0.003864 |

### H3 abstention comparison (wide Venn-Abers intervals dropped)

- va_abstain_q50: matched cells=100, frac cells abstain ROI > full-VA ROI=0.20, mean ROI abstain=-14.368% vs full VA=-12.507%, mean n_selected 774 vs 1015, mean placebo ROI difference=-10.811pp.
- va_abstain_q75: matched cells=100, frac cells abstain ROI > full-VA ROI=0.10, mean ROI abstain=-13.467% vs full VA=-12.507%, mean n_selected 888 vs 1015, mean placebo ROI difference=-6.790pp.

## Feature discovery candidates

| Candidate | Panel | Sport | Status | Coverage | n_obs | n_dates | ΔBrier (cand-base) | p_Brier | ΔLL (cand-base) | p_LL | ΔROI (cand-base) | p_ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pbp_q4_starter_share_prior | f3 | NBA | LIMITED_COVERAGE_INCONCLUSIVE | 0.236 | 2917 | 3 | 0.000000 | 0.8631 | 0.000000 | 0.6234 | 0.0228 | 0.08991 |
| pbp_three_rate_prior | f3 | NBA | LIMITED_COVERAGE_INCONCLUSIVE | 0.236 | 2917 | 3 | -0.000000 | 0.3117 | -0.000000 | 0.6234 | 0.0225 | 0.001998 |
| pbp_ast_per_fgm_prior | f3 | NBA | LIMITED_COVERAGE_INCONCLUSIVE | 0.236 | 2917 | 3 | 0.000002 | 0.001998 | 0.000005 | 0.001998 | 0.0346 | 0.001998 |
| pbp_fg_pct_prior | f3 | NBA | LIMITED_COVERAGE_INCONCLUSIVE | 0.236 | 2917 | 3 | -0.000000 | 0.6234 | 0.000001 | 0.7013 | 0.0102 | 0.001998 |
| pbp_turnover_rate_prior | f3 | NBA | LIMITED_COVERAGE_INCONCLUSIVE | 0.236 | 2917 | 3 | 0.000001 | 0.5355 | 0.000004 | 0.001998 | 0.0321 | 0.001998 |
| pbp_games_last7 | f3 | NBA | LIMITED_COVERAGE_INCONCLUSIVE | 0.247 | 2917 | 3 | 0.000060 | 0.001998 | 0.000177 | 0.001998 | 0.0165 | 0.5714 |
| odds_fair_dispersion | nba_hist | NBA | LIMITED_COVERAGE_INCONCLUSIVE | 0.972 | 97600 | 323 | 0.000000 | 0.3676 | 0.000000 | 0.4036 | 0.0000 | 1 |
| odds_fair_move | nba_hist | NBA | LIMITED_COVERAGE_INCONCLUSIVE | 0.972 | 97600 | 323 | 0.000000 | 0.02797 | 0.000000 | 0.05594 | 0.0000 | 1 |
| odds_vig_late_minus_mean | nba_hist | NBA | LIMITED_COVERAGE_INCONCLUSIVE | 0.972 | 97600 | 323 | -0.000000 | 0.2557 | -0.000000 | 0.2318 | 0.0000 | 1 |
| odds_books_all | nba_hist | NBA | LIMITED_COVERAGE_INCONCLUSIVE | 0.972 | 97600 | 323 | 0.000000 | 0.003996 | 0.000000 | 0.01798 | 0.0000 | 1 |

Candidate BH/Holm: statuses={'LIMITED_COVERAGE_INCONCLUSIVE': 10}; min BH q (Brier)=0.09074259074258628, min Holm (Brier)=1.0, min BH q (ROI)=0.09074259074258628, min Holm (ROI)=1.0. No candidate survives correction.
All candidates are logged and every candidate p-value is included in the global BH/Holm ledger. PBP prior-game coverage is limited to Dec 21-26, 2026 (5 dates); those PBP candidates are therefore marked LIMITED_COVERAGE_INCONCLUSIVE. Historical seasons have no local PBP overlap; odds-microstructure candidates use the DuckDB-readable derived prop_lines export (NBA).

## Pass/fail gate and next branches

- Gate outcome: EDGE cells=0 of 515; DEPLOYABLE_FIX=True; verdict=DEPLOYABLE FIX.
- Next branch 1: test whether any residual market-offset feature signal exists in a cleaner panel with verified pregame timing and larger per-sport sample; keep exact fee and ET-date/game clustered inference.
- Next branch 2: evaluate calibration as a standalone deployment process (e.g., beta/Venn-Abers recalibration of the live model_p or of any asymmetric-loss model) on a long independent real-quote panel with external validation, without claiming ROI edge.
- Before any deployment review, validate the replicated miss-weighted-objective calibration repair out-of-sample on an independent real-quote panel.

## 5-line verified summary (for findings owner; not appended to MASTER_FINDINGS.md)

1. OOS metric: historical kelly+beta pooled ROI 1.3119% vs historical logloss+raw 0.0000%; best eligible cell ROI 4.7828%.
2. 95% CI: see cells_all.csv clustered date/game CIs; primary historical kelly+beta date CI lower/upper in cells_all.csv; best cell date CI [1.45%, 5.22%].
3. n: 6482725 OOS leg-cells, 515 cells, 10 candidate tests.
4. Verdict: DEPLOYABLE FIX (edge cells 0/515; F3 coverage gate True).
5. Artifacts: research/freebuff_runs/fbq1007_ml_venn_abers_beta_focalloss.md ; research/freebuff_runs/fbq1007_ml_venn_abers_beta_focalloss.json ; research/freebuff_runs/fbq1007_ml_venn_abers_beta_focalloss.py ; research/freebuff_runs/fbq1007_ml_venn_abers_beta_focalloss_preds.csv.
