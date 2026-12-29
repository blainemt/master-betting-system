# FBQ-617: NFL Game-Script Conditional Correlation SGPs

**Verdict: NO EDGE**  (EDGE=False, DEPLOYABLE FIX=False; research only, zero live wiring)

## Pass/Fail Gate

| Gate | Result | Evidence |
|---|---|---|
| Beats `B1_market_close` F1 & F2 OOS Brier/log-loss (CI, BH q<=0.05) | **False** | strict variants {'COP_GAUSS': False, 'COP_T': False, 'RES_CORE': False, 'RES_CREATIVE': False, 'RES_FULL': False}; hist significant cells=0/160 |
| Beats Kalshi mid OOS on F1/F2/F3 | **False** | no NFL player-prop Kalshi-mid baseline exists (quote_time_log NFL prop rows=0; results.jsonl NFL rows=0) |
| Positive net-of-fee real-ask taker ROI on 15+ ET-date Dec-2026 F3 (CI>0, BH q<=0.05) | **False** | F3 certifiable=False; global quote_time_log ET dates=24 but 0 NFL prop series; derived 2026 props unsettled |
| Fill-conditional maker adverse-selection (CoS-064 Guardrail 3) | **Not eligible** | maker_fill_simulator on shadow_sim.parquet: rows=9989, NFL rows=0, dates=10 (diagnostic only) |
| **Final verdict** | **NO EDGE** | formal cells=240, BH q<=0.05 positive=0, Holm positive=0 |

## Coverage & Guardrails

- Prop panel rows raw=16396 valid real-vig main-line=16393; pair panel rows=7185 across 561 games and 145 ET dates; seasons={2023: 2147, 2024: 2508, 2025: 2530}; families={'dog_ml_dog_wr_over': 1714, 'fav_cover_dog_wr_over': 1671, 'fav_cover_dog_wr_rec_over': 1607, 'fav_ml_fav_rb_over': 555, 'dog_ml_dog_rb_over': 554, 'fav_cover_dog_wr1_over': 543, 'fav_cover_fav_rb_over': 541}.
- Real-vig prop ask = 1/over_decimal; fair_b = market_p (consensus_main); vig <= 0.05; `translated_main_fair` used=0 (absent from clean panel). Game close fair_a from two-way devigged `data/raw/nfl_games.csv` moneyline/spread odds; spread pushes excluded; clean-date vs ET gameday mismatches=0.
- Expanding WF: F1 train 2023 max date 2024-01-07 -> test 2024 min date 2024-09-05; F2 train 2023-24 max date 2025-01-05 -> test 2025 min date 2025-09-04; zero gid overlap in both folds.
- Exact one-contract taker fee ceil(0.07*P*(1-P)*100)/100; B=2000 cluster bootstrap by gid and ET date; BH+Holm over all 240 formal cells; Nov 28-29 ET excluded (0 rows in panel).
- PBP seasons=[2023, 2024, 2025, 2026] games=1040 valid plays=127113; participation snap rows=52941; player feature rows=19944. All priors use strictly earlier dates/games per key.

## Empirical Conditional Correlation & Joint Lift

- rho = Pearson phi between game-leg A outcome and prop-leg B outcome; lift_vs_B1 = observed P(A and B) / mean(fair_a*fair_b); B=1000 gid/ET-date cluster bootstrap.

| Family | Subset | n | games | P(A) | P(B) | P(A&B) | rho | rho CI gid | lift emp | mean B1 | lift vs B1 | CI gid | CI date |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---|---|
| fav_cover_dog_wr_over | overall | 1671 | 543 | 0.509 | 0.490 | 0.233 | -0.066 | [-0.111, -0.023] | 0.934 | 0.251 | 0.928 | [+0.836, +1.025] | [+0.829, +1.030] |
| fav_cover_dog_wr1_over | overall | 543 | 543 | 0.512 | 0.483 | 0.212 | -0.141 | [-0.220, -0.068] | 0.857 | 0.251 | 0.842 | [+0.710, +0.983] | [+0.713, +0.984] |
| fav_cover_dog_wr_rec_over | overall | 1607 | 542 | 0.508 | 0.470 | 0.239 | -0.001 | [-0.052, +0.047] | 0.999 | 0.247 | 0.967 | [+0.863, +1.081] | [+0.855, +1.076] |
| fav_cover_fav_rb_over | overall | 541 | 541 | 0.510 | 0.506 | 0.277 | 0.076 | [-0.009, +0.157] | 1.073 | 0.251 | 1.103 | [+0.948, +1.250] | [+0.965, +1.244] |
| fav_ml_fav_rb_over | overall | 555 | 555 | 0.683 | 0.501 | 0.364 | 0.094 | [+0.009, +0.176] | 1.064 | 0.330 | 1.102 | [+0.979, +1.219] | [+0.998, +1.217] |
| dog_ml_dog_rb_over | overall | 554 | 554 | 0.318 | 0.480 | 0.204 | 0.221 | [+0.145, +0.297] | 1.337 | 0.171 | 1.194 | [+1.005, +1.379] | [+1.000, +1.375] |
| dog_ml_dog_wr_over | overall | 1714 | 557 | 0.324 | 0.488 | 0.169 | 0.046 | [+0.002, +0.091] | 1.068 | 0.171 | 0.986 | [+0.850, +1.128] | [+0.840, +1.123] |
| fav_cover_dog_wr_over | spread=<3.5 | 645 | 209 | 0.516 | 0.504 | 0.247 | -0.055 | [-0.128, +0.018] | 0.948 | 0.252 | 0.980 | [+0.811, +1.144] | [+0.795, +1.161] |
| fav_cover_dog_wr_over | spread=3.5-7 | 673 | 221 | 0.556 | 0.484 | 0.248 | -0.085 | [-0.158, -0.012] | 0.922 | 0.250 | 0.991 | [+0.838, +1.158] | [+0.856, +1.140] |
| fav_cover_dog_wr_over | spread=>7 | 353 | 113 | 0.405 | 0.476 | 0.178 | -0.058 | [-0.161, +0.045] | 0.926 | 0.251 | 0.711 | [+0.522, +0.922] | [+0.494, +0.958] |
| fav_cover_dog_wr_over | env=dome | 502 | 164 | 0.530 | 0.538 | 0.267 | -0.073 | [-0.152, +0.006] | 0.937 | 0.251 | 1.064 | [+0.870, +1.261] | [+0.877, +1.278] |
| fav_cover_dog_wr_over | env=outdoor | 1169 | 379 | 0.500 | 0.470 | 0.218 | -0.066 | [-0.119, -0.011] | 0.930 | 0.251 | 0.869 | [+0.767, +0.986] | [+0.752, +0.981] |
| fav_cover_dog_wr_over | env=bad_weather | 150 | 50 | 0.647 | 0.513 | 0.340 | 0.034 | [-0.118, +0.196] | 1.024 | 0.252 | 1.350 | [+0.995, +1.725] | [+1.013, +1.714] |
| fav_cover_fav_rb_over | spread=<3.5 | 207 | 207 | 0.527 | 0.512 | 0.314 | 0.178 | [+0.051, +0.307] | 1.165 | 0.251 | 1.249 | [+0.978, +1.493] | [+1.012, +1.480] |
| fav_cover_fav_rb_over | spread=3.5-7 | 220 | 220 | 0.541 | 0.486 | 0.273 | 0.039 | [-0.108, +0.178] | 1.037 | 0.252 | 1.084 | [+0.851, +1.317] | [+0.889, +1.296] |
| fav_cover_fav_rb_over | spread=>7 | 114 | 114 | 0.421 | 0.535 | 0.219 | -0.024 | [-0.196, +0.166] | 0.973 | 0.251 | 0.872 | [+0.593, +1.188] | [+0.582, +1.189] |
| fav_cover_fav_rb_over | env=dome | 165 | 165 | 0.521 | 0.491 | 0.273 | 0.068 | [-0.088, +0.224] | 1.066 | 0.251 | 1.087 | [+0.844, +1.351] | [+0.839, +1.359] |
| fav_cover_fav_rb_over | env=outdoor | 376 | 376 | 0.505 | 0.513 | 0.279 | 0.080 | [-0.021, +0.185] | 1.077 | 0.252 | 1.109 | [+0.930, +1.289] | [+0.953, +1.284] |
| fav_cover_fav_rb_over | env=bad_weather | 48 | 48 | 0.667 | 0.583 | 0.354 | -0.149 | [-0.399, +0.137] | 0.911 | 0.253 | 1.402 | [+0.905, +1.961] | [+0.915, +1.893] |
| dog_ml_dog_rb_over | spread=<3.5 | 217 | 217 | 0.392 | 0.507 | 0.253 | 0.225 | [+0.092, +0.349] | 1.276 | 0.219 | 1.156 | [+0.919, +1.425] | [+0.896, +1.433] |
| dog_ml_dog_rb_over | spread=3.5-7 | 223 | 223 | 0.283 | 0.480 | 0.179 | 0.195 | [+0.070, +0.316] | 1.323 | 0.163 | 1.104 | [+0.804, +1.448] | [+0.813, +1.393] |
| dog_ml_dog_rb_over | spread=>7 | 114 | 114 | 0.246 | 0.430 | 0.158 | 0.246 | [+0.067, +0.428] | 1.496 | 0.095 | 1.671 | [+0.995, +2.390] | [+1.004, +2.401] |
| dog_ml_dog_rb_over | env=dome | 165 | 165 | 0.327 | 0.455 | 0.182 | 0.141 | [-0.016, +0.286] | 1.222 | 0.179 | 1.017 | [+0.721, +1.337] | [+0.738, +1.344] |
| dog_ml_dog_rb_over | env=outdoor | 389 | 389 | 0.314 | 0.491 | 0.213 | 0.256 | [+0.160, +0.351] | 1.386 | 0.167 | 1.275 | [+1.041, +1.523] | [+1.060, +1.480] |
| dog_ml_dog_rb_over | env=bad_weather | 50 | 50 | 0.200 | 0.600 | 0.160 | 0.204 | [-0.058, +0.426] | 1.333 | 0.158 | 1.010 | [+0.385, +1.713] | [+0.428, +1.602] |

## Causal Pregame Script Features (nonnull rate)

| Feature | 2023 | 2024 | 2025 |
|---|---|---|---|
| coach_trail_pass_slope_prior | 1.00 | 1.00 | 1.00 |
| rb_bellcow_snap_share | 1.00 | 1.00 | 1.00 |
| opp_pass_funnel_prior | 1.00 | 1.00 | 1.00 |
| team_trail10_nohuddle_spike_prior | 1.00 | 1.00 | 1.00 |
| wr_slot_garbage_tgt_delta_prior | 1.00 | 1.00 | 1.00 |
| rb_clockkill_cannibal_prior | 1.00 | 1.00 | 1.00 |
| pl_garbage_tgt_share_prior | 1.00 | 1.00 | 1.00 |
| pl_garbage2h_tgt_share_prior | 1.00 | 1.00 | 1.00 |

## F1/F2 Out-of-Sample vs `B1_market_close` (pooled pair rows)

- delta = baseline loss - model loss; positive is better. COP_GAUSS/COP_T are copulas on market marginals with train-MLE family rho/nu; RES_CORE/RES_CREATIVE/RES_FULL are offset-logit residuals on logit(B1) with core/creative features + family dummies.

| Fold | Variant | n | Brier B1 | Brier mod | dBrier | CI gid | dBrier CI date | dLL gid | dLL CI gid | q BH (Brier/dLL) |
|---|---|---:|---:|---:|---:|---|---|---|---|---|
| F1 | COP_GAUSS | 2508 | 0.1765 | 0.1762 | +0.00030 | [-0.0006, +0.0011] | [-0.0005, +0.0011] | +0.00076 | [-0.0013, +0.0029] | 1.000 / 1.000 |
| F1 | COP_T | 2508 | 0.1765 | 0.1762 | +0.00030 | [-0.0006, +0.0012] | [-0.0004, +0.0012] | +0.00077 | [-0.0014, +0.0029] | 1.000 / 1.000 |
| F1 | RES_CORE | 2508 | 0.1765 | 0.1766 | -0.00014 | [-0.0015, +0.0012] | [-0.0014, +0.0013] | -0.00025 | [-0.0035, +0.0030] | 1.000 / 1.000 |
| F1 | RES_CREATIVE | 2508 | 0.1765 | 0.1788 | -0.00226 | [-0.0039, -0.0006] | [-0.0038, -0.0007] | -0.00644 | [-0.0107, -0.0023] | 1.000 / 1.000 |
| F1 | RES_FULL | 2508 | 0.1765 | 0.1793 | -0.00280 | [-0.0046, -0.0010] | [-0.0044, -0.0012] | -0.00779 | [-0.0129, -0.0029] | 1.000 / 1.000 |
| F2 | COP_GAUSS | 2530 | 0.1644 | 0.1646 | -0.00028 | [-0.0011, +0.0007] | [-0.0011, +0.0006] | -0.00058 | [-0.0027, +0.0015] | 1.000 / 1.000 |
| F2 | COP_T | 2530 | 0.1644 | 0.1646 | -0.00029 | [-0.0011, +0.0006] | [-0.0011, +0.0005] | -0.00061 | [-0.0027, +0.0017] | 1.000 / 1.000 |
| F2 | RES_CORE | 2530 | 0.1644 | 0.1648 | -0.00049 | [-0.0016, +0.0007] | [-0.0015, +0.0006] | -0.00117 | [-0.0037, +0.0018] | 1.000 / 1.000 |
| F2 | RES_CREATIVE | 2530 | 0.1644 | 0.1648 | -0.00043 | [-0.0015, +0.0006] | [-0.0014, +0.0006] | -0.00103 | [-0.0034, +0.0014] | 1.000 / 1.000 |
| F2 | RES_FULL | 2530 | 0.1644 | 0.1649 | -0.00051 | [-0.0018, +0.0007] | [-0.0017, +0.0007] | -0.00126 | [-0.0041, +0.0016] | 1.000 / 1.000 |

### Selection Hidden Lock (p_model >= combo ask + exact ceil taker fee; empirical RFQ 2-leg cut)

- RFQ empirical 2-leg cut = 1.0381 (NFL priced tickets=15, median raw ratio=2.0131, median per-leg cut=1.0189). Combo ask = ask_a*ask_b*cut; all-pairs post-fee ROI is shown for context (not a selection claim).

| Fold | Variant | n sel | hit sel | ROI sel post-fee | CI gid | all-pairs ROI | CI gid |
|---|---|---:|---:|---:|---|---:|---|
| F1 | COP_GAUSS | 1 | 0.0000 | n/a | n/a | -17.77% | [-0.2650, -0.0970] |
| F1 | COP_T | 1 | 0.0000 | n/a | n/a | -17.77% | [-0.2595, -0.0930] |
| F1 | RES_CORE | 124 | 0.2823 | -12.91% | [-0.3886, +0.1634] | -17.77% | [-0.2594, -0.0934] |
| F1 | RES_CREATIVE | 90 | 0.2556 | -18.89% | [-0.4852, +0.1335] | -17.77% | [-0.2584, -0.0933] |
| F1 | RES_FULL | 153 | 0.2418 | -22.72% | [-0.4638, +0.0395] | -17.77% | [-0.2602, -0.0885] |
| F2 | COP_GAUSS | 0 | n/a | n/a | n/a | -25.55% | [-0.3268, -0.1816] |
| F2 | COP_T | 0 | n/a | n/a | n/a | -25.55% | [-0.3265, -0.1865] |
| F2 | RES_CORE | 22 | 0.1818 | -41.67% | [-1.0000, +0.2558] | -25.55% | [-0.3271, -0.1803] |
| F2 | RES_CREATIVE | 12 | 0.0833 | -75.48% | [-1.0000, -0.0950] | -25.55% | [-0.3242, -0.1817] |
| F2 | RES_FULL | 24 | 0.3750 | 20.26% | [-0.5526, +0.8873] | -25.55% | [-0.3291, -0.1827] |

### Best Formal Cells

- Best hist B1 cell: fold=F2 variant=RES_FULL subset=dog_ml_dog_rb_over metric=logloss cluster=date_et effect=0.00825 CI=[+0.00001, +0.01815] q_bh=0.2649.
- Best selection ROI cell: fold=F2 variant=RES_FULL subset=fav_cover_fav_rb_over cluster=gid n_sel=13 ROI=25.69% CI=[-0.5027, +1.2573] q_bh=1.0000.
- Formal multiplicity: 240 cells; positive BH q<=0.05 = 0; positive Holm q<=0.05 = 0.

## RFQ Empirical Multiplier Audit

- `data/real_kalshi_combos.jsonl` lines=1820, NFL-containing legs files=96; NFL priced tickets excl Nov 28-29 ET = 15 (before exclusion 15).
- Combo price / product(leg yes_ask): median=2.0131 (q25=1.0250, q75=5.1995); geometric per-leg cut median=1.0189; 2-leg cut median=1.0381 (q25=1.0023, q75=1.0666).
- Stress cuts used in JSON: none=1.0, empirical_2leg=1.0381, constant 1.0854 per-leg squared=1.1781, raw median ratio=2.0131.

## F3 Dec-2026 Real-Ask Coverage Audit

- Global `quote_time_log`: rows=2995618, tickers=65606, ET dates=24, Nov 28-29 ET rows=0; global 15+ dates / 23k+ leg gate=True.
- NFL series in quote_time_log: [{"series": "KXNFLGAME", "rows": 5280, "tickers": 78, "et_dates": 12}, {"series": "KXNFLSPREAD", "rows": 67870, "tickers": 1002, "et_dates": 12}, {"series": "KXNFLTOTAL", "rows": 50160, "tickers": 741, "et_dates": 12}]; NFL player-prop quote rows=0; NFL quote ET dates (excl Nov 28-29)=12.
- `results.jsonl`: rows=30802, NFL rows=0, NFL settled yes/no=0.
- Derived kalshi_2026 NFL player props: {"rows": 3725, "dates": 5, "games": 16, "settled_outcomes_available": 0}; by market=[{"market": "player_pass_yds", "rows": 287, "tickers": 16, "min_date": "2026-12-24", "max_date": "2026-12-28", "dates": 5}, {"market": "player_reception_yds", "rows": 1723, "tickers": 16, "min_date": "2026-12-24", "max_date": "2026-12-28", "dates": 5}, {"market": "player_receptions", "rows": 989, "tickers": 14, "min_date": "2026-12-24", "max_date": "2026-12-27", "dates": 4}, {"market": "player_rush_yds", "rows": 726, "tickers": 16, "min_date": "2026-12-24", "max_date": "2026-12-28", "dates": 5}].
- **F3 certifiable=False; Kalshi-mid NFL prop baseline available=False.** No 15+ ET-date settled NFL player-prop real-ask panel exists; no F3 taker ROI or Kalshi-mid comparison can be constructed.

## Maker Fill-Conditional Simulation Check (CoS-064 Guardrail 3)

- `maker_fill_simulator.py` standardize_shadow_cache on `fbq404_work/shadow_sim.parquet`: total rows=9989, sport counts={"NBA": 5536, "NCAAB": 3889, "NHL": 564}, slate dates=10, NFL rows=0, NFL dates=0.
- Maker gate eligible=False; diagnostic only, no maker ROI/adverse-selection claim possible.

## Frozen Evaluator & Blind Recompute (Primary RES_FULL pooled F1+F2 OOS)

- `frozen_evaluator.py` on `fbq617_nfl_script_correlation_sgp_preds.parquet`: n=5038, hit_rate=0.2241, brier_model=0.1721, log_loss=0.5259, ece_10bin=0.0214, roi_pre_fee=-16.42%, roi_post_fee=-20.82%, cluster95=[-0.26090111261237164, -0.15297481374591332].
- Note: frozen evaluator `p_market` is the executable combo ask, so its brier_market is an ask-price Brier, not B1_market_close. B1 comparisons are the formal walk-forward cells above.
- `blind_recompute.py` claims path `frozen_evaluator_claims`: result=PROMOTE_OK, promotion_edge=PASS, n_recomputed=5038, blocks=[].

## Why It Missed / Next Hypothesis

- **Mechanism check:** empirical pair correlation/lift and the copula/feature models are measured in the descriptive table and walk-forward cells above; any positive lift must clear both B1 probability loss and the empirical RFQ cut + taker fee.
- **Why it missed (or cannot certify):** the mandatory dual-baseline gate fails structurally because no NFL player-prop Kalshi mid or real-ask F3 panel exists locally; only NFL game lines and unsettled derived props exist. Historically, pair families must beat the real-vig market close on Brier/log-loss in both folds with clustered BH q<=0.05 and still clear the combo RFQ tax.
- **Next hypothesis:** re-test when a 15+ ET-date settled NFL player-prop Kalshi quote panel with real asks/mids is captured, and evaluate the favored-spread/underdog-WR and favored-spread/lead-RB pairs against live Kalshi combo quotes rather than modeled products.

## Artifacts

- `research/freebuff_runs/fbq617_nfl_script_correlation_sgp.py`
- `research/freebuff_runs/fbq617_nfl_script_correlation_sgp.json`
- `research/freebuff_runs/fbq617_nfl_script_correlation_sgp.md`
- `research/freebuff_runs/fbq617_nfl_script_correlation_sgp_preds.parquet`
- Appended 5-line verified summary to `research/freebuff_runs/MASTER_FINDINGS.md`.
