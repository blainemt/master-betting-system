# FBQ-758 — Return Ramps and Trade Acclimation Through Rotation Microstructure

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Research only; taker-only, no maker claim, no bets/orders/APIs/secrets; zero SQLite opened (derived parquet/pickle/json only). B=1000 clustered bootstrap by gid and ET date.

## Hypothesis (conditional vs parent generic curves)
- H_R1 (return ramp microstructure): returning player's previous-game first-stint length / closing-lineup use (PBP) and box proxies (prev-min ramp ratio vs pre-return baseline, prev-min trend, prev-starter) predict next-game minutes/prop-over better than games-since-return alone.
- H_R2 (mirror teammate): the bench player whose minutes spiked substituting for an absent starter (and, in PBP, who directly swapped with him) loses most when the starter returns.
- H_T1 (trade/shot-diet fit): newly traded/moved players whose prior-10 shot diet (3PAr, FT-rate, rim-share) matches the new team's prior-10 available diet acclimate faster than players with high diet overlap with same-position incumbents.
- H_T2 (post-break): post-break (>=4-day team gap) role changes persist only when first-substitution/minutes role also shifts — proxied by first-post-break-game minutes delta carried 1-3 games (PBP first-stint delta in supplement).
- Strongest counterargument: the market already prices typical ramps/acclimation (FBQ-717/734 nulls); any conditional cell is selection (prop panel = players who play) or multiple-testing noise. Tested vs B1_market_close and vs PARENT_GSR (generic gsr buckets), placebo permutation, BH/Holm over all cells, exact-fee real-ask ROI.

## Data & coverage
- fs_nba_base consensus-main panel after Nov28-29/DNP/range gates: 73140 YES rows (x2 sides in scoring); feature join=1.000; focal(ANY) rate=0.413, retwin=0.108, mirror>0=0.244, midseason-trade-window=0.001.
- PBP prev-game coverage by season: {'2023-24': 0.0, '2024-25': 0.0, '2025-26': 0.9837778155257346} (overall 0.317). Slim PBP = 2025-26 season only (~1,237 games), raw = 2026-27 partial (~344). **PBP-conditional prop models are therefore not walk-forward trainable for F1 (and F2 train has no PBP)** — including them in F1/F2 would leak the test season. Primary F1/F2 uses causal box proxies; PBP is a labelled within-2025-26 supplementary (below). This is a binding data limitation, stated plainly.
- Minutes mechanism (box, causal): return-first-game n=5012, mean min=22.538707102952912, stable(>5) mean=26.721849382938473; corr(next min, prev-min-ratio | return-window)=0.24504943508697394; mirror rows min-delta vs min_mean10=0.13713406264480324 (n=19971) vs non-mirror tm-return -0.5177460406111621 (n=18067); trade-window match hi/lo min-delta=-4.685532480246137/-0.6143419019525215, overlap corr=0.023633142886174463.
- PBP supplementary (2025-26, chronological half split, return-window only): n=3256, base(prev-min-ratio+min_mean10) test RMSE=7.1467914603350655 corr=0.7521196888675956; +prev first-stint/closing/Q4 RMSE=7.148479839409557 corr=0.7520189724371961; corr(next-min, prev-first-stint)=0.23818227604210418, corr(prev-closing)=0.3014139645229086. Supplementary only — does not enter the gate.
- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 frozen -> Dec-2026. Offset logistic anchored at logit(market fair), L2 ridge. Nov 28-29 excluded everywhere; ET dates; true-vig only (fair!=ask verified, zero translated_main_fair rows).

## Walk-forward results vs B1_market_close (dBrier<0 = model better)
- 68 cells (variants + univariates + placebo) x folds x scopes(ALL/FOCAL). Passing cells (both cluster CIs<0, BH q<=0.05, dLL<0): 0.

| variant | fold | scope | n | dBrier | CI_gid | CI_date | dLL | q_BH | q_Holm | vsParent |
|---|---|---|---:|---:|---|---|---:|---:|---:|---:|
| V_COMBINED_BOX | F2 | FOCAL | 9651 | -3.88e-04 | [-8.01e-04,-2.59e-05] | [-7.44e-04,-1.57e-05] | -7.94e-04 | 0.747 | 1.000 | -2.63e-04 |
| V_MIRROR | F2 | FOCAL | 9651 | -2.73e-04 | [-5.73e-04,+3.98e-05] | [-5.63e-04,+3.60e-05] | -5.62e-04 | 0.771 | 1.000 | -1.48e-04 |
| V_LUCK_SCHED | F2 | FOCAL | 9651 | -1.95e-04 | [-5.05e-04,+1.13e-04] | [-4.62e-04,+1.09e-04] | -4.01e-04 | 0.771 | 1.000 | -7.05e-05 |
| V_TRADE | F2 | FOCAL | 9651 | -1.92e-04 | [-4.87e-04,+8.16e-05] | [-4.48e-04,+9.27e-05] | -3.97e-04 | 0.771 | 1.000 | -6.72e-05 |
| U_MIRROR | F2 | FOCAL | 9651 | -1.77e-04 | [-3.42e-04,-9.75e-06] | [-3.41e-04,-1.68e-05] | -3.59e-04 | 0.747 | 1.000 | -5.16e-05 |
| PLACEBO_COMBINED | F2 | FOCAL | 9651 | -1.66e-04 | [-5.13e-04,+1.51e-04] | [-5.54e-04,+1.93e-04] | -3.30e-04 | 0.771 | 1.000 | -4.08e-05 |
| V_COMBINED_BOX | F2 | ALL | 23548 | -1.32e-04 | [-3.21e-04,+5.50e-05] | [-3.09e-04,+4.42e-05] | -2.69e-04 | 0.771 | 1.000 | -1.38e-04 |
| PARENT_GSR | F2 | FOCAL | 9651 | -1.25e-04 | [-3.94e-04,+1.43e-04] | [-3.70e-04,+1.41e-04] | -2.58e-04 | 0.771 | 1.000 | +0.00e+00 |
| V_BREAK | F2 | FOCAL | 9651 | -1.25e-04 | [-3.96e-04,+1.45e-04] | [-3.73e-04,+1.37e-04] | -2.57e-04 | 0.771 | 1.000 | +3.93e-07 |
| V_RAMP_MICRO | F2 | FOCAL | 9651 | -1.23e-04 | [-4.09e-04,+1.59e-04] | [-3.76e-04,+1.62e-04] | -2.53e-04 | 0.771 | 1.000 | +1.64e-06 |
| V_MIRROR | F2 | ALL | 23548 | -6.84e-05 | [-2.17e-04,+8.16e-05] | [-2.03e-04,+6.34e-05] | -1.41e-04 | 0.771 | 1.000 | -7.44e-05 |
| U_MIRROR | F2 | ALL | 23548 | -5.62e-05 | [-1.31e-04,+1.89e-05] | [-1.26e-04,+7.00e-06] | -1.14e-04 | 0.771 | 1.000 | -6.22e-05 |

Primary combined/parent ALL-scope cells:
- PARENT_GSR F1: n=25011 dBrier=+2.88e-04 CI_gid=[+7.12e-05,+5.06e-04] CI_date=[+6.55e-05,+4.93e-04] dLL=+5.77e-04 q_BH=1.000 vsParent=+0.00e+00
- PARENT_GSR F2: n=23548 dBrier=+5.99e-06 CI_gid=[-1.31e-04,+1.41e-04] CI_date=[-1.09e-04,+1.25e-04] dLL=+9.66e-06 q_BH=1.000 vsParent=+0.00e+00
- V_RAMP_MICRO F1: n=25011 dBrier=+3.62e-04 CI_gid=[+1.23e-04,+6.08e-04] CI_date=[+1.33e-04,+5.75e-04] dLL=+7.26e-04 q_BH=1.000 vsParent=+7.41e-05
- V_RAMP_MICRO F2: n=23548 dBrier=+5.27e-06 CI_gid=[-1.29e-04,+1.42e-04] CI_date=[-1.04e-04,+1.29e-04] dLL=+8.67e-06 q_BH=1.000 vsParent=-7.11e-07
- V_MIRROR F1: n=25011 dBrier=+3.47e-04 CI_gid=[+8.35e-05,+5.97e-04] CI_date=[+9.76e-05,+5.83e-04] dLL=+6.96e-04 q_BH=1.000 vsParent=+5.93e-05
- V_MIRROR F2: n=23548 dBrier=-6.84e-05 CI_gid=[-2.17e-04,+8.16e-05] CI_date=[-2.03e-04,+6.34e-05] dLL=-1.41e-04 q_BH=0.771 vsParent=-7.44e-05
- V_TRADE F1: n=25011 dBrier=+7.60e-04 CI_gid=[+4.53e-04,+1.10e-03] CI_date=[+4.42e-04,+1.11e-03] dLL=+1.55e-03 q_BH=1.000 vsParent=+4.73e-04
- V_TRADE F2: n=23548 dBrier=-4.62e-05 CI_gid=[-2.06e-04,+1.07e-04] CI_date=[-1.87e-04,+9.90e-05] dLL=-9.59e-05 q_BH=1.000 vsParent=-5.22e-05
- V_BREAK F1: n=25011 dBrier=+2.93e-04 CI_gid=[+7.31e-05,+5.10e-04] CI_date=[+6.61e-05,+5.06e-04] dLL=+5.88e-04 q_BH=1.000 vsParent=+5.19e-06
- V_BREAK F2: n=23548 dBrier=+6.06e-06 CI_gid=[-1.30e-04,+1.40e-04] CI_date=[-1.11e-04,+1.26e-04] dLL=+9.81e-06 q_BH=1.000 vsParent=+7.09e-08
- V_COMBINED_BOX F1: n=25011 dBrier=+1.96e-03 CI_gid=[+1.31e-03,+2.74e-03] CI_date=[+1.32e-03,+2.64e-03] dLL=+1.03e-02 q_BH=1.000 vsParent=+1.67e-03
- V_COMBINED_BOX F2: n=23548 dBrier=-1.32e-04 CI_gid=[-3.21e-04,+5.50e-05] CI_date=[-3.09e-04,+4.42e-05] dLL=-2.69e-04 q_BH=0.771 vsParent=-1.38e-04
- PLACEBO_COMBINED F1: n=25011 dBrier=+1.83e-03 CI_gid=[+1.19e-03,+2.56e-03] CI_date=[+1.19e-03,+2.49e-03] dLL=+6.12e-03 q_BH=1.000 vsParent=+1.54e-03
- PLACEBO_COMBINED F2: n=23548 dBrier=+3.66e-05 CI_gid=[-1.47e-04,+2.20e-04] CI_date=[-1.27e-04,+2.15e-04] dLL=+7.52e-05 q_BH=1.000 vsParent=+3.06e-05

Univariate creative candidates (ALL scope; families: rotation-micro, mirror, trade-diet, post-break, luck, schedule, market-micro):
- U_BREAK_ROLE F1: n=25011 dBrier=+3.05e-06 CI_gid=[-1.66e-05,+2.38e-05] q_BH=1.000
- U_BREAK_ROLE F2: n=23548 dBrier=+1.64e-07 CI_gid=[-3.47e-06,+3.80e-06] q_BH=1.000
- U_LUCK_EFG F1: n=25011 dBrier=+5.58e-06 CI_gid=[-4.01e-06,+1.51e-05] q_BH=1.000
- U_LUCK_EFG F2: n=23548 dBrier=+1.83e-05 CI_gid=[-9.06e-06,+4.65e-05] q_BH=1.000
- U_MIRROR F1: n=25011 dBrier=+4.61e-05 CI_gid=[-7.44e-05,+1.56e-04] q_BH=1.000
- U_MIRROR F2: n=23548 dBrier=-5.62e-05 CI_gid=[-1.31e-04,+1.89e-05] q_BH=0.771
- U_MKT_RET_MOVE F1: n=25011 dBrier=+9.91e-04 CI_gid=[+4.19e-04,+1.64e-03] q_BH=1.000
- U_MKT_RET_MOVE F2: n=23548 dBrier=-1.35e-06 CI_gid=[-5.14e-05,+5.01e-05] q_BH=1.000
- U_PREVSTARTER_RET F1: n=25011 dBrier=+2.53e-05 CI_gid=[-4.78e-05,+9.84e-05] q_BH=1.000
- U_PREVSTARTER_RET F2: n=23548 dBrier=+1.66e-05 CI_gid=[-3.38e-05,+6.37e-05] q_BH=1.000
- U_RAMP_PREVMINRATIO F1: n=25011 dBrier=+4.26e-06 CI_gid=[-1.77e-05,+2.65e-05] q_BH=1.000
- U_RAMP_PREVMINRATIO F2: n=23548 dBrier=+7.47e-06 CI_gid=[-1.73e-06,+1.95e-05] q_BH=1.000
- U_SCHED_RET_B2B F1: n=25011 dBrier=+4.65e-06 CI_gid=[-1.15e-05,+2.10e-05] q_BH=1.000
- U_SCHED_RET_B2B F2: n=23548 dBrier=+1.15e-06 CI_gid=[-6.78e-06,+9.23e-06] q_BH=1.000
- U_TRADE_MATCH F1: n=25011 dBrier=-2.08e-05 CI_gid=[-6.15e-05,+2.40e-05] q_BH=0.771
- U_TRADE_MATCH F2: n=23548 dBrier=-1.87e-05 CI_gid=[-5.45e-05,+1.29e-05] q_BH=0.771
- U_TRADE_OVERLAP F1: n=25011 dBrier=+5.07e-04 CI_gid=[+2.80e-04,+7.54e-04] q_BH=1.000
- U_TRADE_OVERLAP F2: n=23548 dBrier=-2.78e-05 CI_gid=[-1.03e-04,+5.21e-05] q_BH=0.898

## Fee-adjusted taker ROI (real asks, exact ceil fee, $10/bet; threshold train-selected)
- PARENT_GSR F1 thr=0.02: nBets=278 dates=73 ROI=-0.114 P&L=$-316 on $2780 CI_date=[-0.241,+0.031] CI_gid=[-0.240,+0.019] q_BH_roi=1.000
- PARENT_GSR F2 thr=0.03: nBets=0 dates=0 ROI=+nan P&L=$+0 on $0 CI_date=[+nan,+nan] CI_gid=[+nan,+nan] q_BH_roi=1.000
- V_COMBINED_BOX F1 thr=0.05: nBets=611 dates=85 ROI=-0.182 P&L=$-1113 on $6110 CI_date=[-0.267,-0.099] CI_gid=[-0.266,-0.101] q_BH_roi=1.000
- V_COMBINED_BOX F2 thr=0.03: nBets=70 dates=25 ROI=-0.224 P&L=$-157 on $700 CI_date=[-0.490,+0.020] CI_gid=[-0.495,+0.054] q_BH_roi=1.000
- V_RAMP_MICRO F1 thr=0.02: nBets=533 dates=98 ROI=-0.039 P&L=$-209 on $5330 CI_date=[-0.131,+0.057] CI_gid=[-0.136,+0.063] q_BH_roi=1.000
- V_RAMP_MICRO F2 thr=0.00: nBets=170 dates=61 ROI=-0.113 P&L=$-192 on $1700 CI_date=[-0.281,+0.054] CI_gid=[-0.268,+0.052] q_BH_roi=1.000
- V_MIRROR F1 thr=0.02: nBets=519 dates=102 ROI=-0.135 P&L=$-701 on $5190 CI_date=[-0.233,-0.049] CI_gid=[-0.223,-0.041] q_BH_roi=1.000
- V_MIRROR F2 thr=0.00: nBets=154 dates=49 ROI=-0.034 P&L=$-52 on $1540 CI_date=[-0.194,+0.132] CI_gid=[-0.203,+0.130] q_BH_roi=1.000
- V_TRADE F1 thr=0.03: nBets=488 dates=66 ROI=-0.205 P&L=$-1001 on $4880 CI_date=[-0.293,-0.122] CI_gid=[-0.289,-0.121] q_BH_roi=1.000
- V_TRADE F2 thr=0.00: nBets=255 dates=50 ROI=-0.073 P&L=$-186 on $2550 CI_date=[-0.235,+0.094] CI_gid=[-0.226,+0.088] q_BH_roi=1.000
- V_BREAK F1 thr=0.02: nBets=288 dates=72 ROI=-0.137 P&L=$-395 on $2880 CI_date=[-0.275,+0.005] CI_gid=[-0.268,-0.007] q_BH_roi=1.000
- V_BREAK F2 thr=0.03: nBets=0 dates=0 ROI=+nan P&L=$+0 on $0 CI_date=[+nan,+nan] CI_gid=[+nan,+nan] q_BH_roi=1.000

## F3 Dec-2026 (secondary execution check)
- {"attempted": true, "quote": {"files": 534, "pregame_rows": 3094528, "legs": 68815, "et_dates": 25, "d0": "2026-12-03", "d1": "2026-12-27"}, "results": {"rows": 31540, "dec2026": 31540, "settled_dates": 24}, "full_gate": true, "nba_raw_rows": 39862, "pid_match_rate": 0.9302657638984846, "feature_match_rate": 0.880843811892589, "n_scored_main": 7061, "et_dates": 16, "d_brier_vs_mid": 8.691265403440365e-05, "d_ll_vs_mid": 0.00020565965658921723, "roi_fixed03": {"n": 20, "roi": -0.7136651653192996, "ci_date": [-0.9333590937529105, -0.5616497593542572]}}
- F3 is secondary: EDGE requires both F1 and F2 first. Quote-log ET dates use game_date_pt (ET slate); UTC timestamps converted, never sliced. Full-coverage gate reported above.

## Verdict reasoning
- EDGE requires a non-parent variant whose ALL-scope cell passes score gate in BOTH F1 and F2 (dBrier & dLL<0, both cluster CIs<0, BH q<=0.05), beats PARENT_GSR point-wise in both folds, and train-selected-threshold ROI>0 with both cluster CI lowers>0 and >=50 bets in both folds. Passing-score cells=0; ROI-pass folds=[].
- Strongest counterargument outcome: see parent/placebo/combined rows above — if placebo magnitude rivals real variants or CIs cross 0 after BH/Holm, conditional microstructure does not beat the priced generic ramp (consistent with FBQ-717/734).
- **NO EDGE**. No deployment, no maker claim (maker adverse-selection sim not run because no maker ROI is claimed; taker-only).

## Files / reproducibility
- Script: research/freebuff_runs/fbq758_env_return_ramp_trade_rotation_microstructure.py (local numpy/pandas/duckdb; print = compact log only).
- Inputs read-only: fs_nba_base.parquet, fs_parlay_legs.parquet (guardrail source check: consensus_main), fbq491_work/box_all.pkl, data/nba_factors/summary_slim/*.json, data/raw/nba_v2/summary/*.json, research/model_continuous/quote_time_log/log/*.parquet, research/forward_tracker/results.jsonl. Zero SQLite opened.
- Note on legs file: fs_nba_base po/pu/nv_over are the consensus-main real-vig prices (fair!=ask for >99% rows, verified in-script); translated_main_fair rows were never touched.
