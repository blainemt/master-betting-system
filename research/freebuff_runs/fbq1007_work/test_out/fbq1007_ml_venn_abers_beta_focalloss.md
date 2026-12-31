# FBQ-1007: Venn-Abers and beta calibration under focal, fee-EV and Kelly losses

Generated: 2026-12-31T08:04:06.934665+00:00. Research only; no bets, no trading APIs, no live changes, no SQLite writes, no maker-ROI claim, no synthetic-ask ROI claim.

## Verdict and strongest counterargument

- **Verdict: NO EDGE** (confidence: moderate-high).
- **Strongest counterargument first:** Decision-focused losses are noisier and can increase overconfidence; calibration maps fitted on small samples drift; post-hoc calibration cannot create missing information, and the market ask already embeds vig plus the builder's selection bias.
- Primary pre-registered contrast (historical kelly+beta vs historical logloss+raw): pooled selected-leg ROI 0.0000% (n_sel=0) vs -10.1038% (n_sel=272).
- Cells tested: 295; edge cells: 0; candidate tests: 6. F3 coverage gate (15+ dates, 23k+ legs): True.
- Why no EDGE: the market offset (real-vig fair / Kalshi mid) already prices the residual features; exact taker fees plus the vig/spread cost must be overcome, and no tested cell clears the joint gate (positive ROI, both clustered CI lower bounds >0, BH and Holm q<=0.05, n>=50 over >=15 ET dates, consistent fold direction, beats market Brier/log-loss and price-matched placebo).

## Data, coverage and guardrails

- **nba_hist:** n=147179 rows, seasons=['2023-24', '2024-25', '2025-26'], ET dates=476, games=1297, price_source=['consensus_main'], mean(ask-fair)=0.0342 (real vig verified), features=21 f_* columns. Excludes translated_main_fair.
- **nfl_hist:** n=78717 rows, seasons=['2023-24', '2024-25', '2025-26'], ET dates=145, games=561, price_source=['book_contract'], mean(ask-fair)=0.0323 (real vig verified), features=19 f_* columns. Excludes translated_main_fair.
- **nhl_hist:** n=19826 rows, seasons=['2023-24', '2024-25', '2025-26'], ET dates=291, games=293, price_source=['book_contract'], mean(ask-fair)=0.0327 (real vig verified), features=18 f_* columns. Excludes translated_main_fair.
- **ncaab_hist:** n=68260 rows, seasons=['2024-25', '2025-26'], ET dates=298, games=11511, price_source=['book_game_contract'], mean(ask-fair)=0.0256 (real vig verified), features=11 f_* columns. Excludes translated_main_fair.
- **Kalshi 85-95 legs:** n=42727 rows, ET dates=231 (2025-11-03..2026-12-26), sports={'NCAAB': 14100, 'NBA': 12931, 'NCAAF': 7918, 'NFL': 5632, 'NHL': 2146}; real bid/ask, spread<=0.05, mid=(bid+ask)/2; 2026-11-28/29 held out.
- **F3 Dec-2026:** n=35145 rows / 20 ET dates (2026-12-03..2026-12-27), 17885 tickers, 35145 ticker-side legs, sports={'NBA': 20217, 'NCAAB': 11150, 'NHL': 3778}; source=research/freebuff_runs/fbq945_work/f3_dec2026_legs.parquet + fbq984 f3_panel (full Dec-2026 quote_time_log joined to forward_tracker/results.jsonl, ET slate dates); coverage gate=True.
- **Fees:** exact ceil taker fee = ceil(0.07*p*(1-p)*100)/100 per contract on ask; spread<=0.05 enforced; DNP/void not recorded in fs_parlay_legs (reported limitation; hit 0/1 as recorded).
- **ET dates:** fs `date` is ET slate date; Kalshi `date` is ET; F3 `et_date` already converted from UTC game_start to America/New_York ET; no UTC `[:10]` joins. Holdout Nov 28-29, 2026 excluded from all panels.
- **No synthetic ROI:** translated_main_fair rows are excluded from every panel and every ROI/EDGE claim. No maker-ROI or SGP-product claim.

## Method

- **Market-offset model:** logit(p) = logit(p_market) + intercept + X beta, fit per sport/fold with identical base f_* features per sport (coverage>=0.20, non-constant; standardized on train, missing imputed with train mean). Kalshi panel has no f_* features (market-only offset, intercept); F3 panel uses base feature logit(model_p)-logit(mid).
- **Losses compared:** log-loss, focal (gamma=2), asymmetric miss-weighted (miss weight 2.0), fee-adjusted EV-weighted log-loss (weights=clip(|p_market-ask-fee|,0,0.10)), fractional-Kelly expected log-growth (kappa=0.25, stake clip [0,0.25]).
- **H2 calibration (cross-fit on chronological inner folds only):** inner date blocks (K=4); OOF model predictions on later blocks fit beta calibration (incomplete-beta monotone map) and Venn-Abers (10 chronological quantile bins; pA bin hit rate; 95% Wilson interval width). Calibration maps applied to outer test fold only.
- **H3 abstention:** va_abstain_q50 / va_abstain_q75 keep only legs whose calibration-bin interval width is <= median / 75th percentile of calibration bin widths (wide intervals abstained). Price-matched placebo draws equal-count unselected legs matched on (ET date, 0.02 ask bin).
- **Bootstrap:** 1000-resample clustered bootstrap 95% CI by ET date and by game; one-sided p for ROI>0; paired date bootstrap for Brier/log-loss deltas and placebo ROI difference. BH and Holm corrections across all tested cells and every feature-discovery candidate test.

## Historical season walk-forward results

| Panel | Sport | Fold | Loss | Calibration | n_test | n_sel | n_dates | ROI% | Date CI lo% | Game CI lo% | Brier Δmkt | LL Δmkt | Placebo diff% |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| nhl_hist | NHL | H_2024-25 | ev_weighted | beta | 1500 | 361 | 91 | -6.59 | -17.62 | -18.27 | -0.0015 | -0.0032 | 2.79 |
| nhl_hist | NHL | H_2024-25 | ev_weighted | raw | 1500 | 168 | 49 | -12.10 | -20.16 | -20.38 | -0.0004 | -0.0008 | 2.15 |
| nhl_hist | NHL | H_2024-25 | ev_weighted | va_abstain_q50 | 1500 | 237 | 83 | -11.22 | -23.66 | -23.25 | -0.0053 | -0.0108 | -8.04 |
| nhl_hist | NHL | H_2024-25 | ev_weighted | va_abstain_q75 | 1500 | 374 | 94 | -9.07 | -18.90 | -18.90 | -0.0053 | -0.0108 | 4.53 |
| nhl_hist | NHL | H_2024-25 | ev_weighted | venn_abers | 1500 | 450 | 96 | -7.95 | -16.93 | -17.09 | -0.0053 | -0.0108 | -6.38 |
| nhl_hist | NHL | H_2024-25 | focal | beta | 1500 | 110 | 48 | -3.45 | -23.04 | -22.91 | -0.0003 | -0.0007 | 4.96 |
| nhl_hist | NHL | H_2024-25 | focal | raw | 1500 | 35 | 23 | -8.91 | -38.99 | -37.80 | 0.0001 | 0.0001 | 29.72 |
| nhl_hist | NHL | H_2024-25 | focal | va_abstain_q50 | 1500 | 120 | 67 | -9.41 | -30.60 | -30.19 | -0.0003 | -0.0007 | -6.79 |
| nhl_hist | NHL | H_2024-25 | focal | va_abstain_q75 | 1500 | 216 | 85 | -6.66 | -21.17 | -21.52 | -0.0003 | -0.0007 | 2.76 |
| nhl_hist | NHL | H_2024-25 | focal | venn_abers | 1500 | 277 | 88 | -4.80 | -17.97 | -18.99 | -0.0003 | -0.0007 | 6.20 |
| nhl_hist | NHL | H_2024-25 | kelly | beta | 1500 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0002 | -0.0005 | 0.00 |
| nhl_hist | NHL | H_2024-25 | kelly | raw | 1500 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| nhl_hist | NHL | H_2024-25 | kelly | va_abstain_q50 | 1500 | 312 | 91 | -10.21 | -18.55 | -18.35 | -0.0024 | -0.0063 | -5.60 |
| nhl_hist | NHL | H_2024-25 | kelly | va_abstain_q75 | 1500 | 312 | 91 | -10.21 | -18.55 | -18.35 | -0.0024 | -0.0063 | -5.60 |
| nhl_hist | NHL | H_2024-25 | kelly | venn_abers | 1500 | 312 | 91 | -10.21 | -18.55 | -18.35 | -0.0024 | -0.0063 | -5.60 |
| nhl_hist | NHL | H_2024-25 | logloss | beta | 1500 | 386 | 91 | -5.66 | -15.26 | -15.21 | -0.0015 | -0.0033 | 10.81 |
| nhl_hist | NHL | H_2024-25 | logloss | raw | 1500 | 155 | 49 | -8.65 | -19.45 | -20.15 | -0.0005 | -0.0011 | 8.26 |
| nhl_hist | NHL | H_2024-25 | logloss | va_abstain_q50 | 1500 | 218 | 76 | -11.41 | -22.15 | -21.62 | -0.0054 | -0.0110 | -8.44 |
| nhl_hist | NHL | H_2024-25 | logloss | va_abstain_q75 | 1500 | 353 | 93 | -10.10 | -17.90 | -18.68 | -0.0054 | -0.0110 | -10.27 |
| nhl_hist | NHL | H_2024-25 | logloss | venn_abers | 1500 | 479 | 95 | -8.04 | -15.89 | -15.67 | -0.0054 | -0.0110 | -2.47 |
| nhl_hist | NHL | H_2024-25 | miss_weighted | beta | 1500 | 362 | 90 | -5.58 | -16.13 | -15.80 | -0.0014 | -0.0030 | 12.44 |
| nhl_hist | NHL | H_2024-25 | miss_weighted | raw | 1500 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0252 | -0.0554 | 0.00 |
| nhl_hist | NHL | H_2024-25 | miss_weighted | va_abstain_q50 | 1500 | 240 | 87 | -8.49 | -19.84 | -18.65 | -0.0070 | -0.0142 | -3.86 |
| nhl_hist | NHL | H_2024-25 | miss_weighted | va_abstain_q75 | 1500 | 376 | 96 | -9.28 | -17.34 | -17.25 | -0.0070 | -0.0142 | -7.83 |
| nhl_hist | NHL | H_2024-25 | miss_weighted | venn_abers | 1500 | 485 | 96 | -10.03 | -17.99 | -17.71 | -0.0070 | -0.0142 | -7.50 |
| nhl_hist | NHL | H_2025-26 | ev_weighted | beta | 1500 | 146 | 50 | -12.72 | -30.22 | -27.69 | -0.0016 | -0.0033 | 12.46 |
| nhl_hist | NHL | H_2025-26 | ev_weighted | raw | 1500 | 123 | 40 | -19.20 | -33.81 | -33.04 | -0.0020 | -0.0042 | -3.96 |
| nhl_hist | NHL | H_2025-26 | ev_weighted | va_abstain_q50 | 1500 | 86 | 54 | -8.10 | -31.94 | -31.05 | -0.0020 | -0.0041 | 1.71 |
| nhl_hist | NHL | H_2025-26 | ev_weighted | va_abstain_q75 | 1500 | 134 | 58 | -19.62 | -38.20 | -38.40 | -0.0020 | -0.0041 | -19.49 |
| nhl_hist | NHL | H_2025-26 | ev_weighted | venn_abers | 1500 | 158 | 61 | -18.20 | -34.27 | -34.16 | -0.0020 | -0.0041 | -5.81 |
| nhl_hist | NHL | H_2025-26 | focal | beta | 1500 | 6 | 4 | -20.58 | -100.00 | -100.00 | -0.0006 | -0.0013 | -54.65 |
| nhl_hist | NHL | H_2025-26 | focal | raw | 1500 | 10 | 6 | -27.91 | -79.87 | -80.36 | -0.0005 | -0.0010 | -102.34 |
| nhl_hist | NHL | H_2025-26 | focal | va_abstain_q50 | 1500 | 67 | 46 | -17.35 | -33.00 | -33.68 | -0.0016 | -0.0035 | -10.68 |
| nhl_hist | NHL | H_2025-26 | focal | va_abstain_q75 | 1500 | 78 | 47 | -17.54 | -32.94 | -33.38 | -0.0016 | -0.0035 | -11.62 |
| nhl_hist | NHL | H_2025-26 | focal | venn_abers | 1500 | 85 | 48 | -21.34 | -36.53 | -36.53 | -0.0016 | -0.0035 | -16.48 |
| nhl_hist | NHL | H_2025-26 | kelly | beta | 1500 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0001 | -0.0002 | 0.00 |
| nhl_hist | NHL | H_2025-26 | kelly | raw | 1500 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| nhl_hist | NHL | H_2025-26 | kelly | va_abstain_q50 | 1500 | 100 | 65 | -9.37 | -22.87 | -22.56 | -0.0007 | -0.0016 | -10.83 |
| nhl_hist | NHL | H_2025-26 | kelly | va_abstain_q75 | 1500 | 100 | 65 | -9.37 | -22.87 | -22.56 | -0.0007 | -0.0016 | -10.83 |
| nhl_hist | NHL | H_2025-26 | kelly | venn_abers | 1500 | 100 | 65 | -9.37 | -22.87 | -22.56 | -0.0007 | -0.0016 | -10.83 |
| nhl_hist | NHL | H_2025-26 | logloss | beta | 1500 | 155 | 53 | -7.78 | -24.78 | -24.10 | -0.0015 | -0.0030 | 10.56 |
| nhl_hist | NHL | H_2025-26 | logloss | raw | 1500 | 117 | 39 | -12.12 | -26.84 | -28.19 | -0.0019 | -0.0039 | -1.20 |
| nhl_hist | NHL | H_2025-26 | logloss | va_abstain_q50 | 1500 | 58 | 39 | -10.64 | -31.12 | -32.58 | -0.0027 | -0.0056 | 18.39 |
| nhl_hist | NHL | H_2025-26 | logloss | va_abstain_q75 | 1500 | 97 | 46 | -14.86 | -33.95 | -33.76 | -0.0027 | -0.0056 | -11.32 |
| nhl_hist | NHL | H_2025-26 | logloss | venn_abers | 1500 | 238 | 78 | -12.35 | -24.95 | -25.05 | -0.0027 | -0.0056 | 3.11 |
| nhl_hist | NHL | H_2025-26 | miss_weighted | beta | 1500 | 143 | 52 | -8.73 | -25.02 | -24.88 | -0.0015 | -0.0030 | 4.31 |
| nhl_hist | NHL | H_2025-26 | miss_weighted | raw | 1500 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0332 | -0.0731 | 0.00 |
| nhl_hist | NHL | H_2025-26 | miss_weighted | va_abstain_q50 | 1500 | 42 | 28 | -2.07 | -26.31 | -27.83 | -0.0025 | -0.0052 | 16.15 |
| nhl_hist | NHL | H_2025-26 | miss_weighted | va_abstain_q75 | 1500 | 90 | 42 | -11.66 | -29.11 | -29.63 | -0.0025 | -0.0052 | -7.35 |
| nhl_hist | NHL | H_2025-26 | miss_weighted | venn_abers | 1500 | 211 | 73 | -13.23 | -25.07 | -25.99 | -0.0025 | -0.0052 | 6.81 |

## Kalshi 85-95 forward and F3 Dec-2026 results

### kalshi
| Sport | Fold | Loss | Calibration | n_test | n_sel | n_dates | ROI% | Date CI lo% | Game CI lo% | Brier Δmkt | LL Δmkt | Placebo diff% |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NCAAF | kalshi_fwd_2026 | ev_weighted | beta | 296 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0005 | -0.0028 | 0.00 |
| NCAAF | kalshi_fwd_2026 | ev_weighted | raw | 296 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0001 | -0.0005 | 0.00 |
| NCAAF | kalshi_fwd_2026 | ev_weighted | va_abstain_q50 | 296 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0005 | -0.0013 | 0.00 |
| NCAAF | kalshi_fwd_2026 | ev_weighted | va_abstain_q75 | 296 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0005 | -0.0013 | 0.00 |
| NCAAF | kalshi_fwd_2026 | ev_weighted | venn_abers | 296 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0005 | -0.0013 | 0.00 |
| NCAAF | kalshi_fwd_2026 | focal | beta | 296 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0003 | -0.0019 | 0.00 |
| NCAAF | kalshi_fwd_2026 | focal | raw | 296 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0393 | -0.1164 | 0.00 |
| NCAAF | kalshi_fwd_2026 | focal | va_abstain_q50 | 296 | 28 | 6 | 8.70 | 8.70 | 8.70 | -0.0005 | -0.0013 | 3.02 |
| NCAAF | kalshi_fwd_2026 | focal | va_abstain_q75 | 296 | 28 | 6 | 8.70 | 8.70 | 8.70 | -0.0005 | -0.0013 | 3.02 |
| NCAAF | kalshi_fwd_2026 | focal | venn_abers | 296 | 28 | 6 | 8.70 | 8.70 | 8.70 | -0.0005 | -0.0013 | 3.02 |
| NCAAF | kalshi_fwd_2026 | kelly | beta | 296 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0003 | -0.0014 | 0.00 |
| NCAAF | kalshi_fwd_2026 | kelly | raw | 296 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | -0.0000 | 0.00 |
| NCAAF | kalshi_fwd_2026 | kelly | va_abstain_q50 | 296 | 57 | 10 | 2.35 | -8.78 | -5.07 | -0.0005 | -0.0017 | -0.00 |
| NCAAF | kalshi_fwd_2026 | kelly | va_abstain_q75 | 296 | 57 | 10 | 2.35 | -8.78 | -5.07 | -0.0005 | -0.0017 | -0.00 |
| NCAAF | kalshi_fwd_2026 | kelly | venn_abers | 296 | 57 | 10 | 2.35 | -8.78 | -5.07 | -0.0005 | -0.0017 | -0.00 |
| NCAAF | kalshi_fwd_2026 | logloss | beta | 296 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0004 | -0.0024 | 0.00 |
| NCAAF | kalshi_fwd_2026 | logloss | raw | 296 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0003 | 0.00 |
| NCAAF | kalshi_fwd_2026 | logloss | va_abstain_q50 | 296 | 23 | 5 | 8.70 | 8.70 | 8.70 | -0.0003 | -0.0009 | 8.60 |
| NCAAF | kalshi_fwd_2026 | logloss | va_abstain_q75 | 296 | 23 | 5 | 8.70 | 8.70 | 8.70 | -0.0003 | -0.0009 | 8.60 |
| NCAAF | kalshi_fwd_2026 | logloss | venn_abers | 296 | 23 | 5 | 8.70 | 8.70 | 8.70 | -0.0003 | -0.0009 | 8.60 |
| NCAAF | kalshi_fwd_2026 | miss_weighted | beta | 296 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0004 | -0.0025 | 0.00 |
| NCAAF | kalshi_fwd_2026 | miss_weighted | raw | 296 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0079 | -0.0315 | 0.00 |
| NCAAF | kalshi_fwd_2026 | miss_weighted | va_abstain_q50 | 296 | 23 | 5 | 8.70 | 8.70 | 8.70 | -0.0003 | -0.0009 | 8.60 |
| NCAAF | kalshi_fwd_2026 | miss_weighted | va_abstain_q75 | 296 | 23 | 5 | 8.70 | 8.70 | 8.70 | -0.0003 | -0.0009 | 8.60 |
| NCAAF | kalshi_fwd_2026 | miss_weighted | venn_abers | 296 | 23 | 5 | 8.70 | 8.70 | 8.70 | -0.0003 | -0.0009 | 8.60 |
| NFL | kalshi_fwd_2026 | ev_weighted | beta | 396 | 396 | 24 | 1.34 | -0.46 | -1.34 | 0.0002 | -0.0209 | 0.00 |
| NFL | kalshi_fwd_2026 | ev_weighted | raw | 396 | 82 | 18 | 5.17 | -1.30 | -3.56 | 0.0007 | 0.0032 | 11.69 |
| NFL | kalshi_fwd_2026 | ev_weighted | va_abstain_q50 | 396 | 327 | 24 | 1.84 | -0.43 | -1.00 | -0.0005 | -0.5085 | 3.94 |
| NFL | kalshi_fwd_2026 | ev_weighted | va_abstain_q75 | 396 | 396 | 24 | 1.34 | -0.46 | -1.34 | -0.0005 | -0.5085 | 0.00 |
| NFL | kalshi_fwd_2026 | ev_weighted | venn_abers | 396 | 396 | 24 | 1.34 | -0.46 | -1.34 | -0.0005 | -0.5085 | 0.00 |
| NFL | kalshi_fwd_2026 | focal | beta | 396 | 390 | 24 | 1.69 | -0.22 | -1.22 | 0.0005 | -0.0142 | 15.09 |
| NFL | kalshi_fwd_2026 | focal | raw | 396 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0471 | -0.1386 | 0.00 |
| NFL | kalshi_fwd_2026 | focal | va_abstain_q50 | 396 | 265 | 23 | 0.41 | -2.50 | -3.13 | -0.0006 | -0.3403 | -0.97 |
| NFL | kalshi_fwd_2026 | focal | va_abstain_q75 | 396 | 334 | 23 | 0.09 | -2.35 | -3.06 | -0.0006 | -0.3403 | -6.77 |
| NFL | kalshi_fwd_2026 | focal | venn_abers | 396 | 334 | 23 | 0.09 | -2.35 | -3.06 | -0.0006 | -0.3403 | -6.77 |
| NFL | kalshi_fwd_2026 | kelly | beta | 396 | 289 | 24 | 0.78 | -1.93 | -2.58 | 0.0002 | -0.0073 | 0.03 |
| NFL | kalshi_fwd_2026 | kelly | raw | 396 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NFL | kalshi_fwd_2026 | kelly | va_abstain_q50 | 396 | 219 | 23 | -0.24 | -3.07 | -3.93 | -0.0014 | -0.3042 | -5.61 |
| NFL | kalshi_fwd_2026 | kelly | va_abstain_q75 | 396 | 288 | 24 | -0.46 | -2.65 | -3.39 | -0.0014 | -0.3042 | -8.40 |
| NFL | kalshi_fwd_2026 | kelly | venn_abers | 396 | 288 | 24 | -0.46 | -2.65 | -3.39 | -0.0014 | -0.3042 | -8.40 |
| NFL | kalshi_fwd_2026 | logloss | beta | 396 | 396 | 24 | 1.34 | -0.46 | -1.34 | 0.0001 | -0.0243 | 0.00 |
| NFL | kalshi_fwd_2026 | logloss | raw | 396 | 28 | 13 | 3.82 | -12.79 | -15.05 | 0.0006 | 0.0029 | 4.85 |
| NFL | kalshi_fwd_2026 | logloss | va_abstain_q50 | 396 | 356 | 24 | 1.63 | -0.61 | -1.21 | 0.0001 | -0.0150 | 1.75 |
| NFL | kalshi_fwd_2026 | logloss | va_abstain_q75 | 396 | 356 | 24 | 1.63 | -0.61 | -1.21 | 0.0001 | -0.0150 | 1.75 |
| NFL | kalshi_fwd_2026 | logloss | venn_abers | 396 | 356 | 24 | 1.63 | -0.61 | -1.21 | 0.0001 | -0.0150 | 1.75 |
| NFL | kalshi_fwd_2026 | miss_weighted | beta | 396 | 396 | 24 | 1.34 | -0.46 | -1.34 | 0.0000 | -0.0262 | 0.00 |
| NFL | kalshi_fwd_2026 | miss_weighted | raw | 396 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0089 | -0.0341 | 0.00 |
| NFL | kalshi_fwd_2026 | miss_weighted | va_abstain_q50 | 396 | 356 | 24 | 1.63 | -0.61 | -1.21 | 0.0001 | -0.0150 | 1.75 |
| NFL | kalshi_fwd_2026 | miss_weighted | va_abstain_q75 | 396 | 356 | 24 | 1.63 | -0.61 | -1.21 | 0.0001 | -0.0150 | 1.75 |
| NFL | kalshi_fwd_2026 | miss_weighted | venn_abers | 396 | 356 | 24 | 1.63 | -0.61 | -1.21 | 0.0001 | -0.0150 | 1.75 |

### f3
| Sport | Fold | Loss | Calibration | n_test | n_sel | n_dates | ROI% | Date CI lo% | Game CI lo% | Brier Δmkt | LL Δmkt | Placebo diff% |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | F1 | ev_weighted | beta | 272 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0003 | -0.0007 | 0.00 |
| NBA | F1 | ev_weighted | raw | 272 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0003 | -0.0007 | 0.00 |
| NBA | F1 | ev_weighted | venn_abers | 272 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0003 | -0.0007 | 0.00 |
| NBA | F1 | focal | beta | 272 | 32 | 6 | 26.90 | 3.83 | -8.95 | 0.0005 | 0.0002 | 7.79 |
| NBA | F1 | focal | raw | 272 | 32 | 6 | 26.90 | 3.83 | -8.95 | 0.0005 | 0.0002 | 7.79 |
| NBA | F1 | focal | venn_abers | 272 | 32 | 6 | 26.90 | 3.83 | -8.95 | 0.0005 | 0.0002 | 7.79 |
| NBA | F1 | kelly | beta | 272 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | 0.0000 | 0.00 |
| NBA | F1 | kelly | raw | 272 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | 0.0000 | 0.00 |
| NBA | F1 | kelly | venn_abers | 272 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | 0.0000 | 0.00 |
| NBA | F1 | logloss | beta | 272 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0007 | -0.0016 | 0.00 |
| NBA | F1 | logloss | raw | 272 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0007 | -0.0016 | 0.00 |
| NBA | F1 | logloss | venn_abers | 272 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0007 | -0.0016 | 0.00 |
| NBA | F1 | miss_weighted | beta | 272 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0197 | -0.0525 | 0.00 |
| NBA | F1 | miss_weighted | raw | 272 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0197 | -0.0525 | 0.00 |
| NBA | F1 | miss_weighted | venn_abers | 272 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0197 | -0.0525 | 0.00 |
| NBA | F2 | ev_weighted | beta | 271 | 166 | 3 | -11.37 | -45.95 | -21.46 | -0.0028 | -0.0102 | -20.76 |
| NBA | F2 | ev_weighted | raw | 271 | 107 | 3 | -18.66 | -65.91 | -38.21 | -0.0021 | -0.0077 | -22.35 |
| NBA | F2 | ev_weighted | va_abstain_q50 | 271 | 44 | 3 | -16.75 | -100.00 | -66.17 | -0.0342 | -0.0876 | -9.81 |
| NBA | F2 | ev_weighted | va_abstain_q75 | 271 | 92 | 3 | -15.95 | -37.19 | -35.43 | -0.0342 | -0.0876 | -12.38 |
| NBA | F2 | ev_weighted | venn_abers | 271 | 145 | 3 | -20.42 | -32.50 | -36.33 | -0.0342 | -0.0876 | -38.68 |
| NBA | F2 | focal | beta | 271 | 122 | 3 | -10.41 | -51.55 | -23.68 | -0.0076 | -0.0262 | -4.65 |
| NBA | F2 | focal | raw | 271 | 79 | 3 | -18.81 | -56.83 | -42.62 | -0.0074 | -0.0234 | -30.15 |
| NBA | F2 | focal | va_abstain_q50 | 271 | 76 | 3 | -10.43 | -54.85 | -31.22 | -0.0238 | -0.0630 | 3.14 |
| NBA | F2 | focal | va_abstain_q75 | 271 | 84 | 3 | -12.77 | -56.40 | -34.68 | -0.0238 | -0.0630 | -10.65 |
| NBA | F2 | focal | venn_abers | 271 | 128 | 3 | -14.26 | -43.12 | -32.54 | -0.0238 | -0.0630 | -16.36 |
| NBA | F2 | kelly | beta | 271 | 124 | 3 | -2.76 | -31.66 | -12.60 | -0.0006 | -0.0017 | 14.19 |
| NBA | F2 | kelly | raw | 271 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NBA | F2 | kelly | va_abstain_q50 | 271 | 58 | 3 | -5.75 | -59.51 | -20.73 | -0.0129 | -0.0313 | 7.83 |
| NBA | F2 | kelly | va_abstain_q75 | 271 | 86 | 3 | -2.46 | -26.92 | -14.19 | -0.0129 | -0.0313 | 9.25 |
| NBA | F2 | kelly | venn_abers | 271 | 128 | 3 | -6.82 | -19.84 | -23.71 | -0.0129 | -0.0313 | -0.29 |
| NBA | F2 | logloss | beta | 271 | 149 | 3 | -7.72 | -43.14 | -17.72 | -0.0020 | -0.0076 | -15.54 |
| NBA | F2 | logloss | raw | 271 | 75 | 3 | -17.05 | -59.46 | -41.57 | -0.0014 | -0.0055 | -0.74 |
| NBA | F2 | logloss | va_abstain_q50 | 271 | 86 | 3 | -17.45 | -37.19 | -34.67 | -0.0316 | -0.0846 | -21.62 |
| NBA | F2 | logloss | va_abstain_q75 | 271 | 88 | 3 | -18.39 | -37.19 | -37.57 | -0.0316 | -0.0846 | -21.85 |
| NBA | F2 | logloss | venn_abers | 271 | 136 | 3 | -21.13 | -29.79 | -37.52 | -0.0316 | -0.0846 | -27.34 |
| NBA | F2 | miss_weighted | beta | 271 | 172 | 3 | -6.32 | -41.61 | -16.16 | -0.0021 | -0.0082 | -2.61 |
| NBA | F2 | miss_weighted | raw | 271 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0070 | -0.0208 | 0.00 |
| NBA | F2 | miss_weighted | va_abstain_q50 | 271 | 85 | 3 | -18.11 | -37.19 | -38.08 | -0.0316 | -0.0846 | -18.77 |
| NBA | F2 | miss_weighted | va_abstain_q75 | 271 | 88 | 3 | -18.39 | -37.19 | -37.57 | -0.0316 | -0.0846 | -21.85 |
| NBA | F2 | miss_weighted | venn_abers | 271 | 136 | 3 | -21.13 | -29.79 | -37.52 | -0.0316 | -0.0846 | -27.34 |
| NBA | F3 | ev_weighted | beta | 318 | 16 | 5 | -6.54 | -41.26 | -27.80 | 0.0004 | 0.0018 | 3.69 |
| NBA | F3 | ev_weighted | raw | 318 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0006 | 0.00 |
| NBA | F3 | ev_weighted | va_abstain_q50 | 318 | 33 | 6 | 4.81 | -21.32 | -11.28 | -0.0055 | -0.0154 | -20.25 |
| NBA | F3 | ev_weighted | va_abstain_q75 | 318 | 40 | 6 | 3.34 | -22.93 | -9.95 | -0.0055 | -0.0154 | -7.95 |
| NBA | F3 | ev_weighted | venn_abers | 318 | 56 | 6 | -5.19 | -30.59 | -20.03 | -0.0055 | -0.0154 | -5.22 |
| NBA | F3 | focal | beta | 318 | 80 | 5 | -2.70 | -8.30 | -21.11 | 0.0001 | -0.0005 | 18.68 |
| NBA | F3 | focal | raw | 318 | 59 | 6 | -5.58 | -28.06 | -32.70 | -0.0011 | -0.0058 | 27.81 |
| NBA | F3 | focal | va_abstain_q50 | 318 | 22 | 5 | -7.92 | -14.26 | -28.11 | -0.0020 | -0.0081 | 16.69 |
| NBA | F3 | focal | va_abstain_q75 | 318 | 91 | 6 | 1.30 | -8.78 | -15.66 | -0.0020 | -0.0081 | 0.73 |
| NBA | F3 | focal | venn_abers | 318 | 124 | 6 | -2.31 | -13.68 | -18.57 | -0.0020 | -0.0081 | -3.75 |
| NBA | F3 | kelly | beta | 318 | 28 | 6 | -2.76 | -9.17 | -16.90 | 0.0005 | 0.0023 | -5.99 |
| NBA | F3 | kelly | raw | 318 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NBA | F3 | kelly | va_abstain_q50 | 318 | 35 | 5 | -1.69 | -12.41 | -16.39 | -0.0051 | -0.0141 | -0.93 |
| NBA | F3 | kelly | va_abstain_q75 | 318 | 46 | 6 | 4.60 | -5.59 | -10.44 | -0.0051 | -0.0141 | 22.89 |
| NBA | F3 | kelly | venn_abers | 318 | 65 | 6 | -2.19 | -11.81 | -17.96 | -0.0051 | -0.0141 | -6.59 |
| NBA | F3 | logloss | beta | 318 | 3 | 2 | -24.53 | -100.00 | -100.00 | 0.0003 | 0.0014 | -30.91 |
| NBA | F3 | logloss | raw | 318 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | 0.0002 | 0.00 |
| NBA | F3 | logloss | va_abstain_q50 | 318 | 41 | 6 | -1.57 | -22.93 | -14.92 | -0.0074 | -0.0204 | 4.34 |
| NBA | F3 | logloss | va_abstain_q75 | 318 | 46 | 6 | -1.48 | -27.86 | -13.35 | -0.0074 | -0.0204 | -3.52 |
| NBA | F3 | logloss | venn_abers | 318 | 58 | 6 | -7.52 | -30.23 | -19.70 | -0.0074 | -0.0204 | -9.16 |
| NBA | F3 | miss_weighted | beta | 318 | 48 | 6 | 4.21 | -6.03 | -2.61 | 0.0001 | 0.0020 | 12.98 |
| NBA | F3 | miss_weighted | raw | 318 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0129 | -0.0400 | 0.00 |
| NBA | F3 | miss_weighted | va_abstain_q50 | 318 | 41 | 6 | 0.63 | -10.30 | -11.26 | -0.0058 | -0.0163 | -5.11 |
| NBA | F3 | miss_weighted | va_abstain_q75 | 318 | 46 | 6 | 0.67 | -11.32 | -8.89 | -0.0058 | -0.0163 | 2.86 |
| NBA | F3 | miss_weighted | venn_abers | 318 | 69 | 6 | -0.74 | -10.05 | -12.03 | -0.0058 | -0.0163 | -2.27 |
| NCAAB | F1 | ev_weighted | beta | 468 | 0 | 0 | 0.00 | 0.00 | 0.00 | nan | nan | 0.00 |
| NCAAB | F1 | ev_weighted | raw | 468 | 0 | 0 | 0.00 | 0.00 | 0.00 | nan | nan | 0.00 |
| NCAAB | F1 | ev_weighted | venn_abers | 468 | 0 | 0 | 0.00 | 0.00 | 0.00 | nan | nan | 0.00 |
| NCAAB | F1 | focal | beta | 468 | 0 | 0 | 0.00 | 0.00 | 0.00 | nan | nan | 0.00 |
| NCAAB | F1 | focal | raw | 468 | 0 | 0 | 0.00 | 0.00 | 0.00 | nan | nan | 0.00 |
| NCAAB | F1 | focal | venn_abers | 468 | 0 | 0 | 0.00 | 0.00 | 0.00 | nan | nan | 0.00 |
| NCAAB | F1 | kelly | beta | 468 | 0 | 0 | 0.00 | 0.00 | 0.00 | nan | nan | 0.00 |
| NCAAB | F1 | kelly | raw | 468 | 0 | 0 | 0.00 | 0.00 | 0.00 | nan | nan | 0.00 |
| NCAAB | F1 | kelly | venn_abers | 468 | 0 | 0 | 0.00 | 0.00 | 0.00 | nan | nan | 0.00 |
| NCAAB | F1 | logloss | beta | 468 | 0 | 0 | 0.00 | 0.00 | 0.00 | nan | nan | 0.00 |
| NCAAB | F1 | logloss | raw | 468 | 0 | 0 | 0.00 | 0.00 | 0.00 | nan | nan | 0.00 |
| NCAAB | F1 | logloss | venn_abers | 468 | 0 | 0 | 0.00 | 0.00 | 0.00 | nan | nan | 0.00 |
| NCAAB | F1 | miss_weighted | beta | 468 | 0 | 0 | 0.00 | 0.00 | 0.00 | nan | nan | 0.00 |
| NCAAB | F1 | miss_weighted | raw | 468 | 0 | 0 | 0.00 | 0.00 | 0.00 | nan | nan | 0.00 |
| NCAAB | F1 | miss_weighted | venn_abers | 468 | 0 | 0 | 0.00 | 0.00 | 0.00 | nan | nan | 0.00 |
| NCAAB | F2 | ev_weighted | beta | 112 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F2 | ev_weighted | raw | 112 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F2 | ev_weighted | va_abstain_q50 | 112 | 20 | 3 | -13.11 | -27.01 | -42.17 | -0.0006 | -0.0079 | -1.78 |
| NCAAB | F2 | ev_weighted | va_abstain_q75 | 112 | 30 | 3 | -9.33 | -25.53 | -32.81 | -0.0006 | -0.0079 | -9.33 |
| NCAAB | F2 | ev_weighted | venn_abers | 112 | 38 | 3 | -11.03 | -16.12 | -33.36 | -0.0006 | -0.0079 | 18.38 |
| NCAAB | F2 | focal | beta | 112 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F2 | focal | raw | 112 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F2 | focal | va_abstain_q50 | 112 | 20 | 3 | -13.11 | -27.01 | -42.17 | -0.0006 | -0.0079 | -1.78 |
| NCAAB | F2 | focal | va_abstain_q75 | 112 | 30 | 3 | -9.33 | -25.53 | -32.81 | -0.0006 | -0.0079 | -9.33 |
| NCAAB | F2 | focal | venn_abers | 112 | 38 | 3 | -11.03 | -16.12 | -33.36 | -0.0006 | -0.0079 | 18.38 |
| NCAAB | F2 | kelly | beta | 112 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F2 | kelly | raw | 112 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F2 | kelly | va_abstain_q50 | 112 | 20 | 3 | -13.11 | -27.01 | -42.17 | -0.0006 | -0.0079 | -1.78 |
| NCAAB | F2 | kelly | va_abstain_q75 | 112 | 30 | 3 | -9.33 | -25.53 | -32.81 | -0.0006 | -0.0079 | -9.33 |
| NCAAB | F2 | kelly | venn_abers | 112 | 38 | 3 | -11.03 | -16.12 | -33.36 | -0.0006 | -0.0079 | 18.38 |
| NCAAB | F2 | logloss | beta | 112 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F2 | logloss | raw | 112 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F2 | logloss | va_abstain_q50 | 112 | 20 | 3 | -13.11 | -27.01 | -42.17 | -0.0006 | -0.0079 | -1.78 |
| NCAAB | F2 | logloss | va_abstain_q75 | 112 | 30 | 3 | -9.33 | -25.53 | -32.81 | -0.0006 | -0.0079 | -9.33 |
| NCAAB | F2 | logloss | venn_abers | 112 | 38 | 3 | -11.03 | -16.12 | -33.36 | -0.0006 | -0.0079 | 18.38 |
| NCAAB | F2 | miss_weighted | beta | 112 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F2 | miss_weighted | raw | 112 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F2 | miss_weighted | va_abstain_q50 | 112 | 20 | 3 | -13.11 | -27.01 | -42.17 | -0.0006 | -0.0079 | -1.78 |
| NCAAB | F2 | miss_weighted | va_abstain_q75 | 112 | 30 | 3 | -9.33 | -25.53 | -32.81 | -0.0006 | -0.0079 | -9.33 |
| NCAAB | F2 | miss_weighted | venn_abers | 112 | 38 | 3 | -11.03 | -16.12 | -33.36 | -0.0006 | -0.0079 | 18.38 |
| NCAAB | F3 | ev_weighted | beta | 154 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F3 | ev_weighted | raw | 154 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F3 | ev_weighted | va_abstain_q50 | 154 | 38 | 3 | -18.49 | -29.25 | -41.76 | -0.0073 | -0.0379 | -5.90 |
| NCAAB | F3 | ev_weighted | va_abstain_q75 | 154 | 38 | 3 | -18.49 | -29.25 | -41.76 | -0.0073 | -0.0379 | -5.90 |
| NCAAB | F3 | ev_weighted | venn_abers | 154 | 51 | 3 | -17.70 | -19.89 | -37.21 | -0.0073 | -0.0379 | -16.02 |
| NCAAB | F3 | focal | beta | 154 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F3 | focal | raw | 154 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F3 | focal | va_abstain_q50 | 154 | 38 | 3 | -18.49 | -29.25 | -41.76 | -0.0073 | -0.0379 | -5.90 |
| NCAAB | F3 | focal | va_abstain_q75 | 154 | 38 | 3 | -18.49 | -29.25 | -41.76 | -0.0073 | -0.0379 | -5.90 |
| NCAAB | F3 | focal | venn_abers | 154 | 51 | 3 | -17.70 | -19.89 | -37.21 | -0.0073 | -0.0379 | -16.02 |
| NCAAB | F3 | kelly | beta | 154 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F3 | kelly | raw | 154 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F3 | kelly | va_abstain_q50 | 154 | 38 | 3 | -18.49 | -29.25 | -41.76 | -0.0073 | -0.0379 | -5.90 |
| NCAAB | F3 | kelly | va_abstain_q75 | 154 | 38 | 3 | -18.49 | -29.25 | -41.76 | -0.0073 | -0.0379 | -5.90 |
| NCAAB | F3 | kelly | venn_abers | 154 | 51 | 3 | -17.70 | -19.89 | -37.21 | -0.0073 | -0.0379 | -16.02 |
| NCAAB | F3 | logloss | beta | 154 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F3 | logloss | raw | 154 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F3 | logloss | va_abstain_q50 | 154 | 38 | 3 | -18.49 | -29.25 | -41.76 | -0.0073 | -0.0379 | -5.90 |
| NCAAB | F3 | logloss | va_abstain_q75 | 154 | 38 | 3 | -18.49 | -29.25 | -41.76 | -0.0073 | -0.0379 | -5.90 |
| NCAAB | F3 | logloss | venn_abers | 154 | 51 | 3 | -17.70 | -19.89 | -37.21 | -0.0073 | -0.0379 | -16.02 |
| NCAAB | F3 | miss_weighted | beta | 154 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F3 | miss_weighted | raw | 154 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NCAAB | F3 | miss_weighted | va_abstain_q50 | 154 | 38 | 3 | -18.49 | -29.25 | -41.76 | -0.0073 | -0.0379 | -5.90 |
| NCAAB | F3 | miss_weighted | va_abstain_q75 | 154 | 38 | 3 | -18.49 | -29.25 | -41.76 | -0.0073 | -0.0379 | -5.90 |
| NCAAB | F3 | miss_weighted | venn_abers | 154 | 51 | 3 | -17.70 | -19.89 | -37.21 | -0.0073 | -0.0379 | -16.02 |
| NHL | F1 | ev_weighted | beta | 356 | 179 | 6 | -6.15 | -16.17 | -12.69 | -0.0016 | -0.0024 | -0.06 |
| NHL | F1 | ev_weighted | raw | 356 | 179 | 6 | -6.15 | -16.17 | -12.69 | -0.0016 | -0.0024 | -0.06 |
| NHL | F1 | ev_weighted | venn_abers | 356 | 179 | 6 | -6.15 | -16.17 | -12.69 | -0.0016 | -0.0024 | -0.06 |
| NHL | F1 | focal | beta | 356 | 170 | 6 | -16.51 | -29.75 | -36.52 | -0.0199 | -0.0465 | -18.09 |
| NHL | F1 | focal | raw | 356 | 170 | 6 | -16.51 | -29.75 | -36.52 | -0.0199 | -0.0465 | -18.09 |
| NHL | F1 | focal | venn_abers | 356 | 170 | 6 | -16.51 | -29.75 | -36.52 | -0.0199 | -0.0465 | -18.09 |
| NHL | F1 | kelly | beta | 356 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NHL | F1 | kelly | raw | 356 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NHL | F1 | kelly | venn_abers | 356 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NHL | F1 | logloss | beta | 356 | 163 | 6 | -3.70 | -17.61 | -10.40 | -0.0014 | -0.0019 | 3.24 |
| NHL | F1 | logloss | raw | 356 | 163 | 6 | -3.70 | -17.61 | -10.40 | -0.0014 | -0.0019 | 3.24 |
| NHL | F1 | logloss | venn_abers | 356 | 163 | 6 | -3.70 | -17.61 | -10.40 | -0.0014 | -0.0019 | 3.24 |
| NHL | F1 | miss_weighted | beta | 356 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0024 | -0.0133 | 0.00 |
| NHL | F1 | miss_weighted | raw | 356 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0024 | -0.0133 | 0.00 |
| NHL | F1 | miss_weighted | venn_abers | 356 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0024 | -0.0133 | 0.00 |
| NHL | F2 | ev_weighted | beta | 120 | 6 | 2 | 19.52 | 19.33 | 15.47 | 0.0072 | 0.0265 | -0.72 |
| NHL | F2 | ev_weighted | raw | 120 | 16 | 2 | 10.50 | -34.21 | -15.74 | 0.0042 | 0.0136 | -3.05 |
| NHL | F2 | ev_weighted | va_abstain_q50 | 120 | 17 | 2 | 12.51 | 12.36 | 11.47 | 0.0018 | 0.0068 | 19.82 |
| NHL | F2 | ev_weighted | va_abstain_q75 | 120 | 36 | 2 | 0.29 | 0.06 | -4.77 | 0.0018 | 0.0068 | 11.32 |
| NHL | F2 | ev_weighted | venn_abers | 120 | 37 | 2 | 1.75 | 1.61 | -4.96 | 0.0018 | 0.0068 | -8.19 |
| NHL | F2 | focal | beta | 120 | 34 | 2 | -40.93 | -41.80 | -68.92 | -0.0282 | -0.0670 | -34.24 |
| NHL | F2 | focal | raw | 120 | 60 | 2 | -52.83 | -59.07 | -77.86 | -0.0354 | -0.0905 | -46.67 |
| NHL | F2 | focal | va_abstain_q50 | 120 | 32 | 2 | -30.62 | -100.00 | -56.63 | -0.0285 | -0.0715 | -41.46 |
| NHL | F2 | focal | va_abstain_q75 | 120 | 32 | 2 | -30.62 | -100.00 | -56.63 | -0.0285 | -0.0715 | -41.46 |
| NHL | F2 | focal | venn_abers | 120 | 40 | 2 | -31.60 | -52.38 | -54.10 | -0.0285 | -0.0715 | -30.95 |
| NHL | F2 | kelly | beta | 120 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0028 | 0.0113 | 0.00 |
| NHL | F2 | kelly | raw | 120 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.00 |
| NHL | F2 | kelly | va_abstain_q50 | 120 | 34 | 2 | 4.11 | 4.11 | -1.34 | -0.0030 | -0.0011 | 25.41 |
| NHL | F2 | kelly | va_abstain_q75 | 120 | 37 | 2 | 1.99 | 1.87 | -5.32 | -0.0030 | -0.0011 | 9.68 |
| NHL | F2 | kelly | venn_abers | 120 | 44 | 2 | -1.91 | -5.66 | -14.04 | -0.0030 | -0.0011 | 30.02 |
| NHL | F2 | logloss | beta | 120 | 11 | 2 | 21.28 | 20.48 | 17.64 | 0.0073 | 0.0269 | 10.54 |
| NHL | F2 | logloss | raw | 120 | 37 | 2 | 9.70 | -0.00 | -5.38 | 0.0040 | 0.0133 | 15.72 |
| NHL | F2 | logloss | va_abstain_q50 | 120 | 17 | 2 | 12.51 | 12.36 | 11.47 | 0.0039 | 0.0128 | 19.82 |
| NHL | F2 | logloss | va_abstain_q75 | 120 | 35 | 2 | 1.13 | 0.95 | -4.83 | 0.0039 | 0.0128 | -11.34 |
| NHL | F2 | logloss | venn_abers | 120 | 36 | 2 | 2.56 | 2.47 | -4.38 | 0.0039 | 0.0128 | 8.04 |
| NHL | F2 | miss_weighted | beta | 120 | 23 | 2 | 16.81 | 16.65 | 14.35 | 0.0078 | 0.0277 | 4.03 |
| NHL | F2 | miss_weighted | raw | 120 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0009 | 0.0034 | 0.00 |
| NHL | F2 | miss_weighted | va_abstain_q50 | 120 | 19 | 2 | 13.16 | 12.66 | 11.67 | 0.0056 | 0.0213 | 12.58 |
| NHL | F2 | miss_weighted | va_abstain_q75 | 120 | 37 | 2 | 2.76 | 1.80 | -2.68 | 0.0056 | 0.0213 | 12.01 |
| NHL | F2 | miss_weighted | venn_abers | 120 | 38 | 2 | 4.00 | 3.21 | -2.52 | 0.0056 | 0.0213 | 5.76 |
| NHL | F3 | ev_weighted | beta | 256 | 49 | 3 | -5.64 | -12.00 | -18.31 | -0.0044 | -0.0181 | 2.32 |
| NHL | F3 | ev_weighted | raw | 256 | 27 | 3 | -6.88 | -38.08 | -31.81 | -0.0020 | -0.0064 | -2.98 |
| NHL | F3 | ev_weighted | va_abstain_q50 | 256 | 78 | 3 | -12.64 | -17.65 | -25.49 | -0.0137 | -0.0625 | 3.90 |
| NHL | F3 | ev_weighted | va_abstain_q75 | 256 | 78 | 3 | -12.64 | -17.65 | -25.49 | -0.0137 | -0.0625 | 3.90 |
| NHL | F3 | ev_weighted | venn_abers | 256 | 99 | 3 | -9.94 | -14.81 | -19.54 | -0.0137 | -0.0625 | -2.26 |
| NHL | F3 | focal | beta | 256 | 59 | 3 | -0.92 | -6.04 | -10.82 | -0.0011 | -0.0033 | 15.89 |
| NHL | F3 | focal | raw | 256 | 96 | 3 | -6.73 | -18.58 | -19.75 | -0.0017 | -0.0033 | -4.65 |
| NHL | F3 | focal | va_abstain_q50 | 256 | 72 | 3 | -12.26 | -19.71 | -24.56 | -0.0021 | -0.0194 | -7.05 |
| NHL | F3 | focal | va_abstain_q75 | 256 | 79 | 3 | -9.93 | -21.60 | -21.85 | -0.0021 | -0.0194 | -16.96 |
| NHL | F3 | focal | venn_abers | 256 | 102 | 3 | -5.08 | -14.83 | -18.86 | -0.0021 | -0.0194 | -4.75 |
| NHL | F3 | kelly | beta | 256 | 68 | 3 | -4.79 | -9.15 | -13.93 | -0.0012 | -0.0047 | 4.61 |
| NHL | F3 | kelly | raw | 256 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0000 | 0.0000 | 0.00 |
| NHL | F3 | kelly | va_abstain_q50 | 256 | 81 | 3 | -5.19 | -8.96 | -13.95 | -0.0081 | -0.0306 | -2.78 |
| NHL | F3 | kelly | va_abstain_q75 | 256 | 100 | 3 | -4.62 | -10.26 | -13.25 | -0.0081 | -0.0306 | 30.19 |
| NHL | F3 | kelly | venn_abers | 256 | 122 | 3 | -6.84 | -12.12 | -17.15 | -0.0081 | -0.0306 | 1.85 |
| NHL | F3 | logloss | beta | 256 | 57 | 3 | -8.05 | -12.00 | -20.52 | -0.0046 | -0.0188 | 11.09 |
| NHL | F3 | logloss | raw | 256 | 53 | 3 | -4.03 | -11.39 | -21.12 | -0.0025 | -0.0082 | 16.07 |
| NHL | F3 | logloss | va_abstain_q50 | 256 | 78 | 3 | -12.17 | -14.26 | -25.60 | -0.0126 | -0.0491 | 1.19 |
| NHL | F3 | logloss | va_abstain_q75 | 256 | 78 | 3 | -12.17 | -14.26 | -25.60 | -0.0126 | -0.0491 | 1.19 |
| NHL | F3 | logloss | venn_abers | 256 | 100 | 3 | -9.92 | -13.33 | -20.73 | -0.0126 | -0.0491 | 3.02 |
| NHL | F3 | miss_weighted | beta | 256 | 69 | 3 | -9.59 | -12.79 | -19.05 | -0.0049 | -0.0191 | -10.76 |
| NHL | F3 | miss_weighted | raw | 256 | 0 | 0 | 0.00 | 0.00 | 0.00 | -0.0080 | -0.0286 | 0.00 |
| NHL | F3 | miss_weighted | va_abstain_q50 | 256 | 54 | 3 | -9.14 | -23.91 | -24.55 | -0.0103 | -0.0374 | -12.85 |
| NHL | F3 | miss_weighted | va_abstain_q75 | 256 | 64 | 3 | -13.18 | -17.73 | -27.07 | -0.0103 | -0.0374 | -10.20 |
| NHL | F3 | miss_weighted | venn_abers | 256 | 91 | 3 | -9.28 | -13.92 | -20.59 | -0.0103 | -0.0374 | -0.35 |

## Calibration and loss comparison summary

Aggregated calibration score improvement vs uncalibrated raw same fold/loss (historical panels):

| Loss | Calibration | n_cells | frac Brier better | frac LL better | mean Brier Δ | mean LL Δ | min BH q (Brier) | min BH q (LL) |
|---|---|---|---|---|---|---|---|---|
| ev_weighted | beta | 2 | 0.50 | 0.50 | -0.000371 | -0.000778 | 0.3204 | 0.3231 |
| ev_weighted | va_abstain_q50 | 2 | 0.50 | 0.50 | -0.002466 | -0.004951 | 0.01217 | 0.01756 |
| ev_weighted | va_abstain_q75 | 2 | 0.50 | 0.50 | -0.002466 | -0.004951 | 0.01217 | 0.01756 |
| ev_weighted | venn_abers | 2 | 0.50 | 0.50 | -0.002466 | -0.004951 | 0.01217 | 0.01756 |
| focal | beta | 2 | 0.00 | 0.00 | -0.000249 | -0.000509 | 0.1645 | 0.182 |
| focal | va_abstain_q50 | 2 | 0.00 | 0.00 | -0.000736 | -0.001646 | 0.1753 | 0.1335 |
| focal | va_abstain_q75 | 2 | 0.00 | 0.00 | -0.000736 | -0.001646 | 0.1753 | 0.1335 |
| focal | venn_abers | 2 | 0.00 | 0.00 | -0.000736 | -0.001646 | 0.1753 | 0.1335 |
| kelly | beta | 2 | 0.00 | 0.00 | -0.000173 | -0.000323 | 0.7732 | 0.8156 |
| kelly | va_abstain_q50 | 2 | 0.00 | 0.00 | -0.001565 | -0.003952 | 0.2052 | 0.2188 |
| kelly | va_abstain_q75 | 2 | 0.00 | 0.00 | -0.001565 | -0.003952 | 0.2052 | 0.2188 |
| kelly | venn_abers | 2 | 0.00 | 0.00 | -0.001565 | -0.003952 | 0.2052 | 0.2188 |
| logloss | beta | 2 | 0.50 | 0.50 | -0.000299 | -0.000616 | 0.2254 | 0.2546 |
| logloss | va_abstain_q50 | 2 | 0.00 | 0.00 | -0.002856 | -0.005741 | 0.03807 | 0.03807 |
| logloss | va_abstain_q75 | 2 | 0.00 | 0.00 | -0.002856 | -0.005741 | 0.03807 | 0.03807 |
| logloss | venn_abers | 2 | 0.00 | 0.00 | -0.002856 | -0.005741 | 0.03807 | 0.03807 |
| miss_weighted | beta | 2 | 1.00 | 1.00 | 0.027789 | 0.061220 | 0.006383 | 0.006383 |
| miss_weighted | va_abstain_q50 | 2 | 1.00 | 1.00 | 0.024494 | 0.054554 | 0.006383 | 0.006383 |
| miss_weighted | va_abstain_q75 | 2 | 1.00 | 1.00 | 0.024494 | 0.054554 | 0.006383 | 0.006383 |
| miss_weighted | venn_abers | 2 | 1.00 | 1.00 | 0.024494 | 0.054554 | 0.006383 | 0.006383 |

## Feature discovery candidates

| Candidate | Panel | Sport | Status | Coverage | n_obs | n_dates | ΔBrier (cand-base) | p_Brier | ΔLL (cand-base) | p_LL | ΔROI (cand-base) | p_ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pbp_q4_starter_share_prior | f3 | NBA | INCONCLUSIVE_NO_FOLDS | 0.210 | 210 | 5 | 0.000000 | 1 | 0.000000 | 1 | 0.0000 | 1 |
| pbp_three_rate_prior | f3 | NBA | INCONCLUSIVE_NO_FOLDS | 0.210 | 210 | 5 | 0.000000 | 1 | 0.000000 | 1 | 0.0000 | 1 |
| pbp_ast_per_fgm_prior | f3 | NBA | INCONCLUSIVE_NO_FOLDS | 0.210 | 210 | 5 | 0.000000 | 1 | 0.000000 | 1 | 0.0000 | 1 |
| pbp_fg_pct_prior | f3 | NBA | INCONCLUSIVE_NO_FOLDS | 0.210 | 210 | 5 | 0.000000 | 1 | 0.000000 | 1 | 0.0000 | 1 |
| pbp_turnover_rate_prior | f3 | NBA | INCONCLUSIVE_NO_FOLDS | 0.210 | 210 | 5 | 0.000000 | 1 | 0.000000 | 1 | 0.0000 | 1 |
| pbp_games_last7 | f3 | NBA | INCONCLUSIVE_NO_FOLDS | 0.216 | 216 | 5 | 0.000000 | 1 | 0.000000 | 1 | 0.0000 | 1 |

All candidates are logged and every candidate p-value is included in the global BH/Holm ledger. PBP prior-game coverage is limited to Dec 21-26, 2026 (5 dates); those PBP candidates are therefore marked LIMITED_COVERAGE_INCONCLUSIVE. Historical seasons have no local PBP overlap; odds-microstructure candidates use the DuckDB-readable derived prop_lines export (NBA).

## Pass/fail gate and next branches

- Gate outcome: EDGE cells=0 of 295; DEPLOYABLE_FIX=False; verdict=NO EDGE.
- Next branch 1: test whether market-offset feature signal exists at all in a cleaner panel with real quotes and larger sample per sport, using only pregame features with verified timing; keep exact fee and date/game clustered inference.
- Next branch 2: evaluate calibration as a standalone deployment process (e.g., beta recalibration of the live model_p) on a long real-quote panel with external validation, without claiming ROI edge.

## 5-line verified summary (for findings owner; not appended to MASTER_FINDINGS.md)

1. OOS metric: historical kelly+beta pooled ROI 0.0000% vs historical logloss+raw -10.1038%; best eligible cell ROI 5.1746%.
2. 95% CI: see cells_all.csv clustered date/game CIs; primary historical kelly+beta date CI lower/upper in cells_all.csv; best cell date CI [-1.30%, 11.23%].
3. n: 139515 OOS leg-cells, 295 cells, 6 candidate tests.
4. Verdict: NO EDGE (edge cells 0/295; F3 coverage gate True).
5. Artifacts: research/freebuff_runs/fbq1007_ml_venn_abers_beta_focalloss.md, .json, .py, _preds.csv.
