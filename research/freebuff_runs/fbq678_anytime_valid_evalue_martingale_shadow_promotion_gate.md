# FBQ-678 — Anytime-Valid E-Value & Betting-Martingale Sequential Gate

Generated (UTC): `2026-12-26T10:47:13Z`  
Study: FBQ-678 | Verdict: **NO EDGE**  
EDGE: **false** | DEPLOYABLE_FIX: **false**

## Executive summary

- **Verdict: NO EDGE.** Strict dual-baseline gate (F1/F2 vs B1_market_close, F3 vs Kalshi mid) fails: hist primary beats=False (cells=8), F3 beats Kalshi mid=False (cells=6), F3 taker ROI pass=False, maker AS-cut pass(coverage15)=False.
- **Optional-stopping / gate benchmark (4 sports):** per-candidate Ville e-value thresholds (E>=20/50) and exact family controls (Bonferroni E>=200, e-BH q=0.10) on Kelly-mixture LR e-values, fixed-lambda mixture, and WSR aGRAPA capital-process martingales. Pooled null family FWER: KELLY_E20=0.2525 KELLY_E50=0.0975 BONF_E200=0.0225 EBH_Q10_KELLY=0.0450 EBH_Q10_FIXMIX=0.0112 WSR_E20=0.0912 EBH_Q10_WSR=0.0212 (per-candidate FPR KELLY_E20=0.0299 WSR_E20=0.0100); daily-peek p<0.05 leg FWER=0.8662 slate=0.9000; gate null-control pass=True.
- **+5% genuine net-edge mixed family (pi1=0.2, K=10, m=30 legs/slate):** KELLY_MIX_E20 power=0.784 meanFDP=0.0052 TTD=47.4 slates; WSR_AGRAPA_E20 power=0.206 meanFDP=0.0092 TTD=64.1; daily-peek leg FDP=0.022 TTD=38.9.
- **F3 Dec-2026 coverage:** 28,629 YES legs / 20 ET slate dates (2026-12-03..2026-12-25); all sides 56,928 legs; gate(>=15 dates & >=23k legs)=**True**; ET recompute agreement 1.0000; sports present=['NBA', 'NCAAB', 'NHL'] (NFL absent from settled results.jsonl). Hist translated_main_fair rows used=0 (available 631,421).
- **Verification:** frozen_evaluator n=21596 brier_market=0.128864 brier_model=0.128942 brier_skill_vs_market=-0.000605; blind_recompute result=REPRO_OK_NO_EDGE promotion_edge=FAIL reproduction_ok=True.

## Data and coverage

| Panel | Rows | ET dates | Source / guardrail |
|---|---:|---:|---|
| F1/F2 real-vig YES legs | 157,644 | 11 sport-seasons | consensus_main/book_contract/book_game_contract; translated_main_fair used=0 |
| F3 Dec-2026 YES real Kalshi legs | 28,629 | 20 | quote_time_log + results.jsonl; spread<=0.05; exact ceil fees; ET slate_date; Nov28-29 excluded |
| F3 Dec-2026 all sides | 56,928 | 20 | real Kalshi asks; DNP/scalar excluded |
| shadow_sim maker diagnostic | 9,989 | 10 | fbq404_work/shadow_sim.parquet; <15 ET dates => diagnostic only |

- Hist by sport-season: `{'NBA|2023-24': 24582, 'NBA|2024-25': 25016, 'NBA|2025-26': 23548, 'NCAAB|2024-25': 16950, 'NCAAB|2025-26': 16716, 'NFL|2023-24': 12629, 'NFL|2024-25': 13568, 'NFL|2025-26': 14584, 'NHL|2023-24': 3981, 'NHL|2024-25': 3008, 'NHL|2025-26': 3062}`; gid overlaps F1=0 F2=0; sources=['book_contract', 'book_game_contract', 'consensus_main'].
- F3 by sport (all sides): `{'NBA': 26906, 'NCAAB': 25826, 'NHL': 4196}`; YES by sport: `{'NBA': 13519, 'NCAAB': 13008, 'NHL': 2102}`; series: `{'KXNCAAMBTOTAL': 6644, 'KXNCAAMBSPREAD': 5940, 'KXNBAREB': 3773, 'KXNBAPTS': 3602, 'KXNBA3PT': 3501, 'KXNBAAST': 2643, 'KXNHLPTS': 2102, 'KXNCAAMBGAME': 424}`.
- F3 candidate eval (causal online blend): rows=21,596, dates=17, warmup dates=3; by sport={'NBA': 12515, 'NCAAB': 7591, 'NHL': 1490}.

## Method

- **Kelly-optimal e-values (Grunwald safe test):** per leg with known null breakeven probability m=p_eff (real ask + exact ceil fee), LR against fixed alternatives q=m*(1+edge), edge grid {+3%,+4%,+5%,+6%,+8%}; mixture E_t=mean_j prod LR_{j,i} is a nonnegative martingale under H0 calibration/independence. Ville: P(sup E>=20)<=0.05 anytime.
- **Betting capital-process martingale (Waudby-Smith & Ramdas):** cluster-safe ET-slate aggregation X_t = sum(cost_i x_i)/sum(cost_i), x_i=y_i/p_eff_i-1 >= -1; predictable aGRAPA lambda_t=clip(mean_hat/var_hat,0.02,0.75) from past slates only; W_t=prod(1+lambda_t X_t) is a nonnegative supermartingale under H0 for arbitrary within-slate/game dependence; fixed-lambda Kelly mixture over [0.05..0.90] also reported.
- **Family control:** per-candidate Ville thresholds E>=20 (alpha=0.05) and E>=50 (alpha=0.02); exact family-wise Bonferroni threshold E>=K/alpha=200 (K=10, alpha=0.05) for the Kelly-mixture and WSR e-processes; e-BH at q=0.10 across K=10 candidates each slate on Kelly-mixture, fixed-mixture and WSR e-values (exact FDR control under arbitrary dependence at each slate; reported empirically under repeated peeking); min 15 ET slates before promotion. Candidate-level E>=20 alone is not family-wise: its per-candidate FPR is bounded by 0.05 while the family union bound is up to K/20.
- **Comparators:** naive daily-peeking one-sided p<0.05 (leg z-test and ET-slate cluster t-test) and single-look p<0.05 at horizon 60; demonstrates optional-stopping false positives.
- **Simulation substrate:** per-sport real p_eff/ask/cost templates (NBA/NCAAB/NHL from F3 real Kalshi asks, both sides, p_eff<=0.86; NFL from F2 real-vig YES-side book asks with exact Kalshi taker fee formula because F3 has no settled NFL results), game-cluster stress rho=0.10 on NBA template; K=10 family with pi1=0 (null) and pi1=0.2 (2 true candidates) injected multiplicative net edge (expected net ROI = edge) on 0%, +3%, +4%, +5%, +6%, +8%.
- **F1/F2 model arms:** strictly causal features (fs_parlay_legs prior-only f_* plus t2735u creative interactions; f_route/f_p_model/f_p_market excluded); exact discrete FFT PMF candidate per sport (inverse-characteristic NB/Normal for NBA/NFL/NHL; FFT convolution of causal rolling team-score PMFs for NCAAB totals/spreads/moneyline); main arm = logistic model with B1_market_close logit offset + logit(FFT PMF) + causal features, L2 tuned on internal chronological validation slice only.
- **F3 candidate:** causal expanding ET-date logistic recalibration of production model_p around Kalshi mid (fit on strictly prior dates only; first 3 dates warmup). Benchmark = Kalshi mid. Real-ask taker ROI uses exact ceil fees, spread<=0.05, DNP/scalar excluded. No combo/RFQ claims (single-leg study; nth-root smearing banned).

## Results — simulation: null false-discovery control (pooled across 4 sports)

| Method | Null FWER | Per-candidate FPR |
|---|---:|---:|
| KELLY_MIX_E20_LEG | 25.25% | 2.987% |
| KELLY_MIX_E50_LEG | 9.75% | 1.050% |
| BONF_E200_KELLY_LEG | 2.25% | 0.237% |
| EBH_Q10_KELLY_LEG | 4.50% | 0.475% |
| SLATE_FIXMIX_E20 | 8.62% | 0.963% |
| SLATE_FIXMIX_E50 | 3.25% | 0.350% |
| BONF_E200_FIXMIX | 0.38% | 0.037% |
| EBH_Q10_FIXMIX | 1.12% | 0.137% |
| WSR_AGRAPA_E20 | 9.12% | 1.000% |
| WSR_AGRAPA_E50 | 3.12% | 0.337% |
| BONF_E200_WSR | 0.75% | 0.075% |
| EBH_Q10_WSR | 2.12% | 0.237% |
| DAILY_PEEK_P05_LEG | 86.62% | 18.213% |
| DAILY_PEEK_P05_SLATE | 90.00% | 20.800% |
| SINGLE_LOOK_P05_H60_LEG | 34.62% | 4.175% |
| SINGLE_LOOK_P05_H60_SLATE | 37.88% | 4.487% |

## Results — simulation: mixed family (pi1=0.2, K=10) pooled across 4 sports

| Edge | Method | Power | Mean FDP | Flag FDR | Mean TTD (slates) |
|---|---|---:|---:|---:|---:|
| 0% | KELLY_MIX_E20_LEG | 2.9% | 3.27% | 80.57% | 53.2 |
| 0% | KELLY_MIX_E50_LEG | 0.9% | 3.01% | 83.85% | 71.1 |
| 0% | BONF_E200_KELLY_LEG | 0.1% | 1.62% | 91.67% | 67.0 |
| 0% | EBH_Q10_KELLY_LEG | 0.2% | 2.31% | 90.68% | 79.5 |
| 0% | SLATE_FIXMIX_E20 | 1.0% | 2.33% | 59.32% | 65.8 |
| 0% | SLATE_FIXMIX_E50 | 0.4% | 1.33% | 50.85% | 82.8 |
| 0% | BONF_E200_FIXMIX | 0.0% | 0.38% | 50.00% | None |
| 0% | EBH_Q10_FIXMIX | 0.1% | 0.83% | 45.00% | 75.5 |
| 0% | WSR_AGRAPA_E20 | 1.0% | 2.45% | 85.07% | 51.5 |
| 0% | WSR_AGRAPA_E50 | 0.4% | 1.35% | 55.27% | 72.7 |
| 0% | BONF_E200_WSR | 0.1% | 0.44% | 41.67% | 83.0 |
| 0% | EBH_Q10_WSR | 0.4% | 1.10% | 52.38% | 84.1 |
| 0% | DAILY_PEEK_P05_LEG | 16.1% | 3.29% | 82.27% | 36.7 |
| 0% | DAILY_PEEK_P05_SLATE | 18.7% | 3.28% | 82.00% | 35.2 |
| 0% | SINGLE_LOOK_P05_H60_LEG | 4.0% | 3.22% | 80.78% | 60.0 |
| 0% | SINGLE_LOOK_P05_H60_SLATE | 4.4% | 3.20% | 80.29% | 60.0 |
| 3% | KELLY_MIX_E20_LEG | 35.7% | 1.01% | 25.35% | 54.1 |
| 3% | KELLY_MIX_E50_LEG | 23.9% | 0.64% | 15.74% | 61.5 |
| 3% | BONF_E200_KELLY_LEG | 11.1% | 0.56% | 9.57% | 67.1 |
| 3% | EBH_Q10_KELLY_LEG | 17.5% | 0.51% | 11.60% | 64.8 |
| 3% | SLATE_FIXMIX_E20 | 5.1% | 1.51% | 36.05% | 70.1 |
| 3% | SLATE_FIXMIX_E50 | 2.1% | 0.89% | 27.52% | 72.4 |
| 3% | BONF_E200_FIXMIX | 0.4% | 0.29% | 22.50% | 72.8 |
| 3% | EBH_Q10_FIXMIX | 1.1% | 0.68% | 25.00% | 79.3 |
| 3% | WSR_AGRAPA_E20 | 5.9% | 1.57% | 39.14% | 64.4 |
| 3% | WSR_AGRAPA_E50 | 2.4% | 0.94% | 28.87% | 74.5 |
| 3% | BONF_E200_WSR | 0.7% | 0.38% | 25.00% | 77.2 |
| 3% | EBH_Q10_WSR | 1.1% | 0.94% | 35.28% | 74.3 |
| 3% | DAILY_PEEK_P05_LEG | 47.1% | 2.50% | 62.55% | 41.4 |
| 3% | DAILY_PEEK_P05_SLATE | 48.4% | 2.59% | 64.86% | 39.0 |
| 3% | SINGLE_LOOK_P05_H60_LEG | 20.0% | 1.99% | 49.39% | 60.0 |
| 3% | SINGLE_LOOK_P05_H60_SLATE | 20.6% | 2.02% | 50.08% | 60.0 |
| 4% | KELLY_MIX_E20_LEG | 58.8% | 0.67% | 16.96% | 52.1 |
| 4% | KELLY_MIX_E50_LEG | 44.2% | 0.36% | 9.03% | 60.0 |
| 4% | BONF_E200_KELLY_LEG | 25.9% | 0.18% | 4.13% | 66.4 |
| 4% | EBH_Q10_KELLY_LEG | 37.7% | 0.29% | 6.86% | 64.9 |
| 4% | SLATE_FIXMIX_E20 | 9.7% | 1.06% | 25.99% | 71.5 |
| 4% | SLATE_FIXMIX_E50 | 3.6% | 0.72% | 22.92% | 78.8 |
| 4% | BONF_E200_FIXMIX | 0.9% | 0.29% | 14.58% | 74.6 |
| 4% | EBH_Q10_FIXMIX | 1.9% | 0.41% | 16.07% | 77.2 |
| 4% | WSR_AGRAPA_E20 | 12.2% | 1.18% | 29.72% | 65.3 |
| 4% | WSR_AGRAPA_E50 | 4.2% | 0.77% | 23.03% | 71.9 |
| 4% | BONF_E200_WSR | 0.9% | 0.38% | 20.00% | 73.1 |
| 4% | EBH_Q10_WSR | 1.9% | 0.82% | 26.19% | 76.4 |
| 4% | DAILY_PEEK_P05_LEG | 55.9% | 2.33% | 58.30% | 39.6 |
| 4% | DAILY_PEEK_P05_SLATE | 57.6% | 2.42% | 60.63% | 38.4 |
| 4% | SINGLE_LOOK_P05_H60_LEG | 28.6% | 1.67% | 41.49% | 60.0 |
| 4% | SINGLE_LOOK_P05_H60_SLATE | 29.0% | 1.72% | 42.54% | 60.0 |
| 5% | KELLY_MIX_E20_LEG | 78.4% | 0.52% | 13.28% | 47.4 |
| 5% | KELLY_MIX_E50_LEG | 67.9% | 0.24% | 6.06% | 56.5 |
| 5% | BONF_E200_KELLY_LEG | 48.2% | 0.09% | 2.20% | 65.2 |
| 5% | EBH_Q10_KELLY_LEG | 63.0% | 0.20% | 5.14% | 60.6 |
| 5% | SLATE_FIXMIX_E20 | 17.8% | 0.84% | 20.40% | 71.2 |
| 5% | SLATE_FIXMIX_E50 | 7.2% | 0.50% | 14.84% | 77.1 |
| 5% | BONF_E200_FIXMIX | 2.0% | 0.22% | 7.32% | 83.0 |
| 5% | EBH_Q10_FIXMIX | 3.1% | 0.36% | 13.69% | 77.9 |
| 5% | WSR_AGRAPA_E20 | 20.6% | 0.92% | 22.69% | 64.1 |
| 5% | WSR_AGRAPA_E50 | 10.2% | 0.51% | 15.33% | 70.6 |
| 5% | BONF_E200_WSR | 2.1% | 0.31% | 10.56% | 81.3 |
| 5% | EBH_Q10_WSR | 5.0% | 0.49% | 16.89% | 77.0 |
| 5% | DAILY_PEEK_P05_LEG | 64.4% | 2.18% | 54.52% | 38.9 |
| 5% | DAILY_PEEK_P05_SLATE | 65.9% | 2.28% | 57.10% | 38.0 |
| 5% | SINGLE_LOOK_P05_H60_LEG | 37.8% | 1.40% | 34.78% | 60.0 |
| 5% | SINGLE_LOOK_P05_H60_SLATE | 37.7% | 1.46% | 36.28% | 60.0 |
| 6% | KELLY_MIX_E20_LEG | 92.2% | 0.45% | 11.53% | 41.5 |
| 6% | KELLY_MIX_E50_LEG | 84.6% | 0.19% | 4.90% | 49.9 |
| 6% | BONF_E200_KELLY_LEG | 71.8% | 0.06% | 1.47% | 60.5 |
| 6% | EBH_Q10_KELLY_LEG | 83.3% | 0.18% | 4.51% | 54.1 |
| 6% | SLATE_FIXMIX_E20 | 26.1% | 0.68% | 16.94% | 68.9 |
| 6% | SLATE_FIXMIX_E50 | 13.9% | 0.42% | 10.95% | 75.6 |
| 6% | BONF_E200_FIXMIX | 3.2% | 0.19% | 5.65% | 81.3 |
| 6% | EBH_Q10_FIXMIX | 7.8% | 0.23% | 9.19% | 79.8 |
| 6% | WSR_AGRAPA_E20 | 30.6% | 0.74% | 18.43% | 63.2 |
| 6% | WSR_AGRAPA_E50 | 17.4% | 0.43% | 11.45% | 70.8 |
| 6% | BONF_E200_WSR | 4.4% | 0.18% | 7.50% | 79.3 |
| 6% | EBH_Q10_WSR | 12.2% | 0.32% | 11.00% | 76.8 |
| 6% | DAILY_PEEK_P05_LEG | 72.4% | 2.05% | 51.29% | 38.3 |
| 6% | DAILY_PEEK_P05_SLATE | 73.3% | 2.16% | 54.18% | 36.6 |
| 6% | SINGLE_LOOK_P05_H60_LEG | 44.8% | 1.22% | 30.39% | 60.0 |
| 6% | SINGLE_LOOK_P05_H60_SLATE | 44.6% | 1.28% | 31.90% | 60.0 |
| 8% | KELLY_MIX_E20_LEG | 99.8% | 0.42% | 10.75% | 29.6 |
| 8% | KELLY_MIX_E50_LEG | 99.2% | 0.17% | 4.21% | 36.7 |
| 8% | BONF_E200_KELLY_LEG | 96.7% | 0.04% | 1.09% | 46.7 |
| 8% | EBH_Q10_KELLY_LEG | 99.2% | 0.19% | 4.79% | 39.1 |
| 8% | SLATE_FIXMIX_E20 | 48.1% | 0.41% | 9.97% | 65.9 |
| 8% | SLATE_FIXMIX_E50 | 33.0% | 0.25% | 6.10% | 72.2 |
| 8% | BONF_E200_FIXMIX | 13.3% | 0.08% | 2.53% | 80.3 |
| 8% | EBH_Q10_FIXMIX | 26.6% | 0.17% | 5.20% | 77.3 |
| 8% | WSR_AGRAPA_E20 | 47.1% | 0.45% | 11.24% | 60.3 |
| 8% | WSR_AGRAPA_E50 | 36.7% | 0.26% | 6.32% | 68.4 |
| 8% | BONF_E200_WSR | 17.0% | 0.09% | 3.34% | 77.3 |
| 8% | EBH_Q10_WSR | 32.4% | 0.23% | 6.72% | 72.9 |
| 8% | DAILY_PEEK_P05_LEG | 83.2% | 1.89% | 47.39% | 33.8 |
| 8% | DAILY_PEEK_P05_SLATE | 83.4% | 2.02% | 50.63% | 33.0 |
| 8% | SINGLE_LOOK_P05_H60_LEG | 57.9% | 0.95% | 23.86% | 60.0 |
| 8% | SINGLE_LOOK_P05_H60_SLATE | 58.2% | 0.99% | 24.94% | 60.0 |

### Per-sport mixed-family summary (+5% edge)

| Sport | Template | KELLY E20 power/FDP/TTD | WSR E20 power/FDP/TTD | daily-peek leg FDP/TTD |
|---|---|---|---|---|
| NBA | F3 Dec-2026 real Kalshi asks (both sides, spread<=0.05, p_eff<=0.86) | 83.5%/0.47%/44.8 | 14.2%/1.05%/59.7 | 2.17%/41.6 |
| NCAAB | F3 Dec-2026 real Kalshi asks (both sides, spread<=0.05, p_eff<=0.86) | 71.2%/0.53%/51.5 | 8.2%/1.50%/64.4 | 2.31%/43.7 |
| NHL | F3 Dec-2026 real Kalshi asks (both sides, spread<=0.05, p_eff<=0.86) | 80.2%/0.64%/46.2 | 15.2%/1.07%/55.5 | 2.31%/40.9 |
| NFL | F2 2025-26 real-vig NFL book asks (F3 NFL absent); exact Kalshi taker fee formul | 78.8%/0.46%/47.1 | 44.8%/0.05%/76.9 | 1.92%/29.4 |

### Cluster stress (NBA template, rho_game=0.10, reps=120)

| Method | Null FWER (rho=0.10) | +5% mixed FDP | +5% power |
|---|---:|---:|---:|
| KELLY_MIX_E20_LEG | 25.83% | 0.53% | 85.0% |
| KELLY_MIX_E50_LEG | 11.67% | 0.30% | 71.7% |
| BONF_E200_KELLY_LEG | 4.17% | 0.12% | 52.9% |
| EBH_Q10_KELLY_LEG | 7.50% | 0.24% | 68.8% |
| SLATE_FIXMIX_E20 | 8.33% | 1.17% | 9.6% |
| SLATE_FIXMIX_E50 | 1.67% | 1.11% | 2.9% |
| BONF_E200_FIXMIX | 0.83% | 0.83% | 0.4% |
| EBH_Q10_FIXMIX | 0.83% | 0.83% | 1.7% |
| WSR_AGRAPA_E20 | 7.50% | 1.33% | 7.9% |
| WSR_AGRAPA_E50 | 1.67% | 1.11% | 3.8% |
| BONF_E200_WSR | 0.83% | 0.83% | 0.4% |
| EBH_Q10_WSR | 0.83% | 0.83% | 1.7% |
| DAILY_PEEK_P05_LEG | 88.33% | 2.44% | 56.2% |
| DAILY_PEEK_P05_SLATE | 90.00% | 2.45% | 54.6% |
| SINGLE_LOOK_P05_H60_LEG | 41.67% | 2.01% | 21.7% |
| SINGLE_LOOK_P05_H60_SLATE | 40.83% | 2.18% | 17.5% |

## Results — F1/F2 walk-forward OOS vs B1_market_close (real-vig fair)

| Cell | n | Brier base | Brier model | dBrier | gid CI dBrier | q_Brier | dLL | q_LL | beats |
|---|---:|---:|---:|---:|---|---:|---:|---:|---|
| F1_YES_35-70_NBA | 24,463 | 0.24595 | 0.24601 | +0.00006 | [-0.0003,0.0005] | 0.9799 | +0.00012 | 0.9799 | False |
| F1_FAV_35-70_NBA | 24,743 | 0.24547 | 0.24552 | +0.00005 | [-0.0003,0.0004] | 0.9799 | +0.00009 | 0.9799 | False |
| F1_YES_35-70_NFL | 11,819 | 0.24756 | 0.24779 | +0.00023 | [-0.0009,0.0014] | 0.9799 | +0.00051 | 0.9799 | False |
| F1_FAV_35-70_NFL | 12,218 | 0.24644 | 0.24672 | +0.00028 | [-0.0008,0.0014] | 0.9799 | +0.00061 | 0.9799 | False |
| F1_YES_35-70_NHL | 2,875 | 0.24547 | 0.24590 | +0.00043 | [-0.0014,0.0022] | 0.9799 | +0.00096 | 0.9799 | False |
| F1_FAV_35-70_NHL | 2,990 | 0.24467 | 0.24517 | +0.00050 | [-0.0013,0.0022] | 0.9799 | +0.00116 | 0.9799 | False |
| F2_YES_35-70_NBA | 23,085 | 0.24602 | 0.24565 | -0.00037 | [-0.0006,-0.0001] | 0.1169 | -0.00076 | 0.1169 | False |
| F2_FAV_35-70_NBA | 23,365 | 0.24568 | 0.24531 | -0.00037 | [-0.0007,-0.0001] | 0.1169 | -0.00076 | 0.1169 | False |
| F2_YES_35-70_NFL | 14,399 | 0.24823 | 0.24853 | +0.00029 | [-0.0005,0.0011] | 0.9799 | +0.00060 | 0.9799 | False |
| F2_FAV_35-70_NFL | 14,540 | 0.24786 | 0.24818 | +0.00032 | [-0.0005,0.0011] | 0.9799 | +0.00066 | 0.9799 | False |
| F2_YES_35-70_NHL | 2,887 | 0.24383 | 0.24383 | +0.00000 | [-0.0015,0.0015] | 0.9799 | -0.00002 | 0.9799 | False |
| F2_FAV_35-70_NHL | 3,040 | 0.24141 | 0.24140 | -0.00001 | [-0.0014,0.0013] | 0.9799 | -0.00006 | 0.9799 | False |
| F2_YES_35-70_NCAAB | 13,931 | 0.24755 | 0.24750 | -0.00005 | [-0.0004,0.0003] | 0.9799 | -0.00009 | 0.9799 | False |
| F2_YES_80-95_NCAAB | 1,414 | 0.09096 | 0.09067 | -0.00029 | [-0.0006,-0.0000] | 0.3292 | -0.00115 | 0.3508 | False |
| F2_FAV_35-70_NCAAB | 13,944 | 0.24750 | 0.24745 | -0.00005 | [-0.0004,0.0003] | 0.9799 | -0.00009 | 0.9799 | False |
| F2_FAV_80-95_NCAAB | 1,416 | 0.09087 | 0.09059 | -0.00028 | [-0.0005,0.0000] | 0.3292 | -0.00114 | 0.3508 | False |

- Skipped cells: `[{'fold': 'F1', 'sport': 'NCAAB', 'train_n': 0, 'test_n': 16950, 'reason': 'insufficient train/test rows (NCAAB has no 2023-24 book_game_contract rows)'}]`.

## Results — F3 Dec-2026 causal online blend vs Kalshi mid

| Cell | n | Brier mid | Brier model | dBrier | gid CI dBrier | q_Brier | dLL | q_LL | beats |
|---|---:|---:|---:|---:|---|---:|---:|---:|---|
| F3_NBA_35-70 | 880 | 0.22793 | 0.22792 | -0.00001 | [-0.0006,0.0005] | 0.9799 | -0.00007 | 0.9799 | False |
| F3_NBA_80-95 | 2,452 | 0.10898 | 0.10903 | +0.00006 | [-0.0001,0.0003] | 0.9799 | +0.00035 | 0.9799 | False |
| F3_NCAAB_35-70 | 1,065 | 0.23412 | 0.23474 | +0.00062 | [-0.0006,0.0019] | 0.9799 | +0.00133 | 0.9799 | False |
| F3_NCAAB_80-95 | 1,515 | 0.09926 | 0.09951 | +0.00025 | [-0.0002,0.0008] | 0.9799 | +0.00090 | 0.9799 | False |
| F3_ALL_35-70 | 2,027 | 0.23115 | 0.23145 | +0.00030 | [-0.0004,0.0010] | 0.9799 | +0.00064 | 0.9799 | False |
| F3_ALL_80-95 | 3,970 | 0.10521 | 0.10534 | +0.00013 | [-0.0001,0.0004] | 0.9799 | +0.00056 | 0.9799 | False |

### F3 real-ask taker ROI arms (exact ceil fees, flat $1, DNP excluded)

- Edge diagnostic over 42,986 ticker-sides: max best edge=0.0489, mean=-0.0166, n(edge>0)=177, n(> -1c)=3478, n(> -2c)=15211.
| Arm | n | ROI | CI gid | CI date | p_cons | q |
|---|---:|---:|---|---|---:|---:|
| EDGE_SELECT | 177 | -0.1849 | [-0.3408,-0.0358] | [-0.3125,-0.0392] | 0.9895 | 1.0000 |
| FAVORED_ONE_SIDE | 21,596 | -0.0224 | [-0.0307,-0.0142] | [-0.0289,-0.0161] | 1.0000 | 1.0000 |
| ALL_YES_SIDE | 21,596 | -0.1074 | [-0.1498,-0.0682] | [-0.1399,-0.0754] | 1.0000 | 1.0000 |
| ALL_SIDES | 42,986 | -0.0934 | [-0.1133,-0.0741] | [-0.1045,-0.0817] | 1.0000 | 1.0000 |

### Gate replay — F3 favored one-side real-ask streams

| Stream | n | dates | ROI | max E (WSR) | max E (Kelly leg) | max E (fixmix) | promo E20 |
|---|---:|---:|---:|---:|---:|---:|---|
| F3_ALL_FAVORED_ONESIDE | 28,629 | 20 | -0.0257 | 1.000 | 1.000 | 1.000 | None |
| F3_NBA_FAVORED_ONESIDE | 13,519 | 17 | -0.0230 | 1.000 | 1.000 | 1.000 | None |
| F3_NCAAB_FAVORED_ONESIDE | 13,008 | 19 | -0.0291 | 1.000 | 1.000 | 1.002 | None |
| F3_NHL_FAVORED_ONESIDE | 2,102 | 14 | -0.0224 | 1.000 | 1.000 | 1.000 | None |
- F3 e-BH across 4 favored-side cells (q=0.10): rejected={}; max E by cell={'ALL': 0.999530475798074, 'NBA': 0.9991138974287687, 'NCAAB': 1.0001167709276328, 'NHL': 0.9992288998668959}.

### Gate replay — F1/F2 real-vig favored-side streams (proxy book asks; not executable)

| Stream | n | dates | ROI | max E (WSR) | max E (Kelly leg) | max E (fixmix) | promo E20 |
|---|---:|---:|---:|---:|---:|---:|---|
| F1F2_F1_POOLED_FAVORED | 63,164 | 198 | -0.0822 | 1.000 | 1.000 | 1.001 | None |
| F1F2_F1_NBA_FAVORED | 25,016 | 161 | -0.0877 | 1.001 | 1.206 | 1.025 | None |
| F1F2_F1_NFL_FAVORED | 13,568 | 49 | -0.0834 | 1.000 | 1.000 | 1.001 | None |
| F1F2_F1_NHL_FAVORED | 3,008 | 95 | -0.1158 | 1.000 | 1.000 | 1.000 | None |
| F1F2_F1_NCAAB_FAVORED | 21,572 | 149 | -0.0704 | 1.000 | 1.000 | 1.000 | None |
| F1F2_F2_POOLED_FAVORED | 60,417 | 196 | -0.0850 | 1.008 | 1.006 | 1.022 | None |
| F1F2_F2_NBA_FAVORED | 23,548 | 159 | -0.0882 | 1.000 | 1.000 | 1.000 | None |
| F1F2_F2_NFL_FAVORED | 14,584 | 48 | -0.0866 | 1.008 | 1.006 | 1.022 | None |
| F1F2_F2_NHL_FAVORED | 3,062 | 91 | -0.1049 | 1.000 | 1.000 | 1.000 | None |
| F1F2_F2_NCAAB_FAVORED | 19,223 | 145 | -0.0769 | 1.000 | 1.000 | 1.000 | None |

## Results — fill-conditional maker simulation (shadow_sim; 10 ET dates < 15 → diagnostic only)

- Rows=9,989, ET dates=10 (2026-12-08..2026-12-21), p_cand coverage=0.937, 15-date coverage met=False.
| Limit | Arm | fills | mean L | E[y|fill] | AS | AS CI gid | ROI (maker fee) | ROI CI gid |
|---|---|---:|---:|---:|---:|---|---:|---|
| bid | always | 1,260 | 0.5222 | 0.5270 | 0.0048 | [-0.0214,0.0311] | -0.0051 | [-0.0330,0.0209] |
| bid | edge_gated | 406 | 0.7161 | 0.7291 | 0.0130 | [-0.0329,0.0593] | 0.0030 | [-0.0402,0.0464] |
| bid | eprocess_gated | 1,260 | 0.5222 | 0.5270 | 0.0048 | [-0.0226,0.0328] | -0.0051 | [-0.0322,0.0222] |
| bid1c | always | 2,508 | 0.5096 | 0.5104 | 0.0007 | [-0.0167,0.0169] | -0.0092 | [-0.0266,0.0080] |
| bid1c | edge_gated | 369 | 0.7391 | 0.7371 | -0.0020 | [-0.0511,0.0466] | -0.0119 | [-0.0587,0.0310] |
| bid1c | eprocess_gated | 2,508 | 0.5096 | 0.5104 | 0.0007 | [-0.0167,0.0181] | -0.0092 | [-0.0265,0.0075] |

## Multiplicity

- Formal tests registered: 52 (F1/F2 Brier+LL, F3 Brier+LL, F3 ROI, maker diagnostic); BH q<=0.05: 0; Holm p<=0.05: 0.

| Test | p (one-sided) | q BH | p Holm |
|---|---:|---:|---:|
| F2_YES_35-70_NBA|ll | 0.0050 | 0.1169 | 1.0000 |
| F2_YES_35-70_NBA|brier | 0.0060 | 0.1169 | 1.0000 |
| F2_FAV_35-70_NBA|ll | 0.0085 | 0.1169 | 1.0000 |
| F2_FAV_35-70_NBA|brier | 0.0090 | 0.1169 | 1.0000 |
| F2_FAV_80-95_NCAAB|brier | 0.0340 | 0.3292 | 1.0000 |
| F2_YES_80-95_NCAAB|brier | 0.0380 | 0.3292 | 1.0000 |
| F2_FAV_80-95_NCAAB|ll | 0.0475 | 0.3508 | 1.0000 |
| F2_YES_80-95_NCAAB|ll | 0.0540 | 0.3508 | 1.0000 |
| F2_YES_35-70_NCAAB|brier | 0.4083 | 0.9799 | 1.0000 |
| F2_YES_35-70_NCAAB|ll | 0.4103 | 0.9799 | 1.0000 |
| F2_FAV_35-70_NCAAB|brier | 0.4253 | 0.9799 | 1.0000 |
| F2_FAV_35-70_NCAAB|ll | 0.4333 | 0.9799 | 1.0000 |

## Limitations and guardrails

- Historical F1/F2 Kalshi mids do not exist locally (quote_time_log starts 2026-12-03); F1/F2 are tested vs B1_market_close only and F3 vs Kalshi mid. The strict EDGE gate requires both; no EDGE/DEPLOYABLE claim is made. NCAAB F1 is structurally unavailable (no 2023-24 book_game_contract rows); F1 NCAAB skipped. F3 has no NFL settled results (sports present: NBA/NCAAB/NHL); NFL simulation template uses F2 real-vig book asks and is labeled proxy.
- Zero translated_main_fair rows used; fee schedule is exact ceil taker fee on F3 real asks; DNP/scalar excluded; ET slate_date recomputed from UTC game_start_utc (agreement 1.0); Nov 28-29 excluded; no SQLite opened (maker sim uses derived shadow_sim.parquet; raw shadow_quotes.db not present); no live wiring/API/secrets/bets/git push; temp prediction dumps deleted.
- No nth-root multi-leg RFQ smearing or naive independent pA*pB combo claims are made (single-leg study).

## Artifacts

- `research/freebuff_runs/fbq678_anytime_valid_evalue_martingale_shadow_promotion_gate.py`
- `research/freebuff_runs/fbq678_anytime_valid_evalue_martingale_shadow_promotion_gate.json`
- `research/freebuff_runs/fbq678_anytime_valid_evalue_martingale_shadow_promotion_gate.md`
- `research/freebuff_runs/MASTER_FINDINGS.md` (5-line verified summary appended)

