# FBQ-404 — Joint Hysteresis + Empirical SLQ-028 RFQ Cut + Fill-Conditional Maker

**Verdict:** **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False); seed=4042026, N=3000, B=1000, horizons=[365, 730], smoke=False.

## 1. Protocol
- F1: train 2023-24 -> test 2024-25; F2: train 2023-24+2024-25 -> test 2025-26; Nov 28-29 excluded; paired 5-date circular block bootstrap.
- Streams: exact FBQ-378 S1-S4 OOS tickets from `fbq378_work/streams_cache.parquet`; top-3 per stream/date by score; exact $1-integer contracts; exact Kalshi ceil fees.
- P1_K050 = pure 0.50x fractional Kelly taker; P2_RFQ_BASE = FBQ-391 P5_RFQ_UP40_DN20 taker unadjusted; P2_RFQ_FLATH = same with flat empirical H RFQ cut (supplementary); P3_SLQ028_CUT = P5_RFQ taker with SLQ-028 empirical floored cut(M) surface; P4_MAKER_L / P4_MAKER_L1C = fill-conditional maker singles at bid L / bid+1c in Kelly phase + <25x SLQ-028 RFQ hybrid rollover.
- B0 in [10,50,250]; caps in [50,250,1000]; horizons 365/730d; no committed/pushed files.

## 2. SLQ-028 empirical cut surface
- <25x: n=12, waves=8, median cut=1.0854, wave CI95=[+1.0170, +1.1977] (floor >=1.0, applied as cost multiplier `price*cut`; SLQ-028 `price_direct=q/cut` sign bug documented).
- 25-100x: n=16, waves=8, median cut=1.4738, wave CI95=[+1.1998, +1.5919] (floor >=1.0, applied as cost multiplier `price*cut`; SLQ-028 `price_direct=q/cut` sign bug documented).
- 100-300x: n=18, waves=14, median cut=1.4244, wave CI95=[+1.2256, +1.7141] (floor >=1.0, applied as cost multiplier `price*cut`; SLQ-028 `price_direct=q/cut` sign bug documented).
- 300-1000x: n=28, waves=19, median cut=1.7064, wave CI95=[+1.3908, +2.0453] (floor >=1.0, applied as cost multiplier `price*cut`; SLQ-028 `price_direct=q/cut` sign bug documented).
- >=1000x: n=36, waves=19, median cut=4.0455, wave CI95=[+2.2366, +5.4948] (floor >=1.0, applied as cost multiplier `price*cut`; SLQ-028 `price_direct=q/cut` sign bug documented).
- Rollover 2-leg combo M=1/(price1*price2) ~1.3-1.7x, so it lies in `<25x` (S=1 decomposition stage); `cut` is a cost premium, not a discount.

## 3. F3 Dec-2026 real-Kalshi coverage and shadow maker audit
- F3 settled binary legs=53206, ET dates=18, gids=906, range=['2026-12-03', '2026-12-22'], coverage_gate=True; model_p rows=47345, Brier=0.13319171, realized hit=0.4990.
- F3 taker ROI all=-0.0471, band80-96=-0.0227 (n=14664).
- Shadow maker sim (read-only `shadow_quotes.db`): rows=9989, dates=10.
- fill_at_L: fill_rate=0.1261 CI_gid=[+0.1146, +0.1376], E[y|fill]=0.5273, E[y]=0.5057, adverse=+0.0216 CI_gid=[-0.0126, +0.0560], maker ROI filled=-0.0099 CI_gid=[-0.0612, +0.0403].
- fill_at_L+1c: fill_rate=0.6693 CI_gid=[+0.6448, +0.6940], E[y|fill]=0.5023, E[y]=0.5057, adverse=-0.0034 CI_gid=[-0.0105, +0.0032], maker ROI filled=-0.0111 CI_gid=[-0.0203, -0.0024].

## 4. Maker fill model table (empirical buckets; delta_use clipped at 0)
| Mode | Sport | Ask bin | spread_med | n_use | fill_rate | delta_emp | delta_use |
|---|---|---|---:|---:|---:|---:|---:|
| L | NBA | (0.50,0.70] | 0.01 | 228 | 0.162 | +0.0215 | +0.0000 |
| L | NBA | (0.70,0.80] | 0.01 | 367 | 0.302 | -0.0116 | -0.0116 |
| L | NBA | (0.80,0.85] | 0.02 | 112 | 0.054 | +0.1607 | +0.0000 |
| L | NBA | (0.85,0.90] | 0.02 | 204 | 0.074 | +0.0510 | +0.0000 |
| L | NBA | (0.90,0.96] | 0.02 | 248 | 0.052 | +0.0118 | +0.0000 |
| L | ALL | (0.50,0.70] | 0.01 | 921 | 0.218 | +0.0117 | +0.0000 |
| L | ALL | (0.70,0.80] | 0.01 | 610 | 0.248 | +0.0174 | +0.0000 |
| L | ALL | (0.80,0.85] | 0.01 | 282 | 0.191 | +0.0071 | +0.0000 |
| L | ALL | (0.85,0.90] | 0.02 | 297 | 0.071 | -0.0250 | -0.0250 |
| L | ALL | (0.90,0.96] | 0.02 | 380 | 0.045 | +0.0333 | +0.0000 |
| L1c | NBA | (0.50,0.70] | 0.01 | 228 | 0.969 | -0.0028 | -0.0028 |
| L1c | NBA | (0.70,0.80] | 0.01 | 367 | 0.995 | +0.0015 | +0.0000 |
| L1c | NBA | (0.80,0.85] | 0.02 | 112 | 0.518 | +0.0055 | +0.0000 |
| L1c | NBA | (0.85,0.90] | 0.02 | 204 | 0.456 | +0.0209 | +0.0000 |
| L1c | NBA | (0.90,0.96] | 0.02 | 248 | 0.391 | -0.0041 | -0.0041 |
| L1c | ALL | (0.50,0.70] | 0.01 | 921 | 0.970 | +0.0023 | +0.0000 |
| L1c | ALL | (0.70,0.80] | 0.01 | 610 | 0.987 | +0.0000 | +0.0000 |
| L1c | ALL | (0.80,0.85] | 0.01 | 282 | 0.986 | -0.0025 | -0.0025 |
| L1c | ALL | (0.85,0.90] | 0.02 | 297 | 0.441 | +0.0186 | +0.0000 |
| L1c | ALL | (0.90,0.96] | 0.02 | 380 | 0.353 | -0.0124 | -0.0124 |

## 5. Headline F1/F2 paired results (B0=$10, cap=$1000, 730d)
| Fold | Variant | Mean logW [95% CI] | Median bankroll | P(ruin) | p95 maxDD | Sharpe | P($10k) |
|---|---|---|---:|---:|---:|---:|---:|
| F1 | P0_FLAT1 | -2.271 [-2.5537, -1.9907] | $94.02 | 0.2497 | 1.000 | +0.677 | 0.0000 |
| F1 | P1_K050 | +5.683 [+5.2716, +6.0997] | $694440.88 | 0.2017 | 1.000 | +1.481 | 0.7983 |
| F1 | P2_RFQ_BASE | +7.470 [+7.3298, +7.6101] | $132117.08 | 0.0000 | 0.932 | +1.674 | 0.7047 |
| F1 | P2_RFQ_FLATH | +1.134 [+1.0244, +1.2546] | $10.00 | 0.0017 | 0.813 | +0.233 | 0.1070 |
| F1 | P3_SLQ028_CUT | -0.412 [-0.5434, -0.2911] | $10.00 | 0.0403 | 0.900 | +0.089 | 0.0253 |
| F1 | P4_MAKER_L | -0.307 [-0.4055, -0.2089] | $11.50 | 0.0287 | 0.872 | +0.282 | 0.0007 |
| F1 | P4_MAKER_L1C | +1.236 [+1.1941, +1.2755] | $31.71 | 0.0027 | 0.597 | +1.394 | 0.0007 |
| F2 | P0_FLAT1 | +2.632 [+2.5607, +2.6962] | $171.67 | 0.0107 | 0.648 | +2.417 | 0.0000 |
| F2 | P1_K050 | +10.706 [+10.5202, +10.8940] | $1238598.66 | 0.0367 | 0.847 | +3.057 | 0.9633 |
| F2 | P2_RFQ_BASE | +11.073 [+11.0521, +11.0923] | $706538.79 | 0.0000 | 0.749 | +3.316 | 0.9970 |
| F2 | P2_RFQ_FLATH | +2.104 [+1.9554, +2.2551] | $12.96 | 0.0000 | 0.591 | +1.033 | 0.1657 |
| F2 | P3_SLQ028_CUT | +5.108 [+4.9151, +5.2947] | $35.21 | 0.0023 | 0.707 | +1.973 | 0.4477 |
| F2 | P4_MAKER_L | +3.482 [+3.3703, +3.5891] | $37.98 | 0.0000 | 0.484 | +2.254 | 0.2410 |
| F2 | P4_MAKER_L1C | +7.364 [+7.3258, +7.4036] | $20882.09 | 0.0000 | 0.540 | +3.090 | 0.7530 |

## 6. Gate results and multiplicity
- Deployable cells: 0; EDGE cells: 0; F3 coverage gate: True.
- Deployable rule: Target variant must beat BOTH primary comparators P1_K050 and P2_RFQ_BASE in both F1 and F2 on paired log-wealth (paired diff>0, 5-date block bootstrap 95% CI lower>0, BH q<=0.05), with non-increasing ruin (paired ruin_diff<=0). Strict lower ruin was requested but is untestable against P2_RFQ_BASE when its ruin=0; non-increasing ruin is used and disclosed.
- EDGE rule: DEPLOYABLE FIX plus positive absolute mean log-wealth (>0, 95% CI lower>0, BH q_abs<=0.05) in both F1 and F2, plus F3 real-Kalshi coverage gate (>=15 ET dates and >=23,000 settled binary legs).
- Multiplicity: paired m=972, paired BH<=0.05=690, paired Holm<=0.05=645; absolute m=252, abs BH<=0.05=252.
- None: no target variant beats both P1_K050 and P2_RFQ_BASE on paired log-wealth with CI>0 and BH q<=0.05 in both F1 and F2 without increasing ruin.

## 7. F3 zero-refit sanity (model_p from quote_time_log, no refit; 18 ET dates)
| Variant | B0 | cap | Mean logW [95% CI] | P(ruin) | Median bankroll |
|---|---:|---:|---|---:|---:|
| P1_K050 | 10 | 250 | -6.9019 [-7.2337, -6.5852] | 0.487 | $2.15 |
| P1_K050 | 50 | 250 | -4.6501 [-4.9578, -4.3261] | 0.305 | $23.77 |
| P2_RFQ_BASE | 10 | 250 | -3.4042 [-3.6097, -3.2017] | 0.189 | $3.95 |
| P2_RFQ_BASE | 50 | 250 | -1.7600 [-1.9465, -1.5565] | 0.094 | $11.95 |
| P2_RFQ_FLATH | 10 | 250 | -2.8449 [-3.0503, -2.6432] | 0.149 | $4.99 |
| P2_RFQ_FLATH | 50 | 250 | -1.1934 [-1.3555, -1.0283] | 0.057 | $11.92 |
| P3_SLQ028_CUT | 10 | 250 | -3.8144 [-4.0233, -3.6045] | 0.212 | $3.86 |
| P3_SLQ028_CUT | 50 | 250 | -1.9086 [-2.1111, -1.6983] | 0.102 | $11.59 |
| P4_MAKER_L | 10 | 250 | -3.6398 [-3.8603, -3.4000] | 0.208 | $3.98 |
| P4_MAKER_L | 50 | 250 | +0.0317 [-0.0162, +0.0778] | 0.003 | $56.94 |
| P4_MAKER_L1C | 10 | 250 | -2.2673 [-2.4509, -2.0575] | 0.136 | $11.11 |
| P4_MAKER_L1C | 50 | 250 | +0.0539 [+0.0062, +0.1023] | 0.002 | $56.42 |

## 8. Limitations
- shadow_quotes.db simulation has only 10 ET dates / 9,989 rows (Dec-2026), so fill-conditional maker estimates are short and non-primary.
- P2_RFQ_BASE has zero ruin in key parent cells; strict lower ruin is infeasible, so gating uses non-increasing ruin (ruin_diff<=0) and discloses the relaxation.
- F3 Dec-2026 zero-refit audit has 18 ET dates and 53,206 binary legs; coverage gate passes, but it remains a diagnostic and not a substitute for OOS F1/F2.
- No claims use synthetic translated_main_fair; all price/fee checks use real-vig asks or real Kalshi asks plus exact fees.
- SLQ-028 cut is applied as a cost multiplier on effective price (floor 1.0), correcting the SLQ-028 direct price=q/cut direction error.
- Most rollover combos become invalid after the empirical cut, so P4 maker variants predominantly trade singles and hybrid rollover rarely fires.
- Bootstrap inference conditions on observed streams and empirical fill-model buckets; it does not model exchange queue position beyond the shadow quote-process proxy.
- Research only; no bets, APIs, live wiring, secrets, or writes outside research/freebuff_runs/.

## 9. Artifacts
- Script: `research/freebuff_runs/fbq404_joint_hysteresis_sub25x_empirical_rfq_cut_and_fill_conditional_maker_escape.py`
- JSON: `research/freebuff_runs/fbq404_joint_hysteresis_sub25x_empirical_rfq_cut_and_fill_conditional_maker_escape.json`
- Markdown: `research/freebuff_runs/fbq404_joint_hysteresis_sub25x_empirical_rfq_cut_and_fill_conditional_maker_escape.md`
