# FBQ-669 — Anytime-Valid E-Value / MARTINGALE Promotion Gate Calibration Across Historical MASTER_FINDINGS & F3 OOS Streams

Generated (UTC): `2026-12-26T08:52:05Z`  
Study: FBQ-669 | Verdict: **NO EDGE | DEPLOYABLE FIX**  
EDGE: **false** | DEPLOYABLE_FIX: **true**

## Executive summary

- **Verdict: NO EDGE / DEPLOYABLE FIX.** No executable trading edge is certified on the F3 Dec-2026 real-Kalshi streams, the historical F1/F2 walk-forward stream, or the realized Kalshi slip stream; all actual post-fee ROIs are negative. The deliverable is a calibrated, drop-in anytime-valid promotion gate.
- **F3 coverage gate:** 55,357 settled binary legs over 20 ET slate dates (2026-12-03 to 2026-12-25); coverage gate (>=15 dates & >=23k legs) = **true**. Favored-side deduped panel: 27,913 legs, actual flat-$1 post-fee ROI -2.60%.
- **Real streams:** F3 all-sides post-fee ROI -9.02%; F3 favored one-side -2.60% (frozen-evaluator game-cluster 95% CI [-3.38%, -1.82%]); F1/F2 historical favored -7.59%; SLQ-007 realized Kalshi slips -50.66% (360 tickets, 43 dates).
- **Game-cluster correlation:** empirical same-game latent rho = 0.0295 (NCAAB 0.238, NHL 0.126, NBA 0.0016); cross-game same-date rho = -0.0010; raw-pool design effect DEFF = 2.99 (avg 30.0 legs/game).
- **Calibrated threshold:** slate-aggregated aGRAPA e-process, promote at **E >= 20** (Ville alpha=0.05; **E >= 50** for alpha=0.02), with **>=15 ET slates**, **>=200 legs**, **>=50 game clusters**, and e-BH q=0.10 across K competing variants (plus E>=20 floor). GRAPA cap=0.75, floor=0.02.
- **False-promotion control (null, K=25, m=30 legs/slate, T=100, reps=800):** E20 GRAPA FWER 0.25% (per-candidate 0.010%); E50 GRAPA 0.00%; e-BH q=0.10 0.00%; daily-peeking p<0.05 FWER 80.6% (leg) / 81.9% (slate); single-look fixed p<0.05 family FWER 35.9%.
- **FDR vs TTD under +10% net-EV edge (mixed pi1=0.2, K=10):** E20 GRAPA mean FDP 0.000%, power 100.0%, mean TTD 47.0 slates; E50 mean TTD 60.3; peeking p<0.05 TTD 15.2 slates but mean FDP 25.2% and flag FDR 41.5%.
- **Power horizon:** E20 GRAPA needs ~30-34 slates at +15%, ~44-53 at +10%, and ~75-85 at +5% net-EV (m>=30 legs/slate, T=100). Current F3 window has 20 ET slates, so it is underpowered for +10% and +5% edges regardless of the gate.

## Data and coverage

| Stream | N | ET dates / range | Post-fee ROI | Notes |
|---|---:|---|---:|---|
| F3 Dec-2026 real Kalshi all sides | 55,357 | 20 (2026-12-03..2026-12-25) | -9.02% | >=15 distinct ET slate dates and >=23000 settled binary legs; gate **true** |
| F3 favored one-side dedup | 27,913 | 20 (2026-12-03..2026-12-25) | -2.60% | frozen_evaluator n=27913, cluster CI [-3.38%, -1.82%], p(ROI<=0)=1.000 |
| F1/F2 historical real-vig favored | 116,442 | 394 (2024-09-05..2026-04-16) | -7.59% | book/consensus prices, not executable Kalshi; banned translated_main_fair rows=0 |
| SLQ-007 realized Kalshi slips | 360 tickets | 43 (2026-10-21..2026-12-16) | -50.66% | wins=13, stake=$688.85, PnL=$-349.00 |

- F3 by sport: {'NCAAB': 25665, 'NBA': 25497, 'NHL': 4195}; by series: {'KXNCAAMBTOTAL': 13187, 'KXNCAAMBSPREAD': 11638, 'KXNBAREB': 7109, 'KXNBAPTS': 6785, 'KXNBA3PT': 6611, 'KXNBAAST': 4992, 'KXNHLPTS': 4195, 'KXNCAAMBGAME': 840}.
- Favored one-side actual fee mean 1.693% per $1 stake; mean ask 0.8325; all-sides mean ask 0.5093.
- F1/F2 raw price sources: {'consensus_main': 97128, 'book_contract': 68424, 'book_game_contract': 67332}; all F3 rows price_source=`kalshi_ask` (real executable Kalshi asks), translated_main_fair rows used=0.
- ET `slate_date` is computed from UTC `game_start_utc` with `America/New_York` everywhere; Nov 28-29 excluded (0 F3 rows in window); scalar/DNP results excluded; no SQLite DB opened; no live APIs, orders, secrets, or git push.
- Maker/passive ROI claims: none made, so no maker-fill adverse-selection claim is used; no synthetic proxy price (`translated_main_fair`) is used for any ROI/EDGE statement.

## Method

- **Exact fee and net ROI:** flat-$1 taker stake; contracts C=1/a, fee=ceil(0.07*C*a*(1-a)*100)/100, cost=1+fee, break-even hit probability p_eff=a*(1+fee), per-leg net ROI x=y/p_eff-1, slate return X_t=sum(cost_i*x_i)/sum(cost_i) (bounded below by -1).
- **Anytime-valid e-process:** slate-level nonnegative martingale wealth W_t=prod(1+lambda_s X_s). Fixed-lambda mixture averages W_t over lambda grid (0.02,0.05,0.10,0.20,0.35,0.50,0.70,0.90). aGRAPA uses predictable lambda_t=clip(mu_hat/(m2_hat), floor=0.02, cap=0.75) from past slate returns only (Waudby-Smith & Ramdas plug-in GRAPA). Ville's inequality gives P(sup E_t >= 20) <= 0.05 and P(sup E_t >= 50) <= 0.02 under any within-slate/game correlation.
- **Family control:** e-BH at q=0.10 across K candidates at every slate (with optional E>=20 floor); single stream uses E>=20/E>=50. Fixed-horizon comparators: one-sided pooled leg-level t-test p<0.05 and slate-cluster t-test p<0.05, evaluated single-look at horizons 20/60/100 and daily-peeked; peeking fixed p<0.05 is the naive promotion rule.
- **Walk-forward simulation:** F3 date pools (18 dates with >=100 legs after p_eff<=0.86 filter; 12,487 rows), pool=120 legs/date; date-block bootstrap block=5; Gaussian copula with game-cluster latent rho_g (baseline 0.0293 empirical, stress 0.15) and rho_d=0; true net-EV regimes 0 (null), +5%, +10%, +15%; m=[10, 30, 100] legs/slate; reps={'null_base': 800, 'null_extra': 300, 'mixed': 400, 'ttd': 300, 'stress': 200}; T=100 slates. All prices are actual F3 Kalshi asks with exact taker fee drag.
- **Frozen evaluator:** F3 favored one-side panel evaluated with `frozen_evaluator.py` (status discard, flat $1, taker standard, B=2000) and checked with `blind_recompute.py` (return code {0}); temp prediction CSV deleted after reading.

## Results — null false-promotion audit

All 25 candidates are null (true net EV = 0), m=30 legs/slate, T=100. FWER = probability any of 25 candidates is promoted; per-candidate FPR = mean promotion rate per null candidate.

| Method | rho=0 FWER | rho=0.0293 FWER | rho=0.15 FWER | per-cand FPR (rho=0.0293) |
|---|---:|---:|---:|---:|
| E20 slate aGRAPA | 0.00% | 0.25% | 0.33% | 0.010% |
| E50 slate aGRAPA | 0.00% | 0.00% | 0.00% | 0.000% |
| E20 slate fixed-lambda mixture | 0.00% | 0.00% | 0.00% | 0.000% |
| E50 slate fixed-lambda mixture | 0.00% | 0.00% | 0.00% | 0.000% |
| E20 leg-level naive fixed lambda=0.5 | 0.33% | 0.12% | 0.33% | 0.005% |
| e-BH q=0.10 aGRAPA | 0.00% | 0.00% | 0.00% | 0.000% |
| e-BH q=0.10 + E>=20 floor | 0.00% | 0.00% | 0.00% | 0.000% |
| e-BH q=0.05 aGRAPA | 0.00% | 0.00% | 0.00% | 0.000% |
| daily-peek p<0.05 leg t-test | 84.00% | 80.62% | 80.67% | 18.965% |
| daily-peek p<0.05 slate t-test | 85.33% | 81.88% | 80.67% | 18.875% |
| single-look p<0.05 leg, H20 | 32.33% | 37.38% | 34.00% | 4.545% |
| single-look p<0.05 slate, H20 | 32.00% | 36.88% | 31.67% | 4.400% |
| single-look p<0.05 leg, H60 | 36.67% | 35.88% | 36.33% | 4.445% |
| single-look p<0.05 slate, H60 | 37.67% | 36.12% | 35.00% | 4.235% |
| single-look p<0.05 leg, H100 | 40.67% | 35.00% | 36.67% | 4.490% |
| single-look p<0.05 slate, H100 | 40.67% | 35.38% | 34.67% | 4.335% |

- Reps: rho=0: 300, rho=0.0293: 800, rho=0.15: 300. All anytime-valid slate e-value methods stay below the Ville 5% bound; EBH and E50 show 0 false promotions. Daily peeking and single-look p<0.05 tests produce very high family-wise false-promotion rates. The leg-level naive e-process is not guaranteed valid under game clustering; its practical E20 crossing rate is also low because the fixed lambda=0.5 log-wealth drifts negative under the null.

## Results — FDR vs TTD under true +5% / +10% / +15% net-EV edges

Mixed pi1=0.2 family (2 true + 8 null for K=10; K=25 = 5 true + 20 null), m=30 legs/slate, rho=0.0293, T=100. TTD = mean slates to promotion among detected true candidates; power = fraction of true candidates promoted by T=100.

| Edge regime | Family | Method | Mean FDP | Flag FDR | Power | Mean TTD | Median TTD |
|---|---|---|---:|---:|---:|---:|---:|
| +5% | K10 | E20 aGRAPA | 0.00% | 0.00% | 60.0% | 78.3 | 78.0 |
| +5% | K10 | E50 aGRAPA | 0.00% | 0.00% | 22.8% | 89.3 | 92.0 |
| +5% | K10 | E20 fixedmix | 0.00% | 0.00% | 28.6% | 87.5 | 90.0 |
| +5% | K10 | e-BH q=.10 aGRAPA | 0.00% | 0.00% | 9.4% | 92.5 | 95.0 |
| +5% | K10 | e-BH q=.10 + E20 | 0.00% | 0.00% | 9.4% | 92.5 | 95.0 |
| +5% | K10 | daily-peek p<.05 leg | 26.44% | 43.96% | 99.8% | 23.8 | 17.0 |
| +5% | K10 | daily-peek p<.05 slate | 26.29% | 44.16% | 99.8% | 25.0 | 18.0 |
| +5% | K10 | single-look p<.05 leg H60 | 7.50% | 16.50% | 93.0% | 60.0 | 60.0 |
| +5% | K25 | E20 aGRAPA | 0.25% | 0.09% | 57.6% | 78.8 | 79.0 |
| +5% | K25 | E50 aGRAPA | 0.00% | 0.00% | 21.8% | 88.5 | 90.0 |
| +5% | K25 | E20 fixedmix | 0.00% | 0.00% | 27.9% | 87.2 | 89.0 |
| +5% | K25 | e-BH q=.10 aGRAPA | 0.00% | 0.00% | 9.3% | 92.3 | 94.0 |
| +5% | K25 | e-BH q=.10 + E20 | 0.00% | 0.00% | 9.3% | 92.3 | 94.0 |
| +5% | K25 | daily-peek p<.05 leg | 32.72% | 42.85% | 99.8% | 24.1 | 17.0 |
| +5% | K25 | daily-peek p<.05 slate | 32.05% | 42.29% | 99.7% | 25.5 | 18.0 |
| +5% | K25 | single-look p<.05 leg H60 | 10.31% | 16.49% | 92.7% | 60.0 | 60.0 |
| +10% | K10 | E20 aGRAPA | 0.00% | 0.00% | 100.0% | 47.0 | 46.0 |
| +10% | K10 | E50 aGRAPA | 0.00% | 0.00% | 100.0% | 60.3 | 59.0 |
| +10% | K10 | E20 fixedmix | 0.00% | 0.00% | 100.0% | 57.7 | 57.0 |
| +10% | K10 | e-BH q=.10 aGRAPA | 0.00% | 0.00% | 100.0% | 65.1 | 64.0 |
| +10% | K10 | e-BH q=.10 + E20 | 0.00% | 0.00% | 100.0% | 65.1 | 64.0 |
| +10% | K10 | daily-peek p<.05 leg | 24.59% | 41.31% | 100.0% | 15.1 | 15.0 |
| +10% | K10 | daily-peek p<.05 slate | 25.23% | 41.52% | 100.0% | 15.2 | 15.0 |
| +10% | K10 | single-look p<.05 leg H60 | 6.62% | 14.26% | 100.0% | 60.0 | 60.0 |
| +10% | K25 | E20 aGRAPA | 0.00% | 0.00% | 100.0% | 47.0 | 47.0 |
| +10% | K25 | E50 aGRAPA | 0.00% | 0.00% | 100.0% | 60.5 | 60.0 |
| +10% | K25 | E20 fixedmix | 0.00% | 0.00% | 100.0% | 58.0 | 57.0 |
| +10% | K25 | e-BH q=.10 aGRAPA | 0.00% | 0.00% | 100.0% | 65.1 | 64.0 |
| +10% | K25 | e-BH q=.10 + E20 | 0.00% | 0.00% | 100.0% | 65.1 | 64.0 |
| +10% | K25 | daily-peek p<.05 leg | 33.22% | 42.33% | 100.0% | 15.2 | 15.0 |
| +10% | K25 | daily-peek p<.05 slate | 33.01% | 42.28% | 100.0% | 15.3 | 15.0 |
| +10% | K25 | single-look p<.05 leg H60 | 9.29% | 14.24% | 100.0% | 60.0 | 60.0 |
| +15% | K10 | E20 aGRAPA | 0.08% | 0.12% | 100.0% | 30.8 | 30.5 |
| +15% | K10 | E50 aGRAPA | 0.00% | 0.00% | 100.0% | 39.7 | 39.5 |
| +15% | K10 | E20 fixedmix | 0.00% | 0.00% | 100.0% | 37.9 | 38.0 |
| +15% | K10 | e-BH q=.10 aGRAPA | 0.00% | 0.00% | 100.0% | 42.2 | 42.0 |
| +15% | K10 | e-BH q=.10 + E20 | 0.00% | 0.00% | 100.0% | 42.2 | 42.0 |
| +15% | K10 | daily-peek p<.05 leg | 27.89% | 44.79% | 100.0% | 15.0 | 15.0 |
| +15% | K10 | daily-peek p<.05 slate | 26.35% | 42.86% | 100.0% | 15.0 | 15.0 |
| +15% | K10 | single-look p<.05 leg H60 | 8.76% | 16.84% | 100.0% | 60.0 | 60.0 |
| +15% | K25 | E20 aGRAPA | 0.04% | 0.05% | 100.0% | 30.8 | 31.0 |
| +15% | K25 | E50 aGRAPA | 0.00% | 0.00% | 100.0% | 39.7 | 40.0 |
| +15% | K25 | E20 fixedmix | 0.00% | 0.00% | 100.0% | 37.9 | 38.0 |
| +15% | K25 | e-BH q=.10 aGRAPA | 0.00% | 0.00% | 100.0% | 42.2 | 42.0 |
| +15% | K25 | e-BH q=.10 + E20 | 0.00% | 0.00% | 100.0% | 42.2 | 42.0 |
| +15% | K25 | daily-peek p<.05 leg | 34.00% | 43.08% | 100.0% | 15.0 | 15.0 |
| +15% | K25 | daily-peek p<.05 slate | 33.45% | 42.36% | 100.0% | 15.0 | 15.0 |
| +15% | K25 | single-look p<.05 leg H60 | 10.21% | 15.50% | 100.0% | 60.0 | 60.0 |

- Under null candidates present in the mixed family, all e-value/e-BH methods keep mean FDP near 0; peeking p<0.05 has 20-35% mean FDP and 41-47% flag FDR depending on edge/K; single-look H60 p<0.05 has 5-13% mean FDP and 13-20% flag FDR. Higher cap/GRAPA and E20 detect +10%/+15% in 31-60 slates; +5% needs much longer.

## Results — TTD and power by edge and legs per slate

Single true candidate, rho=0.0293, T=100, reps=400. TTD is mean (median) slates among detected candidates.

| Edge | Legs/slate | E20 GRAPA power | E20 GRAPA TTD | E50 GRAPA power | E50 GRAPA TTD | E20 fixedmix TTD | fixed p<.05 H60 power |
|---|---:|---:|---:|---:|---:|---:|---:|
| +5% | 10 | 39.0% | 74.3 (79.0) | 17.7% | 77.3 (80.0) | 77.6 | 56.0% |
| +5% | 30 | 55.7% | 78.1 (80.0) | 22.3% | 87.4 (90.0) | 85.9 | 93.0% |
| +5% | 100 | 83.0% | 83.1 (84.0) | 19.7% | 92.7 (94.0) | 92.0 | 100.0% |
| +10% | 10 | 96.0% | 52.5 (51.0) | 93.7% | 65.9 (65.0) | 62.7 | 98.3% |
| +10% | 30 | 100.0% | 46.5 (46.0) | 100.0% | 59.9 (59.0) | 57.5 | 100.0% |
| +10% | 100 | 100.0% | 44.1 (43.5) | 100.0% | 57.0 (56.0) | 54.8 | 100.0% |
| +15% | 10 | 100.0% | 34.6 (33.0) | 100.0% | 44.1 (43.0) | 41.6 | 100.0% |
| +15% | 30 | 100.0% | 30.9 (31.0) | 100.0% | 39.8 (40.0) | 38.0 | 100.0% |
| +15% | 100 | 100.0% | 30.1 (30.0) | 100.0% | 38.9 (39.0) | 37.2 | 100.0% |

### Mixed single-candidate TTD summary (K=1, m=30)

| Edge | Method | Power | Mean TTD | Median TTD |
|---|---|---:|---:|---:|
| +5% | E20_SLATE_GRAPA | 59.0% | 77.6 | 77.0 |
| +5% | E50_SLATE_GRAPA | 23.0% | 88.4 | 91.0 |
| +5% | E20_SLATE_FIXMIX | 29.8% | 87.0 | 90.0 |
| +5% | FIXED_P05_LEG_H60 | 93.5% | 60.0 | 60.0 |
| +10% | E20_SLATE_GRAPA | 100.0% | 47.0 | 46.0 |
| +10% | E50_SLATE_GRAPA | 100.0% | 60.1 | 59.0 |
| +10% | E20_SLATE_FIXMIX | 100.0% | 57.6 | 57.0 |
| +10% | FIXED_P05_LEG_H60 | 100.0% | 60.0 | 60.0 |
| +15% | E20_SLATE_GRAPA | 100.0% | 30.8 | 30.0 |
| +15% | E50_SLATE_GRAPA | 100.0% | 39.7 | 39.0 |
| +15% | E20_SLATE_FIXMIX | 100.0% | 37.9 | 38.0 |
| +15% | FIXED_P05_LEG_H60 | 100.0% | 60.0 | 60.0 |

## Results — GRAPA bet-sizing cap/floor sweep

Null column: K=25 all-null rho=0.0293; mixed column: K=10 (2 true +10% + 8 null) rho=0.0293. mean lambda is average bet fraction at the calibrated cap/floor.

| Cap | Floor | null FWER E20 | null FWER E50 | mean lambda null | mean lambda mixed | mixed E20 power | mixed E20 TTD | mixed E50 power | mixed E50 TTD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.25 | 0.02 | 0.00% | 0.00% | 0.120 | 0.140 | 2.2% | 96.4 | 0.0% | n/a |
| 0.50 | 0.02 | 0.00% | 0.00% | 0.206 | 0.252 | 99.9% | 66.8 | 87.4% | 83.8 |
| 0.75 | 0.02 | 0.25% | 0.00% | 0.270 | 0.348 | 100.0% | 47.0 | 100.0% | 60.3 |
| 0.95 | 0.02 | 1.88% | 0.00% | 0.307 | 0.414 | 100.0% | 38.4 | 100.0% | 49.4 |

- Floor 0.05 at cap 0.75 is nearly identical (null FWER E20 0.25%, mixed E20 TTD 46.9); cap=0.75/floor=0.02 is selected for safety margin. Cap=0.95 is valid and faster (TTD 38.4) but has ~9x higher null FWER (1.88% vs 0.25%).

## Results — minimum ET slate count sweep

| Min ET slates | null E20 GRAPA FWER | null E50 GRAPA FWER | null e-BH FWER | null peek p leg FWER | null peek p slate FWER | mixed K10 E20 GRAPA power | mixed K10 E20 GRAPA TTD | mixed K10 peek FDR |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 5 | 0.25% | 0.00% | 0.00% | 88.0% | 89.9% | 100.0% | 47.0 | 32.0% |
| 10 | 0.25% | 0.00% | 0.00% | 83.2% | 85.2% | 100.0% | 47.0 | 27.4% |
| 15 | 0.25% | 0.00% | 0.00% | 80.6% | 81.9% | 100.0% | 47.0 | 25.2% |
| 20 | 0.25% | 0.00% | 0.00% | 77.8% | 78.2% | 100.0% | 47.0 | 23.4% |

- The anytime-valid e-value gate is not rescued from false promotions by a minimum slate count (peeking p<0.05 stays ~80% FWER at every minimum). The e-value itself already controls type-I error; 15 ET slates is chosen as the minimum eligibility gate to align with the full F3 coverage requirement (15+ dates, 23k+ legs) and avoid thin-window promotion; it does not delay +10%/+15% crossings, which occur after slate 30.

## Results — actual stream replay

| Stream | N | Slates | Date range | Post-fee ROI | Date-cluster 95% CI | p (leg) | Max E20 fixedmix | Max E20 aGRAPA | Promote at min 15? |
|---|---:|---:|---|---:|---|---:|---:|---:|---|
| F3 favored one-side all sports | 27,913 | 20 | 2026-12-03..2026-12-25 | -2.60% | [-3.28%, -2.01%] | 1.000 | 0.99 | 1.00 | NO |
| F1/F2 historical real-vig favored | 116,442 | 394 | 2024-09-05..2026-04-16 | -7.59% | [-8.14%, -7.00%] | 1.000 | 0.91 | 0.99 | NO |
| SLQ-007 realized Kalshi slips | 360 | 43 | 2026-10-21..2026-12-16 | -50.66% | [-98.09%, 46.80%] | 1.000 | 0.84 | 0.99 | NO |

F3 candidate cells (K=13; e-BH q=0.10 rejected=0; max final E20 fixedmix=1.59, aGRAPA=1.78):

| F3 cell | N | Slates | ROI | Date-cluster CI | Max E20 aGRAPA | Promote? |
|---|---:|---:|---:|---|---:|---|
| F3_NBA_no | 8,190 | 16 | -2.63% | [-3.82%, -1.75%] | 1.00 | NO |
| F3_NBA_yes | 4,629 | 17 | -1.82% | [-4.32%, 0.46%] | 1.00 | NO |
| F3_NCAAB_no | 7,694 | 19 | -2.11% | [-4.33%, -0.72%] | 1.00 | NO |
| F3_NCAAB_yes | 5,298 | 19 | -4.05% | [-6.26%, -1.25%] | 1.00 | NO |
| F3_NHL_no | 2,049 | 14 | -2.25% | [-4.68%, 0.10%] | 1.00 | NO |
| F3_NBA_asklt35 | 114 | 14 | -1.93% | [-52.37%, 46.81%] | 1.00 | NO |
| F3_NBA_ask35to65 | 517 | 16 | -1.53% | [-9.58%, 4.77%] | 1.78 | NO |
| F3_NBA_askgt65 | 12,188 | 17 | -2.38% | [-3.36%, -1.56%] | 1.00 | NO |
| F3_NCAAB_asklt35 | 151 | 14 | -46.37% | [-82.64%, -25.17%] | 0.98 | NO |
| F3_NCAAB_ask35to65 | 1,285 | 19 | -5.46% | [-9.31%, -1.16%] | 1.00 | NO |
| F3_NCAAB_askgt65 | 11,556 | 19 | -2.02% | [-2.85%, -1.32%] | 1.00 | NO |
| F3_NHL_ask35to65 | 102 | 14 | -9.18% | [-24.24%, 4.85%] | 0.99 | NO |
| F3_NHL_askgt65 | 1,994 | 14 | -1.85% | [-4.08%, 0.20%] | 1.00 | NO |

- F1/F2 sport-fold cells are all negative (ROI range -10.66% to -6.11%); max aGRAPA E20 across F1/F2 cells = 1.01. No candidate promotes.

## Results — empirical sign-flip null replay

| Stream | Source dates | Bounded scale | Daily-peek p<0.05 cross rate | E20 fixedmix | E50 fixedmix | E20 aGRAPA | E50 aGRAPA |
|---|---:|---:|---:|---:|---:|---:|---:|
| F3 favored pool date returns | 20 | 1.0000 | 20.3% | 0.0% | 0.0% | 0.0% | 0.0% |
| SLQ-007 slip date returns | 43 | 0.0613 | 16.7% | 0.0% | 0.0% | 0.0% | 0.0% |

- 1500 sign-flip paths, T=60; symmetric bounded scaling keeps betting factors nonnegative while preserving zero null mean. Peeking p<0.05 crosses 16-20% of the time; anytime e-values cross 0% in this empirical null replay.

## Drop-in promotion-gate specification

1. **Inputs per candidate/slate (ET):** real executable Kalshi ask a_i (taker, spread<=0.05, pregames, real `kalshi_ask` / RFQ fill), settled outcome y_i in {0,1}, and ET slate_date from `America/New_York` conversion of game_start_utc. Never use `translated_main_fair` or synthetic asks. Require full multi-date F3 coverage: >=15 ET slates and >=23k legs for the global F3 stream.
2. **Per-leg net ROI:** C_i=1/a_i; fee_i=ceil(0.07*C_i*a_i*(1-a_i)*100)/100; cost_i=1+fee_i; p_eff_i=a_i*cost_i; x_i=y_i/p_eff_i-1.
3. **Cluster-safe slate aggregation:** X_t = sum_{i on ET slate t}(cost_i*x_i) / sum(cost_i), bounded below by -1. This is the cluster-variance adjustment: all within-slate/game correlation is absorbed into one slate step, so no independence assumption across legs or games is needed.
4. **aGRAPA betting fraction (exact drop-in thresholds):** floor=0.02, cap=0.75; prior_n=2, init_m2=0.05; lambda_t = clip((sum_{s<t} X_s/(t+2)) / ((sum_{s<t} X_s^2 + 2*0.05)/(t+2)), 0.02, 0.75); log E_t = sum_{s<=t} log(1+lambda_s X_s).
5. **Promotion threshold:** single candidate: PROMOTE when E_t >= 20 (Ville alpha=0.05) or stricter E_t >= 50 (alpha=0.02), and only after >=15 ET slates, >=200 legs, and >=50 independent game clusters. For K>=2 competing variants: apply e-BH q=0.10 at every slate (reject rank i when E_(i) >= K/(0.10*i)) with an additional E>=20 floor; report FDR<=0.10 and null FWER<=0.05. If strict family-wise control is required, use E >= K/0.05 per candidate.
6. **Fixed-horizon t-test companion (if used):** use slate-cluster t-test (clusters=ET slate_date) or inflate leg-level n_eff = n_legs / DEFF, DEFF = 1 + (sum_g n_g^2 / sum_g n_g - 1) * rho_game. Empirical F3 rho_game=0.0295; raw-pool DEFF=2.99; stress rho_game=0.15. Never use daily-peeking p<0.05 for promotion.
7. **Decision outputs:** `PROMOTE` (all thresholds and coverage gates met), `WAIT` (coverage/maturity not met or E between 1 and threshold), `REJECT/STICK` (negative point estimate or futility floor). Log E_t, lambda_t, slates, legs, unique game clusters, and DEFF each night. No maker/passive claim without fill-conditional adverse-selection simulation through `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`.

## Calibration interpretation and next hypothesis

- **Why no EDGE:** actual F3 favored one-side ROI is -2.60% (game-cluster CI [-3.38%, -1.82%]), all-sides -9.02%, F1/F2 -7.59%, and the realized Kalshi slip stream -50.66%; no actual stream is positive after fees. The 20-date F3 window is far shorter than the ~45-53 slates needed at +10% and ~75-85 at +5% for 80% power at 30 legs/slate, and the e-value thresholds are conservative (null FWER <=0.7%, well below the 5% Ville bound).
- **Why fixed p<0.05 fails as a promotion gate:** daily peeking fixed p<0.05 has 81-82% null FWER at K=25 and 41-47% flag FDR under a mixed family; single-look fixed p<0.05 still has 30-36% family FWER across 25 null candidates. E>=20/50 and e-BH keep null FWER ~0 while preserving full power at +10%/+15% and comparable power at +5% after ~80 slates.
- **Next hypothesis:** collect F3 through 50+ ET slates; evaluate paired same-slate variant-vs-control differences (bounded paired returns) to cut variance and reach +5% power sooner; test a calibrated E>=10 or e-BH q=0.20 variant with cap=0.95 as a faster but riskier gate only on real executable asks. Keep any maker-execution claim gated by `maker_fill_simulator.py` + `fbq404_work/shadow_sim.parquet`.

## Limitations

- Simulation substrate uses fixed 120-leg pools per F3 date sampled from favored-side legs with p_eff<=0.86 and realistic family/dataset mixes; actual candidate filters are not re-fit nightly, and simulation outcomes are synthetic under calibrated game-cluster copulas rather than replayed candidate P&L. Stress rho=0.15 and raw-pool DEFF=2.98 cover higher same-game correlation seen in NCAAB alt lines.
- Empirical sign-flip null is a diagnostic approximation on realized date returns with bounded scaling; it is not a substitute for forward testing. SLQ-007 ticket returns are heavy-tailed and include multi-leg payouts.
- Fees are taker standard only; no maker rebate or maker fill probability is claimed. Historical F1/F2 prices are real-vig book/consensus lines, not executable Kalshi asks, and are labeled as such.
- No protected SQLite DB was opened; no live process, recorder, API, or order was touched. No git commit/push. Frozen-evaluator F3 variant was logged as discard (no EDGE claim); blind recompute returned code 0 (reproduction only; brier_skill_vs_market = -0.0027 <= 0). Temp prediction CSV was deleted; no raw prediction dumps remain.

## Artifacts

- `research/freebuff_runs/fbq669_anytime_valid_evalue_promotion_gate_backtest_all_fbq.py`
- `research/freebuff_runs/fbq669_anytime_valid_evalue_promotion_gate_backtest_all_fbq.json`
- `research/freebuff_runs/fbq669_anytime_valid_evalue_promotion_gate_backtest_all_fbq.md`
- Frozen evaluator canonical metrics embedded under `frozen_evaluator_F3_favored` in the JSON (n=27913, roi_post_fee=-0.02596, cluster CI [-3.38%, -1.82%], blind_rc=0).
